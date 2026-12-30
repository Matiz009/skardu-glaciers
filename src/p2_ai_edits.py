"""Phase 2: outline edits drawn by AI from the composites, for review.

NOT hand-checked. Starts from the RGI 7.0 drafts in outlines/rgi_originals and
removes the areas below, placed by eye on enlarged SWIR/NIR/red images. A file is
written only while its status is still a DRAFT, so checked work is never touched.
"""
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "processed" / "outlines"
STATUS = "DRAFT by AI, not checked"

# valley of Liligo from the trunk margin down its east side, then (after the
# front points) up its west side
EAST = [(610830, 3953065), (611380, 3953085), (611550, 3953000), (611250, 3952250), (611050, 3951700)]
WEST = [(610000, 3951500), (610300, 3952600), (610700, 3953000)]

CUTS = {
    ("baltoro", 1991): [("Liligo front", "high", EAST + [
        (610950, 3951450), (610800, 3951480), (610730, 3951700), (610660, 3951860), (610560, 3951900),
        (610450, 3951880), (610390, 3951760), (610200, 3951700)] + WEST[1:])],
    ("baltoro", 2000): [],
    ("baltoro", 2010): [("Liligo west side and mouth, ice under rock kept", "low", [
        (610830, 3953065), (611380, 3953085), (611550, 3953000), (611330, 3952790), (611230, 3952900),
        (611150, 3952990), (610960, 3952960), (610840, 3952800), (610740, 3952500), (610640, 3952150),
        (610570, 3951750), (610450, 3951600), (610200, 3951650)] + WEST[1:])],
    ("baltoro", 2020): [
        ("Liligo front", "medium", EAST + [
            (610950, 3950000), (610950, 3949250), (610830, 3949250), (610760, 3949400), (610640, 3949600),
            (610530, 3949780), (610420, 3949880), (610300, 3949800), (610330, 3949650), (610330, 3949420),
            (610000, 3949400)] + WEST),
        ("river outlet", "medium", [(604450, 3950465), (604700, 3950470), (604850, 3950500), (604890, 3950440),
                                    (604800, 3950375), (604650, 3950375), (604450, 3950380)])],
    ("baltoro", 2026): [
        ("Liligo front", "medium", EAST + [
            (610950, 3950000), (610950, 3949200), (610830, 3949230), (610760, 3949450), (610640, 3949580),
            (610520, 3949600), (610430, 3949520), (610430, 3949330), (610000, 3949300)] + WEST),
        ("river outlet", "medium", [(604450, 3950465), (604700, 3950470), (604850, 3950490), (604970, 3950460),
                                    (604940, 3950380), (604800, 3950350), (604650, 3950375), (604450, 3950380)])],
    ("biafo", 1991): [],
    ("biafo", 2000): [],
    ("biafo", 2010): [
        ("east margin, plants and stream", "low", [
            (583150, 3950930), (582860, 3950960), (582760, 3950860), (582700, 3950700), (582670, 3950500),
            (582660, 3950300), (582590, 3950150), (582580, 3949950), (582550, 3949780), (582700, 3949750),
            (583150, 3950200)]),
        ("pond at the front", "medium", [
            (581980, 3949500), (582030, 3949610), (582130, 3949710), (582190, 3949600), (582200, 3949500)])],
    ("biafo", 2020): [
        ("east margin, plants", "medium", [
            (583150, 3950930), (582880, 3951000), (582760, 3950920), (582640, 3950750), (582570, 3950600),
            (582600, 3950450), (582560, 3950250), (582460, 3949960), (582330, 3949800), (582200, 3949740),
            (582120, 3949620), (582010, 3949590), (582010, 3949400), (582700, 3949600), (583150, 3950200)]),
        ("lake at the front", "high", [
            (581200, 3949680), (581330, 3949680), (581480, 3949660), (581650, 3949600), (581700, 3949540),
            (581850, 3949500), (582020, 3949600), (582020, 3949300), (581200, 3949300)])],
    ("biafo", 2026): [
        ("east margin, plants", "medium", [
            (583150, 3950930), (582880, 3951010), (582720, 3950900), (582640, 3950750), (582600, 3950550),
            (582520, 3950400), (582450, 3950250), (582330, 3950100), (582280, 3949950), (582250, 3949780),
            (582100, 3949680), (582050, 3949620), (582050, 3949400), (582700, 3949600), (583150, 3950200)]),
        ("drained lake and new river channel", "high", [
            (581200, 3949760), (581420, 3949750), (581500, 3949800), (581560, 3949870), (581620, 3949870),
            (581640, 3949600), (581750, 3949570), (581950, 3949570), (582060, 3949630), (582060, 3949300),
            (581200, 3949300)])],
}


def main():
    rows = []
    for (g, y), cuts in CUTS.items():
        path = D / f"{g}_{y}_edit.gpkg"
        now = gpd.read_file(path)
        if not now.status.str.startswith("DRAFT").all():
            print("kept, already checked:", path.name)
            continue
        base = gpd.read_file(D / "rgi_originals" / path.name)
        old = unary_union(base.geometry)
        zone = gpd.read_file(D / f"{g}_reference.gpkg", layer="edit_zone").geometry[0]
        shapes = [(n, c, Polygon(p)) for n, c, p in cuts]
        for n, _, p in shapes:
            assert p.is_valid, (g, y, n)
        new = old.difference(unary_union([p for *_, p in shapes])) if shapes else old
        parts = [p for p in getattr(new, "geoms", [new]) if p.area > 9000]
        fixed = zone.boundary.buffer(1)
        moved = old.intersection(fixed).symmetric_difference(unary_union(parts).intersection(fixed)).area
        assert moved < 1, (g, y, "fixed cut moved", moved)
        note = "; ".join(f"{n} ({c} confidence)" for n, c, _ in shapes) or "no change seen, RGI 7.0 line kept"
        gpd.GeoDataFrame({"glacier": g.title(), "target": y, "status": STATUS, "editor": "AI",
                          "notes": note}, geometry=parts, index=range(len(parts)), crs=base.crs
                         ).to_file(path, layer="outline", driver="GPKG")
        rows += [{"glacier": g.title(), "target": y, "place": n, "confidence": c,
                  "removed_km2": round(old.intersection(p).area / 1e6, 3)} for n, c, p in shapes]
        print(path.name, len(parts), "pieces", round(sum(p.area for p in parts) / 1e6, 3), "km2")
    t = pd.DataFrame(rows)
    t.to_csv(ROOT / "outputs" / "p2_ai_edits.csv", index=False)
    print(t.to_string(index=False))


if __name__ == "__main__":
    main()
