"""Phase 3: ICESat-2 minus NASADEM at every good point, on one vertical datum.

NASADEM (EGM96 heights) + EGM96 undulation = ellipsoidal height, as ICESat-2.
NASADEM is then shifted in x, y (Nuth and Kaeaeb 2011 method) and z so that
stable, ice-free, snow-free ground fits July-September ICESat-2 points.
NASADEM pixels not measured by SRTM in 2000 (num > 23, void fill) are dropped.
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from scipy import ndimage as ndi
from scipy.optimize import curve_fit

from p0_icesat2 import NAME

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "outputs"
COLS = ["lat", "lon", "h", "h_sigma", "q", "geoid_h", "beam"]
MAX_SLOPE, MAX_SIGMA, MAX_DH = 20, 1.0, 150
nmad = lambda v: 1.4826 * np.median(np.abs(v - np.median(v)))


def read(path):
    m = NAME.search(path.name)
    d = pq.read_table(path, columns=COLS).to_pandas()
    d = d[(d.q == 0) & (d.h < 1e5) & (d.h_sigma < MAX_SIGMA)]
    return d.assign(date=pd.Timestamp(m[1]), rgt=m[2])


def geoid96(lat, lon):
    with rasterio.open(RAW / "geoid" / "us_nga_egm96_15.tif") as f:
        a, t = f.read(1), ~f.transform
    c, r = t * (np.asarray(lon), np.asarray(lat))
    return ndi.map_coordinates(a, [r - .5, c - .5], order=1)


def run(G):
    d = pd.concat([x for x in map(read, sorted((RAW / "atl06").glob("*.parquet"))) if len(x)], ignore_index=True)
    with rasterio.open(RAW / "composites" / f"{G.lower()}_nasadem_egm96.tif") as f:
        z, tr = f.read(1).astype(float), f.transform
    with rasterio.open(RAW / "composites" / f"{G.lower()}_nasadem_source.tif") as f:
        num, swb = f.read()
    with rasterio.open(RAW / "composites" / f"{G.lower()}_2020.tif") as f:
        g, _, _, s = f.read().astype(float)
    d["x"], d["y"] = Transformer.from_crs(4326, 32643, always_xy=True).transform(d.lon, d.lat)
    c, r = ~tr * (d.x.values, d.y.values)
    H, W = z.shape
    keep = (c > 3) & (c < W - 3) & (r > 3) & (r < H - 3)
    d = d[keep].reset_index(drop=True)
    # masks on the grid
    ref = ROOT / "data" / "processed" / "outlines" / f"{G.lower()}_reference.gpkg"
    parts = gpd.read_file(ref, layer="parts")
    names = list(parts.part)
    lab = rasterize([(p, i + 1) for i, p in enumerate(parts.geometry)], z.shape, transform=tr, dtype="uint8")
    box = gpd.GeoSeries.from_wkt([f"POLYGON(({tr.c} {tr.f},{tr.c + 30 * W} {tr.f},{tr.c + 30 * W} {tr.f - 30 * H},"
                                  f"{tr.c} {tr.f - 30 * H},{tr.c} {tr.f}))"], crs=32643)
    zp = f"zip://{(RAW / 'rgi7_official' / 'RGI2000-v7.0-G-14_south_asia_west.zip').as_posix()}"
    allice = gpd.read_file(zp, mask=box).to_crs(32643)
    ice = rasterize(list(allice.buffer(200)), z.shape, transform=tr).astype(bool)
    srtm = ndi.binary_erosion((num >= 1) & (num <= 23), np.ones((3, 3)))
    snow = (g - s) / np.maximum(g + s, 1) > 0.4
    stable = ~ice & ~ndi.binary_dilation(swb > 0, iterations=3) & ~ndi.binary_dilation(snow, iterations=2)
    gy, gx = np.gradient(ndi.gaussian_filter(z, 1), 30)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    aspect = np.arctan2(-gx, gy)  # clockwise from north, downslope
    at = lambda a, x, y, o=0: ndi.map_coordinates(a, [(tr.f - y) / 30 - .5, (x - tr.c) / 30 - .5], order=o)
    x, y = d.x.values, d.y.values
    d["part"] = np.array(["", *names])[at(lab, x, y)]
    d["srtm"], d["stable"] = at(srtm.astype("uint8"), x, y) > 0, at(stable.astype("uint8"), x, y) > 0
    d["slope"], d["z_dem"] = at(slope, x, y, 1), at(z, x, y, 1)
    d["N96"] = geoid96(d.lat, d.lon)
    month = d.date.dt.month
    fit = (d.stable & d.srtm & month.isin([7, 8, 9])).values
    # horizontal shift
    dx = dy = dz = 0.0
    asp, tan = at(aspect, x, y), np.tan(np.radians(d.slope.values))
    for _ in range(8):
        dh = d.h.values - (at(z, x + dx, y + dy, 1) + d.N96.values)
        k = fit & (d.slope.values > 5) & (d.slope.values < 40) & (np.abs(dh - np.median(dh[fit])) < 50)
        k &= np.abs(dh - np.median(dh[k])) < 3 * nmad(dh[k])
        f = lambda t, a, b, e: a * np.cos(b - t) + e
        (a, b, e), _ = curve_fit(f, asp[k], dh[k] / tan[k], p0=(1, 0, 0), sigma=1 / tan[k])
        sx, sy = a * np.sin(b), a * np.cos(b)
        dx, dy = dx - sx, dy - sy
        if np.hypot(sx, sy) < .1:
            break
    flat = d.slope.values < MAX_SLOPE
    z_shift = at(z, x + dx, y + dy, 1)
    raw = {"no datum step": d.h.values - d.z_dem.values, "same datum": d.h.values - d.z_dem.values - d.N96.values,
           "+ shift x,y": d.h.values - z_shift - d.N96.values}
    v = raw["+ shift x,y"][fit & flat]
    v = v[np.abs(v - np.median(v)) < 5 * nmad(v)]
    dz = np.median(v)
    raw["+ shift z"] = raw["+ shift x,y"] - dz
    rows = []
    for n, a in raw.items():
        v = a[fit & flat]
        v = v[np.abs(v) < MAX_DH]
        rows.append({"glacier": G, "step": n, "points": len(v), "median_m": np.median(v), "nmad_m": nmad(v)})
    d["dh"] = raw["+ shift z"]
    st = d[d.stable & d.srtm & flat & (d.dh.abs() < 50)]
    # uncertainty of the stable median from resampling whole passes
    q = st[st.date.dt.month.isin([7, 8, 9])]
    med = [np.median(np.concatenate(p)) for p in _boot([g.dh.values for _, g in q.groupby(["date", "rgt"])])]
    info = {"glacier": G, "shift_x_m": -dx, "shift_y_m": -dy, "shift_z_m": dz, "stable_passes": q.groupby(["date", "rgt"]).ngroups,
            "stable_median_se_m": np.std(med), "geoid_egm96_m": d.N96.median(),
            "geoid_egm2008_in_atl06_m": d.geoid_h[d.geoid_h < 1e5].median()}
    by = []
    for n, kk in (("season", pd.cut(st.date.dt.month, [0, 3, 6, 9, 12], labels=["Jan-Mar", "Apr-Jun", "Jul-Sep", "Oct-Dec"])),
                  ("height", (st.z_dem // 500 * 500).astype(int)), ("year", st.date.dt.year)):
        for key, gg in st.groupby(kk, observed=True):
            by.append({"glacier": G, "by": n, "group": key, "points": len(gg), "median_m": gg.dh.median(), "nmad_m": nmad(gg.dh.values)})
    d = d[flat & (d.stable | (d.part != "")) & (d.dh.abs() < MAX_DH)].drop(columns=["q", "geoid_h", "lat", "lon"])
    d["glacier"] = G
    d.to_parquet(ROOT / "data" / "processed" / f"p3_{G.lower()}_points.parquet")
    hyp = [{"glacier": G, "part": n, "band": int(bb), "area_km2": ((lab == i + 1) & (z // 500 * 500 == bb)).sum() * 9e-4,
            "srtm_pct": 100 * (((num >= 1) & (num <= 23))[(lab == i + 1) & (z // 500 * 500 == bb)]).mean()}
           for i, n in enumerate(names) for bb in np.unique(z[lab == i + 1] // 500 * 500)]
    return rows, info, by, hyp


def _boot(groups, n=300):
    rng = np.random.default_rng(1)
    for _ in range(n):
        yield [groups[i] for i in rng.integers(0, len(groups), len(groups))]


def main():
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(run, ("Baltoro", "Biafo")))
    for i, n in enumerate(("datum_check", "coregistration", "stable_ground", "hypsometry")):
        t = pd.DataFrame([r for x in res for r in ([x[i]] if isinstance(x[i], dict) else x[i])]).round(3)
        t.to_csv(OUT / f"p3_{n}.csv", index=False)
        print(f"\n{n}\n" + t.to_string(index=False))


if __name__ == "__main__":
    main()
