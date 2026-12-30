"""Phase 0: ATL06 granules and tracks per glacier per year (public metadata).

Granule search needs no login. It counts granules crossing a provisional box;
points per glacier need the data files, so an Earthdata login.
"""
import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from p0_scenes import BOXES

OUT = Path(__file__).resolve().parents[1] / "outputs" / "p0_icesat2_granules.csv"
CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
# ATL06_[yyyymmddhhmmss]_[RGT 4][cycle 2][segment 2]_[release]_[revision]
NAME = re.compile(r"ATL06_(\d{8})\d{6}_(\d{4})(\d{2})(\d{2})_(\d{3})_(\d{2})")


def query(glacier):
    rows, page = [], 1
    while True:
        q = urllib.parse.urlencode({
            "short_name": "ATL06", "page_size": 2000, "page_num": page,
            "bounding_box": ",".join(map(str, BOXES[glacier]))})
        with urllib.request.urlopen(f"{CMR}?{q}", timeout=50) as r:
            entries = json.load(r)["feed"]["entry"]
        for e in entries:
            m = NAME.search(e.get("producer_granule_id") or e["title"])
            if m:
                d, rgt, cycle, _, release, _ = m.groups()
                rows.append({"glacier": glacier, "date": pd.Timestamp(d), "rgt": rgt,
                             "cycle": cycle, "release": release, "granule": m.group(0)})
        if len(entries) < 2000:
            return rows
        page += 1


def main():
    with ThreadPoolExecutor(2) as ex:
        df = pd.DataFrame([r for part in ex.map(query, BOXES) for r in part])
    df["year"] = df.date.dt.year
    df["summer"] = df.date.dt.month.isin([7, 8, 9])
    OUT.parent.mkdir(exist_ok=True)
    df.sort_values(["glacier", "date"]).to_csv(OUT, index=False)
    print("releases:", df.release.value_counts().to_dict())
    # One release only, so reprocessed copies are not counted twice.
    df = df[df.release == df.release.max()]
    print(df.groupby(["glacier", "year"]).agg(
        granules=("granule", "nunique"), tracks=("rgt", "nunique"),
        jul_sep=("summer", "sum"), last=("date", "max")).to_string())


if __name__ == "__main__":
    main()
