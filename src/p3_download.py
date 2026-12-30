"""Phase 3: NASADEM source index and water mask on the composite grid."""
import ee

from p0_scenes import PROJECT
from p2_download import CRS, OUT, RES, fetch, grid


def main():
    ee.Initialize(project=PROJECT)
    img = ee.Image("NASA/NASADEM_HGT/001").select(["num", "swb"]).toInt16()
    for g in ("Baltoro", "Biafo"):
        x0, y1, W, H = grid(g)
        fetch((img, ["num", "swb"], x0, y1, 0, 0, W, H, OUT / f"{g.lower()}_nasadem_source.tif"))
        print(g, W, H)


if __name__ == "__main__":
    main()
