"""Tileable PBR textures for Skatepark Ochtersum (old wooden park), after the owner's photos.

- wood:       reddish brown painted plywood sheets (1.22 x 2.44 m) with seams, screw rows and worn spots
- wood_dark:  the same in charcoal (curbs, manny pad divider)
- wood_grey:  the same in light grey (plateau ramps, wallride slope)
- wood_white: the same in white (plateau curbs, wallride wall, right manny pad)
- wood_slats: vertical dark planks (about 12 cm) of the steep quarter
- pavers:     warm grey 20 x 10 cm concrete pavers in stretcher bond, some reddish stones (floor)

UVs are meters x 0.5 (generator), so Unity tiling t means one texture covers 2 / t meters.
wood*: 2.44 m per texture (tiling 0.82); wood_slats and pavers: 2 m (tiling 1.0).
The graffiti on the real ramps is the work of other artists and is not reproduced.
Helpers (noise, grid, save) come from ../silberhoehe-skatepark/generate_textures.py.
"""
from __future__ import annotations

import importlib.util
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("silberhoehe_tex", os.path.join(HERE, "..", "silberhoehe-skatepark", "generate_textures.py"))
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)
SIZE = st.SIZE


def _plywood(out_dir: str, name: str, seed: int, base, bare, wear_thr: float, dirt_amt: float) -> None:
    """Painted plywood sheets (1.22 x 2.44 m) with seams, screw rows, worn paint and dirt."""
    rng = np.random.default_rng(seed)
    band = st._noise(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    sheet_w = SIZE / 2.0                              # 2 sheets of 1.22 m side by side, one 2.44 m sheet high
    dx = np.minimum(xx % sheet_w, sheet_w - xx % sheet_w)
    dy = np.minimum(yy, SIZE - yy)
    seam = (dx < 1.6) | (dy < 1.6)
    sheet = (xx // sheet_w).astype(int)
    screws = np.zeros((SIZE, SIZE), np.float32)
    for x0 in (0.0, sheet_w):
        for xs in (x0 + 9.0, x0 + sheet_w - 9.0):
            for ys in np.arange(20.0, SIZE, 62.0):
                r2 = (xx - xs) ** 2 + (yy - ys) ** 2
                screws = np.maximum(screws, np.clip(1.0 - np.sqrt(r2) / 3.2, 0, 1))
    grain = st._noise(rng)(10.0, sx=1.0, sy=0.06)      # long fibres along the sheet
    big, mid, fine = band(110.0), band(22.0), band(1.4)
    wear = np.clip((band(16.0) + 0.5 * band(5.0) - wear_thr) * 1.6, 0, 1)   # paint worn off where riders go
    dirt = np.clip((band(70.0) - 0.6) * 0.5, 0, 1)
    per_sheet = np.array([0.0, 0.05])[sheet]
    base = np.array(base, np.float32)
    shade = 1.0 + 0.06 * big + 0.03 * mid + 0.02 * fine + per_sheet - dirt_amt * dirt
    rgb = base[None, None, :] * shade[..., None]
    bare = np.stack([bare[0] + 14 * grain, bare[1] + 10 * grain, bare[2] + 8 * grain], -1)   # wood under the paint
    rgb = rgb * (1 - wear[..., None]) + bare * wear[..., None]
    rgb[seam] *= 0.55
    rgb *= (1.0 - 0.5 * screws)[..., None]
    height = 0.5 + 0.03 * mid + 0.02 * fine + 0.03 * grain * wear - 0.4 * seam - 0.2 * screws
    ao = np.clip(0.95 - 0.4 * seam - 0.2 * screws, 0, 1)
    rough = np.clip(0.78 + 0.06 * wear + 0.05 * dirt, 0, 1)
    st._save(out_dir, name, rgb, height, ao, rough, strength=2.0)


# Paint colours measured in the owner's photos (mean RGB of sunlit areas, slightly darkened to albedo):
#   wood        reddish brown ramps (miniramp, funbox, roll-in; ref01, ref12: about 101/86/79)
#   wood_dark   charcoal curbs and divider (ref02, ref04: about 90/89/88 lit, 39/38/38 in shade)
#   wood_grey   light grey plateau ramps and wallride slope (ref11: about 143/138/137 and 167/164/161)
#   wood_white  white plateau curbs, wallride wall and the right manny pad (ref11, ref01: about 191-208)
def wood(out_dir: str) -> None:
    _plywood(out_dir, "wood", 711, (98.0, 82.0, 74.0), (132.0, 112.0, 92.0), 2.15, 0.12)


def wood_dark(out_dir: str) -> None:
    _plywood(out_dir, "wood_dark", 714, (74.0, 73.0, 71.0), (122.0, 120.0, 114.0), 1.95, 0.10)


def wood_grey(out_dir: str) -> None:
    _plywood(out_dir, "wood_grey", 715, (142.0, 139.0, 135.0), (150.0, 134.0, 112.0), 2.3, 0.18)


def wood_white(out_dir: str) -> None:
    _plywood(out_dir, "wood_white", 716, (202.0, 203.0, 199.0), (150.0, 132.0, 110.0), 2.3, 0.22)


def wood_slats(out_dir: str) -> None:
    rng = np.random.default_rng(712)
    band = st._noise(rng)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    n = 16                                             # 16 planks per 2 m = 12.5 cm
    w = SIZE / n
    plank = (xx // w).astype(int)
    d = np.minimum(xx % w, w - xx % w)
    gap = d < 2.2
    edge = np.clip((d - 2.2) / 3.0, 0, 1)
    per = rng.normal(0, 1, n)[plank]
    grain = st._noise(rng)(8.0, sx=0.05, sy=1.0)
    big, fine = band(90.0), band(1.4)
    wear = np.clip((band(14.0) - 2.25) * 1.5, 0, 1)
    base = np.array([56.0, 52.0, 50.0], np.float32)       # dark charcoal planks (ref12: about 44/42/42 in shade)
    shade = 1.0 + 0.06 * per + 0.05 * big + 0.03 * grain + 0.02 * fine
    rgb = base[None, None, :] * shade[..., None]
    bare = np.stack([118.0 + 12 * grain, 96.0 + 9 * grain, 78.0 + 7 * grain], -1)
    rgb = rgb * (1 - wear[..., None]) + bare * wear[..., None]
    rgb *= (0.8 + 0.2 * edge)[..., None]
    rgb[gap] = 18.0
    height = np.where(gap, 0.05, 0.5 + 0.03 * grain + 0.02 * fine) * (0.7 + 0.3 * edge)
    ao = np.where(gap, 0.3, 0.92)
    rough = np.clip(0.8 + 0.05 * wear, 0, 1)
    st._save(out_dir, "wood_slats", rgb, height, ao, rough, strength=2.4)


def pavers(out_dir: str) -> None:
    rng = np.random.default_rng(713)
    band = st._noise(rng)
    cell, joint, edge = st._grid(10, 20, True, joint_px=2.5, chamfer_px=3.5)    # 20 x 10 cm
    n = 200
    per = rng.normal(0.0, 1.0, n)[cell]
    red = rng.normal(0.0, 1.0, n)[cell]
    mid, grain = band(25.0), band(1.6)
    white = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    stain = np.clip((band(70.0) - 0.9) * 0.6, 0, 1)
    luma = 132.0 + 10.0 * per + 3.0 * mid + 5.0 * grain + 3.5 * white - 14.0 * stain   # warm grey (ref01, ref04, ref12)
    luma = luma * (0.84 + 0.16 * edge)
    luma[joint] = 80.0 + 5.0 * grain[joint]
    rgb = np.stack([luma * 1.04 + 6.0 * red, luma * 0.985 + 1.0 * red, luma * 0.93 - 3.0 * red], -1)   # some reddish stones
    height = 0.6 + 0.04 * mid + 0.05 * grain + 0.02 * white
    height = np.where(joint, 0.1, 0.1 + (height - 0.1) * edge ** 0.6)
    ao = np.where(joint, 0.5, 0.88 + 0.1 * edge)
    rough = np.clip(0.85 + 0.04 * grain + 0.04 * stain, 0, 1)
    st._save(out_dir, "pavers", rgb, height, ao, rough, strength=2.6)


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    wood(out_dir)
    wood_dark(out_dir)
    wood_grey(out_dir)
    wood_white(out_dir)
    wood_slats(out_dir)
    pavers(out_dir)


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
    print("textures written")
