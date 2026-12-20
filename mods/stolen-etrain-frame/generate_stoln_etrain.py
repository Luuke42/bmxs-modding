"""Blender 5.3 Generator for Photorealistic 1:1 Stoln E-Train 20.75" BMX Street Frame.

Builds the exact Stoln E-Train chromoly street BMX frame photo-matched 1:1 to all
8 owner reference photos (user_ref01..user_ref08) in Level Bike Space, transforms
every vertex and MashBox SDK anchor into BMX Streets Frame-Local Space (Head Tube
vertical along +Y, centered at origin), and exports:
  - fbx/BMX_Frame_Stoln_ETrain.fbx              (single clean mesh < 19,000 verts)
  - textures/stoln_etrain_cyan_alb.png          (1024x1024 RGB Gloss Tiffany/Mint Cyan)
  - textures/stoln_etrain_white_alb.png         (1024x1024 RGB Gloss Pure Automotive White)
  - textures/stoln_etrain_nrm.png               (512x512 RGB calm anti-shimmer normal map)
  - textures/stoln_etrain_mask.png              (256x256 RGBA HDRP mask map)
  - icons/BMX_Frame_Stoln_ETrain_Turquoise_Icon.png (256x256 RGBA transparent shop icon)
  - icons/BMX_Frame_Stoln_ETrain_White_Icon.png     (256x256 RGBA transparent shop icon)
  - output/stoln_etrain_gauntlet.png            (6-panel 1:1 visual comparison sheet)
  - output/StolnETrainFramePack_cover_1920x1080.png

Coordinate Convention (Mathematically Proven for Blender 5.3 -> Unity FBX):
  - u2b(x, y, z) = Vector((x, z, y))
  - Export FBX with axis_forward='Z', axis_up='Y', bake_space_transform=True:
      Blender (x, z, y) -> FBX (-x, y, z) -> Unity FBX X-flip -> Unity (+x, +y, +z)!
  - Result: Zero mirroring! Right side (+X) in Blender IS Right side (+X) in Unity,
    and the head-tube serif "S" cutout reads identically left-to-right in Blender & Unity.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\stolen-etrain-frame")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Exact Real-World 20.75" Stoln E-Train Geometry (Meters, Level Bike Space)
#   Origin = BB center (0, 0, 0), +Y up, +Z forward, +X right.
# ---------------------------------------------------------------------------
IN = 0.0254
TT_EFF = 20.75 * IN                  # 0.52705 m effective horizontal top tube
HTA_DEG = 74.5                       # Published E-Train head tube angle
STA_DEG = 71.0                       # Seat tube angle
TILT_DEG = 90.0 - HTA_DEG            # +15.5 deg around +X brings HT to +Y vertical
SEAT_ROT_DEG = -(HTA_DEG - STA_DEG)  # -3.5 deg relative to vertical HT
CS_LEN = 13.75 * IN                  # 0.34925 m chainstay length (clean 2.40" clearance)
BB_HEIGHT = 11.75 * IN               # 0.29845 m BB height
WHEEL_R = 0.262                      # BMX Streets 20" x 2.40" wheel radius
BB_RISE = BB_HEIGHT - WHEEL_R        # +0.03645 m above rear axle

HT_LEN = 0.117                       # 117 mm hourglass integrated head tube
HT_HALF = HT_LEN * 0.5               # 0.0585 m

HT_DIR = (0.0, math.sin(math.radians(HTA_DEG)), -math.cos(math.radians(HTA_DEG)))
ST_DIR = (0.0, math.sin(math.radians(STA_DEG)), -math.cos(math.radians(STA_DEG)))

BB_SRC = (0.0, 0.0, 0.0)
REAR_AXLE_SRC = (0.0, -BB_RISE, -math.sqrt(CS_LEN * CS_LEN - BB_RISE * BB_RISE))

# Level with Vanilla BMX Streets fork (302.2 mm vertical axle-to-crown)
HT_BOT_Y = -BB_RISE + 0.3022
HT_CENTER_Y = HT_BOT_Y + HT_HALF * HT_DIR[1]

# TT & DT junction positions along HT axis (matched to user_ref05 & user_ref07)
HT_TT_S = 0.0295                     # TT center 29 mm below HT top rim -> generous upper cup & gusset
HT_DT_S = -0.0240                    # DT center 34.5 mm above HT bottom rim -> crisp gap between TT & DT

HT_TT_Y = HT_CENTER_Y + HT_TT_S * HT_DIR[1]
Z_ST_AT_HT_TT = -HT_TT_Y / math.tan(math.radians(STA_DEG))
HT_TT_Z = Z_ST_AT_HT_TT + TT_EFF
HT_CENTER_Z = HT_TT_Z - HT_TT_S * HT_DIR[2]

HT_CENTER_SRC = (0.0, HT_CENTER_Y, HT_CENTER_Z)
HT_BOT_SRC = (
    HT_CENTER_SRC[0] - HT_HALF * HT_DIR[0],
    HT_CENTER_SRC[1] - HT_HALF * HT_DIR[1],
    HT_CENTER_SRC[2] - HT_HALF * HT_DIR[2],
)
HT_TOP_SRC = (
    HT_CENTER_SRC[0] + HT_HALF * HT_DIR[0],
    HT_CENTER_SRC[1] + HT_HALF * HT_DIR[1],
    HT_CENTER_SRC[2] + HT_HALF * HT_DIR[2],
)
HT_TT_SRC = (
    HT_CENTER_SRC[0] + HT_TT_S * HT_DIR[0],
    HT_CENTER_SRC[1] + HT_TT_S * HT_DIR[1],
    HT_CENTER_SRC[2] + HT_TT_S * HT_DIR[2],
)
HT_DT_SRC = (
    HT_CENTER_SRC[0] + HT_DT_S * HT_DIR[0],
    HT_CENTER_SRC[1] + HT_DT_S * HT_DIR[1],
    HT_CENTER_SRC[2] + HT_DT_S * HT_DIR[2],
)

# 8.5" standover geometry (210 mm BB-to-TT center along ST + 36 mm exposed forward-facing integrated clamp)
ST_TT_LEN = 0.210
ST_TOP_LEN = 0.246
ST_TT_SRC = (0.0, ST_TT_LEN * ST_DIR[1], ST_TT_LEN * ST_DIR[2])
ST_TOP_SRC = (0.0, ST_TOP_LEN * ST_DIR[1], ST_TOP_LEN * ST_DIR[2])

# Tube Radii (meters) — exact 1:1 photo proportions (user_ref02, user_ref05, user_ref07, user_ref08)
R_ST = 0.0148                        # 29.6 mm painted OD (28.6 mm chromoly + gloss coat)
R_TT_ST = 0.0145                     # 29.0 mm OD at ST (< R_ST so TT->ST saddle weld seats cleanly!)
R_TT_HT = 0.0160                     # 32.0 mm subtle hydroformed flare toward head tube
R_DT_BB = 0.0172                     # 34.4 mm OD at Spanish BB
R_DT_HT = 0.0184                     # 36.8 mm subtle flare toward head tube
R_CS_FRONT = 0.0102                  # 20.4 mm OD at BB
R_CS_REAR = 0.0078                   # 15.6 mm OD at dropout
R_SS_TOP = 0.0084                    # 16.8 mm OD at seat tube
R_SS_REAR = 0.0068                   # 13.6 mm OD at dropout
HUB_SPACING = 0.110                  # 110 mm inside-to-inside dropout spacing
DROPOUT_THICK = 0.0056               # 5.6 mm thick laser-cut beveled dropouts


def lvl_to_frame(p: Tuple[float, float, float]) -> Tuple[float, float, float]:
    """Transform Level Bike Space (BB origin) -> Unity Frame-Local Space (HT vertical +Y at origin)."""
    dx = p[0] - HT_CENTER_SRC[0]
    dy = p[1] - HT_CENTER_SRC[1]
    dz = p[2] - HT_CENTER_SRC[2]
    rad = math.radians(TILT_DEG)
    c, s = math.cos(rad), math.sin(rad)
    return (dx, dy * c - dz * s, dy * s + dz * c)


def lvl_dir_to_frame(d: Tuple[float, float, float]) -> Tuple[float, float, float]:
    rad = math.radians(TILT_DEG)
    c, s = math.cos(rad), math.sin(rad)
    return (d[0], d[1] * c - d[2] * s, d[1] * s + d[2] * c)


def u2b(x: float, y: float, z: float) -> Vector:
    """Unity Frame-Local (X right, Y up, Z forward) -> Blender (+x, +z, +y)."""
    return Vector((x, z, y))


def lvl2b(p: Tuple[float, float, float]) -> Vector:
    return u2b(*lvl_to_frame(p))


def uvec(x: float, y: float, z: float) -> Vector:
    return Vector((x, z, y))


# Exact computed Unity Frame-Local Anchors
ANCHORS_UNITY = {
    "Forks_Anchor": lvl_to_frame(HT_BOT_SRC),
    "Headset_Anchor": lvl_to_frame(HT_TOP_SRC),
    "BB_Anchor": lvl_to_frame(BB_SRC),
    "SeatClamp_Anchor": lvl_to_frame(ST_TOP_SRC),
    "SeatPost_Anchor": lvl_to_frame(ST_TOP_SRC),
    "RearWheel_Anchor": lvl_to_frame(REAR_AXLE_SRC),
    "Rear_Left_Peg_Anchor_Local": (-0.0565, 0.0, 0.0),
    "Rear_Right_Peg_Anchor_Local": (0.0570, 0.0, 0.0),
    "Rear_Left_HubGuard_Anchor_Local": (-0.0517, 0.0, 0.0),
    "Rear_Right_HubGuard_Anchor_Local": (0.0517, 0.0, 0.0),
}

# 2 Authentic Glossy Automotive Clearcoat Colorways
COLORWAYS: List[Tuple[str, str, Dict]] = [
    (
        "Cyan",
        "cyan",
        {
            # Rich Glossy Tiffany / Mint Cyan: sRGB (126, 218, 202) / #7EDACA (true bright Tiffany Mint under HDRP ACES!)
            "base_srgb": (126 / 255.0, 218 / 255.0, 202 / 255.0),
            "metal": 0.05,
            "smooth": 0.86,
            "coat_blender": 0.90,
        },
    ),
    (
        "White",
        "white",
        {
            # Crisp Glossy Pure Automotive White: sRGB (242, 244, 241) / #F2F4F1 (user_ref01..08)
            "base_srgb": (242 / 255.0, 244 / 255.0, 241 / 255.0),
            "metal": 0.04,
            "smooth": 0.86,
            "coat_blender": 0.90,
        },
    ),
]


# ---------------------------------------------------------------------------
# Anti-Shimmer PBR Texture Atlas Generator
#   Clean padded UV bands (zero bleed, ZERO per-pixel noise!):
#     u = 0.00..0.44, v = 0.00..1.00 : Main Glossy Automotive Paint
#     u = 0.44..0.64, v = 0.00..1.00 : Painted 3D TIG Weld Beads (calm dime wave + subtle AO)
#     u = 0.64..0.76, v = 0.00..1.00 : Shadowed Cut-Through Wall (painted bevel recess inside "S")
#     u = 0.76..0.88, v = 0.00..1.00 : Dark Recessed Inner Steerer / Cavity / Gyro Hole Interior
#     u = 0.88..1.00, v = 0.00..0.50 : Dark Stainless M6 Seat Clamp Binder Bolt
#     u = 0.88..1.00, v = 0.50..1.00 : Raw CNC Machined Spanish BB Bearing Seat Lip
# ---------------------------------------------------------------------------
UV_PAINT = (0.06, 0.38, 0.08, 0.92)
UV_WELD = (0.47, 0.61, 0.08, 0.92)
UV_CUT_WALL = (0.67, 0.73, 0.12, 0.88)
UV_DARK_CAVITY = (0.79, 0.85, 0.12, 0.88)
UV_DARK_BOLT = (0.91, 0.97, 0.08, 0.42)
UV_RAW_METAL = (0.91, 0.97, 0.58, 0.92)


def load_font(size: int, serif: bool = True, bold: bool = True) -> ImageFont.FreeTypeFont:
    if serif:
        candidates = [
            r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
            r"C:\Windows\Fonts\timesbd.ttf" if bold else r"C:\Windows\Fonts\times.ttf",
            r"C:\Windows\Fonts\palab.ttf",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
        ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def uv_rect_to_px(S: int, u0: float, u1: float, v0: float, v1: float) -> Tuple[int, int, int, int]:
    x0 = int(round(u0 * S))
    x1 = int(round(u1 * S))
    y0 = int(round((1.0 - v1) * S))
    y1 = int(round((1.0 - v0) * S))
    return x0, y0, x1, y1


def height_to_normal_rgb(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def pack_mask(metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray) -> np.ndarray:
    h, w = metallic.shape
    detail = np.full((h, w), 0.5, dtype=np.float32)
    rgba = np.stack(
        [
            np.clip(metallic, 0.0, 1.0),
            np.clip(ao, 0.0, 1.0),
            detail,
            np.clip(smoothness, 0.0, 1.0),
        ],
        axis=-1,
    )
    return np.clip(rgba * 255.0, 0, 255).astype(np.uint8)


def generate_all_textures() -> None:
    S = 1024

    wx0, wy0, wx1, wy1 = uv_rect_to_px(S, 0.44, 0.64, 0.00, 1.00)
    cx0, cy0, cx1, cy1 = uv_rect_to_px(S, 0.64, 0.76, 0.00, 1.00)
    dx0, dy0, dx1, dy1 = uv_rect_to_px(S, 0.76, 0.88, 0.00, 1.00)
    bx0, by0, bx1, by1 = uv_rect_to_px(S, 0.88, 1.00, 0.00, 0.50)
    mx0, my0, mx1, my1 = uv_rect_to_px(S, 0.88, 1.00, 0.50, 1.00)

    # --- 1. Shared Calm Anti-Shimmer Normal Map (512x512 RGB) ---
    # ZERO per-pixel noise! Pure glass-smooth automotive clearcoat on paint,
    # calm low-frequency TIG stack-of-dimes wave on welds, subtle CNC lathe grooves on BB seat.
    h_map = np.full((S, S), 0.50, dtype=np.float32)

    wy_g, wx_g = np.mgrid[wy0:wy1, wx0:wx1].astype(np.float32)
    dimes = 0.5 + 0.5 * np.sin((wx_g - wx0) * 0.28 + np.sin((wy_g - wy0) * 0.035) * 1.0)
    edge_v = np.sin(np.clip((wy_g - wy0) / max(1.0, (wy1 - wy0 - 1)), 0.0, 1.0) * math.pi)
    h_map[wy0:wy1, wx0:wx1] = 0.50 + (dimes - 0.5) * 0.060 * (0.45 + 0.55 * edge_v)

    my_g, _ = np.mgrid[my0:my1, mx0:mx1].astype(np.float32)
    h_map[my0:my1, mx0:mx1] = 0.50 + np.sin(my_g * 0.40) * 0.014

    h_map = np.array(
        Image.fromarray(np.clip(h_map * 255.0, 0, 255).astype(np.uint8), mode="L").filter(
            ImageFilter.GaussianBlur(radius=1.2)
        ),
        dtype=np.float32,
    ) / 255.0
    nrm_rgb = height_to_normal_rgb(h_map, strength=2.0)
    Image.fromarray(nrm_rgb, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(
        TEX_DIR / "stoln_etrain_nrm.png"
    )

    # --- 2. Shared HDRP Mask Map (256x256 RGBA: R=Metallic, G=AO, B=Detail, A=Smoothness) ---
    # Calibrated for MG_Vehicle with MetallicRemap=[0, 0.96], SmoothnessRemap=[0.14, 0.78] (ZERO shimmer!)
    metal = np.full((S, S), 0.05, dtype=np.float32)
    ao = np.full((S, S), 0.99, dtype=np.float32)
    smooth = np.full((S, S), 0.98, dtype=np.float32)

    # Painted TIG weld beads: same gloss enamel with subtle AO in dime valleys
    metal[wy0:wy1, wx0:wx1] = 0.05
    smooth[wy0:wy1, wx0:wx1] = 0.92
    ao[wy0:wy1, wx0:wx1] = 0.85 + 0.10 * dimes

    # Shadowed recessed painted wall thickness inside "S" cutout (authentic ambient shadow -> zero glaring white streaks!)
    metal[cy0:cy1, cx0:cx1] = 0.08
    smooth[cy0:cy1, cx0:cx1] = 0.42
    ao[cy0:cy1, cx0:cx1] = 0.45

    # Pitch-dark recessed inner steerer tube & gyro-tab bores
    metal[dy0:dy1, dx0:dx1] = 0.10
    smooth[dy0:dy1, dx0:dx1] = 0.12
    ao[dy0:dy1, dx0:dx1] = 0.25

    # Dark stainless / black-oxide M6 seat clamp binder bolt
    metal[by0:by1, bx0:bx1] = 0.88
    smooth[by0:by1, bx0:bx1] = 0.78
    ao[by0:by1, bx0:bx1] = 0.94

    # Raw CNC machined Spanish BB inner bearing seat lip
    metal[my0:my1, mx0:mx1] = 0.96
    smooth[my0:my1, mx0:mx1] = 0.84
    ao[my0:my1, mx0:mx1] = 0.96

    Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(
        TEX_DIR / "stoln_etrain_mask.png"
    )

    # --- 3. 2 Colorway Albedo Maps (1024x1024 RGB, zero alpha -> DXT1 ~0.665 MB each) ---
    dark_cavity = np.array([12 / 255.0, 13 / 255.0, 15 / 255.0], dtype=np.float32)
    dark_bolt = np.array([54 / 255.0, 58 / 255.0, 65 / 255.0], dtype=np.float32)
    raw_steel = np.array([182 / 255.0, 188 / 255.0, 196 / 255.0], dtype=np.float32)

    for _, slug, cfg in COLORWAYS:
        base = np.array(cfg["base_srgb"], dtype=np.float32)
        alb = np.broadcast_to(base[None, None, :], (S, S, 3)).copy()

        # Subtle painted TIG weld crease depth (underneath gloss clearcoat)
        alb[wy0:wy1, wx0:wx1] = np.clip(
            base[None, None, :] * (0.935 + 0.065 * dimes[..., None]),
            0.02,
            0.98,
        )
        # Shadowed painted cut wall thickness (~32% luminance of paint so wall reads cleanly without glowing!)
        alb[cy0:cy1, cx0:cx1] = np.clip(base * 0.34, 0.04, 0.42)
        # Pitch-dark recessed steerer / gyro bore interior
        alb[dy0:dy1, dx0:dx1] = dark_cavity
        # Dark stainless M6 clamp binder bolt
        alb[by0:by1, bx0:bx1] = dark_bolt
        # Raw machined Spanish BB inner lip
        alb[my0:my1, mx0:mx1] = raw_steel * (0.96 + 0.04 * np.sin(my_g * 0.6)[..., None])

        Image.fromarray(np.clip(alb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
            TEX_DIR / f"stoln_etrain_{slug}_alb.png"
        )
    print("[StolnETrain] Generated 2 albedos (1024 RGB), calm normal (512 RGB), mask (256 RGBA)")


# ---------------------------------------------------------------------------
# Geometry Utilities: Hourglass Profile, True 3D Cutout Windows, Lofting & Welds
# ---------------------------------------------------------------------------
def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def ht_outer_radius(s: float) -> float:
    """Exact photo-matched hourglass integrated headtube outer radius profile (user_ref05 & user_ref06).

    s in [-HT_HALF, +HT_HALF] = [-0.0585, +0.0585]:
      - Top rim chamfer & flared upper bearing cup (~46.4 mm OD)
      - Gently waisted hourglass center barrel (~41.2 mm OD) housing the serif "S" cutout
      - Slightly bolder flared lower bearing cup (~48.8 mm OD) with crisp ~7 mm lower collar
    """
    r_waist = 0.0207 - 0.00025 * math.cos(min(1.0, abs(s) / 0.030) * math.pi * 0.5)
    # Upper flare (+0.030 -> +0.049) out to 0.0232 m (46.4 mm OD)
    if s > 0.029:
        k_up = _smoothstep(0.029, 0.0490, s)
        r = r_waist + (0.0232 - r_waist) * k_up
        if s > HT_HALF - 0.0016:
            k_ch = _smoothstep(HT_HALF - 0.0016, HT_HALF, s)
            r -= 0.0011 * k_ch
        return r
    # Lower flare (-0.025 -> -0.048) out to 0.0244 m (48.8 mm OD — matching user_ref06!)
    if s < -0.025:
        k_dn = _smoothstep(-0.025, -0.0475, s)
        r = r_waist + (0.0244 - r_waist) * k_dn
        if s < -HT_HALF + 0.0016:
            k_ch = _smoothstep(-HT_HALF + 0.0016, -HT_HALF, s)
            r -= 0.0011 * k_ch
        return r
    return r_waist


def smooth_closed_poly(pts: List[Tuple[float, float]], iters: int = 1) -> List[Tuple[float, float]]:
    cur = list(pts)
    for _ in range(iters):
        nxt = []
        n = len(cur)
        for i in range(n):
            p0 = cur[i]
            p1 = cur[(i + 1) % n]
            nxt.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            nxt.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        cur = nxt
    return cur


def resample_closed_poly(pts: List[Tuple[float, float]], min_dist: float = 0.00055) -> List[Tuple[float, float]]:
    """Remove overly dense points while preserving crisp serif curvature cleanly."""
    if len(pts) < 4:
        return pts
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= min_dist:
            out.append(p)
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < min_dist * 0.6:
        out.pop()
    return out


def offset_closed_poly_outward(pts: List[Tuple[float, float]], offset: float) -> List[Tuple[float, float]]:
    """Expand a CCW closed 2D polygon outward by `offset` (meters) along clamped miter normals."""
    if abs(offset) < 1e-7 or len(pts) < 4:
        return pts
    n = len(pts)
    out = []
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]
        e0 = Vector((p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]))
        e1 = Vector((p_next[0] - p_curr[0], p_next[1] - p_curr[1]))
        n0 = Vector((e0.y, -e0.x)).normalized() if e0.length > 1e-8 else Vector((0.0, 0.0))
        n1 = Vector((e1.y, -e1.x)).normalized() if e1.length > 1e-8 else Vector((0.0, 0.0))
        avg = n0 + n1
        if avg.length > 1e-6:
            avg.normalize()
            denom = max(0.65, avg.dot(n0))
            step = min(offset / denom, offset * 1.45)
            out.append((p_curr[0] + avg.x * step, p_curr[1] + avg.y * step))
        else:
            out.append(p_curr)
    return out


def extract_bold_serif_s_contour(
    target_h: float = 0.0398,
    width_scale: float = 0.96,
    center_s: float = 0.0005,
    weight_expand: float = 0.00028,
    font_path: str = r"C:\Windows\Fonts\times.ttf",
) -> List[Tuple[float, float]]:
    """Extract exact 1:1 vector outline of classic serif 'S' matching user_ref06!

    Uses Times New Roman classic proportions (exact top-right & bottom-left vertical serifs
    and open bowls matching user_ref06) with +0.28 mm medium-bold CNC stroke expansion and
    gentle painted corner rounding. Returns CCW closed 2D polygon [(u_arc, s), ...].
    """
    if not os.path.exists(font_path):
        font_path = r"C:\Windows\Fonts\georgiab.ttf"

    fdata = bpy.data.curves.new(name="_tmp_serif_s", type='FONT')
    fdata.body = "S"
    fdata.resolution_u = 8
    fdata.size = 1.0
    if os.path.exists(font_path):
        vfont = bpy.data.fonts.load(font_path, check_existing=True)
        fdata.font = vfont
    fobj = bpy.data.objects.new("_tmp_serif_s_obj", fdata)
    bpy.context.collection.objects.link(fobj)
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action='DESELECT')
    fobj.select_set(True)
    bpy.context.view_layer.objects.active = fobj
    bpy.ops.object.convert(target='CURVE')
    cobj = bpy.context.active_object

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = cobj.evaluated_get(depsgraph)
    tmp_mesh = bpy.data.meshes.new_from_object(eval_obj)

    tbm = bmesh.new()
    tbm.from_mesh(tmp_mesh)
    bmesh.ops.remove_doubles(tbm, verts=tbm.verts, dist=1e-5)

    boundary_edges = [e for e in tbm.edges if len(e.link_faces) <= 1]
    adj: Dict[int, List[int]] = {}
    vcoords: Dict[int, Tuple[float, float]] = {}
    for e in boundary_edges:
        v0, v1 = e.verts[0], e.verts[1]
        vcoords[v0.index] = (v0.co.x, v0.co.y)
        vcoords[v1.index] = (v1.co.x, v1.co.y)
        adj.setdefault(v0.index, []).append(v1.index)
        adj.setdefault(v1.index, []).append(v0.index)

    visited = set()
    best_loop: List[Tuple[float, float]] = []
    for start in list(adj.keys()):
        if start in visited:
            continue
        loop_ids = [start]
        visited.add(start)
        cur = start
        while True:
            nbrs = [n for n in adj.get(cur, []) if n not in visited]
            if not nbrs:
                break
            nxt = nbrs[0]
            loop_ids.append(nxt)
            visited.add(nxt)
            cur = nxt
        if len(loop_ids) > len(best_loop):
            best_loop = [vcoords[idx] for idx in loop_ids]

    tbm.free()
    bpy.data.meshes.remove(tmp_mesh)
    cdata_rem = cobj.data
    bpy.data.objects.remove(cobj, do_unlink=True)
    bpy.data.curves.remove(cdata_rem)

    if len(best_loop) < 12:
        raise RuntimeError(f"Failed to extract serif 'S' contour (got {len(best_loop)} pts)")

    xs = [p[0] for p in best_loop]
    ys = [p[1] for p in best_loop]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    raw_h = max(1e-6, max(ys) - min(ys))
    scale = target_h / raw_h

    pts = [((x - cx) * scale * width_scale, center_s + (y - cy) * scale) for (x, y) in best_loop]
    pts = resample_closed_poly(pts, min_dist=0.00065)

    # Ensure CCW orientation before outward stroke-weight expansion
    area2 = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area2 < 0:
        pts.reverse()

    if weight_expand > 0.0:
        pts = offset_closed_poly_outward(pts, weight_expand)
    # 1 gentle Chaikin pass for realistic CNC + automotive gloss-paint corner rounding
    pts = smooth_closed_poly(pts, iters=1)
    pts = resample_closed_poly(pts, min_dist=0.00065)

    print(
        f"[StolnETrain] Extracted serif 'S' vector contour ({Path(font_path).name}): {len(pts)} pts, "
        f"w={(max(p[0] for p in pts)-min(p[0] for p in pts))*1000:.1f}mm, "
        f"h={(max(p[1] for p in pts)-min(p[1] for p in pts))*1000:.1f}mm"
    )
    return pts


def make_circle_2d(cu: float, cs: float, radius: float, seg: int = 18) -> List[Tuple[float, float]]:
    return [
        (cu + radius * math.cos(2.0 * math.pi * i / seg), cs + radius * math.sin(2.0 * math.pi * i / seg))
        for i in range(seg)
    ]


def _frame_from_tangent(t: Vector, up_hint: Vector = Vector((0.0, 0.0, 1.0))) -> Tuple[Vector, Vector]:
    t_n = t.normalized()
    if abs(t_n.dot(up_hint)) > 0.96:
        up_hint = Vector((1.0, 0.0, 0.0))
    b1 = t_n.cross(up_hint).normalized()
    b2 = t_n.cross(b1).normalized()
    return b1, b2


def set_face_uv_rect(f, uv_layer, uv_rect: Tuple[float, float, float, float]) -> None:
    u0, u1, v0, v1 = uv_rect
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    for lp in f.loops:
        lp[uv_layer].uv = (um, vm)


def add_lofted_tube_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    points_lvl: List[Tuple[float, float, float]],
    radii: List[float],
    seg: int = 28,
    uv_rect: Tuple[float, float, float, float] = UV_PAINT,
    cap_start: bool = False,
    cap_end: bool = False,
    up_hint_lvl: Tuple[float, float, float] = (0.0, 1.0, 0.0),
) -> None:
    n = len(points_lvl)
    pts_b = [lvl2b(p) for p in points_lvl]
    uh_b = uvec(*lvl_dir_to_frame(up_hint_lvl)).normalized()

    cum_len = [0.0]
    for i in range(1, n):
        cum_len.append(cum_len[-1] + (pts_b[i] - pts_b[i - 1]).length)
    total_len = max(1e-6, cum_len[-1])

    rings = []
    tang0 = (pts_b[1] - pts_b[0]).normalized()
    b1, b2 = _frame_from_tangent(tang0, up_hint=uh_b)
    prev_t = tang0
    for i in range(n):
        if i == 0:
            tang = tang0
        elif i == n - 1:
            tang = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tang = (pts_b[i + 1] - pts_b[i - 1]).normalized()
        if i > 0:
            rot_q = prev_t.rotation_difference(tang)
            b1 = (rot_q @ b1).normalized()
            b2 = tang.cross(b1).normalized()
            b1 = b2.cross(tang).normalized()
            prev_t = tang
        r0 = radii[i]
        ring = []
        for s in range(seg):
            ang = (2.0 * math.pi * s) / seg
            ring.append(bm.verts.new(pts_b[i] + b1 * (math.cos(ang) * r0) + b2 * (math.sin(ang) * r0)))
        rings.append(ring)

    u0, u1, v0, v1 = uv_rect
    for i in range(n - 1):
        t0 = cum_len[i] / total_len
        t1 = cum_len[i + 1] / total_len
        lu0 = u0 + (u1 - u0) * t0
        lu1 = u0 + (u1 - u0) * t1
        for s in range(seg):
            sn = (s + 1) % seg
            lv0 = v0 + (v1 - v0) * (s / seg)
            lv1 = v0 + (v1 - v0) * ((s + 1) / seg)
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            f.loops[0][uv_layer].uv = (lu0, lv0)
            f.loops[1][uv_layer].uv = (lu0, lv1)
            f.loops[2][uv_layer].uv = (lu1, lv1)
            f.loops[3][uv_layer].uv = (lu1, lv0)

    if cap_start:
        f = bm.faces.new(list(reversed(rings[0])))
        f.smooth = False
        set_face_uv_rect(f, uv_layer, uv_rect)
    if cap_end:
        f = bm.faces.new(rings[-1])
        f.smooth = False
        set_face_uv_rect(f, uv_layer, uv_rect)


def add_revolved_shell_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    origin_lvl: Tuple[float, float, float],
    axis_lvl: Tuple[float, float, float],
    ref_front_lvl: Tuple[float, float, float],
    profile: List[Tuple[float, float, Tuple[float, float, float, float]]],
    seg: int = 36,
    closed_profile: bool = True,
) -> None:
    orig_b = lvl2b(origin_lvl)
    ax_b = uvec(*lvl_dir_to_frame(axis_lvl)).normalized()
    front_raw = uvec(*lvl_dir_to_frame(ref_front_lvl))
    front_b = (front_raw - ax_b * front_raw.dot(ax_b)).normalized()
    vleft_b = front_b.cross(ax_b).normalized()

    rings = []
    for s_val, rad, uv_rect in profile:
        ring = []
        for k in range(seg):
            theta = (2.0 * math.pi * k) / seg
            radial = (-front_b) * math.cos(theta) + vleft_b * math.sin(theta)
            ring.append(bm.verts.new(orig_b + ax_b * s_val + radial * rad))
        rings.append((ring, uv_rect))

    n_prof = len(rings)
    n_loops = n_prof if closed_profile else n_prof - 1
    for i in range(n_loops):
        inext = (i + 1) % n_prof
        rA, uvA = rings[i]
        rB, uvB = rings[inext]
        use_uv = uvA if uvA == uvB else (UV_RAW_METAL if UV_RAW_METAL in (uvA, uvB) else uvA)
        u0, u1, v0, v1 = use_uv
        for k in range(seg):
            kn = (k + 1) % seg
            c0 = k / seg
            c1 = (k + 1) / seg
            f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0 + (u1 - u0) * c0, v0)
            f.loops[1][uv_layer].uv = (u0 + (u1 - u0) * c1, v0)
            f.loops[2][uv_layer].uv = (u0 + (u1 - u0) * c1, v1)
            f.loops[3][uv_layer].uv = (u0 + (u1 - u0) * c0, v1)


def add_saddle_weld_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    child_pt_lvl: Tuple[float, float, float],
    child_dir_lvl: Tuple[float, float, float],
    child_r: float,
    parent_origin_lvl: Tuple[float, float, float],
    parent_axis_lvl: Tuple[float, float, float],
    parent_r: float,
    bead_r: float = 0.0019,
    maj_seg: int = 24,
    min_seg: int = 8,
) -> None:
    """True saddle-shaped 3D TIG weld bead projected cleanly onto the intersection of child & parent cylinders.

    Safely handles near-equal tube diameters (disc < 0 grazing rays project smoothly to the
    closest point on the parent cylinder so welds NEVER snap back or form crumpled wings!).
    """
    c0 = lvl2b(child_pt_lvl)
    ct = uvec(*lvl_dir_to_frame(child_dir_lvl)).normalized()
    p0 = lvl2b(parent_origin_lvl)
    pa = uvec(*lvl_dir_to_frame(parent_axis_lvl)).normalized()
    b1, b2 = _frame_from_tangent(ct)

    centers = []
    radials = []
    target_pr = parent_r + bead_r * 0.05
    for i in range(maj_seg):
        a = 2.0 * math.pi * i / maj_seg
        rad = b1 * math.cos(a) + b2 * math.sin(a)
        ray_o = c0 + rad * (child_r + bead_r * 0.08)
        rel = ray_o - p0
        rel_perp = rel - pa * rel.dot(pa)
        d_perp = ct - pa * ct.dot(pa)
        A = d_perp.dot(d_perp)
        B = 2.0 * rel_perp.dot(d_perp)
        C = rel_perp.dot(rel_perp) - target_pr * target_pr
        disc = B * B - 4.0 * A * C
        if A > 1e-8:
            if disc >= 0.0:
                s_hit = (-B + math.sqrt(disc)) / (2.0 * A)
            else:
                # Grazing tangent fallback: smooth closest approach along ray (ZERO discontinuity!)
                s_hit = -B / (2.0 * A)
        else:
            s_hit = 0.0
        pt = ray_o + ct * s_hit
        # Gently hug parent surface if grazing missed slightly
        rel_hit = pt - p0
        ax_comp = pa * rel_hit.dot(pa)
        perp_hit = rel_hit - ax_comp
        if perp_hit.length > target_pr * 1.02:
            pt = p0 + ax_comp + perp_hit.normalized() * (target_pr * 1.005)
        centers.append(pt)
        radials.append(rad)

    # 2 gentle circular laplacian passes guarantee a jewelry-smooth TIG bead curve with zero kinks
    smooth_centers = list(centers)
    for _ in range(2):
        smooth_centers = [
            smooth_centers[(i - 1) % maj_seg] * 0.22 + smooth_centers[i] * 0.56 + smooth_centers[(i + 1) % maj_seg] * 0.22
            for i in range(maj_seg)
        ]

    rings = []
    for i in range(maj_seg):
        p_prev = smooth_centers[(i - 1) % maj_seg]
        p_next = smooth_centers[(i + 1) % maj_seg]
        curve_t = (p_next - p_prev).normalized()
        n1 = radials[i]
        n1 = (n1 - curve_t * n1.dot(curve_t)).normalized()
        n2 = curve_t.cross(n1).normalized()
        ripple = 1.0 + 0.09 * math.sin(i * math.pi)
        ring = [
            bm.verts.new(
                smooth_centers[i]
                + n1 * (math.cos(2.0 * math.pi * j / min_seg) * bead_r * ripple)
                + n2 * (math.sin(2.0 * math.pi * j / min_seg) * bead_r * 1.12)
            )
            for j in range(min_seg)
        ]
        rings.append(ring)

    u0_w, u1_w, v0_w, v1_w = UV_WELD
    for i in range(maj_seg):
        inext = (i + 1) % maj_seg
        u0 = u0_w + (u1_w - u0_w) * (i / maj_seg)
        u1 = u0_w + (u1_w - u0_w) * ((i + 1) / maj_seg)
        for j in range(min_seg):
            jnext = (j + 1) % min_seg
            v0 = v0_w + (v1_w - v0_w) * (j / min_seg)
            v1 = v0_w + (v1_w - v0_w) * ((j + 1) / min_seg)
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)


def merge_2d_extruded_curve_into_bm(
    bm: bmesh.types.BMesh,
    uv_layer,
    splines_2d: List[List[Tuple[float, float]]],
    extrude_half: float,
    bevel_depth: float,
    res_u: int,
    transform_2d_to_lvl: Callable[[float, float, float], Tuple[float, float, float]],
    uv_rect: Tuple[float, float, float, float] = UV_PAINT,
    smooth_faces: bool = True,
) -> int:
    """Create a clean 3D extruded + beveled plate via Blender 2D Curve fill and merge into bm."""
    cdata = bpy.data.curves.new(name="_tmp_plate", type='CURVE')
    cdata.dimensions = '2D'
    cdata.fill_mode = 'BOTH'
    cdata.extrude = extrude_half
    cdata.bevel_depth = bevel_depth
    cdata.bevel_resolution = 1
    cdata.resolution_u = min(res_u, 4)

    for pts in splines_2d:
        sp = cdata.splines.new(type='POLY')
        sp.points.add(len(pts) - 1)
        for idx, (px, py) in enumerate(pts):
            sp.points[idx].co = (px, py, 0.0, 1.0)
        sp.use_cyclic_u = True

    cobj = bpy.data.objects.new("_tmp_plate_obj", cdata)
    bpy.context.collection.objects.link(cobj)
    bpy.context.view_layer.update()

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = cobj.evaluated_get(depsgraph)
    tmp_mesh = bpy.data.meshes.new_from_object(eval_obj)

    tmp_bm = bmesh.new()
    tmp_bm.from_mesh(tmp_mesh)
    bmesh.ops.remove_doubles(tmp_bm, verts=tmp_bm.verts, dist=0.00025)
    bmesh.ops.dissolve_degenerate(tmp_bm, dist=0.00020, edges=tmp_bm.edges)
    slivers = [f for f in tmp_bm.faces if f.calc_area() < 1e-7]
    if slivers:
        bmesh.ops.delete(tmp_bm, geom=slivers, context='FACES')
    tmp_bm.normal_update()

    xs = [v.co.x for v in tmp_bm.verts]
    ys = [v.co.y for v in tmp_bm.verts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    dx = max(1e-6, xmax - xmin)
    dy = max(1e-6, ymax - ymin)
    u0, u1, v0, v1 = uv_rect

    vmap = {}
    for v in tmp_bm.verts:
        p_lvl = transform_2d_to_lvl(v.co.x, v.co.y, v.co.z)
        vmap[v.index] = bm.verts.new(lvl2b(p_lvl))

    for f in tmp_bm.faces:
        try:
            nf = bm.faces.new([vmap[v.index] for v in f.verts])
            nf.smooth = False if abs(f.normal.z) > 0.85 else smooth_faces
            for lp, ov in zip(nf.loops, f.verts):
                lu = u0 + (u1 - u0) * ((ov.co.x - xmin) / dx)
                lv = v0 + (v1 - v0) * ((ov.co.y - ymin) / dy)
                lp[uv_layer].uv = (lu, lv)
        except ValueError:
            pass

    added = len(vmap)
    tmp_bm.free()
    bpy.data.meshes.remove(tmp_mesh)
    bpy.data.objects.remove(cobj, do_unlink=True)
    bpy.data.curves.remove(cdata)
    return added


# ---------------------------------------------------------------------------
# Hero Feature: Seamless Hourglass Headtube with TRUE 3D Cut-Through "S" & Side Gyro Holes!
# ---------------------------------------------------------------------------
def build_headtube_with_cutouts(bm: bmesh.types.BMesh, uv_layer) -> Dict[str, int]:
    """Build seamless 48-seg hourglass integrated headtube with:
      1. TRUE 3D cut-through classic serif "S" on front face (beveled painted lip + shadowed wall!)
      2. TRUE 3D cut-through vertical pairs of M4 gyro-tab holes on BOTH left & right sides (user_ref05!)
      3. Complete 360-deg dark recessed inner steerer-tube backdrop cylinder (ZERO gap, ZERO Z-fighting!)
      4. Hollow chamfered integrated Campy 45/45 bearing cups top & bottom.
    """
    orig_b = lvl2b(HT_CENTER_SRC)
    ax_b = uvec(*lvl_dir_to_frame(HT_DIR)).normalized()
    front_raw = uvec(*lvl_dir_to_frame((0.0, 0.0, 1.0)))
    front_b = (front_raw - ax_b * front_raw.dot(ax_b)).normalized()
    vleft_b = front_b.cross(ax_b).normalized()  # +X (bike right, viewer left from front)

    N_SEG = 48
    dtheta = (2.0 * math.pi) / N_SEG
    R_REF = 0.0207

    def ht_pt(theta: float, s_val: float, r_val: float) -> Vector:
        radial = (-front_b) * math.cos(theta) + vleft_b * math.sin(theta)
        return orig_b + ax_b * s_val + radial * r_val

    def ht_radial(theta: float) -> Vector:
        return (-front_b) * math.cos(theta) + vleft_b * math.sin(theta)

    def ht_tangent_u(theta: float) -> Vector:
        # Derivative of ht_radial(theta) w.r.t. theta -> unit vector in +u direction!
        return (front_b * math.sin(theta) + vleft_b * math.cos(theta)).normalized()

    # Axial rings for outer headtube surface (exact boundaries for all 3 cutout windows!)
    outer_s = [
        -0.0585, -0.0570, -0.0525, -0.0470, -0.0420, -0.0360, -0.0305,
        -0.0255,  # Window 1 ("S") bottom boundary (idx 7)
        -0.0190, -0.0125, -0.0060, +0.0005, +0.0070, +0.0135,
        +0.0185,  # Windows 2 & 3 (Gyro) bottom boundary (idx 14)
        +0.0255,  # Window 1 ("S") top boundary (idx 15)
        +0.0305, +0.0355,
        +0.0405,  # Windows 2 & 3 (Gyro) top boundary (idx 18)
        +0.0460, +0.0510, +0.0570, +0.0585,
    ]
    # Non-overlapping window specs: (k_start, k_end, s_idx_start, s_idx_end)
    #   Front "S" window: k=18..30 (theta = 135..225 deg, centered at 180 deg = dead front)
    #   Right side gyro window (+X): k=11..16 (theta = 82.5..120 deg, holes at 101 deg = slightly fwd of side!)
    #   Left side gyro window (-X):  k=32..37 (theta = 240..277.5 deg, holes at 259 deg = slightly fwd of side!)
    win_s = (18, 30, 7, 15)
    win_gyro_r = (11, 16, 14, 18)
    win_gyro_l = (32, 37, 14, 18)
    windows = [win_s, win_gyro_r, win_gyro_l]

    def in_any_window(k: int, si: int) -> bool:
        for ks, ke, s0, s1 in windows:
            if ks <= k < ke and s0 <= si < s1:
                return True
        return False

    # 1. Build outer headtube shell skipping window quads
    outer_rings = []
    for sv in outer_s:
        rv = ht_outer_radius(sv)
        ring = [bm.verts.new(ht_pt(k * dtheta, sv, rv)) for k in range(N_SEG)]
        outer_rings.append(ring)

    for si in range(len(outer_s) - 1):
        for k in range(N_SEG):
            if in_any_window(k, si):
                continue
            kn = (k + 1) % N_SEG
            f = bm.faces.new((outer_rings[si][k], outer_rings[si][kn], outer_rings[si + 1][kn], outer_rings[si + 1][k]))
            f.smooth = True
            f.normal_update()
            if f.normal.dot(ht_radial((k + 0.5) * dtheta)) < 0:
                f.normal_flip()
            set_face_uv_rect(f, uv_layer, UV_PAINT)

    # 2. Inner chamfered integrated Campy 45/45 headset bearing cups (top & bottom rims -> inner bore)
    cup_top_prof = [
        (+0.0585, ht_outer_radius(+0.0585), UV_PAINT),
        (+0.0585, 0.0209, UV_PAINT),
        (+0.0525, 0.0208, UV_DARK_CAVITY),
        (+0.0470, 0.0176, UV_DARK_CAVITY),
        (+0.0415, 0.0160, UV_DARK_CAVITY),
        (+0.0415, 0.0148, UV_DARK_CAVITY),
    ]
    cup_bot_prof = [
        (-0.0415, 0.0148, UV_DARK_CAVITY),
        (-0.0415, 0.0160, UV_DARK_CAVITY),
        (-0.0470, 0.0176, UV_DARK_CAVITY),
        (-0.0525, 0.0212, UV_DARK_CAVITY),
        (-0.0585, 0.0213, UV_PAINT),
        (-0.0585, ht_outer_radius(-0.0585), UV_PAINT),
    ]
    for prof, join_outer_ring, join_at_start in [(cup_top_prof, outer_rings[-1], True), (cup_bot_prof, outer_rings[0], False)]:
        c_rings = []
        for idx_p, (sv, rv, uv_r) in enumerate(prof):
            if join_at_start and idx_p == 0:
                c_rings.append((join_outer_ring, uv_r))
            elif (not join_at_start) and idx_p == len(prof) - 1:
                c_rings.append((join_outer_ring, uv_r))
            else:
                c_rings.append(([bm.verts.new(ht_pt(k * dtheta, sv, rv)) for k in range(N_SEG)], uv_r))
        for ci in range(len(c_rings) - 1):
            rA, uvA = c_rings[ci]
            rB, uvB = c_rings[ci + 1]
            use_uv = uvB if (uvA != uvB and uvB == UV_DARK_CAVITY) else uvA
            sv_a, rv_a, _ = prof[ci]
            sv_b, rv_b, _ = prof[ci + 1]
            for k in range(N_SEG):
                kn = (k + 1) % N_SEG
                f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
                f.smooth = True
                f.normal_update()
                # Explicitly verify normals point outward on top/bottom rim & inward into inner headset cup bore!
                mid_rad = ht_radial((k + 0.5) * dtheta)
                if abs(sv_a - sv_b) < 1e-4:
                    want = ax_b if sv_a > 0 else -ax_b
                else:
                    want = -mid_rad  # inner bearing cup wall faces INWARD toward steering axis
                if f.normal.dot(want) < 0:
                    f.normal_flip()
                set_face_uv_rect(f, uv_layer, use_uv)

    # 3. Complete 360-deg dark recessed inner steerer-tube backdrop cylinder!
    #    r = 0.0148 m (~5.9 mm behind outer wall, ~3.3 mm behind inner cutout wall -> ZERO Z-fighting!)
    N_LINER = 40
    dth_l = (2.0 * math.pi) / N_LINER
    st_liner_s = [-0.0425, 0.0, +0.0425]
    liner_rings = [[bm.verts.new(ht_pt(k * dth_l, sv, 0.0148)) for k in range(N_LINER)] for sv in st_liner_s]
    for si in range(len(liner_rings) - 1):
        for k in range(N_LINER):
            kn = (k + 1) % N_LINER
            f = bm.faces.new((liner_rings[si][k], liner_rings[si][kn], liner_rings[si + 1][kn], liner_rings[si + 1][k]))
            f.smooth = True
            f.normal_update()
            # Outward radial normal so it faces cleanly out through the "S" & gyro holes!
            if f.normal.dot(ht_radial((k + 0.5) * dth_l)) < 0:
                f.normal_flip()
            set_face_uv_rect(f, uv_layer, UV_DARK_CAVITY)

    # 4. Helper: True 3D cut-through curved window panel with VERIFIED cavity-facing wall normals!
    def add_cutout_window(
        ks: int,
        ke: int,
        si0: int,
        si1: int,
        hole_splines_u_s: List[List[Tuple[float, float]]],
        bevel_in: float = 0.00016,
        bevel_drop: float = 0.00045,
        mid_depth: float = 0.00195,
        deep_depth: float = 0.00290,
        uv_lip: Tuple[float, float, float, float] = UV_PAINT,
        uv_mid: Tuple[float, float, float, float] = UV_CUT_WALL,
        uv_deep: Tuple[float, float, float, float] = UV_DARK_CAVITY,
    ) -> int:
        theta_mid = 0.5 * (ks + ke) * dtheta
        u_vals = [(k * dtheta - theta_mid) * R_REF for k in range(ks, ke + 1)]
        s_vals = [outer_s[si] for si in range(si0, si1 + 1)]
        u_min, u_max = u_vals[0], u_vals[-1]
        s_min, s_max = s_vals[0], s_vals[-1]

        rect_pts: List[Tuple[float, float]] = []
        for u in u_vals[:-1]:
            rect_pts.append((u, s_min))
        for sv in s_vals[:-1]:
            rect_pts.append((u_max, sv))
        for u in reversed(u_vals[1:]):
            rect_pts.append((u, s_max))
        for sv in reversed(s_vals[1:]):
            rect_pts.append((u_min, sv))

        cdata = bpy.data.curves.new(name="_tmp_ht_win", type='CURVE')
        cdata.dimensions = '2D'
        cdata.fill_mode = 'BOTH'
        cdata.extrude = 0.0
        cdata.bevel_depth = 0.0
        cdata.resolution_u = 1

        for poly in [rect_pts] + hole_splines_u_s:
            sp = cdata.splines.new(type='POLY')
            sp.points.add(len(poly) - 1)
            for idx, (pu, ps) in enumerate(poly):
                sp.points[idx].co = (pu, ps, 0.0, 1.0)
            sp.use_cyclic_u = True

        cobj = bpy.data.objects.new("_tmp_ht_win_obj", cdata)
        bpy.context.collection.objects.link(cobj)
        bpy.context.view_layer.update()

        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = cobj.evaluated_get(depsgraph)
        tmp_mesh = bpy.data.meshes.new_from_object(eval_obj)

        tbm = bmesh.new()
        tbm.from_mesh(tmp_mesh)
        bmesh.ops.remove_doubles(tbm, verts=tbm.verts, dist=1e-5)

        for u_cut in u_vals[1:-1]:
            geom = list(tbm.verts) + list(tbm.edges) + list(tbm.faces)
            bmesh.ops.bisect_plane(tbm, geom=geom, plane_co=(u_cut, 0.0, 0.0), plane_no=(1.0, 0.0, 0.0))
        for s_cut in s_vals[1:-1]:
            geom = list(tbm.verts) + list(tbm.edges) + list(tbm.faces)
            bmesh.ops.bisect_plane(tbm, geom=geom, plane_co=(0.0, s_cut, 0.0), plane_no=(0.0, 1.0, 0.0))

        bmesh.ops.remove_doubles(tbm, verts=tbm.verts, dist=5e-5)
        bmesh.ops.dissolve_degenerate(tbm, dist=4e-5, edges=tbm.edges)
        tbm.verts.ensure_lookup_table()
        tbm.edges.ensure_lookup_table()
        tbm.faces.ensure_lookup_table()

        eps_b = 1.5e-4
        def on_outer_rect(e) -> bool:
            v0, v1 = e.verts[0].co, e.verts[1].co
            if abs(v0.x - u_min) < eps_b and abs(v1.x - u_min) < eps_b:
                return True
            if abs(v0.x - u_max) < eps_b and abs(v1.x - u_max) < eps_b:
                return True
            if abs(v0.y - s_min) < eps_b and abs(v1.y - s_min) < eps_b:
                return True
            if abs(v0.y - s_max) < eps_b and abs(v1.y - s_max) < eps_b:
                return True
            return False

        # Find exact inner hole boundary edges & inward 2D normals pointing INTO each hole cavity!
        hole_edges = [e for e in tbm.edges if len(e.link_faces) == 1 and not on_outer_rect(e)]
        v_in_dir: Dict[int, Vector] = {}
        hole_edge_info: List[Tuple[int, int, Vector]] = []
        for e in hole_edges:
            f = e.link_faces[0]
            f_verts = list(f.verts)
            n_fv = len(f_verts)
            a, b = e.verts[0], e.verts[1]
            f.normal_update()
            va, vb = a, b
            for idx_v in range(n_fv):
                if f_verts[idx_v] == a and f_verts[(idx_v + 1) % n_fv] == b:
                    va, vb = a, b
                    break
                if f_verts[idx_v] == b and f_verts[(idx_v + 1) % n_fv] == a:
                    va, vb = b, a
                    break
            if f.normal.z < 0:
                va, vb = vb, va
            du = vb.co.x - va.co.x
            ds = vb.co.y - va.co.y
            ln = math.hypot(du, ds)
            if ln > 1e-8:
                # For CCW solid face (+Z normal), solid is to the LEFT (-ds, du), hole cavity is to the RIGHT (+ds, -du)!
                n_in = Vector((ds / ln, -du / ln, 0.0))
                hole_edge_info.append((va.index, vb.index, n_in))
                v_in_dir[va.index] = v_in_dir.get(va.index, Vector((0.0, 0.0, 0.0))) + n_in
                v_in_dir[vb.index] = v_in_dir.get(vb.index, Vector((0.0, 0.0, 0.0))) + n_in

        # Map outer sheet vertices onto exact curved hourglass headtube surface
        vmap_outer: Dict[int, bmesh.types.BMVert] = {}
        for v in tbm.verts:
            th = theta_mid + v.co.x / R_REF
            sv = v.co.y
            rv = ht_outer_radius(sv)
            vmap_outer[v.index] = bm.verts.new(ht_pt(th, sv, rv))

        for f in tbm.faces:
            if f.calc_area() < 1e-9:
                continue
            try:
                f.normal_update()
                fvs = list(f.verts) if f.normal.z >= 0 else list(reversed(f.verts))
                nf = bm.faces.new([vmap_outer[v.index] for v in fvs])
                nf.smooth = True
                cu = sum(v.co.x for v in fvs) / len(fvs)
                nf.normal_update()
                if nf.normal.dot(ht_radial(theta_mid + cu / R_REF)) < 0:
                    nf.normal_flip()
                set_face_uv_rect(nf, uv_layer, UV_PAINT)
            except ValueError:
                pass

        # Extrude inner hole walls radially inward in 3 rings:
        #   r0 (outer) -> r1 (0.45 mm painted bevel lip) -> r2 (1.95 mm shadowed painted wall) -> r3 (2.90 mm dark inner)
        vmap_r1: Dict[int, bmesh.types.BMVert] = {}
        vmap_r2: Dict[int, bmesh.types.BMVert] = {}
        vmap_r3: Dict[int, bmesh.types.BMVert] = {}
        for vid, ndir in v_in_dir.items():
            v = tbm.verts[vid]
            n_u = ndir.normalized() if ndir.length > 1e-7 else Vector((0.0, 0.0, 0.0))
            u_bev = v.co.x + n_u.x * bevel_in
            s_bev = v.co.y + n_u.y * bevel_in
            th_b = theta_mid + u_bev / R_REF
            rv_b = ht_outer_radius(s_bev)
            vmap_r1[vid] = bm.verts.new(ht_pt(th_b, s_bev, rv_b - bevel_drop))
            vmap_r2[vid] = bm.verts.new(ht_pt(th_b, s_bev, rv_b - mid_depth))
            vmap_r3[vid] = bm.verts.new(ht_pt(th_b, s_bev, rv_b - deep_depth))

        # Stitch wall quads and EXPLICITLY VERIFY normal points INTO the hole cavity (ZERO inverted walls!)
        for va_id, vb_id, n_in_2d in hole_edge_info:
            va_co = tbm.verts[va_id].co
            vb_co = tbm.verts[vb_id].co
            th_m = theta_mid + 0.5 * (va_co.x + vb_co.x) / R_REF
            # Desired 3D normal points INTO the hole cavity: n_in.x * e_u + n_in.y * ax_b
            desired_n = (ht_tangent_u(th_m) * n_in_2d.x + ax_b * n_in_2d.y).normalized()
            ring_pairs = [
                (vmap_outer, vmap_r1, True, uv_lip),
                (vmap_r1, vmap_r2, False, uv_mid),
                (vmap_r2, vmap_r3, False, uv_deep),
            ]
            for r_top, r_bot, is_smooth, uv_r in ring_pairs:
                try:
                    # Order (r_top[vb], r_top[va], r_bot[va], r_bot[vb]) naturally faces INTO hole cavity!
                    nf = bm.faces.new((r_top[vb_id], r_top[va_id], r_bot[va_id], r_bot[vb_id]))
                    nf.smooth = is_smooth
                    nf.normal_update()
                    if nf.normal.dot(desired_n) < 0.0:
                        nf.normal_flip()
                    set_face_uv_rect(nf, uv_layer, uv_r)
                except ValueError:
                    pass

        n_added = len(vmap_outer) + len(vmap_r1) * 3
        tbm.free()
        bpy.data.meshes.remove(tmp_mesh)
        bpy.data.objects.remove(cobj, do_unlink=True)
        bpy.data.curves.remove(cdata)
        return n_added

    # Build Window 1: Front Classic Serif "S" Cut-Through (1:1 photo match to user_ref06!)
    s_contour = extract_bold_serif_s_contour(
        target_h=0.0398,
        width_scale=0.96,
        center_s=0.0005,
        weight_expand=0.00028,
        font_path=r"C:\Windows\Fonts\times.ttf",
    )
    v_s = add_cutout_window(
        *win_s,
        hole_splines_u_s=[s_contour],
        bevel_in=0.00015,
        bevel_drop=0.00045,
        mid_depth=0.00190,
        deep_depth=0.00290,
        uv_lip=UV_PAINT,
        uv_mid=UV_CUT_WALL,
        uv_deep=UV_DARK_CAVITY,
    )

    # Build Windows 2 & 3: TWO VERTICAL GYRO-TAB HOLES ON LEFT & RIGHT SIDES (1:1 match to user_ref05 & user_ref06!)
    #   Height along HT: lower hole s = +0.0250 m, upper hole s = +0.0328 m (7.8 mm spacing!)
    #   Angular offset: theta = 101 deg (right) & 259 deg (left) -> clearly visible in BOTH side & front-3/4 views!
    gyro_r_mid = 0.5 * (win_gyro_r[0] + win_gyro_r[1]) * dtheta
    gyro_l_mid = 0.5 * (win_gyro_l[0] + win_gyro_l[1]) * dtheta
    u_gyro_r = (math.radians(101.0) - gyro_r_mid) * R_REF
    u_gyro_l = (math.radians(259.0) - gyro_l_mid) * R_REF
    gyro_holes_r = [
        make_circle_2d(u_gyro_r, 0.0250, 0.00185, seg=16),
        make_circle_2d(u_gyro_r, 0.0328, 0.00185, seg=16),
    ]
    gyro_holes_l = [
        make_circle_2d(u_gyro_l, 0.0250, 0.00185, seg=16),
        make_circle_2d(u_gyro_l, 0.0328, 0.00185, seg=16),
    ]
    v_gr = add_cutout_window(
        *win_gyro_r,
        hole_splines_u_s=gyro_holes_r,
        bevel_in=0.00009,
        bevel_drop=0.00025,
        mid_depth=0.00180,
        deep_depth=0.00280,
        uv_lip=UV_CUT_WALL,
        uv_mid=UV_DARK_CAVITY,
        uv_deep=UV_DARK_CAVITY,
    )
    v_gl = add_cutout_window(
        *win_gyro_l,
        hole_splines_u_s=gyro_holes_l,
        bevel_in=0.00009,
        bevel_drop=0.00025,
        mid_depth=0.00180,
        deep_depth=0.00280,
        uv_lip=UV_CUT_WALL,
        uv_mid=UV_DARK_CAVITY,
        uv_deep=UV_DARK_CAVITY,
    )
    return {"s_win_verts": v_s, "gyro_r_verts": v_gr, "gyro_l_verts": v_gl}


# ---------------------------------------------------------------------------
# Sculpted External Wrap-Around Gusset Builder (TT top & DT underside — user_ref05!)
# ---------------------------------------------------------------------------
def add_wrap_gusset_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    ht_junction_lvl: Tuple[float, float, float],
    away_dir_lvl: Tuple[float, float, float],
    tube_r: float,
    gus_len: float,
    span_deg: float,
    proud_max: float,
    ht_flare: float,
    on_top: bool,
) -> None:
    """Crisp stamped external wrap-around chromoly gusset welded seamlessly onto TT top or DT bottom."""
    n_u = 14
    n_a = 17
    t_dir = uvec(*lvl_dir_to_frame(away_dir_lvl)).normalized()
    uh_b = uvec(*lvl_dir_to_frame((0.0, 1.0, 0.0))).normalized()
    up_perp = (uh_b - t_dir * uh_b.dot(t_dir)).normalized()
    side_axis = t_dir.cross(up_perp).normalized()
    center_dir = up_perp if on_top else -up_perp

    start_b = lvl2b(ht_junction_lvl) + t_dir * 0.015
    outer_rows = []
    inner_rows = []
    for i in range(n_u):
        t = i / (n_u - 1)
        # Stamped trapezoidal/teardrop wrap-around silhouette matching user_ref05!
        span_rad = math.radians(span_deg) * math.pow(max(0.03, 1.0 - 0.92 * (t ** 2.2)), 0.52)
        proud = proud_max * (1.0 - 0.42 * (t ** 1.6)) + 0.0006
        flare = ht_flare * math.pow(max(0.0, 1.0 - t / 0.36), 2.0)
        p_c = start_b + t_dir * (t * gus_len)
        row_o = []
        row_i = []
        for j in range(n_a):
            s = (j / (n_a - 1)) * 2.0 - 1.0
            ang = s * span_rad
            edge_k = math.cos(s * math.pi * 0.5) ** 0.22
            r_o = tube_r + proud * edge_k + flare * (0.4 + 0.6 * math.cos(ang))
            r_i = tube_r - 0.0008
            radial = center_dir * math.cos(ang) + side_axis * math.sin(ang)
            row_o.append(bm.verts.new(p_c + radial * r_o))
            row_i.append(bm.verts.new(p_c + radial * r_i))
        outer_rows.append(row_o)
        inner_rows.append(row_i)

    for i in range(n_u - 1):
        for j in range(n_a - 1):
            f = bm.faces.new((outer_rows[i][j], outer_rows[i][j + 1], outer_rows[i + 1][j + 1], outer_rows[i + 1][j]))
            f.smooth = True
            f.normal_update()
            if f.normal.dot(center_dir) < -0.2:
                f.normal_flip()
            set_face_uv_rect(f, uv_layer, UV_PAINT)

    # Crisp beveled weld seam around perimeter sides & scalloped trailing edge
    for i in range(n_u - 1):
        for fverts, side_sign in [
            ((inner_rows[i][0], outer_rows[i][0], outer_rows[i + 1][0], inner_rows[i + 1][0]), -1.0),
            ((outer_rows[i][-1], inner_rows[i][-1], inner_rows[i + 1][-1], outer_rows[i + 1][-1]), +1.0),
        ]:
            f = bm.faces.new(fverts)
            f.smooth = False
            f.normal_update()
            if f.normal.dot(side_axis * side_sign) < 0:
                f.normal_flip()
            set_face_uv_rect(f, uv_layer, UV_WELD)
    for j in range(n_a - 1):
        f = bm.faces.new((outer_rows[-1][j], outer_rows[-1][j + 1], inner_rows[-1][j + 1], inner_rows[-1][j]))
        f.smooth = False
        f.normal_update()
        if f.normal.dot(t_dir) < 0:
            f.normal_flip()
        set_face_uv_rect(f, uv_layer, UV_WELD)


# ---------------------------------------------------------------------------
# Hollow Tubular Brake-Cable Guide Builder (3 under Top Tube — user_ref06..08!)
# ---------------------------------------------------------------------------
def add_tubular_cable_guide_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    center_lvl: Tuple[float, float, float],
    tt_dir_lvl: Tuple[float, float, float],
    tt_down_lvl: Tuple[float, float, float],
    length: float,
    r_outer: float,
    r_inner: float,
    neck_h: float,
    seg: int = 20,
) -> None:
    """True hollow thick-walled tubular brake-cable guide + contoured welded neck under Top Tube."""
    c_b = lvl2b(center_lvl)
    ax_b = uvec(*lvl_dir_to_frame(tt_dir_lvl)).normalized()
    dn_b = uvec(*lvl_dir_to_frame(tt_down_lvl)).normalized()
    side_b = ax_b.cross(dn_b).normalized()

    hl = length * 0.5
    prof = [
        (-hl, r_outer - 0.00045, UV_PAINT),
        (-hl + 0.00055, r_outer, UV_PAINT),
        (+hl - 0.00055, r_outer, UV_PAINT),
        (+hl, r_outer - 0.00045, UV_PAINT),
        (+hl, r_inner + 0.00025, UV_DARK_CAVITY),
        (+hl - 0.00045, r_inner, UV_DARK_CAVITY),
        (-hl + 0.00045, r_inner, UV_DARK_CAVITY),
        (-hl, r_inner + 0.00025, UV_DARK_CAVITY),
    ]
    rings = []
    for s_val, rad, uvr in prof:
        ring = []
        for k in range(seg):
            ang = (2.0 * math.pi * k) / seg
            radial = dn_b * math.cos(ang) + side_b * math.sin(ang)
            ring.append(bm.verts.new(c_b + ax_b * s_val + radial * rad))
        rings.append((ring, uvr))

    np_len = len(rings)
    for i in range(np_len):
        inext = (i + 1) % np_len
        rA, uvA = rings[i]
        rB, uvB = rings[inext]
        use_uv = UV_DARK_CAVITY if (uvA == UV_DARK_CAVITY and uvB == UV_DARK_CAVITY) else UV_PAINT
        for k in range(seg):
            kn = (k + 1) % seg
            f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
            f.smooth = True
            set_face_uv_rect(f, uv_layer, use_uv)

    # Snug welded mounting neck tab bridging barrel cleanly into top tube underside
    n0_b = lvl2b((
        center_lvl[0] - tt_down_lvl[0] * (r_outer * 0.65),
        center_lvl[1] - tt_down_lvl[1] * (r_outer * 0.65),
        center_lvl[2] - tt_down_lvl[2] * (r_outer * 0.65),
    ))
    n1_b = lvl2b((
        center_lvl[0] - tt_down_lvl[0] * (r_outer + neck_h + 0.0032),
        center_lvl[1] - tt_down_lvl[1] * (r_outer + neck_h + 0.0032),
        center_lvl[2] - tt_down_lvl[2] * (r_outer + neck_h + 0.0032),
    ))
    nr0, nr1 = [], []
    for k in range(14):
        ang = (2.0 * math.pi * k) / 14
        off0 = ax_b * (math.cos(ang) * hl * 0.78) + side_b * (math.sin(ang) * 0.0022)
        off1 = ax_b * (math.cos(ang) * hl * 0.90) + side_b * (math.sin(ang) * 0.0028)
        nr0.append(bm.verts.new(n0_b + off0))
        nr1.append(bm.verts.new(n1_b + off1))
    for k in range(14):
        kn = (k + 1) % 14
        f = bm.faces.new((nr0[k], nr0[kn], nr1[kn], nr1[k]))
        f.smooth = True
        set_face_uv_rect(f, uv_layer, UV_PAINT)


# ---------------------------------------------------------------------------
# AAA Welded 990 U-Brake Mount Boss Builder (Strictly UNDERNEATH Seatstays!)
# ---------------------------------------------------------------------------
def add_ubrake_boss_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    ss_pt_lvl: Tuple[float, float, float],
    ss_tang_lvl: Tuple[float, float, float],
    boss_dir_lvl: Tuple[float, float, float],
    r_ss: float,
    seg: int = 24,
) -> Dict[str, Tuple[float, float, float]]:
    """Build a saddle-coped welded 990 U-brake pivot boss on the UNDERSIDE of a seatstay.

    Details (24-seg circular geometry with explicitly verified outward/inward HDRP normals):
      - Saddle-coped TIG weld fillet hugging the curved underside of the seatstay (UV_WELD)
      - Stepped cylindrical base / spring-cap collar (10.4 mm OD) + chamfered step shoulder
      - Authentic 8.0 mm OD cylindrical U-brake pivot barrel + chamfered tip rim (UV_PAINT)
      - Recessed dark M6 threaded center bore cavity (4.8 mm ID, 5.2 mm deep; UV_CUT_WALL / UV_DARK_CAVITY)
    """
    bp_v = Vector(ss_pt_lvl)
    t_v = Vector(ss_tang_lvl).normalized()
    d_v = Vector(boss_dir_lvl).normalized()
    # Hard guardrail: U-brake bosses MUST sit strictly underneath the seatstays (-Y downward, +Z forward)!
    if d_v.y >= -0.45 or d_v.z <= 0.35:
        raise ValueError(f"U-brake boss_dir must face downward/forward under seatstay, got {d_v}")
    # Ensure exact orthogonality to seatstay tangent
    d_v = (d_v - t_v * d_v.dot(t_v)).normalized()
    u_along = t_v
    u_side = d_v.cross(u_along).normalized()

    # Profile: (s_from_stay_surface, radius, saddle_blend, is_weld_ripple)
    #   9 continuous 24-seg rings: embedded base -> saddle TIG weld fillet -> 10.4 mm base collar ->
    #   40.6-deg chamfered shoulder -> 8.0 mm pivot barrel -> 38-deg chamfered tip -> flat rim -> recessed M6 bore.
    #   Continuous UVs within each atlas zone + smooth shading keep Unity imported verts comfortably <= 18,000!
    prof = [
        (-0.0018, 0.0056, 1.00, False),  # 0: embedded inside seatstay wall
        (+0.0005, 0.0061, 1.00, True),   # 1: proud saddle-conforming TIG weld fillet crown
        (+0.0020, 0.0054, 0.55, False),  # 2: weld fillet transition into base collar
        (+0.0038, 0.0052, 0.00, False),  # 3: 10.4 mm OD spring-cap base collar top
        (+0.0052, 0.0040, 0.00, False),  # 4: 40.6-deg chamfered shoulder -> 8.0 mm OD pivot barrel root
        (+0.0146, 0.0040, 0.00, False),  # 5: 8.0 mm OD U-brake pivot barrel end
        (+0.0155, 0.0033, 0.00, False),  # 6: 38-deg chamfered tip outer rim (15.5 mm proud)
        (+0.0155, 0.0023, 0.00, False),  # 7: flat tip inner lip -> M6 bore mouth (4.6 mm ID)
        (+0.0100, 0.0021, 0.00, False),  # 8: deep recessed M6 threaded bore bottom (5.5 mm deep)
    ]

    d_b = uvec(*lvl_dir_to_frame((d_v.x, d_v.y, d_v.z))).normalized()
    ua_b = uvec(*lvl_dir_to_frame((u_along.x, u_along.y, u_along.z))).normalized()
    us_b = uvec(*lvl_dir_to_frame((u_side.x, u_side.y, u_side.z))).normalized()

    rings = []
    for s_off, rad, s_blend, weld_rip in prof:
        ring = []
        for k in range(seg):
            th = (2.0 * math.pi * k) / seg
            r_k = rad * (1.0 + 0.025 * math.sin(k * math.pi)) if weld_rip else rad
            w_side = r_k * math.sin(th)
            w_along = r_k * math.cos(th)
            h_cyl = math.sqrt(max(0.0, r_ss * r_ss - min(abs(w_side), 0.96 * r_ss) ** 2))
            h = r_ss * (1.0 - s_blend) + h_cyl * s_blend + s_off
            p_lvl = bp_v + d_v * h + u_along * w_along + u_side * w_side
            ring.append(bm.verts.new(lvl2b((p_lvl.x, p_lvl.y, p_lvl.z))))
        rings.append(ring)

    # Band metadata for each ring pair i -> i+1: (uv_rect, normal_mode, v_range_or_None)
    #   UV_WELD uses continuous v across bands 0->1->2 (0.0 -> 0.5 -> 1.0) so weld rings share vertices.
    #   Uniform bands (UV_PAINT, UV_DARK_CAVITY) use constant rect midpoint so zero unnecessary UV seam splits!
    band_specs = [
        (UV_WELD,        'out', (0.0, 0.5)),  # 0->1: embedded -> TIG weld fillet
        (UV_WELD,        'out', (0.5, 1.0)),  # 1->2: TIG weld fillet -> base collar
        (UV_PAINT,       'out', None),        # 2->3: cylindrical 10.4 mm base collar
        (UV_PAINT,       'out', None),        # 3->4: 40.6-deg chamfered shoulder -> 8.0 mm barrel
        (UV_PAINT,       'out', None),        # 4->5: smooth 8.0 mm OD pivot barrel
        (UV_PAINT,       'out', None),        # 5->6: 38-deg chamfered tip outer rim
        (UV_PAINT,       'tip', None),        # 6->7: flat tip annulus rim
        (UV_DARK_CAVITY, 'in',  None),        # 7->8: dark recessed M6 threaded bore wall
    ]

    for i, (uv_r, nmode, v_rng) in enumerate(band_specs):
        rA = rings[i]
        rB = rings[i + 1]
        u0, u1, v0, v1 = uv_r
        for k in range(seg):
            kn = (k + 1) % seg
            th_mid = (2.0 * math.pi * (k + 0.5)) / seg
            rad_mid_b = (ua_b * math.cos(th_mid) + us_b * math.sin(th_mid)).normalized()
            f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
            f.smooth = True
            f.normal_update()
            if nmode == 'out':
                want = rad_mid_b
            elif nmode == 'tip':
                want = d_b
            else:
                want = -rad_mid_b
            if f.normal.dot(want) < 0.0:
                f.normal_flip()
            if v_rng is not None:
                c0 = k / seg
                c1 = (k + 1) / seg
                lv0 = v0 + (v1 - v0) * v_rng[0]
                lv1 = v0 + (v1 - v0) * v_rng[1]
                uv_by_v = {
                    rA[k]:  (u0 + (u1 - u0) * c0, lv0),
                    rA[kn]: (u0 + (u1 - u0) * c1, lv0),
                    rB[kn]: (u0 + (u1 - u0) * c1, lv1),
                    rB[k]:  (u0 + (u1 - u0) * c0, lv1),
                }
                for lp in f.loops:
                    lp[uv_layer].uv = uv_by_v[lp.vert]
            else:
                set_face_uv_rect(f, uv_layer, uv_r)

    # Recessed dark M6 bore bottom cap (normal points along +boss_dir out of the bore)
    f_cap = bm.faces.new(rings[-1])
    f_cap.smooth = False
    f_cap.normal_update()
    if f_cap.normal.dot(d_b) < 0.0:
        f_cap.normal_flip()
    set_face_uv_rect(f_cap, uv_layer, UV_DARK_CAVITY)

    root_surf = bp_v + d_v * r_ss
    tip_center = root_surf + d_v * 0.0155
    return {
        "boss_dir": (d_v.x, d_v.y, d_v.z),
        "root_surf": (root_surf.x, root_surf.y, root_surf.z),
        "tip_center": (tip_center.x, tip_center.y, tip_center.z),
    }


# ---------------------------------------------------------------------------
# Full Stoln E-Train 20.75" Frame Mesh Builder
# ---------------------------------------------------------------------------
def build_stoln_etrain_frame(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # =========================================================================
    # 1. HOURGLASS INTEGRATED HEADTUBE + TRUE 3D CUT-THROUGH "S" + 2x2 SIDE GYRO HOLES
    # =========================================================================
    ht_stats = build_headtube_with_cutouts(bm, uv)

    # =========================================================================
    # 2. EXTERNALLY-MACHINED SPANISH BB SHELL (73.0 mm wide, 44.6 mm collars, 42.2 mm waist)
    # =========================================================================
    bb_profile = [
        (-0.0365, 0.0212, UV_PAINT),
        (-0.0352, 0.0223, UV_PAINT),
        (-0.0245, 0.0223, UV_PAINT),
        (-0.0215, 0.0214, UV_PAINT),
        (-0.0185, 0.0211, UV_PAINT),
        (+0.0185, 0.0211, UV_PAINT),
        (+0.0215, 0.0214, UV_PAINT),
        (+0.0245, 0.0223, UV_PAINT),
        (+0.0352, 0.0223, UV_PAINT),
        (+0.0365, 0.0212, UV_PAINT),
        # Raw machined Spanish 37 mm bearing seats + dark inner barrel
        (+0.0365, 0.0186, UV_RAW_METAL),
        (+0.0220, 0.0185, UV_RAW_METAL),
        (+0.0195, 0.0168, UV_DARK_CAVITY),
        (-0.0195, 0.0168, UV_DARK_CAVITY),
        (-0.0220, 0.0185, UV_RAW_METAL),
        (-0.0365, 0.0186, UV_RAW_METAL),
    ]
    add_revolved_shell_lvl(
        bm, uv,
        origin_lvl=BB_SRC,
        axis_lvl=(1.0, 0.0, 0.0),
        ref_front_lvl=(0.0, 0.0, 1.0),
        profile=bb_profile,
        seg=36,
        closed_profile=True,
    )

    # =========================================================================
    # 3. TOP TUBE (29.0 -> 32.0 mm OD) + WRAP-AROUND TT GUSSET + 3 TUBULAR CABLE GUIDES
    # =========================================================================
    tt_vec = Vector(HT_TT_SRC) - Vector(ST_TT_SRC)
    tt_unit = tt_vec.normalized()
    tt_pts = []
    tt_rads = []
    for t in np.linspace(0.016, 0.972, 16):
        p = Vector(ST_TT_SRC) + tt_vec * float(t)
        tt_pts.append((p.x, p.y, p.z))
        r = R_TT_ST + (R_TT_HT - R_TT_ST) * (float(t) ** 2.0)
        tt_rads.append(r)

    add_lofted_tube_lvl(bm, uv, tt_pts, tt_rads, seg=28, uv_rect=UV_PAINT, cap_start=False, cap_end=False)

    # Wrap-around Top-Tube External Gusset (sleek low-profile stamped saddle matching user_ref05 & user_ref07!)
    add_wrap_gusset_lvl(
        bm, uv,
        ht_junction_lvl=HT_TT_SRC,
        away_dir_lvl=(-tt_unit.x, -tt_unit.y, -tt_unit.z),
        tube_r=R_TT_HT,
        gus_len=0.044,
        span_deg=76.0,
        proud_max=0.0021,
        ht_flare=0.0005,
        on_top=True,
    )

    # 3 Evenly Spaced Hollow Tubular Brake-Cable Guides Under Top Tube (user_ref06, user_ref07, user_ref08!)
    tt_up_v = Vector((0.0, tt_unit.z, -tt_unit.y)).normalized()
    if tt_up_v.y < 0:
        tt_up_v = -tt_up_v
    tt_dn_v = -tt_up_v
    guide_specs = [
        # (fraction ST->HT, length, r_outer, r_inner, neck_h)
        (0.19, 0.0115, 0.0042, 0.0022, 0.0024),  # Rear barrel cable stop near seat tube (user_ref08!)
        (0.47, 0.0102, 0.0038, 0.0021, 0.0018),  # Middle tubular cable guide (user_ref07!)
        (0.74, 0.0102, 0.0038, 0.0021, 0.0018),  # Front tubular cable guide (user_ref06 & user_ref07!)
    ]
    for f_pos, g_len, g_ro, g_ri, g_neck in guide_specs:
        r_local = R_TT_ST + (R_TT_HT - R_TT_ST) * (f_pos ** 2.0)
        p_tt = Vector(ST_TT_SRC) + tt_vec * f_pos
        p_c = p_tt + tt_dn_v * (r_local + g_neck + g_ro * 0.86)
        add_tubular_cable_guide_lvl(
            bm, uv,
            center_lvl=(p_c.x, p_c.y, p_c.z),
            tt_dir_lvl=(tt_unit.x, tt_unit.y, tt_unit.z),
            tt_down_lvl=(tt_dn_v.x, tt_dn_v.y, tt_dn_v.z),
            length=g_len,
            r_outer=g_ro,
            r_inner=g_ri,
            neck_h=g_neck,
            seg=20,
        )

    # =========================================================================
    # 4. DOWN TUBE (34.4 -> 36.8 mm OD) + WRAP-AROUND LOWER DT GUSSET (user_ref05!)
    # =========================================================================
    dt_vec = Vector(HT_DT_SRC) - Vector(BB_SRC)
    dt_unit = dt_vec.normalized()
    dt_pts = []
    dt_rads = []
    for t in np.linspace(0.028, 0.972, 18):
        p = Vector(BB_SRC) + dt_vec * float(t)
        dt_pts.append((p.x, p.y, p.z))
        r = R_DT_BB + (R_DT_HT - R_DT_BB) * (float(t) ** 2.2)
        dt_rads.append(r)

    add_lofted_tube_lvl(bm, uv, dt_pts, dt_rads, seg=32, uv_rect=UV_PAINT, cap_start=False, cap_end=False)

    # Wrap-around Lower Down-Tube External Gusset (user_ref05 & user_ref07!)
    add_wrap_gusset_lvl(
        bm, uv,
        ht_junction_lvl=HT_DT_SRC,
        away_dir_lvl=(-dt_unit.x, -dt_unit.y, -dt_unit.z),
        tube_r=R_DT_HT,
        gus_len=0.056,
        span_deg=82.0,
        proud_max=0.0025,
        ht_flare=0.0014,
        on_top=False,
    )

    # =========================================================================
    # 5. SEAT TUBE (29.6 mm OD) + SIGNATURE FORWARD-FACING INVESTMENT-CAST SEAT CLAMP!
    #    (user_ref01, user_ref02, user_ref08: slot, sleek rounded ears & dark M6 hex bolt face FORWARD!)
    # =========================================================================
    st_pts = []
    st_rads = []
    for s in np.linspace(0.015, ST_TOP_LEN - 0.024, 12):
        st_pts.append((0.0, float(s) * ST_DIR[1], float(s) * ST_DIR[2]))
        st_rads.append(R_ST)
    add_lofted_tube_lvl(bm, uv, st_pts, st_rads, seg=28, uv_rect=UV_PAINT, cap_start=False, cap_end=False, up_hint_lvl=(0.0, 0.0, 1.0))

    # One-piece blended investment-cast collar with vertical pinch slot facing FORWARD (+st_fr_b)!
    collar_s0 = ST_TOP_LEN - 0.025
    collar_s1 = ST_TOP_LEN
    st_ax_b = uvec(*lvl_dir_to_frame(ST_DIR)).normalized()
    st_fr_raw = uvec(*lvl_dir_to_frame((0.0, 0.0, 1.0)))
    st_fr_b = (st_fr_raw - st_ax_b * st_fr_raw.dot(st_ax_b)).normalized()  # FORWARD (+Z) perpendicular to ST!
    st_rt_b = st_fr_b.cross(st_ax_b).normalized()  # +X (bike right)
    st_orig_b = lvl2b(BB_SRC)

    slot_half_ang = math.radians(7.5)
    c_seg = 28
    c_prof = [
        (collar_s0 - 0.007, R_ST, UV_PAINT),
        (collar_s0,         R_ST + 0.0007, UV_PAINT),
        (collar_s0 + 0.004, R_ST + 0.0020, UV_PAINT),
        (collar_s1 - 0.0022, R_ST + 0.0022, UV_PAINT),
        (collar_s1,         R_ST + 0.0012, UV_PAINT),
        (collar_s1,         0.0127, UV_DARK_CAVITY),   # 25.4 mm seatpost bore
        (collar_s0 - 0.014, 0.0127, UV_DARK_CAVITY),
    ]
    c_rings = []
    for cs, cr, uvr in c_prof:
        ring = []
        for k in range(c_seg):
            theta = slot_half_ang + (2.0 * math.pi - 2.0 * slot_half_ang) * (k / (c_seg - 1))
            radial = (+st_fr_b) * math.cos(theta) + st_rt_b * math.sin(theta)
            ring.append(bm.verts.new(st_orig_b + st_ax_b * cs + radial * cr))
        c_rings.append((ring, uvr))

    for i in range(len(c_rings)):
        inext = (i + 1) % len(c_rings)
        rA, uvA = c_rings[i]
        rB, uvB = c_rings[inext]
        use_uv = UV_DARK_CAVITY if (uvA == UV_DARK_CAVITY and uvB == UV_DARK_CAVITY) else UV_PAINT
        cs_a, cr_a, _ = c_prof[i]
        cs_b, cr_b, _ = c_prof[inext]
        for k in range(c_seg - 1):
            # Outward winding for Unity single-sided HDRP backface culling!
            f = bm.faces.new((rA[k], rB[k], rB[k + 1], rA[k + 1]))
            f.smooth = (i in (0, 1, 2, 5))
            f.normal_update()
            th_mid = slot_half_ang + (2.0 * math.pi - 2.0 * slot_half_ang) * ((k + 0.5) / (c_seg - 1))
            mid_rad = (+st_fr_b) * math.cos(th_mid) + st_rt_b * math.sin(th_mid)
            if i in (0, 1, 2, 3):
                want = mid_rad           # Outer collar wall faces OUTWARD!
            elif i == 4:
                want = st_ax_b           # Top rim faces UP!
            elif i == 5:
                want = -mid_rad          # Inner 25.4 mm seatpost bore faces INWARD!
            else:
                want = -st_ax_b          # Bottom inner return faces DOWN!
            if f.normal.dot(want) < 0:
                f.normal_flip()
            set_face_uv_rect(f, uv, use_uv)

    for end_k, want_dir in [(0, -st_rt_b), (c_seg - 1, +st_rt_b)]:
        pts_cap = [c_rings[i][0][end_k] for i in range(len(c_rings))]
        f = bm.faces.new(pts_cap)
        f.smooth = False
        f.normal_update()
        # Cheek faces face INTO the forward pinch slot!
        if f.normal.dot(want_dir) < 0:
            f.normal_flip()
        set_face_uv_rect(f, uv, UV_PAINT)

    # Sleek investment-cast rounded clamp ears facing FORWARD (+st_fr_b) + dark stainless M6 hex binder bolt!
    clamp_mid_s = ST_TOP_LEN - 0.0108
    ear_fwd_dist = R_ST + 0.0046
    for side in (-1.0, 1.0):
        p_ear_in = st_orig_b + st_ax_b * clamp_mid_s + st_fr_b * ear_fwd_dist + st_rt_b * (side * 0.0020)
        p_ear_out = st_orig_b + st_ax_b * clamp_mid_s + st_fr_b * ear_fwd_dist + st_rt_b * (side * 0.0092)
        eb1, eb2 = _frame_from_tangent((p_ear_out - p_ear_in).normalized(), up_hint=st_ax_b)
        e_seg = 16
        er_prof = [
            (0.00, 0.0056, -0.0010),
            (0.14, 0.0061, -0.0005),
            (0.86, 0.0059,  0.0000),
            (1.00, 0.0050,  0.0000),
        ]
        er_rings = []
        for ft, erad, back_sh in er_prof:
            pc = p_ear_in.lerp(p_ear_out, ft)
            ring = []
            for s_k in range(e_seg):
                ang = (2.0 * math.pi * s_k) / e_seg
                v_dir = eb1 * math.cos(ang) + eb2 * math.sin(ang)
                stretch = 1.42 if v_dir.dot(st_fr_b) < 0 else 1.0
                ring.append(bm.verts.new(pc + v_dir * (erad * stretch) - st_fr_b * (back_sh * (1.0 - ft))))
            er_rings.append(ring)
        for ri in range(len(er_rings) - 1):
            for s_k in range(e_seg):
                sn = (s_k + 1) % e_seg
                f = bm.faces.new((er_rings[ri][s_k], er_rings[ri][sn], er_rings[ri + 1][sn], er_rings[ri + 1][s_k]))
                f.smooth = True
                set_face_uv_rect(f, uv, UV_PAINT)
        for cap_r, rev in [(er_rings[0], True), (er_rings[-1], False)]:
            f = bm.faces.new(list(reversed(cap_r)) if rev else cap_r)
            f.smooth = False
            set_face_uv_rect(f, uv, UV_PAINT)

    # Realistic M6 dark stainless socket-head binder bolt (8.2 mm head OD, 5 mm Allen hex socket)
    p_bolt_c = st_orig_b + st_ax_b * clamp_mid_s + st_fr_b * (ear_fwd_dist + 0.0006)
    p_bolt0 = p_bolt_c - st_rt_b * 0.0104
    p_bolt1 = p_bolt_c + st_rt_b * 0.0104
    bb1, bb2 = _frame_from_tangent((p_bolt1 - p_bolt0).normalized(), up_hint=st_ax_b)
    bolt_prof = [
        (0.00, 0.0038), (0.05, 0.0041), (0.18, 0.0041),
        (0.20, 0.0029), (0.80, 0.0029),
        (0.82, 0.0041), (0.95, 0.0041), (1.00, 0.0038),
    ]
    b_seg = 16
    b_rings = []
    for bt, br in bolt_prof:
        pc = p_bolt0.lerp(p_bolt1, bt)
        b_rings.append([
            bm.verts.new(pc + (bb1 * math.cos(2 * math.pi * k / b_seg) + bb2 * math.sin(2 * math.pi * k / b_seg)) * br)
            for k in range(b_seg)
        ])
    for i in range(len(b_rings) - 1):
        for k in range(b_seg):
            kn = (k + 1) % b_seg
            f = bm.faces.new((b_rings[i][k], b_rings[i][kn], b_rings[i + 1][kn], b_rings[i + 1][k]))
            f.smooth = True
            set_face_uv_rect(f, uv, UV_DARK_BOLT)
    for cap_idx, end_sign, rev in [(0, -1.0, True), (-1, +1.0, False)]:
        outer_r = b_rings[cap_idx]
        pc_end = p_bolt0 if end_sign < 0 else p_bolt1
        hex_rim = [
            bm.verts.new(pc_end + (bb1 * math.cos(2 * math.pi * k / b_seg) + bb2 * math.sin(2 * math.pi * k / b_seg)) * 0.0021)
            for k in range(b_seg)
        ]
        hex_deep = [
            bm.verts.new(pc_end - st_rt_b * (end_sign * 0.0022) + (bb1 * math.cos(2 * math.pi * k / b_seg) + bb2 * math.sin(2 * math.pi * k / b_seg)) * 0.0019)
            for k in range(b_seg)
        ]
        for k in range(b_seg):
            kn = (k + 1) % b_seg
            q1 = (outer_r[k], outer_r[kn], hex_rim[kn], hex_rim[k])
            q2 = (hex_rim[k], hex_rim[kn], hex_deep[kn], hex_deep[k])
            if rev:
                q1 = tuple(reversed(q1))
                q2 = tuple(reversed(q2))
            f1 = bm.faces.new(q1)
            f1.smooth = False
            set_face_uv_rect(f1, uv, UV_DARK_BOLT)
            f2 = bm.faces.new(q2)
            f2.smooth = False
            set_face_uv_rect(f2, uv, UV_DARK_CAVITY)
        fc = bm.faces.new(list(reversed(hex_deep)) if rev else hex_deep)
        fc.smooth = False
        set_face_uv_rect(fc, uv, UV_DARK_CAVITY)

    # =========================================================================
    # 6. SMOOTH SEAMLESS S-BEND CHAINSTAYS & SEATSTAYS (24-seg continuous cubic Bezier!)
    #    ZERO kinked multi-cylinder joints + generous 2.40" BMX Streets tire clearance!
    # =========================================================================
    drop_x = HUB_SPACING * 0.5 + DROPOUT_THICK * 0.5  # 0.0578 m

    def cs_centerline_lvl(side: float, t: float) -> Tuple[float, float, float]:
        p0 = Vector((side * 0.0252, -0.0022, -0.0155))
        p1 = Vector((side * 0.0440, -0.0100, -0.0680))
        p2 = Vector((side * 0.0550, -0.0285, -0.1800))
        p3 = Vector((side * (drop_x - 0.0010), REAR_AXLE_SRC[1] - 0.0090, REAR_AXLE_SRC[2] + 0.0205))
        mt = 1.0 - t
        p = p0 * (mt ** 3) + p1 * (3 * mt ** 2 * t) + p2 * (3 * mt * t ** 2) + p3 * (t ** 3)
        return (p.x, p.y, p.z)

    def ss_centerline_lvl(side: float, t: float) -> Tuple[float, float, float]:
        # Welded cleanly to rear/sides of seat tube right at top-tube junction (user_ref08!)
        p0 = Vector((side * 0.0112, ST_TT_SRC[1] - 0.0040, ST_TT_SRC[2] - 0.0055))
        p1 = Vector((side * 0.0445, ST_TT_SRC[1] - 0.0460, ST_TT_SRC[2] - 0.0500))
        p2 = Vector((side * 0.0545, REAR_AXLE_SRC[1] + 0.0920, REAR_AXLE_SRC[2] + 0.1180))
        p3 = Vector((side * (drop_x - 0.0010), REAR_AXLE_SRC[1] + 0.0135, REAR_AXLE_SRC[2] + 0.0200))
        mt = 1.0 - t
        p = p0 * (mt ** 3) + p1 * (3 * mt ** 2 * t) + p2 * (3 * mt * t ** 2) + p3 * (t ** 3)
        return (p.x, p.y, p.z)

    for side in (-1.0, 1.0):
        cs_pts = [cs_centerline_lvl(side, i / 20.0) for i in range(21)]
        cs_rads = [R_CS_FRONT * (1.0 - i / 20.0) + R_CS_REAR * (i / 20.0) for i in range(21)]
        add_lofted_tube_lvl(bm, uv, cs_pts, cs_rads, seg=24, uv_rect=UV_PAINT, cap_start=False, cap_end=True)

        ss_pts = [ss_centerline_lvl(side, i / 20.0) for i in range(21)]
        ss_rads = [R_SS_TOP * (1.0 - i / 20.0) + R_SS_REAR * (i / 20.0) for i in range(21)]
        add_lofted_tube_lvl(bm, uv, ss_pts, ss_rads, seg=24, uv_rect=UV_PAINT, cap_start=False, cap_end=True)

        # Welded 990 U-brake mount boss strictly UNDERNEATH each seatstay at authentic rim braking track
        # (~193.5 mm from RearWheel_Anchor, perpendicular to seatstay facing downward/forward-inward,
        # leaving the TOP of both seatstays 100% smooth & clean — user_ref02 & user_ref08!)
        t_boss = 0.56
        bp0 = Vector(ss_centerline_lvl(side, t_boss))
        bp_prev = Vector(ss_centerline_lvl(side, t_boss - 0.015))
        bp_next = Vector(ss_centerline_lvl(side, t_boss + 0.015))
        ss_tang = (bp_next - bp_prev).normalized()
        # ss_tang points down-rearward (y < 0, z < 0), so (ss_tang.z, -ss_tang.y) points DOWN (-Y) & FORWARD (+Z)!
        raw_boss_dir = Vector((-side * 0.11, ss_tang.z, -ss_tang.y))
        boss_dir = (raw_boss_dir - ss_tang * raw_boss_dir.dot(ss_tang)).normalized()
        r_ss_boss = R_SS_TOP * (1.0 - t_boss) + R_SS_REAR * t_boss
        boss_info = add_ubrake_boss_lvl(
            bm, uv,
            ss_pt_lvl=(bp0.x, bp0.y, bp0.z),
            ss_tang_lvl=(ss_tang.x, ss_tang.y, ss_tang.z),
            boss_dir_lvl=(boss_dir.x, boss_dir.y, boss_dir.z),
            r_ss=r_ss_boss,
            seg=24,
        )
        r_root_yz = math.hypot(boss_info["root_surf"][1] - REAR_AXLE_SRC[1], boss_info["root_surf"][2] - REAR_AXLE_SRC[2])
        r_tip_yz = math.hypot(boss_info["tip_center"][1] - REAR_AXLE_SRC[1], boss_info["tip_center"][2] - REAR_AXLE_SRC[2])
        print(
            f"[StolnETrain] U-brake boss side={side:+.0f} (UNDER seatstay): "
            f"dir=({boss_dir.x:+.3f},{boss_dir.y:+.3f},{boss_dir.z:+.3f}) | "
            f"root_R={r_root_yz*1000:.1f}mm tip_R={r_tip_yz*1000:.1f}mm | "
            f"tip_lvl=({boss_info['tip_center'][0]*1000:+.1f},{boss_info['tip_center'][1]*1000:+.1f},{boss_info['tip_center'][2]*1000:+.1f})mm"
        )

    # =========================================================================
    # 7. CLEAN TUBULAR SEATSTAY BRIDGE (user_ref08!) & TUBULAR CHAINSTAY BRIDGE
    # =========================================================================
    ss_br_r = ss_centerline_lvl(+1.0, 0.215)
    add_lofted_tube_lvl(
        bm, uv,
        [
            (-ss_br_r[0], ss_br_r[1], ss_br_r[2]),
            (-ss_br_r[0] * 0.45, ss_br_r[1], ss_br_r[2]),
            (0.0, ss_br_r[1], ss_br_r[2]),
            (+ss_br_r[0] * 0.45, ss_br_r[1], ss_br_r[2]),
            (+ss_br_r[0], ss_br_r[1], ss_br_r[2]),
        ],
        [0.0063, 0.0060, 0.0058, 0.0060, 0.0063],
        seg=24,
        uv_rect=UV_PAINT,
        cap_start=False,
        cap_end=False,
    )

    cs_br_r = cs_centerline_lvl(+1.0, 0.16)
    add_lofted_tube_lvl(
        bm, uv,
        [
            (-cs_br_r[0], cs_br_r[1], cs_br_r[2]),
            (0.0, cs_br_r[1], cs_br_r[2]),
            (+cs_br_r[0], cs_br_r[1], cs_br_r[2]),
        ],
        [0.0064, 0.0059, 0.0064],
        seg=24,
        uv_rect=UV_PAINT,
        cap_start=False,
        cap_end=False,
    )

    # =========================================================================
    # 8. SCULPTED BEVELED 5.6 mm 14 mm STREET DROPOUTS (110 mm spacing — user_ref02 & user_ref04!)
    # =========================================================================
    drop_poly = [
        (-0.0170,  0.0072),
        (-0.0182,  0.0112),
        (-0.0150,  0.0160),
        (-0.0070,  0.0190),
        ( 0.0120,  0.0235),
        ( 0.0255,  0.0205),
        ( 0.0295,  0.0115),
        ( 0.0295, -0.0105),
        ( 0.0250, -0.0190),
        ( 0.0110, -0.0205),
        (-0.0070, -0.0178),
        (-0.0150, -0.0152),
        (-0.0182, -0.0112),
        (-0.0170, -0.0072),
        ( 0.0055, -0.0072),
        ( 0.0105, -0.0052),
        ( 0.0126,  0.0000),
        ( 0.0105,  0.0052),
        ( 0.0055,  0.0072),
    ]
    drop_smooth = smooth_closed_poly(drop_poly, iters=1)
    for side in (-1.0, 1.0):
        x_mid = side * drop_x

        def make_drop_xform(xm: float):
            def _xf(px: float, py: float, pz: float) -> Tuple[float, float, float]:
                return (xm + pz, REAR_AXLE_SRC[1] + py, REAR_AXLE_SRC[2] + px)
            return _xf

        merge_2d_extruded_curve_into_bm(
            bm, uv,
            [drop_smooth],
            extrude_half=DROPOUT_THICK * 0.5 - 0.00045,
            bevel_depth=0.00045,
            res_u=2,
            transform_2d_to_lvl=make_drop_xform(x_mid),
            uv_rect=UV_PAINT,
            smooth_faces=True,
        )

    # =========================================================================
    # 9. TRUE SADDLE-MITERED 3D TIG WELD BEADS AT ALL 13 TUBE JUNCTIONS!
    # =========================================================================
    # TT -> HT saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=HT_TT_SRC, child_dir_lvl=(-tt_unit.x, -tt_unit.y, -tt_unit.z), child_r=R_TT_HT,
        parent_origin_lvl=HT_CENTER_SRC, parent_axis_lvl=HT_DIR, parent_r=ht_outer_radius(HT_TT_S),
        bead_r=0.0019, maj_seg=28, min_seg=8,
    )
    # DT -> HT saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=HT_DT_SRC, child_dir_lvl=(-dt_unit.x, -dt_unit.y, -dt_unit.z), child_r=R_DT_HT,
        parent_origin_lvl=HT_CENTER_SRC, parent_axis_lvl=HT_DIR, parent_r=ht_outer_radius(HT_DT_S),
        bead_r=0.0020, maj_seg=28, min_seg=8,
    )
    # TT -> ST saddle weld (R_TT_ST < R_ST -> silky-clean saddle contour!)
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=ST_TT_SRC, child_dir_lvl=(tt_unit.x, tt_unit.y, tt_unit.z), child_r=R_TT_ST,
        parent_origin_lvl=BB_SRC, parent_axis_lvl=ST_DIR, parent_r=R_ST,
        bead_r=0.00145, maj_seg=26, min_seg=8,
    )
    # DT -> BB saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=BB_SRC, child_dir_lvl=(dt_unit.x, dt_unit.y, dt_unit.z), child_r=R_DT_BB,
        parent_origin_lvl=BB_SRC, parent_axis_lvl=(1.0, 0.0, 0.0), parent_r=0.0212,
        bead_r=0.0020, maj_seg=28, min_seg=8,
    )
    # ST -> BB saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=BB_SRC, child_dir_lvl=ST_DIR, child_r=R_ST,
        parent_origin_lvl=BB_SRC, parent_axis_lvl=(1.0, 0.0, 0.0), parent_r=0.0212,
        bead_r=0.0019, maj_seg=24, min_seg=8,
    )
    # Rear triangle welds (CS->BB, SS->ST, SS Bridge->SS, CS Bridge->CS)
    for side in (-1.0, 1.0):
        # CS -> BB saddle weld
        cs_p0 = Vector(cs_centerline_lvl(side, 0.0))
        cs_p1 = Vector(cs_centerline_lvl(side, 0.08))
        cs_t = (cs_p1 - cs_p0).normalized()
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=(side * 0.0252, -0.0022, 0.0),
            child_dir_lvl=(cs_t.x, cs_t.y, cs_t.z),
            child_r=R_CS_FRONT,
            parent_origin_lvl=BB_SRC, parent_axis_lvl=(1.0, 0.0, 0.0), parent_r=0.0222,
            bead_r=0.0018, maj_seg=22, min_seg=8,
        )
        # SS -> ST saddle weld
        ss_p0 = Vector(ss_centerline_lvl(side, 0.0))
        ss_p1 = Vector(ss_centerline_lvl(side, 0.10))
        ss_t = (ss_p1 - ss_p0).normalized()
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=(side * 0.0105, ST_TT_SRC[1] - 0.0040, ST_TT_SRC[2]),
            child_dir_lvl=(ss_t.x, ss_t.y, ss_t.z),
            child_r=R_SS_TOP,
            parent_origin_lvl=BB_SRC, parent_axis_lvl=ST_DIR, parent_r=R_ST,
            bead_r=0.0013, maj_seg=20, min_seg=6,
        )
        # Seatstay bridge -> SS weld
        ss_b0 = Vector(ss_centerline_lvl(side, 0.18))
        ss_b1 = Vector(ss_centerline_lvl(side, 0.25))
        ss_bt = (ss_b1 - ss_b0).normalized()
        ss_br_p = ss_centerline_lvl(side, 0.215)
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=ss_br_p,
            child_dir_lvl=(-side, 0.0, 0.0),
            child_r=0.0063,
            parent_origin_lvl=ss_br_p,
            parent_axis_lvl=(ss_bt.x, ss_bt.y, ss_bt.z),
            parent_r=R_SS_TOP * 0.785 + R_SS_REAR * 0.215,
            bead_r=0.0013, maj_seg=18, min_seg=6,
        )
        # Chainstay bridge -> CS weld
        cs_b0 = Vector(cs_centerline_lvl(side, 0.12))
        cs_b1 = Vector(cs_centerline_lvl(side, 0.20))
        cs_bt = (cs_b1 - cs_b0).normalized()
        cs_br_p = cs_centerline_lvl(side, 0.16)
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=cs_br_p,
            child_dir_lvl=(-side, 0.0, 0.0),
            child_r=0.0064,
            parent_origin_lvl=cs_br_p,
            parent_axis_lvl=(cs_bt.x, cs_bt.y, cs_bt.z),
            parent_r=R_CS_FRONT * 0.84 + R_CS_REAR * 0.16,
            bead_r=0.0014, maj_seg=18, min_seg=6,
        )

    # Finalize clean welded mesh (preserve carefully verified cutout wall normals — DO NOT blind recalc!)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00010)
    bmesh.ops.dissolve_degenerate(bm, dist=0.00010, edges=bm.edges)

    mesh = bpy.data.meshes.new("BMX_Frame_Stoln_ETrain")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BMX_Frame_Stoln_ETrain", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True

    mod = obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
    mod.split_angle = math.radians(44.0)
    mod.use_edge_angle = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)

    print(
        f"[StolnETrain] Built mesh: verts={len(obj.data.vertices)}, polys={len(obj.data.polygons)} "
        f"| headtube cutouts={ht_stats}"
    )
    return obj


# ---------------------------------------------------------------------------
# Blender PBR Material, Export, Studio Lighting & 6-Panel Gauntlet Renderer
# ---------------------------------------------------------------------------
def make_pbr_mat(name: str, alb_file: str, nrm_file: str, mask_file: str, cfg: Dict) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Coat Weight"].default_value = cfg["coat_blender"]
    bsdf.inputs["Coat Roughness"].default_value = 0.06

    img_a = bpy.data.images.load(str(TEX_DIR / alb_file), check_existing=True)
    img_a.colorspace_settings.name = 'sRGB'
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = img_a
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])

    img_n = bpy.data.images.load(str(TEX_DIR / nrm_file), check_existing=True)
    img_n.colorspace_settings.name = 'Non-Color'
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img_n
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.75
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    img_m = bpy.data.images.load(str(TEX_DIR / mask_file), check_existing=True)
    img_m.colorspace_settings.name = 'Non-Color'
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = img_m
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], bsdf.inputs["Metallic"])

    sm_mul = nt.nodes.new("ShaderNodeMath")
    sm_mul.operation = 'MULTIPLY'
    sm_mul.inputs[1].default_value = cfg["smooth"] / 0.98
    nt.links.new(tm.outputs["Alpha"], sm_mul.inputs[0])
    sm_clamp = nt.nodes.new("ShaderNodeClamp")
    nt.links.new(sm_mul.outputs["Value"], sm_clamp.inputs["Value"])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(sm_clamp.outputs["Result"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


def export_single_fbx(obj: bpy.types.Object, filepath: Path) -> None:
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(filepath),
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        bake_space_transform=True,
        axis_forward='Z',
        axis_up='Y',
        object_types={'MESH'},
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
        path_mode='AUTO',
    )
    obj.select_set(False)


def setup_world_and_lights(dark_studio: bool = True, transparent: bool = False) -> List[bpy.types.Object]:
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    scene.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    if dark_studio:
        lp = nt.nodes.new("ShaderNodeLightPath")
        bg_cam = nt.nodes.new("ShaderNodeBackground")
        bg_cam.inputs["Color"].default_value = (0.048, 0.056, 0.068, 1.0)
        bg_cam.inputs["Strength"].default_value = 0.90
        bg_env = nt.nodes.new("ShaderNodeBackground")
        bg_env.inputs["Color"].default_value = (0.42, 0.45, 0.49, 1.0)
        bg_env.inputs["Strength"].default_value = 0.78
        mix_w = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix_w.inputs["Fac"])
        nt.links.new(bg_env.outputs["Background"], mix_w.inputs[1])
        nt.links.new(bg_cam.outputs["Background"], mix_w.inputs[2])
        nt.links.new(mix_w.outputs["Shader"], out_w.inputs["Surface"])
    else:
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (0.40, 0.42, 0.46, 1.0)
        bg.inputs["Strength"].default_value = 0.85
        nt.links.new(bg.outputs["Background"], out_w.inputs["Surface"])

    lights = []
    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        lights.append(lo)

    add_area("KeyLight",     ( 2.2,  1.6,  1.8), (0.0, -0.32, -0.05), 310.0, 1.7, (1.0, 0.99, 0.97))
    add_area("FillLight",    (-2.0,  1.0,  1.2), (0.0, -0.32, -0.05), 145.0, 2.2, (0.90, 0.95, 1.0))
    add_area("RimLight",     ( 1.2, -2.0,  1.6), (0.0, -0.32, -0.05), 210.0, 1.8, (0.97, 0.99, 1.0))
    add_area("BottomBounce", ( 0.4,  0.3, -1.6), (0.0, -0.40, -0.15), 150.0, 2.0, (0.96, 0.98, 1.0))
    add_area("TopStrip",     ( 0.0,  0.5,  2.3), (0.0, -0.25,  0.0), 175.0, 2.0, (1.0, 1.0, 1.0))
    return lights


def render_camera(name: str, loc, target, lens: float, w: int, h: int, out_path: Path, ortho_scale: Optional[float] = None, up_vec: Optional[Vector] = None):
    cd = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho_scale
    else:
        cd.type = 'PERSP'
        cd.lens = lens
    cd.clip_start = 0.005
    cd.clip_end = 25.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    loc_v = Vector(loc)
    tgt_v = Vector(target)
    co.location = loc_v
    if up_vec is None:
        co.rotation_euler = (tgt_v - loc_v).to_track_quat('-Z', 'Y').to_euler()
    else:
        fwd = (tgt_v - loc_v).normalized()
        right = fwd.cross(up_vec.normalized()).normalized()
        up_ort = right.cross(fwd).normalized()
        rot_m = Matrix((
            (right.x, up_ort.x, -fwd.x),
            (right.y, up_ort.y, -fwd.y),
            (right.z, up_ort.z, -fwd.z),
        ))
        co.rotation_euler = rot_m.to_euler()
    scene = bpy.context.scene
    scene.camera = co
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


def render_gauntlet_sheet(base_obj: bpy.types.Object, mats: Dict[str, bpy.types.Material]) -> None:
    """Render 6-Panel Gauntlet Visual Verification Sheet matching user_ref01..user_ref08 1:1."""
    bb_b = lvl2b(BB_SRC)
    ht_b = lvl2b(HT_CENTER_SRC)
    st_top_b = lvl2b(ST_TOP_SRC)
    rw_b = lvl2b(REAR_AXLE_SRC)

    tmp_files = []
    def tmp_p(name: str) -> Path:
        p = OUT_DIR / f"_gauntlet_{name}.png"
        tmp_files.append(p)
        return p

    lights = setup_world_and_lights(dark_studio=True, transparent=False)

    def set_mat(cname: str):
        base_obj.data.materials.clear()
        base_obj.data.materials.append(mats[cname])

    # --- PANEL 1: Straight Right-Side Profile (White, Level Bike Space -> compare user_ref02!) ---
    set_mat("White")
    base_obj.location = Vector((0, 0, 0))
    base_obj.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    mw = base_obj.matrix_world
    ht_w = mw @ ht_b
    rw_w = mw @ rw_b
    bb_w = mw @ bb_b
    mid_side = Vector((0.0, (ht_w.y + rw_w.y) * 0.5, (ht_w.z + bb_w.z) * 0.50))
    render_camera(
        "P1_SideProfile",
        loc=(+1.85, mid_side.y, mid_side.z),
        target=mid_side,
        lens=85.0,
        w=960,
        h=540,
        out_path=tmp_p("p1"),
        ortho_scale=1.02,
    )

    # --- PANEL 2: Headtube Front 3/4 Bold Serif "S" Cut-Through + 3 Cable Guides (White -> compare user_ref06!) ---
    base_obj.rotation_euler = Euler((0, 0, 0), 'XYZ')
    bpy.context.view_layer.update()
    render_camera(
        "P2_HT_Front_S",
        loc=(-0.068, +0.340, +0.004),
        target=(-0.012, -0.020, -0.002),
        lens=84.0,
        w=960,
        h=540,
        out_path=tmp_p("p2"),
    )

    # --- PANEL 3: Headtube Side Gyro Holes + Wrap-Around TT/DT Gussets + Side "S" Wall (White -> compare user_ref05!) ---
    base_obj.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    mw = base_obj.matrix_world
    ht_w = mw @ ht_b
    render_camera(
        "P3_HT_Side_Gyro_Gussets",
        loc=(+0.390, ht_w.y + 0.095, ht_w.z + 0.008),
        target=(0.0, ht_w.y - 0.036, ht_w.z - 0.004),
        lens=78.0,
        w=960,
        h=540,
        out_path=tmp_p("p3"),
    )

    # --- PANEL 4: Forward-Facing Integrated Seat Clamp + Seatstay Bridge + Rear Cable Stop (White -> compare user_ref08!) ---
    st_w = mw @ st_top_b
    render_camera(
        "P4_SeatCluster_Clamp",
        loc=(+0.470, st_w.y + 0.095, st_w.z + 0.105),
        target=(0.0, st_w.y - 0.030, st_w.z - 0.048),
        lens=64.0,
        w=960,
        h=540,
        out_path=tmp_p("p4"),
    )

    # --- PANEL 5: BB Shell + Smooth S-Bend Stays + Underside U-Brake Bosses + 14 mm Dropouts (Cyan!) ---
    set_mat("Cyan")
    mid_rear = (mw @ bb_b).lerp(mw @ rw_b, 0.50)
    render_camera(
        "P5_RearTriangle_BB_Dropouts",
        loc=(+0.56, mid_rear.y - 0.18, mid_rear.z + 0.12),
        target=(0.0, mid_rear.y + 0.02, mid_rear.z + 0.05),
        lens=46.0,
        w=960,
        h=540,
        out_path=tmp_p("p5"),
    )

    # --- PANEL 6: Dual Colorway Showcase: Gloss Tiffany Cyan + Gloss Automotive White (compare user_ref01!) ---
    base_obj.hide_render = True
    dups = []
    for cname, xoff, yoff, yaw in [("Cyan", +0.36, +0.20, -18.0), ("White", -0.34, -0.22, +14.0)]:
        dup = bpy.data.objects.new(f"Dual_{cname}", base_obj.data.copy())
        dup.data.materials.clear()
        dup.data.materials.append(mats[cname])
        bpy.context.collection.objects.link(dup)
        dup.location = Vector((xoff, yoff, 0.0))
        dup.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, math.radians(yaw)), 'XYZ')
        dups.append(dup)
    bpy.context.view_layer.update()
    render_camera(
        "P6_Dual_Colorways",
        loc=(+1.26, +1.28, +0.32),
        target=(0.0, -0.28, -0.12),
        lens=50.0,
        w=960,
        h=540,
        out_path=tmp_p("p6"),
    )
    for o in dups:
        bpy.data.objects.remove(o, do_unlink=True)
    base_obj.hide_render = False

    sheet = Image.new("RGB", (1920, 1620), (16, 18, 24))
    panels = [
        ("p1", 0,    0,    "1. SIDE PROFILE — GLOSS WHITE (compare user_ref02)"),
        ("p2", 960,  0,    "2. HEADTUBE FRONT 3D 'S' CUTOUT + 3 CABLE GUIDES (compare user_ref06)"),
        ("p3", 0,    540,  "3. SIDE GYRO HOLES + WRAP-AROUND TT/DT GUSSETS (compare user_ref05)"),
        ("p4", 960,  540,  "4. FORWARD INTEGRATED SEAT CLAMP + BRIDGE + WELDS (compare user_ref08)"),
        ("p5", 0,    1080, "5. REAR TRIANGLE + UNDERSIDE U-BRAKE BOSSES + 14MM DROPOUTS — CYAN"),
        ("p6", 960,  1080, "6. DUAL GLOSS AUTOMOTIVE COLORWAYS — CYAN & WHITE (compare user_ref01)"),
    ]
    draw = ImageDraw.Draw(sheet)
    f_lbl = load_font(20, serif=False, bold=True)
    for tag, px, py, title in panels:
        im = Image.open(OUT_DIR / f"_gauntlet_{tag}.png").convert("RGB")
        sheet.paste(im, (px, py))
        draw.rectangle([px, py, px + 960, py + 34], fill=(12, 14, 20))
        draw.text((px + 14, py + 6), title, fill=(238, 242, 248), font=f_lbl)
        draw.rectangle([px, py, px + 959, py + 539], outline=(78, 86, 102), width=2)

    gauntlet_path = OUT_DIR / "stoln_etrain_gauntlet.png"
    sheet.save(gauntlet_path)
    for p in tmp_files:
        p.unlink(missing_ok=True)
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)
    print(f"[StolnETrain] Saved 6-panel Gauntlet sheet -> {gauntlet_path}")


def render_icons_and_cover(base_obj: bpy.types.Object, mats: Dict[str, bpy.types.Material]) -> None:
    """Render 2 transparent 256x256 shop icons + 1920x1080 dark studio mod.io cover."""
    lights = setup_world_and_lights(dark_studio=True, transparent=True)
    base_obj.location = Vector((0, 0, 0))
    base_obj.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    pts = [base_obj.matrix_world @ Vector(c) for c in base_obj.bound_box]
    center = sum(pts, Vector((0, 0, 0))) / 8.0

    for cname, _, _ in COLORWAYS:
        base_obj.data.materials.clear()
        base_obj.data.materials.append(mats[cname])
        sdk_color = "Turquoise" if cname == "Cyan" else cname
        render_camera(
            f"IconCam_{cname}",
            loc=(center.x + 1.38, center.y + 0.16, center.z + 0.15),
            target=center,
            lens=54.0,
            w=256,
            h=256,
            out_path=ICON_DIR / f"BMX_Frame_Stoln_ETrain_{sdk_color}_Icon.png",
        )
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)

    # --- 1920x1080 Dark Studio Mod.io Cover showing BOTH Cyan & White clearly separated! ---
    lights = setup_world_and_lights(dark_studio=True, transparent=False)
    base_obj.hide_render = True

    min_z = min(p.z for p in pts)
    floor_z = min_z - 0.012

    bm_fl = bmesh.new()
    vs = [bm_fl.verts.new(p) for p in [(-5.0, -4.5, floor_z), (-5.0, 4.5, floor_z), (5.0, 4.5, floor_z), (5.0, -4.5, floor_z)]]
    bm_fl.faces.new(vs)
    m_fl = bpy.data.meshes.new("StudioFloor")
    bm_fl.to_mesh(m_fl)
    bm_fl.free()
    fl_obj = bpy.data.objects.new("StudioFloor", m_fl)
    bpy.context.collection.objects.link(fl_obj)
    fl_mat = bpy.data.materials.new("FloorMat")
    fl_mat.use_nodes = True
    bsdf_f = fl_mat.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.042, 0.048, 0.058, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.54
    fl_obj.data.materials.append(fl_mat)

    # Clean non-overlapping hero layout: White foreground-right + Tiffany Cyan staggered left-behind!
    cover_specs = [
        ("White", ( 0.36,  0.24, 0.0), (math.radians(TILT_DEG), 0.0, math.radians(-18.0))),
        ("Cyan",  (-0.34, -0.24, 0.0), (math.radians(TILT_DEG), 0.0, math.radians(+14.0))),
    ]
    cov_objs = []
    for cname, loc, rot in cover_specs:
        dup = bpy.data.objects.new(f"Cover_{cname}", base_obj.data.copy())
        dup.data.materials.clear()
        dup.data.materials.append(mats[cname])
        bpy.context.collection.objects.link(dup)
        dup.location = Vector(loc)
        dup.rotation_euler = Euler(rot, 'XYZ')
        cov_objs.append(dup)
    bpy.context.view_layer.update()

    cover_path = OUT_DIR / "StolnETrainFramePack_cover_1920x1080.png"
    render_camera(
        "CoverCam",
        loc=(+1.26, +1.32, +0.32),
        target=(0.00, -0.26, -0.12),
        lens=52.0,
        w=1920,
        h=1080,
        out_path=cover_path,
    )

    cov = Image.open(cover_path).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 46, 54, 132], fill=(122, 214, 198))
    dc.text((70, 40), "STOLN E-TRAIN 20.75\"", fill=(244, 246, 250), font=load_font(46, serif=True, bold=True))
    dc.text((72, 100), "CHROMOLY STREET BMX FRAME  ·  3D 'S' CUTOUT HEADTUBE  ·  CYAN & WHITE", fill=(182, 218, 212), font=load_font(20, serif=False, bold=True))
    cov.save(cover_path)

    for o in cov_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.objects.remove(fl_obj, do_unlink=True)
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)
    base_obj.hide_render = False
    print(f"[StolnETrain] Rendered 2 shop icons + cover -> {cover_path}")


def main() -> None:
    print("[StolnETrain] === Iteration 2: Generating Stoln E-Train 20.75\" Street BMX Frame ===")
    print("[StolnETrain] Exact Unity Frame-Local Anchors:")
    for k, v in ANCHORS_UNITY.items():
        print(f"  {k:34s}: ({v[0]:+.4f}f, {v[1]:+.4f}f, {v[2]:+.4f}f)")
    with open(OUT_DIR / "anchors_unity.json", "w", encoding="utf-8") as fp:
        json.dump(ANCHORS_UNITY, fp, indent=2)

    generate_all_textures()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mats = {
        cname: make_pbr_mat(f"StolnETrain_{cname}", f"stoln_etrain_{slug}_alb.png", "stoln_etrain_nrm.png", "stoln_etrain_mask.png", cfg)
        for cname, slug, cfg in COLORWAYS
    }

    frame_obj = build_stoln_etrain_frame(mats["White"])

    vs = [v.co for v in frame_obj.data.vertices]
    xs, ys, zs = [v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    fbx_path = FBX_DIR / "BMX_Frame_Stoln_ETrain.fbx"
    export_single_fbx(frame_obj, fbx_path)
    print(
        f"[StolnETrain] Exported FBX: verts={len(vs)} polys={len(frame_obj.data.polygons)} | "
        f"Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}] | "
        f"{fbx_path.stat().st_size} B"
    )

    render_gauntlet_sheet(frame_obj, mats)
    render_icons_and_cover(frame_obj, mats)

    frame_obj.location = Vector((0, 0, 0))
    frame_obj.rotation_euler = Euler((0, 0, 0), 'XYZ')
    frame_obj.data.materials.clear()
    frame_obj.data.materials.append(mats["White"])
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "stoln_etrain_master.blend"))
    print("[StolnETrain] === Iteration 2 Complete! ===")


if __name__ == "__main__":
    main()
