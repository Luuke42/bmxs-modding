#!/usr/bin/env python3
"""
AAA / Film-Reference Generator for the 'LuukeCharacter' BMX Streets Pack (9 Items).
Matched 1:1 to the owner's 4 real reference photos (user_ref01..user_ref04):
  1. Human_Bust_Luuke_Face_Unique.fbx    (3D likeness morph of Matt_Bust.fbx, untouched 60-vert neck seam,
                                          2x UV0 expansion to full [0..1]^2, exact SDK rig/weights preserved!)
  2. Human_Body_Luuke_Athletic_Unique    (SM_Body_01.fbx PBR maps exact-matched at neck seam)
  3. Human_Hat_Luuke_Hair_Tan.fbx        (Separate Human_Hat: sculpted sandy-blonde side-swept hair, <=9k verts)
  4. Human_Hat_TSG_Evolution_White.fbx   (Separate Human_Hat: true 3D boolean stadium vents, EPS liner,
                                          wearer's-right TSG outlined logo, flush BVH-fitted crimson straps!)
  5. Human_Hat_TSG_Evolution_Black.fbx   (Separate Human_Hat: stealth matte-black TSG Evolution variant)
  6. Human_Eyewear_Luuke_Glasses_Black.fbx (Sleek 46x25.6mm thin dark gunmetal rectangular-panto optical frames)
  7. Human_Shirt_Luuke_VNeck_White.fbx   (Tailored Culling_Shirt.fbx: open deep V-neck, athletic hip length,
                                          BVH >=6mm clearance over SM_Body_01 — zero back-shoulder clipping!)
  8. Human_Pants_Luuke_Jeans_Grey.fbx    (ASCII-patched Human_Pants_Punch_WC.fbx: 3D raised black leather belt +
                                          silver buckle + belt loops, slimmed ash-grey denim, exact SDK rig!)
  9. Human_Shoes_Luuke_LowTop_Black      (Dak_Shoes.fbx: clean matte-black suede, crisp white midsole + heel stripe)

Does NOT touch ChadCharacter or any other protected pack!

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python tools/generate_luuke_aaa_pack.py
"""

import json
import math
import os
import re
import time

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SDK_HUMAN = r"C:\Users\roese\Documents\Modding\MashBoxMapsProject\Library\PackageCache\com.mg.mashbox.sdk@b563ae72dc\Runtime\Characters\Human"
UV_DIR = os.path.join(ROOT, "mods", "shared-character-uvs")
MOD_DIR = os.path.join(ROOT, "mods", "luuke-character")
FBX_DIR = os.path.join(MOD_DIR, "fbx")
TEX_DIR = os.path.join(MOD_DIR, "textures")
OUT_DIR = os.path.join(MOD_DIR, "output")

for d in (FBX_DIR, TEX_DIR, OUT_DIR):
    os.makedirs(d, exist_ok=True)

# Verified from SDK Matt_Bust.fbx mixamorig:Head world position:
# Unity (0.0, 1.53628, -0.0443) -> Blender Z-up (-Y forward): (0.0, +0.0443, 1.53628)
HEAD_BONE_BLENDER = Vector((0.0, 0.0443, 1.53628))

# Unified Luuke fair Central-European skin & natural ash-blonde/light-brown hair palette (user_ref01..04)
LUUKE_SKIN_RGB = (0.805, 0.635, 0.520)
LUUKE_SKIN_WARM = (0.830, 0.565, 0.465)
LUUKE_BLUSH_RGB = (0.815, 0.510, 0.435)
LUUKE_LIP_RGB = (0.650, 0.395, 0.365)
LUUKE_BROW_RGB = (0.335, 0.255, 0.175)
LUUKE_HAIR_BASE = (0.385, 0.300, 0.205)
LUUKE_HAIR_LIGHT = (0.555, 0.450, 0.315)
LUUKE_HAIR_ROOT = (0.215, 0.160, 0.105)

META = json.load(open(os.path.join(UV_DIR, "metadata.json"), encoding="utf-8-sig"))["meshes"]


# =============================================================================
# 1. NUMPY / IMAGE / NOISE UTILITIES
# =============================================================================
def clamp01(x):
    return np.clip(x, 0.0, 1.0).astype(np.float32)


def smoothstep(e0, e1, x):
    d = e1 - e0
    if np.isscalar(d):
        if abs(d) < 1e-7:
            return np.where(x >= e0, 1.0, 0.0).astype(np.float32)
        t = np.clip((x - e0) / d, 0.0, 1.0)
    else:
        safe_d = np.where(np.abs(d) < 1e-7, 1.0, d)
        t = np.where(np.abs(d) < 1e-7, np.where(x >= e0, 1.0, 0.0), np.clip((x - e0) / safe_d, 0.0, 1.0))
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)


def sstep_f(e0, e1, x):
    d = e1 - e0
    if abs(d) < 1e-7:
        return 1.0 if x >= e0 else 0.0
    t = max(0.0, min(1.0, (x - e0) / d))
    return t * t * (3.0 - 2.0 * t)


def noise_3d_hash(xyz: np.ndarray, freq: float, seed: int = 0) -> np.ndarray:
    p = xyz * freq + (seed * 17.13)
    i = np.floor(p).astype(np.int32)
    f = p - np.floor(p)
    f = f * f * (3.0 - 2.0 * f)

    def h(ix, iy, iz):
        v = (ix * 374761393 + iy * 668265263 + iz * 2147483647) & 0x7FFFFFFF
        v = ((v ^ (v >> 13)) * 1274126177) & 0x7FFFFFFF
        return ((v ^ (v >> 16)).astype(np.float32)) / 2147483647.0

    fx, fy, fz = f[..., 0], f[..., 1], f[..., 2]
    ix, iy, iz = i[..., 0], i[..., 1], i[..., 2]
    c000 = h(ix, iy, iz); c100 = h(ix + 1, iy, iz)
    c010 = h(ix, iy + 1, iz); c110 = h(ix + 1, iy + 1, iz)
    c001 = h(ix, iy, iz + 1); c101 = h(ix + 1, iy, iz + 1)
    c011 = h(ix, iy + 1, iz + 1); c111 = h(ix + 1, iy + 1, iz + 1)
    x00 = c000 * (1 - fx) + c100 * fx; x10 = c010 * (1 - fx) + c110 * fx
    x01 = c001 * (1 - fx) + c101 * fx; x11 = c011 * (1 - fx) + c111 * fx
    y0 = x00 * (1 - fy) + x10 * fy; y1 = x01 * (1 - fy) + x11 * fy
    return y0 * (1 - fz) + y1 * fz


def fbm_3d(xyz: np.ndarray, base_freq: float, octaves: int = 3, seed: int = 0) -> np.ndarray:
    acc = np.zeros(xyz.shape[:-1], dtype=np.float32)
    amp = 1.0
    freq = base_freq
    norm = 0.0
    for k in range(octaves):
        acc += noise_3d_hash(xyz, freq, seed + k * 53) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.02
    return acc / norm


def periodic_fbm(res: int, freqs, weights, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    ws = 0.0
    yy = np.arange(res, dtype=np.float32)
    xx = np.arange(res, dtype=np.float32)
    for (fx, fy), wt in zip(freqs, weights):
        g = rng.random((fy, fx), dtype=np.float32)
        gy, gx = (yy / res) * fy, (xx / res) * fx
        y0, x0 = np.floor(gy).astype(np.int32) % fy, np.floor(gx).astype(np.int32) % fx
        y1, x1 = (y0 + 1) % fy, (x0 + 1) % fx
        ty, tx = gy - np.floor(gy), gx - np.floor(gx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        tx = tx * tx * (3.0 - 2.0 * tx)
        v00, v10 = g[np.ix_(y0, x0)], g[np.ix_(y0, x1)]
        v01, v11 = g[np.ix_(y1, x0)], g[np.ix_(y1, x1)]
        acc += (
            (v00 * (1 - tx[None, :]) + v10 * tx[None, :]) * (1 - ty[:, None])
            + (v01 * (1 - tx[None, :]) + v11 * tx[None, :]) * ty[:, None]
        ) * wt
        ws += wt
    return acc / max(ws, 1e-6)


def jfa_dilate_rgb(rgb_u8: np.ndarray, mask_bool: np.ndarray) -> np.ndarray:
    h, w, _ = rgb_u8.shape
    if not np.any(mask_bool) or np.all(mask_bool):
        return rgb_u8
    yy, xx = np.mgrid[0:h, 0:w].astype(np.int32)
    seed_y = np.where(mask_bool, yy, -1)
    seed_x = np.where(mask_bool, xx, -1)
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
            cd = (yy - cy) ** 2 + (xx - cx) ** 2
            better = (cy >= 0) & (cd < best_d)
            best_d = np.where(better, cd, best_d)
            best_y = np.where(better, cy, best_y)
            best_x = np.where(better, cx, best_x)
        seed_y, seed_x = best_y, best_x
        step >>= 1
    sy, sx = np.clip(seed_y, 0, h - 1), np.clip(seed_x, 0, w - 1)
    return np.where(mask_bool[..., None], rgb_u8, rgb_u8[sy, sx])


def height_to_normal_u8(h: np.ndarray, strength: float = 3.5) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, -gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return (clamp01(rgb) * 255.0 + 0.5).astype(np.uint8)


def save_alb(path: str, col_f: np.ndarray, mask_bool: np.ndarray = None, out_size: int = None):
    rgb = (clamp01(col_f) * 255.0 + 0.5).astype(np.uint8)
    if mask_bool is not None:
        rgb = jfa_dilate_rgb(rgb, mask_bool)
    im = Image.fromarray(rgb, "RGB")
    if out_size is not None and im.size != (out_size, out_size):
        im = im.resize((out_size, out_size), Image.Resampling.LANCZOS)
    im.save(path)


def save_nrm(path: str, h_map: np.ndarray, strength: float, out_size: int = None):
    im = Image.fromarray(height_to_normal_u8(h_map, strength), "RGB")
    if out_size is not None and im.size != (out_size, out_size):
        im = im.resize((out_size, out_size), Image.Resampling.LANCZOS)
    im.save(path)


def save_mask(path: str, metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray, out_size: int = None):
    rgba = np.stack([
        (clamp01(metallic) * 255.0 + 0.5).astype(np.uint8),
        (clamp01(ao) * 255.0 + 0.5).astype(np.uint8),
        np.full_like(metallic, 128, dtype=np.uint8),
        (clamp01(smoothness) * 255.0 + 0.5).astype(np.uint8),
    ], axis=-1)
    im = Image.fromarray(rgba, "RGBA")
    if out_size is not None and im.size != (out_size, out_size):
        im = im.resize((out_size, out_size), Image.Resampling.BILINEAR)
    im.save(path)


def load_shared_uv_maps(slug: str, out_res: int = 1024):
    """Returns (xyz_unity [H,W,3], nrm_unity [H,W,3], mask [H,W]) in Unity Y-up +Z-forward coords."""
    m = META[slug]
    bmin = np.array(m["min"], dtype=np.float32)
    bmax = np.array(m["max"], dtype=np.float32)
    pos_im = Image.open(os.path.join(UV_DIR, f"{slug}_pos.png")).convert("RGBA")
    nrm_im = Image.open(os.path.join(UV_DIR, f"{slug}_nrm.png")).convert("RGBA")
    if pos_im.size != (out_res, out_res):
        pos_im = pos_im.resize((out_res, out_res), Image.Resampling.BILINEAR)
        nrm_im = nrm_im.resize((out_res, out_res), Image.Resampling.BILINEAR)
    pos_u8 = np.array(pos_im, dtype=np.float32) / 255.0
    nrm_u8 = np.array(nrm_im, dtype=np.float32) / 255.0
    mask = pos_u8[..., 3] > 0.35
    xyz = bmin + pos_u8[..., :3] * (bmax - bmin)
    nrm = nrm_u8[..., :3] * 2.0 - 1.0
    nrm /= np.sqrt(np.sum(nrm * nrm, axis=-1, keepdims=True)) + 1e-6
    return xyz, nrm, mask


def rasterize_mesh_uv_maps(obj, res: int = 1024):
    """
    Fast vectorized triangle rasterizer on obj's active UV0 directly into:
      xyz_unity [res, res, 3]  (Unity Y-up, +Z forward, +X = -BlenderX)
      nrm_unity [res, res, 3]
      mask      [res, res]     (bool)
    Image row 0 = TOP (V = 1.0), row res-1 = BOTTOM (V = 0.0), matching PIL/PNG & Unity!
    """
    me = obj.data
    me.calc_loop_triangles()
    mw = obj.matrix_world
    rot3 = mw.to_3x3()

    n_v = len(me.vertices)
    # Convert Blender world (x_b, y_b, z_b) -> Unity world (-x_b, z_b, -y_b)
    w_pos = np.empty((n_v, 3), dtype=np.float32)
    w_nrm = np.empty((n_v, 3), dtype=np.float32)
    for i, v in enumerate(me.vertices):
        p = mw @ v.co
        n = (rot3 @ v.normal).normalized()
        w_pos[i] = (-p.x, p.z, -p.y)
        w_nrm[i] = (-n.x, n.z, -n.y)

    uv_layer = me.uv_layers.active
    xyz_buf = np.zeros((res, res, 3), dtype=np.float32)
    nrm_buf = np.zeros((res, res, 3), dtype=np.float32)
    mask_buf = np.zeros((res, res), dtype=bool)

    for tri in me.loop_triangles:
        l0, l1, l2 = tri.loops
        v0, v1, v2 = tri.vertices
        u0, u1, u2 = uv_layer.data[l0].uv, uv_layer.data[l1].uv, uv_layer.data[l2].uv
        x0, y0 = u0.x * (res - 1), (1.0 - u0.y) * (res - 1)
        x1, y1 = u1.x * (res - 1), (1.0 - u1.y) * (res - 1)
        x2, y2 = u2.x * (res - 1), (1.0 - u2.y) * (res - 1)

        min_x = max(0, int(math.floor(min(x0, x1, x2))))
        max_x = min(res - 1, int(math.ceil(max(x0, x1, x2))))
        min_y = max(0, int(math.floor(min(y0, y1, y2))))
        max_y = min(res - 1, int(math.ceil(max(y0, y1, y2))))
        if min_x > max_x or min_y > max_y:
            continue

        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-6:
            continue

        px = np.arange(min_x, max_x + 1, dtype=np.float32)[None, :]
        py = np.arange(min_y, max_y + 1, dtype=np.float32)[:, None]
        w0 = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / denom
        w1 = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / denom
        w2 = 1.0 - w0 - w1
        hit = (w0 >= -0.004) & (w1 >= -0.004) & (w2 >= -0.004)
        if not np.any(hit):
            continue

        ys, xs = np.where(hit)
        ys_g = ys + min_y
        xs_g = xs + min_x
        b0 = w0[ys, xs, None]
        b1 = w1[ys, xs, None]
        b2 = w2[ys, xs, None]
        p_interp = w_pos[v0] * b0 + w_pos[v1] * b1 + w_pos[v2] * b2
        n_interp = w_nrm[v0] * b0 + w_nrm[v1] * b1 + w_nrm[v2] * b2
        n_interp /= np.sqrt(np.sum(n_interp * n_interp, axis=-1, keepdims=True)) + 1e-6
        xyz_buf[ys_g, xs_g] = p_interp
        nrm_buf[ys_g, xs_g] = n_interp
        mask_buf[ys_g, xs_g] = True

    return xyz_buf, nrm_buf, mask_buf


# =============================================================================
# 2. ASCII FBX IN-PLACE GEOMETRY PATCHER (100% PRESERVES SDK RIG/WEIGHTS!)
# =============================================================================
def patch_ascii_fbx(src_fbx: str, dst_fbx: str, local_verts, local_poly_vert_normals, uv_transform_fn=None):
    """
    Replace ONLY Vertices, Normals (and optionally transform UV array) inside an official
    MashBox SDK ASCII FBX while preserving 100% of bone hierarchy, bind poses, deformers,
    line endings, indentation before closing braces, and skin weights bit-for-bit!
    """
    with open(src_fbx, "r", encoding="utf-8", errors="ignore", newline="") as f:
        txt = f.read()

    nl = "\r\n" if "\r\n" in txt else "\n"

    def _fmt_array(vals, per_line=120):
        chunks = []
        svals = [f"{v:.6f}" for v in vals]
        for i in range(0, len(svals), per_line):
            chunks.append(",".join(svals[i : i + per_line]))
        return ("," + nl).join(chunks)

    # Non-greedy group 3 ends on the last numeric char so group 4 preserves original "\r\n\t\t}" verbatim!
    # 1. Patch Vertices
    v_flat = []
    for co in local_verts:
        v_flat.extend((float(co[0]), float(co[1]), float(co[2])))
    m_v = re.search(r"(Vertices:\s*\*(\d+)\s*\{\s*a:\s*)([-\deE.,+\s]*?[-\deE.+])(\s*\})", txt)
    assert m_v is not None, f"Could not find Vertices array in {src_fbx}"
    assert int(m_v.group(2)) == len(v_flat), f"Vertex float count mismatch: {m_v.group(2)} vs {len(v_flat)}"
    txt = txt[: m_v.start(3)] + _fmt_array(v_flat, 120) + txt[m_v.end(3) :]

    # 2. Patch Normals (ByPolygonVertex Direct)
    if local_poly_vert_normals is not None:
        n_flat = []
        for n in local_poly_vert_normals:
            n_flat.extend((float(n[0]), float(n[1]), float(n[2])))
        m_n = re.search(r"(Normals:\s*\*(\d+)\s*\{\s*a:\s*)([-\deE.,+\s]*?[-\deE.+])(\s*\})", txt)
        assert m_n is not None, f"Could not find Normals array in {src_fbx}"
        assert int(m_n.group(2)) == len(n_flat), f"Normal float count mismatch: {m_n.group(2)} vs {len(n_flat)}"
        txt = txt[: m_n.start(3)] + _fmt_array(n_flat, 120) + txt[m_n.end(3) :]

    # 3. Optional UV array remap (e.g., Matt_Bust 2x quadrant -> full [0..1]^2!)
    if uv_transform_fn is not None:
        m_u = re.search(r"(UV:\s*\*(\d+)\s*\{\s*a:\s*)([-\deE.,+\s]*?[-\deE.+])(\s*\})", txt)
        assert m_u is not None, f"Could not find UV array in {src_fbx}"
        raw_uvs = [float(x) for x in m_u.group(3).split(",")]
        new_uvs = []
        for i in range(0, len(raw_uvs), 2):
            nu, nv = uv_transform_fn(raw_uvs[i], raw_uvs[i + 1])
            new_uvs.extend((nu, nv))
        assert len(new_uvs) == int(m_u.group(2))
        txt = txt[: m_u.start(3)] + _fmt_array(new_uvs, 120) + txt[m_u.end(3) :]

    with open(dst_fbx, "w", encoding="utf-8", newline="") as f:
        f.write(txt)
    print(f"  [ascii-fbx] Patched {os.path.basename(dst_fbx)} ({os.path.getsize(dst_fbx):,} bytes, verts={len(local_verts)})")


def compute_smooth_local_poly_normals(obj):
    """Compute crisp area-weighted smooth vertex normals in local space, expanded ByPolygonVertex."""
    me = obj.data
    n_v = len(me.vertices)
    v_acc = [Vector((0.0, 0.0, 0.0)) for _ in range(n_v)]
    for poly in me.polygons:
        vs = list(poly.vertices)
        p0, p1, p2 = me.vertices[vs[0]].co, me.vertices[vs[1]].co, me.vertices[vs[2]].co
        fn = (p1 - p0).cross(p2 - p0)  # area-weighted!
        for vi in vs:
            v_acc[vi] += fn
    v_nrm = [v.normalized() if v.length > 1e-10 else Vector((0.0, 1.0, 0.0)) for v in v_acc]
    pvn = []
    for poly in me.polygons:
        for vi in poly.vertices:
            pvn.append(v_nrm[vi])
    return pvn


# =============================================================================
# 3. PART A: 3D LUUKE BUST LIKENESS MORPH + FULL-UV PBR FACE TEXTURES
# =============================================================================
def build_luuke_bust_and_textures():
    """
    Import official Matt_Bust.fbx, sculpt Luuke's exact craniofacial likeness from user_ref01 & user_ref04,
    keep all 60 neck-seam boundary verts 100.000% UNTOUCHED, expand UV0 2x to full [0..1]^2,
    patch into Human_Bust_Luuke_Face_Unique.fbx, and generate 1024px full-UV AAA PBR face textures!
    Returns the sculpted Blender bust object (kept in a helper .blend / scene for headwear fitting!).
    """
    print("\n=== [1/7] Sculpting Human_Bust_Luuke_Face_Unique.fbx + Full-UV Face PBR ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src_bust = os.path.join(SDK_HUMAN, "Matt_Bust.fbx")
    bpy.ops.wm.fbx_import(filepath=src_bust)
    bust = [o for o in bpy.data.objects if o.type == "MESH"][0]
    me = bust.data
    mw = bust.matrix_world
    mw_inv = mw.inverted()
    uv_layer = me.uv_layers.active

    # 1. Identify pure eyeball vertices (so eyelids glide cleanly OVER them without distorting eyes!)
    eye_uv_verts = set()
    for poly in me.polygons:
        us = [uv_layer.data[li].uv.x for li in poly.loop_indices]
        vs = [uv_layer.data[li].uv.y for li in poly.loop_indices]
        cu, cv = sum(us) / len(us), sum(vs) / len(vs)
        if 0.558 <= cv <= 0.618 and (cu <= 0.052 or cu >= 0.448):
            for vi in poly.vertices:
                eye_uv_verts.add(vi)

    pure_eye_verts = set()
    for vi in eye_uv_verts:
        p = mw @ me.vertices[vi].co
        if 1.618 <= p.z <= 1.655 and p.y <= -0.045 and 0.015 <= abs(p.x) <= 0.056:
            pure_eye_verts.add(vi)
    print(f"  Identified pure eyeball verts: {len(pure_eye_verts)}")

    # Measure eyeball front poles BEFORE morph for exact iris projection
    eye_poles = {}
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        pts = [mw @ me.vertices[i].co for i in pure_eye_verts if sgn * (mw @ me.vertices[i].co).x > 0]
        front_p = min(pts, key=lambda c: c.y)
        ctr = sum(pts, Vector()) / len(pts)
        eye_poles[side] = (front_p, ctr)
        print(f"  Eye {side} (Blender): ctr={tuple(round(v,4) for v in ctr)}, front_pole={tuple(round(v,4) for v in front_p)}")

    # 2. Surgical 3D Anatomical Sculpt matching user_ref01 & user_ref04!
    # Blender world coords: X = left(+)/right(-), -Y = front, +Z = up
    # STRICT NECK PROTECTION: zero delta for z <= 1.472!
    orig_world = [mw @ v.co for v in me.vertices]
    new_world = []

    for i, p0 in enumerate(orig_world):
        p = p0.copy()
        x, y, z = p.x, p.y, p.z
        ax = abs(x)

        # Protect the 60-vertex neck seam ring and collar base completely!
        neck_guard = sstep_f(1.474, 1.508, z)
        if neck_guard <= 1e-6 or i in pure_eye_verts:
            new_world.append(p)
            continue

        # --- (A) Calm relaxed slightly hooded almond eyelids (FIX startled Matt eyes!) ---
        if y < -0.068 and 1.618 <= z <= 1.662 and 0.014 <= ax <= 0.056:
            # Upper eyelid drop: centered over iris (ax~0.0345, z~1.644)
            ex_w = math.exp(-(((ax - 0.0350) / 0.0135) ** 2))
            ey_f = sstep_f(-0.072, -0.088, y)
            # Peak drop at upper lid rim Z=1.643..1.647, tapering out smoothly by brow Z=1.658
            ez_up = math.exp(-(((z - 1.6445) / 0.0068) ** 2)) * sstep_f(1.6372, 1.6405, z)
            w_up = ex_w * ey_f * ez_up
            p.z -= 0.0030 * w_up
            p.y -= 0.0010 * w_up  # slight forward glide clear of eyeball!

            # Subtle lower eyelid lift (natural calm lower lid contour, -0.8mm opening)
            ez_lo = math.exp(-(((z - 1.6328) / 0.0048) ** 2)) * (1.0 - sstep_f(1.6365, 1.6388, z))
            w_lo = ex_w * ey_f * ez_lo
            p.z += 0.0008 * w_lo
            p.y -= 0.0005 * w_lo

        # --- (B) Slender tapered jawline, cheeks & chin (Luuke's oval face vs Matt's broad jaw) ---
        front_w = sstep_f(0.035, -0.025, y)
        # Jaw & lower cheek narrowing (Z in [1.505..1.615])
        jaw_z = sstep_f(1.495, 1.530, z) * (1.0 - sstep_f(1.595, 1.635, z))
        jaw_narrow = 0.095 * jaw_z * front_w * neck_guard
        p.x *= (1.0 - jaw_narrow)

        # Mid-cheek lean athletic sculpting (subtle slimming of lower cheeks)
        cheek_w = math.exp(-(((z - 1.588) / 0.026) ** 2)) * sstep_f(0.028, 0.056, ax) * sstep_f(0.01, -0.055, y)
        p.x *= (1.0 - 0.045 * cheek_w * neck_guard)

        # Chin refinement: slightly narrower tapered oval chin, subtly longer (-2.5mm) & slightly defined forward (-1.8mm)
        chin_w = math.exp(-((ax / 0.034) ** 2 + ((z - 1.522) / 0.022) ** 2)) * sstep_f(-0.035, -0.075, y) * neck_guard
        p.x *= (1.0 - 0.08 * chin_w)
        p.z -= 0.0024 * chin_w
        p.y -= 0.0018 * chin_w

        # --- (C) Straight narrower refined nose (user_ref01 & user_ref04) ---
        if y < -0.082 and 1.590 <= z <= 1.652 and ax < 0.028:
            nose_f = sstep_f(-0.085, -0.104, y)
            # Narrow nasal bridge & dorsum cleanly (matching user_ref04 straight bridge)
            bridge_w = math.exp(-((ax / 0.017) ** 2)) * sstep_f(1.594, 1.606, z) * (1.0 - sstep_f(1.638, 1.652, z)) * nose_f
            p.x *= (1.0 - 0.12 * bridge_w)
            # Narrow alae / nostrils slightly
            ala_w = math.exp(-(((ax - 0.014) / 0.009) ** 2 + ((z - 1.602) / 0.009) ** 2)) * nose_f
            p.x *= (1.0 - 0.10 * ala_w)
            # Straight dorsum & cleanly defined rounded tip projection
            dorsum_w = math.exp(-((ax / 0.0105) ** 2)) * math.exp(-(((z - 1.613) / 0.019) ** 2)) * sstep_f(-0.102, -0.118, y)
            p.y -= 0.0024 * dorsum_w
            tip_w = math.exp(-((ax / 0.011) ** 2 + ((z - 1.606) / 0.010) ** 2)) * sstep_f(-0.112, -0.123, y)
            p.z -= 0.0007 * tip_w

        # --- (D) Calm subtle friendly micro-smile & relaxed closed lips (user_ref04 — fixes sad downturn!) ---
        if y < -0.074 and 1.550 <= z <= 1.592 and ax < 0.038:
            mouth_f = sstep_f(-0.076, -0.094, y)
            # Lift outer mouth corners smoothly (+4.6mm Z, tuck +2.0mm Y back) for Luuke's calm friendly smile (user_ref04)!
            corner_w = math.exp(-(((ax - 0.0215) / 0.0110) ** 2 + ((z - 1.572) / 0.0105) ** 2)) * mouth_f
            p.z += 0.0046 * corner_w
            p.y += 0.0020 * corner_w
            # Gently close slight center lip parting so mouth reads relaxed & calm
            ctr_m = math.exp(-((ax / 0.016) ** 2)) * sstep_f(-0.088, -0.100, y)
            if z > 1.5718 and z < 1.582:
                p.z -= 0.0008 * ctr_m * math.exp(-(((z - 1.5745) / 0.004) ** 2))
            elif z <= 1.5718 and z > 1.560:
                p.z += 0.0008 * ctr_m * math.exp(-(((z - 1.5685) / 0.004) ** 2))
            # Slightly relax Matt's protruding lower lip so it reads calm & natural
            lo_lip_w = math.exp(-((ax / 0.019) ** 2 + ((z - 1.566) / 0.007) ** 2)) * sstep_f(-0.092, -0.102, y)
            p.y += 0.0016 * lo_lip_w

        # --- (E) Masculine subtle brow ridge & neatly tucked ears ---
        brow_w = math.exp(-((ax / 0.048) ** 2 + ((z - 1.657) / 0.009) ** 2)) * sstep_f(-0.075, -0.094, y)
        p.y -= 0.0018 * brow_w

        # Tuck outer ear rims subtly inward (-3.2 mm)
        ear_w = sstep_f(0.076, 0.088, ax) * math.exp(-(((z - 1.625) / 0.036) ** 2)) * math.exp(-(((y + 0.008) / 0.032) ** 2))
        p.x -= math.copysign(0.0032 * ear_w, x)

        new_world.append(p)

    # Apply sculpted world coords back into mesh local coords
    local_verts = []
    for i, wp in enumerate(new_world):
        lp = mw_inv @ wp
        me.vertices[i].co = lp
        local_verts.append(lp)

    # Verify 60 neck boundary verts stayed 100.000% untouched!
    max_neck_delta = max((new_world[i] - orig_world[i]).length for i in range(len(orig_world)) if orig_world[i].z < 1.465)
    print(f"  Neck seam max displacement (Z<1.465): {max_neck_delta*1000:.6f} mm (MUST BE 0.000000)")
    assert max_neck_delta < 1e-7, f"Neck seam moved by {max_neck_delta}!"

    # 3. Expand UV0 2x from [0..0.5, 0.5..1.0] -> FULL [0..1, 0..1] for 4x facial pixel density!
    def expand_bust_uv(u, v):
        return (max(0.0005, min(0.9995, u * 2.0)), max(0.0005, min(0.9995, (v - 0.5) * 2.0)))

    for li in range(len(uv_layer.data)):
        u, v = uv_layer.data[li].uv
        uv_layer.data[li].uv = expand_bust_uv(u, v)

    me.update()
    pvn = compute_smooth_local_poly_normals(bust)

    # 4. Write ASCII-patched Human_Bust_Luuke_Face_Unique.fbx (100% original SDK skeleton/weights!)
    out_bust_fbx = os.path.join(FBX_DIR, "Human_Bust_Luuke_Face_Unique.fbx")
    patch_ascii_fbx(src_bust, out_bust_fbx, local_verts, pvn, uv_transform_fn=expand_bust_uv)

    # 5. Rasterize exact morphed 3D XYZ & normals on FULL [0..1]^2 UV0 at 1024x1024!
    res = 1024
    xyz, nrm, mask = rasterize_mesh_uv_maps(bust, res=res)
    # Unity coords: X = -BlenderX, Y = BlenderZ (up), Z = -BlenderY (front +Z!)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]

    # Exact Unity eye front poles from the eyeball verts:
    eye_l_u = (-eye_poles["L"][0].x, eye_poles["L"][0].z, -eye_poles["L"][0].y)  # x < 0 in Unity (wearer's left)
    eye_r_u = (-eye_poles["R"][0].x, eye_poles["R"][0].z, -eye_poles["R"][0].y)  # x > 0 in Unity (wearer's right)
    # Wait: let's double check! Blender +X -> Unity -X; Blender -X -> Unity +X.
    # Let's compute exact Unity eye centers directly from pure_eye_verts in Unity coords!
    eye_l_pts = [(- (mw @ me.vertices[i].co).x, (mw @ me.vertices[i].co).z, -(mw @ me.vertices[i].co).y) for i in pure_eye_verts if -(mw @ me.vertices[i].co).x > 0]
    eye_r_pts = [(- (mw @ me.vertices[i].co).x, (mw @ me.vertices[i].co).z, -(mw @ me.vertices[i].co).y) for i in pure_eye_verts if -(mw @ me.vertices[i].co).x < 0]
    # Use sphere center (x, y) so gaze looks straight ahead horizontally, NOT downward at front-most lower vertex!
    eye_pos_x = (sum(c[0] for c in eye_l_pts) / len(eye_l_pts), sum(c[1] for c in eye_l_pts) / len(eye_l_pts), max(c[2] for c in eye_l_pts))
    eye_neg_x = (sum(c[0] for c in eye_r_pts) / len(eye_r_pts), sum(c[1] for c in eye_r_pts) / len(eye_r_pts), max(c[2] for c in eye_r_pts))
    print(f"  Unity eye centers: +X={tuple(round(v,4) for v in eye_pos_x)}, -X={tuple(round(v,4) for v in eye_neg_x)}")

    # Generate high-res 3D procedural skin & directional hair fields
    mottle = fbm_3d(xyz, 24.0, 3, 202)
    pores = periodic_fbm(res, [(256, 256), (512, 512)], [0.50, 0.50], 225)
    # Directional downward hair strands (compressed in X/Z, elongated along Y -> real individual hairs!)
    strand_down = fbm_3d(np.stack([x * 2.8, y * 0.60, z * 2.8], axis=-1), 185.0, 3, 241)
    strand_fine = fbm_3d(np.stack([x * 3.8, y * 0.85, z * 3.8], axis=-1), 320.0, 2, 267)
    strand_field = 0.55 * strand_down + 0.45 * strand_fine
    # Angled eyebrow hair strokes (flowing outward & slightly upward from glabella)
    brow_u = (np.abs(x) * 1.15 - (y - 1.653) * 0.55)
    brow_v = ((y - 1.653) * 2.8 + np.abs(x) * 0.75)
    brow_fibers = fbm_3d(np.stack([brow_u, brow_v, z * 1.4], axis=-1), 240.0, 2, 233)

    # Base fair skin (exact match to Body at neck seam!)
    base = np.array(LUUKE_SKIN_RGB, dtype=np.float32)[None, None, :]
    col = np.broadcast_to(base, (res, res, 3)).copy()
    # Fade mottle gently near neck seam (y < 1.46) so neck ring matches Body seamlessly!
    neck_blend = smoothstep(1.42, 1.50, y)
    col *= (1.0 + (mottle[..., None] - 0.5) * (0.09 * neck_blend[..., None] + 0.04 * (1.0 - neck_blend[..., None])))

    front = smoothstep(0.05, 0.65, nz)

    # 1. Lifelike facial blood-flow & subtle tonal zones (user_ref01 & user_ref04)
    cheek_bl = (
        np.exp(-(((np.abs(x) - 0.041) / 0.025) ** 2 + ((y - 1.610) / 0.022) ** 2)) * front
    )
    nose_bl = np.exp(-((x / 0.015) ** 2 + ((y - 1.608) / 0.017) ** 2)) * smoothstep(0.088, 0.122, z)
    ear_bl = smoothstep(0.064, 0.078, np.abs(x)) * smoothstep(1.585, 1.640, y) * (1.0 - smoothstep(1.655, 1.682, y))
    forehead_warm = np.exp(-((x / 0.048) ** 2 + ((y - 1.682) / 0.026) ** 2)) * front * 0.16
    blush = clamp01(0.38 * cheek_bl + 0.44 * nose_bl + 0.34 * ear_bl)
    blush_c = np.array(LUUKE_BLUSH_RGB, dtype=np.float32)[None, None, :]
    col = col * (1.0 - blush[..., None] * 0.32) + blush_c * (blush[..., None] * 0.32)
    col *= (1.0 + forehead_warm[..., None] * np.array([0.04, 0.02, -0.01], dtype=np.float32)[None, None, :])

    # Subtle natural under-eye shadow, eyelid crease & nasolabial shading
    under_eye = np.exp(-(((np.abs(x) - 0.034) / 0.017) ** 2 + ((y - 1.625) / 0.0085) ** 2)) * front
    col *= (1.0 - under_eye[..., None] * 0.10)
    lid_crease = np.exp(-(((np.abs(x) - 0.035) / 0.014) ** 2 + ((y - 1.6448) / 0.0022) ** 2)) * front * smoothstep(0.070, 0.090, z)
    col *= (1.0 - lid_crease[..., None] * 0.22)
    # Nostril crevice darkening
    nostril = (
        np.exp(-(((np.abs(x) - 0.0088) / 0.0046) ** 2 + ((y - 1.598) / 0.0045) ** 2))
        * smoothstep(0.088, 0.108, z)
        * smoothstep(-0.85, -0.05, ny)
    )
    col *= (1.0 - nostril[..., None] * 0.50)
    # Tiny natural left-collarbone freckle (seen directly in user_ref01!)
    freckle = np.exp(-(((x + 0.055) / 0.0026) ** 2 + ((y - 1.448) / 0.0026) ** 2)) * front
    col = col * (1.0 - freckle[..., None] * 0.48) + np.array([0.36, 0.24, 0.17], dtype=np.float32)[None, None, :] * (freckle[..., None] * 0.48)

    # 2. Natural calm lips (medium-thin upper lip, soft rose lower lip, subtle friendly closed smile line)
    mouth_dx = x / 0.0205
    # Gentle upward smile curve matching the sculpted calm micro-smile!
    smile_dy = 0.0029 * np.clip((np.abs(x) / 0.020) ** 2, 0.0, 1.35)
    mouth_cy = 1.5718 + smile_dy
    lip_u = np.exp(-(((y - (mouth_cy + 0.0038)) / 0.0040) ** 2)) * (1.0 - 0.18 * np.exp(-((x / 0.004) ** 2)))  # subtle Cupid's bow!
    lip_l = np.exp(-(((y - (mouth_cy - 0.0048)) / 0.0054) ** 2))
    lip_env = np.exp(-(mouth_dx ** 2) * 1.55) * front * smoothstep(0.075, 0.096, z)
    lip_mask = clamp01(np.maximum(lip_u * 0.85, lip_l) * lip_env)
    lip_line = np.exp(-(((y - mouth_cy) / 0.0015) ** 2)) * np.exp(-((x / 0.0185) ** 2) * 1.85) * front * smoothstep(0.082, 0.099, z)
    lip_c = np.array(LUUKE_LIP_RGB, dtype=np.float32)[None, None, :]
    col = col * (1.0 - lip_mask[..., None] * 0.62) + lip_c * (lip_mask[..., None] * 0.62)
    col *= (1.0 - lip_line[..., None] * 0.24)

    # 3. Natural sandy/light-brown eyebrows (calm straight-low masculine arch, crisp individual hairs!)
    brow_y_curve = (
        1.6535
        + 0.0024 * np.sin(np.clip((np.abs(x) - 0.011) / 0.045, 0.0, 1.0) * math.pi)
        - 0.0032 * np.clip((np.abs(x) - 0.042) / 0.018, 0.0, 1.0)
    )
    brow_x_m = smoothstep(0.0095, 0.0155, np.abs(x)) * (1.0 - smoothstep(0.050, 0.060, np.abs(x)))
    brow_y_m = np.exp(-(((y - brow_y_curve) / 0.0049) ** 2))
    brow_hair_stroke = smoothstep(0.24, 0.74, brow_fibers)
    brow_m = clamp01(brow_x_m * brow_y_m * front * (0.55 + 0.45 * brow_hair_stroke))
    brow_c = np.array(LUUKE_BROW_RGB, dtype=np.float32)[None, None, :] * (0.80 + 0.36 * brow_fibers[..., None])
    col = col * (1.0 - brow_m[..., None] * 0.90) + brow_c * (brow_m[..., None] * 0.90)

    # Subtle natural dark-taupe upper lash line right along the lowered upper eyelid rim!
    lash_y = 1.6406 - 0.0014 * ((np.abs(x) - 0.035) / 0.014) ** 2
    lash_m = np.exp(-(((np.abs(x) - 0.0345) / 0.0145) ** 2 + ((y - lash_y) / 0.0017) ** 2)) * front * smoothstep(0.070, 0.086, z)
    col *= (1.0 - lash_m[..., None] * 0.62)

    # 4. Close-cropped clean scalp hairline & neat sideburns (pushed neatly back above forehead so zero grey brow band!)
    hair_base_c = np.array(LUUKE_HAIR_BASE, dtype=np.float32)[None, None, :]
    hair_light_c = np.array(LUUKE_HAIR_LIGHT, dtype=np.float32)[None, None, :]
    hair_root_c = np.array(LUUKE_HAIR_ROOT, dtype=np.float32)[None, None, :]
    hair_strand_col = hair_root_c * (1.0 - strand_field[..., None]) + hair_light_c * strand_field[..., None]

    # Natural forehead hairline curve pushed neatly back onto crown (so helmetless fringe & TSG brow both stay clean!)
    hl_y = 1.706 + 0.010 * smoothstep(0.024, 0.056, np.abs(x))
    top_crown = smoothstep(hl_y - 0.008, hl_y + 0.012, y) * smoothstep(0.055, 0.005, z)
    back_nape = smoothstep(-0.018, -0.052, z) * smoothstep(1.542, 1.572, y)
    side_temple = smoothstep(0.062, 0.072, np.abs(x)) * smoothstep(1.640, 1.662, y) * smoothstep(0.032, -0.004, z)
    in_ear = (
        smoothstep(0.062, 0.071, np.abs(x))
        * smoothstep(1.586, 1.598, y)
        * smoothstep(1.662, 1.648, y)
        * smoothstep(-0.046, -0.012, z)
    )
    sideburn = (
        smoothstep(0.060, 0.069, np.abs(x))
        * smoothstep(1.606, 1.622, y)
        * smoothstep(1.656, 1.638, y)
        * smoothstep(0.036, 0.010, z)
        * (1.0 - in_ear)
    )
    scalp_raw = clamp01(np.maximum(np.maximum(top_crown, back_nape), np.maximum(side_temple * 0.80, sideburn * 0.65)))
    scalp_m = scalp_raw * (1.0 - in_ear) * (0.62 + 0.38 * strand_field)
    col = col * (1.0 - scalp_m[..., None] * 0.72) + hair_strand_col * (scalp_m[..., None] * 0.72)

    # 5. UNMISTAKABLE LUUKE FACIAL HAIR (user_ref01 & user_ref04):
    #    Rich, crisp trimmed sandy/dirty-blonde mustache + unmistakable centered soul patch +
    #    short trimmed chin goatee + subtle fine blonde jaw stubble (crisp individual hairs, ZERO smudges!).
    hair_grain = smoothstep(0.16, 0.84, strand_field)
    beard_dark = np.array([0.24, 0.160, 0.095], dtype=np.float32)[None, None, :]
    beard_mid  = np.array([0.42, 0.305, 0.190], dtype=np.float32)[None, None, :]
    beard_gold = np.array([0.60, 0.465, 0.295], dtype=np.float32)[None, None, :]
    beard_col = beard_dark * (1.0 - hair_grain[..., None]) + beard_gold * (hair_grain[..., None] * 0.72) + beard_mid * (hair_grain[..., None] * 0.28)

    # (a) Mustache: crisp fuller trimmed sandy-blonde mustache right above upper lip (user_ref01 & user_ref04!)
    stache_arch_y = 1.5822 - 0.0036 * np.clip((np.abs(x) / 0.024) ** 1.65, 0.0, 1.30)
    stache_x = np.exp(-((x / 0.0250) ** 2) * 1.12)
    stache_y = np.exp(-(((y - stache_arch_y) / 0.0062) ** 2))
    philtrum_dip = 1.0 - 0.18 * np.exp(-((x / 0.0030) ** 2)) * smoothstep(1.580, 1.586, y)
    above_lip = smoothstep(mouth_cy + 0.0014, mouth_cy + 0.0046, y)
    stache_m = clamp01(stache_x * stache_y * philtrum_dip * above_lip * front * 1.32)

    # (b) Distinct neat centered soul patch right under lower lip (signature feature in user_ref01!)
    below_lip = 1.0 - smoothstep(mouth_cy - 0.0095, mouth_cy - 0.0056, y)
    soul_m = clamp01(
        np.exp(-((x / 0.0082) ** 2 + ((y - 1.5605) / 0.0056) ** 2)) * below_lip * front * 1.38
    )

    # (c) Trimmed short chin goatee wrapping cleanly around front & underside of chin (user_ref01 & user_ref04!)
    chin_front = clamp01(smoothstep(-0.15, 0.50, nz) + 0.85 * smoothstep(-0.08, -0.70, ny) * smoothstep(0.015, 0.065, z))
    goatee_core = np.exp(-((x / 0.027) ** 2 + ((y - 1.531) / 0.020) ** 2)) * smoothstep(1.500, 1.513, y) * (1.0 - smoothstep(1.547, 1.556, y))
    goatee_under = np.exp(-((x / 0.030) ** 2 + ((y - 1.516) / 0.015) ** 2)) * smoothstep(0.030, 0.072, z) * smoothstep(-0.05, -0.60, ny)
    goatee_m = clamp01(np.maximum(goatee_core, goatee_under * 0.95) * chin_front * 1.28)

    # (d) Ultra-fine subtle blonde jawline stubble (strictly along jaw edge, clean smooth fair cheeks — NO grey smudge!)
    jaw_line_y = 1.532 + 0.026 * np.clip((np.abs(x) - 0.022) / 0.044, 0.0, 1.0)
    jaw_stubble = (
        np.exp(-(((y - jaw_line_y) / 0.010) ** 2))
        * smoothstep(0.020, 0.034, np.abs(x))
        * (1.0 - smoothstep(0.052, 0.066, np.abs(x)))
        * smoothstep(0.005, 0.055, z)
        * (0.14 * smoothstep(0.35, 0.78, strand_fine))
    )

    beard_env = clamp01(np.maximum(np.maximum(stache_m, soul_m), np.maximum(goatee_m, jaw_stubble)))
    beard_strands = clamp01(beard_env * (0.42 + 0.58 * smoothstep(0.14, 0.70, strand_field)))
    # Subtle hair-root shadow beneath mustache/soul-patch/goatee + crisp individual golden-brown hairs!
    col *= (1.0 - beard_env[..., None] * 0.16)
    col = col * (1.0 - beard_strands[..., None] * 0.92) + beard_col * (beard_strands[..., None] * 0.92)

    # 6. LIFELIKE CALM GREY-BLUE / SLATE-HAZEL EYES (on FULL-UV eyeball islands!)
    yy_px, xx_px = np.mgrid[0:res, 0:res]
    u_px = xx_px / float(res)
    v_px = 1.0 - yy_px / float(res)
    in_eye_uv = (v_px >= 0.110) & (v_px <= 0.242) & ((u_px <= 0.112) | (u_px >= 0.888))
    eye_m = mask & in_eye_uv & (y > 1.616) & (y < 1.656) & (z > 0.044)

    # Slight 1.2mm inward convergence so gaze locks naturally straight ahead into camera (never wall-eyed!)
    ex_p, ey_p, _ = eye_pos_x[0] * 0.962, eye_pos_x[1], eye_pos_x[2]
    ex_n, ey_n, _ = eye_neg_x[0] * 0.962, eye_neg_x[1], eye_neg_x[2]
    # Center iris dead-level straight ahead (ey ~ 1.6377) so lowered upper lid rests across top ~18% of iris!
    iris_cy = 0.5 * (ey_p + ey_n) + 0.0002
    dx_l = x - ex_p
    dx_r = x - ex_n
    d_l = np.sqrt(dx_l ** 2 + (y - iris_cy) ** 2)
    d_r = np.sqrt(dx_r ** 2 + (y - iris_cy) ** 2)
    d_eye = np.minimum(d_l, d_r)
    ang_eye = np.arctan2(y - iris_cy, np.where(x >= 0, dx_l, dx_r))

    eye_front = smoothstep(0.22, 0.55, nz)
    # Realistic off-white sclera with gentle pinkish corner vascularity
    sclera = np.array([0.88, 0.86, 0.845], dtype=np.float32)[None, None, :]
    sclera_edge = smoothstep(0.0065, 0.0115, d_eye)
    sclera = sclera * (1.0 - sclera_edge[..., None] * 0.14) + np.array([0.78, 0.62, 0.58], dtype=np.float32)[None, None, :] * (sclera_edge[..., None] * 0.14)

    # Detailed grey-blue / slate-hazel iris (user_ref01 & user_ref04!)
    fibers = (
        0.50
        + 0.26 * np.sin(ang_eye * 28.0 + mottle * 6.5)
        + 0.16 * np.cos(ang_eye * 52.0 - d_eye * 650.0)
        + 0.08 * np.sin(ang_eye * 11.0 + 1.2)
    )
    fibers = clamp01(fibers)
    iris_outer = np.array([0.24, 0.34, 0.41], dtype=np.float32)[None, None, :]
    iris_mid = np.array([0.42, 0.52, 0.58], dtype=np.float32)[None, None, :]
    iris_hazel = np.array([0.46, 0.43, 0.31], dtype=np.float32)[None, None, :]
    radial_t = clamp01((d_eye - 0.0024) / 0.0036)
    iris_col = iris_outer * (1.0 - fibers[..., None] * 0.65) + iris_mid * (fibers[..., None] * 0.65)
    # Subtle warm hazel-amber central collarette ring around pupil
    collarette = np.exp(-(((d_eye - 0.0032) / 0.0010) ** 2))
    iris_col = iris_col * (1.0 - collarette[..., None] * 0.45) + iris_hazel * (collarette[..., None] * 0.45)
    # Natural iris shading (slightly darker under upper lid, brighter lower iris catch-light scatter!)
    iris_col *= (0.78 + 0.34 * smoothstep(iris_cy + 0.0038, iris_cy - 0.0042, y))[..., None]

    is_iris = smoothstep(0.0061, 0.0052, d_eye) * eye_front
    is_limbal = np.exp(-(((d_eye - 0.0057) / 0.00075) ** 2)) * eye_front
    is_pupil = smoothstep(0.0025, 0.0019, d_eye) * eye_front

    eye_col = sclera * (1.0 - is_iris[..., None]) + iris_col * is_iris[..., None]
    eye_col *= (1.0 - is_limbal[..., None] * 0.68)
    eye_col = eye_col * (1.0 - is_pupil[..., None]) + np.array([0.025, 0.028, 0.032], dtype=np.float32)[None, None, :] * is_pupil[..., None]
    # Natural soft upper-eyelid ambient shadow across upper sclera & top of iris (calm gaze!)
    eye_col *= (0.64 + 0.36 * smoothstep(iris_cy + 0.0055, iris_cy - 0.0015, y))[..., None]
    col = np.where(eye_m[..., None], eye_col, col)

    # 7. Facial AO, Smoothness MaskMap, and Micro-Relief Normal Map
    ao_neck = smoothstep(1.48, 1.55, y) * 0.08 + 0.92
    ao_chin = 1.0 - 0.22 * smoothstep(-0.20, -0.85, ny) * smoothstep(1.49, 1.54, y) * (1.0 - smoothstep(1.56, 1.59, y))
    ao_eye = 1.0 - 0.16 * np.exp(-(((np.abs(x) - 0.0345) / 0.017) ** 2 + ((y - 1.643) / 0.0085) ** 2)) * front
    ao = clamp01(ao_neck * ao_chin * ao_eye * (1.0 - 0.34 * nostril) * (1.0 - 0.14 * beard_env))
    ao = np.where(eye_m, 0.92, ao)

    tzone = np.exp(-((x / 0.020) ** 2 + ((y - 1.615) / 0.055) ** 2)) * front
    smooth = clamp01(
        0.22
        + 0.11 * tzone
        + 0.14 * lip_mask
        - 0.11 * clamp01(scalp_m + brow_m + beard_strands)
        + 0.035 * (pores - 0.5)
    )
    smooth = np.where(eye_m, 0.91, smooth)
    metal = np.zeros((res, res), dtype=np.float32)

    # Normal height field: silky smooth human skin (NO coarse stucco/orange-peel!), crisp strand relief ONLY on brows & beard!
    nrm_h = (
        0.50
        + 0.045 * (pores - 0.5) * neck_blend
        + 0.22 * brow_m * (brow_fibers - 0.5)
        + 0.26 * beard_strands * (strand_field - 0.5)
        + 0.12 * scalp_m * (strand_field - 0.5)
    )
    nrm_h = np.where(eye_m, 0.5, nrm_h)

    save_alb(os.path.join(TEX_DIR, "luuke_bust_alb.png"), col, mask, out_size=1024)
    save_nrm(os.path.join(TEX_DIR, "luuke_bust_nrm.png"), nrm_h, strength=1.15, out_size=512)
    save_mask(os.path.join(TEX_DIR, "luuke_bust_mask.png"), metal, ao, smooth, out_size=512)
    print(f"  [bust] Full-UV 1024 alb / 512 nrm / 512 mask saved! (skin mean={col[mask & ~eye_m].mean(axis=0).round(3)})")

    return bust, eye_poles


# =============================================================================
# 4. PART B: EXACT NECK-MATCHED BODY PBR MAPS (SM_Body_01.fbx)
# =============================================================================
def build_luuke_body_textures():
    print("\n=== [2/7] Generating Neck-Matched Body PBR Maps (SM_Body_01) ===")
    res = 1024
    xyz, nrm, mask = load_shared_uv_maps("sm_body_01", res)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    ny = nrm[..., 1]

    mottle = fbm_3d(xyz, 9.5, 3, 201)
    pores = periodic_fbm(res, [(128, 128), (256, 256)], [0.55, 0.65], 211)

    base = np.array(LUUKE_SKIN_RGB, dtype=np.float32)[None, None, :]
    col = np.broadcast_to(base, (res, res, 3)).copy()
    # Keep neck seam band (y > 1.38) ultra-clean so Bust<->Body transition is 100% invisible!
    seam_fade = 1.0 - smoothstep(1.36, 1.43, y)
    col *= (1.0 + (mottle[..., None] - 0.5) * (0.04 + 0.07 * seam_fade[..., None]))

    # Natural warmer rosiness on hands/knuckles/forearms/knees
    warm_mask = clamp01(
        smoothstep(0.58, 0.80, np.abs(x)) * 0.42
        + smoothstep(0.42, 0.54, y) * (1.0 - smoothstep(0.54, 0.64, y)) * 0.20
    ) * seam_fade
    col = col * (1.0 - warm_mask[..., None] * 0.18) + np.array(LUUKE_SKIN_WARM, dtype=np.float32)[None, None, :] * (warm_mask[..., None] * 0.18)

    ao = clamp01(
        0.88
        + 0.12 * smoothstep(-0.8, 0.6, ny)
        - 0.10 * np.exp(-((np.abs(x) - 0.20) / 0.08) ** 2) * np.exp(-((y - 1.24) / 0.10) ** 2)
    )
    # Seamless AO = 0.92 right at neck seam (matching Bust's ao_neck = 0.92!)
    ao = ao * seam_fade + 0.92 * (1.0 - seam_fade)
    col *= (0.94 + 0.06 * ao[..., None])
    smooth = clamp01(0.22 + 0.05 * (pores - 0.5) + 0.03 * smoothstep(0.1, 0.9, ny))
    metal = np.zeros((res, res), dtype=np.float32)

    save_alb(os.path.join(TEX_DIR, "luuke_body_alb.png"), col, mask, out_size=512)
    save_nrm(os.path.join(TEX_DIR, "luuke_body_nrm.png"), pores, strength=1.6, out_size=256)
    save_mask(os.path.join(TEX_DIR, "luuke_body_mask.png"), metal, ao, smooth, out_size=256)
    print(f"  [body] 512 alb / 256 nrm / 256 mask saved! (mean={col[mask].mean(axis=0).round(3)})")


# =============================================================================
# 5. SHARED HEADGEAR HELPERS (BVH SURFACE PROJECTION & HEAD-LOCAL FBX EXPORT)
# =============================================================================
def set_uv(bm, face, uvs):
    uv_layer = bm.loops.layers.uv.verify()
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv


def finalize_mesh_obj(name: str, bm: bmesh.types.BMesh, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def export_head_local_fbx(obj, out_path: str):
    """Export rigid headgear/eyewear FBX with origin at mixamorig:Head (HEAD_BONE_BLENDER)."""
    dup = obj.copy()
    dup.data = obj.data.copy()
    bpy.context.collection.objects.link(dup)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    dup.data.transform(Matrix.Translation(-HEAD_BONE_BLENDER))
    dup.data.update()
    dup.location = (0, 0, 0)
    dup.rotation_euler = (0, 0, 0)
    dup.scale = (1, 1, 1)

    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        axis_forward="-Z",
        axis_up="Y",
        apply_scale_options="FBX_SCALE_ALL",
        bake_space_transform=True,
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        use_mesh_modifiers=True,
    )
    pts = [v.co for v in dup.data.vertices]
    mn = [round(min(p[k] for p in pts), 4) for k in range(3)]
    mx = [round(max(p[k] for p in pts), 4) for k in range(3)]
    print(f"  [export] {os.path.basename(out_path)}: verts={len(pts)}, tris={sum(len(p.vertices)-2 for p in dup.data.polygons)}, headLocal={mn}..{mx}")
    bpy.data.objects.remove(dup, do_unlink=True)


def build_world_bvh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def project_outside_bvh(pt: Vector, bvh: BVHTree, center_ref: Vector, min_clear: float, pull_to_surface: bool = False):
    """Project point cleanly outside morphed bust surface by at least min_clear (or hug at exact min_clear)."""
    loc, nrm, idx, dist = bvh.find_nearest(pt)
    if loc is None:
        return pt
    out_dir = (pt - center_ref)
    if out_dir.length < 1e-6:
        out_dir = nrm
    else:
        out_dir.normalize()
    # Ensure normal points outward
    if nrm.dot(out_dir) < 0:
        nrm = -nrm
    signed_d = (pt - loc).dot(nrm)
    if pull_to_surface:
        return loc + nrm * min_clear
    elif signed_d < min_clear:
        return loc + nrm * min_clear
    return pt


# =============================================================================
# 6. PART C: SEPARATE HUMAN_HAT HAIR (Human_Hat_Luuke_Hair_Tan, user_ref04!)
# =============================================================================
def make_hair_textures():
    """Generate 512px anisotropic sandy-blonde hair-strand albedo + 256px normal + 256px maskmap."""
    res = 512
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u = xx / res          # across clump width [0..1]
    v = 1.0 - yy / res    # 0 = root, 1 = tip!

    # High-frequency longitudinal strands along V with subtle natural organic wave
    wave = 0.012 * np.sin(v * math.pi * 3.0 + u * 8.0)
    rng = np.random.default_rng(305)
    # 1D high-freq strand LUT along U + smooth longitudinal modulation
    n_str = 512
    s_base = rng.normal(0.5, 0.26, n_str).astype(np.float32)
    # Lightly blur 1D so strands are anti-aliased & silky
    k = np.array([0.15, 0.35, 0.35, 0.15], dtype=np.float32)
    s_base = np.convolve(np.pad(s_base, 2, mode="wrap"), k, mode="valid")[:n_str]
    s_fine = rng.normal(0.5, 0.22, n_str).astype(np.float32)
    u_idx = ((u + wave) % 1.0 * (n_str - 1)).astype(np.int32)
    strands = clamp01(0.65 * s_base[u_idx] + 0.35 * s_fine[u_idx])
    # Subtle multi-clump longitudinal sheen band
    clump_shade = 0.86 + 0.18 * np.sin(u * math.pi)  # arched center brighter, edges darker!
    root_grad = smoothstep(0.0, 0.34, v)              # darker ash roots -> warm sunlit sandy tips!
    tip_sun = smoothstep(0.55, 1.0, v)

    c_root = np.array(LUUKE_HAIR_ROOT, dtype=np.float32)[None, None, :]
    c_mid = np.array(LUUKE_HAIR_BASE, dtype=np.float32)[None, None, :]
    c_hi = np.array(LUUKE_HAIR_LIGHT, dtype=np.float32)[None, None, :]

    col = c_root * (1.0 - root_grad[..., None]) + c_mid * root_grad[..., None]
    # Add warm golden-blonde highlight strands + sunlit top-tip lift
    hi_w = clamp01(strands * 0.72 + tip_sun * 0.28)
    col = col * (1.0 - hi_w[..., None] * 0.55) + c_hi * (hi_w[..., None] * 0.55)
    col *= clump_shade[..., None]

    # Strong longitudinal hair-strand normal map + natural MATTE-SATIN hair sheen (ZERO plastic clay gloss!)
    h_map = 0.78 * strands + 0.22 * np.sin(u * math.pi)
    ao = clamp01((0.55 + 0.45 * root_grad) * (0.76 + 0.24 * np.sin(u * math.pi)))
    sheen = np.exp(-(((v - 0.52) / 0.30) ** 2))
    smooth = clamp01(0.09 + 0.08 * sheen + 0.04 * strands)
    metal = np.zeros((res, res), dtype=np.float32)

    save_alb(os.path.join(TEX_DIR, "luuke_hair_alb.png"), col, out_size=512)
    save_nrm(os.path.join(TEX_DIR, "luuke_hair_nrm.png"), h_map, strength=4.8, out_size=256)
    save_mask(os.path.join(TEX_DIR, "luuke_hair_mask.png"), metal, ao, smooth, out_size=256)
    print("  [hair] 512 alb / 256 nrm / 256 mask saved")


def build_luuke_hair(bust_bvh: BVHTree):
    """
    Sculpt Luuke's real natural short-medium ash-blonde/light-brown side-swept hair (user_ref04!):
      - Seamless tapered base shell tucked flush into scalp at forehead/temples/nape (ZERO bowl-cut shelf!)
      - Natural right-side part sweeping softly across forehead with sleek thin feathered hair blades (1.4-2.0mm)
      - Close-cropped neat taper over temples, behind ears, and down into nape (clean profile!)
    Total verts ~4,800-6,500 (well under Hat's 10,000 limit!).
    """
    print("\n=== [3/7] Sculpting Separate Human_Hat_Luuke_Hair_Tan.fbx (user_ref04 Natural Side-Sweep) ===")
    make_hair_textures()
    bm = bmesh.new()
    head_ctr = Vector((0.0, 0.008, 1.655))

    def hairline_z(th: float) -> float:
        # Asymmetrical natural masculine hairline matching user_ref04!
        # Front base cap sits slightly HIGHER (+9mm) so ONLY sleek layered bangs feather over the forehead (NO smooth shelf band!)
        a = abs(((th + math.pi) % (2.0 * math.pi)) - math.pi)
        if a < 0.78:
            part_lift = 0.013 * math.exp(-(((th + 0.48) / 0.34) ** 2))
            fringe_sweep = -0.008 * math.exp(-(((th - 0.18) / 0.42) ** 2))
            return 1.695 + part_lift + fringe_sweep
        elif a < 1.32:
            # Smoothly tapers down into neat temple sideburns in front of ear!
            t = (a - 0.78) / (1.32 - 0.78)
            z_start = 1.695 + 0.013 * math.exp(-(((math.copysign(0.78, th) + 0.48) / 0.34) ** 2))
            return z_start - 0.072 * (t ** 1.05)
        elif a < 1.92:
            # Clean tapered arch closely tracing around top/back of ear (zero abrupt horizontal ledge!)
            t = (a - 1.32) / (1.92 - 1.32)
            return 1.623 + 0.024 * math.sin(t * math.pi) - 0.036 * t
        else:
            # Smooth nape taper descending gently down back of neck (clean side profile!)
            t = (a - 1.92) / (math.pi - 1.92)
            return 1.587 - 0.044 * (3 * t * t - 2 * t * t * t)

    def scalp_pt(th, el, extra_r=0.005):
        z_rim = hairline_z(th)
        z_t = z_rim + (1.766 - z_rim) * (math.sin(el * math.pi * 0.5) ** 0.85)
        r_h = math.cos(el * math.pi * 0.5) ** 0.82
        probe = Vector((math.sin(th) * 0.135 * r_h, -math.cos(th) * 0.145 * r_h + 0.006, z_t))
        ray_dir = (probe - head_ctr).normalized()
        loc, nrm, idx, dist = bust_bvh.ray_cast(probe, -ray_dir, 0.25)
        if loc is None:
            loc, nrm, idx, dist = bust_bvh.find_nearest(probe)
        out_v = (loc - head_ctr).normalized()
        return loc + out_v * extra_r, out_v

    # 1. Smooth, organically contoured high-res base hair shell tucked seamlessly INTO scalp at rim!
    N_RAD = 60
    el_stops = [0.00, 0.05, 0.12, 0.20, 0.29, 0.38, 0.48, 0.58, 0.67, 0.76, 0.84, 0.91, 0.96]
    rings = []
    for ei, el in enumerate(el_stops):
        row = []
        for si in range(N_RAD):
            th = (si / N_RAD) * 2.0 * math.pi
            th_s = ((th + math.pi) % (2.0 * math.pi)) - math.pi  # [-pi..pi]
            a = abs(th_s)
            # Natural user_ref04 masculine silhouette: base shell sits 3mm tucked UNDER sculpted locks (ZERO z-fighting!)
            crown_vol = 0.0115 * (el ** 0.64) * (0.88 + 0.24 * max(0.0, math.cos(th_s - 0.25)))
            side_vol = 0.0042 * (1.0 - el) * (0.76 + 0.24 * math.exp(-(((a - 1.1) / 0.6) ** 2)))
            part_dip = -0.0024 * math.exp(-(((th_s + 0.52) / 0.16) ** 2)) * math.sin(el * math.pi) * (1.0 if a < 1.3 else 0.0)
            wave_r = (0.0008 * math.sin(th_s * 16.0 - el * 5.0) + 0.0005 * math.cos(th_s * 27.0 + el * 7.0)) * math.sin(el * math.pi)
            if ei == 0:
                # Tuck lowest edge smoothly inside scalp (-1.0mm) so hairline blends seamlessly with ZERO thick bowl shelf!
                off = -0.0010
            else:
                rim_taper = 0.35 if ei == 1 else (0.72 if ei == 2 else 1.0)
                off = max(0.0010, (crown_vol + side_vol + part_dip + wave_r) * rim_taper)
            p, _ = scalp_pt(th, el, extra_r=off)
            row.append(bm.verts.new(p))
        rings.append((row, el))

    p_top, _ = scalp_pt(0.0, 0.999, extra_r=0.0130)
    v_apex = bm.verts.new(p_top)
    for ei in range(len(rings) - 1):
        r0, e0 = rings[ei]
        r1, e1 = rings[ei + 1]
        for si in range(N_RAD):
            sn = (si + 1) % N_RAD
            u0 = (si * 9.0 / N_RAD) % 1.0
            u1 = u0 + (9.0 / N_RAD)
            # Flow UV V from crown/part (0.0) outward toward tips/rim (1.0) so strand shading matches combed flow!
            v0 = 1.0 - e0 * 0.82
            v1 = 1.0 - e1 * 0.82
            f = bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
            set_uv(bm, f, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    r_last, e_last = rings[-1]
    for si in range(N_RAD):
        sn = (si + 1) % N_RAD
        f = bm.faces.new((r_last[si], r_last[sn], v_apex))
        set_uv(bm, f, [(0.2, 0.18), (0.8, 0.18), (0.5, 0.08)])

    # 2. Sleek flat-arched layered hair-lock ribbons hugging smoothly along combed streamlines!
    #    Thin ribbon profile (h = 2.0-3.2mm instead of 8mm clay blocks!) -> silky natural layered hair!
    def add_sleek_lock(pts, widths, thicks, u_off=0.0):
        n_p = len(pts)
        sec_rings = []
        for i, p in enumerate(pts):
            t = i / max(1, n_p - 1)
            tan = (pts[1] - pts[0]).normalized() if i == 0 else ((pts[-1] - pts[-2]).normalized() if i == n_p - 1 else (pts[i + 1] - pts[i - 1]).normalized())
            out = (p - head_ctr).normalized()
            side = tan.cross(out)
            if side.length < 1e-5:
                side = Vector((1, 0, 0))
            side.normalize()
            out = side.cross(tan).normalized()
            w, h = widths[i], thicks[i]
            if i == n_p - 1:
                sec_rings.append(([bm.verts.new(p - out * 0.0005)], t))
            else:
                # Sleek thin curved crescent ribbon (4 verts: tuck-L, arched-top, tuck-R, flat-under)
                vl = bm.verts.new(p - side * w - out * (h * 0.25))
                vm = bm.verts.new(p + out * h)
                vr = bm.verts.new(p + side * w - out * (h * 0.25))
                vb = bm.verts.new(p - out * (h * 0.55))
                sec_rings.append(([vl, vm, vr, vb], t))

        # Cap root end so every lock is a watertight closed manifold -> recalc_face_normals NEVER flips locks inside-out!
        if len(sec_rings) >= 2 and len(sec_rings[0][0]) == 4:
            f_cap = bm.faces.new(list(reversed(sec_rings[0][0])))
            set_uv(bm, f_cap, [(0.2, 0.0), (0.8, 0.0), (0.8, 0.1), (0.2, 0.1)])

        for i in range(len(sec_rings) - 1):
            r0, t0 = sec_rings[i]
            r1, t1 = sec_rings[i + 1]
            if len(r1) == 1:
                tip = r1[0]
                for k in range(4):
                    kn = (k + 1) % 4
                    f = bm.faces.new((r0[k], r0[kn], tip))
                    set_uv(bm, f, [((u_off + k * 0.25) % 1.0, t0), ((u_off + (k + 1) * 0.25) % 1.0, t0), (0.5, 1.0)])
            else:
                for k in range(4):
                    kn = (k + 1) % 4
                    f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                    u0 = (u_off + k * 0.25) % 1.0
                    u1 = (u_off + (k + 1) * 0.25) % 1.0
                    set_uv(bm, f, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)])

    rng = np.random.default_rng(4204)

    # 2A. Sleek flat feathered side-swept fringe & front-crown locks (clean 3mm loft proud of inner base shell -> ZERO speckles!)
    for el_start, n_locks, base_w, base_h, r_lift, sweep_base in [
        (0.42, 26, 0.0135, 0.0020, 0.0148, 0.44),  # Feathery front side-swept fringe blades
        (0.66, 20, 0.0150, 0.0021, 0.0170, 0.38),  # Layered mid-forehead sweep
        (0.85, 16, 0.0155, 0.0020, 0.0182, 0.30),  # Top crown combed sweep
    ]:
        for j in range(n_locks):
            frac = j / max(1, n_locks - 1)
            th0 = -0.88 + frac * 1.76 + float(rng.uniform(-0.03, 0.03))
            el0 = el_start + float(rng.uniform(-0.04, 0.04))
            dir_sgn = -0.45 if th0 < -0.52 else 1.0
            sweep_th = dir_sgn * (sweep_base + float(rng.uniform(-0.05, 0.06)))
            drop_el = 0.46 + 0.10 * math.sin(frac * math.pi) + float(rng.uniform(-0.04, 0.04))
            pts = []
            n_seg = 6
            for s in range(n_seg + 1):
                st = s / n_seg
                th_s = th0 + sweep_th * (st ** 1.15)
                el_s = el0 - drop_el * (st ** 1.05)
                loft = r_lift * (0.74 + 0.28 * math.sin(st * math.pi)) * (1.0 - 0.38 * (st ** 2))
                if el_s >= 0.0:
                    ps, _ = scalp_pt(th_s, min(0.97, el_s), extra_r=max(0.0030, loft))
                else:
                    # Soft wispy fringe tips feathering delicately onto upper forehead (1:1 user_ref04!)
                    p_rim, _ = scalp_pt(th_s, 0.0, extra_r=max(0.0030, loft * 0.65))
                    drop_m = min(0.022, (-el_s) * 0.088)
                    ps = p_rim + Vector((math.sin(th_s) * 0.0015, -math.cos(th_s) * 0.0015, -drop_m))
                    ps = project_outside_bvh(ps, bust_bvh, head_ctr, min_clear=0.0022)
                pts.append(ps)
            wm = float(rng.uniform(0.82, 1.18))
            widths = [base_w * wm * (0.85 + 0.25 * math.sin(k / n_seg * math.pi)) * (1.0 - 0.40 * (k / n_seg) ** 2) for k in range(n_seg)] + [0.0008]
            thicks = [base_h * (0.85 + 0.25 * math.sin(k / n_seg * math.pi)) for k in range(n_seg)] + [0.0005]
            add_sleek_lock(pts, widths, thicks, u_off=float(rng.uniform(0, 1)))

    # 2A-part. Fine combed bridge locks right across the right-temple part (th0 in [-0.62..-0.36])
    for j in range(10):
        frac = j / 9.0
        th0 = -0.60 + frac * 0.26
        el0 = 0.26 + 0.34 * (j % 3) / 2.0 + float(rng.uniform(-0.02, 0.02))
        sweep_th = (0.28 + 0.14 * frac) if frac >= 0.35 else (-0.18 - 0.08 * (1.0 - frac))
        drop_el = 0.34 + 0.12 * (j % 2)
        pts = []
        n_seg = 5
        for s in range(n_seg + 1):
            st = s / n_seg
            th_s = th0 + sweep_th * (st ** 1.1)
            el_s = el0 - drop_el * st
            loft = 0.0110 * (0.76 + 0.26 * math.sin(st * math.pi)) * (1.0 - 0.34 * st * st)
            if el_s >= 0.0:
                ps, _ = scalp_pt(th_s, min(0.95, el_s), extra_r=max(0.0028, loft))
            else:
                p_rim, _ = scalp_pt(th_s, 0.0, extra_r=max(0.0028, loft * 0.65))
                ps = p_rim + Vector((math.sin(th_s) * 0.0012, -math.cos(th_s) * 0.0012, -min(0.016, (-el_s) * 0.075)))
                ps = project_outside_bvh(ps, bust_bvh, head_ctr, min_clear=0.0022)
            pts.append(ps)
        widths = [0.0115 * (0.90 + 0.18 * math.sin(k / n_seg * math.pi)) * (1.0 - 0.38 * (k / n_seg) ** 2) for k in range(n_seg)] + [0.0008]
        thicks = [0.0016 * (0.90 + 0.20 * math.sin(k / n_seg * math.pi)) for k in range(n_seg)] + [0.0005]
        add_sleek_lock(pts, widths, thicks, u_off=float(rng.uniform(0, 1)))

    # 2B. Sleek tapered temple, crown & rear occipital blades (close-cropped natural profile all around head!)
    for ring_el, n_clumps, drop_el, r_off, w_b, h_b in [
        (0.84, 18, 0.40, 0.0155, 0.0150, 0.0017),
        (0.56, 26, 0.42, 0.0115, 0.0135, 0.0016),
        (0.28, 26, 0.30, 0.0068, 0.0115, 0.0013),
    ]:
        for j in range(n_clumps):
            th0 = (j / n_clumps) * 2.0 * math.pi + float(rng.uniform(-0.05, 0.05))
            th_s0 = ((th0 + math.pi) % (2.0 * math.pi)) - math.pi
            a = abs(th_s0)
            if ring_el < 0.75 and a < 0.80:
                continue
            el0 = ring_el + float(rng.uniform(-0.03, 0.03))
            swirl = (0.16 if th_s0 > 0 else -0.16) if (0.75 <= a <= 2.10) else float(rng.uniform(-0.05, 0.05))
            pts = []
            n_seg = 5
            for s in range(n_seg + 1):
                st = s / n_seg
                th_c = th0 + swirl * st
                el_c = max(0.0, el0 - drop_el * st)
                loc_r = r_off * (0.74 + 0.30 * math.sin(st * math.pi)) * (0.65 if a > 1.15 and el_c < 0.22 else 1.0)
                ps, _ = scalp_pt(th_c, el_c, extra_r=max(0.0028, loc_r))
                pts.append(ps)
            wm = float(rng.uniform(0.85, 1.15))
            widths = [w_b * wm * (0.92 - 0.32 * (k / n_seg)) for k in range(n_seg)] + [0.001]
            thicks = [h_b * (0.90 - 0.30 * (k / n_seg)) for k in range(n_seg)] + [0.0008]
            add_sleek_lock(pts, widths, thicks, u_off=float(rng.uniform(0, 1)))

    hair_obj = finalize_mesh_obj("Human_Hat_Luuke_Hair_Tan", bm, smooth=True)
    n_verts = len(hair_obj.data.vertices)
    print(f"  [hair] Sculpted Luuke Hair_Tan: verts={n_verts} (limit 10,000)")
    assert n_verts <= 9900, f"Hair vertex count {n_verts} too close to 10,000 limit!"
    export_head_local_fbx(hair_obj, os.path.join(FBX_DIR, "Human_Hat_Luuke_Hair_Tan.fbx"))
    return hair_obj


# =============================================================================
# 7. PART D: TSG EVOLUTION WHITE & BLACK HELMETS (TRUE 3D STADIUM VENTS + FLUSH STRAPS!)
# =============================================================================
def _draw_outlined_tsg_badge(canvas_size: int, stroke_rgba, fill_rgba, bg_rgba):
    """
    4x supersampled razor-sharp TSG Evolution outlined slanted wordmark + circular devil-head badge
    matching user_ref01 1:1 (devil emblem on LEFT, followed by hollow outlined slanted T S G!).
    """
    W, H = canvas_size, int(canvas_size * 0.34)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    s = W / 420.0

    # 1. Circular TSG devil-head badge on the LEFT (user_ref01!)
    cx, cy = int(52 * s), int(H * 0.54)
    r_out = int(34 * s)
    r_in = int(28 * s)
    dr.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], fill=stroke_rgba)
    dr.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=fill_rgba)
    # Devil head silhouette + curved pointed horns inside circle
    horn_l = [(cx - int(18 * s), cy - int(3 * s)), (cx - int(25 * s), cy - int(25 * s)), (cx - int(6 * s), cy - int(13 * s))]
    horn_r = [(cx + int(18 * s), cy - int(3 * s)), (cx + int(25 * s), cy - int(25 * s)), (cx + int(6 * s), cy - int(13 * s))]
    dr.polygon(horn_l, fill=stroke_rgba)
    dr.polygon(horn_r, fill=stroke_rgba)
    dr.ellipse([cx - int(17 * s), cy - int(12 * s), cx + int(17 * s), cy + int(18 * s)], fill=stroke_rgba)
    # Sharp devil eyes & wicked grin cutout
    dr.polygon([(cx - int(10 * s), cy - int(4 * s)), (cx - int(2 * s), cy - int(1 * s)), (cx - int(7 * s), cy + int(4 * s))], fill=fill_rgba)
    dr.polygon([(cx + int(10 * s), cy - int(4 * s)), (cx + int(2 * s), cy - int(1 * s)), (cx + int(7 * s), cy + int(4 * s))], fill=fill_rgba)
    dr.arc([cx - int(9 * s), cy + int(2 * s), cx + int(9 * s), cy + int(14 * s)], 10, 170, fill=fill_rgba, width=max(2, int(3.5 * s)))

    # 2. Iconic HOLLOW OUTLINED bold slanted 'T', 'S', 'G' (crisp heavier stroke matching user_ref01!)
    sw = max(4, int(8.2 * s))

    def draw_outlined_poly(pts):
        dr.polygon(pts, fill=fill_rgba)
        # Draw crisp uniform outer stroke around closed polygon
        for k in range(len(pts)):
            p0 = pts[k]
            p1 = pts[(k + 1) % len(pts)]
            dr.line([p0, p1], fill=stroke_rgba, width=sw)
            # Round joins so corners never notch
            jr = sw // 2
            dr.ellipse([p0[0] - jr, p0[1] - jr, p0[0] + jr, p0[1] + jr], fill=stroke_rgba)

    ty = int(H * 0.22)
    # T (slanted rightwards, bold horizontal top bar & chunky stem)
    tx = int(104 * s)
    t_pts = [
        (tx + int(14 * s), ty + 0),
        (tx + int(94 * s), ty + 0),
        (tx + int(86 * s), ty + int(22 * s)),
        (tx + int(59 * s), ty + int(22 * s)),
        (tx + int(42 * s), ty + int(76 * s)),
        (tx + int(16 * s), ty + int(76 * s)),
        (tx + int(33 * s), ty + int(22 * s)),
        (tx + int(6 * s), ty + int(22 * s)),
    ]
    draw_outlined_poly(t_pts)

    # S (chunky beveled skate-helmet S matching user_ref01!)
    sx = int(198 * s)
    s_pts = [
        (sx + int(20 * s), ty + 0),
        (sx + int(96 * s), ty + 0),
        (sx + int(89 * s), ty + int(20 * s)),
        (sx + int(36 * s), ty + int(20 * s)),
        (sx + int(33 * s), ty + int(29 * s)),
        (sx + int(88 * s), ty + int(29 * s)),
        (sx + int(75 * s), ty + int(76 * s)),
        (sx + int(0 * s), ty + int(76 * s)),
        (sx + int(7 * s), ty + int(56 * s)),
        (sx + int(58 * s), ty + int(56 * s)),
        (sx + int(61 * s), ty + int(47 * s)),
        (sx + int(8 * s), ty + int(47 * s)),
    ]
    draw_outlined_poly(s_pts)

    # G (chunky slanted G with horizontal crossbar)
    gx = int(296 * s)
    g_pts = [
        (gx + int(22 * s), ty + 0),
        (gx + int(102 * s), ty + 0),
        (gx + int(95 * s), ty + int(20 * s)),
        (gx + int(38 * s), ty + int(20 * s)),
        (gx + int(27 * s), ty + int(56 * s)),
        (gx + int(68 * s), ty + int(56 * s)),
        (gx + int(72 * s), ty + int(44 * s)),
        (gx + int(48 * s), ty + int(44 * s)),
        (gx + int(53 * s), ty + int(29 * s)),
        (gx + int(98 * s), ty + int(29 * s)),
        (gx + int(84 * s), ty + int(76 * s)),
        (gx + int(2 * s), ty + int(76 * s)),
    ]
    draw_outlined_poly(g_pts)
    return im


def make_tsg_textures(variant: str):
    """
    Generate TSG Evolution PBR atlas (1024px for White, 512px for Black, shared 256px nrm/mask):
      V in [0.36..1.00], U in [0.00..1.00] -> Outer ABS shell!
         NOTE UV MAPPING:
           U = ((theta / 2pi) + 0.5) % 1.0 where theta=0 is front (-Y):
             U = 0.50 -> front center (-Y)
             U = 0.38..0.47 -> wearer's RIGHT front brow (Blender -X = SCREEN-LEFT in front view = user_ref01!!)
             U = 0.53..0.62 -> wearer's LEFT front brow (Blender +X = SCREEN-RIGHT)
             U = 0.00 / 1.00 -> rear center (+Y)
      V in [0.24..0.36] -> Dark matte EPS inner foam liner & vent cavity interior
      V in [0.16..0.24] -> Inner comfort brow pad (dark crimson on White, dark charcoal on Black!)
      V in [0.07..0.16] -> Woven herringbone Y-strap webbing (crimson red on White, matte black on Black)
      V in [0.00..0.07] -> Matte-black molded buckle & Y-divider plastic
    """
    is_white = (variant == "white")
    res = 1024 if is_white else 512
    rng = np.random.default_rng(710 if is_white else 711)
    micro = np.array(
        Image.fromarray((rng.random((res, res)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)),
        dtype=np.float32,
    ) / 255.0

    col_shell = (232, 231, 226) if is_white else (30, 32, 36)
    col_stroke = (24, 25, 28) if is_white else (210, 212, 216)
    col_fill = (238, 237, 232) if is_white else (32, 34, 38)
    col_eps = (20, 21, 24)
    col_pad = (118, 20, 18) if is_white else (22, 23, 26)
    col_strap = (158, 22, 20) if is_white else (24, 25, 28)
    col_buckle = (18, 19, 22)

    im = Image.new("RGB", (res, res), col_shell)
    dr = ImageDraw.Draw(im)
    # PIL row y = (1 - V) * res
    dr.rectangle([0, int(0.64 * res), res, int(0.76 * res)], fill=col_eps)     # V [0.24..0.36]
    dr.rectangle([0, int(0.76 * res), res, int(0.84 * res)], fill=col_pad)     # V [0.16..0.24]
    dr.rectangle([0, int(0.84 * res), res, int(0.93 * res)], fill=col_strap)   # V [0.07..0.16]
    dr.rectangle([0, int(0.93 * res), res, res], fill=col_buckle)              # V [0.00..0.07]

    arr = np.array(im, dtype=np.float32) / 255.0
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    in_shell = yy < 0.64 * res
    in_eps = (yy >= 0.64 * res) & (yy < 0.76 * res)
    in_pad = (yy >= 0.76 * res) & (yy < 0.84 * res)
    in_strap = (yy >= 0.84 * res) & (yy < 0.93 * res)

    # Authentic diagonal nylon herringbone webbing weave on chin straps!
    weave = 0.5 + 0.5 * np.sin((xx + yy) * (1.2 if is_white else 1.8)) * np.sin((xx - yy) * (0.45 if is_white else 0.7))
    arr = np.where(in_shell[..., None], arr * (0.985 + 0.03 * micro[..., None]), arr)
    arr = np.where(in_eps[..., None], arr * (0.85 + 0.28 * micro[..., None]), arr)
    arr = np.where(in_pad[..., None], arr * (0.88 + 0.20 * micro[..., None]), arr)
    arr = np.where(in_strap[..., None], arr * (0.82 + 0.26 * weave[..., None]), arr)

    # Stamp 4x supersampled outlined slanted TSG + devil badge!
    # Check screen-left = wearer's RIGHT = Blender -X -> theta in [-0.70..-0.22] -> U in [0.39..0.465]!
    # And vertical V: rim is V=0.38, lower brow above rim is V ~ 0.43..0.52 -> PIL y ~ 0.48..0.57!
    def paste_badge(u_ctr: float, v_ctr: float, w_frac: float, angle_deg: float = 0.0):
        target_w = int(w_frac * res)
        hi = _draw_outlined_tsg_badge(target_w * 4, col_stroke + (255,), col_fill + (255,), col_shell + (255,))
        if abs(angle_deg) > 0.1:
            hi = hi.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
        badge = hi.resize((max(16, hi.width // 4), max(8, hi.height // 4)), Image.Resampling.LANCZOS)
        b_arr = np.array(badge, dtype=np.float32) / 255.0
        bh, bw = b_arr.shape[:2]
        cx = int(round(u_ctr * res))
        cy = int(round((1.0 - v_ctr) * res))
        # Wrap seamlessly across U=0/1 seam for rear badge!
        for by in range(bh):
            py = cy - bh // 2 + by
            if py < 0 or py >= int(0.635 * res):
                continue
            for bx in range(bw):
                a = b_arr[by, bx, 3]
                if a <= 1e-4:
                    continue
                px = (cx - bw // 2 + bx) % res
                arr[py, px] = arr[py, px] * (1.0 - a) + b_arr[by, bx, :3] * a

    # 1. Front-RIGHT brow logo (wearer's right = screen-left, matching user_ref01 1:1!)
    paste_badge(u_ctr=0.418, v_ctr=0.452, w_frac=0.172, angle_deg=9.0)
    # 2. Rear-center smaller TSG emblem at U = 0.00 (wraps cleanly across seam!), V = 0.450
    paste_badge(u_ctr=0.000, v_ctr=0.450, w_frac=0.118, angle_deg=0.0)

    out_alb = os.path.join(TEX_DIR, f"luuke_tsg_{variant}_alb.png")
    Image.fromarray((clamp01(arr) * 255.0 + 0.5).astype(np.uint8), "RGB").save(out_alb)

    if is_white:
        h = np.where(in_strap, 0.5 + 0.38 * weave, np.where(in_eps, 0.5 + 0.30 * micro, 0.5 + 0.04 * micro))
        save_nrm(os.path.join(TEX_DIR, "luuke_tsg_nrm.png"), h, strength=2.6, out_size=256)
        # Smoothness: satin matte ABS shell (0.48), matte EPS foam (0.08), fabric brow pad (0.10), webbing (0.12), buckle (0.44)
        sm = np.where(in_shell, 0.48, np.where(in_eps, 0.08, np.where(in_pad, 0.10, np.where(in_strap, 0.12, 0.44))))
        ao = np.where(in_eps, 0.52, np.where(in_pad, 0.72, 0.95))
        save_mask(os.path.join(TEX_DIR, "luuke_tsg_mask.png"), np.zeros_like(ao), ao, sm, out_size=256)
    print(f"  [tsg_{variant}] {res}px alb saved")


def helmet_rim_z(th: float) -> float:
    """Authentic low-profile TSG Evolution brow/ear/occipital rim curve in Blender Z!"""
    a = abs(((th + math.pi) % (2.0 * math.pi)) - math.pi)  # 0 front -> pi rear
    if a < 0.78:
        return 1.662 - 0.003 * math.cos(a / 0.78 * math.pi)
    elif a < 1.88:
        t = (a - 0.78) / (1.88 - 0.78)
        return 1.663 + 0.013 * math.sin(t * math.pi) - 0.032 * (t ** 2)
    else:
        t = (a - 1.88) / (math.pi - 1.88)
        return 1.631 - 0.054 * (3 * t * t - 2 * t * t * t)


def helmet_shell_pt(th: float, t_e: float, rad_off: float = 0.0) -> Vector:
    z_rim = helmet_rim_z(th)
    z_top = 1.765 + rad_off
    z = z_rim + (z_top - z_rim) * (math.sin(t_e * math.pi * 0.5) ** 0.88)
    c = math.cos(t_e * math.pi * 0.5)
    base_rx = 0.0915 + 0.0035 * (1.0 - t_e) * max(0.0, 1.0 - abs(math.cos(th)))
    base_ry = 0.1110 + 0.0025 * (1.0 - t_e) * max(0.0, -math.cos(th))
    prof = c ** 0.78
    rx = (base_rx + rad_off) * prof
    ry = (base_ry + rad_off) * prof
    x = math.sin(th) * rx
    y = -math.cos(th) * ry + 0.006
    return Vector((x, y, z))


def _make_stadium_cutter(name: str, center: Vector, normal: Vector, tangent: Vector, half_len: float, half_rad: float, depth: float = 0.035):
    """Create a smooth 20-seg 3D rounded-oval / stadium pill prism aligned along normal for real Boolean vent cutouts!"""
    bm = bmesh.new()
    bitan = normal.cross(tangent).normalized()
    tangent = bitan.cross(normal).normalized()
    # 2D stadium contour: two half-circles of radius half_rad separated by 2*(half_len - half_rad)
    straight = max(0.001, half_len - half_rad)
    ring_2d = []
    n_arc = 8
    for k in range(n_arc + 1):
        a = -math.pi * 0.5 + (k / n_arc) * math.pi
        ring_2d.append((straight + math.cos(a) * half_rad, math.sin(a) * half_rad))
    for k in range(n_arc + 1):
        a = math.pi * 0.5 + (k / n_arc) * math.pi
        ring_2d.append((-straight + math.cos(a) * half_rad, math.sin(a) * half_rad))

    v_in = [bm.verts.new(center - normal * depth + tangent * px + bitan * py) for px, py in ring_2d]
    v_out = [bm.verts.new(center + normal * depth + tangent * px + bitan * py) for px, py in ring_2d]
    n = len(ring_2d)
    for k in range(n):
        kn = (k + 1) % n
        bm.faces.new((v_in[k], v_in[kn], v_out[kn], v_out[k]))
    bm.faces.new(list(reversed(v_in)))
    bm.faces.new(v_out)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def _add_beveled_strap_ribbon(bm, pts, bust_bvh: BVHTree, head_ctr: Vector, half_w: float, thick: float, v0: float, v1: float):
    """Build a crisp flat woven webbing strap with smooth rounded edges."""
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        # Outward normal from bust surface so ribbon lies FLAT against cheek/jaw!
        loc, bnrm, _, _ = bust_bvh.find_nearest(p)
        out = bnrm if (loc is not None and bnrm.dot(p - head_ctr) > 0) else (p - head_ctr).normalized()
        side = tan.cross(out)
        if side.length < 1e-4:
            side = Vector((0, 1, 0))
        side.normalize()
        out = side.cross(tan).normalized()
        p0 = bm.verts.new(p - side * half_w)
        p1 = bm.verts.new(p + side * half_w)
        p2 = bm.verts.new(p + side * half_w + out * thick)
        p3 = bm.verts.new(p - side * half_w + out * thick)
        rings.append((p0, p1, p2, p3, i / max(1, len(pts) - 1)))

    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        u0, u1 = a[4], b[4]
        for k in range(4):
            kn = (k + 1) % 4
            f = bm.faces.new((a[k], a[kn], b[kn], b[k]))
            set_uv(bm, f, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
    # Cap both ends
    set_uv(bm, bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0])), [(0, v0), (1, v0), (1, v1), (0, v1)])
    set_uv(bm, bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3])), [(0, v0), (1, v0), (1, v1), (0, v1)])


def _add_chamfered_box(bm, center: Vector, size: Vector, rot_mat: Matrix, bevel_w: float, v0: float, v1: float):
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0)
    bmesh.ops.scale(b, vec=size, verts=b.verts)
    bmesh.ops.bevel(b, geom=list(b.edges), offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)
    xform = Matrix.Translation(center) @ rot_mat.to_4x4()
    b.transform(xform)
    vmap = {v: bm.verts.new(v.co) for v in b.verts}
    for f in b.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        set_uv(bm, nf, [(0.1 + 0.8 * (k % 2), v0 if k < 2 else v1) for k in range(len(f.verts))])
    b.free()


def build_tsg_helmet(variant: str, bust_bvh: BVHTree):
    """
    Build film-reference TSG Evolution skate/BMX helmet:
      - Smooth 64x20 outer ABS shell + 3.6mm real Solidify wall thickness
      - 12 TRUE 3D BOOLEAN-CUT rounded stadium/oval vent openings!
      - Recessed dark matte EPS foam inner shell + crimson/dark front comfort brow pad
      - BVH surface-hugging flush crimson/black Y-straps + molded Y-dividers + chamfered buckle + loop tail!
    """
    print(f"\n=== [4/7] Sculpting Human_Hat_TSG_Evolution_{variant.title()}.fbx (True 3D Stadium Vents + Flush Straps) ===")
    make_tsg_textures(variant)
    name = f"Human_Hat_TSG_Evolution_{'White' if variant == 'white' else 'Black'}"
    head_ctr = Vector((0.0, 0.006, 1.648))

    # 1. Build smooth outer ABS shell with clean spherical/cylindrical UV0!
    bm_s = bmesh.new()
    N_RAD = 64
    N_EL = 18
    rings = []
    for ei in range(N_EL):
        t_e = (ei / N_EL) * 0.96
        row = []
        v_uv = 0.375 + t_e * 0.605
        for si in range(N_RAD):
            # Map si=0 -> rear (+Y, th=-pi), si=N/2 -> front (-Y, th=0)!
            # So U=0.5 is front center (-Y), U=0.42 is wearer's RIGHT brow (-X, screen-left!)!
            u = si / N_RAD
            th = (u - 0.5) * 2.0 * math.pi
            row.append(bm_s.verts.new(helmet_shell_pt(th, t_e, rad_off=0.0)))
        rings.append((row, v_uv))
    v_top = bm_s.verts.new(Vector((0.0, 0.006, 1.765)))

    for ei in range(N_EL - 1):
        r0, v0 = rings[ei]
        r1, v1 = rings[ei + 1]
        for si in range(N_RAD):
            sn = (si + 1) % N_RAD
            u0 = si / N_RAD
            u1 = (si + 1) / N_RAD
            f = bm_s.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
            set_uv(bm_s, f, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    r_last, v_last = rings[-1]
    for si in range(N_RAD):
        sn = (si + 1) % N_RAD
        u0, u1 = si / N_RAD, (si + 1) / N_RAD
        f = bm_s.faces.new((r_last[si], r_last[sn], v_top))
        set_uv(bm_s, f, [(u0, v_last), (u1, v_last), (0.5 * (u0 + u1), 0.99)])

    bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
    shell_obj = finalize_mesh_obj(name + "_ShellTmp", bm_s, smooth=True)

    # Add real 3.6mm ABS shell thickness (Solidify inward!) so Boolean vents have TRUE 3D beveled inner walls!
    sol = shell_obj.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.0038
    sol.offset = -1.0
    sol.use_rim = True
    bpy.context.view_layer.objects.active = shell_obj
    bpy.ops.object.modifier_apply(modifier=sol.name)

    # 2. Cut 12 TRUE 3D ROUNDED STADIUM / OVAL VENTS via Boolean Difference!
    #    Match TSG Evolution layout (user_ref01 & user_ref02):
    #    - 2 sleek horizontal front-brow stadium vents (outer brow at th=+-52 deg so wearer's-right TSG logo at th=-28 deg is 100% clear!)
    #    - 2 upper-front brow/temple oval vents (th=+-22 deg, higher up at t_e=0.40)
    #    - 2 mid-side horizontal vents (th=+-86 deg, t_e=0.34)
    #    - 2 upper-crown front-ish vents (th=+-40 deg, t_e=0.68)
    #    - 2 upper-crown rear vents (th=+-132 deg, t_e=0.62)
    #    - 2 lower-rear horizontal exhaust vents (th=+-154 deg, t_e=0.28)
    vent_specs = [
        # (theta_deg, t_elev, half_len, half_rad, along_circumference_bool)
        (-54, 0.24, 0.0155, 0.0044, True),   # right-brow horizontal stadium vent (clearly visible in user_ref01!)
        ( 54, 0.24, 0.0155, 0.0044, True),   # left-brow horizontal stadium vent (visible in user_ref02!)
        (-22, 0.44, 0.0135, 0.0044, True),   # front-right upper brow vent
        ( 22, 0.44, 0.0135, 0.0044, True),   # front-left upper brow vent
        (-92, 0.34, 0.0140, 0.0045, True),   # right temple/side vent
        ( 92, 0.34, 0.0140, 0.0045, True),   # left temple/side vent
        (-42, 0.72, 0.0135, 0.0044, False),  # crown front-right vent
        ( 42, 0.72, 0.0135, 0.0044, False),  # crown front-left vent
        (-134, 0.62, 0.0135, 0.0044, False), # crown rear-right vent
        ( 134, 0.62, 0.0135, 0.0044, False), # crown rear-left vent
        (-154, 0.28, 0.0150, 0.0045, True),  # rear lower right exhaust
        ( 154, 0.28, 0.0150, 0.0045, True),  # rear lower left exhaust
    ]

    cutters = []
    for vi, (th_d, te, hlen, hrad, is_horiz) in enumerate(vent_specs):
        th = math.radians(th_d)
        p_c = helmet_shell_pt(th, te, rad_off=0.0)
        p_u = helmet_shell_pt(th + 0.03, te, rad_off=0.0) - helmet_shell_pt(th - 0.03, te, rad_off=0.0)
        p_v = helmet_shell_pt(th, min(0.95, te + 0.03), rad_off=0.0) - helmet_shell_pt(th, max(0.02, te - 0.03), rad_off=0.0)
        nrm = p_u.cross(p_v).normalized()
        if nrm.dot(p_c - head_ctr) < 0:
            nrm = -nrm
        tan = p_u.normalized() if is_horiz else p_v.normalized()
        c_obj = _make_stadium_cutter(f"_VentCut_{vi}", p_c, nrm, tan, hlen, hrad, depth=0.025)
        cutters.append(c_obj)

    # Join all 12 cutters into 1 compound cutter for a single fast clean Boolean difference!
    bpy.ops.object.select_all(action="DESELECT")
    for c in cutters:
        c.select_set(True)
    bpy.context.view_layer.objects.active = cutters[0]
    bpy.ops.object.join()
    compound_cutter = bpy.context.view_layer.objects.active

    bmod = shell_obj.modifiers.new("VentCut", "BOOLEAN")
    bmod.operation = "DIFFERENCE"
    bmod.solver = "FLOAT" if "FLOAT" in [e.identifier for e in bmod.bl_rna.properties["solver"].enum_items] else "EXACT"
    bmod.object = compound_cutter
    bpy.context.view_layer.objects.active = shell_obj
    bpy.ops.object.modifier_apply(modifier=bmod.name)
    bpy.data.objects.remove(compound_cutter, do_unlink=True)

    # Map inner cutout walls & shell interior cleanly into shell/EPS UV so zero stretched UVs around holes!
    bm_cut = bmesh.new()
    bm_cut.from_mesh(shell_obj.data)
    bmesh.ops.triangulate(bm_cut, faces=bm_cut.faces)
    uv_l = bm_cut.loops.layers.uv.verify()
    for f in bm_cut.faces:
        fc = f.calc_center_median()
        # Check if face is part of the outer shell (outward normal pointing away from head_ctr) vs inner vent wall / rim!
        rad_dir = (fc - head_ctr).normalized()
        dot = f.normal.dot(rad_dir)
        # Outer surface faces keep crisp spherical shell UV!
        if dot > 0.45:
            for lp in f.loops:
                p = lp.vert.co
                th = math.atan2(p.x, -(p.y - 0.006))
                u = (th / (2.0 * math.pi)) + 0.5
                z_rim = helmet_rim_z(th)
                tz = max(0.0, min(1.0, (p.z - z_rim) / max(0.02, 1.765 - z_rim)))
                # Inverse of sin(t_e*pi/2)**0.88
                t_e = math.asin(min(1.0, tz ** (1.0 / 0.88))) / (math.pi * 0.5)
                lp[uv_l].uv = (u, 0.375 + t_e * 0.605)
            # Fix U wrap seam (u ~ 0 vs u ~ 1 on same rear triangle)
            us = [lp[uv_l].uv.x for lp in f.loops]
            if max(us) - min(us) > 0.5:
                for lp in f.loops:
                    if lp[uv_l].uv.x < 0.5:
                        lp[uv_l].uv.x += 1.0
        elif dot > -0.35:
            # Vent side wall & bottom rim lip: slightly shaded shell color (clean beveled rim!)
            for lp in f.loops:
                lp[uv_l].uv = (0.50, 0.94) if fc.z > helmet_rim_z(math.atan2(fc.x, -(fc.y - 0.006))) + 0.006 else (0.50, 0.30)
        else:
            # Inner shell face -> dark matte EPS UV band (V in [0.26..0.34])
            for lp in f.loops:
                lp[uv_l].uv = (0.50, 0.30)

    # 3. Recessed Inner Dark Matte EPS Foam Liner Shell + Subtle Crimson/Dark Comfort Brow Pad!
    #    Sits cleanly 4.2mm inside the outer shell so every 3D stadium vent shows deep dark EPS foam behind it!
    N_EPS = 44
    eps_elevs = [0.00, 0.14, 0.32, 0.54, 0.76, 0.94]
    eps_rings = []
    for ei, t_e in enumerate(eps_elevs):
        row = []
        for si in range(N_EPS):
            th = (si / N_EPS) * 2.0 * math.pi
            rad = -0.0046 if ei > 0 else -0.0040
            row.append(bm_cut.verts.new(helmet_shell_pt(th, t_e, rad_off=rad)))
        eps_rings.append(row)
    v_eps_top = bm_cut.verts.new(Vector((0.0, 0.006, 1.760)))
    for ei in range(len(eps_rings) - 1):
        for si in range(N_EPS):
            sn = (si + 1) % N_EPS
            # Outward-facing EPS surface (visible THROUGH the 3D Boolean stadium vents!)
            f_out = bm_cut.faces.new((eps_rings[ei][si], eps_rings[ei][sn], eps_rings[ei + 1][sn], eps_rings[ei + 1][si]))
            set_uv(bm_cut, f_out, [(0.2, 0.26), (0.8, 0.26), (0.8, 0.34), (0.2, 0.34)])
    for si in range(N_EPS):
        sn = (si + 1) % N_EPS
        f_t = bm_cut.faces.new((eps_rings[-1][si], eps_rings[-1][sn], v_eps_top))
        set_uv(bm_cut, f_t, [(0.2, 0.26), (0.8, 0.26), (0.5, 0.34)])

    # Inner bottom comfort rim (crimson brow pad peeking cleanly underneath front rim — BVH-clamped clear of forehead!)
    pad_out = [bm_cut.verts.new(helmet_shell_pt((si / N_EPS) * 2.0 * math.pi, 0.00, rad_off=-0.0038)) for si in range(N_EPS)]
    pad_in = [
        bm_cut.verts.new(project_outside_bvh(helmet_shell_pt((si / N_EPS) * 2.0 * math.pi, 0.025, rad_off=-0.0072), bust_bvh, head_ctr, min_clear=0.0028))
        for si in range(N_EPS)
    ]
    pad_up = [
        bm_cut.verts.new(project_outside_bvh(helmet_shell_pt((si / N_EPS) * 2.0 * math.pi, 0.15, rad_off=-0.0076), bust_bvh, head_ctr, min_clear=0.0028))
        for si in range(N_EPS)
    ]
    for si in range(N_EPS):
        sn = (si + 1) % N_EPS
        th_m = ((si + 0.5) / N_EPS) * 2.0 * math.pi
        a_m = abs(((th_m + math.pi) % (2.0 * math.pi)) - math.pi)
        # Front brow inner pad uses V=[0.18..0.22] (dark crimson on White!), rear liner uses dark EPS V=[0.26..0.33]
        v_lo, v_hi = (0.18, 0.22) if a_m < 1.15 else (0.26, 0.33)
        f1 = bm_cut.faces.new((pad_out[sn], pad_out[si], pad_in[si], pad_in[sn]))
        set_uv(bm_cut, f1, [(0.2, v_lo), (0.8, v_lo), (0.8, v_hi), (0.2, v_hi)])
        f2 = bm_cut.faces.new((pad_in[sn], pad_in[si], pad_up[si], pad_up[sn]))
        set_uv(bm_cut, f2, [(0.2, v_lo), (0.8, v_lo), (0.8, v_hi), (0.2, v_hi)])

    # 4. FLUSH-FITTING BVH-SHRINKWRAPPED WEBBING Y-STRAPS (ZERO FLOATING HOOPS! 1:1 user_ref01!)
    jaw_ctr = Vector((0.0, -0.020, 1.565))

    def hug_bust(pt: Vector, clear: float = 0.0024):
        return project_outside_bvh(pt, bust_bvh, jaw_ctr, min_clear=clear, pull_to_surface=True)

    for sgn in (-1.0, 1.0):
        # Top anchor tucked INSIDE helmet liner above temple -> hugs cheek cleanly IN FRONT of ear -> Y-divider below earlobe!
        y_div = hug_bust(Vector((sgn * 0.068, -0.020, 1.560)), clear=0.0032)
        front_raw = [
            helmet_shell_pt(sgn * math.radians(66), 0.04, rad_off=-0.0085),  # tucked cleanly inside helmet rim!
            hug_bust(Vector((sgn * 0.075, -0.036, 1.635)), clear=0.0026),
            hug_bust(Vector((sgn * 0.074, -0.034, 1.605)), clear=0.0026),
            hug_bust(Vector((sgn * 0.071, -0.028, 1.580)), clear=0.0028),
            y_div,
        ]
        # Rear anchor tucked inside rear helmet liner -> routes cleanly BEHIND ear & UNDER earlobe (ZERO earlobe clip!) -> Y-divider!
        rear_raw = [
            helmet_shell_pt(sgn * math.radians(126), 0.04, rad_off=-0.0085),
            project_outside_bvh(Vector((sgn * 0.077, 0.036, 1.610)), bust_bvh, jaw_ctr, min_clear=0.0040),
            project_outside_bvh(Vector((sgn * 0.077, 0.026, 1.584)), bust_bvh, jaw_ctr, min_clear=0.0040),
            project_outside_bvh(Vector((sgn * 0.075, 0.004, 1.568)), bust_bvh, jaw_ctr, min_clear=0.0038),
            y_div,
        ]
        # Chin strap hugs snugly along jawline & right underneath morphed chin to centered buckle!
        chin_raw = [
            y_div,
            hug_bust(Vector((sgn * 0.060, -0.042, 1.536)), clear=0.0026),
            hug_bust(Vector((sgn * 0.044, -0.060, 1.515)), clear=0.0026),
            hug_bust(Vector((sgn * 0.024, -0.070, 1.502)), clear=0.0028),
            hug_bust(Vector((sgn * 0.009, -0.073, 1.498)), clear=0.0030),
        ]
        _add_beveled_strap_ribbon(bm_cut, front_raw, bust_bvh, jaw_ctr, 0.0058, 0.0017, 0.085, 0.145)
        _add_beveled_strap_ribbon(bm_cut, rear_raw, bust_bvh, jaw_ctr, 0.0058, 0.0017, 0.085, 0.145)
        _add_beveled_strap_ribbon(bm_cut, chin_raw, bust_bvh, jaw_ctr, 0.0062, 0.0019, 0.085, 0.145)

        # Compact molded matte-black plastic Y-divider flush below earlobe
        div_rot = Matrix.Rotation(sgn * math.radians(16), 3, "Z") @ Matrix.Rotation(math.radians(-12), 3, "X")
        _add_chamfered_box(bm_cut, y_div + Vector((sgn * 0.0015, 0.0, 0.0)), Vector((0.0042, 0.014, 0.015)), div_rot, 0.0010, 0.015, 0.055)

    # 5. Sleek Sculpted Chamfered Matte-Black Side-Release Chin Buckle + Folded Looped Strap Tail (user_ref01!)
    buckle_pos = hug_bust(Vector((0.0, -0.073, 1.498)), clear=0.0040)
    b_rot = Matrix.Rotation(math.radians(28), 3, "X")
    # Main buckle body + subtle side release ears
    _add_chamfered_box(bm_cut, buckle_pos, Vector((0.026, 0.0075, 0.0165)), b_rot, 0.0014, 0.015, 0.055)
    _add_chamfered_box(bm_cut, buckle_pos + Vector((0.0, -0.001, 0.0)), Vector((0.018, 0.0090, 0.0120)), b_rot, 0.0012, 0.015, 0.055)

    # Iconic short folded crimson-red U-loop strap tail hanging cleanly beneath chin (user_ref01!)
    loop_x = 0.005
    tail_pts = [
        buckle_pos + Vector((loop_x, -0.001, -0.004)),
        buckle_pos + Vector((loop_x + 0.001, -0.004, -0.018)),
        buckle_pos + Vector((loop_x, -0.005, -0.032)),
        buckle_pos + Vector((loop_x - 0.002, -0.001, -0.035)),
        buckle_pos + Vector((loop_x - 0.002,  0.002, -0.020)),
        buckle_pos + Vector((loop_x - 0.001,  0.001, -0.006)),
    ]
    _add_beveled_strap_ribbon(bm_cut, tail_pts, bust_bvh, jaw_ctr, 0.0052, 0.0016, 0.085, 0.145)

    # Clean up temporary shell object & finalize single merged helmet mesh
    bpy.data.objects.remove(shell_obj, do_unlink=True)
    helmet_obj = finalize_mesh_obj(name, bm_cut, smooth=True)
    n_verts = len(helmet_obj.data.vertices)
    print(f"  [tsg_{variant}] Final helmet verts={n_verts} (limit 10,000)")
    assert n_verts <= 9900, f"TSG helmet vertex count {n_verts} exceeds safe limit!"
    export_head_local_fbx(helmet_obj, os.path.join(FBX_DIR, f"{name}.fbx"))
    return helmet_obj


# =============================================================================
# 8. PART E: SLEEK DARK RECTANGULAR-PANTO OPTICAL GLASSES (1:1 user_ref01!)
# =============================================================================
def make_glasses_textures():
    res = 128
    rng = np.random.default_rng(790)
    grain = rng.normal(0.0, 0.008, (res, res, 1)).astype(np.float32)
    # Sleek satin dark gunmetal / charcoal frame matching user_ref01!
    alb = np.broadcast_to(np.array([0.095, 0.098, 0.110], dtype=np.float32)[None, None, :], (res, res, 3)) + grain
    metal = np.full((res, res), 0.85, dtype=np.float32)
    ao = np.full((res, res), 0.96, dtype=np.float32)
    smooth = np.full((res, res), 0.62, dtype=np.float32)
    nrm = np.full((res, res), 0.5, dtype=np.float32)

    save_alb(os.path.join(TEX_DIR, "luuke_glasses_alb.png"), alb, out_size=128)
    save_nrm(os.path.join(TEX_DIR, "luuke_glasses_nrm.png"), nrm, strength=0.5, out_size=128)
    save_mask(os.path.join(TEX_DIR, "luuke_glasses_mask.png"), metal, ao, smooth, out_size=128)
    print("  [glasses] 128 alb / 128 nrm / 128 mask saved")


def _add_chamfered_tube(bm, pts, half_w: float, half_h: float, closed: bool = False):
    """8-sided beveled rectangular optical frame cross-section (sleek modern metal rim, NOT round pipe!)."""
    n_p = len(pts)
    rings = []
    # 8-point chamfered rectangle profile
    c = 0.62
    prof = [
        ( half_w,  half_h * c), ( half_w * c,  half_h),
        (-half_w * c,  half_h), (-half_w,  half_h * c),
        (-half_w, -half_h * c), (-half_w * c, -half_h),
        ( half_w * c, -half_h), ( half_w, -half_h * c),
    ]
    for i, p in enumerate(pts):
        if closed:
            tan = (pts[(i + 1) % n_p] - pts[(i - 1) % n_p]).normalized()
        elif i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == n_p - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        # Keep frame width aligned along local forward (-Y) so bevel looks clean on face
        ref = Vector((0, -1, 0)) if abs(tan.y) < 0.85 else Vector((0, 0, 1))
        ax_d = ref - tan * ref.dot(tan)
        ax_d.normalize()
        ax_f = tan.cross(ax_d).normalized()
        row = [bm.verts.new(p + ax_d * px + ax_f * py) for px, py in prof]
        rings.append(row)

    n_seg = n_p if closed else n_p - 1
    for i in range(n_seg):
        r0 = rings[i]
        r1 = rings[(i + 1) % n_p]
        for k in range(8):
            kn = (k + 1) % 8
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            set_uv(bm, f, [(0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.2, 0.8)])
    if not closed:
        set_uv(bm, bm.faces.new(list(reversed(rings[0]))), [(0.5, 0.5)] * 8)
        set_uv(bm, bm.faces.new(rings[-1]), [(0.5, 0.5)] * 8)


def build_luuke_glasses(bust_bvh: BVHTree):
    """
    Build sleek thin dark charcoal/gunmetal rectangular-panto optical frames matched 1:1 to user_ref01:
      - Sleek 46.0 mm x 25.6 mm rounded-rectangular optical lenses (1.80:1 aspect — NOT circular Harry Potter hoops!)
      - Flatter subtly arched brow bar, clean rounded lower corners, delicate 1.9mm chamfered rim
      - Precision nose bridge + nose pad arms + silicone nose pads sitting flush on morphed nose bridge
      - End-piece hinge lugs + slender straight temples tucking neatly behind morphed ears!
    """
    print("\n=== [5/7] Sculpting Human_Eyewear_Luuke_Glasses_Black.fbx (1:1 user_ref01 Rectangular-Panto) ===")
    make_glasses_textures()
    bm = bmesh.new()

    # Exact morphed nose bridge & eye alignment (Blender Z-up, -Y forward)
    # Morphed eyes at (x=+-0.0350, z=1.637), nose bridge front at (0, -0.108, 1.637)
    lens_cx = 0.0342
    lens_cy = -0.1155
    lens_cz = 1.6355
    half_w = 0.0230   # 46 mm lens width
    half_h = 0.0128   # 25.6 mm lens height (sleek rectangular-panto 1.80:1 ratio matching user_ref01!)

    def rim_pt(sgn: float, ang: float) -> Vector:
        # Superellipse rectangular-panto: flatter straight top brow bar, softly rounded lower corners
        ca, sa = math.cos(ang), math.sin(ang)
        # Smaller exponent -> crisper rounded rectangle!
        ex_x = 0.56 if sa >= 0.0 else 0.68
        ex_z = 0.52 if sa >= 0.0 else 0.68
        lx = math.copysign(abs(ca) ** ex_x, ca) * half_w
        lz = math.copysign(abs(sa) ** ex_z, sa) * half_h
        # Slight upward outer wing tilt & subtle lower-inner nasal taper (authentic optical design!)
        if sgn * lx > 0 and sa > 0:
            lz += 0.0012 * (abs(lx) / half_w)
        if sgn * lx < 0 and sa < 0:
            lz += 0.0014 * (abs(lx) / half_w)
        wx = sgn * lens_cx + lx
        # Gentle anatomical pantoscopic tilt (top slightly forward, bottom slightly tucked) + face wrap!
        wy = lens_cy + 0.011 * (max(0.0, abs(wx) - 0.010) / 0.050) ** 1.7 + lz * 0.14
        wz = lens_cz + lz
        return Vector((wx, wy, wz))

    N_LOOP = 36
    for sgn in (-1.0, 1.0):
        pts = [rim_pt(sgn, (i / N_LOOP) * 2.0 * math.pi) for i in range(N_LOOP)]
        _add_chamfered_tube(bm, pts, half_w=0.00105, half_h=0.00095, closed=True)

        # Crisp rectangular end-piece hinge lug at upper-outer corner
        h_ang = math.radians(18) if sgn > 0 else math.radians(162)
        h0 = rim_pt(sgn, h_ang)
        h1 = Vector((sgn * 0.0625, h0.y + 0.0055, h0.z + 0.0005))
        _add_chamfered_tube(bm, [h0, h1], half_w=0.0014, half_h=0.0015, closed=False)

        # Slender straight flat-beveled temple arm tucking neatly over morphed ear!
        arm_pts = [
            h1,
            Vector((sgn * 0.0685, -0.090, 1.6445)),
            Vector((sgn * 0.0750, -0.055, 1.6495)),
            Vector((sgn * 0.0785, -0.020, 1.6525)),
            Vector((sgn * 0.0785,  0.006, 1.6505)),
            Vector((sgn * 0.0760,  0.024, 1.6390)),
            Vector((sgn * 0.0725,  0.034, 1.6220)),
        ]
        # Ensure temple arm clears morphed head temples cleanly (min 2.2 mm)
        head_c = Vector((0.0, -0.010, 1.645))
        arm_clean = [arm_pts[0]] + [project_outside_bvh(p, bust_bvh, head_c, min_clear=0.0022) for p in arm_pts[1:]]
        _add_chamfered_tube(bm, arm_clean, half_w=0.00095, half_h=0.00145, closed=False)

        # Delicate short nose-pad arm tucked cleanly behind upper nasal rim (never dangling inside lens!)
        pad_start = rim_pt(sgn, math.radians(156) if sgn > 0 else math.radians(24))
        pad_target = project_outside_bvh(Vector((sgn * 0.0075, -0.109, 1.637)), bust_bvh, Vector((0, -0.095, 1.637)), min_clear=0.0014, pull_to_surface=True)
        _add_chamfered_tube(bm, [pad_start, pad_target], half_w=0.00042, half_h=0.00042, closed=False)
        _add_chamfered_box(bm, pad_target, Vector((0.0014, 0.0038, 0.0058)), Matrix.Identity(3), 0.0004, 0.2, 0.8)

    # Clean slim arched metal nose bridge connecting upper-inner rims!
    b_l = rim_pt(-1.0, math.radians(22))
    b_r = rim_pt( 1.0, math.radians(158))
    b_mid = Vector((0.0, min(b_l.y, b_r.y) - 0.0022, 0.5 * (b_l.z + b_r.z) + 0.0015))
    # Guarantee nose bridge clears morphed nasal bridge by at least 2.5 mm!
    b_mid = project_outside_bvh(b_mid, bust_bvh, Vector((0, -0.090, 1.638)), min_clear=0.0025)
    bridge_pts = [
        b_l,
        b_l.lerp(b_mid, 0.5) + Vector((0, -0.0008, 0.0008)),
        b_mid,
        b_r.lerp(b_mid, 0.5) + Vector((0, -0.0008, 0.0008)),
        b_r,
    ]
    _add_chamfered_tube(bm, bridge_pts, half_w=0.0010, half_h=0.0010, closed=False)

    glasses_obj = finalize_mesh_obj("Human_Eyewear_Luuke_Glasses_Black", bm, smooth=True)
    n_verts = len(glasses_obj.data.vertices)
    print(f"  [glasses] Final verts={n_verts} (limit 5,000)")
    assert n_verts <= 4900, f"Glasses vertex count {n_verts} exceeds limit!"
    export_head_local_fbx(glasses_obj, os.path.join(FBX_DIR, "Human_Eyewear_Luuke_Glasses_Black.fbx"))
    return glasses_obj


# =============================================================================
# 9. PART F: TAILORED V-NECK WHITE SHIRT + ZERO BACK-SHOULDER CLIPPING!
# =============================================================================
def build_luuke_shirt_and_textures():
    """
    Tailor Culling_Shirt.fbx directly in Blender 5.3 preserving its exact Character_Reference rig & skin weights:
      - Smooth open deep scoop-V front neckline matching user_ref01 & user_ref02 (zero crumpled inner collar!)
      - Proper athletic waist/hip length (hem rests cleanly around Z=0.952 overlapping jeans top Z=0.987
        while cleanly exposing the black leather belt & silver buckle at Z=0.918..0.954!)
      - Smooth C1 analytic back-shoulder clearance + zero upward shoulder-peak spikes!
      - Lower hem clears Human_Pants_Punch_WC waistband cleanly so zero pants-through-shirt z-fighting occurs!
    """
    print("\n=== [6/7] Sculpting Human_Shirt_Luuke_VNeck_White.fbx + Cotton PBR ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Human_Pants_Punch_WC.fbx"))
    pants_ref = [o for o in bpy.data.objects if o.type == "MESH"][0]
    pants_bvh = build_world_bvh(pants_ref)

    prev = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Culling_Shirt.fbx"))
    new_objs = [o for o in bpy.data.objects if o not in prev]
    shirt_arm = [o for o in new_objs if o.type == "ARMATURE"][0]
    shirt_obj = [o for o in new_objs if o.type == "MESH"][0]

    # Remove helper pants objects so only shirt + its rig remain for clean export
    for o in list(bpy.data.objects):
        if o not in new_objs:
            bpy.data.objects.remove(o, do_unlink=True)

    me = shirt_obj.data
    mw = shirt_obj.matrix_world
    mw_inv = mw.inverted()

    # 1. Sculpt smooth scoop-V neck, athletic waist hem (Z~0.952), slim torso, smooth rear scapula clearance!
    for v in me.vertices:
        p = mw @ v.co
        x, y, z = p.x, p.y, p.z
        ax = abs(x)

        # (a) Smooth open scoop-V front neckline (matching user_ref01 & user_ref02!)
        #     Broad vertical transition [1.26..1.435] + gentle forward (-Y) lift over sternum curve -> ZERO crease or dark fold!
        if y < 0.015 and z > 1.26 and ax < 0.115:
            fw = sstep_f(0.015, -0.020, y)
            nx_v = ax / 0.115
            v_prof = max(0.0, 1.0 - nx_v) ** 1.35
            zw = sstep_f(1.26, 1.405, z)
            w = fw * v_prof * zw
            p.z -= 0.044 * w
            # Follow the sternum outward (-Y) so the lowered V-collar glides smoothly 5mm OUTSIDE chest skin!
            p.y -= 0.013 * w

        # (b) Shorten overly long thigh-length tent (Z=0.749 -> Z=0.954 clean straight athletic waist drape — ZERO bell flare!)
        if z < 1.26:
            t_low = sstep_f(1.26, 0.749, z)
            p.z += 0.205 * (t_low ** 1.12)
            # Monotone straight-athletic torso taper (keeps hem neat & straight like user_ref02, NOT flaring out like a skirt!)
            if ax < 0.24:
                taper_m = sstep_f(1.26, 0.96, p.z)
                p.x *= (1.0 - 0.068 * taper_m)
                p.y = 0.042 + (p.y - 0.042) * (1.0 - 0.055 * taper_m)

        # (c) Smooth C1 analytic rear-scapula & upper-trapezius clearance (ZERO right back-shoulder poke-through!)
        if p.y > 0.010 and 1.10 < p.z < 1.472 and ax < 0.25:
            back_w = (
                sstep_f(0.010, 0.075, p.y)
                * sstep_f(1.10, 1.24, p.z)
                * (1.0 - sstep_f(1.425, 1.472, p.z))
                * (1.0 - sstep_f(0.16, 0.25, ax))
            )
            p.y += 0.0095 * back_w
            # Gentle upper-back trapezius lift (+5.5mm) right where back shoulder curves over collarbone
            trap_w = (
                sstep_f(0.015, 0.065, p.y)
                * sstep_f(1.34, 1.40, p.z)
                * (1.0 - sstep_f(1.455, 1.475, p.z))
                * sstep_f(0.055, 0.105, ax)
                * (1.0 - sstep_f(0.19, 0.25, ax))
            )
            p.z += 0.0055 * trap_w
            p.y += 0.0040 * trap_w

        # (d) Gentle clearance ONLY if hem dips strictly inside jeans top waistband (min 2.5mm — never creates bell flare!)
        if p.z < 0.988 and ax < 0.20:
            loc, bnrm, _, _ = pants_bvh.find_nearest(p)
            if loc is not None:
                rad = Vector((p.x, p.y - 0.045, 0.0))
                if rad.length > 0.03:
                    rdir = rad.normalized()
                    if bnrm.x * rdir.x + bnrm.y * rdir.y < 0:
                        bnrm = -bnrm
                    horiz_n = Vector((bnrm.x, bnrm.y, 0.0))
                    if horiz_n.length > 1e-4:
                        horiz_n.normalize()
                        sd = (p.x - loc.x) * horiz_n.x + (p.y - loc.y) * horiz_n.y
                        if sd < 0.0025:
                            push = (0.0025 - sd) * sstep_f(0.988, 0.960, p.z)
                            p.x += horiz_n.x * push
                            p.y += horiz_n.y * push

        v.co = mw_inv @ p

    # Recalculate clean smooth outward normals so V-neck & hem shade cleanly in HDRP
    bm_sh = bmesh.new()
    bm_sh.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm_sh, faces=bm_sh.faces)
    bm_sh.to_mesh(me)
    bm_sh.free()
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True

    # Rasterize exact tailored shirt UV maps for cotton rib-knit collar & hem stitch!
    res = 1024
    xyz, nrm, mask = rasterize_mesh_uv_maps(shirt_obj, res=res)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]

    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    weave = 0.5 + 0.22 * np.sin(xx * 1.65) * np.sin(yy * 1.65) + 0.28 * periodic_fbm(res, [(64, 64), (128, 128)], [0.6, 0.4], 203)
    fold_n = fbm_3d(xyz, 12.0, 3, 208)

    # Crisp bright-white athletic cotton (natural clean white, never muddy grey!)
    col = np.broadcast_to(np.array([0.920, 0.917, 0.904], dtype=np.float32)[None, None, :], (res, res, 3)).copy()
    col *= (0.950 + 0.070 * fold_n[..., None])

    # Crisp rib-knit V-neck collar band (~14mm wide following the sculpted V-neck curve!)
    vneck_y = 1.344 + 0.068 * np.clip(np.abs(x) / 0.112, 0.0, 1.0) ** 1.35
    front_collar = (z > 0.01) & (y >= vneck_y - 0.006) & (y <= vneck_y + 0.016) & (np.abs(x) < 0.118)
    back_collar = (z <= 0.01) & (y >= 1.430) & (np.abs(x) < 0.118)
    collar_band = (front_collar | back_collar) & mask
    rib_grooves = 0.5 + 0.5 * np.sin(x * 780.0 + z * 420.0)
    collar_seam = np.exp(-(((y - (vneck_y - 0.002)) / 0.0022) ** 2)) * (z > 0.01) * (np.abs(x) < 0.118)
    col *= (1.0 - 0.045 * collar_seam[..., None])

    # Twin-needle bottom hem stitch around Y ~ 0.964
    hem_st = np.exp(-(((y - 0.964) / 0.0025) ** 2))
    col *= (1.0 - 0.055 * hem_st[..., None])

    ao = clamp01(0.84 + 0.16 * fold_n - 0.08 * collar_seam - 0.05 * hem_st)
    smooth = np.full((res, res), 0.10, dtype=np.float32)
    metal = np.zeros((res, res), dtype=np.float32)
    h_nrm = np.where(collar_band, 0.5 * weave + 0.5 * rib_grooves, 0.72 * weave + 0.28 * fold_n)

    save_alb(os.path.join(TEX_DIR, "luuke_shirt_alb.png"), col, mask, out_size=512)
    save_nrm(os.path.join(TEX_DIR, "luuke_shirt_nrm.png"), h_nrm, strength=2.8, out_size=256)
    save_mask(os.path.join(TEX_DIR, "luuke_shirt_mask.png"), metal, ao, smooth, out_size=256)

    # Export tailored skinned shirt FBX with its exact official Character_Reference armature!
    shirt_obj.name = "Human_Shirt_Luuke_VNeck_White"
    bpy.ops.object.select_all(action="DESELECT")
    shirt_arm.select_set(True)
    shirt_obj.select_set(True)
    bpy.context.view_layer.objects.active = shirt_arm
    out_shirt_fbx = os.path.join(FBX_DIR, "Human_Shirt_Luuke_VNeck_White.fbx")
    bpy.ops.export_scene.fbx(
        filepath=out_shirt_fbx,
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=False,
        add_leaf_bones=False,
        use_armature_deform_only=False,
        mesh_smooth_type="FACE",
    )
    print(f"  [shirt] Exported {os.path.basename(out_shirt_fbx)} ({os.path.getsize(out_shirt_fbx):,} bytes, verts={len(me.vertices)})")


# =============================================================================
# 10. PART G: SLIM ASH-GREY DENIM JEANS + 3D SCULPTED BLACK BELT & SILVER BUCKLE
#     + CLEAN BLACK SKATE SHOES WITH CRISP WHITE MIDSOLE & HEEL STRIPE
# =============================================================================
def build_luuke_pants_and_shoes():
    """
    1) Patch official Human_Pants_Punch_WC.fbx ASCII vertices & normals (100% original SDK rig/weights!):
       - Sculpt crisp 3D raised black leather belt band (Z=0.928..0.964, +4.2mm relief)
       - Sculpt 3D raised brushed-silver buckle at front center (+6.5mm relief)
       - Sculpt 5 proud grey denim belt loops crossing cleanly over the belt (+2.2mm extra relief!)
       - Gently tailor baggy thighs/calves into Luuke's slim-fit ash-grey jeans (user_ref02 & user_ref03!)
       - Paint washed light-ash-grey denim PBR maps with rear patch pockets, yoke, front pockets, fly & stitching!
    2) Paint clean matte-black suede low-top skate shoes (Dak_Shoes.fbx) with ZERO camo noise,
       crisp bright-white vulcanized midsole + white rear heel accent stripe (user_ref02 & user_ref03!)
    """
    print("\n=== [7/7] Sculpting Human_Pants_Luuke_Jeans_Grey.fbx + Ash-Grey Denim & Clean Shoes PBR ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src_pants = os.path.join(SDK_HUMAN, "Human_Pants_Punch_WC.fbx")
    bpy.ops.wm.fbx_import(filepath=src_pants)
    pants = [o for o in bpy.data.objects if o.type == "MESH"][0]
    me = pants.data
    mw = pants.matrix_world
    mw_inv = mw.inverted()

    # Compute leg centerlines per Z slice for clean slim-fit tapering without distorting A-pose bind rig!
    world_pts = [mw @ v.co for v in me.vertices]
    waist_pts = [p for p in world_pts if 0.92 <= p.z <= 0.97]
    w_cx = sum(p.x for p in waist_pts) / len(waist_pts)
    w_cy = sum(p.y for p in waist_pts) / len(waist_pts)

    # Belt loop azimuth angles (0 = +X left, pi/2 = +Y rear, pi = -X right, -pi/2 = -Y front)
    loop_angles_deg = [-52, 20, 90, 160, 232]  # 2 front-side, 2 rear-side, 1 center-rear (user_ref03!)

    local_verts = []
    for i, p0 in enumerate(world_pts):
        p = p0.copy()
        x, y, z = p.x, p.y, p.z

        # (a) Gently slim baggy upper thigh/knee ONLY (z > 0.40) AND expand lower shin/ankle cuff (+6.5mm)
        #     so ZERO shin or ankle skin can EVER poke through in front, 3/4, or back close-ups!
        if 0.06 < z < 0.80 and abs(x) > 0.015:
            # Leg axis moves smoothly from Hips (+-0.097, 0.047, 0.89) to Foot (+-0.171, 0.083, 0.058)
            t_leg = max(0.0, min(1.0, (0.89 - z) / 0.83))
            axis_x = math.copysign(0.097 + 0.074 * t_leg, x)
            axis_y = 0.047 + 0.036 * t_leg
            if z >= 0.42:
                # Subtle 4.8% slimming on baggy upper/mid thighs only
                t_th = (z - 0.42) / 0.38
                slim_w = 0.048 * math.sin(t_th * math.pi)
                p.x = axis_x + (p.x - axis_x) * (1.0 - slim_w)
                p.y = axis_y + (p.y - axis_y) * (1.0 - slim_w)
            else:
                # Smooth outward radial clearance (+6.5mm) along lower shin & ankle cuff -> ZERO shin skin clipping!
                rad_leg = Vector((p.x - axis_x, p.y - axis_y, 0.0))
                if rad_leg.length > 0.015:
                    rdir = rad_leg.normalized()
                    clr_w = sstep_f(0.42, 0.28, z) * sstep_f(0.055, 0.11, z)
                    p.x += rdir.x * (0.0065 * clr_w)
                    p.y += rdir.y * (0.0065 * clr_w)

        # (b) Sculpt REAL 3D raised black leather belt + silver buckle + 5 belt loops on dense waistband!
        #     Placed cleanly at Z=0.916..0.952 right beneath the tailored athletic tee hem (Z~0.952) so belt & buckle are clearly visible!
        if 0.908 <= z <= 0.964:
            rad_v = Vector((x - w_cx, y - w_cy, 0.0))
            if rad_v.length > 0.03:
                out_xy = rad_v.normalized()
                ang_d = math.degrees(math.atan2(y - w_cy, x - w_cx))
                # Belt strap vertical profile (Z in [0.918..0.952], crisp beveled edges)
                belt_z = sstep_f(0.914, 0.921, z) * (1.0 - sstep_f(0.949, 0.956, z))
                disp = 0.0044 * belt_z
                # Front center rectangular silver buckle (front = -Y -> ang ~ -90 deg, |x| < 0.026)
                if y < w_cy - 0.04:
                    bk_x = 1.0 - sstep_f(0.020, 0.028, abs(x - w_cx))
                    bk_z = sstep_f(0.912, 0.919, z) * (1.0 - sstep_f(0.951, 0.958, z))
                    disp = max(disp, 0.0070 * bk_x * bk_z)
                # 5 raised grey denim belt loops crossing cleanly over the belt!
                for ld in loop_angles_deg:
                    da = abs(((ang_d - ld + 180.0) % 360.0) - 180.0)
                    if da < 6.0:
                        lw = (1.0 - sstep_f(2.2, 5.5, da)) * sstep_f(0.909, 0.915, z) * (1.0 - sstep_f(0.954, 0.961, z))
                        disp += 0.0024 * lw
                p.x += out_xy.x * disp
                p.y += out_xy.y * disp

        lp = mw_inv @ p
        me.vertices[i].co = lp
        local_verts.append(lp)

    me.update()
    pvn = compute_smooth_local_poly_normals(pants)
    out_pants_fbx = os.path.join(FBX_DIR, "Human_Pants_Luuke_Jeans_Grey.fbx")
    patch_ascii_fbx(src_pants, out_pants_fbx, local_verts, pvn)

    # Rasterize morphed pants UV maps directly at 1024px -> downscale to crisp 512 alb / 256 nrm / 256 mask!
    res = 1024
    xyz, nrm, mask = rasterize_mesh_uv_maps(pants, res=res)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]

    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    twill = 0.5 + 0.28 * np.sin((xx + yy) * 1.35) + 0.22 * periodic_fbm(res, [(64, 64), (128, 128)], [0.6, 0.4], 204)
    fold_ao = fbm_3d(xyz, 12.0, 3, 211)
    grain_d = fbm_3d(xyz, 28.0, 2, 223)

    # Authentic washed light-ash-grey slim denim matching user_ref02 & user_ref03!
    col = np.broadcast_to(np.array([0.575, 0.582, 0.592], dtype=np.float32)[None, None, :], (res, res, 3)).copy()
    # Natural washed thigh/knee fade & subtle ankle stacking shading
    thigh_fade = np.exp(-(((y - 0.56) / 0.22) ** 2)) * smoothstep(0.15, 0.75, nz)
    seat_fade = np.exp(-(((y - 0.79) / 0.10) ** 2)) * smoothstep(-0.20, -0.75, nz) * 0.65
    col *= (0.90 + 0.14 * fold_ao[..., None] + 0.08 * (thigh_fade + seat_fade)[..., None] + 0.05 * (grain_d[..., None] - 0.5))

    # Crisp denim construction details in 3D space:
    # 1. Rear yoke V-seam + 2 classic stitched denim rear patch pockets (clearly visible in user_ref03!)
    is_back = (nz < -0.25) & mask
    yoke_y = 0.895 - 0.024 * (1.0 - np.clip(np.abs(x) / 0.14, 0.0, 1.0))
    yoke_seam = np.exp(-(((y - yoke_y) / 0.0030) ** 2)) * is_back
    # Rear pockets centered at |x| ~ 0.072, y in [0.755..0.865]
    pk_dx = np.abs(np.abs(x) - 0.074)
    pk_top = np.abs(y - 0.862)
    pk_bot = np.abs(y - (0.758 + 0.022 * np.clip(pk_dx / 0.050, 0.0, 1.0)))
    in_rpk = is_back & (pk_dx <= 0.050) & (y <= 0.864) & (y >= 0.756 + 0.022 * np.clip(pk_dx / 0.050, 0.0, 1.0))
    rpk_edge = is_back & (
        ((pk_dx <= 0.051) & (pk_top < 0.004))
        | ((pk_dx <= 0.051) & (pk_bot < 0.004))
        | ((np.abs(pk_dx - 0.049) < 0.004) & (y >= 0.775) & (y <= 0.864))
    )
    # 2. Front fly J-stitch & front scoop pockets
    is_front = (nz > 0.25) & mask
    fly_seam = is_front & (np.abs(x + 0.015) < 0.0035) & (y >= 0.790) & (y <= 0.925)
    f_scoop = is_front & (np.abs((y - 0.855) - 1.35 * (np.abs(x) - 0.085)) < 0.0045) & (np.abs(x) > 0.075) & (y < 0.925) & (y > 0.825)
    # 3. Side felled outseam & ankle hem double-stitch
    outseam = (np.abs(nx) > 0.72) & (np.abs(z + 0.045) < 0.008) & mask
    ankle_hem = np.exp(-(((y - 0.072) / 0.0045) ** 2)) * mask.astype(np.float32)

    seam_darken = clamp01(yoke_seam * 0.65 + rpk_edge.astype(np.float32) * 0.75 + fly_seam.astype(np.float32) * 0.65 + f_scoop.astype(np.float32) * 0.65 + outseam.astype(np.float32) * 0.40)
    col *= (1.0 - 0.18 * seam_darken[..., None] - 0.12 * ankle_hem[..., None])
    # Slightly darker inner shade along pocket tops
    col *= (1.0 - 0.035 * in_rpk.astype(np.float32)[..., None])

    # 4. BLACK LEATHER BELT + BRUSHED SILVER BUCKLE + 5 ASH-GREY DENIM BELT LOOPS!
    # Convert Unity (x, z) back to Blender (x_b = -x, y_b = -z) to match sculpted 3D loop angles exactly!
    ang_b = np.degrees(np.arctan2(-z - w_cy, -x - w_cx))
    belt_m = (y >= 0.916) & (y <= 0.954) & mask
    buckle_m = (y >= 0.913) & (y <= 0.957) & (np.abs(-x - w_cx) < 0.026) & (nz > 0.45) & mask
    loop_m = np.zeros((res, res), dtype=bool)
    for ld in loop_angles_deg:
        da = np.abs(((ang_b - ld + 180.0) % 360.0) - 180.0)
        loop_m |= (da < 3.8) & (y >= 0.910) & (y <= 0.960) & mask

    leather_col = np.array([0.055, 0.055, 0.060], dtype=np.float32)[None, None, :] * (0.90 + 0.20 * grain_d[..., None])
    silver_col = np.array([0.78, 0.80, 0.83], dtype=np.float32)[None, None, :]
    loop_col = np.array([0.555, 0.562, 0.572], dtype=np.float32)[None, None, :] * (0.92 + 0.12 * fold_ao[..., None])

    col = np.where(belt_m[..., None], leather_col, col)
    col = np.where(buckle_m[..., None], silver_col, col)
    col = np.where(loop_m[..., None], loop_col, col)

    # Normal height relief for twill + seams + belt edges
    h_pants = np.where(belt_m & ~loop_m, 0.5 + 0.12 * grain_d, twill + 0.30 * seam_darken)
    ao = clamp01(0.78 + 0.22 * fold_ao - 0.12 * np.clip(-ny, 0.0, 1.0) - 0.14 * seam_darken)
    smooth = np.where(belt_m & ~loop_m, 0.42, 0.13).astype(np.float32)
    smooth = np.where(buckle_m, 0.80, smooth)
    metal = np.where(buckle_m, 0.94, 0.0).astype(np.float32)

    save_alb(os.path.join(TEX_DIR, "luuke_pants_alb.png"), col, mask, out_size=512)
    save_nrm(os.path.join(TEX_DIR, "luuke_pants_nrm.png"), h_pants, strength=3.4, out_size=256)
    save_mask(os.path.join(TEX_DIR, "luuke_pants_mask.png"), metal, ao, smooth, out_size=256)
    print("  [pants] 3D belt + ash-grey denim FBX & 512/256/256 maps saved")

    # -------------------------------------------------------------------------
    # CLEAN MATTE BLACK LOW-TOP SKATE SHOES + CRISP WHITE MIDSOLE & HEEL STRIPE
    # -------------------------------------------------------------------------
    sres = 512
    sxyz, snrm, smask = load_shared_uv_maps("dak_shoes", sres)
    sx, sy, sz = sxyz[..., 0], sxyz[..., 1], sxyz[..., 2]
    snx, sny, snz = snrm[..., 0], snrm[..., 1], snrm[..., 2]

    # Ultra-fine subtle suede micro-grain (ZERO ugly blotchy camouflage noise!)
    micro_suede = periodic_fbm(sres, [(192, 192), (384, 384)], [0.55, 0.45], 205)

    # Exact 3D sole height split on Dak_Shoes.fbx:
    is_sole = sy < 0.0255
    is_foxing_line = (sy >= 0.0232) & (sy <= 0.0260)
    is_outsole_bot = sy < 0.0050

    # Clean deep matte black suede/canvas upper!
    scol = np.broadcast_to(np.array([0.058, 0.060, 0.065], dtype=np.float32)[None, None, :], (sres, sres, 3)).copy()
    scol *= (0.93 + 0.14 * micro_suede[..., None])  # gentle realistic suede nap, NEVER blotchy!

    # Crisp clean bright-white vulcanized midsole / foxing + dark pinstripe + dark charcoal outsole!
    scol = np.where(is_sole[..., None], np.array([0.905, 0.902, 0.888], dtype=np.float32)[None, None, :], scol)
    scol = np.where(is_foxing_line[..., None], np.array([0.095, 0.098, 0.105], dtype=np.float32)[None, None, :], scol)
    scol = np.where(is_outsole_bot[..., None], np.array([0.18, 0.16, 0.15], dtype=np.float32)[None, None, :], scol)

    # Crisp white rear heel accent stripe matching user_ref03!
    heel_stripe = (snz < -0.58) & (sy >= 0.044) & (sy <= 0.056) & smask
    scol = np.where(heel_stripe[..., None], np.array([0.89, 0.89, 0.87], dtype=np.float32)[None, None, :], scol)

    # Subtle clean dark-silver lace eyelets & clean toe/quarter double stitching
    s_yy, s_xx = np.mgrid[0:sres, 0:sres].astype(np.float32)
    su = s_xx / sres
    sv = 1.0 - s_yy / sres
    # In dak_shoes_uvwire.png, laces occupy vertical bars in the lower middle (V < 0.46, U in [0.16..0.84])
    is_lace_uv = (sv < 0.47) & (su > 0.15) & (su < 0.85) & smask
    lace_weave = 0.5 + 0.5 * np.sin(s_yy * 2.2) * np.sin(s_xx * 1.4)
    scol = np.where(is_lace_uv[..., None], np.array([0.048, 0.050, 0.055], dtype=np.float32)[None, None, :] * (0.90 + 0.20 * lace_weave[..., None]), scol)

    # Subtle clean white quarter stitch line near midfoot (adds high-craft skate-shoe detail!)
    q_stitch = (np.abs(snx) > 0.45) & (np.abs((sz - 0.095) - (sy - 0.030) * 0.85) < 0.0018) & (sy > 0.028) & (sy < 0.082) & smask
    scol = np.where(q_stitch[..., None], np.array([0.28, 0.28, 0.30], dtype=np.float32)[None, None, :], scol)

    s_ao = clamp01(0.80 + 0.20 * smoothstep(0.0, 0.055, sy))
    s_smooth = np.where(is_sole, 0.30, np.where(heel_stripe, 0.36, 0.13)).astype(np.float32)
    s_metal = np.zeros((sres, sres), dtype=np.float32)
    s_h = np.where(is_sole, 0.5 + 0.05 * micro_suede, np.where(is_lace_uv, 0.5 + 0.30 * lace_weave, 0.5 + 0.18 * micro_suede))

    save_alb(os.path.join(TEX_DIR, "luuke_shoes_alb.png"), scol, smask, out_size=512)
    save_nrm(os.path.join(TEX_DIR, "luuke_shoes_nrm.png"), s_h, strength=1.8, out_size=256)
    save_mask(os.path.join(TEX_DIR, "luuke_shoes_mask.png"), s_metal, s_ao, s_smooth, out_size=256)
    print("  [shoes] Clean matte-black suede + crisp white midsole & heel stripe 512/256/256 maps saved")


# =============================================================================
# 11. FAST BLENDER CYCLES STUDIO PREVIEW (LIKENESS & FIT CHECK!)
# =============================================================================
def _preview_mat(name, alb_path, nrm_path=None, roughness=0.55, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(alb_path)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if nrm_path and os.path.exists(nrm_path):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(nrm_path)
        ntex.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.85
        nt.links.new(ntex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def render_quick_blender_head_preview(bust, hair, tsg_w, tsg_b, glasses):
    print("\n=== Rendering Quick Blender Cycles Head Likeness Preview ===")
    bust.data.materials.clear()
    bust.data.materials.append(_preview_mat("PrevBust", os.path.join(TEX_DIR, "luuke_bust_alb.png"), os.path.join(TEX_DIR, "luuke_bust_nrm.png"), roughness=0.52))
    hair.data.materials.clear()
    hair.data.materials.append(_preview_mat("PrevHair", os.path.join(TEX_DIR, "luuke_hair_alb.png"), os.path.join(TEX_DIR, "luuke_hair_nrm.png"), roughness=0.58))
    tsg_w.data.materials.clear()
    tsg_w.data.materials.append(_preview_mat("PrevTsgW", os.path.join(TEX_DIR, "luuke_tsg_white_alb.png"), os.path.join(TEX_DIR, "luuke_tsg_nrm.png"), roughness=0.45))
    tsg_b.data.materials.clear()
    tsg_b.data.materials.append(_preview_mat("PrevTsgB", os.path.join(TEX_DIR, "luuke_tsg_black_alb.png"), os.path.join(TEX_DIR, "luuke_tsg_nrm.png"), roughness=0.48))
    glasses.data.materials.clear()
    glasses.data.materials.append(_preview_mat("PrevGlass", os.path.join(TEX_DIR, "luuke_glasses_alb.png"), None, roughness=0.35, metallic=0.85))
    glasses.visible_shadow = False

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.world = bpy.data.worlds.new("PrevWorld")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.30, 0.32, 0.36, 1.0)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.75

    for nm, loc, energy in [
        ("Key", (-0.9, -1.6, 2.1), 160.0),
        ("Fill", (1.2, -1.3, 1.8), 85.0),
        ("Rim", (0.1, 1.5, 2.2), 110.0),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = energy
        ld.size = 1.2
        lo = bpy.data.objects.new(nm, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 1.61)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 68
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    all_acc = [hair, tsg_w, tsg_b, glasses]

    def snap(tag, vis, pos, tgt):
        for o in all_acc:
            o.hide_render = o not in vis
        cam.location = pos
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        fp = os.path.join(OUT_DIR, f"_bl_{tag}.png")
        scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        return Image.open(fp).convert("RGB")

    panels = [
        ("Hair+Glasses Front", snap("hair_f", [hair, glasses], (0.00, -0.62, 1.63), (0.0, -0.02, 1.62))),
        ("Hair+Glasses 3/4",   snap("hair_q", [hair, glasses], (-0.32, -0.52, 1.65), (0.0, -0.02, 1.62))),
        ("TSG White Front",    snap("tsgw_f", [tsg_w, glasses], (-0.06, -0.62, 1.63), (0.0, -0.02, 1.62))),
        ("TSG White 3/4 R",    snap("tsgw_q", [tsg_w, glasses], (-0.36, -0.48, 1.66), (0.0, -0.02, 1.62))),
        ("TSG White Side",     snap("tsgw_s", [tsg_w, glasses], (0.60, -0.08, 1.63), (0.0, 0.00, 1.61))),
        ("TSG Black 3/4",      snap("tsgb_q", [tsg_b, glasses], (-0.34, -0.50, 1.66), (0.0, -0.02, 1.62))),
    ]
    sheet = Image.new("RGB", (512 * 3, 512 * 2), (24, 26, 30))
    dr = ImageDraw.Draw(sheet)
    for idx, (lbl, im) in enumerate(panels):
        ox = (idx % 3) * 512
        oy = (idx // 3) * 512
        sheet.paste(im, (ox, oy))
        dr.rectangle([ox, oy, ox + 220, oy + 24], fill=(16, 18, 22))
        dr.text((ox + 8, oy + 6), lbl, fill=(242, 212, 64))
    out_sheet = os.path.join(OUT_DIR, "blender_luuke_head_preview.png")
    sheet.save(out_sheet)
    for tag in ("hair_f", "hair_q", "tsgw_f", "tsgw_q", "tsgw_s", "tsgb_q"):
        p = os.path.join(OUT_DIR, f"_bl_{tag}.png")
        if os.path.exists(p):
            os.remove(p)
    print(f"  Saved Cycles head likeness preview -> {out_sheet}")


def main():
    t0 = time.time()
    bust, _eye_poles = build_luuke_bust_and_textures()
    bust_bvh = build_world_bvh(bust)

    build_luuke_body_textures()
    hair = build_luuke_hair(bust_bvh)
    tsg_w = build_tsg_helmet("white", bust_bvh)
    tsg_b = build_tsg_helmet("black", bust_bvh)
    glasses = build_luuke_glasses(bust_bvh)

    render_quick_blender_head_preview(bust, hair, tsg_w, tsg_b, glasses)

    build_luuke_shirt_and_textures()
    build_luuke_pants_and_shoes()
    print(f"\n[DONE] All 9 AAA Luuke Character assets generated in {time.time() - t0:.1f}s!")


if __name__ == "__main__":
    main()
