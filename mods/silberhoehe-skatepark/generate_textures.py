"""AAA / Film-Reference PBR Textures, Signage, Autumn Foliage Atlases & Skybox
for Skatepark Silberhoehe (Halle/Saale), matched 1:1 to user_ref01..user_ref05.

Park surfaces (2048 px, UVs are meters x 0.5 -> tiling 1.0 = 2 x 2 m):
- slabs:                       50 x 50 cm weathered German concrete slabs with aggregate grit, damp variation & tire scuffs
- deck_pavers:                 crisp 20 x 10 cm running-bond concrete pavers with beveled chamfers & dusty joints
- paver_bank:                  weathered grey interlocking concrete paver flank banks (user_ref03/04) with deep relief & sand/moss joints
- green_paint:                 weathered municipal meadow-green epoxy concrete paint (~#4B8B46) — ZERO repeating graffiti!
- concrete_weathered:          raw German cast concrete for spine cheeks, curbs, Betonpalisaden, plinths & parapets
- galvanized_steel_aaa:        zinc-spangled & BMX-ground brushed galvanized steel for coping, rails, railings & fence
- grass_autumn:                deep damp autumn park lawn with sparse natural fallen golden-brown leaves
- fallen_leaves:               RGBA alpha-cutout fallen autumn leaf clusters for ramp base toes & berms

DDR Plattenbau & surrounding architecture (2048 px / 1024 px, floor-aligned UVs):
- school_blue_facade:          Halle-Silberhoehe cobalt-blue paneled school (user_ref02/04)
- school_yellow_facade:        warm ochre-yellow stairwell & school accent bay (user_ref02)
- school_yellow_orange_facade: bright mustard-yellow & terracotta-orange Plattenbau school (user_ref01!)
- plattenbau_wbs70_facade:     authentic WBS-70 beige-grey Waschbeton precast slab tower (user_ref03/05 HOTEL Hochhaus!)
- plattenbau_balcony_facade:   WBS-70 recessed loggia/balcony Hochhaus (user_ref05 left!)
- plattenbau_terracotta_facade:4-story terracotta-brown/beige Plattenbau residential block (user_ref05 mid!)
- plaster_facade / hall_facade:German stucco & standing-seam metal sports hall cladding
- hotel_sign:                  crisp blue alpha-cutout rooftop HOTEL sign (JFA-dilated, forward L->R)
- basketball_backboard:        weathered outdoor German streetball backboard
- silberhoehe_autumn_skybox:   2048x1024 equirectangular crisp German autumn partly-overcast daylight sky

Dedicated Silberhoehe autumn branch atlases (derived from shared-foliage 2K Blender bakes without
modifying shared-foliage!):
- autumn_{olive,amber,gold,russet,shrub}_branch_albedo.png (JFA-dilated RGBA cutouts)
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED_FOLIAGE_DIR = os.path.abspath(os.path.join(HERE, "..", "shared-foliage", "output"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from mesh_utils import height_to_normal, pack_hdrp_mask_map  # noqa: E402

PARK_SIZE = 2048
FAC_SIZE = 2048
SMALL_FAC = 1024


def _noise(rng: np.random.Generator, size: int):
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]

    def band(scale: float, sx: float = 1.0, sy: float = 1.0) -> np.ndarray:
        f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * np.exp(-((f * scale) ** 2))))
        return ((n - n.mean()) / (n.std() + 1e-9)).astype(np.float32)

    return band


def _save(out_dir: str, name: str, rgb: np.ndarray, height: np.ndarray, ao: np.ndarray, rough: np.ndarray,
          strength: float, metallic: np.ndarray | None = None) -> None:
    if metallic is None:
        metallic = np.zeros_like(height, dtype=np.float32)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, f"{name}_albedo.png"))
    height_to_normal(np.clip(height, 0, 1).astype(np.float32), strength=strength).save(os.path.join(out_dir, f"{name}_normal.png"))
    pack_hdrp_mask_map(metallic, ao, np.full_like(height, 0.5), rough).save(os.path.join(out_dir, f"{name}_hdrp_maskmap.png"))


def _jfa_dilate_rgba(rgba: np.ndarray, alpha_thresh: int = 24) -> np.ndarray:
    """Jump Flood Algorithm RGB dilation across transparent pixels (zero black/white mip bleed)."""
    h, w, _ = rgba.shape
    mask = rgba[..., 3] >= alpha_thresh
    if not np.any(mask) or np.all(mask):
        return rgba
    yy, xx = np.mgrid[0:h, 0:w].astype(np.int32)
    seed_y = np.where(mask, yy, -1)
    seed_x = np.where(mask, xx, -1)
    step = 1
    while step < max(h, w):
        step <<= 1
    step >>= 1
    offsets = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
    while step >= 1:
        best_y, best_x = seed_y.copy(), seed_x.copy()
        valid = best_y >= 0
        best_d = np.where(valid, (yy - best_y) ** 2 + (xx - best_x) ** 2, 1 << 30).astype(np.int32)
        for ox, oy in offsets:
            ny = np.clip(yy + oy * step, 0, h - 1)
            nx = np.clip(xx + ox * step, 0, w - 1)
            cy, cx = seed_y[ny, nx], seed_x[ny, nx]
            cv = cy >= 0
            cd = (yy - cy) ** 2 + (xx - cx) ** 2
            better = cv & (cd < best_d)
            best_d = np.where(better, cd, best_d)
            best_y = np.where(better, cy, best_y)
            best_x = np.where(better, cx, best_x)
        seed_y, seed_x = best_y, best_x
        step >>= 1
    out = rgba.copy()
    out[..., :3] = rgba[np.clip(seed_y, 0, h - 1), np.clip(seed_x, 0, w - 1), :3]
    return out


def _grid(size: int, cells_x: int, cells_y: int, stagger: bool, joint_px: float, chamfer_px: float):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cw, ch = size / cells_x, size / cells_y
    row = np.floor(yy / ch).astype(int)
    xs = xx + (row % 2) * (cw / 2 if stagger else 0.0)
    col = np.floor(xs / cw).astype(int) % cells_x
    dx = np.minimum(xs % cw, cw - xs % cw)
    dy = np.minimum(yy % ch, ch - yy % ch)
    d = np.minimum(dx, dy)
    cell = row * cells_x + col
    joint = d < joint_px / 2
    edge = np.clip((d - joint_px / 2) / chamfer_px, 0.0, 1.0)
    return cell, joint, edge, dx, dy


def _tire_scuffs(size: int, rng: np.random.Generator, count: int, alpha_max: float = 0.20) -> np.ndarray:
    im = Image.new("L", (size, size), 0)
    dr = ImageDraw.Draw(im)
    for _ in range(count):
        x0 = rng.uniform(0, size)
        y0 = rng.uniform(0, size)
        ang = rng.uniform(0, 2 * np.pi)
        length = rng.uniform(size * 0.08, size * 0.34)
        curv = rng.uniform(-0.45, 0.45)
        pts = []
        for s in range(14):
            t = s / 13.0
            a = ang + curv * t
            pts.append((x0 + np.cos(a) * length * t, y0 + np.sin(a) * length * t))
        w = int(rng.integers(max(2, size // 340), max(4, size // 160)))
        val = int(rng.uniform(35, 110))
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                dr.line([(p[0] + ox, p[1] + oy) for p in pts], fill=val, width=w)
    im = im.filter(ImageFilter.GaussianBlur(size / 850.0))
    return (np.array(im, dtype=np.float32) / 255.0) * alpha_max


# ---------------------------------------------------------------------------------------------
# 1. Park Surfaces (2048 px)
# ---------------------------------------------------------------------------------------------

def slabs(out_dir: str) -> None:
    """Large 50 x 50 cm German concrete slabs (user_ref01/02) with aggregate grit, damp variation & tire streaks."""
    S = PARK_SIZE
    rng = np.random.default_rng(611)
    band = _noise(rng, S)
    cell, joint, edge, _, _ = _grid(S, 4, 4, False, joint_px=8.0, chamfer_px=12.0)  # 4 x 50 cm = 2 m
    per = rng.normal(0.0, 1.0, 16)[cell]
    tint = rng.normal(0.0, 1.0, 16)[cell]
    big, mid, fine, micro = band(240.0), band(56.0), band(11.0), band(2.2)
    white = rng.standard_normal((S, S)).astype(np.float32)
    damp = np.clip((band(145.0) - 0.72) * 0.65, 0.0, 1.0)
    scuff = _tire_scuffs(S, rng, count=26, alpha_max=0.17)
    moss = np.clip((band(34.0) - 0.62) * 0.85, 0, 1) * np.where(joint, 1.0, np.clip(1.0 - edge * 2.4, 0, 1) * 0.35)

    # Neutral cool-warm weathered German outdoor concrete slabs matching user_ref01 & user_ref02
    luma = 164.0 + 6.0 * per + 5.5 * big + 3.8 * mid + 3.4 * fine + 4.2 * micro + 2.8 * white - 20.0 * damp
    luma = luma * (0.85 + 0.15 * (edge ** 0.7))
    luma = luma * (1.0 - scuff * 0.78)
    luma = np.where(joint, 86.0 + 9.0 * micro + 5.0 * white, luma)

    rgb = np.stack([
        luma * 1.008 + 1.8 * tint,
        luma * 0.996 + 0.4 * tint,
        luma * 0.968 - 1.5 * tint,
    ], -1)
    rgb = rgb * (1.0 - moss[..., None] * 0.48) + np.array([86.0, 94.0, 66.0], np.float32) * (moss[..., None] * 0.48)

    height = 0.56 + 0.04 * mid + 0.055 * fine + 0.045 * micro + 0.022 * white
    height = np.where(joint, 0.10 + 0.03 * micro, 0.10 + (height - 0.10) * (edge ** 0.55))
    ao = np.where(joint, 0.46, 0.88 + 0.12 * edge) * (1.0 - 0.16 * scuff)
    # Subtle damp patches lower roughness (glossy sheen under overcast autumn sky!)
    rough = np.clip(0.84 - 0.10 * edge - 0.24 * damp + 0.045 * micro + 0.09 * joint, 0.46, 0.96)
    _save(out_dir, "slabs", rgb, height, ao, rough, strength=3.2)


def deck_pavers(out_dir: str) -> None:
    """Crisp 20 x 10 cm running-bond concrete pavers for decks & raised perimeter footpaths (user_ref04)."""
    S = PARK_SIZE
    rng = np.random.default_rng(612)
    band = _noise(rng, S)
    cell, joint, edge, _, _ = _grid(S, 10, 20, True, joint_px=6.0, chamfer_px=9.0)
    n = 200
    per = rng.normal(0.0, 1.0, n)[cell]
    warm = rng.normal(0.0, 1.0, n)[cell]
    mid, fine, micro = band(52.0), band(12.0), band(2.2)
    white = rng.standard_normal((S, S)).astype(np.float32)
    stain = np.clip((band(120.0) - 0.76) * 0.60, 0, 1)
    moss = np.clip((band(28.0) - 0.66) * 0.95, 0, 1) * np.where(joint, 0.90, np.clip(1.0 - edge * 2.8, 0, 1) * 0.28)

    luma = 148.0 + 11.0 * per + 4.0 * mid + 3.8 * fine + 4.2 * micro + 3.0 * white - 16.0 * stain
    luma = luma * (0.78 + 0.22 * (edge ** 0.65))
    luma = np.where(joint, 72.0 + 8.0 * micro + 5.0 * white, luma)

    rgb = np.stack([
        luma * 1.018 + 3.2 * warm,
        luma * 0.988 + 1.0 * warm,
        luma * 0.945 - 2.4 * warm,
    ], -1)
    rgb = rgb * (1.0 - moss[..., None] * 0.56) + np.array([78.0, 92.0, 58.0], np.float32) * (moss[..., None] * 0.56)

    height = 0.62 + 0.04 * mid + 0.05 * fine + 0.04 * micro + 0.02 * white
    height = np.where(joint, 0.07 + 0.03 * micro, 0.07 + (height - 0.07) * (edge ** 0.60))
    ao = np.where(joint, 0.42, 0.84 + 0.16 * edge)
    rough = np.clip(0.83 + 0.05 * micro - 0.14 * stain + 0.11 * joint, 0.56, 0.96)
    _save(out_dir, "deck_pavers", rgb, height, ao, rough, strength=3.8)


def paver_bank(out_dir: str) -> None:
    """Weathered interlocking grey concrete pavers for the sloped flank banks (user_ref03 & user_ref04).
    Deep sand/moss joints, weathered warm/cool stone variation, subtle down-slope dirt & BMX tire wear."""
    S = PARK_SIZE
    rng = np.random.default_rng(615)
    band = _noise(rng, S)
    # 20 x 10 cm interlocking concrete blocks laid across the slope (Knochenpflaster / Betonsteinpflaster)
    cell, joint, edge, dx, dy = _grid(S, 10, 20, True, joint_px=7.2, chamfer_px=10.5)
    n = 200
    per = rng.normal(0.0, 1.0, n)[cell]
    hue = rng.normal(0.0, 1.0, n)[cell]
    big, mid, fine, micro = band(190.0), band(46.0), band(11.0), band(2.1)
    runoff = band(32.0, sx=1.0, sy=0.08)  # subtle vertical rain/dirt streaks down the bank slope
    white = rng.standard_normal((S, S)).astype(np.float32)
    scuff = _tire_scuffs(S, rng, count=20, alpha_max=0.22)
    damp = np.clip((band(115.0) - 0.75) * 0.55, 0, 1)
    moss = np.clip((band(30.0) - 0.55) * 0.95, 0, 1) * np.where(joint, 0.95, np.clip(1.0 - edge * 2.5, 0, 1) * 0.35)

    # Slightly darker weathered slate-taupe grey matching user_ref03 & user_ref04 flank banks!
    luma = 136.0 + 13.0 * per + 5.5 * big + 4.5 * mid + 4.0 * fine + 4.5 * micro + 3.2 * white - 9.0 * np.clip(runoff, 0, 2) - 15.0 * damp
    luma = luma * (0.76 + 0.24 * (edge ** 0.62))
    luma = luma * (1.0 - scuff * 0.72)
    luma = np.where(joint, 64.0 + 8.0 * micro + 5.0 * white, luma)

    rgb = np.stack([
        luma * 1.015 + 3.8 * hue,
        luma * 0.992 + 1.2 * hue,
        luma * 0.958 - 2.6 * hue,
    ], -1)
    rgb = rgb * (1.0 - moss[..., None] * 0.52) + np.array([74.0, 86.0, 56.0], np.float32) * (moss[..., None] * 0.52)

    height = 0.66 + 0.045 * mid + 0.055 * fine + 0.045 * micro + 0.025 * white
    height = np.where(joint, 0.05 + 0.03 * micro, 0.05 + (height - 0.05) * (edge ** 0.58))
    ao = np.where(joint, 0.38, 0.80 + 0.20 * edge) * (1.0 - 0.14 * scuff)
    rough = np.clip(0.84 + 0.05 * micro - 0.16 * damp - 0.08 * scuff + 0.10 * joint, 0.54, 0.97)
    _save(out_dir, "paver_bank", rgb, height, ao, rough, strength=4.4)


def green_paint(out_dir: str) -> None:
    """Weathered municipal meadow-green epoxy concrete paint (~#4B8B46) — ZERO repeating tiled graffiti!
    Rich rolled epoxy variation, faint concrete slab seam darkening, chalky sun-fading & subtle tire scuffs."""
    S = PARK_SIZE
    rng = np.random.default_rng(613)
    band = _noise(rng, S)
    big, mid, fine, micro = band(260.0), band(64.0), band(14.0), band(2.4)
    roller = band(22.0, sx=0.06, sy=1.0)
    white = rng.standard_normal((S, S)).astype(np.float32)

    # Very faint concrete expansion hairlines (soft enough to never read as a repeating grid!)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    seam_x = np.exp(-((np.minimum(xx % S, S - (xx % S)) / 2.2) ** 2))
    seam_y = np.exp(-((np.minimum(yy % S, S - (yy % S)) / 2.2) ** 2))
    seam = np.clip(np.maximum(seam_x, seam_y), 0.0, 1.0) * 0.35

    # Organic weathered wear (subtle micro-scuffs & edge wear, NOT loud uniform polka-dots)
    wear = np.clip((band(65.0) + 0.55 * band(16.0) - 2.75) * 1.8, 0.0, 0.75)
    chalk = np.clip((band(180.0) - 0.45) * 0.44, 0.0, 1.0)
    damp = np.clip((band(120.0) - 0.68) * 0.48, 0.0, 1.0)
    scuff = _tire_scuffs(S, rng, count=26, alpha_max=0.22)

    # Authentic municipal meadow-green epoxy (~#4B8B46 = RGB 75, 139, 70) matched to user_ref01..05!
    base = np.array([75.0, 139.0, 70.0], np.float32)
    shade = 1.0 + 0.065 * big + 0.038 * mid + 0.022 * roller + 0.018 * fine + 0.015 * micro + 0.010 * white - 0.14 * damp - 0.05 * seam
    paint = base[None, None, :] * shade[..., None]
    # Subtle warm-olive & chalky sun-faded epoxy variation
    paint = paint * (1.0 - chalk[..., None] * 0.22) + np.array([122.0, 158.0, 108.0], np.float32) * (chalk[..., None] * 0.22)
    # Dark rubber tire scuff streaks
    paint = paint * (1.0 - scuff[..., None] * 0.78) + np.array([38.0, 42.0, 36.0], np.float32) * (scuff[..., None] * 0.78)
    # Exposed troweled grey concrete beneath subtle chipped wear patches
    concrete = (156.0 + 8.0 * fine + 6.0 * micro + 4.0 * white)[..., None] * np.array([1.0, 0.99, 0.96], np.float32)
    rgb = paint * (1.0 - wear[..., None]) + concrete * wear[..., None]

    height = 0.55 + 0.035 * fine + 0.030 * micro + 0.020 * roller + 0.018 * white - 0.12 * wear - 0.10 * seam
    ao = np.clip(0.96 - 0.18 * wear - 0.16 * seam - 0.10 * scuff, 0.52, 1.0)
    # Semi-matte weathered epoxy (0.58..0.76), slightly glossier in damp/scuffed areas, rougher on exposed concrete
    rough = np.clip(0.66 + 0.05 * roller + 0.06 * chalk + 0.20 * wear - 0.14 * damp - 0.06 * scuff + 0.08 * seam, 0.48, 0.94)
    _save(out_dir, "green_paint", rgb, height, ao, rough, strength=2.2)


def concrete_weathered(out_dir: str) -> None:
    """Raw weathered German cast concrete for spine side cheeks, hubba sides, curbs, Betonpalisaden & plinths."""
    S = PARK_SIZE
    rng = np.random.default_rng(617)
    band = _noise(rng, S)
    big, mid, fine, micro = band(200.0), band(48.0), band(10.0), band(2.0)
    streaks = band(28.0, sx=1.0, sy=0.10)
    white = rng.standard_normal((S, S)).astype(np.float32)
    pores = np.clip((band(4.5) - 2.0) * 1.5, 0.0, 1.0)
    stain = np.clip((band(115.0) - 0.70) * 0.55, 0.0, 1.0)

    luma = 148.0 + 9.0 * big + 6.0 * mid + 4.5 * fine + 4.5 * micro + 3.0 * white - 10.0 * np.clip(streaks, 0, 2) - 18.0 * stain - 28.0 * pores
    rgb = np.stack([luma * 1.01, luma * 0.995, luma * 0.965], -1)
    height = 0.58 + 0.05 * mid + 0.055 * fine + 0.04 * micro + 0.025 * white - 0.25 * pores
    ao = np.clip(0.92 - 0.24 * pores - 0.10 * stain, 0.48, 1.0)
    rough = np.clip(0.84 + 0.05 * micro - 0.12 * stain + 0.08 * pores, 0.62, 0.97)
    _save(out_dir, "concrete_weathered", rgb, height, ao, rough, strength=2.8)


def galvanized_steel_aaa(out_dir: str) -> None:
    """Brushed & zinc-spangled galvanized steel with BMX grind polish sheen (coping, rails, railings, fence)."""
    S = 1024
    rng = np.random.default_rng(619)
    band = _noise(rng, S)
    spangle = band(18.0)
    brush = band(16.0, sx=0.04, sy=1.0)
    fine = band(3.5)
    oxide = np.clip((band(72.0) - 0.45) * 0.65, 0.0, 1.0)
    polish = np.clip((band(36.0, sx=0.12, sy=1.0) - 0.35) * 0.85, 0.0, 1.0)

    luma = 178.0 + 12.0 * spangle + 10.0 * brush + 5.0 * fine - 24.0 * oxide + 26.0 * polish
    rgb = np.stack([luma * 0.98, luma * 1.00, luma * 1.02], -1)
    height = 0.52 + 0.03 * spangle + 0.045 * brush + 0.025 * fine
    ao = np.clip(0.94 - 0.14 * oxide, 0.68, 1.0)
    rough = np.clip(0.42 + 0.16 * oxide - 0.22 * polish + 0.04 * spangle, 0.18, 0.66)
    metallic = np.clip(0.90 - 0.16 * oxide + 0.06 * polish, 0.65, 0.98)
    _save(out_dir, "galvanized_steel_aaa", rgb, height, ao, rough, strength=1.8, metallic=metallic)


def grass_autumn(out_dir: str) -> None:
    """Deep damp German autumn park turf with sparse fallen amber/brown leaves (user_ref03 right & user_ref04)."""
    S = PARK_SIZE
    rng = np.random.default_rng(625)
    band = _noise(rng, S)
    big, mid, fine, micro = band(220.0), band(42.0), band(8.0), band(1.8)
    blades = band(3.2, sx=1.8, sy=0.7)
    white = rng.standard_normal((S, S)).astype(np.float32)

    # Rich deep olive-moss late-October grass (NOT neon summer green!)
    thatch = np.clip((band(65.0) - 0.45) * 0.55, 0.0, 1.0)
    grass_rgb = np.stack([
        62.0 + 8.0 * big + 6.0 * mid + 7.0 * fine + 6.0 * blades + 4.0 * white,
        88.0 + 10.0 * big + 8.0 * mid + 9.0 * fine + 8.0 * blades + 4.0 * white,
        38.0 + 5.0 * big + 4.0 * mid + 4.5 * fine + 3.5 * blades + 3.0 * white,
    ], -1)
    dry_rgb = np.array([96.0, 84.0, 48.0], np.float32)
    rgb = grass_rgb * (1.0 - thatch[..., None] * 0.38) + dry_rgb * (thatch[..., None] * 0.38)

    # Scatter subtle fallen autumn leaves organically into the lawn texture (sparse so tiling never looks stamped!)
    leaf_img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(leaf_img, "RGBA")
    leaf_h = np.zeros((S, S), np.float32)
    h_img = Image.new("L", (S, S), 0)
    hdr = ImageDraw.Draw(h_img)
    palette = [
        (168, 96, 36, 215), (144, 72, 28, 210), (192, 134, 42, 205),
        (122, 68, 32, 215), (176, 114, 38, 200), (104, 62, 28, 205),
    ]
    for _ in range(420):
        lx = rng.uniform(0, S)
        ly = rng.uniform(0, S)
        ang = rng.uniform(0, 2 * math.pi)
        rl = rng.uniform(11.0, 24.0)
        rw = rl * rng.uniform(0.45, 0.72)
        col = palette[int(rng.integers(0, len(palette)))]
        pts = []
        for k in range(8):
            a = k * (2 * math.pi / 8)
            r_mod = 1.0 + 0.18 * math.sin(a * 3.0)
            px = math.cos(a) * rl * r_mod
            py = math.sin(a) * rw * r_mod
            rx = px * math.cos(ang) - py * math.sin(ang)
            ry = px * math.sin(ang) + py * math.cos(ang)
            pts.append((lx + rx, ly + ry))
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                if -40 <= lx + ox <= S + 40 and -40 <= ly + oy <= S + 40:
                    sp = [(p[0] + ox, p[1] + oy) for p in pts]
                    dr.polygon(sp, fill=col)
                    hdr.polygon(sp, fill=180)

    rgb = np.array(leaf_img, dtype=np.float32)
    leaf_h = np.array(h_img, dtype=np.float32) / 255.0
    height = 0.48 + 0.08 * fine + 0.12 * blades + 0.05 * micro + 0.18 * leaf_h
    ao = np.clip(0.84 + 0.14 * blades + 0.08 * leaf_h - 0.10 * thatch, 0.55, 1.0)
    rough = np.clip(0.88 + 0.05 * micro - 0.10 * leaf_h, 0.72, 0.97)
    _save(out_dir, "grass_autumn", rgb, height, ao, rough, strength=3.4)


def fallen_leaves(out_dir: str) -> None:
    """RGBA alpha-cutout wispy fallen autumn leaf drift strip (fades softly to 0% density at u=0 and u=1!)."""
    S = 1024
    rng = np.random.default_rng(629)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    h_im = Image.new("L", (S, S), 0)
    dr = ImageDraw.Draw(im, "RGBA")
    hdr = ImageDraw.Draw(h_im)

    pal = [
        (178, 108, 38), (152, 82, 30), (196, 146, 48), (128, 72, 32),
        (162, 118, 44), (114, 68, 32), (144, 100, 40), (102, 86, 40),
    ]
    # Sparse natural drifts concentrated along center-left (u in 0.12..0.82), fading gently to ZERO at edges u=0,1!
    centers = [(rng.uniform(S * 0.18, S * 0.72), rng.uniform(0, S), rng.uniform(55, 135)) for _ in range(16)]
    for _ in range(420):
        cx, cy, rad = centers[int(rng.integers(0, len(centers)))]
        lx = float(np.clip(cx + rng.normal(0, rad * 0.50), S * 0.05, S * 0.94))
        # Taper leaf probability smoothly near horizontal edges u=0 & u=1 so no straight rectangular edge ever appears!
        edge_d = min(lx / S, 1.0 - lx / S)
        if rng.random() > min(1.0, edge_d / 0.22):
            continue
        ly = (cy + rng.normal(0, rad * 0.75)) % S
        ang = rng.uniform(0, 2 * math.pi)
        rl = rng.uniform(10.0, 21.0)
        rw = rl * rng.uniform(0.42, 0.64)
        base_c = pal[int(rng.integers(0, len(pal)))]
        jit = rng.uniform(0.86, 1.14)
        col = tuple(int(np.clip(c * jit, 0, 255)) for c in base_c) + (255,)
        vein_c = tuple(int(np.clip(c * 0.68, 0, 255)) for c in base_c) + (255,)
        # Smooth organic pointed broadleaf contour (20 vertices -> natural birch/beech/oak leaf, NO blocky wedges!)
        pts = []
        for k in range(20):
            a = k * (2 * math.pi / 20)
            # Pointed tip at a=0, rounded base at a=pi, subtle organic leaf lobe ripple
            ca, sa = math.cos(a), math.sin(a)
            taper = 0.78 + 0.22 * (1.0 - abs(ca))
            lobe = 1.0 + 0.08 * math.sin(a * 5.0)
            px = ca * rl
            py = sa * rw * taper * lobe
            rx = px * math.cos(ang) - py * math.sin(ang)
            ry = px * math.sin(ang) + py * math.cos(ang)
            pts.append((lx + rx, ly + ry))
        hval = int(rng.integers(120, 235))
        # Tile cleanly vertically (oy), keep horizontally bounded inside [0, S] so edges stay wispy & soft!
        for oy in (-S, 0, S):
            if -35 <= ly + oy <= S + 35:
                sp = [(p[0], p[1] + oy) for p in pts]
                dr.polygon(sp, fill=col)
                p_a = (lx - math.cos(ang) * rl * 0.72, ly + oy - math.sin(ang) * rl * 0.72)
                p_b = (lx + math.cos(ang) * rl * 0.72, ly + oy + math.sin(ang) * rl * 0.72)
                dr.line([p_a, p_b], fill=vein_c, width=1)
                hdr.polygon(sp, fill=hval)

    rgba = _jfa_dilate_rgba(np.array(im, dtype=np.uint8), alpha_thresh=30)
    Image.fromarray(rgba, "RGBA").save(os.path.join(out_dir, "fallen_leaves_albedo.png"))
    height = np.array(h_im, dtype=np.float32) / 255.0
    height_to_normal(height, strength=2.6).save(os.path.join(out_dir, "fallen_leaves_normal.png"))
    pack_hdrp_mask_map(np.zeros_like(height), 0.76 + 0.24 * height, np.full_like(height, 0.5),
                       np.full_like(height, 0.78, np.float32)).save(os.path.join(out_dir, "fallen_leaves_hdrp_maskmap.png"))


# ---------------------------------------------------------------------------------------------
# 2. DDR Plattenbau Schools & WBS-70 Hochhaus 2K PBR Facades (user_ref01, 02, 03, 05!)
# ---------------------------------------------------------------------------------------------

def _draw_window(rgb: np.ndarray, height: np.ndarray, ao: np.ndarray, rough: np.ndarray,
                 x0: int, y0: int, x1: int, y1: int, panes_x: int, panes_y: int,
                 rng: np.random.Generator, frame_col=(236, 236, 232), sill_col=(186, 184, 178),
                 drip_weathering: bool = True) -> None:
    S = rgb.shape[0]
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(S, x1), min(S, y1)
    if x1 <= x0 + 10 or y1 <= y0 + 10:
        return
    # Deep recessed shadow reveal around window frame
    rev = max(4, (x1 - x0) // 28)
    rgb[y0:y1, x0:x1] = (40, 45, 50)
    height[y0:y1, x0:x1] = 0.14
    ao[y0:y1, x0:x1] = 0.42
    rough[y0:y1, x0:x1] = 0.70

    # Crisp PVC/painted white window frame
    fw = max(5, (x1 - x0) // 24)
    fx0, fy0, fx1, fy1 = x0 + rev, y0 + rev, x1 - rev, y1 - rev
    rgb[fy0:fy1, fx0:fx1] = frame_col
    height[fy0:fy1, fx0:fx1] = 0.44
    ao[fy0:fy1, fx0:fx1] = 0.88
    rough[fy0:fy1, fx0:fx1] = 0.42

    # Multi-pane reflective glass with natural overcast autumn sky reflection + curtains/blinds depth!
    gx0, gy0, gx1, gy1 = fx0 + fw, fy0 + fw, fx1 - fw, fy1 - fw
    pw = (gx1 - gx0) / panes_x
    ph = (gy1 - gy0) / panes_y
    for iy in range(panes_y):
        for ix in range(panes_x):
            px0 = int(gx0 + ix * pw + (fw * 0.45 if ix > 0 else 0))
            px1 = int(gx0 + (ix + 1) * pw - (fw * 0.45 if ix < panes_x - 1 else 0))
            py0 = int(gy0 + iy * ph + (fw * 0.45 if iy > 0 else 0))
            py1 = int(gy0 + (iy + 1) * ph - (fw * 0.45 if iy < panes_y - 1 else 0))
            if px1 <= px0 + 2 or py1 <= py0 + 2:
                continue
            h_p = py1 - py0
            # Realistic overcast sky top-to-bottom reflection gradient + interior room tone
            grad = np.linspace(1.38, 0.68, h_p, dtype=np.float32)[:, None, None]
            sky_refl = np.array([108.0, 118.0, 128.0], np.float32) * rng.uniform(0.75, 1.12)
            room_dark = np.array([34.0, 42.0, 50.0], np.float32) * rng.uniform(0.72, 1.25)
            pane = (room_dark * 0.58 + sky_refl * 0.42)[None, None, :] * grad

            blind_roll = rng.random()
            if blind_roll < 0.28:
                # Subtle roller blind or half curtain
                bh = int(h_p * rng.uniform(0.30, 0.68))
                curtain = np.array([188.0, 184.0, 174.0], np.float32) * rng.uniform(0.88, 1.06)
                pane[:bh] = pane[:bh] * 0.32 + curtain * 0.68
            elif blind_roll < 0.48:
                # Sheer white German lace curtain (Gardinen!)
                curtain = np.array([178.0, 178.0, 174.0], np.float32)
                pane = pane * 0.56 + curtain * 0.44
            elif blind_roll < 0.56:
                # Warm soft lit classroom/room glow
                pane = pane * 0.52 + np.array([186.0, 166.0, 128.0], np.float32) * 0.48

            rgb[py0:py1, px0:px1] = np.clip(pane, 0, 255)
            height[py0:py1, px0:px1] = 0.22
            ao[py0:py1, px0:px1] = 0.92
            rough[py0:py1, px0:px1] = 0.10  # crisp glossy reflective window glass!

    # Protruding concrete/aluminum window sill + shadow underside
    sill_h = max(8, S // 130)
    sy1 = min(S, y1 + sill_h)
    sx0, sx1 = max(0, x0 - 6), min(S, x1 + 6)
    rgb[y1:sy1, sx0:sx1] = sill_col
    height[y1:sy1, sx0:sx1] = 0.80
    ao[y1:sy1, sx0:sx1] = 0.92
    rough[y1:sy1, sx0:sx1] = 0.52
    # Shadow + rain weathering drip directly under sill
    if drip_weathering and sy1 + 26 < S:
        drip_h = min(28, S - sy1)
        fade = np.linspace(0.76, 1.0, drip_h, dtype=np.float32)[:, None, None]
        rgb[sy1:sy1 + drip_h, sx0:sx1] *= fade
        ao[sy1:sy1 + drip_h, sx0:sx1] *= np.linspace(0.68, 1.0, drip_h, dtype=np.float32)[:, None]


def _school_facade(out_dir: str, name: str, base_rgb, trim_rgb, seed: int,
                   orange_bay: bool = False, trim_band_ratio: float = 0.07) -> None:
    """2048px 1 floor x 3 classroom window bays matching Halle-Silberhoehe schools (user_ref01 & user_ref02)."""
    S = FAC_SIZE
    rng = np.random.default_rng(seed)
    band = _noise(rng, S)
    big, mid, fine = band(120.0), band(42.0), band(6.0)

    rgb = np.broadcast_to(np.array(base_rgb, np.float32)[None, None, :], (S, S, 3)).copy()
    rgb *= (0.95 + 0.045 * big[..., None] + 0.03 * mid[..., None] + 0.02 * fine[..., None])
    height = np.full((S, S), 0.64, np.float32) + 0.018 * fine
    ao = np.full((S, S), 0.96, np.float32)
    rough = np.full((S, S), 0.56, np.float32) + 0.04 * fine

    # Authentic terracotta-orange accent stairwell/spandrel bay on the yellow-orange school (user_ref01!)
    if orange_bay:
        orange = np.array([218.0, 108.0, 44.0], np.float32)
        ox0, ox1 = int(S * 0.66), int(S * 0.84)
        rgb[:, ox0:ox1] = orange[None, None, :] * (0.95 + 0.04 * big[:, ox0:ox1, None] + 0.03 * mid[:, ox0:ox1, None])
        # Subtle orange spandrel highlight under bay 1 window too
        rgb[int(S * 0.78):int(S * 0.96), int(S * 0.34):int(S * 0.64)] = (
            orange[None, None, :] * (0.95 + 0.04 * mid[int(S * 0.78):int(S * 0.96), int(S * 0.34):int(S * 0.64), None])
        )

    # Crisp precast concrete panel grid seams (authentic DDR Plattenbau school cladding!)
    for px in range(0, S, S // 12):
        rgb[:, px:px + 4] *= 0.78
        height[:, px:px + 4] = 0.44
        ao[:, px:px + 4] = 0.72
    for py in (0, int(S * 0.21), int(S * 0.77), S - 5):
        rgb[py:py + 5, :] *= 0.76
        height[py:py + 5, :] = 0.42
        ao[py:py + 5, :] = 0.70

    # Clean architectural horizontal sill/fascia accent trim band
    if trim_band_ratio > 0:
        ty0 = int(S * (0.94 - trim_band_ratio))
        ty1 = int(S * 0.94)
        rgb[ty0:ty1, :] = np.array(trim_rgb, np.float32)[None, None, :] * (0.96 + 0.03 * mid[ty0:ty1, :, None])
        height[ty0:ty1, :] = 0.70

    # 3 crisp wide classroom window bays
    bay_w = S // 3
    for b in range(3):
        bx0 = b * bay_w + 56
        bx1 = (b + 1) * bay_w - 56
        _draw_window(rgb, height, ao, rough, bx0, int(S * 0.25), bx1, int(S * 0.73), 3, 2, rng)

    _save(out_dir, name, rgb, height, ao, rough, strength=2.8)


def plattenbau_wbs70_facade(out_dir: str) -> None:
    """2048px authentic DDR WBS-70 beige-grey Waschbeton precast slab tower (user_ref03 & user_ref05 HOTEL Hochhaus!)."""
    S = FAC_SIZE
    rng = np.random.default_rng(641)
    band = _noise(rng, S)
    big, mid, fine, micro = band(150.0), band(40.0), band(8.0), band(2.2)

    # Warm weathered exposed-aggregate precast concrete (exact tone from user_ref03 & user_ref05!)
    base = np.array([156.0, 149.0, 138.0], np.float32)
    rgb = base[None, None, :] * (0.93 + 0.055 * big[..., None] + 0.035 * mid[..., None] + 0.03 * fine[..., None] + 0.02 * micro[..., None])
    height = np.full((S, S), 0.64, np.float32) + 0.035 * fine + 0.02 * micro
    ao = np.full((S, S), 0.94, np.float32)
    rough = np.full((S, S), 0.86, np.float32) + 0.045 * micro

    # Iconic WBS-70 horizontal & vertical precast slab joint grid (2 floors x 3 panel bays)
    bay_w = S // 3
    fl_h = S // 2
    for fl in range(2):
        for b in range(3):
            y0, y1 = fl * fl_h, (fl + 1) * fl_h
            x0, x1 = b * bay_w, (b + 1) * bay_w
            # Authentic subtle per-slab concrete batch shift
            rgb[y0:y1, x0:x1] *= rng.uniform(0.955, 1.045)
            # Alternating wide double-casement living window & narrower kitchen/room window (exact match to user_ref03!)
            if b == 1:
                _draw_window(rgb, height, ao, rough, x0 + 96, y0 + 180, x1 - 96, y1 - 240, 2, 1, rng)
            elif b == 0:
                _draw_window(rgb, height, ao, rough, x0 + 54, y0 + 180, x0 + 380, y1 - 240, 2, 1, rng)
                _draw_window(rgb, height, ao, rough, x0 + 440, y0 + 180, x1 - 54, y1 - 240, 1, 1, rng)
            else:
                _draw_window(rgb, height, ao, rough, x0 + 54, y0 + 180, x0 + 240, y1 - 240, 1, 1, rng)
                _draw_window(rgb, height, ao, rough, x0 + 300, y0 + 180, x1 - 54, y1 - 240, 2, 1, rng)

    # Deep dark precast mortar expansion seams between concrete slabs
    for px in (0, bay_w, 2 * bay_w, S - 10):
        rgb[:, px:px + 10] *= 0.62
        height[:, px:px + 10] = 0.26
        ao[:, px:px + 10] = 0.56
    for py in (0, fl_h, S - 10):
        rgb[py:py + 10, :] *= 0.60
        height[py:py + 10, :] = 0.24
        ao[py:py + 10, :] = 0.54

    _save(out_dir, "plattenbau_wbs70_facade", rgb, height, ao, rough, strength=3.0)


def plattenbau_balcony_facade(out_dir: str) -> None:
    """2048px WBS-70 recessed loggia/balcony Hochhaus (user_ref05 left Hochhaus & north slabs)."""
    S = FAC_SIZE
    rng = np.random.default_rng(642)
    band = _noise(rng, S)
    big, mid, fine, micro = band(150.0), band(42.0), band(8.0), band(2.2)

    base = np.array([154.0, 148.0, 138.0], np.float32)
    rgb = base[None, None, :] * (0.93 + 0.055 * big[..., None] + 0.035 * mid[..., None] + 0.03 * fine[..., None])
    height = np.full((S, S), 0.64, np.float32) + 0.03 * fine
    ao = np.full((S, S), 0.94, np.float32)
    rough = np.full((S, S), 0.85, np.float32) + 0.04 * micro

    bay_w = S // 3
    fl_h = S // 2
    for fl in range(2):
        for b in range(3):
            y0, y1 = fl * fl_h, (fl + 1) * fl_h
            x0, x1 = b * bay_w, (b + 1) * bay_w
            rgb[y0:y1, x0:x1] *= rng.uniform(0.955, 1.045)
            if b == 1:
                # Deeply shadowed recessed loggia bay + crisp white concrete balcony parapet (user_ref05 left!)
                lx0, lx1 = x0 + 42, x1 - 42
                ly0, ly1 = y0 + 58, y1 - 44
                rgb[ly0:ly1, lx0:lx1] *= 0.44
                height[ly0:ly1, lx0:lx1] = 0.16
                ao[ly0:ly1, lx0:lx1] = 0.40
                # Interior shadowed balcony door + window
                _draw_window(rgb, height, ao, rough, lx0 + 48, ly0 + 36, lx1 - 48, ly1 - 210, 2, 2, rng, drip_weathering=False)
                # Crisp pale white-grey precast balcony railing front
                parapet_col = (214, 212, 206) if fl == 0 else (202, 206, 208)
                py_top = ly1 - 220
                rgb[py_top:ly1, lx0:lx1] = parapet_col
                rgb[py_top:ly1, lx0:lx1] *= (0.96 + 0.04 * fine[py_top:ly1, lx0:lx1, None])
                height[py_top:ly1, lx0:lx1] = 0.84
                ao[py_top:ly1, lx0:lx1] = 0.92
                rough[py_top:ly1, lx0:lx1] = 0.68
                # Dark metallic handrail bar & shadowed gap above parapet
                rgb[py_top - 28:py_top - 12, lx0:lx1] = (74, 78, 82)
                height[py_top - 28:py_top - 12, lx0:lx1] = 0.88
            else:
                _draw_window(rgb, height, ao, rough, x0 + 88, y0 + 185, x1 - 88, y1 - 245, 2, 1, rng)

    for px in (0, bay_w, 2 * bay_w, S - 10):
        rgb[:, px:px + 10] *= 0.62
        height[:, px:px + 10] = 0.26
        ao[:, px:px + 10] = 0.56
    for py in (0, fl_h, S - 10):
        rgb[py:py + 10, :] *= 0.60
        height[py:py + 10, :] = 0.24
        ao[py:py + 10, :] = 0.54

    _save(out_dir, "plattenbau_balcony_facade", rgb, height, ao, rough, strength=3.0)


def plattenbau_terracotta_facade(out_dir: str) -> None:
    """1024px 4-story terracotta-brown/beige DDR Plattenbau block (user_ref05 center-left behind trees!)."""
    S = SMALL_FAC
    rng = np.random.default_rng(643)
    band = _noise(rng, S)
    big, mid, fine = band(90.0), band(28.0), band(4.0)

    # Warm reddish-brown/terracotta panels with pale beige horizontal spandrel strips
    base = np.array([154.0, 96.0, 74.0], np.float32)
    rgb = base[None, None, :] * (0.93 + 0.055 * big[..., None] + 0.035 * mid[..., None] + 0.025 * fine[..., None])
    height = np.full((S, S), 0.64, np.float32) + 0.025 * fine
    ao = np.full((S, S), 0.95, np.float32)
    rough = np.full((S, S), 0.78, np.float32) + 0.04 * fine

    # Pale beige horizontal ribbon band at floor line
    rgb[int(S * 0.78):int(S * 0.96), :] = np.array([204.0, 198.0, 188.0], np.float32) * (0.95 + 0.04 * mid[int(S * 0.78):int(S * 0.96), :, None])
    height[int(S * 0.78):int(S * 0.96), :] = 0.70

    for px in range(0, S, S // 6):
        rgb[:, px:px + 4] *= 0.76
        height[:, px:px + 4] = 0.44
        ao[:, px:px + 4] = 0.72

    bay_w = S // 3
    for b in range(3):
        _draw_window(rgb, height, ao, rough, b * bay_w + 32, int(S * 0.22), (b + 1) * bay_w - 32, int(S * 0.74), 3, 1, rng)

    _save(out_dir, "plattenbau_terracotta_facade", rgb, height, ao, rough, strength=2.6)


def plaster_facade(out_dir: str) -> None:
    S = SMALL_FAC
    rng = np.random.default_rng(650)
    band = _noise(rng, S)
    big, mid, fine = band(90.0), band(28.0), band(2.8)

    base = np.array([216.0, 210.0, 196.0], np.float32)
    rgb = base[None, None, :] * (0.94 + 0.05 * big[..., None] + 0.025 * mid[..., None] + 0.02 * fine[..., None])
    height = np.full((S, S), 0.60, np.float32) + 0.03 * fine
    ao = np.full((S, S), 0.95, np.float32)
    rough = np.full((S, S), 0.86, np.float32) + 0.04 * fine

    rgb[S - 18:S, :] *= 0.86
    height[S - 18:S, :] = 0.72
    bay_w = S // 3
    for b in range(3):
        _draw_window(rgb, height, ao, rough, b * bay_w + 72, int(S * 0.24), (b + 1) * bay_w - 72, int(S * 0.72), 2, 1, rng)

    _save(out_dir, "plaster_facade", rgb, height, ao, rough, strength=2.4)


def hall_facade(out_dir: str) -> None:
    S = SMALL_FAC
    rng = np.random.default_rng(660)
    xx = np.arange(S, dtype=np.float32)[None, :]
    rib = np.broadcast_to(0.5 + 0.5 * np.sin(xx * (2.0 * np.pi / 16.0)), (S, S)).copy()
    band = _noise(rng, S)
    mid = band(75.0)

    base = np.array([196.0, 200.0, 204.0], np.float32)
    rgb = base[None, None, :] * (0.92 + 0.07 * rib[..., None] + 0.04 * mid[..., None])
    height = 0.45 + 0.22 * rib
    ao = 0.82 + 0.16 * rib
    rough = np.full((S, S), 0.48, np.float32)
    metal = np.full((S, S), 0.40, np.float32)

    p_y = int(S * 0.84)
    rgb[p_y:, :] = np.array([136.0, 134.0, 130.0], np.float32) * (0.94 + 0.06 * mid[p_y:, :, None])
    height[p_y:, :] = 0.65
    rough[p_y:, :] = 0.84
    metal[p_y:, :] = 0.0

    wy0, wy1 = int(S * 0.16), int(S * 0.30)
    for b in range(4):
        _draw_window(rgb, height, ao, rough, b * (S // 4) + 18, wy0, (b + 1) * (S // 4) - 18, wy1, 3, 1, rng,
                     frame_col=(78, 82, 88), sill_col=(108, 112, 116))
        metal[wy0:wy1, b * (S // 4) + 18:(b + 1) * (S // 4) - 18] = 0.0

    _save(out_dir, "hall_facade", rgb, height, ao, rough, strength=2.8, metallic=metal)


# ---------------------------------------------------------------------------------------------
# 3. Iconic Rooftop HOTEL Sign & Basketball Backboard (user_ref03 & user_ref05!)
# ---------------------------------------------------------------------------------------------

def hotel_sign(out_dir: str) -> None:
    """Crisp bold blue rooftop lettering 'HOTEL' (alpha-cutout + JFA dilation, forward L->R)."""
    W, H = 2048, 512
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)

    font = None
    for fpath in (
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "C:/Windows/Fonts/verdanab.ttf",
    ):
        if os.path.exists(fpath):
            try:
                font = ImageFont.truetype(fpath, 355)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()

    text = "H O T E L"
    bbox = dr.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (W - tw) // 2 - bbox[0]
    ty = (H - th) // 2 - bbox[1]

    # Subtle dark steel drop shadow / rim + iconic cobalt-blue DDR hotel lettering (user_ref03 & user_ref05!)
    dr.text((tx + 8, ty + 10), text, font=font, fill=(18, 36, 74, 255))
    dr.text((tx, ty), text, font=font, fill=(32, 92, 178, 255), stroke_width=6, stroke_fill=(22, 62, 132, 255))

    rgba = _jfa_dilate_rgba(np.array(im, dtype=np.uint8), alpha_thresh=40)
    Image.fromarray(rgba, "RGBA").save(os.path.join(out_dir, "hotel_sign_albedo.png"))


def basketball_backboard(out_dir: str) -> None:
    """Weathered outdoor German streetball backboard texture (user_ref03 & user_ref05)."""
    W, H = 1024, 600
    rng = np.random.default_rng(670)
    arr = np.full((H, W, 3), [224.0, 224.0, 218.0], np.float32)
    arr += rng.normal(0.0, 4.5, (H, W, 3)).astype(np.float32)
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(im)
    # Outer dark border rectangle
    dr.rectangle([28, 28, W - 29, H - 29], outline=(42, 46, 52), width=16)
    # Inner shooter's target square above rim
    sx0, sx1 = int(W * 0.34), int(W * 0.66)
    sy0, sy1 = int(H * 0.44), int(H * 0.80)
    dr.rectangle([sx0, sy0, sx1, sy1], outline=(42, 46, 52), width=14)
    # Subtle ball scuff smudges
    im = im.filter(ImageFilter.GaussianBlur(0.4))
    im.save(os.path.join(out_dir, "basketball_backboard_albedo.png"))


# ---------------------------------------------------------------------------------------------
# 4. Dedicated Silberhoehe Autumn Foliage Branch Atlases (NEVER modifies shared-foliage!)
# ---------------------------------------------------------------------------------------------

def _recolor_branch_atlas(src_name: str, dst_name: str, out_dir: str,
                          target_dark: tuple, target_mid: tuple, target_hi: tuple,
                          seed: int) -> None:
    """Shift summer-green botanical branch atlas leaves into realistic German autumn leaf pigments
    while preserving dark woody twigs, exact leaf cutout alpha, and full JFA RGB dilation."""
    src_path = os.path.join(SHARED_FOLIAGE_DIR, f"{src_name}_branch_albedo.png")
    if not os.path.exists(src_path):
        print(f"[Textures][WARN] Shared foliage atlas missing: {src_path}")
        return
    rgba = np.array(Image.open(src_path).convert("RGBA"), dtype=np.float32)
    H, W, _ = rgba.shape
    r, g, b, a = rgba[..., 0], rgba[..., 1], rgba[..., 2], rgba[..., 3]

    # Identify green leaf pixels vs dark brown woody stems/twigs (leaves have g > r*1.04 and g > b*1.12)
    is_leaf = np.clip(((g - np.maximum(r, b) * 0.98) / 22.0), 0.0, 1.0)
    # Per-leaf spatial variation across the 2x2 branch atlas so every bough has natural multi-tone autumn transition!
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / float(H)
    var = (
        0.5
        + 0.25 * np.sin(xx * 14.0 + rng.uniform(0, 6.28)) * np.cos(yy * 12.0 + rng.uniform(0, 6.28))
        + 0.25 * np.sin((xx + yy) * 26.0 + rng.uniform(0, 6.28))
    )
    # Leaf luminance from original baked Cycles lighting/AO
    luma = np.clip((0.299 * r + 0.587 * g + 0.114 * b) / 145.0, 0.18, 1.35)
    t = np.clip(0.55 * (luma - 0.28) / 0.85 + 0.45 * var, 0.0, 1.0)

    c0 = np.array(target_dark, np.float32)
    c1 = np.array(target_mid, np.float32)
    c2 = np.array(target_hi, np.float32)
    # Piecewise linear autumn color ramp: dark shade -> rich mid -> sunlit tip
    t_lo = np.clip(t * 2.0, 0.0, 1.0)[..., None]
    t_hi = np.clip((t - 0.5) * 2.0, 0.0, 1.0)[..., None]
    autumn = np.where(t[..., None] < 0.5, c0 * (1.0 - t_lo) + c1 * t_lo, c1 * (1.0 - t_hi) + c2 * t_hi)
    # Preserve baked leaf shading contrast
    autumn = autumn * np.clip(0.55 + 0.62 * luma[..., None], 0.35, 1.25)

    out_rgb = rgba[..., :3] * (1.0 - is_leaf[..., None]) + autumn * is_leaf[..., None]
    out_u8 = np.zeros((H, W, 4), dtype=np.uint8)
    out_u8[..., :3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
    out_u8[..., 3] = np.clip(a, 0, 255).astype(np.uint8)
    out_u8 = _jfa_dilate_rgba(out_u8, alpha_thresh=24)
    Image.fromarray(out_u8, "RGBA").save(os.path.join(out_dir, f"{dst_name}_branch_albedo.png"))


def autumn_foliage_atlases(out_dir: str) -> None:
    """5 distinct German late-October broadleaf palettes matching user_ref01..user_ref05."""
    # 1. Late-autumn dark olive-green with golden-bronze sunlit tips (user_ref01 right & user_ref03 right)
    _recolor_branch_atlas("oak", "autumn_olive", out_dir,
                          target_dark=(48, 56, 26), target_mid=(84, 88, 34), target_hi=(146, 122, 42), seed=801)
    # 2. Vivid fiery amber / burnt-orange / copper-russet autumn oak (user_ref02 right, user_ref03, user_ref05!)
    _recolor_branch_atlas("oak", "autumn_amber", out_dir,
                          target_dark=(132, 62, 18), target_mid=(204, 110, 26), target_hi=(238, 162, 42), seed=802)
    # 3. Luminous golden-yellow & ochre autumn birch (user_ref01 left, user_ref02, user_ref05!)
    _recolor_branch_atlas("birch", "autumn_gold", out_dir,
                          target_dark=(138, 102, 26), target_mid=(208, 164, 42), target_hi=(242, 206, 72), seed=803)
    # 4. Warm cinnamon-ochre & russet tall poplar (user_ref03 & user_ref05!)
    _recolor_branch_atlas("poplar", "autumn_russet", out_dir,
                          target_dark=(94, 54, 24), target_mid=(152, 92, 32), target_hi=(196, 136, 48), seed=804)
    # 5. Deep dense dark-olive & muted bronze park shrubs (user_ref02 palisade bushes & user_ref04!)
    _recolor_branch_atlas("oak", "autumn_shrub", out_dir,
                          target_dark=(38, 52, 24), target_mid=(62, 76, 34), target_hi=(96, 96, 42), seed=805)


# ---------------------------------------------------------------------------------------------
# 5. Crisp German Autumn Partly-Overcast Daylight HDRI Skybox (2048x1024)
# ---------------------------------------------------------------------------------------------

def autumn_skybox(out_dir: str) -> None:
    """2048x1024 equirectangular crisp bright German autumn overcast/broken-cloud sky (user_ref01..05)."""
    W, H = 2048, 1024
    rng = np.random.default_rng(688)
    # Seamless horizontally-tileable multi-octave cloud noise
    fy = np.fft.fftfreq(H)[:, None]
    fx = np.fft.fftfreq(W)[None, :]

    def cnoise(sx: float, sy: float) -> np.ndarray:
        f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((H, W))) * np.exp(-((f) ** 2))))
        return ((n - n.mean()) / (n.std() + 1e-9)).astype(np.float32)

    yy = np.linspace(1.0, -1.0, H, dtype=np.float32)[:, None]  # +1 zenith, 0 horizon, -1 nadir
    elev = np.clip(yy, 0.0, 1.0)
    # Broad photographic German autumn stratocumulus cloud sweeps (NO tiny stippled dots!)
    c_huge = cnoise(220.0, 110.0)
    c_big = cnoise(90.0, 42.0)
    c_mid = cnoise(32.0, 15.0)
    c_fine = cnoise(11.0, 6.0)
    clouds = np.clip(0.62 + 0.22 * c_huge + 0.16 * c_big + 0.09 * c_mid + 0.04 * c_fine, 0.0, 1.0)

    # Pale cool autumn steel-blue sky gaps peeking softly through broad milky stratocumulus clouds
    sky_zenith = np.array([154.0, 174.0, 200.0], np.float32)
    sky_horizon = np.array([222.0, 225.0, 228.0], np.float32)
    t_h = (1.0 - elev) ** 1.4
    base_sky = sky_zenith * (1.0 - t_h[..., None]) + sky_horizon * t_h[..., None]

    # Broad overcast cloud deck: bright milky-white sunlit breaks + soft pearl-grey undersides (user_ref01..05!)
    cloud_bright = np.array([240.0, 242.0, 244.0], np.float32)
    cloud_shade = np.array([182.0, 186.0, 192.0], np.float32)
    c_mix = np.clip(0.45 + 0.55 * (0.45 * c_huge + 0.35 * c_big - 0.25 * c_mid), 0.0, 1.0)
    cloud_col = cloud_shade * (1.0 - c_mix[..., None]) + cloud_bright * c_mix[..., None]

    cloud_cov = np.clip((clouds - 0.18) * 1.40, 0.0, 0.94) * (0.45 + 0.55 * (elev ** 0.22))
    upper = base_sky * (1.0 - cloud_cov[..., None]) + cloud_col * cloud_cov[..., None]

    # Gentle soft autumn sun glow through high clouds matching sun direction (SW -> shining NE)
    xx = np.linspace(0.0, 2.0 * math.pi, W, dtype=np.float32)[None, :]
    theta = np.linspace(0.0, math.pi, H, dtype=np.float32)[:, None]
    sx = np.sin(theta) * np.cos(xx)
    sy = np.cos(theta)
    sz = np.sin(theta) * np.sin(xx)
    sun_dir = np.array([-0.50, 0.56, -0.66], np.float32)
    sun_dir /= np.linalg.norm(sun_dir)
    sdot = np.clip(sx * sun_dir[0] + sy * sun_dir[1] + sz * sun_dir[2], 0.0, 1.0)
    sun_glow = (sdot ** 14.0) * 28.0 + (sdot ** 120.0) * 35.0
    upper = upper + np.stack([sun_glow * 1.05, sun_glow * 0.98, sun_glow * 0.88], -1)

    # Lower hemisphere (below horizon): muted neutral autumn earth/tree bounce
    g_t = np.clip(-yy, 0.0, 1.0)
    lower = np.array([150.0, 152.0, 146.0], np.float32) * (1.0 - g_t[..., None]) + np.array([76.0, 78.0, 66.0], np.float32) * g_t[..., None]
    blend = np.clip((yy + 0.04) / 0.08, 0.0, 1.0)[..., None]
    rgb = lower * (1.0 - blend) + upper * blend

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "silberhoehe_autumn_skybox.png"))


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    slabs(out_dir)
    deck_pavers(out_dir)
    paver_bank(out_dir)
    green_paint(out_dir)
    concrete_weathered(out_dir)
    galvanized_steel_aaa(out_dir)
    grass_autumn(out_dir)
    fallen_leaves(out_dir)
    _school_facade(out_dir, "school_blue_facade", base_rgb=(46.0, 108.0, 174.0), trim_rgb=(218.0, 168.0, 52.0),
                   seed=621, orange_bay=False, trim_band_ratio=0.055)
    _school_facade(out_dir, "school_yellow_facade", base_rgb=(220.0, 170.0, 48.0), trim_rgb=(50.0, 104.0, 164.0),
                   seed=622, orange_bay=False, trim_band_ratio=0.055)
    # Clean bright mustard-yellow facade (user_ref01) + dedicated terracotta-orange stairwell facade!
    _school_facade(out_dir, "school_yellow_orange_facade", base_rgb=(226.0, 178.0, 42.0), trim_rgb=(196.0, 192.0, 182.0),
                   seed=623, orange_bay=False, trim_band_ratio=0.045)
    _school_facade(out_dir, "school_orange_facade", base_rgb=(214.0, 104.0, 42.0), trim_rgb=(224.0, 178.0, 46.0),
                   seed=624, orange_bay=False, trim_band_ratio=0.050)
    plattenbau_wbs70_facade(out_dir)
    plattenbau_balcony_facade(out_dir)
    plattenbau_terracotta_facade(out_dir)
    plaster_facade(out_dir)
    hall_facade(out_dir)
    hotel_sign(out_dir)
    basketball_backboard(out_dir)
    autumn_foliage_atlases(out_dir)
    autumn_skybox(out_dir)


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
    print("Silberhoehe AAA 2K park, Plattenbau, HOTEL sign, autumn foliage & skybox textures written.")
