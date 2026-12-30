"""Phase 6: builds report/report.html from the result tables and prints it to PDF.

Every result is read from outputs/*.csv. Printing uses Microsoft Edge or Google
Chrome without a window (set BROWSER to its path if it is not found).
"""
import os
import subprocess
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT, REP = ROOT / "outputs", ROOT / "report"
G2 = ("Baltoro", "Biafo")
BROWSERS = (os.environ.get("BROWSER", ""), "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
            "C:/Program Files/Google/Chrome/Application/chrome.exe")
read = lambda n: pd.read_csv(OUT / f"{n}.csv")


def half_up(v, d):
    return Decimal(str(v)).quantize(Decimal(1).scaleb(-d), ROUND_HALF_UP)


def pm(v, e, d=2, sign="+"):
    return f"{half_up(v, d):{sign}} ± {half_up(e, d)}".replace("-", "−")


def values():
    c, r, t, p, s = read("p2_change"), read("p3_rates"), read("p4_trends"), read("p4_periods"), read("p5_same_period")
    co, st = read("p3_datum_check"), read("p2_biafo_strip_test").set_index("target")
    V = {}
    for g in G2:
        a = c[(c.glacier == g) & (c.period == "1991-2026")].set_index("what")
        q = r[(r.glacier == g) & (r.group == "trunk")].set_index("result")
        u = t[t.glacier == g].set_index("series")
        w = p[p.glacier == g].set_index("series")
        x = s[s.glacier == g].set_index("what")
        k = g[:3]
        V |= {f"{k}_area": pm(a.change["trunk"], a.error["trunk"]), f"{k}_area_rate": pm(a.rate_per_year["trunk"], a.rate_error["trunk"], 3),
              f"{k}_term": pm(a.change["main terminus"], a.error["main terminus"], 0),
              f"{k}_snow": pm(u.per_decade["snowfall_mwe"], u.ci95["snowfall_mwe"], 3),
              f"{k}_temp": pm(u.per_decade["summer_temp_c"], u.ci95["summer_temp_c"]),
              f"{k}_dT": f"{w.difference['summer_temp_c']:.2f} ({w.low95['summer_temp_c']:+.2f} to {w.high95['summer_temp_c']:+.2f})".replace("-", "−"),
              f"{k}_dS": f"{w.difference['snowfall_mwe']:+.2f} ({w.low95['snowfall_mwe']:+.2f} to {w.high95['snowfall_mwe']:+.2f})".replace("-", "−"),
              f"{k}_24": pm(*x[x.index.str.contains("Aug 2024")][["value", "ci95"]].iloc[0])}
        for n, key in (("A0", "A, penetration none, shared bands"), ("A1", "A, penetration Gardelle 2013, shared bands"),
                       ("B", "B, shared bands"), ("D0", "B minus A, penetration none"), ("D1", "B minus A, penetration Gardelle 2013")):
            V[f"{k}_{n}"] = pm(q.rate_m_yr[key], q.ci95[key])
            V[f"{k}_{n}w"] = pm(q.mwe_yr[key], q.mwe_ci95[key])
        V[f"{k}_Babs"] = pm(-q.rate_m_yr["B, shared bands"], q.ci95["B, shared bands"], sign="")
        V[f"{k}_cov"] = f"{q.area_covered_pct['B, shared bands']:.0f}%"
        d = co[co.glacier == g].set_index("step")
        V |= {f"{k}_raw": f"{abs(d.median_m['no datum step']):.1f}", f"{k}_same": f"{abs(d.median_m['same datum']):.1f}",
              f"{k}_nmad": f"{d.nmad_m['+ shift z']:.1f}"}
        z = r[(r.glacier == g) & (r.group == "stable ground")].iloc[0]
        V[f"{k}_stab"] = pm(z.rate_m_yr, z.ci95)
        m = r[(r.glacier == g) & (r.group == "surge tributaries")].set_index("result")
        V[f"{k}_sD"], V[f"{k}_scov"] = pm(m.rate_m_yr["B minus A, penetration Gardelle 2013"], m.ci95["B minus A, penetration Gardelle 2013"]), f"{m.area_covered_pct['B, shared bands']:.0f}%"
    L = c[(c["what"].str.startswith("Liligo")) & (c.unit == "m")].set_index("period")
    V |= {"lil_a": f"{L.change['1991-2000']:,.0f}", "lil_b": f"{-L.change['2010-2020']:,.0f}",
          "strip_area": f"{st.zone_km2[2026] - st.zone_km2[1991]:.2f}".replace("-", "−"), "strip_len": f"{st.length_m[2026] - st.length_m[1991]:.0f}".replace("-", "−")}
    return V


def main():
    html = (REP / "template.html").read_text(encoding="utf-8")
    for k, v in values().items():
        html = html.replace("{{" + k + "}}", v)
    assert "{{" not in html, html[html.index("{{"):][:60]
    page, pdf = REP / "report.html", REP / "skardu_glaciers_report.pdf"
    page.write_text(html, encoding="utf-8")
    exe = next(b for b in BROWSERS if b and Path(b).exists())
    old = pdf.stat().st_mtime if pdf.exists() else 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        subprocess.run([exe, "--headless", "--disable-gpu", f"--user-data-dir={tmp}", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf}", page.as_uri()], check=True, timeout=90, capture_output=True)
    assert pdf.exists() and pdf.stat().st_mtime > old, "PDF was not written"
    print(pdf, pdf.stat().st_size)


if __name__ == "__main__":
    main()
