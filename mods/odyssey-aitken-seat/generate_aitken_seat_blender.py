"""Blender 5.3 Generator for the Overhauled Odyssey Mike Aitken Mid Pivotal Seat Pack.

Rebuilt 1:1 from 5 real reference photos (31928-31932) and exact MashBox SDK
BMX_Seat_Vanilla_Bean.fbx bounds (pivot at (0, 0, 0) Pivotal boss):
  Unity X: [-0.0675, +0.0675] m (135 mm wide smooth semicircular rear!)
  Unity Y: [-0.0340, +0.0288] m (plush curved Mid profile + nylon Pivotal boss)
  Unity Z: [-0.1100, +0.1295] m (239.5 mm length, nose +Z, tail -Z)

3 Variants (single shared FBX mesh, strict BMX_Seat SDK 512/512/256 <= 1 MB per item):
  - BMX_Seat_Odyssey_AitkenMid_Black   (cf. 31928/31929/31930: deep diamond waffle + diagonal AITKEN/ODYSSEY + Kevlar skirt)
  - BMX_Seat_Odyssey_AitkenMid_Brown   (classic saddle brown quilted vinyl + Kevlar skirt)
  - BMX_Seat_Odyssey_AitkenWolf_Black  (cf. 31931/31932: Nightwolf fur artwork + golden crescent eyes on woven ballistic canvas, NO quilt!)
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\odyssey-aitken-seat")
REF_DIR = ROOT / "references"
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)


def u2b(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\bahnschrift.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Smooth C2 Odyssey Aitken Mid / Nightwolf Silhouette (exact 31928 & 31932!)
# s in [0.0 (rear tail z=-0.1100) .. 1.0 (nose tip z=+0.1295)]
# ---------------------------------------------------------------------------
Z_TAIL = -0.1100
Z_NOSE = 0.1295
LENGTH = Z_NOSE - Z_TAIL  # 0.2395 m


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def half_width(s: float) -> float:
    """True plump pear/teardrop BMX seat outline: FULL rounded semicircular rear & bulbous rounded nose.
    ZERO pinched diamond tail, ZERO hexagonal cheek corners, ZERO sharp nose point!
    """
    s = max(0.0, min(1.0, s))
    # Smooth waist-to-nose width envelope (before end caps):
    #   s=0.22 -> 0.0675 m (max width, 135 mm)
    #   s=0.55 -> 0.0410 m (smooth gentle concave-ish transition)
    #   s=0.80 -> 0.0285 m (thick pinchable neck)
    #   s=0.90 -> 0.0250 m (bulbous nose start)
    t_mid = smoothstep(0.22, 0.78, s)
    # Concave cubic easing gives the classic sweeping BMX Aitken taper from wide round rear to sturdy nose
    t_shaped = 0.72 * t_mid + 0.28 * (t_mid ** 0.70)
    body = 0.0675 * (1.0 - t_shaped) + 0.0265 * t_shaped
    # Very gentle rear cheek fullness right around s=0.23..0.30
    cheek = 0.0020 * math.exp(-((s - 0.26) / 0.14) ** 2)
    w = body + cheek

    # Full semicircular/elliptical rear cap (s in [0.0 .. 0.25]) -> perfectly rounded U rear!
    if s < 0.25:
        u = (0.25 - s) / 0.25
        # Super-ellipse exponent 2.25 gives the exact slightly-squared full round Aitken rear from 31928/31932!
        rear_cap = math.pow(max(0.0, 1.0 - math.pow(u, 2.25)), 1.0 / 2.25)
        w *= rear_cap

    # Bulbous rounded nose cap (s in [0.88 .. 1.0]) -> thick blunt oval nose!
    if s > 0.88:
        u = (s - 0.88) / 0.12
        nose_cap = math.pow(max(0.0, 1.0 - math.pow(u, 2.1)), 1.0 / 2.1)
        w *= nose_cap

    return min(0.0675, max(0.0005, w))


def top_crown_y(s: float) -> float:
    """Plush Mid-padded side profile matching 31930.jpg: smoothly arched rounded cushion, gentle rise to rear."""
    # Rear sits slightly higher (+0.0285m) and drops gently to front crown (+0.0210m) before rounded nose tuck
    base = 0.0272 * (1.0 - smoothstep(0.18, 0.86, s)) + 0.0222 * smoothstep(0.18, 0.86, s)
    mid_arch = 0.0016 * math.sin(s * math.pi)
    # Soft pillow roll-down right at extreme tail & nose tips
    tail_roll = -0.0085 * (max(0.0, 0.065 - s) / 0.065) ** 2.2
    nose_roll = -0.0095 * (max(0.0, s - 0.90) / 0.10) ** 2.1
    return min(0.0288, base + mid_arch + tail_roll + nose_roll)


def skirt_bottom_y(s: float) -> float:
    """Smooth curved under-belly matching 31930.jpg (plush deep rounded sides curving gracefully inward)."""
    # Deepest at rear-mid (-0.0160m), arches gracefully upward around waist, thick bulbous nose underside
    mid_arch = 0.0072 * math.sin(max(0.0, min(1.0, (s - 0.08) / 0.86)) * math.pi)
    nose_lift = 0.0045 * smoothstep(0.60, 0.98, s)
    tail_lift = 0.0055 * (max(0.0, 0.10 - s) / 0.10) ** 1.8
    return -0.0162 + mid_arch + nose_lift + tail_lift


def seat_point_and_uv(s: float, phi: float) -> Tuple[Vector, Tuple[float, float]]:
    """Single clean UV atlas:
      - Top deck (phi in [0..pi]): TRUE aspect-ratio planar top-down UVs in u in [0.06..0.94], v in [0.28..0.96]
        -> ZERO diamond skew, ZERO stretching, ZERO bleed into skirts!
      - Kevlar wraparound side skirt (phi near pi/2pi): v in [0.07..0.22]
      - Underside nylon shell: v in [0.008..0.048]
    """
    z = Z_TAIL + s * LENGTH
    hw = half_width(s)
    y_top = top_crown_y(s)
    y_bot = skirt_bottom_y(s)
    thickness = max(0.012, y_top - y_bot)
    # Raised shoulder keeps lower 85%+ of vertical side walls smooth Kevlar while top quilt extends near rim!
    y_seam = y_bot + thickness * 0.56

    if phi <= math.pi:
        # Smooth super-elliptical plush dome across width (no harsh crease at edge!)
        ang = phi
        xn = -math.cos(ang)  # -1 left -> +1 right
        sn = math.sin(ang)   # 0 at seam -> 1 at center crown
        x = xn * hw
        # Broad upper top crown + tight rounded shoulder roll
        y = y_seam + (y_top - y_seam) * math.pow(max(0.0, sn), 0.40)
        # Aspect-matched planar top-down UV so 45-deg diamonds stay PERFECT 90-deg squares!
        # Map x in [-0.075..+0.075] (150mm) onto u span 0.62 -> 1m = 4.133 UV_u
        # Map z in [-0.115..+0.135] (250mm) onto v span 0.66 -> wait, keep exact same pixels/meter in U & V!
        # Total canvas width = 0.28 m -> U = 0.5 + x / 0.28; V = 0.62 + (z - 0.00975) / 0.36? Wait: keep square!
        # Both U and V scale by 1 / 0.285 m? Then seat length 0.2395/0.285 = 0.84 -> doesn't fit in [0.28..0.96] (0.68)!
        # So use span_m = 0.360 m -> length = 0.2395/0.360 = 0.665 (fits cleanly in v=[0.285..0.950]!),
        # width = 0.135/0.360 = 0.375 (u=[0.312..0.688]). Even better: compensate in texture space & maximize pixel density!
        # Maximize resolution: map z in [-0.110..+0.1295] -> v in [0.270..0.970] (span = 0.700 for 0.2395 m -> 2.9227 uv/m)
        # Use exact same scale for u? 0.135 * 2.9227 = 0.3946 -> u in [0.3027..0.6973], OR double U resolution cleanly:
        # u = 0.5 + x / 0.156 (width 0.135 -> 0.865 span), v = 0.270 + s * 0.700 (length 0.2395 -> 0.700 span).
        # Because our texture generator computes physical coordinates (x_m, z_m) directly, diamonds stay PERFECT 45°!
        u = 0.5 - x / 0.156
        v = 0.270 + s * 0.700
        return u2b(x, y, z), (max(0.03, min(0.97, u)), max(0.265, min(0.975, v)))

    # phi in (pi .. 2*pi): plush curved lower wrap tucking seamlessly underneath into nylon shell
    t_under = (phi - math.pi) / math.pi  # 0 at right edge (+1), 0.5 center bottom, 1 at left edge (-1)
    if t_under <= 0.26 or t_under >= 0.74:
        t_s = (t_under / 0.26) if t_under <= 0.26 else ((1.0 - t_under) / 0.26)
        side_sign = 1.0 if t_under <= 0.26 else -1.0
        # Smooth continuous inward curve (no boxy step!)
        bulge = math.cos(t_s * math.pi * 0.44)
        # Slight vertical tangent at seam for seamless cushion feel
        x = side_sign * hw * (0.20 + 0.80 * bulge)
        y = y_seam - (y_seam - y_bot) * math.sin(t_s * math.pi * 0.5)
        u = 0.04 + 0.92 * s
        v = 0.215 - 0.140 * t_s
        return u2b(x, y, z), (u, v)

    # Molded underside nylon shell (t_b in [0..1] across bottom width)
    t_b = (t_under - 0.26) / 0.48
    xn = 1.0 - 2.0 * t_b
    x = xn * hw * 0.36
    pocket = (1.0 - xn * xn) * 0.008 * math.sin(s * math.pi)
    y = y_bot + pocket
    u = 0.10 + 0.80 * s
    v = 0.010 + 0.035 * (0.5 + 0.5 * xn)
    return u2b(x, y, z), (u, v)


def build_aitken_mesh(len_steps: int = 68, ring_steps: int = 56) -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Cosine spacing concentrates rings densely at rounded tail & bulbous nose!
    s_vals = [0.002 + 0.996 * (0.5 - 0.5 * math.cos(math.pi * i / len_steps)) for i in range(len_steps + 1)]
    rings = []
    ring_uvs = []
    for s in s_vals:
        ring = []
        uvs = []
        for j in range(ring_steps):
            phi = (2.0 * math.pi * j) / ring_steps
            pt, uv = seat_point_and_uv(s, phi)
            ring.append(bm.verts.new(pt))
            uvs.append(uv)
        rings.append(ring)
        ring_uvs.append(uvs)

    for i in range(len_steps):
        for j in range(ring_steps):
            jn = (j + 1) % ring_steps
            f = bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][jn], rings[i][jn]))
            f.smooth = True
            f.loops[0][uv_layer].uv = ring_uvs[i][j]
            f.loops[1][uv_layer].uv = ring_uvs[i + 1][j]
            f.loops[2][uv_layer].uv = ring_uvs[i + 1][jn]
            f.loops[3][uv_layer].uv = ring_uvs[i][jn]

    # Rounded rear tail & nose cap fans (UVs stay inside skirt band so zero edge bleed)
    tail_c = bm.verts.new(u2b(0.0, 0.0085, Z_TAIL))
    nose_c = bm.verts.new(u2b(0.0, 0.0085, Z_NOSE))
    for j in range(ring_steps):
        jn = (j + 1) % ring_steps
        ft = bm.faces.new((tail_c, rings[0][jn], rings[0][j]))
        ft.smooth = True
        for lp in ft.loops:
            lp[uv_layer].uv = (0.06, 0.145)
        fn = bm.faces.new((nose_c, rings[-1][j], rings[-1][jn]))
        fn.smooth = True
        for lp in fn.loops:
            lp[uv_layer].uv = (0.94, 0.145)

    # Molded underside Pivotal serrated mount boss at (0, -0.006..-0.033, 0.0)
    def add_shell_cyl(p0_u, p1_u, r0, r1, seg=20):
        v0, v1 = u2b(*p0_u), u2b(*p1_u)
        d = v1 - v0
        b1 = d.normalized().cross(Vector((1, 0, 0)))
        if b1.length < 1e-4:
            b1 = d.normalized().cross(Vector((0, 1, 0)))
        b1.normalize()
        b2 = d.normalized().cross(b1).normalized()
        ra = [bm.verts.new(v0 + b1 * math.cos(2 * math.pi * k / seg) * r0 + b2 * math.sin(2 * math.pi * k / seg) * r0) for k in range(seg)]
        rb = [bm.verts.new(v1 + b1 * math.cos(2 * math.pi * k / seg) * r1 + b2 * math.sin(2 * math.pi * k / seg) * r1) for k in range(seg)]
        for k in range(seg):
            kn = (k + 1) % seg
            fc = bm.faces.new((ra[k], ra[kn], rb[kn], rb[k]))
            fc.smooth = True
            for lp in fc.loops:
                lp[uv_layer].uv = (0.5, 0.025)
        for fc in (bm.faces.new(list(reversed(ra))), bm.faces.new(rb)):
            fc.smooth = False
            for lp in fc.loops:
                lp[uv_layer].uv = (0.5, 0.025)

    add_shell_cyl((0.0, -0.004, 0.0), (0.0, -0.0330, 0.0), 0.0175, 0.0148, seg=20)
    add_shell_cyl((-0.0145, -0.020, 0.0), (0.0145, -0.020, 0.0), 0.0102, 0.0102, seg=14)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BMX_Seat_Ulysses_LegendMid")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BMX_Seat_Ulysses_LegendMid", mesh)
    bpy.context.collection.objects.link(obj)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj


# ---------------------------------------------------------------------------
# PBR Texture Utilities
# ---------------------------------------------------------------------------
def height_to_normal_rgb(h: np.ndarray, strength: float = 6.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def pack_mask(metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray) -> np.ndarray:
    detail = np.full(metallic.shape, 0.5, dtype=np.float32)
    rgba = np.stack([np.clip(metallic, 0, 1), np.clip(ao, 0, 1), detail, np.clip(smoothness, 0, 1)], axis=-1)
    return np.clip(rgba * 255.0, 0, 255).astype(np.uint8)


def build_odyssey_pivotal_patch_img(S: int, patch_cx: float, patch_cy: float, rx_p: float, ry_p: float) -> Image.Image:
    """Crisp stitched oval Odyssey Pivotal patch matching 31928.jpg & 31929.jpg (PNG top-down coords)."""
    emb = Image.new("L", (S, S), 0)
    ed = ImageDraw.Draw(emb)

    # Dashed stitched border around oval patch
    for deg in range(0, 360, 8):
        a0 = math.radians(deg)
        a1 = math.radians(deg + 4.5)
        x0, y0 = patch_cx + math.cos(a0) * rx_p * 0.90, patch_cy + math.sin(a0) * ry_p * 0.90
        x1, y1 = patch_cx + math.cos(a1) * rx_p * 0.90, patch_cy + math.sin(a1) * ry_p * 0.90
        ed.line([(x0, y0), (x1, y1)], fill=180, width=max(2, int(S * 0.0022)))

    # Raised oval lip outline
    ed.ellipse([patch_cx - rx_p, patch_cy - ry_p, patch_cx + rx_p, patch_cy + ry_p], outline=210, width=max(3, int(S * 0.0038)))

    # Dark vertical Allen bolt slit right through center
    slit_w = max(5, int(S * 0.0068))
    ed.line([(patch_cx, patch_cy - ry_p * 0.72), (patch_cx, patch_cy + ry_p * 0.72)], fill=255, width=slit_w)

    # Odyssey radial sun/eye emblem (upper half of oval, matching 31929.jpg!)
    wy = patch_cy - ry_p * 0.25
    wr = S * 0.029
    ed.ellipse([patch_cx - wr, wy - wr * 0.78, patch_cx + wr, wy + wr * 0.78], outline=220, width=max(3, int(S * 0.0038)))
    ed.ellipse([patch_cx - wr * 0.42, wy - wr * 0.38, patch_cx + wr * 0.42, wy + wr * 0.38], outline=220, width=max(2, int(S * 0.0028)))
    for ang_d in range(0, 360, 45):
        ar = math.radians(ang_d)
        ed.line(
            [
                (patch_cx + math.cos(ar) * wr * 0.22, wy + math.sin(ar) * wr * 0.20),
                (patch_cx + math.cos(ar) * wr * 1.18, wy + math.sin(ar) * wr * 0.95),
            ],
            fill=215,
            width=max(2, int(S * 0.0024)),
        )

    # Crisp debossed 'PIVOTAL' text below emblem
    f_piv = load_font(int(S * 0.019), bold=True)
    bb_p = ed.textbbox((0, 0), "PIVOTAL", font=f_piv)
    ed.text((patch_cx - (bb_p[2] - bb_p[0]) * 0.5, patch_cy + ry_p * 0.19), "PIVOTAL", fill=225, font=f_piv)
    return emb


def build_all_seat_textures(size: int = 1024) -> None:
    S = size
    u = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]

    # Exact physical coordinates (meters) matching seat_point_and_uv() (u = 0.5 - x/0.156)!
    x_m = (0.5 - u) * 0.156
    s_top = np.clip((v - 0.270) / 0.700, 0.0, 1.0)
    z_m = Z_TAIL + s_top * LENGTH

    # Exact half-width curve per row for perimeter seam groove
    hw_map = np.zeros_like(v)
    for idx in range(S):
        sv = float(np.clip((idx / S - 0.270) / 0.700, 0.0, 1.0))
        hw_map[idx, 0] = half_width(sv)
    hw_2d = np.broadcast_to(hw_map, (S, S))
    edge_ratio = np.abs(x_m) / np.maximum(hw_2d, 0.004)

    is_top = (v >= 0.245).astype(np.float32)
    is_skirt = ((v >= 0.055) & (v < 0.245)).astype(np.float32)
    is_shell = (v < 0.055).astype(np.float32)

    rng = np.random.default_rng(2026)
    pebble = rng.normal(0.0, 0.020, (S, S)).astype(np.float32)
    pebble_blur = np.asarray(Image.fromarray(np.clip((pebble * 8.0 + 0.5) * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0 - 0.5

    # Exact physical 2D Euclidean distance to outer seat boundary curve (top-only quilt mask!)
    G = 256
    s_k = np.linspace(0.0, 1.0, 240, dtype=np.float32)
    bx_pos = np.array([half_width(float(sk)) for sk in s_k], dtype=np.float32)
    bz_pos = (Z_TAIL + s_k * LENGTH).astype(np.float32)
    bx_all = np.concatenate([bx_pos, -bx_pos])
    bz_all = np.concatenate([bz_pos, bz_pos])

    gu = np.linspace(0.0, 1.0, G, endpoint=False, dtype=np.float32)
    gv = np.linspace(0.0, 1.0, G, endpoint=False, dtype=np.float32)
    gx = (0.5 - gu) * 0.156
    gz = Z_TAIL + np.clip((gv - 0.270) / 0.700, 0.0, 1.0) * LENGTH
    dist_g = np.zeros((G, G), dtype=np.float32)
    for yi in range(G):
        d2 = (gx[:, None] - bx_all[None, :]) ** 2 + (gz[yi] - bz_all[None, :]) ** 2
        dist_g[yi] = np.sqrt(d2.min(axis=1))
    dist_edge_m = np.asarray(
        Image.fromarray(dist_g, mode="F").resize((S, S), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    inside_seat = (np.abs(x_m) <= hw_2d) & (s_top > 0.001) & (s_top < 0.999)
    signed_dist_m = np.where(inside_seat, dist_edge_m, -dist_edge_m)

    t_n = np.clip((s_top - 0.35) / 0.43, 0.0, 1.0)
    t_n = t_n * t_n * (3.0 - 2.0 * t_n)
    inset_m = 0.0068 * (1.0 - t_n) + 0.0055 * t_n
    nose_extra = 0.0060 * np.clip((s_top - 0.87) / 0.11, 0.0, 1.0)
    d_quilt = signed_dist_m - (inset_m + nose_extra)
    top_quilt_mask = np.clip(d_quilt / 0.0018, 0.0, 1.0) * is_top
    perimeter_groove = np.exp(-(d_quilt / 0.0016) ** 2) * is_top

    # Fine ballistic Kevlar / Cordura weave (used on side skirts of ALL seats AND full body of Nightwolf!)
    kev_freq = 210.0
    kev_a = np.sin(u * kev_freq * math.pi) * np.sin(v * kev_freq * math.pi)
    kev_b = np.cos((u + 0.5 / kev_freq) * kev_freq * math.pi) * np.cos(v * kev_freq * math.pi)
    kevlar_weave = 0.5 + 0.30 * kev_a + 0.20 * kev_b
    kevlar_h = np.clip(0.48 + 0.16 * (kevlar_weave - 0.5) + pebble_blur * 0.06, 0.0, 1.0)

    # Matching isotropic physical ballistic Kevlar weave for top-atlas curved shoulders & bumpers
    kev_top_freq = 720.0
    kt_a = np.sin((x_m * kev_top_freq) * math.pi) * np.sin((z_m * kev_top_freq) * math.pi)
    kt_b = np.cos(((x_m * kev_top_freq) + 0.5) * math.pi) * np.cos((z_m * kev_top_freq) * math.pi)
    kevlar_top_weave = 0.5 + 0.30 * kt_a + 0.20 * kt_b
    kevlar_top_h = np.clip(0.48 + 0.16 * (kevlar_top_weave - 0.5) + pebble_blur * 0.06, 0.0, 1.0)
    kevlar_combined_weave = kevlar_top_weave * is_top + kevlar_weave * (1.0 - is_top)

    # Molded underside nylon shell
    shell_h = np.clip(0.50 + rng.normal(0.0, 0.012, (S, S)).astype(np.float32), 0.0, 1.0)

    # ------------------------------------------------------------------
    # PART A: Quilted Black & Brown Aitken Mid (exact 31928 / 31929!)
    # True physical 19mm square diamonds rotated 45 deg!
    # ------------------------------------------------------------------
    pitch_m = 0.0195  # ~7-8 bold plump diamonds across 135mm rear width (matches 31928 & 31929!)
    rp = (x_m + z_m) / (pitch_m * math.sqrt(2.0))
    rq = (x_m - z_m) / (pitch_m * math.sqrt(2.0))
    fp = np.abs((rp - np.floor(rp)) - 0.5) * 2.0
    fq = np.abs((rq - np.floor(rq)) - 0.5) * 2.0
    seam_dist = np.minimum(1.0 - fp, 1.0 - fq)

    # Deep sculpted puffed diamond pillows strictly on upper top crown panel (cf. 31929/31930!)
    pillow = np.clip(seam_dist / 0.28, 0.0, 1.0) ** 0.50
    seam_groove = np.exp(-(seam_dist / 0.058) ** 2)
    stitch_dash = ((np.sin(rp * 18.0 * math.pi) * np.sin(rq * 18.0 * math.pi)) > 0.1).astype(np.float32) * np.exp(-(seam_dist / 0.032) ** 2)

    quilt_only_h = np.clip(0.26 + 0.62 * pillow - 0.30 * seam_groove - 0.06 * stitch_dash, 0.05, 1.0)

    # Central Oval Pivotal Patch at s = 0.458 (center over Pivotal boss z=0.0!)
    s_piv = (0.0 - Z_TAIL) / LENGTH  # 0.4593
    v_piv = 0.270 + s_piv * 0.700    # 0.5915
    pu = (u - 0.50) / 0.105
    pv = (v - v_piv) / 0.072
    pr = np.sqrt(pu * pu + pv * pv)
    patch_mask = np.clip((1.0 - pr) / 0.045, 0.0, 1.0)
    patch_ring = np.exp(-((pr - 0.92) / 0.055) ** 2)

    emb_piv_img = build_odyssey_pivotal_patch_img(S, S * 0.50, S * (1.0 - v_piv), S * 0.105, S * 0.072)

    # Authentic DIAGONAL 'LEGEND' over 'ULYSSES' embossed cleanly inside rear-right quilted top panel (cf. 31928.jpg!)
    brand_img = Image.new("L", (S, S), 0)
    stamp = Image.new("L", (int(S * 0.28), int(S * 0.135)), 0)
    sd = ImageDraw.Draw(stamp)
    f_ait = load_font(int(S * 0.054), bold=True)
    f_ody = load_font(int(S * 0.034), bold=True)
    sd.text((6, 4), "LEGEND", fill=255, font=f_ait)
    sd.text((8, int(S * 0.066)), "ULYSSES", fill=240, font=f_ody)
    # Tilt parallel to the rear-right 45° contour in PNG top-down space (nose=TOP, rear=BOTTOM)
    stamp_rot = stamp.rotate(-48, resample=Image.Resampling.BICUBIC, expand=True)
    # Paste centered cleanly inside top-only quilted rear-right cheek
    bx_c = int(S * 0.690)
    by_c = int(S * (1.0 - (0.270 + 0.255 * 0.700)))
    brand_img.paste(stamp_rot, (bx_c - stamp_rot.width // 2, by_c - stamp_rot.height // 2), stamp_rot)

    piv_blur = np.flipud(np.asarray(emb_piv_img.filter(ImageFilter.GaussianBlur(max(1.0, S * 0.0014))), dtype=np.float32) / 255.0)
    brand_blur = np.flipud(np.asarray(brand_img.filter(ImageFilter.GaussianBlur(max(0.8, S * 0.0011))), dtype=np.float32) / 255.0)
    # Clip brand cleanly inside top-only quilted deck and outside central pivotal patch
    brand_mask = brand_blur * (1.0 - patch_mask) * (d_quilt > 0.0020).astype(np.float32) * is_top
    patch_emb = piv_blur * patch_mask
    # Subtle Allen slit darkness mask
    slit_mask = np.clip((np.flipud(np.asarray(emb_piv_img, dtype=np.float32) / 255.0) - 0.90) * 10.0, 0.0, 1.0) * patch_mask

    # Combine quilted top-only panel with smooth Kevlar shoulder/bumper wrap & crisp welt groove
    top_inner_h = quilt_only_h * (1.0 - patch_mask) + (0.50 + 0.24 * patch_ring - 0.34 * patch_emb) * patch_mask
    top_inner_h = np.clip(top_inner_h - 0.42 * brand_mask + pebble_blur * 0.08, 0.0, 1.0)
    top_q_h = top_inner_h * top_quilt_mask + kevlar_top_h * (1.0 - top_quilt_mask)
    top_q_h = np.clip(top_q_h - 0.28 * perimeter_groove, 0.05, 1.0)

    q_height = top_q_h * is_top + kevlar_h * is_skirt + shell_h * is_shell
    panel_seam = np.exp(-((v - 0.245) / 0.008) ** 2)

    qh_img = np.flipud(q_height)
    top_img = np.flipud(is_top)
    top_q_img = np.flipud(top_quilt_mask)
    skirt_img = np.flipud(is_skirt)
    shell_img = np.flipud(is_shell)
    non_quilt_wrap_img = np.clip(1.0 - top_q_img - shell_img, 0.0, 1.0)
    seam_img = np.flipud(seam_groove * top_quilt_mask * (1.0 - patch_mask))
    perim_img = np.flipud(perimeter_groove)
    patch_img = np.flipud(patch_mask * top_quilt_mask)
    patch_ring_img = np.flipud(patch_ring * top_quilt_mask)
    brand_img_np = np.flipud(brand_mask)
    slit_img = np.flipud(slit_mask)
    kev_img = np.flipud(kevlar_weave)
    kev_combined_img = np.flipud(kevlar_combined_weave)

    q_nrm = height_to_normal_rgb(qh_img, strength=9.0)
    ao = np.clip(
        (0.50 + 0.56 * qh_img - 0.26 * seam_img - 0.18 * brand_img_np - 0.35 * slit_img) * top_q_img
        + (0.84 + 0.14 * kev_combined_img) * non_quilt_wrap_img
        + 0.88 * shell_img
        - 0.28 * perim_img,
        0.10,
        1.0,
    )
    smoothness = np.clip(
        (0.26 + 0.07 * qh_img - 0.10 * seam_img - 0.06 * patch_img) * top_q_img
        + (0.16 + 0.04 * kev_combined_img) * non_quilt_wrap_img
        + 0.24 * shell_img,
        0.08,
        0.42,
    )
    mask_rgba = pack_mask(np.zeros_like(qh_img), ao, smoothness)

    # Save shared mask (256) and quilted normal (512)
    Image.fromarray(q_nrm, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_quilt_nrm.png")
    Image.fromarray(mask_rgba, mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_mask.png")
    # Keep high-res master in output/ for Blender verification render
    Image.fromarray(q_nrm, mode="RGB").save(OUT_DIR / "aitken_quilt_nrm_1k.png")
    Image.fromarray(mask_rgba, mode="RGBA").save(OUT_DIR / "aitken_mask_1k.png")

    def save_quilted_albedo(top_rgb, skirt_rgb, patch_rgb, shell_rgb, slug):
        shade = 0.72 + 0.42 * qh_img - 0.18 * seam_img - 0.16 * brand_img_np
        welt_mul = 1.0 - 0.26 * perim_img
        rgb = np.zeros((S, S, 3), dtype=np.float32)
        for ch in range(3):
            c_top = top_rgb[ch] * shade * (1.0 - patch_img) + patch_rgb[ch] * (0.86 + 0.20 * patch_ring_img - 0.65 * slit_img) * patch_img
            c_sk = skirt_rgb[ch] * (0.86 + 0.22 * kev_combined_img)
            c_sh = shell_rgb[ch]
            rgb[..., ch] = (c_top * top_q_img + c_sk * non_quilt_wrap_img + c_sh * shell_img) * welt_mul
        im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")
        im.save(OUT_DIR / f"aitken_{slug}_alb_1k.png")
        im.resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / f"aitken_{slug}_alb.png")

    save_quilted_albedo((27, 27, 30), (19, 19, 22), (16, 16, 19), (14, 14, 16), "black")
    save_quilted_albedo((78, 46, 29), (48, 29, 19), (28, 20, 14), (18, 16, 14), "brown")

    # ------------------------------------------------------------------
    # PART B: Odyssey Aitken Nightwolf ("Wolf") Skin (exact 31932 & 31931!)
    # Smooth woven ballistic Cordura/Kevlar (ZERO diamond quilting!) +
    # real projected wolf portrait fur + golden-yellow crescent eyes!
    # ------------------------------------------------------------------
    wolf_ref_path = REF_DIR / "31932.jpg"
    wolf_alb = np.zeros((S, S, 3), dtype=np.float32)
    base_wolf_dark = np.array([22.0, 22.0, 25.0], dtype=np.float32)
    # Start with dark ballistic weave everywhere
    for ch in range(3):
        wolf_alb[..., ch] = base_wolf_dark[ch] * (0.88 + 0.24 * kev_img)

    if wolf_ref_path.exists():
        # Load symmetrical top-down 31932.jpg (nose is at BOTTOM, wide rear ears at TOP)
        wref = Image.open(wolf_ref_path).convert("RGB")
        warr = np.asarray(wref, dtype=np.float32)
        # Detect non-white seat mask inside 31932.jpg to extract exact bounding box of the seat!
        lum = 0.299 * warr[..., 0] + 0.587 * warr[..., 1] + 0.114 * warr[..., 2]
        non_white = lum < 238.0
        ys, xs = np.where(non_white)
        y0, y1 = int(ys.min()), int(ys.max())
        x0, x1 = int(xs.min()), int(xs.max())
        crop = wref.crop((x0, y0, x1 + 1, y1 + 1))
        # Flip vertically so nose (bottom of 31932.jpg) maps to TOP of PNG (v=0.97, s=1.0)!
        crop_flipped = crop.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

        # Target rectangle inside our top-down UV panel:
        #   u in [0.5 - 0.0675/0.156 .. 0.5 + 0.0675/0.156] -> [0.0673 .. 0.9327]
        #   v in [0.270 .. 0.970] -> PNG y in [0.030 .. 0.730]
        ux0 = int(S * (0.5 - 0.0675 / 0.156))
        ux1 = int(S * (0.5 + 0.0675 / 0.156))
        py0 = int(S * (1.0 - 0.970))
        py1 = int(S * (1.0 - 0.270))
        tw, th = ux1 - ux0, py1 - py0

        # Upscale wolf crop cleanly + sharpen fur brushstrokes slightly
        crop_rs = crop_flipped.resize((tw, th), Image.Resampling.BICUBIC)
        crop_rs = crop_rs.filter(ImageFilter.UnsharpMask(radius=1.8, percent=135, threshold=4))
        w_patch = np.asarray(crop_rs, dtype=np.float32)

        # Separate white background outside wolf seat & dark fur pixels inside
        w_lum = 0.299 * w_patch[..., 0] + 0.587 * w_patch[..., 1] + 0.114 * w_patch[..., 2]
        w_sat = np.max(w_patch, axis=-1) - np.min(w_patch, axis=-1)
        # Keep non-white seat pixels smoothly feathered near edges
        inside = np.clip((232.0 - w_lum) / 28.0, 0.0, 1.0)
        # Preserve golden-yellow eyes even if bright!
        yellow_eye = ((w_patch[..., 0] > 160) & (w_patch[..., 1] > 130) & (w_patch[..., 2] < 105) & (w_sat > 55)).astype(np.float32)
        valid_mask = np.maximum(inside, yellow_eye)

        # Blend grey-charcoal wolf fur + crisp golden yellow eyes onto ballistic weave!
        # Match rich dark charcoal blacks & crisp cool silver-grey fur highlights of 31931.png!
        is_fur = (1.0 - yellow_eye)[..., None]
        fur_gray = (0.299 * w_patch[..., 0] + 0.587 * w_patch[..., 1] + 0.114 * w_patch[..., 2])[..., None]
        fur_norm = np.clip((fur_gray - 18.0) / 210.0, 0.0, 1.0)
        fur_boost = 15.0 + 115.0 * (fur_norm ** 1.38)
        fur_rgb = np.concatenate([fur_boost * 0.97, fur_boost * 0.99, fur_boost * 1.03], axis=-1)
        # Vivid golden-yellow crescent eyes (#F5D216) matching 31931.png directly on detected pixels!
        eye_rgb = np.array([248.0, 212.0, 20.0], dtype=np.float32)[None, None, :]
        # Multiply ballistic weave micro-shading over fur so Cordura fabric texture reads realistically!
        weave_mod = (0.86 + 0.28 * kev_img[py0:py1, ux0:ux1])[..., None]
        final_wolf = fur_rgb * weave_mod * is_fur + eye_rgb * yellow_eye[..., None]

        # Smoothly feather fur into dark ballistic black along outer perimeter rim (zero vertical lip streaks!)
        er_sub = np.flipud(edge_ratio)[py0:py1, ux0:ux1]
        st_sub = np.broadcast_to(np.flipud(s_top), (S, S))[py0:py1, ux0:ux1]
        rim_fade = np.clip((0.91 - er_sub) / 0.12, 0.0, 1.0) * np.clip((st_sub - 0.04) / 0.07, 0.0, 1.0) * np.clip((0.97 - st_sub) / 0.06, 0.0, 1.0)
        valid_smooth = np.maximum(valid_mask * rim_fade, yellow_eye)

        dst = wolf_alb[py0:py1, ux0:ux1]
        m3 = valid_smooth[..., None]
        wolf_alb[py0:py1, ux0:ux1] = final_wolf * m3 + dst * (1.0 - m3)

        # Sharpen ONLY the golden-yellow crescent eyes via clean vector stroke aligned to exact eye mask (no black blob!)
        eye_boost = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        eb_d = ImageDraw.Draw(eye_boost)
        for eye_side in (-1, 1):
            half_w = tw // 2
            sx0 = 0 if eye_side == -1 else half_w
            sx1 = half_w if eye_side == -1 else tw
            eye_sub = yellow_eye[:, sx0:sx1]
            if eye_sub.sum() > 8:
                eys, exs = np.where(eye_sub > 0.5)
                ecx = ux0 + sx0 + float(exs.mean())
                ecy = py0 + float(eys.mean())
                # Draw angled golden crescent directly matching wolf gaze (tilted slightly inward!)
                patch_e = Image.new("RGBA", (96, 64), (0, 0, 0, 0))
                pe = ImageDraw.Draw(patch_e)
                pe.pieslice([14, 10, 82, 54], start=10, end=170, fill=(248, 212, 18, 255))
                rot_ang = -16 if eye_side == -1 else 16
                patch_r = patch_e.rotate(rot_ang, resample=Image.Resampling.BICUBIC, expand=True)
                eye_boost.paste(patch_r, (int(ecx - patch_r.width / 2), int(ecy - patch_r.height / 2)), patch_r)
        e_arr = np.asarray(eye_boost.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32)
        ea = e_arr[..., 3:4] / 255.0
        wolf_alb = e_arr[..., :3] * ea + wolf_alb * (1.0 - ea)

    # Composite subtle clean dark stitched Pivotal oval patch + slit onto Nightwolf seat (NO Odyssey radial logo on Wolf per 31932.jpg!)
    pw_img = Image.new("L", (S, S), 0)
    pwd = ImageDraw.Draw(pw_img)
    pcx, pcy, prx, pry = S * 0.50, S * (1.0 - v_piv), S * 0.088, S * 0.064
    for deg in range(0, 360, 10):
        a0, a1 = math.radians(deg), math.radians(deg + 5.5)
        pwd.line([(pcx + math.cos(a0) * prx * 0.88, pcy + math.sin(a0) * pry * 0.88),
                  (pcx + math.cos(a1) * prx * 0.88, pcy + math.sin(a1) * pry * 0.88)], fill=150, width=max(2, int(S * 0.0022)))
    pwd.ellipse([pcx - prx, pcy - pry, pcx + prx, pcy + pry], outline=200, width=max(3, int(S * 0.0036)))
    pwd.line([(pcx, pcy - pry * 0.72), (pcx, pcy + pry * 0.72)], fill=255, width=max(5, int(S * 0.0068)))
    pw_np = np.flipud(np.asarray(pw_img.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0)
    pw_slit = np.clip((np.flipud(np.asarray(pw_img, dtype=np.float32) / 255.0) - 0.90) * 10.0, 0.0, 1.0) * patch_mask
    pw_slit_i = np.flipud(pw_slit)
    pw_emb_i = np.flipud(pw_np * patch_mask)

    wolf_alb_patch = np.array([18.0, 18.0, 21.0], dtype=np.float32)[None, None, :] * (0.90 + 0.16 * patch_ring_img[..., None] - 0.70 * pw_slit_i[..., None])
    pm = (patch_img * 0.90)[..., None]
    wolf_alb = wolf_alb_patch * pm + wolf_alb * (1.0 - pm)
    # Apply underside nylon color
    for ch, cval in enumerate((17.0, 17.0, 19.0)):
        wolf_alb[..., ch] = wolf_alb[..., ch] * (1.0 - shell_img) + cval * shell_img

    wolf_im = Image.fromarray(np.clip(wolf_alb, 0, 255).astype(np.uint8), mode="RGB")
    wolf_im.save(OUT_DIR / "aitken_wolf_alb_1k.png")
    wolf_im.resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_wolf_alb.png")

    # Dedicated Nightwolf normal AND mask maps (smooth ballistic woven Cordura/Kevlar + recessed Pivotal patch — ZERO diamond quilt bleed!)
    wolf_h = np.clip(
        (kevlar_h * (1.0 - patch_mask) + (0.48 + 0.22 * patch_ring - 0.30 * np.flipud(pw_emb_i)) * patch_mask) * is_top
        + kevlar_h * is_skirt
        + shell_h * is_shell
        - 0.10 * panel_seam,
        0.0,
        1.0,
    )
    wh_img = np.flipud(wolf_h)
    wolf_nrm = height_to_normal_rgb(wh_img, strength=4.2)
    Image.fromarray(wolf_nrm, mode="RGB").save(OUT_DIR / "aitken_wolf_nrm_1k.png")
    Image.fromarray(wolf_nrm, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_wolf_nrm.png")

    wolf_ao = np.clip(0.84 + 0.14 * kev_img - 0.35 * pw_slit_i, 0.25, 1.0)
    wolf_smooth = np.clip((0.18 + 0.04 * kev_img) * (1.0 - shell_img) + 0.24 * shell_img, 0.10, 0.32)
    wolf_mask_rgba = pack_mask(np.zeros_like(wh_img), wolf_ao, wolf_smooth)
    Image.fromarray(wolf_mask_rgba, mode="RGBA").save(OUT_DIR / "aitken_wolf_mask_1k.png")
    Image.fromarray(wolf_mask_rgba, mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_wolf_mask.png")


def make_mat(name: str, alb_path: Path, nrm_path: Path, mask_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.34

    ia = bpy.data.images.load(str(alb_path), check_existing=True)
    ia.colorspace_settings.name = 'sRGB'
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = ia
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])

    inrm = bpy.data.images.load(str(nrm_path), check_existing=True)
    inrm.colorspace_settings.name = 'Non-Color'
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = inrm
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.15
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    im = bpy.data.images.load(str(mask_path), check_existing=True)
    im.colorspace_settings.name = 'Non-Color'
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = im
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(tm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


def setup_studio(transparent: bool = False):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    world = bpy.data.worlds.new("SeatWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.10, 0.11, 0.125, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    add_area("Key", (0.42, -0.32, 0.65), (0.0, 0.01, 0.0), 38.0, 0.85, (1.0, 0.97, 0.94))
    add_area("Fill", (-0.52, 0.32, 0.38), (0.0, 0.01, 0.0), 22.0, 1.0, (0.84, 0.89, 1.0))
    add_area("Rim", (0.0, 0.52, 0.28), (0.0, 0.01, 0.0), 28.0, 0.8, (1.0, 0.98, 0.96))
    add_area("Under", (0.18, -0.22, -0.52), (0.0, 0.0, -0.01), 16.0, 0.8, (0.95, 0.96, 1.0))


def render_cam(name, loc, target, lens, w, h, out_path):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.005
    cd.clip_end = 10.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene = bpy.context.scene
    scene.camera = co
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


def main():
    print("[AitkenSeat] === 1. Generating Photo-Matched Textures (Black / Brown / Nightwolf) ===")
    build_all_seat_textures(size=1024)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat_blk = make_mat("Aitken_Black", OUT_DIR / "aitken_black_alb_1k.png", OUT_DIR / "aitken_quilt_nrm_1k.png", OUT_DIR / "aitken_mask_1k.png")
    mat_brn = make_mat("Aitken_Brown", OUT_DIR / "aitken_brown_alb_1k.png", OUT_DIR / "aitken_quilt_nrm_1k.png", OUT_DIR / "aitken_mask_1k.png")
    mat_wlf = make_mat("Aitken_Wolf",  OUT_DIR / "aitken_wolf_alb_1k.png",  OUT_DIR / "aitken_wolf_nrm_1k.png",  OUT_DIR / "aitken_wolf_mask_1k.png")

    seat = build_aitken_mesh()
    seat.data.materials.append(mat_blk)

    vs = [v.co for v in seat.data.vertices]
    xs, ys, zs = [-v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    print(f"[AitkenSeat] verts={len(vs)} faces={len(seat.data.polygons)} | Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}]")

    # Export FBX (axis_forward='Z', axis_up='Y', bake_space_transform=True)
    bpy.ops.object.select_all(action='DESELECT')
    seat.select_set(True)
    bpy.context.view_layer.objects.active = seat
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_DIR / "BMX_Seat_Ulysses_LegendMid.fbx"),
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        bake_space_transform=True,
        axis_forward='Z',
        axis_up='Y',
        object_types={'MESH'},
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
    )
    bpy.ops.export_scene.gltf(filepath=str(OUT_DIR / "ulysses_legend_pivotal_seat.glb"), export_format='GLB', use_selection=True)

    # Render 3 transparent 256x256 shop icons
    setup_studio(transparent=True)
    icon_specs = [
        (mat_blk, "BMX_Seat_Ulysses_LegendMid_Black_Icon.png"),
        (mat_brn, "BMX_Seat_Ulysses_LegendMid_Brown_Icon.png"),
        (mat_wlf, "BMX_Seat_Ulysses_LegendWolf_Black_Icon.png"),
    ]
    for mat, fname in icon_specs:
        seat.data.materials[0] = mat
        render_cam(f"Icon_{fname}", (0.26, -0.17, 0.28), (0.0, 0.01, 0.005), 50.0, 256, 256, ICON_DIR / fname)

    # Render 6-panel Gauntlet comparison sheet matching 31928-31932!
    bpy.context.scene.render.film_transparent = False
    panels = [
        ("BLACK TOP-DOWN (cf. 31928)",  mat_blk, (0.001, 0.01, 0.50),  (0.0, 0.01, 0.005), 48.0),
        ("BLACK 3/4 (cf. 31929)",       mat_blk, (0.24, -0.25, 0.24),  (0.0, 0.00, 0.01),  46.0),
        ("BLACK SIDE (cf. 31930)",      mat_blk, (0.44, 0.01, 0.03),   (0.0, 0.01, 0.00),  48.0),
        ("WOLF TOP-DOWN (cf. 31932)",   mat_wlf, (0.001, 0.01, 0.50),  (0.0, 0.01, 0.005), 48.0),
        ("WOLF 3/4 (cf. 31931)",        mat_wlf, (0.24, -0.22, 0.27),  (0.0, 0.01, 0.005), 46.0),
        ("BROWN 3/4",                   mat_brn, (0.24, -0.25, 0.24),  (0.0, 0.00, 0.01),  46.0),
    ]
    sheet = Image.new("RGB", (2400, 1200), (20, 22, 26))
    ds = ImageDraw.Draw(sheet)
    fl = load_font(22, bold=True)
    for i, (lbl, mat, loc, tgt, lens) in enumerate(panels):
        seat.data.materials[0] = mat
        tp = OUT_DIR / f"_tmp_seat_{i}.png"
        render_cam(f"Verify_{i}", loc, tgt, lens, 800, 600, tp)
        x0, y0 = (i % 3) * 800, (i // 3) * 600
        sheet.paste(Image.open(tp), (x0, y0))
        ds.text((x0 + 18, y0 + 14), lbl, fill=(240, 243, 248), font=fl)
        tp.unlink(missing_ok=True)
    sheet.save(OUT_DIR / "aitken_seat_verify.png")

    # Render 1920x1080 3-seat mod.io cover (Black left, Nightwolf center, Brown right)
    seat_wlf = bpy.data.objects.new("Seat_Wolf_Cover", seat.data.copy())
    seat_wlf.data.materials[0] = mat_wlf
    bpy.context.collection.objects.link(seat_wlf)
    seat_brn = bpy.data.objects.new("Seat_Brown_Cover", seat.data.copy())
    seat_brn.data.materials[0] = mat_brn
    bpy.context.collection.objects.link(seat_brn)

    seat.data.materials[0] = mat_blk
    seat.location = Vector((-0.165, 0.0, 0.0))
    seat_wlf.location = Vector((0.0, 0.0, 0.0))
    seat_brn.location = Vector((0.165, 0.0, 0.0))
    cover_p = OUT_DIR / "UlyssesLegendSeatPack_cover_1920x1080.png"
    render_cam("CoverCam", (0.34, -0.44, 0.68), (0.0, 0.00, 0.00), 38.0, 1920, 1080, cover_p)
    cov = Image.open(cover_p).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 126], fill=(245, 210, 22))
    dc.text((70, 44), "ULYSSES LEGEND PIVOTAL SEAT PACK", fill=(242, 244, 247), font=load_font(42, bold=True))
    dc.text((72, 96), "BLACK  ·  NIGHTWOLF  ·  BROWN   |   QUILTED VINYL  ·  KEVLAR SKIRT  ·  WOLF EDITION", fill=(192, 198, 210), font=load_font(20, bold=True))
    cov.save(cover_p)

    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "aitken_seat_master.blend"))
    print("[AitkenSeat] === DONE ===")


if __name__ == "__main__":
    main()
