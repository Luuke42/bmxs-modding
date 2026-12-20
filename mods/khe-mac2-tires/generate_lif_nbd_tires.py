"""Blender 5.3 AAA Generator for LIF NBD (ex-KHE MAC2+) 20x2.30" BMX Park/Street Tire Pack.

Rebuilds the legacy KHE MAC2+ tires cleanly on the official MashBox SDK MG_Tire pipeline
under the brand/model name LIF NBD (<= 1,400 verts, 3-channel UVs, strict SDK texture budgets):
  - BMX_Tire_LIF_NBD_Black  (Blackwall + crisp white/copper-orange LIF // NBD hotpatch)
  - BMX_Tire_LIF_NBD_Tan    (Tanwall   + crisp charcoal/copper-orange LIF // NBD hotpatch)

UV Layout:
  - map1 (UV0):    U in [0..24] circumferential tiling (48 chevrons w/ N_PITCH=2), V in [0..1]
  - Sticker (UV1): 2 opposing sidewall hotpatches per flank (12 & 6 o'clock), upright L->R on BOTH sides
  - Inside (UV2):  V in [0.05..0.20] strictly OUTSIDE InsideTireMask.png alpha band [0.316..0.706]
                   so OneMinus(A) = 1.0 and _SidewallColor renders cleanly on Tanwall!

Textures (SDK limits: BM 256, SidewallMask 256, NM 512, MM 512, Sticker 512 RGBA, empty 4x4 RGBA).
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\khe-mac2-tires")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)


def u2b(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


def load_font(size: int, style: str = "bold") -> ImageFont.FreeTypeFont:
    table = {
        "bold": [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\bahnschrift.ttf"],
        "condensed": [r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\bahnschrift.ttf"],
        "sub": [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
    }
    for p in table.get(style, table["bold"]):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def clean_stale_lif_outputs() -> None:
    for p in FBX_DIR.glob("BMX_Tire_LIF_NBD*.fbx"):
        p.unlink()
    for p in TEX_DIR.glob("lif_nbd_*.png"):
        p.unlink()
    for p in ICON_DIR.glob("BMX_Tire_LIF_NBD*.png"):
        p.unlink()


# ---------------------------------------------------------------------------
# PBR Texture Helpers (MG_Tire HDRP)
# ---------------------------------------------------------------------------
def height_to_normal_rgb(h: np.ndarray, strength: float = 8.5) -> np.ndarray:
    """Periodic wrap-safe OpenGL +Y tangent normal map matching HDRP."""
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def pack_tire_mask(ao: np.ndarray, height: np.ndarray, smoothness: np.ndarray) -> np.ndarray:
    """Exact MG_Tire MaskMap: R=0 (Metallic), G=AO, B=Height (0=smooth dent-free), A=Smoothness."""
    r = np.zeros_like(ao, dtype=np.float32)
    rgba = np.stack([r, np.clip(ao, 0.0, 1.0), np.clip(height, 0.0, 1.0), np.clip(smoothness, 0.0, 1.0)], axis=-1)
    return np.clip(rgba * 255.0, 0, 255).astype(np.uint8)


def jfa_dilate_rgb(rgba_u8: np.ndarray, alpha_thresh: int = 24) -> np.ndarray:
    """Jump Flood RGB dilation across transparent pixels so sticker mipmaps never get muddy halos."""
    h, w, _ = rgba_u8.shape
    mask = rgba_u8[..., 3] >= alpha_thresh
    if not np.any(mask) or np.all(mask):
        return rgba_u8
    yy, xx = np.mgrid[0:h, 0:w].astype(np.int32)
    seed_y = np.where(mask, yy, -1)
    seed_x = np.where(mask, xx, -1)
    step = 1
    while step < max(h, w):
        step <<= 1
    step >>= 1
    offsets = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
    while step >= 1:
        best_y = seed_y.copy()
        best_x = seed_x.copy()
        valid = best_y >= 0
        best_d = np.where(valid, (yy - best_y) ** 2 + (xx - best_x) ** 2, 1 << 30).astype(np.int32)
        for ox, oy in offsets:
            ny = np.clip(yy + oy * step, 0, h - 1)
            nx = np.clip(xx + ox * step, 0, w - 1)
            cy = seed_y[ny, nx]
            cx = seed_x[ny, nx]
            cd = (yy - cy) ** 2 + (xx - cx) ** 2
            better = (cy >= 0) & (cd < best_d)
            best_d = np.where(better, cd, best_d)
            best_y = np.where(better, cy, best_y)
            best_x = np.where(better, cx, best_x)
        seed_y, seed_x = best_y, best_x
        step >>= 1
    out = rgba_u8.copy()
    sy = np.clip(seed_y, 0, h - 1)
    sx = np.clip(seed_x, 0, w - 1)
    fill = rgba_u8[sy, sx, :3]
    out[..., :3] = np.where(mask[..., None], rgba_u8[..., :3], np.where((seed_y >= 0)[..., None], fill, rgba_u8[..., :3]))
    return out


def build_lif_nbd_textures(size: int = 1024) -> None:
    """Signature MAC2+ fast-rolling park/street tread + deep matte black rubber + LIF // NBD hotpatches."""
    S = size
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
    # Row 0 = V=1.0 (right bead), row S-1 = V=0.0 (left bead)
    v_top = 1.0 - yy
    dv = np.abs(v_top - 0.5)  # 0 at crown, 0.5 at beads

    rng = np.random.default_rng(20261220)
    micro_grain = rng.normal(0.0, 0.015, (S, S)).astype(np.float32)

    # Tread bands matching MAC2+ silhouette (smooth center spine + chevron diamond mid + knurled shoulder)
    tread_mask = np.clip((0.275 - dv) / 0.014, 0.0, 1.0)
    mid_band = np.clip((dv - 0.044) / 0.016, 0.0, 1.0) * np.clip((0.196 - dv) / 0.016, 0.0, 1.0)
    shoulder_band = np.clip((dv - 0.192) / 0.014, 0.0, 1.0) * np.clip((0.270 - dv) / 0.012, 0.0, 1.0)

    # Periodic integer wrapping: u * 2.0 paired with UV0 U=[0..24] -> 48 crisp MAC2+ chevrons around 20" wheel!
    chevron_phase = (xx * 2.0 + dv * 7.5) % 1.0
    chevron_groove = np.clip(1.0 - np.abs(chevron_phase - 0.5) * 9.0, 0.0, 1.0)
    cross_phase = (xx * 2.0 - dv * 7.5) % 1.0
    cross_groove = np.clip(1.0 - np.abs(cross_phase - 0.5) * 10.5, 0.0, 1.0)

    # Micro-knurling on shoulders for crisp park/ramp grip
    knurl_u = np.sin(2.0 * math.pi * xx * 16.0)
    knurl_v = np.sin(2.0 * math.pi * v_top * 140.0)
    micro_knurl = (knurl_u * knurl_v) * 0.5 + 0.5

    # Subtle center spine micro-sipes
    center_wave = np.sin(2.0 * math.pi * (xx * 4.0 + dv * 14.0))

    # Circumferential transition grooves defining MAC2+ center/mid/shoulder zones
    ring_grooves = np.zeros((S, S), dtype=np.float32)
    for g_dv in (0.046, 0.195, 0.268):
        ring_grooves = np.maximum(ring_grooves, np.exp(-((dv - g_dv) / 0.0045) ** 2))

    # Sidewall high-TPI casing diagonal weave + rim-fit bead ridge
    sw_mask_f = np.clip((dv - 0.278) / 0.018, 0.0, 1.0)
    casing_ribs = 0.024 * np.sin(2.0 * math.pi * (xx * 20.0 + v_top * 50.0))
    rim_ridge = np.exp(-((dv - 0.44) / 0.005) ** 2)

    height = (
        0.58
        + 0.14 * tread_mask
        - 0.26 * mid_band * np.maximum(chevron_groove, 0.68 * cross_groove)
        - 0.04 * (1.0 - mid_band) * tread_mask * np.clip(center_wave, 0.0, 1.0) * (dv > 0.012)
        + 0.06 * shoulder_band * (micro_knurl - 0.5)
        - 0.14 * shoulder_band * chevron_groove
        - 0.18 * ring_grooves
        + sw_mask_f * casing_ribs
        + 0.06 * rim_ridge
        + micro_grain
    )
    height = np.clip(height, 0.0, 1.0)

    # Deep matte vulcanized black tread BM [11..29] (mean ~18 -> true jet-black rubber in BMX Streets garage!)
    groove_dark = np.clip(
        mid_band * np.maximum(chevron_groove, 0.68 * cross_groove) * 0.7 + shoulder_band * chevron_groove * 0.5 + ring_grooves * 0.85,
        0.0,
        1.0,
    )
    lum = (21.0 + (height - 0.58) * 14.0 - groove_dark * 8.0 + micro_grain * 70.0) / 255.0
    lum = np.clip(lum, 11.0 / 255.0, 29.0 / 255.0)
    bm_rgb = np.stack([lum * 0.98, lum * 0.99, lum * 1.03], axis=-1)
    bm_u8 = np.clip(bm_rgb * 255.0, 0, 255).astype(np.uint8)
    print(f"[LifNbd] BM lum stats: min={bm_u8.min()} p50={int(np.median(bm_u8))} max={bm_u8.max()} mean={bm_u8.mean():.1f}")

    # Save 1K Blender preview copies + SDK-capped textures (BM 256, SW 256, NM 512, MM 512, Sticker 512)
    Image.fromarray(bm_u8, mode="RGB").save(OUT_DIR / "lif_nbd_bm_1k.png")
    Image.fromarray(bm_u8, mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_bm.png")

    nm_1k = height_to_normal_rgb(height, strength=8.5)
    Image.fromarray(nm_1k, mode="RGB").save(OUT_DIR / "lif_nbd_nm_1k.png")
    Image.fromarray(nm_1k, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_nm.png")

    ao = np.clip(0.96 - groove_dark * 0.30 - sw_mask_f * 0.04 + micro_grain * 0.20, 0.64, 0.97)
    sm = np.clip(0.26 - tread_mask * 0.03 - groove_dark * 0.09 - sw_mask_f * 0.05 + micro_grain * 0.35, 0.15, 0.28)
    ht_zero = np.zeros((S, S), dtype=np.float32)  # zero tessellation -> dent-free!
    mm_1k = pack_tire_mask(ao, ht_zero, sm)
    Image.fromarray(mm_1k, mode="RGBA").save(OUT_DIR / "lif_nbd_mm_1k.png")
    Image.fromarray(mm_1k, mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_mm.png")

    sw_u8 = np.clip(sw_mask_f * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(sw_u8, mode="L").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "lif_nbd_sidewall_mask.png")
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(TEX_DIR / "lif_nbd_empty_rgba.png")

    # Render crisp 512x512 RGBA sidewall hotpatches for Blackwall & Tanwall (ZERO clipping, JFA dilated!)
    for variant, text_rgb, sub_rgb in (
        ("black", (240, 242, 245, 255), (176, 180, 188, 245)),
        ("tan",   (28,  29,  32,  255), (48,  38,  30,  240)),
    ):
        draw_sticker(variant, text_rgb, sub_rgb)


def draw_sticker(variant: str, text_rgb: Tuple[int, int, int, int], sub_rgb: Tuple[int, int, int, int]) -> None:
    """Crisp LIF // NBD sidewall hotpatch rendered at 1024x1024 then JFA-dilated & saved as 512x512 RGBA."""
    W = H = 1024
    orange = (222, 108, 38, 255)  # #DE6C26 copper-orange signature accent
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(img)

    # Top & bottom crisp copper-orange pinstripes framed strictly inside [88..936] (512: [44..468])
    x_pad_l, x_pad_r = 92, W - 92
    od.rectangle([x_pad_l, 224, x_pad_r, 244], fill=orange)
    od.rectangle([x_pad_l, 780, x_pad_r, 800], fill=orange)

    # Upper main mark: LIF  //  NBD  (auto-scaled to fit comfortably inside [110..914]!)
    font_size = 228
    font_main = load_font(font_size, style="condensed")
    gap = 28
    bar_w, slant, bar_h = 30, 56, 184

    def measure(fm):
        w1 = od.textlength("LIF", font=fm)
        w2 = od.textlength("NBD", font=fm)
        slashes_w = 2 * bar_w + int(bar_w * 0.9) + slant
        return w1, w2, slashes_w, w1 + gap + slashes_w + gap + w2

    w1, w2, slashes_w, total_w = measure(font_main)
    while total_w > (W - 220) and font_size > 120:
        font_size -= 6
        font_main = load_font(font_size, style="condensed")
        w1, w2, slashes_w, total_w = measure(font_main)

    cx = (W - total_w) * 0.5
    y_main = 328
    od.text((cx, y_main), "LIF", font=font_main, fill=text_rgb)

    sx = cx + w1 + gap
    yt = y_main + 24
    yb = yt + bar_h
    for k in range(2):
        bx = sx + k * (bar_w + int(bar_w * 0.85))
        od.polygon([(bx + slant, yt), (bx + slant + bar_w, yt), (bx + bar_w, yb), (bx, yb)], fill=orange)

    nx = sx + slashes_w + gap
    od.text((nx, y_main), "NBD", font=font_main, fill=text_rgb)

    # Lower spec line centered cleanly below main mark
    spec_txt = "20 x 2.30  ·  120 PSI  ·  FOLDING"
    f_sub = load_font(56, style="sub")
    sw = od.textlength(spec_txt, font=f_sub)
    od.text(((W - sw) * 0.5, 636), spec_txt, font=f_sub, fill=sub_rgb)

    # Downsample to SDK-cap 512x512 RGBA and JFA dilate transparent RGB so mipmaps stay razor-clean!
    img_512 = img.resize((512, 512), Image.Resampling.LANCZOS)
    arr_512 = jfa_dilate_rgb(np.asarray(img_512, dtype=np.uint8))
    out_tex = TEX_DIR / f"lif_nbd_{variant}_sticker.png"
    Image.fromarray(arr_512, mode="RGBA").save(out_tex)
    Image.fromarray(arr_512, mode="RGBA").save(OUT_DIR / f"lif_nbd_{variant}_sticker_preview.png")


# ---------------------------------------------------------------------------
# Exact BMX Streets 20x2.30" Tire Mesh (<= 1,400 verts < 2,000 SDK cap!)
# ---------------------------------------------------------------------------
def build_tire_mesh(
    outer_r: float = 0.2645,
    bead_r: float = 0.2030,
    half_width_m: float = 0.0305,
    name: str = "BMX_Tire_LIF_NBD",
) -> bpy.types.Object:
    n_circ = 64
    n_prof = 20  # 64 * 21 = 1,344 verts (<< 2,000 cap, zero Moire aliasing!)

    profile: List[Tuple[float, float, float]] = []
    for j in range(n_prof + 1):
        t = j / n_prof
        ang = math.radians(-128.0 + 256.0 * t)
        if abs(t - 0.5) < 0.01:
            r = outer_r
        else:
            r_norm = (math.cos(ang) - math.cos(math.radians(128.0))) / (1.0 - math.cos(math.radians(128.0)))
            r = bead_r + (outer_r - bead_r) * math.pow(max(0.0, r_norm), 0.72)
        x = max(-half_width_m, min(half_width_m, half_width_m * math.sin(ang) * 1.03))
        profile.append((x, r, t))

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("map1")
    uv1 = bm.loops.layers.uv.new("Sticker")
    uv2 = bm.loops.layers.uv.new("Inside")

    verts_grid: List[List[bmesh.types.BMVert]] = []
    for i in range(n_circ):
        theta = (2.0 * math.pi * i) / n_circ
        ct, st = math.cos(theta), math.sin(theta)
        ring = [bm.verts.new(u2b(x, r * ct, r * st)) for (x, r, _v0) in profile]
        verts_grid.append(ring)

    # 2 opposing hotpatches per flank (PATCH_SPAN=12, centered at 12 & 6 o'clock!)
    PATCH_SPAN = 12
    PATCH_STARTS = (58, 26)
    LEFT_J0, LEFT_J1 = 1, 4
    RIGHT_J0, RIGHT_J1 = n_prof - 4, n_prof - 1  # 16, 19

    def patch_u_range(i_idx: int) -> Tuple[float, float] | None:
        for ps in PATCH_STARTS:
            off = (i_idx - ps) % n_circ
            if 0 <= off < PATCH_SPAN:
                return (off / PATCH_SPAN, (off + 1) / PATCH_SPAN)
        return None

    for i in range(n_circ):
        inext = (i + 1) % n_circ
        u0_a = (24.0 * i) / n_circ
        u0_b = (24.0 * (i + 1)) / n_circ
        pu = patch_u_range(i)

        for j in range(n_prof):
            v0_a = profile[j][2]
            v0_b = profile[j + 1][2]
            f = bm.faces.new((
                verts_grid[i][j],
                verts_grid[inext][j],
                verts_grid[inext][j + 1],
                verts_grid[i][j + 1],
            ))
            f.smooth = True

            # UV0 (map1)
            f.loops[0][uv0].uv = (u0_a, v0_a)
            f.loops[1][uv0].uv = (u0_b, v0_a)
            f.loops[2][uv0].uv = (u0_b, v0_b)
            f.loops[3][uv0].uv = (u0_a, v0_b)

            # UV2 (Inside) strictly OUTSIDE InsideTireMask.png alpha band [0.316..0.706]
            # so OneMinus(A) = 1.0 and _SidewallColor renders cleanly on Tanwall!
            f.loops[0][uv2].uv = (u0_a, 0.05 + 0.15 * v0_a)
            f.loops[1][uv2].uv = (u0_b, 0.05 + 0.15 * v0_a)
            f.loops[2][uv2].uv = (u0_b, 0.05 + 0.15 * v0_b)
            f.loops[3][uv2].uv = (u0_a, 0.05 + 0.15 * v0_b)

            # UV1 (Sticker) — upright LEFT-TO-RIGHT on BOTH left and right flanks!
            if pu is not None and RIGHT_J0 <= j < RIGHT_J1:
                ua, ub = 1.0 - pu[0], 1.0 - pu[1]
                tv_a = 0.92 - ((j - RIGHT_J0) / (RIGHT_J1 - RIGHT_J0)) * 0.84
                tv_b = 0.92 - ((j + 1 - RIGHT_J0) / (RIGHT_J1 - RIGHT_J0)) * 0.84
                f.loops[0][uv1].uv = (ua, tv_a)
                f.loops[1][uv1].uv = (ub, tv_a)
                f.loops[2][uv1].uv = (ub, tv_b)
                f.loops[3][uv1].uv = (ua, tv_b)
            elif pu is not None and LEFT_J0 <= j < LEFT_J1:
                ua, ub = pu[0], pu[1]
                tv_a = 0.08 + ((j - LEFT_J0) / (LEFT_J1 - LEFT_J0)) * 0.84
                tv_b = 0.08 + ((j + 1 - LEFT_J0) / (LEFT_J1 - LEFT_J0)) * 0.84
                f.loops[0][uv1].uv = (ua, tv_a)
                f.loops[1][uv1].uv = (ub, tv_a)
                f.loops[2][uv1].uv = (ub, tv_b)
                f.loops[3][uv1].uv = (ua, tv_b)
            else:
                for lp in f.loops:
                    lp[uv1].uv = (0.01, 0.01)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj


# ---------------------------------------------------------------------------
# Preview Rim, Materials & Studio Renders
# ---------------------------------------------------------------------------
def build_preview_rim() -> bpy.types.Object:
    bm = bmesh.new()
    n_c = 48
    prof = [(-0.016, 0.206), (-0.016, 0.193), (0.016, 0.193), (0.016, 0.206)]
    rings = []
    for i in range(n_c):
        a = 2.0 * math.pi * i / n_c
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new(u2b(x, r * ca, r * sa)) for (x, r) in prof])
    for i in range(n_c):
        inext = (i + 1) % n_c
        for j in range(4):
            jn = (j + 1) % 4
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jn], rings[i][jn]))
            f.smooth = True
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.022, radius2=0.022, depth=0.10, matrix=Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    for k in range(28):
        a = 2.0 * math.pi * k / 28
        side = -1.0 if (k % 2 == 0) else 1.0
        p0 = u2b(side * 0.032, 0.020 * math.cos(a + side * 0.25), 0.020 * math.sin(a + side * 0.25))
        p1 = u2b(0.0, 0.193 * math.cos(a), 0.193 * math.sin(a))
        d = p1 - p0
        rot = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        rot.translation = (p0 + p1) * 0.5
        bmesh.ops.create_cone(bm, cap_ends=False, segments=6, radius1=0.0012, radius2=0.0012, depth=d.length, matrix=rot)
    mesh = bpy.data.meshes.new("_PreviewRim")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("_PreviewRim", mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("_RimBlack")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.042, 0.048, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.30
    obj.data.materials.append(mat)
    return obj


def make_tire_preview_mat(name: str, sidewall_rgb: Tuple[float, float, float], st_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.38

    uv0 = nt.nodes.new("ShaderNodeUVMap"); uv0.uv_map = "map1"
    uv1 = nt.nodes.new("ShaderNodeUVMap"); uv1.uv_map = "Sticker"

    ib = bpy.data.images.load(str(OUT_DIR / "lif_nbd_bm_1k.png"), check_existing=True); ib.colorspace_settings.name = 'sRGB'
    tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = ib
    nt.links.new(uv0.outputs["UV"], tb.inputs["Vector"])

    isw = bpy.data.images.load(str(TEX_DIR / "lif_nbd_sidewall_mask.png"), check_existing=True); isw.colorspace_settings.name = 'Non-Color'
    tsw = nt.nodes.new("ShaderNodeTexImage"); tsw.image = isw
    nt.links.new(uv0.outputs["UV"], tsw.inputs["Vector"])

    mix_sw = nt.nodes.new("ShaderNodeMix"); mix_sw.data_type = 'RGBA'
    mix_sw.inputs["B"].default_value = (sidewall_rgb[0], sidewall_rgb[1], sidewall_rgb[2], 1.0)
    nt.links.new(tsw.outputs["Color"], mix_sw.inputs["Factor"])
    nt.links.new(tb.outputs["Color"], mix_sw.inputs["A"])

    ist = bpy.data.images.load(str(st_path), check_existing=True); ist.colorspace_settings.name = 'sRGB'
    tst = nt.nodes.new("ShaderNodeTexImage"); tst.image = ist; tst.extension = 'CLIP'
    nt.links.new(uv1.outputs["UV"], tst.inputs["Vector"])

    mix_st = nt.nodes.new("ShaderNodeMix"); mix_st.data_type = 'RGBA'
    nt.links.new(tst.outputs["Alpha"], mix_st.inputs["Factor"])
    nt.links.new(mix_sw.outputs["Result"], mix_st.inputs["A"])
    nt.links.new(tst.outputs["Color"], mix_st.inputs["B"])
    nt.links.new(mix_st.outputs["Result"], bsdf.inputs["Base Color"])

    inm = bpy.data.images.load(str(OUT_DIR / "lif_nbd_nm_1k.png"), check_existing=True); inm.colorspace_settings.name = 'Non-Color'
    tnm = nt.nodes.new("ShaderNodeTexImage"); tnm.image = inm
    nt.links.new(uv0.outputs["UV"], tnm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.45
    nt.links.new(tnm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    imm = bpy.data.images.load(str(OUT_DIR / "lif_nbd_mm_1k.png"), check_existing=True); imm.colorspace_settings.name = 'Non-Color'
    tmm = nt.nodes.new("ShaderNodeTexImage"); tmm.image = imm
    nt.links.new(uv0.outputs["UV"], tmm.inputs["Vector"])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(tmm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


def setup_studio(transparent: bool = False):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    world = bpy.data.worlds.new("TireWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.12, 0.13, 0.15, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    add_area("Key", (0.75, -0.55, 0.65), (0.0, 0.0, 0.05), 55.0, 1.0, (1.0, 0.97, 0.93))
    add_area("Fill", (-0.80, 0.45, 0.45), (0.0, 0.0, 0.05), 32.0, 1.2, (0.85, 0.90, 1.0))
    add_area("Rim", (0.0, 0.70, 0.75), (0.0, 0.0, 0.10), 42.0, 1.0, (1.0, 0.98, 0.96))


def render_cam(name, loc, target, lens, w, h, out_path):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens; cd.clip_start = 0.01; cd.clip_end = 10.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene = bpy.context.scene
    scene.camera = co
    scene.render.resolution_x = w; scene.render.resolution_y = h
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


def main():
    print("[LifNbd] === 1. Cleaning stale LIF NBD files & generating MG_Tire texture suite ===")
    clean_stale_lif_outputs()
    build_lif_nbd_textures(1024)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    tire = build_tire_mesh()

    vs = [v.co for v in tire.data.vertices]
    xs, ys, zs = [-v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
    print(f"[LifNbd] EXPORT verts={len(vs)} faces={len(tire.data.polygons)} | Unity X[{min(xs):.4f},{max(xs):.4f}] Y[{min(ys):.4f},{max(ys):.4f}] Z[{min(zs):.4f},{max(zs):.4f}] | UVs={[u.name for u in tire.data.uv_layers]}")

    bpy.ops.object.select_all(action='DESELECT')
    tire.select_set(True)
    bpy.context.view_layer.objects.active = tire
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_DIR / "BMX_Tire_LIF_NBD.fbx"),
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        bake_space_transform=True,
        axis_forward='Z',
        axis_up='Y',
        object_types={'MESH'},
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
    )

    mat_black = make_tire_preview_mat("LIF_NBD_Black", (0.015, 0.016, 0.018), TEX_DIR / "lif_nbd_black_sticker.png")
    mat_tan = make_tire_preview_mat("LIF_NBD_Tan", (0.460, 0.300, 0.160), TEX_DIR / "lif_nbd_tan_sticker.png")

    prev_black = tire.copy(); prev_black.data = tire.data.copy(); prev_black.name = "PrevBlack"
    prev_black.data.materials.append(mat_black)
    bpy.context.collection.objects.link(prev_black)

    prev_tan = tire.copy(); prev_tan.data = tire.data.copy(); prev_tan.name = "PrevTan"
    prev_tan.data.materials.append(mat_tan)
    bpy.context.collection.objects.link(prev_tan)

    tire.hide_render = True
    rim = build_preview_rim()

    setup_studio(transparent=True)
    # 256x256 Shop Icons
    rim.hide_render = True
    prev_tan.hide_render = True
    render_cam("IconBlack", (-0.68, 0.34, 0.24), (0.0, 0.0, 0.0), 46.0, 256, 256, ICON_DIR / "BMX_Tire_LIF_NBD_Black_Icon.png")
    prev_black.hide_render = True
    prev_tan.hide_render = False
    render_cam("IconTan", (-0.68, 0.34, 0.24), (0.0, 0.0, 0.0), 46.0, 256, 256, ICON_DIR / "BMX_Tire_LIF_NBD_Tan_Icon.png")

    # 4-panel verify sheet
    bpy.context.scene.render.film_transparent = False
    rim.hide_render = False
    panels = [
        ("TANWALL SIDE + LIF // NBD LOGO",   False, (-0.88, 0.00, 0.00), (0.0, 0.00, 0.00), 38.0),
        ("TANWALL 3/4 + TREAD",              False, (-0.36, 0.28, 0.38), (0.0, 0.10, 0.18), 46.0),
        ("BLACKWALL SIDE + LIF // NBD LOGO", True,  (-0.88, 0.00, 0.00), (0.0, 0.00, 0.00), 38.0),
        ("BLACKWALL TREAD CLOSEUP",          True,  (0.00, 0.32, 0.42),  (0.0, 0.16, 0.18), 54.0),
    ]
    sheet = Image.new("RGB", (1600, 1200), (22, 24, 28))
    ds = ImageDraw.Draw(sheet)
    fl = load_font(22, style="bold")
    for i, (lbl, is_black, loc, tgt, lens) in enumerate(panels):
        prev_black.hide_render = not is_black
        prev_tan.hide_render = is_black
        tp = OUT_DIR / f"_tmp_lif_{i}.png"
        render_cam(f"V_{i}", loc, tgt, lens, 800, 600, tp)
        x0, y0 = (i % 2) * 800, (i // 2) * 600
        sheet.paste(Image.open(tp), (x0, y0))
        ds.text((x0 + 18, y0 + 14), lbl, fill=(242, 244, 248), font=fl)
        tp.unlink(missing_ok=True)
    sheet.save(OUT_DIR / "lif_nbd_tires_verify.png")

    # 1920x1080 dual-tire mod.io cover
    prev_black.hide_render = False
    prev_tan.hide_render = False
    prev_black.location = Vector((-0.24, -0.05, 0.0))
    prev_tan.location = Vector((0.24, 0.05, 0.0))
    rim_s = rim.copy(); rim_s.data = rim.data.copy()
    bpy.context.collection.objects.link(rim_s)
    rim.location = prev_black.location
    rim_s.location = prev_tan.location
    cov_p = OUT_DIR / "LifNbdTiresPack_cover_1920x1080.png"
    render_cam("CoverCam", (-0.82, 0.90, 0.68), (0.0, 0.0, 0.12), 40.0, 1920, 1080, cov_p)
    cov = Image.open(cov_p).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 126], fill=(222, 108, 38))
    dc.text((70, 44), "LIF NBD TIRE PACK", fill=(242, 244, 247), font=load_font(42, style="bold"))
    dc.text((72, 96), "20x2.30\" PARK & STREET   ·   BLACKWALL & TANWALL   ·   MG_TIRE PBR", fill=(192, 198, 210), font=load_font(20, style="bold"))
    cov.save(cov_p)

    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "lif_nbd_tires_master.blend"))
    print("[LifNbd] === DONE ===")


if __name__ == "__main__":
    main()
