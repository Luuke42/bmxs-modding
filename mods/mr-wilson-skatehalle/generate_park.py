"""AAA Film-Reference 3D Procedural Skatehall Generator for Mr. Wilson Skatehalle Kassel.

Photo-matched 1:1 to all 10 reference photographs (ref01_bowl_crane_wide.jpg .. ref10_bmx_box_entrance_view.jpg):
  - Historic weathered German industrial factory hall: 50.0 m x 16.0 m x 8.4 m
      X in [-8.0, +8.0]  (-X West Glass-Block Wall, +X East Pipe/Gallery Wall)
      Z in [-25.0, +25.0] (-Z Entrance End, +Z Concrete Bowl Back Wall)
  - Architectural Hero Assets (multi-part beveled/flanged AAA geometry, zero primitive placeholders):
      * West Wall (-X): 8 structural bays w/ beveled pilasters, ochre weathered dado, paired recessed
        Glasbausteine glass-block windows w/ sills, bowl-end sliding doors + wooden rail + exposed brick
      * East Wall (+X): Elevated wooden spectator gallery walkway w/ open stud framing & double rail,
        3 parallel flanged steel heating pipes w/ drop loops & wall clamps, 4 louvered blue wall heaters,
        red 112 fire cabinets & extinguishers
      * Roof & Skylight: 9 full-span gusseted Warren steel roof trusses, longitudinal steel roof purlins,
        exposed weathered industrial ceiling panels & bright glazed central ridge skylight w/ steel mullions (ref02-ref05)
      * Two AAA Multi-Part Olive-Green ABUS 10000 kp Overhead Bridge Cranes (Z=-16.8 & Z=+11.8):
        flanged twin box girders w/ web stiffeners, end trucks w/ wheels, cantilevered grated catwalk w/
        tubular handrails & kickplate, blue electric hoist motor/trolley & hook block, vintage bell lamps
      * Entrance End (-Z): Recessed concrete bays, open entrance doorway + vestibule, steel gantry stairs,
        contoured blue folded cinema-seat benches, wooden Rauchen-verboten barrier
      * Bowl End (+Z): Historic 52-block dentil cornice molding, plush worn bowl-corner sofas, wall bench
  - 5 Rideable Skatepark Zones (>= 24-32 smooth segments, zero wheel-catching seams, full grind splines):
      * Zone 1: Full-width birch entrance quarter (1.75 m), curved 90-deg West corner pocket, East roll-in hip
      * Zone 2: Long West birch quarterpipe, freestanding smooth cast-concrete hip-quarter (1.15 m),
        4-stair set w/ crimson-red risers, hexagonal black coffin w/ white cross (+), side kicker bank,
        elevated East birch plaza (0.68 m) w/ grey curved silhouette wallride, angled wall-rail,
        black down-ledge hubba + 3-stair drop & East flat ledge
      * Zone 3: Tall West birch quarter extension (2.28 m), West flat ledge / manual box, A-frame curb rail,
        double-sided birch spine-hip transfer, center BMX launch box / tabletop & East low ledge
      * Zone 4: Wide 3-section rear turnaround birch ramp wall rising cleanly to 1.85 m bowl deck
        (West quarter, central roll-in bank w/ smooth knuckle, East quarter w/ dark coping, East corner bank)
      * Zone 5: Sunken hand-troweled concrete multi-pocket pool bowl (~13.6 m x 10.6 m, 1.60-1.85 m deep)
        w/ deep West pocket, central 3.15 m concrete tombstone extension, right-side protruding peninsula hip
        w/ black-and-white checkered pool tile band & nose medallion, far-right concrete hip, continuous
        24-seg round steel pool coping & full closed-loop bowl coping GrindSplines!

Exports X-mirrored OBJ (+ GLB) so Unity's OBJ X-negation restores exact layout coordinates (+X East, +Z Bowl),
plus grind_splines.json and a 2D top-down verification blueprint PNG.
"""
from __future__ import annotations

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


# ==============================================================================
# Low-Level Clean Geometry Primitives (Exact Normals, Real-World Meter UVs)
# ==============================================================================

def _norm3(v: Tuple[float, float, float]) -> Tuple[float, float, float]:
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / l, v[1] / l, v[2] / l) if l > 1e-9 else (0.0, 1.0, 0.0)


def _cross(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> Tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _sub(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> Tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _plan_uv(p: Tuple[float, float, float], n: Tuple[float, float, float], scale: float = 0.5) -> Tuple[float, float]:
    ax, ay, az = abs(n[0]), abs(n[1]), abs(n[2])
    if ay >= ax and ay >= az:
        return (p[0] * scale, p[2] * scale)
    if ax >= az:
        return (p[2] * scale, p[1] * scale)
    return (p[0] * scale, p[1] * scale)


def add_quad_pts(
    mesh: MeshBuilder,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    p2: Tuple[float, float, float],
    p3: Tuple[float, float, float],
    uv_scale: float = 0.5,
    custom_uvs: Sequence[Tuple[float, float]] | None = None,
) -> None:
    """Add an oriented quad (CCW outward winding in right-handed Y-up layout space)."""
    n = _norm3(_cross(_sub(p1, p0), _sub(p2, p0)))
    pts = (p0, p1, p2, p3)
    if custom_uvs is not None:
        uvs = custom_uvs
    else:
        uvs = [_plan_uv(p, n, uv_scale) for p in pts]
    idxs = [mesh.add_vertex(pts[i], n, uvs[i]) for i in range(4)]
    mesh.add_quad(*idxs)


def add_tri_pts(
    mesh: MeshBuilder,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    p2: Tuple[float, float, float],
    uv_scale: float = 0.5,
) -> None:
    n = _norm3(_cross(_sub(p1, p0), _sub(p2, p0)))
    i0 = mesh.add_vertex(p0, n, _plan_uv(p0, n, uv_scale))
    i1 = mesh.add_vertex(p1, n, _plan_uv(p1, n, uv_scale))
    i2 = mesh.add_vertex(p2, n, _plan_uv(p2, n, uv_scale))
    mesh.add_triangle(i0, i1, i2)


def add_box_minmax(
    mesh: MeshBuilder,
    x: Tuple[float, float],
    y: Tuple[float, float],
    z: Tuple[float, float],
    group_name: str,
    uv_scale: float = 0.5,
) -> None:
    x0, x1 = min(x), max(x)
    y0, y1 = min(y), max(y)
    z0, z1 = min(z), max(z)
    if (x1 - x0) < 1e-5 or (y1 - y0) < 1e-5 or (z1 - z0) < 1e-5:
        return
    mesh.add_box(
        ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5),
        (x1 - x0, y1 - y0, z1 - z0),
        rot_y_deg=0.0,
        uv_scale=uv_scale,
        group_name=group_name,
    )


def add_beveled_box(
    mesh: MeshBuilder,
    x: Tuple[float, float],
    y: Tuple[float, float],
    z: Tuple[float, float],
    bevel: float,
    group_name: str,
    uv_scale: float = 0.5,
) -> None:
    """Box with crisp 45-deg top-edge bevel for AAA architectural ledges, sills, coping blocks & furniture."""
    x0, x1 = min(x), max(x)
    y0, y1 = min(y), max(y)
    z0, z1 = min(z), max(z)
    b = min(bevel, (x1 - x0) * 0.25, (y1 - y0) * 0.35, (z1 - z0) * 0.25)
    if b < 1e-4:
        add_box_minmax(mesh, x, y, z, group_name, uv_scale)
        return
    start = mesh.begin_group(group_name)
    yb = y1 - b
    # Main vertical body y0..yb
    # Bottom
    add_quad_pts(mesh, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_scale)
    # 4 sides (outward CCW)
    add_quad_pts(mesh, (x0, y0, z1), (x1, y0, z1), (x1, yb, z1), (x0, yb, z1), uv_scale)  # +Z
    add_quad_pts(mesh, (x1, y0, z0), (x0, y0, z0), (x0, yb, z0), (x1, yb, z0), uv_scale)  # -Z
    add_quad_pts(mesh, (x1, y0, z1), (x1, y0, z0), (x1, yb, z0), (x1, yb, z1), uv_scale)  # +X
    add_quad_pts(mesh, (x0, y0, z0), (x0, y0, z1), (x0, yb, z1), (x0, yb, z0), uv_scale)  # -X
    # 4 chamfered top bevel strips yb..y1
    add_quad_pts(mesh, (x0, yb, z1), (x1, yb, z1), (x1 - b, y1, z1 - b), (x0 + b, y1, z1 - b), uv_scale)  # +Z
    add_quad_pts(mesh, (x1, yb, z0), (x0, yb, z0), (x0 + b, y1, z0 + b), (x1 - b, y1, z0 + b), uv_scale)  # -Z
    add_quad_pts(mesh, (x1, yb, z1), (x1, yb, z0), (x1 - b, y1, z0 + b), (x1 - b, y1, z1 - b), uv_scale)  # +X
    add_quad_pts(mesh, (x0, yb, z0), (x0, yb, z1), (x0 + b, y1, z1 - b), (x0 + b, y1, z0 + b), uv_scale)  # -X
    # Flat beveled top
    add_quad_pts(mesh, (x0 + b, y1, z1 - b), (x1 - b, y1, z1 - b), (x1 - b, y1, z0 + b), (x0 + b, y1, z0 + b), uv_scale)
    mesh.end_group(group_name, start)


def add_extruded_profile(
    mesh: MeshBuilder,
    pts_2d: Sequence[Tuple[float, float]],
    axis: str,
    s0: float,
    s1: float,
    group_name: str,
    uv_scale: float = 0.5,
    smooth_side: bool = True,
    cap_ends: bool = True,
    side_group: str | None = None,
) -> None:
    """Extrude a closed 2D polygon cleanly along `axis` ('x' or 'z') from s0 to s1.

    pts_2d:
      - if axis == 'x': polygon in (z, y) plane; extruded along x in [s0, s1]
      - if axis == 'z': polygon in (x, y) plane; extruded along z in [s0, s1]
    Automatically normalizes 2D winding to positive signed area (CCW) so ALL outward faces are 100% consistent!
    """
    pts = list(pts_2d)
    # Compute 2D signed area
    area2 = 0.0
    n = len(pts)
    for i in range(n):
        x_a, y_a = pts[i]
        x_b, y_b = pts[(i + 1) % n]
        area2 += x_a * y_b - x_b * y_a
    if area2 < 0.0:
        pts.reverse()

    if s1 < s0:
        s0, s1 = s1, s0

    def to3(u: float, y: float, s: float) -> Tuple[float, float, float]:
        if axis == "x":
            return (s, y, u)
        return (u, y, s)

    # Check outward orientation of lateral quads:
    # For axis == 'z': 2D is (x, y) CCW; outward 2D normal of edge (i -> i+1) is (+dy, -dx).
    #   Quad (p_i(s0), p_i+1(s0), p_i+1(s1), p_i(s1)) has cross((dx, dy, 0), (0, 0, +ds)) = (+dy*ds, -dx*ds, 0) -> OUTWARD!
    # For axis == 'x': 2D is (z, y) CCW; outward 2D normal in (z,y) is (+dy, -dz) -> in 3D (x,y,z) is (0, -dz, +dy).
    #   Quad (p_i(s0), p_i(s1), p_i+1(s1), p_i+1(s0)) has cross((ds, 0, 0), (0, dy, dz)) = (0, -dz*ds, +dy*ds) -> OUTWARD!
    start = mesh.begin_group(group_name)
    arc_len = 0.0
    for i in range(n):
        u0, y0 = pts[i]
        u1, y1 = pts[(i + 1) % n]
        seg = math.hypot(u1 - u0, y1 - y0)
        if seg < 1e-6:
            continue
        a0 = to3(u0, y0, s0)
        a1 = to3(u1, y1, s0)
        b1 = to3(u1, y1, s1)
        b0 = to3(u0, y0, s1)
        uv0 = arc_len * uv_scale
        uv1 = (arc_len + seg) * uv_scale
        sv0 = s0 * uv_scale
        sv1 = s1 * uv_scale
        if axis == "z":
            add_quad_pts(mesh, a0, a1, b1, b0, custom_uvs=[(uv0, sv0), (uv1, sv0), (uv1, sv1), (uv0, sv1)])
        else:
            add_quad_pts(mesh, a0, b0, b1, a1, custom_uvs=[(sv0, uv0), (sv1, uv0), (sv1, uv1), (sv0, uv1)])
        arc_len += seg
    mesh.end_group(group_name, start)

    if cap_ends:
        # Ear-clipping fan/centroid triangulation works for star-shaped/convex ramp profiles (quarterpipes, banks, spines)
        # Use robust ear clipping so even concave quarterpipe profiles cap cleanly with ZERO leaks!
        tris_2d = _ear_clip_2d(pts)
        cg = side_group or group_name
        c_start = mesh.begin_group(cg)
        for i0, i1, i2 in tris_2d:
            # Cap at s0 & cap at s1: verify outward normal sign
            p_s0 = [to3(pts[k][0], pts[k][1], s0) for k in (i0, i1, i2)]
            p_s1 = [to3(pts[k][0], pts[k][1], s1) for k in (i0, i1, i2)]
            n0 = _cross(_sub(p_s0[1], p_s0[0]), _sub(p_s0[2], p_s0[0]))
            want_s0 = -1.0
            dot0 = n0[0] if axis == "x" else n0[2]
            if dot0 * want_s0 > 0:
                add_tri_pts(mesh, p_s0[0], p_s0[1], p_s0[2], uv_scale)
                add_tri_pts(mesh, p_s1[0], p_s1[2], p_s1[1], uv_scale)
            else:
                add_tri_pts(mesh, p_s0[0], p_s0[2], p_s0[1], uv_scale)
                add_tri_pts(mesh, p_s1[0], p_s1[1], p_s1[2], uv_scale)
        mesh.end_group(cg, c_start)


def _point_in_tri_2d(p, a, b, c) -> bool:
    def sign(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = sign(p, a, b), sign(p, b, c), sign(p, c, a)
    has_neg = (d1 < -1e-9) or (d2 < -1e-9) or (d3 < -1e-9)
    has_pos = (d1 > 1e-9) or (d2 > 1e-9) or (d3 > 1e-9)
    return not (has_neg and has_pos)


def _ear_clip_2d(pts: Sequence[Tuple[float, float]]) -> List[Tuple[int, int, int]]:
    """Robust ear-clipping triangulation for simple CCW 2D polygons (concave quarterpipes, curved wallrides, coffins)."""
    idxs = list(range(len(pts)))
    tris: List[Tuple[int, int, int]] = []
    guard = 0
    while len(idxs) > 3 and guard < len(pts) * len(pts) + 20:
        guard += 1
        clipped = False
        m = len(idxs)
        for k in range(m):
            ip = idxs[(k - 1) % m]
            ic = idxs[k]
            inxt = idxs[(k + 1) % m]
            a, b, c = pts[ip], pts[ic], pts[inxt]
            cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cross <= 1e-10:
                continue
            inside = False
            for j in idxs:
                if j in (ip, ic, inxt):
                    continue
                if _point_in_tri_2d(pts[j], a, b, c):
                    inside = True
                    break
            if not inside:
                tris.append((ip, ic, inxt))
                idxs.pop(k)
                clipped = True
                break
        if not clipped:
            break
    if len(idxs) == 3:
        tris.append((idxs[0], idxs[1], idxs[2]))
    return tris


def add_quarterpipe(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    oid: str,
    axis: str,
    s_range: Tuple[float, float],
    toe_u: float,
    lip_u: float,
    back_u: float,
    y_bot: float,
    y_top: float,
    n_seg: int = 28,
    material: str = "birch_plywood",
    side_material: str = "raw_wood_side",
    add_coping: bool = True,
    coping_mat: str = "coping_steel",
    coping_r: float = 0.036,
) -> None:
    """Build a silky-smooth >= 24-segment circular quarterpipe + top deck + round steel coping + GrindSpline.

    axis == 'x': extrudes along X in s_range, profile in (Z, Y) plane; toe_u = front Z (y_bot), lip_u = lip Z (y_top), back_u = deck back Z.
    axis == 'z': extrudes along Z in s_range, profile in (X, Y) plane; toe_u = front X (y_bot), lip_u = lip X (y_top), back_u = deck back X.
    """
    h = y_top - y_bot
    run = abs(lip_u - toe_u)
    sgn = 1.0 if lip_u > toe_u else -1.0  # direction from toe -> lip
    # Circular transition curve tangent to floor (y_bot) at toe_u and reaching (lip_u, y_top):
    # Center of circle is at (toe_u, y_bot + R) where R = (run^2 + h^2) / (2 * h)
    # Wait: ensure R >= h so arc never loops back past vertical!
    R = max(h * 1.02, (run * run + h * h) / (2.0 * h))
    # Actual horizontal span from toe to lip along circular arc of radius R and height h:
    theta_max = math.acos(max(-1.0, min(1.0, (R - h) / R)))
    arc_run = R * math.sin(theta_max)
    # Scale horizontally by run / arc_run so exact toe_u and lip_u are hit with smooth floor tangency!
    u_scale = run / max(arc_run, 1e-6)

    curve: List[Tuple[float, float]] = []
    for i in range(n_seg + 1):
        th = theta_max * i / n_seg
        u = toe_u + sgn * (R * math.sin(th)) * u_scale
        y = y_bot + R * (1.0 - math.cos(th))
        curve.append((u, y))

    # Build closed polygon: curve (toe -> lip) -> back top -> back bottom -> toe
    poly = list(curve)
    if abs(back_u - lip_u) > 1e-3:
        poly.append((back_u, y_top))
    poly.append((back_u, y_bot))

    s0, s1 = min(s_range), max(s_range)
    add_extruded_profile(
        mesh,
        poly,
        axis=axis,
        s0=s0,
        s1=s1,
        group_name=f"obst_{oid}_{material}",
        uv_scale=0.50,
        cap_ends=True,
        side_group=f"obst_{oid}_side_{side_material}",
    )

    if add_coping:
        cy = y_top - coping_r * 0.30
        cu = lip_u - sgn * coping_r * 0.20
        if axis == "x":
            p0 = (s0, cy, cu)
            p1 = (s1, cy, cu)
            sp0 = [round(s0, 4), round(y_top, 4), round(lip_u, 4)]
            sp1 = [round(s1, 4), round(y_top, 4), round(lip_u, 4)]
        else:
            p0 = (cu, cy, s0)
            p1 = (cu, cy, s1)
            sp0 = [round(lip_u, 4), round(y_top, 4), round(s0, 4)]
            sp1 = [round(lip_u, 4), round(y_top, 4), round(s1, 4)]
        mesh.add_cylinder(p0, p1, radius=coping_r, segments=24, group_name=f"coping_{oid}_{coping_mat}")
        splines.append({"id": f"{oid}_coping", "type": "coping", "p0": sp0, "p1": sp1})


def add_bank(
    mesh: MeshBuilder,
    oid: str,
    axis: str,
    s_range: Tuple[float, float],
    toe_u: float,
    lip_u: float,
    back_u: float,
    y_bot: float,
    y_top: float,
    material: str = "birch_plywood",
    side_material: str = "raw_wood_side",
    knuckle_segs: int = 8,
) -> None:
    """Smooth angled skatepark bank with optional rolled top knuckle so BMX riders roll seamlessly onto decks."""
    sgn = 1.0 if lip_u > toe_u else -1.0
    poly: List[Tuple[float, float]] = [(toe_u, y_bot)]
    if knuckle_segs > 0 and abs(back_u - lip_u) > 0.30:
        # Smooth quadratic bezier roll-over knuckle around lip_u
        k = min(0.45, abs(lip_u - toe_u) * 0.18, abs(back_u - lip_u) * 0.45)
        u_pre = lip_u - sgn * k
        y_pre = y_bot + (y_top - y_bot) * (abs(u_pre - toe_u) / max(abs(lip_u - toe_u), 1e-6))
        u_post = lip_u + sgn * k
        for i in range(knuckle_segs + 1):
            t = i / knuckle_segs
            u = (1 - t) ** 2 * u_pre + 2 * (1 - t) * t * lip_u + t ** 2 * u_post
            y = (1 - t) ** 2 * y_pre + 2 * (1 - t) * t * y_top + t ** 2 * y_top
            poly.append((u, y))
        poly.append((back_u, y_top))
    else:
        poly.append((lip_u, y_top))
        if abs(back_u - lip_u) > 1e-3:
            poly.append((back_u, y_top))
    poly.append((back_u, y_bot))

    add_extruded_profile(
        mesh,
        poly,
        axis=axis,
        s0=min(s_range),
        s1=max(s_range),
        group_name=f"obst_{oid}_{material}",
        uv_scale=0.50,
        cap_ends=True,
        side_group=f"obst_{oid}_side_{side_material}",
    )


def add_steel_angle_edge(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    eid: str,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    radius: float = 0.022,
    mat: str = "coping_steel",
    spline_type: str = "ledge",
) -> None:
    mesh.add_cylinder(p0, p1, radius=radius, segments=24, group_name=f"coping_{eid}_{mat}")
    splines.append({
        "id": eid,
        "type": spline_type,
        "p0": [round(p0[0], 4), round(p0[1], 4), round(p0[2], 4)],
        "p1": [round(p1[0], 4), round(p1[1], 4), round(p1[2], 4)],
    })


# ==============================================================================
# 1. Historic Industrial Hall Architecture + Hero Props (ref01 .. ref10)
# ==============================================================================

def build_overhead_crane(mesh: MeshBuilder, cid: str, z_c: float, y_bot: float, y_top: float, trolley_x: float) -> None:
    """AAA Multi-Part Olive-Green ABUS 10000 kp Overhead Bridge Crane (ref01, ref08).

    Includes: twin flanged box girders w/ web stiffener ribs, bolted splice plates, end-truck carriages
    w/ flanged steel wheels, cantilevered maintenance catwalk w/ grated slats + tubular handrails + kickplate,
    blue electric winch hoist motor/trolley + hook block, and 2 vintage bell hanging lamps!
    """
    x_l, x_r = -7.66, 7.66
    gh = y_top - y_bot
    g_sep = 0.72  # half-spacing between twin girders (total span 1.44 m along Z)
    z_s = z_c - g_sep
    z_n = z_c + g_sep
    gw = 0.28  # girder web thickness

    # 1. Twin flanged olive-green steel box girders + web stiffener ribs
    for tag, zg in (("south", z_s), ("north", z_n)):
        # Main web box
        add_box_minmax(mesh, (x_l, x_r), (y_bot + 0.06, y_top - 0.06), (zg - gw * 0.5, zg + gw * 0.5),
                       f"scenery_crane_{cid}_{tag}_web_crane_olive_steel", uv_scale=0.5)
        # Wide top & bottom steel flanges
        add_box_minmax(mesh, (x_l, x_r), (y_bot, y_bot + 0.065), (zg - gw * 0.78, zg + gw * 0.78),
                       f"scenery_crane_{cid}_{tag}_bflange_crane_olive_steel", uv_scale=0.5)
        add_box_minmax(mesh, (x_l, x_r), (y_top - 0.065, y_top), (zg - gw * 0.78, zg + gw * 0.78),
                       f"scenery_crane_{cid}_{tag}_tflange_crane_olive_steel", uv_scale=0.5)
        # Trolley rail bar along top flange
        add_box_minmax(mesh, (x_l + 0.35, x_r - 0.35), (y_top, y_top + 0.05), (zg - 0.035, zg + 0.035),
                       f"scenery_crane_{cid}_{tag}_rail_dark_steel", uv_scale=0.8)
        # 11 external vertical web stiffener ribs along girder length
        for i in range(11):
            rx = x_l + 0.85 + (x_r - x_l - 1.70) * i / 10.0
            add_box_minmax(mesh, (rx - 0.025, rx + 0.025), (y_bot + 0.06, y_top - 0.06), (zg - gw * 0.74, zg + gw * 0.74),
                           f"scenery_crane_{cid}_{tag}_rib_{i:02d}_crane_olive_steel", uv_scale=0.8)

    # 2. Heavy End-Truck Carriages & Flanged Steel Crane Wheels at West & East ends
    for side, ex in (("west", x_l), ("east", x_r)):
        ex0 = ex - 0.16 if side == "west" else ex - 0.24
        ex1 = ex + 0.24 if side == "west" else ex + 0.16
        add_box_minmax(mesh, (ex0, ex1), (y_bot - 0.08, y_top - 0.10), (z_s - 0.55, z_n + 0.55),
                       f"scenery_crane_{cid}_truck_{side}_crane_olive_steel", uv_scale=0.6)
        # 2 flanged steel crane wheels resting on runway rail (Y = 4.92)
        for wz in (z_s - 0.28, z_n + 0.28):
            mesh.add_cylinder((ex0 - 0.04, y_bot - 0.11, wz), (ex1 + 0.04, y_bot - 0.11, wz),
                              radius=0.14, segments=24, group_name=f"scenery_crane_{cid}_wheel_{side}_dark_steel")

    # 3. Full-Span Perforated Steel Catwalk Walkway + Cantilever Outriggers + Handrails (ref01!)
    # Placed cleanly along the south (-Z) face of the crane just like ref01!
    cw_z0 = z_s - 0.92
    cw_z1 = z_s - 0.20
    cw_y = y_bot + 0.16
    # Slatted/grated industrial catwalk strips (6 longitudinal bars + cross ribs -> authentic open grating look!)
    for k in range(5):
        sz = cw_z0 + 0.05 + (cw_z1 - cw_z0 - 0.10) * k / 4.0
        add_box_minmax(mesh, (x_l + 0.3, x_r - 0.3), (cw_y, cw_y + 0.035), (sz - 0.045, sz + 0.045),
                       f"scenery_crane_{cid}_catwalk_slat_{k}_dark_steel", uv_scale=1.0)
    # Toe kickplate along outer edge
    add_box_minmax(mesh, (x_l + 0.3, x_r - 0.3), (cw_y, cw_y + 0.14), (cw_z0 - 0.025, cw_z0 + 0.015),
                   f"scenery_crane_{cid}_kickplate_crane_olive_steel", uv_scale=0.7)
    # 11 cantilevered steel brackets + tubular handrail stanchions
    rail_y_mid = cw_y + 0.52
    rail_y_top = cw_y + 0.96
    for i in range(11):
        bx = x_l + 0.45 + (x_r - x_l - 0.90) * i / 10.0
        # Horizontal outrigger beam
        add_box_minmax(mesh, (bx - 0.035, bx + 0.035), (cw_y - 0.08, cw_y), (cw_z0 - 0.02, z_s),
                       f"scenery_crane_{cid}_brack_{i:02d}_crane_olive_steel", uv_scale=0.8)
        # Diagonal knee brace under outrigger
        mesh.add_cylinder((bx, y_bot + 0.03, z_s - 0.12), (bx, cw_y - 0.05, cw_z0 + 0.08),
                          radius=0.024, segments=12, group_name=f"scenery_crane_{cid}_knee_{i:02d}_crane_olive_steel")
        # Vertical handrail post
        mesh.add_cylinder((bx, cw_y, cw_z0), (bx, rail_y_top, cw_z0),
                          radius=0.022, segments=16, group_name=f"scenery_crane_{cid}_post_{i:02d}_crane_olive_steel")
    # Continuous mid & top tubular safety rails
    mesh.add_cylinder((x_l + 0.45, rail_y_mid, cw_z0), (x_r - 0.45, rail_y_mid, cw_z0),
                      radius=0.022, segments=24, group_name=f"scenery_crane_{cid}_rail_mid_crane_olive_steel")
    mesh.add_cylinder((x_l + 0.45, rail_y_top, cw_z0), (x_r - 0.45, rail_y_top, cw_z0),
                      radius=0.026, segments=24, group_name=f"scenery_crane_{cid}_rail_top_crane_olive_steel")

    # 4. Blue Electric Hoist Trolley, Winch Drum & Tucked Hook Block riding on twin girders (ref01, ref08!)
    tx0, tx1 = trolley_x - 0.68, trolley_x + 0.68
    ty_base = y_top + 0.05
    # Steel trolley frame spanning between twin girders
    add_box_minmax(mesh, (tx0, tx1), (ty_base, ty_base + 0.14), (z_s - 0.12, z_n + 0.12),
                   f"scenery_crane_{cid}_trolley_frame_dark_steel", uv_scale=0.8)
    # 4 trolley wheels
    for wx in (tx0 + 0.16, tx1 - 0.16):
        for wz in (z_s, z_n):
            mesh.add_cylinder((wx, ty_base + 0.06, wz - 0.06), (wx, ty_base + 0.06, wz + 0.06),
                              radius=0.10, segments=24, group_name=f"scenery_crane_{cid}_twheel_dark_steel")
    # Cylindrical blue electric motor & cable drum (24-seg cylinders!)
    mesh.add_cylinder((tx0 + 0.15, ty_base + 0.36, z_c - 0.25), (tx1 - 0.15, ty_base + 0.36, z_c - 0.25),
                      radius=0.22, segments=24, group_name=f"scenery_crane_{cid}_winch_drum_heater_blue")
    mesh.add_cylinder((tx0 + 0.12, ty_base + 0.38, z_c + 0.28), (tx1 - 0.22, ty_base + 0.38, z_c + 0.28),
                      radius=0.18, segments=24, group_name=f"scenery_crane_{cid}_motor_heater_blue")
    # Electrical gearbox cabinet
    add_beveled_box(mesh, (tx1 - 0.32, tx1 + 0.04), (ty_base + 0.14, ty_base + 0.56), (z_c - 0.32, z_c + 0.32),
                    0.03, f"scenery_crane_{cid}_gearbox_heater_blue", uv_scale=0.8)
    # Forged hook sheave block tucked safely up beneath girders (Y = 4.68 m)
    mesh.add_cylinder((trolley_x - 0.06, y_top, z_c), (trolley_x - 0.06, y_bot - 0.22, z_c),
                      radius=0.014, segments=12, group_name=f"scenery_crane_{cid}_cable1_dark_steel")
    mesh.add_cylinder((trolley_x + 0.06, y_top, z_c), (trolley_x + 0.06, y_bot - 0.22, z_c),
                      radius=0.014, segments=12, group_name=f"scenery_crane_{cid}_cable2_dark_steel")
    add_beveled_box(mesh, (trolley_x - 0.14, trolley_x + 0.14), (y_bot - 0.36, y_bot - 0.12), (z_c - 0.09, z_c + 0.09),
                    0.03, f"scenery_crane_{cid}_hookblock_dark_steel", uv_scale=1.0)

    # 5. Two Vintage Industrial Bell Hanging Lamps on Girder Face (X = +-4.75 -> completely clear of ABUS / 10000 kp plates, exact ref08!)
    for li, lx in enumerate((-4.75, 4.75)):
        # Mount on +Z face (visible in ref08) AND -Z face (visible in ref01)
        lz = z_n + 0.32 if cid == "entrance_crane" else z_s - 0.32
        # Horizontal conduit bracket
        mesh.add_cylinder((lx, y_top - 0.15, z_n if cid == "entrance_crane" else z_s),
                          (lx, y_top - 0.15, lz), radius=0.020, segments=16,
                          group_name=f"scenery_crane_{cid}_lamp_arm_{li}_dark_steel")
        mesh.add_cylinder((lx, y_top - 0.15, lz), (lx, y_bot + 0.36, lz), radius=0.018, segments=16,
                          group_name=f"scenery_crane_{cid}_lamp_stem_{li}_dark_steel")
        # Tapered 24-segment industrial bell dome shade
        mesh.add_cylinder((lx, y_bot + 0.36, lz), (lx, y_bot + 0.16, lz), radius=0.08, radius_end=0.25, segments=24,
                          group_name=f"scenery_crane_{cid}_lamp_shade_{li}_roof_truss_steel")
        # Glowing emissive diffuser bulb inside shade
        mesh.add_cylinder((lx, y_bot + 0.20, lz), (lx, y_bot + 0.12, lz), radius=0.14, radius_end=0.10, segments=24,
                          group_name=f"scenery_crane_{cid}_lamp_bulb_{li}_emissive_lamp")


def _add_beam(
    mesh: MeshBuilder,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    w_thick: float,
    h_depth: float,
    group_name: str,
    uv_scale: float = 0.6,
) -> None:
    """Add a crisp rectangular structural steel beam between 3D points p0 and p1 (outward CCW faces)."""
    d = _sub(p1, p0)
    length = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
    if length < 1e-6:
        return
    e1 = (d[0] / length, d[1] / length, d[2] / length)
    ref = (0.0, 0.0, 1.0) if abs(e1[2]) < 0.92 else (0.0, 1.0, 0.0)
    e2 = _norm3(_cross(ref, e1))
    e3 = _norm3(_cross(e1, e2))
    hh = h_depth * 0.5
    hw = w_thick * 0.5

    def pt(base: Tuple[float, float, float], s2: float, s3: float) -> Tuple[float, float, float]:
        return (
            base[0] + s2 * e2[0] + s3 * e3[0],
            base[1] + s2 * e2[1] + s3 * e3[1],
            base[2] + s2 * e2[2] + s3 * e3[2],
        )

    a00, a10, a11, a01 = pt(p0, -hh, -hw), pt(p0, hh, -hw), pt(p0, hh, hw), pt(p0, -hh, hw)
    b00, b10, b11, b01 = pt(p1, -hh, -hw), pt(p1, hh, -hw), pt(p1, hh, hw), pt(p1, -hh, hw)

    st = mesh.begin_group(group_name)
    add_quad_pts(mesh, a10, a11, b11, b10, uv_scale)
    add_quad_pts(mesh, a01, a00, b00, b01, uv_scale)
    add_quad_pts(mesh, a11, a01, b01, b11, uv_scale)
    add_quad_pts(mesh, a00, a10, b10, b00, uv_scale)
    add_quad_pts(mesh, a00, a01, a11, a10, uv_scale)
    add_quad_pts(mesh, b00, b10, b11, b01, uv_scale)
    mesh.end_group(group_name, st)


def build_warren_roof_truss(
    mesh: MeshBuilder,
    tid: int,
    z: float,
    x0: float,
    x1: float,
    y_eave: float,
    y_ridge: float,
    sky_hw: float = 3.55,
) -> None:
    """Gusseted pitched Warren steel roof truss spanning full hall width (ref02, ref03, ref04, ref05)."""
    # Bottom horizontal tie chord (steel box/flange profile at y_eave)
    add_box_minmax(mesh, (x0, x1), (y_eave - 0.08, y_eave + 0.08), (z - 0.065, z + 0.065),
                   f"scenery_truss_{tid:02d}_bot_roof_truss_steel", uv_scale=0.6)
    # Subtle wider bottom flange plate for crisp structural silhouette from below
    add_box_minmax(mesh, (x0, x1), (y_eave - 0.095, y_eave - 0.065), (z - 0.095, z + 0.095),
                   f"scenery_truss_{tid:02d}_botfl_roof_truss_steel", uv_scale=0.6)

    def top_y(xv: float) -> float:
        return y_ridge - (abs(xv) / abs(x0)) * (y_ridge - y_eave)

    # Pitched structural steel top rafters (left slope x0..0, right slope 0..x1)
    _add_beam(mesh, (x0, y_eave + 0.04, z), (0.0, y_ridge - 0.04, z),
              w_thick=0.13, h_depth=0.16, group_name=f"scenery_truss_{tid:02d}_rafL_roof_truss_steel")
    _add_beam(mesh, (0.0, y_ridge - 0.04, z), (x1, y_eave + 0.04, z),
              w_thick=0.13, h_depth=0.16, group_name=f"scenery_truss_{tid:02d}_rafR_roof_truss_steel")

    # Vertical king-post at center + vertical skylight-curb posts at +-sky_hw + outer posts at +-5.75 (ref02-ref04)
    for px in (-5.75, -sky_hw, 0.0, sky_hw, 5.75):
        _add_beam(mesh, (px, y_eave, z), (px, top_y(px) - 0.04, z),
                  w_thick=0.085, h_depth=0.095, group_name=f"scenery_truss_{tid:02d}_vert_roof_truss_steel")

    # Alternating diagonal Warren web struts (rectangular steel angle members matching ref02-ref04)
    diags = [
        ((-7.60, y_eave), (-5.75, top_y(-5.75) - 0.04)),
        ((-5.75, y_eave), (-sky_hw, top_y(-sky_hw) - 0.04)),
        ((-sky_hw, top_y(-sky_hw) - 0.04), (-1.78, y_eave)),
        ((-1.78, y_eave), (0.0, y_ridge - 0.06)),
        ((7.60, y_eave), (5.75, top_y(5.75) - 0.04)),
        ((5.75, y_eave), (sky_hw, top_y(sky_hw) - 0.04)),
        ((sky_hw, top_y(sky_hw) - 0.04), (1.78, y_eave)),
        ((1.78, y_eave), (0.0, y_ridge - 0.06)),
    ]
    for (ax, ay), (bx, by) in diags:
        _add_beam(mesh, (ax, ay, z), (bx, by, z),
                  w_thick=0.075, h_depth=0.085, group_name=f"scenery_truss_{tid:02d}_diag_roof_truss_steel")

    # Riveted steel gusset plates at bottom & top Warren nodes
    for gx in (-5.75, -sky_hw, -1.78, 0.0, 1.78, sky_hw, 5.75):
        add_box_minmax(mesh, (gx - 0.16, gx + 0.16), (y_eave - 0.10, y_eave + 0.18), (z - 0.085, z + 0.085),
                       f"scenery_truss_{tid:02d}_gusset_bot_roof_truss_steel", uv_scale=0.8)
    for gx in (-5.75, -sky_hw, 0.0, sky_hw, 5.75):
        gy = top_y(gx)
        add_box_minmax(mesh, (gx - 0.16, gx + 0.16), (gy - 0.24, gy + 0.02), (z - 0.085, z + 0.085),
                       f"scenery_truss_{tid:02d}_gusset_top_roof_truss_steel", uv_scale=0.8)


def build_sofa(mesh: MeshBuilder, sid: str, x0: float, x1: float, z_back: float, y_base: float) -> None:
    """Multi-part beveled vintage bowl-corner sofa with rolled arms, backrest & seat cushions (ref01)."""
    z_front = z_back - 0.84
    # Wooden legs
    for lx in (x0 + 0.08, x1 - 0.08):
        for lz in (z_front + 0.08, z_back - 0.08):
            add_box_minmax(mesh, (lx - 0.03, lx + 0.03), (y_base, y_base + 0.12), (lz - 0.03, lz + 0.03),
                           f"scenery_sofa_{sid}_leg_raw_wood_side", uv_scale=1.0)
    # Lower frame apron
    add_beveled_box(mesh, (x0 + 0.02, x1 - 0.02), (y_base + 0.10, y_base + 0.30), (z_front + 0.02, z_back),
                    0.03, f"scenery_sofa_{sid}_frame_sofa_fabric", uv_scale=0.8)
    # Two plush beveled seat cushions
    xm = (x0 + x1) * 0.5
    add_beveled_box(mesh, (x0 + 0.18, xm - 0.015), (y_base + 0.28, y_base + 0.46), (z_front, z_back - 0.18),
                    0.045, f"scenery_sofa_{sid}_cushL_sofa_fabric", uv_scale=0.8)
    add_beveled_box(mesh, (xm + 0.015, x1 - 0.18), (y_base + 0.28, y_base + 0.46), (z_front, z_back - 0.18),
                    0.045, f"scenery_sofa_{sid}_cushR_sofa_fabric", uv_scale=0.8)
    # Plush backrest cushions
    add_beveled_box(mesh, (x0 + 0.14, xm - 0.015), (y_base + 0.34, y_base + 0.86), (z_back - 0.24, z_back),
                    0.05, f"scenery_sofa_{sid}_backL_sofa_fabric", uv_scale=0.8)
    add_beveled_box(mesh, (xm + 0.015, x1 - 0.14), (y_base + 0.34, y_base + 0.86), (z_back - 0.24, z_back),
                    0.05, f"scenery_sofa_{sid}_backR_sofa_fabric", uv_scale=0.8)
    # Rounded rolled armrests (24-seg cylinders + solid base)
    for tag, ax in (("armL", x0 + 0.09), ("armR", x1 - 0.09)):
        add_beveled_box(mesh, (ax - 0.09, ax + 0.09), (y_base + 0.14, y_base + 0.58), (z_front + 0.02, z_back),
                        0.03, f"scenery_sofa_{sid}_{tag}_sofa_fabric", uv_scale=0.8)
        mesh.add_cylinder((ax, y_base + 0.58, z_front + 0.03), (ax, y_base + 0.58, z_back - 0.01),
                          radius=0.095, segments=24, group_name=f"scenery_sofa_{sid}_{tag}roll_sofa_fabric")


def build_cinema_bench(mesh: MeshBuilder, bid: str, x_start: float, count: int, z_back: float, y_base: float) -> None:
    """Row of vintage blue folded cinema-seat benches in entrance bays (ref08 center!)."""
    seat_w = 0.52
    for i in range(count):
        sx = x_start + i * seat_w
        # Steel leg frame
        add_box_minmax(mesh, (sx + 0.02, sx + 0.06), (y_base, y_base + 0.52), (z_back + 0.08, z_back + 0.42),
                       f"scenery_cinema_{bid}_leg_{i}_dark_steel", uv_scale=1.0)
        # Beveled contoured blue backrest
        add_beveled_box(mesh, (sx + 0.05, sx + seat_w - 0.04), (y_base + 0.36, y_base + 0.92), (z_back + 0.04, z_back + 0.14),
                        0.025, f"scenery_cinema_{bid}_back_{i}_heater_blue", uv_scale=1.0)
        # Folded-up blue seat cushion
        add_beveled_box(mesh, (sx + 0.06, sx + seat_w - 0.05), (y_base + 0.38, y_base + 0.72), (z_back + 0.14, z_back + 0.28),
                        0.025, f"scenery_cinema_{bid}_seat_{i}_heater_blue", uv_scale=1.0)
    # Right-most end leg
    ex = x_start + count * seat_w
    add_box_minmax(mesh, (ex - 0.04, ex), (y_base, y_base + 0.52), (z_back + 0.08, z_back + 0.42),
                   f"scenery_cinema_{bid}_leg_end_dark_steel", uv_scale=1.0)


def build_hall_architecture(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    H = L["hall"]
    x0, x1 = float(H["x"][0]), float(H["x"][1])
    z0, z1 = float(H["z"][0]), float(H["z"][1])
    ye = float(H["eave_y"])
    yr = float(H["ridge_y"])
    ydado = float(H["dado_y"])
    ycr = float(H["crane_rail_y"])
    ydeck = float(H["bowl_deck_y"])
    wt = 0.40
    n_bays = int(H["num_bays"])
    bay_len = (z1 - z0) / n_bays  # 6.25 m per bay

    # 1. Main birch street hall floor slab (Z = -25..+12.2, Y = [-0.30, 0.0])
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (-0.30, 0.0), (z0 - wt, 12.25), "pad_hall_floor_birch_floor", uv_scale=0.38)
    # Concrete base under bowl & recessed entrance vestibule
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (-0.30, -0.02), (12.20, z1 + wt), "pad_bowl_subfloor_concrete_deck", uv_scale=0.35)

    # 2. WEST WALL (-X = -8.0): 8 bays w/ pilasters, ochre dado, paired Glasbausteine glass-block windows (ref01, ref02, ref08, ref09)
    # Continuous outer waterproof backing behind West wall (except at glass blocks where backlit emissive glass sits)
    add_box_minmax(mesh, (x0 - wt - 0.16, x0 - 0.22), (-0.30, ye + 0.40), (z0 - wt, z1 + wt), "hall_west_outer_plaster_wall_white", uv_scale=0.35)
    for b in range(n_bays):
        zb0 = z0 + b * bay_len
        zb1 = zb0 + bay_len
        # Structural pilaster at zb0 (projecting 0.34 m into hall)
        pz0, pz1 = zb0 - 0.26, zb0 + 0.26
        add_box_minmax(mesh, (x0 - 0.05, x0 + 0.34), (0.0, ydado), (pz0, pz1), f"hall_west_pil_lo_{b}_plaster_dado_ochre", uv_scale=0.45)
        add_box_minmax(mesh, (x0 - 0.05, x0 + 0.34), (ydado, ye), (pz0, pz1), f"hall_west_pil_hi_{b}_plaster_wall_white", uv_scale=0.40)
        # Beveled concrete crane-corbel bracket on pilaster at Y = 4.35..4.68
        add_beveled_box(mesh, (x0 + 0.30, x0 + 0.62), (ycr - 0.34, ycr - 0.02), (pz0 + 0.04, pz1 - 0.04),
                        0.05, f"hall_west_corbel_{b}_plaster_wall_white", uv_scale=0.6)

        if b < 6:
            # Bays 0..5 (Street hall, Z = -25..+12.5): ochre lower dado + PAIR of tall Glasbausteine glass-block windows!
            win_z0 = zb0 + 0.42
            win_z1 = zb1 - 0.42
            win_zm = (win_z0 + win_z1) * 0.5
            # Lower ochre dado wall (Y = 0..1.74)
            add_box_minmax(mesh, (x0 - 0.22, x0), (0.0, 1.74), (zb0, zb1), f"hall_west_dado_{b}_plaster_dado_ochre", uv_scale=0.42)
            # Beveled concrete window sill ledge (Y = 1.72..1.84)
            add_beveled_box(mesh, (x0 - 0.20, x0 + 0.14), (1.72, 1.84), (win_z0 - 0.08, win_z1 + 0.08),
                            0.025, f"hall_west_sill_{b}_concrete_deck", uv_scale=0.6)
            # Central plastered mullion pier between the 2 paired glass-block windows
            add_box_minmax(mesh, (x0 - 0.22, x0 + 0.06), (1.84, 4.42), (win_zm - 0.22, win_zm + 0.22),
                           f"hall_west_mullion_{b}_plaster_wall_white", uv_scale=0.45)
            # Narrow jamb cheeks next to pilasters
            add_box_minmax(mesh, (x0 - 0.22, x0 + 0.04), (1.84, 4.42), (zb0 + 0.26, win_z0),
                           f"hall_west_jambA_{b}_plaster_wall_white", uv_scale=0.45)
            add_box_minmax(mesh, (x0 - 0.22, x0 + 0.04), (1.84, 4.42), (win_z1, zb1 - 0.26),
                           f"hall_west_jambB_{b}_plaster_wall_white", uv_scale=0.45)
            # Twin luminous recessed Glasbausteine glass-block window panes (inset 0.16 m in recess!)
            for wi, (wa, wb) in enumerate(((win_z0, win_zm - 0.22), (win_zm + 0.22, win_z1))):
                add_box_minmax(mesh, (x0 - 0.22, x0 - 0.12), (1.84, 4.40), (wa, wb),
                               f"hall_west_glassblock_{b}_{wi}_glass_blocks", uv_scale=0.62)
            # Upper weathered plaster frieze above windows (Y = 4.40..ye) where West banners mount!
            add_box_minmax(mesh, (x0 - 0.22, x0), (4.40, ye + 0.15), (zb0, zb1), f"hall_west_upper_{b}_plaster_wall_white", uv_scale=0.38)
        elif b == 6:
            # Bay 6 (Bowl left doorway bay, Z = +12.5..+18.75, ref01 & ref07 left!):
            add_box_minmax(mesh, (x0 - 0.22, x0), (0.0, ydeck), (zb0, zb1), f"hall_west_bowl_base_{b}_plaster_dado_ochre", uv_scale=0.45)
            # Recessed grey industrial double sliding doorway + header
            add_box_minmax(mesh, (x0 - 0.22, x0 - 0.10), (ydeck, 4.42), (zb0 + 0.55, zb1 - 0.55),
                           "hall_west_bowl_door_concrete_deck", uv_scale=0.45)
            add_box_minmax(mesh, (x0 - 0.14, x0 - 0.06), (ydeck, 4.42), ((zb0 + zb1) * 0.5 - 0.05, (zb0 + zb1) * 0.5 + 0.05),
                           "scenery_west_door_seam_dark_steel", uv_scale=0.8)
            add_box_minmax(mesh, (x0 - 0.22, x0), (4.42, ye + 0.15), (zb0, zb1), f"hall_west_upper_{b}_plaster_wall_white", uv_scale=0.38)
            # Wooden safety railing in front of doorway (exact ref01 & ref07 far-left!)
            rx = x0 + 0.42
            for pi in range(6):
                rz = zb0 + 0.55 + (zb1 - zb0 - 1.10) * pi / 5.0
                add_box_minmax(mesh, (rx - 0.04, rx + 0.04), (ydeck, ydeck + 1.05), (rz - 0.04, rz + 0.04),
                               f"scenery_bowl_wrail_post_{pi}_raw_wood_side", uv_scale=0.8)
            for ry in (ydeck + 0.35, ydeck + 0.68, ydeck + 1.02):
                add_box_minmax(mesh, (rx - 0.05, rx + 0.05), (ry - 0.035, ry + 0.035), (zb0 + 0.50, zb1 - 0.50),
                               f"scenery_bowl_wrail_bar_{int(ry*100)}_raw_wood_side", uv_scale=0.6)
        else:
            # Bay 7 (Bowl far-left exposed terracotta brick patch + white upper plaster, ref01!):
            add_box_minmax(mesh, (x0 - 0.22, x0), (0.0, ydeck + 0.32), (zb0, zb1), f"hall_west_dado_{b}_plaster_dado_ochre", uv_scale=0.45)
            add_box_minmax(mesh, (x0 - 0.22, x0 + 0.03), (ydeck + 0.32, 4.42), (zb0 + 0.35, zb1 - 0.45),
                           "hall_west_bowl_brick_brick_patch", uv_scale=0.55)
            add_box_minmax(mesh, (x0 - 0.22, x0), (4.42, ye + 0.15), (zb0, zb1), f"hall_west_upper_{b}_plaster_wall_white", uv_scale=0.38)

    # Final pilaster at z1
    add_box_minmax(mesh, (x0 - 0.05, x0 + 0.34), (0.0, ydado), (z1 - 0.26, z1 + 0.05), "hall_west_pil_end_lo_plaster_dado_ochre", uv_scale=0.45)
    add_box_minmax(mesh, (x0 - 0.05, x0 + 0.34), (ydado, ye), (z1 - 0.26, z1 + 0.05), "hall_west_pil_end_hi_plaster_wall_white", uv_scale=0.40)

    # 3. EAST WALL (+X = +8.0): pilasters, ochre dado, distressed white plaster, spectator gallery, heating pipes, blue heaters (ref01, ref06, ref08, ref09)
    add_box_minmax(mesh, (x1, x1 + wt), (-0.30, ydado), (z0 - wt, z1 + wt), "hall_east_dado_plaster_dado_ochre", uv_scale=0.40)
    add_box_minmax(mesh, (x1, x1 + wt), (ydado, ye + 0.40), (z0 - wt, z1 + wt), "hall_east_upper_plaster_wall_white", uv_scale=0.36)
    for b in range(n_bays + 1):
        pz = z0 + b * bay_len
        pz0, pz1 = max(z0, pz - 0.26), min(z1, pz + 0.26)
        add_box_minmax(mesh, (x1 - 0.34, x1 + 0.05), (0.0, ydado), (pz0, pz1), f"hall_east_pil_lo_{b}_plaster_dado_ochre", uv_scale=0.45)
        add_box_minmax(mesh, (x1 - 0.34, x1 + 0.05), (ydado, ye), (pz0, pz1), f"hall_east_pil_hi_{b}_plaster_wall_white", uv_scale=0.40)
        add_beveled_box(mesh, (x1 - 0.62, x1 - 0.30), (ycr - 0.34, ycr - 0.02), (pz0 + 0.04, pz1 - 0.04),
                        0.05, f"hall_east_corbel_{b}_plaster_wall_white", uv_scale=0.6)

    # Continuous West & East Crane Runway I-Beam Girders (Y = 4.68..5.05) + steel top rail
    for side, gx0, gx1 in (("west", x0 + 0.22, x0 + 0.56), ("east", x1 - 0.56, x1 - 0.22)):
        gxm = (gx0 + gx1) * 0.5
        # Web
        add_box_minmax(mesh, (gxm - 0.06, gxm + 0.06), (ycr, ycr + 0.30), (z0, z1),
                       f"scenery_runway_{side}_web_crane_olive_steel", uv_scale=0.5)
        # Bottom & Top flanges
        add_box_minmax(mesh, (gx0, gx1), (ycr - 0.05, ycr + 0.02), (z0, z1),
                       f"scenery_runway_{side}_bf_crane_olive_steel", uv_scale=0.5)
        add_box_minmax(mesh, (gx0, gx1), (ycr + 0.28, ycr + 0.34), (z0, z1),
                       f"scenery_runway_{side}_tf_crane_olive_steel", uv_scale=0.5)
        # Steel crane rail bar
        add_box_minmax(mesh, (gxm - 0.035, gxm + 0.035), (ycr + 0.34, ycr + 0.39), (z0, z1),
                       f"scenery_runway_{side}_rail_dark_steel", uv_scale=0.8)

    # Elevated East Wooden Spectator Gallery Walkway (X = +6.85..+8.0, Z = -22.2..+11.8, Y = 1.18 m, ref03, ref06, ref08, ref09)
    wx0, wy = 6.85, 1.18
    add_box_minmax(mesh, (wx0, x1), (wy - 0.08, wy), (-22.2, 11.8), "obst_east_walkway_deck_raw_wood_side", uv_scale=0.5)
    # Recessed dark backer behind open wooden framing + exposed vertical timber shelf studs (iconic ref03 & ref09 right!)
    add_box_minmax(mesh, (wx0 + 0.28, x1), (0.0, wy - 0.08), (-22.2, 11.8), "obst_east_walkway_under_raw_wood_side", uv_scale=0.5)
    for k in range(23):
        sz = -21.8 + k * 1.50
        # Open under-deck timber shelf stud
        add_box_minmax(mesh, (wx0, wx0 + 0.28), (0.0, wy - 0.08), (sz - 0.045, sz + 0.045),
                       f"scenery_walkway_stud_{k:02d}_raw_wood_side", uv_scale=0.8)
        # Gallery railing vertical baluster post
        add_box_minmax(mesh, (wx0 + 0.02, wx0 + 0.10), (wy, wy + 0.96), (sz - 0.04, sz + 0.04),
                       f"scenery_walkway_post_{k:02d}_raw_wood_side", uv_scale=0.8)
    # Mid shelf ledger & double horizontal gallery guardrails
    add_box_minmax(mesh, (wx0, wx0 + 0.28), (0.58, 0.64), (-22.2, 11.8), "scenery_walkway_shelf_raw_wood_side", uv_scale=0.6)
    add_box_minmax(mesh, (wx0 + 0.01, wx0 + 0.11), (wy + 0.48, wy + 0.54), (-22.2, 11.8), "scenery_walkway_midrail_raw_wood_side", uv_scale=0.6)
    add_beveled_box(mesh, (wx0, wx0 + 0.13), (wy + 0.94, wy + 1.02), (-22.2, 11.8), 0.02, "scenery_walkway_toprail_raw_wood_side", uv_scale=0.6)

    # 3 Parallel Industrial Steel Heating Pipes along East Wall (ref01, ref06, ref09)
    for pi, py in enumerate((3.92, 4.16, 4.38)):
        mesh.add_cylinder((x1 - 0.42, py, z0 + 0.4), (x1 - 0.42, py, z1 - 0.4), radius=0.055, segments=24,
                          group_name=f"scenery_east_pipe_{pi}_dark_steel")
    # Vertical U-loop pipe feeder drops visible in ref06 & ref09 right!
    for li, lz in enumerate((-6.8, 3.6, 16.5)):
        mesh.add_cylinder((x1 - 0.42, 3.92, lz), (x1 - 0.42, 3.15, lz), radius=0.050, segments=20,
                          group_name=f"scenery_east_pipedrop_{li}_dark_steel")
        mesh.add_cylinder((x1 - 0.42, 3.15, lz), (x1 - 0.42, 3.15, lz + 0.45), radius=0.050, segments=20,
                          group_name=f"scenery_east_pipeloop_{li}_dark_steel")
        mesh.add_cylinder((x1 - 0.42, 3.15, lz + 0.45), (x1 - 0.42, 4.16, lz + 0.45), radius=0.050, segments=20,
                          group_name=f"scenery_east_piperise_{li}_dark_steel")
    # Pipe clamp brackets on pilasters
    for b in range(1, n_bays):
        pz = z0 + b * bay_len
        add_box_minmax(mesh, (x1 - 0.50, x1 - 0.30), (3.85, 4.46), (pz - 0.05, pz + 0.05),
                       f"scenery_pipe_clamp_{b}_dark_steel", uv_scale=0.9)

    # 4 Blue Vertical Industrial Wall Heaters along East Wall (ref06, ref08, ref09!)
    for hi, hz in enumerate((-18.2, 0.4, 5.2, 10.4)):
        add_beveled_box(mesh, (x1 - 0.58, x1 - 0.08), (2.25, 3.72), (hz - 0.42, hz + 0.42),
                        0.03, f"scenery_heater_{hi}_heater_blue", uv_scale=0.9)
        # Top exhaust duct & dark vent collar
        add_box_minmax(mesh, (x1 - 0.48, x1 - 0.14), (3.72, 4.05), (hz - 0.24, hz + 0.24),
                       f"scenery_heater_duct_{hi}_dark_steel", uv_scale=0.9)

    # Red Fire Extinguishers mounted on East Wall & Entrance Wall (ref06, ref08, ref09!)
    for fi, (fx, fy, fz) in enumerate(((x1 - 0.26, 2.05, -7.8), (x1 - 0.26, 2.05, -16.8), (-2.65, 1.55, z0 + 0.48))):
        mesh.add_cylinder((fx, fy, fz), (fx, fy + 0.56, fz), radius=0.09, segments=24,
                          group_name=f"scenery_extinguisher_{fi}_crimson_red")
        mesh.add_cylinder((fx, fy + 0.56, fz), (fx, fy + 0.66, fz), radius=0.035, segments=16,
                          group_name=f"scenery_extinguisher_top_{fi}_dark_steel")

    # Wooden Bowl-Side Bench along East Wall (ref01 right!)
    add_beveled_box(mesh, (x1 - 0.62, x1 - 0.02), (ydeck + 0.38, ydeck + 0.45), (14.2, 23.8),
                    0.02, "scenery_bowl_east_bench_raw_wood_side", uv_scale=0.6)
    for bz in (14.8, 17.5, 20.5, 23.2):
        add_box_minmax(mesh, (x1 - 0.56, x1 - 0.10), (ydeck, ydeck + 0.38), (bz - 0.05, bz + 0.05),
                       f"scenery_bowl_bench_leg_{int(bz)}_raw_wood_side", uv_scale=0.8)

    # 4. ENTRANCE END WALL (Z = -25.0, ref08, ref10)
    # Full gable back wall behind open doorway vestibule at Z = -26.8 so no sky leak
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (-0.30, yr + 0.20), (z0 - 2.2, z0 - 1.8), "hall_ent_vestibule_back_plaster_wall_white", uv_scale=0.35)
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (-0.30, 0.0), (z0 - 2.0, z0), "pad_ent_vestibule_floor_concrete_deck", uv_scale=0.45)
    # Main entrance wall left of doorway (X = -8.0..-5.6), right of doorway (X = -3.4..+8.0), and above doorway (Y = 2.75..yr)
    add_box_minmax(mesh, (x0 - wt, -5.60), (0.0, ydado), (z0 - wt, z0), "hall_ent_west_dado_plaster_dado_ochre", uv_scale=0.42)
    add_box_minmax(mesh, (x0 - wt, -5.60), (ydado, ye + 0.2), (z0 - wt, z0), "hall_ent_west_up_plaster_wall_white", uv_scale=0.38)
    add_box_minmax(mesh, (-3.40, x1 + wt), (0.0, ydado), (z0 - wt, z0), "hall_ent_main_dado_plaster_dado_ochre", uv_scale=0.42)
    add_box_minmax(mesh, (-3.40, x1 + wt), (ydado, ye + 0.2), (z0 - wt, z0), "hall_ent_main_up_plaster_wall_white", uv_scale=0.38)
    add_box_minmax(mesh, (-5.60, -3.40), (2.75, ye + 0.2), (z0 - wt, z0), "hall_ent_door_hdr_plaster_wall_white", uv_scale=0.38)
    # Entrance gable triangle (Y = ye..yr)
    add_extruded_profile(mesh, [(x0 - wt, ye), (x1 + wt, ye), (0.0, yr + 0.15)], axis="z", s0=z0 - wt, s1=z0,
                         group_name="hall_ent_gable_plaster_wall_white", uv_scale=0.35)
    # Recessed concrete structural columns forming the 2 iconic entrance bays (ref08!)
    for pi, (cx0, cx1) in enumerate(((-3.40, -2.55), (1.75, 2.45), (6.30, 7.20))):
        add_box_minmax(mesh, (cx0, cx1), (0.0, ydado), (z0, z0 + 0.95), f"hall_ent_col_lo_{pi}_plaster_dado_ochre", uv_scale=0.45)
        add_box_minmax(mesh, (cx0, cx1), (ydado, ye), (z0, z0 + 0.95), f"hall_ent_col_hi_{pi}_plaster_wall_white", uv_scale=0.40)
    # Horizontal concrete bay lintel beam across entrance bays (Y = 4.25..4.72)
    add_box_minmax(mesh, (-3.40, 7.20), (4.25, 4.72), (z0, z0 + 0.95), "hall_ent_lintel_plaster_wall_white", uv_scale=0.40)
    # Doorway steel frame + wooden stairs visible inside vestibule (ref08 right!)
    add_box_minmax(mesh, (-5.65, -5.52), (0.0, 2.78), (z0 - 0.12, z0 + 0.08), "scenery_ent_door_L_dark_steel", uv_scale=0.8)
    add_box_minmax(mesh, (-3.48, -3.35), (0.0, 2.78), (z0 - 0.12, z0 + 0.08), "scenery_ent_door_R_dark_steel", uv_scale=0.8)
    add_box_minmax(mesh, (-5.65, -3.35), (2.70, 2.82), (z0 - 0.12, z0 + 0.08), "scenery_ent_door_T_dark_steel", uv_scale=0.8)
    # Brick reveal edge beside doorway (ref08!)
    add_box_minmax(mesh, (-6.25, -5.65), (0.0, 2.65), (z0 - 0.02, z0 + 0.06), "scenery_ent_brick_patch_brick_patch", uv_scale=0.6)
    # Steel Gantry Access Staircase rising up-left above doorway w/ solid side stringer plates & handrail balusters (ref08!)
    str_xy = [(-3.25, 2.95), (-5.55, 5.05), (-5.55, 5.30), (-3.25, 3.20)]
    add_extruded_profile(mesh, str_xy, axis="z", s0=z0 + 0.80, s1=z0 + 0.88, group_name="scenery_gantry_strA_dark_steel", uv_scale=0.8)
    add_extruded_profile(mesh, str_xy, axis="z", s0=z0 + 0.20, s1=z0 + 0.28, group_name="scenery_gantry_strB_dark_steel", uv_scale=0.8)
    mesh.add_cylinder((-3.25, 3.98, z0 + 0.84), (-5.55, 6.04, z0 + 0.84), radius=0.028, segments=16, group_name="scenery_gantry_hr_dark_steel")
    for ti in range(9):
        t = (ti + 0.5) / 9.0
        tx = -3.25 + (-5.55 + 3.25) * t
        ty = 3.05 + (5.15 - 3.05) * t
        add_box_minmax(mesh, (tx - 0.14, tx + 0.14), (ty - 0.03, ty + 0.03), (z0 + 0.22, z0 + 0.86),
                       f"scenery_gantry_tread_{ti}_dark_steel", uv_scale=0.9)
        if ti % 2 == 0:
            mesh.add_cylinder((tx, ty + 0.02, z0 + 0.84), (tx, ty + 0.94, z0 + 0.84), radius=0.018, segments=12,
                              group_name=f"scenery_gantry_bal_{ti}_dark_steel")

    # Raised Entrance Spectator Deck (Y = 1.48 m) inside recessed entrance bays so cinema seats & Rauchen verboten! sit right above entrance quarter (ref08!)
    add_box_minmax(mesh, (-2.55, 6.30), (0.0, 1.48), (z0, z0 + 2.15), "obst_ent_bay_platform_concrete_deck", uv_scale=0.45)
    # Blue Folded Cinema-Seat Benches in recessed entrance bays (clearly visible above entrance quarter in ref08!)
    build_cinema_bench(mesh, "center_bay", -1.45, 4, z0 + 0.06, 1.48)
    build_cinema_bench(mesh, "east_bay", 3.25, 3, z0 + 0.06, 1.65)
    # Wooden Entrance Deck Barrier in front of East bay (where 'Rauchen verboten!' mounts cleanly above quarter lip, ref08 & ref10!)
    add_box_minmax(mesh, (1.65, 5.65), (1.48, 2.52), (z0 + 1.85, z0 + 2.04), "obst_ent_rauchen_wall_raw_wood_side", uv_scale=0.5)

    # 5. BOWL BACK WALL (Z = +25.0) + HISTORIC 52-BLOCK DENTIL CORNICE MOLDING (ref01, ref07, ref09)
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (-0.30, ydado + 0.08), (z1, z1 + wt), "hall_bowl_back_dado_plaster_dado_ochre", uv_scale=0.42)
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (ydado + 0.08, ye + 0.20), (z1, z1 + wt), "hall_bowl_back_up_plaster_wall_white", uv_scale=0.36)
    add_extruded_profile(mesh, [(x0 - wt, ye), (x1 + wt, ye), (0.0, yr + 0.15)], axis="z", s0=z1, s1=z1 + wt,
                         group_name="hall_bowl_gable_plaster_wall_white", uv_scale=0.35)
    # Historic Multi-Tiered Dentil Cornice Molding across entire 16 m Bowl Back Wall (ref01, ref07, ref09!)
    add_beveled_box(mesh, (x0, x1), (4.48, 4.62), (z1 - 0.14, z1), 0.03, "scenery_cornice_bed_dentil_plaster", uv_scale=0.6)
    add_beveled_box(mesh, (x0, x1), (4.76, 4.92), (z1 - 0.24, z1), 0.04, "scenery_cornice_mid_dentil_plaster", uv_scale=0.6)
    add_beveled_box(mesh, (x0, x1), (5.08, 5.28), (z1 - 0.34, z1), 0.05, "scenery_cornice_corona_dentil_plaster", uv_scale=0.6)
    for di in range(52):
        dx = x0 + 0.22 + (x1 - x0 - 0.44) * di / 51.0
        add_box_minmax(mesh, (dx - 0.075, dx + 0.075), (4.62, 4.78), (z1 - 0.22, z1),
                       f"scenery_cornice_dentil_{di:02d}_dentil_plaster", uv_scale=1.0)
        add_box_minmax(mesh, (dx - 0.06, dx + 0.06), (4.92, 5.08), (z1 - 0.28, z1),
                       f"scenery_cornice_dentilB_{di:02d}_dentil_plaster", uv_scale=1.0)
    # Arched blind doorway molding on back-left behind sofas (ref01!)
    add_box_minmax(mesh, (-6.2, -3.9), (ydeck, 3.85), (z1 - 0.06, z1), "scenery_bowl_arch_frame_dentil_plaster", uv_scale=0.6)
    # Two plush worn vintage sofas in far back-left bowl corner (ref01!)
    build_sofa(mesh, "left1", -7.25, -5.65, z1 - 0.12, ydeck)
    build_sofa(mesh, "left2", -5.50, -3.75, z1 - 0.12, ydeck)
    # Blue vertical utility cabinet left of tombstone (ref01 & ref07!)
    add_beveled_box(mesh, (-3.15, -2.55), (ydeck, ydeck + 1.48), (z1 - 0.52, z1 - 0.04),
                    0.03, "scenery_bowl_blue_cab_heater_blue", uv_scale=0.8)
    # Wooden bench right of tombstone along back wall (ref01 & ref07!)
    add_beveled_box(mesh, (1.15, 5.45), (ydeck + 0.38, ydeck + 0.45), (z1 - 0.56, z1 - 0.04),
                    0.02, "scenery_bowl_back_bench_raw_wood_side", uv_scale=0.6)

    # 6. EXPOSED PITCHED INDUSTRIAL ROOF, 9 WARREN TRUSSES, PURLINS & GLAZED CENTRAL RIDGE SKYLIGHT (ref02-ref05)
    sky_hw = 3.55  # skylight half-width (-3.55..+3.55)
    y_sky_base = yr - (sky_hw / abs(x0)) * (yr - ye)  # ~7.42 m

    def _roof_y(xv: float) -> float:
        return yr - (abs(xv) / abs(x0)) * (yr - ye)

    # Solid pitched weathered industrial side roof decks (leaving central ridge skylight open for natural daylight!)
    add_extruded_profile(
        mesh,
        [(x0 - wt, ye), (-sky_hw, y_sky_base), (-sky_hw, y_sky_base + 0.24), (x0 - wt, ye + 0.24)],
        axis="z", s0=z0 - wt, s1=z1 + wt, group_name="hall_roof_west_roof_truss_steel", uv_scale=0.35,
    )
    add_extruded_profile(
        mesh,
        [(sky_hw, y_sky_base), (x1 + wt, ye), (x1 + wt, ye + 0.24), (sky_hw, y_sky_base + 0.24)],
        axis="z", s0=z0 - wt, s1=z1 + wt, group_name="hall_roof_east_roof_truss_steel", uv_scale=0.35,
    )
    # Glazed central ridge skylight panels (ShadowCastingMode.Off in Unity so sun streams cleanly through!)
    add_extruded_profile(
        mesh,
        [(-sky_hw, y_sky_base), (0.0, yr), (0.0, yr + 0.08), (-sky_hw, y_sky_base + 0.08)],
        axis="z", s0=z0, s1=z1, group_name="hall_skylight_west_skylight_glass", uv_scale=0.45,
    )
    add_extruded_profile(
        mesh,
        [(0.0, yr), (sky_hw, y_sky_base), (sky_hw, y_sky_base + 0.08), (0.0, yr + 0.08)],
        axis="z", s0=z0, s1=z1, group_name="hall_skylight_east_skylight_glass", uv_scale=0.45,
    )
    # Ridge steel cap beam + skylight curb beams
    add_box_minmax(mesh, (-0.12, 0.12), (yr - 0.10, yr + 0.14), (z0, z1), "scenery_ridge_beam_dark_steel", uv_scale=0.6)
    for sx in (-sky_hw, sky_hw):
        add_box_minmax(mesh, (sx - 0.10, sx + 0.10), (y_sky_base - 0.16, y_sky_base + 0.16), (z0, z1),
                       f"scenery_skycurb_{int(sx+10)}_dark_steel", uv_scale=0.6)
    # Longitudinal steel roof purlins supporting the weathered pitched side ceiling panels (ref02-ref04)
    for pi, px in enumerate((-6.80, -5.75, -4.65, 4.65, 5.75, 6.80)):
        py = _roof_y(px)
        add_box_minmax(mesh, (px - 0.055, px + 0.055), (py - 0.14, py + 0.02), (z0, z1),
                       f"scenery_roof_purlin_{pi:02d}_roof_truss_steel", uv_scale=0.6)
    # Longitudinal skylight steel glazing purlins (2 rows per skylight slope, matching ref02-ref04!)
    for si, sx in enumerate((-2.36, -1.18, 1.18, 2.36)):
        sy = _roof_y(sx)
        add_box_minmax(mesh, (sx - 0.032, sx + 0.032), (sy - 0.065, sy + 0.015), (z0, z1),
                       f"scenery_sky_purlin_{si:02d}_dark_steel", uv_scale=0.8)
    # Transverse skylight steel glazing rafters/mullions (4 subdivisions per structural bay across hall length!)
    n_sky_mullions = n_bays * 4
    for mi in range(1, n_sky_mullions):
        if mi % 4 == 0:
            continue  # full Warren truss already occupies structural bay lines
        mz = z0 + (z1 - z0) * mi / n_sky_mullions
        _add_beam(mesh, (-sky_hw, y_sky_base - 0.02, mz), (0.0, yr - 0.02, mz),
                  w_thick=0.042, h_depth=0.065, group_name=f"scenery_sky_mullionL_{mi:02d}_dark_steel")
        _add_beam(mesh, (0.0, yr - 0.02, mz), (sky_hw, y_sky_base - 0.02, mz),
                  w_thick=0.042, h_depth=0.065, group_name=f"scenery_sky_mullionR_{mi:02d}_dark_steel")
    # 9 Full-Span Gusseted Warren Steel Roof Trusses (completely unobstructed, zero ceiling netting!)
    for b in range(n_bays + 1):
        tz = z0 + b * bay_len
        build_warren_roof_truss(mesh, b, tz, x0, x1, ye, yr, sky_hw=sky_hw)

    # 7. TWO ICONIC AAA MULTI-PART OLIVE-GREEN ABUS 10000 kp OVERHEAD BRIDGE CRANES (ref01 & ref08!)
    for cr in L.get("cranes", []):
        build_overhead_crane(
            mesh,
            cr["id"],
            float(cr["z_center"]),
            float(cr["bottom_y"]),
            float(cr["top_y"]),
            float(cr["trolley_x"]),
        )


# ==============================================================================
# 2. Rideable Skatepark Zones 1 - 4 (Street, Plaza, Transitions & Turnaround)
# ==============================================================================

def add_curved_corner_quarter(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    oid: str,
    cx: float,
    cz: float,
    r_lip: float,
    r_toe: float,
    ang0_deg: float,
    ang1_deg: float,
    h0: float,
    h1: float,
    corner_box: Tuple[float, float, float, float],
    n_arc: int = 24,
    n_prof: int = 24,
    mat: str = "birch_plywood",
) -> None:
    """Silky-smooth 24x24 concave 90-deg quarterpipe corner pocket + rear deck + curved steel coping."""
    run = r_lip - r_toe
    start = mesh.begin_group(f"obst_{oid}_{mat}")

    def surf_pt(ia: int, ip: int) -> Tuple[float, float, float]:
        ta = ia / n_arc
        ang = math.radians(ang0_deg + (ang1_deg - ang0_deg) * ta)
        h = h0 + (h1 - h0) * ta
        R = max(h * 1.02, (run * run + h * h) / (2.0 * h))
        th_max = math.acos(max(-1.0, min(1.0, (R - h) / R)))
        arc_run = R * math.sin(th_max)
        th = th_max * ip / n_prof
        r_loc = r_toe + (R * math.sin(th)) * (run / max(arc_run, 1e-6))
        y = R * (1.0 - math.cos(th))
        return (cx + r_loc * math.cos(ang), y, cz + r_loc * math.sin(ang))

    # Concave quarter surface
    for ia in range(n_arc):
        for ip in range(n_prof):
            p00 = surf_pt(ia, ip)
            p10 = surf_pt(ia + 1, ip)
            p11 = surf_pt(ia + 1, ip + 1)
            p01 = surf_pt(ia, ip + 1)
            # Check normal points upward (+Y)
            n = _cross(_sub(p10, p00), _sub(p11, p00))
            if n[1] >= 0.0:
                add_quad_pts(mesh, p00, p10, p11, p01, uv_scale=0.50)
            else:
                add_quad_pts(mesh, p00, p01, p11, p10, uv_scale=0.50)

    # Rear top deck connecting curved lip to corner anchor point (x_corner, z_corner)
    xc, zc = corner_box[0], corner_box[2]
    for ia in range(n_arc):
        pa = surf_pt(ia, n_prof)
        pb = surf_pt(ia + 1, n_prof)
        h_avg = 0.5 * (pa[1] + pb[1])
        pc = (xc, h_avg, zc)
        n = _cross(_sub(pb, pa), _sub(pc, pa))
        if n[1] >= 0.0:
            add_tri_pts(mesh, pa, pb, pc, uv_scale=0.50)
        else:
            add_tri_pts(mesh, pa, pc, pb, uv_scale=0.50)
    mesh.end_group(f"obst_{oid}_{mat}", start)

    # Curved steel coping + GrindSplines along arc
    r_pipe = 0.036
    cop_segs = 12
    for k in range(cop_segs):
        t0, t1 = k / cop_segs, (k + 1) / cop_segs
        a0 = math.radians(ang0_deg + (ang1_deg - ang0_deg) * t0)
        a1 = math.radians(ang0_deg + (ang1_deg - ang0_deg) * t1)
        y0 = h0 + (h1 - h0) * t0
        y1 = h0 + (h1 - h0) * t1
        p0 = (cx + r_lip * math.cos(a0), y0 - 0.01, cz + r_lip * math.sin(a0))
        p1 = (cx + r_lip * math.cos(a1), y1 - 0.01, cz + r_lip * math.sin(a1))
        mesh.add_cylinder(p0, p1, radius=r_pipe, segments=20, group_name=f"coping_{oid}_{k:02d}_coping_steel")
        splines.append({
            "id": f"{oid}_coping_{k:02d}",
            "type": "coping",
            "p0": [round(p0[0], 4), round(y0, 4), round(p0[2], 4)],
            "p1": [round(p1[0], 4), round(y1, 4), round(p1[2], 4)],
        })


def build_zone1_entrance(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    """Zone 1 (-Z = -25.0..-14.5): Full-width entrance quarter, West corner pocket & East roll-in hip (ref04, ref05, ref08)."""
    # 1. Full-width Birch Entrance Quarterpipe (X = -3.4..+3.6, lip at Z = -21.35, height 1.75 m)
    add_quarterpipe(
        mesh, splines, "z1_ent_quarter",
        axis="x", s_range=(-3.40, 3.60),
        toe_u=-19.00, lip_u=-21.35, back_u=-22.90,
        y_bot=0.0, y_top=1.75, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
    )

    # 2. Curved 90-deg West Corner Transition linking entrance quarter to West wall quarter (leaving doorway open at X=-5.6..-3.4, Z=-25..-22.8!)
    add_curved_corner_quarter(
        mesh, splines, "z1_west_corner",
        cx=-3.40, cz=-17.80, r_lip=3.80, r_toe=1.55,
        ang0_deg=270.0, ang1_deg=180.0,
        h0=1.75, h1=1.28,
        corner_box=(-7.95, -3.40, -21.60, -17.80),
        n_arc=24, n_prof=24, mat="birch_plywood",
    )
    # Small flat deck connecting West corner back to West wall (X=-7.95..-7.20, Z=-21.5..-17.8)
    add_box_minmax(mesh, (-7.95, -7.20), (0.0, 1.28), (-21.40, -17.80), "obst_z1_west_corner_deck_birch_plywood", uv_scale=0.50)

    # 3. East Entrance Roll-In Bank-to-Quarter Hip (ref04/ref05 bottom-right, ref08 left!)
    # Smooth bank rising from street floor at Z=-17.2 up to 1.48 m entrance deck beside entrance quarter
    add_bank(
        mesh, "z1_east_ent_bank",
        axis="x", s_range=(3.60, 6.85),
        toe_u=-17.20, lip_u=-21.35, back_u=-22.90,
        y_bot=0.0, y_top=1.48, material="birch_plywood", knuckle_segs=8,
    )
    # East Approach Quarter-Bank along X = +4.45..+6.85, Z = -17.2..-10.4 rising to 0.68 m East plaza (ref04, ref05, ref09 right!)
    add_quarterpipe(
        mesh, splines, "z1_east_approach_qtr",
        axis="z", s_range=(-17.20, -9.80),
        toe_u=4.45, lip_u=5.85, back_u=6.85,
        y_bot=0.0, y_top=0.68, n_seg=24,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=True, coping_r=0.028,
    )


def build_zone2_street_center(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    """Zone 2 (-14.5..-1.5): West quarter, cast-concrete hip-quarter, crimson 4-stair, black cross coffin,
    side kicker, East elevated birch plaza (0.68 m), grey curved wallride + rail, black down-ledge + 3-stair (ref04-ref09).
    """
    y_plaza = 0.68

    # 1. Long Sweeping West Wall Birch Quarterpipe (Z = -17.80..-1.80, height 1.28 m, past GROBB SHOP!)
    add_quarterpipe(
        mesh, splines, "z2_west_wall_qtr",
        axis="z", s_range=(-17.80, -1.80),
        toe_u=-5.45, lip_u=-7.20, back_u=-7.95,
        y_bot=0.0, y_top=1.28, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
    )

    # 2. Freestanding Smooth Cast-Concrete Hip-Quarter (X = -3.40..-1.05, Z = -10.20..-3.60, height 1.15 m, ref06, ref08, ref09!)
    # Main straight concrete quarterpipe facing -X (Z = -10.20..-4.80)
    add_quarterpipe(
        mesh, splines, "z2_concrete_qtr",
        axis="z", s_range=(-10.20, -4.80),
        toe_u=-3.35, lip_u=-1.65, back_u=-1.05,
        y_bot=0.0, y_top=1.15, n_seg=28,
        material="concrete_bowl", side_material="concrete_deck",
        add_coping=True, coping_mat="dark_steel", coping_r=0.040,
    )
    # Graceful tapered concrete hip nose at +Z end (Z = -4.80..-3.00) sweeping down cleanly to mid-hall floor (ref09!)
    n_taper = 16
    n_prof = 24
    start_hip = mesh.begin_group("obst_z2_concrete_hip_nose_concrete_bowl")

    def hip_pt(it: int, ip: int) -> Tuple[float, float, float]:
        t = it / n_taper
        z = -4.80 + 1.80 * t
        # Smooth S-curve taper of height from 1.15 m down to 0.02 m
        h = 1.15 * (0.5 + 0.5 * math.cos(t * math.pi))
        h = max(0.02, h)
        # Lip swings slightly Eastward (+X) around the hip nose
        lip_x = -1.65 + 0.55 * (t ** 1.4)
        toe_x = -3.35 + 1.85 * (t ** 1.2)
        run = max(0.08, lip_x - toe_x)
        R = max(h * 1.05, (run * run + h * h) / (2.0 * h))
        th_max = math.acos(max(-1.0, min(1.0, (R - h) / R)))
        arc_run = R * math.sin(th_max)
        th = th_max * ip / n_prof
        x = toe_x + (R * math.sin(th)) * (run / max(arc_run, 1e-6))
        y = R * (1.0 - math.cos(th))
        return (x, y, z)

    for it in range(n_taper):
        for ip in range(n_prof):
            p00 = hip_pt(it, ip)
            p10 = hip_pt(it + 1, ip)
            p11 = hip_pt(it + 1, ip + 1)
            p01 = hip_pt(it, ip + 1)
            n = _cross(_sub(p10, p00), _sub(p11, p00))
            if n[1] >= 0:
                add_quad_pts(mesh, p00, p10, p11, p01, uv_scale=0.50)
            else:
                add_quad_pts(mesh, p00, p01, p11, p10, uv_scale=0.50)
        # Back closing slope onto plaza/floor
        pa = hip_pt(it, n_prof)
        pb = hip_pt(it + 1, n_prof)
        pc = (-1.05, pb[1] * 0.55, pb[2])
        pd = (-1.05, pa[1] * 0.55, pa[2])
        add_quad_pts(mesh, pa, pd, pc, pb, uv_scale=0.50)
        add_quad_pts(mesh, pd, (-1.05, 0.0, pa[2]), (-1.05, 0.0, pb[2]), pc, uv_scale=0.50)
    mesh.end_group("obst_z2_concrete_hip_nose_concrete_bowl", start_hip)
    # Curved coping along top of hip nose
    for it in range(0, n_taper - 2, 2):
        pa = hip_pt(it, n_prof)
        pb = hip_pt(it + 2, n_prof)
        add_steel_angle_edge(mesh, splines, f"z2_concrete_hip_{it:02d}", pa, pb, radius=0.036, mat="dark_steel", spline_type="coping")

    # 3. 4-Stair Set with Iconic Crimson-Red Painted Risers & Birch Treads (X = -1.05..+1.55, Z = -10.20..-8.60, ref06, ref09!)
    sx0, sx1 = -1.05, 1.55
    n_steps = 4
    step_d = 0.40
    step_h = y_plaza / n_steps  # 0.17 m per step
    for st in range(n_steps):
        za = -10.20 + st * step_d
        zb = za + step_d
        yt = (st + 1) * step_h
        yb = st * step_h
        # Solid step body (birch tread)
        add_box_minmax(mesh, (sx0, sx1), (0.0, yt), (za + 0.015, zb), f"obst_z2_4stair_tread_{st}_birch_plywood", uv_scale=0.55)
        # Crimson-red painted vertical riser front panel (exact ref06 & ref09!)
        add_box_minmax(mesh, (sx0, sx1), (yb, yt - 0.018), (za, za + 0.022), f"obst_z2_4stair_riser_{st}_crimson_red", uv_scale=0.8)
        # Thin dark steel nosing trim on tread front edge
        add_box_minmax(mesh, (sx0, sx1), (yt - 0.022, yt + 0.002), (za - 0.005, za + 0.025), f"scenery_z2_4stair_nose_{st}_dark_steel", uv_scale=1.0)

    # 4. Iconic Hexagonal Black Coffin Manual Pad / Hubba w/ Bold White Cross (+) (ref04, ref06, ref08, ref09!)
    # Hexagonal coffin polygon in (X, Z): wide shoulders near Z=-9.35, tapered head at Z=-10.45, tapered foot at Z=-7.45
    y_cof_top = 0.96
    coffin_xz = [
        (1.76, -10.45),  # front-left (head)
        (2.94, -10.45),  # front-right (head)
        (3.16, -9.35),   # right shoulder
        (2.78, -7.45),   # back-right (foot)
        (1.92, -7.45),   # back-left (foot)
        (1.54, -9.35),   # left shoulder
    ]
    # Vertical matte-black sides of coffin (Y = 0.0..y_cof_top)
    c_side_start = mesh.begin_group("obst_z2_coffin_sides_coffin_black")
    nc = len(coffin_xz)
    for i in range(nc):
        ax, az = coffin_xz[i]
        bx, bz = coffin_xz[(i + 1) % nc]
        # Verify outward normal (away from coffin center (2.35, -9.0))
        mx, mz = 0.5 * (ax + bx), 0.5 * (az + bz)
        p0 = (ax, 0.0, az)
        p1 = (bx, 0.0, bz)
        p2 = (bx, y_cof_top, bz)
        p3 = (ax, y_cof_top, az)
        n = _cross(_sub(p1, p0), _sub(p2, p0))
        if n[0] * (mx - 2.35) + n[2] * (mz + 9.0) >= 0.0:
            add_quad_pts(mesh, p0, p1, p2, p3, uv_scale=0.65)
        else:
            add_quad_pts(mesh, p1, p0, p3, p2, uv_scale=0.65)
    mesh.end_group("obst_z2_coffin_sides_coffin_black", c_side_start)

    # Top lid of hexagonal coffin mapped to exact [0..1] UVs for decal_coffin_top.png (bold white cross +!)
    # Note: symmetrical cross along X is 100% invariant to OBJ X-mirroring!
    c_top_start = mesh.begin_group("obst_z2_coffin_top_coffin_top")
    min_cx, max_cx = 1.54, 3.16
    min_cz, max_cz = -10.45, -7.45
    tris_cof = _ear_clip_2d(coffin_xz)
    for i0, i1, i2 in tris_cof:
        pts3 = [(coffin_xz[k][0], y_cof_top, coffin_xz[k][1]) for k in (i0, i1, i2)]
        uvs3 = [((p[0] - min_cx) / (max_cx - min_cx), (p[2] - min_cz) / (max_cz - min_cz)) for p in pts3]
        n = _cross(_sub(pts3[1], pts3[0]), _sub(pts3[2], pts3[0]))
        order = (0, 1, 2) if n[1] >= 0 else (0, 2, 1)
        v_ids = [mesh.add_vertex(pts3[k], (0.0, 1.0, 0.0), uvs3[k]) for k in order]
        mesh.add_triangle(*v_ids)
    mesh.end_group("obst_z2_coffin_top_coffin_top", c_top_start)

    # Steel angle-iron grind coping around coffin perimeter + GrindSplines!
    for i in range(nc):
        ax, az = coffin_xz[i]
        bx, bz = coffin_xz[(i + 1) % nc]
        add_steel_angle_edge(mesh, splines, f"z2_coffin_edge_{i}", (ax, y_cof_top, az), (bx, y_cof_top, bz),
                             radius=0.022, mat="dark_steel", spline_type="ledge")

    # 5. Birch Side Kicker Bank right beside the coffin (X = +3.15..+5.10, Z = -12.80..-9.80, ref04, ref06, ref09!)
    add_bank(
        mesh, "z2_coffin_side_kicker",
        axis="x", s_range=(3.15, 5.10),
        toe_u=-12.80, lip_u=-9.80, back_u=-8.60,
        y_bot=0.0, y_top=y_plaza, material="birch_plywood", knuckle_segs=4,
    )
    # Low black curb cap between side kicker & East plaza (ref09 right of coffin!)
    add_beveled_box(mesh, (3.12, 5.15), (y_plaza, y_plaza + 0.14), (-9.85, -9.55), 0.015, "obst_z2_coffin_curb_coffin_black", uv_scale=0.7)
    add_steel_angle_edge(mesh, splines, "z2_coffin_curb_rail", (3.12, y_plaza + 0.14, -9.85), (5.15, y_plaza + 0.14, -9.85),
                         radius=0.020, mat="coping_steel", spline_type="ledge")

    # 6. Elevated East Birch Street Plaza (Y = 0.68 m, X = -1.05..+6.85, Z = -8.60..-2.40, ref06, ref09!)
    add_box_minmax(mesh, (-1.05, 6.85), (0.0, y_plaza), (-8.60, -2.60), "obst_z2_east_plaza_birch_plywood", uv_scale=0.45)
    # Extension behind East kicker / approach quarter so deck is 100% seamless
    add_box_minmax(mesh, (5.10, 6.85), (0.0, y_plaza), (-9.80, -8.60), "obst_z2_east_plaza_join_birch_plywood", uv_scale=0.45)

    # 7. East Plaza Long Flat Ledge along East Gallery (X = +5.70..+6.85, Z = -8.40..-4.30, height 0.38 m above plaza, ref09 far-right!)
    add_beveled_box(mesh, (5.70, 6.85), (y_plaza, y_plaza + 0.38), (-8.40, -4.30), 0.018, "obst_z2_east_ledge_coffin_black", uv_scale=0.6)
    add_steel_angle_edge(mesh, splines, "z2_east_ledge_edge", (5.70, y_plaza + 0.38, -8.40), (5.70, y_plaza + 0.38, -4.30),
                         radius=0.024, mat="coping_steel", spline_type="ledge")

    # 8. Iconic Sleek Matte-Grey Silhouette Curved Wallride + Angled Wall-Rail (0.18 m crisp panel matching ref06 & ref09!)
    wall_prof_zy = [
        (-3.60, 0.0),
        (1.25, 0.0),
        (1.25, 1.32),
        (0.65, 1.38),
        (0.20, 1.72),
        (-0.25, 2.08),
        (-0.90, 2.38),
        (-1.65, 2.52),
        (-2.35, 2.48),
        (-2.95, 2.24),
        (-3.40, 1.82),
        (-3.60, 1.38),
    ]
    add_extruded_profile(
        mesh, wall_prof_zy, axis="x", s0=6.58, s1=6.78,
        group_name="obst_z2_grey_wallride_wallride_grey", uv_scale=0.45, cap_ends=True,
    )
    # Subtle curved bottom quarter transition kick into the sleek grey wallride
    add_quarterpipe(
        mesh, splines, "z2_wallride_kick",
        axis="z", s_range=(-3.50, 1.15),
        toe_u=6.12, lip_u=6.58, back_u=6.66,
        y_bot=0.0, y_top=0.34, n_seg=18,
        material="wallride_grey", side_material="wallride_grey", add_coping=False,
    )
    # Angled Round Steel Wall-Rail mounted cleanly across face of grey wallride (ref06, ref09!)
    wr_p0 = (6.44, 1.48, -2.35)
    wr_p1 = (6.44, 0.94, -0.30)
    mesh.add_cylinder(wr_p0, wr_p1, radius=0.032, segments=24, group_name="rail_z2_wallride_rail_coping_steel")
    for tp in (0.14, 0.86):
        bp = (6.44, wr_p0[1] + (wr_p1[1] - wr_p0[1]) * tp, wr_p0[2] + (wr_p1[2] - wr_p0[2]) * tp)
        mesh.add_cylinder(bp, (6.60, bp[1], bp[2]), radius=0.022, segments=16, group_name="rail_z2_wallride_brack_dark_steel")
    splines.append({"id": "z2_wallride_rail", "type": "rail", "p0": [round(c, 4) for c in wr_p0], "p1": [round(c, 4) for c in wr_p1]})

    # 9. Black Down-Ledge Hubba + 3-Stair Drop from East Plaza (Z = -2.60..-1.40, ref06, ref09 right-center!)
    # 3-stair drop on East half (X = +3.50..+5.75)
    for st in range(3):
        za = -2.60 + st * 0.40
        zb = za + 0.40
        yt = y_plaza * (3 - st - 1) / 3.0 + (y_plaza / 3.0) * 0.0  # step heights: 0.453, 0.227, 0.0 -> build descending steps!
        step_top = y_plaza * (2 - st) / 3.0
        if step_top > 0.02:
            add_box_minmax(mesh, (3.50, 5.75), (0.0, step_top), (za, zb), f"obst_z2_3stair_tread_{st}_birch_plywood", uv_scale=0.55)
            add_box_minmax(mesh, (3.50, 5.75), (max(0.0, step_top - y_plaza / 3.0), step_top - 0.015), (zb - 0.02, zb),
                           f"obst_z2_3stair_riser_{st}_coffin_black", uv_scale=0.8)
    # Angled Black Painted Down-Ledge Hubba flanking West side of 3-stair (X = +3.02..+3.50, Z = -2.85..-1.25, ref06, ref09!)
    hub_prof_zy = [(-2.85, 0.0), (-1.25, 0.0), (-1.25, 0.38), (-2.85, y_plaza + 0.38)]
    add_extruded_profile(mesh, hub_prof_zy, axis="x", s0=3.02, s1=3.50, group_name="obst_z2_black_downledge_coffin_black", uv_scale=0.6)
    add_steel_angle_edge(mesh, splines, "z2_downledge_W", (3.02, y_plaza + 0.38, -2.85), (3.02, 0.38, -1.25),
                         radius=0.022, mat="coping_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z2_downledge_E", (3.50, y_plaza + 0.38, -2.85), (3.50, 0.38, -1.25),
                         radius=0.022, mat="coping_steel", spline_type="ledge")

    # 10. Wide Center Plaza Roll-Down Bank (X = -1.05..+3.02, Z = -2.60..+0.20, sloping smoothly down from 0.68 m to 0.0!)
    add_bank(
        mesh, "z2_plaza_rolldown_bank",
        axis="x", s_range=(-1.05, 3.02),
        toe_u=0.20, lip_u=-2.60, back_u=-3.10,
        y_bot=0.0, y_top=y_plaza, material="birch_plywood", knuckle_segs=8,
    )


def build_zone3_midhall_flow(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    """Zone 3 (-1.5..+7.5): Tall West quarter (2.28 m), birch flat ledge, A-frame curb rail,
    double-sided birch spine-hip, center BMX launch box / tabletop & East low ledge (ref02, ref06, ref09, ref10).
    """
    # 1. Tall West Birch Quarterpipe Extension (X = -7.95..-4.85, Z = -0.60..+5.40, height 2.28 m, ref03, ref09!)
    add_quarterpipe(
        mesh, splines, "z3_tall_west_qtr",
        axis="z", s_range=(-0.60, 5.40),
        toe_u=-4.85, lip_u=-7.22, back_u=-7.95,
        y_bot=0.0, y_top=2.28, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=True, coping_r=0.038,
    )

    # 2. West-Center Long Birch Flat Ledge / Angled-Nose Manual Box (X = -4.05..-3.10, Z = +0.50..+5.80, height 0.42 m, ref02, ref06, ref09!)
    ledge_zy = [(0.50, 0.0), (5.80, 0.0), (5.80, 0.42), (1.35, 0.42)]
    add_extruded_profile(mesh, ledge_zy, axis="x", s0=-4.05, s1=-3.10, group_name="obst_z3_west_ledge_birch_plywood",
                         side_group="obst_z3_west_ledge_side_raw_wood_side", uv_scale=0.55)
    add_steel_angle_edge(mesh, splines, "z3_west_ledge_W", (-4.05, 0.42, 1.35), (-4.05, 0.42, 5.80), radius=0.022, mat="coping_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z3_west_ledge_E", (-3.10, 0.42, 1.35), (-3.10, 0.42, 5.80), radius=0.022, mat="coping_steel", spline_type="ledge")

    # 3. Center-West A-Frame Birch Curb / Low Grind Rail (X = -2.05..-1.55, Z = +1.40..+5.60, ref02, ref06!)
    af_zy = [(1.40, 0.0), (5.60, 0.0), (5.60, 0.16), (4.20, 0.48), (2.80, 0.48), (1.40, 0.16)]
    add_extruded_profile(mesh, af_zy, axis="x", s0=-2.05, s1=-1.55, group_name="obst_z3_aframe_curb_birch_plywood",
                         side_group="obst_z3_aframe_curb_side_raw_wood_side", uv_scale=0.60)
    # Continuous round steel rail crowning the A-frame peak
    add_steel_angle_edge(mesh, splines, "z3_aframe_up", (-1.80, 0.18, 1.42), (-1.80, 0.50, 2.80), radius=0.028, mat="coping_steel", spline_type="rail")
    add_steel_angle_edge(mesh, splines, "z3_aframe_flat", (-1.80, 0.50, 2.80), (-1.80, 0.50, 4.20), radius=0.028, mat="coping_steel", spline_type="rail")
    add_steel_angle_edge(mesh, splines, "z3_aframe_dn", (-1.80, 0.50, 4.20), (-1.80, 0.18, 5.58), radius=0.028, mat="coping_steel", spline_type="rail")

    # 4. Double-Sided Birch Spine-Hip / Rolling Flow Transfer (X = +0.10..+3.70, Z = +0.85..+4.15, height 1.12 m, ref02, ref06, ref09!)
    add_quarterpipe(
        mesh, splines, "z3_spine_south",
        axis="x", s_range=(0.10, 3.70),
        toe_u=0.85, lip_u=2.35, back_u=2.50,
        y_bot=0.0, y_top=1.12, n_seg=24,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=True, coping_r=0.036,
    )
    add_quarterpipe(
        mesh, splines, "z3_spine_north",
        axis="x", s_range=(0.10, 3.70),
        toe_u=4.15, lip_u=2.65, back_u=2.50,
        y_bot=0.0, y_top=1.12, n_seg=24,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=False,
    )
    # Small elevated sub-box/manual cap on East peak of spine (iconic detail in ref06 & ref09!)
    add_beveled_box(mesh, (3.70, 4.55), (0.0, 1.38), (2.15, 2.85), 0.02, "obst_z3_spine_subbox_birch_plywood", uv_scale=0.55)
    add_steel_angle_edge(mesh, splines, "z3_spine_subbox_S", (3.70, 1.38, 2.15), (4.55, 1.38, 2.15), radius=0.024, mat="coping_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z3_spine_subbox_N", (3.70, 1.38, 2.85), (4.55, 1.38, 2.85), radius=0.024, mat="coping_steel", spline_type="ledge")

    # 5. Center-East BMX Launch Box / Tabletop Jump (X = +1.35..+3.85, Z = +4.65..+7.45, height 0.92 m, ref10 BMX scale!)
    add_quarterpipe(
        mesh, splines, "z3_bmx_box_launch",
        axis="x", s_range=(1.35, 3.85),
        toe_u=4.65, lip_u=5.85, back_u=6.45,
        y_bot=0.0, y_top=0.92, n_seg=24,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=False,
    )
    add_bank(
        mesh, "z3_bmx_box_landing",
        axis="x", s_range=(1.35, 3.85),
        toe_u=7.45, lip_u=6.45, back_u=6.40,
        y_bot=0.0, y_top=0.92, material="birch_plywood", knuckle_segs=6,
    )
    add_steel_angle_edge(mesh, splines, "z3_bmx_box_edgeW", (1.35, 0.92, 5.85), (1.35, 0.92, 6.45), radius=0.022, mat="coping_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z3_bmx_box_edgeE", (3.85, 0.92, 5.85), (3.85, 0.92, 6.45), radius=0.022, mat="coping_steel", spline_type="ledge")

    # 6. East Gallery Low Flat Ledge (X = +5.45..+6.65, Z = +2.40..+6.40, height 0.38 m, ref06 background right!)
    add_beveled_box(mesh, (5.45, 6.65), (0.0, 0.38), (2.40, 6.40), 0.018, "obst_z3_east_ledge_birch_plywood", uv_scale=0.55)
    add_steel_angle_edge(mesh, splines, "z3_east_ledge_edge", (5.45, 0.38, 2.40), (5.45, 0.38, 6.40), radius=0.024, mat="coping_steel", spline_type="ledge")


def build_zone4_rear_turnaround(mesh: MeshBuilder, splines: List[Dict[str, Any]], y_deck: float) -> None:
    """Zone 4 (+7.5..+12.2): Full-width 3-section rear turnaround birch ramp wall rising cleanly to 1.85 m bowl deck (ref02, ref06, ref09)."""
    # 1. West Rear Birch Quarterpipe (X = -7.95..-3.10, lip Z = +10.85, height 1.85 m)
    add_quarterpipe(
        mesh, splines, "z4_west_qtr",
        axis="x", s_range=(-7.95, -3.10),
        toe_u=8.35, lip_u=10.85, back_u=12.25,
        y_bot=0.0, y_top=y_deck, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=True, coping_r=0.038,
    )
    # 2. Central Wide Birch Roll-In Bank onto Bowl Deck (X = -3.10..+0.80, Z = +7.75..+12.25)
    add_bank(
        mesh, "z4_center_rollin",
        axis="x", s_range=(-3.10, 0.80),
        toe_u=7.75, lip_u=11.15, back_u=12.25,
        y_bot=0.0, y_top=y_deck, material="birch_plywood", knuckle_segs=10,
    )
    # 3. East-Center Rear Birch Quarterpipe w/ dark steel coping lip (X = +0.80..+4.65, ref06 & ref09 center-back!)
    add_quarterpipe(
        mesh, splines, "z4_east_qtr",
        axis="x", s_range=(0.80, 4.65),
        toe_u=8.35, lip_u=10.85, back_u=12.25,
        y_bot=0.0, y_top=y_deck, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=True, coping_mat="dark_steel", coping_r=0.042,
    )
    # 4. Far-East Rear Corner Bank wrapping cleanly to East gallery & bowl deck (X = +4.65..+6.85)
    add_bank(
        mesh, "z4_east_corner_bank",
        axis="x", s_range=(4.65, 6.85),
        toe_u=8.35, lip_u=11.10, back_u=12.25,
        y_bot=0.0, y_top=y_deck, material="birch_plywood", knuckle_segs=8,
    )
    # Solid deck bridge under East walkway transition to bowl deck (X = +6.85..+8.0, Z = +11.6..+12.3)
    add_box_minmax(mesh, (6.85, 8.00), (0.0, y_deck), (11.60, 12.25), "obst_z4_east_deck_bridge_concrete_deck", uv_scale=0.50)


# ==============================================================================
# 3. Zone 5: Sunken Cast-Concrete Indoor Multi-Pocket Pool Bowl + Tombstone
#    (1:1 photo-matched to ref01_bowl_crane_wide.jpg & ref07_concrete_bowl_notbombs.jpg!)
# ==============================================================================

def _catmull_rom_closed(ctrl: Sequence[Tuple[float, float]], samples_per_seg: int = 8) -> np.ndarray:
    """Evaluate a smooth C1 closed Catmull-Rom spline in 2D."""
    n = len(ctrl)
    out = []
    for i in range(n):
        p0 = ctrl[(i - 1) % n]
        p1 = ctrl[i]
        p2 = ctrl[(i + 1) % n]
        p3 = ctrl[(i + 2) % n]
        for k in range(samples_per_seg):
            t = k / samples_per_seg
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2.0 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
            )
            z = 0.5 * (
                (2.0 * p1[1])
                + (-p0[1] + p2[1]) * t
                + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3
            )
            out.append((x, z))
    return np.array(out, dtype=np.float64)


def _signed_distance_polygon(pts_grid: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Exact vectorized 2D signed distance to closed polygon `poly` (+inside bowl, -outside deck)."""
    # poly: (M, 2), pts_grid: (N, 2)
    M = len(poly)
    a = poly  # (M, 2)
    b = np.roll(poly, -1, axis=0)  # (M, 2)
    ab = b - a  # (M, 2)
    ab_len2 = np.sum(ab * ab, axis=1) + 1e-12  # (M,)

    N = len(pts_grid)
    min_d2 = np.full(N, 1e18, dtype=np.float64)
    inside = np.zeros(N, dtype=bool)

    # Process in chunks to keep RAM tiny & speed blazing fast (<0.15 s!)
    chunk = 4096
    for s0 in range(0, N, chunk):
        s1 = min(N, s0 + chunk)
        P = pts_grid[s0:s1]  # (C, 2)
        px = P[:, 0:1]  # (C, 1)
        pz = P[:, 1:2]  # (C, 1)

        # Ray-casting winding parity test for inside/outside
        ax, az = a[:, 0][None, :], a[:, 1][None, :]
        bx, bz = b[:, 0][None, :], b[:, 1][None, :]
        cond = (az > pz) != (bz > pz)
        x_int = ax + (pz - az) * (bx - ax) / np.where(np.abs(bz - az) > 1e-12, bz - az, 1e-12)
        crossings = np.sum(cond & (px < x_int), axis=1)
        inside[s0:s1] = (crossings % 2) == 1

        # Exact minimum squared distance to every polygon segment
        apx = px - ax
        apz = pz - az
        t = np.clip((apx * ab[:, 0][None, :] + apz * ab[:, 1][None, :]) / ab_len2[None, :], 0.0, 1.0)
        dx = apx - t * ab[:, 0][None, :]
        dz = apz - t * ab[:, 1][None, :]
        min_d2[s0:s1] = np.min(dx * dx + dz * dz, axis=1)

    d = np.sqrt(min_d2)
    return np.where(inside, d, -d)


def build_zone5_concrete_bowl(mesh: MeshBuilder, splines: List[Dict[str, Any]], y_deck: float) -> None:
    """Zone 5 (Z = +12.2..+25.0): Sunken hand-troweled concrete multi-pocket pool bowl + tombstone +
    protruding peninsula hip w/ checkered tile stripe + continuous 24-seg steel pool coping (ref01, ref07).
    """
    # Exact 1:1 Mr. Wilson multi-pocket bowl coping control polygon (clockwise looking from +Y):
    # Matches ref01_bowl_crane_wide.jpg & ref07_concrete_bowl_notbombs.jpg!
    bowl_ctrl = [
        (-6.20, 14.35),  # Front-left curve
        (-3.60, 13.30),  # Front-left lip
        (0.00, 13.05),   # Front center convex arc
        (3.60, 13.30),   # Front-right lip
        (6.15, 14.35),   # Front-right corner
        (6.48, 15.65),   # Front-right pocket outer wall
        (5.55, 16.55),   # Entry to peninsula hip front face
        (3.85, 16.70),   # Peninsula front face (checkered pool tiles live here!)
        (2.15, 16.82),   # Peninsula nose front edge
        (1.48, 17.42),   # Peninsula rounded tip (nose!)
        (1.68, 18.18),   # Peninsula nose back edge
        (2.75, 18.50),   # Peninsula back face
        (4.65, 18.75),   # Back-right pocket entry
        (5.95, 19.75),   # Back-right pocket outer curve
        (5.90, 21.45),   # Back-right corner pocket
        (4.55, 22.65),   # Back wall right of tombstone
        (2.45, 22.95),   # Back wall approaching tombstone
        (0.95, 23.05),   # Tombstone right shoulder pinch
        (-0.20, 23.35),  # Tombstone center base (recessed cleanly behind tombstone quarterpipe!)
        (-1.35, 23.05),  # Tombstone left shoulder pinch
        (-3.20, 23.05),  # Deep West pocket back wall
        (-5.25, 22.75),  # Deep West pocket back-left corner
        (-6.50, 21.25),  # Deep West pocket West wall
        (-6.70, 18.95),  # West pocket mid curve
        (-6.48, 16.45),  # West hip curve toward front
    ]
    lip_poly = _catmull_rom_closed(bowl_ctrl, samples_per_seg=8)  # 200 razor-smooth lip points!

    # High-resolution seamless unified bowl + deck surface mesh (224 x 180 -> ~7.1 cm cell pitch!)
    x_min, x_max = -7.95, 7.95
    z_min, z_max = 12.20, 24.95
    nx, nz = 224, 180
    xs = np.linspace(x_min, x_max, nx + 1)
    zs = np.linspace(z_min, z_max, nz + 1)
    XX, ZZ = np.meshgrid(xs, zs)  # (nz+1, nx+1)
    pts_flat = np.column_stack([XX.ravel(), ZZ.ravel()])

    sdf = _signed_distance_polygon(pts_flat, lip_poly).reshape(XX.shape)

    # Smooth waterfall floor depth: shallow front-right / back-right pockets (Y = 0.34 m -> 1.51 m deep),
    # gently sloping rounded waterfall down into deep West pocket (Y = 0.02..0.04 m -> 1.81..1.83 m deep) (ref01!)
    w_deep = (1.0 / (1.0 + np.exp((XX + 0.50) * 1.15))) * (1.0 / (1.0 + np.exp(-(ZZ - 16.50) * 1.00)))
    y_floor = 0.34 - 0.32 * w_deep

    # True concave circular BMX pool bowl transition inside bowl (sdf > 0):
    # depth-proportional transition radius r_tr = 1.12 * depth (~1.69 m shallow, ~2.04 m deep)
    # Endpoint check:
    #   u = 0 (q = 1, coping lip):    h_above_floor = 1.0 -> YY = y_deck, smooth ~79.5 deg concave lip
    #   u = 1 (q = 0, flatbottom):    h_above_floor = 0.0 -> YY = y_floor, dY/du = 0 (100% tangent to floor!)
    depth = y_deck - y_floor
    r_tr = 1.12 * depth
    u = np.clip(sdf / r_tr, 0.0, 1.0)
    q = 1.0 - u
    s = 0.98
    h_above_floor = (1.0 - np.sqrt(np.maximum(0.0, 1.0 - (q * s) ** 2))) / (1.0 - math.sqrt(1.0 - s ** 2))
    YY = np.where(sdf > 0.0, y_floor + depth * h_above_floor, y_deck)

    # Runtime mathematical assertions proving TRUE concave BMX pool bowl geometry (never inverted/convex!):
    ix_deep = int(np.argmin(np.abs(xs - (-3.5))))
    iz_deep = int(np.argmin(np.abs(zs - 19.5)))
    y_deep_val = float(YY[iz_deep, ix_deep])
    yf_deep_val = float(y_floor[iz_deep, ix_deep])
    assert y_deep_val < y_deck - 1.6, f"Deep bowl center (-3.5, 19.5) too high: YY={y_deep_val:.4f} (need < {y_deck - 1.6:.4f})"
    assert abs(y_deep_val - yf_deep_val) < 0.02, f"Deep bowl center not on flatbottom: YY={y_deep_val:.4f} vs y_floor={yf_deep_val:.4f}"

    ix_shal = int(np.argmin(np.abs(xs - 3.0)))
    iz_shal = int(np.argmin(np.abs(zs - 15.0)))
    y_shal_val = float(YY[iz_shal, ix_shal])
    yf_shal_val = float(y_floor[iz_shal, ix_shal])
    assert y_shal_val < y_deck - 1.4, f"Shallow pocket center (3.0, 15.0) too high: YY={y_shal_val:.4f} (need < {y_deck - 1.4:.4f})"
    assert abs(y_shal_val - yf_shal_val) < 0.04, f"Shallow pocket center not near flatbottom: YY={y_shal_val:.4f} vs y_floor={yf_shal_val:.4f}"

    mid_wall_mask = (sdf > 0.0) & (np.abs(u - 0.5) < 0.03)
    assert np.any(mid_wall_mask), "No mid-wall points found around u=0.5!"
    mid_wall_ratios = (YY[mid_wall_mask] - y_floor[mid_wall_mask]) / depth[mid_wall_mask]
    max_mid_ratio = float(np.max(mid_wall_ratios))
    assert max_mid_ratio < 0.35, f"Bowl wall not concave at u=0.5! max (YY-y_floor)/depth={max_mid_ratio:.4f} (need < 0.35)"

    outside_mask = sdf < -0.25
    assert np.any(outside_mask), "No outside deck points found for sdf < -0.25!"
    max_out_err = float(np.max(np.abs(YY[outside_mask] - y_deck)))
    assert max_out_err < 1e-4, f"Outside deck (sdf < -0.25) not flat at y_deck: max_err={max_out_err:.6f}"

    print(
        f"[Zone5 Bowl Assert OK] deep(-3.5,19.5): YY={y_deep_val:.3f}m (y_floor={yf_deep_val:.3f}m, depth={y_deck-y_deep_val:.3f}m, r_tr={float(r_tr[iz_deep, ix_deep]):.3f}m) | "
        f"shallow(3.0,15.0): YY={y_shal_val:.3f}m (y_floor={yf_shal_val:.3f}m, depth={y_deck-y_shal_val:.3f}m, r_tr={float(r_tr[iz_shal, ix_shal]):.3f}m) | "
        f"mid-wall(u~0.5) max ratio={max_mid_ratio:.4f} (<0.35 concave) | outside(sdf<-0.25) max_err={max_out_err:.6f}m"
    )

    # Far back-right raised concrete corner hip/bank on the deck (X > 4.75, Z > 21.85, smoothly C1-ramped outside coping, ref01 & ref07!)
    hip_t = np.clip((XX - 4.75) / 2.8, 0.0, 1.0) * np.clip((ZZ - 21.85) / 2.8, 0.0, 1.0)
    hip_smooth = hip_t * hip_t * (3.0 - 2.0 * hip_t)
    out_t = np.clip((-sdf - 0.06) / 0.55, 0.0, 1.0)
    out_ramp = out_t * out_t * (3.0 - 2.0 * out_t)
    YY = YY + 0.44 * hip_smooth * out_ramp

    # Compute smooth analytical/gradient normals from heightfield gradients (zero faceting!)
    dx_step = (x_max - x_min) / nx
    dz_step = (z_max - z_min) / nz
    dYdx = np.gradient(YY, dx_step, axis=1)
    dYdz = np.gradient(YY, dz_step, axis=0)
    NX = -dYdx
    NY = np.ones_like(YY)
    NZ = -dYdz
    nlen = np.sqrt(NX * NX + NY * NY + NZ * NZ) + 1e-12
    NX /= nlen
    NY /= nlen
    NZ /= nlen

    # Add unified vertices once, then emit triangles with contour-aligned adaptive diagonal splitting (zero curved-lip sawtooth!)
    v_grid = np.empty((nz + 1, nx + 1), dtype=np.int64)
    uv_s = 0.36
    for iz in range(nz + 1):
        for ix in range(nx + 1):
            x, y, z = float(XX[iz, ix]), float(YY[iz, ix]), float(ZZ[iz, ix])
            v_grid[iz, ix] = mesh.add_vertex(
                (x, y, z),
                (float(NX[iz, ix]), float(NY[iz, ix]), float(NZ[iz, ix])),
                (x * uv_s, z * uv_s),
            )

    bowl_tris: List[Tuple[int, int, int]] = []
    deck_tris: List[Tuple[int, int, int]] = []
    birch_front_tris: List[Tuple[int, int, int]] = []

    for iz in range(nz):
        for ix in range(nx):
            i00 = int(v_grid[iz, ix])
            i10 = int(v_grid[iz, ix + 1])
            i11 = int(v_grid[iz + 1, ix + 1])
            i01 = int(v_grid[iz + 1, ix])
            # Choose the diagonal with smaller height delta so triangles align smoothly along concave lip & wall contours!
            if abs(YY[iz, ix + 1] - YY[iz + 1, ix]) < abs(YY[iz, ix] - YY[iz + 1, ix + 1]):
                t1 = (i00, i01, i10)
                t2 = (i10, i01, i11)
            else:
                t1 = (i00, i01, i11)
                t2 = (i00, i11, i10)
            s_c = 0.25 * (sdf[iz, ix] + sdf[iz, ix + 1] + sdf[iz + 1, ix + 1] + sdf[iz + 1, ix])
            z_c = 0.25 * (ZZ[iz, ix] + ZZ[iz, ix + 1] + ZZ[iz + 1, ix + 1] + ZZ[iz + 1, ix])
            if z_c < 12.92 and s_c <= 0.0:
                birch_front_tris.append(t1)
                birch_front_tris.append(t2)
            else:
                bowl_tris.append(t1)
                bowl_tris.append(t2)

    for gname, tlist in (
        ("obst_z5_bowl_interior_concrete_bowl", bowl_tris),
        ("obst_z5_bowl_deck_concrete_deck", deck_tris),
        ("obst_z5_bowl_front_birch_birch_plywood", birch_front_tris),
    ):
        st = mesh.begin_group(gname)
        for a, b, c in tlist:
            mesh.add_triangle(a, b, c)
        mesh.end_group(gname, st)

    # 2. Central Back-Wall Concrete Tombstone Extension (X = -1.25..+0.85, rising smoothly from bowl floor to Y = 3.15 m, ref01 & ref07!)
    # Base y_bot = 0.04 m seats cleanly below bowl flatbottom so zero floor shelf protrudes; lip_u = 23.22 m blends smoothly out of bowl wall in matching concrete_bowl!
    add_quarterpipe(
        mesh, splines, "z5_bowl_tombstone",
        axis="x", s_range=(-1.25, 0.85),
        toe_u=21.22, lip_u=23.22, back_u=24.95,
        y_bot=0.04, y_top=3.15, n_seg=32,
        material="concrete_bowl", side_material="concrete_bowl",
        add_coping=True, coping_mat="coping_steel", coping_r=0.044,
    )
    # Curved concrete cheek transitions blending tombstone flanks smoothly onto the 1.85 m bowl deck!
    for side, sx0, sx1 in (("L", -1.65, -1.25), ("R", 0.85, 1.25)):
        add_bank(
            mesh, f"z5_tomb_cheek_{side}",
            axis="z", s_range=(23.00, 24.95),
            toe_u=sx0 if side == "L" else sx1,
            lip_u=sx1 if side == "L" else sx0,
            back_u=sx1 if side == "L" else sx0,
            y_bot=y_deck, y_top=2.32,
            material="concrete_bowl", side_material="concrete_bowl", knuckle_segs=4,
        )

    # 3. Continuous 24-Segment Round Steel Pool Coping seated flush right on the bowl lip (ref01!)
    M = len(lip_poly)
    r_pipe = 0.044
    for k in range(M):
        p0 = lip_poly[k]
        p1 = lip_poly[(k + 1) % M]
        mx, mz = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        # Skip the section directly behind/inside the tombstone extension (tombstone has its own elevated coping!)
        if -1.30 <= mx <= 0.90 and mz > 22.40:
            continue
        c0 = (float(p0[0]), y_deck - 0.008, float(p0[1]))
        c1 = (float(p1[0]), y_deck - 0.008, float(p1[1]))
        mesh.add_cylinder(c0, c1, radius=r_pipe, segments=24, group_name="coping_z5_bowl_pool_coping_steel")

    # Emit clean merged GrindSplines around the entire bowl coping (every 3 segments on 200-pt lip -> ~64 crisp grind splines!)
    step = 3
    for k in range(0, M, step):
        p0 = lip_poly[k]
        p1 = lip_poly[(k + step) % M]
        mx, mz = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        if -1.30 <= mx <= 0.90 and mz > 22.40:
            continue
        splines.append({
            "id": f"z5_bowl_coping_{k:03d}",
            "type": "coping",
            "p0": [round(float(p0[0]), 4), round(y_deck, 4), round(float(p0[1]), 4)],
            "p1": [round(float(p1[0]), 4), round(y_deck, 4), round(float(p1[1]), 4)],
        })

    # 4. Iconic 0.14 m Black-and-White Checkered Ceramic Pool Tile Stripe hugging the TRUE Concave Peninsula Wall (ref01!)
    def _sample_bowl_surface(qx: float, qz: float) -> Tuple[float, Tuple[float, float, float]]:
        fx = (qx - x_min) / dx_step
        fz = (qz - z_min) / dz_step
        ix = max(0, min(nx - 1, int(math.floor(fx))))
        iz = max(0, min(nz - 1, int(math.floor(fz))))
        tx = max(0.0, min(1.0, fx - ix))
        tz = max(0.0, min(1.0, fz - iz))
        w00 = (1.0 - tx) * (1.0 - tz)
        w10 = tx * (1.0 - tz)
        w01 = (1.0 - tx) * tz
        w11 = tx * tz
        yv = (
            w00 * YY[iz, ix] + w10 * YY[iz, ix + 1]
            + w01 * YY[iz + 1, ix] + w11 * YY[iz + 1, ix + 1]
        )
        nxv = (
            w00 * NX[iz, ix] + w10 * NX[iz, ix + 1]
            + w01 * NX[iz + 1, ix] + w11 * NX[iz + 1, ix + 1]
        )
        nyv = (
            w00 * NY[iz, ix] + w10 * NY[iz, ix + 1]
            + w01 * NY[iz + 1, ix] + w11 * NY[iz + 1, ix + 1]
        )
        nzv = (
            w00 * NZ[iz, ix] + w10 * NZ[iz, ix + 1]
            + w01 * NZ[iz + 1, ix] + w11 * NZ[iz + 1, ix + 1]
        )
        return float(yv), _norm3((float(nxv), float(nyv), float(nzv)))

    tile_lip_pts: List[Tuple[float, float, float, float]] = []
    for k in range(M):
        px, pz = float(lip_poly[k][0]), float(lip_poly[k][1])
        if 1.82 <= px <= 5.42 and 16.40 <= pz <= 17.12:
            p_prev = lip_poly[(k - 1) % M]
            p_next = lip_poly[(k + 1) % M]
            tx = float(p_next[0] - p_prev[0])
            tz = float(p_next[1] - p_prev[1])
            tl = math.hypot(tx, tz) + 1e-9
            # Inward 2D normal pointing into the front-right shallow pocket (verify N_in_z < 0!)
            inx, inz = -tz / tl, tx / tl
            if inz < -0.2:
                tile_lip_pts.append((px, pz, inx, inz))

    if len(tile_lip_pts) >= 2:
        # Sort left-to-right (increasing X) so tile U runs cleanly along the peninsula front face
        tile_lip_pts.sort(key=lambda pt: pt[0])
        n_vrows = 4
        y_tile_bot = y_deck - 0.192
        y_tile_top = y_deck - 0.052  # 0.140 m tall stripe tucked directly below round steel coping
        tile_relief = 0.012  # 12 mm flush ceramic tile relief along true 3D concave normal

        # Precompute curved grid of tile vertices hugging the exact triangulated bowl wall surface
        tile_rows: List[List[Tuple[float, float, float]]] = []
        for rv in range(n_vrows + 1):
            y_targ = y_tile_bot + (y_tile_top - y_tile_bot) * (rv / n_vrows)
            row_pts: List[Tuple[float, float, float]] = []
            for px, pz, inx, inz in tile_lip_pts:
                # Bisection along inward normal N_in to find exact distance d where bowl surface Y == y_targ
                d_lo, d_hi = 0.0, 0.45
                for _ in range(18):
                    d_mid = 0.5 * (d_lo + d_hi)
                    ym, _ = _sample_bowl_surface(px + d_mid * inx, pz + d_mid * inz)
                    if ym > y_targ:
                        d_lo = d_mid
                    else:
                        d_hi = d_mid
                d_sol = 0.5 * (d_lo + d_hi)
                sx, sz = px + d_sol * inx, pz + d_sol * inz
                sy, sn = _sample_bowl_surface(sx, sz)
                row_pts.append((sx + sn[0] * tile_relief, sy + sn[1] * tile_relief, sz + sn[2] * tile_relief))
            tile_rows.append(row_pts)

        t_start = mesh.begin_group("scenery_z5_peninsula_tiles_bowl_check_tile")
        u_acc = 0.0
        for i in range(len(tile_lip_pts) - 1):
            ax, az = tile_lip_pts[i][0], tile_lip_pts[i][1]
            bx, bz = tile_lip_pts[i + 1][0], tile_lip_pts[i + 1][1]
            seg = math.hypot(bx - ax, bz - az)
            u0 = u_acc * 1.25
            u1 = (u_acc + seg) * 1.25
            for rv in range(n_vrows):
                v0 = rv / n_vrows
                v1 = (rv + 1) / n_vrows
                p00 = tile_rows[rv][i]
                p10 = tile_rows[rv][i + 1]
                p11 = tile_rows[rv + 1][i + 1]
                p01 = tile_rows[rv + 1][i]
                # Quad (p10, p00, p01, p11) has outward normal facing -Z into the front-right bowl pocket!
                add_quad_pts(mesh, p10, p00, p01, p11, custom_uvs=[(u1, v0), (u0, v0), (u0, v1), (u1, v1)])
            u_acc += seg
        mesh.end_group("scenery_z5_peninsula_tiles_bowl_check_tile", t_start)

    # 5. Inlaid Circular Medallion on top of Peninsula Nose (distinct detail visible in ref01 & ref07!)
    mesh.add_cylinder((2.15, y_deck - 0.005, 17.62), (2.15, y_deck + 0.010, 17.62),
                      radius=0.36, segments=28, group_name="scenery_z5_peninsula_medallion_concrete_deck")


# ==============================================================================
# 4. Geometry Verification, Top-Down Blueprint & Export Pipeline
# ==============================================================================

def verify_mesh_and_splines(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    P = np.array(mesh.positions, dtype=np.float64)
    N = np.array(mesh.normals, dtype=np.float64)
    I_all = np.array(mesh.indices, dtype=np.int64)
    if np.any(np.isnan(P)) or np.any(np.isnan(N)):
        raise RuntimeError("NaN detected in generated mesh vertices or normals!")

    park_verts = [P[np.unique(I_all[s:s + c])] for nm, s, c in mesh.groups if nm.startswith(("obst_", "coping_", "rail_"))]
    V_park = np.vstack(park_verts)
    max_err = 0.0
    bad = []
    for sp in splines:
        p0, p1 = np.array(sp["p0"], float), np.array(sp["p1"], float)
        d0 = float(np.min(np.linalg.norm(V_park - p0, axis=1)))
        d1 = float(np.min(np.linalg.norm(V_park - p1, axis=1)))
        de = max(d0, d1)
        max_err = max(max_err, de)
        if de > 0.08:
            bad.append((sp["id"], round(de, 4)))
    if bad:
        raise RuntimeError(f"Grind splines >8cm from geometry: {bad[:10]}")
    print(f"[Verify] OK: {len(mesh.positions):,} verts, {len(mesh.indices)//3:,} tris, {len(mesh.groups)} groups, "
          f"{len(splines)} grind splines (max_err={max_err*100:.2f} cm)")


def render_blueprint(L: Dict[str, Any], splines: List[Dict[str, Any]], out_path: str) -> None:
    x0, x1 = L["hall"]["x"]
    z0, z1 = L["hall"]["z"]
    S = 24.0
    m = 2.0
    W = int((x1 - x0 + 2 * m) * S)
    H = int((z1 - z0 + 2 * m) * S) + 46
    img = Image.new("RGB", (W, H), (236, 232, 224))
    dr = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - x0 + m) * S, (z1 + m - z) * S + 46)

    dr.rectangle([to(x0, z1), to(x1, z0)], fill=(214, 198, 172), outline=(40, 36, 32), width=3)
    # Zone bands
    zone_cols = [(222, 206, 178), (212, 194, 166), (206, 188, 160), (196, 178, 152), (186, 190, 194)]
    for zi, zdef in enumerate(L["zones"]):
        za, zb = zdef["z_range"]
        dr.rectangle([to(x0, zb), to(x1, za)], fill=zone_cols[zi], outline=(140, 130, 118))
        lx, ly = to(x0 + 0.3, zb - 0.5)
        dr.text((lx, ly), zdef["name"][:36], fill=(45, 40, 36))

    # Draw all grind splines
    for sp in splines:
        col = (40, 90, 220) if sp["type"] == "rail" else ((195, 45, 35) if sp["type"] == "ledge" else (215, 110, 20))
        dr.line([to(sp["p0"][0], sp["p0"][2]), to(sp["p1"][0], sp["p1"][2])], fill=col, width=3)

    # Spawn point
    sp = L["spawn_point"]
    sx, sy = to(sp["x"], sp["z"])
    dr.ellipse([sx - 6, sy - 6, sx + 6, sy + 6], fill=(200, 24, 170))
    dr.text((sx + 8, sy - 6), "Spawn", fill=(140, 0, 110))
    dr.text((10, 12), "Mr. Wilson Skatehalle Kassel — 50m x 16m x 8.4m | Orange=Coping, Red=Ledge, Blue=Rail", fill=(20, 20, 20))
    img.save(out_path)
    print(f"[Blueprint] Saved -> {out_path}")


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)

    # Ensure textures exist (generate if missing)
    tex_dir = os.path.join(out, "textures")
    if not os.path.exists(os.path.join(tex_dir, "birch_plywood_albedo.png")):
        import generate_textures
        generate_textures.generate_all(tex_dir)

    mesh = MeshBuilder("MrWilsonSkatehalle")
    splines: List[Dict[str, Any]] = []
    y_deck = float(L["hall"]["bowl_deck_y"])

    print("[MrWilson] Building architectural shell, exposed Warren roof trusses, skylight & twin ABUS 10000 kp cranes...")
    build_hall_architecture(mesh, L)
    print("[MrWilson] Building Zone 1 (Entrance quarter, West corner, East roll-in)...")
    build_zone1_entrance(mesh, splines)
    print("[MrWilson] Building Zone 2 (West quarter, cast-concrete quarter, crimson 4-stair, black cross coffin, East plaza & wallride)...")
    build_zone2_street_center(mesh, splines)
    print("[MrWilson] Building Zone 3 (Tall West quarter, flat ledges, A-frame rail, spine-hip & BMX launch box)...")
    build_zone3_midhall_flow(mesh, splines)
    print("[MrWilson] Building Zone 4 (3-section rear turnaround rising to bowl deck)...")
    build_zone4_rear_turnaround(mesh, splines, y_deck)
    print("[MrWilson] Building Zone 5 (Sunken concrete multi-pocket bowl, tombstone, peninsula hip & pool coping)...")
    build_zone5_concrete_bowl(mesh, splines, y_deck)

    # Smooth welded normals on all curved obstacle transitions & coping (keeping sharp 90-deg edges crisp!)
    mesh.smooth_curved_normals(angle_deg=40.0, group_prefixes=("obst_", "coping_", "rail_"))
    verify_mesh_and_splines(mesh, splines)

    # Merge sub-groups by final material tag while preserving scenery_ vs obst_ vs coping_ vs rail_ collider prefixes
    # so Unity draw-call count stays ultra-lean (~38 draw calls -> 95+ PerformanceScore!)
    merged = _merge_groups_by_material_class(mesh)
    print(f"[MrWilson] Merged draw groups: {len(mesh.groups)} -> {len(merged.groups)} crisp material batches!")

    render_blueprint(L, splines, os.path.join(out, "mr_wilson_blueprint.png"))

    # Apply uniform map_scale (1.0) & mirror X on export so Unity's OBJ importer yields exact layout coordinates!
    export = merged.mirrored_x()
    obj_path = os.path.join(out, "mr_wilson_skatehalle.obj")
    export.export_obj(obj_path)
    print(f"[MrWilson] Exported OBJ: {obj_path} ({os.path.getsize(obj_path):,} bytes)")

    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "map_scale": float(L.get("map_scale", 1.0)),
                "spawn_point": L["spawn_point"],
                "zones": len(L["zones"]),
                "grind_splines": splines,
            },
            fh,
            indent=1,
        )
    print(f"[MrWilson] Exported grind_splines.json ({len(splines)} splines)")


def _merge_groups_by_material_class(mesh: MeshBuilder) -> MeshBuilder:
    """Group triangles by (collider_class, material_suffix) so Unity gets clean minimal draw calls & exact colliders."""
    KNOWN_MATS = [
        "plaster_wall_white", "plaster_dado_ochre", "birch_plywood", "birch_floor",
        "raw_wood_side", "concrete_bowl", "concrete_deck", "brick_patch",
        "glass_blocks", "skylight_glass", "crane_olive_steel",
        "roof_truss_steel", "coping_steel", "dark_steel", "coffin_black",
        "coffin_top", "crimson_red", "wallride_grey", "heater_blue",
        "bowl_check_tile", "sofa_fabric", "dentil_plaster", "emissive_lamp",
    ]

    buckets: Dict[str, List[int]] = {}
    for gname, start, count in mesh.groups:
        low = gname.lower()
        if low.startswith("scenery_"):
            prefix = "scenery"
        elif low.startswith("hall_"):
            prefix = "hall"
        elif low.startswith("pad_"):
            prefix = "pad"
        elif low.startswith("coping_"):
            prefix = "coping"
        elif low.startswith("rail_"):
            prefix = "rail"
        else:
            prefix = "obst"

        mat_key = "birch_plywood"
        for mk in KNOWN_MATS:
            if low.endswith("_" + mk) or (mk in low):
                mat_key = mk
                break
        bkey = f"{prefix}_{mat_key}"
        buckets.setdefault(bkey, []).extend(mesh.indices[start:start + count])

    out = MeshBuilder(mesh.name)
    out.positions = list(mesh.positions)
    out.normals = list(mesh.normals)
    out.uvs = list(mesh.uvs)
    for bkey in sorted(buckets.keys()):
        st = len(out.indices)
        out.indices.extend(buckets[bkey])
        out.groups.append((bkey, st, len(buckets[bkey])))
    return out


if __name__ == "__main__":
    main()
