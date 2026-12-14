"""Generator for the Skatepark Silberhoehe (Halle/Saale) BMX Streets map.

Everything comes from layout.json (meters, +X east, +Z north towards the school, Y up).
Every obstacle is built from closed convex solids (brute-force convex hull, outward-facing
triangles), so ramps are solid for PhysX and do not flicker. Exports are X-mirrored like the
Bockenem map, because Unity negates X when importing OBJ/glTF.

Outputs in output/:
- silberhoehe_skatepark.obj / .glb   full map (park + surroundings), X-mirrored for Unity
- grind_splines.json                 map_scale, spawn point, grind edges (Unity world space)
- silberhoehe_blueprint.png          top-down plan with labels
- preview_*.png                      shaded perspective previews to compare with references/
- Skatepark Silberhoehe.png          map thumbnail for BMX Streets
"""

from __future__ import annotations

import itertools
import json
import math
import os
import sys
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))

from mesh_utils import MeshBuilder  # noqa: E402

Vec3 = Tuple[float, float, float]

# ---------------------------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------------------------


def add_convex_solid(mesh: MeshBuilder, points: Sequence[Vec3], group: str, uv_scale: float = 0.5) -> None:
    """Closed convex hull of `points` with flat, outward-facing faces (brute force, n <= ~16)."""
    P = []
    for p in points:
        if all(math.dist(p, q) > 1e-6 for q in P):
            P.append(tuple(float(c) for c in p))
    A = np.array(P, dtype=np.float64)
    n = len(A)
    eps = 1e-7
    planes: Dict[Tuple[float, ...], Tuple[np.ndarray, List[int]]] = {}
    for i, j, k in itertools.combinations(range(n), 3):
        nrm = np.cross(A[j] - A[i], A[k] - A[i])
        ln = np.linalg.norm(nrm)
        if ln < 1e-10:
            continue
        nrm /= ln
        s = A @ nrm - nrm @ A[i]
        if np.all(s <= eps):
            out = nrm
        elif np.all(s >= -eps):
            out = -nrm
            s = -s
        else:
            continue
        key = tuple(np.round(np.append(out, out @ A[i]), 5))
        if key not in planes:
            planes[key] = (out, [m for m in range(n) if abs(s[m]) < 1e-6])

    start = mesh.begin_group(group)
    for out, idx in planes.values():
        if len(idx) < 3:
            continue
        c = A[idx].mean(axis=0)
        u = A[idx[0]] - c
        u /= np.linalg.norm(u)
        w = np.cross(out, u)
        idx = sorted(idx, key=lambda m: math.atan2((A[m] - c) @ w, (A[m] - c) @ u))  # CCW seen from outside
        ax = int(np.argmax(np.abs(out)))
        verts = []
        for m in idx:
            x, y, z = A[m]
            uv = (x, z) if ax == 1 else ((z, y) if ax == 0 else (x, y))
            verts.append(mesh.add_vertex((x, y, z), tuple(out), (uv[0] * uv_scale, uv[1] * uv_scale)))
        for t in range(1, len(verts) - 1):
            mesh.add_triangle(verts[0], verts[t], verts[t + 1])
    mesh.end_group(group, start)


def box_pts(x: Sequence[float], y: Sequence[float], z: Sequence[float]) -> List[Vec3]:
    return [(a, b, c) for a in x for b in y for c in z]


def bank_pts(x: Sequence[float], z: Sequence[float], h: float, rise: str) -> List[Vec3]:
    """Wedge on the footprint x*z: height 0 on the low side, h on the side named by `rise`."""
    pts = box_pts(x, (0.0,), z)
    if rise == "+z":
        pts += [(x[0], h, z[1]), (x[1], h, z[1])]
    elif rise == "-z":
        pts += [(x[0], h, z[0]), (x[1], h, z[0])]
    elif rise == "+x":
        pts += [(x[1], h, z[0]), (x[1], h, z[1])]
    elif rise == "-x":
        pts += [(x[0], h, z[0]), (x[0], h, z[1])]
    else:
        raise ValueError(rise)
    return pts


def signed_volume(mesh: MeshBuilder, start: int, count: int) -> float:
    P = np.array(mesh.positions)
    I = np.array(mesh.indices[start:start + count]).reshape(-1, 3)
    a, b, c = P[I[:, 0]], P[I[:, 1]], P[I[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


# ---------------------------------------------------------------------------------------------
# Park
# ---------------------------------------------------------------------------------------------


def build_obstacle(mesh: MeshBuilder, o: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    t, oid = o["type"], o["id"]
    x, z, h = o["x"], o["z"], o["h"]

    def spline(name: str, kind: str, p0: Vec3, p1: Vec3) -> None:
        splines.append({"id": f"{oid}_{name}", "type": kind, "p0": [round(v, 4) for v in p0], "p1": [round(v, 4) for v in p1]})

    if t == "deck":
        add_convex_solid(mesh, box_pts(x, (0.0, h), z), f"obst_{oid}_brick_deck")
    elif t == "bank":
        add_convex_solid(mesh, bank_pts(x, z, h, o["rise"]), f"obst_{oid}_green_paint")
        r = o["rise"]
        if r == "+z":
            spline("top_edge", "coping", (x[0], h, z[1]), (x[1], h, z[1]))
        elif r == "-z":
            spline("top_edge", "coping", (x[0], h, z[0]), (x[1], h, z[0]))
        elif r == "+x":
            spline("top_edge", "coping", (x[1], h, z[0]), (x[1], h, z[1]))
        else:
            spline("top_edge", "coping", (x[0], h, z[0]), (x[0], h, z[1]))
    elif t == "quarter":
        # curved transition (circular arc, horizontal at the bottom) as convex strips
        r = o["rise"]
        L = (z[1] - z[0]) if r in ("+z", "-z") else (x[1] - x[0])
        R = (L * L + h * h) / (2 * h)
        N = 10
        prof = [(L * i / N, R - math.sqrt(max(R * R - (L * i / N) ** 2, 0.0))) for i in range(N + 1)]
        for i in range(N):
            (d0, y0), (d1, y1) = prof[i], prof[i + 1]
            if r == "+z":
                pts = box_pts(x, (0.0,), (z[0] + d0, z[0] + d1)) + [(x[0], y0, z[0] + d0), (x[1], y0, z[0] + d0), (x[0], y1, z[0] + d1), (x[1], y1, z[0] + d1)]
            elif r == "-z":
                pts = box_pts(x, (0.0,), (z[1] - d1, z[1] - d0)) + [(x[0], y0, z[1] - d0), (x[1], y0, z[1] - d0), (x[0], y1, z[1] - d1), (x[1], y1, z[1] - d1)]
            elif r == "+x":
                pts = box_pts((x[0] + d0, x[0] + d1), (0.0,), z) + [(x[0] + d0, y0, z[0]), (x[0] + d0, y0, z[1]), (x[0] + d1, y1, z[0]), (x[0] + d1, y1, z[1])]
            else:
                pts = box_pts((x[1] - d1, x[1] - d0), (0.0,), z) + [(x[1] - d0, y0, z[0]), (x[1] - d0, y0, z[1]), (x[1] - d1, y1, z[0]), (x[1] - d1, y1, z[1])]
            add_convex_solid(mesh, pts, f"obst_{oid}_s{i:02d}_green_paint")
        edge = {"+z": ((x[0], h, z[1]), (x[1], h, z[1])), "-z": ((x[0], h, z[0]), (x[1], h, z[0])),
                "+x": ((x[1], h, z[0]), (x[1], h, z[1])), "-x": ((x[0], h, z[0]), (x[0], h, z[1]))}[r]
        spline("coping", "coping", *edge)
    elif t == "flatrail":
        # low square-tube flat rail on posts (ref07), runs along Z at x
        xr = float(x)
        g = f"obst_{oid}_metal"
        start = mesh.begin_group(g)
        mesh.add_box((xr, h - 0.025, (z[0] + z[1]) / 2), (0.05, 0.05, z[1] - z[0]))
        for zp in (z[0] + 0.15, (z[0] + z[1]) / 2, z[1] - 0.15):
            mesh.add_box((xr, (h - 0.05) / 2, zp), (0.05, h - 0.05, 0.05))
            mesh.add_box((xr, 0.005, zp), (0.18, 0.01, 0.18))
        mesh.end_group(g, start)
        spline("rail", "rail", (xr, h, z[0]), (xr, h, z[1]))
    elif t == "valley_corner":
        # inside corner between a bank rising +z (west part) and a bank rising +x (east part):
        # height = max of both planes, split along the diagonal into two convex pieces
        x0, x1, z0, z1 = x[0], x[1], z[0], z[1]
        add_convex_solid(mesh, [(x0, 0, z0), (x0, 0, z1), (x1, 0, z1), (x0, h, z1), (x1, h, z1)], f"obst_{oid}_a_green_paint")
        add_convex_solid(mesh, [(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x1, h, z0), (x1, h, z1)], f"obst_{oid}_b_green_paint")
    elif t == "kicker":
        top = o.get("top", 0.0)
        r = o["rise"]
        if r in ("+z", "-z"):
            zs = (z[0], z[1] - top) if r == "+z" else (z[0] + top, z[1])
            add_convex_solid(mesh, bank_pts(x, zs, h, r), f"obst_{oid}_ramp_green_paint")
            ztop = (z[1] - top, z[1]) if r == "+z" else (z[0], z[0] + top)
            add_convex_solid(mesh, box_pts(x, (0.0, h), ztop), f"obst_{oid}_top_green_paint")
            zl = zs[1] if r == "+z" else zs[0]
            spline("lip", "coping", (x[0], h, zl), (x[1], h, zl))
        else:
            xs = (x[0], x[1] - top) if r == "+x" else (x[0] + top, x[1])
            add_convex_solid(mesh, bank_pts(xs, z, h, r), f"obst_{oid}_ramp_green_paint")
            xtop = (x[1] - top, x[1]) if r == "+x" else (x[0], x[0] + top)
            add_convex_solid(mesh, box_pts(xtop, (0.0, h), z), f"obst_{oid}_top_green_paint")
            xl = xs[1] if r == "+x" else xs[0]
            spline("lip", "coping", (xl, h, z[0]), (xl, h, z[1]))
    elif t == "funbox":
        ramp = o["ramp"]
        add_convex_solid(mesh, box_pts(x, (0.0, h), z), f"obst_{oid}_box_green_paint")
        add_convex_solid(mesh, bank_pts(x, (z[0] - ramp, z[0]), h, "+z"), f"obst_{oid}_ramp_south_green_paint")
        add_convex_solid(mesh, bank_pts(x, (z[1], z[1] + ramp), h, "-z"), f"obst_{oid}_ramp_north_green_paint")
        spline("ledge_east", "ledge", (x[1], h, z[0]), (x[1], h, z[1]))
        spline("ledge_west", "ledge", (x[0], h, z[0]), (x[0], h, z[1]))
    elif t == "pyramid":
        tx, tz = o["top_x"], o["top_z"]
        add_convex_solid(mesh, box_pts(x, (0.0,), z) + box_pts(tx, (h,), tz), f"obst_{oid}_green_paint")
        c = [(tx[0], tz[0]), (tx[1], tz[0]), (tx[1], tz[1]), (tx[0], tz[1])]
        for k in range(4):
            a, b = c[k], c[(k + 1) % 4]
            spline(f"top_edge_{k}", "ledge", (a[0], h, a[1]), (b[0], h, b[1]))
    else:
        raise ValueError(f"unknown obstacle type {t}")


def add_railing(mesh: MeshBuilder, r: Dict[str, Any], height: float = 1.0) -> None:
    p0, p1 = np.array(r["p0"], float), np.array(r["p1"], float)
    L = float(np.linalg.norm(p1 - p0))
    n_posts = max(2, int(math.ceil(L / 1.8)) + 1)
    g = f"{r['id']}_metal"
    for k in range(n_posts):
        p = p0 + (p1 - p0) * k / (n_posts - 1)
        mesh.add_cylinder(tuple(p), (p[0], p[1] + height, p[2]), radius=0.024, segments=10, group_name=g)
    for hh in (height, height * 0.5):
        a, b = p0 + [0, hh, 0], p1 + [0, hh, 0]
        mesh.add_cylinder(tuple(a), tuple(b), radius=0.022, segments=10, group_name=g)


def add_fence_line(mesh: MeshBuilder, a: Tuple[float, float], b: Tuple[float, float], name: str, height: float = 1.1) -> None:
    """Low galvanized bar fence (ref05/06): posts every 2.5 m, top/bottom rails, vertical bars every 0.12 m."""
    ax_, az_ = a
    bx_, bz_ = b
    L = math.hypot(bx_ - ax_, bz_ - az_)
    if L < 0.1:
        return
    g = f"scenery_fence_{name}"
    start = mesh.begin_group(g)
    ux, uz = (bx_ - ax_) / L, (bz_ - az_) / L
    rot = -math.degrees(math.atan2(uz, ux))
    for k in range(int(L // 2.5) + 1):
        d = min(k * 2.5, L)
        mesh.add_box((ax_ + ux * d, height * 0.5, az_ + uz * d), (0.06, height, 0.06), rot_y_deg=rot)
    for hh in (0.12, height - 0.08):
        mesh.add_box(((ax_ + bx_) / 2, hh, (az_ + bz_) / 2), (L, 0.04, 0.02), rot_y_deg=rot)
    for k in range(int(L / 0.12) + 1):
        d = k * 0.12
        mesh.add_box((ax_ + ux * d, height * 0.5, az_ + uz * d), (0.008, height - 0.1, 0.008), rot_y_deg=rot)
    mesh.end_group(g, start)


def add_tree(mesh: MeshBuilder, x: float, z: float, k: int) -> None:
    rng = np.random.default_rng(100 + k)
    trunk_h = 2.0 + rng.uniform(0, 1.0)
    r = 1.6 + rng.uniform(0, 1.2)
    mesh.add_cylinder((x, -0.05, z), (x, trunk_h + r * 0.4, z), radius=0.18, segments=10, group_name=f"scenery_tree_{k}_trunk")
    pts = []
    for i in range(30):
        th = math.acos(1 - 2 * (i + 0.5) / 30)
        ph = math.pi * (1 + 5 ** 0.5) * i
        rr = r * (0.85 + 0.25 * rng.random())
        pts.append((x + rr * math.sin(th) * math.cos(ph), trunk_h + r + rr * 1.15 * math.cos(th), z + rr * math.sin(th) * math.sin(ph)))
    add_convex_solid(mesh, pts, f"scenery_tree_{k}_canopy")


def add_building(mesh: MeshBuilder, x, z, h, name: str, floors: int, window_rgb_group: str = "window_glass") -> None:
    add_convex_solid(mesh, box_pts(x, (0.0, h), z), f"scenery_{name}_walls", uv_scale=0.25)
    # window bands on all four facades
    fh = h / floors
    start = mesh.begin_group(f"scenery_{name}_{window_rgb_group}")
    for f in range(floors):
        y = fh * (f + 0.55)
        wh = fh * 0.45
        mesh.add_box(((x[0] + x[1]) / 2, y, z[0] - 0.03), (x[1] - x[0] - 1.0, wh, 0.05))
        mesh.add_box(((x[0] + x[1]) / 2, y, z[1] + 0.03), (x[1] - x[0] - 1.0, wh, 0.05))
        mesh.add_box((x[0] - 0.03, y, (z[0] + z[1]) / 2), (0.05, wh, z[1] - z[0] - 1.0))
        mesh.add_box((x[1] + 0.03, y, (z[0] + z[1]) / 2), (0.05, wh, z[1] - z[0] - 1.0))
    mesh.end_group(f"scenery_{name}_{window_rgb_group}", start)


def add_hedge(mesh: MeshBuilder, a: Sequence[float], b: Sequence[float], k: int) -> None:
    rng = np.random.default_rng(500 + k)
    L = math.dist(a, b)
    n = max(1, int(L / 1.4))
    for i in range(n + 1):
        t = i / max(n, 1)
        cx, cz = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        r = 0.7 + 0.25 * rng.random()
        pts = []
        for j in range(18):
            th = math.acos(1 - 2 * (j + 0.5) / 18)
            ph = math.pi * (1 + 5 ** 0.5) * j
            pts.append((cx + r * math.sin(th) * math.cos(ph), 0.75 + 0.8 * r * math.cos(th), cz + r * math.sin(th) * math.sin(ph)))
        add_convex_solid(mesh, pts, f"scenery_hedge_{k}_{i}")


def add_bike_rack(mesh: MeshBuilder, x: float, z: float) -> None:
    g = "scenery_bike_rack_metal"
    for dx in (-0.35, 0.35):
        mesh.add_cylinder((x + dx, 0.0, z), (x + dx, 0.8, z), radius=0.024, segments=8, group_name=g)
    mesh.add_cylinder((x - 0.35, 0.8, z), (x + 0.35, 0.8, z), radius=0.024, segments=8, group_name=g)


def build_surroundings(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    s = L["scenery"]
    px, pz = L["pad"]["x"], L["pad"]["z"]
    off = s["fence_offset"]
    fh = s.get("fence_height", 1.1)
    add_convex_solid(mesh, box_pts((-70.0, 70.0), (-0.20, -0.02), (-60.0, 70.0)), "scenery_lawn_grass", uv_scale=0.2)
    # paved strip between pad and fence (walkway around the park)
    fx0, fx1, fz0, fz1 = px[0] - off, px[1] + off, pz[0] - off, pz[1] + off
    add_convex_solid(mesh, box_pts((fx0, fx1), (-0.12, -0.005), (fz0, fz1)), "scenery_walkway_path_asphalt", uv_scale=0.5)
    # low galvanized fence (ref05/06) with the entrance gap on the north side (ref07)
    g0, g1 = s["gate_north_x"]
    add_fence_line(mesh, (fx0, fz1), (g0, fz1), "north_west", fh)
    add_fence_line(mesh, (g1, fz1), (fx1, fz1), "north_east", fh)
    add_fence_line(mesh, (fx1, fz1), (fx1, fz0), "east", fh)
    add_fence_line(mesh, (fx1, fz0), (fx0, fz0), "south", fh)
    add_fence_line(mesh, (fx0, fz0), (fx0, fz1), "west", fh)
    # access road north of the park (school across it) + entrance path
    z0, z1 = s["road_north_z"]
    add_convex_solid(mesh, box_pts((-70.0, 70.0), (-0.10, 0.0), (z0, z1)), "scenery_road_path_north_asphalt", uv_scale=0.5)
    add_convex_solid(mesh, box_pts((g0, g1), (-0.10, -0.004), (fz1, z0)), "scenery_entrance_path_asphalt", uv_scale=0.5)
    # grass-paver parking lot west of the park
    pk = s["parking_grass_pavers"]
    add_convex_solid(mesh, box_pts(pk["x"], (-0.10, 0.0), pk["z"]), "scenery_parking_grass_pavers_brick", uv_scale=0.5)
    # 'Halle rollt' sign on the north fence
    sx = s["sign_halle_rollt"]["x"]
    add_convex_solid(mesh, box_pts((sx - 0.4, sx + 0.4), (0.5, 1.1), (fz1 - 0.05, fz1 - 0.02)), "scenery_sign_blue_panel")
    # loose crowd barrier
    b = s["barrier"]
    add_fence_line(mesh, (b["x"][0], b["z"]), (b["x"][1], b["z"]), "barrier_mobile", height=1.1)
    for k, (a, bb) in enumerate(s.get("hedges", [])):
        add_hedge(mesh, a, bb, k)
    br = s.get("bike_racks")
    if br:
        for bx in br["x"]:
            add_bike_rack(mesh, bx, br["z"])
    # buildings
    sc = s["school"]
    add_building(mesh, (sc["blue_x"][1], sc["x"][1]), sc["z"], sc["h"], "school_yellow", 3)
    add_building(mesh, sc["blue_x"], sc["z"], sc["h"], "school_blue", 3)
    hr = s["highrise"]
    add_building(mesh, hr["x"], hr["z"], hr["h"], "highrise_white_base", 11)
    sh = s["sports_hall"]
    add_convex_solid(mesh, box_pts(sh["x"], (0.0, sh["h"]), sh["z"]), "scenery_sports_hall_white_base_walls", uv_scale=0.25)
    xm = (sh["x"][0] + sh["x"][1]) / 2
    add_convex_solid(mesh, box_pts(sh["x"], (sh["h"],), sh["z"]) + [(xm, sh["h"] + 1.2, sh["z"][0]), (xm, sh["h"] + 1.2, sh["z"][1])],
                     "scenery_sports_hall_roof")
    for k, (tx, tz) in enumerate(s["trees"]):
        add_tree(mesh, float(tx), float(tz), k)


def build_park(L: Dict[str, Any], include_scenery: bool = True) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("SilberhoeheSkatepark")
    splines: List[Dict[str, Any]] = []
    p = L["pad"]
    add_convex_solid(mesh, box_pts(p["x"], (-p["thickness"], 0.0), p["z"]), "pad_concrete_slabs")
    for o in L["obstacles"]:
        build_obstacle(mesh, o, splines)
    for r in L["railings"]:
        add_railing(mesh, r)
    if include_scenery:
        build_surroundings(mesh, L)
    return mesh, splines


# ---------------------------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------------------------

COLORS = [
    ("green_paint", (96, 168, 82)), ("brick", (150, 140, 132)), ("pad_concrete", (178, 176, 170)),
    ("grass_pavers", (128, 122, 100)), ("hedge", (58, 104, 50)), ("roof", (150, 152, 156)),
    ("metal", (120, 124, 130)), ("fence", (150, 155, 160)), ("grass", (96, 140, 70)), ("asphalt", (110, 110, 112)),
    ("canopy", (60, 110, 55)), ("trunk", (90, 70, 50)), ("school_blue_walls", (52, 96, 190)),
    ("school_yellow_walls", (236, 196, 80)), ("window_glass", (40, 52, 66)), ("sign_blue", (40, 110, 200)),
    ("walls", (226, 224, 218)),
]


def group_color(name: str) -> Tuple[int, int, int]:
    for key, col in COLORS:
        if key in name:
            return col
    return (180, 180, 180)


def render_view(mesh: MeshBuilder, cam: Vec3, look: Vec3, path: str, W: int = 1280, H: int = 720,
                fov_deg: float = 70.0, title: str = "") -> None:
    """Small z-buffer rasterizer with near-plane clipping and flat Lambert shading."""
    P = np.array(mesh.positions)
    I = np.array(mesh.indices).reshape(-1, 3)
    names = np.empty(len(I), dtype=object)
    for name, start, count in mesh.groups:
        names[start // 3:(start + count) // 3] = name
    cam_v, look_v = np.array(cam, float), np.array(look, float)
    f = look_v - cam_v
    f /= np.linalg.norm(f)
    # +X east, +Z north, Y up is a left-handed frame (like Unity): looking north, east is on the right
    r = np.cross([0.0, 1.0, 0.0], f)
    r /= np.linalg.norm(r)
    u = np.cross(f, r)
    rel = P - cam_v
    C = np.stack([rel @ r, rel @ u, rel @ f], axis=1)  # camera space (right, up, forward)
    fpx = (W / 2) / math.tan(math.radians(fov_deg) / 2)
    near = 0.1
    sun = np.array([-0.45, 0.8, -0.4])
    sun /= np.linalg.norm(sun)
    color = np.zeros((H, W, 3), np.float32)
    color[:] = (205, 218, 232)
    inv_z = np.zeros((H, W), np.float32)  # 1/depth, 0 = far
    for ti, (ia, ib, ic) in enumerate(I):
        a, b, c = P[ia], P[ib], P[ic]
        n = np.cross(b - a, c - a)
        ln = np.linalg.norm(n)
        if ln < 1e-12 or n @ (cam_v - a) <= 0:
            continue
        n /= ln
        poly = [C[ia], C[ib], C[ic]]
        if all(v[2] < near for v in poly):
            continue
        if any(v[2] < near for v in poly):  # clip against the near plane
            out = []
            for k in range(3):
                p0, p1 = poly[k], poly[(k + 1) % 3]
                if p0[2] >= near:
                    out.append(p0)
                if (p0[2] >= near) != (p1[2] >= near):
                    t = (near - p0[2]) / (p1[2] - p0[2])
                    out.append(p0 + (p1 - p0) * t)
            poly = out
        col = np.array(group_color(names[ti]), np.float32) * (0.45 + 0.55 * max(0.0, float(n @ sun)))
        dist = float(np.mean([v[2] for v in poly]))
        fog = min(1.0, dist / 160.0)
        col = col * (1 - fog) + 210 * fog
        sp = [(W / 2 + fpx * v[0] / v[2], H / 2 - fpx * v[1] / v[2], 1.0 / v[2]) for v in poly]
        for k in range(1, len(sp) - 1):
            (x0, y0, w0), (x1, y1, w1), (x2, y2, w2) = sp[0], sp[k], sp[k + 1]
            xmin, xmax = max(int(min(x0, x1, x2)), 0), min(int(max(x0, x1, x2)) + 1, W)
            ymin, ymax = max(int(min(y0, y1, y2)), 0), min(int(max(y0, y1, y2)) + 1, H)
            if xmin >= xmax or ymin >= ymax:
                continue
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(den) < 1e-9:
                continue
            xs, ys = np.meshgrid(np.arange(xmin, xmax) + 0.5, np.arange(ymin, ymax) + 0.5)
            l0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
            l1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
            l2 = 1 - l0 - l1
            inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
            if not inside.any():
                continue
            wz = l0 * w0 + l1 * w1 + l2 * w2
            zb = inv_z[ymin:ymax, xmin:xmax]
            win = inside & (wz > zb)
            zb[win] = wz[win]
            color[ymin:ymax, xmin:xmax][win] = col
    img = Image.fromarray(np.clip(color, 0, 255).astype(np.uint8), "RGB")
    if title:
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 26], fill=(255, 255, 255))
        d.text((10, 7), title, fill=(20, 20, 20))
    img.save(path)


def render_blueprint(L: Dict[str, Any], path: str, S: float = 28.0) -> None:
    px, pz = L["pad"]["x"], L["pad"]["z"]
    m = 3.0
    W = int((px[1] - px[0] + 2 * m) * S)
    H = int((pz[1] - pz[0] + 2 * m) * S)
    img = Image.new("RGB", (W, H), (236, 240, 232))
    d = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - px[0] + m) * S, (pz[1] + m - z) * S)

    d.rectangle([to(px[0], pz[1]), to(px[1], pz[0])], fill=(200, 198, 192), outline=(90, 90, 90))
    for x in range(int(px[0]), int(px[1]) + 1):
        d.line([to(x, pz[0]), to(x, pz[1])], fill=(188, 186, 180))
    for z in range(int(pz[0]), int(pz[1]) + 1):
        d.line([to(px[0], z), to(px[1], z)], fill=(188, 186, 180))
    for o in L["obstacles"]:
        x, z = o["x"], o["z"]
        if o["type"] == "flatrail":
            d.line([to(x, z[0]), to(x, z[1])], fill=(60, 60, 200), width=4)
            lx, ly = to(x, z[1])
            d.text((lx + 6, ly), f"{o['id']}\nh={o['h']} m", fill=(10, 10, 10))
            continue
        col = (150, 140, 132) if o["type"] == "deck" else (110, 178, 96)
        if o["type"] == "funbox":  # ramps on the south and north side
            d.rectangle([to(x[0], z[1] + o["ramp"]), to(x[1], z[0] - o["ramp"])], fill=(150, 205, 135), outline=(40, 40, 40))
        if o["type"] == "pyramid":
            d.rectangle([to(x[0], z[1]), to(x[1], z[0])], fill=col, outline=(40, 40, 40))
            col = (85, 150, 75)
            x, z = o["top_x"], o["top_z"]
        d.rectangle([to(x[0], z[1]), to(x[1], z[0])], fill=col, outline=(40, 40, 40))
        x, z = o["x"], o["z"]
        if o["type"] in ("bank", "kicker", "quarter"):
            r = o["rise"]
            cx, cz = (x[0] + x[1]) / 2, (z[0] + z[1]) / 2
            dx, dz = {"+x": (1, 0), "-x": (-1, 0), "+z": (0, 1), "-z": (0, -1)}[r]
            d.line([to(cx - dx * 0.8, cz - dz * 0.8), to(cx + dx * 0.8, cz + dz * 0.8)], fill=(20, 60, 20), width=3)
            tip = to(cx + dx * 0.8, cz + dz * 0.8)
            d.ellipse([tip[0] - 5, tip[1] - 5, tip[0] + 5, tip[1] + 5], fill=(20, 60, 20))
        lx, ly = to(x[0], z[1])
        d.text((lx + 4, ly + 3), f"{o['id']}\nh={o['h']} m", fill=(10, 10, 10))
    for r in L["railings"]:
        d.line([to(r["p0"][0], r["p0"][2]), to(r["p1"][0], r["p1"][2])], fill=(200, 40, 40), width=3)
    sp = L["spawn_point"]
    c = to(sp["x"], sp["z"])
    d.ellipse([c[0] - 7, c[1] - 7, c[0] + 7, c[1] + 7], fill=(220, 30, 200))
    d.text((c[0] + 9, c[1] - 6), "Spawn", fill=(120, 0, 110))
    d.text((8, 8), "Skatepark Silberhoehe - FIRST DRAFT from photos.  N = up (school).  1 grid = 1 m.  "
                   "Dot = high end of bank/kicker.  Red = railing", fill=(0, 0, 0))
    img.save(path)


# ---------------------------------------------------------------------------------------------


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)

    mesh, splines = build_park(L)
    bad = []
    for name, start, count in mesh.groups:
        if name.startswith(("obst_", "pad_")):
            vol = signed_volume(mesh, start, count)
            if vol <= 0:
                bad.append((name, vol))
    if bad:
        raise SystemExit(f"Inside-out solids: {bad}")

    export = mesh.mirrored_x()  # Unity negates X on import -> world == layout coordinates
    export.export_obj(os.path.join(out, "silberhoehe_skatepark.obj"))
    mats = {name: ((*[c / 255 for c in group_color(name)], 1.0), 0.0, 0.6) for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "silberhoehe_skatepark.glb"), group_materials=mats)

    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump({"map_scale": L["map_scale"], "spawn_point": L["spawn_point"], "grind_splines": splines}, fh, indent=1)

    render_blueprint(L, os.path.join(out, "silberhoehe_blueprint.png"))
    render_view(mesh, (-4.0, 2.7, -11.0), (3.0, 0.0, 6.0), os.path.join(out, "preview_from_south_deck.png"),
                title="From the south deck looking north (compare ref01)")
    render_view(mesh, (-11.0, 2.6, -10.8), (4.0, 0.0, 9.0), os.path.join(out, "preview_towards_school.png"),
                title="From the south-west deck towards the school (compare ref02)")
    render_view(mesh, (-30.0, 20.0, -30.0), (1.0, 0.0, 1.0), os.path.join(out, "preview_overview.png"),
                fov_deg=55.0, title="Overview from the south-west")
    render_view(mesh, (-9.0, 4.5, -10.0), (4.0, 0.0, 6.0), os.path.join(out, "Skatepark Silberhoehe.png"), W=1024, H=576)
    print(f"[Silberhoehe] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, "
          f"{len(splines)} grind splines, {sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}")


if __name__ == "__main__":
    main()
