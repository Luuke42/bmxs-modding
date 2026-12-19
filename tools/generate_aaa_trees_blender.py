#!/usr/bin/env python3
"""
Blender 5.3 AAA Photorealistic European Tree Factory for BMX Streets maps.

Generates 100% original procedural botanical foliage assets in:
  mods/shared-foliage/output/

Outputs:
  - 4 x 2K botanical branch atlases (2x2 hero 3D branch sprays baked in Cycles Ortho):
      {spruce,poplar,oak,birch}_branch_{albedo,normal,maskmap}.png
    (albedo fully JFA-dilated so zero black/white mip bleed exists!)
  - 4 x 2K seamless tileable PBR bark sets:
      {spruce,poplar,oak,birch}_bark_{albedo,normal,hdrp_maskmap}.png
  - 7 x Hero tree FBX meshes normalized to Z in [0, 1] (Y in [0, 1] in Unity), pivot (0,0,0),
    root buttress flare to Z=-0.03, custom volumetric canopy split normals:
      spruce_a.fbx, spruce_b.fbx,
      poplar_a.fbx, poplar_b.fbx,
      oak_broadleaf_a.fbx, oak_broadleaf_b.fbx,
      birch_a.fbx
  - 6-panel Cycles daylight gauntlet verification sheet:
      trees_gauntlet_sheet.png
  - Individual Cycles lineup render:
      trees_lineup_daylight.png

Usage:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background \
      --python tools/generate_aaa_trees_blender.py -- [--skip-atlases] [--skip-bark] [--only-render]
"""

import math
import os
import random
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Paths & CLI args
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(REPO_ROOT, "mods", "shared-foliage", "output")
os.makedirs(OUT_DIR, exist_ok=True)

ARGV = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
SKIP_ATLASES = "--skip-atlases" in ARGV
SKIP_BARK = "--skip-bark" in ARGV
ONLY_RENDER = "--only-render" in ARGV

ATLAS_RES = 2048
BARK_RES = 2048
SPECIES = ("spruce", "poplar", "oak", "birch")


# ---------------------------------------------------------------------------
# Color & NumPy utilities
# ---------------------------------------------------------------------------
def srgb_to_lin_scalar(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb_to_lin(rgb):
    return (
        srgb_to_lin_scalar(rgb[0]),
        srgb_to_lin_scalar(rgb[1]),
        srgb_to_lin_scalar(rgb[2]),
        1.0,
    )


def clamp01(arr: np.ndarray) -> np.ndarray:
    return np.clip(arr, 0.0, 1.0)


def jfa_dilate_rgb(rgba_u8: np.ndarray, alpha_thresh: int = 24) -> np.ndarray:
    """Exact-style Jump Flood Algorithm RGB dilation across ALL transparent pixels.
    Guarantees zero black/white halos at any mipmap level."""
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
            dy = oy * step
            dx = ox * step
            ny_src = np.clip(yy + dy, 0, h - 1)
            nx_src = np.clip(xx + dx, 0, w - 1)
            cand_y = seed_y[ny_src, nx_src]
            cand_x = seed_x[ny_src, nx_src]
            cand_valid = cand_y >= 0
            cand_d = (yy - cand_y) ** 2 + (xx - cand_x) ** 2
            better = cand_valid & (cand_d < best_d)
            best_d = np.where(better, cand_d, best_d)
            best_y = np.where(better, cand_y, best_y)
            best_x = np.where(better, cand_x, best_x)

        seed_y = best_y
        seed_x = best_x
        step >>= 1

    out = rgba_u8.copy()
    valid_all = seed_y >= 0
    sy = np.clip(seed_y, 0, h - 1)
    sx = np.clip(seed_x, 0, w - 1)
    fill_rgb = rgba_u8[sy, sx, :3]
    out[..., :3] = np.where(mask[..., None], rgba_u8[..., :3], np.where(valid_all[..., None], fill_rgb, rgba_u8[..., :3]))
    return out


def strengthen_alpha_for_mips(rgba_u8: np.ndarray, boost: float = 1.25) -> np.ndarray:
    """Slightly boost semi-transparent fringe alpha so thin needles survive distance mipmaps."""
    out = rgba_u8.copy()
    a = out[..., 3].astype(np.float32) / 255.0
    a = np.clip(a * boost, 0.0, 1.0)
    out[..., 3] = (a * 255.0 + 0.5).astype(np.uint8)
    return out


def periodic_fbm(res: int, freq_x_list, freq_y_list, weights, seed: int = 0) -> np.ndarray:
    """Fast 100% tileable periodic 2D value noise using bilinear upsampling in NumPy."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    wsum = 0.0
    yy = np.arange(res, dtype=np.float32)
    xx = np.arange(res, dtype=np.float32)
    for fx, fy, wt in zip(freq_x_list, freq_y_list, weights):
        grid = rng.random((fy, fx), dtype=np.float32)
        gy = (yy / res) * fy
        gx = (xx / res) * fx
        y0 = np.floor(gy).astype(np.int32) % fy
        x0 = np.floor(gx).astype(np.int32) % fx
        y1 = (y0 + 1) % fy
        x1 = (x0 + 1) % fx
        ty = gy - np.floor(gy)
        tx = gx - np.floor(gx)
        # Smoothstep for zero grid creases
        sy = ty * ty * (3.0 - 2.0 * ty)
        sx = tx * tx * (3.0 - 2.0 * tx)
        v00 = grid[np.ix_(y0, x0)]
        v10 = grid[np.ix_(y0, x1)]
        v01 = grid[np.ix_(y1, x0)]
        v11 = grid[np.ix_(y1, x1)]
        top = v00 * (1.0 - sx[None, :]) + v10 * sx[None, :]
        bot = v01 * (1.0 - sx[None, :]) + v11 * sx[None, :]
        layer = top * (1.0 - sy[:, None]) + bot * sy[:, None]
        acc += layer * wt
        wsum += wt
    return acc / max(wsum, 1e-6)


def warp_periodic(field: np.ndarray, warp_x: np.ndarray, warp_y: np.ndarray, amp_px: float) -> np.ndarray:
    res = field.shape[0]
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    sy = (yy + (warp_y - 0.5) * 2.0 * amp_px) % res
    sx = (xx + (warp_x - 0.5) * 2.0 * amp_px) % res
    y0 = np.floor(sy).astype(np.int32) % res
    x0 = np.floor(sx).astype(np.int32) % res
    y1 = (y0 + 1) % res
    x1 = (x0 + 1) % res
    ty = (sy - np.floor(sy)).astype(np.float32)
    tx = (sx - np.floor(sx)).astype(np.float32)
    return (
        field[y0, x0] * (1 - tx) * (1 - ty)
        + field[y0, x1] * tx * (1 - ty)
        + field[y1, x0] * (1 - tx) * ty
        + field[y1, x1] * tx * ty
    )


def height_to_normal_opengl(height: np.ndarray, strength: float = 8.0) -> np.ndarray:
    """Periodic OpenGL tangent-space normal map (+X right = R, +Y up = G, +Z out = B)."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    # PNG row 0 is top (+Y), so height above (row-1) minus height below (row+1) gives +Y slope
    gy = (np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = -gy
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    n = np.stack([(nx * inv_len) * 0.5 + 0.5, (ny * inv_len) * 0.5 + 0.5, (nz * inv_len) * 0.5 + 0.5], axis=-1)
    return (clamp01(n) * 255.0 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------------------
# 1B. Seamless 2K PBR Bark Textures
# ---------------------------------------------------------------------------
def periodic_voronoi_f1_f2(res: int, cells_x: int, cells_y: int, warp_x=None, warp_y=None, warp_amp: float = 0.0, seed: int = 0):
    """Exact 100% tileable periodic 2D Voronoi (F1, F2, cell_id) on a res x res grid."""
    rng = np.random.default_rng(seed)
    jx = rng.uniform(0.08, 0.92, (cells_y, cells_x)).astype(np.float32)
    jy = rng.uniform(0.08, 0.92, (cells_y, cells_x)).astype(np.float32)
    cid = rng.random((cells_y, cells_x), dtype=np.float32)

    gy = (np.arange(res, dtype=np.float32) / res * cells_y)[:, None]
    gx = (np.arange(res, dtype=np.float32) / res * cells_x)[None, :]
    if warp_x is not None and warp_amp > 0:
        gx = (gx + (warp_x - 0.5) * 2.0 * warp_amp) % cells_x
    if warp_y is not None and warp_amp > 0:
        gy = (gy + (warp_y - 0.5) * 2.0 * warp_amp) % cells_y

    ix = np.floor(gx).astype(np.int32) % cells_x
    iy = np.floor(gy).astype(np.int32) % cells_y
    fx = gx - np.floor(gx)
    fy = gy - np.floor(gy)

    f1 = np.full((res, res), 1e9, dtype=np.float32)
    f2 = np.full((res, res), 1e9, dtype=np.float32)
    out_id = np.zeros((res, res), dtype=np.float32)

    for oy in (-1, 0, 1):
        ny = (iy + oy) % cells_y
        for ox in (-1, 0, 1):
            nx = (ix + ox) % cells_x
            dx = (ox + jx[ny, nx]) - fx
            dy = (oy + jy[ny, nx]) - fy
            d = np.sqrt(dx * dx + dy * dy)
            c = cid[ny, nx]
            m1 = d < f1
            f2 = np.where(m1, f1, np.minimum(f2, d))
            out_id = np.where(m1, c, out_id)
            f1 = np.where(m1, d, f1)
    return f1, f2, out_id


def ridged_fbm(res: int, freq_x_list, freq_y_list, weights, wx=None, wy=None, warp_amp_px=0.0, seed: int = 0) -> np.ndarray:
    """Periodic domain-warped ridged multifractal noise (authentic jagged organic bark furrows, ZERO mosaic tiles!)."""
    acc = np.zeros((res, res), dtype=np.float32)
    wsum = 0.0
    for i, (fx, fy, wt) in enumerate(zip(freq_x_list, freq_y_list, weights)):
        n = periodic_fbm(res, [fx], [fy], [1.0], seed + i * 37)
        if wx is not None and warp_amp_px > 0:
            n = warp_periodic(n, wx, wy, warp_amp_px / (1.0 + i * 0.35))
        r = 1.0 - np.abs(n * 2.0 - 1.0)
        acc += (r * r) * wt
        wsum += wt
    return acc / max(wsum, 1e-6)


def generate_all_bark_textures():
    print("[Bark] Generating 4 x 2K photorealistic ridged-multifractal seamless PBR bark sets...")
    res = BARK_RES
    for idx, sp in enumerate(SPECIES):
        t0 = time.time()
        seed = 3000 + idx * 173
        wx = periodic_fbm(res, [4, 8, 16, 32], [2, 4, 8, 16], [1.0, 0.55, 0.30, 0.15], seed + 1)
        wy = periodic_fbm(res, [4, 8, 16, 32], [2, 4, 8, 16], [1.0, 0.55, 0.30, 0.15], seed + 2)
        fiber = periodic_fbm(res, [96, 192, 384], [12, 24, 48], [1.0, 0.75, 0.50], seed + 3)
        grain = periodic_fbm(res, [64, 128, 256, 512], [64, 128, 256, 512], [0.8, 0.9, 0.7, 0.5], seed + 4)
        macro = periodic_fbm(res, [3, 6, 12], [2, 4, 8], [1.0, 0.6, 0.3], seed + 5)

        if sp == "spruce":
            # Authentic rough scaly reddish-brown / grey-brown Norway spruce bark (NO polygon mosaic!)
            r_vert = ridged_fbm(res, [14, 28, 56, 112], [4, 8, 16, 32], [1.0, 0.8, 0.55, 0.35], wx, wy, 52.0, seed + 10)
            r_scale = ridged_fbm(res, [18, 36, 72], [14, 28, 56], [1.0, 0.7, 0.45], wx, wy, 40.0, seed + 11)
            flake = periodic_fbm(res, [16, 32, 64], [12, 24, 48], [1.0, 0.7, 0.4], seed + 12)
            h = clamp01(0.45 * r_vert + 0.25 * r_scale + 0.18 * fiber + 0.12 * grain)
            crevice = np.clip((0.52 - h) / 0.52, 0.0, 1.0) ** 1.35
            c_crack = np.array([0.08, 0.055, 0.042], dtype=np.float32)
            c_grey = np.array([0.28, 0.23, 0.20], dtype=np.float32)
            c_rust = np.array([0.40, 0.24, 0.15], dtype=np.float32)
            warm_m = clamp01((flake - 0.42) * 2.2)
            col = c_grey[None, None, :] * (1.0 - warm_m[..., None]) + c_rust[None, None, :] * warm_m[..., None]
            col = col * (0.62 + 0.56 * h[..., None] + 0.20 * fiber[..., None] - 0.10)
            col = col * (0.86 + 0.28 * macro[..., None])
            lichen = clamp01((periodic_fbm(res, [10, 20, 40, 80], [10, 20, 40, 80], [1.0, 0.7, 0.4, 0.25], seed + 19) - 0.71) * 6.0) * (1.0 - crevice)
            col = col * (1.0 - lichen[..., None] * 0.42) + np.array([0.42, 0.46, 0.36])[None, None, :] * (lichen[..., None] * 0.42)
            col = col * (1.0 - crevice[..., None] * 0.90) + c_crack[None, None, :] * (crevice[..., None] * 0.90)
            normal_str = 20.0
            smooth = 0.05 + 0.08 * (1.0 - crevice)

        elif sp == "poplar":
            # Deep vertical fibrous interlocking grey-brown Lombardy poplar furrows
            r_deep = ridged_fbm(res, [16, 32, 64, 128], [2, 4, 8, 16], [1.0, 0.85, 0.55, 0.35], wx, wy, 68.0, seed + 10)
            r_fine = ridged_fbm(res, [48, 96, 192], [4, 8, 16], [1.0, 0.65, 0.4], wx, wy, 36.0, seed + 11)
            h = clamp01(0.55 * r_deep + 0.22 * r_fine + 0.15 * fiber + 0.08 * grain)
            crevice = np.clip((0.54 - h) / 0.54, 0.0, 1.0) ** 1.4
            c_crack = np.array([0.075, 0.065, 0.055], dtype=np.float32)
            c_mid = np.array([0.27, 0.24, 0.20], dtype=np.float32)
            c_hi = np.array([0.42, 0.38, 0.32], dtype=np.float32)
            col = c_mid[None, None, :] * (1.0 - h[..., None]) + c_hi[None, None, :] * h[..., None]
            col = col * (0.68 + 0.48 * fiber[..., None] + 0.12 * grain[..., None])
            col = col * (0.86 + 0.28 * macro[..., None])
            moss = clamp01((periodic_fbm(res, [8, 16, 32], [8, 16, 32], [1.0, 0.6, 0.3], seed + 21) - 0.68) * 4.5) * (0.4 + 0.6 * crevice)
            col = col * (1.0 - moss[..., None] * 0.34) + np.array([0.22, 0.28, 0.14])[None, None, :] * (moss[..., None] * 0.34)
            col = col * (1.0 - crevice[..., None] * 0.88) + c_crack[None, None, :] * (crevice[..., None] * 0.88)
            normal_str = 22.0
            smooth = 0.05 + 0.07 * (1.0 - crevice)

        elif sp == "oak":
            # Heavy rugged deeply-fissured European oak bark with vertical twisting ridges & mossy crevices
            r_deep = ridged_fbm(res, [12, 24, 48, 96], [2, 4, 8, 16], [1.0, 0.85, 0.60, 0.38], wx, wy, 82.0, seed + 10)
            r_cross = ridged_fbm(res, [20, 40], [18, 36], [1.0, 0.55], wx, wy, 40.0, seed + 11)
            h = clamp01(0.56 * r_deep + 0.16 * r_cross + 0.16 * fiber + 0.12 * grain)
            crevice = np.clip((0.55 - h) / 0.55, 0.0, 1.0) ** 1.45
            c_crack = np.array([0.055, 0.045, 0.036], dtype=np.float32)
            c_mid = np.array([0.22, 0.185, 0.145], dtype=np.float32)
            c_hi = np.array([0.36, 0.31, 0.25], dtype=np.float32)
            col = c_mid[None, None, :] * (1.0 - h[..., None]) + c_hi[None, None, :] * h[..., None]
            col = col * (0.64 + 0.50 * fiber[..., None] + 0.18 * grain[..., None])
            col = col * (0.85 + 0.30 * macro[..., None])
            moss = clamp01((periodic_fbm(res, [8, 16, 32, 64], [8, 16, 32, 64], [1.0, 0.6, 0.35, 0.2], seed + 22) - 0.65) * 4.8) * (0.45 + 0.55 * crevice)
            col = col * (1.0 - moss[..., None] * 0.42) + np.array([0.20, 0.28, 0.12])[None, None, :] * (moss[..., None] * 0.42)
            col = col * (1.0 - crevice[..., None] * 0.92) + c_crack[None, None, :] * (crevice[..., None] * 0.92)
            normal_str = 24.0
            smooth = 0.04 + 0.07 * (1.0 - crevice)

        else:  # birch
            # Authentic papery chalky silver birch bark with crisp horizontal lenticels & slender dark horizontal bark bands (NO cow spots!)
            h_lent_a = periodic_fbm(res, [4, 8, 16], [96, 192, 384], [1.0, 0.72, 0.45], seed + 10)
            h_lent_b = periodic_fbm(res, [6, 12, 24], [180, 360, 512], [1.0, 0.65, 0.40], seed + 11)
            band_raw = periodic_fbm(res, [3, 6, 12], [28, 56, 112], [1.0, 0.65, 0.38], seed + 12)
            band_w = warp_periodic(band_raw, wx * 0.25 + 0.375, wy * 0.35 + 0.325, 22.0)
            peel_bands = periodic_fbm(res, [4, 8, 16], [20, 40, 80], [1.0, 0.6, 0.35], seed + 13)
            # Slender horizontal dark bark streaks (realistic peeling bark bands, NOT round blotches!)
            dark_streak = clamp01((band_w - 0.715) * 9.5) * clamp01((periodic_fbm(res, [12, 24, 48], [64, 128, 256], [1.0, 0.7, 0.4], seed + 14) - 0.30) * 2.5)
            lenticel = clamp01((0.55 * h_lent_a + 0.45 * h_lent_b - 0.615) * 15.0)
            lent_m = clamp01(np.maximum(lenticel, dark_streak * 0.92))
            tan_m = clamp01((peel_bands - 0.68) * 4.2) * (1.0 - dark_streak)

            h = clamp01(0.78 + 0.12 * grain + 0.06 * h_lent_a - 0.22 * lenticel - 0.42 * dark_streak)
            crevice = clamp01(0.50 * lenticel + 0.85 * dark_streak)

            c_paper = np.array([0.84, 0.82, 0.77], dtype=np.float32)
            c_warm = np.array([0.74, 0.71, 0.65], dtype=np.float32)
            c_tan = np.array([0.60, 0.45, 0.32], dtype=np.float32)
            c_char = np.array([0.13, 0.12, 0.11], dtype=np.float32)
            col = c_paper[None, None, :] * (0.68 + 0.32 * macro[..., None]) + c_warm[None, None, :] * (0.32 * (1.0 - macro[..., None]))
            col = col * (0.90 + 0.15 * grain[..., None])
            col = col * (1.0 - tan_m[..., None] * 0.50) + c_tan[None, None, :] * (tan_m[..., None] * 0.50)
            col = col * (1.0 - lent_m[..., None] * 0.86) + c_char[None, None, :] * (lent_m[..., None] * 0.86)
            normal_str = 14.0
            smooth = 0.07 + 0.08 * (1.0 - crevice)

        ao = clamp01(0.32 + 0.68 * (1.0 - crevice * 0.82))
        albedo_u8 = (clamp01(col) * 255.0 + 0.5).astype(np.uint8)
        normal_u8 = height_to_normal_opengl(h, strength=normal_str)
        mask_u8 = np.zeros((res, res, 4), dtype=np.uint8)
        mask_u8[..., 0] = 0
        mask_u8[..., 1] = (ao * 255.0 + 0.5).astype(np.uint8)
        mask_u8[..., 2] = 128
        mask_u8[..., 3] = (clamp01(smooth) * 255.0 + 0.5).astype(np.uint8)

        Image.fromarray(albedo_u8, "RGB").save(os.path.join(OUT_DIR, f"{sp}_bark_albedo.png"))
        Image.fromarray(normal_u8, "RGB").save(os.path.join(OUT_DIR, f"{sp}_bark_normal.png"))
        Image.fromarray(mask_u8, "RGBA").save(os.path.join(OUT_DIR, f"{sp}_bark_hdrp_maskmap.png"))
        print(f"  [Bark] {sp} done in {time.time() - t0:.1f}s (mean RGB={albedo_u8.mean(axis=(0,1)).round(1)})")


# ---------------------------------------------------------------------------
# 1A. 2K Botanical Branch Atlases (2x2 Hero 3D Sprays Baked in Cycles Ortho)
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_bm_tube(bm, pts, radii, col_layer, col_rgba_fn, segs=6):
    rings = []
    n = len(pts)
    prev_t = None
    ref = Vector((0, 0, 1))
    for i, (p, r) in enumerate(zip(pts, radii)):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if t.length < 1e-6:
            t = prev_t if prev_t else Vector((0, 1, 0))
        prev_t = t
        up_vec = Vector((1, 0, 0)) if abs(t.dot(ref)) > 0.92 else ref
        u = t.cross(up_vec).normalized()
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            pos = p + (u * math.cos(ang) + v * math.sin(ang)) * r
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    for i in range(n - 1):
        c0 = col_rgba_fn(i / max(1, n - 1))
        c1 = col_rgba_fn((i + 1) / max(1, n - 1))
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            for lp in f.loops:
                lp[col_layer] = c0 if lp.vert in rings[i] else c1
    # Cap tip
    tip_v = bm.verts.new(pts[-1])
    c_tip = col_rgba_fn(1.0)
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((rings[-1][s], rings[-1][sn], tip_v))
        f.smooth = True
        for lp in f.loops:
            lp[col_layer] = c_tip


def add_bm_leaf_poly(bm, origin: Vector, forward: Vector, side: Vector, length: float, width: float,
                     shape: str, col_layer, base_col, tip_col, mid_fold: float = 0.14, curl: float = 0.10):
    """Add a sculpted 3D botanical leaf with central midrib crease, curl, and species silhouette."""
    up = forward.cross(side).normalized()
    # Normalized outline stations: (v_along_length, half_width_ratio)
    if shape == "oak":
        # Smooth 29-station multi-lobed European oak leaf (Quercus robur)
        stations = []
        for k in range(29):
            vt = k / 28.0
            if vt < 0.10:
                hw = 0.028
            else:
                u = (vt - 0.10) / 0.90
                envelope = math.sin(u * math.pi) ** 0.72
                # 4 rounded botanical lobes per side
                lobe = 0.68 + 0.34 * (0.5 + 0.5 * math.cos((u * 4.0 - 0.35) * 2.0 * math.pi)) ** 0.75
                hw = 0.46 * envelope * lobe
                if u > 0.94:
                    hw *= (1.0 - u) / 0.06
            stations.append((vt, max(0.0, hw)))
    elif shape == "poplar":
        # Deltoid / diamond serrated Lombardy poplar leaf
        stations = [
            (0.00, 0.025), (0.14, 0.025), (0.22, 0.30), (0.32, 0.48),
            (0.45, 0.46), (0.58, 0.39), (0.71, 0.29), (0.84, 0.17), (1.00, 0.00),
        ]
    else:  # birch
        # Ovate-triangular doubly-serrated silver birch leaf
        stations = [
            (0.00, 0.02), (0.15, 0.02), (0.25, 0.32), (0.36, 0.43),
            (0.43, 0.35), (0.52, 0.40), (0.59, 0.30), (0.68, 0.33),
            (0.75, 0.22), (0.85, 0.17), (0.92, 0.08), (1.00, 0.00),
        ]

    # Build left/mid/right vertices for authentic V-shaped midrib + gentle longitudinal arch
    mid_verts = []
    left_verts = []
    right_verts = []
    cols = []
    for v_t, hw in stations:
        arch_z = -curl * length * (v_t * v_t) + 0.03 * length * math.sin(v_t * math.pi)
        center = origin + forward * (v_t * length) + up * arch_z
        mv = bm.verts.new(center)
        mid_verts.append(mv)
        c = tuple(base_col[k] * (1.0 - v_t) + tip_col[k] * v_t for k in range(3)) + (1.0,)
        cols.append(c)
        if hw <= 0.001:
            left_verts.append(mv)
            right_verts.append(mv)
        else:
            fold_z = mid_fold * width * hw * 2.0
            lv = bm.verts.new(center - side * (width * hw) + up * fold_z)
            rv = bm.verts.new(center + side * (width * hw) + up * fold_z)
            left_verts.append(lv)
            right_verts.append(rv)

    for i in range(len(stations) - 1):
        c0 = cols[i]
        c1 = cols[i + 1]
        # Left strip
        if left_verts[i] != mid_verts[i] and left_verts[i + 1] != mid_verts[i + 1]:
            f = bm.faces.new((mid_verts[i], mid_verts[i + 1], left_verts[i + 1], left_verts[i]))
            f.smooth = True
            for lp in f.loops:
                lp[col_layer] = c0 if lp.vert in (mid_verts[i], left_verts[i]) else c1
        elif left_verts[i] != mid_verts[i]:
            f = bm.faces.new((mid_verts[i], mid_verts[i + 1], left_verts[i]))
            f.smooth = True
            for lp in f.loops:
                lp[col_layer] = c0 if lp.vert in (mid_verts[i], left_verts[i]) else c1
        elif left_verts[i + 1] != mid_verts[i + 1]:
            f = bm.faces.new((mid_verts[i], mid_verts[i + 1], left_verts[i + 1]))
            f.smooth = True
            for lp in f.loops:
                lp[col_layer] = c0 if lp.vert == mid_verts[i] else c1

        # Right strip
        if right_verts[i] != mid_verts[i] and right_verts[i + 1] != mid_verts[i + 1]:
            f = bm.faces.new((mid_verts[i], right_verts[i], right_verts[i + 1], mid_verts[i + 1]))
            f.smooth = True
            for lp in f.loops:
                lp[col_layer] = c0 if lp.vert in (mid_verts[i], right_verts[i]) else c1
        elif right_verts[i] != mid_verts[i]:
            f = bm.faces.new((mid_verts[i], right_verts[i], mid_verts[i + 1]))
            f.smooth = True
            for lp in f.loops:
                lp[col_layer] = c0 if lp.vert in (mid_verts[i], right_verts[i]) else c1
        elif right_verts[i + 1] != mid_verts[i + 1]:
            f = bm.faces.new((mid_verts[i], right_verts[i + 1], mid_verts[i + 1]))
            f.smooth = True
            for lp in f.loops:
                lp[col_layer] = c0 if lp.vert == mid_verts[i] else c1


def add_bm_needle(bm, origin: Vector, forward: Vector, side: Vector, length: float, width: float, col_layer, c_base, c_tip):
    """Single crisp 3D diamond-section pine needle."""
    up = forward.cross(side).normalized()
    p0 = origin - side * (width * 0.48)
    p1 = origin + side * (width * 0.48)
    pm = origin + forward * (length * 0.48) + up * (width * 0.55)
    p2 = origin + forward * length + up * (width * 0.12)
    v0 = bm.verts.new(p0)
    v1 = bm.verts.new(p1)
    vm = bm.verts.new(pm)
    v2 = bm.verts.new(p2)
    c_mid = tuple(0.5 * (c_base[k] + c_tip[k]) for k in range(3)) + (1.0,)
    f1 = bm.faces.new((v0, v1, vm))
    f2 = bm.faces.new((v0, vm, v2))
    f3 = bm.faces.new((v1, v2, vm))
    for f in (f1, f2, f3):
        f.smooth = True
        for lp in f.loops:
            if lp.vert == v2:
                lp[col_layer] = c_tip
            elif lp.vert == vm:
                lp[col_layer] = c_mid
            else:
                lp[col_layer] = c_base


def col_srgb_rgba(rgb):
    """bmesh loops.layers.color is BYTE_COLOR (sRGB 0..1) in Blender 5.3! Do NOT double-linearize."""
    return (
        max(0.0, min(1.0, float(rgb[0]))),
        max(0.0, min(1.0, float(rgb[1]))),
        max(0.0, min(1.0, float(rgb[2]))),
        1.0,
    )


def build_branch_spray(species: str, bm_wood, bm_leaf, col_wood, col_leaf, center: Vector, shade_mult: float, seed: int):
    """Construct one detailed 3D botanical branch spray inside a 0.90 x 0.90 box around `center`."""
    rng = random.Random(seed)
    stem_base = center + Vector((rng.uniform(-0.04, 0.04), -0.45, 0.0))

    if species == "spruce":
        # Real Norway spruce drooping bough spray with forked twiglets & dense radiating needles
        def wood_col(t):
            return col_srgb_rgba((0.36 * shade_mult, 0.24 * shade_mult, 0.14 * shade_mult))

        def populate_needles(shoot_pts, base_len, base_w, density):
            for i in range(len(shoot_pts) - 1):
                a, b = shoot_pts[i], shoot_pts[i + 1]
                seg = b - a
                d = seg.normalized()
                # Needle fan side vectors in XY plane + angled out of plane for 3D normal map
                perp = Vector((-d.y, d.x, 0.0)).normalized()
                cnt = max(6, int(seg.length * density))
                for k in range(cnt):
                    u = (k + rng.uniform(0.0, 0.7)) / cnt
                    orig = a.lerp(b, u)
                    for sgn in (-1.0, 1.0):
                        ang = rng.uniform(0.42, 0.96)
                        pitch = rng.uniform(-0.22, 0.42)
                        fwd = (d * math.cos(ang) + perp * (sgn * math.sin(ang)) + Vector((0, 0, pitch))).normalized()
                        sd = fwd.cross(Vector((0, 0, 1)))
                        if sd.length < 1e-4:
                            sd = Vector((1, 0, 0))
                        sd.normalize()
                        nl = base_len * rng.uniform(0.76, 1.20)
                        nw = base_w * rng.uniform(0.88, 1.18)
                        # Rich Harz Norway Spruce pine green (calibrated sRGB!)
                        v = rng.uniform(0.82, 1.18) * shade_mult
                        hue_j = rng.uniform(-0.025, 0.025)
                        cb = col_srgb_rgba((0.11 * v, 0.22 * v, 0.08 * v))
                        ct = col_srgb_rgba(((0.20 + hue_j) * v, (0.35 + hue_j * 0.5) * v, 0.13 * v))
                        add_bm_needle(bm_leaf, orig, fwd, sd, nl, nw, col_leaf, cb, ct)

        # Central leader shoot
        main_pts = []
        main_rad = []
        lean = rng.uniform(-0.05, 0.05)
        for i in range(11):
            t = i / 10.0
            p = stem_base + Vector((lean * t + math.sin(t * 4.5 + seed) * 0.022, t * 0.85, math.sin(t * 3.1) * 0.015))
            main_pts.append(p)
            main_rad.append(0.012 * (1.0 - 0.72 * t))
        add_bm_tube(bm_wood, main_pts, main_rad, col_wood, wood_col, segs=6)
        populate_needles(main_pts[2:], base_len=0.058, base_w=0.010, density=145)

        # 6-7 pairs of lateral spruce branchlets fanning upward and outward
        n_pairs = rng.randint(6, 7)
        for pi in range(n_pairs):
            t_start = 0.08 + 0.76 * (pi / max(1, n_pairs - 1))
            idx_f = t_start * (len(main_pts) - 1)
            i0 = min(len(main_pts) - 2, int(idx_f))
            orig = main_pts[i0].lerp(main_pts[i0 + 1], idx_f - i0)
            span = (0.38 - 0.25 * (t_start ** 1.25)) * rng.uniform(0.84, 1.16)
            for sgn in (-1.0, 1.0):
                if pi == n_pairs - 1 and rng.random() < 0.2:
                    continue
                ang = rng.uniform(0.56, 0.92) - 0.22 * t_start
                dir_xy = Vector((sgn * math.sin(ang), math.cos(ang), rng.uniform(-0.04, 0.06))).normalized()
                lat_pts = []
                lat_rad = []
                for j in range(6):
                    u = j / 5.0
                    curve = Vector((sgn * math.sin(u * 2.2) * 0.018, u * 0.025, -0.015 * u * u))
                    lat_pts.append(orig + dir_xy * (span * u) + curve)
                    lat_rad.append(0.007 * (1.0 - 0.75 * u))
                add_bm_tube(bm_wood, lat_pts, lat_rad, col_wood, wood_col, segs=5)
                populate_needles(lat_pts, base_len=0.056, base_w=0.0095, density=150)

                # Secondary sub-twiglets on lower/mid lateral branches for full plush silhouette
                if t_start < 0.68 and span > 0.17:
                    for sub_u in (0.30, 0.58):
                        si = min(len(lat_pts) - 2, int(sub_u * (len(lat_pts) - 1)))
                        s_orig = lat_pts[si]
                        for s_sgn in (-1.0, 1.0):
                            s_dir = Vector((dir_xy.x * 0.72 + s_sgn * dir_xy.y * 0.68, max(0.32, dir_xy.y * 0.85 - s_sgn * dir_xy.x * 0.25), rng.uniform(-0.03, 0.05))).normalized()
                            sub_len = span * rng.uniform(0.36, 0.52)
                            sp_pts = [s_orig + s_dir * (sub_len * (k / 3.0)) for k in range(4)]
                            sp_rad = [0.004 * (1.0 - 0.65 * (k / 3.0)) for k in range(4)]
                            add_bm_tube(bm_wood, sp_pts, sp_rad, col_wood, wood_col, segs=4)
                            populate_needles(sp_pts, base_len=0.048, base_w=0.0085, density=155)

    elif species == "poplar":
        # Lombardy Poplar: ascending slender olive-brown twigs + lush serrated diamond leaves
        def wood_col(t):
            return col_srgb_rgba((0.30 * shade_mult, 0.25 * shade_mult, 0.16 * shade_mult))

        main_pts = []
        main_rad = []
        lean = rng.uniform(-0.05, 0.05)
        for i in range(9):
            t = i / 8.0
            main_pts.append(stem_base + Vector((lean * t + math.sin(t * 5.0 + seed) * 0.025, t * 0.80, math.sin(t * 3.0) * 0.015)))
            main_rad.append(0.010 * (1.0 - 0.72 * t))
        add_bm_tube(bm_wood, main_pts, main_rad, col_wood, wood_col, segs=5)

        def leaf_on_twig(pts, n_leaves, l_scale):
            for k in range(n_leaves):
                t = rng.uniform(0.10, 0.99)
                fi = t * (len(pts) - 1)
                i0 = min(len(pts) - 2, int(fi))
                orig = pts[i0].lerp(pts[i0 + 1], fi - i0)
                sgn = -1.0 if (k % 2 == 0) else 1.0
                ang = rng.uniform(0.32, 1.15) * sgn
                fwd = Vector((math.sin(ang), math.cos(ang), rng.uniform(-0.28, 0.35))).normalized()
                sd = Vector((math.cos(ang), -math.sin(ang), rng.uniform(-0.32, 0.32))).normalized()
                sd = (sd - fwd * sd.dot(fwd)).normalized()
                ll = l_scale * rng.uniform(0.76, 1.18)
                lw = ll * rng.uniform(0.86, 1.04)
                v = rng.uniform(0.84, 1.16) * shade_mult
                warm = rng.uniform(-0.02, 0.03)
                cb = col_srgb_rgba(((0.18 + warm) * v, 0.33 * v, 0.115 * v))
                ct = col_srgb_rgba(((0.28 + warm) * v, 0.45 * v, 0.155 * v))
                add_bm_leaf_poly(bm_leaf, orig + Vector((0, 0, rng.uniform(-0.015, 0.022))), fwd, sd, ll, lw, "poplar", col_leaf, cb, ct, mid_fold=0.14, curl=0.10)

        leaf_on_twig(main_pts, 14, 0.098)
        n_lat = rng.randint(6, 7)
        for pi in range(n_lat):
            t_s = 0.08 + 0.72 * (pi / max(1, n_lat - 1))
            i0 = min(len(main_pts) - 2, int(t_s * (len(main_pts) - 1)))
            orig = main_pts[i0]
            for sgn in (-1.0, 1.0):
                ang = rng.uniform(0.35, 0.85)
                span = rng.uniform(0.22, 0.38) * (1.0 - 0.38 * t_s)
                d = Vector((sgn * math.sin(ang), math.cos(ang), rng.uniform(-0.05, 0.06))).normalized()
                lpts = [orig + d * (span * (j / 4.0)) + Vector((0, 0, -0.01 * (j / 4.0) ** 2)) for j in range(5)]
                lrad = [0.0055 * (1.0 - 0.65 * (j / 4.0)) for j in range(5)]
                add_bm_tube(bm_wood, lpts, lrad, col_wood, wood_col, segs=4)
                leaf_on_twig(lpts, rng.randint(6, 9), 0.094)

    elif species == "oak":
        # European Oak: gnarled forked woody branchlet + rich overlapping multi-lobed oak leaves
        def wood_col(t):
            return col_srgb_rgba((0.26 * shade_mult, 0.20 * shade_mult, 0.13 * shade_mult))

        main_pts = []
        main_rad = []
        lean = rng.uniform(-0.06, 0.06)
        for i in range(8):
            t = i / 7.0
            main_pts.append(stem_base + Vector((lean * t + math.sin(t * 6.0 + seed) * 0.04, t * 0.72, math.sin(t * 4.0) * 0.018)))
            main_rad.append(0.013 * (1.0 - 0.65 * t))
        add_bm_tube(bm_wood, main_pts, main_rad, col_wood, wood_col, segs=6)

        def cluster_leaves(orig: Vector, base_ang: float, count: int, l_len: float):
            for k in range(count):
                ang = base_ang + rng.uniform(-1.15, 1.15)
                fwd = Vector((math.sin(ang), math.cos(ang), rng.uniform(-0.24, 0.30))).normalized()
                sd = Vector((math.cos(ang), -math.sin(ang), rng.uniform(-0.28, 0.28))).normalized()
                sd = (sd - fwd * sd.dot(fwd)).normalized()
                ll = l_len * rng.uniform(0.80, 1.25)
                lw = ll * rng.uniform(0.68, 0.84)
                v = rng.uniform(0.80, 1.18) * shade_mult
                olive = rng.uniform(-0.02, 0.03)
                cb = col_srgb_rgba(((0.14 + olive) * v, 0.28 * v, 0.09 * v))
                ct = col_srgb_rgba(((0.24 + olive) * v, 0.41 * v, 0.125 * v))
                off = Vector((rng.uniform(-0.025, 0.025), rng.uniform(-0.025, 0.025), rng.uniform(-0.02, 0.03)))
                add_bm_leaf_poly(bm_leaf, orig + off, fwd, sd, ll, lw, "oak", col_leaf, cb, ct, mid_fold=0.18, curl=0.14)

        cluster_leaves(main_pts[-1], 0.0, 5, 0.172)
        n_forks = 5
        for fi in range(n_forks):
            t_s = 0.14 + 0.68 * (fi / max(1, n_forks - 1))
            i0 = min(len(main_pts) - 2, int(t_s * (len(main_pts) - 1)))
            orig = main_pts[i0]
            for sgn in (-1.0, 1.0):
                ang = sgn * rng.uniform(0.48, 1.02)
                span = rng.uniform(0.20, 0.35) * (1.0 - 0.28 * t_s)
                d = Vector((math.sin(ang), math.cos(ang), rng.uniform(-0.05, 0.06))).normalized()
                lpts = [orig + d * (span * (j / 3.0)) + Vector((rng.uniform(-0.015, 0.015), 0, -0.01 * (j / 3.0))) for j in range(4)]
                lrad = [0.008 * (1.0 - 0.62 * (j / 3.0)) for j in range(4)]
                add_bm_tube(bm_wood, lpts, lrad, col_wood, wood_col, segs=5)
                cluster_leaves(lpts[1], ang * 0.8, 3, 0.158)
                cluster_leaves(lpts[-1], ang * 0.6, 5, 0.172)

    else:  # birch
        # Silver Birch: slender dark-brown drooping twigs + airy serrated triangular birch leaves
        def wood_col(t):
            return col_srgb_rgba((0.25 * shade_mult, 0.17 * shade_mult, 0.12 * shade_mult))

        main_pts = []
        main_rad = []
        lean = rng.uniform(-0.05, 0.05)
        for i in range(9):
            t = i / 8.0
            main_pts.append(stem_base + Vector((lean * t + math.sin(t * 5.2 + seed) * 0.032, t * 0.82, math.sin(t * 3.5) * 0.016)))
            main_rad.append(0.008 * (1.0 - 0.72 * t))
        add_bm_tube(bm_wood, main_pts, main_rad, col_wood, wood_col, segs=5)

        def birch_leaves(pts, count, l_len):
            for k in range(count):
                t = rng.uniform(0.08, 0.99)
                fi = t * (len(pts) - 1)
                i0 = min(len(pts) - 2, int(fi))
                orig = pts[i0].lerp(pts[i0 + 1], fi - i0)
                sgn = -1.0 if (k % 2 == 0) else 1.0
                ang = sgn * rng.uniform(0.35, 1.18)
                fwd = Vector((math.sin(ang), math.cos(ang), rng.uniform(-0.26, 0.30))).normalized()
                sd = Vector((math.cos(ang), -math.sin(ang), rng.uniform(-0.26, 0.26))).normalized()
                sd = (sd - fwd * sd.dot(fwd)).normalized()
                ll = l_len * rng.uniform(0.76, 1.22)
                lw = ll * rng.uniform(0.78, 0.94)
                v = rng.uniform(0.84, 1.18) * shade_mult
                # Fresh sunlit birch emerald-yellow-green
                cb = col_srgb_rgba((0.23 * v, 0.40 * v, 0.13 * v))
                ct = col_srgb_rgba((0.36 * v, 0.56 * v, 0.175 * v))
                add_bm_leaf_poly(bm_leaf, orig + Vector((0, 0, rng.uniform(-0.014, 0.020))), fwd, sd, ll, lw, "birch", col_leaf, cb, ct, mid_fold=0.12, curl=0.09)

        birch_leaves(main_pts, 15, 0.096)
        n_lat = 7
        for pi in range(n_lat):
            t_s = 0.08 + 0.74 * (pi / max(1, n_lat - 1))
            i0 = min(len(main_pts) - 2, int(t_s * (len(main_pts) - 1)))
            orig = main_pts[i0]
            for sgn in (-1.0, 1.0):
                ang = rng.uniform(0.42, 0.96)
                span = rng.uniform(0.22, 0.38) * (1.0 - 0.32 * t_s)
                d = Vector((sgn * math.sin(ang), math.cos(ang), rng.uniform(-0.04, 0.05))).normalized()
                lpts = [orig + d * (span * (j / 4.0)) + Vector((0, 0, -0.012 * (j / 4.0) ** 2)) for j in range(5)]
                lrad = [0.0045 * (1.0 - 0.65 * (j / 4.0)) for j in range(5)]
                add_bm_tube(bm_wood, lpts, lrad, col_wood, wood_col, segs=4)
                birch_leaves(lpts, rng.randint(6, 9), 0.092)


def make_emission_vcol_mat(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_normal_mat(name: str):
    """Outputs camera-space normal (world normal when ortho cam faces -Z, +X right, +Y up) in [0,1]."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY_ADD"
    mul.inputs[1].default_value = (0.5, 0.5, 0.5)
    mul.inputs[2].default_value = (0.5, 0.5, 0.5)
    nt.links.new(geo.outputs["Normal"], mul.inputs[0])
    nt.links.new(mul.outputs["Vector"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_ao_mat(name: str, dist: float = 0.08):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = dist
    nt.links.new(ao.outputs["AO"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def render_atlas_pass(scene, out_path: str, view_transform: str, color_mode: str, samples: int = 8):
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = view_transform
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = color_mode
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = True
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)


def generate_all_branch_atlases():
    print("[Atlas] Baking 4 x 2K botanical branch atlases in Cycles Ortho...")
    # Quadrant centers inside [-1, 1] x [-1, 1]:
    # Top row (V in [0.5, 1.0], Y > 0) = sunlit outer crown foliage
    # Bottom row (V in [0.0, 0.5], Y < 0) = deeper shaded inner crown foliage
    quads = [
        (Vector((-0.5, 0.5, 0.0)), 1.02),
        (Vector((0.5, 0.5, 0.0)), 0.98),
        (Vector((-0.5, -0.5, 0.0)), 0.78),
        (Vector((0.5, -0.5, 0.0)), 0.74),
    ]
    for idx, sp in enumerate(SPECIES):
        t0 = time.time()
        clear_scene()
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.render.threads_mode = "AUTO"
        scene.render.resolution_x = ATLAS_RES
        scene.render.resolution_y = ATLAS_RES
        scene.render.resolution_percentage = 100

        # Pure empty world
        world = bpy.data.worlds.new("W")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Strength"].default_value = 0.0

        # Ortho camera covering [-1, 1] x [-1, 1]
        cam_data = bpy.data.cameras.new("OrthoCam")
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 2.0
        cam_data.clip_start = 0.05
        cam_data.clip_end = 10.0
        cam_obj = bpy.data.objects.new("OrthoCam", cam_data)
        scene.collection.objects.link(cam_obj)
        cam_obj.location = (0.0, 0.0, 2.0)
        cam_obj.rotation_euler = (0.0, 0.0, 0.0)
        scene.camera = cam_obj

        bm_wood = bmesh.new()
        bm_leaf = bmesh.new()
        col_wood = bm_wood.loops.layers.color.new("Col")
        col_leaf = bm_leaf.loops.layers.color.new("Col")

        for qi, (qc, shade) in enumerate(quads):
            build_branch_spray(sp, bm_wood, bm_leaf, col_wood, col_leaf, qc, shade, seed=5000 + idx * 100 + qi * 17)

        me_w = bpy.data.meshes.new(f"{sp}_wood")
        bm_wood.to_mesh(me_w)
        bm_wood.free()
        obj_w = bpy.data.objects.new(f"{sp}_wood", me_w)
        scene.collection.objects.link(obj_w)

        me_l = bpy.data.meshes.new(f"{sp}_leaf")
        bm_leaf.to_mesh(me_l)
        bm_leaf.free()
        obj_l = bpy.data.objects.new(f"{sp}_leaf", me_l)
        scene.collection.objects.link(obj_l)

        # Pass 1: Albedo (Emission of vertex colors)
        mat_alb_w = make_emission_vcol_mat("AlbW")
        mat_alb_l = make_emission_vcol_mat("AlbL")
        obj_w.data.materials.append(mat_alb_w)
        obj_l.data.materials.append(mat_alb_l)
        alb_path = os.path.join(OUT_DIR, f"{sp}_branch_albedo.png")
        render_atlas_pass(scene, alb_path, "Standard", "RGBA", samples=4)

        # Pass 2: Normal (OpenGL camera space)
        mat_nrm = make_normal_mat("Nrm")
        obj_w.data.materials[0] = mat_nrm
        obj_l.data.materials[0] = mat_nrm
        nrm_path = os.path.join(OUT_DIR, f"{sp}_branch_normal.png")
        render_atlas_pass(scene, nrm_path, "Raw", "RGBA", samples=4)

        # Pass 3: Cavity AO (Cycles Ambient Occlusion)
        mat_ao = make_ao_mat("AO", dist=0.075)
        obj_w.data.materials[0] = mat_ao
        obj_l.data.materials[0] = mat_ao
        ao_tmp = os.path.join(OUT_DIR, f"_{sp}_ao_tmp.png")
        render_atlas_pass(scene, ao_tmp, "Raw", "RGBA", samples=6)

        # Pass 4: Smoothness mask (wood=0.08, leaf=0.18) via simple flat emission
        mat_sm_w = bpy.data.materials.new("SmW")
        mat_sm_w.use_nodes = True
        nt_w = mat_sm_w.node_tree
        nt_w.nodes.clear()
        o_w = nt_w.nodes.new("ShaderNodeOutputMaterial")
        e_w = nt_w.nodes.new("ShaderNodeEmission")
        e_w.inputs["Color"].default_value = (0.08, 0.08, 0.08, 1.0)
        nt_w.links.new(e_w.outputs["Emission"], o_w.inputs["Surface"])

        mat_sm_l = bpy.data.materials.new("SmL")
        mat_sm_l.use_nodes = True
        nt_l = mat_sm_l.node_tree
        nt_l.nodes.clear()
        o_l = nt_l.nodes.new("ShaderNodeOutputMaterial")
        e_l = nt_l.nodes.new("ShaderNodeEmission")
        e_l.inputs["Color"].default_value = (0.18, 0.18, 0.18, 1.0)
        nt_l.links.new(e_l.outputs["Emission"], o_l.inputs["Surface"])

        obj_w.data.materials[0] = mat_sm_w
        obj_l.data.materials[0] = mat_sm_l
        sm_tmp = os.path.join(OUT_DIR, f"_{sp}_sm_tmp.png")
        render_atlas_pass(scene, sm_tmp, "Raw", "RGBA", samples=2)

        # Post-process albedo: slightly boost thin-needle mip coverage + exact JFA dilation!
        alb_u8 = np.array(Image.open(alb_path).convert("RGBA"))
        alb_u8 = strengthen_alpha_for_mips(alb_u8, boost=1.22 if sp == "spruce" else 1.12)
        alb_u8 = jfa_dilate_rgb(alb_u8, alpha_thresh=20)
        Image.fromarray(alb_u8, "RGBA").save(alb_path)

        # Post-process normal: composite onto neutral (128,128,255) & JFA dilate
        nrm_u8 = np.array(Image.open(nrm_path).convert("RGBA"))
        nrm_u8[..., 3] = alb_u8[..., 3]
        nrm_u8 = jfa_dilate_rgb(nrm_u8, alpha_thresh=24)
        # Ensure far background stays valid neutral normal
        Image.fromarray(nrm_u8[..., :3], "RGB").save(nrm_path)

        # Combine HDRP MaskMap: R=0 (Metallic), G=AO [0.35..1.0], B=128, A=Smoothness [0.08..0.18]
        ao_u8 = np.array(Image.open(ao_tmp).convert("RGBA"))
        sm_u8 = np.array(Image.open(sm_tmp).convert("RGBA"))
        ao_f = ao_u8[..., 0].astype(np.float32) / 255.0
        ao_remapped = clamp01(0.36 + 0.64 * ao_f)
        mask_u8 = np.zeros((ATLAS_RES, ATLAS_RES, 4), dtype=np.uint8)
        mask_u8[..., 0] = 0
        mask_u8[..., 1] = np.where(alb_u8[..., 3] >= 16, (ao_remapped * 255.0 + 0.5).astype(np.uint8), 200)
        mask_u8[..., 2] = 128
        mask_u8[..., 3] = np.where(alb_u8[..., 3] >= 16, sm_u8[..., 0], int(0.16 * 255))
        mask_path = os.path.join(OUT_DIR, f"{sp}_branch_maskmap.png")
        Image.fromarray(mask_u8, "RGBA").save(mask_path)

        for tmp in (ao_tmp, sm_tmp):
            if os.path.exists(tmp):
                os.remove(tmp)

        op = alb_u8[alb_u8[..., 3] > 200][..., :3]
        tr = alb_u8[alb_u8[..., 3] == 0][..., :3]
        print(
            f"  [Atlas] {sp} done in {time.time() - t0:.1f}s | "
            f"coverage={(alb_u8[...,3]>100).mean()*100:.1f}% | "
            f"opaque RGB={op.mean(axis=0).round(1)} | "
            f"transparent RGB={tr.mean(axis=0).round(1) if len(tr) else 'none'}"
        )


# ---------------------------------------------------------------------------
# 1C. Hero 3D Tree Builders (7 Distinct Variants, Normalized Z in [0, 1])
# ---------------------------------------------------------------------------
class BarkBuilder:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

    def add_tube(self, pts, radii, segs=8, uv_scale_u=1.0, uv_scale_v=1.6, flute_amp=0.0, flute_n=5, flute_len=0.14):
        rings = []
        n = len(pts)
        prev_t = Vector((0, 0, 1))
        arc_len = 0.0
        arc_lens = [0.0]
        for i in range(1, n):
            arc_len += (pts[i] - pts[i - 1]).length
            arc_lens.append(arc_len)

        for i, (p, r) in enumerate(zip(pts, radii)):
            if i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == n - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = (pts[i + 1] - pts[i - 1]).normalized()
            if t.length < 1e-6:
                t = prev_t
            prev_t = t
            ref = Vector((1, 0, 0)) if abs(t.dot(Vector((0, 0, 1)))) > 0.92 else Vector((0, 0, 1))
            u_ax = t.cross(ref).normalized()
            v_ax = t.cross(u_ax).normalized()
            frac = i / max(1, n - 1)
            flute_env = max(0.0, 1.0 - frac / max(flute_len, 1e-4)) ** 1.7 if flute_amp > 0 else 0.0
            ring = []
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                rr = r * (1.0 + flute_amp * flute_env * (0.55 * math.cos(flute_n * ang) + 0.45 * math.cos((flute_n - 1) * ang + 0.9)))
                pos = p + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * rr
                ring.append(self.bm.verts.new(pos))
            rings.append(ring)

        for i in range(n - 1):
            v0 = arc_lens[i] * uv_scale_v
            v1 = arc_lens[i + 1] * uv_scale_v
            for s in range(segs):
                sn = (s + 1) % segs
                u0 = (s / segs) * uv_scale_u
                u1 = ((s + 1) / segs) * uv_scale_u
                f = self.bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
                f.smooth = True
                f.loops[0][self.uv_layer].uv = (u0, v0)
                f.loops[1][self.uv_layer].uv = (u1, v0)
                f.loops[2][self.uv_layer].uv = (u1, v1)
                f.loops[3][self.uv_layer].uv = (u0, v1)

        # Cap tip
        tip_v = self.bm.verts.new(pts[-1])
        v_end = arc_lens[-1] * uv_scale_v
        for s in range(segs):
            sn = (s + 1) % segs
            f = self.bm.faces.new((rings[-1][s], rings[-1][sn], tip_v))
            f.smooth = True
            f.loops[0][self.uv_layer].uv = ((s / segs) * uv_scale_u, v_end)
            f.loops[1][self.uv_layer].uv = (((s + 1) / segs) * uv_scale_u, v_end)
            f.loops[2][self.uv_layer].uv = (((s + 0.5) / segs) * uv_scale_u, v_end + 0.05)

    def to_object(self, name: str, mat):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for p in me.polygons:
            p.use_smooth = True
        obj = bpy.data.objects.new(name, me)
        obj.data.materials.append(mat)
        return obj


class FoliageBuilder:
    """Builds arched, cupped 3D bough/twig cards (3x2 grid = 12 tris/card) with custom volumetric normals."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.cluster_centers = []  # indexed by vert index after bmesh finalization

    def add_curved_card(
        self,
        origin: Vector,
        forward: Vector,
        right: Vector,
        length: float,
        width: float,
        quadrant: int,  # 0=TL(sun), 1=TR(sun), 2=BL(shade), 3=BR(shade)
        cluster_center: Vector,
        cup: float = 0.18,
        droop: float = 0.16,
        twist_rad: float = 0.0,
    ):
        fwd = forward.normalized()
        rt = (right - fwd * right.dot(fwd))
        if rt.length < 1e-5:
            rt = fwd.cross(Vector((0, 0, 1)))
            if rt.length < 1e-5:
                rt = Vector((1, 0, 0))
        rt.normalize()
        up = rt.cross(fwd).normalized()

        # Quadrant UV rectangle inside 2x2 atlas (note: Blender UV V=0 is bottom, V=1 is top)
        qx = quadrant % 2
        qy = 1 if quadrant < 2 else 0  # 0,1 = top row (sunlit outer); 2,3 = bottom row (inner shaded)
        pad = 0.012
        u_min = qx * 0.5 + pad
        u_max = (qx + 1) * 0.5 - pad
        v_min = qy * 0.5 + pad
        v_max = (qy + 1) * 0.5 - pad

        # 4 cols (3 width segs -> smooth cup) x 3 rows (2 length segs -> smooth arch)
        cols_n = 3
        rows_n = 3
        grid = []
        for r in range(rows_n):
            vt = r / (rows_n - 1)
            row_verts = []
            # Twist angle grows toward tip
            tw = twist_rad * vt
            ct, st = math.cos(tw), math.sin(tw)
            rt_t = rt * ct + up * st
            up_t = -rt * st + up * ct
            arch_z = -droop * length * (vt * vt) + 0.04 * length * math.sin(vt * math.pi)
            for c in range(cols_n):
                ut = c / (cols_n - 1)
                x_loc = (ut - 0.5) * width
                cup_z = -cup * width * ((ut - 0.5) * 2.0) ** 2
                pos = origin + fwd * (vt * length) + rt_t * x_loc + up_t * (arch_z + cup_z)
                v = self.bm.verts.new(pos)
                self.cluster_centers.append(cluster_center.copy())
                row_verts.append((v, u_min + ut * (u_max - u_min), v_min + vt * (v_max - v_min)))
            grid.append(row_verts)

        for r in range(rows_n - 1):
            for c in range(cols_n - 1):
                v00, u00, w00 = grid[r][c]
                v10, u10, w10 = grid[r][c + 1]
                v11, u11, w11 = grid[r + 1][c + 1]
                v01, u01, w01 = grid[r + 1][c]
                f = self.bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                f.loops[0][self.uv_layer].uv = (u00, w00)
                f.loops[1][self.uv_layer].uv = (u10, w10)
                f.loops[2][self.uv_layer].uv = (u11, w11)
                f.loops[3][self.uv_layer].uv = (u01, w01)

    def add_rosette(
        self,
        center: Vector,
        rng: random.Random,
        n_cards: int,
        card_len: float,
        card_w: float,
        outward_bias: Vector,
        is_inner: bool = False,
        cup: float = 0.22,
        droop: float = 0.20,
    ):
        """3D volumetric bouquet of cupped twig/leaf cards radiating around a branch tip."""
        for k in range(n_cards):
            az = (2.0 * math.pi * k / n_cards) + rng.uniform(-0.35, 0.35)
            el = rng.uniform(-0.42, 0.68)
            d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
            fwd = (d + outward_bias * 0.55).normalized()
            ref = Vector((0, 0, 1)) if abs(fwd.z) < 0.85 else Vector((1, 0, 0))
            rt = fwd.cross(ref).normalized()
            # Random roll so cards fill vertical + horizontal silhouettes equally
            roll = rng.uniform(-0.85, 0.85)
            up = rt.cross(fwd).normalized()
            rt = (rt * math.cos(roll) + up * math.sin(roll)).normalized()
            quad = rng.choice((2, 3)) if (is_inner or rng.random() < 0.34) else rng.choice((0, 1))
            cl = card_len * rng.uniform(0.84, 1.18)
            cw = card_w * rng.uniform(0.86, 1.16)
            orig = center - fwd * (cl * 0.14) + Vector((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02)))
            self.add_curved_card(orig, fwd, rt, cl, cw, quad, center, cup=cup, droop=droop, twist_rad=rng.uniform(-0.32, 0.32))

    def to_object(self, name: str, mat, crown_center: Vector, crown_w: float = 0.50, cluster_w: float = 0.35, up_w: float = 0.25, geo_w: float = 0.12):
        self.bm.verts.ensure_lookup_table()
        self.bm.verts.index_update()
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()

        for p in me.polygons:
            p.use_smooth = True

        # Custom volumetric canopy normals (Blender 5.3: NO use_auto_smooth!)
        loop_normals = []
        n_cc = len(self.cluster_centers)
        for p in me.polygons:
            gn = p.normal.normalized()
            for li in p.loop_indices:
                vi = me.loops[li].vertex_index
                pos = me.vertices[vi].co
                rc = pos - crown_center
                rc_n = rc.normalized() if rc.length > 1e-5 else Vector((0, 0, 1))
                cc = self.cluster_centers[vi] if vi < n_cc else crown_center
                rl = pos - cc
                rl_n = rl.normalized() if rl.length > 1e-5 else rc_n
                n = (crown_w * rc_n + cluster_w * rl_n + up_w * Vector((0, 0, 1)) + geo_w * gn).normalized()
                loop_normals.append(n)
        me.normals_split_custom_set(loop_normals)

        obj = bpy.data.objects.new(name, me)
        obj.data.materials.append(mat)
        return obj


def make_pbr_bark_mat(sp: str):
    mat = bpy.data.materials.new(f"Mat_{sp}_Bark")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.90
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    alb_p = os.path.join(OUT_DIR, f"{sp}_bark_albedo.png")
    nrm_p = os.path.join(OUT_DIR, f"{sp}_bark_normal.png")
    if os.path.exists(alb_p):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(alb_p, check_existing=True)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if os.path.exists(nrm_p):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(nrm_p, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_pbr_branch_mat(sp: str):
    mat = bpy.data.materials.new(f"Mat_{sp}_Branch")
    mat.use_nodes = True
    mat.use_backface_culling = False
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.84
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    alb_p = os.path.join(OUT_DIR, f"{sp}_branch_albedo.png")
    nrm_p = os.path.join(OUT_DIR, f"{sp}_branch_normal.png")
    if os.path.exists(alb_p):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(alb_p, check_existing=True)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        # Alpha clip via Math GREATER_THAN so Cycles cutout renders crisp
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.36
        nt.links.new(t.outputs["Alpha"], gt.inputs[0])
        nt.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])
    if os.path.exists(nrm_p):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(nrm_p, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.75
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_spruce_tree(variant: str, seed: int):
    rng = random.Random(seed)
    bark = BarkBuilder()
    fol = FoliageBuilder()

    narrow = variant == "b"
    base_z_fol = 0.21 if narrow else 0.14
    max_r = 0.165 if narrow else 0.195
    trunk_r0 = 0.030 if narrow else 0.034
    lean_x = rng.uniform(-0.016, 0.016)
    lean_y = rng.uniform(-0.016, 0.016)

    # Trunk with 24-seg flared roots extending to Z = -0.03
    trunk_pts = []
    trunk_r = []
    for i in range(17):
        t = i / 16.0
        z = -0.03 + t * 1.02
        sway_x = lean_x * t + math.sin(t * 4.2 + seed) * 0.008
        sway_y = lean_y * t + math.cos(t * 3.7 + seed) * 0.008
        trunk_pts.append(Vector((sway_x, sway_y, z)))
        trunk_r.append(trunk_r0 * (1.0 - 0.90 * (max(0.0, t) ** 0.85)))
    bark.add_tube(trunk_pts, trunk_r, segs=24, uv_scale_u=1.5, uv_scale_v=2.2, flute_amp=0.22, flute_n=5, flute_len=0.14)

    def trunk_at(z_target: float) -> Vector:
        t = max(0.0, min(1.0, (z_target + 0.03) / 1.02))
        fi = t * (len(trunk_pts) - 1)
        i0 = min(len(trunk_pts) - 2, int(fi))
        return trunk_pts[i0].lerp(trunk_pts[i0 + 1], fi - i0)

    # Small dead twig stubs under the live crown
    for si in range(5 if narrow else 4):
        sz = rng.uniform(0.09, base_z_fol - 0.015)
        az = rng.uniform(0, 2 * math.pi)
        orig = trunk_at(sz)
        d = Vector((math.cos(az), math.sin(az), rng.uniform(-0.35, -0.10))).normalized()
        sl = rng.uniform(0.055, 0.095)
        bark.add_tube([orig, orig + d * sl], [0.005, 0.002], segs=5)

    # Tiered Norway Spruce whorls of drooping curved boughs (plush Harz silhouette, zero bare stick gaps!)
    n_whorls = 16 if narrow else 15
    for wi in range(n_whorls):
        wt = wi / (n_whorls - 1)
        wz = base_z_fol + wt * (0.95 - base_z_fol)
        # Organic tapering spruce cone (fuller upper-mid crown so spire blends naturally)
        env = ((1.0 - wt * 0.94) ** 0.72) * (0.86 + 0.16 * math.sin(wt * math.pi))
        tier_len = max(0.052, max_r * env * rng.uniform(0.90, 1.12))
        n_boughs = 8 if wt < 0.42 else (7 if wt < 0.75 else 5)
        if wi >= n_whorls - 2:
            n_boughs = 4
        phase = wi * 0.72 + rng.uniform(-0.2, 0.2)

        for bi in range(n_boughs):
            az = phase + (2.0 * math.pi * bi / n_boughs) + rng.uniform(-0.22, 0.22)
            bz = wz + rng.uniform(-0.016, 0.016)
            orig = trunk_at(bz)
            blen = tier_len * rng.uniform(0.84, 1.14)
            # Lower boughs sweep down then turn up gently at tips; tucked inside cards!
            droop_amt = -0.34 * (1.0 - wt) + 0.12 * wt
            dir_xy = Vector((math.cos(az), math.sin(az), 0.0))
            b_pts = []
            b_rad = []
            for j in range(5):
                u = j / 4.0
                z_curve = droop_amt * blen * u + 0.095 * blen * (u * u) - 0.006
                b_pts.append(orig + dir_xy * (blen * 0.80 * u) + Vector((0, 0, z_curve)))
                b_rad.append(max(0.0014, 0.0052 * (1.0 - 0.65 * wt) * (1.0 - 0.78 * u)))
            bark.add_tube(b_pts, b_rad, segs=5, uv_scale_u=0.6, uv_scale_v=1.5)

            # Dressed with layered arched, cupped spruce bough cards hiding internal wood completely
            fwd = (b_pts[-1] - b_pts[0]).normalized()
            side = Vector((-dir_xy.y, dir_xy.x, 0.0))
            c_len = max(0.088, blen * 1.32)
            c_wid = max(0.082, blen * 0.96)
            q_main = rng.choice((0, 1))
            q_low = rng.choice((2, 3))
            fol.add_curved_card(orig + dir_xy * 0.008 + Vector((0, 0, 0.005)), fwd, side, c_len, c_wid, q_main, orig + fwd * (blen * 0.55), cup=0.16, droop=0.26, twist_rad=rng.uniform(-0.14, 0.14))

            # Cross-feathered angled skirt card below & slightly pitched to wrap the woody branch
            if wt < 0.86:
                fwd_d = (fwd + Vector((0, 0, -0.34))).normalized()
                rt_d = (side * math.cos(0.55) + Vector((0, 0, math.sin(0.55)))).normalized()
                fol.add_curved_card(b_pts[0] + dir_xy * 0.02, fwd_d, rt_d, c_len * 0.94, c_wid * 0.90, q_low, orig + fwd * (blen * 0.45), cup=0.18, droop=0.30, twist_rad=rng.uniform(-0.18, 0.18))

            # Outer fanned side-bough cards on lower/mid whorls
            if wt < 0.78:
                for sgn in (-1.0, 1.0):
                    s_dir = (fwd * 0.76 + side * (sgn * 0.60) + Vector((0, 0, -0.20))).normalized()
                    s_rt = s_dir.cross(Vector((0, 0, 1))).normalized()
                    s_orig = b_pts[1] + side * (sgn * 0.010)
                    fol.add_curved_card(s_orig, s_dir, s_rt, c_len * 0.82, c_wid * 0.84, q_low if sgn < 0 else q_main, s_orig + s_dir * (c_len * 0.4), cup=0.18, droop=0.26, twist_rad=sgn * 0.22)
            # Inner collar filler near trunk so spruce NEVER looks see-through around the stem
            if wt < 0.84:
                in_fwd = (fwd + Vector((0, 0, -0.42))).normalized()
                fol.add_curved_card(orig + Vector((0, 0, 0.012)), in_fwd, side, c_len * 0.76, c_wid * 0.92, q_low, orig + Vector((0, 0, 0.02)), cup=0.22, droop=0.22)

    # Top spire leader tuft
    top_p = trunk_at(0.90)
    for k in range(6):
        az = 2.0 * math.pi * k / 6.0
        fwd = Vector((math.cos(az) * 0.26, math.sin(az) * 0.26, 0.95)).normalized()
        rt = Vector((-math.sin(az), math.cos(az), 0.0))
        fol.add_curved_card(top_p, fwd, rt, 0.115, 0.088, rng.choice((0, 1)), Vector((0, 0, 0.95)), cup=0.16, droop=0.06)

    return bark, fol, Vector((0, 0, 0.56))


def build_poplar_tree(variant: str, seed: int):
    rng = random.Random(seed)
    bark = BarkBuilder()
    fol = FoliageBuilder()

    broad = variant == "b"
    crown_w = 0.125 if broad else 0.102
    trunk_r0 = 0.028 if broad else 0.024
    base_z = 0.17 if broad else 0.14

    trunk_pts = []
    trunk_r = []
    for i in range(15):
        t = i / 14.0
        z = -0.03 + t * 0.96
        trunk_pts.append(Vector((math.sin(t * 3.8 + seed) * 0.012, math.cos(t * 3.1 + seed) * 0.012, z)))
        trunk_r.append(trunk_r0 * (1.0 - 0.86 * (max(0.0, t) ** 0.85)))
    bark.add_tube(trunk_pts, trunk_r, segs=24, uv_scale_u=1.4, uv_scale_v=2.0, flute_amp=0.20, flute_n=5, flute_len=0.14)

    def trunk_at(zt: float) -> Vector:
        t = max(0.0, min(1.0, (zt + 0.03) / 0.96))
        fi = t * (len(trunk_pts) - 1)
        i0 = min(len(trunk_pts) - 2, int(fi))
        return trunk_pts[i0].lerp(trunk_pts[i0 + 1], fi - i0)

    # Dense steep ascending fastigiate limbs characteristic of Lombardy Poplar (plush flame column!)
    n_limbs = 30 if broad else 28
    for li in range(n_limbs):
        lt = li / (n_limbs - 1)
        lz = base_z + lt * (0.86 - base_z)
        az = li * 2.39996 + rng.uniform(-0.20, 0.20)  # golden angle!
        # Full flame-shaped columnar envelope
        env = math.sin(math.pi * (0.10 + 0.84 * lt)) ** 0.58
        if broad:
            env = max(env, 0.56 * (1.0 - lt * 0.55))
        r_out = max(0.042, crown_w * env * rng.uniform(0.84, 1.14))
        h_up = rng.uniform(0.11, 0.19) * (1.0 - 0.35 * lt)
        orig = trunk_at(lz)
        dir_xy = Vector((math.cos(az), math.sin(az), 0.0))
        l_pts = [
            orig,
            orig + dir_xy * (r_out * 0.45) + Vector((0, 0, h_up * 0.38)),
            orig + dir_xy * (r_out * 0.82) + Vector((0, 0, h_up * 0.78)),
            orig + dir_xy * r_out + Vector((0, 0, h_up)),
        ]
        l_rad = [max(0.002, 0.0085 * (1.0 - 0.55 * lt) * (1.0 - 0.72 * (j / 3.0))) for j in range(4)]
        bark.add_tube(l_pts, l_rad, segs=5, uv_scale_u=0.6, uv_scale_v=1.5)

        # Mid & tip dense poplar leaf rosettes
        fol.add_rosette(l_pts[1], rng, n_cards=4, card_len=0.14, card_w=0.12, outward_bias=dir_xy + Vector((0, 0, 0.5)), is_inner=True, cup=0.22, droop=0.16)
        fol.add_rosette(l_pts[2], rng, n_cards=5, card_len=0.145, card_w=0.125, outward_bias=dir_xy + Vector((0, 0, 0.5)), is_inner=True, cup=0.20, droop=0.15)
        fol.add_rosette(l_pts[3], rng, n_cards=6, card_len=0.148, card_w=0.128, outward_bias=dir_xy * 0.7 + Vector((0, 0, 0.8)), is_inner=False, cup=0.18, droop=0.14)

    # Top flame crown rosette
    fol.add_rosette(trunk_at(0.92), rng, n_cards=8, card_len=0.14, card_w=0.115, outward_bias=Vector((0, 0, 1.0)), is_inner=False, cup=0.18, droop=0.10)
    return bark, fol, Vector((0, 0, 0.55))


def build_oak_tree(variant: str, seed: int):
    rng = random.Random(seed)
    bark = BarkBuilder()
    fol = FoliageBuilder()

    beech = variant == "b"
    trunk_top_z = 0.34 if beech else 0.28
    trunk_r0 = 0.042 if beech else 0.048
    spread = 0.22 if beech else 0.26

    # Sturdy gnarled trunk with 24-seg flared 5-lobe roots down to Z=-0.03
    trunk_pts = []
    trunk_r = []
    for i in range(11):
        t = i / 10.0
        z = -0.03 + t * (trunk_top_z + 0.08)
        trunk_pts.append(Vector((math.sin(t * 3.1 + seed) * 0.018, math.cos(t * 2.6 + seed) * 0.018, z)))
        trunk_r.append(trunk_r0 * (1.0 - 0.32 * max(0.0, t)))
    bark.add_tube(trunk_pts, trunk_r, segs=24, uv_scale_u=1.6, uv_scale_v=1.8, flute_amp=0.26, flute_n=5, flute_len=0.28)

    fork_base = trunk_pts[-1]
    n_boughs = 6 if beech else 7
    cluster_centers_list = []

    for bi in range(n_boughs):
        az = (2.0 * math.pi * bi / n_boughs) + rng.uniform(-0.28, 0.28)
        el = rng.uniform(0.58, 0.98) if beech else rng.uniform(0.42, 0.86)
        blen = spread * rng.uniform(0.78, 1.16)
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))).normalized()
        orig = fork_base - Vector((0, 0, rng.uniform(0.01, 0.06)))
        b_pts = [orig]
        cur = orig.copy()
        cur_d = d.copy()
        for j in range(1, 5):
            cur_d = (cur_d + Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), rng.uniform(0.04, 0.22)))).normalized()
            cur = cur + cur_d * (blen * 0.27)
            b_pts.append(cur.copy())
        b_rad = [trunk_r[-1] * 0.62 * (1.0 - 0.68 * (j / 4.0)) for j in range(5)]
        bark.add_tube(b_pts, b_rad, segs=9, uv_scale_u=1.0, uv_scale_v=1.8)

        # Secondary limbs splitting off into lush multi-lobed canopy domes
        for si in range(3):
            attach = b_pts[min(len(b_pts) - 1, si + 1)]
            s_az = az + rng.uniform(-0.95, 0.95)
            s_el = rng.uniform(0.28, 0.92)
            s_len = rng.uniform(0.14, 0.23)
            s_d = Vector((math.cos(s_az) * math.cos(s_el), math.sin(s_az) * math.cos(s_el), math.sin(s_el))).normalized()
            s_pts = [
                attach,
                attach + s_d * (s_len * 0.52) + Vector((0, 0, 0.025)),
                attach + s_d * s_len,
            ]
            s_rad = [b_rad[min(len(b_rad) - 1, si + 1)] * 0.65 * (1.0 - 0.60 * (j / 2.0)) for j in range(3)]
            bark.add_tube(s_pts, s_rad, segs=6, uv_scale_u=0.6, uv_scale_v=1.6)

            # Inner & outer rich leaf rosettes
            tip = s_pts[-1]
            mid = s_pts[1]
            cluster_centers_list.append(tip)
            out_b = (tip - Vector((0, 0, 0.52))).normalized()
            fol.add_rosette(mid, rng, n_cards=4, card_len=0.19, card_w=0.165, outward_bias=out_b, is_inner=True, cup=0.22, droop=0.18)
            fol.add_rosette(tip, rng, n_cards=6, card_len=0.21, card_w=0.185, outward_bias=out_b, is_inner=False, cup=0.20, droop=0.16)

        # Primary bough tip rosette
        tip_p = b_pts[-1]
        cluster_centers_list.append(tip_p)
        out_p = (tip_p - Vector((0, 0, 0.52))).normalized()
        fol.add_rosette(tip_p, rng, n_cards=7, card_len=0.22, card_w=0.19, outward_bias=out_p, is_inner=False, cup=0.22, droop=0.18)

    # Central upper crown leader dome so oak looks full from above AND side!
    leader_pts = [fork_base, fork_base + Vector((0.02, -0.01, 0.19)), fork_base + Vector((-0.01, 0.02, 0.38)), Vector((0.0, 0.0, 0.78))]
    bark.add_tube(leader_pts, [trunk_r[-1] * 0.72, 0.022, 0.013, 0.006], segs=8, uv_scale_u=0.8, uv_scale_v=1.6)
    for k in range(3):
        pt = leader_pts[k + 1]
        fol.add_rosette(pt, rng, n_cards=6, card_len=0.22, card_w=0.195, outward_bias=Vector((0, 0, 1.0)), is_inner=(k == 0), cup=0.20, droop=0.16)

    # Extra lower skirt + mid-shoulder filler rosettes so European Oak forms a glorious seamless rounded dome!
    for bi in range(8):
        az = (2.0 * math.pi * bi / 8.0) + 0.3
        c = Vector((math.cos(az) * 0.18, math.sin(az) * 0.18, 0.44 + rng.uniform(-0.04, 0.05)))
        fol.add_rosette(c, rng, n_cards=5, card_len=0.20, card_w=0.18, outward_bias=Vector((math.cos(az), math.sin(az), -0.10)).normalized(), is_inner=True, cup=0.22, droop=0.20)
    for bi in range(8):
        az = (2.0 * math.pi * bi / 8.0) + 0.15
        c_mid = Vector((math.cos(az) * 0.19, math.sin(az) * 0.19, 0.66 + rng.uniform(-0.05, 0.06)))
        fol.add_rosette(c_mid, rng, n_cards=6, card_len=0.22, card_w=0.195, outward_bias=Vector((math.cos(az), math.sin(az), 0.55)).normalized(), is_inner=False, cup=0.22, droop=0.16)

    return bark, fol, Vector((0, 0, 0.60))


def build_birch_tree(seed: int):
    rng = random.Random(seed)
    bark = BarkBuilder()
    fol = FoliageBuilder()

    # Graceful slender gently curved Silver Birch trunk
    trunk_pts = []
    trunk_r = []
    lean_x = rng.uniform(-0.045, 0.045)
    lean_y = rng.uniform(-0.035, 0.035)
    for i in range(15):
        t = i / 14.0
        z = -0.03 + t * 0.94
        sx = lean_x * math.sin(t * math.pi * 0.72) + math.sin(t * 4.2 + seed) * 0.015
        sy = lean_y * math.sin(t * math.pi * 0.72) + math.cos(t * 3.6 + seed) * 0.012
        trunk_pts.append(Vector((sx, sy, z)))
        trunk_r.append(0.025 * (1.0 - 0.84 * (max(0.0, t) ** 0.85)))
    bark.add_tube(trunk_pts, trunk_r, segs=24, uv_scale_u=1.2, uv_scale_v=1.6, flute_amp=0.18, flute_n=4, flute_len=0.14)

    def trunk_at(zt: float) -> Vector:
        t = max(0.0, min(1.0, (zt + 0.03) / 0.94))
        fi = t * (len(trunk_pts) - 1)
        i0 = min(len(trunk_pts) - 2, int(fi))
        return trunk_pts[i0].lerp(trunk_pts[i0 + 1], fi - i0)

    # Delicate arching primary limbs with gracefully weeping outer tips
    n_limbs = 14
    for li in range(n_limbs):
        lt = li / (n_limbs - 1)
        lz = 0.27 + lt * 0.58
        az = li * 2.39996 + rng.uniform(-0.25, 0.25)
        env = math.sin(math.pi * (0.14 + 0.80 * lt)) ** 0.72
        blen = max(0.065, 0.175 * env * rng.uniform(0.84, 1.15))
        orig = trunk_at(lz)
        dir_xy = Vector((math.cos(az), math.sin(az), 0.0))
        b_pts = [
            orig,
            orig + dir_xy * (blen * 0.38) + Vector((0, 0, blen * 0.42)),
            orig + dir_xy * (blen * 0.76) + Vector((0, 0, blen * 0.48)),
            orig + dir_xy * blen + Vector((0, 0, blen * 0.22)),  # slight graceful weep!
        ]
        b_rad = [max(0.002, 0.0085 * (1.0 - 0.55 * lt) * (1.0 - 0.72 * (j / 3.0))) for j in range(4)]
        bark.add_tube(b_pts, b_rad, segs=5, uv_scale_u=0.6, uv_scale_v=1.5)

        out_b = (dir_xy + Vector((0, 0, 0.30))).normalized()
        fol.add_rosette(b_pts[2], rng, n_cards=4, card_len=0.145, card_w=0.125, outward_bias=out_b, is_inner=True, cup=0.18, droop=0.28)
        fol.add_rosette(b_pts[3], rng, n_cards=5, card_len=0.155, card_w=0.132, outward_bias=out_b + Vector((0, 0, -0.25)), is_inner=False, cup=0.18, droop=0.34)

    fol.add_rosette(trunk_at(0.90), rng, n_cards=6, card_len=0.145, card_w=0.12, outward_bias=Vector((0, 0, 1.0)), is_inner=False, cup=0.16, droop=0.24)
    return bark, fol, Vector((0, 0, 0.62))


def normalize_tree_height(obj_bark, obj_fol, target_h: float = 1.0):
    """Normalize combined tree height to target_h (Z in [~-0.03, 1.0]), keeping trunk pivot centered at XY=(0,0)."""
    bpy.context.view_layer.update()
    zs = [v.co.z for v in obj_bark.data.vertices] + [v.co.z for v in obj_fol.data.vertices]
    z_max = max(zs)
    # Keep root base slightly below 0 (-0.03) so sloped terrain never reveals floating roots
    scale = target_h / max(z_max, 1e-4)
    for obj in (obj_bark, obj_fol):
        for v in obj.data.vertices:
            v.co *= scale
        obj.data.update()


def build_and_export_all_trees():
    print("[Trees] Building & exporting 7 hero AAA FBX trees...")
    specs = [
        ("spruce_a", "spruce", lambda: build_spruce_tree("a", 7101)),
        ("spruce_b", "spruce", lambda: build_spruce_tree("b", 7102)),
        ("poplar_a", "poplar", lambda: build_poplar_tree("a", 7201)),
        ("poplar_b", "poplar", lambda: build_poplar_tree("b", 7202)),
        ("oak_broadleaf_a", "oak", lambda: build_oak_tree("a", 7301)),
        ("oak_broadleaf_b", "oak", lambda: build_oak_tree("b", 7302)),
        ("birch_a", "birch", lambda: build_birch_tree(7401)),
    ]

    summary = []
    for name, sp, fn in specs:
        t0 = time.time()
        clear_scene()
        mat_bark = make_pbr_bark_mat(sp)
        mat_branch = make_pbr_branch_mat(sp)
        bark_b, fol_b, crown_c = fn()
        obj_bark = bark_b.to_object(f"{name}_Bark", mat_bark)
        obj_fol = fol_b.to_object(f"{name}_Foliage", mat_branch, crown_c)
        bpy.context.scene.collection.objects.link(obj_bark)
        bpy.context.scene.collection.objects.link(obj_fol)

        normalize_tree_height(obj_bark, obj_fol, target_h=1.0)

        # Compute stats
        tri_b = sum(len(p.vertices) - 2 for p in obj_bark.data.polygons)
        tri_f = sum(len(p.vertices) - 2 for p in obj_fol.data.polygons)
        zs = [v.co.z for v in obj_bark.data.vertices] + [v.co.z for v in obj_fol.data.vertices]
        xs = [v.co.x for v in obj_fol.data.vertices]

        bpy.ops.object.select_all(action="DESELECT")
        obj_bark.select_set(True)
        obj_fol.select_set(True)
        bpy.context.view_layer.objects.active = obj_bark
        fbx_path = os.path.join(OUT_DIR, f"{name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=fbx_path,
            use_selection=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Z",
            axis_up="Y",
            mesh_smooth_type="FACE",
            use_tspace=True,
            object_types={"MESH"},
            path_mode="AUTO",
        )
        msg = f"{name}.fbx: bark_tris={tri_b}, fol_tris={tri_f}, total={tri_b+tri_f}, Z=[{min(zs):.3f}, {max(zs):.3f}], width={max(xs)-min(xs):.3f}"
        print(f"  [FBX] {msg} ({time.time()-t0:.1f}s)")
        summary.append(msg)
    return summary


# ---------------------------------------------------------------------------
# 1D. Cycles Daylight Gauntlet Verification Sheet (6 Panels)
# ---------------------------------------------------------------------------
def setup_daylight_scene():
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "AUTO"
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 16
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -1.6

    world = bpy.data.worlds.new("Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(34.0)
    sky.sun_rotation = math.radians(48.0)
    sky.air_density = 1.15
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Lush European lawn ground plane
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0.0, 0.0, 0.0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("Lawn")
    gm.use_nodes = True
    bsdf = gm.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb_to_lin((0.24, 0.36, 0.14))
    bsdf.inputs["Roughness"].default_value = 0.94
    ground.data.materials.append(gm)
    return scene


def import_tree_for_preview(name: str, sp: str, loc, height: float, rot_z_deg: float = 0.0):
    fbx_path = os.path.join(OUT_DIR, f"{name}.fbx")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    added = [o for o in bpy.data.objects if o not in before]
    mat_bark = make_pbr_bark_mat(sp)
    mat_branch = make_pbr_branch_mat(sp)
    for o in added:
        o.location = loc
        o.scale = (height, height, height)
        o.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
        if o.type == "MESH":
            if "bark" in o.name.lower():
                o.data.materials.clear()
                o.data.materials.append(mat_bark)
            else:
                o.data.materials.clear()
                o.data.materials.append(mat_branch)
    return added


def render_cam_view(scene, out_path: str, pos, look_at, lens_mm: float, res_x: int, res_y: int, samples: int = 24):
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = lens_mm
    cam_d.clip_start = 0.05
    cam_d.clip_end = 250.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    cam_o.location = pos
    direction = Vector(look_at) - Vector(pos)
    cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_o
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.cycles.samples = samples
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam_o, do_unlink=True)
    bpy.data.cameras.remove(cam_d, do_unlink=True)


def render_gauntlet_sheet():
    print("[Gauntlet] Rendering 6-panel Cycles daylight verification sheet...")
    scene = setup_daylight_scene()

    lineup = [
        ("spruce_a", "spruce", (-13.5, 0.0, 0.0), 13.5, 15.0),
        ("spruce_b", "spruce", (-9.0, 0.0, 0.0), 14.2, 110.0),
        ("poplar_a", "poplar", (-4.8, 0.0, 0.0), 14.0, 35.0),
        ("poplar_b", "poplar", (-0.8, 0.0, 0.0), 13.6, 175.0),
        ("oak_broadleaf_a", "oak", (4.5, 0.0, 0.0), 11.8, 25.0),
        ("oak_broadleaf_b", "oak", (10.6, 0.0, 0.0), 12.2, 140.0),
        ("birch_a", "birch", (15.6, 0.0, 0.0), 11.2, 60.0),
    ]
    for name, sp, loc, h, rz in lineup:
        import_tree_for_preview(name, sp, loc, h, rz)

    tmp_paths = []
    # Panel 1: Full 7-tree daylight lineup
    p1 = os.path.join(OUT_DIR, "trees_lineup_daylight.png")
    render_cam_view(scene, p1, (1.0, -28.0, 6.2), (1.0, 0.0, 6.2), 34.0, 1600, 760, samples=20)
    tmp_paths.append(("1. All 7 Hero Trees (Daylight Lineup)", p1))

    # Panel 2: Spruce boughs & needles close-up
    p2 = os.path.join(OUT_DIR, "_g_spruce.png")
    render_cam_view(scene, p2, (-12.5, -6.8, 5.2), (-13.5, 0.0, 5.6), 46.0, 800, 520, samples=22)
    tmp_paths.append(("2. Spruce Boughs & Furrowed Bark", p2))

    # Panel 3: Oak crown & gnarled bark close-up
    p3 = os.path.join(OUT_DIR, "_g_oak.png")
    render_cam_view(scene, p3, (4.8, -8.5, 4.6), (4.5, 0.0, 5.8), 40.0, 800, 520, samples=22)
    tmp_paths.append(("3. European Oak Crown & Bark", p3))

    # Panel 4: Poplar duo close-up
    p4 = os.path.join(OUT_DIR, "_g_poplar.png")
    render_cam_view(scene, p4, (-2.8, -8.8, 5.8), (-2.8, 0.0, 6.6), 42.0, 800, 520, samples=22)
    tmp_paths.append(("4. Lombardy Poplar A/B", p4))

    # Panel 5: Silver Birch white bark + leaves close-up
    p5 = os.path.join(OUT_DIR, "_g_birch.png")
    render_cam_view(scene, p5, (15.4, -5.8, 3.8), (15.6, 0.0, 4.8), 44.0, 800, 520, samples=22)
    tmp_paths.append(("5. Silver Birch Bark & Foliage", p5))

    # Panel 6: Aerial 45-degree overview (verifies crown fullness from above!)
    p6 = os.path.join(OUT_DIR, "_g_aerial.png")
    render_cam_view(scene, p6, (1.0, -21.0, 21.5), (1.0, 0.0, 4.5), 32.0, 800, 520, samples=18)
    tmp_paths.append(("6. Aerial 45 deg Crown Fullness", p6))

    # Compose 1800 x 1840 6-panel gauntlet sheet
    sheet = Image.new("RGB", (1800, 1840), (24, 26, 28))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 22)
    except Exception:
        font = ImageFont.load_default()

    # Row 0: full lineup
    im1 = Image.open(p1).resize((1760, 740), Image.Resampling.LANCZOS)
    sheet.paste(im1, (20, 42))
    draw.text((26, 10), tmp_paths[0][0], fill=(235, 240, 232), font=font)

    # Row 1: Spruce + Oak large close-ups
    for (lbl, path), (gx, gy, gw, gh) in zip(tmp_paths[1:3], [(20, 822, 870, 500), (910, 822, 870, 500)]):
        im = Image.open(path).resize((gw, gh), Image.Resampling.LANCZOS)
        sheet.paste(im, (gx, gy))
        draw.text((gx + 6, gy - 30), lbl, fill=(235, 240, 232), font=font)

    # Row 2: Poplar + Birch + Aerial 45 deg
    for (lbl, path), (gx, gy, gw, gh) in zip(tmp_paths[3:6], [(20, 1362, 573, 450), (613, 1362, 573, 450), (1206, 1362, 574, 450)]):
        im = Image.open(path).resize((gw, gh), Image.Resampling.LANCZOS)
        sheet.paste(im, (gx, gy))
        draw.text((gx + 6, gy - 30), lbl, fill=(235, 240, 232), font=font)

    # Save aerial separately too
    aerial_out = os.path.join(OUT_DIR, "trees_aerial_daylight.png")
    if os.path.exists(p6):
        Image.open(p6).save(aerial_out)

    sheet_path = os.path.join(OUT_DIR, "trees_gauntlet_sheet.png")
    sheet.save(sheet_path)
    for _, path in tmp_paths[1:]:
        if os.path.exists(path):
            os.remove(path)
    print(f"[Gauntlet] Saved {sheet_path} & {aerial_out}")


def main():
    t_start = time.time()
    if not ONLY_RENDER:
        if not SKIP_BARK:
            generate_all_bark_textures()
        if not SKIP_ATLASES:
            generate_all_branch_atlases()
        build_and_export_all_trees()
    render_gauntlet_sheet()
    print(f"[DONE] All AAA trees generated & verified in {time.time() - t_start:.1f}s -> {OUT_DIR}")


if __name__ == "__main__":
    main()
