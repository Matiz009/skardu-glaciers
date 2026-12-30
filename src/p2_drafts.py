"""Phase 2: glacier parts (trunk, surge tributaries), edit zone and draft outlines.

Parts: each tributary is cut at its mouth (GATES), then cells are assigned by
flooding NASADEM upward from the mouths, so parts meet at the ice divides.
Drafts: the RGI 7.0 outline inside the edit zone, the same for every year. They
are automatic starting points and are NOT hand-checked. Outside the zone the
outline stays fixed. Existing draft files are never overwritten.
"""
import heapq
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize, shapes
from scipy import ndimage as ndi
from shapely.geometry import LineString, Point, shape

from p0_scenes import TERMINI

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "data" / "raw" / "composites"
OUT = ROOT / "data" / "processed" / "outlines"
CRS = "EPSG:32643"
YEARS = (1991, 2000, 2010, 2020, 2026)
ZONE_KM = {"Baltoro": 8.5, "Biafo": 10}  # distance from the RGI terminus
ZONE_TOP, ZONE_SIDE = 4200, 600  # m (EGM96), m beyond RGI
EXTRA_TOP = {"Liligo": 4600}  # its tongue moved a lot: reach further up
NOT_SURGE = {"trunk"}

# name: (mouth line or None, point just up-glacier of it), UTM 43N, placed by eye
# on the 2026 composite. ID 102 ends on land above the trunk, so it needs no cut.
GATES = {
    "Baltoro": {
        "Liligo": ([(610700, 3953140), (611500, 3953040)], (610850, 3952600)),
        "Trango": ([(607500, 3954550), (608800, 3954520)], (607900, 3954900)),
        "South Hainablak": ([(602000, 3959350), (602760, 3958300)], (601500, 3958600)),
        # with South Hainablak it adds up to 19.3 km2; inventory ID 131 lists 18.9
        "West tongue": ([(604850, 3951450), (605650, 3952350)], (604900, 3952250)),
        "Chagaran": ([(617930, 3960280), (618450, 3959920)], (618400, 3960300)),
    },
    "Biafo": {
        "Uzun Brakk": ([(567200, 3971400), (567960, 3971385)], (567650, 3971700)),
        "Baintha Lukpar": ([(567955, 3971500), (567955, 3970450)], (568400, 3971300)),
        "Uzun Brakk-Baintha tongue": ([(566450, 3970480), (567450, 3969620)], (567200, 3970500)),
        "Unnamed ID 102": (None, (573850, 3957600)),
    },
}


def split(z, mask, walls, seeds):
    """Label each glacier cell with the seed it drains to (priority flood)."""
    lab = np.zeros(z.shape, "uint8")
    free = mask & ~walls
    heap = []
    for k, (r, c) in seeds.items():
        assert free[r, c], f"seed {k} is not on the glacier"
        lab[r, c] = k
        heapq.heappush(heap, (int(z[r, c]), 0, r, c))
    n, (H, W) = 1, z.shape
    # 4-connected, so labels cannot slip through a wall diagonally
    while heap:
        h, _, r, c = heapq.heappop(heap)
        for i, j in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if 0 <= i < H and 0 <= j < W and free[i, j] and not lab[i, j]:
                lab[i, j] = lab[r, c]
                heapq.heappush(heap, (max(h, int(z[i, j])), n, i, j))
                n += 1
    # wall and isolated cells take the nearest label
    idx = ndi.distance_transform_edt(lab == 0, return_distances=False, return_indices=True)
    return np.where(mask, lab[tuple(idx)], 0).astype("uint8")


def polys(a, tr, **kw):
    return [(shape(s), v) for s, v in shapes(a, transform=tr, **kw)]


def save(gdf, path, layer):
    gdf.to_file(path, layer=layer, driver="GPKG")


def run(G):
    gates = GATES[G]
    rgi = gpd.read_file(ROOT / "data" / "processed" / "rgi7_baltoro_biafo.gpkg").to_crs(CRS)
    g = rgi[rgi.glac_name.str.startswith(G)].geometry.iloc[0]
    with rasterio.open(COMP / f"{G.lower()}_nasadem_egm96.tif") as f:
        z, tr = f.read(1), f.transform
    mask = rasterize([g], z.shape, transform=tr, all_touched=False).astype(bool)
    walls = [LineString(w) for w, _ in gates.values() if w]
    wall = rasterize([w.buffer(32) for w in walls], z.shape, transform=tr, all_touched=True).astype(bool)
    cell = lambda x, y: tuple(int(v) for v in rasterio.transform.rowcol(tr, x, y))
    term = gpd.GeoSeries([Point(TERMINI[G])], crs=4326).to_crs(CRS).iloc[0]
    low = np.argwhere(mask & ~wall)
    near = low[np.argmin((low[:, 0] - cell(term.x, term.y)[0]) ** 2
                         + (low[:, 1] - cell(term.x, term.y)[1]) ** 2)]
    names = ["trunk", *gates]
    seeds = {1: tuple(near), **{i + 2: cell(*p) for i, (_, p) in enumerate(gates.values())}}
    lab = split(z, mask, wall, seeds)
    rows = [{"part": names[int(v) - 1], "geometry": s} for s, v in polys(lab, tr, mask=lab > 0)]
    parts = gpd.GeoDataFrame(rows, crs=CRS).dissolve("part").reset_index()
    parts["surge_type"] = ~parts.part.isin(NOT_SURGE)
    parts["area_km2"] = (parts.area / 1e6).round(2)
    parts["share_pct"] = (100 * parts.area_km2 / parts.area_km2.sum()).round(1)
    parts.insert(0, "glacier", G)
    ref = OUT / f"{G.lower()}_reference.gpkg"
    save(parts, ref, "parts")
    save(gpd.GeoDataFrame({"glacier": [G]}, geometry=[g], crs=CRS), ref, "rgi7_outline")
    save(gpd.GeoDataFrame({"mouth": [k for k, v in gates.items() if v[0]]}, geometry=walls, crs=CRS),
         ref, "tributary_mouths")

    # edit zone: lower glacier plus a margin of ground around it
    near_g = rasterize([g.buffer(ZONE_SIDE)], z.shape, transform=tr).astype(bool)
    disc = rasterize([term.buffer(ZONE_KM[G] * 1000)], z.shape, transform=tr).astype(bool)
    ok = ndi.binary_opening(near_g & disc & (ndi.gaussian_filter(z.astype(float), 3) < ZONE_TOP), iterations=3)
    for k, top in EXTRA_TOP.items():
        if k in names:
            tongue = (lab == names.index(k) + 1) & (z < top)
            ok |= ndi.binary_dilation(tongue, iterations=8) & near_g
    blobs, _ = ndi.label(ok)
    ok = ndi.binary_fill_holes(blobs == blobs[cell(term.x, term.y)])
    zone = max((s for s, v in polys(ok.astype("uint8"), tr, mask=ok)), key=lambda s: s.area).simplify(45)
    save(gpd.GeoDataFrame({"glacier": [G]}, geometry=[zone], crs=CRS), ref, "edit_zone")
    piece = gpd.GeoSeries([g.intersection(zone)], crs=CRS).explode().reset_index(drop=True)
    piece = piece[piece.area > 5e4]
    for y in YEARS:
        p = OUT / f"{G.lower()}_{y}_edit.gpkg"
        if p.exists():
            print("kept existing", p.name)
        else:
            d = gpd.GeoDataFrame({"glacier": G, "target": y, "status": "DRAFT automatic (RGI 7.0)",
                                  "editor": "", "notes": ""}, geometry=piece.values,
                                 index=range(len(piece)), crs=CRS)
            save(d, p, "outline")
        with rasterio.open(COMP / f"{G.lower()}_{y}.tif") as f:
            a, prof = f.read().astype("float32") / 1e4, f.profile
        ndsi = (a[0] - a[3]) / np.maximum(a[0] + a[3], 1e-3)
        ice = ndi.binary_opening((ndsi > 0.4) & (a[2] > 0.11) & ok)
        c = [s for s, v in polys(ice.astype("uint8"), tr, mask=ice) if s.area > 9000]
        save(gpd.GeoDataFrame({"target": [y] * len(c)}, geometry=c, crs=CRS), ref, f"clean_ice_{y}")
        rgb = np.clip(np.stack([a[3] / .5, a[2] / .8, a[1] / .8]) * 254 + 1, 1, 255).astype("uint8")
        prof.update(count=3, dtype="uint8", nodata=0, photometric="RGB", predictor=2)
        with rasterio.open(OUT / f"{G.lower()}_{y}_rgb.tif", "w", **prof) as o:
            o.write(rgb)
            o.build_overviews([2, 4, 8], rasterio.enums.Resampling.average)
    print(G, "RGI %.1f km2, parts %.1f km2, zone ice %.1f km2 in %d pieces" % (
        g.area / 1e6, parts.area_km2.sum(), piece.area.sum() / 1e6, len(piece)))
    return parts.drop(columns="geometry")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(2) as ex:
        t = pd.concat(ex.map(run, GATES))
    t.to_csv(ROOT / "outputs" / "p2_parts.csv", index=False)
    print(t.to_string(index=False))


if __name__ == "__main__":
    main()
