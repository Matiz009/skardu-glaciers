"""Phase 2: check maps of the glacier parts and of the draft outlines."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[1]
D, OUT = ROOT / "data" / "processed" / "outlines", ROOT / "outputs"
YEARS = (1991, 2000, 2010, 2020, 2026)


def rgb(g, y, ax, box=None):
    with rasterio.open(D / f"{g}_{y}_rgb.tif") as f:
        box = f.bounds if box is None else box
        w = from_bounds(*box, f.transform).round_offsets().round_lengths()
        k = max(1, round(max(w.width, w.height) / 1100))
        a = f.read(window=w, out_shape=(3, int(w.height // k), int(w.width // k)))
        b = f.window_bounds(w)
    ax.imshow(np.moveaxis(a, 0, -1), extent=[b[0], b[2], b[1], b[3]])


def parts_map():
    s = pd.read_csv(OUT / "p0_surge_tributaries.csv")
    s = gpd.GeoDataFrame(s, geometry=gpd.points_from_xy(s.L2, s.L1), crs=4326).to_crs(32643)
    fig, ax = plt.subplots(1, 2, figsize=(24, 11), width_ratios=[1.65, 1])
    for a, g in zip(ax, ("baltoro", "biafo")):
        rgb(g, 2026, a)
        p = gpd.read_file(D / f"{g}_reference.gpkg", layer="parts")
        p.plot(ax=a, column="part", cmap="Set1", alpha=.45, legend=True, legend_kwds={"loc": "lower left"})
        gpd.read_file(D / f"{g}_reference.gpkg", layer="edit_zone").boundary.plot(ax=a, color="yellow", lw=2)
        q = s[s.target.str.lower().str.startswith(g) & (s.km_outside == 0)]
        q.plot(ax=a, color="k", marker="*", markersize=90)
        for _, r in q.iterrows():
            a.annotate(f"{r.ID} {r.Name[:16]}", (r.geometry.x, r.geometry.y), color="k", fontsize=9, weight="bold")
        a.set_title(f"{g.title()}: parts (automatic) and edit zone (yellow line)")
        a.ticklabel_format(style="plain", useOffset=False)
    fig.tight_layout()
    fig.savefig(OUT / "p2_parts.jpg", dpi=75)


def draft_map(g):
    z = gpd.read_file(D / f"{g}_reference.gpkg", layer="edit_zone")
    b = z.total_bounds
    fig, ax = plt.subplots(2, 3, figsize=(24, 16))
    ax.flat[5].axis("off")
    for a, y in zip(ax.flat, YEARS):
        rgb(g, y, a, (b[0] - 200, b[1] - 200, b[2] + 200, b[3] + 200))
        z.boundary.plot(ax=a, color="white", lw=1)
        gpd.read_file(D / f"{g}_reference.gpkg", layer=f"clean_ice_{y}").boundary.plot(ax=a, color="cyan", lw=.8)
        e = gpd.read_file(D / f"{g}_{y}_edit.gpkg")
        e.boundary.plot(ax=a, color="yellow", lw=1.4)
        a.set_xlim(b[0] - 200, b[2] + 200), a.set_ylim(b[1] - 200, b[3] + 200)
        a.set_title(f"{g.title()} {y}: {e.status.iloc[0]}")
        a.ticklabel_format(style="plain", useOffset=False)
    fig.tight_layout()
    fig.savefig(OUT / f"p2_drafts_{g}.jpg", dpi=70)


def main():
    with ProcessPoolExecutor(3) as ex:
        jobs = [ex.submit(parts_map), *(ex.submit(draft_map, g) for g in ("baltoro", "biafo"))]
        for j in jobs:
            j.result()


if __name__ == "__main__":
    main()
