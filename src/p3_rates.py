"""Phase 3: elevation change rates per 500 m band, periods A and B, with uncertainty.

A: ICESat-2 (Dec-Apr, 2019-2021) minus NASADEM (Feb 2000), same season, divided by
   the time between them. With penetration P the 2000 surface is NASADEM + P.
B: trend within ICESat-2 (all seasons): robust regression with one level per 500 m
   cell, one rate per band and a seasonal cycle that varies with height.
Points are first reduced to one median per cell and pass. Confidence intervals
(95 %) resample whole passes, jointly for A and B because they share passes.
Minimum data per band was fixed before the results were seen.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
T0 = 2000 + 46 / 366  # SRTM flight, 11-22 February 2000
CELL, BAND, BOOT = 500, 500, 500
MIN_A = {"passes": 5, "cells": 30}
MIN_B = {"passes": 20, "years": 6, "repeat_cells": 25}
# doi.org/10.5194/tc-7-1263-2013: Karakoram C-band penetration 3.4 m (sec. 5.1),
# error 1.5 m (sec. 3.4); it also quotes 2.4 +/- 0.3 m from Kaeaeb et al. (2012)
PEN = {"none": (0.0, 0.0), "Gardelle 2013": (3.4, 1.5), "Kaab 2012": (2.4, 0.3)}
RHO, RHO_SE = 0.85, 0.06
nmad = lambda v: 1.4826 * np.median(np.abs(v - np.median(v)))


def load(G):
    d = pd.read_parquet(ROOT / "data" / "processed" / f"p3_{G.lower()}_points.parquet")
    d = d[d.srtm].copy()
    d["group"] = np.where(d.stable & (d.part == ""), "stable", np.where(d.part == "trunk", "trunk", "surge tributaries"))
    d["band"] = (d.z_dem // BAND * BAND).astype(int)
    k = d.groupby(["group", "band"]).dh
    med = k.transform("median")
    d = d[(d.dh - med).abs() < 5 * (1.4826 * (d.dh - med).abs().groupby([d.group, d.band]).transform("median"))]
    d["cell"] = (d.x // CELL).astype(int) * 100000 + (d.y // CELL).astype(int)
    d["pas"] = d.date.dt.strftime("%Y%m%d") + "_" + d.rgt
    c = d.groupby(["group", "band", "cell", "pas"]).agg(
        dh=("dh", "median"), n=("dh", "size"), date=("date", "first"), z=("z_dem", "median")).reset_index()
    c = c[c.n >= 3]
    c["t"] = c.date.dt.year + (c.date.dt.day_of_year - 1) / 365.25
    return c


def rate_a(c, w, bands, months):
    """Mean height difference per band and mean date."""
    s = c.t.between(2018.9, 2022) & c.date.dt.month.isin(months)
    a = c[s]
    ww = w[s.values]
    ix = pd.Categorical(a.band, categories=bands).codes
    n = np.bincount(ix, ww, len(bands))
    with np.errstate(all="ignore"):
        return np.bincount(ix, ww * a.dh.values, len(bands)) / n, np.bincount(ix, ww * a.t.values, len(bands)) / n


def design(c, bands, zmid):
    t, z = c.t.values, (c.z.values - zmid) / 1000
    X = [np.where(c.band.values == b, t - 2022.5, 0) for b in bands]
    for f in (np.cos, np.sin):
        X += [f(2 * np.pi * t), z * f(2 * np.pi * t)]
    return np.column_stack(X)


def solve(X, y, cell, w, n):
    sw = np.maximum(np.bincount(cell, w, n), 1e-12)
    dm = lambda v: v - (np.bincount(cell, w * v, n) / sw)[cell]
    Xd, yd = np.column_stack([dm(v) for v in X.T]), dm(y)
    b = np.linalg.lstsq(Xd * np.sqrt(w)[:, None], yd * np.sqrt(w), rcond=None)[0]
    return b, yd - Xd @ b


def rate_b(c, bands):
    X, y = design(c, bands, 4750), c.dh.values.astype(float)
    cell, u = pd.factorize(c.cell)
    w = np.ones(len(y))
    for _ in range(10):  # Huber weights
        b, r = solve(X, y, cell, w, len(u))
        s = max(nmad(r[w > 0]), .1)
        w = np.minimum(1, 1.5 * s / np.maximum(np.abs(r), 1e-9)) * (np.abs(r) < 6 * s)
    return b, X, y, cell, len(u), w


def run(G, group, area, dz_se, rng):
    c = load(G)
    c = c[c.group == group].reset_index(drop=True)
    bands = sorted(area)
    c = c[c.band.isin(bands)].reset_index(drop=True)
    winter, summer = [12, 1, 2, 3, 4], [7, 8, 9]
    A = c[c.t.between(2018.9, 2022) & c.date.dt.month.isin(winter)]
    na = A.groupby("band").agg(passes=("pas", "nunique"), cells=("cell", "nunique")).reindex(bands, fill_value=0)
    rep = c.groupby(["band", "cell"]).pas.nunique().ge(3).groupby("band").sum().reindex(bands, fill_value=0)
    nb = c.groupby("band").agg(passes=("pas", "nunique"), years=("t", lambda v: v.astype(int).nunique())).reindex(bands, fill_value=0)
    ok_a = ((na.passes >= MIN_A["passes"]) & (na.cells >= MIN_A["cells"])).values
    ok_b = ((nb.passes >= MIN_B["passes"]) & (nb.years >= MIN_B["years"]) & (rep >= MIN_B["repeat_cells"])).values
    one = np.ones(len(c))
    a0, ta = rate_a(c, one, bands, winter)
    s0, ts = rate_a(c, one, bands, summer)
    use = c.band.isin(np.array(bands)[ok_b]).values
    cb, bb = c[use].reset_index(drop=True), list(np.array(bands)[ok_b])
    b, X, y, cell, ncell, hub = rate_b(cb, bb)
    b0 = np.full(len(bands), np.nan)
    b0[ok_b] = b[:len(bb)]
    pid, up = pd.factorize(c.pas)
    pb = pid[use]
    Ab, Sb, Bb = [], [], []
    for _ in range(BOOT):
        m = np.bincount(rng.integers(0, len(up), len(up)), minlength=len(up)).astype(float)
        Ab.append(rate_a(c, m[pid], bands, winter)[0])
        Sb.append(rate_a(c, m[pid], bands, summer)[0])
        v = np.full(len(bands), np.nan)
        v[ok_b] = solve(X, y, cell, m[pb] * hub, ncell)[0][:len(bb)]
        Bb.append(v)
    Ab, Sb, Bb = map(np.array, (Ab, Sb, Bb))
    ar = np.array([area[k] for k in bands])
    out_band, out = [], []
    for i, k in enumerate(bands):
        yr = ta[i] - T0
        out_band.append({"glacier": G, "group": group, "band": k, "area_km2": ar[i],
                         "A_passes": na.passes.iloc[i], "A_cells": na.cells.iloc[i], "B_passes": nb.passes.iloc[i],
                         "B_repeat_cells": rep.iloc[i], "A_enough": ok_a[i], "B_enough": ok_b[i],
                         "A_raw_m_yr": a0[i] / yr if ok_a[i] else np.nan,
                         "A_raw_ci": 1.96 * np.nanstd(Ab[:, i]) / yr if ok_a[i] else np.nan,
                         "A_pen_m_yr": (a0[i] - 3.4) / yr if ok_a[i] else np.nan,
                         "A_pen_ci": 1.96 * np.hypot(np.nanstd(Ab[:, i]), 1.5) / yr if ok_a[i] else np.nan,
                         "B_m_yr": b0[i], "B_ci": 1.96 * np.nanstd(Bb[:, i]) if ok_b[i] else np.nan})
    both = ok_a & ok_b

    def wide(v, mask):
        v = np.atleast_2d(v)[:, mask]
        q = np.where(np.isfinite(v), ar[mask], 0)
        return np.nansum(v * q, 1) / q.sum(1)

    def add(name, val, se, mask, extra=""):
        we = val * RHO
        out.append({"glacier": G, "group": group, "result": name, "rate_m_yr": val, "ci95": 1.96 * se,
                    "mwe_yr": we, "mwe_ci95": 1.96 * np.hypot(se * RHO, val * RHO_SE), "area_covered_pct": 100 * ar[mask].sum() / ar.sum(),
                    "bands": " ".join(str(bands[i]) for i in np.flatnonzero(mask)), "note": extra})

    for name, mask in (("own bands", None), ("shared bands", both)):
        ma, mb = (ok_a, ok_b) if mask is None else (both, both)
        if not ma.any() or not mb.any():
            continue
        yr = wide(ta, ma)[0] - T0
        A0, As = wide(a0, ma)[0] / yr, np.nanstd(wide(Ab, ma)) / yr
        for p, (pv, ps) in PEN.items():
            add(f"A, penetration {p}, {name}", A0 - pv / yr, np.sqrt(As ** 2 + (dz_se / yr) ** 2 + (ps / yr) ** 2), ma)
        B0, Bs = wide(b0, mb)[0], np.nanstd(wide(Bb, mb))
        add(f"B, {name}", B0, Bs, mb)
        if name == "shared bands":
            D = wide(Bb, mb) - wide(Ab, ma) / yr
            for p, (pv, ps) in PEN.items():
                add(f"B minus A, penetration {p}", B0 - (A0 - pv / yr),
                    np.sqrt(np.nanstd(D) ** 2 + (dz_se / yr) ** 2 + (ps / yr) ** 2), both)
            ys = wide(ts, ma)[0] - T0
            add("A check, Jul-Sep, no penetration", wide(s0, ma)[0] / ys, np.nanstd(wide(Sb, ma)) / ys, ma)
    return out_band, out


def main():
    rng = np.random.default_rng(42)
    hyp = pd.read_csv(OUT / "p3_hypsometry.csv")
    hyp["group"] = np.where(hyp.part == "trunk", "trunk", "surge tributaries")
    se = pd.read_csv(OUT / "p3_coregistration.csv").set_index("glacier").stable_median_se_m
    B, R = [], []
    for G in ("Baltoro", "Biafo"):
        for group in ("trunk", "surge tributaries"):
            area = hyp[(hyp.glacier == G) & (hyp.group == group)].groupby("band").area_km2.sum().to_dict()
            b, r = run(G, group, area, se[G], rng)
            B += b
            R += r
        # method test: ground that should not change
        c = load(G)
        c = c[c.group == "stable"].reset_index(drop=True)
        c["band"] = 0
        b, X, y, cell, n, hub = rate_b(c, [0])
        pid, up = pd.factorize(c.pas)
        bs = [solve(X, y, cell, np.bincount(rng.integers(0, len(up), len(up)), minlength=len(up))[pid] * hub, n)[0][0] for _ in range(BOOT)]
        R.append({"glacier": G, "group": "stable ground", "result": "B, should be zero", "rate_m_yr": b[0], "ci95": 1.96 * np.std(bs)})
    B, R = pd.DataFrame(B).round(3), pd.DataFrame(R).round(3)
    B.to_csv(OUT / "p3_bands.csv", index=False)
    R.to_csv(OUT / "p3_rates.csv", index=False)
    print(B.to_string(index=False), "\n")
    print(R.drop(columns=["note"]).to_string(index=False))


if __name__ == "__main__":
    main()
