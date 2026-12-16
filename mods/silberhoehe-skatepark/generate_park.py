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


def profile_points(spec: Sequence[Dict[str, Any]], y0: float = 0.0, n_curve: int = 8) -> List[Tuple[float, float]]:
    """Piecewise profile (d along the rising direction, y height) from segments:
    line [L, dh] (dh < 0 = down), flat L, arc [L, h] (concave transition, horizontal at the bottom),
    roll [L, h] (convex rounding, ends horizontal at the top), arc_down [L, h] (steep at the top,
    horizontal at the bottom)."""
    pts = [(0.0, y0)]
    for seg in spec:
        d, y = pts[-1]
        (kind, val), = seg.items()
        if kind == "flat":
            pts.append((d + val, y))
        elif kind == "line":
            pts.append((d + val[0], y + val[1]))
        else:
            L, h = val
            R = (L * L + h * h) / (2 * h)
            for i in range(1, n_curve + 1):
                t = L * i / n_curve
                if kind == "arc":
                    yy = y + R - math.sqrt(max(R * R - t * t, 0.0))
                elif kind == "roll":
                    yy = y + h - (R - math.sqrt(max(R * R - (L - t) ** 2, 0.0)))
                elif kind == "arc_down":
                    yy = y - h + (R - math.sqrt(max(R * R - (L - t) ** 2, 0.0)))
                else:
                    raise ValueError(kind)
                pts.append((d + t, yy))
    return pts


def clip_poly(poly: List[Tuple[float, float]], n: Tuple[float, float], c: float) -> List[Tuple[float, float]]:
    """Keep the part of a convex XZ polygon with n . p >= c."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        da, db = n[0] * a[0] + n[1] * a[1] - c, n[0] * b[0] + n[1] * b[1] - c
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def poly_area(poly: List[Tuple[float, float]]) -> float:
    return 0.5 * abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))))


def add_profile_face(mesh: MeshBuilder, footprint: List[Tuple[float, float]], base: Tuple[float, float],
                     normal: Tuple[float, float], prof: List[Tuple[float, float]], group: str) -> None:
    """Riding surface over a convex footprint: height = prof(d), d = distance from `base` along `normal`.
    Every profile segment becomes one closed convex solid (strip footprint, linear top)."""
    ln = math.hypot(*normal)
    n = (normal[0] / ln, normal[1] / ln)
    c0 = n[0] * base[0] + n[1] * base[1]
    k = 0
    for (d0, y0), (d1, y1) in zip(prof[:-1], prof[1:]):
        if d1 - d0 < 1e-6:
            continue
        strip = clip_poly(clip_poly(footprint, n, c0 + d0), (-n[0], -n[1]), -(c0 + d1))
        if len(strip) < 3 or poly_area(strip) < 1e-5:
            continue
        pts: List[Vec3] = []
        for x, z in strip:
            d = n[0] * x + n[1] * z - c0
            y = y0 + (y1 - y0) * (d - d0) / (d1 - d0)
            pts.append((x, 0.0, z))
            if y > 1e-4:
                pts.append((x, y, z))
        add_convex_solid(mesh, pts, f"{group}_s{k:02d}")
        k += 1


def add_radial_face(mesh: MeshBuilder, center: Sequence[float], a0: float, a1: float, prof: List[Tuple[float, float]],
                    group: str, n_seg: int = 6, fill: Sequence[Sequence[float]] = None, fill_group: str = "") -> None:
    """Rounded concave corner (pool corner): height = prof(r), r = distance from `center`, for directions between the
    angles a0 < a1 (degrees, atan2(z, x)). Split into n_seg wedges; every wedge and profile segment is one convex solid.
    `fill` (convex polygon) is covered with a deck at the profile's end height outside the arc."""
    cx, cz = float(center[0]), float(center[1])
    R_end, H_end = prof[-1]
    for w in range(n_seg):
        b0 = math.radians(a0 + (a1 - a0) * w / n_seg)
        b1 = math.radians(a0 + (a1 - a0) * (w + 1) / n_seg)
        u0, u1 = (math.cos(b0), math.sin(b0)), (math.cos(b1), math.sin(b1))
        k = 0
        for (r0, y0), (r1, y1) in zip(prof[:-1], prof[1:]):
            if r1 - r0 < 1e-6:
                continue
            pts: List[Vec3] = []
            for r, y in ((r0, y0), (r1, y1)):
                for u in (u0, u1):
                    x, z = cx + u[0] * r, cz + u[1] * r
                    pts.append((x, 0.0, z))
                    if y > 1e-4:
                        pts.append((x, y, z))
            add_convex_solid(mesh, pts, f"{group}_w{w}_s{k:02d}")
            k += 1
        if fill:
            poly = [tuple(q) for q in fill]
            poly = clip_poly(poly, (-u0[1], u0[0]), -u0[1] * cx + u0[0] * cz)
            poly = clip_poly(poly, (u1[1], -u1[0]), u1[1] * cx - u1[0] * cz) if len(poly) >= 3 else poly
            bm = math.radians(a0 + (a1 - a0) * (w + 0.5) / n_seg)
            m = (math.cos(bm), math.sin(bm))
            half = math.radians(abs(a1 - a0) / n_seg / 2)
            poly = clip_poly(poly, m, m[0] * cx + m[1] * cz + R_end * math.cos(half)) if len(poly) >= 3 else poly
            if len(poly) >= 3 and poly_area(poly) > 1e-4:
                add_convex_solid(mesh, [(x, 0.0, z) for x, z in poly] + [(x, H_end, z) for x, z in poly], f"{fill_group}_w{w}")


def rail_ends(o: Dict[str, Any]) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """Flat rail along Z (x scalar, z [z0, z1]) or along X (x [x0, x1], z scalar)."""
    if isinstance(o["x"], (list, tuple)):
        return (o["x"][0], float(o["z"])), (o["x"][1], float(o["z"]))
    return (float(o["x"]), o["z"][0]), (float(o["x"]), o["z"][1])


def rect(x: Sequence[float], z: Sequence[float]) -> List[Tuple[float, float]]:
    return [(x[0], z[0]), (x[1], z[0]), (x[1], z[1]), (x[0], z[1])]


def obstacle_footprint(o: Dict[str, Any]) -> List[Tuple[float, float]]:
    if "footprint" in o:
        return [tuple(p) for p in o["footprint"]]
    if o["type"] == "flatrail":
        a, b = rail_ends(o)
        return [a, b]
    if o["type"] == "corner":
        c, r = o["center"], o["profile_length"]
        return [(c[0], c[1])] + [(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
                                 for a in (o["angles"][0], (o["angles"][0] + o["angles"][1]) / 2, o["angles"][1])]
    return rect(o["x"], o["z"])


def build_obstacle(mesh: MeshBuilder, o: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    """Obstacle types:
    - transition: rect footprint x/z; "axis" x|z, "base" coordinate, "dir" +1|-1 (direction of rising),
      "profile" segments (see profile_points), optional "y0"
    - face: convex "footprint" polygon, "base" point, "normal" (rising direction), "profile"
    - deck: rect x/z or "footprint" polygon, flat top at "h"
    - flatrail: low rail along Z at x
    """
    t, oid = o["type"], o["id"]
    mat = o.get("material", "green_paint")
    if t == "transition":
        base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
        normal = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
        add_profile_face(mesh, obstacle_footprint(o), base, normal, profile_points(o["profile"], o.get("y0", 0.0)),
                         f"obst_{oid}_{mat}")
    elif t == "face":
        add_profile_face(mesh, obstacle_footprint(o), tuple(o["base"]), tuple(o["normal"]),
                         profile_points(o["profile"], o.get("y0", 0.0)), f"obst_{oid}_{mat}")
    elif t == "corner":
        prof = profile_points(o["profile"], o.get("y0", 0.0))
        add_radial_face(mesh, o["center"], o["angles"][0], o["angles"][1], prof, f"obst_{oid}_{mat}",
                        n_seg=o.get("segments", 6), fill=o.get("fill"), fill_group=f"obst_{oid}_fill_{o.get('fill_material', 'brick_deck')}")
    elif t == "deck":
        fp = obstacle_footprint(o)
        add_convex_solid(mesh, [(x, 0.0, z) for x, z in fp] + [(x, o["h"], z) for x, z in fp], f"obst_{oid}_{o.get('material', 'brick_deck')}")
    elif t == "flatrail":
        (ax, az), (bx, bz) = rail_ends(o)
        h = o["h"]
        along_x = abs(bx - ax) > abs(bz - az)
        ln = math.hypot(bx - ax, bz - az)
        g = f"obst_{oid}_metal"
        start = mesh.begin_group(g)
        mesh.add_box(((ax + bx) / 2, h - 0.025, (az + bz) / 2), (ln, 0.05, 0.05) if along_x else (0.05, 0.05, ln))
        for t_ in (0.15 / ln, 0.5, 1 - 0.15 / ln):
            px_, pz_ = ax + (bx - ax) * t_, az + (bz - az) * t_
            mesh.add_box((px_, (h - 0.05) / 2, pz_), (0.05, h - 0.05, 0.05))
            mesh.add_box((px_, 0.005, pz_), (0.18, 0.01, 0.18))
        mesh.end_group(g, start)
        splines.append({"id": f"{oid}_rail", "type": "rail", "p0": [ax, h, az], "p1": [bx, h, bz]})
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
    if r.get("bars"):
        # Vertical-bar picket safety railing ("Gitter", matches ref16 on the pool transfer outer edge)
        for hh in (height, 0.08):
            a, b = p0 + [0, hh, 0], p1 + [0, hh, 0]
            mesh.add_cylinder(tuple(a), tuple(b), radius=0.022, segments=10, group_name=g)
        n_bars = max(2, int(round(L / 0.13)))
        for k in range(1, n_bars):
            p = p0 + (p1 - p0) * k / n_bars
            mesh.add_cylinder((p[0], p[1] + 0.08, p[2]), (p[0], p[1] + height, p[2]), radius=0.009, segments=6, group_name=g)
    else:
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


def add_car(mesh: MeshBuilder, x: float, z: float, rot: float, k: int) -> None:
    """Parked car as two boxes (ref12/ref14: parking lots behind the fence)."""
    g = f"scenery_car_{k}_paint{k % 4}_metal"
    start = mesh.begin_group(g)
    mesh.add_box((x, 0.6, z), (1.8, 0.8, 4.3), rot_y_deg=rot)
    mesh.add_box((x, 1.25, z), (1.6, 0.5, 2.3), rot_y_deg=rot)
    mesh.end_group(g, start)


def add_bike_rack(mesh: MeshBuilder, x: float, z: float) -> None:
    g = "scenery_bike_rack_metal"
    for dx in (-0.35, 0.35):
        mesh.add_cylinder((x + dx, 0.0, z), (x + dx, 0.8, z), radius=0.024, segments=8, group_name=g)
    mesh.add_cylinder((x - 0.35, 0.8, z), (x + 0.35, 0.8, z), radius=0.024, segments=8, group_name=g)


def add_strip(mesh: MeshBuilder, a: Sequence[float], b: Sequence[float], width: float, y: Sequence[float], group: str) -> None:
    """Flat strip (road, footpath) from a to b in the XZ plane, as one closed box."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dz)
    nx, nz = -dz / ln * width / 2, dx / ln * width / 2
    pts = [(a[0] + nx, a[1] + nz), (a[0] - nx, a[1] - nz), (b[0] - nx, b[1] - nz), (b[0] + nx, b[1] + nz)]
    add_convex_solid(mesh, [(x, y[0], z) for x, z in pts] + [(x, y[1], z) for x, z in pts], group, uv_scale=0.5)


def build_surroundings(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Surroundings in meters. Buildings, roads, paths, paved areas and trees come from scenery lists in layout.json
    (traced from a satellite image that is kept locally only)."""
    s = L["scenery"]
    px, pz = L["pad"]["x"], L["pad"]["z"]
    off = s["fence_offset"]
    fh = s.get("fence_height", 1.1)
    le = s.get("lawn_extent", {"x": [-70.0, 70.0], "z": [-60.0, 70.0]})
    add_convex_solid(mesh, box_pts(le["x"], (-0.20, -0.02), le["z"]), "scenery_lawn_grass", uv_scale=0.2)
    # paved strip between pad and fence (walkway around the park)
    fx0, fx1, fz0, fz1 = px[0] - off, px[1] + off, pz[0] - off, pz[1] + off
    add_convex_solid(mesh, box_pts((fx0, fx1), (-0.12, -0.005), (fz0, fz1)), "scenery_walkway_path_asphalt", uv_scale=0.5)
    # low galvanized fence with the entrance gap on the north side
    g0, g1 = s["gate_north_x"]
    add_fence_line(mesh, (fx0, fz1), (g0, fz1), "north_west", fh)
    add_fence_line(mesh, (g1, fz1), (fx1, fz1), "north_east", fh)
    add_fence_line(mesh, (fx1, fz1), (fx1, fz0), "east", fh)
    add_fence_line(mesh, (fx1, fz0), (fx0, fz0), "south", fh)
    add_fence_line(mesh, (fx0, fz0), (fx0, fz1), "west", fh)
    if "road_north_z" in s:  # old drafts: access road straight north of the park
        z0, z1 = s["road_north_z"]
        add_convex_solid(mesh, box_pts((-70.0, 70.0), (-0.10, 0.0), (z0, z1)), "scenery_road_path_north_asphalt", uv_scale=0.5)
    ez = s.get("entrance_path_to_z", s.get("road_north_z", [fz1 + 4.0])[0])
    add_convex_solid(mesh, box_pts((g0, g1), (-0.10, -0.004), (fz1, ez)), "scenery_entrance_path_asphalt", uv_scale=0.5)
    # roads (asphalt), footpaths, paved areas, parking lots, sports ground
    for k, r in enumerate(s.get("roads", [])):
        add_strip(mesh, r["a"], r["b"], r["w"], (-0.10, 0.0), f"scenery_road_{k}_path_asphalt")
    for k, r in enumerate(s.get("footpaths", [])):
        add_strip(mesh, r["a"], r["b"], r["w"], (-0.10, -0.006 - 0.0005 * k), f"scenery_footpath_{k}_path_gravel")
    for k, a in enumerate(s.get("paved_areas", [])):
        add_convex_solid(mesh, box_pts(a["x"], (-0.10, -0.003), a["z"]), f"scenery_paved_{k}_path_slabs", uv_scale=0.5)
    if "parking_grass_pavers" in s:
        pk = s["parking_grass_pavers"]
        add_convex_solid(mesh, box_pts(pk["x"], (-0.10, 0.0), pk["z"]), "scenery_parking_grass_pavers_brick", uv_scale=0.5)
    car = 0
    for k, lot in enumerate(s.get("parking_lots", [])):
        add_convex_solid(mesh, box_pts(lot["x"], (-0.10, -0.002), lot["z"]), f"scenery_parking_{k}_path_asphalt", uv_scale=0.5)
        for cx_, cz_, rot in lot.get("cars", []):
            add_car(mesh, cx_, cz_, rot, car)
            car += 1
        # white stall lines (no cars, owner)
        st = lot.get("stalls")
        if st:
            start = mesh.begin_group(f"scenery_parking_{k}_lines_path_white_base")
            x = st["x"][0]
            while x <= st["x"][1] + 1e-6:
                mesh.add_box((x, 0.004, (st["z"][0] + st["z"][1]) / 2), (0.12, 0.012, st["z"][1] - st["z"][0]))
                x += st["spacing"]
            mesh.end_group(f"scenery_parking_{k}_lines_path_white_base", start)
    for k, a in enumerate(s.get("sports_grounds", [])):
        add_convex_solid(mesh, box_pts(a["x"], (-0.10, 0.0), a["z"]), f"scenery_sportsground_{k}_brick_deck", uv_scale=0.5)
    for k, (gx, gz) in enumerate(s.get("grass_patches", [])):
        add_convex_solid(mesh, box_pts(gx, (-0.11, 0.0), gz), f"scenery_lawn_patch_{k}_grass", uv_scale=0.2)
    # 'Halle rollt' sign on the north fence
    sx = s["sign_halle_rollt"]["x"]
    add_convex_solid(mesh, box_pts((sx - 0.4, sx + 0.4), (0.5, 1.1), (fz1 - 0.05, fz1 - 0.02)), "scenery_sign_blue_panel")
    b = s.get("barrier")
    if b:
        add_fence_line(mesh, (b["x"][0], b["z"]), (b["x"][1], b["z"]), "barrier_mobile", height=1.1)
    for k, (a, bb) in enumerate(s.get("hedges", [])):
        add_hedge(mesh, a, bb, k)
    for bx, bz in s.get("bike_racks", {}).get("points", []):
        add_bike_rack(mesh, bx, bz)
    # buildings with window bands; the name picks the material (school_yellow, white_base, ...)
    if "school" in s:
        sc = s["school"]
        add_building(mesh, (sc["blue_x"][1], sc["x"][1]), sc["z"], sc["h"], "school_yellow", 3)
        add_building(mesh, sc["blue_x"], sc["z"], sc["h"], "school_blue", 3)
    for bd in s.get("buildings", []):
        add_building(mesh, bd["x"], bd["z"], bd["h"], bd["name"], bd.get("floors", 3))
    for k, hr in enumerate(s.get("highrises", [s["highrise"]] if "highrise" in s else [])):
        add_building(mesh, hr["x"], hr["z"], hr["h"], f"highrise_{k}_white_base", hr.get("floors", 11))
    # halls: white walls and a low gable roof
    halls = list(s.get("halls", []))
    if "sports_hall" in s:
        halls.append(dict(s["sports_hall"], name="sports_hall"))
    for hl in halls:
        nm = hl["name"]
        add_convex_solid(mesh, box_pts(hl["x"], (0.0, hl["h"]), hl["z"]), f"scenery_{nm}_white_base_walls", uv_scale=0.25)
        xm = (hl["x"][0] + hl["x"][1]) / 2
        add_convex_solid(mesh, box_pts(hl["x"], (hl["h"],), hl["z"]) + [(xm, hl["h"] + 1.2, hl["z"][0]), (xm, hl["h"] + 1.2, hl["z"][1])],
                         f"scenery_{nm}_roof")
    for k, (tx, tz) in enumerate(s.get("trees", [])):
        add_tree(mesh, float(tx), float(tz), k)


def add_steel_angle(mesh: MeshBuilder, e: Dict[str, Any], leg: float = 0.06, t: float = 0.006) -> None:
    """Flat steel angle on the top edge of a bank (owner's photos: banks have no pipe, only an edge angle).
    One leg lies on the deck ("deck_side" = horizontal unit vector onto the deck), the other follows the bank
    face down ("slope_deg"). Both legs are thin closed boxes, so the deck and the bank stay untouched."""
    p0, p1 = np.array(e["p0"], float), np.array(e["p1"], float)
    d = np.array([e["deck_side"][0], 0.0, e["deck_side"][1]], float)
    th = math.radians(e["slope_deg"])
    f = -d * math.cos(th) + np.array([0.0, -math.sin(th), 0.0])       # down the bank face
    n = -d * math.sin(th) + np.array([0.0, math.cos(th), 0.0])        # bank face normal (outwards)
    up = np.array([0.0, 1.0, 0.0])
    g = f"coping_{e['id']}_angle_metal"
    deck_leg = [q + o for q in (p0, p1) for o in (np.zeros(3), d * leg, up * t, d * leg + up * t)]
    face_leg = [q + o for q in (p0, p1) for o in (np.zeros(3), f * leg, n * t, f * leg + n * t)]
    add_convex_solid(mesh, [tuple(v) for v in deck_leg], g)
    add_convex_solid(mesh, [tuple(v) for v in face_leg], g)


def build_park(L: Dict[str, Any], include_scenery: bool = True) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("SilberhoeheSkatepark")
    splines: List[Dict[str, Any]] = []
    p = L["pad"]
    for k, (rx, rz) in enumerate(p.get("rects", [[p["x"], p["z"]]])):
        add_convex_solid(mesh, box_pts(rx, (-p["thickness"], 0.0), rz), f"pad_concrete_slabs_{k}")
    for o in L["obstacles"]:
        build_obstacle(mesh, o, splines)
    for r in L.get("railings", []):
        add_railing(mesh, r)
    for e in L.get("grind_edges", []):
        splines.append({"id": e["id"], "type": e.get("type", "coping"), "p0": e["p0"], "p1": e["p1"]})
        if e.get("type", "coping") == "coping":
            # round steel pipe (about 60 mm) set into the deck edge: its top stands 5 mm above the deck and the
            # lower half sticks out over the transition, as on the real pool, quarters and spine (owner's photos)
            r, dy = 0.03, 0.025
            a, b = (e["p0"][0], e["p0"][1] - dy, e["p0"][2]), (e["p1"][0], e["p1"][1] - dy, e["p1"][2])
            mesh.add_cylinder(a, b, radius=r, segments=12, group_name=f"coping_{e['id']}_metal")
        elif e["type"] == "angle":
            add_steel_angle(mesh, e)
    if include_scenery:
        build_surroundings(mesh, L)
    return mesh, splines


# ---------------------------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------------------------

COLORS = [
    ("_lines_", (240, 240, 240)), ("gravel", (176, 166, 146)), ("sportsground", (172, 84, 62)), ("slabs", (172, 170, 164)),
    ("green_paint", (92, 136, 96)), ("brick", (150, 140, 132)), ("pad_concrete", (178, 176, 170)),
    ("grass_pavers", (128, 122, 100)), ("hedge", (58, 104, 50)), ("roof", (150, 152, 156)),
    ("fence", (150, 155, 160)), ("grass", (96, 140, 70)), ("asphalt", (110, 110, 112)),
    ("canopy", (60, 110, 55)), ("trunk", (90, 70, 50)), ("school_blue_walls", (52, 96, 190)),
    ("school_yellow_walls", (236, 196, 80)), ("window_glass", (40, 52, 66)), ("sign_blue", (40, 110, 200)),
    ("walls", (226, 224, 218)), ("paint0", (150, 40, 40)), ("paint1", (60, 66, 80)), ("paint2", (200, 200, 205)),
    ("paint3", (40, 70, 120)), ("metal", (120, 124, 130)),
]


def group_color(name: str) -> Tuple[int, int, int]:
    for key, col in COLORS:
        if key in name:
            return col
    return (180, 180, 180)


def render_view(mesh: MeshBuilder, cam: Vec3, look: Vec3, path: str, W: int = 1280, H: int = 720,
                fov_deg: float = 70.0, title: str = "", fog_dist: float = 160.0) -> None:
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
        fog = min(1.0, dist / fog_dist)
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
    for gx, gz in L["scenery"].get("grass_patches", []):
        d.rectangle([to(gx[0], min(gz[1], pz[1])), to(gx[1], max(gz[0], pz[0]))], fill=(150, 196, 120))
    for x in range(int(px[0]), int(px[1]) + 1):
        d.line([to(x, pz[0]), to(x, pz[1])], fill=(188, 186, 180))
    for z in range(int(pz[0]), int(pz[1]) + 1):
        d.line([to(px[0], z), to(px[1], z)], fill=(188, 186, 180))
    for o in L["obstacles"]:
        fp = obstacle_footprint(o)
        if o["type"] == "flatrail":
            a, b = rail_ends(o)
            d.line([to(*a), to(*b)], fill=(60, 60, 200), width=4)
        else:
            col = (150, 140, 132) if o["type"] == "deck" else (110, 178, 96)
            d.polygon([to(x, z) for x, z in fp], fill=col, outline=(40, 40, 40))
    for e in L.get("grind_edges", []):
        d.line([to(e["p0"][0], e["p0"][2]), to(e["p1"][0], e["p1"][2])], fill=(230, 120, 20), width=3)
    for o in L["obstacles"]:
        fp = obstacle_footprint(o)
        cx = sum(p[0] for p in fp) / len(fp)
        cz = sum(p[1] for p in fp) / len(fp)
        lx, ly = to(cx, cz)
        if o["type"] in ("transition", "face", "corner"):
            prof = profile_points(o["profile"], o.get("y0", 0.0))
            label = f"{o['id']}\nmax {max(y for _, y in prof):.2f} m"
            # arrow = rising direction
            if o["type"] == "transition":
                nrm = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
            elif o["type"] == "corner":
                am = math.radians(sum(o["angles"]) / 2)
                nrm = (math.cos(am), math.sin(am))
            else:
                nrm = tuple(o["normal"])
            ln = math.hypot(*nrm)
            ex, ez = cx + nrm[0] / ln * 0.9, cz + nrm[1] / ln * 0.9
            d.line([to(cx, cz), to(ex, ez)], fill=(20, 60, 20), width=3)
            tip = to(ex, ez)
            d.ellipse([tip[0] - 4, tip[1] - 4, tip[0] + 4, tip[1] + 4], fill=(20, 60, 20))
        else:
            label = f"{o['id']}\nh={o['h']} m"
        d.text((lx - 30, ly + 6), label, fill=(10, 10, 10))
    for r in L.get("railings", []):
        d.line([to(r["p0"][0], r["p0"][2]), to(r["p1"][0], r["p1"][2])], fill=(200, 40, 40), width=3)
    sp = L["spawn_point"]
    c = to(sp["x"], sp["z"])
    d.ellipse([c[0] - 7, c[1] - 7, c[0] + 7, c[1] + 7], fill=(220, 30, 200))
    d.text((c[0] + 9, c[1] - 6), "Spawn", fill=(120, 0, 110))
    d.text((8, 8), "Skatepark Silberhoehe - layout after the owner's plan (references/plan_owner_v2.png).  N = up (pool, school).  1 grid = 1 m.  "
                   "Arrow = rising direction (dot = high side).  Orange = grind edges.  Red = railing", fill=(0, 0, 0))
    img.save(path)


# ---------------------------------------------------------------------------------------------


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)
    import generate_textures  # Silberhoehe slabs, deck pavers, green paint
    generate_textures.generate_all(os.path.join(out, "textures"))

    mesh, splines = build_park(L)
    mesh.smooth_curved_normals(angle_deg=38.0)
    bad = []
    for name, start, count in mesh.groups:
        if name.startswith(("obst_", "pad_")):
            vol = signed_volume(mesh, start, count)
            if vol <= 0:
                bad.append((name, vol))
    if bad:
        raise SystemExit(f"Inside-out solids: {bad}")

    render_blueprint(L, os.path.join(out, "silberhoehe_blueprint.png"))
    render_view(mesh, (9.0, 1.5, 6.0), (-4.0, 0.6, -8.0), os.path.join(out, "preview_towards_southwest.png"),
                title="Towards the south-west: spine, hubba, bank-top-bank (compare ref11)")
    render_view(mesh, (5.5, 1.3, 4.0), (5.5, 1.0, 17.0), os.path.join(out, "preview_towards_north_pool.png"),
                title="Towards the north into the three-quarter pool (compare ref12)")
    render_view(mesh, (6.5, 2.4, 2.5), (4.0, 0.4, -17.0), os.path.join(out, "preview_towards_south.png"),
                title="From the spine towards the south: high quarter between the banks, flat rail by the lawn (compare ref13)")
    render_view(mesh, (-11.0, 2.7, -4.2), (14.0, 0.4, -2.0), os.path.join(out, "preview_towards_east.png"),
                title="From the south protruding bank towards the east (compare ref14)")
    render_view(mesh, (32.0, 22.0, -32.0), (0.0, 0.0, 0.0), os.path.join(out, "preview_overview.png"),
                fov_deg=55.0, title="Overview from the south-east")
    render_view(mesh, (13.0, 5.5, -13.0), (-1.0, 0.0, 3.0), os.path.join(out, "Skatepark Silberhoehe.png"), W=1024, H=576)

    # Apply uniform map_scale to exported geometry, UVs (preserve real-world meters per tile), splines & spawn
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

    export = mesh.mirrored_x()  # Unity negates X on import -> world == layout coordinates
    export.export_obj(os.path.join(out, "silberhoehe_skatepark.obj"))
    mats = {name: ((*[c / 255 for c in group_color(name)], 1.0), 0.0, 0.6) for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "silberhoehe_skatepark.glb"), group_materials=mats)

    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump({"map_scale": s, "spawn_point": spawn_scaled, "grind_splines": splines}, fh, indent=1)
    print(f"[Silberhoehe] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, "
          f"{len(splines)} grind splines, {sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}")


if __name__ == "__main__":
    main()
