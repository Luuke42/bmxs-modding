#!/usr/bin/env python3
"""
Syncs the web game rider `play/assets/luuke_rider.glb` with our AAA Luuke Character Pack assets:
  - Preserves exact 52-bone `StreetRiderArmature` Mixamo rig & `Luuke_TSG_White` / `Luuke_TSG_Black` toggles
    expected by `play/src/skaterRig.js`.
  - Mounts our sculpted AAA `Human_Hat_TSG_Evolution_White.fbx`, `Human_Hat_TSG_Evolution_Black.fbx`
    (true 3D boolean stadium vents, EPS liner, outlined wearer's-right TSG badge, flush crimson/black straps!),
    and `Human_Eyewear_Luuke_Glasses_Black.fbx` (sleek rectangular-panto dark gunmetal frames) cleanly onto
    `street_rider.glb`'s measured Head/skull landmarks.
  - Upgrades Luuke's fair skin + crisp sandy-blonde mustache/soul-patch/goatee, clean white V-neck tee,
    washed light-ash-grey jeans + 3D black belt/silver buckle/5 loops, and clean matte-black/white skate shoes!

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python tools/update_luuke_web_glb.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
import numpy as np
from PIL import Image, ImageFilter

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_GLB = os.path.join(ROOT_DIR, "play", "assets", "street_rider.glb")
OUT_GLB = os.path.join(ROOT_DIR, "play", "assets", "luuke_rider.glb")
MOD_DIR = os.path.join(ROOT_DIR, "mods", "luuke-character")
FBX_DIR = os.path.join(MOD_DIR, "fbx")
TEX_DIR = os.path.join(MOD_DIR, "textures")
EXTRACTED_DIR = os.path.join(MOD_DIR, "extracted")


def _make_pbr_mat(name, base_color=(0.8, 0.8, 0.8, 1.0), alb_path=None, nrm_path=None,
                  roughness=0.65, metallic=0.0, nrm_strength=0.65, sheen=0.0):
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if sheen > 0.0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if alb_path and os.path.exists(alb_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(alb_path, check_existing=True)
        tex.image.colorspace_settings.name = "sRGB"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if nrm_path and os.path.exists(nrm_path):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(nrm_path, check_existing=True)
        ntex.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nrm_strength
        nt.links.new(ntex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _set_obj_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def _skin_rigid_to_bone(obj, arm_obj, bone_name):
    obj.parent = arm_obj
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    vg.add([v.index for v in obj.data.vertices], 1.0, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


def _assign_smooth_waist_weights(obj, arm_obj):
    obj.parent = arm_obj
    vg = obj.vertex_groups.get("Hips") or obj.vertex_groups.new(name="Hips")
    vg_sp = obj.vertex_groups.get("Spine") or obj.vertex_groups.new(name="Spine")
    for v in obj.data.vertices:
        t = max(0.0, min(1.0, (v.co.z - 0.935) / 0.045))
        vg.add([v.index], 1.0 - t * 0.25, "REPLACE")
        if t > 0.0:
            vg_sp.add([v.index], t * 0.25, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


def _build_web_textures():
    """Generate crisp web-rider skin, shirt, ash-grey jeans & matte-black shoes textures."""
    paths = {}
    # 1. Fair Luuke skin + unmistakable sandy-blonde mustache, neat soul patch & trimmed chin goatee!
    src_skin = os.path.join(EXTRACTED_DIR, "StreetRider_skin.png")
    skin_arr = np.array(Image.open(src_skin).convert("RGB"), dtype=np.float32)
    h, w, _ = skin_arr.shape
    clean_patch = skin_arr[200:450, 120:380]
    clean_mean = clean_patch.mean(axis=(0, 1))
    fair_gain = np.array([1.07, 1.02, 1.00], dtype=np.float32)
    lum = skin_arr.mean(axis=-1)
    yy, xx = np.mgrid[0:h, 0:w]
    beard_zone = (xx > 800) & (xx < 1015) & (yy > 380) & (yy < 650)
    nape_zone = (xx > 720) & (yy > 880)
    dark_mask = np.clip((clean_mean.mean() - 12.0 - lum) / 48.0, 0.0, 1.0)
    skin_clean = skin_arr * fair_gain

    rng_b = np.random.default_rng(4242)
    blonde_beard_col = np.array([124.0, 92.0, 58.0], dtype=np.float32)
    hair_grain = rng_b.uniform(0.0, 1.0, (h, w)).astype(np.float32)
    hair_strand = (hair_grain > 0.26).astype(np.float32) * rng_b.uniform(0.68, 1.0, (h, w)).astype(np.float32)
    face_cy = 528.7
    in_stache = ((xx - 902.0) / 11.5) ** 2 + ((yy - face_cy) / 36.0) ** 2 <= 1.0
    in_soul = ((xx - 933.0) / 7.5) ** 2 + ((yy - face_cy) / 11.5) ** 2 <= 1.0
    in_goatee = ((xx - 964.0) / 25.0) ** 2 + ((yy - face_cy) / 38.0) ** 2 <= 1.0
    stache_m = np.array(Image.fromarray((in_stache.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    soul_m = np.array(Image.fromarray((in_soul.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), dtype=np.float32) / 255.0
    goatee_m = np.array(Image.fromarray((in_goatee.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), dtype=np.float32) / 255.0
    keep_hair = np.clip(0.95 * stache_m + 0.90 * soul_m + 0.88 * goatee_m, 0.0, 1.0)
    keep_hair = keep_hair * (0.45 + 0.55 * hair_strand)

    target_skin = clean_mean * fair_gain
    out_skin = skin_clean.copy()
    bm = beard_zone.astype(np.float32) * dark_mask
    for c in range(3):
        no_hair = skin_clean[..., c] * (1.0 - bm * 0.92) + target_skin[c] * (bm * 0.92)
        out_skin[..., c] = no_hair * (1.0 - keep_hair * 0.82) + (blonde_beard_col[c] - (1.0 - hair_grain) * 18.0) * (keep_hair * 0.82)
    nm = nape_zone.astype(np.float32) * dark_mask
    for c in range(3):
        out_skin[..., c] = out_skin[..., c] * (1.0 - nm * 0.72) + (blonde_beard_col[c] * 0.92) * (nm * 0.72)
    p_skin = os.path.join(EXTRACTED_DIR, "web_luuke_skin.png")
    Image.fromarray(np.clip(out_skin, 0, 255).astype(np.uint8), "RGB").save(p_skin)
    paths["skin"] = p_skin

    # 2. Clean White Cotton Tee
    c_alb = np.array(Image.open(os.path.join(EXTRACTED_DIR, "cotton_alb.png")).convert("RGB"), dtype=np.float32)
    c_lum = c_alb.mean(axis=-1, keepdims=True)
    c_det = np.clip(c_lum / max(1.0, c_lum.mean()), 0.88, 1.06)
    p_shirt = os.path.join(EXTRACTED_DIR, "web_luuke_shirt.png")
    Image.fromarray(np.clip(np.array([239.0, 237.0, 232.0], dtype=np.float32)[None, None, :] * c_det, 0, 255).astype(np.uint8), "RGB").save(p_shirt)
    paths["shirt_alb"] = p_shirt
    paths["shirt_nrm"] = os.path.join(EXTRACTED_DIR, "cotton_nrm.png")

    # 3. Washed Light-Ash-Grey Slim Denim
    d_alb = np.array(Image.open(os.path.join(EXTRACTED_DIR, "denim_alb.png")).convert("RGB"), dtype=np.float32)
    d_lum = d_alb.mean(axis=-1, keepdims=True)
    d_det = np.clip(d_lum / max(1.0, d_lum.mean()), 0.80, 1.16)
    dy_g = np.linspace(0, 1, d_alb.shape[0], dtype=np.float32)[:, None, None]
    fade = 1.0 + 0.06 * np.sin(dy_g * math.pi)
    p_jeans = os.path.join(EXTRACTED_DIR, "web_luuke_jeans.png")
    Image.fromarray(np.clip(np.array([150.0, 153.0, 157.0], dtype=np.float32)[None, None, :] * d_det * fade, 0, 255).astype(np.uint8), "RGB").save(p_jeans)
    paths["jeans_alb"] = p_jeans
    paths["jeans_nrm"] = os.path.join(EXTRACTED_DIR, "denim_nrm.png")

    # 4. Clean Matte Black Suede Shoes (ZERO blotchy camo!)
    sh_alb = np.array(Image.open(os.path.join(EXTRACTED_DIR, "shoe_alb.png")).convert("RGB"), dtype=np.float32)
    sh_lum = sh_alb.mean(axis=-1, keepdims=True)
    sh_det = np.clip(sh_lum / max(1.0, sh_lum.mean()), 0.90, 1.08)
    p_shoe = os.path.join(EXTRACTED_DIR, "web_luuke_shoes.png")
    Image.fromarray(np.clip(np.array([20.0, 21.0, 24.0], dtype=np.float32)[None, None, :] * sh_det, 0, 255).astype(np.uint8), "RGB").save(p_shoe)
    paths["shoe_alb"] = p_shoe
    paths["shoe_nrm"] = os.path.join(EXTRACTED_DIR, "shoe_nrm.png")
    return paths


def _sculpt_vneck_and_clearance(shirt_obj, skin_obj):
    bm_sk = bmesh.new()
    bm_sk.from_mesh(skin_obj.data)
    for v in bm_sk.verts:
        p = v.co
        if v.is_boundary and 1.355 <= p.z <= 1.395 and p.y < -0.015 and abs(p.x) < 0.12:
            p.z -= 0.032
            p.y += 0.004
        if 1.34 <= p.z <= 1.465 and abs(p.x) > 0.075:
            t = min(1.0, (abs(p.x) - 0.075) / 0.045) * min(1.0, (1.465 - p.z) / 0.035)
            p.z -= 0.006 * t
            if p.y < 0.02:
                p.y += 0.005 * t
    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    bm_sk.to_mesh(skin_obj.data)
    bm_sk.free()

    bm = bmesh.new()
    bm.from_mesh(shirt_obj.data)
    for v in bm.verts:
        p = v.co
        if p.y < -0.045 and p.z > 1.375 and abs(p.x) < 0.078:
            nx = abs(p.x) / 0.078
            v_shape = max(0.0, 1.0 - nx) ** 1.65
            z_w = max(0.0, min(1.0, (p.z - 1.375) / 0.055))
            p.z -= 0.036 * v_shape * z_w
            p.y -= 0.009 * v_shape * z_w
        if p.z > 1.395 and 0.052 < abs(p.x) < 0.135 and p.y > -0.060:
            zw = min(1.0, (p.z - 1.395) / 0.045)
            xw = math.sin(math.pi * max(0.0, min(1.0, (abs(p.x) - 0.052) / 0.083)))
            cw = zw * xw
            p.x -= math.copysign(0.015 * cw, p.x)
            p.z += 0.014 * cw
            if p.y < 0.0:
                p.y -= 0.005 * cw
        if p.z < 1.08:
            t_hem = max(0.0, min(1.0, (1.08 - p.z) / 0.225))
            p.z += 0.072 * (t_hem ** 1.15)
            rad = math.hypot(p.x, p.y)
            if rad > 0.01:
                flare = 0.009 * (t_hem ** 1.3)
                p.x += (p.x / rad) * flare
                p.y += (p.y / rad) * flare
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(shirt_obj.data)
    bm.free()

    kd = KDTree(len(skin_obj.data.vertices))
    for i, sv in enumerate(skin_obj.data.vertices):
        kd.insert(sv.co, i)
    kd.balance()
    skin_vg_names = [vg.name for vg in skin_obj.vertex_groups]
    for gname in skin_vg_names:
        if shirt_obj.vertex_groups.get(gname) is None:
            shirt_obj.vertex_groups.new(name=gname)
    shirt_all_vgs = list(shirt_obj.vertex_groups)
    for v in shirt_obj.data.vertices:
        if v.co.z > 1.395 and abs(v.co.x) < 0.13:
            _co_sk, idx_sk, dist = kd.find(v.co)
            if dist < 0.055:
                sv = skin_obj.data.vertices[idx_sk]
                sw_map = {}
                w_sum = 0.0
                for g in sv.groups:
                    if g.weight > 1e-5:
                        gn = skin_vg_names[g.group]
                        sw_map[gn] = g.weight
                        w_sum += g.weight
                if w_sum > 1e-5:
                    for vg in shirt_all_vgs:
                        vg.remove([v.index])
                    for gn, wt in sw_map.items():
                        shirt_obj.vertex_groups[gn].add([v.index], wt / w_sum, "REPLACE")


def _build_leather_belt(jeans_obj, belt_mat, buckle_mat, loop_mat, arm_obj):
    pts = [v.co for v in jeans_obj.data.vertices if 0.922 <= v.co.z <= 0.960]
    n_seg = 40
    cx = sum(p.x for p in pts) / len(pts)
    cy = sum(p.y for p in pts) / len(pts)
    radii = []
    for i in range(n_seg):
        ang = (i / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        best = 0.11
        for p in pts:
            pa = math.atan2(p.y - cy, p.x - cx)
            diff = abs((pa - ang + math.pi) % (2 * math.pi) - math.pi)
            if diff < 0.22:
                d = (p.x - cx) * ca + (p.y - cy) * sa
                if d > best:
                    best = d
        radii.append(best + 0.0045)
    radii_s = [0.25 * radii[(i - 1) % n_seg] + 0.50 * radii[i] + 0.25 * radii[(i + 1) % n_seg] for i in range(n_seg)]

    bm = bmesh.new()
    z0, z1 = 0.924, 0.958
    t_b = 0.0055
    ring_i0, ring_i1, ring_o0, ring_o1 = [], [], [], []
    for i in range(n_seg):
        ang = (i / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        r = radii_s[i]
        ring_i0.append(bm.verts.new((cx + ca * r, cy + sa * r, z0)))
        ring_i1.append(bm.verts.new((cx + ca * r, cy + sa * r, z1)))
        ring_o0.append(bm.verts.new((cx + ca * (r + t_b), cy + sa * (r + t_b), z0)))
        ring_o1.append(bm.verts.new((cx + ca * (r + t_b), cy + sa * (r + t_b), z1)))
    for i in range(n_seg):
        j = (i + 1) % n_seg
        for q in (
            (ring_o0[i], ring_o0[j], ring_o1[j], ring_o1[i]),
            (ring_i1[i], ring_i1[j], ring_i0[j], ring_i0[i]),
            (ring_o1[i], ring_o1[j], ring_i1[j], ring_i1[i]),
            (ring_i0[i], ring_i0[j], ring_o0[j], ring_o0[i]),
        ):
            f = bm.faces.new(q)
            f.material_index = 0
            f.smooth = True

    r_front = radii_s[int(n_seg * 0.75)] + t_b
    bk_m = Matrix.Translation((cx, cy - r_front - 0.003, 0.5 * (z0 + z1))) @ Matrix.Diagonal((0.044, 0.009, 0.040, 1.0))
    bk = bmesh.ops.create_cube(bm, size=1.0, matrix=bk_m)
    for v in bk["verts"]:
        for f in v.link_faces:
            f.material_index = 1

    for ld in (25, 110, 180, 250, 335):
        idx = int(round((ld / 360.0) * n_seg)) % n_seg
        ang = (idx / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        r = radii_s[idx] + t_b + 0.002
        lp_m = Matrix.Translation((cx + ca * r, cy + sa * r, 0.5 * (z0 + z1))) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Diagonal((0.006, 0.013, 0.046, 1.0))
        lp = bmesh.ops.create_cube(bm, size=1.0, matrix=lp_m)
        for v in lp["verts"]:
            for f in v.link_faces:
                f.material_index = 2

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Luuke_Belt")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Luuke_Belt", mesh)
    bpy.context.collection.objects.link(obj)
    for m in (belt_mat, buckle_mat, loop_mat):
        obj.data.materials.append(m)
    _assign_smooth_waist_weights(obj, arm_obj)
    return obj


def _import_aaa_head_asset(fbx_path, new_name, mat, arm_obj, target_eye_pos, target_scale):
    """
    Import a head-local AAA FBX (exported relative to Matt_Bust HEAD_BONE_BLENDER = (0, +0.0443, 1.53628),
    where Matt_Bust eye center in head-local coords is (0, -0.1254, +0.1014)) and align it cleanly
    onto street_rider.glb's exact eye/head landmark `target_eye_pos`!
    """
    prev = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=fbx_path)
    objs = [o for o in bpy.data.objects if o not in prev and o.type == "MESH"]
    assert len(objs) == 1, f"Expected 1 mesh in {fbx_path}, got {len(objs)}"
    obj = objs[0]
    obj.name = new_name
    obj.data.name = new_name

    # Bake current import transform into mesh vertices
    mw = obj.matrix_world.copy()
    obj.data.transform(mw)
    obj.matrix_world = Matrix.Identity(4)

    # Matt_Bust head-local eye midpoint: (0, -0.0811 - 0.0443, 1.6377 - 1.53628) = (0, -0.1254, 0.1014)
    src_eye_mid = Vector((0.0, -0.1254, 0.1014))
    sx, sy, sz = target_scale
    for v in obj.data.vertices:
        rel = v.co - src_eye_mid
        v.co = Vector((
            target_eye_pos.x + rel.x * sx,
            target_eye_pos.y + rel.y * sy,
            target_eye_pos.z + rel.z * sz,
        ))
    obj.data.update()
    _set_obj_mat(obj, mat)
    _skin_rigid_to_bone(obj, arm_obj, "Head")
    return obj


def main():
    print("[LuukeWebGLB] Upgrading play/assets/luuke_rider.glb with AAA TSG helmets, glasses & textures...")
    tex = _build_web_textures()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)

    for drop_name in ("StreetRider_Cap", "StreetRider_CapEmblem", "Icosphere", "Cylinder"):
        obj = bpy.data.objects.get(drop_name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)

    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    arm.name = "StreetRiderArmature"

    # Measure street_rider eye midpoint & head dimensions for exact AAA headgear fitting
    eyes_obj = bpy.data.objects["StreetRider_Eyes"]
    e_pts = [eyes_obj.matrix_world @ v.co for v in eyes_obj.data.vertices]
    eye_mid = Vector((
        0.5 * (min(p.x for p in e_pts) + max(p.x for p in e_pts)),
        min(p.y for p in e_pts),   # front corneal pole Y (~ -0.140)
        0.5 * (min(p.z for p in e_pts) + max(p.z for p in e_pts)),
    ))
    print(f"  Measured street_rider front eye midpoint: {tuple(round(v, 4) for v in eye_mid)}")

    mat_skin = _make_pbr_mat("Luuke_Skin", alb_path=tex["skin"], roughness=0.58)
    mat_shirt = _make_pbr_mat("Luuke_TShirt", alb_path=tex["shirt_alb"], nrm_path=tex["shirt_nrm"], roughness=0.84, nrm_strength=0.65, sheen=0.32)
    mat_jeans = _make_pbr_mat("Luuke_Jeans", alb_path=tex["jeans_alb"], nrm_path=tex["jeans_nrm"], roughness=0.86, nrm_strength=0.78, sheen=0.22)
    mat_shoe = _make_pbr_mat("Luuke_Shoes", alb_path=tex["shoe_alb"], nrm_path=tex["shoe_nrm"], roughness=0.84, nrm_strength=0.45)
    mat_sole = _make_pbr_mat("Luuke_ShoeSole", base_color=(0.06, 0.06, 0.065, 1.0), roughness=0.78)
    mat_fox = _make_pbr_mat("Luuke_ShoeFoxing", base_color=(0.91, 0.90, 0.88, 1.0), roughness=0.68)
    mat_lace = _make_pbr_mat("Luuke_ShoeLaces", base_color=(0.06, 0.06, 0.07, 1.0), roughness=0.90)
    mat_hair = _make_pbr_mat("Luuke_HairBeard_Mat", base_color=(0.42, 0.32, 0.21, 1.0), roughness=0.84)
    mat_belt = _make_pbr_mat("Luuke_Belt_Mat", base_color=(0.045, 0.045, 0.05, 1.0), roughness=0.45)
    mat_buckle = _make_pbr_mat("Luuke_BeltBuckle_Mat", base_color=(0.78, 0.80, 0.83, 1.0), roughness=0.22, metallic=0.92)

    mat_tsg_w = _make_pbr_mat(
        "Luuke_TSG_White_Mat",
        alb_path=os.path.join(TEX_DIR, "luuke_tsg_white_alb.png"),
        nrm_path=os.path.join(TEX_DIR, "luuke_tsg_nrm.png"),
        roughness=0.52,
        nrm_strength=0.55,
    )
    mat_tsg_b = _make_pbr_mat(
        "Luuke_TSG_Black_Mat",
        alb_path=os.path.join(TEX_DIR, "luuke_tsg_black_alb.png"),
        nrm_path=os.path.join(TEX_DIR, "luuke_tsg_nrm.png"),
        roughness=0.54,
        nrm_strength=0.55,
    )
    mat_glasses = _make_pbr_mat(
        "Luuke_GlassesFrame_Mat",
        alb_path=os.path.join(TEX_DIR, "luuke_glasses_alb.png"),
        roughness=0.28,
        metallic=0.86,
    )

    rename_map = {
        "StreetRider_Skin": ("Luuke_Skin", mat_skin),
        "StreetRider_TShirt": ("Luuke_TShirt", mat_shirt),
        "StreetRider_Jeans": ("Luuke_Jeans", mat_jeans),
        "StreetRider_Shoes": ("Luuke_Shoes", mat_shoe),
        "StreetRider_ShoeSole": ("Luuke_ShoeSole", mat_sole),
        "StreetRider_ShoeFoxing": ("Luuke_ShoeFoxing", mat_fox),
        "StreetRider_ShoeLaces": ("Luuke_ShoeLaces", mat_lace),
        "StreetRider_Eyes": ("Luuke_Eyes", None),
        "StreetRider_Eyebrows": ("Luuke_Eyebrows", mat_hair),
        "StreetRider_Eyelashes": ("Luuke_Eyelashes", mat_hair),
    }
    for old, (new, mat) in rename_map.items():
        obj = bpy.data.objects.get(old)
        if obj:
            obj.name = new
            if mat is not None:
                _set_obj_mat(obj, mat)

    shirt_obj = bpy.data.objects["Luuke_TShirt"]
    skin_obj = bpy.data.objects["Luuke_Skin"]
    jeans_obj = bpy.data.objects["Luuke_Jeans"]
    _sculpt_vneck_and_clearance(shirt_obj, skin_obj)
    _build_leather_belt(jeans_obj, mat_belt, mat_buckle, mat_jeans, arm)

    # Mount our AAA 3D Boolean-vent TSG White & Black helmets + sleek rectangular-panto glasses!
    # street_rider head is slightly rounder at forehead -> shift helmet +11mm forward & 1.07x depth for zero forehead clipping!
    helmet_eye_anchor = Vector((eye_mid.x, eye_mid.y + 0.000, eye_mid.z - 0.002))
    glasses_eye_anchor = Vector((eye_mid.x, eye_mid.y - 0.015, eye_mid.z - 0.002))
    _import_aaa_head_asset(
        os.path.join(FBX_DIR, "Human_Hat_TSG_Evolution_White.fbx"),
        "Luuke_TSG_White",
        mat_tsg_w,
        arm,
        helmet_eye_anchor,
        (1.06, 1.08, 1.03),
    )
    tsg_b = _import_aaa_head_asset(
        os.path.join(FBX_DIR, "Human_Hat_TSG_Evolution_Black.fbx"),
        "Luuke_TSG_Black",
        mat_tsg_b,
        arm,
        helmet_eye_anchor,
        (1.06, 1.08, 1.03),
    )
    _import_aaa_head_asset(
        os.path.join(FBX_DIR, "Human_Eyewear_Luuke_Glasses_Black.fbx"),
        "Luuke_GlassesFrame",
        mat_glasses,
        arm,
        glasses_eye_anchor,
        (0.92, 0.96, 0.94),
    )

    tsg_b.hide_render = True
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_def_bones=False,
    )
    print(f"[LuukeWebGLB] Exported {OUT_GLB} ({os.path.getsize(OUT_GLB):,} bytes, bones={len(arm.data.bones)})")

    # Optional quick visual verification render if WEB_GLB_PREVIEW_OUT env var is set
    prev_out = os.environ.get("WEB_GLB_PREVIEW_OUT")
    if prev_out:
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 16
        scene.cycles.use_denoising = False
        scene.render.resolution_x = 512
        scene.render.resolution_y = 512
        scene.world = bpy.data.worlds.new("WebPrevWorld")
        scene.world.use_nodes = True
        scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.28, 0.30, 0.34, 1.0)
        scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.85
        for nm, loc, energy in [("Key", (-1.0, -1.8, 2.2), 180.0), ("Fill", (1.3, -1.2, 1.8), 90.0)]:
            ld = bpy.data.lights.new(nm, type="AREA")
            ld.energy = energy
            ld.size = 1.4
            lo = bpy.data.objects.new(nm, ld)
            bpy.context.collection.objects.link(lo)
            lo.location = loc
            lo.rotation_euler = (Vector((0, 0, 1.55)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cd = bpy.data.cameras.new("Cam")
        cd.lens = 58
        co = bpy.data.objects.new("Cam", cd)
        bpy.context.collection.objects.link(co)
        scene.camera = co

        tmp_a = prev_out + "_a.png"
        tmp_b = prev_out + "_b.png"
        co.location = (-0.18, -0.58, 1.60)
        co.rotation_euler = (Vector((0, -0.06, 1.57)) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = tmp_a
        bpy.ops.render.render(write_still=True)

        co.location = (0.35, -2.35, 0.96)
        co.rotation_euler = (Vector((0, 0.0, 0.90)) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = tmp_b
        bpy.ops.render.render(write_still=True)

        im_a = Image.open(tmp_a).convert("RGB")
        im_b = Image.open(tmp_b).convert("RGB")
        sheet = Image.new("RGB", (1024, 512), (24, 26, 30))
        sheet.paste(im_a, (0, 0))
        sheet.paste(im_b, (512, 0))
        sheet.save(prev_out)
        for fp in (tmp_a, tmp_b):
            if os.path.exists(fp):
                os.remove(fp)
        print(f"[LuukeWebGLB] Saved preview -> {prev_out}")


if __name__ == "__main__":
    main()
