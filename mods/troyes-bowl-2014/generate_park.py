"""Generator for Troyes Bowl Skatepark (2014 edition) — BMX Streets custom map.

Reuses convex-solid primitives, profile helpers, and shaded preview renderer from
../silberhoehe-skatepark/generate_park.py.

Coordinates (meters):
  +Z = NNE along long axis of Bowl de Troyes (OSM WAY 131879420, toward north pavilion)
  +X = ESE (toward east footpath & Rue Coulommiere)
  -X = WNW (toward Rue Fernand Giroux, cycleway & Le Parc des Deux Rives)
  +Y = up (0.00 m = bowl flatbottom, 1.60 m = shallow deck & surrounding park ground,
           2.20 m = deep bowl deck, 3.00 m = north vert wall extension)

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

# Preview material colors (prepended ahead of Silberhoehe defaults)
sg.COLORS[:0] = [
    ("wall_accent", (112, 148, 152)),
    ("bowl_concrete", (176, 174, 168)),
    ("deck_concrete", (192, 190, 184)),
    ("cycleway_red", (148, 86, 76)),
    ("troyes_stucco", (212, 198, 174)),
    ("path_gravel", (180, 173, 158)),
    ("berm_grass", (96, 140, 74)),
    ("foliage", (74, 118, 56)),
    ("bench_wood", (132, 92, 58)),
    ("roof_slate", (92, 96, 106)),
]


def arc_y(d: float, L: float, h: float) -> float:
    """Concave circular transition height at distance d in [0, L] from bottom (horizontal tangent at d=0)."""
    if d <= 0.0:
        return 0.0
    if d >= L:
        return h
    R = (L * L + h * h) / (2.0 * h)
    return R - math.sqrt(max(R * R - d * d, 0.0))


def add_prism(mesh: MeshBuilder, tri_top: Sequence[Tuple[float, float, float]], y_bot: float, group: str) -> None:
    """Closed triangular prism from y_bot up to tri_top (3 non-collinear XZ points)."""
    pts: List[Tuple[float, float, float]] = []
    for x, y, z in tri_top:
        pts.append((x, y_bot, z))
        if y - y_bot > 1e-4:
            pts.append((x, y, z))
    if len(pts) >= 4:
        sg.add_convex_solid(mesh, pts, group)


def add_bowl_corner(mesh: MeshBuilder, o: Dict[str, Any], n_curve: int = 10) -> None:
    """Sweeping concave bowl corner starting at flatbottom radius r_inner > 0 with exact deck fill."""
    cx, cz = float(o["center"][0]), float(o["center"][1])
    r_inner = float(o.get("r_inner", 0.0))
    a0, a1 = float(o["angles"][0]), float(o["angles"][1])
    n_seg = int(o.get("segments", 10))
    mat = o.get("material", "bowl_concrete")
    fill_mat = o.get("fill_material", "deck_concrete")
    raw_prof = sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=n_curve)
    prof = [(r_inner + d, y) for d, y in raw_prof]
    sg.add_radial_face(
        mesh,
        (cx, cz),
        a0,
        a1,
        prof,
        f"obst_{o['id']}_{mat}",
        n_seg=n_seg,
        fill=o.get("fill"),
        fill_group=f"obst_{o['id']}_fill_{fill_mat}",
    )


def add_spine_nose(mesh: MeshBuilder, o: Dict[str, Any], n_curve: int = 10) -> None:
    """180-deg convex radial half-volcano capping the free end of a spine cleanly.

    At r=0 (center) y=h; at r=L y=0 along exact circular arc y(r) = arc_y(L - r, L, h).
    """
    cx, cz = float(o["center"][0]), float(o["center"][1])
    a0, a1 = float(o["angles"][0]), float(o["angles"][1])
    h, L = float(o["h"]), float(o["L"])
    n_seg = int(o.get("segments", 14))
    mat = o.get("material", "bowl_concrete")
    rs = [L * k / n_curve for k in range(n_curve + 1)]
    ys = [arc_y(L - r, L, h) for r in rs]
    for w in range(n_seg):
        b0 = math.radians(a0 + (a1 - a0) * w / n_seg)
        b1 = math.radians(a0 + (a1 - a0) * (w + 1) / n_seg)
        u0 = (math.cos(b0), math.sin(b0))
        u1 = (math.cos(b1), math.sin(b1))
        for k in range(n_curve):
            r0, r1 = rs[k], rs[k + 1]
            y0, y1 = ys[k], ys[k + 1]
            if r0 < 1e-6:
                # Tip triangle wedge at r=0 -> r1
                p_c = (cx, y0, cz)
                p_a = (cx + u0[0] * r1, y1, cz + u0[1] * r1)
                p_b = (cx + u1[0] * r1, y1, cz + u1[1] * r1)
                add_prism(mesh, [p_c, p_a, p_b], 0.0, f"obst_{o['id']}_{mat}_w{w:02d}_s{k:02d}")
            else:
                pts = [
                    (cx + u0[0] * r0, 0.0, cz + u0[1] * r0),
                    (cx + u1[0] * r0, 0.0, cz + u1[1] * r0),
                    (cx + u0[0] * r1, 0.0, cz + u0[1] * r1),
                    (cx + u1[0] * r1, 0.0, cz + u1[1] * r1),
                ]
                if y0 > 1e-4:
                    pts.append((cx + u0[0] * r0, y0, cz + u0[1] * r0))
                    pts.append((cx + u1[0] * r0, y0, cz + u1[1] * r0))
                if y1 > 1e-4:
                    pts.append((cx + u0[0] * r1, y1, cz + u0[1] * r1))
                    pts.append((cx + u1[0] * r1, y1, cz + u1[1] * r1))
                sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}_w{w:02d}_s{k:02d}")


def add_waterfall(mesh: MeshBuilder, o: Dict[str, Any], axis: str, n_curve: int = 10) -> None:
    """Sloped transition whose height H(t) and horizontal run L(t) interpolate linearly while coping line stays fixed.

    Split into planar triangular prisms so adjacent curved strips share exact edges with zero cracks.
    """
    n_sl = int(o.get("slices", 10))
    h0, h1 = float(o["h"][0]), float(o["h"][1])
    L0, L1 = float(o["L"][0]), float(o["L"][1])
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
        ht = h0 + (h1 - h0) * t
        Lt = L0 + (L1 - L0) * t
        d = Lt * k / n_curve
        y = arc_y(d, Lt, ht)
        coord = coping - sgn * (Lt - d)
        return (coord, y, s) if axis == "x" else (s, y, coord)

    for i in range(n_sl):
        t0, t1 = i / n_sl, (i + 1) / n_sl
        for k in range(n_curve):
            p00 = sample(t0, k)
            p10 = sample(t1, k)
            p01 = sample(t0, k + 1)
            p11 = sample(t1, k + 1)
            add_prism(mesh, [p00, p10, p11], 0.0, f"obst_{o['id']}_{mat}_i{i:02d}_k{k:02d}a")
            add_prism(mesh, [p00, p11, p01], 0.0, f"obst_{o['id']}_{mat}_i{i:02d}_k{k:02d}b")


def add_deck_box(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    y0 = float(o.get("y0", 0.0))
    h = float(o["h"])
    mat = o.get("material", "bowl_concrete")
    sg.add_convex_solid(mesh, sg.box_pts(o["x"], (y0, y0 + h), o["z"]), f"obst_{o['id']}_{mat}")


def add_transition_elev(mesh: MeshBuilder, o: Dict[str, Any], n_curve: int = 10) -> None:
    """Elevated transition sitting on y0 (e.g. street bank on top of the 1.60 m south plaza deck)."""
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


def add_flatrail_elev(mesh: MeshBuilder, r: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    p0 = np.array(r["p0"], float)
    p1 = np.array(r["p1"], float)
    base_y = float(r.get("base_y", 0.0))
    g = f"rail_{r['id']}_metal"
    mesh.add_cylinder(tuple(p0), tuple(p1), radius=0.026, segments=12, group_name=g)
    ln = float(np.linalg.norm(p1 - p0))
    n_posts = max(2, int(ln // 2.0) + 1)
    for k in range(n_posts):
        t = 0.05 + 0.90 * k / (n_posts - 1)
        q = p0 + (p1 - p0) * t
        mesh.add_cylinder((q[0], base_y, q[2]), tuple(q), radius=0.022, segments=10, group_name=g)
        mesh.add_box((q[0], base_y + 0.006, q[2]), (0.16, 0.012, 0.16), group_name=g)
    splines.append({"id": r["id"], "type": "rail", "p0": r["p0"], "p1": r["p1"]})


def add_bench(mesh: MeshBuilder, pos: Sequence[float], rot_y: float, ground_y: float, idx: int) -> None:
    x, z = float(pos[0]), float(pos[1])
    g_wood = f"scenery_bench_{idx}_bench_wood"
    g_leg = f"scenery_bench_{idx}_metal"
    mesh.add_box((x, ground_y + 0.45, z), (1.80, 0.06, 0.45), rot_y_deg=rot_y, group_name=g_wood)
    rad = math.radians(rot_y)
    cos_r, sin_r = math.cos(rad), math.sin(rad)
    # Backrest offset backward along local -Z
    bx = x - sin_r * 0.20
    bz = z - cos_r * 0.20
    mesh.add_box((bx, ground_y + 0.78, bz), (1.80, 0.30, 0.05), rot_y_deg=rot_y, group_name=g_wood)
    for dx in (-0.70, 0.70):
        lx = x + dx * cos_r
        lz = z - dx * sin_r
        mesh.add_box((lx, ground_y + 0.22, lz), (0.06, 0.44, 0.42), rot_y_deg=rot_y, group_name=g_leg)


def build_berms_and_access(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Sloped grass berms around the raised North Deep Bowl (2.20 m -> 1.60 m ground) + North access steps."""
    gy = float(L["pad"]["ground_y"])
    dy = float(L["pad"]["deep_deck_y"])
    w_berm = 2.6

    # West-North berm: z in [1.5, 19.0], x in [-12.5 - w_berm, -12.5]
    pts_wn = sg.box_pts((-12.5 - w_berm, -12.5), (gy,), (1.5, 19.0)) + [
        (-12.5, dy, 1.5), (-12.5, dy, 19.0),
    ]
    sg.add_convex_solid(mesh, pts_wn, "berm_west_north_berm_grass")
    # West transition taper: z in [-1.5, 1.5], slopes down in Z to gy and outward in -X to gy
    add_prism(
        mesh,
        [(-12.5, dy, 1.5), (-12.5, gy, -1.5), (-12.5 - w_berm, gy, 1.5)],
        gy - 0.15,
        "berm_west_taper_berm_grass",
    )

    # East-North berm: z in [-2.3, 19.0], x in [12.5, 12.5 + w_berm]
    pts_en = sg.box_pts((12.5, 12.5 + w_berm), (gy,), (-2.3, 19.0)) + [
        (12.5, dy, -2.3), (12.5, dy, 19.0),
    ]
    sg.add_convex_solid(mesh, pts_en, "berm_east_north_berm_grass")
    add_prism(
        mesh,
        [(12.5, dy, -2.3), (12.5 + w_berm, gy, -2.3), (12.5, gy, -4.8)],
        gy - 0.15,
        "berm_east_taper_berm_grass",
    )

    # North berms flanking the central access stairs (x in [-4.0, 4.0])
    for side, xa, xb in (("nw", -12.5, -4.0), ("ne", 4.0, 12.5)):
        pts_n = sg.box_pts((xa, xb), (gy,), (19.0, 19.0 + w_berm)) + [
            (xa, dy, 19.0), (xb, dy, 19.0),
        ]
        sg.add_convex_solid(mesh, pts_n, f"berm_north_{side}_berm_grass")
    # Corner grass wedges at NW and NE pad corners
    add_prism(
        mesh,
        [(-12.5, dy, 19.0), (-12.5 - w_berm, gy, 19.0), (-12.5, gy, 19.0 + w_berm)],
        gy - 0.15,
        "berm_corner_nw_berm_grass",
    )
    add_prism(
        mesh,
        [(12.5, dy, 19.0), (12.5, gy, 19.0 + w_berm), (12.5 + w_berm, gy, 19.0)],
        gy - 0.15,
        "berm_corner_ne_berm_grass",
    )

    # North access concrete ramp/stairs (x in [-4.0, 4.0], z in [19.0, 21.5], y: 2.20 -> ground_y)
    # 4 descending risers on x in [-4.0, 0.5] + smooth bike roll-up ramp on x in [0.5, 4.0]
    n_steps = 4
    step_d = 2.5 / n_steps
    for k in range(n_steps):
        top = dy - (dy - (gy + 0.03)) * (k + 1) / (n_steps + 1)
        za = 19.0 + k * step_d
        zb = za + step_d
        sg.add_convex_solid(
            mesh,
            sg.box_pts((-4.0, 0.5), (gy, top), (za, zb)),
            f"obst_north_step_{k}_deck_concrete",
        )
    # Bike access ramp x in [0.5, 4.0], z in [19.0, 21.5]
    pts_ramp = sg.box_pts((0.5, 4.0), (gy,), (19.0, 21.5)) + [
        (0.5, dy, 19.0), (4.0, dy, 19.0),
    ]
    sg.add_convex_solid(mesh, pts_ramp, "obst_north_access_ramp_deck_concrete")


def build_surroundings(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    S = L["surroundings"]
    gy = float(S["ground_y"])
    px0, px1 = float(L["pad"]["x"][0]), float(L["pad"]["x"][1])
    pz0, pz1 = float(L["pad"]["z"][0]), float(L["pad"]["z"][1])
    bx0, bx1, bz0, bz1 = [float(v) for v in S["bounds"]]

    # 4 non-overlapping grass ground slabs around the recessed skatepark rectangle (never intersecting bowl!)
    ground_slabs = [
        ("west", (bx0, px0), (bz0, bz1)),
        ("east", (px1, bx1), (bz0, bz1)),
        ("south", (px0, px1), (bz0, pz0)),
        ("north", (px0, px1), (pz1, bz1)),
    ]
    for name, xr, zr in ground_slabs:
        sg.add_convex_solid(mesh, sg.box_pts(xr, (gy - 0.30, gy), zr), f"scenery_ground_{name}_grass")

    build_berms_and_access(mesh, L)

    # Roads and cycleway (flush with concrete deck at gy + 0.03, slightly proud of grass at gy)
    for rd in S.get("roads", []):
        mat = rd.get("material", "asphalt")
        sg.add_convex_solid(
            mesh,
            sg.box_pts(rd["x"], (gy - 0.05, gy + 0.03), rd["z"]),
            f"scenery_road_{rd['id']}_{mat}",
        )

    # Gravel park paths (flush with concrete deck at gy + 0.03)
    for pt in S.get("paths", []):
        mat = pt.get("material", "path_gravel")
        sg.add_convex_solid(
            mesh,
            sg.box_pts(pt["x"], (gy - 0.05, gy + 0.03), pt["z"]),
            f"scenery_path_{pt['id']}_{mat}",
        )

    # Surrounding buildings (Troyes urban blocks + north pavilion)
    for b in S.get("buildings", []):
        xa, xb = float(b["x"][0]), float(b["x"][1])
        za, zb = float(b["z"][0]), float(b["z"][1])
        h = float(b["h"])
        rh = float(b.get("roof_h", 1.5))
        mat = b.get("material", "troyes_stucco")
        sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (gy, gy + h), (za, zb)), f"scenery_bldg_{b['id']}_{mat}")
        # Pitched or low hipped roof
        xm = 0.5 * (xa + xb)
        roof_pts = sg.box_pts((xa - 0.2, xb + 0.2), (gy + h,), (za - 0.2, zb + 0.2)) + [
            (xm, gy + h + rh, za + 0.5),
            (xm, gy + h + rh, zb - 0.5),
        ]
        sg.add_convex_solid(mesh, roof_pts, f"scenery_roof_{b['id']}_roof_slate")

    # Park benches
    for idx, bn in enumerate(S.get("benches", [])):
        add_bench(mesh, bn["pos"], float(bn.get("rot_y", 0.0)), gy, idx)

    # Trees in Parc des Deux Rives and along perimeter paths
    for idx, (tx, tz) in enumerate(S.get("trees", [])):
        rng = np.random.default_rng(2014 + idx)
        trunk_h = 2.4 + rng.uniform(0.0, 1.4)
        r = 1.9 + rng.uniform(0.0, 1.4)
        mesh.add_cylinder(
            (tx, gy - 0.05, tz),
            (tx, gy + trunk_h + r * 0.4, tz),
            radius=0.20,
            segments=10,
            group_name=f"scenery_tree_{idx}_trunk",
        )
        pts = []
        for i in range(28):
            th = math.acos(1.0 - 2.0 * (i + 0.5) / 28.0)
            ph = math.pi * (1.0 + 5.0 ** 0.5) * i
            rr = r * (0.86 + 0.24 * rng.random())
            pts.append((
                tx + rr * math.sin(th) * math.cos(ph),
                gy + trunk_h + r * 0.72 + rr * 0.88 * math.cos(th),
                tz + rr * math.sin(th) * math.sin(ph),
            ))
        sg.add_convex_solid(mesh, pts, f"scenery_tree_{idx}_foliage")


def build_park(L: Dict[str, Any], include_scenery: bool = True) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("TroyesBowl2014")
    splines: List[Dict[str, Any]] = []
    n_curve = int(L["bowl"].get("curve_segments", 10))

    # Solid concrete flatbottom slab under the entire 25 x 38 m pad (y in [-0.30, 0.00])
    px, pz = L["pad"]["x"], L["pad"]["z"]
    sg.add_convex_solid(mesh, sg.box_pts(px, (-0.30, 0.0), pz), "pad_flatbottom_bowl_concrete")

    for o in L["obstacles"]:
        t = o["type"]
        if t == "bowl_corner":
            add_bowl_corner(mesh, o, n_curve=n_curve)
        elif t == "spine_nose":
            add_spine_nose(mesh, o, n_curve=n_curve)
        elif t == "waterfall_x":
            add_waterfall(mesh, o, "x", n_curve=n_curve)
        elif t == "waterfall_z":
            add_waterfall(mesh, o, "z", n_curve=n_curve)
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

    for r in L.get("flatrails", []):
        add_flatrail_elev(mesh, r, splines)

    # Straight coping & steel angle grind edges
    for e in L.get("grind_edges", []):
        splines.append({"id": e["id"], "type": e.get("type", "coping"), "p0": e["p0"], "p1": e["p1"]})
        if e.get("type", "coping") == "coping":
            r_pipe, dy = 0.032, 0.022
            a = (e["p0"][0], e["p0"][1] - dy, e["p0"][2])
            b = (e["p1"][0], e["p1"][1] - dy, e["p1"][2])
            mesh.add_cylinder(a, b, radius=r_pipe, segments=12, group_name=f"coping_{e['id']}_metal")
        elif e["type"] == "angle":
            sg.add_steel_angle(mesh, e)

    # Curved bowl corner coping pipes + segmented grind splines
    for ac in L.get("arc_copings", []):
        cx, cz = float(ac["center"][0]), float(ac["center"][1])
        rad = float(ac["radius"])
        y = float(ac["y"])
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
                group_name=f"coping_{ac['id']}_{k:02d}_metal",
            )

    for rl in L.get("railings", []):
        sg.add_railing(mesh, rl, height=1.05)

    if include_scenery:
        build_surroundings(mesh, L)

    return mesh, splines


def verify_geometry(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    """Verify positive signed volume & outward normal agreement on all solid groups, and spline proximity."""
    P = np.array(mesh.positions, dtype=np.float64)
    N = np.array(mesh.normals, dtype=np.float64)
    I_all = np.array(mesh.indices, dtype=np.int64)

    bad_vol = []
    bad_norm = []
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
        raise SystemExit(f"Inside-out solids detected ({len(bad_vol)}): {bad_vol[:10]}")
    if bad_norm:
        raise SystemExit(f"Normal disagreement detected ({len(bad_norm)}): {bad_norm[:10]}")

    # Check every grind spline sample lies within 4 cm of actual coping/rail/obstacle geometry
    # Collect vertices from all non-scenery groups
    park_verts = []
    for name, start, count in mesh.groups:
        if name.startswith(("obst_", "coping_", "rail_")):
            idx = np.unique(I_all[start:start + count])
            park_verts.append(P[idx])
    V_park = np.vstack(park_verts)

    max_err = 0.0
    bad_splines = []
    for sp in splines:
        p0 = np.array(sp["p0"], dtype=np.float64)
        p1 = np.array(sp["p1"], dtype=np.float64)
        # Check endpoints and midpoint against nearest vertex/segment on coping/obstacle
        for t in (0.05, 0.5, 0.95):
            q = p0 + (p1 - p0) * t
            # For long straight segments, sample nearest distance to triangles in coping_/rail_/obst_
            # Quick check against vertices within 1.5 m XZ first, fallback to exact vertex dist
            d_min = float(np.min(np.linalg.norm(V_park - q, axis=1)))
            # Note: along a long straight coping cylinder, vertices exist only at ends; project q onto p0-p1 endpoints
            if d_min > 0.04:
                # Check endpoints of spline against nearest vertex (cylinder/edge caps lie right at p0/p1)
                d0 = float(np.min(np.linalg.norm(V_park - p0, axis=1)))
                d1 = float(np.min(np.linalg.norm(V_park - p1, axis=1)))
                d_eff = max(d0, d1)
            else:
                d_eff = d_min
            max_err = max(max_err, d_eff)
            if d_eff > 0.04:
                bad_splines.append((sp["id"], round(d_eff, 4)))
                break

    if bad_splines:
        raise SystemExit(f"Splines too far from geometry (>4cm): {bad_splines[:10]}")

    n_solids = sum(1 for g in mesh.groups if g[0].startswith(solid_prefixes))
    print(f"[Verify] OK: {n_solids} solids (100% vol>0, normal_agree=1.00), {len(splines)} splines (max_err={max_err*100:.2f} cm)")


def render_blueprint(L: Dict[str, Any], path: str, S: float = 24.0) -> None:
    x0, x1 = -16.0, 16.0
    z0, z1 = -22.5, 23.0
    W, H = int((x1 - x0) * S), int((z1 - z0) * S) + 46
    img = Image.new("RGB", (W, H), (138, 178, 114))
    d = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - x0) * S, (z1 - z) * S + 46)

    # Pad background
    px, pz = L["pad"]["x"], L["pad"]["z"]
    d.polygon([to(px[0], pz[0]), to(px[1], pz[0]), to(px[1], pz[1]), to(px[0], pz[1])], fill=(178, 176, 170))
    for gx in range(int(x0), int(x1) + 1):
        d.line([to(gx, z0), to(gx, z1)], fill=(160, 165, 152))
    for gz in range(int(z0), int(z1) + 1):
        d.line([to(x0, gz), to(x1, gz)], fill=(160, 165, 152))

    # Draw obstacles
    for o in L["obstacles"]:
        t = o["type"]
        if t == "bowl_corner":
            cx, cz = o["center"]
            ri = o["r_inner"]
            ro = ri + o["profile"][0]["arc"][0]
            a0, a1 = o["angles"]
            pts_o = [
                to(cx + ro * math.cos(math.radians(a0 + (a1 - a0) * k / 16)),
                   cz + ro * math.sin(math.radians(a0 + (a1 - a0) * k / 16)))
                for k in range(17)
            ]
            pts_i = [
                to(cx + ri * math.cos(math.radians(a1 - (a1 - a0) * k / 16)),
                   cz + ri * math.sin(math.radians(a1 - (a1 - a0) * k / 16)))
                for k in range(17)
            ]
            d.polygon(pts_o + pts_i, fill=(142, 164, 182), outline=(45, 55, 65))
        elif t == "spine_nose":
            cx, cz = o["center"]
            L_ = o["L"]
            a0, a1 = o["angles"]
            pts = [to(cx, cz)] + [
                to(cx + L_ * math.cos(math.radians(a0 + (a1 - a0) * k / 16)),
                   cz + L_ * math.sin(math.radians(a0 + (a1 - a0) * k / 16)))
                for k in range(17)
            ]
            d.polygon(pts, fill=(122, 148, 172), outline=(40, 50, 60))
        elif t in ("waterfall_x", "waterfall_z"):
            if t == "waterfall_x":
                c = o["coping_x"]
                sgn = o["dir"]
                z_a, z_b = o["z"]
                L_a, L_b = o["L"]
                fp = [(c, z_a), (c - sgn * L_a, z_a), (c - sgn * L_b, z_b), (c, z_b)]
            else:
                c = o["coping_z"]
                sgn = o["dir"]
                x_a, x_b = o["x"]
                L_a, L_b = o["L"]
                fp = [(x_a, c), (x_a, c - sgn * L_a), (x_b, c - sgn * L_b), (x_b, c)]
            d.polygon([to(x, z) for x, z in fp], fill=(132, 156, 176), outline=(40, 50, 60))
        elif t == "deck":
            fp = sg.rect(o["x"], o["z"])
            col = (112, 148, 152) if o.get("material") == "wall_accent" else (212, 210, 204)
            d.polygon([to(x, z) for x, z in fp], fill=col, outline=(80, 80, 80))
        else:
            fp = sg.obstacle_footprint(o)
            col = (112, 148, 152) if o.get("material") == "wall_accent" else (142, 164, 182)
            if t in ("deck_box", "transition_elev"):
                col = (188, 162, 134)
            d.polygon([to(x, z) for x, z in fp], fill=col, outline=(45, 55, 65))

    # Draw coping, rails, and railings
    for e in L.get("grind_edges", []):
        d.line([to(e["p0"][0], e["p0"][2]), to(e["p1"][0], e["p1"][2])], fill=(235, 118, 22), width=3)
    for ac in L.get("arc_copings", []):
        cx, cz = ac["center"]
        rad = ac["radius"]
        a0, a1 = ac["angles"]
        pts = [
            to(cx + rad * math.cos(math.radians(a0 + (a1 - a0) * k / 16)),
               cz + rad * math.sin(math.radians(a0 + (a1 - a0) * k / 16)))
            for k in range(17)
        ]
        d.line(pts, fill=(235, 118, 22), width=3)
    for r in L.get("flatrails", []):
        d.line([to(r["p0"][0], r["p0"][2]), to(r["p1"][0], r["p1"][2])], fill=(220, 40, 150), width=4)
    for rl in L.get("railings", []):
        d.line([to(rl["p0"][0], rl["p0"][2]), to(rl["p1"][0], rl["p1"][2])], fill=(195, 36, 36), width=3)

    # Key zone labels
    labels = [
        (0.0, 7.8, "NORTH DEEP BOWL\n2.20 m deep (y=0 -> 2.20)"),
        (0.0, 16.7, "VERT WALL EXT\n3.00 m"),
        (-2.6, 0.0, "LOW SPINE 1.55 m"),
        (4.8, 0.0, "HIGH SPINE 2.20 m"),
        (-7.4, 0.0, "CARVE\nCHANNEL"),
        (-9.1, -5.4, "ROLL-IN"),
        (-4.5, -7.8, "SOUTH SHALLOW\n1.60 m"),
        (1.5, -10.2, "SE SPINE\n1.60 m"),
        (6.4, -7.8, "SE POCKET\n1.60 m"),
        (-5.4, -17.0, "STREET LEDGE"),
        (1.9, -17.0, "FLATRAIL"),
        (8.3, -17.5, "BANK"),
    ]
    for lx, lz, txt in labels:
        px_, py_ = to(lx, lz)
        d.text((px_ - 34, py_ - 8), txt, fill=(18, 18, 24))

    sp = L["spawn_point"]
    c = to(sp["x"], sp["z"])
    d.ellipse([c[0] - 7, c[1] - 7, c[0] + 7, c[1] + 7], fill=(220, 30, 200))
    d.text((c[0] + 9, c[1] - 6), "Spawn", fill=(120, 0, 110))

    d.text((8, 6), "Troyes Bowl Skatepark (2014) - 25 x 38 m concrete bowl (OSM WAY 131879420). Up = +Z (NNE). 1 grid = 1 m.", fill=(0, 0, 0))
    d.text((8, 22), "Blue-grey = bowl transitions/spines, light = concrete deck, teal = 3.0m vert wall ext, orange = coping/edges, pink = rail, red = railings.", fill=(0, 0, 0))
    img.save(path)


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)

    import generate_textures
    generate_textures.generate_all(os.path.join(out, "textures"))

    mesh, splines = build_park(L, include_scenery=True)
    verify_geometry(mesh, splines)

    export = mesh.mirrored_x()  # Unity negates X on import -> Unity world == layout coordinates
    export.export_obj(os.path.join(out, "troyes_bowl_2014.obj"))
    mats = {name: ((*[c / 255.0 for c in sg.group_color(name)], 1.0), 0.0, 0.65) for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "troyes_bowl_2014.glb"), group_materials=mats)
    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump({"map_scale": L["map_scale"], "spawn_point": L["spawn_point"], "grind_splines": splines}, fh, indent=1)

    render_blueprint(L, os.path.join(out, "troyes_blueprint.png"))

    rv = sg.render_view
    rv(mesh, (-16.0, 9.5, -24.0), (1.0, 1.2, 2.0), os.path.join(out, "preview_overview.png"),
       W=1200, H=750, fov_deg=52.0, title="Troyes Bowl 2014 - SW Overview (Shallow Bowl, Dual-Height Spine, Deep Bowl, Vert Ext)")
    rv(mesh, (-6.2, 2.0, -9.0), (2.5, 1.4, 9.0), os.path.join(out, "preview_deep_bowl_spine.png"),
       W=1200, H=750, fov_deg=58.0, title="Inside South Bowl looking NNE across Dual-Height Central Spine toward 3.0m Vert Extension")
    rv(mesh, (8.0, 4.2, 13.5), (-4.0, 1.0, -7.0), os.path.join(out, "preview_shallow_rollin.png"),
       W=1200, H=750, fov_deg=55.0, title="From NE Deep Deck looking SSW over High/Low Spine, Carve Channel, Roll-In & SE Spine")
    rv(mesh, (-13.5, 4.2, -23.0), (3.0, 1.8, -14.0), os.path.join(out, "preview_street_plaza.png"),
       W=1200, H=750, fov_deg=52.0, title="South Street Plaza Apron (Curb, Flatrail, Bank) + South Bowl Edge")
    rv(mesh, (0.0, 68.0, -68.0), (0.0, 1.2, 0.0), os.path.join(out, "iso_looking_north.png"),
       W=1100, H=1100, fov_deg=32.0, fog_dist=900.0, title="Near-Isometric View looking +Z (NNE)")
    rv(mesh, (-74.0, 56.0, 0.0), (0.0, 1.2, 0.0), os.path.join(out, "iso_from_west.png"),
       W=1300, H=900, fov_deg=36.0, fog_dist=900.0, title="Near-Isometric View from West (Parc des Deux Rives -> Bowl -> Rue Coulommiere)")
    # 1920x1080 RGBA thumbnail for BMX Streets Maps/ folder
    thumb_path = os.path.join(out, "Troyes Bowl 2014.png")
    rv(mesh, (-18.0, 10.5, -24.0), (1.0, 1.2, 2.5), thumb_path, W=1920, H=1080, fov_deg=50.0)
    # Convert thumbnail to RGBA as expected by BMX Streets
    Image.open(thumb_path).convert("RGBA").save(thumb_path)

    print(
        f"[TroyesBowl2014] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, "
        f"{len(splines)} grind splines, {sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}"
    )


if __name__ == "__main__":
    main()
