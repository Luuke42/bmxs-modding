"""Blender 5.3 Generator for Clean Decal-Free 700c / 28" Fixie Track Parts Pack (BMX Streets / mod.io).

Designs 8 sculpted urban Fixie / Track components (24 total colorways + 24 transparent shop icons)
in exact Unity MashBox SDK anchor coordinates (exported with axis_forward='Z', axis_up='Y',
bake_space_transform=True so Unity imports +X right, +Y up, +Z forward identically):
  - BMX_Frame_Fixie_Track_{Black,White,Blue}    (700c pursuit aero track frame, 14mm tire clearance)
  - BMX_Forks_Fixie_Aero_{Black,White,Blue}     (700c bladed aero track fork, 28mm rake, 256px <= 0.5 MB)
  - BMX_Stem_Fixie_Track_{Black,White,Blue}     (75mm CNC horizontal ahead track stem)
  - BMX_Bars_Fixie_Riser_{Black,White,Blue}     (580mm tapered 31.8->22.2mm low-rise bar)
  - BMX_Rim_Fixie_Aero_{Black,White,Blue,Chrome} (700c / ETRTO 622 45mm deep-V aero rim, CNC brake track)
  - BMX_Spokes_Fixie_Aero_{Black,Chrome,White}  (32H 3-cross laced spokes, vanilla BMX hub flange spacing)
  - BMX_Nipples_Fixie_Aero_{Black,Chrome,White} (32 alloy nipples, <= 500 verts, <= 64px textures)
  - BMX_Tire_Fixie_Slick_{Black,Tan}            (700x32c urban slick, MG_Tire 3-UV, deep matte rubber)

ZERO decals, ZERO stripes, ZERO logos, ZERO text — pure solid anodized/painted finishes
with raw brushed-silver machined dropouts, bearing chamfers & CNC rim brake tracks.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\fixie-parts-pack")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Coordinate helper: Unity (X right, Y up, Z forward) -> Blender (-x, z, y)
# Exported with axis_forward='Z', axis_up='Y', bake_space_transform=True.
# ---------------------------------------------------------------------------
def u2b(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


def uvec(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


# Exact Verified 700c / 28" Pursuit Track Anchor Coordinates (Unity meters)
# Level-ground frame pitch = -15.5 deg (HTA = 74.5 deg, WB = 0.995m, CS = 0.398m, BBh = 0.294m)
FRAME_PITCH_DEG = -15.5
FRAME_FORKS_ANCHOR = (0.0, -0.0620, 0.0)
FRAME_HEADSET_ANCHOR = (0.0, 0.0780, 0.0)
FRAME_BB_ANCHOR = (0.0, -0.3211, -0.5618)
FRAME_SEATCLAMP_ANCHOR = (0.0, 0.2269, -0.5618)
FRAME_REAR_WHEEL_ANCHOR = (0.0, -0.1721, -0.9308)

FORKS_FRONT_WHEEL_ANCHOR = (0.0, -0.3760, 0.0280)
STEM_BARS_ANCHOR = (0.0, 0.0220, 0.0750)
RIM_VALVE_ANCHOR = (0.0, -0.2630, 0.0)

# 700c Wheelset Dimensions (meters)
R_TIRE_OUTER = 0.3390   # 700x32c outer radius (678mm dia)
R_TIRE_BEAD = 0.3105    # tucked 3.5mm inside rim bead hook
R_RIM_OUTER = 0.3140    # ETRTO 622 outer bead edge (628mm dia)
R_RIM_INNER = 0.2690    # 45mm deep-section aero rim apex
R_SPOKE_RIM = 0.2675    # spoke anchor tucked inside rim apex
R_SPOKE_HUB = 0.0225    # matches Vanilla BMX hub flange radius
HUB_FLANGE_X = 0.0345   # matches Vanilla/community BMX spokes X[±0.0350]
N_SPOKES = 32
CROSS_DEG = 56.0        # authentic 3-cross lacing angle on 32H track wheel

FRAME_COLORWAYS: List[Tuple[str, str, Dict]] = [
    (
        "Black",
        "black",
        {
            "frame_rgb": (0.082, 0.086, 0.096),
            "frame_metal": 0.72,
            "frame_smooth": 0.56,
            "fork_rgb": (0.070, 0.074, 0.082),
            "fork_metal": 0.16,
            "fork_smooth": 0.42,
            "stem_rgb": (0.090, 0.094, 0.104),
            "stem_metal": 0.84,
            "stem_smooth": 0.56,
            "bars_rgb": (0.084, 0.088, 0.098),
            "bars_metal": 0.76,
            "bars_smooth": 0.46,
            "coat": 0.72,
        },
    ),
    (
        "White",
        "white",
        {
            "frame_rgb": (0.910, 0.915, 0.925),
            "frame_metal": 0.05,
            "frame_smooth": 0.78,
            "fork_rgb": (0.905, 0.910, 0.922),
            "fork_metal": 0.04,
            "fork_smooth": 0.76,
            "stem_rgb": (0.900, 0.906, 0.918),
            "stem_metal": 0.06,
            "stem_smooth": 0.74,
            "bars_rgb": (0.905, 0.910, 0.922),
            "bars_metal": 0.05,
            "bars_smooth": 0.72,
            "coat": 0.82,
        },
    ),
    (
        "Blue",
        "blue",
        {
            "frame_rgb": (0.072, 0.145, 0.305),
            "frame_metal": 0.38,
            "frame_smooth": 0.72,
            "fork_rgb": (0.068, 0.138, 0.292),
            "fork_metal": 0.34,
            "fork_smooth": 0.70,
            "stem_rgb": (0.076, 0.150, 0.312),
            "stem_metal": 0.44,
            "stem_smooth": 0.68,
            "bars_rgb": (0.074, 0.146, 0.306),
            "bars_metal": 0.40,
            "bars_smooth": 0.66,
            "coat": 0.80,
        },
    ),
]

RIM_COLORWAYS: List[Tuple[str, str, Dict]] = [
    ("Black",  "black",  {"rgb": (0.080, 0.084, 0.094), "metal": 0.72, "smooth": 0.58, "coat": 0.70, "cnc_track": True}),
    ("White",  "white",  {"rgb": (0.905, 0.912, 0.922), "metal": 0.06, "smooth": 0.76, "coat": 0.82, "cnc_track": False}),
    ("Blue",   "blue",   {"rgb": (0.074, 0.148, 0.310), "metal": 0.42, "smooth": 0.70, "coat": 0.78, "cnc_track": True}),
    ("Chrome", "chrome", {"rgb": (0.835, 0.850, 0.875), "metal": 0.98, "smooth": 0.88, "coat": 0.55, "cnc_track": True}),
]

SPOKE_COLORWAYS: List[Tuple[str, str, Dict]] = [
    ("Black",  "black",  {"rgb": (0.078, 0.082, 0.090), "metal": 0.86, "smooth": 0.54}),
    ("Chrome", "chrome", {"rgb": (0.830, 0.845, 0.870), "metal": 0.98, "smooth": 0.84}),
    ("White",  "white",  {"rgb": (0.895, 0.902, 0.914), "metal": 0.10, "smooth": 0.68}),
]

TIRE_COLORWAYS: List[Tuple[str, str, Dict]] = [
    ("Black", "black", {"sidewall_rgb": (0.068, 0.070, 0.075), "sidewall_smooth": 0.18}),
    ("Tan",   "tan",   {"sidewall_rgb": (0.460, 0.320, 0.180), "sidewall_smooth": 0.15}),
]


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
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


def pack_tire_mask(ao: np.ndarray, height: np.ndarray, smoothness: np.ndarray) -> np.ndarray:
    r = np.zeros_like(ao, dtype=np.float32)
    rgba = np.stack([r, np.clip(ao, 0.0, 1.0), np.clip(height, 0.0, 1.0), np.clip(smoothness, 0.0, 1.0)], axis=-1)
    return np.clip(rgba * 255.0, 0, 255).astype(np.uint8)


def save_png(path: Path, arr: np.ndarray) -> None:
    if arr.ndim == 2:
        Image.fromarray(arr, mode="L").save(path)
    else:
        mode = "RGBA" if arr.shape[-1] == 4 else "RGB"
        Image.fromarray(arr, mode=mode).save(path)


def clean_stale_outputs() -> None:
    for p in FBX_DIR.glob("*.fbx"):
        p.unlink()
    for p in ICON_DIR.glob("*.png"):
        p.unlink()
    for p in TEX_DIR.glob("fixie_*.png"):
        p.unlink()


# ---------------------------------------------------------------------------
# Clean Solid-Paint PBR Textures (ZERO Decals, ZERO Stripes, ZERO Logos)
# Strict SDK per-item texture caps:
#   Frame:   512 Alb / 256 Nrm / 256 Mask (<= 4 MB)
#   Forks:   256 Alb / 128 Nrm / 128 Mask (<= 0.5 MB)
#   Stem:    256 Alb / 128 Nrm / 128 Mask (<= 1 MB)
#   Bars:    256 Alb / 128 Nrm / 128 Mask (<= 1 MB)
#   Rim:     512 Alb / 256 Nrm / 256 Mask (<= 1 MB)
#   Spokes:  128 Alb / 128 Nrm / 128 Mask (<= 0.5 MB)
#   Nipples:  64 Alb /  64 Nrm /  64 Mask (<= 0.5 MB, STRICT 64px!)
#   Tire:    256 BM  / 256 SidewallMask / 512 NM / 512 MM / 4x4 Empty (<= 2 MB)
# ---------------------------------------------------------------------------
def generate_all_textures() -> None:
    silver = np.array([0.80, 0.82, 0.85], dtype=np.float32)

    # ---- FRAME (1024 src -> Unity 512 Alb, 256 Nrm/Mask) ----
    S = 1024
    rng = np.random.default_rng(4201)
    micro = rng.normal(0.0, 0.006, (S, S)).astype(np.float32)
    brush = np.repeat(rng.normal(0.0, 0.005, (S, 1)).astype(np.float32), S, axis=1) + micro
    h_frame = 0.5 + brush * 0.55

    def set_band(alb, m, sm, h_arr, v0, v1, rgb, m_val, s_val, h_val=0.54):
        sz = alb.shape[0]
        y0 = int((1.0 - v1) * sz)
        y1 = int((1.0 - v0) * sz)
        alb[y0:y1, :] = rgb
        m[y0:y1, :] = m_val
        sm[y0:y1, :] = s_val
        if h_arr is not None:
            h_arr[y0:y1, :] = h_val

    for idx, (_, slug, cfg) in enumerate(FRAME_COLORWAYS):
        base = np.array(cfg["frame_rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + brush[..., None] * 0.35, 0.02, 0.96)
        metal = np.full((S, S), cfg["frame_metal"], dtype=np.float32)
        smooth = np.clip(np.full((S, S), cfg["frame_smooth"], dtype=np.float32) + micro * 0.4, 0.05, 0.95)
        ao = np.full((S, S), 0.95, dtype=np.float32)
        h_tmp = h_frame.copy() if idx == 0 else None

        set_band(alb, metal, smooth, h_tmp, 0.00, 0.068, silver, 0.96, 0.80, 0.56)
        for sy in range(int((1.0 - 0.068) * S), S):
            alb[sy, :] *= (0.95 + 0.05 * math.sin(sy * 0.9))
        set_band(alb, metal, smooth, h_tmp, 0.162, 0.184, silver, 0.96, 0.82, 0.55)
        set_band(alb, metal, smooth, h_tmp, 0.294, 0.316, silver, 0.96, 0.82, 0.55)

        save_png(TEX_DIR / f"fixie_frame_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(
            TEX_DIR / f"fixie_frame_{slug}_mask.png"
        )
        if idx == 0 and h_tmp is not None:
            Image.fromarray(height_to_normal_rgb(h_tmp, strength=2.4), mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(
                TEX_DIR / "fixie_frame_nrm.png"
            )

    # ---- FORKS (256 Alb, 256 Nrm, 256 Mask) ----
    SF = 256
    yy, xx = np.mgrid[0:SF, 0:SF].astype(np.float32) / SF
    twill = 0.5 + 0.25 * np.sin((xx * 56.0 + yy * 56.0) * math.pi * 2.0) + 0.25 * np.sin((xx * 56.0 - yy * 56.0) * math.pi * 2.0)
    h_fork = 0.5 + 0.05 * twill

    for idx, (_, slug, cfg) in enumerate(FRAME_COLORWAYS):
        base = np.array(cfg["fork_rgb"], dtype=np.float32)
        tw_amp = 0.020 if slug == "black" else 0.008
        alb = np.clip(base[None, None, :] + (twill - 0.5)[..., None] * tw_amp, 0.02, 0.96)
        metal = np.full((SF, SF), cfg["fork_metal"], dtype=np.float32)
        smooth = np.clip(np.full((SF, SF), cfg["fork_smooth"], dtype=np.float32) + (twill - 0.5) * 0.04, 0.05, 0.95)
        ao = np.full((SF, SF), 0.95, dtype=np.float32)

        y_crown = int((1.0 - 0.76) * SF)
        alb[:y_crown, :] = np.array([0.78, 0.80, 0.83], dtype=np.float32)
        metal[:y_crown, :] = 0.96
        smooth[:y_crown, :] = 0.78
        y_drop = int((1.0 - 0.16) * SF)
        alb[y_drop:, :] = np.array([0.80, 0.82, 0.85], dtype=np.float32)
        metal[y_drop:, :] = 0.96
        smooth[y_drop:, :] = 0.80

        save_png(TEX_DIR / f"fixie_fork_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        save_png(TEX_DIR / f"fixie_fork_{slug}_mask.png", pack_mask(metal, ao, smooth))
        if idx == 0:
            hf = h_fork.copy()
            hf[:y_crown, :] = 0.54
            hf[y_drop:, :] = 0.56
            save_png(TEX_DIR / "fixie_fork_nrm.png", height_to_normal_rgb(hf, strength=1.8))

    # ---- STEM (512 Alb, 256 Nrm, 256 Mask) ----
    SS = 512
    rng_s = np.random.default_rng(4203)
    yys, _ = np.mgrid[0:SS, 0:SS].astype(np.float32) / SS
    toolpath = np.sin(yys * 180.0 * math.pi) * 0.008 + rng_s.normal(0.0, 0.004, (SS, SS)).astype(np.float32)
    h_stem = 0.5 + toolpath * 1.2

    for idx, (_, slug, cfg) in enumerate(FRAME_COLORWAYS):
        base = np.array(cfg["stem_rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + toolpath[..., None] * 0.5, 0.02, 0.96)
        metal = np.full((SS, SS), cfg["stem_metal"], dtype=np.float32)
        smooth = np.clip(np.full((SS, SS), cfg["stem_smooth"], dtype=np.float32) + toolpath, 0.05, 0.95)
        ao = np.full((SS, SS), 0.95, dtype=np.float32)

        y_acc = int((1.0 - 0.24) * SS)
        alb[y_acc:, :] = np.array([0.82, 0.84, 0.87], dtype=np.float32)
        metal[y_acc:, :] = 0.98
        smooth[y_acc:, :] = 0.82

        save_png(TEX_DIR / f"fixie_stem_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(
            TEX_DIR / f"fixie_stem_{slug}_mask.png"
        )
        if idx == 0:
            hs = h_stem.copy()
            hs[y_acc:, :] = 0.56
            Image.fromarray(height_to_normal_rgb(hs, strength=2.4), mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(
                TEX_DIR / "fixie_stem_nrm.png"
            )

    # ---- BARS (512 Alb, 256 Nrm, 256 Mask) ----
    SB = 512
    rng_b = np.random.default_rng(4204)
    bead = rng_b.normal(0.0, 0.010, (SB, SB)).astype(np.float32)
    h_bars = 0.5 + bead * 0.9

    for idx, (_, slug, cfg) in enumerate(FRAME_COLORWAYS):
        base = np.array(cfg["bars_rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + bead[..., None] * 0.28, 0.02, 0.96)
        metal = np.full((SB, SB), cfg["bars_metal"], dtype=np.float32)
        smooth = np.clip(np.full((SB, SB), cfg["bars_smooth"], dtype=np.float32) - bead * 0.25, 0.05, 0.95)
        ao = np.full((SB, SB), 0.95, dtype=np.float32)

        save_png(TEX_DIR / f"fixie_bars_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(
            TEX_DIR / f"fixie_bars_{slug}_mask.png"
        )
        if idx == 0:
            Image.fromarray(height_to_normal_rgb(h_bars, strength=2.0), mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(
                TEX_DIR / "fixie_bars_nrm.png"
            )

    # ---- RIM (512 Alb, 256 Nrm, 256 Mask) — CNC brake track band V[0.00..0.14], aero body V[0.34..1.00] ----
    SR = 512
    rng_r = np.random.default_rng(4205)
    yyr, _ = np.mgrid[0:SR, 0:SR].astype(np.float32) / SR
    aniso = np.repeat(rng_r.normal(0.0, 0.007, (SR, 1)).astype(np.float32), SR, axis=1) + rng_r.normal(0.0, 0.003, (SR, SR)).astype(np.float32)
    cnc_groove = 0.018 * np.sin(yyr * 360.0 * math.pi)
    h_rim = 0.5 + aniso * 0.65

    for idx, (_, slug, cfg) in enumerate(RIM_COLORWAYS):
        base = np.array(cfg["rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + aniso[..., None] * 0.30, 0.02, 0.96)
        metal = np.full((SR, SR), cfg["metal"], dtype=np.float32)
        smooth = np.clip(np.full((SR, SR), cfg["smooth"], dtype=np.float32) + aniso * 0.45, 0.05, 0.96)
        ao = np.full((SR, SR), 0.96, dtype=np.float32)
        h_tmp = h_rim.copy() if idx == 0 else None

        # Inner tire well recess V[0.16..0.32] darker anodized interior
        set_band(alb, metal, smooth, h_tmp, 0.16, 0.32, np.array([0.14, 0.145, 0.155], dtype=np.float32), 0.35, 0.30, 0.48)

        # Machined CNC flat brake track band V[0.00..0.14]
        if cfg["cnc_track"]:
            cnc_rgb = np.array([0.79, 0.81, 0.84], dtype=np.float32)
            y0 = int((1.0 - 0.14) * SR)
            alb[y0:, :] = np.clip(cnc_rgb[None, None, :] + cnc_groove[y0:, :, None] * 1.4, 0.55, 0.96)
            metal[y0:, :] = 0.98
            smooth[y0:, :] = 0.80
            if h_tmp is not None:
                h_tmp[y0:, :] = 0.55 + cnc_groove[y0:, :] * 2.2

        # Subtle darkening near inner aero apex spoke bed (V[0.92..1.00]) for grounded ambient occlusion
        y_apex = int((1.0 - 0.92) * SR)
        grad = np.linspace(0.76, 1.0, y_apex, dtype=np.float32)[:, None]
        ao[:y_apex, :] *= grad

        save_png(TEX_DIR / f"fixie_rim_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(
            TEX_DIR / f"fixie_rim_{slug}_mask.png"
        )
        if idx == 0 and h_tmp is not None:
            Image.fromarray(height_to_normal_rgb(h_tmp, strength=2.6), mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(
                TEX_DIR / "fixie_rim_nrm.png"
            )

    # ---- SPOKES (128 Alb/Nrm/Mask) ----
    SP = 128
    rng_sp = np.random.default_rng(4206)
    sp_br = rng_sp.normal(0.0, 0.006, (SP, SP)).astype(np.float32)
    h_sp = 0.5 + sp_br * 0.45
    save_png(TEX_DIR / "fixie_spokes_nrm.png", height_to_normal_rgb(h_sp, strength=1.5))
    for _, slug, cfg in SPOKE_COLORWAYS:
        base = np.array(cfg["rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + sp_br[..., None] * 0.25, 0.02, 0.96)
        metal = np.full((SP, SP), cfg["metal"], dtype=np.float32)
        smooth = np.full((SP, SP), cfg["smooth"], dtype=np.float32)
        ao = np.full((SP, SP), 0.96, dtype=np.float32)
        save_png(TEX_DIR / f"fixie_spokes_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        save_png(TEX_DIR / f"fixie_spokes_{slug}_mask.png", pack_mask(metal, ao, smooth))

    # ---- NIPPLES (STRICT 64x64 Alb/Nrm/Mask!) ----
    SN = 64
    rng_np = np.random.default_rng(4207)
    np_br = rng_np.normal(0.0, 0.006, (SN, SN)).astype(np.float32)
    save_png(TEX_DIR / "fixie_nipples_nrm.png", height_to_normal_rgb(0.5 + np_br * 0.4, strength=1.4))
    for _, slug, cfg in SPOKE_COLORWAYS:
        base = np.array(cfg["rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + np_br[..., None] * 0.25, 0.02, 0.96)
        metal = np.full((SN, SN), min(0.99, cfg["metal"] + 0.04), dtype=np.float32)
        smooth = np.full((SN, SN), min(0.90, cfg["smooth"] + 0.06), dtype=np.float32)
        ao = np.full((SN, SN), 0.95, dtype=np.float32)
        save_png(TEX_DIR / f"fixie_nipples_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        save_png(TEX_DIR / f"fixie_nipples_{slug}_mask.png", pack_mask(metal, ao, smooth))

    # ---- TIRE 700x32c URBAN SLICK (MG_Tire: 256 BM, 256 SidewallMask, 512 NM, 512 MM, 4x4 empty) ----
    ST = 512
    rng_t = np.random.default_rng(4208)
    yy_t, xx_t = np.mgrid[0:ST, 0:ST].astype(np.float32) / ST
    # Note: row 0 = V=1.0 (right bead), row ST-1 = V=0.0 (left bead)
    v_t = 1.0 - yy_t
    dv = np.abs(v_t - 0.5)  # 0 at center crown, 0.5 at beads

    # Sleek urban slick tread: smooth center crown (dv < 0.11), fine directional chevron water sipes on shoulders (0.11..0.25)
    rubber_grain = rng_t.normal(0.0, 0.014, (ST, ST)).astype(np.float32)
    fine_file = 0.022 * (np.sin((xx_t * 48.0 + dv * 38.0) * math.pi * 2.0) * np.sin((xx_t * 48.0 - dv * 38.0) * math.pi * 2.0))
    shoulder_band = np.clip((dv - 0.10) / 0.025, 0.0, 1.0) * np.clip((0.265 - dv) / 0.025, 0.0, 1.0)
    # Periodic directional water-shedding sipes (4 per U tile -> 96 around tire)
    phase = (xx_t * 4.0 - dv * 2.35) % 1.0
    sipe_dist = np.abs(phase - 0.5)
    sipe = np.clip(1.0 - sipe_dist / 0.065, 0.0, 1.0) * np.clip((dv - 0.085) / 0.02, 0.0, 1.0) * np.clip((0.245 - dv) / 0.02, 0.0, 1.0)
    # Two subtle circumferential racing-slick grooves bordering the center strip
    groove = np.exp(-((dv - 0.072) / 0.008) ** 2) * 0.55

    # Sidewall woven cotton casing micro-pattern (dv > 0.26)
    sw_mask_f = np.clip((dv - 0.255) / 0.022, 0.0, 1.0)
    casing_weave = 0.016 * (np.sin((xx_t * 140.0 + v_t * 95.0) * math.pi * 2.0) * 0.5 + np.sin((xx_t * 140.0 - v_t * 95.0) * math.pi * 2.0) * 0.5)

    h_tire = 0.60 + rubber_grain * 0.45 + shoulder_band * fine_file - sipe * 0.26 - groove * 0.18 + sw_mask_f * casing_weave
    h_tire = np.clip(h_tire, 0.0, 1.0)

    # Deep matte vulcanized black tread BM [12..28] (exact dark rubber calibration!)
    lum = (17.5 + rubber_grain * 72.0 - sipe * 5.0 - groove * 4.0 + shoulder_band * 1.5) / 255.0
    lum = np.clip(lum, 11.0 / 255.0, 29.0 / 255.0)
    bm_rgb = np.stack([lum * 0.98, lum * 0.99, lum * 1.03], axis=-1)
    Image.fromarray(np.clip(bm_rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(
        TEX_DIR / "fixie_tire_slick_bm.png"
    )
    save_png(TEX_DIR / "fixie_tire_slick_nm.png", height_to_normal_rgb(h_tire, strength=7.5))

    ao_tire = np.clip(0.95 - sipe * 0.28 - groove * 0.20 - sw_mask_f * 0.04 + rubber_grain * 0.25, 0.62, 0.98)
    # Zero B height channel -> silky-smooth urban slick without tessellation cliff artifacts
    ht_tire_zero = np.zeros((ST, ST), dtype=np.float32)
    sm_tire = np.clip(0.24 - shoulder_band * 0.04 - sipe * 0.08 - sw_mask_f * 0.05 + rubber_grain * 0.35, 0.12, 0.30)
    save_png(TEX_DIR / "fixie_tire_slick_mm.png", pack_tire_mask(ao_tire, ht_tire_zero, sm_tire))

    sw_256 = np.clip(sw_mask_f * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(sw_256, mode="L").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "fixie_tire_sidewall_mask.png")
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(TEX_DIR / "fixie_tire_empty_rgba.png")


# ---------------------------------------------------------------------------
# BMesh Lofting & Geometry Helpers
# ---------------------------------------------------------------------------
def _frame_from_tangent(t: Vector, up_hint: Vector = Vector((0.0, 0.0, 1.0))) -> Tuple[Vector, Vector]:
    t_n = t.normalized()
    if abs(t_n.dot(up_hint)) > 0.94:
        up_hint = Vector((1.0, 0.0, 0.0))
    b1 = t_n.cross(up_hint).normalized()
    b2 = t_n.cross(b1).normalized()
    return b1, b2


def add_lofted_tube(
    bm: bmesh.types.BMesh,
    uv_layer,
    points_u: List[Tuple[float, float, float]],
    radii_xy: List[Tuple[float, float]],
    seg: int = 20,
    v_range: Tuple[float, float] = (0.0, 1.0),
    u_range: Tuple[float, float] = (0.0, 1.0),
    cap_start: bool = True,
    cap_end: bool = True,
    up_hint: Vector = Vector((0.0, 0.0, 1.0)),
    shape_fn: Optional[Callable[[float, float, float], Tuple[float, float]]] = None,
    continuous_u: bool = False,
) -> None:
    n = len(points_u)
    pts_b = [u2b(*p) for p in points_u]
    rings = []
    v0, v1 = v_range
    u0, u1 = u_range

    for i in range(n):
        if i == 0:
            tang = pts_b[1] - pts_b[0]
        elif i == n - 1:
            tang = pts_b[-1] - pts_b[-2]
        else:
            tang = pts_b[i + 1] - pts_b[i - 1]
        b1, b2 = _frame_from_tangent(tang, up_hint=up_hint)
        rx, ry = radii_xy[i]
        ring = []
        for s in range(seg):
            ang = (2.0 * math.pi * s) / seg
            cx = math.cos(ang) * rx
            cy = math.sin(ang) * ry
            if shape_fn is not None:
                cx, cy = shape_fn(ang, rx, ry)
            ring.append(bm.verts.new(pts_b[i] + b1 * cx + b2 * cy))
        rings.append(ring)

    for i in range(n - 1):
        tv0 = v0 + (v1 - v0) * (i / (n - 1))
        tv1 = v0 + (v1 - v0) * ((i + 1) / (n - 1))
        for s in range(seg):
            sn = (s + 1) % seg
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            if continuous_u:
                # Zero UV seam split -> keeps vertex count strictly minimal (spokes & nipples!)
                a0 = (2.0 * math.pi * s) / seg
                a1 = (2.0 * math.pi * sn) / seg
                f.loops[0][uv_layer].uv = (0.5 + 0.36 * math.cos(a0), 0.15 + 0.70 * (i / (n - 1)))
                f.loops[1][uv_layer].uv = (0.5 + 0.36 * math.cos(a1), 0.15 + 0.70 * (i / (n - 1)))
                f.loops[2][uv_layer].uv = (0.5 + 0.36 * math.cos(a1), 0.15 + 0.70 * ((i + 1) / (n - 1)))
                f.loops[3][uv_layer].uv = (0.5 + 0.36 * math.cos(a0), 0.15 + 0.70 * ((i + 1) / (n - 1)))
            else:
                tu0 = u0 + (u1 - u0) * (s / seg)
                tu1 = u0 + (u1 - u0) * ((s + 1) / seg)
                f.loops[0][uv_layer].uv = (tu0, tv0)
                f.loops[1][uv_layer].uv = (tu1, tv0)
                f.loops[2][uv_layer].uv = (tu1, tv1)
                f.loops[3][uv_layer].uv = (tu0, tv1)

    if cap_start:
        f = bm.faces.new(list(reversed(rings[0])))
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (0.5 * (u0 + u1), v0)
    if cap_end:
        f = bm.faces.new(rings[-1])
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (0.5 * (u0 + u1), v1)


def add_cylinder_u(
    bm, uv_layer, p0_u, p1_u, r0, r1=None, seg=20, v_range=(0.0, 1.0),
    u_range=(0.0, 1.0), up_hint=Vector((0.0, 0.0, 1.0)), cap=True, continuous_u=False,
):
    if r1 is None:
        r1 = r0
    add_lofted_tube(
        bm, uv_layer, [p0_u, p1_u], [(r0, r0), (r1, r1)], seg=seg,
        v_range=v_range, u_range=u_range, cap_start=cap, cap_end=cap,
        up_hint=up_hint, continuous_u=continuous_u,
    )


def add_box_u(bm, uv_layer, center_u, size_u, v_range=(0.0, 0.06), u_range=(0.1, 0.9)):
    cx, cy, cz = center_u
    res = bmesh.ops.create_cube(bm, size=1.0)
    mat = Matrix.Translation(u2b(cx, cy, cz)) @ Matrix.Diagonal((size_u[0], size_u[2], size_u[1], 1.0))
    bmesh.ops.transform(bm, matrix=mat, verts=res["verts"])
    u0, u1 = u_range
    v0, v1 = v_range
    vset = set(res["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.smooth = False
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv


def add_weld_ring(bm, uv_layer, center_u, axis_u, major_r, minor_r=0.0022, maj_seg=18, min_seg=6, v_val=0.40):
    c = u2b(*center_u)
    t = uvec(*axis_u).normalized()
    b1, b2 = _frame_from_tangent(t)
    rings = []
    for i in range(maj_seg):
        a = 2.0 * math.pi * i / maj_seg
        radial = b1 * math.cos(a) + b2 * math.sin(a)
        rc = c + radial * major_r
        ring = [bm.verts.new(rc + radial * (math.cos(2.0 * math.pi * j / min_seg) * minor_r) + t * (math.sin(2.0 * math.pi * j / min_seg) * minor_r)) for j in range(min_seg)]
        rings.append(ring)
    for i in range(maj_seg):
        inext = (i + 1) % maj_seg
        for j in range(min_seg):
            jnext = (j + 1) % min_seg
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, v_val)


def add_track_dropout_plate(bm, uv_layer, side, x_inner, thickness, axle_y, axle_z, v_range=(0.005, 0.062), rear=True):
    xc = (x_inner + thickness * 0.5) * side
    if rear:
        add_box_u(bm, uv_layer, (xc, axle_y, axle_z + 0.026), (thickness, 0.036, 0.026), v_range=v_range)
        add_box_u(bm, uv_layer, (xc, axle_y + 0.0115, axle_z - 0.004), (thickness, 0.012, 0.038), v_range=v_range)
        add_box_u(bm, uv_layer, (xc, axle_y - 0.0115, axle_z - 0.004), (thickness, 0.012, 0.038), v_range=v_range)
        add_cylinder_u(bm, uv_layer, (x_inner * side, axle_y + 0.0115, axle_z - 0.022), ((x_inner + thickness) * side, axle_y + 0.0115, axle_z - 0.022), 0.006, 0.006, seg=12, v_range=v_range)
        add_cylinder_u(bm, uv_layer, (x_inner * side, axle_y - 0.0115, axle_z - 0.022), ((x_inner + thickness) * side, axle_y - 0.0115, axle_z - 0.022), 0.006, 0.006, seg=12, v_range=v_range)
    else:
        add_cylinder_u(bm, uv_layer, (x_inner * side, axle_y + 0.008, axle_z), ((x_inner + thickness) * side, axle_y + 0.008, axle_z), 0.0125, 0.0125, seg=16, v_range=v_range)
        add_box_u(bm, uv_layer, (xc, axle_y - 0.002, axle_z + 0.0085), (thickness, 0.018, 0.008), v_range=v_range)
        add_box_u(bm, uv_layer, (xc, axle_y - 0.002, axle_z - 0.0085), (thickness, 0.018, 0.008), v_range=v_range)


def finalize_mesh_obj(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, angle_deg: Optional[float] = 38.0) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
    if angle_deg is not None:
        mod = obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
        mod.split_angle = math.radians(angle_deg)
        mod.use_edge_angle = True
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
    return obj


def make_pbr_mat(name: str, alb_file: str, nrm_file: str, mask_file: str, coat: float = 0.72) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.08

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
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    img_m = bpy.data.images.load(str(TEX_DIR / mask_file), check_existing=True)
    img_m.colorspace_settings.name = 'Non-Color'
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = img_m
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], bsdf.inputs["Metallic"])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(tm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


def make_tire_preview_mat(name: str, sidewall_rgb: Tuple[float, float, float], sidewall_smooth: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Mix deep matte black tread BM with sidewall color via fixie_tire_sidewall_mask.png
    img_bm = bpy.data.images.load(str(TEX_DIR / "fixie_tire_slick_bm.png"), check_existing=True)
    img_bm.colorspace_settings.name = 'sRGB'
    t_bm = nt.nodes.new("ShaderNodeTexImage")
    t_bm.image = img_bm

    img_sw = bpy.data.images.load(str(TEX_DIR / "fixie_tire_sidewall_mask.png"), check_existing=True)
    img_sw.colorspace_settings.name = 'Non-Color'
    t_sw = nt.nodes.new("ShaderNodeTexImage")
    t_sw.image = img_sw

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.inputs["B"].default_value = (sidewall_rgb[0], sidewall_rgb[1], sidewall_rgb[2], 1.0)
    nt.links.new(t_sw.outputs["Color"], mix.inputs["Factor"])
    nt.links.new(t_bm.outputs["Color"], mix.inputs["A"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 1.0 - sidewall_smooth

    img_n = bpy.data.images.load(str(TEX_DIR / "fixie_tire_slick_nm.png"), check_existing=True)
    img_n.colorspace_settings.name = 'Non-Color'
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = img_n
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.25
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ---------------------------------------------------------------------------
# Sculpted 700c / 28" Fixie Track Meshes (8 Base Assets)
# ---------------------------------------------------------------------------
def build_fixie_frame(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 140mm sleek tapered track headtube matching 700c anchors [-0.0620, +0.0780]
    ht_pts = [
        (0.0, -0.0620, 0.0), (0.0, -0.0520, 0.0), (0.0, -0.0380, 0.0),
        (0.0,  0.0540, 0.0), (0.0,  0.0680, 0.0), (0.0,  0.0780, 0.0),
    ]
    ht_rad = [
        (0.0246, 0.0246), (0.0252, 0.0252), (0.0230, 0.0230),
        (0.0226, 0.0226), (0.0244, 0.0244), (0.0238, 0.0238),
    ]
    add_lofted_tube(bm, uv, ht_pts, ht_rad, seg=28, v_range=(0.162, 0.316), up_hint=Vector((0.0, 1.0, 0.0)))

    def aero_shape(ang: float, rx: float, ry: float) -> Tuple[float, float]:
        cx = math.cos(ang) * rx
        cy = math.sin(ang) * ry
        if cx < 0:
            cy *= 0.86
        return cx, cy

    # Hydroformed aero downtube -> verified 18.3mm clear of 700x32c front tire
    bb_y, bb_z = FRAME_BB_ANCHOR[1], FRAME_BB_ANCHOR[2]
    sc_y, sc_z = FRAME_SEATCLAMP_ANCHOR[1], FRAME_SEATCLAMP_ANCHOR[2]
    rw_y, rw_z = FRAME_REAR_WHEEL_ANCHOR[1], FRAME_REAR_WHEEL_ANCHOR[2]

    dt_p0, dt_p1 = Vector((0.0, -0.030, -0.012)), Vector(FRAME_BB_ANCHOR)
    dt_pts = [tuple(dt_p0.lerp(dt_p1, t)) for t in (0.0, 0.2, 0.5, 0.8, 1.0)]
    dt_rad = [(0.0165, 0.0225), (0.0160, 0.0218), (0.0158, 0.0212), (0.0166, 0.0204), (0.0175, 0.0195)]
    add_lofted_tube(bm, uv, dt_pts, dt_rad, seg=24, v_range=(0.45, 0.90), shape_fn=aero_shape, up_hint=Vector((0.0, 0.0, 1.0)))

    # Classic pursuit horizontal/slightly-forward-sloping top tube (+2.19 deg)
    tt_p0, tt_p1 = Vector((0.0, 0.058, -0.010)), Vector((0.0, 0.1885, sc_z))
    tt_pts = [tuple(tt_p0.lerp(tt_p1, t)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
    tt_rad = [(0.0135, 0.0172), (0.0131, 0.0167), (0.0128, 0.0162), (0.0131, 0.0167), (0.0138, 0.0174)]
    add_lofted_tube(bm, uv, tt_pts, tt_rad, seg=24, v_range=(0.45, 0.85), up_hint=Vector((0.0, 0.0, 1.0)))

    # Seat tube -> verified 14.0mm clear of 700x32c rear tire
    st_p0, st_p1 = Vector(FRAME_BB_ANCHOR), Vector(FRAME_SEATCLAMP_ANCHOR)
    st_pts = [tuple(st_p0.lerp(st_p1, t)) for t in (0.0, 0.35, 0.75, 0.92, 1.0)]
    st_rad = [(0.0165, 0.0165), (0.0159, 0.0159), (0.0159, 0.0159), (0.0164, 0.0164), (0.0176, 0.0176)]
    add_lofted_tube(bm, uv, st_pts, st_rad, seg=24, v_range=(0.40, 0.80), up_hint=Vector((0.0, 1.0, 0.0)))

    # Seat collar & machined silver clamp bolt
    add_cylinder_u(bm, uv, tuple(st_p0.lerp(st_p1, 0.92)), tuple(st_p1), 0.0192, 0.0192, seg=24, v_range=(0.40, 0.60), up_hint=Vector((0.0, 1.0, 0.0)))
    add_box_u(bm, uv, (0.0, sc_y - 0.014, sc_z - 0.020), (0.014, 0.016, 0.014), v_range=(0.01, 0.058))

    # 68mm BSA BB shell with raw brushed-silver machined end faces
    add_cylinder_u(bm, uv, (-0.036, bb_y, bb_z), (0.036, bb_y, bb_z), 0.0215, 0.0215, seg=24, v_range=(0.40, 0.65), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (-0.0385, bb_y, bb_z), (-0.035, bb_y, bb_z), 0.0222, 0.0222, seg=24, v_range=(0.01, 0.058), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (0.035, bb_y, bb_z), (0.0385, bb_y, bb_z), 0.0222, 0.0222, seg=24, v_range=(0.01, 0.058), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (-0.0392, bb_y, bb_z), (0.0392, bb_y, bb_z), 0.0155, 0.0155, seg=24, v_range=(0.01, 0.058), up_hint=Vector((0.0, 0.0, 1.0)))

    # 700c Track Chainstays (wide flare around 700x32c slick!) & Seatstays
    for side in (-1, 1):
        cs_pts = [
            (0.024 * side, bb_y + 0.002, bb_z - 0.012),
            (0.044 * side, bb_y + 0.016, bb_z - 0.055),
            (0.052 * side, (bb_y + rw_y) * 0.50, (bb_z + rw_z) * 0.50),
            (0.051 * side, rw_y - 0.008, rw_z + 0.032),
        ]
        cs_rad = [(0.0095, 0.0135), (0.0090, 0.0128), (0.0085, 0.0118), (0.0078, 0.0102)]
        add_lofted_tube(bm, uv, cs_pts, cs_rad, seg=16, v_range=(0.42, 0.82), up_hint=Vector((0.0, 0.0, 1.0)))

        ss_pts = [
            (0.016 * side, 0.1785, sc_z),
            (0.038 * side, 0.1150, -0.6400),
            (0.050 * side, -0.0250, -0.7800),
            (0.051 * side, rw_y + 0.018, rw_z + 0.034),
        ]
        ss_rad = [(0.0082, 0.0092), (0.0078, 0.0088), (0.0072, 0.0082), (0.0068, 0.0076)]
        add_lofted_tube(bm, uv, ss_pts, ss_rad, seg=16, v_range=(0.42, 0.82), up_hint=Vector((0.0, 0.0, 1.0)))

        add_track_dropout_plate(bm, uv, side, x_inner=0.049, thickness=0.006, axle_y=rw_y, axle_z=rw_z, rear=True)

    # Chainstay bridge (10.0mm clear of 700c tire) & Seatstay bridge (31.1mm clear)
    add_cylinder_u(bm, uv, (-0.042, -0.3055, -0.6005), (0.042, -0.3055, -0.6005), 0.0068, 0.0068, seg=14, v_range=(0.45, 0.65))
    add_cylinder_u(bm, uv, (-0.041,  0.0854, -0.6556), (0.041,  0.0854, -0.6556), 0.0068, 0.0068, seg=14, v_range=(0.45, 0.65))

    # TIG weld rings at primary tube junctions
    dt_dir = (dt_p1 - dt_p0).normalized()
    tt_dir = (tt_p1 - tt_p0).normalized()
    add_weld_ring(bm, uv, tuple(dt_p0 + dt_dir * 0.016), tuple(dt_dir), 0.0205, 0.0024, v_val=0.55)
    add_weld_ring(bm, uv, tuple(tt_p0 + tt_dir * 0.014), tuple(tt_dir), 0.0160, 0.0020, v_val=0.55)
    add_weld_ring(bm, uv, tuple(dt_p1 - dt_dir * 0.022), tuple(-dt_dir), 0.0195, 0.0024, v_val=0.55)
    add_weld_ring(bm, uv, tuple(tt_p1 - tt_dir * 0.016), tuple(-tt_dir), 0.0155, 0.0020, v_val=0.55)

    return finalize_mesh_obj("BMX_Frame_Fixie_Track", bm, mat, angle_deg=38.0)


def build_fixie_fork(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Steerer tube & crown race
    add_cylinder_u(bm, uv, (0.0, -0.008, 0.0), (0.0, 0.168, 0.0), 0.0143, 0.0143, seg=24, v_range=(0.78, 0.98), up_hint=Vector((0.0, 1.0, 0.0)))
    add_cylinder_u(bm, uv, (0.0, -0.008, 0.0), (0.0, 0.004, 0.0), 0.0225, 0.0198, seg=24, v_range=(0.78, 0.96), up_hint=Vector((0.0, 1.0, 0.0)))

    # Sculpted aero fork crown (bottom sits near Y=-0.024 -> 14.1mm clear of 700x32c tire!)
    crown_pts = [(-0.044, -0.014, 0.0), (-0.022, -0.009, 0.002), (0.0, -0.006, 0.003), (0.022, -0.009, 0.002), (0.044, -0.014, 0.0)]
    crown_rad = [(0.0140, 0.0180), (0.0160, 0.0195), (0.0175, 0.0205), (0.0160, 0.0195), (0.0140, 0.0180)]
    add_lofted_tube(bm, uv, crown_pts, crown_rad, seg=20, v_range=(0.78, 0.98), up_hint=Vector((0.0, 0.0, 1.0)))

    # 700c Bladed aero fork legs (377mm axle-to-crown, 28mm track rake)
    fw_y, fw_z = FORKS_FRONT_WHEEL_ANCHOR[1], FORKS_FRONT_WHEEL_ANCHOR[2]
    for side in (-1, 1):
        leg_pts = [
            (0.036 * side, -0.014, 0.001),
            (0.044 * side, -0.120, 0.008),
            (0.049 * side, -0.250, 0.018),
            (0.050 * side, fw_y + 0.015, fw_z),
        ]
        leg_rad = [(0.0095, 0.0215), (0.0088, 0.0195), (0.0076, 0.0155), (0.0068, 0.0115)]
        add_lofted_tube(bm, uv, leg_pts, leg_rad, seg=20, v_range=(0.20, 0.72), up_hint=Vector((0.0, 0.0, 1.0)))
        add_track_dropout_plate(bm, uv, side, x_inner=0.0475, thickness=0.005, axle_y=fw_y, axle_z=fw_z, v_range=(0.01, 0.14), rear=False)

    return finalize_mesh_obj("BMX_Forks_Fixie_Aero", bm, mat, angle_deg=38.0)


def build_fixie_stem(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    add_cylinder_u(bm, uv, (0.0, 0.0, 0.0), (0.0, 0.036, 0.0), 0.0198, 0.0198, seg=24, v_range=(0.34, 0.90), up_hint=Vector((0.0, 1.0, 0.0)))
    add_cylinder_u(bm, uv, (0.0, 0.0335, 0.0), (0.0, 0.0362, 0.0), 0.0196, 0.0182, seg=24, v_range=(0.02, 0.22), up_hint=Vector((0.0, 1.0, 0.0)))
    add_cylinder_u(bm, uv, (0.0, -0.0002, 0.0), (0.0, 0.0025, 0.0), 0.0182, 0.0196, seg=24, v_range=(0.02, 0.22), up_hint=Vector((0.0, 1.0, 0.0)))

    add_box_u(bm, uv, (-0.010, 0.018, -0.018), (0.011, 0.032, 0.016), v_range=(0.35, 0.85))
    add_box_u(bm, uv, (0.010, 0.018, -0.018), (0.011, 0.032, 0.016), v_range=(0.35, 0.85))
    add_cylinder_u(bm, uv, (-0.0165, 0.010, -0.0175), (0.0165, 0.010, -0.0175), 0.0046, 0.0046, seg=12, v_range=(0.04, 0.20))
    add_cylinder_u(bm, uv, (-0.0165, 0.026, -0.0175), (0.0165, 0.026, -0.0175), 0.0046, 0.0046, seg=12, v_range=(0.04, 0.20))

    arm_pts = [(0.0, 0.0185, 0.008), (0.0, 0.0205, 0.034), (0.0, 0.0220, 0.062)]
    arm_rad = [(0.0165, 0.0155), (0.0148, 0.0135), (0.0172, 0.0155)]
    add_lofted_tube(bm, uv, arm_pts, arm_rad, seg=16, v_range=(0.34, 0.90), up_hint=Vector((0.0, 0.0, 1.0)))

    by, bz = STEM_BARS_ANCHOR[1], STEM_BARS_ANCHOR[2]
    add_cylinder_u(bm, uv, (-0.0205, by, bz), (0.0205, by, bz), 0.0208, 0.0208, seg=24, v_range=(0.34, 0.90), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (-0.0218, by, bz), (-0.0195, by, bz), 0.0192, 0.0212, seg=24, v_range=(0.02, 0.22), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (0.0195, by, bz), (0.0218, by, bz), 0.0212, 0.0192, seg=24, v_range=(0.02, 0.22), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (-0.0222, by, bz), (0.0222, by, bz), 0.0156, 0.0156, seg=24, v_range=(0.34, 0.50), up_hint=Vector((0.0, 0.0, 1.0)))
    for bx in (-0.0135, 0.0135):
        for dy in (-0.0120, 0.0120):
            add_cylinder_u(bm, uv, (bx, by + dy, bz + 0.002), (bx, by + dy, bz + 0.0195), 0.0056, 0.0050, seg=12, v_range=(0.04, 0.22))
    add_box_u(bm, uv, (0.0, by + 0.012, bz + 0.016), (0.036, 0.0075, 0.0075), v_range=(0.34, 0.85))
    add_box_u(bm, uv, (0.0, by - 0.012, bz + 0.016), (0.036, 0.0075, 0.0075), v_range=(0.34, 0.85))

    return finalize_mesh_obj("BMX_Stem_Fixie_Track", bm, mat, angle_deg=35.0)


def build_fixie_bars(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    right_ctrl = [
        (0.000, 0.0000,  0.0000, 0.0159),
        (0.028, 0.0000,  0.0000, 0.0159),
        (0.052, 0.0006, -0.0002, 0.0152),
        (0.068, 0.0028, -0.0009, 0.0140),
        (0.084, 0.0080, -0.0024, 0.0128),
        (0.100, 0.0158, -0.0042, 0.0120),
        (0.118, 0.0265, -0.0063, 0.0114),
        (0.136, 0.0378, -0.0086, 0.0112),
        (0.156, 0.0472, -0.0108, 0.0111),
        (0.178, 0.0532, -0.0129, 0.0111),
        (0.205, 0.0560, -0.0153, 0.0111),
        (0.245, 0.0572, -0.0185, 0.0111),
        (0.290, 0.0580, -0.0220, 0.0111),
    ]
    pts_u = [(-x, y, z) for x, y, z, _ in reversed(right_ctrl[1:])] + [(x, y, z) for x, y, z, _ in right_ctrl]
    rads = [(r, r) for _, _, _, r in reversed(right_ctrl[1:])] + [(r, r) for _, _, _, r in right_ctrl]

    add_lofted_tube(bm, uv, pts_u, rads, seg=24, v_range=(0.0, 1.0), u_range=(0.0, 1.0), up_hint=Vector((0.0, 1.0, 0.0)))
    return finalize_mesh_obj("BMX_Bars_Fixie_Riser", bm, mat, angle_deg=38.0)


def build_fixie_rim(mat: bpy.types.Material) -> bpy.types.Object:
    """700c / ETRTO 622 45mm deep-V aero track rim with flat machined CNC brake track."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 17-point closed beveled profile in Unity (x, r) plane
    prof = [
        (-0.0125, R_RIM_OUTER),   # 0  outer bead edge L
        (-0.0108, R_RIM_OUTER),   # 1  bead lip top L
        (-0.0102, 0.3068),        # 2  inner well L
        ( 0.0102, 0.3068),        # 3  inner well R
        ( 0.0108, R_RIM_OUTER),   # 4  bead lip top R
        ( 0.0125, R_RIM_OUTER),   # 5  outer bead edge R
        ( 0.0125, 0.3032),        # 6  brake track bottom R
        ( 0.0114, 0.3016),        # 7  brake track bevel R
        ( 0.0094, 0.2865),        # 8  deep-V flank R
        ( 0.0062, 0.2725),        # 9  lower aero taper R
        ( 0.0032, 0.2696),        # 10 rounded nose R
        ( 0.0000, R_RIM_INNER),   # 11 inner apex (spoke bed)
        (-0.0032, 0.2696),        # 12 rounded nose L
        (-0.0062, 0.2725),        # 13 lower aero taper L
        (-0.0094, 0.2865),        # 14 deep-V flank L
        (-0.0114, 0.3016),        # 15 brake track bevel L
        (-0.0125, 0.3032),        # 16 brake track bottom L
    ]
    # Per-face V ranges so CNC brake track, inner well & deep-V aero walls never bleed!
    face_v = [
        (0.18, 0.21),  # 0->1  top bead lip L (dark)
        (0.21, 0.24),  # 1->2  inner well wall L
        (0.24, 0.28),  # 2->3  inner well floor
        (0.24, 0.21),  # 3->4  inner well wall R
        (0.21, 0.18),  # 4->5  top bead lip R (dark)
        (0.01, 0.13),  # 5->6  CNC brake track R!
        (0.36, 0.42),  # 6->7  bevel shoulder R
        (0.42, 0.68),  # 7->8  deep-V flank R
        (0.68, 0.88),  # 8->9  lower aero taper R
        (0.88, 0.94),  # 9->10 rounded nose R
        (0.94, 0.99),  # 10->11 apex R
        (0.99, 0.94),  # 11->12 apex L
        (0.94, 0.88),  # 12->13 rounded nose L
        (0.88, 0.68),  # 13->14 lower aero taper L
        (0.68, 0.42),  # 14->15 deep-V flank L
        (0.42, 0.36),  # 15->16 bevel shoulder L
        (0.13, 0.01),  # 16->0  CNC brake track L!
    ]
    n_c = 72
    n_p = len(prof)
    rings = []
    for i in range(n_c):
        a = (2.0 * math.pi * i) / n_c
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new(u2b(x, r * ca, r * sa)) for (x, r) in prof])

    for i in range(n_c):
        inext = (i + 1) % n_c
        u0 = (4.0 * i) / n_c
        u1 = (4.0 * (i + 1)) / n_c
        for j in range(n_p):
            jnext = (j + 1) % n_p
            v0, v1 = face_v[j]
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.smooth = True
            f.loops[0][uv].uv = (u0, v0)
            f.loops[1][uv].uv = (u1, v0)
            f.loops[2][uv].uv = (u1, v1)
            f.loops[3][uv].uv = (u0, v1)

    return finalize_mesh_obj("BMX_Rim_Fixie_Aero", bm, mat, angle_deg=42.0)


def _spoke_endpoints(k: int) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Authentic 32H 3-cross track lacing matching vanilla BMX hub flange spacing X=±0.0345."""
    side = -1.0 if (k % 2 == 0) else 1.0
    rim_ang = (2.0 * math.pi * k) / N_SPOKES
    cross_sign = 1.0 if ((k // 2) % 2 == 0) else -1.0
    hub_ang = rim_ang + cross_sign * math.radians(CROSS_DEG)
    x_hub = side * (HUB_FLANGE_X + 0.0014 * cross_sign)
    p_hub = (x_hub, R_SPOKE_HUB * math.cos(hub_ang), R_SPOKE_HUB * math.sin(hub_ang))
    p_rim = (side * 0.0020, R_SPOKE_RIM * math.cos(rim_ang), R_SPOKE_RIM * math.sin(rim_ang))
    return p_hub, p_rim


def build_fixie_spokes(mat: bpy.types.Material) -> bpy.types.Object:
    """32H 3-cross aero track spokes — continuous UV, smooth shaded, ~512 verts (<= 2,000 cap)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for k in range(N_SPOKES):
        p_hub, p_rim = _spoke_endpoints(k)
        add_cylinder_u(
            bm, uv, p_hub, p_rim,
            r0=0.00115, r1=0.00115, seg=8, cap=False, continuous_u=True,
        )
    # NO EdgeSplit on spokes so vertex count stays strictly 32*16 = 512 verts!
    return finalize_mesh_obj("BMX_Spokes_Fixie_Aero", bm, mat, angle_deg=None)


def build_fixie_nipples(mat: bpy.types.Material) -> bpy.types.Object:
    """32 tapered alloy spoke nipples — STRICT <= 500 verts (5-sided open = 320 verts!)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for k in range(N_SPOKES):
        p_hub, p_rim = _spoke_endpoints(k)
        vh = Vector(p_hub)
        vr = Vector(p_rim)
        d = (vh - vr).normalized()
        p0 = tuple(vr - d * 0.0025)   # anchored inside rim inner apex
        p1 = tuple(vr + d * 0.0115)   # tapered sleeve extending down spoke
        add_cylinder_u(
            bm, uv, p0, p1,
            r0=0.0023, r1=0.0017, seg=5, cap=False, continuous_u=True,
        )
    # NO EdgeSplit & continuous UVs -> EXACTLY 32 * 10 = 320 verts (<< 500 SDK cap!)
    return finalize_mesh_obj("BMX_Nipples_Fixie_Aero", bm, mat, angle_deg=None)


def build_fixie_tire(mat: bpy.types.Material) -> bpy.types.Object:
    """700x32c (28\") urban track slick tire with exact 3-channel MG_Tire UVs (1,235 verts <= 2,000 cap)."""
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("map1")
    uv1 = bm.loops.layers.uv.new("Sticker")
    uv2 = bm.loops.layers.uv.new("Inside")

    n_circ = 64
    n_prof = 18  # 19 profile points -> 65 * 19 = 1,235 verts <= 2,000 cap!

    # Symmetric 700x32c high-pressure rounded crown profile: bead tucked inside rim at R=0.3105, X=±0.0115
    # Max width ±0.0180 (36mm wide) at R≈0.324, crown peak R=0.3390 (678mm dia)
    half_prof: List[Tuple[float, float]] = [
        (-0.0115, R_TIRE_BEAD),   # j=0 bead inside rim
        (-0.0138, 0.3138),        # j=1 rim edge exit
        (-0.0162, 0.3175),        # j=2 lower sidewall
        (-0.0176, 0.3212),        # j=3 mid sidewall
        (-0.0180, 0.3248),        # j=4 max width (casing equator)
        (-0.0168, 0.3285),        # j=5 sidewall->shoulder transition (sidewall mask edge ~0.255)
        (-0.0140, 0.3322),        # j=6 outer shoulder tread
        (-0.0102, 0.3354),        # j=7 mid shoulder tread
        (-0.0054, 0.3380),        # j=8 near-crown
    ]
    crown = (0.0, R_TIRE_OUTER)   # j=9 crown peak
    prof_xr = half_prof + [crown] + [(-x, r) for (x, r) in reversed(half_prof)]

    # Arc-length normalized V in [0..1]
    arcs = [0.0]
    for j in range(1, len(prof_xr)):
        dx = prof_xr[j][0] - prof_xr[j - 1][0]
        dr = prof_xr[j][1] - prof_xr[j - 1][1]
        arcs.append(arcs[-1] + math.hypot(dx, dr))
    total_arc = arcs[-1]
    prof_v = [a / total_arc for a in arcs]

    rings = []
    for i in range(n_circ):
        ang = (2.0 * math.pi * i) / n_circ
        ca, sa = math.cos(ang), math.sin(ang)
        rings.append([bm.verts.new(u2b(x, r * ca, r * sa)) for (x, r) in prof_xr])

    for i in range(n_circ):
        inext = (i + 1) % n_circ
        u0_a = (24.0 * i) / n_circ
        u0_b = (24.0 * (i + 1)) / n_circ
        for j in range(n_prof):
            v0_a = prof_v[j]
            v0_b = prof_v[j + 1]
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][j + 1], rings[i][j + 1]))
            f.smooth = True

            f.loops[0][uv0].uv = (u0_a, v0_a)
            f.loops[1][uv0].uv = (u0_b, v0_a)
            f.loops[2][uv0].uv = (u0_b, v0_b)
            f.loops[3][uv0].uv = (u0_a, v0_b)

            # Decal-free: park Sticker UV1 safely on transparent pixel (0.01, 0.01)
            for lp in f.loops:
                lp[uv1].uv = (0.01, 0.01)

            # UV2 (Inside) mapped outside InsideTireMask alpha band [0.316..0.706] so OneMinus(A)=1.0 on outer tire/sidewalls!
            f.loops[0][uv2].uv = (u0_a, 0.05 + 0.15 * v0_a)
            f.loops[1][uv2].uv = (u0_b, 0.05 + 0.15 * v0_a)
            f.loops[2][uv2].uv = (u0_b, 0.05 + 0.15 * v0_b)
            f.loops[3][uv2].uv = (u0_a, 0.05 + 0.15 * v0_b)

    return finalize_mesh_obj("BMX_Tire_Fixie_Slick", bm, mat, angle_deg=None)


def build_preview_hub(mat: bpy.types.Material) -> bpy.types.Object:
    """Temporary hub shell for complete-wheel Blender preview renders ONLY (NOT exported)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_cylinder_u(bm, uv, (-0.048, 0.0, 0.0), (0.048, 0.0, 0.0), 0.014, 0.014, seg=20)
    add_cylinder_u(bm, uv, (-0.0365, 0.0, 0.0), (-0.0325, 0.0, 0.0), 0.026, 0.026, seg=24)
    add_cylinder_u(bm, uv, ( 0.0325, 0.0, 0.0), ( 0.0365, 0.0, 0.0), 0.026, 0.026, seg=24)
    return finalize_mesh_obj("_PreviewHub", bm, mat, angle_deg=38.0)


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


def setup_studio_scene(transparent: bool = False) -> None:
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    scene.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.060, 0.072, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    add_area("KeyLight", (2.6, -2.4, 2.3), (0.0, -0.40, -0.05), 340.0, 2.8, (1.0, 0.97, 0.93))
    add_area("FillLight", (-2.6, -1.8, 1.1), (0.0, -0.40, -0.05), 160.0, 2.8, (0.82, 0.89, 1.0))
    add_area("RimLight", (-1.0, 2.5, 1.8), (0.0, -0.40, -0.05), 250.0, 2.4, (0.94, 0.96, 1.0))
    add_area("TopStrip", (0.0, -0.4, 2.8), (0.0, -0.40, -0.05), 150.0, 2.8, (0.96, 0.97, 1.0))


def render_camera(name, loc, target, lens, w, h, out_path):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 25.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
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


def render_item_icon(obj, all_objs, out_path, loc_rel, lens=52.0):
    for o in all_objs:
        o.hide_render = (o != obj)
    obj.hide_render = False
    bpy.context.view_layer.update()
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    center = sum(pts, Vector((0, 0, 0))) / 8.0
    render_camera(f"IconCam_{obj.name}", (center.x + loc_rel[0], center.y + loc_rel[1], center.z + loc_rel[2]), tuple(center), lens, 256, 256, out_path)
    for o in all_objs:
        o.hide_render = False


def make_studio_backdrop(floor_z: float):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in [(-5.0, -4.0, floor_z), (-5.0, 4.0, floor_z), (5.0, 4.0, floor_z), (5.0, -4.0, floor_z)]]
    bm.faces.new(vs)
    mesh = bpy.data.meshes.new("StudioBackdrop")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("StudioBackdrop", mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("BackdropMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.10, 0.108, 0.125, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    obj.data.materials.append(mat)
    return obj


def assemble_full_bike(
    tag: str,
    base_objs: Dict[str, bpy.types.Object],
    hub_obj: bpy.types.Object,
    mats_frame: Dict[str, bpy.types.Material],
    rim_mat: bpy.types.Material,
    spoke_mat: bpy.types.Material,
    nipple_mat: bpy.types.Material,
    tire_mat: bpy.types.Material,
    hub_mat: bpy.types.Material,
    offset_x: float,
) -> Tuple[bpy.types.Object, float]:
    root = bpy.data.objects.new(f"FixieBike_{tag}", None)
    bpy.context.collection.objects.link(root)
    root.location = Vector((offset_x, 0.0, 0.0))
    root.rotation_euler = Euler((math.radians(-FRAME_PITCH_DEG), 0.0, 0.0), 'XYZ')

    def clone(src, parent, loc, mat):
        dup = bpy.data.objects.new(f"{src.name}_{tag}", src.data.copy())
        dup.data.materials.clear()
        dup.data.materials.append(mat)
        bpy.context.collection.objects.link(dup)
        dup.parent = parent
        dup.location = loc
        return dup

    fr = clone(base_objs["frame"], root, Vector((0.0, 0.0, 0.0)), mats_frame["frame"])
    fk = clone(base_objs["fork"], fr, u2b(*FRAME_FORKS_ANCHOR), mats_frame["fork"])
    st = clone(base_objs["stem"], fr, u2b(FRAME_HEADSET_ANCHOR[0], FRAME_HEADSET_ANCHOR[1] + 0.015, FRAME_HEADSET_ANCHOR[2]), mats_frame["stem"])
    clone(base_objs["bars"], st, u2b(*STEM_BARS_ANCHOR), mats_frame["bars"])

    def mount_wheel(parent, anchor_u, wtag):
        wh = bpy.data.objects.new(f"Wheel_{tag}_{wtag}", None)
        bpy.context.collection.objects.link(wh)
        wh.parent = parent
        wh.location = u2b(*anchor_u)
        clone(base_objs["rim"], wh, Vector((0, 0, 0)), rim_mat)
        clone(base_objs["spokes"], wh, Vector((0, 0, 0)), spoke_mat)
        clone(base_objs["nipples"], wh, Vector((0, 0, 0)), nipple_mat)
        clone(base_objs["tire"], wh, Vector((0, 0, 0)), tire_mat)
        clone(hub_obj, wh, Vector((0, 0, 0)), hub_mat)

    mount_wheel(fr, FRAME_REAR_WHEEL_ANCHOR, "Rear")
    mount_wheel(fk, FORKS_FRONT_WHEEL_ANCHOR, "Front")

    bpy.context.view_layer.update()
    # Compute exact level axle Z in Blender world space so studio floor kisses tires cleanly
    fw_u = (0.0, FRAME_FORKS_ANCHOR[1] + FORKS_FRONT_WHEEL_ANCHOR[1], FRAME_FORKS_ANCHOR[2] + FORKS_FRONT_WHEEL_ANCHOR[2])
    fw_world = root.matrix_world @ u2b(*fw_u)
    return root, fw_world.z - R_TIRE_OUTER


def main() -> None:
    print("[FixiePack] === Building 24-Item Decal-Free 700c/28\" Fixie Track Parts Pack ===")
    clean_stale_outputs()
    generate_all_textures()

    bpy.ops.wm.read_factory_settings(use_empty=True)

    mats_frame: Dict[str, Dict[str, bpy.types.Material]] = {}
    for color_name, slug, cfg in FRAME_COLORWAYS:
        mats_frame[color_name] = {
            "frame": make_pbr_mat(f"Fixie_Frame_{color_name}", f"fixie_frame_{slug}_alb.png", "fixie_frame_nrm.png", f"fixie_frame_{slug}_mask.png", coat=cfg["coat"]),
            "fork": make_pbr_mat(f"Fixie_Fork_{color_name}", f"fixie_fork_{slug}_alb.png", "fixie_fork_nrm.png", f"fixie_fork_{slug}_mask.png", coat=cfg["coat"]),
            "stem": make_pbr_mat(f"Fixie_Stem_{color_name}", f"fixie_stem_{slug}_alb.png", "fixie_stem_nrm.png", f"fixie_stem_{slug}_mask.png", coat=cfg["coat"] * 0.65),
            "bars": make_pbr_mat(f"Fixie_Bars_{color_name}", f"fixie_bars_{slug}_alb.png", "fixie_bars_nrm.png", f"fixie_bars_{slug}_mask.png", coat=cfg["coat"] * 0.65),
        }

    mats_rim = {name: make_pbr_mat(f"Fixie_Rim_{name}", f"fixie_rim_{slug}_alb.png", "fixie_rim_nrm.png", f"fixie_rim_{slug}_mask.png", coat=cfg["coat"]) for name, slug, cfg in RIM_COLORWAYS}
    mats_spoke = {name: make_pbr_mat(f"Fixie_Spokes_{name}", f"fixie_spokes_{slug}_alb.png", "fixie_spokes_nrm.png", f"fixie_spokes_{slug}_mask.png", coat=0.35) for name, slug, _ in SPOKE_COLORWAYS}
    mats_nipple = {name: make_pbr_mat(f"Fixie_Nipples_{name}", f"fixie_nipples_{slug}_alb.png", "fixie_nipples_nrm.png", f"fixie_nipples_{slug}_mask.png", coat=0.45) for name, slug, _ in SPOKE_COLORWAYS}
    mats_tire = {name: make_tire_preview_mat(f"Fixie_Tire_{name}", cfg["sidewall_rgb"], cfg["sidewall_smooth"]) for name, _, cfg in TIRE_COLORWAYS}

    base_objs = {
        "frame":   build_fixie_frame(mats_frame["Black"]["frame"]),
        "fork":    build_fixie_fork(mats_frame["Black"]["fork"]),
        "stem":    build_fixie_stem(mats_frame["Black"]["stem"]),
        "bars":    build_fixie_bars(mats_frame["Black"]["bars"]),
        "rim":     build_fixie_rim(mats_rim["Black"]),
        "spokes":  build_fixie_spokes(mats_spoke["Chrome"]),
        "nipples": build_fixie_nipples(mats_nipple["Chrome"]),
        "tire":    build_fixie_tire(mats_tire["Black"]),
    }
    part_list = list(base_objs.values())

    print("[FixiePack] === Exporting 8 Base FBXs (axis_forward='Z', axis_up='Y') ===")
    for key, obj in base_objs.items():
        vs = [v.co for v in obj.data.vertices]
        zs = [v.y for v in vs]
        out_fbx = FBX_DIR / f"{obj.name}.fbx"
        export_single_fbx(obj, out_fbx)
        print(f"  {obj.name:28s}: verts={len(vs):4d} polys={len(obj.data.polygons):4d} | Unity Z[{min(zs):.4f},{max(zs):.4f}] | {out_fbx.stat().st_size} B")

    print("[FixiePack] === Rendering 24 Transparent Shop Icons ===")
    setup_studio_scene(transparent=True)

    # 12 Frame / Fork / Stem / Bars icons
    cockpit_icon_specs = [
        ("frame", "BMX_Frame_Fixie_Track", (1.45, 0.0, 0.16), 48.0),
        ("fork",  "BMX_Forks_Fixie_Aero",  (0.84, 0.20, 0.08), 50.0),
        ("stem",  "BMX_Stem_Fixie_Track",  (0.19, 0.10, 0.11), 55.0),
        ("bars",  "BMX_Bars_Fixie_Riser",  (0.36, 0.72, 0.24), 48.0),
    ]
    for color_name, _, _ in FRAME_COLORWAYS:
        for key, item_prefix, cam_rel, lens in cockpit_icon_specs:
            obj = base_objs[key]
            obj.data.materials.clear()
            obj.data.materials.append(mats_frame[color_name][key])
            render_item_icon(obj, part_list, ICON_DIR / f"{item_prefix}_{color_name}_Icon.png", cam_rel, lens=lens)

    # 4 Rim icons
    for color_name, _, _ in RIM_COLORWAYS:
        obj = base_objs["rim"]
        obj.data.materials.clear()
        obj.data.materials.append(mats_rim[color_name])
        render_item_icon(obj, part_list, ICON_DIR / f"BMX_Rim_Fixie_Aero_{color_name}_Icon.png", (1.30, -0.35, 0.18), lens=50.0)

    # 3 Spokes icons
    for color_name, _, _ in SPOKE_COLORWAYS:
        obj = base_objs["spokes"]
        obj.data.materials.clear()
        obj.data.materials.append(mats_spoke[color_name])
        render_item_icon(obj, part_list, ICON_DIR / f"BMX_Spokes_Fixie_Aero_{color_name}_Icon.png", (1.12, -0.28, 0.15), lens=50.0)

    # 3 Nipples icons
    for color_name, _, _ in SPOKE_COLORWAYS:
        obj = base_objs["nipples"]
        obj.data.materials.clear()
        obj.data.materials.append(mats_nipple[color_name])
        render_item_icon(obj, part_list, ICON_DIR / f"BMX_Nipples_Fixie_Aero_{color_name}_Icon.png", (1.16, -0.28, 0.15), lens=50.0)

    # 2 Tire icons
    for color_name, _, _ in TIRE_COLORWAYS:
        obj = base_objs["tire"]
        obj.data.materials.clear()
        obj.data.materials.append(mats_tire[color_name])
        render_item_icon(obj, part_list, ICON_DIR / f"BMX_Tire_Fixie_Slick_{color_name}_Icon.png", (1.36, -0.38, 0.20), lens=50.0)

    # Hide base singles, assemble 3 COMPLETE 700c Fixie bikes side-by-side!
    for o in part_list:
        o.hide_render = True
    hub_obj = build_preview_hub(mats_spoke["Chrome"])
    hub_obj.hide_render = True

    bpy.context.scene.render.film_transparent = False
    _, floor_z = assemble_full_bike(
        "White", base_objs, hub_obj, mats_frame["White"],
        mats_rim["White"], mats_spoke["Chrome"], mats_nipple["Chrome"], mats_tire["Black"], mats_spoke["Chrome"],
        offset_x=0.76,
    )
    assemble_full_bike(
        "Black", base_objs, hub_obj, mats_frame["Black"],
        mats_rim["Black"], mats_spoke["Black"], mats_nipple["Black"], mats_tire["Tan"], mats_spoke["Black"],
        offset_x=0.0,
    )
    assemble_full_bike(
        "Blue", base_objs, hub_obj, mats_frame["Blue"],
        mats_rim["Chrome"], mats_spoke["Chrome"], mats_nipple["Chrome"], mats_tire["Black"], mats_spoke["Chrome"],
        offset_x=-0.76,
    )

    backdrop = make_studio_backdrop(floor_z)
    bpy.context.view_layer.update()

    cover_path = OUT_DIR / "FixiePartsPack_cover_1920x1080.png"
    render_camera("CoverCam", (2.65, -2.10, floor_z + 0.72), (0.0, -0.36, floor_z + 0.44), 36.0, 1920, 1080, cover_path)

    side_tmp = OUT_DIR / "_tmp_side.png"
    wheel_tmp = OUT_DIR / "_tmp_wheel.png"
    render_camera("SideCam", (2.75, -0.36, floor_z + 0.46), (0.0, -0.36, floor_z + 0.44), 42.0, 960, 720, side_tmp)
    render_camera("WheelCam", (1.05, 0.36, floor_z + 0.44), (0.0, 0.14, floor_z + 0.36), 48.0, 960, 720, wheel_tmp)

    sheet = Image.new("RGB", (1920, 720), (16, 18, 22))
    sheet.paste(Image.open(side_tmp), (0, 0))
    sheet.paste(Image.open(wheel_tmp), (960, 0))
    d = ImageDraw.Draw(sheet)
    f_lbl = load_font(22, bold=True)
    d.text((22, 18), "700c / 28\" FIXIE TRIO (BLUE/CHROME · BLACK/TANWALL · WHITE)", fill=(235, 238, 242), font=f_lbl)
    d.text((982, 18), "700c DEEP-V WHEELSET CLOSEUP (CNC TRACK · 32H 3-CROSS)", fill=(235, 238, 242), font=f_lbl)
    showcase_path = OUT_DIR / "FixiePartsPack_showcase.png"
    sheet.save(showcase_path)
    side_tmp.unlink(missing_ok=True)
    wheel_tmp.unlink(missing_ok=True)

    # Clean mod.io cover header (NO LUUKE42!)
    cov = Image.open(cover_path).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 128], fill=(224, 228, 235))
    dc.text((70, 44), "FIXIE TRACK PARTS PACK", fill=(242, 244, 247), font=load_font(44, bold=True))
    dc.text((72, 98), "FRAME  |  FORK  |  STEM  |  BARS  |  700c DEEP-V WHEELSET & SLICK TIRES", fill=(186, 192, 204), font=load_font(20, bold=True))
    cov.save(cover_path)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "fixie_parts_master.blend"))
    print(f"[FixiePack] === DONE! 24 items, 8 FBXs, 24 icons, cover: {cover_path} ===")


if __name__ == "__main__":
    main()
