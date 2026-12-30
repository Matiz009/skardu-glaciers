"""Phase 4: robustness of the main trends, and the climate chart."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from p3_charts import BLUE, GRID, MUTED, ORANGE, clean
from p4_trends import OUT, trend


def robust(y):
    R = []
    for G, d in y.groupby("glacier"):
        t = d.year.values.astype(float)
        for c in ("summer_temp_c", "snowfall_mwe"):
            v = d[c].values
            one = [trend(np.delete(t, i), np.delete(v, i)) for i in range(len(t))]
            row = {"glacier": G, "series": c, "leave1_min": min(o["per_decade"] for o in one),
                   "leave1_max": max(o["per_decade"] for o in one), "leave1_detectable_of_37": sum(o["detectable"] for o in one)}
            for a, b in ((1995, 2026), (2000, 2026), (1990, 2018)):
                k = (t >= a) & (t <= b)
                r = trend(t[k], v[k])
                row[f"{a}-{b}"] = f"{r['per_decade']:+.3f}±{r['ci95']:.3f}"
            row["highest"], row["lowest"] = str(t[np.argsort(-v)[:3]].astype(int)), str(t[np.argsort(v)[:3]].astype(int))
            R.append(row)
    R = pd.DataFrame(R).round(4)
    R.to_csv(OUT / "p4_robustness.csv", index=False)
    print(R.T.to_string())


def chart(y, tr):
    fig, axs = plt.subplots(2, 2, figsize=(11, 6.8), sharex=True)
    rows = (("summer_temp_c", ORANGE, "Summer temperature, Jun-Aug (°C)", "°C", 2), ("snowfall_mwe", BLUE, "Snowfall, Oct-Sep (m water equivalent)", "m", 3))
    for i, (c, col, lab, unit, nd) in enumerate(rows):
        lim = {}
        for j, G in enumerate(("Baltoro", "Biafo")):
            ax, d = axs[i, j], y[y.glacier == G]
            r = tr[(tr.glacier == G) & (tr.series == c)].iloc[0]
            ax.axvspan(2018.5, 2026.5, color="#f1f1f1", lw=0, zorder=0)
            ax.plot(d.year, d[c], color=col, lw=2, solid_capstyle="round", solid_joinstyle="round", zorder=3)
            s = stats.linregress(d.year, d[c])
            ax.plot(d.year, s.intercept + s.slope * d.year, color=MUTED, lw=1.5, ls=(0, (6, 4)), zorder=2)
            ax.grid(axis="y", color=GRID, lw=1)
            note = "" if r.detectable else " (no detectable change)"
            ax.set_title(f"{G}: {r.per_decade:+.{nd}f} ± {r.ci95:.{nd}f} {unit} per decade{note}", loc="left", fontsize=10.5, fontweight="bold")
            clean(ax)
            lo, hi = d[c].min(), d[c].max()
            lim[j] = (lo, hi)
            if j == 0:
                ax.set_ylabel(lab)
        span = max(h - l for l, h in lim.values()) * 1.15
        for j, (l, h) in lim.items():
            axs[i, j].set_ylim((l + h - span) / 2, (l + h + span) / 2)
    axs[0, 0].text(2022.5, axs[0, 0].get_ylim()[0], "Thickness\nPeriod B", ha="center", va="bottom", fontsize=8.5, color=MUTED)
    axs[1, 0].set_xlim(1989.5, 2026.5)
    fig.suptitle("Warmer recent summers and less snow than in the 1990s, but the trends depend on the start year", x=0.012, y=0.985, ha="left", fontsize=13, fontweight="bold")
    fig.text(0.012, 0.012, "ERA5-Land reanalysis, 1990-2026, averaged over each glacier. Dashed: linear trend, ± is the 95% confidence interval. "
             "Within a row, both panels span the same range\nbut start at different values. Grid cells are about 10 km wide, which is coarse for steep mountains. No trend here is detectable from 1995 or 2000 onwards.", fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))
    fig.savefig(OUT / "p4_climate.png", dpi=170)


if __name__ == "__main__":
    y = pd.read_csv(OUT / "p4_yearly.csv")
    robust(y)
    chart(y, pd.read_csv(OUT / "p4_trends.csv"))
