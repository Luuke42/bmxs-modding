"""Tileable PBR textures for Troyes Bowl Skatepark (2014 edition).

Reuses the noise/grid/HDRP-packing helpers from ../silberhoehe-skatepark/generate_textures.py.
- bowl_concrete:  smooth troweled poured concrete (2006->2014 weathered, light warm grey, subtle scuffs & pores)
- deck_concrete:  brushed concrete deck slabs (1.0 x 1.0 m expansion joints, slightly brighter & rougher)
- wall_accent:    weathered concrete with subtle original painted stripes/weathering for the vert wall extension
- cycleway_red:   French reddish-ochre cycleway asphalt (bike path along Rue Fernand Giroux)
- troyes_stucco:  warm Champagne cream-stone plaster facade for surrounding Troyes buildings
- path_gravel:    light sandy-grey stabilized park footpath (Parc des Deux Rives)

UVs are meters x 0.5 (generator), so Unity tiling t means one texture covers 2 / t meters.
"""
from __future__ import annotations

import importlib.util
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "silberhoehe_tex",
    os.path.join(HERE, "..", "silberhoehe-skatepark", "generate_textures.py"),
)
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)
SIZE = st.SIZE


def bowl_concrete(out_dir: str) -> None:
    """Smooth troweled concrete for bowl transitions, spines, and flatbottom (2014 weathered look)."""
    rng = np.random.default_rng(201401)
    band = st._noise(rng)
    big = band(120.0)
    mid = band(28.0)
    fine = band(2.2)
    scuff = np.clip((band(14.0, sx=0.35, sy=1.0) - 0.85) * 0.55, 0.0, 1.0)
    pores = (rng.random((SIZE, SIZE)) < 0.004).astype(np.float32)
    luma = 168.0 + 10.0 * big + 5.0 * mid + 3.0 * fine - 18.0 * scuff - 24.0 * pores
    rgb = np.stack([luma * 1.01, luma * 1.00, luma * 0.97], -1)
    height = 0.55 + 0.03 * mid + 0.02 * fine - 0.12 * pores
    ao = np.clip(0.95 - 0.06 * scuff - 0.25 * pores, 0.0, 1.0)
    rough = np.clip(0.58 + 0.08 * mid + 0.10 * scuff, 0.35, 0.92)
    st._save(out_dir, "bowl_concrete", rgb, height, ao, rough, strength=1.4)


def deck_concrete(out_dir: str) -> None:
    """Brushed light-grey concrete deck with 1 m expansion joints."""
    rng = np.random.default_rng(201402)
    band = st._noise(rng)
    cell, joint, edge = st._grid(2, 2, False, joint_px=2.2, chamfer_px=3.2)  # 2 x 2 slabs per 2 m = 1 m
    per = rng.normal(0.0, 1.0, 4)[cell]
    big = band(90.0)
    mid = band(18.0)
    fine = band(1.4)
    luma = 178.0 + 6.0 * per + 7.0 * big + 4.0 * mid + 4.0 * fine
    luma = luma * (0.90 + 0.10 * edge)
    luma[joint] = 98.0
    rgb = np.stack([luma * 1.01, luma * 0.995, luma * 0.96], -1)
    height = 0.60 + 0.04 * mid + 0.03 * fine
    height = np.where(joint, 0.15, 0.15 + (height - 0.15) * edge ** 0.6)
    ao = np.where(joint, 0.55, 0.90 + 0.08 * edge)
    rough = np.clip(0.76 + 0.05 * fine, 0.5, 0.95)
    st._save(out_dir, "deck_concrete", rgb, height, ao, rough, strength=2.0)


def wall_accent(out_dir: str) -> None:
    """Weathered concrete with subtle original painted teal/ochre architectural accent for the vert wall."""
    rng = np.random.default_rng(201403)
    band = st._noise(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    big, mid, fine = band(95.0), band(20.0), band(1.8)
    luma = 160.0 + 10.0 * big + 5.0 * mid + 3.0 * fine
    rgb = np.stack([luma * 1.00, luma * 0.99, luma * 0.96], -1)
    # Subtle weathered horizontal accent band (original procedural pattern, no third-party art)
    band_mask = np.clip(1.0 - np.abs((yy / SIZE) - 0.52) / 0.14, 0.0, 1.0)
    wear = np.clip(0.55 + 0.35 * mid, 0.15, 0.85)
    tint = np.array([62.0, 124.0, 134.0], np.float32)  # muted urban teal
    a = (band_mask * wear * 0.48)[..., None]
    rgb = rgb * (1.0 - a) + tint[None, None, :] * a
    height = 0.55 + 0.03 * mid + 0.02 * fine
    ao = np.clip(0.93 - 0.05 * np.abs(mid), 0.0, 1.0)
    rough = np.clip(0.64 + 0.07 * mid, 0.4, 0.92)
    st._save(out_dir, "wall_accent", rgb, height, ao, rough, strength=1.5)


def cycleway_red(out_dir: str) -> None:
    """French reddish-ochre asphalt cycleway along Rue Fernand Giroux."""
    rng = np.random.default_rng(201404)
    band = st._noise(rng)
    big, mid, fine = band(80.0), band(14.0), band(1.2)
    grain = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    base = np.array([142.0, 82.0, 72.0], np.float32)
    shade = 1.0 + 0.07 * big + 0.04 * mid + 0.05 * fine + 0.03 * grain
    rgb = base[None, None, :] * shade[..., None]
    height = 0.50 + 0.04 * mid + 0.06 * fine + 0.04 * grain
    ao = np.clip(0.90 + 0.05 * fine, 0.0, 1.0)
    rough = np.clip(0.86 + 0.05 * fine, 0.65, 0.98)
    st._save(out_dir, "cycleway_red", rgb, height, ao, rough, strength=2.6)


def troyes_stucco(out_dir: str) -> None:
    """Warm Champagne limestone/cream plaster facade typical of Troyes urban buildings."""
    rng = np.random.default_rng(201405)
    band = st._noise(rng)
    big, mid, fine = band(110.0), band(24.0), band(1.8)
    base = np.array([212.0, 198.0, 174.0], np.float32)
    shade = 1.0 + 0.06 * big + 0.03 * mid + 0.02 * fine
    rgb = base[None, None, :] * shade[..., None]
    height = 0.50 + 0.04 * mid + 0.03 * fine
    ao = np.clip(0.94 + 0.03 * mid, 0.0, 1.0)
    rough = np.clip(0.84 + 0.05 * fine, 0.65, 0.96)
    st._save(out_dir, "troyes_stucco", rgb, height, ao, rough, strength=1.8)


def path_gravel(out_dir: str) -> None:
    """Light stabilized sandy-grey gravel footpath in Parc des Deux Rives."""
    rng = np.random.default_rng(201406)
    band = st._noise(rng)
    big, mid, fine = band(75.0), band(14.0), band(1.1)
    pebble = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    luma = 174.0 + 10.0 * big + 6.0 * mid + 7.0 * fine + 8.0 * pebble
    rgb = np.stack([luma * 1.03, luma * 0.99, luma * 0.91], -1)
    height = 0.50 + 0.05 * mid + 0.08 * fine + 0.06 * pebble
    ao = np.clip(0.88 + 0.06 * fine, 0.0, 1.0)
    rough = np.clip(0.90 + 0.05 * fine, 0.72, 0.99)
    st._save(out_dir, "path_gravel", rgb, height, ao, rough, strength=2.8)


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    bowl_concrete(out_dir)
    deck_concrete(out_dir)
    wall_accent(out_dir)
    cycleway_red(out_dir)
    troyes_stucco(out_dir)
    path_gravel(out_dir)


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
    print("Troyes Bowl 2014 textures written")
