"""Blender 5.3 Targeted Photorealism & Gameplay Overhaul for:
  1. HarzrollBMXHalle:
     - Scaled 1.28x (mesh + grind_splines.json + spawn_point) so the indoor hall flows naturally
     - Jumpbox takeoff stretched (2.41m -> 4.0m pre-scale -> 5.1m real!) & flattened to ~36 deg exit angle
       with smoothly lowered deck/landing (0.86x height pre-scale) so riders effortlessly clear the jumpbox!
     - Ceiling, roof deck, trusses, ceiling lamps & upper walls/windows raised +2.6m extra headroom (~10.9m high!)
     - 45-degree rotated faded blond-cream worn Harzroll birch plywood riding surface (matching Photo 1!),
       contrasting darker raw wood sides, deep red-brown industrial brick walls, bright glossy white ceiling,
       and AI-generated vibrant orange graffiti mural wall!
  2. OchtersumSkatepark:
     - All ramp wood textures rebuilt from AI-generated weathered, rotted, delaminating plywood with
       visible dark rotted-out wood holes, splinters, moss & rusted screws (derived Normal + HDRP MaskMap)
     - Pink funbox rail & stair rail rebuilt as crisp rectangular flat-top box-rails: 15cm wide x 7cm tall
       (wider than tall!) with smooth mitered kink & sturdy rectangular posts for butter-smooth peg grinds
  3. SilberhoeheSkatepark:
     - Green ramp surface rebuilt from AI-generated heavily weathered chipped green concrete covered in
       colorful European street graffiti throw-ups, tags & tire skids (matching Photo 2!) with derived Normal/MaskMap
     - Weathered cracked slabs & mossy urban pavers

Run headless via:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender_overhaul_3parks.py
"""

import json
import math
import os
import shutil
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODS_DIR = os.path.join(REPO_DIR, "mods")

AI_SILBERHOEHE_GRAFFITI = r"C:\Users\roese\.gemini\antigravity\brain\b233de8a-5310-4956-8e61-c76b9739fd38\green_paint_graffiti_ai_v2_1797539946329.jpg"
AI_HARZROLL_MURAL = r"C:\Users\roese\.gemini\antigravity\brain\b233de8a-5310-4956-8e61-c76b9739fd38\orange_wall_graffiti_ai_v2_1797539939432.jpg"
AI_OCHTERSUM_WOOD = r"C:\Users\roese\.gemini\antigravity\brain\b233de8a-5310-4956-8e61-c76b9739fd38\skatepark_weathered_plywood_albedo_1797540013563.jpg"


# ==============================================================================
# Image & PBR Derivation Helpers (Native Blender Image API + NumPy)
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


def load_image_as_rgb(path: str, target_size: int = 1024) -> np.ndarray:
    """Load JPG/PNG via Blender Image API, resize to target_size x target_size, return top-to-bottom float32 RGB [0..1]."""
    img = bpy.data.images.load(path, check_existing=False)
    if img.size[0] != target_size or img.size[1] != target_size:
        img.scale(target_size, target_size)
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    rgba = buf.reshape((h, w, 4))
    rgb = np.flipud(rgba[:, :, :3]).copy()
    return np.clip(rgb, 0.0, 1.0)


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
    print(f"  [PBR {albedo.shape[0]}px] {prefix}")


def save_ai_derived_pbr(tex_dir: str, prefix: str, rgb: np.ndarray, smooth_base: float = 0.24, normal_strength: float = 3.2, cavity_ao: float = 0.55):
    """Derive realistic Normal + HDRP MaskMap directly from a photographic AI albedo texture."""
    S = rgb.shape[0]
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    micro = fbm(S, [(48, 0.5), (160, 0.5)], seed=abs(hash(prefix)) % 9000 + 17)
    # Dark cracks/holes/peeling shadows become recessed height & deeper AO
    dark_cavities = np.clip((0.32 - luma) / 0.32, 0.0, 1.0)
    height = np.clip(0.55 + (luma - 0.5) * 0.45 + (micro - 0.5) * 0.18 - dark_cavities * 0.55, 0.0, 1.0)
    ao = np.clip(0.96 - dark_cavities * cavity_ao - (1.0 - micro) * 0.08, 0.25, 1.0)
    smooth = np.clip(smooth_base + (luma - 0.5) * 0.14 - dark_cavities * 0.18, 0.06, 0.48)
    save_pbr_set(tex_dir, prefix, rgb, height, np.zeros((S, S), np.float32), ao, smooth, normal_strength=normal_strength)


def add_box_uv(bm: bmesh.types.BMesh, uv_scale: float = 0.5):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * uv_scale, co.y * uv_scale
            elif ax >= ay and ax >= az:
                u, v = co.y * uv_scale, co.z * uv_scale
            else:
                u, v = co.x * uv_scale, co.z * uv_scale
            loop[uv_layer].uv = (u, v)


def bm_add_box(bm: bmesh.types.BMesh, center, size):
    cx, cy, cz = center
    sx, sy, sz = size
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def bm_add_oriented_bar(bm: bmesh.types.BMesh, p0, p1, width: float, height: float, up_hint=(0.0, 0.0, 1.0)):
    v0, v1 = Vector(p0), Vector(p1)
    axis_y = v1 - v0
    length = axis_y.length
    if length < 1e-4:
        return
    axis_y.normalize()
    up = Vector(up_hint).normalized()
    axis_x = axis_y.cross(up)
    if axis_x.length < 1e-4:
        axis_x = axis_y.cross(Vector((1, 0, 0)))
    axis_x.normalize()
    axis_z = axis_x.cross(axis_y).normalized()
    mid = (v0 + v1) * 0.5
    rot = Matrix((
        (axis_x.x, axis_y.x, axis_z.x, mid.x),
        (axis_x.y, axis_y.y, axis_z.y, mid.y),
        (axis_x.z, axis_y.z, axis_z.z, mid.z),
        (0.0,      0.0,      0.0,      1.0),
    ))
    mat = rot @ Matrix.Diagonal((width, length, height, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def smooth_curved_meshes():
    smoothed = 0
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        lname = obj.name.lower()
        if any(k in lname for k in ("quarter", "rollin", "miniramp", "bowl", "spine", "coping", "bank", "hip", "boxjump", "landing", "takeoff", "transition")):
            mesh = obj.data
            if len(mesh.polygons) < 10:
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
    return smoothed


# ==============================================================================
# 1. HARZROLL BMX HALLE — 1.28x Scale, Flatter Jumpbox, +2.6m Ceiling,
#    45-deg Blond Worn Birch Plywood & AI Graffiti Mural Wall (Photo 1!)
# ==============================================================================

def make_45deg_birch_plywood(tex_dir: str, name: str, size: int, base_rgb, seed: int, tire_wear: float = 0.22, seam_alpha: float = 0.11):
    """Photo-1 Harzroll birch plywood sheets laid diagonally at 45 degrees!
    Seamless tileable via (u + v) & (u - v) integer frequency grid so 45 deg sheets tile with ZERO seams."""
    u = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)[:, None]

    # Exact seamless 45-degree rotated coordinates (period 1 in both u and v!)
    u45 = (u + v) * 2.0
    v45 = (u - v) * 2.0
    su = u45 % 1.0
    sv = v45 % 1.0
    iu = np.floor(u45).astype(np.int32) % 4
    iv = np.floor(v45).astype(np.int32) % 4
    rng = np.random.default_rng(seed)
    sheet_var = rng.uniform(-0.028, 0.028, size=(4, 4))[iu, iv]

    # Subtle crisp diagonal sheet joints (NOT thick dark square tiles — blends naturally like Photo 1!)
    j1 = np.exp(-((np.minimum(su, 1.0 - su)) / 0.0055) ** 2.0)
    j2 = np.exp(-((np.minimum(sv, 1.0 - sv)) / 0.0055) ** 2.0)
    joint = np.maximum(j1, j2)

    # Diagonal wood grain stretched along 45 deg axis
    gn = _tile_noise(size, 32, seed=seed + 1) * 0.45 + _tile_noise(size, 96, seed=seed + 2) * 0.35 + _tile_noise(size, 256, seed=seed + 3) * 0.20
    grain = np.sin((u45 * 22.0 + gn * 4.2) * 2.0 * math.pi) * 0.5 + 0.5

    # Dusty grey-tan BMX tire wear arcs & scuffed riding patina (Photo 1!)
    macro = fbm(size, [(3, 0.45), (8, 0.35), (20, 0.20)], seed=seed + 4)
    scuff = np.clip(fbm(size, [(6, 0.45), (18, 0.35), (48, 0.20)], seed=seed + 5) - 0.50, 0.0, 1.0) * tire_wear
    # Curved tire tracks
    arc_field = np.abs(np.sin((u * 3.0 + fbm(size, [(4, 0.6), (12, 0.4)], seed=seed + 6) * 2.2) * math.pi))
    tire_tracks = np.clip(1.0 - arc_field / 0.045, 0.0, 1.0) ** 2.0 * (tire_wear * 0.42)

    wr = base_rgb[0] + sheet_var + (grain - 0.5) * 0.038 + (macro - 0.5) * 0.055 - scuff * 0.35 - tire_tracks * 0.35 - joint * seam_alpha
    wg = base_rgb[1] + sheet_var * 0.92 + (grain - 0.5) * 0.034 + (macro - 0.5) * 0.050 - scuff * 0.34 - tire_tracks * 0.34 - joint * (seam_alpha * 0.9)
    wb = base_rgb[2] + sheet_var * 0.80 + (grain - 0.5) * 0.028 + (macro - 0.5) * 0.045 - scuff * 0.30 - tire_tracks * 0.30 - joint * (seam_alpha * 0.8)
    albedo = np.stack([wr, wg, wb], axis=-1)
    height = np.clip(0.66 + (grain - 0.5) * 0.14 - joint * 0.38, 0.0, 1.0)
    ao = np.clip(0.96 - joint * 0.32 - scuff * 0.10, 0.45, 1.0)
    smooth = np.clip(0.36 + (macro - 0.5) * 0.12 + scuff * 0.22 - joint * 0.18, 0.14, 0.56)
    save_pbr_set(tex_dir, name, albedo, height, np.zeros((size, size), np.float32), ao, smooth, normal_strength=1.8)


def overhaul_harzroll():
    print("\n================ 1/3: HARZROLL BMX HALLE OVERHAUL ================")
    out_dir = os.path.join(MODS_DIR, "harzroll-bmx-halle", "output")
    tex_dir = os.path.join(out_dir, "textures")
    obj_path = os.path.join(out_dir, "harzroll_bmx_halle.obj")
    backup_obj = os.path.join(out_dir, "harzroll_bmx_halle_orig_backup.obj")
    if not os.path.exists(backup_obj):
        shutil.copy2(obj_path, backup_obj)

    # 1. Photo-1 Matched Textures (45-deg pale blond worn birch + darker scuffed floor + AI graffiti wall + glossy white ceiling)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Ramp riding sheets: bright pale blond-cream worn Harzroll birch at 45 deg (high contrast vs floor & brick!)
    make_45deg_birch_plywood(tex_dir, "birch_plywood", 1024, (0.83, 0.78, 0.65), seed=2101, tire_wear=0.18, seam_alpha=0.10)
    # Hall floor: slightly more scuffed, slightly warmer-grey dusty 45 deg plywood so ramps stand out clearly from floor!
    make_45deg_birch_plywood(tex_dir, "plywood_floor", 1024, (0.71, 0.67, 0.57), seed=2102, tire_wear=0.30, seam_alpha=0.14)
    # Glossy white painted PVC ceiling matching Photo 1 reflections!
    S = 1024
    cm = fbm(S, [(4, 0.5), (14, 0.5)], seed=2103)
    cv = 0.89 + (cm - 0.5) * 0.05
    save_pbr_set(tex_dir, "ceiling_white", np.stack([cv, cv * 0.995, cv * 0.985], axis=-1),
                 np.clip(0.5 + (cm - 0.5) * 0.35, 0.0, 1.0), np.zeros((S, S), np.float32),
                 np.full((S, S), 0.96, np.float32), np.clip(0.62 + (cm - 0.5) * 0.16, 0.42, 0.78), normal_strength=1.4)
    # AI-generated vibrant burnt-orange street-art graffiti lower wall (Photo 1 right side!)
    if os.path.exists(AI_HARZROLL_MURAL):
        mural_rgb = load_image_as_rgb(AI_HARZROLL_MURAL, 1024)
        save_ai_derived_pbr(tex_dir, "orange_wall_panel", mural_rgb, smooth_base=0.28, normal_strength=2.6, cavity_ao=0.35)

    # 2. Scale entire hall 1.28x, flatten & stretch Jumpbox takeoff, raise ceiling +2.6m extra headroom!
    SCALE = 1.28
    CEIL_EXTRA_Z = 2.60  # extra headroom in final world meters -> total ceiling ~10.9m!

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=backup_obj, use_split_objects=True, use_split_groups=True)

    # First pass (pre-scale): flatten & stretch the main Boxjump takeoff (X=3.34..5.75 -> 3.34..7.35, deck Z=2.07 -> 1.78)
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        lname = obj.name.lower()
        mw = obj.matrix_world
        mwi = mw.inverted()
        if "boxjump_takeoff" in lname:
            for v in obj.data.vertices:
                wp = mw @ v.co
                # Original takeoff: X in [3.34..5.75], Z in [0..2.07]
                u = max(0.0, min(1.0, (5.75 - wp.x) / (5.75 - 3.34)))  # 0 at entry, 1 at lip
                # Stretch run to 4.01m (X=7.35 -> 3.34) & mellow parabolic curve ending at Z=1.78 (smooth ~36 deg exit!)
                wp.x = 7.35 - u * (7.35 - 3.34)
                if wp.z > 0.01:
                    wp.z = 1.78 * (u ** 1.55)
                v.co = mwi @ wp
            obj.data.update()
        elif "boxjump_deck" in lname or "boxjump_landing" in lname:
            for v in obj.data.vertices:
                wp = mw @ v.co
                if wp.z > 0.01:
                    wp.z *= (1.78 / 2.07)
                v.co = mwi @ wp
            obj.data.update()

    # Second pass: scale ALL meshes by 1.28x AND raise ceiling/roof/trusses/lamps/upper walls by +2.60m!
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        lname = obj.name.lower()
        mw = obj.matrix_world
        mwi = mw.inverted()
        is_roof_part = any(k in lname for k in ("ceiling_slab", "roof_deck", "truss", "ceiling_lamp", "north_fascia"))
        is_wall_or_win = any(k in lname for k in ("hall_wall_", "hall_window_", "scenery_pillar_"))
        for v in obj.data.vertices:
            wp = mw @ v.co
            wp.x *= SCALE
            wp.y *= SCALE
            wp.z *= SCALE
            if is_roof_part:
                wp.z += CEIL_EXTRA_Z
            elif is_wall_or_win and wp.z > 4.2 * SCALE:
                wp.z += CEIL_EXTRA_Z
            v.co = mwi @ wp
        obj.data.update()

    smoothed = smooth_curved_meshes()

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
    print(f"  [Mesh] Harzroll scaled {SCALE}x, Jumpbox flattened (~36 deg), ceiling +{CEIL_EXTRA_Z}m ({smoothed} curves smoothed)")

    # 3. Scale grind_splines.json & spawn_point identically (from pristine backup so idempotent!)
    gs_path = os.path.join(out_dir, "grind_splines.json")
    gs_backup = os.path.join(out_dir, "grind_splines_orig_backup.json")
    if os.path.exists(gs_path):
        if not os.path.exists(gs_backup):
            shutil.copy2(gs_path, gs_backup)
        with open(gs_backup, "r", encoding="utf-8") as f:
            gdata = json.load(f)
        gdata["map_scale"] = round(gdata.get("map_scale", 1.15) * SCALE, 4)
        sp = gdata.get("spawn_point", {})
        for axis in ("x", "y", "z"):
            if axis in sp:
                sp[axis] = round(sp[axis] * SCALE, 4)
        for s in gdata.get("grind_splines", []):
            s["p0"] = [round(c * SCALE, 4) for c in s["p0"]]
            s["p1"] = [round(c * SCALE, 4) for c in s["p1"]]
        with open(gs_path, "w", encoding="utf-8") as f:
            json.dump(gdata, f, indent=2)
        print(f"  [Splines] Scaled Harzroll grind_splines.json by {SCALE}x (map_scale={gdata['map_scale']})")


# ==============================================================================
# 2. OCHTERSUM SKATEPARK — Rundown Rotted Wood w/ Holes + 15cm x 7cm Rectangular Pink Rail
# ==============================================================================

def overhaul_ochtersum():
    print("\n================ 2/3: OCHTERSUM SKATEPARK OVERHAUL ================")
    out_dir = os.path.join(MODS_DIR, "ochtersum-skatepark", "output")
    tex_dir = os.path.join(out_dir, "textures")
    obj_path = os.path.join(out_dir, "ochtersum_skatepark.obj")
    backup_obj = os.path.join(out_dir, "ochtersum_skatepark_orig_backup.obj")
    if not os.path.exists(backup_obj):
        shutil.copy2(obj_path, backup_obj)

    # 1. Build ALL 5 Ochtersum ramp wood textures from AI-generated weathered, rotted plywood with holes!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if os.path.exists(AI_OCHTERSUM_WOOD):
        base_rot = load_image_as_rgb(AI_OCHTERSUM_WOOD, 1024)
        # Main weathered rotted blond/grey ramp wood (with holes, splinters, moss & stains)
        save_ai_derived_pbr(tex_dir, "wood", np.clip(base_rot * np.array([1.04, 1.00, 0.92], dtype=np.float32), 0.0, 1.0), smooth_base=0.22, normal_strength=4.2, cavity_ao=0.68)
        # Darker rotted water-damaged wood (steep quarter / side decks)
        save_ai_derived_pbr(tex_dir, "wood_dark", np.clip(base_rot * np.array([0.62, 0.58, 0.54], dtype=np.float32), 0.0, 1.0), smooth_base=0.20, normal_strength=4.4, cavity_ao=0.72)
        # Sun-bleached weathered grey wood (shifted tile so distinct pattern!)
        grey_rot = np.roll(np.roll(base_rot, 380, axis=0), 270, axis=1)
        g_luma = (0.299 * grey_rot[:, :, 0] + 0.587 * grey_rot[:, :, 1] + 0.114 * grey_rot[:, :, 2])[:, :, None]
        grey_rgb = np.clip(grey_rot * 0.45 + g_luma * 0.55 * np.array([0.96, 0.97, 0.99], dtype=np.float32), 0.0, 1.0)
        save_ai_derived_pbr(tex_dir, "wood_grey", grey_rgb, smooth_base=0.20, normal_strength=4.2, cavity_ao=0.68)
        # Peeling weathered white painted wood side flanks
        white_rot = np.roll(base_rot, 512, axis=1)
        w_rgb = np.clip(white_rot * 0.48 + np.array([0.46, 0.45, 0.42], dtype=np.float32), 0.0, 1.0)
        save_ai_derived_pbr(tex_dir, "wood_white", w_rgb, smooth_base=0.20, normal_strength=3.8, cavity_ao=0.58)
        # Old weathered timber slats
        slats_rot = np.rot90(base_rot, 1)
        save_ai_derived_pbr(tex_dir, "wood_slats", np.clip(slats_rot * np.array([0.85, 0.76, 0.64], dtype=np.float32), 0.0, 1.0), smooth_base=0.18, normal_strength=4.6, cavity_ao=0.65)

    # 2. Rebuild Ochtersum pink rails as CRISP RECTANGULAR 15cm wide x 7cm tall flat-top box rails!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=backup_obj, use_split_objects=True, use_split_groups=True)

    # Remove old skinny 5cm pink funbox & stair rail meshes
    removed = 0
    for o in list(bpy.data.objects):
        n = o.name.lower()
        if "rail_funbox_" in n or "rail_stair_rail_" in n:
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1

    # Exact Blender coords (remember Unity X = -BL_X, Unity Y = BL_Z, Unity Z = -BL_Y):
    # Funbox pink rail: BL_X = -0.174
    #   Top flat:  BL_Y = 0.48 -> 1.80, BL_Z = 1.14
    #   Down rail: BL_Y = 1.80 -> 3.48, BL_Z = 1.14 -> 0.42
    # Rectangular cross-section: 0.15m WIDE (X) x 0.07m TALL (Z) — wider than tall!
    bm_top = bmesh.new()
    rw, rh = 0.15, 0.07
    rx = -0.174
    # Flat top bar (top surface at Z = 1.175, centered at 1.14)
    bm_add_box(bm_top, (rx, (0.48 + 1.82) * 0.5, 1.14), (rw, 1.82 - 0.48, rh))
    # Rectangular support legs under flat top bar
    bm_add_box(bm_top, (rx, 0.56, 0.90), (0.07, 0.07, 0.46))
    bm_add_box(bm_top, (rx, 1.74, 0.90), (0.07, 0.07, 0.46))
    bmesh.ops.recalc_face_normals(bm_top, faces=bm_top.faces)
    add_box_uv(bm_top, 1.0)
    m_top = bpy.data.meshes.new("rail_funbox_rail_top_pink_metal")
    bm_top.to_mesh(m_top); bm_top.free()
    o_top = bpy.data.objects.new("rail_funbox_rail_top_pink_metal", m_top)
    bpy.context.collection.objects.link(o_top)

    bm_down = bmesh.new()
    # Sloped down-bar smoothly overlapping miter at Y=1.80 -> Y=3.50 (Z=1.14 -> 0.42)
    bm_add_oriented_bar(bm_down, (rx, 1.78, 1.14), (rx, 3.50, 0.42), width=rw, height=rh, up_hint=(0, 0, 1))
    # Support leg at bottom of down-rail
    bm_add_box(bm_down, (rx, 3.38, 0.24), (0.07, 0.07, 0.48))
    bm_add_box(bm_down, (rx, 1.92, 0.84), (0.07, 0.07, 0.44))
    bmesh.ops.recalc_face_normals(bm_down, faces=bm_down.faces)
    add_box_uv(bm_down, 1.0)
    m_down = bpy.data.meshes.new("rail_funbox_down_rail_pink_metal")
    bm_down.to_mesh(m_down); bm_down.free()
    o_down = bpy.data.objects.new("rail_funbox_down_rail_pink_metal", m_down)
    bpy.context.collection.objects.link(o_down)

    # Also rebuild stair pink rail as matching 15cm x 7cm rectangular rail (Unity: (5.988, 1.62, -20.34) -> (5.988, 0.66, -18.24))
    # -> Blender: X = -5.988, Y = 20.34 -> 18.24, Z = 1.62 -> 0.66
    bm_st = bmesh.new()
    bm_add_oriented_bar(bm_st, (-5.988, 20.34, 1.62), (-5.988, 18.24, 0.66), width=rw, height=rh, up_hint=(0, 0, 1))
    bm_add_box(bm_st, (-5.988, 20.20, 0.80), (0.07, 0.07, 1.60))
    bm_add_box(bm_st, (-5.988, 18.36, 0.34), (0.07, 0.07, 0.68))
    bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
    add_box_uv(bm_st, 1.0)
    m_st = bpy.data.meshes.new("rail_stair_rail_pink_metal")
    bm_st.to_mesh(m_st); bm_st.free()
    o_st = bpy.data.objects.new("rail_stair_rail_pink_metal", m_st)
    bpy.context.collection.objects.link(o_st)

    smoothed = smooth_curved_meshes()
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
    print(f"  [Mesh] Ochtersum: replaced {removed} thin rail pcs with 15cm x 7cm rectangular flat-top pink rails ({smoothed} curves smoothed)")


# ==============================================================================
# 3. SILBERHOEHE SKATEPARK — Rundown Graffiti-Covered Green Ramps (Photo 2!)
# ==============================================================================

def overhaul_silberhoehe():
    print("\n================ 3/3: SILBERHOEHE SKATEPARK OVERHAUL ================")
    out_dir = os.path.join(MODS_DIR, "silberhoehe-skatepark", "output")
    tex_dir = os.path.join(out_dir, "textures")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    # 1. Green painted ramps heavily weathered + covered in AI-generated street graffiti (Photo 2!)
    if os.path.exists(AI_SILBERHOEHE_GRAFFITI):
        graf_rgb = load_image_as_rgb(AI_SILBERHOEHE_GRAFFITI, 1024)
        save_ai_derived_pbr(tex_dir, "green_paint", graf_rgb, smooth_base=0.26, normal_strength=3.6, cavity_ao=0.52)

    # 2. Extra weathered, cracked & oil-stained concrete slabs (1024px crisp for <85MB GitHub bundle!)
    S = 1024
    u = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[:, None]
    macro = fbm(S, [(3, 0.45), (8, 0.35), (20, 0.20)], seed=2301)
    med = fbm(S, [(40, 0.5), (100, 0.3), (200, 0.2)], seed=2302)
    fine = _tile_noise(S, 384, seed=2303)
    cracks = np.clip(1.0 - np.abs(fbm(S, [(5, 0.55), (14, 0.30), (36, 0.15)], seed=2304) - 0.5) / 0.014, 0.0, 1.0) ** 2.0 * 0.72
    stains = np.clip(0.38 - fbm(S, [(4, 0.5), (12, 0.5)], seed=2305), 0.0, 1.0) * 0.38
    seams = np.maximum(
        np.exp(-((np.minimum((u * 2.0) % 1.0, 1.0 - ((u * 2.0) % 1.0))) / 0.008) ** 2.0),
        np.exp(-((np.minimum((v * 2.0) % 1.0, 1.0 - ((v * 2.0) % 1.0))) / 0.008) ** 2.0),
    ) * 0.55
    sv = 0.62 + (macro - 0.5) * 0.11 + (med - 0.5) * 0.065 + (fine - 0.5) * 0.045 - cracks * 0.22 - stains * 0.35 - seams * 0.18
    save_pbr_set(tex_dir, "slabs", np.stack([sv * 1.01, sv * 1.00, sv * 0.96], axis=-1),
                 np.clip(0.55 + (med - 0.5) * 0.28 - cracks * 0.55 - seams * 0.50, 0.0, 1.0),
                 np.zeros((S, S), np.float32), np.clip(0.90 - cracks * 0.45 - seams * 0.42 - stains * 0.20, 0.32, 1.0),
                 np.clip(0.20 + (macro - 0.5) * 0.10 - cracks * 0.14, 0.07, 0.38), normal_strength=3.4)

    # 3. Extra rundown mossy weathered deck pavers (1024px)
    rows, cols = 12, 6
    by = (v * rows) % 1.0
    row_i = np.floor(v * rows).astype(np.int32)
    bx = ((u * cols) + (row_i % 2) * 0.5) % 1.0
    col_i = np.floor((u * cols) + (row_i % 2) * 0.5).astype(np.int32) % cols
    rng = np.random.default_rng(2306)
    b_var = rng.uniform(-0.08, 0.08, size=(rows, cols))[row_i, col_i]
    joint = np.maximum(np.exp(-((np.minimum(bx, 1.0 - bx)) / 0.032) ** 2.0), np.exp(-((np.minimum(by, 1.0 - by)) / 0.055) ** 2.0))
    moss = np.clip(fbm(S, [(6, 0.5), (18, 0.5)], seed=2307) - 0.54, 0.0, 1.0) * 0.85 * joint
    grit = fbm(S, [(48, 0.5), (160, 0.5)], seed=2308)
    pr = (0.52 + b_var + (grit - 0.5) * 0.06) * (1.0 - joint) + 0.34 * joint - moss * 0.14
    pg = (0.51 + b_var * 0.9 + (grit - 0.5) * 0.055) * (1.0 - joint) + 0.35 * joint + moss * 0.16
    pb = (0.48 + b_var * 0.85 + (grit - 0.5) * 0.05) * (1.0 - joint) + 0.31 * joint - moss * 0.12
    save_pbr_set(tex_dir, "deck_pavers", np.stack([pr, pg, pb], axis=-1),
                 np.clip(0.78 - joint * 0.68 + (grit - 0.5) * 0.16, 0.0, 1.0),
                 np.zeros((S, S), np.float32), np.clip(0.92 - joint * 0.56, 0.30, 1.0),
                 np.clip(0.18 - joint * 0.12, 0.06, 0.30), normal_strength=4.6)
    print("  [Silberhoehe] Rundown graffiti-covered green ramps + cracked slabs + mossy pavers complete.")


def main():
    overhaul_harzroll()
    overhaul_ochtersum()
    overhaul_silberhoehe()
    print("\n[Blender Overhaul 3-Parks] ALL 3 PARKS COMPLETE!")


if __name__ == "__main__":
    main()
