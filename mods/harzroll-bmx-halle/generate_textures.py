"""Self-contained crisp 1024px HDRP PBR Texture Suite + Indoor Warm Ambient HDRI
for Harzroll BMX Halle (Halberstadt).

Every surface generates 3 matched tileable maps in output/textures/:
  - <name>_albedo.png        (sRGB RGB)
  - <name>_normal.png        (OpenGL/Unity tangent-space Normal Map)
  - <name>_hdrp_maskmap.png  (Linear RGBA: R=Metallic, G=AO, B=Detail, A=Smoothness=1-Roughness)

All materials use crisp high-frequency grain and flat macro heightmaps (avoiding wavy
normal-map hills or blurry clouds learned from earlier maps). Third-party graffiti is
deliberately not reproduced; weathered wood/paint patina captures the warm hall mood.
"""
from __future__ import annotations

import math
import os
import sys
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))

from mesh_utils import height_to_normal, pack_hdrp_mask_map  # noqa: E402

SIZE = 1024


def _make_band(rng: np.random.Generator, size: int = SIZE):
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]

    def band(scale: float, sx: float = 1.0, sy: float = 1.0) -> np.ndarray:
        f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * np.exp(-((f * scale) ** 2))))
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


def generate_birch_plywood(out_dir: str) -> Image.Image:
    """Light blond birch skatepark plywood riding surface (2x2 sheets per tile, subtle screw rows & tire scuffs)."""
    rng = np.random.default_rng(388201)
    band = _make_band(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)

    # 2x2 plywood panel grid (2.44 x 1.22 m sheets at tiling ~0.82)
    sx, sy = SIZE / 2.0, SIZE / 2.0
    dx = np.minimum(xx % sx, sx - (xx % sx))
    dy = np.minimum(yy % sy, sy - (yy % sy))
    seam = (np.minimum(dx, dy) < 1.6).astype(np.float32)
    cell = (np.floor(yy / sy).astype(int) * 2 + np.floor(xx / sx).astype(int)) % 4
    panel_var = np.array([1.012, 0.986, 0.996, 1.006], np.float32)[cell]

    grain = band(6.0, sx=0.12, sy=1.0)
    fine = band(1.4, sx=0.35, sy=1.0)
    micro = band(0.75)
    scuff = np.clip((band(18.0, sx=0.25, sy=1.0) - 1.45) * 0.45, 0.0, 1.0)

    # Countersunk drywall screw dimples along panel borders
    screws = np.zeros((SIZE, SIZE), np.float32)
    for row_y in (18, int(sy) - 18, int(sy) + 18, SIZE - 18):
        for col_x in range(48, SIZE, 96):
            r = np.sqrt((xx - col_x) ** 2 + (yy - row_y) ** 2)
            screws = np.maximum(screws, np.clip(1.0 - r / 3.2, 0.0, 1.0))

    base = np.array([204.0, 192.0, 170.0], np.float32)
    shade = panel_var * (1.0 + 0.022 * grain + 0.015 * fine + 0.012 * micro - 0.12 * scuff - 0.24 * seam - 0.30 * screws)
    rgb = base[None, None, :] * shade[..., None]

    height = 0.54 + 0.012 * grain + 0.014 * fine + 0.010 * micro - 0.28 * seam - 0.20 * screws
    ao = np.clip(0.95 - 0.28 * seam - 0.24 * screws - 0.05 * scuff, 0.0, 1.0)
    rough = np.clip(0.56 + 0.04 * fine + 0.08 * scuff + 0.16 * seam, 0.38, 0.88)
    return _save_pbr(out_dir, "birch_plywood", rgb, height, ao, rough, normal_strength=0.9)


def generate_plywood_floor(out_dir: str) -> Image.Image:
    """Slightly more scuffed light birch/grey-beige indoor hall floor panels with fine rubber marks."""
    rng = np.random.default_rng(388202)
    band = _make_band(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)

    sx, sy = SIZE / 2.0, SIZE / 2.0
    dx = np.minimum(xx % sx, sx - (xx % sx))
    dy = np.minimum(yy % sy, sy - (yy % sy))
    seam = (np.minimum(dx, dy) < 1.8).astype(np.float32)
    cell = (np.floor(yy / sy).astype(int) * 2 + np.floor(xx / sx).astype(int)) % 4
    panel_var = np.array([0.985, 1.015, 1.002, 0.992], np.float32)[cell]

    grain = band(5.5, sx=0.14, sy=1.0)
    fine = band(1.5)
    micro = band(0.75)
    tires = np.clip((band(12.0, sx=0.22, sy=1.0) - 1.35) * 0.48, 0.0, 1.0)

    base = np.array([186.0, 178.0, 162.0], np.float32)
    shade = panel_var * (1.0 + 0.020 * grain + 0.016 * fine + 0.014 * micro - 0.16 * tires - 0.28 * seam)
    rgb = base[None, None, :] * shade[..., None]

    height = 0.54 + 0.010 * grain + 0.015 * fine + 0.012 * micro - 0.30 * seam
    ao = np.clip(0.94 - 0.30 * seam - 0.08 * tires, 0.0, 1.0)
    rough = np.clip(0.62 + 0.05 * fine + 0.10 * tires + 0.14 * seam, 0.44, 0.92)
    return _save_pbr(out_dir, "plywood_floor", rgb, height, ao, rough, normal_strength=0.95)


def generate_raw_wood_side(out_dir: str) -> Image.Image:
    """Darker raw brown plywood/OSB side cladding for ramp flanks, foampit walls & benches."""
    rng = np.random.default_rng(388203)
    band = _make_band(rng)
    grain = band(6.0, sx=0.10, sy=1.0)
    mid = band(18.0)
    fine = band(1.3)
    micro = band(0.70)

    base = np.array([134.0, 112.0, 86.0], np.float32)
    shade = 1.0 + 0.025 * mid + 0.045 * grain + 0.025 * fine + 0.018 * micro
    rgb = base[None, None, :] * shade[..., None]

    height = 0.52 + 0.030 * grain + 0.025 * fine + 0.018 * micro
    ao = np.clip(0.90 + 0.06 * grain, 0.0, 1.0)
    rough = np.clip(0.76 + 0.06 * fine, 0.58, 0.95)
    return _save_pbr(out_dir, "raw_wood_side", rgb, height, ao, rough, normal_strength=1.4)


def generate_brick_wall(out_dir: str) -> Image.Image:
    """Aged warm ochre-brown German industrial brick masonry (matches Harzroll hall left & right walls)."""
    rng = np.random.default_rng(388204)
    band = _make_band(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)

    cols, rows = 8, 22
    cw, ch = SIZE / cols, SIZE / rows
    row = np.floor(yy / ch).astype(int)
    xs = (xx + (row % 2) * (cw * 0.5)) % SIZE
    col = np.floor(xs / cw).astype(int) % cols
    cell = (row * cols + col) % (cols * rows)

    dx = np.minimum(xs % cw, cw - (xs % cw))
    dy = np.minimum(yy % ch, ch - (yy % ch))
    mortar = (np.minimum(dx, dy) < 2.8).astype(np.float32)
    edge = np.clip((np.minimum(dx, dy) - 2.8) / 3.5, 0.0, 1.0)

    brick_luma = rng.uniform(0.76, 1.16, cols * rows).astype(np.float32)[cell]
    brick_warm = rng.uniform(0.90, 1.10, cols * rows).astype(np.float32)[cell]
    fine = band(1.5)
    micro = band(0.7)
    dust = np.clip((band(42.0) - 1.1) * 0.35, 0.0, 1.0)

    r = (132.0 * brick_luma * brick_warm + 7.0 * fine + 5.0 * micro) * (0.90 + 0.10 * edge)
    g = (104.0 * brick_luma + 6.0 * fine + 4.0 * micro) * (0.90 + 0.10 * edge)
    b = (78.0 * brick_luma / brick_warm + 5.0 * fine + 3.0 * micro) * (0.90 + 0.10 * edge)
    rgb = np.stack([r, g, b], -1)
    # Recessed grey-beige lime mortar joints
    m_col = np.array([118.0, 114.0, 106.0], np.float32) + (5.0 * micro)[..., None]
    rgb = rgb * (1.0 - mortar[..., None]) + m_col * mortar[..., None]
    rgb = rgb * (1.0 - 0.14 * dust[..., None]) + np.array([150.0, 144.0, 134.0], np.float32) * (0.14 * dust[..., None])

    height = np.where(mortar > 0.5, 0.22 + 0.02 * micro, 0.32 + 0.42 * (edge ** 0.5) + 0.03 * fine + 0.02 * micro)
    ao = np.where(mortar > 0.5, 0.52, 0.82 + 0.16 * edge)
    rough = np.clip(0.84 + 0.06 * mortar + 0.04 * fine, 0.68, 0.98)
    return _save_pbr(out_dir, "brick_wall", rgb, height, ao, rough, normal_strength=2.8)


def generate_corrugated_steel(out_dir: str) -> Image.Image:
    """Dark industrial vertical ribbed steel wall cladding (Harzroll upper north wall)."""
    rng = np.random.default_rng(388205)
    band = _make_band(rng)
    u = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)[None, :]
    ribs = 18.0
    rib_wave = np.clip(np.sin(2.0 * math.pi * u * ribs) * 1.6, -1.0, 1.0) * 0.5 + 0.5
    fine = band(2.0)
    micro = band(0.75)

    luma = 58.0 + 26.0 * rib_wave + 4.0 * fine + 3.0 * micro
    rgb = np.stack([luma * 0.96, luma * 1.00, luma * 1.02], -1)
    height = 0.25 + 0.55 * rib_wave + 0.015 * fine
    ao = np.clip(0.65 + 0.32 * rib_wave, 0.0, 1.0)
    rough = np.clip(0.48 + 0.12 * (1.0 - rib_wave) + 0.04 * fine, 0.28, 0.78)
    metallic = np.full_like(height, 0.65)
    return _save_pbr(out_dir, "corrugated_steel", rgb, height, ao, rough, metallic=metallic, normal_strength=3.0)


def generate_ceiling_white(out_dir: str) -> Image.Image:
    """Matte off-white suspended acoustic hall ceiling panels."""
    rng = np.random.default_rng(388206)
    band = _make_band(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    step = SIZE / 4.0
    dx = np.minimum(xx % step, step - (xx % step))
    dy = np.minimum(yy % step, step - (yy % step))
    seam = (np.minimum(dx, dy) < 1.5).astype(np.float32)
    fine = band(1.8)
    micro = band(0.75)

    luma = 218.0 + 3.0 * fine + 2.5 * micro - 28.0 * seam
    rgb = np.stack([luma * 1.01, luma * 1.00, luma * 0.97], -1)
    height = 0.55 + 0.012 * fine - 0.22 * seam
    ao = np.clip(0.96 - 0.25 * seam, 0.0, 1.0)
    rough = np.clip(0.86 + 0.04 * fine, 0.72, 0.97)
    return _save_pbr(out_dir, "ceiling_white", rgb, height, ao, rough, normal_strength=0.9)


def generate_orange_wall_panel(out_dir: str) -> Image.Image:
    """Weathered warm burnt-orange painted plywood backboard along the long north wall quarter."""
    rng = np.random.default_rng(388207)
    band = _make_band(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    seam = (np.minimum(xx % (SIZE / 2.0), (SIZE / 2.0) - (xx % (SIZE / 2.0))) < 1.8).astype(np.float32)
    grain = band(6.0, sx=0.14, sy=1.0)
    fine = band(1.6)
    micro = band(0.75)
    scuff = np.clip((band(18.0) - 1.25) * 0.45, 0.0, 1.0)

    # Warm amber-burnt-orange matching the glowing orange backdrop in the Harzroll hall photo (no third-party artwork)
    base = np.array([182.0, 86.0, 30.0], np.float32)
    shade = 1.0 + 0.04 * grain + 0.025 * fine + 0.016 * micro - 0.22 * seam
    rgb = base[None, None, :] * shade[..., None]
    rgb = rgb * (1.0 - 0.24 * scuff[..., None]) + np.array([72.0, 52.0, 38.0], np.float32) * (0.24 * scuff[..., None])

    height = 0.54 + 0.02 * grain + 0.015 * fine - 0.25 * seam
    ao = np.clip(0.93 - 0.26 * seam - 0.08 * scuff, 0.0, 1.0)
    rough = np.clip(0.70 + 0.08 * scuff + 0.04 * fine, 0.50, 0.94)
    return _save_pbr(out_dir, "orange_wall_panel", rgb, height, ao, rough, normal_strength=1.2)


def generate_foam_cubes(out_dir: str) -> Image.Image:
    """High-contrast white, light-grey & charcoal foam pit cubes mosaic."""
    rng = np.random.default_rng(388208)
    band = _make_band(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)

    # Tiled jittered grid of ~10x10 foam cubes with dark crevices
    n = 10
    step = SIZE / n
    gx = np.floor(xx / step).astype(int)
    gy = np.floor(yy / step).astype(int)
    cid = (gy * n + gx) % (n * n)
    dx = np.minimum(xx % step, step - (xx % step))
    dy = np.minimum(yy % step, step - (yy % step))
    d_edge = np.minimum(dx, dy)
    gap = (d_edge < 4.0).astype(np.float32)
    bevel = np.clip((d_edge - 4.0) / 8.0, 0.0, 1.0)

    palette = np.array([222.0, 206.0, 184.0, 148.0, 74.0], np.float32)
    probs = [0.34, 0.24, 0.16, 0.12, 0.14]
    cube_val = rng.choice(palette, size=n * n, p=probs)[cid]
    pore = band(1.0)
    micro = band(0.55)

    luma = cube_val * (0.78 + 0.22 * bevel) + 5.0 * pore + 4.0 * micro
    luma = np.where(gap > 0.5, 28.0 + 4.0 * micro, luma)
    rgb = np.stack([luma * 1.00, luma * 0.995, luma * 0.98], -1)
    height = np.where(gap > 0.5, 0.10, 0.35 + 0.55 * (bevel ** 0.5) + 0.03 * pore)
    ao = np.where(gap > 0.5, 0.25, 0.68 + 0.30 * bevel)
    rough = np.clip(0.92 + 0.04 * pore, 0.80, 0.99)
    return _save_pbr(out_dir, "foam_cubes", rgb, height, ao, rough, normal_strength=3.2)


def generate_frosted_window(out_dir: str) -> Image.Image:
    """Luminous translucent industrial Profilglas / U-glass skylight wall with dark steel mullions."""
    rng = np.random.default_rng(388210)
    band = _make_band(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)

    # 8 vertical glass flutes per bay + heavy dark steel frame mullions
    u = xx / SIZE
    v = yy / SIZE
    flute = 0.5 + 0.5 * np.sin(2.0 * math.pi * u * 16.0)
    # Dark vertical steel ribs every 1/8 tile + main I-beam at tile border + horizontal transom at mid-height
    rib_x = (np.minimum(xx % (SIZE / 8.0), (SIZE / 8.0) - (xx % (SIZE / 8.0))) < 5.5).astype(np.float32)
    main_x = (np.minimum(xx, SIZE - xx) < 16.0).astype(np.float32)
    bar_y = ((np.abs(v - 0.50) < 0.018) | (v < 0.025) | (v > 0.975)).astype(np.float32)
    frame = np.clip(rib_x + main_x + bar_y, 0.0, 1.0)

    frost = band(2.2)
    grad = 0.86 + 0.14 * (1.0 - v)  # slightly brighter near top skylight
    # Bright cool-neutral frosted daylight glass
    r = (212.0 * grad + 8.0 * flute + 4.0 * frost) * (1.0 - frame) + 28.0 * frame
    g = (224.0 * grad + 8.0 * flute + 4.0 * frost) * (1.0 - frame) + 32.0 * frame
    b = (232.0 * grad + 8.0 * flute + 4.0 * frost) * (1.0 - frame) + 36.0 * frame
    rgb = np.stack([r, g, b], -1)

    height = np.where(frame > 0.5, 0.85, 0.42 + 0.08 * flute)
    ao = np.where(frame > 0.5, 0.55, 0.96)
    rough = np.where(frame > 0.5, 0.52, 0.24)
    metallic = np.where(frame > 0.5, 0.72, 0.0)
    return _save_pbr(out_dir, "frosted_window", rgb, height, ao, rough, metallic=metallic, normal_strength=2.2)


def generate_coping_steel(out_dir: str) -> Image.Image:
    """Crisp brushed galvanized steel pipe coping & square flatbar rail."""
    rng = np.random.default_rng(388209)
    band = _make_band(rng)
    scratch = band(4.0, sx=0.05, sy=1.0)
    fine = band(1.8)
    wax = np.clip((band(18.0) - 1.35) * 0.50, 0.0, 1.0)
    luma = 172.0 + 10.0 * scratch + 6.0 * fine - 24.0 * wax
    rgb = np.stack([luma * 0.99, luma * 1.00, luma * 1.02], -1)
    height = 0.50 + 0.03 * scratch + 0.015 * fine
    ao = np.clip(0.94 - 0.10 * wax, 0.0, 1.0)
    rough = np.clip(0.34 + 0.08 * fine - 0.08 * np.abs(scratch), 0.18, 0.65)
    metallic = np.full_like(height, 0.86)
    return _save_pbr(out_dir, "coping_steel", rgb, height, ao, rough, metallic=metallic, normal_strength=1.2)


def generate_indoor_env_hdri(out_dir: str, width: int = 1024, height: int = 512) -> Image.Image:
    """Warm neutral indoor skatehall equirectangular ambient cubemap (ZERO blue sky cast!).

    Provides realistic warm indoor ceiling light + brick/birch bounce for HDRP ambient & reflections.
    """
    u = np.linspace(0.0, 1.0, width, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, height, endpoint=False, dtype=np.float32)[:, None]
    el = (0.5 - v) * math.pi  # +pi/2 zenith (ceiling), 0 horizon (walls), -pi/2 nadir (floor)
    dy = np.sin(el)
    az = u * 2.0 * math.pi

    # Warm white overhead ceiling glow -> warm brick walls -> warm birch floor bounce
    up = np.clip(dy, 0.0, 1.0)
    dn = np.clip(-dy, 0.0, 1.0)
    wall = np.exp(-((dy / 0.35) ** 2))

    # Subtle ceiling lamp hotspots along upper dome
    lamps = (0.5 + 0.5 * np.cos(az * 6.0)) * np.exp(-(((dy - 0.65) / 0.22) ** 2)) * 42.0

    r = 162.0 * wall + 220.0 * (up ** 0.7) + 146.0 * (dn ** 0.6) + lamps * 1.05
    g = 148.0 * wall + 210.0 * (up ** 0.7) + 136.0 * (dn ** 0.6) + lamps * 0.98
    b = 128.0 * wall + 190.0 * (up ** 0.7) + 118.0 * (dn ** 0.6) + lamps * 0.85

    rgb = np.stack([r, g, b], -1)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    img.save(os.path.join(out_dir, "harzroll_indoor_env.png"))
    return img


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    tiles: List[Tuple[str, Image.Image]] = [
        ("birch_plywood", generate_birch_plywood(out_dir)),
        ("plywood_floor", generate_plywood_floor(out_dir)),
        ("raw_wood_side", generate_raw_wood_side(out_dir)),
        ("brick_wall", generate_brick_wall(out_dir)),
        ("corrugated_steel", generate_corrugated_steel(out_dir)),
        ("ceiling_white", generate_ceiling_white(out_dir)),
        ("orange_wall_panel", generate_orange_wall_panel(out_dir)),
        ("frosted_window", generate_frosted_window(out_dir)),
        ("foam_cubes", generate_foam_cubes(out_dir)),
        ("coping_steel", generate_coping_steel(out_dir)),
    ]
    env_img = generate_indoor_env_hdri(out_dir)

    # Contact sheet for instant visual verification
    cell, pad, cols = 220, 12, 3
    rows = (len(tiles) + cols - 1) // cols
    W = pad + cols * (cell + pad)
    env_h = int((W - 2 * pad) * 0.35)
    H = 42 + rows * (cell + 24 + pad) + env_h + 32 + pad
    sheet = Image.new("RGB", (W, H), (22, 22, 24))
    draw = ImageDraw.Draw(sheet)
    draw.text((pad, 12), "Harzroll BMX Halle (Halberstadt) - Self-Contained Indoor PBR Texture Suite", fill=(240, 236, 228))
    for i, (label, im) in enumerate(tiles):
        r, c = divmod(i, cols)
        x = pad + c * (cell + pad)
        y = 40 + r * (cell + 24 + pad)
        sheet.paste(im.resize((cell, cell), Image.LANCZOS), (x, y))
        draw.rectangle([x, y, x + cell, y + cell], outline=(70, 70, 74))
        draw.text((x + 4, y + cell + 5), label, fill=(220, 216, 208))
    ey = 40 + rows * (cell + 24 + pad) + 4
    sheet.paste(env_img.resize((W - 2 * pad, env_h), Image.LANCZOS), (pad, ey))
    draw.rectangle([pad, ey, W - pad, ey + env_h], outline=(70, 70, 74))
    draw.text((pad + 4, ey + env_h + 6), "harzroll_indoor_env.png (Warm neutral indoor HDRI ambient - zero blue cast)", fill=(245, 185, 90))
    sheet.save(os.path.join(out_dir, "textures_preview.png"))
    print(f"[Harzroll Textures] Generated {len(tiles)} PBR sets + warm indoor HDRI -> {out_dir}")


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
