"""AAA / Film-Reference 2K PBR Textures & Summer Skybox for Skatepark Ochtersum (Hildesheim),
matched 1:1 to real reference photographs user_ref01..user_ref04.

Self-contained 2048 px generator (uses ../../tools/mesh_utils.py for normal & HDRP MaskMap packing).
UVs in generate_park.py are meters x 0.5 (1 UV unit = 2.0 m):
- wood:                 Chestnut-brown phenolic SkateLite / Siebdruckplatte (~#5A3B2E-#463128), 1.22 x 2.44 m sheets
- wood_dark:            Charcoal-espresso phenolic SkateLite (curbs, manny pad divider)
- wood_grey:            Weathered warm-grey skate surface panels (plateau deck, banks, flyout)
- wood_white:           Weathered matte white-painted concrete (#DCDAD5) — backing walls, 5-stair, hubbas, sides (ZERO graffiti)
- wood_slats:           Dark weathered vertical planks (~12.5 cm) for the steep quarter
- pavers:               4 x 4 m (800 unique 20 x 10 cm stones!) running-bond Beton-Rechteckpflaster (tiling 0.5 -> zero repetition)
- toeplate_steel:       Bolted blue-grey steel entry toe-plates (#3E454D) with worn white rectangular warning dashes (user_ref03)
- magenta_rail:         Deep magenta-pink (#A6245A) powder-coated square-tube steel rail + metallic silver grind wear on top face
- red_brick:            Weathered German dark red-brick perimeter retaining wall (#6E3A30, user_ref04)
- concrete_weathered:   Precast German concrete coping stones, curbs, plinths & spine
- galvanized_steel:     Zinc-spangled brushed galvanized steel (coping pipes, hubba L-angles, masts, fence posts)
- wire_mesh_fence:      RGBA alpha-cutout galvanized wire-mesh fence (JFA-dilated, crisp at distance, user_ref02/03)
- grass_summer:         Rich natural German summer meadow lawn (user_ref04)
- ochtersum_highrise:   Authentic 1970s Hildesheim residential tower facade (balconies, windows, concrete panels)
- ochtersum_summer_skybox: 2048 x 1024 crisp German summer blue sky with sunlit fluffy cumulus clouds (user_ref04)
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from mesh_utils import height_to_normal, pack_hdrp_mask_map  # noqa: E402

SIZE = 2048


# ---------------------------------------------------------------------------------------------
# Core Procedural Noise, Grid, Wear & Export Helpers
# ---------------------------------------------------------------------------------------------

def _noise(rng: np.random.Generator, size: int = SIZE):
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
    xs = xx + (row % 2) * (cw / 2.0 if stagger else 0.0)
    col = np.floor(xs / cw).astype(int) % cells_x
    dx = np.minimum(xs % cw, cw - xs % cw)
    dy = np.minimum(yy % ch, ch - yy % ch)
    d = np.minimum(dx, dy)
    cell = row * cells_x + col
    joint = d < joint_px * 0.5
    edge = np.clip((d - joint_px * 0.5) / chamfer_px, 0.0, 1.0)
    return cell, joint, edge, dx, dy


def _tire_scuffs(size: int, rng: np.random.Generator, count: int, alpha_max: float = 0.24,
                 vertical_bias: bool = False) -> np.ndarray:
    im = Image.new("L", (size, size), 0)
    dr = ImageDraw.Draw(im)
    for _ in range(count):
        x0 = rng.uniform(0, size)
        y0 = rng.uniform(0, size)
        if vertical_bias:
            ang = math.pi * 0.5 + rng.uniform(-0.32, 0.32)
        else:
            ang = rng.uniform(0, 2.0 * math.pi)
        length = rng.uniform(size * 0.10, size * 0.38)
        curv = rng.uniform(-0.35, 0.35)
        pts = []
        for s in range(16):
            t = s / 15.0
            a = ang + curv * t
            pts.append((x0 + math.cos(a) * length * t, y0 + math.sin(a) * length * t))
        w = int(rng.integers(max(3, size // 260), max(7, size // 120)))
        val = int(rng.uniform(45, 135))
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                dr.line([(p[0] + ox, p[1] + oy) for p in pts], fill=val, width=w)
    im = im.filter(ImageFilter.GaussianBlur(size / 650.0))
    return (np.array(im, dtype=np.float32) / 255.0) * alpha_max


def _jfa_dilate_rgba(rgba: np.ndarray, alpha_thresh: int = 24) -> np.ndarray:
    """Jump Flood Algorithm RGB dilation across transparent pixels (eliminates dark mip halos)."""
    h, w, _ = rgba.shape
    mask = rgba[..., 3] >= alpha_thresh
    if not np.any(mask) or np.all(mask):
        return rgba
    yy, xx = np.mgrid[0:h, 0:w].astype(np.int32)
    seed_y = np.where(mask, yy, -1)
    seed_x = np.where(mask, xx, -1)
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
            cv = cy >= 0
            cd = (yy - cy) ** 2 + (xx - cx) ** 2
            better = cv & (cd < best_d)
            best_d = np.where(better, cd, best_d)
            best_y = np.where(better, cy, best_y)
            best_x = np.where(better, cx, best_x)
        seed_y, seed_x = best_y, best_x
        step >>= 1
    out = rgba.copy()
    out[..., :3] = rgba[np.clip(seed_y, 0, h - 1), np.clip(seed_x, 0, w - 1), :3]
    return out


# ---------------------------------------------------------------------------------------------
# 1. Chestnut-Brown Phenolic SkateLite (Siebdruckplatte) + Charcoal & Warm-Grey Variants
# ---------------------------------------------------------------------------------------------

def _phenolic_panel(
    out_dir: str,
    name: str,
    seed: int,
    base_rgb: tuple,
    dust_rgb: tuple,
    scuff_dark_rgb: tuple,
    rough_base: float,
    dust_amt: float,
    panel_contrast: float = 0.055,
    phenolic_weave: bool = True,
) -> None:
    """2K weathered phenolic SkateLite / Siebdruckplatte sheets (2 x 1.22 m wide, 2.44 m tall per tile).
    Crisp beveled panel seams, countersunk fastener rows, fine resin weave & dusty BMX tire wear."""
    S = SIZE
    rng = np.random.default_rng(seed)
    band = _noise(rng, S)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # 2 side-by-side 1.22 m wide sheets, 1 full 2.44 m tall sheet (with staggered horizontal butt joint)
    sheet_w = S / 2.0
    dx = np.minimum(xx % sheet_w, sheet_w - (xx % sheet_w))
    sheet_col = (xx // sheet_w).astype(int)
    # Horizontal joint offset per column (sheet 0 at y=0, sheet 1 at y=S/2) for natural staggered construction
    y_shift = np.where(sheet_col == 1, (yy + S * 0.5) % S, yy)
    dy = np.minimum(y_shift, S - y_shift)

    # Crisp subtle plywood sheet seam groove (2.6 px) + subtle chamfered lip (5 px)
    seam_d = np.minimum(dx, dy)
    seam = seam_d < 2.6
    seam_edge = np.clip((seam_d - 2.6) / 5.5, 0.0, 1.0)
    # Subtle wear halo along panel joints (natural, NOT heavy black ink!)
    seam_halo = np.exp(-((seam_d / 18.0) ** 2)) * 0.60

    # Vectorized countersunk galvanized fastener screw rows along sheet edges & middle joist rib (fast!)
    screws = np.zeros((S, S), np.float32)
    screw_rim = np.zeros((S, S), np.float32)
    y_mod = ((y_shift - 32.0) % 108.0)
    dy_s = np.minimum(y_mod, 108.0 - y_mod)
    for x0 in (0.0, sheet_w):
        for xs in (x0 + 20.0, x0 + sheet_w * 0.5, x0 + sheet_w - 20.0):
            dx_s = np.minimum(np.abs(xx - xs), S - np.abs(xx - xs))
            r = np.sqrt(dx_s * dx_s + dy_s * dy_s)
            screws = np.maximum(screws, np.clip(1.0 - r / 5.0, 0.0, 1.0))
            screw_rim = np.maximum(screw_rim, np.exp(-(((r - 5.5) / 2.2) ** 2)))

    # Multi-scale phenolic resin tone, subtle vertical grain (sx small, sy=1 -> vertical along V!), and fine weave
    big = band(260.0)
    mid = band(68.0)
    fine = band(14.0)
    micro = band(2.4)
    grain = band(18.0, sx=0.06, sy=1.0)      # longitudinal grain running up the ramp slope!
    white = rng.standard_normal((S, S)).astype(np.float32)

    if phenolic_weave:
        weave = (np.sin(xx * (2.0 * math.pi / 6.0)) * np.sin(yy * (2.0 * math.pi / 6.0))).astype(np.float32)
    else:
        weave = np.zeros((S, S), np.float32)

    # Natural longitudinal dusty tire-track wear sweeps running up the ramp (matched to user_ref04!)
    tire_dust = _tire_scuffs(S, rng, count=48, alpha_max=0.34, vertical_bias=True)
    tire_black = _tire_scuffs(S, rng, count=24, alpha_max=0.20, vertical_bias=True)
    dust_streak = np.clip((band(64.0, sx=0.22, sy=1.0) + 0.45 * band(180.0) - 0.15) * 0.36, 0.0, 1.0) * dust_amt
    runoff = np.clip(band(42.0, sx=0.10, sy=1.0) - 0.30, 0.0, 2.0) * 0.07

    per_sheet = np.where(sheet_col == 0, -panel_contrast * 0.5, panel_contrast * 0.5)
    base = np.array(base_rgb, np.float32)
    shade = (
        1.0
        + per_sheet
        + 0.065 * big
        + 0.035 * mid
        + 0.025 * grain
        + 0.018 * fine
        + 0.012 * micro
        + 0.007 * white
        - runoff
        - 0.08 * seam_halo
    )
    rgb = base[None, None, :] * shade[..., None]

    # Blend smooth dusty weathered riding sheen (warm taupe-grey dust seen in user_ref03 & user_ref04!)
    dust_w = np.clip(dust_streak + tire_dust * 0.78, 0.0, 0.62)
    dust_c = np.array(dust_rgb, np.float32) * (1.0 + 0.05 * fine[..., None])
    rgb = rgb * (1.0 - dust_w[..., None]) + dust_c * dust_w[..., None]

    # Dark rubber BMX tire streaks
    scuff_c = np.array(scuff_dark_rgb, np.float32)
    rgb = rgb * (1.0 - tire_black[..., None] * 0.65) + scuff_c * (tire_black[..., None] * 0.65)

    # Chamfered edge darkening, realistic recessed panel seams, metallic countersunk screws
    rgb *= (0.82 + 0.18 * seam_edge)[..., None]
    rgb[seam] = base * 0.42
    screw_col = np.array([128.0, 130.0, 132.0], np.float32)
    rgb = rgb * (1.0 - 0.62 * screws[..., None]) + screw_col * (0.62 * screws[..., None])
    rgb *= (1.0 - 0.25 * screw_rim)[..., None]

    height = (
        0.58
        + 0.025 * mid
        + 0.022 * grain
        + 0.018 * fine
        + 0.012 * micro
        + 0.015 * weave
        - 0.24 * screws
    )
    height = np.where(seam, 0.06, 0.06 + (height - 0.06) * (0.55 + 0.45 * seam_edge))
    ao = np.where(seam, 0.34, np.clip(0.86 + 0.14 * seam_edge - 0.28 * screws - 0.12 * seam_halo, 0.35, 1.0))

    # Realistic phenolic resin semi-matte sheen: dustier/worn spots are rougher, clean phenolic catches subtle sky reflection
    rough = np.clip(
        rough_base
        + 0.06 * big
        + 0.04 * fine
        + 0.16 * dust_w
        - 0.09 * tire_black
        - 0.03 * weave
        + 0.14 * seam,
        0.44,
        0.95,
    )
    metallic = np.clip(screws * 0.78, 0.0, 0.80)
    _save(out_dir, name, rgb, height, ao, rough, strength=2.6, metallic=metallic)


def wood(out_dir: str) -> None:
    """Warm chestnut/mahogany-brown weathered phenolic SkateLite (~#5A3B2E - #463128, user_ref04/01/03)."""
    _phenolic_panel(
        out_dir,
        "wood",
        seed=711,
        base_rgb=(88.0, 58.0, 46.0),        # authentic rich chestnut-mahogany phenolic (#583A2E)
        dust_rgb=(132.0, 118.0, 108.0),     # sun-baked dusty tire patina seen on user_ref04 & user_ref03
        scuff_dark_rgb=(36.0, 27.0, 23.0),
        rough_base=0.62,
        dust_amt=0.42,
        panel_contrast=0.075,
        phenolic_weave=True,
    )


def wood_dark(out_dir: str) -> None:
    """Weathered charcoal-espresso phenolic panels for curbs & manny pad divider."""
    _phenolic_panel(
        out_dir,
        "wood_dark",
        seed=714,
        base_rgb=(60.0, 56.0, 53.0),
        dust_rgb=(112.0, 108.0, 102.0),
        scuff_dark_rgb=(26.0, 25.0, 24.0),
        rough_base=0.68,
        dust_amt=0.36,
        panel_contrast=0.055,
        phenolic_weave=True,
    )


def wood_grey(out_dir: str) -> None:
    """Weathered warm-grey skate surface panels for plateau deck, banks & flyout (user_ref02/03)."""
    _phenolic_panel(
        out_dir,
        "wood_grey",
        seed=715,
        base_rgb=(136.0, 130.0, 123.0),
        dust_rgb=(162.0, 156.0, 148.0),
        scuff_dark_rgb=(54.0, 51.0, 48.0),
        rough_base=0.72,
        dust_amt=0.30,
        panel_contrast=0.050,
        phenolic_weave=False,
    )


# ---------------------------------------------------------------------------------------------
# 2. Weathered Matte White-Painted Concrete (#DCDAD5) — Quarter Backing Walls, 5-Stair, Hubbas, Sides
# ---------------------------------------------------------------------------------------------

def wood_white(out_dir: str) -> None:
    """Weathered matte white-painted concrete (#DCDAD5, user_ref01, user_ref02, user_ref03):
    Subtle vertical rain streaks, precast concrete panel seam joints, realistic dark shoe/tire scuffs,
    matte concrete micro-pitting & roughness (ZERO shiny plastic, ZERO repeating graffiti!)."""
    S = SIZE
    rng = np.random.default_rng(716)
    band = _noise(rng, S)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # Vertical precast concrete panel seam joints every ~1.22 m (NO dark horizontal grid line — matches user_ref01!)
    sheet_w = S / 2.0
    dx = np.minimum(xx % sheet_w, sheet_w - (xx % sheet_w))
    seam = dx < 2.6
    seam_edge = np.clip((dx - 2.6) / 6.5, 0.0, 1.0)
    panel_id = (xx // sheet_w).astype(int)

    # Multi-scale weathered matte concrete texture + authentic VERTICAL rain drip streaks (user_ref01!)
    big = band(240.0)
    mid = band(62.0)
    fine = band(14.0)
    micro = band(2.2)
    rain_streaks = np.clip(band(44.0, sx=0.09, sy=1.0) + 0.45 * band(18.0, sx=0.07, sy=1.0) - 0.30, 0.0, 2.2)
    rain_fine = np.clip(band(10.0, sx=0.06, sy=1.0) - 0.50, 0.0, 1.8)
    white = rng.standard_normal((S, S)).astype(np.float32)

    # Realistic dark BMX shoe/tire/wax scuffs (scattered cleanly — NO cartoon graffiti!)
    scuff = _tire_scuffs(S, rng, count=20, alpha_max=0.16, vertical_bias=False)

    # Subtle grime patches & seam darkening (keeps #DCDAD5 crisp bright weathered matte white even in ACES!)
    grime = np.clip((band(120.0) + 0.35 * band(34.0) - 0.68) * 0.44, 0.0, 1.0)
    seam_stain = np.exp(-((dx / 28.0) ** 2)) * 0.14

    # Exposed micro-pitting tiny dark concrete pinholes (classic cast concrete)
    pores = (band(1.6) < -2.42).astype(np.float32)

    # Bright weathered matte white-painted concrete (#DCDAD5 in sunlit ACES!)
    base = np.array([234.0, 232.0, 227.0], np.float32)
    panel_shift = np.where(panel_id == 0, -0.010, 0.010)
    shade = (
        1.0
        + panel_shift
        + 0.022 * big
        + 0.016 * mid
        + 0.012 * fine
        + 0.010 * micro
        + 0.006 * white
        - 0.055 * rain_streaks
        - 0.030 * rain_fine
        - 0.065 * grime
        - 0.045 * seam_stain
    )
    rgb = base[None, None, :] * shade[..., None]

    # Subtle warm-grey weathered grime & vertical rain-streak patina
    grime_col = np.array([164.0, 161.0, 154.0], np.float32)
    dirt_m = np.clip(0.20 * grime + 0.15 * rain_streaks + seam_stain, 0.0, 0.36)
    rgb = rgb * (1.0 - dirt_m[..., None]) + grime_col * dirt_m[..., None]

    # Dark rubber shoe & tire scuff streaks
    rgb = rgb * (1.0 - scuff[..., None] * 0.65) + np.array([68.0, 67.0, 64.0], np.float32) * (scuff[..., None] * 0.65)

    # Subtle recessed vertical precast joint & concrete micro-pores
    rgb *= (0.86 + 0.14 * seam_edge)[..., None]
    rgb[seam] = np.array([138.0, 136.0, 130.0], np.float32)
    rgb *= (1.0 - 0.22 * pores)[..., None]

    height = 0.58 + 0.032 * mid + 0.036 * fine + 0.034 * micro + 0.018 * white - 0.16 * pores
    height = np.where(seam, 0.12, 0.12 + (height - 0.12) * (0.65 + 0.35 * seam_edge))
    ao = np.where(seam, 0.44, np.clip(0.88 + 0.12 * seam_edge - 0.14 * grime - 0.12 * pores, 0.45, 1.0))
    # Strictly MATTE painted concrete (0.82 .. 0.95) — NEVER shiny plastic!
    rough = np.clip(0.85 + 0.045 * micro + 0.05 * grime + 0.03 * rain_streaks - 0.05 * scuff + 0.08 * seam, 0.78, 0.96)
    _save(out_dir, "wood_white", rgb, height, ao, rough, strength=2.6)


# ---------------------------------------------------------------------------------------------
# 3. Dark Vertical Timber Slats (Steep Quarter)
# ---------------------------------------------------------------------------------------------

def wood_slats(out_dir: str) -> None:
    """2K dark weathered vertical timber planks (~12.5 cm wide) for the steep quarter."""
    S = SIZE
    rng = np.random.default_rng(712)
    band = _noise(rng, S)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    n = 16
    w = S / n
    plank = (xx // w).astype(int)
    d = np.minimum(xx % w, w - (xx % w))
    gap = d < 4.5
    edge = np.clip((d - 4.5) / 6.5, 0.0, 1.0)
    per = rng.normal(0.0, 1.0, n)[plank]
    grain = band(14.0, sx=0.05, sy=1.0)
    big, fine, micro = band(160.0), band(14.0), band(2.4)
    wear = np.clip((band(36.0) - 1.55) * 0.9, 0.0, 0.75)

    base = np.array([58.0, 50.0, 45.0], np.float32)
    shade = 1.0 + 0.07 * per + 0.055 * big + 0.045 * grain + 0.025 * fine + 0.015 * micro
    rgb = base[None, None, :] * shade[..., None]
    bare = np.stack([112.0 + 14.0 * grain, 90.0 + 10.0 * grain, 72.0 + 8.0 * grain], -1)
    rgb = rgb * (1.0 - wear[..., None]) + bare * wear[..., None]
    rgb *= (0.76 + 0.24 * edge)[..., None]
    rgb[gap] = 18.0

    height = np.where(gap, 0.05, 0.56 + 0.04 * grain + 0.025 * fine + 0.015 * micro) * (0.68 + 0.32 * edge)
    ao = np.where(gap, 0.28, 0.86 + 0.12 * edge)
    rough = np.clip(0.80 + 0.06 * wear + 0.04 * micro, 0.68, 0.95)
    _save(out_dir, "wood_slats", rgb, height, ao, rough, strength=3.0)


# ---------------------------------------------------------------------------------------------
# 4. Interlocking Rectangular Concrete Pavers (Beton-Rechteckpflaster, user_ref03 & user_ref04)
# ---------------------------------------------------------------------------------------------

def pavers(out_dir: str) -> None:
    """2K 4 x 4 m running-bond 20 x 10 cm Beton-Rechteckpflaster (800 unique stones per tile!).
    Warm weathered light-grey concrete pavers with crisp chamfered edges, sandy mortar joints,
    subtle per-stone tonal variation, anti-tiling macro weathering & BMX scuffs (tiling 0.5 in Unity)."""
    S = SIZE
    rng = np.random.default_rng(713)
    band = _noise(rng, S)
    # 20 columns (20 cm each = 4.0 m) x 40 rows (10 cm each = 4.0 m) -> 800 unique pavers per tile!
    cell, joint, edge, _, _ = _grid(S, 20, 40, True, joint_px=4.8, chamfer_px=7.2)
    n = 800
    per = rng.normal(0.0, 1.0, n)[cell]
    warm = rng.normal(0.0, 1.0, n)[cell]
    # Occasional slightly darker/warmer natural concrete batch paver (authentic German park floor!)
    accent = (rng.random(n) < 0.09).astype(np.float32)[cell]

    big = band(260.0)     # broad 4m anti-tiling macro variation
    mid = band(62.0)
    fine = band(14.0)
    micro = band(2.4)
    white = rng.standard_normal((S, S)).astype(np.float32)

    stain = np.clip((band(145.0) - 0.65) * 0.55, 0.0, 1.0)
    scuff = _tire_scuffs(S, rng, count=22, alpha_max=0.14)
    moss = np.clip((band(42.0) - 0.72) * 0.85, 0.0, 1.0) * np.where(joint, 0.85, np.clip(1.0 - edge * 3.0, 0.0, 1.0) * 0.22)

    # Warm weathered light-grey pavers matching user_ref04 & user_ref03 (#948E86 average)
    luma = (
        148.0
        + 9.5 * per
        - 8.0 * accent
        + 4.5 * big
        + 3.5 * mid
        + 3.8 * fine
        + 4.0 * micro
        + 2.8 * white
        - 13.0 * stain
    )
    luma = luma * (0.78 + 0.22 * (edge ** 0.62))
    luma = luma * (1.0 - scuff * 0.65)
    luma = np.where(joint, 74.0 + 7.0 * micro + 4.5 * white, luma)

    rgb = np.stack([
        luma * 1.012 + 2.6 * warm + 3.2 * accent,
        luma * 0.996 + 0.8 * warm + 0.4 * accent,
        luma * 0.968 - 2.0 * warm - 2.8 * accent,
    ], -1)
    rgb = rgb * (1.0 - moss[..., None] * 0.45) + np.array([82.0, 94.0, 62.0], np.float32) * (moss[..., None] * 0.45)

    height = 0.62 + 0.035 * mid + 0.045 * fine + 0.042 * micro + 0.020 * white
    height = np.where(joint, 0.08 + 0.025 * micro, 0.08 + (height - 0.08) * (edge ** 0.58))
    ao = np.where(joint, 0.42, 0.84 + 0.16 * edge) * (1.0 - 0.10 * scuff)
    rough = np.clip(0.84 + 0.045 * micro - 0.10 * stain + 0.10 * joint, 0.62, 0.96)
    _save(out_dir, "pavers", rgb, height, ao, rough, strength=3.6)


# ---------------------------------------------------------------------------------------------
# 5. Blue-Grey Bolted Steel Entry Toe-Plates with Worn White Warning Dashes (user_ref03/04!)
# ---------------------------------------------------------------------------------------------

def toeplate_steel(out_dir: str) -> None:
    """2K bolted slate-blue-grey weathered steel ramp entry toe-plate (#3E454D) with subtle wheel
    scratches, scuffed bare-steel front lip & countersunk fastener row (clean steel, no white blocks).
    UV layout: U = width / 2.0, V = 0 (paver edge) .. 1 (ramp seam)."""
    S = SIZE
    rng = np.random.default_rng(717)
    band = _noise(rng, S)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    v = 1.0 - yy / S  # v=0 at bottom/paver entry edge, v=1 at upper ramp transition seam

    mid, fine, micro = band(56.0), band(14.0), band(2.2)
    scratch = band(12.0, sx=0.08, sy=1.0)  # vertical roll-in wheel scratches across toe-plate
    white_n = rng.standard_normal((S, S)).astype(np.float32)

    # Slate blue-grey weathered steel plate (#3E454D = RGB 62, 69, 77)
    base = np.array([64.0, 72.0, 81.0], np.float32)
    shade = 1.0 + 0.055 * mid + 0.040 * fine + 0.038 * scratch + 0.022 * micro + 0.012 * white_n
    rgb = base[None, None, :] * shade[..., None]

    # Bright scuffed steel along leading ground lip (v < 0.16) where pegs/tires scrape
    lip_wear = np.clip(1.0 - v / 0.16, 0.0, 1.0) * np.clip(0.55 + 0.45 * fine, 0.0, 1.0)
    rgb = rgb * (1.0 - lip_wear[..., None] * 0.45) + np.array([154.0, 160.0, 168.0], np.float32) * (lip_wear[..., None] * 0.45)

    # Subtle dusty patina & roll-in tire sheen near upper ramp seam
    dust = np.clip((band(80.0) - 0.32) * 0.45, 0.0, 0.36) * np.clip((v - 0.35) * 1.6, 0.0, 1.0)
    rgb = rgb * (1.0 - dust[..., None]) + np.array([112.0, 108.0, 102.0], np.float32) * dust[..., None]

    # Row of countersunk fastener bolts along upper ramp attachment (v = 0.86)
    bolts = np.zeros((S, S), np.float32)
    for bi in range(8):
        bx = (bi + 0.5) / 8.0 * S
        by = (1.0 - 0.86) * S
        r = np.sqrt((xx - bx) ** 2 + (yy - by) ** 2)
        bolts = np.maximum(bolts, np.clip(1.0 - r / 11.0, 0.0, 1.0))
    rgb = rgb * (1.0 - 0.55 * bolts[..., None]) + np.array([138.0, 144.0, 150.0], np.float32) * (0.55 * bolts[..., None])

    height = 0.52 + 0.025 * fine + 0.025 * scratch + 0.02 * micro + 0.22 * bolts
    edge_bevel = np.clip(np.minimum(v, 1.0 - v) / 0.04, 0.0, 1.0)
    height = 0.22 + (height - 0.22) * edge_bevel
    ao = np.clip(0.84 + 0.16 * edge_bevel - 0.18 * bolts, 0.45, 1.0)
    metallic = np.clip(0.76 + 0.16 * lip_wear - 0.22 * dust, 0.45, 0.94)
    rough = np.clip(0.46 + 0.06 * micro - 0.14 * lip_wear + 0.16 * dust, 0.24, 0.78)
    _save(out_dir, "toeplate_steel", rgb, height, ao, rough, strength=2.6, metallic=metallic)


# ---------------------------------------------------------------------------------------------
# 6. Deep Magenta-Pink (#A6245A) Square-Tube Rail with Silver Metallic Grind Wear (user_ref03/04!)
# ---------------------------------------------------------------------------------------------

def magenta_rail(out_dir: str) -> None:
    """2K deep magenta-pink (#A6245A) powder-coated square-tube steel rail texture with realistic
    raw-steel metallic silver grind wear along the top surface & upper corners!
    UV convention on square-tube rail bar:
      V in [0.00, 0.34] = TOP grinding face + upper beveled corners (heavy brushed silver grind wear!)
      V in [0.34, 1.00] = Vertical magenta sides, underside, posts & bolted square base plates."""
    S = 1024
    rng = np.random.default_rng(718)
    band = _noise(rng, S)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    # Note: image row 0 is top of PNG (UV v = 1.0 in Unity); bottom of PNG is UV v = 0.0!
    v = 1.0 - yy / S

    mid = band(42.0)
    fine = band(10.0)
    micro = band(2.0)
    # Longitudinal peg-grind streaks running HORIZONTALLY along U (length of the rail!)
    grind_streaks = band(18.0, sx=1.0, sy=0.05)
    fine_scratches = band(6.0, sx=1.0, sy=0.04)

    # Iconic Ochtersum deep magenta-pink (#A6245A = RGB 166, 36, 90)
    mag = np.array([166.0, 36.0, 90.0], np.float32)
    mag_shade = 1.0 + 0.055 * mid + 0.030 * fine + 0.020 * micro
    paint_rgb = mag[None, None, :] * mag_shade[..., None]

    # Subtle weathering/scuffs on vertical sides & posts
    side_scuff = np.clip((band(24.0) + 0.5 * fine_scratches - 1.35) * 0.9, 0.0, 0.55)

    # Top face grind wear band: v in [0.02, 0.32] (center of top face at v=0.17, corners at 0.04 & 0.30)
    top_band = np.clip(1.0 - np.abs(v - 0.17) / 0.155, 0.0, 1.0)
    # Organic chipped paint boundary along the top edges so it looks authentically ground by BMX pegs
    wear_noise = 0.32 * mid + 0.28 * grind_streaks + 0.20 * fine
    bare_metal = np.clip((top_band * 1.45 + wear_noise * 0.42 - 0.32) * 2.1, 0.0, 1.0)
    bare_metal = np.maximum(bare_metal, side_scuff * 0.45)

    # Brushed bright raw steel beneath worn magenta powder coat
    steel_luma = 188.0 + 18.0 * grind_streaks + 12.0 * fine_scratches + 8.0 * micro
    steel_rgb = np.stack([steel_luma * 0.99, steel_luma * 1.00, steel_luma * 1.02], -1)

    # Slight dark primer/rust edge halo right at the paint-chip transition
    chip_edge = np.clip(bare_metal * (1.0 - bare_metal) * 4.0, 0.0, 1.0)
    rgb = paint_rgb * (1.0 - bare_metal[..., None]) + steel_rgb * bare_metal[..., None]
    rgb *= (1.0 - 0.22 * chip_edge)[..., None]

    height = 0.56 + 0.015 * fine - 0.06 * bare_metal + 0.045 * grind_streaks * bare_metal + 0.025 * fine_scratches * bare_metal
    ao = np.clip(0.95 - 0.14 * chip_edge - 0.06 * side_scuff, 0.65, 1.0)
    # Painted powder coat: semi-gloss (rough 0.38, metal 0.22); ground raw steel: shiny brushed metal (rough 0.24, metal 0.92)
    metallic = np.clip(0.22 * (1.0 - bare_metal) + 0.92 * bare_metal, 0.15, 0.95)
    rough = np.clip(0.40 * (1.0 - bare_metal) + 0.25 * bare_metal + 0.05 * micro - 0.04 * grind_streaks * bare_metal, 0.18, 0.65)
    _save(out_dir, "magenta_rail", rgb, height, ao, rough, strength=2.2, metallic=metallic)


# ---------------------------------------------------------------------------------------------
# 7. Red-Brick Perimeter Retaining Wall (user_ref04 left!)
# ---------------------------------------------------------------------------------------------

def red_brick(out_dir: str) -> None:
    """2K weathered German dark red clinker brick masonry wall (#6E3A30, user_ref04 left!)
    with recessed sandy-grey mortar joints, per-brick kiln color variation & subtle moss."""
    S = SIZE
    rng = np.random.default_rng(719)
    band = _noise(rng, S)
    # German NF brick (24 x 7.1 cm): 8 bricks wide x 24 courses tall per ~2.0 x 2.0 m tile
    cell, joint, edge, _, _ = _grid(S, 8, 24, True, joint_px=9.0, chamfer_px=7.5)
    n = 192
    per_v = rng.normal(0.0, 1.0, n)[cell]
    per_h = rng.normal(0.0, 1.0, n)[cell]
    dark_clinker = (rng.random(n) < 0.16).astype(np.float32)[cell]

    big, mid, fine, micro = band(180.0), band(42.0), band(10.0), band(2.0)
    white = rng.standard_normal((S, S)).astype(np.float32)
    streaks = np.clip(band(26.0, sx=1.0, sy=0.09) - 0.2, 0.0, 2.0)

    # Rich dark weathered red clinker brick (#6E3A30 -> RGB 110, 58, 48)
    r_ch = 112.0 + 16.0 * per_v + 9.0 * per_h - 24.0 * dark_clinker + 5.0 * mid + 4.5 * fine + 3.0 * white
    g_ch = 58.0 + 9.0 * per_v + 4.0 * per_h - 14.0 * dark_clinker + 3.0 * mid + 3.0 * fine + 2.0 * white
    b_ch = 48.0 + 7.0 * per_v - 3.0 * per_h - 10.0 * dark_clinker + 2.5 * mid + 2.5 * fine + 1.8 * white
    brick_rgb = np.stack([r_ch, g_ch, b_ch], -1) * (1.0 + 0.06 * big - 0.08 * streaks)[..., None]
    brick_rgb *= (0.80 + 0.20 * (edge ** 0.65))[..., None]

    # Weathered light-grey lime mortar joints
    mortar_luma = 148.0 + 8.0 * mid + 6.0 * micro + 4.0 * white - 10.0 * streaks
    mortar_rgb = np.stack([mortar_luma * 1.01, mortar_luma * 0.99, mortar_luma * 0.94], -1)
    rgb = np.where(joint[..., None], mortar_rgb, brick_rgb)

    height = 0.66 + 0.04 * mid + 0.045 * fine + 0.035 * micro + 0.02 * white
    height = np.where(joint, 0.14 + 0.03 * micro, 0.14 + (height - 0.14) * (edge ** 0.55))
    ao = np.where(joint, 0.44, 0.85 + 0.15 * edge)
    rough = np.clip(0.84 + 0.05 * micro + 0.08 * joint, 0.72, 0.96)
    _save(out_dir, "red_brick", rgb, height, ao, rough, strength=4.0)


# ---------------------------------------------------------------------------------------------
# 8. Precast Concrete Coping / Spine / Curbs & Galvanized Steel & Alpha-Cutout Wire-Mesh Fence
# ---------------------------------------------------------------------------------------------

def concrete_weathered(out_dir: str) -> None:
    """2K weathered German precast concrete for brick-wall coping slabs, spine, curbs & plinths."""
    S = SIZE
    rng = np.random.default_rng(720)
    band = _noise(rng, S)
    big, mid, fine, micro = band(200.0), band(48.0), band(11.0), band(2.0)
    streaks = np.clip(band(28.0, sx=1.0, sy=0.09), -1.0, 2.0)
    white = rng.standard_normal((S, S)).astype(np.float32)

    luma = 176.0 + 7.0 * big + 5.0 * mid + 4.2 * fine + 4.5 * micro + 3.0 * white - 7.0 * np.clip(streaks, 0, 2)
    rgb = np.stack([luma * 1.008, luma * 0.996, luma * 0.968], -1)
    height = 0.55 + 0.04 * mid + 0.045 * fine + 0.04 * micro + 0.02 * white
    ao = np.clip(0.92 - 0.06 * np.clip(streaks, 0, 2) + 0.03 * fine, 0.68, 1.0)
    rough = np.clip(0.84 + 0.05 * micro + 0.04 * fine, 0.72, 0.96)
    _save(out_dir, "concrete_weathered", rgb, height, ao, rough, strength=2.6)


def galvanized_steel(out_dir: str) -> None:
    """2K hot-dip galvanized zinc-spangled steel for coping pipes, hubba L-angles, masts & fence posts."""
    S = SIZE
    rng = np.random.default_rng(721)
    band = _noise(rng, S)
    big, mid, fine, micro = band(120.0), band(28.0), band(8.0), band(2.0)
    brush = band(12.0, sx=0.06, sy=1.0)
    # Zinc crystal spangle facets
    spangle = np.sign(band(18.0)) * 0.5 + np.sign(band(11.0)) * 0.5

    luma = 178.0 + 12.0 * spangle + 9.0 * big + 8.0 * brush + 6.0 * fine + 4.0 * micro
    rgb = np.stack([luma * 0.975, luma * 0.995, luma * 1.020], -1)
    height = 0.52 + 0.035 * brush + 0.025 * spangle + 0.025 * micro
    ao = np.clip(0.92 + 0.05 * spangle, 0.78, 1.0)
    rough = np.clip(0.38 + 0.07 * spangle + 0.05 * mid - 0.05 * brush, 0.22, 0.62)
    metallic = np.full((S, S), 0.88, np.float32)
    _save(out_dir, "galvanized_steel", rgb, height, ao, rough, strength=1.8, metallic=metallic)


def wire_mesh_fence(out_dir: str) -> None:
    """1K RGBA alpha-cutout galvanized welded/chain-link wire-mesh fence (user_ref02/03 & ball-stop net).
    Uses JFA RGB dilation so distant mipmaps remain crisp silvery steel wire without black haloing."""
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    # Classic German Maschendrahtzaun diamond wire mesh (~8.3 cm aperture -> 12 diamonds/m, fine crisp 2.6 px wire so it NEVER turns opaque at distance!)
    period = S / 12.0
    u_d = (xx + yy) % period
    v_d = (xx - yy) % period
    du = np.minimum(u_d, period - u_d)
    dv = np.minimum(v_d, period - v_d)
    d = np.minimum(du, dv)

    wire_r = 2.6
    alpha = np.clip(1.0 - (d - wire_r * 0.55) / (wire_r * 0.55), 0.0, 1.0)
    # Cylindrical wire shading profile
    cyl = np.sqrt(np.clip(1.0 - (np.minimum(d, wire_r) / wire_r) ** 2, 0.0, 1.0))

    rng = np.random.default_rng(722)
    var = rng.normal(0.0, 8.0, (S, S)).astype(np.float32)
    luma = 152.0 + 48.0 * cyl + var
    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0] = np.clip(luma * 0.96, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(luma * 0.99, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(luma * 1.03, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    rgba = _jfa_dilate_rgba(rgba, alpha_thresh=40)
    Image.fromarray(rgba, "RGBA").save(os.path.join(out_dir, "wire_mesh_fence_albedo.png"))

    height = 0.15 + 0.75 * cyl * alpha
    ao = np.clip(0.65 + 0.35 * cyl, 0.5, 1.0)
    rough = np.full((S, S), 0.42, np.float32)
    metal = np.full((S, S), 0.85, np.float32)
    height_to_normal(np.clip(height, 0, 1).astype(np.float32), strength=3.0).save(os.path.join(out_dir, "wire_mesh_fence_normal.png"))
    pack_hdrp_mask_map(metal, ao, np.full_like(height, 0.5), rough).save(os.path.join(out_dir, "wire_mesh_fence_hdrp_maskmap.png"))


# ---------------------------------------------------------------------------------------------
# 9. Lush Summer German Park Lawn (user_ref04)
# ---------------------------------------------------------------------------------------------

def grass_summer(out_dir: str) -> None:
    """2K vibrant, natural German summer park meadow lawn matched to user_ref04 (zero tiling grid!)."""
    S = SIZE
    rng = np.random.default_rng(723)
    band = _noise(rng, S)
    big, mid, fine, micro = band(240.0), band(58.0), band(13.0), band(2.2)
    blades = band(3.2, sx=1.0, sy=0.35) + band(3.2, sx=0.35, sy=1.0)
    white = rng.standard_normal((S, S)).astype(np.float32)
    dry = np.clip((band(75.0) + 0.4 * fine - 0.85) * 0.55, 0.0, 0.42)
    clover = np.clip((band(42.0) - 0.95) * 0.55, 0.0, 0.35)

    # Natural sunlit German park grass (~RGB 72, 114, 48) — rich natural summer green, NOT neon!
    base = np.array([72.0, 114.0, 48.0], np.float32)
    shade = 1.0 + 0.10 * big + 0.065 * mid + 0.055 * fine + 0.045 * blades + 0.03 * micro + 0.015 * white
    rgb = base[None, None, :] * shade[..., None]
    # Warm dry grass stalks & fresh sunlit clover patches
    rgb = rgb * (1.0 - dry[..., None]) + np.array([124.0, 118.0, 68.0], np.float32) * dry[..., None]
    rgb = rgb * (1.0 - clover[..., None]) + np.array([90.0, 134.0, 56.0], np.float32) * clover[..., None]

    height = 0.52 + 0.06 * mid + 0.08 * fine + 0.08 * blades + 0.04 * micro
    ao = np.clip(0.80 + 0.12 * blades + 0.06 * fine, 0.45, 1.0)
    rough = np.clip(0.89 + 0.04 * micro + 0.03 * dry, 0.80, 0.97)
    _save(out_dir, "grass_summer", rgb, height, ao, rough, strength=3.4)


# ---------------------------------------------------------------------------------------------
# 10. Authentic 1970s Hildesheim-Ochtersum Apartment High-Rise Facade (replaces zebra boxes!)
# ---------------------------------------------------------------------------------------------

def ochtersum_highrise_facade(out_dir: str) -> None:
    """2K realistic 1970s West-German residential high-rise facade (2 stories x 4 apartment bays):
    Warm weathered off-white precast concrete spandrels, recessed dark windows with mullions,
    balcony recesses & horizontal balcony railings."""
    S = SIZE
    rng = np.random.default_rng(724)
    band = _noise(rng, S)
    big, mid, fine, micro = band(160.0), band(38.0), band(10.0), band(2.2)

    # Warm weathered light-beige/off-white concrete facade base
    base = np.array([196.0, 192.0, 184.0], np.float32)
    rgb = base[None, None, :] * (1.0 + 0.04 * big + 0.025 * mid + 0.015 * fine + 0.01 * micro)[..., None]
    height = np.full((S, S), 0.72, np.float32) + 0.02 * fine
    ao = np.full((S, S), 0.94, np.float32)
    rough = np.full((S, S), 0.82, np.float32)
    metal = np.zeros((S, S), np.float32)

    # 2 stories per tile vertically, 4 apartment bays horizontally
    story_h = S // 2
    bay_w = S // 4
    for fl in range(2):
        y0 = fl * story_h
        y1 = (fl + 1) * story_h
        # Horizontal floor slab expansion joint seam
        rgb[y0:y0 + 8, :] *= 0.62
        height[y0:y0 + 8, :] = 0.25
        ao[y0:y0 + 8, :] = 0.50

        # Subtle darker concrete spandrel band under windows
        sp_y0 = y0 + int(story_h * 0.68)
        rgb[sp_y0:y1, :] *= 0.92

        for b in range(4):
            x0 = b * bay_w
            x1 = (b + 1) * bay_w
            # Vertical concrete pier seam
            rgb[y0:y1, x0:x0 + 6] *= 0.72
            height[y0:y1, x0:x0 + 6] = 0.40

            is_balcony = (b % 2 == 1)
            wx0, wx1 = x0 + 36, x1 - 36
            wy0 = y0 + int(story_h * 0.14)
            wy1 = y0 + int(story_h * (0.72 if is_balcony else 0.58))

            # Recessed dark window / loggia interior
            if is_balcony:
                # Deep shaded loggia recess
                rgb[wy0:wy1, wx0:wx1] = np.array([76.0, 78.0, 80.0], np.float32)
                # Inner balcony door/window glass
                gx0, gx1 = wx0 + 30, wx1 - 30
                gy0, gy1 = wy0 + 18, wy1 - 12
                tint = rng.uniform(0.85, 1.15)
                rgb[gy0:gy1, gx0:gx1] = np.array([44.0 * tint, 58.0 * tint, 72.0 * tint], np.float32)
                rough[gy0:gy1, gx0:gx1] = 0.12
                metal[gy0:gy1, gx0:gx1] = 0.15
                height[wy0:wy1, wx0:wx1] = 0.18
                ao[wy0:wy1, wx0:wx1] = 0.42

                # Balcony parapet slab & galvanized top railing across lower half of loggia
                by0 = y0 + int(story_h * 0.46)
                rgb[by0:wy1, wx0:wx1] = np.array([154.0, 150.0, 142.0], np.float32) * (1.0 + 0.03 * fine[by0:wy1, wx0:wx1, None])
                height[by0:wy1, wx0:wx1] = 0.76
                ao[by0:wy1, wx0:wx1] = 0.88
                rough[by0:wy1, wx0:wx1] = 0.80
                # Dark aluminum top handrail bar
                rgb[by0 - 16:by0 - 4, wx0:wx1] = np.array([92.0, 96.0, 100.0], np.float32)
                metal[by0 - 16:by0 - 4, wx0:wx1] = 0.75
                rough[by0 - 16:by0 - 4, wx0:wx1] = 0.35
            else:
                # Recessed residential window with white uPVC frame + 2-pane mullion + aluminum sill
                rgb[wy0:wy1, wx0:wx1] = np.array([224.0, 224.0, 220.0], np.float32)
                height[wy0:wy1, wx0:wx1] = 0.52
                # Inner glass panes
                pad = 16
                mid_x = (wx0 + wx1) // 2
                for px0, px1 in ((wx0 + pad, mid_x - 8), (mid_x + 8, wx1 - pad)):
                    tint = rng.uniform(0.82, 1.18)
                    sky_grad = np.linspace(1.22, 0.75, (wy1 - pad) - (wy0 + pad), dtype=np.float32)[:, None, None]
                    glass_col = np.array([48.0 * tint, 64.0 * tint, 82.0 * tint], np.float32)[None, None, :] * sky_grad
                    rgb[wy0 + pad:wy1 - pad, px0:px1] = glass_col
                    height[wy0 + pad:wy1 - pad, px0:px1] = 0.28
                    ao[wy0 + pad:wy1 - pad, px0:px1] = 0.65
                    rough[wy0 + pad:wy1 - pad, px0:px1] = 0.10
                    metal[wy0 + pad:wy1 - pad, px0:px1] = 0.12
                # Window sill
                rgb[wy1:wy1 + 14, wx0 - 8:wx1 + 8] = np.array([142.0, 144.0, 146.0], np.float32)
                height[wy1:wy1 + 14, wx0 - 8:wx1 + 8] = 0.84
                metal[wy1:wy1 + 14, wx0 - 8:wx1 + 8] = 0.55
                rough[wy1:wy1 + 14, wx0 - 8:wx1 + 8] = 0.42

    _save(out_dir, "ochtersum_highrise", rgb, height, ao, rough, strength=3.0, metallic=metal)


# ---------------------------------------------------------------------------------------------
# 11. Crisp German Summer Skybox with Blue Zenith & Sunlit Fluffy Cumulus Clouds (user_ref04!)
# ---------------------------------------------------------------------------------------------

def summer_skybox(out_dir: str) -> None:
    """2048 x 1024 equirectangular crisp German summer daylight sky matched 1:1 to user_ref04:
    Vibrant clear cobalt-azure zenith blue, airy bright horizon, sculpted fluffy white cumulus clouds
    with subtle cool-blue-grey shaded undersides, and warm high summer sun."""
    W, H = 2048, 1024
    rng = np.random.default_rng(788)
    fy = np.fft.fftfreq(H)[:, None]
    fx = np.fft.fftfreq(W)[None, :]

    def cnoise(sx: float, sy: float) -> np.ndarray:
        f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
        n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((H, W))) * np.exp(-(f ** 2))))
        return ((n - n.mean()) / (n.std() + 1e-9)).astype(np.float32)

    yy = np.linspace(1.0, -1.0, H, dtype=np.float32)[:, None]  # +1 zenith, 0 horizon, -1 nadir
    elev = np.clip(yy, 0.0, 1.0)

    # Crisp German summer sky gradient matched directly to user_ref04!
    sky_zenith = np.array([46.0, 118.0, 206.0], np.float32)    # rich summer cobalt-azure blue
    sky_mid = np.array([98.0, 166.0, 228.0], np.float32)       # clear bright sky blue
    sky_horizon = np.array([196.0, 222.0, 240.0], np.float32)  # crisp airy horizon (NO grey soup!)

    t_mid = np.clip((1.0 - elev) ** 0.85, 0.0, 1.0)
    t_hor = np.clip((1.0 - elev) ** 4.2, 0.0, 1.0)
    base_sky = sky_zenith * (1.0 - t_mid[..., None]) + sky_mid * t_mid[..., None]
    base_sky = base_sky * (1.0 - t_hor[..., None]) + sky_horizon * t_hor[..., None]

    # Volumetric grand billowy German summer cumulus cloud banks (bold puffy towers + open vibrant blue sky like user_ref04!)
    c_macro = cnoise(360.0, 220.0)
    c_billow = cnoise(140.0, 88.0)
    c_puff = cnoise(48.0, 30.0)
    c_wisp = cnoise(16.0, 10.0)

    cloud_field = 0.46 * c_macro + 0.32 * c_billow + 0.15 * c_puff + 0.07 * c_wisp
    elev_mask = np.clip((elev - 0.02) / 0.12, 0.0, 1.0) * (1.0 - 0.28 * (elev ** 2.0))
    cloud_alpha = np.clip((cloud_field - 0.02) * 1.35, 0.0, 1.0) ** 1.12 * elev_mask

    # Sculpted sunlit cumulus tops & soft cool-blue-grey shaded undersides
    cloud_lit = np.clip(0.56 + 0.30 * elev + 0.28 * c_billow + 0.20 * c_puff - 0.24 * np.roll(c_billow, -24, axis=0), 0.0, 1.0)
    c_top = np.array([252.0, 253.0, 255.0], np.float32)
    c_base = np.array([168.0, 182.0, 202.0], np.float32)
    cloud_col = c_base * (1.0 - cloud_lit[..., None]) + c_top * cloud_lit[..., None]

    upper = base_sky * (1.0 - cloud_alpha[..., None]) + cloud_col * cloud_alpha[..., None]

    # Crisp summer sun disk & warm atmospheric halo (high afternoon sun from South-West)
    xx = np.linspace(0.0, 2.0 * math.pi, W, dtype=np.float32)[None, :]
    theta = np.linspace(0.0, math.pi, H, dtype=np.float32)[:, None]
    sx = np.sin(theta) * np.cos(xx)
    sy = np.cos(theta)
    sz = np.sin(theta) * np.sin(xx)
    sun_dir = np.array([-0.46, 0.72, -0.52], np.float32)
    sun_dir /= np.linalg.norm(sun_dir)
    sdot = np.clip(sx * sun_dir[0] + sy * sun_dir[1] + sz * sun_dir[2], 0.0, 1.0)
    sun_glow = (sdot ** 18.0) * 32.0 + (sdot ** 260.0) * 85.0
    upper = upper + np.stack([sun_glow * 1.06, sun_glow * 0.98, sun_glow * 0.84], -1)

    # Lower hemisphere (below horizon): lush summer foliage & warm earth ground bounce
    g_t = np.clip(-yy, 0.0, 1.0)
    lower = np.array([138.0, 156.0, 126.0], np.float32) * (1.0 - g_t[..., None]) + np.array([62.0, 78.0, 48.0], np.float32) * g_t[..., None]
    blend = np.clip((yy + 0.03) / 0.06, 0.0, 1.0)[..., None]
    rgb = lower * (1.0 - blend) + upper * blend

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "ochtersum_summer_skybox.png"))


def generate_all(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    wood(out_dir)
    wood_dark(out_dir)
    wood_grey(out_dir)
    wood_white(out_dir)
    wood_slats(out_dir)
    pavers(out_dir)
    toeplate_steel(out_dir)
    magenta_rail(out_dir)
    red_brick(out_dir)
    concrete_weathered(out_dir)
    galvanized_steel(out_dir)
    wire_mesh_fence(out_dir)
    grass_summer(out_dir)
    ochtersum_highrise_facade(out_dir)
    summer_skybox(out_dir)


if __name__ == "__main__":
    generate_all(os.path.join(HERE, "output", "textures"))
    print("Ochtersum AAA 2K photo-matched PBR textures + summer skybox written.")
