"""Phase 0: RGI 7.0 outlines of both glaciers, an ID map, and a 1991/2000 check.

Outlines come from the Earth Engine community copy of RGI 7.0. Compare them
with the official NSIDC file (needs Earthdata login) before Phase 2.
"""
import io
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ee
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from p0_scenes import BOXES, PROJECT

ROOT = Path(__file__).resolve().parents[1]
RGI = "projects/sat-io/open-datasets/RGI/RGI_VECTOR_MERGED_V7"
IDS = {"Baltoro": "RGI2000-v7.0-G-14-11612", "Biafo": "RGI2000-v7.0-G-14-23729"}
L5 = "LANDSAT/LT05/C02/T1_L2"


def outline(name):
    fc = ee.FeatureCollection(RGI).filter(ee.Filter.eq("rgi_id", IDS[name]))
    return gpd.GeoDataFrame.from_features(fc.getInfo()["features"], crs=4326)


def cloud_on_ice(job):
    name, target, scene = job
    ice = (ee.FeatureCollection(RGI).filter(ee.Filter.eq("rgi_id", IDS[name]))
           .geometry().intersection(ee.Geometry.Rectangle(BOXES[name]), 30))
    img = ee.Image(f"{L5}/{scene}")
    cloud = img.select("QA_PIXEL").bitwiseAnd(0b11100).neq(0)
    pc = cloud.reduceRegion(ee.Reducer.mean(), ice, 60, maxPixels=1e8).values().get(0)
    png = None
    if target == 1991:
        rgb = img.select(["SR_B5", "SR_B4", "SR_B3"]).multiply(2.75e-5).add(-0.2)
        url = rgb.getThumbURL({"min": 0, "max": 0.7, "dimensions": 700, "format": "png",
                               "region": ee.Geometry.Rectangle(BOXES[name])})
        png = urllib.request.urlopen(url, timeout=50).read()
    return name, target, scene, round(ee.Number(pc).getInfo() * 100, 1), png


def main():
    ee.Initialize(project=PROJECT)
    s = pd.read_csv(ROOT / "outputs" / "p0_scenes.csv")
    s = s[s.usable & s.target.isin([1991, 2000])]
    with ThreadPoolExecutor(6) as ex:
        shapes = ex.map(outline, IDS)
        checks = list(ex.map(cloud_on_ice, s[["glacier", "target", "scene"]].values.tolist()))
        g = pd.concat(list(shapes), ignore_index=True)
    g.to_file(ROOT / "data" / "processed" / "rgi7_baltoro_biafo.gpkg", driver="GPKG")
    print(g.drop(columns="geometry").T.to_string())
    print("area recomputed, UTM 43N km2:", (g.to_crs(32643).area / 1e6).round(1).tolist())

    fig, ax = plt.subplots(figsize=(10, 7))
    g.plot(ax=ax, color=["#4a90c2", "#e08a3c"], edgecolor="k", lw=0.5, alpha=0.7)
    for r in g.itertuples():
        p = r.geometry.representative_point()
        ax.annotate(f"{r.glac_name}\n{r.rgi_id}\n{r.area_km2:.0f} km2", (p.x, p.y),
                    ha="center", fontsize=9, bbox=dict(fc="w", alpha=0.85))
    for x0, y0, x1, y1 in BOXES.values():
        ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], "k--", lw=0.8)
    ax.set(title="RGI 7.0 outlines (automatic, not hand-checked). Dashed: Phase 0 search boxes",
           xlabel="Longitude", ylabel="Latitude", aspect=1.23)
    fig.savefig(ROOT / "outputs" / "p0_rgi_map.png", dpi=130, bbox_inches="tight")

    for c in checks:
        print(*c[:4])
    pics = [c for c in checks if c[4]]
    fig, axs = plt.subplots(2, 3, figsize=(16, 11))
    for a in axs.flat:
        a.axis("off")
    for a, c in zip(axs.flat, pics):
        a.imshow(plt.imread(io.BytesIO(c[4])))
        a.set_title(f"{c[0]} {c[2]}  QA cloud on ice {c[3]}%", fontsize=9)
    fig.savefig(ROOT / "outputs" / "p0_1991_scenes.png", dpi=80, bbox_inches="tight")


if __name__ == "__main__":
    main()
