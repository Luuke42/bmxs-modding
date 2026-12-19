"""Photorealistic tileable PBR textures for Skatepark Silberhoehe (Halle/Saale).

Park surfaces (2048 px, UVs are meters x 0.5 -> tiling 1.0 = 2 x 2 m):
- slabs:                warm light-grey 40 x 40 cm sandblasted concrete slabs with subtle BMX tire scuffs
- deck_pavers:          crisp 20 x 10 cm running-bond concrete pavers with beveled chamfers & dusty joints
- green_paint:          rich weathered emerald/moss green acrylic concrete paint (matches user photo!)

Surrounding building facades (1024 px, floor-aligned UVs from generate_park.py):
- school_blue_facade:   Halle-Silberhoehe cobalt-blue paneled school (1 floor x 3 window bays = 3.6 x 9.0 m)
- school_yellow_facade: matching golden-ochre school accent panels & stairwell tower
- plattenbau_facade:    authentic East-German WBS-70 precast concrete Plattenbau (2 floors x 3 bays)
- plaster_facade:       warm cream-white German stucco with white-framed windows (1 floor x 3 bays)
- hall_facade:          vertical ribbed standing-seam metal cladding with clerestory windows
"""
from __future__ import annotations

import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from mesh_utils import height_to_normal, pack_hdrp_mask_map  # noqa: E402

PARK_SIZE = 2048
FAC_SIZE = 1024


def _noise(rng: np.random.Generator, size: int):
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]

    def band(scale: float, sx: float = 1.0, sy: float = 1.0) -> np.ndarray:
        f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * np.exp(-((f * scale) ** 2))))
        return ((n - n.mean()) / (n.std() + 1e-9)).astype(np.float32)

    return band


def _save(out_dir: str, name: str, rgb: np.ndarray, height: np.ndarray, ao: np.ndarray, rough: np.ndarray,
          strength: float, metallic: np.ndarray | None = None) -> None:
    if metallic is None:
        metallic = np.zeros_like(height, dtype=np.float32)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, f"{name}_albedo.png"))
    height_to_normal(np.clip(height, 0, 1).astype(np.float32), strength=strength).save(os.path.join(out_dir, f"{name}_normal.png"))
    pack_hdrp_mask_map(metallic, ao, np.full_like(height, 0.5), rough).save(os.path.join(out_dir, f"{name}_hdrp_maskmap.png"))


def _grid(size: int, cells_x: int, cells_y: int, stagger: bool, joint_px: float, chamfer_px: float):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cw, ch = size / cells_x, size / cells_y
    row = np.floor(yy / ch).astype(int)
    xs = xx + (row % 2) * (cw / 2 if stagger else 0.0)
    col = np.floor(xs / cw).astype(int) % cells_x
    dx = np.minimum(xs % cw, cw - xs % cw)
    dy = np.minimum(yy % ch, ch - yy % ch)
    d = np.minimum(dx, dy)
    cell = row * cells_x + col
    joint = d < joint_px / 2
    edge = np.clip((d - joint_px / 2) / chamfer_px, 0.0, 1.0)
    return cell, joint, edge, dx, dy


def _tire_scuffs(size: int, rng: np.random.Generator, count: int, alpha_max: float = 0.22) -> np.ndarray:
    im = Image.new("L", (size, size), 0)
    dr = ImageDraw.Draw(im)
    for _ in range(count):
        x0 = rng.uniform(0, size)
        y0 = rng.uniform(0, size)
        ang = rng.uniform(0, 2 * np.pi)
        length = rng.uniform(size * 0.08, size * 0.34)
        curv = rng.uniform(-0.45, 0.45)
        pts = []
        for s in range(14):
            t = s / 13.0
            a = ang + curv * t
            pts.append((x0 + np.cos(a) * length * t, y0 + np.sin(a) * length * t))
        w = int(rng.integers(max(2, size // 340), max(4, size // 150)))
        val = int(rng.uniform(35, 115))
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                dr.line([(p[0] + ox, p[1] + oy) for p in pts], fill=val, width=w)
    im = im.filter(ImageFilter.GaussianBlur(size / 900.0))
    return (np.array(im, dtype=np.float32) / 255.0) * alpha_max


# ---------------------------------------------------------------------------------------------
# 1. Park Surfaces (2048 px)
# ---------------------------------------------------------------------------------------------
def slabs(out_dir: str) -> None:
    S = PARK_SIZE
    rng = np.random.default_rng(611)
    band = _noise(rng, S)
    cell, joint, edge, _, _ = _grid(S, 5, 5, False, joint_px=7.0, chamfer_px=10.0)  # 5 x 40 cm = 2 m
    per = rng.normal(0.0, 1.0, 25)[cell]
    tint = rng.normal(0.0, 1.0, 25)[cell]
    big, mid, fine, micro = band(220.0), band(52.0), band(11.0), band(2.4)
    white = rng.standard_normal((S, S)).astype(np.float32)
    stain = np.clip((band(110.0) - 0.85) * 0.55, 0, 1)
    scuff = _tire_scuffs(S, rng, count=22, alpha_max=0.16)
    moss = np.clip((band(36.0) - 0.65) * 0.8, 0, 1) * np.where(joint, 1.0, np.clip(1.0 - edge * 2.5, 0, 1) * 0.35)

    # Warm sandy-grey sandblasted slabs matching the owner's photo!
    luma = 176.0 + 5.5 * per + 5.0 * big + 3.5 * mid + 3.0 * fine + 3.5 * micro + 2.5 * white - 14.0 * stain
    luma = luma * (0.86 + 0.14 * (edge ** 0.7))
    luma = luma * (1.0 - scuff * 0.75)
    luma = np.where(joint, 96.0 + 9.0 * micro + 5.0 * white, luma)

    rgb = np.stack([
        luma * 1.015 + 1.8 * tint,
        luma * 0.992 + 0.4 * tint,
        luma * 0.948 - 1.6 * tint,
    ], -1)
    # Subtle moss/sand dust inside chamfered joints
    rgb = rgb * (1.0 - moss[..., None] * 0.45) + np.array([96.0, 102.0, 72.0], np.float32) * (moss[..., None] * 0.45)

    height = 0.56 + 0.04 * mid + 0.05 * fine + 0.04 * micro + 0.02 * white
    height = np.where(joint, 0.12 + 0.03 * micro, 0.12 + (height - 0.12) * (edge ** 0.55))
    ao = np.where(joint, 0.50, 0.88 + 0.12 * edge) * (1.0 - 0.15 * scuff)
    # Slightly smoother worn skate centers (0.72), matte joints/aggregates (0.84..0.92)
    rough = np.clip(0.84 - 0.11 * np.clip(edge, 0, 1) * (1.0 - stain) + 0.05 * stain + 0.04 * micro + 0.08 * joint, 0.65, 0.96)
    _save(out_dir, "slabs", rgb, height, ao, rough, strength=3.0)


def deck_pavers(out_dir: str) -> None:
    S = PARK_SIZE
    rng = np.random.default_rng(612)
    band = _noise(rng, S)
    cell, joint, edge, _, _ = _grid(S, 10, 20, True, joint_px=5.5, chamfer_px=8.5)  # 20 x 10 cm running bond
    n = 200
    per = rng.normal(0.0, 1.0, n)[cell]
    warm = rng.normal(0.0, 1.0, n)[cell]
    mid, fine, micro = band(52.0), band(12.0), band(2.2)
    white = rng.standard_normal((S, S)).astype(np.float32)
    stain = np.clip((band(120.0) - 0.8) * 0.55, 0, 1)
    moss = np.clip((band(28.0) - 0.7) * 0.9, 0, 1) * np.where(joint, 0.85, np.clip(1.0 - edge * 3.0, 0, 1) * 0.25)

    luma = 152.0 + 10.0 * per + 3.5 * mid + 3.5 * fine + 4.0 * micro + 3.0 * white - 14.0 * stain
    luma = luma * (0.80 + 0.20 * (edge ** 0.65))
    luma = np.where(joint, 78.0 + 8.0 * micro + 5.0 * white, luma)

    rgb = np.stack([
        luma * 1.022 + 3.4 * warm,
        luma * 0.985 + 1.0 * warm,
        luma * 0.935 - 2.6 * warm,
    ], -1)
    rgb = rgb * (1.0 - moss[..., None] * 0.55) + np.array([82.0, 96.0, 62.0], np.float32) * (moss[..., None] * 0.55)

    height = 0.62 + 0.04 * mid + 0.05 * fine + 0.04 * micro + 0.02 * white
    height = np.where(joint, 0.08 + 0.03 * micro, 0.08 + (height - 0.08) * (edge ** 0.62))
    ao = np.where(joint, 0.44, 0.84 + 0.16 * edge)
    rough = np.clip(0.82 + 0.05 * micro + 0.06 * stain + 0.10 * joint, 0.68, 0.96)
    _save(out_dir, "deck_pavers", rgb, height, ao, rough, strength=3.6)


def green_paint(out_dir: str) -> None:
    S = PARK_SIZE
    rng = np.random.default_rng(613)
    band = _noise(rng, S)
    big, mid, fine, micro = band(220.0), band(50.0), band(12.0), band(2.4)
    roller = band(26.0, sx=0.07, sy=1.0)
    white = rng.standard_normal((S, S)).astype(np.float32)

    # Authentic chipped concrete patches & dark BMX tire tracks (matching real painted concrete ramps!)
    wear = np.clip((band(42.0) + 0.55 * band(10.0) - 2.15) * 2.1, 0, 1)
    chalk = np.clip((band(140.0) - 0.65) * 0.35, 0, 1)
    dirt = np.clip((band(95.0) - 0.65) * 0.45, 0, 1)
    scuff = _tire_scuffs(S, rng, count=28, alpha_max=0.22)

    # Rich vibrant emerald/moss green acrylic sampled from the owner's photo (NOT dull washed grey-green!)
    base = np.array([72.0, 134.0, 68.0], np.float32)
    shade = 1.0 + 0.065 * big + 0.035 * mid + 0.025 * roller + 0.018 * fine + 0.015 * micro + 0.010 * white - 0.14 * dirt
    paint = base[None, None, :] * shade[..., None]
    # Soft sun-bleached chalky highlight areas
    paint = paint * (1.0 - chalk[..., None] * 0.16) + np.array([128.0, 162.0, 118.0], np.float32) * (chalk[..., None] * 0.16)
    # Dark rubber scuff streaks
    paint = paint * (1.0 - scuff[..., None] * 0.85) + np.array([34.0, 36.0, 32.0], np.float32) * (scuff[..., None] * 0.85)
    # Exposed troweled concrete beneath chipped paint
    concrete = (162.0 + 8.0 * fine + 6.0 * micro + 4.0 * white)[..., None] * np.array([1.0, 0.985, 0.94], np.float32)
    rgb = paint * (1.0 - wear[..., None]) + concrete * wear[..., None]

    height = 0.54 + 0.04 * fine + 0.03 * micro + 0.025 * roller + 0.02 * white - 0.11 * wear
    ao = np.clip(0.95 - 0.16 * wear - 0.10 * scuff, 0.55, 1.0)
    # Semi-matte painted concrete (0.60..0.76) with rougher exposed chips (0.88)
    rough = np.clip(0.64 + 0.05 * roller + 0.05 * chalk + 0.22 * wear + 0.06 * dirt - 0.08 * scuff, 0.52, 0.94)
    _save(out_dir, "green_paint", rgb, height, ao, rough, strength=2.0)


# ---------------------------------------------------------------------------------------------
# 2. Architectural Building Facades (1024 px, crisp multi-pane windows + glossy MaskMap glass!)
# ---------------------------------------------------------------------------------------------
def _draw_window(rgb: np.ndarray, height: np.ndarray, ao: np.ndarray, rough: np.ndarray,
                 x0: int, y0: int, x1: int, y1: int, panes_x: int, panes_y: int,
                 rng: np.random.Generator, frame_col=(236, 236, 232), sill_col=(188, 186, 180)) -> None:
    S = rgb.shape[0]
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(S, x1), min(S, y1)
    if x1 <= x0 + 8 or y1 <= y0 + 8:
        return
    # Dark outer recess shadow
    rgb[y0:y1, x0:x1] = (46, 52, 58)
    height[y0:y1, x0:x1] = 0.18
    ao[y0:y1, x0:x1] = 0.52
    rough[y0:y1, x0:x1] = 0.65

    # White window frame
    fw = max(4, (x1 - x0) // 26)
    fx0, fy0, fx1, fy1 = x0 + 3, y0 + 3, x1 - 3, y1 - 3
    rgb[fy0:fy1, fx0:fx1] = frame_col
    height[fy0:fy1, fx0:fx1] = 0.42
    ao[fy0:fy1, fx0:fx1] = 0.86
    rough[fy0:fy1, fx0:fx1] = 0.46

    # Interior glass panes with varied blinds / curtains & sky gradient reflection!
    gx0, gy0, gx1, gy1 = fx0 + fw, fy0 + fw, fx1 - fw, fy1 - fw
    pw = (gx1 - gx0) / panes_x
    ph = (gy1 - gy0) / panes_y
    for iy in range(panes_y):
        for ix in range(panes_x):
            px0 = int(gx0 + ix * pw + (fw * 0.45 if ix > 0 else 0))
            px1 = int(gx0 + (ix + 1) * pw - (fw * 0.45 if ix < panes_x - 1 else 0))
            py0 = int(gy0 + iy * ph + (fw * 0.45 if iy > 0 else 0))
            py1 = int(gy0 + (iy + 1) * ph - (fw * 0.45 if iy < panes_y - 1 else 0))
            if px1 <= px0 + 2 or py1 <= py0 + 2:
                continue
            h_p = py1 - py0
            grad = np.linspace(1.22, 0.72, h_p, dtype=np.float32)[:, None, None]
            base_g = np.array([42.0, 62.0, 86.0], np.float32) * rng.uniform(0.82, 1.25)
            # Some rooms lit warm/soft interior blind tone
            blind_roll = rng.random()
            pane = base_g[None, None, :] * grad
            if blind_roll < 0.28:
                bh = int(h_p * rng.uniform(0.35, 0.75))
                pane[:bh] = pane[:bh] * 0.35 + np.array([178.0, 172.0, 158.0], np.float32) * 0.65
            elif blind_roll < 0.42:
                pane = pane * 0.62 + np.array([150.0, 146.0, 134.0], np.float32) * 0.38
            rgb[py0:py1, px0:px1] = np.clip(pane, 0, 255)
            height[py0:py1, px0:px1] = 0.24
            ao[py0:py1, px0:px1] = 0.90
            rough[py0:py1, px0:px1] = 0.12  # glossy sky-reflecting glass!

    # Concrete / aluminum protruding window sill
    sy1 = min(S, y1 + 8)
    rgb[y1:sy1, max(0, x0 - 4):min(S, x1 + 4)] = sill_col
    height[y1:sy1, max(0, x0 - 4):min(S, x1 + 4)] = 0.76
    ao[y1:sy1, max(0, x0 - 4):min(S, x1 + 4)] = 0.92
    rough[y1:sy1, max(0, x0 - 4):min(S, x1 + 4)] = 0.58


def _school_facade(out_dir: str, name: str, base_rgb, trim_rgb, seed: int) -> None:
    """1 floor vertically x 3 classroom window bays horizontally (matches Halle-Silberhoehe school in photo!)."""
    S = FAC_SIZE
    rng = np.random.default_rng(seed)
    band = _noise(rng, S)
    mid, fine = band(60.0), band(8.0)

    rgb = np.broadcast_to(np.array(base_rgb, np.float32)[None, None, :], (S, S, 3)).copy()
    rgb *= (0.96 + 0.04 * mid[..., None] + 0.025 * fine[..., None])
    height = np.full((S, S), 0.62, np.float32) + 0.015 * fine
    ao = np.full((S, S), 0.96, np.float32)
    rough = np.full((S, S), 0.52, np.float32) + 0.04 * fine

    # Clean architectural cladding panel grid seams (matches crisp modular school facade in photo!)
    for px in range(0, S, S // 12):
        rgb[:, px:px + 3] *= 0.80
        height[:, px:px + 3] = 0.48
        ao[:, px:px + 3] = 0.76
    for py in (int(S * 0.22), int(S * 0.78), 0, S - 3):
        rgb[py:py + 3, :] *= 0.78
        height[py:py + 3, :] = 0.46
        ao[py:py + 3, :] = 0.74

    # Horizontal contrast accent band along bottom spandrel (yellow on blue wing, blue-grey on yellow wing!)
    rgb[int(S * 0.80):int(S * 0.94), :] = (
        np.array(trim_rgb, np.float32)[None, None, :] * (0.96 + 0.04 * mid[int(S * 0.80):int(S * 0.94), :, None])
    )
    height[int(S * 0.80):int(S * 0.94), :] = 0.68

    # 3 crisp wide classroom windows per tile
    bay_w = S // 3
    for b in range(3):
        bx0 = b * bay_w + 34
        bx1 = (b + 1) * bay_w - 34
        _draw_window(rgb, height, ao, rough, bx0, int(S * 0.25), bx1, int(S * 0.74), 3, 2, rng)

    _save(out_dir, name, rgb, height, ao, rough, strength=2.6)


def plattenbau_facade(out_dir: str) -> None:
    """Authentic WBS-70 East-German concrete Plattenbau (2 floors x 3 bays = 6.0 x 10.5 m)."""
    S = FAC_SIZE
    rng = np.random.default_rng(640)
    band = _noise(rng, S)
    big, mid, fine = band(90.0), band(26.0), band(3.5)

    # Warm weathered precast exposed-aggregate concrete panels (matching top-left building in photo!)
    base = np.array([152.0, 146.0, 136.0], np.float32)
    rgb = base[None, None, :] * (0.92 + 0.07 * big[..., None] + 0.04 * mid[..., None] + 0.03 * fine[..., None])
    height = np.full((S, S), 0.64, np.float32) + 0.03 * fine
    ao = np.full((S, S), 0.94, np.float32)
    rough = np.full((S, S), 0.84, np.float32) + 0.05 * fine

    # Precast concrete slab expansion seams
    for px in range(0, S, S // 3):
        rgb[:, px:px + 6] *= 0.66
        height[:, px:px + 6] = 0.35
        ao[:, px:px + 6] = 0.62
    for py in (0, S // 2, S - 6):
        rgb[py:py + 6, :] *= 0.66
        height[py:py + 6, :] = 0.35
        ao[py:py + 6, :] = 0.62

    # Subtle per-panel tone shift
    bay_w = S // 3
    fl_h = S // 2
    for fl in range(2):
        for b in range(3):
            y0, y1 = fl * fl_h, (fl + 1) * fl_h
            x0, x1 = b * bay_w, (b + 1) * bay_w
            rgb[y0:y1, x0:x1] *= rng.uniform(0.95, 1.05)
            if b == 1:
                # Recessed loggia balcony in middle bay
                lx0, lx1 = x0 + 28, x1 - 28
                ly0, ly1 = y0 + 38, y1 - 28
                rgb[ly0:ly1, lx0:lx1] *= 0.60
                height[ly0:ly1, lx0:lx1] = 0.25
                ao[ly0:ly1, lx0:lx1] = 0.52
                _draw_window(rgb, height, ao, rough, lx0 + 24, ly0 + 18, lx1 - 24, ly1 - 95, 2, 2, rng)
                # Muted balcony railing panel
                parapet_col = (182, 178, 166) if fl == 0 else (166, 174, 176)
                rgb[ly1 - 92:ly1, lx0:lx1] = parapet_col
                height[ly1 - 92:ly1, lx0:lx1] = 0.72
                ao[ly1 - 92:ly1, lx0:lx1] = 0.90
                rough[ly1 - 92:ly1, lx0:lx1] = 0.68
                # Top handrail bar
                rgb[ly1 - 102:ly1 - 92, lx0:lx1] = (92, 96, 98)
            else:
                _draw_window(rgb, height, ao, rough, x0 + 58, y0 + 115, x1 - 58, y1 - 145, 2, 1, rng)

    _save(out_dir, "plattenbau_facade", rgb, height, ao, rough, strength=2.8)


def plaster_facade(out_dir: str) -> None:
    """Warm cream-white German stucco with neat white-framed windows (1 floor x 3 bays)."""
    S = FAC_SIZE
    rng = np.random.default_rng(650)
    band = _noise(rng, S)
    big, mid, fine = band(90.0), band(28.0), band(2.8)

    base = np.array([218.0, 212.0, 198.0], np.float32)
    rgb = base[None, None, :] * (0.94 + 0.05 * big[..., None] + 0.025 * mid[..., None] + 0.02 * fine[..., None])
    height = np.full((S, S), 0.60, np.float32) + 0.03 * fine
    ao = np.full((S, S), 0.95, np.float32)
    rough = np.full((S, S), 0.86, np.float32) + 0.04 * fine

    # Subtle floor cornice line
    rgb[S - 18:S, :] *= 0.88
    height[S - 18:S, :] = 0.72
    bay_w = S // 3
    for b in range(3):
        _draw_window(rgb, height, ao, rough, b * bay_w + 74, int(S * 0.24), (b + 1) * bay_w - 74, int(S * 0.72), 2, 1, rng)

    _save(out_dir, "plaster_facade", rgb, height, ao, rough, strength=2.2)


def hall_facade(out_dir: str) -> None:
    """Standing-seam trapezoidal metal sports hall cladding with clerestory ribbon windows."""
    S = FAC_SIZE
    rng = np.random.default_rng(660)
    xx = np.arange(S, dtype=np.float32)[None, :]
    rib = np.broadcast_to(0.5 + 0.5 * np.sin(xx * (2.0 * np.pi / 16.0)), (S, S)).copy()
    band = _noise(rng, S)
    mid = band(75.0)

    base = np.array([202.0, 206.0, 210.0], np.float32)
    rgb = base[None, None, :] * (0.92 + 0.07 * rib[..., None] + 0.04 * mid[..., None])
    height = 0.45 + 0.22 * rib
    ao = 0.82 + 0.16 * rib
    rough = np.full((S, S), 0.46, np.float32)
    metal = np.full((S, S), 0.42, np.float32)

    # Concrete lower plinth
    p_y = int(S * 0.84)
    rgb[p_y:, :] = np.array([138.0, 136.0, 132.0], np.float32) * (0.94 + 0.06 * mid[p_y:, :, None])
    height[p_y:, :] = 0.65
    rough[p_y:, :] = 0.84
    metal[p_y:, :] = 0.0

    # Upper ribbon clerestory windows
    wy0, wy1 = int(S * 0.16), int(S * 0.30)
    for b in range(4):
        _draw_window(rgb, height, ao, rough, b * (S // 4) + 18, wy0, (b + 1) * (S // 4) - 18, wy1, 3, 1, rng,
                     frame_col=(82, 86, 92), sill_col=(110, 114, 118))
        metal[wy0:wy1, b * (S // 4) + 18:(b + 1) * (S // 4) - 18] = 0.0

    _save(out_dir, "hall_facade", rgb, height, ao, rough, strength=2.8, metallic=metal)


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    slabs(out_dir)
    deck_pavers(out_dir)
    green_paint(out_dir)
    _school_facade(out_dir, "school_blue_facade",   base_rgb=(44.0, 108.0, 174.0),  trim_rgb=(218.0, 168.0, 52.0), seed=621)
    _school_facade(out_dir, "school_yellow_facade", base_rgb=(218.0, 168.0, 50.0),  trim_rgb=(54.0, 106.0, 162.0), seed=622)
    plattenbau_facade(out_dir)
    plaster_facade(out_dir)
    hall_facade(out_dir)


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
    print("Silberhoehe 2K park + 1K facade PBR textures written.")
