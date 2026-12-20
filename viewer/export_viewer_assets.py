#!/usr/bin/env python3
"""
Deterministic Blender 5.3 PBR Asset Exporter for the Luuke42 3D Viewer (viewer/index.html).

Exports clean, centered, upright, web-optimized GLB assets (< 15 MB each) and glTF-native
ORM (R=AO, G=Roughness=1-Smoothness, B=Metallic) variant textures into:
  - mods/mr-wilson-skatehalle/output/mr_wilson_skatehalle.glb  (Mr. Wilson Skatehalle + 15 murals/banners)
  - viewer/assets/*.glb                                        (Frames, Sprockets, Tires, Seats, Characters, Flannels)
  - viewer/assets/tex/*                                        (Web-optimized 512-1024px colorway textures + ORM)
  - viewer/assets/foliage/*.glb & *.png                        (AAA trees & shrubs for outdoor parks)

NEVER touches play/assets/*.glb, existing mods/*/output/*_skatepark.glb, version.json, or Unity files.

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python viewer/export_viewer_assets.py
"""

from __future__ import annotations

import json
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
from PIL import Image

VIEWER_DIR = Path(__file__).resolve().parent
ROOT = VIEWER_DIR.parent
MODS_DIR = ROOT / "mods"
ASSETS_DIR = VIEWER_DIR / "assets"
TEX_OUT_DIR = ASSETS_DIR / "tex"
FOLIAGE_OUT_DIR = ASSETS_DIR / "foliage"
MR_WILSON_GLB = MODS_DIR / "mr-wilson-skatehalle" / "output" / "mr_wilson_skatehalle.glb"

SDK_HUMAN = Path(
    r"C:\Users\roese\Documents\Modding\MashBoxMapsProject\Library\PackageCache\com.mg.mashbox.sdk@b563ae72dc\Runtime\Characters\Human"
)
HEAD_BONE_BLENDER = Vector((0.0, 0.0443, 1.53628))

for _d in (ASSETS_DIR, TEX_OUT_DIR, FOLIAGE_OUT_DIR):
    _d.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# 1. Image & HDRP MaskMap -> glTF ORM Conversion Utilities
# ==============================================================================

def _resize_pil(im: Image.Image, max_size: int) -> Image.Image:
    if max_size and max(im.size) > max_size:
        ratio = max_size / float(max(im.size))
        nw = max(4, int(round(im.width * ratio)))
        nh = max(4, int(round(im.height * ratio)))
        return im.resize((nw, nh), Image.Resampling.LANCZOS)
    return im


def prep_albedo(
    src: Path,
    dst: Path,
    max_size: int = 1024,
    keep_alpha: bool = False,
    ao_mask_path: Optional[Path] = None,
    ao_blend: float = 0.0,
    as_jpeg: bool = False,
    jpeg_quality: int = 86,
) -> Path:
    im = Image.open(src).convert("RGBA" if keep_alpha else "RGB")
    im = _resize_pil(im, max_size)
    if ao_mask_path and ao_blend > 0.0 and ao_mask_path.exists():
        am = Image.open(ao_mask_path).convert("RGBA").resize(im.size, Image.Resampling.LANCZOS)
        ao = np.asarray(am, dtype=np.float32)[..., 1:2] / 255.0
        arr = np.asarray(im, dtype=np.float32) / 255.0
        mul = 1.0 - (1.0 - ao) * ao_blend
        if keep_alpha:
            arr[..., :3] = np.clip(arr[..., :3] * mul, 0.0, 1.0)
        else:
            arr = np.clip(arr * mul, 0.0, 1.0)
        im = Image.fromarray((arr * 255.0 + 0.5).astype(np.uint8), mode=im.mode)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if as_jpeg and not keep_alpha:
        im.save(dst, format="JPEG", quality=jpeg_quality, optimize=True)
    else:
        im.save(dst, format="PNG", optimize=True)
    return dst


def prep_normal(src: Path, dst: Path, max_size: int = 512) -> Path:
    im = Image.open(src).convert("RGB")
    im = _resize_pil(im, max_size)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, format="PNG", optimize=True)
    return dst


def convert_hdrp_mask_to_orm(
    mask_path: Optional[Path],
    dst: Path,
    max_size: int = 512,
    metal_scale: float = 1.0,
    metal_force: Optional[float] = None,
    smooth_min: float = 0.0,
    smooth_max: float = 1.0,
    smooth_scale: float = 1.0,
    rough_force: Optional[float] = None,
    ao_strength: float = 1.0,
    rough_floor: float = 0.06,
    rough_ceil: float = 0.96,
) -> Path:
    """
    Convert Unity HDRP MaskMap (R=Metallic, G=AO, B=Detail, A=Smoothness) into
    glTF 2.0 ORM texture (R=Occlusion, G=Roughness = 1 - Smoothness, B=Metallic).
    """
    if mask_path and mask_path.exists():
        im = Image.open(mask_path).convert("RGBA")
        im = _resize_pil(im, max_size)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        h, w = arr.shape[0], arr.shape[1]
        r_m = arr[..., 0]
        g_ao = arr[..., 1]
        a_sm = arr[..., 3]
    else:
        h = w = 16
        r_m = np.zeros((h, w), dtype=np.float32)
        g_ao = np.ones((h, w), dtype=np.float32)
        a_sm = np.full((h, w), 0.4, dtype=np.float32)

    if metal_force is not None:
        metallic = np.full((h, w), float(metal_force), dtype=np.float32)
    else:
        metallic = np.clip(r_m * float(metal_scale), 0.0, 1.0)

    ao = np.clip(1.0 - (1.0 - g_ao) * float(ao_strength), 0.0, 1.0)

    if rough_force is not None:
        roughness = np.full((h, w), float(rough_force), dtype=np.float32)
    else:
        sm = np.clip((smooth_min + a_sm * (smooth_max - smooth_min)) * smooth_scale, 0.0, 0.98)
        roughness = np.clip(1.0 - sm, rough_floor, rough_ceil)

    orm = np.stack([ao, roughness, metallic], axis=-1)
    u8 = np.clip(orm * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(u8, mode="RGB").save(dst, format="PNG", optimize=True)
    return dst


# ==============================================================================
# 2. Blender Material & glTF Export Helpers
# ==============================================================================

def _get_or_create_gltf_ao_group() -> bpy.types.NodeTree:
    name = "glTF Material Output"
    ng = bpy.data.node_groups.get(name)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(name, "ShaderNodeTree")
    ng.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return ng


def make_gltf_pbr_mat(
    name: str,
    alb_path: Optional[Path] = None,
    nrm_path: Optional[Path] = None,
    orm_path: Optional[Path] = None,
    base_color: Tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    metallic: float = 0.0,
    roughness: float = 0.65,
    nrm_strength: float = 0.9,
    coat: float = 0.0,
    coat_roughness: float = 0.08,
    alpha_mode: str = "OPAQUE",  # OPAQUE | CLIP | BLEND
    alpha_cutoff: float = 0.45,
    double_sided: bool = False,
    emissive_color: Optional[Tuple[float, float, float]] = None,
    emissive_strength: float = 0.0,
    uv_scale: Optional[Tuple[float, float]] = None,
    uv_map_name: Optional[str] = None,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    vec_out = None
    if uv_map_name or uv_scale:
        if uv_map_name:
            uv_node = nt.nodes.new("ShaderNodeUVMap")
            uv_node.uv_map = uv_map_name
            vec_out = uv_node.outputs["UV"]
        else:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            vec_out = tc.outputs["UV"]
        if uv_scale:
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
            nt.links.new(vec_out, mp.inputs["Vector"])
            vec_out = mp.outputs["Vector"]

    tex_alb = None
    if alb_path and alb_path.exists():
        img = bpy.data.images.load(str(alb_path), check_existing=False)
        img.colorspace_settings.name = "sRGB"
        tex_alb = nt.nodes.new("ShaderNodeTexImage")
        tex_alb.image = img
        if vec_out:
            nt.links.new(vec_out, tex_alb.inputs["Vector"])
        nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_mode == "CLIP":
            gt = nt.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = alpha_cutoff
            nt.links.new(tex_alb.outputs["Alpha"], gt.inputs[0])
            nt.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])
        elif alpha_mode == "BLEND":
            nt.links.new(tex_alb.outputs["Alpha"], bsdf.inputs["Alpha"])

    if alpha_mode == "CLIP":
        mat.blend_method = "CLIP" if hasattr(mat, "blend_method") else "OPAQUE"
        if hasattr(mat, "alpha_threshold"):
            mat.alpha_threshold = alpha_cutoff
    elif alpha_mode == "BLEND":
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"

    if orm_path and orm_path.exists():
        img_o = bpy.data.images.load(str(orm_path), check_existing=False)
        img_o.colorspace_settings.name = "Non-Color"
        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = img_o
        if vec_out:
            nt.links.new(vec_out, t_orm.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        ao_node = nt.nodes.new("ShaderNodeGroup")
        ao_node.node_tree = _get_or_create_gltf_ao_group()
        nt.links.new(sep.outputs["Red"], ao_node.inputs["Occlusion"])

    if nrm_path and nrm_path.exists():
        img_n = bpy.data.images.load(str(nrm_path), check_existing=False)
        img_n.colorspace_settings.name = "Non-Color"
        t_nrm = nt.nodes.new("ShaderNodeTexImage")
        t_nrm.image = img_n
        if vec_out:
            nt.links.new(vec_out, t_nrm.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nrm_strength
        nt.links.new(t_nrm.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    if emissive_color is not None and emissive_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            if tex_alb is not None and emissive_color == (1.0, 1.0, 1.0):
                nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Emission Color"])
            else:
                bsdf.inputs["Emission Color"].default_value = (*emissive_color, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emissive_strength

    return mat


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_fbx_clean_mesh(fbx_path: Path, name: str) -> bpy.types.Object:
    """Import FBX via Blender 5.3 ufbx importer, bake evaluated world transform into a static mesh."""
    prev = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=str(fbx_path))
    new_objs = [o for o in bpy.data.objects if o not in prev]
    meshes = [o for o in new_objs if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh imported from {fbx_path}")

    deps = bpy.context.evaluated_depsgraph_get()
    baked_objs: List[bpy.types.Object] = []
    for src in meshes:
        eo = src.evaluated_get(deps)
        me = bpy.data.meshes.new_from_object(eo, preserve_all_data_layers=True, depsgraph=deps)
        me.transform(eo.matrix_world)
        me.materials.clear()
        bo = bpy.data.objects.new(name if len(meshes) == 1 else f"{name}_{src.name}", me)
        bpy.context.collection.objects.link(bo)
        baked_objs.append(bo)

    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)

    if len(baked_objs) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for bo in baked_objs:
            bo.select_set(True)
        bpy.context.view_layer.objects.active = baked_objs[0]
        bpy.ops.object.join()
        res = bpy.context.view_layer.objects.active
        res.name = name
        res.data.name = name
        return res
    baked_objs[0].name = name
    baked_objs[0].data.name = name
    return baked_objs[0]


def transform_and_center(
    objs: Sequence[bpy.types.Object],
    rot_euler_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    center_xy: bool = True,
    center_z: bool = True,
    ground_z_zero: bool = False,
) -> Tuple[Vector, Vector]:
    rx, ry, rz = [math.radians(a) for a in rot_euler_deg]
    rmat = Euler((rx, ry, rz), "XYZ").to_matrix().to_4x4()
    if any(abs(a) > 1e-6 for a in rot_euler_deg):
        for o in objs:
            o.data.transform(rmat)

    all_pts = [v.co for o in objs for v in o.data.vertices]
    mn = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
    mx = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
    dx = -0.5 * (mn.x + mx.x) if center_xy else 0.0
    dy = -0.5 * (mn.y + mx.y) if center_xy else 0.0
    if ground_z_zero:
        dz = -mn.z
    elif center_z:
        dz = -0.5 * (mn.z + mx.z)
    else:
        dz = 0.0
    tmat = Matrix.Translation((dx, dy, dz))
    for o in objs:
        o.data.transform(tmat)
        o.data.update()

    mn2 = mn + Vector((dx, dy, dz))
    mx2 = mx + Vector((dx, dy, dz))
    return mn2, mx2


def export_glb(objs: Sequence[bpy.types.Object], out_path: Path, jpeg_quality: int = 86) -> float:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_jpeg_quality=jpeg_quality,
        export_animations=False,
    )
    mb = out_path.stat().st_size / (1024.0 * 1024.0)
    print(f"  [GLB] {out_path.relative_to(ROOT)} -> {mb:.2f} MB")
    if mb >= 15.0:
        raise RuntimeError(f"GLB {out_path.name} is {mb:.2f} MB (>= 15 MB limit)!")
    return mb


# ==============================================================================
# 3. Park: Mr. Wilson Skatehalle (OBJ -> AAA Embedded-PBR GLB + 15 Decals)
# ==============================================================================

def export_mr_wilson(tmp: Path) -> None:
    print("\n=== [1/7] Exporting Mr. Wilson Skatehalle GLB ===")
    mw_dir = MODS_DIR / "mr-wilson-skatehalle"
    obj_path = mw_dir / "output" / "mr_wilson_skatehalle.obj"
    tex_dir = mw_dir / "output" / "textures"
    if not obj_path.exists():
        raise FileNotFoundError(obj_path)

    reset_scene()
    bpy.ops.wm.obj_import(filepath=str(obj_path), use_split_objects=True, use_split_groups=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Exact 21 PBR material specs from MrWilsonHdrpMapBuilder.cs
    # (mat_name, tex_prefix, uv_tile, metallic_default, smooth_default, nrm_strength, emissive_col, emissive_str)
    PBR_SPECS = [
        ("Mat_MW_BirchPlywood",  "birch_plywood",      0.85, 0.00, 0.45, 0.85, None, 0.0),
        ("Mat_MW_BirchFloor",    "birch_floor",        0.80, 0.00, 0.43, 0.85, None, 0.0),
        ("Mat_MW_RawWood",       "raw_wood_side",      0.85, 0.00, 0.28, 0.95, None, 0.0),
        ("Mat_MW_ConcreteBowl",  "concrete_bowl",      0.75, 0.00, 0.54, 0.80, None, 0.0),
        ("Mat_MW_ConcreteDeck",  "concrete_deck",      0.80, 0.00, 0.34, 0.90, None, 0.0),
        ("Mat_MW_PlasterWhite",  "plaster_wall_white", 0.65, 0.00, 0.18, 0.95, None, 0.0),
        ("Mat_MW_PlasterOchre",  "plaster_dado_ochre", 0.75, 0.00, 0.26, 0.95, None, 0.0),
        ("Mat_MW_BrickPatch",    "brick_patch",        0.85, 0.00, 0.18, 1.05, None, 0.0),
        ("Mat_MW_GlassBlocks",   "glass_blocks",       0.75, 0.00, 0.78, 0.85, (0.86, 0.93, 1.0), 0.75),
        ("Mat_MW_SkylightGlass", "skylight_glass",     0.55, 0.00, 0.76, 0.55, (0.90, 0.96, 1.0), 1.45),
        ("Mat_MW_CraneOlive",    "crane_olive_steel",  0.85, 0.52, 0.46, 0.90, None, 0.0),
        ("Mat_MW_RoofTruss",     "roof_truss_steel",   0.75, 0.22, 0.30, 0.85, None, 0.0),
        ("Mat_MW_CopingSteel",   "coping_steel",       1.25, 0.90, 0.72, 0.70, None, 0.0),
        ("Mat_MW_DarkSteel",     "dark_steel",         1.00, 0.76, 0.48, 0.85, None, 0.0),
        ("Mat_MW_CoffinBlack",   "coffin_black",       0.90, 0.00, 0.34, 0.85, None, 0.0),
        ("Mat_MW_CrimsonRed",    "crimson_red",        0.95, 0.00, 0.44, 0.80, None, 0.0),
        ("Mat_MW_WallrideGrey",  "wallride_grey",      0.85, 0.00, 0.38, 0.80, None, 0.0),
        ("Mat_MW_HeaterBlue",    "heater_blue",        1.00, 0.56, 0.52, 0.90, None, 0.0),
        ("Mat_MW_CheckTile",     "bowl_check_tile",    1.00, 0.00, 0.76, 0.95, None, 0.0),
        ("Mat_MW_SofaFabric",    "sofa_fabric",        1.10, 0.00, 0.22, 0.90, None, 0.0),
        ("Mat_MW_DentilPlaster", "dentil_plaster",     0.90, 0.00, 0.18, 0.90, None, 0.0),
    ]

    mw_tmp = tmp / "mr_wilson"
    mw_tmp.mkdir(parents=True, exist_ok=True)
    mats: Dict[str, bpy.types.Material] = {}

    for mname, prefix, tile, m_def, sm_def, n_str, em_col, em_str in PBR_SPECS:
        # Keep key surfaces crisp (512px JPEG albedo + 512px PNG normal + 256px ORM) for lean ~6-8 MB GLB
        alb_res = 768 if prefix in ("birch_plywood", "birch_floor", "concrete_bowl", "plaster_wall_white", "plaster_dado_ochre") else 512
        nrm_res = 512 if alb_res == 768 else 384
        alb_p = prep_albedo(tex_dir / f"{prefix}_albedo.png", mw_tmp / f"{prefix}_alb.jpg", max_size=alb_res, as_jpeg=True, jpeg_quality=84)
        nrm_p = prep_normal(tex_dir / f"{prefix}_normal.png", mw_tmp / f"{prefix}_nrm.png", max_size=nrm_res)
        msk_src = tex_dir / f"{prefix}_hdrp_maskmap.png"
        orm_p = convert_hdrp_mask_to_orm(
            msk_src if msk_src.exists() else None,
            mw_tmp / f"{prefix}_orm.png",
            max_size=256,
            metal_force=0.0 if m_def <= 0.01 else None,
            metal_scale=max(0.5, m_def) if m_def > 0.01 else 0.0,
            smooth_min=0.08,
            smooth_max=min(0.92, max(0.38, sm_def + 0.18)),
        )
        mats[mname] = make_gltf_pbr_mat(
            mname,
            alb_path=alb_p,
            nrm_path=nrm_p,
            orm_path=orm_p,
            nrm_strength=n_str,
            emissive_color=em_col,
            emissive_strength=em_str,
            uv_scale=(tile, tile),
        )

    mats["Mat_MW_EmissiveLamp"] = make_gltf_pbr_mat(
        "Mat_MW_EmissiveLamp",
        base_color=(1.0, 0.97, 0.90, 1.0),
        metallic=0.0,
        roughness=0.22,
        emissive_color=(1.0, 0.99, 0.95),
        emissive_strength=4.2,
    )

    # 19 reference murals, banners & clubhouse signs matching MrWilsonHdrpMapBuilder.cs
    DECAL_MATS = [
        ("Mat_MW_BuildRamps",      "decal_build_ramps_not_bombs.png", 0.84, True,  True,  768, None, 0.0),
        ("Mat_MW_GrobbShop",       "decal_grobb_shop.png",            0.76, False, True,  512, None, 0.0),
        ("Mat_MW_Rauchen",         "decal_rauchen_verboten.png",      0.74, False, True,  512, None, 0.0),
        ("Mat_MW_BannerWilson",    "decal_banner_mr_wilson.png",      0.78, False, True,  768, None, 0.0),
        ("Mat_MW_BannerPavel",     "decal_banner_pavel.png",          0.78, False, True,  512, None, 0.0),
        ("Mat_MW_BannerGroessen",  "decal_banner_groessenwahnsinn.png", 0.78, False, True, 768, None, 0.0),
        ("Mat_MW_BannerMob",       "decal_banner_west_mob.png",       0.78, False, True,  512, None, 0.0),
        ("Mat_MW_BannerKassel",    "decal_banner_west_kassel.png",    0.78, False, True,  512, None, 0.0),
        ("Mat_MW_BannerRollo",     "decal_banner_west_rollo.png",     0.78, False, True,  512, None, 0.0),
        ("Mat_MW_BannerJonathon",  "decal_banner_jonathon.png",       0.78, False, True,  512, None, 0.0),
        ("Mat_MW_BannerWellBeing", "decal_banner_wellbeing.png",      0.78, False, True,  512, None, 0.0),
        ("Mat_MW_SignShopTheke",   "decal_sign_shop_theke.png",       0.72, False, True,  512, None, 0.0),
        ("Mat_MW_SignJugendraum",  "decal_sign_jugendraum.png",       0.72, False, True,  512, None, 0.0),
        ("Mat_MW_CraneAbus",       "decal_crane_abus.png",            0.66, False, True,  384, None, 0.0),
        ("Mat_MW_Crane10000kp",    "decal_crane_10000kp.png",         0.66, False, True,  384, None, 0.0),
        ("Mat_MW_Fire112",         "decal_fire_112.png",              0.62, False, True,  256, None, 0.0),
        ("Mat_MW_ExitGreen",       "decal_exit_green.png",            0.42, False, True,  256, (0.35, 1.0, 0.55), 1.15),
        ("Mat_MW_PhotoCollage",    "decal_photo_collage.png",         0.70, False, True,  512, None, 0.0),
        ("Mat_MW_CoffinStickers",  "decal_coffin_stickers.png",       0.70, False, True,  512, None, 0.0),
    ]
    for mname, fname, rough, clip, dbl, res, em_col, em_str in DECAL_MATS:
        src = tex_dir / fname
        if clip:
            dp = prep_albedo(src, mw_tmp / fname, max_size=res, keep_alpha=True, as_jpeg=False)
        else:
            dp = prep_albedo(src, mw_tmp / (Path(fname).stem + ".jpg"), max_size=res, keep_alpha=False, as_jpeg=True, jpeg_quality=86)
        mats[mname] = make_gltf_pbr_mat(
            mname,
            alb_path=dp,
            roughness=rough,
            metallic=0.0,
            alpha_mode="CLIP" if clip else "OPAQUE",
            alpha_cutoff=0.42,
            double_sided=dbl,
            emissive_color=em_col,
            emissive_strength=em_str,
        )

    def resolve_mat(obj_name: str) -> str:
        n = obj_name.lower()
        if "emissive_lamp" in n: return "Mat_MW_EmissiveLamp"
        if "skylight_glass" in n: return "Mat_MW_SkylightGlass"
        if "glass_blocks" in n: return "Mat_MW_GlassBlocks"
        if "plaster_dado_ochre" in n: return "Mat_MW_PlasterOchre"
        if "plaster_wall_white" in n: return "Mat_MW_PlasterWhite"
        if "dentil_plaster" in n: return "Mat_MW_DentilPlaster"
        if "brick_patch" in n: return "Mat_MW_BrickPatch"
        if "concrete_bowl" in n: return "Mat_MW_ConcreteBowl"
        if "concrete_deck" in n: return "Mat_MW_ConcreteDeck"
        if "birch_floor" in n: return "Mat_MW_BirchFloor"
        if "birch_plywood" in n: return "Mat_MW_BirchPlywood"
        if "raw_wood_side" in n: return "Mat_MW_RawWood"
        if "crane_olive_steel" in n: return "Mat_MW_CraneOlive"
        if "roof_truss_steel" in n: return "Mat_MW_RoofTruss"
        if "coping_steel" in n: return "Mat_MW_CopingSteel"
        if "dark_steel" in n: return "Mat_MW_DarkSteel"
        if "coffin_top" in n: return "Mat_MW_CoffinTop"
        if "coffin_black" in n: return "Mat_MW_CoffinBlack"
        if "crimson_red" in n: return "Mat_MW_CrimsonRed"
        if "wallride_grey" in n: return "Mat_MW_WallrideGrey"
        if "heater_blue" in n: return "Mat_MW_HeaterBlue"
        if "bowl_check_tile" in n: return "Mat_MW_CheckTile"
        if "sofa_fabric" in n: return "Mat_MW_SofaFabric"
        return "Mat_MW_BirchPlywood"

    # Assign materials to all imported hall meshes
    hall_objs: List[bpy.types.Object] = []
    for o in list(bpy.data.objects):
        if o.type != "MESH" or len(o.data.polygons) == 0:
            continue
        mkey = resolve_mat(o.name)
        o.data.materials.clear()
        o.data.materials.append(mats[mkey])
        hall_objs.append(o)

    # Add the 15 forward-readable reference murals/banners/signs matching MrWilsonHdrpMapBuilder.cs!
    # Remember: OBJ/GLB uses X_glb = -X_layout, Y_glb = Y_layout, Z_glb = Z_layout.
    # In Blender Z-up (before export_yup=True which sends (bx,by,bz)->(bx,bz,-by)):
    #   bx = -X_layout, by = -Z_layout, bz = Y_layout!
    def add_decal_quad(name: str, mkey: str, pos_u: Tuple[float, float, float], nrm_u: Tuple[float, float, float], size: Tuple[float, float]) -> bpy.types.Object:
        c = Vector((-pos_u[0], -pos_u[2], pos_u[1]))
        n = Vector((-nrm_u[0], -nrm_u[2], nrm_u[1])).normalized()
        up = Vector((0.0, 0.0, 1.0))
        # Right vector when viewer stands in front of quad looking along -n:
        # viewer's right = up x n! (Check: if n=(0,1,0) facing viewer at +Y, up=(0,0,1), up x n = (-1,0,0) = viewer's right!)
        right = up.cross(n).normalized()
        hw, hh = size[0] * 0.5, size[1] * 0.5
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        v0 = bm.verts.new(c - right * hw - up * hh)
        v1 = bm.verts.new(c + right * hw - up * hh)
        v2 = bm.verts.new(c + right * hw + up * hh)
        v3 = bm.verts.new(c - right * hw + up * hh)
        f = bm.faces.new((v0, v1, v2, v3))
        for loop, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            loop[uv_layer].uv = uv
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mats[mkey])
        return obj

    DECAL_SPECS = [
        ("Decal_BuildRampsNotBombs",   "Mat_MW_BuildRamps",      ( -4.85, 3.55, -30.92), ( 0, 0,  1), (6.30, 2.08)),
        ("Decal_Banner_Jonathon",      "Mat_MW_BannerJonathon",  (-10.28, 3.55,  19.00), ( 1, 0,  0), (2.90, 1.35)),
        ("Decal_Banner_Groessen",      "Mat_MW_BannerGroessen",  (-10.28, 5.95,  19.00), ( 1, 0,  0), (5.40, 1.28)),
        ("Decal_Banner_MrWilson_St",   "Mat_MW_BannerWilson",    (-10.28, 5.95,  12.33), ( 1, 0,  0), (4.45, 1.26)),
        ("Decal_Banner_Pavel",         "Mat_MW_BannerPavel",     (-10.28, 5.98,   5.67), ( 1, 0,  0), (2.70, 0.94)),
        ("Decal_Banner_MrWilson_S",    "Mat_MW_BannerWilson",    (-10.28, 5.95,  -7.67), ( 1, 0,  0), (4.45, 1.26)),
        ("Decal_Sign_Jugendraum",      "Mat_MW_SignJugendraum",  ( -8.17, 2.28,  -3.20), ( 1, 0,  0), (2.35, 0.72)),
        ("Decal_Sign_ShopTheke",       "Mat_MW_SignShopTheke",   ( -8.17, 2.28,  -8.70), ( 1, 0,  0), (2.35, 0.72)),
        ("Decal_Banner_East_Mob",      "Mat_MW_BannerMob",       ( 10.28, 5.82,  25.67), (-1, 0,  0), (2.95, 1.24)),
        ("Decal_Banner_East_Kassel",   "Mat_MW_BannerKassel",    ( 10.28, 5.82,  19.00), (-1, 0,  0), (3.15, 1.24)),
        ("Decal_Banner_East_WellBeing","Mat_MW_BannerWellBeing", ( 10.28, 5.82,  12.33), (-1, 0,  0), (3.15, 1.24)),
        ("Decal_Banner_East_Rollo",    "Mat_MW_BannerRollo",     ( 10.28, 5.82,   5.67), (-1, 0,  0), (2.85, 1.22)),
        ("Decal_Banner_East_RolloS",   "Mat_MW_BannerRollo",     ( 10.28, 5.82,  -7.67), (-1, 0,  0), (2.85, 1.22)),
        ("Decal_GrobbShop",            "Mat_MW_GrobbShop",       ( 10.22, 2.55,  24.40), (-1, 0,  0), (2.20, 1.75)),
        ("Decal_Exit_MainDoor",        "Mat_MW_ExitGreen",       (  7.80, 3.24,  28.92), ( 0, 0, -1), (0.76, 0.38)),
        ("Decal_Fire112_North",        "Mat_MW_Fire112",         (  5.60, 2.88,  28.54), ( 0, 0, -1), (0.56, 0.70)),
        ("Decal_RauchenVerboten",      "Mat_MW_Rauchen",         (  2.30, 2.38,  29.05), ( 0, 0, -1), (1.24, 0.92)),
        ("Decal_HubbaFrontSticker",    "Mat_MW_CoffinStickers",  (  1.85, 1.09,   8.48), ( 0, 0, -1), (0.78, 0.42)),
        ("Decal_CraneBowl_ABUS",       "Mat_MW_CraneAbus",       (  3.80, 6.18, -18.84), ( 0, 0,  1), (1.36, 0.56)),
        ("Decal_CraneBowl_10000kp",    "Mat_MW_Crane10000kp",    ( -3.80, 6.18, -18.84), ( 0, 0,  1), (1.48, 0.56)),
        ("Decal_CraneBowlS_ABUS",      "Mat_MW_CraneAbus",       ( -3.80, 6.08, -21.38), ( 0, 0, -1), (1.36, 0.56)),
        ("Decal_CraneBowlS_10000kp",   "Mat_MW_Crane10000kp",    (  3.80, 6.08, -21.38), ( 0, 0, -1), (1.48, 0.56)),
        ("Decal_Fire112_West1",        "Mat_MW_Fire112",         (-10.30, 3.22,  12.20), ( 1, 0,  0), (0.58, 0.72)),
        ("Decal_Fire112_West2",        "Mat_MW_Fire112",         (-10.30, 3.22,  -2.50), ( 1, 0,  0), (0.58, 0.72)),
        ("Decal_Photos_West1",         "Mat_MW_PhotoCollage",    (-10.30, 3.18,  14.40), ( 1, 0,  0), (2.30, 1.58)),
        ("Decal_Photos_West2",         "Mat_MW_PhotoCollage",    (-10.30, 3.18,  24.40), ( 1, 0,  0), (2.30, 1.58)),
    ]
    for dname, mkey, pos_u, nrm_u, sz in DECAL_SPECS:
        hall_objs.append(add_decal_quad(dname, mkey, pos_u, nrm_u, sz))

    export_glb(hall_objs, MR_WILSON_GLB, jpeg_quality=82)


# ==============================================================================
# 4. Frames (4): DAB Safeshot, Stoln E-Train, Brosuba Pandora DTT, Fixie 700c Build
# ==============================================================================

def export_frames(tmp: Path) -> None:
    print("\n=== [2/7] Exporting Frames (4) ===")

    # 4.1 DAB Safeshot 21.0" Blue
    reset_scene()
    dab_dir = MODS_DIR / "dab-safeshot-frame"
    obj = import_fbx_clean_mesh(dab_dir / "fbx" / "BMX_Frame_DAB_Safeshot.fbx", "DAB_Safeshot_Frame")
    # Tilt +15 deg around X for 75 deg HT, rotate -90 deg Z for classic drive-side profile (HT right)!
    transform_and_center([obj], rot_euler_deg=(15.0, 0.0, -90.0), center_xy=True, center_z=True)
    alb = prep_albedo(dab_dir / "textures" / "dab_safeshot_blue_alb.png", tmp / "dab_alb.png", max_size=1024)
    nrm = prep_normal(dab_dir / "textures" / "dab_safeshot_nrm.png", tmp / "dab_nrm.png", max_size=1024)
    orm = convert_hdrp_mask_to_orm(
        dab_dir / "textures" / "dab_safeshot_mask.png", tmp / "dab_orm.png",
        max_size=512, metal_scale=0.94, smooth_min=0.12, smooth_max=0.76,
    )
    mat = make_gltf_pbr_mat("DAB_Safeshot_Blue", alb, nrm, orm, nrm_strength=0.85, coat=0.0)
    obj.data.materials.append(mat)
    export_glb([obj], ASSETS_DIR / "dab_safeshot_frame.glb")

    # 4.2 Stoln E-Train 20.75" (Turquoise default + White variant)
    reset_scene()
    st_dir = MODS_DIR / "stolen-etrain-frame"
    obj = import_fbx_clean_mesh(st_dir / "fbx" / "BMX_Frame_Stoln_ETrain.fbx", "Stoln_ETrain_Frame")
    transform_and_center([obj], rot_euler_deg=(15.5, 0.0, -90.0), center_xy=True, center_z=True)
    nrm_st = prep_normal(st_dir / "textures" / "stoln_etrain_nrm.png", TEX_OUT_DIR / "stoln_etrain_nrm.png", max_size=512)
    orm_st = convert_hdrp_mask_to_orm(
        st_dir / "textures" / "stoln_etrain_mask.png", TEX_OUT_DIR / "stoln_etrain_orm.png",
        max_size=512, metal_scale=1.0, smooth_scale=0.92,
    )
    alb_turq = prep_albedo(st_dir / "textures" / "stoln_etrain_cyan_alb.png", TEX_OUT_DIR / "stoln_etrain_turquoise_alb.png", max_size=1024)
    prep_albedo(st_dir / "textures" / "stoln_etrain_white_alb.png", TEX_OUT_DIR / "stoln_etrain_white_alb.png", max_size=1024)
    mat = make_gltf_pbr_mat("Stoln_ETrain_Mat", alb_turq, nrm_st, orm_st, nrm_strength=0.75, coat=0.90, coat_roughness=0.06)
    obj.data.materials.append(mat)
    export_glb([obj], ASSETS_DIR / "stoln_etrain_frame.glb")

    # 4.3 Brosuba Pandora DTT 21.0" (Black default + Stealth, White, Brown, Purple)
    reset_scene()
    sub_dir = MODS_DIR / "subrosa-pandora-dtt"
    obj = import_fbx_clean_mesh(sub_dir / "fbx" / "BMX_Frame_Brosuba_PandoraDTT.fbx", "Brosuba_PandoraDTT_Frame")
    transform_and_center([obj], rot_euler_deg=(15.0, 0.0, -90.0), center_xy=True, center_z=True)
    nrm_sub = prep_normal(sub_dir / "textures" / "subrosa_dtt_nrm.png", TEX_OUT_DIR / "brosuba_dtt_nrm.png", max_size=1024)
    SUB_CFGS = [
        ("black",   "subrosa_dtt_black_alb.png",  "subrosa_dtt_std_mask.png",     0.16 / 0.32, 0.44 / 0.56),
        ("stealth", "subrosa_dtt_unique_alb.png", "subrosa_dtt_stealth_mask.png", 0.14 / 0.20, 0.86 / 0.86),
        ("white",   "subrosa_dtt_white_alb.png",  "subrosa_dtt_std_mask.png",     0.15,        0.72 / 0.56),
        ("brown",   "subrosa_dtt_brown_alb.png",  "subrosa_dtt_std_mask.png",     0.34 / 0.32, 0.56 / 0.56),
        ("purple",  "subrosa_dtt_purple_alb.png", "subrosa_dtt_std_mask.png",     0.40 / 0.32, 0.64 / 0.56),
    ]
    for slug, alb_fn, msk_fn, ms, ss in SUB_CFGS:
        prep_albedo(sub_dir / "textures" / alb_fn, TEX_OUT_DIR / f"brosuba_dtt_{slug}_alb.png", max_size=1024)
        convert_hdrp_mask_to_orm(
            sub_dir / "textures" / msk_fn, TEX_OUT_DIR / f"brosuba_dtt_{slug}_orm.png",
            max_size=512, metal_scale=ms, smooth_scale=ss,
        )
    mat = make_gltf_pbr_mat(
        "Brosuba_DTT_Mat",
        TEX_OUT_DIR / "brosuba_dtt_black_alb.png",
        nrm_sub,
        TEX_OUT_DIR / "brosuba_dtt_black_orm.png",
        nrm_strength=1.05,
        coat=0.28,
        coat_roughness=0.18,
    )
    obj.data.materials.append(mat)
    export_glb([obj], ASSETS_DIR / "brosuba_pandora_dtt.glb")

    # 4.4 Fixie Track Frame & 700c Build (assembled upright!)
    reset_scene()
    fx_dir = MODS_DIR / "fixie-parts-pack"
    fx_fbx = fx_dir / "fbx"
    fx_tex = fx_dir / "textures"

    # Exact Unity->Blender coords from generate_fixie_parts.py: u2b(x,y,z) = (-x, z, y)
    def u2b(x: float, y: float, z: float) -> Vector:
        return Vector((-x, z, y))

    FRAME_FORKS_ANCHOR = (0.0, -0.0620, 0.0)
    FRAME_HEADSET_ANCHOR = (0.0, 0.0780, 0.0)
    FRAME_REAR_WHEEL_ANCHOR = (0.0, -0.1721, -0.9308)
    FORKS_FRONT_WHEEL_ANCHOR = (0.0, -0.3760, 0.0280)
    STEM_BARS_ANCHOR = (0.0, 0.0220, 0.0750)

    # Export variant textures for Frame/Fork/Stem/Bars (Blue default, Black, White)
    for part_key in ("frame", "fork", "stem", "bars"):
        res_a = 1024 if part_key == "frame" else 512
        prep_normal(fx_tex / f"fixie_{part_key}_nrm.png", TEX_OUT_DIR / f"fixie_{part_key}_nrm.png", max_size=512)
        for col in ("blue", "black", "white"):
            prep_albedo(fx_tex / f"fixie_{part_key}_{col}_alb.png", TEX_OUT_DIR / f"fixie_{part_key}_{col}_alb.png", max_size=res_a)
            convert_hdrp_mask_to_orm(fx_tex / f"fixie_{part_key}_{col}_mask.png", TEX_OUT_DIR / f"fixie_{part_key}_{col}_orm.png", max_size=256)

    # Wheel materials (Deep-V Chrome/Black rims, Chrome spokes/nipples, Slick 700c tires)
    rim_alb = prep_albedo(fx_tex / "fixie_rim_black_alb.png", tmp / "fx_rim_alb.png", max_size=512)
    rim_nrm = prep_normal(fx_tex / "fixie_rim_nrm.png", tmp / "fx_rim_nrm.png", max_size=512)
    rim_orm = convert_hdrp_mask_to_orm(fx_tex / "fixie_rim_black_mask.png", tmp / "fx_rim_orm.png", max_size=256)
    spk_alb = prep_albedo(fx_tex / "fixie_spokes_chrome_alb.png", tmp / "fx_spk_alb.png", max_size=256)
    spk_orm = convert_hdrp_mask_to_orm(fx_tex / "fixie_spokes_chrome_mask.png", tmp / "fx_spk_orm.png", max_size=256, metal_force=0.92, rough_force=0.18)
    nip_alb = prep_albedo(fx_tex / "fixie_nipples_chrome_alb.png", tmp / "fx_nip_alb.png", max_size=256)
    nip_orm = convert_hdrp_mask_to_orm(fx_tex / "fixie_nipples_chrome_mask.png", tmp / "fx_nip_orm.png", max_size=256, metal_force=0.92, rough_force=0.22)
    tir_alb = prep_albedo(fx_tex / "fixie_tire_slick_bm.png", tmp / "fx_tir_alb.png", max_size=512, ao_mask_path=fx_tex / "fixie_tire_slick_mm.png", ao_blend=0.7)
    tir_nrm = prep_normal(fx_tex / "fixie_tire_slick_nm.png", tmp / "fx_tir_nrm.png", max_size=512)
    tir_orm = convert_hdrp_mask_to_orm(fx_tex / "fixie_tire_slick_mm.png", tmp / "fx_tir_orm.png", max_size=512, metal_force=0.0, rough_floor=0.68)

    mat_frame = make_gltf_pbr_mat("Fixie_Frame", TEX_OUT_DIR / "fixie_frame_blue_alb.png", TEX_OUT_DIR / "fixie_frame_nrm.png", TEX_OUT_DIR / "fixie_frame_blue_orm.png", nrm_strength=0.75, coat=0.78, coat_roughness=0.07)
    mat_fork  = make_gltf_pbr_mat("Fixie_Fork",  TEX_OUT_DIR / "fixie_fork_blue_alb.png",  TEX_OUT_DIR / "fixie_fork_nrm.png",  TEX_OUT_DIR / "fixie_fork_blue_orm.png",  nrm_strength=0.70, coat=0.78, coat_roughness=0.07)
    mat_stem  = make_gltf_pbr_mat("Fixie_Stem",  TEX_OUT_DIR / "fixie_stem_blue_alb.png",  TEX_OUT_DIR / "fixie_stem_nrm.png",  TEX_OUT_DIR / "fixie_stem_blue_orm.png",  nrm_strength=0.75, coat=0.50, coat_roughness=0.10)
    mat_bars  = make_gltf_pbr_mat("Fixie_Bars",  TEX_OUT_DIR / "fixie_bars_blue_alb.png",  TEX_OUT_DIR / "fixie_bars_nrm.png",  TEX_OUT_DIR / "fixie_bars_blue_orm.png",  nrm_strength=0.75, coat=0.50, coat_roughness=0.10)
    mat_rim   = make_gltf_pbr_mat("Fixie_Rim",   rim_alb, rim_nrm, rim_orm, nrm_strength=0.65, coat=0.35)
    mat_spk   = make_gltf_pbr_mat("Fixie_Spokes", spk_alb, None, spk_orm)
    mat_nip   = make_gltf_pbr_mat("Fixie_Nipples", nip_alb, None, nip_orm)
    mat_tir   = make_gltf_pbr_mat("Fixie_Tire",  tir_alb, tir_nrm, tir_orm, nrm_strength=1.25)
    mat_hub   = make_gltf_pbr_mat("Fixie_Hub",   base_color=(0.76, 0.78, 0.82, 1.0), metallic=0.92, roughness=0.20)

    o_frame = import_fbx_clean_mesh(fx_fbx / "BMX_Frame_Fixie_Track.fbx", "Fixie_Frame")
    o_fork  = import_fbx_clean_mesh(fx_fbx / "BMX_Forks_Fixie_Aero.fbx",  "Fixie_Fork")
    o_stem  = import_fbx_clean_mesh(fx_fbx / "BMX_Stem_Fixie_Track.fbx",  "Fixie_Stem")
    o_bars  = import_fbx_clean_mesh(fx_fbx / "BMX_Bars_Fixie_Riser.fbx",  "Fixie_Bars")
    o_rim   = import_fbx_clean_mesh(fx_fbx / "BMX_Rim_Fixie_Aero.fbx",    "Fixie_Rim_Base")
    o_spk   = import_fbx_clean_mesh(fx_fbx / "BMX_Spokes_Fixie_Aero.fbx", "Fixie_Spokes_Base")
    o_nip   = import_fbx_clean_mesh(fx_fbx / "BMX_Nipples_Fixie_Aero.fbx","Fixie_Nipples_Base")
    o_tir   = import_fbx_clean_mesh(fx_fbx / "BMX_Tire_Fixie_Slick.fbx",  "Fixie_Tire_Base")

    o_frame.data.materials.append(mat_frame)
    o_fork.data.materials.append(mat_fork)
    o_stem.data.materials.append(mat_stem)
    o_bars.data.materials.append(mat_bars)

    # Assemble exact positions in frame-local Blender coords before leveling pitch
    fork_off = u2b(*FRAME_FORKS_ANCHOR)
    stem_off = u2b(FRAME_HEADSET_ANCHOR[0], FRAME_HEADSET_ANCHOR[1] + 0.015, FRAME_HEADSET_ANCHOR[2])
    bars_off = stem_off + u2b(*STEM_BARS_ANCHOR)
    o_fork.data.transform(Matrix.Translation(fork_off))
    o_stem.data.transform(Matrix.Translation(stem_off))
    o_bars.data.transform(Matrix.Translation(bars_off))

    # Build simple CNC high-flange track hub mesh
    def make_hub_mesh(name: str, center: Vector) -> bpy.types.Object:
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=28, radius1=0.014, radius2=0.014, depth=0.100,
                              matrix=Matrix.Translation(center) @ Matrix.Rotation(math.pi * 0.5, 4, "Y"))
        for sx in (-0.0345, 0.0345):
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=28, radius1=0.028, radius2=0.028, depth=0.005,
                                  matrix=Matrix.Translation(center + Vector((sx, 0, 0))) @ Matrix.Rotation(math.pi * 0.5, 4, "Y"))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f in bm.faces:
            f.smooth = True
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        ob.data.materials.append(mat_hub)
        return ob

    rear_off = u2b(*FRAME_REAR_WHEEL_ANCHOR)
    front_off = fork_off + u2b(*FORKS_FRONT_WHEEL_ANCHOR)
    fx_objs = [o_frame, o_fork, o_stem, o_bars]

    for wtag, woff in (("Rear", rear_off), ("Front", front_off)):
        for src, nm, m in ((o_rim, f"Fixie_Rim_{wtag}", mat_rim), (o_spk, f"Fixie_Spokes_{wtag}", mat_spk),
                           (o_nip, f"Fixie_Nipples_{wtag}", mat_nip), (o_tir, f"Fixie_Tire_{wtag}", mat_tir)):
            me = src.data.copy()
            me.transform(Matrix.Translation(woff))
            me.materials.clear()
            me.materials.append(m)
            ob = bpy.data.objects.new(nm, me)
            bpy.context.collection.objects.link(ob)
            fx_objs.append(ob)
        fx_objs.append(make_hub_mesh(f"Fixie_Hub_{wtag}", woff))

    for base_o in (o_rim, o_spk, o_nip, o_tir):
        bpy.data.objects.remove(base_o, do_unlink=True)

    # Pitch +15.5 deg around X to sit level on tires, rotate -90 deg Z for classic drive-side profile (bars right)!
    transform_and_center(fx_objs, rot_euler_deg=(15.5, 0.0, -90.0), center_xy=True, ground_z_zero=True)
    export_glb(fx_objs, ASSETS_DIR / "fixie_track_build.glb")


# ==============================================================================
# 5. Sprockets (5): MTP Five Star + 4 Classic Sprockets Pack
# ==============================================================================

def export_sprockets(tmp: Path) -> None:
    print("\n=== [3/7] Exporting Sprockets (5) ===")
    SPECS = [
        (
            "mtp_fivestar_sprocket.glb",
            MODS_DIR / "wtc-fivestar-sprocket" / "fbx" / "BMX_Sprocket_Me The Person_Five Star_Turquoise.fbx",
            MODS_DIR / "wtc-fivestar-sprocket" / "textures" / "wtc_fivestar_nrm.png",
            "mtp_fivestar",
            [
                ("turquoise", MODS_DIR / "wtc-fivestar-sprocket" / "textures" / "wtc_fivestar_turquoise_alb.png",
                              MODS_DIR / "wtc-fivestar-sprocket" / "textures" / "wtc_fivestar_turquoise_mask.png"),
                ("black",     MODS_DIR / "wtc-fivestar-sprocket" / "textures" / "wtc_fivestar_black_alb.png",
                              MODS_DIR / "wtc-fivestar-sprocket" / "textures" / "wtc_fivestar_black_mask.png"),
                ("silver",    MODS_DIR / "wtc-fivestar-sprocket" / "textures" / "wtc_fivestar_silver_alb.png",
                              MODS_DIR / "wtc-fivestar-sprocket" / "textures" / "wtc_fivestar_silver_mask.png"),
            ],
        ),
        (
            "fend_omicron_sprocket.glb",
            MODS_DIR / "classic-sprockets-pack" / "fbx" / "BMX_Sprocket_Fend_Omicron.fbx",
            MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_fend_omicron_nrm.png",
            "fend_omicron",
            [
                ("black",  MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_fend_omicron_black_alb.png",
                           MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_fend_omicron_black_mask.png"),
                ("silver", MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_fend_omicron_silver_alb.png",
                           MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_fend_omicron_silver_mask.png"),
            ],
        ),
        (
            "hero_baseline_sprocket.glb",
            MODS_DIR / "classic-sprockets-pack" / "fbx" / "BMX_Sprocket_Hero_Baseline.fbx",
            MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_hero_baseline_nrm.png",
            "hero_baseline",
            [
                ("black",  MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_hero_baseline_black_alb.png",
                           MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_hero_baseline_black_mask.png"),
                ("silver", MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_hero_baseline_silver_alb.png",
                           MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_hero_baseline_silver_mask.png"),
            ],
        ),
        (
            "snafo_ola_sprocket.glb",
            MODS_DIR / "classic-sprockets-pack" / "fbx" / "BMX_Sprocket_Snafo_Ola.fbx",
            MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_snafo_ola_nrm.png",
            "snafo_ola",
            [
                ("black",  MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_snafo_ola_black_alb.png",
                           MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_snafo_ola_black_mask.png"),
                ("silver", MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_snafo_ola_silver_alb.png",
                           MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_snafo_ola_silver_mask.png"),
            ],
        ),
        (
            "unite_rotary_sprocket.glb",
            MODS_DIR / "classic-sprockets-pack" / "fbx" / "BMX_Sprocket_Unite_Rotary.fbx",
            MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_unite_rotary_nrm.png",
            "unite_rotary",
            [
                ("black",  MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_unite_rotary_black_alb.png",
                           MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_unite_rotary_black_mask.png"),
                ("silver", MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_unite_rotary_silver_alb.png",
                           MODS_DIR / "classic-sprockets-pack" / "textures" / "classic_unite_rotary_silver_mask.png"),
            ],
        ),
    ]

    for glb_name, fbx_path, nrm_src, slug, variants in SPECS:
        reset_scene()
        obj = import_fbx_clean_mesh(fbx_path, slug)
        # Sprocket sits in YZ plane with decorative outboard face at -X (drive side in Unity +X -> Blender -X).
        # Rotating +90 deg around Z brings -X outboard face to -Y (which becomes +Z front-facing in glTF)!
        transform_and_center([obj], rot_euler_deg=(0.0, 0.0, 90.0), center_xy=True, center_z=True)
        nrm_out = prep_normal(nrm_src, TEX_OUT_DIR / f"{slug}_nrm.png", max_size=512)
        first_alb = first_orm = None
        for v_slug, a_src, m_src in variants:
            a_out = prep_albedo(a_src, TEX_OUT_DIR / f"{slug}_{v_slug}_alb.png", max_size=512)
            o_out = convert_hdrp_mask_to_orm(
                m_src, TEX_OUT_DIR / f"{slug}_{v_slug}_orm.png",
                max_size=512, metal_scale=1.0, smooth_min=0.06, smooth_max=0.92,
            )
            if first_alb is None:
                first_alb, first_orm = a_out, o_out
        mat = make_gltf_pbr_mat(f"{slug}_Mat", first_alb, nrm_out, first_orm, nrm_strength=0.90)
        obj.data.materials.append(mat)
        export_glb([obj], ASSETS_DIR / glb_name)


# ==============================================================================
# 6. Tires (4): Photorealistic Repeating Tread + Crisp Sidewall Sticker Overlay
# ==============================================================================

def _build_tire_sticker_overlay(tire_obj: bpy.types.Object, name: str, sticker_mat: bpy.types.Material) -> Optional[bpy.types.Object]:
    """Extract only the sidewall faces mapped to [0..1] in UV1 ('Sticker'), offset +0.3mm along normals."""
    bm_src = bmesh.new()
    bm_src.from_mesh(tire_obj.data)
    bm_src.verts.ensure_lookup_table()
    bm_src.faces.ensure_lookup_table()
    uv_st = bm_src.loops.layers.uv.get("Sticker")
    if uv_st is None:
        bm_src.free()
        return None

    bm_out = bmesh.new()
    uv_out = bm_out.loops.layers.uv.new("UVMap")
    v_map: Dict[int, bmesh.types.BMVert] = {}
    face_count = 0

    for f in bm_src.faces:
        us = [l[uv_st].uv.x for l in f.loops]
        vs = [l[uv_st].uv.y for l in f.loops]
        if (
            max(us) > 0.002 and min(us) < 0.998
            and max(vs) > 0.002 and min(vs) < 0.998
            and (max(us) - min(us) > 1e-4 or max(vs) - min(vs) > 1e-4)
            and min(us) >= -0.05 and max(us) <= 1.05
            and min(vs) >= -0.05 and max(vs) <= 1.05
        ):
            new_verts = []
            for l in f.loops:
                vi = l.vert.index
                if vi not in v_map:
                    pos = l.vert.co + l.vert.normal.normalized() * 0.00035
                    v_map[vi] = bm_out.verts.new(pos)
                new_verts.append(v_map[vi])
            try:
                nf = bm_out.faces.new(new_verts)
                nf.smooth = True
                for nl, ol in zip(nf.loops, f.loops):
                    nl[uv_out].uv = ol[uv_st].uv.copy()
                face_count += 1
            except ValueError:
                pass

    bm_src.free()
    if face_count == 0:
        bm_out.free()
        return None

    me = bpy.data.meshes.new(name)
    bm_out.to_mesh(me)
    bm_out.free()
    me.materials.append(sticker_mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def export_tires(tmp: Path) -> None:
    print("\n=== [4/7] Exporting Tires (4) ===")
    SPECS = [
        (
            "lif_nbd_tire.glb", "LIF_NBD_Tire",
            MODS_DIR / "khe-mac2-tires" / "fbx" / "BMX_Tire_LIF_NBD.fbx",
            MODS_DIR / "khe-mac2-tires" / "output" / "lif_nbd_bm_1k.png",
            MODS_DIR / "khe-mac2-tires" / "output" / "lif_nbd_nm_1k.png",
            MODS_DIR / "khe-mac2-tires" / "output" / "lif_nbd_mm_1k.png",
            MODS_DIR / "khe-mac2-tires" / "textures" / "lif_nbd_black_sticker.png",
        ),
        (
            "anima_mtt_tire.glb", "Anima_MTT_Tire",
            MODS_DIR / "animal-mtt-tires" / "fbx" / "BMX_Tire_Anima_MTT.fbx",
            MODS_DIR / "animal-mtt-tires" / "output" / "anima_mtt_bm_1k.png",
            MODS_DIR / "animal-mtt-tires" / "output" / "anima_mtt_nm_1k.png",
            MODS_DIR / "animal-mtt-tires" / "output" / "anima_mtt_mm_1k.png",
            MODS_DIR / "animal-mtt-tires" / "textures" / "anima_mtt_black_sticker.png",
        ),
        (
            "ulysses_legend_street_tire.glb", "Ulysses_Legend_Street_Tire",
            MODS_DIR / "odyssey-aitken-tires" / "fbx" / "BMX_Tire_Ulysses_Legend.fbx",
            MODS_DIR / "odyssey-aitken-tires" / "output" / "aitken_street_bm_1k.png",
            MODS_DIR / "odyssey-aitken-tires" / "output" / "aitken_street_nm_1k.png",
            MODS_DIR / "odyssey-aitken-tires" / "output" / "aitken_street_mm_1k.png",
            MODS_DIR / "odyssey-aitken-tires" / "textures" / "aitken_street_sticker.png",
        ),
        (
            "ulysses_legend_knobby_tire.glb", "Ulysses_Legend_Knobby_Tire",
            MODS_DIR / "odyssey-aitken-tires" / "fbx" / "BMX_Tire_Ulysses_Legend.fbx",
            MODS_DIR / "odyssey-aitken-tires" / "output" / "aitken_knobby_bm_1k.png",
            MODS_DIR / "odyssey-aitken-tires" / "output" / "aitken_knobby_nm_1k.png",
            MODS_DIR / "odyssey-aitken-tires" / "output" / "aitken_knobby_mm_1k.png",
            MODS_DIR / "odyssey-aitken-tires" / "textures" / "aitken_knobby_sticker.png",
        ),
    ]

    for glb_name, obj_name, fbx_path, bm_p, nm_p, mm_p, st_p in SPECS:
        reset_scene()
        tire = import_fbx_clean_mesh(fbx_path, obj_name)
        # Rotate +90 deg Z so broadside sidewall faces +Z camera!
        transform_and_center([tire], rot_euler_deg=(0.0, 0.0, 90.0), center_xy=True, center_z=True)

        t_dir = tmp / obj_name
        alb_p = prep_albedo(bm_p, t_dir / "alb.png", max_size=768, ao_mask_path=mm_p, ao_blend=0.72)
        nrm_p = prep_normal(nm_p, t_dir / "nrm.png", max_size=768)
        orm_p = convert_hdrp_mask_to_orm(mm_p, t_dir / "orm.png", max_size=512, metal_force=0.0, rough_floor=0.68, rough_ceil=0.92)
        mat_rubber = make_gltf_pbr_mat(f"{obj_name}_Rubber", alb_p, nrm_p, orm_p, nrm_strength=1.45, uv_map_name="map1")
        tire.data.materials.append(mat_rubber)

        objs = [tire]
        if st_p.exists():
            st_out = prep_albedo(st_p, t_dir / "sticker.png", max_size=512, keep_alpha=True)
            mat_st = make_gltf_pbr_mat(f"{obj_name}_Sticker", st_out, roughness=0.40, metallic=0.0, alpha_mode="BLEND")
            overlay = _build_tire_sticker_overlay(tire, f"{obj_name}_Sticker", mat_st)
            if overlay:
                objs.append(overlay)

        # Clean unused extra UV layers on main tire so glTF keeps map1 cleanly as TEXCOORD_0
        for uv in list(tire.data.uv_layers):
            if uv.name != "map1":
                tire.data.uv_layers.remove(uv)

        export_glb(objs, ASSETS_DIR / glb_name)


# ==============================================================================
# 7. Seats (2): Ulysses Legend Pivotal (Black/Brown/Wolf) & Fitt Slim Pivotal
# ==============================================================================

def export_seats(tmp: Path) -> None:
    print("\n=== [5/7] Exporting Seats (2) ===")

    # 7.1 Ulysses Legend Pivotal Seat (Black default + Brown + Wolf)
    reset_scene()
    od_dir = MODS_DIR / "odyssey-aitken-seat"
    seat = import_fbx_clean_mesh(od_dir / "fbx" / "BMX_Seat_Ulysses_LegendMid.fbx", "Ulysses_Legend_Seat")
    # Nose along +Y, rotate +90 deg Z so profile spans X and 3/4 view showcases top plaid & contoured profile!
    transform_and_center([seat], rot_euler_deg=(0.0, 0.0, 90.0), center_xy=True, center_z=True)

    # Prefer 1k outputs (highest detail), downsized cleanly to 1024px/512px
    def _best(p1: Path, p2: Path) -> Path:
        return p1 if p1.exists() else p2

    od_out, od_tex = od_dir / "output", od_dir / "textures"
    a_blk = prep_albedo(_best(od_out / "aitken_black_alb_1k.png", od_tex / "aitken_black_alb.png"), TEX_OUT_DIR / "ulysses_seat_black_alb.png", max_size=1024)
    a_brn = prep_albedo(_best(od_out / "aitken_brown_alb_1k.png", od_tex / "aitken_brown_alb.png"), TEX_OUT_DIR / "ulysses_seat_brown_alb.png", max_size=1024)
    a_wlf = prep_albedo(_best(od_out / "aitken_wolf_alb_1k.png",  od_tex / "aitken_wolf_alb.png"),  TEX_OUT_DIR / "ulysses_seat_wolf_alb.png",  max_size=1024)

    n_qlt = prep_normal(_best(od_out / "aitken_quilt_nrm_1k.png", od_tex / "aitken_quilt_nrm.png"), TEX_OUT_DIR / "ulysses_seat_quilt_nrm.png", max_size=768)
    n_wlf = prep_normal(_best(od_out / "aitken_wolf_nrm_1k.png",  od_tex / "aitken_wolf_nrm.png"),  TEX_OUT_DIR / "ulysses_seat_wolf_nrm.png",  max_size=768)

    o_std = convert_hdrp_mask_to_orm(_best(od_out / "aitken_mask_1k.png",      od_tex / "aitken_mask.png"),      TEX_OUT_DIR / "ulysses_seat_std_orm.png",  max_size=512, metal_force=0.0, rough_floor=0.58)
    o_wlf = convert_hdrp_mask_to_orm(_best(od_out / "aitken_wolf_mask_1k.png", od_tex / "aitken_wolf_mask.png"), TEX_OUT_DIR / "ulysses_seat_wolf_orm.png", max_size=512, metal_force=0.0, rough_floor=0.58)

    mat_seat = make_gltf_pbr_mat("Ulysses_Legend_Seat_Mat", a_blk, n_qlt, o_std, nrm_strength=1.05)
    seat.data.materials.append(mat_seat)
    export_glb([seat], ASSETS_DIR / "ulysses_legend_seat.glb")

    # 7.2 Fitt Slim Pivotal Seat
    reset_scene()
    ft_dir = MODS_DIR / "fitt-slim-seat"
    fseat = import_fbx_clean_mesh(ft_dir / "fbx" / "BMX_Seat_Fitt_Slim_Black.fbx", "Fitt_Slim_Seat")
    transform_and_center([fseat], rot_euler_deg=(0.0, 0.0, 90.0), center_xy=True, center_z=True)
    ft_out, ft_tex = ft_dir / "output", ft_dir / "textures"
    fa = prep_albedo(_best(ft_out / "fitt_slim_alb_1k.png", ft_tex / "fitt_slim_alb.png"), tmp / "fitt_alb.png", max_size=1024)
    fn = prep_normal(_best(ft_out / "fitt_slim_nrm_1k.png", ft_tex / "fitt_slim_nrm.png"), tmp / "fitt_nrm.png", max_size=768)
    fo = convert_hdrp_mask_to_orm(_best(ft_out / "fitt_slim_mask_1k.png", ft_tex / "fitt_slim_mask.png"), tmp / "fitt_orm.png", max_size=512, metal_scale=1.0, rough_floor=0.52)
    fseat.data.materials.append(make_gltf_pbr_mat("Fitt_Slim_Seat_Mat", fa, fn, fo, nrm_strength=1.0))
    export_glb([fseat], ASSETS_DIR / "fitt_slim_seat.glb")


# ==============================================================================
# 8. Characters & Apparel (4): Luuke (1:1 Face + Hair/TSG), Chad, Flannel Open/Closed
# ==============================================================================

def _cull_body_under_clothing(
    body_obj: bpy.types.Object,
    shirt_obj: bpy.types.Object,
    pants_obj: bpy.types.Object,
    shoes_obj: bpy.types.Object,
    vneck_mode: bool = False,
) -> None:
    """Remove SM_Body_01 faces strictly hidden underneath shirt, pants & shoes so ZERO skin clips through clothing."""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.faces.ensure_lookup_table()

    # Measure exact sleeve cutoff X and pants top/bottom Z from actual garment geometry
    shirt_xs = [abs(v.co.x) for v in shirt_obj.data.vertices]
    sleeve_max_x = max(shirt_xs) - 0.032  # leave 3.2cm margin inside cuff so bare arm connects smoothly
    shirt_min_z = min(v.co.z for v in shirt_obj.data.vertices) + 0.015
    pants_max_z = max(v.co.z for v in pants_obj.data.vertices) - 0.015
    pants_min_z = min(v.co.z for v in pants_obj.data.vertices) + 0.015
    shoes_max_z = max(v.co.z for v in shoes_obj.data.vertices) - 0.015

    to_delete = []
    for f in bm.faces:
        c = f.calc_center_median()
        # Feet & lower ankles inside shoes
        if c.z < shoes_max_z:
            to_delete.append(f)
            continue
        # Legs & pelvis inside pants
        if pants_min_z <= c.z <= pants_max_z and abs(c.x) < 0.22:
            to_delete.append(f)
            continue
        # Torso & upper arms inside shirt (preserve upper neck & front V-neck collarbone triangle!)
        if shirt_min_z <= c.z <= 1.445 and abs(c.x) <= sleeve_max_x:
            # Preserve neck ring (z > 1.385, close to centerline) and front V-neck chest skin (y < -0.02)
            if c.z > 1.395 and abs(c.x) < 0.082:
                continue
            if vneck_mode and c.z > 1.305 and c.y < -0.025 and abs(c.x) < 0.072 * (c.z - 1.305) / 0.095 + 0.012:
                continue
            if not vneck_mode and c.z > 1.375 and c.y < -0.020 and abs(c.x) < 0.068:
                continue
            to_delete.append(f)
            continue

    if to_delete:
        bmesh.ops.delete(bm, geom=to_delete, context="FACES")
    bm.to_mesh(body_obj.data)
    bm.free()
    body_obj.data.update()


def export_characters_and_apparel(tmp: Path) -> None:
    print("\n=== [6/7] Exporting Characters & Apparel (4) ===")

    # 8.1 Luuke Character (1:1 Face + Hair + TSG White + TSG Black)
    reset_scene()
    lk_dir = MODS_DIR / "luuke-character"
    lk_fbx = lk_dir / "fbx"
    lk_tex = lk_dir / "textures"
    lk_tmp = tmp / "luuke"

    body  = import_fbx_clean_mesh(SDK_HUMAN / "SM_Body_01.fbx", "Luuke_Body")
    bust  = import_fbx_clean_mesh(lk_fbx / "Human_Bust_Luuke_Face_Unique.fbx", "Luuke_Bust")
    shirt = import_fbx_clean_mesh(lk_fbx / "Human_Shirt_Luuke_VNeck_White.fbx", "Luuke_Shirt")
    pants = import_fbx_clean_mesh(lk_fbx / "Human_Pants_Luuke_Jeans_Grey.fbx", "Luuke_Pants")
    shoes = import_fbx_clean_mesh(SDK_HUMAN / "Dak_Shoes.fbx", "Luuke_Shoes")
    glass = import_fbx_clean_mesh(lk_fbx / "Human_Eyewear_Luuke_Glasses_Black.fbx", "Luuke_Glasses")
    hair  = import_fbx_clean_mesh(lk_fbx / "Human_Hat_Luuke_Hair_Tan.fbx", "Luuke_Hair")
    tsg_w = import_fbx_clean_mesh(lk_fbx / "Human_Hat_TSG_Evolution_White.fbx", "Luuke_TSG_White")
    tsg_b = import_fbx_clean_mesh(lk_fbx / "Human_Hat_TSG_Evolution_Black.fbx", "Luuke_TSG_Black")

    # Head-local headgear/eyewear originate at HEAD_BONE_BLENDER!
    for hg in (glass, hair, tsg_w, tsg_b):
        hg.data.transform(Matrix.Translation(HEAD_BONE_BLENDER))

    _cull_body_under_clothing(body, shirt, pants, shoes, vneck_mode=True)

    LK_MAT_SPECS = [
        (body,  "Luuke_Body_Mat",      "luuke_body_alb.png",      "luuke_body_nrm.png",    "luuke_body_mask.png",    512,  False, 0.55, False),
        (bust,  "Luuke_Bust_Mat",      "luuke_bust_alb.png",      "luuke_bust_nrm.png",    "luuke_bust_mask.png",    1024, False, 0.55, False),
        (shirt, "Luuke_Shirt_Mat",     "luuke_shirt_alb.png",     "luuke_shirt_nrm.png",   "luuke_shirt_mask.png",   512,  False, 0.70, True),
        (pants, "Luuke_Pants_Mat",     "luuke_pants_alb.png",     "luuke_pants_nrm.png",   "luuke_pants_mask.png",   512,  True,  0.75, False),
        (shoes, "Luuke_Shoes_Mat",     "luuke_shoes_alb.png",     "luuke_shoes_nrm.png",   "luuke_shoes_mask.png",   512,  False, 0.65, False),
        (glass, "Luuke_Glasses_Mat",   "luuke_glasses_alb.png",   "luuke_glasses_nrm.png", "luuke_glasses_mask.png", 256,  True,  0.40, False),
        (hair,  "Luuke_Hair_Mat",      "luuke_hair_alb.png",      "luuke_hair_nrm.png",    "luuke_hair_mask.png",    512,  False, 0.75, True),
        (tsg_w, "Luuke_TSG_White_Mat", "luuke_tsg_white_alb.png", "luuke_tsg_nrm.png",     "luuke_tsg_mask.png",     1024, False, 0.55, False),
        (tsg_b, "Luuke_TSG_Black_Mat", "luuke_tsg_black_alb.png", "luuke_tsg_nrm.png",     "luuke_tsg_mask.png",     512,  False, 0.55, False),
    ]
    lk_objs = []
    for ob, mname, a_fn, n_fn, m_fn, res, has_metal, n_str, dbl in LK_MAT_SPECS:
        a_p = prep_albedo(lk_tex / a_fn, lk_tmp / f"{mname}_alb.jpg", max_size=res, as_jpeg=True, jpeg_quality=88)
        n_src = lk_tex / n_fn
        n_p = prep_normal(n_src, lk_tmp / f"{mname}_nrm.png", max_size=min(512, res)) if n_src.exists() and n_src.stat().st_size > 200 else None
        m_src = lk_tex / m_fn
        o_p = convert_hdrp_mask_to_orm(
            m_src if m_src.exists() and m_src.stat().st_size > 200 else None,
            lk_tmp / f"{mname}_orm.png",
            max_size=256,
            metal_force=0.0 if not has_metal else None,
            rough_floor=0.22 if has_metal else 0.42,
        )
        ob.data.materials.append(make_gltf_pbr_mat(mname, a_p, n_p, o_p, nrm_strength=n_str, double_sided=dbl))
        lk_objs.append(ob)

    # Faces face -Y in Blender -> becomes +Z toward viewer in glTF! Just center XY and ground feet at Z=0!
    transform_and_center(lk_objs, rot_euler_deg=(0.0, 0.0, 0.0), center_xy=True, ground_z_zero=True)
    export_glb(lk_objs, ASSETS_DIR / "luuke_character.glb", jpeg_quality=88)

    # 8.2 Chad Character (Official AAA SDK meshes + Chad textures + Beanie)
    reset_scene()
    ch_dir = MODS_DIR / "chad-character"
    ch_fbx = ch_dir / "fbx"
    ch_tex = ch_dir / "textures"
    ch_tmp = tmp / "chad"

    c_body   = import_fbx_clean_mesh(SDK_HUMAN / "SM_Body_01.fbx", "Chad_Body")
    c_bust   = import_fbx_clean_mesh(SDK_HUMAN / "Matt_Bust.fbx", "Chad_Bust")
    c_shirt  = import_fbx_clean_mesh(SDK_HUMAN / "Culling_Shirt.fbx", "Chad_Shirt")
    c_pants  = import_fbx_clean_mesh(SDK_HUMAN / "Human_Pants_Punch_WC.fbx", "Chad_Pants")
    c_shoes  = import_fbx_clean_mesh(SDK_HUMAN / "Dak_Shoes.fbx", "Chad_Shoes")
    c_beanie = import_fbx_clean_mesh(ch_fbx / "Human_Hat_Chad_Beanie_Black.fbx", "Chad_Beanie")
    c_beanie.data.transform(Matrix.Translation(HEAD_BONE_BLENDER))

    _cull_body_under_clothing(c_body, c_shirt, c_pants, c_shoes, vneck_mode=False)

    CH_MAT_SPECS = [
        (c_body,   "Chad_Body_Mat",   "chad_body_alb.png",   "chad_body_nrm.png",   "chad_body_mask.png",   512,  False, 0.55, False),
        (c_bust,   "Chad_Bust_Mat",   "chad_bust_alb.png",   "chad_bust_nrm.png",   "chad_bust_mask.png",   1024, True,  0.55, False),
        (c_shirt,  "Chad_Shirt_Mat",  "chad_shirt_alb.png",  "chad_shirt_nrm.png",  "chad_shirt_mask.png",  1024, False, 0.70, True),
        (c_pants,  "Chad_Pants_Mat",  "chad_pants_alb.png",  "chad_pants_nrm.png",  "chad_pants_mask.png",  512,  False, 0.75, False),
        (c_shoes,  "Chad_Shoes_Mat",  "chad_shoes_alb.png",  "chad_shoes_nrm.png",  "chad_shoes_mask.png",  512,  False, 0.65, False),
        (c_beanie, "Chad_Beanie_Mat", "chad_beanie_alb.png", "chad_beanie_nrm.png", "chad_beanie_mask.png", 512,  False, 0.85, False),
    ]
    ch_objs = []
    for ob, mname, a_fn, n_fn, m_fn, res, has_metal, n_str, dbl in CH_MAT_SPECS:
        a_p = prep_albedo(ch_tex / a_fn, ch_tmp / f"{mname}_alb.jpg", max_size=res, as_jpeg=True, jpeg_quality=88)
        n_p = prep_normal(ch_tex / n_fn, ch_tmp / f"{mname}_nrm.png", max_size=min(512, res))
        o_p = convert_hdrp_mask_to_orm(
            ch_tex / m_fn, ch_tmp / f"{mname}_orm.png",
            max_size=256, metal_force=0.0 if not has_metal else None, rough_floor=0.28 if has_metal else 0.44,
        )
        ob.data.materials.append(make_gltf_pbr_mat(mname, a_p, n_p, o_p, nrm_strength=n_str, double_sided=dbl))
        ch_objs.append(ob)

    transform_and_center(ch_objs, rot_euler_deg=(0.0, 0.0, 0.0), center_xy=True, ground_z_zero=True)
    export_glb(ch_objs, ASSETS_DIR / "chad_character.glb", jpeg_quality=88)

    # 8.3 & 8.4 Luuke Flannel Shirts (Open & Buttoned, 4 colorways each)
    fl_dir = MODS_DIR / "luuke-flannel-shirts"
    fl_tex = fl_dir / "textures"
    for col in ("yellow", "blue", "red", "green"):
        prep_albedo(fl_tex / f"flannel_{col}_alb.png", TEX_OUT_DIR / f"flannel_{col}_alb.jpg", max_size=1024, as_jpeg=True, jpeg_quality=88)

    for glb_name, fbx_fn, cut, def_col in (
        ("luuke_flannel_open.glb",   "FlannelOpen.fbx",   "open",   "yellow"),
        ("luuke_flannel_closed.glb", "FlannelClosed.fbx", "closed", "blue"),
    ):
        reset_scene()
        fl = import_fbx_clean_mesh(fl_dir / "fbx" / fbx_fn, f"Luuke_Flannel_{cut}")
        transform_and_center([fl], rot_euler_deg=(0.0, 0.0, 0.0), center_xy=True, center_z=True)
        nrm_f = prep_normal(fl_tex / f"flannel_{cut}_nrm.png", TEX_OUT_DIR / f"flannel_{cut}_nrm.png", max_size=512)
        orm_f = convert_hdrp_mask_to_orm(
            fl_tex / f"flannel_{cut}_mask.png", TEX_OUT_DIR / f"flannel_{cut}_orm.png",
            max_size=256, metal_force=0.0, rough_floor=0.76, rough_ceil=0.95,
        )
        mat_f = make_gltf_pbr_mat(
            f"Luuke_Flannel_{cut}_Mat",
            TEX_OUT_DIR / f"flannel_{def_col}_alb.jpg",
            nrm_f,
            orm_f,
            nrm_strength=0.95,
            double_sided=True,
        )
        fl.data.materials.append(mat_f)
        export_glb([fl], ASSETS_DIR / glb_name, jpeg_quality=88)


# ==============================================================================
# 9. Shared AAA Foliage GLBs (for Bockenem, Silberhoehe, Ochtersum, Troyes, Garden)
# ==============================================================================

def export_shared_foliage(tmp: Path) -> None:
    print("\n=== [7/7] Exporting Shared AAA Foliage GLBs ===")
    sf_dir = MODS_DIR / "shared-foliage" / "output"
    sil_tex = MODS_DIR / "silberhoehe-skatepark" / "output" / "textures"

    # (out_glb, fbx_path, bark_alb, branch_alb)
    TREE_SPECS = [
        ("spruce.glb",       sf_dir / "spruce_a.fbx",        sf_dir / "spruce_bark_albedo.png", sf_dir / "spruce_branch_albedo.png"),
        ("poplar.glb",       sf_dir / "poplar_a.fbx",        sf_dir / "poplar_bark_albedo.png", sf_dir / "poplar_branch_albedo.png"),
        ("oak.glb",          sf_dir / "oak_broadleaf_a.fbx", sf_dir / "oak_bark_albedo.png",    sf_dir / "oak_branch_albedo.png"),
        ("birch.glb",        sf_dir / "birch_a.fbx",         sf_dir / "birch_bark_albedo.png",  sf_dir / "birch_branch_albedo.png"),
        ("shrub_summer.glb", MODS_DIR / "ochtersum-skatepark" / "output" / "foliage" / "ochtersum_shrub_a.fbx",
                             sf_dir / "oak_bark_albedo.png", sf_dir / "oak_branch_albedo.png"),
        ("shrub_autumn.glb", MODS_DIR / "silberhoehe-skatepark" / "output" / "foliage" / "silberhoehe_shrub_a.fbx",
                             sf_dir / "oak_bark_albedo.png", sil_tex / "autumn_shrub_branch_albedo.png"),
    ]

    for glb_name, fbx_path, bark_src, br_src in TREE_SPECS:
        reset_scene()
        prev = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=str(fbx_path))
        meshes = [o for o in bpy.data.objects if o not in prev and o.type == "MESH"]
        ftmp = tmp / f"fol_{glb_name}"

        bark_p = prep_albedo(bark_src, ftmp / "bark.jpg", max_size=384, as_jpeg=True, jpeg_quality=80)
        br_p   = prep_albedo(br_src,   ftmp / "branch.png", max_size=512, keep_alpha=True)
        m_bark = make_gltf_pbr_mat("Foliage_Bark", bark_p, roughness=0.90, metallic=0.0)
        m_leaf = make_gltf_pbr_mat("Foliage_Branch", br_p, roughness=0.84, metallic=0.0, alpha_mode="CLIP", alpha_cutoff=0.42, double_sided=True)

        # Bake world transform and normalize height to exact 1.0 m with base at Z=0!
        deps = bpy.context.evaluated_depsgraph_get()
        baked = []
        for src in meshes:
            eo = src.evaluated_get(deps)
            me = bpy.data.meshes.new_from_object(eo, preserve_all_data_layers=True, depsgraph=deps)
            me.transform(eo.matrix_world)
            me.materials.clear()
            is_leaf = ("foliage" in src.name.lower()) or ("branch" in src.name.lower())
            me.materials.append(m_leaf if is_leaf else m_bark)
            bo = bpy.data.objects.new("Foliage" if is_leaf else "Bark", me)
            bpy.context.collection.objects.link(bo)
            baked.append(bo)
        for o in list(bpy.data.objects):
            if o not in baked:
                bpy.data.objects.remove(o, do_unlink=True)

        all_pts = [v.co for o in baked for v in o.data.vertices]
        mn = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
        mx = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
        h = max(0.05, mx.z - mn.z)
        sc = 1.0 / h
        cx, cy = 0.5 * (mn.x + mx.x), 0.5 * (mn.y + mx.y)
        norm_m = Matrix.Diagonal((sc, sc, sc, 1.0)) @ Matrix.Translation((-cx, -cy, -mn.z))
        for o in baked:
            o.data.transform(norm_m)
            o.data.update()
        export_glb(baked, FOLIAGE_OUT_DIR / glb_name, jpeg_quality=82)

    # Also export lean 512px autumn branch alpha PNGs for Silberhoehe autumn canopy color variations!
    for tone in ("autumn_amber", "autumn_gold", "autumn_olive", "autumn_russet"):
        src = sil_tex / f"{tone}_branch_albedo.png"
        if src.exists():
            prep_albedo(src, FOLIAGE_OUT_DIR / f"{tone}_branch.png", max_size=512, keep_alpha=True)
            print(f"  [TEX] viewer/assets/foliage/{tone}_branch.png")


def main() -> None:
    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(a.split("=", 1)[1].split(","))

    tmp = Path(tempfile.mkdtemp(prefix="viewer_export_"))
    try:
        steps = [
            ("mr_wilson", export_mr_wilson),
            ("frames",    export_frames),
            ("sprockets", export_sprockets),
            ("tires",     export_tires),
            ("seats",     export_seats),
            ("chars",     export_characters_and_apparel),
            ("foliage",   export_shared_foliage),
        ]
        for key, fn in steps:
            if only is None or key in only:
                fn(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n[export_viewer_assets] ALL EXPORTS COMPLETED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
