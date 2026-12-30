"""Phase 0: surge-type glaciers of Bhambri et al. (2017), Table S1, near each outline.

doi.org/10.1038/s41598-017-15473-8. Table S1 gives one point per glacier, so
"inside" is only a guide: check each tributary by eye in QGIS.
"""
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DOCX = ROOT / "data" / "raw" / "bhambri2017" / "41598_2017_15473_MOESM1_ESM.docx"
RGI_ZIP = ROOT / "data" / "raw" / "rgi7_official" / "RGI2000-v7.0-G-14_south_asia_west.zip"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def table_s1():
    body = ET.fromstring(zipfile.ZipFile(DOCX).read("word/document.xml"))
    tbl = next(body.iter(W + "tbl"))
    rows = [["".join(t.text or "" for t in c.iter(W + "t")).strip() for c in r.iter(W + "tc")]
            for r in tbl.iter(W + "tr")]
    d = pd.DataFrame(rows[1:], columns=rows[0])
    for c in ("L1", "L2"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def main():
    d = table_s1()
    print("rows", len(d), "without coordinates", int(d[["L1", "L2"]].isna().any(axis=1).sum()))
    d = d.dropna(subset=["L1", "L2"])
    p = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.L2, d.L1), crs=4326)
    ours = gpd.read_file(ROOT / "data" / "processed" / "rgi7_baltoro_biafo.gpkg")
    allg = gpd.read_file(f"zip://{RGI_ZIP.as_posix()}", mask=ours)[["rgi_id", "glac_name", "geometry"]]
    pu, ou = p.to_crs(32643), ours.to_crs(32643)
    out = []
    for _, g in ou.iterrows():
        near = pu[pu.distance(g.geometry) < 3000].copy()
        near["target"] = g.glac_name
        near["km_outside"] = (near.distance(g.geometry) / 1000).round(2)
        out.append(near)
    n = pd.concat(out).to_crs(4326)
    n = n.sjoin(allg, how="left", predicate="within").rename(columns={"rgi_id": "in_rgi"})
    cols = ["target", "ID", "Name", "Glacier type", "L1", "L2", "Area (km)2", "Surge period",
            "km_outside", "in_rgi"]
    print(n[cols].to_string(index=False))
    n[cols].to_csv(ROOT / "outputs" / "p0_surge_tributaries.csv", index=False)


if __name__ == "__main__":
    main()
