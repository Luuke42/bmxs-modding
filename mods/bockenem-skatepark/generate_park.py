"""1:1 Reference 3D Generator for Skatepark Bockenem (Jugendtreff 'Konfetti', Karl-Binder-Str. 6).

Reconstructed from Google Maps aerial + 6 ground-level reference photos in references/.
Generates:
- output/bockenem_skatepark.obj & .glb         (Full park + Jugendtreff Konfetti surroundings)
- output/bockenem_obstacles_only.obj & .glb    (Rideable pad + Populär concrete obstacles only)
- output/grind_splines.json                    (World-space coordinates for rails, copings, hubba & curb)
- output/asphalt_{albedo,normal,hdrp_maskmap}.png
- output/concrete_{albedo,normal,hdrp_maskmap}.png
- output/bockenem_blueprint.png                (Top-down dimensioned plan matching aerial photo)
- output/preview_looking_north.png             (3D shaded perspective matching ref04_overview_looking_north.jpg)
- output/preview_isometric.png                 (Elevated 3/4 shaded overview of the entire park)
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import math
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))

from mesh_utils import MeshBuilder, height_to_normal, pack_hdrp_mask_map


def rotate_xz(x: float, z: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return (x * c + z * s, -x * s + z * c)


def local_to_world(
    lx: float, ly: float, lz: float, origin: Tuple[float, float, float], rot_y_deg: float
) -> Tuple[float, float, float]:
    rx, rz = rotate_xz(lx, lz, rot_y_deg)
    return (origin[0] + rx, origin[1] + ly, origin[2] + rz)


def add_polygon_slab(
    mesh: MeshBuilder,
    poly_xz: List[Tuple[float, float]],
    top_y: float,
    thickness: float,
    group_name: str,
    uv_scale: float = 0.25,
) -> None:
    """Extrude a convex XZ polygon downward from `top_y` by `thickness`."""
    start = mesh.begin_group(group_name)
    n = len(poly_xz)
    bot_y = top_y - thickness

    # Ensure counter-clockwise winding in (x, -z) -> upward normal +Y
    cx = sum(p[0] for p in poly_xz) / n
    cz = sum(p[1] for p in poly_xz) / n

    # Top face (+Y)
    c_top = mesh.add_vertex((cx, top_y, cz), (0.0, 1.0, 0.0), (cx * uv_scale, cz * uv_scale))
    top_ring = [mesh.add_vertex((x, top_y, z), (0.0, 1.0, 0.0), (x * uv_scale, z * uv_scale)) for x, z in poly_xz]
    # Check signed area to keep +Y winding consistent
    area2 = sum(
        poly_xz[i][0] * poly_xz[(i + 1) % n][1] - poly_xz[(i + 1) % n][0] * poly_xz[i][1]
        for i in range(n)
    )
    for i in range(n):
        ni = (i + 1) % n
        if area2 < 0:
            mesh.add_triangle(c_top, top_ring[i], top_ring[ni])
        else:
            mesh.add_triangle(c_top, top_ring[ni], top_ring[i])

    # Bottom face (-Y)
    c_bot = mesh.add_vertex((cx, bot_y, cz), (0.0, -1.0, 0.0), (cx * uv_scale, cz * uv_scale))
    bot_ring = [mesh.add_vertex((x, bot_y, z), (0.0, -1.0, 0.0), (x * uv_scale, z * uv_scale)) for x, z in poly_xz]
    for i in range(n):
        ni = (i + 1) % n
        if area2 < 0:
            mesh.add_triangle(c_bot, bot_ring[ni], bot_ring[i])
        else:
            mesh.add_triangle(c_bot, bot_ring[i], bot_ring[ni])

    # Perimeter sides
    for i in range(n):
        ni = (i + 1) % n
        x0, z0 = poly_xz[i]
        x1, z1 = poly_xz[ni]
        dx, dz = x1 - x0, z1 - z0
        seg = math.hypot(dx, dz)
        if seg < 1e-6:
            continue
        sgn = 1.0 if area2 < 0 else -1.0
        nx, nz = sgn * (-dz / seg), sgn * (dx / seg)
        v0 = mesh.add_vertex((x0, bot_y, z0), (nx, 0.0, nz), (0.0, 0.0))
        v1 = mesh.add_vertex((x1, bot_y, z1), (nx, 0.0, nz), (seg * uv_scale, 0.0))
        v2 = mesh.add_vertex((x1, top_y, z1), (nx, 0.0, nz), (seg * uv_scale, thickness * uv_scale))
        v3 = mesh.add_vertex((x0, top_y, z0), (nx, 0.0, nz), (0.0, thickness * uv_scale))
        mesh.add_quad(v0, v1, v2, v3)

    mesh.end_group(group_name, start)


def add_extruded_profile(
    mesh: MeshBuilder,
    profile_yz: List[Tuple[float, float]],
    width_x: float,
    origin: Tuple[float, float, float],
    rot_y_deg: float,
    group_name: str,
) -> None:
    """Extrude a closed 2D (z_local, y_local) ramp profile along local X [-w/2, +w/2].

    Produces a closed, outward-facing solid: triangle winding and normals both point out of the
    ramp, which Unity needs for backface culling and PhysX MeshColliders. The side caps are
    ear-clipped, so concave profiles (quarter-pipe curves) get no triangles outside the shape.
    """
    start = mesh.begin_group(group_name)
    hx = width_x * 0.5

    # Drop duplicate consecutive points (incl. last == first)
    pts: List[Tuple[float, float]] = []
    for p in profile_yz:
        if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 1e-6:
            pts.append((float(p[0]), float(p[1])))
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) <= 1e-6:
        pts.pop()
    n_pts = len(pts)

    # Make the profile counter-clockwise in (z right, y up)
    if polygon_area2(pts) < 0:
        pts.reverse()

    dist_acc = 0.0
    for i in range(n_pts):
        z0, y0 = pts[i]
        z1, y1 = pts[(i + 1) % n_pts]
        dz, dy = z1 - z0, y1 - y0
        seg = math.hypot(dz, dy)
        # Outward normal of a CCW edge (dz, dy) is (dy, -dz) in (z, y)
        nz_loc = dy / seg
        ny_loc = -dz / seg
        rnx, rnz = rotate_xz(0.0, nz_loc, rot_y_deg)
        nw = (rnx, ny_loc, rnz)

        v0 = mesh.add_vertex(local_to_world(-hx, y0, z0, origin, rot_y_deg), nw, (0.0, dist_acc))
        v1 = mesh.add_vertex(local_to_world(hx, y0, z0, origin, rot_y_deg), nw, (width_x, dist_acc))
        v2 = mesh.add_vertex(local_to_world(hx, y1, z1, origin, rot_y_deg), nw, (width_x, dist_acc + seg))
        v3 = mesh.add_vertex(local_to_world(-hx, y1, z1, origin, rot_y_deg), nw, (0.0, dist_acc + seg))
        mesh.add_quad(v0, v1, v2, v3)  # geometric normal == outward for a CCW profile
        dist_acc += seg

    cap_tris = triangulate_polygon_2d(pts)  # CCW triangles in (z, y)

    nl = rotate_xz(-1.0, 0.0, rot_y_deg)
    n_left = (nl[0], 0.0, nl[1])
    ring_l = [mesh.add_vertex(local_to_world(-hx, y, z, origin, rot_y_deg), n_left, (z, y)) for z, y in pts]
    for a, b, c in cap_tris:
        mesh.add_triangle(ring_l[a], ring_l[b], ring_l[c])  # CCW in (z, y) faces -X

    nr = rotate_xz(1.0, 0.0, rot_y_deg)
    n_right = (nr[0], 0.0, nr[1])
    ring_r = [mesh.add_vertex(local_to_world(hx, y, z, origin, rot_y_deg), n_right, (z, y)) for z, y in pts]
    for a, b, c in cap_tris:
        mesh.add_triangle(ring_r[a], ring_r[c], ring_r[b])  # reversed -> faces +X

    mesh.end_group(group_name, start)


def polygon_area2(pts: List[Tuple[float, float]]) -> float:
    """Twice the signed area of a 2D polygon (positive = counter-clockwise)."""
    n = len(pts)
    return sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))


def triangulate_polygon_2d(pts: List[Tuple[float, float]]) -> List[Tuple[int, int, int]]:
    """Ear-clipping triangulation of a simple CCW polygon; returns CCW index triples."""

    def cross(o: Tuple[float, float], a: Tuple[float, float], b: Tuple[float, float]) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p: Tuple[float, float], a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> bool:
        return cross(a, b, p) >= -1e-12 and cross(b, c, p) >= -1e-12 and cross(c, a, p) >= -1e-12

    idx = list(range(len(pts)))
    tris: List[Tuple[int, int, int]] = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        clipped = False
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross(a, b, c) <= 1e-12:
                continue  # reflex or collinear corner
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            clipped = True
            break
        if not clipped:
            # Only collinear corners left: drop one and continue
            for k in range(len(idx)):
                a, b, c = pts[idx[k - 1]], pts[idx[k]], pts[idx[(k + 1) % len(idx)]]
                if abs(cross(a, b, c)) <= 1e-12:
                    idx.pop(k)
                    break
            else:
                break
    if len(idx) == 3 and cross(pts[idx[0]], pts[idx[1]], pts[idx[2]]) > 1e-12:
        tris.append((idx[0], idx[1], idx[2]))
    return tris


def add_guardrail(
    mesh: MeshBuilder,
    width_x: float,
    deck_z_front: float,
    deck_z_back: float,
    deck_y: float,
    rail_height: float,
    origin: Tuple[float, float, float],
    rot_y_deg: float,
    group_prefix: str,
) -> None:
    """Build authentic Populär 3-sided galvanized vertical-picket safety guardrail."""
    hx = width_x * 0.5 - 0.05
    z_f = deck_z_front - 0.08
    z_b = deck_z_back + 0.05
    y0 = deck_y
    y_bot_rail = deck_y + 0.14
    y_top_rail = deck_y + rail_height

    def seg_box(p0_l: Tuple[float, float, float], p1_l: Tuple[float, float, float], radius: float, gname: str) -> None:
        w0 = local_to_world(*p0_l, origin, rot_y_deg)
        w1 = local_to_world(*p1_l, origin, rot_y_deg)
        mesh.add_cylinder(w0, w1, radius=radius, segments=8, group_name=gname)

    g = f"{group_prefix}_metal_railing"
    y_bot_rail = deck_y + 0.10
    y_mid_rail = y_top_rail - 0.17
    # posts: 4 corners and one in the middle of the back (owner's photo of the quarter, ref10)
    for px, pz in ((-hx, z_f), (-hx, z_b), (hx, z_b), (hx, z_f), (0.0, z_b)):
        seg_box((px, y0, pz), (px, y_top_rail, pz), 0.026, g)

    # bottom, upper and top rails along the left, back and right deck edges
    for ry in (y_bot_rail, y_mid_rail, y_top_rail):
        seg_box((-hx, ry, z_f), (-hx, ry, z_b), 0.02, g)
        seg_box((-hx, ry, z_b), (hx, ry, z_b), 0.02, g)
        seg_box((hx, ry, z_b), (hx, ry, z_f), 0.02, g)

    # vertical pickets between the bottom and the upper rail, about 12 cm apart
    back_count = max(4, int(round((2 * hx) / 0.12)))
    for i in range(1, back_count):
        px = -hx + (2.0 * hx) * (i / back_count)
        if abs(px) > 0.04:
            seg_box((px, y_bot_rail, z_b), (px, y_mid_rail, z_b), 0.009, g)
    side_len = abs(z_f - z_b)
    side_count = max(3, int(round(side_len / 0.12)))
    for sx in (-hx, hx):
        for i in range(1, side_count):
            pz = z_b + (z_f - z_b) * (i / side_count)
            seg_box((sx, y_bot_rail, pz), (sx, y_mid_rail, pz), 0.009, g)


def build_north_populaer_bank(
    mesh: MeshBuilder,
    cfg: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    """Build the North Populär precast concrete Bank Ramp with curved bottom & rounded rollover top (ref06)."""
    ox, oz = float(cfg["x"]), float(cfg["z"])
    w = float(cfg["width"])
    h = float(cfg["height"])
    c_bot = float(cfg["lower_curve_len"])
    s_flat = float(cfg["flat_slope_len"])
    c_top = float(cfg["upper_curve_len"])
    deck = float(cfg["deck_depth"])
    rot = float(cfg["rot_y_deg"])
    origin = (ox, 0.0, oz)

    # Local +Z faces into the park (downward ramp); local -Z is the rear deck.
    total_run = c_bot + s_flat + c_top
    # Smooth C1 curve from (z = total_run, y = 0) up to (z = 0, y = h)
    # Using piecewise quadratic-linear-quadratic blend for exact Populär bank profile
    slope_dy = h / (0.5 * c_bot + s_flat + 0.5 * c_top)

    def eval_bank_y(d_from_bottom: float) -> float:
        if d_from_bottom <= c_bot:
            t = d_from_bottom / max(c_bot, 1e-4)
            return 0.5 * slope_dy * c_bot * (t * t)
        if d_from_bottom <= c_bot + s_flat:
            return 0.5 * slope_dy * c_bot + slope_dy * (d_from_bottom - c_bot)
        rem = total_run - d_from_bottom
        t = max(0.0, rem / max(c_top, 1e-4))
        return h - 0.5 * slope_dy * c_top * (t * t)

    steps = 20
    profile: List[Tuple[float, float]] = [(-deck, 0.0), (-deck, h)]
    for i in range(steps + 1):
        d = total_run * (1.0 - i / steps)
        z_loc = total_run - d
        y_loc = eval_bank_y(d)
        profile.append((z_loc, y_loc))

    add_extruded_profile(mesh, profile, w, origin, rot, cfg["id"])

    # Galvanized steel entry transition plate at bottom lip
    plate_z = total_run + 0.14
    plate_center = local_to_world(0.0, 0.006, plate_z, origin, rot)
    mesh.add_box(plate_center, (w, 0.012, 0.30), rot_y_deg=rot, group_name=f"{cfg['id']}_metal_lip")

    # 3-sided galvanized vertical-picket safety guardrail (ref06)
    add_guardrail(mesh, w, 0.0, -deck, h, float(cfg["railing_height"]), origin, rot, cfg["id"])

    # Top rollover lip grind spline
    p0 = local_to_world(-w * 0.5, h, 0.0, origin, rot)
    p1 = local_to_world(w * 0.5, h, 0.0, origin, rot)
    # Bank roll-in crest to top deck: intentionally NO grind spline (smooth bank-to-flat roll-in)


def build_south_populaer_quarter(
    mesh: MeshBuilder,
    cfg: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    """Build the South Populär precast concrete Quarter Pipe (ref04 foreground right & ref05 background)."""
    ox, oz = float(cfg["x"]), float(cfg["z"])
    w = float(cfg["width"])
    h = float(cfg["height"])
    r = max(float(cfg["radius"]), h + 0.08)
    deck = float(cfg["deck_depth"])
    rot = float(cfg["rot_y_deg"])
    origin = (ox, 0.0, oz)

    theta_max = math.acos(max(-1.0, min(1.0, (r - h) / r)))
    run_len = r * math.sin(theta_max)
    steps = 18

    profile: List[Tuple[float, float]] = [(-deck, 0.0), (-deck, h)]
    for i in range(steps + 1):
        t = i / steps
        ang = theta_max * (1.0 - t)
        # Go from lip (z=0, y=h) down curve to bottom (z=+run_len, y=0)
        ang_top = theta_max * t
        z_loc = r * math.sin(theta_max) - r * math.sin(theta_max - ang_top)
        y_loc = r - r * math.cos(theta_max - ang_top)
        profile.append((z_loc, y_loc))

    add_extruded_profile(mesh, profile, w, origin, rot, cfg["id"])

    # Galvanized steel entry transition plate at bottom lip
    plate_center = local_to_world(0.0, 0.006, run_len + 0.14, origin, rot)
    mesh.add_box(plate_center, (w, 0.012, 0.30), rot_y_deg=rot, group_name=f"{cfg['id']}_metal_lip")

    # Steel coping bar along top transition edge
    p0 = local_to_world(-w * 0.5, h + 0.014, 0.0, origin, rot)
    p1 = local_to_world(w * 0.5, h + 0.014, 0.0, origin, rot)
    mesh.add_cylinder(p0, p1, radius=0.030, segments=12, group_name=f"{cfg['id']}_metal_coping")
    splines.append({"id": f"{cfg['id']}_coping", "type": "coping", "p0": list(p0), "p1": list(p1)})

    # 3-sided galvanized vertical-picket safety guardrail
    add_guardrail(mesh, w, 0.0, -deck, h, float(cfg["railing_height"]), origin, rot, cfg["id"])


def build_central_populaer_funbox(
    mesh: MeshBuilder,
    cfg: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    """Build Bockenem's signature central Populär Funbox:
    - North & South concrete banks
    - West 3-sided hipped pyramid bank (ref04 left, ref05 right)
    - East up-flat-down concrete Hubba ledge with steel coping (ref02, ref04, ref05)
    - East 3-stair concrete set tucked next to the hubba (ref02, ref04)
    """
    ox, oz = float(cfg["x"]), float(cfg["z"])
    rot = float(cfg["rot_y_deg"])
    origin = (ox, 0.0, oz)
    dw = float(cfg["deck_width_x"])
    dl = float(cfg["deck_length_z"])
    h = float(cfg["height"])
    bn = float(cfg["north_bank_len"])
    bs = float(cfg["south_bank_len"])
    hw_hip = float(cfg["west_hip_len"])

    x_w = -dw * 0.5
    x_e = dw * 0.5
    z_s = -dl * 0.5
    z_n = dl * 0.5

    x_hip = x_w - hw_hip
    z_south_foot = z_s - bs
    z_north_foot = z_n + bn

    # Build welded multi-face hipped funbox body (top deck + 3 banks + 2 triangular hip corners + east vertical wall)
    start = mesh.begin_group(f"{cfg['id']}_body")

    def add_face(pts_local: List[Tuple[float, float, float]]) -> None:
        wpts = [local_to_world(*p, origin, rot) for p in pts_local]
        v0 = np.array(wpts[0])
        v1 = np.array(wpts[1])
        v2 = np.array(wpts[2])
        n = np.cross(v1 - v0, v2 - v0)
        nl = float(np.linalg.norm(n))
        norm = tuple(n / nl) if nl > 1e-6 else (0.0, 1.0, 0.0)
        idxs = [mesh.add_vertex(wp, norm, (wp[0] * 0.4, wp[2] * 0.4)) for wp in wpts]
        if len(idxs) == 3:
            mesh.add_triangle(idxs[0], idxs[1], idxs[2])
        elif len(idxs) == 4:
            mesh.add_quad(idxs[0], idxs[1], idxs[2], idxs[3])

    # Deck corners at Y=h
    d_sw = (x_w, h, z_s)
    d_se = (x_e, h, z_s)
    d_ne = (x_e, h, z_n)
    d_nw = (x_w, h, z_n)

    # Ground footprint corners at Y=0
    g_sw_hip = (x_hip, 0.0, z_south_foot)
    g_sw_mid = (x_w, 0.0, z_south_foot)
    g_se = (x_e, 0.0, z_south_foot)
    g_ne = (x_e, 0.0, z_north_foot)
    g_nw_mid = (x_w, 0.0, z_north_foot)
    g_nw_hip = (x_hip, 0.0, z_north_foot)
    g_w_s = (x_hip, 0.0, z_s)
    g_w_n = (x_hip, 0.0, z_n)

    # Top flat deck (+Y)
    add_face([d_sw, d_nw, d_ne, d_se])
    # South bank facing -Z
    add_face([g_sw_mid, d_sw, d_se, g_se])
    # North bank facing +Z
    add_face([d_nw, g_nw_mid, g_ne, d_ne])
    # West bank facing -X
    add_face([g_w_n, d_nw, d_sw, g_w_s])
    # SW Hipped pyramid corner (two crisp triangles meeting at the miter hip line d_sw -> g_sw_hip)
    add_face([d_sw, g_sw_mid, g_sw_hip])
    add_face([d_sw, g_sw_hip, g_w_s])
    # NW Hipped pyramid corner (two crisp triangles meeting at d_nw -> g_nw_hip)
    add_face([d_nw, g_nw_hip, g_nw_mid])
    add_face([d_nw, g_w_n, g_nw_hip])
    # East vertical closure wall (+X)
    add_face([g_se, d_se, d_ne, g_ne])
    add_face([g_se, d_se, (x_e, 0.0, z_s)])
    add_face([(x_e, 0.0, z_n), d_ne, g_ne])
    mesh.end_group(f"{cfg['id']}_body", start)

    # Galvanized steel bottom transition plates around South, North, and West perimeter (ref02, ref04, ref05)
    mesh.add_box(local_to_world((x_hip + x_e) * 0.5, 0.006, z_south_foot - 0.14, origin, rot), (x_e - x_hip, 0.012, 0.28), rot_y_deg=rot, group_name=f"{cfg['id']}_metal_lip_s")
    mesh.add_box(local_to_world((x_hip + x_e) * 0.5, 0.006, z_north_foot + 0.14, origin, rot), (x_e - x_hip, 0.012, 0.28), rot_y_deg=rot, group_name=f"{cfg['id']}_metal_lip_n")
    mesh.add_box(local_to_world(x_hip - 0.14, 0.006, (z_north_foot + z_south_foot) * 0.5, origin, rot),
                 (0.28, 0.012, z_north_foot - z_south_foot + 0.56), rot_y_deg=rot, group_name=f"{cfg['id']}_metal_lip_w")

    # East Up-Flat-Down Concrete Hubba Ledge (ref02, ref04, ref05)
    hub_w = float(cfg["hubba_width"])
    hub_rise = float(cfg["hubba_ledge_rise"])
    hub_end = float(cfg.get("hubba_end_height", hub_rise))
    hub_x = x_e + hub_w * 0.5 - 0.08  # slightly overlaps east deck edge just like real Populär hubba
    hub_profile = [
        (z_south_foot, 0.0),
        (z_south_foot, hub_end),
        (z_s, h + hub_rise),
        (z_n, h + hub_rise),
        (z_north_foot, hub_end),
        (z_north_foot, 0.0),
    ]
    hub_origin = local_to_world(hub_x, 0.0, 0.0, origin, rot)
    add_extruded_profile(mesh, hub_profile, hub_w, hub_origin, rot, f"{cfg['id']}_hubba")

    # Steel angle-iron coping + 3 grind spline segments along Hubba top (up, flat, down)
    for edge_dx, side_lbl in ((-hub_w * 0.46, "inner"), (hub_w * 0.46, "outer")):
        pts_h = [
            local_to_world(hub_x + edge_dx, hub_end, z_south_foot, origin, rot),
            local_to_world(hub_x + edge_dx, h + hub_rise, z_s, origin, rot),
            local_to_world(hub_x + edge_dx, h + hub_rise, z_n, origin, rot),
            local_to_world(hub_x + edge_dx, hub_end, z_north_foot, origin, rot),
        ]
        for k, seg_name in enumerate(("south_up", "top_flat", "north_down")):
            mesh.add_cylinder(pts_h[k], pts_h[k + 1], radius=0.018, segments=8, group_name=f"{cfg['id']}_metal_hubba_coping")
            splines.append({
                "id": f"{cfg['id']}_hubba_{side_lbl}_{seg_name}",
                "type": "ledge",
                "p0": list(pts_h[k]),
                "p1": list(pts_h[k + 1]),
            })

    # East Side Concrete Stair Set tucked directly along the East side of the Hubba (ref02 & ref04):
    # Top landing aligns cleanly with the center deck (z_s .. z_n) at Y = h, and 3 concrete steps
    # descend southward alongside the South slope of the Hubba (leaving the bottom step near the backpack in ref02/ref04).
    n_stairs = int(cfg["stair_count"])
    st_w = float(cfg["stair_width"])
    st_tread = float(cfg["stair_tread"])
    st_x = x_e + hub_w - 0.08 + st_w * 0.5
    h_e = float(cfg.get("east_landing_height", h))
    z_east_foot = z_n + float(cfg.get("east_bank_len", bn))

    # Full flat top platform on the East side of the Hubba deck (connects from North side around to the stairs)
    mesh.add_box(
        local_to_world(st_x, h_e * 0.5, 0.0, origin, rot),
        (st_w, h_e, dl),
        rot_y_deg=rot,
        group_name=f"{cfg['id']}_stairs_landing",
    )
    # North-facing bank on the East side of the Hubba (clearly visible on left of Hubba in ref08!)
    north_stair_bank = [(z_n, 0.0), (z_n, h_e), (z_east_foot, 0.0)]
    add_extruded_profile(
        mesh,
        north_stair_bank,
        st_w,
        local_to_world(st_x, 0.0, 0.0, origin, rot),
        rot,
        f"{cfg['id']}_stairs_north_rollin",
    )
    # Continuous galvanized steel bottom transition plate at foot of East North-facing bank (ref08)
    mesh.add_box(
        local_to_world(st_x, 0.006, z_east_foot + 0.14, origin, rot),
        (st_w, 0.012, 0.28),
        rot_y_deg=rot,
        group_name=f"{cfg['id']}_metal_lip_east_n",
    )

    # 3 descending concrete steps along the South side of the Hubba (descending from z_s southward)
    step_rise = h_e / (n_stairs + 1)
    for i in range(n_stairs):
        step_h = h_e - (i + 1) * step_rise
        step_z = z_s - (i + 0.5) * st_tread
        mesh.add_box(
            local_to_world(st_x, step_h * 0.5, step_z, origin, rot),
            (st_w, step_h, st_tread),
            rot_y_deg=rot,
            group_name=f"{cfg['id']}_stair_{i+1}",
        )


def build_concrete_curb(
    mesh: MeshBuilder,
    cfg: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    """Build West 2-segment precast concrete curb / grind box with steel coping (ref01 & ref03)."""
    ox, oz = float(cfg["x"]), float(cfg["z"])
    length = float(cfg["length"])
    w = float(cfg["width"])
    h = float(cfg["height"])
    rot = float(cfg["rot_y_deg"])
    origin = (ox, 0.0, oz)

    # Two precast modular concrete halves with subtle 1cm center joint (visible in ref01)
    half_l = length * 0.5 - 0.006
    mesh.add_box(local_to_world(-length * 0.25, h * 0.5, 0.0, origin, rot), (half_l, h, w), rot_y_deg=rot, group_name=f"{cfg['id']}_block_a")
    mesh.add_box(local_to_world(length * 0.25, h * 0.5, 0.0, origin, rot), (half_l, h, w), rot_y_deg=rot, group_name=f"{cfg['id']}_block_b")

    # Steel angle-iron coping along both long top edges
    for side_lbl, sz in (("edge_a", -w * 0.5 + 0.015), ("edge_b", w * 0.5 - 0.015)):
        p0 = local_to_world(-length * 0.5, h, sz, origin, rot)
        p1 = local_to_world(length * 0.5, h, sz, origin, rot)
        mesh.add_cylinder(p0, p1, radius=0.018, segments=8, group_name=f"{cfg['id']}_metal_coping")
        splines.append({"id": f"{cfg['id']}_{side_lbl}", "type": "ledge", "p0": list(p0), "p1": list(p1)})


def build_square_flatbar(
    mesh: MeshBuilder,
    cfg: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    """Build West galvanized square-tube 4-leg flatbar rail (ref02 & ref03)."""
    ox, oz = float(cfg["x"]), float(cfg["z"])
    length = float(cfg["length"])
    h = float(cfg["height"])
    bw = float(cfg["bar_width"])
    bh = float(cfg["bar_height"])
    n_legs = int(cfg.get("legs", 4))
    rot = float(cfg["rot_y_deg"])
    origin = (ox, 0.0, oz)

    # Top square horizontal rail
    mesh.add_box(
        local_to_world(0.0, h - bh * 0.5, 0.0, origin, rot),
        (length, bh, bw),
        rot_y_deg=rot,
        group_name=f"{cfg['id']}_metal_rail",
    )

    # 4 square vertical posts straight into asphalt (matching ref03)
    post_h = h - bh
    for i in range(n_legs):
        t = -0.5 + (i / max(1, n_legs - 1))
        px = t * (length - bw)
        mesh.add_box(
            local_to_world(px, post_h * 0.5, 0.0, origin, rot),
            (bw, post_h, bw),
            rot_y_deg=rot,
            group_name=f"{cfg['id']}_metal_leg_{i+1}",
        )

    p0 = local_to_world(-length * 0.5, h, 0.0, origin, rot)
    p1 = local_to_world(length * 0.5, h, 0.0, origin, rot)
    splines.append({"id": cfg["id"], "type": "rail", "p0": list(p0), "p1": list(p1)})


def add_pitched_building(
    mesh: MeshBuilder,
    b: Dict[str, Any],
    prefix: str,
) -> None:
    """Build a simple rectangular building with pitched gable roof (Jugendtreff Konfetti / pavilion)."""
    ox, oz = float(b["x"]), float(b["z"])
    wx, lz = float(b["width_x"]), float(b["length_z"])
    wh, rp = float(b["wall_height"]), float(b["roof_peak"])
    rot = float(b["rot_y_deg"])
    origin = (ox, 0.0, oz)

    # Main walls
    mesh.add_box(local_to_world(0.0, wh * 0.5, 0.0, origin, rot), (wx, wh, lz), rot_y_deg=rot, group_name=f"scenery_{prefix}_walls")

    # Pitched roof prism extruded along Z (profile in local X, Y -> rotate +90 around Y to reuse add_extruded_profile)
    overhang = 0.45
    roof_profile = [
        (-(wx * 0.5 + overhang), wh - 0.12),
        (0.0, rp),
        (wx * 0.5 + overhang, wh - 0.12),
    ]
    add_extruded_profile(mesh, roof_profile, lz + 0.7, origin, rot + 90.0, f"scenery_{prefix}_roof")


def add_konfetti_building(mesh: MeshBuilder, b: Dict[str, Any], prefix: str) -> None:
    """Build authentic two-tone Jugendtreff Konfetti building (ref07):
    white plastered ground floor, dark red-brown upper floor with green-framed windows, pitched red tile roof.
    """
    ox, oz = float(b["x"]), float(b["z"])
    wx, lz = float(b["width_x"]), float(b["length_z"])
    wh, rp = float(b["wall_height"]), float(b["roof_peak"])
    rot = float(b["rot_y_deg"])
    origin = (ox, 0.0, oz)

    # White plastered lower story (0 .. 2.65m)
    lower_h = 2.65
    upper_h = wh - lower_h
    mesh.add_box(local_to_world(0.0, lower_h * 0.5, 0.0, origin, rot), (wx, lower_h, lz), rot_y_deg=rot, group_name=f"scenery_{prefix}_white_base")
    # Red-brown timber upper story (2.65 .. 5.6m)
    mesh.add_box(local_to_world(0.0, lower_h + upper_h * 0.5, 0.0, origin, rot), (wx + 0.08, upper_h, lz + 0.08), rot_y_deg=rot, group_name=f"scenery_{prefix}_walls")

    # Upper-floor green-framed windows facing the skatepark (-X facade, visible in ref07)
    n_win = 8
    for i in range(n_win):
        wz = -lz * 0.42 + (lz * 0.84) * (i / max(1, n_win - 1))
        mesh.add_box(local_to_world(-wx * 0.5 - 0.06, lower_h + upper_h * 0.52, wz, origin, rot), (0.08, 1.15, 0.92), rot_y_deg=rot, group_name=f"scenery_{prefix}_window_frame")
        mesh.add_box(local_to_world(-wx * 0.5 - 0.10, lower_h + upper_h * 0.52, wz, origin, rot), (0.05, 0.88, 0.66), rot_y_deg=rot, group_name=f"scenery_{prefix}_window_glass")

    # Pitched red clay-tile roof
    overhang = 0.45
    roof_profile = [
        (-(wx * 0.5 + overhang), wh - 0.12),
        (0.0, rp),
        (wx * 0.5 + overhang, wh - 0.12),
    ]
    add_extruded_profile(mesh, roof_profile, lz + 0.7, origin, rot + 90.0, f"scenery_{prefix}_roof")


def add_organic_icosphere(
    mesh: MeshBuilder,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    seed: int,
    roughness: float,
    group_name: str,
    lat_segs: int = 7,
    lon_segs: int = 10,
) -> None:
    """Add a ruffled organic foliage cluster (perturbed ellipsoid) with natural irregular volume."""
    start = mesh.begin_group(group_name)
    rng = np.random.default_rng(seed)
    cx, cy, cz = center
    rx, ry, rz = radii

    grid: List[List[int]] = []
    # Precompute consistent seam perturbations so lon=0 == lon=lon_segs
    pert = rng.uniform(1.0 - roughness, 1.0 + roughness, (lat_segs + 1, lon_segs))

    for i in range(lat_segs + 1):
        v = i / lat_segs
        phi = v * math.pi  # 0 (top) .. pi (bottom)
        sin_p = math.sin(phi)
        cos_p = math.cos(phi)
        ring: List[int] = []
        for j in range(lon_segs + 1):
            u = j / lon_segs
            theta = u * 2.0 * math.pi
            p_mul = 1.0 if (i == 0 or i == lat_segs) else float(pert[i, j % lon_segs])
            lx = sin_p * math.cos(theta) * rx * p_mul
            ly = cos_p * ry * p_mul
            lz = sin_p * math.sin(theta) * rz * p_mul
            nx = sin_p * math.cos(theta)
            ny = cos_p
            nz = sin_p * math.sin(theta)
            ring.append(mesh.add_vertex((cx + lx, cy + ly, cz + lz), (nx, ny, nz), (u * 2.0, v * 2.0)))
        grid.append(ring)

    for i in range(lat_segs):
        for j in range(lon_segs):
            a = grid[i][j]
            b = grid[i + 1][j]
            c = grid[i + 1][j + 1]
            d = grid[i][j + 1]
            mesh.add_quad(a, b, c, d)
    mesh.end_group(group_name, start)


def add_realistic_spruce(
    mesh: MeshBuilder,
    x: float,
    z: float,
    height: float,
    seed: int,
    group_prefix: str,
) -> None:
    """Build a realistic German Norway Spruce (Fichte) with tapered trunk & 8 drooping ruffled bough whorls."""
    rng = np.random.default_rng(seed)
    trunk_g = f"{group_prefix}_trunk"
    foliage_g = f"{group_prefix}_canopy"

    # Tapered trunk in 3 segments (slightly organic lean)
    lean_x = float(rng.uniform(-0.18, 0.18))
    lean_z = float(rng.uniform(-0.18, 0.18))
    base_r = max(0.18, height * 0.022)
    h1, h2, h3 = height * 0.35, height * 0.70, height * 0.96
    mesh.add_cylinder((x, 0.0, z), (x + lean_x * 0.3, h1, z + lean_z * 0.3), radius=base_r, segments=8, group_name=trunk_g)
    mesh.add_cylinder((x + lean_x * 0.3, h1, z + lean_z * 0.3), (x + lean_x * 0.7, h2, z + lean_z * 0.7), radius=base_r * 0.65, segments=7, group_name=trunk_g)
    mesh.add_cylinder((x + lean_x * 0.7, h2, z + lean_z * 0.7), (x + lean_x, h3, z + lean_z), radius=base_r * 0.25, segments=6, group_name=trunk_g)

    # 8 overlapping ruffled conical conifer whorls from y=1.8m up to pointed tip
    n_tiers = 8
    start_y = max(1.6, height * 0.17)
    max_r = height * float(rng.uniform(0.18, 0.23))
    start = mesh.begin_group(foliage_g)

    for t in range(n_tiers):
        frac = t / (n_tiers - 1)
        tier_base_y = start_y + frac * (height * 0.74)
        tier_top_y = min(height, tier_base_y + (height * 0.24) * (1.0 - 0.38 * frac))
        tier_r = max_r * ((1.0 - frac * 0.86) ** 0.88)
        cx = x + lean_x * (tier_base_y / height)
        cz = z + lean_z * (tier_base_y / height)

        lobes = 10 if t < 5 else 8
        twist = float(rng.uniform(0.0, 2.0 * math.pi))
        apex_idx = mesh.add_vertex((cx, tier_top_y, cz), (0.0, 1.0, 0.0), (0.5, 0.5))
        under_idx = mesh.add_vertex((cx, tier_base_y + 0.18, cz), (0.0, -1.0, 0.0), (0.5, 0.5))

        rim_verts: List[int] = []
        for k in range(lobes * 2):
            ang = twist + (k / (lobes * 2)) * 2.0 * math.pi
            # Alternate outward drooping bough tip & inward notch for jagged pine silhouette
            is_tip = (k % 2 == 0)
            r_mul = float(rng.uniform(0.92, 1.15)) if is_tip else float(rng.uniform(0.58, 0.74))
            droop = -float(rng.uniform(0.18, 0.42)) * (1.0 - 0.5 * frac) if is_tip else 0.10
            rad = tier_r * r_mul
            px = cx + math.cos(ang) * rad
            pz = cz + math.sin(ang) * rad
            py = max(0.3, tier_base_y + droop)
            nx = math.cos(ang) * 0.75
            nz = math.sin(ang) * 0.75
            ny = 0.66
            rim_verts.append(mesh.add_vertex((px, py, pz), (nx, ny, nz), (k / lobes, frac)))

        n_rim = len(rim_verts)
        for k in range(n_rim):
            nk = (k + 1) % n_rim
            mesh.add_triangle(apex_idx, rim_verts[nk], rim_verts[k])
            mesh.add_triangle(under_idx, rim_verts[k], rim_verts[nk])

    mesh.end_group(foliage_g, start)


def add_realistic_poplar(
    mesh: MeshBuilder,
    x: float,
    z: float,
    height: float,
    seed: int,
    group_prefix: str,
) -> None:
    """Build a slender Lombardy Poplar (Pappel) with tapered trunk & stacked ruffled foliage clusters (ref02)."""
    rng = np.random.default_rng(seed)
    mesh.add_cylinder((x, 0.0, z), (x, height * 0.55, z), radius=0.22, segments=8, group_name=f"{group_prefix}_trunk")
    foliage_g = f"{group_prefix}_canopy"
    n_clusters = 6
    for i in range(n_clusters):
        f = i / (n_clusters - 1)
        cy = height * (0.28 + 0.64 * f)
        env = math.sin(math.pi * (0.15 + 0.80 * f))
        rx = (1.15 + 0.75 * env) * float(rng.uniform(0.88, 1.12))
        rz = (1.15 + 0.75 * env) * float(rng.uniform(0.88, 1.12))
        ry = height * 0.14
        ox = float(rng.uniform(-0.32, 0.32))
        oz = float(rng.uniform(-0.32, 0.32))
        add_organic_icosphere(mesh, (x + ox, cy, z + oz), (rx, ry, rz), seed=seed + i * 17, roughness=0.24, group_name=foliage_g, lat_segs=6, lon_segs=8)


def add_organic_hedge_row(
    mesh: MeshBuilder,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    height: float,
    width: float,
    density_step: float,
    seed: int,
    group_name: str,
    sparse_climbers: bool = False,
) -> None:
    """Build an organic billowing hedge or sporadic climbing ivy bushes along a line."""
    rng = np.random.default_rng(seed)
    dx, dz = p1[0] - p0[0], p1[1] - p0[1]
    dist = math.hypot(dx, dz)
    count = max(2, int(dist / density_step))
    for i in range(count + 1):
        if sparse_climbers and rng.random() < 0.42:
            continue
        t = i / max(1, count)
        bx = p0[0] + dx * t + float(rng.uniform(-0.18, 0.18))
        bz = p0[1] + dz * t + float(rng.uniform(-0.18, 0.18))
        bh = height * float(rng.uniform(0.68, 1.12)) if sparse_climbers else height * float(rng.uniform(0.88, 1.08))
        bw = width * float(rng.uniform(0.75, 1.15))
        add_organic_icosphere(
            mesh,
            (bx, bh * 0.52, bz),
            (bw * 0.62, bh * 0.54, max(density_step * 0.62, bw * 0.62)),
            seed=seed + i * 31,
            roughness=0.22,
            group_name=group_name,
            lat_segs=5,
            lon_segs=8,
        )


def add_realistic_wheelie_bin(
    mesh: MeshBuilder,
    x: float,
    z: float,
    rot_y_deg: float = 8.0,
) -> None:
    """Build an authentic German EN 840 240L Biomuelltonne (tapered HDPE body, comb rim, hinged lid, handle, 2 rubber wheels)."""
    origin = (x, 0.0, z)
    g_body = "scenery_wheelie_bin_green"
    g_wheel = "scenery_wheelie_bin_rubber"
    g_metal = "scenery_wheelie_bin_metal_axle"

    # 1. Tapered rectangular HDPE bin body (y = 0.09 .. 0.96m)
    y0, y1 = 0.09, 0.96
    bx0, bz0 = 0.22, 0.26  # bottom half-dims (44 x 52 cm)
    bx1, bz1 = 0.28, 0.34  # top half-dims (56 x 68 cm)

    def xf(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        return local_to_world(lx, ly, lz, origin, rot_y_deg)

    def add_quad_local(pts: List[Tuple[float, float, float]], grp: str) -> None:
        st = mesh.begin_group(grp)
        wpts = [xf(*p) for p in pts]
        v0, v1, v2 = np.array(wpts[0]), np.array(wpts[1]), np.array(wpts[2])
        n = np.cross(v1 - v0, v2 - v0)
        nl = float(np.linalg.norm(n))
        norm = tuple(n / nl) if nl > 1e-6 else (0.0, 1.0, 0.0)
        idxs = [mesh.add_vertex(wp, norm, (i % 2, i // 2)) for i, wp in enumerate(wpts)]
        mesh.add_quad(*idxs)
        mesh.end_group(grp, st)

    # 4 tapered side walls + bottom
    add_quad_local([(-bx0, y0, bz0), (bx0, y0, bz0), (bx1, y1, bz1), (-bx1, y1, bz1)], g_body)      # Front (+Z)
    add_quad_local([(bx0, y0, -bz0), (-bx0, y0, -bz0), (-bx1, y1, -bz1), (bx1, y1, -bz1)], g_body)  # Back (-Z)
    add_quad_local([(bx0, y0, bz0), (bx0, y0, -bz0), (bx1, y1, -bz1), (bx1, y1, bz1)], g_body)      # Right (+X)
    add_quad_local([(-bx0, y0, -bz0), (-bx0, y0, bz0), (-bx1, y1, bz1), (-bx1, y1, -bz1)], g_body)  # Left (-X)
    add_quad_local([(-bx0, y0, -bz0), (bx0, y0, -bz0), (bx0, y0, bz0), (-bx0, y0, bz0)], g_body)    # Bottom

    # Molded vertical front/side stiffening ribs
    for rx in (-0.12, 0.12):
        mesh.add_box(xf(rx, 0.56, 0.305), (0.04, 0.62, 0.025), rot_y_deg=rot_y_deg, group_name=g_body)

    # 2. Overhanging top comb lifting rim (Aufnahmekamm)
    mesh.add_box(xf(0.0, 0.96, 0.0), (0.61, 0.055, 0.73), rot_y_deg=rot_y_deg, group_name=g_body)
    mesh.add_box(xf(0.0, 0.945, 0.37), (0.56, 0.06, 0.04), rot_y_deg=rot_y_deg, group_name=g_body)

    # 3. Gently domed hinged lid (Deckel) + front grip lip
    mesh.add_box(xf(0.0, 1.015, -0.005), (0.59, 0.05, 0.72), rot_y_deg=rot_y_deg, group_name=g_body)
    mesh.add_box(xf(0.0, 1.05, -0.02), (0.48, 0.035, 0.58), rot_y_deg=rot_y_deg, group_name=g_body)
    mesh.add_box(xf(0.0, 1.005, 0.365), (0.28, 0.028, 0.045), rot_y_deg=rot_y_deg, group_name=g_body)

    # 4. Rear tubular push handle (Schiebegriff) + side arms
    mesh.add_cylinder(xf(-0.24, 0.97, -0.43), xf(0.24, 0.97, -0.43), radius=0.018, segments=10, group_name=g_body)
    mesh.add_cylinder(xf(-0.24, 0.97, -0.34), xf(-0.24, 0.97, -0.43), radius=0.017, segments=8, group_name=g_body)
    mesh.add_cylinder(xf(0.24, 0.97, -0.34), xf(0.24, 0.97, -0.43), radius=0.017, segments=8, group_name=g_body)

    # 5. Rear steel axle & 2 realistic 200mm black rubber wheels + front foot pads
    mesh.add_cylinder(xf(-0.27, 0.10, -0.22), xf(0.27, 0.10, -0.22), radius=0.012, segments=8, group_name=g_metal)
    mesh.add_cylinder(xf(-0.285, 0.10, -0.22), xf(-0.235, 0.10, -0.22), radius=0.10, segments=16, group_name=g_wheel)
    mesh.add_cylinder(xf(0.235, 0.10, -0.22), xf(0.285, 0.10, -0.22), radius=0.10, segments=16, group_name=g_wheel)
    # Front molded plastic feet
    mesh.add_box(xf(-0.18, 0.045, 0.21), (0.06, 0.09, 0.06), rot_y_deg=rot_y_deg, group_name=g_body)
    mesh.add_box(xf(0.18, 0.045, 0.21), (0.06, 0.09, 0.06), rot_y_deg=rot_y_deg, group_name=g_body)


def add_doppelstab_fence_run(
    mesh: MeshBuilder,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    height: float = 1.85,
    post_spacing: float = 2.5,
    bar_spacing: float = 0.32,
    group_name: str = "scenery_metal_wire_fence",
) -> None:
    """Build a realistic German galvanized Doppelstabmattenzaun (square posts + horizontal rails + vertical wire mesh)."""
    dx, dz = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dz)
    if length < 0.2:
        return
    ux, uz = dx / length, dz / length
    rot_deg = math.degrees(math.atan2(-uz, ux))

    # Square fence posts every ~2.5m
    n_posts = max(1, int(round(length / post_spacing)))
    for i in range(n_posts + 1):
        t = i / n_posts
        px = p0[0] + dx * t
        pz = p0[1] + dz * t
        mesh.add_box((px, height * 0.5, pz), (0.055, height + 0.06, 0.055), rot_y_deg=rot_deg, group_name=group_name)

    # Horizontal twin wire rails along entire run (bottom, lower-mid, upper-mid, top)
    mid_x, mid_z = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
    for ry in (0.12, height * 0.36, height * 0.68, height - 0.06):
        mesh.add_box((mid_x, ry, mid_z), (length, 0.022, 0.026), rot_y_deg=rot_deg, group_name=group_name)

    # Crisp vertical galvanized mesh bars between posts
    n_bars = max(2, int(length / bar_spacing))
    for i in range(1, n_bars):
        t = i / n_bars
        bx = p0[0] + dx * t
        bz = p0[1] + dz * t
        mesh.add_box((bx, height * 0.5, bz), (0.014, height - 0.14, 0.014), rot_y_deg=rot_deg, group_name=group_name)


def pad_bounds(layout: Dict[str, Any]) -> Tuple[float, float, float, float]:
    """(x_west, x_east, z_south, z_north) of the asphalt pad in unscaled layout units."""
    xs = [float(p[0]) for p in layout["pad_polygon_xz"]]
    zs = [float(p[1]) for p in layout["pad_polygon_xz"]]
    return (min(xs), max(xs), min(zs), max(zs))


def fence_lines(layout: Dict[str, Any]) -> Dict[str, float]:
    """Perimeter fence lines (unscaled): pad edge + lawn band on North / South / West."""
    sc = layout.get("scenery", {})
    m = sc.get("lawn_margin", {})
    if not isinstance(m, dict):
        m = {"north": float(m), "south": float(m), "west": float(m)}
    xw, _xe, zs, zn = pad_bounds(layout)
    return {
        "west": xw - float(m.get("west", 0.0)),
        "south": zs - float(m.get("south", 0.0)),
        "north": zn + float(m.get("north", 0.0)),
        "east": float(sc.get("east_fence_x", 10.6)),
    }


def make_relocator(layout: Dict[str, Any]):
    """Map a scenery point placed relative to the ORIGINAL fences (N z=16, W x=-15.1, slanted S fence)
    so it keeps the same distance behind the new fence lines. Shared with convert_foliage.py."""
    f = fence_lines(layout)

    def relocate(x: float, z: float) -> Tuple[float, float]:
        if z > 15.5:
            z = f["north"] + (z - 16.0)
        elif z < -12.5:
            old_s = -15.4 + (11.0 - x) * 0.084  # old slanted South fence line
            z = f["south"] - min(1.2, max(0.6, old_s - z))
        if x < -14.9:
            x = f["west"] - max(0.3, -15.1 - x)
        return (x, z)

    return relocate


def build_surroundings(mesh: MeshBuilder, layout: Dict[str, Any]) -> None:
    """Add Jugendtreff Konfetti, full perimeter Doppelstabmattenzaun, North path with gate,
    and organic botanical spruce trees, poplars & climbing ivy hedges (unscaled layout units)."""
    sc = layout.get("scenery", {})
    if not sc.get("include_surroundings", True):
        return

    out = make_relocator(layout)
    fl = fence_lines(layout)
    xw, xe, zs, zn = pad_bounds(layout)

    # Surrounding green lawn, top 3 cm below the asphalt so the pad edge reads as a low curb.
    # Split into 4 seamless non-overlapping slabs around the hidden West Freibad cutout!
    s = float(layout.get("map_scale", 1.0))
    fx0, fx1 = -48.8 / s, -24.0 / s
    fz0, fz1 = -15.2 / s, 15.2 / s
    lx0, lx1, lz0, lz1 = -100.0, 100.0, -90.0, 90.0
    for (x0, x1, z0, z1) in (
        (fx1, lx1, lz0, lz1),  # East lawn (covers skatepark & Konfetti)
        (lx0, fx0, lz0, lz1),  # West forest lawn behind Freibad
        (fx0, fx1, fz1, lz1),  # North lawn strip above Freibad
        (fx0, fx1, lz0, fz0),  # South lawn strip below Freibad
    ):
        mesh.add_box(((x0 + x1) * 0.5, -0.13, (z0 + z1) * 0.5), (x1 - x0, 0.20, z1 - z0),
                     uv_scale=1.0, group_name="scenery_grass_lawn")

    # Jugendtreff "Konfetti" two-tone main building + North annex (East side, ref04, ref05, ref07)
    if "konfetti_building" in sc:
        add_konfetti_building(mesh, sc["konfetti_building"], "konfetti")
    if "north_annex_building" in sc:
        add_pitched_building(mesh, sc["north_annex_building"], "north_annex")

    # East paver/brick border strip between pad edge and East fence (visible on left of ref08)
    mesh.add_box(((xe + fl["east"]) * 0.5, 0.01, (zs + zn) * 0.5), (max(0.2, fl["east"] - xe), 0.02, zn - zs),
                 group_name="scenery_east_brick_border")

    # North path: leaves the pad at its North-East corner (behind-right of the roll-in),
    # runs North across the lawn, past the table tennis table, through a gate in the North fence.
    path = sc.get("north_path", {"x": 7.0, "width": 1.8, "beyond_fence": 4.0})
    px, pw = float(path["x"]), float(path["width"])
    p_len = (fl["north"] + float(path.get("beyond_fence", 4.0))) - zn
    mesh.add_box((px, -0.075, zn + p_len * 0.5), (pw, 0.15, p_len), group_name="scenery_path_asphalt")
    gate_w = pw + 0.3

    # === Full Perimeter Galvanized Doppelstabmattenzaun (ref04, ref07, ref08) ===
    # East perimeter (with 2.2m walkway gate gap at the SE corner visible in ref08)
    add_doppelstab_fence_run(mesh, (fl["east"], fl["north"]), (fl["east"], -11.8), height=1.85, post_spacing=2.5, bar_spacing=0.32)
    add_doppelstab_fence_run(mesh, (fl["east"], -14.0), (fl["east"], min(-14.2, fl["south"])), height=1.85, post_spacing=2.0, bar_spacing=0.32)
    # North perimeter (tall sports-court mesh fence, ref07) with a gate where the path passes
    add_doppelstab_fence_run(mesh, (fl["west"], fl["north"]), (px - gate_w * 0.5, fl["north"]), height=2.20, post_spacing=2.6, bar_spacing=0.35)
    add_doppelstab_fence_run(mesh, (px + gate_w * 0.5, fl["north"]), (fl["east"], fl["north"]), height=2.20, post_spacing=2.6, bar_spacing=0.35)
    # South perimeter (behind the Quarter Pipe along the grass edge, ref08)
    add_doppelstab_fence_run(mesh, (fl["east"], fl["south"]), (fl["west"], fl["south"]), height=1.80, post_spacing=2.6, bar_spacing=0.35)
    # Continuous West perimeter Doppelstabmattenzaun behind organic hedge (closed off toward Waldbad)
    add_doppelstab_fence_run(mesh, (fl["west"], fl["south"]), (fl["west"], fl["north"]), height=1.80, post_spacing=2.6, bar_spacing=0.38)

    # Sporadic organic climbing ivy bushes along the East wire fence (so Konfetti's white ground floor shines through!)
    add_organic_hedge_row(mesh, (fl["east"] + 0.12, zn - 1.7), (fl["east"] + 0.12, -10.5), height=1.75, width=0.85, density_step=1.8, seed=401, group_name="scenery_east_ivy", sparse_climbers=True)

    # Continuous organic trimmed billowing West hedge row (ref02)
    add_organic_hedge_row(mesh, out(-15.6, -11.5), out(-15.4, 14.5), height=2.15, width=1.45, density_step=1.4, seed=402, group_name="scenery_west_hedge", sparse_climbers=False)

    # === Realistic Botanical Trees (Norway Spruces + Lombardy Poplars) ===
    # South wall of 8 tall realistic Norway Spruces behind the South Quarter Pipe (ref05 & ref08!)
    south_spruce = [
        (7.8, -17.0, 11.6),
        (5.5, -16.7, 12.2),
        (3.2, -16.4, 12.8),
        (0.9, -16.2, 12.4),
        (-1.4, -16.0, 11.9),
        (-3.6, -15.7, 11.5),
        (-5.8, -15.4, 11.8),
        (-8.0, -15.2, 10.6),
        (-12.4, -14.6, 8.8),  # Conical cypress/spruce to South-West (ref01 & ref08 right)
    ]
    for idx, (tx, tz, th) in enumerate(south_spruce):
        add_realistic_spruce(mesh, *out(tx, tz), th, seed=1100 + idx * 37, group_prefix=f"scenery_south_spruce_{idx}")

    # North spruce trees + tall double spruce beside Konfetti (ref07!)
    north_trees = [
        (9.8, 18.6, 12.0),
        (11.4, 19.4, 10.8),
        (-1.2, 19.2, 9.2),
        (-4.5, 19.6, 10.0),
        (-7.6, 19.8, 10.5),
        (-10.6, 20.0, 10.1),
        (-13.4, 20.0, 9.4),
    ]
    for idx, (tx, tz, th) in enumerate(north_trees):
        add_realistic_spruce(mesh, *out(tx, tz), th, seed=2100 + idx * 41, group_prefix=f"scenery_north_spruce_{idx}")

    # West Lombardy Poplars relocated clear of the secret Freibad basin (behind North/West perimeter)
    west_poplars = [
        (-19.2 / s, -17.6 / s, 13.0),
        (-21.6 / s, 17.8 / s, 13.6),
        (-50.8 / s, 3.0 / s, 14.2),
        (-50.4 / s, 11.4 / s, 13.2),
    ]
    for idx, (tx, tz, th) in enumerate(west_poplars):
        add_realistic_poplar(mesh, tx, tz, th, seed=3100 + idx * 53, group_prefix=f"scenery_west_poplar_{idx}")


def generate_pbr_textures(out_dir: str, size: int = 1024) -> None:
    """Generate tileable PBR sets for weathered asphalt AND precast Populär light concrete."""
    rng = np.random.default_rng(42)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    freq = np.sqrt(fx * fx + fy * fy)

    # --- 1. Crisp Weathered Municipal Asphalt (fine stone aggregate, subtle variation, no giant clouds) ---
    base_noise = rng.random((size, size), dtype=np.float32)
    spec = np.fft.fft2(base_noise)
    macro = np.real(np.fft.ifft2(spec * np.exp(-((freq * 28.0) ** 2)))).astype(np.float32)
    macro = (macro - macro.min()) / (macro.max() - macro.min() + 1e-6)
    pebble = np.real(np.fft.ifft2(spec * np.exp(-((freq * 1.9) ** 2)))).astype(np.float32)
    pebble = (pebble - pebble.min()) / (pebble.max() - pebble.min() + 1e-6)
    grit = np.real(np.fft.ifft2(np.fft.fft2(rng.random((size, size), dtype=np.float32)) * np.exp(-((freq * 0.85) ** 2)))).astype(np.float32)
    grit = (grit - grit.min()) / (grit.max() - grit.min() + 1e-6)
    speck = (rng.random((size, size)) < 0.08).astype(np.float32) * rng.uniform(0.4, 1.0, (size, size)).astype(np.float32)
    fine = np.clip(rng.normal(0.5, 0.16, (size, size)).astype(np.float32), 0.0, 1.0)

    # Keep macro height flat so normal map shows crisp tarmac aggregate instead of giant waves
    a_h = np.clip(0.06 * macro + 0.44 * pebble + 0.32 * grit + 0.18 * fine, 0.0, 1.0)
    a_luma = 78.0 + (macro - 0.5) * 10.0 + (pebble - 0.5) * 26.0 + (grit - 0.5) * 24.0 + (fine - 0.5) * 22.0 + speck * 34.0
    # Neutral warm-charcoal asphalt (NO blue tint!)
    a_rgb = np.stack([a_luma * 1.00, a_luma * 1.00, a_luma * 0.99], axis=-1)
    Image.fromarray(np.clip(a_rgb, 0, 255).astype(np.uint8), mode="RGB").save(os.path.join(out_dir, "asphalt_albedo.png"))
    height_to_normal(a_h, strength=2.6).save(os.path.join(out_dir, "asphalt_normal.png"))
    pack_hdrp_mask_map(np.zeros_like(a_h), np.clip(0.76 + 0.24 * a_h, 0.0, 1.0), np.full_like(a_h, 0.5), np.clip(0.84 + (1.0 - pebble) * 0.10, 0.0, 1.0)).save(os.path.join(out_dir, "asphalt_hdrp_maskmap.png"))

    generate_populaer_concrete(out_dir, size)


def generate_populaer_concrete(out_dir: str, size: int = 1024) -> None:
    """Tileable PBR set for the light grey Populaer precast concrete (ref02, ref04, ref06): crisp smooth
    surface with fine sand aggregate, scattered air pores, subtle weathering. No seams (the element
    joints are real geometry edges). Every noise is FFT-filtered white noise, so the texture tiles."""
    rng = np.random.default_rng(1966)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    freq = np.sqrt(fx * fx + fy * fy)

    def band(scale: float) -> np.ndarray:
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * np.exp(-((freq * scale) ** 2))))
        return ((n - n.mean()) / (n.std() + 1e-9)).astype(np.float32)

    big, mid, grain, micro = band(110.0), band(24.0), band(1.8), band(0.75)
    white = rng.standard_normal((size, size)).astype(np.float32)
    stain = np.clip((band(64.0) - 1.35) * 0.45, 0.0, 1.0)      # subtle dirt / water patches
    bloom = np.clip((band(48.0) - 1.65) * 0.55, 0.0, 1.0)      # subtle efflorescence spots

    # air pores (Lunker): small dark pits, wrapped around the tile border
    pores = np.zeros((size, size), np.float32)
    for _ in range(1600):
        cx, cy = rng.integers(0, size, 2)
        r = rng.uniform(0.6, 2.0)
        k = int(math.ceil(r)) + 1
        oy, ox = np.mgrid[-k:k + 1, -k:k + 1]
        val = np.clip(1.0 - np.sqrt(ox * ox + oy * oy) / r, 0.0, 1.0) * rng.uniform(0.6, 1.0)
        iy, ix = (oy + cy) % size, (ox + cx) % size
        np.maximum.at(pores, (iy, ix), val.astype(np.float32))

    luma = (194.0 + 3.0 * big + 2.0 * mid + 3.6 * grain + 3.0 * micro + 2.4 * white
            - 11.0 * stain + 6.0 * bloom - 52.0 * pores)
    rgb = np.stack([luma * 1.010, luma * 1.00, luma * 0.978], axis=-1)
    rgb[..., 2] -= 2.5 * stain  # stains are slightly warm
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(os.path.join(out_dir, "concrete_albedo.png"))

    # Keep low/mid height flat so smooth precast concrete doesn't look wavy under grazing sun
    height = np.clip(0.5 + 0.005 * mid + 0.025 * grain + 0.024 * micro + 0.018 * white - 0.42 * pores, 0.0, 1.0)
    height_to_normal(height, strength=1.0).save(os.path.join(out_dir, "concrete_normal.png"))
    ao = np.clip(0.94 + 0.02 * mid - 0.50 * pores, 0.0, 1.0)
    # pack_hdrp_mask_map expects ROUGHNESS (not smoothness!) as its 4th argument: dry precast concrete is 0.66..0.82 rough
    rough = np.clip(0.68 - 0.03 * big + 0.10 * stain + 0.22 * pores + 0.02 * white, 0.48, 0.95)
    pack_hdrp_mask_map(np.zeros_like(height), ao, np.full_like(height, 0.5), rough).save(
        os.path.join(out_dir, "concrete_hdrp_maskmap.png"))


def group_preview_color(gname: str) -> Tuple[int, int, int]:
    """Return realistic base RGB color per mesh group for software 3D preview renders."""
    gl = gname.lower()
    # Forest Miniramp materials (checked FIRST so wooden railings never hit generic metal/railing rules)
    if "forest_miniramp_" in gl:
        if "coping_steel" in gl:
            return (166, 170, 176)
        if "dark_wood_deck" in gl:
            return (62, 55, 48)
        if "dark_wood_timber" in gl:
            return (88, 66, 46)
        return (76, 68, 60)
    # Secret Freibad materials (checked FIRST so distinct RGBs never collide with Mat_0..Mat_16)
    if "freibad_pool_plaster" in gl:
        return (102, 188, 214)
    if "freibad_pool_tile" in gl:
        return (36, 112, 186)
    if "freibad_coping_stone" in gl:
        return (226, 218, 198)
    if "freibad_deck_pavers" in gl:
        return (198, 194, 184)
    if "freibad_slide_yellow" in gl:
        return (238, 184, 24)
    if "freibad_diving_board" in gl:
        return (236, 242, 248)
    if "freibad_awning_red" in gl:
        return (204, 48, 44)
    if "freibad_cabin_wood" in gl:
        return (154, 108, 66)
    if "freibad_lane_lines" in gl:
        return (24, 62, 128)
    if "freibad_hedge_wall" in gl:
        return (56, 106, 48)
    if "kicker_deck_plate" in gl:
        return (30, 30, 32)
    if "kicker_frame" in gl:
        return (214, 66, 34)
    if "asphalt" in gl:
        return (90, 93, 98)
    if "grass" in gl:
        return (86, 134, 68)
    if "wheelie_bin_rubber" in gl:
        return (34, 36, 38)
    if "wheelie_bin_green" in gl:
        return (40, 88, 48)
    if "ivy" in gl or "hedge" in gl:
        return (50, 96, 44)
    if "brick_border" in gl:
        return (126, 86, 74)
    if "white_base" in gl:
        return (232, 230, 224)
    if "window_frame" in gl:
        return (56, 104, 62)
    if "window_glass" in gl:
        return (44, 54, 62)
    if "roof" in gl:
        return (168, 72, 48)
    if "konfetti_walls" in gl or "north_annex_walls" in gl:
        return (124, 56, 42)
    if "pavilion_walls" in gl:
        return (168, 128, 78)
    if "hedge" in gl:
        return (54, 102, 46)
    if "canopy" in gl:
        return (46, 86, 44)
    if "trunk" in gl:
        return (82, 62, 46)
    if "metal" in gl or "railing" in gl or "flatbar" in gl:
        return (142, 152, 162)
    # Populär precast concrete
    return (206, 202, 192)


def _clip_poly_near(
    poly: List[Tuple[float, float, float]], z_near: float = 0.35
) -> List[Tuple[float, float, float]]:
    """Sutherland-Hodgman clip of a 3D camera-space polygon against z >= z_near."""
    out: List[Tuple[float, float, float]] = []
    n = len(poly)
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        a_in = a[2] >= z_near
        b_in = b[2] >= z_near
        if a_in:
            out.append(a)
        if a_in != b_in:
            t = (z_near - a[2]) / (b[2] - a[2])
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), z_near))
    return out


def render_software_3d_view(
    mesh: MeshBuilder,
    cam_pos: Tuple[float, float, float],
    look_at: Tuple[float, float, float],
    out_path: str,
    title: str,
    width: int = 1280,
    height: int = 720,
    fov_deg: float = 52.0,
) -> None:
    """Render a clean depth-sorted flat-shaded 3D perspective preview using pure numpy + Pillow."""
    img = Image.new("RGB", (width, height), (186, 202, 218))
    draw = ImageDraw.Draw(img)

    # Sky gradient
    for y in range(height // 2):
        t = y / (height * 0.5)
        c = (int(155 + 45 * t), int(175 + 35 * t), int(198 + 24 * t))
        draw.line([(0, y), (width, y)], fill=c)

    cam = np.array(cam_pos, dtype=np.float64)
    target = np.array(look_at, dtype=np.float64)
    fwd = target - cam
    fwd /= np.linalg.norm(fwd)
    # In Unity/glTF Y-up right-handed coordinates (+X East, +Z North):
    # Looking +Z (North), +X (East) is to screen-right -> cross(up, fwd) = (0,1,0)x(0,0,1) = (+1,0,0)
    right = np.cross(np.array([0.0, 1.0, 0.0]), fwd)
    right /= np.linalg.norm(right)
    up = np.cross(fwd, right)

    f = (height * 0.5) / math.tan(math.radians(fov_deg * 0.5))
    cx, cy = width * 0.5, height * 0.5

    light_dir = np.array([-0.42, 0.78, 0.46])
    light_dir /= np.linalg.norm(light_dir)

    pos = np.array(mesh.positions, dtype=np.float64)

    # Collect visible triangles split into ground layers (grass -> asphalt) and 3D objects
    # so huge ground polygons never painter-sort in front of low curbs or flatbars.
    ground_tris: List[Tuple[int, float, List[Tuple[float, float]], Tuple[int, int, int]]] = []
    obj_tris: List[Tuple[float, List[Tuple[float, float]], Tuple[int, int, int]]] = []

    for gname, start, count in mesh.groups:
        base_col = np.array(group_preview_color(gname), dtype=np.float64)
        gl = gname.lower()
        is_grass = "grass" in gl
        is_asphalt = "asphalt" in gl
        for i in range(start, start + count, 3):
            ia, ib, ic = mesh.indices[i], mesh.indices[i + 1], mesh.indices[i + 2]
            pa, pb, pc = pos[ia], pos[ib], pos[ic]

            # Near-plane clip / transform to camera space (clip against z=0.35 for large ground slabs)
            tri_cam = []
            for p in (pa, pb, pc):
                vr = p - cam
                tri_cam.append((float(np.dot(vr, right)), float(np.dot(vr, up)), float(np.dot(vr, fwd))))

            clipped = _clip_poly_near(tri_cam, z_near=0.35)
            if len(clipped) < 3:
                continue

            # Face normal & shading
            fn = np.cross(pb - pa, pc - pa)
            fn_len = float(np.linalg.norm(fn))
            if fn_len < 1e-8:
                continue
            fn /= fn_len
            view_dir = (pa + pb + pc) / 3.0 - cam
            if float(np.dot(fn, view_dir)) > 0.0:
                fn = -fn

            ndotl = max(0.0, float(np.dot(fn, light_dir)))
            shade = 0.48 + 0.52 * ndotl
            col = tuple(int(max(0, min(255, c * shade))) for c in base_col)

            pts_2d = [(cx + (vx / vz) * f, cy - (vy / vz) * f) for vx, vy, vz in clipped]
            xs = [p[0] for p in pts_2d]
            ys = [p[1] for p in pts_2d]
            if max(xs) < 0 or min(xs) > width or max(ys) < 0 or min(ys) > height:
                continue

            depth = sum(p[2] for p in clipped) / len(clipped)
            if is_grass:
                ground_tris.append((0, depth, pts_2d, col))
            elif is_asphalt:
                ground_tris.append((1, depth, pts_2d, col))
            else:
                obj_tris.append((depth, pts_2d, col))

    ground_tris.sort(key=lambda item: (item[0], -item[1]))
    for _, _, pts_2d, col in ground_tris:
        draw.polygon(pts_2d, fill=col)

    obj_tris.sort(key=lambda item: item[0], reverse=True)
    for _, pts_2d, col in obj_tris:
        draw.polygon(pts_2d, fill=col)

    # HUD title bar (omit when title is empty, e.g. for clean BMX Streets map thumbnail)
    if title:
        draw.rectangle([16, 14, 720, 44], fill=(20, 24, 30))
        draw.text((26, 23), title, fill=(235, 240, 245))
    img.convert("RGBA").save(out_path)


def render_blueprint(layout: Dict[str, Any], out_path: str) -> None:
    """Render top-down dimensioned blueprint aligned with aerial_google_maps.jpg (+Z = Up, +X = Right)."""
    w_img, h_img = 1200, 1280
    img = Image.new("RGB", (w_img, h_img), (22, 26, 32))
    draw = ImageDraw.Draw(img)

    scale = 31.0  # px per meter
    cx, cy = w_img * 0.48, h_img * 0.52

    def to_px(wx: float, wz: float) -> Tuple[float, float]:
        # +Z up (North), +X right (East) matching Google Maps aerial!
        return (cx + wx * scale, cy - wz * scale)

    # 2m grid
    for gx in range(-18, 22, 2):
        p0, p1 = to_px(gx, -18), to_px(gx, 20)
        draw.line([p0, p1], fill=(34, 40, 48), width=1)
    for gz in range(-18, 22, 2):
        p0, p1 = to_px(-18, gz), to_px(22, gz)
        draw.line([p0, p1], fill=(34, 40, 48), width=1)

    # Trapezoidal asphalt pad
    poly = [to_px(p[0], p[1]) for p in layout["pad_polygon_xz"]]
    draw.polygon(poly, fill=(64, 68, 76), outline=(210, 218, 226))

    def draw_rot_rect(ox: float, oz: float, rw: float, rl: float, rot_deg: float, fill: Tuple[int, int, int], label: str) -> None:
        corners = [(-rw * 0.5, -rl * 0.5), (rw * 0.5, -rl * 0.5), (rw * 0.5, rl * 0.5), (-rw * 0.5, rl * 0.5)]
        pts = []
        for lx, lz in corners:
            rx, rz = rotate_xz(lx, lz, rot_deg)
            pts.append(to_px(ox + rx, oz + rz))
        draw.polygon(pts, fill=fill, outline=(245, 245, 245))
        tx, ty = to_px(ox, oz)
        draw.text((tx - 44, ty - 6), label, fill=(255, 255, 255))

    # Jugendtreff Konfetti building on East
    kb = layout["scenery"]["konfetti_building"]
    draw_rot_rect(kb["x"], kb["z"], kb["width_x"], kb["length_z"], kb["rot_y_deg"], (148, 66, 48), "Jugendtreff Konfetti")

    # Obstacles
    nb = layout["north_rollin_bank"]
    nb_len = nb["lower_curve_len"] + nb["flat_slope_len"] + nb["upper_curve_len"] + nb["deck_depth"]
    draw_rot_rect(nb["x"], nb["z"] - 0.7, nb["width"], nb_len, nb["rot_y_deg"], (182, 168, 138), "North Roll-in Bank")

    sq = layout["south_quarter_pipe"]
    draw_rot_rect(sq["x"], sq["z"] + 0.5, sq["width"], 3.2, sq["rot_y_deg"], (120, 152, 182), "South Quarter Pipe")

    fb = layout["central_funbox"]
    draw_rot_rect(fb["x"] - 0.4, fb["z"], fb["deck_width_x"] + fb["west_hip_len"], fb["deck_length_z"] + fb["north_bank_len"] + fb["south_bank_len"], 0.0, (186, 154, 112), "Funbox + West Hip")
    draw_rot_rect(fb["x"] + fb["deck_width_x"] * 0.5 + 0.2, fb["z"], fb["hubba_width"], fb["deck_length_z"] + fb["north_bank_len"] + fb["south_bank_len"], 0.0, (215, 198, 175), "Hubba")
    draw_rot_rect(fb["x"] + fb["deck_width_x"] * 0.5 + 1.2, fb["z"] - 0.6, fb["stair_width"], 3.4, 0.0, (145, 145, 155), "Side Stairs")

    cb = layout["concrete_curb"]
    draw_rot_rect(cb["x"], cb["z"], cb["length"], cb["width"], cb["rot_y_deg"], (160, 165, 172), "Mannypad / Curb")

    fl = layout["square_flatbar"]
    draw_rot_rect(fl["x"], fl["z"], fl["length"], 0.35, fl["rot_y_deg"], (215, 86, 78), "Square Flatbar")

    sp = layout["spawn_point"]
    sx, sy = to_px(sp["x"], sp["z"])
    draw.ellipse([sx - 8, sy - 8, sx + 8, sy + 8], fill=(80, 235, 120), outline=(255, 255, 255), width=2)
    draw.text((sx + 12, sy - 6), "SPAWN", fill=(80, 235, 120))

    draw.text((24, 18), f"{layout['name']}", fill=(240, 245, 250))
    draw.text((24, 38), "Scale: 2m grid | +Z Up = North (Roll-in & Flatrail) | -Z Down = South (Quarter & Mannypad) | +X Right = East (Konfetti)", fill=(175, 185, 198))
    img.save(out_path)


def kicker_surface(L: float, h: float, platform: float, toe_r: float, n_arc: int = 8) -> Tuple[List[Tuple[float, float]], float]:
    """Riding surface of the mobile kicker as (u, y) points from the toe (u = 0, on the ground) to the back
    (u = L, y = h): circular toe curve tangent to the ground, straight slope, flat platform on top.
    Returns the points and the slope angle (rad), solved so that the parts add up to the length L."""
    run = L - platform

    def horiz(th: float) -> float:
        return toe_r * math.sin(th) + (h - toe_r * (1.0 - math.cos(th))) / math.tan(th)
    lo, hi = math.radians(5.0), math.radians(85.0)
    for _ in range(80):                        # horiz() falls with the angle
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if horiz(mid) > run else (lo, mid)
    th = 0.5 * (lo + hi)
    pts = [(toe_r * math.sin(th * k / n_arc), toe_r * (1.0 - math.cos(th * k / n_arc))) for k in range(n_arc + 1)]
    pts += [(run, h), (L, h)]
    return pts, th


def add_mobile_kicker(mesh: MeshBuilder, cfg: Dict[str, Any], x_low: float, z_c: float, splines: List[Dict[str, Any]]) -> None:
    """Red/black Populaer mobile steel-frame kicker (real size, world meters), after the owner's photo next
    to the quarter: black riding plate with a slight curve at the bottom of the run-up and a flat platform
    on top, red square-tube side frames with a vertical back post and two forward-leaning struts.
    Low end at x_low, rising towards +X (East)."""
    gid = cfg["id"]
    w = float(cfg["width"])
    h = float(cfg["height"])
    L = float(cfg["length"])
    P = float(cfg.get("platform", 0.76))
    R = float(cfg.get("toe_radius", 0.85))
    origin = (x_low, 0.0, z_c)
    rot = 90.0  # local +Z (run) -> world +X
    t = 0.035

    top, th = kicker_surface(L, h, P, R)
    run = L - P
    # plate = surface plus a copy offset by the thickness along the inward normal (the toe arc offsets to radius R - t)
    under: List[Tuple[float, float]] = []
    n_arc = len(top) - 3
    for k in range(n_arc + 1):
        a = th * k / n_arc
        under.append(((R - t) * math.sin(a), R - (R - t) * math.cos(a)))
    under.append((run + t * math.tan(0.5 * th), h - t))   # offset slope meets the underside of the platform
    under.append((L, h - t))
    plate = top + under[::-1]
    add_extruded_profile(mesh, plate, w - 0.06, origin, rot, f"{gid}_deck_plate")

    # red entry lip on the ground at the low end
    mesh.add_box(local_to_world(0.0, 0.004, -0.12, origin, rot), (w, 0.008, 0.26), rot_y_deg=rot, group_name=f"{gid}_frame_lip")

    def tube(p0: Tuple[float, float, float], p1: Tuple[float, float, float], r: float = 0.022) -> None:
        mesh.add_cylinder(local_to_world(*p0, origin, rot), local_to_world(*p1, origin, rot), radius=r, segments=8, group_name=f"{gid}_frame")

    def surf_y(u: float) -> float:
        for (u0, y0), (u1, y1) in zip(top, top[1:]):
            if u0 <= u <= u1:
                return y0 + (y1 - y0) * (u - u0) / max(u1 - u0, 1e-9)
        return h

    hx = w * 0.5 - 0.02
    dy = t + 0.025                                          # tube centre below the riding surface
    u_g0 = R * math.sin(th) * 0.55                          # ground rail starts under the toe curve
    s1g, s1t = 0.896 * L, run                               # strut from the ground near the back to the platform front
    s2g, s2t = 0.507 * L, 0.407 * L                         # strut from the ground to the middle of the slope
    for sx in (-hx, hx):
        frame = [(u, y) for u, y in under if y - 0.025 > 0.02]
        for (u0, y0), (u1, y1) in zip(frame, frame[1:]):     # side rail under the plate edge
            tube((sx, y0 - 0.025, u0), (sx, y1 - 0.025, u1))
        tube((sx, 0.02, u_g0), (sx, 0.02, L))               # ground rail
        tube((sx, 0.02, L), (sx, h - dy, L))                # back post
        tube((sx, 0.02, s1g), (sx, h - dy, s1t), 0.018)
        tube((sx, 0.02, s2g), (sx, surf_y(s2t) - dy, s2t), 0.018)
    for u, y in ((L, h - dy), (L, 0.02), (u_g0, 0.02), (s1t, h - dy), (s2t, surf_y(s2t) - dy)):
        tube((-hx, y, u), (hx, y, u), 0.02)                 # cross members

    # back edge of the platform as a small coping line
    p0 = local_to_world(-w * 0.5, h, L, origin, rot)
    p1 = local_to_world(w * 0.5, h, L, origin, rot)
    # Mobile bank kicker top edge: intentionally NO grind spline (bank-to-flat edge)


def add_basketball_hoop(mesh: MeshBuilder, px: float, pz: float, cfg: Dict[str, Any]) -> None:
    """Outdoor basketball hoop (real size): galvanized pole on the lawn just behind the North pad edge,
    arm reaching South over the pad, white backboard, orange ring at 3.05 m."""
    ring_h = float(cfg.get("ring_height", 3.05))
    over = float(cfg.get("overhang", 1.2))
    g_pole = "scenery_basketball_metal_pole"
    mesh.add_cylinder((px, -0.05, pz), (px, ring_h + 0.55, pz), radius=0.057, segments=12, group_name=g_pole)
    mesh.add_cylinder((px, ring_h + 0.30, pz), (px, ring_h + 0.30, pz - over), radius=0.04, segments=10, group_name=g_pole)
    mesh.add_cylinder((px, ring_h - 0.25, pz), (px, ring_h + 0.30, pz - over * 0.6), radius=0.03, segments=8, group_name=g_pole)
    board_z = pz - over - 0.03
    mesh.add_box((px, ring_h + 0.30, board_z), (1.20, 0.90, 0.03), group_name="scenery_basketball_backboard")
    ring_r = 0.225
    rc_x, rc_z = px, board_z - 0.15 - ring_r
    n = 16
    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = 2 * math.pi * (i + 1) / n
        mesh.add_cylinder((rc_x + ring_r * math.cos(a0), ring_h, rc_z + ring_r * math.sin(a0)),
                          (rc_x + ring_r * math.cos(a1), ring_h, rc_z + ring_r * math.sin(a1)),
                          radius=0.009, segments=6, cap=False, group_name="scenery_basketball_hoop_ring")
    mesh.add_cylinder((px, ring_h, board_z - 0.015), (px, ring_h, board_z - 0.15), radius=0.012, segments=6, group_name="scenery_basketball_hoop_ring")


def add_table_tennis_table(mesh: MeshBuilder, cx: float, cz: float) -> None:
    """Outdoor concrete table tennis table (real size 2.74 x 1.525 m, top at 0.76 m), long side along Z."""
    mesh.add_box((cx, 0.71, cz), (1.525, 0.10, 2.74), group_name="scenery_pingpong_top")
    for dz in (-0.78, 0.78):
        mesh.add_box((cx, 0.33, cz + dz), (1.15, 0.66, 0.22), group_name="scenery_pingpong_leg_concrete")
    mesh.add_box((cx, 0.835, cz), (1.70, 0.15, 0.025), group_name="scenery_pingpong_net_metal")
    mesh.add_box((cx, 0.02, cz), (2.4, 0.04, 3.6), group_name="scenery_pingpong_base_concrete")


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-9)))
    return t * t * (3.0 - 2.0 * t)


def _smin(a: float, b: float, k: float) -> float:
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def _ray_box_hit(cx: float, cz: float, dx: float, dz: float, x0: float, x1: float, z0: float, z1: float) -> Tuple[float, float]:
    """Intersect ray (cx,cz) + t*(dx,dz) (t > 0) with axis-aligned rectangle [x0,x1] x [z0,z1]."""
    ts = []
    if abs(dx) > 1e-9:
        t = (x1 - cx) / dx if dx > 0 else (x0 - cx) / dx
        if t > 0:
            ts.append(t)
    if abs(dz) > 1e-9:
        t = (z1 - cz) / dz if dz > 0 else (z0 - cz) / dz
        if t > 0:
            ts.append(t)
    t_hit = min(ts)
    return (cx + dx * t_hit, cz + dz * t_hit)


def _build_polar_rect_apron(
    mesh: MeshBuilder,
    cx: float,
    cz: float,
    inner_xz: List[Tuple[float, float]],
    box: Tuple[float, float, float, float],
    y_top: float,
    group_name: str,
) -> None:
    """Build a watertight horizontal (+Y) apron connecting a closed CCW-in-theta inner contour
    out to axis-aligned rectangle (x0, x1, z0, z1), inserting exact box corners so edges are crisp."""
    x0, x1, z0, z1 = box
    n = len(inner_xz)
    # Build (angle, inner_pt, outer_pt) sorted by increasing theta around (cx, cz).
    # For box corners, snap to the nearest inner contour index so there are no corner gaps or slivers.
    corner_pts = [(x1, z1), (x0, z1), (x0, z0), (x1, z0)]

    def ang_of(px: float, pz: float) -> float:
        a = math.atan2(pz - cz, px - cx)
        return a if a >= 0.0 else a + 2.0 * math.pi

    stations: List[Tuple[float, Tuple[float, float], Tuple[float, float]]] = []
    inner_angs = [ang_of(px, pz) for px, pz in inner_xz]
    for i in range(n):
        px, pz = inner_xz[i]
        dx, dz = px - cx, pz - cz
        dl = math.hypot(dx, dz)
        ox, oz = _ray_box_hit(cx, cz, dx / dl, dz / dl, x0, x1, z0, z1)
        stations.append((inner_angs[i], (px, pz), (ox, oz)))

    # Insert exact box corners linked to interpolated inner contour point at the corner's angle
    for (kx, kz) in corner_pts:
        ka = ang_of(kx, kz)
        # Find bracket in sorted inner_angs
        order = sorted(range(n), key=lambda idx: inner_angs[idx])
        best_j = 0
        for j in range(n):
            a_curr = inner_angs[order[j]]
            a_next = inner_angs[order[(j + 1) % n]]
            span = (a_next - a_curr) % (2.0 * math.pi)
            off = (ka - a_curr) % (2.0 * math.pi)
            if off <= span + 1e-7:
                t = off / max(span, 1e-9)
                i0, i1 = order[j], order[(j + 1) % n]
                ix = inner_xz[i0][0] * (1.0 - t) + inner_xz[i1][0] * t
                iz = inner_xz[i0][1] * (1.0 - t) + inner_xz[i1][1] * t
                if abs(off) > 1e-4 and abs(span - off) > 1e-4:
                    stations.append((ka, (ix, iz), (kx, kz)))
                best_j = j
                break
        _ = best_j

    stations.sort(key=lambda s: s[0])
    m = len(stations)
    st = mesh.begin_group(group_name)
    in_vi = [mesh.add_vertex((ip[0], y_top, ip[1]), (0.0, 1.0, 0.0), (ip[0] * 0.5, ip[1] * 0.5)) for _, ip, _ in stations]
    out_vi = [mesh.add_vertex((op[0], y_top, op[1]), (0.0, 1.0, 0.0), (op[0] * 0.5, op[1] * 0.5)) for _, _, op in stations]
    for i in range(m):
        j = (i + 1) % m
        # Increasing theta (CW viewed from +Y): (in[i], in[j], out[j], out[i]) has +Y normal!
        mesh.add_quad(in_vi[i], in_vi[j], out_vi[j], out_vi[i])
        # Verify upward winding
        pi0 = np.array(mesh.positions[in_vi[i]])
        pi1 = np.array(mesh.positions[in_vi[j]])
        po0 = np.array(mesh.positions[out_vi[i]])
        fn = np.cross(pi1 - pi0, po0 - pi0)
        assert float(fn[1]) >= -1e-6, f"Apron quad {i} inverted normal: {fn}"
    mesh.end_group(group_name, st)


def _add_bullnose_coping(
    mesh: MeshBuilder,
    pts_xz: List[Tuple[float, float]],
    normals_in_xz: List[Tuple[float, float]],
    skip_flags: List[bool],
    splines: List[Dict[str, Any]],
    spline_prefix: str,
    protrude_in: float = 0.045,
    crest_y: float = 0.055,
    back_width: float = 0.28,
    group_name: str = "freibad_coping_stone",
) -> List[Tuple[float, float]]:
    """Sweep a 6-segment rounded bullnose coping around a closed contour and record grind splines.
    Returns the outer back edge XZ list (matching the pool contour length) for the deck apron."""
    n = len(pts_xz)
    # Profile (d_in, y) ordered from lower inner lip -> round bullnose -> flat top -> outer deck lip
    r_nose = 0.042
    profile = [
        (protrude_in - 0.015, -0.025),
        (protrude_in, 0.008),
        (protrude_in - 0.008, 0.036),
        (protrude_in - r_nose, crest_y),
        (-back_width * 0.50, crest_y),
        (-back_width, crest_y - 0.005),
        (-back_width, 0.0),
    ]
    prof_n = len(profile)
    # Outward profile normals in (n_in, y) plane
    prof_normals = []
    for k in range(prof_n):
        k0 = max(0, k - 1)
        k1 = min(prof_n - 1, k + 1)
        td = profile[k1][0] - profile[k0][0]
        ty = profile[k1][1] - profile[k0][1]
        # As profile walks UP (+y) then BACK (-n_in), outward normal is (+ty, -td)
        nx, ny = ty, -td
        nl = math.hypot(nx, ny)
        prof_normals.append((nx / nl, ny / nl) if nl > 1e-8 else (0.0, 1.0))

    outer_xz: List[Tuple[float, float]] = []
    st = mesh.begin_group(group_name)
    rings: List[List[int]] = []
    for i in range(n):
        px, pz = pts_xz[i]
        nix, niz = normals_in_xz[i]
        outer_xz.append((px - nix * back_width, pz - niz * back_width))
        ring = []
        for k, (d_in, py) in enumerate(profile):
            wx = px + nix * d_in
            wz = pz + niz * d_in
            pnd, pny = prof_normals[k]
            ring.append(mesh.add_vertex((wx, py, wz), (nix * pnd, pny, niz * pnd), (i * 0.25, k * 0.16)))
        rings.append(ring)

    for i in range(n):
        j = (i + 1) % n
        if skip_flags[i] and skip_flags[j]:
            continue
        for k in range(prof_n - 1):
            a, b, c, d = rings[i][k], rings[j][k], rings[j][k + 1], rings[i][k + 1]
            mesh.add_quad(a, b, c, d)
        # Grindable coping spline along the inward bullnose crest (k == 3)
        if not (skip_flags[i] or skip_flags[j]):
            p0x, p0z = pts_xz[i]
            p1x, p1z = pts_xz[j]
            n0x, n0z = normals_in_xz[i]
            n1x, n1z = normals_in_xz[j]
            splines.append({
                "id": f"{spline_prefix}_{i}",
                "type": "coping",
                "p0": [round(p0x + n0x * (protrude_in - r_nose * 0.45), 4), round(crest_y, 4), round(p0z + n0z * (protrude_in - r_nose * 0.45), 4)],
                "p1": [round(p1x + n1x * (protrude_in - r_nose * 0.45), 4), round(crest_y, 4), round(p1z + n1z * (protrude_in - r_nose * 0.45), 4)],
                "radius": 0.045,
            })
    mesh.end_group(group_name, st)
    return outer_xz


def build_secret_freibad(mesh: MeshBuilder, splines: List[Dict[str, Any]], layout: Dict[str, Any]) -> None:
    """Build the secret drained German outdoor Freibad ('Waldbad Bockenem') hidden behind the West
    fence & hedge (opposite Jugendtreff Konfetti). Called LAST in build_park_meshes in FINAL SCALED
    WORLD METERS so existing Mat_0..Mat_16 indices never shift."""
    _ = layout
    s = float(layout.get("map_scale", 1.0))
    pad_west = -14.4 * s          # -16.56 m
    west_fence_x = -16.9 * s      # -19.435 m

    # === 1. Continuous Opaque Trimmed West Privacy Hedge & Inner Baffle ===
    # Main hedge runs continuously behind the closed West fence (no passage to Skatepark).
    # Inner baffle at x=-23.60 (z in [-17.4, -5.0]) frames the retro "WALDBAD" plaque on the hidden side.
    for (hx, hz0, hz1, hw, hh) in (
        (-20.10, -17.8, 19.5, 0.72, 2.75),
        (-23.60, -17.4, -5.0, 0.85, 2.90),
    ):
        mesh.add_box((hx, hh * 0.5 - 0.04, (hz0 + hz1) * 0.5), (hw, hh, hz1 - hz0),
                     uv_scale=0.8, group_name="freibad_hedge_wall")
        # Slightly narrower rounded top crown so the trimmed hedge looks tailored
        mesh.add_box((hx, hh + 0.04, (hz0 + hz1) * 0.5), (hw * 0.72, 0.20, (hz1 - hz0) - 0.10),
                     uv_scale=0.8, group_name="freibad_hedge_wall")

    # Hidden retro blue/white "WALDBAD" plaque mounted ONLY on the West (hidden) side of the baffle
    mesh.add_cylinder((-24.16, -0.04, -7.65), (-24.16, 1.55, -7.65), radius=0.025, segments=8, group_name="freibad_metal_railing")
    mesh.add_cylinder((-24.16, -0.04, -6.75), (-24.16, 1.55, -6.75), radius=0.025, segments=8, group_name="freibad_metal_railing")
    mesh.add_box((-24.16, 1.32, -7.20), (0.04, 0.36, 1.05), group_name="freibad_pool_tile")
    mesh.add_box((-24.18, 1.32, -7.20), (0.02, 0.24, 0.90), group_name="freibad_diving_board")

    # === 2. Main Drained Dumbbell/Kidney Pool ("Schwimmerbecken") ===
    cx, cz = -36.8, 0.0
    z_shallow, r_shallow = 4.6, 4.6
    z_deep, r_deep = -4.2, 5.4

    def pool_sdf(x: float, z: float) -> float:
        d_s = math.hypot(x - cx, z - z_shallow) - r_shallow
        d_d = math.hypot(x - cx, z - z_deep) - r_deep
        return _smin(d_s, d_d, 3.8)

    # Sample star-shaped contour at high angular density then resample uniformly by arc length
    n_dense = 384
    dense_pts: List[Tuple[float, float]] = []
    for i in range(n_dense):
        ang = (i / n_dense) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        lo, hi = 1.0, 12.5
        for _ in range(28):
            mid = 0.5 * (lo + hi)
            if pool_sdf(cx + ca * mid, cz + sa * mid) < 0.0:
                lo = mid
            else:
                hi = mid
        dense_pts.append((cx + ca * lo, cz + sa * lo))

    cum = [0.0]
    for i in range(n_dense):
        p0 = dense_pts[i]
        p1 = dense_pts[(i + 1) % n_dense]
        cum.append(cum[-1] + math.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    perim = cum[-1]

    N = 96
    pts_xz: List[Tuple[float, float]] = []
    di = 0
    for i in range(N):
        target = (i / N) * perim
        while di + 1 < n_dense and cum[di + 1] < target:
            di += 1
        seg = max(cum[di + 1] - cum[di], 1e-9)
        t = (target - cum[di]) / seg
        p0, p1 = dense_pts[di], dense_pts[(di + 1) % n_dense]
        pts_xz.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))

    # Smooth inward normals (unit vectors pointing into the basin)
    normals_in_xz: List[Tuple[float, float]] = []
    for i in range(N):
        p_prev = pts_xz[(i - 1) % N]
        p_next = pts_xz[(i + 1) % N]
        tx, tz = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        tl = math.hypot(tx, tz)
        tx, tz = tx / tl, tz / tl
        # Since theta increases CW when viewed from +Y, left-hand side of tangent is (+tz, -tx) -> verify inward!
        nix, niz = -tz, tx
        if nix * (cx - pts_xz[i][0]) + niz * (cz - pts_xz[i][1]) < 0.0:
            nix, niz = -nix, -niz
        normals_in_xz.append((nix, niz))

    def depth_at_z(z: float) -> float:
        tz = _smoothstep(-1.8, 1.8, z)
        return 2.75 * (1.0 - tz) + 1.65 * tz

    def radius_at_z(z: float) -> float:
        tz = _smoothstep(-1.8, 1.8, z)
        return 2.15 * (1.0 - tz) + 1.65 * tz

    def rollin_blend(x: float, z: float) -> float:
        if z < 7.8:
            return 0.0
        return 1.0 - _smoothstep(1.15, 1.75, abs(x - cx))

    skip_coping = [rollin_blend(px, pz) > 0.35 for px, pz in pts_xz]
    # Add bullnose coping & collect grind splines + outer coping edge for deck apron
    coping_outer_xz = _add_bullnose_coping(
        mesh, pts_xz, normals_in_xz, skip_coping, splines, "freibad_main_coping",
        protrude_in=0.045, crest_y=0.055, back_width=0.28, group_name="freibad_coping_stone",
    )

    # Concentric-ring pool basin (17 profile rings: 0..2 cobalt mosaic tile band, 2..16 turquoise plaster)
    K_TILE = 2
    K_TRANS = 14
    K = K_TILE + K_TRANS
    rings_pos: List[List[Tuple[float, float, float]]] = []
    rings_nrm: List[List[Tuple[float, float, float]]] = []
    toe_xz: List[Tuple[float, float]] = []
    toe_y: List[float] = []

    for i in range(N):
        px, pz = pts_xz[i]
        nix, niz = normals_in_xz[i]
        z_toe_est = pz + niz * radius_at_z(pz)
        D = depth_at_z(z_toe_est)
        Rt = radius_at_z(z_toe_est)
        V = max(0.0, D - Rt)
        rb = rollin_blend(px, pz)

        col_p: List[Tuple[float, float, float]] = []
        col_n: List[Tuple[float, float, float]] = []
        for k in range(K + 1):
            if k <= K_TILE:
                # 0.22 m mosaic tile band under the lip (smoothly blended on roll-in)
                f = k / K_TILE
                d_norm = 0.22 * f
                y_norm = -0.22 * f
                in_d = 0.0
                n_in, n_y = 1.0, 0.0
            else:
                f = (k - K_TILE) / K_TRANS
                # First 2 samples traverse true vert section if V > 0; rest sweep circular transition arc
                if V > 0.02 and f <= 0.16:
                    vf = f / 0.16
                    in_d = 0.0
                    y_norm = -0.22 - (V - 0.22 if V > 0.22 else 0.0) * vf
                    n_in, n_y = 1.0, 0.0
                else:
                    af = (f - 0.16) / 0.84 if V > 0.02 else f
                    ang = af * (math.pi * 0.5)
                    # Circular quarter-pipe tangent to vert wall at ang=0 and flat bottom at ang=pi/2
                    r_eff = max(0.3, D - max(0.22, V))
                    in_d = r_eff * (1.0 - math.cos(ang))
                    y_norm = -max(0.22, V) - r_eff * math.sin(ang)
                    n_in = math.cos(ang)
                    n_y = math.sin(ang)
                d_norm = in_d

            # On North roll-in throat, morph cleanly to a smooth ~26° straight concrete slope
            # (with gentle rounded toe so BMX rolls in smoothly with zero impact kick!)
            if rb > 0.0:
                roll_len = 3.25
                rf = k / K
                d_roll = roll_len * rf
                y_roll = -D * (rf - 0.06 * math.sin(math.pi * rf))
                # Soft slope normal (~26 deg)
                nr_len = math.hypot(D, roll_len)
                in_eff = in_d * (1.0 - rb) + d_roll * rb
                y_eff = y_norm * (1.0 - rb) + y_roll * rb
                nin_eff = n_in * (1.0 - rb) + (D / nr_len) * rb
                ny_eff = n_y * (1.0 - rb) + (roll_len / nr_len) * rb
                nlen = math.hypot(nin_eff, ny_eff)
                in_d, y_norm = in_eff, y_eff
                n_in, n_y = nin_eff / nlen, ny_eff / nlen
            _ = d_norm

            col_p.append((px + nix * in_d, y_norm, pz + niz * in_d))
            col_n.append((nix * n_in, n_y, niz * n_in))

        rings_pos.append(col_p)
        rings_nrm.append(col_n)
        toe_xz.append((col_p[K][0], col_p[K][2]))
        toe_y.append(col_p[K][1])

    # Emit tile band (k in 0..K_TILE-1)
    st_tile = mesh.begin_group("freibad_pool_tile")
    tile_vis = [[mesh.add_vertex(rings_pos[i][k], rings_nrm[i][k], (i * 0.35, k * 0.45)) for k in range(K_TILE + 1)] for i in range(N)]
    for i in range(N):
        j = (i + 1) % N
        for k in range(K_TILE):
            a, b, c, d = tile_vis[i][k], tile_vis[i][k + 1], tile_vis[j][k + 1], tile_vis[j][k]
            mesh.add_quad(a, b, c, d)
            # Inward normal assertion (except North roll-in transition lip)
            pa, pb, pd = np.array(mesh.positions[a]), np.array(mesh.positions[b]), np.array(mesh.positions[d])
            fn = np.cross(pb - pa, pd - pa)
            spine_pt = np.array([cx, pa[1], max(-3.8, min(3.8, pa[2]))])
            assert float(np.dot(fn, spine_pt - pa)) >= -1e-4, f"Pool tile quad {i},{k} inverted normal: {fn}"
    mesh.end_group("freibad_pool_tile", st_tile)

    # Emit plaster transition wall (k in K_TILE..K-1) + smooth central waterfall floor
    st_plaster = mesh.begin_group("freibad_pool_plaster")
    wall_vis = [[mesh.add_vertex(rings_pos[i][k], rings_nrm[i][k], (i * 0.25, k * 0.22)) for k in range(K_TILE, K + 1)] for i in range(N)]
    for i in range(N):
        j = (i + 1) % N
        for kk in range(K_TRANS):
            a, b, c, d = wall_vis[i][kk], wall_vis[i][kk + 1], wall_vis[j][kk + 1], wall_vis[j][kk]
            mesh.add_quad(a, b, c, d)
            pa, pb, pd = np.array(mesh.positions[a]), np.array(mesh.positions[b]), np.array(mesh.positions[d])
            fn = np.cross(pb - pa, pd - pa)
            mid = (pa + pb + pd) / 3.0
            spine_pt = np.array([cx, mid[1], max(-3.8, min(3.8, mid[2]))])
            if np.linalg.norm(fn) > 1e-6:
                expected_n = np.array(rings_nrm[i][K_TILE + kk], dtype=np.float64)
                assert float(np.dot(fn, expected_n)) >= -1e-4 or float(fn[1]) > 0.0, f"Pool wall quad {i},{kk} inverted: {fn} vs {expected_n}"

    # Pool floor: connect toe ring to smooth centerline spine (x=cx, z clamped [-4.4, +4.4])
    # Compute smooth C1 upward floor normal along the waterfall!
    def floor_normal_at_z(z: float) -> Tuple[float, float, float]:
        eps = 0.08
        dy_dz = (-depth_at_z(z + eps) - (-depth_at_z(z - eps))) / (2.0 * eps)
        # tangent along +Z is (0, dy_dz, 1) -> upward normal is (0, 1, -dy_dz)
        ln = math.hypot(1.0, dy_dz)
        return (0.0, 1.0 / ln, -dy_dz / ln)

    toe_floor_vis = [mesh.add_vertex((toe_xz[i][0], toe_y[i], toe_xz[i][1]), floor_normal_at_z(toe_xz[i][1]), (toe_xz[i][0] * 0.28, toe_xz[i][1] * 0.28)) for i in range(N)]
    spine_vis: List[int] = []
    for i in range(N):
        sz = max(-4.2, min(4.6, toe_xz[i][1]))
        sy = -depth_at_z(sz)
        spine_vis.append(mesh.add_vertex((cx, sy, sz), floor_normal_at_z(sz), (cx * 0.28, sz * 0.28)))

    for i in range(N):
        j = (i + 1) % N
        # Increasing theta (CW viewed from +Y): (spine[i], toe[j], toe[i]) gives +Y normal!
        mesh.add_triangle(spine_vis[i], toe_floor_vis[j], toe_floor_vis[i])
        pa = np.array(mesh.positions[spine_vis[i]])
        pb = np.array(mesh.positions[toe_floor_vis[j]])
        pc = np.array(mesh.positions[toe_floor_vis[i]])
        fn = np.cross(pb - pa, pc - pa)
        if np.linalg.norm(fn) > 1e-5:
            assert float(fn[1]) > 0.0, f"Pool floor tri A {i} inverted: {fn}"
        if spine_vis[i] != spine_vis[j]:
            pa2 = np.array(mesh.positions[spine_vis[i]])
            pb2 = np.array(mesh.positions[spine_vis[j]])
            pc2 = np.array(mesh.positions[toe_floor_vis[j]])
            fn2 = np.cross(pb2 - pa2, pc2 - pa2)
            if float(np.linalg.norm(fn2)) > 1e-5:
                if float(fn2[1]) > 0.0:
                    mesh.add_triangle(spine_vis[i], spine_vis[j], toe_floor_vis[j])
                else:
                    mesh.add_triangle(spine_vis[i], toe_floor_vis[j], spine_vis[j])
    mesh.end_group("freibad_pool_plaster", st_plaster)

    # Painted dark-blue swimming lane lines following the floor + waterfall contour (+0.016 m clear)
    for lx in (-37.85, -36.80, -35.75):
        z_samples = [(-6.8 + t * 13.6) for t in (k / 48.0 for k in range(49))]
        st_l = mesh.begin_group("freibad_lane_lines")
        prev_l = prev_r = None
        for zs in z_samples:
            ys = -depth_at_z(zs) + 0.016
            nrm = floor_normal_at_z(zs)
            vl = mesh.add_vertex((lx - 0.10, ys, zs), nrm, (0.0, zs * 0.25))
            vr = mesh.add_vertex((lx + 0.10, ys, zs), nrm, (1.0, zs * 0.25))
            if prev_l is not None:
                # Forward +Z: (prev_l, vl, vr, prev_r) has +Y normal
                mesh.add_quad(prev_l, vl, vr, prev_r)
            prev_l, prev_r = vl, vr
        mesh.end_group("freibad_lane_lines", st_l)
        # Classic T-bars at shallow & deep ends
        mesh.add_box((lx, -2.734, -6.8), (0.64, 0.012, 0.16), group_name="freibad_lane_lines")
        mesh.add_box((lx, -1.634, 6.8), (0.64, 0.012, 0.16), group_name="freibad_lane_lines")

    # 2 flush stainless steel main drain grates
    mesh.add_box((-36.8, -2.744, -5.8), (0.48, 0.012, 0.48), group_name="freibad_metal_detail")
    mesh.add_box((-36.8, -1.644, 5.8), (0.42, 0.012, 0.42), group_name="freibad_metal_detail")

    # Recessed stainless steel pool ladder + grab rails at the shallow NE wall
    lad_x, lad_z = -33.6, 7.7
    for off in (-0.28, 0.28):
        mesh.add_cylinder((lad_x + off, 0.05, lad_z + 0.18), (lad_x + off, 0.72, lad_z + 0.18), radius=0.022, segments=8, group_name="freibad_metal_railing")
        mesh.add_cylinder((lad_x + off, 0.72, lad_z + 0.18), (lad_x + off, 0.72, lad_z - 0.18), radius=0.022, segments=8, group_name="freibad_metal_railing")
        mesh.add_cylinder((lad_x + off, 0.72, lad_z - 0.18), (lad_x + off, -1.55, lad_z - 0.22), radius=0.022, segments=8, group_name="freibad_metal_railing")
    for rung_y in (-0.30, -0.62, -0.94, -1.26):
        mesh.add_box((lad_x, rung_y, lad_z - 0.21), (0.56, 0.03, 0.08), group_name="freibad_metal_detail")

    # === 3. Drained Kiddie Mini-Bowl ("Planschbecken") ===
    kx, kz, kr = -27.2, 6.4, 2.45
    kd = 1.18
    kN = 48
    k_pts: List[Tuple[float, float]] = []
    k_nrm_in: List[Tuple[float, float]] = []
    for i in range(kN):
        ang = (i / kN) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        k_pts.append((kx + ca * kr, kz + sa * kr))
        k_nrm_in.append((-ca, -sa))

    k_outer = _add_bullnose_coping(
        mesh, k_pts, k_nrm_in, [False] * kN, splines, "freibad_kiddie_coping",
        protrude_in=0.038, crest_y=0.048, back_width=0.22, group_name="freibad_coping_stone",
    )

    kK_tile, kK_trans = 2, 10
    kK = kK_tile + kK_trans
    k_pos: List[List[Tuple[float, float, float]]] = []
    k_nrm: List[List[Tuple[float, float, float]]] = []
    for i in range(kN):
        px, pz = k_pts[i]
        nix, niz = k_nrm_in[i]
        cp, cn = [], []
        for kk in range(kK + 1):
            if kk <= kK_tile:
                f = kk / kK_tile
                in_d, yy = 0.0, -0.18 * f
                ni, ny = 1.0, 0.0
            else:
                f = (kk - kK_tile) / kK_trans
                ang = f * math.pi * 0.5
                r_eff = kd - 0.18
                in_d = r_eff * (1.0 - math.cos(ang))
                yy = -0.18 - r_eff * math.sin(ang)
                ni, ny = math.cos(ang), math.sin(ang)
            cp.append((px + nix * in_d, yy, pz + niz * in_d))
            cn.append((nix * ni, ny, niz * ni))
        k_pos.append(cp)
        k_nrm.append(cn)

    st_kt = mesh.begin_group("freibad_pool_tile")
    kt_vis = [[mesh.add_vertex(k_pos[i][kk], k_nrm[i][kk], (i * 0.35, kk * 0.45)) for kk in range(kK_tile + 1)] for i in range(kN)]
    for i in range(kN):
        j = (i + 1) % kN
        for kk in range(kK_tile):
            mesh.add_quad(kt_vis[i][kk], kt_vis[i][kk + 1], kt_vis[j][kk + 1], kt_vis[j][kk])
    mesh.end_group("freibad_pool_tile", st_kt)

    st_kp = mesh.begin_group("freibad_pool_plaster")
    kp_vis = [[mesh.add_vertex(k_pos[i][kk], k_nrm[i][kk], (i * 0.25, kk * 0.25)) for kk in range(kK_tile, kK + 1)] for i in range(kN)]
    for i in range(kN):
        j = (i + 1) % kN
        for kk in range(kK_trans):
            mesh.add_quad(kp_vis[i][kk], kp_vis[i][kk + 1], kp_vis[j][kk + 1], kp_vis[j][kk])
    k_center = mesh.add_vertex((kx, -kd, kz), (0.0, 1.0, 0.0), (0.0, 0.0))
    k_toe = [mesh.add_vertex(k_pos[i][kK], (0.0, 1.0, 0.0), (k_pos[i][kK][0] * 0.35, k_pos[i][kK][2] * 0.35)) for i in range(kN)]
    for i in range(kN):
        j = (i + 1) % kN
        mesh.add_triangle(k_center, k_toe[j], k_toe[i])
    mesh.end_group("freibad_pool_plaster", st_kp)
    mesh.add_box((kx, -kd + 0.006, kz), (0.30, 0.012, 0.30), group_name="freibad_metal_detail")

    # === 4. Watertight Sun-Deck Apron (Zero Gaps / Zero Overlapping Grass!) ===
    # Main Pool deck: x in [-48.8, -30.5], z in [-15.2, +15.2]
    _build_polar_rect_apron(mesh, cx, cz, coping_outer_xz, (-48.8, -30.5, -15.2, 15.2), 0.0, "freibad_deck_pavers")
    # NE Kiddie deck: x in [-30.5, -24.0], z in [+1.8, +15.2]
    _build_polar_rect_apron(mesh, kx, kz, k_outer, (-30.5, -24.0, 1.8, 15.2), 0.0, "freibad_deck_pavers")
    # SE Freibad Entry Plaza: x in [-30.5, -24.0], z in [-15.2, +1.8]
    mesh.add_box((-27.25, -0.07, -6.7), (6.5, 0.14, 17.0), uv_scale=0.5, group_name="freibad_deck_pavers")

    # Low sandstone perimeter curb edging the entire Freibad terrace against the lawn
    for (c_pos, c_sz) in (
        ((-36.4, 0.03, 15.28), (24.96, 0.10, 0.16)),
        ((-36.4, 0.03, -15.28), (24.96, 0.10, 0.16)),
        ((-48.88, 0.03, 0.0), (0.16, 0.10, 30.72)),
        ((-23.92, 0.03, 8.5), (0.16, 0.10, 13.72)),
        ((-23.92, 0.03, -14.4), (0.16, 0.10, 1.76)),
    ):
        mesh.add_box(c_pos, c_sz, group_name="freibad_coping_stone")

    # === 5. Interactive 1m + 3m Retro Concrete Sprungturm (kept <= 2.95 m total height to stay hidden!) ===
    # Main tower base on South deep-end deck (z = -12.8)
    mesh.add_box((-36.8, 1.075, -13.15), (2.20, 2.15, 2.00), group_name="freibad_diving_concrete")
    # Upper 3m platform deck (y = 2.15 m above terrace = 4.90 m drop into the -2.75 m deep end!)
    mesh.add_box((-36.8, 2.07, -12.10), (1.70, 0.18, 2.90), group_name="freibad_diving_concrete")
    mesh.add_box((-36.8, 2.20, -10.05), (0.96, 0.08, 2.70), group_name="freibad_diving_board")
    # Galvanized handrails around the 3m platform (total top height 2.95 m <= hedge/baffle sightline!)
    for rx in (-37.58, -36.02):
        for rz in (-13.45, -12.15, -10.75):
            mesh.add_cylinder((rx, 2.15, rz), (rx, 2.92, rz), radius=0.024, segments=8, group_name="freibad_metal_railing")
        mesh.add_cylinder((rx, 2.92, -13.45), (rx, 2.92, -10.75), radius=0.026, segments=8, group_name="freibad_metal_railing")
        splines.append({
            "id": f"freibad_tower_rail_{int(rx*10)}",
            "type": "rail",
            "p0": [rx, 2.92, -13.45], "p1": [rx, 2.92, -10.75], "radius": 0.028,
        })
    mesh.add_cylinder((-37.58, 2.92, -13.45), (-36.02, 2.92, -13.45), radius=0.026, segments=8, group_name="freibad_metal_railing")

    # Rideable SW concrete prism ramp up to the 3m platform (solid extruded profile, zero stair steps!)
    add_extruded_profile(mesh, [(0.0, 0.0), (4.3, 0.0), (4.3, 2.15)], 1.30, (-42.2, 0.0, -13.15), 90.0, "freibad_diving_concrete")

    # Rideable 1m Sprungbrett: solid sloped East prism ramp -> flat launch deck -> white springboard over deep end
    sb_x = -34.5
    add_extruded_profile(mesh, [(0.0, 0.0), (3.1, 0.0), (3.1, 0.82)], 1.20, (-31.4, 0.0, -12.0), -90.0, "freibad_diving_concrete")
    # 1m launch deck + overhanging fiberglass diving board straight into the 2.75 m deep end!
    mesh.add_box((sb_x - 0.50, 0.41, -12.0), (1.00, 0.82, 1.20), group_name="freibad_diving_concrete")
    mesh.add_box((sb_x - 0.45, 0.86, -10.35), (0.86, 0.075, 3.10), group_name="freibad_diving_board")
    # Side handrail on West edge of 1m board
    mesh.add_cylinder((sb_x - 0.88, 0.84, -11.8), (sb_x - 0.88, 1.62, -11.8), radius=0.02, segments=8, group_name="freibad_metal_railing")
    mesh.add_cylinder((sb_x - 0.88, 0.84, -10.8), (sb_x - 0.88, 1.62, -10.8), radius=0.02, segments=8, group_name="freibad_metal_railing")
    mesh.add_cylinder((sb_x - 0.88, 1.62, -11.8), (sb_x - 0.88, 1.62, -10.8), radius=0.022, segments=8, group_name="freibad_metal_railing")

    # === 6. Rideable Yellow Retro Curved Water Slide ("Wasserrutsche") ===
    # Launch platform at (-44.4, 1.80, +5.4) with solid extruded North run-up prism ramp
    mesh.add_box((-44.4, 0.90, 5.4), (1.80, 1.80, 1.65), group_name="freibad_diving_concrete")
    add_extruded_profile(mesh, [(0.0, 0.0), (4.4, 0.0), (4.4, 1.80)], 1.40, (-44.4, 0.0, 10.6), 180.0, "freibad_diving_concrete")

    # Curved 24-segment THICK fiberglass U-trough sweeping from (-44.4, 1.80, +4.6) cleanly over coping into Main Pool
    s_segs = 24
    slide_w = 0.64  # half inner flat width -> 1.28 m rideable width!
    lip_h = 0.36
    shell_t = 0.10
    slide_pts: List[Tuple[float, float, float]] = []
    for i in range(s_segs + 1):
        t = i / s_segs
        p0 = (-44.4, 1.80, 4.6)
        p1 = (-45.0, 1.50, 1.6)
        p2 = (-43.6, 0.56, -0.55)
        p3 = (-40.45, 0.16, -0.2)
        u = 1.0 - t
        bx = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        by = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        bz = u**3 * p0[2] + 3 * u**2 * t * p1[2] + 3 * u * t**2 * p2[2] + t**3 * p3[2]
        slide_pts.append((bx, by, bz))

    st_sl = mesh.begin_group("freibad_slide_yellow")
    # 5-point curved U-trough inner cross section: (offset_right, offset_y, normal_right, normal_y)
    prof_u = [
        (-slide_w - 0.14, lip_h, 0.85, 0.52),
        (-slide_w * 0.65, 0.08, 0.35, 0.94),
        (0.0, 0.0, 0.0, 1.0),
        (slide_w * 0.65, 0.08, -0.35, 0.94),
        (slide_w + 0.14, lip_h, -0.85, 0.52),
    ]
    sl_in: List[List[int]] = []
    sl_out: List[List[int]] = []
    sl_rim_in_l: List[int] = []
    sl_rim_out_l: List[int] = []
    sl_rim_in_r: List[int] = []
    sl_rim_out_r: List[int] = []
    sl_lip_l: List[Tuple[float, float, float]] = []
    sl_lip_r: List[Tuple[float, float, float]] = []
    for i in range(s_segs + 1):
        i0, i1 = max(0, i - 1), min(s_segs, i + 1)
        tx = slide_pts[i1][0] - slide_pts[i0][0]
        tz = slide_pts[i1][2] - slide_pts[i0][2]
        tl = math.hypot(tx, tz)
        tx, tz = tx / tl, tz / tl
        rx, rz = tz, -tx  # right-side vector in XZ
        px, py, pz = slide_pts[i]
        r_in, r_out = [], []
        for k, (off_r, off_y, nr, ny) in enumerate(prof_u):
            ix = px + rx * off_r
            iy = py + off_y
            iz = pz + rz * off_r
            # Outward offset opposite inner normal for true thick fiberglass shell
            ox = ix - rx * nr * shell_t
            oy = iy - ny * shell_t
            oz = iz - rz * nr * shell_t
            r_in.append(mesh.add_vertex((ix, iy, iz), (rx * nr, ny, rz * nr), (i * 0.3, k * 0.25)))
            r_out.append(mesh.add_vertex((ox, oy, oz), (-rx * nr, -ny, -rz * nr), (i * 0.3, k * 0.25)))
            if k == 0:
                sl_lip_l.append((ix, iy, iz))
                sl_rim_in_l.append(mesh.add_vertex((ix, iy, iz), (0.0, 1.0, 0.0), (i * 0.3, 0.0)))
                sl_rim_out_l.append(mesh.add_vertex((ox, oy, oz), (0.0, 1.0, 0.0), (i * 0.3, 1.0)))
            elif k == 4:
                sl_lip_r.append((ix, iy, iz))
                sl_rim_in_r.append(mesh.add_vertex((ix, iy, iz), (0.0, 1.0, 0.0), (i * 0.3, 0.0)))
                sl_rim_out_r.append(mesh.add_vertex((ox, oy, oz), (0.0, 1.0, 0.0), (i * 0.3, 1.0)))
        sl_in.append(r_in)
        sl_out.append(r_out)

        if i in (5, 11, 17) and py > 0.30:
            mesh.add_cylinder((px, 0.0, pz), (px, py - shell_t, pz), radius=0.09, segments=10, group_name="freibad_metal_railing")

    def _add_oriented_quad(a: int, b: int, c: int, d: int, want_up: bool) -> None:
        pa, pb, pd = np.array(mesh.positions[a]), np.array(mesh.positions[b]), np.array(mesh.positions[d])
        ny = float(np.cross(pb - pa, pd - pa)[1])
        if (ny >= 0.0) == want_up:
            mesh.add_quad(a, b, c, d)
        else:
            mesh.add_quad(a, d, c, b)

    for i in range(s_segs):
        for k in range(len(prof_u) - 1):
            # Inner trough faces upward (+Y); outer underside shell faces downward (-Y)
            _add_oriented_quad(sl_in[i][k], sl_in[i + 1][k], sl_in[i + 1][k + 1], sl_in[i][k + 1], want_up=True)
            _add_oriented_quad(sl_out[i][k], sl_out[i + 1][k], sl_out[i + 1][k + 1], sl_out[i][k + 1], want_up=False)
        # Flat upward-facing rim caps connecting inner lip to outer lip on both sides
        _add_oriented_quad(sl_rim_in_l[i], sl_rim_in_l[i + 1], sl_rim_out_l[i + 1], sl_rim_out_l[i], want_up=True)
        _add_oriented_quad(sl_rim_in_r[i], sl_rim_in_r[i + 1], sl_rim_out_r[i + 1], sl_rim_out_r[i], want_up=True)
        if i % 2 == 0 and i + 2 <= s_segs:
            splines.append({"id": f"freibad_slide_lip_l_{i}", "type": "rail", "p0": list(sl_lip_l[i]), "p1": list(sl_lip_l[i + 2]), "radius": 0.04})
            splines.append({"id": f"freibad_slide_lip_r_{i}", "type": "rail", "p0": list(sl_lip_r[i]), "p1": list(sl_lip_r[i + 2]), "radius": 0.04})

    # Solid end caps closing the fiberglass U-trough thickness at launch & pool exit
    for end_i in (0, s_segs):
        for k in range(len(prof_u) - 1):
            a, b, c, d = sl_in[end_i][k], sl_in[end_i][k + 1], sl_out[end_i][k + 1], sl_out[end_i][k]
            mesh.add_quad(a, b, c, d) if end_i == 0 else mesh.add_quad(a, d, c, b)
    mesh.end_group("freibad_slide_yellow", st_sl)

    # === 7. Three Numbered Poolside Startblöcke ===
    for (bx, bz, rot) in (
        (-39.6, 9.1, 0.0),
        (-34.0, 9.1, 0.0),
        (-31.55, 5.2, -90.0),
    ):
        mesh.add_box((bx, 0.24, bz), (0.58, 0.48, 0.58), rot_y_deg=rot, group_name="freibad_diving_concrete")
        mesh.add_box((bx, 0.50, bz), (0.64, 0.06, 0.64), rot_y_deg=rot, group_name="freibad_diving_board")

    # === 8. Low-Profile Vintage Wooden Changing Cabins & Kiosk ("Waldbad Kiosk", max height 2.45 m!) ===
    # Tucked far West at x = -47.4, z in [-9.8, +2.0] — completely invisible from skatepark!
    mesh.add_box((-47.4, 1.18, -3.9), (2.30, 2.36, 11.4), group_name="freibad_cabin_wood")
    mesh.add_box((-47.2, 2.41, -3.9), (2.95, 0.14, 11.9), group_name="freibad_coping_stone")
    # Kiosk serving window recess & counter facing East toward pool
    mesh.add_box((-46.20, 0.94, -2.5), (0.36, 0.08, 2.8), group_name="freibad_diving_board")
    # Iconic tilted red-and-white striped awning slats overhanging the kiosk counter (~16 deg downward slope!)
    for ai in range(9):
        az = -5.7 + ai * 0.80
        g_aw = "freibad_awning_red" if ai % 2 == 0 else "freibad_diving_board"
        add_extruded_profile(mesh, [(0.0, 0.0), (1.45, -0.38), (1.45, -0.32), (0.0, 0.06)], 0.76, (-46.25, 2.24, az), 90.0, g_aw)
    # Changing cabin recessed doors (4 stalls)
    for cz_door in (-8.4, -7.2, -6.0, 0.2):
        mesh.add_box((-46.23, 0.98, cz_door), (0.06, 1.88, 0.78), group_name="freibad_diving_board")

    # Outdoor chrome shower pole + poolside wooden bench
    mesh.add_cylinder((-45.2, 0.0, 2.4), (-45.2, 2.25, 2.4), radius=0.032, segments=10, group_name="freibad_metal_railing")
    mesh.add_cylinder((-45.2, 2.25, 2.4), (-44.8, 2.18, 2.4), radius=0.022, segments=8, group_name="freibad_metal_railing")
    mesh.add_box((-45.2, 2.10, 2.4), (0.14, 0.04, 0.14), group_name="freibad_metal_detail")
    mesh.add_box((-44.6, 0.44, -9.8), (0.50, 0.06, 2.40), group_name="freibad_cabin_wood")
    mesh.add_box((-44.6, 0.21, -10.8), (0.44, 0.42, 0.08), group_name="freibad_metal_detail")
    mesh.add_box((-44.6, 0.21, -8.8), (0.44, 0.42, 0.08), group_name="freibad_metal_detail")

    # Retro Lifeguard Chair + red/white lifebuoy ring on West deck near Deep End
    lgx, lgz = -43.8, -7.6
    for dx, dz in ((-0.38, -0.38), (0.38, -0.38), (-0.38, 0.38), (0.38, 0.38)):
        mesh.add_cylinder((lgx + dx, 0.0, lgz + dz), (lgx + dx * 0.72, 1.75, lgz + dz * 0.72), radius=0.032, segments=8, group_name="freibad_metal_railing")
    mesh.add_box((lgx, 1.78, lgz), (0.78, 0.06, 0.78), group_name="freibad_diving_board")
    mesh.add_box((lgx - 0.32, 2.18, lgz), (0.06, 0.72, 0.74), group_name="freibad_diving_board")
    # Circular 12-segment red/white lifebuoy ring mounted on the east front legs
    lb_n = 12
    lb_r = 0.28
    lb_x, lb_y, lb_z = lgx + 0.39, 1.15, lgz
    for li in range(lb_n):
        a0 = (li / lb_n) * 2.0 * math.pi
        a1 = ((li + 1) / lb_n) * 2.0 * math.pi
        g_lb = "freibad_awning_red" if (li // 2) % 2 == 0 else "freibad_diving_board"
        mesh.add_cylinder(
            (lb_x, lb_y + math.sin(a0) * lb_r, lb_z + math.cos(a0) * lb_r),
            (lb_x, lb_y + math.sin(a1) * lb_r, lb_z + math.cos(a1) * lb_r),
            radius=0.055, segments=8, group_name=g_lb,
        )

    # SE Entry Plaza warm-up flatbar (grindable!)
    fx, fz0, fz1, fh = -26.8, -4.4, -0.6, 0.40
    mesh.add_box((fx, fh, (fz0 + fz1) * 0.5), (0.07, 0.07, fz1 - fz0), group_name="freibad_metal_railing")
    for lz in (fz0 + 0.25, fz1 - 0.25):
        mesh.add_box((fx, fh * 0.5, lz), (0.055, fh, 0.055), group_name="freibad_metal_railing")
        mesh.add_box((fx, 0.015, lz), (0.36, 0.03, 0.14), group_name="freibad_metal_railing")
    splines.append({
        "id": "freibad_plaza_flatbar",
        "type": "rail",
        "p0": [fx, fh + 0.035, fz0],
        "p1": [fx, fh + 0.035, fz1],
        "radius": 0.035,
    })


FM_SCALE = 1.15
FM_OX = -38.0
FM_OY = -0.0345
FM_OZ = 69.0


def ensure_forest_miniramp_textures(out_dir: str) -> None:
    """Copy the 12 Forest Miniramp PBR PNGs from mods/garden-miniramp/output/textures/ into out_dir/textures/."""
    here = os.path.dirname(os.path.abspath(__file__))
    src_dir = os.path.abspath(os.path.join(here, "..", "garden-miniramp", "output", "textures"))
    dst_dir = os.path.join(out_dir, "textures")
    os.makedirs(dst_dir, exist_ok=True)
    for base in ("dark_wood_ramp", "dark_wood_deck", "dark_wood_timber", "coping_steel"):
        for suf in ("albedo", "normal", "hdrp_maskmap"):
            fname = f"{base}_{suf}.png"
            src = os.path.join(src_dir, fname)
            dst = os.path.join(dst_dir, fname)
            if not os.path.exists(src):
                raise FileNotFoundError(f"Missing Forest Miniramp PBR texture: {src}")
            shutil.copyfile(src, dst)


def build_forest_miniramp(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    """Build the dark-wood Forest Miniramp (without backyard house or duplicate lawn)
    inside the hidden North-West forest clearing of Skatepark Bockenem."""
    here = os.path.dirname(os.path.abspath(__file__))
    gm_dir = os.path.abspath(os.path.join(here, "..", "garden-miniramp"))
    gm_path = os.path.join(gm_dir, "generate_park.py")
    layout_path = os.path.join(gm_dir, "layout.json")

    spec = importlib.util.spec_from_file_location("garden_miniramp_gen", gm_path)
    gm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gm)

    with open(layout_path, "r", encoding="utf-8") as fh:
        L = json.load(fh)

    fm_mesh = MeshBuilder("ForestMiniramp")
    fm_splines: List[Dict[str, Any]] = []
    n_curve = int(L["ramp"].get("curve_segments", 20))

    # 5 wooden stepping stones beside the east access stairs
    for i in range(5):
        px = 7.8 + i * 0.68
        gm.sg.add_convex_solid(
            fm_mesh,
            gm.sg.box_pts((px, px + 0.45), (0.0, 0.03), (4.6, 6.2)),
            f"obst_garden_step_{i}_dark_wood_timber",
        )

    for o in L["obstacles"]:
        t = o["type"]
        if t == "deck":
            mat = o.get("material", "dark_wood_ramp")
            gm.sg.add_convex_solid(
                fm_mesh,
                gm.sg.box_pts(o["x"], (0.0, float(o["h"])), o["z"]),
                f"obst_{o['id']}_{mat}",
            )
        elif t == "deck_elev":
            gm.tg.add_deck_box(fm_mesh, o)
        elif t == "stairs":
            gm.tg.add_stairs(fm_mesh, o)
        elif t == "stairs_x":
            xa, xb = float(o["x"][0]), float(o["x"][1])
            za, zb = float(o["z"][0]), float(o["z"][1])
            y_lo, y_hi = float(o["y_low"]), float(o["y_high"])
            n = int(o["steps"])
            sgn = int(o.get("dir", -1))
            mat = o.get("material", "dark_wood_timber")
            dx = (xb - xa) / n
            for k in range(n):
                top = y_lo + (y_hi - y_lo) * (k + 1) / (n + 1)
                if sgn > 0:
                    x0s, x1s = xa + k * dx, xb
                else:
                    x0s, x1s = xa, xb - k * dx
                gm.sg.add_convex_solid(
                    fm_mesh,
                    gm.sg.box_pts((x0s, x1s), (y_lo, top), (za, zb)),
                    f"obst_{o['id']}_{mat}_s{k:02d}",
                )
        elif t == "transition":
            base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
            normal = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
            gm.sg.add_profile_face(
                fm_mesh,
                gm.sg.obstacle_footprint(o),
                base,
                normal,
                gm.sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=n_curve),
                f"obst_{o['id']}_{o.get('material', 'dark_wood_ramp')}",
            )
        else:
            raise ValueError(f"Unknown Forest Miniramp obstacle type: {t}")

    for wr in L.get("wood_railings", []):
        gm.add_wooden_railing(fm_mesh, wr, height=1.05)

    for e in L.get("grind_edges", []):
        etype = e.get("type", "coping")
        fm_splines.append({"id": e["id"], "type": etype, "p0": e["p0"], "p1": e["p1"]})
        if etype == "coping":
            r_pipe, dy = 0.034, 0.022
            fm_mesh.add_cylinder(
                (e["p0"][0], e["p0"][1] - dy, e["p0"][2]),
                (e["p1"][0], e["p1"][1] - dy, e["p1"][2]),
                radius=r_pipe,
                segments=14,
                group_name=f"coping_{e['id']}_coping_steel",
            )

    fm_mesh.smooth_curved_normals(angle_deg=38.0)
    gm.verify_geometry(fm_mesh, fm_splines)

    # Append scaled & translated into Bockenem world meters (+X East, +Y Up, +Z North)
    base_v = len(mesh.positions)
    base_i = len(mesh.indices)
    mesh.positions.extend(
        (x * FM_SCALE + FM_OX, y * FM_SCALE + FM_OY, z * FM_SCALE + FM_OZ)
        for x, y, z in fm_mesh.positions
    )
    mesh.normals.extend(fm_mesh.normals)
    mesh.uvs.extend((u * FM_SCALE, v * FM_SCALE) for u, v in fm_mesh.uvs)
    mesh.indices.extend(idx + base_v for idx in fm_mesh.indices)
    for gname, gstart, gcount in fm_mesh.groups:
        mesh.groups.append((f"forest_miniramp_{gname}", gstart + base_i, gcount))

    for sp in fm_splines:
        splines.append({
            "id": f"fm_{sp['id']}",
            "type": sp["type"],
            "p0": [
                sp["p0"][0] * FM_SCALE + FM_OX,
                sp["p0"][1] * FM_SCALE + FM_OY,
                sp["p0"][2] * FM_SCALE + FM_OZ,
            ],
            "p1": [
                sp["p1"][0] * FM_SCALE + FM_OX,
                sp["p1"][1] * FM_SCALE + FM_OY,
                sp["p1"][2] * FM_SCALE + FM_OZ,
            ],
            "radius": 0.036,
        })


def build_park_meshes(layout: Dict[str, Any], include_scenery: bool) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    """Build the park in unscaled layout units, scale it by map_scale, then add the real-size extras.
    Returned mesh and splines are in final world meters (+X East, +Z North)."""
    mesh = MeshBuilder("BockenemSkatepark" if include_scenery else "BockenemObstaclesOnly")
    splines: List[Dict[str, Any]] = []
    s = float(layout.get("map_scale", 1.0))

    poly = [(float(p[0]), float(p[1])) for p in layout["pad_polygon_xz"]]
    add_polygon_slab(mesh, poly, top_y=0.0, thickness=float(layout["pad_thickness"]), group_name="asphalt_pad")

    build_north_populaer_bank(mesh, layout["north_rollin_bank"], splines)
    build_south_populaer_quarter(mesh, layout["south_quarter_pipe"], splines)
    build_central_populaer_funbox(mesh, layout["central_funbox"], splines)
    build_concrete_curb(mesh, layout["concrete_curb"], splines)
    build_square_flatbar(mesh, layout["square_flatbar"], splines)

    if include_scenery:
        build_surroundings(mesh, layout)

    # --- Uniform map scale (positions only; normals are unchanged by a uniform scale) ---
    if abs(s - 1.0) > 1e-9:
        mesh.positions = [(x * s, y * s, z * s) for x, y, z in mesh.positions]
        for sp in splines:
            sp["p0"] = [v * s for v in sp["p0"]]
            sp["p1"] = [v * s for v in sp["p1"]]

    # --- Real-size extras, placed in scaled world meters ---
    ex = layout.get("extras", {})
    xw, xe, zs, zn = pad_bounds(layout)
    ri = layout["north_rollin_bank"]

    if "mobile_kicker" in ex:
        k = ex["mobile_kicker"]
        rollin_west = (float(ri["x"]) - float(ri["width"]) * 0.5) * s
        x_back = rollin_west - float(k.get("gap_to_rollin_side", 0.6))
        z_c = float(ri["z"]) * s + float(k.get("z_offset_from_rollin_lip", -0.6))
        add_mobile_kicker(mesh, k, x_back - float(k["length"]), z_c, splines)

    if "mobile_kicker_quarter" in ex:
        # Second red/black kicker beside the South quarter, arranged like the one beside the roll-in
        k2 = {**ex.get("mobile_kicker", {}), **ex["mobile_kicker_quarter"]}
        qp = layout["south_quarter_pipe"]
        q_west = (float(qp["x"]) - float(qp["width"]) * 0.5) * s
        x_back = q_west - float(k2.get("gap_to_quarter_side", 0.6))
        z_c = float(qp["z"]) * s + float(k2.get("z_offset_from_quarter_lip", 0.6))
        add_mobile_kicker(mesh, k2, x_back - float(k2["length"]), z_c, splines)

    if include_scenery:
        if "basketball_hoop" in ex:
            bh = ex["basketball_hoop"]
            add_basketball_hoop(mesh, float(bh.get("x_layout", -3.0)) * s, zn * s + 0.45, bh)

        path = layout.get("scenery", {}).get("north_path")
        if "table_tennis" in ex and path:
            tt = ex["table_tennis"]
            path_west = (float(path["x"]) - float(path["width"]) * 0.5) * s
            add_table_tennis_table(mesh, path_west - float(tt.get("gap_to_path", 1.4)) - 0.7625,
                                   zn * s + float(tt.get("z_from_pad_edge", 3.4)))

        if "wheelie_bin" in ex:
            wb = ex["wheelie_bin"]
            add_realistic_wheelie_bin(mesh, xe * s - float(wb.get("inset_from_edge", 0.45)),
                                      float(wb.get("z_layout", -1.6)) * s, rot_y_deg=float(wb.get("rot_y_deg", 90.0)))

        # Secret Waldbad Bockenem Freibad — appended LAST so Mat_0..Mat_16 indices never shift!
        build_secret_freibad(mesh, splines, layout)
        # Hidden Forest Miniramp clearing — appended after Freibad so existing indices never shift!
        build_forest_miniramp(mesh, splines)

    return mesh, splines


def scaled_spawn(layout: Dict[str, Any]) -> Dict[str, float]:
    s = float(layout.get("map_scale", 1.0))
    sp = layout["spawn_point"]
    return {"x": float(sp["x"]) * s, "y": float(sp["y"]), "z": float(sp["z"]) * s, "yaw_deg": float(sp.get("yaw_deg", 0.0))}


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(here, "output")
    os.makedirs(out_dir, exist_ok=True)

    with open(os.path.join(here, "layout.json"), "r", encoding="utf-8") as f:
        layout = json.load(f)

    if not os.path.exists(os.path.join(out_dir, "textures", "bockenem_skybox.png")):
        generate_pbr_textures(out_dir, size=1024)
        import generate_textures
        generate_textures.generate_all_textures(out_dir, size=1024)
    import generate_textures as _gt_freibad
    _gt_freibad.ensure_freibad_textures(out_dir, size=1024)
    ensure_forest_miniramp_textures(out_dir)
    generate_populaer_concrete(out_dir, size=1024)
    os.makedirs(os.path.join(out_dir, "textures"), exist_ok=True)
    for suf in ("albedo", "normal", "hdrp_maskmap"):
        shutil.copyfile(os.path.join(out_dir, f"concrete_{suf}.png"), os.path.join(out_dir, "textures", f"concrete_{suf}.png"))

    S = float(layout.get("map_scale", 1.0))
    full_mesh, splines = build_park_meshes(layout, include_scenery=True)
    obs_mesh, _ = build_park_meshes(layout, include_scenery=False)

    def build_group_materials(m: MeshBuilder) -> Dict[str, Tuple[Tuple[float, float, float, float], float, float]]:
        mats: Dict[str, Tuple[Tuple[float, float, float, float], float, float]] = {}
        for gname, _, _ in m.groups:
            r, g, b = group_preview_color(gname)
            gl = gname.lower()
            is_metal = ("metal" in gl) or ("railing" in gl) or ("flatbar" in gl)
            met = 0.78 if is_metal else 0.0
            rough = 0.36 if is_metal else (0.88 if "asphalt" in gl or "grass" in gl else 0.68)
            mats[gname] = ((r / 255.0, g / 255.0, b / 255.0, 1.0), met, rough)
        return mats

    # Files are written X-mirrored: Unity's importers negate X again, so inside Unity the park sits
    # at exactly the layout coordinates (+X East, +Z North) with the real-world (unmirrored) layout.
    full_export = full_mesh.mirrored_x()
    obs_export = obs_mesh.mirrored_x()
    full_export.export_obj(os.path.join(out_dir, "bockenem_skatepark.obj"))
    full_export.export_glb(os.path.join(out_dir, "bockenem_skatepark.glb"), group_materials=build_group_materials(full_export))

    obs_export.export_obj(os.path.join(out_dir, "bockenem_obstacles_only.obj"))
    obs_export.export_glb(os.path.join(out_dir, "bockenem_obstacles_only.glb"), group_materials=build_group_materials(obs_export))

    with open(os.path.join(out_dir, "grind_splines.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "coordinate_system": "Unity world space after import: +X East, +Y Up, +Z North (meters)",
                "map_scale": float(layout.get("map_scale", 1.0)),
                "spawn_point": scaled_spawn(layout),
                "grind_splines": splines,
            },
            f,
            indent=2,
        )

    render_blueprint(layout, os.path.join(out_dir, "bockenem_blueprint.png"))

    # Render perspective view matching ref04_overview_looking_north.jpg (standing South-West-Center looking North)
    render_software_3d_view(
        full_mesh,
        cam_pos=(-1.8 * S, 1.6, -13.2 * S),
        look_at=(1.4 * S, 1.0, 2.0 * S),
        out_path=os.path.join(out_dir, "preview_looking_north.png"),
        title="Bockenem 3D Preview - Looking North (compare with ref04_overview_looking_north.jpg)",
    )

    # Render elevated isometric overview from SW
    render_software_3d_view(
        full_mesh,
        cam_pos=(-19.0 * S, 19.0 * S, -22.0 * S),
        look_at=(0.5 * S, 0.5, 2.5 * S),
        out_path=os.path.join(out_dir, "preview_isometric.png"),
        title="Bockenem 3D Preview - Elevated SW Isometric Overview",
    )

    # Render clean widescreen RGBA thumbnail matching BMX Streets map format (<MapName>.png alongside <MapName> bundle)
    render_software_3d_view(
        full_mesh,
        cam_pos=(-12.0 * S, 4.6, -11.0 * S),
        look_at=(0.2 * S, 1.0, 2.0 * S),
        out_path=os.path.join(out_dir, "Skatepark Bockenem.png"),
        title="",
        width=1920,
        height=1080,
    )

    print(
        f"[Bockenem 1:1] Full: {len(full_mesh.positions)} verts / {len(full_mesh.indices)//3} tris | "
        f"Obstacles-only: {len(obs_mesh.positions)} verts / {len(obs_mesh.indices)//3} tris | "
        f"{len(splines)} grind splines -> {out_dir}"
    )


if __name__ == "__main__":
    main()
