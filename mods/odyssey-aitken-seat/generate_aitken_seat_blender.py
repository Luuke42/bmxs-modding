"""Blender 5.3 Generator for the Perfected Odyssey Mike Aitken Mid Pivotal BMX Seat.

Calibrated directly against 5 real reference photos (31916.jpg - 31920.jpg) and exact
MashBox SDK BMX_Seat_Vanilla_Bean.fbx dimensions (pivot at (0,0,0) Pivotal boss):
  Unity X: [-0.0675, +0.0675] m (135 mm wide rounded rear)
  Unity Y: [-0.0345, +0.0288] m (authentic Mid-padded curve + underside nylon boss)
  Unity Z: [-0.1100, +0.1295] m (239.5 mm length, nose +Z, tail -Z)

Two-zone single-material PBR atlas (Black photo-match + classic Brown colorway):
  - Top deck (v in [0.24..0.98]): embossed matte diamond waffle-quilt vinyl (~9 across),
    debossed perimeter border groove, tonal embossed 'AITKEN' lettering at rear crown,
    and recessed oval Pivotal patch with Odyssey spoked-wheel emblem + 'PIVOTAL' + bolt slit.
  - Side skirt (v in [0.06..0.22]): fine matte woven Kevlar / ballistic nylon (NO quilt!).
  - Underside shell (v in [0.00..0.05]): matte molded black glass-filled nylon plastic.

Exports:
  - fbx/BMX_Seat_Odyssey_AitkenMid.fbx  (axis_forward='Z', axis_up='Y', bake_space_transform=True)
  - output/odyssey_aitken_pivotal_seat.{glb,obj}
  - textures/aitken_{black,brown}_alb.png (512), aitken_nrm.png (512), aitken_mask.png (256) <= 1 MB
  - output/aitken_albedo_{black,brown}.png (2048 master), aitken_normal.png (2048), aitken_hdrp_maskmap.png (2048)
  - icons/BMX_Seat_Odyssey_AitkenMid_{Black,Brown}_Icon.png (256x256 RGBA)
  - output/aitken_seat_verify.png (4-angle studio sheet matching 31916-31920!)
  - output/OdysseyAitkenSeatPack_cover_1920x1080.png
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\odyssey-aitken-seat")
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
# Authentic Odyssey Aitken Mid Pivotal Parametric Silhouette (exact Vanilla envelope)
# s in [0.0 (rear tail z=-0.110) .. 1.0 (nose tip z=+0.1295)]
# ---------------------------------------------------------------------------
Z_TAIL = -0.1100
Z_NOSE = 0.1295
LENGTH = Z_NOSE - Z_TAIL  # 0.2395 m


def half_width(s: float) -> float:
    """Smooth plump rounded pear/teardrop outline matching 31916.jpg (zero kinks, round U tail & nose!)."""
    s = max(0.0, min(1.0, s))
    # Smooth C1 rounded ellipse-cap ends (0 at s=0 and s=1 with vertical tangent!)
    end_env = math.sqrt(max(0.0, 4.0 * s * (1.0 - s)))
    # Smooth width envelope: wide plump rear (0.0675m at s~0.24), smooth gentle waist, blunt 48mm nose
    # Use smooth polynomial/gaussian blend (NO max() corner!)
    rear_w = 0.0675
    nose_w = 0.0255
    t = max(0.0, min(1.0, (s - 0.16) / 0.72))
    # Smooth S-curve taper from wide rear hip down to pinchable BMX nose
    s_curve = t * t * (3.0 - 2.0 * t)
    body_w = rear_w * (1.0 - s_curve) + nose_w * s_curve
    # Add gentle plump cheek bulge near rear quarter (s ~ 0.24)
    cheek = 0.0085 * math.exp(-((s - 0.23) / 0.18) ** 2)
    # Keep rounded caps smoothly closing at tail (s<0.22) and nose (s>0.82)
    cap_tail = math.pow(max(0.0, min(1.0, s / 0.23)), 0.44) if s < 0.23 else 1.0
    cap_nose = math.pow(max(0.0, min(1.0, (1.0 - s) / 0.14)), 0.46) if s > 0.86 else 1.0
    return min(0.0675, max(0.0008, (body_w + cheek) * cap_tail * cap_nose * (0.98 + 0.02 * end_env)))


def top_crown_y(s: float) -> float:
    # Mid-padded side profile from 31917.jpg: gently plump rounded rear, smooth dip, rounded tucked nose
    rear_kick = 0.0046 * math.exp(-((s - 0.15) / 0.22) ** 2)
    mid_camber = 0.0024 * math.sin(s * math.pi)
    nose_tuck = -0.0052 * (s ** 2.1)
    # Slight smooth pillow droop right at tail & nose tips for seamless wrap
    tip_round = -0.0085 * (max(0.0, 0.06 - s) / 0.06) ** 2 - 0.0075 * (max(0.0, s - 0.94) / 0.06) ** 2
    return 0.0245 + rear_kick + mid_camber + nose_tuck + tip_round


def skirt_bottom_y(s: float) -> float:
    # Wraparound side skirt drops deepest at rear/mid (-0.0155), curves up slightly near waist & nose
    arch = 0.0075 * math.sin(max(0.0, min(1.0, (s - 0.08) / 0.84)) * math.pi)
    return -0.0155 + arch + 0.003 * (s ** 1.6)


def seat_point_and_uv(s: float, phi: float) -> Tuple[Vector, Tuple[float, float]]:
    """phi in [0..2*pi):
      [0 .. pi]:     top diamond-quilt panel + rounded side shoulder transition
      [pi .. 2*pi]:  matte woven Kevlar side skirt wrapping neatly under into nylon shell
    """
    z = Z_TAIL + s * LENGTH
    hw = half_width(s)
    y_top = top_crown_y(s)
    y_bot = skirt_bottom_y(s)
    y_seam = y_bot + (y_top - y_bot) * 0.46  # panel break separating top quilt from Kevlar side skirt!

    if phi <= math.pi:
        # Top quilted deck: xn in [-1..+1], softly domed flat-ish crown with plump rounded edge
        xn = -math.cos(phi)
        edge_drop = (abs(xn) ** 2.65)
        x = xn * hw
        y = y_top - (y_top - y_seam) * edge_drop
        # Clean planar top-down UVs strictly inside top quilt region v in [0.24..0.98], u in [0.06..0.94]
        u = 0.5 + (x / 0.155)
        v = 0.25 + s * 0.72
        return u2b(x, y, z), (max(0.04, min(0.96, u)), max(0.245, min(0.975, v)))

    # phi in (pi .. 2*pi): wrap from +hw (right) down Kevlar skirt to underside nylon shell back to -hw (left)
    t_under = (phi - math.pi) / math.pi  # 0 at right edge (+1), 0.5 bottom center, 1 at left edge (-1)
    if t_under <= 0.24 or t_under >= 0.76:
        # Lower wraparound Kevlar side skirt curving tucked inward (t_s in [0..1])
        t_s = (t_under / 0.24) if t_under <= 0.24 else ((1.0 - t_under) / 0.24)
        side_sign = 1.0 if t_under <= 0.24 else -1.0
        bulge = 1.0 + 0.025 * math.sin(t_s * math.pi) - 0.14 * (t_s ** 1.7)
        x = side_sign * hw * bulge
        y = y_seam - (y_seam - y_bot) * math.sin(t_s * math.pi * 0.5)
        # Map cleanly into Kevlar side-skirt UV band v in [0.07..0.21]
        u = 0.05 + 0.90 * s
        v = 0.21 - 0.14 * t_s
        return u2b(x, y, z), (u, v)

    # Molded underside nylon shell (t_b in [0..1] across bottom width)
    t_b = (t_under - 0.24) / 0.52  # 0 right -> 1 left
    xn = 1.0 - 2.0 * t_b
    x = xn * hw * 0.86
    # Subtle concave shell pocket rising toward the center Pivotal boss at y ~ -0.008
    pocket = (1.0 - xn * xn) * 0.009 * math.sin(s * math.pi)
    y = y_bot + pocket
    # Map into matte nylon shell UV strip v in [0.005..0.048]
    u = 0.10 + 0.80 * s
    v = 0.008 + 0.036 * (0.5 + 0.5 * xn)
    return u2b(x, y, z), (u, v)


def build_aitken_mesh(len_steps: int = 64, ring_steps: int = 48) -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Cosine spacing concentrates rings densely at tail & nose for glass-smooth pill ends!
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

    # Rounded rear tail cap & nose cap (mapped into Kevlar skirt band)
    tail_c = bm.verts.new(u2b(0.0, 0.006, Z_TAIL))
    nose_c = bm.verts.new(u2b(0.0, 0.003, Z_NOSE))
    for j in range(ring_steps):
        jn = (j + 1) % ring_steps
        ft = bm.faces.new((tail_c, rings[0][jn], rings[0][j]))
        ft.smooth = True
        for lp in ft.loops:
            lp[uv_layer].uv = (0.10, 0.14)
        fn = bm.faces.new((nose_c, rings[-1][j], rings[-1][jn]))
        fn.smooth = True
        for lp in fn.loops:
            lp[uv_layer].uv = (0.90, 0.14)

    # Molded underside Pivotal serrated mount boss + rear/front bumper reinforcement ribs (matching 31920.jpg!)
    def add_shell_cyl(p0_u, p1_u, r0, r1, seg=18):
        v0, v1 = u2b(*p0_u), u2b(*p1_u)
        d = v1 - v0
        ln = d.length
        b1 = d.normalized().cross(Vector((1, 0, 0)))
        if b1.length < 1e-4:
            b1 = d.normalized().cross(Vector((0, 1, 0)))
        b1.normalize()
        b2 = d.normalized().cross(b1).normalized()
        r_a = [bm.verts.new(v0 + b1 * math.cos(2 * math.pi * k / seg) * r0 + b2 * math.sin(2 * math.pi * k / seg) * r0) for k in range(seg)]
        r_b = [bm.verts.new(v1 + b1 * math.cos(2 * math.pi * k / seg) * r1 + b2 * math.sin(2 * math.pi * k / seg) * r1) for k in range(seg)]
        for k in range(seg):
            kn = (k + 1) % seg
            fc = bm.faces.new((r_a[k], r_a[kn], r_b[kn], r_b[k]))
            fc.smooth = True
            for lp in fc.loops:
                lp[uv_layer].uv = (0.5, 0.025)
        f_top = bm.faces.new(list(reversed(r_a)))
        f_bot = bm.faces.new(r_b)
        for fc in (f_top, f_bot):
            fc.smooth = False
            for lp in fc.loops:
                lp[uv_layer].uv = (0.5, 0.025)

    # Pivotal serrated cylindrical boss centered cleanly at (0, -0.010..-0.033, 0.0)
    add_shell_cyl((0.0, -0.006, 0.0), (0.0, -0.0330, 0.0), 0.0170, 0.0145, seg=20)
    add_shell_cyl((-0.0145, -0.020, 0.0), (0.0145, -0.020, 0.0), 0.0105, 0.0105, seg=14)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BMX_Seat_Odyssey_AitkenMid")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BMX_Seat_Odyssey_AitkenMid", mesh)
    bpy.context.collection.objects.link(obj)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj


# ---------------------------------------------------------------------------
# Photo-Matched Two-Zone PBR Atlas (2048 master -> 512/512/256 SDK maps <= 1 MB!)
# ---------------------------------------------------------------------------
def height_to_normal_rgb(h: np.ndarray, strength: float = 4.0) -> np.ndarray:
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


def build_seat_atlas(size: int = 2048) -> None:
    S = size
    # Array space: u goes 0->1 left-to-right; v goes 0->1 bottom-to-top (we flipud on save)
    u = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]

    rng = np.random.default_rng(1985)
    # 1. Pebble-grain vinyl noise (top deck)
    pebble = rng.normal(0.0, 0.025, (S, S)).astype(np.float32)

    # 2. Top Diamond Waffle-Quilt (~9 diamonds across rear width matching 31916.jpg & 31919.jpg!)
    # Top deck sits in u in [0.06..0.94], v in [0.25..0.97]
    s_top = np.clip((v - 0.25) / 0.72, 0.0, 1.0)
    x_m = (u - 0.5) * 0.155
    # Exact seat outline SDF in normalized width for debossed perimeter border groove!
    hw_map = np.zeros_like(v)
    for idx in range(S):
        sv = float(np.clip((idx / S - 0.25) / 0.72, 0.0, 1.0))
        hw_map[idx, 0] = half_width(sv)
    hw_2d = np.broadcast_to(hw_map, (S, S))
    edge_ratio = np.abs(x_m) / np.maximum(hw_2d, 0.004)
    border_dist = np.minimum(1.0 - edge_ratio, np.minimum(s_top / 0.045, (1.0 - s_top) / 0.045))
    perimeter_groove = np.exp(-((edge_ratio - 0.84) / 0.022) ** 2) * ((v >= 0.26) & (v <= 0.96)).astype(np.float32)
    outer_smooth = (edge_ratio > 0.855).astype(np.float32)

    # Crisp 45-deg diamond grid (~9 diamonds across 135mm rear width)
    du = (u - 0.5) * 14.2
    dv = (v - 0.61) * 19.6
    p = du + dv
    q = du - dv
    fp = np.abs((p - np.floor(p)) - 0.5) * 2.0  # 0 center, 1 seam
    fq = np.abs((q - np.floor(q)) - 0.5) * 2.0
    seam_dist = np.minimum(1.0 - fp, 1.0 - fq)
    # Crisp recessed V-grooves separating plump domed waffle pillows (matches 31919.jpg!)
    pillow = np.clip(seam_dist / 0.22, 0.0, 1.0) ** 0.55
    seam_groove = np.exp(-((seam_dist) / 0.055) ** 2)
    quilt_h = (0.28 + 0.58 * pillow - 0.26 * seam_groove) * (1.0 - outer_smooth * 0.75) + 0.55 * (outer_smooth * 0.75)
    quilt_h = np.clip(quilt_h - 0.30 * perimeter_groove, 0.05, 1.0)

    # 3. Embossed Oval Pivotal Patch at center (s = 0.455 -> v = 0.25 + 0.455*0.72 = 0.578, u = 0.5)
    pu = (u - 0.50) / 0.095
    pv = (v - 0.578) / 0.072
    pr = np.sqrt(pu * pu + pv * pv)
    patch_mask = np.clip((1.0 - pr) / 0.05, 0.0, 1.0)
    patch_ring = np.exp(-((pr - 0.90) / 0.048) ** 2)

    # Draw crisp Odyssey spoked wheel/compass + 'PIVOTAL' + Allen slit + rear 'AITKEN' embossed lettering
    emb_img = Image.new("L", (S, S), 0)
    ed = ImageDraw.Draw(emb_img)
    # Note: we draw in flipped (top-down PNG) coords first, then flip back to v-up array space!
    # So nose (v=0.97) is at TOP of image (y_img=0.03*S), rear (v=0.25) is at BOTTOM (y_img=0.75*S)!
    px_c = S * 0.50
    py_c = S * (1.0 - 0.578)
    rx_p, ry_p = S * 0.095, S * 0.072

    # Allen-bolt vertical slit
    slit_w = max(4, int(S * 0.0055))
    ed.line([(px_c, py_c - ry_p * 0.68), (px_c, py_c + ry_p * 0.68)], fill=255, width=slit_w)

    # Odyssey spoked-wheel emblem (upper half of oval patch, matching 31916.jpg)
    wy = py_c - ry_p * 0.26
    wr = S * 0.028
    ed.ellipse([px_c - wr, wy - wr, px_c + wr, wy + wr], outline=210, width=max(3, int(S * 0.004)))
    ed.ellipse([px_c - wr * 0.45, wy - wr * 0.45, px_c + wr * 0.45, wy + wr * 0.45], outline=200, width=max(2, int(S * 0.003)))
    for ang_d in range(0, 360, 45):
        ar = math.radians(ang_d)
        ed.line([(px_c + math.cos(ar) * wr * 0.2, wy + math.sin(ar) * wr * 0.2), (px_c + math.cos(ar) * wr * 1.15, wy + math.sin(ar) * wr * 1.15)], fill=200, width=max(2, int(S * 0.0025)))

    # 'PIVOTAL' text debossed on lower half of oval patch
    f_piv = load_font(int(S * 0.020), bold=True)
    bb_p = ed.textbbox((0, 0), "PIVOTAL", font=f_piv)
    ed.text((px_c - (bb_p[2] - bb_p[0]) * 0.5, py_c + ry_p * 0.16), "PIVOTAL", fill=215, font=f_piv)

    # Bold tonal embossed 'AITKEN' lettering across rear crown (s ~ 0.13 -> y_img ~ 0.655*S, matching 31916 & 31919!)
    f_ait = load_font(int(S * 0.072), bold=True)
    txt_a = "AITKEN"
    bb_a = ed.textbbox((0, 0), txt_a, font=f_ait)
    tw_a, th_a = bb_a[2] - bb_a[0], bb_a[3] - bb_a[1]
    ait_layer = Image.new("L", (tw_a + 32, th_a + 32), 0)
    ad = ImageDraw.Draw(ait_layer)
    ad.text((16 - bb_a[0], 16 - bb_a[1]), txt_a, fill=240, font=f_ait)
    # Match slight subtle rear curved arch proportion
    ait_rs = ait_layer.resize((int(S * 0.44), int(S * 0.105)), Image.Resampling.LANCZOS)
    emb_img.paste(ait_rs, (int(S * 0.50 - ait_rs.width * 0.5), int(S * 0.640 - ait_rs.height * 0.5)), ait_rs)

    emb_blur = np.flipud(np.asarray(emb_img.filter(ImageFilter.GaussianBlur(max(1.2, S * 0.0018))), dtype=np.float32) / 255.0)
    # Separate patch recess vs AITKEN rear emboss
    ait_mask = emb_blur * (1.0 - patch_mask)
    patch_emb = emb_blur * patch_mask

    # Combine top deck height (panel seam break at v=0.24)
    top_h = quilt_h * (1.0 - patch_mask) + (0.48 + 0.24 * patch_ring - 0.30 * patch_emb) * patch_mask
    top_h = np.clip(top_h - 0.28 * ait_mask + pebble, 0.0, 1.0)

    # 4. Side Skirt Woven Kevlar / Ballistic Nylon (v in [0.06..0.22] -- NO diamond quilt!)
    kev_a = np.sin(u * 260.0 * math.pi) * np.sin(v * 260.0 * math.pi)
    kev_b = np.sin((u + 0.5 / 260.0) * 260.0 * math.pi) * np.cos(v * 260.0 * math.pi)
    kevlar_weave = 0.5 + 0.30 * kev_a + 0.20 * kev_b
    kevlar_h = np.clip(0.46 + 0.14 * (kevlar_weave - 0.5) + pebble * 0.6, 0.0, 1.0)

    # 5. Underside Molded Nylon Shell (v in [0.00..0.06])
    shell_h = np.clip(0.50 + rng.normal(0.0, 0.015, (S, S)).astype(np.float32), 0.0, 1.0)

    is_top = (v >= 0.235).astype(np.float32)
    is_skirt = ((v >= 0.055) & (v < 0.235)).astype(np.float32)
    is_shell = (v < 0.055).astype(np.float32)

    height = top_h * is_top + kevlar_h * is_skirt + shell_h * is_shell
    # Panel seam transition crease right around v = 0.235
    panel_seam = np.exp(-((v - 0.235) / 0.006) ** 2)
    height = np.clip(height - 0.22 * panel_seam, 0.0, 1.0)

    # Flip vertically to standard PNG top-down layout
    h_img = np.flipud(height)
    top_img = np.flipud(is_top)
    skirt_img = np.flipud(is_skirt)
    shell_img = np.flipud(is_shell)
    seam_img = np.flipud(seam_groove * is_top * (1.0 - patch_mask) * (1.0 - outer_smooth))
    perim_img = np.flipud(perimeter_groove)
    patch_img = np.flipud(patch_mask * is_top)
    ait_img = np.flipud(ait_mask)
    kev_img = np.flipud(kevlar_weave * is_skirt)
    patch_ring_img = np.flipud(patch_ring * is_top)

    nrm_2k = height_to_normal_rgb(h_img, strength=7.2)
    ao = np.clip(0.52 + 0.54 * h_img - 0.24 * seam_img - 0.20 * perim_img - 0.14 * ait_img, 0.14, 1.0)
    # Matte pebbled vinyl top (~0.30 smoothness), rougher matte Kevlar skirt (~0.18), molded nylon (~0.24)
    smoothness = np.clip(
        (0.30 + 0.06 * h_img - 0.12 * seam_img - 0.08 * patch_img) * top_img
        + (0.18 + 0.04 * kev_img) * skirt_img
        + 0.24 * shell_img,
        0.08,
        0.48,
    )
    metallic = np.zeros_like(h_img)
    mask_2k = pack_mask(metallic, ao, smoothness)

    Image.fromarray(nrm_2k, mode="RGB").save(OUT_DIR / "aitken_normal.png")
    Image.fromarray((ao * 255).astype(np.uint8), mode="L").save(OUT_DIR / "aitken_ao.png")
    Image.fromarray(((1.0 - smoothness) * 255).astype(np.uint8), mode="L").save(OUT_DIR / "aitken_roughness.png")
    Image.fromarray(mask_2k, mode="RGBA").save(OUT_DIR / "aitken_hdrp_maskmap.png")

    # SDK-budget textures (512 alb, 512 nrm, 256 mask -> WAY under 1.0 MB!)
    Image.fromarray(nrm_2k, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_nrm.png")
    Image.fromarray(mask_2k, mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_mask.png")

    def render_color(top_rgb, skirt_rgb, patch_rgb, shell_rgb, slug):
        shade = 0.72 + 0.38 * h_img - 0.16 * seam_img - 0.12 * perim_img - 0.08 * ait_img
        rgb = np.zeros((S, S, 3), dtype=np.float32)
        for ch in range(3):
            c_top = top_rgb[ch] * shade * (1.0 - patch_img) + patch_rgb[ch] * (0.85 + 0.22 * patch_ring_img) * patch_img
            c_sk = skirt_rgb[ch] * (0.88 + 0.20 * kev_img)
            c_sh = shell_rgb[ch]
            rgb[..., ch] = c_top * top_img + c_sk * skirt_img + c_sh * shell_img
        arr = np.clip(rgb, 0, 255).astype(np.uint8)
        im2k = Image.fromarray(arr, mode="RGB")
        im2k.save(OUT_DIR / f"aitken_albedo_{slug}.png")
        im2k.resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / f"aitken_{slug}_alb.png")

    # Black photo-match (deep matte black waffle vinyl + deeper matte Kevlar side skirt)
    render_color((27, 27, 30), (19, 19, 21), (18, 18, 20), (16, 16, 18), "black")
    # Classic dark brown suede/vinyl colorway
    render_color((84, 52, 34), (56, 36, 24), (30, 22, 16), (20, 18, 16), "brown")


def make_mat(name: str, alb_path: Path, nrm_path: Path, mask_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.35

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
    nm.inputs["Strength"].default_value = 1.1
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
        bg.inputs["Color"].default_value = (0.08, 0.085, 0.095, 1.0)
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

    add_area("Key", (0.45, -0.35, 0.65), (0.0, 0.01, 0.0), 34.0, 0.85, (1.0, 0.97, 0.93))
    add_area("Fill", (-0.55, 0.30, 0.35), (0.0, 0.01, 0.0), 20.0, 1.0, (0.82, 0.88, 1.0))
    add_area("Rim", (0.0, 0.55, 0.25), (0.0, 0.01, 0.0), 24.0, 0.8, (1.0, 0.98, 0.96))
    add_area("Under", (0.20, -0.25, -0.55), (0.0, 0.0, -0.01), 16.0, 0.8, (0.95, 0.96, 1.0))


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
    print("[AitkenSeat] === 1. Generating 2048px Master + SDK PBR Atlas ===")
    build_seat_atlas(size=2048)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat_blk = make_mat("Aitken_Black", OUT_DIR / "aitken_albedo_black.png", OUT_DIR / "aitken_normal.png", OUT_DIR / "aitken_hdrp_maskmap.png")
    mat_brn = make_mat("Aitken_Brown", OUT_DIR / "aitken_albedo_brown.png", OUT_DIR / "aitken_normal.png", OUT_DIR / "aitken_hdrp_maskmap.png")

    seat = build_aitken_mesh()
    seat.data.materials.append(mat_blk)

    vs = [v.co for v in seat.data.vertices]
    xs, ys, zs = [-v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    print(f"[AitkenSeat] verts={len(vs)} faces={len(seat.data.polygons)} | Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}]")

    # Export FBX (axis_forward='Z', axis_up='Y'), GLB & OBJ
    bpy.ops.object.select_all(action='DESELECT')
    seat.select_set(True)
    bpy.context.view_layer.objects.active = seat
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_DIR / "BMX_Seat_Odyssey_AitkenMid.fbx"),
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        bake_space_transform=True,
        axis_forward='Z',
        axis_up='Y',
        object_types={'MESH'},
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
    )
    bpy.ops.export_scene.gltf(filepath=str(OUT_DIR / "odyssey_aitken_pivotal_seat.glb"), export_format='GLB', use_selection=True)
    bpy.ops.wm.obj_export(filepath=str(OUT_DIR / "odyssey_aitken_pivotal_seat.obj"), export_selected_objects=True, forward_axis='Z', up_axis='Y')

    # Render 2 transparent 256x256 shop icons
    setup_studio(transparent=True)
    for mat, cname in ((mat_blk, "Black"), (mat_brn, "Brown")):
        seat.data.materials[0] = mat
        render_cam(f"Icon_{cname}", (0.28, -0.18, 0.24), (0.0, 0.01, 0.005), 52.0, 256, 256, ICON_DIR / f"BMX_Seat_Odyssey_AitkenMid_{cname}_Icon.png")

    # Render 4-angle studio verification sheet matching user photos 31916-31920!
    seat.data.materials[0] = mat_blk
    bpy.context.scene.render.film_transparent = False
    tmp_paths = []
    angles = [
        ("TOP-DOWN (cf. 31916)",     (0.001, -0.02, 0.56), (0.0, 0.01, 0.005), 50.0),
        ("SIDE PROFILE (cf. 31917)", (0.46, 0.01, 0.04),   (0.0, 0.01, 0.00),  50.0),
        ("REAR 3/4 (cf. 31919)",     (0.25, -0.28, 0.23),  (0.0, 0.00, 0.01),  48.0),
        ("UNDERSIDE (cf. 31920)",    (0.18, -0.20, -0.44), (0.0, 0.00, -0.01), 48.0),
    ]
    for i, (lbl, loc, tgt, lens) in enumerate(angles):
        tp = OUT_DIR / f"_tmp_aitken_{i}.png"
        render_cam(f"Verify_{i}", loc, tgt, lens, 800, 600, tp)
        tmp_paths.append((lbl, tp))

    sheet = Image.new("RGB", (1600, 1200), (18, 20, 24))
    ds = ImageDraw.Draw(sheet)
    fl = load_font(22, bold=True)
    for i, (lbl, tp) in enumerate(tmp_paths):
        x0, y0 = (i % 2) * 800, (i // 2) * 600
        sheet.paste(Image.open(tp), (x0, y0))
        ds.text((x0 + 18, y0 + 14), lbl, fill=(235, 238, 242), font=fl)
        tp.unlink(missing_ok=True)
    sheet.save(OUT_DIR / "aitken_seat_verify.png")

    # Render 1920x1080 dual-colorway mod.io cover
    seat_brn = bpy.data.objects.new("Seat_Brown_Cover", seat.data.copy())
    seat_brn.data.materials[0] = mat_brn
    bpy.context.collection.objects.link(seat_brn)
    seat.location = Vector((-0.095, 0.0, 0.0))
    seat_brn.location = Vector((0.095, 0.0, 0.0))
    cover_p = OUT_DIR / "OdysseyAitkenSeatPack_cover_1920x1080.png"
    render_cam("CoverCam", (0.36, -0.34, 0.46), (0.0, 0.01, 0.00), 46.0, 1920, 1080, cover_p)
    cov = Image.open(cover_p).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 126], fill=(224, 228, 235))
    dc.text((70, 44), "ODYSSEY AITKEN MID PIVOTAL", fill=(242, 244, 247), font=load_font(42, bold=True))
    dc.text((72, 96), "BLACK  ·  BROWN   |   QUILTED VINYL  ·  KEVLAR SKIRT  ·  PIVOTAL SHELL", fill=(186, 192, 204), font=load_font(20, bold=True))
    cov.save(cover_p)

    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "aitken_seat_master.blend"))
    print("[AitkenSeat] === DONE ===")


if __name__ == "__main__":
    main()
