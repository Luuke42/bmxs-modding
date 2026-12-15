"""Tileable PBR textures for Skatepark Silberhoehe, after the owner's colour photos of the park.

- slabs:       floor of the park, light grey 40 x 40 cm concrete slabs with narrow joints
- deck_pavers: decks, grey rectangular 20 x 10 cm concrete pavers in stretcher bond
- green_paint: ramp faces, matt green paint over concrete, slightly worn, roller marks

The generator projects UVs in meters x 0.5, so with Unity tiling 1.0 one 1024 px texture covers 2 x 2 m
(slabs, pavers). green_paint uses tiling 0.5 (4 m). The graffiti on the real ramps is third-party art and
is deliberately not reproduced.

Each set: <name>_albedo.png, <name>_normal.png, <name>_hdrp_maskmap.png in output/textures/.
"""
from __future__ import annotations

import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from mesh_utils import height_to_normal, pack_hdrp_mask_map  # noqa: E402

SIZE = 1024


def _noise(rng: np.random.Generator):
    fy = np.fft.fftfreq(SIZE)[:, None]
    fx = np.fft.fftfreq(SIZE)[None, :]

    def band(scale: float, sx: float = 1.0, sy: float = 1.0) -> np.ndarray:
        f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((SIZE, SIZE))) * np.exp(-((f * scale) ** 2))))
        return ((n - n.mean()) / (n.std() + 1e-9)).astype(np.float32)
    return band


def _save(out_dir: str, name: str, rgb: np.ndarray, height: np.ndarray, ao: np.ndarray, rough: np.ndarray, strength: float) -> None:
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, f"{name}_albedo.png"))
    height_to_normal(np.clip(height, 0, 1).astype(np.float32), strength=strength).save(os.path.join(out_dir, f"{name}_normal.png"))
    pack_hdrp_mask_map(np.zeros_like(height), ao, np.full_like(height, 0.5), rough).save(os.path.join(out_dir, f"{name}_hdrp_maskmap.png"))


def _grid(cells_x: int, cells_y: int, stagger: bool, joint_px: float, chamfer_px: float):
    """Cell ids and distance (px) to the nearest joint for a tileable brick/slab grid."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    cw, ch = SIZE / cells_x, SIZE / cells_y
    row = np.floor(yy / ch).astype(int)
    xs = xx + (row % 2) * (cw / 2 if stagger else 0.0)
    col = np.floor(xs / cw).astype(int) % cells_x
    dx = np.minimum(xs % cw, cw - xs % cw)
    dy = np.minimum(yy % ch, ch - yy % ch)
    d = np.minimum(dx, dy)
    cell = row * cells_x + col
    joint = d < joint_px / 2
    edge = np.clip((d - joint_px / 2) / chamfer_px, 0.0, 1.0)  # 0 at the joint, 1 on the flat stone
    return cell, joint, edge


def slabs(out_dir: str) -> None:
    rng = np.random.default_rng(611)
    band = _noise(rng)
    cell, joint, edge = _grid(5, 5, False, joint_px=3.0, chamfer_px=4.0)   # 5 x 40 cm = 2 m
    per = rng.normal(0.0, 1.0, 25)[cell]
    tint = rng.normal(0.0, 1.0, 25)[cell]
    big, mid, grain = band(140.0), band(30.0), band(1.8)
    white = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    stain = np.clip((band(60.0) - 1.0) * 0.6, 0, 1)
    luma = 160.0 + 5.0 * per + 4.0 * big + 3.0 * mid + 4.0 * grain + 3.0 * white - 14.0 * stain
    luma = luma * (0.86 + 0.14 * edge)
    luma[joint] = 92.0 + 6.0 * grain[joint]
    rgb = np.stack([luma * 1.0 + 1.2 * tint, luma * 0.993, luma * 0.965 - 1.2 * tint], -1)
    height = 0.55 + 0.04 * mid + 0.05 * grain + 0.02 * white
    height = np.where(joint, 0.15, 0.15 + (height - 0.15) * edge ** 0.5)
    ao = np.where(joint, 0.55, 0.9 + 0.08 * edge)
    rough = np.clip(0.86 + 0.03 * grain + 0.05 * stain, 0, 1)
    _save(out_dir, "slabs", rgb, height, ao, rough, strength=2.2)


def deck_pavers(out_dir: str) -> None:
    rng = np.random.default_rng(612)
    band = _noise(rng)
    cell, joint, edge = _grid(10, 20, True, joint_px=2.5, chamfer_px=3.5)  # 20 x 10 cm in stretcher bond
    n = 200
    per = rng.normal(0.0, 1.0, n)[cell]
    warm = rng.normal(0.0, 1.0, n)[cell]
    mid, grain = band(25.0), band(1.6)
    white = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    stain = np.clip((band(70.0) - 1.0) * 0.6, 0, 1)
    luma = 146.0 + 7.0 * per + 3.0 * mid + 5.0 * grain + 3.5 * white - 12.0 * stain
    luma = luma * (0.84 + 0.16 * edge)
    luma[joint] = 88.0 + 5.0 * grain[joint]
    rgb = np.stack([luma * 1.01 + 1.8 * warm, luma * 0.985 + 0.6 * warm, luma * 0.95 - 1.2 * warm], -1)
    height = 0.6 + 0.04 * mid + 0.05 * grain + 0.02 * white
    height = np.where(joint, 0.1, 0.1 + (height - 0.1) * edge ** 0.6)
    ao = np.where(joint, 0.5, 0.88 + 0.1 * edge)
    rough = np.clip(0.84 + 0.04 * grain + 0.05 * stain, 0, 1)
    _save(out_dir, "deck_pavers", rgb, height, ao, rough, strength=2.6)


def green_paint(out_dir: str) -> None:
    rng = np.random.default_rng(613)
    band = _noise(rng)
    big, mid, grain = band(120.0), band(25.0), band(1.5)
    roller = band(14.0, sx=0.08, sy=1.0)          # streaks along one direction (roller marks)
    white = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    wear = np.clip((band(18.0) + 0.6 * band(4.0) - 2.45) * 2.5, 0, 1)   # small spots where concrete shows
    dirt = np.clip((band(80.0) - 0.8) * 0.5, 0, 1)
    base = np.array([92.0, 136.0, 96.0], np.float32)                   # sampled from the owner's photos
    shade = 1.0 + 0.05 * big + 0.025 * mid + 0.02 * roller + 0.02 * grain + 0.012 * white - 0.10 * dirt
    paint = base[None, None, :] * shade[..., None]
    concrete = (150.0 + 6.0 * grain + 4.0 * white)[..., None] * np.array([1.0, 0.99, 0.96], np.float32)
    rgb = paint * (1.0 - wear[..., None]) + concrete * wear[..., None]
    height = 0.5 + 0.05 * grain + 0.02 * roller + 0.02 * white - 0.08 * wear
    ao = np.clip(0.95 - 0.1 * wear, 0, 1)
    rough = np.clip(0.72 + 0.04 * roller + 0.12 * wear + 0.04 * dirt, 0, 1)
    _save(out_dir, "green_paint", rgb, height, ao, rough, strength=1.4)


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    slabs(out_dir)
    deck_pavers(out_dir)
    green_paint(out_dir)


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
    print("textures written")
