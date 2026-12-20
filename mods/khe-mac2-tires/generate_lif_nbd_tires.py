"""Blender 5.3 AAA Generator for LIF NBD 20x2.30" Blackwall BMX Park/Street Tire.

Photo-matched 1:1 to the real KHE MAC2 / MAC2+ 20x2.30" Black BMX tire on the official
MashBox SDK MG_Tire pipeline (Blackwall ONLY — single prefab + single 256x256 icon):
  - BMX_Tire_LIF_NBD_Black  (Deep matte vulcanized blackwall + slim upper-sidewall
                             warm-orange/white LIF BIKES [L] NBD+ hotpatch)

Mesh & UV Layout:
  - 64 x 24 smooth plump 20x2.30" cross-section (~1,740 Unity verts <= 2,000 SDK cap)
  - map1 (UV0):    U in [0..42] integer circumferential tiling (42 exact MAC2+ double-rib
                   pitches around 360 deg, zero seam), V in [0..1] true cross-section arc length
  - Sticker (UV1): 2 opposing upper-sidewall hotpatch ribbons per flank (12 & 6 o'clock),
                   exact physical L_arc x H_strip aspect-corrected, upright L->R on BOTH flanks
  - Inside (UV2):  V in [0.05..0.20] strictly OUTSIDE InsideTireMask.png alpha band
                   [0.316..0.706] so OneMinus(A) = 1.0 everywhere

SDK Texture Budgets:
  - BM 256px, SidewallMask 256px, NM 512px, MM 512px (B=0 dent-free),
    Sticker 512x512 RGBA (JFA-dilated), empty 4x4 transparent black RGBA.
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
from PIL import Image, ImageDraw, ImageFont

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
U_TILE = 42  # Exact integer circumferential pitches matching KHE MAC2+ (~42 double-rib cycles / 360 deg)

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
# Exact Photo-Matched KHE MAC2+ Tread & Matte Vulcanized Rubber Generator
# ---------------------------------------------------------------------------
def build_lif_nbd_textures(total_profile_arc_m: float, size: int = 2048) -> None:
    """Photo-matched KHE MAC2+ directional tread + deep matte black rubber textures."""
    S = size
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
    # Row 0 = V=1.0 (right bead), Row S-1 = V=0.0 (left bead)
    v_top = 1.0 - yy
    dv = np.abs(v_top - 0.5)  # 0 at crown center, 0.5 at beads

    # Physical millimeter coordinates for exact isotropic bevel widths and true 3D normal slopes
    pitch_mm = (2.0 * math.pi * OUTER_R / U_TILE) * 1000.0  # ~39.57 mm per double-rib pitch
    total_v_mm = total_profile_arc_m * 1000.0               # ~163.57 mm bead-to-bead
    x_mm = xx * pitch_mm
    y_mm = dv * total_v_mm

    def u2x(u_val: float) -> float:
        return u_val * pitch_mm

    def dv2y(dv_val: float) -> float:
        return dv_val * total_v_mm

    g = np.zeros((S, S), dtype=np.float32)

    def add_seg(u0: float, d0: float, u1: float, d1: float, half_w_mm: float, bevel_mm: float = 0.48, depth: float = 1.0) -> None:
        nonlocal g
        dist = sd_segment_periodic(x_mm, y_mm, pitch_mm, u2x(u0), dv2y(d0), u2x(u1), dv2y(d1))
        g = np.maximum(g, groove_profile(dist, half_w_mm, bevel_mm, depth))

    def add_tri(p0: Tuple[float, float], p1: Tuple[float, float], p2: Tuple[float, float], bevel_mm: float = 0.42, depth: float = 0.90) -> None:
        nonlocal g
        sd = sd_triangle_periodic(
            x_mm, y_mm, pitch_mm,
            (u2x(p0[0]), dv2y(p0[1])),
            (u2x(p1[0]), dv2y(p1[1])),
            (u2x(p2[0]), dv2y(p2[1])),
        )
        g = np.maximum(g, depth * (1.0 - smoothstep(-bevel_mm * 0.35, bevel_mm, sd)))

    # 1. Center hairline mold groove (|dv| < ~0.004)
    center_hairline = groove_profile(y_mm, half_w_mm=0.58, bevel_mm=0.34, depth=0.95)
    g = np.maximum(g, center_hairline)

    # 2. Smooth continuous fast-rolling central spine (|dv| in [0.004 .. 0.052])
    #    - Fine shallow transverse angled sipe once per pitch matching khe_mac2_plus_03_official_tread
    add_seg(0.03, 0.004, 0.14, 0.056, half_w_mm=0.42, bevel_mm=0.30, depth=0.45)
    #    - Crisp evenly-spaced alternating triangular/hook notches biting cleanly along outer edges of the spine
    add_tri((0.08, 0.056), (0.16, 0.036), (0.24, 0.056), bevel_mm=0.40, depth=0.86)
    add_tri((0.56, 0.056), (0.64, 0.036), (0.72, 0.056), bevel_mm=0.40, depth=0.86)

    # 3. Narrow stepped longitudinal flanking channel (|dv| ~ 0.054..0.068)
    #    Stepped rhythmically with inner bridge/hook articulation matching user_ref02 & official_tread
    add_seg(0.14, 0.057, 0.56, 0.054, half_w_mm=0.98, bevel_mm=0.46, depth=0.96)
    add_seg(0.56, 0.054, 0.68, 0.066, half_w_mm=0.96, bevel_mm=0.46, depth=0.94)
    add_seg(0.68, 0.066, 1.14, 0.057, half_w_mm=0.98, bevel_mm=0.46, depth=0.96)

    # 4. Directional swept-back V-chevron feather-wing ribs (|dv| ~ 0.068..0.285, ~28 deg sweep!)
    #    At U_TILE=42 (pitch 39.6mm) and wing width 37.5mm, delta_u = 0.52 -> exact 28.8 deg sweep!
    #    4a. Long Primary Diagonal Groove (flanking channel -> outer shoulder border, gentle organic arch)
    add_seg(0.14, 0.057, 0.37, 0.168, half_w_mm=1.18, bevel_mm=0.52, depth=1.00)
    add_seg(0.37, 0.168, 0.66, 0.286, half_w_mm=1.22, bevel_mm=0.52, depth=1.00)
    #        Iconic KHE MAC2+ outer shoulder Y-fork / wedge split (unmistakable in user_ref01 + kunstform!)
    add_seg(0.50, 0.220, 0.32, 0.286, half_w_mm=1.02, bevel_mm=0.48, depth=0.95)

    #    4b. Paired Secondary Parallel Diagonal Groove (offset +0.50 pitch):
    #        Starts slightly outboard of flanking channel (dv=0.088) with solid bridged inner link + crisp hook barb
    add_seg(0.66, 0.088, 0.54, 0.074, half_w_mm=0.80, bevel_mm=0.40, depth=0.86)  # crisp inner hook barb
    add_seg(0.66, 0.088, 0.87, 0.184, half_w_mm=1.14, bevel_mm=0.50, depth=0.98)
    add_seg(0.87, 0.184, 1.15, 0.286, half_w_mm=1.18, bevel_mm=0.50, depth=0.98)
    #        Paired shorter shoulder notch / split
    add_seg(1.01, 0.236, 0.86, 0.286, half_w_mm=0.92, bevel_mm=0.45, depth=0.88)

    # 5. Clean continuous outer shoulder border groove (|dv| ~ 0.286) + subtly-notched edge lip (|dv| ~ 0.288..0.305)
    shoulder_groove = groove_profile(np.abs(y_mm - dv2y(0.286)), half_w_mm=0.96, bevel_mm=0.44, depth=0.94)
    g = np.maximum(g, shoulder_groove)
    add_seg(0.66, 0.286, 0.70, 0.307, half_w_mm=0.82, bevel_mm=0.42, depth=0.76)
    add_seg(1.15, 0.286, 1.19, 0.307, half_w_mm=0.82, bevel_mm=0.42, depth=0.76)

    # Restrict tread grooves strictly inside the tread cap (|dv| <= 0.306)
    tread_cap = 1.0 - smoothstep(0.302, 0.312, dv)
    g *= tread_cap

    # 6. Physical tread relief heightfield in millimeters
    #    Subtle matte fine rubber micro-grain on flat block faces (NO diamond cross-hatch or loud knurling!)
    rng = np.random.default_rng(20261220)
    fine_grain = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)
    fine_grain = (
        0.40 * fine_grain
        + 0.15 * (np.roll(fine_grain, 1, axis=0) + np.roll(fine_grain, -1, axis=0) + np.roll(fine_grain, 1, axis=1) + np.roll(fine_grain, -1, axis=1))
    )

    # Clean circumferential sidewall molding features:
    shoulder_step_rib = 0.14 * np.exp(-((dv - 0.315) / 0.0022) ** 2)
    rim_seat_rib = 0.36 * np.exp(-((dv - 0.440) / 0.0032) ** 2) - 0.12 * np.exp(-((dv - 0.446) / 0.0022) ** 2)

    sw_mask_f = smoothstep(0.304, 0.314, dv)

    h_mm = (
        0.80 * tread_cap
        - 2.25 * g
        + 0.042 * tread_cap * (1.0 - 0.75 * g) * fine_grain
        + 0.012 * sw_mask_f * fine_grain
        + shoulder_step_rib
        + rim_seat_rib
    ).astype(np.float32)

    # 7. Deep matte vulcanized charcoal-black rubber BaseMap (lum strictly in [12..29]/255)
    lum_255 = (
        24.0 * tread_cap
        + 19.5 * (1.0 - tread_cap)
        - 12.0 * g
        + 1.6 * rim_seat_rib
        + 1.3 * fine_grain
    )
    lum = np.clip(lum_255, 12.0, 29.0) / 255.0
    bm_rgb = np.stack([lum * 0.985, lum * 0.995, lum * 1.020], axis=-1)
    bm_u8 = np.clip(bm_rgb * 255.0, 0, 255).astype(np.uint8)
    print(f"[LifNbd] BM lum stats: min={bm_u8.min()} p50={int(np.median(bm_u8))} max={bm_u8.max()} mean={bm_u8.mean():.1f}")

    Image.fromarray(bm_u8, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "lif_nbd_bm_1k.png")
    Image.fromarray(bm_u8, mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_bm.png")

    nm_full = height_to_normal_rgb(h_mm, pitch_mm=pitch_mm, total_v_mm=total_v_mm, strength=1.22)
    Image.fromarray(nm_full, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "lif_nbd_nm_1k.png")
    Image.fromarray(nm_full, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_nm.png")

    # MaskMap (R=0 Metallic, G=AO, B=0 Height/dent-free, A=Smoothness ~0.17..0.28 matte vulcanized rubber)
    ao = np.clip(0.96 - 0.56 * g - 0.03 * sw_mask_f + 0.014 * fine_grain, 0.36, 0.97)
    sm = np.clip(
        0.260 * tread_cap
        + 0.225 * (1.0 - tread_cap)
        - 0.145 * g
        + 0.020 * rim_seat_rib
        + 0.014 * fine_grain,
        0.10,
        0.28,
    )
    ht_zero = np.zeros((S, S), dtype=np.float32)  # zero tessellation -> dent-free silhouette!
    mm_full = pack_tire_mask(ao, ht_zero, sm)
    Image.fromarray(mm_full, mode="RGBA").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "lif_nbd_mm_1k.png")
    Image.fromarray(mm_full, mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_mm.png")

    sw_u8 = np.clip(sw_mask_f * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(sw_u8, mode="L").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_sidewall_mask.png")
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(TEX_DIR / "lif_nbd_empty_rgba.png")


# ---------------------------------------------------------------------------
# Exact Photo-Matched Sidewall Ribbon Graphic (Physical Aspect-Corrected)
# ---------------------------------------------------------------------------
def _render_tight_text(
    text: str,
    font: ImageFont.FreeTypeFont,
    color: Tuple[int, int, int, int],
    x_scale: float = 1.0,
    stroke_w: int = 0,
) -> Image.Image:
    """Render text cropped tightly to exact ink bounds so cap-top and baseline align identically."""
    tmp = Image.new("RGBA", (4000, 600), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    td.text((200, 120), text, font=font, fill=color, stroke_width=stroke_w, stroke_fill=color)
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

    Uses the full j=1..4 sidewall quad strip (~10.4:1 aspect ratio, well inside 16x anisotropic filtering!)
    with generous lower vertical transparent margin so the slim ~9.8 mm graphic sits right beneath the
    tread shoulder AND fills ~92% of the 512 horizontal pixels for razor-crisp legibility!
    """
    aspect = w_uv_m / h_uv_m
    H = 440
    W = int(round(H * aspect))
    print(f"[LifNbd] Sticker physical UV box: {w_uv_m*1000:.1f}mm x {h_uv_m*1000:.1f}mm (aspect {aspect:.2f}:1) -> canvas {W}x{H}")

    orange = (232, 126, 36, 255)        # #E87E24 warm KHE-style orange
    white_bold = (246, 247, 249, 255)   # crisp bright white for LIF & NBD
    silver_thin = (224, 228, 234, 255)  # clean light white-silver for BIKES & +

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(img)

    # Physical strip spans j=1 (r=0.212, rim rib) to j=4 (r=0.234, tread shoulder), H_uv ~ 27.6 mm.
    # Place the slim ~9.6 mm ribbon in the UPPER sidewall band just beneath the tread shoulder:
    #   y_top = 0.16 * H (~3.0 mm below tread shoulder edge)
    #   h_text = 0.35 * H (~9.6 mm tall, exact 1:1 match to user_ref01!)
    #   bottom 49% stays transparent so lower sidewall stays clean matte black!
    h_text = int(round(H * 0.355))
    y_top = int(round(H * 0.165))

    f_heavy = load_font(int(h_text * 1.40), style="heavy")
    f_light = load_font(int(h_text * 1.40), style="light")

    # Slightly generous letter tracking so EVERY character stays razor-separated at 512px horizontal!
    im_lif = _render_tracked_text("LIF", f_heavy, white_bold, target_h=h_text, tracking_px=int(h_text * 0.10), x_scale=1.18)
    im_nbd = _render_tracked_text("NBD", f_heavy, white_bold, target_h=h_text, tracking_px=int(h_text * 0.10), x_scale=1.16)
    im_bikes = _render_tracked_text("BIKES", f_light, silver_thin, target_h=h_text, tracking_px=int(h_text * 0.08), x_scale=0.96, stroke_w=3)
    plus_h = int(round(h_text * 0.56))
    im_plus = _render_tracked_text("+", f_light, silver_thin, target_h=plus_h, tracking_px=0, x_scale=1.0, stroke_w=4)

    # Exact horizontal balance matching user_ref01 & khe_mac2_plus_01_official_side.jpg (~62 deg arc)
    # Fill ~92% of the horizontal canvas width (~470 px out of 512 px) for maximum horizontal sharpness!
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
    # Compute symmetric orange speed-wing widths so the whole banner spans ~91% of W (~62 deg on wheel!)
    w_wing = max(int(round(h_text * 4.2)), (target_total_w - center_core_w - 2 * gap_wing) // 2)
    total_w = 2 * w_wing + 2 * gap_wing + center_core_w

    if total_w > int(W * 0.93):
        s_fit = (W * 0.93) / float(total_w)
        h_text = max(24, int(round(h_text * s_fit)))
        im_lif = im_lif.resize((max(1, int(round(im_lif.width * s_fit))), h_text), Image.Resampling.LANCZOS)
        im_bikes = im_bikes.resize((max(1, int(round(im_bikes.width * s_fit))), h_text), Image.Resampling.LANCZOS)
        im_nbd = im_nbd.resize((max(1, int(round(im_nbd.width * s_fit))), h_text), Image.Resampling.LANCZOS)
        plus_h = max(12, int(round(im_plus.height * s_fit)))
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

    def draw_speed_wing(x_start: int, width: int, points_left: bool) -> None:
        fracs = (1.00, 0.80, 0.62, 0.44)
        n_bars = len(fracs)
        pad_v = h_text * 0.05
        avail_h = h_text - 2.0 * pad_v
        pitch_v = avail_h / n_bars
        bar_thick = pitch_v * 0.56
        slant_inner = h_text * 0.10

        for idx, frac in enumerate(fracs):
            yc = y_top + pad_v + (idx + 0.5) * pitch_v
            half_t = bar_thick * 0.5
            tip_t = bar_thick * 0.09
            bar_len = width * frac
            inner_shift = (1.5 - idx) * (slant_inner * 0.35)
            if points_left:
                x_in = x_start + width + inner_shift
                x_tip = x_in - bar_len
                poly = [
                    (x_tip, yc - tip_t),
                    (x_in, yc - half_t),
                    (x_in, yc + half_t),
                    (x_tip, yc + tip_t),
                ]
            else:
                x_in = x_start + inner_shift
                x_tip = x_in + bar_len
                poly = [
                    (x_in, yc - half_t),
                    (x_tip, yc - tip_t),
                    (x_tip, yc + tip_t),
                    (x_in, yc + half_t),
                ]
            od.polygon(poly, fill=orange)

    def draw_center_emblem(x0: int, width: int) -> None:
        slant = h_text * 0.24

        def pt(u: float, v: float) -> Tuple[float, float]:
            return (x0 + u * width + (1.0 - v) * slant - slant * 0.5, y_top + v * h_text)

        # Left slanted warm-orange vertical wedge
        od.polygon([pt(0.00, 0.00), pt(0.35, 0.00), pt(0.23, 1.00), pt(0.00, 1.00)], fill=orange)
        # Crisp white geometric slanted 'L' + forward chevron base
        od.polygon([
            pt(0.41, 0.00), pt(0.56, 0.00),
            pt(0.56, 0.72), pt(0.84, 0.72),
            pt(0.79, 1.00), pt(0.34, 1.00),
        ], fill=white_bold)
        # Right slanted warm-orange dynamic upper chevron wing
        od.polygon([
            pt(0.65, 0.00), pt(1.00, 0.00),
            pt(0.95, 0.58), pt(0.65, 0.58),
        ], fill=orange)
        # Subtle white speed-cut notch inside right orange wing
        od.polygon([
            pt(0.65, 0.24), pt(0.84, 0.00),
            pt(0.76, 0.00), pt(0.65, 0.14),
        ], fill=white_bold)

    # 1. Left 4-stripe warm-orange speed wing
    draw_speed_wing(x_cur, w_wing, points_left=True)
    x_cur += w_wing + gap_wing

    # 2. LIF (heavy bold white) + BIKES (thin light condensed white-silver)
    img.alpha_composite(im_lif, (x_cur, y_top))
    x_cur += im_lif.width + gap_lif_bikes
    img.alpha_composite(im_bikes, (x_cur, y_top))
    x_cur += im_bikes.width + gap_badge

    # 3. Center slanted warm-orange & white geometric L/chevron badge
    draw_center_emblem(x_cur, w_badge)
    x_cur += w_badge + gap_badge

    # 4. NBD (heavy bold white) + subtle thin light-silver '+'
    img.alpha_composite(im_nbd, (x_cur, y_top))
    x_cur += im_nbd.width + gap_plus
    y_plus = y_top + int(round((h_text - plus_h) * 0.30))
    img.alpha_composite(im_plus, (x_cur, y_plus))
    x_cur += im_plus.width + gap_wing

    # 5. Right 4-stripe warm-orange speed wing
    draw_speed_wing(x_cur, w_wing, points_left=False)

    # Save crisp true-aspect unwrapped preview on matte black backdrop for inspection
    prev_w = 1800
    prev_h = max(140, int(round(prev_w / aspect)))
    prev_bg = Image.new("RGBA", (prev_w, prev_h), (20, 21, 23, 255))
    prev_bg.alpha_composite(img.resize((prev_w, prev_h), Image.Resampling.LANCZOS))
    prev_bg.convert("RGB").save(OUT_DIR / "lif_nbd_black_sticker_unwrapped_preview.png")

    # Downsample to SDK-cap 512x512 RGBA and JFA-dilate RGB across transparent pixels (zero mip halos!)
    img_512 = img.resize((512, 512), Image.Resampling.LANCZOS)
    arr_512 = jfa_dilate_rgb(np.asarray(img_512, dtype=np.uint8))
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

            # UV0 (map1) — exact integer U wrapping [0..42]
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
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.55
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
