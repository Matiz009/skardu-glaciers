"""Phase 4: monthly ERA5-Land means over each glacier (cells weighted by glacier cover)."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ee
import geopandas as gpd
import pandas as pd

from p0_scenes import PROJECT

ROOT = Path(__file__).resolve().parents[1]
BANDS = ["temperature_2m", "snowfall_sum", "total_precipitation_sum", "snowmelt_sum"]


def main():
    ee.Initialize(project=PROJECT)
    col = ee.ImageCollection("ECMWF/ERA5_LAND/MONTHLY_AGGR").select(BANDS)
    proj = col.first().projection()
    geoms = {}
    for G in ("Baltoro", "Biafo"):
        g = gpd.read_file(ROOT / "data" / "processed" / "outlines" / f"{G.lower()}_reference.gpkg", layer="rgi7_outline")
        g = g.to_crs(32643).geometry.union_all().simplify(60)
        geoms[G] = ee.Geometry(gpd.GeoSeries([g], crs=32643).to_crs(4326).iloc[0].__geo_interface__, None, False)

    def job(a):
        G, y = a
        c = col.filterDate(f"{y}-01-01", f"{y + 1}-01-01")
        f = lambda i: ee.Feature(None, i.reduceRegion(ee.Reducer.mean(), geoms[G], crs=proj)).set("month", i.date().format("YYYY-MM"))
        return [{"glacier": G, **x["properties"]} for x in ee.FeatureCollection(c.map(f)).getInfo()["features"]]

    with ThreadPoolExecutor(8) as ex:
        rows = [r for x in ex.map(job, [(G, y) for G in geoms for y in range(1989, 2027)]) for r in x]
    d = pd.DataFrame(rows).sort_values(["glacier", "month"])
    d["temperature_2m"] -= 273.15
    d = d.rename(columns={"temperature_2m": "temp_c", "snowfall_sum": "snowfall_mwe",
                          "total_precipitation_sum": "precip_mwe", "snowmelt_sum": "melt_mwe"})
    d.to_csv(ROOT / "outputs" / "p4_monthly.csv", index=False)
    print(d.groupby("glacier").month.agg(["count", "min", "max"]), "\nmissing", d.isna().sum().sum())
    print(d.assign(m=d.month.str[5:]).groupby(["glacier", "m"])[["temp_c", "snowfall_mwe", "precip_mwe"]].mean().round(3).to_string())
    dem = ee.Image("NASA/NASADEM_HGT/001").select("elevation")
    for G, g in geoms.items():
        cells = ee.Image.constant(1).reproject(proj).reduceRegion(ee.Reducer.count(), g, crs=proj).getInfo()
        print(G, "cells", cells, "glacier mean height", dem.reduceRegion(ee.Reducer.mean(), g, 200, maxPixels=1e9).getInfo())


if __name__ == "__main__":
    main()
