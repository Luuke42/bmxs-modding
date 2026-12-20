"""Blender 5.3 AAA v2 Generator for LIF NBD 20x2.30" Blackwall BMX Park/Street Tire.

Photo-matched 1:1 to both user-uploaded KHE MAC2 / MAC2+ 20x2.30" Black BMX reference photos
on the official MashBox SDK MG_Tire pipeline (Blackwall ONLY — single prefab + single 256x256 icon):
  - BMX_Tire_LIF_NBD_Black  (Deep matte vulcanized blackwall + dense 68-cycle MAC2+ feather-wing
                             tread + subtle dark-on-dark embossed molded sidewall lettering +
                             ultra-clean tapered orange/white LIF BIKES [L] NBD+ hotpatch)

Mesh & UV Layout:
  - 64 x 24 smooth plump 20x2.30" cross-section (1,749 Unity verts <= 2,000 SDK cap)
  - map1 (UV0):    U in [0..17] exact integer super-period wrapping (17 x 4 = 68 exact MAC2+
                   feather-wing tread cycles / 360 deg, zero seam, ~24.44 mm pitch matching
                   user_ref02 1:1, plus natural ~81 mm sidewall mold-spec length), V in [0..1]
                   true cross-section arc length
  - Sticker (UV1): 2 opposing upper-sidewall hotpatch ribbons per flank (12 & 6 o'clock),
                   exact physical L_arc x H_strip aspect-corrected, upright L->R on BOTH flanks
  - Inside (UV2):  V in [0.05..0.20] strictly OUTSIDE InsideTireMask.png alpha band
                   [0.316..0.706] so OneMinus(A) = 1.0 everywhere

SDK Texture Budgets:
  - BM 256px, SidewallMask 256px, NM 512px, MM 512px (R=0, B=0 dent-free),
    Sticker 512x512 RGBA (supersampled SDF anti-aliased & JFA-dilated), empty 4x4 transparent RGBA.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\khe-mac2-tires")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Tire physical dimensions (BMX Streets validated 20x2.30" rim fit)
OUTER_R = 0.2645
BEAD_R = 0.2030
HALF_WIDTH_M = 0.0305
N_CIRC = 64
N_PROF = 24
U_TILE = 17           # Exact integer UV0 super-periods around 360 deg (zero seam, ~81 mm sidewall span)
CYCLES_PER_TILE = 4   # 17 * 4 = 68 exact MAC2+ feather-wing cycles / 360 deg (~24.44 mm pitch, 1.62x denser!)

# Upper-sidewall Sticker UV1 quad strip (2 opposing patches per flank: 12 & 6 o'clock)
# Spanning j=1..4 (~25.4 mm physical radial strip) gives ~10.4:1 aspect ratio (< 16x aniso!)
# with generous lower transparent margin so the slim graphic sits right beneath the tread shoulder!
PATCH_SPAN = 12       # 12/64 * 360 = 67.5 deg arc (visible graphic ~62 deg matching user_ref01)
PATCH_STARTS = (58, 26)
LEFT_J0, LEFT_J1 = 1, 4
RIGHT_J0, RIGHT_J1 = N_PROF - 4, N_PROF - 1
UV1_U_MIN, UV1_U_MAX = 0.02, 0.98
UV1_V_MIN, UV1_V_MAX = 0.04, 0.96


def u2b(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


def load_font(size: int, style: str = "heavy") -> ImageFont.FreeTypeFont:
    table = {
        "heavy": [
            r"C:\Windows\Fonts\ariblk.ttf",
            r"C:\Windows\Fonts\seguibl.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
        ],
        "bold": [
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\bahnschrift.ttf",
        ],
        "light": [
            r"C:\Windows\Fonts\segoeuisl.ttf",
            r"C:\Windows\Fonts\segoeuil.ttf",
            r"C:\Windows\Fonts\calibril.ttf",
            r"C:\Windows\Fonts\arial.ttf",
        ],
        "condensed": [
            r"C:\Windows\Fonts\arialnb.ttf",
            r"C:\Windows\Fonts\bahnschrift.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
        ],
    }
    for p in table.get(style, table["bold"]):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def clean_stale_lif_outputs() -> None:
    for p in FBX_DIR.glob("BMX_Tire_LIF_NBD*.fbx"):
        p.unlink()
    for p in TEX_DIR.glob("lif_nbd_*.png"):
        p.unlink()
    for p in ICON_DIR.glob("BMX_Tire_LIF_NBD*.png"):
        p.unlink()
    for p in OUT_DIR.glob("lif_nbd_*_sticker*.png"):
        p.unlink()


# ---------------------------------------------------------------------------
# Cross-Section Profile (Plump 20x2.30" BMX Casing, Arc-Length Parameterized)
# ---------------------------------------------------------------------------
def compute_tire_profile(
    outer_r: float = OUTER_R,
    bead_r: float = BEAD_R,
    half_width_m: float = HALF_WIDTH_M,
    n_prof: int = N_PROF,
) -> Tuple[List[Tuple[float, float, float]], float]:
    """Return list of (x, r, v0_arc_length) for j=0..n_prof and total cross-section arc length (m)."""
    ang_max = math.radians(132.0)
    c_min = math.cos(ang_max)
    raw: List[Tuple[float, float]] = []
    for j in range(n_prof + 1):
        s = j / n_prof
        ang = -ang_max + 2.0 * ang_max * s
        if abs(s - 0.5) < 1e-6:
            r = outer_r
            x = 0.0
        else:
            r_norm = max(0.0, (math.cos(ang) - c_min) / (1.0 - c_min))
            r = bead_r + (outer_r - bead_r) * math.pow(r_norm, 0.78)
            a_abs = abs(ang)
            if a_abs > math.pi * 0.5:
                ut = min(1.0, (a_abs - math.pi * 0.5) / (ang_max - math.pi * 0.5))
                tuck = 1.0 - 0.22 * ut * ut * (3.0 - 2.0 * ut)
            else:
                tuck = 1.0
            x = half_width_m * math.sin(ang) * tuck
        raw.append((x, r))

    arc = [0.0]
    for j in range(1, len(raw)):
        arc.append(arc[-1] + math.hypot(raw[j][0] - raw[j - 1][0], raw[j][1] - raw[j - 1][1]))
    total_arc = arc[-1]
    profile = [(raw[j][0], raw[j][1], arc[j] / total_arc) for j in range(len(raw))]
    return profile, total_arc


def compute_sticker_physical_dims(profile: List[Tuple[float, float, float]]) -> Tuple[float, float, float, float]:
    """Compute exact physical dimensions (L_arc_m, H_strip_m, W_uv_m, H_uv_m) for the UV1 quad strip."""
    h_strip = 0.0
    for j in range(LEFT_J0, LEFT_J1):
        h_strip += math.hypot(
            profile[j + 1][0] - profile[j][0],
            profile[j + 1][1] - profile[j][1],
        )
    # Radius at the upper sidewall band where the slim ribbon actually sits (~74% up the j=1..4 strip)
    r_lo = profile[LEFT_J0][1]
    r_hi = profile[LEFT_J1][1]
    r_ribbon = r_lo + 0.72 * (r_hi - r_lo)
    l_arc = (PATCH_SPAN / N_CIRC) * 2.0 * math.pi * r_ribbon
    w_uv = l_arc / (UV1_U_MAX - UV1_U_MIN)
    h_uv = h_strip / (UV1_V_MAX - UV1_V_MIN)
    return l_arc, h_strip, w_uv, h_uv


# ---------------------------------------------------------------------------
# PBR Texture Helpers (MG_Tire HDRP)
# ---------------------------------------------------------------------------
def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sd_segment_periodic(
    x_mm: np.ndarray,
    y_mm: np.ndarray,
    p_mm: float,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> np.ndarray:
    """Exact Euclidean distance (mm) to a line segment wrapped periodically along X with period p_mm."""
    dx = x1 - x0
    dy = y1 - y0
    denom = dx * dx + dy * dy + 1e-12
    best_d2 = np.full_like(x_mm, 1e12, dtype=np.float32)
    for shift in (-p_mm, 0.0, p_mm):
        px = x_mm - (x0 + shift)
        py = y_mm - y0
        t = np.clip((px * dx + py * dy) / denom, 0.0, 1.0)
        rx = px - t * dx
        ry = py - t * dy
        d2 = rx * rx + ry * ry
        best_d2 = np.minimum(best_d2, d2)
    return np.sqrt(best_d2)


def sd_triangle_periodic(
    x_mm: np.ndarray,
    y_mm: np.ndarray,
    p_mm: float,
    a: Tuple[float, float],
    b: Tuple[float, float],
    c: Tuple[float, float],
) -> np.ndarray:
    """Signed distance (mm, <= 0 inside) to a filled triangle wrapped periodically along X."""
    best = np.full_like(x_mm, 1e6, dtype=np.float32)
    ax, ay = a
    bx, by = b
    cx, cy = c
    # Ensure consistent winding via cross product sign
    area2 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if area2 < 0:
        bx, by, cx, cy = cx, cy, bx, by
    edges = [
        (ax, ay, bx, by),
        (bx, by, cx, cy),
        (cx, cy, ax, ay),
    ]
    for shift in (-p_mm, 0.0, p_mm):
        px = x_mm - shift
        py = y_mm
        min_d2 = np.full_like(x_mm, 1e12, dtype=np.float32)
        inside = np.ones_like(x_mm, dtype=bool)
        for ex0, ey0, ex1, ey1 in edges:
            edx, edy = ex1 - ex0, ey1 - ey0
            vx, vy = px - ex0, py - ey0
            # Left of directed edge -> inside (CCW winding)
            inside &= (edx * vy - edy * vx) >= 0.0
            t = np.clip((vx * edx + vy * edy) / (edx * edx + edy * edy + 1e-12), 0.0, 1.0)
            rx = vx - t * edx
            ry = vy - t * edy
            min_d2 = np.minimum(min_d2, rx * rx + ry * ry)
        sd = np.where(inside, -np.sqrt(min_d2), np.sqrt(min_d2))
        best = np.minimum(best, sd)
    return best


def groove_profile(dist_mm: np.ndarray, half_w_mm: float, bevel_mm: float, depth: float = 1.0) -> np.ndarray:
    """Smooth trapezoidal groove profile (1.0 at bottom, 0.0 outside) for clean aliasing-free normals."""
    inner = max(0.0, half_w_mm - bevel_mm)
    return depth * (1.0 - smoothstep(inner, half_w_mm + bevel_mm, dist_mm))


def height_to_normal_rgb(
    h_mm: np.ndarray,
    pitch_mm: float,
    total_v_mm: float,
    strength: float = 1.0,
) -> np.ndarray:
    """Periodic wrap-safe OpenGL +Y tangent normal map with true physical metric scaling."""
    s = h_mm.shape[0]
    dx_mm = pitch_mm / s
    dy_mm = total_v_mm / s
    dh_dx = (np.roll(h_mm, -1, axis=1) - np.roll(h_mm, 1, axis=1)) / (2.0 * dx_mm)
    # Row 0 is V=1.0, row S-1 is V=0.0 -> increasing row index is decreasing V
    dh_dv = (np.roll(h_mm, 1, axis=0) - np.roll(h_mm, -1, axis=0)) / (2.0 * dy_mm)
    nx = -dh_dx * strength
    ny = -dh_dv * strength
    nz = np.ones_like(h_mm, dtype=np.float32)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def pack_tire_mask(ao: np.ndarray, height: np.ndarray, smoothness: np.ndarray) -> np.ndarray:
    """Exact MG_Tire MaskMap: R=0 (Metallic), G=AO, B=Height (0=smooth dent-free), A=Smoothness."""
    r = np.zeros_like(ao, dtype=np.float32)
    rgba = np.stack([r, np.clip(ao, 0.0, 1.0), np.clip(height, 0.0, 1.0), np.clip(smoothness, 0.0, 1.0)], axis=-1)
    return np.clip(rgba * 255.0, 0, 255).astype(np.uint8)


def jfa_dilate_rgb(rgba_u8: np.ndarray, alpha_thresh: int = 20) -> np.ndarray:
    """Jump Flood RGB dilation across transparent pixels so sticker mipmaps never get dark/grey halos."""
    h, w, _ = rgba_u8.shape
    mask = rgba_u8[..., 3] >= alpha_thresh
    if not np.any(mask) or np.all(mask):
        return rgba_u8
    yy, xx = np.mgrid[0:h, 0:w].astype(np.int32)
    seed_y = np.where(mask, yy, -1)
    seed_x = np.where(mask, xx, -1)
    step = 1
    while step < max(h, w):
        step <<= 1
    step >>= 1
    offsets = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
    while step >= 1:
        best_y = seed_y.copy()
        best_x = seed_x.copy()
        valid = best_y >= 0
        best_d = np.where(valid, (yy - best_y) ** 2 + (xx - best_x) ** 2, 1 << 30).astype(np.int32)
        for ox, oy in offsets:
            ny = np.clip(yy + oy * step, 0, h - 1)
            nx = np.clip(xx + ox * step, 0, w - 1)
            cy = seed_y[ny, nx]
            cx = seed_x[ny, nx]
            cd = (yy - cy) ** 2 + (xx - cx) ** 2
            better = (cy >= 0) & (cd < best_d)
            best_d = np.where(better, cd, best_d)
            best_y = np.where(better, cy, best_y)
            best_x = np.where(better, cx, best_x)
        seed_y, seed_x = best_y, best_x
        step >>= 1
    out = rgba_u8.copy()
    sy = np.clip(seed_y, 0, h - 1)
    sx = np.clip(seed_x, 0, w - 1)
    fill = rgba_u8[sy, sx, :3]
    out[..., :3] = np.where(
        mask[..., None],
        rgba_u8[..., :3],
        np.where((seed_y >= 0)[..., None], fill, rgba_u8[..., :3]),
    )
    return out


# ---------------------------------------------------------------------------
# Exact Photo-Matched KHE MAC2+ v2 Feather-Wing Tread & Embossed Sidewall
# ---------------------------------------------------------------------------
def _render_sidewall_mold_relief(s: int) -> np.ndarray:
    """Subtle dark-on-dark molded sidewall height relief (NEVER painted white!).

    Placed cleanly along the mid/lower matte black sidewall at |dv| in [0.398..0.432]
    (below the upper-sidewall hotpatch ribbon and right above the raised bead-seat rib),
    reading UPRIGHT L->R on BOTH flanks (verified against build_tire_mesh UV0 winding!).
    """
    strip_w = s
    strip_h = max(32, int(round(s * 0.036)))
    im = Image.new("L", (strip_w, strip_h), 0)
    d = ImageDraw.Draw(im)
    f_mold = load_font(int(strip_h * 0.62), style="condensed")
    spec_text = "20 x 2.30    MAX 110 PSI    LIF NBD"
    bbox = d.textbbox((0, 0), spec_text, font=f_mold)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    # Center text cleanly within one ~81 mm super-period with slight horizontal breathing room
    tx = max(8, (strip_w - tw) // 2 - bbox[0])
    ty = max(2, (strip_h - th) // 2 - bbox[1])
    d.text((tx, ty), spec_text, fill=235, font=f_mold, stroke_width=1, stroke_fill=235)
    # Soft 1.2 px molding bevel so letter edges catch realistic smooth grazing speculars in 512px NM
    im = im.filter(ImageFilter.GaussianBlur(radius=1.35))
    arr = np.asarray(im, dtype=np.float32) / 255.0

    # Row 0 = V=1.0 (right bead), Row S-1 = V=0.0 (left bead)
    # Left flank  (v0 in [0..0.5],  dv = 0.5 - v0): rows [0.5 + 0.396 .. 0.5 + 0.432] -> arr upright
    # Right flank (v0 in [0.5..1],  dv = v0 - 0.5): rows [0.5 - 0.432 .. 0.5 - 0.396] -> arr[::-1, ::-1] upright
    full = np.zeros((s, s), dtype=np.float32)
    y_top0 = int(round(s * (0.5 - 0.432)))
    y_bot0 = int(round(s * (0.5 + 0.396)))
    if y_top0 >= 0 and y_top0 + strip_h <= s:
        full[y_top0:y_top0 + strip_h, :] = arr[::-1, ::-1]
    if y_bot0 >= 0 and y_bot0 + strip_h <= s:
        full[y_bot0:y_bot0 + strip_h, :] = arr
    return full


def build_lif_nbd_textures(total_profile_arc_m: float, size: int = 2048) -> None:
    """Photo-matched v2 KHE MAC2+ dense feather-wing tread + embossed matte black rubber textures."""
    S = size
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
    # Row 0 = V=1.0 (right bead), Row S-1 = V=0.0 (left bead)
    v_top = 1.0 - yy
    dv_signed = v_top - 0.5      # [-0.5 .. +0.5], 0 at crown center
    dv = np.abs(dv_signed)

    # Physical millimeter coordinates for exact isotropic bevel widths and true 3D normal slopes
    tile_mm = (2.0 * math.pi * OUTER_R / U_TILE) * 1000.0   # ~97.76 mm per UV0 super-period (4 tread cycles)
    pitch_mm = tile_mm / float(CYCLES_PER_TILE)             # ~24.44 mm per MAC2+ feather-wing cycle (68 / 360 deg!)
    total_v_mm = total_profile_arc_m * 1000.0               # ~163.57 mm bead-to-bead
    print(
        f"[LifNbd] Tread physical scale: U_TILE={U_TILE} x {CYCLES_PER_TILE} = {U_TILE * CYCLES_PER_TILE} cycles | "
        f"pitch={pitch_mm:.2f}mm tile={tile_mm:.2f}mm total_v={total_v_mm:.2f}mm"
    )

    # Evaluate 1 periodic MAC2+ cycle in local cycle-millimeters, wrapped cleanly 4x across xx in [0..1)
    u_cyc = (xx * float(CYCLES_PER_TILE)) % 1.0
    x_mm = u_cyc * pitch_mm
    y_mm = dv * total_v_mm

    def u2x(u_val: float) -> float:
        return u_val * pitch_mm

    def dv2y(dv_val: float) -> float:
        return dv_val * total_v_mm

    g = np.zeros((S, S), dtype=np.float32)

    def add_seg(u0: float, d0: float, u1: float, d1: float, half_w_mm: float, bevel_mm: float = 0.28, depth: float = 1.0) -> None:
        nonlocal g
        dist = sd_segment_periodic(x_mm, y_mm, pitch_mm, u2x(u0), dv2y(d0), u2x(u1), dv2y(d1))
        g = np.maximum(g, groove_profile(dist, half_w_mm, bevel_mm, depth))

    def add_tri(p0: Tuple[float, float], p1: Tuple[float, float], p2: Tuple[float, float], bevel_mm: float = 0.24, depth: float = 0.88) -> None:
        nonlocal g
        sd = sd_triangle_periodic(
            x_mm, y_mm, pitch_mm,
            (u2x(p0[0]), dv2y(p0[1])),
            (u2x(p1[0]), dv2y(p1[1])),
            (u2x(p2[0]), dv2y(p2[1])),
        )
        g = np.maximum(g, depth * (1.0 - smoothstep(-bevel_mm * 0.35, bevel_mm, sd)))

    # 1. Crisp hairline mold groove dead-center along dv = 0 (splits the narrow smooth center spine!)
    center_hairline = groove_profile(y_mm, half_w_mm=0.50, bevel_mm=0.24, depth=0.95)
    g = np.maximum(g, center_hairline)

    # 2. Narrow continuous fast-rolling center spine (|dv| in [0.000..0.045] -> ~14.8% of tread width!)
    #    - Tight ~28.5 deg inward chevron groove once per cycle meeting the flanking channel midpoint (1:1 user_ref02!)
    add_seg(0.26, 0.000, 0.43, 0.046, half_w_mm=0.48, bevel_mm=0.22, depth=0.82)

    # 3. Clean stepped longitudinal flanking channel + iconic MAC2 inner hook/barb (|dv| ~ 0.046..0.070)
    #    - Straight vertical channel along outer edge of center spine from Primary root (u=0.06) to barb tip (u=0.74)
    #    - Crisp upward-outward hook stepping cleanly into the bridged Secondary groove (ZERO floating spurs!)
    #    - Solid narrow rubber bridge from u=0.78..1.02 connecting center spine cleanly into the next primary rib
    add_seg(0.06, 0.046, 0.74, 0.046, half_w_mm=0.76, bevel_mm=0.26, depth=0.97)
    add_seg(0.74, 0.046, 0.64, 0.070, half_w_mm=0.72, bevel_mm=0.25, depth=0.94)

    # 4. Tightly-packed parallel ~28.5 deg swept-back primary + bridged secondary feather-wing grooves
    #    Exact half-cycle (+0.50) parallel spacing across flank dv in [0.046..0.278] (width 37.95 mm, delta_u=0.84 -> 28.4 deg!)
    #    Leaves sleek ~10.5mm parallel closely-sliced feather-wing rubber ribs (NOT chunky wedges!)
    #    4a. Full-length Primary Diagonal Feather-Wing Groove (inner channel -> outer shoulder border)
    add_seg(0.06, 0.046, 0.47, 0.162, half_w_mm=0.84, bevel_mm=0.27, depth=1.00)
    add_seg(0.47, 0.162, 0.90, 0.278, half_w_mm=0.86, bevel_mm=0.27, depth=1.00)

    #    4b. Bridged Secondary Parallel Feather-Wing Groove (exact +0.495 midpoint, strictly parallel!)
    add_seg(0.64, 0.070, 0.965, 0.162, half_w_mm=0.80, bevel_mm=0.26, depth=0.97)
    add_seg(0.965, 0.162, 1.195, 0.224, half_w_mm=0.80, bevel_mm=0.26, depth=0.97)
    #        Sleek compact MAC2+ outer shoulder Y-fork (dv: 0.224 -> 0.278, matches user_ref01 & user_ref02!)
    add_seg(1.195, 0.224, 1.395, 0.278, half_w_mm=0.74, bevel_mm=0.25, depth=0.93)
    add_seg(1.195, 0.224, 1.02, 0.278, half_w_mm=0.68, bevel_mm=0.25, depth=0.88)

    # 5. Clean continuous outer shoulder border groove (|dv| = 0.278) + fine regular notched edge lip
    shoulder_groove = groove_profile(np.abs(y_mm - dv2y(0.278)), half_w_mm=0.68, bevel_mm=0.25, depth=0.92)
    g = np.maximum(g, shoulder_groove)
    #    Fine regular shoulder edge lip notches every half-cycle (matching user_ref01 & user_ref02!)
    add_seg(0.90, 0.278, 0.97, 0.301, half_w_mm=0.56, bevel_mm=0.24, depth=0.74)
    add_seg(1.395, 0.278, 1.465, 0.301, half_w_mm=0.56, bevel_mm=0.24, depth=0.74)

    # Restrict tread grooves strictly inside the tread cap (|dv| <= 0.304)
    tread_cap = 1.0 - smoothstep(0.299, 0.308, dv)
    g *= tread_cap

    # 6. Physical tread relief heightfield in millimeters
    #    Velvety matte fine rubber micro-grain on flat block faces (zero generic cross-hatch / knurling!)
    rng = np.random.default_rng(20261220)
    fine_grain = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)
    fine_grain = (
        0.44 * fine_grain
        + 0.14 * (
            np.roll(fine_grain, 1, axis=0)
            + np.roll(fine_grain, -1, axis=0)
            + np.roll(fine_grain, 1, axis=1)
            + np.roll(fine_grain, -1, axis=1)
        )
    )

    # Subtle high-TPI diagonal nylon casing weave on smooth sidewall (strictly periodic in U!)
    sw_mask_f = smoothstep(0.303, 0.312, dv)
    sw_casing_band = sw_mask_f * (1.0 - smoothstep(0.432, 0.440, dv))
    n_cord_u = int(round(tile_mm * 0.72 / 1.15))  # exact integer cord cycles per UV0 tile -> zero seam!
    v_mm_abs = dv * total_v_mm
    diag_phase = 2.0 * math.pi * (n_cord_u * xx + (n_cord_u / tile_mm) * v_mm_abs * 0.96)
    nylon_cords = 0.015 * np.sin(diag_phase) * sw_casing_band

    # Authentic subtle dark-on-dark embossed molded sidewall lettering (NEVER painted white!)
    # Upright L->R on BOTH flanks along mid/lower matte black sidewall (|dv| in [0.396..0.432])
    mold_text_mask = _render_sidewall_mold_relief(S) * sw_casing_band
    mold_text = 0.072 * mold_text_mask
    # Gently calm nylon cords directly beneath raised molded letters so letters read crisply in grazing light
    nylon_cords *= (1.0 - 0.65 * mold_text_mask)

    # Clean circumferential sidewall molding features: shoulder step + crisp raised bead-seat rib + bead stipple
    shoulder_step_rib = 0.14 * np.exp(-((dv - 0.314) / 0.0020) ** 2)
    rim_seat_rib = (
        0.50 * np.exp(-((dv - 0.442) / 0.0026) ** 2)
        - 0.17 * np.exp(-((dv - 0.448) / 0.0019) ** 2)
        + 0.14 * np.exp(-((dv - 0.455) / 0.0030) ** 2)
    )
    bead_stipple_band = smoothstep(0.450, 0.458, dv) * (1.0 - smoothstep(0.484, 0.492, dv))
    bead_stipple = 0.040 * bead_stipple_band * fine_grain

    # Steep chiseled physical heightfield (2.85 mm tread depth matching Anima MTT's crisp relief bar!)
    h_mm = (
        2.85 * tread_cap * (1.0 - g)
        + 0.024 * tread_cap * (1.0 - 0.85 * g) * fine_grain
        + 0.010 * sw_mask_f * fine_grain
        + nylon_cords
        + shoulder_step_rib
        + rim_seat_rib
        + bead_stipple
        + mold_text
    ).astype(np.float32)

    # 7. Deep matte vulcanized charcoal-black rubber BaseMap (lum strictly in [11..28]/255)
    lum_255 = (
        24.5 * tread_cap
        + 18.8 * (1.0 - tread_cap)
        - 13.5 * g
        + 1.8 * rim_seat_rib
        + 1.1 * fine_grain
    )
    lum = np.clip(lum_255, 11.2, 27.6) / 255.0
    bm_rgb = np.stack([lum * 0.985, lum * 0.995, lum * 1.016], axis=-1)
    bm_u8 = np.clip(np.round(bm_rgb * 255.0), 11, 28).astype(np.uint8)
    print(f"[LifNbd] BM lum stats: min={bm_u8.min()} p50={int(np.median(bm_u8))} max={bm_u8.max()} mean={bm_u8.mean():.1f}")

    Image.fromarray(bm_u8, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "lif_nbd_bm_1k.png")
    Image.fromarray(bm_u8, mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_bm.png")

    nm_full = height_to_normal_rgb(h_mm, pitch_mm=tile_mm, total_v_mm=total_v_mm, strength=1.26)
    Image.fromarray(nm_full, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "lif_nbd_nm_1k.png")
    Image.fromarray(nm_full, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_nm.png")

    # MaskMap (R=0 Metallic, G=deep steep trench AO, B=0 Height/dent-free, A=velvety matte smoothness ~0.16..0.26)
    ao = np.clip(0.97 - 0.74 * g - 0.03 * sw_mask_f + 0.012 * fine_grain, 0.20, 0.97)
    sm = np.clip(
        0.252 * tread_cap
        + 0.212 * (1.0 - tread_cap)
        - 0.150 * g
        + 0.024 * rim_seat_rib
        + 0.014 * mold_text_mask
        + 0.012 * fine_grain
        + 0.006 * nylon_cords,
        0.10,
        0.27,
    )
    ht_zero = np.zeros((S, S), dtype=np.float32)  # zero tessellation -> dent-free silhouette!
    mm_full = pack_tire_mask(ao, ht_zero, sm)
    Image.fromarray(mm_full, mode="RGBA").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "lif_nbd_mm_1k.png")
    Image.fromarray(mm_full, mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_mm.png")

    sw_u8 = np.clip(sw_mask_f * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(sw_u8, mode="L").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_sidewall_mask.png")
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(TEX_DIR / "lif_nbd_empty_rgba.png")

    # Diagnostic vertical top-down tread preview (matches user_ref02 orientation for 1:1 visual check!)
    r0 = int(S * 0.18)
    r1 = int(S * 0.82)
    tread_strip = np.clip(
        (0.26 + 0.66 * (1.0 - g[r0:r1, :]) * tread_cap[r0:r1, :] + 0.06 * (nm_full[r0:r1, :, 0].astype(np.float32) / 255.0 - 0.5)) * 255.0,
        0, 255,
    ).astype(np.uint8)
    rot_strip = np.rot90(tread_strip, k=3)  # u increases downward -> chevrons point UP (^) matching user_ref02!
    tiled = np.vstack([rot_strip, rot_strip])  # 8 cycles vertically (exact user_ref02 crop length!)
    Image.fromarray(tiled, mode="L").resize((640, 960), Image.Resampling.LANCZOS).save(OUT_DIR / "lif_nbd_tread_diag_preview.png")


# ---------------------------------------------------------------------------
# Exact Photo-Matched Sidewall Ribbon Graphic (Physical Aspect-Corrected)
# ---------------------------------------------------------------------------
def _draw_aa_poly(
    canvas: Image.Image,
    poly: List[Tuple[float, float]],
    color: Tuple[int, int, int, int],
    ss: int = 4,
) -> None:
    """Supersampled anti-aliased polygon drawing (eliminates PIL 1-bit jagged edges completely!)."""
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    pad = 4
    x0 = max(0, int(math.floor(min(xs))) - pad)
    y0 = max(0, int(math.floor(min(ys))) - pad)
    x1 = min(canvas.width, int(math.ceil(max(xs))) + pad)
    y1 = min(canvas.height, int(math.ceil(max(ys))) + pad)
    bw, bh = x1 - x0, y1 - y0
    if bw <= 0 or bh <= 0:
        return
    hi = Image.new("RGBA", (bw * ss, bh * ss), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hi)
    pts_hi = [((px - x0) * ss, (py - y0) * ss) for (px, py) in poly]
    hd.polygon(pts_hi, fill=color)
    lo = hi.resize((bw, bh), Image.Resampling.LANCZOS)
    canvas.alpha_composite(lo, (x0, y0))


def _render_tight_text(
    text: str,
    font: ImageFont.FreeTypeFont,
    color: Tuple[int, int, int, int],
    x_scale: float = 1.0,
    stroke_w: int = 0,
) -> Image.Image:
    """Render text cropped tightly to exact ink bounds so cap-top and baseline align identically."""
    tmp = Image.new("RGBA", (5000, 1400), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    td.text((240, 220), text, font=font, fill=color, stroke_width=stroke_w, stroke_fill=color)
    bbox = tmp.getbbox()
    if bbox is None:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    crop = tmp.crop(bbox)
    if abs(x_scale - 1.0) > 1e-3:
        new_w = max(1, int(round(crop.width * x_scale)))
        crop = crop.resize((new_w, crop.height), Image.Resampling.LANCZOS)
    return crop


def _render_tracked_text(
    text: str,
    font: ImageFont.FreeTypeFont,
    color: Tuple[int, int, int, int],
    target_h: int,
    tracking_px: int = 10,
    x_scale: float = 1.0,
    stroke_w: int = 0,
) -> Image.Image:
    """Render uppercase word with uniform cap height == target_h and crisp custom tracking."""
    glyphs = [_render_tight_text(ch, font, color, x_scale=1.0, stroke_w=stroke_w) for ch in text]
    max_gh = max(g.height for g in glyphs)
    scale = target_h / float(max_gh)
    scaled = []
    for g in glyphs:
        nw = max(1, int(round(g.width * scale * x_scale)))
        nh = max(1, int(round(g.height * scale)))
        scaled.append(g.resize((nw, nh), Image.Resampling.LANCZOS))
    total_w = sum(g.width for g in scaled) + tracking_px * max(0, len(scaled) - 1)
    out = Image.new("RGBA", (total_w, target_h), (0, 0, 0, 0))
    cx = 0
    for g in scaled:
        out.alpha_composite(g, (cx, target_h - g.height))
        cx += g.width + tracking_px
    return out


def draw_lif_nbd_black_sticker(w_uv_m: float, h_uv_m: float) -> None:
    """Draw the slim curved LIF BIKES [L] NBD+ upper-sidewall hotpatch matching user_ref01 + user_ref02 1:1.

    Uses 2x vertical supersampling (H=1024 -> 512px) plus exact analytical SDF anti-aliased
    speed-wings with firmer minimum tip thickness + JFA RGB dilation so the 4 warm-orange
    (#E87E24) speed-wing stripes stay razor-smooth and unbroken down to their needle tips!
    """
    aspect = w_uv_m / h_uv_m
    H = 1024  # 2x vertical supersampling over 512px output (ZERO vertical upscaling!)
    W = int(round(H * aspect))
    print(f"[LifNbd] Sticker physical UV box: {w_uv_m*1000:.1f}mm x {h_uv_m*1000:.1f}mm (aspect {aspect:.2f}:1) -> canvas {W}x{H}")

    orange = (232, 126, 36, 255)        # #E87E24 warm KHE-style orange
    white_bold = (246, 247, 249, 255)   # crisp bright white for LIF & NBD
    silver_thin = (224, 228, 234, 255)  # clean light white-silver for BIKES & +

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # Physical strip spans j=1 (r=0.212, rim rib) to j=4 (r=0.234, tread shoulder), H_uv ~ 27.6 mm.
    # Place the slim ~9.6 mm ribbon in the UPPER sidewall band just beneath the tread shoulder:
    #   y_top = 0.155 * H (~2.8 mm below tread shoulder edge)
    #   h_text = 0.355 * H (~9.8 mm tall, exact 1:1 match to user_ref01!)
    #   bottom ~49% stays transparent so lower-mid embossed sidewall lettering never collides!
    h_text = int(round(H * 0.355))
    y_top = int(round(H * 0.155))

    f_heavy = load_font(int(h_text * 1.40), style="heavy")
    f_light = load_font(int(h_text * 1.40), style="light")

    # Slightly generous letter tracking so EVERY character stays razor-separated at 512px horizontal!
    im_lif = _render_tracked_text("LIF", f_heavy, white_bold, target_h=h_text, tracking_px=int(h_text * 0.10), x_scale=1.18)
    im_nbd = _render_tracked_text("NBD", f_heavy, white_bold, target_h=h_text, tracking_px=int(h_text * 0.10), x_scale=1.16)
    im_bikes = _render_tracked_text("BIKES", f_light, silver_thin, target_h=h_text, tracking_px=int(h_text * 0.08), x_scale=0.96, stroke_w=7)
    plus_h = int(round(h_text * 0.56))
    im_plus = _render_tracked_text("+", f_light, silver_thin, target_h=plus_h, tracking_px=0, x_scale=1.0, stroke_w=9)

    # Exact horizontal balance matching user_ref01 & khe_mac2_plus_01_official_side.jpg (~62 deg arc)
    # Fill ~91% of the horizontal canvas width for maximum horizontal sharpness!
    w_badge = int(round(h_text * 1.85))
    gap_wing = int(round(h_text * 0.38))
    gap_lif_bikes = int(round(h_text * 0.18))
    gap_badge = int(round(h_text * 0.38))
    gap_plus = int(round(h_text * 0.18))

    center_core_w = (
        im_lif.width + gap_lif_bikes + im_bikes.width
        + gap_badge + w_badge + gap_badge
        + im_nbd.width + gap_plus + im_plus.width
    )
    target_total_w = int(round(W * 0.91))
    w_wing = max(int(round(h_text * 4.2)), (target_total_w - center_core_w - 2 * gap_wing) // 2)
    total_w = 2 * w_wing + 2 * gap_wing + center_core_w

    if total_w > int(W * 0.93):
        s_fit = (W * 0.93) / float(total_w)
        h_text = max(48, int(round(h_text * s_fit)))
        im_lif = im_lif.resize((max(1, int(round(im_lif.width * s_fit))), h_text), Image.Resampling.LANCZOS)
        im_bikes = im_bikes.resize((max(1, int(round(im_bikes.width * s_fit))), h_text), Image.Resampling.LANCZOS)
        im_nbd = im_nbd.resize((max(1, int(round(im_nbd.width * s_fit))), h_text), Image.Resampling.LANCZOS)
        plus_h = max(24, int(round(im_plus.height * s_fit)))
        im_plus = im_plus.resize((max(1, int(round(im_plus.width * s_fit))), plus_h), Image.Resampling.LANCZOS)
        w_wing = int(round(w_wing * s_fit))
        w_badge = int(round(w_badge * s_fit))
        gap_wing = int(round(gap_wing * s_fit))
        gap_lif_bikes = int(round(gap_lif_bikes * s_fit))
        gap_badge = int(round(gap_badge * s_fit))
        gap_plus = int(round(gap_plus * s_fit))
        total_w = (
            2 * w_wing + 2 * gap_wing
            + im_lif.width + gap_lif_bikes + im_bikes.width
            + gap_badge + w_badge + gap_badge
            + im_nbd.width + gap_plus + im_plus.width
        )

    print(f"[LifNbd] Sticker layout: total_w={total_w}/{W} ({100.0*total_w/W:.1f}% width), h_text={h_text}/{H} ({h_text/H*h_uv_m*1000:.1f}mm tall)")
    x_cur = (W - total_w) // 2

    def draw_speed_wing_sdf(x_start: int, width: int, points_left: bool) -> None:
        """Exact analytical anti-aliased SDF renderer for the 4 tapered warm-orange speed-wing stripes.

        Zero stair-stepping! Firmer minimum tip width keeps every tapered stripe smooth and
        continuous all the way to its needle point in 512x512 BC7/DXT5 mipmaps.
        """
        fracs = (1.00, 0.82, 0.64, 0.46)
        n_bars = len(fracs)
        pad_v = h_text * 0.04
        avail_h = h_text - 2.0 * pad_v
        pitch_v = avail_h / n_bars
        bar_thick = pitch_v * 0.62          # crisp bold orange strokes matching user_ref01
        slant_inner = h_text * 0.10

        pad_px = 16
        bx0 = max(0, int(math.floor(x_start - slant_inner)) - pad_px)
        bx1 = min(W, int(math.ceil(x_start + width + slant_inner)) + pad_px)
        by0 = max(0, int(math.floor(y_top - pad_px)))
        by1 = min(H, int(math.ceil(y_top + h_text + pad_px)))
        bw, bh = bx1 - bx0, by1 - by0
        if bw <= 0 or bh <= 0:
            return

        yy_b, xx_b = np.mgrid[by0:by1, bx0:bx1].astype(np.float32) + 0.5
        alpha = np.zeros((bh, bw), dtype=np.float32)
        # Smooth analytical AA ramp tuned to final 512x512 output pixel footprint (~1.4 canvas px vertically!)
        aa_y = 1.65
        aa_x = max(2.0, (W / 512.0) * 0.45)

        for idx, frac in enumerate(fracs):
            yc = y_top + pad_v + (idx + 0.5) * pitch_v
            half_t = bar_thick * 0.50
            # Firm needle tip (~21% base thickness until 93% length, then crisp smooth taper to needle!)
            firm_tip_t = bar_thick * 0.135
            bar_len = width * frac
            inner_shift = (1.5 - idx) * (slant_inner * 0.35)

            if points_left:
                x_in = x_start + width + inner_shift
                s_along = (x_in - xx_b) / max(1.0, bar_len)  # 0 at inner blunt end, 1 at outer tip
            else:
                x_in = x_start + inner_shift
                s_along = (xx_b - x_in) / max(1.0, bar_len)

            # Smooth gently-convex thickness profile: stays firm toward outer tip so mipmaps never break up!
            s_c = np.clip(s_along, 0.0, 1.0)
            half_w = half_t * np.power(1.0 - s_c, 0.72) + firm_tip_t * (1.0 - np.power(1.0 - s_c, 0.72))
            # Clean crisp point over the final 5% of length
            tip_cap = 1.0 - smoothstep(0.94, 1.00, s_c)
            half_w = half_w * (0.28 + 0.72 * tip_cap)

            cov_y = 1.0 - smoothstep(half_w - aa_y * 0.5, half_w + aa_y * 0.5, np.abs(yy_b - yc))
            x_dist_in = s_along * bar_len
            x_dist_tip = (1.0 - s_along) * bar_len
            cov_x = smoothstep(-aa_x * 0.5, aa_x * 0.5, x_dist_in) * smoothstep(-aa_x * 0.5, aa_x * 0.5, x_dist_tip)
            alpha = np.maximum(alpha, cov_y * cov_x)

        patch = np.zeros((bh, bw, 4), dtype=np.uint8)
        patch[..., 0] = orange[0]
        patch[..., 1] = orange[1]
        patch[..., 2] = orange[2]
        patch[..., 3] = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
        img.alpha_composite(Image.fromarray(patch, mode="RGBA"), (bx0, by0))

    def draw_center_emblem(x0: int, width: int) -> None:
        slant = h_text * 0.24

        def pt(u: float, v: float) -> Tuple[float, float]:
            return (x0 + u * width + (1.0 - v) * slant - slant * 0.5, y_top + v * h_text)

        # Left slanted warm-orange vertical wedge
        _draw_aa_poly(img, [pt(0.00, 0.00), pt(0.35, 0.00), pt(0.23, 1.00), pt(0.00, 1.00)], orange, ss=4)
        # Crisp white geometric slanted 'L' + forward chevron base
        _draw_aa_poly(img, [
            pt(0.41, 0.00), pt(0.56, 0.00),
            pt(0.56, 0.72), pt(0.84, 0.72),
            pt(0.79, 1.00), pt(0.34, 1.00),
        ], white_bold, ss=4)
        # Right slanted warm-orange dynamic upper chevron wing
        _draw_aa_poly(img, [
            pt(0.65, 0.00), pt(1.00, 0.00),
            pt(0.95, 0.58), pt(0.65, 0.58),
        ], orange, ss=4)
        # Subtle white speed-cut notch inside right orange wing
        _draw_aa_poly(img, [
            pt(0.65, 0.24), pt(0.84, 0.00),
            pt(0.76, 0.00), pt(0.65, 0.14),
        ], white_bold, ss=4)

    # 1. Left 4-stripe warm-orange speed wing (analytical SDF anti-aliased!)
    draw_speed_wing_sdf(x_cur, w_wing, points_left=True)
    x_cur += w_wing + gap_wing

    # 2. LIF (heavy bold white) + BIKES (thin light condensed white-silver)
    img.alpha_composite(im_lif, (x_cur, y_top))
    x_cur += im_lif.width + gap_lif_bikes
    img.alpha_composite(im_bikes, (x_cur, y_top))
    x_cur += im_bikes.width + gap_badge

    # 3. Center slanted warm-orange & white geometric L/chevron badge (4x supersampled AA!)
    draw_center_emblem(x_cur, w_badge)
    x_cur += w_badge + gap_badge

    # 4. NBD (heavy bold white) + subtle thin light-silver '+'
    img.alpha_composite(im_nbd, (x_cur, y_top))
    x_cur += im_nbd.width + gap_plus
    y_plus = y_top + int(round((h_text - plus_h) * 0.30))
    img.alpha_composite(im_plus, (x_cur, y_plus))
    x_cur += im_plus.width + gap_wing

    # 5. Right 4-stripe warm-orange speed wing (analytical SDF anti-aliased!)
    draw_speed_wing_sdf(x_cur, w_wing, points_left=False)

    # Save crisp true-aspect unwrapped preview on matte black backdrop for inspection
    prev_w = 2000
    prev_h = max(160, int(round(prev_w / aspect)))
    prev_bg = Image.new("RGBA", (prev_w, prev_h), (20, 21, 23, 255))
    prev_bg.alpha_composite(img.resize((prev_w, prev_h), Image.Resampling.LANCZOS))
    prev_bg.convert("RGB").save(OUT_DIR / "lif_nbd_black_sticker_unwrapped_preview.png")

    # Downsample to SDK-cap 512x512 RGBA and JFA-dilate pure RGB into all semi-transparent & transparent
    # pixels (alpha_thresh=160 eliminates any dark Lanczos fringes along the needle-tapered orange tips!)
    img_512 = img.resize((512, 512), Image.Resampling.LANCZOS)
    arr_512 = jfa_dilate_rgb(np.asarray(img_512, dtype=np.uint8), alpha_thresh=160)
    out_tex = TEX_DIR / "lif_nbd_black_sticker.png"
    Image.fromarray(arr_512, mode="RGBA").save(out_tex)
    Image.fromarray(arr_512, mode="RGBA").save(OUT_DIR / "lif_nbd_black_sticker_preview.png")


# ---------------------------------------------------------------------------
# Exact BMX Streets 20x2.30" Tire Mesh (<= 2,000 Unity verts SDK cap!)
# ---------------------------------------------------------------------------
def build_tire_mesh(
    profile: List[Tuple[float, float, float]],
    name: str = "BMX_Tire_LIF_NBD",
) -> bpy.types.Object:
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("map1")
    uv1 = bm.loops.layers.uv.new("Sticker")
    uv2 = bm.loops.layers.uv.new("Inside")

    verts_grid: List[List[bmesh.types.BMVert]] = []
    for i in range(N_CIRC):
        theta = (2.0 * math.pi * i) / N_CIRC
        ct, st = math.cos(theta), math.sin(theta)
        ring = [bm.verts.new(u2b(x, r * ct, r * st)) for (x, r, _v0) in profile]
        verts_grid.append(ring)

    left_v0 = profile[LEFT_J0][2]
    left_v1 = profile[LEFT_J1][2]
    right_v0 = profile[RIGHT_J0][2]
    right_v1 = profile[RIGHT_J1][2]

    def patch_u_range(i_idx: int) -> Tuple[float, float] | None:
        for ps in PATCH_STARTS:
            off = (i_idx - ps) % N_CIRC
            if 0 <= off < PATCH_SPAN:
                t0 = off / PATCH_SPAN
                t1 = (off + 1) / PATCH_SPAN
                return (
                    UV1_U_MIN + t0 * (UV1_U_MAX - UV1_U_MIN),
                    UV1_U_MIN + t1 * (UV1_U_MAX - UV1_U_MIN),
                )
        return None

    for i in range(N_CIRC):
        inext = (i + 1) % N_CIRC
        u0_a = (float(U_TILE) * i) / N_CIRC
        u0_b = (float(U_TILE) * (i + 1)) / N_CIRC
        pu = patch_u_range(i)

        for j in range(N_PROF):
            v0_a = profile[j][2]
            v0_b = profile[j + 1][2]
            f = bm.faces.new((
                verts_grid[i][j],
                verts_grid[inext][j],
                verts_grid[inext][j + 1],
                verts_grid[i][j + 1],
            ))
            f.smooth = True

            # UV0 (map1) — exact integer super-period U wrapping [0..17] (= 68 exact MAC2+ cycles!)
            f.loops[0][uv0].uv = (u0_a, v0_a)
            f.loops[1][uv0].uv = (u0_b, v0_a)
            f.loops[2][uv0].uv = (u0_b, v0_b)
            f.loops[3][uv0].uv = (u0_a, v0_b)

            # UV2 (Inside) — strictly in v in [0.05..0.20] OUTSIDE InsideTireMask.png alpha band [0.316..0.706]
            f.loops[0][uv2].uv = (u0_a, 0.05 + 0.15 * v0_a)
            f.loops[1][uv2].uv = (u0_b, 0.05 + 0.15 * v0_a)
            f.loops[2][uv2].uv = (u0_b, 0.05 + 0.15 * v0_b)
            f.loops[3][uv2].uv = (u0_a, 0.05 + 0.15 * v0_b)

            # UV1 (Sticker) — upright LEFT-TO-RIGHT at 12 o'clock on BOTH flanks!
            if pu is not None and RIGHT_J0 <= j < RIGHT_J1:
                ua = 1.0 - pu[0]
                ub = 1.0 - pu[1]
                frac_a = (v0_a - right_v0) / (right_v1 - right_v0)
                frac_b = (v0_b - right_v0) / (right_v1 - right_v0)
                tv_a = UV1_V_MAX - frac_a * (UV1_V_MAX - UV1_V_MIN)
                tv_b = UV1_V_MAX - frac_b * (UV1_V_MAX - UV1_V_MIN)
                f.loops[0][uv1].uv = (ua, tv_a)
                f.loops[1][uv1].uv = (ub, tv_a)
                f.loops[2][uv1].uv = (ub, tv_b)
                f.loops[3][uv1].uv = (ua, tv_b)
            elif pu is not None and LEFT_J0 <= j < LEFT_J1:
                ua, ub = pu[0], pu[1]
                frac_a = (v0_a - left_v0) / (left_v1 - left_v0)
                frac_b = (v0_b - left_v0) / (left_v1 - left_v0)
                tv_a = UV1_V_MIN + frac_a * (UV1_V_MAX - UV1_V_MIN)
                tv_b = UV1_V_MIN + frac_b * (UV1_V_MAX - UV1_V_MIN)
                f.loops[0][uv1].uv = (ua, tv_a)
                f.loops[1][uv1].uv = (ub, tv_a)
                f.loops[2][uv1].uv = (ub, tv_b)
                f.loops[3][uv1].uv = (ua, tv_b)
            else:
                for lp in f.loops:
                    lp[uv1].uv = (0.01, 0.01)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj


# ---------------------------------------------------------------------------
# Preview Rim, Blackwall Material & Studio Renders
# ---------------------------------------------------------------------------
def build_preview_rim() -> bpy.types.Object:
    bm = bmesh.new()
    n_c = 64
    prof = [(-0.017, 0.205), (-0.017, 0.191), (0.017, 0.191), (0.017, 0.205)]
    rings = []
    for i in range(n_c):
        a = 2.0 * math.pi * i / n_c
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new(u2b(x, r * ca, r * sa)) for (x, r) in prof])
    for i in range(n_c):
        inext = (i + 1) % n_c
        for j in range(4):
            jn = (j + 1) % 4
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jn], rings[i][jn]))
            f.smooth = True
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=24, radius1=0.022, radius2=0.022,
        depth=0.10, matrix=Matrix.Rotation(math.pi * 0.5, 4, 'Y')
    )
    for k in range(36):
        a = 2.0 * math.pi * k / 36
        side = -1.0 if (k % 2 == 0) else 1.0
        p0 = u2b(side * 0.032, 0.020 * math.cos(a + side * 0.25), 0.020 * math.sin(a + side * 0.25))
        p1 = u2b(0.0, 0.191 * math.cos(a), 0.191 * math.sin(a))
        d = p1 - p0
        rot = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        rot.translation = (p0 + p1) * 0.5
        bmesh.ops.create_cone(bm, cap_ends=False, segments=8, radius1=0.0011, radius2=0.0011, depth=d.length, matrix=rot)
    mesh = bpy.data.meshes.new("_PreviewRim")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("_PreviewRim", mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("_RimBlack")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.018, 0.020, 0.023, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.28
    obj.data.materials.append(mat)
    return obj


def make_blackwall_preview_mat(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.26

    uv0 = nt.nodes.new("ShaderNodeUVMap"); uv0.uv_map = "map1"
    uv1 = nt.nodes.new("ShaderNodeUVMap"); uv1.uv_map = "Sticker"

    ib = bpy.data.images.load(str(OUT_DIR / "lif_nbd_bm_1k.png"), check_existing=True); ib.colorspace_settings.name = 'sRGB'
    tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = ib
    nt.links.new(uv0.outputs["UV"], tb.inputs["Vector"])

    isw = bpy.data.images.load(str(TEX_DIR / "lif_nbd_sidewall_mask.png"), check_existing=True); isw.colorspace_settings.name = 'Non-Color'
    tsw = nt.nodes.new("ShaderNodeTexImage"); tsw.image = isw
    nt.links.new(uv0.outputs["UV"], tsw.inputs["Vector"])

    imm = bpy.data.images.load(str(OUT_DIR / "lif_nbd_mm_1k.png"), check_existing=True); imm.colorspace_settings.name = 'Non-Color'
    tmm = nt.nodes.new("ShaderNodeTexImage"); tmm.image = imm
    nt.links.new(uv0.outputs["UV"], tmm.inputs["Vector"])

    sep_mm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tmm.outputs["Color"], sep_mm.inputs["Color"])

    # Multiply BM by MM.G (AO) to match MG_Tire _AOBaseMapBlendMultiplier dark grooves!
    ao_mul = nt.nodes.new("ShaderNodeMix"); ao_mul.data_type = 'RGBA'; ao_mul.blend_type = 'MULTIPLY'
    ao_mul.inputs["Factor"].default_value = 0.85
    nt.links.new(tb.outputs["Color"], ao_mul.inputs["A"])
    nt.links.new(sep_mm.outputs["Green"], ao_mul.inputs["B"])

    mix_sw = nt.nodes.new("ShaderNodeMix"); mix_sw.data_type = 'RGBA'
    mix_sw.inputs["B"].default_value = (0.008, 0.009, 0.010, 1.0)
    nt.links.new(tsw.outputs["Color"], mix_sw.inputs["Factor"])
    nt.links.new(ao_mul.outputs["Result"], mix_sw.inputs["A"])

    ist = bpy.data.images.load(str(TEX_DIR / "lif_nbd_black_sticker.png"), check_existing=True); ist.colorspace_settings.name = 'sRGB'
    tst = nt.nodes.new("ShaderNodeTexImage"); tst.image = ist; tst.extension = 'CLIP'; tst.interpolation = 'Cubic'
    nt.links.new(uv1.outputs["UV"], tst.inputs["Vector"])

    mix_st = nt.nodes.new("ShaderNodeMix"); mix_st.data_type = 'RGBA'
    nt.links.new(tst.outputs["Alpha"], mix_st.inputs["Factor"])
    nt.links.new(mix_sw.outputs["Result"], mix_st.inputs["A"])
    nt.links.new(tst.outputs["Color"], mix_st.inputs["B"])
    nt.links.new(mix_st.outputs["Result"], bsdf.inputs["Base Color"])

    inm = bpy.data.images.load(str(OUT_DIR / "lif_nbd_nm_1k.png"), check_existing=True); inm.colorspace_settings.name = 'Non-Color'
    tnm = nt.nodes.new("ShaderNodeTexImage"); tnm.image = inm
    nt.links.new(uv0.outputs["UV"], tnm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.62
    nt.links.new(tnm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(tmm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


def setup_studio(transparent: bool = False):
    try:
        bpy.context.preferences.system.anisotropic_filter = 'FILTER_16'
    except Exception:
        pass
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    world = bpy.data.worlds.new("TireWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.17, 0.19, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    add_area("Key", (0.78, -0.50, 0.72), (0.0, 0.0, 0.08), 52.0, 0.9, (1.0, 0.98, 0.95))
    add_area("FillLeft", (-0.85, 0.35, 0.55), (0.0, 0.0, 0.08), 38.0, 1.1, (0.90, 0.94, 1.0))
    add_area("RimTop", (0.0, 0.65, 0.85), (0.0, 0.0, 0.12), 48.0, 0.85, (1.0, 0.99, 0.97))
    add_area("GrazingFront", (0.0, -0.70, 0.55), (0.0, 0.0, 0.18), 28.0, 0.7, (0.96, 0.97, 1.0))


def render_cam(name, loc, target, lens, w, h, out_path):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens; cd.clip_start = 0.01; cd.clip_end = 10.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene = bpy.context.scene
    scene.camera = co
    scene.render.resolution_x = w; scene.render.resolution_y = h
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


def main():
    print("[LifNbd] === 1. Cleaning stale files & computing exact tire profile ===")
    clean_stale_lif_outputs()
    profile, total_arc_m = compute_tire_profile()
    l_arc_m, h_strip_m, w_uv_m, h_uv_m = compute_sticker_physical_dims(profile)
    print(f"[LifNbd] Profile total_arc={total_arc_m*1000:.2f}mm | Sticker strip L_arc={l_arc_m*1000:.2f}mm H_strip={h_strip_m*1000:.2f}mm")

    print("[LifNbd] === 2. Generating photo-matched KHE MAC2+ tread & LIF BIKES [L] NBD+ sticker ===")
    build_lif_nbd_textures(total_arc_m, size=2048)
    draw_lif_nbd_black_sticker(w_uv_m, h_uv_m)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    tire = build_tire_mesh(profile)

    vs = [v.co for v in tire.data.vertices]
    xs, ys, zs = [-v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    print(
        f"[LifNbd] EXPORT verts={len(vs)} faces={len(tire.data.polygons)} | "
        f"Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}] | "
        f"UVs={[u.name for u in tire.data.uv_layers]}"
    )

    bpy.ops.object.select_all(action='DESELECT')
    tire.select_set(True)
    bpy.context.view_layer.objects.active = tire
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_DIR / "BMX_Tire_LIF_NBD.fbx"),
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        bake_space_transform=True,
        axis_forward='Z',
        axis_up='Y',
        object_types={'MESH'},
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
    )

    mat_black = make_blackwall_preview_mat("LIF_NBD_Black")
    prev_black = tire.copy(); prev_black.data = tire.data.copy(); prev_black.name = "PrevBlack"
    prev_black.data.materials.append(mat_black)
    bpy.context.collection.objects.link(prev_black)

    tire.hide_render = True
    rim = build_preview_rim()

    # 256x256 Transparent Shop Icon (Blackwall ONLY)
    setup_studio(transparent=True)
    rim.hide_render = True
    render_cam("IconBlack", (0.64, 0.30, 0.24), (0.0, 0.0, 0.0), 46.0, 256, 256, ICON_DIR / "BMX_Tire_LIF_NBD_Black_Icon.png")

    # 4-panel Blender Verification Sheet matched directly to user_ref01 + user_ref02 angles
    bpy.context.scene.render.film_transparent = False
    rim.hide_render = False
    panels = [
        ("LEFT SIDE PROFILE (REF01 MATCH)",    (0.66, 0.00, 0.14),   (0.0, 0.00, 0.14), 52.0),
        ("RIGHT SIDE PROFILE (OPPOSITE FLANK)", (-0.66, 0.00, 0.14), (0.0, 0.00, 0.14), 52.0),
        ("TOP-DOWN TREAD + DUAL LOGO (REF02)", (0.00, 0.06, 0.62),   (0.0, 0.00, 0.25), 60.0),
        ("3/4 MACRO HERO TREAD & RIBBON",      (0.32, 0.22, 0.40),   (0.0, 0.04, 0.21), 54.0),
    ]
    sheet = Image.new("RGB", (1600, 1200), (22, 24, 28))
    ds = ImageDraw.Draw(sheet)
    fl = load_font(22, style="bold")
    for i, (lbl, loc, tgt, lens) in enumerate(panels):
        tp = OUT_DIR / f"_tmp_lif_{i}.png"
        render_cam(f"V_{i}", loc, tgt, lens, 800, 600, tp)
        x0, y0 = (i % 2) * 800, (i // 2) * 600
        sheet.paste(Image.open(tp), (x0, y0))
        ds.text((x0 + 18, y0 + 14), lbl, fill=(242, 244, 248), font=fl)
        tp.unlink(missing_ok=True)
    sheet.save(OUT_DIR / "lif_nbd_tires_verify.png")

    # 1920x1080 Blackwall-Only mod.io Cover (two Blackwall tires: side ribbon hero + tread showcase)
    prev_black_2 = prev_black.copy(); prev_black_2.data = prev_black.data.copy(); prev_black_2.name = "PrevBlack2"
    bpy.context.collection.objects.link(prev_black_2)
    rim_2 = rim.copy(); rim_2.data = rim.data.copy()
    bpy.context.collection.objects.link(rim_2)

    prev_black.location = Vector((-0.24, -0.02, 0.0))
    prev_black.rotation_euler = (0.0, 0.0, math.radians(-16.0))
    rim.location = prev_black.location
    rim.rotation_euler = prev_black.rotation_euler

    prev_black_2.location = Vector((0.24, 0.08, 0.0))
    prev_black_2.rotation_euler = (0.0, 0.0, math.radians(52.0))
    rim_2.location = prev_black_2.location
    rim_2.rotation_euler = prev_black_2.rotation_euler

    cov_p = OUT_DIR / "LifNbdTiresPack_cover_1920x1080.png"
    render_cam("CoverCam", (0.94, 0.88, 0.56), (0.0, 0.02, 0.04), 44.0, 1920, 1080, cov_p)
    cov = Image.open(cov_p).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 126], fill=(232, 126, 36))
    dc.text((70, 44), "LIF NBD 20x2.30\" BMX TIRE", fill=(242, 244, 247), font=load_font(42, style="bold"))
    dc.text((72, 96), "BLACKWALL   ·   DIRECTIONAL V-CHEVRON TREAD   ·   MG_TIRE PBR", fill=(192, 198, 210), font=load_font(20, style="bold"))
    cov.save(cov_p)

    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "lif_nbd_tires_master.blend"))
    print("[LifNbd] === DONE ===")


if __name__ == "__main__":
    main()
