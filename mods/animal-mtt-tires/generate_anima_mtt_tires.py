"""Blender 5.3 AAA Generator for Anima MTT 20x2.35" Blackwall BMX Street/Dirt Tire.

Photo-matched 1:1 to all 3 user-uploaded macro/studio reference photos of the classic
20x2.35" chunky geometric street/dirt hybrid BMX tire on the official MashBox SDK MG_Tire
pipeline (Blackwall ONLY — single prefab + single 256x256 transparent shop icon):
  - BMX_Tire_Anima_MTT_Black  (Deep matte vulcanized blackwall + slim curved 3-panel
                               white/crimson-red/black leaping-beast | MTT | X-circle hotpatch)

Exact Reverse-Engineered Tread Geometry (14 full super-periods = 28 half-cycles / 360 deg):
  - Center Rolling Spine (|dv| <= 0.068): chunky solid rectangular center blocks split dead-center
    by a crisp hairline mold seam, cut transversely every 0.25 super-period (half-pitch staggered).
  - Flanking Geometric Street Lugs (|dv| in [0.068..0.296], quarter-period glide-reflected L vs R):
    Each full super-period (1.0) on each flank alternates:
      1. Compact Twin-Bar Block (~1/3 half-cycle): solidly bridged to center spine, split by a deep
         crisp closed rectangular horizontal slot (=) with a subtle ~9.5 deg directional forward sweep.
      2. Big Interlocking C-Bracket Block Type A (~2/3 half-cycle): separated from center spine by
         deep longitudinal channel; split inner vertical wall + continuous vertical groove + bold
         solid outer C-bracket wrapping a deep crisp rectangular central pocket.
      3. Compact Twin-Bar Block (~1/3 half-cycle) bridged to the next center block.
      4. Big Interlocking C-Bracket Block Type B (~2/3 half-cycle): exact radial mirror of Type A —
         solid inner C-bracket wrapping a deep crisp rectangular cavity opening outward toward a
         split outer shoulder wall with a crisp mid-height shoulder notch.

Mesh & UV Layout:
  - 64 x 24 plump 20x2.35" cross-section (~1,749 Unity verts <= 2,000 SDK cap)
  - map1 (UV0):    U in [0..14] exact integer circumferential wrapping (zero seam), V in [0..1]
                   true cross-section arc length
  - Sticker (UV1): 2 opposing lower-sidewall 3-panel hotpatches per flank (12 & 6 o'clock),
                   sitting right above the bead-seat ridge, exact physical L_arc x H_strip aspect
                   (~5.1:1 << 16x aniso!), upright L->R readability on BOTH flanks
  - Inside (UV2):  V in [0.05..0.20] strictly OUTSIDE InsideTireMask.png alpha band [0.316..0.706]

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

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\animal-mtt-tires")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Tire physical dimensions (high-volume rounded 20x2.35" street/dirt hybrid casing)
OUTER_R = 0.2655
BEAD_R = 0.2030
HALF_WIDTH_M = 0.0315
N_CIRC = 64
N_PROF = 24
U_TILE = 14  # 14 exact super-periods = 28 half-cycles (~59.6 mm / half-cycle, 1:1 with ref01/02/03)

# Lower-sidewall 3-panel Sticker UV1 quad strip (2 opposing patches per flank: 12 & 6 o'clock)
# Spanning j=1..4 (~24.3 mm radial arc) x 6/64 circ (33.75 deg, ~129 mm arc) -> aspect ~5.1:1 (<< 12:1!)
# Visible white-bordered 3-panel hotpatch sits cleanly in the lower half right above the j=1 bead ridge!
PATCH_SPAN = 6
PATCH_STARTS = (61, 29)  # centered cleanly at i=0 (12 o'clock) and i=32 (6 o'clock)
LEFT_J0, LEFT_J1 = 1, 4
RIGHT_J0, RIGHT_J1 = N_PROF - 4, N_PROF - 1
UV1_U_MIN, UV1_U_MAX = 0.02, 0.98
UV1_V_MIN, UV1_V_MAX = 0.04, 0.96


def u2b(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


def load_font(size: int, style: str = "bold") -> ImageFont.FreeTypeFont:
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
        "clean": [
            r"C:\Windows\Fonts\bahnschrift.ttf",
            r"C:\Windows\Fonts\segoeuisb.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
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


def clean_stale_outputs() -> None:
    for p in FBX_DIR.glob("BMX_Tire_Anima_MTT*.fbx"):
        p.unlink()
    for p in TEX_DIR.glob("anima_mtt_*.png"):
        p.unlink()
    for p in ICON_DIR.glob("BMX_Tire_Anima_MTT*.png"):
        p.unlink()


# ---------------------------------------------------------------------------
# Cross-Section Profile (Plump 20x2.35" Street/Dirt Casing, Arc-Length Parameterized)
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
    # 3-panel hotpatch sits in the lower portion (~34% up from j=1 bead ridge toward j=4 shoulder)
    r_lo = profile[LEFT_J0][1]
    r_hi = profile[LEFT_J1][1]
    r_ribbon = r_lo + 0.34 * (r_hi - r_lo)
    l_arc = (PATCH_SPAN / N_CIRC) * 2.0 * math.pi * r_ribbon
    w_uv = l_arc / (UV1_U_MAX - UV1_U_MIN)
    h_uv = h_strip / (UV1_V_MAX - UV1_V_MIN)
    return l_arc, h_strip, w_uv, h_uv


# ---------------------------------------------------------------------------
# Signed Distance & PBR Texture Helpers (MG_Tire HDRP)
# ---------------------------------------------------------------------------
def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-12), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sd_box_periodic_u(
    u_arr: np.ndarray,
    dv_arr: np.ndarray,
    u0: float,
    u1: float,
    dv0: float,
    dv1: float,
    pitch_mm: float,
    total_v_mm: float,
    corner_r_mm: float = 0.0,
) -> np.ndarray:
    """Exact signed distance (mm, <= 0 inside) to an axis-aligned box periodic in u with period 1.0."""
    uc = 0.5 * (u0 + u1)
    uh = 0.5 * (u1 - u0) * pitch_mm
    dvc = 0.5 * (dv0 + dv1)
    dvh = 0.5 * (dv1 - dv0) * total_v_mm

    # Minimum periodic delta along u in [-0.5, 0.5]
    du = (u_arr - uc + 0.5) % 1.0 - 0.5
    qx = np.abs(du) * pitch_mm - (uh - corner_r_mm)
    qy = np.abs(dv_arr - dvc) * total_v_mm - (dvh - corner_r_mm)

    out_d = np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2)
    in_d = np.minimum(np.maximum(qx, qy), 0.0)
    return out_d + in_d - corner_r_mm


def sd_segment_periodic_u(
    u_arr: np.ndarray,
    dv_arr: np.ndarray,
    u0: float,
    dv0: float,
    u1: float,
    dv1: float,
    pitch_mm: float,
    total_v_mm: float,
) -> np.ndarray:
    """Exact Euclidean distance (mm) to a line segment periodic in u with period 1.0."""
    x_mm = u_arr * pitch_mm
    y_mm = dv_arr * total_v_mm
    ax, ay = u0 * pitch_mm, dv0 * total_v_mm
    bx, by = u1 * pitch_mm, dv1 * total_v_mm
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy + 1e-12
    best_d2 = np.full_like(x_mm, 1e12, dtype=np.float32)
    for shift in (-pitch_mm, 0.0, pitch_mm):
        px = x_mm - (ax + shift)
        py = y_mm - ay
        t = np.clip((px * dx + py * dy) / denom, 0.0, 1.0)
        rx = px - t * dx
        ry = py - t * dy
        best_d2 = np.minimum(best_d2, rx * rx + ry * ry)
    return np.sqrt(best_d2)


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
# Exact Photo-Matched Animal MTT Tread & Matte Vulcanized Rubber Generator
# ---------------------------------------------------------------------------
def _eval_flank_groove(
    u_f: np.ndarray,
    dv_f: np.ndarray,
    pitch_mm: float,
    total_v_mm: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """Evaluate one flank's chunky geometric street lugs in exact signed-distance millimeters.

    Returns (groove_depth_01, step_floor_01) for |dv| > 0:
      - u_f in [0..1): 1 full super-period (119.2 mm) =
          [0.000..0.167]: Twin-Bar (=) block bridged solidly to center spine
          [0.167..0.500]: Big Block Type A (split inner vertical bar + solid outer C-bracket + pocket)
          [0.500..0.667]: Twin-Bar (=) block bridged solidly to center spine
          [0.667..1.000]: Big Block Type B (solid inner C-bracket + pocket + split outer shoulder bar)
      - Subtle ~9.5 deg directional forward sweep across the flank width matching ref02 + ref03!
    """
    # Exact transverse boundaries (photo-matched 1:1 to ref02 center-spine ratio & ref03 sidewall gap!)
    DV_SPINE = 0.048       # center spine half-width (~8.0 mm arc -> ~16 mm total spine, exact ref02 proportion!)
    DV_OUTER = 0.278       # outer tread shoulder cliff (~46.5 mm arc -> generous clean black sidewall above sticker!)
    SWEEP_U = 0.050        # ~6.0 mm forward sweep over 38.5 mm flank (~8.8 deg directional sweep)

    # Sheared circumferential coordinate along the flank (zero shear on center spine, linear across flank)
    flank_t = np.clip((dv_f - DV_SPINE) / (DV_OUTER - DV_SPINE), 0.0, 1.0)
    u_sh = (u_f - SWEEP_U * flank_t) % 1.0

    # Steep chiseled trapezoidal chamfer helper (converts distance-to-groove-center -> [0..1] depth)
    def trench_seg(u0: float, d0: float, u1: float, d1: float, half_w_mm: float, bevel_mm: float = 0.28, depth: float = 1.0) -> np.ndarray:
        dist = sd_segment_periodic_u(u_sh, dv_f, u0, d0, u1, d1, pitch_mm, total_v_mm)
        return depth * (1.0 - smoothstep(max(0.0, half_w_mm - bevel_mm), half_w_mm + bevel_mm, dist))

    def recessed_box(u0: float, u1: float, d0: float, d1: float, bevel_mm: float = 0.28, corner_r_mm: float = 0.42, depth: float = 1.0) -> np.ndarray:
        sd = sd_box_periodic_u(u_sh, dv_f, u0, u1, d0, d1, pitch_mm, total_v_mm, corner_r_mm=corner_r_mm)
        return depth * (1.0 - smoothstep(-bevel_mm * 0.45, bevel_mm * 0.85, sd))

    g = np.zeros_like(u_f, dtype=np.float32)

    # 1. Main Transverse Grooves separating Twin-Bar & Big Blocks across entire flank (dv: 0.048 -> 0.296)
    for u_cut in (0.000, 0.167, 0.500, 0.667):
        g = np.maximum(g, trench_seg(u_cut, DV_SPINE - 0.004, u_cut, 0.296, half_w_mm=1.65, bevel_mm=0.28, depth=1.00))

    # 2. Longitudinal Flanking Channel separating Big Blocks (ONLY!) from Center Spine
    #    Twin-Bar blocks ([0.000..0.167] and [0.500..0.667]) remain SOLIDLY BRIDGED to the center spine!
    d_chan_a = sd_segment_periodic_u(u_f, dv_f, 0.167, DV_SPINE + 0.005, 0.500, DV_SPINE + 0.005, pitch_mm, total_v_mm)
    d_chan_b = sd_segment_periodic_u(u_f, dv_f, 0.667, DV_SPINE + 0.005, 1.000, DV_SPINE + 0.005, pitch_mm, total_v_mm)
    g = np.maximum(g, 1.00 * (1.0 - smoothstep(1.30, 1.88, np.minimum(d_chan_a, d_chan_b))))

    # 3. Compact Twin-Bar (=) Blocks at u_sh in [0.000..0.167] and [0.500..0.667]
    #    Crisp closed rectangular horizontal slot (=), solidly bridged to center spine & closed at shoulder!
    for u_tb_mid in (0.0835, 0.5835):
        g = np.maximum(
            g,
            recessed_box(
                u_tb_mid - 0.0145, u_tb_mid + 0.0145,
                0.088, 0.238,
                bevel_mm=0.26, corner_r_mm=0.38, depth=0.98,
            ),
        )

    # 4. Big Block Type A (u_sh in [0.167..0.500], mid = 0.3335):
    #    - Sleek tall inner vertical bar (dv: 0.062..0.108), SPLIT cleanly at midpoint (u_sh = 0.3335)
    #    - Continuous vertical channel at dv = 0.118 separating inner split bar from outer C-bracket
    #    - Bold outer C-bracket (top arm + bottom arm + solid outer shoulder bar dv: 0.198..0.278)
    #      wrapping a deep crisp tall rectangular central pocket (u_sh: 0.244..0.423, dv: 0.116..0.196)
    g = np.maximum(g, trench_seg(0.167, 0.118, 0.500, 0.118, half_w_mm=1.32, bevel_mm=0.26, depth=0.98))
    g = np.maximum(g, trench_seg(0.3335, 0.048, 0.3335, 0.122, half_w_mm=1.30, bevel_mm=0.26, depth=0.98))
    g = np.maximum(
        g,
        recessed_box(
            0.244, 0.423,
            0.116, 0.196,
            bevel_mm=0.28, corner_r_mm=0.42, depth=0.97,
        ),
    )

    # 5. Big Block Type B (u_sh in [0.667..1.000], mid = 0.8335):
    #    Exact radial mirror of Type A (verified 1:1 on ref02 top-right/bottom-left & ref03 above MTT!):
    #    - Bold solid inner C-bracket (solid inner bar dv: 0.062..0.130 + top/bottom arms)
    #      wrapping a deep crisp tall rectangular central pocket (u_sh: 0.744..0.923, dv: 0.130..0.210)
    #    - Continuous vertical groove at dv = 0.212 separating inner C-bracket from outer split bar
    #    - Outer vertical shoulder bar (dv: 0.222..0.278), SPLIT cleanly at midpoint (u_sh = 0.8335)
    g = np.maximum(g, trench_seg(0.667, 0.212, 1.000, 0.212, half_w_mm=1.32, bevel_mm=0.26, depth=0.98))
    g = np.maximum(g, trench_seg(0.8335, 0.208, 0.8335, 0.296, half_w_mm=1.30, bevel_mm=0.26, depth=0.98))
    g = np.maximum(
        g,
        recessed_box(
            0.744, 0.923,
            0.130, 0.210,
            bevel_mm=0.28, corner_r_mm=0.42, depth=0.97,
        ),
    )

    # 6. Subtle stepped chamfer lip along groove bottoms (authentic CNC-molded depth look seen in ref02)
    step_floor = smoothstep(0.55, 0.92, g)

    # Mask strictly to flank region (dv >= DV_SPINE - tiny overlap)
    flank_mask = smoothstep(DV_SPINE - 0.004, DV_SPINE + 0.003, dv_f)
    return g * flank_mask, step_floor * flank_mask


def _render_sidewall_mold_relief(s: int) -> np.ndarray:
    """Ultra-subtle dark-on-dark molded sidewall height relief (NEVER painted white!)."""
    strip_w, strip_h = s, int(s * 0.09)
    im = Image.new("L", (strip_w, strip_h), 0)
    d = ImageDraw.Draw(im)
    f_mold = load_font(int(strip_h * 0.34), style="condensed")
    # Subtle embossed casing specs along the lower-mid sidewall (visible only in specular grazing light)
    d.text((int(strip_w * 0.06), int(strip_h * 0.28)), "20 x 2.35", fill=220, font=f_mold)
    d.text((int(strip_w * 0.52), int(strip_h * 0.28)), "MAX 110 PSI   ANIMA", fill=200, font=f_mold)
    arr = np.asarray(im, dtype=np.float32) / 255.0

    # Place subtly into both sidewalls at |dv| ~ [0.355..0.415] (Row 0 = V=1, Row S-1 = V=0)
    full = np.zeros((s, s), dtype=np.float32)
    y_top0 = int(s * (0.5 - 0.415))
    y_bot0 = int(s * (0.5 + 0.355))
    if y_top0 >= 0 and y_top0 + strip_h <= s:
        full[y_top0:y_top0 + strip_h, :] = arr[::-1, ::-1]
    if y_bot0 >= 0 and y_bot0 + strip_h <= s:
        full[y_bot0:y_bot0 + strip_h, :] = arr
    return full


def build_anima_mtt_textures(total_profile_arc_m: float, size: int = 2048) -> None:
    """Photo-matched Animal MTT chunky geometric tread + deep matte black vulcanized rubber textures."""
    S = size
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
    # Row 0 = V=1.0 (right bead), Row S-1 = V=0.0 (left bead)
    v_top = 1.0 - yy
    dv_signed = v_top - 0.5     # [-0.5 .. +0.5], 0 at crown center
    dv = np.abs(dv_signed)

    # Physical millimeter coordinates for exact isotropic bevels and true metric normals
    pitch_mm = (2.0 * math.pi * OUTER_R / U_TILE) * 1000.0  # ~119.16 mm per full super-period (2 half-cycles)
    total_v_mm = total_profile_arc_m * 1000.0               # ~167.20 mm bead-to-bead
    print(f"[AnimaMTT] Tread physical scale: pitch_full={pitch_mm:.2f}mm (half={pitch_mm*0.5:.2f}mm) | total_v={total_v_mm:.2f}mm")

    DV_SPINE = 0.048

    # 1. Flanking Interlocking Geometric Street Lugs — exact quarter-period glide-reflection Left vs Right!
    #    Right flank (dv_signed >= 0): u_f = xx
    #    Left flank  (dv_signed <  0): u_f = (xx - 0.25) % 1.0
    u_flank = np.where(dv_signed >= 0.0, xx, (xx - 0.25) % 1.0).astype(np.float32)
    g_flank, _ = _eval_flank_groove(u_flank, dv, pitch_mm, total_v_mm)

    # 2. Center Rolling Spine (|dv| <= 0.048):
    #    2a. Crisp straight transverse cuts every 0.25 super-period (u = 0.00, 0.25, 0.50, 0.75)
    g_center = np.zeros((S, S), dtype=np.float32)
    for u_cut in (0.00, 0.25, 0.50, 0.75):
        d_cut = sd_segment_periodic_u(xx, dv, u_cut, 0.0, u_cut, DV_SPINE + 0.005, pitch_mm, total_v_mm)
        g_center = np.maximum(g_center, 1.00 * (1.0 - smoothstep(1.30, 1.88, d_cut)))

    #    2b. Crisp hairline mold seam dead-center along dv = 0 (subtle fine flashing seam matching ref02)
    y_center_mm = dv * total_v_mm
    mold_seam_groove = 0.22 * (1.0 - smoothstep(0.06, 0.36, y_center_mm))
    mold_seam_ridge = 0.07 * np.exp(-((y_center_mm - 0.22) / 0.12) ** 2)

    # Combine center spine + flanking lugs, restricted strictly inside the tread cap (|dv| <= 0.280)
    g_raw = np.maximum(g_flank, g_center)
    g_raw = np.maximum(g_raw, mold_seam_groove)

    # Crisp chunky outer shoulder cliff drop-off at |dv| ~ 0.278 (leaves generous smooth sidewall above sticker!)
    tread_cap = 1.0 - smoothstep(0.274, 0.284, dv)
    g = g_raw * tread_cap

    # Subtle outer shoulder mold parting hairline at |dv| ~ 0.256 (visible in zoom_shoulder.png!)
    shoulder_parting = 0.08 * np.exp(-((dv - 0.256) / 0.0013) ** 2) * (1.0 - g)

    # 3. Uniform Ultra-Fine Matte Sandblasted Rubber Micro-Pebble (velvety matte finish matching ref02!)
    rng = np.random.default_rng(20261221)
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

    # Subtle high-TPI diagonal nylon casing cord texture on smooth sidewall (|dv| in [0.285..0.434])
    sw_mask_f = smoothstep(0.280, 0.290, dv)
    sw_casing_band = sw_mask_f * (1.0 - smoothstep(0.428, 0.436, dv))
    u_mm = xx * pitch_mm
    v_mm = dv_signed * total_v_mm
    diag_phase = (u_mm * 0.72 + np.abs(v_mm) * 0.69) * (2.0 * math.pi / 1.05)
    nylon_cords = 0.014 * np.sin(diag_phase) * sw_casing_band

    # Crisp raised circumferential bead-seat molding rib right beneath the 3-panel sticker (|dv| ~ 0.439)
    # + fine micro-stippled bead-lock band below it (matching zoom_sticker.png!)
    rim_seat_rib = (
        0.52 * np.exp(-((dv - 0.439) / 0.0026) ** 2)
        - 0.18 * np.exp(-((dv - 0.445) / 0.0019) ** 2)
        + 0.15 * np.exp(-((dv - 0.453) / 0.0032) ** 2)
    )
    bead_stipple_band = smoothstep(0.448, 0.456, dv) * (1.0 - smoothstep(0.482, 0.490, dv))
    bead_stipple = 0.042 * bead_stipple_band * fine_grain

    # Ultra-subtle dark-on-dark molded sidewall relief lettering (height only, ZERO white paint!)
    mold_text = 0.050 * _render_sidewall_mold_relief(S) * sw_casing_band

    # 4. Physical Heightfield in Millimeters (deep steep chiseled 3.35 mm chunky street blocks!)
    h_mm = (
        3.35 * tread_cap * (1.0 - g)
        + 0.022 * tread_cap * (1.0 - 0.85 * g) * fine_grain
        + mold_seam_ridge * tread_cap * (1.0 - g_center)
        - shoulder_parting
        + 0.010 * sw_mask_f * fine_grain
        + nylon_cords
        + rim_seat_rib
        + bead_stipple
        + mold_text
    ).astype(np.float32)

    # 5. Deep Matte Vulcanized Charcoal-Black Rubber BaseMap (lum strictly in [11..28]/255)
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
    print(f"[AnimaMTT] BM lum stats: min={bm_u8.min()} p50={int(np.median(bm_u8))} max={bm_u8.max()} mean={bm_u8.mean():.1f}")

    Image.fromarray(bm_u8, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "anima_mtt_bm_1k.png")
    Image.fromarray(bm_u8, mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "anima_mtt_bm.png")

    # Strong crisp tangent Normal Map (true metric gradients -> steep chiseled trapezoidal block walls!)
    nm_full = height_to_normal_rgb(h_mm, pitch_mm=pitch_mm, total_v_mm=total_v_mm, strength=1.28)
    Image.fromarray(nm_full, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "anima_mtt_nm_1k.png")
    Image.fromarray(nm_full, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "anima_mtt_nm.png")

    # MaskMap (R=0 Metallic, G=deep dark groove AO, B=0 dent-free height!, A=matte smoothness ~0.16..0.27)
    ao = np.clip(0.97 - 0.77 * g - 0.03 * sw_mask_f + 0.012 * fine_grain, 0.18, 0.97)
    sm = np.clip(
        0.255 * tread_cap
        + 0.212 * (1.0 - tread_cap)
        - 0.155 * g
        + 0.025 * rim_seat_rib
        + 0.012 * fine_grain
        + 0.006 * nylon_cords,
        0.10,
        0.27,
    )
    ht_zero = np.zeros((S, S), dtype=np.float32)  # zero tessellation -> dent-free silhouette!
    mm_full = pack_tire_mask(ao, ht_zero, sm)
    Image.fromarray(mm_full, mode="RGBA").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "anima_mtt_mm_1k.png")
    Image.fromarray(mm_full, mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "anima_mtt_mm.png")

    sw_u8 = np.clip(sw_mask_f * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(sw_u8, mode="L").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "anima_mtt_sidewall_mask.png")
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(TEX_DIR / "anima_mtt_empty_rgba.png")

    # Diagnostic vertical tread preview (matches ref02 top-down orientation for instant 1:1 visual inspection!)
    r0 = int(S * 0.19)
    r1 = int(S * 0.81)
    tread_strip = np.clip(
        (0.28 + 0.64 * (1.0 - g[r0:r1, :]) * tread_cap[r0:r1, :] + 0.06 * (nm_full[r0:r1, :, 0].astype(np.float32) / 255.0 - 0.5)) * 255.0,
        0, 255,
    ).astype(np.uint8)
    # Rotate 90 deg CCW so u runs vertically UP like user_ref02 and tile 1.5x vertically
    rot_strip = np.rot90(tread_strip, k=1)
    tiled = np.vstack([rot_strip[rot_strip.shape[0] // 2:, :], rot_strip])
    Image.fromarray(tiled, mode="L").resize((640, 960), Image.Resampling.LANCZOS).save(OUT_DIR / "anima_mtt_tread_diag_preview.png")


# ---------------------------------------------------------------------------
# Exact Photo-Matched 3-Panel Sidewall Hotpatch (user_ref03, Physical Aspect-Corrected)
# ---------------------------------------------------------------------------
def _cubic_bezier(p0, p1, p2, p3, n: int = 28) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for k in range(n + 1):
        t = k / n
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def _render_tight_text(
    text: str,
    font: ImageFont.FreeTypeFont,
    color: Tuple[int, int, int, int],
    x_scale: float = 1.0,
    stroke_w: int = 0,
    stroke_col: Tuple[int, int, int, int] | None = None,
) -> Image.Image:
    tmp = Image.new("RGBA", (2400, 800), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    sc = stroke_col if stroke_col is not None else color
    td.text((200, 140), text, font=font, fill=color, stroke_width=stroke_w, stroke_fill=sc)
    bbox = tmp.getbbox()
    if bbox is None:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    crop = tmp.crop(bbox)
    if abs(x_scale - 1.0) > 1e-3:
        crop = crop.resize((max(1, int(round(crop.width * x_scale))), crop.height), Image.Resampling.LANCZOS)
    return crop


def draw_anima_mtt_black_sticker(w_uv_m: float, h_uv_m: float) -> None:
    """Draw the iconic slim 3-panel white/crimson-red/black sidewall hotpatch matching user_ref03 1:1.

    Physical UV box: ~134.4 mm x 26.4 mm (aspect ~5.08:1, WAY below 12:1 / 16x aniso!).
    Lower half of the UV strip holds the 3-panel white-bordered badge (~115 mm x 14.8 mm = 7.8:1 aspect)
    sitting right above the bead-seat molding rib, leaving smooth matte black sidewall above it!
    """
    aspect = w_uv_m / h_uv_m
    H = 600
    W = int(round(H * aspect))
    print(f"[AnimaMTT] Sticker physical UV box: {w_uv_m*1000:.1f}mm x {h_uv_m*1000:.1f}mm (aspect {aspect:.2f}:1) -> canvas {W}x{H}")

    white = (247, 248, 250, 255)
    crimson = (217, 56, 41, 255)        # #D93829 vibrant crimson-red matching user_ref03
    black = (18, 19, 22, 255)           # deep matte ink black for MTT center box

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Place 3-panel badge cleanly right above the bead-seat rib (y_bot = 0.962*H) leaving a muscular
    # smooth matte black sidewall band above it (~12.8 mm tall x 114 mm wide = 8.9:1 sleek ribbon matching ref03!)
    badge_w = int(round(W * 0.855))
    badge_h = int(round(H * 0.485))
    bx0 = (W - badge_w) // 2
    by1 = int(round(H * 0.962))
    by0 = by1 - badge_h
    bx1 = bx0 + badge_w

    # 1. Crisp pure white outer rectangle backing the entire 3-panel hotpatch
    d.rectangle([bx0, by0, bx1, by1], fill=white)

    # Border & divider thicknesses proportional to badge height (matching zoom_sticker.png)
    pad_outer = max(6, int(round(badge_h * 0.068)))      # crisp white outer margin
    pin_w = max(3, int(round(badge_h * 0.028)))          # crisp crimson inner pinstripe
    gap_div = max(8, int(round(badge_h * 0.060)))        # crisp white gap between panels
    inner_gap = max(4, int(round(badge_h * 0.036)))      # thin white hairline inside red frame of Panels 2 & 3

    iy0 = by0 + pad_outer
    iy1 = by1 - pad_outer
    ix0 = bx0 + pad_outer
    ix1 = bx1 - pad_outer
    avail_w = (ix1 - ix0) - 2 * gap_div

    # Exact panel width split: 53% (Left beast-claw) | 28% (Center MTT) | 19% (Right X-circle)
    w_p1 = int(round(avail_w * 0.530))
    w_p2 = int(round(avail_w * 0.280))
    w_p3 = avail_w - w_p1 - w_p2

    p1_x0, p1_x1 = ix0, ix0 + w_p1
    p2_x0, p2_x1 = p1_x1 + gap_div, p1_x1 + gap_div + w_p2
    p3_x0, p3_x1 = p2_x1 + gap_div, ix1

    # -----------------------------------------------------------------------
    # PANEL 1 (Left ~53%): Crisp white fill + crimson pinstripe + dynamic leaping-beast/wing-claw graphic
    # -----------------------------------------------------------------------
    p1_in_x0 = p1_x0 + pin_w
    p1_in_y0 = iy0 + pin_w
    p1_in_x1 = p1_x1 - pin_w
    p1_in_y1 = iy1 - pin_w
    d.rectangle([p1_x0, iy0, p1_x1, iy1], fill=crimson)
    d.rectangle([p1_in_x0, p1_in_y0, p1_in_x1, p1_in_y1], fill=white)

    # Render Panel 1 artwork clipped cleanly inside [p1_in_x0..p1_in_x1, p1_in_y0..p1_in_y1]
    pw1 = p1_in_x1 - p1_in_x0
    ph1 = p1_in_y1 - p1_in_y0
    art1 = Image.new("RGBA", (pw1, ph1), white)
    ad1 = ImageDraw.Draw(art1)

    def P(u: float, v: float) -> Tuple[float, float]:
        return (u * pw1, v * ph1)

    # Smooth silkscreen-grade vector leaping-beast/wing-claw silhouette matching zoom_sticker.png balance:
    # A) Main crimson leaping-beast torso & arched back sweeping cleanly from left haunch up to upper-right crest
    body_poly = (
        [P(0.00, 0.00), P(0.16, 0.00)]
        + _cubic_bezier(P(0.16, 0.00), P(0.13, 0.36), P(0.21, 0.54), P(0.32, 0.43), 28)
        + _cubic_bezier(P(0.32, 0.43), P(0.47, 0.27), P(0.64, 0.13), P(0.83, 0.09), 32)
        + _cubic_bezier(P(0.83, 0.09), P(0.75, 0.24), P(0.66, 0.33), P(0.57, 0.34), 24)
        + _cubic_bezier(P(0.57, 0.34), P(0.43, 0.40), P(0.31, 0.62), P(0.25, 0.94), 28)
        + _cubic_bezier(P(0.25, 0.94), P(0.23, 0.99), P(0.21, 0.99), P(0.19, 0.78), 16)
        + _cubic_bezier(P(0.19, 0.78), P(0.18, 0.92), P(0.17, 1.00), P(0.15, 1.00), 14)
        + [P(0.00, 1.00)]
    )
    ad1.polygon(body_poly, fill=crimson)

    # B) Smooth organic white crescent claw slits carving the bottom-left paw cleanly (no spiky triangles!)
    claw_arc_1 = (
        _cubic_bezier(P(0.00, 0.60), P(0.06, 0.55), P(0.12, 0.68), P(0.16, 1.00), 24)
        + [P(0.12, 1.00)]
        + _cubic_bezier(P(0.12, 1.00), P(0.09, 0.74), P(0.04, 0.66), P(0.00, 0.69), 24)
    )
    ad1.polygon(claw_arc_1, fill=white)

    claw_arc_2 = (
        _cubic_bezier(P(0.00, 0.79), P(0.04, 0.77), P(0.08, 0.86), P(0.10, 1.00), 20)
        + [P(0.06, 1.00)]
        + _cubic_bezier(P(0.06, 1.00), P(0.04, 0.90), P(0.02, 0.86), P(0.00, 0.87), 20)
    )
    ad1.polygon(claw_arc_2, fill=white)

    # C) Slender white sleek upper-back speed highlight inside the upper-right arch
    back_slit = (
        _cubic_bezier(P(0.52, 0.24), P(0.63, 0.19), P(0.71, 0.20), P(0.76, 0.29), 20)
        + _cubic_bezier(P(0.76, 0.29), P(0.69, 0.30), P(0.60, 0.28), P(0.52, 0.24), 20)
    )
    ad1.polygon(back_slit, fill=white)

    # D) Mid-right sweeping diagonal wing-rib blade slashing gracefully down-left into white belly
    slash_mid = (
        _cubic_bezier(P(0.83, 0.09), P(0.75, 0.32), P(0.67, 0.60), P(0.62, 0.93), 28)
        + _cubic_bezier(P(0.62, 0.93), P(0.69, 0.64), P(0.79, 0.35), P(0.86, 0.14), 28)
    )
    ad1.polygon(slash_mid, fill=crimson)

    # E) Right forward beast-head / upper-wing sweep flaring cleanly to top-right with organic curved underside
    right_crest = (
        [P(0.80, 0.00), P(1.00, 0.00), P(1.00, 0.36)]
        + _cubic_bezier(P(1.00, 0.36), P(0.95, 0.31), P(0.89, 0.34), P(0.86, 0.50), 22)
        + _cubic_bezier(P(0.86, 0.50), P(0.84, 0.66), P(0.85, 0.84), P(0.88, 1.00), 22)
        + [P(0.76, 1.00)]
        + _cubic_bezier(P(0.76, 1.00), P(0.79, 0.74), P(0.84, 0.44), P(0.90, 0.19), 26)
        + _cubic_bezier(P(0.90, 0.19), P(0.86, 0.10), P(0.83, 0.05), P(0.80, 0.00), 16)
    )
    ad1.polygon(right_crest, fill=crimson)

    img.paste(art1, (p1_in_x0, p1_in_y0))

    # -----------------------------------------------------------------------
    # PANEL 2 (Center ~28%): Deep black box + crisp red pinstripe + white hairline + tall white MTT
    # -----------------------------------------------------------------------
    d.rectangle([p2_x0, iy0, p2_x1, iy1], fill=crimson)
    d.rectangle([p2_x0 + pin_w, iy0 + pin_w, p2_x1 - pin_w, iy1 - pin_w], fill=white)
    b2_x0 = p2_x0 + pin_w + inner_gap
    b2_y0 = iy0 + pin_w + inner_gap
    b2_x1 = p2_x1 - pin_w - inner_gap
    b2_y1 = iy1 - pin_w - inner_gap
    d.rectangle([b2_x0, b2_y0, b2_x1, b2_y1], fill=black)

    # Tall crisp geometric sans-serif "MTT" with subtle crimson hairline accent (matching zoom_sticker.png!)
    box2_w = b2_x1 - b2_x0
    box2_h = b2_y1 - b2_y0
    target_th = int(round(box2_h * 0.74))
    f_mtt = load_font(int(target_th * 1.45), style="clean")

    glyphs_red = []
    glyphs_wht = []
    for ch in "MTT":
        gr = _render_tight_text(ch, f_mtt, crimson, x_scale=1.06, stroke_w=4, stroke_col=crimson)
        gw = _render_tight_text(ch, f_mtt, white, x_scale=1.06, stroke_w=3, stroke_col=white)
        sc = target_th / float(gw.height)
        nw = max(1, int(round(gw.width * sc)))
        nh = target_th
        glyphs_red.append(gr.resize((nw, nh), Image.Resampling.LANCZOS))
        glyphs_wht.append(gw.resize((nw, nh), Image.Resampling.LANCZOS))

    trk = int(round(target_th * 0.16))
    tot_tw = sum(g.width for g in glyphs_wht) + trk * (len(glyphs_wht) - 1)
    if tot_tw > int(box2_w * 0.80):
        s_fit = (box2_w * 0.80) / float(tot_tw)
        trk = max(4, int(round(trk * s_fit)))
        for idx in range(len(glyphs_wht)):
            nw = max(1, int(round(glyphs_wht[idx].width * s_fit)))
            nh = max(1, int(round(glyphs_wht[idx].height * s_fit)))
            glyphs_wht[idx] = glyphs_wht[idx].resize((nw, nh), Image.Resampling.LANCZOS)
            glyphs_red[idx] = glyphs_red[idx].resize((nw, nh), Image.Resampling.LANCZOS)
        tot_tw = sum(g.width for g in glyphs_wht) + trk * (len(glyphs_wht) - 1)

    cx = b2_x0 + (box2_w - tot_tw) // 2
    cy = b2_y0 + (box2_h - glyphs_wht[0].height) // 2
    accent_dx = max(4, int(round(target_th * 0.032)))
    accent_dy = max(2, int(round(target_th * 0.014)))
    for gr, gw in zip(glyphs_red, glyphs_wht):
        img.alpha_composite(gr, (cx + accent_dx, cy + accent_dy))
        img.alpha_composite(gw, (cx, cy))
        cx += gw.width + trk

    # -----------------------------------------------------------------------
    # PANEL 3 (Right ~19%): Crimson-red box + white circular emblem with thin red X & 4 micro-glyphs
    # -----------------------------------------------------------------------
    d.rectangle([p3_x0, iy0, p3_x1, iy1], fill=crimson)
    d.rectangle([p3_x0 + pin_w, iy0 + pin_w, p3_x1 - pin_w, iy1 - pin_w], fill=white)
    b3_x0 = p3_x0 + pin_w + inner_gap
    b3_y0 = iy0 + pin_w + inner_gap
    b3_x1 = p3_x1 - pin_w - inner_gap
    b3_y1 = iy1 - pin_w - inner_gap
    d.rectangle([b3_x0, b3_y0, b3_x1, b3_y1], fill=crimson)

    # White circular emblem centered in Panel 3
    box3_w = b3_x1 - b3_x0
    box3_h = b3_y1 - b3_y0
    rad = int(round(min(box3_w, box3_h) * 0.34))
    ecx = (b3_x0 + b3_x1) // 2
    ecy = (b3_y0 + b3_y1) // 2
    d.ellipse([ecx - rad, ecy - rad, ecx + rad, ecy + rad], fill=white)

    # Crisp thin crimson diagonal 'X' dividing the white circle cleanly into 4 quadrants
    x_arm = int(round(rad * 0.74))
    x_lw = max(4, int(round(rad * 0.095)))
    d.line([(ecx - x_arm, ecy - x_arm), (ecx + x_arm, ecy + x_arm)], fill=crimson, width=x_lw)
    d.line([(ecx - x_arm, ecy + x_arm), (ecx + x_arm, ecy - x_arm)], fill=crimson, width=x_lw)

    # Subtle crisp crimson micro-glyphs in the 4 quadrants: A (top), N (left), M (right), A (bottom)
    qf = load_font(max(16, int(round(rad * 0.56))), style="bold")
    q_off = int(round(rad * 0.50))
    for ch, dx_q, dy_q in (("A", 0, -q_off), ("N", -q_off, 0), ("M", q_off, 0), ("A", 0, q_off)):
        qg = _render_tight_text(ch, qf, crimson, x_scale=1.0, stroke_w=1, stroke_col=crimson)
        q_th = max(10, int(round(rad * 0.36)))
        q_tw = max(8, int(round(qg.width * q_th / max(1, qg.height))))
        qg = qg.resize((q_tw, q_th), Image.Resampling.LANCZOS)
        img.alpha_composite(qg, (ecx + dx_q - q_tw // 2, ecy + dy_q - q_th // 2))

    # Save crisp true-aspect unwrapped preview on matte black backdrop for inspection
    prev_w = 1800
    prev_h = max(240, int(round(prev_w / aspect)))
    prev_bg = Image.new("RGBA", (prev_w, prev_h), (20, 21, 23, 255))
    prev_bg.alpha_composite(img.resize((prev_w, prev_h), Image.Resampling.LANCZOS))
    prev_bg.convert("RGB").save(OUT_DIR / "anima_mtt_black_sticker_unwrapped_preview.png")

    # Downsample to SDK-cap 512x512 RGBA and JFA-dilate RGB across transparent pixels (zero mip halos!)
    img_512 = img.resize((512, 512), Image.Resampling.LANCZOS)
    arr_512 = jfa_dilate_rgb(np.asarray(img_512, dtype=np.uint8))
    Image.fromarray(arr_512, mode="RGBA").save(TEX_DIR / "anima_mtt_black_sticker.png")
    Image.fromarray(arr_512, mode="RGBA").save(OUT_DIR / "anima_mtt_black_sticker_preview.png")


# ---------------------------------------------------------------------------
# Exact BMX Streets 20x2.35" Tire Mesh (<= 2,000 Unity verts SDK cap!)
# ---------------------------------------------------------------------------
def build_tire_mesh(
    profile: List[Tuple[float, float, float]],
    name: str = "BMX_Tire_Anima_MTT",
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

            # UV0 (map1) — exact integer U wrapping [0..14]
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
    prof = [(-0.0175, 0.205), (-0.0175, 0.191), (0.0175, 0.191), (0.0175, 0.205)]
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

    ib = bpy.data.images.load(str(OUT_DIR / "anima_mtt_bm_1k.png"), check_existing=True); ib.colorspace_settings.name = 'sRGB'
    tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = ib
    nt.links.new(uv0.outputs["UV"], tb.inputs["Vector"])

    isw = bpy.data.images.load(str(TEX_DIR / "anima_mtt_sidewall_mask.png"), check_existing=True); isw.colorspace_settings.name = 'Non-Color'
    tsw = nt.nodes.new("ShaderNodeTexImage"); tsw.image = isw
    nt.links.new(uv0.outputs["UV"], tsw.inputs["Vector"])

    imm = bpy.data.images.load(str(OUT_DIR / "anima_mtt_mm_1k.png"), check_existing=True); imm.colorspace_settings.name = 'Non-Color'
    tmm = nt.nodes.new("ShaderNodeTexImage"); tmm.image = imm
    nt.links.new(uv0.outputs["UV"], tmm.inputs["Vector"])

    sep_mm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tmm.outputs["Color"], sep_mm.inputs["Color"])

    # Multiply BM by MM.G (AO) to match MG_Tire _AOBaseMapBlendMultiplier dark grooves!
    ao_mul = nt.nodes.new("ShaderNodeMix"); ao_mul.data_type = 'RGBA'; ao_mul.blend_type = 'MULTIPLY'
    ao_mul.inputs["Factor"].default_value = 0.95
    nt.links.new(tb.outputs["Color"], ao_mul.inputs["A"])
    nt.links.new(sep_mm.outputs["Green"], ao_mul.inputs["B"])

    mix_sw = nt.nodes.new("ShaderNodeMix"); mix_sw.data_type = 'RGBA'
    mix_sw.inputs["B"].default_value = (0.008, 0.009, 0.010, 1.0)
    nt.links.new(tsw.outputs["Color"], mix_sw.inputs["Factor"])
    nt.links.new(ao_mul.outputs["Result"], mix_sw.inputs["A"])

    ist = bpy.data.images.load(str(TEX_DIR / "anima_mtt_black_sticker.png"), check_existing=True); ist.colorspace_settings.name = 'sRGB'
    tst = nt.nodes.new("ShaderNodeTexImage"); tst.image = ist; tst.extension = 'CLIP'; tst.interpolation = 'Cubic'
    nt.links.new(uv1.outputs["UV"], tst.inputs["Vector"])

    mix_st = nt.nodes.new("ShaderNodeMix"); mix_st.data_type = 'RGBA'
    nt.links.new(tst.outputs["Alpha"], mix_st.inputs["Factor"])
    nt.links.new(mix_sw.outputs["Result"], mix_st.inputs["A"])
    nt.links.new(tst.outputs["Color"], mix_st.inputs["B"])
    nt.links.new(mix_st.outputs["Result"], bsdf.inputs["Base Color"])

    inm = bpy.data.images.load(str(OUT_DIR / "anima_mtt_nm_1k.png"), check_existing=True); inm.colorspace_settings.name = 'Non-Color'
    tnm = nt.nodes.new("ShaderNodeTexImage"); tnm.image = inm
    nt.links.new(uv0.outputs["UV"], tnm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.85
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
    add_area("GrazingFront", (0.0, -0.70, 0.55), (0.0, 0.0, 0.18), 30.0, 0.7, (0.96, 0.97, 1.0))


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
    print("[AnimaMTT] === 1. Cleaning stale files & computing exact 20x2.35 tire profile ===")
    clean_stale_outputs()
    profile, total_arc_m = compute_tire_profile()
    l_arc_m, h_strip_m, w_uv_m, h_uv_m = compute_sticker_physical_dims(profile)
    print(f"[AnimaMTT] Profile total_arc={total_arc_m*1000:.2f}mm | Sticker strip L_arc={l_arc_m*1000:.2f}mm H_strip={h_strip_m*1000:.2f}mm")

    print("[AnimaMTT] === 2. Generating photo-matched Animal MTT tread & 3-panel hotpatch ===")
    build_anima_mtt_textures(total_arc_m, size=2048)
    draw_anima_mtt_black_sticker(w_uv_m, h_uv_m)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    tire = build_tire_mesh(profile)

    vs = [v.co for v in tire.data.vertices]
    xs, ys, zs = [-v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    print(
        f"[AnimaMTT] EXPORT verts={len(vs)} faces={len(tire.data.polygons)} | "
        f"Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}] | "
        f"UVs={[u.name for u in tire.data.uv_layers]}"
    )

    bpy.ops.object.select_all(action='DESELECT')
    tire.select_set(True)
    bpy.context.view_layer.objects.active = tire
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_DIR / "BMX_Tire_Anima_MTT.fbx"),
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        bake_space_transform=True,
        axis_forward='Z',
        axis_up='Y',
        object_types={'MESH'},
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
    )

    mat_black = make_blackwall_preview_mat("Anima_MTT_Black")
    prev_black = tire.copy(); prev_black.data = tire.data.copy(); prev_black.name = "PrevBlack"
    prev_black.data.materials.append(mat_black)
    bpy.context.collection.objects.link(prev_black)

    tire.hide_render = True
    rim = build_preview_rim()

    # 256x256 Transparent Shop Icon (Blackwall ONLY)
    setup_studio(transparent=True)
    rim.hide_render = True
    render_cam("IconBlack", (0.64, 0.30, 0.24), (0.0, 0.0, 0.0), 46.0, 256, 256, ICON_DIR / "BMX_Tire_Anima_MTT_Black_Icon.png")

    # 4-panel Blender Verification Sheet matched directly to ALL 3 user reference photo angles!
    bpy.context.scene.render.film_transparent = False
    rim.hide_render = False
    panels = [
        ("REF03 MATCH: LEFT 3-PANEL HOTPATCH MACRO",   (0.36, 0.00, 0.20),  (0.0, 0.00, 0.22), 62.0),
        ("OPPOSITE FLANK: RIGHT 3-PANEL HOTPATCH",     (-0.36, 0.00, 0.20), (0.0, 0.00, 0.22), 62.0),
        ("REF02 MATCH: TOP-DOWN TREAD MACRO",          (0.00, 0.22, 0.44),  (0.0, 0.02, 0.25), 62.0),
        ("REF01 MATCH: 3/4 MOUNTED ANGLE HERO",        (0.34, 0.36, 0.36),  (0.0, 0.04, 0.15), 50.0),
    ]
    sheet = Image.new("RGB", (1600, 1200), (22, 24, 28))
    ds = ImageDraw.Draw(sheet)
    fl = load_font(22, style="bold")
    for i, (lbl, loc, tgt, lens) in enumerate(panels):
        tp = OUT_DIR / f"_tmp_mtt_{i}.png"
        render_cam(f"V_{i}", loc, tgt, lens, 800, 600, tp)
        x0, y0 = (i % 2) * 800, (i // 2) * 600
        sheet.paste(Image.open(tp), (x0, y0))
        ds.text((x0 + 18, y0 + 14), lbl, fill=(242, 244, 248), font=fl)
        tp.unlink(missing_ok=True)
    sheet.save(OUT_DIR / "anima_mtt_tires_verify.png")

    # 1920x1080 Blackwall-Only mod.io Cover (two Blackwall tires: side 3-panel hero + tread showcase)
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

    cov_p = OUT_DIR / "AnimaMttTiresPack_cover_1920x1080.png"
    render_cam("CoverCam", (0.94, 0.88, 0.56), (0.0, 0.02, 0.04), 44.0, 1920, 1080, cov_p)
    cov = Image.open(cov_p).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 126], fill=(217, 56, 41))
    dc.text((70, 44), "ANIMA MTT 20x2.35\" BMX TIRE", fill=(242, 244, 247), font=load_font(42, style="bold"))
    dc.text((72, 96), "BLACKWALL   ·   INTERLOCKING STREET/DIRT TREAD   ·   MG_TIRE PBR", fill=(192, 198, 210), font=load_font(20, style="bold"))
    cov.save(cov_p)

    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "anima_mtt_tires_master.blend"))
    print("[AnimaMTT] === DONE ===")


if __name__ == "__main__":
    main()
