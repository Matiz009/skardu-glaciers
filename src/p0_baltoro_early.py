"""Phase 0: earliest target year with 3+ usable Baltoro scenes, 1984-1997."""
from concurrent.futures import ThreadPoolExecutor

import ee
import pandas as pd

import p0_scenes as p

L5, L4 = "LANDSAT/LT05/C02/T1_L2", "LANDSAT/LT04/C02/T1_L2"

ee.Initialize(project=p.PROJECT)
# query() spans target +/- 2 years, so these centres cover 1984-1998 once each
jobs = [("Baltoro", t, c) for t in (1986, 1991, 1996) for c in (L5, L4)]
with ThreadPoolExecutor(6) as ex:
    df = pd.DataFrame([{**r, "sensor": j[2][8:12]} for j, part in
                       zip(jobs, ex.map(p.query, jobs)) for r in part])
for c in ("cloud", "cover", "term_cloud", "term_cover"):
    df[c] = (pd.to_numeric(df[c]) * 100).round(1)
df["usable"] = (df.cover >= p.MIN_COVER) & (df.cloud <= p.MAX_CLOUD)
df["year"] = df.date.str[:4].astype(int)
df = df.sort_values("date")
df.to_csv(p.OUT.with_name("p0_baltoro_early.csv"), index=False)
print("all scenes by year/sensor:\n", df.groupby(["year", "sensor"]).size().to_string())
print(df[df.cover >= 90][["date", "sensor", "path", "cloud", "cover", "term_cloud",
                          "usable"]].to_string(index=False))
u = df[df.usable]
for t in range(1986, 1997):
    w = u[u.year.between(t - 2, t + 2)]
    print(t, "L5 only:", (w.sensor == "LT05").sum(), " L4+L5:", len(w))
