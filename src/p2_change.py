"""Phase 2: area and terminus change from the reviewed outlines.

Area = edited outline inside the edit zone + fixed RGI 7.0 outline outside it.
Area error: half a pixel (15 m) times the length of the edited margin (fixed cuts
and tributary mouths excluded). Errors of two dates are combined in quadrature.
Terminus: mean ice length on parallel lines in a fixed band (box method); on
Liligo, length along one centre line. Position error 30 m (one pixel) per date,
because lines were only moved where the edge shifted by more than one pixel.
Sensitivity: Biafo is repeated with the plant-covered east strip kept as ice.
Rates use the mean date of the scenes in each composite.
"""
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import from_bounds
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from p2_ai_edits import CUTS
from p2_drafts import YEARS

ROOT = Path(__file__).resolve().parents[1]
D, OUT = ROOT / "data" / "processed" / "outlines", ROOT / "outputs"
HALF, POSITION = 15.0, 30.0
# start point, flow direction, half width of the band (m), set before measuring
BAND = {"Baltoro": ((606400, 3951300), (-0.80, -0.60), 400),
        "Biafo": ((581170, 3952250), (0.42, -0.91), 500)}
LILIGO = LineString([(610850, 3947000), (610700, 3949000), (610420, 3949750), (610380, 3950500),
                     (610520, 3951300), (610640, 3951900), (610900, 3952600), (611030, 3953060)])


def mean_dates():
    d = pd.read_csv(OUT / "p1_scenes_used.csv", parse_dates=["date"])
    d = d[d.used]
    t = d.date.dt.year + (d.date.dt.day_of_year - 1) / 365.25
    return t.groupby([d.glacier, d.target]).mean()


def verdict(change, err):
    if abs(change) <= err:
        return "no detectable change"
    return "loss" if change < 0 else "gain"


def band_length(G, ice):
    (x0, y0), (ux, uy), half = BAND[G]
    return np.mean([ice.intersection(LineString([
        (x0 - uy * o, y0 + ux * o), (x0 - uy * o + 6000 * ux, y0 + ux * o + 6000 * uy)])).length
        for o in np.arange(-half, half + 1, 50)])


def biafo_strip_test(lines):
    """Biafo with the east strip put back as ice (it may hide buried ice)."""
    rgi = unary_union(gpd.read_file(D / "rgi_originals" / "biafo_1991_edit.gpkg").geometry)
    rows = []
    for y in YEARS:
        strip = [Polygon(p) for n, _, p in CUTS["biafo", y] if n.startswith("east")]
        ice = unary_union([lines["Biafo", y], *[s.intersection(rgi) for s in strip]])
        rows.append({"target": y, "zone_km2": ice.area / 1e6, "length_m": band_length("Biafo", ice),
                     "zone_km2_main": lines["Biafo", y].area / 1e6,
                     "length_m_main": band_length("Biafo", lines["Biafo", y])})
    return pd.DataFrame(rows)


def terminus_map(lines):
    colors = dict(zip(YEARS, plt.cm.viridis(np.linspace(0, .95, 5))))
    views = [("Biafo", "Biafo terminus", (580800, 3949000, 583300, 3951400)),
             ("Baltoro", "Baltoro terminus", (604000, 3949200, 606800, 3951900)),
             ("Baltoro", "Liligo (surge-type tributary)", (609600, 3948900, 611900, 3953300))]
    fig, ax = plt.subplots(1, 3, figsize=(21, 9))
    for a, (G, name, b) in zip(ax, views):
        with rasterio.open(ROOT / "data" / "raw" / "composites" / f"{G.lower()}_2026.tif") as f:
            im = f.read(3, window=from_bounds(*b, f.transform)).astype(float)
        a.imshow(im, cmap="Greys_r", extent=[b[0], b[2], b[1], b[3]], alpha=.55)
        for y in YEARS:
            gpd.GeoSeries([lines[G, y]]).boundary.plot(ax=a, color=colors[y], lw=5 - YEARS.index(y) * .8, label=str(y))
        a.set_xlim(b[0], b[2]), a.set_ylim(b[1], b[3]), a.set_title(name)
        a.plot([b[0] + 150, b[0] + 650], [b[1] + 130] * 2, "k", lw=4)
        a.text(b[0] + 150, b[1] + 180, "500 m")
        a.set_xticks([]), a.set_yticks([])
    ax[0].legend(title="Outline")
    fig.suptitle("Outlines drawn by AI, reviewed by the author. Background: 2026 Landsat composite, near infrared")
    fig.tight_layout()
    fig.savefig(OUT / "p2_terminus_map.jpg", dpi=80)


def main():
    when = mean_dates()
    area, term, lines = [], [], {}
    for G in ("Baltoro", "Biafo"):
        ref = D / f"{G.lower()}_reference.gpkg"
        rgi = gpd.read_file(ref, layer="rgi7_outline").geometry[0]
        zone = gpd.read_file(ref, layer="edit_zone").geometry[0]
        parts = gpd.read_file(ref, layer="parts").set_index("part").geometry
        mouths = unary_union(gpd.read_file(ref, layer="tributary_mouths").geometry).buffer(60)
        trunk = parts["trunk"]
        # parts have pixel edges: widen tributaries by a pixel away from the trunk
        region = {k: g.buffer(30).difference(trunk) for k, g in parts.items() if k != "trunk"}
        trib = unary_union(list(region.values()))
        cut = lambda s, k: s.difference(trib) if k == "trunk" else s.intersection(region[k])
        fixed = rgi.difference(zone)
        for y in YEARS:
            e = gpd.read_file(D / f"{G.lower()}_{y}_edit.gpkg")
            assert (e.status == "CHECKED").all() and e.is_valid.all(), (G, y)
            ice = unary_union(e.geometry)
            assert ice.difference(zone.buffer(1)).area < 1
            lines[G, y] = ice
            for k in ["trunk", *region]:
                s = cut(ice, k)
                if s.area < 1e4:
                    continue  # part lies outside the edit zone: fixed by design
                edge = s.boundary.difference(zone.boundary.buffer(2)).difference(mouths)
                area.append({"glacier": G, "part": k, "target": y, "date": when[G, y],
                             "area_km2": (cut(fixed, k).area + s.area) / 1e6, "zone_km2": s.area / 1e6,
                             "error_km2": edge.length * HALF / 1e6})
            term.append({"glacier": G, "front": "main terminus", "target": y, "date": when[G, y],
                         "length_m": band_length(G, ice)})
            if G == "Baltoro":
                term.append({"glacier": G, "front": "Liligo (surge-type)", "target": y, "date": when[G, y],
                             "length_m": ice.intersection(LILIGO).length})
    A, T = pd.DataFrame(area), pd.DataFrame(term)
    rows = []
    for keys, val, err in ((["glacier", "part"], "area_km2", None), (["glacier", "front"], "length_m", POSITION)):
        for k, g in (A if err is None else T).groupby(keys, sort=False):
            g = g.set_index("target")
            for a, b in [*zip(YEARS, YEARS[1:]), (YEARS[0], YEARS[-1])]:
                c = g[val][b] - g[val][a]
                s = np.hypot(g.error_km2[a], g.error_km2[b]) if err is None else err * 2 ** .5
                n = g.date[b] - g.date[a]
                rows.append({"glacier": k[0], "what": k[1], "unit": "km2" if err is None else "m",
                             "period": f"{a}-{b}", "years": n, "change": c, "error": s, "rate_per_year": c / n,
                             "rate_error": s / n, "result": verdict(c, s)})
    C = pd.DataFrame(rows)
    A.round(3).to_csv(OUT / "p2_area.csv", index=False)
    T.round(1).to_csv(OUT / "p2_terminus.csv", index=False)
    C.round(4).to_csv(OUT / "p2_change.csv", index=False)
    S = biafo_strip_test(lines)
    S.round(3).to_csv(OUT / "p2_biafo_strip_test.csv", index=False)
    terminus_map(lines)
    print(S.round(2).to_string(index=False), "\n")
    print(A.round(3).to_string(index=False), "\n\n", T.round(1).to_string(index=False), "\n")
    print(C.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
