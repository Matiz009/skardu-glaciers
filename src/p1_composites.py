"""Phase 1: one July-September Landsat composite per target year, with previews.

Median of cloud-masked scenes listed as usable (trunk or terminus) in
outputs/p0_scenes.csv. Bands are surface reflectance.
Two corrections, both applied to every year:
- scenes with fresh snow (over MAX_SNOW of ice-free ground at 4000-5000 m) are
  dropped, but the MIN_SCENES least snowy ones are always kept;
- the Landsat mask often flags bare ice as cloud. Where a pixel is flagged in
  PERSIST or more of the scenes, the flags are ignored there.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ee
import pandas as pd
import requests

from p0_rgi_map import IDS, RGI
from p0_scenes import PROJECT, TARGETS, TERMINI

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "p1_previews"
BANDS = ["blue", "green", "red", "nir", "swir1", "swir2"]
SRC = {"LT05": ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"],
       "LC08": ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]}
SRC["LC09"] = SRC["LC08"]
CRS = "EPSG:32643"
MAX_SNOW, MIN_SCENES, PERSIST = 15, 3, 0.6


def scenes():
    d = pd.read_csv(ROOT / "outputs" / "p0_scenes.csv")
    return d[d.usable | d.term_usable]


def load(scene):
    s = scene[:4]
    img = ee.Image(f"LANDSAT/{s}/C02/T1_L2/{scene}")
    # bits 1 dilated cloud, 2 cirrus, 3 cloud, 4 shadow
    clear = img.select("QA_PIXEL").bitwiseAnd(0b11110).eq(0).rename("clear")
    return (img.select(SRC[s], BANDS).multiply(0.0000275).add(-0.2).toFloat()
            .addBands(clear))


def composite(target, glacier, d):
    ids = sorted(d[(d.target == target) & (d.glacier == glacier)].scene.unique())
    raw = ee.ImageCollection([load(i) for i in ids])
    flagged = raw.select("clear").mean().lte(1 - PERSIST)
    col = raw.map(lambda i: i.select(BANDS).updateMask(i.select("clear").Or(flagged)))
    n = col.select("green").count().unmask(0).rename("n")
    return col.median().addBands(n).addBands(flagged.unmask(0).rename("forced")), ids


def scene_snow(job):
    glacier, scene = job
    box = outline(glacier).bounds()
    img = load(scene)
    z = ee.Image("NASA/NASADEM_HGT/001").select("elevation")
    ice = ee.Image(0).paint(ee.FeatureCollection(RGI).filterBounds(box), 1)
    snow = (img.normalizedDifference(["green", "swir1"]).gt(0.4).rename("snow")
            .updateMask(img.select("clear")).updateMask(ice.eq(0))
            .updateMask(z.gte(4000).And(z.lt(5000))))
    v = snow.reduceRegion(ee.Reducer.mean(), box, 150, CRS, maxPixels=1e9).get("snow").getInfo()
    return 100 * v if v is not None else 100.0


def choose(d, ex):
    d = d.drop_duplicates(["glacier", "target", "scene"]).copy()
    d["snow"] = [round(x, 1) for x in ex.map(scene_snow, zip(d.glacier, d.scene))]
    rank = d.groupby(["glacier", "target"]).snow.rank(method="first")
    d["used"] = (d.snow <= MAX_SNOW) | (rank <= MIN_SCENES)
    cols = ["glacier", "target", "date", "scene", "cloud", "term_cloud", "snow", "used"]
    d[cols].to_csv(ROOT / "outputs" / "p1_scenes_used.csv", index=False)
    print("dropped for snow:\n" + d[~d.used][["glacier", "target", "date", "snow"]].to_string(index=False))
    return d[d.used]


def outline(glacier):
    return ee.FeatureCollection(RGI).filter(ee.Filter.eq("rgi_id", IDS[glacier])).geometry()


def stats(job):
    glacier, target, d = job
    img, ids = composite(target, glacier, d)
    ice = outline(glacier)
    z = ee.Image("NASA/NASADEM_HGT/001").select("elevation")
    ndsi = img.normalizedDifference(["green", "swir1"])
    n = img.select("n")
    on = ee.Image.cat(n.gt(0).rename("covered"), n.gte(2).rename("covered2"),
                      n.gt(0).updateMask(z.lt(4500)).rename("covered_low"),
                      img.select("forced"))
    # late snow: snow-covered share of ice-free ground around the glacier
    allice = ee.Image(0).paint(ee.FeatureCollection(RGI).filterBounds(ice.bounds()), 1)
    snow = ndsi.gt(0.4).updateMask(allice.eq(0)).updateMask(z.gte(4000).And(z.lt(5000)))
    r = on.reduceRegion(ee.Reducer.mean(), ice, 120, CRS, maxPixels=1e9)
    s = snow.rename("snow").reduceRegion(ee.Reducer.mean(), ice.bounds(), 120, CRS, maxPixels=1e9)
    v = {k: round(100 * (x or 0), 1) for k, x in r.combine(s).getInfo().items()}
    dates = sorted({f"{i[-8:-4]}-{i[-4:-2]}-{i[-2:]}" for i in ids})
    return {"glacier": glacier, "target": target, "scenes": len(ids), "covered_pct": v["covered"],
            "covered_2plus_pct": v["covered2"], "covered_below_4500_pct": v["covered_low"], "flags_ignored_pct": v["forced"],
            "snow_offglacier_4000_5000_pct": v["snow"], "dates": " ".join(dates)}


def preview(job):
    glacier, target, view, d = job
    img, _ = composite(target, glacier, d)
    region = (outline(glacier).bounds() if view == "full"
              else ee.Geometry.Point(TERMINI[glacier]).buffer(5000).bounds())
    rgb = img.select(["swir1", "nir", "red"]).visualize(min=0, max=[0.5, 0.8, 0.8])
    line = ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(outline(glacier))]), 1, 1)
    pic = ee.Image(ee.Image(0).visualize(palette=["ff00ff"])).blend(rgb).blend(
        line.visualize(palette=["ffff00"]))
    url = pic.getThumbURL({"region": region, "dimensions": 1100, "crs": CRS, "format": "jpg"})
    r = requests.get(url, timeout=300)
    r.raise_for_status()
    p = OUT / f"{glacier.lower()}_{target}_{view}.jpg"
    p.write_bytes(r.content)
    return p.name, len(r.content)


def main():
    ee.Initialize(project=PROJECT)
    OUT.mkdir(parents=True, exist_ok=True)
    pairs = [(g, t) for g in IDS for t in TARGETS]
    with ThreadPoolExecutor(16) as ex:
        d = choose(scenes(), ex)
        s = [ex.submit(stats, (g, t, d)) for g, t in pairs]
        p = {(g, t, v): ex.submit(preview, (g, t, v, d)) for g, t in pairs for v in ("full", "terminus")}
        for k, f in p.items():
            try:
                f.result()
            except Exception as e:
                print("PREVIEW FAILED", k, repr(e)[:200], flush=True)
        t = pd.DataFrame([f.result() for f in s])
    t.to_csv(ROOT / "outputs" / "p1_composites.csv", index=False)
    print(t.drop(columns="dates").to_string(index=False))


if __name__ == "__main__":
    main()
