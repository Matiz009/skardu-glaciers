"""Phase 3: attempts to break the period B result (trunks only)."""
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from p3_rates import OUT, load, rate_b

warnings.filterwarnings("ignore")
BANDS = {"Baltoro": [4000, 4500, 5000, 5500], "Biafo": [3500, 4000, 4500, 5000, 5500]}


def total(c, bands, ar):
    b = rate_b(c[c.band.isin(bands)].reset_index(drop=True), bands)[0][:len(bands)]
    return (b * ar).sum() / ar.sum(), b


def run(G):
    h = pd.read_csv(OUT / "p3_hypsometry.csv")
    h = h[(h.glacier == G) & (h.part == "trunk")].set_index("band").area_km2
    bands = BANDS[G]
    ar = h[bands].values
    c0 = load(G)
    st, c = c0[c0.group == "stable"], c0[c0.group == "trunk"].reset_index(drop=True)
    yr, mo = c.date.dt.year, c.date.dt.month
    R = []
    add = lambda n, v, b=None: R.append({"glacier": G, "test": n, "rate_m_yr": v, **({f"b{k}": x for k, x in zip(bands, b)} if b is not None else {})})
    add("main", *total(c, bands, ar))
    for n, m in (("Jan-Mar", [1, 2, 3]), ("Apr-Jun", [4, 5, 6]), ("Jul-Sep", [7, 8, 9]), ("Oct-Dec", [10, 11, 12])):
        # one season: no seasonal cycle needed, plain trend with cell levels
        s = c[mo.isin(m) & c.band.isin(bands)].reset_index(drop=True)
        s = s.assign(t0=s.t)
        from p3_rates import solve
        X = np.column_stack([np.where(s.band == b, s.t - 2022.5, 0) for b in bands])
        cell, u = pd.factorize(s.cell)
        w = np.ones(len(s))
        for _ in range(10):
            b, r = solve(X, s.dh.values.astype(float), cell, w, len(u))
            sc = max(1.4826 * np.median(np.abs(r)), .1)
            w = np.minimum(1, 1.5 * sc / np.maximum(np.abs(r), 1e-9)) * (np.abs(r) < 6 * sc)
        add(f"only {n}", (b * ar).sum() / ar.sum(), b)
    for y in range(2018, 2027):
        add(f"without {y}", *total(c[yr != y], bands, ar))
    # same cells, same calendar quarter: 2019-2021 against 2024-2026
    q = (mo - 1) // 3
    for name, d in (("trunk", c), ("stable", st)):
        q = (d.date.dt.month - 1) // 3
        g = d.assign(q=q, e=np.where(d.t < 2022, 0, np.where(d.t >= 2024, 1, 2)))
        g = g[g.e < 2].groupby(["band", "cell", "q", "e"]).agg(dh=("dh", "median"), t=("t", "mean")).unstack("e").dropna()
        v = (g["dh"][1] - g["dh"][0]) / (g["t"][1] - g["t"][0])
        if name == "stable":
            add(f"matched cells, stable ground (n={len(v)})", v.median())
        else:
            m = v.groupby("band").median().reindex(bands)
            add(f"matched cells and season, 2024-26 minus 2019-21 (n={len(v)})", (m * ar).sum() / ar.sum(), m.values)
    Y = c[c.band.isin(bands)].groupby(["band", yr]).agg(dh=("dh", "median"), passes=("pas", "nunique"), cells=("cell", "nunique")).unstack("band")
    return R, G, Y


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(run, BANDS))
    t = pd.DataFrame([r for x in res for r in x[0]]).round(3)
    t.to_csv(OUT / "p3_stress.csv", index=False)
    print(t.to_string(index=False))
    for _, G, Y in res:
        print("\n", G, "median height above NASADEM by year (m), passes\n", Y[["dh", "passes"]].round(1).to_string())
