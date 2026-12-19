"""AAA Photorealistic 2K/1K HDRP PBR Texture Suite + Reference Murals/Decals + Indoor HDRI
for Harzroll BMX Halle (Halberstadt).

Faithfully matched to the 7 Harzroll reference photographs:
  - birch_plywood (2048):     Warm lived-in birch/beech skatepark plywood w/ veneer grain, scuffs & screws
  - plywood_floor (2048):     Heavily ridden beige-grey hall plywood floor w/ curved tire skid marks
  - deck_phenolic (1024):     Dark weathered brown-grey Siebdruckplatte ramp decks w/ chalk & tire scuffs
  - raw_wood_side (2048):     Signature golden-ochre rotary-cut pine (Seekiefer) w/ dramatic knots & arches
  - brick_wall (2048):        German industrial red-terracotta clinker brick w/ recessed sandy mortar
  - orange_wall_panel (2048): Weathered deep crimson-vermilion backboard w/ patina & spray dust
  - ceiling_white (1024):     Glossy crinkled/quilted white foil insulation ceiling (low roughness 0.22..0.38)
  - frosted_window (2048):    Bright glowing frosted factory glass w/ dark steel mullions & X-bracing
  - foam_cubes (1024):        Natural tumbled beige/sage-green/khaki/grey open-cell foam blocks & slabs
  - corrugated_steel (1024):  Galvanized medium-light grey trapezoidal steel gable cladding
  - coping_steel (1024):      Waxed brushed galvanized steel coping w/ longitudinal grind scratches
  - harzroll_wall_mural.png (2048x512): Crimson panoramic HARZROLL wall mural w/ Harz peaks & characters
  - harzpit_graffiti.png (1024x1024 RGBA): Spray-painted HARZ PIT + heart dot + curved olive-yellow arrow
  - harzroll_ramp_stencil.png (1024x256 RGBA): Weathered dark-charcoal stenciled HARZROLL ramp logo
  - harzroll_barn_door.png (1024x1024): Rustic vertical wooden double barn door w/ steel hinges & lintel
  - harzroll_indoor_env.png (1024x512): Cool north window daylight + glossy ceiling + warm birch/brick HDRI
"""
from __future__ import annotations

import math
import os
import sys
from typing import List, Tuple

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
        "stencil": [r"C:\Windows\Fonts\STENCIL.TTF", r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\bahnschrift.ttf"],
        "condensed": [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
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
) -> Image.Image:
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    im.save(os.path.join(out_dir, f"{name}_albedo.png"))
    height_to_normal(np.clip(height, 0.0, 1.0).astype(np.float32), strength=normal_strength).save(
        os.path.join(out_dir, f"{name}_normal.png")
    )
    met = np.zeros_like(height) if metallic is None else np.broadcast_to(np.clip(metallic, 0.0, 1.0), height.shape)
    ao_2d = np.broadcast_to(np.clip(ao, 0.0, 1.0), height.shape)
    rough_2d = np.broadcast_to(np.clip(rough, 0.0, 1.0), height.shape)
    pack_hdrp_mask_map(met, ao_2d, np.full_like(height, 0.5), rough_2d).save(
        os.path.join(out_dir, f"{name}_hdrp_maskmap.png")
    )
    return im


def _draw_tire_marks(size: int, seed: int, count: int, alpha_max: int, dark: bool = True) -> np.ndarray:
    """Draw realistic curved BMX rubber tire scuffs & braking arcs (tileable wrap-safe)."""
    img = Image.new("L", (size, size), 0)
    dr = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    for _ in range(count):
        x0 = rng.uniform(0, size)
        y0 = rng.uniform(0, size)
        ang = rng.uniform(0, math.tau)
        curv = rng.uniform(-0.0022, 0.0022)
        seg_n = int(rng.integers(24, 64))
        step = rng.uniform(6.0, 15.0)
        w = int(rng.integers(max(2, size // 320), max(5, size // 120)))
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
    img = img.filter(ImageFilter.GaussianBlur(radius=1.1 if size >= 2048 else 0.7))
    return np.asarray(img, dtype=np.float32) / 255.0


def generate_birch_plywood(out_dir: str, size: int = 2048) -> Image.Image:
    """Warm lived-in birch/beech skatepark plywood (2x2 sheets, fine veneer streaks, tire scuffs & screws)."""
    rng = np.random.default_rng(388201)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    sx, sy = size / 2.0, size / 2.0
    dx = np.minimum(xx % sx, sx - (xx % sx))
    dy = np.minimum(yy % sy, sy - (yy % sy))
    seam = np.clip(1.0 - np.minimum(dx, dy) / 3.4, 0.0, 1.0)
    cell = (np.floor(yy / sy).astype(int) * 2 + np.floor(xx / sx).astype(int)) % 4

    # Distinct organic birch sheet-to-sheet tone shift
    sheet_rgb = np.array([
        [198.0, 181.0, 152.0],
        [188.0, 172.0, 144.0],
        [194.0, 177.0, 148.0],
        [202.0, 186.0, 157.0],
    ], np.float32)[cell]

    warp = band(110.0, sx=0.35, sy=1.0) * 18.0
    rings = np.sin((yy + warp) * 0.055 + band(42.0, sx=0.18, sy=1.0) * 2.2)
    grain = band(10.0, sx=0.08, sy=1.0)
    fine = band(2.6, sx=0.22, sy=1.0)
    micro = band(1.05)
    dust = np.clip((band(64.0) - 0.8) * 0.35, 0.0, 1.0)

    # Authentic curved BMX rubber tire scuffs & faint straight braking trails
    tire_scuffs = _draw_tire_marks(size, seed=388301, count=48, alpha_max=110)

    # Countersunk drywall screw rows along edges & mid-joist
    screws = np.zeros((size, size), np.float32)
    edge_off = int(size * 0.018)
    for row_y in (edge_off, int(sy) - edge_off, int(sy) + edge_off, size - edge_off):
        for col_x in range(int(size * 0.045), size, int(size * 0.088)):
            r = np.sqrt((xx - col_x) ** 2 + (yy - row_y) ** 2)
            screws = np.maximum(screws, np.clip(1.0 - r / 5.2, 0.0, 1.0))

    shade = (
        1.0
        + 0.028 * rings
        + 0.026 * grain
        + 0.016 * fine
        + 0.010 * micro
        - 0.05 * dust
        - 0.24 * tire_scuffs
        - 0.34 * seam
        - 0.42 * screws
    )
    rgb = sheet_rgb * shade[..., None]
    # Cool neutral dark rubber tint on tire tracks
    rgb = rgb * (1.0 - 0.28 * tire_scuffs[..., None]) + np.array([62.0, 58.0, 54.0], np.float32) * (0.28 * tire_scuffs[..., None])

    height = 0.54 + 0.014 * rings + 0.014 * grain + 0.010 * fine - 0.32 * seam - 0.26 * screws
    ao = np.clip(0.95 - 0.34 * seam - 0.32 * screws - 0.08 * tire_scuffs, 0.0, 1.0)
    # Semi-satin ridden plywood sheen catching bright north window reflections!
    rough = np.clip(0.46 + 0.05 * fine - 0.06 * np.abs(rings) + 0.14 * tire_scuffs + 0.16 * seam + 0.05 * dust, 0.34, 0.72)
    return _save_pbr(out_dir, "birch_plywood", rgb, height, ao, rough, normal_strength=1.15)


def generate_plywood_floor(out_dir: str, size: int = 2048) -> Image.Image:
    """Heavily ridden warm beige-grey hall floor plywood with staggered joints & curved tire skid trails."""
    rng = np.random.default_rng(388202)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    sx, sy = size / 2.0, size / 2.0
    row_idx = np.floor(yy / sy).astype(int)
    xs = (xx + (row_idx % 2) * (sx * 0.5)) % size
    dx = np.minimum(xs % sx, sx - (xs % sx))
    dy = np.minimum(yy % sy, sy - (yy % sy))
    seam = np.clip(1.0 - np.minimum(dx, dy) / 3.8, 0.0, 1.0)
    cell = (row_idx * 2 + np.floor(xs / sx).astype(int)) % 4
    sheet_rgb = np.array([
        [174.0, 163.0, 144.0],
        [182.0, 171.0, 152.0],
        [169.0, 159.0, 140.0],
        [178.0, 167.0, 149.0],
    ], np.float32)[cell]

    grain = band(9.0, sx=0.10, sy=1.0)
    fine = band(2.8)
    micro = band(1.05)
    polish = np.clip(band(95.0) * 0.5 + 0.5, 0.0, 1.0)
    tire_scuffs = _draw_tire_marks(size, seed=388302, count=85, alpha_max=135)

    screws = np.zeros((size, size), np.float32)
    edge_off = int(size * 0.020)
    for ry in (edge_off, int(sy) - edge_off, int(sy) + edge_off, size - edge_off):
        shift = 0 if ry < int(sy) else int(sx * 0.5)
        for cx in range(int(size * 0.05), size, int(size * 0.10)):
            px = (cx + shift) % size
            r = np.sqrt((xx - px) ** 2 + (yy - ry) ** 2)
            screws = np.maximum(screws, np.clip(1.0 - r / 5.4, 0.0, 1.0))

    shade = 1.0 + 0.026 * grain + 0.018 * fine + 0.012 * micro - 0.06 * (1.0 - polish) - 0.36 * seam - 0.38 * screws
    rgb = sheet_rgb * shade[..., None]
    rgb = rgb * (1.0 - 0.34 * tire_scuffs[..., None]) + np.array([56.0, 52.0, 48.0], np.float32) * (0.34 * tire_scuffs[..., None])

    height = 0.54 + 0.014 * grain + 0.014 * fine + 0.010 * micro - 0.34 * seam - 0.25 * screws
    ao = np.clip(0.94 - 0.34 * seam - 0.28 * screws - 0.12 * tire_scuffs, 0.0, 1.0)
    rough = np.clip(0.50 - 0.10 * polish + 0.06 * fine + 0.16 * tire_scuffs + 0.14 * seam, 0.38, 0.78)
    return _save_pbr(out_dir, "plywood_floor", rgb, height, ao, rough, normal_strength=1.2)


def generate_deck_phenolic(out_dir: str, size: int = 1024) -> Image.Image:
    """Dark weathered brown-grey Siebdruckplatte / phenolic plywood ramp decks (uploaded_media_2 & _5)."""
    rng = np.random.default_rng(388212)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    sx, sy = size / 2.0, size / 2.0
    dx = np.minimum(xx % sx, sx - (xx % sx))
    dy = np.minimum(yy % sy, sy - (yy % sy))
    seam = np.clip(1.0 - np.minimum(dx, dy) / 2.6, 0.0, 1.0)
    cell = (np.floor(yy / sy).astype(int) * 2 + np.floor(xx / sx).astype(int)) % 4
    p_var = np.array([0.96, 1.05, 0.99, 1.02], np.float32)[cell]

    grain = band(12.0, sx=0.30, sy=1.0)
    fine = band(2.4)
    micro = band(1.0)
    # Pale dusty chalk / shoe / wooden-dust scuffs characteristic of dark phenolic decks
    chalk = np.clip((band(38.0) - 0.45) * 0.65, 0.0, 1.0)
    edge_wear = np.clip(1.0 - np.minimum(dx, dy) / 48.0, 0.0, 1.0) * 0.38
    tire_scuffs = _draw_tire_marks(size, seed=388312, count=52, alpha_max=95)

    screws = np.zeros((size, size), np.float32)
    for ry in (18, int(sy) - 18, int(sy) + 18, size - 18):
        for cx in range(44, size, 88):
            r = np.sqrt((xx - cx) ** 2 + (yy - ry) ** 2)
            screws = np.maximum(screws, np.clip(1.0 - r / 3.8, 0.0, 1.0))

    base = np.array([96.0, 88.0, 78.0], np.float32) * p_var[..., None]
    rgb = base * (1.0 + 0.06 * grain + 0.04 * fine + 0.03 * micro - 0.42 * seam - 0.45 * screws)[..., None]
    rgb = rgb * (1.0 - 0.32 * chalk[..., None]) + np.array([152.0, 144.0, 130.0], np.float32) * (0.32 * chalk[..., None])
    rgb = rgb * (1.0 - 0.25 * edge_wear[..., None]) + np.array([142.0, 132.0, 118.0], np.float32) * (0.25 * edge_wear[..., None])
    rgb = rgb * (1.0 - 0.28 * tire_scuffs[..., None]) + np.array([42.0, 40.0, 38.0], np.float32) * (0.28 * tire_scuffs[..., None])

    height = 0.54 + 0.018 * grain + 0.015 * fine - 0.34 * seam - 0.28 * screws
    ao = np.clip(0.92 - 0.34 * seam - 0.30 * screws - 0.08 * tire_scuffs, 0.0, 1.0)
    rough = np.clip(0.56 + 0.14 * chalk + 0.06 * fine - 0.10 * tire_scuffs + 0.12 * seam, 0.42, 0.80)
    return _save_pbr(out_dir, "deck_phenolic", rgb, height, ao, rough, normal_strength=1.35)


def generate_raw_wood_side(out_dir: str, size: int = 2048) -> Image.Image:
    """Signature Harzroll golden-ochre rotary-cut pine plywood (Seekiefer) with sweeping cathedral whorls & knots!"""
    rng = np.random.default_rng(388203)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size

    # Vertical 1.25 m plywood sheets (2 panels across tile width)
    panel_w = size / 2.0
    panel_idx = np.floor(xx / panel_w).astype(int)
    dx_seam = np.minimum(xx % panel_w, panel_w - (xx % panel_w))
    seam = np.clip(1.0 - dx_seam / 3.4, 0.0, 1.0)

    # Broad vertical rotary-cut Seekiefer cathedral arches (authentic construction plywood scale!)
    p_shift = np.where(panel_idx == 0, 0.0, 1.85)
    warp_lo = band(220.0, sx=0.65, sy=3.2) * 0.65
    warp_md = band(90.0, sx=0.80, sy=2.4) * 0.22
    warp_hi = band(28.0, sx=0.55, sy=1.6) * 0.07
    fine = band(4.5, sx=0.14, sy=1.4)
    micro = band(1.4, sx=0.30, sy=1.0)

    # Broad organic knots placed naturally across 2 vertical sheets
    knot_centers = [
        (0.16, 0.22, 0.019, 0.032),
        (0.36, 0.68, 0.021, 0.038),
        (0.24, 0.88, 0.014, 0.024),
        (0.68, 0.28, 0.020, 0.034),
        (0.84, 0.62, 0.022, 0.038),
        (0.62, 0.82, 0.015, 0.025),
    ]
    knot_deflect = np.zeros((size, size), np.float32)
    knot_mask = np.zeros((size, size), np.float32)
    knot_core = np.zeros((size, size), np.float32)
    for (ku, kv, rx, ry) in knot_centers:
        du = (u - ku + 0.5) % 1.0 - 0.5
        dv = (v - kv + 0.5) % 1.0 - 0.5
        d2 = (du / rx) ** 2 + (dv / ry) ** 2
        d = np.sqrt(d2 + 1e-6)
        knot_deflect += 0.95 * np.exp(-d2 * 0.30)
        km = np.clip(1.0 - (d - 0.50) / 0.75, 0.0, 1.0)
        knot_mask = np.maximum(knot_mask, km)
        kc = np.clip(1.0 - (d - 0.18) / 0.42, 0.0, 1.0)
        knot_core = np.maximum(knot_core, kc)

    # Broad cathedral rings running vertically with gentle natural pine contrast
    cathedral_u = np.sin((u * 2.0 * math.pi * 1.0) + p_shift) * 0.95 + np.cos(v * 2.0 * math.pi * 1.0) * 0.35
    phase = cathedral_u * 2.3 + warp_lo * 1.65 + warp_md * 1.2 + warp_hi * 0.9 + knot_deflect + (u * 5.2)
    ring_wave = 0.5 + 0.5 * np.sin(phase * 2.1)
    latewood = np.power(ring_wave, 2.0)

    early_rgb = np.array([194.0, 148.0, 86.0], np.float32)
    late_rgb = np.array([128.0, 84.0, 42.0], np.float32)
    panel_tint = np.where(panel_idx[..., None] == 0, 1.02, 0.94).astype(np.float32)
    rgb = (early_rgb * (1.0 - latewood[..., None]) + late_rgb * latewood[..., None]) * panel_tint
    rgb *= (1.0 + 0.055 * fine + 0.032 * micro)[..., None]

    # Authentic dark espresso pine knots with crisp dark rim ring
    knot_rim = np.clip(knot_mask - knot_core, 0.0, 1.0)
    rgb = rgb * (1.0 - 0.58 * knot_rim[..., None]) + np.array([78.0, 44.0, 20.0], np.float32) * (0.58 * knot_rim[..., None])
    rgb = rgb * (1.0 - 0.88 * knot_core[..., None]) + np.array([38.0, 22.0, 12.0], np.float32) * (0.88 * knot_core[..., None])

    # Dark edge seam & countersunk screw rows along vertical joints & edges
    screws = np.zeros((size, size), np.float32)
    for sx_pos in (24, int(panel_w) - 24, int(panel_w) + 24, size - 24):
        for sy_pos in range(64, size, 128):
            r = np.sqrt((xx - sx_pos) ** 2 + (yy - sy_pos) ** 2)
            screws = np.maximum(screws, np.clip(1.0 - r / 5.0, 0.0, 1.0))

    rgb = rgb * (1.0 - 0.42 * seam[..., None] - 0.50 * screws[..., None])

    height = 0.54 - 0.08 * latewood + 0.025 * fine + 0.015 * micro - 0.14 * knot_core - 0.34 * seam - 0.25 * screws
    ao = np.clip(0.95 - 0.12 * latewood - 0.26 * knot_core - 0.36 * seam - 0.28 * screws, 0.0, 1.0)
    rough = np.clip(0.62 + 0.12 * latewood + 0.10 * knot_core + 0.06 * fine + 0.12 * seam, 0.52, 0.86)
    return _save_pbr(out_dir, "raw_wood_side", rgb, height, ao, rough, normal_strength=1.9)


def generate_brick_wall(out_dir: str, size: int = 2048) -> Image.Image:
    """Aged German industrial red-terracotta clinker brick masonry (uploaded_media_1, _5, _6)."""
    rng = np.random.default_rng(388204)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    cols, rows = 10, 28
    cw, ch = size / cols, size / rows
    row = np.floor(yy / ch).astype(int)
    xs = (xx + (row % 2) * (cw * 0.5)) % size
    col = np.floor(xs / cw).astype(int) % cols
    cell = (row * cols + col) % (cols * rows)

    # Slight organic edge wobble so mortar joints aren't sterile digital lines
    wob = band(18.0) * 1.4
    dx = np.minimum(xs % cw, cw - (xs % cw)) + wob * 0.6
    dy = np.minimum(yy % ch, ch - (yy % ch)) + wob * 0.5
    mortar_w = 5.0
    mortar = (np.minimum(dx, dy) < mortar_w).astype(np.float32)
    edge = np.clip((np.minimum(dx, dy) - mortar_w) / 6.5, 0.0, 1.0)

    # Authentic red-terracotta / burnt-sienna base + ~12% darker kiln-fired charcoal-brown clinker bricks
    n_cells = cols * rows
    base_luma = rng.uniform(0.84, 1.14, n_cells).astype(np.float32)
    is_clinker = rng.random(n_cells) < 0.13
    r_c = rng.uniform(146.0, 178.0, n_cells).astype(np.float32) * base_luma
    g_c = rng.uniform(68.0, 92.0, n_cells).astype(np.float32) * base_luma
    b_c = rng.uniform(44.0, 62.0, n_cells).astype(np.float32) * base_luma
    r_c = np.where(is_clinker, rng.uniform(72.0, 102.0, n_cells), r_c)
    g_c = np.where(is_clinker, rng.uniform(48.0, 64.0, n_cells), g_c)
    b_c = np.where(is_clinker, rng.uniform(38.0, 52.0, n_cells), b_c)

    fine = band(3.2)
    micro = band(1.1)
    pitting = np.clip((band(6.5) - 1.2) * 0.45, 0.0, 1.0)
    efflor = np.clip((band(72.0) - 1.05) * 0.38, 0.0, 1.0)  # subtle white mineral dust patches

    r = (r_c[cell] + 9.0 * fine + 6.0 * micro - 18.0 * pitting) * (0.86 + 0.14 * edge)
    g = (g_c[cell] + 6.0 * fine + 4.0 * micro - 14.0 * pitting) * (0.86 + 0.14 * edge)
    b = (b_c[cell] + 5.0 * fine + 3.0 * micro - 10.0 * pitting) * (0.86 + 0.14 * edge)
    rgb = np.stack([r, g, b], -1)

    # Crisp recessed sandy-grey lime mortar joints
    m_col = np.array([138.0, 130.0, 118.0], np.float32) + (8.0 * micro + 6.0 * fine)[..., None]
    rgb = rgb * (1.0 - mortar[..., None]) + m_col * mortar[..., None]
    # Subtle dusty efflorescence patches
    rgb = rgb * (1.0 - 0.18 * efflor[..., None]) + np.array([188.0, 180.0, 170.0], np.float32) * (0.18 * efflor[..., None])

    height = np.where(mortar > 0.5, 0.20 + 0.03 * micro, 0.34 + 0.44 * (edge ** 0.45) - 0.12 * pitting + 0.04 * fine + 0.02 * micro)
    ao = np.where(mortar > 0.5, 0.48, 0.80 + 0.18 * edge - 0.08 * pitting)
    rough = np.clip(0.84 + 0.08 * mortar + 0.04 * fine + 0.05 * pitting, 0.70, 0.98)
    return _save_pbr(out_dir, "brick_wall", rgb, height, ao, rough, normal_strength=3.0)


def generate_orange_wall_panel(out_dir: str, size: int = 1024) -> Image.Image:
    """Weathered deep crimson-vermilion painted plywood backboard (NOT dull orange!)."""
    rng = np.random.default_rng(388207)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    seam = np.clip(1.0 - np.minimum(xx % (size / 2.0), (size / 2.0) - (xx % (size / 2.0))) / 2.6, 0.0, 1.0)
    grain = band(8.0, sx=0.14, sy=1.0)
    fine = band(2.2)
    micro = band(0.95)
    spray_pat = np.clip((band(36.0) - 0.3) * 0.40, 0.0, 1.0)
    scuff = np.clip((band(22.0) - 1.0) * 0.42, 0.0, 1.0)
    bottom_fade = np.clip((yy / size - 0.78) / 0.22, 0.0, 1.0) * 0.35

    base = np.array([176.0, 36.0, 24.0], np.float32)
    shade = 1.0 + 0.05 * grain + 0.03 * fine + 0.02 * micro - 0.24 * seam
    rgb = base[None, None, :] * shade[..., None]
    rgb = rgb * (1.0 - 0.16 * spray_pat[..., None]) + np.array([112.0, 22.0, 16.0], np.float32) * (0.16 * spray_pat[..., None])
    rgb = rgb * (1.0 - 0.28 * scuff[..., None]) + np.array([58.0, 44.0, 38.0], np.float32) * (0.28 * scuff[..., None])
    rgb = rgb * (1.0 - bottom_fade[..., None]) + np.array([34.0, 28.0, 24.0], np.float32) * bottom_fade[..., None]

    # Subtle white spray speckles
    dots = (rng.random((size, size)) > 0.9982).astype(np.float32)
    rgb = rgb * (1.0 - dots[..., None]) + np.array([235.0, 232.0, 226.0], np.float32) * dots[..., None]

    height = 0.54 + 0.02 * grain + 0.015 * fine - 0.26 * seam
    ao = np.clip(0.94 - 0.28 * seam - 0.10 * scuff - 0.15 * bottom_fade, 0.0, 1.0)
    rough = np.clip(0.56 + 0.12 * scuff + 0.08 * spray_pat + 0.04 * fine, 0.46, 0.80)
    return _save_pbr(out_dir, "orange_wall_panel", rgb, height, ao, rough, normal_strength=1.2)


def generate_corrugated_steel(out_dir: str, size: int = 1024) -> Image.Image:
    """Galvanized medium-light grey trapezoidal steel gable cladding (uploaded_media_0 & _6)."""
    rng = np.random.default_rng(388205)
    band = _make_band(rng, size)
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[None, :]
    ribs = 14.0
    rib_wave = np.clip(np.sin(2.0 * math.pi * u * ribs) * 2.2, -1.0, 1.0) * 0.5 + 0.5
    fine = band(2.4)
    micro = band(0.95)
    zinc = band(9.0)

    luma = 128.0 + 36.0 * rib_wave + 5.0 * zinc + 4.0 * fine + 2.5 * micro
    rgb = np.stack([luma * 0.98, luma * 1.00, luma * 1.03], -1)
    height = 0.22 + 0.62 * rib_wave + 0.015 * fine
    ao = np.clip(0.66 + 0.32 * rib_wave, 0.0, 1.0)
    rough = np.clip(0.42 + 0.14 * (1.0 - rib_wave) + 0.04 * fine, 0.28, 0.66)
    metallic = np.full_like(height, 0.78)
    return _save_pbr(out_dir, "corrugated_steel", rgb, height, ao, rough, metallic=metallic, normal_strength=3.0)


def generate_ceiling_white(out_dir: str, size: int = 1024) -> Image.Image:
    """Glossy crinkled/quilted white foil-faced insulation ceiling (Alu/Weiss-Daemmfolie, uploaded_media_0/_4/_6)."""
    rng = np.random.default_rng(388206)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    # Subtle quilted foil seam grid + multi-scale angular crinkle waves catching bright window reflections!
    sx, sy = size / 4.0, size / 4.0
    dx = np.minimum(xx % sx, sx - (xx % sx))
    dy = np.minimum(yy % sy, sy - (yy % sy))
    seam = np.clip(1.0 - np.minimum(dx, dy) / 3.0, 0.0, 1.0)

    crinkle_lo = np.abs(band(52.0)) * 0.55
    crinkle_md = np.abs(band(20.0)) * 0.35
    crinkle_hi = band(7.0) * 0.15
    crinkle = crinkle_lo + crinkle_md + crinkle_hi
    crinkle = (crinkle - crinkle.mean()) / (crinkle.std() + 1e-6)

    luma = 234.0 + 4.5 * crinkle - 20.0 * seam
    rgb = np.stack([luma * 1.00, luma * 1.005, luma * 1.015], -1)
    height = 0.52 + 0.075 * crinkle - 0.26 * seam
    ao = np.clip(0.96 - 0.10 * np.clip(-crinkle, 0.0, 1.0) - 0.22 * seam, 0.0, 1.0)
    # Glossy plastic/foil sheen (0.22..0.38!)
    rough = np.clip(0.28 + 0.06 * np.clip(-crinkle, 0.0, 1.0) + 0.05 * seam, 0.22, 0.39)
    return _save_pbr(out_dir, "ceiling_white", rgb, height, ao, rough, normal_strength=1.55)


def generate_frosted_window(out_dir: str, size: int = 2048) -> Image.Image:
    """Bright glowing frosted daylight industrial factory glass w/ dark slate-grey mullions & X-bracing."""
    rng = np.random.default_rng(388210)
    band = _make_band(rng, size)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    u = xx / size
    v = yy / size
    flute = 0.5 + 0.5 * np.sin(2.0 * math.pi * u * 16.0)
    rib_x = (np.minimum(xx % (size / 8.0), (size / 8.0) - (xx % (size / 8.0))) < 11.0).astype(np.float32)
    main_x = (np.minimum(xx, size - xx) < 28.0).astype(np.float32)
    bar_y = ((np.abs(v - 0.50) < 0.017) | (v < 0.022) | (v > 0.978)).astype(np.float32)

    # Sleek diagonal steel X-bracing struts across bay (iconic Harzroll window detail!)
    diag_dist1 = np.abs(u - v)
    diag_dist2 = np.abs(u - (1.0 - v))
    x_brace = ((diag_dist1 < 0.0085) | (diag_dist2 < 0.0085)).astype(np.float32)
    frame = np.clip(rib_x + main_x + bar_y + x_brace * 0.92, 0.0, 1.0)

    frost = band(5.0)
    grad = 0.90 + 0.10 * (1.0 - v)
    r = (232.0 * grad + 7.0 * flute + 3.0 * frost) * (1.0 - frame) + 46.0 * frame
    g = (242.0 * grad + 7.0 * flute + 3.0 * frost) * (1.0 - frame) + 52.0 * frame
    b = (248.0 * grad + 6.0 * flute + 3.0 * frost) * (1.0 - frame) + 58.0 * frame
    rgb = np.stack([r, g, b], -1)

    height = np.where(frame > 0.5, 0.88, 0.42 + 0.07 * flute)
    ao = np.where(frame > 0.5, 0.56, 0.98)
    rough = np.where(frame > 0.5, 0.46, 0.20)
    metallic = np.where(frame > 0.5, 0.78, 0.0)
    return _save_pbr(out_dir, "frosted_window", rgb, height, ao, rough, metallic=metallic, normal_strength=2.2)


def generate_foam_cubes(out_dir: str, size: int = 1024) -> Image.Image:
    """Natural tumbled/jumbled beige, muted sage-green, khaki-olive & dusty-grey foam blocks & mattress slabs (NO chessboard!)."""
    rng = np.random.default_rng(388208)
    band = _make_band(rng, size)

    # Dark shadowed pit void base
    col_img = Image.new("RGB", (size, size), (42, 44, 40))
    h_img = Image.new("L", (size, size), 28)
    ao_img = Image.new("L", (size, size), 72)

    palette = [
        (194, 188, 168),  # aged beige foam
        (178, 174, 150),  # pale khaki
        (146, 156, 134),  # muted sage-green foam
        (132, 138, 126),  # dusty olive-grey
        (164, 160, 146),  # weathered cream-grey
        (108, 114, 102),  # darker aged foam
    ]
    n_blocks = 120
    for i in range(n_blocks):
        cx = float(rng.uniform(0, size))
        cy = float(rng.uniform(0, size))
        bw = float(rng.uniform(size * 0.085, size * 0.19))
        bh = float(rng.uniform(size * 0.065, size * 0.16))
        ang = float(rng.uniform(0, 360))
        base_c = np.array(palette[int(rng.integers(0, len(palette)))], np.float32) * float(rng.uniform(0.84, 1.12))
        layer_t = i / max(1, n_blocks - 1)
        h_val = int(75 + 160 * layer_t)
        ao_val = int(115 + 125 * layer_t)

        # Render rotated soft-beveled foam slab & stamp with periodic wrapping
        pad = int(max(bw, bh) * 0.85) + 12
        pw = pad * 2
        slab = Image.new("RGBA", (pw, pw), (0, 0, 0, 0))
        sl_h = Image.new("RGBA", (pw, pw), (0, 0, 0, 0))
        sl_a = Image.new("RGBA", (pw, pw), (0, 0, 0, 0))
        ds = ImageDraw.Draw(slab)
        dh = ImageDraw.Draw(sl_h)
        da = ImageDraw.Draw(sl_a)

        rect = [pad - bw * 0.5, pad - bh * 0.5, pad + bw * 0.5, pad + bh * 0.5]
        # Subtle shadowed edge border for depth separation
        c_edge = tuple(int(np.clip(x * 0.62, 0, 255)) for x in base_c) + (255,)
        c_fill = tuple(int(np.clip(x, 0, 255)) for x in base_c) + (255,)
        ds.rounded_rectangle(rect, radius=6, fill=c_edge)
        in_rect = [rect[0] + 5, rect[1] + 5, rect[2] - 5, rect[3] - 5]
        ds.rounded_rectangle(in_rect, radius=4, fill=c_fill)

        # Optional egg-crate dimples on ~28% of slabs (authentic Halberstadt foampit mattresses in uploaded_media_1!)
        if rng.random() < 0.28:
            dimp_c = tuple(int(np.clip(x * 0.72, 0, 255)) for x in base_c) + (220,)
            for gx in np.arange(in_rect[0] + 8, in_rect[2] - 8, 16):
                for gy in np.arange(in_rect[1] + 8, in_rect[3] - 8, 16):
                    ds.ellipse([gx - 4, gy - 4, gx + 4, gy + 4], fill=dimp_c)

        dh.rounded_rectangle(rect, radius=6, fill=(max(30, h_val - 40), max(30, h_val - 40), max(30, h_val - 40), 255))
        dh.rounded_rectangle(in_rect, radius=4, fill=(h_val, h_val, h_val, 255))
        da.rounded_rectangle(rect, radius=6, fill=(max(50, ao_val - 55), max(50, ao_val - 55), max(50, ao_val - 55), 255))
        da.rounded_rectangle(in_rect, radius=4, fill=(ao_val, ao_val, ao_val, 255))

        slab = slab.rotate(ang, resample=Image.Resampling.BILINEAR)
        sl_h = sl_h.rotate(ang, resample=Image.Resampling.BILINEAR)
        sl_a = sl_a.rotate(ang, resample=Image.Resampling.BILINEAR)

        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                px = int(cx + ox - pad)
                py = int(cy + oy - pad)
                if -pw < px < size and -pw < py < size:
                    col_img.paste(slab, (px, py), slab)
                    h_img.paste(sl_h, (px, py), sl_h)
                    ao_img.paste(sl_a, (px, py), sl_a)

    # Open-cell foam pore micro-grain
    pore = band(1.2)
    micro = band(0.6)
    rgb = np.asarray(col_img, dtype=np.float32) + (6.5 * pore + 4.5 * micro)[..., None]
    height = np.asarray(h_img, dtype=np.float32) / 255.0 + 0.04 * pore
    ao = np.asarray(ao_img, dtype=np.float32) / 255.0
    rough = np.clip(0.93 + 0.04 * pore, 0.84, 0.99)
    return _save_pbr(out_dir, "foam_cubes", rgb, height, ao, rough, normal_strength=3.0)


def generate_coping_steel(out_dir: str, size: int = 1024) -> Image.Image:
    """Polished/waxed brushed galvanized steel coping with longitudinal grind scratch lines."""
    rng = np.random.default_rng(388209)
    band = _make_band(rng, size)
    scratch = band(5.0, sx=0.04, sy=1.0)
    fine = band(2.2)
    wax = np.clip((band(22.0) - 1.15) * 0.55, 0.0, 1.0)
    luma = 168.0 + 16.0 * scratch + 6.0 * fine - 32.0 * wax
    rgb = np.stack([luma * 0.99, luma * 1.00, luma * 1.02], -1)
    height = 0.50 + 0.04 * scratch + 0.015 * fine
    ao = np.clip(0.94 - 0.14 * wax, 0.0, 1.0)
    rough = np.clip(0.30 + 0.10 * fine - 0.09 * np.abs(scratch) + 0.10 * wax, 0.16, 0.58)
    metallic = np.full_like(height, 0.88)
    return _save_pbr(out_dir, "coping_steel", rgb, height, ao, rough, metallic=metallic, normal_strength=1.35)


# ---------------------------------------------------------------------------
# Signature Harzroll Reference Murals, Decals & Barn Door
# ---------------------------------------------------------------------------
def generate_harzroll_wall_mural(out_dir: str) -> Image.Image:
    """Panoramic 2048x512 crimson-vermilion north-wall HARZROLL mural (uploaded_media_0, _2.._5)."""
    W, H = 2048, 512
    rng = np.random.default_rng(388220)
    band = _make_band_rect(rng, H, W)

    # Rich crimson-vermilion painted plywood base + weathered sheet seams
    base = np.array([178.0, 34.0, 24.0], np.float32)
    patina = band(38.0) * 0.08 + band(9.0) * 0.04
    rgb = np.clip(base[None, None, :] * (1.0 + patina[..., None]), 0, 255)
    img = Image.fromarray(rgb.astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)

    # Subtle vertical plywood joints
    for jx in range(256, W, 256):
        dr.line([(jx, 0), (jx, H)], fill=(122, 22, 16), width=2)

    # Left-center jagged terracotta-brown Harz mountain peaks with bright white snow caps
    def draw_mountain(cx: int, base_w: int, top_y: int, peak_col=(146, 80, 48)):
        pts = [(cx - base_w // 2, H), (cx, top_y), (cx + base_w // 2, H)]
        dr.polygon(pts, fill=peak_col, outline=(22, 18, 16))
        dr.line(pts, fill=(22, 18, 16), width=5)
        cap_y = top_y + (H - top_y) * 0.34
        lw = base_w * 0.17
        cap = [
            (cx, top_y),
            (cx + lw, cap_y),
            (cx + lw * 0.45, cap_y - 16),
            (cx + lw * 0.05, cap_y + 12),
            (cx - lw * 0.45, cap_y - 14),
            (cx - lw, cap_y),
        ]
        dr.polygon(cap, fill=(242, 240, 236), outline=(24, 20, 18))

    draw_mountain(185, 290, 165, (142, 74, 42))
    draw_mountain(350, 220, 225, (128, 66, 38))
    draw_mountain(1060, 280, 175, (148, 78, 44))
    draw_mountain(1195, 210, 230, (124, 62, 36))

    # Stylized sun/spokes wheel badge far left behind H
    wx, wy = 115, 255
    dr.ellipse([wx - 82, wy - 82, wx + 82, wy + 82], fill=(238, 234, 226), outline=(20, 16, 16), width=10)
    dr.ellipse([wx - 48, wy - 48, wx + 48, wy + 48], fill=(178, 34, 24), outline=(20, 16, 16), width=6)
    for k in range(10):
        a = k * math.pi * 0.2
        dr.line([(wx, wy), (wx + math.cos(a) * 80, wy + math.sin(a) * 80)], fill=(20, 16, 16), width=5)

    # Huge bold stylized black & red "HARZROLL" block lettering with white highlight rim & shadow
    f_big = _load_font(226, style="impact")
    text = "HARZROLL"
    tx, ty = 135, 118
    # Thick black outer drop-shadow
    for ox, oy in ((10, 12), (8, 8), (6, 10), (-4, -4)):
        dr.text((tx + ox, ty + oy), text, fill=(14, 12, 12), font=f_big)
    # Crisp white offset highlight rim
    for ox, oy in ((-3, -3), (3, -3), (-3, 3)):
        dr.text((tx + ox, ty + oy), text, fill=(244, 238, 230), font=f_big)
    # Dark bold black fill with inner red highlight strip via stencil offset
    dr.text((tx, ty), text, fill=(18, 16, 16), font=f_big)
    dr.text((tx + 5, ty + 6), text, fill=(156, 26, 20), font=f_big)
    dr.text((tx, ty), text, fill=(22, 18, 18), font=f_big)
    # Subtle red horizontal slash across center of wordmark for street graffiti character
    dr.polygon([(140, 250), (1055, 224), (1058, 246), (138, 272)], fill=(186, 36, 24))
    dr.text((tx, ty - 2), text, fill=(20, 18, 18), font=f_big, stroke_width=3, stroke_fill=(240, 236, 228))

    # Dramatic high-contrast B&W stencil portrait + red/white/black emblem (Center-Right ~1320..1620)
    px, py = 1430, 252
    dr.ellipse([px - 165, py - 190, px + 165, py + 190], fill=(22, 20, 22))
    dr.polygon([(px + 110, 90), (px + 255, 260), (px + 135, 445), (px + 30, 320)], fill=(242, 240, 236), outline=(18, 16, 16))
    dr.polygon([(px + 125, 160), (px + 220, 260), (px + 145, 390), (px + 90, 290)], fill=(18, 16, 18))
    # Stylized high-contrast face silhouette
    dr.ellipse([px - 92, py - 142, px + 92, py + 128], fill=(230, 228, 222), outline=(18, 16, 16), width=8)
    dr.polygon([(px - 96, py - 60), (px - 60, py - 150), (px + 65, py - 148), (px + 98, py - 45), (px + 62, py - 102), (px - 58, py - 98)], fill=(20, 18, 20))
    # Glasses & stern features
    dr.rectangle([px - 66, py - 48, px - 8, py - 10], outline=(18, 16, 18), width=6, fill=(242, 240, 236))
    dr.rectangle([px + 8, py - 48, px + 66, py - 10], outline=(18, 16, 18), width=6, fill=(242, 240, 236))
    dr.line([(px - 8, py - 32), (px + 8, py - 32)], fill=(18, 16, 18), width=6)
    dr.ellipse([px - 44, py - 35, px - 26, py - 17], fill=(18, 16, 18))
    dr.ellipse([px + 28, py - 35, px + 46, py - 17], fill=(18, 16, 18))
    dr.polygon([(px, py - 24), (px + 14, py + 34), (px - 10, py + 38)], fill=(38, 36, 38))
    dr.line([(px - 36, py + 66), (px + 34, py + 62)], fill=(18, 16, 18), width=7)
    # Suit collar
    dr.polygon([(px - 75, py + 135), (px, py + 235), (px + 75, py + 135)], fill=(240, 238, 232), outline=(18, 16, 18))
    dr.polygon([(px - 16, py + 145), (px + 16, py + 145), (px + 24, py + 240), (px - 24, py + 240)], fill=(18, 16, 18))

    # Golden-blonde pop-art comic face (Far-Right ~1780..1990)
    gx, gy = 1845, 255
    # Flowing golden-blonde hair waves
    dr.ellipse([gx - 120, gy - 165, gx + 125, gy + 165], fill=(224, 186, 78), outline=(22, 18, 16), width=6)
    dr.ellipse([gx - 78, gy - 115, gx + 78, gy + 105], fill=(238, 204, 166), outline=(22, 18, 16), width=5)
    # Blonde bang curl
    dr.polygon([(gx - 90, gy - 65), (gx - 25, gy - 148), (gx + 78, gy - 118), (gx + 92, gy - 25), (gx + 40, gy - 82), (gx - 42, gy - 84)], fill=(232, 194, 84), outline=(22, 18, 16))
    # Eyes & lips
    dr.ellipse([gx - 46, gy - 32, gx - 14, gy - 10], fill=(246, 246, 246), outline=(22, 18, 16), width=3)
    dr.ellipse([gx + 14, gy - 32, gx + 46, gy - 10], fill=(246, 246, 246), outline=(22, 18, 16), width=3)
    dr.ellipse([gx - 35, gy - 28, gx - 21, gy - 14], fill=(64, 118, 152))
    dr.ellipse([gx + 21, gy - 28, gx + 35, gy - 14], fill=(64, 118, 152))
    dr.polygon([(gx - 22, gy + 48), (gx + 22, gy + 48), (gx + 14, gy + 66), (gx - 14, gy + 66)], fill=(198, 52, 46), outline=(22, 18, 16))

    # White spray-paint stars & speckles scattered across crimson backdrop
    for _ in range(140):
        sx = int(rng.integers(10, W - 10))
        sy = int(rng.integers(10, H - 55))
        sr = int(rng.integers(2, 6))
        dr.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(244, 240, 232))

    # Bottom realistic dark tire scuff / wear band
    arr = np.asarray(img, dtype=np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None] / H
    wear = np.clip((yy - 0.80) / 0.20, 0.0, 1.0) * 0.45
    arr = arr * (1.0 - wear[..., None]) + np.array([34.0, 28.0, 24.0], np.float32) * wear[..., None]
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    out.save(os.path.join(out_dir, "harzroll_wall_mural.png"))
    return out


def generate_harzpit_graffiti(out_dir: str) -> Image.Image:
    """1024x1024 RGBA matte black & olive-yellow spray-painted 'HARZ PIT' + heart i-dot + curved arrow (uploaded_media_1)."""
    S = 1024
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)

    f_harz = _load_font(220, style="condensed")
    f_pit = _load_font(165, style="condensed")

    olive = (158, 156, 48, 224)
    charcoal = (24, 24, 22, 232)

    # Clean non-overlapping layout: "HARZ" left-upper (x=42..545), "P i(heart) T" right-lower (x=590..975)
    dr.text((42, 118), "HARZ", fill=olive, font=f_harz, stroke_width=13, stroke_fill=charcoal)
    dr.text((598, 200), "P", fill=olive, font=f_pit, stroke_width=11, stroke_fill=charcoal)
    dr.rectangle([742, 265, 768, 372], fill=olive, outline=charcoal, width=9)
    # Iconic heart-shaped dot on the "i"
    hx, hy = 755, 212
    heart_pts = [
        (hx, hy + 38),
        (hx - 38, hy - 2),
        (hx - 30, hy - 30),
        (hx - 10, hy - 30),
        (hx, hy - 12),
        (hx + 10, hy - 30),
        (hx + 30, hy - 30),
        (hx + 38, hy - 2),
    ]
    dr.polygon(heart_pts, fill=olive)
    dr.line(heart_pts + [heart_pts[0]], fill=charcoal, width=9)
    dr.text((818, 200), "T", fill=olive, font=f_pit, stroke_width=11, stroke_fill=charcoal)

    # Big curved olive-yellow & charcoal arrow pointing down-right into the foam pit!
    arrow_body = [
        (340, 448), (505, 482), (690, 560), (822, 682),
        (865, 636), (928, 808), (748, 782), (784, 734),
        (654, 620), (484, 542), (325, 502),
    ]
    dr.polygon(arrow_body, fill=olive)
    dr.line(arrow_body + [arrow_body[0]], fill=charcoal, width=13)

    # Three downward spray arrows below tip
    for ax in (836, 882, 922):
        dr.line([(ax, 818), (ax, 920)], fill=charcoal, width=8)
        dr.line([(ax - 14, 902), (ax, 924), (ax + 14, 902)], fill=charcoal, width=8)

    # Subtle hand-sprayed weathering specks + soften
    img = img.filter(ImageFilter.GaussianBlur(radius=1.1))
    arr = np.asarray(img, dtype=np.float32)
    rng = np.random.default_rng(388221)
    speck = (rng.random((S, S)) > 0.18).astype(np.float32)
    arr[..., 3] = arr[..., 3] * (0.72 + 0.28 * speck)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    out.save(os.path.join(out_dir, "harzpit_graffiti.png"))
    return out


def generate_harzroll_ramp_stencil(out_dir: str) -> Image.Image:
    """1024x256 RGBA weathered dark-charcoal stenciled HARZROLL logo for spine & kicker lips."""
    W, H = 1024, 256
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    fnt = _load_font(168, style="stencil")
    bb = dr.textbbox((0, 0), "HARZROLL", font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    dr.text(((W - tw) * 0.5 - bb[0], (H - th) * 0.5 - bb[1]), "HARZROLL", fill=(36, 34, 30, 205), font=fnt)
    arr = np.asarray(img, dtype=np.float32)
    rng = np.random.default_rng(388222)
    wear = rng.uniform(0.68, 1.0, (H, W)).astype(np.float32)
    arr[..., 3] *= wear
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    out.save(os.path.join(out_dir, "harzroll_ramp_stencil.png"))
    return out


def generate_harzroll_barn_door(out_dir: str) -> Image.Image:
    """1024x1024 weathered vertical wooden double barn door with brushed steel strap hinges & lintel (uploaded_media_1)."""
    S = 1024
    rng = np.random.default_rng(388223)
    band = _make_band(rng, S)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # Vertical rustic pine boards
    plank_w = S / 14.0
    p_idx = np.floor(xx / plank_w).astype(int)
    dx = np.minimum(xx % plank_w, plank_w - (xx % plank_w))
    gap = (dx < 3.0).astype(np.float32)
    p_var = rng.uniform(0.84, 1.14, 14).astype(np.float32)[p_idx]
    grain = band(8.0, sx=0.08, sy=1.0)
    fine = band(2.4)

    base = np.array([154.0, 118.0, 74.0], np.float32) * p_var[..., None]
    rgb = base * (1.0 + 0.08 * grain + 0.04 * fine)[..., None]
    rgb = rgb * (1.0 - 0.72 * gap[..., None])
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)

    # Center split seam between double doors
    dr.rectangle([S // 2 - 6, 95, S // 2 + 6, S], fill=(28, 22, 18))
    # Grey steel structural lintel beam across the top
    dr.rectangle([0, 0, S, 96], fill=(122, 126, 128), outline=(58, 60, 62), width=4)
    # Brushed steel strap hinges on both doors
    for hy in (210, 540, 860):
        dr.rectangle([18, hy - 14, 150, hy + 14], fill=(176, 180, 184), outline=(52, 54, 56), width=3)
        dr.rectangle([S - 150, hy - 14, S - 18, hy + 14], fill=(176, 180, 184), outline=(52, 54, 56), width=3)
    img.save(os.path.join(out_dir, "harzroll_barn_door.png"))
    return img


def generate_indoor_env_hdri(out_dir: str, width: int = 1024, height: int = 512) -> Image.Image:
    """Cool daylight north window wall + glossy white ceiling bounce + warm birch/brick indoor HDRI."""
    u = np.linspace(0.0, 1.0, width, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, height, endpoint=False, dtype=np.float32)[:, None]
    el = (0.5 - v) * math.pi
    dy = np.sin(el)
    az = u * 2.0 * math.pi

    up = np.clip(dy, 0.0, 1.0)
    dn = np.clip(-dy, 0.0, 1.0)
    wall = np.exp(-((dy / 0.34) ** 2))
    # Bright cool-daylight frosted window strip along one hemisphere (+Z)
    win = np.exp(-(((az - math.pi) / 1.15) ** 2)) * np.exp(-(((dy - 0.16) / 0.24) ** 2))
    lamps = (0.5 + 0.5 * np.cos(az * 6.0)) * np.exp(-(((dy - 0.65) / 0.20) ** 2)) * 38.0

    r = 166.0 * wall + 232.0 * (up ** 0.65) + 142.0 * (dn ** 0.65) + 96.0 * win + lamps * 1.02
    g = 132.0 * wall + 230.0 * (up ** 0.65) + 132.0 * (dn ** 0.65) + 106.0 * win + lamps * 1.00
    b = 112.0 * wall + 228.0 * (up ** 0.65) + 114.0 * (dn ** 0.65) + 116.0 * win + lamps * 0.96

    rgb = np.stack([r, g, b], -1)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    img.save(os.path.join(out_dir, "harzroll_indoor_env.png"))
    return img


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    tiles: List[Tuple[str, Image.Image]] = [
        ("birch_plywood (2K)", generate_birch_plywood(out_dir, 2048)),
        ("plywood_floor (2K)", generate_plywood_floor(out_dir, 2048)),
        ("deck_phenolic (1K)", generate_deck_phenolic(out_dir, 1024)),
        ("raw_wood_side (2K)", generate_raw_wood_side(out_dir, 2048)),
        ("brick_wall (2K)", generate_brick_wall(out_dir, 2048)),
        ("orange_wall_panel (1K)", generate_orange_wall_panel(out_dir, 1024)),
        ("corrugated_steel (1K)", generate_corrugated_steel(out_dir, 1024)),
        ("ceiling_white (1K)", generate_ceiling_white(out_dir, 1024)),
        ("frosted_window (2K)", generate_frosted_window(out_dir, 2048)),
        ("foam_cubes (1K)", generate_foam_cubes(out_dir, 1024)),
        ("coping_steel (1K)", generate_coping_steel(out_dir, 1024)),
        ("harzroll_barn_door", generate_harzroll_barn_door(out_dir)),
    ]
    mural_img = generate_harzroll_wall_mural(out_dir)
    generate_harzpit_graffiti(out_dir)
    generate_harzroll_ramp_stencil(out_dir)
    env_img = generate_indoor_env_hdri(out_dir)

    # Contact sheet preview
    cell, pad, cols = 220, 12, 4
    rows = (len(tiles) + cols - 1) // cols
    W = pad + cols * (cell + pad)
    mural_h = int((W - 2 * pad) * 0.25)
    env_h = int((W - 2 * pad) * 0.24)
    H = 44 + rows * (cell + 24 + pad) + mural_h + 26 + env_h + 30 + pad
    sheet = Image.new("RGB", (W, H), (22, 22, 24))
    draw = ImageDraw.Draw(sheet)
    draw.text((pad, 12), "Harzroll BMX Halle (Halberstadt) - AAA Photo-Matched 2K/1K PBR Suite", fill=(242, 238, 230))
    for i, (label, im) in enumerate(tiles):
        r, c = divmod(i, cols)
        x = pad + c * (cell + pad)
        y = 42 + r * (cell + 24 + pad)
        sheet.paste(im.resize((cell, cell), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle([x, y, x + cell, y + cell], outline=(76, 76, 82))
        draw.text((x + 4, y + cell + 5), label, fill=(224, 220, 212))
    my = 42 + rows * (cell + 24 + pad) + 4
    sheet.paste(mural_img.resize((W - 2 * pad, mural_h), Image.Resampling.LANCZOS), (pad, my))
    draw.rectangle([pad, my, W - pad, my + mural_h], outline=(76, 76, 82))
    draw.text((pad + 4, my + mural_h + 5), "harzroll_wall_mural.png (2048x512 panoramic north-wall mural)", fill=(240, 120, 95))
    ey = my + mural_h + 28
    sheet.paste(env_img.resize((W - 2 * pad, env_h), Image.Resampling.LANCZOS), (pad, ey))
    draw.rectangle([pad, ey, W - pad, ey + env_h], outline=(76, 76, 82))
    draw.text((pad + 4, ey + env_h + 5), "harzroll_indoor_env.png (Cool daylight window + glossy ceiling bounce)", fill=(160, 210, 245))
    sheet.save(os.path.join(out_dir, "textures_preview.png"))
    print(f"[Harzroll Textures] Generated {len(tiles)} PBR sets + 3 decals + mural + HDRI -> {out_dir}")


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
