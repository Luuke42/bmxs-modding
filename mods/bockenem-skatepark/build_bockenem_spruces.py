"""Dedicated AAA Blender 5.3 Norway Spruce (Picea abies / Fichten) generator
for Skatepark Bockenem — isolated cleanly inside mods/bockenem-skatepark/output/foliage/
without modifying mods/shared-foliage/ or any other park.

Builds:
  - bockenem_spruce_a.fbx  (Broad lush mature park Norway spruce, 20 drooping whorls)
  - bockenem_spruce_b.fbx  (Tall dense forest-edge Norway spruce, 22 drooping whorls, thick lower trunk)
  - bockenem_spruce_branch_{albedo,normal,maskmap}.png (2048px deep dark spruce green, JFA-dilated)
  - bockenem_spruce_bark_{albedo,normal,hdrp_maskmap}.png (2048px weathered scaly dark spruce bark)
"""

import math
import os
import random
import shutil
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
SHARED_FOL_DIR = os.path.join(REPO_ROOT, "mods", "shared-foliage", "output")
FOL_OUT_DIR = os.path.join(SCRIPT_DIR, "output", "foliage")


def _prepare_bockenem_spruce_textures() -> None:
    """Create dedicated 2K deep dark Norway spruce foliage & scaly bark textures
    inside mods/bockenem-skatepark/output/foliage/ (read-only from shared-foliage)."""
    os.makedirs(FOL_OUT_DIR, exist_ok=True)

    # 1. Branch foliage albedo: regrade Cycles-baked botanical 3D needle atlas to rich deep
    #    dark Norway spruce green matching user_ref01 & user_ref02 (preserving exact JFA dilation & alpha!)
    src_branch_alb = os.path.join(SHARED_FOL_DIR, "spruce_branch_albedo.png")
    dst_branch_alb = os.path.join(FOL_OUT_DIR, "bockenem_spruce_branch_albedo.png")
    im = Image.open(src_branch_alb).convert("RGBA")
    arr = np.array(im, dtype=np.float32) / 255.0
    rgb = arr[..., :3]
    # Shift away from bright yellow-olive toward deep cool-forest Norway spruce needle green (#1E341A..#2D4924)
    # while keeping woody twig tones natural and dark.
    r = np.power(np.clip(rgb[..., 0], 0.0, 1.0), 1.18) * 0.72
    g = np.power(np.clip(rgb[..., 1], 0.0, 1.0), 1.10) * 0.78
    b = np.power(np.clip(rgb[..., 2], 0.0, 1.0), 1.08) * 0.80
    # Slightly enrich deep spruce needle contrast (greens stay rich, not muddy)
    green_dom = np.clip((g - r) * 3.5, 0.0, 1.0)
    r = r * (1.0 - 0.14 * green_dom)
    g = g * (1.0 + 0.04 * green_dom)
    b = b * (1.0 + 0.06 * green_dom)
    out_rgba = np.concatenate([np.clip(np.stack([r, g, b], axis=-1), 0.0, 1.0), arr[..., 3:4]], axis=-1)
    # Slightly strengthen thin-needle alpha coverage for crisp distant silhouettes
    out_rgba[..., 3] = np.clip(out_rgba[..., 3] * 1.10, 0.0, 1.0)
    Image.fromarray((out_rgba * 255.0 + 0.5).astype(np.uint8), mode="RGBA").save(dst_branch_alb)

    # Copy matching branch normal & maskmap (read-only copy)
    shutil.copyfile(
        os.path.join(SHARED_FOL_DIR, "spruce_branch_normal.png"),
        os.path.join(FOL_OUT_DIR, "bockenem_spruce_branch_normal.png"),
    )
    shutil.copyfile(
        os.path.join(SHARED_FOL_DIR, "spruce_branch_maskmap.png"),
        os.path.join(FOL_OUT_DIR, "bockenem_spruce_branch_maskmap.png"),
    )

    # 2. Dark scaly Norway spruce bark (slightly deeper cool-brown matching user_ref02 trunks)
    src_bark_alb = os.path.join(SHARED_FOL_DIR, "spruce_bark_albedo.png")
    dst_bark_alb = os.path.join(FOL_OUT_DIR, "bockenem_spruce_bark_albedo.png")
    bim = Image.open(src_bark_alb).convert("RGB")
    barr = np.array(bim, dtype=np.float32) / 255.0
    barr[..., 0] = np.clip(barr[..., 0] * 0.82, 0.0, 1.0)
    barr[..., 1] = np.clip(barr[..., 1] * 0.78, 0.0, 1.0)
    barr[..., 2] = np.clip(barr[..., 2] * 0.76, 0.0, 1.0)
    Image.fromarray((barr * 255.0 + 0.5).astype(np.uint8), mode="RGB").save(dst_bark_alb)

    shutil.copyfile(
        os.path.join(SHARED_FOL_DIR, "spruce_bark_normal.png"),
        os.path.join(FOL_OUT_DIR, "bockenem_spruce_bark_normal.png"),
    )
    shutil.copyfile(
        os.path.join(SHARED_FOL_DIR, "spruce_bark_hdrp_maskmap.png"),
        os.path.join(FOL_OUT_DIR, "bockenem_spruce_bark_hdrp_maskmap.png"),
    )
    print(f"[BockenemSpruce] Prepared dedicated 2K dark spruce textures -> {FOL_OUT_DIR}")


class _BarkBuilder:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

    def add_tube(self, pts, radii, segs=8, uv_scale_u=1.0, uv_scale_v=1.8, flute_amp=0.0, flute_n=5, flute_len=0.14):
        rings = []
        n = len(pts)
        prev_t = Vector((0, 0, 1))
        arc_len = 0.0
        arc_lens = [0.0]
        for i in range(1, n):
            arc_len += (pts[i] - pts[i - 1]).length
            arc_lens.append(arc_len)

        for i, (p, r) in enumerate(zip(pts, radii)):
            if i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == n - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = (pts[i + 1] - pts[i - 1]).normalized()
            if t.length < 1e-6:
                t = prev_t
            prev_t = t
            ref = Vector((1, 0, 0)) if abs(t.dot(Vector((0, 0, 1)))) > 0.92 else Vector((0, 0, 1))
            u_ax = t.cross(ref).normalized()
            v_ax = t.cross(u_ax).normalized()
            frac = i / max(1, n - 1)
            flute_env = max(0.0, 1.0 - frac / max(flute_len, 1e-4)) ** 1.7 if flute_amp > 0 else 0.0
            ring = []
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                rr = r * (1.0 + flute_amp * flute_env * (0.55 * math.cos(flute_n * ang) + 0.45 * math.cos((flute_n - 1) * ang + 0.9)))
                pos = p + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * rr
                ring.append(self.bm.verts.new(pos))
            rings.append(ring)

        for i in range(n - 1):
            v0 = arc_lens[i] * uv_scale_v
            v1 = arc_lens[i + 1] * uv_scale_v
            for s in range(segs):
                sn = (s + 1) % segs
                u0 = (s / segs) * uv_scale_u
                u1 = ((s + 1) / segs) * uv_scale_u
                f = self.bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
                f.smooth = True
                f.loops[0][self.uv_layer].uv = (u0, v0)
                f.loops[1][self.uv_layer].uv = (u1, v0)
                f.loops[2][self.uv_layer].uv = (u1, v1)
                f.loops[3][self.uv_layer].uv = (u0, v1)

        tip_v = self.bm.verts.new(pts[-1])
        v_end = arc_lens[-1] * uv_scale_v
        for s in range(segs):
            sn = (s + 1) % segs
            f = self.bm.faces.new((rings[-1][s], rings[-1][sn], tip_v))
            f.smooth = True
            f.loops[0][self.uv_layer].uv = ((s / segs) * uv_scale_u, v_end)
            f.loops[1][self.uv_layer].uv = (((s + 1) / segs) * uv_scale_u, v_end)
            f.loops[2][self.uv_layer].uv = (((s + 0.5) / segs) * uv_scale_u, v_end + 0.05)

    def to_object(self, name: str, mat):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for p in me.polygons:
            p.use_smooth = True
        obj = bpy.data.objects.new(name, me)
        obj.data.materials.append(mat)
        return obj


class _FoliageBuilder:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.cluster_centers = []

    def add_curved_card(
        self,
        origin: Vector,
        forward: Vector,
        right: Vector,
        length: float,
        width: float,
        quadrant: int,
        cluster_center: Vector,
        cup: float = 0.18,
        droop: float = 0.22,
        twist_rad: float = 0.0,
    ):
        fwd = forward.normalized()
        rt = right - fwd * right.dot(fwd)
        if rt.length < 1e-5:
            rt = fwd.cross(Vector((0, 0, 1)))
            if rt.length < 1e-5:
                rt = Vector((1, 0, 0))
        rt.normalize()
        up = rt.cross(fwd).normalized()

        qx = quadrant % 2
        qy = 1 if quadrant < 2 else 0
        pad = 0.012
        u_min = qx * 0.5 + pad
        u_max = (qx + 1) * 0.5 - pad
        v_min = qy * 0.5 + pad
        v_max = (qy + 1) * 0.5 - pad

        cols_n, rows_n = 3, 3
        grid = []
        for r in range(rows_n):
            vt = r / (rows_n - 1)
            row_verts = []
            tw = twist_rad * vt
            ct, st = math.cos(tw), math.sin(tw)
            rt_t = rt * ct + up * st
            up_t = -rt * st + up * ct
            # Classic Norway spruce drooping sweep with subtle upward flick at the outer tip
            arch_z = -droop * length * (vt * vt) + 0.055 * length * math.sin(vt * math.pi)
            for c in range(cols_n):
                ut = c / (cols_n - 1)
                x_loc = (ut - 0.5) * width
                cup_z = -cup * width * ((ut - 0.5) * 2.0) ** 2
                pos = origin + fwd * (vt * length) + rt_t * x_loc + up_t * (arch_z + cup_z)
                v = self.bm.verts.new(pos)
                self.cluster_centers.append(cluster_center.copy())
                row_verts.append((v, u_min + ut * (u_max - u_min), v_min + vt * (v_max - v_min)))
            grid.append(row_verts)

        for r in range(rows_n - 1):
            for c in range(cols_n - 1):
                v00, u00, w00 = grid[r][c]
                v10, u10, w10 = grid[r][c + 1]
                v11, u11, w11 = grid[r + 1][c + 1]
                v01, u01, w01 = grid[r + 1][c]
                f = self.bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                f.loops[0][self.uv_layer].uv = (u00, w00)
                f.loops[1][self.uv_layer].uv = (u10, w10)
                f.loops[2][self.uv_layer].uv = (u11, w11)
                f.loops[3][self.uv_layer].uv = (u01, w01)

    def to_object(self, name: str, mat, crown_center: Vector):
        self.bm.verts.ensure_lookup_table()
        self.bm.verts.index_update()
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()

        for p in me.polygons:
            p.use_smooth = True

        # Custom volumetric canopy normals (soft spherical wrap across drooping spruce boughs!)
        loop_normals = []
        n_cc = len(self.cluster_centers)
        for p in me.polygons:
            gn = p.normal.normalized()
            for li in p.loop_indices:
                vi = me.loops[li].vertex_index
                pos = me.vertices[vi].co
                rc = pos - crown_center
                rc_n = rc.normalized() if rc.length > 1e-5 else Vector((0, 0, 1))
                cc = self.cluster_centers[vi] if vi < n_cc else crown_center
                rl = pos - cc
                rl_n = rl.normalized() if rl.length > 1e-5 else rc_n
                n = (0.48 * rc_n + 0.34 * rl_n + 0.24 * Vector((0, 0, 1)) + 0.14 * gn).normalized()
                loop_normals.append(n)
        me.normals_split_custom_set(loop_normals)

        obj = bpy.data.objects.new(name, me)
        obj.data.materials.append(mat)
        return obj


def _build_mature_norway_spruce(variant: str, seed: int):
    """Build a lush, mature Lower Saxony Norway Spruce (Picea abies) matching user_ref01 & user_ref02:
    - Thick 24-segment flared scaly trunk visible down near fence height
    - 20-22 dense multi-tiered whorls of sweeping drooping boughs with hanging secondary needle curtains
    - Full natural spire crown (zero sparse bare stick top, zero primitive cones!)"""
    rng = random.Random(seed)
    bark = _BarkBuilder()
    fol = _FoliageBuilder()

    tall_park = (variant == "b")
    base_z_fol = 0.24 if tall_park else 0.19
    max_r = 0.190 if tall_park else 0.215
    trunk_r0 = 0.029 if tall_park else 0.032
    lean_x = rng.uniform(-0.010, 0.010)
    lean_y = rng.uniform(-0.010, 0.010)

    # Sturdy 24-seg fluted mature spruce trunk extending to Z = -0.03
    trunk_pts = []
    trunk_r = []
    for i in range(17):
        t = i / 16.0
        z = -0.03 + t * 1.02
        sway_x = lean_x * t + math.sin(t * 3.8 + seed) * 0.005
        sway_y = lean_y * t + math.cos(t * 3.3 + seed) * 0.005
        trunk_pts.append(Vector((sway_x, sway_y, z)))
        trunk_r.append(trunk_r0 * (1.0 - 0.89 * (max(0.0, t) ** 0.82)))
    bark.add_tube(trunk_pts, trunk_r, segs=24, uv_scale_u=1.6, uv_scale_v=2.4, flute_amp=0.22, flute_n=5, flute_len=0.14)

    def trunk_at(z_target: float) -> Vector:
        t = max(0.0, min(1.0, (z_target + 0.03) / 1.02))
        fi = t * (len(trunk_pts) - 1)
        i0 = min(len(trunk_pts) - 2, int(fi))
        return trunk_pts[i0].lerp(trunk_pts[i0 + 1], fi - i0)

    # Dead lower branch stubs below live crown (classic mature spruce trunk detail in user_ref02!)
    for _ in range(6):
        sz = rng.uniform(0.07, base_z_fol - 0.012)
        az = rng.uniform(0, 2.0 * math.pi)
        orig = trunk_at(sz)
        d = Vector((math.cos(az), math.sin(az), rng.uniform(-0.36, -0.12))).normalized()
        sl = rng.uniform(0.045, 0.085)
        bark.add_tube([orig, orig + d * sl], [0.0055, 0.002], segs=4)

    # 19-20 overlapping dense drooping whorls with secondary hanging needle curtains
    n_whorls = 20 if tall_park else 19
    for wi in range(n_whorls):
        wt = wi / (n_whorls - 1)
        wz = base_z_fol + wt * (0.955 - base_z_fol)
        # Broad lush lower-to-mid skirt, smoothly fuller upper spire (matches user_ref01 & user_ref02!)
        env = ((1.0 - wt * 0.88) ** 0.70) * (0.90 + 0.16 * math.sin(wt * math.pi))
        tier_len = max(0.056, max_r * env * rng.uniform(0.88, 1.12))
        n_boughs = 7 if wt < 0.55 else (6 if wt < 0.82 else 5)
        if wi >= n_whorls - 2:
            n_boughs = 4
        phase = wi * 0.83 + rng.uniform(-0.18, 0.18)

        for bi in range(n_boughs):
            az = phase + (2.0 * math.pi * bi / n_boughs) + rng.uniform(-0.20, 0.20)
            bz = wz + rng.uniform(-0.014, 0.014)
            orig = trunk_at(bz)
            blen = tier_len * rng.uniform(0.86, 1.14)

            # Deep graceful Norway spruce droop on lower/mid boughs, gently rising near spire
            droop_amt = -0.34 * (1.0 - wt) + 0.12 * wt
            dir_xy = Vector((math.cos(az), math.sin(az), 0.0))
            b_pts = []
            b_rad = []
            for j in range(4):
                u = j / 3.0
                z_curve = droop_amt * blen * u + 0.105 * blen * (u * u) - 0.005
                b_pts.append(orig + dir_xy * (blen * 0.80 * u) + Vector((0, 0, z_curve)))
                b_rad.append(max(0.0014, 0.0052 * (1.0 - 0.62 * wt) * (1.0 - 0.78 * u)))
            bark.add_tube(b_pts, b_rad, segs=4, uv_scale_u=0.6, uv_scale_v=1.5)

            fwd = (b_pts[-1] - b_pts[0]).normalized()
            side = Vector((-dir_xy.y, dir_xy.x, 0.0))
            c_len = max(0.088, blen * 1.24)
            c_wid = max(0.084, blen * 0.96)
            q_main = rng.choice((0, 1))
            q_low = rng.choice((2, 3))

            # 1. Primary sweeping bough frond
            fol.add_curved_card(
                orig + dir_xy * 0.006 + Vector((0, 0, 0.006)),
                fwd, side, c_len, c_wid, q_main,
                orig + fwd * (blen * 0.55), cup=0.17, droop=0.25, twist_rad=rng.uniform(-0.15, 0.15),
            )

            # 2. Hanging drooping secondary needle curtain (kept well above ground!)
            if 0.04 < wt < 0.86:
                fwd_hang = (fwd * 0.78 + Vector((0, 0, -0.58))).normalized()
                rt_hang = (side * 0.88 + Vector((0, 0, 0.46))).normalized()
                fol.add_curved_card(
                    b_pts[1] + Vector((0, 0, -0.003)),
                    fwd_hang, rt_hang, c_len * 0.68, c_wid * 0.82, q_low,
                    b_pts[1] + Vector((0, 0, -0.03)), cup=0.19, droop=0.18, twist_rad=rng.uniform(-0.20, 0.20),
                )

            # 3. Fanned left/right lateral needle fronds filling the tier densely
            if wt < 0.82:
                for sgn in (-1.0, 1.0):
                    s_dir = (fwd * 0.76 + side * (sgn * 0.60) + Vector((0, 0, -0.18))).normalized()
                    s_rt = s_dir.cross(Vector((0, 0, 1))).normalized()
                    s_orig = b_pts[1] + side * (sgn * 0.010)
                    fol.add_curved_card(
                        s_orig, s_dir, s_rt, c_len * 0.80, c_wid * 0.84,
                        q_low if sgn < 0 else q_main,
                        s_orig + s_dir * (c_len * 0.4), cup=0.18, droop=0.24, twist_rad=sgn * 0.22,
                    )

            # 4. Inner shaded core filler around trunk (prevents hollow gaps while letting dark trunk peek through low down)
            if 0.18 < wt < 0.88:
                in_fwd = (fwd + Vector((0, 0, -0.36))).normalized()
                fol.add_curved_card(
                    orig + Vector((0, 0, 0.012)), in_fwd, side, c_len * 0.70, c_wid * 0.86, q_low,
                    orig + Vector((0, 0, 0.02)), cup=0.22, droop=0.20,
                )

    # Full dense spire apex tuft
    for tz, n_tuft, cl, cw in ((0.89, 7, 0.125, 0.095), (0.94, 6, 0.105, 0.082)):
        top_p = trunk_at(tz)
        for k in range(n_tuft):
            az = 2.0 * math.pi * k / n_tuft + tz * 5.0
            fwd = Vector((math.cos(az) * 0.34, math.sin(az) * 0.34, 0.92)).normalized()
            rt = Vector((-math.sin(az), math.cos(az), 0.0))
            fol.add_curved_card(top_p, fwd, rt, cl, cw, rng.choice((0, 1)), Vector((0, 0, 0.96)), cup=0.16, droop=0.08)

    return bark, fol, Vector((0, 0, 0.54))


def build_bockenem_spruces() -> None:
    """Build dedicated Bockenem Norway Spruce FBXs & 2K dark-spruce textures."""
    _prepare_bockenem_spruce_textures()

    for name, variant, seed in (
        ("bockenem_spruce_a", "a", 8101),
        ("bockenem_spruce_b", "b", 8102),
    ):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mat_bark = bpy.data.materials.new(f"Mat_{name}_Bark")
        mat_fol = bpy.data.materials.new(f"Mat_{name}_Branch")

        bark_b, fol_b, crown_c = _build_mature_norway_spruce(variant, seed)
        obj_bark = bark_b.to_object(f"{name}_Bark", mat_bark)
        obj_fol = fol_b.to_object(f"{name}_Foliage", mat_fol, crown_c)
        bpy.context.scene.collection.objects.link(obj_bark)
        bpy.context.scene.collection.objects.link(obj_fol)

        # Normalize combined height to Z in [~-0.03, 1.0]
        bpy.context.view_layer.update()
        zs = [v.co.z for v in obj_bark.data.vertices] + [v.co.z for v in obj_fol.data.vertices]
        scale = 1.0 / max(max(zs), 1e-4)
        for obj in (obj_bark, obj_fol):
            for v in obj.data.vertices:
                v.co *= scale
            obj.data.update()

        tri_b = sum(len(p.vertices) - 2 for p in obj_bark.data.polygons)
        tri_f = sum(len(p.vertices) - 2 for p in obj_fol.data.polygons)
        zs = [v.co.z for v in obj_bark.data.vertices] + [v.co.z for v in obj_fol.data.vertices]
        xs = [v.co.x for v in obj_fol.data.vertices]

        bpy.ops.object.select_all(action="DESELECT")
        obj_bark.select_set(True)
        obj_fol.select_set(True)
        bpy.context.view_layer.objects.active = obj_bark

        fbx_path = os.path.join(FOL_OUT_DIR, f"{name}.fbx")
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
        print(
            f"[BockenemSpruce] Exported {name}.fbx: bark_tris={tri_b}, fol_tris={tri_f}, "
            f"total={tri_b + tri_f}, Z=[{min(zs):.3f}, {max(zs):.3f}], width={max(xs) - min(xs):.3f}, "
            f"bytes={os.path.getsize(fbx_path)}"
        )


if __name__ == "__main__":
    build_bockenem_spruces()
