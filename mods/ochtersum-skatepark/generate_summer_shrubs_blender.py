#!/usr/bin/env python3
"""Blender 5.3 AAA Multi-Branch Summer Broadleaf Shrub Generator for Skatepark Ochtersum.

Builds two lush, organic German summer park shrubs (ochtersum_shrub_a.fbx, ochtersum_shrub_b.fbx)
using multi-stem woody branches + cupped 3D alpha-cutout broadleaf twig cards with custom
volumetric split normals (matching the shared-foliage 2x2 botanical branch atlas UV layout).
ZERO primitive spheres or cones!
"""
import math
import os
import random
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "tools"))
OUT_DIR = os.path.join(HERE, "output", "foliage")
os.makedirs(OUT_DIR, exist_ok=True)

sys.path.insert(0, TOOLS_DIR)
import generate_aaa_trees_blender as tree_factory  # noqa: E402


def build_summer_shrub(variant: str, seed: int):
    rng = random.Random(seed)
    bark = tree_factory.BarkBuilder()
    fol = tree_factory.FoliageBuilder()

    wide = variant == "b"
    n_stems = 17 if wide else 14
    spread_r = 0.82 if wide else 0.68
    crown_h = 0.90 if wide else 0.96

    for si in range(n_stems):
        az = (2.0 * math.pi * si / n_stems) + rng.uniform(-0.22, 0.22)
        el = rng.uniform(0.30, 1.00)
        slen = spread_r * rng.uniform(0.70, 1.12)
        base_off = Vector((math.cos(az) * rng.uniform(0.02, 0.15), math.sin(az) * rng.uniform(0.02, 0.15), -0.06))
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))).normalized()

        pts = [base_off]
        cur = base_off.copy()
        cur_d = d.copy()
        for j in range(1, 5):
            t = j / 4.0
            cur_d = (
                cur_d
                + Vector((math.cos(az) * 0.18 * t, math.sin(az) * 0.18 * t, 0.14 * (1.0 - t) - 0.12 * t))
                + Vector((rng.uniform(-0.11, 0.11), rng.uniform(-0.11, 0.11), rng.uniform(-0.06, 0.08)))
            ).normalized()
            cur = cur + cur_d * (slen * 0.28)
            cur.z = min(cur.z, crown_h)
            pts.append(cur.copy())

        rads = [0.022 * (1.0 - 0.72 * (j / 4.0)) for j in range(5)]
        bark.add_tube(pts, rads, segs=6, uv_scale_u=0.8, uv_scale_v=1.6)

        for sub in range(2):
            attach = pts[sub + 2]
            s_az = az + rng.uniform(-0.85, 0.85)
            s_el = rng.uniform(0.18, 0.80)
            s_len = rng.uniform(0.20, 0.34)
            s_d = Vector((math.cos(s_az) * math.cos(s_el), math.sin(s_az) * math.cos(s_el), math.sin(s_el))).normalized()
            s_pts = [attach, attach + s_d * (s_len * 0.5), attach + s_d * s_len]
            bark.add_tube(s_pts, [rads[sub + 2] * 0.65, rads[sub + 2] * 0.40, 0.003], segs=5, uv_scale_u=0.6, uv_scale_v=1.4)

            tip = s_pts[-1]
            out_b = (tip - Vector((0, 0, 0.30))).normalized()
            fol.add_rosette(tip, rng, n_cards=5, card_len=0.39, card_w=0.35, outward_bias=out_b, is_inner=False, cup=0.20, droop=0.22)

        out_m = (pts[2] - Vector((0, 0, 0.25))).normalized()
        out_t = (pts[-1] - Vector((0, 0, 0.25))).normalized()
        fol.add_rosette(pts[2], rng, n_cards=4, card_len=0.37, card_w=0.33, outward_bias=out_m, is_inner=True, cup=0.22, droop=0.20)
        fol.add_rosette(pts[-1], rng, n_cards=6, card_len=0.41, card_w=0.37, outward_bias=out_t, is_inner=False, cup=0.20, droop=0.24)

    for k in range(5):
        az = (2.0 * math.pi * k / 5.0) + rng.uniform(-0.3, 0.3)
        c = Vector((math.cos(az) * 0.20, math.sin(az) * 0.20, crown_h * rng.uniform(0.55, 0.84)))
        fol.add_rosette(
            c, rng, n_cards=5, card_len=0.40, card_w=0.36,
            outward_bias=Vector((math.cos(az) * 0.4, math.sin(az) * 0.4, 0.85)).normalized(),
            is_inner=(k < 2), cup=0.20, droop=0.18,
        )

    return bark, fol, Vector((0, 0, 0.35))


def main():
    specs = [
        ("ochtersum_shrub_a", "a", 9401),
        ("ochtersum_shrub_b", "b", 9402),
    ]
    for name, var, seed in specs:
        t0 = time.time()
        tree_factory.clear_scene()
        mat_bark = bpy.data.materials.new(f"Mat_{name}_Bark")
        mat_fol = bpy.data.materials.new(f"Mat_{name}_Foliage")
        bark_b, fol_b, crown_c = build_summer_shrub(var, seed)
        obj_bark = bark_b.to_object(f"{name}_Bark", mat_bark)
        obj_fol = fol_b.to_object(f"{name}_Foliage", mat_fol, crown_c, crown_w=0.55, cluster_w=0.30, up_w=0.25, geo_w=0.10)
        bpy.context.scene.collection.objects.link(obj_bark)
        bpy.context.scene.collection.objects.link(obj_fol)
        tree_factory.normalize_tree_height(obj_bark, obj_fol, target_h=1.0)

        tri_b = sum(len(p.vertices) - 2 for p in obj_bark.data.polygons)
        tri_f = sum(len(p.vertices) - 2 for p in obj_fol.data.polygons)
        zs = [v.co.z for v in obj_bark.data.vertices] + [v.co.z for v in obj_fol.data.vertices]
        xs = [v.co.x for v in obj_fol.data.vertices]

        bpy.ops.object.select_all(action="DESELECT")
        obj_bark.select_set(True)
        obj_fol.select_set(True)
        bpy.context.view_layer.objects.active = obj_bark
        fbx_path = os.path.join(OUT_DIR, f"{name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=fbx_path,
            use_selection=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Z",
            axis_up="Y",
            mesh_smooth_type="FACE",
            use_tspace=True,
            object_types={"MESH"},
            path_mode="AUTO",
        )
        print(f"[OchtersumShrub] Exported {fbx_path}: bark_tris={tri_b}, fol_tris={tri_f}, Z=[{min(zs):.3f},{max(zs):.3f}], width={max(xs)-min(xs):.3f} ({time.time()-t0:.1f}s)")


if __name__ == "__main__":
    main()
