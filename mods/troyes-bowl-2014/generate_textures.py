"""Tileable PBR textures calibrated directly to the user's reference photos of:
  1. Bowl de Troyes (2014) — raw weathered light-grey poured concrete, darker weathered flatbottom,
     poured vertical wall concrete, brushed deck slabs, rusty steel hubba angle, dark reddish-brown
     far plaza paving, coarse grey-brown gravel border, and classic Champagne stucco apartments.
  2. Skatepark de La Chapelle-Saint-Luc — smooth slick light-grey helicopter-troweled concrete,
     signature coral-red pigmented concrete ledges, warm cream-beige limestone planter boxes,
     dark planter soil, and rust-brown steel light poles.

Third-party graffiti artwork visible in the photos is intentionally not copied (open-source hygiene);
raw concrete aging, trowel texture, tire/wax scuffs, and subtle weathered paint patina are generated
procedurally.
"""
from __future__ import annotations

import importlib.util
import os

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "silberhoehe_tex",
    os.path.join(HERE, "..", "silberhoehe-skatepark", "generate_textures.py"),
)
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)
SIZE = st.SIZE


def bowl_concrete(out_dir: str) -> None:
    """Troyes Bowl 2014 transitions & spines: weathered raw light-grey concrete with scuff patina."""
    rng = np.random.default_rng(201411)
    band = st._noise(rng)
    big, mid, fine = band(125.0), band(24.0), band(1.8)
    grit = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    scuff = np.clip((band(12.0, sx=0.25, sy=1.0) - 0.72) * 0.65, 0.0, 1.0)
    weather = np.clip((band(62.0) - 0.52) * 0.48, 0.0, 1.0)
    pores = (rng.random((SIZE, SIZE)) < 0.006).astype(np.float32)
    luma = 166.0 + 12.0 * big + 6.5 * mid + 4.0 * fine + 3.0 * grit - 22.0 * scuff - 15.0 * weather - 26.0 * pores
    # Warm-neutral weathered French concrete matching Photos 1-3
    rgb = np.stack([luma * 1.018, luma * 1.002, luma * 0.968], -1)
    height = 0.54 + 0.04 * mid + 0.035 * fine + 0.025 * grit - 0.14 * pores
    ao = np.clip(0.94 - 0.08 * scuff - 0.06 * weather - 0.28 * pores, 0.0, 1.0)
    rough = np.clip(0.65 + 0.08 * mid + 0.10 * scuff + 0.06 * weather, 0.42, 0.95)
    st._save(out_dir, "bowl_concrete", rgb, height, ao, rough, strength=1.9)


def bowl_flatbottom(out_dir: str) -> None:
    """Troyes Bowl flatbottom & plaza floor: weathered concrete with saw-cut joints, tire tracks & rain stains."""
    rng = np.random.default_rng(201412)
    band = st._noise(rng)
    cell, joint, edge = st._grid(1, 1, False, joint_px=1.6, chamfer_px=2.2)
    big, mid, fine = band(110.0), band(22.0), band(1.6)
    grit = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    rubber = np.clip((band(9.0, sx=0.22, sy=0.95) - 0.78) * 0.75, 0.0, 1.0)
    stain = np.clip((band(82.0) - 0.42) * 0.52, 0.0, 1.0)
    luma = 160.0 + 11.0 * big + 6.0 * mid + 3.5 * fine + 2.8 * grit - 24.0 * rubber - 16.0 * stain
    luma = luma * (0.94 + 0.06 * edge)
    luma[joint] = 96.0
    rgb = np.stack([luma * 1.015, luma * 1.00, luma * 0.968], -1)
    height = 0.53 + 0.035 * mid + 0.03 * fine + 0.02 * grit
    height = np.where(joint, 0.16, 0.16 + (height - 0.16) * edge ** 0.5)
    ao = np.where(joint, 0.55, np.clip(0.92 - 0.10 * rubber - 0.08 * stain, 0.0, 1.0))
    rough = np.clip(0.68 + 0.08 * stain + 0.07 * rubber, 0.44, 0.96)
    st._save(out_dir, "bowl_flatbottom", rgb, height, ao, rough, strength=1.8)


def bowl_wall_concrete(out_dir: str) -> None:
    """Troyes freestanding vertical concrete wall & retaining wall: raw weathered white-grey poured concrete."""
    rng = np.random.default_rng(201413)
    band = st._noise(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    big, mid, fine = band(100.0), band(18.0), band(1.8)
    grit = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    # Rain-drip vertical streaks from top edge (clearly visible on the tall vertical wall in Photo 1!)
    drips = np.clip((band(8.0, sx=0.10, sy=1.0) - 0.45) * 0.65, 0.0, 1.0) * (1.0 - 0.55 * (yy / SIZE))
    joint = (np.abs(yy - SIZE * 0.5) < 1.8).astype(np.float32)
    ties = np.zeros((SIZE, SIZE), np.float32)
    for tx in (SIZE * 0.25, SIZE * 0.75):
        for ty in (SIZE * 0.25, SIZE * 0.75):
            r = np.sqrt((xx - tx) ** 2 + (yy - ty) ** 2)
            ties = np.maximum(ties, np.clip(1.0 - r / 5.5, 0.0, 1.0))
    luma = 188.0 + 12.0 * big + 6.0 * mid + 4.0 * fine + 3.0 * grit - 42.0 * drips - 24.0 * joint - 28.0 * ties
    rgb = np.stack([luma * 1.01, luma * 1.00, luma * 0.975], -1)
    height = 0.54 + 0.04 * mid + 0.03 * fine - 0.22 * joint - 0.28 * ties
    ao = np.clip(0.93 - 0.14 * drips - 0.25 * joint - 0.35 * ties, 0.0, 1.0)
    rough = np.clip(0.76 + 0.08 * drips + 0.06 * mid, 0.50, 0.97)
    st._save(out_dir, "bowl_wall_concrete", rgb, height, ao, rough, strength=2.2)


def deck_concrete(out_dir: str) -> None:
    """Troyes perimeter concrete walkways & upper street deck: warm brushed concrete with joints."""
    rng = np.random.default_rng(201414)
    band = st._noise(rng)
    cell, joint, edge = st._grid(2, 2, False, joint_px=2.0, chamfer_px=2.8)
    per = rng.normal(0.0, 1.0, 4)[cell]
    big, mid, fine = band(95.0), band(18.0), band(1.4)
    broom = st._noise(rng)(6.0, sx=0.08, sy=1.0)
    luma = 172.0 + 6.0 * per + 8.0 * big + 4.0 * mid + 3.5 * fine + 3.0 * broom
    luma = luma * (0.91 + 0.09 * edge)
    luma[joint] = 94.0
    rgb = np.stack([luma * 1.02, luma * 1.00, luma * 0.965], -1)
    height = 0.58 + 0.035 * mid + 0.03 * fine + 0.025 * broom
    height = np.where(joint, 0.14, 0.14 + (height - 0.14) * edge ** 0.6)
    ao = np.where(joint, 0.52, 0.90 + 0.08 * edge)
    rough = np.clip(0.78 + 0.05 * broom, 0.55, 0.96)
    st._save(out_dir, "deck_concrete", rgb, height, ao, rough, strength=2.1)


def chapelle_concrete(out_dir: str) -> None:
    """La Chapelle-Saint-Luc smooth slick light-grey troweled concrete (Photos 4 & 5)."""
    rng = np.random.default_rng(201415)
    band = st._noise(rng)
    cell, joint, edge = st._grid(1, 1, False, joint_px=1.6, chamfer_px=2.2)
    big, mid, fine = band(120.0), band(24.0), band(2.4)
    swirl = band(18.0, sx=0.6, sy=0.6)
    scuff = np.clip((band(14.0, sx=0.28, sy=1.0) - 0.84) * 0.50, 0.0, 1.0)
    luma = 174.0 + 9.0 * big + 4.5 * mid + 2.5 * fine + 3.0 * swirl - 16.0 * scuff
    luma = luma * (0.94 + 0.06 * edge)
    luma[joint] = 104.0
    rgb = np.stack([luma * 1.00, luma * 1.002, luma * 0.992], -1)
    height = 0.56 + 0.02 * mid + 0.015 * fine
    height = np.where(joint, 0.18, 0.18 + (height - 0.18) * edge ** 0.5)
    ao = np.where(joint, 0.58, 0.94 + 0.05 * edge)
    rough = np.clip(0.45 + 0.06 * mid + 0.08 * scuff, 0.28, 0.78)
    st._save(out_dir, "chapelle_concrete", rgb, height, ao, rough, strength=1.2)


def chapelle_red_ledge(out_dir: str) -> None:
    """La Chapelle-Saint-Luc signature coral-red concrete ledges (Photos 4 & 5)."""
    rng = np.random.default_rng(201416)
    band = st._noise(rng)
    big, mid, fine = band(95.0), band(20.0), band(1.8)
    wax = np.clip((band(16.0, sx=0.30, sy=1.0) - 0.80) * 0.65, 0.0, 1.0)
    pores = (rng.random((SIZE, SIZE)) < 0.004).astype(np.float32)
    # Measured directly from sunlit coral-red ledges in Photos 4 & 5: RGB ~(196, 86, 76)
    base = np.array([194.0, 86.0, 76.0], np.float32)
    shade = 1.0 + 0.06 * big + 0.035 * mid + 0.02 * fine - 0.18 * pores
    rgb = base[None, None, :] * shade[..., None]
    # Dark grind-wax streaks along ledge body
    rgb = rgb * (1.0 - 0.28 * wax[..., None]) + np.array([92.0, 56.0, 52.0], np.float32) * (0.28 * wax[..., None])
    height = 0.55 + 0.03 * mid + 0.02 * fine - 0.12 * pores
    ao = np.clip(0.94 - 0.10 * wax - 0.24 * pores, 0.0, 1.0)
    rough = np.clip(0.62 + 0.06 * mid - 0.14 * wax, 0.30, 0.88)
    st._save(out_dir, "chapelle_red_ledge", rgb, height, ao, rough, strength=1.6)


def chapelle_planter_cream(out_dir: str) -> None:
    """La Chapelle-Saint-Luc warm cream-beige concrete planter boxes & perimeter bench wall (Photos 4 & 5)."""
    rng = np.random.default_rng(201417)
    band = st._noise(rng)
    big, mid, fine = band(100.0), band(20.0), band(1.6)
    scuff = np.clip((band(15.0) - 0.85) * 0.55, 0.0, 1.0)
    base = np.array([214.0, 200.0, 174.0], np.float32)
    shade = 1.0 + 0.06 * big + 0.035 * mid + 0.025 * fine - 0.14 * scuff
    rgb = base[None, None, :] * shade[..., None]
    height = 0.55 + 0.035 * mid + 0.025 * fine
    ao = np.clip(0.94 - 0.08 * scuff, 0.0, 1.0)
    rough = np.clip(0.74 + 0.06 * mid, 0.50, 0.94)
    st._save(out_dir, "chapelle_planter_cream", rgb, height, ao, rough, strength=1.8)


def coping_steel(out_dir: str) -> None:
    """Weathered galvanized steel pipe coping & square handrails with grind scratches."""
    rng = np.random.default_rng(201418)
    band = st._noise(rng)
    scratch = st._noise(rng)(5.0, sx=0.05, sy=1.0)
    mottle = band(48.0)
    wax = np.clip((band(20.0) - 0.75) * 0.65, 0.0, 1.0)
    luma = 166.0 + 14.0 * mottle + 10.0 * scratch - 28.0 * wax
    rgb = np.stack([luma * 0.98, luma * 0.995, luma * 1.02], -1)
    height = 0.50 + 0.04 * scratch + 0.02 * mottle
    ao = np.clip(0.92 - 0.12 * wax, 0.0, 1.0)
    rough = np.clip(0.36 + 0.12 * mottle - 0.10 * np.abs(scratch), 0.18, 0.68)
    st._save(out_dir, "coping_steel", rgb, height, ao, rough, strength=1.6)


def hubba_rust_steel(out_dir: str) -> None:
    """Weathered dark/rusty steel angle coping on the Troyes kinked hubba (Photo 3 foreground)."""
    rng = np.random.default_rng(201419)
    band = st._noise(rng)
    rust = np.clip(0.55 + 0.35 * band(28.0) + 0.15 * band(6.0), 0.0, 1.0)
    grind = np.clip((band(10.0, sx=0.06, sy=1.0) - 0.65) * 0.85, 0.0, 1.0)
    c_rust = np.array([112.0, 74.0, 56.0], np.float32)
    c_steel = np.array([148.0, 146.0, 144.0], np.float32)
    rgb = c_rust[None, None, :] * rust[..., None] + c_steel[None, None, :] * (1.0 - rust[..., None])
    rgb = rgb * (1.0 - 0.45 * grind[..., None]) + np.array([186.0, 184.0, 180.0], np.float32) * (0.45 * grind[..., None])
    height = 0.50 + 0.05 * rust - 0.03 * grind
    ao = np.clip(0.90 - 0.10 * rust, 0.0, 1.0)
    rough = np.clip(0.68 * rust + 0.28 * (1.0 - rust) - 0.15 * grind, 0.20, 0.92)
    st._save(out_dir, "hubba_rust_steel", rgb, height, ao, rough, strength=2.0)


def plaza_red_paving(out_dir: str) -> None:
    """Dark reddish-brown asphalt/paving behind the Troyes street deck (Photo 1 right & Photo 2 back)."""
    rng = np.random.default_rng(201420)
    band = st._noise(rng)
    big, mid, fine = band(80.0), band(14.0), band(1.2)
    grain = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    base = np.array([118.0, 92.0, 86.0], np.float32)
    shade = 1.0 + 0.07 * big + 0.04 * mid + 0.05 * fine + 0.03 * grain
    rgb = base[None, None, :] * shade[..., None]
    height = 0.50 + 0.04 * mid + 0.06 * fine + 0.04 * grain
    ao = np.clip(0.90 + 0.05 * fine, 0.0, 1.0)
    rough = np.clip(0.86 + 0.05 * fine, 0.65, 0.98)
    st._save(out_dir, "plaza_red_paving", rgb, height, ao, rough, strength=2.5)


def gravel_border(out_dir: str) -> None:
    """Coarse grey-brown crushed gravel strip bordering Troyes Bowl (Photo 2 foreground)."""
    rng = np.random.default_rng(201421)
    band = st._noise(rng)
    big, mid, fine = band(65.0), band(12.0), band(1.0)
    pebble = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    luma = 128.0 + 12.0 * big + 8.0 * mid + 10.0 * fine + 16.0 * pebble
    rgb = np.stack([luma * 1.04, luma * 0.99, luma * 0.90], -1)
    height = 0.50 + 0.06 * mid + 0.12 * fine + 0.10 * pebble
    ao = np.clip(0.84 + 0.08 * fine, 0.0, 1.0)
    rough = np.clip(0.94 + 0.04 * fine, 0.78, 0.99)
    st._save(out_dir, "gravel_border", rgb, height, ao, rough, strength=3.4)


def troyes_stucco(out_dir: str) -> None:
    """Warm Champagne limestone/cream plaster facade for classic 2014 Troyes buildings (Photo 2 ridge)."""
    rng = np.random.default_rng(201405)
    band = st._noise(rng)
    big, mid, fine = band(110.0), band(24.0), band(1.8)
    base = np.array([204.0, 192.0, 172.0], np.float32)
    shade = 1.0 + 0.06 * big + 0.03 * mid + 0.02 * fine
    rgb = base[None, None, :] * shade[..., None]
    height = 0.50 + 0.04 * mid + 0.03 * fine
    ao = np.clip(0.94 + 0.03 * mid, 0.0, 1.0)
    rough = np.clip(0.84 + 0.05 * fine, 0.65, 0.96)
    st._save(out_dir, "troyes_stucco", rgb, height, ao, rough, strength=1.8)


def write_contact_sheet(out_dir: str) -> None:
    """Save a 4x3 visual swatch sheet of all generated albedo textures for direct inspection."""
    names = [
        "bowl_concrete", "bowl_flatbottom", "bowl_wall_concrete", "deck_concrete",
        "chapelle_concrete", "chapelle_red_ledge", "chapelle_planter_cream", "coping_steel",
        "hubba_rust_steel", "plaza_red_paving", "gravel_border", "troyes_stucco",
    ]
    tw, th, pad = 210, 210, 14
    sheet = Image.new("RGB", (4 * (tw + pad) + pad, 3 * (th + 24 + pad) + pad), (32, 34, 38))
    draw = ImageDraw.Draw(sheet)
    for idx, name in enumerate(names):
        col, row = idx % 4, idx // 4
        x = pad + col * (tw + pad)
        y = pad + row * (th + 24 + pad)
        im = Image.open(os.path.join(out_dir, f"{name}_albedo.png")).resize((tw, th), Image.BILINEAR)
        sheet.paste(im, (x, y))
        draw.text((x + 2, y + th + 4), name, fill=(235, 235, 235))
    sheet.save(os.path.join(os.path.dirname(out_dir), "textures_preview.png"))


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    bowl_concrete(out_dir)
    bowl_flatbottom(out_dir)
    bowl_wall_concrete(out_dir)
    deck_concrete(out_dir)
    chapelle_concrete(out_dir)
    chapelle_red_ledge(out_dir)
    chapelle_planter_cream(out_dir)
    coping_steel(out_dir)
    hubba_rust_steel(out_dir)
    plaza_red_paving(out_dir)
    gravel_border(out_dir)
    troyes_stucco(out_dir)
    write_contact_sheet(out_dir)


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
    print("Matched 2014 Troyes + La Chapelle-Saint-Luc textures written")
