"""Photorealistic Blender 5.3 upgrade pipeline (v3 — Reference-Photo Perfection Pass)
for Skatepark Bockenem (Jugendtreff Konfetti).

Run headless via:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python blender_upgrade_bockenem.py

Reference-Photo Exact Details Built in v3:
  1. Asphalt pad: coarser dry German mineral aggregate + dark bitumen longitudinal paving lane
     seams running N-S across the pad + subtle transverse joints (matching Photos 2, 3, 5).
  2. Center Populaer Pyramid / Funbox:
     - Exact dark concrete/mortar precast module seams along the longitudinal hip ridge (X=-1.93),
       both transverse West hip joints (Y=-1.87, Y=+0.72), deck joints, and Hubba base seam (Photos 2, 3, 4).
     - Hubba / Curb: REMOVED round pipe coping & removed rounded bevels! Built dead-sharp 90-degree
       concrete curb wrapped in flat 5.5cm hot-dip galvanized steel L-angle metal edges along ALL
       top slopes, flat top, horizontal end caps, and all 4 vertical end corners (Photo 1).
     - Generated authentic orange "populaer" logo decal for the inner side of the Hubba (Photos 1 & 3).
  3. Jugendtreff Konfetti:
     - Extended +5.8m further South (Y=+13.56 -> +19.36) matching Photo 3's longer facade & 10 upper bays.
     - Rich dark weathered mahogany-chestnut vertical wood cladding + crisp non-Z-fighting 3D battens.
     - Exterior covered porch canopy with support posts, upper-floor green-framed balcony door,
       galvanized steel balcony safety railing, open galvanized steel exterior staircase with 14 steps
       & handrails, and pedestrian fence gate (Photos 1 & 3).
     - White-silled recessed dark-green windows, half-round zinc rain gutters & downspouts, red-brick chimney.
  4. Surroundings (ZERO added neighbor houses!):
     - Lush rolling green Ambergau valley hills, dense South spruce wall behind the South Quarterpipe
       (matching Photos 2 & 4), leafy 3D West hedge, wooden picnic table, park bench, bike rack, lamps.
"""

import json
import math
import os
import random
import shutil
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
from blender_upgrade_freibad_pool import (
    export_browsergame_glb,
    generate_freibad_photoreal_textures,
    upgrade_freibad_pool_photoreal,
)
from build_bockenem_spruces import build_bockenem_spruces
OUT_DIR = os.path.join(SCRIPT_DIR, "output")
TEX_DIR = os.path.join(OUT_DIR, "textures")
OBJ_PATH = os.path.join(OUT_DIR, "bockenem_skatepark.obj")
GLB_PATH = os.path.join(OUT_DIR, "bockenem_skatepark.glb")
BACKUP_OBJ_PATH = os.path.join(OUT_DIR, "bockenem_skatepark_orig_backup.obj")


# ==============================================================================
# 1. Linear-HDRP Photo-Calibrated Seamless PBR Texture Generator (NumPy)
# ==============================================================================

def _tile_noise(size: int, freq: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    grid = rng.random((freq, freq), dtype=np.float32)
    coords = np.linspace(0, freq, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % freq
    i1 = (i0 + 1) % freq
    f = coords - np.floor(coords)
    f = f * f * (3.0 - 2.0 * f)
    fx = f[None, :]
    fy = f[:, None]
    v00 = grid[i0[:, None], i0[None, :]]
    v10 = grid[i0[:, None], i1[None, :]]
    v01 = grid[i1[:, None], i0[None, :]]
    v11 = grid[i1[:, None], i1[None, :]]
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def fbm(size: int, octaves, seed: int = 42) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for idx, (freq, amp) in enumerate(octaves):
        acc += amp * _tile_noise(size, freq, seed + idx * 97)
        wsum += amp
    return acc / max(wsum, 1e-6)


def height_to_normal(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -dx, dy, np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1), 0.0, 1.0)


def save_png(path: str, arr: np.ndarray, is_srgb: bool = True):
    h, w, c = arr.shape
    rgba = np.concatenate([arr, np.ones((h, w, 1), dtype=np.float32)], axis=-1) if c == 3 else arr
    flipped = np.flipud(np.clip(rgba, 0.0, 1.0)).astype(np.float32)
    img = bpy.data.images.new(name=os.path.basename(path), width=w, height=h, alpha=(c == 4), float_buffer=False)
    img.colorspace_settings.name = 'sRGB' if is_srgb else 'Non-Color'
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def save_pbr_set(prefix: str, albedo: np.ndarray, height: np.ndarray, metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray, normal_strength: float):
    normal = height_to_normal(height, strength=normal_strength)
    mask = np.stack([metallic, ao, np.full_like(metallic, 0.5), smoothness], axis=-1)
    save_png(os.path.join(TEX_DIR, f"{prefix}_albedo.png"), albedo, is_srgb=True)
    save_png(os.path.join(TEX_DIR, f"{prefix}_normal.png"), normal, is_srgb=False)
    save_png(os.path.join(TEX_DIR, f"{prefix}_hdrp_maskmap.png"), mask, is_srgb=False)
    if prefix in ("asphalt", "concrete"):
        save_png(os.path.join(OUT_DIR, f"{prefix}_albedo.png"), albedo, is_srgb=True)
        save_png(os.path.join(OUT_DIR, f"{prefix}_normal.png"), normal, is_srgb=False)
        save_png(os.path.join(OUT_DIR, f"{prefix}_hdrp_maskmap.png"), mask, is_srgb=False)
    print(f"[Textures] Generated {albedo.shape[0]}px PBR set: {prefix}")


def generate_butterfly_bmx_graffiti():
    """Authentic black-spray butterfly + 'BMX' decal matching user's Bockenem photo."""
    S = 1024
    canvas = np.zeros((S, S, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u = xx / S
    v = 1.0 - yy / S

    def draw_stroke(pts, width=0.015, alpha=0.88):
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            dx, dy = x1 - x0, y1 - y0
            l2 = dx * dx + dy * dy + 1e-8
            t = np.clip(((u - x0) * dx + (v - y0) * dy) / l2, 0.0, 1.0)
            d = np.sqrt((u - (x0 + t * dx)) ** 2 + (v - (y0 + t * dy)) ** 2)
            a = np.clip(1.0 - (d - width * 0.55) / (width * 0.75), 0.0, 1.0) * alpha
            canvas[:, :, 3] = np.maximum(canvas[:, :, 3], a)

    draw_stroke([(0.255, 0.22), (0.260, 0.52), (0.265, 0.78)], width=0.017)
    draw_stroke([(0.265, 0.78), (0.23, 0.87)], width=0.011)
    draw_stroke([(0.265, 0.78), (0.30, 0.86)], width=0.011)
    ang = np.linspace(0, math.pi, 22)
    draw_stroke([(0.255 - 0.145 * math.sin(a), 0.65 + 0.145 * math.cos(a)) for a in ang], width=0.017)
    draw_stroke([(0.255 - 0.125 * math.sin(a), 0.37 + 0.125 * math.cos(a)) for a in ang], width=0.017)
    draw_stroke([(0.265 + 0.145 * math.sin(a), 0.65 + 0.145 * math.cos(a)) for a in ang], width=0.017)
    draw_stroke([(0.265 + 0.125 * math.sin(a), 0.37 + 0.125 * math.cos(a)) for a in ang], width=0.017)
    for cx, cy, rad in [(0.17, 0.65, 0.032), (0.18, 0.37, 0.025), (0.35, 0.65, 0.032), (0.34, 0.37, 0.025)]:
        draw_stroke([(cx + rad * math.cos(t), cy + rad * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 20)], width=0.012, alpha=0.82)

    # Stylized "BMX" tag sitting lower on the right
    draw_stroke([(0.51, 0.14), (0.52, 0.44)], width=0.017)
    draw_stroke([(0.52, 0.44), (0.60, 0.42), (0.61, 0.34), (0.52, 0.29), (0.62, 0.25), (0.61, 0.16), (0.51, 0.14)], width=0.016)
    draw_stroke([(0.65, 0.14), (0.66, 0.42), (0.72, 0.26), (0.78, 0.42), (0.79, 0.14)], width=0.016)
    draw_stroke([(0.82, 0.41), (0.93, 0.13)], width=0.016)
    draw_stroke([(0.92, 0.41), (0.82, 0.13)], width=0.016)

    speck = _tile_noise(S, 192, seed=911)
    canvas[:, :, 3] = np.clip(canvas[:, :, 3] * (0.78 + 0.22 * speck), 0.0, 0.88)
    canvas[:, :, 0] = 0.07
    canvas[:, :, 1] = 0.075
    canvas[:, :, 2] = 0.08
    save_png(os.path.join(TEX_DIR, "bockenem_butterfly_graffiti.png"), canvas, is_srgb=True)


def generate_populaer_logo_decal():
    """Generate the small weathered orange 'populär' logo stencil seen on the Pyra Hubba side (Photos 1 & 3)."""
    W, H = 512, 256
    canvas = np.zeros((H, W, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / W
    v = 1.0 - yy / H

    def draw_s(pts, width=0.016, alpha=0.86):
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            dx, dy = x1 - x0, y1 - y0
            l2 = dx * dx + dy * dy + 1e-8
            t = np.clip(((u - x0) * dx + (v - y0) * dy) / l2, 0.0, 1.0)
            d = np.sqrt(((u - (x0 + t * dx)) * 2.0) ** 2 + (v - (y0 + t * dy)) ** 2)
            a = np.clip(1.0 - (d - width) / (width * 0.7), 0.0, 1.0) * alpha
            canvas[:, :, 3] = np.maximum(canvas[:, :, 3], a)

    # Simple clean lowercase "populär" strokes
    # p
    draw_s([(0.12, 0.30), (0.12, 0.68)])
    draw_s([(0.12, 0.66), (0.19, 0.66), (0.20, 0.56), (0.19, 0.46), (0.12, 0.46)])
    # o
    ang = np.linspace(0, 2 * math.pi, 18)
    draw_s([(0.27 + 0.04 * math.cos(a), 0.56 + 0.10 * math.sin(a)) for a in ang])
    # p
    draw_s([(0.35, 0.30), (0.35, 0.68)])
    draw_s([(0.35, 0.66), (0.42, 0.66), (0.43, 0.56), (0.42, 0.46), (0.35, 0.46)])
    # u
    draw_s([(0.47, 0.66), (0.47, 0.48), (0.51, 0.46), (0.55, 0.48), (0.55, 0.66)])
    # l
    draw_s([(0.60, 0.76), (0.60, 0.46)])
    # ä
    draw_s([(0.68 + 0.04 * math.cos(a), 0.56 + 0.10 * math.sin(a)) for a in ang])
    draw_s([(0.72, 0.66), (0.72, 0.46)])
    draw_s([(0.66, 0.73), (0.66, 0.76)], width=0.015)
    draw_s([(0.70, 0.73), (0.70, 0.76)], width=0.015)
    # r
    draw_s([(0.77, 0.46), (0.77, 0.66)])
    draw_s([(0.77, 0.62), (0.82, 0.66), (0.85, 0.64)])
    # subtle underline URL hint
    draw_s([(0.18, 0.25), (0.80, 0.25)], width=0.008, alpha=0.55)

    canvas[:, :, 0] = 0.85
    canvas[:, :, 1] = 0.33
    canvas[:, :, 2] = 0.14
    save_png(os.path.join(TEX_DIR, "populaer_hubba_logo.png"), canvas, is_srgb=True)


def generate_all_photoreal_textures():
    os.makedirs(TEX_DIR, exist_ok=True)
    S = 2048
    S_MED = 1024
    u = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[:, None]
    um = np.linspace(0, 1, S_MED, endpoint=False, dtype=np.float32)[None, :]
    vm = np.linspace(0, 1, S_MED, endpoint=False, dtype=np.float32)[:, None]

    # ------------------------------------------------------------------
    # 1. ASPHALT (Fine dark speckled municipal charcoal #4C4E52 — user_ref01..03, ZERO brown/muddy blotches!)
    # ------------------------------------------------------------------
    rng_a = np.random.default_rng(142)
    macro = fbm(S, [(4, 0.50), (10, 0.30), (24, 0.20)], seed=101)
    wear = fbm(S, [(6, 0.50), (16, 0.30), (40, 0.20)], seed=109)
    pebble_med = fbm(S, [(128, 0.40), (256, 0.35), (512, 0.25)], seed=102)
    # Sharp pixel-crisp crushed granite/basalt mineral aggregate (no mushy bilinear blur!)
    fine_white = rng_a.normal(0.0, 1.0, (S, S)).astype(np.float32)
    grit_2px = np.repeat(np.repeat(rng_a.normal(0.0, 1.0, (S // 2, S // 2)).astype(np.float32), 2, axis=0), 2, axis=1)
    grit_4px = np.repeat(np.repeat(rng_a.normal(0.0, 1.0, (S // 4, S // 4)).astype(np.float32), 4, axis=0), 4, axis=1)
    quartz_hi = (rng_a.random((S, S), dtype=np.float32) > 0.89).astype(np.float32) * rng_a.uniform(0.04, 0.11, (S, S)).astype(np.float32)
    quartz_2px = np.repeat(np.repeat((rng_a.random((S // 2, S // 2), dtype=np.float32) > 0.88).astype(np.float32) * 0.065, 2, axis=0), 2, axis=1)
    dark_pore = (rng_a.random((S, S), dtype=np.float32) < 0.14).astype(np.float32) * rng_a.uniform(0.03, 0.07, (S, S)).astype(np.float32)
    # Very hairline subtle municipal tar micro-cracks
    crack_field = np.abs(fbm(S, [(6, 0.55), (16, 0.30), (40, 0.15)], seed=105) - 0.5)
    crack_mask = np.clip(1.0 - crack_field / 0.0055, 0.0, 1.0) ** 2.4 * 0.30

    # Neutral-cool charcoal base calibrated so HDRP daylight reads right at #4C4E52 (neutral cool-grey!)
    base_val = np.clip(
        0.228
        + (macro - 0.5) * 0.022
        + (wear - 0.5) * 0.018
        + (pebble_med - 0.5) * 0.028
        + grit_4px * 0.016
        + grit_2px * 0.024
        + fine_white * 0.020
        + quartz_hi
        + quartz_2px
        - dark_pore
        - crack_mask * 0.09,
        0.05, 0.52,
    )
    # Subtle cool tint (B slightly > R) cancels sunlight warmth -> true neutral #4C4E52!
    albedo = np.stack([base_val * 0.968, base_val * 0.990, base_val * 1.032], axis=-1)
    height = np.clip(
        0.50
        + (pebble_med - 0.5) * 0.24
        + grit_4px * 0.12
        + grit_2px * 0.20
        + fine_white * 0.16
        + (quartz_hi + quartz_2px) * 1.6
        - dark_pore * 1.8
        - crack_mask * 0.45,
        0.0, 1.0,
    )
    ao = np.clip(0.84 + (pebble_med - 0.5) * 0.12 - dark_pore * 2.2 - crack_mask * 0.35, 0.38, 1.0)
    smooth = np.clip(0.13 + (quartz_hi + quartz_2px) * 1.85 + (wear - 0.5) * 0.06 - dark_pore * 0.8, 0.07, 0.38)
    save_pbr_set("asphalt", albedo, height, np.zeros((S, S), np.float32), ao, smooth, normal_strength=3.6)

    # ------------------------------------------------------------------
    # 2. PRECAST POPULAER CONCRETE (user_ref01/02: bright warm-grey #CFCBC2 smooth steel-formwork precast!)
    # ------------------------------------------------------------------
    rng_c = np.random.default_rng(242)
    c_macro = fbm(S, [(3, 0.45), (8, 0.35), (20, 0.20)], seed=201)
    c_med = fbm(S, [(48, 0.5), (112, 0.3), (224, 0.2)], seed=202)
    c_fine = _tile_noise(S, 512, seed=203)
    c_micro = rng_c.normal(0.0, 1.0, (S, S)).astype(np.float32) * 0.012
    pores = (rng_c.random((S, S), dtype=np.float32) < 0.0045).astype(np.float32) * rng_c.uniform(0.35, 0.95, (S, S)).astype(np.float32)
    # Softly spread pinholes to ~2px so they read crisply without pixel aliasing
    pores = np.maximum(pores, np.roll(pores, 1, axis=0) * 0.55)
    pores = np.maximum(pores, np.roll(pores, 1, axis=1) * 0.55)
    streaks = fbm(S, [(14, 0.6), (42, 0.4)], seed=206)
    streak_v = np.mean(streaks, axis=0, keepdims=True) * 0.26 + streaks * 0.74
    scuff = np.clip(fbm(S, [(10, 0.5), (28, 0.5)], seed=207) - 0.64, 0.0, 1.0) * 0.16

    # Calibrated to bright warm-grey #CFCBC2 under 100k lux HDRP daylight (crisp concrete detail, zero washout!)
    cv = np.clip(
        0.640
        + (c_macro - 0.5) * 0.068
        + (c_med - 0.5) * 0.044
        + (c_fine - 0.5) * 0.028
        + c_micro
        - pores * 0.16
        - (streak_v - 0.5) * 0.035
        - scuff * 0.14,
        0.26, 0.86,
    )
    albedo = np.stack([cv * 1.008, cv * 0.996, cv * 0.968], axis=-1)
    height = np.clip(0.56 + (c_med - 0.5) * 0.16 + (c_fine - 0.5) * 0.12 + c_micro * 1.6 - pores * 0.48, 0.0, 1.0)
    ao = np.clip(0.93 - pores * 0.36 - scuff * 0.12 + (c_macro - 0.5) * 0.05, 0.45, 1.0)
    smooth = np.clip(0.20 + (c_macro - 0.5) * 0.08 - pores * 0.14 + scuff * 0.12, 0.08, 0.34)
    save_pbr_set("concrete", albedo, height, np.zeros((S, S), np.float32), ao, smooth, normal_strength=1.9)

    # Save base concrete arrays for unique-UV hero textures (Quarterpipe & Curb)
    base_conc_alb = albedo.copy()
    base_conc_h = height.copy()
    base_conc_ao = ao.copy()
    base_conc_sm = smooth.copy()

    # ------------------------------------------------------------------
    # 3. KONFETTI VERTICAL WOOD CLADDING (Photos 1, 3, 4: rich deep weathered mahogany-chestnut!)
    # ------------------------------------------------------------------
    num_planks = 12
    px = (u * num_planks) % 1.0
    plank_id = np.floor(u * num_planks).astype(np.int32)
    rng_w = np.random.default_rng(301)
    plank_tone = rng_w.uniform(-0.045, 0.045, size=num_planks)[plank_id]
    groove = np.exp(-((np.minimum(px, 1.0 - px)) / 0.032) ** 2.0)
    grain_v = _tile_noise(S, 32, seed=302) * 0.4 + _tile_noise(S, 128, seed=303) * 0.35 + _tile_noise(S, 256, seed=304) * 0.25
    grain = np.sin((u * 95.0 + grain_v * 3.8) * 2.0 * math.pi) * 0.5 + 0.5
    weather = fbm(S, [(4, 0.55), (12, 0.45)], seed=305)

    # Deeper weathered mahogany-chestnut matching Photos 1, 3, 4!
    wr = 0.375 + plank_tone + (grain - 0.5) * 0.055 + (weather - 0.5) * 0.050 - groove * 0.22
    wg = 0.218 + plank_tone * 0.68 + (grain - 0.5) * 0.038 + (weather - 0.5) * 0.035 - groove * 0.15
    wb = 0.162 + plank_tone * 0.52 + (grain - 0.5) * 0.025 + (weather - 0.5) * 0.025 - groove * 0.11
    albedo = np.stack([wr, wg, wb], axis=-1)
    height = np.clip(0.72 + (grain - 0.5) * 0.16 - groove * 0.68, 0.0, 1.0)
    ao = np.clip(0.95 - groove * 0.55 + (weather - 0.5) * 0.06, 0.30, 1.0)
    smooth = np.clip(0.24 + (grain - 0.5) * 0.08 - groove * 0.15, 0.08, 0.38)
    save_pbr_set("wood_cladding", albedo, height, np.zeros((S, S), np.float32), ao, smooth, normal_strength=4.8)

    # ------------------------------------------------------------------
    # 4. ROOF TILES (Photos 1, 3, 4: weathered German clay terracotta)
    # ------------------------------------------------------------------
    cols, rows = 10, 8
    tx = (u * cols) % 1.0
    ty = (v * rows) % 1.0
    tile_r = np.floor(v * rows).astype(np.int32)
    tile_c = np.floor(u * cols).astype(np.int32)
    rng_t = np.random.default_rng(401)
    tile_var = rng_t.uniform(-0.050, 0.050, size=(rows, cols))[tile_r, tile_c]
    wave = 0.5 + 0.5 * np.sin(tx * 2.0 * math.pi)
    step = np.clip((ty - 0.06) / 0.94, 0.0, 1.0)
    overlap_shadow = np.exp(-(ty / 0.11) ** 2.0)
    ridge_ao = np.clip(0.76 + 0.24 * wave, 0.0, 1.0)
    moss = np.clip(fbm(S, [(8, 0.5), (24, 0.5)], seed=402) - 0.66, 0.0, 1.0) * 1.2
    grit_t = _tile_noise(S, 256, seed=403)

    rr = 0.515 + tile_var + (grit_t - 0.5) * 0.040 - overlap_shadow * 0.22 - moss * 0.22
    rg = 0.258 + tile_var * 0.62 + (grit_t - 0.5) * 0.032 - overlap_shadow * 0.13 + moss * 0.05
    rb = 0.168 + tile_var * 0.44 + (grit_t - 0.5) * 0.022 - overlap_shadow * 0.08 - moss * 0.04
    albedo = np.stack([rr, rg, rb], axis=-1)
    height = np.clip(0.22 + wave * 0.42 + step * 0.30 + (grit_t - 0.5) * 0.04, 0.0, 1.0)
    ao = np.clip(ridge_ao * (1.0 - overlap_shadow * 0.50), 0.30, 1.0)
    smooth = np.clip(0.32 + wave * 0.10 - moss * 0.22 - overlap_shadow * 0.12, 0.10, 0.50)
    save_pbr_set("roof_tiles", albedo, height, np.zeros((S, S), np.float32), ao, smooth, normal_strength=6.8)

    # ------------------------------------------------------------------
    # 5. WHITE PLASTER (German Rauputz stucco)
    # ------------------------------------------------------------------
    p_macro = fbm(S_MED, [(4, 0.55), (12, 0.45)], seed=501)
    p_grit = fbm(S_MED, [(96, 0.5), (256, 0.3), (512, 0.2)], seed=502)
    pv = 0.875 + (p_macro - 0.5) * 0.055 + (p_grit - 0.5) * 0.045
    albedo = np.stack([pv * 1.00, pv * 0.99, pv * 0.96], axis=-1)
    height = np.clip(0.5 + (p_grit - 0.5) * 0.65 + (p_macro - 0.5) * 0.18, 0.0, 1.0)
    ao = np.clip(0.94 + (p_grit - 0.5) * 0.12, 0.74, 1.0)
    smooth = np.clip(0.14 + (p_macro - 0.5) * 0.05, 0.08, 0.22)
    save_pbr_set("white_plaster", albedo, height, np.zeros((S_MED, S_MED), np.float32), ao, smooth, normal_strength=2.8)

    # ------------------------------------------------------------------
    # 6. GALVANIZED STEEL (Photo 1 Hubba metal angles & base transition plates!)
    # ------------------------------------------------------------------
    sp1 = np.floor(fbm(S_MED, [(24, 0.6), (48, 0.4)], seed=601) * 7.0) / 7.0
    sp2 = fbm(S_MED, [(12, 0.5), (64, 0.5)], seed=602)
    scratches = fbm(S_MED, [(32, 0.5), (128, 0.5)], seed=603)
    sv = 0.73 + (sp1 - 0.5) * 0.13 + (sp2 - 0.5) * 0.08 + (scratches - 0.5) * 0.05
    albedo = np.stack([sv * 0.985, sv * 1.00, sv * 1.02], axis=-1)
    height = np.clip(0.5 + (sp1 - 0.5) * 0.12 + (scratches - 0.5) * 0.22, 0.0, 1.0)
    metallic = np.clip(0.86 + (sp1 - 0.5) * 0.09, 0.74, 0.95)
    ao = np.full((S_MED, S_MED), 0.96, np.float32)
    smooth = np.clip(0.58 + (sp1 - 0.5) * 0.22 + (sp2 - 0.5) * 0.10, 0.32, 0.78)
    save_pbr_set("galvanized_steel", albedo, height, metallic, ao, smooth, normal_strength=1.5)

    # ------------------------------------------------------------------
    # 7. GRASS (German park lawn)
    # ------------------------------------------------------------------
    g_macro = fbm(S, [(4, 0.45), (10, 0.35), (24, 0.20)], seed=701)
    g_blades = fbm(S, [(96, 0.4), (256, 0.35), (512, 0.25)], seed=702)
    dry_thatch = np.clip(fbm(S, [(14, 0.5), (42, 0.5)], seed=703) - 0.56, 0.0, 1.0) * 0.60
    daisies = (_tile_noise(S, 384, seed=704) > 0.988).astype(np.float32) * 0.45
    gr = 0.270 + (g_macro - 0.5) * 0.075 + (g_blades - 0.5) * 0.065 + dry_thatch * 0.18 + daisies * 0.48
    gg = 0.390 + (g_macro - 0.5) * 0.095 + (g_blades - 0.5) * 0.085 + dry_thatch * 0.10 + daisies * 0.42
    gb = 0.158 + (g_macro - 0.5) * 0.045 + (g_blades - 0.5) * 0.045 + dry_thatch * 0.04 + daisies * 0.48
    albedo = np.stack([gr, gg, gb], axis=-1)
    height = np.clip(0.45 + (g_blades - 0.5) * 0.78 + (g_macro - 0.5) * 0.22, 0.0, 1.0)
    ao = np.clip(0.80 + (g_blades - 0.5) * 0.34, 0.42, 1.0)
    smooth = np.clip(0.11 + (g_blades - 0.5) * 0.05, 0.06, 0.18)
    save_pbr_set("grass", albedo, height, np.zeros((S, S), np.float32), ao, smooth, normal_strength=4.0)

    # ------------------------------------------------------------------
    # 8. BRICK PAVERS (Photo 2 red-brown brick paver strip along East fence!)
    # ------------------------------------------------------------------
    b_rows, b_cols = 12, 6
    by = (vm * b_rows) % 1.0
    row_i = np.floor(vm * b_rows).astype(np.int32)
    bx = ((um * b_cols) + (row_i % 2) * 0.5) % 1.0
    col_i = np.floor((um * b_cols) + (row_i % 2) * 0.5).astype(np.int32) % b_cols
    rng_b = np.random.default_rng(801)
    b_var = rng_b.uniform(-0.06, 0.06, size=(b_rows, b_cols))[row_i, col_i]
    joint = np.maximum(
        np.exp(-((np.minimum(bx, 1.0 - bx)) / 0.030) ** 2.0),
        np.exp(-((np.minimum(by, 1.0 - by)) / 0.055) ** 2.0),
    )
    b_grit = fbm(S_MED, [(64, 0.5), (256, 0.5)], seed=802)
    br = (0.50 + b_var + (b_grit - 0.5) * 0.05) * (1.0 - joint) + 0.42 * joint
    bg = (0.31 + b_var * 0.7 + (b_grit - 0.5) * 0.04) * (1.0 - joint) + 0.39 * joint
    bb = (0.26 + b_var * 0.6 + (b_grit - 0.5) * 0.04) * (1.0 - joint) + 0.34 * joint
    save_pbr_set("brick_pavers", np.stack([br, bg, bb], axis=-1),
                 np.clip(0.78 - joint * 0.65 + (b_grit - 0.5) * 0.14, 0.0, 1.0),
                 np.zeros((S_MED, S_MED), np.float32), np.clip(0.94 - joint * 0.52, 0.35, 1.0),
                 np.clip(0.20 - joint * 0.12 + (b_grit - 0.5) * 0.06, 0.06, 0.30), normal_strength=4.2)

    # 9. Authentic Graffiti + Populaer Hubba Logo Decals
    generate_butterfly_bmx_graffiti()
    generate_populaer_logo_decal()

    # ------------------------------------------------------------------
    # 10. BLUE-GREY GALVANIZED STEEL TOE-PLATES & QUARTER DECK LIP (user_ref01/02)
    # ------------------------------------------------------------------
    tp_sp1 = np.floor(fbm(S_MED, [(20, 0.6), (48, 0.4)], seed=651) * 7.0) / 7.0
    tp_sp2 = fbm(S_MED, [(10, 0.5), (48, 0.5)], seed=652)
    tp_brush = fbm(S_MED, [(8, 0.35), (128, 0.65)], seed=653)
    tp_v = 0.58 + (tp_sp1 - 0.5) * 0.11 + (tp_sp2 - 0.5) * 0.08 + (tp_brush - 0.5) * 0.05
    # Cool blue-grey steel-zinc sheen matching user_ref01 & user_ref02 toe plates & top deck lip!
    tp_alb = np.clip(np.stack([tp_v * 0.88, tp_v * 0.97, tp_v * 1.08], axis=-1), 0.12, 0.92)
    tp_h = np.clip(0.50 + (tp_sp1 - 0.5) * 0.10 + (tp_brush - 0.5) * 0.22, 0.0, 1.0)
    tp_met = np.clip(0.80 + (tp_sp1 - 0.5) * 0.10, 0.68, 0.92)
    tp_ao = np.full((S_MED, S_MED), 0.95, np.float32)
    tp_sm = np.clip(0.50 + (tp_sp1 - 0.5) * 0.18 + (tp_brush - 0.5) * 0.10, 0.28, 0.72)
    save_pbr_set("toeplate_steel", tp_alb, tp_h, tp_met, tp_ao, tp_sm, normal_strength=1.4)

    # ------------------------------------------------------------------
    # 11. SOUTH QUARTERPIPE UNIQUE-UV HERO CONCRETE ATLAS (2048px, user_ref01 & user_ref02!)
    # UV Layout (Blender V=0 bottom -> V=1 top; image row y=0 is top = V=1):
    #   - Front Curved Transition: U in [0.02..0.98], V in [0.47..0.98]
    #       (U=0 East / screen-left in user_ref02 -> U=1 West / screen-right!)
    #   - West Side Cheek (+BlX, screen-right in user_ref01/02): U in [0.02..0.47], V in [0.02..0.42]
    #   - East Side Cheek (-BlX): U in [0.52..0.97], V in [0.02..0.42]
    # ------------------------------------------------------------------
    # Tile base concrete 2x2 across the 2048 atlas for razor-sharp grain
    def _tile2x2(arr):
        half = arr[::2, ::2]
        return np.tile(half, (2, 2, 1) if arr.ndim == 3 else (2, 2))

    q_alb = _tile2x2(base_conc_alb).copy()
    q_h = _tile2x2(base_conc_h).copy()
    q_ao = _tile2x2(base_conc_ao).copy()
    q_sm = _tile2x2(base_conc_sm).copy()

    # Coordinate grids in UV space (uu in [0..1] left->right, vv in [0..1] bottom->top)
    uu = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[None, :]
    vv = 1.0 - np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]

    # Natural large-scale weathered concrete modulation on transition (vertical rain drip & bottom dust)
    q_drip = fbm(S, [(10, 0.5), (28, 0.5)], seed=251)
    q_mottle = fbm(S, [(4, 0.6), (12, 0.4)], seed=252)
    trans_mask = ((uu >= 0.01) & (uu <= 0.99) & (vv >= 0.46) & (vv <= 0.99)).astype(np.float32)
    t_v = np.clip((vv - 0.47) / 0.51, 0.0, 1.0)
    # Subtle warm weathered patina near upper lip & darker ground-edge tire/damp zone at bottom
    top_weather = np.exp(-((1.0 - t_v) / 0.14) ** 2) * (0.4 + 0.6 * q_drip) * 0.045 * trans_mask
    bot_weather = np.exp(-(t_v / 0.11) ** 2) * (0.5 + 0.5 * q_mottle) * 0.085 * trans_mask
    q_alb *= (1.0 - top_weather[..., None] - bot_weather[..., None])
    q_alb[..., 0] = np.clip(q_alb[..., 0] + top_weather * 0.02, 0.0, 1.0)
    q_ao = np.clip(q_ao - bot_weather * 0.45, 0.35, 1.0)

    def _draw_poly_stroke(canvas_a, pts, width_uv: float, strength: float, noise_mod=None):
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            dx, dy = x1 - x0, y1 - y0
            l2 = dx * dx + dy * dy + 1e-8
            t = np.clip(((uu - x0) * dx + (vv - y0) * dy) / l2, 0.0, 1.0)
            d = np.sqrt((uu - (x0 + t * dx)) ** 2 + (vv - (y0 + t * dy)) ** 2)
            s_a = np.clip(1.0 - (d - width_uv * 0.38) / (width_uv * 0.95), 0.0, 1.0) * strength
            if noise_mod is not None:
                s_a = s_a * noise_mod
            canvas_a = np.maximum(canvas_a, s_a)
        return canvas_a

    def _catmull_rom(ctrl, segs_per_span: int = 10):
        """Smooth organic spray-paint spline through control points."""
        if len(ctrl) < 3:
            return ctrl
        ext = [ctrl[0]] + list(ctrl) + [ctrl[-1]]
        out = []
        for i in range(1, len(ext) - 2):
            p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
            for s in range(segs_per_span):
                t = s / float(segs_per_span)
                t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                out.append((x, y))
        out.append(ctrl[-1])
        return out

    # A) Organic faded pink/red ghost graffiti throw-up outlines on front transition (user_ref01 & user_ref02!)
    wear_graff = np.clip(0.28 + 0.92 * fbm(S, [(10, 0.45), (28, 0.35), (72, 0.20)], seed=261), 0.08, 1.0)
    spray_mist = fbm(S, [(48, 0.5), (144, 0.5)], seed=262)
    pink_a = np.zeros((S, S), dtype=np.float32)
    # Soft organic hand-sprayed bubble throw-up curves matching user_ref02's washed-out pink ghost graffiti!
    pink_splines = [
        # Leftmost soft curved throw-up loop
        [(0.22, 0.56), (0.21, 0.65), (0.28, 0.70), (0.37, 0.67), (0.38, 0.59), (0.31, 0.54), (0.23, 0.55)],
        [(0.26, 0.61), (0.31, 0.63), (0.34, 0.60)],
        # Center sweeping bubble letter
        [(0.41, 0.56), (0.43, 0.66), (0.48, 0.73), (0.56, 0.72), (0.58, 0.65), (0.51, 0.62), (0.59, 0.58), (0.54, 0.53), (0.44, 0.55)],
        # Upper-right faded rounded throw-up cap (matching user_ref02 upper-right pink outline!)
        [(0.59, 0.77), (0.60, 0.86), (0.66, 0.87), (0.71, 0.85), (0.70, 0.77), (0.64, 0.76), (0.59, 0.77)],
        [(0.72, 0.86), (0.80, 0.85), (0.85, 0.78), (0.81, 0.71), (0.87, 0.65), (0.82, 0.57), (0.72, 0.55), (0.63, 0.58)],
        # Lower-right soft faded spray swirls (matching user_ref02 bottom-right!)
        [(0.55, 0.53), (0.64, 0.56), (0.74, 0.53), (0.83, 0.56), (0.87, 0.64), (0.82, 0.70)],
        [(0.61, 0.66), (0.68, 0.68), (0.74, 0.64), (0.69, 0.60), (0.62, 0.62)],
    ]
    for ctrl in pink_splines:
        sm_pts = _catmull_rom(ctrl, segs_per_span=8)
        pink_a = _draw_poly_stroke(pink_a, sm_pts, width_uv=0.0092, strength=0.40, noise_mod=wear_graff * (0.75 + 0.35 * spray_mist))
    # Soft faint washed-out pink cloud behind buffed strokes
    pink_wash = np.zeros((S, S), dtype=np.float32)
    for ctrl in pink_splines:
        sm_pts = _catmull_rom(ctrl, segs_per_span=6)
        pink_wash = _draw_poly_stroke(pink_wash, sm_pts, width_uv=0.038, strength=0.12, noise_mod=wear_graff)
    pink_tot = np.clip((pink_a + pink_wash) * trans_mask, 0.0, 0.45)
    pink_col = np.array([0.82, 0.48, 0.46], dtype=np.float32)[None, None, :]
    q_alb = q_alb * (1.0 - pink_tot[..., None]) + pink_col * pink_tot[..., None]

    # B) Subtle faded black stencil/stamp marks upper-left-center (user_ref02!)
    blk_a = np.zeros((S, S), dtype=np.float32)
    for ctrl in [
        [(0.31, 0.80), (0.34, 0.815), (0.37, 0.825), (0.36, 0.795), (0.32, 0.785)],
        [(0.33, 0.835), (0.36, 0.842), (0.39, 0.848)],
        [(0.43, 0.78), (0.46, 0.798), (0.48, 0.792), (0.47, 0.772), (0.44, 0.768)],
    ]:
        blk_a = _draw_poly_stroke(blk_a, _catmull_rom(ctrl, 5), width_uv=0.0032, strength=0.21, noise_mod=wear_graff)
    blk_a *= trans_mask
    q_alb = q_alb * (1.0 - blk_a[..., None]) + np.array([0.18, 0.18, 0.19], dtype=np.float32)[None, None, :] * blk_a[..., None]

    # C) Crisp tiny red-white TÜV/DIN corner sticker at top-left (East) lip of transition (user_ref02!)
    st_u0, st_u1 = 0.024, 0.068
    st_v0, st_v1 = 0.954, 0.975
    in_sticker = ((uu >= st_u0) & (uu <= st_u1) & (vv >= st_v0) & (vv <= st_v1))
    su = np.clip((uu - st_u0) / (st_u1 - st_u0), 0.0, 1.0)
    sv = np.clip((vv - st_v0) / (st_v1 - st_v0), 0.0, 1.0)
    # Authentic slim white DIN/TÜV compliance decal with crisp red lettering & thin red corner bar (user_ref02!)
    stk_col = np.ones((S, S, 3), dtype=np.float32) * 0.93
    red_bar = (sv > 0.76) & (su > 0.06) & (su < 0.34)
    red_txt = (sv > 0.38) & (sv < 0.64) & (su > 0.08) & (su < 0.90) & (((su * 16.0) % 1.0) < 0.56)
    blk_txt = (sv > 0.16) & (sv < 0.30) & (su > 0.08) & (su < 0.82) & (((su * 20.0) % 1.0) < 0.50)
    stk_col[red_bar | red_txt] = np.array([0.82, 0.17, 0.15], dtype=np.float32)
    stk_col[blk_txt] = np.array([0.22, 0.22, 0.24], dtype=np.float32)
    q_alb = np.where(in_sticker[..., None], stk_col, q_alb)
    q_sm = np.where(in_sticker, 0.62, q_sm)

    # D) West Side Cheek subtle graffiti (black peace-sign + faded red letters + faded teal lower tag — user_ref01 & user_ref02!)
    cheek_w = ((uu >= 0.02) & (uu <= 0.47) & (vv >= 0.02) & (vv <= 0.42)).astype(np.float32)
    # Bottom damp darkening on both cheeks
    cheek_both = (((uu >= 0.02) & (uu <= 0.47)) | ((uu >= 0.52) & (uu <= 0.97))) & (vv >= 0.02) & (vv <= 0.42)
    c_v = np.clip((vv - 0.02) / 0.40, 0.0, 1.0)
    cheek_bot_ao = np.exp(-(c_v / 0.12) ** 2) * 0.12 * cheek_both.astype(np.float32)
    q_alb *= (1.0 - cheek_bot_ao[..., None])
    q_ao = np.clip(q_ao - cheek_bot_ao * 0.6, 0.35, 1.0)

    # Faded teal lower-right side tag on West cheek (user_ref02!)
    teal_a = np.zeros((S, S), dtype=np.float32)
    for st in [
        [(0.28, 0.06), (0.31, 0.16), (0.35, 0.09), (0.39, 0.15), (0.41, 0.07)],
        [(0.34, 0.38), (0.39, 0.40), (0.43, 0.38)],
    ]:
        teal_a = _draw_poly_stroke(teal_a, st, width_uv=0.0045, strength=0.32, noise_mod=wear_graff)
    teal_a *= cheek_w
    q_alb = q_alb * (1.0 - teal_a[..., None]) + np.array([0.28, 0.48, 0.44], dtype=np.float32)[None, None, :] * teal_a[..., None]

    # Subtle faded peace-sign outline on West cheek (user_ref01 right side cheek, softly weathered!)
    ang_p = np.linspace(0.0, 2.0 * math.pi, 32)
    pcx, pcy, prx, pry = 0.37, 0.22, 0.042, 0.068
    peace_a = np.zeros((S, S), dtype=np.float32)
    peace_a = _draw_poly_stroke(peace_a, [(pcx + prx * math.cos(a), pcy + pry * math.sin(a)) for a in ang_p], 0.0052, 0.46, wear_graff)
    peace_a = _draw_poly_stroke(peace_a, [(pcx, pcy + pry * 0.95), (pcx, pcy - pry * 0.95)], 0.0048, 0.46, wear_graff)
    peace_a = _draw_poly_stroke(peace_a, [(pcx, pcy), (pcx - prx * 0.72, pcy - pry * 0.68)], 0.0046, 0.44, wear_graff)
    peace_a = _draw_poly_stroke(peace_a, [(pcx, pcy), (pcx + prx * 0.72, pcy - pry * 0.68)], 0.0046, 0.44, wear_graff)
    peace_a *= cheek_w
    q_alb = q_alb * (1.0 - peace_a[..., None]) + np.array([0.11, 0.11, 0.12], dtype=np.float32)[None, None, :] * peace_a[..., None]

    # Subtle darkened concrete shadow patch in corner (U=[0.96..0.995], V=[0.005..0.035]) for recessed 3D anchor pit interiors & groove floor
    in_pit_dark = (uu >= 0.96) & (vv <= 0.038)
    q_alb = np.where(in_pit_dark[..., None], q_alb * 0.38, q_alb)
    q_ao = np.where(in_pit_dark, 0.24, q_ao)
    q_sm = np.where(in_pit_dark, 0.08, q_sm)

    save_pbr_set("quarter_concrete", q_alb, q_h, np.zeros((S, S), np.float32), q_ao, q_sm, normal_strength=2.1)

    # ------------------------------------------------------------------
    # 12. POROUS AGGREGATE CONCRETE CURB / MANUAL PAD (2048px, user_ref03!)
    # UV Layout:
    #   - Top Manual Pad surface: V in [0.52..0.98], U in [0.02..0.98] (U along length, V across width!)
    #   - Vertical Porous Side Walls: V in [0.02..0.48], U in [0.02..0.98] (V=0.02 ground -> V=0.48 top!)
    # ------------------------------------------------------------------
    rng_cb = np.random.default_rng(343)
    cb_macro = fbm(S, [(4, 0.45), (12, 0.35), (28, 0.20)], seed=341)
    cb_agg = fbm(S, [(64, 0.45), (160, 0.35), (384, 0.20)], seed=342)
    cb_grit = rng_cb.normal(0.0, 1.0, (S, S)).astype(np.float32) * 0.024
    # Authentic porous concrete Lunker pinholes (larger & more prominent on vertical side faces, matching user_ref03!)
    lunker_raw = (rng_cb.random((S, S), dtype=np.float32) < 0.0075).astype(np.float32) * rng_cb.uniform(0.4, 1.0, (S, S)).astype(np.float32)
    lunker_big = (rng_cb.random((S // 4, S // 4), dtype=np.float32) < 0.009).astype(np.float32) * rng_cb.uniform(0.5, 1.0, (S // 4, S // 4)).astype(np.float32)
    lunker_big = np.repeat(np.repeat(lunker_big, 4, axis=0), 4, axis=1)
    lunker = np.clip(lunker_raw + lunker_big * 0.85, 0.0, 1.0)
    lunker = np.maximum(lunker, np.roll(lunker, 1, axis=0) * 0.65)
    lunker = np.maximum(lunker, np.roll(lunker, 1, axis=1) * 0.65)

    is_top_cb = (vv >= 0.50).astype(np.float32)
    is_side_cb = 1.0 - is_top_cb

    # Base porous precast concrete (dry matte finish — ZERO sky-mirror gloss on manual pad top!)
    cb_v = np.clip(
        0.620
        + (cb_macro - 0.5) * 0.072
        + (cb_agg - 0.5) * 0.068
        + cb_grit * (0.65 * is_top_cb + 1.15 * is_side_cb)
        - lunker * (0.14 * is_top_cb + 0.30 * is_side_cb),
        0.16, 0.82,
    )
    cb_alb = np.stack([cb_v * 1.006, cb_v * 0.998, cb_v * 0.974], axis=-1)
    cb_h = np.clip(0.58 + (cb_agg - 0.5) * 0.28 + cb_grit * 2.2 - lunker * (0.35 * is_top_cb + 0.68 * is_side_cb), 0.0, 1.0)
    cb_ao = np.clip(0.92 - lunker * (0.28 * is_top_cb + 0.55 * is_side_cb), 0.25, 1.0)
    cb_sm = np.clip(0.08 * is_top_cb + 0.08 * is_side_cb + (cb_macro - 0.5) * 0.03 - lunker * 0.04, 0.03, 0.12)

    # Top face: lengthwise dark rubber BMX tire wear tracks + subtle concrete trowel streaks (user_ref03!)
    top_v = np.clip((vv - 0.52) / 0.46, 0.0, 1.0)
    track_wobble = (fbm(S, [(6, 0.6), (18, 0.4)], seed=344) - 0.5) * 0.06
    track_streaks = fbm(S, [(6, 0.3), (84, 0.7)], seed=345)
    # Main wide tire path offset slightly toward side + secondary parallel track (matches user_ref03!)
    tire_band1 = np.exp(-(((top_v - 0.38 + track_wobble) / 0.13) ** 2))
    tire_band2 = np.exp(-(((top_v - 0.64 + track_wobble * 0.8) / 0.15) ** 2)) * 0.62
    tire_mask = np.clip((tire_band1 + tire_band2) * (0.52 + 0.68 * track_streaks) * is_top_cb, 0.0, 0.72)
    # Subtle dark edge grime right along the L-angle iron boundary on top
    edge_grime = (np.exp(-(top_v / 0.045) ** 2) + np.exp(-((1.0 - top_v) / 0.045) ** 2)) * 0.18 * is_top_cb
    cb_alb = cb_alb * (1.0 - tire_mask[..., None] * 0.42 - edge_grime[..., None]) + np.array([0.19, 0.185, 0.18], dtype=np.float32)[None, None, :] * (tire_mask[..., None] * 0.24)
    # Keep dry porous concrete & rubber tracks strictly matte (max 0.13 smoothness -> ZERO blue-sky Fresnel glare!)
    cb_sm = np.clip(cb_sm + tire_mask * 0.03, 0.03, 0.13)

    # Vertical side walls: bottom ground dampness + subtle green moss near asphalt base (user_ref03 lower-left!)
    side_v = np.clip((vv - 0.02) / 0.46, 0.0, 1.0)
    moss_noise = fbm(S, [(12, 0.45), (36, 0.35), (96, 0.20)], seed=346)
    damp_base = np.exp(-(side_v / 0.22) ** 2) * (0.55 + 0.45 * moss_noise) * is_side_cb
    moss_mask = np.exp(-(side_v / 0.13) ** 2) * np.clip((moss_noise - 0.42) * 2.6, 0.0, 1.0) * is_side_cb
    # Dark contact shadow / damp band right beneath the steel L-angle underside (side_v near 0.86)
    under_angle_ao = np.exp(-(((side_v - 0.86) / 0.06) ** 2)) * 0.18 * is_side_cb
    cb_alb = cb_alb * (1.0 - damp_base[..., None] * 0.26 - under_angle_ao[..., None])
    moss_col = np.array([0.19, 0.28, 0.12], dtype=np.float32)[None, None, :]
    cb_alb = cb_alb * (1.0 - moss_mask[..., None] * 0.65) + moss_col * (moss_mask[..., None] * 0.65)
    cb_ao = np.clip(cb_ao - damp_base * 0.24 - under_angle_ao * 0.7, 0.20, 1.0)
    cb_sm = np.clip(cb_sm - moss_mask * 0.04, 0.03, 0.13)

    save_pbr_set("curb_concrete", cb_alb, cb_h, np.zeros((S, S), np.float32), cb_ao, cb_sm, normal_strength=3.2)

    # ------------------------------------------------------------------
    # 13. MITERED GALVANIZED L-ANGLE IRON COPING WITH CORNER WELD RUST (2048px, user_ref03!)
    # UV Layout per L-angle bar:
    #   - U in [0..1] along bar length (U=0 and U=1 are the exact 45-degree mitered corner welds!)
    #   - V in [0..1] across L-angle cross-section:
    #       V in [0.00..0.46]: outer vertical flange (48mm face)
    #       V in [0.46..0.54]: outer beveled grind arris / corner lip!
    #       V in [0.54..1.00]: horizontal top flange (48mm top face)
    # ------------------------------------------------------------------
    rng_st = np.random.default_rng(661)
    # Hot-dip galvanized crystalline zinc spangle + weathered matte steel patina
    sp_coarse = np.floor(fbm(S, [(18, 0.6), (42, 0.4)], seed=662) * 8.0) / 8.0
    sp_med = fbm(S, [(28, 0.5), (96, 0.5)], seed=663)
    # Longitudinal BMX peg/pedal grind scratches running along U!
    grind_lines = fbm(S, [(8, 0.25), (24, 0.25)], seed=664) * 0.4 + _tile_noise(S, 384, seed=665) * 0.6
    # Stretch scratches horizontally along U by averaging slightly along U
    grind_streak = 0.5 * (grind_lines + np.roll(grind_lines, 3, axis=1)) * 0.5 + 0.5 * np.roll(grind_lines, 7, axis=1)
    patina = fbm(S, [(6, 0.55), (20, 0.45)], seed=666)

    # Base weathered hot-dip galvanized zinc steel
    st_v = 0.56 + (sp_coarse - 0.5) * 0.16 + (sp_med - 0.5) * 0.12 - (patina - 0.5) * 0.10
    st_alb = np.stack([st_v * 0.96, st_v * 0.99, st_v * 1.03], axis=-1)
    st_h = np.clip(0.50 + (sp_coarse - 0.5) * 0.10 + (sp_med - 0.5) * 0.14 + (grind_streak - 0.5) * 0.12, 0.0, 1.0)
    st_met = np.clip(0.84 + (sp_coarse - 0.5) * 0.10 - np.clip(patina - 0.58, 0.0, 1.0) * 0.25, 0.55, 0.96)
    st_ao = np.clip(0.94 - np.clip(patina - 0.62, 0.0, 1.0) * 0.18, 0.55, 1.0)
    st_sm = np.clip(0.46 + (sp_coarse - 0.5) * 0.20 + (sp_med - 0.5) * 0.10, 0.24, 0.72)

    # Satin-metallic grind wear sheen concentrated along the outer corner arris (V near 0.50!)
    lip_band = np.exp(-(((vv - 0.50) / 0.12) ** 2))
    lip_wear = lip_band * (0.65 + 0.35 * grind_streak)
    st_alb = st_alb * (1.0 - lip_wear[..., None] * 0.45) + np.array([0.78, 0.80, 0.82], dtype=np.float32)[None, None, :] * (lip_wear[..., None] * 0.45)
    st_met = np.clip(st_met + lip_wear * 0.14, 0.55, 0.98)
    st_sm = np.clip(st_sm + lip_wear * 0.30, 0.22, 0.84)

    # Authentic 45-degree mitered corner weld scar & crisp flaky amber-brown surface rust RIGHT on corner welds (U near 0 & 1 — user_ref03!)
    # With 16cm corner UV zone mapped to u=[0..0.22], 0.055 UV = ~4.0cm physical rust patch with square macro texels (zero horizontal stretch!)
    dist_corner = np.minimum(uu, 1.0 - uu)
    rust_n = fbm(S, [(18, 0.40), (54, 0.35), (160, 0.25)], seed=667)
    rust_speck = rng_st.random((S, S), dtype=np.float32)
    rust_flake = np.clip((rust_n - 0.36) * 3.4 + (rust_speck - 0.5) * 0.32, 0.0, 1.0)
    rust_blob = np.exp(-((dist_corner / 0.052) ** 2.1)) * rust_flake
    # Focus amber rust right on the 45-deg outer corner weld face & arris (user_ref03 lower-right!)
    rust_focus = (0.40 + 0.70 * np.exp(-(((vv - 0.30) / 0.24) ** 2)))
    rust_mask = np.clip(rust_blob * rust_focus * 1.28, 0.0, 0.94)
    # Crisp dark weld/miter groove at the very corner edge (dist_corner < 0.0055 -> ~4mm seam shadow)
    miter_groove = np.exp(-((dist_corner / 0.0050) ** 2)) * 0.70

    # Rich amber-oxide rust gradient (deep iron-oxide core -> warm amber orange-brown halo!)
    rust_deep = np.array([0.32, 0.14, 0.05], dtype=np.float32)[None, None, :]
    rust_amber = np.array([0.56, 0.26, 0.08], dtype=np.float32)[None, None, :]
    rust_col = rust_amber * (1.0 - rust_n[..., None] * 0.45) + rust_deep * (rust_n[..., None] * 0.45)

    st_alb = st_alb * (1.0 - rust_mask[..., None]) + rust_col * rust_mask[..., None]
    st_alb *= (1.0 - miter_groove[..., None] * 0.55)
    st_met = np.clip(st_met * (1.0 - rust_mask * 0.85), 0.05, 0.98)
    st_sm = np.clip(st_sm * (1.0 - rust_mask * 0.72) + rust_mask * 0.12, 0.08, 0.84)
    st_h = np.clip(st_h + rust_mask * (rust_n - 0.45) * 0.35 - miter_groove * 0.45, 0.0, 1.0)
    st_ao = np.clip(st_ao - rust_mask * 0.28 - miter_groove * 0.45, 0.25, 1.0)

    save_pbr_set("curb_angle_steel", st_alb, st_h, st_met, st_ao, st_sm, normal_strength=2.4)


# ==============================================================================
# 2. Blender 5.3 Geometry Builders
# ==============================================================================

def add_box_uv(bm: bmesh.types.BMesh, uv_scale: float = 0.5):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * uv_scale, co.y * uv_scale
            elif ax >= ay and ax >= az:
                u, v = co.y * uv_scale, co.z * uv_scale
            else:
                u, v = co.x * uv_scale, co.z * uv_scale
            loop[uv_layer].uv = (u, v)


def create_mesh_obj(name: str, bm: bmesh.types.BMesh, uv_scale: float = 0.5, smooth: bool = False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    add_box_uv(bm, uv_scale=uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def bm_add_box(bm: bmesh.types.BMesh, center, size, bevel: float = 0.0):
    cx, cy, cz = center
    sx, sy, sz = size
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    if bevel > 0.0:
        verts = ret["verts"]
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)


def bm_add_oriented_bar(bm: bmesh.types.BMesh, p0, p1, width: float, thickness: float, normal_hint=(0.0, 0.0, 1.0)):
    """Add a sharp rectangular bar/strip from p0 to p1 with local Z aligned along normal_hint."""
    v0, v1 = Vector(p0), Vector(p1)
    axis_y = v1 - v0
    length = axis_y.length
    if length < 1e-4:
        return
    axis_y.normalize()
    n = Vector(normal_hint).normalized()
    axis_x = axis_y.cross(n)
    if axis_x.length < 1e-4:
        axis_x = axis_y.cross(Vector((1, 0, 0)))
    axis_x.normalize()
    axis_z = axis_x.cross(axis_y).normalized()
    mid = (v0 + v1) * 0.5
    rot = Matrix((
        (axis_x.x, axis_y.x, axis_z.x, mid.x),
        (axis_x.y, axis_y.y, axis_z.y, mid.y),
        (axis_x.z, axis_y.z, axis_z.z, mid.z),
        (0.0,      0.0,      0.0,      1.0),
    ))
    mat = rot @ Matrix.Diagonal((width, length, thickness, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def bm_add_cylinder(bm: bmesh.types.BMesh, p0, p1, radius: float, segs: int = 12):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-4:
        return
    mid = (v0 + v1) * 0.5
    quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=length, matrix=mat)


def _add_hollow_window(bm_frame, bm_glass, bm_sill, wall_x: float, wy: float, wz: float, ww: float, wh: float, ft: float = 0.085, add_sill: bool = True):
    fx = wall_x + 0.055
    bm_add_box(bm_frame, (fx, wy - ww * 0.5 + ft * 0.5, wz), (0.14, ft, wh), bevel=0.010)
    bm_add_box(bm_frame, (fx, wy + ww * 0.5 - ft * 0.5, wz), (0.14, ft, wh), bevel=0.010)
    bm_add_box(bm_frame, (fx, wy, wz + wh * 0.5 - ft * 0.5), (0.14, ww, ft), bevel=0.010)
    bm_add_box(bm_frame, (fx, wy, wz - wh * 0.5 + ft * 0.5), (0.14, ww, ft), bevel=0.010)
    sx = wall_x + 0.030
    bm_add_box(bm_frame, (sx, wy - ww * 0.5 + ft * 1.25, wz), (0.06, 0.045, wh - ft * 1.8))
    bm_add_box(bm_frame, (sx, wy + ww * 0.5 - ft * 1.25, wz), (0.06, 0.045, wh - ft * 1.8))
    bm_add_box(bm_frame, (sx, wy, wz + wh * 0.5 - ft * 1.25), (0.06, ww - ft * 1.8, 0.045))
    bm_add_box(bm_frame, (sx, wy, wz - wh * 0.5 + ft * 1.25), (0.06, ww - ft * 1.8, 0.045))
    bm_add_box(bm_glass, (wall_x + 0.022, wy, wz), (0.022, ww - ft * 1.9, wh - ft * 1.9))
    if add_sill:
        bm_add_box(bm_sill, (wall_x + 0.135, wy, wz - wh * 0.5 - 0.025), (0.24, ww + 0.10, 0.05), bevel=0.008)


# ==============================================================================
# 3. Reference-Photo Upgrades: Konfetti (+5.8m Longer + Balcony/Stairs),
#    Sharp Metal-Edged Hubba, Dark Asphalt & Pyra Seams
# ==============================================================================

def upgrade_konfetti_architecture():
    """Extend Jugendtreff Konfetti +5.8m South (Photo 3), add exterior covered porch + balcony railing
    + open metal staircase (Photos 1 & 3), 10 upper recessed windows, battens, gutters & chimney."""
    for o in [o for o in bpy.data.objects if o.name.startswith("scenery_konfetti_window_")]:
        bpy.data.objects.remove(o, do_unlink=True)

    # Extend Konfetti / Vereinsheim SV Ambergau Bockenem in WORLD-SPACE Y (obj_import rotates local Y->Z!)
    # Original World Y=[-14.71..+13.56] -> extend +9.80m South (+Y -> +23.36) and -3.80m North (-Y -> -18.51)!
    EXT_SOUTH = 9.80
    EXT_NORTH = 3.80
    for name in ("scenery_konfetti_walls", "scenery_konfetti_white_base", "scenery_konfetti_roof"):
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != 'MESH':
            continue
        mw = obj.matrix_world
        mwi = mw.inverted()
        wys = [(mw @ v.co).y for v in obj.data.vertices]
        max_wy, min_wy = max(wys), min(wys)
        for v in obj.data.vertices:
            wp = mw @ v.co
            if wp.y >= max_wy - 0.60:
                wp.y += EXT_SOUTH
                v.co = mwi @ wp
            elif wp.y <= min_wy + 0.60:
                wp.y -= EXT_NORTH
                v.co = mwi @ wp
        obj.data.update()

    wall_obj = bpy.data.objects.get("scenery_konfetti_walls")
    base_obj = bpy.data.objects.get("scenery_konfetti_white_base")
    wood_face_x = max((wall_obj.matrix_world @ v.co).x for v in wall_obj.data.vertices) if wall_obj else -13.75
    base_face_x = max((base_obj.matrix_world @ v.co).x for v in base_obj.data.vertices) if base_obj else -13.80
    south_y = max((wall_obj.matrix_world @ v.co).y for v in wall_obj.data.vertices) if wall_obj else 23.36
    north_y = min((wall_obj.matrix_world @ v.co).y for v in wall_obj.data.vertices) if wall_obj else -18.51
    mid_y = (north_y + south_y) * 0.5
    total_len = south_y - north_y
    print(f"[BlenderHQ v3] Konfetti+Vereinsheim real length: Y=[{north_y:.2f}..{south_y:.2f}] (len={total_len:.2f}m), wood_x={wood_face_x:.4f}")

    # Upper-floor window/door openings defined BEFORE battens so vertical wood battens stop cleanly at frames!
    # (-16.6 removed because it sat buried inside scenery_north_annex_walls; -13.5 shifted to -12.5 clear of Annex eaves at Y=-13.74)
    win_ys = [-12.5, -9.8, -7.1, -0.1, 2.8, 5.7, 8.6, 11.5, 14.4, 17.3, 20.2, 22.1]
    upper_openings = [(-3.4, 4.35, 1.05, 2.15)] + [(wy, 4.82, 1.06, 1.36) for wy in win_ys]

    # 1. 3D Vertical Wood Battens along full 42m West facade (stopping cleanly above/below every opening!)
    bm_battens = bmesh.new()
    z_lo, z_hi = 3.06, 6.42
    y = north_y + 0.16
    while y <= south_y - 0.10:
        # Clip vertical batten around any overlapping upper-floor window/door opening
        segs = [(z_lo, z_hi)]
        for owy, owz, oww, owh in upper_openings:
            if abs(y - owy) < oww * 0.5 + 0.04:
                oz0, oz1 = owz - owh * 0.5, owz + owh * 0.5
                next_segs = []
                for sa, sb in segs:
                    if sb <= oz0 or sa >= oz1:
                        next_segs.append((sa, sb))
                    else:
                        if oz0 - sa > 0.05:
                            next_segs.append((sa, oz0))
                        if sb - oz1 > 0.05:
                            next_segs.append((oz1, sb))
                segs = next_segs
        for sa, sb in segs:
            if sb - sa > 0.05:
                bm_add_box(bm_battens, (wood_face_x + 0.034, y, (sa + sb) * 0.5), (0.072, 0.042, sb - sa))
        y += 0.26
    bm_add_box(bm_battens, (wood_face_x + 0.045, mid_y, 3.06), (0.15, total_len + 0.12, 0.095), bevel=0.012)
    bm_add_box(bm_battens, (wood_face_x + 0.48, mid_y, 6.28), (0.085, total_len + 0.72, 0.20))

    # Covered Porch Canopy positioned right behind the North end of the Center Pyramid (exact match to Photo 3 & Aerial 2/3!)
    canopy_y0, canopy_y1 = -5.6, -1.2
    canopy_ym = (canopy_y0 + canopy_y1) * 0.5
    canopy_len = canopy_y1 - canopy_y0
    canopy_out = 2.05
    bm_add_box(bm_battens, (base_face_x + canopy_out * 0.5, canopy_ym, 3.04), (canopy_out, canopy_len, 0.42), bevel=0.012)
    for py in (canopy_y0 + 0.14, canopy_y1 - 0.14):
        bm_add_box(bm_battens, (base_face_x + canopy_out - 0.12, py, 1.45), (0.14, 0.14, 2.90))
    create_mesh_obj("scenery_konfetti_walls_3d_battens", bm_battens, uv_scale=0.5)

    # 2. Recessed Hollow Dark-Green Windows (clear of North Annex & proud of wood cladding so ZERO Z-fighting!)
    bm_wframe = bmesh.new()
    bm_wglass = bmesh.new()
    bm_wsill = bmesh.new()

    # Upper-floor green-framed balcony door opening onto the canopy roof (Photo 3!)
    _add_hollow_window(bm_wframe, bm_wglass, bm_wsill, wood_face_x + 0.045, -3.4, 4.35, 1.05, 2.15, ft=0.085, add_sill=False)
    for wy in win_ys:
        _add_hollow_window(bm_wframe, bm_wglass, bm_wsill, wood_face_x + 0.045, wy, 4.82, 1.06, 1.36, ft=0.085, add_sill=True)

    # Ground-floor entrance doors under the canopy + matching ground-floor windows clear of Annex & exterior staircase foot (Y=2.65)
    _add_hollow_window(bm_wframe, bm_wglass, bm_wsill, base_face_x + 0.015, -3.4, 1.35, 2.40, 2.60, ft=0.10, add_sill=False)
    bm_add_box(bm_wframe, (base_face_x + 0.060, -3.4, 1.35), (0.10, 0.08, 2.52))
    for gwy in [-12.5, -9.8, -7.1, 5.7, 8.6, 11.5, 14.4, 17.3, 20.2]:
        _add_hollow_window(bm_wframe, bm_wglass, bm_wsill, base_face_x + 0.015, gwy, 1.65, 1.08, 1.34, ft=0.085, add_sill=True)

    # White eaves soffit underside along full extended roof
    bm_add_box(bm_wsill, (wood_face_x + 0.24, mid_y, 6.26), (0.55, total_len + 0.68, 0.06))
    create_mesh_obj("scenery_konfetti_window_frame_3d", bm_wframe, uv_scale=1.0)
    create_mesh_obj("scenery_konfetti_window_glass_3d", bm_wglass, uv_scale=1.0)
    create_mesh_obj("scenery_konfetti_white_base_sills_soffit", bm_wsill, uv_scale=0.5)

    # 3. Galvanized Steel: Rain Gutters & Downspouts + Balcony Railing + Exterior Staircase (Photos 1 & 3!)
    bm_metal = bmesh.new()
    gx = wood_face_x + 0.56
    bm_add_cylinder(bm_metal, (gx, north_y - 0.35, 6.26), (gx, south_y + 0.35, 6.26), radius=0.075, segs=12)
    gy = north_y
    while gy <= south_y:
        bm_add_box(bm_metal, (gx - 0.06, gy, 6.30), (0.16, 0.03, 0.025))
        gy += 1.45
    for dy in [-13.55, -5.85, 7.15, south_y - 0.14]:
        px = wood_face_x + 0.12
        bm_add_cylinder(bm_metal, (gx, dy, 6.24), (px, dy, 5.85), radius=0.052, segs=10)
        bm_add_cylinder(bm_metal, (px, dy, 5.85), (px, dy, 0.02), radius=0.052, segs=10)
        for cz in [1.2, 3.0, 4.8]:
            bm_add_box(bm_metal, (wood_face_x + 0.06, dy, cz), (0.14, 0.13, 0.035))

    # Upper Balcony Galvanized Railing on top of Porch Canopy (Z = 3.25 .. 4.25, Photo 3!)
    bx_out = base_face_x + canopy_out - 0.06
    rz0, rz1 = 3.25, 4.25
    # Top & mid rails (West front, North end, South partial)
    bm_add_cylinder(bm_metal, (bx_out, canopy_y0, rz1), (bx_out, canopy_y1, rz1), radius=0.026, segs=8)
    bm_add_cylinder(bm_metal, (bx_out, canopy_y0, rz0 + 0.12), (bx_out, canopy_y1, rz0 + 0.12), radius=0.020, segs=8)
    bm_add_cylinder(bm_metal, (base_face_x + 0.05, canopy_y0, rz1), (bx_out, canopy_y0, rz1), radius=0.026, segs=8)
    bm_add_cylinder(bm_metal, (base_face_x + 0.05, canopy_y1, rz1), (bx_out - 0.95, canopy_y1, rz1), radius=0.026, segs=8)
    # Vertical pickets along balcony front
    py = canopy_y0
    while py <= canopy_y1 + 0.01:
        bm_add_cylinder(bm_metal, (bx_out, py, rz0), (bx_out, py, rz1), radius=0.013, segs=6)
        py += 0.18
    for px_p in np.linspace(base_face_x + 0.15, bx_out, 10):
        bm_add_cylinder(bm_metal, (px_p, canopy_y0, rz0), (px_p, canopy_y0, rz1), radius=0.013, segs=6)

    # Open Galvanized Steel Exterior Staircase descending South from canopy (Y = -7.2 -> -3.4, Z = 3.22 -> 0.02, Photos 1 & 3!)
    st_x0, st_x1 = bx_out - 0.92, bx_out - 0.04
    st_y0, st_y1 = canopy_y1, canopy_y1 + 3.85
    st_z0, st_z1 = 3.22, 0.02
    # Diagonal steel stringers + handrails
    for sx in (st_x0, st_x1):
        bm_add_oriented_bar(bm_metal, (sx, st_y0, st_z0 - 0.10), (sx, st_y1, st_z1), width=0.04, thickness=0.18, normal_hint=(0, 0, 1))
        bm_add_cylinder(bm_metal, (sx, st_y0, st_z0 + 0.96), (sx, st_y1, st_z1 + 0.96), radius=0.024, segs=8)
        bm_add_cylinder(bm_metal, (sx, st_y1, st_z1), (sx, st_y1, st_z1 + 0.98), radius=0.024, segs=8)
        bm_add_cylinder(bm_metal, (sx, (st_y0 + st_y1) * 0.5, (st_z0 + st_z1) * 0.5), (sx, (st_y0 + st_y1) * 0.5, (st_z0 + st_z1) * 0.5 + 0.96), radius=0.020, segs=8)
    # 14 galvanized stair treads
    n_steps = 14
    for si in range(n_steps):
        frac = (si + 0.5) / n_steps
        sy = st_y0 + (st_y1 - st_y0) * frac
        sz = st_z0 + (st_z1 - st_z0) * frac
        bm_add_box(bm_metal, ((st_x0 + st_x1) * 0.5, sy, sz), (st_x1 - st_x0, 0.25, 0.035))

    # Galvanized steel bike rack near Konfetti entrance + lamp posts along West path
    for bi in range(6):
        by = -12.6 + bi * 0.40
        bm_add_cylinder(bm_metal, (base_face_x + 1.05, by, 0.0), (base_face_x + 1.05, by, 0.72), radius=0.022, segs=8)
        bm_add_cylinder(bm_metal, (base_face_x + 1.55, by, 0.0), (base_face_x + 1.55, by, 0.72), radius=0.022, segs=8)
        bm_add_cylinder(bm_metal, (base_face_x + 1.05, by, 0.72), (base_face_x + 1.55, by, 0.72), radius=0.022, segs=8)
    for ly in [-13.5, 4.5]:
        bm_add_cylinder(bm_metal, (17.9, ly, 0.0), (17.9, ly, 5.4), radius=0.055, segs=10)
        bm_add_cylinder(bm_metal, (17.9, ly, 5.4), (17.1, ly, 5.65), radius=0.042, segs=10)
        bm_add_box(bm_metal, (16.95, ly, 5.64), (0.48, 0.22, 0.10), bevel=0.015)
    create_mesh_obj("scenery_konfetti_metal_gutters", bm_metal, uv_scale=1.5, smooth=True)

    # 4. Red-Brick Chimney on North Annex Roof + small upper ridge chimney (Photo 3!) + Roof Ridge Cap
    bm_chimney = bmesh.new()
    bm_add_box(bm_chimney, (-15.8, -17.5, 8.95), (0.72, 0.72, 2.10), bevel=0.015)
    bm_add_box(bm_chimney, (-18.97, -1.8, 10.25), (0.52, 0.52, 1.35), bevel=0.012)
    create_mesh_obj("scenery_konfetti_brick_border_chimney", bm_chimney, uv_scale=0.8)

    bm_ridge = bmesh.new()
    bm_add_cylinder(bm_ridge, (-18.97, north_y - 0.35, 9.88), (-18.97, south_y + 0.35, 9.88), radius=0.14, segs=8)
    bm_add_box(bm_ridge, (-15.8, -17.5, 10.03), (0.82, 0.82, 0.08), bevel=0.01)
    create_mesh_obj("scenery_konfetti_roof_ridge_cap", bm_ridge, uv_scale=0.6)


def upgrade_hubba_sharp_metal_edges_and_dark_seams():
    """1. Replace round Hubba coping pipes with razor-sharp 90-degree flat galvanized L-angle metal edges (Photo 1).
    2. Add dark bitumen longitudinal paving lane seams on the Asphalt pad (Photos 2, 3).
    3. Add authentic dark precast module joint seams across the Center Pyramid / Funbox (Photos 2, 3, 4)."""

    # --- A) REMOVE round coping pipes on the Pyra Hubba ---
    removed_pipes = 0
    for o in list(bpy.data.objects):
        if o.name.lower().startswith("center_populaer_funbox_metal_hubba_coping"):
            bpy.data.objects.remove(o, do_unlink=True)
            removed_pipes += 1
    print(f"[BlenderHQ v3] Removed {removed_pipes} round Hubba coping pipes -> replacing with sharp L-angle metal edges.")

    # --- B) BUILD sharp 90-degree flat galvanized L-angle steel edges wrapping ALL corners of the Hubba (Photo 1) ---
    # Exact Hubba bounds: X in [-4.97 .. -4.42], Y=[-4.80 (Z=0.50), -1.87 (Z=1.22), +0.72 (Z=1.22), +3.65 (Z=0.50)]
    xL, xR = -4.97, -4.42
    yN, yTN, yTS, yS = -4.80, -1.87, 0.72, 3.65
    zEnd, zTop = 0.50, 1.22
    flange = 0.056  # 5.6 cm crisp flat steel angle flange width (Photo 1!)
    thick = 0.008   # 8mm crisp steel plate (4mm proud of concrete face, zero Z-fighting!)

    bm_ang = bmesh.new()
    # Slope unit normals for North & South slopes
    n_north = Vector((0.0, -(zTop - zEnd), (yTN - yN))).normalized()
    n_south = Vector((0.0, +(zTop - zEnd), (yS - yTS))).normalized()

    for sx, side_sign in ((xL, -1.0), (xR, +1.0)):
        inward = -side_sign * (flange * 0.5)
        side_x = sx + side_sign * 0.003
        # 1. Top horizontal flange + vertical side flange along NORTH slope
        p0 = Vector((sx + inward, yN, zEnd)) + n_north * 0.003
        p1 = Vector((sx + inward, yTN, zTop)) + n_north * 0.003
        bm_add_oriented_bar(bm_ang, p0, p1, width=flange, thickness=thick, normal_hint=n_north)
        p0s = Vector((side_x, yN, zEnd - flange * 0.5))
        p1s = Vector((side_x, yTN, zTop - flange * 0.5))
        bm_add_oriented_bar(bm_ang, p0s, p1s, width=flange, thickness=thick, normal_hint=(side_sign, 0.0, 0.0))

        # 2. Top horizontal flange + vertical side flange along FLAT TOP
        bm_add_box(bm_ang, (sx + inward, (yTN + yTS) * 0.5, zTop + 0.003), (flange, yTS - yTN + 0.015, thick))
        bm_add_box(bm_ang, (side_x, (yTN + yTS) * 0.5, zTop - flange * 0.5), (thick, yTS - yTN + 0.015, flange))

        # 3. Top horizontal flange + vertical side flange along SOUTH slope
        q0 = Vector((sx + inward, yTS, zTop)) + n_south * 0.003
        q1 = Vector((sx + inward, yS, zEnd)) + n_south * 0.003
        bm_add_oriented_bar(bm_ang, q0, q1, width=flange, thickness=thick, normal_hint=n_south)
        q0s = Vector((side_x, yTS, zTop - flange * 0.5))
        q1s = Vector((side_x, yS, zEnd - flange * 0.5))
        bm_add_oriented_bar(bm_ang, q0s, q1s, width=flange, thickness=thick, normal_hint=(side_sign, 0.0, 0.0))

        # 4. Vertical front & back corner L-angles down to ground (Z = 0.00 .. 0.50, Photo 1!)
        for ey, end_sign in ((yN, -1.0), (yS, +1.0)):
            bm_add_box(bm_ang, (side_x, ey - end_sign * flange * 0.5, zEnd * 0.5), (thick, flange, zEnd + 0.006))
            bm_add_box(bm_ang, (sx + inward, ey + end_sign * 0.003, zEnd * 0.5), (flange, thick, zEnd + 0.006))

    # 5. Horizontal end-cap top L-angles across North & South ends (Photo 1!)
    xm = (xL + xR) * 0.5
    xw = (xR - xL) + 0.012
    for ey, end_sign, n_sl in ((yN, -1.0, n_north), (yS, +1.0, n_south)):
        bm_add_box(bm_ang, (xm, ey + end_sign * 0.003, zEnd - flange * 0.5), (xw, thick, flange))
        c_top = Vector((xm, ey - end_sign * flange * 0.5, zEnd)) + n_sl * 0.003
        bm_add_box(bm_ang, (c_top.x, c_top.y, c_top.z), (xw, flange, thick))

    create_mesh_obj("center_populaer_funbox_metal_hubba_angles", bm_ang, uv_scale=2.0, smooth=False)

    # --- C) DARK BITUMEN PAVING SEAMS ON ASPHALT + DARK PRECAST MODULE SEAMS ON PYRA (Photos 2, 3, 4!) ---
    # Named *_wheelie_bin_rubber so BockenemMapBuilder assigns dark matte bitumen-tar material (no collider!)
    bm_seams = bmesh.new()

    # 1. Asphalt longitudinal N-S bitumen paving lane seams (subtle dark charcoal tar lines, flush 1.5mm!)
    for ax in (-8.25, -4.40, -0.55, 3.30, 7.15, 11.00, 14.40):
        bm_add_box(bm_seams, (ax, -0.86, 0.0014), (0.022, 33.15, 0.0022))

    # 2. Crisp dark precast concrete module joint seams on the Center Pyramid / Funbox (user_ref01!)
    fn_north = Vector((0.0, -0.83, 2.93)).normalized()
    fn_south = Vector((0.0, +0.83, 2.93)).normalized()
    fn_west = Vector((+0.83, 0.0, 2.48)).normalized()
    seam_w = 0.020
    seam_t = 0.004

    # (i) Iconic longitudinal dark seam at X = -1.93 running straight up North bank, over deck, down South bank!
    bm_add_oriented_bar(bm_seams, Vector((-1.93, -4.80, 0.00)) + fn_north * 0.0035,
                        Vector((-1.93, -1.87, 0.83)) + fn_north * 0.0035, seam_w, seam_t, normal_hint=fn_north)
    bm_add_box(bm_seams, (-1.93, (-1.87 + 0.72) * 0.5, 0.83 + 0.0025), (seam_w, 0.72 - (-1.87) + 0.02, seam_t))
    bm_add_oriented_bar(bm_seams, Vector((-1.93, 0.72, 0.83)) + fn_south * 0.0035,
                        Vector((-1.93, 3.65, 0.00)) + fn_south * 0.0035, seam_w, seam_t, normal_hint=fn_south)

    # (ii) TWO iconic dark transverse module seams running straight down the West hip bank (Y=-1.87 & Y=+0.72)
    bm_add_oriented_bar(bm_seams, Vector((-1.93, -1.87, 0.83)) + fn_west * 0.0035,
                        Vector((0.55, -1.87, 0.00)) + fn_west * 0.0035, seam_w, seam_t, normal_hint=fn_west)
    bm_add_oriented_bar(bm_seams, Vector((-1.93, 0.72, 0.83)) + fn_west * 0.0035,
                        Vector((0.55, 0.72, 0.00)) + fn_west * 0.0035, seam_w, seam_t, normal_hint=fn_west)

    # (iii) Deck-to-bank crest seams across the straight top (X in [-4.45..-1.93], Z=0.832, zero Z-fighting!)
    bm_add_box(bm_seams, ((-4.45 - 1.93) * 0.5, -1.87, 0.832), (2.52, 0.018, seam_t))
    bm_add_box(bm_seams, ((-4.45 - 1.93) * 0.5,  0.72, 0.832), (2.52, 0.018, seam_t))

    create_mesh_obj("scenery_seams_wheelie_bin_rubber", bm_seams, uv_scale=1.0, smooth=False)


def _create_mesh_keep_uv(name: str, bm: bmesh.types.BMesh, smooth: bool = False, recalc_normals: bool = True):
    """Finalize BMesh preserving custom UVs (used by unique-UV hero quarter, curb & angle iron!)."""
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _bm_add_beveled_toeplate(bm: bmesh.types.BMesh, p_front_l, p_front_r, p_back_r, p_back_l, h_front: float = 0.0025, h_back: float = 0.016):
    """Add a beveled steel wedge ground toe-plate (Anfahrblech) flush with asphalt at front, tapering up to concrete ramp."""
    fl0 = bm.verts.new((p_front_l[0], p_front_l[1], 0.0))
    fr0 = bm.verts.new((p_front_r[0], p_front_r[1], 0.0))
    br0 = bm.verts.new((p_back_r[0], p_back_r[1], 0.0))
    bl0 = bm.verts.new((p_back_l[0], p_back_l[1], 0.0))

    fl1 = bm.verts.new((p_front_l[0], p_front_l[1], h_front))
    fr1 = bm.verts.new((p_front_r[0], p_front_r[1], h_front))
    br1 = bm.verts.new((p_back_r[0], p_back_r[1], h_back))
    bl1 = bm.verts.new((p_back_l[0], p_back_l[1], h_back))

    bm.faces.new((fl1, fr1, br1, bl1))  # sloped top riding wedge
    bm.faces.new((fl0, bl0, br0, fr0))  # underside
    bm.faces.new((fl0, fr0, fr1, fl1))  # thin leading asphalt lip
    bm.faces.new((br0, bl0, bl1, br1))  # back against concrete
    bm.faces.new((bl0, fl0, fl1, bl1))  # side L
    bm.faces.new((fr0, br0, br1, fr1))  # side R


def _build_square_tube_guardrail(bm: bmesh.types.BMesh, x_e: float, x_w: float, y_f: float, y_b: float, z_deck: float, rail_h: float, back_bays_pickets: int = 7, side_slats: int = 19):
    """Build authentic Populaer 3-sided galvanized SQUARE-TUBE safety railing (user_ref01 & user_ref02):
    - 5 beveled 44x44mm square posts with bolted 100x100mm base flange plates & post caps
    - Top handrail (42x30mm), upper picket rail (32x22mm, 12cm below top), lower picket rail (32x22mm, 9cm above deck)
    - 2 equal back bays of vertical rectangular pickets
    - Tightly spaced vertical rectangular side-return slats (reading solid-slotted at oblique angles!)"""
    x_c = 0.5 * (x_e + x_w)
    z_top = z_deck + rail_h
    z_upper = z_top - 0.125
    z_lower = z_deck + 0.090
    post_h = rail_h + 0.032  # posts extend ~3cm above top rail center with crisp cap

    # 5 vertical square posts + bolted concrete deck flange plates
    for px, py in ((x_e, y_f), (x_e, y_b), (x_c, y_b), (x_w, y_b), (x_w, y_f)):
        bm_add_box(bm, (px, py, z_deck + post_h * 0.5), (0.044, 0.044, post_h), bevel=0.0025)
        # Welded square post cap
        bm_add_box(bm, (px, py, z_deck + post_h + 0.004), (0.050, 0.050, 0.008), bevel=0.0015)
        # Concrete mounting base flange plate + 4 anchor bolt heads
        bm_add_box(bm, (px, py, z_deck + 0.006), (0.102, 0.102, 0.012), bevel=0.002)
        for bx in (-0.034, 0.034):
            for by in (-0.034, 0.034):
                bm_add_box(bm, (px + bx, py + by, z_deck + 0.016), (0.012, 0.012, 0.008))

    # 3 horizontal rectangular rails (top handrail, upper picket bar, lower picket bar)
    w_back = abs(x_w - x_e)
    d_side = abs(y_b - y_f)
    y_mid = 0.5 * (y_f + y_b)
    for rz, rw, rh in ((z_top, 0.042, 0.030), (z_upper, 0.032, 0.022), (z_lower, 0.032, 0.022)):
        # Back horizontal rail
        bm_add_box(bm, (x_c, y_b, rz), (w_back, rw, rh), bevel=0.002)
        # Left (East) & Right (West) side return horizontal rails
        bm_add_box(bm, (x_e, y_mid, rz), (rw, d_side, rh), bevel=0.002)
        bm_add_box(bm, (x_w, y_mid, rz), (rw, d_side, rh), bevel=0.002)

    picket_h = (z_upper - z_lower) - 0.008
    picket_zc = 0.5 * (z_lower + z_upper)

    # Back 2 bays: crisp vertical rectangular pickets (7 per bay matching user_ref02!)
    for bx0, bx1 in ((x_e, x_c), (x_c, x_w)):
        for i in range(1, back_bays_pickets + 1):
            t = i / (back_bays_pickets + 1)
            px = bx0 + (bx1 - bx0) * t
            bm_add_box(bm, (px, y_b, picket_zc), (0.016, 0.016, picket_h), bevel=0.0012)

    # Left & Right side returns: tighter vertical rectangular louver slats (16x26mm, ~6.4cm pitch)
    # Creates authentic slotted/solid-at-oblique-angle side panels matching user_ref01 & user_ref02!
    for sx in (x_e, x_w):
        for i in range(1, side_slats + 1):
            t = i / (side_slats + 1)
            py = y_f + (y_b - y_f) * t
            bm_add_box(bm, (sx, py, picket_zc), (0.026, 0.016, picket_h), bevel=0.0012)


def upgrade_south_quarter_and_railings():
    """Upgrade South Quarterpipe, Roll-in & Pyramid toe-plates and safety railings to match user_ref01 & user_ref02:
    1. Rebuild south_populaer_quarter with 28-seg smooth curve, 3D diagonal precast mold seams,
       24-seg recessed crane-lifting anchor pits (Transportanker), and unique UVs for quarter_concrete_*.
    2. Upgrade ALL ramp ground toe-plates (Quarter, Roll-in, Pyramid) to mitered beveled blue-grey steel wedges,
       plus add crisp blue-grey top deck lip collar & 24-seg smooth coping pipe on South Quarter.
    3. Replace 8-seg round cylinder guardrails on Quarter & Roll-in with AAA square-tube safety railings."""

    # --- A) REBUILD SOUTH QUARTERPIPE WITH UNIQUE UVS, 3D DIAGONAL SEAMS & RECESSED ANCHOR PITS ---
    old_q = bpy.data.objects.get("south_populaer_quarter")
    if old_q is not None:
        bpy.data.objects.remove(old_q, do_unlink=True)

    # Exact scaled layout dimensions: BlX in [-4.80125, -1.63875], BlY in [9.68895, 13.3975], BlZ in [0, 1.725]
    x_e, x_w = -4.80125, -1.63875
    y_lip, y_back = 11.9600, 13.3975
    h_q = 1.7250
    r_q = 2.3575
    theta_max = math.acos((r_q - h_q) / r_q)
    run_len = r_q * math.sin(theta_max)
    y_foot = y_lip - run_len  # 9.68895

    n_arc = 28
    curve_yz = []
    arc_s = [0.0]
    for i in range(n_arc + 1):
        t = i / n_arc  # 0 at foot (y=y_foot, z=0) -> 1 at lip (y=y_lip, z=h_q)
        ang = theta_max * t
        yc = y_foot + r_q * math.sin(ang)
        zc = r_q * (1.0 - math.cos(ang))
        curve_yz.append((yc, zc))
        if i > 0:
            arc_s.append(arc_s[-1] + math.hypot(yc - curve_yz[i - 1][0], zc - curve_yz[i - 1][1]))
    total_arc = arc_s[-1]

    bm_q = bmesh.new()
    uv_q = bm_q.loops.layers.uv.verify()

    def _orient_face(f, want_dir: Vector):
        f.normal_update()
        if f.normal.dot(want_dir) < 0.0:
            f.normal_flip()

    # 1. Front curved transition face (mapped to unique UV U=[0.02..0.98], V=[0.47..0.98])
    v_e_curve = [bm_q.verts.new((x_e, yc, zc)) for yc, zc in curve_yz]
    v_w_curve = [bm_q.verts.new((x_w, yc, zc)) for yc, zc in curve_yz]
    for i in range(n_arc):
        v0 = 0.47 + 0.51 * (arc_s[i] / total_arc)
        v1 = 0.47 + 0.51 * (arc_s[i + 1] / total_arc)
        # Outward normal faces -BlY (North in Unity) and +BlZ (Up)!
        f = bm_q.faces.new((v_e_curve[i], v_w_curve[i], v_w_curve[i + 1], v_e_curve[i + 1]))
        _orient_face(f, Vector((0.0, -1.0, 0.8)))
        f.smooth = True
        for lp in f.loops:
            ux = 0.02 + 0.96 * ((lp.vert.co.x - x_e) / (x_w - x_e))
            vz = v0 if abs(lp.vert.co.z - curve_yz[i][1]) < abs(lp.vert.co.z - curve_yz[i + 1][1]) else v1
            lp[uv_q].uv = (ux, vz)

    # 2. Top deck (+Z), back wall (+Y), bottom cap (-Z) — explicitly oriented outward!
    vd_be = bm_q.verts.new((x_e, y_back, h_q))
    vd_bw = bm_q.verts.new((x_w, y_back, h_q))
    vb_be = bm_q.verts.new((x_e, y_back, 0.0))
    vb_bw = bm_q.verts.new((x_w, y_back, 0.0))

    f_deck = bm_q.faces.new((v_e_curve[-1], v_w_curve[-1], vd_bw, vd_be))
    _orient_face(f_deck, Vector((0.0, 0.0, 1.0)))
    for lp, uv_c in zip(f_deck.loops, [(0.54, 0.14), (0.94, 0.14), (0.94, 0.36), (0.54, 0.36)]):
        lp[uv_q].uv = uv_c

    f_back = bm_q.faces.new((vd_be, vd_bw, vb_bw, vb_be))
    _orient_face(f_back, Vector((0.0, 1.0, 0.0)))
    for lp, uv_c in zip(f_back.loops, [(0.54, 0.38), (0.94, 0.38), (0.94, 0.06), (0.54, 0.06)]):
        lp[uv_q].uv = uv_c

    f_bot = bm_q.faces.new((vb_be, vb_bw, v_w_curve[0], v_e_curve[0]))
    _orient_face(f_bot, Vector((0.0, 0.0, -1.0)))
    for lp, uv_c in zip(f_bot.loops, [(0.54, 0.06), (0.94, 0.06), (0.94, 0.38), (0.54, 0.38)]):
        lp[uv_q].uv = uv_c

    # 3. West (+BlX) & East (-BlX) Side Cheeks — explicitly oriented outward (ZERO flipped normals!)
    def _build_side_cheek_with_pits(sx: float, out_sign: float, u_lo: float, u_hi: float):
        y_sb = y_foot + 0.56
        y_st = y_lip + 0.24
        groove_hw = 0.008
        groove_d = 0.009
        dark_uv = (0.978, 0.018)

        def uv_cheek(py: float, pz: float):
            ut = (py - y_foot) / (y_back - y_foot)
            vt = pz / h_q
            return (u_lo + (u_hi - u_lo) * ut, 0.02 + 0.40 * vt)

        c_verts = [bm_q.verts.new((sx, yc, zc)) for yc, zc in curve_yz]
        seam_f = []
        seam_if = []
        seam_ib = []
        seam_b = []
        for yc, zc in curve_yz:
            zf = zc / h_q
            ym = y_sb + (y_st - y_sb) * zf
            yf_e = max(yc + 0.025, ym - groove_hw)
            yb_e = max(yf_e + 0.012, ym + groove_hw)
            seam_f.append(bm_q.verts.new((sx, yf_e, zc)))
            seam_if.append(bm_q.verts.new((sx - out_sign * groove_d, yf_e + 0.003, zc)))
            seam_ib.append(bm_q.verts.new((sx - out_sign * groove_d, yb_e - 0.003, zc)))
            seam_b.append(bm_q.verts.new((sx, yb_e, zc)))

        def _add_q(v0, v1, v2, v3, want_dir: Vector, darken_uv=None):
            f = bm_q.faces.new((v0, v1, v2, v3))
            _orient_face(f, want_dir)
            f.smooth = False
            for lp in f.loops:
                lp[uv_q].uv = darken_uv if darken_uv is not None else uv_cheek(lp.vert.co.y, lp.vert.co.z)

        out_x = Vector((out_sign, 0.0, 0.0))

        # Front transition cheek + 3D recessed diagonal precast mold seam groove
        for i in range(n_arc):
            _add_q(c_verts[i], seam_f[i], seam_f[i + 1], c_verts[i + 1], out_x)
            _add_q(seam_f[i], seam_if[i], seam_if[i + 1], seam_f[i + 1], Vector((out_sign * 0.4, 1.0, 0.0)), darken_uv=dark_uv)
            _add_q(seam_if[i], seam_ib[i], seam_ib[i + 1], seam_if[i + 1], out_x, darken_uv=dark_uv)
            _add_q(seam_ib[i], seam_b[i], seam_b[i + 1], seam_ib[i + 1], Vector((out_sign * 0.4, -1.0, 0.0)), darken_uv=dark_uv)

        pits = [(11.88, 0.42, 0.044), (12.92, 1.36, 0.044)]
        pit_boxes = [(py - 0.095, py + 0.095, pz - 0.095, pz + 0.095, py, pz, pr) for py, pz, pr in pits]

        def seam_b_y_at_z(zv: float) -> float:
            zf = max(0.0, min(1.0, zv / h_q))
            return y_sb + (y_st - y_sb) * zf + groove_hw

        z_rows = sorted({0.0, h_q} | {b[2] for b in pit_boxes} | {b[3] for b in pit_boxes})
        for ri in range(len(z_rows) - 1):
            za, zb = z_rows[ri], z_rows[ri + 1]
            row_pits = sorted([b for b in pit_boxes if b[2] <= za + 1e-4 and b[3] >= zb - 1e-4], key=lambda b: b[0])
            ya_l, yb_l = seam_b_y_at_z(za), seam_b_y_at_z(zb)
            cur_ya, cur_yb = ya_l, yb_l
            for bx0, bx1, bz0, bz1, pcy, pcz, prad in row_pits:
                if bx0 > cur_ya + 1e-3:
                    v0 = bm_q.verts.new((sx, cur_ya, za))
                    v1 = bm_q.verts.new((sx, bx0, za))
                    v2 = bm_q.verts.new((sx, bx0, zb))
                    v3 = bm_q.verts.new((sx, cur_yb, zb))
                    _add_q(v0, v1, v2, v3, out_x)

                segs = 24
                rim_v, bev_v, bot_v, sq_v = [], [], [], []
                half_sq = 0.5 * (bx1 - bx0)
                depth_pit = 0.028
                for k in range(segs):
                    ang = 2.0 * math.pi * k / segs
                    ca, sa = math.cos(ang), math.sin(ang)
                    t_sq = half_sq / max(abs(ca), abs(sa), 1e-6)
                    sq_v.append(bm_q.verts.new((sx, pcy + ca * t_sq, pcz + sa * t_sq)))
                    rim_v.append(bm_q.verts.new((sx, pcy + ca * (prad + 0.008), pcz + sa * (prad + 0.008))))
                    bev_v.append(bm_q.verts.new((sx - out_sign * 0.006, pcy + ca * prad, pcz + sa * prad)))
                    bot_v.append(bm_q.verts.new((sx - out_sign * depth_pit, pcy + ca * (prad * 0.86), pcz + sa * (prad * 0.86))))
                center_bot = bm_q.verts.new((sx - out_sign * depth_pit, pcy, pcz))

                for k in range(segs):
                    kn = (k + 1) % segs
                    ang_m = 2.0 * math.pi * (k + 0.5) / segs
                    inward_rad = Vector((out_sign * 0.25, -math.cos(ang_m), -math.sin(ang_m))).normalized()
                    _add_q(sq_v[k], sq_v[kn], rim_v[kn], rim_v[k], out_x)
                    _add_q(rim_v[k], rim_v[kn], bev_v[kn], bev_v[k], (out_x + inward_rad).normalized(), darken_uv=dark_uv)
                    _add_q(bev_v[k], bev_v[kn], bot_v[kn], bot_v[k], inward_rad, darken_uv=dark_uv)
                    ft = bm_q.faces.new((bot_v[k], bot_v[kn], center_bot))
                    _orient_face(ft, out_x)
                    for lp in ft.loops:
                        lp[uv_q].uv = dark_uv

                cur_ya, cur_yb = bx1, bx1

            if y_back > cur_ya + 1e-3:
                v0 = bm_q.verts.new((sx, cur_ya, za))
                v1 = bm_q.verts.new((sx, y_back, za))
                v2 = bm_q.verts.new((sx, y_back, zb))
                v3 = bm_q.verts.new((sx, cur_yb, zb))
                _add_q(v0, v1, v2, v3, out_x)

    _build_side_cheek_with_pits(x_w, +1.0, 0.02, 0.47)   # West cheek (+BlX, screen-right in user_ref01/02)
    _build_side_cheek_with_pits(x_e, -1.0, 0.52, 0.97)   # East cheek (-BlX)

    # recalc_normals=False preserves our mathematically verified outward normals on EVERY face!
    _create_mesh_keep_uv("south_populaer_quarter", bm_q, smooth=False, recalc_normals=False)

    # Miniature recessed steel lifting pins inside the 4 crane-lifting anchor pits
    bm_pins = bmesh.new()
    for sx, out_s in ((x_w, +1.0), (x_e, -1.0)):
        for pcy, pcz in ((11.88, 0.42), (12.92, 1.36)):
            bm_add_cylinder(bm_pins, (sx - out_s * 0.026, pcy, pcz), (sx - out_s * 0.009, pcy, pcz), radius=0.008, segs=12)
            bm_add_cylinder(bm_pins, (sx - out_s * 0.011, pcy, pcz), (sx - out_s * 0.007, pcy, pcz), radius=0.014, segs=12)
    create_mesh_obj("south_populaer_quarter_metal_anchor_pins", bm_pins, uv_scale=3.0, smooth=True)

    # --- B) BLUE-GREY GALVANIZED STEEL TOE-PLATES & TOP DECK LIP COLLAR (user_ref01 & user_ref02!) ---
    for old_name in (
        "south_populaer_quarter_metal_lip",
        "south_populaer_quarter_metal_coping",
        "north_populaer_rollin_metal_lip",
        "center_populaer_funbox_metal_lip_n",
        "center_populaer_funbox_metal_lip_s",
        "center_populaer_funbox_metal_lip_w",
        "center_populaer_funbox_metal_lip_east_n",
    ):
        o = bpy.data.objects.get(old_name)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)

    # 1. South Quarterpipe beveled blue-grey toe-plate + crisp blue-grey deck lip strip + 24-seg coping pipe
    bm_q_tp = bmesh.new()
    # Ground toe-plate (Anfahrblech): BlY from 9.37 -> 9.71, tapering 2.5mm -> 17mm flush onto transition!
    _bm_add_beveled_toeplate(bm_q_tp, (x_e, 9.37), (x_w, 9.37), (x_w, 9.71), (x_e, 9.71), h_front=0.0025, h_back=0.017)
    # Iconic blue-grey galvanized steel top deck lip plate across quarter lip (user_ref01!)
    bm_add_box(bm_q_tp, (0.5 * (x_e + x_w), y_lip + 0.036, h_q + 0.004), (x_w - x_e, 0.082, 0.009), bevel=0.002)
    # Flush front vertical lip skirt (18mm steel edging strip visible as blue-grey top trim in user_ref01!)
    bm_add_box(bm_q_tp, (0.5 * (x_e + x_w), y_lip - 0.006, h_q - 0.012), (x_w - x_e + 0.006, 0.014, 0.032), bevel=0.002)
    create_mesh_obj("south_populaer_quarter_metal_toeplate", bm_q_tp, uv_scale=1.2, smooth=False)

    # Smooth 24-seg steel coping pipe aligned with grind_splines.json (BlY=11.96, BlZ=1.741)
    bm_q_cop = bmesh.new()
    bm_add_cylinder(bm_q_cop, (x_e, y_lip, h_q + 0.015), (x_w, y_lip, h_q + 0.015), radius=0.028, segs=24)
    create_mesh_obj("south_populaer_quarter_metal_coping", bm_q_cop, uv_scale=2.0, smooth=True)

    # 2. North Roll-in beveled blue-grey toe-plate (BlX=[-5.175, -1.265], BlY=[-10.30, -9.96])
    bm_r_tp = bmesh.new()
    _bm_add_beveled_toeplate(bm_r_tp, (-1.265, -9.96), (-5.175, -9.96), (-5.175, -10.30), (-1.265, -10.30), h_front=0.0025, h_back=0.016)
    create_mesh_obj("north_populaer_rollin_metal_toeplate", bm_r_tp, uv_scale=1.2, smooth=False)

    # 3. Central Pyramid / Funbox MITERED beveled blue-grey toe-plates (user_ref01 foreground!)
    # Exact funbox ground footprint: BlX=[-4.514, +0.546], BlY=[-4.801, +3.651]; toe-plate depth = 0.32m!
    tp_d = 0.32
    fx0, fx1 = -4.514, 0.546
    fy0, fy1 = -4.801, 3.651
    bm_f_tp = bmesh.new()
    # South bank toe-plate (mitered at SW corner (+0.546, +3.651) -> (+0.546+tp_d, +3.651+tp_d)!)
    _bm_add_beveled_toeplate(bm_f_tp, (fx1 + tp_d, fy1 + tp_d), (fx0, fy1 + tp_d), (fx0, fy1), (fx1, fy1), h_front=0.0025, h_back=0.016)
    # West hip bank toe-plate (mitered at BOTH SW and NW corners!)
    _bm_add_beveled_toeplate(bm_f_tp, (fx1 + tp_d, fy0 - tp_d), (fx1 + tp_d, fy1 + tp_d), (fx1, fy1), (fx1, fy0), h_front=0.0025, h_back=0.016)
    # North bank toe-plate (mitered at NW corner!)
    _bm_add_beveled_toeplate(bm_f_tp, (fx0, fy0 - tp_d), (fx1 + tp_d, fy0 - tp_d), (fx1, fy0), (fx0, fy0), h_front=0.0025, h_back=0.016)
    # East north-bank toe-plate (BlX=[-6.756, -4.974], BlY=[-4.376, -4.054])
    _bm_add_beveled_toeplate(bm_f_tp, (-6.756, -4.376), (-4.974, -4.376), (-4.974, -4.054), (-6.756, -4.054), h_front=0.0025, h_back=0.016)
    create_mesh_obj("center_populaer_funbox_metal_toeplate", bm_f_tp, uv_scale=1.2, smooth=False)

    # --- C) AAA SQUARE-TUBE SAFETY RAILINGS ON SOUTH QUARTER & NORTH ROLL-IN (user_ref01 & user_ref02!) ---
    for o in list(bpy.data.objects):
        ln = o.name.lower()
        if ln.startswith("south_populaer_quarter_metal_railing") or ln.startswith("north_populaer_rollin_metal_railing"):
            bpy.data.objects.remove(o, do_unlink=True)

    # South Quarterpipe square-tube railing (deck BlX=[-4.801, -1.639], BlY=[11.96, 13.3975], BlZ=1.725, h=1.08m)
    bm_qr = bmesh.new()
    _build_square_tube_guardrail(bm_qr, x_e=-4.745, x_w=-1.695, y_f=12.055, y_b=13.340, z_deck=1.725, rail_h=1.085, back_bays_pickets=7, side_slats=19)
    create_mesh_obj("south_populaer_quarter_metal_railing", bm_qr, uv_scale=2.0, smooth=False)

    # North Roll-in square-tube railing (deck BlX=[-5.175, -1.265], BlY=[-15.007, -13.64], BlZ=1.725, h=1.20m)
    bm_rr = bmesh.new()
    _build_square_tube_guardrail(bm_rr, x_e=-5.118, x_w=-1.322, y_f=-13.685, y_b=-14.950, z_deck=1.725, rail_h=1.205, back_bays_pickets=9, side_slats=19)
    create_mesh_obj("north_populaer_rollin_metal_railing", bm_rr, uv_scale=2.0, smooth=False)
    print("[BlenderHQ v4] Built South Quarter (unique UV, 3D seams, 24-seg anchor pits), beveled blue-grey toe-plates & square-tube railings.")


def upgrade_curb_angle_iron_macro():
    """Upgrade West Manual Pad / Curb to macro film-reference quality (user_ref03):
    - Porous precast 2-block concrete curb with recessed rabbet seat & unique UVs (tire wear + bottom moss)
    - Full 4-sided perimeter 48x48x6mm galvanized L-angle iron coping (Winkelstahl)
    - Crisp 45-degree mitered corner welds with beveled grind lip & unique UVs (amber corner weld rust + grind sheen)."""

    for o in list(bpy.data.objects):
        ln = o.name.lower()
        if ln.startswith("west_mannypad_curb_"):
            bpy.data.objects.remove(o, do_unlink=True)

    # Exact scaled bounds: BlX=[13.541, 14.519], BlY=[2.188, 6.552] (center joint BlY=4.370), BlZ=[0.0, 0.345]
    x0, x1 = 13.541, 14.519
    y_s, y_mid, y_n = 2.188, 4.370, 6.552
    h = 0.345
    flange = 0.048       # 48mm L-angle leg width (user_ref03!)
    steel_t = 0.006      # 6mm steel plate thickness
    proud_side = 0.003   # 3mm steel proud of concrete vertical wall
    rabbet_in = flange - proud_side  # 45mm horizontal concrete top recess so steel top sits FLUSH!
    joint_half = 0.003   # 6mm authentic precast center joint between block A & block B

    def _build_curb_block(name: str, by0: float, by1: float, u_start: float, u_end: float, is_south_end: bool, is_north_end: bool):
        bm = bmesh.new()
        uv = bm.loops.layers.uv.verify()

        # Lower main concrete body (Z = 0 .. h - steel_t) + raised inner top pad (Z = h - steel_t .. h)
        # Inset top concrete pad cleanly by rabbet_in on outer perimeter edges (so L-angle embeds flush!)
        xi0, xi1 = x0 + rabbet_in, x1 - rabbet_in
        yi0 = (by0 + rabbet_in) if is_south_end else by0
        yi1 = (by1 - rabbet_in) if is_north_end else by1
        z_rab = h - steel_t

        # 8 lower corners (Z=0 and Z=z_rab)
        b00 = bm.verts.new((x0, by0, 0.0))
        b10 = bm.verts.new((x1, by0, 0.0))
        b11 = bm.verts.new((x1, by1, 0.0))
        b01 = bm.verts.new((x0, by1, 0.0))

        m00 = bm.verts.new((x0, by0, z_rab))
        m10 = bm.verts.new((x1, by0, z_rab))
        m11 = bm.verts.new((x1, by1, z_rab))
        m01 = bm.verts.new((x0, by1, z_rab))

        # Inner rabbet ring at Z=z_rab and top riding pad at Z=h
        r00 = bm.verts.new((xi0, yi0, z_rab))
        r10 = bm.verts.new((xi1, yi0, z_rab))
        r11 = bm.verts.new((xi1, yi1, z_rab))
        r01 = bm.verts.new((xi0, yi1, z_rab))

        t00 = bm.verts.new((xi0, yi0, h))
        t10 = bm.verts.new((xi1, yi0, h))
        t11 = bm.verts.new((xi1, yi1, h))
        t01 = bm.verts.new((xi0, yi1, h))

        def _uv_side(u_a, u_b, za, zb):
            va = 0.02 + 0.46 * (za / h)
            vb = 0.02 + 0.46 * (zb / h)
            return [(u_a, va), (u_b, va), (u_b, vb), (u_a, vb)]

        def _add_f(verts, uvs):
            f = bm.faces.new(verts)
            f.smooth = False
            for lp, uvc in zip(f.loops, uvs):
                lp[uv].uv = uvc

        # 4 porous vertical concrete walls (facing outward)
        # -Y (North-in-Unity / end face)
        _add_f((b00, b10, m10, m00), _uv_side(0.05, 0.35, 0.0, z_rab))
        # +X (West-in-Unity / long face)
        _add_f((b10, b11, m11, m10), _uv_side(u_start, u_end, 0.0, z_rab))
        # +Y (South-in-Unity / end face)
        _add_f((b11, b01, m01, m11), _uv_side(0.65, 0.95, 0.0, z_rab))
        # -X (East-in-Unity / long park-facing side)
        _add_f((b01, b00, m00, m01), _uv_side(u_start, u_end, 0.0, z_rab))
        # Bottom cap
        _add_f((b00, b01, b11, b10), [(0.05, 0.05), (0.95, 0.05), (0.95, 0.45), (0.05, 0.45)])

        # Horizontal rabbet shelf (hidden under L-angle steel)
        _add_f((m00, m10, r10, r00), [(0.1, 0.44), (0.9, 0.44), (0.9, 0.47), (0.1, 0.47)])
        _add_f((m10, m11, r11, r10), [(0.1, 0.44), (0.9, 0.44), (0.9, 0.47), (0.1, 0.47)])
        _add_f((m11, m01, r01, r11), [(0.1, 0.44), (0.9, 0.44), (0.9, 0.47), (0.1, 0.47)])
        _add_f((m01, m00, r00, r01), [(0.1, 0.44), (0.9, 0.44), (0.9, 0.47), (0.1, 0.47)])

        # 6mm vertical riser up to flush top concrete pad
        _add_f((r00, r10, t10, t00), [(0.1, 0.46), (0.9, 0.46), (0.9, 0.48), (0.1, 0.48)])
        _add_f((r10, r11, t11, t10), [(0.1, 0.46), (0.9, 0.46), (0.9, 0.48), (0.1, 0.48)])
        _add_f((r11, r01, t01, t11), [(0.1, 0.46), (0.9, 0.46), (0.9, 0.48), (0.1, 0.48)])
        _add_f((r01, r00, t00, t01), [(0.1, 0.46), (0.9, 0.46), (0.9, 0.48), (0.1, 0.48)])

        # Top manual pad riding face (+Z, mapped to V=[0.52..0.98], U=[u_start..u_end] -> lengthwise tire wear tracks!)
        _add_f((t00, t10, t11, t01), [(u_start, 0.52), (u_start, 0.98), (u_end, 0.98), (u_end, 0.52)])

        _create_mesh_keep_uv(name, bm, smooth=False)

    _build_curb_block("west_mannypad_curb_block_a", y_s, y_mid - joint_half, 0.02, 0.495, is_south_end=True, is_north_end=False)
    _build_curb_block("west_mannypad_curb_block_b", y_mid + joint_half, y_n, 0.505, 0.98, is_south_end=False, is_north_end=True)

    # --- BUILD TRUE 45-DEGREE MITERED FULL-PERIMETER 48x48x6mm GALVANIZED L-ANGLE IRON COPING ---
    bm_a = bmesh.new()
    uv_a = bm_a.loops.layers.uv.verify()

    ox0, ox1 = x0 - proud_side, x1 + proud_side
    oy0, oy1 = y_s - proud_side, y_n + proud_side
    z_top = h + 0.0012   # 1.2mm crisp flush lip above concrete top (user_ref03!)
    z_bot = z_top - flange
    bev = 0.0026         # 2.6mm crisp chamfered outer grind arris!

    # Cross-section profile of an L-angle bar in local (inward_d, z) coordinates:
    # Walks clockwise around the L-section from bottom outer tip -> outer bevel -> top horizontal leg -> inner vertical return!
    # V coordinate maps [0.00..0.46] outer vertical face, [0.46..0.54] beveled outer grind arris, [0.54..1.00] top horizontal face!
    sec_pts = [
        (0.0,         z_bot,                  0.04),  # 0: outer bottom corner
        (0.0,         z_top - bev,            0.46),  # 1: outer face top before bevel
        (bev,         z_top,                  0.54),  # 2: beveled outer grind lip!
        (flange,      z_top,                  0.96),  # 3: inner edge of top horizontal leg
        (flange,      z_top - steel_t,        0.98),  # 4: underside of inner top leg
        (steel_t,     z_top - steel_t,        0.50),  # 5: inner L-crook
        (steel_t,     z_bot,                  0.02),  # 6: inner bottom of vertical leg
    ]

    # 4 perimeter bars sweeping CCW around the curb rectangle, mitered cleanly at 45 degrees at ALL 4 corners!
    # Corner order (viewed from +Z): C0=(ox0,oy0), C1=(ox1,oy0), C2=(ox1,oy1), C3=(ox0,oy1)
    # Inward miter bisector at each corner moves (d, d) inward by (+sx*d, +sy*d) -> EXACT 45-degree miter!!
    corners = [
        (ox0, oy0, +1.0, +1.0),  # C0: East-North corner
        (ox1, oy0, -1.0, +1.0),  # C1: West-North corner
        (ox1, oy1, -1.0, -1.0),  # C2: West-South corner
        (ox0, oy1, +1.0, -1.0),  # C3: East-South corner
    ]

    n_sec = len(sec_pts)
    for bi in range(4):
        c_a = corners[bi]
        c_b = corners[(bi + 1) % 4]
        # Microscopic 0.5mm miter pullback along bar direction creates a crisp visible 45-deg miter weld seam!
        bar_dir = Vector((c_b[0] - c_a[0], c_b[1] - c_a[1], 0.0)).normalized()
        bar_len = math.hypot(c_b[0] - c_a[0], c_b[1] - c_a[1])
        # Build 4 longitudinal stations along bar: miter A (u=0.0), 16cm near A (u=0.22), 16cm near B (u=0.78), miter B (u=1.0)
        # High texel density in the 16cm corner weld zones eliminates horizontal stretching on the 45-deg miter rust!
        frac_end = min(0.26, 0.16 / max(bar_len, 0.2))
        stations = [
            (0.0, 0.000, 0.0005),
            (frac_end, 0.220, 0.0),
            (1.0 - frac_end, 0.780, 0.0),
            (1.0, 1.000, -0.0005),
        ]
        rings = []
        for t_pos, u_tex, pullback in stations:
            ring = []
            for d_in, pz, v_tex in sec_pts:
                pa_x = c_a[0] + c_a[2] * d_in
                pa_y = c_a[1] + c_a[3] * d_in
                pb_x = c_b[0] + c_b[2] * d_in
                pb_y = c_b[1] + c_b[3] * d_in
                px = pa_x + (pb_x - pa_x) * t_pos + bar_dir.x * pullback
                py = pa_y + (pb_y - pa_y) * t_pos + bar_dir.y * pullback
                ring.append((bm_a.verts.new((px, py, pz)), u_tex, v_tex))
            rings.append(ring)

        for si in range(len(rings) - 1):
            r0, r1 = rings[si], rings[si + 1]
            for k in range(n_sec):
                kn = (k + 1) % n_sec
                v00, u00, w00 = r0[k]
                v10, u10, w10 = r1[k]
                v11, u11, w11 = r1[kn]
                v01, u01, w01 = r0[kn]
                f = bm_a.faces.new((v00, v10, v11, v01))
                f.smooth = (k == 1)  # slight smooth highlight across beveled grind arris!
                f.loops[0][uv_a].uv = (u00, w00)
                f.loops[1][uv_a].uv = (u10, w10)
                f.loops[2][uv_a].uv = (u11, w11)
                f.loops[3][uv_a].uv = (u01, w01)

        # Cap both 45-degree miter ends so zero microscopic dark gap peeks through at any macro angle
        for end_ring, flip in ((rings[0], True), (rings[-1], False)):
            verts_end = [it[0] for it in end_ring]
            if flip:
                verts_end = list(reversed(verts_end))
            f_cap = bm_a.faces.new(verts_end)
            for lp in f_cap.loops:
                lp[uv_a].uv = (0.002, 0.35)

    # Subtle ground-down 45-degree corner weld bead sitting cleanly right on each outer corner miter!
    for cx, cy, sx_in, sy_in in corners:
        p_w0 = Vector((cx - sx_in * 0.001, cy - sy_in * 0.001, z_bot + 0.003))
        p_w1 = Vector((cx - sx_in * 0.001, cy - sy_in * 0.001, z_top - 0.001))
        ret = bmesh.ops.create_cone(
            bm_a, cap_ends=True, cap_tris=False, segments=8,
            radius1=0.0022, radius2=0.0022, depth=(p_w1 - p_w0).length,
            matrix=Matrix.Translation((p_w0 + p_w1) * 0.5),
        )
        for v in ret["verts"]:
            for f in v.link_faces:
                for lp in f.loops:
                    lp[uv_a].uv = (0.004, 0.36)

    _create_mesh_keep_uv("west_mannypad_curb_metal_angle", bm_a, smooth=False)
    print("[BlenderHQ v4] Built porous West Curb + 45-deg mitered 48mm galvanized L-angle iron coping with corner weld rust.")


def upgrade_perimeter_fence_and_gate():
    """Replace coarse silver perimeter fence with authentic RAL 6005 dark-green Doppelstabmattenzaun
    + galvanized steel pedestrian gate on the South-East side (user_ref02 screen-left!) + lush South shrubs."""

    # Remove old coarse fence meshes
    removed_f = 0
    for o in list(bpy.data.objects):
        if "wire_fence" in o.name.lower():
            bpy.data.objects.remove(o, do_unlink=True)
            removed_f += 1

    bm_fence = bmesh.new()

    def _add_doppelstab_run(p0, p1, height: float = 2.07, post_step: float = 2.65):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.25:
            return
        n_posts = max(1, int(round(length / post_step)))
        dir_v = Vector((dx / length, dy / length, 0.0))
        norm_v = Vector((-dir_v.y, dir_v.x, 0.0))

        # Beveled 60x60mm dark-green square fence posts + plastic caps
        for i in range(n_posts + 1):
            t = i / n_posts
            px, py = x0 + dx * t, y0 + dy * t
            bm_add_box(bm_fence, (px, py, height * 0.5), (0.058, 0.058, height + 0.05), bevel=0.004)
            bm_add_box(bm_fence, (px, py, height + 0.032), (0.066, 0.066, 0.018), bevel=0.003)

        # 10 horizontal twin wire rails (~20cm vertical Doppelstabmatte pitch, matching user_ref02!)
        n_horiz = max(6, int(round(height / 0.21)))
        for hi in range(n_horiz + 1):
            rz = 0.08 + (height - 0.14) * (hi / n_horiz)
            # Twin horizontal wires flanking the vertical mesh plane
            for side_off in (-0.008, 0.008):
                qa = Vector((x0, y0, rz)) + norm_v * side_off
                qb = Vector((x1, y1, rz)) + norm_v * side_off
                bm_add_oriented_bar(bm_fence, qa, qb, width=0.009, thickness=0.009, normal_hint=(0, 0, 1))

        # Crisp vertical mesh wires every ~12cm (authentic welded Doppelstabmatte grid!)
        n_bars = max(2, int(round(length / 0.125)))
        for bi in range(1, n_bars):
            t = bi / n_bars
            bx, by = x0 + dx * t, y0 + dy * t
            bm_add_box(bm_fence, (bx, by, height * 0.5), (0.008, 0.008, height - 0.08))

    # Exact scaled perimeter fence coordinates (x_bl = -x_unity, y_bl = -z_unity):
    #   East:  BlX = -12.190, West: BlX = +19.435, North: BlY = -24.955, South: BlY = +17.755
    x_e, x_w = -12.190, 19.435
    y_n, y_s = -24.955, 17.755

    # East perimeter (with SE walkway gate opening BlY in [13.57 .. 15.85])
    _add_doppelstab_run((x_e, y_n), (x_e, 13.57), height=2.12)
    _add_doppelstab_run((x_e, 15.85), (x_e, y_s), height=2.12)

    # North perimeter (tall sports-court mesh fence with North path gate opening BlX in [-9.26 .. -6.84])
    _add_doppelstab_run((x_w, y_n), (-6.84, y_n), height=2.53)
    _add_doppelstab_run((-9.26, y_n), (x_e, y_n), height=2.53)

    # West perimeter (continuous privacy fence behind hedge toward Waldbad)
    _add_doppelstab_run((x_w, y_s), (x_w, y_n), height=2.07)

    # South perimeter (behind South Quarterpipe, WITH doorway opening BlX in [-7.35 .. -5.90] for user_ref02 galvanized gate!)
    _add_doppelstab_run((x_e, y_s), (-7.35, y_s), height=2.07)
    _add_doppelstab_run((-5.90, y_s), (x_w, y_s), height=2.07)

    create_mesh_obj("scenery_fence_green_mesh", bm_fence, uv_scale=1.0, smooth=False)

    # --- AAA GALVANIZED STEEL PEDESTRIAN GATE (user_ref02 screen-left!) ---
    bm_gate = bmesh.new()

    def _add_galvanized_gate(p0, p1, height: float = 2.08):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        gw = math.hypot(dx, dy)
        dir_v = Vector((dx / gw, dy / gw, 0.0))
        norm_v = Vector((-dir_v.y, dir_v.x, 0.0))
        mid_xy = Vector((0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.0))

        # 2 heavy 80x80mm galvanized square gate posts with caps
        for gx, gy in ((x0, y0), (x1, y1)):
            bm_add_box(bm_gate, (gx, gy, height * 0.5 + 0.02), (0.082, 0.082, height + 0.08), bevel=0.005)
            bm_add_box(bm_gate, (gx, gy, height + 0.065), (0.092, 0.092, 0.020), bevel=0.004)

        # Gate leaf rectangular welded frame (inset 5.5cm inside heavy posts)
        l0 = Vector((x0, y0, 0.0)) + dir_v * 0.065
        l1 = Vector((x1, y1, 0.0)) - dir_v * 0.065
        leaf_w = (l1 - l0).length
        z_lo, z_hi = 0.08, height - 0.02
        # Top, bottom & mid horizontal square tubes
        for rz in (z_lo, z_hi):
            bm_add_oriented_bar(bm_gate, l0 + Vector((0, 0, rz)), l1 + Vector((0, 0, rz)), width=0.046, thickness=0.046, normal_hint=(0, 0, 1))
        # Left & right vertical square leaf stiles
        for lp_v in (l0, l1):
            bm_add_box(bm_gate, (lp_v.x, lp_v.y, 0.5 * (z_lo + z_hi)), (0.046, 0.046, z_hi - z_lo), bevel=0.003)

        # Crisp galvanized welded wire-grid infill inside gate leaf (matching user_ref02!)
        for hi in range(1, 10):
            rz = z_lo + (z_hi - z_lo) * (hi / 10.0)
            bm_add_oriented_bar(bm_gate, l0 + Vector((0, 0, rz)), l1 + Vector((0, 0, rz)), width=0.010, thickness=0.010, normal_hint=(0, 0, 1))
        n_vb = max(4, int(round(leaf_w / 0.11)))
        for vi in range(1, n_vb):
            vp = l0.lerp(l1, vi / n_vb)
            bm_add_box(bm_gate, (vp.x, vp.y, 0.5 * (z_lo + z_hi)), (0.009, 0.009, z_hi - z_lo - 0.04))

        # 2 cylindrical hinges on hinge stile (l0)
        for hz in (0.38, height - 0.36):
            hp = Vector((x0, y0, hz)) + dir_v * 0.048
            bm_add_cylinder(bm_gate, hp - Vector((0, 0, 0.04)), hp + Vector((0, 0, 0.04)), radius=0.014, segs=12)

        # Galvanized Lock Box (Schlosskasten) + curved silver Lever Door Handle (Tuerklinke) on latch side (l1) — user_ref02!
        lock_p = l1 - dir_v * 0.032 + Vector((0, 0, 1.04))
        bm_add_oriented_bar(bm_gate, lock_p - dir_v * 0.038, lock_p + dir_v * 0.038, width=0.054, thickness=0.22, normal_hint=(0, 0, 1))
        # Curved lever handles on BOTH front & back of lock box
        for n_sgn in (-1.0, 1.0):
            h_base = lock_p + norm_v * (n_sgn * 0.028) + Vector((0, 0, 0.02))
            h_out = h_base + norm_v * (n_sgn * 0.062)
            h_tip = h_out - dir_v * 0.125
            bm_add_cylinder(bm_gate, h_base, h_out, radius=0.011, segs=12)
            bm_add_cylinder(bm_gate, h_out, h_tip, radius=0.011, segs=12)
        _ = mid_xy

    # South fence pedestrian gate right beside the South Quarterpipe (visible screen-left in user_ref02!)
    _add_galvanized_gate((-7.35, y_s), (-5.90, y_s), height=2.08)
    # Matching SE East fence pedestrian gate
    _add_galvanized_gate((x_e, 13.57), (x_e, 15.85), height=2.10)
    create_mesh_obj("scenery_metal_fence_gate", bm_gate, uv_scale=2.0, smooth=False)
    print(f"[BlenderHQ v4] Replaced {removed_f} coarse fence parts with RAL 6005 Doppelstabmattenzaun + galvanized pedestrian gates (no primitive shrub blobs).")


def add_park_props_and_ambergau_valley():
    """Add Randsteine curbs, brick paver walkway strip along East fence (Photo 2), picnic table,
    park bench, slim leafy West hedge, rolling Ambergau hills (ZERO extra houses!), and lush 3D trees."""
    # 1. Concrete curb stones bordering the asphalt pad (no fake West sidewalk — Aerial 1 shows open green park lawn West!)
    bm_curb = bmesh.new()
    bm_add_box(bm_curb, (-11.56, -0.86, 0.015), (0.16, 33.40, 0.08), bevel=0.015)
    bm_add_box(bm_curb, (16.62, -0.86, 0.015), (0.16, 33.40, 0.08), bevel=0.015)
    bm_add_box(bm_curb, (2.53, -17.54, 0.015), (28.28, 0.16, 0.08), bevel=0.015)
    bm_add_box(bm_curb, (2.53, 15.82, 0.015), (28.28, 0.16, 0.08), bevel=0.015)
    bm_add_box(bm_curb, (-11.75, -0.86, 0.05), (0.20, 33.5, 0.12), bevel=0.01)
    create_mesh_obj("scenery_concrete_pad_curbs", bm_curb, uv_scale=0.6)

    # 2. Wooden Picnic Table on North Lawn + Park Bench along West Hedge
    bm_wood_props = bmesh.new()
    px, py = -8.2, -19.6
    for di in range(5):
        bm_add_box(bm_wood_props, (px, py - 0.36 + di * 0.18, 0.76), (1.95, 0.15, 0.045), bevel=0.006)
    for side in (-0.72, 0.72):
        bm_add_box(bm_wood_props, (px, py + side, 0.45), (1.95, 0.28, 0.045), bevel=0.006)
    for lx in (-0.68, 0.68):
        bm_add_box(bm_wood_props, (px + lx, py, 0.38), (0.08, 1.52, 0.08))
        bm_add_box(bm_wood_props, (px + lx, py - 0.38, 0.38), (0.08, 0.08, 0.74))
        bm_add_box(bm_wood_props, (px + lx, py + 0.38, 0.38), (0.08, 0.08, 0.74))
    bx, by = 16.0, 7.5
    bm_add_box(bm_wood_props, (bx, by, 0.44), (0.42, 1.85, 0.05), bevel=0.006)
    bm_add_box(bm_wood_props, (bx + 0.18, by, 0.74), (0.05, 1.85, 0.32), bevel=0.006)
    bm_add_box(bm_wood_props, (bx, by - 0.72, 0.22), (0.42, 0.07, 0.44))
    bm_add_box(bm_wood_props, (bx, by + 0.72, 0.22), (0.42, 0.07, 0.44))
    create_mesh_obj("scenery_konfetti_walls_park_benches", bm_wood_props, uv_scale=0.8)

    # 3. Real Surrounding Roads from Google Earth (Aerial 1 & 3!):
    #    - Karl-Binder-Strasse running N-S behind Konfetti on the EAST side (X = -38)
    #    - South access road running E-W past Vereinsheim SV Ambergau Bockenem (Y = +29)
    #    - North paved footpath (Y = -30)
    bm_road = bmesh.new()
    bm_add_box(bm_road, (-38.0, 0.0, -0.02), (6.5, 140.0, 0.08))
    bm_add_box(bm_road, (-14.0, 29.5, -0.02), (56.0, 6.2, 0.08))
    bm_add_box(bm_road, (-8.0, -30.5, -0.02), (65.0, 4.2, 0.08))
    create_mesh_obj("scenery_asphalt_neighborhood_road", bm_road, uv_scale=0.25)

    # Subtle red-clay Sportplatz running track arc visible to the South-East beyond Vereinsheim (Aerial 1 & 3!)
    bm_track = bmesh.new()
    segs = 28
    r_in, r_out = 26.0, 32.0
    tcx, tcy = -14.0, 68.0
    for si in range(segs):
        a0 = math.pi * (si / segs) + math.pi
        a1 = math.pi * ((si + 1) / segs) + math.pi
        v0 = bm_track.verts.new((tcx + r_in * math.cos(a0), tcy + r_in * math.sin(a0), -0.04))
        v1 = bm_track.verts.new((tcx + r_out * math.cos(a0), tcy + r_out * math.sin(a0), -0.04))
        v2 = bm_track.verts.new((tcx + r_out * math.cos(a1), tcy + r_out * math.sin(a1), -0.04))
        v3 = bm_track.verts.new((tcx + r_in * math.cos(a1), tcy + r_in * math.sin(a1), -0.04))
        bm_track.faces.new((v0, v1, v2, v3))
    create_mesh_obj("scenery_brick_border_sportplatz_track", bm_track, uv_scale=0.20)

    # 4. Slim leafy West Hedge core — preserve freibad_hedge_wall (split around secret gate + baffle!)
    for o in list(bpy.data.objects):
        lname = o.name.lower()
        if "hedge" in lname and not lname.startswith("freibad_"):
            bpy.data.objects.remove(o, do_unlink=True)
    # Note: freibad_hedge_wall already supplies the exact split West privacy hedge + blind S-bend baffle!

    # 5. Rolling 320m x 320m Ambergau Valley Hills Terrain (ZERO added neighbor houses!)
    def _terrain_height_unity(ux: float, uz: float) -> float:
        dist = math.hypot(ux, uz)
        t = max(0.0, min(1.0, (dist - 36.0) / 85.0))
        st = t * t * (3.0 - 2.0 * t)
        wx_bl = -ux
        wy_bl = -uz
        hill = (
            4.2 * math.sin(wx_bl * 0.032 + 0.5) * math.cos(wy_bl * 0.028 - 0.3)
            + 2.8 * math.sin((wx_bl + wy_bl) * 0.022 + 1.2)
            + 9.5 * (t ** 1.45)
        )
        wz = -0.18 + st * hill if dist >= 34.0 else -0.22
        # Cut terrain well beneath the sunken secret West Freibad pool basin (Unity X in [-52.5, -21.5], Z in [-18.5, 18.5])
        if -52.5 <= ux <= -21.5 and -18.5 <= uz <= 18.5:
            return -4.5
        # Flatten terrain cleanly beneath the Forest Miniramp clearing (Unity center (-38.0, +63.65))
        d_fm = math.hypot((ux - (-38.0)) / 21.5, (uz - 63.65) / 24.0)
        if d_fm <= 1.0:
            return -0.22
        if d_fm < 1.85:
            u = (d_fm - 1.0) / 0.85
            su = u * u * (3.0 - 2.0 * u)
            return -0.22 + su * (wz - (-0.22))
        return wz

    bm_terrain = bmesh.new()
    grid_n = 72
    half = 165.0
    verts_grid = []
    for iy in range(grid_n + 1):
        row = []
        wy = -half + (2.0 * half) * (iy / grid_n)
        for ix in range(grid_n + 1):
            wx = -half + (2.0 * half) * (ix / grid_n)
            # Blender OBJ import maps x_bl = -x_unity, y_bl = -z_unity
            wz = _terrain_height_unity(-wx, -wy)
            row.append(bm_terrain.verts.new((wx, wy, wz)))
        verts_grid.append(row)
    for iy in range(grid_n):
        for ix in range(grid_n):
            bm_terrain.faces.new((verts_grid[iy][ix], verts_grid[iy][ix + 1], verts_grid[iy + 1][ix + 1], verts_grid[iy + 1][ix]))
    create_mesh_obj("scenery_grass_ambergau_hills", bm_terrain, uv_scale=0.14, smooth=True)

    # 6. Enrich foliage_placements.json (dense South spruce row behind South Quarterpipe = Photos 2 & 4!)
    fol_path = os.path.join(OUT_DIR, "foliage", "foliage_placements.json")
    fol_backup = os.path.join(OUT_DIR, "foliage", "foliage_placements_orig.json")
    if os.path.exists(fol_path):
        if not os.path.exists(fol_backup):
            shutil.copy2(fol_path, fol_backup)
        with open(fol_backup, "r", encoding="utf-8") as f:
            data = json.load(f)

        def _in_freibad_or_chicane(tx: float, tz: float) -> bool:
            if -50.2 <= tx <= -23.3 and -16.4 <= tz <= 16.4:
                return True
            if -24.4 <= tx <= -19.8 and -14.5 <= tz <= 1.8:
                return True
            return False

        def _in_forest_miniramp_clearing(tx: float, tz: float) -> bool:
            return -52.5 <= tx <= -24.5 and 45.5 <= tz <= 82.0

        data["spruce_trees"] = [
            t for t in data.get("spruce_trees", [])
            if not (-26.0 <= t["x"] <= -14.0 and -10.0 <= t["z"] <= 12.0)
            and not _in_freibad_or_chicane(t["x"], t["z"])
            and not _in_forest_miniramp_clearing(t["x"], t["z"])
        ]
        data["poplar_trees"] = [
            t for t in data.get("poplar_trees", [])
            if not _in_freibad_or_chicane(t["x"], t["z"])
            and not _in_forest_miniramp_clearing(t["x"], t["z"])
        ]
        data["fence_ivy"] = [
            t for t in data.get("fence_ivy", [])
            if not _in_freibad_or_chicane(t["x"], t["z"])
            and not _in_forest_miniramp_clearing(t["x"], t["z"])
        ]

        rng_f = random.Random(2026)

        # Dense towering dark Norway Spruce wall right behind South Quarterpipe (Unity Z = -19.8 .. -23.0, X in [-4..+12], user_ref01 & user_ref02!)
        # Spaced naturally ~2.6-3.0m behind the dark-green fence so trunks, fence, galvanized gate & drooping evergreen boughs all read crisply!
        for sx, sz, sh in [
            (-3.4, -20.0, 17.2), (-0.6, -20.2, 18.6), (2.2, -19.9, 19.6),
            (5.0, -20.1, 19.2), (8.2, -20.3, 18.4), (11.2, -20.0, 17.0),
            # Second staggered backdrop row for rich deep forest wall & sky peeks!
            (-1.8, -22.8, 20.2), (1.0, -23.0, 21.2), (3.8, -22.6, 21.6),
            (6.8, -23.2, 20.4), (9.8, -22.8, 19.2),
        ]:
            data["spruce_trees"].append({
                "x": sx, "y": 0.0, "z": sz, "height": sh,
                "rot_y_deg": round(rng_f.uniform(0.0, 360.0), 1),
            })

        # West screening trees behind the West fence (north of chicane exit + south cluster hiding Sprungturm)
        for sx, sz, sh in [
            (-21.6, -17.4, 13.8), (-24.6, -18.2, 14.6), (-28.4, -18.0, 14.2), (-32.4, -18.2, 13.6),
            (-21.8, 3.8, 13.4), (-22.0, 8.8, 13.0), (-21.8, 14.0, 12.6),
        ]:
            data["spruce_trees"].append({
                "x": sx, "y": 0.0, "z": sz, "height": sh,
                "rot_y_deg": round(rng_f.uniform(0.0, 360.0), 1),
            })

        # Lush Waldbad forest backdrop framing far West, North & South of the secret Freibad
        for sx, sz, sh in [
            (-51.8, -16.0, 15.2), (-52.4, -10.5, 16.0), (-53.0, -4.5, 15.4), (-52.2, 1.5, 16.2),
            (-52.6, 7.5, 15.0), (-51.8, 13.5, 14.8), (-46.5, 18.2, 14.5), (-40.5, 18.8, 15.2),
            (-34.5, 18.4, 14.0), (-28.5, 18.2, 13.8), (-46.5, -18.4, 14.8), (-40.5, -18.8, 15.6),
            (-36.5, -18.6, 14.4),
        ]:
            data["spruce_trees"].append({
                "x": sx, "y": 0.0, "z": sz, "height": sh,
                "rot_y_deg": round(rng_f.uniform(0.0, 360.0), 1),
            })

        # Big lush deciduous trees on North-East lawn + North-West hillside treeline (clear of Forest Miniramp!)
        for bx, bz, bh in [
            (6.5, 20.5, 12.5), (4.8, 22.0, 10.8), (8.2, 22.4, 11.2),
            (-4.0, 44.0, 14.5), (-12.0, 46.0, 15.5), (-22.0, 48.0, 13.8),
            (6.0, 52.0, 16.0), (16.0, 50.0, 14.5),
            (-8.0, 62.0, 17.5), (4.0, 66.0, 18.0), (-20.0, 64.0, 16.5),
        ]:
            if _in_forest_miniramp_clearing(bx, bz):
                continue
            data["poplar_trees"].append({
                "x": bx, "y": round(max(-0.08, _terrain_height_unity(bx, bz) - 0.12), 2), "z": bz, "height": bh,
                "rot_y_deg": round(rng_f.uniform(0.0, 360.0), 1),
            })

        # Outer scenic valley treeline (keep clear of extended Konfetti footprint X in [10..30], Z in [-23..26]!)
        for i in range(64):
            ang = (i / 64.0) * 2.0 * math.pi + rng_f.uniform(-0.04, 0.04)
            is_west_sun_side = (math.cos(ang) < -0.25)
            rad = rng_f.uniform(48.0, 82.0) if is_west_sun_side else rng_f.uniform(36.0, 68.0)
            ux = round(math.cos(ang) * rad, 2)
            uz = round(math.sin(ang) * rad, 2)
            if 10.0 <= ux <= 30.0 and -24.0 <= uz <= 26.0:
                continue
            if -29.5 <= ux <= -22.0:
                continue
            if _in_freibad_or_chicane(ux, uz) or _in_forest_miniramp_clearing(ux, uz):
                continue
            uy = round(max(-0.08, _terrain_height_unity(ux, uz) - 0.12), 2)
            entry = {
                "x": ux, "y": uy, "z": uz,
                "height": round(rng_f.uniform(11.0, 17.5), 2),
                "rot_y_deg": round(rng_f.uniform(0.0, 360.0), 1),
            }
            if i % 2 == 0:
                data["poplar_trees"].append(entry)
            else:
                data["spruce_trees"].append(entry)

        # Dense 360-degree Forest Miniramp clearing forest + screening belt from Waldbad Pool
        rng_fm = random.Random(42423)
        fm_cx, fm_cz = -38.0, 63.65
        fm_pts = []

        def _fm_tree_ok(ux: float, uz: float) -> bool:
            if _in_forest_miniramp_clearing(ux, uz):
                return False
            if _in_freibad_or_chicane(ux, uz):
                return False
            # Keep Skatepark + Konfetti & North footpath clear
            if -20.5 <= ux <= 31.0 and -24.5 <= uz <= 27.0:
                return False
            if -25.0 <= ux <= 41.0 and 27.5 <= uz <= 33.5:
                return False
            if any(math.hypot(ux - px, uz - pz) < 3.6 for px, pz in fm_pts):
                return False
            return True

        def _add_fm_tree(ux: float, uz: float) -> None:
            ux_r, uz_r = round(ux, 2), round(uz, 2)
            fm_pts.append((ux_r, uz_r))
            uy_r = round(max(-0.08, _terrain_height_unity(ux_r, uz_r) - 0.12), 2)
            is_spruce = (rng_fm.random() < 0.68)
            entry = {
                "x": ux_r,
                "y": uy_r,
                "z": uz_r,
                "height": round(rng_fm.uniform(12.0, 18.0) if is_spruce else rng_fm.uniform(11.5, 17.0), 2),
                "rot_y_deg": round(rng_fm.uniform(0.0, 360.0), 1),
            }
            if is_spruce:
                data["spruce_trees"].append(entry)
            else:
                data["poplar_trees"].append(entry)

        # 3 staggered elliptical rings around (-38.0, +63.65)
        for rx, rz, n_ring in ((20.0, 23.0, 26), (26.5, 29.5, 32), (33.5, 36.5, 34)):
            for i in range(n_ring):
                ang = (2.0 * math.pi * i / n_ring) + rng_fm.uniform(-0.10, 0.10)
                jit = rng_fm.uniform(-1.6, 1.6)
                ux = fm_cx + (rx + jit) * math.cos(ang)
                uz = fm_cz + (rz + jit) * math.sin(ang)
                if _fm_tree_ok(ux, uz):
                    _add_fm_tree(ux, uz)

        # Visual-screening belt between Waldbad Pool and Forest Miniramp clearing (X in [-52, -20], Z in [24, 44])
        for _ in range(40):
            if len([p for p in fm_pts if 24.0 <= p[1] <= 44.0 and -52.0 <= p[0] <= -20.0]) >= 14:
                break
            ux = rng_fm.uniform(-52.0, -20.0)
            uz = rng_fm.uniform(24.0, 44.0)
            if _fm_tree_ok(ux, uz):
                _add_fm_tree(ux, uz)
        print(f"[BlenderHQ v3] Placed {len(fm_pts)} Forest Miniramp surrounding spruce/poplar trees.")

        # Extra climbing green ivy along the East fence in front of extended Konfetti (Photos 1, 3, 4!)
        for ez in (-14.5, -10.5, -5.8, -1.2, 3.6, 8.2, 12.0):
            data["fence_ivy"].append({
                "x": 11.72, "y": 0.0, "z": ez,
                "height": round(rng_f.uniform(1.85, 2.35), 2),
                "rot_y_deg": round(90.0 + rng_f.uniform(-15.0, 15.0), 1),
            })

        # Continuous dense 3D leafy ivy wrapping the West hedge (closed off toward Waldbad)
        hz = -16.8
        while hz <= 17.5:
            data["fence_ivy"].append({
                "x": -19.65, "y": 0.0, "z": round(hz, 2),
                "height": round(rng_f.uniform(2.35, 2.75), 2),
                "rot_y_deg": round(-90.0 + rng_f.uniform(-14.0, 14.0), 1),
            })
            hz += 1.45

        # Wrap 3D ivy along BOTH sides of the overlapping privacy baffle hedge (x = -23.60, z in [-16.8, -5.4])
        bz = -16.6
        while bz <= -5.4:
            data["fence_ivy"].append({
                "x": -23.12, "y": 0.0, "z": round(bz, 2),
                "height": round(rng_f.uniform(2.45, 2.85), 2),
                "rot_y_deg": round(-90.0 + rng_f.uniform(-12.0, 12.0), 1),
            })
            data["fence_ivy"].append({
                "x": -24.08, "y": 0.0, "z": round(bz, 2),
                "height": round(rng_f.uniform(2.45, 2.85), 2),
                "rot_y_deg": round(90.0 + rng_f.uniform(-12.0, 12.0), 1),
            })
            bz += 1.60

        with open(fol_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"[BlenderHQ v3] Enriched foliage_placements.json: {len(data['spruce_trees'])} spruces, {len(data['poplar_trees'])} poplars, {len(data['fence_ivy'])} ivy clusters.")


def polish_concrete_obstacles():
    """Smooth curved ramp transitions ONLY — keep Hubba/Curb 100% crisp 90-degree sharp (NO rounded edges!)."""
    # Note: south_populaer_quarter sets smooth=True on curved transition & smooth=False on crisp side cheeks directly!
    smooth_targets = (
        "north_populaer_rollin", "center_populaer_funbox_body",
        "freibad_pool_plaster", "freibad_pool_tile", "freibad_coping_stone", "freibad_slide_yellow",
        "forest_miniramp_obst_miniramp_north_quarter", "forest_miniramp_obst_miniramp_spine_",
        "forest_miniramp_obst_miniramp_wobbel_", "forest_miniramp_obst_spine_return_quarter",
        "forest_miniramp_coping_",
    )
    # Note: center_populaer_funbox_hubba intentionally EXCLUDED (sharp 90 deg),
    # and west_mannypad_curb_block_a/b intentionally EXCLUDED (preserve custom unique UVs & recessed rabbet!).
    bevel_targets = (
        "center_populaer_funbox_stair_1", "center_populaer_funbox_stair_2", "center_populaer_funbox_stair_3",
        "center_populaer_funbox_stairs_landing",
    )

    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        lname = obj.name.lower()
        if any(lname == t or lname.startswith(t) for t in smooth_targets):
            mesh = obj.data
            for p in mesh.polygons:
                p.use_smooth = True
            bm = bmesh.new()
            bm.from_mesh(mesh)
            for e in bm.edges:
                if len(e.link_faces) == 2:
                    e.smooth = (e.calc_face_angle(0.0) < math.radians(38.0))
            bm.to_mesh(mesh)
            bm.free()
        elif lname == "center_populaer_funbox_hubba":
            # Explicitly flat-shaded razor-sharp 90-degree concrete faces!
            for p in obj.data.polygons:
                p.use_smooth = False
        elif any(lname == t for t in bevel_targets):
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
            sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40.0)]
            if sharp_edges:
                bmesh.ops.bevel(bm, geom=sharp_edges, offset=0.008, segments=2, affect='EDGES', clamp_overlap=True)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            add_box_uv(bm, uv_scale=0.5)
            bm.to_mesh(obj.data)
            bm.free()
            for p in obj.data.polygons:
                p.use_smooth = False


def run_pipeline():
    print("[BlenderHQ v4] === Step 0: Building Dedicated Bockenem Norway Spruces (FBX + 2K Dark Spruce Textures) ===")
    build_bockenem_spruces()

    print("[BlenderHQ v4] === Step 1: Baking Photo-Matched 2K PBR Textures + Decals ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    generate_all_photoreal_textures()
    generate_freibad_photoreal_textures(TEX_DIR)

    print("[BlenderHQ v4] === Step 2: Importing Pristine Bockenem OBJ & Applying Reference-Photo Details ===")
    if not os.path.exists(BACKUP_OBJ_PATH):
        shutil.copy2(OBJ_PATH, BACKUP_OBJ_PATH)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=BACKUP_OBJ_PATH, use_split_objects=True, use_split_groups=True)
    print(f"[BlenderHQ v4] Imported {len(bpy.data.objects)} objects from backup OBJ.")

    upgrade_konfetti_architecture()
    upgrade_hubba_sharp_metal_edges_and_dark_seams()
    upgrade_south_quarter_and_railings()
    upgrade_curb_angle_iron_macro()
    upgrade_perimeter_fence_and_gate()
    add_park_props_and_ambergau_valley()
    upgrade_freibad_pool_photoreal()
    polish_concrete_obstacles()

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.wm.obj_export(
        filepath=OBJ_PATH,
        export_selected_objects=False,
        export_materials=False,
        export_normals=True,
        export_uv=True,
        export_object_groups=True,
        export_triangulated_mesh=True,
    )
    print(f"[BlenderHQ v3] Exported Reference-Photo Perfected OBJ -> {OBJ_PATH} ({os.path.getsize(OBJ_PATH)} bytes)")

    print("[BlenderHQ v3] === Step 3: Exporting Clean Browsergame GLB (1024px Embedded PBR) ===")
    export_browsergame_glb(TEX_DIR, GLB_PATH, max_tex_res=1024)


if __name__ == "__main__":
    run_pipeline()
