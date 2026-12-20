"""Blender 5.3 Generator for Photorealistic 1:1 DAB Safeshot (BSD Sureshot) Blue 21.0" BMX Frame.

Builds the exact BSD Sureshot (BMX Streets lore brand: DAB Safeshot) 21.0" chromoly trails /
all-around BMX frame photo-matched 1:1 to references/user_ref01_bsd_sureshot_blue.jpg in
Level Bike Space, transforms every vertex and MashBox SDK anchor into BMX Streets Frame-Local
Space (Head Tube vertical along +Y, centered at origin), verifies 2.4" tire clearance & vertex
budget (strictly <= 18,000 Unity vertices), and exports:
  - dab_safeshot_master.blend                         (full Blender 5.3 master source file)
  - fbx/BMX_Frame_DAB_Safeshot.fbx                    (single clean mesh <= 18,000 Unity verts)
  - textures/dab_safeshot_blue_alb.png                (1024x1024 RGB Deep Dark Navy-Royal Blue / Dunkelblau)
  - textures/dab_safeshot_nrm.png                     (1024x1024 RGB anti-shimmer powder-coat + emboss normal)
  - textures/dab_safeshot_mask.png                    (512x512 RGBA HDRP MaskMap)
  - icons/BMX_Frame_DAB_Safeshot_Blue_Icon.png        (512x512 RGBA crisp transparent studio shop icon)
  - output/dab_safeshot_gauntlet.png                  (6-panel 1:1 visual verification sheet)
  - output/DabSafeshotFramePack_cover_1920x1080.png   (1920x1080 mod.io studio cover)
  - output/anchors_unity.json                         (exact Unity Frame-Local anchors)

Coordinate Convention (Mathematically Proven for Blender 5.3 -> Unity FBX):
  - u2b(x, y, z) = Vector((x, z, y))
  - Export FBX with axis_forward='Z', axis_up='Y', bake_space_transform=True:
      Blender (x, z, y) -> FBX (-x, y, z) -> Unity FBX X-flip -> Unity (+x, +y, +z)!
  - Result: Zero mirroring! Right side (+X) in Blender IS Right side (+X) in Unity,
    and embossed DAB badges/stamps read identically left-to-right in Blender & Unity.
"""

from __future__ import annotations

import base64
import json
import math
import os
import zlib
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
ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\dab-safeshot-frame")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Exact Real-World 21.0" BSD Sureshot / DAB Safeshot Geometry (Meters, Level Bike Space)
#   Origin = BB center (0, 0, 0), +Y up, +Z forward, +X right.
#   Specs: 21.0" TT, 75.0 deg HT, 71.0 deg ST, 13.4" CS, 9.0" standover, 11.5" BB height.
# ---------------------------------------------------------------------------
IN = 0.0254
TT_EFF = 21.0 * IN                   # 0.53340 m effective top tube
HTA_DEG = 75.0                       # Published BSD Sureshot head tube angle
STA_DEG = 71.0                       # Published BSD Sureshot seat tube angle
TILT_DEG = 90.0 - HTA_DEG            # +15.0 deg around +X brings HT to +Y vertical
SEAT_ROT_DEG = -(HTA_DEG - STA_DEG)  # -4.0 deg relative to vertical HT
CS_LEN = 13.4 * IN                   # 0.34036 m chainstay length (snappy trails/all-around w/ 2.4" clearance)
BB_HEIGHT = 11.5 * IN                # 0.29210 m BB height
WHEEL_R = 0.262                      # Real 20" x 2.40" wheel radius
VANILLA_TIRE_R = 0.2687              # BMX Streets Bmx_Tire_Vanilla_Bean.fbx outer radius for clearance check
BB_RISE = BB_HEIGHT - WHEEL_R        # +0.03010 m above rear axle

HT_LEN = 0.116                       # 116 mm CNC hourglass integrated head tube
HT_HALF = HT_LEN * 0.5               # 0.0580 m

HT_DIR = (0.0, math.sin(math.radians(HTA_DEG)), -math.cos(math.radians(HTA_DEG)))
ST_DIR = (0.0, math.sin(math.radians(STA_DEG)), -math.cos(math.radians(STA_DEG)))

BB_SRC = (0.0, 0.0, 0.0)
REAR_AXLE_SRC = (0.0, -BB_RISE, -math.sqrt(CS_LEN * CS_LEN - BB_RISE * BB_RISE))

# Dead-level with Vanilla BMX Streets fork (302.2 mm vertical axle-to-crown at 75 deg HTA)
HT_BOT_Y = -BB_RISE + 0.3022
HT_CENTER_Y = HT_BOT_Y + HT_HALF * HT_DIR[1]

# TT & DT junction positions along HT axis (matched 1:1 to user_ref01_bsd_sureshot_blue.jpg)
HT_TT_S = +0.0265                    # TT center 31.5 mm below HT top rim -> clean upper cup + external TT gusset
HT_DT_S = -0.0255                    # DT center 32.5 mm above HT bottom rim -> crisp gap + embossed DT gusset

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

# 9.0" standover geometry (238 mm BB-to-TT center along ST -> 225.0 mm vertical; +33 mm integrated invest-cast clamp)
# SeatPost_Anchor lands within 0.9 mm of stock BMX_Frame_Vanilla_Bean.fbx!
ST_TT_LEN = 0.238
ST_TOP_LEN = 0.271
ST_TT_SRC = (0.0, ST_TT_LEN * ST_DIR[1], ST_TT_LEN * ST_DIR[2])
ST_TOP_SRC = (0.0, ST_TOP_LEN * ST_DIR[1], ST_TOP_LEN * ST_DIR[2])

# Tube Radii (meters) — authentic 4130 chromoly BSD Sureshot proportions (user_ref01_bsd_sureshot_blue.jpg)
R_ST = 0.0152                        # 30.4 mm painted OD (28.6 mm chromoly + satin powder-coat)
R_TT_ST = 0.0141                     # 28.2 mm OD at ST (< R_ST so TT->ST saddle weld seats cleanly!)
R_TT_HT = 0.0158                     # 31.6 mm subtle flare toward headtube
R_DT_BB = 0.0174                     # 34.8 mm oversized chromoly OD at Mid BB
R_DT_HT = 0.0184                     # 36.8 mm subtle flare toward headtube
R_CS_FRONT = 0.0103                  # 20.6 mm OD at Mid BB
R_CS_REAR = 0.0080                   # 16.0 mm OD entering vanilla Desire invest-cast CS socket
R_SS_TOP = 0.0084                    # 16.8 mm OD at seat tube
R_SS_REAR = 0.0082                   # 16.4 mm OD entering vanilla Desire invest-cast SS socket
HUB_SPACING = 0.1034                 # 103.4 mm exact vanilla BMX Streets inner dropout spacing (+-51.7 mm flush w/ HubGuard & RearHub!)
DROPOUT_THICK = 0.0058               # 5.8 mm sleek real vanilla investment-cast dropout plate thickness (outer +-57.5 mm flush w/ Pegs!)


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
    "BB_Anchor_RotEuler": (TILT_DEG, 0.0, 0.0),
    "Seat_Anchor_RotEuler": (SEAT_ROT_DEG, 0.0, 0.0),
    "Rear_Left_Peg_Anchor_Local": (-0.0565, 0.0, 0.0),
    "Rear_Right_Peg_Anchor_Local": (0.0570, 0.0, 0.0),
    "Rear_Left_HubGuard_Anchor_Local": (-0.0517, 0.0, 0.0),
    "Rear_Right_HubGuard_Anchor_Local": (0.0517, 0.0, 0.0),
}

# ---------------------------------------------------------------------------
# Anti-Shimmer Deep Dark Blue (Dunkelblau / Navy-Royal Blue) PBR Texture Atlas
#   Calibrated to stay genuinely dark blue in bright BMX Streets outdoor HDRP daylight
#   (80,000-110,000 lux + bright sky IBL) AND studio/garage icons:
#     u = 0.00..0.42, v = 0.00..1.00 : Main Satin Powder-Coat Deep Dark Blue (Dunkelblau)
#     u = 0.42..0.60, v = 0.00..1.00 : Painted 3D TIG Weld Beads (calm dime wave + subtle dark crease AO)
#     u = 0.60..0.82, v = 0.50..1.00 : Subtle Tonal Embossed 'DAB' Headtube Badge (stealth dark blue)
#     u = 0.60..0.82, v = 0.00..0.50 : Subtle Embossed 'DAB' DT Gusset Stamp (stealth dark blue)
#     u = 0.82..0.92, v = 0.50..1.00 : Dropout Axle-Slot Metallic Edge Wear / Clamping Track
#     u = 0.82..0.92, v = 0.00..0.50 : Dark Recessed Cavities (steerer bore, BB barrel, seatpost bore, hex sockets)
#     u = 0.92..1.00, v = 0.50..1.00 : Raw CNC Machined Mid BB Bearing Seat Lips
#     u = 0.92..1.00, v = 0.00..0.50 : Dark Black-Oxide Stainless Bolts (M6 seat clamp & M4 tensioner screws)
# ---------------------------------------------------------------------------
UV_PAINT = (0.04, 0.38, 0.06, 0.94)
UV_WELD = (0.45, 0.57, 0.06, 0.94)
UV_HT_BADGE = (0.615, 0.805, 0.520, 0.980)
UV_DT_GUSSET = (0.615, 0.805, 0.020, 0.480)
UV_DROP_WEAR = (0.835, 0.905, 0.530, 0.970)
UV_DARK_CAVITY = (0.835, 0.905, 0.050, 0.450)
UV_RAW_METAL = (0.935, 0.985, 0.550, 0.950)
UV_DARK_BOLT = (0.935, 0.985, 0.050, 0.450)

# Deep Dark Navy-Royal Blue (Dunkelblau) sRGB albedo calibrated for Unity HDRP ACES outdoor daylight + Blender AgX!
# Low linear red/green reflectance keeps the chromoly powder-coat unmistakably dark blue even under 95,000+ lux
# outdoor HDRP sunlight & bright sky IBL reflections (never washes out into baby-blue/light steel blue).
BASE_BLUE_SRGB = (18 / 255.0, 40 / 255.0, 96 / 255.0)


def load_font(size: int, serif: bool = False, bold: bool = True) -> ImageFont.FreeTypeFont:
    if serif:
        candidates = [
            r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
            r"C:\Windows\Fonts\timesbd.ttf" if bold else r"C:\Windows\Fonts\times.ttf",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\impact.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\bahnschrift.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
        ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_ui_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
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


def height_to_normal_rgb(h: np.ndarray, strength: float = 2.4) -> np.ndarray:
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


def make_smooth_powder_grain(h: int, w: int, seed: int = 42) -> np.ndarray:
    """Anti-shimmer low-pass filtered powder-coat micro-undulation (ZERO 1-pixel sparkle!)."""
    rng = np.random.default_rng(seed)
    coarse = rng.normal(0.0, 1.0, (h // 4, w // 4)).astype(np.float32)
    im_c = Image.fromarray(np.clip(coarse * 42.0 + 128.0, 0, 255).astype(np.uint8), mode="L")
    im_up = im_c.resize((w, h), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(radius=2.2))
    g1 = (np.asarray(im_up, dtype=np.float32) / 255.0) - 0.5

    med = rng.normal(0.0, 1.0, (h // 8, w // 8)).astype(np.float32)
    im_m = Image.fromarray(np.clip(med * 42.0 + 128.0, 0, 255).astype(np.uint8), mode="L")
    im_m_up = im_m.resize((w, h), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(radius=4.0))
    g2 = (np.asarray(im_m_up, dtype=np.float32) / 255.0) - 0.5
    return g1 * 0.65 + g2 * 0.35


def generate_all_textures() -> None:
    """Generate 1024x1024 RGB Albedo, 1024x1024 RGB Anti-Shimmer Normal, 512x512 RGBA HDRP MaskMap."""
    S = 1024

    px0, py0, px1, py1 = uv_rect_to_px(S, 0.00, 0.42, 0.00, 1.00)
    wx0, wy0, wx1, wy1 = uv_rect_to_px(S, 0.42, 0.60, 0.00, 1.00)
    hx0, hy0, hx1, hy1 = uv_rect_to_px(S, 0.60, 0.82, 0.50, 1.00)  # HT embossed DAB badge
    gx0, gy0, gx1, gy1 = uv_rect_to_px(S, 0.60, 0.82, 0.00, 0.50)  # DT gusset embossed DAB stamp
    rx0, ry0, rx1, ry1 = uv_rect_to_px(S, 0.82, 0.92, 0.50, 1.00)  # Dropout clamping wear
    dx0, dy0, dx1, dy1 = uv_rect_to_px(S, 0.82, 0.92, 0.00, 0.50)  # Dark cavities
    mx0, my0, mx1, my1 = uv_rect_to_px(S, 0.92, 1.00, 0.50, 1.00)  # Raw CNC Mid BB bearing lip
    bx0, by0, bx1, by1 = uv_rect_to_px(S, 0.92, 1.00, 0.00, 0.50)  # Black-oxide hardware bolts

    # Smooth anti-shimmer powder-coat grain field
    grain = make_smooth_powder_grain(S, S, seed=2026)

    # --- 1. Height Map -> 1024x1024 Calm Anti-Shimmer Normal Map ---
    h_map = np.full((S, S), 0.50, dtype=np.float32)

    # Subtle satin powder-coat orange-peel undulation on paint regions (gentle, silky, anti-shimmer!)
    h_map[py0:py1, px0:px1] += grain[py0:py1, px0:px1] * 0.040
    h_map[hy0:hy1, hx0:hx1] += grain[hy0:hy1, hx0:hx1] * 0.030
    h_map[gy0:gy1, gx0:gx1] += grain[gy0:gy1, gx0:gx1] * 0.030
    h_map[ry0:ry1, rx0:rx1] += grain[ry0:ry1, rx0:rx1] * 0.032

    # Painted TIG weld stack-of-dimes wave (calm low-frequency ripples)
    wy_g, wx_g = np.mgrid[wy0:wy1, wx0:wx1].astype(np.float32)
    dimes = 0.5 + 0.5 * np.sin((wx_g - wx0) * 0.24 + np.sin((wy_g - wy0) * 0.032) * 0.95)
    edge_v = np.sin(np.clip((wy_g - wy0) / max(1.0, (wy1 - wy0 - 1)), 0.0, 1.0) * math.pi)
    h_map[wy0:wy1, wx0:wx1] = 0.50 + (dimes - 0.5) * 0.085 * (0.45 + 0.55 * edge_v) + grain[wy0:wy1, wx0:wx1] * 0.015

    # --- Embossed 'DAB' Headtube Badge (stealth tonal steel-blue relief!) ---
    bw, bh = hx1 - hx0, hy1 - hy0
    ht_emb = Image.new("L", (bw, bh), 128)
    d_ht = ImageDraw.Draw(ht_emb)
    pad_x, pad_y = int(bw * 0.11), int(bh * 0.11)
    d_ht.rounded_rectangle([pad_x, pad_y, bw - pad_x, bh - pad_y], radius=34, fill=112, outline=208, width=8)
    d_ht.rounded_rectangle([pad_x + 12, pad_y + 12, bw - pad_x - 12, bh - pad_y - 12], radius=24, outline=72, width=4)
    cx_b, cy_b = bw // 2, bh // 2
    d_ht.rounded_rectangle([pad_x + 22, cy_b - 82, bw - pad_x - 22, cy_b - 70], radius=5, fill=215)
    d_ht.rounded_rectangle([pad_x + 22, cy_b + 70, bw - pad_x - 22, cy_b + 82], radius=5, fill=215)
    f_dab_ht = load_font(74, serif=False, bold=True)
    bbox = d_ht.textbbox((0, 0), "DAB", font=f_dab_ht)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d_ht.text((cx_b - tw // 2 - bbox[0], cy_b - th // 2 - bbox[1] - 2), "DAB", fill=242, font=f_dab_ht)
    ht_emb_soft = ht_emb.filter(ImageFilter.GaussianBlur(radius=1.8))
    ht_rel = (np.asarray(ht_emb_soft, dtype=np.float32) / 255.0) - 0.50
    h_map[hy0:hy1, hx0:hx1] += ht_rel * 0.72

    # --- Embossed 'DAB' Down-Tube Gusset Stamp (authentic BSD Sureshot style, crisp aspect ratio!) ---
    gw, gh = gx1 - gx0, gy1 - gy0
    dt_emb = Image.new("L", (gw, gh), 128)
    d_dt = ImageDraw.Draw(dt_emb)
    gp_x, gp_y = int(gw * 0.14), int(gh * 0.16)
    d_dt.rounded_rectangle([gp_x, gp_y, gw - gp_x, gh - gp_y], radius=26, fill=92, outline=186, width=7)
    # Render 'DAB' cleanly oriented along the gusset face (horizontal across gusset width, proportional to ~28x58mm face!)
    f_dab_dt = load_font(78, serif=False, bold=True)
    txt_im = Image.new("L", (300, 140), 0)
    d_txt = ImageDraw.Draw(txt_im)
    tb = d_txt.textbbox((0, 0), "DAB", font=f_dab_dt)
    ttw, tth = tb[2] - tb[0], tb[3] - tb[1]
    d_txt.text((150 - ttw // 2 - tb[0], 70 - tth // 2 - tb[1]), "DAB", fill=255, font=f_dab_dt)
    # Physical gusset UV aspect is ~width(30mm) x length(58mm) while tile is 225x512 -> scale nicely upright (no squish!)
    txt_scaled = txt_im.resize((int(gw * 0.68), int(gh * 0.24)), Image.Resampling.LANCZOS)
    rw_t, rh_t = txt_scaled.size
    paste_x = (gw - rw_t) // 2
    paste_y = (gh - rh_t) // 2 - int(gh * 0.04)
    dt_emb.paste(Image.new("L", (rw_t, rh_t), 240), (paste_x, paste_y), mask=txt_scaled)
    # Small accent bars above & below DAB inside stamped pocket
    d_dt.rounded_rectangle([gp_x + 18, paste_y - 24, gw - gp_x - 18, paste_y - 14], radius=4, fill=198)
    d_dt.rounded_rectangle([gp_x + 18, paste_y + rh_t + 14, gw - gp_x - 18, paste_y + rh_t + 24], radius=4, fill=198)
    dt_emb_soft = dt_emb.filter(ImageFilter.GaussianBlur(radius=1.8))
    dt_rel = (np.asarray(dt_emb_soft, dtype=np.float32) / 255.0) - 0.50
    h_map[gy0:gy1, gx0:gx1] += dt_rel * 0.68

    # --- Dropout Axle-Nut Clamping Track Wear (subtle metallic rub rings + fine radial scratches) ---
    ry_g, rx_g = np.mgrid[ry0:ry1, rx0:rx1].astype(np.float32)
    u_drop = (rx_g - rx0) / max(1.0, (rx1 - rx0 - 1))
    v_drop = (ry_g - ry0) / max(1.0, (ry1 - ry0 - 1))
    # Subtle axle-washer scuff ring concentrated near center of clamping band
    dist_c = np.sqrt(((u_drop - 0.50) * 1.45) ** 2 + ((v_drop - 0.52) * 1.15) ** 2)
    wear_ring = np.exp(-((dist_c - 0.24) / 0.14) ** 2) * 0.72 + np.exp(-(dist_c / 0.18) ** 2) * 0.40
    # Subtle edge rub on top/bottom bevel strip
    edge_rub = np.clip((np.abs(u_drop - 0.5) - 0.34) * 3.2, 0.0, 1.0) * 0.35
    wear_mask = np.clip((wear_ring + edge_rub) * (0.78 + 0.45 * grain[ry0:ry1, rx0:rx1]), 0.0, 0.85)
    h_map[ry0:ry1, rx0:rx1] -= wear_mask * 0.035

    # --- Raw CNC Mid BB Inner Bearing Lip (fine machined radial lathe grooves) ---
    my_g, _ = np.mgrid[my0:my1, mx0:mx1].astype(np.float32)
    h_map[my0:my1, mx0:mx1] = 0.50 + np.sin(my_g * 0.45) * 0.016

    h_blur = np.asarray(
        Image.fromarray(np.clip(h_map * 255.0, 0, 255).astype(np.uint8), mode="L").filter(
            ImageFilter.GaussianBlur(radius=0.8)
        ),
        dtype=np.float32,
    ) / 255.0
    nrm_rgb = height_to_normal_rgb(h_blur, strength=2.6)
    Image.fromarray(nrm_rgb, mode="RGB").save(TEX_DIR / "dab_safeshot_nrm.png")

    # --- 2. HDRP Mask Map (512x512 RGBA: R=Metallic, G=AO, B=Detail, A=Smoothness) ---
    # Calibrated for MG_Vehicle with MetallicRemap=[0.0, 0.94], SmoothnessRemap=[0.12, 0.76]:
    #   Main satin powder-coat: mask_R = 0.09 -> effective metallic = 0.085 (low so sky IBL never washes blue to silver!)
    #   Main satin powder-coat: mask_A = 0.65 -> effective smoothness = 0.12 + 0.65 * 0.64 = 0.536 (target 0.50..0.58!)
    metal = np.full((S, S), 0.09, dtype=np.float32)
    ao = np.full((S, S), 0.99, dtype=np.float32)
    smooth = np.full((S, S), 0.65, dtype=np.float32)

    # Subtle satin powder-coat variation (soft, anti-shimmer!)
    smooth[py0:py1, px0:px1] = np.clip(0.65 + grain[py0:py1, px0:px1] * 0.06, 0.58, 0.71)

    # Painted TIG weld beads: deep dark blue with subtle darker dime-valley crease AO
    metal[wy0:wy1, wx0:wx1] = 0.09
    smooth[wy0:wy1, wx0:wx1] = 0.61
    ao[wy0:wy1, wx0:wx1] = 0.81 + 0.16 * dimes

    # Embossed DAB Headtube Badge (subtle tonal dark-blue satin contrast & ambient shadow in stamped recess)
    metal[hy0:hy1, hx0:hx1] = 0.10
    ao[hy0:hy1, hx0:hx1] = np.clip(0.94 + ht_rel * 0.36, 0.76, 1.00)
    smooth[hy0:hy1, hx0:hx1] = np.clip(0.64 + ht_rel * 0.24, 0.50, 0.74)

    # Embossed DAB DT Gusset Stamp
    metal[gy0:gy1, gx0:gx1] = 0.10
    ao[gy0:gy1, gx0:gx1] = np.clip(0.93 + dt_rel * 0.36, 0.76, 1.00)
    smooth[gy0:gy1, gx0:gx1] = np.clip(0.63 + dt_rel * 0.22, 0.50, 0.73)

    # Dropout axle-slot clamping track wear (bare steel peek-through on clamping ring)
    metal[ry0:ry1, rx0:rx1] = np.clip(0.09 + wear_mask * 0.78, 0.09, 0.82)
    smooth[ry0:ry1, rx0:rx1] = np.clip(0.64 + wear_mask * 0.16, 0.58, 0.78)
    ao[ry0:ry1, rx0:rx1] = np.clip(0.97 - wear_mask * 0.08, 0.85, 0.99)

    # Pitch-dark recessed inner cavities (headtube bore, Mid BB inner barrel, seatpost bore, hex sockets)
    metal[dy0:dy1, dx0:dx1] = 0.08
    smooth[dy0:dy1, dx0:dx1] = 0.05
    ao[dy0:dy1, dx0:dx1] = 0.24

    # Raw CNC machined Mid BB inner bearing seat lips
    metal[my0:my1, mx0:mx1] = 0.96
    smooth[my0:my1, mx0:mx1] = 0.92
    ao[my0:my1, mx0:mx1] = 0.96

    # Dark black-oxide stainless M6 clamp binder bolt & M4 chain tensioner screws
    metal[by0:by1, bx0:bx1] = 0.90
    smooth[by0:by1, bx0:bx1] = 0.72
    ao[by0:by1, bx0:bx1] = 0.94

    Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(
        TEX_DIR / "dab_safeshot_mask.png"
    )

    # --- 3. 1024x1024 RGB Albedo Map (zero alpha -> crisp DXT1 ~0.667 MB) ---
    base = np.array(BASE_BLUE_SRGB, dtype=np.float32)
    dark_cavity = np.array([12 / 255.0, 14 / 255.0, 18 / 255.0], dtype=np.float32)
    dark_bolt = np.array([44 / 255.0, 48 / 255.0, 56 / 255.0], dtype=np.float32)
    raw_steel = np.array([178 / 255.0, 185 / 255.0, 194 / 255.0], dtype=np.float32)
    wear_steel = np.array([148 / 255.0, 158 / 255.0, 170 / 255.0], dtype=np.float32)

    alb = np.broadcast_to(base[None, None, :], (S, S, 3)).copy()
    # Very subtle organic powder-coat tonal depth (no loud noise)
    alb[py0:py1, px0:px1] = np.clip(
        base[None, None, :] * (1.0 + grain[py0:py1, px0:px1, None] * 0.045),
        0.02,
        0.96,
    )
    # TIG welds: subtle darker crease shading underneath deep dark blue powder-coat
    alb[wy0:wy1, wx0:wx1] = np.clip(
        base[None, None, :] * (0.88 + 0.12 * dimes[..., None]),
        0.02,
        0.96,
    )
    # Embossed DAB Headtube Badge: pure stealth tonal dark-blue (crisp dark recess & subtle ridge highlight, never pale)
    alb[hy0:hy1, hx0:hx1] = np.clip(
        base[None, None, :] * (0.98 + ht_rel[..., None] * 0.36),
        0.02,
        0.96,
    )
    # Embossed DAB DT Gusset Stamp: pure stealth tonal dark-blue
    alb[gy0:gy1, gx0:gx1] = np.clip(
        base[None, None, :] * (0.98 + dt_rel[..., None] * 0.36),
        0.02,
        0.96,
    )
    # Dropout clamping wear: realistic axle-washer satin steel rub blended into deep dark blue
    wm3 = wear_mask[..., None] * 0.32
    alb[ry0:ry1, rx0:rx1] = np.clip(base[None, None, :] * (1.0 - wm3) + wear_steel[None, None, :] * wm3, 0.02, 0.96)
    # Dark inner cavities
    alb[dy0:dy1, dx0:dx1] = dark_cavity
    # Raw machined Mid BB inner bearing lips
    alb[my0:my1, mx0:mx1] = raw_steel * (0.96 + 0.04 * np.sin(my_g * 0.6)[..., None])
    # Dark black-oxide hardware bolts
    alb[by0:by1, bx0:bx1] = dark_bolt

    Image.fromarray(np.clip(alb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
        TEX_DIR / "dab_safeshot_blue_alb.png"
    )
    print("[DabSafeshot] Generated PBR maps: blue_alb (1024 RGB), nrm (1024 RGB), mask (512 RGBA)")


# ---------------------------------------------------------------------------
# Geometry Utilities: Hourglass Profile, Lofting, Saddle Welds & Extrusions
# ---------------------------------------------------------------------------
def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def ht_outer_radius(s: float) -> float:
    """Authentic CNC hourglass integrated headtube outer radius profile (116 mm tall).

    s in [-HT_HALF, +HT_HALF] = [-0.0580, +0.0580]:
      - Chamfered top bearing cup rim (44.0 mm lip flushing into vanilla headset -> 46.4 mm OD cup)
      - Machined hourglass waist (~41.4 mm OD center barrel) with subtle machined step transitions
      - Flared lower bearing cup (~47.6 mm OD) with crisp lower rim chamfer
    """
    r_waist = 0.0207 - 0.0002 * math.cos(min(1.0, abs(s) / 0.028) * math.pi * 0.5)
    # Upper machined cup flare (+0.029 -> +0.046)
    if s > 0.029:
        k_up = _smoothstep(0.029, 0.0465, s)
        r = r_waist + (0.0232 - r_waist) * k_up
        # Subtle machined ring step near top bearing cup shoulder
        if 0.042 < s < 0.047:
            r += 0.00025 * math.sin((s - 0.042) / 0.005 * math.pi)
        if s > HT_HALF - 0.0020:
            k_ch = _smoothstep(HT_HALF - 0.0020, HT_HALF, s)
            r -= 0.0012 * k_ch
        return r
    # Lower machined cup flare (-0.027 -> -0.046)
    if s < -0.027:
        k_dn = _smoothstep(-0.027, -0.0465, s)
        r = r_waist + (0.0238 - r_waist) * k_dn
        if -0.047 < s < -0.042:
            r += 0.00025 * math.sin((-s - 0.042) / 0.005 * math.pi)
        if s < -HT_HALF + 0.0020:
            k_ch = _smoothstep(-HT_HALF + 0.0020, -HT_HALF, s)
            r -= 0.0012 * k_ch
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
    radii_side: Optional[List[float]] = None,
    miter_start_cyl: Optional[Tuple[Tuple[float, float, float], Tuple[float, float, float], float]] = None,
    miter_end_cyl: Optional[Tuple[Tuple[float, float, float], Tuple[float, float, float], float]] = None,
) -> None:
    """Lofted circular/ovalized tube with optional true fish-mouth cylinder mitering at start/end!

    miter_*_cyl = (parent_origin_lvl, parent_axis_lvl, target_radius): projects the start/end ring
    along the tube tangent onto the parent cylinder's outer wall so tubes NEVER poke inside hollow
    Mid BB or Headtube bearing bores!
    """
    n = len(points_lvl)
    pts_b = [lvl2b(p) for p in points_lvl]
    uh_b = uvec(*lvl_dir_to_frame(up_hint_lvl)).normalized()

    cum_len = [0.0]
    for i in range(1, n):
        cum_len.append(cum_len[-1] + (pts_b[i] - pts_b[i - 1]).length)
    total_len = max(1e-6, cum_len[-1])

    def _project_pt_to_cyl(pt: Vector, move_dir: Vector, cyl_o: Vector, cyl_a: Vector, cyl_r: float) -> Vector:
        rel = pt - cyl_o
        rel_p = rel - cyl_a * rel.dot(cyl_a)
        d_p = move_dir - cyl_a * move_dir.dot(cyl_a)
        A = d_p.dot(d_p)
        B = 2.0 * rel_p.dot(d_p)
        C = rel_p.dot(rel_p) - cyl_r * cyl_r
        if A > 1e-8:
            disc = B * B - 4.0 * A * C
            if disc >= 0.0:
                s1 = (-B + math.sqrt(disc)) / (2.0 * A)
                s2 = (-B - math.sqrt(disc)) / (2.0 * A)
                # Pick root closest to 0 that lands on the tube side (smallest |s| or positive along move_dir)
                s_best = s1 if abs(s1) < abs(s2) else s2
                cand = pt + move_dir * s_best
                # Ensure radial distance >= cyl_r - 0.0002
                rc = (cand - cyl_o)
                rc_p = rc - cyl_a * rc.dot(cyl_a)
                if rc_p.length >= cyl_r * 0.96:
                    return cand
        # Fallback: push radially out to cyl_r
        if rel_p.length > 1e-6:
            return cyl_o + cyl_a * rel.dot(cyl_a) + rel_p.normalized() * cyl_r
        return pt

    rings = []
    tang0 = (pts_b[1] - pts_b[0]).normalized()
    tang_end = (pts_b[-1] - pts_b[-2]).normalized()
    b1, b2 = _frame_from_tangent(tang0, up_hint=uh_b)
    prev_t = tang0
    for i in range(n):
        if i == 0:
            tang = tang0
        elif i == n - 1:
            tang = tang_end
        else:
            tang = (pts_b[i + 1] - pts_b[i - 1]).normalized()
        if i > 0:
            rot_q = prev_t.rotation_difference(tang)
            b1 = (rot_q @ b1).normalized()
            b2 = tang.cross(b1).normalized()
            b1 = b2.cross(tang).normalized()
            prev_t = tang
        r_v = radii[i]
        r_h = radii_side[i] if radii_side is not None else r_v
        ring = []
        for s in range(seg):
            ang = (2.0 * math.pi * s) / seg
            co = pts_b[i] + b1 * (math.cos(ang) * r_h) + b2 * (math.sin(ang) * r_v)
            if i == 0 and miter_start_cyl is not None:
                co = _project_pt_to_cyl(co, tang0, lvl2b(miter_start_cyl[0]), uvec(*lvl_dir_to_frame(miter_start_cyl[1])).normalized(), miter_start_cyl[2])
            elif i == n - 1 and miter_end_cyl is not None:
                co = _project_pt_to_cyl(co, -tang_end, lvl2b(miter_end_cyl[0]), uvec(*lvl_dir_to_frame(miter_end_cyl[1])).normalized(), miter_end_cyl[2])
            ring.append(bm.verts.new(co))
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
    """True saddle-shaped 3D TIG weld bead projected cleanly onto the intersection of child & parent cylinders."""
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
                s_hit = -B / (2.0 * A)
        else:
            s_hit = 0.0
        pt = ray_o + ct * s_hit
        rel_hit = pt - p0
        ax_comp = pa * rel_hit.dot(pa)
        perp_hit = rel_hit - ax_comp
        if perp_hit.length > target_pr * 1.02:
            pt = p0 + ax_comp + perp_hit.normalized() * (target_pr * 1.005)
        centers.append(pt)
        radials.append(rad)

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
        seg_ctr = 0.5 * (smooth_centers[i] + smooth_centers[inext])
        for j in range(min_seg):
            jnext = (j + 1) % min_seg
            v0 = v0_w + (v1_w - v0_w) * (j / min_seg)
            v1 = v0_w + (v1_w - v0_w) * ((j + 1) / min_seg)
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.smooth = True
            f.normal_update()
            # Explicitly guarantee 100% outward-pointing normal for single-sided Unity HDRP!
            if f.normal.dot(f.calc_center_median() - seg_ctr) < 0.0:
                f.normal_flip()
            v_to_uv = {
                rings[i][j]: (u0, v0),
                rings[inext][j]: (u1, v0),
                rings[inext][jnext]: (u1, v1),
                rings[i][jnext]: (u0, v1),
            }
            for lp in f.loops:
                lp[uv_layer].uv = v_to_uv[lp.vert]


def add_ring_weld_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    center_lvl: Tuple[float, float, float],
    axis_lvl: Tuple[float, float, float],
    tube_r: float,
    bead_r: float = 0.00145,
    maj_seg: int = 20,
    min_seg: int = 8,
) -> None:
    """Clean circular 3D TIG weld bead with verified 100% outward normals for Unity HDRP."""
    c_b = lvl2b(center_lvl)
    ax_b = uvec(*lvl_dir_to_frame(axis_lvl)).normalized()
    b1, b2 = _frame_from_tangent(ax_b)
    ctrs = []
    rings = []
    for i in range(maj_seg):
        ang = 2.0 * math.pi * i / maj_seg
        rad = b1 * math.cos(ang) + b2 * math.sin(ang)
        ctr = c_b + rad * (tube_r + bead_r * 0.12)
        ctrs.append(ctr)
        ripple = 1.0 + 0.08 * math.sin(i * math.pi)
        ring = [
            bm.verts.new(
                ctr
                + rad * (math.cos(2.0 * math.pi * j / min_seg) * bead_r * ripple)
                + ax_b * (math.sin(2.0 * math.pi * j / min_seg) * bead_r * 1.15)
            )
            for j in range(min_seg)
        ]
        rings.append(ring)

    u0_w, u1_w, v0_w, v1_w = UV_WELD
    for i in range(maj_seg):
        inext = (i + 1) % maj_seg
        u0 = u0_w + (u1_w - u0_w) * (i / maj_seg)
        u1 = u0_w + (u1_w - u0_w) * ((i + 1) / maj_seg)
        seg_ctr = 0.5 * (ctrs[i] + ctrs[inext])
        for j in range(min_seg):
            jnext = (j + 1) % min_seg
            v0 = v0_w + (v1_w - v0_w) * (j / min_seg)
            v1 = v0_w + (v1_w - v0_w) * ((j + 1) / min_seg)
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.smooth = True
            f.normal_update()
            # Explicitly guarantee 100% outward-pointing normal (ZERO backface-culled slits!)
            if f.normal.dot(f.calc_center_median() - seg_ctr) < 0.0:
                f.normal_flip()
            v_to_uv = {
                rings[i][j]: (u0, v0),
                rings[inext][j]: (u1, v0),
                rings[inext][jnext]: (u1, v1),
                rings[i][jnext]: (u0, v1),
            }
            for lp in f.loops:
                lp[uv_layer].uv = v_to_uv[lp.vert]


def merge_2d_extruded_curve_into_bm(
    bm: bmesh.types.BMesh,
    uv_layer,
    splines_2d: List[List[Tuple[float, float]]],
    extrude_half: float,
    bevel_depth: float,
    bevel_res: int,
    res_u: int,
    transform_2d_to_lvl: Callable[[float, float, float], Tuple[float, float, float]],
    uv_flat: Tuple[float, float, float, float] = UV_DROP_WEAR,
    uv_bevel: Tuple[float, float, float, float] = UV_PAINT,
    smooth_faces: bool = True,
) -> int:
    """Create a sculpted 3D extruded + rounded-bevel investment-cast plate via Blender 2D Curve fill."""
    cdata = bpy.data.curves.new(name="_tmp_cast_plate", type='CURVE')
    cdata.dimensions = '2D'
    cdata.fill_mode = 'BOTH'
    cdata.extrude = extrude_half
    cdata.bevel_depth = bevel_depth
    cdata.bevel_resolution = bevel_res
    cdata.resolution_u = min(res_u, 4)

    for pts in splines_2d:
        sp = cdata.splines.new(type='POLY')
        sp.points.add(len(pts) - 1)
        for idx, (px, py) in enumerate(pts):
            sp.points[idx].co = (px, py, 0.0, 1.0)
        sp.use_cyclic_u = True

    cobj = bpy.data.objects.new("_tmp_cast_plate_obj", cdata)
    bpy.context.collection.objects.link(cobj)
    bpy.context.view_layer.update()

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = cobj.evaluated_get(depsgraph)
    tmp_mesh = bpy.data.meshes.new_from_object(eval_obj)

    tmp_bm = bmesh.new()
    tmp_bm.from_mesh(tmp_mesh)
    bmesh.ops.remove_doubles(tmp_bm, verts=tmp_bm.verts, dist=0.00022)
    bmesh.ops.dissolve_degenerate(tmp_bm, dist=0.00018, edges=tmp_bm.edges)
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

    vmap = {}
    for v in tmp_bm.verts:
        p_lvl = transform_2d_to_lvl(v.co.x, v.co.y, v.co.z)
        vmap[v.index] = bm.verts.new(lvl2b(p_lvl))

    for f in tmp_bm.faces:
        try:
            nf = bm.faces.new([vmap[v.index] for v in f.verts])
            is_flat_face = abs(f.normal.z) > 0.92
            nf.smooth = False if is_flat_face else smooth_faces
            u0, u1, v0, v1 = uv_flat if is_flat_face else uv_bevel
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
# Hero Feature 1: CNC Hourglass Integrated Headtube + Embossed DAB Medallion
# ---------------------------------------------------------------------------
def build_cnc_hourglass_headtube(bm: bmesh.types.BMesh, uv_layer) -> None:
    """Build 40-seg CNC hourglass integrated headtube with chamfered Campy 45/45 cups & sculpted DAB badge."""
    orig_b = lvl2b(HT_CENTER_SRC)
    ax_b = uvec(*lvl_dir_to_frame(HT_DIR)).normalized()
    front_raw = uvec(*lvl_dir_to_frame((0.0, 0.0, 1.0)))
    front_b = (front_raw - ax_b * front_raw.dot(ax_b)).normalized()
    vleft_b = front_b.cross(ax_b).normalized()  # +X (bike right, viewer left from front)

    N_SEG = 40
    dtheta = (2.0 * math.pi) / N_SEG

    def ht_pt(theta: float, s_val: float, r_val: float) -> Vector:
        radial = (-front_b) * math.cos(theta) + vleft_b * math.sin(theta)
        return orig_b + ax_b * s_val + radial * r_val

    def ht_radial(theta: float) -> Vector:
        return (-front_b) * math.cos(theta) + vleft_b * math.sin(theta)

    # Smooth machined outer axial station list
    outer_s = [
        -0.0580, -0.0560, -0.0510, -0.0465, -0.0440, -0.0410, -0.0355, -0.0290,
        -0.0210, -0.0110,  0.0000, +0.0110, +0.0210,
        +0.0290, +0.0355, +0.0410, +0.0440, +0.0465, +0.0510, +0.0560, +0.0580,
    ]
    outer_rings = []
    for sv in outer_s:
        rv = ht_outer_radius(sv)
        outer_rings.append([bm.verts.new(ht_pt(k * dtheta, sv, rv)) for k in range(N_SEG)])

    u0, u1, v0, v1 = UV_PAINT
    for si in range(len(outer_s) - 1):
        lv0 = v0 + (v1 - v0) * ((outer_s[si] + HT_HALF) / HT_LEN)
        lv1 = v0 + (v1 - v0) * ((outer_s[si + 1] + HT_HALF) / HT_LEN)
        for k in range(N_SEG):
            kn = (k + 1) % N_SEG
            lu0 = u0 + (u1 - u0) * (k / N_SEG)
            lu1 = u0 + (u1 - u0) * ((k + 1) / N_SEG)
            f = bm.faces.new((outer_rings[si][k], outer_rings[si][kn], outer_rings[si + 1][kn], outer_rings[si + 1][k]))
            f.smooth = True
            f.normal_update()
            if f.normal.dot(ht_radial((k + 0.5) * dtheta)) < 0:
                f.normal_flip()
            f.loops[0][uv_layer].uv = (lu0, lv0)
            f.loops[1][uv_layer].uv = (lu1, lv0)
            f.loops[2][uv_layer].uv = (lu1, lv1)
            f.loops[3][uv_layer].uv = (lu0, lv1)

    # Integrated Campy 45/45 machined bearing cups (top & bottom rims -> raw bearing seat -> dark bore)
    cup_top_prof = [
        (+0.0580, ht_outer_radius(+0.0580), UV_PAINT),
        (+0.0580, 0.0209, UV_PAINT),
        (+0.0525, 0.0209, UV_RAW_METAL),
        (+0.0470, 0.0178, UV_RAW_METAL),
        (+0.0420, 0.0160, UV_DARK_CAVITY),
        (+0.0420, 0.0150, UV_DARK_CAVITY),
    ]
    cup_bot_prof = [
        (-0.0420, 0.0150, UV_DARK_CAVITY),
        (-0.0420, 0.0160, UV_DARK_CAVITY),
        (-0.0470, 0.0178, UV_RAW_METAL),
        (-0.0525, 0.0209, UV_RAW_METAL),
        (-0.0580, 0.0209, UV_PAINT),
        (-0.0580, ht_outer_radius(-0.0580), UV_PAINT),
    ]
    for prof, join_ring, at_start in [(cup_top_prof, outer_rings[-1], True), (cup_bot_prof, outer_rings[0], False)]:
        c_rings = []
        for idx_p, (sv, rv, uvr) in enumerate(prof):
            if at_start and idx_p == 0:
                c_rings.append((join_ring, uvr))
            elif (not at_start) and idx_p == len(prof) - 1:
                c_rings.append((join_ring, uvr))
            else:
                c_rings.append(([bm.verts.new(ht_pt(k * dtheta, sv, rv)) for k in range(N_SEG)], uvr))
        for ci in range(len(c_rings) - 1):
            rA, uvA = c_rings[ci]
            rB, uvB = c_rings[ci + 1]
            use_uv = uvB if (uvA != uvB and uvB != UV_PAINT) else uvA
            sv_a, _, _ = prof[ci]
            sv_b, _, _ = prof[ci + 1]
            for k in range(N_SEG):
                kn = (k + 1) % N_SEG
                f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
                f.smooth = True
                f.normal_update()
                mid_rad = ht_radial((k + 0.5) * dtheta)
                if abs(sv_a - sv_b) < 1e-4:
                    want = ax_b if sv_a > 0 else -ax_b
                else:
                    want = -mid_rad
                if f.normal.dot(want) < 0:
                    f.normal_flip()
                set_face_uv_rect(f, uv_layer, use_uv)

    # Dark inner steerer bore cylinder connecting top & bottom cups cleanly
    bore_rings = [[bm.verts.new(ht_pt(k * dtheta, sv, 0.0150)) for k in range(N_SEG)] for sv in (-0.0420, +0.0420)]
    for k in range(N_SEG):
        kn = (k + 1) % N_SEG
        f = bm.faces.new((bore_rings[0][k], bore_rings[0][kn], bore_rings[1][kn], bore_rings[1][k]))
        f.smooth = True
        f.normal_update()
        if f.normal.dot(-ht_radial((k + 0.5) * dtheta)) < 0:
            f.normal_flip()
        set_face_uv_rect(f, uv_layer, UV_DARK_CAVITY)

    # Subtle Sculpted 3D Curved Headtube Badge Medallion (stealth tonal satin blue w/ embossed DAB!)
    # Sits centered on the dead-front waist of the headtube (theta = pi), raised ~0.95 mm with soft beveled skirt.
    # Left-to-right from front viewer (+vleft_b is viewer-left = -X_screen, -vleft_b is viewer-right):
    # theta increases from pi-span (viewer-right) to pi+span (viewer-left), so u=0 -> pi+span, u=1 -> pi-span!
    n_u_b, n_v_b = 15, 13
    half_ang = math.radians(24.0)    # ~17.3 mm arc width
    half_h = 0.0195                  # 39.0 mm height on headtube waist
    proud_badge = 0.00095

    b_outer = []
    b_skirt = []
    for iv in range(n_v_b):
        tv = iv / (n_v_b - 1)
        sv = (tv * 2.0 - 1.0) * half_h
        rv_base = ht_outer_radius(sv)
        row_o = []
        row_s = []
        for iu in range(n_u_b):
            tu = iu / (n_u_b - 1)
            # tu=0 -> viewer left (+vleft_b = theta pi+half_ang -> wait: check sign of sin(theta)!)
            # ht_radial(theta) = (-front_b)*cos(theta) + vleft_b*sin(theta)
            # At theta=pi: radial = +front_b (dead front!).
            # At theta=pi+a (a>0): sin(pi+a) = -sin(a) -> -vleft_b = -X (bike LEFT = viewer RIGHT from front!).
            # At theta=pi-a (a>0): sin(pi-a) = +sin(a) -> +vleft_b = +X (bike RIGHT = viewer LEFT from front!).
            # Therefore viewer LEFT-TO-RIGHT (u: 0 -> 1) goes from theta = pi - half_ang to pi + half_ang!
            th = math.pi + (tu * 2.0 - 1.0) * half_ang
            # Rounded pill-shield silhouette corner tuck
            sx = abs(tu * 2.0 - 1.0)
            sy = abs(tv * 2.0 - 1.0)
            edge_dist = max(0.0, 1.0 - max(sx ** 5, sy ** 5))
            bevel_k = min(1.0, (1.0 - max(sx, sy)) / 0.14)
            r_top = rv_base + proud_badge * (0.25 + 0.75 * math.sqrt(max(0.0, bevel_k)))
            # Slightly pull extreme corner points inward into rounded pill contour
            corner_r = math.hypot(max(0.0, sx - 0.68), max(0.0, sy - 0.72))
            if corner_r > 0.28:
                shrink = 0.28 / corner_r
                sx_n = 0.68 + (sx - 0.68) * shrink
                sy_n = 0.72 + (sy - 0.72) * shrink
                th = math.pi + math.copysign(sx_n, tu * 2.0 - 1.0) * half_ang
                sv_adj = math.copysign(sy_n, tv * 2.0 - 1.0) * half_h
                rv_base = ht_outer_radius(sv_adj)
                r_top = rv_base + proud_badge * 0.25
            else:
                sv_adj = sv
            row_o.append((bm.verts.new(ht_pt(th, sv_adj, r_top)), tu, tv))
            row_s.append(bm.verts.new(ht_pt(th, sv_adj, rv_base - 0.00025)))
        b_outer.append(row_o)
        b_skirt.append(row_s)

    bu0, bu1, bv0, bv1 = UV_HT_BADGE
    for iv in range(n_v_b - 1):
        for iu in range(n_u_b - 1):
            v00, u00, w00 = b_outer[iv][iu]
            v10, u10, w10 = b_outer[iv][iu + 1]
            v11, u11, w11 = b_outer[iv + 1][iu + 1]
            v01, u01, w01 = b_outer[iv + 1][iu]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            f.normal_update()
            if f.normal.dot(front_b) < 0:
                f.normal_flip()
                uvs_f = [(bu0 + (bu1 - bu0) * u00, bv0 + (bv1 - bv0) * w00),
                         (bu0 + (bu1 - bu0) * u01, bv0 + (bv1 - bv0) * w01),
                         (bu0 + (bu1 - bu0) * u11, bv0 + (bv1 - bv0) * w11),
                         (bu0 + (bu1 - bu0) * u10, bv0 + (bv1 - bv0) * w10)]
                # Re-assign UVs cleanly by vertex correspondence after flip
                v_to_uv = {
                    v00: (bu0 + (bu1 - bu0) * u00, bv0 + (bv1 - bv0) * w00),
                    v10: (bu0 + (bu1 - bu0) * u10, bv0 + (bv1 - bv0) * w10),
                    v11: (bu0 + (bu1 - bu0) * u11, bv0 + (bv1 - bv0) * w11),
                    v01: (bu0 + (bu1 - bu0) * u01, bv0 + (bv1 - bv0) * w01),
                }
                for lp in f.loops:
                    lp[uv_layer].uv = v_to_uv[lp.vert]
            else:
                v_to_uv = {
                    v00: (bu0 + (bu1 - bu0) * u00, bv0 + (bv1 - bv0) * w00),
                    v10: (bu0 + (bu1 - bu0) * u10, bv0 + (bv1 - bv0) * w10),
                    v11: (bu0 + (bu1 - bu0) * u11, bv0 + (bv1 - bv0) * w11),
                    v01: (bu0 + (bu1 - bu0) * u01, bv0 + (bv1 - bv0) * w01),
                }
                for lp in f.loops:
                    lp[uv_layer].uv = v_to_uv[lp.vert]

    # Beveled perimeter skirt sealing the 3D badge into the headtube wall
    perim_pairs = []
    for iu in range(n_u_b - 1):
        perim_pairs.append((b_outer[0][iu][0], b_outer[0][iu + 1][0], b_skirt[0][iu + 1], b_skirt[0][iu], -ax_b))
        perim_pairs.append((b_outer[-1][iu + 1][0], b_outer[-1][iu][0], b_skirt[-1][iu], b_skirt[-1][iu + 1], +ax_b))
    for iv in range(n_v_b - 1):
        perim_pairs.append((b_outer[iv + 1][0][0], b_outer[iv][0][0], b_skirt[iv][0], b_skirt[iv + 1][0], +vleft_b))
        perim_pairs.append((b_outer[iv][-1][0], b_outer[iv + 1][-1][0], b_skirt[iv + 1][-1], b_skirt[iv][-1], -vleft_b))
    for p0, p1, p2, p3, want_n in perim_pairs:
        f = bm.faces.new((p0, p1, p2, p3))
        f.smooth = True
        f.normal_update()
        if f.normal.dot(want_n) < 0:
            f.normal_flip()
        set_face_uv_rect(f, uv_layer, UV_PAINT)


# ---------------------------------------------------------------------------
# Hero Feature 2: Sculpted External Weld-On Gussets (TT top + Embossed DAB DT!)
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
    uv_face: Tuple[float, float, float, float] = UV_PAINT,
) -> None:
    """Sculpted stamped external weld-on chromoly gusset with optional embossed UV stamp."""
    n_u = 16
    n_a = 17
    t_dir = uvec(*lvl_dir_to_frame(away_dir_lvl)).normalized()
    uh_b = uvec(*lvl_dir_to_frame((0.0, 1.0, 0.0))).normalized()
    up_perp = (uh_b - t_dir * uh_b.dot(t_dir)).normalized()
    side_axis = t_dir.cross(up_perp).normalized()
    center_dir = up_perp if on_top else -up_perp

    # Start cleanly OUTSIDE the headtube outer wall (ZERO penetration into hollow bearing cups!)
    start_b = lvl2b(ht_junction_lvl) + t_dir * 0.0235
    outer_rows = []
    inner_rows = []
    for i in range(n_u):
        t = i / (n_u - 1)
        span_rad = math.radians(span_deg) * math.pow(max(0.05, 1.0 - 0.88 * (t ** 2.3)), 0.50)
        proud = proud_max * (1.0 - 0.36 * (t ** 1.5)) + 0.0006
        flare = ht_flare * math.pow(max(0.0, 1.0 - t / 0.34), 2.0)
        p_c = start_b + t_dir * (t * gus_len)
        row_o = []
        row_i = []
        for j in range(n_a):
            s = (j / (n_a - 1)) * 2.0 - 1.0
            ang = s * span_rad
            edge_k = math.cos(s * math.pi * 0.5) ** 0.24
            r_o = tube_r + proud * edge_k + flare * (0.4 + 0.6 * math.cos(ang))
            r_i = tube_r - 0.0006
            radial = center_dir * math.cos(ang) + side_axis * math.sin(ang)
            row_o.append((bm.verts.new(p_c + radial * r_o), j / (n_a - 1), t))
            row_i.append(bm.verts.new(p_c + radial * r_i))
        outer_rows.append(row_o)
        inner_rows.append(row_i)

    u0, u1, v0, v1 = uv_face
    for i in range(n_u - 1):
        for j in range(n_a - 1):
            v00, s00, t00 = outer_rows[i][j]
            v01, s01, t01 = outer_rows[i][j + 1]
            v11, s11, t11 = outer_rows[i + 1][j + 1]
            v10, s10, t10 = outer_rows[i + 1][j]
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            f.normal_update()
            if f.normal.dot(center_dir) < -0.15:
                f.normal_flip()
            v_to_uv = {
                v00: (u0 + (u1 - u0) * s00, v0 + (v1 - v0) * (1.0 - t00)),
                v01: (u0 + (u1 - u0) * s01, v0 + (v1 - v0) * (1.0 - t01)),
                v11: (u0 + (u1 - u0) * s11, v0 + (v1 - v0) * (1.0 - t11)),
                v10: (u0 + (u1 - u0) * s10, v0 + (v1 - v0) * (1.0 - t10)),
            }
            for lp in f.loops:
                lp[uv_layer].uv = v_to_uv[lp.vert]

    # Front weld cap sealing gusset cleanly onto headtube outer surface
    for j in range(n_a - 1):
        f = bm.faces.new((outer_rows[0][j][0], inner_rows[0][j], inner_rows[0][j + 1], outer_rows[0][j + 1][0]))
        f.smooth = False
        f.normal_update()
        if f.normal.dot(-t_dir) < 0:
            f.normal_flip()
        set_face_uv_rect(f, uv_layer, UV_WELD)

    # Perimeter beveled weld seam around gusset edges
    for i in range(n_u - 1):
        for fverts, side_sign in [
            ((inner_rows[i][0], outer_rows[i][0][0], outer_rows[i + 1][0][0], inner_rows[i + 1][0]), -1.0),
            ((outer_rows[i][-1][0], inner_rows[i][-1], inner_rows[i + 1][-1], outer_rows[i + 1][-1][0]), +1.0),
        ]:
            f = bm.faces.new(fverts)
            f.smooth = False
            f.normal_update()
            if f.normal.dot(side_axis * side_sign) < 0:
                f.normal_flip()
            set_face_uv_rect(f, uv_layer, UV_WELD)
    for j in range(n_a - 1):
        f = bm.faces.new((outer_rows[-1][j][0], outer_rows[-1][j + 1][0], inner_rows[-1][j + 1], inner_rows[-1][j]))
        f.smooth = False
        f.normal_update()
        if f.normal.dot(t_dir) < 0:
            f.normal_flip()
        set_face_uv_rect(f, uv_layer, UV_WELD)


# ---------------------------------------------------------------------------
# Hero Feature 3: Sleek Real Vanilla BMX Streets Investment-Cast Dropouts
#   Exact refined investment-cast dropout mesh extracted 1:1 from finished vanilla
#   BMX Streets frame `vanillabmxframes_assets_bmx_frame_metheperson_desire.bundle`
#   (311 verts / 366 clean quad-tri faces per side, zlib+base64 embedded for 100%
#   deterministic self-contained reproducibility):
#     - Compact 5.8 mm sculpted investment-cast plate (+-51.70 mm inner flush with
#       HubGuard_Anchor & vanilla RearHub, +-57.50 mm outer flush with Peg_Anchor)
#     - Sleek rounded teardrop silhouette around the open 14 mm horizontal axle slot
#     - ZERO protruding bulbous knobs/nipples, ZERO bulky step-collar rings
#     - Crease-preserving SubD-1 refinement yields glass-smooth teardrop/slot curves,
#       crisp micro-beveled edges, dead-planar clamping plates, and exact 24-vertex
#       circular CS & SS socket boundary rings bridged 1:1 to our 24-seg stays!
# ---------------------------------------------------------------------------
VANILLA_DESIRE_DROPOUT_RIGHT_B64 = (
    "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"
)


def add_vanilla_desire_dropouts(
    bm: bmesh.types.BMesh,
    uv_layer,
) -> Dict[float, Dict[str, Tuple[Vector, Vector, float, List[bmesh.types.BMVert]]]]:
    """Graft refined real vanilla BMX Streets `metheperson_desire` investment-cast left/right dropouts.

    Returns per-side (`-1.0`, `+1.0`) exact 24-vertex stay socket boundary loops in Blender Frame-Local
    space: `{side: {"cs": (ctr_lvl, dir_lvl, r_avg, loop_bm_verts), "ss": (...)}}` so the 24-seg
    chainstays and seatstays bridge 1:1 vertex-for-vertex with ZERO gaps or step collars!
    """
    payload = json.loads(zlib.decompress(base64.b64decode(VANILLA_DESIRE_DROPOUT_RIGHT_B64)).decode("utf-8"))
    raw_verts = payload["v"]  # Unity Level Bike Space rel to REAR_AXLE_SRC: (x_right, y_up, z_fwd)
    raw_faces = payload["f"]

    # Build temporary bmesh in Level Bike Space (X right, Y up, Z fwd), apply crease-preserving SubD-1
    tmp_bm = bmesh.new()
    t_vs = [tmp_bm.verts.new(Vector((x, y, z))) for x, y, z in raw_verts]
    for fidx in raw_faces:
        try:
            tmp_bm.faces.new([t_vs[i] for i in fidx])
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(tmp_bm, faces=tmp_bm.faces)
    tmp_bm.normal_update()

    # Preserve crisp investment-cast micro-bevels while smoothly curving outer teardrop & 14 mm slot
    crease_layer = tmp_bm.edges.layers.float.new("crease_edge")
    for e in tmp_bm.edges:
        if len(e.link_faces) == 2:
            f0, f1 = e.link_faces[0], e.link_faces[1]
            ang = e.calc_face_angle(0.0)
            is_flat0 = abs(f0.normal.x) > 0.985
            is_flat1 = abs(f1.normal.x) > 0.985
            if ang > math.radians(32.0):
                e[crease_layer] = 0.80
            elif is_flat0 != is_flat1 and ang > math.radians(15.0):
                e[crease_layer] = 0.55
            else:
                e[crease_layer] = 0.0
        else:
            e[crease_layer] = 0.0

    tmp_mesh = bpy.data.meshes.new("_tmp_desire_do")
    tmp_bm.to_mesh(tmp_mesh)
    tmp_bm.free()
    for p in tmp_mesh.polygons:
        p.use_smooth = True
    tmp_obj = bpy.data.objects.new("_tmp_desire_do_obj", tmp_mesh)
    bpy.context.collection.objects.link(tmp_obj)

    sd = tmp_obj.modifiers.new(name="SubD", type='SUBSURF')
    sd.levels = 1
    sd.render_levels = 1
    sd.boundary_smooth = 'ALL'
    bpy.context.view_layer.objects.active = tmp_obj
    tmp_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sd.name)
    tmp_obj.select_set(False)

    ref_bm = bmesh.new()
    ref_bm.from_mesh(tmp_obj.data)
    bmesh.ops.recalc_face_normals(ref_bm, faces=ref_bm.faces)
    ref_bm.normal_update()

    # Explicitly guarantee ref_bm normals point OUTWARD (outer flat face at x_out_plane MUST have normal.x > 0!)
    x_in_plane = HUB_SPACING * 0.5
    x_out_plane = x_in_plane + DROPOUT_THICK
    out_nx = [f.normal.x for f in ref_bm.faces if f.calc_center_median().x > x_out_plane - 0.0005 and abs(f.normal.x) > 0.9]
    if out_nx and (sum(out_nx) / len(out_nx)) < 0.0:
        for f in ref_bm.faces:
            f.normal_flip()
        ref_bm.normal_update()

    # Snap post-SubD flat clamping faces strictly onto exact inner (51.70 mm) & outer (57.50 mm) planes
    for f in ref_bm.faces:
        c = f.calc_center_median()
        if f.normal.x > 0.992 and c.x > x_out_plane - 0.0004 and c.z < 0.020:
            for v in f.verts:
                v.co.x = x_out_plane
        elif f.normal.x < -0.992 and c.x < x_in_plane + 0.0004 and c.z < 0.020:
            for v in f.verts:
                v.co.x = x_in_plane
    ref_bm.normal_update()
    ref_bm.verts.ensure_lookup_table()
    ref_bm.faces.ensure_lookup_table()
    ref_bm.verts.index_update()

    # Extract exact 24-vertex CS & SS boundary socket loops on the refined right dropout
    b_edges = [e for e in ref_bm.edges if e.is_boundary]
    vis_e = set()
    ref_loops = []
    for e in b_edges:
        if e in vis_e:
            continue
        lv = [e.verts[0], e.verts[1]]
        vis_e.add(e)
        while True:
            cur = lv[-1]
            ne = next((le for le in cur.link_edges if le.is_boundary and le not in vis_e), None)
            if ne is None:
                break
            vis_e.add(ne)
            ov = ne.other_vert(cur)
            if ov == lv[0]:
                break
            lv.append(ov)
        ctr = sum((v.co for v in lv), Vector((0.0, 0.0, 0.0))) / len(lv)
        r_avg = sum((v.co - ctr).length for v in lv) / len(lv)
        nrm = Vector((0.0, 0.0, 0.0))
        for i in range(len(lv)):
            a = lv[i].co - ctr
            b = lv[(i + 1) % len(lv)].co - ctr
            nrm += a.cross(b)
        nrm.normalize()
        if nrm.z < 0.0:
            nrm = -nrm
        ref_loops.append((ctr, nrm, r_avg, [v.index for v in lv]))

    # Sort by Y_up: lower Y is Chainstay socket, higher Y is Seatstay socket
    ref_loops.sort(key=lambda item: item[0].y)
    assert len(ref_loops) == 2 and len(ref_loops[0][3]) == 24 and len(ref_loops[1][3]) == 24, (
        f"Unexpected refined Desire dropout socket loops: {[(len(x[3]), x[0]) for x in ref_loops]}"
    )

    # Graft BOTH left (-1.0) and right (+1.0) dropouts into main frame BMesh with seamless UVs
    pu0, pu1, pv0, pv1 = UV_PAINT
    du0, du1, dv0, dv1 = UV_DROP_WEAR
    sockets: Dict[float, Dict[str, Tuple[Vector, Vector, float, List[bmesh.types.BMVert]]]] = {}

    for side in (-1.0, 1.0):
        vmap: Dict[int, bmesh.types.BMVert] = {}
        for v in ref_bm.verts:
            p_lvl = (
                REAR_AXLE_SRC[0] + side * v.co.x,
                REAR_AXLE_SRC[1] + v.co.y,
                REAR_AXLE_SRC[2] + v.co.z,
            )
            vmap[v.index] = bm.verts.new(lvl2b(p_lvl))

        for f in ref_bm.faces:
            fverts = [vmap[v.index] for v in f.verts]
            ov_list = list(f.verts)
            # Note: lvl2b(x,y,z) = (x,z,y) is a reflection (det=-1), so side=+1 reverses winding & side=-1 preserves it!
            if side > 0.0:
                fverts.reverse()
                ov_list.reverse()
            try:
                nf = bm.faces.new(fverts)
            except ValueError:
                continue

            # Mathematically verify 100% outward-pointing normal in Blender Frame-Local space (ZERO HDRP backface culling!)
            nf.normal_update()
            want_n_b = uvec(*lvl_dir_to_frame((side * f.normal.x, f.normal.y, f.normal.z))).normalized()
            if nf.normal.dot(want_n_b) < 0.0:
                nf.normal_flip()

            c_rel = f.calc_center_median()
            is_flat_out = (f.normal.x > 0.992 and c_rel.x > x_out_plane - 0.0005 and c_rel.z < 0.020)
            is_flat_in = (f.normal.x < -0.992 and c_rel.x < x_in_plane + 0.0005 and c_rel.z < 0.020)
            nf.smooth = not (is_flat_out or is_flat_in)

            # Map UVs by vertex correspondence (immune to any normal_flip loop reordering!)
            v_to_ov = {vmap[ov.index]: ov for ov in f.verts}
            if is_flat_out and c_rel.z < 0.016:
                # Map flat outer clamping plate cleanly onto UV_DROP_WEAR centered at 14 mm axle (0, 0)
                for lp in nf.loops:
                    ov = v_to_ov[lp.vert]
                    u_n = max(0.02, min(0.98, (ov.co.z + 0.022) / 0.044))
                    v_n = max(0.02, min(0.98, (ov.co.y + 0.022) / 0.044))
                    lp[uv_layer].uv = (du0 + (du1 - du0) * u_n, dv0 + (dv1 - dv0) * v_n)
            else:
                # Continuous zero-seam projection onto satin blue UV_PAINT (minimizes Unity UV-seam vert splits!)
                for lp in nf.loops:
                    ov = v_to_ov[lp.vert]
                    u_n = max(0.02, min(0.98, (ov.co.z + 0.024 + (ov.co.x - x_in_plane) * 0.35) / 0.088))
                    v_n = max(0.02, min(0.98, (ov.co.y + 0.024) / 0.076))
                    lp[uv_layer].uv = (pu0 + (pu1 - pu0) * u_n, pv0 + (pv1 - pv0) * v_n)

        side_dict: Dict[str, Tuple[Vector, Vector, float, List[bmesh.types.BMVert]]] = {}
        for key, (ctr_r, nrm_r, r_avg, idxs) in zip(("cs", "ss"), ref_loops):
            ctr_lvl = Vector((
                REAR_AXLE_SRC[0] + side * ctr_r.x,
                REAR_AXLE_SRC[1] + ctr_r.y,
                REAR_AXLE_SRC[2] + ctr_r.z,
            ))
            dir_lvl = Vector((side * nrm_r.x, nrm_r.y, nrm_r.z)).normalized()
            loop_bm_vs = [vmap[i] for i in idxs]
            side_dict[key] = (ctr_lvl, dir_lvl, r_avg, loop_bm_vs)
        sockets[side] = side_dict

    ref_bm.free()
    bpy.data.objects.remove(tmp_obj, do_unlink=True)
    bpy.data.meshes.remove(tmp_mesh)
    print(
        f"[DabSafeshot] Grafted refined vanilla Desire investment-cast dropouts: "
        f"plate={DROPOUT_THICK*1000:.1f}mm (inner=+-{x_in_plane*1000:.2f}mm, outer=+-{x_out_plane*1000:.2f}mm)"
    )
    return sockets


def add_bridged_stay_tube_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    points_lvl: List[Tuple[float, float, float]],
    radii: List[float],
    end_loop_verts: List[bmesh.types.BMVert],
    uv_rect: Tuple[float, float, float, float] = UV_PAINT,
    miter_start_cyl: Optional[Tuple[Tuple[float, float, float], Tuple[float, float, float], float]] = None,
) -> None:
    """Loft a 24-seg stay tube and weld its rear ring 1:1 vertex-for-vertex onto the dropout socket loop."""
    n_pts = len(points_lvl)
    pts_b = [lvl2b(p) for p in points_lvl]
    seg = len(end_loop_verts)

    # Orient end_loop_verts consistently around the rear tangent (pts_b[-1] - pts_b[-2])
    tang_end = (pts_b[-1] - pts_b[-2]).normalized()
    end_ctr = sum((v.co for v in end_loop_verts), Vector((0.0, 0.0, 0.0))) / seg
    loop_nrm = Vector((0.0, 0.0, 0.0))
    for i in range(seg):
        a = end_loop_verts[i].co - end_ctr
        b = end_loop_verts[(i + 1) % seg].co - end_ctr
        loop_nrm += a.cross(b)
    if loop_nrm.dot(tang_end) < 0.0:
        end_loop_verts = list(reversed(end_loop_verts))

    # Build exact angular frame at rear end so stay vertex k aligns 1:1 with end_loop_verts[k]!
    b1_end = end_loop_verts[0].co - end_ctr
    b1_end = (b1_end - tang_end * b1_end.dot(tang_end)).normalized()
    b2_end = tang_end.cross(b1_end).normalized()
    end_angles = []
    end_rads = []
    for v in end_loop_verts:
        rel = v.co - end_ctr
        x1 = rel.dot(b1_end)
        x2 = rel.dot(b2_end)
        end_angles.append(math.atan2(x2, x1))
        end_rads.append(math.hypot(x1, x2))

    # Parallel-transport frame BACKWARD from the socket loop (i = n_pts - 1 -> 0) for zero twist!
    frames = [None] * n_pts
    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = (pts_b[1] - pts_b[0]).normalized()
        elif i == n_pts - 1:
            t = tang_end
        else:
            t = (pts_b[i + 1] - pts_b[i - 1]).normalized()
        tangents.append(t)

    cur_b1, cur_b2 = b1_end, b2_end
    prev_t = tang_end
    frames[n_pts - 1] = (cur_b1, cur_b2)
    for i in range(n_pts - 2, -1, -1):
        t = tangents[i]
        rot_q = prev_t.rotation_difference(t)
        cur_b1 = (rot_q @ cur_b1).normalized()
        cur_b2 = t.cross(cur_b1).normalized()
        cur_b1 = cur_b2.cross(t).normalized()
        prev_t = t
        frames[i] = (cur_b1, cur_b2)

    def _project_pt_to_cyl(pt: Vector, move_dir: Vector, cyl_o: Vector, cyl_a: Vector, cyl_r: float) -> Vector:
        rel = pt - cyl_o
        rel_p = rel - cyl_a * rel.dot(cyl_a)
        d_p = move_dir - cyl_a * move_dir.dot(cyl_a)
        A = d_p.dot(d_p)
        B = 2.0 * rel_p.dot(d_p)
        C = rel_p.dot(rel_p) - cyl_r * cyl_r
        if A > 1e-8:
            disc = B * B - 4.0 * A * C
            if disc >= 0.0:
                s1 = (-B + math.sqrt(disc)) / (2.0 * A)
                s2 = (-B - math.sqrt(disc)) / (2.0 * A)
                s_best = s1 if abs(s1) < abs(s2) else s2
                cand = pt + move_dir * s_best
                rc = cand - cyl_o
                rc_p = rc - cyl_a * rc.dot(cyl_a)
                if rc_p.length >= cyl_r * 0.96:
                    return cand
        if rel_p.length > 1e-6:
            return cyl_o + cyl_a * rel.dot(cyl_a) + rel_p.normalized() * cyl_r
        return pt

    cum_len = [0.0]
    for i in range(1, n_pts):
        cum_len.append(cum_len[-1] + (pts_b[i] - pts_b[i - 1]).length)
    total_len = max(1e-6, cum_len[-1])

    rings: List[List[bmesh.types.BMVert]] = []
    for i in range(n_pts - 1):
        # Smoothly transition cross-section ovality near the socket (last 20% of stay) into exact socket profile
        u_prog = cum_len[i] / total_len
        sock_k = _smoothstep(0.76, 1.0, u_prog)
        b1, b2 = frames[i]
        ring = []
        for s in range(seg):
            rk = radii[i] * (1.0 - sock_k) + end_rads[s] * sock_k
            co = pts_b[i] + b1 * (math.cos(end_angles[s]) * rk) + b2 * (math.sin(end_angles[s]) * rk)
            if i == 0 and miter_start_cyl is not None:
                co = _project_pt_to_cyl(
                    co, tangents[0],
                    lvl2b(miter_start_cyl[0]),
                    uvec(*lvl_dir_to_frame(miter_start_cyl[1])).normalized(),
                    miter_start_cyl[2],
                )
            ring.append(bm.verts.new(co))
        rings.append(ring)
    # Final ring IS the exact dropout socket boundary loop (1:1 watertight weld!)
    rings.append(end_loop_verts)

    u0, u1, v0, v1 = uv_rect
    for i in range(n_pts - 1):
        t0 = cum_len[i] / total_len
        t1 = cum_len[i + 1] / total_len
        lu0 = u0 + (u1 - u0) * t0
        lu1 = u0 + (u1 - u0) * t1
        seg_ctr = 0.5 * (pts_b[i] + pts_b[i + 1])
        for s in range(seg):
            sn = (s + 1) % seg
            lv0 = v0 + (v1 - v0) * (s / seg)
            lv1 = v0 + (v1 - v0) * ((s + 1) / seg)
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            f.normal_update()
            if f.normal.dot(f.calc_center_median() - seg_ctr) < 0.0:
                f.normal_flip()
            v_to_uv = {
                rings[i][s]: (lu0, lv0),
                rings[i][sn]: (lu0, lv1),
                rings[i + 1][sn]: (lu1, lv1),
                rings[i + 1][s]: (lu1, lv0),
            }
            for lp in f.loops:
                lp[uv_layer].uv = v_to_uv[lp.vert]


# ---------------------------------------------------------------------------
# Full DAB Safeshot (BSD Sureshot) 21.0" Blue Frame Mesh Builder
# ---------------------------------------------------------------------------
def build_dab_safeshot_frame(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # =========================================================================
    # 1. CNC HOURGLASS INTEGRATED HEADTUBE + SCULPTED EMBOSSED 'DAB' MEDALLION
    # =========================================================================
    build_cnc_hourglass_headtube(bm, uv)

    # =========================================================================
    # 2. EXTERNALLY-MACHINED MID BB SHELL (73.0 mm wide, 48.6 mm collars, 46.2 mm waist, 41.2 mm ID lips!)
    # =========================================================================
    bb_profile = [
        (-0.0365, 0.0232, UV_PAINT),
        (-0.0350, 0.0243, UV_PAINT),
        (-0.0240, 0.0243, UV_PAINT),
        (-0.0205, 0.0234, UV_PAINT),
        (-0.0170, 0.0231, UV_PAINT),
        (+0.0170, 0.0231, UV_PAINT),
        (+0.0205, 0.0234, UV_PAINT),
        (+0.0240, 0.0243, UV_PAINT),
        (+0.0350, 0.0243, UV_PAINT),
        (+0.0365, 0.0232, UV_PAINT),
        # Chamfered raw CNC machined Mid BB 41.2 mm (r=0.0206) bearing press-fit lips + dark inner barrel
        (+0.0365, 0.0211, UV_RAW_METAL),
        (+0.0352, 0.0206, UV_RAW_METAL),
        (+0.0215, 0.0206, UV_RAW_METAL),
        (+0.0195, 0.0188, UV_DARK_CAVITY),
        (-0.0195, 0.0188, UV_DARK_CAVITY),
        (-0.0215, 0.0206, UV_RAW_METAL),
        (-0.0352, 0.0206, UV_RAW_METAL),
        (-0.0365, 0.0211, UV_RAW_METAL),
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
    # 3. TOP TUBE (28.2 -> 31.6 mm OD) + EXTERNAL TT WELD-ON GUSSET (NO cable guides — pure brakeless!)
    # =========================================================================
    tt_vec = Vector(HT_TT_SRC) - Vector(ST_TT_SRC)
    tt_unit = tt_vec.normalized()
    tt_pts = []
    tt_rads = []
    # End fish-mouth mitered cleanly onto HT outer wall (r=0.0200 m -> ZERO bore penetration!)
    for t in np.linspace(0.016, 0.945, 16):
        p = Vector(ST_TT_SRC) + tt_vec * float(t)
        tt_pts.append((p.x, p.y, p.z))
        tt_rads.append(R_TT_ST + (R_TT_HT - R_TT_ST) * (float(t) ** 2.0))
    add_lofted_tube_lvl(
        bm, uv, tt_pts, tt_rads, seg=28, uv_rect=UV_PAINT, cap_start=False, cap_end=False,
        miter_end_cyl=(HT_CENTER_SRC, HT_DIR, 0.0200),
    )

    # External Top-Tube Weld-On Gusset
    add_wrap_gusset_lvl(
        bm, uv,
        ht_junction_lvl=HT_TT_SRC,
        away_dir_lvl=(-tt_unit.x, -tt_unit.y, -tt_unit.z),
        tube_r=R_TT_HT,
        gus_len=0.046,
        span_deg=76.0,
        proud_max=0.0023,
        ht_flare=0.0008,
        on_top=True,
        uv_face=UV_PAINT,
    )

    # =========================================================================
    # 4. DOWN TUBE (34.8 -> 36.8 mm OD) + EXTERNAL DT WELD-ON GUSSET W/ EMBOSSED 'DAB' STAMP!
    # =========================================================================
    dt_vec = Vector(HT_DT_SRC) - Vector(BB_SRC)
    dt_unit = dt_vec.normalized()
    dt_pts = []
    dt_rads = []
    # True fish-mouth mitered onto BOTH Mid BB outer wall (r=0.0226 m) AND HT outer wall (r=0.0200 m)!
    for t in np.linspace(0.055, 0.945, 18):
        p = Vector(BB_SRC) + dt_vec * float(t)
        dt_pts.append((p.x, p.y, p.z))
        dt_rads.append(R_DT_BB + (R_DT_HT - R_DT_BB) * (float(t) ** 2.2))
    add_lofted_tube_lvl(
        bm, uv, dt_pts, dt_rads, seg=32, uv_rect=UV_PAINT, cap_start=False, cap_end=False,
        miter_start_cyl=(BB_SRC, (1.0, 0.0, 0.0), 0.0226),
        miter_end_cyl=(HT_CENTER_SRC, HT_DIR, 0.0200),
    )

    # Iconic BSD Sureshot External Down-Tube Weld-On Gusset with Subtle Embossed 'DAB' Logo Stamp!
    add_wrap_gusset_lvl(
        bm, uv,
        ht_junction_lvl=HT_DT_SRC,
        away_dir_lvl=(-dt_unit.x, -dt_unit.y, -dt_unit.z),
        tube_r=R_DT_HT,
        gus_len=0.058,
        span_deg=84.0,
        proud_max=0.0028,
        ht_flare=0.0014,
        on_top=False,
        uv_face=UV_DT_GUSSET,
    )

    # =========================================================================
    # 5. SEAT TUBE (30.4 mm OD) + INTEGRATED INVESTMENT-CAST SEATPOST CLAMP (REAR PINCH SLOT & M6 BOLT!)
    # =========================================================================
    st_pts = []
    st_rads = []
    # Fish-mouth mitered cleanly onto Mid BB outer wall (r=0.0226 m -> ZERO poke-through into silver bearing bore!)
    for s in np.linspace(0.026, ST_TOP_LEN - 0.024, 12):
        st_pts.append((0.0, float(s) * ST_DIR[1], float(s) * ST_DIR[2]))
        st_rads.append(R_ST)
    add_lofted_tube_lvl(
        bm, uv, st_pts, st_rads, seg=28, uv_rect=UV_PAINT, cap_start=False, cap_end=False,
        up_hint_lvl=(0.0, 0.0, 1.0),
        miter_start_cyl=(BB_SRC, (1.0, 0.0, 0.0), 0.0226),
    )

    # One-piece investment-cast integrated seatpost clamp with REAR-facing pinch slot (-st_fr_b) & M6 binder bolt!
    collar_s0 = ST_TOP_LEN - 0.025
    collar_s1 = ST_TOP_LEN
    st_ax_b = uvec(*lvl_dir_to_frame(ST_DIR)).normalized()
    st_fr_raw = uvec(*lvl_dir_to_frame((0.0, 0.0, 1.0)))
    st_fr_b = (st_fr_raw - st_ax_b * st_fr_raw.dot(st_ax_b)).normalized()  # FORWARD (+Z) perp to ST
    st_bk_b = -st_fr_b                                                      # REAR (-Z) perp to ST (slot side!)
    st_rt_b = st_fr_b.cross(st_ax_b).normalized()                           # +X (bike right)
    st_orig_b = lvl2b(BB_SRC)

    slot_half_ang = math.radians(7.5)
    c_seg = 28
    c_prof = [
        (collar_s0 - 0.007,  R_ST,          UV_PAINT),
        (collar_s0,          R_ST + 0.0008, UV_PAINT),
        (collar_s0 + 0.0045, R_ST + 0.0022, UV_PAINT),
        (collar_s1 - 0.0022, R_ST + 0.0023, UV_PAINT),
        (collar_s1,          R_ST + 0.0012, UV_PAINT),
        (collar_s1,          0.0127,        UV_DARK_CAVITY),   # 25.4 mm seatpost bore
        (collar_s0 - 0.014,  0.0127,        UV_DARK_CAVITY),
    ]
    c_rings = []
    for cs, cr, uvr in c_prof:
        ring = []
        for k in range(c_seg):
            theta = slot_half_ang + (2.0 * math.pi - 2.0 * slot_half_ang) * (k / (c_seg - 1))
            radial = st_bk_b * math.cos(theta) + st_rt_b * math.sin(theta)
            ring.append(bm.verts.new(st_orig_b + st_ax_b * cs + radial * cr))
        c_rings.append((ring, uvr))

    for i in range(len(c_rings)):
        inext = (i + 1) % len(c_rings)
        rA, uvA = c_rings[i]
        rB, uvB = c_rings[inext]
        use_uv = UV_DARK_CAVITY if (uvA == UV_DARK_CAVITY and uvB == UV_DARK_CAVITY) else UV_PAINT
        for k in range(c_seg - 1):
            f = bm.faces.new((rA[k], rB[k], rB[k + 1], rA[k + 1]))
            f.smooth = (i in (0, 1, 2, 5))
            f.normal_update()
            th_mid = slot_half_ang + (2.0 * math.pi - 2.0 * slot_half_ang) * ((k + 0.5) / (c_seg - 1))
            mid_rad = st_bk_b * math.cos(th_mid) + st_rt_b * math.sin(th_mid)
            if i in (0, 1, 2, 3):
                want = mid_rad
            elif i == 4:
                want = st_ax_b
            elif i == 5:
                want = -mid_rad
            else:
                want = -st_ax_b
            if f.normal.dot(want) < 0:
                f.normal_flip()
            set_face_uv_rect(f, uv, use_uv)

    for end_k, want_dir in [(0, -st_rt_b), (c_seg - 1, +st_rt_b)]:
        pts_cap = [c_rings[i][0][end_k] for i in range(len(c_rings))]
        f = bm.faces.new(pts_cap)
        f.smooth = False
        f.normal_update()
        if f.normal.dot(want_dir) < 0:
            f.normal_flip()
        set_face_uv_rect(f, uv, UV_PAINT)

    # Sculpted investment-cast rear pinch ears (st_bk_b) + black-oxide M6 socket-head binder bolt!
    clamp_mid_s = ST_TOP_LEN - 0.0110
    ear_back_dist = R_ST + 0.0048
    for side in (-1.0, 1.0):
        p_ear_in = st_orig_b + st_ax_b * clamp_mid_s + st_bk_b * ear_back_dist + st_rt_b * (side * 0.0020)
        p_ear_out = st_orig_b + st_ax_b * clamp_mid_s + st_bk_b * ear_back_dist + st_rt_b * (side * 0.0094)
        eb1, eb2 = _frame_from_tangent((p_ear_out - p_ear_in).normalized(), up_hint=st_ax_b)
        e_seg = 16
        er_prof = [
            (0.00, 0.0056, -0.0010),
            (0.16, 0.0062, -0.0005),
            (0.84, 0.0060,  0.0000),
            (1.00, 0.0050,  0.0000),
        ]
        er_rings = []
        for ft, erad, fwd_sh in er_prof:
            pc = p_ear_in.lerp(p_ear_out, ft)
            ring = []
            for s_k in range(e_seg):
                ang = (2.0 * math.pi * s_k) / e_seg
                v_dir = eb1 * math.cos(ang) + eb2 * math.sin(ang)
                stretch = 1.44 if v_dir.dot(st_bk_b) < 0 else 1.0
                ring.append(bm.verts.new(pc + v_dir * (erad * stretch) - st_bk_b * (fwd_sh * (1.0 - ft))))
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

    # M6 Black-Oxide Socket-Head Pinch Bolt w/ 5 mm Recessed Hex Socket
    p_bolt_c = st_orig_b + st_ax_b * clamp_mid_s + st_bk_b * (ear_back_dist + 0.0005)
    p_bolt0 = p_bolt_c - st_rt_b * 0.0106
    p_bolt1 = p_bolt_c + st_rt_b * 0.0106
    bb1, bb2 = _frame_from_tangent((p_bolt1 - p_bolt0).normalized(), up_hint=st_ax_b)
    bolt_prof = [
        (0.00, 0.0038), (0.05, 0.0042), (0.18, 0.0042),
        (0.20, 0.0029), (0.80, 0.0029),
        (0.82, 0.0042), (0.95, 0.0042), (1.00, 0.0038),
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
            bm.verts.new(pc_end + (bb1 * math.cos(2 * math.pi * k / b_seg) + bb2 * math.sin(2 * math.pi * k / b_seg)) * 0.0022)
            for k in range(b_seg)
        ]
        hex_deep = [
            bm.verts.new(pc_end - st_rt_b * (end_sign * 0.0023) + (bb1 * math.cos(2 * math.pi * k / b_seg) + bb2 * math.sin(2 * math.pi * k / b_seg)) * 0.0019)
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
    # 6. SLEEK VANILLA DESIRE INVESTMENT-CAST DROPOUTS + DIRECT 24-SEG BRIDGED STAYS
    # =========================================================================
    dropout_sockets = add_vanilla_desire_dropouts(bm, uv)

    def cs_centerline_lvl(side: float, t: float) -> Tuple[float, float, float]:
        # Generous immediate S-bend lateral bow behind Mid BB (clears fat 2.4"+ tires!),
        # flowing seamlessly into the exact vanilla Desire investment-cast CS socket ring!
        cs_ctr, cs_dir, _, _ = dropout_sockets[side]["cs"]
        p0 = Vector((side * 0.0220, -0.0020, -0.0238))
        p1 = Vector((side * 0.0615, -0.0095, -0.0640))
        p3 = cs_ctr
        # Align rear handle cleanly along the investment-cast CS socket tangent for zero kink!
        p2 = p3 + cs_dir * 0.095
        p2.x = side * 0.0620
        mt = 1.0 - t
        p = p0 * (mt ** 3) + p1 * (3 * mt ** 2 * t) + p2 * (3 * mt * t ** 2) + p3 * (t ** 3)
        return (p.x, p.y, p.z)

    def ss_centerline_lvl(side: float, t: float) -> Tuple[float, float, float]:
        # Clean brakeless tapered seatstays meeting seat tube right below/behind TT junction,
        # flowing seamlessly into the exact vanilla Desire investment-cast SS socket ring!
        ss_ctr, ss_dir, _, _ = dropout_sockets[side]["ss"]
        p0 = Vector((side * 0.0112, ST_TT_SRC[1] - 0.0075, ST_TT_SRC[2] - 0.0068))
        p1 = Vector((side * 0.0605, ST_TT_SRC[1] - 0.0400, ST_TT_SRC[2] - 0.0380))
        p3 = ss_ctr
        p2 = p3 + ss_dir * 0.090
        p2.x = side * 0.0615
        mt = 1.0 - t
        p = p0 * (mt ** 3) + p1 * (3 * mt ** 2 * t) + p2 * (3 * mt * t ** 2) + p3 * (t ** 3)
        return (p.x, p.y, p.z)

    for side in (-1.0, 1.0):
        cs_ctr, cs_dir, cs_sock_r, cs_loop = dropout_sockets[side]["cs"]
        # Fish-mouth miter CS cleanly onto Mid BB outer wall (r=0.0238 m) & bridge 1:1 to Desire CS socket!
        cs_ts = [0.028 + 0.972 * i / 18.0 for i in range(19)]
        cs_pts = [cs_centerline_lvl(side, t) for t in cs_ts]
        cs_rads = [R_CS_FRONT * (1.0 - t) + cs_sock_r * t for t in cs_ts]
        add_bridged_stay_tube_lvl(
            bm, uv, cs_pts, cs_rads, cs_loop,
            uv_rect=UV_PAINT,
            miter_start_cyl=(BB_SRC, (1.0, 0.0, 0.0), 0.0238),
        )
        # Subtle flush 0.95 mm painted TIG weld seam right at the investment-cast CS socket joint (NO step collar!)
        add_ring_weld_lvl(
            bm, uv,
            center_lvl=(cs_ctr.x, cs_ctr.y, cs_ctr.z),
            axis_lvl=(cs_dir.x, cs_dir.y, cs_dir.z),
            tube_r=cs_sock_r - 0.00035,
            bead_r=0.00095,
            maj_seg=18,
            min_seg=6,
        )

        ss_ctr, ss_dir, ss_sock_r, ss_loop = dropout_sockets[side]["ss"]
        ss_ts = [i / 18.0 for i in range(19)]
        ss_pts = [ss_centerline_lvl(side, t) for t in ss_ts]
        ss_rads = [R_SS_TOP * (1.0 - t) + ss_sock_r * t for t in ss_ts]
        add_bridged_stay_tube_lvl(
            bm, uv, ss_pts, ss_rads, ss_loop,
            uv_rect=UV_PAINT,
        )
        # Subtle flush 0.90 mm painted TIG weld seam right at the investment-cast SS socket joint (NO step collar!)
        add_ring_weld_lvl(
            bm, uv,
            center_lvl=(ss_ctr.x, ss_ctr.y, ss_ctr.z),
            axis_lvl=(ss_dir.x, ss_dir.y, ss_dir.z),
            tube_r=ss_sock_r - 0.00035,
            bead_r=0.00090,
            maj_seg=18,
            min_seg=6,
        )

    # =========================================================================
    # 7. CURVED WISHBONE / SEATSTAY BRIDGE & CURVED CHAINSTAY BRIDGE (2.4" TIRE CLEARANCE!)
    # =========================================================================
    # Both bridges arch forward gently ahead of the 0.2687 m vanilla tire radius (> 0.285 m from rear axle!)
    ss_br_t = 0.165
    ss_br_r = ss_centerline_lvl(+1.0, ss_br_t)
    ss_br_pts = []
    ss_br_rads = []
    for k in range(11):
        u_b = (k / 10.0) * 2.0 - 1.0  # -1 -> +1
        arch_fwd = 0.0105 * (1.0 - u_b * u_b)  # Smooth forward wishbone arch clearing 2.4" tire crown!
        arch_up = 0.0045 * (1.0 - u_b * u_b)
        ss_br_pts.append((ss_br_r[0] * u_b, ss_br_r[1] + arch_up, ss_br_r[2] + arch_fwd))
        # Subtle investment-cast flare at ends where bridge welds to seatstays
        ss_br_rads.append(0.0058 + 0.0009 * (u_b * u_b))
    add_lofted_tube_lvl(bm, uv, ss_br_pts, ss_br_rads, seg=24, uv_rect=UV_PAINT, cap_start=False, cap_end=False)

    cs_br_t = 0.125
    cs_br_r = cs_centerline_lvl(+1.0, cs_br_t)
    cs_br_pts = []
    cs_br_rads = []
    for k in range(9):
        u_b = (k / 8.0) * 2.0 - 1.0
        arch_fwd = 0.0085 * (1.0 - u_b * u_b)  # Curved forward arch clearing 2.4" tire tread cleanly!
        cs_br_pts.append((cs_br_r[0] * u_b, cs_br_r[1], cs_br_r[2] + arch_fwd))
        cs_br_rads.append(0.0061 + 0.0009 * (u_b * u_b))
    add_lofted_tube_lvl(bm, uv, cs_br_pts, cs_br_rads, seg=24, uv_rect=UV_PAINT, cap_start=False, cap_end=False)

    # Verify programmatic 2.4" tire clearance at bridge midpoints & lateral stay zone around tire radius!
    rw_v = Vector(REAR_AXLE_SRC)
    ss_br_mid_dist = (Vector(ss_br_pts[5]) - rw_v).length
    cs_br_mid_dist = (Vector(cs_br_pts[4]) - rw_v).length
    tire_zone_widths = []
    for t_chk in np.linspace(0.05, 0.90, 40):
        for fn, r0, r1 in [(cs_centerline_lvl, R_CS_FRONT, R_CS_REAR), (ss_centerline_lvl, R_SS_TOP, R_SS_REAR)]:
            p = Vector(fn(1.0, float(t_chk)))
            d_ax = (p - rw_v).length
            if d_ax <= VANILLA_TIRE_R + 0.005:
                r_loc = r0 * (1.0 - float(t_chk)) + r1 * float(t_chk)
                tire_zone_widths.append((d_ax, abs(p.x) - r_loc))
    min_stay_x = min(w for _, w in tire_zone_widths)
    print(
        f"[DabSafeshot] 2.4\" Tire Clearance Check (Vanilla Tire R={VANILLA_TIRE_R*1000:.1f}mm): "
        f"SS_Bridge={ss_br_mid_dist*1000:.1f}mm (+{(ss_br_mid_dist - VANILLA_TIRE_R)*1000:.1f}mm), "
        f"CS_Bridge={cs_br_mid_dist*1000:.1f}mm (+{(cs_br_mid_dist - VANILLA_TIRE_R)*1000:.1f}mm), "
        f"Min_Inner_HalfWidth_In_TireZone={min_stay_x*1000:.1f}mm (2.4\" tire half=30.5mm)"
    )
    assert ss_br_mid_dist > VANILLA_TIRE_R + 0.010, f"SS bridge too close to tire: {ss_br_mid_dist}"
    assert cs_br_mid_dist > VANILLA_TIRE_R + 0.010, f"CS bridge too close to tire: {cs_br_mid_dist}"
    assert min_stay_x > 0.036, f"Stay inner clearance too tight for 2.4\" tire: {min_stay_x}"

    # (Dropouts already grafted in Section 6 & bridged 1:1 vertex-for-vertex onto stays!)

    # =========================================================================
    # 9. REALISTIC 3D SADDLE-MITERED TIG WELD BEADS AT ALL TUBE JUNCTIONS!
    # =========================================================================
    # TT -> HT saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=HT_TT_SRC, child_dir_lvl=(-tt_unit.x, -tt_unit.y, -tt_unit.z), child_r=R_TT_HT,
        parent_origin_lvl=HT_CENTER_SRC, parent_axis_lvl=HT_DIR, parent_r=ht_outer_radius(HT_TT_S),
        bead_r=0.0019, maj_seg=26, min_seg=8,
    )
    # DT -> HT saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=HT_DT_SRC, child_dir_lvl=(-dt_unit.x, -dt_unit.y, -dt_unit.z), child_r=R_DT_HT,
        parent_origin_lvl=HT_CENTER_SRC, parent_axis_lvl=HT_DIR, parent_r=ht_outer_radius(HT_DT_S),
        bead_r=0.0020, maj_seg=26, min_seg=8,
    )
    # TT -> ST saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=ST_TT_SRC, child_dir_lvl=(tt_unit.x, tt_unit.y, tt_unit.z), child_r=R_TT_ST,
        parent_origin_lvl=BB_SRC, parent_axis_lvl=ST_DIR, parent_r=R_ST,
        bead_r=0.0015, maj_seg=24, min_seg=8,
    )
    # DT -> Mid BB saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=BB_SRC, child_dir_lvl=(dt_unit.x, dt_unit.y, dt_unit.z), child_r=R_DT_BB,
        parent_origin_lvl=BB_SRC, parent_axis_lvl=(1.0, 0.0, 0.0), parent_r=0.0231,
        bead_r=0.0020, maj_seg=26, min_seg=8,
    )
    # ST -> Mid BB saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=BB_SRC, child_dir_lvl=ST_DIR, child_r=R_ST,
        parent_origin_lvl=BB_SRC, parent_axis_lvl=(1.0, 0.0, 0.0), parent_r=0.0231,
        bead_r=0.0019, maj_seg=24, min_seg=8,
    )
    # Rear triangle welds (CS->BB, SS->ST, SS Bridge->SS, CS Bridge->CS)
    for side in (-1.0, 1.0):
        # CS -> Mid BB clean TIG weld hugging the painted BB outer wall (ZERO silver-lip intrusion!)
        cs_p0 = Vector(cs_centerline_lvl(side, 0.025))
        cs_p1 = Vector(cs_centerline_lvl(side, 0.085))
        cs_t = (cs_p1 - cs_p0).normalized()
        add_ring_weld_lvl(
            bm, uv,
            center_lvl=(cs_p0.x, cs_p0.y, cs_p0.z - 0.0018),
            axis_lvl=(cs_t.x * 0.45, cs_t.y, cs_t.z),
            tube_r=R_CS_FRONT * 0.98,
            bead_r=0.00165,
            maj_seg=22,
            min_seg=8,
        )
        # SS -> ST saddle weld
        ss_p0 = Vector(ss_centerline_lvl(side, 0.0))
        ss_p1 = Vector(ss_centerline_lvl(side, 0.10))
        ss_t = (ss_p1 - ss_p0).normalized()
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=(side * 0.0110, ST_TT_SRC[1] - 0.0055, ST_TT_SRC[2]),
            child_dir_lvl=(ss_t.x, ss_t.y, ss_t.z),
            child_r=R_SS_TOP,
            parent_origin_lvl=BB_SRC, parent_axis_lvl=ST_DIR, parent_r=R_ST,
            bead_r=0.00135, maj_seg=20, min_seg=6,
        )
        # Seatstay bridge -> SS weld
        ss_b0 = Vector(ss_centerline_lvl(side, ss_br_t - 0.03))
        ss_b1 = Vector(ss_centerline_lvl(side, ss_br_t + 0.03))
        ss_bt = (ss_b1 - ss_b0).normalized()
        ss_br_p = ss_centerline_lvl(side, ss_br_t)
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=ss_br_p,
            child_dir_lvl=(-side, 0.0, 0.0),
            child_r=0.0067,
            parent_origin_lvl=ss_br_p,
            parent_axis_lvl=(ss_bt.x, ss_bt.y, ss_bt.z),
            parent_r=R_SS_TOP * (1.0 - ss_br_t) + R_SS_REAR * ss_br_t,
            bead_r=0.0013, maj_seg=18, min_seg=6,
        )
        # Chainstay bridge -> CS weld
        cs_b0 = Vector(cs_centerline_lvl(side, cs_br_t - 0.03))
        cs_b1 = Vector(cs_centerline_lvl(side, cs_br_t + 0.03))
        cs_bt = (cs_b1 - cs_b0).normalized()
        cs_br_p = cs_centerline_lvl(side, cs_br_t)
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=cs_br_p,
            child_dir_lvl=(-side, 0.0, 0.0),
            child_r=0.0070,
            parent_origin_lvl=cs_br_p,
            parent_axis_lvl=(cs_bt.x, cs_bt.y, cs_bt.z),
            parent_r=R_CS_FRONT * (1.0 - cs_br_t) + R_CS_REAR * cs_br_t,
            bead_r=0.0014, maj_seg=18, min_seg=6,
        )

    # Finalize clean welded mesh (preserve per-face smooth flags so flat clamping faces stay dead-flat!)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00009)
    bmesh.ops.dissolve_degenerate(bm, dist=0.00009, edges=bm.edges)

    # Mark boundary edges between flat clamping plates and sculpted bevels/necks as sharp for crisp EdgeSplit!
    for e in bm.edges:
        if len(e.link_faces) == 2 and (e.link_faces[0].smooth != e.link_faces[1].smooth):
            e.smooth = False

    mesh = bpy.data.meshes.new("BMX_Frame_DAB_Safeshot")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BMX_Frame_DAB_Safeshot", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    mod = obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
    mod.split_angle = math.radians(52.0)
    mod.use_edge_angle = True
    mod.use_edge_sharp = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)

    print(f"[DabSafeshot] Built mesh: verts={len(obj.data.vertices)}, polys={len(obj.data.polygons)}")
    return obj


# ---------------------------------------------------------------------------
# Blender PBR Material (Deep Dark Navy-Royal Blue Powder-Coat)
# ---------------------------------------------------------------------------
def make_pbr_mat() -> bpy.types.Material:
    mat = bpy.data.materials.new(name="DAB_Safeshot_Blue")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    # Anti-shimmer satin/semi-matte powder coat: NO wet clearcoat glare!
    bsdf.inputs["Coat Weight"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.48

    img_a = bpy.data.images.load(str(TEX_DIR / "dab_safeshot_blue_alb.png"), check_existing=True)
    img_a.colorspace_settings.name = 'sRGB'
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = img_a
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])

    img_n = bpy.data.images.load(str(TEX_DIR / "dab_safeshot_nrm.png"), check_existing=True)
    img_n.colorspace_settings.name = 'Non-Color'
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img_n
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.85
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    img_m = bpy.data.images.load(str(TEX_DIR / "dab_safeshot_mask.png"), check_existing=True)
    img_m.colorspace_settings.name = 'Non-Color'
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = img_m
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tm.outputs["Color"], sep.inputs["Color"])

    # Remap metallic [0..0.94]
    m_mul = nt.nodes.new("ShaderNodeMath")
    m_mul.operation = 'MULTIPLY'
    m_mul.inputs[1].default_value = 0.94
    nt.links.new(sep.outputs["Red"], m_mul.inputs[0])
    nt.links.new(m_mul.outputs["Value"], bsdf.inputs["Metallic"])

    # Remap smoothness [0.12..0.76] -> roughness = 1 - smoothness (~0.48 on satin blue powder coat!)
    s_map = nt.nodes.new("ShaderNodeMapRange")
    s_map.inputs["From Min"].default_value = 0.0
    s_map.inputs["From Max"].default_value = 1.0
    s_map.inputs["To Min"].default_value = 0.12
    s_map.inputs["To Max"].default_value = 0.76
    nt.links.new(tm.outputs["Alpha"], s_map.inputs["Value"])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(s_map.outputs["Result"], inv.inputs[1])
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


# ---------------------------------------------------------------------------
# Studio Lighting, 6-Panel Blender Gauntlet, 512x512 Icon & 1920x1080 Cover
# ---------------------------------------------------------------------------
def setup_world_and_lights(dark_studio: bool = True, transparent: bool = False) -> List[bpy.types.Object]:
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    scene.view_settings.exposure = -0.85

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    if dark_studio:
        lp = nt.nodes.new("ShaderNodeLightPath")
        bg_cam = nt.nodes.new("ShaderNodeBackground")
        bg_cam.inputs["Color"].default_value = (0.055, 0.062, 0.075, 1.0)
        bg_cam.inputs["Strength"].default_value = 0.90
        bg_env = nt.nodes.new("ShaderNodeBackground")
        bg_env.inputs["Color"].default_value = (0.48, 0.51, 0.56, 1.0)
        bg_env.inputs["Strength"].default_value = 0.85
        mix_w = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix_w.inputs["Fac"])
        nt.links.new(bg_env.outputs["Background"], mix_w.inputs[1])
        nt.links.new(bg_cam.outputs["Background"], mix_w.inputs[2])
        nt.links.new(mix_w.outputs["Shader"], out_w.inputs["Surface"])
    else:
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (0.48, 0.50, 0.54, 1.0)
        bg.inputs["Strength"].default_value = 0.90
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

    add_area("KeyLight",     ( 2.2,  1.6,  1.8), (0.0, -0.32, -0.05), 340.0, 1.7, (1.0, 0.99, 0.97))
    add_area("FillLight",    (-2.0,  1.0,  1.2), (0.0, -0.32, -0.05), 165.0, 2.2, (0.90, 0.95, 1.0))
    add_area("RimLight",     ( 1.2, -2.0,  1.6), (0.0, -0.32, -0.05), 240.0, 1.8, (0.97, 0.99, 1.0))
    add_area("BottomBounce", ( 0.4,  0.3, -1.6), (0.0, -0.40, -0.15), 185.0, 2.0, (0.96, 0.98, 1.0))
    add_area("TopStrip",     ( 0.0,  0.5,  2.3), (0.0, -0.25,  0.0),  190.0, 2.0, (1.0, 1.0, 1.0))
    return lights


def render_camera(
    name: str,
    loc,
    target,
    lens: float,
    w: int,
    h: int,
    out_path: Path,
    ortho_scale: Optional[float] = None,
    up_vec: Optional[Vector] = None,
):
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
    scene.render.image_settings.color_mode = 'RGBA' if scene.render.film_transparent else 'RGB'
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


def render_gauntlet_sheet(base_obj: bpy.types.Object) -> None:
    """Render 6-Panel Blender Gauntlet Sheet for 1:1 visual inspection against user_ref01_bsd_sureshot_blue.jpg."""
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

    # --- PANEL 1: Straight Left-Side Profile (facing left, matching user_ref01_bsd_sureshot_blue.jpg orientation!) ---
    base_obj.location = Vector((0, 0, 0))
    base_obj.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    mw = base_obj.matrix_world
    ht_w = mw @ ht_b
    rw_w = mw @ rw_b
    bb_w = mw @ bb_b
    mid_side = Vector((0.0, (ht_w.y + rw_w.y) * 0.5, (ht_w.z + bb_w.z) * 0.50))
    render_camera(
        "P1_LeftSideProfile",
        loc=(-1.85, mid_side.y, mid_side.z),
        target=mid_side,
        lens=85.0,
        w=960,
        h=540,
        out_path=tmp_p("p1"),
        ortho_scale=1.04,
    )

    # --- PANEL 2: Hero 3/4 Studio View (Drive-Side Front 3/4) ---
    render_camera(
        "P2_Hero34",
        loc=(+1.05, mid_side.y + 0.72, mid_side.z + 0.24),
        target=mid_side,
        lens=58.0,
        w=960,
        h=540,
        out_path=tmp_p("p2"),
    )

    # --- PANEL 3: Headtube Front 3/4 — CNC Hourglass, Embossed DAB Badge & TT/DT Gussets ---
    base_obj.rotation_euler = Euler((0, 0, 0), 'XYZ')
    bpy.context.view_layer.update()
    render_camera(
        "P3_HT_Badge_Gussets",
        loc=(-0.105, +0.290, -0.018),
        target=(0.0, -0.018, -0.008),
        lens=80.0,
        w=960,
        h=540,
        out_path=tmp_p("p3"),
    )

    # --- PANEL 4: Underside DT Gusset Embossed 'DAB' Stamp + TIG Welds (cleanly framed, zero clipping!) ---
    base_obj.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    mw = base_obj.matrix_world
    dt_gus_w = mw @ lvl2b((0.0, HT_DT_SRC[1] - 0.036, HT_DT_SRC[2] - 0.044))
    render_camera(
        "P4_DT_Gusset_Embossed",
        loc=(+0.070, dt_gus_w.y + 0.140, dt_gus_w.z - 0.165),
        target=dt_gus_w,
        lens=80.0,
        w=960,
        h=540,
        out_path=tmp_p("p4"),
        up_vec=Vector((0.0, 1.0, 0.45)),
    )

    # --- PANEL 5: Integrated Investment-Cast Seatpost Clamp (Rear Pinch Slot + M6 Bolt) & Curved Seatstay Bridge ---
    st_w = mw @ st_top_b
    render_camera(
        "P5_SeatClamp_Wishbone",
        loc=(+0.265, st_w.y - 0.175, st_w.z + 0.065),
        target=(0.0, st_w.y - 0.032, st_w.z - 0.042),
        lens=72.0,
        w=960,
        h=540,
        out_path=tmp_p("p5"),
    )

    # --- PANEL 6: Sleek Real Vanilla Investment-Cast Dropouts + Seamless Stay Socket Welds ---
    rw_w = mw @ rw_b
    drop_tgt = Vector((+0.055, rw_w.y + 0.014, rw_w.z + 0.008))
    render_camera(
        "P6_InvestCast_Dropouts",
        loc=(+0.255, rw_w.y - 0.105, rw_w.z + 0.052),
        target=drop_tgt,
        lens=72.0,
        w=960,
        h=540,
        out_path=tmp_p("p6"),
    )

    sheet = Image.new("RGB", (1920, 1620), (16, 18, 24))
    panels = [
        ("p1", 0,    0,    "1. LEFT PROFILE — DEEP DARK BLUE / DUNKELBLAU (compare user_ref01)"),
        ("p2", 960,  0,    "2. DRIVE-SIDE 3/4 STUDIO VIEW — BRAKELESS CLEAN SILHOUETTE"),
        ("p3", 0,    540,  "3. CNC HOURGLASS HEADTUBE + EMBOSSED 'DAB' BADGE + GUSSETS"),
        ("p4", 960,  540,  "4. EXTERNAL DT GUSSET EMBOSSED 'DAB' STAMP + TIG WELDS"),
        ("p5", 0,    1080, "5. INTEGRATED SEAT CLAMP (REAR PINCH BOLT) + CURVED SS BRIDGE"),
        ("p6", 960,  1080, "6. SLEEK INVESTMENT-CAST DROPOUTS (VANILLA DESIRE) + SEAMLESS STAY WELDS"),
    ]
    draw = ImageDraw.Draw(sheet)
    f_lbl = load_ui_font(20, bold=True)
    for tag, px, py, title in panels:
        im = Image.open(OUT_DIR / f"_gauntlet_{tag}.png").convert("RGB")
        sheet.paste(im, (px, py))
        draw.rectangle([px, py, px + 960, py + 34], fill=(12, 14, 20))
        draw.text((px + 14, py + 6), title, fill=(238, 242, 248), font=f_lbl)
        draw.rectangle([px, py, px + 959, py + 539], outline=(78, 86, 102), width=2)

    gauntlet_path = OUT_DIR / "dab_safeshot_gauntlet.png"
    sheet.save(gauntlet_path)
    for p in tmp_files:
        p.unlink(missing_ok=True)
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)
    print(f"[DabSafeshot] Saved 6-panel Gauntlet sheet -> {gauntlet_path}")


def render_icon_and_cover(base_obj: bpy.types.Object) -> None:
    """Render 512x512 RGBA transparent studio shop icon + 1920x1080 dark studio mod.io cover."""
    lights = setup_world_and_lights(dark_studio=True, transparent=True)
    base_obj.location = Vector((0, 0, 0))
    base_obj.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    pts = [base_obj.matrix_world @ Vector(c) for c in base_obj.bound_box]
    center = sum(pts, Vector((0, 0, 0))) / 8.0

    # Crisp high-contrast 512x512 transparent studio shop icon (full frame cleanly centered with ~6% margin!)
    icon_path = ICON_DIR / "BMX_Frame_DAB_Safeshot_Blue_Icon.png"
    render_camera(
        "IconCam_Blue",
        loc=(center.x + 1.30, center.y + 0.16, center.z + 0.13),
        target=center,
        lens=52.0,
        w=512,
        h=512,
        out_path=icon_path,
    )
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)

    # --- 1920x1080 Dark Studio Mod.io Cover (BOTH full frames 100% uncropped with rich studio reflections!) ---
    lights = setup_world_and_lights(dark_studio=True, transparent=False)
    base_obj.hide_render = True

    min_z = min(p.z for p in pts)
    floor_z = min_z - 0.012
    bm_fl = bmesh.new()
    vs = [bm_fl.verts.new(p) for p in [(-6.0, -5.5, floor_z), (-6.0, 5.5, floor_z), (6.0, 5.5, floor_z), (6.0, -5.5, floor_z)]]
    bm_fl.faces.new(vs)
    m_fl = bpy.data.meshes.new("StudioFloor")
    bm_fl.to_mesh(m_fl)
    bm_fl.free()
    fl_obj = bpy.data.objects.new("StudioFloor", m_fl)
    bpy.context.collection.objects.link(fl_obj)
    fl_mat = bpy.data.materials.new("FloorMat")
    fl_mat.use_nodes = True
    bsdf_f = fl_mat.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.022, 0.026, 0.034, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.38
    fl_obj.data.materials.append(fl_mat)

    # Clean non-overlapping cinema layout: Hero full side-3/4 foreground-left + Companion rear-3/4 right-back!
    cov_objs = []
    for tag, loc, rot in [
        ("HeroFront", ( 0.24,  0.10, 0.0), (math.radians(TILT_DEG), 0.0, math.radians(-18.0))),
        ("HeroRear",  (-0.34, -0.34, 0.0), (math.radians(TILT_DEG), 0.0, math.radians(150.0))),
    ]:
        dup = bpy.data.objects.new(f"Cover_{tag}", base_obj.data.copy())
        bpy.context.collection.objects.link(dup)
        dup.location = Vector(loc)
        dup.rotation_euler = Euler(rot, 'XYZ')
        cov_objs.append(dup)
    bpy.context.view_layer.update()

    cover_path = OUT_DIR / "DabSafeshotFramePack_cover_1920x1080.png"
    render_camera(
        "CoverCam",
        loc=(+1.65, +1.55, +0.34),
        target=(-0.06, -0.30, -0.10),
        lens=48.0,
        w=1920,
        h=1080,
        out_path=cover_path,
    )

    cov = Image.open(cover_path).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 46, 55, 134], fill=(28, 72, 168))
    dc.text((72, 40), "DAB SAFESHOT 21.0\"", fill=(244, 246, 250), font=load_ui_font(48, bold=True))
    dc.text(
        (74, 102),
        "DEEP DARK BLUE  ·  BRAKELESS CHROMOLY BMX FRAME  ·  INVESTMENT-CAST DROPOUTS",
        fill=(146, 184, 242),
        font=load_ui_font(20, bold=True),
    )
    cov.save(cover_path)

    for o in cov_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.objects.remove(fl_obj, do_unlink=True)
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)
    base_obj.hide_render = False
    print(f"[DabSafeshot] Rendered 512x512 icon ({icon_path}) + 1920x1080 cover ({cover_path})")


def main() -> None:
    print("[DabSafeshot] === Generating DAB Safeshot (BSD Sureshot) Blue 21.0\" BMX Frame ===")
    print("[DabSafeshot] Exact Unity Frame-Local Anchors:")
    for k, v in ANCHORS_UNITY.items():
        print(f"  {k:34s}: ({v[0]:+.4f}f, {v[1]:+.4f}f, {v[2]:+.4f}f)")
    with open(OUT_DIR / "anchors_unity.json", "w", encoding="utf-8") as fp:
        json.dump(ANCHORS_UNITY, fp, indent=2)

    generate_all_textures()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mat = make_pbr_mat()
    frame_obj = build_dab_safeshot_frame(mat)

    vs = [v.co for v in frame_obj.data.vertices]
    xs, ys, zs = [v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    fbx_path = FBX_DIR / "BMX_Frame_DAB_Safeshot.fbx"
    export_single_fbx(frame_obj, fbx_path)
    print(
        f"[DabSafeshot] Exported FBX: verts={len(vs)} polys={len(frame_obj.data.polygons)} | "
        f"Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}] | "
        f"{fbx_path.stat().st_size} B"
    )

    render_gauntlet_sheet(frame_obj)
    render_icon_and_cover(frame_obj)

    frame_obj.location = Vector((0, 0, 0))
    frame_obj.rotation_euler = Euler((0, 0, 0), 'XYZ')
    blend_path = ROOT / "dab_safeshot_master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[DabSafeshot] Saved Blender master -> {blend_path}")


if __name__ == "__main__":
    main()
