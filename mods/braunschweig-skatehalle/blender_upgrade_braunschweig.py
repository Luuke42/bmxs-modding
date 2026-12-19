"""Photorealistic Blender 5.3 Upgrade Pipeline for Skatehalle Braunschweig ("Why'O'Land" / SC Walhalla e.V.).

Run headless via:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python blender_upgrade_braunschweig.py

What this pipeline produces:
  1. 16 seamless 2K/1K Linear-HDRP PBR texture sets in output/textures/ (*_albedo.png, *_normal.png, *_hdrp_maskmap.png)
     calibrated directly against the 11 real Why'O'Land / SC Walhalla reference photos:
     - birch_plywood, dark_ramp_surface, raw_wood_side, hall_concrete_floor, white_hall_wall, wall_dado_dark,
       roof_deck_light, truss_ochre_steel, blue_steel_beam, red_crane_beam, coping_steel, steel_plate,
       frosted_window, stage_wood, burgundy_wall_panel, hazard_stripe
  2. Crisp RGBA indoor signage/banner decals + warm indoor ambient cubemap + subtle Luuke42 stencil tag:
     - walhalla_banner.png, whyoland_stage_banner.png, cafe_sign_walhalla.png, exit_sign_green.png,
       luuke42_graffiti.png, braunschweig_indoor_env.png
  3. Authentic 3D indoor architectural props added onto the preserved base geometry (braunschweig_skatehalle_base.obj):
     - Diagonal steel lattice truss webbing, roof wind-bracing, suspension rods & high-bay reflector hoods
     - Iconic Why'O'Land hanging skate/BMX shoe pairs dangling from high center trusses (well above riders)
     - Faded ochre-yellow factory warehouse floor lane markings
     - Structural columns with yellow-black safety hazard padding
     - Walhalla Concert/DJ Stage: dual PA speaker stacks, angled stage monitors, DJ booth table & lighting rig
     - SC Walhalla Cafeteria & Mezzanine Gallery: 24 upright 3D colorful skateboard decks lining the gallery rail,
       wooden lounge benches & tables, hanging wall PA speakers, chalkboard menu & green German NOTAUSGANG sign
     - Large wall banners & timber deck safety guardrails (zero interference with riding lines!)
  4. Exports BOTH:
     - output/braunschweig_skatehalle.obj  (for Unity 2022.3.62f2 HDRP + MashBox SDK, exact smooth 38-deg ramp normals)
     - output/braunschweig_skatehalle.glb  (<= 20 MB low-draw-call 1024px embedded-PBR GLB for Three.js browsergame)
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(SCRIPT_DIR, "output")
TEX_DIR = os.path.join(OUT_DIR, "textures")
BASE_OBJ_PATH = os.path.join(OUT_DIR, "braunschweig_skatehalle_base.obj")
OBJ_PATH = os.path.join(OUT_DIR, "braunschweig_skatehalle.obj")
GLB_PATH = os.path.join(OUT_DIR, "braunschweig_skatehalle.glb")
LAYOUT_PATH = os.path.join(SCRIPT_DIR, "layout.json")
HARZROLL_LUUKE_PNG = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "harzroll-bmx-halle", "output", "textures", "luuke42_graffiti.png")
)


# ==============================================================================
# 1. Procedural Seamless Noise, Normal & HDRP MaskMap Packing Utilities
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


def _aniso_grain(size: int, freq_x: int, freq_y: int, seed: int) -> np.ndarray:
    """Tileable anisotropic smooth value noise (elongated wood/brush grain)."""
    rng = np.random.default_rng(seed)
    grid = rng.random((freq_y, freq_x), dtype=np.float32)
    cx = np.linspace(0.0, float(freq_x), size, endpoint=False, dtype=np.float32)
    cy = np.linspace(0.0, float(freq_y), size, endpoint=False, dtype=np.float32)
    ix0 = np.floor(cx).astype(np.int32) % freq_x
    ix1 = (ix0 + 1) % freq_x
    iy0 = np.floor(cy).astype(np.int32) % freq_y
    iy1 = (iy0 + 1) % freq_y
    fx = cx - np.floor(cx)
    fy = cy - np.floor(cy)
    fx = (fx * fx * (3.0 - 2.0 * fx))[None, :]
    fy = (fy * fy * (3.0 - 2.0 * fy))[:, None]
    v00 = grid[iy0[:, None], ix0[None, :]]
    v10 = grid[iy0[:, None], ix1[None, :]]
    v01 = grid[iy1[:, None], ix0[None, :]]
    v11 = grid[iy1[:, None], ix1[None, :]]
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def _height_to_normal_rgb(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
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
    prefix: str,
    albedo: np.ndarray,
    height: np.ndarray,
    metallic: np.ndarray,
    ao: np.ndarray,
    smoothness: np.ndarray,
    normal_strength: float,
) -> None:
    shape = (albedo.shape[0], albedo.shape[1])
    h2d = np.broadcast_to(height, shape)
    normal = _height_to_normal_rgb(h2d, strength=normal_strength)
    mask = np.stack(
        [
            np.clip(np.broadcast_to(metallic, shape), 0.0, 1.0),
            np.clip(np.broadcast_to(ao, shape), 0.0, 1.0),
            np.full(shape, 0.5, dtype=np.float32),
            np.clip(np.broadcast_to(smoothness, shape), 0.0, 1.0),
        ],
        axis=-1,
    )
    _save_rgb_png(os.path.join(TEX_DIR, f"{prefix}_albedo.png"), albedo)
    _save_rgb_png(os.path.join(TEX_DIR, f"{prefix}_normal.png"), normal)
    _save_rgba_png(os.path.join(TEX_DIR, f"{prefix}_hdrp_maskmap.png"), mask)
    print(f"[Braunschweig PBR] Baked {albedo.shape[0]}px set: {prefix}")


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
# 2. 2K Photo-Calibrated Why'O'Land PBR Texture Suite & Decals
# ==============================================================================

def _generate_decal_walhalla_banner() -> None:
    """1024x1024 weathered canvas banner inspired by hall_2017_wide.jpg: SC WALHALLA 37 / WHY'O'LAND."""
    S = 1024
    img = Image.new("RGBA", (S, S), (222, 215, 200, 255))
    arr = np.array(img, dtype=np.float32) / 255.0
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u, v = xx / S, yy / S

    # Heavy canvas weave + slight industrial dust vignette
    weave = 0.5 * np.sin(u * 240.0 * math.pi) + 0.5 * np.sin(v * 240.0 * math.pi)
    dust = _fbm(512, [(4, 0.5), (14, 0.35), (40, 0.15)], seed=9101)
    dust_rs = np.array(Image.fromarray((dust * 255).astype(np.uint8)).resize((S, S), Image.BILINEAR), np.float32) / 255.0
    vig = 1.0 - 0.18 * (((u - 0.5) * 1.8) ** 2 + ((v - 0.5) * 1.8) ** 2)
    for ch, base_c in enumerate((0.86, 0.83, 0.77)):
        arr[:, :, ch] = np.clip((base_c + (dust_rs - 0.5) * 0.10 + weave * 0.025) * vig, 0.10, 0.96)
    img = Image.fromarray((arr * 255).astype(np.uint8), "RGBA")
    draw = ImageDraw.Draw(img)

    ink = (26, 26, 28, 242)
    red_ink = (154, 42, 34, 236)
    # Heavy distressed outer frame & grommets
    draw.rectangle([24, 24, S - 24, S - 24], outline=ink, width=12)
    draw.rectangle([42, 42, S - 42, S - 42], outline=red_ink, width=4)
    for gx, gy in [(52, 52), (S - 52, 52), (52, S - 52), (S - 52, S - 52), (S // 2, 52), (S // 2, S - 52)]:
        draw.ellipse([gx - 14, gy - 14, gx + 14, gy + 14], fill=(95, 98, 102, 255), outline=ink, width=3)

    # Bold central circular emblem (reminiscent of the iconic monochrome hall banner in hall_2017_wide.jpg)
    cx, cy, r_out = S // 2, S // 2 - 12, 345
    draw.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], outline=ink, width=18)
    draw.ellipse([cx - (r_out - 28), cy - (r_out - 28), cx + (r_out - 28), cy + (r_out - 28)], outline=red_ink, width=6)

    # Stylized crossed BMX handlebars/ramp-arc rays behind center text
    for ang_deg in range(-55, 56, 22):
        rad = math.radians(ang_deg)
        draw.line(
            [(cx + math.sin(rad) * 115, cy - math.cos(rad) * 115), (cx + math.sin(rad) * 290, cy - math.cos(rad) * 290)],
            fill=(42, 42, 44, 145),
            width=7,
        )

    f_num = _load_font(["impact.ttf", "bahnschrift.ttf", "arialbd.ttf"], 146)
    f_main = _load_font(["impact.ttf", "bahnschrift.ttf", "arialbd.ttf"], 124)
    f_sub = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 54)
    f_foot = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 42)

    def centered(text: str, y: int, font, color):
        bb = draw.textbbox((0, 0), text, font=font)
        tw = bb[2] - bb[0]
        draw.text(((S - tw) // 2 - bb[0], y), text, font=font, fill=color)

    centered("SC", 204, f_sub, red_ink)
    centered("37", 254, f_num, ink)
    # Center ribbon banner across circle
    draw.rectangle([72, 418, S - 72, 578], fill=ink)
    draw.rectangle([82, 428, S - 82, 568], outline=(232, 226, 212, 230), width=4)
    centered("WALHALLA", 434, f_main, (236, 230, 216, 250))

    centered("WHY'O'LAND", 632, f_sub, red_ink)
    centered("EST. 1995", 714, _load_font(["bahnschrift.ttf", "arialbd.ttf"], 36), ink)
    centered("SKATEHALLE BRAUNSCHWEIG", 856, f_foot, ink)
    centered("BOECKLERSTRASSE 30 · BMX & SKATE", 914, _load_font(["bahnschrift.ttf", "arialbd.ttf"], 32), ink)

    # Subtle grunge distress
    out = np.array(img, dtype=np.float32) / 255.0
    scuff = np.clip((dust_rs - 0.56) * 1.4, 0.0, 0.25)
    out[:, :, :3] = np.clip(out[:, :, :3] * (1.0 - scuff[:, :, None] * 0.45), 0.04, 0.96)
    Image.fromarray((out * 255).astype(np.uint8), "RGBA").save(
        os.path.join(TEX_DIR, "walhalla_banner.png"), format="PNG", optimize=True
    )
    print("[Braunschweig Decal] Generated 1024x1024: walhalla_banner.png")


def _generate_decal_stage_banner() -> None:
    """1024x512 dark stage backdrop banner: WHY'O'LAND / SKATEHALLE BRAUNSCHWEIG."""
    W, H = 1024, 512
    img = Image.new("RGBA", (W, H), (24, 24, 26, 255))
    arr = np.array(img, dtype=np.float32) / 255.0
    n = _fbm(512, [(6, 0.5), (20, 0.35), (64, 0.15)], seed=9102)
    n_rs = np.array(Image.fromarray((n * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32) / 255.0
    arr[:, :, 0] = np.clip(0.11 + (n_rs - 0.5) * 0.06, 0.04, 0.24)
    arr[:, :, 1] = np.clip(0.105 + (n_rs - 0.5) * 0.06, 0.04, 0.24)
    arr[:, :, 2] = np.clip(0.115 + (n_rs - 0.5) * 0.06, 0.04, 0.24)
    img = Image.fromarray((arr * 255).astype(np.uint8), "RGBA")
    draw = ImageDraw.Draw(img)

    ochre = (218, 166, 68, 248)
    cream = (238, 234, 224, 248)
    red_c = (196, 66, 48, 244)

    draw.rectangle([18, 18, W - 18, H - 18], outline=ochre, width=8)
    draw.rectangle([34, 34, W - 34, H - 34], outline=(110, 110, 116, 180), width=3)

    f_big = _load_font(["impact.ttf", "bahnschrift.ttf", "arialbd.ttf"], 144)
    f_mid = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 54)
    f_sm = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 34)

    def ctr(text: str, y: int, font, col):
        bb = draw.textbbox((0, 0), text, font=font)
        draw.text(((W - (bb[2] - bb[0])) // 2 - bb[0], y), text, font=font, fill=col)

    ctr("SC WALHALLA e.V. PRESENTS", 64, f_sm, ochre)
    ctr("WHY'O'LAND", 132, f_big, cream)
    draw.line([(120, 314), (W - 120, 314)], fill=red_c, width=6)
    ctr("SKATEHALLE BRAUNSCHWEIG", 336, f_mid, ochre)
    ctr("BMX  ·  SKATE  ·  LIVE STAGE  ·  EST. 1995", 418, f_sm, (196, 198, 202, 235))

    img.save(os.path.join(TEX_DIR, "whyoland_stage_banner.png"), format="PNG", optimize=True)
    print("[Braunschweig Decal] Generated 1024x512: whyoland_stage_banner.png")


def _generate_decal_cafe_sign() -> None:
    """1024x512 chalkboard menu for SC Walhalla Cafeteria."""
    W, H = 1024, 512
    img = Image.new("RGBA", (W, H), (28, 32, 30, 255))
    n = _fbm(512, [(5, 0.5), (18, 0.35), (60, 0.15)], seed=9103)
    n_rs = np.array(Image.fromarray((n * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32) / 255.0
    arr = np.stack([
        np.clip(0.13 + n_rs * 0.07, 0.06, 0.28),
        np.clip(0.15 + n_rs * 0.07, 0.07, 0.30),
        np.clip(0.14 + n_rs * 0.07, 0.07, 0.29),
        np.ones((H, W), np.float32),
    ], axis=-1)
    img = Image.fromarray((arr * 255).astype(np.uint8), "RGBA")
    draw = ImageDraw.Draw(img)

    bw = 22
    draw.rectangle([0, 0, W - 1, H - 1], outline=(112, 82, 54, 255), width=bw)
    draw.rectangle([bw + 8, bw + 8, W - bw - 8, H - bw - 8], outline=(228, 224, 212, 185), width=3)

    f_hdr = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 58)
    f_it = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 36)
    f_sm = _load_font(["bahnschrift.ttf", "arial.ttf"], 28)

    cw = (244, 240, 232, 246)
    cy = (248, 212, 108, 248)
    cr = (242, 132, 104, 246)

    hdr = "SC WALHALLA CAFETERIA"
    bb = draw.textbbox((0, 0), hdr, font=f_hdr)
    draw.text(((W - (bb[2] - bb[0])) // 2, 42), hdr, font=f_hdr, fill=cy)
    draw.line([(120, 120), (W - 120, 120)], fill=cr, width=4)
    draw.line([(W // 2, 148), (W // 2, 400)], fill=(210, 210, 205, 130), width=3)

    left = [("CLUB-MATE", "2,00 €"), ("SPEZI / COLA", "1,80 €"), ("KAFFEE / KAKAO", "1,50 €")]
    right = [("BREZEL / TOAST", "2,00 €"), ("TAGESKARTE", "5,00 €"), ("LEIHHELM", "FREE")]
    for i, (k, v) in enumerate(left):
        y = 166 + i * 76
        draw.text((58, y), k, font=f_it, fill=cw)
        pbb = draw.textbbox((0, 0), v, font=f_it)
        draw.text((W // 2 - 28 - (pbb[2] - pbb[0]), y), v, font=f_it, fill=cy)
    for i, (k, v) in enumerate(right):
        y = 166 + i * 76
        draw.text((W // 2 + 28, y), k, font=f_it, fill=cw)
        pbb = draw.textbbox((0, 0), v, font=f_it)
        draw.text((W - 58 - (pbb[2] - pbb[0]), y), v, font=f_it, fill=cy)

    ft = "WHY'O'LAND · BOECKLERSTR. 30 · HELMPFLICHT U18 · HAVE FUN!"
    fbb = draw.textbbox((0, 0), ft, font=f_sm)
    draw.text(((W - (fbb[2] - fbb[0])) // 2, 428), ft, font=f_sm, fill=(208, 224, 212, 235))
    img.save(os.path.join(TEX_DIR, "cafe_sign_walhalla.png"), format="PNG", optimize=True)
    print("[Braunschweig Decal] Generated 1024x512: cafe_sign_walhalla.png")


def _generate_decal_exit_sign() -> None:
    """512x256 classic German DIN green NOTAUSGANG illuminated sign."""
    W, H = 512, 256
    img = Image.new("RGBA", (W, H), (14, 118, 62, 255))
    draw = ImageDraw.Draw(img)
    w = (242, 248, 244, 255)
    g = (14, 118, 62, 255)
    draw.rectangle([10, 10, W - 10, H - 10], outline=w, width=8)
    # White doorway + running person silhouette + right arrow
    draw.rectangle([44, 42, 166, H - 42], fill=w)
    draw.ellipse([116, 62, 146, 92], fill=g)
    draw.line([(126, 96), (112, 148), (82, 194)], fill=g, width=16)
    draw.line([(114, 148), (154, 178)], fill=g, width=16)
    draw.line([(122, 110), (156, 128)], fill=g, width=14)
    draw.line([(122, 110), (92, 134)], fill=g, width=14)
    # Arrow pointing right
    draw.polygon([(205, 108), (280, 108), (280, 72), (344, 128), (280, 184), (280, 148), (205, 148)], fill=w)
    f = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 34)
    draw.text((352, 108), "EXIT", font=f, fill=w)
    img.save(os.path.join(TEX_DIR, "exit_sign_green.png"), format="PNG", optimize=True)
    print("[Braunschweig Decal] Generated 512x256: exit_sign_green.png")


def _generate_indoor_env_hdri() -> None:
    """1024x512 balanced daylight-meets-industrial indoor cubemap for HDRP ambient & reflections."""
    W, H = 1024, 512
    u = np.linspace(0.0, 1.0, W, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, H, endpoint=False, dtype=np.float32)[:, None]
    el = (0.5 - v) * math.pi
    dy = np.sin(el)
    az = u * 2.0 * math.pi

    up = np.clip(dy, 0.0, 1.0)
    dn = np.clip(-dy, 0.0, 1.0)
    wall = np.exp(-((dy / 0.36) ** 2))
    # Two bright daylight skylight bands + warm industrial ceiling fixtures + cool West/East clerestory strips
    skylights = np.exp(-(((dy - 0.58) / 0.16) ** 2)) * (0.65 + 0.35 * np.cos(az * 2.0)) * 58.0
    clerestory = np.exp(-(((dy - 0.18) / 0.10) ** 2)) * (np.cos(az) ** 4) * 34.0

    r = 166.0 * wall + 206.0 * (up ** 0.72) + 96.0 * (dn ** 0.65) + skylights * 0.96 + clerestory * 0.88
    g = 162.0 * wall + 208.0 * (up ** 0.72) + 94.0 * (dn ** 0.65) + skylights * 0.99 + clerestory * 0.95
    b = 152.0 * wall + 206.0 * (up ** 0.72) + 86.0 * (dn ** 0.65) + skylights * 1.02 + clerestory * 1.05

    rgb = np.stack([r, g, b], axis=-1)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(
        os.path.join(TEX_DIR, "braunschweig_indoor_env.png"), format="PNG", optimize=True
    )
    print("[Braunschweig HDRI] Generated 1024x512: braunschweig_indoor_env.png")


def generate_all_braunschweig_textures() -> None:
    os.makedirs(TEX_DIR, exist_ok=True)
    S2K = 2048
    S1K = 1024
    u2 = np.linspace(0.0, 1.0, S2K, endpoint=False, dtype=np.float32)[None, :]
    v2 = np.linspace(0.0, 1.0, S2K, endpoint=False, dtype=np.float32)[:, None]
    u1 = np.linspace(0.0, 1.0, S1K, endpoint=False, dtype=np.float32)[None, :]
    v1 = np.linspace(0.0, 1.0, S1K, endpoint=False, dtype=np.float32)[:, None]

    # 1. BIRCH PLYWOOD (2048px): Pale warm European birch ramp sheets matching hall_2020_rebuild_a/b.jpg
    cols, rows = 2, 4
    bu = (u2 * cols) % 1.0
    bv = (v2 * rows) % 1.0
    row_i = np.floor(v2 * rows).astype(np.int32) % rows
    bu_stag = (u2 * cols + (row_i % 2) * 0.5) % 1.0
    col_i = np.floor(u2 * cols + (row_i % 2) * 0.5).astype(np.int32) % cols
    rng_bp = np.random.default_rng(5101)
    sheet_var = rng_bp.uniform(-0.042, 0.042, size=(rows, cols)).astype(np.float32)[row_i, col_i]
    seam_u = np.exp(-((np.minimum(bu_stag, 1.0 - bu_stag)) / 0.005) ** 2.0)
    seam_v = np.exp(-((np.minimum(bv, 1.0 - bv)) / 0.009) ** 2.0)
    seam = np.maximum(seam_u, seam_v)

    # Countersunk screw rows near sheet boundaries
    screws = np.zeros((S2K, S2K), dtype=np.float32)
    for sv_pos in (0.045, 0.955):
        dv_s = np.abs(bv - sv_pos) / rows
        su_rep = (bu_stag * 6.0) % 1.0
        du_s = np.abs(su_rep - 0.5) / (cols * 6.0)
        d_sc = np.hypot(du_s, dv_s)
        screws = np.maximum(screws, np.clip(1.0 - d_sc / 0.0028, 0.0, 1.0))

    grain_warp = _aniso_grain(S2K, 14, 72, seed=5102)
    wood_rings = np.sin((v2 * 72.0 + grain_warp * 5.2) * math.pi) * 0.5 + 0.5
    fine_fiber = _aniso_grain(S2K, 64, 384, seed=5103)
    macro_wear = _fbm(S2K, [(3, 0.50), (9, 0.30), (24, 0.20)], seed=5104)
    # Subtle rubber tire & wheel scuffs across birch ramps
    scuff_n = _fbm(S2K, [(6, 0.5), (18, 0.35), (48, 0.15)], seed=5105)
    scuffs = np.clip(scuff_n - 0.62, 0.0, 1.0) * 0.65

    br = 0.775 + sheet_var + (wood_rings - 0.5) * 0.055 + (fine_fiber - 0.5) * 0.028 + (macro_wear - 0.5) * 0.055 - scuffs * 0.16 - seam * 0.24 - screws * 0.26
    bg = 0.692 + sheet_var * 0.92 + (wood_rings - 0.5) * 0.048 + (fine_fiber - 0.5) * 0.024 + (macro_wear - 0.5) * 0.050 - scuffs * 0.15 - seam * 0.22 - screws * 0.24
    bb = 0.575 + sheet_var * 0.80 + (wood_rings - 0.5) * 0.038 + (fine_fiber - 0.5) * 0.020 + (macro_wear - 0.5) * 0.042 - scuffs * 0.13 - seam * 0.19 - screws * 0.21
    _save_pbr_set(
        "birch_plywood",
        np.clip(np.stack([br, bg, bb], axis=-1), 0.08, 0.94),
        np.clip(0.56 + (wood_rings - 0.5) * 0.08 + (fine_fiber - 0.5) * 0.09 - seam * 0.42 - screws * 0.32, 0.0, 1.0),
        np.zeros((S2K, S2K), np.float32),
        np.clip(0.95 - seam * 0.38 - screws * 0.30 - scuffs * 0.08, 0.35, 1.0),
        np.clip(0.40 + (macro_wear - 0.5) * 0.10 + scuffs * 0.06 - seam * 0.22, 0.14, 0.58),
        normal_strength=1.4,
    )

    # 2. DARK RAMP SURFACE (2048px): Phenolic / Skatelite dark slate-brown ramp skin (vert ext, wallride, subbox)
    d_macro = _fbm(S2K, [(4, 0.45), (12, 0.35), (32, 0.20)], seed=5201)
    d_fine = _fbm(S2K, [(64, 0.5), (256, 0.5)], seed=5202)
    d_chalk = np.clip(_fbm(S2K, [(5, 0.55), (16, 0.45)], seed=5203) - 0.58, 0.0, 1.0) * 0.38
    d_seam = np.maximum(
        np.exp(-((np.minimum((u2 * 2) % 1.0, 1.0 - ((u2 * 2) % 1.0))) / 0.005) ** 2.0),
        np.exp(-((np.minimum((v2 * 2) % 1.0, 1.0 - ((v2 * 2) % 1.0))) / 0.005) ** 2.0),
    )
    dv = 0.315 + (d_macro - 0.5) * 0.065 + (d_fine - 0.5) * 0.030 + d_chalk * 0.18 - d_seam * 0.14
    _save_pbr_set(
        "dark_ramp_surface",
        np.clip(np.stack([dv * 1.05, dv * 0.98, dv * 0.90], axis=-1), 0.06, 0.65),
        np.clip(0.55 + (d_fine - 0.5) * 0.10 - d_seam * 0.45, 0.0, 1.0),
        np.zeros((S2K, S2K), np.float32),
        np.clip(0.94 - d_seam * 0.42, 0.35, 1.0),
        np.clip(0.46 + (d_macro - 0.5) * 0.12 - d_chalk * 0.18 - d_seam * 0.25, 0.16, 0.66),
        normal_strength=1.5,
    )

    # 3. RAW WOOD SIDE (2048px): Raw structural plywood / OSB ramp flanks, hubba sides & mezzanine deck
    r_grain = _aniso_grain(S2K, 16, 96, seed=5301)
    r_fib = _aniso_grain(S2K, 48, 320, seed=5302)
    r_macro = _fbm(S2K, [(4, 0.5), (12, 0.3), (36, 0.2)], seed=5303)
    r_seam = np.exp(-((np.minimum((u2 * 3) % 1.0, 1.0 - ((u2 * 3) % 1.0))) / 0.007) ** 2.0)
    rr = 0.515 + (r_grain - 0.5) * 0.095 + (r_fib - 0.5) * 0.048 + (r_macro - 0.5) * 0.065 - r_seam * 0.18
    rg = 0.415 + (r_grain - 0.5) * 0.078 + (r_fib - 0.5) * 0.038 + (r_macro - 0.5) * 0.052 - r_seam * 0.15
    rb = 0.305 + (r_grain - 0.5) * 0.058 + (r_fib - 0.5) * 0.028 + (r_macro - 0.5) * 0.040 - r_seam * 0.12
    _save_pbr_set(
        "raw_wood_side",
        np.clip(np.stack([rr, rg, rb], axis=-1), 0.06, 0.80),
        np.clip(0.55 + (r_grain - 0.5) * 0.20 + (r_fib - 0.5) * 0.16 - r_seam * 0.45, 0.0, 1.0),
        np.zeros((S2K, S2K), np.float32),
        np.clip(0.92 + (r_grain - 0.5) * 0.10 - r_seam * 0.42, 0.32, 1.0),
        np.clip(0.24 + (r_macro - 0.5) * 0.08 - r_seam * 0.12, 0.08, 0.38),
        normal_strength=2.2,
    )

    # 4. HALL CONCRETE FLOOR (2048px): Scuffed dark charcoal industrial concrete (hall_2020_rebuild_a/b.jpg!)
    f_macro = _fbm(S2K, [(3, 0.45), (8, 0.35), (22, 0.20)], seed=5401)
    f_trowel = _fbm(S2K, [(12, 0.5), (36, 0.3), (96, 0.2)], seed=5402)
    f_grit = _tile_noise(S2K, 512, seed=5403)
    f_dust = np.clip(_fbm(S2K, [(4, 0.55), (14, 0.45)], seed=5404) - 0.52, 0.0, 1.0) * 0.14
    f_crack_d = np.abs(_fbm(S2K, [(5, 0.55), (16, 0.30), (44, 0.15)], seed=5405) - 0.5)
    f_cracks = (np.clip(1.0 - f_crack_d / 0.006, 0.0, 1.0) ** 2.4) * 0.55
    # Expansion slab joint grid (2x2 large industrial floor pours)
    f_joint = np.maximum(
        np.exp(-((np.minimum((u2 * 2) % 1.0, 1.0 - ((u2 * 2) % 1.0))) / 0.0035) ** 2.0),
        np.exp(-((np.minimum((v2 * 2) % 1.0, 1.0 - ((v2 * 2) % 1.0))) / 0.0035) ** 2.0),
    )
    # Dark charcoal industrial concrete with dusty skate-chalk patina & slight satin power-trowel sheen
    fv = np.clip(
        0.265 + (f_macro - 0.5) * 0.070 + (f_trowel - 0.5) * 0.048 + (f_grit - 0.5) * 0.028 + f_dust - f_cracks * 0.11 - f_joint * 0.09,
        0.08, 0.48,
    )
    _save_pbr_set(
        "hall_concrete_floor",
        np.stack([fv * 1.01, fv * 1.01, fv * 0.99], axis=-1),
        np.clip(0.54 + (f_trowel - 0.5) * 0.16 + (f_grit - 0.5) * 0.18 - f_cracks * 0.55 - f_joint * 0.45, 0.0, 1.0),
        np.zeros((S2K, S2K), np.float32),
        np.clip(0.92 - f_cracks * 0.42 - f_joint * 0.36 + (f_macro - 0.5) * 0.08, 0.32, 1.0),
        np.clip(0.36 + (f_macro - 0.5) * 0.14 - f_dust * 0.65 - f_cracks * 0.20, 0.14, 0.56),
        normal_strength=2.1,
    )

    # 5. WHITE HALL WALL (2048px): Whitewashed industrial masonry brick & plaster (hall_2020_rebuild_b.jpg!)
    bw_rows, bw_cols = 20, 8
    wy = (v2 * bw_rows) % 1.0
    w_ri = np.floor(v2 * bw_rows).astype(np.int32) % bw_rows
    wx = (u2 * bw_cols + (w_ri % 2) * 0.5) % 1.0
    w_mortar = np.maximum(
        np.exp(-((np.minimum(wx, 1.0 - wx)) / 0.024) ** 2.0),
        np.exp(-((np.minimum(wy, 1.0 - wy)) / 0.065) ** 2.0),
    )
    w_macro = _fbm(S2K, [(4, 0.5), (12, 0.3), (36, 0.2)], seed=5501)
    w_grit = _fbm(S2K, [(64, 0.5), (256, 0.5)], seed=5502)
    w_smudge = np.clip(_fbm(S2K, [(6, 0.55), (20, 0.45)], seed=5503) - 0.60, 0.0, 1.0) * 0.24
    wv = np.clip(0.835 + (w_macro - 0.5) * 0.075 + (w_grit - 0.5) * 0.036 - w_mortar * 0.075 - w_smudge, 0.45, 0.94)
    _save_pbr_set(
        "white_hall_wall",
        np.stack([wv * 1.005, wv * 0.995, wv * 0.968], axis=-1),
        np.clip(0.64 + (w_grit - 0.5) * 0.16 - w_mortar * 0.38, 0.0, 1.0),
        np.zeros((S2K, S2K), np.float32),
        np.clip(0.94 - w_mortar * 0.26 - w_smudge * 0.15, 0.48, 1.0),
        np.clip(0.15 + (w_macro - 0.5) * 0.06, 0.08, 0.24),
        normal_strength=2.6,
    )

    # 6. WALL DADO DARK (1024px): Dark charcoal-brown scuffed lower industrial wall dado
    dd_macro = _fbm(S1K, [(4, 0.5), (14, 0.35), (42, 0.15)], seed=5601)
    dd_grit = _fbm(S1K, [(64, 0.5), (192, 0.5)], seed=5602)
    dd_v = np.clip(0.245 + (dd_macro - 0.5) * 0.065 + (dd_grit - 0.5) * 0.038, 0.10, 0.42)
    _save_pbr_set(
        "wall_dado_dark",
        np.stack([dd_v * 1.06, dd_v * 0.99, dd_v * 0.92], axis=-1),
        np.clip(0.52 + (dd_grit - 0.5) * 0.28 + (dd_macro - 0.5) * 0.12, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.clip(0.88 + (dd_macro - 0.5) * 0.12, 0.55, 1.0),
        np.clip(0.20 + (dd_macro - 0.5) * 0.08, 0.10, 0.34),
        normal_strength=2.2,
    )

    # 7. ROOF DECK LIGHT (2048px): Industrial corrugated trapezoidal steel roof deck
    ribs = np.clip(np.sin(2.0 * math.pi * u2 * 16.0) * 1.8, -1.0, 1.0) * 0.5 + 0.5
    rf_macro = _fbm(S2K, [(4, 0.55), (14, 0.45)], seed=5701)
    rf_fine = _fbm(S2K, [(64, 0.5), (192, 0.5)], seed=5702)
    rf_v = np.clip(0.62 + 0.14 * ribs + (rf_macro - 0.5) * 0.075 + (rf_fine - 0.5) * 0.030, 0.35, 0.86)
    _save_pbr_set(
        "roof_deck_light",
        np.stack([rf_v * 0.99, rf_v * 1.00, rf_v * 0.99], axis=-1),
        np.clip(0.24 + 0.56 * ribs + (rf_fine - 0.5) * 0.06, 0.0, 1.0),
        np.full((S2K, S2K), 0.44, np.float32),
        np.clip(0.68 + 0.30 * ribs, 0.45, 1.0),
        np.clip(0.32 + 0.10 * ribs + (rf_macro - 0.5) * 0.06, 0.18, 0.52),
        normal_strength=3.6,
    )

    # 8. TRUSS OCHRE STEEL (1024px): Iconic Why'O'Land ochre-yellow painted steel roof trusses!
    tr_macro = _fbm(S1K, [(4, 0.5), (16, 0.35), (48, 0.15)], seed=5801)
    tr_fine = _tile_noise(S1K, 256, seed=5802)
    rust = np.clip(_fbm(S1K, [(10, 0.55), (32, 0.45)], seed=5803) - 0.68, 0.0, 1.0) * 1.8
    tr_r = 0.705 + (tr_macro - 0.5) * 0.075 + (tr_fine - 0.5) * 0.028 - rust * 0.18
    tr_g = 0.535 + (tr_macro - 0.5) * 0.062 + (tr_fine - 0.5) * 0.022 - rust * 0.28
    tr_b = 0.225 + (tr_macro - 0.5) * 0.042 + (tr_fine - 0.5) * 0.016 - rust * 0.12
    _save_pbr_set(
        "truss_ochre_steel",
        np.clip(np.stack([tr_r, tr_g, tr_b], axis=-1), 0.08, 0.88),
        np.clip(0.54 + (tr_fine - 0.5) * 0.14 - rust * 0.22, 0.0, 1.0),
        np.clip(0.45 - rust * 0.25, 0.12, 0.65),
        np.clip(0.92 - rust * 0.24, 0.52, 1.0),
        np.clip(0.38 - rust * 0.22 + (tr_macro - 0.5) * 0.08, 0.12, 0.54),
        normal_strength=1.8,
    )

    # 9. BLUE STEEL BEAM (1024px): Industrial slate-blue vertical I-beam pilasters & lamp housings
    bl_macro = _fbm(S1K, [(4, 0.5), (16, 0.5)], seed=5901)
    bl_fine = _tile_noise(S1K, 256, seed=5902)
    bl_r = 0.235 + (bl_macro - 0.5) * 0.05 + (bl_fine - 0.5) * 0.02
    bl_g = 0.335 + (bl_macro - 0.5) * 0.06 + (bl_fine - 0.5) * 0.02
    bl_b = 0.455 + (bl_macro - 0.5) * 0.07 + (bl_fine - 0.5) * 0.02
    _save_pbr_set(
        "blue_steel_beam",
        np.clip(np.stack([bl_r, bl_g, bl_b], axis=-1), 0.08, 0.68),
        np.clip(0.52 + (bl_fine - 0.5) * 0.14, 0.0, 1.0),
        np.full((S1K, S1K), 0.56, np.float32),
        np.full((S1K, S1K), 0.92, np.float32),
        np.clip(0.42 + (bl_macro - 0.5) * 0.10, 0.24, 0.60),
        normal_strength=1.5,
    )

    # 10. RED CRANE BEAM (1024px): Iconic terracotta/oxide-red overhead crane rails
    rc_macro = _fbm(S1K, [(4, 0.5), (16, 0.5)], seed=6001)
    rc_fine = _tile_noise(S1K, 256, seed=6002)
    rc_r = 0.615 + (rc_macro - 0.5) * 0.075 + (rc_fine - 0.5) * 0.025
    rc_g = 0.265 + (rc_macro - 0.5) * 0.048 + (rc_fine - 0.5) * 0.020
    rc_b = 0.195 + (rc_macro - 0.5) * 0.038 + (rc_fine - 0.5) * 0.016
    _save_pbr_set(
        "red_crane_beam",
        np.clip(np.stack([rc_r, rc_g, rc_b], axis=-1), 0.08, 0.80),
        np.clip(0.52 + (rc_fine - 0.5) * 0.16, 0.0, 1.0),
        np.full((S1K, S1K), 0.46, np.float32),
        np.full((S1K, S1K), 0.92, np.float32),
        np.clip(0.38 + (rc_macro - 0.5) * 0.10, 0.20, 0.56),
        normal_strength=1.7,
    )

    # 11. COPING STEEL (1024px): Grind-scratched galvanized steel pipe & flatbars
    cp_sc = _aniso_grain(S1K, 12, 256, seed=6101)
    cp_sp = np.floor(_fbm(S1K, [(20, 0.6), (48, 0.4)], seed=6102) * 7.0) / 7.0
    cp_wax = np.clip(_fbm(S1K, [(6, 0.6), (18, 0.4)], seed=6103) - 0.62, 0.0, 1.0) * 0.30
    cp_v = np.clip(0.71 + (cp_sp - 0.5) * 0.11 + (cp_sc - 0.5) * 0.09 - cp_wax * 0.14, 0.38, 0.90)
    _save_pbr_set(
        "coping_steel",
        np.stack([cp_v * 0.99, cp_v * 1.00, cp_v * 1.02], axis=-1),
        np.clip(0.50 + (cp_sc - 0.5) * 0.26 + (cp_sp - 0.5) * 0.10, 0.0, 1.0),
        np.clip(0.88 - cp_wax * 0.18, 0.62, 0.96),
        np.clip(0.95 - cp_wax * 0.12, 0.72, 1.0),
        np.clip(0.68 + (cp_sc - 0.5) * 0.14 - cp_wax * 0.12, 0.40, 0.86),
        normal_strength=1.4,
    )

    # 12. STEEL PLATE (1024px): Bright galvanized sheet-metal ramp bottom transition plates
    sp_c = np.floor(_fbm(S1K, [(24, 0.55), (56, 0.45)], seed=6201) * 8.0) / 8.0
    sp_br = _aniso_grain(S1K, 16, 192, seed=6202)
    sp_v = np.clip(0.76 + (sp_c - 0.5) * 0.12 + (sp_br - 0.5) * 0.06, 0.48, 0.93)
    _save_pbr_set(
        "steel_plate",
        np.stack([sp_v * 0.985, sp_v * 1.00, sp_v * 1.02], axis=-1),
        np.clip(0.50 + (sp_br - 0.5) * 0.16 + (sp_c - 0.5) * 0.12, 0.0, 1.0),
        np.full((S1K, S1K), 0.84, np.float32),
        np.full((S1K, S1K), 0.96, np.float32),
        np.clip(0.62 + (sp_c - 0.5) * 0.18, 0.36, 0.82),
        normal_strength=1.2,
    )

    # 13. FROSTED WINDOW (1024px): Translucent industrial clerestory & roof skylight panels with steel mullions
    flute = 0.5 + 0.5 * np.sin(2.0 * math.pi * u1 * 18.0)
    m_u = (np.minimum((u1 * 4.0) % 1.0, 1.0 - ((u1 * 4.0) % 1.0)) < 0.022).astype(np.float32)
    m_v = ((np.abs(v1 - 0.50) < 0.018) | (v1 < 0.024) | (v1 > 0.976)).astype(np.float32)
    mull = np.clip(m_u + m_v, 0.0, 1.0)
    frost = _fbm(S1K, [(16, 0.5), (64, 0.5)], seed=6301)
    fr_r = (0.84 + 0.04 * flute + (frost - 0.5) * 0.04) * (1.0 - mull) + 0.16 * mull
    fr_g = (0.89 + 0.04 * flute + (frost - 0.5) * 0.04) * (1.0 - mull) + 0.18 * mull
    fr_b = (0.94 + 0.03 * flute + (frost - 0.5) * 0.03) * (1.0 - mull) + 0.21 * mull
    _save_pbr_set(
        "frosted_window",
        np.clip(np.stack([fr_r, fr_g, fr_b], axis=-1), 0.08, 0.98),
        np.where(mull > 0.5, 0.85, 0.44 + 0.08 * flute),
        np.where(mull > 0.5, 0.70, 0.0).astype(np.float32),
        np.where(mull > 0.5, 0.55, 0.96).astype(np.float32),
        np.where(mull > 0.5, 0.42, 0.72).astype(np.float32),
        normal_strength=2.0,
    )

    # 14. STAGE WOOD (1024px): Dark scuffed black-brown painted concert/DJ stage deck
    st_pl = np.exp(-((np.minimum((u1 * 6) % 1.0, 1.0 - ((u1 * 6) % 1.0))) / 0.012) ** 2.0)
    st_g = _aniso_grain(S1K, 16, 128, seed=6401)
    st_sc = np.clip(_fbm(S1K, [(8, 0.55), (28, 0.45)], seed=6402) - 0.56, 0.0, 1.0) * 0.14
    st_v = np.clip(0.205 + (st_g - 0.5) * 0.045 + st_sc - st_pl * 0.08, 0.06, 0.42)
    _save_pbr_set(
        "stage_wood",
        np.stack([st_v * 1.08, st_v * 0.96, st_v * 0.86], axis=-1),
        np.clip(0.55 + (st_g - 0.5) * 0.14 - st_pl * 0.40, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.clip(0.92 - st_pl * 0.42, 0.35, 1.0),
        np.clip(0.28 + st_sc * 0.5 - st_pl * 0.14, 0.10, 0.46),
        normal_strength=1.9,
    )

    # 15. BURGUNDY WALL PANEL (1024px): Deep burgundy-red painted plywood backboard (ref_09_CIMG6750.jpg!)
    bg_g = _aniso_grain(S1K, 14, 96, seed=6501)
    bg_m = _fbm(S1K, [(4, 0.5), (16, 0.5)], seed=6502)
    bg_seam = np.exp(-((np.minimum((u1 * 2) % 1.0, 1.0 - ((u1 * 2) % 1.0))) / 0.008) ** 2.0)
    bg_r = 0.475 + (bg_g - 0.5) * 0.055 + (bg_m - 0.5) * 0.048 - bg_seam * 0.16
    bg_g_c = 0.195 + (bg_g - 0.5) * 0.032 + (bg_m - 0.5) * 0.028 - bg_seam * 0.08
    bg_b = 0.180 + (bg_g - 0.5) * 0.028 + (bg_m - 0.5) * 0.025 - bg_seam * 0.07
    _save_pbr_set(
        "burgundy_wall_panel",
        np.clip(np.stack([bg_r, bg_g_c, bg_b], axis=-1), 0.06, 0.68),
        np.clip(0.54 + (bg_g - 0.5) * 0.12 - bg_seam * 0.42, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.clip(0.92 - bg_seam * 0.38, 0.42, 1.0),
        np.clip(0.26 + (bg_m - 0.5) * 0.08, 0.12, 0.40),
        normal_strength=1.6,
    )

    # 16. HAZARD STRIPE (1024px): Diagonal yellow/black safety column wrap (hall_2018_whyolympics.jpg!)
    diag = ((u1 * 5.0 + v1 * 5.0) % 1.0)
    is_yel = (np.clip((0.50 - diag) * 40.0, -0.5, 0.5) + 0.5)
    hz_n = _fbm(S1K, [(12, 0.55), (48, 0.45)], seed=6601)
    yel = np.array([0.84, 0.66, 0.10], np.float32)[None, None, :]
    blk = np.array([0.09, 0.09, 0.10], np.float32)[None, None, :]
    hz_alb = np.clip((yel * is_yel[:, :, None] + blk * (1.0 - is_yel[:, :, None])) * (0.90 + 0.18 * hz_n[:, :, None]), 0.04, 0.94)
    _save_pbr_set(
        "hazard_stripe",
        hz_alb,
        np.clip(0.50 + (hz_n - 0.5) * 0.18, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.full((S1K, S1K), 0.92, np.float32),
        np.clip(0.36 + (hz_n - 0.5) * 0.10, 0.18, 0.52),
        normal_strength=1.2,
    )

    # Decals, Banners & Indoor HDRI
    _generate_decal_walhalla_banner()
    _generate_decal_stage_banner()
    _generate_decal_cafe_sign()
    _generate_decal_exit_sign()
    _generate_indoor_env_hdri()

    # Copy subtle Luuke42 B&W graffiti stencil from Harzroll if available
    luuke_dst = os.path.join(TEX_DIR, "luuke42_graffiti.png")
    if os.path.exists(HARZROLL_LUUKE_PNG):
        shutil.copy2(HARZROLL_LUUKE_PNG, luuke_dst)
        print(f"[Braunschweig Decal] Copied luuke42_graffiti.png -> {luuke_dst}")
    else:
        print(f"[Braunschweig Decal] Warning: {HARZROLL_LUUKE_PNG} not found.")


# ==============================================================================
# 3. Blender 5.3 3D Indoor Architectural Props (Zero Riding-Line Interference!)
# ==============================================================================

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


def _create_obj(name: str, bm: bmesh.types.BMesh, uv_scale: float = 0.5, smooth: bool = False, keep_uvs: bool = False):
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


def _l2b(lx: float, ly: float, lz: float, s: float) -> Tuple[float, float, float]:
    """Layout coordinates (unscaled) -> Blender world coordinates (X_bl=-X_u, Y_bl=-Z_u, Z_bl=Y_u)."""
    return (-lx * s, -lz * s, ly * s)


def _bm_box(bm: bmesh.types.BMesh, center, size, bevel: float = 0.0) -> None:
    cx, cy, cz = center
    sx, sy, sz = size
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    if bevel > 0.0:
        verts = ret["verts"]
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)


def _bm_box_layout(bm: bmesh.types.BMesh, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, s: float, bevel: float = 0.0) -> None:
    cx = -0.5 * (x0 + x1) * s
    cy = -0.5 * (z0 + z1) * s
    cz = 0.5 * (y0 + y1) * s
    _bm_box(bm, (cx, cy, cz), (abs(x1 - x0) * s, abs(z1 - z0) * s, abs(y1 - y0) * s), bevel=bevel)


def _bm_strut_layout(bm: bmesh.types.BMesh, p0_l, p1_l, radius: float, s: float, segs: int = 8) -> None:
    v0 = Vector(_l2b(p0_l[0], p0_l[1], p0_l[2], s))
    v1 = Vector(_l2b(p1_l[0], p1_l[1], p1_l[2], s))
    diff = v1 - v0
    length = diff.length
    if length < 1e-4:
        return
    mid = (v0 + v1) * 0.5
    quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius * s, radius2=radius * s, depth=length, matrix=mat)


def _create_decal_quad_obj(
    name: str,
    p_bl_l: Tuple[float, float, float],
    p_br_l: Tuple[float, float, float],
    p_tr_l: Tuple[float, float, float],
    p_tl_l: Tuple[float, float, float],
    s: float,
) -> bpy.types.Object:
    """Create a UV-mapped decal/banner quad from unscaled layout corners (BL, BR, TR, TL from viewer's perspective)."""
    bm = bmesh.new()
    v0 = bm.verts.new(_l2b(*p_bl_l, s))
    v1 = bm.verts.new(_l2b(*p_br_l, s))
    v2 = bm.verts.new(_l2b(*p_tr_l, s))
    v3 = bm.verts.new(_l2b(*p_tl_l, s))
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


def _generate_decal_hilltown_banner() -> None:
    """1024x320 wide cream/terracotta 'hilltown' banner matching user_ref_01 & user_ref_02."""
    W, H = 1024, 320
    img = Image.new("RGBA", (W, H), (228, 222, 210, 255))
    n = _fbm(256, [(6, 0.5), (18, 0.35), (48, 0.15)], seed=9201)
    n_rs = np.array(Image.fromarray((n * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32) / 255.0
    arr = np.stack([
        np.clip(0.89 + (n_rs - 0.5) * 0.08, 0.2, 0.96),
        np.clip(0.87 + (n_rs - 0.5) * 0.08, 0.2, 0.95),
        np.clip(0.82 + (n_rs - 0.5) * 0.08, 0.2, 0.92),
        np.ones((H, W), np.float32),
    ], axis=-1)
    img = Image.fromarray((arr * 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(img)
    d.rectangle([10, 10, W - 10, H - 10], outline=(168, 86, 62, 210), width=5)
    f = _load_font(["impact.ttf", "arialbd.ttf"], 212)
    bb = d.textbbox((0, 0), "hilltown", font=f)
    d.text(((W - (bb[2] - bb[0])) // 2 - bb[0], (H - (bb[3] - bb[1])) // 2 - bb[1] - 8), "hilltown", fill=(182, 92, 68, 240), font=f)
    img.save(os.path.join(TEX_DIR, "hilltown_banner.png"), format="PNG", optimize=True)


def _generate_decal_skate_posters() -> None:
    """1024x320 row of framed skate/BMX event posters next to the hilltown banner."""
    W, H = 1024, 320
    img = Image.new("RGBA", (W, H), (218, 216, 210, 0))
    d = ImageDraw.Draw(img)
    posters = [
        ((30, 32, 185, 286), (34, 48, 72, 255), (235, 232, 224, 255), "SCW"),
        ((210, 32, 365, 286), (226, 220, 210, 255), (180, 52, 38, 255), "BMX"),
        ((390, 32, 545, 286), (32, 58, 92, 255), (236, 238, 242, 255), "JAM"),
        ((570, 32, 725, 286), (48, 48, 52, 255), (222, 178, 72, 255), "42"),
        ((750, 32, 905, 286), (34, 88, 62, 255), (242, 240, 232, 255), "OPEN"),
    ]
    f = _load_font(["impact.ttf", "arialbd.ttf"], 54)
    for (x0, y0, x1, y1), bg, fg, lbl in posters:
        d.rectangle([x0, y0, x1, y1], fill=bg, outline=(28, 28, 30, 255), width=6)
        d.ellipse([x0 + 24, y0 + 48, x1 - 24, y0 + 156], outline=fg, width=7)
        bb = d.textbbox((0, 0), lbl, font=f)
        d.text(((x0 + x1 - (bb[2] - bb[0])) // 2 - bb[0], y0 + 178), lbl, fill=fg, font=f)
    img.save(os.path.join(TEX_DIR, "skate_posters_row.png"), format="PNG", optimize=True)


def _generate_decal_house_rules() -> None:
    """512x320 white no-smoking / house rules sign on foreground-right black plywood wall."""
    W, H = 512, 320
    img = Image.new("RGBA", (W, H), (238, 238, 234, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([8, 8, W - 8, H - 8], outline=(40, 40, 42, 255), width=4)
    # Left & right red prohibition circles
    for cx in (148, 364):
        d.ellipse([cx - 64, 52, cx + 64, 180], outline=(196, 36, 34, 255), width=14)
        d.line([(cx - 46, 162), (cx + 46, 70)], fill=(196, 36, 34, 255), width=12)
    f = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 28)
    d.text((88, 224), "BITTE KEIN RAUCHEN", fill=(32, 32, 34, 255), font=f)
    d.text((132, 260), "UND ALKOHOL", fill=(32, 32, 34, 255), font=f)
    img.save(os.path.join(TEX_DIR, "house_rules_sign.png"), format="PNG", optimize=True)


def _generate_decal_back_banner() -> None:
    """1024x256 wide pale horizontal banner for the dark charcoal North back wall."""
    W, H = 1024, 256
    img = Image.new("RGBA", (W, H), (192, 190, 184, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([10, 10, W - 10, H - 10], outline=(52, 52, 56, 220), width=6)
    f = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 72)
    txt = "SKATEHALLE BRAUNSCHWEIG"
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((W - (bb[2] - bb[0])) // 2 - bb[0], (H - (bb[3] - bb[1])) // 2 - bb[1]), txt, fill=(44, 46, 50, 235), font=f)
    img.save(os.path.join(TEX_DIR, "walhalla_back_banner.png"), format="PNG", optimize=True)


def _generate_extra_photo_pbrs() -> None:
    """Bake 3 extra photo-matched PBR sets: white_ramp_side, north_back_wall, red_osb_patch + lighter dado/blue beam."""
    S1K = 1024
    # 1. White-painted ramp side wall (user_ref_01 & 02 left side hubba & runway!)
    n1 = _fbm(S1K, [(6, 0.5), (22, 0.35), (64, 0.15)], seed=7701)
    g1 = _aniso_grain(S1K, 14, 96, seed=7702)
    wv = np.clip(0.84 + (n1 - 0.5) * 0.08 + (g1 - 0.5) * 0.03, 0.62, 0.94)
    _save_pbr_set(
        "white_ramp_side",
        np.stack([wv * 1.00, wv * 0.99, wv * 0.96], axis=-1),
        np.clip(0.5 + (n1 - 0.5) * 0.14, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.clip(0.92 + (n1 - 0.5) * 0.08, 0.70, 1.0),
        np.clip(0.24 + (n1 - 0.5) * 0.06, 0.12, 0.38),
        normal_strength=1.4,
    )
    # 2. Dark charcoal North back masonry wall
    n2 = _fbm(S1K, [(5, 0.5), (18, 0.35), (56, 0.15)], seed=7703)
    dv = np.clip(0.25 + (n2 - 0.5) * 0.07, 0.12, 0.38)
    _save_pbr_set(
        "north_back_wall",
        np.stack([dv * 1.00, dv * 0.99, dv * 1.02], axis=-1),
        np.clip(0.5 + (n2 - 0.5) * 0.22, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.clip(0.88 + (n2 - 0.5) * 0.12, 0.62, 1.0),
        np.clip(0.18 + (n2 - 0.5) * 0.06, 0.08, 0.30),
        normal_strength=1.8,
    )
    # 3. Red-orange painted OSB side patch on foreground-right low quarter (user_ref_02!)
    n3 = _fbm(S1K, [(8, 0.45), (32, 0.35), (96, 0.20)], seed=7704)
    _save_pbr_set(
        "red_osb_patch",
        np.clip(np.stack([0.72 + (n3 - 0.5) * 0.14, 0.22 + (n3 - 0.5) * 0.08, 0.14 + (n3 - 0.5) * 0.06], axis=-1), 0.05, 0.92),
        np.clip(0.5 + (n3 - 0.5) * 0.28, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.full((S1K, S1K), 0.90, np.float32),
        np.clip(0.26 + (n3 - 0.5) * 0.08, 0.12, 0.40),
        normal_strength=2.2,
    )
    # Override cobalt-blue steel I-beams & lighter raw weathered grey concrete dado matching 2026 photos!
    nb = _fbm(S1K, [(6, 0.5), (24, 0.5)], seed=7705)
    _save_pbr_set(
        "blue_steel_beam",
        np.clip(np.stack([0.14 + (nb - 0.5) * 0.04, 0.32 + (nb - 0.5) * 0.05, 0.60 + (nb - 0.5) * 0.06], axis=-1), 0.05, 0.85),
        np.clip(0.5 + (nb - 0.5) * 0.10, 0.0, 1.0),
        np.full((S1K, S1K), 0.45, np.float32),
        np.full((S1K, S1K), 0.94, np.float32),
        np.clip(0.42 + (nb - 0.5) * 0.06, 0.25, 0.58),
        normal_strength=1.2,
    )
    nd = _fbm(S1K, [(6, 0.5), (20, 0.3), (64, 0.2)], seed=7706)
    gv = np.clip(0.48 + (nd - 0.5) * 0.14, 0.28, 0.68)
    _save_pbr_set(
        "wall_dado_dark",
        np.stack([gv * 1.02, gv * 1.00, gv * 0.96], axis=-1),
        np.clip(0.5 + (nd - 0.5) * 0.26, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.clip(0.86 + (nd - 0.5) * 0.12, 0.62, 1.0),
        np.clip(0.18 + (nd - 0.5) * 0.06, 0.08, 0.30),
        normal_strength=2.0,
    )
    # Darker painted black plywood for foreground-right entrance wall & manual pad
    ns = _fbm(S1K, [(6, 0.5), (24, 0.35), (64, 0.15)], seed=7707)
    sv = np.clip(0.16 + (ns - 0.5) * 0.06, 0.06, 0.28)
    _save_pbr_set(
        "stage_wood",
        np.stack([sv * 1.02, sv * 1.00, sv * 0.98], axis=-1),
        np.clip(0.5 + (ns - 0.5) * 0.18, 0.0, 1.0),
        np.zeros((S1K, S1K), np.float32),
        np.full((S1K, S1K), 0.90, np.float32),
        np.clip(0.28 + (ns - 0.5) * 0.08, 0.14, 0.42),
        normal_strength=1.7,
    )


def add_whyoland_indoor_props(layout: Dict) -> None:
    """Photo-matched 2026 Why'O'Land indoor props (ZERO hanging shoes, 11 trusses, couch, PA alcove, hilltown banner)."""
    s = float(layout.get("map_scale", 1.12))
    ey = float(layout["hall"]["eave_y"])
    ry = float(layout["hall"]["ridge_y"])

    def roof_y(x: float) -> float:
        return ry - (ry - ey) * (abs(x) / 14.0)

    # 1. Dense Diagonal Steel Lattice Webbing inside all 11 Ochre-Yellow Roof Trusses (spanning X=-14..+14!)
    bm_truss = bmesh.new()
    web_xs = [-14.0, -10.5, -7.0, -3.5, 0.0, 3.5, 7.0, 10.5, 14.0]
    truss_zs = [round(-24.0 + i * 4.8, 2) for i in range(11)]
    for tz in truss_zs:
        for i in range(len(web_xs) - 1):
            xa, xb = web_xs[i], web_xs[i + 1]
            ya_t = roof_y(xa) - 0.06
            yb_t = roof_y(xb) - 0.06
            if i % 2 == 0:
                _bm_strut_layout(bm_truss, (xa, 5.95, tz), (xb, yb_t, tz), 0.032, s, segs=6)
            else:
                _bm_strut_layout(bm_truss, (xa, ya_t, tz), (xb, 5.95, tz), 0.032, s, segs=6)
        if tz < 23.5:
            for lx in (-7.0, 0.0, 7.0):
                _bm_strut_layout(bm_truss, (lx, 5.95, tz), (lx, 5.95, tz + 4.8), 0.028, s, segs=6)
    _create_obj("scenery_truss_lattice_diag_truss_ochre_steel", bm_truss, uv_scale=0.8)

    # 2. Linear LED Tube Light Suspension Rods & Housing Hardware (24 fixtures!)
    bm_lamp_hw = bmesh.new()
    for lp in layout.get("ceiling_lights", []):
        lx, ly, lz = float(lp[0]), float(lp[1]), float(lp[2])
        ry_at = roof_y(lx) - 0.06
        for dz in (-1.05, 1.05):
            _bm_strut_layout(bm_lamp_hw, (lx, ly + 0.11, lz + dz), (lx, ry_at, lz + dz), 0.014, s, segs=6)
    _create_obj("scenery_lamp_hangers_blue_steel_beam", bm_lamp_hw, uv_scale=1.2)

    # 3. Thin Faded Yellow Warehouse Concrete Floor Lane Markings (exact photo detail!)
    bm_stripes = bmesh.new()
    for sx, z0, z1 in [(-2.6, -24.0, 21.0), (5.0, -20.0, 21.0)]:
        _bm_box_layout(bm_stripes, sx - 0.04, sx + 0.04, 0.002, 0.006, z0, z1, s)
    for sz, x0, x1 in [(-14.2, -3.5, 6.0), (3.8, -6.0, 6.8)]:
        _bm_box_layout(bm_stripes, x0, x1, 0.002, 0.006, sz - 0.04, sz + 0.04, s)
    _create_obj("scenery_floor_stripes_truss_ochre_steel", bm_stripes, uv_scale=0.6)

    # 4. Iconic Red-Orange Painted OSB Patch on South Front Face of Low Right Quarter (user_ref_02!)
    bm_red = bmesh.new()
    _bm_box_layout(bm_red, 6.8, 8.4, 0.0, 0.88, -14.08, -13.98, s)
    _create_obj("scenery_red_patch_red_osb_patch", bm_red, uv_scale=0.8)

    # 5. Front-Left Spectator Lounge Couch resting on top of west_couch_deck (x=[-13.7..-12.3], z=[-19.8..-16.2], y=1.45)
    bm_couch = bmesh.new()
    _bm_box_layout(bm_couch, -13.75, -12.70, 1.45, 1.88, -19.8, -16.2, s, bevel=0.04)
    _bm_box_layout(bm_couch, -13.85, -13.52, 1.86, 2.38, -19.8, -16.2, s, bevel=0.04)
    _bm_box_layout(bm_couch, -13.78, -12.70, 1.86, 2.15, -19.95, -19.65, s, bevel=0.03)
    _bm_box_layout(bm_couch, -13.78, -12.70, 1.86, 2.15, -16.35, -16.05, s, bevel=0.03)
    _create_obj("scenery_lounge_couch_raw_wood_side", bm_couch, uv_scale=1.1)

    # 6. Right-Side DJ/PA Storage Alcove under fg_right_alcove_deck (x=[8.4..14.0], z=[-19.2..-14.2], y=[0..2.45])
    # Cobalt-blue metal storage cabinet/door against East white wall + black PA speaker stacks + flight case!
    bm_alc_dark = bmesh.new()
    bm_alc_blue = bmesh.new()
    bm_alc_metal = bmesh.new()
    # Dark interior backing framing
    _bm_box_layout(bm_alc_dark, 8.6, 13.8, 0.0, 2.45, -19.2, -19.05, s)
    _bm_box_layout(bm_alc_dark, 8.6, 13.8, 0.0, 2.45, -14.35, -14.20, s)
    # Twin PA Speaker stacks & black flight case inside alcove
    _bm_box_layout(bm_alc_dark, 9.2, 10.1, 0.0, 1.55, -18.3, -17.3, s, bevel=0.02)
    _bm_box_layout(bm_alc_dark, 10.4, 11.4, 0.0, 1.05, -18.4, -17.4, s, bevel=0.02)
    _bm_box_layout(bm_alc_metal, 9.15, 9.22, 0.12, 1.45, -18.2, -17.4, s)
    # Iconic cobalt-blue metal cabinet/locker door beside alcove (visible in user_ref_01 right wall!)
    _bm_box_layout(bm_alc_blue, 13.45, 13.98, 0.0, 2.38, -16.8, -15.3, s, bevel=0.015)
    # Wooden alcove front support beam
    _bm_box_layout(bm_alc_dark, 8.40, 8.65, 0.0, 2.45, -19.2, -18.95, s)
    _bm_box_layout(bm_alc_dark, 8.40, 8.65, 0.0, 2.45, -14.45, -14.20, s)
    _create_obj("scenery_alcove_pa_stage_wood", bm_alc_dark, uv_scale=1.0)
    _create_obj("scenery_alcove_blue_locker_blue_steel_beam", bm_alc_blue, uv_scale=1.0)
    _create_obj("scenery_alcove_metal_coping_steel", bm_alc_metal, uv_scale=1.4)

    # 7. Crisp Photo-Matched Wall Banners & Signs!
    # (a) 'hilltown' banner on West white wall right above front-left couch deck (x=-13.86, z=[-21.2..-14.6], y=[3.05..4.85], facing +X!)
    _create_decal_quad_obj(
        "scenery_banner_hilltown",
        (-13.86, 3.05, -21.2), (-13.86, 3.05, -14.6),
        (-13.86, 4.85, -14.6), (-13.86, 4.85, -21.2),
        s,
    )
    # (b) Row of framed skate posters next to 'hilltown' along West brick wall (z=[-13.8..-7.0], y=[3.05..4.65], facing +X!)
    _create_decal_quad_obj(
        "scenery_banner_posters",
        (-13.86, 3.05, -13.8), (-13.86, 3.05, -7.0),
        (-13.86, 4.65, -7.0), (-13.86, 4.65, -13.8),
        s,
    )
    # (c) White No-Smoking / House Rules sign on foreground-right black plywood wall (z=-22.10, x=[5.8..7.6], y=[0.32..1.18], facing +Z / viewer looking -Z or wait — facing North!)
    _create_decal_quad_obj(
        "scenery_sign_house_rules",
        (7.6, 0.32, -22.10), (5.8, 0.32, -22.10),
        (5.8, 1.18, -22.10), (7.6, 1.18, -22.10),
        s,
    )
    # Also mirrored copy on South face (z=-22.49) so user_ref_01 foreground deck vantage sees it cleanly!
    _create_decal_quad_obj(
        "scenery_sign_house_rules_s",
        (5.8, 0.32, -22.49), (7.6, 0.32, -22.49),
        (7.6, 1.18, -22.49), (5.8, 1.18, -22.49),
        s,
    )
    # (d) Wide pale horizontal banner across dark charcoal North back wall (z=26.86, x=[-8.5..+8.5], y=[3.65..5.25], facing -Z!)
    _create_decal_quad_obj(
        "scenery_banner_back_wall",
        (-8.5, 3.65, 26.86), (8.5, 3.65, 26.86),
        (8.5, 5.25, 26.86), (-8.5, 5.25, 26.86),
        s,
    )

    print("[Braunschweig 3D] Added 11 trusses, 24 LED hangers, yellow lane lines, OSB red patch, couch, PA/blue-locker alcove & photo-matched banners.")


# ==============================================================================
# 4. Principled BSDF PBR Material Wiring & Low-Draw-Call Browsergame GLB Export
# ==============================================================================

def _make_orm_jpg(mask_path: str, out_orm_path: str, max_res: int = 512) -> Optional[str]:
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
    Image.fromarray(orm, mode="RGB").save(out_orm_path, format="JPEG", quality=85, optimize=True)
    return out_orm_path


def _downscale_image(src_path: str, dst_path: str, max_res: int = 1024, keep_alpha: bool = False) -> str:
    im = Image.open(src_path)
    w, h = im.size
    if max(w, h) > max_res:
        scale = max_res / float(max(w, h))
        im = im.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.LANCZOS)
    if keep_alpha:
        im.convert("RGBA").save(dst_path, format="PNG", optimize=True)
    else:
        im.convert("RGB").save(dst_path, format="JPEG", quality=85, optimize=True)
    return dst_path


def _build_scene_materials(glb_cache_dir: str, max_res: int = 1024) -> Dict[str, bpy.types.Material]:
    img_cache: Dict[Tuple[str, bool], bpy.types.Image] = {}

    def load_img(path: str, is_srgb: bool, keep_alpha: bool = False, res_cap: int = max_res) -> Optional[bpy.types.Image]:
        if not os.path.exists(path):
            return None
        ext = ".png" if keep_alpha else ".jpg"
        base = os.path.splitext(os.path.basename(path))[0]
        actual = os.path.join(glb_cache_dir, f"{base}_{res_cap}{ext}")
        if not os.path.exists(actual):
            _downscale_image(path, actual, max_res=res_cap, keep_alpha=keep_alpha)
        key = (actual, is_srgb)
        if key in img_cache:
            return img_cache[key]
        img = bpy.data.images.load(actual, check_existing=True)
        img.colorspace_settings.name = 'sRGB' if is_srgb else 'Non-Color'
        img_cache[key] = img
        return img

    def make_pbr(
        name: str,
        prefix: str,
        uv_tile: Tuple[float, float] = (1.0, 1.0),
        base_rough: float = 0.65,
        base_metal: float = 0.0,
        normal_strength: float = 0.85,
        emissive_col: Optional[Tuple[float, float, float]] = None,
        emissive_strength: float = 0.0,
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

        uv_node = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_tile[0], uv_tile[1], 1.0)
        nt.links.new(uv_node.outputs["UV"], mapping.inputs["Vector"])

        alb_img = load_img(os.path.join(TEX_DIR, f"{prefix}_albedo.png"), is_srgb=True, res_cap=max_res)
        if alb_img is not None:
            tex_a = nt.nodes.new("ShaderNodeTexImage")
            tex_a.image = alb_img
            nt.links.new(mapping.outputs["Vector"], tex_a.inputs["Vector"])
            nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])

        nrm_img = load_img(os.path.join(TEX_DIR, f"{prefix}_normal.png"), is_srgb=False, res_cap=min(512, max_res))
        if nrm_img is not None:
            tex_n = nt.nodes.new("ShaderNodeTexImage")
            tex_n.image = nrm_img
            nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
            nrm_map = nt.nodes.new("ShaderNodeNormalMap")
            nrm_map.inputs["Strength"].default_value = normal_strength
            nt.links.new(tex_n.outputs["Color"], nrm_map.inputs["Color"])
            nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

        msk_path = os.path.join(TEX_DIR, f"{prefix}_hdrp_maskmap.png")
        if os.path.exists(msk_path):
            orm_path = os.path.join(glb_cache_dir, f"{prefix}_orm_512.jpg")
            if not os.path.exists(orm_path):
                _make_orm_jpg(msk_path, orm_path, max_res=512)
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

        if emissive_col is not None and emissive_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = (emissive_col[0], emissive_col[1], emissive_col[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emissive_strength
        return mat

    def make_decal(name: str, filename: str, rough: float = 0.65, keep_alpha: bool = False, emissive: float = 0.0) -> bpy.types.Material:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0
        img = load_img(os.path.join(TEX_DIR, filename), is_srgb=True, keep_alpha=keep_alpha, res_cap=max_res)
        if img is not None:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            tex.extension = 'CLIP'
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            if keep_alpha:
                nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
                if hasattr(mat, "surface_render_method"):
                    mat.surface_render_method = 'BLENDED'
            if emissive > 0.0:
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = emissive
        return mat

    def make_emissive_lamp(name: str) -> bpy.types.Material:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (1.0, 0.97, 0.90, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.20
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.95, 0.84, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 2.4
        return mat

    # Base OBJ UVs are ~0.5 per meter -> tile scale ~0.85 covers ~2.35 m per 2K texture sheet!
    return {
        "Mat_BS_BirchPlywood": make_pbr("Mat_BS_BirchPlywood", "birch_plywood", (0.75, 0.75), 0.58, 0.0, 0.75),
        "Mat_BS_DarkRamp": make_pbr("Mat_BS_DarkRamp", "dark_ramp_surface", (0.75, 0.75), 0.52, 0.0, 0.75),
        "Mat_BS_RawWood": make_pbr("Mat_BS_RawWood", "raw_wood_side", (0.85, 0.85), 0.76, 0.0, 0.85),
        "Mat_BS_HallFloor": make_pbr("Mat_BS_HallFloor", "hall_concrete_floor", (0.42, 0.42), 0.62, 0.0, 0.85),
        "Mat_BS_WhiteWall": make_pbr("Mat_BS_WhiteWall", "white_hall_wall", (0.65, 0.65), 0.85, 0.0, 0.85),
        "Mat_BS_WallDado": make_pbr("Mat_BS_WallDado", "wall_dado_dark", (0.75, 0.75), 0.80, 0.0, 0.80),
        "Mat_BS_RoofDeck": make_pbr("Mat_BS_RoofDeck", "roof_deck_light", (0.55, 0.55), 0.64, 0.44, 0.95),
        "Mat_BS_TrussOchre": make_pbr("Mat_BS_TrussOchre", "truss_ochre_steel", (0.90, 0.90), 0.60, 0.45, 0.75),
        "Mat_BS_BlueBeam": make_pbr("Mat_BS_BlueBeam", "blue_steel_beam", (0.90, 0.90), 0.56, 0.56, 0.70),
        "Mat_BS_RedCrane": make_pbr("Mat_BS_RedCrane", "red_crane_beam", (0.90, 0.90), 0.60, 0.46, 0.75),
        "Mat_BS_CopingSteel": make_pbr("Mat_BS_CopingSteel", "coping_steel", (1.35, 1.35), 0.30, 0.88, 0.55),
        "Mat_BS_SteelPlate": make_pbr("Mat_BS_SteelPlate", "steel_plate", (1.20, 1.20), 0.36, 0.84, 0.50),
        "Mat_BS_FrostedWindow": make_pbr("Mat_BS_FrostedWindow", "frosted_window", (0.45, 0.45), 0.28, 0.0, 0.65, emissive_col=(0.86, 0.93, 1.0), emissive_strength=1.35),
        "Mat_BS_StageWood": make_pbr("Mat_BS_StageWood", "stage_wood", (0.85, 0.85), 0.72, 0.0, 0.80),
        "Mat_BS_WhiteRampSide": make_pbr("Mat_BS_WhiteRampSide", "white_ramp_side", (0.75, 0.75), 0.76, 0.0, 0.75),
        "Mat_BS_NorthBackWall": make_pbr("Mat_BS_NorthBackWall", "north_back_wall", (0.65, 0.65), 0.82, 0.0, 0.80),
        "Mat_BS_RedOsbPatch": make_pbr("Mat_BS_RedOsbPatch", "red_osb_patch", (0.85, 0.85), 0.74, 0.0, 0.85),
        "Mat_BS_BurgundyPanel": make_pbr("Mat_BS_BurgundyPanel", "burgundy_wall_panel", (0.85, 0.85), 0.74, 0.0, 0.75),
        "Mat_BS_HazardStripe": make_pbr("Mat_BS_HazardStripe", "hazard_stripe", (1.0, 1.0), 0.62, 0.0, 0.65),
        "Mat_BS_EmissiveLamp": make_emissive_lamp("Mat_BS_EmissiveLamp"),
        "Mat_BS_BannerHilltown": make_decal("Mat_BS_BannerHilltown", "hilltown_banner.png", rough=0.82, keep_alpha=False),
        "Mat_BS_SkatePosters": make_decal("Mat_BS_SkatePosters", "skate_posters_row.png", rough=0.72, keep_alpha=True),
        "Mat_BS_HouseRules": make_decal("Mat_BS_HouseRules", "house_rules_sign.png", rough=0.65, keep_alpha=False),
        "Mat_BS_BackBanner": make_decal("Mat_BS_BackBanner", "walhalla_back_banner.png", rough=0.80, keep_alpha=False),
        "Mat_BS_BannerWalhalla": make_decal("Mat_BS_BannerWalhalla", "walhalla_banner.png", rough=0.82, keep_alpha=False),
        "Mat_BS_BannerStage": make_decal("Mat_BS_BannerStage", "whyoland_stage_banner.png", rough=0.80, keep_alpha=False),
        "Mat_BS_SignCafe": make_decal("Mat_BS_SignCafe", "cafe_sign_walhalla.png", rough=0.80, keep_alpha=False),
        "Mat_BS_SignExit": make_decal("Mat_BS_SignExit", "exit_sign_green.png", rough=0.35, keep_alpha=False, emissive=0.75),
        "Mat_BS_Luuke42": make_decal("Mat_BS_Luuke42", "luuke42_graffiti.png", rough=0.78, keep_alpha=True),
    }


def _resolve_material_key(obj_name: str) -> Tuple[str, str]:
    """Return (material_name, collider_bucket_tag) preserving rideable vs non-colliding scenery separation."""
    n = obj_name.lower()
    is_scenery = n.startswith("scenery_")

    if "banner_hilltown" in n:
        return "Mat_BS_BannerHilltown", "scenery_banner_hilltown"
    if "banner_posters" in n:
        return "Mat_BS_SkatePosters", "scenery_banner_posters"
    if "sign_house_rules" in n:
        return "Mat_BS_HouseRules", "scenery_sign_house_rules"
    if "banner_back_wall" in n:
        return "Mat_BS_BackBanner", "scenery_banner_back_wall"
    if "white_ramp_side" in n:
        return "Mat_BS_WhiteRampSide", "obst_white_ramp_side"
    if "north_back_wall" in n:
        return "Mat_BS_NorthBackWall", "hall_north_back_wall"
    if "red_osb_patch" in n:
        return "Mat_BS_RedOsbPatch", "scenery_red_osb_patch"
    if "banner_walhalla" in n:
        return "Mat_BS_BannerWalhalla", "scenery_banner_walhalla"
    if "banner_stage_whyoland" in n:
        return "Mat_BS_BannerStage", "scenery_banner_stage"
    if "sign_cafe_menu" in n:
        return "Mat_BS_SignCafe", "scenery_sign_cafe"
    if "sign_exit_green" in n:
        return "Mat_BS_SignExit", "scenery_sign_exit"
    if "luuke42" in n:
        return "Mat_BS_Luuke42", "scenery_decal_luuke42"
    if "emissive_lamp" in n:
        return "Mat_BS_EmissiveLamp", "scenery_emissive_lamp"
    if "frosted_window" in n:
        return "Mat_BS_FrostedWindow", "scenery_window_glass"
    if "floor_stripes" in n:
        return "Mat_BS_TrussOchre", "scenery_floor_stripes"
    if "hazard_stripe" in n:
        return "Mat_BS_HazardStripe", "scenery_safety_columns"
    if "steel_plate" in n:
        return "Mat_BS_SteelPlate", "scenery_steel_plates"
    if "truss_ochre_steel" in n:
        return "Mat_BS_TrussOchre", "scenery_truss_ochre"
    if "blue_steel_beam" in n:
        return "Mat_BS_BlueBeam", "scenery_blue_beams"
    if "red_crane_beam" in n:
        return "Mat_BS_RedCrane", "scenery_red_crane"
    if "roof_deck_light" in n:
        return "Mat_BS_RoofDeck", "hall_roof_deck"
    if "burgundy_wall_panel" in n:
        return "Mat_BS_BurgundyPanel", "scenery_burgundy" if is_scenery else "obst_burgundy_panel"
    if "dark_ramp_surface" in n:
        return "Mat_BS_DarkRamp", "obst_dark_ramp_wood"
    if "birch_plywood" in n:
        return "Mat_BS_BirchPlywood", "obst_birch_plywood"
    if "stage_wood" in n:
        return "Mat_BS_StageWood", "obst_stage_wood"
    if "raw_wood_side" in n:
        return "Mat_BS_RawWood", "scenery_wood_props" if is_scenery else "obst_raw_wood"
    if "hall_concrete_floor" in n:
        return "Mat_BS_HallFloor", "pad_hall_concrete_floor"
    if "wall_dado_dark" in n:
        return "Mat_BS_WallDado", "scenery_dark_props" if is_scenery else "hall_wall_dado"
    if "white_hall_wall" in n:
        return "Mat_BS_WhiteWall", "hall_wall_white"
    if "coping_steel" in n or n.startswith("rail_") or n.startswith("coping_"):
        return "Mat_BS_CopingSteel", "scenery_stage_metal" if is_scenery else "metal_coping_rails"
    return "Mat_BS_BirchPlywood", "obst_birch_plywood"


def build_merged_scene_nodes(max_tex_res: int = 1024) -> Tuple[List[bpy.types.Object], str]:
    """Assign materials and join meshes into 27 clean semantic draw-call buckets (preserving smooth normals)."""
    tmp_dir = tempfile.mkdtemp(prefix="braunschweig_glb_")
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m, do_unlink=True)
    mats = _build_scene_materials(tmp_dir, max_res=max_tex_res)

    buckets: Dict[Tuple[str, str], List[bpy.types.Object]] = {}
    for obj in list(bpy.data.objects):
        if obj.type != 'MESH' or len(obj.data.polygons) == 0:
            continue
        mat_name, node_name = _resolve_material_key(obj.name)
        mat = mats[mat_name]
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        buckets.setdefault((mat_name, node_name), []).append(obj)

    merged_objs: List[bpy.types.Object] = []
    for (mat_name, node_name), objs in sorted(buckets.items()):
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
        joined.name = node_name
        merged_objs.append(joined)

    return merged_objs, tmp_dir


def export_merged_obj_and_glb(max_tex_res: int = 1024) -> Tuple[int, int]:
    """Export BOTH clean 27-group HDRP OBJ and 27-node 1024px embedded-PBR browsergame GLB."""
    merged_objs, tmp_dir = build_merged_scene_nodes(max_tex_res=max_tex_res)
    try:
        bpy.ops.object.select_all(action='DESELECT')
        for o in merged_objs:
            o.select_set(True)

        # 1. Export clean 27-group OBJ for Unity HDRP (low draw calls -> Performance Score ~100/100!)
        bpy.ops.wm.obj_export(
            filepath=OBJ_PATH,
            export_selected_objects=True,
            export_materials=False,
            export_normals=True,
            export_uv=True,
            export_object_groups=True,
            export_triangulated_mesh=True,
        )
        obj_size = os.path.getsize(OBJ_PATH)
        print(f"[Braunschweig Blender 5.3] Exported {len(merged_objs)}-group HDRP OBJ -> {OBJ_PATH} ({obj_size / (1024*1024):.2f} MB)")

        # 2. Export clean 27-node GLB with embedded 1024px PBR textures for Three.js browsergame
        bpy.ops.export_scene.gltf(
            filepath=GLB_PATH,
            export_format='GLB',
            use_selection=True,
            export_yup=True,
            export_materials='EXPORT',
            export_image_format='AUTO',
            export_jpeg_quality=82,
            export_animations=False,
        )
        glb_size = os.path.getsize(GLB_PATH)
        mb = glb_size / (1024.0 * 1024.0)
        print(f"[Braunschweig GLB] Exported {len(merged_objs)} merged nodes -> {GLB_PATH} ({mb:.2f} MB)")
        if mb > 20.0:
            raise RuntimeError(f"GLB size {mb:.2f} MB exceeded 20 MB limit!")
    finally:
        for o in merged_objs:
            md = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if md and md.users == 0:
                bpy.data.meshes.remove(md)
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return obj_size, glb_size


def run_pipeline() -> None:
    import sys
    skip_tex = "--skip-textures" in sys.argv
    if not os.path.exists(BASE_OBJ_PATH):
        raise FileNotFoundError(f"Base OBJ missing: {BASE_OBJ_PATH}")
    with open(LAYOUT_PATH, "r", encoding="utf-8") as fh:
        layout = json.load(fh)

    if not skip_tex:
        print("[Braunschweig Blender 5.3] === Step 1: Baking 2K Photo-Matched PBR Texture Suite & Decals ===")
        generate_all_braunschweig_textures()
    else:
        print("[Braunschweig Blender 5.3] === Step 1: Reusing 2K PBR Textures + refreshing photo-matched extras ===")
    _generate_extra_photo_pbrs()
    _generate_decal_hilltown_banner()
    _generate_decal_skate_posters()
    _generate_decal_house_rules()
    _generate_decal_back_banner()

    print("[Braunschweig Blender 5.3] === Step 2: Importing Preserved Base OBJ & Adding 3D Indoor Props ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=BASE_OBJ_PATH, use_split_objects=True, use_split_groups=True)

    all_pts = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' for v in o.data.vertices]
    xs = [p.x for p in all_pts]
    ys = [p.y for p in all_pts]
    zs = [p.z for p in all_pts]
    print(
        f"[Braunschweig Blender 5.3] Imported {len(bpy.data.objects)} objects from base OBJ. "
        f"World BBox: X=[{min(xs):.2f}..{max(xs):.2f}], Y=[{min(ys):.2f}..{max(ys):.2f}], Z=[{min(zs):.2f}..{max(zs):.2f}]"
    )

    add_whyoland_indoor_props(layout)

    print("[Braunschweig Blender 5.3] === Step 3: Exporting Clean 27-Group HDRP OBJ & Browsergame GLB ===")
    export_merged_obj_and_glb(max_tex_res=1024)


if __name__ == "__main__":
    run_pipeline()
