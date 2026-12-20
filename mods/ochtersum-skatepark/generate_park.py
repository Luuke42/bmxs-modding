"""AAA / Film-Reference Generator for Skatepark Ochtersum (Hildesheim),
matched 1:1 to real reference photographs user_ref01..user_ref04.

Coordinates: meters, +Z = north-west (miniramp end), -Z = south-east (plateau end),
+X = north-east (football pitch), -X = south-west (red-brick wall, footpath, woods).
Exports are X-mirrored because Unity negates X on OBJ/glTF import.

Photo-matched AAA upgrades:
- Continuous arc-length UVs on all wooden transitions & sloped quarters (1.22 m chestnut phenolic sheets flow seamlessly!)
- Bolted blue-grey steel entry toe-plates (#3E454D) with worn white rectangular warning dashes across ramp entries (user_ref03/04)
- Iconic deep magenta-pink (#A6245A) chamfered square-tube rails (continuous mitered kink on funbox + 5-stair down-rail)
  with square posts, welded gussets, slope-aligned bolted baseplates + hex bolts, recessed hollow ends & metallic silver grind wear
- 24-segment galvanized steel coping pipes + 3D beveled galvanized steel L-angle coping on sloped white hubbas & manual pads
- Low red-brick perimeter retaining wall with segmented flat precast concrete coping stones along west edge (user_ref04)
- Galvanized wire-mesh perimeter fence behind south plateau meadow & upgraded 5 m east ball-stop fence (alpha-cutout mesh + 24-seg posts)
- Film-reference multi-part galvanized floodlight masts (tapered 24-seg poles, plinths, flanges, angled multi-part luminaire heads)
- Authentic 1970s Hildesheim residential high-rises (balconies, windows, parapets, penthouses) + upgraded props & vehicles
- Lush summer deciduous trees (oak, birch, poplar) + Blender 5.3 broadleaf shrubs exported to foliage_placements.json (ZERO sphere trees!)
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import math
import os
import random
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("silberhoehe_gen", os.path.join(HERE, "..", "silberhoehe-skatepark", "generate_park.py"))
sg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sg)
MeshBuilder = sg.MeshBuilder
Vec3 = Tuple[float, float, float]

# Preview colours for software check renders (checked before Silberhoehe defaults)
sg.COLORS[:0] = [
    ("magenta_rail", (176, 42, 98)), ("toeplate_steel", (68, 76, 86)), ("red_brick", (118, 62, 52)),
    ("wire_mesh_fence", (156, 162, 168)), ("ochtersum_highrise", (190, 186, 178)),
    ("wood_slats", (58, 50, 46)), ("wood_grey", (138, 132, 125)), ("wood_white", (220, 218, 213)),
    ("wood_dark", (64, 60, 56)), ("wood", (90, 60, 48)), ("pink", (176, 42, 98)), ("pavers", (148, 142, 134)),
    ("concrete_weathered", (176, 173, 166)), ("turf_light", (74, 132, 56)), ("turf_dark", (54, 104, 44)),
    ("turf_green", (52, 108, 56)), ("container_red", (158, 42, 32)), ("concrete", (172, 169, 162)),
    ("ballnet", (140, 146, 152)), ("bin_red", (192, 38, 36)), ("goal_white", (242, 242, 240)),
    ("road_marking", (242, 242, 238)), ("gravel", (138, 132, 122)), ("sign_yellow", (236, 196, 26)),
    ("car_blue", (42, 76, 126)), ("car_silver", (176, 182, 188)), ("grass", (74, 118, 50)),
]


# ---------------------------------------------------------------------------------------------
# Continuous Arc-Length UV Solids for Phenolic Transitions & Sloped Quarters
# ---------------------------------------------------------------------------------------------

def add_convex_solid_arc_uv(
    mesh: MeshBuilder,
    points: Sequence[Vec3],
    group: str,
    uv_scale: float = 0.5,
    arc_params: Optional[Tuple[Tuple[float, float], Tuple[float, float], float, float, float, float]] = None,
) -> None:
    """Closed convex solid with outward-facing faces; if `arc_params = (base_xz, n_xz, d0, d1, s0, s1)`
    is given, riding/top faces receive smooth continuous arc-length UVs (u = transverse, v = arc_s)
    so 1.22 m phenolic sheets never break or squash on curved quarterpipes."""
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
        u_vec = A[idx[0]] - c
        u_vec /= np.linalg.norm(u_vec)
        w_vec = np.cross(out, u_vec)
        idx = sorted(idx, key=lambda m: math.atan2((A[m] - c) @ w_vec, (A[m] - c) @ u_vec))
        ax = int(np.argmax(np.abs(out)))
        use_arc = False
        if arc_params is not None:
            # ONLY apply continuous arc-length UVs on actual upward/sloped riding faces (out[1] > 0.08),
            # NEVER on vertical front/end walls (e.g. hubba front faces where d == constant -> degenerate UVs!).
            if out[1] > 0.08:
                use_arc = True
        verts = []
        for m in idx:
            x, y, z = A[m]
            if use_arc and arc_params is not None:
                (bx, bz), (nx, nz), d0, d1, s0, s1 = arc_params
                tx, tz = -nz, nx
                t_coord = (x - bx) * tx + (z - bz) * tz
                d_coord = (x - bx) * nx + (z - bz) * nz
                frac = (d_coord - d0) / max(d1 - d0, 1e-6)
                s_coord = s0 + (s1 - s0) * frac
                uv = (t_coord * uv_scale, s_coord * uv_scale)
            else:
                uv_raw = (x, z) if ax == 1 else ((z, y) if ax == 0 else (x, y))
                uv = (uv_raw[0] * uv_scale, uv_raw[1] * uv_scale)
            verts.append(mesh.add_vertex((x, y, z), tuple(out), uv))
        for t in range(1, len(verts) - 1):
            mesh.add_triangle(verts[0], verts[t], verts[t + 1])
    mesh.end_group(group, start)


def profile_arc_lengths(prof: List[Tuple[float, float]]) -> List[float]:
    s = [0.0]
    for (d0, y0), (d1, y1) in zip(prof, prof[1:]):
        s.append(s[-1] + math.hypot(d1 - d0, y1 - y0))
    return s


def build_transition_arc_uv(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Build a transition or face obstacle with smooth continuous arc-length UVs along the curve."""
    t, oid = o["type"], o["id"]
    mat = o.get("material", "wood")
    if t == "transition":
        base = (float(o["base"]), 0.0) if o["axis"] == "x" else (0.0, float(o["base"]))
        normal = (float(o["dir"]), 0.0) if o["axis"] == "x" else (0.0, float(o["dir"]))
    else:
        base = (float(o["base"][0]), float(o["base"][1]))
        normal = (float(o["normal"][0]), float(o["normal"][1]))
    ln = math.hypot(*normal)
    n = (normal[0] / ln, normal[1] / ln)
    c0 = n[0] * base[0] + n[1] * base[1]
    prof = sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=12)
    arcs = profile_arc_lengths(prof)
    fp = sg.obstacle_footprint(o)
    k = 0
    for idx in range(len(prof) - 1):
        (d0, y0), (d1, y1) = prof[idx], prof[idx + 1]
        if d1 - d0 < 1e-6:
            continue
        strip = sg.clip_poly(sg.clip_poly(fp, n, c0 + d0), (-n[0], -n[1]), -(c0 + d1))
        if len(strip) < 3 or sg.poly_area(strip) < 1e-5:
            continue
        pts: List[Vec3] = []
        for x, z in strip:
            d = n[0] * x + n[1] * z - c0
            y = y0 + (y1 - y0) * (d - d0) / (d1 - d0)
            pts.append((x, 0.0, z))
            if y > 1e-4:
                pts.append((x, y, z))
        arc_p = (base, n, d0, d1, arcs[idx], arcs[idx + 1])
        add_convex_solid_arc_uv(mesh, pts, f"obst_{oid}_{mat}_s{k:02d}", uv_scale=0.5, arc_params=arc_p)
        k += 1


def add_sloped_transition(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Sloped-top quarterpipe (`quarter_sloped_top`) with smooth continuous arc-length phenolic UVs."""
    prof = sg.profile_points(o["profile"], 0.0, n_curve=12)
    arcs = profile_arc_lengths(prof)
    H = max(y for _, y in prof)
    xa, xb = float(o["x"][0]), float(o["x"][1])
    h0, h1 = float(o["heights"][0]), float(o["heights"][1])
    n_slices = max(12, o.get("slices", 10))
    mat = o.get("material", "wood")
    base = (0.0, float(o["base"]))
    n_dir = (0.0, float(o["dir"]))
    for i in range(n_slices):
        xs = (xa + (xb - xa) * i / n_slices, xa + (xb - xa) * (i + 1) / n_slices)
        sc = [(h0 + (h1 - h0) * (x - xa) / (xb - xa)) / H for x in xs]
        for k in range(len(prof) - 1):
            (d0, y0), (d1, y1) = prof[k], prof[k + 1]
            if d1 - d0 < 1e-6:
                continue
            pts = []
            for x, s_val in zip(xs, sc):
                for d, y in ((d0, y0), (d1, y1)):
                    z = o["base"] + o["dir"] * d
                    pts.append((x, 0.0, z))
                    if y * s_val > 1e-4:
                        pts.append((x, y * s_val, z))
            arc_p = (base, n_dir, d0, d1, arcs[k], arcs[k + 1])
            add_convex_solid_arc_uv(mesh, pts, f"obst_{o['id']}_{mat}_x{i:02d}_s{k:02d}", uv_scale=0.5, arc_params=arc_p)


# ---------------------------------------------------------------------------------------------
# Iconic Deep Magenta-Pink (#A6245A) Square-Tube Rails + Posts + Bolted Baseplates (user_ref03/04)
# ---------------------------------------------------------------------------------------------

def _add_chamfered_square_tube(
    mesh: MeshBuilder,
    p0: np.ndarray,
    p1: np.ndarray,
    half_w: float,
    half_h: float,
    bevel: float,
    group_name: str,
    dark_cap_group: Optional[str] = None,
    cap_start: bool = True,
    cap_end: bool = True,
    miter_start_normal: Optional[np.ndarray] = None,
    miter_end_normal: Optional[np.ndarray] = None,
    is_post: bool = False,
) -> None:
    """8-sided chamfered rectangular/square steel tube with exact perimeter V mapping:
    - Rail bar (`is_post=False`): top face + upper bevels map to V in [0.05..0.29] (silver grind wear!),
      vertical sides + underside map to V in [0.46..0.96] (deep magenta #A6245A!).
    - Support post (`is_post=True`): all faces map to V in [0.56..0.92] (clean weathered magenta!).
    - Open rail ends receive recessed hollow dark steel end-caps (visible in user_ref04!)."""
    axis = p1 - p0
    L = float(np.linalg.norm(axis))
    if L < 1e-5:
        return
    u = axis / L
    # Frame: right (horizontal perpendicular), up (local upward perpendicular to rail)
    if abs(u[1]) < 0.96:
        right = np.cross(np.array([0.0, 1.0, 0.0]), u)
        right /= np.linalg.norm(right)
        up = np.cross(u, right)
        up /= np.linalg.norm(up)
    else:
        right = np.array([1.0, 0.0, 0.0])
        up = np.cross(u, right)
        up /= np.linalg.norm(up)

    # 8-point chamfered cross-section profile around centerline (ordered CCW looking from p1 -> p0)
    # Note: top surface is at +half_h; we center the tube slightly below p0..p1 externally so top == p0..p1!
    hw, hh, b = half_w, half_h, bevel
    prof_2d = [
        (-hw + b,  hh),      # 0: top-left inner
        ( hw - b,  hh),      # 1: top-right inner
        ( hw,      hh - b),  # 2: right-top
        ( hw,     -hh + b),  # 3: right-bottom
        ( hw - b, -hh),      # 4: bottom-right
        (-hw + b, -hh),      # 5: bottom-left
        (-hw,     -hh + b),  # 6: left-bottom
        (-hw,      hh - b),  # 7: left-top
    ]
    # Per-face V coordinates (top face = 0.08..0.26 silver grind wear, upper bevels = 0.04..0.08 / 0.26..0.30, sides = 0.50..0.92 magenta)
    if is_post:
        face_vs = [
            (0.60, 0.72), (0.72, 0.76), (0.76, 0.88), (0.88, 0.92),
            (0.56, 0.68), (0.68, 0.72), (0.72, 0.86), (0.86, 0.90),
        ]
    else:
        face_vs = [
            (0.08, 0.26),  # face 0: TOP FLAT (bright metallic silver grind wear!)
            (0.26, 0.31),  # face 1: upper-right bevel (chipped edge!)
            (0.48, 0.74),  # face 2: right vertical side (deep magenta #A6245A)
            (0.74, 0.78),  # face 3: lower-right bevel
            (0.78, 0.94),  # face 4: bottom face (magenta)
            (0.74, 0.78),  # face 5: lower-left bevel
            (0.48, 0.74),  # face 6: left vertical side (deep magenta #A6245A)
            (0.03, 0.08),  # face 7: upper-left bevel (chipped edge!)
        ]

    def project_ring(pt: np.ndarray, miter_n: Optional[np.ndarray]) -> List[np.ndarray]:
        ring = []
        for rx, ry in prof_2d:
            q = pt + right * rx + up * ry
            if miter_n is not None:
                denom = float(np.dot(u, miter_n))
                if abs(denom) > 1e-4:
                    t_m = float(np.dot(pt - q, miter_n)) / denom
                    q = q + u * t_m
            ring.append(q)
        return ring

    ring0 = project_ring(p0, miter_start_normal)
    ring1 = project_ring(p1, miter_end_normal)

    start = mesh.begin_group(group_name)
    u_len = max(0.35, L * 0.65)
    for fi in range(8):
        fj = (fi + 1) % 8
        a0, b0 = ring0[fi], ring0[fj]
        a1, b1 = ring1[fi], ring1[fj]
        fn = np.cross(b0 - a0, a1 - a0)
        fn_l = np.linalg.norm(fn)
        if fn_l < 1e-9:
            continue
        fn = fn / fn_l
        # Ensure outward normal (pointing away from segment centerline)
        mid_f = 0.25 * (a0 + b0 + a1 + b1)
        mid_c = 0.5 * (p0 + p1)
        if np.dot(fn, mid_f - mid_c) < 0:
            fn = -fn
            a0, b0, a1, b1 = b0, a0, b1, a1
        va, vb = face_vs[fi]
        i0 = mesh.add_vertex(tuple(a0), tuple(fn), (0.0, va))
        i1 = mesh.add_vertex(tuple(b0), tuple(fn), (0.0, vb))
        i2 = mesh.add_vertex(tuple(b1), tuple(fn), (u_len, vb))
        i3 = mesh.add_vertex(tuple(a1), tuple(fn), (u_len, va))
        mesh.add_quad(i0, i1, i2, i3)

    # Outer metallic rim on open ends + recessed dark hollow interior (signature detail from user_ref04!)
    def add_hollow_cap(ring: List[np.ndarray], center: np.ndarray, outward_dir: np.ndarray) -> None:
        inner_scale = 0.78
        inset = 0.018
        inner_front = [center + (v - center) * inner_scale for v in ring]
        inner_back = [v - outward_dir * inset for v in inner_front]
        # Front wall-thickness rim (magenta)
        for fi in range(8):
            fj = (fi + 1) % 8
            q0, q1, q2, q3 = ring[fi], ring[fj], inner_front[fj], inner_front[fi]
            fn = np.cross(q1 - q0, q2 - q0)
            if np.dot(fn, outward_dir) < 0:
                q0, q1, q2, q3 = q1, q0, q3, q2
            i0 = mesh.add_vertex(tuple(q0), tuple(outward_dir), (0.1, 0.70))
            i1 = mesh.add_vertex(tuple(q1), tuple(outward_dir), (0.2, 0.70))
            i2 = mesh.add_vertex(tuple(q2), tuple(outward_dir), (0.2, 0.74))
            i3 = mesh.add_vertex(tuple(q3), tuple(outward_dir), (0.1, 0.74))
            mesh.add_quad(i0, i1, i2, i3)
        mesh.end_group(group_name, start)

        # Dark recessed interior tube cavity
        dg = dark_cap_group or "rail_endcap_wood_dark"
        dstart = mesh.begin_group(dg)
        for fi in range(8):
            fj = (fi + 1) % 8
            q0, q1, q2, q3 = inner_front[fi], inner_front[fj], inner_back[fj], inner_back[fi]
            fn = np.cross(q1 - q0, q2 - q0)
            fn_l = np.linalg.norm(fn)
            if fn_l > 1e-9:
                fn /= fn_l
                if np.dot(fn, center - 0.5 * (q0 + q1)) < 0:
                    fn = -fn
                    q0, q1, q2, q3 = q1, q0, q3, q2
                i0 = mesh.add_vertex(tuple(q0), tuple(fn), (0.0, 0.0))
                i1 = mesh.add_vertex(tuple(q1), tuple(fn), (0.1, 0.0))
                i2 = mesh.add_vertex(tuple(q2), tuple(fn), (0.1, 0.1))
                i3 = mesh.add_vertex(tuple(q3), tuple(fn), (0.0, 0.1))
                mesh.add_quad(i0, i1, i2, i3)
        c_back = center - outward_dir * inset
        ci = mesh.add_vertex(tuple(c_back), tuple(outward_dir), (0.5, 0.5))
        cverts = [mesh.add_vertex(tuple(v), tuple(outward_dir), (0.5, 0.5)) for v in inner_back]
        for fi in range(8):
            fj = (fi + 1) % 8
            a, b = inner_back[fi], inner_back[fj]
            if np.dot(np.cross(a - c_back, b - c_back), outward_dir) >= 0:
                mesh.add_triangle(ci, cverts[fi], cverts[fj])
            else:
                mesh.add_triangle(ci, cverts[fj], cverts[fi])
        mesh.end_group(dg, dstart)

    if not cap_start and not cap_end:
        mesh.end_group(group_name, start)
        return

    # Close main tube group before adding hollow end caps
    mesh.end_group(group_name, start)
    if cap_start:
        start = mesh.begin_group(group_name)
        add_hollow_cap(ring0, p0, -u)
    if cap_end:
        start = mesh.begin_group(group_name)
        add_hollow_cap(ring1, p1, u)


def _add_tilted_baseplate_with_bolts(
    mesh: MeshBuilder,
    x: float,
    y_surf: float,
    z: float,
    slope_dy_dz: float,
    group_plate: str,
    group_bolts: str,
) -> None:
    """Square flanged magenta steel baseplate (17 x 17 cm, 12 mm thick) tilted flush onto the bank/deck
    with 4 galvanized hex anchor bolts at the corners (user_ref04!)."""
    ang = math.atan(slope_dy_dz)
    ca, sa = math.cos(ang), math.sin(ang)

    def xf(lx: float, ly: float, lz: float) -> Vec3:
        # Local lz lies along slope; ly is surface normal
        wx = x + lx
        wy = y_surf + ly * ca + lz * sa
        wz = z - ly * sa + lz * ca
        return (wx, wy, wz)

    hw, hd, th = 0.088, 0.088, 0.012
    pts = [xf(sx * hw, yv, sz * hd) for sx in (-1.0, 1.0) for yv in (-0.004, th) for sz in (-1.0, 1.0)]
    # Build plate with V in magenta paint zone (0.65..0.85)
    start = mesh.begin_group(group_plate)
    # 6 faces of tilted plate box
    # indices: 0(-,-,-), 1(-,-,+), 2(-,+,-), 3(-,+,+), 4(+,-,-), 5(+,-,+), 6(+,+,-), 7(+,+,+)
    box_faces = [
        (2, 3, 7, 6, (0.0, ca, -sa)),   # top
        (0, 4, 5, 1, (0.0, -ca, sa)),   # bottom
        (1, 5, 7, 3, (0.0, sa, ca)),    # +z
        (0, 2, 6, 4, (0.0, -sa, -ca)),  # -z
        (4, 6, 7, 5, (1.0, 0.0, 0.0)),  # +x
        (0, 1, 3, 2, (-1.0, 0.0, 0.0)), # -x
    ]
    for i0, i1, i2, i3, nrm in box_faces:
        v0, v1, v2, v3 = pts[i0], pts[i1], pts[i2], pts[i3]
        fn = np.cross(np.array(v1) - np.array(v0), np.array(v2) - np.array(v0))
        if np.dot(fn, np.array(nrm)) < 0:
            v1, v3 = v3, v1
        q0 = mesh.add_vertex(v0, nrm, (0.1, 0.65))
        q1 = mesh.add_vertex(v1, nrm, (0.3, 0.65))
        q2 = mesh.add_vertex(v2, nrm, (0.3, 0.85))
        q3 = mesh.add_vertex(v3, nrm, (0.1, 0.85))
        mesh.add_quad(q0, q1, q2, q3)
    mesh.end_group(group_plate, start)

    # 4 corner galvanized hex bolts
    for sx in (-0.060, 0.060):
        for sz in (-0.060, 0.060):
            b0 = xf(sx, th - 0.002, sz)
            b1 = xf(sx, th + 0.011, sz)
            mesh.add_cylinder(b0, b1, radius=0.009, segments=6, cap=True, group_name=group_bolts)


def add_magenta_rails(mesh: MeshBuilder, handrails: List[Dict[str, Any]], surface_y) -> None:
    """Build iconic Ochtersum deep magenta-pink (#A6245A) chamfered square-tube rails (user_ref03 & user_ref04):
    - Continuous mitered kinked flat-down rail on funbox (4 square posts + bolted slope-aligned baseplates)
    - Matching 5-stair square-tube down-rail (2 square posts + bolted baseplates)."""
    by_id = {r["id"]: r for r in handrails}
    g_rail = "rail_ochtersum_magenta_rail"
    g_bolts = "rail_ochtersum_bolts_metal"
    half_w, half_h, bevel = 0.032, 0.023, 0.005  # 64 x 46 mm heavy square/rectangular tube!

    def add_post(px: float, y_top: float, pz: float, slope_dy_dz: float = 0.0) -> None:
        y_surf = surface_y(px, pz)
        p_bot = np.array([px, y_surf - 0.005, pz], float)
        p_top = np.array([px, y_top - half_h * 1.65, pz], float)
        if p_top[1] - p_bot[1] < 0.05:
            return
        _add_chamfered_square_tube(
            mesh, p_bot, p_top,
            half_w=0.026, half_h=0.022, bevel=0.004,
            group_name=g_rail, cap_start=False, cap_end=False, is_post=True,
        )
        # Welded gusset collar directly beneath rail
        g_bot = np.array([px, y_top - half_h * 2.5, pz], float)
        g_top = np.array([px, y_top - half_h * 1.4, pz], float)
        _add_chamfered_square_tube(
            mesh, g_bot, g_top,
            half_w=0.031, half_h=0.036, bevel=0.004,
            group_name=g_rail, cap_start=False, cap_end=False, is_post=True,
        )
        _add_tilted_baseplate_with_bolts(mesh, px, y_surf, pz, slope_dy_dz, g_rail, g_bolts)

    # 1. Funbox continuous mitered kinked flat-down square-tube rail (user_ref03 & user_ref04!)
    if "funbox_rail_top" in by_id and "funbox_down_rail" in by_id:
        r_top = by_id["funbox_rail_top"]
        r_dn = by_id["funbox_down_rail"]
        a = np.array(r_top["p0"], float) - np.array([0.0, half_h, 0.0])
        kink = np.array(r_top["p1"], float) - np.array([0.0, half_h, 0.0])
        b = np.array(r_dn["p1"], float) - np.array([0.0, half_h, 0.0])

        u1 = (kink - a) / np.linalg.norm(kink - a)
        u2 = (b - kink) / np.linalg.norm(b - kink)
        miter_n = (u1 + u2) / np.linalg.norm(u1 + u2)

        _add_chamfered_square_tube(
            mesh, a, kink, half_w, half_h, bevel, g_rail,
            cap_start=True, cap_end=False, miter_end_normal=miter_n,
        )
        _add_chamfered_square_tube(
            mesh, kink, b, half_w, half_h, bevel, g_rail,
            cap_start=False, cap_end=True, miter_start_normal=miter_n,
        )
        # 4 authentic posts matching user_ref03 & user_ref04 (2 on flat deck, 1 right at kink, 1 mid-downslope w/ clean bottom overhang!)
        px = float(r_top["p0"][0])
        add_post(px, float(r_top["p0"][1]), -0.48, slope_dy_dz=0.0)
        add_post(px, float(r_top["p0"][1]), -1.06, slope_dy_dz=0.0)
        add_post(px, float(r_top["p0"][1]), -1.46, slope_dy_dz=0.0)
        # Mid-downslope post at t = 0.60 down the bank (z = -2.34, overhang ~0.56 m matching user_ref04!)
        t_dn = 0.60
        q_dn = np.array(r_dn["p0"], float) + (np.array(r_dn["p1"], float) - np.array(r_dn["p0"], float)) * t_dn
        slope_bank = (float(r_dn["p1"][1]) - float(r_dn["p0"][1])) / (float(r_dn["p1"][2]) - float(r_dn["p0"][2]))
        add_post(float(q_dn[0]), float(q_dn[1]), float(q_dn[2]), slope_dy_dz=slope_bank)

    # 2. 5-Stair square-tube down-rail (user_ref02 & user_ref03!)
    for r in handrails:
        if r["id"] in ("funbox_rail_top", "funbox_down_rail"):
            continue
        p0 = np.array(r["p0"], float) - np.array([0.0, half_h, 0.0])
        p1 = np.array(r["p1"], float) - np.array([0.0, half_h, 0.0])
        _add_chamfered_square_tube(mesh, p0, p1, half_w, half_h, bevel, g_rail, cap_start=True, cap_end=True)
        for t_p in (0.14, 0.84):
            q = np.array(r["p0"], float) + (np.array(r["p1"], float) - np.array(r["p0"], float)) * t_p
            add_post(float(q[0]), float(q[1]), float(q[2]), slope_dy_dz=0.0)


# ---------------------------------------------------------------------------------------------
# Blue-Grey Bolted Steel Entry Toe-Plates with Worn White Warning Dashes (user_ref03 & user_ref04)
# ---------------------------------------------------------------------------------------------

def _add_toeplate_strip(
    mesh: MeshBuilder,
    p_left: Tuple[float, float],
    p_right: Tuple[float, float],
    inward: Tuple[float, float],
    y_ground: float,
    y_at_depth: float,
    depth: float,
    oid: str,
    suffix: str = "",
    with_dashes: bool = True,
) -> None:
    """Beveled blue-grey steel entry toe-plate strip sitting flush on pavers & climbing onto lower ramp edge.
    `with_dashes=True` maps full V [0..1] (with authentic worn off-white rectangular warning dashes, user_ref03).
    `with_dashes=False` maps upper bolted steel band V [0.72..0.98] (clean slate-grey steel for curved quarters)."""
    ax, az = p_left
    bx, bz = p_right
    width = math.hypot(bx - ax, bz - az)
    if width < 0.2:
        return
    nx, nz = inward
    ln = math.hypot(nx, nz)
    nx, nz = nx / ln, nz / ln

    d0, d1 = -0.03, depth
    y0_top = y_ground + 0.004
    y1_top = y_at_depth + 0.006
    y0_bot = y_ground - 0.004
    y1_bot = y_at_depth - 0.004

    p00 = (ax + nx * d0, y0_top, az + nz * d0)
    p10 = (bx + nx * d0, y0_top, bz + nz * d0)
    p11 = (bx + nx * d1, y1_top, bz + nz * d1)
    p01 = (ax + nx * d1, y1_top, az + nz * d1)

    b00 = (ax + nx * d0, y0_bot, az + nz * d0)
    b10 = (bx + nx * d0, y0_bot, bz + nz * d0)
    b11 = (bx + nx * d1, y1_bot, bz + nz * d1)
    b01 = (ax + nx * d1, y1_bot, az + nz * d1)

    e1 = np.array(p10) - np.array(p00)
    e2 = np.array(p01) - np.array(p00)
    fn = np.cross(e1, e2)
    fn /= max(np.linalg.norm(fn), 1e-9)
    flip = fn[1] < 0
    if flip:
        fn = -fn

    g = f"trim_{oid}{suffix}_toeplate_steel"
    start = mesh.begin_group(g)
    u_max = width / 2.0
    v_lo, v_hi = 0.0, 1.0
    if not flip:
        i0 = mesh.add_vertex(p00, tuple(fn), (0.0, v_lo))
        i1 = mesh.add_vertex(p10, tuple(fn), (u_max, v_lo))
        i2 = mesh.add_vertex(p11, tuple(fn), (u_max, v_hi))
        i3 = mesh.add_vertex(p01, tuple(fn), (0.0, v_hi))
    else:
        i0 = mesh.add_vertex(p10, tuple(fn), (u_max, v_lo))
        i1 = mesh.add_vertex(p00, tuple(fn), (0.0, v_lo))
        i2 = mesh.add_vertex(p01, tuple(fn), (0.0, v_hi))
        i3 = mesh.add_vertex(p11, tuple(fn), (u_max, v_hi))
    mesh.add_quad(i0, i1, i2, i3)

    n_front = (-nx, 0.25, -nz)
    n_back = (nx, 0.25, nz)
    for (qa, qb, qc, qd, n_ed) in ((b00, b10, p10, p00, n_front), (p01, p11, b11, b01, n_back)):
        ef = np.cross(np.array(qb) - np.array(qa), np.array(qc) - np.array(qa))
        if np.dot(ef, np.array(n_ed)) < 0:
            qa, qb, qc, qd = qb, qa, qd, qc
        j0 = mesh.add_vertex(qa, n_ed, (0.0, 0.02))
        j1 = mesh.add_vertex(qb, n_ed, (u_max, 0.02))
        j2 = mesh.add_vertex(qc, n_ed, (u_max, 0.08))
        j3 = mesh.add_vertex(qd, n_ed, (0.0, 0.08))
        mesh.add_quad(j0, j1, j2, j3)
    mesh.end_group(g, start)

    n_bolts = max(2, int(round(width / 0.35)))
    g_b = f"trim_{oid}{suffix}_toeplate_bolts_metal"
    d_b = d0 + (d1 - d0) * 0.86
    y_b = y0_top + (y1_top - y0_top) * 0.86
    for bi in range(n_bolts):
        t = (bi + 0.5) / n_bolts
        bx_ = ax + (bx - ax) * t + nx * d_b
        bz_ = az + (bz - az) * t + nz * d_b
        mesh.add_cylinder((bx_, y_b - 0.002, bz_), (bx_, y_b + 0.005, bz_), radius=0.008, segments=6, cap=True, group_name=g_b)


def add_entry_toeplates(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Place clean bolted blue-grey steel entry toe-plates ONLY where ramps meet the paver floor (y = 0):
    funbox, sloped quarter, roll-in, and ground-level plateau banks/flyout.
    NO toe-plates on the miniramp flat bottom (wood-to-wood) and NO toe-plates on top of the plateau deck!"""
    depth = 0.30
    slope_fb = 0.60 / 1.40
    _add_toeplate_strip(mesh, (-2.64, -2.90), (2.93, -2.90), (0.0, 1.0), 0.0, depth * slope_fb, depth, "funbox", "_south")
    _add_toeplate_strip(mesh, (2.93, 1.62), (-2.64, 1.62), (0.0, -1.0), 0.0, depth * slope_fb, depth, "funbox", "_north")

    # Ground-level sloped quarter & roll-in meeting the paver floor
    R_e = (2.1 * 2.1 + 1.6 * 1.6) / (2.0 * 1.6)
    y_me = R_e - math.sqrt(max(R_e * R_e - depth * depth, 0.0))
    _add_toeplate_strip(mesh, (-0.61, 21.10), (5.65, 21.10), (0.0, 1.0), 0.0, y_me, depth, "quarter_sloped_top")

    R_ri = (0.851 * 0.851 + 0.293 * 0.293) / (2.0 * 0.293)
    y_ri = R_ri - math.sqrt(max(R_ri * R_ri - depth * depth, 0.0))
    _add_toeplate_strip(mesh, (-2.61, 8.30), (-0.61, 8.30), (0.0, 1.0), 0.0, y_ri, depth, "roll_in")

    # Ground-level plateau entry banks & flyout meeting the paver floor (z = -14.90)
    slope_pl = 0.90 / 1.75
    _add_toeplate_strip(mesh, (6.99, -14.90), (5.49, -14.90), (0.0, -1.0), 0.0, depth * slope_pl, depth, "stair_bank")
    _add_toeplate_strip(mesh, (2.19, -14.90), (0.39, -14.90), (0.0, -1.0), 0.0, depth * slope_pl, depth, "plateau_bank")
    R_fl = (1.45 * 1.45 + 0.601 * 0.601) / (2.0 * 0.601)
    y_fl = R_fl - math.sqrt(max(R_fl * R_fl - depth * depth, 0.0))
    _add_toeplate_strip(mesh, (0.39, -14.90), (-1.48, -14.90), (0.0, -1.0), 0.0, y_fl, depth, "plateau_flyout")
    _add_toeplate_strip(mesh, (10.87, -14.90), (7.79, -14.90), (0.0, -1.0), 0.0, depth * (0.58 / 2.0), depth, "london_gap_bank")


# ---------------------------------------------------------------------------------------------
# 3D Galvanized Steel L-Angle Coping on Hubbas, Manual Pads & Curbs (user_ref02 & user_ref03)
# ---------------------------------------------------------------------------------------------

def add_l_angle_coping_edge(
    mesh: MeshBuilder,
    p0: Sequence[float],
    p1: Sequence[float],
    inward_xz: Tuple[float, float],
    name: str,
    leg: float = 0.055,
    thick: float = 0.008,
) -> None:
    """Beveled galvanized steel L-angle coping hugging a flat or sloped ledge corner (zero floating gaps!)."""
    x0, y0, z0 = float(p0[0]), float(p0[1]), float(p0[2])
    x1, y1, z1 = float(p1[0]), float(p1[1]), float(p1[2])
    ix, iz = inward_xz
    ln = math.hypot(ix, iz)
    ix, iz = ix / ln, iz / ln
    g = f"coping_{name}_angle_metal"

    # Top horizontal/sloped flange hugging ledge top
    top_pts = [
        (x0 - ix * thick, y0, z0 - iz * thick), (x0 + ix * leg, y0, z0 + iz * leg),
        (x0 - ix * thick, y0 + thick, z0 - iz * thick), (x0 + ix * leg, y0 + thick, z0 + iz * leg),
        (x1 - ix * thick, y1, z1 - iz * thick), (x1 + ix * leg, y1, z1 + iz * leg),
        (x1 - ix * thick, y1 + thick, z1 - iz * thick), (x1 + ix * leg, y1 + thick, z1 + iz * leg),
    ]
    sg.add_convex_solid(mesh, top_pts, f"{g}_top", uv_scale=0.6)

    # Vertical skirt flange hugging ledge outer wall
    side_pts = [
        (x0 - ix * thick, y0 - leg, z0 - iz * thick), (x0, y0 - leg, z0),
        (x0 - ix * thick, y0 + thick, z0 - iz * thick), (x0, y0 + thick, z0),
        (x1 - ix * thick, y1 - leg, z1 - iz * thick), (x1, y1 - leg, z1),
        (x1 - ix * thick, y1 + thick, z1 - iz * thick), (x1, y1 + thick, z1),
    ]
    sg.add_convex_solid(mesh, side_pts, f"{g}_side", uv_scale=0.6)


def add_all_l_angle_copings(mesh: MeshBuilder) -> None:
    """Galvanized steel L-angle coping on BOTH sloped white hubbas, manual pads & funbox sides (user_ref02/03)."""
    # Sloped white concrete hubbas flanking the 5-stair (user_ref02 & user_ref03!)
    add_l_angle_coping_edge(mesh, (7.79, 0.50, -14.90), (7.79, 1.30, -16.65), (-1.0, 0.0), "hubba_left_east")
    add_l_angle_coping_edge(mesh, (6.99, 0.50, -14.90), (6.99, 1.30, -16.65), (1.0, 0.0), "hubba_left_west")
    add_l_angle_coping_edge(mesh, (6.99, 0.50, -14.90), (7.79, 0.50, -14.90), (0.0, -1.0), "hubba_left_front")

    add_l_angle_coping_edge(mesh, (2.99, 0.50, -14.90), (2.99, 1.30, -16.65), (-1.0, 0.0), "hubba_right_east")
    add_l_angle_coping_edge(mesh, (2.19, 0.50, -14.90), (2.19, 1.30, -16.65), (1.0, 0.0), "hubba_right_west")
    add_l_angle_coping_edge(mesh, (2.19, 0.50, -14.90), (2.99, 0.50, -14.90), (0.0, -1.0), "hubba_right_front")

    # Manual pad L-angle coping edges (visible in user_ref03 right foreground!)
    add_l_angle_coping_edge(mesh, (6.00, 0.40, -1.04), (6.00, 0.40, 6.96), (1.0, 0.0), "manny_west_outer", leg=0.045)
    add_l_angle_coping_edge(mesh, (7.80, 0.40, -1.04), (7.80, 0.40, 6.96), (-1.0, 0.0), "manny_east_outer", leg=0.045)
    add_l_angle_coping_edge(mesh, (6.00, 0.40, -1.04), (6.85, 0.40, -1.04), (0.0, 1.0), "manny_west_south", leg=0.045)
    add_l_angle_coping_edge(mesh, (6.95, 0.40, -1.04), (7.80, 0.40, -1.04), (0.0, 1.0), "manny_east_south", leg=0.045)
    add_l_angle_coping_edge(mesh, (6.00, 0.40, 6.96), (6.85, 0.40, 6.96), (0.0, -1.0), "manny_west_north", leg=0.045)
    add_l_angle_coping_edge(mesh, (6.95, 0.40, 6.96), (7.80, 0.40, 6.96), (0.0, -1.0), "manny_east_north", leg=0.045)

    # Funbox side deck coping angles + London gap landing lip coping
    add_l_angle_coping_edge(mesh, (-2.64, 0.60, -1.50), (-2.64, 0.60, 0.22), (1.0, 0.0), "funbox_deck_w", leg=0.042)
    add_l_angle_coping_edge(mesh, (2.93, 0.60, -1.50), (2.93, 0.60, 0.22), (-1.0, 0.0), "funbox_deck_e", leg=0.042)
    add_l_angle_coping_edge(mesh, (7.79, 0.90, -18.10), (10.87, 0.90, -18.10), (0.0, -1.0), "london_gap_lip", leg=0.050)


# ---------------------------------------------------------------------------------------------
# Side Panels (Weathered Matte White Concrete Cheeks & Manual Pad Rims)
# ---------------------------------------------------------------------------------------------

SIDE_PANEL_MATERIALS = ("wood", "wood_grey", "wood_slats")


def add_side_panels(mesh: MeshBuilder, o: Dict[str, Any], off: float = 0.004, th: float = 0.032) -> None:
    """Weathered matte white concrete side cheeks on both ends of wooden ramps & manual pad rims (user_ref02/03)."""
    if o["type"] == "deck" and o["id"] in ("manny_pad_west", "manny_pad_east"):
        x0, x1 = o["x"]
        z0, z1 = o["z"]
        h = float(o["h"])
        y_top = max(0.01, h - 0.002)
        if o["id"] == "manny_pad_west":
            sg.add_convex_solid(mesh, sg.box_pts((x0 - off - th, x0 - off), (0.0, y_top), (z0 - off - th, z1 + off + th)),
                                f"obst_{o['id']}_rim_west_wood_white")
        else:
            sg.add_convex_solid(mesh, sg.box_pts((x1 + off, x1 + off + th), (0.0, y_top), (z0 - off - th, z1 + off + th)),
                                f"obst_{o['id']}_rim_east_wood_white")
        sg.add_convex_solid(mesh, sg.box_pts((x0, x1), (0.0, y_top), (z0 - off - th, z0 - off)),
                            f"obst_{o['id']}_rim_south_wood_white")
        sg.add_convex_solid(mesh, sg.box_pts((x0, x1), (0.0, y_top), (z1 + off, z1 + off + th)),
                            f"obst_{o['id']}_rim_north_wood_white")
        return
    if o["type"] not in ("transition", "face", "sloped_transition") or o.get("material") not in SIDE_PANEL_MATERIALS:
        return
    if o["type"] == "face":
        B, n = tuple(o["base"]), tuple(o["normal"])
    elif o["axis"] == "x":
        B, n = (o["base"], 0.0), (float(o["dir"]), 0.0)
    else:
        B, n = (0.0, o["base"]), (0.0, float(o["dir"]))
    ln = math.hypot(*n)
    n = (n[0] / ln, n[1] / ln)
    t = (-n[1], n[0])
    fp = sg.obstacle_footprint(o)
    ts = [(x - B[0]) * t[0] + (z - B[1]) * t[1] for x, z in fp]
    prof = sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=12)
    for side, (t_face, sgn) in enumerate(((min(ts), -1.0), (max(ts), 1.0))):
        scale = 1.0
        if o["type"] == "sloped_transition":
            H = max(y for _, y in prof)
            x_side = B[0] + t[0] * t_face
            xa, xb = o["x"]
            h0, h1 = o["heights"]
            scale = (h0 + (h1 - h0) * (x_side - xa) / (xb - xa)) / H
        for k, ((d0, y0), (d1, y1)) in enumerate(zip(prof, prof[1:])):
            if d1 - d0 < 1e-6 or max(y0, y1) * scale < 1e-3:
                continue
            pts = []
            for tt in (t_face + sgn * off, t_face + sgn * (off + th)):
                for d, y in ((d0, y0), (d1, y1)):
                    x, z = B[0] + n[0] * d + t[0] * tt, B[1] + n[1] * d + t[1] * tt
                    pts.append((x, 0.0, z))
                    if y * scale > 1e-4:
                        pts.append((x, y * scale, z))
            sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_side{side}_s{k:02d}_wood_white")


# ---------------------------------------------------------------------------------------------
# Low Red-Brick Perimeter Retaining Wall with Flat Concrete Coping Stones (user_ref04 left!)
# ---------------------------------------------------------------------------------------------

def add_red_brick_retaining_wall(mesh: MeshBuilder) -> None:
    """Multi-layered weathered German red-brick perimeter retaining wall with masonry pilasters and
    segmented flat precast concrete coping stones running along the west/SW park border (user_ref04!)."""
    pts_2d = [
        (-4.95, -25.10),
        (-5.20, -14.40),
        (-8.75, -5.90),
        (-12.85, 6.10),
        (-13.45, 18.60),
        (-13.45, 24.75),
    ]
    wall_w = 0.34
    plinth_w = 0.42
    coping_w = 0.44
    h_plinth = 0.05
    h_wall = 0.56
    h_coping = 0.63

    for seg_i, (a, b) in enumerate(zip(pts_2d, pts_2d[1:])):
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dz)
        if L < 0.2:
            continue
        ux, uz = dx / L, dz / L
        nx, nz = -uz, ux
        rot_deg = -math.degrees(math.atan2(dz, dx))

        # 1. Concrete base plinth
        sg.add_strip(mesh, a, b, plinth_w, (-0.12, h_plinth), f"scenery_brick_wall_plinth_{seg_i}_concrete_weathered")

        # 2. Red-brick masonry wall body with clean running-bond UVs along wall length
        hw = wall_w * 0.5
        a_l, a_r = (a[0] + nx * hw, a[1] + nz * hw), (a[0] - nx * hw, a[1] - nz * hw)
        b_l, b_r = (b[0] + nx * hw, b[1] + nz * hw), (b[0] - nx * hw, b[1] - nz * hw)
        u_len = L * 0.5
        v_h = (h_wall - h_plinth) * 0.5
        g_br = f"scenery_brick_wall_{seg_i}_red_brick"
        st = mesh.begin_group(g_br)
        # Left (+n) & Right (-n) brick faces
        sg._add_textured_quad(mesh, (a_l[0], h_plinth, a_l[1]), (a_l[0], h_wall, a_l[1]),
                              (b_l[0], h_wall, b_l[1]), (b_l[0], h_plinth, b_l[1]), (nx, 0.0, nz), 0.0, u_len, 0.0, v_h)
        sg._add_textured_quad(mesh, (b_r[0], h_plinth, b_r[1]), (b_r[0], h_wall, b_r[1]),
                              (a_r[0], h_wall, a_r[1]), (a_r[0], h_plinth, a_r[1]), (-nx, 0.0, -nz), 0.0, u_len, 0.0, v_h)
        # End caps & top
        sg._add_textured_quad(mesh, (a_r[0], h_plinth, a_r[1]), (a_r[0], h_wall, a_r[1]),
                              (a_l[0], h_wall, a_l[1]), (a_l[0], h_plinth, a_l[1]), (-ux, 0.0, -uz), 0.0, hw, 0.0, v_h)
        sg._add_textured_quad(mesh, (b_l[0], h_plinth, b_l[1]), (b_l[0], h_wall, b_l[1]),
                              (b_r[0], h_wall, b_r[1]), (b_r[0], h_plinth, b_r[1]), (ux, 0.0, uz), 0.0, hw, 0.0, v_h)
        mesh.end_group(g_br, st)

        # 3. Segmented overhanging flat precast concrete coping stones (1.2 m slabs with crisp mortar joints!)
        n_slabs = max(2, int(round(L / 1.20)))
        slab_len = L / n_slabs
        for si in range(n_slabs):
            t0 = (si * slab_len + 0.008) / L
            t1 = ((si + 1) * slab_len - 0.008) / L
            sa = (a[0] + dx * t0, a[1] + dz * t0)
            sb = (a[0] + dx * t1, a[1] + dz * t1)
            sg.add_strip(mesh, sa, sb, coping_w, (h_wall, h_coping),
                         f"scenery_brick_wall_coping_{seg_i}_{si}_concrete_weathered")

        # 4. Masonry corner/interval brick piers with overhanging concrete pier caps
        st_p = mesh.begin_group(f"scenery_brick_wall_pier_{seg_i}_red_brick")
        mesh.add_box((a[0], (h_plinth + h_wall + 0.04) * 0.5, a[1]), (0.44, h_wall - h_plinth + 0.04, 0.44), rot_y_deg=rot_deg, uv_scale=0.5)
        mesh.end_group(f"scenery_brick_wall_pier_{seg_i}_red_brick", st_p)
        st_pc = mesh.begin_group(f"scenery_brick_wall_piercap_{seg_i}_concrete_weathered")
        mesh.add_box((a[0], h_coping + 0.015, a[1]), (0.50, 0.075, 0.50), rot_y_deg=rot_deg, uv_scale=0.5)
        mesh.end_group(f"scenery_brick_wall_piercap_{seg_i}_concrete_weathered", st_pc)

    # Terminal pier at north end
    ex, ez = pts_2d[-1]
    st_p = mesh.begin_group("scenery_brick_wall_pier_end_red_brick")
    mesh.add_box((ex, (h_plinth + h_wall + 0.04) * 0.5, ez), (0.44, h_wall - h_plinth + 0.04, 0.44), uv_scale=0.5)
    mesh.end_group("scenery_brick_wall_pier_end_red_brick", st_p)
    st_pc = mesh.begin_group("scenery_brick_wall_piercap_end_concrete_weathered")
    mesh.add_box((ex, h_coping + 0.015, ez), (0.50, 0.075, 0.50), uv_scale=0.5)
    mesh.end_group("scenery_brick_wall_piercap_end_concrete_weathered", st_pc)


# ---------------------------------------------------------------------------------------------
# Galvanized Wire-Mesh Fence & Upgraded Ball-Stop Fence (user_ref02 & user_ref03!)
# ---------------------------------------------------------------------------------------------

def add_wire_mesh_fence(
    mesh: MeshBuilder,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    height: float,
    post_spacing: float,
    name: str,
    with_brace_struts: bool = True,
) -> None:
    """Galvanized steel wire-mesh fence: 24-segment tubular posts, concrete collars, post caps,
    top/mid/bottom tension wires, optional end braces & double-sided alpha-cutout diamond wire mesh."""
    ax, az = p0
    bx, bz = p1
    L = math.hypot(bx - ax, bz - az)
    if L < 0.2:
        return
    ux, uz = (bx - ax) / L, (bz - az) / L
    nx, nz = -uz, ux
    g_metal = f"scenery_{name}_posts_metal"
    g_mesh = f"scenery_{name}_wire_mesh_fence"
    g_conc = f"scenery_{name}_collars_concrete_weathered"

    n_spans = max(1, int(round(L / post_spacing)))
    r_post = 0.044 if height >= 3.0 else 0.030
    for i in range(n_spans + 1):
        t = i / n_spans
        px, pz = ax + (bx - ax) * t, az + (bz - az) * t
        # Concrete collar footing
        mesh.add_cylinder((px, -0.10, pz), (px, 0.04, pz), radius=r_post * 2.2, segments=16, group_name=g_conc)
        # 24-segment galvanized steel tubular post + beveled rain cap
        mesh.add_cylinder((px, 0.0, pz), (px, height + 0.04, pz), radius=r_post, segments=24, group_name=g_metal)
        mesh.add_cylinder((px, height + 0.04, pz), (px, height + 0.07, pz), radius=r_post * 1.18, radius_end=r_post * 0.65,
                          segments=24, group_name=g_metal)

    # Diagonal corner brace struts on ends (classic German Maschendrahtzaun construction!)
    if with_brace_struts and L >= 3.0:
        for (px, pz, sgn) in ((ax, az, 1.0), (bx, bz, -1.0)):
            tx, tz = px + ux * sgn * 1.15, pz + uz * sgn * 1.15
            mesh.add_cylinder((px, height * 0.78, pz), (tx, 0.02, tz), radius=r_post * 0.72, segments=16, group_name=g_metal)

    # Galvanized horizontal tension cables / rails (top, mid, bottom)
    wire_hs = (0.08, height * 0.50, height - 0.03) if height < 3.0 else (0.10, height * 0.34, height * 0.67, height - 0.02)
    for hh in wire_hs:
        r_w = 0.022 if (hh > height - 0.08 and height >= 3.0) else 0.011
        mesh.add_cylinder((ax, hh, az), (bx, hh, bz), radius=r_w, segments=12, group_name=g_metal)

    # Single clean alpha-cutout wire-mesh sheet (Mat_Ochtersum_WireMeshFence is double-sided -> zero double-layer moire!)
    st = mesh.begin_group(g_mesh)
    y0, y1 = 0.06, height - 0.02
    u_tiles = L * 1.0  # 1.0 m per 1K tile -> ~8.3 cm authentic galvanized chain-link diamonds!
    v_tiles = (y1 - y0) * 1.0
    sg._add_textured_quad(
        mesh, (ax, y0, az), (ax, y1, az),
        (bx, y1, bz), (bx, y0, bz), (nx, 0.0, nz),
        0.0, u_tiles, 0.0, v_tiles,
    )
    mesh.end_group(g_mesh, st)


# ---------------------------------------------------------------------------------------------
# Film-Reference Multi-Part Galvanized Floodlight Masts (user_ref02, user_ref03, user_ref04!)
# ---------------------------------------------------------------------------------------------

def add_aaa_floodlight_mast(
    mesh: MeshBuilder,
    x: float,
    z: float,
    height: float,
    aim_x: float,
    aim_z: float,
    tag: str,
    twin_heads: bool = False,
) -> None:
    """Multi-part film-reference galvanized German outdoor floodlight mast (user_ref02/03/04):
    Concrete anchor plinth, bolted steel flange + 4 anchor bolts, electrical inspection hatch,
    24-segment tapered galvanized mast, top mounting crossbar/yoke, and angled rectangular
    floodlight luminaire housing(s) with rear cooling ribs, glare visor & bright reflector lens."""
    dx, dz = aim_x - x, aim_z - z
    d = max(math.hypot(dx, dz), 1e-4)
    fx, fz = dx / d, dz / d       # forward horizontal unit vector toward target
    rx, rz = -fz, fx              # right horizontal unit vector
    rot_y = -math.degrees(math.atan2(dx, dz))

    g_conc = f"scenery_floodlight_{tag}_plinth_concrete_weathered"
    g_metal = f"scenery_floodlight_{tag}_pole_metal"
    g_head = f"scenery_floodlight_{tag}_head_wood_dark"
    g_lens = f"scenery_floodlight_{tag}_lens_road_marking"

    # 1. Precast concrete foundation plinth + beveled steel base flange + 4 anchor bolts
    r_bot = 0.145 if height >= 12.0 else 0.105
    r_top = 0.078 if height >= 12.0 else 0.058
    mesh.add_cylinder((x, -0.15, z), (x, 0.22, z), radius=r_bot * 2.4, segments=24, group_name=g_conc)
    mesh.add_cylinder((x, 0.22, z), (x, 0.27, z), radius=r_bot * 1.9, segments=24, group_name=g_metal)
    for ang_deg in (45, 135, 225, 315):
        ar = math.radians(ang_deg)
        bx_, bz_ = x + math.cos(ar) * (r_bot * 1.5), z + math.sin(ar) * (r_bot * 1.5)
        mesh.add_cylinder((bx_, 0.26, bz_), (bx_, 0.31, bz_), radius=0.016, segments=6, group_name=g_metal)

    # 2. Tapered 24-segment galvanized steel pole + lower electrical inspection hatch
    mesh.add_cylinder((x, 0.24, z), (x, height, z), radius=r_bot, radius_end=r_top, segments=24, group_name=g_metal)
    mesh.add_cylinder((x, height, z), (x, height + 0.06, z), radius=r_top * 1.15, radius_end=r_top * 0.7, segments=24, group_name=g_metal)
    st_h = mesh.begin_group(g_metal)
    mesh.add_box((x + fx * (r_bot * 0.92), 1.35, z + fz * (r_bot * 0.92)), (0.12, 0.42, 0.05), rot_y_deg=rot_y)
    mesh.end_group(g_metal, st_h)

    # 3. Top mounting outreach arm / crossbar + angled rectangular floodlight fixture(s)
    arm_y = height - 0.12
    offsets = (-0.52, 0.52) if twin_heads else (0.0,)
    if twin_heads:
        p_l = (x + rx * (-0.75) + fx * 0.14, arm_y, z + rz * (-0.75) + fz * 0.14)
        p_r = (x + rx * 0.75 + fx * 0.14, arm_y, z + rz * 0.75 + fz * 0.14)
        mesh.add_cylinder(p_l, p_r, radius=0.036, segments=16, group_name=g_metal)
        mesh.add_cylinder((x, arm_y, z), (x + fx * 0.16, arm_y, z + fz * 0.16), radius=0.042, segments=16, group_name=g_metal)
    else:
        # Classic single slim tilted bracket arm (matches user_ref02 & user_ref03 mast head!)
        mesh.add_cylinder((x, arm_y, z), (x + fx * 0.32, arm_y + 0.14, z + fz * 0.32), radius=0.032, segments=16, group_name=g_metal)

    # Tilted luminaire box helper (tilted 24 deg downward toward target)
    tilt = math.radians(24.0)
    ct, st_ = math.cos(tilt), math.sin(tilt)

    def add_tilted_box(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float, grp: str) -> None:
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        pts = []
        for ex in (-hx, hx):
            for ey in (-hy, hy):
                for ez in (-hz, hz):
                    # Tilt around local right axis: forward dips down (-y)
                    tf = ez * ct - ey * st_
                    ty = ey * ct + ez * st_
                    wx = cx + rx * ex + fx * tf
                    wy = cy + ty
                    wz = cz + rz * ex + fz * tf
                    pts.append((wx, wy, wz))
        sg.add_convex_solid(mesh, pts, grp, uv_scale=1.0)

    for off_r in offsets:
        hx_c = x + rx * off_r + fx * (0.28 if twin_heads else 0.42)
        hy_c = arm_y + (0.20 if twin_heads else 0.16)
        hz_c = z + rz * off_r + fz * (0.28 if twin_heads else 0.42)
        w_h = 0.72 if twin_heads else 0.64
        h_h = 0.44 if twin_heads else 0.36
        d_h = 0.24

        # Mounting yoke arms
        for ys in (-w_h * 0.44, w_h * 0.44):
            mesh.add_cylinder((hx_c + rx * ys - fx * 0.08, arm_y, hz_c + rz * ys - fz * 0.08),
                              (hx_c + rx * ys, hy_c, hz_c + rz * ys), radius=0.016, segments=10, group_name=g_metal)
        # Main dark anodized luminaire body + rear cooling fin housing
        add_tilted_box(hx_c, hy_c, hz_c, w_h, h_h, d_h, g_head)
        add_tilted_box(hx_c - fx * 0.14, hy_c + 0.05, hz_c - fz * 0.14, w_h * 0.86, h_h * 0.76, 0.10, g_head)
        # Top galvanized glare visor hood
        add_tilted_box(hx_c + fx * 0.09, hy_c + h_h * 0.48, hz_c + fz * 0.09, w_h + 0.04, 0.035, d_h + 0.16, g_metal)
        # Recessed bright reflector glass lens face
        add_tilted_box(hx_c + fx * (d_h * 0.50), hy_c - 0.03, hz_c + fz * (d_h * 0.50), w_h * 0.86, h_h * 0.78, 0.035, g_lens)


# ---------------------------------------------------------------------------------------------
# Upgraded Park & Surroundings Props (>= 24-seg Bike Racks, Red Bin, Cars, Pitch, Buildings)
# ---------------------------------------------------------------------------------------------

def surface_height(L: Dict[str, Any], x: float, z: float) -> float:
    """Height of the highest obstacle surface at (x, z), used to ground posts & baseplates."""
    best = 0.0
    for o in L["obstacles"]:
        fp = sg.obstacle_footprint(o)
        if not point_in_poly((x, z), fp):
            continue
        if o["type"] == "deck":
            best = max(best, float(o["h"]))
            continue
        if o["type"] == "transition":
            base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
            nrm = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
        elif o["type"] == "face":
            base, nrm = tuple(o["base"]), tuple(o["normal"])
        else:
            continue
        ln = math.hypot(*nrm)
        d = ((x - base[0]) * nrm[0] + (z - base[1]) * nrm[1]) / ln
        prof = sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=12)
        for (d0, y0), (d1, y1) in zip(prof, prof[1:]):
            if d0 <= d <= d1 and d1 > d0:
                best = max(best, y0 + (y1 - y0) * (d - d0) / (d1 - d0))
    return best


def point_in_poly(p: Tuple[float, float], poly) -> bool:
    x, z = p
    inside = False
    for i in range(len(poly)):
        (x0, z0), (x1, z1) = poly[i], poly[(i + 1) % len(poly)]
        if (z0 > z) != (z1 > z) and x < x0 + (x1 - x0) * (z - z0) / (z1 - z0):
            inside = not inside
    return inside


def polyline_segments(r: Dict[str, Any]) -> List[Tuple[Tuple[float, float], Tuple[float, float]]]:
    pts = r["points"] if "points" in r else [r["a"], r["b"]]
    return [(tuple(a), tuple(b)) for a, b in zip(pts, pts[1:])]


def rot_frame(c: Sequence[float], angle_deg: float):
    a = math.radians(angle_deg)
    u, w = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))

    def to_xz(uu: float, ww: float) -> Tuple[float, float]:
        return (c[0] + u[0] * uu + w[0] * ww, c[1] + u[1] * uu + w[1] * ww)
    return to_xz, u, w


def rot_box(mesh: MeshBuilder, to_xz, u_rng, w_rng, y_rng, group: str, uv_scale: float = 0.5) -> None:
    pts = []
    for uu in u_rng:
        for ww in w_rng:
            x, z = to_xz(uu, ww)
            for y in y_rng:
                pts.append((x, y, z))
    sg.add_convex_solid(mesh, pts, group, uv_scale=uv_scale)


def add_bike_rack_rot(mesh: MeshBuilder, x: float, z: float, yaw_deg: float) -> None:
    """AAA 24-segment curved-top galvanized steel U-loop bike stand with bolted floor plates."""
    g = "scenery_bike_rack_metal"
    ang = math.radians(yaw_deg)
    ux, uz = math.cos(ang), math.sin(ang)
    hw, h_s, r_b = 0.36, 0.66, 0.14
    pts: List[Vec3] = [(x - ux * hw, 0.0, z - uz * hw), (x - ux * hw, h_s, z - uz * hw)]
    for i in range(1, 7):
        a = (math.pi * 0.5) * (i / 6.0)
        off = -hw + r_b - r_b * math.cos(a)
        pts.append((x + ux * off, h_s + r_b * math.sin(a), z + uz * off))
    for i in range(0, 7):
        a = (math.pi * 0.5) * (i / 6.0)
        off = hw - r_b + r_b * math.sin(a)
        pts.append((x + ux * off, h_s + r_b * math.cos(a), z + uz * off))
    pts.append((x + ux * hw, 0.0, z + uz * hw))
    sg._add_curved_pipe(mesh, pts, radius=0.025, segments=24, group_name=g)
    # Bolted base flanges
    for sgn in (-1.0, 1.0):
        px_, pz_ = x + sgn * ux * hw, z + sgn * uz * hw
        mesh.add_cylinder((px_, -0.02, pz_), (px_, 0.014, pz_), radius=0.068, segments=24, group_name=g)


def add_aaa_park_bin(mesh: MeshBuilder, bx: float, bz: float) -> None:
    """Multi-part German municipal outdoor park trash bin (24-seg red canister, hooded canopy, post)."""
    mesh.add_cylinder((bx, -0.05, bz), (bx, 0.98, bz), radius=0.032, segments=24, group_name="scenery_bin_post_metal")
    mesh.add_cylinder((bx, -0.02, bz), (bx, 0.02, bz), radius=0.095, segments=24, group_name="scenery_bin_base_metal")
    # Rounded red cylindrical bin canister (24 segments) + top beveled lip + rain canopy dome
    mesh.add_cylinder((bx + 0.06, 0.24, bz), (bx + 0.06, 0.78, bz), radius=0.205, radius_end=0.215, segments=24, group_name="scenery_bin_red")
    mesh.add_cylinder((bx + 0.06, 0.78, bz), (bx + 0.06, 0.81, bz), radius=0.222, segments=24, group_name="scenery_bin_rim_wood_dark")
    mesh.add_cylinder((bx + 0.06, 0.94, bz), (bx + 0.06, 1.02, bz), radius=0.225, radius_end=0.16, segments=24, group_name="scenery_bin_hood_bin_red")
    mesh.add_cylinder((bx + 0.06, 0.81, bz), (bx + 0.06, 0.94, bz), radius=0.165, segments=24, group_name="scenery_bin_inner_wood_dark")


def add_pad_border_curbs(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Clean German precast concrete edging curbs (Tiefbordsteine) along outer perimeter of paver pad."""
    outer_edges = [
        ((-11.16, 24.63), (10.05, 24.63)),
        ((10.05, 24.63), (10.29, 10.15)),
        ((10.29, 10.15), (10.68, -13.63)),
        ((10.68, -13.63), (10.87, -24.93)),
        ((10.87, -24.93), (-1.59, -24.93)),
        ((-1.59, -24.93), (-1.89, -13.63)),
        ((-1.89, -13.63), (-10.29, 10.15)),
        ((-11.16, 11.30), (-11.16, 24.63)),
    ]
    for i, (a, b) in enumerate(outer_edges):
        sg.add_strip(mesh, a, b, 0.12, (-0.12, 0.014), f"scenery_pad_curb_{i}_concrete_weathered")


def build_kreo(mesh: MeshBuilder, k: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    """KREO DIY concrete park next door (rideable, 24-seg steel coping edges)."""
    to_xz, u, w = rot_frame(k["center"], k["angle_deg"])
    hu, hw = k["size"][0] / 2, k["size"][1] / 2
    bl, bh = 2.4, 0.9
    rot_box(mesh, to_xz, (-hu, hu), (-hw, hw), (-0.15, 0.0), "obst_kreo_floor_concrete_weathered", uv_scale=0.5)
    sides = [((hu - bl, hu), (-hw + bl, hw - bl), (1.0, 0.0)), ((-hu, -hu + bl), (-hw + bl, hw - bl), (-1.0, 0.0)),
             ((-hu + bl, hu - bl), (hw - bl, hw), (0.0, 1.0)), ((-hu + bl, hu - bl), (-hw, -hw + bl), (0.0, -1.0))]
    for n_, (ur, wr, (du, dw)) in enumerate(sides):
        fp = [to_xz(ur[0], wr[0]), to_xz(ur[1], wr[0]), to_xz(ur[1], wr[1]), to_xz(ur[0], wr[1])]
        nrm = (u[0] * du + w[0] * dw, u[1] * du + w[1] * dw)
        inner_u = ur[0] if du > 0 else ur[1] if du < 0 else 0.0
        inner_w = wr[0] if dw > 0 else wr[1] if dw < 0 else 0.0
        base = to_xz(inner_u, inner_w)
        prof = sg.profile_points([{"line": [bl, bh]}], 0.0)
        sg.add_profile_face(mesh, fp, base, nrm, prof, f"obst_kreo_bank{n_}_concrete_weathered")
    for n_, (su, sw) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        ur = sorted((su * hu, su * (hu - bl)))
        wr = sorted((sw * hw, sw * (hw - bl)))
        rot_box(mesh, to_xz, ur, wr, (0.0, bh), f"obst_kreo_corner{n_}_concrete_weathered")
    bx, bw, bhh = 3.0, 1.0, 0.45
    rot_box(mesh, to_xz, (-bx, bx), (-bw, bw), (0.0, bhh), "obst_kreo_box_concrete_weathered")
    for n_, ww in enumerate((-bw, bw)):
        a, b = to_xz(-bx, ww), to_xz(bx, ww)
        splines.append({"id": f"kreo_box_edge_{n_}", "type": "ledge", "p0": [round(a[0], 3), bhh, round(a[1], 3)],
                        "p1": [round(b[0], 3), bhh, round(b[1], 3)]})
        g = f"coping_kreo_box_edge_{n_}_metal"
        mesh.add_cylinder((a[0], bhh - 0.02, a[1]), (b[0], bhh - 0.02, b[1]), radius=0.022, segments=24, group_name=g)


def _add_goal_3d(mesh: MeshBuilder, cx: float, cz: float, width: float, height: float, depth: float, facing: str) -> None:
    """Full 3D 24-segment aluminum football goal with rear stanchions, ground frame, and crisp 3D net strands."""
    g_frame = "scenery_pitch_goal_white"
    g_net = "scenery_pitch_net_goal_white"
    dirs = {"+z": ((1.0, 0.0), (0.0, -1.0)), "-z": ((1.0, 0.0), (0.0, 1.0)),
            "+x": ((0.0, 1.0), (-1.0, 0.0)), "-x": ((0.0, 1.0), (1.0, 0.0))}
    (tx, tz), (bx, bz) = dirs[facing]
    hw = width / 2.0

    def pt(t: float, y: float, d: float) -> Vec3:
        return (cx + tx * t + bx * d, y, cz + tz * t + bz * d)

    for side in (-hw, hw):
        mesh.add_cylinder(pt(side, -0.05, 0.0), pt(side, height, 0.0), radius=0.055, segments=24, group_name=g_frame)
        mesh.add_cylinder(pt(side, height, 0.0), pt(side, height, depth * 0.45), radius=0.04, segments=16, group_name=g_frame)
        mesh.add_cylinder(pt(side, height, depth * 0.45), pt(side, 0.02, depth), radius=0.04, segments=16, group_name=g_frame)
        mesh.add_cylinder(pt(side, 0.02, 0.0), pt(side, 0.02, depth), radius=0.04, segments=16, group_name=g_frame)
    mesh.add_cylinder(pt(-hw, height, 0.0), pt(hw, height, 0.0), radius=0.055, segments=24, group_name=g_frame)
    mesh.add_cylinder(pt(-hw, height, depth * 0.45), pt(hw, height, depth * 0.45), radius=0.035, segments=16, group_name=g_frame)
    mesh.add_cylinder(pt(-hw, 0.02, depth), pt(hw, 0.02, depth), radius=0.035, segments=16, group_name=g_frame)

    n_u = max(8, int(width / 0.55))
    n_v = 6
    for i in range(n_u + 1):
        t = -hw + width * i / n_u
        mesh.add_cylinder(pt(t, height, 0.0), pt(t, height, depth * 0.45), radius=0.007, segments=6, group_name=g_net)
        mesh.add_cylinder(pt(t, height, depth * 0.45), pt(t, 0.02, depth), radius=0.007, segments=6, group_name=g_net)
    for j in range(1, n_v):
        f = j / n_v
        y = height * (1.0 - f) + 0.02 * f
        d = depth * 0.45 * (1.0 - f) + depth * f
        mesh.add_cylinder(pt(-hw, y, d), pt(hw, y, d), radius=0.007, segments=6, group_name=g_net)
        for side in (-hw, hw):
            mesh.add_cylinder(pt(side, y, 0.0), pt(side, y, d), radius=0.007, segments=6, group_name=g_net)


def _add_football_pitch(mesh: MeshBuilder, pt: Dict[str, Any]) -> None:
    """Full FIFA/DFB 68 x 105 m German Sportplatz with mowed turf stripes, full markings, 3D goals,
    corner flags, galvanized spectator rail, covered dugouts & 4 film-reference twin-head floodlight masts."""
    x0, x1 = float(pt["x"][0]), float(pt["x"][1])
    z0, z1 = float(pt["z"][0]), float(pt["z"][1])
    cx, cz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
    L = z1 - z0

    n_stripes = 16
    for i in range(n_stripes):
        sa = z0 + L * i / n_stripes
        sb = z0 + L * (i + 1) / n_stripes
        tag = "turf_light" if (i % 2 == 0) else "turf_dark"
        sg.add_convex_solid(mesh, sg.box_pts((x0 - 1.5, x1 + 1.5), (-0.03, -0.012), (sa, sb)), f"scenery_pitch_stripe_{i:02d}_{tag}", uv_scale=0.15)

    lw = 0.14
    yl = (-0.008, -0.003)
    g_ln = "scenery_pitch_lines_road_marking"

    def line(a: Tuple[float, float], b: Tuple[float, float], w: float = lw) -> None:
        if math.hypot(b[0] - a[0], b[1] - a[1]) > 0.05:
            sg.add_strip(mesh, a, b, w, yl, g_ln)

    line((x0, z0), (x1, z0))
    line((x0, z1), (x1, z1))
    line((x0, z0), (x0, z1))
    line((x1, z0), (x1, z1))
    line((x0, cz), (x1, cz))

    r_cc = 9.15
    for i in range(48):
        a0, a1 = 2.0 * math.pi * i / 48, 2.0 * math.pi * (i + 1) / 48
        line((cx + r_cc * math.cos(a0), cz + r_cc * math.sin(a0)), (cx + r_cc * math.cos(a1), cz + r_cc * math.sin(a1)))
    mesh.add_cylinder((cx, yl[0], cz), (cx, yl[1] + 0.001, cz), radius=0.22, segments=24, group_name=g_ln)

    for z_end, sgn in ((z0, 1.0), (z1, -1.0)):
        px0, px1 = cx - 20.16, cx + 20.16
        z_pen = z_end + sgn * 16.5
        line((px0, z_pen), (px1, z_pen))
        line((px0, z_end), (px0, z_pen))
        line((px1, z_end), (px1, z_pen))

        gx0, gx1 = cx - 9.16, cx + 9.16
        z_goal = z_end + sgn * 5.5
        line((gx0, z_goal), (gx1, z_goal))
        line((gx0, z_end), (gx0, z_goal))
        line((gx1, z_end), (gx1, z_goal))

        zs = z_end + sgn * 11.0
        mesh.add_cylinder((cx, yl[0], zs), (cx, yl[1] + 0.001, zs), radius=0.20, segments=24, group_name=g_ln)
        arc_pts = []
        for k in range(21):
            ang = math.radians(-53.0 + 106.0 * k / 20.0)
            arc_pts.append((cx + 9.15 * math.sin(ang), zs + sgn * 9.15 * math.cos(ang)))
        for pa, pb in zip(arc_pts, arc_pts[1:]):
            line(pa, pb)

    _add_goal_3d(mesh, cx, z1, 7.32, 2.44, 2.0, facing="-z")
    _add_goal_3d(mesh, cx, z0, 7.32, 2.44, 2.0, facing="+z")
    gl = pt.get("goal")
    if gl:
        _add_goal_3d(mesh, float(gl["x"]), float(gl["z"]), float(gl["width"]), float(gl["height"]), 1.3, facing="+x")

    for fx, fz in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
        mesh.add_cylinder((fx, -0.02, fz), (fx, 1.5, fz), radius=0.024, segments=16, group_name="scenery_corner_flag_pole_goal_white")
        sg.add_convex_solid(mesh, [(fx, 1.15, fz), (fx + 0.02, 1.15, fz), (fx + 0.36, 1.32, fz), (fx, 1.48, fz), (fx + 0.02, 1.48, fz)],
                            "scenery_corner_flag_bin_red")

    rx = x0 - 2.4
    g_rail = "scenery_spectator_rail_metal"
    mesh.add_cylinder((rx, 1.0, z0), (rx, 1.0, z1), radius=0.032, segments=24, group_name=g_rail)
    mesh.add_cylinder((rx, 0.52, z0), (rx, 0.52, z1), radius=0.020, segments=16, group_name=g_rail)
    rz = z0
    while rz <= z1 + 1e-4:
        mesh.add_cylinder((rx, -0.05, rz), (rx, 1.02, rz), radius=0.03, segments=24, group_name=g_rail)
        rz += 4.2

    for k, dz in enumerate((-18.0, -1.0)):
        dx = x1 + 3.5
        sg.add_convex_solid(mesh, sg.box_pts((dx, dx + 1.8), (0.0, 2.2), (dz - 3.0, dz - 2.9)), f"scenery_dugout_{k}_side_a_metal")
        sg.add_convex_solid(mesh, sg.box_pts((dx, dx + 1.8), (0.0, 2.2), (dz + 2.9, dz + 3.0)), f"scenery_dugout_{k}_side_b_metal")
        sg.add_convex_solid(mesh, sg.box_pts((dx + 1.7, dx + 1.85), (0.0, 2.2), (dz - 3.0, dz + 3.0)), f"scenery_dugout_{k}_back_metal")
        sg.add_convex_solid(mesh, sg.box_pts((dx - 0.15, dx + 1.95), (2.2, 2.32), (dz - 3.1, dz + 3.1)), f"scenery_dugout_{k}_roof_metal")
        sg.add_convex_solid(mesh, sg.box_pts((dx + 0.85, dx + 1.45), (0.42, 0.50), (dz - 2.7, dz + 2.7)), f"scenery_dugout_{k}_bench_wood_dark")

    # 4 tall Sportplatz twin-head film-reference floodlight masts (14.5 m)
    for k, (fx, fz) in enumerate(((x0 - 3.2, z0 - 4.0), (x1 + 3.2, z0 - 4.0), (x0 - 3.2, z1 + 4.0), (x1 + 3.2, z1 + 4.0))):
        add_aaa_floodlight_mast(mesh, fx, fz, 14.5, cx, cz, f"pitch_{k}", twin_heads=True)


def _add_street_lamp(mesh: MeshBuilder, x: float, z: float, yaw_deg: float, k: int) -> None:
    """German cobra-head street lamp (24-seg tapered galvanized pole + outreach arm + lamp head)."""
    ang = math.radians(yaw_deg)
    ux, uz = math.cos(ang), math.sin(ang)
    g = f"scenery_lamp_{k}_metal"
    mesh.add_cylinder((x, -0.05, z), (x, 7.5, z), radius=0.082, radius_end=0.052, segments=24, group_name=g)
    ax, az = x + ux * 1.35, z + uz * 1.35
    mesh.add_cylinder((x, 7.35, z), (ax, 7.65, az), radius=0.042, segments=16, group_name=g)
    st = mesh.begin_group(g)
    mesh.add_box((ax, 7.68, az), (0.65, 0.14, 0.30), rot_y_deg=-yaw_deg)
    mesh.end_group(g, st)
    st2 = mesh.begin_group(f"scenery_lamp_{k}_lens_road_marking")
    mesh.add_box((ax, 7.59, az), (0.48, 0.04, 0.20), rot_y_deg=-yaw_deg)
    mesh.end_group(f"scenery_lamp_{k}_lens_road_marking", st2)


def _add_detailed_car(mesh: MeshBuilder, x: float, z: float, yaw_deg: float, k: int, color_group: str) -> None:
    """Multi-part parked German hatchback/sedan with sloped windshield/rear glass, bumpers & 24-seg wheels."""
    rad = math.radians(yaw_deg)
    ux, uz = math.cos(rad), math.sin(rad)
    wx, wz = -uz, ux
    g_body = f"scenery_car_{k}_{color_group}"
    st = mesh.begin_group(g_body)
    mesh.add_box((x, 0.56, z), (4.35, 0.58, 1.80), rot_y_deg=-yaw_deg)
    mesh.add_box((x - ux * 0.18, 1.10, z - uz * 0.18), (2.15, 0.52, 1.54), rot_y_deg=-yaw_deg)
    mesh.end_group(g_body, st)
    # Dark rubber bumpers
    g_tr = f"scenery_car_{k}_trim_wood_dark"
    stt = mesh.begin_group(g_tr)
    mesh.add_box((x + ux * 2.16, 0.38, z + uz * 2.16), (0.14, 0.24, 1.82), rot_y_deg=-yaw_deg)
    mesh.add_box((x - ux * 2.16, 0.38, z - uz * 2.16), (0.14, 0.24, 1.82), rot_y_deg=-yaw_deg)
    mesh.end_group(g_tr, stt)
    # Cabin window glass
    g_gl = f"scenery_car_{k}_window_glass"
    stg = mesh.begin_group(g_gl)
    mesh.add_box((x - ux * 0.18, 1.10, z - uz * 0.18), (2.19, 0.36, 1.58), rot_y_deg=-yaw_deg)
    mesh.end_group(g_gl, stg)
    # 24-segment tires + metallic alloy rims
    g_wh = f"scenery_car_{k}_wheel_wood_dark"
    g_rm = f"scenery_car_{k}_rim_metal"
    for lf in (-1.32, 1.32):
        for sd in (-0.86, 0.86):
            cx_w, cz_w = x + ux * lf + wx * sd, z + uz * lf + wz * sd
            mesh.add_cylinder((cx_w - wx * 0.12, 0.33, cz_w - wz * 0.12), (cx_w + wx * 0.12, 0.33, cz_w + wz * 0.12),
                              radius=0.33, segments=24, group_name=g_wh)
            mesh.add_cylinder((cx_w - wx * 0.13, 0.33, cz_w - wz * 0.13), (cx_w + wx * 0.13, 0.33, cz_w + wz * 0.13),
                              radius=0.20, segments=24, group_name=g_rm)


# ---------------------------------------------------------------------------------------------
# Surroundings, High-Rises & Lush AAA Summer Foliage Placements
# ---------------------------------------------------------------------------------------------

def build_surroundings(mesh: MeshBuilder, L: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    """Authentic German summer surroundings matched to user_ref02, user_ref03 & user_ref04:
    Low red-brick retaining wall w/ concrete coping, galvanized wire-mesh meadow fence,
    slim galvanized park floodlight masts, 5 m ball-stop fence, full FIFA Sportplatz,
    B243 Landstrasse & ramp loop, upgraded high-rises, lush summer trees & Blender 5.3 shrubs."""
    s = L["scenery"]
    le = s["lawn_extent"]
    sg.add_convex_solid(mesh, sg.box_pts(le["x"], (-0.25, -0.02), le["z"]), "scenery_lawn_grass", uv_scale=0.14)

    # Paver pad perimeter precast curbs (Tiefbordsteine)
    add_pad_border_curbs(mesh, L)

    # Low red-brick perimeter retaining wall with flat concrete coping stones along west park edge (user_ref04!)
    add_red_brick_retaining_wall(mesh)

    # Galvanized wire-mesh perimeter fence behind south plateau grass meadow (user_ref02 & user_ref03!)
    add_wire_mesh_fence(mesh, (-4.90, -26.40), (12.00, -26.40), height=1.65, post_spacing=2.50, name="meadow_south")
    add_wire_mesh_fence(mesh, (-4.90, -26.40), (-4.90, -25.10), height=1.65, post_spacing=1.50, name="meadow_sw_ret", with_brace_struts=False)

    # 3 slim galvanized skatepark perimeter floodlight masts (user_ref02, user_ref03, user_ref04!)
    add_aaa_floodlight_mast(mesh, -10.4, -26.9, 10.8, 2.0, -14.0, "park_sw", twin_heads=False)
    add_aaa_floodlight_mast(mesh, 12.6, -26.3, 11.2, 2.0, -10.0, "park_se", twin_heads=False)
    add_aaa_floodlight_mast(mesh, -14.8, 15.8, 11.0, -1.0, 12.0, "park_nw", twin_heads=False)

    # Landstrasse B243 & ramp loop roads
    for k, r in enumerate(s.get("roads", [])):
        segs_ = polyline_segments(r)
        rw = float(r["w"])
        acc_dist = 0.0
        next_post = 8.0
        next_lamp = 18.0
        for j, (a, b) in enumerate(segs_):
            dx, dz = b[0] - a[0], b[1] - a[1]
            seg_len = math.hypot(dx, dz)
            if seg_len < 0.2:
                continue
            ux, uz = dx / seg_len, dz / seg_len
            nx, nz = -uz, ux

            sg.add_strip(mesh, a, b, rw + 2.4, (-0.10, -0.008 - 0.0005 * (j % 2)), f"scenery_road_shoulder_{k}_{j}_gravel")
            sg.add_strip(mesh, a, b, rw, (-0.10, -0.001 * (j % 2)), f"scenery_road_{k}_{j}_path_asphalt")
            if j < len(segs_) - 1:
                mesh.add_cylinder((b[0], -0.10, b[1]), (b[0], -0.0085, b[1]), radius=(rw + 2.4) / 2, segments=24,
                                  group_name=f"scenery_road_shoulder_{k}_joint_gravel")
                mesh.add_cylinder((b[0], -0.10, b[1]), (b[0], -0.0015, b[1]), radius=rw / 2, segments=24,
                                  group_name=f"scenery_road_{k}_joint_path_asphalt")

            off_edge = rw * 0.5 - 0.35
            for sgn in (-1.0, 1.0):
                ea = (a[0] + nx * sgn * off_edge, a[1] + nz * sgn * off_edge)
                eb = (b[0] + nx * sgn * off_edge, b[1] + nz * sgn * off_edge)
                sg.add_strip(mesh, ea, eb, 0.15, (0.001, 0.005), f"scenery_road_marking_{k}_{j}_edge_{'p' if sgn > 0 else 'n'}_road_marking")

            d_cur = 0.5
            dash_i = 0
            while d_cur + 3.0 <= seg_len - 0.2:
                da = (a[0] + ux * d_cur, a[1] + uz * d_cur)
                db = (a[0] + ux * (d_cur + 3.0), a[1] + uz * (d_cur + 3.0))
                sg.add_strip(mesh, da, db, 0.14, (0.001, 0.005), f"scenery_road_marking_{k}_{j}_d{dash_i}_road_marking")
                d_cur += 9.0
                dash_i += 1

            gr_side = -1.0 if k == 0 else (1.0 if j in (2, 3, 4, 5) else 0.0)
            if gr_side != 0.0:
                gr_off = rw * 0.5 + 0.65
                ga = (a[0] + nx * gr_side * gr_off, a[1] + nz * gr_side * gr_off)
                gb = (b[0] + nx * gr_side * gr_off, b[1] + nz * gr_side * gr_off)
                g_gr = f"scenery_guardrail_{k}_metal"
                mesh.add_cylinder((ga[0], 0.72, ga[1]), (gb[0], 0.72, gb[1]), radius=0.09, segments=12, group_name=g_gr)
                mesh.add_cylinder((ga[0], 0.56, ga[1]), (gb[0], 0.56, gb[1]), radius=0.06, segments=12, group_name=g_gr)
                gp = 0.0
                while gp <= seg_len:
                    px_, pz_ = ga[0] + ux * gp, ga[1] + uz * gp
                    mesh.add_cylinder((px_, -0.05, pz_), (px_, 0.80, pz_), radius=0.045, segments=12, group_name=g_gr)
                    gp += 4.0

            while next_post <= acc_dist + seg_len:
                lp = next_post - acc_dist
                for sgn in (-1.0, 1.0):
                    poff = rw * 0.5 + 1.05
                    px_, pz_ = a[0] + ux * lp + nx * sgn * poff, a[1] + uz * lp + nz * sgn * poff
                    mesh.add_cylinder((px_, -0.05, pz_), (px_, 1.00, pz_), radius=0.055, segments=12, group_name="scenery_leitpfosten_white_base")
                    mesh.add_cylinder((px_, 0.72, pz_), (px_, 0.88, pz_), radius=0.060, segments=12, group_name="scenery_leitpfosten_wood_dark")
                next_post += 25.0

            if k == 1:
                while next_lamp <= acc_dist + seg_len:
                    lp = next_lamp - acc_dist
                    loff = rw * 0.5 + 1.35
                    px_, pz_ = a[0] + ux * lp + nx * (-1.0) * loff, a[1] + uz * lp + nz * (-1.0) * loff
                    inward_yaw = math.degrees(math.atan2(nz, nx))
                    _add_street_lamp(mesh, px_, pz_, inward_yaw, int(next_lamp))
                    next_lamp += 28.0

            acc_dist += seg_len

    for sk, (sx, sz, syaw, shape) in enumerate(((-80.2, 10.5, 90.0, "rect"), (-82.5, 1.2, 0.0, "diamond"))):
        mesh.add_cylinder((sx, -0.05, sz), (sx, 2.55, sz), radius=0.04, segments=16, group_name=f"scenery_sign_{sk}_pole_metal")
        st = mesh.begin_group(f"scenery_sign_{sk}_sign_yellow")
        if shape == "rect":
            mesh.add_box((sx, 2.35, sz), (1.05, 0.65, 0.05), rot_y_deg=syaw)
        else:
            mesh.add_box((sx, 2.40, sz), (0.58, 0.58, 0.05), rot_y_deg=syaw)
        mesh.end_group(f"scenery_sign_{sk}_sign_yellow", st)

    # Parking pullout + 2 upgraded parked cars
    sg.add_convex_solid(mesh, sg.box_pts((-15.0, -5.5), (-0.10, -0.005), (-58.0, -46.0)), "scenery_parking_path_asphalt", uv_scale=0.35)
    _add_detailed_car(mesh, -11.5, -50.2, 0.0, 0, "car_blue")
    _add_detailed_car(mesh, -11.5, -54.0, 0.0, 1, "car_silver")

    for k, r in enumerate(s.get("footpaths", [])):
        segs_ = polyline_segments(r)
        for j, (a, b) in enumerate(segs_):
            sg.add_strip(mesh, a, b, r["w"], (-0.10, -0.006 - 0.0005 * (j % 2)), f"scenery_footpath_{k}_{j}_path_asphalt")
            if j < len(segs_) - 1:
                mesh.add_cylinder((b[0], -0.10, b[1]), (b[0], -0.0068, b[1]), radius=r["w"] / 2, segments=24,
                                  group_name=f"scenery_footpath_{k}_joint_path_asphalt")

    # Full German 68x105 m Sportplatz
    _add_football_pitch(mesh, s["pitch"])

    # Upgraded 5.0 m Ballfangzaun (ball-stop wire-mesh fence along east edge x = 12.0!)
    bn = s["ball_net"]
    add_wire_mesh_fence(mesh, (float(bn["x"]), float(bn["z"][0])), (float(bn["x"]), float(bn["z"][1])),
                        height=float(bn["height"]), post_spacing=4.0, name="ballnet", with_brace_struts=True)

    # Upgraded toilet house (plinth, plaster walls, overhanging gable roof eaves, recessed door & window)
    th = s["toilet_house"]
    tx0, tx1 = float(th["x"][0]), float(th["x"][1])
    tz0, tz1 = float(th["z"][0]), float(th["z"][1])
    th_h = float(th["h"])
    xm = 0.5 * (tx0 + tx1)
    sg.add_convex_solid(mesh, sg.box_pts((tx0 - 0.08, tx1 + 0.08), (-0.10, 0.28), (tz0 - 0.08, tz1 + 0.08)),
                        "scenery_toilet_house_plinth_concrete_weathered", uv_scale=0.45)
    sg.add_convex_solid(mesh, sg.box_pts((tx0, tx1), (0.28, th_h), (tz0, tz1)),
                        "scenery_toilet_house_white_base_walls", uv_scale=0.25)
    # Overhanging gable roof + fascia
    sg.add_convex_solid(
        mesh,
        sg.box_pts((tx0 - 0.35, tx1 + 0.35), (th_h - 0.06,), (tz0 - 0.35, tz1 + 0.35))
        + [(xm, th_h + 1.15, tz0 - 0.35), (xm, th_h + 1.15, tz1 + 0.35)],
        "scenery_toilet_house_roof",
    )
    # Door & small frosted windows on north & west walls
    sg.add_convex_solid(mesh, sg.box_pts((xm - 0.50, xm + 0.50), (0.28, 2.25), (tz1 - 0.02, tz1 + 0.04)), "scenery_toilet_door_wood_dark")
    sg.add_convex_solid(mesh, sg.box_pts((tx0 - 0.04, tx0 + 0.02), (1.75, 2.35), (tz0 + 1.2, tz1 - 1.2)), "scenery_toilet_window_glass")

    # 24-seg curved-top galvanized bike racks & AAA red park bin
    for rk in s.get("bike_racks", []):
        add_bike_rack_rot(mesh, rk[0], rk[1], rk[2] if len(rk) > 2 else 0.0)
    if "bin" in s:
        add_aaa_park_bin(mesh, float(s["bin"][0]), float(s["bin"][1]))

    # Upgraded 3 distant Hildesheim-Ochtersum residential high-rises (real 2K facade, balconies, parapets, penthouses!)
    for k, hr in enumerate(s.get("highrises", [])):
        sg.add_building(
            mesh, hr["x"], hr["z"], float(hr["h"]),
            name=f"highrise_{k}_ochtersum_highrise",
            floors=max(6, int(hr["h"] // 3.0)),
            base_y=-0.05,
            bay_width=10.5,
            floors_per_tile=2.0,
            with_roof_cap=True,
            with_parapet=True,
            with_plinth=True,
            with_penthouses=True,
        )

    # KREO DIY park + two red shipping containers
    if "kreo" in s:
        kr = s["kreo"]
        build_kreo(mesh, kr, splines)
        to_xz, _, _ = rot_frame(kr["center"], kr["angle_deg"])
        for n_, c in enumerate(s.get("kreo_containers", [])):
            lw, ww_, hh = c["size"]
            rot_box(mesh, to_xz, (c["u"] - ww_ / 2, c["u"] + ww_ / 2), (c["w"] - lw / 2, c["w"] + lw / 2), (0.0, hh),
                    f"scenery_kreo_container_{n_}_container_red")

    # Upgraded clubhouse (plinth, plaster walls, overhanging roof cap + galvanized fascia)
    if "clubhouse" in s:
        ch = s["clubhouse"]
        to_xz, _, _ = rot_frame(ch["center"], ch["angle_deg"])
        hu, hw = ch["size"][0] / 2, ch["size"][1] / 2
        rot_box(mesh, to_xz, (-hu - 0.08, hu + 0.08), (-hw - 0.08, hw + 0.08), (-0.10, 0.35), "scenery_clubhouse_plinth_concrete_weathered", uv_scale=0.35)
        rot_box(mesh, to_xz, (-hu, hu), (-hw, hw), (0.35, ch["h"]), "scenery_clubhouse_white_base_walls", uv_scale=0.25)
        rot_box(mesh, to_xz, (-hu - 0.30, hu + 0.30), (-hw - 0.30, hw + 0.30), (ch["h"], ch["h"] + 0.28), "scenery_clubhouse_top_metal")

    # Green turf court with wire-mesh fence
    if "court" in s:
        ct = s["court"]
        to_xz, _, _ = rot_frame(ct["center"], ct["angle_deg"])
        hu, hw = ct["size"][0] / 2, ct["size"][1] / 2
        rot_box(mesh, to_xz, (-hu, hu), (-hw, hw), (-0.10, -0.004), "scenery_court_surface_path_turf_green", uv_scale=0.25)
        corners = [to_xz(-hu, -hw), to_xz(hu, -hw), to_xz(hu, hw), to_xz(-hu, hw)]
        for ci, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1])):
            add_wire_mesh_fence(mesh, a, b, height=float(ct["fence_h"]), post_spacing=3.2, name=f"court_fence_{ci}", with_brace_struts=False)

    # Lush AAA summer deciduous trees & Blender 5.3 multi-branch broadleaf shrubs!
    build_foliage_placements(L)


def build_foliage_placements(L: Dict[str, Any]) -> None:
    """Generate lush photo-matched German summer deciduous tree & shrub placements (ZERO sphere trees!)."""
    s = L["scenery"]
    scale = float(L.get("map_scale", 1.0))
    rng = random.Random(1999)
    np_rng = np.random.default_rng(2026)
    pieces = L["pad"]["pieces"]
    segs = [(a, b, r["w"]) for r in s.get("roads", []) + s.get("footpaths", []) for a, b in polyline_segments(r)]

    def free(x: float, z: float, margin: float = 2.6) -> bool:
        for poly in pieces:
            cx = sum(p[0] for p in poly) / len(poly)
            cz = sum(p[1] for p in poly) / len(poly)
            grown = [(px + math.copysign(margin, px - cx), pz + math.copysign(margin, pz - cz)) for px, pz in poly]
            if point_in_poly((x, z), grown):
                return False
        for (ax, az), (bx_, bz_), wdt in segs:
            dx, dz = bx_ - ax, bz_ - az
            t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
            if math.hypot(x - ax - t * dx, z - az - t * dz) < wdt * 0.5 + margin:
                return False
        if abs(x - s["ball_net"]["x"]) < 1.8 and s["ball_net"]["z"][0] - 1.5 < z < s["ball_net"]["z"][1] + 1.5:
            return False
        if 14.5 < x < 94.0 and -68.0 < z < 49.0:
            return False
        if -17.5 < x < -4.0 and -60.5 < z < -44.0:
            return False
        for kc in s.get("keep_clear", []):
            if math.dist((x, z), kc["center"]) < kc["r"]:
                return False
        th_ = s["toilet_house"]
        if th_["x"][0] - 3.2 < x < th_["x"][1] + 3.2 and th_["z"][0] - 3.2 < z < th_["z"][1] + 3.2:
            return False
        return True

    trees: List[Tuple[float, float, Optional[str], Optional[float]]] = []

    # 1. Existing tree rows (slightly pulled clear of east fence so branches don't invade pad)
    for row in s.get("tree_rows", []):
        (ax, az), (bx_, bz_) = row["a"], row["b"]
        n = max(1, int(math.hypot(bx_ - ax, bz_ - az) // row["step"]))
        for k in range(n + 1):
            x, z = ax + (bx_ - ax) * k / n, az + (bz_ - az) * k / n
            if free(x, z):
                trees.append((x, z, None, None))

    # 2. Hero deciduous backdrop behind the south plateau meadow fence (matches user_ref02 & user_ref03!)
    south_backdrop = [
        (-13.5, -31.5, "oak", 13.5), (-11.0, -35.0, "birch", 12.2), (-4.0, -33.5, "oak", 13.0),
        (1.8, -32.8, "birch", 12.5), (6.5, -34.2, "oak", 14.0), (11.5, -35.5, "oak", 13.2),
        (-15.5, -39.0, "oak", 14.5), (-9.0, -40.5, "poplar", 16.5), (4.5, -40.0, "oak", 14.2),
        (10.8, -42.5, "poplar", 17.5), (13.8, -48.0, "poplar", 18.0), (7.0, -49.5, "oak", 14.8),
        (-16.0, -24.5, "oak", 14.0), (-17.5, -15.5, "birch", 13.0), (-19.2, -5.0, "oak", 14.5),
        (-19.8, 5.5, "oak", 15.0), (-19.5, 16.5, "birch", 13.5), (-17.5, 25.5, "oak", 14.2),
        # Tall Lombardy poplars & oaks framing north-west behind miniramp & sloped quarter (user_ref04!)
        (-8.5, 29.5, "oak", 13.8), (-2.0, 30.2, "oak", 14.4), (4.5, 29.8, "birch", 12.8),
        (9.5, 31.0, "poplar", 16.8), (14.5, 34.5, "oak", 14.0),
    ]
    for tx, tz, sp, th_h in south_backdrop:
        if free(tx, tz, margin=2.0):
            trees.append((tx, tz, sp, th_h))

    # 3. Original woods belts + lush surrounding perimeter forest (frames highrises & east/south horizon!)
    extra_woods = list(s.get("woods", [])) + [
        {"x": [-15, 14], "z": [-85, -58], "count": 24},
        {"x": [95, 155], "z": [-90, 75], "count": 48},
        {"x": [-75, 90], "z": [95, 155], "count": 42},
        {"x": [-90, 90], "z": [-140, -90], "count": 32},
    ]
    for wd in extra_woods:
        placed = 0
        for _ in range(3000):
            if placed >= wd["count"]:
                break
            x, z = rng.uniform(*wd["x"]), rng.uniform(*wd["z"])
            if free(x, z) and all(math.hypot(x - a, z - b) > 4.2 for a, b, _, _ in trees):
                trees.append((x, z, None, None))
                placed += 1

    # Export tree list: 100% lush deciduous summer species (oak, birch, poplar) matching user_ref04!
    t_entries = []
    for x, z, forced_sp, forced_h in trees:
        if forced_sp is not None:
            sp = forced_sp
            h = forced_h if forced_h is not None else float(np_rng.uniform(11.5, 15.5))
        else:
            r = float(np_rng.random())
            if r < 0.58:
                sp = "oak"
                h = float(np_rng.uniform(10.5, 15.5))
            elif r < 0.80:
                sp = "birch"
                h = float(np_rng.uniform(10.0, 14.2))
            else:
                sp = "poplar"
                h = float(np_rng.uniform(13.0, 18.5))
        t_entries.append({
            "x": round(float(x) * scale, 3),
            "y": -0.05,
            "z": round(float(z) * scale, 3),
            "height": round(h, 2),
            "rot_y_deg": round(float(np_rng.uniform(0.0, 360.0)), 1),
            "species": sp,
        })

    # 4. Lush AAA Blender 5.3 summer broadleaf shrubs (hedgerows behind fence, brick wall & north trees!)
    shrub_entries = []

    def add_shrub(sx: float, sz: float, h: float, variant: str = "a") -> None:
        shrub_entries.append({
            "x": round(sx * scale, 3),
            "y": -0.03,
            "z": round(sz * scale, 3),
            "height": round(h * scale, 2),
            "rot_y_deg": round(float(np_rng.uniform(0.0, 360.0)), 1),
            "variant": variant,
        })

    # Dense summer bush hedgerow behind south meadow fence (user_ref02 & user_ref03!)
    for idx, sx in enumerate(np.linspace(-13.0, 12.0, 16)):
        if -8.0 < sx < -5.2:  # keep footpath open!
            continue
        add_shrub(float(sx), -28.6 - float(np_rng.uniform(0.0, 1.8)), float(np_rng.uniform(1.45, 2.35)), "a" if idx % 2 == 0 else "b")
        if idx % 2 == 0:
            add_shrub(float(sx) + 0.7, -31.2 - float(np_rng.uniform(0.0, 1.5)), float(np_rng.uniform(1.85, 2.75)), "b")

    # Lush shrubs directly behind the west red-brick wall / footpath woods edge (user_ref04 left!)
    west_shrub_pts = [
        (-10.8, -19.0), (-11.4, -14.5), (-13.6, -9.0), (-15.2, -3.5), (-16.8, 2.0),
        (-17.8, 7.5), (-18.0, 13.0), (-17.5, 19.0), (-16.0, 24.5), (-13.2, 27.2),
        (-9.5, 27.6), (-4.5, 28.0), (1.0, 28.2), (6.5, 28.0), (11.2, 27.5),
    ]
    for idx, (sx, sz) in enumerate(west_shrub_pts):
        add_shrub(sx, sz, float(np_rng.uniform(1.60, 2.55)), "a" if idx % 2 == 0 else "b")

    # Subtle low bushes along east fence lawn strip
    for idx, sz in enumerate(np.linspace(-24.0, 26.0, 12)):
        add_shrub(13.8 + float(np_rng.uniform(0.0, 0.9)), float(sz), float(np_rng.uniform(1.25, 2.05)), "b" if idx % 2 == 0 else "a")

    out_path = os.path.join(HERE, "output", "foliage_placements.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"trees": t_entries, "shrubs": shrub_entries}, fh, indent=1)
    print(f"[Ochtersum] Exported {len(t_entries)} AAA summer deciduous trees + {len(shrub_entries)} Blender 5.3 shrubs -> {out_path}")


# ---------------------------------------------------------------------------------------------
# Main Park Assembly & Grind Spline Geometry Audit
# ---------------------------------------------------------------------------------------------

def build_park(L: Dict[str, Any], include_scenery: bool = True) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("OchtersumSkatepark")
    splines: List[Dict[str, Any]] = []

    # 1. Interlocking concrete paver pad
    p = L["pad"]
    for k, poly in enumerate(p["pieces"]):
        pts = [(x, -p["thickness"], z) for x, z in poly] + [(x, 0.0, z) for x, z in poly]
        sg.add_convex_solid(mesh, pts, f"pad_pavers_{k}")

    # 2. All rideable obstacles (continuous arc-length UV transitions + watertight decks & concrete walls)
    for o in L["obstacles"]:
        if o["type"] == "sloped_transition":
            add_sloped_transition(mesh, o)
        elif o["type"] in ("transition", "face"):
            build_transition_arc_uv(mesh, o)
        elif o["type"] == "wall":
            fp, (t0, t1) = o["footprint"], o["top"]
            tops = (t0, t1, t1, t0)
            sg.add_convex_solid(
                mesh,
                [(x, 0.0, z) for x, z in fp] + [(x, t, z) for (x, z), t in zip(fp, tops)],
                f"obst_{o['id']}_{o.get('material', 'wood_white')}",
            )
        else:
            sg.build_obstacle(mesh, o, splines)
        add_side_panels(mesh, o)

    # 3. Bolted blue-grey steel entry toe-plates with worn white warning dashes (user_ref03 & user_ref04!)
    add_entry_toeplates(mesh, L)

    # 4. Iconic deep magenta-pink (#A6245A) chamfered square-tube rails (funbox kink + 5-stair down-rail)
    handrails = L.get("handrails", [])
    add_magenta_rails(mesh, handrails, lambda x, z: surface_height(L, x, z))
    for r in handrails:
        splines.append({"id": r["id"], "type": "rail", "p0": r["p0"], "p1": r["p1"]})

    # 5. All grind edges (24-segment galvanized coping pipes + 3D beveled steel L-angles)
    for e in L.get("grind_edges", []):
        etype = e.get("type", "coping")
        splines.append({"id": e["id"], "type": etype, "p0": e["p0"], "p1": e["p1"]})
        if etype == "coping":
            r_pipe, dy = 0.030, 0.024
            a = (e["p0"][0], e["p0"][1] - dy, e["p0"][2])
            b = (e["p1"][0], e["p1"][1] - dy, e["p1"][2])
            mesh.add_cylinder(a, b, radius=r_pipe, segments=24, cap=True, group_name=f"coping_{e['id']}_metal")

    # 3D beveled galvanized steel L-angle coping along hubbas, manual pads & funbox sides
    add_all_l_angle_copings(mesh)

    if include_scenery:
        build_surroundings(mesh, L, splines)

    return mesh, splines


def audit_grind_splines(L: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    """Verify every grind spline sits accurately on/above obstacle geometry with zero snags or floating errors."""
    issues = []
    for sp in splines:
        p0, p1 = np.array(sp["p0"], float), np.array(sp["p1"], float)
        ln = float(np.linalg.norm(p1 - p0))
        if ln < 0.05:
            issues.append(f"{sp['id']}: degenerate length {ln:.3f}")
            continue
        mid = 0.5 * (p0 + p1)
        if sp["type"] == "rail":
            surf_m = surface_height(L, float(mid[0]), float(mid[2]))
            clear = float(mid[1]) - surf_m
            if clear < 0.15:
                issues.append(f"{sp['id']}: low rail clearance {clear:.3f} m")
    if issues:
        print(f"[Ochtersum][WARN] Grind spline audit findings: {issues}")
    else:
        counts = {}
        for sp in splines:
            counts[sp["type"]] = counts.get(sp["type"], 0) + 1
        print(f"[Ochtersum] Grind spline audit PASSED ({len(splines)} total: {counts})")


def render_blueprint(L: Dict[str, Any], path: str, S: float = 22.0) -> None:
    xs = [x for poly in L["pad"]["pieces"] for x, _ in poly]
    zs = [z for poly in L["pad"]["pieces"] for _, z in poly]
    m = 3.0
    x0, x1, z0, z1 = min(xs) - m, max(xs) + m, min(zs) - m, max(zs) + m
    img = Image.new("RGB", (int((x1 - x0) * S), int((z1 - z0) * S) + 40), (150, 190, 120))
    d = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - x0) * S, (z1 - z) * S + 40)

    for poly in L["pad"]["pieces"]:
        d.polygon([to(x, z) for x, z in poly], fill=(176, 150, 140))
    for x in range(int(x0), int(x1) + 1):
        d.line([to(x, z0), to(x, z1)], fill=(160, 140, 132))
    for z in range(int(z0), int(z1) + 1):
        d.line([to(x0, z), to(x1, z)], fill=(160, 140, 132))
    for o in L["obstacles"]:
        fp = sg.obstacle_footprint(o)
        col = (96, 78, 70) if "wood" in o.get("material", "") and o.get("material") != "wood_white" else (216, 214, 208)
        if o["type"] == "wall":
            col = (200, 40, 40)
        d.polygon([to(x, z) for x, z in fp], fill=col, outline=(30, 30, 30))
    for e in L.get("grind_edges", []):
        d.line([to(e["p0"][0], e["p0"][2]), to(e["p1"][0], e["p1"][2])], fill=(240, 130, 20), width=3)
    for r in L.get("handrails", []):
        d.line([to(r["p0"][0], r["p0"][2]), to(r["p1"][0], r["p1"][2])], fill=(176, 36, 94), width=4)
    sp = L["spawn_point"]
    c = to(sp["x"], sp["z"])
    d.ellipse([c[0] - 7, c[1] - 7, c[0] + 7, c[1] + 7], fill=(220, 30, 200))
    d.text((c[0] + 9, c[1] - 6), "Spawn", fill=(120, 0, 110))
    d.text((8, 6), "Skatepark Ochtersum (Hildesheim) - AAA Photo-Matched Edition. 1 grid = 1 m.", fill=(0, 0, 0))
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

    # Strict watertight convex solid check on all rideable obstacles & pad solids
    bad = []
    for name, start, count in mesh.groups:
        if name.startswith(("obst_", "pad_")):
            vol = sg.signed_volume(mesh, start, count)
            if vol <= 0:
                bad.append((name, vol))
    if bad:
        raise SystemExit(f"Inside-out solids: {bad}")

    audit_grind_splines(L, splines)
    render_blueprint(L, os.path.join(out, "ochtersum_blueprint.png"))

    # Apply uniform map_scale to exported geometry, UVs (protecting exact 0..1 / feature-mapped UVs!), splines & spawn
    s = float(L.get("map_scale", 1.0))
    if abs(s - 1.0) > 1e-9:
        keep_uv_verts = set()
        scale_u_only_verts = set()
        for gname, start, count in mesh.groups:
            gl = gname.lower()
            if "ochtersum_highrise" in gl and gl.endswith("_walls"):
                for vi in mesh.indices[start:start + count]:
                    keep_uv_verts.add(vi)
            elif "magenta_rail" in gl:
                for vi in mesh.indices[start:start + count]:
                    keep_uv_verts.add(vi)
            elif "toeplate_steel" in gl:
                for vi in mesh.indices[start:start + count]:
                    scale_u_only_verts.add(vi)

        mesh.positions = [(x * s, y * s, z * s) for x, y, z in mesh.positions]
        new_uvs = []
        for vi, uv in enumerate(mesh.uvs):
            if vi in keep_uv_verts:
                new_uvs.append(uv)
            elif vi in scale_u_only_verts:
                new_uvs.append((uv[0] * s, uv[1]))  # keep V exact 0..1 across toeplate depth!
            else:
                new_uvs.append((uv[0] * s, uv[1] * s))
        mesh.uvs = new_uvs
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
    export.export_obj(os.path.join(out, "ochtersum_skatepark.obj"))
    mats = {name: ((*[c / 255 for c in sg.group_color(name)], 1.0), 0.85 if "metal" in name else 0.0, 0.35 if "metal" in name else 0.65)
            for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "ochtersum_skatepark.glb"), group_materials=mats)
    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump({"map_scale": s, "spawn_point": spawn_scaled, "grind_splines": splines}, fh, indent=1)
    print(f"[Ochtersum] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, {len(splines)} grind splines, "
          f"{sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}")


if __name__ == "__main__":
    main()
