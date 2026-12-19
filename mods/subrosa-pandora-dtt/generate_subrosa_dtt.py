"""Blender 5.3 Generator for Photorealistic 1:1 Subrosa Pandora DTT 21.0" BMX Frame.

Builds the exact Subrosa Pandora DTT (Double Top Tube) 21.0" chromoly BMX frame
in exact Level Bike Space, transforms every vertex and MashBox SDK anchor into
BMX Streets Frame-Local Space (Head Tube vertical along +Y, centered at origin),
and exports:
  - fbx/BMX_Frame_Subrosa_PandoraDTT.fbx  (single clean mesh < 20,000 verts)
  - textures/subrosa_dtt_{black,unique,white,brown,purple}_alb.png  (1024x1024 RGB)
  - textures/subrosa_dtt_nrm.png          (512x512 RGB shared normal map)
  - textures/subrosa_dtt_{std,stealth}_mask.png (256x256 RGBA HDRP mask maps)
  - icons/BMX_Frame_Subrosa_PandoraDTT_{Black,Unique,White,Brown,Purple}_Icon.png
  - output/gauntlet_sheet.png             (6-panel 1:1 visual comparison sheet)
  - output/SubrosaPandoraDTT_cover_1920x1080.png

Coordinate Convention (Mathematically Proven for Blender 5.3 -> Unity FBX):
  - u2b(x, y, z) = Vector((x, z, y))
  - Export FBX with axis_forward='Z', axis_up='Y', bake_space_transform=True:
      Blender (x, z, y) -> FBX (-x, y, z) -> Unity FBX X-flip -> Unity (+x, +y, +z)!
  - Result: Zero mirroring! Right side (+X) in Blender IS Right side (+X) in Unity,
    and every wordmark/crest reads identically left-to-right in both Blender and Unity.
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
ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\subrosa-pandora-dtt")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Exact Real-World 21.0" Subrosa Pandora DTT Geometry (Meters, Level Bike Space)
#   Origin = BB center (0, 0, 0), +Y up, +Z forward, +X right.
# ---------------------------------------------------------------------------
IN = 0.0254
TT_EFF = 21.0 * IN            # 0.5334 m effective horizontal top tube
HTA_DEG = 75.0                # Head tube angle
STA_DEG = 71.0                # Seat tube angle
TILT_DEG = 90.0 - HTA_DEG     # +15.0 deg around +X brings HT to +Y vertical
SEAT_ROT_DEG = -(HTA_DEG - STA_DEG)  # -4.0 deg relative to vertical HT
CS_LEN = 13.65 * IN           # 0.34671 m chainstay length
BB_HEIGHT = 11.6 * IN         # 0.29464 m BB height
WHEEL_R = 0.262               # BMX Streets 20" wheel radius
BB_RISE = BB_HEIGHT - WHEEL_R # +0.03264 m above rear axle

HT_LEN = 0.118                # 118 mm integrated hourglass head tube
HT_HALF = HT_LEN * 0.5        # 0.059 m

HT_DIR = (0.0, math.sin(math.radians(HTA_DEG)), -math.cos(math.radians(HTA_DEG)))
ST_DIR = (0.0, math.sin(math.radians(STA_DEG)), -math.cos(math.radians(STA_DEG)))

BB_SRC = (0.0, 0.0, 0.0)
REAR_AXLE_SRC = (0.0, -BB_RISE, -math.sqrt(CS_LEN * CS_LEN - BB_RISE * BB_RISE))

# Level with Vanilla BMX Streets fork (302.2 mm vertical axle-to-crown at 75 deg)
HT_BOT_Y = -BB_RISE + 0.3022
HT_CENTER_Y = HT_BOT_Y + HT_HALF * HT_DIR[1]
HT_TT_S = 0.0360  # TT centerline along HT above HT center (23 mm below top rim)
HT_DT_S = -0.0245 # DT centerline along HT below HT center (34.5 mm above bottom rim)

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

# 8.5" standover geometry (208 mm BB-to-TT center along ST + 33 mm integrated clamp)
ST_TT_LEN = 0.208
ST_TOP_LEN = 0.241
ST_TT_SRC = (0.0, ST_TT_LEN * ST_DIR[1], ST_TT_LEN * ST_DIR[2])
ST_TOP_SRC = (0.0, ST_TOP_LEN * ST_DIR[1], ST_TOP_LEN * ST_DIR[2])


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
    """Unity Frame-Local (X right, Y up, Z forward) -> Blender (+x, +z, +y).

    With axis_forward='Z', axis_up='Y', bake_space_transform=True:
      Blender (+x, +z, +y) -> FBX (-x, +y, +z) -> Unity FBX import -> Unity (+x, +y, +z)!
    """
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

# 5 Authentic Colorways covering all 3 reference photos
COLORWAYS: List[Tuple[str, str, Dict]] = [
    (
        "Black",
        "black",
        {
            # 31927.jpg & 31926.jpg right: Deep Satin/Matte Black w/ bold white gothic graphics (HDRP PBR calibrated!)
            "base_rgb": (0.072, 0.075, 0.082),
            "graphic_rgb": (0.95, 0.955, 0.965),
            "crest_outline_rgb": (0.80, 0.82, 0.86),
            "crest_outline_alpha": 0.88,
            "bb_lip_rgb": (0.76, 0.78, 0.81),
            "mode": "standard",
            "metal": 0.16,
            "smooth": 0.44,
            "coat": 0.28,
            "mask_file": "subrosa_dtt_std_mask.png",
        },
    ),
    (
        "Unique",
        "unique",
        {
            # 31924.jpg: Gloss/Satin Stealth Jet Black w/ tonal dark-charcoal full-tube baroque filigree
            "base_rgb": (0.056, 0.059, 0.066),
            "graphic_rgb": (0.245, 0.252, 0.268),
            "crest_outline_rgb": (0.225, 0.235, 0.250),
            "crest_outline_alpha": 0.90,
            "bb_lip_rgb": (0.14, 0.145, 0.155),
            "mode": "stealth",
            "metal": 0.14,
            "smooth": 0.86,
            "coat": 0.92,
            "mask_file": "subrosa_dtt_stealth_mask.png",
        },
    ),
    (
        "White",
        "white",
        {
            # 31926.jpg 3rd overhead: Clean Gloss/Satin White w/ black gothic graphics & pure white embossed HT crest
            "base_rgb": (0.915, 0.920, 0.928),
            "graphic_rgb": (0.058, 0.061, 0.068),
            "crest_outline_rgb": (0.88, 0.885, 0.895),
            "crest_outline_alpha": 0.0,
            "bb_lip_rgb": (0.76, 0.78, 0.81),
            "mode": "standard",
            "metal": 0.04,
            "smooth": 0.72,
            "coat": 0.72,
            "mask_file": "subrosa_dtt_std_mask.png",
        },
    ),
    (
        "Brown",
        "brown",
        {
            # 31926.jpg 2nd overhead: Satin Espresso/Bronze Brown w/ white gothic graphics
            "base_rgb": (0.265, 0.210, 0.168),
            "graphic_rgb": (0.95, 0.955, 0.965),
            "crest_outline_rgb": (0.265, 0.210, 0.168),
            "crest_outline_alpha": 0.0,
            "bb_lip_rgb": (0.76, 0.78, 0.81),
            "mode": "standard",
            "metal": 0.34,
            "smooth": 0.56,
            "coat": 0.50,
            "mask_file": "subrosa_dtt_std_mask.png",
        },
    ),
    (
        "Purple",
        "purple",
        {
            # 31926.jpg 1st overhead: Metallic/Satin Deep Plum Purple w/ white gothic graphics
            "base_rgb": (0.385, 0.145, 0.375),
            "graphic_rgb": (0.95, 0.955, 0.965),
            "crest_outline_rgb": (0.385, 0.145, 0.375),
            "crest_outline_alpha": 0.0,
            "bb_lip_rgb": (0.76, 0.78, 0.81),
            "mode": "standard",
            "metal": 0.40,
            "smooth": 0.64,
            "coat": 0.60,
            "mask_file": "subrosa_dtt_std_mask.png",
        },
    ),
]


# ---------------------------------------------------------------------------
# Font & High-Detail 2D Gothic / Filigree Artwork Engine
# ---------------------------------------------------------------------------
def load_font(size: int, serif: bool = True, bold: bool = True) -> ImageFont.FreeTypeFont:
    if serif:
        candidates = [
            r"C:\Windows\Fonts\palab.ttf" if bold else r"C:\Windows\Fonts\pala.ttf",
            r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf",
            r"C:\Windows\Fonts\timesbd.ttf" if bold else r"C:\Windows\Fonts\times.ttf",
            r"C:\Windows\Fonts\constanb.ttf",
        ]
    else:
        candidates = [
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


def eval_cubic(p0, p1, p2, p3, steps=24):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def draw_tapered_stroke(draw: ImageDraw.ImageDraw, pts: List[Tuple[float, float]], w0: float, w1: float, fill: int = 255, w_mid: Optional[float] = None):
    n = len(pts)
    if n < 2:
        return
    for i in range(n - 1):
        t = i / max(1, n - 2)
        if w_mid is not None:
            w = (1 - t) ** 2 * w0 + 2 * (1 - t) * t * w_mid + t**2 * w1
        else:
            w = w0 + (w1 - w0) * t
        r = max(0.8, w * 0.5)
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        draw.line([(x0, y0), (x1, y1)], fill=fill, width=max(1, int(round(w))))
        draw.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=fill)
    x1, y1 = pts[-1]
    r1 = max(0.8, w1 * 0.5)
    draw.ellipse([x1 - r1, y1 - r1, x1 + r1, y1 + r1], fill=fill)


def draw_scroll_spiral(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r_start: float,
    r_end: float,
    ang_start: float,
    ang_end: float,
    w_start: float,
    w_end: float,
    fill: int = 255,
    steps: int = 30,
):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        ang = ang_start + (ang_end - ang_start) * t
        r = r_start + (r_end - r_start) * t
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw_tapered_stroke(draw, pts, w_start, w_end, fill=fill)


def make_subrosa_wordmark_mask(w: int = 640, h: int = 160, crest_on_right: bool = True, distressed: bool = True) -> np.ndarray:
    """Clean, ultra-bold gothic condensed SUBROSA wordmark + distressed baroque rose-wing flourish (31927.jpg)."""
    ss = 2
    W, H = w * ss, h * ss
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)

    text = "BROSUBA"
    font = load_font(int(H * 0.86), serif=True, bold=True)
    tmp = Image.new("L", (int(W * 1.45), H), 0)
    dt = ImageDraw.Draw(tmp)
    x_cur = 24
    for ch in text:
        bbox = dt.textbbox((0, 0), ch, font=font)
        cw = bbox[2] - bbox[0]
        ch_h = bbox[3] - bbox[1]
        y_top = (H - ch_h) // 2 - bbox[1]
        dt.text((x_cur - bbox[0], y_top), ch, fill=255, font=font)
        # Subtle gothic curved spur attached directly to vertical strokes (NO floating diamonds!)
        if ch in ("S", "B", "R"):
            dt.polygon([(x_cur - 6, H * 0.49), (x_cur + 9, H * 0.45), (x_cur + 9, H * 0.53)], fill=255)
        x_cur += int(cw * 0.89)

    bbox_all = tmp.getbbox()
    if bbox_all:
        crop = tmp.crop(bbox_all)
        text_w = int(W * 0.79)
        text_h = int(H * 0.76)
        crop = crop.resize((text_w, text_h), Image.Resampling.LANCZOS)
        # Slightly thicken serif strokes for bold painted-stencil weight (31927.jpg mid-right!)
        crop_bold = crop.filter(ImageFilter.MaxFilter(5))
        tx = int(W * 0.025) if crest_on_right else int(W * 0.185)
        ty = (H - text_h) // 2
        img.paste(crop_bold, (tx, ty))

    # Ornate distressed gothic heraldic rose/filigree flourish at the HT end (matches 31927.jpg mid-right!)
    cx = int(W * 0.895) if crest_on_right else int(W * 0.105)
    cy = H // 2
    rx, ry = W * 0.072, H * 0.36
    # Layered gothic petals & curled filigree scrolls (organic heraldic crest, NOT cartoonish face)
    for k in range(6):
        ang = k * math.pi / 3.0 + 0.3
        p1 = (cx + math.cos(ang) * rx * 0.88, cy + math.sin(ang) * ry * 0.88)
        p_c1 = (cx + math.cos(ang + 0.45) * rx * 0.65, cy + math.sin(ang + 0.45) * ry * 0.65)
        p_c2 = (cx + math.cos(ang - 0.45) * rx * 0.65, cy + math.sin(ang - 0.45) * ry * 0.65)
        d.polygon([(cx, cy), p_c1, p1, p_c2], fill=255)
        # Cut thin inner filigree vein in each petal
        d.line([(cx, cy), (cx + math.cos(ang) * rx * 0.62, cy + math.sin(ang) * ry * 0.62)], fill=0, width=5)
    d.ellipse([cx - rx * 0.34, cy - ry * 0.34, cx + rx * 0.34, cy + ry * 0.34], fill=0)
    d.ellipse([cx - rx * 0.22, cy - ry * 0.22, cx + rx * 0.22, cy + ry * 0.22], fill=255)
    for sgn in (-1, 1):
        pts = eval_cubic(
            (cx + sgn * rx * 0.15, cy - ry * 1.05),
            (cx + sgn * rx * 1.25, cy - ry * 0.65),
            (cx + sgn * rx * 1.20, cy + ry * 0.65),
            (cx + sgn * rx * 0.10, cy + ry * 1.05),
        )
        draw_tapered_stroke(d, pts, 5, 9, fill=255, w_mid=12)

    arr = np.array(img, dtype=np.float32) / 255.0
    if distressed:
        rng = np.random.default_rng(7719)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        # Organic grunge cracks & diagonal scratch distressing (31927.jpg mid-right!)
        w1 = np.sin(xx * 0.055 + yy * 0.095 + np.sin(yy * 0.04) * 2.2)
        w2 = np.cos(xx * 0.13 - yy * 0.08)
        speck = rng.random((H, W)).astype(np.float32)
        crack = ((np.abs(w1 + 0.3 * w2) < 0.09) & (speck > 0.30)).astype(np.float32)
        # Subtle worn edge stipple
        arr = np.clip(arr * (1.0 - crack * 0.72), 0.0, 1.0)

    out = Image.fromarray((arr * 255).astype(np.uint8)).resize((w, h), Image.Resampling.LANCZOS)
    return np.array(out, dtype=np.float32) / 255.0


def make_dt_winged_filigree_mask(w: int = 800, h: int = 190, full_length: bool = False) -> np.ndarray:
    """High-craft Subrosa Pandora gothic winged filigree (31927.jpg) & stealth baroque scroll (31924.jpg)."""
    ss = 2
    W, H = w * ss, h * ss
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    cy = H * 0.5

    if not full_length:
        # --- 31927.jpg Bold Distressed White Winged Gothic Filigree (rich organic illustration!) ---
        # Dense swirling gothic baroque acanthus + skull-rose crest near BB exploding into swept feathered wings!
        # 1) Bold overlapping curved feathers/plumes fanning asymmetrically up the DT (0.04 -> 0.94)
        for sgn in (-1, 1):
            for k in range(14):
                t = k / 13.0
                x0 = W * (0.03 + 0.56 * t)
                y0 = cy + sgn * H * (0.02 + 0.06 * math.sin(t * 7.0))
                lx = W * (0.19 + 0.16 * math.sin(t * math.pi * 0.85))
                sy = H * (0.43 * (1.0 - 0.52 * t) + 0.07)
                # S-curved plume sweeping up & outward then hooking back into sharp feather tip
                pts = eval_cubic(
                    (x0, y0),
                    (x0 + lx * 0.28, cy + sgn * sy * 1.15),
                    (x0 + lx * 0.68, cy + sgn * sy * 0.92),
                    (x0 + lx, cy + sgn * sy * 0.32),
                    steps=28,
                )
                draw_tapered_stroke(d, pts, w0=24 * (1.0 - 0.30 * t), w1=3.5, fill=255, w_mid=18 * (1.0 - 0.25 * t))
                # Woodcut shadow cut along plume spine
                pts_cut = eval_cubic(
                    (x0 + 22, y0 + sgn * 4),
                    (x0 + lx * 0.32, cy + sgn * sy * 0.88),
                    (x0 + lx * 0.66, cy + sgn * sy * 0.72),
                    (x0 + lx * 0.90, cy + sgn * sy * 0.28),
                    steps=20,
                )
                draw_tapered_stroke(d, pts_cut, w0=7.5, w1=1.8, fill=0)

            # Rich swirling baroque acanthus curls & roses along lower-middle section (0.05..0.58)
            for cx_f, cy_f, r0, r1, a0, a1, ww in [
                (0.08, 0.24, 46, 8,  0.1,  5.6, 15.0),
                (0.17, 0.31, 52, 9, -0.3,  5.8, 16.0),
                (0.28, 0.29, 48, 8,  0.4,  5.4, 15.0),
                (0.39, 0.26, 44, 7, -0.2,  5.2, 13.5),
                (0.50, 0.22, 36, 6,  0.2,  4.8, 12.0),
                (0.61, 0.17, 28, 5, -0.1,  4.5, 10.0),
            ]:
                draw_scroll_spiral(d, W * cx_f, cy + sgn * H * cy_f, r0, r1, a0 * sgn, a1 * sgn, ww, 3.0, fill=255)
                draw_scroll_spiral(d, W * cx_f, cy + sgn * H * cy_f, r0 * 0.74, r1 * 0.9, (a0 + 0.3) * sgn, (a1 - 0.4) * sgn, ww * 0.38, 1.5, fill=0)

            # Long sweeping jagged gothic feather tips reaching out to 0.97!
            for j in range(5):
                yj = sgn * H * (0.05 + j * 0.082)
                pts_tip = eval_cubic(
                    (W * (0.48 + j * 0.035), cy + yj * 0.55),
                    (W * (0.64 + j * 0.035), cy + yj * 1.48),
                    (W * (0.80 + j * 0.025), cy + yj * 0.95),
                    (W * (0.97 - j * 0.035), cy + yj * 0.18),
                    steps=26,
                )
                draw_tapered_stroke(d, pts_tip, w0=13.5, w1=2.2, fill=255, w_mid=9.0)

        # Central dense gothic floral/thorn crest heart around x = 0.20..0.44
        for mx_f, rad in [(0.16, 66), (0.33, 74), (0.47, 56)]:
            mx = W * mx_f
            d.ellipse([mx - rad, cy - rad * 0.72, mx + rad, cy + rad * 0.72], fill=255)
            d.ellipse([mx - rad * 0.70, cy - rad * 0.46, mx + rad * 0.70, cy + rad * 0.46], fill=0)
            for ang_deg in range(0, 360, 45):
                a = math.radians(ang_deg)
                d.polygon(
                    [
                        (mx, cy),
                        (mx + math.cos(a + 0.22) * rad * 0.52, cy + math.sin(a + 0.22) * rad * 0.38),
                        (mx + math.cos(a) * rad * 0.82, cy + math.sin(a) * rad * 0.60),
                        (mx + math.cos(a - 0.22) * rad * 0.52, cy + math.sin(a - 0.22) * rad * 0.38),
                    ],
                    fill=255,
                )
            d.ellipse([mx - rad * 0.22, cy - rad * 0.20, mx + rad * 0.22, cy + rad * 0.20], fill=0)

        # Smooth anti-aliased distressing (zero per-pixel random speckle dust!)
        arr = np.array(img, dtype=np.float32) / 255.0
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        hatch1 = np.sin(xx * 0.08 + yy * 0.13 + np.sin(xx * 0.03) * 2.5)
        hatch2 = np.cos(xx * 0.17 - yy * 0.11)
        distress = np.clip((0.18 - np.abs(hatch1 + 0.35 * hatch2)) / 0.10, 0.0, 1.0) * 0.45
        arr = np.clip(arr * (1.0 - distress), 0.0, 1.0)
    else:
        # --- 31924.jpg Delicate Intricate Baroque Filigree Line-Art (continuous full-length!) ---
        n_rep = 13
        seg_w = W * 0.94 / n_rep
        for i in range(n_rep):
            xb = W * 0.03 + i * seg_w
            flip = 1.0 if (i % 2 == 0) else -1.0
            for sgn in (-1, 1):
                # Graceful interwoven baroque vine S-curve
                pts_v = eval_cubic(
                    (xb, cy + sgn * flip * H * 0.06),
                    (xb + seg_w * 0.30, cy + sgn * H * 0.44),
                    (xb + seg_w * 0.70, cy - sgn * H * 0.18),
                    (xb + seg_w, cy - sgn * flip * H * 0.06),
                    steps=24,
                )
                draw_tapered_stroke(d, pts_v, 8.5, 5.5, fill=255, w_mid=10.5)
                # Fine double baroque curls flanking vine
                draw_scroll_spiral(d, xb + seg_w * 0.36, cy + sgn * H * 0.27, 26, 5, 0.2 * sgn, 5.4 * sgn, 7.0, 2.0, fill=255)
                draw_scroll_spiral(d, xb + seg_w * 0.78, cy + sgn * H * 0.22, 19, 4, -0.3 * sgn, -4.8 * sgn, 6.0, 2.0, fill=255)
                # Pointed acanthus leaf flourish
                pts_l = eval_cubic(
                    (xb + seg_w * 0.14, cy + sgn * H * 0.14),
                    (xb + seg_w * 0.46, cy + sgn * H * 0.46),
                    (xb + seg_w * 0.74, cy + sgn * H * 0.40),
                    (xb + seg_w * 0.90, cy + sgn * H * 0.18),
                    steps=18,
                )
                draw_tapered_stroke(d, pts_l, 7.0, 1.8, fill=255)
        # Subtle tonal central gothic 'B' shield emblem (visible mid-DT in 31924.jpg!)
        f_mid = load_font(int(H * 0.72), serif=True, bold=True)
        d.text((int(W * 0.46), int(H * 0.08)), "B", fill=255, font=f_mid)
        # Convert into crisp delicate etched filigree outline + fine interior shading
        dil = img.filter(ImageFilter.MaxFilter(5))
        ero = img.filter(ImageFilter.MinFilter(3))
        arr = np.clip((np.array(dil, dtype=np.float32) - np.array(ero, dtype=np.float32) * 0.68) / 255.0, 0.0, 1.0)

    out = Image.fromarray((arr * 255).astype(np.uint8)).resize((w, h), Image.Resampling.LANCZOS)
    return np.array(out, dtype=np.float32) / 255.0


def make_ht_shield_crest_maps(w: int = 260, h: int = 230) -> Tuple[np.ndarray, np.ndarray]:
    """Subrosa embossed winged shield crest (heightfield for normal map + crisp outline mask for Black)."""
    ss = 2
    W, H = w * ss, h * ss
    img_h = Image.new("L", (W, H), 0)
    dh = ImageDraw.Draw(img_h)
    img_o = Image.new("L", (W, H), 0)
    do = ImageDraw.Draw(img_o)

    cx, cy = W * 0.5, H * 0.48
    # Outer crescent swept laurel/wing arcs hugging bottom and sides (31927.jpg mid-right & 31926.jpg bottom!)
    for sgn in (-1, 1):
        for rx, ry, lw in [(0.45, 0.44, 15), (0.37, 0.37, 11)]:
            pts = eval_cubic(
                (cx + sgn * W * rx * 0.76, cy - H * ry * 0.72),
                (cx + sgn * W * rx * 1.10, cy + H * ry * 0.06),
                (cx + sgn * W * rx * 0.80, cy + H * ry * 0.90),
                (cx + sgn * W * 0.03, cy + H * ry * 1.02),
                steps=28,
            )
            draw_tapered_stroke(dh, pts, lw * 0.55, lw, fill=245, w_mid=lw * 1.15)
            draw_tapered_stroke(do, pts, lw * 0.35, lw * 0.55, fill=240, w_mid=lw * 0.65)
            for fk in range(6):
                ft = 0.12 + fk * 0.14
                idx = int(ft * (len(pts) - 1))
                px, py = pts[idx]
                barb = [
                    (px, py),
                    (px + sgn * W * 0.058, py - H * 0.065),
                    (px + sgn * W * 0.098, py - H * 0.145),
                ]
                draw_tapered_stroke(dh, barb, 9.5, 2.5, fill=225)
                draw_tapered_stroke(do, barb, 5.5, 1.5, fill=225)

    # Ornate gothic heraldic shield border
    shield_pts = [
        (cx - W * 0.29, cy - H * 0.34),
        (cx, cy - H * 0.41),
        (cx + W * 0.29, cy - H * 0.34),
        (cx + W * 0.31, cy + H * 0.14),
        (cx + W * 0.19, cy + H * 0.35),
        (cx, cy + H * 0.43),
        (cx - W * 0.19, cy + H * 0.35),
        (cx - W * 0.31, cy + H * 0.14),
    ]
    dh.polygon(shield_pts, fill=140, outline=255)
    for i in range(len(shield_pts)):
        p0 = shield_pts[i]
        p1 = shield_pts[(i + 1) % len(shield_pts)]
        dh.line([p0, p1], fill=255, width=12)
        do.line([p0, p1], fill=235, width=6)

    # Bold stacked embossed gothic "BRO" / "SUBA" inside shield
    f_sub = load_font(int(H * 0.25), serif=True, bold=True)
    f_rosa = load_font(int(H * 0.22), serif=True, bold=True)
    for txt, fnt, y_off in [("BRO", f_sub, -H * 0.27), ("SUBA", f_rosa, +H * 0.01)]:
        bb = dh.textbbox((0, 0), txt, font=fnt)
        tw = bb[2] - bb[0]
        tx = int(cx - tw * 0.5 - bb[0])
        ty = int(cy + y_off - bb[1])
        dh.text((tx, ty), txt, fill=255, font=fnt)
        for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2)]:
            do.text((tx + dx, ty + dy), txt, fill=245, font=fnt)
        do.text((tx, ty), txt, fill=35, font=fnt)

    img_h_sm = img_h.filter(ImageFilter.GaussianBlur(radius=2.0))
    arr_h = np.array(img_h_sm.resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    arr_o = np.array(img_o.resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    return arr_h, arr_o


def height_to_normal_rgb(h: np.ndarray, strength: float = 4.2) -> np.ndarray:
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


def uv_rect_to_px(S: int, u0: float, u1: float, v0: float, v1: float) -> Tuple[int, int, int, int]:
    x0 = int(round(u0 * S))
    x1 = int(round(u1 * S))
    y0 = int(round((1.0 - v1) * S))
    y1 = int(round((1.0 - v0) * S))
    return x0, y0, x1, y1


def paste_mask_uv(canvas: np.ndarray, mask: np.ndarray, u0: float, u1: float, v0: float, v1: float, flip_x: bool = False, flip_y: bool = False, weight: float = 1.0):
    S = canvas.shape[0]
    x0, y0, x1, y1 = uv_rect_to_px(S, u0, u1, v0, v1)
    tw, th = max(1, x1 - x0), max(1, y1 - y0)
    m = mask
    if flip_x:
        m = np.fliplr(m)
    if flip_y:
        m = np.flipud(m)
    resized = np.array(Image.fromarray(np.clip(m * 255, 0, 255).astype(np.uint8)).resize((tw, th), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    canvas[y0:y1, x0:x1] = np.maximum(canvas[y0:y1, x0:x1], resized * weight)


# ---------------------------------------------------------------------------
# Generate All 5 Colorway Albedos (1024 RGB), Shared Normal (512 RGB), 2 Masks (256 RGBA)
# ---------------------------------------------------------------------------
def generate_all_textures() -> None:
    S = 1024
    rng = np.random.default_rng(200943)
    micro = rng.normal(0.0, 0.0045, (S, S)).astype(np.float32)

    wm_right = make_subrosa_wordmark_mask(640, 150, crest_on_right=True, distressed=True)
    wm_left = make_subrosa_wordmark_mask(640, 150, crest_on_right=False, distressed=True)
    wm_right_stealth = make_subrosa_wordmark_mask(640, 150, crest_on_right=True, distressed=False)
    wm_left_stealth = make_subrosa_wordmark_mask(640, 150, crest_on_right=False, distressed=False)

    dt_wing = make_dt_winged_filigree_mask(820, 190, full_length=False)
    dt_baroque = make_dt_winged_filigree_mask(900, 190, full_length=True)
    st_baroque = make_dt_winged_filigree_mask(480, 180, full_length=True)
    ht_baroque = make_dt_winged_filigree_mask(480, 170, full_length=True)
    ht_crest_h, ht_crest_o = make_ht_shield_crest_maps(260, 230)

    # Small gothic rose/crest emblem on Seat Tube (31927.jpg top)
    em_img = Image.new("L", (160, 160), 0)
    de = ImageDraw.Draw(em_img)
    for ang_deg in range(0, 360, 45):
        a = math.radians(ang_deg)
        de.polygon(
            [
                (80 + math.cos(a) * 58, 80 + math.sin(a) * 58),
                (80 + math.cos(a + 0.32) * 18, 80 + math.sin(a + 0.32) * 18),
                (80 + math.cos(a - 0.32) * 18, 80 + math.sin(a - 0.32) * 18),
            ],
            fill=240,
        )
    de.ellipse([58, 58, 102, 102], fill=0)
    de.ellipse([66, 66, 94, 94], fill=240)
    st_emblem = np.array(em_img, dtype=np.float32) / 255.0

    # --- Standard Graphic Mask (Black, White, Brown, Purple) ---
    std_gfx = np.zeros((S, S), dtype=np.float32)
    # Right Twin Top Tube (u=0.01..0.99 ST->HT, v=0.82..0.99; centered on outer side flank!)
    # Stops cleanly at u=0.92 (~26 mm before HT weld matching 31927.jpg mid-right!)
    paste_mask_uv(std_gfx, wm_right, 0.60, 0.920, 0.862, 0.948)
    # Left Twin Top Tube (u=0.01..0.99 HT->ST, v=0.64..0.81)
    paste_mask_uv(std_gfx, wm_left, 0.080, 0.40, 0.682, 0.768)
    # Down Tube (u=0.01..0.99 BB->HT, v=0.34..0.63):
    #   c=0.25 (v=0.4125) = RIGHT (+X), c=0.75 (v=0.5575) = LEFT (-X)
    paste_mask_uv(std_gfx, dt_wing, 0.04, 0.82, 0.352, 0.474, flip_y=False)
    paste_mask_uv(std_gfx, dt_wing, 0.04, 0.82, 0.496, 0.618, flip_y=True)
    # Seat Tube small emblem on left & right outer flanks
    paste_mask_uv(std_gfx, st_emblem, 0.625, 0.680, 0.165, 0.228)
    paste_mask_uv(std_gfx, st_emblem, 0.850, 0.905, 0.165, 0.228)

    # Head Tube embossed shield crest outline (for Black colorway - 31927.jpg mid-right!)
    crest_outline_full = np.zeros((S, S), dtype=np.float32)
    paste_mask_uv(crest_outline_full, ht_crest_o, 0.170, 0.360, 0.145, 0.292)

    # --- Stealth Graphic Mask (Unique - 31924.jpg) ---
    stealth_gfx = np.zeros((S, S), dtype=np.float32)
    paste_mask_uv(stealth_gfx, wm_right_stealth, 0.68, 0.925, 0.870, 0.942, weight=0.92)
    paste_mask_uv(stealth_gfx, wm_left_stealth, 0.075, 0.32, 0.690, 0.762, weight=0.92)
    # Continuous intricate baroque filigree running full length of Down Tube (both sides!)
    paste_mask_uv(stealth_gfx, dt_baroque, 0.02, 0.94, 0.348, 0.478, flip_y=False)
    paste_mask_uv(stealth_gfx, dt_baroque, 0.02, 0.94, 0.492, 0.622, flip_y=True)
    # Continuous delicate baroque filigree running cleanly up Seat Tube flanks (31924.jpg!)
    st_baroque_side = np.rot90(make_dt_winged_filigree_mask(480, 140, full_length=True))
    paste_mask_uv(stealth_gfx, st_baroque_side, 0.58, 0.74, 0.112, 0.315, weight=0.92)
    paste_mask_uv(stealth_gfx, st_baroque_side, 0.80, 0.96, 0.112, 0.315, weight=0.92)
    # Head Tube tonal baroque filigree wrap + shield crest
    paste_mask_uv(stealth_gfx, ht_baroque, 0.02, 0.51, 0.125, 0.305, weight=0.80)
    paste_mask_uv(stealth_gfx, ht_crest_o, 0.170, 0.360, 0.145, 0.292, weight=1.0)

    # --- Soft anti-aliasing pass on graphics so thin lines never shimmer while rotating ---
    std_gfx = np.array(
        Image.fromarray(np.clip(std_gfx * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.55)),
        dtype=np.float32,
    ) / 255.0
    stealth_gfx = np.array(
        Image.fromarray(np.clip(stealth_gfx * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.55)),
        dtype=np.float32,
    ) / 255.0
    crest_outline_full = np.array(
        Image.fromarray(np.clip(crest_outline_full * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.55)),
        dtype=np.float32,
    ) / 255.0

    # --- Shared Normal Map (512x512 RGB) — zero per-pixel white noise! ---
    h_map = np.full((S, S), 0.50, dtype=np.float32)
    crest_h_full = np.zeros((S, S), dtype=np.float32)
    paste_mask_uv(crest_h_full, ht_crest_h, 0.170, 0.360, 0.145, 0.292)
    # Embossed metal crest relief (softly filtered for calm specular edges!)
    h_map += crest_h_full * 0.34
    h_map += std_gfx * 0.010
    # Calm TIG weld ripple beads strip: u=0.57..0.78, v=0.01..0.085
    wx0, wy0, wx1, wy1 = uv_rect_to_px(S, 0.57, 0.78, 0.01, 0.085)
    wy_g, wx_g = np.mgrid[wy0:wy1, wx0:wx1].astype(np.float32)
    dimes = 0.5 + 0.5 * np.sin((wx_g - wx0) * 0.28 + np.sin((wy_g - wy0) * 0.10) * 0.8)
    h_map[wy0:wy1, wx0:wx1] = 0.50 + (dimes - 0.5) * 0.06
    # Subtle machined turning grooves on raw metal strip: u=0.80..0.99, v=0.01..0.085
    mx0, my0, mx1, my1 = uv_rect_to_px(S, 0.80, 0.99, 0.01, 0.085)
    my_g, _ = np.mgrid[my0:my1, mx0:mx1].astype(np.float32)
    h_map[my0:my1, mx0:mx1] = 0.52 + np.sin(my_g * 0.55) * 0.015

    h_map = np.array(
        Image.fromarray(np.clip(h_map * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.6)),
        dtype=np.float32,
    ) / 255.0
    nrm_rgb = height_to_normal_rgb(h_map, strength=2.4)
    Image.fromarray(nrm_rgb, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "subrosa_dtt_nrm.png")

    # --- 2 Shared HDRP Mask Maps (256x256 RGBA): Standard & Stealth (noise-free!) ---
    def save_mask_map(filename: str, base_m: float, base_sm: float, gfx_mask: np.ndarray, gfx_m: float, gfx_sm: float):
        metal = np.full((S, S), base_m, dtype=np.float32)
        smooth = np.clip(np.full((S, S), base_sm, dtype=np.float32), 0.05, 0.96)
        ao = np.full((S, S), 0.97, dtype=np.float32)
        metal = metal * (1.0 - gfx_mask) + gfx_m * gfx_mask
        smooth = smooth * (1.0 - gfx_mask) + gfx_sm * gfx_mask
        # Subtle cavity AO right around embossed HT crest edges for crisp white-on-white / purple / brown pop!
        crest_blur = np.array(
            Image.fromarray(np.clip(crest_h_full * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=4)),
            dtype=np.float32,
        ) / 255.0
        crest_edge = np.clip(crest_blur - crest_h_full, 0.0, 1.0)
        ao = np.clip(ao - crest_edge * 0.45, 0.48, 1.0)
        smooth[wy0:wy1, wx0:wx1] = base_sm
        ao[wy0:wy1, wx0:wx1] = 0.90 + 0.04 * dimes
        metal[my0:my1, mx0:mx1] = 0.95
        smooth[my0:my1, mx0:mx1] = 0.72
        ao[my0:my1, mx0:mx1] = 0.97
        Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / filename)

    save_mask_map("subrosa_dtt_std_mask.png", base_m=0.32, base_sm=0.52, gfx_mask=std_gfx, gfx_m=0.05, gfx_sm=0.56)
    save_mask_map("subrosa_dtt_stealth_mask.png", base_m=0.20, base_sm=0.72, gfx_mask=stealth_gfx, gfx_m=0.06, gfx_sm=0.32)

    # --- 5 Colorway Albedo Maps (1024x1024 RGB, NO alpha -> DXT1 ~0.665 MB each) ---
    machined_silver = np.array([0.80, 0.82, 0.85], dtype=np.float32)
    crest_blur_s = np.array(
        Image.fromarray(np.clip(crest_h_full * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=3)),
        dtype=np.float32,
    ) / 255.0
    crest_cavity = np.clip(crest_blur_s - crest_h_full, 0.0, 1.0)

    for _, slug, cfg in COLORWAYS:
        base = np.array(cfg["base_rgb"], dtype=np.float32)
        gfx_col = np.array(cfg["graphic_rgb"], dtype=np.float32)
        alb = np.broadcast_to(np.clip(base, 0.018, 0.96)[None, None, :], (S, S, 3)).copy()
        # Subtle cavity shading baked very lightly around embossed HT crest so even white-on-white reads crisply!
        alb = np.clip(alb * (1.0 - crest_cavity[..., None] * 0.16), 0.015, 0.96)

        if cfg["mode"] == "stealth":
            g = stealth_gfx[..., None]
            alb = alb * (1.0 - g) + gfx_col[None, None, :] * g
        else:
            g = std_gfx[..., None]
            alb = alb * (1.0 - g) + gfx_col[None, None, :] * g
            if cfg["crest_outline_alpha"] > 0.0:
                co = (crest_outline_full * cfg["crest_outline_alpha"])[..., None]
                co_col = np.array(cfg["crest_outline_rgb"], dtype=np.float32)
                alb = alb * (1.0 - co) + co_col[None, None, :] * co

        # Calm satin weld tint (no glittering bright stripes!)
        weld_tint = np.clip(base * 1.04, 0.025, 0.96)
        alb[wy0:wy1, wx0:wx1] = weld_tint[None, None, :] * (0.98 + 0.03 * dimes[..., None])

        # Subtle raw machined BB lip / clamp bolt (stealth uses dark gunmetal matching 31924.jpg!)
        lip_col = np.array(cfg["bb_lip_rgb"], dtype=np.float32)
        alb[my0:my1, mx0:mx1] = lip_col[None, None, :] * (0.95 + 0.05 * np.sin(my_g * 0.85)[..., None])

        Image.fromarray(np.clip(alb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
            TEX_DIR / f"subrosa_dtt_{slug}_alb.png"
        )


# ---------------------------------------------------------------------------
# BMesh Lofting, Saddle-Miter Weld & 2D-Curve Pierced Plate Helpers
# ---------------------------------------------------------------------------
def _frame_from_tangent(t: Vector, up_hint: Vector = Vector((0.0, 0.0, 1.0))) -> Tuple[Vector, Vector]:
    t_n = t.normalized()
    if abs(t_n.dot(up_hint)) > 0.96:
        up_hint = Vector((1.0, 0.0, 0.0))
    b1 = t_n.cross(up_hint).normalized()
    b2 = t_n.cross(b1).normalized()
    return b1, b2


def add_lofted_tube_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    points_lvl: List[Tuple[float, float, float]],
    radii: List[float],
    seg: int = 20,
    u_range: Tuple[float, float] = (0.05, 0.50),
    v_range: Tuple[float, float] = (0.02, 0.08),
    u_along_length: bool = True,
    ang_offset: float = 0.0,
    ang_dir: float = 1.0,
    cap_start: bool = True,
    cap_end: bool = True,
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
    for i in range(n):
        if i == 0:
            tang = (pts_b[1] - pts_b[0]).normalized()
        elif i == n - 1:
            tang = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tang = (pts_b[i + 1] - pts_b[i - 1]).normalized()
        b1, b2 = _frame_from_tangent(tang, up_hint=uh_b)
        r0 = radii[i]
        ring = []
        for s in range(seg):
            ang = ang_offset + ang_dir * (2.0 * math.pi * s) / seg
            ring.append(bm.verts.new(pts_b[i] + b1 * (math.cos(ang) * r0) + b2 * (math.sin(ang) * r0)))
        rings.append(ring)

    u0, u1 = u_range
    v0, v1 = v_range
    for i in range(n - 1):
        t0 = cum_len[i] / total_len
        t1 = cum_len[i + 1] / total_len
        for s in range(seg):
            sn = (s + 1) % seg
            c0 = s / seg
            c1 = (s + 1) / seg
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            if u_along_length:
                lu0 = u0 + (u1 - u0) * t0
                lu1 = u0 + (u1 - u0) * t1
                lv0 = v0 + (v1 - v0) * c0
                lv1 = v0 + (v1 - v0) * c1
                f.loops[0][uv_layer].uv = (lu0, lv0)
                f.loops[1][uv_layer].uv = (lu0, lv1)
                f.loops[2][uv_layer].uv = (lu1, lv1)
                f.loops[3][uv_layer].uv = (lu1, lv0)
            else:
                lu0 = u0 + (u1 - u0) * c0
                lu1 = u0 + (u1 - u0) * c1
                lv0 = v0 + (v1 - v0) * t0
                lv1 = v0 + (v1 - v0) * t1
                f.loops[0][uv_layer].uv = (lu0, lv0)
                f.loops[1][uv_layer].uv = (lu1, lv0)
                f.loops[2][uv_layer].uv = (lu1, lv1)
                f.loops[3][uv_layer].uv = (lu0, lv1)

    if cap_start:
        f = bm.faces.new(list(reversed(rings[0])))
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (0.25, 0.04)
    if cap_end:
        f = bm.faces.new(rings[-1])
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (0.25, 0.04)


def add_revolved_shell_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    origin_lvl: Tuple[float, float, float],
    axis_lvl: Tuple[float, float, float],
    ref_front_lvl: Tuple[float, float, float],
    profile: List[Tuple[float, float, str, float]],
    seg: int = 36,
    closed_profile: bool = True,
    disp_fn: Optional[Callable[[float, float], float]] = None,
) -> None:
    """Revolved shell with front (+front_b) centered at u=0.5 (reading LEFT->RIGHT from front!)."""
    orig_b = lvl2b(origin_lvl)
    ax_b = uvec(*lvl_dir_to_frame(axis_lvl)).normalized()
    front_raw = uvec(*lvl_dir_to_frame(ref_front_lvl))
    front_b = (front_raw - ax_b * front_raw.dot(ax_b)).normalized()
    # viewer_left_b = front_b x ax_b: when facing front (+Y) with ax_b=+Z, (+Y)x(+Z) = +X = viewer's LEFT!
    viewer_left_b = front_b.cross(ax_b).normalized()

    rings = []
    for s_val, rad, tag, v_val in profile:
        ring = []
        for k in range(seg):
            # theta=0 -> BACK (-front_b); theta=pi-eps -> front-LEFT (+viewer_left_b);
            # theta=pi -> DEAD FRONT (+front_b); theta=pi+eps -> front-RIGHT (-viewer_left_b)!
            theta = (2.0 * math.pi * k) / seg
            r = rad
            if disp_fn is not None and tag == "ht_outer":
                r += disp_fn(s_val, theta)
            radial = (-front_b) * math.cos(theta) + viewer_left_b * math.sin(theta)
            ring.append(bm.verts.new(orig_b + ax_b * s_val + radial * r))
        rings.append((ring, tag, v_val))

    n_prof = len(rings)
    n_seg_loops = n_prof if closed_profile else n_prof - 1
    for i in range(n_seg_loops):
        inext = (i + 1) % n_prof
        rA, tagA, vA = rings[i]
        rB, tagB, vB = rings[inext]
        use_tag = tagA if tagA == tagB else ("metal" if "metal" in (tagA, tagB) else "paint")
        for k in range(seg):
            kn = (k + 1) % seg
            f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
            f.smooth = True
            if use_tag == "ht_outer":
                c0 = k / seg
                c1 = (k + 1) / seg
                u0 = 0.01 + 0.51 * c0
                u1 = 0.01 + 0.51 * c1
                f.loops[0][uv_layer].uv = (u0, vA)
                f.loops[1][uv_layer].uv = (u1, vA)
                f.loops[2][uv_layer].uv = (u1, vB)
                f.loops[3][uv_layer].uv = (u0, vB)
            elif use_tag == "metal":
                c0 = k / seg
                c1 = (k + 1) / seg
                u0 = 0.81 + 0.17 * c0
                u1 = 0.81 + 0.17 * c1
                f.loops[0][uv_layer].uv = (u0, 0.025)
                f.loops[1][uv_layer].uv = (u1, 0.025)
                f.loops[2][uv_layer].uv = (u1, 0.070)
                f.loops[3][uv_layer].uv = (u0, 0.070)
            else:
                f.loops[0][uv_layer].uv = (0.12, 0.03)
                f.loops[1][uv_layer].uv = (0.42, 0.03)
                f.loops[2][uv_layer].uv = (0.42, 0.07)
                f.loops[3][uv_layer].uv = (0.12, 0.07)


def add_saddle_weld_lvl(
    bm: bmesh.types.BMesh,
    uv_layer,
    child_pt_lvl: Tuple[float, float, float],
    child_dir_lvl: Tuple[float, float, float],
    child_r: float,
    parent_origin_lvl: Tuple[float, float, float],
    parent_axis_lvl: Tuple[float, float, float],
    parent_r: float,
    bead_r: float = 0.0020,
    maj_seg: int = 22,
    min_seg: int = 10,
) -> None:
    """True saddle-shaped TIG weld bead projected onto the EXACT intersection curve of child & parent cylinders!"""
    c0 = lvl2b(child_pt_lvl)
    ct = uvec(*lvl_dir_to_frame(child_dir_lvl)).normalized()  # points AWAY from parent along child tube
    p0 = lvl2b(parent_origin_lvl)
    pa = uvec(*lvl_dir_to_frame(parent_axis_lvl)).normalized()
    b1, b2 = _frame_from_tangent(ct)

    # For each angular ray along child cylinder surface, ray-intersect parent cylinder of radius parent_r
    centers = []
    radials = []
    for i in range(maj_seg):
        a = 2.0 * math.pi * i / maj_seg
        rad = b1 * math.cos(a) + b2 * math.sin(a)
        ray_o = c0 + rad * (child_r + bead_r * 0.15)
        # Ray P(s) = ray_o + s * ct; find largest s (closest to child outside) where dist(P(s), parent_axis) == parent_r
        rel = ray_o - p0
        rel_perp = rel - pa * rel.dot(pa)
        d_perp = ct - pa * ct.dot(pa)
        A = d_perp.dot(d_perp)
        B = 2.0 * rel_perp.dot(d_perp)
        C = rel_perp.dot(rel_perp) - (parent_r + bead_r * 0.10) ** 2
        disc = B * B - 4.0 * A * C
        if A > 1e-8 and disc >= 0.0:
            s_hit = (-B + math.sqrt(disc)) / (2.0 * A)
        else:
            s_hit = 0.0
        centers.append(ray_o + ct * s_hit)
        radials.append(rad)

    rings = []
    for i in range(maj_seg):
        # Local tangent along the 3D saddle intersection curve!
        p_prev = centers[(i - 1) % maj_seg]
        p_next = centers[(i + 1) % maj_seg]
        curve_t = (p_next - p_prev).normalized()
        n1 = radials[i]
        # Orthogonalize n1 & n2 perpendicular to curve_t
        n1 = (n1 - curve_t * n1.dot(curve_t)).normalized()
        n2 = curve_t.cross(n1).normalized()
        ripple = 1.0 + 0.11 * math.sin(i * math.pi)  # subtle TIG stack-of-dimes wave
        ring = [
            bm.verts.new(
                centers[i]
                + n1 * (math.cos(2.0 * math.pi * j / min_seg) * bead_r * ripple)
                + n2 * (math.sin(2.0 * math.pi * j / min_seg) * bead_r * 1.15)
            )
            for j in range(min_seg)
        ]
        rings.append(ring)

    for i in range(maj_seg):
        inext = (i + 1) % maj_seg
        u0 = 0.58 + 0.19 * (i / maj_seg)
        u1 = 0.58 + 0.19 * ((i + 1) / maj_seg)
        for j in range(min_seg):
            jnext = (j + 1) % min_seg
            v0 = 0.018 + 0.060 * (j / min_seg)
            v1 = 0.018 + 0.060 * ((j + 1) / min_seg)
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
    uv_box: Tuple[float, float, float, float] = (0.05, 0.50, 0.02, 0.075),
    smooth_faces: bool = True,
) -> int:
    """Create a genuine 3D pierced extruded + beveled plate via Blender 2D Curve fill and merge into bm."""
    cdata = bpy.data.curves.new(name="_tmp_pierced", type='CURVE')
    cdata.dimensions = '2D'
    cdata.fill_mode = 'BOTH'
    cdata.extrude = extrude_half
    cdata.bevel_depth = bevel_depth
    cdata.bevel_resolution = 0
    cdata.resolution_u = min(res_u, 4)

    for pts in splines_2d:
        sp = cdata.splines.new(type='POLY')
        sp.points.add(len(pts) - 1)
        for idx, (px, py) in enumerate(pts):
            sp.points[idx].co = (px, py, 0.0, 1.0)
        sp.use_cyclic_u = True

    cobj = bpy.data.objects.new("_tmp_pierced_obj", cdata)
    bpy.context.collection.objects.link(cobj)
    bpy.context.view_layer.update()

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = cobj.evaluated_get(depsgraph)
    tmp_mesh = bpy.data.meshes.new_from_object(eval_obj)

    tmp_bm = bmesh.new()
    tmp_bm.from_mesh(tmp_mesh)
    bmesh.ops.remove_doubles(tmp_bm, verts=tmp_bm.verts, dist=0.00035)
    bmesh.ops.dissolve_degenerate(tmp_bm, dist=0.00025, edges=tmp_bm.edges)
    sliver_faces = [f for f in tmp_bm.faces if f.calc_area() < 1e-6]
    if sliver_faces:
        bmesh.ops.delete(tmp_bm, geom=sliver_faces, context='FACES')
    tmp_bm.normal_update()

    xs = [v.co.x for v in tmp_bm.verts]
    ys = [v.co.y for v in tmp_bm.verts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    dx = max(1e-6, xmax - xmin)
    dy = max(1e-6, ymax - ymin)
    u0, u1, v0, v1 = uv_box

    vmap = {}
    for v in tmp_bm.verts:
        p_lvl = transform_2d_to_lvl(v.co.x, v.co.y, v.co.z)
        vmap[v.index] = bm.verts.new(lvl2b(p_lvl))

    added_verts = len(vmap)
    for f in tmp_bm.faces:
        try:
            nf = bm.faces.new([vmap[v.index] for v in f.verts])
            # Flat shading on front/back plate faces eliminates curved bevel shimmer across flat plates!
            nf.smooth = False if abs(f.normal.z) > 0.85 else smooth_faces
            for lp, ov in zip(nf.loops, f.verts):
                lu = u0 + (u1 - u0) * ((ov.co.x - xmin) / dx)
                lv = v0 + (v1 - v0) * ((ov.co.y - ymin) / dy)
                lp[uv_layer].uv = (lu, lv)
        except ValueError:
            pass

    tmp_bm.free()
    bpy.data.meshes.remove(tmp_mesh)
    bpy.data.objects.remove(cobj, do_unlink=True)
    bpy.data.curves.remove(cdata)
    return added_verts


def smooth_closed_poly(pts: List[Tuple[float, float]], iters: int = 2) -> List[Tuple[float, float]]:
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


# ---------------------------------------------------------------------------
# Subrosa Pandora DTT 21.0" Frame Mesh Builder
# ---------------------------------------------------------------------------
def build_subrosa_pandora_frame(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # =========================================================================
    # 1. HOURGLASS INTEGRATED HEAD TUBE + 3D EMBOSSED SUBROSA SHIELD CREST
    #    118 mm tall, crisp 47.4 mm flared Campy bearing cups with subtle
    #    machined bevel steps, 40.4 mm waist, recessed Campy 45/45 inner seats!
    # =========================================================================
    def ht_crest_disp(s_val: float, theta: float) -> float:
        dth = abs(theta - math.pi)
        un = dth / math.radians(52.0)
        vn = s_val / 0.033
        if un > 1.05 or abs(vn) > 1.05:
            return 0.0
        shield_w = 0.56 * (1.0 - 0.35 * max(0.0, -vn) ** 1.4)
        in_shield = (un < shield_w) and (vn > -0.78) and (vn < 0.74)
        h = 0.0
        if in_shield:
            edge_u = abs(un / max(0.05, shield_w))
            edge_v = abs(vn / 0.76)
            rim = max(edge_u, edge_v)
            h = 0.00085 + (0.00050 if rim > 0.76 else 0.0)
        r_arc = math.hypot(un * 0.96, (vn + 0.10) * 0.94)
        if 0.68 < r_arc < 0.95 and vn < 0.55:
            wing_bump = math.sin((r_arc - 0.68) / 0.27 * math.pi)
            h = max(h, 0.00120 * wing_bump)
        return h

    ht_profile = [
        # Bottom flared Campy cup w/ crisp outer step ring (31927.jpg mid-right!)
        (-0.0590, 0.0226, "ht_outer", 0.102),
        (-0.0574, 0.0238, "ht_outer", 0.106),
        (-0.0495, 0.0237, "ht_outer", 0.121),
        (-0.0450, 0.0225, "ht_outer", 0.130),
        (-0.0375, 0.0205, "ht_outer", 0.145),
        (-0.0300, 0.0202, "ht_outer", 0.160),
        (-0.0220, 0.0202, "ht_outer", 0.176),
        (-0.0140, 0.0202, "ht_outer", 0.192),
        (-0.0060, 0.0202, "ht_outer", 0.207),
        ( 0.0020, 0.0202, "ht_outer", 0.223),
        ( 0.0100, 0.0202, "ht_outer", 0.239),
        ( 0.0180, 0.0202, "ht_outer", 0.255),
        ( 0.0260, 0.0202, "ht_outer", 0.270),
        ( 0.0355, 0.0205, "ht_outer", 0.289),
        ( 0.0445, 0.0225, "ht_outer", 0.306),
        ( 0.0495, 0.0237, "ht_outer", 0.316),
        ( 0.0574, 0.0238, "ht_outer", 0.326),
        ( 0.0590, 0.0226, "ht_outer", 0.329),
        # Top inner chamfered Campy 45/45 bearing cup (dark satin ED-coated interior matching 31927.jpg & 31926.jpg!)
        ( 0.0590, 0.0211, "paint", 0.05),
        ( 0.0530, 0.0210, "paint", 0.05),
        ( 0.0475, 0.0176, "paint", 0.05),
        ( 0.0420, 0.0168, "paint", 0.05),
        (-0.0420, 0.0168, "paint", 0.05),
        (-0.0475, 0.0176, "paint", 0.05),
        (-0.0530, 0.0210, "paint", 0.05),
        (-0.0590, 0.0211, "paint", 0.05),
    ]
    add_revolved_shell_lvl(
        bm,
        uv,
        origin_lvl=HT_CENTER_SRC,
        axis_lvl=HT_DIR,
        ref_front_lvl=(0.0, 0.0, 1.0),
        profile=ht_profile,
        seg=36,
        closed_profile=True,
        disp_fn=ht_crest_disp,
    )

    # =========================================================================
    # 2. STEPPED EXTERNALLY-MACHINED MID BB SHELL (31927.jpg mid-left!)
    #    73.5 mm wide, bold 49.4 mm OD outer collars with smooth machined concave
    #    step down to 43.8 mm center waist, hollow 41.3 mm ID chamfered seats!
    # =========================================================================
    bb_profile = [
        (-0.0368, 0.0236, "paint", 0.05),
        (-0.0352, 0.0247, "paint", 0.05),
        (-0.0235, 0.0247, "paint", 0.05),
        (-0.0205, 0.0230, "paint", 0.05),
        (-0.0175, 0.0219, "paint", 0.05),
        ( 0.0175, 0.0219, "paint", 0.05),
        ( 0.0205, 0.0230, "paint", 0.05),
        ( 0.0235, 0.0247, "paint", 0.05),
        ( 0.0352, 0.0247, "paint", 0.05),
        ( 0.0368, 0.0236, "paint", 0.05),
        # Inner chamfered Mid bearing lip & seat (metallic glint visible at BB rim!)
        ( 0.0368, 0.0208, "metal", 0.05),
        ( 0.0220, 0.0206, "metal", 0.05),
        ( 0.0195, 0.0185, "paint", 0.05),
        (-0.0195, 0.0185, "paint", 0.05),
        (-0.0220, 0.0206, "metal", 0.05),
        (-0.0368, 0.0208, "metal", 0.05),
    ]
    add_revolved_shell_lvl(
        bm,
        uv,
        origin_lvl=BB_SRC,
        axis_lvl=(1.0, 0.0, 0.0),
        ref_front_lvl=(0.0, 0.0, 1.0),
        profile=bb_profile,
        seg=32,
        closed_profile=True,
    )

    # =========================================================================
    # 3. DOWN TUBE (34.9 mm OD) + SCULPTED CURVED TEARDROP LOWER DT GUSSET
    # =========================================================================
    dt_dir_v = Vector(HT_DT_SRC) - Vector(BB_SRC)
    dt_unit = dt_dir_v.normalized()
    dt_pts = []
    dt_rads = []
    for t in np.linspace(0.030, 0.974, 18):
        p = Vector(BB_SRC) + dt_dir_v * float(t)
        dt_pts.append((p.x, p.y, p.z))
        r = 0.01745 + (0.00035 * ((t - 0.86) / 0.14) if t > 0.86 else 0.0)
        dt_rads.append(r)

    # In clean u2b(x,y,z)=(x,z,y): tang=(0,+Y,+Z), up_hint=(0,0,+1) -> b1=(+1,0,0) RIGHT, b2=DOWN-BACK
    # ang_offset=+pi/2 (BOTTOM), ang_dir=-1 -> c=0.25 (v=0.4125) RIGHT, c=0.50 TOP, c=0.75 (v=0.5575) LEFT!
    add_lofted_tube_lvl(
        bm,
        uv,
        dt_pts,
        dt_rads,
        seg=24,
        u_range=(0.01, 0.99),
        v_range=(0.34, 0.63),
        u_along_length=True,
        ang_offset=math.pi * 0.5,
        ang_dir=-1.0,
        cap_start=False,
        cap_end=False,
        up_hint_lvl=(0.0, 1.0, 0.0),
    )

    # --- Sculpted Stamped Teardrop Lower DT Gusset (31927.jpg mid-right!) ---
    # Snug stamped teardrop wrap-around plate (~78 mm long along DT underside, 3.0 mm proud at HT)
    # hugging lower DT seamlessly into lower HT cup with crisp stamped teardrop edge!
    gus_len = 0.078
    gus_n_u = 13
    gus_n_a = 15
    dt_b_dir = (lvl2b(HT_DT_SRC) - lvl2b(BB_SRC)).normalized()
    uh_b = uvec(*lvl_dir_to_frame((0.0, 1.0, 0.0))).normalized()
    gb1, gb2 = _frame_from_tangent(dt_b_dir, up_hint=uh_b)  # gb2 points to UNDERSIDE of DT!
    gus_start_b = lvl2b(HT_DT_SRC) - dt_b_dir * 0.014
    gus_outer = []
    gus_inner = []
    for i in range(gus_n_u):
        t = i / (gus_n_u - 1)  # 0 at HT, 1 at rounded teardrop tip
        span_rad = math.radians(82.0) * math.pow(max(0.018, 1.0 - t * t), 0.56)
        proud = 0.0031 * (1.0 - 0.72 * (t ** 1.45)) + 0.0005
        ht_flare = 0.0020 * math.pow(max(0.0, 1.0 - t / 0.30), 2.0)
        p_c = gus_start_b - dt_b_dir * (t * gus_len)
        row_o = []
        row_i = []
        for j in range(gus_n_a):
            s = (j / (gus_n_a - 1)) * 2.0 - 1.0
            ang = s * span_rad
            edge_k = math.cos(s * math.pi * 0.5) ** 0.32
            r_o = 0.01755 + proud * edge_k + ht_flare * (0.35 + 0.65 * math.cos(ang))
            r_i = 0.01685
            radial = gb2 * math.cos(ang) + gb1 * math.sin(ang)
            row_o.append(bm.verts.new(p_c + radial * r_o))
            row_i.append(bm.verts.new(p_c + radial * r_i))
        gus_outer.append(row_o)
        gus_inner.append(row_i)

    for i in range(gus_n_u - 1):
        for j in range(gus_n_a - 1):
            f = bm.faces.new((gus_outer[i][j], gus_outer[i][j + 1], gus_outer[i + 1][j + 1], gus_outer[i + 1][j]))
            f.smooth = True
            for lp in f.loops:
                lp[uv].uv = (0.25, 0.045)
    for i in range(gus_n_u - 1):
        f1 = bm.faces.new((gus_inner[i][0], gus_outer[i][0], gus_outer[i + 1][0], gus_inner[i + 1][0]))
        f2 = bm.faces.new((gus_outer[i][-1], gus_inner[i][-1], gus_inner[i + 1][-1], gus_outer[i + 1][-1]))
        for f in (f1, f2):
            f.smooth = False
            for lp in f.loops:
                lp[uv].uv = (0.66, 0.045)
    for j in range(gus_n_a - 1):
        f = bm.faces.new((gus_outer[-1][j], gus_outer[-1][j + 1], gus_inner[-1][j + 1], gus_inner[-1][j]))
        f.smooth = False
        for lp in f.loops:
            lp[uv].uv = (0.66, 0.045)

    # =========================================================================
    # 4. SEAT TUBE (31.8 mm OD) + INTEGRATED SLOTTED SEAT CLAMP & ALLEN BOLT
    # =========================================================================
    st_pts = []
    st_rads = []
    for s in np.linspace(0.016, ST_TOP_LEN - 0.022, 12):
        st_pts.append((0.0, float(s) * ST_DIR[1], float(s) * ST_DIR[2]))
        st_rads.append(0.0159)
    add_lofted_tube_lvl(
        bm,
        uv,
        st_pts,
        st_rads,
        seg=24,
        u_range=(0.54, 0.99),
        v_range=(0.10, 0.33),
        u_along_length=False,
        ang_offset=0.0,
        ang_dir=1.0,
        cap_start=False,
        cap_end=False,
        up_hint_lvl=(0.0, 0.0, 1.0),
    )

    # Integrated Investment-Cast Slotted Seat Clamp Collar (31926.jpg bottom & 31924.jpg!)
    collar_s0 = ST_TOP_LEN - 0.023
    collar_s1 = ST_TOP_LEN
    st_ax_b = uvec(*lvl_dir_to_frame(ST_DIR)).normalized()
    st_fr_raw = uvec(*lvl_dir_to_frame((0.0, 0.0, 1.0)))
    st_fr_b = (st_fr_raw - st_ax_b * st_fr_raw.dot(st_ax_b)).normalized()
    st_rt_b = st_fr_b.cross(st_ax_b).normalized()  # +X (bike right)
    st_orig_b = lvl2b(BB_SRC)

    slot_half_ang = math.radians(8.5)
    c_seg = 22
    c_prof = [
        (collar_s0, 0.0160),
        (collar_s0 + 0.003, 0.0176),
        (collar_s1 - 0.002, 0.0177),
        (collar_s1, 0.0166),
        (collar_s1, 0.0128),
        (collar_s0 - 0.012, 0.0128),
    ]
    c_rings = []
    for cs, cr in c_prof:
        ring = []
        for k in range(c_seg):
            theta = slot_half_ang + (2.0 * math.pi - 2.0 * slot_half_ang) * (k / (c_seg - 1))
            radial = (-st_fr_b) * math.cos(theta) + st_rt_b * math.sin(theta)
            ring.append(bm.verts.new(st_orig_b + st_ax_b * cs + radial * cr))
        c_rings.append(ring)
    for i in range(len(c_rings)):
        inext = (i + 1) % len(c_rings)
        for k in range(c_seg - 1):
            f = bm.faces.new((c_rings[i][k], c_rings[i][k + 1], c_rings[inext][k + 1], c_rings[inext][k]))
            f.smooth = (i in (1, 4))
            for lp in f.loops:
                lp[uv].uv = (0.20, 0.045)
    for end_k, rev in [(0, True), (c_seg - 1, False)]:
        pts_cap = [c_rings[i][end_k] for i in range(len(c_rings))]
        if rev:
            pts_cap.reverse()
        f = bm.faces.new(pts_cap)
        f.smooth = False
        for lp in f.loops:
            lp[uv].uv = (0.20, 0.045)

    # Sculpted rear pinch ears + horizontal stainless Allen pinch bolt
    clamp_mid_s = ST_TOP_LEN - 0.0105
    for side in (-1.0, 1.0):
        p_ear_in = st_orig_b + st_ax_b * clamp_mid_s - st_fr_b * 0.0195 + st_rt_b * (side * 0.0028)
        p_ear_out = st_orig_b + st_ax_b * clamp_mid_s - st_fr_b * 0.0195 + st_rt_b * (side * 0.0106)
        eb1, eb2 = _frame_from_tangent((p_ear_out - p_ear_in).normalized())
        er_in, er_out = [], []
        for s_k in range(12):
            ang = 2.0 * math.pi * s_k / 12
            rad_v = eb1 * math.cos(ang) + eb2 * math.sin(ang)
            er_in.append(bm.verts.new(p_ear_in + rad_v * 0.0068))
            er_out.append(bm.verts.new(p_ear_out + rad_v * 0.0064))
        for s_k in range(12):
            sn = (s_k + 1) % 12
            f = bm.faces.new((er_in[s_k], er_in[sn], er_out[sn], er_out[s_k]))
            f.smooth = True
            for lp in f.loops:
                lp[uv].uv = (0.20, 0.045)
        for cap_r, rev in [(er_in, True), (er_out, False)]:
            f = bm.faces.new(list(reversed(cap_r)) if rev else cap_r)
            f.smooth = False
            for lp in f.loops:
                lp[uv].uv = (0.20, 0.045)

    p_bolt0 = st_orig_b + st_ax_b * clamp_mid_s - st_fr_b * 0.0195 - st_rt_b * 0.0124
    p_bolt1 = st_orig_b + st_ax_b * clamp_mid_s - st_fr_b * 0.0195 + st_rt_b * 0.0124
    bb1, bb2 = _frame_from_tangent((p_bolt1 - p_bolt0).normalized())
    b_rings = []
    for bt, br in [(0.0, 0.0046), (0.18, 0.0046), (0.20, 0.0031), (0.80, 0.0031), (0.82, 0.0046), (1.0, 0.0046)]:
        pc = p_bolt0.lerp(p_bolt1, bt)
        b_rings.append([bm.verts.new(pc + (bb1 * math.cos(2 * math.pi * k / 10) + bb2 * math.sin(2 * math.pi * k / 10)) * br) for k in range(10)])
    for i in range(len(b_rings) - 1):
        for k in range(10):
            kn = (k + 1) % 10
            f = bm.faces.new((b_rings[i][k], b_rings[i][kn], b_rings[i + 1][kn], b_rings[i + 1][k]))
            f.smooth = True
            for lp in f.loops:
                lp[uv].uv = (0.88, 0.045)
    for cap_r, rev in [(b_rings[0], True), (b_rings[-1], False)]:
        f = bm.faces.new(list(reversed(cap_r)) if rev else cap_r)
        f.smooth = False
        for lp in f.loops:
            lp[uv].uv = (0.88, 0.045)

    # =========================================================================
    # 5. ICONIC TWIN DOUBLE TOP TUBE (DTT) -> CONTINUOUS WISHBONE SEATSTAY WRAP!
    # =========================================================================
    def build_dtt_and_seatstay(side: float) -> None:
        # side = +1.0 (RIGHT +X), -1.0 (LEFT -X)
        # x = ±13.6 mm at HT (r = 9.4 mm -> 8.4 mm clear open slot down center!)
        # Gently splays to x = ±20.6 mm straddling & welding onto 31.8 mm seat tube
        p_ht = Vector((side * 0.0136, HT_TT_SRC[1], HT_TT_SRC[2] - 0.010))
        tt_pts_lvl = []
        tt_rads = []
        n_tt = 14
        for i in range(n_tt):
            t = i / (n_tt - 1)  # 0 at ST, 1 at HT
            sx = side * (0.0136 + (0.0206 - 0.0136) * ((1.0 - t) ** 1.15))
            py = ST_TT_SRC[1] + (HT_TT_SRC[1] - ST_TT_SRC[1]) * t
            pz = ST_TT_SRC[2] + (p_ht.z - ST_TT_SRC[2]) * t
            tt_pts_lvl.append((sx, py, pz))
            tt_rads.append(0.0094)

        if side > 0:
            # RIGHT tube (+X): u increases ST -> HT (left-to-right when viewed from right!)
            # ang_offset = +0.94*pi (-11 deg) centers SUBROSA right on side flank while wrapping top shoulder for top-down!
            add_lofted_tube_lvl(
                bm,
                uv,
                tt_pts_lvl,
                tt_rads,
                seg=22,
                u_range=(0.01, 0.99),
                v_range=(0.82, 0.99),
                u_along_length=True,
                ang_offset=0.94 * math.pi,
                ang_dir=-1.0,
                cap_start=False,
                cap_end=False,
                up_hint_lvl=(0.0, 1.0, 0.0),
            )
        else:
            # LEFT tube (-X): reversed so u increases HT -> ST (left-to-right when viewed from left!)
            add_lofted_tube_lvl(
                bm,
                uv,
                list(reversed(tt_pts_lvl)),
                list(reversed(tt_rads)),
                seg=22,
                u_range=(0.01, 0.99),
                v_range=(0.64, 0.81),
                u_along_length=True,
                ang_offset=0.94 * math.pi,
                ang_dir=-1.0,
                cap_start=False,
                cap_end=False,
                up_hint_lvl=(0.0, 1.0, 0.0),
            )

        # Continuous wishbone shoulder bend behind ST -> tapered seatstay to rear dropout (31926.jpg bottom!)
        drop_ss = Vector((side * 0.0575, REAR_AXLE_SRC[1] + 0.0115, REAR_AXLE_SRC[2] + 0.0225))
        tt_back_dir = (Vector(ST_TT_SRC) - Vector(HT_TT_SRC)).normalized()
        shoulder_pt = Vector((
            side * 0.0445,
            ST_TT_SRC[1] - 0.045,
            ST_TT_SRC[2] - 0.056,
        ))
        seg1_pts = []
        c0 = Vector((side * 0.0206, ST_TT_SRC[1], ST_TT_SRC[2]))
        c1 = c0 + Vector((side * 0.009, tt_back_dir.y * 0.024, tt_back_dir.z * 0.024))
        c2 = Vector((side * 0.0425, ST_TT_SRC[1] - 0.018, ST_TT_SRC[2] - 0.030))
        c3 = shoulder_pt
        for i in range(10):
            t = i / 9.0
            mt = 1.0 - t
            p = c0 * (mt**3) + c1 * (3 * mt**2 * t) + c2 * (3 * mt * t**2) + c3 * (t**3)
            seg1_pts.append((p.x, p.y, p.z))

        seg2_pts = []
        d0 = shoulder_pt
        d1 = shoulder_pt.lerp(drop_ss, 0.30) + Vector((side * 0.0048, 0.004, 0.0))
        d2 = shoulder_pt.lerp(drop_ss, 0.70) + Vector((side * 0.0022, 0.002, 0.0))
        d3 = drop_ss
        for i in range(1, 13):
            t = i / 12.0
            mt = 1.0 - t
            p = d0 * (mt**3) + d1 * (3 * mt**2 * t) + d2 * (3 * mt * t**2) + d3 * (t**3)
            seg2_pts.append((p.x, p.y, p.z))

        ss_pts = seg1_pts + seg2_pts
        ss_rads = [0.0094 * (1.0 - idx / (len(ss_pts) - 1)) + 0.0068 * (idx / (len(ss_pts) - 1)) for idx in range(len(ss_pts))]

        add_lofted_tube_lvl(
            bm,
            uv,
            ss_pts,
            ss_rads,
            seg=16,
            u_range=(0.06, 0.48),
            v_range=(0.02, 0.075),
            u_along_length=True,
            cap_start=False,
            cap_end=True,
            up_hint_lvl=(0.0, 1.0, 0.0),
        )

        # Subtle removable inner seatstay brake hardware boss (31924.jpg!)
        boss_base = shoulder_pt.lerp(drop_ss, 0.62) + Vector((-side * 0.003, -0.004, 0.0))
        boss_tip = boss_base + Vector((-side * 0.006, -0.008, 0.003))
        add_lofted_tube_lvl(
            bm,
            uv,
            [(boss_base.x, boss_base.y, boss_base.z), (boss_tip.x, boss_tip.y, boss_tip.z)],
            [0.0042, 0.0035],
            seg=10,
            u_range=(0.08, 0.40),
            v_range=(0.02, 0.07),
            cap_start=True,
            cap_end=True,
        )

    build_dtt_and_seatstay(+1.0)
    build_dtt_and_seatstay(-1.0)

    # Subtle tubular seatstay bridge below wishbone bend (31926.jpg bottom!)
    ss_br_y = ST_TT_SRC[1] - 0.066
    ss_br_z = ST_TT_SRC[2] - 0.080
    add_lofted_tube_lvl(
        bm,
        uv,
        [(-0.0465, ss_br_y, ss_br_z), (0.0, ss_br_y, ss_br_z), (0.0465, ss_br_y, ss_br_z)],
        [0.0060, 0.0056, 0.0060],
        seg=12,
        u_range=(0.08, 0.45),
        v_range=(0.02, 0.075),
        cap_start=False,
        cap_end=False,
        up_hint_lvl=(0.0, 1.0, 0.0),
    )

    # =========================================================================
    # 6. S-BEND TAPERED CHAINSTAYS (31927.jpg mid-left!)
    # =========================================================================
    def cs_centerline_lvl(side: float, t: float) -> Tuple[float, float, float]:
        p0 = Vector((side * 0.0272, -0.0020, -0.0170))
        p1 = Vector((side * 0.0365, -0.0095, -0.0760))
        p2 = Vector((side * 0.0540, -0.0255, -0.1750))
        p3 = Vector((side * 0.0575, REAR_AXLE_SRC[1] - 0.0110, REAR_AXLE_SRC[2] + 0.0210))
        mt = 1.0 - t
        p = p0 * (mt**3) + p1 * (3 * mt**2 * t) + p2 * (3 * mt * t**2) + p3 * (t**3)
        return (p.x, p.y, p.z)

    for side in (-1.0, 1.0):
        cs_pts = [cs_centerline_lvl(side, i / 18.0) for i in range(19)]
        cs_rads = [0.0099 * (1.0 - i / 18.0) + 0.0072 * (i / 18.0) for i in range(19)]
        add_lofted_tube_lvl(
            bm,
            uv,
            cs_pts,
            cs_rads,
            seg=16,
            u_range=(0.06, 0.48),
            v_range=(0.02, 0.075),
            u_along_length=True,
            cap_start=False,
            cap_end=True,
            up_hint_lvl=(0.0, 1.0, 0.0),
        )

    # =========================================================================
    # 7. GENUINE 3D PIERCED LASER-CUT GOTHIC SCROLLWORK CHAINSTAY BRIDGE!
    #    1:1 MATCH to 31927.jpg mid-left:
    #    - True 5.6 mm thick laser-cut steel scrollwork plate welded right behind BB
    #    - Open baroque X-scroll center + curled C-scroll / S-volute gothic lattice
    #    - 13 genuine through-cut pierced teardrop/comma/diamond openings!
    # =========================================================================
    cs_bridge_p_front = cs_centerline_lvl(+1.0, 0.09)
    cs_bridge_p_mid = cs_centerline_lvl(+1.0, 0.155)
    cs_bridge_p_back = cs_centerline_lvl(+1.0, 0.22)
    W_b = cs_bridge_p_mid[0] - 0.0010   # spans cleanly into both CS inner walls (~32 mm half-width)
    H_b = 0.0155                        # ~31 mm fore-aft depth
    bridge_center_y = cs_bridge_p_mid[1]
    bridge_center_z = cs_bridge_p_mid[2]
    b_dy = cs_bridge_p_back[1] - cs_bridge_p_front[1]
    b_dz = cs_bridge_p_back[2] - cs_bridge_p_front[2]
    b_norm_len = math.hypot(b_dy, b_dz)
    b_fwd_y, b_fwd_z = -b_dy / b_norm_len, -b_dz / b_norm_len
    b_up_y, b_up_z = b_fwd_z, -b_fwd_y

    # Ornate baroque C-scroll outer silhouette matching 31927.jpg mid-left (4-way symmetric)
    q1_outer = [
        (0.000 * W_b, 0.56 * H_b),
        (0.085 * W_b, 0.62 * H_b),
        (0.170 * W_b, 0.94 * H_b),
        (0.305 * W_b, 1.06 * H_b),   # inner scroll ear lobe
        (0.435 * W_b, 0.90 * H_b),
        (0.495 * W_b, 0.52 * H_b),   # deep gothic concave waist notch
        (0.565 * W_b, 0.68 * H_b),
        (0.660 * W_b, 1.00 * H_b),
        (0.805 * W_b, 1.08 * H_b),   # outer baroque C-scroll lobe
        (0.935 * W_b, 0.94 * H_b),
        (1.045 * W_b, 0.66 * H_b),   # weld bracket hugging chainstay wall
        (1.045 * W_b, 0.14 * H_b),
    ]
    outer_pts = (
        q1_outer
        + [(x, -y) for (x, y) in reversed(q1_outer)]
        + [(-x, -y) for (x, y) in q1_outer]
        + [(-x, y) for (x, y) in reversed(q1_outer)]
    )
    outer_smooth = smooth_closed_poly(outer_pts, iters=2)

    bridge_splines = [outer_smooth]

    # 13 GRACEFUL CURVED GOTHIC PIERCED OPENINGS (open baroque filigree lattice — 31927.jpg mid-left!):
    # 0) Center open gothic diamond eyelet (breaks up any flat center bar!)
    h_center0 = [
        ( 0.000 * W_b,  0.27 * H_b),
        ( 0.095 * W_b,  0.00 * H_b),
        ( 0.000 * W_b, -0.27 * H_b),
        (-0.095 * W_b,  0.00 * H_b),
    ]
    bridge_splines.append(smooth_closed_poly(h_center0, iters=2))

    # 1) 2 Flanking central gothic teardrop/lancet cutouts
    for sx in (-1.0, 1.0):
        h_ctr = [
            (sx * 0.150 * W_b,  0.00 * H_b),
            (sx * 0.240 * W_b,  0.22 * H_b),
            (sx * 0.345 * W_b,  0.00 * H_b),
            (sx * 0.240 * W_b, -0.22 * H_b),
        ]
        bridge_splines.append(smooth_closed_poly(h_ctr, iters=2))

    # 2) 4 Inner curled baroque comma/kidney scroll piercings
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            h_in = [
                (sx * 0.115 * W_b, sy * 0.44 * H_b),
                (sx * 0.205 * W_b, sy * 0.80 * H_b),
                (sx * 0.355 * W_b, sy * 0.82 * H_b),
                (sx * 0.430 * W_b, sy * 0.56 * H_b),
                (sx * 0.385 * W_b, sy * 0.26 * H_b),
                (sx * 0.255 * W_b, sy * 0.28 * H_b),
            ]
            bridge_splines.append(smooth_closed_poly(h_in, iters=2))

    # 3) 4 Outer curled baroque C-scroll volute piercings near the chainstays!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            h_out = [
                (sx * 0.590 * W_b, sy * 0.30 * H_b),
                (sx * 0.655 * W_b, sy * 0.76 * H_b),
                (sx * 0.805 * W_b, sy * 0.84 * H_b),
                (sx * 0.900 * W_b, sy * 0.56 * H_b),
                (sx * 0.860 * W_b, sy * 0.22 * H_b),
                (sx * 0.720 * W_b, sy * 0.16 * H_b),
            ]
            bridge_splines.append(smooth_closed_poly(h_out, iters=2))

    # 4) 2 Outer-middle narrow horizontal teardrop slots between inner & outer scroll clusters
    for sx in (-1.0, 1.0):
        h_side = [
            (sx * 0.420 * W_b,  0.00 * H_b),
            (sx * 0.520 * W_b,  0.22 * H_b),
            (sx * 0.610 * W_b,  0.00 * H_b),
            (sx * 0.520 * W_b, -0.22 * H_b),
        ]
        bridge_splines.append(smooth_closed_poly(h_side, iters=2))

    def bridge_2d_to_lvl(px: float, py: float, pz: float) -> Tuple[float, float, float]:
        arch = -0.0024 * (1.0 - (px / max(1e-4, W_b)) ** 2)
        py_a = py + arch
        return (
            px,
            bridge_center_y + py_a * b_fwd_y + pz * b_up_y,
            bridge_center_z + py_a * b_fwd_z + pz * b_up_z,
        )

    bridge_verts = merge_2d_extruded_curve_into_bm(
        bm,
        uv,
        bridge_splines,
        extrude_half=0.00245,  # ~5.8 mm bold laser-cut gothic steel plate matching 31927.jpg mid-left!
        bevel_depth=0.00055,
        res_u=2,
        transform_2d_to_lvl=bridge_2d_to_lvl,
        uv_box=(0.06, 0.48, 0.02, 0.075),
        smooth_faces=True,
    )

    # =========================================================================
    # 8. COMPACT 5.5 mm HEAT-TREATED SLOTTED REAR DROPOUTS (31924.jpg!)
    # =========================================================================
    drop_poly = [
        (-0.0175,  0.0071),
        (-0.0185,  0.0110),
        (-0.0155,  0.0155),
        (-0.0075,  0.0185),
        ( 0.0120,  0.0225),
        ( 0.0255,  0.0195),
        ( 0.0295,  0.0105),
        ( 0.0295, -0.0105),
        ( 0.0250, -0.0190),
        ( 0.0110, -0.0205),
        (-0.0075, -0.0175),
        (-0.0155, -0.0150),
        (-0.0185, -0.0110),
        (-0.0175, -0.0071),
        ( 0.0055, -0.0071),
        ( 0.0105, -0.0052),
        ( 0.0126,  0.0000),
        ( 0.0105,  0.0052),
        ( 0.0055,  0.0071),
    ]
    drop_smooth = smooth_closed_poly(drop_poly, iters=1)
    for side in (-1.0, 1.0):
        x_mid = side * 0.05775

        def make_drop_xform(xm: float):
            def _xf(px: float, py: float, pz: float) -> Tuple[float, float, float]:
                return (xm + pz, REAR_AXLE_SRC[1] + py, REAR_AXLE_SRC[2] + px)
            return _xf

        merge_2d_extruded_curve_into_bm(
            bm,
            uv,
            [drop_smooth],
            extrude_half=0.00235,
            bevel_depth=0.00040,
            res_u=2,
            transform_2d_to_lvl=make_drop_xform(x_mid),
            uv_box=(0.06, 0.48, 0.02, 0.075),
            smooth_faces=True,
        )

    # =========================================================================
    # 9. TRUE SADDLE-MITERED 3D TIG WELD BEADS AT EVERY TUBE JUNCTION!
    #    Every weld bead is projected directly onto the curved parent cylinder
    #    so it wraps tightly around the saddle joint with ZERO floating collars!
    # =========================================================================
    # DT -> BB saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=BB_SRC, child_dir_lvl=(dt_unit.x, dt_unit.y, dt_unit.z), child_r=0.01745,
        parent_origin_lvl=BB_SRC, parent_axis_lvl=(1.0, 0.0, 0.0), parent_r=0.0222,
        bead_r=0.0022, maj_seg=28, min_seg=8,
    )
    # DT -> HT saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=HT_DT_SRC, child_dir_lvl=(-dt_unit.x, -dt_unit.y, -dt_unit.z), child_r=0.0177,
        parent_origin_lvl=HT_CENTER_SRC, parent_axis_lvl=HT_DIR, parent_r=0.0204,
        bead_r=0.0021, maj_seg=28, min_seg=8,
    )
    # ST -> BB saddle weld
    add_saddle_weld_lvl(
        bm, uv,
        child_pt_lvl=BB_SRC, child_dir_lvl=ST_DIR, child_r=0.0159,
        parent_origin_lvl=BB_SRC, parent_axis_lvl=(1.0, 0.0, 0.0), parent_r=0.0222,
        bead_r=0.0021, maj_seg=24, min_seg=8,
    )
    # Twin TT -> HT saddle welds (left & right!)
    tt_back_n = (Vector(ST_TT_SRC) - Vector(HT_TT_SRC)).normalized()
    for side in (-1.0, 1.0):
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=(side * 0.0136, HT_TT_SRC[1], HT_TT_SRC[2]),
            child_dir_lvl=(tt_back_n.x, tt_back_n.y, tt_back_n.z),
            child_r=0.0094,
            parent_origin_lvl=HT_CENTER_SRC, parent_axis_lvl=HT_DIR, parent_r=0.0204,
            bead_r=0.0017, maj_seg=22, min_seg=6,
        )
        # CS -> BB outer bearing cup saddle welds (prominent in 31927.jpg mid-left!)
        cs_p0 = Vector(cs_centerline_lvl(side, 0.0))
        cs_p1 = Vector(cs_centerline_lvl(side, 0.08))
        cs_t = (cs_p1 - cs_p0).normalized()
        add_saddle_weld_lvl(
            bm, uv,
            child_pt_lvl=(side * 0.0272, -0.0020, 0.0),
            child_dir_lvl=(cs_t.x, cs_t.y, cs_t.z),
            child_r=0.0099,
            parent_origin_lvl=BB_SRC, parent_axis_lvl=(1.0, 0.0, 0.0), parent_r=0.0246,
            bead_r=0.0021, maj_seg=24, min_seg=8,
        )

    # Finalize clean manifold mesh + remove sub-millimeter duplicates/slivers
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00012)
    bmesh.ops.dissolve_degenerate(bm, dist=0.00012, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BMX_Frame_Brosuba_PandoraDTT")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BMX_Frame_Brosuba_PandoraDTT", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True

    mod = obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
    mod.split_angle = math.radians(46.0)
    mod.use_edge_angle = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)

    print(f"[SubrosaDTT] Built mesh: verts={len(obj.data.vertices)}, polys={len(obj.data.polygons)} (bridge_raw_verts={bridge_verts})")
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
    bsdf.inputs["Coat Weight"].default_value = cfg["coat"]
    bsdf.inputs["Coat Roughness"].default_value = 0.07 if cfg["mode"] == "stealth" else 0.18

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
    nm.inputs["Strength"].default_value = 1.15
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    img_m = bpy.data.images.load(str(TEX_DIR / mask_file), check_existing=True)
    img_m.colorspace_settings.name = 'Non-Color'
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = img_m
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tm.outputs["Color"], sep.inputs["Color"])

    m_mul = nt.nodes.new("ShaderNodeMath")
    m_mul.operation = 'MULTIPLY'
    m_mul.inputs[1].default_value = max(0.15, cfg["metal"] / (0.20 if cfg["mode"] == "stealth" else 0.32))
    nt.links.new(sep.outputs["Red"], m_mul.inputs[0])
    m_clamp = nt.nodes.new("ShaderNodeClamp")
    nt.links.new(m_mul.outputs["Value"], m_clamp.inputs["Value"])
    nt.links.new(m_clamp.outputs["Result"], bsdf.inputs["Metallic"])

    sm_mul = nt.nodes.new("ShaderNodeMath")
    sm_mul.operation = 'MULTIPLY'
    sm_mul.inputs[1].default_value = cfg["smooth"] / (0.86 if cfg["mode"] == "stealth" else 0.56)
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


def setup_world_and_lights(white_bg: bool = True, transparent: bool = False) -> List[bpy.types.Object]:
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
    if white_bg:
        # Pure crisp white camera background + balanced studio reflection ambient (so Black stays deep satin black!)
        lp = nt.nodes.new("ShaderNodeLightPath")
        bg_cam = nt.nodes.new("ShaderNodeBackground")
        bg_cam.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        bg_cam.inputs["Strength"].default_value = 4.6
        bg_env = nt.nodes.new("ShaderNodeBackground")
        bg_env.inputs["Color"].default_value = (0.30, 0.32, 0.35, 1.0)
        bg_env.inputs["Strength"].default_value = 0.65
        mix_w = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix_w.inputs["Fac"])
        nt.links.new(bg_env.outputs["Background"], mix_w.inputs[1])
        nt.links.new(bg_cam.outputs["Background"], mix_w.inputs[2])
        nt.links.new(mix_w.outputs["Shader"], out_w.inputs["Surface"])
    else:
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (0.045, 0.050, 0.062, 1.0)
        bg.inputs["Strength"].default_value = 0.80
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

    # Studio softboxes around right (+X), front (+Y), top (+Z), and bottom bounce (-Z)
    add_area("KeyLight",     ( 2.1,  1.2,  1.9), (0.0, -0.35, -0.05), 290.0, 1.8, (1.0, 0.98, 0.96))
    add_area("FillLight",    (-2.0, -1.4,  1.2), (0.0, -0.35, -0.05), 140.0, 2.2, (0.90, 0.94, 1.0))
    add_area("RimLight",     ( 1.4, -2.0,  1.6), (0.0, -0.35, -0.05), 210.0, 1.8, (0.97, 0.99, 1.0))
    add_area("BottomBounce", ( 0.5,  0.1, -1.7), (0.0, -0.45, -0.15), 230.0, 2.0, (0.98, 0.99, 1.0))
    add_area("TopStrip",     ( 0.0,  0.4,  2.4), (0.0, -0.25,  0.0), 185.0, 2.2, (1.0, 1.0, 1.0))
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
        # Exact look-at basis with custom screen-up vector!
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
    """Render 6-Panel Gauntlet Visual Comparison Sheet matching ALL 3 reference photos 1:1."""
    bb_b = lvl2b(BB_SRC)
    ht_b = lvl2b(HT_CENTER_SRC)
    ht_top_b = lvl2b(HT_TOP_SRC)
    rw_b = lvl2b(REAR_AXLE_SRC)
    bridge_b = lvl2b((0.0, -0.012, -0.068))

    tmp_files = []
    def tmp_p(name: str) -> Path:
        p = OUT_DIR / f"_gauntlet_{name}.png"
        tmp_files.append(p)
        return p

    lights = setup_world_and_lights(white_bg=True, transparent=False)

    def set_mat(cname: str):
        base_obj.data.materials.clear()
        base_obj.data.materials.append(mats[cname])

    # --- PANEL 1: Straight Right-Side Profile (+X camera -> HT on RIGHT, matching 31927.jpg top!) ---
    set_mat("Black")
    base_obj.location = Vector((0, 0, 0))
    base_obj.rotation_euler = Euler((0, 0, 0), 'XYZ')
    bpy.context.view_layer.update()
    mid_profile = Vector((0.0, (ht_b.y + rw_b.y) * 0.5, (ht_top_b.z + bb_b.z) * 0.52))
    render_camera(
        "P1_SideProfile",
        loc=(+1.85, mid_profile.y, mid_profile.z),
        target=mid_profile,
        lens=85.0,
        w=960,
        h=540,
        out_path=tmp_p("p1"),
        ortho_scale=1.02,
    )

    # --- PANEL 2: Mid BB + 3D Pierced Gothic Scrollwork Chainstay Bridge bottom-up (31927.jpg mid-left!) ---
    # Rotate frame into Level Bike Space (+15 deg around X), look UP & slightly forward so PURE WHITE sky
    # shines cleanly straight through all 13 pierced gothic cutouts, with BB on RIGHT and stays going LEFT!
    base_obj.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    mw = base_obj.matrix_world
    bb_w = mw @ bb_b
    br_w = mw @ lvl2b((0.0, -0.010, -0.058))
    mid_bb_br = bb_w.lerp(br_w, 0.48)
    render_camera(
        "P2_BB_Bridge",
        loc=(mid_bb_br.x, mid_bb_br.y - 0.10, mid_bb_br.z - 0.33),
        target=mid_bb_br,
        lens=88.0,
        w=960,
        h=540,
        out_path=tmp_p("p2"),
        up_vec=Vector((+1.0, 0.0, 0.0)),
    )

    # --- PANEL 3: Head Tube + Embossed Crest + Teardrop DT Gusset + SUBROSA DTT Logo (31927.jpg mid-right!) ---
    base_obj.rotation_euler = Euler((0, 0, 0), 'XYZ')
    bpy.context.view_layer.update()
    p3_tgt = Vector((0.0, -0.072, -0.002))
    render_camera(
        "P3_HT_Detail",
        loc=(+0.68, 0.095, +0.004),
        target=p3_tgt,
        lens=86.0,
        w=960,
        h=540,
        out_path=tmp_p("p3"),
    )

    # --- PANEL 4: Top-Down Head Tube + Twin Top Tube Open Slot Closeup (31927.jpg bottom-left!) ---
    p4_tgt = Vector((0.0, -0.095, 0.025))
    render_camera(
        "P4_TopDown_DTT",
        loc=(0.0, -0.095, +0.54),
        target=p4_tgt,
        lens=88.0,
        w=960,
        h=540,
        out_path=tmp_p("p4"),
        up_vec=Vector((-1.0, 0.0, 0.0)),
    )

    # --- PANEL 5: 4-Colorway Overhead Lineup: Purple, Brown, White, Black (31926.jpg bottom!) ---
    base_obj.hide_render = True
    lineup_objs = []
    # Exact 1:1 recreation of 31926.jpg bottom:
    # Each frame upright with slight forward lean (-10 deg) viewed from front-above:
    # Bottom = full embossed SUB/ROSA HT + hollow top bearing cup;
    # Middle = parallel twin top tubes w/ SUBROSA & open slot;
    # Top = slotted seat clamp + wide bent wishbone shoulders & tapered seatstays!
    lineup_specs = [
        ("Purple", +0.345),
        ("Brown",  +0.115),
        ("White",  -0.115),
        ("Black",  -0.345),
    ]
    for cname, bx in lineup_specs:
        dup = bpy.data.objects.new(f"Lineup_{cname}", base_obj.data.copy())
        dup.data.materials.clear()
        dup.data.materials.append(mats[cname])
        bpy.context.collection.objects.link(dup)
        dup.location = Vector((bx, 0.0, 0.0))
        dup.rotation_euler = Euler((math.radians(-10.0), 0.0, 0.0), 'XYZ')
        lineup_objs.append(dup)
    bpy.context.view_layer.update()
    render_camera(
        "P5_Overhead_4Colors",
        loc=(0.0, 0.90, 0.96),
        target=(0.0, -0.26, -0.01),
        lens=44.0,
        w=960,
        h=540,
        out_path=tmp_p("p5"),
    )
    for o in lineup_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    base_obj.hide_render = False

    # --- PANEL 6: 3/4-Side Stealth Black (Unique) showing Dropouts, Brake Bosses & Tonal Filigree (31924.jpg!) ---
    set_mat("Unique")
    base_obj.rotation_euler = Euler((math.radians(8.0), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    mw = base_obj.matrix_world
    mid6 = mw @ Vector((0.0, -0.42, -0.075))
    render_camera(
        "P6_Stealth_3Quarter",
        loc=(+1.78, mid6.y - 0.34, mid6.z + 0.14),
        target=mid6,
        lens=68.0,
        w=960,
        h=540,
        out_path=tmp_p("p6"),
    )

    sheet = Image.new("RGB", (1920, 1620), (242, 244, 248))
    panels = [
        ("p1", 0,    0,    "1. SIDE PROFILE — BLACK (compare 31927.jpg top)"),
        ("p2", 960,  0,    "2. MID BB + 3D PIERCED SCROLLWORK BRIDGE (compare 31927.jpg mid-left)"),
        ("p3", 0,    540,  "3. HT + EMBOSSED CREST + TEARDROP GUSSET + BROSUBA (compare 31927.jpg mid-right)"),
        ("p4", 960,  540,  "4. TOP-DOWN HT + TWIN TOP TUBE OPEN SLOT (compare 31927.jpg bottom-left)"),
        ("p5", 0,    1080, "5. 4-COLORWAY OVERHEAD: PURPLE · BROWN · WHITE · BLACK (compare 31926.jpg)"),
        ("p6", 960,  1080, "6. STEALTH BLACK (UNIQUE) 3/4 VIEW + DROPOUTS & FILIGREE (compare 31924.jpg)"),
    ]
    draw = ImageDraw.Draw(sheet)
    f_lbl = load_font(20, serif=False, bold=True)
    for tag, px, py, title in panels:
        im = Image.open(OUT_DIR / f"_gauntlet_{tag}.png").convert("RGB")
        sheet.paste(im, (px, py))
        draw.rectangle([px, py, px + 960, py + 34], fill=(22, 24, 30))
        draw.text((px + 14, py + 6), title, fill=(240, 242, 246), font=f_lbl)
        draw.rectangle([px, py, px + 959, py + 539], outline=(180, 185, 195), width=2)

    gauntlet_path = OUT_DIR / "gauntlet_sheet.png"
    sheet.save(gauntlet_path)
    for p in tmp_files:
        p.unlink(missing_ok=True)
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)
    print(f"[SubrosaDTT] Saved 6-panel Gauntlet sheet -> {gauntlet_path}")


def render_icons_and_cover(base_obj: bpy.types.Object, mats: Dict[str, bpy.types.Material]) -> None:
    """Render 5 transparent 256x256 shop icons + 1920x1080 dark studio mod.io cover."""
    lights = setup_world_and_lights(white_bg=False, transparent=True)
    base_obj.location = Vector((0, 0, 0))
    base_obj.rotation_euler = Euler((math.radians(TILT_DEG), 0.0, 0.0), 'XYZ')
    bpy.context.view_layer.update()
    pts = [base_obj.matrix_world @ Vector(c) for c in base_obj.bound_box]
    center = sum(pts, Vector((0, 0, 0))) / 8.0

    for cname, _, _ in COLORWAYS:
        base_obj.data.materials.clear()
        base_obj.data.materials.append(mats[cname])
        render_camera(
            f"IconCam_{cname}",
            loc=(center.x + 1.40, center.y + 0.14, center.z + 0.16),
            target=center,
            lens=54.0,
            w=256,
            h=256,
            out_path=ICON_DIR / f"BMX_Frame_Brosuba_PandoraDTT_{cname}_Icon.png",
        )
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)

    # --- 1920x1080 Dark Studio Mod.io Cover showing all 5 Colorways cleanly ---
    lights = setup_world_and_lights(white_bg=False, transparent=False)
    base_obj.hide_render = True

    # Find exact bottom Z of Level-Bike-Space tilted frame so floor sits cleanly beneath with ZERO clipping!
    min_z = min(p.z for p in pts)
    floor_z = min_z - 0.008

    bm_fl = bmesh.new()
    vs = [bm_fl.verts.new(p) for p in [(-5.0, -4.5, floor_z), (-5.0, 4.0, floor_z), (5.0, 4.0, floor_z), (5.0, -4.5, floor_z)]]
    bm_fl.faces.new(vs)
    m_fl = bpy.data.meshes.new("StudioFloor")
    bm_fl.to_mesh(m_fl)
    bm_fl.free()
    fl_obj = bpy.data.objects.new("StudioFloor", m_fl)
    bpy.context.collection.objects.link(fl_obj)
    fl_mat = bpy.data.materials.new("FloorMat")
    fl_mat.use_nodes = True
    bsdf_f = fl_mat.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.065, 0.070, 0.082, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.68
    fl_obj.data.materials.append(fl_mat)

    # Hero Matte Black in foreground, flanked cleanly by Stealth, White, Brown, Purple!
    cover_specs = [
        ("Black",   ( 0.74,  0.34, 0.0), (math.radians(TILT_DEG), 0.0, math.radians(-10.0))),
        ("Unique",  ( 0.36,  0.16, 0.0), (math.radians(TILT_DEG), 0.0, math.radians( -5.0))),
        ("White",   (-0.02, -0.02, 0.0), (math.radians(TILT_DEG), 0.0, math.radians(  0.0))),
        ("Brown",   (-0.40, -0.20, 0.0), (math.radians(TILT_DEG), 0.0, math.radians(  5.0))),
        ("Purple",  (-0.78, -0.38, 0.0), (math.radians(TILT_DEG), 0.0, math.radians( 10.0))),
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

    cover_path = OUT_DIR / "BrosubaPandoraDTT_cover_1920x1080.png"
    render_camera(
        "CoverCam",
        loc=(+2.30, 1.35, 0.42),
        target=(0.04, -0.30, -0.14),
        lens=44.0,
        w=1920,
        h=1080,
        out_path=cover_path,
    )

    cov = Image.open(cover_path).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 46, 54, 130], fill=(232, 236, 242))
    dc.text((70, 42), "BROSUBA PANDORA DTT 21.0\"", fill=(244, 246, 250), font=load_font(44, serif=True, bold=True))
    dc.text((72, 100), "DOUBLE TOP TUBE CHROMOLY FRAME  ·  BLACK · STEALTH · WHITE · BROWN · PURPLE", fill=(184, 190, 202), font=load_font(20, serif=False, bold=True))
    cov.save(cover_path)

    for o in cov_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.objects.remove(fl_obj, do_unlink=True)
    for l in lights:
        bpy.data.objects.remove(l, do_unlink=True)
    base_obj.hide_render = False
    print(f"[SubrosaDTT] Rendered 5 shop icons + cover -> {cover_path}")


def main() -> None:
    print("[SubrosaDTT] === Iteration 4: Generating Subrosa Pandora DTT 21.0\" ===")
    print("[SubrosaDTT] Exact Unity Frame-Local Anchors:")
    for k, v in ANCHORS_UNITY.items():
        print(f"  {k:34s}: ({v[0]:+.4f}f, {v[1]:+.4f}f, {v[2]:+.4f}f)")
    with open(OUT_DIR / "anchors_unity.json", "w", encoding="utf-8") as fp:
        json.dump(ANCHORS_UNITY, fp, indent=2)

    generate_all_textures()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mats = {
        cname: make_pbr_mat(f"BrosubaDTT_{cname}", f"subrosa_dtt_{slug}_alb.png", "subrosa_dtt_nrm.png", cfg["mask_file"], cfg)
        for cname, slug, cfg in COLORWAYS
    }

    frame_obj = build_subrosa_pandora_frame(mats["Black"])

    vs = [v.co for v in frame_obj.data.vertices]
    xs, ys, zs = [v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    fbx_path = FBX_DIR / "BMX_Frame_Brosuba_PandoraDTT.fbx"
    export_single_fbx(frame_obj, fbx_path)
    print(
        f"[SubrosaDTT] Exported FBX: verts={len(vs)} polys={len(frame_obj.data.polygons)} | "
        f"Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}] | "
        f"{fbx_path.stat().st_size} B"
    )

    render_gauntlet_sheet(frame_obj, mats)
    render_icons_and_cover(frame_obj, mats)

    frame_obj.location = Vector((0, 0, 0))
    frame_obj.rotation_euler = Euler((0, 0, 0), 'XYZ')
    frame_obj.data.materials.clear()
    frame_obj.data.materials.append(mats["Black"])
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "subrosa_pandora_dtt_master.blend"))
    print("[SubrosaDTT] === Iteration 4 Complete! ===")


if __name__ == "__main__":
    main()
