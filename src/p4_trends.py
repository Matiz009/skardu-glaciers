"""Phase 4: climate trends 1990-2026 and the two thickness periods compared.

Main series (chosen before results): June-August temperature, and snowfall summed
over October-September (year = the September). Others are context only.
Trend: least squares, standard error widened for lag-1 autocorrelation; Theil-Sen
slope and Mann-Kendall p as cross-checks. Change: 2019-2026 minus 2000-2018 (no overlap).
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
SERIES = {"summer_temp_c": "main", "snowfall_mwe": "main", "summer_temp_may_sep_c": "context",
          "winter_snowfall_nov_apr_mwe": "context", "precip_mwe": "context", "snow_fraction": "context"}


def yearly():
    d = pd.read_csv(OUT / "p4_monthly.csv")
    y, m = d.month.str[:4].astype(int), d.month.str[5:].astype(int)
    d = d.assign(m=m, year=y + (m >= 10))
    d = d[d.year.between(1990, 2026)]
    assert (d.groupby(["glacier", "year"]).size() == 12).all()
    g = lambda q, c, f: q.groupby(["glacier", "year"])[c].agg(f)
    r = pd.DataFrame({"summer_temp_c": g(d[d.m.isin([6, 7, 8])], "temp_c", "mean"),
                      "snowfall_mwe": g(d, "snowfall_mwe", "sum"),
                      "summer_temp_may_sep_c": g(d[d.m.between(5, 9)], "temp_c", "mean"),
                      "winter_snowfall_nov_apr_mwe": g(d[(d.m >= 11) | (d.m <= 4)], "snowfall_mwe", "sum"),
                      "precip_mwe": g(d, "precip_mwe", "sum")})
    r["snow_fraction"] = r.snowfall_mwe / r.precip_mwe
    return r.reset_index()


def trend(t, v):
    n = len(t)
    s = stats.linregress(t, v)
    e = v - s.intercept - s.slope * t
    rho = max(np.corrcoef(e[:-1], e[1:])[0, 1], 0)
    ne = n * (1 - rho) / (1 + rho)
    se = s.stderr * np.sqrt((n - 2) / max(ne - 2, 1))
    ci = stats.t.ppf(.975, max(ne - 2, 1)) * se
    ts = stats.theilslopes(v, t)
    return {"per_decade": 10 * s.slope, "ci95": 10 * ci, "detectable": abs(s.slope) > ci, "lag1": rho,
            "theil_sen": 10 * ts[0], "ts_low": 10 * ts[2], "ts_high": 10 * ts[3], "mk_p": stats.kendalltau(t, v).pvalue}


def main():
    y = yearly()
    y.round(4).to_csv(OUT / "p4_yearly.csv", index=False)
    T, C = [], []
    for G, d in y.groupby("glacier"):
        t = d.year.values.astype(float)
        for c, role in SERIES.items():
            v = d[c].values
            T.append({"glacier": G, "series": c, "role": role, "mean": v.mean(), **trend(t, v)})
            a, b = v[(t >= 2000) & (t <= 2018)], v[t >= 2019]
            w = stats.ttest_ind(b, a, equal_var=False).confidence_interval()
            C.append({"glacier": G, "series": c, "role": role, "mean_2000_2018": a.mean(), "mean_2019_2026": b.mean(),
                      "difference": b.mean() - a.mean(), "low95": w.low, "high95": w.high, "detectable": w.low * w.high > 0})
    for n, x in (("trends", T), ("periods", C)):
        x = pd.DataFrame(x).round(4)
        x.to_csv(OUT / f"p4_{n}.csv", index=False)
        print(f"\n{n}\n" + x.to_string(index=False))


if __name__ == "__main__":
    main()
