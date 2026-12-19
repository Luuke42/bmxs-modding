#!/usr/bin/env python3
"""
Generate photorealistic AAA PBR textures (Albedo, Normal, HDRP MaskMap) for BOTH
  - ChadCharacter
  - LuukeCharacter
directly 3D-projected onto the official MashBox SDK studio Human meshes:
  - SM_Body_01.fbx            (12,619 verts, official mixamorig rig)
  - Matt_Bust.fbx             ( 6,998 verts, official mixamorig rig)
  - Culling_Shirt.fbx         ( 3,434 verts, official mixamorig rig)
  - Human_Pants_Punch_WC.fbx  (11,881 verts, official mixamorig rig)
  - Dak_Shoes.fbx             ( 3,670 verts, official mixamorig rig)

Uses the exact UV0 -> 3D position & normal reference maps baked by SdkHumanUvBaker.cs:
  mods/shared-character-uvs/{slug}_{pos,nrm}.png + metadata.json

Outputs directly into:
  mods/chad-character/textures/
  mods/luuke-character/textures/

Run with Blender's bundled Python:
  "C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe" tools/generate_aaa_characters.py
"""

import json
import math
import os
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UV_DIR = os.path.join(ROOT, "mods", "shared-character-uvs")
CHAD_TEX = os.path.join(ROOT, "mods", "chad-character", "textures")
LUUKE_TEX = os.path.join(ROOT, "mods", "luuke-character", "textures")
for d in (CHAD_TEX, LUUKE_TEX):
    os.makedirs(d, exist_ok=True)

META = json.load(open(os.path.join(UV_DIR, "metadata.json"), encoding="utf-8-sig"))["meshes"]


# ---------------------------------------------------------------------------
# Fast NumPy helpers
# ---------------------------------------------------------------------------
def clamp01(x):
    return np.clip(x, 0.0, 1.0).astype(np.float32)


def smoothstep(edge0, edge1, x):
    diff = edge1 - edge0
    if abs(diff) < 1e-6:
        return np.where(x >= edge0, 1.0, 0.0).astype(np.float32)
    t = np.clip((x - edge0) / diff, 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)


def load_uv_maps(slug: str, out_res: int = 1024):
    """Returns (xyz [H,W,3], nrm [H,W,3], mask [H,W]) in Unity Y-up coords."""
    m = META[slug]
    bmin = np.array(m["min"], dtype=np.float32)
    bmax = np.array(m["max"], dtype=np.float32)
    pos_im = Image.open(os.path.join(UV_DIR, f"{slug}_pos.png")).convert("RGBA")
    nrm_im = Image.open(os.path.join(UV_DIR, f"{slug}_nrm.png")).convert("RGBA")
    if pos_im.size != (out_res, out_res):
        pos_im = pos_im.resize((out_res, out_res), Image.Resampling.BILINEAR)
        nrm_im = nrm_im.resize((out_res, out_res), Image.Resampling.BILINEAR)
    pos_u8 = np.array(pos_im, dtype=np.float32) / 255.0
    nrm_u8 = np.array(nrm_im, dtype=np.float32) / 255.0
    mask = pos_u8[..., 3] > 0.35
    xyz = bmin + pos_u8[..., :3] * (bmax - bmin)
    nrm = nrm_u8[..., :3] * 2.0 - 1.0
    ln = np.sqrt(np.sum(nrm * nrm, axis=-1, keepdims=True)) + 1e-6
    nrm = nrm / ln
    return xyz, nrm, mask


def jfa_dilate_rgb_only(rgb_u8: np.ndarray, mask_bool: np.ndarray) -> np.ndarray:
    """Flood-fill background pixels outside UV islands to prevent dark seam bleeding on mipmaps."""
    h, w, _ = rgb_u8.shape
    if not np.any(mask_bool) or np.all(mask_bool):
        return rgb_u8
    yy, xx = np.mgrid[0:h, 0:w].astype(np.int32)
    seed_y = np.where(mask_bool, yy, -1)
    seed_x = np.where(mask_bool, xx, -1)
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
            cd = (yy - cy) ** 2 + (xx - cx) ** 2
            better = (cy >= 0) & (cd < best_d)
            best_d = np.where(better, cd, best_d)
            best_y = np.where(better, cy, best_y)
            best_x = np.where(better, cx, best_x)
        seed_y, seed_x = best_y, best_x
        step >>= 1
    sy, sx = np.clip(seed_y, 0, h - 1), np.clip(seed_x, 0, w - 1)
    fill = rgb_u8[sy, sx]
    return np.where(mask_bool[..., None], rgb_u8, fill)


def periodic_fbm(res: int, freqs, weights, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    ws = 0.0
    yy = np.arange(res, dtype=np.float32)
    xx = np.arange(res, dtype=np.float32)
    for (fx, fy), wt in zip(freqs, weights):
        g = rng.random((fy, fx), dtype=np.float32)
        gy, gx = (yy / res) * fy, (xx / res) * fx
        y0, x0 = np.floor(gy).astype(np.int32) % fy, np.floor(gx).astype(np.int32) % fx
        y1, x1 = (y0 + 1) % fy, (x0 + 1) % fx
        ty, tx = gy - np.floor(gy), gx - np.floor(gx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        tx = tx * tx * (3.0 - 2.0 * tx)
        v00, v10 = g[np.ix_(y0, x0)], g[np.ix_(y0, x1)]
        v01, v11 = g[np.ix_(y1, x0)], g[np.ix_(y1, x1)]
        acc += ((v00 * (1 - tx[None, :]) + v10 * tx[None, :]) * (1 - ty[:, None]) + (v01 * (1 - tx[None, :]) + v11 * tx[None, :]) * ty[:, None]) * wt
        ws += wt
    return acc / max(ws, 1e-6)


def noise_3d_hash(xyz: np.ndarray, freq: float, seed: int = 0) -> np.ndarray:
    """Fast smooth 3D value noise evaluated directly on world-space XYZ (zero UV seams!)."""
    p = xyz * freq + (seed * 17.13)
    i = np.floor(p).astype(np.int32)
    f = p - np.floor(p)
    f = f * f * (3.0 - 2.0 * f)

    def h(ix, iy, iz):
        v = (ix * 374761393 + iy * 668265263 + iz * 2147483647) & 0x7FFFFFFF
        v = ((v ^ (v >> 13)) * 1274126177) & 0x7FFFFFFF
        return ((v ^ (v >> 16)).astype(np.float32)) / 2147483647.0

    fx, fy, fz = f[..., 0], f[..., 1], f[..., 2]
    ix, iy, iz = i[..., 0], i[..., 1], i[..., 2]
    c000 = h(ix, iy, iz); c100 = h(ix + 1, iy, iz)
    c010 = h(ix, iy + 1, iz); c110 = h(ix + 1, iy + 1, iz)
    c001 = h(ix, iy, iz + 1); c101 = h(ix + 1, iy, iz + 1)
    c011 = h(ix, iy + 1, iz + 1); c111 = h(ix + 1, iy + 1, iz + 1)
    x00 = c000 * (1 - fx) + c100 * fx; x10 = c010 * (1 - fx) + c110 * fx
    x01 = c001 * (1 - fx) + c101 * fx; x11 = c011 * (1 - fx) + c111 * fx
    y0 = x00 * (1 - fy) + x10 * fy; y1 = x01 * (1 - fy) + x11 * fy
    return y0 * (1 - fz) + y1 * fz


def fbm_3d(xyz: np.ndarray, base_freq: float, octaves: int = 3, seed: int = 0) -> np.ndarray:
    acc = np.zeros(xyz.shape[:-1], dtype=np.float32)
    amp = 1.0
    freq = base_freq
    norm = 0.0
    for k in range(octaves):
        acc += noise_3d_hash(xyz, freq, seed + k * 53) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.02
    return acc / norm


def height_to_normal_u8(h: np.ndarray, strength: float = 4.5) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, -gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return (clamp01(rgb) * 255.0 + 0.5).astype(np.uint8)


def save_mask(out_path: str, metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray):
    rgba = np.stack([
        (clamp01(metallic) * 255.0 + 0.5).astype(np.uint8),
        (clamp01(ao) * 255.0 + 0.5).astype(np.uint8),
        np.full_like(metallic, 128, dtype=np.uint8),
        (clamp01(smoothness) * 255.0 + 0.5).astype(np.uint8),
    ], axis=-1)
    Image.fromarray(rgba, "RGBA").save(out_path)


def save_alb(out_path: str, col_f: np.ndarray, mask_bool: np.ndarray):
    rgb = (clamp01(col_f) * 255.0 + 0.5).astype(np.uint8)
    rgb = jfa_dilate_rgb_only(rgb, mask_bool)
    Image.fromarray(rgb, "RGB").save(out_path)


def load_bold_font(size: int):
    for p in (r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\arialbi.ttf", r"C:\Windows\Fonts\ariblk.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# 1. Realistic Skin + Face (SM_Body_01 & Matt_Bust)
# ---------------------------------------------------------------------------
def build_body_textures(out_dir: str, prefix: str, skin_rgb, undertone_warm, seed: int, res: int = 1024):
    xyz, nrm, mask = load_uv_maps("sm_body_01", res)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    ny = nrm[..., 1]

    mottle = fbm_3d(xyz, 9.0, 3, seed)
    pores = periodic_fbm(res, [(128, 128), (256, 256), (384, 384)], [0.5, 0.7, 0.6], seed + 10)

    base = np.array(skin_rgb, dtype=np.float32)[None, None, :]
    col = np.broadcast_to(base, (res, res, 3)).copy()
    # Natural blood-flow variation (slightly warmer/rosier on hands/elbows/knees/neck!)
    col *= (0.94 + 0.12 * mottle[..., None])
    warm_mask = clamp01(smoothstep(0.55, 0.78, np.abs(x)) * 0.45 + smoothstep(0.42, 0.56, y) * (1.0 - smoothstep(0.56, 0.66, y)) * 0.25)
    col = col * (1.0 - warm_mask[..., None] * 0.20) + np.array(undertone_warm, dtype=np.float32)[None, None, :] * (warm_mask[..., None] * 0.20)

    # Subtle knuckle & armpit/groin AO
    ao = clamp01(0.84 + 0.16 * smoothstep(-0.8, 0.6, ny) - 0.12 * np.exp(-((np.abs(x) - 0.20) / 0.08) ** 2) * np.exp(-((y - 1.24) / 0.10) ** 2))
    # Subtle fingernail sheen & lighter tint on fingertips
    col = col * (0.90 + 0.10 * ao[..., None])
    # Slightly warmer/darker skin micro-shading on palms/soles
    smooth = clamp01(0.24 + 0.08 * (pores - 0.5) + 0.05 * smoothstep(0.1, 0.9, ny))
    metal = np.zeros((res, res), dtype=np.float32)

    save_alb(os.path.join(out_dir, f"{prefix}_body_alb.png"), col, mask)
    Image.fromarray(height_to_normal_u8(pores, 1.8), "RGB").save(os.path.join(out_dir, f"{prefix}_body_nrm.png"))
    save_mask(os.path.join(out_dir, f"{prefix}_body_mask.png"), metal, ao, smooth)
    print(f"  [{prefix}] body done (mean={col[mask].mean(axis=0).round(3)})")


def build_bust_textures(
    out_dir: str,
    prefix: str,
    skin_rgb,
    cheek_blush,
    lip_rgb,
    brow_rgb,
    hair_rgb,
    iris_rgb,
    beard_style: str,  # "chad_goatee" or "luuke_stubble"
    ear_studs: bool,
    seed: int,
    res: int = 1024,
):
    xyz, nrm, mask = load_uv_maps("matt_bust", res)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]

    mottle = fbm_3d(xyz, 22.0, 3, seed)
    # Fine follicle-scale hair/stubble grain (NO blotchy zebra stripes!)
    fine_hair = fbm_3d(np.stack([x * 1.15, y * 1.15, z * 1.15], axis=-1), 260.0, 2, seed + 17)
    micro_hair = fbm_3d(np.stack([x * 1.3, y * 1.0, z * 1.3], axis=-1), 380.0, 2, seed + 41)
    follicle = 0.55 * fine_hair + 0.45 * micro_hair
    pores = periodic_fbm(res, [(192, 192), (384, 384)], [0.6, 0.7], seed + 25)
    brow_fibers = fbm_3d(np.stack([x * 1.4, y * 2.8, z * 1.4], axis=-1), 260.0, 2, seed + 33)

    base = np.array(skin_rgb, dtype=np.float32)[None, None, :]
    col = np.broadcast_to(base, (res, res, 3)).copy()
    col *= (0.95 + 0.10 * mottle[..., None])

    front = smoothstep(0.05, 0.65, nz)

    # 1. Warm lifelike skin color zones (reddish cheeks/nose/ears, golden forehead, cooler subtle stubble shadow jaw)
    l_cheek = np.exp(-(((x - 0.044) / 0.025) ** 2 + ((y - 1.612) / 0.022) ** 2)) * front
    r_cheek = np.exp(-(((x + 0.044) / 0.025) ** 2 + ((y - 1.612) / 0.022) ** 2)) * front
    nose_tip = np.exp(-((x / 0.015) ** 2 + ((y - 1.608) / 0.015) ** 2)) * smoothstep(0.085, 0.118, z)
    ear_tint = smoothstep(0.068, 0.082, np.abs(x)) * smoothstep(1.585, 1.645, y) * (1.0 - smoothstep(1.655, 1.685, y))
    blush = clamp01(0.45 * (l_cheek + r_cheek) + 0.42 * nose_tip + 0.35 * ear_tint)
    blush_c = np.array(cheek_blush, dtype=np.float32)[None, None, :]
    col = col * (1.0 - blush[..., None] * 0.35) + blush_c * (blush[..., None] * 0.35)

    # Forehead subtle warmth + under-jaw soft shadow AO
    under_eye = (
        np.exp(-(((np.abs(x) - 0.034) / 0.019) ** 2 + ((y - 1.627) / 0.010) ** 2)) * front
    )
    col *= (1.0 - under_eye[..., None] * 0.11)
    # Nostril crevice darkening
    nostril = (
        np.exp(-(((np.abs(x) - 0.010) / 0.0055) ** 2 + ((y - 1.599) / 0.005) ** 2)) * smoothstep(0.085, 0.105, z) * smoothstep(-0.85, -0.1, ny)
    )
    col *= (1.0 - nostril[..., None] * 0.46)

    # 2. Natural upper & lower lips around mouth hole Y ~ 1.5702, Z > 0.085
    mouth_dx = x / 0.024
    mouth_dy_u = (y - 1.5745) / 0.0052
    mouth_dy_l = (y - 1.5648) / 0.0068
    lip_env = np.exp(-(mouth_dx ** 2) * 1.45) * front * smoothstep(0.072, 0.095, z)
    lip_mask = clamp01(np.maximum(np.exp(-(mouth_dy_u ** 2)), np.exp(-(mouth_dy_l ** 2))) * lip_env)
    lip_line = np.exp(-(((y - 1.5700) / 0.0022) ** 2)) * np.exp(-(mouth_dx ** 2) * 1.5) * front * smoothstep(0.080, 0.098, z)
    lip_c = np.array(lip_rgb, dtype=np.float32)[None, None, :]
    col = col * (1.0 - lip_mask[..., None] * 0.62) + lip_c * (lip_mask[..., None] * 0.62)
    col *= (1.0 - lip_line[..., None] * 0.42)

    # 3. Feathered realistic eyebrows (directional arched hair strokes, NEVER flat rectangles!)
    brow_y_curve = 1.653 + 0.0045 * np.sin(np.clip((np.abs(x) - 0.012) / 0.044, 0.0, 1.0) * math.pi) - 0.004 * np.clip((np.abs(x) - 0.040) / 0.020, 0.0, 1.0)
    brow_x_m = smoothstep(0.010, 0.017, np.abs(x)) * (1.0 - smoothstep(0.052, 0.062, np.abs(x)))
    brow_y_m = np.exp(-(((y - brow_y_curve) / 0.0052) ** 2))
    brow_m = clamp01(brow_x_m * brow_y_m * front * (0.72 + 0.28 * brow_fibers))
    brow_c = np.array(brow_rgb, dtype=np.float32)[None, None, :]
    col = col * (1.0 - brow_m[..., None] * 0.85) + brow_c * (brow_m[..., None] * 0.85)

    # Subtle upper lash line right over eye slit (Y ~ 1.640, X ~ ±0.034)
    lash_m = np.exp(-(((np.abs(x) - 0.034) / 0.015) ** 2 + ((y - 1.6412) / 0.0020) ** 2)) * front * smoothstep(0.065, 0.078, z)
    col *= (1.0 - lash_m[..., None] * 0.58)

    # 4. Short buzzed / nape fade hair (strictly scalp crown behind forehead, temples & lower nape!)
    hair_c = np.array(hair_rgb, dtype=np.float32)[None, None, :]
    back_nape = smoothstep(-0.015, -0.058, z) * smoothstep(1.535, 1.568, y)
    top_crown = smoothstep(1.678, 1.702, y) * smoothstep(0.038, -0.015, z)
    side_temple = smoothstep(0.062, 0.074, np.abs(x)) * smoothstep(1.630, 1.654, y) * smoothstep(0.048, 0.012, z)
    hair_raw = clamp01(np.maximum(back_nape, np.maximum(top_crown, side_temple * 0.82)))
    # Keep ears clean of hair!
    in_ear = smoothstep(0.066, 0.075, np.abs(x)) * smoothstep(1.588, 1.600, y) * smoothstep(1.660, 1.648, y) * smoothstep(-0.045, -0.015, z)
    if beard_style == "luuke_stubble":
        # Neat dirty-blonde sideburns extending subtly in front of the ears
        side_burn = smoothstep(0.060, 0.070, np.abs(x)) * smoothstep(1.600, 1.618, y) * smoothstep(1.656, 1.638, y) * smoothstep(0.048, 0.016, z) * (1.0 - in_ear)
        hair_raw = clamp01(np.maximum(hair_raw, 0.78 * side_burn))
    hair_m = hair_raw * (1.0 - in_ear) * (0.76 + 0.24 * follicle)
    col = col * (1.0 - hair_m[..., None] * 0.82) + hair_c * (hair_m[..., None] * 0.82)

    # 5. Realistic feathered facial hair (fine follicle grain, clean skin elsewhere!)
    if beard_style == "chad_goatee":
        # Crisp chin goatee + subtle thin upper-lip mustache (matches Chad Kerley ref!)
        goatee = np.exp(-((x / 0.021) ** 2 + ((y - 1.546) / 0.013) ** 2)) * front
        soul_patch = np.exp(-((x / 0.0085) ** 2 + ((y - 1.559) / 0.0055) ** 2)) * front
        stache = np.exp(-((x / 0.021) ** 2 + ((y - 1.5820) / 0.0040) ** 2)) * front * 0.72
        stubble_base = np.exp(-((x / 0.044) ** 2 + ((y - 1.552) / 0.024) ** 2)) * front * 0.14
        b_m = clamp01(np.maximum(np.maximum(goatee, soul_patch), np.maximum(stache, stubble_base)) * (0.70 + 0.30 * follicle))
        col = col * (1.0 - b_m[..., None] * 0.78) + hair_c * (b_m[..., None] * 0.78)
    else:
        # Luuke: clean trimmed dirty-blonde mustache + chin goatee matching all 3 portrait photos!
        stache = np.exp(-((x / 0.022) ** 2 + ((y - 1.5820) / 0.0044) ** 2)) * front * 0.78
        goatee = np.exp(-((x / 0.020) ** 2 + ((y - 1.546) / 0.013) ** 2)) * front * 0.82
        soul = np.exp(-((x / 0.0075) ** 2 + ((y - 1.558) / 0.0050) ** 2)) * front * 0.48
        jaw_light = np.exp(-(((np.abs(x) - 0.034) / 0.022) ** 2 + ((y - 1.556) / 0.016) ** 2)) * front * 0.05
        b_m = clamp01(np.maximum(np.maximum(stache, goatee), np.maximum(soul, jaw_light)) * (0.70 + 0.30 * follicle))
        col = col * (1.0 - b_m[..., None] * 0.72) + (hair_c * 0.82) * (b_m[..., None] * 0.72)

    # 6. Lifelike 3D-projected eyeballs (ONLY on camera-facing front hemisphere of isolated eyeball UV spheres!)
    # Verified from matt_bust UV maps: front-most (nrm.z = +1.0) eye centers sit at
    # Left = (+0.0348, 1.6369, 0.0529) and Right = (-0.0352, 1.6369, 0.0529).
    yy_px, xx_px = np.mgrid[0:res, 0:res]
    scale_px = res / 1024.0
    in_eye_uv = ((yy_px >= 395 * scale_px) & (yy_px <= 448 * scale_px) & ((xx_px <= 56 * scale_px) | ((xx_px >= 458 * scale_px) & (xx_px <= 516 * scale_px))))
    eye_m = mask & in_eye_uv & (y > 1.615) & (y < 1.655) & (z > 0.045)
    d_l = np.sqrt((x - 0.0348) ** 2 + (y - 1.6369) ** 2)
    d_r = np.sqrt((x + 0.0352) ** 2 + (y - 1.6369) ** 2)
    d_eye = np.minimum(d_l, d_r)
    ang_eye = np.arctan2(y - 1.6369, np.where(x >= 0, x - 0.0348, x + 0.0352))
    sclera = np.array([0.89, 0.87, 0.86], dtype=np.float32)[None, None, :]
    # Camera-facing normal mask so iris/pupil land on the visible front hemisphere (NOT backface-culled wall!)
    eye_front = smoothstep(0.25, 0.55, nz)
    iris_f = 0.72 + 0.28 * np.sin(ang_eye * 24.0 + mottle * 8.0)
    iris_c = np.array(iris_rgb, dtype=np.float32)[None, None, :] * iris_f[..., None]
    is_iris = smoothstep(0.0064, 0.0052, d_eye) * eye_front
    is_limbal = np.exp(-(((d_eye - 0.0059) / 0.0010) ** 2)) * eye_front
    is_pupil = smoothstep(0.0029, 0.0021, d_eye) * eye_front
    d_glint = np.minimum(np.sqrt((x - 0.0366) ** 2 + (y - 1.6386) ** 2), np.sqrt((x + 0.0334) ** 2 + (y - 1.6386) ** 2))
    is_glint = smoothstep(0.0011, 0.0005, d_glint) * eye_front
    eye_col = sclera * (1.0 - is_iris[..., None]) + iris_c * is_iris[..., None]
    eye_col *= (1.0 - is_limbal[..., None] * 0.72)
    eye_col = eye_col * (1.0 - is_pupil[..., None]) + np.array([0.02, 0.02, 0.02], dtype=np.float32)[None, None, :] * is_pupil[..., None]
    eye_col = eye_col * (1.0 - (0.75 * is_glint)[..., None]) + np.array([0.98, 0.98, 0.99], dtype=np.float32)[None, None, :] * (0.75 * is_glint)[..., None]
    # Soft upper-eyelid shadow over top of sclera
    eye_col *= (0.76 + 0.24 * smoothstep(1.644, 1.635, y))[..., None]
    col = np.where(eye_m[..., None], eye_col, col)

    # 7. Subtle silver ear stud dots for Chad (matches reference!)
    metal = np.zeros((res, res), dtype=np.float32)
    if ear_studs:
        stud_m = (np.abs(x) > 0.070) & (np.abs(y - 1.602) < 0.0042) & (np.abs(z + 0.020) < 0.0042) & mask
        col = np.where(stud_m[..., None], np.array([0.88, 0.89, 0.91], dtype=np.float32)[None, None, :], col)
        metal = np.where(stud_m, 0.95, 0.0)

    # Natural facial cavity AO (eye sockets, nostrils, ears, under chin & neck)
    ao_neck = smoothstep(1.50, 1.56, y) * 0.14 + 0.86
    ao_chin = 1.0 - 0.22 * smoothstep(-0.25, -0.85, ny) * smoothstep(1.50, 1.55, y) * (1.0 - smoothstep(1.57, 1.60, y))
    ao_eye = 1.0 - 0.14 * np.exp(-(((np.abs(x) - 0.034) / 0.017) ** 2 + ((y - 1.642) / 0.009) ** 2)) * front
    ao = clamp01(ao_neck * ao_chin * ao_eye * (1.0 - 0.30 * nostril))

    # Realistic skin smoothness: matte cheeks/beard/hair (~0.18), satin T-zone/nose/lips (~0.34), glossy eyeballs (0.90!)
    tzone = np.exp(-((x / 0.020) ** 2 + ((y - 1.615) / 0.055) ** 2)) * front
    smooth = clamp01(0.20 + 0.12 * tzone + 0.12 * lip_mask - 0.08 * (hair_m + brow_m) + 0.04 * (pores - 0.5))
    smooth = np.where(eye_m, 0.88, smooth)
    if ear_studs:
        smooth = np.where(metal > 0.5, 0.88, smooth)

    # Subtle skin normal map (smooth flat on eyes!) — save nrm/mask at 512px to stay well under 4 MB cap!
    nrm_h = np.where(eye_m, 0.5, 0.5 + 0.35 * (pores - 0.5) + 0.15 * brow_m * (brow_fibers - 0.5))

    save_alb(os.path.join(out_dir, f"{prefix}_bust_alb.png"), col, mask)
    Image.fromarray(height_to_normal_u8(nrm_h, 2.0), "RGB").resize((512, 512), Image.Resampling.LANCZOS).save(os.path.join(out_dir, f"{prefix}_bust_nrm.png"))
    save_mask(os.path.join(out_dir, f"{prefix}_bust_mask.png"), metal, ao, smooth)
    Image.open(os.path.join(out_dir, f"{prefix}_bust_mask.png")).resize((512, 512), Image.Resampling.BILINEAR).save(os.path.join(out_dir, f"{prefix}_bust_mask.png"))
    print(f"  [{prefix}] bust done ({res}px alb, skin mean={col[mask & ~eye_m].mean(axis=0).round(3)})")


# ---------------------------------------------------------------------------
# 2. Shirts (Culling_Shirt.fbx) — White Heavy Cotton + Cascading NIKE SB Tee
# ---------------------------------------------------------------------------
def draw_nike_sb_graphic(res: int = 1024) -> np.ndarray:
    """Crisp supersampled 4-layer cascading NIKE SB graphic on transparent RGBA."""
    S = 1024
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    f_nike = load_bold_font(205)
    f_sb = load_bold_font(124)

    def draw_one(col_rgba, ox: int, oy: int, inc_sb: bool):
        layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        tl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        dr = ImageDraw.Draw(tl)
        bb = dr.textbbox((0, 0), "NIKE", font=f_nike)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        dr.text((ox - tw * 0.52, oy - th * 0.85), "NIKE", font=f_nike, fill=col_rgba)
        if inc_sb:
            dr.text((ox + 58, oy + 12), "SB", font=f_sb, fill=col_rgba)
        # Italic shear
        sheared = tl.transform((S, S), Image.Transform.AFFINE, (1.0, 0.24, -0.24 * S * 0.5, 0.0, 1.0, 0.0), resample=Image.Resampling.BICUBIC)
        layer.alpha_composite(sheared)
        # Sweeping Nike Swoosh under text
        upper = [(-0.33, -0.02), (-0.42, 0.14), (-0.42, 0.28), (-0.31, 0.36), (-0.14, 0.33), (0.08, 0.21), (0.34, 0.04), (0.50, -0.10)]
        lower = [(0.50, -0.10), (0.31, -0.01), (0.04, 0.11), (-0.18, 0.17), (-0.30, 0.15), (-0.34, 0.08), (-0.33, -0.02)]
        poly = [(ox + 12 + px * 560, oy + 52 + py * 240) for px, py in (upper + lower)]
        ImageDraw.Draw(layer).polygon(poly, fill=col_rgba)
        canvas.alpha_composite(layer)

    # 4 cascading layers back-to-front matching Chad Kerley reference tee!
    draw_one((228, 224, 52, 255), 536, 610, True)
    draw_one((216, 200, 48, 255), 526, 535, False)
    draw_one((132, 148, 62, 255), 516, 460, False)
    draw_one((28, 30, 32, 255), 506, 385, False)
    return np.array(canvas, dtype=np.float32) / 255.0


def build_shirt_textures(out_dir: str, prefix: str, has_nike_sb: bool, seed: int, res: int = 1024):
    xyz, nrm, mask = load_uv_maps("culling_shirt", res)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    nz = nrm[..., 2]

    # Authentic crisp heavy-cotton woven knit normal
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    weave = 0.5 + 0.25 * np.sin(xx * 1.45) * np.sin(yy * 1.45) + 0.25 * periodic_fbm(res, [(64, 64), (128, 128)], [0.6, 0.4], seed)
    fold_n = fbm_3d(xyz, 11.0, 3, seed + 5)

    # Warm crisp off-white cotton (NOT blown-out pure 1.0 white!)
    col = np.broadcast_to(np.array([0.88, 0.88, 0.86], dtype=np.float32)[None, None, :], (res, res, 3)).copy()
    col *= (0.94 + 0.08 * fold_n[..., None])

    # Subtle collar seam rib & bottom hem double-stitch darkening
    collar_ring = smoothstep(1.37, 1.42, y) * (1.0 - smoothstep(1.42, 1.47, y))
    hem_line = np.exp(-(((y - 0.768) / 0.005) ** 2))
    col *= (1.0 - 0.06 * hem_line[..., None])

    if has_nike_sb:
        gfx = draw_nike_sb_graphic(1024)
        # Project cleanly onto front chest plane (+25% larger matching Chad Kerley reference tee!)
        u_p = ((0.175 - x) / 0.350)  # mirror X so NIKE reads LEFT-TO-RIGHT facing viewer!
        v_p = ((1.335 - y) / 0.350)
        inside = (u_p >= 0.0) & (u_p < 1.0) & (v_p >= 0.0) & (v_p < 1.0) & (nz > 0.25) & mask
        ui = np.clip((u_p * 1023).astype(np.int32), 0, 1023)
        vi = np.clip((v_p * 1023).astype(np.int32), 0, 1023)
        samp = gfx[vi, ui]
        alpha = np.where(inside, samp[..., 3], 0.0)
        col = col * (1.0 - alpha[..., None]) + samp[..., :3] * alpha[..., None]

    # Natural garment AO (underarms, inside collar, lower fold)
    ao = clamp01(0.82 + 0.18 * fold_n - 0.12 * collar_ring * (1.0 - smoothstep(-0.2, 0.5, nz)))
    smooth = np.full((res, res), 0.12, dtype=np.float32)
    metal = np.zeros((res, res), dtype=np.float32)

    save_alb(os.path.join(out_dir, f"{prefix}_shirt_alb.png"), col, mask)
    Image.fromarray(height_to_normal_u8(weave * 0.7 + fold_n * 0.3, 3.0), "RGB").resize((512, 512), Image.Resampling.LANCZOS).save(os.path.join(out_dir, f"{prefix}_shirt_nrm.png"))
    save_mask(os.path.join(out_dir, f"{prefix}_shirt_mask.png"), metal, ao, smooth)
    # Resize mask to 512 to stay lean under 2MB Shirt cap!
    Image.open(os.path.join(out_dir, f"{prefix}_shirt_mask.png")).resize((512, 512), Image.Resampling.BILINEAR).save(os.path.join(out_dir, f"{prefix}_shirt_mask.png"))
    print(f"  [{prefix}] shirt done")


# ---------------------------------------------------------------------------
# 3. Pants (Human_Pants_Punch_WC.fbx) — Woodland Camo & Washed Grey Denim
# ---------------------------------------------------------------------------
def build_pants_textures(out_dir: str, prefix: str, style: str, seed: int, res: int = 1024):
    xyz, nrm, mask = load_uv_maps("human_pants_punch_wc", res)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    ny, nz = nrm[..., 1], nrm[..., 2]

    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    twill = 0.5 + 0.30 * np.sin((xx + yy) * 1.15) + 0.20 * periodic_fbm(res, [(64, 64), (128, 128)], [0.6, 0.4], seed)
    fold_ao = fbm_3d(xyz, 12.0, 3, seed + 7)

    if style == "woodland_camo":
        # Authentic multi-tone US Woodland Camo projected seamlessly in 3D space!
        n1 = fbm_3d(xyz * np.array([1.0, 0.72, 1.0], dtype=np.float32), 7.8, 3, seed + 20)
        n2 = fbm_3d(xyz * np.array([1.0, 0.78, 1.0], dtype=np.float32), 9.5, 3, seed + 45)
        n3 = fbm_3d(xyz * np.array([1.1, 0.85, 1.1], dtype=np.float32), 12.0, 2, seed + 70)
        c_olive = np.array([0.33, 0.36, 0.22], dtype=np.float32)
        c_green = np.array([0.16, 0.24, 0.13], dtype=np.float32)
        c_brown = np.array([0.28, 0.20, 0.13], dtype=np.float32)
        c_black = np.array([0.08, 0.085, 0.075], dtype=np.float32)
        col = np.broadcast_to(c_olive[None, None, :], (res, res, 3)).copy()
        col = np.where((n1 > 0.50)[..., None], c_green, col)
        col = np.where((n2 > 0.56)[..., None], c_brown, col)
        col = np.where((n3 > 0.65)[..., None], c_black, col)
        col *= (0.86 + 0.22 * fold_ao[..., None])
        # Waistband dark canvas tint
        wb = smoothstep(0.925, 0.945, y)
        col *= (1.0 - 0.12 * wb[..., None])
        smooth = np.full((res, res), 0.13, dtype=np.float32)
        metal = np.zeros((res, res), dtype=np.float32)
    else:
        # Authentic washed light-grey skater denim + dark leather belt & brushed silver buckle!
        grain_d = fbm_3d(xyz, 26.0, 2, seed + 19)
        col = np.broadcast_to(np.array([0.46, 0.47, 0.48], dtype=np.float32)[None, None, :], (res, res, 3)).copy()
        # Subtle worn thigh/knee fade
        fade = np.exp(-(((y - 0.52) / 0.24) ** 2)) * smoothstep(0.1, 0.7, np.abs(nz))
        col *= (0.88 + 0.18 * fold_ao[..., None] + 0.10 * fade[..., None] + 0.06 * (grain_d[..., None] - 0.5))
        # Dark leather belt (Y in [0.925, 0.968]) + brushed silver buckle at center front!
        belt_m = (y >= 0.922) & (y <= 0.966) & mask
        buckle_m = belt_m & (np.abs(x) < 0.026) & (nz > 0.45)
        col = np.where(belt_m[..., None], np.array([0.11, 0.09, 0.08], dtype=np.float32)[None, None, :], col)
        col = np.where(buckle_m[..., None], np.array([0.74, 0.76, 0.78], dtype=np.float32)[None, None, :], col)
        smooth = np.where(belt_m, 0.34, 0.14)
        smooth = np.where(buckle_m, 0.76, smooth)
        metal = np.where(buckle_m, 0.92, 0.0).astype(np.float32)

    ao = clamp01(0.76 + 0.24 * fold_ao - 0.14 * np.clip(-ny, 0.0, 1.0))
    save_alb(os.path.join(out_dir, f"{prefix}_pants_alb.png"), col, mask)
    Image.fromarray(height_to_normal_u8(twill, 3.6), "RGB").resize((512, 512), Image.Resampling.LANCZOS).save(os.path.join(out_dir, f"{prefix}_pants_nrm.png"))
    save_mask(os.path.join(out_dir, f"{prefix}_pants_mask.png"), metal, ao, smooth)
    Image.open(os.path.join(out_dir, f"{prefix}_pants_mask.png")).resize((512, 512), Image.Resampling.BILINEAR).save(os.path.join(out_dir, f"{prefix}_pants_mask.png"))
    print(f"  [{prefix}] pants done")


# ---------------------------------------------------------------------------
# 4. Shoes (Dak_Shoes.fbx) — Black Suede + White Cupsole + Optional Gold Swoosh
# ---------------------------------------------------------------------------
def build_shoes_textures(out_dir: str, prefix: str, gold_swoosh: bool, seed: int, res: int = 512):
    xyz, nrm, mask = load_uv_maps("dak_shoes", res)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    nx = nrm[..., 0]

    suede = periodic_fbm(res, [(96, 96), (192, 192)], [0.6, 0.5], seed)

    # Clean horizontal split by EXACT 3D sole height Y!
    is_sole = y < 0.0255
    is_foxing_stripe = (y >= 0.0230) & (y <= 0.0265)
    is_outsole_bot = y < 0.0055

    col = np.broadcast_to(np.array([0.075, 0.078, 0.082], dtype=np.float32)[None, None, :], (res, res, 3)).copy()
    col *= (0.85 + 0.30 * suede[..., None])
    # Crisp bright-white vulcanized cupsole & dark rubber outsole bottom!
    col = np.where(is_sole[..., None], np.array([0.86, 0.85, 0.82], dtype=np.float32)[None, None, :], col)
    col = np.where(is_foxing_stripe[..., None], np.array([0.11, 0.11, 0.12], dtype=np.float32)[None, None, :], col)
    col = np.where(is_outsole_bot[..., None], np.array([0.24, 0.21, 0.18], dtype=np.float32)[None, None, :], col)

    # Optional crisp antique-gold Swoosh on outer/inner shoe side quarters (supersampled PIL polygon!)
    if gold_swoosh:
        sw_res = 1024
        sw_im = Image.new("L", (sw_res, sw_res), 0)
        dr = ImageDraw.Draw(sw_im)
        # Smooth authentic Nike Swoosh silhouette in normalized (sz in [0..1] heel->toe, sy in [0..1] bottom->top)
        pts_hi = [
            (0.06, 0.44), (0.04, 0.34), (0.07, 0.22), (0.16, 0.14), (0.29, 0.12),
            (0.47, 0.18), (0.68, 0.31), (0.90, 0.50), (0.97, 0.58),
        ]
        pts_lo = [
            (0.97, 0.58), (0.85, 0.49), (0.62, 0.35), (0.40, 0.28), (0.25, 0.28),
            (0.16, 0.33), (0.11, 0.41), (0.12, 0.52), (0.06, 0.44),
        ]
        poly = [(px * (sw_res - 1), (1.0 - py) * (sw_res - 1)) for px, py in (pts_hi + pts_lo)]
        dr.polygon(poly, fill=255)
        sw_arr = np.array(sw_im.filter(ImageFilter.GaussianBlur(radius=1.0)), dtype=np.float32) / 255.0

        sz = (z - 0.028) / 0.122  # 0 heel -> 1 forefoot
        sy = (y - 0.032) / 0.056
        side_q = (np.abs(nx) > 0.42) & (sz >= 0.0) & (sz <= 1.0) & (sy >= 0.0) & (sy <= 1.0) & mask
        ui = np.clip((sz * (sw_res - 1)).astype(np.int32), 0, sw_res - 1)
        vi = np.clip(((1.0 - sy) * (sw_res - 1)).astype(np.int32), 0, sw_res - 1)
        sw_a = np.where(side_q, sw_arr[vi, ui], 0.0)
        gold = np.array([0.84, 0.69, 0.33], dtype=np.float32)[None, None, :]
        col = col * (1.0 - sw_a[..., None]) + gold * sw_a[..., None]

    ao = clamp01(0.76 + 0.24 * smoothstep(0.0, 0.05, y))
    smooth = np.where(is_sole, 0.28, 0.14).astype(np.float32)
    metal = np.zeros((res, res), dtype=np.float32)

    save_alb(os.path.join(out_dir, f"{prefix}_shoes_alb.png"), col, mask)
    Image.fromarray(height_to_normal_u8(suede, 2.8), "RGB").resize((256, 256), Image.Resampling.LANCZOS).save(os.path.join(out_dir, f"{prefix}_shoes_nrm.png"))
    save_mask(os.path.join(out_dir, f"{prefix}_shoes_mask.png"), metal, ao, smooth)
    Image.open(os.path.join(out_dir, f"{prefix}_shoes_mask.png")).resize((256, 256), Image.Resampling.BILINEAR).save(os.path.join(out_dir, f"{prefix}_shoes_mask.png"))
    print(f"  [{prefix}] shoes done")


def main():
    t0 = time.time()
    print("=== Generating AAA Official-Mesh PBR Textures for CHAD ===")
    build_body_textures(CHAD_TEX, "chad", skin_rgb=(0.68, 0.50, 0.37), undertone_warm=(0.74, 0.48, 0.34), seed=101)
    build_bust_textures(
        CHAD_TEX, "chad",
        skin_rgb=(0.68, 0.50, 0.37),
        cheek_blush=(0.72, 0.42, 0.32),
        lip_rgb=(0.56, 0.34, 0.29),
        brow_rgb=(0.14, 0.10, 0.075),
        hair_rgb=(0.13, 0.095, 0.07),
        iris_rgb=(0.24, 0.15, 0.09),
        beard_style="chad_goatee",
        ear_studs=True,
        seed=102,
        res=2048,
    )
    build_shirt_textures(CHAD_TEX, "chad", has_nike_sb=True, seed=103)
    build_pants_textures(CHAD_TEX, "chad", style="woodland_camo", seed=104)
    build_shoes_textures(CHAD_TEX, "chad", gold_swoosh=True, seed=105)

    print("=== Generating AAA Official-Mesh PBR Textures for LUUKE ===")
    build_body_textures(LUUKE_TEX, "luuke", skin_rgb=(0.80, 0.65, 0.54), undertone_warm=(0.84, 0.61, 0.50), seed=201)
    build_bust_textures(
        LUUKE_TEX, "luuke",
        skin_rgb=(0.80, 0.65, 0.54),
        cheek_blush=(0.82, 0.56, 0.48),
        lip_rgb=(0.68, 0.46, 0.42),
        brow_rgb=(0.42, 0.34, 0.24),
        hair_rgb=(0.48, 0.39, 0.27),
        iris_rgb=(0.34, 0.44, 0.50),
        beard_style="luuke_stubble",
        ear_studs=False,
        seed=202,
        res=2048,
    )
    build_shirt_textures(LUUKE_TEX, "luuke", has_nike_sb=False, seed=203)
    build_pants_textures(LUUKE_TEX, "luuke", style="washed_grey_denim", seed=204)
    build_shoes_textures(LUUKE_TEX, "luuke", gold_swoosh=False, seed=205)
    print(f"[DONE] All AAA character PBR maps generated in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
