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
    # 1. ASPHALT (Dark weathered German charcoal asphalt, high-contrast vs light concrete obstacles!)
    # ------------------------------------------------------------------
    macro = fbm(S, [(3, 0.45), (8, 0.35), (20, 0.20)], seed=101)
    wear = fbm(S, [(5, 0.50), (14, 0.30), (36, 0.20)], seed=109)
    pebble_coarse = fbm(S, [(96, 0.45), (192, 0.35), (384, 0.20)], seed=102)
    grit_fine = _tile_noise(S, 512, seed=103)
    quartz_flecks = (_tile_noise(S, 448, seed=104) > 0.74).astype(np.float32) * 0.075
    dark_basalt = (_tile_noise(S, 384, seed=107) < 0.24).astype(np.float32) * 0.065
    crack_field = np.abs(fbm(S, [(5, 0.55), (14, 0.30), (36, 0.15)], seed=105) - 0.5)
    crack_mask = np.clip(1.0 - crack_field / 0.010, 0.0, 1.0) ** 2.2 * 0.55
    # Subtle dusty worn patches & darker weathered bitumen areas (real Bockenem charcoal asphalt)
    dust_patch = np.clip(wear - 0.54, 0.0, 1.0) * 0.075
    damp_spot = np.clip(0.40 - macro, 0.0, 1.0) * 0.105

    base_val = np.clip(
        0.215
        + (macro - 0.5) * 0.055
        + (pebble_coarse - 0.5) * 0.068
        + (grit_fine - 0.5) * 0.052
        + quartz_flecks
        - dark_basalt
        + dust_patch
        - damp_spot
        - crack_mask * 0.12,
        0.04, 0.45
    )
    albedo = np.stack([base_val * 0.975, base_val * 0.985, base_val * 1.010], axis=-1)
    height = np.clip(0.5 + (pebble_coarse - 0.5) * 0.55 + (grit_fine - 0.5) * 0.45 + quartz_flecks * 0.7 - crack_mask * 0.55, 0.0, 1.0)
    ao = np.clip(0.82 + (pebble_coarse - 0.5) * 0.20 - crack_mask * 0.42, 0.32, 1.0)
    smooth = np.clip(0.15 + quartz_flecks * 1.5 + damp_spot * 0.45 - dust_patch * 0.30, 0.08, 0.38)
    save_pbr_set("asphalt", albedo, height, np.zeros((S, S), np.float32), ao, smooth, normal_strength=4.6)

    # ------------------------------------------------------------------
    # 2. PRECAST POPULAER CONCRETE (Photos 1-4: crisp light warm concrete + pores + subtle weathering)
    # ------------------------------------------------------------------
    c_macro = fbm(S, [(3, 0.45), (8, 0.35), (20, 0.20)], seed=201)
    c_med = fbm(S, [(48, 0.5), (112, 0.3), (224, 0.2)], seed=202)
    c_fine = _tile_noise(S, 512, seed=203)
    pores = (_tile_noise(S, 256, seed=204) < 0.042).astype(np.float32) * _tile_noise(S, 128, seed=205)
    streaks = fbm(S, [(16, 0.6), (48, 0.4)], seed=206)
    streak_v = np.mean(streaks, axis=0, keepdims=True) * 0.32 + streaks * 0.68
    scuff = np.clip(fbm(S, [(10, 0.5), (28, 0.5)], seed=207) - 0.62, 0.0, 1.0) * 0.22

    cv = 0.695 + (c_macro - 0.5) * 0.090 + (c_med - 0.5) * 0.060 + (c_fine - 0.5) * 0.038 - pores * 0.16 - (streak_v - 0.5) * 0.045 - scuff * 0.16
    albedo = np.stack([cv * 1.015, cv * 1.000, cv * 0.962], axis=-1)
    height = np.clip(0.55 + (c_med - 0.5) * 0.25 + (c_fine - 0.5) * 0.18 - pores * 0.52, 0.0, 1.0)
    ao = np.clip(0.92 - pores * 0.34 - scuff * 0.14 + (c_macro - 0.5) * 0.06, 0.45, 1.0)
    smooth = np.clip(0.28 + (c_macro - 0.5) * 0.12 - pores * 0.18 + scuff * 0.22, 0.12, 0.52)
    save_pbr_set("concrete", albedo, height, np.zeros((S, S), np.float32), ao, smooth, normal_strength=2.5)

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

    # 1. Asphalt longitudinal N-S bitumen paving lane seams ONLY (parallel to Jugendtreff Konfetti house along Y!)
    for ax in (-8.25, -4.40, -0.55, 3.30, 7.15, 11.00, 14.40):
        bm_add_box(bm_seams, (ax, -0.86, 0.0032), (0.042, 33.15, 0.0040))

    # 2. Exact dark precast concrete module joint seams on the Center Pyramid / Funbox (Photos 2, 3, 4!)
    fn_north = Vector((0.0, -0.83, 2.93)).normalized()
    fn_south = Vector((0.0, +0.83, 2.93)).normalized()
    fn_west = Vector((+0.83, 0.0, 2.48)).normalized()
    seam_w = 0.034
    seam_t = 0.006

    # (i) Iconic longitudinal dark seam at X = -1.93 running straight up North bank, over deck, down South bank! (Photos 2 & 4!)
    bm_add_oriented_bar(bm_seams, Vector((-1.93, -4.80, 0.00)) + fn_north * 0.005,
                        Vector((-1.93, -1.87, 0.83)) + fn_north * 0.005, seam_w, seam_t, normal_hint=fn_north)
    bm_add_box(bm_seams, (-1.93, (-1.87 + 0.72) * 0.5, 0.83 + 0.004), (seam_w, 0.72 - (-1.87) + 0.02, seam_t))
    bm_add_oriented_bar(bm_seams, Vector((-1.93, 0.72, 0.83)) + fn_south * 0.005,
                        Vector((-1.93, 3.65, 0.00)) + fn_south * 0.005, seam_w, seam_t, normal_hint=fn_south)

    # (ii) TWO iconic dark transverse module seams running straight down the West hip bank (Y=-1.87 & Y=+0.72, Photo 3!)
    bm_add_oriented_bar(bm_seams, Vector((-1.93, -1.87, 0.83)) + fn_west * 0.005,
                        Vector((0.55, -1.87, 0.00)) + fn_west * 0.005, seam_w, seam_t, normal_hint=fn_west)
    bm_add_oriented_bar(bm_seams, Vector((-1.93, 0.72, 0.83)) + fn_west * 0.005,
                        Vector((0.55, 0.72, 0.00)) + fn_west * 0.005, seam_w, seam_t, normal_hint=fn_west)

    # (iii) Deck-to-bank crest seams across the straight top (X in [-4.45..-1.93], Z=0.834, zero Z-fighting!)
    bm_add_box(bm_seams, ((-4.45 - 1.93) * 0.5, -1.87, 0.834), (2.52, 0.024, seam_t))
    bm_add_box(bm_seams, ((-4.45 - 1.93) * 0.5,  0.72, 0.834), (2.52, 0.024, seam_t))

    create_mesh_obj("scenery_seams_wheelie_bin_rubber", bm_seams, uv_scale=1.0, smooth=False)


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

        # Extra lush tall dark spruces right behind the South Quarterpipe (Unity Z = -18.5 .. -20.5, X in [-4..+11], Photos 2 & 4!)
        for sx, sz, sh in [
            (-2.5, -18.8, 15.2), (0.2, -19.2, 16.4), (3.0, -18.9, 15.8),
            (5.8, -19.1, 16.6), (8.4, -18.6, 14.8), (10.6, -19.5, 13.8),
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
    smooth_targets = (
        "north_populaer_rollin", "south_populaer_quarter", "center_populaer_funbox_body",
        "freibad_pool_plaster", "freibad_pool_tile", "freibad_coping_stone", "freibad_slide_yellow",
        "forest_miniramp_obst_miniramp_north_quarter", "forest_miniramp_obst_miniramp_spine_",
        "forest_miniramp_obst_miniramp_wobbel_", "forest_miniramp_obst_spine_return_quarter",
        "forest_miniramp_coping_",
    )
    # Note: center_populaer_funbox_hubba intentionally EXCLUDED from bevel_targets so its corners stay 100% sharp 90 deg!
    bevel_targets = (
        "west_mannypad_curb_block_a", "west_mannypad_curb_block_b",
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
    print("[BlenderHQ v3] === Step 1: Baking Photo-Matched 2K PBR Textures + Decals ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    generate_all_photoreal_textures()
    generate_freibad_photoreal_textures(TEX_DIR)

    print("[BlenderHQ v3] === Step 2: Importing Pristine Bockenem OBJ & Applying Reference-Photo Details ===")
    if not os.path.exists(BACKUP_OBJ_PATH):
        shutil.copy2(OBJ_PATH, BACKUP_OBJ_PATH)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=BACKUP_OBJ_PATH, use_split_objects=True, use_split_groups=True)
    print(f"[BlenderHQ v3] Imported {len(bpy.data.objects)} objects from backup OBJ.")

    upgrade_konfetti_architecture()
    upgrade_hubba_sharp_metal_edges_and_dark_seams()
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
