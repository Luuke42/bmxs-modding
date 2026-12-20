"""AAA Film-Reference 3D Procedural Skatehall Generator for Mr. Wilson Skatehalle Kassel.

Rebuilt 1:1 to the official architectural CAD floorplan (user_ref11_cad_floorplan_32196.jpg),
authoritative street-plaza interior photo (user_ref12_interior_street_32195.jpg), and
all archival reference photographs (ref01..ref10):

  - Coordinate System (Unity & Layout Space, -X mirrored on OBJ export for Unity import):
      * -X = West Wall (solid wall, built-in clubhouse rooms, wooden mezzanine gallery, pipes, heaters, banners)
      * +X = East Wall (tall frosted industrial glass-block bay windows, wavy birch quarterpipe, tall narrow wallride)
      * +Z = North End (slanted back wall, NW corner staircase, NE double entrance doors w/ closed vestibule)
      * -Z = South End (sunken organic multi-lobe concrete bowl + circular central volcano + dentil cornice)
      * +Y = Up
  - Exact CAD Hall Dimensions (Indoor Framed Hall ONLY — ZERO outdoor area!):
      * Clear interior width: 20.80 m (X in [-10.40, +10.40], exact CAD 20.80 / 20.88 m)
      * Length: 60.00 m East wall (Z in [-31.00, +29.00]) to 64.00 m NW slanted corner (Z=+33.00), avg ~61.8 m
      * 9 structural bays (6.67 m pitch), 10 concrete pilasters per wall, eave Y=6.80 m, ridge Y=9.00 m
  - Strict User Rules Enforced:
      1. ZERO outdoor area (strictly inside thick black framed hall + shallow closed entry vestibule)
      2. EVERY triangle-marked CAD polygon built as a flat / smoothly knuckled BANK
      3. EVERY tick-marked CAD edge built as a smooth concave QUARTERPIPE / TRANSITION (>= 24-32 segs)
      4. ZERO spines anywhere inside the hall!
      5. ZERO green ceiling net: exposed dark industrial steel roof trusses/framing + 22 glowing LED high-bay panels
      6. REAL concave organic multi-lobe concrete bowl (dual West lobes, peninsula hip w/ checkered tiles,
         deep East pocket, smooth circular 4.10 m central volcano/mound bump, continuous 24-seg steel coping)
      7. Photo-matched Street Plaza (user_ref12): 0.85 m deck, 5-stair set, sloped steel down-rail, low left kerb,
         long kinked sloped birch down-hubba ledge, sweeping left quarterpipe, West mezzanine & clubhouse rooms
         (Lager ~53 m², Treppenhaus ~10 m², WC 2.5 m², Jugendraum ~105 m², Shop ~12 m², Theke ~15 m², Bühne ~12 m²),
         wavy East-wall quarterpipe + signature 4.48 m tall narrow vertical wooden wallride between tall bay windows!

Exports X-mirrored OBJ so Unity's OBJ X-negation restores exact layout coordinates,
plus grind_splines.json and a CAD-comparable top-down verification blueprint PNG.
"""
from __future__ import annotations

import json
import math
import os
import sys
from typing import Any, Callable, Dict, List, Sequence, Tuple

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
    uvs = custom_uvs if custom_uvs is not None else [_plan_uv(p, n, uv_scale) for p in pts]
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
    add_quad_pts(mesh, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_scale)
    add_quad_pts(mesh, (x0, y0, z1), (x1, y0, z1), (x1, yb, z1), (x0, yb, z1), uv_scale)
    add_quad_pts(mesh, (x1, y0, z0), (x0, y0, z0), (x0, yb, z0), (x1, yb, z0), uv_scale)
    add_quad_pts(mesh, (x1, y0, z1), (x1, y0, z0), (x1, yb, z0), (x1, yb, z1), uv_scale)
    add_quad_pts(mesh, (x0, y0, z0), (x0, y0, z1), (x0, yb, z1), (x0, yb, z0), uv_scale)
    add_quad_pts(mesh, (x0, yb, z1), (x1, yb, z1), (x1 - b, y1, z1 - b), (x0 + b, y1, z1 - b), uv_scale)
    add_quad_pts(mesh, (x1, yb, z0), (x0, yb, z0), (x0 + b, y1, z0 + b), (x1 - b, y1, z0 + b), uv_scale)
    add_quad_pts(mesh, (x1, yb, z1), (x1, yb, z0), (x1 - b, y1, z0 + b), (x1 - b, y1, z1 - b), uv_scale)
    add_quad_pts(mesh, (x0, yb, z0), (x0, yb, z1), (x0 + b, y1, z1 - b), (x0 + b, y1, z0 + b), uv_scale)
    add_quad_pts(mesh, (x0 + b, y1, z1 - b), (x1 - b, y1, z1 - b), (x1 - b, y1, z0 + b), (x0 + b, y1, z0 + b), uv_scale)
    mesh.end_group(group_name, start)


def _point_in_tri_2d(p, a, b, c) -> bool:
    def sign(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = sign(p, a, b), sign(p, b, c), sign(p, c, a)
    has_neg = (d1 < -1e-9) or (d2 < -1e-9) or (d3 < -1e-9)
    has_pos = (d1 > 1e-9) or (d2 > 1e-9) or (d3 > 1e-9)
    return not (has_neg and has_pos)


def _ear_clip_2d(pts: Sequence[Tuple[float, float]]) -> List[Tuple[int, int, int]]:
    """Robust ear-clipping triangulation for simple CCW 2D polygons."""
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


def _ensure_ccw_2d(pts: Sequence[Tuple[float, float]]) -> List[Tuple[float, float]]:
    out = list(pts)
    area2 = 0.0
    n = len(out)
    for i in range(n):
        x_a, y_a = out[i]
        x_b, y_b = out[(i + 1) % n]
        area2 += x_a * y_b - x_b * y_a
    if area2 < 0.0:
        out.reverse()
    return out


def add_extruded_profile(
    mesh: MeshBuilder,
    pts_2d: Sequence[Tuple[float, float]],
    axis: str,
    s0: float,
    s1: float,
    group_name: str,
    uv_scale: float = 0.5,
    cap_ends: bool = True,
    side_group: str | None = None,
) -> None:
    """Extrude a closed 2D polygon cleanly along `axis` ('x' or 'z') from s0 to s1."""
    pts = _ensure_ccw_2d(pts_2d)
    if s1 < s0:
        s0, s1 = s1, s0

    def to3(u: float, y: float, s: float) -> Tuple[float, float, float]:
        return (s, y, u) if axis == "x" else (u, y, s)

    start = mesh.begin_group(group_name)
    n = len(pts)
    arc_len = 0.0
    for i in range(n):
        u0, y0 = pts[i]
        u1, y1 = pts[(i + 1) % n]
        seg = math.hypot(u1 - u0, y1 - y0)
        if seg < 1e-6:
            continue
        a0, a1 = to3(u0, y0, s0), to3(u1, y1, s0)
        b1, b0 = to3(u1, y1, s1), to3(u0, y0, s1)
        uv0, uv1 = arc_len * uv_scale, (arc_len + seg) * uv_scale
        sv0, sv1 = s0 * uv_scale, s1 * uv_scale
        if axis == "z":
            add_quad_pts(mesh, a0, a1, b1, b0, custom_uvs=[(uv0, sv0), (uv1, sv0), (uv1, sv1), (uv0, sv1)])
        else:
            add_quad_pts(mesh, a0, b0, b1, a1, custom_uvs=[(sv0, uv0), (sv1, uv0), (sv1, uv1), (sv0, uv1)])
        arc_len += seg
    mesh.end_group(group_name, start)

    if cap_ends:
        tris_2d = _ear_clip_2d(pts)
        cg = side_group or group_name
        c_start = mesh.begin_group(cg)
        for i0, i1, i2 in tris_2d:
            p_s0 = [to3(pts[k][0], pts[k][1], s0) for k in (i0, i1, i2)]
            p_s1 = [to3(pts[k][0], pts[k][1], s1) for k in (i0, i1, i2)]
            n0 = _cross(_sub(p_s0[1], p_s0[0]), _sub(p_s0[2], p_s0[0]))
            dot0 = n0[0] if axis == "x" else n0[2]
            if dot0 < 0.0:
                add_tri_pts(mesh, p_s0[0], p_s0[1], p_s0[2], uv_scale)
                add_tri_pts(mesh, p_s1[0], p_s1[2], p_s1[1], uv_scale)
            else:
                add_tri_pts(mesh, p_s0[0], p_s0[2], p_s0[1], uv_scale)
                add_tri_pts(mesh, p_s1[0], p_s1[1], p_s1[2], uv_scale)
        mesh.end_group(cg, c_start)


def add_polygon_prism(
    mesh: MeshBuilder,
    poly_xz: Sequence[Tuple[float, float]],
    y_top_fn: Callable[[float, float], float],
    y_bot: float,
    top_group: str,
    side_group: str | None = None,
    uv_scale: float = 0.50,
    blueprint_polys: List[Tuple[str, List[Tuple[float, float]]]] | None = None,
    bp_tag: str | None = None,
) -> None:
    """Build a watertight 3D prism over ANY simple 2D (X,Z) polygon with variable top height y_top_fn(x,z).

    Guarantees upward (+Y) top normals and outward horizontal side normals regardless of input winding.
    """
    pts = _ensure_ccw_2d(poly_xz)
    if blueprint_polys is not None and bp_tag:
        blueprint_polys.append((bp_tag, list(pts)))
    n = len(pts)
    top_pts = [(x, float(y_top_fn(x, z)), z) for (x, z) in pts]
    bot_pts = [(x, y_bot, z) for (x, z) in pts]
    tris = _ear_clip_2d(pts)

    # Top surface (guaranteed +Y normal)
    st = mesh.begin_group(top_group)
    for i0, i1, i2 in tris:
        a, b, c = top_pts[i0], top_pts[i1], top_pts[i2]
        nrm = _cross(_sub(b, a), _sub(c, a))
        if nrm[1] >= 0.0:
            add_tri_pts(mesh, a, b, c, uv_scale)
        else:
            add_tri_pts(mesh, a, c, b, uv_scale)
    mesh.end_group(top_group, st)

    # Bottom cap + outward vertical skirts
    sg = side_group or top_group
    st_s = mesh.begin_group(sg)
    for i0, i1, i2 in tris:
        a, b, c = bot_pts[i0], bot_pts[i1], bot_pts[i2]
        nrm = _cross(_sub(b, a), _sub(c, a))
        if nrm[1] <= 0.0:
            add_tri_pts(mesh, a, b, c, uv_scale)
        else:
            add_tri_pts(mesh, a, c, b, uv_scale)

    # For CCW polygon in (X,Z), edge i->j has (dx, dz); outward 2D normal in (X,Z) is (+dz, -dx).
    # Verify via dot product with quad cross normal!
    for i in range(n):
        j = (i + 1) % n
        b0, b1 = bot_pts[i], bot_pts[j]
        t1, t0 = top_pts[j], top_pts[i]
        if max(t0[1] - b0[1], t1[1] - b1[1]) < 1e-4:
            continue
        dx, dz = pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]
        out_x, out_z = dz, -dx
        # Check triangle (b0, b1, t1) normal dot outward
        cand_n = _cross(_sub(b1, b0), _sub(t1, b0))
        if cand_n[0] * out_x + cand_n[2] * out_z >= 0.0:
            add_quad_pts(mesh, b0, b1, t1, t0, uv_scale)
        else:
            add_quad_pts(mesh, b1, b0, t0, t1, uv_scale)
    mesh.end_group(sg, st_s)


def add_sloped_wall_segment(
    mesh: MeshBuilder,
    p0_xz: Tuple[float, float],
    p1_xz: Tuple[float, float],
    thick: float,
    y_bot: float,
    y_top_fn: Callable[[float, float], float],
    group_name: str,
    uv_scale: float = 0.40,
) -> None:
    """Thick vertical wall between p0_xz and p1_xz extruded outward by `thick` to the left/outside of p0->p1."""
    dx, dz = p1_xz[0] - p0_xz[0], p1_xz[1] - p0_xz[1]
    l = math.hypot(dx, dz)
    if l < 1e-5:
        return
    # Outward normal (to the right of p0->p1 if CCW hall boundary)
    nx, nz = -dz / l, dx / l
    poly = [
        p0_xz,
        p1_xz,
        (p1_xz[0] + nx * thick, p1_xz[1] + nz * thick),
        (p0_xz[0] + nx * thick, p0_xz[1] + nz * thick),
    ]
    add_polygon_prism(mesh, poly, y_top_fn, y_bot, group_name, group_name, uv_scale=uv_scale)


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
    bp_qtrs: List[Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float], Tuple[float, float]]] | None = None,
) -> None:
    """Build a silky-smooth >= 24-segment circular quarterpipe + top deck + round steel coping + GrindSpline."""
    h = y_top - y_bot
    run = abs(lip_u - toe_u)
    sgn = 1.0 if lip_u > toe_u else -1.0
    R = max(h * 1.02, (run * run + h * h) / (2.0 * h))
    theta_max = math.acos(max(-1.0, min(1.0, (R - h) / R)))
    arc_run = R * math.sin(theta_max)
    u_scale = run / max(arc_run, 1e-6)

    curve: List[Tuple[float, float]] = []
    for i in range(n_seg + 1):
        th = theta_max * i / n_seg
        u = toe_u + sgn * (R * math.sin(th)) * u_scale
        y = y_bot + R * (1.0 - math.cos(th))
        curve.append((u, y))

    poly = list(curve)
    if abs(back_u - lip_u) > 1e-3:
        poly.append((back_u, y_top))
    poly.append((back_u, y_bot))

    s0, s1 = min(s_range), max(s_range)
    add_extruded_profile(
        mesh, poly, axis=axis, s0=s0, s1=s1,
        group_name=f"obst_{oid}_{material}", uv_scale=0.50,
        cap_ends=True, side_group=f"obst_{oid}_side_{side_material}",
    )

    if bp_qtrs is not None:
        if axis == "x":
            bp_qtrs.append(((s0, toe_u), (s1, toe_u), (s1, lip_u), (s0, lip_u)))
        else:
            bp_qtrs.append(((toe_u, s0), (toe_u, s1), (lip_u, s1), (lip_u, s0)))

    if add_coping:
        cy = y_top - coping_r * 0.28
        cu = lip_u - sgn * coping_r * 0.20
        if axis == "x":
            p0, p1 = (s0, cy, cu), (s1, cy, cu)
            sp0, sp1 = [round(s0, 4), round(y_top, 4), round(lip_u, 4)], [round(s1, 4), round(y_top, 4), round(lip_u, 4)]
        else:
            p0, p1 = (cu, cy, s0), (cu, cy, s1)
            sp0, sp1 = [round(lip_u, 4), round(y_top, 4), round(s0, 4)], [round(lip_u, 4), round(y_top, 4), round(s1, 4)]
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
    bp_banks: List[Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float], Tuple[float, float]]] | None = None,
) -> None:
    """Flat / smoothly knuckled skatepark BANK (STRICT RULE #2: triangle-marked CAD polygons = BANKS!)."""
    sgn = 1.0 if lip_u > toe_u else -1.0
    poly: List[Tuple[float, float]] = [(toe_u, y_bot)]
    if knuckle_segs > 0 and abs(back_u - lip_u) > 0.30:
        k = min(0.45, abs(lip_u - toe_u) * 0.16, abs(back_u - lip_u) * 0.45)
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

    s0, s1 = min(s_range), max(s_range)
    add_extruded_profile(
        mesh, poly, axis=axis, s0=s0, s1=s1,
        group_name=f"obst_{oid}_{material}", uv_scale=0.50,
        cap_ends=True, side_group=f"obst_{oid}_side_{side_material}",
    )
    if bp_banks is not None:
        # Store (toe_a, toe_b, lip_b, lip_a) so blueprint can draw the CAD 'V' triangle pointing toward lip!
        if axis == "x":
            bp_banks.append(((s0, toe_u), (s1, toe_u), (s1, lip_u), (s0, lip_u)))
        else:
            bp_banks.append(((toe_u, s0), (toe_u, s1), (lip_u, s1), (lip_u, s0)))


def add_steel_angle_edge(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    eid: str,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    radius: float = 0.024,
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
    corner_anchor: Tuple[float, float],
    n_arc: int = 24,
    n_prof: int = 24,
    mat: str = "birch_plywood",
) -> None:
    """Silky-smooth 24x24 concave curved quarterpipe corner pocket + rear deck + curved steel coping."""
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

    for ia in range(n_arc):
        for ip in range(n_prof):
            p00 = surf_pt(ia, ip)
            p10 = surf_pt(ia + 1, ip)
            p11 = surf_pt(ia + 1, ip + 1)
            p01 = surf_pt(ia, ip + 1)
            n = _cross(_sub(p10, p00), _sub(p11, p00))
            if n[1] >= 0.0:
                add_quad_pts(mesh, p00, p10, p11, p01, uv_scale=0.50)
            else:
                add_quad_pts(mesh, p00, p01, p11, p10, uv_scale=0.50)

    xc, zc = corner_anchor
    for ia in range(n_arc):
        pa = surf_pt(ia, n_prof)
        pb = surf_pt(ia + 1, n_prof)
        pc = (xc, 0.5 * (pa[1] + pb[1]), zc)
        n = _cross(_sub(pb, pa), _sub(pc, pa))
        if n[1] >= 0.0:
            add_tri_pts(mesh, pa, pb, pc, uv_scale=0.50)
        else:
            add_tri_pts(mesh, pa, pc, pb, uv_scale=0.50)
    mesh.end_group(f"obst_{oid}_{mat}", start)

    cop_segs = 12
    for k in range(cop_segs):
        t0, t1 = k / cop_segs, (k + 1) / cop_segs
        a0 = math.radians(ang0_deg + (ang1_deg - ang0_deg) * t0)
        a1 = math.radians(ang0_deg + (ang1_deg - ang0_deg) * t1)
        y0 = h0 + (h1 - h0) * t0
        y1 = h0 + (h1 - h0) * t1
        p0 = (cx + r_lip * math.cos(a0), y0 - 0.01, cz + r_lip * math.sin(a0))
        p1 = (cx + r_lip * math.cos(a1), y1 - 0.01, cz + r_lip * math.sin(a1))
        mesh.add_cylinder(p0, p1, radius=0.036, segments=20, group_name=f"coping_{oid}_{k:02d}_coping_steel")
        splines.append({
            "id": f"{oid}_coping_{k:02d}",
            "type": "coping",
            "p0": [round(p0[0], 4), round(y0, 4), round(p0[2], 4)],
            "p1": [round(p1[0], 4), round(y1, 4), round(p1[2], 4)],
        })


def _add_beam(
    mesh: MeshBuilder,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    w_thick: float,
    h_depth: float,
    group_name: str,
    uv_scale: float = 0.6,
) -> None:
    d = _sub(p1, p0)
    length = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
    if length < 1e-6:
        return
    e1 = (d[0] / length, d[1] / length, d[2] / length)
    ref = (0.0, 0.0, 1.0) if abs(e1[2]) < 0.92 else (0.0, 1.0, 0.0)
    e2 = _norm3(_cross(ref, e1))
    e3 = _norm3(_cross(e1, e2))
    hh, hw = h_depth * 0.5, w_thick * 0.5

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


# ==============================================================================
# 1. Historic Industrial Hall Shell, Dark Steel Roof Framing, LED Panels & Props
# ==============================================================================

def build_overhead_crane(
    mesh: MeshBuilder, cid: str, z_c: float, y_bot: float, y_top: float, trolley_x: float, x_half: float
) -> None:
    """AAA Multi-Part Olive-Green ABUS 10000 kp Overhead Bridge Crane spanning the 20.80 m hall."""
    x_l, x_r = -(x_half - 0.36), (x_half - 0.36)
    g_sep = 0.72
    z_s, z_n = z_c - g_sep, z_c + g_sep
    gw = 0.28

    for tag, zg in (("south", z_s), ("north", z_n)):
        add_box_minmax(mesh, (x_l, x_r), (y_bot + 0.06, y_top - 0.06), (zg - gw * 0.5, zg + gw * 0.5),
                       f"scenery_crane_{cid}_{tag}_web_crane_olive_steel", uv_scale=0.5)
        add_box_minmax(mesh, (x_l, x_r), (y_bot, y_bot + 0.065), (zg - gw * 0.78, zg + gw * 0.78),
                       f"scenery_crane_{cid}_{tag}_bflange_crane_olive_steel", uv_scale=0.5)
        add_box_minmax(mesh, (x_l, x_r), (y_top - 0.065, y_top), (zg - gw * 0.78, zg + gw * 0.78),
                       f"scenery_crane_{cid}_{tag}_tflange_crane_olive_steel", uv_scale=0.5)
        add_box_minmax(mesh, (x_l + 0.35, x_r - 0.35), (y_top, y_top + 0.05), (zg - 0.035, zg + 0.035),
                       f"scenery_crane_{cid}_{tag}_rail_dark_steel", uv_scale=0.8)
        for i in range(13):
            rx = x_l + 0.85 + (x_r - x_l - 1.70) * i / 12.0
            add_box_minmax(mesh, (rx - 0.025, rx + 0.025), (y_bot + 0.06, y_top - 0.06), (zg - gw * 0.74, zg + gw * 0.74),
                           f"scenery_crane_{cid}_{tag}_rib_{i:02d}_crane_olive_steel", uv_scale=0.8)

    for side, ex in (("west", x_l), ("east", x_r)):
        ex0 = ex - 0.16 if side == "west" else ex - 0.24
        ex1 = ex + 0.24 if side == "west" else ex + 0.16
        add_box_minmax(mesh, (ex0, ex1), (y_bot - 0.08, y_top - 0.10), (z_s - 0.55, z_n + 0.55),
                       f"scenery_crane_{cid}_truck_{side}_crane_olive_steel", uv_scale=0.6)
        for wz in (z_s - 0.28, z_n + 0.28):
            mesh.add_cylinder((ex0 - 0.04, y_bot - 0.11, wz), (ex1 + 0.04, y_bot - 0.11, wz),
                              radius=0.14, segments=24, group_name=f"scenery_crane_{cid}_wheel_{side}_dark_steel")

    # Perforated steel maintenance catwalk along north (+Z) face facing the main hall
    cw_z0, cw_z1 = z_n + 0.20, z_n + 0.90
    cw_y = y_bot + 0.16
    for k in range(5):
        sz = cw_z0 + 0.05 + (cw_z1 - cw_z0 - 0.10) * k / 4.0
        add_box_minmax(mesh, (x_l + 0.3, x_r - 0.3), (cw_y, cw_y + 0.035), (sz - 0.045, sz + 0.045),
                       f"scenery_crane_{cid}_catwalk_slat_{k}_dark_steel", uv_scale=1.0)
    add_box_minmax(mesh, (x_l + 0.3, x_r - 0.3), (cw_y, cw_y + 0.14), (cw_z1 - 0.015, cw_z1 + 0.025),
                   f"scenery_crane_{cid}_kickplate_crane_olive_steel", uv_scale=0.7)
    rail_y_mid, rail_y_top = cw_y + 0.52, cw_y + 0.94
    for i in range(13):
        bx = x_l + 0.45 + (x_r - x_l - 0.90) * i / 12.0
        add_box_minmax(mesh, (bx - 0.035, bx + 0.035), (cw_y - 0.08, cw_y), (z_n, cw_z1 + 0.02),
                       f"scenery_crane_{cid}_brack_{i:02d}_crane_olive_steel", uv_scale=0.8)
        mesh.add_cylinder((bx, cw_y, cw_z1), (bx, rail_y_top, cw_z1),
                          radius=0.022, segments=16, group_name=f"scenery_crane_{cid}_post_{i:02d}_crane_olive_steel")
    mesh.add_cylinder((x_l + 0.45, rail_y_mid, cw_z1), (x_r - 0.45, rail_y_mid, cw_z1),
                      radius=0.022, segments=24, group_name=f"scenery_crane_{cid}_rail_mid_crane_olive_steel")
    mesh.add_cylinder((x_l + 0.45, rail_y_top, cw_z1), (x_r - 0.45, rail_y_top, cw_z1),
                      radius=0.026, segments=24, group_name=f"scenery_crane_{cid}_rail_top_crane_olive_steel")

    # Blue electric hoist trolley & tucked hook block
    tx0, tx1 = trolley_x - 0.68, trolley_x + 0.68
    ty_base = y_top + 0.05
    add_box_minmax(mesh, (tx0, tx1), (ty_base, ty_base + 0.14), (z_s - 0.12, z_n + 0.12),
                   f"scenery_crane_{cid}_trolley_frame_dark_steel", uv_scale=0.8)
    mesh.add_cylinder((tx0 + 0.15, ty_base + 0.34, z_c - 0.25), (tx1 - 0.15, ty_base + 0.34, z_c - 0.25),
                      radius=0.21, segments=24, group_name=f"scenery_crane_{cid}_winch_drum_heater_blue")
    mesh.add_cylinder((tx0 + 0.12, ty_base + 0.36, z_c + 0.26), (tx1 - 0.22, ty_base + 0.36, z_c + 0.26),
                      radius=0.17, segments=24, group_name=f"scenery_crane_{cid}_motor_heater_blue")
    add_beveled_box(mesh, (trolley_x - 0.14, trolley_x + 0.14), (y_bot - 0.34, y_bot - 0.10), (z_c - 0.09, z_c + 0.09),
                    0.03, f"scenery_crane_{cid}_hookblock_dark_steel", uv_scale=1.0)


def build_warren_roof_truss(
    mesh: MeshBuilder, tid: int, z: float, x0: float, x1: float, y_eave: float, y_ridge: float, sky_hw: float = 3.60
) -> None:
    """Exposed dark industrial steel Warren roof truss spanning the full 20.80 m hall (user_ref12 + ref02)."""
    half_w = abs(x0)
    # Dark steel bottom horizontal tie chord + flange
    add_box_minmax(mesh, (x0, x1), (y_eave - 0.09, y_eave + 0.09), (z - 0.07, z + 0.07),
                   f"scenery_truss_{tid:02d}_bot_dark_steel", uv_scale=0.6)
    add_box_minmax(mesh, (x0, x1), (y_eave - 0.11, y_eave - 0.075), (z - 0.105, z + 0.105),
                   f"scenery_truss_{tid:02d}_botfl_dark_steel", uv_scale=0.6)

    def top_y(xv: float) -> float:
        return y_ridge - (abs(xv) / half_w) * (y_ridge - y_eave)

    _add_beam(mesh, (x0, y_eave + 0.04, z), (0.0, y_ridge - 0.04, z), 0.14, 0.18, f"scenery_truss_{tid:02d}_rafL_dark_steel")
    _add_beam(mesh, (0.0, y_ridge - 0.04, z), (x1, y_eave + 0.04, z), 0.14, 0.18, f"scenery_truss_{tid:02d}_rafR_dark_steel")

    posts_x = (-7.60, -5.60, -sky_hw, 0.0, sky_hw, 5.60, 7.60)
    for px in posts_x:
        _add_beam(mesh, (px, y_eave, z), (px, top_y(px) - 0.04, z), 0.09, 0.10, f"scenery_truss_{tid:02d}_vert_dark_steel")

    diags = [
        ((-9.60, y_eave), (-7.60, top_y(-7.60) - 0.04)),
        ((-7.60, y_eave), (-5.60, top_y(-5.60) - 0.04)),
        ((-5.60, y_eave), (-sky_hw, top_y(-sky_hw) - 0.04)),
        ((-sky_hw, top_y(-sky_hw) - 0.04), (-1.80, y_eave)),
        ((-1.80, y_eave), (0.0, y_ridge - 0.06)),
        ((9.60, y_eave), (7.60, top_y(7.60) - 0.04)),
        ((7.60, y_eave), (5.60, top_y(5.60) - 0.04)),
        ((5.60, y_eave), (sky_hw, top_y(sky_hw) - 0.04)),
        ((sky_hw, top_y(sky_hw) - 0.04), (1.80, y_eave)),
        ((1.80, y_eave), (0.0, y_ridge - 0.06)),
    ]
    for (ax, ay), (bx, by) in diags:
        _add_beam(mesh, (ax, ay, z), (bx, by, z), 0.08, 0.09, f"scenery_truss_{tid:02d}_diag_dark_steel")

    for gx in (-7.60, -5.60, -sky_hw, -1.80, 0.0, 1.80, sky_hw, 5.60, 7.60):
        add_box_minmax(mesh, (gx - 0.16, gx + 0.16), (y_eave - 0.11, y_eave + 0.18), (z - 0.09, z + 0.09),
                       f"scenery_truss_{tid:02d}_gusbot_dark_steel", uv_scale=0.8)


def build_led_highbay_panel(mesh: MeshBuilder, lid: str, cx: float, cy: float, cz: float, w_x: float = 1.60, l_z: float = 0.62) -> None:
    """Crisp rectangular industrial LED high-bay ceiling panel fixture (user_ref12 ceiling!)."""
    # Thin dark-steel perimeter chassis + suspension rods
    add_box_minmax(mesh, (cx - w_x * 0.5, cx + w_x * 0.5), (cy + 0.02, cy + 0.10), (cz - l_z * 0.5, cz + l_z * 0.5),
                   f"scenery_led_{lid}_frame_dark_steel", uv_scale=1.0)
    # Bright glowing white LED diffuser face underneath
    add_box_minmax(mesh, (cx - w_x * 0.46, cx + w_x * 0.46), (cy - 0.01, cy + 0.03), (cz - l_z * 0.44, cz + l_z * 0.44),
                   f"scenery_led_{lid}_glow_emissive_lamp", uv_scale=1.0)


def build_sofa(mesh: MeshBuilder, sid: str, x0: float, x1: float, z_back: float, y_base: float, facing_pos_z: bool = True) -> None:
    """Multi-part beveled vintage bowl-corner sofa with rolled arms, backrest & seat cushions (ref01)."""
    sgn = 1.0 if facing_pos_z else -1.0
    z_front = z_back + sgn * 0.86
    za, zb = min(z_back, z_front), max(z_back, z_front)
    z_b0, z_b1 = (z_back, z_back + 0.24) if facing_pos_z else (z_back - 0.24, z_back)
    z_s0, z_s1 = (z_back + 0.18, z_front) if facing_pos_z else (z_front, z_back - 0.18)

    for lx in (x0 + 0.08, x1 - 0.08):
        for lz in (za + 0.08, zb - 0.08):
            add_box_minmax(mesh, (lx - 0.03, lx + 0.03), (y_base, y_base + 0.12), (lz - 0.03, lz + 0.03),
                           f"scenery_sofa_{sid}_leg_raw_wood_side", uv_scale=1.0)
    add_beveled_box(mesh, (x0 + 0.02, x1 - 0.02), (y_base + 0.10, y_base + 0.30), (za + 0.02, zb - 0.02),
                    0.03, f"scenery_sofa_{sid}_frame_sofa_fabric", uv_scale=0.8)
    xm = (x0 + x1) * 0.5
    add_beveled_box(mesh, (x0 + 0.18, xm - 0.015), (y_base + 0.28, y_base + 0.46), (z_s0, z_s1),
                    0.045, f"scenery_sofa_{sid}_cushL_sofa_fabric", uv_scale=0.8)
    add_beveled_box(mesh, (xm + 0.015, x1 - 0.18), (y_base + 0.28, y_base + 0.46), (z_s0, z_s1),
                    0.045, f"scenery_sofa_{sid}_cushR_sofa_fabric", uv_scale=0.8)
    add_beveled_box(mesh, (x0 + 0.14, xm - 0.015), (y_base + 0.34, y_base + 0.86), (z_b0, z_b1),
                    0.05, f"scenery_sofa_{sid}_backL_sofa_fabric", uv_scale=0.8)
    add_beveled_box(mesh, (xm + 0.015, x1 - 0.14), (y_base + 0.34, y_base + 0.86), (z_b0, z_b1),
                    0.05, f"scenery_sofa_{sid}_backR_sofa_fabric", uv_scale=0.8)
    for tag, ax in (("armL", x0 + 0.09), ("armR", x1 - 0.09)):
        add_beveled_box(mesh, (ax - 0.09, ax + 0.09), (y_base + 0.14, y_base + 0.58), (za + 0.02, zb - 0.02),
                        0.03, f"scenery_sofa_{sid}_{tag}_sofa_fabric", uv_scale=0.8)
        mesh.add_cylinder((ax, y_base + 0.58, za + 0.03), (ax, y_base + 0.58, zb - 0.03),
                          radius=0.095, segments=24, group_name=f"scenery_sofa_{sid}_{tag}roll_sofa_fabric")


def build_cinema_bench(mesh: MeshBuilder, bid: str, x_start: float, count: int, z_back: float, y_base: float, facing_neg_z: bool = True) -> None:
    """Row of vintage blue folded cinema-seat benches in North entry area (ref08)."""
    seat_w = 0.52
    sgn = -1.0 if facing_neg_z else 1.0
    for i in range(count):
        sx = x_start + i * seat_w
        z1 = z_back + sgn * 0.08
        z2 = z_back + sgn * 0.42
        add_box_minmax(mesh, (sx + 0.02, sx + 0.06), (y_base, y_base + 0.52), (min(z1, z2), max(z1, z2)),
                       f"scenery_cinema_{bid}_leg_{i}_dark_steel", uv_scale=1.0)
        zb0, zb1 = z_back + sgn * 0.04, z_back + sgn * 0.14
        add_beveled_box(mesh, (sx + 0.05, sx + seat_w - 0.04), (y_base + 0.36, y_base + 0.92), (min(zb0, zb1), max(zb0, zb1)),
                        0.025, f"scenery_cinema_{bid}_back_{i}_heater_blue", uv_scale=1.0)
        zs0, zs1 = z_back + sgn * 0.14, z_back + sgn * 0.28
        add_beveled_box(mesh, (sx + 0.06, sx + seat_w - 0.05), (y_base + 0.38, y_base + 0.72), (min(zs0, zs1), max(zs0, zs1)),
                        0.025, f"scenery_cinema_{bid}_seat_{i}_heater_blue", uv_scale=1.0)


def build_hall_architecture(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Build ONLY the thick black framed indoor hall (20.80 m x 60.0-64.0 m) — ZERO outdoor area, ZERO green net."""
    H = L["hall"]
    x0, x1 = float(H["x"][0]), float(H["x"][1])          # -10.40, +10.40
    zs = float(H["z_south"])                              # -31.00
    zne = float(H["z_north_east"])                        # +29.00
    znw = float(H["z_north_west"])                        # +33.00
    nw_cx = float(H["nw_chamfer_x"])                      # -9.00
    nw_cz = float(H["nw_chamfer_z"])                      # +28.60
    ne_sx = float(H["ne_slant_x"])                        # +5.15
    ye = float(H["eave_y"])                               # 6.80
    yr = float(H["ridge_y"])                              # 9.00
    ydado = float(H["dado_y"])                            # 2.15
    ycr = float(H["crane_rail_y"])                        # 5.25
    ydeck = float(H["bowl_deck_y"])                       # 1.85
    wt = 0.42
    n_bays = int(H["num_bays"])                           # 9 bays
    bay_len = (zne - zs) / n_bays                         # 6.6667 m
    half_w = abs(x0)

    def roof_y(xv: float, _zv: float = 0.0) -> float:
        return yr - (min(abs(xv), half_w + wt) / half_w) * (yr - ye)

    # Exact indoor hall polygon (CCW in X,Z) — strictly inside thick black CAD structural walls!
    hall_poly_xz = [
        (x0, zs),
        (x1, zs),
        (x1, zne),
        (ne_sx, zne),
        (nw_cx, znw),
        (x0, nw_cz),
    ]

    # 1. Main Birch Street Floor Slab covering North Entry -> Zone 4 (Z = -19.2 .. +33.0, exact slanted footprint!)
    floor_poly_xz = [
        (x0 - wt, -19.25),
        (x1 + wt, -19.25),
        (x1 + wt, zne + wt),
        (ne_sx, zne + wt),
        (nw_cx - wt * 0.5, znw + wt),
        (x0 - wt, nw_cz),
    ]
    add_polygon_prism(mesh, floor_poly_xz, lambda _x, _z: 0.0, -0.32,
                      "pad_hall_floor_birch_floor", "pad_hall_floor_birch_floor", uv_scale=0.38)
    # Concrete base slab under Bowl & East doorway corridor (Z = -31.0 .. -19.15)
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (-0.32, -0.01), (zs - wt, -19.15), "pad_bowl_subfloor_concrete_deck", uv_scale=0.35)
    # Level birch/concrete strip in East doorway corridor (X = +8.10..+10.40, Z = -24.2..-19.15)
    add_box_minmax(mesh, (8.10, x1 + 0.05), (-0.02, 0.0), (-24.20, -19.15), "pad_east_corridor_floor_birch_floor", uv_scale=0.40)

    # 2. EAST WALL (+X = +10.40): 9 structural bays w/ pilasters, ochre dado & TALL FROSTED GLASS-BLOCK BAY WINDOWS (user_ref12 right!)
    add_box_minmax(mesh, (x1 + 0.24, x1 + wt + 0.16), (-0.32, ye + 0.45), (zs - wt, zne + wt),
                   "hall_east_outer_plaster_wall_white", uv_scale=0.35)
    for b in range(n_bays):
        # b = 0 is Northmost (Z = +29.00..+22.33), b = 8 is Southmost (Z = -24.33..-31.00)
        zb_hi = zne - b * bay_len
        zb_lo = zb_hi - bay_len
        # Heavy concrete structural pilaster at zb_hi (matching black square columns on user_ref11!)
        pz0, pz1 = zb_hi - 0.30, zb_hi + 0.30
        add_box_minmax(mesh, (x1 - 0.38, x1 + 0.06), (0.0, ydado), (pz0, pz1), f"hall_east_pil_lo_{b}_plaster_dado_ochre", uv_scale=0.45)
        add_box_minmax(mesh, (x1 - 0.38, x1 + 0.06), (ydado, ye), (pz0, pz1), f"hall_east_pil_hi_{b}_plaster_wall_white", uv_scale=0.40)
        add_beveled_box(mesh, (x1 - 0.66, x1 - 0.34), (ycr - 0.34, ycr - 0.02), (pz0 + 0.04, pz1 - 0.04),
                        0.05, f"hall_east_corbel_{b}_plaster_wall_white", uv_scale=0.6)

        if b < 7:
            # Bays 0..6 (North Entry -> South Banks, Z = +29.0..-17.67): tall frosted industrial bay windows (user_ref12 right!)
            win_z0 = zb_lo + 0.46
            win_z1 = zb_hi - 0.46
            win_zm = 0.5 * (win_z0 + win_z1)
            add_box_minmax(mesh, (x1, x1 + 0.24), (0.0, 1.78), (zb_lo, zb_hi), f"hall_east_dado_{b}_plaster_dado_ochre", uv_scale=0.42)
            add_beveled_box(mesh, (x1 - 0.14, x1 + 0.20), (1.74, 1.86), (win_z0 - 0.08, win_z1 + 0.08),
                            0.025, f"hall_east_sill_{b}_concrete_deck", uv_scale=0.6)
            # Center plaster mullion pier between paired tall bay windows (exact CAD black/white window pattern!)
            add_box_minmax(mesh, (x1 - 0.08, x1 + 0.24), (1.86, 4.82), (win_zm - 0.24, win_zm + 0.24),
                           f"hall_east_mullion_{b}_plaster_wall_white", uv_scale=0.45)
            add_box_minmax(mesh, (x1 - 0.05, x1 + 0.24), (1.86, 4.82), (zb_lo + 0.30, win_z0),
                           f"hall_east_jambA_{b}_plaster_wall_white", uv_scale=0.45)
            add_box_minmax(mesh, (x1 - 0.05, x1 + 0.24), (1.86, 4.82), (win_z1, zb_hi - 0.30),
                           f"hall_east_jambB_{b}_plaster_wall_white", uv_scale=0.45)
            # Twin luminous frosted glass-block bay windows (Y = 1.86..4.80 m!)
            for wi, (wa, wb) in enumerate(((win_z0, win_zm - 0.24), (win_zm + 0.24, win_z1))):
                add_box_minmax(mesh, (x1 + 0.12, x1 + 0.24), (1.86, 4.80), (wa, wb),
                               f"hall_east_glassblock_{b}_{wi}_glass_blocks", uv_scale=0.58)
                # Dark industrial steel window framing bars
                add_box_minmax(mesh, (x1 + 0.06, x1 + 0.14), (1.86, 4.80), (wa, wa + 0.05),
                               f"scenery_east_wfrmL_{b}_{wi}_dark_steel", uv_scale=0.8)
                add_box_minmax(mesh, (x1 + 0.06, x1 + 0.14), (1.86, 4.80), (wb - 0.05, wb),
                               f"scenery_east_wfrmR_{b}_{wi}_dark_steel", uv_scale=0.8)
                add_box_minmax(mesh, (x1 + 0.06, x1 + 0.14), (3.30, 3.36), (wa, wb),
                               f"scenery_east_wfrmM_{b}_{wi}_dark_steel", uv_scale=0.8)
            # Upper frieze above bay windows where banners mount (Y = 4.80..ye, exact user_ref12!)
            add_box_minmax(mesh, (x1, x1 + 0.24), (4.80, ye + 0.15), (zb_lo, zb_hi), f"hall_east_upper_{b}_plaster_wall_white", uv_scale=0.38)
            # Dark horizontal steel header beam directly above bay windows (iconic user_ref12 upper-right!)
            add_box_minmax(mesh, (x1 - 0.24, x1 + 0.02), (4.76, 4.96), (zb_lo, zb_hi), f"scenery_east_hdrbeam_{b}_dark_steel", uv_scale=0.6)
        elif b == 7:
            # Bay 7 (Bowl East doorway bay, Z = -17.67..-24.33, matches outward door on user_ref11 & ref01 left!)
            # Clean non-overlapping dado (0..ydado) + white plaster jambs (ydado..4.10) + upper frieze (4.10..ye)!
            add_box_minmax(mesh, (x1, x1 + 0.24), (0.0, ydado), (zb_lo, zb_lo + 1.40), "hall_east_b7_loA_plaster_dado_ochre", uv_scale=0.45)
            add_box_minmax(mesh, (x1, x1 + 0.24), (0.0, ydado), (zb_hi - 1.40, zb_hi), "hall_east_b7_loB_plaster_dado_ochre", uv_scale=0.45)
            add_box_minmax(mesh, (x1, x1 + 0.24), (ydado, 4.10), (zb_lo, zb_lo + 1.40), "hall_east_b7_midA_plaster_wall_white", uv_scale=0.40)
            add_box_minmax(mesh, (x1, x1 + 0.24), (ydado, 4.10), (zb_hi - 1.40, zb_hi), "hall_east_b7_midB_plaster_wall_white", uv_scale=0.40)
            # Closed grey industrial double sliding doorway inside recess (ZERO outdoor leak!)
            add_box_minmax(mesh, (x1 + 0.10, x1 + 0.24), (0.0, 4.10), (zb_lo + 1.40, zb_hi - 1.40),
                           "hall_east_bowl_door_concrete_deck", uv_scale=0.45)
            add_box_minmax(mesh, (x1 + 0.05, x1 + 0.14), (0.0, 4.10), (0.5 * (zb_lo + zb_hi) - 0.05, 0.5 * (zb_lo + zb_hi) + 0.05),
                           "scenery_east_door_seam_dark_steel", uv_scale=0.8)
            add_box_minmax(mesh, (x1, x1 + 0.24), (4.10, ye + 0.15), (zb_lo, zb_hi), "hall_east_b7_up_plaster_wall_white", uv_scale=0.38)
        else:
            # Bay 8 (Bowl far-east brick patch + white plaster, Z = -24.33..-31.00, ref01!)
            add_box_minmax(mesh, (x1, x1 + 0.24), (0.0, ydeck + 0.35), (zb_lo, zb_hi), "hall_east_b8_dado_plaster_dado_ochre", uv_scale=0.45)
            add_box_minmax(mesh, (x1 - 0.03, x1 + 0.24), (ydeck + 0.35, 4.70), (zb_lo + 0.45, zb_hi - 0.45),
                           "hall_east_bowl_brick_brick_patch", uv_scale=0.55)
            add_box_minmax(mesh, (x1, x1 + 0.24), (4.70, ye + 0.15), (zb_lo, zb_hi), "hall_east_b8_up_plaster_wall_white", uv_scale=0.38)

    # Final East pilaster at South corner (Z = -31.00)
    add_box_minmax(mesh, (x1 - 0.38, x1 + 0.06), (0.0, ydado), (zs, zs + 0.32), "hall_east_pil_end_lo_plaster_dado_ochre", uv_scale=0.45)
    add_box_minmax(mesh, (x1 - 0.38, x1 + 0.06), (ydado, ye), (zs, zs + 0.32), "hall_east_pil_end_hi_plaster_wall_white", uv_scale=0.40)

    # 3. WEST WALL (-X = -10.40): Solid industrial wall, 10 concrete pilasters, ochre dado, pipes, blue heaters (user_ref12 left!)
    add_box_minmax(mesh, (x0 - wt, x0), (-0.32, ydado), (zs - wt, nw_cz + 0.05), "hall_west_dado_plaster_dado_ochre", uv_scale=0.40)
    add_box_minmax(mesh, (x0 - wt, x0), (ydado, ye + 0.45), (zs - wt, nw_cz + 0.05), "hall_west_upper_plaster_wall_white", uv_scale=0.36)
    for b in range(n_bays + 1):
        pz = zne - b * bay_len
        if pz > nw_cz:
            pz = nw_cz
        pz0, pz1 = max(zs, pz - 0.30), min(nw_cz, pz + 0.30)
        add_box_minmax(mesh, (x0 - 0.06, x0 + 0.38), (0.0, ydado), (pz0, pz1), f"hall_west_pil_lo_{b}_plaster_dado_ochre", uv_scale=0.45)
        add_box_minmax(mesh, (x0 - 0.06, x0 + 0.38), (ydado, ye), (pz0, pz1), f"hall_west_pil_hi_{b}_plaster_wall_white", uv_scale=0.40)
        add_beveled_box(mesh, (x0 + 0.34, x0 + 0.66), (ycr - 0.34, ycr - 0.02), (pz0 + 0.04, pz1 - 0.04),
                        0.05, f"hall_west_corbel_{b}_plaster_wall_white", uv_scale=0.6)

    # Continuous West & East Crane Runway I-Beam Girders (Y = 5.25..5.60)
    for side, gx0, gx1 in (("west", x0 + 0.24, x0 + 0.58), ("east", x1 - 0.58, x1 - 0.24)):
        gxm = 0.5 * (gx0 + gx1)
        z_hi = nw_cz if side == "west" else zne
        add_box_minmax(mesh, (gxm - 0.06, gxm + 0.06), (ycr, ycr + 0.30), (zs, z_hi),
                       f"scenery_runway_{side}_web_crane_olive_steel", uv_scale=0.5)
        add_box_minmax(mesh, (gx0, gx1), (ycr - 0.05, ycr + 0.02), (zs, z_hi),
                       f"scenery_runway_{side}_bf_crane_olive_steel", uv_scale=0.5)
        add_box_minmax(mesh, (gx0, gx1), (ycr + 0.28, ycr + 0.34), (zs, z_hi),
                       f"scenery_runway_{side}_tf_crane_olive_steel", uv_scale=0.5)
        add_box_minmax(mesh, (gxm - 0.035, gxm + 0.035), (ycr + 0.34, ycr + 0.39), (zs, z_hi),
                       f"scenery_runway_{side}_rail_dark_steel", uv_scale=0.8)

    # 3 Parallel Flanged Industrial Heating Pipes + 4 Blue Louvered Wall Heaters along West Wall (ref06, ref09, user_ref12 left!)
    for pi, py in enumerate((4.15, 4.40, 4.65)):
        mesh.add_cylinder((x0 + 0.44, py, zs + 0.4), (x0 + 0.44, py, nw_cz - 0.4), radius=0.055, segments=24,
                          group_name=f"scenery_west_pipe_{pi}_dark_steel")
    for li, lz in enumerate((14.2, 1.8, -13.5, -24.0)):
        mesh.add_cylinder((x0 + 0.44, 4.15, lz), (x0 + 0.44, 3.35, lz), radius=0.050, segments=18,
                          group_name=f"scenery_west_pdrop_{li}_dark_steel")
        mesh.add_cylinder((x0 + 0.44, 3.35, lz), (x0 + 0.44, 3.35, lz + 0.45), radius=0.050, segments=18,
                          group_name=f"scenery_west_ploop_{li}_dark_steel")
        mesh.add_cylinder((x0 + 0.44, 3.35, lz + 0.45), (x0 + 0.44, 4.40, lz + 0.45), radius=0.050, segments=18,
                          group_name=f"scenery_west_prise_{li}_dark_steel")
    for hi, hz in enumerate((21.2, 7.6, -6.4, -14.8)):
        add_beveled_box(mesh, (x0 + 0.08, x0 + 0.58), (2.45, 3.92), (hz - 0.42, hz + 0.42),
                        0.03, f"scenery_heater_{hi}_heater_blue", uv_scale=0.9)
        add_box_minmax(mesh, (x0 + 0.14, x0 + 0.48), (3.92, 4.24), (hz - 0.24, hz + 0.24),
                       f"scenery_heater_duct_{hi}_dark_steel", uv_scale=0.9)

    # Red Fire Extinguishers mounted on West Wall & North Entry
    for fi, (fx, fy, fz) in enumerate(((x0 + 0.28, 2.20, 12.2), (x0 + 0.28, 2.20, -2.5), (5.55, 1.55, zne - 0.48))):
        mesh.add_cylinder((fx, fy, fz), (fx, fy + 0.56, fz), radius=0.09, segments=24,
                          group_name=f"scenery_extinguisher_{fi}_crimson_red")
        mesh.add_cylinder((fx, fy + 0.56, fz), (fx, fy + 0.66, fz), radius=0.035, segments=16,
                          group_name=f"scenery_extinguisher_top_{fi}_dark_steel")

    # Wooden Bowl-Side Bench along West Bowl Wall (ref01 right!)
    add_beveled_box(mesh, (x0 + 0.04, x0 + 0.66), (ydeck + 0.38, ydeck + 0.45), (-29.8, -19.5),
                    0.02, "scenery_bowl_west_bench_raw_wood_side", uv_scale=0.6)
    for bz in (-29.2, -26.2, -23.2, -20.2):
        add_box_minmax(mesh, (x0 + 0.10, x0 + 0.58), (ydeck, ydeck + 0.38), (bz - 0.05, bz + 0.05),
                       f"scenery_bowl_bench_leg_{abs(int(bz))}_raw_wood_side", uv_scale=0.8)

    # 4. SLANTED NORTH ENTRY END WALL (user_ref11 top!) + DOUBLE ENTRANCE DOORS + CLOSED VESTIBULE
    # NW angled chamfer wall (-10.40, +28.60) -> (-9.00, +33.00)
    add_sloped_wall_segment(mesh, (nw_cx, znw), (x0, nw_cz), wt, -0.32, lambda _x, _z: ydado, "hall_nw_chamf_dado_plaster_dado_ochre")
    add_sloped_wall_segment(mesh, (nw_cx, znw), (x0, nw_cz), wt, ydado, roof_y, "hall_nw_chamf_up_plaster_wall_white")
    # Main slanted North back wall (-9.00, +33.00) -> (+5.15, +29.00), SPLIT AT X=0 RIDGE PEAK for ZERO sky leak!
    z_ridge_n = zne + (znw - zne) * (ne_sx / (ne_sx - nw_cx))  # exact Z where slanted North wall crosses X=0!
    add_sloped_wall_segment(mesh, (ne_sx, zne), (0.0, z_ridge_n), wt, -0.32, lambda _x, _z: ydado, "hall_north_slantE_dado_plaster_dado_ochre")
    add_sloped_wall_segment(mesh, (0.0, z_ridge_n), (nw_cx, znw), wt, -0.32, lambda _x, _z: ydado, "hall_north_slantW_dado_plaster_dado_ochre")
    add_sloped_wall_segment(mesh, (ne_sx, zne), (0.0, z_ridge_n), wt, ydado, lambda x, z: roof_y(x) + 0.12, "hall_north_slantE_up_plaster_wall_white")
    add_sloped_wall_segment(mesh, (0.0, z_ridge_n), (nw_cx, znw), wt, ydado, lambda x, z: roof_y(x) + 0.12, "hall_north_slantW_up_plaster_wall_white")
    # Heavy structural corner column at (+5.15, +29.00) matching CAD black square pier!
    add_box_minmax(mesh, (ne_sx - 0.42, ne_sx + 0.42), (0.0, ydado), (zne - 0.42, zne + 0.42), "hall_ne_pier_lo_plaster_dado_ochre", uv_scale=0.45)
    add_box_minmax(mesh, (ne_sx - 0.42, ne_sx + 0.42), (ydado, roof_y(ne_sx)), (zne - 0.42, zne + 0.42), "hall_ne_pier_hi_plaster_wall_white", uv_scale=0.40)

    # North-East Entry Bay (+5.15..+10.40 at Z = +29.00) with DOUBLE ENTRANCE DOORS at X in [+6.50, +9.10]
    add_box_minmax(mesh, (ne_sx, 6.50), (0.0, ydado), (zne, zne + wt), "hall_ent_left_dado_plaster_dado_ochre", uv_scale=0.42)
    add_box_minmax(mesh, (ne_sx, 6.50), (ydado, roof_y(5.8)), (zne, zne + wt), "hall_ent_left_up_plaster_wall_white", uv_scale=0.38)
    add_box_minmax(mesh, (9.10, x1 + wt), (0.0, ydado), (zne, zne + wt), "hall_ent_right_dado_plaster_dado_ochre", uv_scale=0.42)
    add_box_minmax(mesh, (9.10, x1 + wt), (ydado, roof_y(9.8)), (zne, zne + wt), "hall_ent_right_up_plaster_wall_white", uv_scale=0.38)
    # Transom wall above double doors (Y = 2.85..roof)
    add_sloped_wall_segment(mesh, (x1 + wt, zne), (ne_sx, zne), wt, 2.85, roof_y, "hall_ent_transom_plaster_wall_white")
    # Steel double doorway frame + half-open interior vestibule doors (closed vestibule Z = +29.0..+30.8, ZERO outdoor area!)
    add_box_minmax(mesh, (6.46, 6.58), (0.0, 2.88), (zne - 0.08, zne + 0.14), "scenery_ent_door_L_dark_steel", uv_scale=0.8)
    add_box_minmax(mesh, (9.02, 9.14), (0.0, 2.88), (zne - 0.08, zne + 0.14), "scenery_ent_door_R_dark_steel", uv_scale=0.8)
    add_box_minmax(mesh, (6.46, 9.14), (2.80, 2.92), (zne - 0.08, zne + 0.14), "scenery_ent_door_T_dark_steel", uv_scale=0.8)
    # Enclosed bright vestibule box directly behind double doors (prevents any sky leak, NO outdoor area!)
    add_box_minmax(mesh, (5.80, x1 + wt), (-0.32, 0.0), (zne, zne + 2.00), "pad_ent_vestibule_floor_concrete_deck", uv_scale=0.45)
    add_box_minmax(mesh, (5.80, x1 + wt), (0.0, 3.60), (zne + 1.80, zne + 2.15), "hall_ent_vestibule_back_plaster_wall_white", uv_scale=0.40)
    add_box_minmax(mesh, (5.75, 6.10), (0.0, 3.60), (zne, zne + 2.10), "hall_ent_vestibule_sideL_plaster_wall_white", uv_scale=0.40)
    add_box_minmax(mesh, (x1, x1 + wt), (0.0, 3.60), (zne, zne + 2.10), "hall_ent_vestibule_sideR_plaster_wall_white", uv_scale=0.40)
    add_box_minmax(mesh, (5.80, x1 + wt), (3.45, 3.70), (zne, zne + 2.15), "hall_ent_vestibule_ceil_plaster_wall_white", uv_scale=0.40)

    # Diagonal Steel Gantry Staircase rising above entrance door along North wall (visible in user_ref12 & ref08 background!)
    str_xy = [(4.90, 2.95), (7.60, 5.25), (7.60, 5.50), (4.90, 3.20)]
    add_extruded_profile(mesh, str_xy, axis="z", s0=zne - 0.88, s1=zne - 0.80, group_name="scenery_gantry_strA_dark_steel", uv_scale=0.8)
    add_extruded_profile(mesh, str_xy, axis="z", s0=zne - 0.28, s1=zne - 0.20, group_name="scenery_gantry_strB_dark_steel", uv_scale=0.8)
    mesh.add_cylinder((4.90, 4.02, zne - 0.84), (7.60, 6.28, zne - 0.84), radius=0.028, segments=16, group_name="scenery_gantry_hr_dark_steel")
    for ti in range(9):
        t = (ti + 0.5) / 9.0
        tx = 4.90 + (7.60 - 4.90) * t
        ty = 3.05 + (5.35 - 3.05) * t
        add_box_minmax(mesh, (tx - 0.14, tx + 0.14), (ty - 0.03, ty + 0.03), (zne - 0.86, zne - 0.22),
                       f"scenery_gantry_tread_{ti}_dark_steel", uv_scale=0.9)

    # Blue folded cinema benches tucked neatly along slanted North-Center wall (ref08!)
    build_cinema_bench(mesh, "north_bay", 1.20, 4, zne + 0.72, 1.55, facing_neg_z=True)

    # 5. SOUTH BOWL BACK WALL (Z = -31.00) + HISTORIC 64-BLOCK DENTIL CORNICE MOLDING (ref01, ref07)
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (-0.32, ydado + 0.08), (zs - wt, zs), "hall_bowl_back_dado_plaster_dado_ochre", uv_scale=0.42)
    add_box_minmax(mesh, (x0 - wt, x1 + wt), (ydado + 0.08, ye + 0.20), (zs - wt, zs), "hall_bowl_back_up_plaster_wall_white", uv_scale=0.36)
    add_extruded_profile(mesh, [(x0 - wt, ye), (x1 + wt, ye), (0.0, yr + 0.15)], axis="z", s0=zs - wt, s1=zs,
                         group_name="hall_bowl_gable_plaster_wall_white", uv_scale=0.35)
    # 64-Block Historic Multi-Tiered Dentil Cornice across full 20.80 m South Back Wall!
    add_beveled_box(mesh, (x0, x1), (4.72, 4.86), (zs, zs + 0.15), 0.03, "scenery_cornice_bed_dentil_plaster", uv_scale=0.6)
    add_beveled_box(mesh, (x0, x1), (5.00, 5.16), (zs, zs + 0.25), 0.04, "scenery_cornice_mid_dentil_plaster", uv_scale=0.6)
    add_beveled_box(mesh, (x0, x1), (5.32, 5.52), (zs, zs + 0.35), 0.05, "scenery_cornice_corona_dentil_plaster", uv_scale=0.6)
    for di in range(64):
        dx = x0 + 0.24 + (x1 - x0 - 0.48) * di / 63.0
        add_box_minmax(mesh, (dx - 0.075, dx + 0.075), (4.86, 5.02), (zs, zs + 0.22),
                       f"scenery_cornice_dentil_{di:02d}_dentil_plaster", uv_scale=1.0)
        add_box_minmax(mesh, (dx - 0.06, dx + 0.06), (5.16, 5.32), (zs, zs + 0.28),
                       f"scenery_cornice_dentilB_{di:02d}_dentil_plaster", uv_scale=1.0)
    # Vintage bowl-corner sofas along South-East bowl corner (matching ref01 left-back!) + blue cabinet + back bench
    build_sofa(mesh, "se1", 6.20, 7.85, zs + 0.14, ydeck, facing_pos_z=True)
    build_sofa(mesh, "se2", 4.35, 6.05, zs + 0.14, ydeck, facing_pos_z=True)
    add_beveled_box(mesh, (2.60, 3.25), (ydeck, ydeck + 1.52), (zs + 0.05, zs + 0.54),
                    0.03, "scenery_bowl_blue_cab_heater_blue", uv_scale=0.8)
    add_beveled_box(mesh, (-6.20, -1.65), (ydeck + 0.38, ydeck + 0.45), (zs + 0.05, zs + 0.58),
                    0.02, "scenery_bowl_back_bench_raw_wood_side", uv_scale=0.6)

    # 6. EXPOSED DARK INDUSTRIAL STEEL ROOF TRUSSES, PURLINS, CENTRAL SKYLIGHT & BRIGHT LED HIGH-BAY PANELS
    #    (STRICT RULE #5: ZERO GREEN CEILING NET!)
    sky_hw = 3.60
    y_sky_base = roof_y(sky_hw)

    # Helper to find North Z boundary at any X (clips roof cleanly to slanted CAD footprint!)
    def north_z_at(xv: float) -> float:
        if xv >= ne_sx:
            return zne
        if xv <= nw_cx:
            t = (xv - x0) / max(nw_cx - x0, 1e-6)
            return nw_cz + (znw - nw_cz) * max(0.0, min(1.0, t))
        t = (xv - nw_cx) / max(ne_sx - nw_cx, 1e-6)
        return znw + (zne - znw) * t

    # Solid pitched industrial side roof decks clipped cleanly to slanted hall polygon!
    for side, xa, xb in (("west", x0 - wt, -sky_hw), ("east", sky_hw, x1 + wt)):
        ya, yb = roof_y(xa), roof_y(xb)
        n_steps = 8
        for k in range(n_steps):
            xa_k = xa + (xb - xa) * k / n_steps
            xb_k = xa + (xb - xa) * (k + 1) / n_steps
            ya_k, yb_k = roof_y(xa_k), roof_y(xb_k)
            zn_a, zn_b = north_z_at(xa_k) + wt * 0.6, north_z_at(xb_k) + wt * 0.6
            # Underside + top thickness (0.22 m)
            p_s0 = (xa_k, ya_k, zs - wt)
            p_s1 = (xb_k, yb_k, zs - wt)
            p_n1 = (xb_k, yb_k, zn_b)
            p_n0 = (xa_k, ya_k, zn_a)
            st = mesh.begin_group(f"hall_roof_{side}_{k}_roof_truss_steel")
            # Downward-facing interior ceiling quad
            n_dn = _cross(_sub(p_s1, p_s0), _sub(p_n1, p_s0))
            if n_dn[1] <= 0.0:
                add_quad_pts(mesh, p_s0, p_s1, p_n1, p_n0, uv_scale=0.35)
            else:
                add_quad_pts(mesh, p_s0, p_n0, p_n1, p_s1, uv_scale=0.35)
            # Upward-facing exterior roof cap
            q_s0, q_s1, q_n1, q_n0 = [(p[0], p[1] + 0.22, p[2]) for p in (p_s0, p_s1, p_n1, p_n0)]
            n_up = _cross(_sub(q_s1, q_s0), _sub(q_n1, q_s0))
            if n_up[1] >= 0.0:
                add_quad_pts(mesh, q_s0, q_s1, q_n1, q_n0, uv_scale=0.35)
            else:
                add_quad_pts(mesh, q_s0, q_n0, q_n1, q_s1, uv_scale=0.35)
            mesh.end_group(f"hall_roof_{side}_{k}_roof_truss_steel", st)

    # Central glazed ridge skylight strip (X in [-3.60, +3.60], ShadowCastingMode.Off in Unity!)
    for side, xa, xb in (("west", -sky_hw, 0.0), ("east", 0.0, sky_hw)):
        ya, yb = roof_y(xa), roof_y(xb)
        zna, znb = north_z_at(xa) + 0.15, north_z_at(xb) + 0.15
        p_s0, p_s1, p_n1, p_n0 = (xa, ya, zs), (xb, yb, zs), (xb, yb, znb), (xa, ya, zna)
        st = mesh.begin_group(f"hall_skylight_{side}_skylight_glass")
        n_dn = _cross(_sub(p_s1, p_s0), _sub(p_n1, p_s0))
        if n_dn[1] <= 0.0:
            add_quad_pts(mesh, p_s0, p_s1, p_n1, p_n0, uv_scale=0.45)
        else:
            add_quad_pts(mesh, p_s0, p_n0, p_n1, p_s1, uv_scale=0.45)
        q_s0, q_s1, q_n1, q_n0 = [(p[0], p[1] + 0.07, p[2]) for p in (p_s0, p_s1, p_n1, p_n0)]
        if _cross(_sub(q_s1, q_s0), _sub(q_n1, q_s0))[1] >= 0.0:
            add_quad_pts(mesh, q_s0, q_s1, q_n1, q_n0, uv_scale=0.45)
        else:
            add_quad_pts(mesh, q_s0, q_n0, q_n1, q_s1, uv_scale=0.45)
        mesh.end_group(f"hall_skylight_{side}_skylight_glass", st)

    # Dark steel ridge beam, skylight curb beams & longitudinal roof purlins (matching user_ref12 dark ceiling framing!)
    add_box_minmax(mesh, (-0.14, 0.14), (yr - 0.12, yr + 0.14), (zs, north_z_at(0.0)), "scenery_ridge_beam_dark_steel", uv_scale=0.6)
    for sx in (-sky_hw, sky_hw):
        add_box_minmax(mesh, (sx - 0.11, sx + 0.11), (y_sky_base - 0.18, y_sky_base + 0.16), (zs, north_z_at(sx)),
                       f"scenery_skycurb_{int(sx + 20)}_dark_steel", uv_scale=0.6)
    for pi, px in enumerate((-8.80, -7.20, -5.60, -4.40, 4.40, 5.60, 7.20, 8.80)):
        py = roof_y(px)
        add_box_minmax(mesh, (px - 0.06, px + 0.06), (py - 0.16, py + 0.02), (zs, north_z_at(px)),
                       f"scenery_roof_purlin_{pi:02d}_dark_steel", uv_scale=0.6)
    for si, sx in enumerate((-2.40, -1.20, 1.20, 2.40)):
        sy = roof_y(sx)
        add_box_minmax(mesh, (sx - 0.038, sx + 0.038), (sy - 0.075, sy + 0.015), (zs, north_z_at(sx)),
                       f"scenery_sky_purlin_{si:02d}_dark_steel", uv_scale=0.8)
    # Transverse skylight mullions (3 per bay)
    n_sky_m = n_bays * 4
    for mi in range(1, n_sky_m):
        if mi % 4 == 0:
            continue
        mz = zs + (zne - zs) * mi / n_sky_m
        _add_beam(mesh, (-sky_hw, y_sky_base - 0.02, mz), (0.0, yr - 0.02, mz), 0.045, 0.070, f"scenery_skymL_{mi:02d}_dark_steel")
        _add_beam(mesh, (0.0, yr - 0.02, mz), (sky_hw, y_sky_base - 0.02, mz), 0.045, 0.070, f"scenery_skymR_{mi:02d}_dark_steel")

    # 10 Full-Span Dark Steel Warren Roof Trusses
    for b in range(n_bays + 1):
        tz = zne - b * bay_len
        if tz > nw_cz:
            tz = nw_cz
        build_warren_roof_truss(mesh, b, tz, x0, x1, ye, yr, sky_hw=sky_hw)

    # 22 BRIGHT GLOWING RECTANGULAR LED HIGH-BAY CEILING PANELS (signature ceiling pattern from user_ref12!)
    led_zs = [float(z) for z in L["lights"]["led_bay_z_centers"]]
    for bi, lz in enumerate(led_zs):
        # Twin longitudinal rows flanking center skylight (X = -4.65 & +4.65 at Y = 6.62 m)
        build_led_highbay_panel(mesh, f"W_{bi:02d}", -4.65, ye - 0.14, lz, w_x=1.65, l_z=0.64)
        build_led_highbay_panel(mesh, f"E_{bi:02d}", 4.65, ye - 0.14, lz, w_x=1.65, l_z=0.64)
        # Central bay high-bay LED strip on alternating bays for crisp bright street/mid-hall illumination (user_ref12!)
        if bi in (0, 2, 4, 6):
            build_led_highbay_panel(mesh, f"C_{bi:02d}", 0.0, ye - 0.14, lz, w_x=1.80, l_z=0.58)

    # 7. TWO UNOBSTRUCTIVE HIGH OLIVE-GREEN ABUS 10000 kp OVERHEAD BRIDGE CRANES (Y = 5.60..6.38 m)
    for cr in L.get("cranes", []):
        build_overhead_crane(
            mesh, cr["id"], float(cr["z_center"]), float(cr["bottom_y"]), float(cr["top_y"]), float(cr["trolley_x"]), half_w
        )


# ==============================================================================
# 2. Rideable Skatepark Zones 1 - 4 (1:1 Matched to user_ref11 CAD + user_ref12)
# ==============================================================================

def build_zone1_north_entry(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    bp_banks: list,
    bp_qtrs: list,
    bp_polys: list,
) -> None:
    """Zone 1 (Z = +20.5..+33.0): NW corner staircase, slanted North turnaround deck + ledge + triangle kicker bank,
    and tall sweeping 2.10 m NE birch quarterpipe beside the double entrance doors (user_ref11 top + user_ref12 bg)."""
    # 1. NW Corner Staircase Room tucked cleanly against the slanted North wall (CAD top-left!)
    stair_box_xz = [(-6.60, 32.32), (-1.40, 30.85), (-1.95, 28.85), (-7.15, 30.32)]
    add_polygon_prism(mesh, stair_box_xz, lambda _x, _z: 2.35, 0.0,
                      "obst_z1_nw_stair_wall_plaster_wall_white", "obst_z1_nw_stair_wall_plaster_wall_white",
                      uv_scale=0.45, blueprint_polys=bp_polys, bp_tag="room")
    # Visible concrete/wood stair flights climbing along outer face of NW staircase alcove
    for si in range(8):
        t0, t1 = si / 8.0, (si + 1) / 8.0
        xa = -5.60 + (-2.20 + 5.60) * t0
        xb = -5.60 + (-2.20 + 5.60) * t1
        za = 29.88 + (28.92 - 29.88) * t0
        zb = 29.88 + (28.92 - 29.88) * t1
        yt = 0.24 * (si + 1)
        dx, dz = xb - xa, zb - za
        l = math.hypot(dx, dz) + 1e-9
        nx, nz = dz / l, -dx / l  # stepping out into the hall (-Z/SW)
        spoly = [(xa, za), (xb, zb), (xb + nx * 0.95, zb + nz * 0.95), (xa + nx * 0.95, za + nz * 0.95)]
        add_polygon_prism(mesh, spoly, lambda _x, _z, h=yt: h, 0.0,
                          f"scenery_z1_nw_step_{si}_concrete_deck", f"scenery_z1_nw_step_{si}_raw_wood_side", uv_scale=0.6)

    # 2. Wide Sweeping NW Turnaround Deck & Curved Corner Quarterpipe (CAD x=104..285, y=95..220)
    # West elevated turnaround deck hugging West wall (X = -10.40..-6.65, Z = +23.0..+29.0, Y = 1.45 m)
    nw_deck_xz = [(-10.40, 23.00), (-6.65, 23.00), (-6.65, 27.60), (-1.40, 26.10), (-1.90, 28.85), (-7.15, 30.32), (-9.00, 32.95), (-10.40, 28.60)]
    add_polygon_prism(mesh, nw_deck_xz, lambda _x, _z: 1.45, 0.0,
                      "obst_z1_nw_turn_deck_birch_plywood", "obst_z1_nw_turn_deck_raw_wood_side",
                      uv_scale=0.45, blueprint_polys=bp_polys, bp_tag="deck")

    # Smooth concave West turnaround quarterpipe connecting floor (X=-4.65) to NW deck (X=-6.65, Z=+21.5..+24.6)
    add_quarterpipe(
        mesh, splines, "z1_nw_west_qtr",
        axis="z", s_range=(21.50, 24.80),
        toe_u=-4.65, lip_u=-6.65, back_u=-7.20,
        y_bot=0.0, y_top=1.45, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
        bp_qtrs=bp_qtrs,
    )
    # Curved 90-deg NW turnaround corner quarterpipe sweeping from West to North slanted wall!
    add_curved_corner_quarter(
        mesh, splines, "z1_nw_corner_qtr",
        cx=-3.85, cz=24.80, r_lip=2.80, r_toe=0.95,
        ang0_deg=180.0, ang1_deg=95.0,
        h0=1.45, h1=1.45,
        corner_anchor=(-6.65, 27.60),
        n_arc=24, n_prof=24, mat="birch_plywood",
    )

    # Slanted North Flat-Top Ledge / Manual Box along the slanted NW deck (CAD narrow bar at y=102..140!)
    sl_p0, sl_p1 = (-6.45, 27.95), (-0.85, 26.25)
    sdx, sdz = sl_p1[0] - sl_p0[0], sl_p1[1] - sl_p0[1]
    sl = math.hypot(sdx, sdz)
    snx, snz = sdz / sl, -sdx / sl  # pointing South-West toward hall center
    ledge_poly = [
        sl_p0, sl_p1,
        (sl_p1[0] + snx * 0.72, sl_p1[1] + snz * 0.72),
        (sl_p0[0] + snx * 0.72, sl_p0[1] + snz * 0.72),
    ]
    add_polygon_prism(mesh, ledge_poly, lambda _x, _z: 1.95, 1.42,
                      "obst_z1_slanted_ledge_birch_plywood", "obst_z1_slanted_ledge_raw_wood_side",
                      uv_scale=0.55, blueprint_polys=bp_polys, bp_tag="ledge")
    add_steel_angle_edge(mesh, splines, "z1_slanted_ledge_F",
                         (ledge_poly[3][0], 1.95, ledge_poly[3][1]),
                         (ledge_poly[2][0], 1.95, ledge_poly[2][1]),
                         radius=0.024, mat="coping_steel", spline_type="ledge")

    # Triangle-marked angled kicker BANK at East end of slanted ledge (RULE #2: triangle = BANK!)
    # Slopes cleanly from floor/low corner (+1.60, +24.80) up to Y=1.45 m along (-0.85, +26.25)..(+1.80, +27.40)
    k_a = (-0.85, 26.25)
    k_b = (1.80, 27.40)
    k_c = (1.35, 24.45)
    k_d = (-1.15, 25.20)
    def kicker_y(x: float, z: float) -> float:
        # Linear ramp rising along +Z from z=24.6 (y=0.0) to z=26.9 (y=1.45)
        t = (z - (24.85 - 0.14 * x)) / 2.05
        return max(0.0, min(1.45, 1.45 * t))
    add_polygon_prism(mesh, [k_a, k_b, k_c, k_d], kicker_y, 0.0,
                      "obst_z1_north_tri_bank_birch_plywood", "obst_z1_north_tri_bank_raw_wood_side",
                      uv_scale=0.50, blueprint_polys=bp_polys, bp_tag="bank")
    bp_banks.append((k_d, k_c, k_b, k_a))

    # Diagonal North-Center Turnaround Bank/Transition bridging from (+1.80, +27.40) to NE pier (+5.15, +29.00)
    nc_poly = [(1.80, 27.40), (4.65, 29.00), (2.70, 29.55), (-1.40, 30.85), (-1.90, 28.85), (-0.85, 26.25)]
    add_polygon_prism(mesh, nc_poly, lambda _x, _z: 1.55, 0.0,
                      "obst_z1_north_center_deck_birch_plywood", "obst_z1_north_center_deck_raw_wood_side",
                      uv_scale=0.45, blueprint_polys=bp_polys, bp_tag="deck")
    # Smooth diagonal bank rising from street floor onto North-Center deck
    nc_bank = [(1.35, 24.45), (4.20, 26.20), (4.65, 29.00), (1.80, 27.40)]
    def nc_bank_y(x: float, z: float) -> float:
        # Distance from bottom edge (1.35,24.45)->(4.20,26.20) to top edge (1.80,27.40)->(4.65,29.00)
        z_bot = 24.45 + 0.614 * (x - 1.35)
        t = (z - z_bot) / 2.85
        return max(0.0, min(1.55, 1.55 * t))
    add_polygon_prism(mesh, nc_bank, nc_bank_y, 0.0,
                      "obst_z1_nc_rollin_bank_birch_plywood", "obst_z1_nc_rollin_bank_raw_wood_side",
                      uv_scale=0.50, blueprint_polys=bp_polys, bp_tag="bank")

    # 3. Seamless Continuous Wavy East-Wall Quarterpipe extending smoothly into Tall 2.10 m NE Entrance Quarter!
    #    (Built continuously in Zone 2 from Z=+1.20 to Z=+27.10 with zero seam; add clean door cheek at Z=+27.1..+28.2!)
    add_bank(
        mesh, "z1_ne_door_cheek",
        axis="x", s_range=(9.35, 10.40),
        toe_u=28.25, lip_u=27.10, back_u=26.90,
        y_bot=0.0, y_top=2.10, material="raw_wood_side", knuckle_segs=4,
    )


def add_wavy_east_quarterpipe(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    z_start: float,
    z_end: float,
    x_wall: float,
    n_z: int = 88,
    n_prof: int = 28,
    bp_qtrs: list | None = None,
) -> None:
    """Long sweeping wavy birch East-wall quarterpipe hugging tall frosted bay windows (user_ref11 + user_ref12 right!)."""
    def profile_params(z: float) -> Tuple[float, float, float]:
        # Smooth organic wavy silhouette matching CAD East quarterpipe (Z = +1.20 .. +27.10)
        # Seamlessly sweeps from flared South street entry -> undulating mid-street -> tall 2.10 m NE entrance quarter!
        t = (z - z_start) / max(z_end - z_start, 1e-6)
        wave = 0.36 * math.sin(t * math.pi * 2.6 + 0.30) + 0.16 * math.cos(t * math.pi * 4.5)
        flare_s = 0.62 * math.exp(-((t / 0.14) ** 2))
        ne_blend = max(0.0, min(1.0, (z - 20.50) / 3.50))
        ne_smooth = ne_blend * ne_blend * (3.0 - 2.0 * ne_blend)
        h = (1.44 + 0.14 * math.sin(t * math.pi * 2.2 + 0.5)) * (1.0 - ne_smooth) + 2.10 * ne_smooth
        lip_x = (x_wall - 0.92 - 0.22 * flare_s - 0.16 * wave) * (1.0 - ne_smooth) + (x_wall - 1.05) * ne_smooth
        run = max(1.65, h * 1.22 + 0.20 * flare_s) * (1.0 - ne_smooth) + 2.25 * ne_smooth
        toe_x = lip_x - run
        return toe_x, lip_x, h

    def surf_pt(iz: int, ip: int) -> Tuple[float, float, float]:
        z = z_start + (z_end - z_start) * iz / n_z
        toe_x, lip_x, h = profile_params(z)
        run = lip_x - toe_x
        R = max(h * 1.02, (run * run + h * h) / (2.0 * h))
        th_max = math.acos(max(-1.0, min(1.0, (R - h) / R)))
        arc_run = R * math.sin(th_max)
        th = th_max * ip / n_prof
        x = toe_x + (R * math.sin(th)) * (run / max(arc_run, 1e-6))
        y = R * (1.0 - math.cos(th))
        return (x, y, z)

    st = mesh.begin_group("obst_z2_east_wavy_qtr_birch_plywood")
    for iz in range(n_z):
        for ip in range(n_prof):
            p00 = surf_pt(iz, ip)
            p10 = surf_pt(iz + 1, ip)
            p11 = surf_pt(iz + 1, ip + 1)
            p01 = surf_pt(iz, ip + 1)
            n = _cross(_sub(p10, p00), _sub(p11, p00))
            if n[1] >= 0.0:
                add_quad_pts(mesh, p00, p10, p11, p01, uv_scale=0.50)
            else:
                add_quad_pts(mesh, p00, p01, p11, p10, uv_scale=0.50)
        # Rear flat deck between wavy lip and East wall
        la, lb = surf_pt(iz, n_prof), surf_pt(iz + 1, n_prof)
        wa, wb = (x_wall, la[1], la[2]), (x_wall, lb[1], lb[2])
        n_d = _cross(_sub(lb, la), _sub(wb, la))
        if n_d[1] >= 0.0:
            add_quad_pts(mesh, la, lb, wb, wa, uv_scale=0.50)
        else:
            add_quad_pts(mesh, la, wa, wb, lb, uv_scale=0.50)
    mesh.end_group("obst_z2_east_wavy_qtr_birch_plywood", st)

    # End caps at z_start and z_end
    st_s = mesh.begin_group("obst_z2_east_wavy_qtr_side_raw_wood_side")
    for end_iz, want_neg_z in ((0, True), (n_z, False)):
        pts_2d = [(surf_pt(end_iz, ip)[0], surf_pt(end_iz, ip)[1]) for ip in range(n_prof + 1)]
        z_val = surf_pt(end_iz, 0)[2]
        pts_2d.append((x_wall, pts_2d[-1][1]))
        pts_2d.append((x_wall, 0.0))
        pts_2d = _ensure_ccw_2d(pts_2d)
        for i0, i1, i2 in _ear_clip_2d(pts_2d):
            a = (pts_2d[i0][0], pts_2d[i0][1], z_val)
            b = (pts_2d[i1][0], pts_2d[i1][1], z_val)
            c = (pts_2d[i2][0], pts_2d[i2][1], z_val)
            nz_s = _cross(_sub(b, a), _sub(c, a))[2]
            if (nz_s < 0.0) == want_neg_z:
                add_tri_pts(mesh, a, b, c, uv_scale=0.50)
            else:
                add_tri_pts(mesh, a, c, b, uv_scale=0.50)
    mesh.end_group("obst_z2_east_wavy_qtr_side_raw_wood_side", st_s)

    # Continuous curved 24-seg round steel coping + GrindSplines along wavy lip (skip vertical wallride slot Z=21.58..23.08!)
    r_pipe = 0.036
    step_sp = 4
    for iz in range(n_z):
        pa = surf_pt(iz, n_prof)
        pb = surf_pt(iz + 1, n_prof)
        zm = 0.5 * (pa[2] + pb[2])
        if 21.58 <= zm <= 23.08:
            continue
        c0 = (pa[0] - r_pipe * 0.20, pa[1] - r_pipe * 0.25, pa[2])
        c1 = (pb[0] - r_pipe * 0.20, pb[1] - r_pipe * 0.25, pb[2])
        mesh.add_cylinder(c0, c1, radius=r_pipe, segments=24, group_name="coping_z2_east_wavy_coping_steel")

    for iz in range(0, n_z, step_sp):
        iz2 = min(n_z, iz + step_sp)
        pa = surf_pt(iz, n_prof)
        pb = surf_pt(iz2, n_prof)
        zm = 0.5 * (pa[2] + pb[2])
        if 21.58 <= zm <= 23.08:
            continue
        splines.append({
            "id": f"z2_east_wavy_coping_{iz:02d}",
            "type": "coping",
            "p0": [round(pa[0], 4), round(pa[1], 4), round(pa[2], 4)],
            "p1": [round(pb[0], 4), round(pb[1], 4), round(pb[2], 4)],
        })

    if bp_qtrs is not None:
        for iz in range(0, n_z, 6):
            iz2 = min(n_z, iz + 6)
            t0, l0, _ = profile_params(z_start + (z_end - z_start) * iz / n_z)
            t1, l1, _ = profile_params(z_start + (z_end - z_start) * iz2 / n_z)
            za = z_start + (z_end - z_start) * iz / n_z
            zb = z_start + (z_end - z_start) * iz2 / n_z
            bp_qtrs.append(((t0, za), (t1, zb), (l1, zb), (l0, za)))

    return profile_params


def add_east_tall_vertical_wallride(
    mesh: MeshBuilder, splines: List[Dict[str, Any]], z_center: float, half_w: float, x_wall: float,
    toe_x: float, vert_x: float, y_vert_start: float = 2.05, y_top: float = 4.52
) -> None:
    """Signature TALL NARROW VERTICAL WOODEN WALLRIDE EXTENSION rising SEAMLESSLY out of the wavy East-wall
    quarterpipe and shooting straight up between two tall frosted bay windows (exact hero feature in user_ref12 right!)."""
    z0, z1 = z_center - half_w, z_center + half_w
    n_seg = 28

    # Smooth circular transition starting FLUSH at toe_x and reaching vertical FLUSH at vert_x (zero protruding flap!)
    run = vert_x - toe_x
    curve: List[Tuple[float, float]] = []
    for i in range(n_seg + 1):
        th = (math.pi * 0.5) * i / n_seg
        x = toe_x + run * math.sin(th)
        y = y_vert_start * (1.0 - math.cos(th))
        curve.append((x, y))
    curve.append((vert_x, y_top))
    curve.append((x_wall, y_top))
    curve.append((x_wall, 0.0))

    add_extruded_profile(
        mesh, curve, axis="z", s0=z0, s1=z1,
        group_name="obst_z2_east_tall_wallride_birch_plywood",
        side_group="obst_z2_east_tall_wallride_side_raw_wood_side",
        uv_scale=0.50, cap_ends=True,
    )
    # Crisp structural timber framing strips flanking the vertical wallride column above quarterpipe lip
    for fz in (z0 - 0.04, z1 + 0.04):
        add_box_minmax(mesh, (vert_x - 0.03, x_wall), (y_vert_start - 0.30, y_top + 0.04), (fz - 0.04, fz + 0.04),
                       "scenery_z2_wallride_frame_raw_wood_side", uv_scale=0.8)
    # Dark steel coping bar across top edge of vertical wallride (Y = 4.52 m) + GrindSpline
    add_steel_angle_edge(mesh, splines, "z2_east_wallride_top",
                         (vert_x, y_top, z0), (vert_x, y_top, z1),
                         radius=0.036, mat="dark_steel", spline_type="coping")


def build_zone2_street_plaza(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    bp_banks: list,
    bp_qtrs: list,
    bp_polys: list,
) -> None:
    """Zone 2 (Z = +4.2..+22.0): Photo-matched street plaza from user_ref12 + CAD user_ref11!
    Elevated 0.85 m birch deck, 5-stair set, sloped steel down-rail, low tapered left kerb,
    sweeping left quarterpipe, long kinked sloped birch down-hubba ledge, wide East slope bank,
    SE tick-marked curved transition, and wavy East-wall quarterpipe + tall narrow vertical wallride!"""
    yp = 0.85

    # 1. Main Elevated Birch Street Deck (Y = 0.85 m, Z = +7.00..+15.50, X = -8.65..+1.85)
    add_box_minmax(mesh, (-8.65, 1.85), (0.0, yp), (7.00, 15.50), "obst_z2_street_deck_birch_plywood", uv_scale=0.45)
    bp_polys.append(("deck", [(-8.65, 7.00), (1.85, 7.00), (1.85, 15.50), (-8.65, 15.50)]))

    # 2. Wide Long Sloping East Birch Bank descending from 0.85 m deck to East floor corridor (Z=+9.60..+17.50, zero overlap w/ SE qtr!)
    e_slope_xz = [(1.85, 9.60), (5.12, 9.60), (4.65, 17.50), (1.85, 17.50)]
    def east_slope_y(x: float, z: float) -> float:
        x_toe = 5.12 - (5.12 - 4.65) * max(0.0, min(1.0, (z - 9.60) / 7.90))
        t = (x_toe - x) / max(x_toe - 1.85, 1e-6)
        return max(0.0, min(yp, yp * t))
    add_polygon_prism(mesh, e_slope_xz, east_slope_y, 0.0,
                      "obst_z2_east_slope_bank_birch_plywood", "obst_z2_east_slope_bank_raw_wood_side",
                      uv_scale=0.45, blueprint_polys=bp_polys, bp_tag="bank")

    # 3. South-East Tick-Marked Concave Quarterpipe Transition (Z=+6.80..+9.60, clean join w/ East slope, RULE #3!)
    add_quarterpipe(
        mesh, splines, "z2_se_plaza_qtr",
        axis="z", s_range=(6.80, 9.60),
        toe_u=3.65, lip_u=1.85, back_u=1.60,
        y_bot=0.0, y_top=yp, n_seg=24,
        material="birch_plywood", side_material="raw_wood_side",
        coping_r=0.030, bp_qtrs=bp_qtrs,
    )
    # Smooth corner wedge connecting East slope bank (Z=+9.60) seamlessly to SE quarterpipe toe
    e_join_xz = [(3.65, 9.60), (5.12, 9.60), (3.65, 6.80)]
    add_polygon_prism(mesh, e_join_xz, lambda x, z: max(0.0, min(yp * 0.45, yp * 0.45 * max(0.0, (z - 6.80) / 2.80) * max(0.0, (5.12 - x) / 1.47))), 0.0,
                      "obst_z2_se_join_birch_plywood", "obst_z2_se_join_raw_wood_side", uv_scale=0.45)

    # 4. South Edge of Street Deck (CAD y=560..625): West 3-stair drop + LARGE CENTER TRIANGLE BANK + Angled Hip Bank!
    # West 3-stair drop (X = -8.65..-5.50, Z = +6.00..+7.00)
    for st in range(3):
        za = 7.00 - (st + 1) * 0.34
        zb = 7.00 - st * 0.34
        yt = yp * (2 - st) / 3.0
        if yt > 0.02:
            add_box_minmax(mesh, (-8.65, -5.50), (0.0, yt), (za, zb), f"obst_z2_south_3stair_{st}_birch_plywood", uv_scale=0.55)
            add_box_minmax(mesh, (-8.65, -5.50), (yt - 0.02, yt + 0.002), (za - 0.005, za + 0.025),
                           f"scenery_z2_south_3stair_nose_{st}_dark_steel", uv_scale=1.0)
    # Center Large Triangle-Marked South BANK (X = -5.50..-0.60, Z = +4.80..+7.00, RULE #2!)
    add_bank(
        mesh, "z2_south_tri_bank",
        axis="x", s_range=(-5.50, -0.60),
        toe_u=4.80, lip_u=7.00, back_u=7.30,
        y_bot=0.0, y_top=yp, material="birch_plywood", knuckle_segs=6,
        bp_banks=bp_banks,
    )
    # Angled SE Corner Hip Bank bridging south triangle bank to SE quarterpipe (CAD x=232..278, y=575..632!)
    hip_s_xz = [(-0.60, 7.00), (1.85, 7.00), (0.95, 4.55), (-0.60, 4.80)]
    def hip_s_y(x: float, z: float) -> float:
        t = (z - 4.65) / 2.35
        return max(0.0, min(yp, yp * t))
    add_polygon_prism(mesh, hip_s_xz, hip_s_y, 0.0,
                      "obst_z2_south_hip_bank_birch_plywood", "obst_z2_south_hip_bank_raw_wood_side",
                      uv_scale=0.48, blueprint_polys=bp_polys, bp_tag="bank")

    # 5. HERO 5-STAIR SET descending NORTH (+Z) from Street Deck (user_ref12 dead center + CAD y=342..383!)
    #    X in [-2.25, +0.60], Z in [+15.50, +17.55], 5 crisp steps (0.17 m rise x 0.41 m tread!)
    sx0, sx1 = -2.25, 0.60
    n_steps = 5
    step_d = 0.41
    for st in range(n_steps):
        za = 15.50 + st * step_d
        zb = za + step_d
        yt = yp * (n_steps - st - 1) / n_steps
        if yt > 0.02:
            add_box_minmax(mesh, (sx0, sx1), (0.0, yt), (za, zb), f"obst_z2_5stair_tread_{st}_birch_plywood", uv_scale=0.55)
            add_box_minmax(mesh, (sx0, sx1), (yt - 0.022, yt + 0.002), (zb - 0.025, zb + 0.004),
                           f"scenery_z2_5stair_nose_{st}_dark_steel", uv_scale=1.0)
    # Top stair edge steel nosing at Z = +15.50
    add_box_minmax(mesh, (sx0, sx1), (yp - 0.022, yp + 0.002), (15.48, 15.52), "scenery_z2_5stair_topnose_dark_steel", uv_scale=1.0)
    bp_polys.append(("stairs", [(sx0, 15.50), (sx1, 15.50), (sx1, 17.55), (sx0, 17.55)]))

    # 6. LEFT OF 5-STAIR: Low Tapered Steel-Edged Kerb/Ledge + Triangle Bank (user_ref12 center-left + CAD!)
    kerb_xz = [(-2.90, 15.35), (-2.25, 15.35), (-2.25, 17.70), (-2.80, 17.70)]
    def kerb_y(x: float, z: float) -> float:
        t = max(0.0, min(1.0, (z - 15.50) / 2.20))
        return (yp + 0.24) * (1.0 - t) + 0.34 * t
    add_polygon_prism(mesh, kerb_xz, kerb_y, 0.0,
                      "obst_z2_left_kerb_concrete_deck", "obst_z2_left_kerb_side_raw_wood_side",
                      uv_scale=0.60, blueprint_polys=bp_polys, bp_tag="ledge")
    add_steel_angle_edge(mesh, splines, "z2_left_kerb_E", (-2.25, yp + 0.24, 15.50), (-2.25, 0.34, 17.70),
                         radius=0.022, mat="coping_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z2_left_kerb_W", (-2.90, yp + 0.24, 15.50), (-2.80, 0.34, 17.70),
                         radius=0.022, mat="coping_steel", spline_type="ledge")

    # Small Triangle-Marked BANK immediately West of kerb (X = -4.95..-2.90, Z = +15.50..+17.55, RULE #2!)
    add_bank(
        mesh, "z2_left_stair_tri_bank",
        axis="x", s_range=(-4.95, -2.90),
        toe_u=17.55, lip_u=15.50, back_u=15.10,
        y_bot=0.0, y_top=yp, material="birch_plywood", knuckle_segs=5,
        bp_banks=bp_banks,
    )

    # 7. LEFT FOREGROUND SWEEPING BIRCH QUARTERPIPE + WEST CORRIDOR TRIANGLE BANK + WEST WALL LEDGE (user_ref12 far-left + CAD!)
    # Sweeping birch quarterpipe sitting cleanly on West half of street deck (Z=+13.6..+16.5) facing East (+X) — signature user_ref12 left!
    add_quarterpipe(
        mesh, splines, "z2_left_fg_qtr",
        axis="z", s_range=(13.60, 16.50),
        toe_u=-4.55, lip_u=-6.50, back_u=-7.25,
        y_bot=yp, y_top=yp + 1.05, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
        coping_r=0.036, bp_qtrs=bp_qtrs,
    )
    # Smooth front cheek descending cleanly onto street floor at Z=+15.5..+16.5
    add_box_minmax(mesh, (-7.25, -4.95), (0.0, yp), (15.50, 16.50), "obst_z2_left_fg_base_raw_wood_side", uv_scale=0.50)
    # Exact CAD North-Facing West Corridor Triangle BANK (X=-8.65..-7.25, Z=+15.20..+17.55 -> RULE #2, V pointing North/South!)
    add_bank(
        mesh, "z2_west_corridor_tri_bank",
        axis="x", s_range=(-8.65, -7.25),
        toe_u=17.55, lip_u=15.20, back_u=14.60,
        y_bot=0.0, y_top=yp, material="birch_plywood", knuckle_segs=4,
        bp_banks=bp_banks,
    )
    # Long West-Wall Manual Ledge / Pad (CAD x=104..128, y=260..392 -> X = -8.65..-7.40, Z = +17.55..+21.50, H = 0.46 m)
    add_beveled_box(mesh, (-8.65, -7.40), (0.0, 0.46), (17.55, 21.50), 0.018, "obst_z2_west_manual_ledge_birch_plywood", uv_scale=0.55)
    add_steel_angle_edge(mesh, splines, "z2_west_manual_ledge_E", (-7.40, 0.46, 17.55), (-7.40, 0.46, 21.50),
                         radius=0.024, mat="coping_steel", spline_type="ledge")
    bp_polys.append(("ledge", [(-8.65, 17.55), (-7.40, 17.55), (-7.40, 21.50), (-8.65, 21.50)]))

    # 8. HERO RIGHT-OF-STAIRS CRISP SLOPED STEEL DOWN-RAIL / BARRIER (user_ref12 center-right!)
    rail_x = 0.64
    bar_zy = [(14.55, yp), (15.50, yp), (17.55, 0.0), (17.55, 0.52), (15.50, 1.38), (14.55, 1.38)]
    add_extruded_profile(mesh, bar_zy, axis="x", s0=rail_x - 0.030, s1=rail_x + 0.030,
                         group_name="obst_z2_downrail_blade_dark_steel", side_group="obst_z2_downrail_blade_dark_steel",
                         uv_scale=0.70, cap_ends=True)
    add_steel_angle_edge(mesh, splines, "z2_downrail_flat", (rail_x, 1.40, 14.55), (rail_x, 1.40, 15.50),
                         radius=0.034, mat="coping_steel", spline_type="rail")
    add_steel_angle_edge(mesh, splines, "z2_downrail_slope", (rail_x, 1.40, 15.50), (rail_x, 0.54, 17.55),
                         radius=0.034, mat="coping_steel", spline_type="rail")
    add_box_minmax(mesh, (rail_x - 0.042, rail_x + 0.042), (0.0, 0.54), (17.52, 17.60), "scenery_z2_downrail_post_dark_steel", uv_scale=1.0)

    # 9. HERO LONG WIDE KINKED SLOPED BIRCH DOWN-HUBBA LEDGE (user_ref12 right foreground + CAD y=340..532!)
    #    Section A: Flat upper hubba (Z = +8.50..+12.80, X = +1.42..+2.28, Y = 1.34 m)
    #    Section B: Kinked long sloped down-hubba flush with bank toe (Z = +12.80..+17.50, descending Y = 1.34 -> 0.48 m!)
    hub_a_xz = [(1.42, 8.50), (2.28, 8.50), (2.28, 12.80), (1.42, 12.80)]
    add_polygon_prism(mesh, hub_a_xz, lambda _x, _z: yp + 0.49, 0.0,
                      "obst_z2_hubba_flat_birch_plywood", "obst_z2_hubba_flat_raw_wood_side",
                      uv_scale=0.55, blueprint_polys=bp_polys, bp_tag="ledge")
    hub_b_xz = [(1.42, 12.80), (2.28, 12.80), (2.66, 17.50), (1.80, 17.50)]
    def hub_b_y(_x: float, z: float) -> float:
        t = max(0.0, min(1.0, (z - 12.80) / (17.50 - 12.80)))
        return (yp + 0.49) * (1.0 - t) + 0.48 * t
    add_polygon_prism(mesh, hub_b_xz, hub_b_y, 0.0,
                      "obst_z2_hubba_slope_birch_plywood", "obst_z2_hubba_slope_raw_wood_side",
                      uv_scale=0.55, blueprint_polys=bp_polys, bp_tag="ledge")
    y_hf = yp + 0.49
    add_steel_angle_edge(mesh, splines, "z2_hubba_flat_W", (1.42, y_hf, 8.50), (1.42, y_hf, 12.80), radius=0.026, mat="dark_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z2_hubba_flat_E", (2.28, y_hf, 8.50), (2.28, y_hf, 12.80), radius=0.026, mat="dark_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z2_hubba_slope_W", (1.42, y_hf, 12.80), (1.80, 0.48, 17.50), radius=0.026, mat="dark_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z2_hubba_slope_E", (2.28, y_hf, 12.80), (2.66, 0.48, 17.50), radius=0.026, mat="dark_steel", spline_type="ledge")

    # 10. HERO EAST-WALL SEAMLESS LONG SWEEPING WAVY BIRCH QUARTERPIPE (Z = +1.20..+27.10)
    #     + FLUSH TALL NARROW VERTICAL WALLRIDE (Z = +22.33, rising straight up between Bay 0 & Bay 1 frosted windows — exact user_ref12!)
    prof_fn = add_wavy_east_quarterpipe(mesh, splines, z_start=1.20, z_end=27.10, x_wall=10.40, n_z=108, n_prof=28, bp_qtrs=bp_qtrs)
    wr_toe, wr_lip, wr_h = prof_fn(22.33)
    add_east_tall_vertical_wallride(
        mesh, splines, z_center=22.33, half_w=0.72, x_wall=10.40,
        toe_x=wr_toe, vert_x=wr_lip, y_vert_start=max(wr_h + 0.15, 2.05), y_top=4.56,
    )


def build_zone3_clubhouse_buehne_funbox(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    bp_banks: list,
    bp_polys: list,
) -> None:
    """Zone 3 (Z = -11.6..+4.7): Built-in West clubhouse rooms & wooden spectator mezzanine gallery (user_ref11 + user_ref12 left),
    rideable West deck with CAD triangle banks, Bühne ~12 m² manual stage pad, and LARGE MID-EAST MULTI-BANK PYRAMID FUNBOX
    with BANKS on all triangle faces and ZERO SPINE!"""
    x_w = -10.40
    y_gal = 1.25

    # 1. CONTINUOUS WEST-WALL WOODEN SPECTATOR MEZZANINE GALLERY & BUILT-IN CLUBHOUSE ROOMS (X = -10.40..-8.65)
    #    Matches user_ref12 left wall wooden railing + CAD rooms (Lager ~53 m², Treppenhaus, WC, Jugendraum, Shop, Theke)!
    # North street spectator gallery walkway (Z = +5.60..+23.00, Y = 1.25 m) w/ open stud framing & double mezzanine railing!
    add_box_minmax(mesh, (x_w, -8.65), (y_gal - 0.08, y_gal), (5.60, 23.00), "obst_z3_west_gallery_deck_raw_wood_side", uv_scale=0.5)
    add_box_minmax(mesh, (x_w, -8.92), (0.0, y_gal - 0.08), (5.60, 23.00), "obst_z3_west_gallery_under_raw_wood_side", uv_scale=0.5)
    for k in range(13):
        sz = 6.20 + k * 1.38
        add_box_minmax(mesh, (-8.92, -8.65), (0.0, y_gal - 0.08), (sz - 0.045, sz + 0.045),
                       f"scenery_wgal_stud_{k:02d}_raw_wood_side", uv_scale=0.8)
        add_box_minmax(mesh, (-8.75, -8.67), (y_gal, y_gal + 0.98), (sz - 0.04, sz + 0.04),
                       f"scenery_wgal_post_{k:02d}_raw_wood_side", uv_scale=0.8)
    add_box_minmax(mesh, (-8.92, -8.65), (0.60, 0.66), (5.60, 23.00), "scenery_wgal_shelf_raw_wood_side", uv_scale=0.6)
    add_box_minmax(mesh, (-8.76, -8.66), (y_gal + 0.48, y_gal + 0.54), (5.60, 23.00), "scenery_wgal_midr_raw_wood_side", uv_scale=0.6)
    add_beveled_box(mesh, (-8.78, -8.65), (y_gal + 0.94, y_gal + 1.02), (5.60, 23.00), 0.02, "scenery_wgal_topr_raw_wood_side", uv_scale=0.6)

    # Mid-West Clubhouse Rooms Frontage (Z = -11.60..+5.60, X = -10.40..-8.20):
    #   - Z = -0.40..+5.60: Lager (~53 m² zone) timber/plaster wall beneath elevated West deck
    #   - Z = -6.00..-0.40: Treppenhaus (~10 m²) / WC (2.5 m²) / Jugendraum (~105 m²) framed frontage + upper mezzanine rail
    #   - Z = -11.60..-6.00: Lager / Shop (~12 m²) / Theke (~15 m²) skatehall bar counter, display window & spectator bench!
    add_box_minmax(mesh, (x_w, -8.25), (0.0, 2.38), (-11.60, 5.60), "obst_z3_clubhouse_body_plaster_wall_white", uv_scale=0.42)
    add_box_minmax(mesh, (x_w, -8.20), (2.38, 2.52), (-11.60, 5.60), "obst_z3_clubhouse_mezz_deck_raw_wood_side", uv_scale=0.50)
    bp_polys.append(("room", [(x_w, -11.60), (-8.25, -11.60), (-8.25, 5.60), (x_w, 5.60)]))
    # Upper wooden mezzanine spectator railing atop the clubhouse rooms (Y = 2.52..3.52 m, visible along West wall!)
    for k in range(13):
        sz = -11.20 + k * 1.38
        add_box_minmax(mesh, (-8.32, -8.24), (2.52, 3.50), (sz - 0.04, sz + 0.04),
                       f"scenery_club_post_{k:02d}_raw_wood_side", uv_scale=0.8)
    add_box_minmax(mesh, (-8.33, -8.23), (3.00, 3.06), (-11.60, 5.60), "scenery_club_midr_raw_wood_side", uv_scale=0.6)
    add_beveled_box(mesh, (-8.35, -8.21), (3.46, 3.54), (-11.60, 5.60), 0.02, "scenery_club_topr_raw_wood_side", uv_scale=0.6)
    # Recessed Shop & Theke bar counter + glazed showcase window (Z = -11.10..-6.40)
    add_beveled_box(mesh, (-8.30, -7.75), (0.95, 1.04), (-10.90, -6.50), 0.02, "scenery_theke_counter_birch_plywood", uv_scale=0.6)
    add_box_minmax(mesh, (-8.28, -7.90), (0.0, 0.95), (-10.90, -6.50), "scenery_theke_apron_raw_wood_side", uv_scale=0.55)
    add_box_minmax(mesh, (-8.26, -8.18), (1.06, 2.12), (-10.70, -6.70), "scenery_theke_window_glass_blocks", uv_scale=0.75)
    # Framed clubhouse interior doors for WC, Treppenhaus, Jugendraum & Lager
    for di, dz in enumerate((-4.60, -2.10, 2.20)):
        add_box_minmax(mesh, (-8.26, -8.18), (0.0, 2.08), (dz - 0.48, dz + 0.48), f"scenery_club_door_{di}_raw_wood_side", uv_scale=0.6)
        add_box_minmax(mesh, (-8.25, -8.15), (0.0, 2.12), (dz - 0.54, dz - 0.48), f"scenery_club_jambL_{di}_dark_steel", uv_scale=0.8)
        add_box_minmax(mesh, (-8.25, -8.15), (0.0, 2.12), (dz + 0.48, dz + 0.54), f"scenery_club_jambR_{di}_dark_steel", uv_scale=0.8)
        add_box_minmax(mesh, (-8.25, -8.15), (2.06, 2.14), (dz - 0.54, dz + 0.54), f"scenery_club_hdr_{di}_dark_steel", uv_scale=0.8)

    # 2. RIDEABLE MID-WEST BIRCH DECK + CAD SOUTH-FACING TRIANGLE BANKS (CAD x=104..255, y=585..815 -> Z = -5.15..+3.50!)
    y_mw = 1.00
    add_box_minmax(mesh, (-8.20, -1.70), (0.0, y_mw), (-0.45, 3.50), "obst_z3_midwest_deck_birch_plywood", uv_scale=0.45)
    bp_polys.append(("deck", [(-8.20, -0.45), (-1.70, -0.45), (-1.70, 3.50), (-8.20, 3.50)]))
    # Smooth North roll-in bank cleanly clearing Zone 2's West 3-stair (Z = +3.50..+4.90 -> zero overlap!)
    add_bank(
        mesh, "z3_midwest_north_bank",
        axis="x", s_range=(-8.20, -5.50),
        toe_u=4.90, lip_u=3.50, back_u=3.20,
        y_bot=0.0, y_top=y_mw, material="birch_plywood", knuckle_segs=4,
    )
    # Twin beveled manual pads flanking South lip of mid-west deck (exact match to CAD twin boxes at y=712..740!)
    for tag, bx0, bx1 in (("W", -8.15, -7.05), ("E", -2.75, -1.65)):
        add_beveled_box(mesh, (bx0, bx1), (y_mw, y_mw + 0.36), (-1.35, -0.15), 0.018,
                        f"obst_z3_mw_pad_{tag}_birch_plywood", uv_scale=0.55)
        add_steel_angle_edge(mesh, splines, f"z3_mw_pad_{tag}_inner",
                             (bx1 if tag == "W" else bx0, y_mw + 0.36, -1.35),
                             (bx1 if tag == "W" else bx0, y_mw + 0.36, -0.15),
                             radius=0.022, mat="coping_steel", spline_type="ledge")
    # Wide South-Facing CAD TRIANGLE-MARKED BANKS descending smoothly to the open Jugendraum flatground (Z = -5.15..-0.45, RULE #2!)
    add_bank(
        mesh, "z3_mw_south_main_bank",
        axis="x", s_range=(-7.25, -2.55),
        toe_u=-5.15, lip_u=-0.45, back_u=-0.15,
        y_bot=0.0, y_top=y_mw, material="birch_plywood", knuckle_segs=6,
        bp_banks=bp_banks,
    )
    # Angled side hip bank wings flanking the main south bank (exact CAD triangles at x=104..132 & x=228..258!)
    wing_w_xz = [(-8.20, -0.45), (-7.25, -0.45), (-7.25, -5.15), (-8.20, -5.15)]
    add_polygon_prism(mesh, wing_w_xz, lambda _x, z: max(0.0, min(y_mw, y_mw * (z + 5.15) / 4.70)), 0.0,
                      "obst_z3_mw_wingW_bank_birch_plywood", "obst_z3_mw_wingW_raw_wood_side", uv_scale=0.50)
    wing_e_xz = [(-2.55, -0.45), (-1.70, -0.45), (-1.15, -5.15), (-2.55, -5.15)]
    add_polygon_prism(mesh, wing_e_xz, lambda _x, z: max(0.0, min(y_mw, y_mw * (z + 5.15) / 4.70)), 0.0,
                      "obst_z3_mw_wingE_bank_birch_plywood", "obst_z3_mw_wingE_raw_wood_side", uv_scale=0.50)

    # 3. BÜHNE (~12 m²) — Crisp Raised Birch Stage Manual Pad right beside Mid-East Funbox (CAD x=245..285, y=710..775)
    buehne_xz = [(-0.75, -3.70), (1.10, -3.70), (1.10, -0.45), (-0.15, -0.45)]
    add_polygon_prism(mesh, buehne_xz, lambda _x, _z: 0.42, 0.0,
                      "obst_z3_buehne_stage_birch_plywood", "obst_z3_buehne_stage_raw_wood_side",
                      uv_scale=0.52, blueprint_polys=bp_polys, bp_tag="ledge")
    add_steel_angle_edge(mesh, splines, "z3_buehne_west", (-0.75, 0.42, -3.70), (-0.15, 0.42, -0.45),
                         radius=0.024, mat="coping_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z3_buehne_south", (-0.75, 0.42, -3.70), (1.10, 0.42, -3.70),
                         radius=0.024, mat="coping_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z3_buehne_north", (-0.15, 0.42, -0.45), (1.10, 0.42, -0.45),
                         radius=0.024, mat="coping_steel", spline_type="ledge")

    # 4. HERO MID-EAST MULTI-BANK PYRAMID FUNBOX (CAD x=264..445, y=720..885 -> X = +1.30..+10.40, Z = -8.40..-0.40)
    #    STRICT RULES #2 & #4: EVERY TRIANGLE FACE = SMOOTH FLAT/KNUCKLED BANK! ZERO SPINES ANYWHERE!
    yf = 1.15
    z_fn, z_ftn, z_fts, z_fs = -0.40, -2.90, -6.00, -8.40
    x_fw, x_fwt, x_fet, x_fe = 1.30, 2.75, 9.25, 10.40

    # Center Flat Birch Tabletop Deck (X = +2.75..+9.25, Z = -6.00..-2.90, Y = 1.15 m)
    add_box_minmax(mesh, (x_fwt, x_fet), (0.0, yf), (z_fts, z_ftn), "obst_z3_funbox_deck_birch_plywood", uv_scale=0.45)
    bp_polys.append(("deck", [(x_fwt, z_fts), (x_fet, z_fts), (x_fet, z_ftn), (x_fwt, z_ftn)]))

    # North Triangle-Marked BANKS (3 contiguous smooth birch banks rising from Z=-0.40 -> -2.90, RULE #2!)
    for tag, xa, xb in (("N1", x_fwt, 5.10), ("N2", 5.10, 7.35), ("N3", 7.35, x_fet)):
        add_bank(
            mesh, f"z3_funbox_bank_{tag}",
            axis="x", s_range=(xa, xb),
            toe_u=z_fn, lip_u=z_ftn, back_u=z_ftn - 0.35,
            y_bot=0.0, y_top=yf, material="birch_plywood", knuckle_segs=6,
            bp_banks=bp_banks,
        )

    # South Triangle-Marked BANKS (3 mirrored smooth birch banks descending from Z=-6.00 -> -8.40, RULE #2!)
    for tag, xa, xb in (("S1", x_fwt, 5.10), ("S2", 5.10, 7.35), ("S3", 7.35, x_fet)):
        add_bank(
            mesh, f"z3_funbox_bank_{tag}",
            axis="x", s_range=(xa, xb),
            toe_u=z_fs, lip_u=z_fts, back_u=z_fts + 0.35,
            y_bot=0.0, y_top=yf, material="birch_plywood", knuckle_segs=6,
            bp_banks=bp_banks,
        )

    # West Faceted Pyramid Hip BANKS (3-facet triangle hip facing -X, exact CAD x=264..290, y=720..885!)
    # Center straight West bank (Z = -6.00..-2.90)
    add_bank(
        mesh, "z3_funbox_bank_Wmid",
        axis="z", s_range=(z_fts, z_ftn),
        toe_u=x_fw, lip_u=x_fwt, back_u=x_fwt + 0.30,
        y_bot=0.0, y_top=yf, material="birch_plywood", knuckle_segs=5,
        bp_banks=bp_banks,
    )
    # NW faceted corner hip triangle bank (connects (x_fwt, z_ftn) peak cleanly down to (x_fw, z_ftn), (x_fw+0.45, z_fn+0.55), (x_fwt, z_fn)!)
    nw_hip = [(x_fwt, z_ftn), (x_fwt, z_fn), (x_fw + 0.55, z_fn + 0.85), (x_fw, z_ftn)]
    def nw_hip_y(x: float, z: float) -> float:
        tx = max(0.0, min(1.0, (x - x_fw) / (x_fwt - x_fw)))
        tz = max(0.0, min(1.0, (z_fn - z) / (z_fn - z_ftn)))
        return yf * min(tx, tz)
    add_polygon_prism(mesh, nw_hip, nw_hip_y, 0.0,
                      "obst_z3_funbox_hipNW_birch_plywood", "obst_z3_funbox_hipNW_raw_wood_side",
                      uv_scale=0.48, blueprint_polys=bp_polys, bp_tag="bank")

    # SW faceted corner hip triangle bank
    sw_hip = [(x_fwt, z_fts), (x_fw, z_fts), (x_fw + 0.55, z_fs - 0.85), (x_fwt, z_fs)]
    def sw_hip_y(x: float, z: float) -> float:
        tx = max(0.0, min(1.0, (x - x_fw) / (x_fwt - x_fw)))
        tz = max(0.0, min(1.0, (z - z_fs) / (z_fts - z_fs)))
        return yf * min(tx, tz)
    add_polygon_prism(mesh, sw_hip, sw_hip_y, 0.0,
                      "obst_z3_funbox_hipSW_birch_plywood", "obst_z3_funbox_hipSW_raw_wood_side",
                      uv_scale=0.48, blueprint_polys=bp_polys, bp_tag="bank")

    # Far-East Wall-Hugging Angled Bank Wallride (X = +9.25..+10.40, Z = -8.40..-0.40, matching CAD chevron at East wall!)
    add_bank(
        mesh, "z3_funbox_east_wallbank",
        axis="z", s_range=(z_fts, z_ftn),
        toe_u=x_fet, lip_u=x_fe, back_u=x_fe,
        y_bot=yf, y_top=yf + 0.85, material="birch_plywood", knuckle_segs=0,
    )
    add_box_minmax(mesh, (x_fet, x_fe), (0.0, yf), (z_fts, z_ftn), "obst_z3_funbox_east_base_raw_wood_side", uv_scale=0.5)
    add_bank(mesh, "z3_funbox_east_bankN", axis="x", s_range=(x_fet, x_fe), toe_u=z_fn, lip_u=z_ftn, back_u=z_ftn - 0.2,
             y_bot=0.0, y_top=yf, material="birch_plywood", knuckle_segs=4)
    add_bank(mesh, "z3_funbox_east_bankS", axis="x", s_range=(x_fet, x_fe), toe_u=z_fs, lip_u=z_fts, back_u=z_fts + 0.2,
             y_bot=0.0, y_top=yf, material="birch_plywood", knuckle_segs=4)

    # Center Longitudinal Flat-to-Down Grind Rail / Ledge across Funbox Deck & South Bank (exact CAD center bar!)
    rx = 5.10
    r_zy = [(z_ftn, yf), (z_fts, yf), (z_fs + 0.15, 0.0), (z_fs + 0.15, 0.44), (z_fts, yf + 0.42), (z_ftn, yf + 0.42)]
    add_extruded_profile(mesh, r_zy, axis="x", s0=rx - 0.07, s1=rx + 0.07,
                         group_name="obst_z3_funbox_crail_coffin_black", side_group="obst_z3_funbox_crail_dark_steel",
                         uv_scale=0.65, cap_ends=True)
    add_steel_angle_edge(mesh, splines, "z3_funbox_rail_flat", (rx, yf + 0.42, z_ftn), (rx, yf + 0.42, z_fts),
                         radius=0.032, mat="coping_steel", spline_type="rail")
    add_steel_angle_edge(mesh, splines, "z3_funbox_rail_down", (rx, yf + 0.42, z_fts), (rx, 0.44, z_fs + 0.15),
                         radius=0.032, mat="coping_steel", spline_type="rail")

    # East-Center Stepped Manual Hubba Box on Funbox Deck (exact CAD inner strip X = +7.35..+8.45!)
    add_beveled_box(mesh, (7.35, 8.45), (yf, yf + 0.38), (z_fts, z_ftn), 0.018, "obst_z3_funbox_hubba_birch_plywood", uv_scale=0.55)
    add_steel_angle_edge(mesh, splines, "z3_funbox_hubba_W", (7.35, yf + 0.38, z_fts), (7.35, yf + 0.38, z_ftn),
                         radius=0.024, mat="coping_steel", spline_type="ledge")
    add_steel_angle_edge(mesh, splines, "z3_funbox_hubba_E", (8.45, yf + 0.38, z_fts), (8.45, yf + 0.38, z_ftn),
                         radius=0.024, mat="coping_steel", spline_type="ledge")


def build_zone4_south_banks_transitions(
    mesh: MeshBuilder,
    splines: List[Dict[str, Any]],
    y_deck: float,
    bp_banks: list,
    bp_qtrs: list,
    bp_polys: list,
) -> None:
    """Zone 4 (Z = -19.2..-11.6): Exact 4-Bay CAD South Approach rising to the 1.85 m Bowl Deck:
      - Bay 1 (West): Large TRIANGLE-MARKED BANK (RULE #2!)
      - Bay 2 (Center-West): Tick-marked CONCAVE QUARTERPIPE TRANSITION (RULE #3!)
      - Bay 3 (Center-East): Large TRIANGLE-MARKED BANK (RULE #2!)
      - Bay 4 (East): Tick-marked CONCAVE QUARTERPIPE TRANSITION (RULE #3!)
      - Far-East Corridor + Angled Corner Access Staircase & Doorway Railing (CAD + ref01!)"""
    # 1. Bay 1 (West Large Triangle BANK: X = -10.40..-5.50, Z = -17.05..-11.75 -> Y = 0.0..1.85 m!)
    add_bank(
        mesh, "z4_west_tri_bank",
        axis="x", s_range=(-10.40, -5.50),
        toe_u=-11.75, lip_u=-17.05, back_u=-18.25,
        y_bot=0.0, y_top=y_deck, material="birch_plywood", knuckle_segs=10,
        bp_banks=bp_banks,
    )

    # 2. Bay 2 (Center-West Tick-Marked CONCAVE QUARTERPIPE TRANSITION: X = -5.50..-1.30, Z = -17.75..-14.65!)
    add_quarterpipe(
        mesh, splines, "z4_cw_transition_qtr",
        axis="x", s_range=(-5.50, -1.30),
        toe_u=-14.65, lip_u=-17.45, back_u=-18.25,
        y_bot=0.0, y_top=y_deck, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=True, coping_mat="coping_steel", coping_r=0.040,
        bp_qtrs=bp_qtrs,
    )

    # 3. Bay 3 (Center-East Large Triangle BANK: X = -1.30..+2.65, Z = -17.65..-11.75 -> Y = 0.0..1.85 m!)
    add_bank(
        mesh, "z4_ce_tri_bank",
        axis="x", s_range=(-1.30, 2.65),
        toe_u=-11.75, lip_u=-17.65, back_u=-18.25,
        y_bot=0.0, y_top=y_deck, material="birch_plywood", knuckle_segs=10,
        bp_banks=bp_banks,
    )

    # 4. Bay 4 (East Tick-Marked CONCAVE QUARTERPIPE TRANSITION: X = +2.65..+8.15, Z = -19.20..-16.10!)
    add_quarterpipe(
        mesh, splines, "z4_east_transition_qtr",
        axis="x", s_range=(2.65, 8.15),
        toe_u=-16.10, lip_u=-18.90, back_u=-19.45,
        y_bot=0.0, y_top=y_deck, n_seg=28,
        material="birch_plywood", side_material="raw_wood_side",
        add_coping=True, coping_mat="dark_steel", coping_r=0.040,
        bp_qtrs=bp_qtrs,
    )

    # 5. Far-East Corridor Staircase climbing from floor Y=0.0 up to Bowl Deck Y=1.85 m (CAD x=415..445, y=1175..1215!)
    n_st = 9
    for st in range(n_st):
        za = -21.20 - st * 0.28
        zb = za - 0.28
        yt = y_deck * (st + 1) / n_st
        add_box_minmax(mesh, (8.25, 10.35), (0.0, yt), (zb, za), f"obst_z4_east_stair_{st}_raw_wood_side", uv_scale=0.60)
    bp_polys.append(("stairs", [(8.25, -23.72), (10.35, -23.72), (10.35, -21.20), (8.25, -21.20)]))
    # Wooden safety railing along East doorway recess (ref01 far left!)
    rx = 9.95
    for pi in range(6):
        rz = -23.40 + pi * 1.05
        add_box_minmax(mesh, (rx - 0.04, rx + 0.04), (0.0, 1.15), (rz - 0.04, rz + 0.04),
                       f"scenery_bowl_erail_post_{pi}_raw_wood_side", uv_scale=0.8)
    for ry in (0.45, 0.80, 1.12):
        add_box_minmax(mesh, (rx - 0.05, rx + 0.05), (ry - 0.035, ry + 0.035), (-23.50, -18.10),
                       f"scenery_bowl_erail_bar_{int(ry * 100)}_raw_wood_side", uv_scale=0.6)


# ==============================================================================
# 3. Zone 5: Real Organic Multi-Lobe Concave Concrete Bowl + Central Volcano
#    (Matched 1:1 to user_ref11 bottom + ref01 + ref07!)
# ==============================================================================

def _catmull_rom_closed(ctrl: Sequence[Tuple[float, float]], samples_per_seg: int = 8) -> np.ndarray:
    n = len(ctrl)
    out = []
    for i in range(n):
        p0 = ctrl[(i - 1) % n]
        p1 = ctrl[i]
        p2 = ctrl[(i + 1) % n]
        p3 = ctrl[(i + 2) % n]
        for k in range(samples_per_seg):
            t = k / samples_per_seg
            t2, t3 = t * t, t * t * t
            x = 0.5 * (
                2.0 * p1[0]
                + (-p0[0] + p2[0]) * t
                + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
            )
            z = 0.5 * (
                2.0 * p1[1]
                + (-p0[1] + p2[1]) * t
                + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3
            )
            out.append((x, z))
    return np.array(out, dtype=np.float64)


def _signed_distance_polygon(pts_grid: np.ndarray, poly: np.ndarray) -> np.ndarray:
    a = poly
    b = np.roll(poly, -1, axis=0)
    ab = b - a
    ab_len2 = np.sum(ab * ab, axis=1) + 1e-12

    N = len(pts_grid)
    min_d2 = np.full(N, 1e18, dtype=np.float64)
    inside = np.zeros(N, dtype=bool)
    chunk = 4096
    for s0 in range(0, N, chunk):
        s1 = min(N, s0 + chunk)
        P = pts_grid[s0:s1]
        px, pz = P[:, 0:1], P[:, 1:2]
        ax, az = a[:, 0][None, :], a[:, 1][None, :]
        bx, bz = b[:, 0][None, :], b[:, 1][None, :]
        cond = (az > pz) != (bz > pz)
        x_int = ax + (pz - az) * (bx - ax) / np.where(np.abs(bz - az) > 1e-12, bz - az, 1e-12)
        inside[s0:s1] = (np.sum(cond & (px < x_int), axis=1) % 2) == 1
        apx, apz = px - ax, pz - az
        t = np.clip((apx * ab[:, 0][None, :] + apz * ab[:, 1][None, :]) / ab_len2[None, :], 0.0, 1.0)
        dx = apx - t * ab[:, 0][None, :]
        dz = apz - t * ab[:, 1][None, :]
        min_d2[s0:s1] = np.min(dx * dx + dz * dz, axis=1)
    d = np.sqrt(min_d2)
    return np.where(inside, d, -d)


def build_zone5_concrete_bowl(
    mesh: MeshBuilder, splines: List[Dict[str, Any]], y_deck: float
) -> Tuple[np.ndarray, Tuple[float, float, float, float]]:
    """Zone 5 (Z = -31.0..-18.0): Real concave organic multi-lobe concrete bowl matching user_ref11 bottom!
    - Dual West lobes (-X) separated by protruding peninsula hip w/ flush checkered ceramic pool tiles & medallion
    - Deep sweeping East pocket (+X) bulging out toward South-East corner
    - Smooth circular 4.10 m diameter central volcano/mound bump rising from the flatbottom (+0.65, -24.65)
    - Central South back-wall concrete tombstone extension (3.10 m)
    - Continuous 24-segment round steel pool coping & closed-loop GrindSplines!
    """
    # Exact CAD bowl coping control polygon (traced directly from grid_bot_half.png y=1104..1348, CCW in X,Z!):
    # (-X = West dual lobes, +X = East deep pocket, +Z = North toward banks, -Z = South back wall)
    bowl_ctrl = [
        # North-West Lobe (upper-left on CAD!)
        (-7.75, -19.65),
        (-5.60, -18.75),
        (-3.20, -19.30),
        # Sweeping North wall toward East pocket
        (-0.55, -20.10),
        (2.40, -20.45),
        (5.15, -21.05),
        # Deep East Pocket bulging boldly South-East!
        (6.05, -22.65),
        (6.25, -24.55),
        (7.75, -26.25),
        (8.55, -27.85),
        (7.65, -29.45),
        (5.60, -30.15),
        # South Back Wall (tombstone sits centered near X=-0.15, Z=-30.25!)
        (2.70, -30.10),
        (1.00, -30.08),
        (-0.15, -30.32),
        (-1.30, -30.08),
        (-3.65, -30.12),
        # South-West Lobe (lower-left on CAD!)
        (-6.75, -30.05),
        (-7.45, -28.65),
        (-6.55, -27.00),
        (-7.70, -25.10),
        (-7.35, -23.75),
        # Protruding West Peninsula Hip jutting Eastward between the two West lobes!
        (-5.30, -23.50),
        (-3.55, -23.25),
        (-3.00, -22.70),  # Peninsula rounded nose!
        (-3.50, -22.10),
        (-5.45, -21.95),
        (-7.45, -21.45),
    ]
    lip_poly = _catmull_rom_closed(bowl_ctrl, samples_per_seg=8)  # 224 razor-smooth lip points!

    # High-resolution seamless unified bowl + deck surface mesh (240 x 192 -> ~8.5 cm cell pitch!)
    x_min, x_max = -10.38, 10.38
    z_min, z_max = -30.98, -18.00
    nx, nz = 240, 192
    xs = np.linspace(x_min, x_max, nx + 1)
    zs = np.linspace(z_min, z_max, nz + 1)
    XX, ZZ = np.meshgrid(xs, zs)
    pts_flat = np.column_stack([XX.ravel(), ZZ.ravel()])

    sdf = _signed_distance_polygon(pts_flat, lip_poly).reshape(XX.shape)

    # Smooth waterfall floor depth: shallow NW/SW lobes (Y = 0.24 m -> 1.61 m deep),
    # smooth rounded waterfall into deep sweeping East/SE pocket (Y = 0.04 m -> 1.81 m deep) (ref01!)
    w_deep = (1.0 / (1.0 + np.exp(-(XX + 0.80) * 0.90))) * (1.0 / (1.0 + np.exp((ZZ + 22.80) * 0.85)))
    y_floor = 0.24 - 0.20 * w_deep

    # True circular concave BMX pool bowl transition inside bowl (sdf > 0):
    depth = y_deck - y_floor
    r_tr = 1.08 * depth
    u = np.clip(sdf / r_tr, 0.0, 1.0)
    q = 1.0 - u
    s = 0.98
    h_above_floor = (1.0 - np.sqrt(np.maximum(0.0, 1.0 - (q * s) ** 2))) / (1.0 - math.sqrt(1.0 - s ** 2))
    YY_bowl = np.where(sdf > 0.0, y_floor + depth * h_above_floor, y_deck)

    # CENTRAL CIRCULAR VOLCANO / MOUND BUMP rising smoothly out of the bowl flatbottom (EXPLICIT RULE #6!)
    # Exact CAD center: (+0.65, -24.65), outer radius = 2.05 m (4.10 m diam), crown ring radius = 0.46 m!
    volc_cx, volc_cz = 0.65, -24.65
    volc_r_out, volc_r_in = 2.05, 0.46
    volc_h = 0.70  # rises smoothly from flatbottom (~0.08 m) to rounded flat crown (~0.78 m)
    rv = np.sqrt((XX - volc_cx) ** 2 + (ZZ - volc_cz) ** 2)
    # Smooth C1 concave-skirt volcano profile: flat crown for r <= r_in, cosine bell down to 0 at r = r_out
    vt = np.clip((volc_r_out - rv) / (volc_r_out - volc_r_in), 0.0, 1.0)
    h_volc = volc_h * (0.5 - 0.5 * np.cos(vt * math.pi)) ** 1.35
    # Subtle concentric crown ring groove at r = 0.46 m (matches CAD double circle!)
    ring_groove = 0.018 * np.exp(-(((rv - volc_r_in) / 0.06) ** 2))
    flat_blend = np.clip((u - 0.55) / 0.35, 0.0, 1.0)
    flat_blend = flat_blend * flat_blend * (3.0 - 2.0 * flat_blend)
    YY = YY_bowl + (h_volc - ring_groove) * flat_blend

    # Runtime mathematical assertions proving TRUE concave BMX bowl + circular volcano geometry!
    ix_deep = int(np.argmin(np.abs(xs - 4.2)))
    iz_deep = int(np.argmin(np.abs(zs - (-26.8))))
    y_deep_val = float(YY[iz_deep, ix_deep])
    assert y_deep_val < y_deck - 1.55, f"Deep East pocket too high: YY={y_deep_val:.4f}"

    ix_nw = int(np.argmin(np.abs(xs - (-5.3))))
    iz_nw = int(np.argmin(np.abs(zs - (-20.4))))
    y_nw_val = float(YY[iz_nw, ix_nw])
    assert y_nw_val < y_deck - 1.25, f"NW lobe too high: YY={y_nw_val:.4f}"

    ix_v = int(np.argmin(np.abs(xs - volc_cx)))
    iz_v = int(np.argmin(np.abs(zs - volc_cz)))
    y_volc_peak = float(YY[iz_v, ix_v])
    assert 0.65 <= y_volc_peak <= 0.92, f"Central volcano peak out of range: YY={y_volc_peak:.4f}"

    mid_wall_mask = (sdf > 0.0) & (np.abs(u - 0.5) < 0.03)
    assert np.any(mid_wall_mask), "No mid-wall points found!"
    max_mid_ratio = float(np.max((YY_bowl[mid_wall_mask] - y_floor[mid_wall_mask]) / depth[mid_wall_mask]))
    assert max_mid_ratio < 0.35, f"Bowl wall not concave at u=0.5! ratio={max_mid_ratio:.4f}"

    outside_mask = sdf < -0.25
    assert np.any(outside_mask), "No outside deck points!"
    max_out_err = float(np.max(np.abs(YY[outside_mask] - y_deck)))
    assert max_out_err < 1e-4, f"Outside bowl deck not flat: err={max_out_err:.6f}"

    print(
        f"[Zone5 Bowl Assert OK] deepEast(+4.2,-26.8): YY={y_deep_val:.3f}m (depth={y_deck-y_deep_val:.3f}m) | "
        f"nwLobe(-5.3,-20.4): YY={y_nw_val:.3f}m | volcano(+0.65,-24.65): peak={y_volc_peak:.3f}m | "
        f"mid-wall concave ratio={max_mid_ratio:.4f} (<0.35) | outside deck err={max_out_err:.6f}m"
    )

    # Smooth analytical gradient normals
    dx_step = (x_max - x_min) / nx
    dz_step = (z_max - z_min) / nz
    dYdx = np.gradient(YY, dx_step, axis=1)
    dYdz = np.gradient(YY, dz_step, axis=0)
    NX, NY, NZ = -dYdx, np.ones_like(YY), -dYdz
    nlen = np.sqrt(NX * NX + NY * NY + NZ * NZ) + 1e-12
    NX /= nlen; NY /= nlen; NZ /= nlen

    v_grid = np.empty((nz + 1, nx + 1), dtype=np.int64)
    uv_s = 0.34
    for iz in range(nz + 1):
        for ix in range(nx + 1):
            x, y, z = float(XX[iz, ix]), float(YY[iz, ix]), float(ZZ[iz, ix])
            v_grid[iz, ix] = mesh.add_vertex((x, y, z), (float(NX[iz, ix]), float(NY[iz, ix]), float(NZ[iz, ix])), (x * uv_s, z * uv_s))

    bowl_tris: List[Tuple[int, int, int]] = []
    birch_front_tris: List[Tuple[int, int, int]] = []

    for iz in range(nz):
        for ix in range(nx):
            x_c = 0.25 * (XX[iz, ix] + XX[iz, ix + 1] + XX[iz + 1, ix + 1] + XX[iz + 1, ix])
            z_c = 0.25 * (ZZ[iz, ix] + ZZ[iz, ix + 1] + ZZ[iz + 1, ix + 1] + ZZ[iz + 1, ix])
            # Cut out the Far-East doorway access corridor (X > +8.15, Z > -23.70) so stairs climb cleanly from floor Y=0.0!
            if x_c > 8.15 and z_c > -23.70:
                continue
            # Also skip Bay 4 East transition cut-in (X > +2.65, Z > -19.20) where Bay 4 quarterpipe slopes up!
            if x_c > 2.65 and z_c > -19.20:
                continue
            i00, i10 = int(v_grid[iz, ix]), int(v_grid[iz, ix + 1])
            i11, i01 = int(v_grid[iz + 1, ix + 1]), int(v_grid[iz + 1, ix])
            if abs(YY[iz, ix + 1] - YY[iz + 1, ix]) < abs(YY[iz, ix] - YY[iz + 1, ix + 1]):
                t1, t2 = (i00, i01, i10), (i10, i01, i11)
            else:
                t1, t2 = (i00, i01, i11), (i00, i11, i10)
            s_c = 0.25 * (sdf[iz, ix] + sdf[iz, ix + 1] + sdf[iz + 1, ix + 1] + sdf[iz + 1, ix])
            if z_c > -18.55 and s_c <= 0.0:
                birch_front_tris.append(t1); birch_front_tris.append(t2)
            else:
                bowl_tris.append(t1); bowl_tris.append(t2)

    for gname, tlist in (
        ("obst_z5_bowl_interior_concrete_bowl", bowl_tris),
        ("obst_z5_bowl_front_birch_birch_plywood", birch_front_tris),
    ):
        st = mesh.begin_group(gname)
        for a, b, c in tlist:
            mesh.add_triangle(a, b, c)
        mesh.end_group(gname, st)

    # Vertical retaining concrete edge walls sealing the East doorway corridor & Bay 4 step cleanly down to floor Y=0.0!
    add_box_minmax(mesh, (8.05, 8.25), (0.0, y_deck), (-23.80, -19.15), "obst_z5_east_retain_wall_concrete_deck", uv_scale=0.50)
    add_box_minmax(mesh, (2.55, 2.75), (0.0, y_deck), (-19.25, -18.00), "obst_z5_bay4_side_wall_raw_wood_side", uv_scale=0.50)

    # 2. Central South Back-Wall Concrete Tombstone Extension (X = -1.25..+0.95, rising cleanly to Y = 3.10 m, ref01 & ref07!)
    add_quarterpipe(
        mesh, splines, "z5_bowl_tombstone",
        axis="x", s_range=(-1.25, 0.95),
        toe_u=-28.35, lip_u=-30.25, back_u=-30.98,
        y_bot=0.04, y_top=3.10, n_seg=32,
        material="concrete_bowl", side_material="concrete_bowl",
        add_coping=True, coping_mat="coping_steel", coping_r=0.044,
    )
    for side, sx0, sx1 in (("L", -1.65, -1.25), ("R", 0.95, 1.35)):
        add_bank(
            mesh, f"z5_tomb_cheek_{side}",
            axis="z", s_range=(-30.98, -29.95),
            toe_u=sx0 if side == "L" else sx1,
            lip_u=sx1 if side == "L" else sx0,
            back_u=sx1 if side == "L" else sx0,
            y_bot=y_deck, y_top=2.30,
            material="concrete_bowl", side_material="concrete_bowl", knuckle_segs=4,
        )

    # 3. Continuous 24-Segment Round Steel Pool Coping around entire organic bowl rim + ~72 closed-loop GrindSplines!
    M = len(lip_poly)
    r_pipe = 0.044
    for k in range(M):
        p0, p1 = lip_poly[k], lip_poly[(k + 1) % M]
        mx, mz = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        if -1.30 <= mx <= 1.00 and mz < -29.60:
            continue
        mesh.add_cylinder((float(p0[0]), y_deck - 0.008, float(p0[1])),
                          (float(p1[0]), y_deck - 0.008, float(p1[1])),
                          radius=r_pipe, segments=24, group_name="coping_z5_bowl_pool_coping_steel")

    step = 3
    for k in range(0, M, step):
        p0, p1 = lip_poly[k], lip_poly[(k + step) % M]
        mx, mz = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        if -1.30 <= mx <= 1.00 and mz < -29.60:
            continue
        splines.append({
            "id": f"z5_bowl_coping_{k:03d}",
            "type": "coping",
            "p0": [round(float(p0[0]), 4), round(y_deck, 4), round(float(p0[1]), 4)],
            "p1": [round(float(p1[0]), 4), round(y_deck, 4), round(float(p1[1]), 4)],
        })

    # 4. Iconic 0.14 m Black-and-White Checkered Ceramic Pool Tile Stripe hugging the TRUE Concave West Peninsula Wall (ref01!)
    def _sample_bowl(qx: float, qz: float) -> Tuple[float, Tuple[float, float, float]]:
        fx, fz = (qx - x_min) / dx_step, (qz - z_min) / dz_step
        ix = max(0, min(nx - 1, int(math.floor(fx))))
        iz = max(0, min(nz - 1, int(math.floor(fz))))
        tx, tz = max(0.0, min(1.0, fx - ix)), max(0.0, min(1.0, fz - iz))
        w00, w10, w01, w11 = (1 - tx) * (1 - tz), tx * (1 - tz), (1 - tx) * tz, tx * tz
        yv = w00 * YY[iz, ix] + w10 * YY[iz, ix + 1] + w01 * YY[iz + 1, ix] + w11 * YY[iz + 1, ix + 1]
        nxv = w00 * NX[iz, ix] + w10 * NX[iz, ix + 1] + w01 * NX[iz + 1, ix] + w11 * NX[iz + 1, ix + 1]
        nyv = w00 * NY[iz, ix] + w10 * NY[iz, ix + 1] + w01 * NY[iz + 1, ix] + w11 * NY[iz + 1, ix + 1]
        nzv = w00 * NZ[iz, ix] + w10 * NZ[iz, ix + 1] + w01 * NZ[iz + 1, ix] + w11 * NZ[iz + 1, ix + 1]
        return float(yv), _norm3((float(nxv), float(nyv), float(nzv)))

    # Select points along the North-facing wall of the West Peninsula Hip (facing +Z into NW lobe, visible looking South in ref01!)
    tile_pts: List[Tuple[float, float, float, float]] = []
    for k in range(M):
        px, pz = float(lip_poly[k][0]), float(lip_poly[k][1])
        if -6.90 <= px <= -3.30 and -22.50 <= pz <= -21.45:
            p_prev, p_next = lip_poly[(k - 1) % M], lip_poly[(k + 1) % M]
            tx, tz = float(p_next[0] - p_prev[0]), float(p_next[1] - p_prev[1])
            tl = math.hypot(tx, tz) + 1e-9
            # Test both perpendiculars to pick the one pointing INSIDE the bowl (sdf > 0)
            n1x, n1z = -tz / tl, tx / tl
            if _sample_bowl(px + 0.18 * n1x, pz + 0.18 * n1z)[0] < y_deck - 0.05:
                inx, inz = n1x, n1z
            else:
                inx, inz = -n1x, -n1z
            if inz > 0.25:
                tile_pts.append((px, pz, inx, inz))

    if len(tile_pts) >= 2:
        tile_pts.sort(key=lambda pt: pt[0])
        n_vrows = 4
        y_tbot, y_ttop = y_deck - 0.195, y_deck - 0.052
        relief = 0.012
        tile_rows: List[List[Tuple[float, float, float]]] = []
        for rv in range(n_vrows + 1):
            y_targ = y_tbot + (y_ttop - y_tbot) * (rv / n_vrows)
            row_pts = []
            for px, pz, inx, inz in tile_pts:
                d_lo, d_hi = 0.0, 0.45
                for _ in range(18):
                    d_mid = 0.5 * (d_lo + d_hi)
                    ym, _ = _sample_bowl(px + d_mid * inx, pz + d_mid * inz)
                    if ym > y_targ:
                        d_lo = d_mid
                    else:
                        d_hi = d_mid
                d_sol = 0.5 * (d_lo + d_hi)
                sx, sz = px + d_sol * inx, pz + d_sol * inz
                sy, sn = _sample_bowl(sx, sz)
                row_pts.append((sx + sn[0] * relief, sy + sn[1] * relief, sz + sn[2] * relief))
            tile_rows.append(row_pts)

        t_start = mesh.begin_group("scenery_z5_peninsula_tiles_bowl_check_tile")
        u_acc = 0.0
        for i in range(len(tile_pts) - 1):
            seg = math.hypot(tile_pts[i + 1][0] - tile_pts[i][0], tile_pts[i + 1][1] - tile_pts[i][1])
            u0, u1 = u_acc * 1.25, (u_acc + seg) * 1.25
            for rv in range(n_vrows):
                v0, v1 = rv / n_vrows, (rv + 1) / n_vrows
                p00, p10 = tile_rows[rv][i], tile_rows[rv][i + 1]
                p11, p01 = tile_rows[rv + 1][i + 1], tile_rows[rv + 1][i]
                # Ensure normal faces +Z (into NW lobe)
                if _cross(_sub(p10, p00), _sub(p11, p00))[2] >= 0.0:
                    add_quad_pts(mesh, p00, p10, p11, p01, custom_uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
                else:
                    add_quad_pts(mesh, p10, p00, p01, p11, custom_uvs=[(u1, v0), (u0, v0), (u0, v1), (u1, v1)])
            u_acc += seg
        mesh.end_group("scenery_z5_peninsula_tiles_bowl_check_tile", t_start)

    # 5. Inlaid Circular Medallion on top of West Peninsula Nose (ref01 & ref07!)
    mesh.add_cylinder((-3.65, y_deck - 0.005, -22.72), (-3.65, y_deck + 0.010, -22.72),
                      radius=0.38, segments=28, group_name="scenery_z5_peninsula_medallion_concrete_deck")

    return lip_poly, (volc_cx, volc_cz, volc_r_out, volc_r_in)


# ==============================================================================
# 4. Geometry Verification, CAD-Comparable Top-Down Blueprint & Export Pipeline
# ==============================================================================

def verify_mesh_and_splines(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    # Strict Rule #4 & #5 audits: ZERO spine groups, ZERO green net groups!
    for gname, _s, _c in mesh.groups:
        low = gname.lower()
        if "spine" in low:
            raise RuntimeError(f"FORBIDDEN SPINE GROUP DETECTED: {gname}")
        if "teal_safety_net" in low or "ceiling_net" in low:
            raise RuntimeError(f"FORBIDDEN CEILING NET GROUP DETECTED: {gname}")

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
          f"{len(splines)} grind splines (max_err={max_err*100:.2f} cm) | ZERO spines, ZERO ceiling net, ZERO outdoor!")


def render_blueprint(
    L: Dict[str, Any],
    splines: List[Dict[str, Any]],
    bp_banks: list,
    bp_qtrs: list,
    bp_polys: list,
    bowl_lip: np.ndarray,
    volcano_info: Tuple[float, float, float, float],
    out_path: str,
) -> None:
    """CAD-comparable top-down blueprint (+Z North=Top, -Z South=Bottom, -X West=Left, +X East=Right)."""
    H = L["hall"]
    x0, x1 = float(H["x"][0]), float(H["x"][1])
    zs, zn = float(H["z_south"]), float(H["z_north_west"])
    zne, nw_cx, nw_cz, ne_sx = float(H["z_north_east"]), float(H["nw_chamfer_x"]), float(H["nw_chamfer_z"]), float(H["ne_slant_x"])
    S = 22.0
    m = 2.4
    W = int((x1 - x0 + 2 * m) * S)
    H_img = int((zn - zs + 2 * m) * S) + 54
    img = Image.new("RGB", (W, H_img), (242, 240, 236))
    dr = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - x0 + m) * S, (zn + m - z) * S + 54)

    # Hall indoor footprint polygon (exact slanted North wall!)
    hall_pts = [to(x0, zs), to(x1, zs), to(x1, zne), to(ne_sx, zne), to(nw_cx, zn), to(x0, nw_cz)]
    dr.polygon(hall_pts, fill=(234, 230, 222), outline=(15, 15, 15), width=6)

    # Structural black pilasters along West & East walls
    bay_len = (zne - zs) / int(H["num_bays"])
    for b in range(int(H["num_bays"]) + 1):
        pz = zne - b * bay_len
        for px in (x0, x1):
            if px < 0 and pz > nw_cz:
                continue
            cx, cy = to(px, pz)
            dr.rectangle([cx - 6, cy - 6, cx + 6, cy + 6], fill=(15, 15, 15))

    # Draw obstacle polygons by tag
    tag_cols = {
        "deck": ((248, 244, 234), (110, 102, 92)),
        "room": ((214, 212, 206), (60, 60, 60)),
        "bank": ((252, 246, 232), (80, 75, 68)),
        "ledge": ((222, 198, 165), (95, 65, 35)),
        "stairs": ((225, 222, 214), (70, 70, 70)),
    }
    for tag, poly in bp_polys:
        fill, outl = tag_cols.get(tag, ((240, 235, 225), (90, 90, 90)))
        dr.polygon([to(px, pz) for px, pz in poly], fill=fill, outline=outl)

    # Draw CAD 'V' triangle marks on ALL bank ramps!
    for toe_a, toe_b, lip_b, lip_a in bp_banks:
        pa, pb, pc, pd = to(*toe_a), to(*toe_b), to(*lip_b), to(*lip_a)
        dr.polygon([pa, pb, pc, pd], fill=(254, 250, 238), outline=(55, 55, 55))
        lip_mid = (0.5 * (pc[0] + pd[0]), 0.5 * (pc[1] + pd[1]))
        dr.line([pa, lip_mid, pb], fill=(120, 70, 30), width=2)

    # Draw CAD hachure tick-marks on ALL quarterpipe transitions!
    for toe_a, toe_b, lip_b, lip_a in bp_qtrs:
        pa, pb, pc, pd = to(*toe_a), to(*toe_b), to(*lip_b), to(*lip_a)
        dr.polygon([pa, pb, pc, pd], fill=(238, 244, 248), outline=(50, 85, 115))
        for k in range(1, 8):
            t = k / 8.0
            lx = pd[0] + (pc[0] - pd[0]) * t
            ly = pd[1] + (pc[1] - pd[1]) * t
            tx = pa[0] + (pb[0] - pa[0]) * t
            ty = pa[1] + (pb[1] - pa[1]) * t
            dr.line([(lx, ly), (lx + (tx - lx) * 0.25, ly + (ty - ly) * 0.25)], fill=(50, 85, 115), width=1)

    # Draw organic concave bowl outline + hachures + central circular volcano!
    lip_px = [to(float(p[0]), float(p[1])) for p in bowl_lip]
    dr.polygon(lip_px, fill=(214, 220, 224), outline=(35, 45, 55))
    dr.line(lip_px + [lip_px[0]], fill=(30, 40, 50), width=3)
    vcx, vcz, vr_out, vr_in = volcano_info
    vx, vy = to(vcx, vcz)
    dr.ellipse([vx - vr_out * S, vy - vr_out * S, vx + vr_out * S, vy + vr_out * S], fill=(234, 236, 238), outline=(70, 78, 86), width=2)
    dr.ellipse([vx - vr_in * S, vy - vr_in * S, vx + vr_in * S, vy + vr_in * S], outline=(50, 58, 66), width=2)

    # Room & feature labels matching CAD plan (ASCII-safe for crisp PIL bitmap font)
    labels = [
        (-9.8, 3.0, "Lager ~53 m2"),
        (-9.8, -2.5, "Treppenhaus / WC"),
        (-9.8, -5.0, "Jugendraum"),
        (-9.8, -9.2, "Shop / Theke"),
        (-0.5, -2.2, "Buehne ~12 m2"),
        (4.0, -4.5, "Multi-Bank Funbox (0 Spine)"),
        (-8.2, -14.5, "BANK"),
        (-3.6, -16.0, "QTR"),
        (0.5, -14.5, "BANK"),
        (5.2, -17.5, "QTR"),
        (7.2, 22.3, "Wallride 4.5m"),
        (-1.2, 16.5, "5-Stair"),
        (2.1, 13.5, "Hubba"),
        (0.2, -24.6, "Volcano"),
    ]
    for lx, lz, txt in labels:
        dr.text(to(lx, lz), txt, fill=(25, 25, 25))

    # Grind splines overlay (Orange=Coping, Red=Ledge, Blue=Rail)
    for sp in splines:
        col = (35, 85, 225) if sp["type"] == "rail" else ((200, 45, 35) if sp["type"] == "ledge" else (215, 115, 20))
        dr.line([to(sp["p0"][0], sp["p0"][2]), to(sp["p1"][0], sp["p1"][2])], fill=col, width=2)

    # Spawn marker
    sp = L["spawn_point"]
    sx, sy = to(sp["x"], sp["z"])
    dr.ellipse([sx - 6, sy - 6, sx + 6, sy + 6], fill=(200, 20, 170))
    dr.text((sx + 8, sy - 6), "Spawn", fill=(140, 0, 110))
    dr.text((10, 10), "Mr. Wilson Skatehalle Kassel - CAD 1:1 Indoor (20.80m x 60-64m) | V=Bank, Ticks=Qtr, 0 Spine, 0 Outdoor", fill=(18, 18, 18))
    dr.text((10, 28), "North (+Z) Top / South Bowl (-Z) Bottom | West (-X) Left / East Windows (+X) Right", fill=(70, 65, 60))
    img.save(out_path)
    print(f"[Blueprint] Saved -> {out_path}")


def _merge_groups_by_material_class(mesh: MeshBuilder) -> MeshBuilder:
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
        buckets.setdefault(f"{prefix}_{mat_key}", []).extend(mesh.indices[start:start + count])

    out = MeshBuilder(mesh.name)
    out.positions = list(mesh.positions)
    out.normals = list(mesh.normals)
    out.uvs = list(mesh.uvs)
    for bkey in sorted(buckets.keys()):
        st = len(out.indices)
        out.indices.extend(buckets[bkey])
        out.groups.append((bkey, st, len(buckets[bkey])))
    return out


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)

    tex_dir = os.path.join(out, "textures")
    if not os.path.exists(os.path.join(tex_dir, "birch_plywood_albedo.png")):
        import generate_textures
        generate_textures.generate_all(tex_dir)

    mesh = MeshBuilder("MrWilsonSkatehalle")
    splines: List[Dict[str, Any]] = []
    bp_banks: list = []
    bp_qtrs: list = []
    bp_polys: list = []
    y_deck = float(L["hall"]["bowl_deck_y"])

    print("[MrWilson] Building CAD indoor architectural shell (20.80m x 60-64m), dark steel roof trusses & 22 LED high-bay panels...")
    build_hall_architecture(mesh, L)
    print("[MrWilson] Building Zone 1 (North entry, slanted turnaround, NW stairs & tall NE quarter)...")
    build_zone1_north_entry(mesh, splines, bp_banks, bp_qtrs, bp_polys)
    print("[MrWilson] Building Zone 2 (user_ref12 Street Plaza: 5-stair, down-rail, sloped hubba, wavy East quarter & tall 4.48m wallride)...")
    build_zone2_street_plaza(mesh, splines, bp_banks, bp_qtrs, bp_polys)
    print("[MrWilson] Building Zone 3 (West clubhouse rooms/mezzanine, Bühne & Mid-East Multi-Bank Funbox — ZERO spine!)...")
    build_zone3_clubhouse_buehne_funbox(mesh, splines, bp_banks, bp_polys)
    print("[MrWilson] Building Zone 4 (South dual CAD triangle banks & dual tick-marked concave transitions)...")
    build_zone4_south_banks_transitions(mesh, splines, y_deck, bp_banks, bp_qtrs, bp_polys)
    print("[MrWilson] Building Zone 5 (Real organic multi-lobe concave concrete bowl + circular central volcano + pool coping)...")
    bowl_lip, volcano_info = build_zone5_concrete_bowl(mesh, splines, y_deck)

    mesh.smooth_curved_normals(angle_deg=40.0, group_prefixes=("obst_", "coping_", "rail_"))
    verify_mesh_and_splines(mesh, splines)

    merged = _merge_groups_by_material_class(mesh)
    print(f"[MrWilson] Merged draw groups: {len(mesh.groups)} -> {len(merged.groups)} crisp material batches!")

    render_blueprint(L, splines, bp_banks, bp_qtrs, bp_polys, bowl_lip, volcano_info, os.path.join(out, "mr_wilson_blueprint.png"))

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


if __name__ == "__main__":
    main()
