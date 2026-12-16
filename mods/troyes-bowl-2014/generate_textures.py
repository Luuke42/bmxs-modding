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
    """Troyes Bowl 2014 transitions & spines: crisp troweled light-grey concrete with fine mineral grain."""
    rng = np.random.default_rng(201411)
    band = st._noise(rng)
    big, mid, fine, micro = band(90.0), band(18.0), band(1.8), band(0.75)
    grit = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    scuff = np.clip((band(14.0, sx=0.25, sy=1.0) - 1.35) * 0.45, 0.0, 1.0)
    weather = np.clip((band(55.0) - 1.25) * 0.35, 0.0, 1.0)
    pores = (rng.random((SIZE, SIZE)) < 0.0045).astype(np.float32)
    # Subtle warm weathered French concrete: sharp fine sand & trowel grain, NO large cloudy blotches
    luma = 178.0 + 3.2 * big + 2.2 * mid + 3.8 * fine + 3.4 * micro + 2.8 * grit - 12.0 * scuff - 9.0 * weather - 26.0 * pores
    rgb = np.stack([luma * 1.016, luma * 1.002, luma * 0.972], -1)
    # Keep normal map crisp & flat at macro scales (no wavy hills on curved transitions!)
    height = 0.54 + 0.005 * mid + 0.022 * fine + 0.024 * micro + 0.018 * grit - 0.14 * pores
    ao = np.clip(0.95 - 0.06 * scuff - 0.04 * weather - 0.28 * pores, 0.0, 1.0)
    rough = np.clip(0.70 + 0.04 * mid + 0.08 * scuff + 0.05 * weather, 0.52, 0.94)
    st._save(out_dir, "bowl_concrete", rgb, height, ao, rough, strength=0.95)


def bowl_flatbottom(out_dir: str) -> None:
    """Troyes Bowl flatbottom & plaza floor: crisp weathered concrete with saw-cut joints & fine aggregate."""
    rng = np.random.default_rng(201412)
    band = st._noise(rng)
    cell, joint, edge = st._grid(1, 1, False, joint_px=1.8, chamfer_px=2.2)
    big, mid, fine, micro = band(85.0), band(16.0), band(1.6), band(0.7)
    grit = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    rubber = np.clip((band(10.0, sx=0.22, sy=0.95) - 1.45) * 0.50, 0.0, 1.0)
    stain = np.clip((band(64.0) - 1.30) * 0.35, 0.0, 1.0)
    luma = 172.0 + 3.0 * big + 2.0 * mid + 3.6 * fine + 3.2 * micro + 2.6 * grit - 14.0 * rubber - 10.0 * stain
    luma = luma * (0.94 + 0.06 * edge)
    luma[joint] = 98.0
    rgb = np.stack([luma * 1.015, luma * 1.00, luma * 0.970], -1)
    height = 0.53 + 0.004 * mid + 0.022 * fine + 0.022 * micro + 0.016 * grit
    height = np.where(joint, 0.16, 0.16 + (height - 0.16) * edge ** 0.5)
    ao = np.where(joint, 0.56, np.clip(0.94 - 0.07 * rubber - 0.05 * stain, 0.0, 1.0))
    rough = np.clip(0.72 + 0.05 * stain + 0.06 * rubber, 0.54, 0.95)
    st._save(out_dir, "bowl_flatbottom", rgb, height, ao, rough, strength=1.05)


def bowl_wall_concrete(out_dir: str) -> None:
    """Troyes freestanding vertical concrete wall & retaining wall: crisp poured formwork concrete."""
    rng = np.random.default_rng(201413)
    band = st._noise(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    big, mid, fine, micro = band(80.0), band(16.0), band(1.6), band(0.75)
    grit = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    # Subtle rain-drip streaks from top edge
    drips = np.clip((band(8.0, sx=0.10, sy=1.0) - 1.05) * 0.45, 0.0, 1.0) * (1.0 - 0.55 * (yy / SIZE))
    joint = (np.abs(yy - SIZE * 0.5) < 1.8).astype(np.float32)
    ties = np.zeros((SIZE, SIZE), np.float32)
    for tx in (SIZE * 0.25, SIZE * 0.75):
        for ty in (SIZE * 0.25, SIZE * 0.75):
            r = np.sqrt((xx - tx) ** 2 + (yy - ty) ** 2)
            ties = np.maximum(ties, np.clip(1.0 - r / 5.5, 0.0, 1.0))
    luma = 192.0 + 3.5 * big + 2.2 * mid + 3.6 * fine + 3.0 * micro + 2.6 * grit - 26.0 * drips - 24.0 * joint - 28.0 * ties
    rgb = np.stack([luma * 1.01, luma * 1.00, luma * 0.978], -1)
    height = 0.54 + 0.005 * mid + 0.022 * fine + 0.020 * micro - 0.22 * joint - 0.28 * ties
    ao = np.clip(0.94 - 0.10 * drips - 0.25 * joint - 0.35 * ties, 0.0, 1.0)
    rough = np.clip(0.78 + 0.06 * drips + 0.04 * mid, 0.56, 0.96)
    st._save(out_dir, "bowl_wall_concrete", rgb, height, ao, rough, strength=1.35)


def deck_concrete(out_dir: str) -> None:
    """Troyes perimeter concrete walkways & upper street deck: crisp broom-finished concrete with joints."""
    rng = np.random.default_rng(201414)
    band = st._noise(rng)
    cell, joint, edge = st._grid(2, 2, False, joint_px=2.0, chamfer_px=2.6)
    per = rng.normal(0.0, 1.0, 4)[cell]
    big, mid, fine, micro = band(80.0), band(16.0), band(1.4), band(0.7)
    broom = st._noise(rng)(4.5, sx=0.06, sy=1.0)
    luma = 178.0 + 4.5 * per + 2.8 * big + 1.8 * mid + 3.4 * fine + 3.0 * micro + 2.8 * broom
    luma = luma * (0.91 + 0.09 * edge)
    luma[joint] = 96.0
    rgb = np.stack([luma * 1.018, luma * 1.00, luma * 0.968], -1)
    height = 0.58 + 0.004 * mid + 0.024 * fine + 0.024 * micro + 0.022 * broom
    height = np.where(joint, 0.14, 0.14 + (height - 0.14) * edge ** 0.6)
    ao = np.where(joint, 0.52, 0.92 + 0.07 * edge)
    rough = np.clip(0.80 + 0.05 * broom, 0.60, 0.96)
    st._save(out_dir, "deck_concrete", rgb, height, ao, rough, strength=1.35)


def chapelle_concrete(out_dir: str) -> None:
    """La Chapelle-Saint-Luc smooth slick light-grey helicopter-troweled concrete (Photos 4 & 5)."""
    rng = np.random.default_rng(201415)
    band = st._noise(rng)
    cell, joint, edge = st._grid(1, 1, False, joint_px=1.6, chamfer_px=2.2)
    big, mid, fine, micro = band(90.0), band(18.0), band(1.6), band(0.75)
    grit = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    scuff = np.clip((band(14.0, sx=0.28, sy=1.0) - 1.45) * 0.40, 0.0, 1.0)
    luma = 182.0 + 3.0 * big + 1.8 * mid + 2.6 * fine + 2.4 * micro + 2.0 * grit - 11.0 * scuff
    luma = luma * (0.94 + 0.06 * edge)
    luma[joint] = 104.0
    rgb = np.stack([luma * 1.004, luma * 1.002, luma * 0.990], -1)
    height = 0.56 + 0.003 * mid + 0.014 * fine + 0.014 * micro
    height = np.where(joint, 0.18, 0.18 + (height - 0.18) * edge ** 0.5)
    ao = np.where(joint, 0.58, 0.95 + 0.04 * edge)
    rough = np.clip(0.56 + 0.04 * mid + 0.06 * scuff, 0.40, 0.80)
    st._save(out_dir, "chapelle_concrete", rgb, height, ao, rough, strength=0.85)


def chapelle_red_ledge(out_dir: str) -> None:
    """La Chapelle-Saint-Luc signature coral-red concrete ledges (Photos 4 & 5)."""
    rng = np.random.default_rng(201416)
    band = st._noise(rng)
    big, mid, fine, micro = band(80.0), band(16.0), band(1.6), band(0.75)
    wax = np.clip((band(16.0, sx=0.30, sy=1.0) - 1.35) * 0.50, 0.0, 1.0)
    pores = (rng.random((SIZE, SIZE)) < 0.0035).astype(np.float32)
    base = np.array([196.0, 88.0, 78.0], np.float32)
    shade = 1.0 + 0.022 * big + 0.015 * mid + 0.020 * fine + 0.016 * micro - 0.18 * pores
    rgb = base[None, None, :] * shade[..., None]
    rgb = rgb * (1.0 - 0.25 * wax[..., None]) + np.array([92.0, 56.0, 52.0], np.float32) * (0.25 * wax[..., None])
    height = 0.55 + 0.004 * mid + 0.018 * fine + 0.016 * micro - 0.12 * pores
    ao = np.clip(0.95 - 0.08 * wax - 0.24 * pores, 0.0, 1.0)
    rough = np.clip(0.64 + 0.04 * mid - 0.12 * wax, 0.36, 0.88)
    st._save(out_dir, "chapelle_red_ledge", rgb, height, ao, rough, strength=0.95)


def chapelle_planter_cream(out_dir: str) -> None:
    """La Chapelle-Saint-Luc warm cream-beige concrete planter boxes & perimeter bench wall (Photos 4 & 5)."""
    rng = np.random.default_rng(201417)
    band = st._noise(rng)
    big, mid, fine, micro = band(80.0), band(16.0), band(1.5), band(0.7)
    scuff = np.clip((band(15.0) - 1.45) * 0.45, 0.0, 1.0)
    base = np.array([214.0, 200.0, 174.0], np.float32)
    shade = 1.0 + 0.020 * big + 0.014 * mid + 0.020 * fine + 0.016 * micro - 0.12 * scuff
    rgb = base[None, None, :] * shade[..., None]
    height = 0.55 + 0.004 * mid + 0.020 * fine + 0.018 * micro
    ao = np.clip(0.95 - 0.06 * scuff, 0.0, 1.0)
    rough = np.clip(0.76 + 0.04 * mid, 0.58, 0.94)
    st._save(out_dir, "chapelle_planter_cream", rgb, height, ao, rough, strength=1.0)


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
