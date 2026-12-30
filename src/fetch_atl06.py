"""ATL06 v007 cut to the study area by NASA Harmony. Rerun to resume.

Subset files are padded to 16 MiB: each 8 MiB HDF5 page holds data only at its
start. fetch downloads those starts, checks that every byte needed was really
downloaded, and saves one Parquet table per granule.

usage: python src/fetch_atl06.py submit | fetch
"""
import json
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import earthaccess
import h5py
import pandas as pd
import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "atl06"
JOB = RAW / "job.json"
W, S, E, N = 75.45, 35.55, 76.80, 36.17  # both RGI outlines plus stable ground
HARMONY = "https://harmony.earthdata.nasa.gov"
CONCEPT = "C3564876127-NSIDC_CPRD"  # ATL06 version 007

BEAMS = ["gt1l", "gt1r", "gt2l", "gt2r", "gt3l", "gt3r"]
VARS = {"lat": "latitude", "lon": "longitude", "h": "h_li", "h_sigma": "h_li_sigma",
        "q": "atl06_quality_summary", "delta_time": "delta_time", "segment_id": "segment_id",
        "geoid_h": "dem/geoid_h", "dem_h": "dem/dem_h", "dh_fit_dx": "fit_statistics/dh_fit_dx"}
PAGE, ZERO_TAIL = 8 << 20, 65536
HEAD = [1280 << 10, 256 << 10]  # first request: metadata page, then data pages
MERGE = 128 << 10  # fetch gaps closer than this in one request
LOCAL = threading.local()


def http():
    """One keep-alive session per thread, without the Earthdata login."""
    if not hasattr(LOCAL, "s"):
        LOCAL.s = requests.Session()
    return LOCAL.s


def get_range(url, a, b):
    for n in range(4):
        try:
            r = http().get(url, headers={"Range": f"bytes={a}-{b - 1}"}, timeout=(15, 60))
            r.raise_for_status()
            if r.status_code != 206:
                raise OSError(f"range not honoured: {r.status_code}")
            return r.content, int(r.headers["Content-Range"].rsplit("/", 1)[1])
        except requests.RequestException:
            if n == 3:
                raise
            time.sleep(2 ** n)


def download(url):
    """Return {offset: bytes} for the start of each page, and the file size."""
    got, size, start = {}, PAGE, 0
    while start < size:
        want = HEAD[0] if start == 0 else HEAD[1]
        data, size = get_range(url, start, start + want)
        # page 0 holds the metadata: extend until its tail is empty
        while start == 0 and any(data[-ZERO_TAIL:]) and len(data) < min(PAGE, size):
            data += get_range(url, len(data), min(2 * len(data), PAGE, size))[0]
        got[start] = data
        start += PAGE
    return got, size


def missing(f, got):
    """Byte ranges of wanted variables that were not downloaded."""
    out = []
    for b in BEAMS:
        for v in VARS.values():
            d = f.get(f"{b}/land_ice_segments/{v}")
            if d is None:
                continue
            if d.chunks:
                info = [d.id.get_chunk_info(i) for i in range(d.id.get_num_chunks())]
                spans = [(c.byte_offset, c.byte_offset + c.size) for c in info]
            else:
                off = d.id.get_offset()
                spans = [] if off is None else [(off, off + d.id.get_storage_size())]
            out += [(a, e) for a, e in spans
                    if not any(s <= a and e <= s + len(x) for s, x in got.items())]
    return out


def merged(gaps):
    out = []
    for a, e in sorted(gaps):
        if out and a - out[-1][1] <= MERGE:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([a, e])
    return out


def read_h5(fobj):
    parts = []
    with h5py.File(fobj, "r") as f:
        for b in BEAMS:
            g = f.get(f"{b}/land_ice_segments")
            if g is None or "h_li" not in g or g["h_li"].shape[0] == 0:
                continue
            parts.append(pd.DataFrame({k: g[v][:] for k, v in VARS.items()}).assign(beam=b))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=[*VARS, "beam"])


def parse(url, got, size):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "g.h5"
        with open(path, "wb") as o:
            o.truncate(size)
            for a, data in got.items():
                o.seek(a)
                o.write(data)
        with h5py.File(path, "r") as f:
            gaps = missing(f, got)
        if gaps:
            with open(path, "r+b") as o:
                for a, e in merged(gaps):
                    o.seek(a)
                    o.write(get_range(url, a, e)[0])
        return read_h5(path), len(gaps)


def main(cmd):
    earthaccess.login(strategy="netrc")
    s = earthaccess.get_requests_https_session()
    RAW.mkdir(parents=True, exist_ok=True)
    if cmd == "submit":
        if JOB.exists():
            sys.exit(f"job already submitted: {JOB}")
        r = s.get(f"{HARMONY}/{CONCEPT}/ogc-api-coverages/1.0.0/collections/all/coverage/rangeset",
                  params={"subset": [f"lat({S}:{N})", f"lon({W}:{E})"],
                          "forceAsync": "true", "skipPreview": "true"}, timeout=90)
        r.raise_for_status()
        j = r.json()
        JOB.write_text(json.dumps({"jobID": j["jobID"]}))
        print(j["jobID"], j["status"], j.get("message"), "granules", j.get("numInputGranules"))
        return
    job = json.loads(JOB.read_text())["jobID"]
    links, url = {}, f"{HARMONY}/jobs/{job}?limit=2000"
    j = s.get(url, timeout=60).json()
    print(j["status"], j.get("progress"), "%", j.get("message"), "errors:", len(j.get("errors", [])))
    for l in j["links"]:
        if l.get("rel") == "data":
            links[l["href"].rsplit("/", 1)[1]] = l["href"]

    todo = [(n, h) for n, h in links.items()
            if not (RAW / n.replace("_subsetted.h5", ".parquet")).exists()]
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
    failed = []

    def pull(name, href):
        # Send the login only to Harmony; the signed link needs none.
        url = s.get(href, allow_redirects=False, timeout=60).headers["Location"]
        return name, *parse(url, *download(url))

    with ThreadPoolExecutor(8) as ex:
        jobs = {ex.submit(pull, *t): t[0] for t in todo[:limit]}
        for i, fut in enumerate(as_completed(jobs), 1):
            try:
                name, d, gaps = fut.result()
                out = RAW / name.replace("_subsetted.h5", ".parquet")
                tmp = out.with_suffix(".part")
                d.to_parquet(tmp)
                tmp.replace(out)
                if i % 25 == 0 or limit:
                    print(i, name[:36], len(d), "segments,", gaps, "gaps", flush=True)
            except Exception as e:
                failed.append(jobs[fut])
                print("FAILED", jobs[fut], repr(e)[:150], flush=True)
            jobs[fut] = None
    done = len(list(RAW.glob("*.parquet")))
    print(f"links {len(links)}, tables saved {done}, failed {len(failed)}")


if __name__ == "__main__":
    main(sys.argv[1])
