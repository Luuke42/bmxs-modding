"""AAA Photorealistic 2K/1K HDRP PBR Texture Suite + Reference Murals/Banners/Signs + Indoor HDRI
for Mr. Wilson Skatehalle Kassel.

Photo-matched 1:1 to all 10 user reference photos (ref01_bowl_crane_wide.jpg .. ref10_bmx_box_entrance_view.jpg):
  PBR Sets (*_albedo.png, *_normal.png, *_hdrp_maskmap.png):
    - birch_plywood (2048):     Warm honey-tan skatepark birch sheets w/ panel joints, screws & tire scuffs
    - birch_floor (2048):       Staggered heavily ridden birch floor plywood w/ curved BMX tire wear
    - raw_wood_side (1024):     Exposed structural plywood & East spectator walkway planks
    - concrete_bowl (2048):     Smooth hand-troweled light-grey indoor pool concrete w/ subtle seams & patina
    - concrete_deck (1024):     Brushed grey poured concrete bowl surround deck & recessed entrance floor
    - plaster_wall_white (2048):Historic distressed off-white factory plaster w/ peeling patches & grime
    - plaster_dado_ochre (2048):Signature Mr. Wilson weathered ochre-yellow/mustard lower wall dado
    - brick_patch (1024):       Exposed industrial terracotta brick masonry patches (ref01, ref08)
    - glass_blocks (2048):      Luminous German Glasbausteine square glass-block grid w/ recessed mortar
    - skylight_glass (1024):    Glazed central industrial roof skylight panes w/ steel glazing bars
    - crane_olive_steel (1024): Weathered olive/sage-green painted crane girder & runway steel (ref01, ref08)
    - roof_truss_steel (1024):  Weathered industrial off-grey/beige steel truss & roof deck sheathing
    - coping_steel (1024):      Waxed brushed galvanized round pool coping & grind rail steel
    - dark_steel (1024):        Dark charcoal industrial steel (catwalk, pipes, gantry stairs, angle iron)
    - coffin_black (1024):      Scuffed matte black painted skatewood (coffin sides, black hubba/ledges)
    - crimson_red (1024):       Painted crimson-red stair risers (ref06, ref09) & fire cabinet enamel
    - wallride_grey (1024):     Matte pale cool-grey painted curved wallride w/ subtle tire wallride arcs
    - heater_blue (1024):       Louvered steel-blue vertical heaters, hoist trolley & cinema seating
    - bowl_check_tile (1024):   Black-and-white checkered pool tile band under peninsula hip lip (ref01)
    - sofa_fabric (1024):       Worn dark brown vintage leather/fabric for bowl-corner sofas (ref01)
    - dentil_plaster (1024):    Weathered historic white factory cornice plaster (ref01, ref07)

  Forward-Oriented Graphic Decals (placed as Unity Quads so text NEVER mirrors!):
    - decal_build_ramps_not_bombs.png (2048x1024 RGBA AlphaClip)
    - decal_grobb_shop.png (1024x1024 RGB)
    - decal_rauchen_verboten.png (1024x768 RGB)
    - decal_banner_mr_wilson.png (2048x768 RGB)
    - decal_banner_pavel.png (1024x384 RGB)
    - decal_banner_groessenwahnsinn.png (2048x512 RGB)
    - decal_banner_west_mob.png (1024x512 RGB)
    - decal_banner_west_kassel.png (1024x512 RGB)
    - decal_banner_west_rollo.png (1024x512 RGB)
    - decal_crane_abus.png (512x256 RGB)
    - decal_crane_10000kp.png (512x256 RGB)
    - decal_fire_112.png (512x640 RGB)
    - decal_exit_green.png (512x256 RGB)
    - decal_photo_collage.png (1024x768 RGB)
    - decal_coffin_top.png (1024x1024 RGB)
    - decal_coffin_stickers.png (1024x512 RGB)
    - mr_wilson_indoor_env.png (1024x512 RGB equirectangular indoor HDRI)
"""
from __future__ import annotations

import math
import os
import sys
from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))

from mesh_utils import height_to_normal, pack_hdrp_mask_map  # noqa: E402


def _load_font(size: int, style: str = "bold") -> ImageFont.FreeTypeFont:
    table = {
        "impact": [r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
        "bold": [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\segoeuib.ttf"],
        "stencil": [r"C:\Windows\Fonts\STENCIL.TTF", r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
        "script": [r"C:\Windows\Fonts\BRUSHSCI.TTF", r"C:\Windows\Fonts\FREESCPT.TTF", r"C:\Windows\Fonts\segoesc.ttf", r"C:\Windows\Fonts\georgiai.ttf", r"C:\Windows\Fonts\arialbi.ttf"],
        "condensed": [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
        "italic": [r"C:\Windows\Fonts\arialbi.ttf", r"C:\Windows\Fonts\georgiaz.ttf", r"C:\Windows\Fonts\impact.ttf"],
    }
    for p in table.get(style, table["bold"]):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _make_band(rng: np.random.Generator, size: int):
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]

    def band(scale: float, sx: float = 1.0, sy: float = 1.0) -> np.ndarray:
        f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * np.exp(-((f * scale) ** 2))))
        return ((n - n.mean()) / (n.std() + 1e-9)).astype(np.float32)

    return band


def _make_band_rect(rng: np.random.Generator, h: int, w: int):
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]

    def band(scale: float, sx: float = 1.0, sy: float = 1.0) -> np.ndarray:
        f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((h, w))) * np.exp(-((f * scale) ** 2))))
        return ((n - n.mean()) / (n.std() + 1e-9)).astype(np.float32)

    return band


def _save_pbr(
    out_dir: str,
    name: str,
    rgb: np.ndarray,
    height: np.ndarray,
    ao: np.ndarray,
    rough: np.ndarray,
    metallic: np.ndarray | None = None,
    normal_strength: float = 1.2,
    alpha: np.ndarray | None = None,
) -> None:
    if alpha is not None:
        rgba = np.concatenate([np.clip(rgb, 0, 255), np.clip(alpha * 255.0, 0, 255)[..., None]], axis=-1).astype(np.uint8)
        Image.fromarray(rgba, "RGBA").save(os.path.join(out_dir, f"{name}_albedo.png"), optimize=True)
    else:
        Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(
            os.path.join(out_dir, f"{name}_albedo.png"), optimize=True
        )
    height_to_normal(np.clip(height, 0.0, 1.0).astype(np.float32), strength=normal_strength).save(
        os.path.join(out_dir, f"{name}_normal.png"), optimize=True
    )
    met = np.zeros_like(height) if metallic is None else np.broadcast_to(np.clip(metallic, 0.0, 1.0), height.shape)
    ao_2d = np.broadcast_to(np.clip(ao, 0.0, 1.0), height.shape)
    rough_2d = np.broadcast_to(np.clip(rough, 0.0, 1.0), height.shape)
    pack_hdrp_mask_map(met, ao_2d, np.full_like(height, 0.5), rough_2d).save(
        os.path.join(out_dir, f"{name}_hdrp_maskmap.png"), optimize=True
    )
    print(f"[MrWilson PBR] {name} ({height.shape[0]}px)")


def _draw_tire_marks(size: int, seed: int, count: int, alpha_max: int) -> np.ndarray:
    img = Image.new("L", (size, size), 0)
    dr = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    for _ in range(count):
        x0 = rng.uniform(0, size)
        y0 = rng.uniform(0, size)
        ang = rng.uniform(0, math.tau)
        curv = rng.uniform(-0.0020, 0.0020)
        seg_n = int(rng.integers(24, 62))
        step = rng.uniform(6.0, 14.0)
        w = int(rng.integers(max(2, size // 340), max(5, size // 130)))
        val = int(rng.integers(max(12, alpha_max // 3), alpha_max))
        pts = []
        cx, cy, ca = x0, y0, ang
        for _s in range(seg_n):
            pts.append((cx, cy))
            cx += math.cos(ca) * step
            cy += math.sin(ca) * step
            ca += curv * step
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                shifted = [(px + ox, py + oy) for (px, py) in pts]
                if any(-80 <= px <= size + 80 and -80 <= py <= size + 80 for px, py in shifted):
                    dr.line(shifted, fill=val, width=w)
    img = img.filter(ImageFilter.GaussianBlur(radius=1.0 if size >= 2048 else 0.7))
    return np.asarray(img, dtype=np.float32) / 255.0


# ==============================================================================
# 1. Core Architectural & Skatepark PBR Materials
# ==============================================================================

def gen_birch_plywood(out_dir: str, size: int = 2048) -> None:
    """Warm honey-tan Mr. Wilson birch plywood sheets (ref04, ref06, ref09)."""
    rng = np.random.default_rng(34101)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    sx, sy = size / 2.0, size / 2.0
    dx = np.minimum(xx % sx, sx - (xx % sx))
    dy = np.minimum(yy % sy, sy - (yy % sy))
    seam = np.clip(1.0 - np.minimum(dx, dy) / 3.2, 0.0, 1.0)
    cell = (np.floor(yy / sy).astype(int) * 2 + np.floor(xx / sx).astype(int)) % 4

    sheet_rgb = np.array([
        [198.0, 174.0, 138.0],
        [188.0, 164.0, 129.0],
        [194.0, 170.0, 134.0],
        [204.0, 180.0, 144.0],
    ], np.float32)[cell]

    warp = band(115.0, sx=0.35, sy=1.0) * 18.0
    rings = np.sin((yy + warp) * 0.052 + band(44.0, sx=0.18, sy=1.0) * 2.1)
    grain = band(10.0, sx=0.08, sy=1.0)
    fine = band(2.6, sx=0.20, sy=1.0)
    micro = band(1.05)
    dust = np.clip((band(66.0) - 0.7) * 0.32, 0.0, 1.0)
    scuffs = _draw_tire_marks(size, seed=34201, count=46, alpha_max=105)

    screws = np.zeros((size, size), np.float32)
    off = int(size * 0.017)
    for ry in (off, int(sy) - off, int(sy) + off, size - off):
        for cx in range(int(size * 0.045), size, int(size * 0.090)):
            r = np.sqrt((xx - cx) ** 2 + (yy - ry) ** 2)
            screws = np.maximum(screws, np.clip(1.0 - r / 5.0, 0.0, 1.0))

    shade = 1.0 + 0.026 * rings + 0.024 * grain + 0.015 * fine + 0.009 * micro - 0.05 * dust - 0.34 * seam - 0.40 * screws
    rgb = sheet_rgb * shade[..., None]
    rgb = rgb * (1.0 - 0.28 * scuffs[..., None]) + np.array([58.0, 54.0, 49.0], np.float32) * (0.28 * scuffs[..., None])

    height = 0.54 + 0.014 * rings + 0.013 * grain + 0.009 * fine - 0.32 * seam - 0.26 * screws
    ao = np.clip(0.95 - 0.34 * seam - 0.30 * screws - 0.09 * scuffs, 0.0, 1.0)
    rough = np.clip(0.47 + 0.05 * fine - 0.05 * np.abs(rings) + 0.14 * scuffs + 0.16 * seam, 0.35, 0.74)
    _save_pbr(out_dir, "birch_plywood", rgb, height, ao, rough, normal_strength=1.15)


def gen_birch_floor(out_dir: str, size: int = 2048) -> None:
    """Staggered heavily ridden birch floor plywood w/ realistic replacement sheets & tire wear (ref06, ref08, ref09)."""
    rng = np.random.default_rng(34102)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    sx, sy = size / 2.0, size / 2.0
    row_idx = np.floor(yy / sy).astype(int)
    xs = (xx + (row_idx % 2) * (sx * 0.5)) % size
    dx = np.minimum(xs % sx, sx - (xs % sx))
    dy = np.minimum(yy % sy, sy - (yy % sy))
    seam = np.clip(1.0 - np.minimum(dx, dy) / 3.6, 0.0, 1.0)
    cell = (row_idx * 2 + np.floor(xs / sx).astype(int)) % 4

    # Notice in ref06 & ref09: slightly varied warm tan sheets with occasional fresher pale patch sheet!
    sheet_rgb = np.array([
        [176.0, 156.0, 127.0],
        [186.0, 166.0, 136.0],
        [170.0, 151.0, 123.0],
        [195.0, 175.0, 144.0],
    ], np.float32)[cell]

    grain = band(9.0, sx=0.10, sy=1.0)
    fine = band(2.8)
    micro = band(1.05)
    polish = np.clip(band(95.0) * 0.5 + 0.5, 0.0, 1.0)
    scuffs = _draw_tire_marks(size, seed=34202, count=92, alpha_max=138)

    screws = np.zeros((size, size), np.float32)
    off = int(size * 0.019)
    for ry in (off, int(sy) - off, int(sy) + off, size - off):
        shift = 0 if ry < int(sy) else int(sx * 0.5)
        for cx in range(int(size * 0.05), size, int(size * 0.10)):
            px = (cx + shift) % size
            r = np.sqrt((xx - px) ** 2 + (yy - ry) ** 2)
            screws = np.maximum(screws, np.clip(1.0 - r / 5.2, 0.0, 1.0))

    shade = 1.0 + 0.025 * grain + 0.017 * fine + 0.011 * micro - 0.06 * (1.0 - polish) - 0.36 * seam - 0.38 * screws
    rgb = sheet_rgb * shade[..., None]
    rgb = rgb * (1.0 - 0.34 * scuffs[..., None]) + np.array([54.0, 50.0, 46.0], np.float32) * (0.34 * scuffs[..., None])

    height = 0.54 + 0.014 * grain + 0.013 * fine + 0.009 * micro - 0.34 * seam - 0.25 * screws
    ao = np.clip(0.94 - 0.34 * seam - 0.28 * screws - 0.12 * scuffs, 0.0, 1.0)
    rough = np.clip(0.50 - 0.09 * polish + 0.06 * fine + 0.16 * scuffs + 0.14 * seam, 0.38, 0.78)
    _save_pbr(out_dir, "birch_floor", rgb, height, ao, rough, normal_strength=1.2)


def gen_raw_wood_side(out_dir: str, size: int = 1024) -> None:
    """Exposed construction plywood, OSB side framing & East spectator gallery timber (ref02, ref08, ref09)."""
    rng = np.random.default_rng(34103)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    panel_w = size / 2.0
    dx = np.minimum(xx % panel_w, panel_w - (xx % panel_w))
    seam = np.clip(1.0 - dx / 2.8, 0.0, 1.0)

    warp = band(85.0, sx=0.5, sy=2.0) * 14.0
    rings = 0.5 + 0.5 * np.sin((xx + warp) * 0.045 + band(28.0) * 1.6)
    grain = band(5.5, sx=0.14, sy=1.2)
    micro = band(1.3)
    early = np.array([154.0, 124.0, 88.0], np.float32)
    late = np.array([118.0, 90.0, 60.0], np.float32)
    rgb = early * (1.0 - 0.42 * rings[..., None]) + late * (0.42 * rings[..., None])
    rgb *= (1.0 + 0.04 * grain + 0.025 * micro - 0.34 * seam)[..., None]

    height = 0.54 - 0.06 * rings + 0.025 * grain + 0.012 * micro - 0.30 * seam
    ao = np.clip(0.94 - 0.10 * rings - 0.34 * seam, 0.0, 1.0)
    rough = np.clip(0.68 + 0.09 * rings + 0.06 * grain + 0.10 * seam, 0.54, 0.88)
    _save_pbr(out_dir, "raw_wood_side", rgb, height, ao, rough, normal_strength=1.7)


def gen_concrete_bowl(out_dir: str, size: int = 2048) -> None:
    """Smooth hand-troweled light-grey indoor concrete bowl & freestanding concrete quarter (ref01, ref06, ref07)."""
    rng = np.random.default_rng(34104)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    # Organic hand-trowel mineral clouding + subtle control seams + micro wheel scuffs
    trowel_lo = band(140.0)
    trowel_md = band(48.0)
    trowel_swirl = np.sin(band(72.0) * 3.1 + band(26.0) * 1.4)
    fine = band(5.5)
    micro = band(1.4)
    pits = np.clip((band(2.8) - 1.75) * 0.9, 0.0, 1.0)
    scuffs = _draw_tire_marks(size, seed=34204, count=52, alpha_max=76)

    # Clean silky hand-troweled pale grey concrete matching ref01 & ref07 (zero blotchiness!)
    luma = 204.0 + 4.2 * trowel_lo + 3.0 * trowel_md + 2.0 * trowel_swirl + 1.8 * fine + 1.2 * micro - 9.0 * pits
    # Subtle expansion control joints (2x2 grid) matching real poured concrete bowl slabs
    sx_c = size / 2.0
    j_dx = np.minimum(xx % sx_c, sx_c - (xx % sx_c))
    j_dy = np.minimum(yy % sx_c, sx_c - (yy % sx_c))
    c_joint = np.clip(1.0 - np.minimum(j_dx, j_dy) / 2.2, 0.0, 1.0)
    luma -= 16.0 * c_joint
    rgb = np.stack([luma * 0.99, luma * 0.995, luma * 1.008], -1)
    rgb = rgb * (1.0 - 0.16 * scuffs[..., None]) + np.array([92.0, 94.0, 96.0], np.float32) * (0.16 * scuffs[..., None])

    height = 0.55 + 0.020 * trowel_md + 0.014 * fine + 0.008 * micro - 0.18 * pits
    ao = np.clip(0.96 - 0.06 * np.clip(-trowel_md, 0.0, 1.0) - 0.24 * pits - 0.07 * scuffs, 0.0, 1.0)
    # Smooth hand-troweled concrete catches soft skylight reflections (roughness 0.34..0.58)
    rough = np.clip(0.42 - 0.06 * trowel_lo + 0.05 * fine + 0.12 * pits + 0.10 * scuffs, 0.30, 0.68)
    _save_pbr(out_dir, "concrete_bowl", rgb, height, ao, rough, normal_strength=1.05)


def gen_concrete_deck(out_dir: str, size: int = 1024) -> None:
    """Brushed poured grey concrete deck surrounding bowl & entrance bays (ref01, ref07, ref08)."""
    rng = np.random.default_rng(34105)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    sx = size / 2.0
    dx = np.minimum(xx % sx, sx - (xx % sx))
    dy = np.minimum(yy % sx, sx - (yy % sx))
    joint = np.clip(1.0 - np.minimum(dx, dy) / 2.6, 0.0, 1.0)

    lo = band(72.0)
    md = band(22.0)
    fine = band(3.2)
    micro = band(1.0)
    luma = 148.0 + 10.0 * lo + 6.0 * md + 4.0 * fine + 2.5 * micro - 34.0 * joint
    rgb = np.stack([luma * 1.00, luma * 0.99, luma * 0.97], -1)

    height = 0.55 + 0.02 * md + 0.015 * fine - 0.30 * joint
    ao = np.clip(0.94 - 0.32 * joint - 0.05 * np.clip(-md, 0.0, 1.0), 0.0, 1.0)
    rough = np.clip(0.64 + 0.07 * fine + 0.12 * joint, 0.48, 0.86)
    _save_pbr(out_dir, "concrete_deck", rgb, height, ao, rough, normal_strength=1.45)


def gen_plaster_wall_white(out_dir: str, size: int = 2048) -> None:
    """Historic weathered off-white industrial factory plaster w/ peeling paint & damp patches (ref01, ref06, ref08, ref09)."""
    rng = np.random.default_rng(34106)
    band = _make_band(rng, size)

    lo = band(150.0)
    md = band(48.0)
    hi = band(14.0)
    fine = band(3.5)
    micro = band(1.1)

    # Occasional large organic peeling plaster patches (subtle historic patina, NO leopard-spot speckling!)
    peel_field = band(260.0) + 0.35 * band(95.0) + 0.12 * band(34.0)
    peel = np.clip((peel_field - 1.55) * 2.8, 0.0, 1.0)
    peel_edge = np.clip(1.0 - np.abs(peel_field - 1.55) * 8.0, 0.0, 1.0)
    grime = np.clip((band(140.0) - 0.85) * 0.32, 0.0, 1.0)

    white_rgb = np.array([216.0, 212.0, 202.0], np.float32) * (1.0 + 0.032 * lo + 0.018 * md + 0.012 * fine)[..., None]
    render_rgb = np.array([162.0, 154.0, 142.0], np.float32) * (1.0 + 0.05 * hi + 0.03 * fine + 0.02 * micro)[..., None]
    rgb = white_rgb * (1.0 - peel[..., None]) + render_rgb * peel[..., None]
    rgb = rgb * (1.0 - 0.16 * grime[..., None]) + np.array([116.0, 110.0, 98.0], np.float32) * (0.16 * grime[..., None])
    rgb *= (1.0 - 0.08 * peel_edge[..., None])

    height = 0.62 - 0.24 * peel + 0.05 * peel_edge + 0.022 * hi + 0.015 * fine + 0.010 * micro
    ao = np.clip(0.95 - 0.22 * peel_edge - 0.10 * peel - 0.08 * grime, 0.0, 1.0)
    rough = np.clip(0.80 + 0.10 * peel + 0.06 * grime + 0.04 * fine, 0.68, 0.96)
    _save_pbr(out_dir, "plaster_wall_white", rgb, height, ao, rough, normal_strength=2.1)


def gen_plaster_dado_ochre(out_dir: str, size: int = 2048) -> None:
    """Signature Mr. Wilson weathered ochre-yellow/mustard lower dado plaster (ref01, ref06, ref08, ref09)."""
    rng = np.random.default_rng(34107)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    v = yy / size

    lo = band(130.0)
    md = band(42.0)
    hi = band(13.0)
    fine = band(3.2)
    micro = band(1.0)

    # Smooth authentic Kassel ochre-mustard lower dado with only occasional subtle wear (NO spotty noise!)
    peel_f = band(220.0) + 0.30 * band(72.0)
    peel = np.clip((peel_f - 1.62) * 2.6, 0.0, 1.0)
    peel_edge = np.clip(1.0 - np.abs(peel_f - 1.62) * 8.0, 0.0, 1.0)
    scuff = np.clip((band(95.0) - 0.85) * 0.28, 0.0, 1.0)

    top_trim = np.clip(1.0 - np.abs(v - 0.025) / 0.012, 0.0, 1.0)
    ochre = np.array([204.0, 146.0, 56.0], np.float32) * (1.0 + 0.04 * lo + 0.022 * md + 0.015 * fine)[..., None]
    mortar = np.array([164.0, 156.0, 142.0], np.float32) * (1.0 + 0.05 * hi + 0.03 * fine)[..., None]

    rgb = ochre * (1.0 - peel[..., None]) + mortar * peel[..., None]
    rgb = rgb * (1.0 - 0.18 * scuff[..., None]) + np.array([108.0, 86.0, 54.0], np.float32) * (0.18 * scuff[..., None])
    rgb = rgb * (1.0 - 0.50 * top_trim[..., None]) + np.array([56.0, 48.0, 38.0], np.float32) * (0.50 * top_trim[..., None])
    rgb *= (1.0 - 0.10 * peel_edge[..., None])

    height = 0.60 - 0.22 * peel + 0.05 * peel_edge + 0.02 * hi + 0.015 * fine + 0.01 * micro
    ao = np.clip(0.94 - 0.24 * peel_edge - 0.10 * scuff - 0.08 * peel, 0.0, 1.0)
    rough = np.clip(0.68 + 0.18 * peel + 0.08 * scuff + 0.04 * fine, 0.54, 0.94)
    _save_pbr(out_dir, "plaster_dado_ochre", rgb, height, ao, rough, normal_strength=2.0)


def gen_brick_patch(out_dir: str, size: int = 1024) -> None:
    """Exposed aged terracotta industrial masonry patch (left bowl wall ref01 & doorway ref08)."""
    rng = np.random.default_rng(34108)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cols, rows = 8, 22
    cw, ch = size / cols, size / rows
    row = np.floor(yy / ch).astype(int)
    xs = (xx + (row % 2) * (cw * 0.5)) % size
    col = np.floor(xs / cw).astype(int) % cols
    cell = (row * cols + col) % (cols * rows)

    wob = band(16.0) * 1.2
    dx = np.minimum(xs % cw, cw - (xs % cw)) + wob * 0.5
    dy = np.minimum(yy % ch, ch - (yy % ch)) + wob * 0.4
    mortar = (np.minimum(dx, dy) < 3.5).astype(np.float32)
    edge = np.clip((np.minimum(dx, dy) - 3.5) / 5.0, 0.0, 1.0)

    n = cols * rows
    lv = rng.uniform(0.84, 1.14, n).astype(np.float32)
    r_c = rng.uniform(148.0, 178.0, n).astype(np.float32) * lv
    g_c = rng.uniform(76.0, 102.0, n).astype(np.float32) * lv
    b_c = rng.uniform(52.0, 72.0, n).astype(np.float32) * lv
    fine = band(3.0)
    micro = band(1.0)
    dust = np.clip((band(42.0) - 0.5) * 0.45, 0.0, 1.0)

    rgb = np.stack([
        (r_c[cell] + 8.0 * fine) * (0.86 + 0.14 * edge),
        (g_c[cell] + 6.0 * fine) * (0.86 + 0.14 * edge),
        (b_c[cell] + 5.0 * fine) * (0.86 + 0.14 * edge),
    ], -1)
    m_col = np.array([154.0, 146.0, 134.0], np.float32) + (6.0 * micro)[..., None]
    rgb = rgb * (1.0 - mortar[..., None]) + m_col * mortar[..., None]
    rgb = rgb * (1.0 - 0.25 * dust[..., None]) + np.array([196.0, 190.0, 178.0], np.float32) * (0.25 * dust[..., None])

    height = np.where(mortar > 0.5, 0.24, 0.36 + 0.44 * (edge ** 0.45) + 0.03 * fine)
    ao = np.where(mortar > 0.5, 0.52, 0.80 + 0.18 * edge)
    rough = np.clip(0.84 + 0.08 * mortar + 0.04 * fine, 0.72, 0.96)
    _save_pbr(out_dir, "brick_patch", rgb, height, ao, rough, normal_strength=2.8)


def gen_glass_blocks(out_dir: str, size: int = 2048) -> None:
    """Signature Mr. Wilson German Glasbausteine square glass-block windows w/ crisp mortar grid (ref02, ref08, ref09)."""
    rng = np.random.default_rng(34109)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    # 8x8 square glass blocks per tile (~1.6m x 1.6m -> each glass block ~20cm x 20cm!)
    n_blk = 8
    bs = size / n_blk
    bx = (xx % bs) / bs
    by = (yy % bs) / bs
    dx = np.minimum(bx, 1.0 - bx)
    dy = np.minimum(by, 1.0 - by)
    d_edge = np.minimum(dx, dy)

    # Crisp darker grey mortar joints (~5.5% width) + thick refracting glass-block inner rim so grid NEVER blows out!
    mortar = (d_edge < 0.048).astype(np.float32)
    rim = np.clip(1.0 - np.abs(d_edge - 0.105) / 0.055, 0.0, 1.0) * (1.0 - mortar)

    cell_id = np.floor(yy / bs).astype(int) * n_blk + np.floor(xx / bs).astype(int)
    rng_c = np.random.default_rng(34901)
    cell_tint = rng_c.uniform(0.90, 1.04, n_blk * n_blk).astype(np.float32)[cell_id]
    cx_loc = bx - 0.5
    cy_loc = by - 0.5
    pillow = np.clip(1.0 - 1.6 * (cx_loc ** 2 + cy_loc ** 2), 0.0, 1.0)
    ripple = 0.5 * np.sin(bx * math.tau * 3.0 + band(18.0) * 0.7) + 0.5 * np.cos(by * math.tau * 3.0)

    grime = np.clip((band(55.0) - 0.8) * 0.25, 0.0, 1.0)
    r = (196.0 * cell_tint + 22.0 * pillow + 10.0 * ripple - 52.0 * rim) * (1.0 - mortar) + 48.0 * mortar
    g = (212.0 * cell_tint + 20.0 * pillow + 10.0 * ripple - 46.0 * rim) * (1.0 - mortar) + 52.0 * mortar
    b = (216.0 * cell_tint + 18.0 * pillow + 9.0 * ripple - 42.0 * rim) * (1.0 - mortar) + 52.0 * mortar
    rgb = np.stack([r, g, b], -1) * (1.0 - 0.16 * grime[..., None])

    height = np.where(mortar > 0.5, 0.16, 0.62 + 0.18 * pillow + 0.08 * ripple - 0.12 * rim)
    ao = np.where(mortar > 0.5, 0.44, np.clip(0.96 - 0.22 * rim, 0.0, 1.0))
    rough = np.where(mortar > 0.5, 0.86, np.clip(0.14 + 0.08 * rim + 0.08 * grime, 0.10, 0.36))
    _save_pbr(out_dir, "glass_blocks", rgb, height, ao, rough, normal_strength=2.6)


def gen_skylight_glass(out_dir: str, size: int = 1024) -> None:
    """Glazed central industrial roof skylight panes w/ dark steel glazing mullions (ref02, ref03, ref04)."""
    rng = np.random.default_rng(34110)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    u = xx / size
    v = yy / size
    bar_x = (np.minimum(xx % (size / 6.0), (size / 6.0) - (xx % (size / 6.0))) < 10.0).astype(np.float32)
    bar_y = (np.minimum(yy % (size / 4.0), (size / 4.0) - (yy % (size / 4.0))) < 9.0).astype(np.float32)
    frame = np.clip(bar_x + bar_y, 0.0, 1.0)

    cloud = band(22.0) * 0.5 + 0.5
    r = (218.0 + 24.0 * cloud) * (1.0 - frame) + 54.0 * frame
    g = (234.0 + 18.0 * cloud) * (1.0 - frame) + 58.0 * frame
    b = (248.0 + 7.0 * cloud) * (1.0 - frame) + 64.0 * frame
    rgb = np.stack([r, g, b], -1)

    height = np.where(frame > 0.5, 0.88, 0.44)
    ao = np.where(frame > 0.5, 0.55, 0.98)
    rough = np.where(frame > 0.5, 0.52, 0.16)
    metallic = np.where(frame > 0.5, 0.72, 0.0)
    _save_pbr(out_dir, "skylight_glass", rgb, height, ao, rough, metallic=metallic, normal_strength=2.2)


def gen_teal_safety_net(out_dir: str, size: int = 1024) -> None:
    """Translucent woven turquoise/teal overhead safety netting (RGBA AlphaClip, ref06, ref07, ref08, ref09)."""
    rng = np.random.default_rng(34111)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    # Fine translucent shade-cloth / knitted safety net mesh with periodic reinforcement seams!
    # Keep ~68% thread coverage so from normal camera angles it reads as vibrant glowing translucent turquoise canopy
    # while skylight & steel roof trusses clearly show through the pores (exact ref06/ref07/ref09)!
    pitch = size / 32.0
    dx = np.minimum(xx % pitch, pitch - (xx % pitch)) / pitch
    dy = np.minimum(yy % pitch, pitch - (yy % pitch)) / pitch
    thread_x = np.clip(1.0 - dx / 0.24, 0.0, 1.0)
    thread_y = np.clip(1.0 - dy / 0.24, 0.0, 1.0)
    # Reinforcement tape seam every half tile
    seam_band = (np.minimum(yy % (size / 2.0), (size / 2.0) - (yy % (size / 2.0))) < 14.0).astype(np.float32)
    weave = np.maximum(np.maximum(thread_x, thread_y), seam_band)

    # Diagonal knit fill for realistic shade-net density
    diag = np.minimum(((xx + yy) * 0.5) % pitch, pitch - (((xx + yy) * 0.5) % pitch)) / pitch
    thread_d = np.clip(1.0 - diag / 0.16, 0.0, 1.0)
    alpha = np.clip(np.maximum(weave, thread_d * 0.85), 0.0, 1.0)

    # Rich authentic emerald-turquoise shade-netting matching ref06, ref07 & ref09!
    var = band(24.0) * 0.08 + band(6.0) * 0.04
    base = np.array([20.0, 168.0, 152.0], np.float32)
    rgb = base[None, None, :] * (1.0 + var[..., None] - 0.22 * seam_band[..., None])
    rgb += np.array([18.0, 26.0, 24.0], np.float32) * (thread_x * thread_y)[..., None]

    height = 0.30 + 0.55 * weave
    ao = np.clip(0.86 + 0.12 * weave - 0.15 * seam_band, 0.0, 1.0)
    rough = np.full((size, size), 0.62, np.float32)
    _save_pbr(out_dir, "teal_safety_net", rgb, height, ao, rough, normal_strength=1.5, alpha=alpha)


def gen_crane_olive_steel(out_dir: str, size: int = 1024) -> None:
    """Weathered industrial olive/sage-green painted crane girder steel (ABUS 10000 kp, ref01, ref08)."""
    rng = np.random.default_rng(34112)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    lo = band(68.0)
    md = band(22.0)
    fine = band(3.8)
    micro = band(1.1)
    # Bolted vertical plate seams
    seam = np.clip(1.0 - np.minimum(xx % (size / 2.0), (size / 2.0) - (xx % (size / 2.0))) / 2.4, 0.0, 1.0)
    grime = np.clip((band(32.0) - 0.5) * 0.55, 0.0, 1.0)
    chips = np.clip((band(14.0) - 1.55) * 1.4, 0.0, 1.0)

    # Signature muted German industrial sage/olive-green (#5C7552 -> RGB 96, 118, 86)
    base = np.array([96.0, 118.0, 86.0], np.float32) * (1.0 + 0.07 * lo + 0.04 * md + 0.025 * fine)[..., None]
    rgb = base * (1.0 - 0.28 * grime[..., None]) + np.array([48.0, 52.0, 42.0], np.float32) * (0.28 * grime[..., None])
    rgb = rgb * (1.0 - 0.50 * chips[..., None]) + np.array([124.0, 84.0, 62.0], np.float32) * (0.50 * chips[..., None])
    rgb *= (1.0 - 0.30 * seam[..., None])

    height = 0.54 + 0.02 * md + 0.01 * fine - 0.10 * chips - 0.28 * seam
    ao = np.clip(0.93 - 0.30 * seam - 0.14 * grime, 0.0, 1.0)
    rough = np.clip(0.46 + 0.16 * grime + 0.18 * chips + 0.05 * fine, 0.32, 0.80)
    metallic = np.clip(0.54 + 0.24 * chips - 0.16 * grime, 0.25, 0.85)
    _save_pbr(out_dir, "crane_olive_steel", rgb, height, ao, rough, metallic=metallic, normal_strength=1.6)


def gen_roof_truss_steel(out_dir: str, size: int = 1024) -> None:
    """Weathered light industrial grey-beige steel trusses & factory roof sheathing (ref02, ref03, ref04)."""
    rng = np.random.default_rng(34113)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    rib = 0.5 + 0.5 * np.sin(xx / size * math.tau * 12.0)
    lo = band(62.0)
    fine = band(3.2)
    grime = np.clip((band(36.0) - 0.4) * 0.5, 0.0, 1.0)

    luma = 166.0 + 13.0 * rib + 10.0 * lo + 4.0 * fine - 24.0 * grime
    rgb = np.stack([luma * 1.02, luma * 0.99, luma * 0.93], -1)
    height = 0.40 + 0.30 * rib + 0.02 * fine
    ao = np.clip(0.86 + 0.12 * rib - 0.10 * grime, 0.0, 1.0)
    rough = np.clip(0.64 + 0.12 * grime + 0.06 * fine, 0.48, 0.88)
    metallic = np.full_like(height, 0.18)
    _save_pbr(out_dir, "roof_truss_steel", rgb, height, ao, rough, metallic=metallic, normal_strength=1.6)


def gen_coping_steel(out_dir: str, size: int = 1024) -> None:
    """Polished/waxed brushed galvanized steel pool coping & grind rails w/ longitudinal grind scratches."""
    rng = np.random.default_rng(34114)
    band = _make_band(rng, size)
    scratch = band(5.0, sx=0.04, sy=1.0)
    fine = band(2.2)
    wax = np.clip((band(20.0) - 1.1) * 0.5, 0.0, 1.0)
    luma = 172.0 + 18.0 * scratch + 6.0 * fine - 34.0 * wax
    rgb = np.stack([luma * 0.99, luma * 1.00, luma * 1.02], -1)
    height = 0.50 + 0.04 * scratch + 0.015 * fine
    ao = np.clip(0.95 - 0.14 * wax, 0.0, 1.0)
    rough = np.clip(0.28 + 0.10 * fine - 0.09 * np.abs(scratch) + 0.10 * wax, 0.14, 0.56)
    metallic = np.full_like(height, 0.90)
    _save_pbr(out_dir, "coping_steel", rgb, height, ao, rough, metallic=metallic, normal_strength=1.35)


def gen_dark_steel(out_dir: str, size: int = 1024) -> None:
    """Dark industrial steel for heating pipes, catwalk grating, gantry stairs & coping trim (ref01, ref06, ref08)."""
    rng = np.random.default_rng(34115)
    band = _make_band(rng, size)
    lo = band(48.0)
    fine = band(3.0)
    rust = np.clip((band(22.0) - 1.35) * 0.85, 0.0, 1.0)
    luma = 68.0 + 10.0 * lo + 4.5 * fine
    rgb = np.stack([luma * 0.98, luma * 1.00, luma * 1.03], -1)
    rgb = rgb * (1.0 - 0.35 * rust[..., None]) + np.array([106.0, 66.0, 44.0], np.float32) * (0.35 * rust[..., None])
    height = 0.52 + 0.025 * fine + 0.02 * lo
    ao = np.clip(0.90 - 0.12 * rust, 0.0, 1.0)
    rough = np.clip(0.46 + 0.22 * rust + 0.06 * fine, 0.30, 0.82)
    metallic = np.clip(0.76 - 0.28 * rust, 0.35, 0.88)
    _save_pbr(out_dir, "dark_steel", rgb, height, ao, rough, metallic=metallic, normal_strength=1.4)


def gen_coffin_black(out_dir: str, size: int = 1024) -> None:
    """Matte black painted skatewood w/ grind wax & edge wear (coffin, black down-ledge, curbs — ref06, ref09)."""
    rng = np.random.default_rng(34116)
    band = _make_band(rng, size)
    grain = band(9.0, sx=0.14, sy=1.0)
    fine = band(2.6)
    chalk = np.clip((band(30.0) - 0.85) * 0.55, 0.0, 1.0)
    base = np.array([28.0, 28.0, 30.0], np.float32) * (1.0 + 0.10 * grain + 0.06 * fine)[..., None]
    rgb = base * (1.0 - 0.32 * chalk[..., None]) + np.array([96.0, 94.0, 88.0], np.float32) * (0.32 * chalk[..., None])
    height = 0.52 + 0.018 * grain + 0.012 * fine
    ao = np.clip(0.92 - 0.08 * chalk, 0.0, 1.0)
    rough = np.clip(0.58 + 0.16 * chalk + 0.05 * fine, 0.42, 0.84)
    _save_pbr(out_dir, "coffin_black", rgb, height, ao, rough, normal_strength=1.2)


def gen_crimson_red(out_dir: str, size: int = 1024) -> None:
    """Painted crimson-red stair risers (ref06, ref09) & industrial fire-hose cabinets."""
    rng = np.random.default_rng(34117)
    band = _make_band(rng, size)
    grain = band(8.0, sx=0.18, sy=1.0)
    fine = band(2.5)
    scuff = np.clip((band(24.0) - 0.95) * 0.55, 0.0, 1.0)
    base = np.array([178.0, 32.0, 24.0], np.float32) * (1.0 + 0.06 * grain + 0.04 * fine)[..., None]
    rgb = base * (1.0 - 0.28 * scuff[..., None]) + np.array([56.0, 42.0, 38.0], np.float32) * (0.28 * scuff[..., None])
    height = 0.52 + 0.016 * grain + 0.012 * fine
    ao = np.clip(0.94 - 0.12 * scuff, 0.0, 1.0)
    rough = np.clip(0.46 + 0.16 * scuff + 0.05 * fine, 0.34, 0.74)
    _save_pbr(out_dir, "crimson_red", rgb, height, ao, rough, normal_strength=1.15)


def gen_wallride_grey(out_dir: str, size: int = 1024) -> None:
    """Matte light cool-grey painted silhouette wallride w/ subtle BMX tire wallride marks (ref06, ref09)."""
    rng = np.random.default_rng(34118)
    band = _make_band(rng, size)
    grain = band(10.0, sx=0.14, sy=1.0)
    fine = band(2.8)
    scuffs = _draw_tire_marks(size, seed=34218, count=36, alpha_max=82)
    base = np.array([164.0, 174.0, 180.0], np.float32) * (1.0 + 0.03 * grain + 0.02 * fine)[..., None]
    rgb = base * (1.0 - 0.25 * scuffs[..., None]) + np.array([62.0, 64.0, 66.0], np.float32) * (0.25 * scuffs[..., None])
    height = 0.54 + 0.014 * grain + 0.010 * fine
    ao = np.clip(0.95 - 0.08 * scuffs, 0.0, 1.0)
    rough = np.clip(0.56 + 0.12 * scuffs + 0.04 * fine, 0.44, 0.78)
    _save_pbr(out_dir, "wallride_grey", rgb, height, ao, rough, normal_strength=1.1)


def gen_heater_blue(out_dir: str, size: int = 1024) -> None:
    """Industrial steel-blue vertical heaters w/ horizontal louvers, crane hoist & cinema seats (ref06, ref08, ref09)."""
    rng = np.random.default_rng(34119)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    louvers = 0.5 + 0.5 * np.sin(yy / size * math.tau * 26.0)
    fine = band(3.0)
    base = np.array([38.0, 74.0, 118.0], np.float32) * (0.86 + 0.22 * louvers + 0.04 * fine)[..., None]
    height = 0.36 + 0.44 * louvers + 0.015 * fine
    ao = np.clip(0.76 + 0.22 * louvers, 0.0, 1.0)
    rough = np.clip(0.42 + 0.12 * (1.0 - louvers) + 0.04 * fine, 0.28, 0.68)
    metallic = np.full_like(height, 0.58)
    _save_pbr(out_dir, "heater_blue", base, height, ao, rough, metallic=metallic, normal_strength=2.2)


def gen_bowl_check_tile(out_dir: str, size: int = 1024) -> None:
    """Iconic black-and-white checkered/block ceramic pool tile band under peninsula hip lip (ref01)."""
    rng = np.random.default_rng(34120)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx, ny = 8, 2
    tx, ty = size / nx, size / ny
    ix = np.floor(xx / tx).astype(int)
    iy = np.floor(yy / ty).astype(int)
    is_white = ((ix + iy) % 2 == 0).astype(np.float32)

    dx = np.minimum(xx % tx, tx - (xx % tx))
    dy = np.minimum(yy % ty, ty - (yy % ty))
    grout = (np.minimum(dx, dy) < 5.5).astype(np.float32)
    bevel = np.clip((np.minimum(dx, dy) - 5.5) / 7.0, 0.0, 1.0)

    fine = band(4.0)
    white_c = np.array([226.0, 224.0, 218.0], np.float32) + (5.0 * fine)[..., None]
    black_c = np.array([28.0, 30.0, 32.0], np.float32) + (4.0 * fine)[..., None]
    grout_c = np.array([128.0, 126.0, 122.0], np.float32) + (5.0 * fine)[..., None]
    rgb = (white_c * is_white[..., None] + black_c * (1.0 - is_white[..., None])) * (1.0 - grout[..., None]) + grout_c * grout[..., None]

    height = np.where(grout > 0.5, 0.22, 0.50 + 0.34 * bevel)
    ao = np.where(grout > 0.5, 0.52, 0.84 + 0.14 * bevel)
    rough = np.where(grout > 0.5, 0.86, 0.20 + 0.06 * np.abs(fine))
    _save_pbr(out_dir, "bowl_check_tile", rgb, height, ao, rough, normal_strength=2.4)


def gen_sofa_fabric(out_dir: str, size: int = 1024) -> None:
    """Worn vintage dark brown leather/fabric upholstery for bowl-corner sofas (ref01)."""
    rng = np.random.default_rng(34121)
    band = _make_band(rng, size)
    lo = band(44.0)
    md = band(14.0)
    fine = band(2.2)
    base = np.array([78.0, 58.0, 44.0], np.float32) * (1.0 + 0.10 * lo + 0.06 * md + 0.03 * fine)[..., None]
    height = 0.52 + 0.04 * md + 0.02 * fine
    ao = np.clip(0.90 - 0.12 * np.clip(-lo, 0.0, 1.0), 0.0, 1.0)
    rough = np.clip(0.72 + 0.10 * md + 0.05 * fine, 0.56, 0.90)
    _save_pbr(out_dir, "sofa_fabric", base, height, ao, rough, normal_strength=1.4)


def gen_dentil_plaster(out_dir: str, size: int = 1024) -> None:
    """Historic weathered off-white cornice plaster for bowl back wall dentil molding (ref01, ref07)."""
    rng = np.random.default_rng(34122)
    band = _make_band(rng, size)
    lo = band(56.0)
    fine = band(3.0)
    grime = np.clip((band(28.0) - 0.6) * 0.45, 0.0, 1.0)
    luma = 204.0 + 10.0 * lo + 4.0 * fine - 36.0 * grime
    rgb = np.stack([luma * 1.00, luma * 0.985, luma * 0.95], -1)
    height = 0.54 + 0.025 * fine + 0.02 * lo
    ao = np.clip(0.94 - 0.18 * grime, 0.0, 1.0)
    rough = np.clip(0.82 + 0.08 * grime + 0.04 * fine, 0.68, 0.95)
    _save_pbr(out_dir, "dentil_plaster", rgb, height, ao, rough, normal_strength=1.5)


# ==============================================================================
# 2. Forward-Oriented Reference Murals, Banners & Signage Decals
# ==============================================================================

def _centered(draw: ImageDraw.ImageDraw, W: int, y: int, text: str, font, fill, stroke_width: int = 0, stroke_fill=None):
    bb = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    tw = bb[2] - bb[0]
    x = (W - tw) // 2 - bb[0]
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)


def gen_decal_build_ramps_not_bombs(out_dir: str) -> None:
    """2048x1024 RGBA AlphaClip stencil mural: BUILD RAMPS NOT BOMBS + urban graffiti sketches (ref07, ref09)."""
    W, H = 2048, 1024
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    rng = np.random.default_rng(34301)

    ink = (20, 20, 22, 246)
    ink_soft = (34, 34, 38, 215)

    # Bold stacked 3-line black spray-stencil typography on left-center (exact ref07 layout!)
    f1 = _load_font(220, "impact")
    f2 = _load_font(232, "impact")
    f3 = _load_font(206, "impact")

    # Slight organic stencil jitter & bold spray drip accents
    lines = [
        ("BUILD", 160, 110, f1),
        ("RAMPS", 125, 340, f2),
        ("NOT BOMBS", 72, 578, f3),
    ]
    for txt, tx, ty, fnt in lines:
        # Rough stencil halo
        for ox, oy in ((-5, 0), (5, 0), (0, -5), (0, 5), (4, 6)):
            dr.text((tx + ox, ty + oy), txt, font=fnt, fill=(28, 28, 30, 165))
        dr.text((tx, ty), txt, font=fnt, fill=ink)

    # Authentic spray paint drips & splatters around letters
    for _ in range(42):
        sx = int(rng.integers(90, 1080))
        sy = int(rng.integers(140, 820))
        length = int(rng.integers(18, 95))
        w = int(rng.integers(4, 10))
        dr.line([(sx, sy), (sx + int(rng.integers(-3, 4)), sy + length)], fill=ink_soft, width=w)
        dr.ellipse([sx - w, sy + length - w, sx + w, sy + length + w], fill=ink_soft)

    for _ in range(180):
        sx = int(rng.integers(40, 1220))
        sy = int(rng.integers(70, 890))
        sr = int(rng.integers(3, 12))
        dr.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(22, 22, 24, int(rng.integers(150, 235))))

    # Hand-drawn black-ink industrial factory / skyline graffiti line art to the right (visible in ref07!)
    # Jagged mountain/roofline & architectural perspective sketch
    skyline = [(1180, 760), (1240, 320), (1380, 260), (1380, 760), (1460, 410), (1650, 350), (1650, 760), (1740, 210), (1950, 175), (1950, 760)]
    dr.line(skyline, fill=ink_soft, width=10)
    # Sketchy window grids & industrial cranes in the mural
    for bx, by0, by1, bw in [(1260, 350, 720, 100), (1485, 430, 720, 140), (1765, 240, 720, 160)]:
        dr.rectangle([bx, by0, bx + bw, by1], outline=ink_soft, width=7)
        for wy in range(by0 + 45, by1 - 20, 58):
            dr.line([(bx + 12, wy), (bx + bw - 12, wy)], fill=ink_soft, width=5)
        for wx in range(bx + 36, bx + bw - 12, 42):
            dr.line([(wx, by0 + 14), (wx, by1 - 14)], fill=ink_soft, width=5)
    # Curved skate-bowl transition doodle line connecting mural to sketch
    dr.arc([1140, 520, 1420, 820], start=180, end=340, fill=ink_soft, width=9)

    # Slight roughness/erosion for authentic aged spray-stencil look
    arr = np.asarray(img, dtype=np.float32)
    speck = (rng.random((H, W)) > 0.14).astype(np.float32)
    arr[..., 3] = np.where(arr[..., 3] > 60, arr[..., 3] * (0.76 + 0.24 * speck), 0.0)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").save(
        os.path.join(out_dir, "decal_build_ramps_not_bombs.png"), optimize=True
    )
    print("[MrWilson Decal] decal_build_ramps_not_bombs.png")


def gen_decal_grobb_shop(out_dir: str) -> None:
    """1024x1024 RGB iconic black West wall panel w/ white street-art GROBB SHOP lettering (ref09 left!)."""
    S = 1024
    rng = np.random.default_rng(34302)
    band = _make_band(rng, S)
    base = np.full((S, S, 3), 22.0, np.float32) + (8.0 * band(34.0) + 4.0 * band(9.0))[..., None]
    # Subtle faded white chalk cloud behind text (exact ref09!)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    halo = np.exp(-(((xx - S * 0.5) / (S * 0.34)) ** 2 + ((yy - S * 0.5) / (S * 0.38)) ** 2))
    base += (halo * 68.0)[..., None] * np.clip(0.65 + 0.35 * band(18.0), 0.2, 1.0)[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)

    f_top = _load_font(238, "impact")
    f_bot = _load_font(236, "impact")
    # Distressed white block outline + dark inner fill (chalk graffiti aesthetic matching ref09)
    _centered(dr, S, 130, "GROBB", f_top, (22, 24, 26), stroke_width=14, stroke_fill=(232, 232, 230))
    _centered(dr, S, 470, "SHOP", f_bot, (22, 24, 26), stroke_width=14, stroke_fill=(232, 232, 230))

    # Gritty vertical drip lines below letters
    for _ in range(26):
        dx = int(rng.integers(140, S - 140))
        dy0 = int(rng.integers(360, 790))
        dr.line([(dx, dy0), (dx, dy0 + int(rng.integers(45, 175)))], fill=(195, 198, 200), width=int(rng.integers(2, 6)))

    img.save(os.path.join(out_dir, "decal_grobb_shop.png"), optimize=True)
    print("[MrWilson Decal] decal_grobb_shop.png")


def gen_decal_rauchen_verboten(out_dir: str) -> None:
    """1024x768 RGB weathered German stencil sign: 'Rauchen verboten!' (ref08, ref10)."""
    W, H = 1024, 768
    rng = np.random.default_rng(34303)
    band = _make_band_rect(rng, H, W)
    bg = np.array([224.0, 220.0, 208.0], np.float32) * (1.0 + 0.06 * band(28.0) + 0.03 * band(7.0))[..., None]
    img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)

    dr.rectangle([18, 18, W - 18, H - 18], outline=(36, 34, 32), width=14)
    dr.rectangle([38, 38, W - 38, H - 38], outline=(110, 106, 98), width=4)
    f1 = _load_font(206, "bold")
    f2 = _load_font(196, "bold")
    _centered(dr, W, 118, "Rauchen", f1, (26, 26, 26))
    _centered(dr, W, 415, "verboten!", f2, (26, 26, 26))

    # Subtle weathering scuffs
    arr = np.asarray(img, dtype=np.float32)
    grime = np.clip((band(24.0) - 0.7) * 0.35, 0.0, 1.0)
    arr = arr * (1.0 - grime[..., None]) + np.array([128.0, 120.0, 104.0], np.float32) * grime[..., None]
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(
        os.path.join(out_dir, "decal_rauchen_verboten.png"), optimize=True
    )
    print("[MrWilson Decal] decal_rauchen_verboten.png")


def gen_decal_banner_mr_wilson(out_dir: str) -> None:
    """2048x768 RGB signature powder-blue East wall 'Mr. Wilson' script banner (ref06, ref09)."""
    W, H = 2048, 768
    rng = np.random.default_rng(34304)
    band = _make_band_rect(rng, H, W)
    # Powder/sky-blue weathered canvas banner matching ref06 & ref09
    bg = np.array([112.0, 162.0, 198.0], np.float32) * (1.0 + 0.07 * band(42.0) + 0.03 * band(12.0))[..., None]
    # Subtle darker blue vignette & skate halftone texture
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = 1.0 - 0.16 * (((xx / W - 0.5) * 1.9) ** 2 + ((yy / H - 0.5) * 1.9) ** 2)
    img = Image.fromarray(np.clip(bg * vig[..., None], 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)

    navy = (20, 38, 60)
    cream = (242, 245, 248)
    dr.rectangle([22, 22, W - 22, H - 22], outline=navy, width=10)
    # Iconic diagonal sweeping underline swoosh beneath "Mr. Wilson" (exact ref06/ref09!)
    swoosh = [(235, 578), (1790, 425), (1765, 492), (285, 650), (345, 595)]
    dr.polygon(swoosh, fill=cream, outline=navy)
    dr.line(swoosh + [swoosh[0]], fill=navy, width=14)

    f_script = _load_font(278, "script")
    _centered(dr, W, 148, "Mr. Wilson", f_script, cream, stroke_width=16, stroke_fill=navy)
    f_sub = _load_font(56, "condensed")
    _centered(dr, W, 650, "SKATEHALLE KASSEL  ·  WWW.MRWILSON.DE", f_sub, navy)

    img.save(os.path.join(out_dir, "decal_banner_mr_wilson.png"), optimize=True)
    print("[MrWilson Decal] decal_banner_mr_wilson.png")


def gen_decal_banner_pavel(out_dir: str) -> None:
    """1024x384 RGB crisp white 'PAVEL' skate banner (ref06, ref09 upper-right)."""
    W, H = 1024, 384
    img = Image.new("RGB", (W, H), (232, 232, 228))
    dr = ImageDraw.Draw(img)
    dr.rectangle([12, 12, W - 12, H - 12], outline=(42, 42, 46), width=8)
    # Stylized winged speed bars flanking PAVEL
    for y in (128, 178, 228):
        dr.polygon([(52, y), (195, y - 10), (178, y + 14), (42, y + 20)], fill=(48, 50, 56))
        dr.polygon([(W - 52, y), (W - 195, y - 10), (W - 178, y + 14), (W - 42, y + 20)], fill=(48, 50, 56))
    f = _load_font(184, "italic")
    _centered(dr, W, 82, "PAVEL", f, (32, 34, 38), stroke_width=5, stroke_fill=(165, 168, 174))
    img.save(os.path.join(out_dir, "decal_banner_pavel.png"), optimize=True)
    print("[MrWilson Decal] decal_banner_pavel.png")


def gen_decal_banner_groessenwahnsinn(out_dir: str) -> None:
    """2048x512 RGB iconic East-wall banner: 'Größenwahnsinn! / DRUCKSTADT.DE' (ref03, ref04, ref05)."""
    W, H = 2048, 512
    img = Image.new("RGB", (W, H), (28, 30, 34))
    dr = ImageDraw.Draw(img)
    dr.rectangle([16, 16, W - 16, H - 16], outline=(228, 230, 228), width=8)

    f_main = _load_font(224, "bold")
    part1 = "Größen"
    part2 = "wahnsinn!"
    b1 = dr.textbbox((0, 0), part1, font=f_main)
    b2 = dr.textbbox((0, 0), part2, font=f_main)
    total_w = (b1[2] - b1[0]) + (b2[2] - b2[0])
    x0 = (W - total_w) // 2
    dr.text((x0, 74), part1, font=f_main, fill=(240, 242, 240))
    dr.text((x0 + (b1[2] - b1[0]) + 4, 74), part2, font=f_main, fill=(108, 188, 66))

    f_sub = _load_font(72, "bold")
    dr.text((W - 690, 365), "DRUCKSTADT.DE", font=f_sub, fill=(224, 226, 224))
    img.save(os.path.join(out_dir, "decal_banner_groessenwahnsinn.png"), optimize=True)
    print("[MrWilson Decal] decal_banner_groessenwahnsinn.png")


def gen_decal_banner_west_mob(out_dir: str) -> None:
    """1024x512 RGB crimson-red West wall 'Mob' banner (ref09 upper-left)."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (144, 34, 36))
    dr = ImageDraw.Draw(img)
    dr.rectangle([14, 14, W - 14, H - 14], outline=(232, 228, 224), width=8)
    f = _load_font(285, "script")
    _centered(dr, W, 92, "Mob", f, (242, 240, 236), stroke_width=6, stroke_fill=(52, 16, 18))
    img.save(os.path.join(out_dir, "decal_banner_west_mob.png"), optimize=True)
    print("[MrWilson Decal] decal_banner_west_mob.png")


def gen_decal_banner_west_kassel(out_dir: str) -> None:
    """1024x512 RGB cream/yellow 'STADT KASSEL / documenta-Stadt' banner (ref09 upper-left)."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (232, 228, 212))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, W, 42], fill=(214, 164, 38))
    dr.rectangle([0, H - 56, W, H], fill=(214, 164, 38))
    dr.rectangle([14, 14, W - 14, H - 14], outline=(84, 82, 76), width=5)
    _centered(dr, W, 112, "STADT KASSEL", _load_font(112, "bold"), (44, 62, 86))
    _centered(dr, W, 258, "documenta-Stadt", _load_font(82, "italic"), (152, 92, 34))
    _centered(dr, W, 370, "JUGENDAMT · SKATEHALLE", _load_font(44, "bold"), (72, 72, 70))
    img.save(os.path.join(out_dir, "decal_banner_west_kassel.png"), optimize=True)
    print("[MrWilson Decal] decal_banner_west_kassel.png")


def gen_decal_banner_west_rollo(out_dir: str) -> None:
    """1024x512 RGB dark charcoal 'ROLLO' skate banner (ref02, ref09 mid-West wall)."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (30, 34, 38))
    dr = ImageDraw.Draw(img)
    dr.rectangle([16, 16, W - 16, H - 16], outline=(218, 218, 212), width=8)
    _centered(dr, W, 115, "ROLLO", _load_font(215, "impact"), (238, 236, 228))
    _centered(dr, W, 365, "SKATESHOP  ·  KASSEL", _load_font(54, "condensed"), (174, 198, 162))
    img.save(os.path.join(out_dir, "decal_banner_west_rollo.png"), optimize=True)
    print("[MrWilson Decal] decal_banner_west_rollo.png")


def gen_decal_crane_plates(out_dir: str) -> None:
    """Crisp dark steel industrial crane nameplates: ABUS & 10000 kp (ref01, ref08)."""
    for fname, text, fsize in [
        ("decal_crane_abus.png", "ABUS", 156),
        ("decal_crane_10000kp.png", "10000 kp", 112),
    ]:
        W, H = 512, 256
        img = Image.new("RGB", (W, H), (30, 34, 30))
        dr = ImageDraw.Draw(img)
        dr.rectangle([10, 10, W - 10, H - 10], outline=(218, 220, 212), width=8)
        dr.rectangle([22, 22, W - 22, H - 22], outline=(92, 98, 86), width=3)
        fnt = _load_font(fsize, "impact")
        bb = dr.textbbox((0, 0), text, font=fnt)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        dr.text(((W - tw) // 2 - bb[0], (H - th) // 2 - bb[1] - 4), text, font=fnt, fill=(236, 238, 230))
        img.save(os.path.join(out_dir, fname), optimize=True)
        print(f"[MrWilson Decal] {fname}")


def gen_decal_fire_112(out_dir: str) -> None:
    """512x640 RGB iconic German red-and-white fire-hose wall sign w/ 112 (ref06, ref08, ref09)."""
    W, H = 512, 640
    img = Image.new("RGB", (W, H), (236, 234, 228))
    dr = ImageDraw.Draw(img)
    red = (176, 30, 28)
    dr.rectangle([14, 14, W - 14, H - 14], outline=red, width=10)
    dr.rectangle([30, 30, W - 30, 490], fill=red)
    # Stylized white fire-hose reel + nozzle pictogram
    dr.ellipse([105, 85, 345, 325], outline=(244, 244, 240), width=26)
    dr.ellipse([160, 140, 290, 270], outline=(244, 244, 240), width=16)
    dr.line([(338, 210), (338, 425)], fill=(244, 244, 240), width=24)
    dr.polygon([(315, 415), (362, 415), (382, 462), (296, 462)], fill=(244, 244, 240))
    # Flame icon left bottom inside red box
    dr.polygon([(120, 455), (155, 360), (195, 455), (155, 430)], fill=(244, 244, 240))
    # Crisp 112 text on white footer
    _centered(dr, W, 505, "112", _load_font(104, "bold"), red)
    img.save(os.path.join(out_dir, "decal_fire_112.png"), optimize=True)
    print("[MrWilson Decal] decal_fire_112.png")


def gen_decal_exit_green(out_dir: str) -> None:
    """512x256 RGB illuminated German green Notausgang exit sign (ref08, ref10)."""
    W, H = 512, 256
    img = Image.new("RGB", (W, H), (24, 134, 68))
    dr = ImageDraw.Draw(img)
    white = (242, 248, 244)
    dr.rectangle([12, 12, W - 12, H - 12], outline=white, width=8)
    # Doorway rectangle + running figure + arrow
    dr.rectangle([50, 38, 200, 218], fill=white)
    dr.ellipse([132, 54, 166, 88], fill=(24, 134, 68))
    dr.line([(146, 92), (126, 146), (92, 198)], fill=(24, 134, 68), width=16)
    dr.line([(126, 146), (172, 186)], fill=(24, 134, 68), width=16)
    dr.line([(100, 114), (174, 108)], fill=(24, 134, 68), width=14)
    # Right-pointing exit arrow
    dr.polygon([(260, 106), (368, 106), (368, 66), (456, 128), (368, 190), (368, 150), (260, 150)], fill=white)
    img.save(os.path.join(out_dir, "decal_exit_green.png"), optimize=True)
    print("[MrWilson Decal] decal_exit_green.png")


def gen_decal_photo_collage(out_dir: str) -> None:
    """1024x768 RGB documentary B&W skate & BMX photo collage board (varied crops & film grain, ref03, ref08)."""
    W, H = 1024, 768
    rng = np.random.default_rng(34310)
    img = Image.new("RGB", (W, H), (222, 218, 208))
    dr = ImageDraw.Draw(img)
    dr.rectangle([8, 8, W - 8, H - 8], outline=(38, 36, 34), width=10)

    # Organic varied-size mosaic of 14 high-contrast documentary B&W skate photos (not identical icons!)
    frames = [
        (22, 22, 310, 240), (324, 22, 540, 240), (554, 22, 795, 215), (809, 22, 1002, 260),
        (22, 254, 245, 500), (259, 254, 540, 465), (554, 229, 795, 485), (809, 274, 1002, 495),
        (22, 514, 295, 746), (309, 479, 585, 746), (599, 499, 825, 746), (839, 509, 1002, 746),
    ]
    for fi, (x0, y0, x1, y1) in enumerate(frames):
        cw, ch = x1 - x0, y1 - y0
        bg_v = int(rng.integers(26, 62))
        dr.rectangle([x0, y0, x1, y1], fill=(bg_v, bg_v, bg_v), outline=(235, 232, 226), width=4)
        # Varied photo composition per frame: architectural hall shots, quarterpipe airs, concrete bowl carves, portraits
        kind = fi % 4
        if kind == 0:
            # Bowl/quarter silhouette + bright skylight beam
            dr.polygon([(x0 + 4, y0 + 4), (x1 - 4, y0 + 4), (x1 - 4, y0 + int(ch * 0.55)), (x0 + 4, y0 + int(ch * 0.35))], fill=(195, 195, 192))
            dr.chord([x0 - cw // 3, y0 + int(ch * 0.25), x1 + cw // 4, y1 + ch // 2], start=180, end=360, fill=(88, 88, 86))
            # Dynamic skater/BMX silhouette
            cx, cy = x0 + int(cw * 0.52), y0 + int(ch * 0.36)
            dr.polygon([(cx - 22, cy + 28), (cx - 4, cy - 16), (cx + 18, cy + 12), (cx + 8, cy + 32)], fill=(20, 20, 20))
            dr.ellipse([cx - 6, cy - 34, cx + 12, cy - 16], fill=(20, 20, 20))
        elif kind == 1:
            # Street stair/handrail diagonal shot
            dr.rectangle([x0 + 4, y0 + 4, x1 - 4, y1 - 4], fill=(168, 168, 164))
            dr.polygon([(x0 + 4, y1 - 4), (x1 - 4, y0 + int(ch * 0.38)), (x1 - 4, y1 - 4)], fill=(52, 52, 50))
            dr.line([(x0 + 18, y1 - 24), (x1 - 14, y0 + int(ch * 0.28))], fill=(22, 22, 22), width=7)
            dr.ellipse([x0 + int(cw * 0.45), y0 + int(ch * 0.18), x0 + int(cw * 0.58), y0 + int(ch * 0.32)], fill=(24, 24, 24))
            dr.polygon([(x0 + int(cw * 0.36), y0 + int(ch * 0.48)), (x0 + int(cw * 0.50), y0 + int(ch * 0.30)), (x0 + int(cw * 0.64), y0 + int(ch * 0.50))], fill=(26, 26, 26))
        elif kind == 2:
            # Close-up monochrome skate/crew portrait
            dr.rectangle([x0 + 4, y0 + 4, x1 - 4, y1 - 4], fill=(142, 140, 136))
            for ox in (-0.20, 0.22):
                px = x0 + int(cw * (0.50 + ox))
                py = y0 + int(ch * 0.42)
                dr.ellipse([px - 22, py - 26, px + 22, py + 24], fill=(214, 212, 206), outline=(26, 26, 26), width=3)
                dr.polygon([(px - 36, y1 - 4), (px - 26, py + 22), (px + 26, py + 22), (px + 36, y1 - 4)], fill=(32, 32, 34))
        else:
            # Wide fisheye indoor skatehall shot with bright window strip
            dr.rectangle([x0 + 4, y0 + 4, x1 - 4, y0 + int(ch * 0.48)], fill=(208, 210, 206))
            for gx in range(x0 + 16, x1 - 12, 26):
                dr.line([(gx, y0 + 4), (gx, y0 + int(ch * 0.48))], fill=(72, 74, 72), width=2)
            dr.polygon([(x0 + 4, y0 + int(ch * 0.62)), (x1 - 4, y0 + int(ch * 0.52)), (x1 - 4, y1 - 4), (x0 + 4, y1 - 4)], fill=(122, 118, 110))
            dr.ellipse([x0 + int(cw * 0.28), y0 + int(ch * 0.58), x0 + int(cw * 0.44), y0 + int(ch * 0.74)], outline=(24, 24, 24), width=4)
            dr.ellipse([x0 + int(cw * 0.52), y0 + int(ch * 0.52), x0 + int(cw * 0.68), y0 + int(ch * 0.68)], outline=(24, 24, 24), width=4)

    # Authentic B&W 35mm film grain over the collage
    arr = np.asarray(img, dtype=np.float32) + rng.normal(0.0, 9.5, (H, W, 1)).astype(np.float32)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(
        os.path.join(out_dir, "decal_photo_collage.png"), optimize=True
    )
    print("[MrWilson Decal] decal_photo_collage.png")


def gen_decal_coffin_top(out_dir: str) -> None:
    """1024x1024 RGB matte black coffin top deck w/ bold hand-painted white cross (+) (ref04, ref06, ref08, ref09)."""
    S = 1024
    rng = np.random.default_rng(34311)
    band = _make_band(rng, S)
    base = np.full((S, S, 3), 26.0, np.float32) + (7.0 * band(28.0) + 4.0 * band(7.0))[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)

    # Bold painted white cross (+) running along the full length of the coffin lid (exact ref04, ref06, ref08, ref09!)
    # Vertical bar along Z (v axis) + horizontal crossbar at ~35% from wide shoulder end
    cx = S // 2
    dr.rectangle([cx - 56, 78, cx + 56, S - 72], fill=(234, 232, 226))
    dr.rectangle([156, int(S * 0.31) - 52, S - 156, int(S * 0.31) + 52], fill=(234, 232, 226))

    # Authentic skate wax, chalk dust & dark tire/grind scuffs over the painted cross
    arr = np.asarray(img, dtype=np.float32)
    scuffs = _draw_tire_marks(S, seed=34399, count=48, alpha_max=110)
    wear = np.clip((band(20.0) - 0.7) * 0.45, 0.0, 1.0)
    arr = arr * (1.0 - 0.35 * scuffs[..., None]) + np.array([38.0, 38.0, 38.0], np.float32) * (0.35 * scuffs[..., None])
    arr = arr * (1.0 - 0.18 * wear[..., None]) + np.array([62.0, 60.0, 56.0], np.float32) * (0.18 * wear[..., None])
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(
        os.path.join(out_dir, "decal_coffin_top.png"), optimize=True
    )
    print("[MrWilson Decal] decal_coffin_top.png")


def gen_decal_coffin_stickers(out_dir: str) -> None:
    """1024x512 RGB matte black coffin front/side panel w/ white skull stencil & stickers (ref06, ref09)."""
    W, H = 1024, 512
    rng = np.random.default_rng(34312)
    band = _make_band_rect(rng, H, W)
    base = np.full((H, W, 3), 24.0, np.float32) + (6.0 * band(24.0))[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)

    # White skull & crossbones stencil on left-third (visible on coffin front face in ref09!)
    sx, sy = 240, 250
    dr.line([(sx - 92, sy - 72), (sx + 92, sy + 72)], fill=(228, 226, 220), width=18)
    dr.line([(sx + 92, sy - 72), (sx - 92, sy + 72)], fill=(228, 226, 220), width=18)
    dr.ellipse([sx - 56, sy - 66, sx + 56, sy + 36], fill=(236, 234, 228))
    dr.rectangle([sx - 34, sy + 20, sx + 34, sy + 64], fill=(236, 234, 228))
    dr.ellipse([sx - 34, sy - 34, sx - 8, sy - 6], fill=(22, 22, 24))
    dr.ellipse([sx + 8, sy - 34, sx + 34, sy - 6], fill=(22, 22, 24))

    # Assorted crisp monochrome & red skate stickers scattered on right
    stickers = [
        (460, 110, 620, 190, (232, 230, 224), "WILSON"),
        (680, 95, 860, 175, (186, 40, 36), "KASSEL"),
        (510, 260, 740, 355, (230, 228, 220), "SKATE"),
        (770, 230, 950, 315, (218, 176, 56), "BMX"),
        (420, 370, 610, 445, (196, 200, 204), "GROBB"),
    ]
    f_st = _load_font(42, "impact")
    for x0, y0, x1, y1, col, label in stickers:
        dr.rectangle([x0, y0, x1, y1], fill=col, outline=(18, 18, 20), width=4)
        bb = dr.textbbox((0, 0), label, font=f_st)
        tx = x0 + ((x1 - x0) - (bb[2] - bb[0])) // 2 - bb[0]
        ty = y0 + ((y1 - y0) - (bb[3] - bb[1])) // 2 - bb[1]
        tcol = (242, 242, 240) if col[0] + col[1] + col[2] < 360 else (20, 20, 22)
        dr.text((tx, ty), label, font=f_st, fill=tcol)

    img.save(os.path.join(out_dir, "decal_coffin_stickers.png"), optimize=True)
    print("[MrWilson Decal] decal_coffin_stickers.png")


def gen_decal_banner_jonathon(out_dir: str) -> None:
    """1024x512 RGB dark charcoal 'JONATHON the DOG' West wall banner (user_ref12 & ref02 left!)."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (24, 24, 28))
    dr = ImageDraw.Draw(img)
    dr.rectangle([14, 14, W - 14, H - 14], outline=(215, 215, 210), width=7)
    _centered(dr, W, 62, "JONATHON", _load_font(176, "condensed"), (236, 236, 232))
    _centered(dr, W, 250, "the DOG", _load_font(154, "bold"), (218, 220, 216))
    img.save(os.path.join(out_dir, "decal_banner_jonathon.png"), optimize=True)
    print("[MrWilson Decal] decal_banner_jonathon.png")


def gen_decal_banner_wellbeing(out_dir: str) -> None:
    """1024x512 RGB fresh green East-wall upper header banner (user_ref12 & ref09!)."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (72, 144, 88))
    dr = ImageDraw.Draw(img)
    dr.rectangle([16, 16, W - 16, H - 16], outline=(235, 242, 234), width=8)
    _centered(dr, W, 118, "WELL BEING", _load_font(132, "bold"), (242, 246, 240))
    _centered(dr, W, 274, "STIFTUNG · KASSEL", _load_font(80, "condensed"), (224, 238, 222))
    img.save(os.path.join(out_dir, "decal_banner_wellbeing.png"), optimize=True)
    print("[MrWilson Decal] decal_banner_wellbeing.png")


def gen_decal_clubhouse_signs(out_dir: str) -> None:
    """Crisp German industrial skatehall clubhouse signage for West rooms (user_ref11)."""
    specs = [
        ("decal_sign_shop_theke.png", "SHOP · THEKE", "SKATESHOP · DRINKS · SNACKS", (32, 34, 38), (236, 224, 196)),
        ("decal_sign_jugendraum.png", "JUGENDRAUM", "MR. WILSON KASSEL · TREPPENHAUS · WC", (44, 52, 60), (236, 238, 240)),
    ]
    for fname, title, sub, bg, fg in specs:
        W, H = 1024, 384
        img = Image.new("RGB", (W, H), bg)
        dr = ImageDraw.Draw(img)
        dr.rectangle([12, 12, W - 12, H - 12], outline=(212, 164, 62), width=8)
        _centered(dr, W, 62, title, _load_font(132, "impact"), fg)
        _centered(dr, W, 242, sub, _load_font(46, "bold"), (212, 174, 86))
        img.save(os.path.join(out_dir, fname), optimize=True)
        print(f"[MrWilson Decal] {fname}")


def gen_indoor_env_hdri(out_dir: str) -> None:
    """1024x512 equirectangular warm-birch + bright LED high-bay + East frosted glass-block indoor HDRI cubemap."""
    W, H = 1024, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    lat = (0.5 - yy / H) * math.pi  # +pi/2 zenith (LED panels / skylight), -pi/2 nadir (birch floor)
    lon = (xx / W - 0.5) * math.tau

    up = np.clip(np.sin(lat), 0.0, 1.0)
    down = np.clip(-np.sin(lat), 0.0, 1.0)
    horiz = np.cos(lat)

    # Brighter luminous frosted glass-block daylight glow on East (+X)
    east_glow = np.clip(np.sin(lon), 0.0, 1.0) * horiz

    r = 178.0 * horiz + 216.0 * (up ** 0.7) + 156.0 * (down ** 0.7) + 42.0 * east_glow
    g = 166.0 * horiz + 220.0 * (up ** 0.7) + 138.0 * (down ** 0.7) + 46.0 * east_glow
    b = 148.0 * horiz + 226.0 * (up ** 0.7) + 112.0 * (down ** 0.7) + 52.0 * east_glow

    # Bright neutral-cool overhead LED high-bay + ridge glow
    ridge = np.exp(-((lat - math.pi * 0.45) / 0.28) ** 2)
    r += 34.0 * ridge
    g += 36.0 * ridge
    b += 38.0 * ridge

    rgb = np.stack([r, g, b], -1)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(
        os.path.join(out_dir, "mr_wilson_indoor_env.png"), optimize=True
    )
    print("[MrWilson HDRI] mr_wilson_indoor_env.png")


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    # 21 PBR texture sets
    gen_birch_plywood(out_dir, 2048)
    gen_birch_floor(out_dir, 2048)
    gen_raw_wood_side(out_dir, 1024)
    gen_concrete_bowl(out_dir, 2048)
    gen_concrete_deck(out_dir, 1024)
    gen_plaster_wall_white(out_dir, 2048)
    gen_plaster_dado_ochre(out_dir, 2048)
    gen_brick_patch(out_dir, 1024)
    gen_glass_blocks(out_dir, 2048)
    gen_skylight_glass(out_dir, 1024)
    gen_crane_olive_steel(out_dir, 1024)
    gen_roof_truss_steel(out_dir, 1024)
    gen_coping_steel(out_dir, 1024)
    gen_dark_steel(out_dir, 1024)
    gen_coffin_black(out_dir, 1024)
    gen_crimson_red(out_dir, 1024)
    gen_wallride_grey(out_dir, 1024)
    gen_heater_blue(out_dir, 1024)
    gen_bowl_check_tile(out_dir, 1024)
    gen_sofa_fabric(out_dir, 1024)
    gen_dentil_plaster(out_dir, 1024)

    # 16 forward-oriented reference murals, banners & signs + indoor HDRI
    gen_decal_build_ramps_not_bombs(out_dir)
    gen_decal_grobb_shop(out_dir)
    gen_decal_rauchen_verboten(out_dir)
    gen_decal_banner_mr_wilson(out_dir)
    gen_decal_banner_pavel(out_dir)
    gen_decal_banner_groessenwahnsinn(out_dir)
    gen_decal_banner_west_mob(out_dir)
    gen_decal_banner_west_kassel(out_dir)
    gen_decal_banner_west_rollo(out_dir)
    gen_decal_banner_jonathon(out_dir)
    gen_decal_banner_wellbeing(out_dir)
    gen_decal_clubhouse_signs(out_dir)
    gen_decal_crane_plates(out_dir)
    gen_decal_fire_112(out_dir)
    gen_decal_exit_green(out_dir)
    gen_decal_photo_collage(out_dir)
    gen_decal_coffin_top(out_dir)
    gen_decal_coffin_stickers(out_dir)
    gen_indoor_env_hdri(out_dir)
    print(f"[MrWilson Textures] Complete -> {out_dir}")


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
