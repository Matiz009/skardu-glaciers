"""Phase 0: Landsat summer scenes per target year, with cloud over each glacier.

Uses provisional bounding boxes, NOT outlines. Rerun with RGI polygons once
RGI 7.0 is downloaded and the IDs are confirmed.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ee
import pandas as pd

PROJECT = "optical-order-453415-g8"
OUT = Path(__file__).resolve().parents[1] / "outputs" / "p0_scenes.csv"
# Provisional boxes (lon/lat), wide enough for the main trunk and terminus.
BOXES = {
    "Baltoro": [76.00, 35.62, 76.62, 35.82],
    "Biafo": [75.62, 35.65, 75.95, 35.98],
}
TERMINI = {"Baltoro": [76.154619, 35.685916], "Biafo": [75.909646, 35.686652]}  # RGI 7.0
TARGETS = {
    1991: ["LANDSAT/LT05/C02/T1_L2"],
    2000: ["LANDSAT/LT05/C02/T1_L2"],
    2010: ["LANDSAT/LT05/C02/T1_L2"],
    2020: ["LANDSAT/LC08/C02/T1_L2"],
    2026: ["LANDSAT/LC08/C02/T1_L2", "LANDSAT/LC09/C02/T1_L2"],
}
MIN_COVER, MAX_CLOUD = 90, 20  # percent of box


def query(job):
    glacier, target, cid = job
    geom = ee.Geometry.Rectangle(BOXES[glacier])
    term = ee.Geometry.Point(TERMINI[glacier]).buffer(5000)

    def stats(img):
        qa = img.select("QA_PIXEL")
        # bits 2 cirrus, 3 cloud, 4 cloud shadow
        cloud = qa.bitwiseAnd(0b11100).neq(0).rename("cloud")
        valid = qa.mask().rename("cover")
        # sameFootprint=False: area outside the scene must count as uncovered
        bands = cloud.updateMask(valid).addBands(valid.unmask(0, False))
        r = bands.reduceRegion(ee.Reducer.mean(), geom, 150, crs="EPSG:32643")
        t = bands.reduceRegion(ee.Reducer.mean(), term, 60, crs="EPSG:32643")
        return ee.Feature(None, {
            "scene": img.get("system:index"),
            "date": img.date().format("YYYY-MM-dd"),
            "path": img.get("WRS_PATH"), "row": img.get("WRS_ROW"),
            "scene_cloud": img.get("CLOUD_COVER"),
            "cloud": r.get("cloud"), "cover": r.get("cover"),
            "term_cloud": t.get("cloud"), "term_cover": t.get("cover")})

    col = (ee.ImageCollection(cid).filterBounds(geom)
           .filterDate(f"{target - 2}-01-01", f"{target + 3}-01-01")
           .filter(ee.Filter.calendarRange(7, 9, "month")))
    return [{"glacier": glacier, "target": target, **f["properties"]}
            for f in ee.FeatureCollection(col.map(stats)).getInfo()["features"]]


def main():
    ee.Initialize(project=PROJECT)
    jobs = [(g, t, c) for g in BOXES for t, cs in TARGETS.items() for c in cs]
    with ThreadPoolExecutor(6) as ex:
        rows = [r for part in ex.map(query, jobs) for r in part]
    df = pd.DataFrame(rows)
    for c in ("cloud", "cover", "term_cloud", "term_cover"):
        df[c] = (pd.to_numeric(df.get(c)) * 100).round(1)
    df["usable"] = (df.cover >= MIN_COVER) & (df.cloud <= MAX_CLOUD)
    df["term_usable"] = (df.term_cover >= 99) & (df.term_cloud <= MAX_CLOUD)
    df = df.sort_values(["glacier", "target", "date"])
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False)
    print(df.groupby(["glacier", "target"]).agg(
        scenes=("scene", "size"), usable=("usable", "sum"),
        term_usable=("term_usable", "sum"),
        first=("date", "min"), last=("date", "max")).to_string())
    print(df[(df.target < 2010) & (df.cloud < 60)][
        ["glacier", "target", "date", "path", "cloud", "cover", "term_cloud",
         "term_cover", "usable", "term_usable"]].to_string(index=False))


if __name__ == "__main__":
    main()
