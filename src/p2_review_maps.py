"""Phase 2: review pictures, original RGI 7.0 line (red) against the edited line (yellow)."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "processed" / "outlines"
YEARS = (1991, 2000, 2010, 2020, 2026)
SITES = {"liligo": ("baltoro", (609700, 3948800, 611900, 3953400), 5, (24, 11)),
         "baltoro_terminus": ("baltoro", (603900, 3949200, 606900, 3952600), 3, (22, 17)),
         "biafo_terminus": ("biafo", (580800, 3949000, 583300, 3951300), 3, (22, 14.5))}


def draw(name):
    g, b, cols, size = SITES[name]
    fig, ax = plt.subplots(-(-5 // cols), cols, figsize=size, squeeze=False)
    for a in ax.flat[5:]:
        a.axis("off")
        a.text(.05, .5, "yellow: edited line\nred dashed: original RGI 7.0 line\n\nDrawn by AI unless\nthe title says CHECKED", fontsize=16)
    for a, y in zip(ax.flat, YEARS):
        with rasterio.open(ROOT / "data" / "raw" / "composites" / f"{g}_{y}.tif") as f:
            im = f.read([4, 3, 2], window=from_bounds(*b, f.transform)).astype(float)
        im = np.stack([(c - np.percentile(c, 1)) / np.ptp(np.percentile(c, [1, 98])) for c in im], -1)
        a.imshow(np.clip(im, 0, 1), extent=[b[0], b[2], b[1], b[3]], interpolation="bicubic")
        e = gpd.read_file(D / f"{g}_{y}_edit.gpkg")
        gpd.read_file(D / "rgi_originals" / f"{g}_{y}_edit.gpkg").boundary.plot(ax=a, color="red", lw=1.6, ls="--")
        e.boundary.plot(ax=a, color="yellow", lw=1.8)
        a.set_xlim(b[0], b[2]), a.set_ylim(b[1], b[3])
        a.set_title(f"{name.replace('_', ' ').title()} {y}\n{e.status.iloc[0]}", fontsize=11)
        a.ticklabel_format(style="plain", useOffset=False)
        a.tick_params(labelsize=7, axis="x", rotation=60)
    fig.tight_layout()
    fig.savefig(ROOT / "outputs" / f"p2_review_{name}.jpg", dpi=80)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        list(ex.map(draw, SITES))
