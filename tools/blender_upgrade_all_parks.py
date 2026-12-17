"""Photorealistic Blender 5.3 PBR Texture & Mesh Polish Pipeline for All 5 Other Skateparks:
  1. SilberhoeheSkatepark (Outdoor concrete/green-ramp German skatepark)
  2. OchtersumSkatepark   (Outdoor wood/Skatelite + pavers German skatepark)
  3. TroyesBowl2014       (Outdoor French troweled concrete bowl + plaza)
  4. GardenMiniramp       (Outdoor backyard dark marine-plywood miniramp)
  5. HarzrollBMXHalle     (Indoor birch-plywood BMX hall with brick & corrugated steel)

Run headless via:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender_upgrade_all_parks.py

Constraints:
  - ZERO extra houses/buildings added anywhere!
  - Keeps 100% original rideable geometry & grind splines intact; applies silky <38 deg smooth-shading
    to curved ramp/bowl transitions while keeping flat sides and coping edges razor-sharp.
  - Bakes Linear-HDRP photo-calibrated 2048px/1024px seamless PBR textures (Albedo + Normal + HDRP MaskMap)
    for every park-specific material so all 5 parks match Bockenem Blender's photorealistic fidelity.
  - Backs up each original OBJ once (*_orig_backup.obj) for idempotent re-runs.
"""

import math
import os
import shutil
import bpy
import bmesh
import numpy as np

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODS_DIR = os.path.join(REPO_DIR, "mods")


# ==============================================================================
# Core Seamless Procedural PBR Baking Helpers (NumPy + Blender Image API)
# ==============================================================================

def _tile_noise(size: int, freq: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    grid = rng.random((freq, freq), dtype=np.float32)
    coords = np.linspace(0, freq, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % freq
    i1 = (i0 + 1) % freq
    f = coords - np.floor(coords)
    f = f * f * (3.0 - 2.0 * f)
    fx = f[None, :]
    fy = f[:, None]
    v00 = grid[i0[:, None], i0[None, :]]
    v10 = grid[i0[:, None], i1[None, :]]
    v01 = grid[i1[:, None], i0[None, :]]
    v11 = grid[i1[:, None], i1[None, :]]
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def fbm(size: int, octaves, seed: int = 42) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for idx, (freq, amp) in enumerate(octaves):
        acc += amp * _tile_noise(size, freq, seed + idx * 97)
        wsum += amp
    return acc / max(wsum, 1e-6)


def height_to_normal(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -dx, dy, np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1), 0.0, 1.0)


def save_png(path: str, arr: np.ndarray, is_srgb: bool = True):
    h, w, c = arr.shape
    rgba = np.concatenate([arr, np.ones((h, w, 1), dtype=np.float32)], axis=-1) if c == 3 else arr
    flipped = np.flipud(np.clip(rgba, 0.0, 1.0)).astype(np.float32)
    img = bpy.data.images.new(name=os.path.basename(path), width=w, height=h, alpha=(c == 4), float_buffer=False)
    img.colorspace_settings.name = 'sRGB' if is_srgb else 'Non-Color'
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def save_pbr_set(tex_dir: str, prefix: str, albedo: np.ndarray, height: np.ndarray, metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray, normal_strength: float):
    os.makedirs(tex_dir, exist_ok=True)
    normal = height_to_normal(height, strength=normal_strength)
    mask = np.stack([metallic, ao, np.full_like(metallic, 0.5), smoothness], axis=-1)
    save_png(os.path.join(tex_dir, f"{prefix}_albedo.png"), albedo, is_srgb=True)
    save_png(os.path.join(tex_dir, f"{prefix}_normal.png"), normal, is_srgb=False)
    save_png(os.path.join(tex_dir, f"{prefix}_hdrp_maskmap.png"), mask, is_srgb=False)
    print(f"  [PBR {albedo.shape[0]}px] {os.path.basename(os.path.dirname(os.path.dirname(tex_dir)))}/{prefix}")


# ==============================================================================
# Reusable High-Realism Material Generators (Linear-HDRP Calibrated)
# ==============================================================================

def make_concrete(tex_dir: str, name: str, size: int, base_rgb, seed: int,
                  seam_grid=(2, 2), seam_strength=0.32, scuff_strength=0.16,
                  smooth_base=0.28, normal_strength=2.3, swirl=False):
    u = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)[:, None]
    macro = fbm(size, [(3, 0.45), (8, 0.35), (20, 0.20)], seed=seed)
    med = fbm(size, [(48, 0.5), (112, 0.3), (224, 0.2)], seed=seed + 1)
    fine = _tile_noise(size, min(512, size // 2), seed=seed + 2)
    pores = (_tile_noise(size, min(256, size // 4), seed=seed + 3) < 0.042).astype(np.float32) * _tile_noise(size, 128, seed=seed + 4)
    scuff = np.clip(fbm(size, [(10, 0.5), (28, 0.5)], seed=seed + 5) - 0.62, 0.0, 1.0) * scuff_strength

    seams = np.zeros((size, size), dtype=np.float32)
    if seam_grid[0] > 0:
        sx = np.exp(-((np.minimum((u * seam_grid[0]) % 1.0, 1.0 - ((u * seam_grid[0]) % 1.0))) / 0.006) ** 2.0)
        seams = np.maximum(seams, sx * seam_strength)
    if seam_grid[1] > 0:
        sy = np.exp(-((np.minimum((v * seam_grid[1]) % 1.0, 1.0 - ((v * seam_grid[1]) % 1.0))) / 0.006) ** 2.0)
        seams = np.maximum(seams, sy * seam_strength)

    trowel = 0.0
    if swirl:
        sw = fbm(size, [(6, 0.5), (16, 0.5)], seed=seed + 6)
        trowel = (np.sin((u * 14.0 + sw * 4.5) * math.pi) * np.cos((v * 14.0 - sw * 3.5) * math.pi)) * 0.025

    val = 1.0 + (macro - 0.5) * 0.12 + (med - 0.5) * 0.07 + (fine - 0.5) * 0.04 + trowel - pores * 0.16 - scuff - seams * 0.22
    albedo = np.stack([base_rgb[0] * val, base_rgb[1] * val, base_rgb[2] * val], axis=-1)
    height = np.clip(0.55 + (med - 0.5) * 0.24 + (fine - 0.5) * 0.18 + trowel * 1.5 - pores * 0.50 - seams * 0.55, 0.0, 1.0)
    ao = np.clip(0.93 - pores * 0.30 - seams * 0.40 - scuff * 0.25 + (macro - 0.5) * 0.06, 0.42, 1.0)
    smooth = np.clip(smooth_base + (macro - 0.5) * 0.12 - pores * 0.16 + scuff * 0.28 - seams * 0.15, 0.08, 0.62)
    save_pbr_set(tex_dir, name, albedo, height, np.zeros((size, size), np.float32), ao, smooth, normal_strength=normal_strength)


def make_pavers(tex_dir: str, name: str, size: int, base_rgb, joint_rgb, seed: int, rows=12, cols=6, moss_amt=0.0):
    u = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)[:, None]
    by = (v * rows) % 1.0
    row_i = np.floor(v * rows).astype(np.int32)
    bx = ((u * cols) + (row_i % 2) * 0.5) % 1.0
    col_i = np.floor((u * cols) + (row_i % 2) * 0.5).astype(np.int32) % cols
    rng = np.random.default_rng(seed)
    b_var = rng.uniform(-0.065, 0.065, size=(rows, cols))[row_i, col_i]
    jx = np.exp(-((np.minimum(bx, 1.0 - bx)) / 0.028) ** 2.0)
    jy = np.exp(-((np.minimum(by, 1.0 - by)) / 0.050) ** 2.0)
    joint = np.maximum(jx, jy)
    grit = fbm(size, [(48, 0.5), (160, 0.5)], seed=seed + 1)
    macro = fbm(size, [(4, 0.55), (12, 0.45)], seed=seed + 2)
    moss = np.clip(fbm(size, [(8, 0.5), (24, 0.5)], seed=seed + 3) - 0.65, 0.0, 1.0) * moss_amt * joint

    br = (base_rgb[0] + b_var + (grit - 0.5) * 0.055 + (macro - 0.5) * 0.05) * (1.0 - joint) + joint_rgb[0] * joint - moss * 0.14
    bg = (base_rgb[1] + b_var * 0.85 + (grit - 0.5) * 0.050 + (macro - 0.5) * 0.045) * (1.0 - joint) + joint_rgb[1] * joint + moss * 0.12
    bb = (base_rgb[2] + b_var * 0.80 + (grit - 0.5) * 0.045 + (macro - 0.5) * 0.040) * (1.0 - joint) + joint_rgb[2] * joint - moss * 0.10
    albedo = np.stack([br, bg, bb], axis=-1)
    height = np.clip(0.80 - joint * 0.65 + (grit - 0.5) * 0.16, 0.0, 1.0)
    ao = np.clip(0.94 - joint * 0.52, 0.34, 1.0)
    smooth = np.clip(0.20 - joint * 0.12 + (grit - 0.5) * 0.06, 0.06, 0.34)
    save_pbr_set(tex_dir, name, albedo, height, np.zeros((size, size), np.float32), ao, smooth, normal_strength=4.4)


def make_plywood_or_wood(tex_dir: str, name: str, size: int, base_rgb, seed: int,
                         planks=0, sheet_grid=(2, 2), smooth_base=0.34, tire_wear=0.14, normal_strength=3.0):
    u = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)[:, None]
    grain_n = _tile_noise(size, 24, seed=seed) * 0.45 + _tile_noise(size, 96, seed=seed + 1) * 0.35 + _tile_noise(size, 256, seed=seed + 2) * 0.20
    grain = np.sin((u * 55.0 + grain_n * 4.5) * 2.0 * math.pi) * 0.5 + 0.5
    macro = fbm(size, [(4, 0.5), (12, 0.5)], seed=seed + 3)
    wear = np.clip(fbm(size, [(8, 0.5), (24, 0.5)], seed=seed + 4) - 0.58, 0.0, 1.0) * tire_wear

    groove = np.zeros((size, size), dtype=np.float32)
    tone_var = np.zeros((size, size), dtype=np.float32)
    if planks > 0:
        px = (u * planks) % 1.0
        pid = np.floor(u * planks).astype(np.int32)
        rng = np.random.default_rng(seed + 10)
        tone_var = rng.uniform(-0.055, 0.055, size=planks)[pid]
        groove = np.exp(-((np.minimum(px, 1.0 - px)) / 0.028) ** 2.0)
    elif sheet_grid[0] > 0 or sheet_grid[1] > 0:
        sx = np.exp(-((np.minimum((u * sheet_grid[0]) % 1.0, 1.0 - ((u * sheet_grid[0]) % 1.0))) / 0.005) ** 2.0)
        sy = np.exp(-((np.minimum((v * sheet_grid[1]) % 1.0, 1.0 - ((v * sheet_grid[1]) % 1.0))) / 0.005) ** 2.0)
        groove = np.maximum(sx, sy) * 0.72
        sr = np.floor(v * sheet_grid[1]).astype(np.int32)
        sc = np.floor(u * sheet_grid[0]).astype(np.int32)
        rng = np.random.default_rng(seed + 11)
        tone_var = rng.uniform(-0.035, 0.035, size=(sheet_grid[1], sheet_grid[0]))[sr, sc]

    wr = base_rgb[0] + tone_var + (grain - 0.5) * 0.055 + (macro - 0.5) * 0.050 - wear * 0.45 - groove * 0.22
    wg = base_rgb[1] + tone_var * 0.85 + (grain - 0.5) * 0.045 + (macro - 0.5) * 0.042 - wear * 0.42 - groove * 0.18
    wb = base_rgb[2] + tone_var * 0.72 + (grain - 0.5) * 0.035 + (macro - 0.5) * 0.035 - wear * 0.38 - groove * 0.15
    albedo = np.stack([wr, wg, wb], axis=-1)
    height = np.clip(0.70 + (grain - 0.5) * 0.18 - groove * 0.62, 0.0, 1.0)
    ao = np.clip(0.95 - groove * 0.52 - wear * 0.15, 0.32, 1.0)
    smooth = np.clip(smooth_base + (grain - 0.5) * 0.08 + wear * 0.28 - groove * 0.18, 0.10, 0.58)
    save_pbr_set(tex_dir, name, albedo, height, np.zeros((size, size), np.float32), ao, smooth, normal_strength=normal_strength)


def make_steel_coping(tex_dir: str, name: str, size: int, base_rgb=(0.74, 0.76, 0.78), metallic_val=0.88, smooth_base=0.64, rust=0.0, seed=600):
    sp = np.floor(fbm(size, [(20, 0.6), (44, 0.4)], seed=seed) * 6.0) / 6.0
    scratches = fbm(size, [(16, 0.4), (96, 0.6)], seed=seed + 1)
    rust_m = np.clip(fbm(size, [(8, 0.5), (24, 0.5)], seed=seed + 2) - 0.45, 0.0, 1.0) * rust
    sr = base_rgb[0] * (1.0 - rust_m) + 0.46 * rust_m + (sp - 0.5) * 0.09 + (scratches - 0.5) * 0.05
    sg = base_rgb[1] * (1.0 - rust_m) + 0.25 * rust_m + (sp - 0.5) * 0.09 + (scratches - 0.5) * 0.05
    sb = base_rgb[2] * (1.0 - rust_m) + 0.16 * rust_m + (sp - 0.5) * 0.09 + (scratches - 0.5) * 0.05
    albedo = np.stack([sr, sg, sb], axis=-1)
    height = np.clip(0.55 + (scratches - 0.5) * 0.28 - rust_m * 0.25, 0.0, 1.0)
    metal = np.clip(metallic_val * (1.0 - rust_m * 0.75) + (sp - 0.5) * 0.08, 0.15, 0.96)
    ao = np.clip(0.95 - rust_m * 0.22, 0.60, 1.0)
    smooth = np.clip(smooth_base * (1.0 - rust_m * 0.65) + (sp - 0.5) * 0.16 + (scratches - 0.5) * 0.10, 0.16, 0.82)
    save_pbr_set(tex_dir, name, albedo, height, metal, ao, smooth, normal_strength=2.2)


# ==============================================================================
# Park-by-Park Photorealistic Texture + Mesh Polish Pipelines
# ==============================================================================

def polish_park_obj(obj_path: str, add_horizon_skirt_radius: float = 0.0, skirt_group_name: str = "scenery_grass_horizon_hills"):
    """Import original backup OBJ into Blender 5.3, smooth-shade curved ramp/bowl surfaces (<38 deg),
    optionally add gentle rolling meadow hills ONLY outside the existing mesh perimeter (ZERO houses!),
    and export clean OBJ back."""
    backup_path = obj_path.replace(".obj", "_orig_backup.obj")
    if not os.path.exists(backup_path):
        shutil.copy2(obj_path, backup_path)
        print(f"  [Backup] {backup_path}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=backup_path, use_split_objects=True, use_split_groups=True)

    smoothed = 0
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        lname = obj.name.lower()
        # Smooth-shade curved transitions, bowls, quarters, pipes, copings, rails, cylinders, and waterfalls
        if any(k in lname for k in ("quarter", "rollin", "miniramp", "bowl", "waterfall", "spine", "coping", "rail", "pipe", "bank", "hip", "funnel", "transition", "pillar")):
            mesh = obj.data
            if len(mesh.polygons) < 12:
                continue
            bm = bmesh.new()
            bm.from_mesh(mesh)
            for p in bm.faces:
                p.smooth = True
            for e in bm.edges:
                if len(e.link_faces) == 2:
                    e.smooth = (e.calc_face_angle(0.0) < math.radians(38.0))
            bm.to_mesh(mesh)
            bm.free()
            smoothed += 1

    if add_horizon_skirt_radius > 0.0:
        bm_t = bmesh.new()
        grid_n = 44
        half = add_horizon_skirt_radius + 135.0
        verts_grid = []
        for iy in range(grid_n + 1):
            row = []
            wy = -half + (2.0 * half) * (iy / grid_n)
            for ix in range(grid_n + 1):
                wx = -half + (2.0 * half) * (ix / grid_n)
                dist = math.hypot(wx, wy)
                t = max(0.0, min(1.0, (dist - add_horizon_skirt_radius) / 95.0))
                st = t * t * (3.0 - 2.0 * t)
                hill = (
                    3.8 * math.sin(wx * 0.028 + 0.4) * math.cos(wy * 0.025 - 0.5)
                    + 2.4 * math.sin((wx - wy) * 0.020 + 0.9)
                    + 9.5 * (t ** 1.45)
                )
                wz = -0.32 + st * hill if dist >= add_horizon_skirt_radius else -0.35
                row.append(bm_t.verts.new((wx, wy, wz)))
            verts_grid.append(row)
        for iy in range(grid_n):
            for ix in range(grid_n):
                bm_t.faces.new((verts_grid[iy][ix], verts_grid[iy][ix + 1], verts_grid[iy + 1][ix + 1], verts_grid[iy + 1][ix]))
        bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
        uv_layer = bm_t.loops.layers.uv.verify()
        for f in bm_t.faces:
            for loop in f.loops:
                loop[uv_layer].uv = (loop.vert.co.x * 0.14, loop.vert.co.y * 0.14)
        mesh_t = bpy.data.meshes.new(skirt_group_name)
        bm_t.to_mesh(mesh_t)
        bm_t.free()
        for p in mesh_t.polygons:
            p.use_smooth = True
        obj_t = bpy.data.objects.new(skirt_group_name, mesh_t)
        bpy.context.collection.objects.link(obj_t)

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.wm.obj_export(
        filepath=obj_path,
        export_selected_objects=False,
        export_materials=False,
        export_normals=True,
        export_uv=True,
        export_object_groups=True,
        export_triangulated_mesh=True,
    )
    print(f"  [Mesh] Polished {os.path.basename(obj_path)} ({smoothed} curved groups smoothed, {os.path.getsize(obj_path)} bytes)")


def upgrade_silberhoehe():
    print("\n=== 1/5: SilberhoeheSkatepark ===")
    tex = os.path.join(MODS_DIR, "silberhoehe-skatepark", "output", "textures")
    make_concrete(tex, "slabs", 2048, (0.64, 0.635, 0.615), seed=1101, seam_grid=(2, 2), seam_strength=0.45, scuff_strength=0.18, smooth_base=0.22, normal_strength=2.8)
    make_pavers(tex, "deck_pavers", 2048, (0.55, 0.54, 0.52), (0.40, 0.39, 0.36), seed=1102, rows=12, cols=6, moss_amt=0.35)
    # Iconic weathered German skatepark green-coated concrete ramp surface
    make_concrete(tex, "green_paint", 2048, (0.28, 0.50, 0.27), seed=1103, seam_grid=(2, 1), seam_strength=0.22, scuff_strength=0.22, smooth_base=0.34, normal_strength=2.1)
    polish_park_obj(os.path.join(MODS_DIR, "silberhoehe-skatepark", "output", "silberhoehe_skatepark.obj"), add_horizon_skirt_radius=0.0)


def upgrade_ochtersum():
    print("\n=== 2/5: OchtersumSkatepark ===")
    tex = os.path.join(MODS_DIR, "ochtersum-skatepark", "output", "textures")
    make_pavers(tex, "pavers", 2048, (0.56, 0.545, 0.525), (0.41, 0.40, 0.37), seed=1201, rows=12, cols=6, moss_amt=0.25)
    make_plywood_or_wood(tex, "wood", 2048, (0.58, 0.45, 0.31), seed=1202, sheet_grid=(2, 2), smooth_base=0.34, tire_wear=0.18, normal_strength=2.8)
    make_plywood_or_wood(tex, "wood_dark", 2048, (0.31, 0.24, 0.19), seed=1203, sheet_grid=(2, 2), smooth_base=0.38, tire_wear=0.14, normal_strength=2.6)
    make_plywood_or_wood(tex, "wood_grey", 2048, (0.46, 0.465, 0.475), seed=1204, sheet_grid=(2, 2), smooth_base=0.32, tire_wear=0.18, normal_strength=2.6)
    make_plywood_or_wood(tex, "wood_slats", 1024, (0.49, 0.36, 0.24), seed=1205, planks=10, smooth_base=0.22, tire_wear=0.04, normal_strength=4.2)
    make_plywood_or_wood(tex, "wood_white", 1024, (0.82, 0.81, 0.78), seed=1206, planks=8, smooth_base=0.26, tire_wear=0.05, normal_strength=3.0)
    polish_park_obj(os.path.join(MODS_DIR, "ochtersum-skatepark", "output", "ochtersum_skatepark.obj"), add_horizon_skirt_radius=0.0)


def upgrade_troyes():
    print("\n=== 3/5: TroyesBowl2014 ===")
    tex = os.path.join(MODS_DIR, "troyes-bowl-2014", "output", "textures")
    make_concrete(tex, "bowl_concrete", 2048, (0.71, 0.70, 0.675), seed=1301, seam_grid=(0, 0), scuff_strength=0.16, smooth_base=0.38, normal_strength=1.9, swirl=True)
    make_concrete(tex, "bowl_flatbottom", 2048, (0.67, 0.66, 0.635), seed=1302, seam_grid=(2, 2), seam_strength=0.22, scuff_strength=0.18, smooth_base=0.34, normal_strength=2.0, swirl=True)
    make_concrete(tex, "bowl_wall_concrete", 2048, (0.75, 0.74, 0.715), seed=1303, seam_grid=(0, 0), scuff_strength=0.14, smooth_base=0.36, normal_strength=1.9, swirl=True)
    make_concrete(tex, "deck_concrete", 2048, (0.69, 0.68, 0.65), seed=1304, seam_grid=(2, 2), seam_strength=0.38, scuff_strength=0.14, smooth_base=0.24, normal_strength=2.6)
    make_concrete(tex, "chapelle_concrete", 2048, (0.72, 0.72, 0.70), seed=1305, seam_grid=(2, 2), seam_strength=0.30, scuff_strength=0.16, smooth_base=0.40, normal_strength=2.0, swirl=True)
    make_concrete(tex, "chapelle_red_ledge", 1024, (0.70, 0.31, 0.27), seed=1306, seam_grid=(2, 0), seam_strength=0.20, scuff_strength=0.18, smooth_base=0.34, normal_strength=2.2)
    make_concrete(tex, "chapelle_planter_cream", 1024, (0.83, 0.78, 0.69), seed=1307, seam_grid=(2, 0), seam_strength=0.22, scuff_strength=0.08, smooth_base=0.22, normal_strength=2.4)
    make_concrete(tex, "troyes_stucco", 1024, (0.82, 0.77, 0.69), seed=1308, seam_grid=(0, 0), scuff_strength=0.06, smooth_base=0.15, normal_strength=3.0)
    make_pavers(tex, "plaza_red_paving", 2048, (0.54, 0.37, 0.33), (0.43, 0.39, 0.36), seed=1309, rows=10, cols=6, moss_amt=0.18)
    make_steel_coping(tex, "coping_steel", 1024, base_rgb=(0.74, 0.76, 0.78), metallic_val=0.88, smooth_base=0.66, rust=0.0, seed=1310)
    make_steel_coping(tex, "hubba_rust_steel", 1024, base_rgb=(0.48, 0.31, 0.23), metallic_val=0.60, smooth_base=0.42, rust=0.72, seed=1311)
    # Crisp gravel border
    S = 1024
    g1 = fbm(S, [(48, 0.45), (128, 0.35), (256, 0.20)], seed=1312)
    g2 = _tile_noise(S, 384, seed=1313)
    gv = 0.54 + (g1 - 0.5) * 0.22 + (g2 - 0.5) * 0.16
    save_pbr_set(tex, "gravel_border", np.stack([gv * 1.03, gv * 1.00, gv * 0.93], axis=-1),
                 np.clip(0.5 + (g1 - 0.5) * 0.7 + (g2 - 0.5) * 0.4, 0.0, 1.0),
                 np.zeros((S, S), np.float32), np.clip(0.75 + (g1 - 0.5) * 0.35, 0.35, 1.0),
                 np.full((S, S), 0.12, np.float32), normal_strength=5.2)
    polish_park_obj(os.path.join(MODS_DIR, "troyes-bowl-2014", "output", "troyes_bowl_2014.obj"), add_horizon_skirt_radius=105.0, skirt_group_name="scenery_grass_horizon_hills")


def upgrade_garden():
    print("\n=== 4/5: GardenMiniramp ===")
    tex = os.path.join(MODS_DIR, "garden-miniramp", "output", "textures")
    # Dark marine plywood / Skatelite riding surface (Linear-calibrated so rich wood grain & seams pop!)
    make_plywood_or_wood(tex, "dark_wood_ramp", 2048, (0.35, 0.30, 0.26), seed=1401, sheet_grid=(2, 2), smooth_base=0.40, tire_wear=0.16, normal_strength=2.6)
    make_plywood_or_wood(tex, "dark_wood_deck", 2048, (0.30, 0.25, 0.21), seed=1402, planks=8, smooth_base=0.30, tire_wear=0.10, normal_strength=3.6)
    make_plywood_or_wood(tex, "dark_wood_timber", 1024, (0.38, 0.28, 0.20), seed=1403, planks=6, smooth_base=0.24, tire_wear=0.05, normal_strength=4.0)
    make_plywood_or_wood(tex, "house_wood_cladding", 1024, (0.64, 0.48, 0.32), seed=1404, planks=10, smooth_base=0.25, tire_wear=0.03, normal_strength=4.2)
    make_steel_coping(tex, "coping_steel", 1024, base_rgb=(0.75, 0.77, 0.79), metallic_val=0.88, smooth_base=0.68, rust=0.0, seed=1405)
    # Lush backyard summer grass
    S = 2048
    gm = fbm(S, [(4, 0.45), (10, 0.35), (24, 0.20)], seed=1406)
    gb = fbm(S, [(96, 0.4), (256, 0.35), (512, 0.25)], seed=1407)
    th = np.clip(fbm(S, [(14, 0.5), (42, 0.5)], seed=1408) - 0.58, 0.0, 1.0) * 0.55
    da = (_tile_noise(S, 384, seed=1409) > 0.988).astype(np.float32) * 0.48
    albedo = np.stack([
        0.275 + (gm - 0.5) * 0.075 + (gb - 0.5) * 0.065 + th * 0.18 + da * 0.48,
        0.410 + (gm - 0.5) * 0.095 + (gb - 0.5) * 0.085 + th * 0.10 + da * 0.44,
        0.165 + (gm - 0.5) * 0.045 + (gb - 0.5) * 0.045 + th * 0.04 + da * 0.48,
    ], axis=-1)
    save_pbr_set(tex, "garden_grass", albedo, np.clip(0.45 + (gb - 0.5) * 0.78 + (gm - 0.5) * 0.22, 0.0, 1.0),
                 np.zeros((S, S), np.float32), np.clip(0.80 + (gb - 0.5) * 0.34, 0.42, 1.0),
                 np.clip(0.11 + (gb - 0.5) * 0.05, 0.06, 0.18), normal_strength=4.0)
    # Slate roof tiles (for existing garden house only — NO new houses!)
    make_pavers(tex, "roof_slate", 1024, (0.28, 0.30, 0.33), (0.16, 0.17, 0.19), seed=1410, rows=10, cols=6, moss_amt=0.25)
    polish_park_obj(os.path.join(MODS_DIR, "garden-miniramp", "output", "garden_miniramp.obj"), add_horizon_skirt_radius=58.0, skirt_group_name="scenery_garden_grass_hills")


def upgrade_harzroll():
    print("\n=== 5/5: HarzrollBMXHalle (Indoor BMX Hall) ===")
    tex = os.path.join(MODS_DIR, "harzroll-bmx-halle", "output", "textures")
    # Warm golden Finnish birch plywood ramp sheets with crisp 2x2 panel seams & subtle tire marks
    make_plywood_or_wood(tex, "birch_plywood", 2048, (0.78, 0.71, 0.58), seed=1501, sheet_grid=(2, 2), smooth_base=0.38, tire_wear=0.14, normal_strength=2.2)
    make_plywood_or_wood(tex, "plywood_floor", 2048, (0.64, 0.58, 0.49), seed=1502, sheet_grid=(2, 2), smooth_base=0.32, tire_wear=0.20, normal_strength=2.5)
    make_plywood_or_wood(tex, "raw_wood_side", 1024, (0.56, 0.45, 0.32), seed=1503, planks=8, smooth_base=0.22, tire_wear=0.04, normal_strength=3.4)
    # Aged German red-clinker industrial hall brick wall
    make_pavers(tex, "brick_wall", 2048, (0.56, 0.31, 0.23), (0.58, 0.56, 0.52), seed=1504, rows=18, cols=8, moss_amt=0.0)
    # Corrugated industrial hall steel panels (crisp vertical sinusoidal ribs!)
    S = 1024
    u = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[None, :]
    rib = np.broadcast_to(0.5 + 0.5 * np.sin(u * 20.0 * 2.0 * math.pi), (S, S)).copy()
    st_n = fbm(S, [(12, 0.5), (48, 0.5)], seed=1505)
    sv = 0.34 + (st_n - 0.5) * 0.08 + (rib - 0.5) * 0.06
    save_pbr_set(tex, "corrugated_steel", np.stack([sv * 0.96, sv * 0.99, sv * 1.04], axis=-1),
                 np.clip(0.15 + rib * 0.72 + (st_n - 0.5) * 0.08, 0.0, 1.0),
                 np.full((S, S), 0.72, np.float32), np.clip(0.84 + rib * 0.16, 0.62, 1.0),
                 np.clip(0.42 + (st_n - 0.5) * 0.14, 0.24, 0.62), normal_strength=6.5)
    # Clean industrial ceiling white & Harzroll orange accent wall
    make_concrete(tex, "ceiling_white", 1024, (0.86, 0.85, 0.82), seed=1506, seam_grid=(2, 2), seam_strength=0.18, scuff_strength=0.04, smooth_base=0.14, normal_strength=1.6)
    make_concrete(tex, "orange_wall_panel", 1024, (0.78, 0.36, 0.13), seed=1507, seam_grid=(2, 0), seam_strength=0.22, scuff_strength=0.08, smooth_base=0.28, normal_strength=2.0)
    make_steel_coping(tex, "coping_steel", 1024, base_rgb=(0.76, 0.78, 0.80), metallic_val=0.88, smooth_base=0.68, rust=0.0, seed=1508)
    # Open-cell foam pit cubes (multi-tone charcoal/slate/navy sponge blocks)
    make_pavers(tex, "foam_cubes", 1024, (0.34, 0.37, 0.42), (0.14, 0.15, 0.17), seed=1509, rows=6, cols=6, moss_amt=0.0)
    # Ribbed industrial frosted daylight clerestory windows
    rib_w = np.broadcast_to(0.5 + 0.5 * np.sin(u * 28.0 * 2.0 * math.pi), (S, S)).copy()
    wn = fbm(S, [(8, 0.5), (32, 0.5)], seed=1510)
    wv = 0.86 + (wn - 0.5) * 0.06 + (rib_w - 0.5) * 0.04
    save_pbr_set(tex, "frosted_window", np.stack([wv * 0.96, wv * 0.99, wv * 1.02], axis=-1),
                 np.clip(0.35 + rib_w * 0.35, 0.0, 1.0), np.zeros((S, S), np.float32),
                 np.ones((S, S), np.float32), np.full((S, S), 0.52, np.float32), normal_strength=2.4)
    polish_park_obj(os.path.join(MODS_DIR, "harzroll-bmx-halle", "output", "harzroll_bmx_halle.obj"), add_horizon_skirt_radius=0.0)


def main():
    print("[BlenderHQ All-5-Parks] Starting photorealistic texture & mesh upgrade (NO extra houses)...")
    upgrade_silberhoehe()
    upgrade_ochtersum()
    upgrade_troyes()
    upgrade_garden()
    upgrade_harzroll()
    print("\n[BlenderHQ All-5-Parks] ALL 5 PARKS UPGRADED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
