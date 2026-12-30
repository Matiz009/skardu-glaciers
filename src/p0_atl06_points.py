"""Phase 0: ATL06 segments on each glacier (RGI 7.0 outline) per year.

good = atl06_quality_summary 0 and a valid height. Slope and outlier filters
come in Phase 3, so these counts are an upper limit.
"""
from pathlib import Path

import geopandas as gpd
import pandas as pd

from p0_icesat2 import NAME

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "atl06"


def read(path):
    m = NAME.search(path.name)
    return pd.read_parquet(path).assign(date=pd.Timestamp(m[1]), rgt=m[2], cycle=m[3])


def main():
    files = sorted(RAW.glob("*.parquet"))
    got = [x for x in map(read, files) if len(x)]
    d = pd.concat(got, ignore_index=True)
    print(f"files {len(files)}, with segments {len(got)}, segments {len(d)}")
    rgi = gpd.read_file(ROOT / "data" / "processed" / "rgi7_baltoro_biafo.gpkg")
    pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.lon, d.lat), crs=4326)
    j = gpd.sjoin(pts, rgi[["glac_name", "geometry"]], predicate="within")
    j["good"] = (j.q == 0) & (j.h < 1e5)
    j["year"] = j.date.dt.year
    j["jas"] = j.good & j.date.dt.month.isin([7, 8, 9])
    j.drop(columns=["geometry", "index_right"]).to_parquet(
        ROOT / "data" / "processed" / "atl06_on_ice.parquet")
    g = j[j.good]
    t = j.groupby(["glac_name", "year"]).agg(points=("good", "size"), good=("good", "sum"),
                                             good_jas=("jas", "sum"))
    t["dates"] = g.groupby(["glac_name", "year"]).date.nunique()
    t["dates_jas"] = j[j.jas].groupby(["glac_name", "year"]).date.nunique()
    t["last"] = g.groupby(["glac_name", "year"]).date.max()
    t = t.fillna({"dates": 0, "dates_jas": 0})
    t.to_csv(ROOT / "outputs" / "p0_atl06_points.csv")
    print(t.to_string())
    band = (g.h // 500 * 500).astype(int)
    print("\ngood July-Sept points per 500 m band (ellipsoidal height):")
    s = g[g.jas]
    print(pd.crosstab([s.glac_name, band[s.index]], s.year).to_string())


if __name__ == "__main__":
    main()
