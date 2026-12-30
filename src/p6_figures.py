"""Phase 6: study area map, before/after maps and terminus map for the report."""
from concurrent.futures import ProcessPoolExecutor

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from shapely.geometry import Point

from p2_draft_maps import D, OUT, YEARS, rgb
from p3_charts import BLUE, GRID, INK, MUTED, ORANGE

VIEWS = (("biafo", "Biafo front", (580300, 3948700, 583700, 3951900)),
         ("baltoro", "Baltoro front", (603700, 3948900, 607100, 3952100)),
         ("baltoro", "Liligo (surge-type tributary)", (608400, 3948800, 613100, 3953224)))


def bar(ax, b, m, color):
    x, y = b[0] + .05 * (b[2] - b[0]), b[1] + .05 * (b[3] - b[1])
    ax.plot([x, x + m], [y, y], color=color, lw=3, solid_capstyle="butt")
    ax.text(x, y + .015 * (b[3] - b[1]), f"{m} m" if m < 1000 else f"{m // 1000} km", color=color, fontsize=8.5, va="bottom")


def frame(ax, b):
    ax.set_xlim(b[0], b[2]), ax.set_ylim(b[1], b[3])
    ax.set_xticks([]), ax.set_yticks([]), ax.set_aspect("equal")
    ax.set_xlabel(""), ax.set_ylabel("")
    ax.spines[:].set_color(GRID)


def area():
    fig, ax = plt.subplots(figsize=(8.4, 6.2))
    for g, xy in (("biafo", (75.36, 35.94)), ("baltoro", (76.52, 35.55))):
        p = gpd.read_file(D / f"{g}_reference.gpkg", layer="parts").to_crs(4326)
        t = p.part == "trunk"
        p[t].plot(ax=ax, color=BLUE, lw=0)
        p[~t].plot(ax=ax, color=ORANGE, lw=0)
        ax.text(*xy, g.title(), fontsize=12, fontweight="bold", ha="center")
    ax.plot(75.633, 35.297, "s", color=INK, ms=7)
    ax.text(75.66, 35.297, "Skardu", va="center", fontsize=10)
    ax.set_xlim(75.25, 76.85), ax.set_ylim(35.22, 36.2)
    ax.set_aspect(1 / np.cos(np.radians(35.7)))
    ax.grid(color=GRID, lw=.8), ax.set_axisbelow(True)
    ax.spines[:].set_color(GRID), ax.tick_params(length=0)
    ax.set_xlabel(""), ax.set_ylabel("")
    ax.set_xticks([75.4, 75.8, 76.2, 76.6], ["75.4°E", "75.8°E", "76.2°E", "76.6°E"])
    ax.set_yticks([35.4, 35.8, 36.2], ["35.4°N", "35.8°N", "36.2°N"])
    x = 75.32
    km = 20 / (111.32 * np.cos(np.radians(35.25)))
    ax.plot([x + 1.2, x + 1.2 + km], [35.27, 35.27], color=INK, lw=3, solid_capstyle="butt")
    ax.text(x + 1.2, 35.285, "20 km", fontsize=9)
    ax.legend(handles=[Patch(color=BLUE, label="Main glacier"), Patch(color=ORANGE, label="Surge-type tributaries, analysed apart")],
              loc="upper right", frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "p6_study_area.png", dpi=200, bbox_inches="tight")


def before_after():
    fig, axs = plt.subplots(2, 3, figsize=(11, 7.6))
    for i, y in enumerate((1991, 2026)):
        for ax, (g, name, b) in zip(axs[i], VIEWS):
            rgb(g, y, ax, b)
            gpd.read_file(D / f"{g}_{y}_edit.gpkg").boundary.plot(ax=ax, color="#ffe600", lw=1.6)
            frame(ax, b)
            ax.set_title(f"{name}, {y}", loc="left", fontsize=10.5, fontweight="bold")
            bar(ax, b, 500, "white")
    fig.tight_layout()
    fig.savefig(OUT / "p6_before_after.png", dpi=170, bbox_inches="tight")


def terminus():
    colors = dict(zip(YEARS, plt.cm.viridis(np.linspace(0, .93, 5))))
    fig, axs = plt.subplots(1, 3, figsize=(11, 4.5))
    for ax, (g, name, b) in zip(axs, VIEWS):
        rgb(g, 2026, ax, b)
        ax.images[0].set_alpha(.35)
        for k, y in enumerate(YEARS):
            e = gpd.read_file(D / f"{g}_{y}_edit.gpkg")
            e.boundary.plot(ax=ax, color=colors[y], lw=4.2 - k * .75, label=str(y))
        frame(ax, b)
        ax.set_title(name, loc="left", fontsize=10.5, fontweight="bold")
        bar(ax, b, 500, INK)
    fig.legend(*axs[0].get_legend_handles_labels(), loc="lower center", ncols=5, frameon=False)
    fig.tight_layout(rect=(0, .07, 1, 1))
    fig.savefig(OUT / "p6_terminus.png", dpi=190, bbox_inches="tight")


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        for j in [ex.submit(f) for f in (area, before_after, terminus)]:
            j.result()
