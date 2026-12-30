"""Phase 0: official RGI 7.0 (NSIDC) against the Earth Engine community copy."""
from pathlib import Path

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "data" / "raw" / "rgi7_official" / "RGI2000-v7.0-G-14_south_asia_west.zip"
UTM = 32643


def main():
    ee = gpd.read_file(ROOT / "data" / "processed" / "rgi7_baltoro_biafo.gpkg").set_index("rgi_id")
    off = gpd.read_file(f"zip://{ZIP.as_posix()}").set_index("rgi_id").loc[ee.index]
    a, b = off.to_crs(UTM).geometry, ee.to_crs(UTM).geometry
    cols = ["glac_name", "area_km2", "src_date", "surge_type", "term_type", "zmin_m", "zmax_m"]
    t = off[[c for c in cols if c in off]].copy()
    t["area_ee_copy"] = ee.area_km2
    t["area_utm43"] = a.area / 1e6
    t["mismatch_km2"] = a.symmetric_difference(b).area / 1e6
    print(t.T.to_string())
    t.to_csv(ROOT / "outputs" / "p0_rgi_compare.csv")


if __name__ == "__main__":
    main()
