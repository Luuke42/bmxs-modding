"""Photorealistic 1024px HDRP PBR Texture Suite for Garden Miniramp.

Uses the AI-generated photorealistic wood & grass source textures (stored in source_textures/)
and synthesizes seamless tileable Albedo + Tangent-Space Normal + HDRP MaskMap textures,
plus matching dark stained structural timber, roof slate, galvanized coping, and gravel path.
"""
from __future__ import annotations

import math
import os
import sys
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))

from mesh_utils import height_to_normal, pack_hdrp_mask_map  # noqa: E402

SIZE = 1024


def _make_seamless_tile(img: Image.Image, size: int = SIZE, blend_px: int = 84) -> np.ndarray:
    """Make a flat orthographic photo seamlessly tileable via half-offset cosine edge crossfade."""
    im = img.convert("RGB").resize((size, size), Image.LANCZOS)
    arr = np.array(im, dtype=np.float32)

    # Half-shifted copy hides the outer border seams inside the center where we smoothly blend
    shifted = np.roll(np.roll(arr, size // 2, axis=0), size // 2, axis=1)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    dx = np.minimum(xx, size - 1 - xx)
    dy = np.minimum(yy, size - 1 - yy)
    wx = np.clip(dx / blend_px, 0.0, 1.0)
    wy = np.clip(dy / blend_px, 0.0, 1.0)
    # Smoothstep cosine ramp: 1 in interior, 0 at outer border
    wx = 0.5 - 0.5 * np.cos(wx * math.pi)
    wy = 0.5 - 0.5 * np.cos(wy * math.pi)
    w = (wx * wy)[..., None]

    # Blend near outer edges with shifted interior, then shift back
    blended = arr * w + shifted * (1.0 - w)
    return np.clip(blended, 0.0, 255.0)


def _derive_height_from_rgb(rgb: np.ndarray, highpass_sigma: float = 18.0) -> np.ndarray:
    """Extract high-frequency micro-detail heightmap (flat macro profile -> crisp non-wavy normals)."""
    luma = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    blur_im = Image.fromarray(np.clip(luma * 255.0, 0, 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(radius=highpass_sigma)
    )
    blur = np.array(blur_im, dtype=np.float32) / 255.0
    hp = luma - blur
    # Normalize around 0.5 with safe contrast
    h = np.clip(0.5 + hp * 2.2, 0.0, 1.0)
    return h


def _save_pbr(
    out_dir: str,
    name: str,
    rgb: np.ndarray,
    height: np.ndarray,
    ao: np.ndarray,
    rough: np.ndarray,
    metallic: np.ndarray | None = None,
    normal_strength: float = 1.6,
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


def _process_ai_texture(
    src_path: str,
    out_dir: str,
    name: str,
    rough_base: float,
    rough_var: float,
    normal_strength: float,
    rgb_scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    blend_px: int = 72,
    highpass_sigma: float = 14.0,
) -> Image.Image:
    rgb = _make_seamless_tile(Image.open(src_path), SIZE, blend_px=blend_px)
    rgb = np.clip(rgb * np.array(rgb_scale, dtype=np.float32)[None, None, :], 0.0, 255.0)
    h = _derive_height_from_rgb(rgb, highpass_sigma=highpass_sigma)
    ao = np.clip(0.76 + 0.24 * h, 0.45, 1.0)
    rough = np.clip(rough_base + (0.5 - h) * rough_var, 0.25, 0.98)
    return _save_pbr(out_dir, name, rgb, h, ao, rough, normal_strength=normal_strength)


def generate_roof_slate(out_dir: str) -> Image.Image:
    """Modern dark charcoal German clay/slate roof tiles for the 2-story timber house."""
    rng = np.random.default_rng(701)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    cols, rows = 10, 8
    cw, ch = SIZE / cols, SIZE / rows
    u_col = (xx % cw) / cw
    v_row = (yy % ch) / ch
    wave = 0.5 + 0.5 * np.sin(2.0 * math.pi * u_col)
    step = np.clip(v_row / 0.14, 0.0, 1.0)
    micro = rng.normal(0.0, 1.0, (SIZE, SIZE)).astype(np.float32)

    luma = (48.0 + 14.0 * wave + 3.0 * micro) * (0.72 + 0.28 * step)
    rgb = np.stack([luma * 0.98, luma * 1.00, luma * 1.05], -1)
    h = np.clip((0.35 + 0.40 * wave) * step + 0.015 * micro, 0.0, 1.0)
    ao = np.clip(0.48 + 0.52 * step, 0.25, 1.0)
    rough = np.clip(0.62 + 0.12 * (1.0 - wave), 0.40, 0.90)
    return _save_pbr(out_dir, "roof_slate", rgb, h, ao, rough, normal_strength=3.6)


def generate_coping_steel(out_dir: str) -> Image.Image:
    """Crisp brushed galvanized steel coping pipe."""
    rng = np.random.default_rng(702)
    fine = rng.normal(0.0, 1.0, (SIZE, SIZE)).astype(np.float32)
    luma = 174.0 + 8.0 * fine
    rgb = np.stack([luma * 0.99, luma * 1.00, luma * 1.02], -1)
    h = np.clip(0.5 + 0.03 * fine, 0.0, 1.0)
    ao = np.full_like(h, 0.94)
    rough = np.clip(0.32 + 0.04 * fine, 0.18, 0.55)
    met = np.full_like(h, 0.88)
    return _save_pbr(out_dir, "coping_steel", rgb, h, ao, rough, metallic=met, normal_strength=1.0)


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    src_dir = os.path.join(HERE, "source_textures")

    tiles: List[Tuple[str, Image.Image]] = []
    # 1. AI Dark Stained Skatepark Plywood (riding surface -- slightly lighter & smoother satin)
    tiles.append((
        "dark_wood_ramp",
        _process_ai_texture(
            os.path.join(src_dir, "garden_dark_wood_ramp.jpg"),
            out_dir, "dark_wood_ramp",
            rough_base=0.56, rough_var=0.16, normal_strength=1.35,
            rgb_scale=(1.12, 1.08, 1.04), blend_px=48, highpass_sigma=12.0,
        ),
    ))
    # 2. Dark Wood Deck & Framing (richer espresso timber derived from AI wood)
    tiles.append((
        "dark_wood_deck",
        _process_ai_texture(
            os.path.join(src_dir, "garden_dark_wood_ramp.jpg"),
            out_dir, "dark_wood_deck",
            rough_base=0.68, rough_var=0.18, normal_strength=1.75,
            rgb_scale=(0.94, 0.90, 0.86), blend_px=48, highpass_sigma=14.0,
        ),
    ))
    # 3. Dark Timber Posts & Railings / Terrace (warm oiled walnut-brown plank look derived from AI siding)
    tiles.append((
        "dark_wood_timber",
        _process_ai_texture(
            os.path.join(src_dir, "garden_house_wood_cladding.jpg"),
            out_dir, "dark_wood_timber",
            rough_base=0.72, rough_var=0.18, normal_strength=2.2,
            rgb_scale=(0.48, 0.44, 0.40), blend_px=36, highpass_sigma=16.0,
        ),
    ))
    # 4. AI Warm Larch/Cedar Vertical House Siding Cladding (2-story single-family house!)
    tiles.append((
        "house_wood_cladding",
        _process_ai_texture(
            os.path.join(src_dir, "garden_house_wood_cladding.jpg"),
            out_dir, "house_wood_cladding",
            rough_base=0.70, rough_var=0.16, normal_strength=2.4,
            rgb_scale=(1.00, 1.00, 1.00), blend_px=32, highpass_sigma=16.0,
        ),
    ))
    # 5. AI Photorealistic Green Backyard Lawn Grass
    tiles.append((
        "garden_grass",
        _process_ai_texture(
            os.path.join(src_dir, "garden_lush_grass.jpg"),
            out_dir, "garden_grass",
            rough_base=0.86, rough_var=0.12, normal_strength=2.5,
            rgb_scale=(0.95, 0.98, 0.92), blend_px=84, highpass_sigma=10.0,
        ),
    ))
    tiles.append(("roof_slate", generate_roof_slate(out_dir)))
    tiles.append(("coping_steel", generate_coping_steel(out_dir)))

    # Contact sheet
    cell, pad, cols = 220, 12, 4
    rows = (len(tiles) + cols - 1) // cols
    W = pad + cols * (cell + pad)
    H = 42 + rows * (cell + 24 + pad) + pad
    sheet = Image.new("RGB", (W, H), (22, 24, 22))
    draw = ImageDraw.Draw(sheet)
    draw.text((pad, 12), "Garden Miniramp - AI-Generated Photorealistic Wood & Grass PBR Texture Suite (1024px)", fill=(238, 240, 232))
    for i, (label, im) in enumerate(tiles):
        r, c = divmod(i, cols)
        x = pad + c * (cell + pad)
        y = 40 + r * (cell + 24 + pad)
        sheet.paste(im.resize((cell, cell), Image.LANCZOS), (x, y))
        draw.rectangle([x, y, x + cell, y + cell], outline=(72, 78, 72))
        draw.text((x + 4, y + cell + 5), label, fill=(216, 222, 212))
    sheet.save(os.path.join(out_dir, "textures_preview.png"))
    print(f"[Garden Miniramp Textures] Generated {len(tiles)} PBR sets -> {out_dir}")


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
