"""Phase 2: composites (green, red, nir, swir1) and NASADEM as local GeoTIFFs.

Reflectance x 10000, int16, nodata -32768, 30 m, UTM 43N. The scenes are exactly
those marked used in outputs/p1_scenes_used.csv. Tiled and resumable.
"""
import io
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ee
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.transform import from_origin

from p0_scenes import PROJECT, TARGETS
from p1_composites import CRS, composite

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "composites"
BANDS = ["green", "red", "nir", "swir1"]
NODATA, RES, MARGIN, TILE = -32768, 30, 1500, 700


def grid(glacier):
    g = gpd.read_file(ROOT / "data" / "processed" / "rgi7_baltoro_biafo.gpkg").to_crs(CRS)
    b = g[g.glac_name.str.startswith(glacier)].total_bounds
    x0, y0 = [math.floor((v - MARGIN) / RES) * RES for v in b[:2]]
    x1, y1 = [math.ceil((v + MARGIN) / RES) * RES for v in b[2:]]
    return x0, y1, (x1 - x0) // RES, (y1 - y0) // RES


def fetch(job):
    img, names, x0, y1, c, r, w, h, path = job
    if path.exists():
        return
    req = {"bands": [{"id": n} for n in names], "format": "GEO_TIFF", "crs": CRS,
           "crs_transform": [RES, 0, x0 + c * RES, 0, -RES, y1 - r * RES],
           "dimensions": [w, h]}
    for n in range(4):
        try:
            q = requests.get(img.getDownloadURL(req), timeout=(20, 240))
            q.raise_for_status()
            with rasterio.open(io.BytesIO(q.content)) as s:
                assert (s.width, s.height, s.count) == (w, h, len(names)), s.shape
                s.read()
            tmp = path.with_suffix(".part")
            tmp.write_bytes(q.content)
            tmp.replace(path)
            return
        except Exception:
            if n == 3:
                raise
            time.sleep(3 * 2 ** n)


def main():
    ee.Initialize(project=PROJECT)
    tiles = OUT / "tiles"
    tiles.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(ROOT / "outputs" / "p1_scenes_used.csv")
    d = d[d.used]
    products, jobs = [], []
    for g in ("Baltoro", "Biafo"):
        x0, y1, W, H = grid(g)
        dem = ee.Image("NASA/NASADEM_HGT/001").select("elevation").resample("bilinear").toInt16()
        items = [(f"{g.lower()}_nasadem_egm96", dem, ["elevation"])]
        for t in TARGETS:
            img, _ = composite(t, g, d)
            items.append((f"{g.lower()}_{t}", img.select(BANDS).multiply(10000).round()
                          .clamp(-2000, 20000).unmask(NODATA).toInt16(), BANDS))
        for name, img, names in items:
            if (OUT / f"{name}.tif").exists():
                continue
            parts = []
            for r in range(0, H, TILE):
                for c in range(0, W, TILE):
                    p = tiles / f"{name}_{r}_{c}.tif"
                    parts.append((r, c, p))
                    jobs.append((img, names, x0, y1, c, r, min(TILE, W - c), min(TILE, H - r), p))
            products.append((name, names, x0, y1, W, H, parts))
    print(len(products), "products,", len(jobs), "tiles", flush=True)
    failed = 0
    with ThreadPoolExecutor(12) as ex:
        for i, f in enumerate([ex.submit(fetch, j) for j in jobs], 1):
            try:
                f.result()
            except Exception as e:
                failed += 1
                print("FAILED", repr(e)[:200], flush=True)
            if i % 20 == 0:
                print(i, "tiles", flush=True)
    if failed:
        sys.exit(f"{failed} tiles failed: rerun to resume")
    for name, names, x0, y1, W, H, parts in products:
        a = np.full((len(names), H, W), NODATA, "int16")
        for r, c, p in parts:
            with rasterio.open(p) as s:
                a[:, r:r + s.height, c:c + s.width] = s.read()
        tmp = OUT / f"{name}.tmp.tif"
        with rasterio.open(tmp, "w", driver="GTiff", width=W, height=H, count=len(names), dtype="int16",
                           crs=CRS, transform=from_origin(x0, y1, RES, RES), nodata=NODATA,
                           compress="deflate", predictor=2, tiled=True) as o:
            o.write(a)
            o.descriptions = tuple(names)
            o.build_overviews([2, 4, 8], rasterio.enums.Resampling.average)
        tmp.replace(OUT / f"{name}.tif")
        print(name, W, H, "empty %.2f%%" % (100 * (a[0] == NODATA).mean()), flush=True)


if __name__ == "__main__":
    main()
