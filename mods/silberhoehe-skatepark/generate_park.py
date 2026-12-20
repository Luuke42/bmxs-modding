"""AAA / Film-Reference Generator for Skatepark Silberhoehe (Halle/Saale) BMX Streets map.

Everything comes from layout.json (meters, +X east, +Z north towards the schools, Y up).
Every rideable obstacle is built from closed convex solids (outward-facing triangles, verified
signed_volume > 0), so ramps are solid for PhysX and never flicker. Exports are X-mirrored
because Unity negates X when importing OBJ/glTF.

Upgrades matched 1:1 to user_ref01..user_ref05:
- True sunken-in-earth perimeter (SURR_Y = 1.00 m, SOUTH_Y = 1.40 m raised terrace behind
  south quarter + interlocking grey paver flank banks -> ZERO drop behind any perimeter bank!)
- Interlocking grey concrete paver flank banks with beveled concrete border curbs (Bordsteine)
- German vertical concrete palisades (Betonpalisaden) along NW cobbled entry slope & berms
- >= 24-segment galvanized steel coping pipes, curved-corner bolted subbox railing, full-width
  south vertical-picket safety railing, hubba steel angle coping, bolted flatbar
- Basketball hoop (curved gooseneck pole, backboard, orange rim, woven net) & concrete ping-pong
  table on the raised south terrace behind the south railing
- Multi-layered DDR Plattenbau schools (blue-yellow & yellow-orange wings) and WBS-70 Hochhaeuser
  with concrete plinths, roof parapets, penthouses, antennas & forward L->R blue HOTEL roof sign
- Zero primitive sphere bushes/hedges: exports grounded AAA autumn trees + Blender 5.3 broadleaf
  shrub placements to foliage_placements.json + fallen autumn leaf scatter along ramp edges.
"""

from __future__ import annotations

import itertools
import json
import math
import os
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))

from mesh_utils import MeshBuilder  # noqa: E402

Vec3 = Tuple[float, float, float]

SURR_Y = 1.00
SOUTH_Y = 1.40


# ---------------------------------------------------------------------------------------------
# Terrain elevation query (exact match to build_surroundings sunken basin + south 1.40m terrace)
# ---------------------------------------------------------------------------------------------

def terrain_y_at(x: float, z: float) -> float:
    """Exact ground elevation (unscaled meters) outside the sunken skatepark pit."""
    # South raised terrace behind south quarter & paver flank banks (z in [-26, -17], x in [-13, 15.6])
    # Smoothly blends from SOUTH_Y=1.40 down to SURR_Y=1.00 across [-34,-26], [-19,-13], [15.6,21.6]
    if z <= -17.0:
        if z >= -26.0:
            tz = 1.0
        elif z >= -34.0:
            tz = (z - (-34.0)) / 8.0
        else:
            tz = 0.0
        if -3.5 <= x <= 15.6:
            tx = 1.0
        elif -13.0 <= x < -3.5:
            tx = (x - (-13.0)) / 9.5
        elif 15.6 < x <= 21.6:
            tx = (21.6 - x) / 6.0
        else:
            tx = 0.0
        return SURR_Y + (SOUTH_Y - SURR_Y) * tx * tz
    # Inside SW / SE grassy berms
    if -13.0 <= x <= -0.76 and -17.0 <= z <= -12.61:
        t = (-12.61 - z) / (17.0 - 12.61)
        return t * SOUTH_Y
    if 9.32 <= x <= 13.0 and -17.0 <= z <= -12.61:
        t = (-12.61 - z) / (17.0 - 12.61)
        return t * SOUTH_Y
    if 13.0 <= x <= 15.6 and -12.61 <= z <= 6.24:
        t = (x - 13.0) / 2.6
        return t * SURR_Y
    return SURR_Y


# ---------------------------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------------------------

def add_convex_solid(
    mesh: MeshBuilder,
    points: Sequence[Vec3],
    group: str,
    uv_scale: float = 0.5,
    slope_uv_axis: Optional[str] = None,
) -> None:
    """Closed convex hull of `points` with flat, outward-facing faces (brute force, n <= ~16).
    If `slope_uv_axis` is 'z' or 'x', angled top faces get arc-length UVs along the slope so
    rectangular concrete pavers are never foreshortened on sloped banks."""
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
        idx = sorted(idx, key=lambda m: math.atan2((A[m] - c) @ w, (A[m] - c) @ u))
        ax = int(np.argmax(np.abs(out)))
        verts = []
        for m in idx:
            x, y, z = A[m]
            if slope_uv_axis == "z" and out[1] > 0.35 and abs(out[2]) > 0.15:
                # True slope-aligned coordinates along Z/Y slope (no paver squashing!)
                s_len = z / max(float(out[1]), 0.35)
                uv = (x, s_len)
            elif slope_uv_axis == "x" and out[1] > 0.35 and abs(out[0]) > 0.15:
                s_len = x / max(float(out[1]), 0.35)
                uv = (z, s_len)
            else:
                uv = (x, z) if ax == 1 else ((z, y) if ax == 0 else (x, y))
            verts.append(mesh.add_vertex((x, y, z), tuple(out), (uv[0] * uv_scale, uv[1] * uv_scale)))
        for t in range(1, len(verts) - 1):
            mesh.add_triangle(verts[0], verts[t], verts[t + 1])
    mesh.end_group(group, start)


def box_pts(x: Sequence[float], y: Sequence[float], z: Sequence[float]) -> List[Vec3]:
    return [(a, b, c) for a in x for b in y for c in z]


def signed_volume(mesh: MeshBuilder, start: int, count: int) -> float:
    P = np.array(mesh.positions)
    I = np.array(mesh.indices[start:start + count]).reshape(-1, 3)
    a, b, c = P[I[:, 0]], P[I[:, 1]], P[I[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def _add_textured_quad(
    mesh: MeshBuilder,
    p0: Vec3,
    p1: Vec3,
    p2: Vec3,
    p3: Vec3,
    nrm: Vec3,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
) -> None:
    i0 = mesh.add_vertex(p0, nrm, (u0, v0))
    i1 = mesh.add_vertex(p1, nrm, (u0, v1))
    i2 = mesh.add_vertex(p2, nrm, (u1, v1))
    i3 = mesh.add_vertex(p3, nrm, (u1, v0))
    mesh.add_triangle(i0, i1, i2)
    mesh.add_triangle(i0, i2, i3)


def _add_torus(
    mesh: MeshBuilder,
    center: Vec3,
    major_r: float,
    minor_r: float,
    major_seg: int = 24,
    minor_seg: int = 12,
    group_name: str = "torus",
) -> None:
    """Horizontal torus (e.g., basketball hoop rim) in the XZ plane."""
    cx, cy, cz = center
    start = mesh.begin_group(group_name)
    rings: List[List[int]] = []
    for i in range(major_seg + 1):
        u = i / major_seg
        th = u * 2.0 * math.pi
        ct, st = math.cos(th), math.sin(th)
        ring: List[int] = []
        for j in range(minor_seg + 1):
            v = j / minor_seg
            ph = v * 2.0 * math.pi
            cp, sp = math.cos(ph), math.sin(ph)
            rr = major_r + minor_r * cp
            px = cx + rr * ct
            py = cy + minor_r * sp
            pz = cz + rr * st
            nx, ny, nz = cp * ct, sp, cp * st
            ring.append(mesh.add_vertex((px, py, pz), (nx, ny, nz), (u * 2.0, v)))
        rings.append(ring)
    for i in range(major_seg):
        for j in range(minor_seg):
            mesh.add_quad(rings[i][j], rings[i + 1][j], rings[i + 1][j + 1], rings[i][j + 1])
    mesh.end_group(group_name, start)


def _add_curved_pipe(
    mesh: MeshBuilder,
    pts: Sequence[Vec3],
    radius: float,
    segments: int = 24,
    group_name: str = "pipe_metal",
) -> None:
    """Smooth continuous tubular elbow/polyline via parallel-transported rings (zero kinks!)."""
    if len(pts) < 2:
        return
    start = mesh.begin_group(group_name)
    P = [np.array(p, dtype=np.float64) for p in pts]
    tangents: List[np.ndarray] = []
    for i in range(len(P)):
        if i == 0:
            t = P[1] - P[0]
        elif i == len(P) - 1:
            t = P[-1] - P[-2]
        else:
            t = (P[i + 1] - P[i]) / max(np.linalg.norm(P[i + 1] - P[i]), 1e-8) + (P[i] - P[i - 1]) / max(np.linalg.norm(P[i] - P[i - 1]), 1e-8)
        ln = np.linalg.norm(t)
        tangents.append(t / ln if ln > 1e-8 else np.array([0.0, 1.0, 0.0]))

    ref = np.array([0.0, 1.0, 0.0]) if abs(tangents[0][1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    nrm = np.cross(tangents[0], ref)
    nrm /= np.linalg.norm(nrm)
    binrm = np.cross(tangents[0], nrm)

    rings: List[List[int]] = []
    acc_len = 0.0
    for i, p in enumerate(P):
        if i > 0:
            acc_len += float(np.linalg.norm(P[i] - P[i - 1]))
            # Parallel transport previous frame onto new tangent
            t = tangents[i]
            nrm = nrm - np.dot(nrm, t) * t
            ln = np.linalg.norm(nrm)
            if ln > 1e-8:
                nrm /= ln
            binrm = np.cross(t, nrm)
        ring: List[int] = []
        for s in range(segments + 1):
            ang = (s / segments) * 2.0 * math.pi
            d = math.cos(ang) * nrm + math.sin(ang) * binrm
            pos = p + d * radius
            ring.append(mesh.add_vertex(tuple(pos), tuple(d), (s / segments, acc_len)))
        rings.append(ring)

    for i in range(len(rings) - 1):
        for s in range(segments):
            mesh.add_quad(rings[i][s], rings[i][s + 1], rings[i + 1][s + 1], rings[i + 1][s])

    # End caps
    for end_idx, sign in ((0, -1.0), (-1, 1.0)):
        t = tangents[end_idx] * sign
        c_idx = mesh.add_vertex(tuple(P[end_idx]), tuple(t), (0.5, 0.5))
        cap_v = [mesh.add_vertex(mesh.positions[vi], tuple(t), (0.5, 0.5)) for vi in rings[end_idx][:segments]]
        for s in range(segments):
            ns = (s + 1) % segments
            if sign > 0:
                mesh.add_triangle(c_idx, cap_v[s], cap_v[ns])
            else:
                mesh.add_triangle(c_idx, cap_v[ns], cap_v[s])

    mesh.end_group(group_name, start)


# ---------------------------------------------------------------------------------------------
# Park Obstacles & Grind Edges
# ---------------------------------------------------------------------------------------------

def profile_points(spec: Sequence[Dict[str, Any]], y0: float = 0.0, n_curve: int = 10) -> List[Tuple[float, float]]:
    """Piecewise profile (d along rising direction, y height). Higher n_curve=10 for ultra-smooth transitions."""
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


def add_profile_face(
    mesh: MeshBuilder,
    footprint: List[Tuple[float, float]],
    base: Tuple[float, float],
    normal: Tuple[float, float],
    prof: List[Tuple[float, float]],
    group: str,
    deck_group: Optional[str] = None,
    slope_uv_axis: Optional[str] = None,
) -> None:
    """Riding surface over a convex footprint. Flat top deck segments can use `deck_group` (e.g. brick_deck)."""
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
        is_flat_deck = deck_group is not None and abs(y1 - y0) < 1e-4 and y0 >= 0.85
        g_name = f"{deck_group}_s{k:02d}" if is_flat_deck else f"{group}_s{k:02d}"
        add_convex_solid(mesh, pts, g_name, slope_uv_axis=(None if is_flat_deck else slope_uv_axis))
        k += 1


def add_radial_face(
    mesh: MeshBuilder,
    center: Sequence[float],
    a0: float,
    a1: float,
    prof: List[Tuple[float, float]],
    group: str,
    n_seg: int = 8,
    fill: Sequence[Sequence[float]] = None,
    fill_group: str = "",
) -> None:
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
    t, oid = o["type"], o["id"]
    mat = o.get("material", "green_paint")
    deck_mat = o.get("deck_material")
    side_mat = o.get("side_material")

    if t == "transition":
        base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
        normal = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
        prof = profile_points(o["profile"], o.get("y0", 0.0))
        d_grp = f"obst_{oid}_deck_{deck_mat}" if deck_mat else None
        s_uv = o["axis"] if mat == "paver_bank" else None
        add_profile_face(mesh, obstacle_footprint(o), base, normal, prof, f"obst_{oid}_{mat}", deck_group=d_grp, slope_uv_axis=s_uv)

        # Exposed weathered concrete side cheek cladding on spine (user_ref02!)
        if side_mat and o["axis"] == "z":
            x1 = float(o["x"][1])
            z_base = float(o["base"])
            s_dir = float(o["dir"])
            for k, ((d0, y0), (d1, y1)) in enumerate(zip(prof[:-1], prof[1:])):
                if d1 - d0 < 1e-5:
                    continue
                za, zb = z_base + s_dir * d0, z_base + s_dir * d1
                pts = [(x1 - 0.002, 0.0, za), (x1 + 0.016, 0.0, za), (x1 - 0.002, 0.0, zb), (x1 + 0.016, 0.0, zb)]
                if y0 > 1e-4:
                    pts += [(x1 - 0.002, y0, za), (x1 + 0.016, y0, za)]
                if y1 > 1e-4:
                    pts += [(x1 - 0.002, y1, zb), (x1 + 0.016, y1, zb)]
                add_convex_solid(mesh, pts, f"obst_{oid}_cheek_{side_mat}_{k:02d}")

    elif t == "face":
        add_profile_face(mesh, obstacle_footprint(o), tuple(o["base"]), tuple(o["normal"]),
                         profile_points(o["profile"], o.get("y0", 0.0)), f"obst_{oid}_{mat}")
    elif t == "corner":
        prof = profile_points(o["profile"], o.get("y0", 0.0))
        add_radial_face(mesh, o["center"], o["angles"][0], o["angles"][1], prof, f"obst_{oid}_{mat}",
                        n_seg=max(8, o.get("segments", 6)), fill=o.get("fill"),
                        fill_group=f"obst_{oid}_fill_{o.get('fill_material', 'brick_deck')}")
    elif t == "deck":
        fp = obstacle_footprint(o)
        add_convex_solid(mesh, [(x, 0.0, z) for x, z in fp] + [(x, o["h"], z) for x, z in fp],
                         f"obst_{oid}_{o.get('material', 'brick_deck')}")
    elif t == "flatrail":
        # Upgraded AAA bolted galvanized flatbar (>= 24-seg round bar + gussets + anchor plates + bolt heads!)
        (ax, az), (bx, bz) = rail_ends(o)
        h = o["h"]
        along_x = abs(bx - ax) > abs(bz - az)
        ln = math.hypot(bx - ax, bz - az)
        g = f"obst_{oid}_metal"
        # 24-segment round steel bar (radius 26 mm)
        mesh.add_cylinder((ax, h - 0.026, az), (bx, h - 0.026, bz), radius=0.026, segments=24, group_name=g)
        start = mesh.begin_group(g)
        for t_ in (0.16 / ln, 0.5, 1.0 - 0.16 / ln):
            px_, pz_ = ax + (bx - ax) * t_, az + (bz - az) * t_
            # Support post (beveled square steel tube)
            mesh.add_box((px_, (h - 0.052) * 0.5, pz_), (0.048, h - 0.052, 0.048))
            # Gusset flange under rail
            mesh.add_box((px_, h - 0.075, pz_), (0.11 if along_x else 0.045, 0.045, 0.045 if along_x else 0.11))
            # Bolted steel baseplate + 4 hex bolt heads
            mesh.add_box((px_, 0.007, pz_), (0.20, 0.014, 0.20))
            for bxo in (-0.068, 0.068):
                for bzo in (-0.068, 0.068):
                    mesh.add_box((px_ + bxo, 0.019, pz_ + bzo), (0.018, 0.012, 0.018))
        mesh.end_group(g, start)
        splines.append({"id": f"{oid}_rail", "type": "rail", "p0": [ax, h, az], "p1": [bx, h, bz]})
    else:
        raise ValueError(f"unknown obstacle type {t}")


def add_south_paver_bank_curbs(mesh: MeshBuilder) -> None:
    """Beveled concrete border curbs (Bordsteine) framing the twin south paver flank banks (user_ref03/04)."""
    z0, z1 = -12.61, -14.81
    h = 1.40
    curb_xs = [
        ("west_outer", -0.86, -0.74, 0.045),
        ("west_inner", 1.81, 1.91, 0.022),
        ("east_inner", 7.02, 7.12, 0.022),
        ("east_outer", 9.30, 9.44, 0.048),
    ]
    for cname, xa, xb, raise_h in curb_xs:
        pts = [
            (xa, 0.0, z0), (xb, 0.0, z0),
            (xa, raise_h, z0), (xb, raise_h, z0),
            (xa, 0.0, z1), (xb, 0.0, z1),
            (xa, h + raise_h, z1), (xb, h + raise_h, z1),
        ]
        add_convex_solid(mesh, pts, f"obst_south_curb_{cname}_concrete_weathered", uv_scale=0.5)
        # Continue flat curb along deck back to z = -17.0
        add_convex_solid(
            mesh,
            box_pts((xa, xb), (0.0, h + raise_h * 0.45), (-17.0, z1)),
            f"obst_south_curb_{cname}_deck_concrete_weathered",
            uv_scale=0.5,
        )


def add_hubba_steel_angles(mesh: MeshBuilder) -> None:
    """Galvanized steel angle-iron coping along BOTH up-flat-down top edges of the hubba (user_ref02)."""
    segs = [
        ((-5.81, 0.30), (-3.13, 1.00)),
        ((-3.13, 1.00), (-1.56, 1.00)),
        ((-1.56, 1.00), (1.25, 0.30)),
    ]
    t = 0.008
    leg = 0.055
    for side_name, x_edge, inward in (("west", 4.78, 1.0), ("east", 5.28, -1.0)):
        g = f"coping_hubba_{side_name}_angle_metal"
        for k, ((za, ya), (zb, yb)) in enumerate(segs):
            # Top flange hugging the slope/flat
            top_pts = [
                (x_edge - inward * t, ya, za), (x_edge + inward * leg, ya, za),
                (x_edge - inward * t, ya + t, za), (x_edge + inward * leg, ya + t, za),
                (x_edge - inward * t, yb, zb), (x_edge + inward * leg, yb, zb),
                (x_edge - inward * t, yb + t, zb), (x_edge + inward * leg, yb + t, zb),
            ]
            add_convex_solid(mesh, top_pts, f"{g}_top_{k}")
            # Vertical skirt flange hugging the hubba side
            side_pts = [
                (x_edge - inward * t, ya - leg, za), (x_edge, ya - leg, za),
                (x_edge - inward * t, ya + t, za), (x_edge, ya + t, za),
                (x_edge - inward * t, yb - leg, zb), (x_edge, yb - leg, zb),
                (x_edge - inward * t, yb + t, zb), (x_edge, yb + t, zb),
            ]
            add_convex_solid(mesh, side_pts, f"{g}_side_{k}")


def add_railing(mesh: MeshBuilder, r: Dict[str, Any], height: float = 1.05) -> None:
    """AAA bolted galvanized steel safety railings (>= 24-seg tubing, curved subbox corners, baseplates)."""
    p0, p1 = np.array(r["p0"], float), np.array(r["p1"], float)
    L = float(np.linalg.norm(p1 - p0))
    u = (p1 - p0) / max(L, 1e-6)
    g = f"{r['id']}_metal"
    style = r.get("style", "standard")

    if style == "subbox_curved":
        # Iconic vertical-picket subbox railing with smooth bent-tube upper corners (user_ref01!)
        height = 1.15
        bend_r = 0.14
        frame_pts: List[Vec3] = [tuple(p0)]
        frame_pts.append(tuple(p0 + np.array([0.0, height - bend_r, 0.0])))
        for i in range(1, 7):
            ang = (math.pi * 0.5) * (i / 6.0)
            c = p0 + u * bend_r + np.array([0.0, height - bend_r, 0.0])
            pt = c - u * (bend_r * math.cos(ang)) + np.array([0.0, bend_r * math.sin(ang), 0.0])
            frame_pts.append(tuple(pt))
        for i in range(0, 7):
            ang = (math.pi * 0.5) * (i / 6.0)
            c = p1 - u * bend_r + np.array([0.0, height - bend_r, 0.0])
            pt = c + u * (bend_r * math.sin(ang)) + np.array([0.0, bend_r * math.cos(ang), 0.0])
            frame_pts.append(tuple(pt))
        frame_pts.append(tuple(p1))
        _add_curved_pipe(mesh, frame_pts, radius=0.025, segments=24, group_name=g)
        # Lower horizontal bar + bolted baseplates
        mesh.add_cylinder(tuple(p0 + [0, 0.09, 0]), tuple(p1 + [0, 0.09, 0]), radius=0.020, segments=24, group_name=g)
        start = mesh.begin_group(g)
        for q in (p0, p1):
            mesh.add_box((q[0], q[1] + 0.008, q[2]), (0.14, 0.016, 0.14))
            for ox in (-0.048, 0.048):
                for oz in (-0.048, 0.048):
                    mesh.add_box((q[0] + ox, q[1] + 0.021, q[2] + oz), (0.015, 0.010, 0.015))
        mesh.end_group(g, start)
        n_bars = max(4, int(round((L - 0.14) / 0.115)))
        for k in range(1, n_bars):
            dist = 0.07 + (L - 0.14) * k / n_bars
            p = p0 + u * dist
            # Adjust top height slightly inside corner curve
            top_h = height
            if dist < bend_r:
                dx_c = bend_r - dist
                top_h = height - bend_r + math.sqrt(max(bend_r * bend_r - dx_c * dx_c, 0.0))
            elif L - dist < bend_r:
                dx_c = bend_r - (L - dist)
                top_h = height - bend_r + math.sqrt(max(bend_r * bend_r - dx_c * dx_c, 0.0))
            mesh.add_cylinder((p[0], p[1] + 0.09, p[2]), (p[0], p[1] + top_h - 0.01, p[2]), radius=0.0095, segments=12, group_name=g)
        return

    if style == "south_picket":
        # Full-width south quarter & paver-bank safety railing with heavy square corner pillars (user_ref03/05!)
        height = 1.15
        start = mesh.begin_group(g)
        for q in (p0, p1):
            # Sturdy galvanized corner pillars visible in user_ref03
            mesh.add_box((q[0], q[1] + height * 0.52, q[2]), (0.095, height * 1.04, 0.095))
            mesh.add_box((q[0], q[1] + height * 1.06, q[2]), (0.115, 0.028, 0.115))
            mesh.add_box((q[0], q[1] + 0.010, q[2]), (0.18, 0.020, 0.18))
        mesh.end_group(g, start)
        n_mid = max(2, int(math.ceil(L / 2.2)))
        for k in range(1, n_mid):
            p = p0 + (p1 - p0) * k / n_mid
            mesh.add_cylinder(tuple(p), (p[0], p[1] + height, p[2]), radius=0.026, segments=24, group_name=g)
            start = mesh.begin_group(g)
            mesh.add_box((p[0], p[1] + 0.008, p[2]), (0.13, 0.016, 0.13))
            mesh.end_group(g, start)
        for hh in (height - 0.02, 0.10):
            mesh.add_cylinder(tuple(p0 + [0, hh, 0]), tuple(p1 + [0, hh, 0]), radius=0.024, segments=24, group_name=g)
        n_bars = max(8, int(round(L / 0.115)))
        for k in range(1, n_bars):
            p = p0 + (p1 - p0) * k / n_bars
            mesh.add_cylinder((p[0], p[1] + 0.10, p[2]), (p[0], p[1] + height - 0.02, p[2]), radius=0.009, segments=12, group_name=g)
        return

    # Standard upgraded 24-segment galvanized railing with bolted baseplates
    n_posts = max(2, int(math.ceil(L / 1.85)) + 1)
    for k in range(n_posts):
        p = p0 + (p1 - p0) * k / (n_posts - 1)
        mesh.add_cylinder(tuple(p), (p[0], p[1] + height, p[2]), radius=0.025, segments=24, group_name=g)
        start = mesh.begin_group(g)
        mesh.add_box((p[0], p[1] + 0.008, p[2]), (0.13, 0.016, 0.13))
        mesh.end_group(g, start)
    if r.get("bars"):
        for hh in (height, 0.09):
            mesh.add_cylinder(tuple(p0 + [0, hh, 0]), tuple(p1 + [0, hh, 0]), radius=0.022, segments=24, group_name=g)
        n_bars = max(2, int(round(L / 0.125)))
        for k in range(1, n_bars):
            p = p0 + (p1 - p0) * k / n_bars
            mesh.add_cylinder((p[0], p[1] + 0.09, p[2]), (p[0], p[1] + height, p[2]), radius=0.0085, segments=12, group_name=g)
    else:
        for hh in (height, height * 0.5):
            mesh.add_cylinder(tuple(p0 + [0, hh, 0]), tuple(p1 + [0, hh, 0]), radius=0.022, segments=24, group_name=g)


def add_fence_line(
    mesh: MeshBuilder,
    a: Tuple[float, float],
    b: Tuple[float, float],
    name: str,
    height: float = 1.12,
    y0: Optional[float] = None,
) -> None:
    """Galvanized vertical-picket perimeter fence following terrain elevation smoothly (user_ref01..05)."""
    ax_, az_ = a
    bx_, bz_ = b
    L = math.hypot(bx_ - ax_, bz_ - az_)
    if L < 0.1:
        return
    g = f"scenery_fence_{name}_metal"
    ux, uz = (bx_ - ax_) / L, (bz_ - az_) / L
    rot = -math.degrees(math.atan2(uz, ux))
    y_a = terrain_y_at(ax_, az_) if y0 is None else y0
    y_b = terrain_y_at(bx_, bz_) if y0 is None else y0

    start = mesh.begin_group(g)
    n_posts = max(2, int(math.ceil(L / 2.2)) + 1)
    for k in range(n_posts):
        t = k / (n_posts - 1)
        px_, pz_ = ax_ + (bx_ - ax_) * t, az_ + (bz_ - az_) * t
        py_ = y_a + (y_b - y_a) * t
        mesh.add_box((px_, py_ + height * 0.5, pz_), (0.06, height, 0.06), rot_y_deg=rot)
        mesh.add_box((px_, py_ + height + 0.015, pz_), (0.076, 0.022, 0.076), rot_y_deg=rot)
    # Top and bottom rails follow any slope seamlessly via cylinders
    mesh.end_group(g, start)
    for hh in (0.12, height - 0.06):
        mesh.add_cylinder((ax_, y_a + hh, az_), (bx_, y_b + hh, bz_), radius=0.018, segments=12, group_name=g)
    start = mesh.begin_group(g)
    n_pickets = max(2, int(L / 0.13))
    for k in range(1, n_pickets):
        t = k / n_pickets
        px_, pz_ = ax_ + (bx_ - ax_) * t, az_ + (bz_ - az_) * t
        py_ = y_a + (y_b - y_a) * t
        mesh.add_box((px_, py_ + height * 0.5, pz_), (0.011, height - 0.14, 0.011), rot_y_deg=rot)
    mesh.end_group(g, start)


def add_palisade_row(
    mesh: MeshBuilder,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    y_start: float,
    y_end: float,
    pal_h: float,
    radius: float = 0.092,
    spacing: float = 0.184,
    name: str = "palisades",
    seed: int = 700,
) -> None:
    """Authentic German round concrete palisades (Betonpalisaden) with beveled chamfered tops (user_ref02/04)."""
    rng = np.random.default_rng(seed)
    dx, dz = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dz)
    if L < 0.1:
        return
    n = max(2, int(round(L / spacing)) + 1)
    g = f"scenery_palisade_{name}_concrete_weathered"
    for i in range(n):
        t = i / (n - 1)
        px = p0[0] + dx * t
        pz = p0[1] + dz * t
        yb = y_start + (y_end - y_start) * t
        h_i = pal_h + float(rng.uniform(-0.012, 0.012))
        y_top = yb + h_i
        # Main vertical concrete post (16 segs) + subtle chamfered top cap
        mesh.add_cylinder((px, yb - 0.14, pz), (px, y_top - 0.022, pz), radius=radius, segments=16, cap=False, group_name=g)
        mesh.add_cylinder((px, y_top - 0.022, pz), (px, y_top, pz), radius=radius, radius_end=radius * 0.78, segments=16, cap=True, group_name=g)


def add_basketball_hoop(mesh: MeshBuilder, x: float, y0: float, z: float, facing_sign: float = 1.0) -> None:
    """AAA European outdoor streetball gooseneck basketball hoop behind the south railing (user_ref03/05)."""
    # facing_sign = +1 means backboard faces +Z (towards the skatepark!)
    g_metal = "scenery_basketball_pole_metal"
    # Concrete anchor plinth
    add_convex_solid(mesh, box_pts((x - 0.24, x + 0.24), (y0 - 0.10, y0 + 0.12), (z - 0.24, z + 0.24)),
                     "scenery_basketball_plinth_concrete_weathered")
    # Curved 24-segment galvanized gooseneck pole
    arch_pts: List[Vec3] = [
        (x, y0 + 0.08, z),
        (x, y0 + 2.55, z),
    ]
    bend_r = 0.72
    for i in range(1, 9):
        ang = (math.pi * 0.5) * (i / 8.0)
        py = y0 + 2.55 + bend_r * math.sin(ang)
        pz = z + facing_sign * (bend_r * (1.0 - math.cos(ang)))
        arch_pts.append((x, py, pz))
    bb_z = z + facing_sign * (bend_r + 0.34)
    arch_pts.append((x, y0 + 2.55 + bend_r, bb_z - facing_sign * 0.04))
    _add_curved_pipe(mesh, arch_pts, radius=0.062, segments=24, group_name=g_metal)

    # Diagonal support struts from gooseneck to backboard corners
    bb_y = y0 + 3.30
    for sx in (-0.42, 0.42):
        mesh.add_cylinder((x, y0 + 2.75, z + facing_sign * 0.20), (x + sx, bb_y + 0.28, bb_z - facing_sign * 0.03),
                          radius=0.018, segments=12, group_name=g_metal)
        mesh.add_cylinder((x, y0 + 2.75, z + facing_sign * 0.20), (x + sx, bb_y - 0.28, bb_z - facing_sign * 0.03),
                          radius=0.018, segments=12, group_name=g_metal)

    # Backboard (1.80 x 1.05 m) with explicit 0..1 UVs on rim-facing front face + clean metal backplate + crisp steel edge frame
    bx0, bx1 = x - 0.88, x + 0.88
    by0, by1 = bb_y - 0.51, bb_y + 0.51
    bz0, bz1 = bb_z - 0.021, bb_z + 0.021
    if facing_sign >= 0.0:
        start = mesh.begin_group("scenery_basketball_backboard")
        _add_textured_quad(mesh, (bx1, by0, bz1), (bx1, by1, bz1), (bx0, by1, bz1), (bx0, by0, bz1), (0.0, 0.0, 1.0), 0.0, 1.0, 0.0, 1.0)
        mesh.end_group("scenery_basketball_backboard", start)
        start = mesh.begin_group(g_metal)
        _add_textured_quad(mesh, (bx0, by0, bz0), (bx0, by1, bz0), (bx1, by1, bz0), (bx1, by0, bz0), (0.0, 0.0, -1.0), 0.0, 1.0, 0.0, 1.0)
        mesh.end_group(g_metal, start)
    else:
        start = mesh.begin_group("scenery_basketball_backboard")
        _add_textured_quad(mesh, (bx0, by0, bz0), (bx0, by1, bz0), (bx1, by1, bz0), (bx1, by0, bz0), (0.0, 0.0, -1.0), 0.0, 1.0, 0.0, 1.0)
        mesh.end_group("scenery_basketball_backboard", start)
        start = mesh.begin_group(g_metal)
        _add_textured_quad(mesh, (bx1, by0, bz1), (bx1, by1, bz1), (bx0, by1, bz1), (bx0, by0, bz1), (0.0, 0.0, 1.0), 0.0, 1.0, 0.0, 1.0)
        mesh.end_group(g_metal, start)
    start = mesh.begin_group(g_metal)
    mesh.add_box((x, bb_y + 0.52, bb_z), (1.82, 0.035, 0.058))
    mesh.add_box((x, bb_y - 0.52, bb_z), (1.82, 0.035, 0.058))
    mesh.add_box((x - 0.90, bb_y, bb_z), (0.035, 1.06, 0.058))
    mesh.add_box((x + 0.90, bb_y, bb_z), (0.035, 1.06, 0.058))
    mesh.end_group(g_metal, start)

    # Orange rim bracket + 24-seg torus rim (height 3.05 m above terrace!)
    rim_y = y0 + 3.05
    rim_z = bb_z + facing_sign * 0.34
    start = mesh.begin_group("scenery_basketball_hoop_ring")
    mesh.add_box((x, rim_y - 0.02, bb_z + facing_sign * 0.07), (0.14, 0.10, 0.14))
    mesh.end_group("scenery_basketball_hoop_ring", start)
    _add_torus(mesh, (x, rim_y, rim_z), major_r=0.225, minor_r=0.012, major_seg=24, minor_seg=12,
               group_name="scenery_basketball_hoop_ring")

    # Woven tapered galvanized chain/nylon net (12 diagonal diamond strands)
    g_net = "scenery_basketball_net_metal"
    n_str = 12
    for i in range(n_str):
        a0 = (i / n_str) * 2.0 * math.pi
        a1 = ((i + 0.5) / n_str) * 2.0 * math.pi
        a2 = ((i + 1.0) / n_str) * 2.0 * math.pi
        p_top = (x + 0.215 * math.cos(a0), rim_y - 0.01, rim_z + 0.215 * math.sin(a0))
        p_mid = (x + 0.165 * math.cos(a1), rim_y - 0.21, rim_z + 0.165 * math.sin(a1))
        p_bot = (x + 0.130 * math.cos(a0), rim_y - 0.42, rim_z + 0.130 * math.sin(a0))
        p_top2 = (x + 0.215 * math.cos(a2), rim_y - 0.01, rim_z + 0.215 * math.sin(a2))
        mesh.add_cylinder(p_top, p_mid, radius=0.0035, segments=6, cap=False, group_name=g_net)
        mesh.add_cylinder(p_top2, p_mid, radius=0.0035, segments=6, cap=False, group_name=g_net)
        mesh.add_cylinder(p_mid, p_bot, radius=0.0035, segments=6, cap=False, group_name=g_net)


def add_pingpong_table(mesh: MeshBuilder, x: float, y0: float, z: float) -> None:
    """Outdoor German precast-concrete park ping-pong table (Tischtennisplatte, user_ref03/05)."""
    # Playing tabletop (2.74 x 1.525 m at h=0.76 m) with beveled edge trim
    start = mesh.begin_group("scenery_pingpong_top")
    mesh.add_box((x, y0 + 0.73, z), (2.70, 0.06, 1.49))
    mesh.end_group("scenery_pingpong_top", start)
    # Protective aluminum perimeter trim & white center line
    start = mesh.begin_group("scenery_pingpong_frame_metal")
    mesh.add_box((x, y0 + 0.73, z + 0.755), (2.74, 0.068, 0.025))
    mesh.add_box((x, y0 + 0.73, z - 0.755), (2.74, 0.068, 0.025))
    mesh.add_box((x + 1.36, y0 + 0.73, z), (0.025, 0.068, 1.53))
    mesh.add_box((x - 1.36, y0 + 0.73, z), (0.025, 0.068, 1.53))
    # Perforated galvanized steel net + side posts
    mesh.add_box((x, y0 + 0.835, z), (0.018, 0.15, 1.52))
    mesh.add_box((x, y0 + 0.84, z + 0.76), (0.036, 0.17, 0.036))
    mesh.add_box((x, y0 + 0.84, z - 0.76), (0.036, 0.17, 0.036))
    mesh.end_group("scenery_pingpong_frame_metal", start)
    # Sculpted concrete pedestal legs + central tie-beam
    start = mesh.begin_group("scenery_pingpong_base_concrete_weathered")
    for dx in (-0.82, 0.82):
        mesh.add_box((x + dx, y0 + 0.35, z), (0.14, 0.70, 1.06))
        mesh.add_box((x + dx, y0 + 0.05, z), (0.28, 0.10, 1.24))
    mesh.add_box((x, y0 + 0.26, z), (1.64, 0.14, 0.14))
    mesh.end_group("scenery_pingpong_base_concrete_weathered", start)


def add_bike_rack(mesh: MeshBuilder, x: float, z: float, base_y: float = 0.0) -> None:
    """AAA curved-top 24-segment galvanized steel U-loop bike rack."""
    g = "scenery_bike_rack_metal"
    pts: List[Vec3] = [(x - 0.36, base_y, z), (x - 0.36, base_y + 0.68, z)]
    r = 0.14
    for i in range(1, 7):
        a = (math.pi * 0.5) * (i / 6.0)
        pts.append((x - 0.36 + r - r * math.cos(a), base_y + 0.68 + r * math.sin(a), z))
    for i in range(0, 7):
        a = (math.pi * 0.5) * (i / 6.0)
        pts.append((x + 0.36 - r + r * math.sin(a), base_y + 0.68 + r * math.cos(a), z))
    pts.append((x + 0.36, base_y, z))
    _add_curved_pipe(mesh, pts, radius=0.024, segments=24, group_name=g)


def add_strip(mesh: MeshBuilder, a: Sequence[float], b: Sequence[float], width: float, y: Sequence[float], group: str) -> None:
    dx, dz = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dz)
    nx, nz = -dz / ln * width / 2, dx / ln * width / 2
    pts = [(a[0] + nx, a[1] + nz), (a[0] - nx, a[1] - nz), (b[0] - nx, b[1] - nz), (b[0] + nx, b[1] + nz)]
    add_convex_solid(mesh, [(x, y[0], z) for x, z in pts] + [(x, y[1], z) for x, z in pts], group, uv_scale=0.5)


def add_building(
    mesh: MeshBuilder,
    x: Sequence[float],
    z: Sequence[float],
    h: float,
    name: str,
    floors: int,
    base_y: float = 0.0,
    bay_width: float = 9.0,
    floors_per_tile: float = 1.0,
    with_roof_cap: bool = True,
    with_parapet: bool = True,
    with_plinth: bool = True,
    canopy_south: bool = False,
    with_penthouses: bool = False,
    hotel_sign: bool = False,
) -> None:
    """Multi-layered AAA architectural building (plinth, floor-aligned PBR facade, roof parapet,
    metal coping, recessed bitumen roof, optional entrance canopy, rooftop penthouses & HOTEL sign)."""
    x0, x1 = float(x[0]), float(x[1])
    z0, z1 = float(z[0]), float(z[1])
    y0, y1 = float(base_y), float(base_y + h)
    plinth_h = 0.90 if (with_plinth and h >= 6.0) else 0.0
    wall_y0 = y0 + plinth_h

    # 1. Architectural concrete masonry plinth (Sockel)
    if plinth_h > 0.0:
        p = 0.08
        add_convex_solid(mesh, box_pts((x0 - p, x1 + p), (y0 - 0.15, wall_y0), (z0 - p, z1 + p)),
                         f"scenery_{name}_plinth_concrete_weathered", uv_scale=0.45)

    # 2. Floor-aligned PBR facade walls
    u_x = max(1.0, round((x1 - x0) / bay_width)) if bay_width > 0 else 1.0
    u_z = max(1.0, round((z1 - z0) / bay_width)) if bay_width > 0 else 1.0
    v_top = max(0.5, float(floors) / max(0.5, floors_per_tile))

    start = mesh.begin_group(f"scenery_{name}_walls")
    _add_textured_quad(mesh, (x0, wall_y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, wall_y0, z0), (0.0, 0.0, -1.0), 0.0, u_x, 0.0, v_top)
    _add_textured_quad(mesh, (x1, wall_y0, z1), (x1, y1, z1), (x0, y1, z1), (x0, wall_y0, z1), (0.0, 0.0, 1.0), 0.0, u_x, 0.0, v_top)
    _add_textured_quad(mesh, (x0, wall_y0, z1), (x0, y1, z1), (x0, y1, z0), (x0, wall_y0, z0), (-1.0, 0.0, 0.0), 0.0, u_z, 0.0, v_top)
    _add_textured_quad(mesh, (x1, wall_y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, wall_y0, z1), (1.0, 0.0, 0.0), 0.0, u_z, 0.0, v_top)
    mesh.end_group(f"scenery_{name}_walls", start)

    # 3. Roof parapet (Attika) + metallic coping trim + recessed bitumen roof membrane
    if with_roof_cap:
        rstart = mesh.begin_group(f"scenery_{name}_roof")
        _add_textured_quad(mesh, (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (0.0, 1.0, 0.0),
                           0.0, (x1 - x0) * 0.25, 0.0, (z1 - z0) * 0.25)
        mesh.end_group(f"scenery_{name}_roof", rstart)

        if with_parapet and h >= 5.0:
            ph = 0.58 if h < 20.0 else 0.85
            pw = 0.42
            ov = 0.09
            pg = f"scenery_{name}_parapet_concrete_weathered"
            mg = f"scenery_{name}_coping_metal"
            add_convex_solid(mesh, box_pts((x0 - ov, x1 + ov), (y1 - 0.04, y1 + ph), (z0 - ov, z0 + pw)), pg)
            add_convex_solid(mesh, box_pts((x0 - ov, x1 + ov), (y1 - 0.04, y1 + ph), (z1 - pw, z1 + ov)), pg)
            add_convex_solid(mesh, box_pts((x0 - ov, x0 + pw), (y1 - 0.04, y1 + ph), (z0 + pw, z1 - pw)), pg)
            add_convex_solid(mesh, box_pts((x1 - pw, x1 + ov), (y1 - 0.04, y1 + ph), (z0 + pw, z1 - pw)), pg)
            # Galvanized roof fascia cap
            add_convex_solid(mesh, box_pts((x0 - ov - 0.03, x1 + ov + 0.03), (y1 + ph, y1 + ph + 0.09), (z0 - ov - 0.03, z0 + pw + 0.03)), mg)
            add_convex_solid(mesh, box_pts((x0 - ov - 0.03, x1 + ov + 0.03), (y1 + ph, y1 + ph + 0.09), (z1 - pw - 0.03, z1 + ov + 0.03)), mg)
            add_convex_solid(mesh, box_pts((x0 - ov - 0.03, x0 + pw + 0.03), (y1 + ph, y1 + ph + 0.09), (z0 + pw, z1 - pw)), mg)
            add_convex_solid(mesh, box_pts((x1 - pw - 0.03, x1 + ov + 0.03), (y1 + ph, y1 + ph + 0.09), (z0 + pw, z1 - pw)), mg)

    # 4. School south entrance canopy (Vordach) + columns + steps
    if canopy_south:
        cx = 0.5 * (x0 + x1)
        cw = min(5.4, (x1 - x0) * 0.55)
        add_convex_solid(mesh, box_pts((cx - cw * 0.5, cx + cw * 0.5), (y0 + 3.25, y0 + 3.55), (z0 - 2.2, z0 + 0.1)),
                         f"scenery_{name}_canopy_metal")
        for sx in (cx - cw * 0.44, cx + cw * 0.44):
            mesh.add_cylinder((sx, y0, z0 - 1.95), (sx, y0 + 3.26, z0 - 1.95), radius=0.075, segments=16,
                              group_name=f"scenery_{name}_canopy_col_metal")
        add_convex_solid(mesh, box_pts((cx - cw * 0.48, cx + cw * 0.48), (y0 - 0.05, y0 + 0.28), (z0 - 2.0, z0 + 0.05)),
                         f"scenery_{name}_steps_concrete_weathered")

    # 5. Rooftop elevator penthouses, ventilation stacks & antenna masts on Hochhaeuser
    if with_penthouses:
        cx, cz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        span_x = x1 - x0
        n_pent = 2 if span_x >= 30.0 else 1
        for pi in range(n_pent):
            px = x0 + span_x * ((pi + 0.5) / n_pent)
            add_convex_solid(mesh, box_pts((px - 2.6, px + 2.6), (y1, y1 + 2.6), (cz - 2.2, cz + 2.2)),
                             f"scenery_{name}_pent_{pi}_concrete_weathered", uv_scale=0.35)
            add_convex_solid(mesh, box_pts((px - 2.75, px + 2.75), (y1 + 2.6, y1 + 2.82), (cz - 2.35, cz + 2.35)),
                             f"scenery_{name}_pent_cap_{pi}_roof")
        # Roof ventilation ducts + galvanized TV/radio antenna mast
        for vx in (x0 + 4.0, x1 - 4.0):
            add_convex_solid(mesh, box_pts((vx - 0.55, vx + 0.55), (y1, y1 + 1.35), (cz + 2.2, cz + 3.1)),
                             f"scenery_{name}_vent_metal")
        ant_x = x0 + span_x * 0.22
        mesh.add_cylinder((ant_x, y1, cz), (ant_x, y1 + 7.2, cz), radius=0.055, segments=16, group_name=f"scenery_{name}_antenna_metal")
        for ay in (y1 + 4.8, y1 + 6.1):
            mesh.add_cylinder((ant_x - 1.1, ay, cz), (ant_x + 1.1, ay, cz), radius=0.022, segments=12, group_name=f"scenery_{name}_antenna_metal")

    # 6. Iconic blue rooftop HOTEL sign facing +Z (towards the skatepark, forward L->R when looking South!)
    if hotel_sign:
        # When looking South (-Z) from the park: LEFT on screen = +X (sx1), RIGHT on screen = -X (sx0)!
        # Put u=0 at sx1 (left) and u=1 at sx0 (right) so "HOTEL" reads cleanly L->R!
        cx = 0.5 * (x0 + x1)
        sign_w = min(24.0, (x1 - x0) * 0.74)
        sign_h = 3.2
        sx0, sx1 = cx - sign_w * 0.5, cx + sign_w * 0.5
        sy0 = y1 + 0.85 + 0.08
        sy1 = sy0 + sign_h
        sz = z1 - 0.18
        # Steel rooftop gantry frame supporting the lettering
        g_frame = f"scenery_{name}_hotel_frame_metal"
        n_legs = 7
        for li in range(n_legs):
            lx = sx0 + sign_w * (li / (n_legs - 1))
            mesh.add_cylinder((lx, y1, sz - 0.25), (lx, sy1 - 0.15, sz - 0.25), radius=0.055, segments=12, group_name=g_frame)
            mesh.add_cylinder((lx, y1, sz - 1.65), (lx, sy1 - 0.35, sz - 0.25), radius=0.042, segments=10, group_name=g_frame)
        mesh.add_cylinder((sx0, sy0 + 0.45, sz - 0.22), (sx1, sy0 + 0.45, sz - 0.22), radius=0.048, segments=12, group_name=g_frame)
        mesh.add_cylinder((sx0, sy1 - 0.45, sz - 0.22), (sx1, sy1 - 0.45, sz - 0.22), radius=0.048, segments=12, group_name=g_frame)
        # Front alpha-cutout sign quad facing +Z (u=0 at sx1=LEFT, u=1 at sx0=RIGHT -> reads HOTEL L->R!)
        s_start = mesh.begin_group("scenery_hotel_sign")
        _add_textured_quad(mesh, (sx1, sy0, sz), (sx1, sy1, sz), (sx0, sy1, sz), (sx0, sy0, sz),
                           (0.0, 0.0, 1.0), 0.0, 1.0, 0.0, 1.0)
        mesh.end_group("scenery_hotel_sign", s_start)


def add_fallen_leaves_strips(mesh: MeshBuilder) -> None:
    """Subtle wispy non-colliding fallen autumn leaf pockets tucked tightly into ramp toes & grassy berms (user_ref01..04)."""
    start = mesh.begin_group("scenery_fallen_leaves")
    # Narrow wispy leaf pockets tucked tightly against concrete ramp toes & palisades (NO thick orange carpet!)
    drifts = [
        # (x0, x1, z0, z1, y, u_rep, v_rep)
        (-9.72, -9.15, -9.2, 14.5, 0.011, 1.0, 9.0),       # tight pocket along west bank toe
        (-2.62, -2.18, 8.6, 11.8, 0.011, 1.0, 2.2),        # subtle pocket along subbox/west quarter toe (user_ref01)
        (4.35, 4.78, -5.6, 0.8, 0.011, 1.0, 3.0),          # subtle pocket beside hubba base (user_ref02)
        (-0.76, 9.30, -12.64, -12.15, 0.011, 1.0, 4.5),    # wispy pocket along south quarter & paver bank toe
        (-11.2, -0.85, -12.62, -12.02, 0.011, 1.0, 4.8),   # wispy pocket along SW palisade & flatrail toe
        (12.38, 12.92, -11.5, 5.2, 0.011, 1.0, 7.0),       # tight pocket along east concrete curb
    ]
    for x0, x1, z0, z1, y, ur, vr in drifts:
        # Note: u spans 0..1 across width (fades naturally to 0% density at both edges!)
        if (x1 - x0) >= (z1 - z0):
            # Horizontal strip along X: map v along X (vr), u across Z (0..1)
            _add_textured_quad(mesh, (x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1),
                               (0.0, 1.0, 0.0), 0.0, 1.0, 0.0, vr)
        else:
            # Strip along Z: map u across X (0..1), v along Z (vr)
            _add_textured_quad(mesh, (x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0),
                               (0.0, 1.0, 0.0), 0.0, 1.0, 0.0, vr)

    # Subtle natural fallen leaf drift on SE grassy berm beside east paver bank (user_ref03 right!)
    _add_textured_quad(
        mesh,
        (9.48, 0.024, -12.61),
        (9.48, SOUTH_Y + 0.024, -17.0),
        (12.85, SOUTH_Y + 0.024, -17.0),
        (12.85, 0.024, -12.61),
        (0.0, 0.95, 0.30),
        0.0, 1.0, 0.0, 2.2,
    )
    mesh.end_group("scenery_fallen_leaves", start)


# ---------------------------------------------------------------------------------------------
# Surroundings (True Sunken-In-Earth Basin + South 1.40 m Raised Terrace — ZERO Drop-Off!)
# ---------------------------------------------------------------------------------------------

def build_surroundings(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    s = L["scenery"]
    px, pz = L["pad"]["x"], L["pad"]["z"]
    off = s["fence_offset"]
    fh = s.get("fence_height", 1.12)
    le = s.get("lawn_extent", {"x": [-140.0, 140.0], "z": [-170.0, 150.0]})
    lx0, lx1 = le["x"][0], le["x"][1]
    lz0, lz1 = le["z"][0], le["z"][1]
    y_bot, y_top = -0.25, SURR_Y - 0.015
    sy_top = SOUTH_Y - 0.015

    # --- 1. Watertight Upper Ground Quadrants (SURR_Y=1.00) + South Raised Terrace (SOUTH_Y=1.40) ---
    # North, West, East-N, East-M (all flush at SURR_Y=1.00)
    add_convex_solid(mesh, box_pts((lx0, lx1), (y_bot, y_top), (pz[1], lz1)), "scenery_lawn_north_grass", uv_scale=0.18)
    add_convex_solid(mesh, box_pts((lx0, px[0]), (y_bot, y_top), (pz[0], pz[1])), "scenery_lawn_west_grass", uv_scale=0.18)
    add_convex_solid(mesh, box_pts((px[1], lx1), (y_bot, y_top), (6.24, pz[1])), "scenery_lawn_east_n_grass", uv_scale=0.18)
    add_convex_solid(mesh, box_pts((px[1] + 2.6, lx1), (y_bot, y_top), (-12.61, 6.24)), "scenery_lawn_east_m_grass", uv_scale=0.18)
    # East strip beside SE berm (x in [15.6, lx1], z in [-17.0, -12.61]): slopes up along z=-17 edge where x<=21.6
    add_convex_solid(mesh, box_pts((21.6, lx1), (y_bot, y_top), (-34.0, -12.61)), "scenery_lawn_east_far_s_grass", uv_scale=0.18)
    add_convex_solid(mesh, box_pts((lx0, -19.0), (y_bot, y_top), (-34.0, pz[0])), "scenery_lawn_west_far_s_grass", uv_scale=0.18)
    add_convex_solid(mesh, box_pts((lx0, lx1), (y_bot, y_top), (lz0, -34.0)), "scenery_lawn_south_far_grass", uv_scale=0.18)

    # South Raised Terrace directly behind south quarter & paver flank banks (DEAD FLUSH at SOUTH_Y = 1.40 m!)
    # Smoothly ramps on its west end (x in [-13.0, -3.5]) down to SURR_Y=1.00 at x=-13.0 so SW corner is 100% flush!
    add_convex_solid(mesh, box_pts((-3.5, 15.6), (y_bot, sy_top), (-26.0, pz[0])), "scenery_terrace_south_grass", uv_scale=0.18)
    add_convex_solid(mesh, [
        (-13.0, y_bot, -26.0), (-3.5, y_bot, -26.0), (-13.0, y_bot, pz[0]), (-3.5, y_bot, pz[0]),
        (-13.0, y_top, -26.0), (-3.5, sy_top, -26.0), (-13.0, y_top, pz[0]), (-3.5, sy_top, pz[0]),
    ], "scenery_terrace_sw_ramp_grass", uv_scale=0.18)
    # Smooth graded grassy slopes from SOUTH_Y (1.40m) down to SURR_Y (1.00m):
    # (a) South slope (z in [-34.0, -26.0], x in [-3.5, 15.6]) + SW blend
    add_convex_solid(mesh, [
        (-3.5, y_bot, -34.0), (15.6, y_bot, -34.0), (-3.5, y_bot, -26.0), (15.6, y_bot, -26.0),
        (-3.5, y_top, -34.0), (15.6, y_top, -34.0), (-3.5, sy_top, -26.0), (15.6, sy_top, -26.0),
    ], "scenery_terrace_south_slope_grass", uv_scale=0.18)
    add_convex_solid(mesh, [
        (-13.0, y_bot, -34.0), (-3.5, y_bot, -34.0), (-3.5, y_bot, -26.0),
        (-13.0, y_top, -34.0), (-3.5, y_top, -34.0), (-3.5, sy_top, -26.0),
    ], "scenery_terrace_sw_s0_grass", uv_scale=0.18)
    add_convex_solid(mesh, [
        (-13.0, y_bot, -34.0), (-3.5, y_bot, -26.0), (-13.0, y_bot, -26.0),
        (-13.0, y_top, -34.0), (-3.5, sy_top, -26.0), (-13.0, y_top, -26.0),
    ], "scenery_terrace_sw_s1_grass", uv_scale=0.18)
    # (b) West far flush panel (x in [-19.0, -13.0], z in [-34.0, -17.0]) at SURR_Y=1.00
    add_convex_solid(mesh, box_pts((-19.0, -13.0), (y_bot, y_top), (-34.0, -17.0)), "scenery_terrace_west_flush_grass", uv_scale=0.18)
    # (c) East terrace slope (x in [15.6, 21.6], z in [-26.0, -17.0])
    add_convex_solid(mesh, [
        (15.6, y_bot, -26.0), (21.6, y_bot, -26.0), (15.6, y_bot, -17.0), (21.6, y_bot, -17.0),
        (15.6, sy_top, -26.0), (21.6, y_top, -26.0), (15.6, sy_top, -17.0), (21.6, y_top, -17.0),
    ], "scenery_terrace_east_slope_grass", uv_scale=0.18)
    # (d) East-SE transition panel (x in [15.6, 21.6], z in [-17.0, -12.61]) — split into 2 exact planar wedges
    add_convex_solid(mesh, [
        (15.6, y_bot, -17.0), (21.6, y_bot, -17.0), (15.6, y_bot, -12.61),
        (15.6, sy_top, -17.0), (21.6, y_top, -17.0), (15.6, y_top, -12.61),
    ], "scenery_terrace_ese_w0_grass", uv_scale=0.18)
    add_convex_solid(mesh, [
        (21.6, y_bot, -17.0), (21.6, y_bot, -12.61), (15.6, y_bot, -12.61),
        (21.6, y_top, -17.0), (21.6, y_top, -12.61), (15.6, y_top, -12.61),
    ], "scenery_terrace_ese_w1_grass", uv_scale=0.18)
    # (e) SE corner terrace slope (z in [-34.0, -26.0]) — 2 planar wedges
    add_convex_solid(mesh, [
        (15.6, y_bot, -34.0), (21.6, y_bot, -34.0), (15.6, y_bot, -26.0),
        (15.6, y_top, -34.0), (21.6, y_top, -34.0), (15.6, sy_top, -26.0),
    ], "scenery_terrace_se_c0_grass", uv_scale=0.18)
    add_convex_solid(mesh, [
        (21.6, y_bot, -34.0), (21.6, y_bot, -26.0), (15.6, y_bot, -26.0),
        (21.6, y_top, -34.0), (21.6, y_top, -26.0), (15.6, sy_top, -26.0),
    ], "scenery_terrace_se_c1_grass", uv_scale=0.18)

    # --- 2. Inside-Pit Sunken Grassy Embankments + Cobbled NW Entry + Betonpalisaden ---
    # NW cobbled/paver entry slope (user_ref02 left, user_ref04 right!)
    add_convex_solid(mesh, [
        (-8.0, 0.0, 13.0), (-5.2, 0.0, 13.0),
        (-8.0, -0.15, 17.0), (-5.2, -0.15, 17.0),
        (-8.0, SURR_Y, 17.0), (-5.2, SURR_Y, 17.0),
    ], "scenery_entry_ramp_brick_deck", uv_scale=0.5, slope_uv_axis="z")
    # NW left berm (grass) + right stepped earthen shrub terraces held by Betonpalisaden (NO sphere hedges!)
    add_convex_solid(mesh, [
        (-9.69, 0.0, 13.0), (-8.0, 0.0, 13.0),
        (-9.69, -0.15, 17.0), (-8.0, -0.15, 17.0),
        (-9.69, SURR_Y, 17.0), (-8.0, SURR_Y, 17.0),
    ], "scenery_nw_berm_grass", uv_scale=0.22)
    add_convex_solid(mesh, box_pts((-5.2, -0.54), (-0.15, 0.52), (13.2, 15.0)), "scenery_nw_planter_0_grass", uv_scale=0.25)
    add_convex_solid(mesh, box_pts((-5.2, -0.54), (-0.15, SURR_Y), (15.0, 17.0)), "scenery_nw_planter_1_grass", uv_scale=0.25)
    # Authentic German vertical concrete palisades (Betonpalisaden) retaining the NW entry & shrub beds (user_ref02!)
    add_palisade_row(mesh, (-8.06, 13.10), (-8.06, 16.92), 0.0, SURR_Y, 0.24, name="nw_left", seed=701)
    add_palisade_row(mesh, (-5.14, 13.10), (-5.14, 16.92), 0.0, SURR_Y, 0.24, name="nw_right", seed=702)
    add_palisade_row(mesh, (-5.05, 13.16), (-0.60, 13.16), 0.0, 0.0, 0.62, name="nw_bed_front", seed=703)
    add_palisade_row(mesh, (-5.05, 14.98), (-0.60, 14.98), 0.48, 0.48, 0.60, name="nw_bed_mid", seed=704)
    # Flush NW corner paver cap behind bank_west_long
    add_convex_solid(mesh, box_pts((-13.0, -9.69), (-0.15, SURR_Y), (16.63, 17.0)), "scenery_nw_corner_cap_brick_deck", uv_scale=0.5)

    # SW grassy embankment rising smoothly from pad Y=0 behind flatrail up to SOUTH_Y=1.40 at x=-0.76 and SURR_Y=1.00 at x=-13.0!
    # Split into 2 exact planar wedges so x=-13.0, z=-17.0 meets the west walkway (y=1.00) DEAD FLUSH with ZERO step!
    add_convex_solid(mesh, [
        (-13.0, -0.15, -12.61), (-0.76, -0.15, -12.61), (-0.76, -0.15, -17.0),
        (-13.0, 0.0, -12.61), (-0.76, 0.0, -12.61), (-0.76, SOUTH_Y, -17.0),
    ], "scenery_sw_berm_w0_grass", uv_scale=0.22)
    add_convex_solid(mesh, [
        (-13.0, -0.15, -12.61), (-0.76, -0.15, -17.0), (-13.0, -0.15, -17.0),
        (-13.0, 0.0, -12.61), (-0.76, SOUTH_Y, -17.0), (-13.0, SURR_Y, -17.0),
    ], "scenery_sw_berm_w1_grass", uv_scale=0.22)
    # SW Betonpalisaden curb along lawn toe behind flatrail (user_ref04!)
    add_palisade_row(mesh, (-10.4, -12.62), (-0.90, -12.62), 0.0, 0.0, 0.28, radius=0.085, spacing=0.175, name="sw_lawn_toe", seed=705)
    # Filler grass slope south of bank_west_long (X in [-13.0, -10.5], Z in [-12.61, -10.12])
    add_convex_solid(mesh, [
        (-13.0, -0.15, -12.61), (-13.0, -0.15, -10.12),
        (-10.5, 0.0, -12.61), (-10.5, 0.0, -10.12),
        (-13.0, SURR_Y, -12.61), (-13.0, SURR_Y, -10.12),
    ], "scenery_sw_west_berm_grass", uv_scale=0.22)

    # Open East grassy embankment (X in [13.0, 15.6], Z in [-12.61, 6.24]) + concrete curb + low palisades
    add_convex_solid(mesh, [
        (13.0, 0.0, -12.61), (13.0, 0.0, 6.24),
        (15.6, -0.15, -12.61), (15.6, -0.15, 6.24),
        (15.6, SURR_Y, -12.61), (15.6, SURR_Y, 6.24),
    ], "scenery_east_berm_grass", uv_scale=0.22)
    add_convex_solid(mesh, box_pts((12.88, 13.05), (-0.15, 0.16), (-12.61, 6.24)), "scenery_east_curb_concrete_weathered", uv_scale=0.5)

    # Open SE grassy embankment beside bank_south_east (X in [9.32, 13.0], Z in [-17.0, -12.61]) rising to SOUTH_Y=1.40!
    add_convex_solid(mesh, [
        (9.32, 0.0, -12.61), (13.0, 0.0, -12.61),
        (9.32, -0.15, -17.0), (13.0, -0.15, -17.0),
        (9.32, SOUTH_Y, -17.0), (13.0, SOUTH_Y, -17.0),
    ], "scenery_se_berm_grass", uv_scale=0.22)
    # Corner join (X in [13.0, 15.6], Z in [-17.0, -12.61]) split into 2 exact planar wedges
    add_convex_solid(mesh, [
        (13.0, -0.15, -12.61), (13.0, -0.15, -17.0), (15.6, -0.15, -17.0),
        (13.0, 0.0, -12.61), (13.0, SOUTH_Y, -17.0), (15.6, SOUTH_Y, -17.0),
    ], "scenery_se_corner_w0_grass", uv_scale=0.22)
    add_convex_solid(mesh, [
        (13.0, -0.15, -12.61), (15.6, -0.15, -17.0), (15.6, -0.15, -12.61),
        (13.0, 0.0, -12.61), (15.6, SOUTH_Y, -17.0), (15.6, SURR_Y, -12.61),
    ], "scenery_se_corner_w1_grass", uv_scale=0.22)

    # --- 3. Perimeter Concrete Paver Walkways & Raised South Court (ZERO drop-off!) ---
    fx0, fx1, fz0, fz1 = px[0] - off, px[1] + max(off, 3.0), pz[0] - off, pz[1] + off
    wy0, wy1 = SURR_Y - 0.12, SURR_Y - 0.002
    add_convex_solid(mesh, box_pts((fx0, fx1), (wy0, wy1), (pz[1], fz1)), "scenery_walkway_n_brick_deck", uv_scale=0.5)
    add_convex_solid(mesh, box_pts((fx0, px[0]), (wy0, wy1), (pz[0], pz[1])), "scenery_walkway_w_brick_deck", uv_scale=0.5)
    add_convex_solid(mesh, box_pts((px[1] + 2.6, fx1), (wy0, wy1), (-12.61, 6.24)), "scenery_walkway_em_brick_deck", uv_scale=0.5)
    add_convex_solid(mesh, box_pts((px[1], fx1), (wy0, wy1), (6.24, pz[1])), "scenery_walkway_en_brick_deck", uv_scale=0.5)
    # Raised South Terrace paved walkway + basketball/ping-pong court flush at SOUTH_Y = 1.40 m!
    add_convex_solid(mesh, box_pts((-3.5, 15.6), (SOUTH_Y - 0.14, SOUTH_Y - 0.002), (-24.8, pz[0])),
                     "scenery_south_terrace_path_brick_deck", uv_scale=0.5)
    # Palisade curb edging the south terrace court sides (user_ref04!)
    add_palisade_row(mesh, (-3.55, -17.15), (-3.55, -24.7), SOUTH_Y, SOUTH_Y, 0.22, radius=0.085, spacing=0.18, name="south_terrace_w", seed=706)
    add_palisade_row(mesh, (15.5, -17.15), (15.5, -24.7), SOUTH_Y, SOUTH_Y, 0.22, radius=0.085, spacing=0.18, name="south_terrace_e", seed=707)

    # Basketball hoop (pole by south railing, facing SOUTH -Z onto open paved court!) & ping-pong table off to the side
    add_basketball_hoop(mesh, x=5.8, y0=SOUTH_Y, z=-17.75, facing_sign=-1.0)
    add_pingpong_table(mesh, x=1.2, y0=SOUTH_Y, z=-19.40)

    # --- 4. Galvanized Vertical-Picket Perimeter Fence following exact terrain elevation ---
    g0, g1 = s["gate_north_x"]
    add_fence_line(mesh, (fx0, fz1), (g0, fz1), "north_west", fh, y0=SURR_Y)
    add_fence_line(mesh, (g1, fz1), (fx1, fz1), "north_east", fh, y0=SURR_Y)
    add_fence_line(mesh, (fx1, fz1), (fx1, -12.61), "east_north", fh, y0=SURR_Y)
    add_fence_line(mesh, (fx1, -12.61), (fx1, -17.0), "east_south", fh, y0=None)
    add_fence_line(mesh, (fx1, -17.0), (fx1, -25.2), "east_terrace", fh, y0=None)
    add_fence_line(mesh, (fx1, -25.2), (fx0, -25.2), "south_terrace", fh, y0=None)
    add_fence_line(mesh, (fx0, -25.2), (fx0, -17.0), "west_terrace", fh, y0=None)
    add_fence_line(mesh, (fx0, -17.0), (fx0, fz1), "west", fh, y0=SURR_Y)

    # North entrance cobbled/paver path leading towards the schoolyard
    ez = s.get("entrance_path_to_z", fz1 + 4.0)
    add_convex_solid(mesh, box_pts((g0, g1), (SURR_Y - 0.10, SURR_Y - 0.002), (fz1, ez)), "scenery_entrance_path_brick_deck", uv_scale=0.5)

    for k, r in enumerate(s.get("roads", [])):
        add_strip(mesh, r["a"], r["b"], r["w"], (SURR_Y - 0.10, SURR_Y + 0.005), f"scenery_road_{k}_path_asphalt")
    for k, r in enumerate(s.get("footpaths", [])):
        # Keep footpath smoothly clear of the raised terrace east slope
        ya = terrain_y_at(r["a"][0], r["a"][1])
        yb = terrain_y_at(r["b"][0], r["b"][1])
        ym = max(ya, yb)
        add_strip(mesh, r["a"], r["b"], r["w"], (SURR_Y - 0.10, ym + 0.004 - 0.0004 * k), f"scenery_footpath_{k}_path_brick_deck")
    for k, a in enumerate(s.get("paved_areas", [])):
        add_convex_solid(mesh, box_pts(a["x"], (SURR_Y - 0.10, SURR_Y - 0.001), a["z"]), f"scenery_paved_{k}_path_slabs", uv_scale=0.5)

    for k, lot in enumerate(s.get("parking_lots", [])):
        add_convex_solid(mesh, box_pts(lot["x"], (SURR_Y - 0.10, SURR_Y + 0.001), lot["z"]), f"scenery_parking_{k}_path_asphalt", uv_scale=0.5)
        st = lot.get("stalls")
        if st:
            start = mesh.begin_group(f"scenery_parking_{k}_lines_path_white_base")
            x = st["x"][0]
            while x <= st["x"][1] + 1e-6:
                mesh.add_box((x, SURR_Y + 0.008, (st["z"][0] + st["z"][1]) / 2), (0.12, 0.012, st["z"][1] - st["z"][0]))
                x += st["spacing"]
            mesh.end_group(f"scenery_parking_{k}_lines_path_white_base", start)

    for k, a in enumerate(s.get("sports_grounds", [])):
        add_convex_solid(mesh, box_pts(a["x"], (SURR_Y - 0.10, SURR_Y + 0.002), a["z"]), f"scenery_sportsground_{k}_brick_deck", uv_scale=0.5)

    sx = s["sign_halle_rollt"]["x"]
    add_convex_solid(mesh, box_pts((sx - 0.42, sx + 0.42), (SURR_Y + 0.48, SURR_Y + 1.08), (fz1 - 0.06, fz1 - 0.02)), "scenery_sign_blue_panel")
    for bx, bz in s.get("bike_racks", {}).get("points", []):
        add_bike_rack(mesh, bx, bz, base_y=SURR_Y)

    # --- 5. Multi-layered DDR Plattenbau Schools, WBS-70 Hochhaeuser & Sports Halls ---
    for bd in s.get("buildings", []):
        is_shed = bd.get("floors", 3) <= 1
        add_building(
            mesh,
            bd["x"],
            bd["z"],
            bd["h"],
            bd["name"],
            bd.get("floors", 3),
            base_y=SURR_Y,
            bay_width=9.0,
            floors_per_tile=1.0,
            with_parapet=(not is_shed),
            with_plinth=(not is_shed),
            canopy_south=bool(bd.get("canopy_south", False)),
            with_penthouses=(bd.get("h", 0) >= 13.0 and "school" in bd["name"]),
        )

    for k, hr in enumerate(s.get("highrises", [])):
        style = hr.get("style", "wbs70")
        b_name = f"highrise_{k}_plattenbau_{style}"
        fpt = 2.0 if hr.get("floors", 10) >= 6 else 1.0
        add_building(
            mesh,
            hr["x"],
            hr["z"],
            hr["h"],
            b_name,
            hr.get("floors", 10),
            base_y=SURR_Y,
            bay_width=10.5,
            floors_per_tile=fpt,
            with_parapet=True,
            with_plinth=True,
            with_penthouses=(hr.get("h", 0) >= 24.0),
            hotel_sign=bool(hr.get("hotel_sign", False)),
        )

    for hl in s.get("halls", []):
        nm = hl["name"]
        add_building(
            mesh, hl["x"], hl["z"], hl["h"], f"{nm}_hall_facade", 1,
            base_y=SURR_Y, bay_width=12.0, floors_per_tile=1.0,
            with_roof_cap=False, with_parapet=False, with_plinth=True,
        )
        xm = (hl["x"][0] + hl["x"][1]) / 2
        add_convex_solid(
            mesh,
            box_pts(hl["x"], (SURR_Y + hl["h"],), hl["z"]) + [(xm, SURR_Y + hl["h"] + 1.35, hl["z"][0]), (xm, SURR_Y + hl["h"] + 1.35, hl["z"][1])],
            f"scenery_{nm}_roof",
        )
        # Galvanized gable fascia trim
        add_convex_solid(mesh, box_pts((hl["x"][0] - 0.12, hl["x"][0] + 0.08), (SURR_Y + hl["h"] - 0.18, SURR_Y + hl["h"] + 0.12), hl["z"]),
                         f"scenery_{nm}_fascia_w_metal")
        add_convex_solid(mesh, box_pts((hl["x"][1] - 0.08, hl["x"][1] + 0.12), (SURR_Y + hl["h"] - 0.18, SURR_Y + hl["h"] + 0.12), hl["z"]),
                         f"scenery_{nm}_fascia_e_metal")

    # Fallen autumn leaves along concrete ramp edges & grassy berms (non-colliding)
    add_fallen_leaves_strips(mesh)


def add_steel_angle(mesh: MeshBuilder, e: Dict[str, Any], leg: float = 0.06, t: float = 0.008) -> None:
    p0, p1 = np.array(e["p0"], float), np.array(e["p1"], float)
    d = np.array([e["deck_side"][0], 0.0, e["deck_side"][1]], float)
    th = math.radians(e["slope_deg"])
    f = -d * math.cos(th) + np.array([0.0, -math.sin(th), 0.0])
    n = -d * math.sin(th) + np.array([0.0, math.cos(th), 0.0])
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
    add_south_paver_bank_curbs(mesh)
    add_hubba_steel_angles(mesh)
    for r in L.get("railings", []):
        add_railing(mesh, r)
    for e in L.get("grind_edges", []):
        splines.append({"id": e["id"], "type": e.get("type", "coping"), "p0": e["p0"], "p1": e["p1"]})
        if e.get("type", "coping") == "coping":
            # 24-segment round steel coping pipe (60 mm diameter)
            r, dy = 0.030, 0.024
            a, b = (e["p0"][0], e["p0"][1] - dy, e["p0"][2]), (e["p1"][0], e["p1"][1] - dy, e["p1"][2])
            mesh.add_cylinder(a, b, radius=r, segments=24, group_name=f"coping_{e['id']}_metal")
        elif e["type"] == "angle":
            add_steel_angle(mesh, e)
    if include_scenery:
        build_surroundings(mesh, L)
    return mesh, splines


# ---------------------------------------------------------------------------------------------
# Foliage placement generator (curated autumn trees + AAA Blender 5.3 broadleaf shrubs!)
# ---------------------------------------------------------------------------------------------

def build_foliage_placements(L: Dict[str, Any], s: float) -> Dict[str, Any]:
    rng = np.random.default_rng(4207)
    t_entries: List[Dict[str, Any]] = []

    def classify_autumn_species(tx: float, tz: float, r: float) -> Tuple[str, float]:
        # Curated autumn canopy matching user_ref01..user_ref05!
        # South sightline framing the HOTEL Hochhaus (user_ref03 & user_ref05):
        if -55.0 <= tz <= -22.0 and -26.0 <= tx <= 36.0:
            # Central corridor right behind basketball hoop: glowing mid-height amber/gold so HOTEL towers above!
            if -6.0 <= tx <= 14.0:
                sp = "autumn_amber" if r < 0.65 else "autumn_gold"
                return sp, float(rng.uniform(8.2, 11.2))
            # Left (east) & right (west) lush tall autumn frame (dark olive + fiery amber + gold)
            if r < 0.42:
                return "autumn_olive", float(rng.uniform(11.5, 15.5))
            if r < 0.78:
                return "autumn_amber", float(rng.uniform(10.5, 14.5))
            return "autumn_gold", float(rng.uniform(10.0, 13.8))
        # North sightline framing the yellow-orange & blue-yellow schools (user_ref01 & user_ref02):
        if 19.0 <= tz <= 44.0 and -36.0 <= tx <= 24.0:
            if r < 0.40:
                return "autumn_gold", float(rng.uniform(9.5, 13.2))
            if r < 0.74:
                return "autumn_amber", float(rng.uniform(9.0, 12.8))
            return "autumn_olive", float(rng.uniform(10.5, 14.0))
        # General park perimeter & avenues: rich late-October Central German palette
        if r < 0.34:
            return "autumn_olive", float(rng.uniform(10.0, 14.8))
        if r < 0.64:
            return "autumn_amber", float(rng.uniform(9.5, 14.2))
        if r < 0.86:
            return "autumn_gold", float(rng.uniform(9.2, 13.6))
        if r < 0.94:
            return "autumn_russet", float(rng.uniform(11.0, 15.5))
        return "spruce", float(rng.uniform(10.5, 15.0))

    raw_trees = list(L.get("scenery", {}).get("trees", []))
    # Add targeted hero autumn trees directly matching user_ref01, user_ref02, user_ref03, user_ref05 framing
    hero_trees = [
        # (tx, tz, forced_species, forced_height)
        # user_ref03 & user_ref05 right-of-Hochhaus (west-south) dense dark olive + amber canopy
        (-13.5, -29.5, "autumn_olive", 13.8),
        (-7.5, -31.5, "autumn_amber", 12.2),
        (-18.5, -24.0, "autumn_olive", 14.2),
        # user_ref03 & user_ref05 center behind basketball hoop: glowing amber-orange & golden mid canopy (keeps HOTEL clear!)
        (1.6, -32.5, "autumn_gold", 10.2),
        (9.4, -31.5, "autumn_amber", 11.0),
        (15.2, -34.0, "autumn_gold", 11.6),
        # user_ref03 & user_ref05 left-of-Hochhaus (east-south) fiery orange & olive autumn frame
        (19.5, -24.5, "autumn_olive", 12.6),
        (24.5, -30.0, "autumn_amber", 13.2),
        (28.0, -40.0, "autumn_gold", 12.5),
        # user_ref01 & user_ref02 framing the yellow-orange and blue-yellow schools (clear center sightlines!)
        (-10.5, 22.8, "autumn_gold", 11.0),
        (16.2, 23.2, "autumn_olive", 13.5),
        (21.5, 25.0, "autumn_amber", 12.4),
        (-24.0, 26.0, "autumn_amber", 11.8),
    ]

    for k, (tx, tz) in enumerate(raw_trees):
        # Skip any tree too close to the park basin or directly blocking hero school/HOTEL sightlines
        if -15.2 <= tx <= 17.5 and -26.5 <= tz <= 19.5:
            continue
        if -4.0 <= tx <= 14.5 and 19.5 <= tz <= 44.5:
            continue  # keep yellow-orange school facade clear (user_ref01!)
        if -2.5 <= tx <= 11.0 and -29.5 <= tz <= -25.0:
            continue  # keep basketball hoop + HOTEL tower clear (user_ref03/05!)
        sp, h = classify_autumn_species(tx, tz, float(rng.random()))
        ty = terrain_y_at(tx, tz) - 0.06
        t_entries.append({
            "x": round(float(tx) * s, 3),
            "y": round(float(ty) * s, 3),
            "z": round(float(tz) * s, 3),
            "height": round(h, 2),
            "rot_y_deg": round(float(rng.uniform(0.0, 360.0)), 1),
            "species": sp,
        })

    for tx, tz, sp, h in hero_trees:
        ty = terrain_y_at(tx, tz) - 0.06
        t_entries.append({
            "x": round(float(tx) * s, 3),
            "y": round(float(ty) * s, 3),
            "z": round(float(tz) * s, 3),
            "height": round(float(h), 2),
            "rot_y_deg": round(float(rng.uniform(0.0, 360.0)), 1),
            "species": sp,
        })

    # AAA Blender 5.3 broadleaf shrubs replacing ALL primitive sphere hedges (user_ref02, user_ref03, user_ref04!)
    shrub_entries: List[Dict[str, Any]] = []

    def add_shrub(sx: float, sy: float, sz: float, h: float, variant: str = "a", tone: str = "olive") -> None:
        shrub_entries.append({
            "x": round(sx * s, 3),
            "y": round(sy * s, 3),
            "z": round(sz * s, 3),
            "height": round(h * s, 2),
            "rot_y_deg": round(float(rng.uniform(0.0, 360.0)), 1),
            "variant": variant,
            "tone": tone,
        })

    # NW palisade shrub beds flanking the cobbled entry path (user_ref02 left & user_ref04!)
    for ix, sx in enumerate(np.linspace(-4.6, -1.1, 5)):
        add_shrub(float(sx), 0.56, 14.1, float(rng.uniform(0.85, 1.15)), "a" if ix % 2 == 0 else "b", "olive")
        add_shrub(float(sx), 1.02, 16.0, float(rng.uniform(1.05, 1.38)), "b" if ix % 2 == 0 else "a", "olive" if ix != 2 else "amber")
    # Left of NW cobbled entry path (user_ref02 far-left bush mound!)
    for ix, (sx, sz) in enumerate([(-8.8, 14.2), (-9.2, 15.6), (-8.6, 16.4), (-11.0, 18.2), (-9.5, 18.4)]):
        sy = terrain_y_at(sx, sz) if sz > 17.0 else ((sz - 13.0) / 4.0) * SURR_Y
        add_shrub(sx, sy + 0.04, sz, float(rng.uniform(0.95, 1.35)), "b" if ix % 2 == 0 else "a", "olive")
    # Dense natural broadleaf hedge row along west perimeter fence (replaces sphere hedge!)
    for iz, sz in enumerate(np.linspace(-16.5, 16.5, 18)):
        sy = terrain_y_at(-15.1, float(sz))
        tone = "amber" if iz in (3, 9, 14) else "olive"
        add_shrub(-15.1, sy + 0.02, float(sz), float(rng.uniform(1.10, 1.55)), "a" if iz % 2 == 0 else "b", tone)
    # Lush autumn bushes along south-east & south-west outer fence corners (user_ref03 left & right bushes!)
    for ix, (sx, sz, tone) in enumerate([
        (11.6, -18.2, "olive"), (13.4, -18.5, "olive"), (15.0, -19.2, "amber"),
        (14.6, -15.5, "olive"), (16.4, -14.8, "olive"),
        (-2.5, -18.2, "olive"), (-4.8, -18.5, "amber"), (-7.5, -18.5, "olive"),
        (-10.5, -18.2, "gold"), (-12.4, -18.6, "olive"),
        (16.6, -9.5, "olive"), (16.8, -4.0, "amber"), (16.8, 2.5, "olive"),
    ]):
        sy = terrain_y_at(sx, sz)
        add_shrub(sx, sy + 0.02, sz, float(rng.uniform(1.05, 1.60)), "b" if ix % 2 == 0 else "a", tone)

    return {"trees": t_entries, "shrubs": shrub_entries}


# ---------------------------------------------------------------------------------------------
# Previews & Blueprint
# ---------------------------------------------------------------------------------------------

COLORS = [
    ("_lines_", (240, 240, 240)), ("hotel_sign", (34, 92, 178)), ("fallen_leaves", (166, 108, 46)),
    ("gravel", (176, 166, 146)), ("sportsground", (172, 84, 62)), ("slabs", (174, 172, 166)),
    ("paver_bank", (142, 138, 132)), ("green_paint", (75, 139, 70)), ("brick", (152, 144, 136)),
    ("pad_concrete", (178, 176, 170)), ("concrete_weathered", (154, 152, 146)),
    ("roof", (92, 95, 98)), ("fence", (156, 160, 166)), ("grass", (84, 114, 58)),
    ("asphalt", (96, 98, 102)), ("school_yellow_orange", (222, 172, 46)),
    ("school_blue", (50, 104, 174)), ("school_yellow", (226, 178, 56)),
    ("plattenbau_terracotta", (154, 96, 76)), ("plattenbau_balcony", (166, 162, 154)),
    ("plattenbau", (158, 152, 142)), ("sign_blue", (40, 110, 200)),
    ("basketball_backboard", (232, 232, 226)), ("basketball_hoop_ring", (226, 86, 22)),
    ("pingpong_top", (134, 146, 138)), ("walls", (214, 212, 206)), ("metal", (136, 142, 148)),
]


def group_color(name: str) -> Tuple[int, int, int]:
    for key, col in COLORS:
        if key in name:
            return col
    return (180, 180, 180)


def render_view(mesh: MeshBuilder, cam: Vec3, look: Vec3, path: str, W: int = 1280, H: int = 720,
                fov_deg: float = 70.0, title: str = "", fog_dist: float = 175.0) -> None:
    P = np.array(mesh.positions)
    I = np.array(mesh.indices).reshape(-1, 3)
    names = np.empty(len(I), dtype=object)
    for name, start, count in mesh.groups:
        names[start // 3:(start + count) // 3] = name
    cam_v, look_v = np.array(cam, float), np.array(look, float)
    f = look_v - cam_v
    f /= np.linalg.norm(f)
    r = np.cross([0.0, 1.0, 0.0], f)
    r /= np.linalg.norm(r)
    u = np.cross(f, r)
    rel = P - cam_v
    C = np.stack([rel @ r, rel @ u, rel @ f], axis=1)
    fpx = (W / 2) / math.tan(math.radians(fov_deg) / 2)
    near = 0.1
    sun = np.array([-0.45, 0.8, -0.4])
    sun /= np.linalg.norm(sun)
    color = np.zeros((H, W, 3), np.float32)
    color[:] = (212, 218, 224)
    inv_z = np.zeros((H, W), np.float32)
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
        if any(v[2] < near for v in poly):
            out = []
            for k in range(3):
                p0, p1 = poly[k], poly[(k + 1) % 3]
                if p0[2] >= near:
                    out.append(p0)
                if (p0[2] >= near) != (p1[2] >= near):
                    t = (near - p0[2]) / (p1[2] - p0[2])
                    out.append(p0 + (p1 - p0) * t)
            poly = out
        col = np.array(group_color(names[ti]), np.float32) * (0.50 + 0.50 * max(0.0, float(n @ sun)))
        dist = float(np.mean([v[2] for v in poly]))
        fog = min(1.0, dist / fog_dist)
        col = col * (1 - fog) + 215 * fog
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
            if o.get("material") == "paver_bank":
                col = (156, 152, 148)
            elif o["type"] == "deck":
                col = (150, 140, 132)
            else:
                col = (110, 178, 96)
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
    d.text((8, 8), "Skatepark Silberhoehe AAA - Sunken Basin (1.00m / South 1.40m). N=up. Orange=grind edges. Red=railings.", fill=(0, 0, 0))
    img.save(path)


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)
    if "--skip-textures" not in sys.argv:
        import generate_textures
        generate_textures.generate_all(os.path.join(out, "textures"))

    mesh, splines = build_park(L)
    mesh.smooth_curved_normals(angle_deg=38.0)

    # Strict watertight convex solid check for every obstacle & pad
    bad = []
    for name, start, count in mesh.groups:
        if name.startswith(("obst_", "pad_")) and not name.endswith("_metal"):
            vol = signed_volume(mesh, start, count)
            if vol <= 0:
                bad.append((name, vol))
    if bad:
        raise SystemExit(f"Inside-out solids: {bad}")

    render_blueprint(L, os.path.join(out, "silberhoehe_blueprint.png"))
    render_view(mesh, (9.0, 1.5, 6.0), (-4.0, 0.6, -8.0), os.path.join(out, "preview_towards_southwest.png"),
                title="Towards SW: spine, concrete cheek, hubba steel angles, bank-top-bank")
    render_view(mesh, (5.5, 1.3, 4.0), (5.5, 1.0, 17.0), os.path.join(out, "preview_towards_north_pool.png"),
                title="Towards N into three-quarter pool + yellow-orange & blue-yellow schools")
    render_view(mesh, (6.0, 2.2, 2.0), (4.5, 1.6, -18.0), os.path.join(out, "preview_towards_south.png"),
                title="From spine towards S: green quarter, paver banks, railing, hoop, HOTEL Hochhaus")
    render_view(mesh, (-11.0, 2.7, -4.2), (14.0, 0.4, -2.0), os.path.join(out, "preview_towards_east.png"),
                title="From south protruding bank towards east")
    render_view(mesh, (32.0, 22.0, -32.0), (0.0, 0.0, 0.0), os.path.join(out, "preview_overview.png"),
                fov_deg=55.0, title="Overview from SE (sunken basin + raised south terrace)")

    # Apply uniform map_scale to exported geometry, UVs (preserving meter scale on tiling park mats,
    # while keeping 0..1 architectural facade & sign UVs untouched!), splines & spawn
    s = float(L.get("map_scale", 1.0))
    if abs(s - 1.0) > 1e-9:
        # Track vertices belonging to architectural facades & hotel_sign so their 0..1 / floor-aligned UVs do NOT get stretched by map_scale!
        keep_uv_verts = set()
        for gname, start, count in mesh.groups:
            gl = gname.lower()
            if (gl.endswith("_walls") or "hotel_sign" in gl or "basketball_backboard" in gl):
                for vi in mesh.indices[start:start + count]:
                    keep_uv_verts.add(vi)
        mesh.positions = [(x * s, y * s, z * s) for x, y, z in mesh.positions]
        mesh.uvs = [uv if vi in keep_uv_verts else (uv[0] * s, uv[1] * s) for vi, uv in enumerate(mesh.uvs)]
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
    mats = {name: ((*[c / 255 for c in group_color(name)], 1.0), 0.85 if "metal" in name else 0.0, 0.35 if "metal" in name else 0.65)
            for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "silberhoehe_skatepark.glb"), group_materials=mats)

    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump({"map_scale": s, "spawn_point": spawn_scaled, "grind_splines": splines}, fh, indent=1)

    foliage_data = build_foliage_placements(L, s)
    with open(os.path.join(out, "foliage_placements.json"), "w", encoding="utf-8") as fh:
        json.dump(foliage_data, fh, indent=1)

    print(f"[Silberhoehe] Exported {len(foliage_data['trees'])} autumn trees + {len(foliage_data['shrubs'])} AAA Blender shrubs -> foliage_placements.json")
    print(f"[Silberhoehe] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, "
          f"{len(splines)} grind splines, {sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}")


if __name__ == "__main__":
    main()
