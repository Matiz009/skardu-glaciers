"""Phase 5: our results recalculated over the periods and regions other studies used."""
import warnings

import numpy as np
import pandas as pd

from p3_rates import BOOT, OUT, load, rate_b, solve
from p4_trends import trend

warnings.filterwarnings("ignore")
BANDS = {"Baltoro": [4000, 4500, 5000, 5500], "Biafo": [3500, 4000, 4500, 5000, 5500]}
rng = np.random.default_rng(7)
R = []
h = pd.read_csv(OUT / "p3_hypsometry.csv")
for G, bands in BANDS.items():
    ar = h[(h.glacier == G) & (h.part == "trunk")].set_index("band").area_km2[bands].values
    c0 = load(G)
    c0 = c0[(c0.group == "trunk") & c0.band.isin(bands)]
    for name, end in (("to Sep 2026", "2027"), ("to Aug 2024", "2024-09-01")):
        c = c0[c0.date < end].reset_index(drop=True)
        b, X, y, cell, n, hub = rate_b(c, bands)
        w = lambda v: (v[:len(bands)] * ar).sum() / ar.sum()
        pid, up = pd.factorize(c.pas)
        bs = [w(solve(X, y, cell, np.bincount(rng.integers(0, len(up), len(up)), minlength=len(up))[pid] * hub, n)[0]) for _ in range(BOOT)]
        se = np.std(bs)
        R.append({"glacier": G, "what": f"thickness, {c.date.min():%b %Y} {name}", "value": .85 * w(b),
                  "ci95": 1.96 * np.hypot(.85 * se, .06 * w(b)), "unit": "m w.e./yr"})
m = pd.read_csv(OUT / "p4_monthly.csv")
m["y"], m["mo"] = m.month.str[:4].astype(int), m.month.str[5:].astype(int)
for G, d in m.groupby("glacier"):
    for a, b in ((2000, 2024), (2000, 2026)):
        q = d[d.y.between(a, b if b < 2026 else 2025)]
        s = d[d.y.between(a, b) & d.mo.isin([6, 7, 8])]
        for n, v, u in (("JJA temperature", s.groupby("y").temp_c.mean(), "C/decade"), ("JJA precipitation", s.groupby("y").precip_mwe.sum(), "m/decade"),
                        ("calendar-year precipitation", q.groupby("y").precip_mwe.sum(), "m/decade")):
            r = trend(v.index.values.astype(float), v.values)
            R.append({"glacier": G, "what": f"{n} {v.index.min()}-{v.index.max()}", "value": r["per_decade"], "ci95": r["ci95"], "unit": u})
R = pd.DataFrame(R).round(3)
R.to_csv(OUT / "p5_same_period.csv", index=False)
print(R.to_string(index=False))
a = pd.read_csv(OUT / "p2_change.csv")
print(a.to_string())
