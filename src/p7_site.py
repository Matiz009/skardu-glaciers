"""Phase 7: builds the static website in site/ from the result tables, outlines and composites.

Text comes from src/p7_template.html. Numbers are filled from outputs/*.csv (same values as the report).
"""
import json
import shutil

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from PIL import Image
from rasterio.windows import from_bounds
from shapely.geometry import box

from p6_report import OUT, ROOT, half_up, values

D, SITE = ROOT / "data" / "processed" / "outlines", ROOT / "site"
PLACES = {"biafo": ("biafo", 581520, 3950300), "baltoro": ("baltoro", 605400, 3950500), "liligo": ("baltoro", 610750, 3951012)}
W, H = 6000, 4500  # metres shown in the slider


def path(geom, x0, y1, k, close=True):
    """SVG path; x0, y1 is the top left corner in metres, k is metres per unit."""
    out = []
    for g in getattr(geom, "geoms", [geom]):
        if g.is_empty or g.geom_type not in ("Polygon", "LineString"):
            continue
        for r in ([g.exterior, *g.interiors] if g.geom_type == "Polygon" else [g]):
            pts = [f"{(x - x0) / k:.0f} {(y1 - y) / k:.0f}" for x, y in r.coords]
            out.append("M" + "L".join(pts) + ("Z" if close else ""))
    return "".join(out)


def images():
    lines = {}
    for name, (g, cx, cy) in PLACES.items():
        for y in (1991, 2026):
            with rasterio.open(D / f"{g}_{y}_rgb.tif") as f:
                w = from_bounds(cx - W / 2, cy - H / 2, cx + W / 2, cy + H / 2, f.transform).round_offsets().round_lengths()
                assert w.col_off >= 0 and w.row_off >= 0 and w.col_off + w.width <= f.width and w.row_off + w.height <= f.height, name
                a, b = f.read(window=w), f.window_bounds(w)
            Image.fromarray(np.moveaxis(a, 0, -1)).resize((1200, 900), Image.BICUBIC).save(SITE / f"{name}-{y}.jpg", quality=84, optimize=True)
            e = gpd.read_file(D / f"{g}_{y}_edit.gpkg")
            assert (e.status == "CHECKED").all()
            lines[f"{name}-{y}"] = path(e.union_all().boundary.intersection(box(*b)), b[0], b[3], 5, close=False)
    return lines


def place_map():
    x0, y1, k = 540000, 4000000, 100
    s = ""
    for g in ("biafo", "baltoro"):
        p = gpd.read_file(D / f"{g}_reference.gpkg", layer="parts").to_crs(32643)
        t = p.part == "trunk"
        for cls, q in (("trunk", p[t]), ("surge", p[~t])):
            m = q.union_all().buffer(60).simplify(110)
            parts = [i for i in getattr(m, "geoms", [m]) if i.area > 2e5]
            s += f'<path class="{cls}" d="{"".join(path(i, x0, y1, k) for i in parts)}"/>'
    c = gpd.GeoSeries(gpd.points_from_xy([75.633], [35.297]), crs=4326).to_crs(32643).iloc[0]
    pins = {n: [round((x - x0) / k), round((y1 - y) / k)] for n, (_, x, y) in PLACES.items()}
    return s, [round((c.x - x0) / k), round((y1 - c.y) / k)], pins


def bands():
    t = pd.read_csv(OUT / "p3_bands.csv")
    t = t[t.group == "trunk"]
    num = lambda v: None if pd.isna(v) else float(v)
    rows = [{"g": r.glacier, "band": int(r.band), "raw": [num(r.A_raw_m_yr), num(r.A_raw_ci)],
             "cor": [num(r.A_pen_m_yr), num(r.A_pen_ci)], "b": [num(r.B_m_yr), num(r.B_ci)]} for r in t.itertuples()]
    show = lambda p: "insufficient data" if p[0] is None else f"{half_up(p[0], 2):+} ± {half_up(p[1], 2)}".replace("-", "−")
    html = "".join(f"<tr><th scope=row>{r['g']}, {r['band']:,}–{r['band'] + 500:,} m</th><td>{show(r['raw'])}</td><td>{show(r['cor'])}</td><td>{show(r['b'])}</td></tr>" for r in rows)
    return rows, html


def main():
    SITE.mkdir(exist_ok=True)
    c = pd.read_csv(OUT / "p1_composites.csv")
    day = lambda s: pd.Timestamp(s).strftime("%B %Y").replace(" 0", " ")
    dates = {}
    for n, (g, *_) in PLACES.items():
        for y in (1991, 2026):
            r = c[(c.glacier.str.lower() == g) & (c.target == y)].iloc[0]
            d = r.dates.split()
            dates[f"{n}-{y}"] = f"{r.scenes} images, {day(d[0])} to {day(d[-1])}"
    lines, (shapes, skardu, pins), (rows, table) = images(), place_map(), bands()
    V = values() | {"map": shapes, "skardu_x": str(skardu[0]), "skardu_y": str(skardu[1]), "table": table,
                    "line_1991": lines["biafo-1991"], "line_2026": lines["biafo-2026"],
                    "dates_1991": dates["biafo-1991"], "dates_2026": dates["biafo-2026"],
                    "data": json.dumps({"lines": lines, "dates": dates, "pins": pins, "bands": rows}, separators=(",", ":"))}
    for k in ("term", "area"):  # Biafo lost ice in both, so the text says "back" and "shrank"
        assert V[f"Bia_{k}"].startswith("−")
        V[f"Bia_{k}abs"] = V[f"Bia_{k}"][1:]
    html = (ROOT / "src" / "p7_template.html").read_text(encoding="utf-8")
    for a, b in V.items():
        html = html.replace("{{" + a + "}}", b if a == "data" else b.replace(" ± ", "\u00a0±\u00a0"))
    assert "{{" not in html, html[html.index("{{"):][:60]
    (SITE / "index.html").write_text(html, encoding="utf-8")
    shutil.copy(ROOT / "report" / "skardu_glaciers_report.pdf", SITE)
    for f in sorted(SITE.iterdir()):
        print(f.name, f"{f.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
