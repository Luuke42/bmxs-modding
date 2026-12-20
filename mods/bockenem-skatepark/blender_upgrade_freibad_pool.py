"""Photorealistic Blender 5.3 Overhaul for the Secret Waldbad Bockenem Freibad Pool.

Provides:
  1. generate_freibad_photoreal_textures(tex_dir)
     Generates 9 seamless 2K/1K Linear-HDRP PBR texture sets (*_albedo.png, *_normal.png,
     *_hdrp_maskmap.png) plus 4 crisp RGBA German graphic decals (enamel sign, kiosk menu,
     shallow/deep poolside depth stencils) using NumPy + Pillow.
  2. upgrade_freibad_pool_photoreal()
     Replaces crude placeholder Freibad geometry in the active Blender scene with ultra-detailed,
     photorealistic 3D pool basin hardware, 1m+3m Sprungturm, 56-segment curved fiberglass water
     slide, Startblöcke, Waldbad Kiosk & changing cabins, lifeguard tower with 3D torus lifebuoy,
     outdoor chrome shower, benches, sun loungers, decals, and sculpted 3D privet hedge cladding,
     while keeping every rideable pool/coping/deck/flatbar surface 100% smooth and gap-free.
  3. assign_photoreal_materials_and_export_glb(tex_dir, glb_path)
     Wires full Principled BSDF PBR materials across the entire Bockenem + Waldbad scene and
     exports a clean, optimized browsergame GLB (<= 25 MB, 1024px embedded textures).
  4. render_freibad_verification_views(out_dir, tex_dir)
     Renders 5 daylight Blender 5.3 Eevee (1280x720) verification cameras into
     output/blender_pool_verify/ for visual inspection & sightline verification.
"""

from __future__ import annotations

import math
import os
import random
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont


# ==============================================================================
# 0. Procedural Noise & Image Packing Utilities (NumPy + Pillow)
# ==============================================================================

def _tile_noise(size: int, freq: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    grid = rng.random((freq, freq), dtype=np.float32)
    coords = np.linspace(0.0, float(freq), size, endpoint=False, dtype=np.float32)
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


def _fbm(size: int, octaves: Sequence[Tuple[int, float]], seed: int = 42) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for idx, (freq, amp) in enumerate(octaves):
        acc += amp * _tile_noise(size, freq, seed + idx * 131)
        wsum += amp
    return acc / max(wsum, 1e-6)


def _height_to_normal_rgb(h: np.ndarray, strength: float = 2.5) -> np.ndarray:
    """Convert float32 [0..1] tileable heightmap to OpenGL/Unity tangent-space normal RGB [0..1]."""
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(
        np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1),
        0.0,
        1.0,
    )


def _save_rgb_png(path: str, arr01: np.ndarray) -> None:
    u8 = np.clip(arr01 * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path, format="PNG", optimize=True)


def _save_rgba_png(path: str, arr01: np.ndarray) -> None:
    u8 = np.clip(arr01 * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
    Image.fromarray(u8, mode="RGBA").save(path, format="PNG", optimize=True)


def _save_pbr_set(
    tex_dir: str,
    prefix: str,
    albedo: np.ndarray,
    height: np.ndarray,
    metallic: np.ndarray,
    ao: np.ndarray,
    smoothness: np.ndarray,
    normal_strength: float,
) -> None:
    """Save matched Albedo (sRGB), Tangent Normal (OpenGL/Unity), and HDRP MaskMap [M, AO, 0.5, Smooth]."""
    normal = _height_to_normal_rgb(height, strength=normal_strength)
    mask = np.stack(
        [
            np.clip(metallic, 0.0, 1.0),
            np.clip(ao, 0.0, 1.0),
            np.full_like(metallic, 0.5),
            np.clip(smoothness, 0.0, 1.0),
        ],
        axis=-1,
    )
    _save_rgb_png(os.path.join(tex_dir, f"{prefix}_albedo.png"), albedo)
    _save_rgb_png(os.path.join(tex_dir, f"{prefix}_normal.png"), normal)
    _save_rgba_png(os.path.join(tex_dir, f"{prefix}_hdrp_maskmap.png"), mask)
    print(f"[Freibad PBR] Generated {albedo.shape[0]}px set: {prefix}")


def _load_font(candidates: Sequence[str], size: int) -> ImageFont.FreeTypeFont:
    font_dirs = [r"C:\Windows\Fonts", "/usr/share/fonts/truetype/dejavu"]
    for name in candidates:
        for fd in font_dirs:
            p = os.path.join(fd, name)
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, size=size)
                except Exception:
                    pass
    return ImageFont.load_default()


# ==============================================================================
# 1. 2K Photorealistic HDRP PBR Texture Suite & German Graphic Decals
# ==============================================================================

def _generate_decal_sign_waldbad(tex_dir: str) -> None:
    """1024x512 RGBA vintage German enameled blue/white steel sign: WALDBAD BOCKENEM."""
    W, H = 1024, 512
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded enamel plate silhouette
    m = 18
    r_corner = 42
    plate_col = (18, 66, 134, 255)      # Deep Prussian/German Freibad enamel blue
    draw.rounded_rectangle([m, m, W - m, H - m], radius=r_corner, fill=plate_col)

    # Subtle vertical enamel sheen gradient + micro-weathering
    arr = np.array(img, dtype=np.float32) / 255.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = xx / W, yy / H
    grad = 0.92 + 0.14 * (1.0 - v) + 0.05 * np.sin(u * math.pi)
    noise = _fbm(512, [(8, 0.5), (24, 0.35), (64, 0.15)], seed=7001)
    noise_rs = np.array(
        Image.fromarray((noise * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    arr[:, :, 0] = np.clip(arr[:, :, 0] * grad + (noise_rs - 0.5) * 0.04, 0.0, 1.0)
    arr[:, :, 1] = np.clip(arr[:, :, 1] * grad + (noise_rs - 0.5) * 0.05, 0.0, 1.0)
    arr[:, :, 2] = np.clip(arr[:, :, 2] * grad + (noise_rs - 0.5) * 0.05, 0.0, 1.0)
    img = Image.fromarray((arr * 255).astype(np.uint8), mode="RGBA")
    draw = ImageDraw.Draw(img)

    # Double vintage white enamel border
    cream = (242, 240, 232, 255)
    aqua = (126, 208, 234, 255)
    draw.rounded_rectangle([m + 14, m + 14, W - m - 14, H - m - 14], radius=30, outline=cream, width=8)
    draw.rounded_rectangle([m + 28, m + 28, W - m - 28, H - m - 28], radius=22, outline=aqua, width=3)

    # Stylized 3-crest retro Freibad wave emblem centered at top
    cx_w = W // 2
    for row_i, (wy, col_w, lw) in enumerate([(106, aqua, 8), (126, cream, 7), (146, aqua, 6)]):
        pts = []
        for sx in range(cx_w - 175, cx_w + 176, 4):
            t = (sx - cx_w) / 175.0
            env = max(0.0, 1.0 - t * t)
            y_off = math.sin(t * 3.0 * math.pi + row_i * 0.45) * 11.0 * env
            pts.append((sx, wy + y_off))
        draw.line(pts, fill=col_w, width=lw, joint="curve")

    # Small retro sun semicircle peaking above center wave
    draw.pieslice([cx_w - 34, 62, cx_w + 34, 130], start=180, end=360, fill=(246, 206, 78, 255))

    # Main bold DIN title: WALDBAD BOCKENEM
    f_main = _load_font(["bahnschrift.ttf", "arialbd.ttf", "impact.ttf"], 88)
    f_sub = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 36)
    f_small = _load_font(["bahnschrift.ttf", "arial.ttf"], 28)

    title = "WALDBAD BOCKENEM"
    bb = draw.textbbox((0, 0), title, font=f_main)
    tw = bb[2] - bb[0]
    tx = (W - tw) // 2
    # Subtle drop shadow for stamped-enamel relief
    draw.text((tx + 3, 186), title, font=f_main, fill=(8, 28, 64, 210))
    draw.text((tx, 183), title, font=f_main, fill=cream)

    # Divider bar
    draw.line([(160, 298), (W - 160, 298)], fill=aqua, width=4)

    sub = "FREIBAD  ·  AMBERGAU"
    bb2 = draw.textbbox((0, 0), sub, font=f_sub)
    draw.text(((W - (bb2[2] - bb2[0])) // 2, 316), sub, font=f_sub, fill=(190, 232, 246, 255))

    warn = "Eintritt auf eigene Gefahr"
    bb3 = draw.textbbox((0, 0), warn, font=f_small)
    draw.text(((W - (bb3[2] - bb3[0])) // 2, 384), warn, font=f_small, fill=(238, 234, 222, 245))

    # 4 Realistic rusted corner bolt holes + subtle rust drips via true alpha_composite clipped to plate!
    plate_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(plate_mask).rounded_rectangle([m, m, W - m, H - m], radius=r_corner, fill=255)

    rust_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(rust_layer)
    rng = np.random.default_rng(7011)
    bolts = [(62, 62), (W - 62, 62), (62, H - 62), (W - 62, H - 62)]
    for bx, by in bolts:
        # Soft vertical rust drip streak below bolt
        for k in range(36):
            rx = bx + int(rng.normal(0, 5.5))
            ry = by + int(rng.uniform(-4, 48))
            rad = int(rng.uniform(3, 10))
            rcol = (int(rng.uniform(102, 146)), int(rng.uniform(44, 66)), int(rng.uniform(20, 32)), int(rng.uniform(42, 96)))
            rdraw.ellipse([rx - rad, ry - rad, rx + rad, ry + rad], fill=rcol)
        # Chipped dark-rust enamel collar around bolt washer
        rdraw.ellipse([bx - 16, by - 16, bx + 16, by + 16], fill=(84, 38, 20, 235))
        rdraw.ellipse([bx - 11, by - 11, bx + 11, by + 11], fill=(154, 158, 164, 255), outline=(48, 42, 38, 255), width=2)
        rdraw.line([(bx - 7, by - 3), (bx + 7, by + 3)], fill=(42, 38, 36, 255), width=3)

    # Small authentic chipped-enamel dark rust spots along outer edge (clipped inside rounded border!)
    for cx_c, cy_c in [(24, 180), (W - 24, 340), (260, 24), (760, H - 24), (26, H - 140)]:
        for _ in range(5):
            ox = cx_c + int(rng.uniform(-8, 8))
            oy = cy_c + int(rng.uniform(-7, 7))
            rw, rh = int(rng.uniform(4, 11)), int(rng.uniform(3, 8))
            rdraw.ellipse([ox - rw, oy - rh, ox + rw, oy + rh], fill=(68, 34, 22, 215))

    rust_layer = rust_layer.filter(ImageFilter.GaussianBlur(radius=0.8))
    # Clip rust strictly inside rounded enamel plate silhouette
    r_arr = np.array(rust_layer, dtype=np.uint8)
    m_arr = np.array(plate_mask, dtype=np.float32) / 255.0
    r_arr[:, :, 3] = (r_arr[:, :, 3].astype(np.float32) * m_arr).astype(np.uint8)
    img = Image.alpha_composite(img, Image.fromarray(r_arr, mode="RGBA"))

    img.save(os.path.join(tex_dir, "freibad_sign_waldbad.png"), format="PNG", optimize=True)
    print("[Freibad Decal] Generated 1024x512: freibad_sign_waldbad.png")


def _generate_decal_kiosk_menu(tex_dir: str) -> None:
    """1024x512 RGBA retro Waldbad Kiosk chalkboard menu with teak wood frame."""
    W, H = 1024, 512
    img = Image.new("RGBA", (W, H), (28, 36, 32, 255))

    # Dark slate chalkboard with dusty erased chalk cloud texture
    dust = _fbm(512, [(4, 0.45), (12, 0.35), (36, 0.20)], seed=7101)
    grain = _tile_noise(512, 256, seed=7102)
    dust_rs = np.array(Image.fromarray((dust * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0
    gr_rs = np.array(Image.fromarray((grain * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = 1.0 - 0.32 * (((xx / W - 0.5) * 1.9) ** 2 + ((yy / H - 0.5) * 1.9) ** 2)
    slate_r = np.clip((0.14 + dust_rs * 0.095 + (gr_rs - 0.5) * 0.03) * vig, 0.06, 0.36)
    slate_g = np.clip((0.19 + dust_rs * 0.105 + (gr_rs - 0.5) * 0.03) * vig, 0.08, 0.40)
    slate_b = np.clip((0.16 + dust_rs * 0.095 + (gr_rs - 0.5) * 0.03) * vig, 0.07, 0.37)
    arr = np.stack([slate_r, slate_g, slate_b, np.ones_like(slate_r)], axis=-1)
    img = Image.fromarray((arr * 255).astype(np.uint8), mode="RGBA")
    draw = ImageDraw.Draw(img)

    # Outer beveled weathered teak chalkboard border
    bw = 24
    draw.rectangle([0, 0, W - 1, H - 1], outline=(104, 68, 42, 255), width=bw)
    draw.rectangle([bw - 4, bw - 4, W - bw + 3, H - bw + 3], outline=(146, 98, 60, 255), width=4)

    chalk_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(chalk_overlay)
    cdraw.rectangle([bw + 8, bw + 8, W - bw - 8, H - bw - 8], outline=(232, 236, 228, 195), width=3)

    # Handwritten chalk typography (high-contrast bright chalk for awning shade readability!)
    f_hdr = _load_font(["segoescb.ttf", "segoeprb.ttf", "bahnschrift.ttf", "arialbd.ttf"], 60)
    f_item = _load_font(["segoeprb.ttf", "segoescb.ttf", "bahnschrift.ttf", "arialbd.ttf"], 35)
    f_foot = _load_font(["segoepr.ttf", "segoesc.ttf", "ariali.ttf"], 27)

    chalk_w = (252, 250, 242, 250)
    chalk_y = (255, 232, 134, 252)
    chalk_b = (172, 234, 252, 248)
    chalk_r = (255, 152, 136, 248)

    hdr = "WALDBAD KIOSK"
    bb = cdraw.textbbox((0, 0), hdr, font=f_hdr)
    cdraw.text(((W - (bb[2] - bb[0])) // 2, 40), hdr, font=f_hdr, fill=chalk_y)

    # Wavy chalk underline under header
    wpts = [(170 + k * 8, 120 + math.sin(k * 0.55) * 4.5) for k in range(86)]
    cdraw.line(wpts, fill=chalk_b, width=4)

    # Two-column German Freibad menu items
    left_items = [
        ("POMMES", "3,00 €", chalk_w),
        ("CURRYWURST", "4,00 €", chalk_r),
        ("BREZEL", "1,80 €", chalk_w),
    ]
    right_items = [
        ("EIS AM STIEL", "1,50 €", chalk_b),
        ("COLA / FANTA", "2,50 €", chalk_w),
        ("KAFFEE", "2,20 €", chalk_y),
    ]

    # Vertical chalk divider
    cdraw.line([(W // 2, 152), (W // 2, 405)], fill=(224, 230, 220, 150), width=3)

    for idx, (label, price, col) in enumerate(left_items):
        y = 166 + idx * 78
        cdraw.text((62, y), label, font=f_item, fill=col)
        pbb = cdraw.textbbox((0, 0), price, font=f_item)
        cdraw.text((W // 2 - 28 - (pbb[2] - pbb[0]), y), price, font=f_item, fill=chalk_y)
        cdraw.line([(66, y + 48), (W // 2 - 30, y + 48)], fill=(220, 226, 218, 88), width=2)

    for idx, (label, price, col) in enumerate(right_items):
        y = 166 + idx * 78
        cdraw.text((W // 2 + 30, y), label, font=f_item, fill=col)
        pbb = cdraw.textbbox((0, 0), price, font=f_item)
        cdraw.text((W - 62 - (pbb[2] - pbb[0]), y), price, font=f_item, fill=chalk_y)
        cdraw.line([(W // 2 + 32, y + 48), (W - 66, y + 48)], fill=(220, 226, 218, 88), width=2)

    foot = "•  Bockenem Freibad-Terrasse · Frisch & Kalt!  •"
    fbb = cdraw.textbbox((0, 0), foot, font=f_foot)
    cdraw.text(((W - (fbb[2] - fbb[0])) // 2, 428), foot, font=f_foot, fill=(232, 244, 238, 235))
    img = Image.alpha_composite(img, chalk_overlay)

    # Subtle chalk grain dropout so text looks organically hand-chalked on rough slate
    out_arr = np.array(img, dtype=np.float32) / 255.0
    chalk_tex = 0.88 + 0.12 * gr_rs[:, :, None]
    interior = np.zeros((H, W, 1), dtype=np.float32)
    interior[bw:H - bw, bw:W - bw, 0] = 1.0
    out_arr[:, :, :3] = np.clip(out_arr[:, :, :3] * (1.0 - interior + interior * chalk_tex), 0.0, 1.0)
    Image.fromarray((out_arr * 255).astype(np.uint8), mode="RGBA").save(
        os.path.join(tex_dir, "freibad_kiosk_menu.png"), format="PNG", optimize=True
    )
    print("[Freibad Decal] Generated 1024x512: freibad_kiosk_menu.png")


def _generate_decal_depth_stencil(tex_dir: str, filename: str, depth_text: str, sub_text: str, seed: int) -> None:
    """512x512 RGBA weathered German poolside painted stencil depth marker (1,65 m / 2,75 m)."""
    S = 512
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    blue_paint = (22, 86, 168, 238)
    white_fill = (242, 244, 246, 218)

    # Crisp painted poolside stencil plaque box with subtle weathered fill
    draw.rounded_rectangle([32, 108, S - 32, S - 108], radius=22, fill=white_fill, outline=blue_paint, width=12)
    # Stencil bridge notches in border for authentic spray-stencil realism
    for bx in (150, 362):
        draw.rectangle([bx - 8, 102, bx + 8, 126], fill=(0, 0, 0, 0))
        draw.rectangle([bx - 8, S - 126, bx + 8, S - 102], fill=(0, 0, 0, 0))

    f_num = _load_font(["bahnschrift.ttf", "arialbd.ttf", "impact.ttf"], 124)
    f_sub = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 34)

    bb = draw.textbbox((0, 0), depth_text, font=f_num)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text(((S - tw) // 2 - bb[0], 146 - bb[1]), depth_text, font=f_num, fill=blue_paint)

    sbb = draw.textbbox((0, 0), sub_text, font=f_sub)
    draw.text(((S - (sbb[2] - sbb[0])) // 2, 314), sub_text, font=f_sub, fill=(32, 96, 174, 225))

    # Weathering wear: stone-grain micro-scuffs knocking out tiny paint speckles
    arr = np.array(img, dtype=np.float32) / 255.0
    wear = _fbm(S, [(12, 0.45), (48, 0.35), (128, 0.20)], seed=seed)
    grit = _tile_noise(S, 256, seed=seed + 7)
    mask_wear = np.clip((wear * 0.65 + grit * 0.35 - 0.14) / 0.32, 0.0, 1.0)
    arr[:, :, 3] = np.clip(arr[:, :, 3] * (0.45 + 0.55 * mask_wear), 0.0, 0.94)
    Image.fromarray((arr * 255).astype(np.uint8), mode="RGBA").save(
        os.path.join(tex_dir, filename), format="PNG", optimize=True
    )
    print(f"[Freibad Decal] Generated 512x512: {filename}")


def generate_freibad_photoreal_textures(tex_dir: str) -> None:
    """Generate all 9 seamless 2K/1K PBR sets + 4 RGBA graphic decals for Waldbad Bockenem."""
    os.makedirs(tex_dir, exist_ok=True)
    S2K = 2048
    S1K = 1024

    u2 = np.linspace(0.0, 1.0, S2K, endpoint=False, dtype=np.float32)[None, :]
    v2 = np.linspace(0.0, 1.0, S2K, endpoint=False, dtype=np.float32)[:, None]
    u1 = np.linspace(0.0, 1.0, S1K, endpoint=False, dtype=np.float32)[None, :]
    v1 = np.linspace(0.0, 1.0, S1K, endpoint=False, dtype=np.float32)[:, None]

    # --------------------------------------------------------------------------
    # 1. pool_plaster (2048px): Weathered drained chlorine-blue gunite/plaster
    # --------------------------------------------------------------------------
    p_macro = _fbm(S2K, [(3, 0.48), (8, 0.32), (20, 0.20)], seed=4101)
    p_chalk = np.clip(_fbm(S2K, [(4, 0.55), (14, 0.45)], seed=4102) - 0.54, 0.0, 1.0) * 1.85
    p_trowel_n = _fbm(S2K, [(10, 0.55), (28, 0.45)], seed=4103)
    p_trowel = np.sin((u2 * 18.0 + p_trowel_n * 4.2) * math.pi) * np.cos((v2 * 18.0 - p_trowel_n * 3.6) * math.pi) * 0.5 + 0.5
    p_fine = _fbm(S2K, [(96, 0.50), (256, 0.30), (512, 0.20)], seed=4104)

    # Fine hairline shrinkage micro-cracks
    cr_field = np.abs(_fbm(S2K, [(6, 0.50), (18, 0.32), (48, 0.18)], seed=4105) - 0.5)
    cracks = (np.clip(1.0 - cr_field / 0.0055, 0.0, 1.0) ** 2.4) * 0.65

    # Faint vertical mineral/calcium drip streaks
    drip_col = _fbm(S2K, [(24, 0.55), (64, 0.45)], seed=4106)
    drip_v = np.mean(drip_col, axis=0, keepdims=True) * 0.55 + drip_col * 0.45
    mineral_drip = np.clip(drip_v - 0.58, 0.0, 1.0) * 0.72

    # Realistic sweeping BMX rubber tire scuffs (diagonal curved streaks)
    sc_warp = _fbm(S2K, [(4, 0.6), (12, 0.4)], seed=4107)
    sc_band = np.abs(np.sin((u2 * 3.0 + v2 * 1.0 + sc_warp * 1.4) * math.pi))
    sc_mask_raw = np.clip(1.0 - sc_band / 0.045, 0.0, 1.0) * np.clip(_fbm(S2K, [(5, 0.6), (16, 0.4)], seed=4108) - 0.56, 0.0, 1.0) * 2.2
    tire_scuff = np.clip(sc_mask_raw, 0.0, 0.55)

    # Chlorine-blue pool paint + subtle sun-bleached chalk + damp hairline cracks + subtle tire scuffs
    r = 0.375 + (p_macro - 0.5) * 0.068 + p_chalk * 0.105 + mineral_drip * 0.075 + (p_fine - 0.5) * 0.032 - cracks * 0.16 - tire_scuff * 0.22
    g = 0.705 + (p_macro - 0.5) * 0.062 + p_chalk * 0.078 + mineral_drip * 0.055 + (p_fine - 0.5) * 0.028 - cracks * 0.19 - tire_scuff * 0.30
    b = 0.822 + (p_macro - 0.5) * 0.048 + p_chalk * 0.050 + mineral_drip * 0.035 + (p_fine - 0.5) * 0.025 - cracks * 0.18 - tire_scuff * 0.32
    plaster_albedo = np.clip(np.stack([r, g, b], axis=-1), 0.06, 0.96)
    plaster_h = np.clip(0.54 + (p_trowel - 0.5) * 0.14 + (p_fine - 0.5) * 0.24 + p_chalk * 0.08 - cracks * 0.62, 0.0, 1.0)
    plaster_ao = np.clip(0.95 - cracks * 0.48 - tire_scuff * 0.12 + (p_fine - 0.5) * 0.06, 0.35, 1.0)
    # Roughness 0.42..0.65 -> Smoothness 0.35..0.58 (chalky/cracked rougher, painted/rubbed smoother)
    plaster_smooth = np.clip(0.50 + (p_macro - 0.5) * 0.08 - p_chalk * 0.14 - cracks * 0.18 + tire_scuff * 0.08, 0.35, 0.58)
    _save_pbr_set(tex_dir, "pool_plaster", plaster_albedo, plaster_h, np.zeros((S2K, S2K), np.float32), plaster_ao, plaster_smooth, normal_strength=2.2)

    # --------------------------------------------------------------------------
    # 2. pool_tile (2048px): Glazed 5x5cm cobalt/cerulean/aqua mosaic (32x32 grid)
    # --------------------------------------------------------------------------
    n_tiles = 32
    tu = (u2 * n_tiles) % 1.0
    tv = (v2 * n_tiles) % 1.0
    ti_x = np.floor(u2 * n_tiles).astype(np.int32) % n_tiles
    ti_y = np.floor(v2 * n_tiles).astype(np.int32) % n_tiles

    rng_mt = np.random.default_rng(4201)
    # Authentic German Freibad cobalt/cerulean/aqua glass mosaic palette per tile!
    palette = np.array([
        [0.10, 0.36, 0.72],  # deep cobalt
        [0.13, 0.46, 0.79],  # classic Schwimmbad blue
        [0.18, 0.56, 0.84],  # cerulean
        [0.24, 0.65, 0.86],  # bright aqua-cerulean
        [0.16, 0.60, 0.78],  # turquoise-teal accent
        [0.08, 0.28, 0.62],  # dark navy kiln accent
        [0.42, 0.76, 0.90],  # pale sky sparkle tile
    ], dtype=np.float32)
    probs = [0.22, 0.26, 0.22, 0.12, 0.09, 0.05, 0.04]
    idx_grid = rng_mt.choice(len(palette), size=(n_tiles, n_tiles), p=probs)
    tile_rgb = palette[idx_grid] + rng_mt.uniform(-0.032, 0.032, size=(n_tiles, n_tiles, 3)).astype(np.float32)
    per_tile_rgb = tile_rgb[ti_y, ti_x]

    # Recessed weathered cement grout + beveled glazed pillow profile inside each tile
    du = np.minimum(tu, 1.0 - tu)
    dv = np.minimum(tv, 1.0 - tv)
    edge_d = np.minimum(du, dv)
    grout_w = 0.068
    bevel_w = 0.145
    is_grout = np.clip(1.0 - (edge_d - grout_w * 0.70) / (grout_w * 0.55), 0.0, 1.0)
    bevel = np.clip((edge_d - grout_w) / max(bevel_w - grout_w, 1e-4), 0.0, 1.0)
    bevel_smooth = bevel * bevel * (3.0 - 2.0 * bevel)

    kiln_ripple = _fbm(S2K, [(64, 0.55), (160, 0.45)], seed=4202)
    grout_grit = _fbm(S2K, [(32, 0.4), (128, 0.35), (384, 0.25)], seed=4203)
    damp_stain = _fbm(S2K, [(6, 0.6), (18, 0.4)], seed=4204)

    # Subtle internal kiln glaze gradient (lighter center highlight, deeper edge refraction)
    center_glow = (1.0 - np.hypot(tu - 0.5, tv - 0.5) * 0.72) * 0.075
    tile_surface = np.clip(per_tile_rgb + center_glow[:, :, None] + (kiln_ripple[:, :, None] - 0.5) * 0.045, 0.03, 0.96)
    grout_val = 0.64 + (grout_grit - 0.5) * 0.14 - (1.0 - damp_stain) * 0.16
    grout_rgb = np.stack([grout_val * 0.97, grout_val * 0.99, grout_val * 1.01], axis=-1)

    t_albedo = tile_surface * (1.0 - is_grout[:, :, None]) + grout_rgb * is_grout[:, :, None]
    t_height = np.clip(0.16 + 0.76 * bevel_smooth + (kiln_ripple - 0.5) * 0.05 * (1.0 - is_grout) + (grout_grit - 0.5) * 0.10 * is_grout, 0.0, 1.0)
    t_ao = np.clip(0.98 - is_grout * 0.52 - (1.0 - bevel_smooth) * 0.14, 0.34, 1.0)
    # Glazed tiles smoothness ~0.84, weathered cement grout roughness 0.88 (smoothness 0.12)!
    t_smooth = np.clip((0.84 + (kiln_ripple - 0.5) * 0.06) * (1.0 - is_grout) + 0.12 * is_grout, 0.08, 0.92)
    _save_pbr_set(tex_dir, "pool_tile", t_albedo, t_height, np.zeros((S2K, S2K), np.float32), t_ao, t_smooth, normal_strength=4.6)

    # --------------------------------------------------------------------------
    # 3. pool_deck (2048px): German Waschbeton / washed-aggregate 50x50cm slabs (4x4)
    # --------------------------------------------------------------------------
    n_slabs = 4
    su = (u2 * n_slabs) % 1.0
    sv = (v2 * n_slabs) % 1.0
    si_x = np.floor(u2 * n_slabs).astype(np.int32) % n_slabs
    si_y = np.floor(v2 * n_slabs).astype(np.int32) % n_slabs

    rng_dk = np.random.default_rng(4301)
    slab_tint = rng_dk.uniform(-0.042, 0.042, size=(n_slabs, n_slabs, 3)).astype(np.float32)
    slab_tint[:, :, 1] *= 0.85
    slab_tint[:, :, 2] *= 0.75
    s_tint = slab_tint[si_y, si_x]

    s_edge = np.minimum(np.minimum(su, 1.0 - su), np.minimum(sv, 1.0 - sv))
    s_joint = np.clip(1.0 - (s_edge - 0.008) / 0.010, 0.0, 1.0)
    s_chamfer = np.clip((s_edge - 0.010) / 0.024, 0.0, 1.0)

    # Multi-scale exposed mineral Waschbeton pebbles
    peb_coarse = _fbm(S2K, [(64, 0.45), (144, 0.35), (288, 0.20)], seed=4302)
    peb_fine = _tile_noise(S2K, 512, seed=4303)
    quartz = (_tile_noise(S2K, 320, seed=4304) > 0.74).astype(np.float32)
    ochre_peb = (_tile_noise(S2K, 256, seed=4305) > 0.78).astype(np.float32)
    dark_peb = (_tile_noise(S2K, 288, seed=4306) < 0.20).astype(np.float32)
    wear_dk = _fbm(S2K, [(4, 0.55), (12, 0.45)], seed=4307)
    moss_raw = np.clip(_fbm(S2K, [(10, 0.5), (32, 0.5)], seed=4308) - 0.54, 0.0, 1.0) * 2.2
    joint_moss = np.clip(s_joint * moss_raw * 1.4, 0.0, 0.90)

    dk_base = 0.74 + (wear_dk - 0.5) * 0.085 + (peb_coarse - 0.5) * 0.13 + (peb_fine - 0.5) * 0.075
    dr = dk_base * 1.02 + s_tint[:, :, 0] + quartz * 0.08 + ochre_peb * 0.07 - dark_peb * 0.17
    dg = dk_base * 1.00 + s_tint[:, :, 1] + quartz * 0.08 + ochre_peb * 0.03 - dark_peb * 0.16
    db = dk_base * 0.94 + s_tint[:, :, 2] + quartz * 0.07 - ochre_peb * 0.05 - dark_peb * 0.14
    slab_rgb = np.stack([dr, dg, db], axis=-1)

    joint_dirt = np.stack([0.36 + (peb_fine - 0.5) * 0.08, 0.35 + (peb_fine - 0.5) * 0.08, 0.30 + (peb_fine - 0.5) * 0.07], axis=-1)
    moss_rgb = np.array([0.24, 0.36, 0.16], dtype=np.float32)[None, None, :]
    joint_rgb = joint_dirt * (1.0 - joint_moss[:, :, None]) + moss_rgb * joint_moss[:, :, None]

    dk_albedo = np.clip(slab_rgb * (1.0 - s_joint[:, :, None]) + joint_rgb * s_joint[:, :, None], 0.05, 0.96)
    dk_height = np.clip(
        0.24 + 0.54 * s_chamfer + (peb_coarse - 0.5) * 0.34 + (peb_fine - 0.5) * 0.18 + quartz * 0.14 - dark_peb * 0.08 - s_joint * 0.42,
        0.0,
        1.0,
    )
    dk_ao = np.clip(0.92 + (peb_coarse - 0.5) * 0.18 - s_joint * 0.50 - joint_moss * 0.12, 0.28, 1.0)
    dk_smooth = np.clip(0.22 + quartz * 0.12 + (wear_dk - 0.5) * 0.06 - s_joint * 0.14 - joint_moss * 0.08, 0.08, 0.38)
    _save_pbr_set(tex_dir, "pool_deck", dk_albedo, dk_height, np.zeros((S2K, S2K), np.float32), dk_ao, dk_smooth, normal_strength=4.2)

    # --------------------------------------------------------------------------
    # 4. pool_coping (1024px): Porous travertine/cast-stone bullnose coping + wax lip
    # --------------------------------------------------------------------------
    c_blocks = 4
    cu = (u1 * c_blocks) % 1.0
    c_blk = np.floor(u1 * c_blocks).astype(np.int32) % c_blocks
    rng_cp = np.random.default_rng(4401)
    blk_var = rng_cp.uniform(-0.032, 0.032, size=c_blocks)[c_blk]
    c_seam = np.exp(-((np.minimum(cu, 1.0 - cu)) / 0.014) ** 2.0)

    # Elongated travertine pores & micro-pitting
    tr_macro = _fbm(S1K, [(4, 0.5), (12, 0.35), (32, 0.15)], seed=4402)
    tr_grain = _fbm(S1K, [(48, 0.5), (128, 0.3), (256, 0.2)], seed=4403)
    tr_pits = (_tile_noise(S1K, 192, seed=4404) < 0.055).astype(np.float32) * _tile_noise(S1K, 96, seed=4405)

    # Subtle BMX wax / grind polish band along bullnose lip (v ~ 0.38..0.62)
    wax_band = np.exp(-(((v1 - 0.50) / 0.13) ** 2.0)) * (0.65 + 0.35 * tr_macro)

    cv = 0.845 + blk_var + (tr_macro - 0.5) * 0.075 + (tr_grain - 0.5) * 0.048 - tr_pits * 0.24 - c_seam * 0.30 - wax_band * 0.055
    cp_albedo = np.clip(np.stack([cv * 1.03, cv * 0.99, cv * 0.90], axis=-1), 0.10, 0.96)
    cp_height = np.clip(0.68 + (tr_grain - 0.5) * 0.20 - tr_pits * 0.52 - c_seam * 0.55, 0.0, 1.0)
    cp_ao = np.clip(0.95 - tr_pits * 0.38 - c_seam * 0.48, 0.34, 1.0)
    cp_smooth = np.clip(0.25 + wax_band * 0.28 - tr_pits * 0.16 - c_seam * 0.16, 0.08, 0.58)
    _save_pbr_set(tex_dir, "pool_coping", cp_albedo, cp_height, np.zeros((S1K, S1K), np.float32), cp_ao, cp_smooth, normal_strength=3.0)

    # --------------------------------------------------------------------------
    # 5. pool_concrete_boardform (2048px): Architectural board-formed concrete
    # --------------------------------------------------------------------------
    n_boards = 12
    bv = (v2 * n_boards) % 1.0
    bi = np.floor(v2 * n_boards).astype(np.int32) % n_boards
    rng_bf = np.random.default_rng(4501)
    board_tone = rng_bf.uniform(-0.045, 0.045, size=n_boards)[bi]
    board_seam = np.exp(-((np.minimum(bv, 1.0 - bv)) / 0.020) ** 2.0)

    # Horizontal shutter timber wood-grain imprint
    shutter_warp = _fbm(S2K, [(6, 0.55), (18, 0.45)], seed=4502)
    wood_imprint = np.sin((v2 * 145.0 + shutter_warp * 5.0) * math.pi) * 0.5 + 0.5
    bf_macro = _fbm(S2K, [(4, 0.5), (12, 0.32), (32, 0.18)], seed=4503)
    bf_fine = _fbm(S2K, [(96, 0.5), (256, 0.5)], seed=4504)
    bf_pores = (_tile_noise(S2K, 256, seed=4505) < 0.036).astype(np.float32) * 0.8

    # Circular form tie-rod holes (2 rows x 4 cols) + subtle rusty rainwater drip beneath each!
    tie_holes = np.zeros((S2K, S2K), dtype=np.float32)
    tie_drips = np.zeros((S2K, S2K), dtype=np.float32)
    for row_v in (0.25, 0.75):
        for col_u in (0.125, 0.375, 0.625, 0.875):
            du_t = np.minimum(np.abs(u2 - col_u), 1.0 - np.abs(u2 - col_u))
            dv_t = np.minimum(np.abs(v2 - row_v), 1.0 - np.abs(v2 - row_v))
            dist = np.hypot(du_t, dv_t)
            tie_holes = np.maximum(tie_holes, np.clip(1.0 - dist / 0.012, 0.0, 1.0) ** 1.6)
            # Downward drip below hole (+v goes downward in PIL row coords)
            dv_below = (v2 - row_v) % 1.0
            drip_local = np.exp(-((du_t / 0.008) ** 2.0)) * np.exp(-dv_below * 8.5) * (dv_below < 0.22)
            tie_drips = np.maximum(tie_drips, drip_local * (0.65 + 0.35 * bf_macro))

    # Subtle vertical rain weathering streaks + lower splash darkening
    rain_raw = _fbm(S2K, [(20, 0.6), (60, 0.4)], seed=4506)
    rain_v = np.mean(rain_raw, axis=0, keepdims=True) * 0.45 + rain_raw * 0.55
    rain_stain = np.clip(rain_v - 0.54, 0.0, 1.0) * 0.24
    base_damp = np.clip((v2 - 0.72) / 0.28, 0.0, 1.0) * 0.11

    bf_luma = 0.715 + board_tone + (wood_imprint - 0.5) * 0.040 + (bf_macro - 0.5) * 0.080 + (bf_fine - 0.5) * 0.038 - board_seam * 0.14 - bf_pores * 0.16 - tie_holes * 0.34 - rain_stain - base_damp
    bf_r = bf_luma * 1.005 + tie_drips * 0.035
    bf_g = bf_luma * 0.995 - tie_drips * 0.030
    bf_b = bf_luma * 0.962 - tie_drips * 0.075
    bf_albedo = np.clip(np.stack([bf_r, bf_g, bf_b], axis=-1), 0.08, 0.94)
    bf_height = np.clip(0.62 + (wood_imprint - 0.5) * 0.14 + (bf_fine - 0.5) * 0.14 - board_seam * 0.38 - bf_pores * 0.45 - tie_holes * 0.60, 0.0, 1.0)
    bf_ao = np.clip(0.94 - board_seam * 0.34 - tie_holes * 0.58 - bf_pores * 0.28 - base_damp * 0.4, 0.28, 1.0)
    bf_smooth = np.clip(0.26 + (bf_macro - 0.5) * 0.08 - board_seam * 0.12 - bf_pores * 0.14 - base_damp * 0.10, 0.10, 0.42)
    _save_pbr_set(tex_dir, "pool_concrete_boardform", bf_albedo, bf_height, np.zeros((S2K, S2K), np.float32), bf_ao, bf_smooth, normal_strength=3.2)

    # --------------------------------------------------------------------------
    # 6. pool_slide_gelcoat (1024px): Glossy retro golden-yellow fiberglass gelcoat
    # --------------------------------------------------------------------------
    sl_uvfade = _fbm(S1K, [(3, 0.55), (9, 0.45)], seed=4601)
    sl_micro = _fbm(S1K, [(64, 0.5), (192, 0.5)], seed=4602)
    # Longitudinal water/rider micro-scratches along V
    sc_col = _tile_noise(S1K, 256, seed=4603)
    sc_long = np.mean(sc_col, axis=0, keepdims=True) * 0.38 + sc_col * 0.62
    center_polish = np.exp(-(((u1 - 0.50) / 0.24) ** 2.0))

    sl_r = 0.955 + (sl_uvfade - 0.5) * 0.055 + center_polish * 0.032 - (sc_long - 0.5) * 0.025
    sl_g = 0.725 + (sl_uvfade - 0.5) * 0.075 + center_polish * 0.055 - (sc_long - 0.5) * 0.025
    sl_b = 0.082 + (sl_uvfade - 0.5) * 0.042 + center_polish * 0.048
    sl_albedo = np.clip(np.stack([sl_r, sl_g, sl_b], axis=-1), 0.04, 0.99)
    sl_height = np.clip(0.50 + (sl_micro - 0.5) * 0.08 - (sc_long - 0.5) * 0.16, 0.0, 1.0)
    sl_ao = np.full((S1K, S1K), 0.98, dtype=np.float32)
    sl_smooth = np.clip(0.78 + center_polish * 0.10 - (sl_uvfade - 0.5) * 0.08 - np.abs(sc_long - 0.5) * 0.14, 0.66, 0.90)
    _save_pbr_set(tex_dir, "pool_slide_gelcoat", sl_albedo, sl_height, np.full((S1K, S1K), 0.04, np.float32), sl_ao, sl_smooth, normal_strength=0.9)

    # --------------------------------------------------------------------------
    # 7. pool_awning_canvas (1024px): Woven heavy red-and-cream striped canvas
    # --------------------------------------------------------------------------
    n_pairs = 6
    stripe_f = (u1 * n_pairs) % 1.0
    # Crisp stripe mask with slight thread-bleed softness
    is_red = np.clip((0.50 - stripe_f) * 32.0, -0.5, 0.5) + 0.5
    is_red = np.where(stripe_f > 0.985, (stripe_f - 0.985) / 0.015, is_red)

    # Woven heavy basket-weave micro-texture
    warp = np.sin(u1 * 260.0 * 2.0 * math.pi) * 0.5 + 0.5
    weft = np.sin(v1 * 260.0 * 2.0 * math.pi) * 0.5 + 0.5
    weave = 0.5 * warp + 0.5 * weft
    sun_fade = _fbm(S1K, [(3, 0.55), (10, 0.45)], seed=4701)

    # Stitched seam dashes along stripe borders
    seam_dist = np.minimum(np.abs(stripe_f - 0.50), np.minimum(stripe_f, 1.0 - stripe_f))
    stitch_dash = (np.sin(v1 * 96.0 * 2.0 * math.pi) > 0.15).astype(np.float32)
    stitch = np.exp(-((seam_dist / 0.0045) ** 2.0)) * stitch_dash

    red_col = np.array([0.75, 0.16, 0.14], dtype=np.float32)[None, None, :]
    crm_col = np.array([0.92, 0.88, 0.79], dtype=np.float32)[None, None, :]
    aw_base = red_col * is_red[:, :, None] + crm_col * (1.0 - is_red[:, :, None])
    aw_albedo = np.clip(
        aw_base * (0.94 + 0.10 * sun_fade[:, :, None]) * (0.94 + 0.10 * weave[:, :, None]) - stitch[:, :, None] * 0.14,
        0.06,
        0.97,
    )
    aw_height = np.clip(0.50 + (weave - 0.5) * 0.42 - np.exp(-((seam_dist / 0.008) ** 2.0)) * 0.25 + stitch * 0.18, 0.0, 1.0)
    aw_ao = np.clip(0.90 + (weave - 0.5) * 0.18 - np.exp(-((seam_dist / 0.009) ** 2.0)) * 0.22, 0.50, 1.0)
    aw_smooth = np.clip(0.14 + (sun_fade - 0.5) * 0.05, 0.08, 0.22)
    _save_pbr_set(tex_dir, "pool_awning_canvas", aw_albedo, aw_height, np.zeros((S1K, S1K), np.float32), aw_ao, aw_smooth, normal_strength=2.6)

    # --------------------------------------------------------------------------
    # 8. pool_diving_grip (1024px): White fiberglass board + cobalt sand-grip track
    # --------------------------------------------------------------------------
    # Mapped 0..1 across width (U) and length (V) of diving board & Startblöcke top!
    grip_center = ((u1 >= 0.16) & (u1 <= 0.84) & (v1 >= 0.04) & (v1 <= 0.96)).astype(np.float32)
    edge_stripe = (((u1 >= 0.08) & (u1 <= 0.12)) | ((u1 >= 0.88) & (u1 <= 0.92))).astype(np.float32) * ((v1 >= 0.03) & (v1 <= 0.97)).astype(np.float32)
    tip_band = ((v1 >= 0.04) & (v1 <= 0.11) & (u1 >= 0.12) & (u1 <= 0.88)).astype(np.float32)

    # Coarse silica sand-grip grit inside the cobalt blue anti-slip zone
    sand_grit = _fbm(S1K, [(128, 0.45), (256, 0.35), (512, 0.20)], seed=4801)
    foot_wear = _fbm(S1K, [(5, 0.55), (16, 0.45)], seed=4802)
    fg_micro = _tile_noise(S1K, 256, seed=4803)

    white_fg = np.stack([
        0.91 + (foot_wear - 0.5) * 0.045 + (fg_micro - 0.5) * 0.015,
        0.93 + (foot_wear - 0.5) * 0.045 + (fg_micro - 0.5) * 0.015,
        0.95 + (foot_wear - 0.5) * 0.035 + (fg_micro - 0.5) * 0.015,
    ], axis=-1)
    cobalt_grip = np.stack([
        0.11 + (sand_grit - 0.5) * 0.09 + (foot_wear - 0.5) * 0.05,
        0.34 + (sand_grit - 0.5) * 0.11 + (foot_wear - 0.5) * 0.06,
        0.69 + (sand_grit - 0.5) * 0.10 + (foot_wear - 0.5) * 0.05,
    ], axis=-1)
    stripe_col = np.array([0.08, 0.26, 0.58], dtype=np.float32)[None, None, :]

    blue_mask = np.clip(grip_center + tip_band, 0.0, 1.0)
    dv_albedo = white_fg * (1.0 - blue_mask[:, :, None]) + cobalt_grip * blue_mask[:, :, None]
    dv_albedo = dv_albedo * (1.0 - edge_stripe[:, :, None]) + stripe_col * edge_stripe[:, :, None]
    dv_albedo = np.clip(dv_albedo, 0.04, 0.98)

    dv_height = np.clip(0.45 + blue_mask * (0.24 + (sand_grit - 0.5) * 0.55) + (fg_micro - 0.5) * 0.05, 0.0, 1.0)
    dv_ao = np.clip(0.96 - blue_mask * (0.14 + (1.0 - sand_grit) * 0.16), 0.55, 1.0)
    # Sand-grip center is rough (~0.82 -> smoothness 0.18), white fiberglass sides are glossy (~0.62)
    dv_smooth = np.clip(0.62 * (1.0 - blue_mask) + 0.18 * blue_mask + (foot_wear - 0.5) * 0.05, 0.12, 0.72)
    _save_pbr_set(tex_dir, "pool_diving_grip", dv_albedo, dv_height, np.zeros((S1K, S1K), np.float32), dv_ao, dv_smooth, normal_strength=3.4)

    # --------------------------------------------------------------------------
    # 9. pool_cabin_wood (2048px): Weathered dark-teak/walnut vertical T&G siding
    # --------------------------------------------------------------------------
    n_planks = 14
    pu = (u2 * n_planks) % 1.0
    pi = np.floor(u2 * n_planks).astype(np.int32) % n_planks
    rng_cw = np.random.default_rng(4901)
    p_tone = rng_cw.uniform(-0.050, 0.050, size=n_planks)[pi]
    p_groove = np.exp(-((np.minimum(pu, 1.0 - pu)) / 0.030) ** 2.0)

    # Rich vertical walnut-teak wood grain + subtle stretched wood knots
    gw = _fbm(S2K, [(12, 0.45), (36, 0.35), (96, 0.20)], seed=4902)
    rings = np.sin((u2 * 112.0 + gw * 4.4) * 2.0 * math.pi) * 0.5 + 0.5
    fine_g = _tile_noise(S2K, 512, seed=4903)
    weather_w = _fbm(S2K, [(4, 0.55), (14, 0.45)], seed=4904)

    knots = np.zeros((S2K, S2K), dtype=np.float32)
    for _ in range(18):
        ku = float(rng_cw.uniform(0.0, 1.0))
        kv = float(rng_cw.uniform(0.0, 1.0))
        du_k = np.minimum(np.abs(u2 - ku), 1.0 - np.abs(u2 - ku)) * 2.8
        dv_k = np.minimum(np.abs(v2 - kv), 1.0 - np.abs(v2 - kv))
        kd = np.hypot(du_k, dv_k)
        knots = np.maximum(knots, np.clip(1.0 - kd / 0.022, 0.0, 1.0) ** 1.5)

    # Warm weathered honey-walnut / dark-teak palette (legible rich wood grain in sun AND awning shade!)
    wr = 0.455 + p_tone + (rings - 0.5) * 0.075 + (weather_w - 0.5) * 0.060 + (fine_g - 0.5) * 0.024 - p_groove * 0.22 - knots * 0.15
    wg = 0.288 + p_tone * 0.72 + (rings - 0.5) * 0.052 + (weather_w - 0.5) * 0.042 + (fine_g - 0.5) * 0.018 - p_groove * 0.14 - knots * 0.11
    wb = 0.175 + p_tone * 0.50 + (rings - 0.5) * 0.034 + (weather_w - 0.5) * 0.028 + (fine_g - 0.5) * 0.014 - p_groove * 0.09 - knots * 0.07
    cw_albedo = np.clip(np.stack([wr, wg, wb], axis=-1), 0.04, 0.85)
    cw_height = np.clip(0.74 + (rings - 0.5) * 0.18 + (fine_g - 0.5) * 0.08 - p_groove * 0.68 - knots * 0.22, 0.0, 1.0)
    cw_ao = np.clip(0.95 - p_groove * 0.56 - knots * 0.24 + (weather_w - 0.5) * 0.06, 0.26, 1.0)
    cw_smooth = np.clip(0.26 + (rings - 0.5) * 0.09 - p_groove * 0.16, 0.08, 0.42)
    _save_pbr_set(tex_dir, "pool_cabin_wood", cw_albedo, cw_height, np.zeros((S2K, S2K), np.float32), cw_ao, cw_smooth, normal_strength=4.6)

    # --------------------------------------------------------------------------
    # 10. 4 High-Res RGBA Graphic Decals
    # --------------------------------------------------------------------------
    _generate_decal_sign_waldbad(tex_dir)
    _generate_decal_kiosk_menu(tex_dir)
    _generate_decal_depth_stencil(tex_dir, "freibad_depth_shallow.png", "1,50 m", "NICHTSCHWIMMER", seed=7201)
    _generate_decal_depth_stencil(tex_dir, "freibad_depth_deep.png", "2,35 m", "SPRUNGGRUBE", seed=7202)


# ==============================================================================
# 2. Exact Mathematical Pool Geometry & BMesh Helpers (Blender World Space)
# ==============================================================================

def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-9)))
    return t * t * (3.0 - 2.0 * t)


def _smin(a: float, b: float, k: float) -> float:
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def _pool_sdf_bl(x: float, y: float) -> float:
    """Exact Blender-space Main Pool SDF matching generate_park.py (X_bl = -X_u, Y_bl = -Z_u)."""
    d_s = math.hypot(x - 36.8, y + 4.6) - 4.6
    d_d = math.hypot(x - 36.8, y - 4.2) - 5.4
    return _smin(d_s, d_d, 3.8)


def _pool_depth_at_y_bl(y_bl: float) -> float:
    tz = _smoothstep(-1.8, 1.8, -y_bl)
    return 2.35 * (1.0 - tz) + 1.50 * tz


def _pool_lip_angle_at_y_bl(y_bl: float) -> float:
    tz = _smoothstep(-1.8, 1.8, -y_bl)
    return math.radians(72.0 * (1.0 - tz) + 65.0 * tz)


def _pool_radius_at_y_bl(y_bl: float) -> float:
    ang = _pool_lip_angle_at_y_bl(y_bl)
    return _pool_depth_at_y_bl(y_bl) / (1.0 - math.cos(ang))


def _pool_horiz_run_at_y_bl(y_bl: float) -> float:
    ang = _pool_lip_angle_at_y_bl(y_bl)
    return _pool_radius_at_y_bl(y_bl) * math.sin(ang)


def _pool_arc_at_depth(D: float, ang_max: float, depth_q: float) -> Tuple[float, float, float]:
    R = D / (1.0 - math.cos(ang_max))
    dq = max(0.0, min(D, depth_q))
    cos_t = max(-1.0, min(1.0, math.cos(ang_max) + dq / R))
    theta = math.acos(cos_t)
    in_d = R * (math.sin(ang_max) - math.sin(theta))
    return in_d, math.sin(theta), math.cos(theta)


def _pool_rollin_blend_bl(x_bl: float, y_bl: float) -> float:
    if y_bl > -7.8:
        return 0.0
    return 1.0 - _smoothstep(1.15, 1.75, abs(x_bl - 36.8))


def _sample_main_pool_contour_bl(n_pts: int = 128, n_dense: int = 512) -> Tuple[List[Tuple[float, float]], List[Tuple[float, float]]]:
    """Sample uniform arc-length Main Pool contour & inward 2D unit normals in Blender XY."""
    cx, cy = 36.8, 0.0
    dense: List[Tuple[float, float]] = []
    for i in range(n_dense):
        ang = (i / n_dense) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        lo, hi = 1.0, 12.5
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if _pool_sdf_bl(cx + ca * mid, cy + sa * mid) < 0.0:
                lo = mid
            else:
                hi = mid
        dense.append((cx + ca * lo, cy + sa * lo))

    cum = [0.0]
    for i in range(n_dense):
        p0, p1 = dense[i], dense[(i + 1) % n_dense]
        cum.append(cum[-1] + math.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    perim = cum[-1]

    pts: List[Tuple[float, float]] = []
    di = 0
    for i in range(n_pts):
        target = (i / n_pts) * perim
        while di + 1 < n_dense and cum[di + 1] < target:
            di += 1
        seg = max(cum[di + 1] - cum[di], 1e-9)
        t = (target - cum[di]) / seg
        p0, p1 = dense[di], dense[(di + 1) % n_dense]
        pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))

    nrms: List[Tuple[float, float]] = []
    for i in range(n_pts):
        pp = pts[(i - 1) % n_pts]
        pn = pts[(i + 1) % n_pts]
        tx, ty = pn[0] - pp[0], pn[1] - pp[1]
        tl = math.hypot(tx, ty)
        tx, ty = tx / tl, ty / tl
        nix, niy = -ty, tx
        if nix * (cx - pts[i][0]) + niy * (cy - pts[i][1]) < 0.0:
            nix, niy = -nix, -niy
        nrms.append((nix, niy))
    return pts, nrms


def _pool_wall_surface_at(side: str, y_bl: float, z_bl: float) -> Tuple[Vector, Vector]:
    """Return exact (pos, inward_normal) on Main Pool East ('E') or West ('W') wall at (y_bl, z_bl)."""
    cx = 36.8
    sgn = -1.0 if side == "E" else +1.0
    lo, hi = 0.5, 8.0
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if _pool_sdf_bl(cx + sgn * mid, y_bl) < 0.0:
            lo = mid
        else:
            hi = mid
    px = cx + sgn * lo
    eps = 0.02
    gx = (_pool_sdf_bl(px + eps, y_bl) - _pool_sdf_bl(px - eps, y_bl)) / (2.0 * eps)
    gy = (_pool_sdf_bl(px, y_bl + eps) - _pool_sdf_bl(px, y_bl - eps)) / (2.0 * eps)
    gl = max(math.hypot(gx, gy), 1e-8)
    # Inward normal = -grad(sdf)
    nix, niy = -gx / gl, -gy / gl

    y_toe_est = y_bl + niy * _pool_horiz_run_at_y_bl(y_bl)
    D = _pool_depth_at_y_bl(y_toe_est)
    ang_max = _pool_lip_angle_at_y_bl(y_toe_est)
    in_d, n_in, n_z = _pool_arc_at_depth(D, ang_max, -z_bl)

    pos = Vector((px + nix * in_d, y_bl + niy * in_d, z_bl))
    nrm = Vector((nix * n_in, niy * n_in, n_z)).normalized()
    return pos, nrm


def _add_box_uv(bm: bmesh.types.BMesh, uv_scale: float = 0.5) -> None:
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


def _create_obj(
    name: str,
    bm: bmesh.types.BMesh,
    uv_scale: float = 0.5,
    smooth: bool = False,
    keep_uvs: bool = False,
    recalc_normals: bool = True,
) -> bpy.types.Object:
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if not keep_uvs:
        _add_box_uv(bm, uv_scale=uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _bm_box(bm: bmesh.types.BMesh, center, size, bevel: float = 0.0, rot_z: float = 0.0, rot_euler=None):
    mat = Matrix.Translation(Vector(center))
    if rot_euler is not None:
        mat = mat @ Matrix.Rotation(rot_euler[2], 4, 'Z') @ Matrix.Rotation(rot_euler[1], 4, 'Y') @ Matrix.Rotation(rot_euler[0], 4, 'X')
    elif abs(rot_z) > 1e-6:
        mat = mat @ Matrix.Rotation(rot_z, 4, 'Z')
    mat = mat @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    if bevel > 0.0:
        verts = ret["verts"]
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    return ret["verts"]


def _bm_cyl(bm: bmesh.types.BMesh, p0, p1, r1: float, r2: Optional[float] = None, segs: int = 12, cap: bool = True):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-5:
        return []
    mid = (v0 + v1) * 0.5
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(diff.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=cap,
        cap_tris=False,
        segments=segs,
        radius1=r1,
        radius2=(r1 if r2 is None else r2),
        depth=length,
        matrix=mat,
    )
    return ret["verts"]


def _bm_tube_path(bm: bmesh.types.BMesh, pts: Sequence[Vector], radius: float, segs: int = 12, closed: bool = False, cap_ends: bool = True):
    """Sweep a silky smooth circular tube along a 3D polyline using parallel-transport frames."""
    n = len(pts)
    if n < 2:
        return
    vecs = [Vector(p) for p in pts]
    rings = []
    prev_n = None
    prev_t = None

    for i in range(n):
        if closed:
            t = (vecs[(i + 1) % n] - vecs[(i - 1) % n]).normalized()
        elif i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == n - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[i + 1] - vecs[i - 1]).normalized()

        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.92 else Vector((1.0, 0.0, 0.0))
            n_vec = t.cross(ref).normalized()
        else:
            q = prev_t.rotation_difference(t)
            n_vec = (q @ prev_n).normalized()
            n_vec = (n_vec - t * n_vec.dot(t)).normalized()
        b_vec = t.cross(n_vec).normalized()
        prev_n, prev_t = n_vec, t

        ring = []
        for s in range(segs):
            ang = (s / segs) * 2.0 * math.pi
            off = (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * radius
            ring.append(bm.verts.new(vecs[i] + off))
        rings.append(ring)

    seg_count = n if closed else (n - 1)
    for i in range(seg_count):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        for s in range(segs):
            ns = (s + 1) % segs
            try:
                bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
            except ValueError:
                pass

    if not closed and cap_ends:
        try:
            bm.faces.new(list(reversed(rings[0])))
        except ValueError:
            pass
        try:
            bm.faces.new(rings[-1])
        except ValueError:
            pass


def _bm_oriented_frame_box(bm: bmesh.types.BMesh, center: Vector, x_ax: Vector, y_ax: Vector, z_ax: Vector, sx: float, sy: float, sz: float, bevel: float = 0.0):
    rot = Matrix((
        (x_ax.x, y_ax.x, z_ax.x, center.x),
        (x_ax.y, y_ax.y, z_ax.y, center.y),
        (x_ax.z, y_ax.z, z_ax.z, center.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    mat = rot @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    if bevel > 0.0:
        verts = ret["verts"]
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)


def _bm_extruded_prism_xz(bm: bmesh.types.BMesh, pts_2d: Sequence[Tuple[float, float]], y0: float, y1: float, bevel: float = 0.0):
    """Extrude a 2D (x, z) convex polygon along Y in [y0, y1] (clean exact rideable concrete prism ramp)."""
    v_front = [bm.verts.new((x, y0, z)) for x, z in pts_2d]
    v_back = [bm.verts.new((x, y1, z)) for x, z in pts_2d]
    n = len(pts_2d)
    f0 = bm.faces.new(v_front)
    f1 = bm.faces.new(list(reversed(v_back)))
    side_faces = []
    for i in range(n):
        j = (i + 1) % n
        side_faces.append(bm.faces.new((v_front[i], v_front[j], v_back[j], v_back[i])))
    if bevel > 0.0:
        edges = list({e for f in [f0, f1] + side_faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)


def _bm_extruded_prism_yz(bm: bmesh.types.BMesh, pts_2d: Sequence[Tuple[float, float]], x0: float, x1: float, bevel: float = 0.0):
    """Extrude a 2D (y, z) convex polygon along X in [x0, x1]."""
    v_left = [bm.verts.new((x0, y, z)) for y, z in pts_2d]
    v_right = [bm.verts.new((x1, y, z)) for y, z in pts_2d]
    n = len(pts_2d)
    f0 = bm.faces.new(v_left)
    f1 = bm.faces.new(list(reversed(v_right)))
    side_faces = []
    for i in range(n):
        j = (i + 1) % n
        side_faces.append(bm.faces.new((v_left[i], v_left[j], v_right[j], v_right[i])))
    if bevel > 0.0:
        edges = list({e for f in [f0, f1] + side_faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)


def _make_uv_quad_obj(name: str, p00: Vector, p10: Vector, p11: Vector, p01: Vector) -> bpy.types.Object:
    """Create a single-sided UV-mapped quad: p00=BL(0,0), p10=BR(1,0), p11=TR(1,1), p01=TL(0,1)."""
    bm = bmesh.new()
    v0 = bm.verts.new(p00)
    v1 = bm.verts.new(p10)
    v2 = bm.verts.new(p11)
    v3 = bm.verts.new(p01)
    face = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.verify()
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _make_uv_box_diving_board(bm: bmesh.types.BMesh, center: Vector, wx: float, ly: float, hz: float, flip_y: bool = False, rot_z: float = 0.0, tilt_rad: float = 0.0) -> None:
    """Add a cleanly beveled diving board / Startblock top with 0..1 UVs mapped along width (U) & length (V)."""
    # Build board in local coords: X in [-wx/2, +wx/2], Y in [-ly/2, +ly/2], Z in [-hz/2, +hz/2]
    # Note: slight realistic upward nose taper along the front edge
    mat = Matrix.Translation(center) @ Matrix.Rotation(rot_z, 4, 'Z') @ Matrix.Rotation(tilt_rad, 4, 'X')
    hx, hy, hh = wx * 0.5, ly * 0.5, hz * 0.5
    # Taper underside slightly toward pool tip (-Y if not flipped)
    local_pts = [
        Vector((-hx, -hy, -hh * 0.65)),  # 0 tip-left-bot
        Vector((+hx, -hy, -hh * 0.65)),  # 1 tip-right-bot
        Vector((+hx, +hy, -hh)),         # 2 rear-right-bot
        Vector((-hx, +hy, -hh)),         # 3 rear-left-bot
        Vector((-hx, -hy, +hh)),         # 4 tip-left-top
        Vector((+hx, -hy, +hh)),         # 5 tip-right-top
        Vector((+hx, +hy, +hh)),         # 6 rear-right-top
        Vector((-hx, +hy, +hh)),         # 7 rear-left-top
    ]
    vs = [bm.verts.new(mat @ p) for p in local_pts]
    uv_layer = bm.loops.layers.uv.verify()

    # Top face gets full 0..1 grip-track UV! (V=0 at tip, V=1 at rear, or flipped)
    v_tip, v_rear = (1.0, 0.0) if flip_y else (0.0, 1.0)
    f_top = bm.faces.new((vs[4], vs[5], vs[6], vs[7]))
    for loop, uv in zip(f_top.loops, [(0.0, v_tip), (1.0, v_tip), (1.0, v_rear), (0.0, v_rear)]):
        loop[uv_layer].uv = uv

    # Underside & sides sample white fiberglass edge border (u in [0.01..0.05])
    other_faces = [
        (vs[3], vs[2], vs[1], vs[0]),  # bottom
        (vs[0], vs[1], vs[5], vs[4]),  # front tip
        (vs[2], vs[3], vs[7], vs[6]),  # rear
        (vs[3], vs[0], vs[4], vs[7]),  # left
        (vs[1], vs[2], vs[6], vs[5]),  # right
    ]
    for quad in other_faces:
        f = bm.faces.new(quad)
        for loop, uv in zip(f.loops, [(0.01, 0.05), (0.05, 0.05), (0.05, 0.95), (0.01, 0.95)]):
            loop[uv_layer].uv = uv


# ==============================================================================
# 3. Clean Removal of Crude Placeholder Freibad Meshes
# ==============================================================================

def _world_bbox(obj: bpy.types.Object) -> Tuple[float, float, float, float, float, float]:
    mw = obj.matrix_world
    pts = [mw @ v.co for v in obj.data.vertices]
    if not pts:
        return (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def _strip_crude_freibad_placeholders() -> int:
    """Remove ONLY crude placeholder Freibad boxes while keeping rideable pool, coping, deck,
    lane lines, hedge walls, and SE Entry Plaza flatbar 100% intact!"""
    removed = 0
    for obj in list(bpy.data.objects):
        if obj.type != 'MESH':
            continue
        lname = obj.name.lower()
        if not lname.startswith("freibad_"):
            continue

        x0, x1, y0, y1, z0, z1 = _world_bbox(obj)
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

        # Always KEEP rideable pool plaster, deck pavers, lane lines, privacy hedge core
        if lname.startswith(("freibad_pool_plaster", "freibad_deck_pavers", "freibad_lane_lines", "freibad_hedge_wall")):
            continue

        # Pool tile: KEEP basin mosaic bands, REMOVE only old Waldbad sign plaque at X ~ 24.16
        if lname.startswith("freibad_pool_tile"):
            if x1 < 25.5 and len(obj.data.vertices) < 60:
                bpy.data.objects.remove(obj, do_unlink=True)
                removed += 1
            continue

        # Coping stone: KEEP main pool coping, kiddie coping, and perimeter curbs (z1 < 0.30);
        # REMOVE only old Kiosk flat roof slab (z0 > 1.5, x0 > 45.0)
        if lname.startswith("freibad_coping_stone"):
            if z0 > 1.5 and x0 > 45.0:
                bpy.data.objects.remove(obj, do_unlink=True)
                removed += 1
            continue

        # Metal railings: KEEP SE Entry Plaza grindable flatbar (X in [26.2..27.4], Y in [0.2..4.8], Z <= 0.55)
        if lname.startswith("freibad_metal_railing"):
            if 26.2 <= cx <= 27.4 and 0.2 <= cy <= 4.8 and z1 <= 0.55:
                continue
            bpy.data.objects.remove(obj, do_unlink=True)
            removed += 1
            continue

        # Replace ALL crude placeholder structures below with photorealistic 3D assemblies:
        if lname.startswith((
            "freibad_awning_red",
            "freibad_cabin_wood",
            "freibad_diving_board",
            "freibad_diving_concrete",
            "freibad_slide_yellow",
            "freibad_metal_detail",
        )):
            bpy.data.objects.remove(obj, do_unlink=True)
            removed += 1

    print(f"[Freibad 3D] Stripped {removed} crude placeholder objects (kept rideable basin, coping, deck & flatbar).")
    return removed


# ==============================================================================
# 4. Ultra-Detailed 3D Builders for Every Waldbad Assembly
# ==============================================================================

def _build_pool_basin_hardware() -> None:
    """Add flush coping mortar bands, 4 recessed underwater lights, 2 skimmers, 6 return jets,
    3 detailed slatted drain sumps, perimeter Überlaufrinne grates, 24-seg curved chrome ladder,
    waterline calcium strip, and deep-end autumn leaves."""
    bm_chrome = bmesh.new()
    bm_detail = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_debris = bmesh.new()
    bm_calcium = bmesh.new()

    # --- A) Coping Mortar Joint Accent Bands (~0.44m spacing, +2.2mm non-colliding wrap) ---
    # Exact 7-point bullnose profile from generate_park.py (+2.2mm outward along normal)
    main_prof = [
        (0.045 - 0.015 + 0.0022, -0.025),
        (0.045 + 0.0022, 0.008),
        (0.045 - 0.008 + 0.0022, 0.036 + 0.0015),
        (0.045 - 0.042, 0.055 + 0.0024),
        (-0.14, 0.055 + 0.0024),
        (-0.28 - 0.001, 0.050 + 0.0024),
        (-0.28 - 0.0022, 0.002),
    ]
    pts_main, nrms_main = _sample_main_pool_contour_bl(n_pts=114)  # ~50m perim / 114 = ~0.44m
    band_hw = 0.007  # 1.4 cm dark mortar band

    for i, ((px, py), (nix, niy)) in enumerate(zip(pts_main, nrms_main)):
        if _pool_rollin_blend_bl(px, py) > 0.25:
            continue
        tx, ty = -niy, nix
        for k in range(len(main_prof) - 1):
            d0, z0 = main_prof[k]
            d1, z1 = main_prof[k + 1]
            a = Vector((px + nix * d0 - tx * band_hw, py + niy * d0 - ty * band_hw, z0))
            b = Vector((px + nix * d0 + tx * band_hw, py + niy * d0 + ty * band_hw, z0))
            c = Vector((px + nix * d1 + tx * band_hw, py + niy * d1 + ty * band_hw, z1))
            d = Vector((px + nix * d1 - tx * band_hw, py + niy * d1 - ty * band_hw, z1))
            try:
                bm_dark.faces.new((bm_dark.verts.new(a), bm_dark.verts.new(b), bm_dark.verts.new(c), bm_dark.verts.new(d)))
            except ValueError:
                pass

    # Kiddie Bowl coping mortar joints (~15.4m perim / 35 = ~0.44m)
    k_prof = [
        (0.038 - 0.015 + 0.0022, -0.025),
        (0.038 + 0.0022, 0.008),
        (0.038 - 0.008 + 0.0022, 0.036 + 0.0015),
        (0.038 - 0.042, 0.048 + 0.0024),
        (-0.11, 0.048 + 0.0024),
        (-0.22 - 0.001, 0.043 + 0.0024),
        (-0.22 - 0.0022, 0.002),
    ]
    kx, ky, kr = 27.2, -6.4, 2.45
    n_km = 35
    for i in range(n_km):
        ang = (i / n_km) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        px, py = kx + ca * kr, ky + sa * kr
        nix, niy = -ca, -sa
        tx, ty = -niy, nix
        for k in range(len(k_prof) - 1):
            d0, z0 = k_prof[k]
            d1, z1 = k_prof[k + 1]
            a = Vector((px + nix * d0 - tx * band_hw, py + niy * d0 - ty * band_hw, z0))
            b = Vector((px + nix * d0 + tx * band_hw, py + niy * d0 + ty * band_hw, z0))
            c = Vector((px + nix * d1 + tx * band_hw, py + niy * d1 + ty * band_hw, z1))
            d = Vector((px + nix * d1 - tx * band_hw, py + niy * d1 - ty * band_hw, z1))
            try:
                bm_dark.faces.new((bm_dark.verts.new(a), bm_dark.verts.new(b), bm_dark.verts.new(c), bm_dark.verts.new(d)))
            except ValueError:
                pass

    # --- B) 4 Recessed Stainless Underwater Pool Lights (East & West walls, Z = -0.85 m) ---
    for side in ("E", "W"):
        for ly in (2.6, 6.4):
            pos, nrm = _pool_wall_surface_at(side, ly, -0.85)
            # Local orthonormal basis with Z = inward wall normal
            up_ref = Vector((0.0, 0.0, 1.0))
            x_ax = up_ref.cross(nrm).normalized()
            y_ax = nrm.cross(x_ax).normalized()
            # Outer beveled chrome bezel ring (torus-like 20-seg ring)
            n_seg = 20
            r_out, r_in = 0.165, 0.122
            bezel_pts = []
            for s in range(n_seg):
                a = (s / n_seg) * 2.0 * math.pi
                ca, sa = math.cos(a), math.sin(a)
                bezel_pts.append(pos + nrm * 0.010 + (x_ax * ca + y_ax * sa) * ((r_out + r_in) * 0.5))
            _bm_tube_path(bm_chrome, bezel_pts, radius=0.020, segs=8, closed=True)
            # 6 tiny stainless bezel screws
            for s in range(6):
                a = (s / 6.0) * 2.0 * math.pi
                sp = pos + nrm * 0.022 + (x_ax * math.cos(a) + y_ax * math.sin(a)) * 0.144
                _bm_cyl(bm_chrome, sp - nrm * 0.008, sp + nrm * 0.008, 0.006, segs=6)
            # Recessed dark backing housing + glossy dark underwater glass lens
            _bm_cyl(bm_dark, pos - nrm * 0.008, pos + nrm * 0.008, 0.128, segs=20)
            _bm_cyl(bm_glass, pos + nrm * 0.006, pos + nrm * 0.015, 0.118, 0.112, segs=20)

    # --- C) 2 Recessed Wall Skimmer Box Frames (Z = -0.14 m in cobalt mosaic tile band) ---
    for side, sy in (("E", -2.0), ("W", 1.5)):
        pos, nrm = _pool_wall_surface_at(side, sy, -0.13)
        x_ax = Vector((0.0, 0.0, 1.0)).cross(nrm).normalized()
        y_ax = nrm.cross(x_ax).normalized()
        sw, sh, ft = 0.38, 0.16, 0.024
        # 4 chrome frame bars
        _bm_oriented_frame_box(bm_chrome, pos + nrm * 0.006 + y_ax * (sh * 0.5), x_ax, y_ax, nrm, sw, ft, 0.018)
        _bm_oriented_frame_box(bm_chrome, pos + nrm * 0.006 - y_ax * (sh * 0.5), x_ax, y_ax, nrm, sw, ft, 0.018)
        _bm_oriented_frame_box(bm_chrome, pos + nrm * 0.006 - x_ax * (sw * 0.5 - ft * 0.5), x_ax, y_ax, nrm, ft, sh, 0.018)
        _bm_oriented_frame_box(bm_chrome, pos + nrm * 0.006 + x_ax * (sw * 0.5 - ft * 0.5), x_ax, y_ax, nrm, ft, sh, 0.018)
        # Dark recessed skimmer throat + inner weir flap bar
        _bm_oriented_frame_box(bm_dark, pos + nrm * 0.003, x_ax, y_ax, nrm, sw - ft * 1.8, sh - ft * 1.8, 0.008)
        _bm_oriented_frame_box(bm_chrome, pos + nrm * 0.009 - y_ax * 0.018, x_ax, y_ax, nrm, sw - ft * 2.2, 0.016, 0.008)

    # --- D) 6 Flush Stainless Return-Jet Nozzles (Z = -0.55 m, 3 East + 3 West) ---
    for side in ("E", "W"):
        for jy in (-5.5, -1.5, 4.5):
            pos, nrm = _pool_wall_surface_at(side, jy, -0.55)
            _bm_cyl(bm_chrome, pos - nrm * 0.004, pos + nrm * 0.010, 0.056, 0.048, segs=14)
            _bm_cyl(bm_dark, pos + nrm * 0.008, pos + nrm * 0.014, 0.022, segs=10)

    # --- E) 3 Recessed Sump Rims + Slatted Stainless Drain Grates + Corner Bolts ---
    drains = [
        (36.8, 5.0, -2.35, 0.50, 12),   # Deep end main drain
        (36.8, -4.8, -1.50, 0.44, 10),  # Shallow end main drain
        (27.2, -6.4, -1.05, 0.32, 8),   # Kiddie bowl center drain
    ]
    for dx, dy, dz, sz, n_slats in drains:
        half = sz * 0.5
        rim_w = 0.032
        # Dark recessed sump backing flush just above pool floor
        _bm_box(bm_dark, (dx, dy, dz + 0.003), (sz - rim_w, sz - rim_w, 0.005))
        # Outer flush beveled stainless sump rim (4 frame strips)
        _bm_box(bm_chrome, (dx, dy - half + rim_w * 0.5, dz + 0.007), (sz, rim_w, 0.011), bevel=0.002)
        _bm_box(bm_chrome, (dx, dy + half - rim_w * 0.5, dz + 0.007), (sz, rim_w, 0.011), bevel=0.002)
        _bm_box(bm_chrome, (dx - half + rim_w * 0.5, dy, dz + 0.007), (rim_w, sz - rim_w * 2, 0.011), bevel=0.002)
        _bm_box(bm_chrome, (dx + half - rim_w * 0.5, dy, dz + 0.007), (rim_w, sz - rim_w * 2, 0.011), bevel=0.002)
        # Parallel slatted stainless drain grate bars + center cross tie
        inner = sz - rim_w * 2.1
        for k in range(n_slats):
            f = (k + 0.5) / n_slats - 0.5
            _bm_box(bm_chrome, (dx + f * inner, dy, dz + 0.0085), (0.013, inner, 0.007))
        _bm_box(bm_chrome, (dx, dy, dz + 0.006), (inner, 0.018, 0.006))
        # 4 stainless hex corner bolt heads
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                _bm_cyl(bm_chrome, (dx + sx * (half - 0.018), dy + sy * (half - 0.018), dz + 0.011),
                        (dx + sx * (half - 0.018), dy + sy * (half - 0.018), dz + 0.015), 0.008, segs=6)

    # --- F) Flush Perimeter Overflow Drainage Channel Grates ("Überlaufrinne", Z = +0.002m) ---
    def _is_clear_for_overflow(gx: float, gy: float) -> bool:
        # Stay inside sun-deck bounds and clear of Sprungturm, Startblöcke, ladder, slide
        if not (24.3 <= gx <= 48.2 and -14.7 <= gy <= 14.7):
            return False
        if gy < -7.5 and abs(gx - 36.8) < 2.2:  # North roll-in throat
            return False
        if gy > 8.6 and 33.8 <= gx <= 38.4:     # Sprungturm & 1m board area
            return False
        if math.hypot(gx - 33.6, gy + 7.7) < 0.85:  # Pool ladder deck flanges
            return False
        for bx, by in ((39.6, -9.1), (34.0, -9.1), (31.55, -5.2)):
            if math.hypot(gx - bx, gy - by) < 0.65:
                return False
        return True

    # Main pool overflow grate ring ~0.58 m outside coping outer edge (= ~0.86 m outside pool contour)
    pts_ov, nrms_ov = _sample_main_pool_contour_bl(n_pts=144)
    ov_r_in, ov_r_out = 0.72, 0.94
    ov_pts_in = [(px - nix * ov_r_in, py - niy * ov_r_in) for (px, py), (nix, niy) in zip(pts_ov, nrms_ov)]
    ov_pts_out = [(px - nix * ov_r_out, py - niy * ov_r_out) for (px, py), (nix, niy) in zip(pts_ov, nrms_ov)]

    n_ov = len(pts_ov)
    for i in range(n_ov):
        j = (i + 1) % n_ov
        mx = 0.25 * (ov_pts_in[i][0] + ov_pts_in[j][0] + ov_pts_out[i][0] + ov_pts_out[j][0])
        my = 0.25 * (ov_pts_in[i][1] + ov_pts_in[j][1] + ov_pts_out[i][1] + ov_pts_out[j][1])
        if not _is_clear_for_overflow(mx, my):
            continue
        p00 = Vector((ov_pts_in[i][0], ov_pts_in[i][1], 0.0022))
        p10 = Vector((ov_pts_in[j][0], ov_pts_in[j][1], 0.0022))
        p11 = Vector((ov_pts_out[j][0], ov_pts_out[j][1], 0.0022))
        p01 = Vector((ov_pts_out[i][0], ov_pts_out[i][1], 0.0022))
        # Dark drainage trough bed
        try:
            bm_dark.faces.new((bm_dark.verts.new(p00), bm_dark.verts.new(p10), bm_dark.verts.new(p11), bm_dark.verts.new(p01)))
        except ValueError:
            pass
        # Inner & outer stainless channel frame strips
        edge_dir = (p10 - p00).normalized()
        rad_dir = (p01 - p00).normalized()
        seg_len = (p10 - p00).length
        _bm_oriented_frame_box(bm_detail, (p00 + p10) * 0.5 + rad_dir * 0.012 + Vector((0, 0, 0.0025)), edge_dir, rad_dir, Vector((0, 0, 1)), seg_len + 0.004, 0.020, 0.005)
        _bm_oriented_frame_box(bm_detail, (p01 + p11) * 0.5 - rad_dir * 0.012 + Vector((0, 0, 0.0025)), edge_dir, rad_dir, Vector((0, 0, 1)), (p11 - p01).length + 0.004, 0.020, 0.005)
        # 5 crisp closely-spaced stainless slotted grate bars per segment (~6.5 cm pitch!)
        for f_bar in (0.10, 0.30, 0.50, 0.70, 0.90):
            bi_pt = p00.lerp(p10, f_bar)
            bo_pt = p01.lerp(p11, f_bar)
            bar_mid = (bi_pt + bo_pt) * 0.5 + Vector((0, 0, 0.003))
            b_rad = (bo_pt - bi_pt).normalized()
            b_tan = Vector((0, 0, 1)).cross(b_rad).normalized()
            _bm_oriented_frame_box(bm_detail, bar_mid, b_tan, b_rad, Vector((0, 0, 1)), 0.026, (bo_pt - bi_pt).length - 0.018, 0.0055)

    # Kiddie Bowl overflow grate ring (~0.45 m outside coping -> R = 2.95..3.13 m)
    n_kov = 56
    for i in range(n_kov):
        a0 = (i / n_kov) * 2.0 * math.pi
        a1 = ((i + 1) / n_kov) * 2.0 * math.pi
        am = 0.5 * (a0 + a1)
        mx, my = kx + math.cos(am) * 3.04, ky + math.sin(am) * 3.04
        if not (24.3 <= mx <= 30.3 and -14.7 <= my <= -2.2):
            continue
        p00 = Vector((kx + math.cos(a0) * 2.95, ky + math.sin(a0) * 2.95, 0.0022))
        p10 = Vector((kx + math.cos(a1) * 2.95, ky + math.sin(a1) * 2.95, 0.0022))
        p11 = Vector((kx + math.cos(a1) * 3.13, ky + math.sin(a1) * 3.13, 0.0022))
        p01 = Vector((kx + math.cos(a0) * 3.13, ky + math.sin(a0) * 3.13, 0.0022))
        try:
            bm_dark.faces.new((bm_dark.verts.new(p00), bm_dark.verts.new(p10), bm_dark.verts.new(p11), bm_dark.verts.new(p01)))
        except ValueError:
            pass
        b_rad = Vector((math.cos(am), math.sin(am), 0.0))
        b_tan = Vector((-math.sin(am), math.cos(am), 0.0))
        _bm_oriented_frame_box(bm_detail, (p00 + p10) * 0.5 + b_rad * 0.010 + Vector((0, 0, 0.0025)), b_tan, b_rad, Vector((0, 0, 1)), (p10 - p00).length + 0.004, 0.018, 0.0055)
        _bm_oriented_frame_box(bm_detail, (p01 + p11) * 0.5 - b_rad * 0.010 + Vector((0, 0, 0.0025)), b_tan, b_rad, Vector((0, 0, 1)), (p11 - p01).length + 0.004, 0.018, 0.0055)
        for fk in (0.17, 0.50, 0.83):
            ak = a0 + (a1 - a0) * fk
            krad = Vector((math.cos(ak), math.sin(ak), 0.0))
            ktan = Vector((-math.sin(ak), math.cos(ak), 0.0))
            _bm_oriented_frame_box(bm_detail, Vector((kx + krad.x * 3.04, ky + krad.y * 3.04, 0.005)), ktan, krad, Vector((0, 0, 1)), 0.024, 0.16, 0.0055)

    # --- G) Sleek 24-Segment Curved Tubular Chrome Pool Ladder at shallow NE wall (33.6, -7.7) ---
    # Find closest point on Main Pool contour to (33.6, -7.7) for 100% flush alignment!
    best_i = min(range(len(pts_main)), key=lambda idx: math.hypot(pts_main[idx][0] - 33.6, pts_main[idx][1] + 7.7))
    lp = Vector((pts_main[best_i][0], pts_main[best_i][1], 0.0))
    ln_in = Vector((nrms_main[best_i][0], nrms_main[best_i][1], 0.0)).normalized()
    lt_tan = Vector((-ln_in.y, ln_in.x, 0.0)).normalized()

    rail_half_w = 0.27
    y_toe_lad = lp.y + ln_in.y * _pool_horiz_run_at_y_bl(lp.y)
    D_lad = _pool_depth_at_y_bl(y_toe_lad)
    ang_lad = _pool_lip_angle_at_y_bl(y_toe_lad)

    def lad_wall_d(z_val: float) -> float:
        return _pool_arc_at_depth(D_lad, ang_lad, max(0.0, -z_val))[0]

    # 24-point ergonomic swan-neck tubular rail profile in (d_in, z):
    # Starts anchored on deck behind coping (-0.42, 0.0), rises smoothly, arches over coping into basin,
    # then tracks the mellow circular transition wall (+11 cm inside plaster) down to Z = -1.22 m
    rail_prof_2d = []
    # 1. Deck vertical stem (-0.42, 0.0 -> 0.52)
    for k in range(5):
        f = k / 4.0
        rail_prof_2d.append((-0.42, 0.0 + 0.52 * f))
    # 2. Smooth semicircular swan-neck arch over coping (12 segs, center (-0.155, 0.52), radius 0.265)
    for k in range(1, 13):
        ang = math.pi * (1.0 - k / 12.0)  # pi -> 0
        d_in = -0.155 + 0.265 * math.cos(ang)
        zz = 0.52 + 0.265 * math.sin(ang)
        rail_prof_2d.append((d_in, zz))
    # 3. Curved descent following mellow shallow wall (+0.11 m offset from plaster, 0.52 -> -1.22)
    for k in range(1, 11):
        f = k / 10.0
        zz = 0.52 - 1.74 * f
        d_in = 0.11 + lad_wall_d(zz)
        rail_prof_2d.append((d_in, zz))

    for side_s in (-1.0, 1.0):
        lat = lt_tan * (side_s * rail_half_w)
        rail_pts_3d = [lp + lat + ln_in * d_in + Vector((0.0, 0.0, zz)) for d_in, zz in rail_prof_2d]
        _bm_tube_path(bm_chrome, rail_pts_3d, radius=0.023, segs=12, closed=False, cap_ends=True)

        # Bolted circular stainless deck escutcheon flange + 3 anchor bolts at (-0.42, 0.0)
        fl_c = lp + lat - ln_in * 0.42
        _bm_cyl(bm_chrome, fl_c + Vector((0, 0, 0.0)), fl_c + Vector((0, 0, 0.022)), 0.068, 0.056, segs=14)
        for bi in range(3):
            ba = (bi / 3.0) * 2.0 * math.pi
            bp = fl_c + (lt_tan * math.cos(ba) + ln_in * math.sin(ba)) * 0.048
            _bm_cyl(bm_chrome, bp + Vector((0, 0, 0.016)), bp + Vector((0, 0, 0.028)), 0.007, segs=6)

        # Rubber wall bumper pads bracing rail against curved pool wall at Z = -0.35 and Z = -1.12
        for bz in (-0.35, -1.12):
            wd = lad_wall_d(bz)
            b_rail = lp + lat + ln_in * (wd + 0.11) + Vector((0, 0, bz))
            b_wall = lp + lat + ln_in * (wd + 0.005) + Vector((0, 0, bz))
            _bm_cyl(bm_chrome, b_rail, b_rail - ln_in * 0.075, 0.015, segs=8)
            _bm_cyl(bm_dark, b_rail - ln_in * 0.075, b_wall, 0.032, 0.036, segs=10)

    # 4 Ribbed anti-slip stainless rungs + black molded rubber grip strips
    for rung_z in (-0.26, -0.54, -0.82, -1.10):
        d_r = lad_wall_d(rung_z) + 0.11
        rc = lp + ln_in * d_r + Vector((0, 0, rung_z))
        _bm_oriented_frame_box(bm_chrome, rc, lt_tan, ln_in, Vector((0, 0, 1)), rail_half_w * 2.0 - 0.02, 0.088, 0.026, bevel=0.005)
        for rib_off in (-0.022, 0.0, 0.022):
            _bm_oriented_frame_box(bm_dark, rc + ln_in * rib_off + Vector((0, 0, 0.014)), lt_tan, ln_in, Vector((0, 0, 1)), rail_half_w * 1.72, 0.012, 0.006)

    # --- H) Subtle Waterline Calcium Mineral Strip (EXACT 96-seg match to pool mesh -> ZERO Z-fighting!) ---
    # + Watertight flush deck bridge filling the 0.28m skipped-coping gap on the North roll-in throat!
    pts_96, nrms_96 = _sample_main_pool_contour_bl(n_pts=96, n_dense=384)
    bm_rollin_deck = bmesh.new()
    for i in range(96):
        j = (i + 1) % 96
        p0x, p0y = pts_96[i]
        p1x, p1y = pts_96[j]
        n0x, n0y = nrms_96[i]
        n1x, n1y = nrms_96[j]
        rb0, rb1 = _pool_rollin_blend_bl(p0x, p0y), _pool_rollin_blend_bl(p1x, p1y)
        if rb0 > 0.10 or rb1 > 0.10:
            # Flush watertight deck slab bridging pool lip (0) out to coping outer edge (-0.30m) at Z = 0.000
            r00 = bm_rollin_deck.verts.new((p0x + n0x * 0.02, p0y + n0y * 0.02, 0.000))
            r10 = bm_rollin_deck.verts.new((p1x + n1x * 0.02, p1y + n1y * 0.02, 0.000))
            r11 = bm_rollin_deck.verts.new((p1x - n1x * 0.30, p1y - n1y * 0.30, 0.000))
            r01 = bm_rollin_deck.verts.new((p0x - n0x * 0.30, p0y - n0y * 0.30, 0.000))
            try:
                bm_rollin_deck.faces.new((r00, r10, r11, r01))
            except ValueError:
                pass
            continue
        off = 0.008
        y0_toe = p0y + n0y * _pool_horiz_run_at_y_bl(p0y)
        D0_c, ang0_c = _pool_depth_at_y_bl(y0_toe), _pool_lip_angle_at_y_bl(y0_toe)
        d0_top = _pool_arc_at_depth(D0_c, ang0_c, 0.222)[0] + off
        d0_bot = _pool_arc_at_depth(D0_c, ang0_c, 0.285)[0] + off

        y1_toe = p1y + n1y * _pool_horiz_run_at_y_bl(p1y)
        D1_c, ang1_c = _pool_depth_at_y_bl(y1_toe), _pool_lip_angle_at_y_bl(y1_toe)
        d1_top = _pool_arc_at_depth(D1_c, ang1_c, 0.222)[0] + off
        d1_bot = _pool_arc_at_depth(D1_c, ang1_c, 0.285)[0] + off

        v0 = bm_calcium.verts.new((p0x + n0x * d0_top, p0y + n0y * d0_top, -0.222))
        v1 = bm_calcium.verts.new((p1x + n1x * d1_top, p1y + n1y * d1_top, -0.222))
        v2 = bm_calcium.verts.new((p1x + n1x * d1_bot, p1y + n1y * d1_bot, -0.285))
        v3 = bm_calcium.verts.new((p0x + n0x * d0_bot, p0y + n0y * d0_bot, -0.285))
        try:
            bm_calcium.faces.new((v0, v1, v2, v3))
        except ValueError:
            pass
    if len(bm_rollin_deck.faces) > 0:
        _create_obj("freibad_deck_pavers_rollin_lip", bm_rollin_deck, uv_scale=0.5, smooth=False)
    else:
        bm_rollin_deck.free()

    # --- I) Scattered Dry Autumn Leaves & Pine Needles near Deep-End Drain (non-colliding) ---
    rng_lf = random.Random(5051)
    for _ in range(52):
        rad = rng_lf.uniform(0.15, 1.55) ** 0.85 * 1.0
        ang = rng_lf.uniform(0.0, 2.0 * math.pi)
        lx = 36.8 + math.cos(ang) * rad
        ly = 5.0 + math.sin(ang) * rad
        if _pool_sdf_bl(lx, ly) > -3.4:
            continue
        lz = -_pool_depth_at_y_bl(ly) + 0.007
        yaw = rng_lf.uniform(0.0, 2.0 * math.pi)
        l_len = rng_lf.uniform(0.065, 0.125)
        l_wid = l_len * rng_lf.uniform(0.38, 0.62)
        curl = rng_lf.uniform(0.008, 0.022)
        ca, sa = math.cos(yaw), math.sin(yaw)
        # 5-vert slightly curled diamond leaf
        p_stem = Vector((lx - ca * l_len * 0.5, ly - sa * l_len * 0.5, lz))
        p_tip = Vector((lx + ca * l_len * 0.5, ly + sa * l_len * 0.5, lz + curl))
        p_l = Vector((lx - sa * l_wid * 0.5, ly + ca * l_wid * 0.5, lz + curl * 0.65))
        p_r = Vector((lx + sa * l_wid * 0.5, ly - ca * l_wid * 0.5, lz + curl * 0.65))
        try:
            bm_debris.faces.new((bm_debris.verts.new(p_stem), bm_debris.verts.new(p_r), bm_debris.verts.new(p_tip), bm_debris.verts.new(p_l)))
        except ValueError:
            pass

    _create_obj("freibad_metal_chrome_basin", bm_chrome, uv_scale=2.0, smooth=True)
    _create_obj("freibad_metal_detail_overflow", bm_detail, uv_scale=1.5, smooth=False)
    _create_obj("freibad_dark_trim_basin_mortar", bm_dark, uv_scale=1.5, smooth=False)
    _create_obj("freibad_window_glass_pool_lights", bm_glass, uv_scale=1.0, smooth=True)
    _create_obj("freibad_debris_leaf_deep", bm_debris, uv_scale=3.0, smooth=False)
    _create_obj("freibad_debris_waterline_stain", bm_calcium, uv_scale=0.5, smooth=True)
    print("[Freibad 3D] Built pool basin hardware: mortar bands, 4 lights, 2 skimmers, 6 jets, 3 grates, overflow, 24-seg ladder, leaves.")


def _build_sprungturm_and_startbloecke() -> None:
    """Build beveled board-formed concrete 1m + 3m Sprungturm (STRICTLY Z <= 2.95 m!),
    authentic 3D fulcrum wheels/axles/hinges, UV-mapped fiberglass boards, stainless guardrails,
    and 3 competition Startblöcke with backstroke grab handles."""
    bm_conc = bmesh.new()
    bm_grip = bmesh.new()
    bm_chrome = bmesh.new()
    bm_dark = bmesh.new()

    # ==========================================================================
    # A) 3m SPRUNGTURM (South deep-end deck, STRICTLY max Z <= 2.95 m!)
    # ==========================================================================
    # Stepped concrete plinth footing + main board-formed tower shaft
    _bm_box(bm_conc, (36.80, 13.15, 0.08), (2.42, 2.22, 0.16), bevel=0.018)
    _bm_box(bm_conc, (36.80, 13.15, 1.075), (2.20, 2.00, 2.15), bevel=0.025)
    # Recessed architectural shadow reveal panels on East/West tower flanks
    _bm_box(bm_dark, (35.70, 13.15, 1.08), (0.012, 1.25, 1.35))
    _bm_box(bm_dark, (37.90, 13.15, 1.08), (0.012, 1.25, 1.35))

    # Cantilevered upper 3m deck slab (Y in [10.65, 13.55], Z in [1.98, 2.16]) + twin tapered soffit corbel ribs
    _bm_box(bm_conc, (36.80, 12.10, 2.07), (1.70, 2.90, 0.18), bevel=0.018)
    for rib_x in (36.22, 37.38):
        _bm_extruded_prism_yz(
            bm_conc,
            [(12.15, 1.38), (12.15, 2.00), (10.76, 2.00), (10.76, 1.84)],
            rib_x - 0.11,
            rib_x + 0.11,
            bevel=0.012,
        )

    # Exact rideable SW concrete prism ramp up to 3m platform: (X=42.20, Z=0) -> (X=37.90, Z=2.15), Y in [12.50, 13.80]
    _bm_extruded_prism_xz(bm_conc, [(42.20, 0.0), (37.90, 0.0), (37.90, 2.15)], 12.50, 13.80, bevel=0.012)
    # Low safety curb along back (South) edge of ramp + stainless outer safety rail (capped <= 2.93 m!)
    _bm_extruded_prism_xz(bm_conc, [(42.20, 0.0), (37.90, 0.0), (37.90, 2.24), (42.20, 0.09)], 13.76, 13.86, bevel=0.008)
    ramp_posts_x = [41.70, 40.45, 39.20, 37.96]
    r_top_pts = []
    r_mid_pts = []
    for px in ramp_posts_x:
        z_surf = 2.15 * max(0.0, min(1.0, (42.20 - px) / 4.30))
        zt = min(2.92, z_surf + 0.77)
        zm = min(2.54, z_surf + 0.40)
        _bm_cyl(bm_chrome, (px, 13.81, z_surf + 0.04), (px, 13.81, zt), 0.020, segs=10)
        _bm_box(bm_chrome, (px, 13.81, z_surf + 0.07), (0.09, 0.09, 0.016))
        r_top_pts.append(Vector((px, 13.81, zt)))
        r_mid_pts.append(Vector((px, 13.81, zm)))
    _bm_tube_path(bm_chrome, r_top_pts, radius=0.022, segs=10)
    _bm_tube_path(bm_chrome, r_mid_pts, radius=0.015, segs=8)

    # 3m Fiberglass Diving Board (Y in [8.70, 11.40], Z in [2.16, 2.24], width 0.86 m — rideable + sleek!)
    _make_uv_box_diving_board(bm_grip, Vector((36.80, 10.05, 2.21)), wx=0.86, ly=2.70, hz=0.072, flip_y=False)

    # Authentic 3D Fulcrum Assembly under 3m board (rear hinge at Y=11.34, roller+wheel at Y=10.76)
    def _add_fulcrum_assembly(cx: float, y_hinge: float, y_fulc: float, z_deck: float, bw: float, wheel_side: float = +1.0):
        # Rear bolted hinge plate + pivot pin
        _bm_box(bm_chrome, (cx, y_hinge, z_deck + 0.014), (bw + 0.08, 0.16, 0.024), bevel=0.003)
        _bm_cyl(bm_chrome, (cx - bw * 0.52, y_hinge, z_deck + 0.036), (cx + bw * 0.52, y_hinge, z_deck + 0.036), 0.016, segs=10)
        for sx in (-1.0, 1.0):
            for sy in (-0.05, 0.05):
                _bm_cyl(bm_dark, (cx + sx * (bw * 0.48), y_hinge + sy, z_deck + 0.020), (cx + sx * (bw * 0.48), y_hinge + sy, z_deck + 0.032), 0.008, segs=6)

        # Cast-aluminum twin fulcrum gear-track side brackets (extending forward to roller)
        for sx in (-1.0, 1.0):
            bx = cx + sx * (bw * 0.52 + 0.045)
            _bm_box(bm_chrome, (bx, y_fulc + 0.10, z_deck + 0.045), (0.055, 0.62, 0.075), bevel=0.008)
            _bm_box(bm_chrome, (bx, y_fulc, z_deck + 0.095), (0.065, 0.16, 0.085), bevel=0.008)
            # Bolted base flange
            _bm_box(bm_dark, (bx, y_fulc + 0.10, z_deck + 0.008), (0.10, 0.66, 0.014))

        # Heavy black rubber-coated steel fulcrum roller axle supporting board underside
        _bm_cyl(bm_dark, (cx - bw * 0.51, y_fulc, z_deck + 0.025), (cx + bw * 0.51, y_fulc, z_deck + 0.025), 0.038, segs=14)
        _bm_cyl(bm_chrome, (cx - bw * 0.58, y_fulc, z_deck + 0.025), (cx + bw * 0.58, y_fulc, z_deck + 0.025), 0.018, segs=10)

        # Iconic spoked cast-aluminum / red-rimmed Duraflex adjustment hand-wheel on wheel_side!
        wx_hub = cx + wheel_side * (bw * 0.56 + 0.11)
        wc = Vector((wx_hub, y_fulc, z_deck + 0.145))
        w_rad = 0.165
        rim_pts = [wc + Vector((0.0, math.cos(k / 20.0 * 2 * math.pi) * w_rad, math.sin(k / 20.0 * 2 * math.pi) * w_rad)) for k in range(20)]
        _bm_tube_path(bm_chrome, rim_pts, radius=0.017, segs=8, closed=True)
        # 5 wheel spokes + central hub + mounting shaft into fulcrum bracket
        _bm_cyl(bm_chrome, (cx + wheel_side * (bw * 0.50), y_fulc, z_deck + 0.145), (wx_hub + wheel_side * 0.032, y_fulc, z_deck + 0.145), 0.026, segs=10)
        for sp in range(5):
            sa = (sp / 5.0) * 2.0 * math.pi
            p_end = wc + Vector((0.0, math.cos(sa) * w_rad, math.sin(sa) * w_rad))
            _bm_cyl(bm_chrome, wc, p_end, 0.011, segs=6)

    _add_fulcrum_assembly(36.80, 11.32, 10.66, 2.16, 0.86, wheel_side=-1.0)

    # 3m Twin Tubular Stainless Guardrails — EXACT top rail coordinates (X=36.02 & 37.58, Y in [10.75..13.45], Z=2.92 <= 2.95m!)
    for rx in (36.02, 37.58):
        # Top rail + mid rail + lower kick rail
        _bm_tube_path(bm_chrome, [Vector((rx, 13.45, 2.16)), Vector((rx, 13.45, 2.92)), Vector((rx, 10.75, 2.92)), Vector((rx, 10.75, 2.16))], radius=0.025, segs=12)
        _bm_cyl(bm_chrome, (rx, 13.45, 2.54), (rx, 10.75, 2.54), 0.017, segs=10)
        _bm_cyl(bm_chrome, (rx, 13.45, 2.26), (rx, 10.75, 2.26), 0.014, segs=8)
        for ry in (10.75, 11.65, 12.55, 13.45):
            if ry in (11.65, 12.55):
                _bm_cyl(bm_chrome, (rx, ry, 2.16), (rx, ry, 2.92), 0.022, segs=10)
            # Bolted square stainless base plate + 4 corner bolts
            _bm_box(bm_chrome, (rx, ry, 2.168), (0.11, 0.11, 0.014), bevel=0.002)
            for bx in (-0.036, 0.036):
                for by in (-0.036, 0.036):
                    _bm_cyl(bm_dark, (rx + bx, ry + by, 2.172), (rx + bx, ry + by, 2.182), 0.006, segs=6)
    # Rear cross safety rails at Y=13.45 (leaving SW ramp entry side clear!)
    _bm_cyl(bm_chrome, (36.02, 13.45, 2.92), (37.58, 13.45, 2.92), 0.025, segs=12)
    _bm_cyl(bm_chrome, (36.02, 13.45, 2.54), (37.58, 13.45, 2.54), 0.017, segs=10)

    # ==========================================================================
    # B) 1m SPRUNGBRETT (East side of deep end, X in [31.4..35.5], Y in [8.8..12.6])
    # ==========================================================================
    # Exact rideable East prism ramp: (X=31.40, Z=0) -> (X=34.50, Z=0.82), Y in [11.40, 12.60]
    _bm_extruded_prism_xz(bm_conc, [(31.40, 0.0), (34.50, 0.0), (34.50, 0.82)], 11.40, 12.60, bevel=0.012)
    # Beveled concrete launch pedestal + stepped base plinth
    _bm_box(bm_conc, (35.00, 12.00, 0.06), (1.16, 1.36, 0.12), bevel=0.014)
    _bm_box(bm_conc, (35.00, 12.00, 0.41), (1.00, 1.20, 0.82), bevel=0.020)

    # 1m Fiberglass Diving Board (Y in [8.80, 11.90], Z ~ 0.86 m)
    _make_uv_box_diving_board(bm_grip, Vector((34.95, 10.35, 0.865)), wx=0.78, ly=3.10, hz=0.068, flip_y=False)
    _add_fulcrum_assembly(34.95, 11.82, 11.44, 0.82, 0.78, wheel_side=-1.0)

    # Sleek curved tubular stainless side guardrail on West edge of 1m board (X = 35.40, Y in [10.85..12.48])
    _bm_tube_path(bm_chrome, [Vector((35.42, 12.48, 0.82)), Vector((35.42, 12.48, 1.62)), Vector((35.42, 10.85, 1.62)), Vector((35.42, 10.85, 0.82))], radius=0.022, segs=12)
    _bm_cyl(bm_chrome, (35.42, 12.48, 1.24), (35.42, 10.85, 1.24), 0.016, segs=8)
    _bm_cyl(bm_chrome, (35.42, 11.66, 0.82), (35.42, 11.66, 1.62), 0.019, segs=10)
    for ry in (10.85, 11.66, 12.48):
        _bm_box(bm_chrome, (35.42, ry, 0.828), (0.10, 0.10, 0.014), bevel=0.002)

    # ==========================================================================
    # C) 3 AUTHENTIC COMPETITION STARTBLÖCKE
    # ==========================================================================
    # Locations: (39.6, -9.1) facing +Y, (34.0, -9.1) facing +Y, (31.55, -5.2) facing +X
    start_blocks = [
        (39.60, -9.10, math.pi),         # faces +Y toward main pool
        (34.00, -9.10, math.pi),         # faces +Y toward main pool
        (31.55, -5.20, math.pi * 0.5),   # faces +X toward main pool
    ]
    for sx, sy, rz in start_blocks:
        # Concrete footing plinth + chamfered concrete pedestal
        _bm_box(bm_conc, (sx, sy, 0.04), (0.64, 0.64, 0.08), bevel=0.012, rot_z=rz)
        _bm_box(bm_conc, (sx, sy, 0.25), (0.50, 0.52, 0.42), bevel=0.020, rot_z=rz)
        # Stainless mounting yoke bracket
        _bm_box(bm_chrome, (sx, sy, 0.475), (0.36, 0.40, 0.045), bevel=0.005, rot_z=rz)
        # Inclined 8-deg competition launch platform with cobalt sand-grip UVs!
        _make_uv_box_diving_board(bm_grip, Vector((sx, sy, 0.525)), wx=0.60, ly=0.60, hz=0.055, flip_y=False, rot_z=rz, tilt_rad=math.radians(8.0))
        # Tubular chrome backstroke grab-handles projecting on pool-facing front!
        fwd = Vector((math.sin(rz), -math.cos(rz), 0.0))  # local -Y rotated by rz
        right = Vector((math.cos(rz), math.sin(rz), 0.0))
        base_c = Vector((sx, sy, 0.0))
        # Horizontal lower backstroke grip bar + twin curved side arms anchored to pedestal
        p_bl = base_c + fwd * 0.34 - right * 0.22 + Vector((0, 0, 0.26))
        p_br = base_c + fwd * 0.34 + right * 0.22 + Vector((0, 0, 0.26))
        p_al = base_c + fwd * 0.22 - right * 0.22 + Vector((0, 0, 0.34))
        p_ar = base_c + fwd * 0.22 + right * 0.22 + Vector((0, 0, 0.34))
        _bm_tube_path(bm_chrome, [p_al, p_bl, p_br, p_ar], radius=0.016, segs=10)
        # Side deck grip handles near top
        for side_s in (-1.0, 1.0):
            h0 = base_c + right * (side_s * 0.27) - fwd * 0.14 + Vector((0, 0, 0.48))
            h1 = base_c + right * (side_s * 0.31) - fwd * 0.14 + Vector((0, 0, 0.48))
            h2 = base_c + right * (side_s * 0.31) + fwd * 0.14 + Vector((0, 0, 0.44))
            h3 = base_c + right * (side_s * 0.27) + fwd * 0.14 + Vector((0, 0, 0.44))
            _bm_tube_path(bm_chrome, [h0, h1, h2, h3], radius=0.013, segs=8)

    _create_obj("freibad_diving_concrete_sprungturm", bm_conc, uv_scale=0.45, smooth=False)
    _create_obj("freibad_diving_grip_boards", bm_grip, uv_scale=1.0, smooth=False, keep_uvs=True)
    _create_obj("freibad_metal_chrome_sprungturm", bm_chrome, uv_scale=2.0, smooth=True)
    _create_obj("freibad_dark_trim_sprungturm", bm_dark, uv_scale=2.0, smooth=False)
    print("[Freibad 3D] Built 1m+3m Sprungturm (max Z=2.945m), fulcrum wheels, guardrails & 3 Startblöcke.")


def _build_curved_water_slide() -> None:
    """Build silky-smooth 56-segment thick curved yellow fiberglass U-trough along exact Bezier path,
    rolled grindable lips, external bolted flange ribs, curved start grab-bar + water-spray arch,
    beveled board-formed concrete launch tower & run-up ramp, and braced galvanized support columns."""
    bm_slide = bmesh.new()
    bm_conc = bmesh.new()
    bm_chrome = bmesh.new()
    bm_detail = bmesh.new()
    bm_dark = bmesh.new()

    # --- A) Beveled Board-Formed Concrete Launch Tower + Exact North Run-Up Ramp ---
    _bm_box(bm_conc, (44.40, -5.40, 0.07), (1.96, 1.82, 0.14), bevel=0.016)
    _bm_box(bm_conc, (44.40, -5.40, 0.90), (1.80, 1.65, 1.80), bevel=0.022)
    # Exact rideable North run-up prism ramp: Y in [-10.60, -6.20], Z: 0.0 -> 1.80, X in [43.70, 45.10]
    _bm_extruded_prism_yz(bm_conc, [(-10.60, 0.0), (-6.20, 0.0), (-6.20, 1.80)], 43.70, 45.10, bevel=0.012)
    # Subtle side curb cheeks on ramp outer West edge + tubular stainless safety rail (max Z = 2.66m <= 2.95m!)
    _bm_extruded_prism_yz(bm_conc, [(-10.60, 0.0), (-6.20, 0.0), (-6.20, 1.88), (-10.60, 0.08)], 45.08, 45.18, bevel=0.008)

    # Outer West tubular stainless safety rail running up ramp & along launch deck
    rail_ys = [-10.25, -8.90, -7.55, -6.22, -5.40, -4.64]
    top_pts, mid_pts = [], []
    for ry in rail_ys:
        z_s = 1.80 if ry >= -6.20 else 1.80 * max(0.0, (ry - (-10.60)) / 4.40)
        rx = 45.13 if ry < -6.20 else 45.22
        zt, zm = z_s + 0.84, z_s + 0.44
        _bm_cyl(bm_chrome, (rx, ry, z_s + 0.02), (rx, ry, zt), 0.020, segs=10)
        _bm_box(bm_chrome, (rx, ry, z_s + 0.03), (0.09, 0.09, 0.014))
        top_pts.append(Vector((rx, ry, zt)))
        mid_pts.append(Vector((rx, ry, zm)))
    _bm_tube_path(bm_chrome, top_pts, radius=0.022, segs=10)
    _bm_tube_path(bm_chrome, mid_pts, radius=0.015, segs=8)
    # Short East safety rail on launch deck side
    _bm_tube_path(bm_chrome, [Vector((43.58, -6.15, 1.80)), Vector((43.58, -6.15, 2.64)), Vector((43.58, -4.64, 2.64)), Vector((43.58, -4.64, 1.80))], radius=0.022, segs=10)
    _bm_cyl(bm_chrome, (43.58, -6.15, 2.24), (43.58, -4.64, 2.24), 0.015, segs=8)

    # --- B) 56-Segment Smooth Thick Curved Fiberglass U-Trough (Exact Bezier Path!) ---
    # Exact Blender Bezier control points (matching generate_park.py & grind_splines.json!)
    P0 = Vector((44.40, -4.60, 1.80))
    P1 = Vector((45.00, -1.60, 1.50))
    P2 = Vector((43.60, +0.55, 0.56))
    P3 = Vector((40.45, +0.20, 0.16))

    def eval_bez(t: float) -> Vector:
        u = 1.0 - t
        return (u**3) * P0 + (3 * u**2 * t) * P1 + (3 * u * t**2) * P2 + (t**3) * P3

    s_segs = 56
    pts = [eval_bez(i / s_segs) for i in range(s_segs + 1)]
    # Compute smooth horizontal right vector (rx, ry, 0) matching generate_park.py lip coords!
    # In generate_park.py: rx_u = tz_u, rz_u = -tx_u -> in Blender (X_bl=-X_u, Y_bl=-Z_u):
    # tx_bl = -tx_u, ty_bl = -tz_u -> right_bl = (-ty_bl, +tx_bl) or (+ty_bl, -tx_bl):
    # Wait: let's match EXACTLY: at t=0, tangent is (+0.6, +3.0) -> right_bl points toward +X or -X?
    # Symmetric profile means +right and -right give the EXACT same symmetrical trough!
    rights: List[Vector] = []
    tans: List[Vector] = []
    for i in range(s_segs + 1):
        i0, i1 = max(0, i - 1), min(s_segs, i + 1)
        t_v = pts[i1] - pts[i0]
        t_xy = Vector((t_v.x, t_v.y, 0.0)).normalized()
        r_xy = Vector((t_xy.y, -t_xy.x, 0.0)).normalized()
        tans.append(t_v.normalized())
        rights.append(r_xy)

    # Closed 20-point thick fiberglass U-trough cross-section with ROLLED smooth top lips!
    # Inner lip peak hits EXACTLY (±0.78, +0.36) matching grind_splines.json!
    # Ordered continuously around the closed cross-section loop:
    # Inner trough (left -> center -> right) -> rolled right lip -> outer underside (right -> center -> left) -> rolled left lip
    inner_pts = [
        (-0.78, 0.36),
        (-0.71, 0.25),
        (-0.58, 0.14),
        (-0.41, 0.065),
        (-0.21, 0.016),
        (0.00, 0.000),
        (+0.21, 0.016),
        (+0.41, 0.065),
        (+0.58, 0.14),
        (+0.71, 0.25),
        (+0.78, 0.36),
    ]
    # Rolled outer lip + smooth outer hull shell (~9.5 cm thick)
    outer_pts = [
        (+0.84, 0.382),  # rolled right top lip crest
        (+0.89, 0.345),  # rolled right outer cheek
        (+0.84, 0.22),
        (+0.68, 0.075),
        (+0.44, -0.025),
        (+0.22, -0.078),
        (0.00, -0.095),
        (-0.22, -0.078),
        (-0.44, -0.025),
        (-0.68, 0.075),
        (-0.84, 0.22),
        (-0.89, 0.345),  # rolled left outer cheek
        (-0.84, 0.382),  # rolled left top lip crest
    ]
    section = inner_pts + outer_pts
    n_sec = len(section)

    uv_layer = bm_slide.loops.layers.uv.verify()
    rings = []
    arc_len = 0.0
    arc_lens = [0.0]
    for i in range(1, s_segs + 1):
        arc_len += (pts[i] - pts[i - 1]).length
        arc_lens.append(arc_len)

    sec_u = [0.0]
    for k in range(1, n_sec):
        sec_u.append(sec_u[-1] + math.hypot(section[k][0] - section[k - 1][0], section[k][1] - section[k - 1][1]))
    sec_tot = sec_u[-1] + math.hypot(section[0][0] - section[-1][0], section[0][1] - section[-1][1])

    for i in range(s_segs + 1):
        p = pts[i]
        r_v = rights[i]
        ring = []
        for off_r, off_z in section:
            ring.append(bm_slide.verts.new(p + r_v * off_r + Vector((0.0, 0.0, off_z))))
        rings.append(ring)

    for i in range(s_segs):
        v0 = arc_lens[i] * 0.38
        v1 = arc_lens[i + 1] * 0.38
        for k in range(n_sec):
            kn = (k + 1) % n_sec
            u0 = sec_u[k] / max(sec_tot, 1e-6) * 2.0
            u1 = (sec_u[kn] if kn > 0 else sec_tot) / max(sec_tot, 1e-6) * 2.0
            f = bm_slide.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][kn], rings[i][kn]))
            for loop, uv in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                loop[uv_layer].uv = uv

    # Clean fiberglass shell thickness end-caps at launch & pool exit (bridging inner wall -> outer hull,
    # keeping the U-trough interior 100% OPEN with zero concave N-gon creases!)
    # inner_pts has 11 verts (indices 0..10), outer_pts has 13 verts (indices 11..23):
    # Pair inner[k] (k=0..10) cleanly with outer[22 - k] (approx matched across cross-section) + lip caps!
    n_in = len(inner_pts)  # 11
    for end_i in (0, s_segs):
        r = rings[end_i]
        # Bridge rolled right lip (10, 11, 12) and rolled left lip (0, 23, 22)
        cap_quads = [
            (r[10], r[11], r[12], r[9]),
            (r[0], r[1], r[22], r[23]),
        ]
        # Bridge main U-trough thickness from right cheek (9..1) to outer hull (12..22)
        for k in range(1, n_in - 2):
            oi0 = n_sec - 2 - k      # 21 down to 14
            oi1 = n_sec - 2 - (k + 1)
            cap_quads.append((r[k], r[k + 1], r[oi1], r[oi0]))
        cap_quads.append((r[9], r[12], r[13], r[8]))
        for q in cap_quads:
            try:
                f_cap = bm_slide.faces.new(q if end_i == 0 else tuple(reversed(q)))
                for loop in f_cap.loops:
                    loop[uv_layer].uv = (0.5, 0.5)
            except ValueError:
                pass

    # --- C) External Bolted Fiberglass Flange Ribs Every ~1.8m Along Curve ---
    flange_indices = [10, 20, 30, 40, 49]
    for fi in flange_indices:
        p = pts[fi]
        r_v = rights[fi]
        t_v = tans[fi]
        # Flange sweeps around outer hull (outer_pts expanded +5.5cm outward)
        fl_half = 0.036
        fl_ring_a, fl_ring_b = [], []
        fl_inner_a, fl_inner_b = [], []
        for off_r, off_z in outer_pts[1:-1]:
            n_out = Vector((off_r, off_z - 0.20)).normalized()
            in_p = p + r_v * off_r + Vector((0.0, 0.0, off_z))
            out_p = p + r_v * (off_r + n_out.x * 0.062) + Vector((0.0, 0.0, off_z + n_out.y * 0.062))
            fl_inner_a.append(bm_slide.verts.new(in_p - t_v * fl_half))
            fl_inner_b.append(bm_slide.verts.new(in_p + t_v * fl_half))
            fl_ring_a.append(bm_slide.verts.new(out_p - t_v * fl_half))
            fl_ring_b.append(bm_slide.verts.new(out_p + t_v * fl_half))
        nf = len(fl_ring_a)
        for k in range(nf - 1):
            for quad in (
                (fl_ring_a[k], fl_ring_b[k], fl_ring_b[k + 1], fl_ring_a[k + 1]),
                (fl_inner_a[k], fl_ring_a[k], fl_ring_a[k + 1], fl_inner_a[k + 1]),
                (fl_ring_b[k], fl_inner_b[k], fl_inner_b[k + 1], fl_ring_b[k + 1]),
            ):
                try:
                    f = bm_slide.faces.new(quad)
                    for loop in f.loops:
                        loop[uv_layer].uv = (0.15, 0.5)
                except ValueError:
                    pass
        # Visible stainless flange bolts clamping the rib seam
        for k in range(1, nf - 1, 2):
            off_r, off_z = outer_pts[1 + k]
            n_out = Vector((off_r, off_z - 0.20)).normalized()
            bp = p + r_v * (off_r + n_out.x * 0.042) + Vector((0.0, 0.0, off_z + n_out.y * 0.042))
            _bm_cyl(bm_chrome, bp - t_v * 0.048, bp + t_v * 0.048, 0.011, segs=6)

    # --- D) Overhead Curved Stainless Start Grab-Bar + Water-Spray Arch at Launch ---
    p_arch = pts[2]
    r_arch = rights[2]
    t_arch = tans[2]
    # Overhead curved arch spanning across launch throat (peak Z = 2.74 m <= 2.95 m!)
    arch_pts = []
    for k in range(17):
        ang = math.pi * (1.0 - k / 16.0)
        off_r = 0.88 * math.cos(ang)
        off_z = 0.34 + 0.62 * math.sin(ang)
        arch_pts.append(p_arch + r_arch * off_r + Vector((0.0, 0.0, off_z)))
    _bm_tube_path(bm_chrome, arch_pts, radius=0.024, segs=12)
    # Horizontal start grab-bar suspended slightly forward at Z = 2.48 m
    _bm_cyl(bm_chrome, p_arch - r_arch * 0.80 + Vector((0, 0, 0.64)), p_arch + r_arch * 0.80 + Vector((0, 0, 0.64)), 0.020, segs=10)
    # Chrome water supply pipe ascending West concrete launch tower into arch + 3 spray nozzles
    _bm_cyl(bm_chrome, (45.28, -4.65, 0.0), (45.28, -4.65, 2.22), 0.022, segs=10)
    _bm_cyl(bm_chrome, (45.28, -4.65, 2.22), arch_pts[1], 0.018, segs=10)
    for k in (5, 8, 11):
        _bm_cyl(bm_chrome, arch_pts[k], arch_pts[k] - Vector((0, 0, 0.055)) + t_arch * 0.03, 0.012, 0.008, segs=8)

    # --- E) 4 Galvanized Support Columns + Octagonal Concrete Footings + Bolted Flanges + Braces ---
    for ci in (9, 21, 33, 44):
        p = pts[ci]
        r_v = rights[ci]
        z_bot = p.z - 0.10
        if z_bot < 0.24:
            continue
        # Octagonal beveled concrete footing plinth resting flush on sun-deck (Z = 0..0.14)
        _bm_cyl(bm_conc, (p.x, p.y, 0.0), (p.x, p.y, 0.14), 0.26, 0.22, segs=8)
        # Bolted square galvanized base flange plate + 4 anchor bolts
        _bm_box(bm_detail, (p.x, p.y, 0.152), (0.30, 0.30, 0.020), bevel=0.003)
        for bx in (-0.11, 0.11):
            for by in (-0.11, 0.11):
                _bm_cyl(bm_chrome, (p.x + bx, p.y + by, 0.158), (p.x + bx, p.y + by, 0.180), 0.009, segs=6)
        # Main vertical galvanized steel column
        _bm_cyl(bm_detail, (p.x, p.y, 0.15), (p.x, p.y, z_bot), 0.082, segs=14)
        # Curved cradle saddle hugging underside of slide
        saddle_pts = [p + r_v * off_r + Vector((0, 0, off_z - 0.025)) for off_r, off_z in [(-0.56, 0.02), (-0.28, -0.068), (0.0, -0.096), (0.28, -0.068), (0.56, 0.02)]]
        _bm_tube_path(bm_detail, saddle_pts, radius=0.032, segs=8)
        # Twin diagonal galvanized knee braces from mid-column up to cradle shoulders!
        if z_bot > 0.62:
            z_brace = max(0.24, z_bot - 0.56)
            for sgn in (-1.0, 1.0):
                _bm_cyl(bm_detail, (p.x, p.y, z_brace), p + r_v * (sgn * 0.48) + Vector((0, 0, -0.02)), 0.028, segs=8)

    _create_obj("freibad_slide_yellow_trough", bm_slide, uv_scale=1.0, smooth=True, keep_uvs=True)
    _create_obj("freibad_diving_concrete_slide_tower", bm_conc, uv_scale=0.45, smooth=False)
    _create_obj("freibad_metal_chrome_slide", bm_chrome, uv_scale=2.0, smooth=True)
    _create_obj("freibad_metal_detail_slide_supports", bm_detail, uv_scale=1.5, smooth=True)
    _create_obj("freibad_dark_trim_slide", bm_dark, uv_scale=2.0, smooth=False)
    print("[Freibad 3D] Built 56-segment curved yellow slide, flanges, spray arch, concrete tower & braced columns.")


def _build_waldbad_kiosk_and_cabins() -> None:
    """Build ultra-detailed Waldbad Kiosk & 4 Changing Cabins at X in [46.25..48.55], Y in [-1.8..+9.6]
    STRICTLY max Z <= 2.55 m! Includes concrete plinth, weathered timber walls + 3D vertical battens,
    standing-seam corrugated roof + wood fascia + zinc gutter & downspouts, 4 louvered cabin doors,
    deep recessed Kiosk bay with interior counter/shelves, propped lift shutter on struts, scalloped
    canvas awning with brackets/arms, chalkboard menu quad, ice-cream chest & galvanized trash bin."""
    bm_conc = bmesh.new()
    bm_wood = bmesh.new()
    bm_roof = bmesh.new()
    bm_chrome = bmesh.new()
    bm_detail = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_awning = bmesh.new()
    bm_white = bmesh.new()

    x_front, x_back = 46.25, 48.55
    y_min, y_max = -1.80, 9.60
    y_mid = 0.5 * (y_min + y_max)
    b_len = y_max - y_min  # 11.40 m

    # Kiosk serving window bay bounds: Y in [1.10, 3.90], Z in [0.94, 2.02]
    ky0, ky1 = 1.10, 3.90
    kz0, kz1 = 0.94, 2.02

    # --- A) Concrete Foundation Plinth (Z = 0.0 .. 0.12) ---
    _bm_box(bm_conc, (0.5 * (x_front + x_back), y_mid, 0.06), (x_back - x_front + 0.16, b_len + 0.16, 0.12), bevel=0.015)

    # --- B) Weathered Timber Main Walls (genuinely hollow/recessed at Kiosk serving bay!) ---
    # 1. Rear solid timber wall + North & South end walls + North & South front wall sections
    _bm_box(bm_wood, (x_back - 0.12, y_mid, 1.24), (0.24, b_len, 2.24))  # Rear West wall
    _bm_box(bm_wood, (0.5 * (x_front + x_back), y_min + 0.12, 1.24), (x_back - x_front, 0.24, 2.24))  # North wall
    _bm_box(bm_wood, (0.5 * (x_front + x_back), y_max - 0.12, 1.24), (x_back - x_front, 0.24, 2.24))  # South wall
    # Front East wall split around Kiosk opening [ky0..ky1]:
    # North wing: Y in [-1.80, 1.10]
    _bm_box(bm_wood, (0.5 * (x_front + x_back), 0.5 * (y_min + ky0), 1.24), (x_back - x_front, ky0 - y_min, 2.24))
    # South wing: Y in [3.90, 9.60]
    _bm_box(bm_wood, (0.5 * (x_front + x_back), 0.5 * (ky1 + y_max), 1.24), (x_back - x_front, y_max - ky1, 2.24))
    # Below Kiosk counter: Y in [1.10, 3.90], Z in [0.12, 0.94]
    _bm_box(bm_wood, (x_front + 0.18, 0.5 * (ky0 + ky1), 0.53), (0.36, ky1 - ky0, 0.82))
    # Above Kiosk header: Y in [1.10, 3.90], Z in [2.02, 2.36]
    _bm_box(bm_wood, (x_front + 0.18, 0.5 * (ky0 + ky1), 2.19), (0.36, ky1 - ky0, 0.34))

    # --- C) Deep Recessed Kiosk Interior (Counter, Shadowed Back Wall, Shelves, Bottles) ---
    _bm_box(bm_dark, (x_front + 1.05, 0.5 * (ky0 + ky1), 1.48), (0.06, ky1 - ky0 + 0.08, 1.24))  # shadowed rear interior
    _bm_box(bm_dark, (x_front + 0.62, 0.5 * (ky0 + ky1), 2.01), (0.90, ky1 - ky0 + 0.04, 0.04))  # interior ceiling
    _bm_box(bm_wood, (x_front + 0.90, 0.5 * (ky0 + ky1), 1.32), (0.24, ky1 - ky0 - 0.14, 0.035)) # rear shelf 1
    _bm_wood_shelf2 = _bm_box(bm_wood, (x_front + 0.90, 0.5 * (ky0 + ky1), 1.66), (0.24, ky1 - ky0 - 0.14, 0.035)) # rear shelf 2
    # Interior warm bottle / snack silhouettes on shelves
    for bi in range(8):
        by = ky0 + 0.30 + bi * 0.32
        _bm_cyl(bm_glass, (x_front + 0.86, by, 1.34), (x_front + 0.86, by, 1.56), 0.036, 0.022, segs=8)
        if bi % 2 == 0:
            _bm_box(bm_white, (x_front + 0.86, by + 0.10, 1.76), (0.10, 0.14, 0.16))

    # Tiled Kiosk Serving Counter + Crisp Stainless Front Bullnose Lip
    _bm_box(bm_white, (x_front + 0.02, 0.5 * (ky0 + ky1), kz0), (0.64, ky1 - ky0 + 0.14, 0.065), bevel=0.008)
    _bm_box(bm_chrome, (x_front - 0.30, 0.5 * (ky0 + ky1), kz0), (0.032, ky1 - ky0 + 0.16, 0.070), bevel=0.006)
    # Counter support wood corbels
    for cy_cor in (ky0 + 0.25, 0.5 * (ky0 + ky1), ky1 - 0.25):
        _bm_box(bm_wood, (x_front - 0.12, cy_cor, kz0 - 0.12), (0.24, 0.06, 0.18), bevel=0.006)

    # Propped-Open Wooden Lift Shutter Hatch + Cream Painted Underside + Twin Diagonal Steel Struts!
    # Hinged at (x_front, Z = 2.02), swinging outward (-X) at ~22 deg below horizontal (stout weather hood!)
    hatch_len = 0.88
    hatch_ang = math.radians(22.0)
    hc_x = x_front - math.cos(hatch_ang) * (hatch_len * 0.5)
    hc_z = kz1 - math.sin(hatch_ang) * (hatch_len * 0.5)
    _bm_box(bm_wood, (hc_x, 0.5 * (ky0 + ky1), hc_z), (hatch_len, ky1 - ky0 - 0.08, 0.044), bevel=0.006, rot_euler=(0.0, -hatch_ang, 0.0))
    _bm_box(bm_white, (hc_x, 0.5 * (ky0 + ky1), hc_z - 0.026), (hatch_len - 0.06, ky1 - ky0 - 0.14, 0.012), rot_euler=(0.0, -hatch_ang, 0.0))
    # Twin diagonal chrome prop struts holding lift shutter open
    for sy_st in (ky0 + 0.14, ky1 - 0.14):
        p_wall = (x_front - 0.02, sy_st, kz0 + 0.12)
        p_hatch = (x_front - math.cos(hatch_ang) * 0.68, sy_st, kz1 - math.sin(hatch_ang) * 0.68)
        _bm_cyl(bm_chrome, p_wall, p_hatch, 0.014, segs=8)
        _bm_cyl(bm_chrome, (x_front - 0.01, sy_st, kz1), (x_front - 0.01, sy_st + 0.06, kz1), 0.015, segs=6)

    # --- D) 3D Vertical Timber Battens Every 0.24 m (Zero Z-Fighting, Skipping Doors & Kiosk Bay!) ---
    door_ys = [-0.20, 6.00, 7.20, 8.40]
    y_b = y_min + 0.14
    while y_b <= y_max - 0.12:
        in_kiosk = (ky0 - 0.08 <= y_b <= ky1 + 0.08)
        in_door = any(abs(y_b - dy) < 0.46 for dy in door_ys)
        in_menu = (4.16 <= y_b <= 5.44)
        if not in_kiosk and not in_door:
            if in_menu:
                # Split batten cleanly above & below menu chalkboard
                _bm_box(bm_wood, (x_front - 0.018, y_b, 0.62), (0.036, 0.034, 1.00))
                _bm_box(bm_wood, (x_front - 0.018, y_b, 2.12), (0.036, 0.034, 0.46))
            else:
                _bm_box(bm_wood, (x_front - 0.018, y_b, 1.24), (0.036, 0.034, 2.22))
        elif in_kiosk:
            _bm_box(bm_wood, (x_front - 0.018, y_b, 0.52), (0.036, 0.034, 0.78))
        y_b += 0.24

    # Battens on North & South gable ends
    x_b = x_front + 0.16
    while x_b <= x_back - 0.14:
        _bm_box(bm_wood, (x_b, y_min - 0.018, 1.24), (0.034, 0.036, 2.22))
        _bm_box(bm_wood, (x_b, y_max + 0.018, 1.24), (0.034, 0.036, 2.22))
        x_b += 0.24

    # --- E) 4 Recessed Changing Cabin Doors with Frames, Ventilation Louvers, Handles & Kickplates ---
    for dy in door_ys:
        dw, dh = 0.78, 1.88
        z_bot = 0.12
        z_mid = z_bot + dh * 0.5
        # Shadow recess backing + outer projecting timber jambs & lintel
        _bm_box(bm_dark, (x_front - 0.008, dy, z_mid), (0.020, dw + 0.04, dh + 0.04))
        _bm_box(bm_wood, (x_front - 0.032, dy - dw * 0.5 - 0.035, z_mid), (0.068, 0.070, dh + 0.10), bevel=0.006)
        _bm_box(bm_wood, (x_front - 0.032, dy + dw * 0.5 + 0.035, z_mid), (0.068, 0.070, dh + 0.10), bevel=0.006)
        _bm_box(bm_wood, (x_front - 0.032, dy, z_bot + dh + 0.04), (0.068, dw + 0.14, 0.080), bevel=0.006)
        # Clean painted cream/white cabin door leaf with paneled relief
        _bm_box(bm_white, (x_front - 0.022, dy, z_mid), (0.036, dw - 0.02, dh - 0.02), bevel=0.004)
        # 6 Angled 3D ventilation louver slats in upper door panel
        _bm_box(bm_dark, (x_front - 0.036, dy, z_bot + 1.46), (0.012, 0.46, 0.44))
        for li in range(6):
            lz = z_bot + 1.28 + li * 0.072
            _bm_box(bm_white, (x_front - 0.046, dy, lz), (0.022, 0.44, 0.046), rot_euler=(0.0, math.radians(-28.0), 0.0))
        # Stainless steel kickplate at bottom of door
        _bm_box(bm_chrome, (x_front - 0.042, dy, z_bot + 0.16), (0.008, dw - 0.06, 0.24))
        # Stainless vertical lever handle + occupied/free latch plate
        _bm_box(bm_chrome, (x_front - 0.046, dy + 0.28, z_bot + 0.96), (0.012, 0.045, 0.16))
        _bm_cyl(bm_chrome, (x_front - 0.046, dy + 0.28, z_bot + 1.00), (x_front - 0.095, dy + 0.28, z_bot + 1.00), 0.010, segs=8)
        _bm_cyl(bm_chrome, (x_front - 0.095, dy + 0.28, z_bot + 1.00), (x_front - 0.095, dy + 0.18, z_bot + 1.00), 0.010, segs=8)

    # --- F) Standing-Seam Corrugated Roof (STRICTLY Z <= 2.55 m!) + Fascia + Zinc Rain Gutter ---
    # Gently pitched roof: front East eave (X=45.92, Z=2.49), rear West eave (X=48.78, Z=2.36)
    r_x0, r_x1 = 45.92, 48.78
    r_z0, r_z1 = 2.49, 2.36
    r_y0, r_y1 = y_min - 0.30, y_max + 0.30
    roof_ang = math.atan2(r_z1 - r_z0, r_x1 - r_x0)  # slight downward tilt toward West rear
    r_w = math.hypot(r_x1 - r_x0, r_z1 - r_z0)
    r_cx, r_cz = 0.5 * (r_x0 + r_x1), 0.5 * (r_z0 + r_z1)
    # Main corrugated dark zinc roof deck (max top Z = 2.49 + 0.025 = 2.515m)
    _bm_box(bm_roof, (r_cx, y_mid, r_cz - 0.025), (r_w, r_y1 - r_y0, 0.050), rot_euler=(0.0, -roof_ang, 0.0))
    # Standing-seam raised ribs every 0.38 m along full roof length (max crest Z <= 2.545m <= 2.55m!)
    sy_r = r_y0 + 0.12
    while sy_r <= r_y1 - 0.10:
        _bm_box(bm_roof, (r_cx, sy_r, r_cz + 0.012), (r_w - 0.04, 0.028, 0.032), rot_euler=(0.0, -roof_ang, 0.0))
        sy_r += 0.38

    # Dark timber perimeter roof fascia trim boards
    _bm_box(bm_wood, (r_x0 + 0.02, y_mid, r_z0 - 0.08), (0.045, r_y1 - r_y0 + 0.04, 0.14))
    _bm_box(bm_wood, (r_x1 - 0.02, y_mid, r_z1 - 0.08), (0.045, r_y1 - r_y0 + 0.04, 0.14))
    _bm_box(bm_wood, (r_cx, r_y0 + 0.02, r_cz - 0.08), (r_w, 0.045, 0.14), rot_euler=(0.0, -roof_ang, 0.0))
    _bm_box(bm_wood, (r_cx, r_y1 - 0.02, r_cz - 0.08), (r_w, 0.045, 0.14), rot_euler=(0.0, -roof_ang, 0.0))

    # Half-round Zinc Rain Gutter along West rear eave & East front eave + 2 Downspouts
    gx_w = r_x1 + 0.055
    _bm_cyl(bm_chrome, (gx_w, r_y0 - 0.04, r_z1 - 0.06), (gx_w, r_y1 + 0.04, r_z1 - 0.06), 0.058, segs=10)
    # Front East drip flashing & gutter at North/South ends + vertical downspouts down to deck
    for dy_sp in (y_min - 0.08, y_max + 0.08):
        _bm_cyl(bm_chrome, (gx_w, dy_sp, r_z1 - 0.08), (x_back + 0.06, dy_sp, r_z1 - 0.32), 0.038, segs=10)
        _bm_cyl(bm_chrome, (x_back + 0.06, dy_sp, r_z1 - 0.32), (x_back + 0.06, dy_sp, 0.08), 0.038, segs=10)
        _bm_cyl(bm_chrome, (x_back + 0.06, dy_sp, 0.08), (x_back + 0.18, dy_sp, 0.02), 0.038, segs=8)
        for cz in (0.65, 1.45):
            _bm_box(bm_chrome, (x_back + 0.02, dy_sp, cz), (0.10, 0.09, 0.024))

    # --- G) Softly Curved Scalloped Fabric Awning (pool_awning_canvas) + Brackets & Tension Arms ---
    aw_y0, aw_y1 = -1.15, 6.05
    aw_x_wall, aw_x_out = x_front - 0.02, 44.74
    aw_z_wall, aw_z_out = 2.34, 1.94
    uv_aw = bm_awning.loops.layers.uv.verify()

    nx_aw, ny_aw = 10, 48
    grid_top, grid_bot = [], []
    aw_thick = 0.014
    for iy in range(ny_aw + 1):
        fy = iy / ny_aw
        wy = aw_y0 + (aw_y1 - aw_y0) * fy
        row_t, row_b = [], []
        for ix in range(nx_aw + 1):
            fx = ix / nx_aw
            wx = aw_x_wall + (aw_x_out - aw_x_wall) * fx
            # Natural fabric catenary sag + gentle subtle billow
            sag = -0.055 * math.sin(math.pi * fx)
            ripple = 0.008 * math.sin(fy * 18.0 * math.pi) * (fx ** 1.4)
            wz = aw_z_wall + (aw_z_out - aw_z_wall) * fx + sag + ripple
            row_t.append(bm_awning.verts.new((wx, wy, wz)))
            row_b.append(bm_awning.verts.new((wx, wy, wz - aw_thick)))
        grid_top.append(row_t)
        grid_bot.append(row_b)

    # UV tiling: U runs along Y (stripes perpendicular to wall!), V runs from wall to front edge
    tile_u = (aw_y1 - aw_y0) / 1.80
    for iy in range(ny_aw):
        u0, u1 = (iy / ny_aw) * tile_u, ((iy + 1) / ny_aw) * tile_u
        for ix in range(nx_aw):
            v0, v1 = ix / nx_aw, (ix + 1) / nx_aw
            ft = bm_awning.faces.new((grid_top[iy][ix], grid_top[iy + 1][ix], grid_top[iy + 1][ix + 1], grid_top[iy][ix + 1]))
            for loop, uv in zip(ft.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                loop[uv_aw].uv = uv
            fb = bm_awning.faces.new((grid_bot[iy][ix], grid_bot[iy][ix + 1], grid_bot[iy + 1][ix + 1], grid_bot[iy + 1][ix]))
            for loop, uv in zip(fb.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                loop[uv_aw].uv = uv

    # Wavy Scalloped Front Valance Apron hanging down ~15 cm at front edge (aw_x_out)
    val_top, val_bot = [], []
    val_top_b, val_bot_b = [], []
    for iy in range(ny_aw + 1):
        fy = iy / ny_aw
        wy = aw_y0 + (aw_y1 - aw_y0) * fy
        # Scallop waves (24 half-circle loops along 7.2 m = 30 cm per scallop!)
        scallop = abs(math.sin(fy * 24.0 * math.pi))
        drop = 0.095 + 0.065 * (scallop ** 0.65)
        zt = grid_top[iy][nx_aw].co.z
        val_top.append(bm_awning.verts.new((aw_x_out, wy, zt)))
        val_bot.append(bm_awning.verts.new((aw_x_out, wy, zt - drop)))
        val_top_b.append(bm_awning.verts.new((aw_x_out + 0.012, wy, zt)))
        val_bot_b.append(bm_awning.verts.new((aw_x_out + 0.012, wy, zt - drop)))
    for iy in range(ny_aw):
        u0, u1 = (iy / ny_aw) * tile_u, ((iy + 1) / ny_aw) * tile_u
        f1 = bm_awning.faces.new((val_top[iy], val_bot[iy], val_bot[iy + 1], val_top[iy + 1]))
        for loop, uv in zip(f1.loops, [(u0, 0.85), (u0, 1.0), (u1, 1.0), (u1, 0.85)]):
            loop[uv_aw].uv = uv
        f2 = bm_awning.faces.new((val_top_b[iy], val_top_b[iy + 1], val_bot_b[iy + 1], val_bot_b[iy]))
        for loop, uv in zip(f2.loops, [(u0, 0.85), (u1, 0.85), (u1, 1.0), (u0, 1.0)]):
            loop[uv_aw].uv = uv

    # Steel Awning Roller Hood, Front Tension Bar, Wall Brackets & Articulated Folding Arms!
    _bm_cyl(bm_detail, (aw_x_wall - 0.03, aw_y0 - 0.04, aw_z_wall - 0.02), (aw_x_wall - 0.03, aw_y1 + 0.04, aw_z_wall - 0.02), 0.038, segs=10)
    _bm_cyl(bm_detail, (aw_x_out + 0.02, aw_y0, aw_z_out - 0.02), (aw_x_out + 0.02, aw_y1, aw_z_out - 0.02), 0.022, segs=10)
    for ay_arm in (aw_y0 + 0.25, 1.00, 4.00, aw_y1 - 0.25):
        # Wall mounting bracket plate
        _bm_box(bm_detail, (x_front - 0.04, ay_arm, 2.08), (0.06, 0.08, 0.28), bevel=0.004)
        # Diagonal articulated tension arm strut from wall bracket to front awning bar
        elbow = Vector((x_front - 0.85, ay_arm + 0.14, 1.98))
        _bm_cyl(bm_chrome, (x_front - 0.06, ay_arm, 2.02), elbow, 0.018, segs=8)
        _bm_cyl(bm_chrome, elbow, (aw_x_out + 0.04, ay_arm, aw_z_out - 0.02), 0.016, segs=8)
        _bm_cyl(bm_detail, (x_front - 0.06, ay_arm, 2.30), (aw_x_out + 0.02, ay_arm, aw_z_out - 0.01), 0.015, segs=8)

    # --- H) Retro Chalkboard Menu Quad + Beveled Teak Frame (facing -X toward pool!) ---
    # Placed cleanly between Kiosk window (Y=3.90) and Cabin Door #2 (Y=6.00) -> Y in [4.20, 5.40], Z in [1.16, 1.76]
    m_x = x_front - 0.032
    _bm_box(bm_wood, (m_x + 0.012, 4.80, 1.46), (0.032, 1.24, 0.64), bevel=0.006)
    # Quad facing -X (normal = (-1, 0, 0)): standing at X<m_x looking +X, left is -Y (4.20), right is +Y (5.40)!
    # Wait: verify! If camera is at X=40 looking +X (toward Kiosk at X=46.25), forward=(+1,0,0), up=(0,0,1),
    # screen-right = cross(fwd, up) = (1,0,0) x (0,0,1) = (0, -1, 0) = -Y!!
    # WHOA! Let's verify that!
    # cross((1, 0, 0), (0, 0, 1)) = (0*1 - 0*0, 0*0 - 1*1, 1*0 - 0*0) = (0, -1, 0)!!
    # So when looking +X toward the Kiosk, LEFT on screen is +Y (5.40), RIGHT on screen is -Y (4.20)!!
    # THANK GOODNESS WE CHECKED THE RIGHT-HAND RULE!
    # Bottom-Left (u=0, v=0) = (m_x - 0.008, +5.38, 1.17)
    # Bottom-Right (u=1, v=0) = (m_x - 0.008, +4.22, 1.17)
    # Top-Right (u=1, v=1)    = (m_x - 0.008, +4.22, 1.75)
    # Top-Left (u=0, v=1)     = (m_x - 0.008, +5.38, 1.75)
    # Check face normal: (BR - BL) x (TL - BL) = (0, -1.16, 0) x (0, 0, +0.58) = (-0.67, 0, 0) -> faces -X (OUTWARD toward pool)!!
    _make_uv_quad_obj(
        "freibad_kiosk_menu",
        Vector((m_x - 0.009, 5.38, 1.17)),
        Vector((m_x - 0.009, 4.22, 1.17)),
        Vector((m_x - 0.009, 4.22, 1.75)),
        Vector((m_x - 0.009, 5.38, 1.75)),
    )

    # --- I) Retro Ice-Cream Chest ("Eistruhe") beside Kiosk (X in [45.52, 46.16], Y in [0.10, 0.96]) ---
    ix, iy = 45.84, 0.53
    _bm_box(bm_white, (ix, iy, 0.42), (0.64, 0.88, 0.78), bevel=0.014)
    # Rubber caster feet
    for fx in (-0.24, 0.24):
        for fy in (-0.34, 0.34):
            _bm_cyl(bm_dark, (ix + fx, iy + fy, 0.0), (ix + fx, iy + fy, 0.045), 0.028, segs=8)
    # Stainless trim collar + gently angled sliding glass top lid + chrome handles
    _bm_box(bm_chrome, (ix, iy, 0.825), (0.67, 0.91, 0.045), bevel=0.006)
    _bm_box(bm_dark, (ix, iy, 0.81), (0.58, 0.82, 0.02))
    _bm_box(bm_glass, (ix, iy, 0.848), (0.56, 0.80, 0.016))
    _bm_box(bm_chrome, (ix, iy, 0.858), (0.58, 0.025, 0.014))  # center lid divider rail
    # Front lower compressor louver grille
    for gl_z in (0.14, 0.19, 0.24, 0.29):
        _bm_box(bm_dark, (ix - 0.322, iy, gl_z), (0.012, 0.56, 0.020))

    # --- J) Galvanized Poolside Trash Bin beside Kiosk (X = 45.76, Y = 4.55) ---
    tx, ty = 45.76, 4.55
    _bm_cyl(bm_detail, (tx, ty, 0.0), (tx, ty, 0.80), 0.032, segs=10)        # steel mounting post
    _bm_cyl(bm_detail, (tx, ty, 0.0), (tx, ty, 0.025), 0.11, 0.09, segs=10)  # bolted deck plate
    _bm_cyl(bm_detail, (tx - 0.14, ty, 0.24), (tx - 0.14, ty, 0.72), 0.175, 0.195, segs=16)  # galvanized drum
    _bm_cyl(bm_dark, (tx - 0.14, ty, 0.71), (tx - 0.14, ty, 0.74), 0.182, segs=16)           # dark interior drop
    _bm_cyl(bm_detail, (tx - 0.14, ty, 0.82), (tx - 0.14, ty, 0.89), 0.21, 0.06, segs=16)    # rain hood cone lid
    for p_ang in (0.0, math.pi):
        _bm_cyl(bm_detail, (tx - 0.14 + math.cos(p_ang) * 0.18, ty + math.sin(p_ang) * 0.18, 0.70),
                (tx - 0.14 + math.cos(p_ang) * 0.18, ty + math.sin(p_ang) * 0.18, 0.83), 0.012, segs=6)

    _create_obj("freibad_diving_concrete_kiosk_plinth", bm_conc, uv_scale=0.5, smooth=False)
    _create_obj("freibad_cabin_wood_kiosk", bm_wood, uv_scale=0.55, smooth=False)
    _create_obj("freibad_kiosk_roof_standing_seam", bm_roof, uv_scale=0.6, smooth=False)
    _create_obj("freibad_metal_chrome_kiosk", bm_chrome, uv_scale=2.0, smooth=True)
    _create_obj("freibad_metal_detail_kiosk", bm_detail, uv_scale=1.5, smooth=True)
    _create_obj("freibad_dark_trim_kiosk", bm_dark, uv_scale=1.5, smooth=False)
    _create_obj("freibad_window_glass_kiosk", bm_glass, uv_scale=1.0, smooth=True)
    _create_obj("freibad_awning_canvas_kiosk", bm_awning, uv_scale=1.0, smooth=True, keep_uvs=True)
    _create_obj("freibad_white_enamel_kiosk", bm_white, uv_scale=1.0, smooth=False)
    print("[Freibad 3D] Built Waldbad Kiosk & 4 Changing Cabins (max Z=2.54m), scalloped awning, menu, ice-cream chest & bin.")


def _build_lifeguard_shower_and_props() -> None:
    """Build tapered A-frame Lifeguard Chair with 3D torus lifebuoy + braided rope,
    outdoor chrome shower with stone splash basin, 2 slatted poolside benches, 2 folding striped
    sun loungers, hidden WALDBAD BOCKENEM enamel sign, and 2 poolside depth stencil decals."""
    bm_wood = bmesh.new()
    bm_chrome = bmesh.new()
    bm_detail = bmesh.new()
    bm_dark = bmesh.new()
    bm_coping = bmesh.new()
    bm_awning = bmesh.new()
    bm_lb_red = bmesh.new()
    bm_lb_wht = bmesh.new()
    bm_rope = bmesh.new()

    # ==========================================================================
    # A) LIFEGUARD CHAIR at (X = 43.8, Y = +7.6), facing East (-X) over Deep End
    # ==========================================================================
    lgx, lgy = 43.80, 7.60
    h_seat = 1.72
    # 4 tapered A-frame legs (wider footprint at deck -> tighter frame under seat)
    leg_bot = [
        Vector((lgx - 0.44, lgy - 0.42, 0.02)),  # front-North (East side)
        Vector((lgx - 0.44, lgy + 0.42, 0.02)),  # front-South
        Vector((lgx + 0.44, lgy - 0.42, 0.02)),  # rear-North
        Vector((lgx + 0.44, lgy + 0.42, 0.02)),  # rear-South
    ]
    leg_top = [
        Vector((lgx - 0.30, lgy - 0.32, h_seat)),
        Vector((lgx - 0.30, lgy + 0.32, h_seat)),
        Vector((lgx + 0.32, lgy - 0.32, h_seat)),
        Vector((lgx + 0.32, lgy + 0.32, h_seat)),
    ]
    for p0, p1 in zip(leg_bot, leg_top):
        _bm_cyl(bm_detail, p0, p1, 0.028, segs=10)
        _bm_cyl(bm_dark, p0 - Vector((0, 0, 0.02)), p0 + Vector((0, 0, 0.03)), 0.036, segs=10)  # rubber feet

    # Horizontal perimeter frame ties + diagonal X-bracing on North, South & Rear (West) faces!
    for fz in (0.38, 1.05, 1.66):
        t = fz / h_seat
        pts_z = [leg_bot[i].lerp(leg_top[i], t) for i in range(4)]
        _bm_cyl(bm_detail, pts_z[0], pts_z[2], 0.018, segs=8)  # North tie
        _bm_cyl(bm_detail, pts_z[1], pts_z[3], 0.018, segs=8)  # South tie
        _bm_cyl(bm_detail, pts_z[2], pts_z[3], 0.018, segs=8)  # Rear tie
        if fz > 1.5:
            _bm_cyl(bm_detail, pts_z[0], pts_z[1], 0.020, segs=8)  # Front top tie

    # Diagonal X-bracing rods
    for (a, b, c, d) in ((0, 2, 2, 0), (1, 3, 3, 1), (2, 3, 3, 2)):
        pa0, pb0 = leg_bot[a].lerp(leg_top[a], 0.22), leg_bot[b].lerp(leg_top[b], 0.22)
        pa1, pb1 = leg_bot[a].lerp(leg_top[a], 0.94), leg_bot[b].lerp(leg_top[b], 0.94)
        _bm_cyl(bm_detail, pa0, pb1, 0.012, segs=6)
        _bm_cyl(bm_detail, pb0, pa1, 0.012, segs=6)

    # 4-Rung Front Access Ladder (facing East / -X) + wooden slatted footrest
    for ri in range(4):
        frac = 0.20 + ri * 0.20
        p_l = leg_bot[0].lerp(leg_top[0], frac)
        p_r = leg_bot[1].lerp(leg_top[1], frac)
        _bm_cyl(bm_chrome, p_l, p_r, 0.018, segs=8)
        _bm_box(bm_wood, (0.5 * (p_l.x + p_r.x) - 0.02, lgy, p_l.z + 0.016), (0.085, (p_r - p_l).length - 0.04, 0.022), bevel=0.004)
    # Projecting footrest slat at Z = 1.24 m
    _bm_box(bm_wood, (lgx - 0.46, lgy, 1.24), (0.20, 0.68, 0.032), bevel=0.005)
    for sy in (-0.28, 0.28):
        _bm_cyl(bm_detail, (lgx - 0.36, lgy + sy, 1.05), (lgx - 0.52, lgy + sy, 1.23), 0.014, segs=6)

    # Slatted Wooden Seat + Angled Slatted Backrest (max Z = 2.46m <= 2.55m!) + Curved Armrests
    for si in range(6):
        sx = lgx - 0.28 + si * 0.115
        _bm_box(bm_wood, (sx, lgy, h_seat + 0.025), (0.095, 0.68, 0.032), bevel=0.005)
    # Angled backrest posts (tilting slightly back +X by 12 deg)
    bk_tilt = math.radians(12.0)
    for sy in (-0.30, 0.30):
        _bm_cyl(bm_detail, (lgx + 0.30, lgy + sy, h_seat), (lgx + 0.30 + math.sin(bk_tilt) * 0.72, lgy + sy, h_seat + math.cos(bk_tilt) * 0.72), 0.020, segs=8)
        # Armrests
        _bm_cyl(bm_detail, (lgx - 0.26, lgy + sy, h_seat), (lgx - 0.26, lgy + sy, h_seat + 0.26), 0.016, segs=8)
        _bm_box(bm_wood, (lgx + 0.03, lgy + sy, h_seat + 0.27), (0.64, 0.075, 0.030), bevel=0.006)
    # 5 horizontal slatted backrest planks
    for bi in range(5):
        bh = 0.16 + bi * 0.13
        bx = lgx + 0.30 + math.sin(bk_tilt) * bh
        bz = h_seat + math.cos(bk_tilt) * bh
        _bm_box(bm_wood, (bx, lgy, bz), (0.030, 0.66, 0.095), bevel=0.005, rot_euler=(0.0, bk_tilt, 0.0))

    # Stainless Rescue-Pole Shepherd's-Crook Hook hanging on South side of lifeguard chair
    _bm_cyl(bm_chrome, (lgx + 0.12, lgy + 0.42, 0.14), (lgx + 0.12, lgy + 0.42, 2.18), 0.015, segs=8)
    hook_pts = [Vector((lgx + 0.12, lgy + 0.42 + math.sin(a) * 0.18, 2.28 + math.cos(a) * 0.14)) for a in np.linspace(-0.2, 4.4, 14)]
    _bm_tube_path(bm_chrome, hook_pts, radius=0.011, segs=8)

    # Smooth 3D Torus Red-and-White Lifebuoy Ring + Braided Grab Rope mounted on North side of chair!
    lb_c = Vector((lgx - 0.02, lgy - 0.44, 1.18))
    R_maj, r_min = 0.29, 0.062
    n_maj, n_min = 24, 12
    # Torus lying in XZ plane facing -Y (easily visible from overview & deep-end cameras!)
    for i in range(n_maj):
        a0 = (i / n_maj) * 2.0 * math.pi
        a1 = ((i + 1) / n_maj) * 2.0 * math.pi
        # 4 alternating red & white quadrants (6 segs per quadrant -> 3 red / 3 white bands = 8 stripes!)
        target_bm = bm_lb_red if ((i // 3) % 2 == 0) else bm_lb_wht
        ring0, ring1 = [], []
        for j in range(n_min):
            b = (j / n_min) * 2.0 * math.pi
            cb, sb = math.cos(b), math.sin(b)
            for a, r_list in ((a0, ring0), (a1, ring1)):
                ca, sa = math.cos(a), math.sin(a)
                rr = R_maj + r_min * cb
                r_list.append(target_bm.verts.new(lb_c + Vector((ca * rr, sb * r_min, sa * rr))))
        for j in range(n_min):
            jn = (j + 1) % n_min
            target_bm.faces.new((ring0[j], ring1[j], ring1[jn], ring0[jn]))

    # 4 White Canvas Strap Bands + Gracefully Scalloped Braided White Grab Rope around Lifebuoy!
    rope_pts = []
    for k in range(32):
        ang = (k / 32.0) * 2.0 * math.pi
        # Festoon loop outward between the 4 strap anchor angles (0, pi/2, pi, 3pi/2)
        loop_sag = abs(math.sin(ang * 2.0)) * 0.065
        rr = R_maj + r_min + 0.010 + loop_sag
        rope_pts.append(lb_c + Vector((math.cos(ang) * rr, -0.025, math.sin(ang) * rr)))
    _bm_tube_path(bm_rope, rope_pts, radius=0.011, segs=8, closed=True)
    for k in range(4):
        ang = (k / 4.0) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        band_c = lb_c + Vector((ca * R_maj, 0.0, sa * R_maj))
        _bm_box(bm_rope, band_c, (0.036, r_min * 2.15, 0.036), rot_euler=(0.0, -ang, 0.0))

    # ==========================================================================
    # B) OUTDOOR CHROME SHOWER at (X = 45.2, Y = -2.4)
    # ==========================================================================
    shx, shy = 45.20, -2.40
    # Octagonal beveled stone splash basin rim (R = 0.56 m) + dark recessed floor + slatted stainless drain
    n_bas = 12
    r_bi, r_bo = 0.44, 0.58
    for i in range(n_bas):
        a0 = (i / n_bas) * 2.0 * math.pi
        a1 = ((i + 1) / n_bas) * 2.0 * math.pi
        am = 0.5 * (a0 + a1)
        seg_l = 2.0 * r_bo * math.sin(math.pi / n_bas) + 0.02
        _bm_box(bm_coping, (shx + math.cos(am) * 0.51, shy + math.sin(am) * 0.51, 0.032), (0.14, seg_l, 0.064), bevel=0.010, rot_z=am)
    _bm_cyl(bm_dark, (shx, shy, 0.002), (shx, shy, 0.014), r_bi, segs=16)
    # Circular radial slatted stainless drain grate at center of splash basin
    _bm_cyl(bm_chrome, (shx, shy, 0.012), (shx, shy, 0.020), 0.14, segs=16)
    _bm_cyl(bm_dark, (shx, shy, 0.018), (shx, shy, 0.021), 0.115, segs=16)
    for si in range(5):
        off = -0.08 + si * 0.04
        _bm_box(bm_chrome, (shx + off, shy, 0.022), (0.012, 0.21, 0.006))

    # Curved 16-segment chrome swan-neck shower riser + bolted floor flange + push-button valve + flared head
    _bm_cyl(bm_chrome, (shx + 0.28, shy, 0.01), (shx + 0.28, shy, 0.045), 0.095, 0.075, segs=14)
    sh_pts = [Vector((shx + 0.28, shy, z)) for z in np.linspace(0.03, 2.06, 8)]
    # Smooth swan-neck arc curving East (-X) over basin center
    for k in range(1, 11):
        ang = (k / 10.0) * math.pi * 0.85
        rx = shx + 0.06 + 0.22 * math.cos(ang)
        rz = 2.06 + 0.24 * math.sin(ang)
        sh_pts.append(Vector((rx, shy, rz)))
    _bm_tube_path(bm_chrome, sh_pts, radius=0.028, segs=12)
    # Flared bell chrome showerhead + dark perforated spray face
    head_p = sh_pts[-1]
    _bm_cyl(bm_chrome, head_p + Vector((0.02, 0, 0.04)), head_p - Vector((0.05, 0, 0.07)), 0.026, 0.082, segs=16)
    _bm_cyl(bm_dark, head_p - Vector((0.048, 0, 0.068)), head_p - Vector((0.056, 0, 0.078)), 0.074, segs=16)
    # Timed chrome push-button valve at Z = 1.18 m + lower foot-rinse tap at Z = 0.42 m
    _bm_cyl(bm_chrome, (shx + 0.28, shy, 1.18), (shx + 0.16, shy, 1.18), 0.024, 0.018, segs=10)
    _bm_cyl(bm_chrome, (shx + 0.16, shy, 1.18), (shx + 0.13, shy, 1.18), 0.028, segs=10)
    _bm_cyl(bm_chrome, (shx + 0.28, shy, 0.42), (shx + 0.14, shy, 0.42), 0.015, segs=8)
    _bm_cyl(bm_chrome, (shx + 0.14, shy, 0.42), (shx + 0.14, shy, 0.35), 0.012, segs=8)

    # ==========================================================================
    # C) 2 SLATTED WOODEN POOLSIDE BENCHES
    # ==========================================================================
    def _add_poolside_bench(bx: float, by: float, rot_z: float):
        # Local +X = back, -X = front facing pool, Y = bench length (2.20 m)
        mat = Matrix.Translation((bx, by, 0.0)) @ Matrix.Rotation(rot_z, 4, 'Z')
        b_len = 2.20
        # 5 beveled teak seat slats
        for si in range(5):
            lx = -0.20 + si * 0.10
            p = mat @ Vector((lx, 0.0, 0.45))
            _bm_box(bm_wood, p, (0.080, b_len, 0.032), bevel=0.005, rot_z=rot_z)
        # 3 angled backrest slats
        for bi in range(3):
            lx = 0.24 + bi * 0.035
            lz = 0.62 + bi * 0.11
            p = mat @ Vector((lx, 0.0, lz))
            _bm_box(bm_wood, p, (0.030, b_len, 0.088), bevel=0.005, rot_euler=(0.0, math.radians(16.0), rot_z))
        # 3 galvanized steel structural frame legs & backrest uprights + armrests
        for ly in (-0.86, 0.0, 0.86):
            p_fl = mat @ Vector((-0.20, ly, 0.0))
            p_ft = mat @ Vector((-0.20, ly, 0.44))
            p_bl = mat @ Vector((0.20, ly, 0.0))
            p_bt = mat @ Vector((0.20, ly, 0.44))
            p_top = mat @ Vector((0.32, ly, 0.88))
            _bm_cyl(bm_detail, p_fl, p_ft, 0.022, segs=8)
            _bm_cyl(bm_detail, p_bl, p_bt, 0.022, segs=8)
            _bm_cyl(bm_detail, p_ft, p_bt, 0.020, segs=8)
            _bm_cyl(bm_detail, p_bt, p_top, 0.019, segs=8)
            if abs(ly) > 0.5:
                p_af = mat @ Vector((-0.20, ly, 0.62))
                p_ab = mat @ Vector((0.24, ly, 0.62))
                _bm_tube_path(bm_detail, [p_ft, p_af, p_ab], radius=0.016, segs=8)

    _add_poolside_bench(44.60, 10.20, 0.0)              # Bench 1: West deep-end deck facing East (-X)
    _add_poolside_bench(27.20, -12.60, math.pi * 0.5)   # Bench 2: North Kiddie-deck facing South (+Y)

    # ==========================================================================
    # D) 2 FOLDING STRIPED SUN LOUNGERS ("Sonnenliegen", NW Sun-Deck Margin!)
    # ==========================================================================
    def _add_sun_lounger(lx: float, ly: float, rot_z: float):
        # Local X = length (-0.95 foot -> +0.95 head), Y = width (0.68 m)
        mat = Matrix.Translation((lx, ly, 0.0)) @ Matrix.Rotation(rot_z, 4, 'Z')
        hw = 0.34
        # Anodized tubular frame + 3 folding U-legs
        for sgn in (-1.0, 1.0):
            y_s = sgn * hw
            p_foot = mat @ Vector((-0.90, y_s, 0.32))
            p_hinge = mat @ Vector((0.26, y_s, 0.32))
            p_head = mat @ Vector((0.86, y_s, 0.72))
            _bm_tube_path(bm_chrome, [p_foot, p_hinge, p_head], radius=0.015, segs=8)
            # Folding legs touching deck at Z=0.01
            for gx in (-0.72, 0.16, 0.68):
                _bm_cyl(bm_chrome, mat @ Vector((gx, y_s, 0.32 if gx < 0.3 else 0.54)), mat @ Vector((gx - 0.06, y_s, 0.01)), 0.013, segs=8)
        for gx in (-0.78, 0.10, 0.62):
            _bm_cyl(bm_chrome, mat @ Vector((gx, -hw, 0.02)), mat @ Vector((gx, +hw, 0.02)), 0.013, segs=8)
        _bm_cyl(bm_chrome, mat @ Vector((-0.90, -hw, 0.32)), mat @ Vector((-0.90, +hw, 0.32)), 0.015, segs=8)
        _bm_cyl(bm_chrome, mat @ Vector((0.86, -hw, 0.72)), mat @ Vector((0.86, +hw, 0.72)), 0.015, segs=8)

        # Striped canvas sling (flat bed + reclined backrest + rolled headrest pillow)
        uv_l = bm_awning.loops.layers.uv.verify()
        def _add_sling_panel(x0, z0, x1, z1, v_u0, v_u1):
            c00 = mat @ Vector((x0, -hw + 0.02, z0 + 0.018))
            c10 = mat @ Vector((x0, +hw - 0.02, z0 + 0.018))
            c11 = mat @ Vector((x1, +hw - 0.02, z1 + 0.018))
            c01 = mat @ Vector((x1, -hw + 0.02, z1 + 0.018))
            v = [bm_awning.verts.new(c) for c in (c00, c10, c11, c01)]
            f = bm_awning.faces.new(v)
            for loop, uv in zip(f.loops, [(0.0, v_u0), (0.65, v_u0), (0.65, v_u1), (0.0, v_u1)]):
                loop[uv_l].uv = uv
            # Underside
            b_v = [bm_awning.verts.new(c - Vector((0, 0, 0.024))) for c in (c00, c01, c11, c10)]
            f2 = bm_awning.faces.new(b_v)
            for loop, uv in zip(f2.loops, [(0.0, v_u0), (0.0, v_u1), (0.65, v_u1), (0.65, v_u0)]):
                loop[uv_l].uv = uv

        _add_sling_panel(-0.88, 0.32, 0.25, 0.32, 0.0, 0.65)
        _add_sling_panel(0.25, 0.32, 0.85, 0.72, 0.65, 1.0)
        # Rolled headrest cushion
        _bm_cyl(bm_awning, mat @ Vector((0.72, -hw + 0.06, 0.68)), mat @ Vector((0.72, +hw - 0.06, 0.68)), 0.055, segs=10)

    _add_sun_lounger(46.75, -11.40, math.radians(-14.0))
    _add_sun_lounger(46.85, -13.10, math.radians(10.0))

    # ==========================================================================
    # E) HIDDEN "WALDBAD BOCKENEM" ENAMELED SIGN at (X = 24.16, Y = +7.20)
    # ==========================================================================
    # Mounted ONLY on the +X (hidden Freibad) side of the S-bend privacy baffle!
    sx_s, sy_s = 24.16, 7.20
    for py in (sy_s - 0.46, sy_s + 0.46):
        _bm_cyl(bm_dark, (sx_s, py, -0.02), (sx_s, py, 1.66), 0.026, segs=10)
        _bm_cyl(bm_chrome, (sx_s, py, 1.65), (sx_s, py, 1.69), 0.030, 0.015, segs=10)  # domed post cap
        _bm_cyl(bm_detail, (sx_s, py, 0.0), (sx_s, py, 0.03), 0.068, segs=10)          # base flange
    # Beveled steel sign backing plate (1.14 m wide x 0.57 m tall)
    _bm_box(bm_dark, (sx_s + 0.022, sy_s, 1.34), (0.022, 1.14, 0.57), bevel=0.004)
    # Enamel sign graphic quad facing +X (toward Freibad pool deck!):
    # Standing at X=28 looking -X toward sign at X=24.16: fwd=(-1,0,0), up=(0,0,1)
    # screen-right = cross((-1,0,0), (0,0,1)) = (0, +1, 0) = +Y!
    # So BL=(sx+0.037, sy-0.56, 1.06), BR=(sx+0.037, sy+0.56, 1.06), TR=(sx+0.037, sy+0.56, 1.62), TL=(sx+0.037, sy-0.56, 1.62)
    # Check normal: (BR-BL)x(TL-BL) = (0,+1.12,0) x (0,0,+0.56) = (+0.63, 0, 0) -> faces +X (toward pool)!!
    _make_uv_quad_obj(
        "freibad_sign_waldbad",
        Vector((sx_s + 0.037, sy_s - 0.56, 1.06)),
        Vector((sx_s + 0.037, sy_s + 0.56, 1.06)),
        Vector((sx_s + 0.037, sy_s + 0.56, 1.62)),
        Vector((sx_s + 0.037, sy_s - 0.56, 1.62)),
    )

    # ==========================================================================
    # F) POOLSIDE DEPTH STENCIL DECAL QUADS (flush Z = +0.004 m, non-colliding!)
    # ==========================================================================
    # Shallow 1,65 m stencil on East shallow deck at (31.4, -7.2) readable facing +X toward pool
    # Deep 2,75 m stencil on East deep deck at (30.9, +6.6) readable facing +X toward pool
    def _add_floor_decal(name: str, cx: float, cy: float, size: float, rot_z: float):
        hs = size * 0.5
        mat = Matrix.Translation((cx, cy, 0.0045)) @ Matrix.Rotation(rot_z, 4, 'Z')
        # Normal +Z: BL=(-hs,-hs), BR=(+hs,-hs), TR=(+hs,+hs), TL=(-hs,+hs) -> (BR-BL)x(TL-BL) = (2hs,0,0)x(0,2hs,0) = (0,0,+4hs^2)
        _make_uv_quad_obj(
            name,
            mat @ Vector((-hs, -hs, 0.0)),
            mat @ Vector((+hs, -hs, 0.0)),
            mat @ Vector((+hs, +hs, 0.0)),
            mat @ Vector((-hs, +hs, 0.0)),
        )

    _add_floor_decal("freibad_depth_shallow", 31.35, -7.35, 0.78, math.radians(-63.0))
    _add_floor_decal("freibad_depth_deep", 30.85, 6.55, 0.78, math.radians(-111.0))

    _create_obj("freibad_cabin_wood_props", bm_wood, uv_scale=0.8, smooth=False)
    _create_obj("freibad_metal_chrome_props", bm_chrome, uv_scale=2.0, smooth=True)
    _create_obj("freibad_metal_detail_props", bm_detail, uv_scale=1.5, smooth=True)
    _create_obj("freibad_dark_trim_props", bm_dark, uv_scale=1.5, smooth=False)
    _create_obj("freibad_coping_stone_shower_basin", bm_coping, uv_scale=0.8, smooth=False)
    _create_obj("freibad_awning_canvas_loungers", bm_awning, uv_scale=1.0, smooth=False, keep_uvs=True)
    _create_obj("freibad_lifebuoy_red", bm_lb_red, uv_scale=1.5, smooth=True)
    _create_obj("freibad_lifebuoy_white", bm_lb_wht, uv_scale=1.5, smooth=True)
    _create_obj("freibad_rope_white", bm_rope, uv_scale=3.0, smooth=True)
    print("[Freibad 3D] Built lifeguard tower + 3D torus lifebuoy, chrome shower, 2 benches, 2 loungers, sign & depth decals.")


def _build_organic_privacy_hedge_cladding() -> None:
    """Wrap the solid West privacy hedge & blind S-bend baffle with sculpted organic 3D leafy
    German privet foliage clusters (freibad_hedge_foliage), keeping opaque core lighttight and
    height >= 2.75 m so skatepark sightlines stay 100% blocked!"""
    # Slightly inset the flat solid core faces by 4cm on X so ruffled 3D leaves poke organically outside
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and obj.name.lower().startswith("freibad_hedge_wall"):
            x0, x1, _, _, _, _ = _world_bbox(obj)
            cx = 0.5 * (x0 + x1)
            mw = obj.matrix_world
            mwi = mw.inverted()
            for v in obj.data.vertices:
                wp = mw @ v.co
                wp.x = cx + (wp.x - cx) * 0.84
                v.co = mwi @ wp
            obj.data.update()

    bm_fol = bmesh.new()
    rng = random.Random(8842)

    def _add_ruffled_bush(cx: float, cy: float, cz: float, rx: float, ry: float, rz: float, subdiv: int = 2):
        ret = bmesh.ops.create_icosphere(bm_fol, subdivisions=subdiv, radius=1.0)
        verts = ret["verts"]
        ph1, ph2, ph3 = rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)
        for v in verts:
            p = v.co
            # Multi-frequency organic privet twig/leaf ruffling
            disp = (
                1.0
                + 0.22 * math.sin(p.x * 5.2 + ph1) * math.cos(p.y * 4.8 + ph2)
                + 0.14 * math.sin((p.y + p.z) * 7.5 + ph3)
                + rng.uniform(-0.10, 0.10)
            )
            # Slightly flatten sides like a hand-trimmed German park privet hedge, billow the crown!
            lx = p.x * rx * disp
            ly = p.y * ry * disp
            lz = p.z * rz * disp
            v.co = Vector((cx + lx, cy + ly, max(0.02, cz + lz)))

    # 2 Continuous hedge runs matching privacy wall & inner baffle:
    # Dense, smaller, organically tufted privet foliage clusters (fine trimmed-hedge silhouette!)
    runs = [
        (20.10, -19.2, 17.65, 0.42, 2.86, 0.68),
        (23.60, 5.20, 17.25, 0.46, 3.02, 0.68),
    ]
    for hx, y0, y1, hw, hh, step in runs:
        length = y1 - y0
        n_cols = max(4, int(round(length / step)))
        for i in range(n_cols + 1):
            t = i / n_cols
            by = y0 + length * t + rng.uniform(-0.10, 0.10)
            # 5 overlapping fine vertical leaf-tuft tiers on BOTH East & West flanks + crown
            for tier_z in (0.38, 0.96, 1.54, 2.12, hh - 0.24):
                is_crown = (tier_z > hh - 0.45)
                x_offsets = (0.0,) if is_crown else (-hw * 0.58, +hw * 0.58)
                for x_off in x_offsets:
                    bx = hx + x_off + rng.uniform(-0.07, 0.07)
                    # Keep sign face at (24.16, 7.20) 100% unobstructed on +X side of baffle
                    if abs(hx - 23.60) < 0.5 and 6.25 <= by <= 8.15 and x_off > 0.0:
                        continue
                    rx_cap = (hw * 0.92 if is_crown else hw * 0.66) * rng.uniform(0.84, 1.16)
                    _add_ruffled_bush(
                        bx,
                        by + rng.uniform(-0.14, 0.14),
                        tier_z + rng.uniform(-0.08, 0.08),
                        rx=rx_cap,
                        ry=step * 0.64 * rng.uniform(0.84, 1.18),
                        rz=(0.34 if is_crown else 0.39) * rng.uniform(0.86, 1.14),
                        subdiv=2,
                    )

    _create_obj("freibad_hedge_foliage", bm_fol, uv_scale=0.65, smooth=True)
    print("[Freibad 3D] Built sculpted organic 3D leafy privet foliage cladding over West hedge & S-bend baffle.")


def upgrade_freibad_pool_photoreal() -> None:
    """Master Blender 5.3 geometry upgrade hook for Waldbad Bockenem Freibad Pool."""
    print("[Freibad 3D] === Upgrading Waldbad Bockenem Freibad Pool to Photorealistic 3D ===")
    _strip_crude_freibad_placeholders()
    _build_pool_basin_hardware()
    _build_sprungturm_and_startbloecke()
    _build_curved_water_slide()
    _build_waldbad_kiosk_and_cabins()
    _build_lifeguard_shower_and_props()
    _build_organic_privacy_hedge_cladding()

    # Safety height audit on Sprungturm (<= 2.95 m) and Kiosk (<= 2.55 m)!
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        ln = obj.name.lower()
        if "sprungturm" in ln:
            _, _, _, _, _, z1 = _world_bbox(obj)
            print(f"[Freibad Audit] {obj.name}: max Z = {z1:.3f} m (limit 2.950 m)")
            assert z1 <= 2.96, f"Sprungturm exceeded height limit: {obj.name} Z={z1:.3f}m!"
        elif "kiosk" in ln:
            _, _, _, _, _, z1 = _world_bbox(obj)
            print(f"[Freibad Audit] {obj.name}: max Z = {z1:.3f} m (limit 2.550 m)")
            assert z1 <= 2.555, f"Kiosk exceeded height limit: {obj.name} Z={z1:.3f}m!"


# ==============================================================================
# 5. Full Eevee PBR Material Assignment, GLB Export & 5-View Verification Renders
# ==============================================================================

def _make_orm_png_from_hdrp_mask(mask_path: str, out_orm_path: str, max_res: int = 1024) -> Optional[str]:
    """Convert Unity HDRP MaskMap [Metallic, AO, Detail, Smoothness] -> glTF ORM [AO, Roughness, Metallic]."""
    if not os.path.exists(mask_path):
        return None
    im = Image.open(mask_path).convert("RGBA")
    if max(im.size) > max_res:
        im = im.resize((max_res, max_res), Image.LANCZOS)
    arr = np.array(im, dtype=np.uint8)
    metallic = arr[:, :, 0]
    ao = arr[:, :, 1]
    roughness = 255 - arr[:, :, 3]
    orm = np.stack([ao, roughness, metallic], axis=-1)
    Image.fromarray(orm, mode="RGB").save(out_orm_path, format="JPEG", quality=86, optimize=True)
    return out_orm_path


def _downscale_image_for_glb(src_path: str, dst_path: str, max_res: int = 1024, keep_alpha: bool = False) -> str:
    im = Image.open(src_path)
    w, h = im.size
    if max(w, h) > max_res:
        scale = max_res / float(max(w, h))
        im = im.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.LANCZOS)
    if keep_alpha:
        im.convert("RGBA").save(dst_path, format="PNG", optimize=True)
    else:
        im.convert("RGB").save(dst_path, format="JPEG", quality=86, optimize=True)
    return dst_path


def _build_scene_pbr_materials(tex_dir: str, glb_cache_dir: Optional[str] = None, max_res: int = 2048) -> Dict[str, bpy.types.Material]:
    """Create and return complete Principled BSDF materials for the entire Bockenem + Waldbad scene.
    When `glb_cache_dir` is provided, creates 1024px JPEG/ORM optimized textures for compact GLB export."""
    img_cache: Dict[Tuple[str, bool], bpy.types.Image] = {}

    def load_img(path: str, is_srgb: bool, keep_alpha: bool = False) -> Optional[bpy.types.Image]:
        if not os.path.exists(path):
            return None
        actual_path = path
        if glb_cache_dir is not None:
            ext = ".png" if keep_alpha else ".jpg"
            base = os.path.splitext(os.path.basename(path))[0]
            actual_path = os.path.join(glb_cache_dir, f"{base}_{max_res}{ext}")
            if not os.path.exists(actual_path):
                _downscale_image_for_glb(path, actual_path, max_res=max_res, keep_alpha=keep_alpha)
        key = (actual_path, is_srgb)
        if key in img_cache:
            return img_cache[key]
        img = bpy.data.images.load(actual_path, check_existing=True)
        img.colorspace_settings.name = 'sRGB' if is_srgb else 'Non-Color'
        img_cache[key] = img
        return img

    def make_pbr_mat(
        name: str,
        prefix: str,
        uv_tile: Tuple[float, float] = (1.0, 1.0),
        base_rough: float = 0.65,
        base_metal: float = 0.0,
        normal_strength: float = 0.85,
        coat_weight: float = 0.0,
        coat_rough: float = 0.12,
        tint: Optional[Tuple[float, float, float]] = None,
    ) -> bpy.types.Material:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value = base_rough
        bsdf.inputs["Metallic"].default_value = base_metal
        if coat_weight > 0.0:
            bsdf.inputs["Coat Weight"].default_value = coat_weight
            bsdf.inputs["Coat Roughness"].default_value = coat_rough

        uv_node = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_tile[0], uv_tile[1], 1.0)
        nt.links.new(uv_node.outputs["UV"], mapping.inputs["Vector"])

        alb_path = os.path.join(tex_dir, f"{prefix}_albedo.png")
        nrm_path = os.path.join(tex_dir, f"{prefix}_normal.png")
        msk_path = os.path.join(tex_dir, f"{prefix}_hdrp_maskmap.png")

        alb_img = load_img(alb_path, is_srgb=True)
        if alb_img is not None:
            tex_a = nt.nodes.new("ShaderNodeTexImage")
            tex_a.image = alb_img
            nt.links.new(mapping.outputs["Vector"], tex_a.inputs["Vector"])
            if tint is not None:
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = 'RGBA'
                mix.blend_type = 'MULTIPLY'
                mix.inputs["Factor"].default_value = 1.0
                mix.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
                nt.links.new(tex_a.outputs["Color"], mix.inputs[6])
                nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
            else:
                nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])

        nrm_img = load_img(nrm_path, is_srgb=False)
        if nrm_img is not None:
            tex_n = nt.nodes.new("ShaderNodeTexImage")
            tex_n.image = nrm_img
            nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
            nrm_map = nt.nodes.new("ShaderNodeNormalMap")
            nrm_map.inputs["Strength"].default_value = normal_strength
            nt.links.new(tex_n.outputs["Color"], nrm_map.inputs["Color"])
            nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

        if os.path.exists(msk_path):
            if glb_cache_dir is not None:
                orm_res = min(512, max_res)
                orm_path = os.path.join(glb_cache_dir, f"{prefix}_orm_{orm_res}.jpg")
                if not os.path.exists(orm_path):
                    _make_orm_png_from_hdrp_mask(msk_path, orm_path, max_res=orm_res)
                orm_img = bpy.data.images.load(orm_path, check_existing=True)
                orm_img.colorspace_settings.name = 'Non-Color'
                tex_orm = nt.nodes.new("ShaderNodeTexImage")
                tex_orm.image = orm_img
                nt.links.new(mapping.outputs["Vector"], tex_orm.inputs["Vector"])
                sep = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
                nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
                if base_metal > 0.05:
                    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
            else:
                msk_img = load_img(msk_path, is_srgb=False, keep_alpha=True)
                if msk_img is not None:
                    tex_m = nt.nodes.new("ShaderNodeTexImage")
                    tex_m.image = msk_img
                    nt.links.new(mapping.outputs["Vector"], tex_m.inputs["Vector"])
                    inv_r = nt.nodes.new("ShaderNodeMath")
                    inv_r.operation = 'SUBTRACT'
                    inv_r.inputs[0].default_value = 1.0
                    nt.links.new(tex_m.outputs["Alpha"], inv_r.inputs[1])
                    nt.links.new(inv_r.outputs["Value"], bsdf.inputs["Roughness"])
                    if base_metal > 0.05:
                        sep = nt.nodes.new("ShaderNodeSeparateColor")
                        nt.links.new(tex_m.outputs["Color"], sep.inputs["Color"])
                        nt.links.new(sep.outputs["Red"], bsdf.inputs["Metallic"])
        return mat

    def make_simple_mat(name: str, rgba: Tuple[float, float, float, float], metal: float, rough: float, coat: float = 0.0) -> bpy.types.Material:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if coat > 0.0:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.08
        return mat

    def make_decal_mat(name: str, filename: str, rough: float = 0.38, metal: float = 0.05) -> bpy.types.Material:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        path = os.path.join(tex_dir, filename)
        img = load_img(path, is_srgb=True, keep_alpha=True)
        if img is not None:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            tex.extension = 'CLIP'
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        mat.surface_render_method = 'BLENDED' if hasattr(mat, "surface_render_method") else 'DITHERED'
        return mat

    mats: Dict[str, bpy.types.Material] = {
        # Skatepark Bockenem base materials
        "Mat_Asphalt": make_pbr_mat("Mat_Asphalt", "asphalt", (2.4, 2.4), 0.86, 0.0, 0.95),
        "Mat_Concrete": make_pbr_mat("Mat_Concrete", "concrete", (1.2, 1.2), 0.70, 0.0, 0.70),
        "Mat_QuarterConcrete": make_pbr_mat("Mat_QuarterConcrete", "quarter_concrete", (1.0, 1.0), 0.72, 0.0, 0.75),
        "Mat_CurbConcrete": make_pbr_mat("Mat_CurbConcrete", "curb_concrete", (1.0, 1.0), 0.78, 0.0, 0.90),
        "Mat_CurbAngleSteel": make_pbr_mat("Mat_CurbAngleSteel", "curb_angle_steel", (1.0, 1.0), 0.36, 0.86, 0.65),
        "Mat_ToePlateSteel": make_pbr_mat("Mat_ToePlateSteel", "toeplate_steel", (1.4, 1.4), 0.42, 0.80, 0.55),
        "Mat_FenceGreen": make_simple_mat("Mat_FenceGreen", (0.11, 0.23, 0.15, 1.0), 0.58, 0.56),
        "Mat_GalvanizedSteel": make_pbr_mat("Mat_GalvanizedSteel", "galvanized_steel", (1.6, 1.6), 0.34, 0.86, 0.55),
        "Mat_RoofTile": make_pbr_mat("Mat_RoofTile", "roof_tiles", (0.8, 0.8), 0.74, 0.0, 1.10),
        "Mat_KonfettiWood": make_pbr_mat("Mat_KonfettiWood", "wood_cladding", (0.9, 0.9), 0.76, 0.0, 0.90),
        "Mat_WhitePlaster": make_pbr_mat("Mat_WhitePlaster", "white_plaster", (1.0, 1.0), 0.84, 0.0, 0.70),
        "Mat_BrickPavers": make_pbr_mat("Mat_BrickPavers", "brick_pavers", (1.4, 1.4), 0.80, 0.0, 0.85),
        "Mat_Grass": make_pbr_mat("Mat_Grass", "grass", (0.9, 0.9), 0.92, 0.0, 0.75),
        "Mat_Foliage": make_pbr_mat("Mat_Foliage", "foliage", (1.2, 1.2), 0.86, 0.0, 0.85),
        "Mat_Bark": make_pbr_mat("Mat_Bark", "bark", (1.2, 1.2), 0.90, 0.0, 0.85),
        "Mat_GreenWindow": make_simple_mat("Mat_GreenWindow", (0.16, 0.34, 0.18, 1.0), 0.0, 0.42),
        "Mat_Glass": make_simple_mat("Mat_Glass", (0.06, 0.12, 0.16, 1.0), 0.15, 0.08, coat=0.8),
        "Mat_DarkRubber": make_simple_mat("Mat_DarkRubber", (0.08, 0.085, 0.09, 1.0), 0.0, 0.78),
        "Mat_WheelieGreen": make_simple_mat("Mat_WheelieGreen", (0.14, 0.32, 0.16, 1.0), 0.0, 0.48),
        "Mat_KickerPlate": make_simple_mat("Mat_KickerPlate", (0.05, 0.05, 0.055, 1.0), 0.0, 0.45),
        "Mat_KickerRed": make_simple_mat("Mat_KickerRed", (0.78, 0.16, 0.05, 1.0), 0.30, 0.40),
        "Mat_Backboard": make_simple_mat("Mat_Backboard", (0.90, 0.90, 0.88, 1.0), 0.0, 0.45),
        "Mat_HoopOrange": make_simple_mat("Mat_HoopOrange", (0.92, 0.32, 0.04, 1.0), 0.35, 0.45),
        "Mat_PingPong": make_simple_mat("Mat_PingPong", (0.16, 0.30, 0.24, 1.0), 0.0, 0.55),
        # Photorealistic Waldbad Bockenem Freibad PBR materials
        "Mat_Freibad_PoolPlaster": make_pbr_mat("Mat_Freibad_PoolPlaster", "pool_plaster", (1.4, 1.4), 0.52, 0.0, 0.75),
        "Mat_Freibad_PoolTile": make_pbr_mat("Mat_Freibad_PoolTile", "pool_tile", (2.4, 2.4), 0.18, 0.0, 0.95, coat_weight=0.75, coat_rough=0.08),
        "Mat_Freibad_PoolDeck": make_pbr_mat("Mat_Freibad_PoolDeck", "pool_deck", (1.1, 1.1), 0.78, 0.0, 0.95),
        "Mat_Freibad_CopingStone": make_pbr_mat("Mat_Freibad_CopingStone", "pool_coping", (0.9, 0.9), 0.68, 0.0, 0.85),
        "Mat_Freibad_BoardformConcrete": make_pbr_mat("Mat_Freibad_BoardformConcrete", "pool_concrete_boardform", (1.0, 1.0), 0.74, 0.0, 0.95),
        "Mat_Freibad_SlideYellow": make_pbr_mat("Mat_Freibad_SlideYellow", "pool_slide_gelcoat", (1.0, 1.0), 0.20, 0.04, 0.45, coat_weight=0.85, coat_rough=0.06),
        "Mat_Freibad_AwningCanvas": make_pbr_mat("Mat_Freibad_AwningCanvas", "pool_awning_canvas", (1.0, 1.0), 0.86, 0.0, 0.80),
        "Mat_Freibad_DivingGrip": make_pbr_mat("Mat_Freibad_DivingGrip", "pool_diving_grip", (1.0, 1.0), 0.65, 0.0, 0.95),
        "Mat_Freibad_CabinWood": make_pbr_mat("Mat_Freibad_CabinWood", "pool_cabin_wood", (0.9, 0.9), 0.74, 0.0, 0.95),
        "Mat_Freibad_KioskRoof": make_pbr_mat("Mat_Freibad_KioskRoof", "galvanized_steel", (1.4, 1.4), 0.46, 0.72, 0.65, tint=(0.42, 0.45, 0.48)),
        "Mat_Freibad_Chrome": make_simple_mat("Mat_Freibad_Chrome", (0.86, 0.89, 0.92, 1.0), 0.96, 0.14),
        "Mat_Freibad_DarkTrim": make_simple_mat("Mat_Freibad_DarkTrim", (0.11, 0.12, 0.13, 1.0), 0.05, 0.82),
        "Mat_Freibad_LaneBlue": make_simple_mat("Mat_Freibad_LaneBlue", (0.06, 0.18, 0.46, 1.0), 0.0, 0.46),
        "Mat_Freibad_WhiteEnamel": make_simple_mat("Mat_Freibad_WhiteEnamel", (0.92, 0.91, 0.87, 1.0), 0.02, 0.34, coat=0.35),
        "Mat_Freibad_LifebuoyRed": make_simple_mat("Mat_Freibad_LifebuoyRed", (0.82, 0.12, 0.08, 1.0), 0.0, 0.34, coat=0.4),
        "Mat_Freibad_LifebuoyWhite": make_simple_mat("Mat_Freibad_LifebuoyWhite", (0.94, 0.93, 0.89, 1.0), 0.0, 0.36, coat=0.3),
        "Mat_Freibad_Rope": make_simple_mat("Mat_Freibad_Rope", (0.82, 0.79, 0.71, 1.0), 0.0, 0.92),
        "Mat_Freibad_DebrisLeaf": make_simple_mat("Mat_Freibad_DebrisLeaf", (0.44, 0.25, 0.09, 1.0), 0.0, 0.84),
        "Mat_Freibad_CalciumStain": make_simple_mat("Mat_Freibad_CalciumStain", (0.72, 0.85, 0.89, 1.0), 0.0, 0.88),
        "Mat_Freibad_HedgeFoliage": make_pbr_mat("Mat_Freibad_HedgeFoliage", "foliage", (2.6, 2.6), 0.88, 0.0, 1.0, tint=(0.86, 0.98, 0.76)),
        "Mat_Freibad_HedgeCore": make_pbr_mat("Mat_Freibad_HedgeCore", "foliage", (1.8, 1.8), 0.92, 0.0, 0.85, tint=(0.68, 0.82, 0.60)),
        # High-Res RGBA Decals
        "Mat_Freibad_SignWaldbad": make_decal_mat("Mat_Freibad_SignWaldbad", "freibad_sign_waldbad.png", rough=0.28, metal=0.12),
        "Mat_Freibad_KioskMenu": make_decal_mat("Mat_Freibad_KioskMenu", "freibad_kiosk_menu.png", rough=0.84, metal=0.0),
        "Mat_Freibad_DepthShallow": make_decal_mat("Mat_Freibad_DepthShallow", "freibad_depth_shallow.png", rough=0.78, metal=0.0),
        "Mat_Freibad_DepthDeep": make_decal_mat("Mat_Freibad_DepthDeep", "freibad_depth_deep.png", rough=0.78, metal=0.0),
        # Forest Miniramp PBR materials
        "Mat_ForestMiniramp_DarkWoodRamp": make_pbr_mat("Mat_ForestMiniramp_DarkWoodRamp", "dark_wood_ramp", (0.85, 0.85), 0.60, 0.0, 0.85),
        "Mat_ForestMiniramp_DarkWoodDeck": make_pbr_mat("Mat_ForestMiniramp_DarkWoodDeck", "dark_wood_deck", (0.85, 0.85), 0.70, 0.0, 0.85),
        "Mat_ForestMiniramp_DarkTimber": make_pbr_mat("Mat_ForestMiniramp_DarkTimber", "dark_wood_timber", (0.90, 0.90), 0.76, 0.0, 0.90),
        "Mat_ForestMiniramp_CopingSteel": make_pbr_mat("Mat_ForestMiniramp_CopingSteel", "coping_steel", (1.4, 1.4), 0.30, 0.88, 0.55),
    }
    # Subtle translucent alpha on waterline calcium stain in both Eevee & glTF
    cal_m = mats["Mat_Freibad_CalciumStain"]
    cal_bsdf = cal_m.node_tree.nodes.get("Principled BSDF")
    if cal_bsdf:
        cal_bsdf.inputs["Alpha"].default_value = 0.26
    if hasattr(cal_m, "surface_render_method"):
        cal_m.surface_render_method = 'BLENDED'
    return mats


def _resolve_material_for_obj(name: str, mats: Dict[str, bpy.types.Material]) -> bpy.types.Material:
    n = name.lower()
    # Forest Miniramp checked FIRST so wooden railings (_rail_) never hit generic metal/railing rules!
    if "forest_miniramp_" in n:
        if "coping_steel" in n:
            return mats["Mat_ForestMiniramp_CopingSteel"]
        if "dark_wood_deck" in n:
            return mats["Mat_ForestMiniramp_DarkWoodDeck"]
        if "dark_wood_timber" in n:
            return mats["Mat_ForestMiniramp_DarkTimber"]
        return mats["Mat_ForestMiniramp_DarkWoodRamp"]
    if "freibad_pool_plaster" in n:
        return mats["Mat_Freibad_PoolPlaster"]
    if "freibad_pool_tile" in n:
        return mats["Mat_Freibad_PoolTile"]
    if "freibad_deck_pavers" in n:
        return mats["Mat_Freibad_PoolDeck"]
    if "freibad_coping_stone" in n:
        return mats["Mat_Freibad_CopingStone"]
    if "freibad_diving_concrete" in n:
        return mats["Mat_Freibad_BoardformConcrete"]
    if "freibad_diving_grip" in n:
        return mats["Mat_Freibad_DivingGrip"]
    if "freibad_slide_yellow" in n:
        return mats["Mat_Freibad_SlideYellow"]
    if "freibad_awning_canvas" in n:
        return mats["Mat_Freibad_AwningCanvas"]
    if "freibad_cabin_wood" in n:
        return mats["Mat_Freibad_CabinWood"]
    if "freibad_kiosk_roof" in n:
        return mats["Mat_Freibad_KioskRoof"]
    if "freibad_metal_chrome" in n:
        return mats["Mat_Freibad_Chrome"]
    if "freibad_dark_trim" in n:
        return mats["Mat_Freibad_DarkTrim"]
    if "freibad_lane_lines" in n:
        return mats["Mat_Freibad_LaneBlue"]
    if "freibad_white_enamel" in n:
        return mats["Mat_Freibad_WhiteEnamel"]
    if "freibad_lifebuoy_red" in n:
        return mats["Mat_Freibad_LifebuoyRed"]
    if "freibad_lifebuoy_white" in n:
        return mats["Mat_Freibad_LifebuoyWhite"]
    if "freibad_rope_white" in n:
        return mats["Mat_Freibad_Rope"]
    if "freibad_debris_waterline" in n:
        return mats["Mat_Freibad_CalciumStain"]
    if "freibad_debris_leaf" in n:
        return mats["Mat_Freibad_DebrisLeaf"]
    if "freibad_hedge_foliage" in n:
        return mats["Mat_Freibad_HedgeFoliage"]
    if "freibad_hedge_wall" in n:
        return mats["Mat_Freibad_HedgeCore"]
    if "freibad_sign_waldbad" in n:
        return mats["Mat_Freibad_SignWaldbad"]
    if "freibad_kiosk_menu" in n:
        return mats["Mat_Freibad_KioskMenu"]
    if "freibad_depth_shallow" in n:
        return mats["Mat_Freibad_DepthShallow"]
    if "freibad_depth_deep" in n:
        return mats["Mat_Freibad_DepthDeep"]
    if "freibad_window_glass" in n:
        return mats["Mat_Glass"]
    if "freibad_metal" in n:
        return mats["Mat_GalvanizedSteel"]
    # Existing Skatepark Bockenem mappings
    if "kicker_frame" in n:
        return mats["Mat_KickerRed"]
    if "kicker_deck_plate" in n:
        return mats["Mat_KickerPlate"]
    if "basketball_backboard" in n:
        return mats["Mat_Backboard"]
    if "basketball_hoop_ring" in n:
        return mats["Mat_HoopOrange"]
    if "pingpong_top" in n:
        return mats["Mat_PingPong"]
    if "asphalt" in n:
        return mats["Mat_Asphalt"]
    if "wheelie_bin_rubber" in n:
        return mats["Mat_DarkRubber"]
    if "wheelie_bin" in n:
        return mats["Mat_WheelieGreen"]
    if n == "south_populaer_quarter":
        return mats["Mat_QuarterConcrete"]
    if "west_mannypad_curb_block" in n:
        return mats["Mat_CurbConcrete"]
    if "west_mannypad_curb_metal_angle" in n:
        return mats["Mat_CurbAngleSteel"]
    if "metal_toeplate" in n:
        return mats["Mat_ToePlateSteel"]
    if "fence_green" in n:
        return mats["Mat_FenceGreen"]
    if "metal" in n or "railing" in n or "flatbar" in n or "fence" in n:
        return mats["Mat_GalvanizedSteel"]
    if "grass" in n:
        return mats["Mat_Grass"]
    if "canopy" in n or "hedge" in n or "ivy" in n:
        return mats["Mat_Foliage"]
    if "trunk" in n:
        return mats["Mat_Bark"]
    if "roof" in n:
        return mats["Mat_RoofTile"]
    if "white_base" in n:
        return mats["Mat_WhitePlaster"]
    if "window_frame" in n:
        return mats["Mat_GreenWindow"]
    if "window_glass" in n:
        return mats["Mat_Glass"]
    if "brick_border" in n:
        return mats["Mat_BrickPavers"]
    if "konfetti_walls" in n or "north_annex_walls" in n:
        return mats["Mat_KonfettiWood"]
    return mats["Mat_Concrete"]


def assign_materials_to_scene(tex_dir: str, glb_cache_dir: Optional[str] = None, max_res: int = 2048) -> List[str]:
    """Assign full Principled BSDF PBR materials to every mesh object in the scene."""
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m, do_unlink=True)
    mats = _build_scene_pbr_materials(tex_dir, glb_cache_dir=glb_cache_dir, max_res=max_res)
    used = set()
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        mat = _resolve_material_for_obj(obj.name, mats)
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        used.add(mat.name)
    return sorted(used)


def export_browsergame_glb(tex_dir: str, glb_path: str, max_tex_res: int = 1024) -> Tuple[int, List[str]]:
    """Export clean, low-draw-call browsergame GLB with 1024px embedded PBR textures (<= 25 MB)
    and exact identity-transform Y-up orientation matching bockenem_skatepark.obj & grind_splines.json
    (excluding obsolete procedural placeholder trees that play/src/main.js replaces with Sketchfab foliage)."""
    # Semantic mesh node names per material (preserves play/src/collider.js skipCollider & matType rules!)
    mat_to_node_name = {
        "Mat_Asphalt": "asphalt_pad",
        "Mat_Concrete": "obst_concrete_park",
        "Mat_QuarterConcrete": "obst_quarter_concrete",
        "Mat_CurbConcrete": "obst_curb_concrete",
        "Mat_CurbAngleSteel": "metal_curb_angle",
        "Mat_ToePlateSteel": "metal_toeplate_steel",
        "Mat_FenceGreen": "scenery_fence_green",
        "Mat_GalvanizedSteel": "metal_park_steel",
        "Mat_RoofTile": "scenery_house_roof",
        "Mat_KonfettiWood": "scenery_konfetti_wood",
        "Mat_WhitePlaster": "scenery_white_plaster",
        "Mat_BrickPavers": "scenery_brick_pavers",
        "Mat_Grass": "scenery_grass_terrain",
        "Mat_Foliage": "scenery_foliage",
        "Mat_Bark": "scenery_bark_trunk",
        "Mat_GreenWindow": "scenery_window_frame",
        "Mat_Glass": "window_glass",
        "Mat_DarkRubber": "scenery_seams_rubber",
        "Mat_WheelieGreen": "scenery_wheelie_bin",
        "Mat_KickerPlate": "obst_kicker_deck_plate",
        "Mat_KickerRed": "obst_kicker_metal_frame",
        "Mat_Backboard": "scenery_basketball_backboard",
        "Mat_HoopOrange": "scenery_basketball_hoop_metal",
        "Mat_PingPong": "scenery_pingpong_top",
        "Mat_Freibad_PoolPlaster": "freibad_bowl_pool_plaster",
        "Mat_Freibad_PoolTile": "freibad_bowl_pool_tile",
        "Mat_Freibad_PoolDeck": "freibad_deck_pavers",
        "Mat_Freibad_CopingStone": "freibad_coping_stone",
        "Mat_Freibad_BoardformConcrete": "freibad_ramp_diving_concrete",
        "Mat_Freibad_SlideYellow": "freibad_ramp_slide_yellow",
        "Mat_Freibad_AwningCanvas": "freibad_canopy_awning",
        "Mat_Freibad_DivingGrip": "freibad_deck_diving_grip",
        "Mat_Freibad_CabinWood": "freibad_cabin_wood",
        "Mat_Freibad_KioskRoof": "freibad_kiosk_roof",
        "Mat_Freibad_Chrome": "freibad_metal_chrome",
        "Mat_Freibad_DarkTrim": "freibad_dark_trim",
        "Mat_Freibad_LaneBlue": "freibad_lane_lines",
        "Mat_Freibad_WhiteEnamel": "freibad_white_enamel",
        "Mat_Freibad_LifebuoyRed": "freibad_lifebuoy_red",
        "Mat_Freibad_LifebuoyWhite": "freibad_lifebuoy_white",
        "Mat_Freibad_Rope": "freibad_rope_white",
        "Mat_Freibad_DebrisLeaf": "freibad_debris_leaf",
        "Mat_Freibad_CalciumStain": "freibad_debris_waterline",
        "Mat_Freibad_HedgeFoliage": "freibad_hedge_foliage",
        "Mat_Freibad_HedgeCore": "freibad_hedge_wall",
        "Mat_Freibad_SignWaldbad": "freibad_sign_waldbad",
        "Mat_Freibad_KioskMenu": "freibad_kiosk_menu",
        "Mat_Freibad_DepthShallow": "freibad_depth_shallow",
        "Mat_Freibad_DepthDeep": "freibad_depth_deep",
        "Mat_ForestMiniramp_DarkWoodRamp": "obst_forest_miniramp_wood_ramp",
        "Mat_ForestMiniramp_DarkWoodDeck": "obst_forest_miniramp_wood_deck",
        "Mat_ForestMiniramp_DarkTimber": "obst_forest_miniramp_timber",
        "Mat_ForestMiniramp_CopingSteel": "metal_forest_miniramp_coping",
    }

    with tempfile.TemporaryDirectory(prefix="bockenem_glb_tex_") as tmp_dir:
        assign_materials_to_scene(tex_dir, glb_cache_dir=tmp_dir, max_res=max_tex_res)

        # Group exportable meshes by material, duplicate/apply transforms & join per material for ~42 draw calls!
        buckets: Dict[str, List[bpy.types.Object]] = {}
        for obj in list(bpy.data.objects):
            if obj.type != 'MESH' or len(obj.data.polygons) == 0:
                continue
            ln = obj.name.lower()
            # Exclude procedural placeholder spruce/poplar/east_ivy (play/src/main.js spawns real Sketchfab foliage!)
            if "_spruce_" in ln or "_poplar_" in ln or "east_ivy" in ln:
                continue
            mat_name = obj.data.materials[0].name if obj.data.materials else "Mat_Concrete"
            buckets.setdefault(mat_name, []).append(obj)

        merged_objs: List[bpy.types.Object] = []
        for mat_name, objs in sorted(buckets.items()):
            clones = []
            for o in objs:
                c = o.copy()
                c.data = o.data.copy()
                bpy.context.collection.objects.link(c)
                clones.append(c)

            bpy.ops.object.select_all(action='DESELECT')
            for c in clones:
                c.select_set(True)
            bpy.context.view_layer.objects.active = clones[0]
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            if len(clones) > 1:
                bpy.ops.object.join()
            joined = bpy.context.view_layer.objects.active
            joined.name = mat_to_node_name.get(mat_name, mat_name.lower())
            merged_objs.append(joined)

        bpy.ops.object.select_all(action='DESELECT')
        for o in merged_objs:
            o.select_set(True)

        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format='GLB',
            use_selection=True,
            export_yup=True,
            export_materials='EXPORT',
            export_image_format='AUTO',
            export_jpeg_quality=82,
            export_animations=False,
        )

        # Clean up temporary merged clones
        for o in merged_objs:
            mesh_data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if mesh_data and mesh_data.users == 0:
                bpy.data.meshes.remove(mesh_data)

        used_mats = sorted(buckets.keys())

    size_bytes = os.path.getsize(glb_path)
    print(f"[Freibad GLB] Exported {len(used_mats)} merged meshes/materials -> {glb_path} ({size_bytes / (1024*1024):.2f} MB)")
    return size_bytes, used_mats


def render_freibad_verification_views(out_dir: str, tex_dir: str) -> List[str]:
    """Render 5 daylight Blender 5.3 Eevee (1280x720) verification views into output/blender_pool_verify/."""
    verify_dir = os.path.join(out_dir, "blender_pool_verify")
    os.makedirs(verify_dir, exist_ok=True)

    # Wire full 2K PBR materials for photorealistic Eevee verification
    assign_materials_to_scene(tex_dir, glb_cache_dir=None, max_res=2048)

    # Subtle translucent alpha on waterline calcium stain for natural weathered mineral look
    cal_mat = bpy.data.materials.get("Mat_Freibad_CalciumStain")
    if cal_mat and cal_mat.node_tree:
        bsdf = cal_mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Alpha"].default_value = 0.26
        if hasattr(cal_mat, "surface_render_method"):
            cal_mat.surface_render_method = 'BLENDED'

    # Hide procedural placeholder trees during Eevee verification (Unity & Three.js replace them with CC-BY Sketchfab trees)
    hidden_placeholders = []
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            ln = obj.name.lower()
            if "_spruce_" in ln or "_poplar_" in ln or "east_ivy" in ln:
                obj.hide_render = True
                hidden_placeholders.append(obj)

    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 32
    if hasattr(scene.eevee, "use_gtao"):
        scene.eevee.use_gtao = True

    # Natural afternoon daylight sky & sun
    world = bpy.data.worlds.new("WaldbadDaylight")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    w_bg = wnt.nodes.new("ShaderNodeBackground")
    sky_path = os.path.join(tex_dir, "bockenem_skybox.png")
    if os.path.exists(sky_path):
        env_tex = wnt.nodes.new("ShaderNodeTexEnvironment")
        env_tex.image = bpy.data.images.load(sky_path, check_existing=True)
        wnt.links.new(env_tex.outputs["Color"], w_bg.inputs["Color"])
        w_bg.inputs["Strength"].default_value = 0.95
    else:
        w_bg.inputs["Color"].default_value = (0.45, 0.68, 0.95, 1.0)
        w_bg.inputs["Strength"].default_value = 0.85
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # Warm German summer afternoon Sun + gentle sky fill
    sun_data = bpy.data.lights.new("SunKey", type='SUN')
    sun_data.energy = 3.8
    sun_data.color = (1.0, 0.96, 0.89)
    sun_data.angle = math.radians(1.6)
    sun_obj = bpy.data.objects.new("SunKey", sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_dir = Vector((-0.52, -0.60, -0.61)).normalized()
    sun_obj.rotation_euler = sun_dir.to_track_quat('-Z', 'Y').to_euler()

    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        pass
    scene.view_settings.exposure = -0.25

    cam_data = bpy.data.cameras.new("VerifyCam")
    cam_data.clip_start = 0.1
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new("VerifyCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    views = [
        # (filename, cam_pos, look_at, focal_mm)
        ("01_overview.png",          (25.2, -16.8, 12.2), (39.5,  2.8,  0.2), 26.0),
        ("02_deep_end_tower.png",    (36.6,  -3.2,  0.4), (37.2, 10.6,  0.2), 24.0),
        ("03_kiosk_slide.png",       (36.2,  -4.2,  2.1), (45.8,  2.4,  1.2), 25.0),
        ("04_kiddie_ladder.png",     (29.8,  -1.8,  2.2), (33.0, -7.8, -0.3), 24.0),
        ("05_skatepark_hidden.png",  ( 2.0,   2.5,  1.65),(26.0,  6.5,  1.65), 32.0),
    ]

    rendered: List[str] = []
    for fname, pos, target, lens in views:
        cam_data.lens = lens
        cam_obj.location = Vector(pos)
        direction = Vector(target) - Vector(pos)
        cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        out_path = os.path.join(verify_dir, fname)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        rendered.append(out_path)
        print(f"[Freibad Eevee] Rendered {fname} -> {out_path}")

    # Clean up temporary verification lights/camera and restore hidden placeholder visibility
    for obj in hidden_placeholders:
        obj.hide_render = False
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.objects.remove(sun_obj, do_unlink=True)
    return rendered
