"""Phase 3 charts: rates by elevation band, and the datum / stable-ground check."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e3e3e3"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID})


def clean(ax):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def bands():
    t = pd.read_csv(OUT / "p3_bands.csv")
    t = t[t.group == "trunk"]
    fig, axs = plt.subplots(1, 2, figsize=(11, 6.4), sharex=True, sharey=True)
    for ax, G in zip(axs, ("Baltoro", "Biafo")):
        d = t[t.glacier == G]
        ax.grid(axis="x", color=GRID, lw=1)
        ax.axvline(0, color=MUTED, lw=1.2)
        for v, e, c, m, dy, lab in (("A_pen_m_yr", "A_pen_ci", BLUE, "o", 70, "2000 to 2019-21 (Period A)"),
                                    ("B_m_yr", "B_ci", ORANGE, "s", -70, "Nov/Dec 2018 to Sep 2026 (Period B)")):
            ax.errorbar(d[v], d.band + 250 + dy, xerr=d[e], fmt=m, color=c, ms=8, lw=2, mec="white", mew=1.2, label=lab, zorder=3)
        for _, r in d.iterrows():
            miss = [p for p, ok in (("A", r.A_enough), ("B", r.B_enough)) if not ok]
            if miss:
                ax.text(-2.62, r.band + 250, "insufficient data: " + ", ".join(miss), ha="left", va="center", fontsize=8.5, color=MUTED, backgroundcolor="white", zorder=2)
        ax.set_title(f"{G} main glacier", loc="left", fontweight="bold", fontsize=11)
        ax.set_xlabel("Surface height change (m per year)")
        clean(ax)
    axs[0].set_ylabel("Elevation band (m above sea level)")
    axs[0].set_yticks(range(3250, 8500, 500), [f"{b}-{b + 500}" for b in range(3000, 8500, 500)])
    axs[0].set_ylim(2950, 8550)
    axs[0].set_xlim(-2.7, 0.85)
    fig.suptitle("Both glaciers thinned faster in 2018-2026 than on average in 2000-2020",
                 x=0.012, y=0.985, ha="left", fontsize=13, fontweight="bold")
    fig.legend(*axs[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.005, 0.95), ncols=2, frameon=False)
    fig.text(0.012, 0.012, "Bars: 95% confidence intervals. Period A includes a 3.4 ± 1.5 m correction for radar penetration (Gardelle et al. 2013). "
             "Surge-type tributaries are excluded.\n"
             "The two periods overlap in Biafo's 4000-4500 m band, so the change there is not distinguishable.", fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.05, 1, 0.93))
    fig.savefig(OUT / "p3_elevation_bands.png", dpi=170)


def check():
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, G in zip(axs, ("Baltoro", "Biafo")):
        p = pd.read_parquet(ROOT / "data" / "processed" / f"p3_{G.lower()}_points.parquet")
        p = p[p.stable & p.srtm & (p.part == "") & p.date.dt.month.isin([7, 8, 9])]
        b = np.arange(-50, 30.1, 1)
        for v, c, lab in ((p.h - p.z_dem, ORANGE, "Different datums (raw)"), (p.dh, BLUE, "Same datum, co-registered")):
            w = np.full(len(v), 100 / len(v))
            ax.hist(v, b, weights=w, color=c, alpha=.12)
            ax.hist(v, b, weights=w, color=c, histtype="step", lw=2, label=lab)
            m = np.median(v)
            ax.text(m, 14.2, f"median {m:+.1f} m", ha="center", va="bottom", fontsize=9)
        ax.set_ylim(0, 16)
        ax.grid(axis="y", color=GRID, lw=1)
        ax.set_title(f"{G}: {len(p):,} points on stable ground", loc="left", fontweight="bold", fontsize=11, pad=8)
        ax.set_xlabel("ICESat-2 minus NASADEM (m), Jul-Sep")
        clean(ax)
    axs[0].set_ylabel("Share of points (%)")
    fig.suptitle("Datum check: the 24-27 m offset disappears once both are on the ellipsoid", x=0.012, y=0.985, ha="left", fontsize=13, fontweight="bold")
    fig.legend(*axs[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.005, 0.93), ncols=2, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(OUT / "p3_datum_check.png", dpi=170)


if __name__ == "__main__":
    bands()
    check()
