"""Generator for Troyes Bowl (2014) + Skatepark de La Chapelle-Saint-Luc — BMX Streets custom map.

Built 1:1 from the owner's reference photos (3 angles of Troyes Bowl 2014 + 3 angles of
La Chapelle-Saint-Luc) and OpenStreetMap footprints (WAY 131879420 & WAY 434862561).

Coordinates (meters, Y up):
  Park 1 — Troyes Bowl 2014: X in [-12.5, +12.5], Z in [-19.0, +19.0]
    -Z = twin sunken half-bowls (MGEL -X & ROULA3 +X) split by dual-height spine
    +Z = raised central plaza (y=0.65m) -> stairs, double square rails, kinked hubba, upper deck (y=1.65m)
    -X = perimeter walkway, curved roll-in, box quarter, freestanding tapered vert wall, long bank
    +X = raised side quarter deck, low retaining wall, rising grass hill + big tree + 2014 ridge apts
  Park 2 — La Chapelle-Saint-Luc: X in [-40.5, -19.5], Z in [-24.0, +26.5] (flush at y=1.65 m)
    Connected directly to Troyes Bowl via two wide concrete walkways on X in [-19.5, -12.5].

Exports are X-mirrored (mesh.mirrored_x()) because Unity negates X on OBJ/glTF import.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "silberhoehe_gen",
    os.path.join(HERE, "..", "silberhoehe-skatepark", "generate_park.py"),
)
sg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sg)
MeshBuilder = sg.MeshBuilder

# Preview material colors matched to the 6 reference photos
sg.COLORS[:0] = [
    ("chapelle_red_ledge", (194, 86, 76)),
    ("chapelle_planter_cream", (214, 200, 174)),
    ("chapelle_concrete", (178, 178, 174)),
    ("bowl_wall_concrete", (186, 184, 178)),
    ("bowl_flatbottom", (162, 160, 154)),
    ("bowl_concrete", (170, 168, 160)),
    ("deck_concrete", (176, 173, 165)),
    ("hubba_rust_steel", (112, 74, 56)),
    ("coping_steel", (142, 146, 150)),
    ("plaza_red_paving", (120, 94, 88)),
    ("gravel_border", (130, 124, 112)),
    ("troyes_stucco", (204, 192, 172)),
    ("planter_soil", (134, 118, 96)),
    ("corten_pole", (138, 76, 48)),
    ("hill_grass", (86, 128, 62)),
    ("foliage", (72, 112, 52)),
    ("shrub", (78, 118, 56)),
    ("roof_slate", (92, 96, 106)),
]


def arc_y(d: float, L: float, h: float) -> float:
    if d <= 0.0:
        return 0.0
    if d >= L:
        return h
    R = (L * L + h * h) / (2.0 * h)
    return R - math.sqrt(max(R * R - d * d, 0.0))


def add_prism(mesh: MeshBuilder, tri_top: Sequence[Tuple[float, float, float]], y_bot: float, group: str) -> None:
    pts: List[Tuple[float, float, float]] = []
    for x, y, z in tri_top:
        pts.append((x, y_bot, z))
        if y - y_bot > 1e-4:
            pts.append((x, y, z))
    if len(pts) >= 4:
        sg.add_convex_solid(mesh, pts, group)


def add_bowl_corner(mesh: MeshBuilder, o: Dict[str, Any], n_curve: int = 10, y_bot: float = 0.0) -> None:
    cx, cz = float(o["center"][0]), float(o["center"][1])
    r_inner = float(o.get("r_inner", 0.0))
    a0, a1 = float(o["angles"][0]), float(o["angles"][1])
    n_seg = int(o.get("segments", 10))
    y0_off = float(o.get("y0", 0.0))
    mat = o.get("material", "bowl_concrete")
    fill_mat = o.get("fill_material", "deck_concrete")
    raw_prof = sg.profile_points(o["profile"], 0.0, n_curve=n_curve)
    prof = [(r_inner + d, y0_off + y) for d, y in raw_prof]
    R_end, H_end = prof[-1]
    fill = o.get("fill")
    for w in range(n_seg):
        b0 = math.radians(a0 + (a1 - a0) * w / n_seg)
        b1 = math.radians(a0 + (a1 - a0) * (w + 1) / n_seg)
        u0, u1 = (math.cos(b0), math.sin(b0)), (math.cos(b1), math.sin(b1))
        for k, ((r0, ya), (r1, yb)) in enumerate(zip(prof[:-1], prof[1:])):
            if r1 - r0 < 1e-6:
                continue
            pts = []
            for r, y in ((r0, ya), (r1, yb)):
                for u in (u0, u1):
                    x, z = cx + u[0] * r, cz + u[1] * r
                    pts.append((x, y_bot, z))
                    if y - y_bot > 1e-4:
                        pts.append((x, y, z))
            sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}_w{w:02d}_s{k:02d}")
        if fill:
            poly = [tuple(q) for q in fill]
            poly = sg.clip_poly(poly, (-u0[1], u0[0]), -u0[1] * cx + u0[0] * cz)
            poly = sg.clip_poly(poly, (u1[1], -u1[0]), u1[1] * cx - u1[0] * cz) if len(poly) >= 3 else poly
            bm = math.radians(a0 + (a1 - a0) * (w + 0.5) / n_seg)
            m = (math.cos(bm), math.sin(bm))
            half = math.radians(abs(a1 - a0) / n_seg / 2.0)
            poly = sg.clip_poly(poly, m, m[0] * cx + m[1] * cz + R_end * math.cos(half)) if len(poly) >= 3 else poly
            if len(poly) >= 3 and sg.poly_area(poly) > 1e-4:
                sg.add_convex_solid(
                    mesh,
                    [(x, y_bot, z) for x, z in poly] + [(x, H_end, z) for x, z in poly],
                    f"obst_{o['id']}_fill_{fill_mat}_w{w:02d}",
                )


def add_spine_nose(mesh: MeshBuilder, o: Dict[str, Any], n_curve: int = 10) -> None:
    cx, cz = float(o["center"][0]), float(o["center"][1])
    a0, a1 = float(o["angles"][0]), float(o["angles"][1])
    h, L = float(o["h"]), float(o["L"])
    n_seg = int(o.get("segments", 12))
    mat = o.get("material", "bowl_concrete")
    rs = [L * k / n_curve for k in range(n_curve + 1)]
    ys = [arc_y(L - r, L, h) for r in rs]
    for w in range(n_seg):
        b0 = math.radians(a0 + (a1 - a0) * w / n_seg)
        b1 = math.radians(a0 + (a1 - a0) * (w + 1) / n_seg)
        u0, u1 = (math.cos(b0), math.sin(b0)), (math.cos(b1), math.sin(b1))
        for k in range(n_curve):
            r0, r1 = rs[k], rs[k + 1]
            y0, y1 = ys[k], ys[k + 1]
            if r0 < 1e-6:
                add_prism(
                    mesh,
                    [(cx, y0, cz), (cx + u0[0] * r1, y1, cz + u0[1] * r1), (cx + u1[0] * r1, y1, cz + u1[1] * r1)],
                    0.0,
                    f"obst_{o['id']}_{mat}_w{w:02d}_s{k:02d}",
                )
            else:
                pts = [
                    (cx + u0[0] * r0, 0.0, cz + u0[1] * r0),
                    (cx + u1[0] * r0, 0.0, cz + u1[1] * r0),
                    (cx + u0[0] * r1, 0.0, cz + u0[1] * r1),
                    (cx + u1[0] * r1, 0.0, cz + u1[1] * r1),
                ]
                if y0 > 1e-4:
                    pts += [(cx + u0[0] * r0, y0, cz + u0[1] * r0), (cx + u1[0] * r0, y0, cz + u1[1] * r0)]
                if y1 > 1e-4:
                    pts += [(cx + u0[0] * r1, y1, cz + u0[1] * r1), (cx + u1[0] * r1, y1, cz + u1[1] * r1)]
                sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}_w{w:02d}_s{k:02d}")


def add_waterfall(mesh: MeshBuilder, o: Dict[str, Any], axis: str, n_curve: int = 18) -> None:
    n_sl = int(o.get("slices", 8))
    h0, h1 = float(o["h"][0]), float(o["h"][1])
    L0, L1 = float(o["L"][0]), float(o["L"][1])
    y0_pair = o.get("y0", [0.0, 0.0])
    yb0, yb1 = float(y0_pair[0]), float(y0_pair[1])
    sgn = float(o["dir"])
    mat = o.get("material", "bowl_concrete")
    if axis == "x":
        coping = float(o["coping_x"])
        s0, s1 = float(o["z"][0]), float(o["z"][1])
    else:
        coping = float(o["coping_z"])
        s0, s1 = float(o["x"][0]), float(o["x"][1])

    def sample(t: float, k: int) -> Tuple[float, float, float]:
        s = s0 + (s1 - s0) * t
        ybase = yb0 + (yb1 - yb0) * t
        ht = (h0 + (h1 - h0) * t) - ybase
        Lt = L0 + (L1 - L0) * t
        d = Lt * k / n_curve
        y = ybase + arc_y(d, Lt, ht)
        coord = coping - sgn * (Lt - d)
        return (coord, y, s) if axis == "x" else (s, y, coord)

    for i in range(n_sl):
        t0, t1 = i / n_sl, (i + 1) / n_sl
        for k in range(n_curve):
            p00, p10 = sample(t0, k), sample(t1, k)
            p01, p11 = sample(t0, k + 1), sample(t1, k + 1)
            add_prism(mesh, [p00, p10, p11], 0.0, f"obst_{o['id']}_{mat}_i{i:02d}_k{k:02d}a")
            add_prism(mesh, [p00, p11, p01], 0.0, f"obst_{o['id']}_{mat}_i{i:02d}_k{k:02d}b")


def add_spine_step_platform(mesh: MeshBuilder, o: Dict[str, Any], n_curve: int = 18) -> None:
    """Smooth step-down from high coping spine ridge (top_w=0) to lower flat-topped spine platform (no coping)."""
    xc = float(o["x_center"])
    z0, z1 = float(o["z"][0]), float(o["z"][1])
    h0, h1 = float(o["h"][0]), float(o["h"][1])
    L0, L1 = float(o["L"][0]), float(o["L"][1])
    w0, w1 = float(o["top_w"][0]), float(o["top_w"][1])
    n_sl = int(o.get("slices", 12))
    mat = o.get("material", "bowl_concrete")

    def cross(t: float):
        u = t * t * (3.0 - 2.0 * t)  # smoothstep C1
        z = z0 + (z1 - z0) * t
        ht = h0 + (h1 - h0) * u
        Lt = L0 + (L1 - L0) * u
        hw = 0.5 * (w0 + (w1 - w0) * u)
        return z, ht, Lt, hw

    def sample_side(t: float, k: int, side: int) -> Tuple[float, float, float]:
        z, ht, Lt, hw = cross(t)
        d = Lt * k / n_curve
        y = arc_y(d, Lt, ht)
        x = (xc - hw - (Lt - d)) if side < 0 else (xc + hw + (Lt - d))
        return (x, y, z)

    for i in range(n_sl):
        t0, t1 = i / n_sl, (i + 1) / n_sl
        za, ha, _, hwa = cross(t0)
        zb, hb, _, hwb = cross(t1)
        # Tapered top deck wedge connecting high ridge to flat platform
        if hwa < 1e-4 and hwb > 1e-4:
            add_prism(mesh, [(xc, ha, za), (xc + hwb, hb, zb), (xc - hwb, hb, zb)], 0.0, f"obst_{o['id']}_top_{mat}_i{i:02d}")
        elif hwa > 1e-4 or hwb > 1e-4:
            add_prism(mesh, [(xc - hwa, ha, za), (xc + hwa, ha, za), (xc + hwb, hb, zb)], 0.0, f"obst_{o['id']}_top_{mat}_i{i:02d}a")
            add_prism(mesh, [(xc - hwa, ha, za), (xc + hwb, hb, zb), (xc - hwb, hb, zb)], 0.0, f"obst_{o['id']}_top_{mat}_i{i:02d}b")
        for side, tag in ((-1, "w"), (1, "e")):
            for k in range(n_curve):
                p00, p10 = sample_side(t0, k, side), sample_side(t1, k, side)
                p01, p11 = sample_side(t0, k + 1, side), sample_side(t1, k + 1, side)
                if side < 0:
                    add_prism(mesh, [p00, p10, p11], 0.0, f"obst_{o['id']}_{tag}_{mat}_i{i:02d}_k{k:02d}a")
                    add_prism(mesh, [p00, p11, p01], 0.0, f"obst_{o['id']}_{tag}_{mat}_i{i:02d}_k{k:02d}b")
                else:
                    add_prism(mesh, [p00, p11, p10], 0.0, f"obst_{o['id']}_{tag}_{mat}_i{i:02d}_k{k:02d}a")
                    add_prism(mesh, [p00, p01, p11], 0.0, f"obst_{o['id']}_{tag}_{mat}_i{i:02d}_k{k:02d}b")


def add_spine_plaza_blend(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Seamless C1 corner blend merging the low flat-topped spine flank into the raised plaza waterfall."""
    xa, xb = float(o["x"][0]), float(o["x"][1])
    za, zb = float(o["z"][0]), float(o["z"][1])
    side = int(o["side"])  # -1 = west flank (rises toward xb), +1 = east flank (rises toward xa)
    h = float(o["h"])
    nx = int(o.get("nx", 14))
    nz = int(o.get("nz", 12))
    mat = o.get("material", "bowl_concrete")
    Lx = xb - xa
    Lz = zb - za

    # Exact waterfall S-profile matching troyes_bowl_to_plaza_waterfall (arc 0.7->0.22, line 0.7->0.28, roll 0.6->0.15)
    wf_prof = sg.profile_points([{"arc": [0.7, 0.22]}, {"line": [0.7, 0.28]}, {"roll": [0.6, 0.15]}], 0.0, n_curve=18)

    def eval_wf(dz: float) -> float:
        if dz <= 0.0:
            return 0.0
        if dz >= Lz:
            return h
        for (d0, y0), (d1, y1) in zip(wf_prof[:-1], wf_prof[1:]):
            if d0 <= dz <= d1 and d1 > d0:
                return y0 + (y1 - y0) * (dz - d0) / (d1 - d0)
        return h

    def sample(ix: int, iz: int) -> Tuple[float, float, float]:
        tx = ix / nx
        tz = iz / nz
        x = xa + Lx * tx
        z = za + Lz * tz
        dx = (x - xa) if side < 0 else (xb - x)
        fx = arc_y(dx, Lx, h) / h
        fz = eval_wf(z - za) / h
        y = h * (1.0 - (1.0 - fx) * (1.0 - fz))
        return (x, y, z)

    for ix in range(nx):
        for iz in range(nz):
            p00 = sample(ix, iz)
            p10 = sample(ix + 1, iz)
            p11 = sample(ix + 1, iz + 1)
            p01 = sample(ix, iz + 1)
            add_prism(mesh, [p00, p11, p10], 0.0, f"obst_{o['id']}_{mat}_{ix:02d}_{iz:02d}a")
            add_prism(mesh, [p00, p01, p11], 0.0, f"obst_{o['id']}_{mat}_{ix:02d}_{iz:02d}b")


def add_tapered_wall(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Freestanding trapezoidal vertical concrete wall (Troyes Bowl signature tombstone wall, Photo 1 & 2)."""
    xc = float(o["x_center"])
    hb = float(o["w_bottom"]) * 0.5
    ht = float(o["w_top"]) * 0.5
    za, zb = float(o["z"][0]), float(o["z"][1])
    y0, y1 = float(o["y0"]), float(o["y1"])
    mat = o.get("material", "bowl_wall_concrete")
    pts = [
        (xc - hb, y0, za), (xc + hb, y0, za), (xc - hb, y0, zb), (xc + hb, y0, zb),
        (xc - ht, y1, za), (xc + ht, y1, za), (xc - ht, y1, zb), (xc + ht, y1, zb),
    ]
    sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}")


def add_stairs(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    xa, xb = float(o["x"][0]), float(o["x"][1])
    za, zb = float(o["z"][0]), float(o["z"][1])
    y_lo, y_hi = float(o["y_low"]), float(o["y_high"])
    n = int(o["steps"])
    sgn = int(o.get("dir", 1))  # +1 rises toward +Z, -1 rises toward -Z
    mat = o.get("material", "bowl_concrete")
    dz = (zb - za) / n
    for k in range(n):
        top = y_lo + (y_hi - y_lo) * (k + 1) / (n + 1)
        if sgn > 0:
            z0, z1 = za + k * dz, zb
        else:
            z0, z1 = za, zb - k * dz
        sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (y_lo, top), (z0, z1)), f"obst_{o['id']}_s{k:02d}_{mat}")


def add_sloped_ledge(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Oriented concrete hubba or sloped coral-red ledge extruded cleanly down to y_bot."""
    p0 = np.array(o["p0"], float)
    p1 = np.array(o["p1"], float)
    w = float(o["width"]) * 0.5
    y_bot = float(o["y_bot"])
    mat = o.get("material", "bowl_concrete")
    dx, dz = p1[0] - p0[0], p1[2] - p0[2]
    ln = math.hypot(dx, dz)
    nx, nz = -dz / ln * w, dx / ln * w
    pts = [
        (p0[0] - nx, y_bot, p0[2] - nz), (p0[0] + nx, y_bot, p0[2] + nz),
        (p1[0] - nx, y_bot, p1[2] - nz), (p1[0] + nx, y_bot, p1[2] + nz),
        (p0[0] - nx, p0[1], p0[2] - nz), (p0[0] + nx, p0[1], p0[2] + nz),
        (p1[0] - nx, p1[1], p1[2] - nz), (p1[0] + nx, p1[1], p1[2] + nz),
    ]
    sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}")


def add_planter(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """La Chapelle-Saint-Luc cream concrete planter box with soil bed & optional shrub or young tree."""
    xa, xb = float(o["x"][0]), float(o["x"][1])
    za, zb = float(o["z"][0]), float(o["z"][1])
    y0, h = float(o["y0"]), float(o["h"])
    t = 0.22  # concrete rim wall thickness
    mat = o.get("material", "chapelle_planter_cream")
    oid = o["id"]
    sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (y0, y0 + h), (za, za + t)), f"obst_{oid}_s_{mat}")
    sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (y0, y0 + h), (zb - t, zb)), f"obst_{oid}_n_{mat}")
    sg.add_convex_solid(mesh, sg.box_pts((xa, xa + t), (y0, y0 + h), (za + t, zb - t)), f"obst_{oid}_w_{mat}")
    sg.add_convex_solid(mesh, sg.box_pts((xb - t, xb), (y0, y0 + h), (za + t, zb - t)), f"obst_{oid}_e_{mat}")
    # Soil bed inside planter (slightly below rim)
    sg.add_convex_solid(
        mesh,
        sg.box_pts((xa + t, xb - t), (y0, y0 + h - 0.08), (za + t, zb - t)),
        f"obst_{oid}_soil_planter_soil",
    )
    cx, cz = 0.5 * (xa + xb), 0.5 * (za + zb)
    sy = y0 + h - 0.08
    if o.get("has_tree"):
        # Slender young tree rising straight out of the middle planter (Photo 4 & Photo 5)
        mesh.add_cylinder((cx, sy, cz), (cx, sy + 3.2, cz), radius=0.075, segments=10, group_name=f"scenery_{oid}_trunk")
        rng = np.random.default_rng(4242)
        pts = []
        r = 1.25
        for i in range(22):
            th = math.acos(1.0 - 2.0 * (i + 0.5) / 22.0)
            ph = math.pi * (1.0 + 5.0 ** 0.5) * i
            rr = r * (0.85 + 0.25 * rng.random())
            pts.append((cx + rr * math.sin(th) * math.cos(ph), sy + 3.7 + rr * 1.1 * math.cos(th), cz + rr * math.sin(th) * math.sin(ph)))
        sg.add_convex_solid(mesh, pts, f"scenery_{oid}_foliage")
    else:
        # Low ornamental shrub inside planters 1 & 3 (Photo 4)
        rng = np.random.default_rng(int(abs(cz) * 100))
        pts = []
        r = 0.55
        for i in range(18):
            th = math.acos(1.0 - 2.0 * (i + 0.5) / 18.0)
            ph = math.pi * (1.0 + 5.0 ** 0.5) * i
            rr = r * (0.85 + 0.25 * rng.random())
            pts.append((cx + rr * math.sin(th) * math.cos(ph), sy + 0.35 + rr * 0.65 * math.cos(th), cz + rr * math.sin(th) * math.sin(ph)))
        sg.add_convex_solid(mesh, pts, f"scenery_{oid}_shrub")


def add_pyramid_corner(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Convex 2-facet hip corner closing the diagonal crease between two perpendicular pyramid banks."""
    px, py, pz = [float(v) for v in o["peak"]]
    fx, fz, y0 = float(o["foot_x"]), float(o["foot_z"]), float(o["y0"])
    mat = o.get("material", "chapelle_concrete")
    pts = [(px, y0, pz), (px, py, pz), (px, y0, fz), (fx, y0, pz), (fx, y0, fz)]
    sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}")


def add_deck_poly(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    y0 = float(o.get("y0", 0.0))
    h = float(o["h"])
    fp = [tuple(p) for p in o["footprint"]]
    mat = o.get("material", "chapelle_concrete")
    pts = [(x, y0, z) for x, z in fp] + [(x, y0 + h, z) for x, z in fp]
    sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}")


def add_deck_box(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    y0 = float(o.get("y0", 0.0))
    h = float(o["h"])
    mat = o.get("material", "bowl_concrete")
    sg.add_convex_solid(mesh, sg.box_pts(o["x"], (y0, y0 + h), o["z"]), f"obst_{o['id']}_{mat}")


def add_transition_elev(mesh: MeshBuilder, o: Dict[str, Any], n_curve: int = 10) -> None:
    y0 = float(o.get("y0", 0.0))
    mat = o.get("material", "bowl_concrete")
    prof = sg.profile_points(o["profile"], 0.0, n_curve=n_curve)
    fp = sg.rect(o["x"], o["z"])
    base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
    normal = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
    ln = math.hypot(*normal)
    n = (normal[0] / ln, normal[1] / ln)
    c0 = n[0] * base[0] + n[1] * base[1]
    k = 0
    for (d0, hy0), (d1, hy1) in zip(prof[:-1], prof[1:]):
        if d1 - d0 < 1e-6:
            continue
        strip = sg.clip_poly(sg.clip_poly(fp, n, c0 + d0), (-n[0], -n[1]), -(c0 + d1))
        if len(strip) < 3 or sg.poly_area(strip) < 1e-5:
            continue
        pts = []
        for x, z in strip:
            d = n[0] * x + n[1] * z - c0
            dy = hy0 + (hy1 - hy0) * (d - d0) / (d1 - d0)
            pts.append((x, y0, z))
            if dy > 1e-4:
                pts.append((x, y0 + dy, z))
        sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}_s{k:02d}")
        k += 1


def add_square_handrail(mesh: MeshBuilder, r: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    """Square-tube galvanized handrail with top rail, mid bar & vertical posts (Photo 3 double rails)."""
    pts = [np.array(p, float) for p in r["pts"]]
    bys = [float(y) for y in r["base_ys"]]
    rid = r["id"]
    g = f"rail_{rid}_coping_steel"
    for idx in range(len(pts) - 1):
        a, b = pts[idx], pts[idx + 1]
        mesh.add_cylinder(tuple(a), tuple(b), radius=0.028, segments=8, group_name=g)
        # Mid horizontal bar 0.34 m below top rail (exact match to Photo 3)
        mesh.add_cylinder((a[0], a[1] - 0.34, a[2]), (b[0], b[1] - 0.34, b[2]), radius=0.020, segments=8, group_name=g)
        splines.append({"id": f"{rid}_seg{idx}", "type": "rail", "p0": a.tolist(), "p1": b.tolist()})
    # Vertical posts at each vertex plus midpoint of the long down-slope
    post_list = list(zip(pts, bys))
    if len(pts) >= 3:
        post_list.append((0.5 * (pts[1] + pts[2]), 0.5 * (bys[1] + bys[2])))
    for p, by in post_list:
        mesh.add_cylinder((p[0], by, p[2]), tuple(p), radius=0.024, segments=8, group_name=g)


def add_custom_angle(mesh: MeshBuilder, e: Dict[str, Any], mat_tag: str) -> None:
    """Thin L-profile steel angle along an edge, tagged with mat_tag ('coping_steel' or 'hubba_rust_steel')."""
    p0 = np.array(e["p0"], float)
    p1 = np.array(e["p1"], float)
    ds = np.array([e["deck_side"][0], 0.0, e["deck_side"][1]], float)
    ds /= np.linalg.norm(ds)
    w, t = 0.055, 0.012
    g = f"coping_{e['id']}_{mat_tag}"
    # Top horizontal flange
    pts_top = [
        tuple(p0), tuple(p1),
        tuple(p0 + ds * w), tuple(p1 + ds * w),
        tuple(p0 + [0, t, 0]), tuple(p1 + [0, t, 0]),
        tuple(p0 + ds * w + [0, t, 0]), tuple(p1 + ds * w + [0, t, 0]),
    ]
    sg.add_convex_solid(mesh, pts_top, f"{g}_top")
    # Vertical lip flange
    pts_side = [
        tuple(p0 - ds * t), tuple(p1 - ds * t),
        tuple(p0), tuple(p1),
        tuple(p0 - ds * t - [0, w, 0]), tuple(p1 - ds * t - [0, w, 0]),
        tuple(p0 - [0, w, 0]), tuple(p1 - [0, w, 0]),
    ]
    sg.add_convex_solid(mesh, pts_side, f"{g}_side")


def build_surroundings(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    S = L["surroundings"]
    gy = float(S["ground_y"])
    px0, px1 = float(L["pad"]["x"][0]), float(L["pad"]["x"][1])
    pz0, pz1 = float(L["pad"]["z"][0]), float(L["pad"]["z"][1])
    bx0, bx1, bz0, bz1 = [float(v) for v in S["bounds"]]

    # Non-overlapping grass ground slabs around BOTH recessed parks (Troyes Bowl AND La Chapelle sunken wide end + drop bank!)
    for name, xr, zr in (
        ("west_far", (bx0, -39.5), (bz0, bz1)),
        ("west_between", (-20.0, px0), (bz0, bz1)),
        ("west_chapelle_s", (-39.5, -20.0), (bz0, -24.5)),
        ("west_chapelle_n", (-39.5, -20.0), (-6.5, bz1)),
        ("west_chapelle_e_strip", (-24.5, -20.0), (-10.5, -6.5)),
        ("east", (px1, bx1), (bz0, bz1)),
        ("south", (px0, px1), (bz0, pz0)),
        ("north", (px0, px1), (pz1, bz1)),
    ):
        sg.add_convex_solid(mesh, sg.box_pts(xr, (0.50, gy), zr), f"scenery_ground_{name}_grass")
    # Fill the two chamfered lawn triangles outside La Chapelle's sunken wide end (down to y=0.50 so zero sky gap!)
    add_prism(mesh, [(-39.5, gy, -24.5), (-34.5, gy, -24.5), (-39.5, gy, -19.5)], 0.50, "scenery_ground_chapelle_sw_grass")
    add_prism(mesh, [(-20.0, gy, -24.5), (-20.0, gy, -20.5), (-23.5, gy, -24.5)], 0.50, "scenery_ground_chapelle_se_grass")

    # Coarse grey-brown gravel border along Troyes south curb (Photo 2 foreground)
    for gr in S.get("gravel_strips", []):
        sg.add_convex_solid(mesh, sg.box_pts(gr["x"], (gy - 0.05, gy + 0.025), gr["z"]), f"scenery_{gr['id']}_gravel_border")

    # Dark reddish-brown pedestrian plaza north of Troyes street deck (Photo 1 right & Photo 2 back)
    for rp in S.get("red_plaza", []):
        sg.add_convex_solid(mesh, sg.box_pts(rp["x"], (gy - 0.05, gy + 0.03), rp["z"]), f"scenery_{rp['id']}_plaza_red_paving")

    # Roads
    for rd in S.get("roads", []):
        mat = rd.get("material", "asphalt")
        sg.add_convex_solid(mesh, sg.box_pts(rd["x"], (gy - 0.05, gy + 0.03), rd["z"]), f"scenery_road_{rd['id']}_{mat}")

    # Rising green grass hill behind +X of Troyes Bowl (Photos 2 & 3!)
    for gh in S.get("grass_hills", []):
        xa, xb = float(gh["x"][0]), float(gh["x"][1])
        za, zb = float(gh["z"][0]), float(gh["z"][1])
        if "h_rise" in gh:
            hr = float(gh["h_rise"])
            pts = sg.box_pts((xa, xb), (gy - 0.1,), (za, zb)) + [
                (xb, gy + hr, za), (xb, gy + hr, zb), (xa, gy + 0.52, za), (xa, gy + 0.52, zb),
            ]
            sg.add_convex_solid(mesh, pts, f"berm_{gh['id']}_hill_grass")
            # Smooth south & north grass taper wedges
            add_prism(mesh, [(xb, gy + hr, za), (xa, gy + 0.52, za), (xb, gy, za - 8.0)], gy - 0.1, f"berm_{gh['id']}_taper_s_hill_grass")
            add_prism(mesh, [(xb, gy + hr, zb), (xb, gy, zb + 8.0), (xa, gy + 0.52, zb)], gy - 0.1, f"berm_{gh['id']}_taper_n_hill_grass")
        else:
            hf = float(gh["h_flat"])
            sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (gy - 0.1, gy + hf), (za, zb)), f"berm_{gh['id']}_hill_grass")

    # Classic 2014 surrounding buildings (no modern Banque de France ribbed block)
    for b in S.get("buildings", []):
        xa, xb = float(b["x"][0]), float(b["x"][1])
        za, zb = float(b["z"][0]), float(b["z"][1])
        yb = float(b.get("y_base", gy))
        h = float(b["h"])
        rh = float(b.get("roof_h", 1.2))
        mat = b.get("material", "troyes_stucco")
        sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (yb - 0.2, yb + h), (za, zb)), f"scenery_bldg_{b['id']}_{mat}")
        xm = 0.5 * (xa + xb)
        roof_pts = sg.box_pts((xa - 0.2, xb + 0.2), (yb + h,), (za - 0.2, zb + 0.2)) + [
            (xm, yb + h + rh, za + 0.4), (xm, yb + h + rh, zb - 0.4),
        ]
        sg.add_convex_solid(mesh, roof_pts, f"scenery_roof_{b['id']}_roof_slate")

    # Steel bollards along the +Z edge between Troyes upper deck and red pedestrian plaza
    for bx in range(-11, 13, 3):
        mesh.add_cylinder((float(bx), gy + 0.03, 18.85), (float(bx), gy + 0.88, 18.85), radius=0.055, segments=8, group_name=f"scenery_bollard_{bx}_coping_steel")

    # Rust-brown Corten streetlight poles around La Chapelle-Saint-Luc (Photos 4 & 5)
    for idx, (px, pz) in enumerate(S.get("corten_poles", [])):
        mesh.add_cylinder((px, gy, pz), (px, gy + 6.2, pz), radius=0.085, segments=10, group_name=f"scenery_pole_{idx}_corten_pole")
        mesh.add_box((px + 0.35, gy + 6.22, pz), (0.75, 0.08, 0.22), group_name=f"scenery_pole_{idx}_corten_pole")

    # Trees (including big iconic oak tree behind Troyes Bowl on the grass hill, Photo 3!)
    for idx, tr in enumerate(S.get("trees", [])):
        tx, tz = float(tr["pos"][0]), float(tr["pos"][1])
        sc = float(tr.get("scale", 1.0))
        rng = np.random.default_rng(2014 + idx)
        # Raise tree base if sitting on the east grass hill
        ty = gy
        if 12.5 <= tx <= 29.0 and -24.0 <= tz <= 26.0:
            ty = gy + 0.52 + (3.4 - 0.52) * (tx - 12.5) / (29.0 - 12.5)
        elif tx > 29.0 and -24.0 <= tz <= 26.0:
            ty = gy + 3.4
        trunk_h = (2.2 + rng.uniform(0.0, 1.0)) * sc
        r = (1.8 + rng.uniform(0.0, 0.9)) * sc
        mesh.add_cylinder((tx, ty - 0.1, tz), (tx, ty + trunk_h + r * 0.4, tz), radius=0.20 * sc, segments=10, group_name=f"scenery_tree_{idx}_trunk")
        pts = []
        for i in range(26):
            th = math.acos(1.0 - 2.0 * (i + 0.5) / 26.0)
            ph = math.pi * (1.0 + 5.0 ** 0.5) * i
            rr = r * (0.86 + 0.24 * rng.random())
            pts.append((tx + rr * math.sin(th) * math.cos(ph), ty + trunk_h + r * 0.72 + rr * 0.88 * math.cos(th), tz + rr * math.sin(th) * math.sin(ph)))
        sg.add_convex_solid(mesh, pts, f"scenery_tree_{idx}_foliage")


def build_park(L: Dict[str, Any], include_scenery: bool = True) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("TroyesBowl2014_Chapelle")
    splines: List[Dict[str, Any]] = []
    n_curve = int(L["bowl"].get("curve_segments", 10))

    # Solid concrete flatbottom slab under Troyes Bowl (y in [-0.30, 0.00])
    sg.add_convex_solid(mesh, sg.box_pts(L["pad"]["x"], (-0.30, 0.0), L["pad"]["z"]), "pad_flatbottom_bowl_flatbottom")

    for o in L["obstacles"]:
        t = o["type"]
        if t == "bowl_corner":
            add_bowl_corner(mesh, o, n_curve=n_curve, y_bot=0.0)
        elif t == "bowl_corner_elev":
            add_bowl_corner(mesh, o, n_curve=n_curve, y_bot=float(o.get("y0", 0.0)))
        elif t == "spine_nose":
            add_spine_nose(mesh, o, n_curve=n_curve)
        elif t == "spine_step_platform":
            add_spine_step_platform(mesh, o, n_curve=n_curve)
        elif t == "spine_plaza_blend":
            add_spine_plaza_blend(mesh, o)
        elif t == "waterfall_x":
            add_waterfall(mesh, o, "x", n_curve=n_curve)
        elif t == "waterfall_z":
            add_waterfall(mesh, o, "z", n_curve=n_curve)
        elif t == "tapered_wall":
            add_tapered_wall(mesh, o)
        elif t == "stairs":
            add_stairs(mesh, o)
        elif t == "sloped_ledge":
            add_sloped_ledge(mesh, o)
        elif t == "planter":
            add_planter(mesh, o)
        elif t == "pyramid_corner":
            add_pyramid_corner(mesh, o)
        elif t == "deck_poly":
            add_deck_poly(mesh, o)
        elif t == "deck_box":
            add_deck_box(mesh, o)
        elif t == "transition_elev":
            add_transition_elev(mesh, o, n_curve=n_curve)
        elif t == "transition":
            base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
            normal = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
            sg.add_profile_face(
                mesh,
                sg.obstacle_footprint(o),
                base,
                normal,
                sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=n_curve),
                f"obst_{o['id']}_{o.get('material', 'bowl_concrete')}",
            )
        elif t == "face":
            sg.add_profile_face(
                mesh,
                sg.obstacle_footprint(o),
                tuple(o["base"]),
                tuple(o["normal"]),
                sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=n_curve),
                f"obst_{o['id']}_{o.get('material', 'bowl_concrete')}",
            )
        elif t == "deck":
            sg.build_obstacle(mesh, o, splines)
        else:
            raise ValueError(f"Unknown obstacle type: {t}")

    for sr in L.get("square_handrails", []):
        add_square_handrail(mesh, sr, splines)

    for e in L.get("grind_edges", []):
        etype = e.get("type", "coping")
        splines.append({"id": e["id"], "type": "angle" if "angle" in etype else etype, "p0": e["p0"], "p1": e["p1"]})
        if etype == "coping":
            r_pipe, dy = 0.032, 0.022
            mesh.add_cylinder(
                (e["p0"][0], e["p0"][1] - dy, e["p0"][2]),
                (e["p1"][0], e["p1"][1] - dy, e["p1"][2]),
                radius=r_pipe,
                segments=12,
                group_name=f"coping_{e['id']}_coping_steel",
            )
        elif etype == "hubba_angle":
            add_custom_angle(mesh, e, "hubba_rust_steel")
        elif etype == "angle":
            add_custom_angle(mesh, e, "coping_steel")

    for ac in L.get("arc_copings", []):
        cx, cz = float(ac["center"][0]), float(ac["center"][1])
        rad, y = float(ac["radius"]), float(ac["y"])
        a0, a1 = float(ac["angles"][0]), float(ac["angles"][1])
        n_seg = int(ac.get("segments", 10))
        r_pipe, dy = 0.032, 0.022
        for k in range(n_seg):
            b0 = math.radians(a0 + (a1 - a0) * k / n_seg)
            b1 = math.radians(a0 + (a1 - a0) * (k + 1) / n_seg)
            p0 = [round(cx + rad * math.cos(b0), 4), y, round(cz + rad * math.sin(b0), 4)]
            p1 = [round(cx + rad * math.cos(b1), 4), y, round(cz + rad * math.sin(b1), 4)]
            splines.append({"id": f"{ac['id']}_{k:02d}", "type": "coping", "p0": p0, "p1": p1})
            mesh.add_cylinder(
                (p0[0], p0[1] - dy, p0[2]),
                (p1[0], p1[1] - dy, p1[2]),
                radius=r_pipe,
                segments=10,
                group_name=f"coping_{ac['id']}_{k:02d}_coping_steel",
            )

    if include_scenery:
        build_surroundings(mesh, L)

    return mesh, splines


def verify_geometry(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    P = np.array(mesh.positions, dtype=np.float64)
    N = np.array(mesh.normals, dtype=np.float64)
    I_all = np.array(mesh.indices, dtype=np.int64)

    bad_vol, bad_norm = [], []
    solid_prefixes = ("obst_", "pad_", "berm_")
    for name, start, count in mesh.groups:
        if not name.startswith(solid_prefixes):
            continue
        vol = sg.signed_volume(mesh, start, count)
        if vol <= 0.0:
            bad_vol.append((name, vol))
        tris = I_all[start:start + count].reshape(-1, 3)
        fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
        lens = np.linalg.norm(fn, axis=1, keepdims=True)
        valid = lens[:, 0] > 1e-10
        if np.any(valid):
            fn_u = fn[valid] / lens[valid]
            vn_avg = N[tris[valid]].mean(axis=1)
            agree = float(np.mean(np.einsum("ij,ij->i", fn_u, vn_avg) > 0.0))
            if agree < 0.999:
                bad_norm.append((name, agree))

    if bad_vol:
        raise SystemExit(f"Inside-out solids ({len(bad_vol)}): {bad_vol[:10]}")
    if bad_norm:
        raise SystemExit(f"Normal disagreement ({len(bad_norm)}): {bad_norm[:10]}")

    park_verts = [P[np.unique(I_all[s:s + c])] for nm, s, c in mesh.groups if nm.startswith(("obst_", "coping_", "rail_"))]
    V_park = np.vstack(park_verts)
    max_err = 0.0
    bad_splines = []
    for sp in splines:
        p0, p1 = np.array(sp["p0"], float), np.array(sp["p1"], float)
        d0 = float(np.min(np.linalg.norm(V_park - p0, axis=1)))
        d1 = float(np.min(np.linalg.norm(V_park - p1, axis=1)))
        d_eff = max(d0, d1)
        max_err = max(max_err, d_eff)
        if d_eff > 0.04:
            bad_splines.append((sp["id"], round(d_eff, 4)))

    if bad_splines:
        raise SystemExit(f"Splines >4cm from geometry: {bad_splines[:10]}")

    n_solids = sum(1 for g in mesh.groups if g[0].startswith(solid_prefixes))
    print(f"[Verify] OK: {n_solids} solids (100% vol>0, normal_agree=1.00), {len(splines)} splines (max_err={max_err*100:.2f} cm)")


def render_blueprint(L: Dict[str, Any], path: str, S: float = 16.0) -> None:
    x0, x1 = -44.0, 17.0
    z0, z1 = -27.0, 30.0
    W, H = int((x1 - x0) * S), int((z1 - z0) * S) + 46
    img = Image.new("RGB", (W, H), (132, 172, 108))
    d = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - x0) * S, (z1 - z) * S + 46)

    for gx in range(int(x0), int(x1) + 1, 2):
        d.line([to(gx, z0), to(gx, z1)], fill=(120, 158, 98))
    for gz in range(int(z0), int(z1) + 1, 2):
        d.line([to(x0, gz), to(x1, gz)], fill=(120, 158, 98))

    # Base pads
    px, pz = L["pad"]["x"], L["pad"]["z"]
    d.polygon([to(px[0], pz[0]), to(px[1], pz[0]), to(px[1], pz[1]), to(px[0], pz[1])], fill=(168, 166, 160), outline=(40, 40, 40))

    for o in L["obstacles"]:
        t = o["type"]
        mat = o.get("material", "")
        col = (182, 180, 174)
        if "red_ledge" in mat:
            col = (198, 92, 82)
        elif "planter" in mat:
            col = (216, 202, 176)
        elif "wall_concrete" in mat:
            col = (224, 222, 218)
        elif t in ("transition", "transition_elev", "waterfall_x", "bowl_corner", "bowl_corner_elev", "spine_nose"):
            col = (146, 164, 178)
        elif t == "stairs":
            col = (140, 140, 145)
        elif t == "sloped_ledge":
            col = (198, 92, 82) if "red" in mat else (152, 148, 144)

        if t in ("bowl_corner", "bowl_corner_elev"):
            cx, cz = o["center"]
            ri = o["r_inner"]
            ro = ri + o["profile"][0]["arc"][0]
            a0, a1 = o["angles"]
            pts_o = [to(cx + ro * math.cos(math.radians(a0 + (a1 - a0) * k / 14)), cz + ro * math.sin(math.radians(a0 + (a1 - a0) * k / 14))) for k in range(15)]
            pts_i = [to(cx + ri * math.cos(math.radians(a1 - (a1 - a0) * k / 14)), cz + ri * math.sin(math.radians(a1 - (a1 - a0) * k / 14))) for k in range(15)]
            d.polygon(pts_o + pts_i, fill=col, outline=(45, 55, 65))
        elif t == "spine_nose":
            cx, cz = o["center"]
            L_ = o["L"]
            a0, a1 = o["angles"]
            pts = [to(cx, cz)] + [to(cx + L_ * math.cos(math.radians(a0 + (a1 - a0) * k / 14)), cz + L_ * math.sin(math.radians(a0 + (a1 - a0) * k / 14))) for k in range(15)]
            d.polygon(pts, fill=(130, 152, 172), outline=(45, 55, 65))
        elif t == "tapered_wall":
            xc, hb = o["x_center"], o["w_bottom"] * 0.5
            d.polygon([to(xc - hb, o["z"][0]), to(xc + hb, o["z"][0]), to(xc + hb, o["z"][1]), to(xc - hb, o["z"][1])], fill=(230, 228, 224), outline=(20, 20, 20))
        elif t == "sloped_ledge":
            p0, p1 = o["p0"], o["p1"]
            d.line([to(p0[0], p0[2]), to(p1[0], p1[2])], fill=col, width=max(5, int(o["width"] * S)))
        elif "footprint" in o:
            d.polygon([to(x, z) for x, z in o["footprint"]], fill=col, outline=(55, 55, 55))
        elif "x" in o and "z" in o:
            fp = sg.rect(o["x"], o["z"])
            d.polygon([to(x, z) for x, z in fp], fill=col, outline=(55, 55, 55))

    for e in L.get("grind_edges", []):
        c = (165, 76, 38) if "hubba" in e.get("type", "") else (235, 125, 25)
        d.line([to(e["p0"][0], e["p0"][2]), to(e["p1"][0], e["p1"][2])], fill=c, width=3)
    for ac in L.get("arc_copings", []):
        cx, cz, rad = ac["center"][0], ac["center"][1], ac["radius"]
        a0, a1 = ac["angles"]
        pts = [to(cx + rad * math.cos(math.radians(a0 + (a1 - a0) * k / 14)), cz + rad * math.sin(math.radians(a0 + (a1 - a0) * k / 14))) for k in range(15)]
        d.line(pts, fill=(235, 125, 25), width=3)
    for sr in L.get("square_handrails", []):
        pts = [to(p[0], p[2]) for p in sr["pts"]]
        d.line(pts, fill=(40, 120, 225), width=4)

    for lx, lz, txt in (
        (-30.0, 28.0, "LA CHAPELLE-SAINT-LUC (51 m street plaza)"),
        (0.0, 20.5, "TROYES BOWL 2014 (25 x 38 m)"),
        (-34.0, -18.0, "HIP PYRAMID"),
        (-25.0, -21.5, "QUARTER + BENCH"),
        (-32.5, -5.0, "RED LEDGE + GAP BLOCK"),
        (-37.2, 3.0, "3 PLANTERS\n+ TREE"),
        (-32.8, 16.5, "NORTH RED LEDGE"),
        (-16.0, 16.8, "LINK"),
        (-16.0, -13.5, "LINK"),
        (-4.5, -8.5, "MGEL BOWL"),
        (5.5, -8.5, "ROULA 3 BOWL"),
        (0.5, -8.0, "DUAL SPINE"),
        (-10.4, 2.5, "VERT WALL"),
        (0.0, 6.0, "STREET PLAZA\n(y=0.65 m)"),
        (-2.5, 13.5, "STAIRS + 2 RAILS\n+ KINKED HUBBA"),
    ):
        px_, py_ = to(lx, lz)
        d.text((px_ - 36, py_ - 6), txt, fill=(16, 16, 20))

    sp = L["spawn_point"]
    c = to(sp["x"], sp["z"])
    d.ellipse([c[0] - 6, c[1] - 6, c[0] + 6, c[1] + 6], fill=(220, 30, 200))
    d.text((c[0] + 8, c[1] - 5), "Spawn", fill=(120, 0, 110))
    d.text((8, 6), "Troyes Bowl 2014 (right) + Skatepark de La Chapelle-Saint-Luc (left) - matched to reference photos & OSM. 1 grid = 2 m.", fill=(0, 0, 0))
    d.text((8, 22), "Blue-grey = transitions/banks/spines, coral-red = Chapelle red ledges, cream = planters, orange = coping, brown = hubba steel, blue = rails.", fill=(0, 0, 0))
    img.save(path)


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)

    import generate_textures
    generate_textures.generate_all(os.path.join(out, "textures"))

    mesh, splines = build_park(L, include_scenery=True)
    mesh.smooth_curved_normals(angle_deg=38.0)
    verify_geometry(mesh, splines)

    # Render software previews in unscaled layout coordinates so camera framing stays exact
    render_blueprint(L, os.path.join(out, "troyes_blueprint.png"))

    rv = sg.render_view
    # Views replicating the owner's reference photos for direct comparison
    rv(mesh, (20.0, 5.8, -22.5), (-3.5, 1.5, 2.5), os.path.join(out, "preview_troyes_photo1.png"),
       W=1200, H=750, fov_deg=54.0, title="Troyes Bowl 2014 - Compare Photo 1 (Twin Half-Bowls, Vert Wall, Bank, Stairs/Rails)")
    rv(mesh, (-4.5, 6.2, -25.0), (1.0, 1.4, 8.0), os.path.join(out, "preview_troyes_photo2_left.png"),
       W=1200, H=750, fov_deg=58.0, title="Troyes Bowl 2014 - Compare Photo 2 (From Left End: Roll-in, Dual Spine, Tapered Wall, Hill)")
    rv(mesh, (-4.6, 3.3, 17.8), (0.0, 1.3, -12.0), os.path.join(out, "preview_troyes_photo3_right.png"),
       W=1200, H=750, fov_deg=56.0, title="Troyes Bowl 2014 - Compare Photo 3 (From Right End: Kinked Hubba, 2 Rails, Twin Bowls)")
    rv(mesh, (-31.0, 3.6, -12.5), (-30.0, 2.0, 14.0), os.path.join(out, "preview_chapelle_photo4_left.png"),
       W=1200, H=750, fov_deg=58.0, title="La Chapelle-Saint-Luc - Compare Photo 4 & 6 (3 Planters + Tree, Coral-Red Ledges, East Quarter)")
    rv(mesh, (-28.0, 3.8, -1.0), (-30.0, 2.0, -21.0), os.path.join(out, "preview_chapelle_photo5_right.png"),
       W=1200, H=750, fov_deg=58.0, title="La Chapelle-Saint-Luc - Compare Photo 5 (Drop Bank, Red/Grey Hubbas, Hip, Quarter+Banks+Bench)")
    rv(mesh, (-36.5, 3.0, -2.0), (-30.0, 1.5, -21.5), os.path.join(out, "preview_chapelle_photo7_wide_end.png"),
       W=1200, H=750, fov_deg=60.0, title="La Chapelle-Saint-Luc - Compare New Photo (Planter 1 -> Sunken Wide End, Hip, Quarter+Banks+Bench)")
    rv(mesh, (-13.0, 74.0, -72.0), (-14.0, 1.6, 0.0), os.path.join(out, "iso_both_parks.png"),
       W=1350, H=900, fov_deg=38.0, fog_dist=900.0, title="Near-Isometric Overview - La Chapelle-Saint-Luc (left) + Troyes Bowl 2014 (right)")
    rv(mesh, (0.0, 95.0, 6.0), (0.0, 1.0, 0.0), os.path.join(out, "iso_troyes_topdown.png"),
       W=900, H=1100, fov_deg=26.0, fog_dist=900.0, title="Troyes Bowl 2014 - Top-Down Satellite Angle Match")
    rv(mesh, (-30.0, 115.0, 6.0), (-30.0, 1.6, 1.0), os.path.join(out, "iso_chapelle_topdown.png"),
       W=850, H=1150, fov_deg=28.0, fog_dist=900.0, title="La Chapelle-Saint-Luc - Top-Down Satellite Angle Match")

    # 1920x1080 RGBA thumbnail for BMX Streets Maps/ folder
    thumb_path = os.path.join(out, "Troyes Bowl 2014.png")
    rv(mesh, (19.0, 6.8, -23.0), (-5.5, 1.6, 2.0), thumb_path, W=1920, H=1080, fov_deg=54.0)
    Image.open(thumb_path).convert("RGBA").save(thumb_path)

    # Apply uniform map_scale to exported geometry, UVs (keep real-world meters per tile!), splines & spawn
    s = float(L.get("map_scale", 1.0))
    if abs(s - 1.0) > 1e-9:
        mesh.positions = [(x * s, y * s, z * s) for x, y, z in mesh.positions]
        mesh.uvs = [(u * s, v * s) for u, v in mesh.uvs]
        for sp in splines:
            sp["p0"] = [round(v * s, 4) for v in sp["p0"]]
            sp["p1"] = [round(v * s, 4) for v in sp["p1"]]
    sp_in = L["spawn_point"]
    spawn_scaled = {
        "x": round(float(sp_in["x"]) * s, 4),
        "y": round(float(sp_in["y"]) * s, 4),
        "z": round(float(sp_in["z"]) * s, 4),
        "yaw_deg": float(sp_in.get("yaw_deg", 0.0)),
    }

    export = mesh.mirrored_x()  # Unity negates X on import -> Unity world == layout coordinates
    export.export_obj(os.path.join(out, "troyes_bowl_2014.obj"))
    mats = {name: ((*[c / 255.0 for c in sg.group_color(name)], 1.0), 0.0, 0.65) for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "troyes_bowl_2014.glb"), group_materials=mats)
    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump({"map_scale": s, "spawn_point": spawn_scaled, "grind_splines": splines}, fh, indent=1)

    print(
        f"[Troyes2014+Chapelle] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, "
        f"{len(splines)} grind splines, {sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}"
    )


if __name__ == "__main__":
    main()
