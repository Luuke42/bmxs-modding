"""Blender 5.3 Generator for Odyssey Mike Aitken BMX Tire Pack (Knobby + Street/Klyte).

Creates a single clean low-poly 20x2.40" BMX tire mesh matching MashBox SDK Bmx_Tire.fbx
dimensions, orientation, and exact 3-channel MG_Tire UV layout (<= 1,800 verts < 2,000 cap!):
  - map1 (UV0):    U in [0..8] circumferential tiling, V in [0..1] symmetric cross-section
                   (left sidewall [0..0.14], tread [0.14..0.86], right sidewall [0.86..1.0])
  - Sticker (UV1): Clean upright logo arcs on upper left & right sidewalls (2x per side, 0° & 180°),
                   reading LEFT-TO-RIGHT upright on BOTH sides! Non-logo faces parked at (0.01, 0.01).
  - Inside (UV2):  Inner casing bead UVs.

Generates photo-matched MG_Tire texture sets (strict SDK limits: BM 256, SidewallMask 256,
NM 512, MM 512 [R=0, G=AO, B=Height for HDRP tessellation, A=Smoothness], Sticker 512 RGBA):
  1. BMX_Tire_Odyssey_AitkenKnobby_Black (cf. 31934.jpg & 31933.png)
     - Deep center channel, chunky twin square dirt knobs, mid shoulder blocks, biting outer lugs
     - Interleaved condensed O A D I Y T S K S E E N Y (white + orange #E87A24) sidewall hotpatch
  2. BMX_Tire_Odyssey_AitkenStreet_Black (cf. 31936.jpg & 31935.jpg)
     - Fast diamond-knurled notched center strip, twin wide rectangular tread rows, angled buttress fins
     - Crisp white italic 'ODYSSEY  100 PSI MAX' + outlined 'Klyte' sidewall hotpatch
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

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\odyssey-aitken-tires")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)


def u2b(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


def load_font(size: int, style: str = "bold") -> ImageFont.FreeTypeFont:
    table = {
        "condensed": [r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
        "italic_bold": [r"C:\Windows\Fonts\arialbi.ttf", r"C:\Windows\Fonts\calibriz.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
        "bold": [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\impact.ttf"],
        "klyte": [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbi.ttf", r"C:\Windows\Fonts\bahnschrift.ttf"],
    }
    for p in table.get(style, table["bold"]):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Texture Utilities (MG_Tire HDRP Pack)
# ---------------------------------------------------------------------------
def height_to_normal_rgb(h: np.ndarray, strength: float = 10.0) -> np.ndarray:
    """Periodic wrap-safe normal map (OpenGL +Y green matching HDRP)."""
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def pack_tire_mask(ao: np.ndarray, height: np.ndarray, smoothness: np.ndarray) -> np.ndarray:
    """Exact MashBox MG_Tire MaskMap packing (verified from BMX_Tire_Beebikes_Reuben_MM.png):
      R = Metallic (0)
      G = Ambient Occlusion (0.52..0.98)
      B = Height / Tessellation Displacement (0..0.96 on knobs, 0 on sidewalls)
      A = Smoothness (0.14..0.34 vulcanized rubber)
    """
    r = np.zeros_like(ao, dtype=np.float32)
    rgba = np.stack([r, np.clip(ao, 0, 1), np.clip(height, 0, 1), np.clip(smoothness, 0, 1)], axis=-1)
    return np.clip(rgba * 255.0, 0, 255).astype(np.uint8)


def soft_box(du: np.ndarray, dv: np.ndarray, hw: float, hh: float, bevel: float = 0.012) -> np.ndarray:
    """Rounded beveled rectangular lug profile in [-0.5..0.5] periodic tile space."""
    ax = np.abs(du) - hw
    ay = np.abs(dv) - hh
    outside = np.sqrt(np.maximum(ax, 0.0) ** 2 + np.maximum(ay, 0.0) ** 2) + np.minimum(np.maximum(ax, ay), 0.0)
    return np.clip(1.0 - (outside + bevel * 0.5) / max(bevel, 1e-4), 0.0, 1.0)


def build_shared_sidewall_mask(size: int = 256) -> None:
    """Exact SDK TireShader_BMX_Tire_Sidewall_Mask convention: white sidewalls, black tread."""
    S = size
    v = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]
    # Note: PNG row 0 = V=1.0 (right sidewall), row S-1 = V=0.0 (left sidewall)
    v_top = 1.0 - v
    # Smooth tight ramp at tread/sidewall edge (0.145 / 0.855)
    mask = np.clip((0.150 - v_top) / 0.018, 0.0, 1.0) + np.clip((v_top - 0.850) / 0.018, 0.0, 1.0)
    arr = np.clip(mask * 255.0, 0, 255).astype(np.uint8)
    arr2d = np.broadcast_to(arr, (S, S))
    Image.fromarray(arr2d, mode="L").save(TEX_DIR / "aitken_sidewall_mask.png")
    # 4x4 transparent black texture for MG_Tire _PatternOverlayMap & _EmissiveColorMap (prevents Unity whiteTexture Alpha=1 overlay!)
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(TEX_DIR / "aitken_empty_rgba.png")


def jfa_dilate_rgb(rgba_u8: np.ndarray, alpha_thresh: int = 24) -> np.ndarray:
    """Jump Flood RGB dilation across transparent pixels so stickers never get dark/muddy mip edges."""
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
    out[..., :3] = np.where(mask[..., None], rgba_u8[..., :3], np.where((seed_y >= 0)[..., None], fill, rgba_u8[..., :3]))
    return out


def periodic_noise(S: int, fx: int, fy: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((fy, fx), dtype=np.float32)
    yy = np.arange(S, dtype=np.float32) / S * fy
    xx = np.arange(S, dtype=np.float32) / S * fx
    y0 = np.floor(yy).astype(np.int32) % fy
    x0 = np.floor(xx).astype(np.int32) % fx
    y1, x1 = (y0 + 1) % fy, (x0 + 1) % fx
    ty, tx = yy - np.floor(yy), xx - np.floor(xx)
    ty = ty * ty * (3.0 - 2.0 * ty)
    tx = tx * tx * (3.0 - 2.0 * tx)
    v00, v10 = g[np.ix_(y0, x0)], g[np.ix_(y0, x1)]
    v01, v11 = g[np.ix_(y1, x0)], g[np.ix_(y1, x1)]
    return (v00 * (1 - tx[None, :]) + v10 * tx[None, :]) * (1 - ty[:, None]) + (v01 * (1 - tx[None, :]) + v11 * tx[None, :]) * ty[:, None]


def build_knobby_textures(size: int = 1024) -> None:
    """Razor-sharp Odyssey Aitken Knobby (31933.png & 31934.jpg) PBR + full-height JFA sticker.
    N_PITCH = 2.0 paired with UV0 U=[0..32] -> 64 crisp knobs around 20" wheel at 4x LINEAR texel density!
    """
    S = size
    u = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]

    # Organic vulcanized rubber scuffing & fine mold micro-grain
    scuff = (
        0.50 * periodic_noise(S, 8, 8, 31931)
        + 0.30 * periodic_noise(S, 24, 24, 31932)
        + 0.20 * periodic_noise(S, 64, 64, 31933)
    )
    rng = np.random.default_rng(31933)
    rubber_grain = rng.normal(0.0, 0.011, (S, S)).astype(np.float32)

    # 2 pitches per U tile x 32 tiles around wheel = 64 crisp knobs (4x sharper than prior N_PITCH=8!)
    N_PITCH = 2.0
    p_u = (u * N_PITCH) % 1.0 - 0.5
    dv = np.abs(v - 0.50)

    # Crisp center parting mold line & bead rim knurling (matches Reuben SDK tire detail!)
    mold_seam = np.exp(-(dv / 0.0032) ** 2) * 0.09
    bead_band = ((dv > 0.465) & (dv < 0.495)).astype(np.float32)
    bead_knurl = bead_band * (0.5 + 0.5 * np.sin(u * 48.0 * 2.0 * math.pi)) * 0.24
    sidewall_rib = (np.sin(u * N_PITCH * 2.0 * math.pi) > 0.72).astype(np.float32) * np.exp(-((dv - 0.365) / 0.005) ** 2) * 0.16

    # Steep 80-deg beveled lugs (bevel=0.014 -> razor-sharp knob edges!)
    # 1. Twin center square dirt knobs + narrow center channel + subtle connecting tie-bar
    c_lug = soft_box(p_u, dv - 0.068, hw=0.305, hh=0.036, bevel=0.016)
    c_tie = soft_box(p_u, dv - 0.068, hw=0.50, hh=0.012, bevel=0.010) * 0.20
    c_sipe = np.exp(-(p_u / 0.022) ** 2) * 0.11 * c_lug

    # 2. Inner mid-shoulder split twin blocks (matching 31933.png!)
    m_lug = soft_box(p_u, dv - 0.164, hw=0.315, hh=0.040, bevel=0.016)
    m_slot = np.exp(-((dv - 0.164) / 0.0055) ** 2) * 0.14 * m_lug

    # 3. Outer biting shoulder trapezoidal cornering lugs
    side_sign = np.where(v >= 0.5, 1.0, -1.0)
    shear_u = ((u * N_PITCH + side_sign * (dv - 0.258) * 0.72) % 1.0) - 0.5
    o_lug = soft_box(shear_u, dv - 0.266, hw=0.285, hh=0.040, bevel=0.018)
    o_top_dip = np.exp(-(shear_u / 0.042) ** 2) * 0.08 * o_lug

    # Crisp diagonal rubber mold knurling across lug tops (Reuben-grade micro detail!)
    knurl = (np.sin((u * 64.0 + v * 64.0) * 2.0 * math.pi) * np.sin((u * 64.0 - v * 64.0) * 2.0 * math.pi)) * 0.035

    knob_mask = np.maximum(np.maximum(c_lug, m_lug), o_lug)
    h_raw = (
        0.04
        + c_tie
        + 0.90 * np.clip(c_lug - c_sipe, 0.0, 1.0)
        + 0.86 * np.clip(m_lug - m_slot, 0.0, 1.0)
        + 0.82 * np.clip(o_lug - o_top_dip, 0.0, 1.0)
    )
    h_raw = np.minimum(h_raw, 0.95)
    tread_env = np.clip((0.355 - dv) / 0.016, 0.0, 1.0)
    h_field = np.clip((h_raw + knurl * knob_mask + mold_seam) * tread_env + (0.04 + sidewall_rib + bead_knurl) * (1.0 - tread_env) + rubber_grain, 0.0, 1.0)

    h_png = np.flipud(h_field)
    knob_png = np.flipud(knob_mask * tread_env)
    tread_png = np.flipud(tread_env)
    scuff_png = np.flipud(scuff)

    # Full-dynamic-range tangent normal map (strength=30 -> crisp 0..255 bevel edges!)
    nrm_1k = height_to_normal_rgb(h_png, strength=30.0)
    Image.fromarray(nrm_1k, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_knobby_nm.png")
    Image.fromarray(nrm_1k, mode="RGB").save(OUT_DIR / "aitken_knobby_nm_1k.png")

    # Crisp Reuben-style MaskMap: R=0, G=AO [0.38..1.0], B=Height [0..0.72] (smoothed & non-caving!), A=Smoothness [0.10..0.30]
    ao = np.clip(0.50 + 0.50 * knob_png - 0.14 * (1.0 - knob_png) * tread_png + (scuff_png - 0.5) * 0.10, 0.38, 1.0)
    h_smooth = np.array(
        Image.fromarray(np.clip(h_png * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=1.0)),
        dtype=np.float32,
    ) / 255.0
    disp_h = np.clip(h_smooth * 0.72, 0.0, 0.72) * tread_png
    smoothness = np.clip(0.14 + 0.13 * knob_png + (scuff_png - 0.5) * 0.08, 0.10, 0.30)
    mm_1k = pack_tire_mask(ao, disp_h, smoothness)
    Image.fromarray(mm_1k, mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_knobby_mm.png")
    Image.fromarray(mm_1k, mode="RGBA").save(OUT_DIR / "aitken_knobby_mm_1k.png")

    # Deep matte vulcanized charcoal-black rubber albedo matching real product photos
    alb_lum = np.clip(18.0 + 9.0 * knob_png - 6.0 * (1.0 - knob_png) * tread_png + (scuff_png - 0.5) * 7.0 + rubber_grain * 45.0, 10.0, 32.0)
    alb_rgb = np.stack([alb_lum * 0.99, alb_lum * 1.00, alb_lum * 1.03], axis=-1).astype(np.uint8)
    Image.fromarray(alb_rgb, mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_knobby_bm.png")
    Image.fromarray(alb_rgb, mode="RGB").save(OUT_DIR / "aitken_knobby_bm_1k.png")

    # 3.5x sharper full-canvas Sidewall Hotpatch Sticker (512x512 RGBA, supersampled at 2048px + JFA dilated!)
    # Both left & right UV1 arcs map to the SAME full [0.08..0.92] upright height!
    HI = 2048
    st_hi = Image.new("RGBA", (HI, HI), (0, 0, 0, 0))
    word = "ULLEYGSESNEDS"
    f_w = load_font(560, style="condensed")
    f_o = load_font(520, style="condensed")
    strip = Image.new("RGBA", (4200, 780), (0, 0, 0, 0))
    d_s = ImageDraw.Draw(strip)
    x_cur = 60
    for idx, ch in enumerate(word):
        is_orange = (idx % 2 == 1)
        col = (238, 122, 32, 255) if is_orange else (248, 248, 246, 255)
        fnt = f_o if is_orange else f_w
        bb = d_s.textbbox((0, 0), ch, font=fnt)
        cw = bb[2] - bb[0]
        y_off = 96 if is_orange else 54
        d_s.text((x_cur - bb[0], y_off), ch, fill=col, font=fnt)
        x_cur += max(175, cw + 18)
    cropped = strip.crop((40, 20, x_cur + 40, 740))
    squeezed = cropped.resize((int(HI * 0.90), int(HI * 0.68)), Image.Resampling.LANCZOS)
    st_hi.paste(squeezed, (int(HI * 0.05), int((HI - squeezed.height) * 0.5)), squeezed)
    st_512 = np.array(st_hi.resize((512, 512), Image.Resampling.LANCZOS))
    st_512 = jfa_dilate_rgb(st_512, alpha_thresh=32)
    Image.fromarray(st_512, "RGBA").save(TEX_DIR / "aitken_knobby_sticker.png")
    Image.fromarray(st_512, "RGBA").save(OUT_DIR / "aitken_knobby_sticker.png")


def build_street_textures(size: int = 1024) -> None:
    """Razor-sharp Odyssey Aitken Street / Klyte (31936.jpg & 31935.jpg) PBR + full-height JFA sticker.
    N_PITCH = 2.0 paired with UV0 U=[0..32] -> 64 crisp blocks around 20" wheel at 4x LINEAR texel density!
    """
    S = size
    u = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]

    scuff = (
        0.50 * periodic_noise(S, 8, 8, 31941)
        + 0.30 * periodic_noise(S, 24, 24, 31942)
        + 0.20 * periodic_noise(S, 64, 64, 31943)
    )
    rng = np.random.default_rng(31935)
    rubber_grain = rng.normal(0.0, 0.010, (S, S)).astype(np.float32)

    N_PITCH = 2.0
    p_u = (u * N_PITCH) % 1.0 - 0.5
    dv = np.abs(v - 0.50)
    side_sign = np.where(v >= 0.5, 1.0, -1.0)

    # Crisp diamond-knurled micro texture on street rubber blocks (iconic Aitken Street feel from 31935.jpg!)
    k1 = np.abs(np.sin((u * 48.0 + v * 64.0) * 2.0 * math.pi))
    k2 = np.abs(np.sin((u * 48.0 - v * 64.0) * 2.0 * math.pi))
    knurl = (k1 * k2) * 0.095

    bead_band = ((dv > 0.465) & (dv < 0.495)).astype(np.float32)
    bead_knurl = bead_band * (0.5 + 0.5 * np.sin(u * 48.0 * 2.0 * math.pi)) * 0.24

    # 1. Fast-rolling continuous notched center strip (dv < 0.072) with crisp rectangular teeth & pinholes
    center_base = np.clip((0.074 - dv) / 0.005, 0.0, 1.0)
    notch_u = ((u * N_PITCH + np.where(v >= 0.5, 0.0, 0.5)) % 1.0) - 0.5
    notch = soft_box(notch_u, dv - 0.060, hw=0.20, hh=0.022, bevel=0.012)
    pin_u = ((u * N_PITCH * 2.0 + 0.25) % 1.0) - 0.5
    pin = soft_box(pin_u, dv, hw=0.08, hh=0.007, bevel=0.006) * 0.72
    center_blk = np.clip(center_base - notch * 0.92 - pin, 0.0, 1.0)

    # 2. Inner wide rectangular tread block row (steep 80-deg walls!)
    r1_blk = soft_box(p_u, dv - 0.134, hw=0.38, hh=0.044, bevel=0.014)

    # 3. Outer mid rectangular block row
    r2_blk = soft_box(p_u, dv - 0.230, hw=0.37, hh=0.039, bevel=0.014)

    # 4. Angled shark-fin ribbed shoulder buttress lugs
    fin_u = ((u * N_PITCH + side_sign * (dv - 0.285) * 2.2) % 1.0) - 0.5
    r3_fin = soft_box(fin_u, dv - 0.310, hw=0.23, hh=0.042, bevel=0.016) * np.clip((0.355 - dv) / 0.035, 0.0, 1.0)

    block_mask = np.maximum(np.maximum(center_blk, r1_blk), np.maximum(r2_blk, r3_fin))
    tread_env = np.clip((0.358 - dv) / 0.016, 0.0, 1.0)
    h_field = (
        0.05
        + 0.80 * center_blk
        + 0.76 * r1_blk
        + 0.68 * r2_blk
        + 0.48 * r3_fin
        + knurl * np.clip(center_blk + 0.45 * r1_blk + 0.25 * r2_blk, 0.0, 1.0)
    )
    h_field = np.clip(np.minimum(h_field, 0.93) * tread_env + (0.04 + bead_knurl) * (1.0 - tread_env) + rubber_grain, 0.0, 1.0)

    h_png = np.flipud(h_field)
    blk_png = np.flipud(block_mask * tread_env)
    tread_png = np.flipud(tread_env)
    scuff_png = np.flipud(scuff)

    nrm_1k = height_to_normal_rgb(h_png, strength=26.0)
    Image.fromarray(nrm_1k, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_street_nm.png")
    Image.fromarray(nrm_1k, mode="RGB").save(OUT_DIR / "aitken_street_nm_1k.png")

    ao = np.clip(0.52 + 0.48 * blk_png - 0.14 * (1.0 - blk_png) * tread_png + (scuff_png - 0.5) * 0.10, 0.40, 1.0)
    h_smooth = np.array(
        Image.fromarray(np.clip((h_png - 0.05) * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=1.0)),
        dtype=np.float32,
    ) / 255.0
    disp_h = np.clip(h_smooth * 0.68, 0.0, 0.68) * tread_png
    smoothness = np.clip(0.15 + 0.13 * blk_png + (scuff_png - 0.5) * 0.08, 0.11, 0.31)
    mm_1k = pack_tire_mask(ao, disp_h, smoothness)
    Image.fromarray(mm_1k, mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_street_mm.png")
    Image.fromarray(mm_1k, mode="RGBA").save(OUT_DIR / "aitken_street_mm_1k.png")

    alb_lum = np.clip(18.0 + 9.0 * blk_png - 5.0 * (1.0 - blk_png) * tread_png + (scuff_png - 0.5) * 6.5 + rubber_grain * 42.0, 10.0, 32.0)
    alb_rgb = np.stack([alb_lum * 0.99, alb_lum * 1.00, alb_lum * 1.02], axis=-1).astype(np.uint8)
    Image.fromarray(alb_rgb, mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_street_bm.png")
    Image.fromarray(alb_rgb, mode="RGB").save(OUT_DIR / "aitken_street_bm_1k.png")

    # 3.5x sharper full-canvas Street Sidewall Sticker (supersampled 2048px + JFA dilated!)
    HI = 2048
    st_hi = Image.new("RGBA", (HI, HI), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st_hi)
    f_ody = load_font(235, style="italic_bold")
    f_psi = load_font(120, style="italic_bold")
    f_kly = load_font(185, style="klyte")
    bb_o = sd.textbbox((0, 0), "ULYSSES", font=f_ody)
    bb_p = sd.textbbox((0, 0), "100 PSI MAX", font=f_psi)
    bb_k = sd.textbbox((0, 0), "Klyte", font=f_kly)
    ow, pw, kw = bb_o[2] - bb_o[0], bb_p[2] - bb_p[0], bb_k[2] - bb_k[0]
    gap1, gap2 = 54, 62
    total_w = ow + gap1 + pw + gap2 + kw
    scale_x = (HI * 0.90) / total_w
    strip = Image.new("RGBA", (total_w + 160, 420), (0, 0, 0, 0))
    ds = ImageDraw.Draw(strip)
    ox = 80 - bb_o[0]
    px = ox + bb_o[0] + ow + gap1 - bb_p[0]
    kx = px + bb_p[0] + pw + gap2 - bb_k[0]
    ds.text((ox, 210 - (bb_o[1] + bb_o[3]) // 2), "ULYSSES", fill=(248, 248, 246, 255), font=f_ody)
    ds.text((px, 210 - (bb_p[1] + bb_p[3]) // 2), "100 PSI MAX", fill=(240, 240, 238, 255), font=f_psi)
    ds.text((kx, 210 - (bb_k[1] + bb_k[3]) // 2), "Klyte", fill=(246, 246, 244, 255), font=f_kly)
    sw = strip.resize((int(HI * 0.92), int(min(HI * 0.72, strip.height * scale_x * 2.1))), Image.Resampling.LANCZOS)
    st_hi.paste(sw, (int(HI * 0.04), int((HI - sw.height) * 0.5)), sw)
    st_512 = np.array(st_hi.resize((512, 512), Image.Resampling.LANCZOS))
    st_512 = jfa_dilate_rgb(st_512, alpha_thresh=32)
    Image.fromarray(st_512, "RGBA").save(TEX_DIR / "aitken_street_sticker.png")
    Image.fromarray(st_512, "RGBA").save(OUT_DIR / "aitken_street_sticker.png")


# ---------------------------------------------------------------------------
# Exact BMX Streets 20x2.40" Tire Mesh (<= 1,800 verts < 2,000 SDK cap!)
# 3 UV Channels: map1 (UV0), Sticker (UV1), Inside (UV2)
# ---------------------------------------------------------------------------
def build_tire_mesh(
    n_circ: int = 56,
    n_prof: int = 24,
    outer_r: float = 0.2645,
    bead_r: float = 0.2030,
    half_width_m: float = 0.0315,
    name: str = "BMX_Tire_Ulysses_Legend",
) -> bpy.types.Object:
    """Clean torus-profile BMX tire centered at (0,0,0), axle along Unity X.
    n_circ=56 * n_prof=25 => ~1,400 unique verts (after Unity UV seam splits ~1,600–1,800 <= 2,000!).
    """
    # 64 x 20 locks 1:1 to the 64 tread knobs (eliminating gcd(64,52)=4 moire dents!) while staying <= 2,000 Unity verts!
    n_circ = 64
    n_prof = 20

    # Build plump 2.40" rounded horseshoe cross-section (from left bead -> left sidewall -> crown -> right sidewall -> right bead)
    # t in [0..1] along profile arc (V coordinate!)
    profile: List[Tuple[float, float, float]] = []  # (x, r, v0)
    for j in range(n_prof + 1):
        t = j / n_prof
        # Angle goes from -128 deg (left bead) through 0 deg (crown) to +128 deg (right bead)
        ang = math.radians(-128.0 + 256.0 * t)
        # Slightly plump rounded crown + wide vertical sidewalls
        r_base = bead_r + (outer_r - bead_r) * (0.5 + 0.5 * math.cos(ang * 0.90))
        # Ensure exact outer_r at crown and smooth rounded belly down to bead_r
        if abs(t - 0.5) < 0.01:
            r = outer_r
        else:
            r_norm = (math.cos(ang) - math.cos(math.radians(128.0))) / (1.0 - math.cos(math.radians(128.0)))
            r = bead_r + (outer_r - bead_r) * math.pow(max(0.0, r_norm), 0.72)
        x = half_width_m * math.sin(ang) * 1.03
        # Keep exact sidewall width <= 0.0315m
        x = max(-half_width_m, min(half_width_m, x))
        profile.append((x, r, t))

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("map1")
    uv1 = bm.loops.layers.uv.new("Sticker")
    uv2 = bm.loops.layers.uv.new("Inside")

    verts_grid: List[List[bmesh.types.BMVert]] = []
    for i in range(n_circ):
        theta = (2.0 * math.pi * i) / n_circ
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for (x, r, _v0) in profile:
            y = r * ct
            z = r * st
            ring.append(bm.verts.new(u2b(x, y, z)))
        verts_grid.append(ring)

    # Logo hotpatch spans 10 segments (~56 deg arc) on TWO opposing sides per flank, centered at 12 & 6 o'clock!
    PATCH_SPAN = 10
    PATCH_STARTS = (59, 27)
    # Sidewall band profile indices for n_prof=20
    LEFT_J0, LEFT_J1 = 1, 4
    RIGHT_J0, RIGHT_J1 = n_prof - 4, n_prof - 1

    def patch_u_range(i_idx: int) -> Tuple[float, float] | None:
        for ps in PATCH_STARTS:
            off = (i_idx - ps) % n_circ
            if 0 <= off < PATCH_SPAN:
                return (off / PATCH_SPAN, (off + 1) / PATCH_SPAN)
        return None

    for i in range(n_circ):
        inext = (i + 1) % n_circ
        # UV0 tiles U=[0..32] (paired with N_PITCH=2 -> 64 crisp knobs around wheel at 4x linear texel density!)
        u0_a = (32.0 * i) / n_circ
        u0_b = (32.0 * (i + 1)) / n_circ
        pu = patch_u_range(i)

        for j in range(n_prof):
            v0_a = profile[j][2]
            v0_b = profile[j + 1][2]
            f = bm.faces.new((
                verts_grid[i][j],
                verts_grid[inext][j],
                verts_grid[inext][j + 1],
                verts_grid[i][j + 1],
            ))
            f.smooth = True

            # UV0 (map1)
            f.loops[0][uv0].uv = (u0_a, v0_a)
            f.loops[1][uv0].uv = (u0_b, v0_a)
            f.loops[2][uv0].uv = (u0_b, v0_b)
            f.loops[3][uv0].uv = (u0_a, v0_b)

            # UV2 (Inside)
            f.loops[0][uv2].uv = (u0_a, 0.32 + 0.36 * v0_a)
            f.loops[1][uv2].uv = (u0_b, 0.32 + 0.36 * v0_a)
            f.loops[2][uv2].uv = (u0_b, 0.32 + 0.36 * v0_b)
            f.loops[3][uv2].uv = (u0_a, 0.32 + 0.36 * v0_b)

            # UV1 (Sticker) — BOTH sidewalls share the FULL [0.08..0.92] vertical sticker canvas (3.5x sharper lettering!)
            if pu is not None and RIGHT_J0 <= j < RIGHT_J1:
                ua, ub = 1.0 - pu[0], 1.0 - pu[1]
                tv_a = 0.92 - ((j - RIGHT_J0) / (RIGHT_J1 - RIGHT_J0)) * 0.84
                tv_b = 0.92 - ((j + 1 - RIGHT_J0) / (RIGHT_J1 - RIGHT_J0)) * 0.84
                f.loops[0][uv1].uv = (ua, tv_a)
                f.loops[1][uv1].uv = (ub, tv_a)
                f.loops[2][uv1].uv = (ub, tv_b)
                f.loops[3][uv1].uv = (ua, tv_b)
            elif pu is not None and LEFT_J0 <= j < LEFT_J1:
                ua, ub = pu[0], pu[1]
                tv_a = 0.08 + ((j - LEFT_J0) / (LEFT_J1 - LEFT_J0)) * 0.84
                tv_b = 0.08 + ((j + 1 - LEFT_J0) / (LEFT_J1 - LEFT_J0)) * 0.84
                f.loops[0][uv1].uv = (ua, tv_a)
                f.loops[1][uv1].uv = (ub, tv_a)
                f.loops[2][uv1].uv = (ub, tv_b)
                f.loops[3][uv1].uv = (ua, tv_b)
            else:
                # Park non-sticker faces safely on transparent corner pixel (0.01, 0.01)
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


def build_preview_rim() -> bpy.types.Object:
    """Temporary black 20\" BMX rim + spokes for photorealistic Blender preview renders ONLY (not exported)."""
    bm = bmesh.new()
    n_c = 48
    # Simple clean rim box profile
    prof = [(-0.016, 0.206), (-0.016, 0.193), (0.016, 0.193), (0.016, 0.206)]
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
    # Add hub + 36 simple spokes
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.022, radius2=0.022, depth=0.10, matrix=Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    for k in range(28):
        a = 2.0 * math.pi * k / 28
        side = -1.0 if (k % 2 == 0) else 1.0
        p0 = u2b(side * 0.032, 0.020 * math.cos(a + side * 0.25), 0.020 * math.sin(a + side * 0.25))
        p1 = u2b(0.0, 0.193 * math.cos(a), 0.193 * math.sin(a))
        d = p1 - p0
        mid = (p0 + p1) * 0.5
        rot = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        rot.translation = mid
        bmesh.ops.create_cone(bm, cap_ends=False, segments=6, radius1=0.0012, radius2=0.0012, depth=d.length, matrix=rot)

    mesh = bpy.data.meshes.new("_PreviewRim")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("_PreviewRim", mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("_RimBlack")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.042, 0.048, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.30
    obj.data.materials.append(mat)
    return obj


def make_tire_preview_mat(name: str, bm_path: Path, nm_path: Path, mm_path: Path, st_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.38

    uv0 = nt.nodes.new("ShaderNodeUVMap")
    uv0.uv_map = "map1"
    uv1 = nt.nodes.new("ShaderNodeUVMap")
    uv1.uv_map = "Sticker"

    ib = bpy.data.images.load(str(bm_path), check_existing=True); ib.colorspace_settings.name = 'sRGB'
    tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = ib
    nt.links.new(uv0.outputs["UV"], tb.inputs["Vector"])

    ist = bpy.data.images.load(str(st_path), check_existing=True); ist.colorspace_settings.name = 'sRGB'
    tst = nt.nodes.new("ShaderNodeTexImage"); tst.image = ist; tst.extension = 'CLIP'
    nt.links.new(uv1.outputs["UV"], tst.inputs["Vector"])

    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    nt.links.new(tst.outputs["Alpha"], mix.inputs["Factor"])
    nt.links.new(tb.outputs["Color"], mix.inputs["A"])
    nt.links.new(tst.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

    inm = bpy.data.images.load(str(nm_path), check_existing=True); inm.colorspace_settings.name = 'Non-Color'
    tnm = nt.nodes.new("ShaderNodeTexImage"); tnm.image = inm
    nt.links.new(uv0.outputs["UV"], tnm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.25
    nt.links.new(tnm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    imm = bpy.data.images.load(str(mm_path), check_existing=True); imm.colorspace_settings.name = 'Non-Color'
    tmm = nt.nodes.new("ShaderNodeTexImage"); tmm.image = imm
    nt.links.new(uv0.outputs["UV"], tmm.inputs["Vector"])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(tmm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


def setup_studio(transparent: bool = False):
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
        bg.inputs["Color"].default_value = (0.12, 0.13, 0.15, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    add_area("Key", (0.75, -0.55, 0.65), (0.0, 0.0, 0.05), 55.0, 1.0, (1.0, 0.97, 0.93))
    add_area("Fill", (-0.80, 0.45, 0.45), (0.0, 0.0, 0.05), 32.0, 1.2, (0.85, 0.90, 1.0))
    add_area("Rim", (0.0, 0.70, 0.75), (0.0, 0.0, 0.10), 42.0, 1.0, (1.0, 0.98, 0.96))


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


def add_preview_displace(obj: bpy.types.Object, mm_path: Path, strength: float):
    """Apply Subdivision + blue-channel Height displacement on a TEMP preview copy to match HDRP MG_Tire tessellation!"""
    sub = obj.modifiers.new("PreviewSubsurf", type='SUBSURF')
    sub.levels = 2; sub.render_levels = 2
    tex = bpy.data.textures.new(f"_Disp_{obj.name}", type='IMAGE')
    im = bpy.data.images.load(str(mm_path), check_existing=True)
    im.colorspace_settings.name = 'Non-Color'
    tex.image = im
    # Extract B channel via temp greyscale PNG for Blender Displace modifier accuracy!
    arr = np.asarray(Image.open(mm_path).convert("RGBA"), dtype=np.uint8)
    b_path = OUT_DIR / f"_tmp_disp_{obj.name}.png"
    Image.fromarray(arr[..., 2], mode="L").save(b_path)
    im_b = bpy.data.images.load(str(b_path), check_existing=True)
    im_b.colorspace_settings.name = 'Non-Color'
    tex.image = im_b
    disp = obj.modifiers.new("PreviewDisplace", type='DISPLACE')
    disp.texture = tex
    disp.texture_coords = 'UV'
    disp.uv_layer = "map1"
    disp.strength = strength
    disp.mid_level = 0.0


def main():
    print("[AitkenTires] === 1. Generating Knobby & Street/Klyte MG_Tire Texture Sets ===")
    build_shared_sidewall_mask(256)
    build_knobby_textures(1024)
    build_street_textures(1024)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    tire = build_tire_mesh()

    vs = [v.co for v in tire.data.vertices]
    xs, ys, zs = [-v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    print(f"[AitkenTires] EXPORT verts={len(vs)} faces={len(tire.data.polygons)} | Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}] | UVs={[u.name for u in tire.data.uv_layers]}")

    # Export clean low-poly tire FBX (NO preview displacement, NO rim!)
    bpy.ops.object.select_all(action='DESELECT')
    tire.select_set(True)
    bpy.context.view_layer.objects.active = tire
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_DIR / "BMX_Tire_Ulysses_Legend.fbx"),
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        bake_space_transform=True,
        axis_forward='Z',
        axis_up='Y',
        object_types={'MESH'},
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
    )

    # Preview renders with rim + simulated HDRP tessellation displacement!
    mat_knobby = make_tire_preview_mat("Aitken_Knobby", OUT_DIR / "aitken_knobby_bm_1k.png", OUT_DIR / "aitken_knobby_nm_1k.png", OUT_DIR / "aitken_knobby_mm_1k.png", OUT_DIR / "aitken_knobby_sticker.png")
    mat_street = make_tire_preview_mat("Aitken_Street", OUT_DIR / "aitken_street_bm_1k.png", OUT_DIR / "aitken_street_nm_1k.png", OUT_DIR / "aitken_street_mm_1k.png", OUT_DIR / "aitken_street_sticker.png")

    prev_knobby = tire.copy(); prev_knobby.data = tire.data.copy(); prev_knobby.name = "PrevKnobby"
    prev_knobby.data.materials.append(mat_knobby)
    bpy.context.collection.objects.link(prev_knobby)
    add_preview_displace(prev_knobby, OUT_DIR / "aitken_knobby_mm_1k.png", 0.0085)

    prev_street = tire.copy(); prev_street.data = tire.data.copy(); prev_street.name = "PrevStreet"
    prev_street.data.materials.append(mat_street)
    bpy.context.collection.objects.link(prev_street)
    add_preview_displace(prev_street, OUT_DIR / "aitken_street_mm_1k.png", 0.0048)

    tire.hide_render = True
    rim = build_preview_rim()

    setup_studio(transparent=True)
    # 256x256 Shop Icons (tire only, clean transparent BG)
    rim.hide_render = True
    prev_street.hide_render = True
    render_cam("IconKnobby", (-0.68, 0.34, 0.24), (0.0, 0.0, 0.0), 46.0, 256, 256, ICON_DIR / "BMX_Tire_Ulysses_LegendKnobby_Black_Icon.png")
    prev_knobby.hide_render = True
    prev_street.hide_render = False
    render_cam("IconStreet", (-0.68, 0.34, 0.24), (0.0, 0.0, 0.0), 46.0, 256, 256, ICON_DIR / "BMX_Tire_Ulysses_LegendStreet_Black_Icon.png")

    # 4-panel Gauntlet comparison sheet matching 31936, 31935, 31934, 31933!
    bpy.context.scene.render.film_transparent = False
    rim.hide_render = False
    # Angle note: u2b(x,y,z) = (-x, z, y) -> right sidewall (+X) sits at Blender -X!
    # Patch 1 (i in 9..16 -> theta ~ 62..111 deg -> +Z/+Y -> Blender +Y/+Z!)
    panels = [
        ("STREET TREAD CLOSEUP (cf. 31936)",   False, (0.00, 0.32, 0.42),  (0.0, 0.16, 0.18), 54.0),
        ("STREET 3/4 + LOGO (cf. 31935)",      False, (-0.36, 0.28, 0.38), (0.0, 0.10, 0.18), 46.0),
        ("KNOBBY SIDE + LOGO (cf. 31934)",     True,  (-0.88, 0.00, 0.00), (0.0, 0.00, 0.00), 38.0),
        ("KNOBBY 3/4 + LOGO (cf. 31933)",      True,  (-0.36, 0.28, 0.38), (0.0, 0.10, 0.18), 46.0),
    ]
    sheet = Image.new("RGB", (1600, 1200), (22, 24, 28))
    ds = ImageDraw.Draw(sheet)
    fl = load_font(22, style="bold")
    for i, (lbl, is_knobby, loc, tgt, lens) in enumerate(panels):
        prev_knobby.hide_render = not is_knobby
        prev_street.hide_render = is_knobby
        tp = OUT_DIR / f"_tmp_tire_{i}.png"
        render_cam(f"V_{i}", loc, tgt, lens, 800, 600, tp)
        x0, y0 = (i % 2) * 800, (i // 2) * 600
        sheet.paste(Image.open(tp), (x0, y0))
        ds.text((x0 + 18, y0 + 14), lbl, fill=(242, 244, 248), font=fl)
        tp.unlink(missing_ok=True)
    sheet.save(OUT_DIR / "aitken_tires_verify.png")

    # 1920x1080 dual-tire mod.io cover
    prev_knobby.hide_render = False
    prev_street.hide_render = False
    prev_knobby.location = Vector((-0.24, -0.05, 0.0))
    prev_street.location = Vector((0.24, 0.05, 0.0))
    rim_s = rim.copy(); rim_s.data = rim.data.copy()
    bpy.context.collection.objects.link(rim_s)
    rim.location = prev_knobby.location
    rim_s.location = prev_street.location
    cov_p = OUT_DIR / "UlyssesLegendTiresPack_cover_1920x1080.png"
    render_cam("CoverCam", (-0.82, 0.90, 0.68), (0.0, 0.0, 0.12), 40.0, 1920, 1080, cov_p)
    cov = Image.open(cov_p).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 126], fill=(232, 122, 36))
    dc.text((70, 44), "ULYSSES LEGEND TIRE PACK", fill=(242, 244, 247), font=load_font(42, style="bold"))
    dc.text((72, 96), "LEGEND KNOBBY (DIRT)  ·  LEGEND STREET / KLYTE   |   20x2.40\"  ·  MG_TIRE TESSELLATED", fill=(192, 198, 210), font=load_font(20, style="bold"))
    cov.save(cov_p)

    # Clean temp displacement images before saving blend master
    for tf in OUT_DIR.glob("_tmp_disp_*.png"):
        tf.unlink(missing_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "aitken_tires_master.blend"))
    print("[AitkenTires] === DONE ===")


if __name__ == "__main__":
    main()
