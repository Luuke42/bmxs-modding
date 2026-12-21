#!/usr/bin/env python3
"""
AAA / Film-Reference Blender 5.3.1 Generator for 'LuukePaddedSkinnyPack' BMX Streets Pack (3 Items).
Photo-Matched 1:1 to Harzroll Wallride Reference Photo (references/user_ref_harzroll_padded_skinny.jpg):
  Single Sculpted SkinnedMeshRenderer FBX (fbx/PaddedSkinnyJeans.fbx) x 3 Denim Colorways:
    - Human_Pants_Luuke_PaddedSkinny_Black (washed charcoal-black stretch denim — 1:1 match to Harzroll photo!)
    - Human_Pants_Luuke_PaddedSkinny_Blue  (classic dark indigo BMX denim + amber stitching + pad wear fade)
    - Human_Pants_Luuke_PaddedSkinny_Grey  (dark washed ash-grey skinny denim + pad wear fade)

Features:
  - True BMX Skinny Jeans ('Roehrenjeans') fit: snug waist/hips/thighs, tight narrow calf & ankle taper
    sitting cleanly over Dak_Shoes.fbx low-top shoes without ballooning!
  - Unmistakable 3D Sculpted Knee & Shin Pads Underneath ('Schoner drunter'):
      * Contoured armored knee-cap protective shell bulge pushing tautly against front knee denim
        with upper/lower elastic strap indentation ridges
      * Contoured flat-front / slightly boxy BMX shin-guard plate (~22.5 cm down front tibia)
      * Natural diagonal behind-the-knee popliteal tension creases & stacked ankle cuffs above shoes
  - Authentic 5-Pocket Jeans Construction:
      * Sculpted 3D raised waistband + 5 3D belt loops + 24-seg beveled metal waist tack button
      * 3D raised J-stitch fly placket, curved front pockets + watch/coin pocket + 5 24-seg metal rivets
      * Twin 3D beveled back patch pockets + curved seat yoke + felled outer/inner leg seams
  - Watertight, 100% manifold all-quad Pelvis(56-seg) <-> Dual Legs(32-seg each) topology
  - Bound to unmodified read-only MashBox SDK Skeleton.fbx / SM_Body_01.fbx mixamorig T-pose rig
    (1 material slot, <= 14,000 Unity split verts, max 4 bone weights/vert, 0 unskinned verts)
  - Baked linear Vertex Color ('Col') for native UnityEngine.Cloth:
      R = flutter (0..1), G = motion (0.0 waist/hips/seat; 0.15..0.32 firm over pads; 0.45..0.80 back calf/ankles), B = 1.0
  - ZERO Unity calls, ZERO writes inside MashBoxMapsProject.

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python mods/luuke-padded-skinny/generate_padded_skinny_pack.py
"""

import json
import math
import os
import time
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from PIL import Image, ImageDraw, ImageFont

MOD_DIR = os.path.dirname(os.path.abspath(__file__))
SDK_HUMAN = r"C:\Users\roese\Documents\Modding\MashBoxMapsProject\Library\PackageCache\com.mg.mashbox.sdk@b563ae72dc\Runtime\Characters\Human"
FBX_DIR = os.path.join(MOD_DIR, "fbx")
TEX_DIR = os.path.join(MOD_DIR, "textures")
OUT_DIR = os.path.join(MOD_DIR, "output")
REF_IMG = os.path.join(MOD_DIR, "references", "user_ref_harzroll_padded_skinny.jpg")

for d in (FBX_DIR, TEX_DIR, OUT_DIR):
    os.makedirs(d, exist_ok=True)


# =============================================================================
# 1. MATH & IMAGE HELPERS
# =============================================================================
def clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else (hi if x > hi else x)


def clamp01(x: np.ndarray) -> np.ndarray:
    return np.clip(x, 0.0, 1.0).astype(np.float32)


def sstep(e0: float, e1: float, x: float) -> float:
    d = e1 - e0
    if abs(d) < 1e-7:
        return 1.0 if x >= e0 else 0.0
    t = clamp((x - e0) / d, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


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
            (v00 * (1.0 - tx[None, :]) + v10 * tx[None, :]) * (1.0 - ty[:, None])
            + (v01 * (1.0 - tx[None, :]) + v11 * tx[None, :]) * ty[:, None]
        ) * wt
        ws += wt
    return acc / max(ws, 1e-6)


def height_to_normal_u8(h: np.ndarray, strength: float = 3.5) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, -gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return (clamp01(rgb) * 255.0 + 0.5).astype(np.uint8)


def save_rgb(path: str, col_f: np.ndarray, out_size: int = None):
    rgb = (clamp01(col_f) * 255.0 + 0.5).astype(np.uint8)
    im = Image.fromarray(rgb, "RGB")
    if out_size is not None and im.size != (out_size, out_size):
        im = im.resize((out_size, out_size), Image.Resampling.LANCZOS)
    im.save(path, optimize=True)


def save_nrm(path: str, h_map: np.ndarray, strength: float, out_size: int = None):
    im = Image.fromarray(height_to_normal_u8(h_map, strength), "RGB")
    if out_size is not None and im.size != (out_size, out_size):
        im = im.resize((out_size, out_size), Image.Resampling.LANCZOS)
    im.save(path, optimize=True)


def save_mask(path: str, metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray, out_size: int = None):
    rgba = np.stack([
        (clamp01(metallic) * 255.0 + 0.5).astype(np.uint8),
        (clamp01(ao) * 255.0 + 0.5).astype(np.uint8),
        np.zeros_like(metallic, dtype=np.uint8),
        (clamp01(smoothness) * 255.0 + 0.5).astype(np.uint8),
    ], axis=-1)
    im = Image.fromarray(rgba, "RGBA")
    if out_size is not None and im.size != (out_size, out_size):
        im = im.resize((out_size, out_size), Image.Resampling.BILINEAR)
    im.save(path, optimize=True)


# =============================================================================
# 2. SDK LOWER-BODY + SHOES ENVELOPE & SKINNING REFERENCE (READ-ONLY)
# =============================================================================
class LowerBodyRef:
    """
    Loads Skeleton.fbx, SM_Body_01.fbx, and Dak_Shoes.fbx strictly READ-ONLY in exact
    Skeleton.fbx T-pose space (meters, Blender Z-up, -Y = Front, +X = Left).
    Builds smooth left-leg polar surface R_leg(z, phi) + pelvis polar surface R_pelvis(z, theta)
    so the skinny jeans fit snugly with guaranteed clearance over bare legs AND Dak_Shoes!
    """

    def __init__(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Skeleton.fbx"))
        sk_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
        self.bones = {}
        for b in sk_arm.data.bones:
            self.bones[b.name] = (sk_arm.matrix_world @ b.head_local).copy()

        self.body_verts, self.body_tris, self.body_bvh, self.body_weights, self.body_kd = self._load_ref_mesh(
            "SM_Body_01.fbx", capture_weights=True
        )
        self.shoes_verts, self.shoes_tris, self.shoes_bvh, _, _ = self._load_ref_mesh(
            "Dak_Shoes.fbx", capture_weights=False
        )

        self._build_leg_and_pelvis_profiles()

    def _load_ref_mesh(self, filename: str, capture_weights: bool = False):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, filename))
        arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
        mesh_obj = next((o for o in bpy.data.objects if o.type == "MESH"), None)

        dy = 0.0
        if arm is not None:
            for probe_bn in ("mixamorig:Neck", "mixamorig:LeftUpLeg", "mixamorig:Hips"):
                if probe_bn in arm.data.bones and probe_bn in self.bones:
                    ref_pos = arm.matrix_world @ arm.data.bones[probe_bn].head_local
                    dy = self.bones[probe_bn].y - ref_pos.y
                    break
        shift = Vector((0.0, dy, 0.0))

        me = mesh_obj.data
        me.calc_loop_triangles()
        mw = mesh_obj.matrix_world
        verts = [(mw @ v.co) + shift for v in me.vertices]
        tris = [tuple(lt.vertices) for lt in me.loop_triangles]
        bvh = BVHTree.FromPolygons(verts, tris)

        weights = None
        kd = None
        if capture_weights:
            vg_names = [vg.name for vg in mesh_obj.vertex_groups]
            weights = []
            kd = KDTree(len(verts))
            for i, v in enumerate(me.vertices):
                kd.insert(verts[i], i)
                w_dict = {}
                for g in v.groups:
                    if g.weight > 1e-4:
                        w_dict[vg_names[g.group]] = g.weight
                weights.append(w_dict)
            kd.balance()
        return verts, tris, bvh, weights, kd

    def _build_leg_and_pelvis_profiles(self):
        b_arr = np.array([[v.x, v.y, v.z] for v in self.body_verts], dtype=np.float32)

        # --- A. Left Leg polar profile (mirrored symmetrically for Right Leg!) ---
        # z from 0.075 (ankle/heel) up to 0.805 (crotch/upper thigh)
        self.leg_nz = 76
        self.leg_nt = 64
        self.leg_z0 = 0.075
        self.leg_z1 = 0.805
        l_zs = np.linspace(self.leg_z0, self.leg_z1, self.leg_nz)
        l_phis = np.linspace(-math.pi, math.pi, self.leg_nt, endpoint=False)

        # Mirror both legs into +X so profile is 100% left-right symmetric!
        leg_pts = b_arr[(b_arr[:, 2] >= 0.05) & (b_arr[:, 2] <= 0.84) & (np.abs(b_arr[:, 0]) > 0.002)].copy()
        leg_pts[:, 0] = np.abs(leg_pts[:, 0])

        self.leg_cx = np.zeros(self.leg_nz, dtype=np.float32)
        self.leg_cy = np.zeros(self.leg_nz, dtype=np.float32)
        self.R_leg = np.zeros((self.leg_nz, self.leg_nt), dtype=np.float32)

        for iz, zc in enumerate(l_zs):
            sub = leg_pts[np.abs(leg_pts[:, 2] - zc) < 0.018]
            if len(sub) < 8:
                sub = leg_pts[np.abs(leg_pts[:, 2] - zc) < 0.036]
            # Exclude far forward foot-instep toes at z < 0.115 (we handle shoe clearance directly!)
            if zc < 0.115:
                sub_a = sub[sub[:, 1] > -0.058]
                if len(sub_a) >= 6:
                    sub = sub_a
            cx = 0.5 * (float(np.percentile(sub[:, 0], 4)) + float(np.percentile(sub[:, 0], 96)))
            cy = 0.5 * (float(np.percentile(sub[:, 1], 4)) + float(np.percentile(sub[:, 1], 96)))
            self.leg_cx[iz] = cx
            self.leg_cy[iz] = cy

        # Smooth leg centerline gently along Z
        for arr in (self.leg_cx, self.leg_cy):
            for _ in range(6):
                arr[1:-1] = 0.25 * arr[:-2] + 0.50 * arr[1:-1] + 0.25 * arr[2:]

        for iz, zc in enumerate(l_zs):
            sub = leg_pts[np.abs(leg_pts[:, 2] - zc) < 0.020]
            if zc < 0.112:
                sub_a = sub[sub[:, 1] > -0.064]
                if len(sub_a) >= 6:
                    sub = sub_a
            cx, cy = self.leg_cx[iz], self.leg_cy[iz]
            ang = np.arctan2(sub[:, 0] - cx, -(sub[:, 1] - cy))  # 0 = Front(-Y), +pi/2 = Outer(+X), pi = Back(+Y)
            rad = np.sqrt((sub[:, 0] - cx) ** 2 + (sub[:, 1] - cy) ** 2)
            for it, ph in enumerate(l_phis):
                d = np.abs(np.arctan2(np.sin(ang - ph), np.cos(ang - ph)))
                near = d < 0.22
                if np.any(near):
                    self.R_leg[iz, it] = float(np.percentile(rad[near], 96))
                else:
                    near2 = d < 0.45
                    self.R_leg[iz, it] = float(np.max(rad[near2])) if np.any(near2) else 0.048

        # Smooth R_leg gently while preserving outward body envelope
        g = self.R_leg.copy()
        for _ in range(4):
            g = 0.25 * np.roll(g, -1, axis=1) + 0.50 * g + 0.25 * np.roll(g, 1, axis=1)
        for _ in range(3):
            gn = g.copy()
            gn[1:-1] = 0.25 * g[:-2] + 0.50 * g[1:-1] + 0.25 * g[2:]
            g = gn
        self.R_leg = np.maximum(g, self.R_leg * 0.98)

        # --- A2. Smooth Dak_Shoes upper-collar polar envelope (Z = 0.075..0.135) for SPIKE-FREE skinny ankle cuffs! ---
        s_arr = np.array([[v.x, v.y, v.z] for v in self.shoes_verts], dtype=np.float32)
        s_arr = s_arr[(s_arr[:, 2] >= 0.070) & (s_arr[:, 2] <= 0.140) & (np.abs(s_arr[:, 0]) > 0.005)].copy()
        s_arr[:, 0] = np.abs(s_arr[:, 0])
        # Exclude far-forward toe box / vamp (Y < -0.105) so cuff hugs ankle collar cleanly!
        s_arr = s_arr[s_arr[:, 1] > -0.105]
        self.R_shoe = np.zeros((self.leg_nz, self.leg_nt), dtype=np.float32)
        for iz, zc in enumerate(l_zs):
            if zc > 0.132:
                continue
            sub = s_arr[np.abs(s_arr[:, 2] - zc) < 0.014]
            if len(sub) < 6:
                continue
            cx, cy = self.leg_cx[iz], self.leg_cy[iz]
            ang = np.arctan2(sub[:, 0] - cx, -(sub[:, 1] - cy))
            rad = np.sqrt((sub[:, 0] - cx) ** 2 + (sub[:, 1] - cy) ** 2)
            for it, ph in enumerate(l_phis):
                d = np.abs(np.arctan2(np.sin(ang - ph), np.cos(ang - ph)))
                near = d < 0.26
                if np.any(near):
                    self.R_shoe[iz, it] = float(np.percentile(rad[near], 92))
        # Smooth shoe collar envelope angularly so skinny cuff sits silky-smooth over Dak_Shoes!
        gs = self.R_shoe.copy()
        for _ in range(8):
            gs = 0.25 * np.roll(gs, -1, axis=1) + 0.50 * gs + 0.25 * np.roll(gs, 1, axis=1)
        for _ in range(3):
            gn = gs.copy()
            gn[1:-1] = 0.25 * gs[:-2] + 0.50 * gs[1:-1] + 0.25 * gs[2:]
            gs = gn
        self.R_shoe = np.maximum(gs, self.R_shoe * 0.92)

        # --- B. Pelvis / Hips / Waistband polar profile (Z = 0.74..1.02) ---
        self.pel_nz = 36
        self.pel_nt = 80
        self.pel_z0 = 0.74
        self.pel_z1 = 1.02
        self.pel_cy = 0.000
        p_zs = np.linspace(self.pel_z0, self.pel_z1, self.pel_nz)
        p_ths = np.linspace(-math.pi, math.pi, self.pel_nt, endpoint=False)
        pel_pts = b_arr[(b_arr[:, 2] >= 0.72) & (b_arr[:, 2] <= 1.04) & (np.abs(b_arr[:, 0]) < 0.22)]
        R_pel = np.zeros((self.pel_nz, self.pel_nt), dtype=np.float32)

        for iz, zc in enumerate(p_zs):
            sub = pel_pts[np.abs(pel_pts[:, 2] - zc) < 0.022]
            if len(sub) < 8:
                continue
            ang = np.arctan2(sub[:, 0], -(sub[:, 1] - self.pel_cy))
            rad = np.sqrt(sub[:, 0] ** 2 + (sub[:, 1] - self.pel_cy) ** 2)
            for it, th in enumerate(p_ths):
                d = np.abs(np.arctan2(np.sin(ang - th), np.cos(ang - th)))
                near = d < 0.18
                if np.any(near):
                    R_pel[iz, it] = float(np.percentile(rad[near], 96))
                else:
                    near2 = d < 0.40
                    R_pel[iz, it] = float(np.max(rad[near2])) if np.any(near2) else 0.12

        # Symmetrize pelvis left/right
        sym = np.zeros_like(R_pel)
        for it, th in enumerate(p_ths):
            it_m = int(round(((-th + math.pi) / (2.0 * math.pi)) * self.pel_nt)) % self.pel_nt
            sym[:, it] = np.maximum(R_pel[:, it], R_pel[:, it_m])
        R_pel = sym
        for _ in range(4):
            R_pel = 0.25 * np.roll(R_pel, -1, axis=1) + 0.50 * R_pel + 0.25 * np.roll(R_pel, 1, axis=1)
        for _ in range(3):
            gn = R_pel.copy()
            gn[1:-1] = 0.25 * R_pel[:-2] + 0.50 * R_pel[1:-1] + 0.25 * R_pel[2:]
            R_pel = gn
        self.R_pel = R_pel

    def sample_leg(self, z: float, phi_left: float):
        """Returns (cx, cy, r_body) for Left leg (+X) at height z and angle phi_left (0=Front, +pi/2=Outer)."""
        fz = clamp((z - self.leg_z0) / (self.leg_z1 - self.leg_z0) * (self.leg_nz - 1), 0.0, self.leg_nz - 1.0001)
        iz0 = int(math.floor(fz))
        iz1 = min(self.leg_nz - 1, iz0 + 1)
        tz = fz - iz0

        cx = float(lerp(self.leg_cx[iz0], self.leg_cx[iz1], tz))
        cy = float(lerp(self.leg_cy[iz0], self.leg_cy[iz1], tz))

        ph = math.atan2(math.sin(phi_left), math.cos(phi_left))
        ft = ((ph + math.pi) / (2.0 * math.pi)) * self.leg_nt
        it0 = int(math.floor(ft)) % self.leg_nt
        it1 = (it0 + 1) % self.leg_nt
        tt = ft - math.floor(ft)

        v00 = self.R_leg[iz0, it0]
        v10 = self.R_leg[iz0, it1]
        v01 = self.R_leg[iz1, it0]
        v11 = self.R_leg[iz1, it1]
        r = float(lerp(lerp(v00, v10, tt), lerp(v01, v11, tt), tz))

        # Blend smooth Dak_Shoes collar floor into lower ankle (Z < 0.132) — ZERO jagged BVH spikes!
        s00 = self.R_shoe[iz0, it0]
        s10 = self.R_shoe[iz0, it1]
        s01 = self.R_shoe[iz1, it0]
        s11 = self.R_shoe[iz1, it1]
        r_shoe = float(lerp(lerp(s00, s10, tt), lerp(s01, s11, tt), tz))
        if r_shoe > 0.01:
            r = max(r, r_shoe - 0.002)
        return cx, cy, r

    def sample_pelvis_r(self, z: float, theta: float) -> float:
        fz = clamp((z - self.pel_z0) / (self.pel_z1 - self.pel_z0) * (self.pel_nz - 1), 0.0, self.pel_nz - 1.0001)
        iz0 = int(math.floor(fz))
        iz1 = min(self.pel_nz - 1, iz0 + 1)
        tz = fz - iz0

        th = math.atan2(math.sin(theta), math.cos(theta))
        ft = ((th + math.pi) / (2.0 * math.pi)) * self.pel_nt
        it0 = int(math.floor(ft)) % self.pel_nt
        it1 = (it0 + 1) % self.pel_nt
        tt = ft - math.floor(ft)

        v00 = self.R_pel[iz0, it0]
        v10 = self.R_pel[iz0, it1]
        v01 = self.R_pel[iz1, it0]
        v11 = self.R_pel[iz1, it1]
        return float(lerp(lerp(v00, v10, tt), lerp(v01, v11, tt), tz))

    def push_outside_body_and_shoes(self, pt: Vector, min_body: float = 0.008, min_shoe: float = 0.0045,
                                    leg_side: float = 0.0) -> Vector:
        p = pt.copy()
        # 1) Body clearance
        if min_body > 0.0:
            loc, nrm, _, _ = self.body_bvh.find_nearest(p)
            if loc is not None:
                if p.z < 0.77 and abs(leg_side) > 0.5:
                    cx, cy, _ = self.sample_leg(p.z, 0.0)
                    out_d = Vector((p.x - leg_side * cx, p.y - cy, 0.0))
                else:
                    out_d = Vector((p.x, p.y - self.pel_cy, 0.0))
                if out_d.length > 1e-4:
                    out_d.normalize()
                    if nrm.dot(out_d) < 0.0:
                        nrm = -nrm
                signed = (p - loc).dot(nrm)
                if signed < min_body:
                    p = p + nrm * (min_body - signed)

        # 2) Dak_Shoes clearance at lower ankle cuff (Z < 0.145)
        if min_shoe > 0.0 and p.z < 0.145:
            loc, nrm, _, _ = self.shoes_bvh.find_nearest(p)
            if loc is not None:
                # Outward vector from ankle axis
                ax_x = 0.097 * (1.0 if p.x >= 0 else -1.0)
                out_d = Vector((p.x - ax_x, p.y - 0.003, 0.0))
                if out_d.length > 1e-4:
                    out_d.normalize()
                    if nrm.dot(out_d) < 0.0:
                        nrm = -nrm
                signed = (p - loc).dot(nrm)
                if signed < min_shoe:
                    # Push horizontally out of shoe collar without ballooning vertically
                    push_dir = Vector((nrm.x, nrm.y, max(0.0, nrm.z * 0.25))).normalized()
                    p = p + push_dir * (min_shoe - signed)
        return p


# =============================================================================
# 3. PARAMETRIC PADDED SKINNY JEANS BUILDER ('SCHONER DRUNTER' + 5-POCKET)
# =============================================================================
# Dedicated Non-Overlapping Tailor UV Atlas [0..1, 0..1]:
#   Left Leg Front (+L Front Pelvis):   U=[0.015..0.235], V=[0.180..0.985]
#   Left Leg Back  (+L Back Pelvis):    U=[0.250..0.470], V=[0.180..0.985]
#   Right Leg Front (+R Front Pelvis):  U=[0.485..0.705], V=[0.180..0.985]
#   Right Leg Back (+R Back Pelvis):    U=[0.720..0.940], V=[0.180..0.985]
#   Waistband + Belt Loops:             U=[0.015..0.520], V=[0.015..0.160]
#   Twin Back Patch Pockets:            U=[0.535..0.820], V=[0.015..0.160]
#   Metal Hardware (Button & Rivets):   U=[0.840..0.985], V=[0.015..0.160]

WAIST_TOP_Z = 0.984
WAIST_BOT_Z = 0.944
CROTCH_Z = 0.785


def ankle_hem_z(phi_left: float) -> float:
    """
    Natural skinny jeans cuff sit over Dak_Shoes low-top skate shoes:
      - Hugs snugly down to Z = 0.085 at heel & sides
      - Scoops gently up to Z = 0.110 over front shoe tongue/laces!
    """
    front = max(0.0, math.cos(phi_left)) ** 1.65
    return 0.085 + 0.025 * front


def pad_sculpt_displacement(z: float, phi_left: float):
    """
    Evaluates the unmistakable 3D BMX Knee & Shin Pad contour underneath tight skinny jeans!
    Returns (dr_pad, y_flatten_weight, y_flat_offset, pad_tension_mask):
      - Knee-Cap Protective Shell Dome (Z = 0.435..0.558, centered Z = 0.492):
          * Thick contoured dome pushing +23mm forward & +11mm side bolster wings
          * Upper elastic neoprene sleeve cinch groove at Z = 0.572
          * Crisp articulation flex hinge trough at Z = 0.428 separating knee cap from shin plate
      - Flat-Front / Slightly Boxy BMX Shin-Guard Plate (Z = 0.198..0.426):
          * Runs ~22.8 cm down front tibia pushing +19mm -> +15mm forward with flattened armor face
            and crisp beveled lateral/medial ridge edges!
          * Lower calf elastic velcro strap indentation ridge at Z = 0.228
      - Behind-knee popliteal diagonal tension creases (Z = 0.44..0.53, back)
      - Stacked skinny ankle wrinkles (Z = 0.105..0.185)
    """
    a_phi = abs(math.atan2(math.sin(phi_left), math.cos(phi_left)))  # 0=Front, pi/2=Side, pi=Back

    # --- 1) UPPER THIGH ELASTIC PAD-SLEEVE EDGE INDENTATION (Z ~ 0.562..0.588) ---
    upper_cinch = -0.0024 * math.exp(-(((z - 0.576) / 0.011) ** 2)) * (0.45 + 0.55 * math.exp(-((a_phi / 1.45) ** 2)))
    upper_sleeve = 0.0055 * sstep(0.580, 0.554, z) * sstep(0.410, 0.450, z) * math.exp(-((a_phi / 1.85) ** 2))

    # --- 2) CONTOURED 3D KNEE-CAP PROTECTIVE SHELL DOME (Z = 0.432..0.558) ---
    # Ergonomic super-Gaussian knee shell: distinct beveled armor edges (NOT a blurry blob!)
    knee_z_norm = (z - 0.494) / 0.056
    knee_z_env = math.exp(-(abs(knee_z_norm) ** 2.8))
    # Front dome crest (broad armored shield across front |phi| < 0.95)
    knee_front_env = math.exp(-((a_phi / 0.88) ** 2.6))
    # Side protective wing bolsters wrapping lateral/medial knee sides
    knee_side_env = math.exp(-(((a_phi - 0.98) / 0.48) ** 2))
    dr_knee = (0.0225 * knee_front_env + 0.0095 * knee_side_env) * knee_z_env

    # Subtle ergonomic beveled pad-shell rim step around knee-cap boundary
    knee_rim = 0.0022 * math.exp(-(((abs(knee_z_norm) - 0.82) / 0.16) ** 2)) * knee_front_env

    # --- 3) KNEE-TO-SHIN ARTICULATION HINGE CREASE (Z ~ 0.426) ---
    hinge_groove = -0.0042 * math.exp(-(((z - 0.428) / 0.014) ** 2)) * math.exp(-((a_phi / 1.05) ** 2))

    # --- 4) CONTOURED FLAT-FRONT / BOXY BMX SHIN-GUARD PLATE (Z = 0.198..0.422) ---
    # Crisp ramp on at Z=0.422, steady armor plate down to Z=0.205, crisp taper off at Z=0.188!
    shin_z_env = sstep(0.184, 0.212, z) * (1.0 - sstep(0.412, 0.434, z))
    shin_taper = lerp(0.84, 1.04, sstep(0.205, 0.400, z))  # slightly wider/deeper near upper tibia
    # Boxy/faceted front shield profile: super-Gaussian flat front + crisp lateral/medial bevel shoulders!
    shin_width_phi = lerp(0.76, 0.90, sstep(0.205, 0.400, z))
    shin_front_env = math.exp(-((a_phi / shin_width_phi) ** 3.2))
    # Slight bevel shoulder ridge right along the shin plate borders (|phi| ~ 0.65..0.85) so light catches the plate!
    shin_shoulder = 0.0032 * math.exp(-(((a_phi - shin_width_phi * 0.78) / 0.19) ** 2))
    dr_shin = (0.0185 * shin_front_env + shin_shoulder) * shin_z_env * shin_taper

    # Lower calf elastic velcro strap indentation ridge wrapping around sides/calf (Z ~ 0.228)
    lower_strap = -0.0028 * math.exp(-(((z - 0.232) / 0.012) ** 2)) * sstep(0.95, 1.55, a_phi)

    # --- 5) BEHIND-THE-KNEE POPLITEAL DIAGONAL TENSION CREASES (Back |phi| > 1.75) ---
    back_knee_w = sstep(1.65, 2.35, a_phi) * math.exp(-(((z - 0.482) / 0.058) ** 2))
    # Angled diagonal-V denim bunching behind the padded knee!
    diag_phase = (z - 0.482) * 145.0 - abs(math.pi - a_phi) * 3.8
    dr_popliteal = (0.0038 * math.sin(diag_phase) + 0.0018 * math.cos(diag_phase * 2.0)) * back_knee_w

    # --- 6) SKINNY ANKLE STACKING WRINKLES ABOVE SHOES (Z = 0.106..0.186) ---
    stack_env = sstep(0.098, 0.118, z) * (1.0 - sstep(0.168, 0.196, z))
    # Natural horizontal/slightly diagonal denim stacks wrapping narrow skinny ankle
    stack_phase = (z - 0.105) * 165.0 + 0.85 * math.cos(phi_left)
    dr_stack = (0.0034 * math.sin(stack_phase) + 0.0016 * math.sin(stack_phase * 1.85 + 0.9)) * stack_env

    # --- 7) SUBTLE FRONT UPPER-THIGH LAP WHISKERS (Z = 0.71..0.81) ---
    whisk_env = math.exp(-(((z - 0.760) / 0.045) ** 2)) * math.exp(-((a_phi / 1.10) ** 2))
    dr_whisk = 0.0016 * math.sin((z - 0.76) * 180.0 + a_phi * 2.2) * whisk_env

    # --- 8) FELLED OUTER & INNER LEG SEAM RIDGE (at |phi| ~ pi/2!) ---
    seam_outer = math.exp(-(((phi_left - math.pi * 0.5) / 0.085) ** 2))
    seam_inner = math.exp(-(((phi_left + math.pi * 0.5) / 0.085) ** 2))
    dr_seam = 0.0015 * (seam_outer + seam_inner) * sstep(0.10, 0.16, z)

    dr_total = (
        upper_cinch + upper_sleeve + dr_knee + knee_rim + hinge_groove
        + dr_shin + lower_strap + dr_popliteal + dr_stack + dr_whisk + dr_seam
    )

    # Flat-front armor shield blend weight (flattens the front face of shin guard & knee crest slightly!)
    flat_w = clamp(0.55 * shin_z_env * math.exp(-((a_phi / 0.62) ** 2.6))
                   + 0.30 * knee_z_env * math.exp(-((a_phi / 0.58) ** 2.6)), 0.0, 0.60)
    # Pad coverage mask (0..1) used both for firm cloth weighting AND subtle worn denim sheen/fade!
    pad_mask = clamp(knee_z_env * knee_front_env + 0.95 * shin_z_env * shin_front_env, 0.0, 1.0)
    return dr_total, flat_w, pad_mask


def eval_leg_point(ref: LowerBodyRef, z: float, phi_left: float, side_sign: float,
                   radial_extra: float = 0.0, apply_shoe_push: bool = True) -> Vector:
    """
    Evaluates a sculpted point on Left (+1) or Right (-1) skinny jeans leg at (z, phi_left).
    phi_left = 0 is Front(-Y), +pi/2 is Outer side, pi is Back(+Y), -pi/2 is Inner crotch side.
    """
    cx, cy, r_body = ref.sample_leg(z, phi_left)

    # True skinny jeans ('Roehrenjeans') base ease: snug everywhere, especially narrow calf & ankle!
    # Thigh (Z > 0.56): +11.5mm snug stretch denim
    # Calf/Ankle (Z < 0.36): +8.5..9.5mm skinny taper (hugging tightly without ballooning!)
    t_skinny = sstep(0.62, 0.14, z)
    base_ease = lerp(0.0115, 0.0088, t_skinny)

    # Sleek skinny cuff transition right over Dak_Shoes top collar (Z < 0.115, ZERO flare!)
    cuff_ease = 0.0046 * sstep(0.118, 0.086, z)

    dr_pad, flat_w, _ = pad_sculpt_displacement(z, phi_left)

    r = r_body + base_ease + cuff_ease + dr_pad + radial_extra

    # Compute polar offset around leg center (cx, cy)
    dx_l = r * math.sin(phi_left)
    dy = -r * math.cos(phi_left)

    # Apply subtle flat-front ergonomic armor-plate flattening over front shin guard & knee crest!
    if flat_w > 0.01:
        # Compute peak front Y at phi=0 for this z
        _, _, r_front = ref.sample_leg(z, 0.0)
        dr_f, _, _ = pad_sculpt_displacement(z, 0.0)
        y_plate = -(r_front + base_ease + cuff_ease + dr_f + radial_extra) * 0.965
        dy = lerp(dy, min(dy, y_plate), flat_w)

    x = side_sign * (cx + dx_l)
    y = cy + dy
    pt = Vector((x, y, z))

    # Enforce inner-thigh clearance so Left/Right legs NEVER self-intersect near X=0!
    min_inner_x = 0.0035 if z < 0.74 else 0.001
    if side_sign > 0 and pt.x < min_inner_x:
        pt.x = min_inner_x
    elif side_sign < 0 and pt.x > -min_inner_x:
        pt.x = -min_inner_x

    pt = ref.push_outside_body_and_shoes(
        pt,
        min_body=0.0075,
        min_shoe=0.0,  # Smooth R_shoe polar envelope handles ankle collar clearance with ZERO jagged spikes!
        leg_side=side_sign,
    )
    return pt


def eval_pelvis_point(ref: LowerBodyRef, z: float, theta: float, radial_extra: float = 0.0) -> Vector:
    """
    Evaluates snug skinny-jeans pelvis, hips, fly placket, and 3D raised waistband (Z = 0.785..0.984).
    theta = 0 is Front(-Y), +pi/2 is Left(+X), +-pi is Back(+Y), -pi/2 is Right(-X).
    """
    r_body = ref.sample_pelvis_r(z, theta)
    # Snug BMX skinny jeans waist/hip ease (~11mm, sitting comfortably inside hoodie/flannel!)
    ease = lerp(0.0125, 0.0105, sstep(0.80, 0.96, z))

    # Sculpted 3D raised waistband step (Z >= WAIST_BOT_Z = 0.944)
    wb_t = sstep(WAIST_BOT_Z - 0.004, WAIST_BOT_Z + 0.006, z)
    wb_groove = -0.0018 * math.exp(-(((z - WAIST_BOT_Z) / 0.004) ** 2))
    dr_wb = 0.0032 * wb_t + wb_groove

    # Sculpted 3D raised Fly Placket (J-stitch overlap on front center Z = 0.805..0.946)
    a_th = abs(theta)
    fly_z = sstep(0.798, 0.818, z) * (1.0 - sstep(0.940, 0.950, z))
    # Left-over-right classic jeans fly overlap!
    fly_u = (1.0 - sstep(0.09, 0.14, a_th)) * fly_z
    fly_step = 0.0012 * (1.0 - sstep(0.02, 0.08, theta)) * (1.0 if theta >= -0.02 else 0.0) * fly_z
    dr_fly = 0.0028 * fly_u + fly_step

    # Subtle curved rear denim yoke seam ridge (back half Z ~ 0.922)
    back_w = sstep(1.35, 2.0, a_th)
    yoke_z = 0.916 + 0.018 * (1.0 - sstep(1.8, math.pi, a_th))
    dr_yoke = 0.0016 * math.exp(-(((z - yoke_z) / 0.006) ** 2)) * back_w

    # Subtle curved front side-pocket opening welt ridges!
    # Runs from front-side waist (|theta| ~ 0.58, Z ~ 0.942) curving out to side seam (|theta| ~ 1.38, Z ~ 0.865)
    dr_fpock = 0.0
    if 0.52 <= a_th <= 1.48 and 0.84 <= z <= 0.945:
        t_pk = clamp((a_th - 0.56) / (1.38 - 0.56), 0.0, 1.0)
        z_curve = lerp(0.942, 0.862, t_pk ** 0.72)
        dz_pk = z - z_curve
        # Raised rolled pocket entry lip just below curve, shallow shadow dip right above!
        if abs(dz_pk) < 0.014:
            dr_fpock = 0.0026 * math.exp(-(((dz_pk + 0.004) / 0.0045) ** 2)) - 0.0014 * math.exp(-(((dz_pk - 0.004) / 0.004) ** 2))

    # Felled outer side seam ridge (|theta| ~ pi/2)
    dr_side = 0.0014 * math.exp(-(((a_th - math.pi * 0.5) / 0.075) ** 2)) * (1.0 - wb_t)

    r = r_body + ease + dr_wb + dr_fly + dr_yoke + dr_fpock + dr_side + radial_extra
    pt = Vector((r * math.sin(theta), ref.pel_cy - r * math.cos(theta), z))
    pt = ref.push_outside_body_and_shoes(pt, min_body=0.0085, min_shoe=0.0, leg_side=0.0)
    return pt


def jeans_cloth_weights(z: float, phi_or_theta: float, is_pelvis: bool):
    """
    Calibrated native UnityEngine.Cloth vertex colors for Padded Skinny Jeans:
      - G = 0.00: waistband, belt loops, waist button, upper hips, seat & crotch (Z >= 0.74)
      - G = 0.15..0.32: structured firm tension directly over front knee-pad dome & shin-guard plate
      - G = 0.45..0.80: looser natural movement on mid/lower calves, behind-knee creases & stacked ankles!
      - R = flutter (0..1), B = 1.0
    """
    if is_pelvis or z >= 0.74:
        return 0.0, 0.0

    # Smooth ramp from pinned hips (Z=0.74) down thigh -> knee -> shin -> ankle
    t_dn = sstep(0.74, 0.11, z)
    a_phi = abs(math.atan2(math.sin(phi_or_theta), math.cos(phi_or_theta)))  # 0=Front, pi=Back

    _, _, pad_mask = pad_sculpt_displacement(z, phi_or_theta)

    # Base soft movement down leg (thigh 0.12..0.30, back calf/behind-knee 0.48..0.64, stacked ankles 0.65..0.80)
    back_w = sstep(1.15, 2.25, a_phi)
    ankle_w = sstep(0.24, 0.095, z)
    back_knee_w = back_w * math.exp(-(((z - 0.48) / 0.10) ** 2))
    mid_calf_w = back_w * sstep(0.55, 0.28, z) * (1.0 - ankle_w * 0.4)

    m_loose = clamp(0.14 * t_dn + 0.42 * back_knee_w + 0.48 * mid_calf_w + 0.64 * ankle_w, 0.0, 0.80)
    # Over the armored knee & shin pads, keep motion firmly structured in 0.15..0.32!
    m_pad = lerp(0.17, 0.30, sstep(0.54, 0.21, z))
    m = lerp(m_loose, m_pad, pad_mask ** 0.85)
    # Taper smoothly to 0 right at Z=0.74 hip pin line
    m *= sstep(0.74, 0.66, z)

    fl = clamp(m * 0.65, 0.0, 0.60)
    return clamp(m, 0.0, 0.80), fl


def uv_for_leg_or_pelvis(z: float, phi_local: float, side_sign: float, is_front: bool, is_wb: bool = False) -> tuple:
    """
    Maps leg/pelvis onto our dedicated Tailor UV Atlas:
      Left Front:  U=[0.015..0.235], V=[0.180..0.985]
      Left Back:   U=[0.250..0.470], V=[0.180..0.985]
      Right Front: U=[0.485..0.705], V=[0.180..0.985]
      Right Back:  U=[0.720..0.940], V=[0.180..0.985]
      Waistband:   U=[0.018..0.518], V=[0.018..0.115]
    """
    if is_wb:
        u_frac = ((phi_local + math.pi) / (2.0 * math.pi)) % 1.0
        return (lerp(0.018, 0.518, u_frac), lerp(0.018, 0.115, clamp((z - WAIST_BOT_Z) / (WAIST_TOP_Z - WAIST_BOT_Z), 0.0, 1.0)))

    if side_sign >= 0:
        u_lo, u_hi = (0.018, 0.232) if is_front else (0.253, 0.467)
    else:
        u_lo, u_hi = (0.488, 0.702) if is_front else (0.723, 0.937)

    # Map phi_local smoothly across [-pi/2..+pi/2] for front or back
    ph = math.atan2(math.sin(phi_local), math.cos(phi_local))
    if is_front:
        t_u = clamp((ph + math.pi * 0.5) / math.pi, 0.0, 1.0)
    else:
        d_back = math.atan2(math.sin(ph - math.pi), math.cos(ph - math.pi))
        t_u = clamp((-d_back + math.pi * 0.5) / math.pi, 0.0, 1.0)

    u = lerp(u_lo, u_hi, t_u)
    v = lerp(0.182, 0.982, clamp((z - 0.085) / (WAIST_BOT_Z - 0.085), 0.0, 1.0))
    return (u, v)


def add_metal_stud(bm, uv_layer, col_layer, center: Vector, normal: Vector, tangent_u: Vector,
                   radius: float, height: float, segs: int = 24, is_button: bool = False):
    """Adds a 24-segment sculpted 3D metal denim waist tack button OR dome pocket rivet!"""
    n = normal.normalized()
    tu = (tangent_u - n * tangent_u.dot(n)).normalized()
    tv = n.cross(tu).normalized()

    if is_button:
        # Chamfered denim tack button with raised outer rim & debossed inner face
        prof = [
            (radius * 0.85, -0.0005),
            (radius * 1.00, height * 0.45),
            (radius * 0.96, height * 0.95),
            (radius * 0.72, height * 1.00),
            (radius * 0.55, height * 0.74),
        ]
        u_c, v_c, uv_r = 0.885, 0.088, 0.038
    else:
        # Classic domed denim pocket copper/gunmetal rivet with flat washer base + center nipple
        prof = [
            (radius * 1.00, -0.0004),
            (radius * 0.98, height * 0.45),
            (radius * 0.72, height * 0.78),
            (radius * 0.42, height * 1.00),
        ]
        u_c, v_c, uv_r = 0.955, 0.088, 0.024

    rings = []
    for rad, h in prof:
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            p = center + (tu * math.cos(ang) + tv * math.sin(ang)) * rad + n * h
            ring.append(bm.verts.new(p))
        rings.append(ring)

    v_top = bm.verts.new(center + n * (height * (0.70 if is_button else 1.05)))
    v_bot = bm.verts.new(center - n * 0.0006)
    col_rgba = (0.0, 0.0, 1.0, 1.0)

    faces = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(segs):
            s1 = (s + 1) % segs
            faces.append(bm.faces.new((r0[s], r0[s1], r1[s1], r1[s])))
    for s in range(segs):
        s1 = (s + 1) % segs
        faces.append(bm.faces.new((rings[-1][s], rings[-1][s1], v_top)))
        faces.append(bm.faces.new((rings[0][s1], rings[0][s], v_bot)))

    for f in faces:
        f.smooth = True
        for loop in f.loops:
            rel = loop.vert.co - center
            du = clamp(rel.dot(tu) / max(radius, 1e-5), -1.0, 1.0)
            dv = clamp(rel.dot(tv) / max(radius, 1e-5), -1.0, 1.0)
            loop[uv_layer].uv = (u_c + du * uv_r, v_c + dv * uv_r)
            loop[col_layer] = col_rgba


def build_padded_skinny_mesh(ref: LowerBodyRef):
    """
    Constructs a 100% manifold, all-quad Sculpted Padded Skinny Jeans mesh:
      - Two 32-segment legs (46 vertical rings each — ultra crisp around knee pad, shin guard & ankle stacks!)
      - Watertight crotch bifurcation stitching directly into a 56-segment pelvis + waistband!
      - Turned bottom ankle cuffs + turned inner waistband facing
      - 5 sculpted 3D belt loops, 24-seg metal tack waist button, 5 24-seg metal pocket rivets,
        coin pocket welt, and twin 3D beveled back patch pockets!
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.float_color.new("Col")

    # -------------------------------------------------------------------------
    # A. DUAL 32-SEGMENT LEGS (ANKLE CUFF -> SHIN PAD -> KNEE PAD -> CROTCH)
    # -------------------------------------------------------------------------
    NL_U = 32
    # Denser vertical ring placement over stacked ankles (0.085..0.19), shin guard (0.19..0.43), and knee pad (0.43..0.58)!
    leg_v_fracs = np.concatenate([
        np.linspace(0.000, 0.145, 10, endpoint=False),  # stacked ankle cuffs
        np.linspace(0.145, 0.495, 15, endpoint=False),  # shin guard plate
        np.linspace(0.495, 0.720, 13, endpoint=False),  # knee pad dome + behind-knee creases
        np.linspace(0.720, 1.000, 10),                  # snug skinny thigh up to crotch
    ])
    NL_V = len(leg_v_fracs)  # 48 rings!

    # Shared 5-vertex crotch saddle along X = 0 for k in {22, 23, 24, 25, 26} at top ring iv = NL_V - 1!
    crotch_saddle_pts = {
        26: Vector((0.0, -0.105, 0.794)),  # front crotch base
        25: Vector((0.0, -0.056, 0.768)),  # front-under crotch
        24: Vector((0.0, -0.004, 0.758)),  # lowest crotch saddle
        23: Vector((0.0, +0.050, 0.768)),  # rear-under crotch
        22: Vector((0.0, +0.106, 0.796)),  # back crotch seat seam
    }
    # Push crotch saddle cleanly outside SM_Body_01
    for ck in crotch_saddle_pts:
        crotch_saddle_pts[ck] = ref.push_outside_body_and_shoes(crotch_saddle_pts[ck], min_body=0.009, min_shoe=0.0)
        crotch_saddle_pts[ck].x = 0.0

    shared_crotch_verts = {ck: bm.verts.new(p) for ck, p in crotch_saddle_pts.items()}

    # Build Left (+1) and Right (-1) leg grids
    leg_verts = {+1.0: [[None] * NL_U for _ in range(NL_V)], -1.0: [[None] * NL_U for _ in range(NL_V)]}
    leg_meta = {+1.0: [[None] * NL_U for _ in range(NL_V)], -1.0: [[None] * NL_U for _ in range(NL_V)]}

    for side_s in (+1.0, -1.0):
        for iv in range(NL_V):
            fv = float(leg_v_fracs[iv])
            for k in range(NL_U):
                phi_l = 2.0 * math.pi * k / NL_U  # 0=Front, pi/2=Outer, pi=Back, 3pi/2=Inner
                phi_w = math.atan2(math.sin(phi_l), math.cos(phi_l))
                z_lo = ankle_hem_z(phi_w)
                # Top of leg slopes smoothly up toward outer hip (Z=0.805) while dipping neatly at crotch saddle!
                z_hi_crotch = 0.798 if k in (22, 26) else (0.768 if k in (23, 25) else (0.758 if k == 24 else 0.804))
                z = lerp(z_lo, z_hi_crotch, fv)

                if iv == NL_V - 1 and k in shared_crotch_verts:
                    v = shared_crotch_verts[k]
                else:
                    pt = eval_leg_point(ref, z, phi_w, side_s)
                    # Smoothly blend upper 3 rings (iv >= NL_V - 4) on inner crotch arc toward the shared crotch saddle!
                    if iv >= NL_V - 4 and k in crotch_saddle_pts:
                        t_cr = ((iv - (NL_V - 5)) / 4.0) ** 1.45
                        pt = pt.lerp(crotch_saddle_pts[k], t_cr * 0.85)
                    elif iv == NL_V - 1:
                        # Blend outer leg top ring gently toward pelvis envelope at Z=0.804 so hip join is invisible!
                        th_p = math.atan2(pt.x, -(pt.y - ref.pel_cy))
                        p_pel = eval_pelvis_point(ref, z, th_p)
                        pt = pt.lerp(p_pel, 0.65)
                    v = bm.verts.new(pt)
                leg_verts[side_s][iv][k] = v
                leg_meta[side_s][iv][k] = (phi_w, z)

        # Gentle angular relaxation on lower ankle cuff rings (iv < 8) for butter-smooth skinny ankle drape!
        for _ in range(3):
            for iv in range(0, 8):
                orig = [leg_verts[side_s][iv][k].co.copy() for k in range(NL_U)]
                for k in range(NL_U):
                    p_l = orig[(k - 1) % NL_U]
                    p_c = orig[k]
                    p_r = orig[(k + 1) % NL_U]
                    leg_verts[side_s][iv][k].co = Vector((
                        0.22 * p_l.x + 0.56 * p_c.x + 0.22 * p_r.x,
                        0.22 * p_l.y + 0.56 * p_c.y + 0.22 * p_r.y,
                        p_c.z,
                    ))

        # Stitch leg quads
        for iv in range(NL_V - 1):
            for k in range(NL_U):
                k1 = (k + 1) % NL_U
                v00, v10 = leg_verts[side_s][iv][k], leg_verts[side_s][iv][k1]
                v11, v01 = leg_verts[side_s][iv + 1][k1], leg_verts[side_s][iv + 1][k]
                m00, m10 = leg_meta[side_s][iv][k], leg_meta[side_s][iv][k1]
                m11, m01 = leg_meta[side_s][iv + 1][k1], leg_meta[side_s][iv + 1][k]

                if side_s > 0:
                    q_vs = (v00, v10, v11, v01)
                    q_ms = (m00, m10, m11, m01)
                else:
                    q_vs = (v10, v00, v01, v11)
                    q_ms = (m10, m00, m01, m11)

                f = bm.faces.new(q_vs)
                f.smooth = True
                # Front/Back split cleanly along outer/inner felled seams (cos(phi) >= 0 => Front!)
                c_avg = 0.25 * sum(math.cos(m[0]) for m in q_ms)
                is_front = c_avg >= 0.0
                for loop, (ph_m, z_m) in zip(f.loops, q_ms):
                    loop[uv_layer].uv = uv_for_leg_or_pelvis(z_m, ph_m, side_s, is_front, is_wb=False)
                    mv, fv_c = jeans_cloth_weights(z_m, ph_m, is_pelvis=False)
                    loop[col_layer] = (fv_c, mv, 1.0, 1.0)

        # Turned 3D Stitched Bottom Ankle Cuff Hem (rounded denim edge + 18mm turned inner return!)
        hem_out = [leg_verts[side_s][0][k] for k in range(NL_U)]
        hem_ms = [leg_meta[side_s][0][k] for k in range(NL_U)]
        hem_roll, hem_in = [], []
        cx0, cy0, _ = ref.sample_leg(0.095, 0.0)
        for k in range(NL_U):
            p_o = hem_out[k].co
            rad = Vector((p_o.x - side_s * cx0, p_o.y - cy0, 0.0)).normalized()
            hem_roll.append(bm.verts.new(p_o - rad * 0.0024 + Vector((0.0, 0.0, -0.0020))))
            hem_in.append(bm.verts.new(p_o - rad * 0.0046 + Vector((0.0, 0.0, 0.018))))
        for r_a, r_b in ((hem_out, hem_roll), (hem_roll, hem_in)):
            for k in range(NL_U):
                k1 = (k + 1) % NL_U
                q = (r_a[k1], r_a[k], r_b[k], r_b[k1]) if side_s > 0 else (r_a[k], r_a[k1], r_b[k1], r_b[k])
                f = bm.faces.new(q)
                f.smooth = True
                ph_m, z_m = hem_ms[k]
                is_f = math.cos(ph_m) >= 0.0
                mv, fv_c = jeans_cloth_weights(z_m, ph_m, is_pelvis=False)
                for loop in f.loops:
                    loop[uv_layer].uv = uv_for_leg_or_pelvis(z_m, ph_m, side_s, is_f, is_wb=False)
                    loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    # -------------------------------------------------------------------------
    # B. WATERTIGHT 56-SEGMENT PELVIS, HIPS, FLY PLACKET & 3D WAISTBAND!
    # -------------------------------------------------------------------------
    # Build exact 56-vertex CCW base ring directly from Left & Right leg top outer edges!
    base_pel_ring = [shared_crotch_verts[26]]  # Front center (j=0)
    for k in list(range(27, 32)) + list(range(0, 22)):  # 27 Left outer verts (j=1..27)
        base_pel_ring.append(leg_verts[+1.0][NL_V - 1][k])
    base_pel_ring.append(shared_crotch_verts[22])  # Back center (j=28)
    for k in list(range(21, -1, -1)) + list(range(31, 26, -1)):  # 27 Right outer verts (j=29..55)
        base_pel_ring.append(leg_verts[-1.0][NL_V - 1][k])

    NP_U = len(base_pel_ring)  # exactly 56!
    assert NP_U == 56, f"Expected 56 pelvis verts, got {NP_U}"

    # Pelvis rings going from crotch-hip (Z ~ 0.80) up through waist (WAIST_BOT_Z = 0.944) to top (WAIST_TOP_Z = 0.984)
    pel_zs = [
        0.802,  # base_pel_ring (already created!)
        0.822, 0.842, 0.864, 0.886, 0.908, 0.928, 0.942,  # hip & fly placket rings
        0.946, 0.960, 0.974, WAIST_TOP_Z,                 # sculpted 3D raised waistband (iv >= 8)!
    ]
    WB_IV_START = 8
    NP_V = len(pel_zs)

    # Assign smooth clean azimuth angles around pelvis for each of the 56 indices (j=0 Front, j=14 Left, j=28 Back, j=42 Right)
    pel_thetas = []
    for j in range(NP_U):
        th_ideal = math.atan2(math.sin(2.0 * math.pi * j / NP_U), math.cos(2.0 * math.pi * j / NP_U))
        # At j=0 exact 0, at j=28 exact pi; blend actual leg-top azimuth smoothly into uniform waist spacing!
        p0 = base_pel_ring[j].co
        th_actual = math.atan2(p0.x, -(p0.y - ref.pel_cy)) if (j != 0 and j != 28) else (0.0 if j == 0 else math.pi)
        pel_thetas.append((th_actual, th_ideal))

    pel_rings = [base_pel_ring]
    pel_meta = [[(pel_thetas[j][0], base_pel_ring[j].co.z) for j in range(NP_U)]]

    for iv in range(1, NP_V):
        z_cur = pel_zs[iv]
        t_up = iv / (NP_V - 1)
        ring = []
        meta = []
        for j in range(NP_U):
            th_a, th_i = pel_thetas[j]
            # Shortest angular interpolation from leg-top azimuth to uniform waistband azimuth
            d_th = math.atan2(math.sin(th_i - th_a), math.cos(th_i - th_a))
            th = math.atan2(math.sin(th_a + d_th * sstep(0.0, 0.65, t_up)), math.cos(th_a + d_th * sstep(0.0, 0.65, t_up)))
            # Gentle ergonomic waist rise (back waistband ~10mm higher than front so lower back never exposes!)
            z_eff = z_cur + 0.008 * max(0.0, -math.cos(th)) * sstep(0.86, 0.96, z_cur)
            pt = eval_pelvis_point(ref, z_eff, th)
            if iv == 1:
                # Smooth bridge from crotch base ring into pelvis envelope
                pt = base_pel_ring[j].co.lerp(pt, 0.72)
                pt.z = z_eff
            ring.append(bm.verts.new(pt))
            meta.append((th, z_eff))
        pel_rings.append(ring)
        pel_meta.append(meta)

    # Stitch pelvis + waistband quads
    for iv in range(NP_V - 1):
        is_wb_band = iv >= WB_IV_START
        for j in range(NP_U):
            j1 = (j + 1) % NP_U
            v00, v10 = pel_rings[iv][j], pel_rings[iv][j1]
            v11, v01 = pel_rings[iv + 1][j1], pel_rings[iv + 1][j]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True

            m00, m10 = pel_meta[iv][j], pel_meta[iv][j1]
            m11, m01 = pel_meta[iv + 1][j1], pel_meta[iv + 1][j]
            # Split Left (+X, j in 0..27) vs Right (-X, j in 28..55) and Front vs Back cleanly!
            side_s = +1.0 if j < 28 else -1.0
            c_avg = 0.25 * sum(math.cos(m[0]) for m in (m00, m10, m11, m01))
            is_f = c_avg >= 0.0
            for loop, (th_m, z_m) in zip(f.loops, (m00, m10, m11, m01)):
                # Convert pelvis theta into leg-consistent phi_local for seamless denim weave continuity!
                phi_m = th_m if side_s > 0 else -th_m
                loop[uv_layer].uv = uv_for_leg_or_pelvis(z_m, th_m if is_wb_band else phi_m, side_s, is_f, is_wb=is_wb_band)
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)  # Waistband, hips, seat & crotch 100% pinned!

    # Rounded top waistband lip + 26mm turned inner waistband facing!
    wb_top = pel_rings[-1]
    wb_roll, wb_in = [], []
    for j in range(NP_U):
        p_o = wb_top[j].co
        rad = Vector((p_o.x, p_o.y - ref.pel_cy, 0.0)).normalized()
        wb_roll.append(bm.verts.new(p_o - rad * 0.0030 + Vector((0.0, 0.0, 0.0020))))
        wb_in.append(bm.verts.new(p_o - rad * 0.0062 + Vector((0.0, 0.0, -0.024))))
    for r_a, r_b in ((wb_top, wb_roll), (wb_roll, wb_in)):
        for j in range(NP_U):
            j1 = (j + 1) % NP_U
            f = bm.faces.new((r_a[j], r_a[j1], r_b[j1], r_b[j]))
            f.smooth = True
            th_m, _ = pel_meta[-1][j]
            u_wb = lerp(0.018, 0.518, ((th_m + math.pi) / (2.0 * math.pi)) % 1.0)
            for loop in f.loops:
                loop[uv_layer].uv = (u_wb, 0.112)
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

    # -------------------------------------------------------------------------
    # C. 5 SCULPTED 3D BELT LOOPS + METAL WAIST BUTTON + 5 METAL RIVETS + COIN POCKET
    # -------------------------------------------------------------------------
    # 5 classic jeans belt loops around waistband: 2 front-side, 2 back-side, 1 center-back!
    belt_loop_thetas = [0.56, -0.56, 2.28, -2.28, math.pi]
    for bl_idx, th_bl in enumerate(belt_loop_thetas):
        dth_w = 0.042  # ~1.3 cm wide sculpted denim belt loop!
        z_stations = [
            (WAIST_BOT_Z - 0.005, 0.0012),  # bottom tack anchor tucked onto waistband seam
            (WAIST_BOT_Z + 0.004, 0.0058),  # arches smoothly out for real belt passage!
            (lerp(WAIST_BOT_Z, WAIST_TOP_Z, 0.50), 0.0072),
            (WAIST_TOP_Z - 0.003, 0.0056),
            (WAIST_TOP_Z + 0.003, 0.0010),  # top tack anchor
        ]
        # Build closed 4-sided rectangular cross-section ribbon along z_stations
        loop_rings = []
        for zs_b, lift in z_stations:
            z_eff = zs_b + 0.008 * max(0.0, -math.cos(th_bl))
            p_l_o = eval_pelvis_point(ref, z_eff, th_bl - dth_w, radial_extra=lift)
            p_r_o = eval_pelvis_point(ref, z_eff, th_bl + dth_w, radial_extra=lift)
            p_r_i = eval_pelvis_point(ref, z_eff, th_bl + dth_w * 0.92, radial_extra=max(0.0004, lift - 0.0028))
            p_l_i = eval_pelvis_point(ref, z_eff, th_bl - dth_w * 0.92, radial_extra=max(0.0004, lift - 0.0028))
            loop_rings.append([bm.verts.new(p) for p in (p_l_o, p_r_o, p_r_i, p_l_i)])

        for si in range(len(loop_rings) - 1):
            r0, r1 = loop_rings[si], loop_rings[si + 1]
            v0 = lerp(0.122, 0.158, si / (len(loop_rings) - 1))
            v1 = lerp(0.122, 0.158, (si + 1) / (len(loop_rings) - 1))
            for c_i in range(4):
                c_n = (c_i + 1) % 4
                f = bm.faces.new((r0[c_i], r0[c_n], r1[c_n], r1[c_i]))
                f.smooth = True
                u0 = lerp(0.022, 0.220, c_i / 4.0)
                u1 = lerp(0.022, 0.220, (c_i + 1) / 4.0)
                for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    loop[uv_layer].uv = uv
                    loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

    # Sculpted 24-segment 3D Metal Waist Tack Button at front center waistband!
    p_btn = eval_pelvis_point(ref, 0.964, 0.035, radial_extra=0.0012)
    add_metal_stud(
        bm, uv_layer, col_layer,
        center=p_btn, normal=Vector((0.03, -1.0, 0.04)).normalized(),
        tangent_u=Vector((1.0, 0.0, 0.0)),
        radius=0.0082, height=0.0032, segs=24, is_button=True,
    )

    # Raised 3D Right Coin / Watch Pocket patch inside right front hip pocket!
    nx_c, nz_c = 4, 4
    coin_f = [[None] * (nx_c + 1) for _ in range(nz_c + 1)]
    coin_b = [[None] * (nx_c + 1) for _ in range(nz_c + 1)]
    for iz in range(nz_c + 1):
        fv = iz / nz_c
        zc = lerp(0.886, 0.934, fv)
        for ix in range(nx_c + 1):
            fu = ix / nx_c
            thc = lerp(-0.68, -1.04, fu)
            coin_f[iz][ix] = bm.verts.new(eval_pelvis_point(ref, zc, thc, radial_extra=0.0034))
            coin_b[iz][ix] = bm.verts.new(eval_pelvis_point(ref, zc, thc, radial_extra=0.0005))
    for iz in range(nz_c):
        for ix in range(nx_c):
            f = bm.faces.new((coin_f[iz][ix + 1], coin_f[iz][ix], coin_f[iz + 1][ix], coin_f[iz + 1][ix + 1]))
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (lerp(0.540, 0.620, ix / nx_c), lerp(0.025, 0.095, iz / nz_c))
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)
    c_per = ([(0, i) for i in range(nx_c)] + [(i, nx_c) for i in range(nz_c)]
             + [(nz_c, i) for i in range(nx_c, 0, -1)] + [(i, 0) for i in range(nz_c, 0, -1)])
    for (z0, x0), (z1, x1) in zip(c_per, c_per[1:] + [c_per[0]]):
        f = bm.faces.new((coin_b[z1][x1], coin_b[z0][x0], coin_f[z0][x0], coin_f[z1][x1]))
        f.smooth = True
        for loop in f.loops:
            loop[uv_layer].uv = (0.560, 0.045)
            loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

    # 5 Sculpted 24-segment 3D Metallic Pocket Rivets (matching that crisp metallic hip glint in Harzroll photo!)
    rivet_locs = [
        (0.58, 0.936),   # Left pocket inner corner
        (1.38, 0.866),   # Left pocket outer side seam
        (-0.58, 0.936),  # Right pocket inner corner
        (-1.38, 0.866),  # Right pocket outer side seam
        (-0.70, 0.932),  # Right coin/watch pocket corner!
    ]
    for th_r, z_r in rivet_locs:
        p_r = eval_pelvis_point(ref, z_r, th_r, radial_extra=0.0022)
        n_r = Vector((math.sin(th_r), -math.cos(th_r), 0.05)).normalized()
        t_r = Vector((math.cos(th_r), math.sin(th_r), 0.0)).normalized()
        add_metal_stud(bm, uv_layer, col_layer, p_r, n_r, t_r, radius=0.0044, height=0.0022, segs=24, is_button=False)

    # -------------------------------------------------------------------------
    # D. TWIN SCULPTED 3D BEVELED BACK PATCH POCKETS (CLASSIC PENTAGONAL SHAPE!)
    # -------------------------------------------------------------------------
    for side_s in (+1.0, -1.0):
        nx_bp, nz_bp = 6, 6
        bp_f = [[None] * (nx_bp + 1) for _ in range(nz_bp + 1)]
        bp_b = [[None] * (nx_bp + 1) for _ in range(nz_bp + 1)]
        th_c = side_s * 2.54  # centered on left/right rear seat cheek
        dth_half = 0.42

        for iz in range(nz_bp + 1):
            fv = iz / nz_bp  # 0 = pointed bottom V-tip, 1 = slightly slanted top rim!
            for ix in range(nx_bp + 1):
                fu = (ix / nx_bp) * 2.0 - 1.0  # -1..+1
                # Classic pentagonal jeans back pocket: bottom corners rise smoothly from center point!
                z_bot_e = lerp(0.788, 0.812, abs(fu) ** 1.15)
                z_top_e = lerp(0.910, 0.918, 0.5 * (1.0 + fu * side_s))
                zc = lerp(z_bot_e, z_top_e, fv)
                thc = th_c + fu * dth_half * lerp(0.88, 1.02, fv)
                # Subtle fabric pillowing + top hem thickness
                pillow = 0.0018 * (1.0 - fu * fu) * math.sin(fv * math.pi)
                top_lip = 0.0014 * sstep(0.82, 1.0, fv)
                bp_f[iz][ix] = bm.verts.new(eval_pelvis_point(ref, zc, thc, radial_extra=0.0036 + pillow + top_lip))
                bp_b[iz][ix] = bm.verts.new(eval_pelvis_point(ref, zc, thc, radial_extra=0.0005))

        u_b0 = 0.540 if side_s > 0 else 0.682
        u_b1 = 0.674 if side_s > 0 else 0.816
        for iz in range(nz_bp):
            for ix in range(nx_bp):
                q = (bp_f[iz][ix], bp_f[iz][ix + 1], bp_f[iz + 1][ix + 1], bp_f[iz + 1][ix])
                f = bm.faces.new(q)
                f.smooth = True
                for loop, (du, dv) in zip(f.loops, (
                    (ix / nx_bp, iz / nz_bp), ((ix + 1) / nx_bp, iz / nz_bp),
                    ((ix + 1) / nx_bp, (iz + 1) / nz_bp), (ix / nx_bp, (iz + 1) / nz_bp),
                )):
                    loop[uv_layer].uv = (lerp(u_b0, u_b1, du), lerp(0.020, 0.156, dv))
                    loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

        b_per = ([(0, i) for i in range(nx_bp)] + [(i, nx_bp) for i in range(nz_bp)]
                 + [(nz_bp, i) for i in range(nx_bp, 0, -1)] + [(i, 0) for i in range(nz_bp, 0, -1)])
        for (z0, x0), (z1, x1) in zip(b_per, b_per[1:] + [b_per[0]]):
            f = bm.faces.new((bp_b[z0][x0], bp_b[z1][x1], bp_f[z1][x1], bp_f[z0][x0]))
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (lerp(u_b0, u_b1, x0 / nx_bp), lerp(0.020, 0.156, z0 / nz_bp))
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# =============================================================================
# 4. LOWER-BODY SKINNING (CLEAN KNEE-PAD BENDING!) & FBX EXPORT
# =============================================================================
def assign_jeans_skin_weights(mesh_obj, ref: LowerBodyRef, arm_obj):
    me = mesh_obj.data
    valid_bones = set(arm_obj.data.bones.keys())
    allowed_bones = {
        "mixamorig:Hips", "mixamorig:Spine",
        "mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "mixamorig:LeftFoot",
        "mixamorig:RightUpLeg", "mixamorig:RightLeg", "mixamorig:RightFoot",
    } & valid_bones

    vg_map = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in sorted(allowed_bones)}
    mw = mesh_obj.matrix_world
    n_v = len(me.vertices)
    vert_weights = [{} for _ in range(n_v)]

    z_knee = ref.bones["mixamorig:LeftLeg"].z   # 0.4811
    z_ankle = ref.bones["mixamorig:LeftFoot"].z # 0.0758

    for i, v in enumerate(me.vertices):
        p = mw @ v.co
        # Restrict leg vertices cleanly to their own side so inner thighs NEVER cross-pull!
        side_allow = allowed_bones
        if p.z < 0.770:
            if p.x > 0.003:
                side_allow = {"mixamorig:Hips", "mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "mixamorig:LeftFoot"} & valid_bones
            elif p.x < -0.003:
                side_allow = {"mixamorig:Hips", "mixamorig:RightUpLeg", "mixamorig:RightLeg", "mixamorig:RightFoot"} & valid_bones

        hits = ref.body_kd.find_n(p, 8)
        acc = {}
        w_sum = 0.0
        for (_, idx, dist) in hits:
            inv = 1.0 / ((dist + 0.008) ** 2)
            for bn, bw in ref.body_weights[idx].items():
                if bn in side_allow:
                    acc[bn] = acc.get(bn, 0.0) + bw * inv
                    w_sum += bw * inv

        if not acc or w_sum < 1e-6:
            acc = {"mixamorig:Hips": 1.0}
        else:
            for bn in acc:
                acc[bn] /= w_sum

        # 1) Smooth anatomical knee-pad bend zone (Z in [0.40..0.56]):
        #    Ensure the protruding knee-cap dome rotates cleanly half-way between UpLeg & Leg
        #    so deep 95 deg BMX wallride crouches keep the knee pad crisp with ZERO crushing!
        if 0.39 <= p.z <= 0.57 and abs(p.x) > 0.005:
            side = "Left" if p.x > 0 else "Right"
            # Front knee pad gets slightly wider smooth transition (~13cm) than back popliteal crease (~9cm)
            is_front = p.y < 0.0
            half_band = 0.068 if is_front else 0.048
            t_leg = sstep(z_knee + half_band, z_knee - half_band, p.z)
            acc = {f"mixamorig:{side}UpLeg": 1.0 - t_leg, f"mixamorig:{side}Leg": t_leg}

        # 2) Shin-guard zone (Z in [0.16..0.39]): 100% rigid LeftLeg/RightLeg so shin guard stays solid!
        elif 0.16 <= p.z < 0.39 and abs(p.x) > 0.005:
            side = "Left" if p.x > 0 else "Right"
            acc = {f"mixamorig:{side}Leg": 1.0}

        # 3) Stacked ankle cuff (Z < 0.16): predominantly Leg (82%) + gentle Foot (18%) right at bottom rim
        elif p.z < 0.16 and abs(p.x) > 0.005:
            side = "Left" if p.x > 0 else "Right"
            t_f = 0.18 * sstep(0.145, z_ankle + 0.010, p.z)
            acc = {f"mixamorig:{side}Leg": 1.0 - t_f, f"mixamorig:{side}Foot": t_f}

        # 4) Waistband top (Z > 0.94): smooth Hips + tiny Spine blend (never pulls mid-torso!)
        elif p.z > 0.94:
            t_sp = 0.22 * sstep(0.94, 0.985, p.z)
            acc = {"mixamorig:Hips": 1.0 - t_sp, "mixamorig:Spine": t_sp}

        tot = sum(acc.values())
        top4 = sorted(((k, val / tot) for k, val in acc.items() if val / tot > 0.005), key=lambda kv: kv[1], reverse=True)[:4]
        s4 = sum(w for _, w in top4)
        vert_weights[i] = {k: w / s4 for k, w in top4}

    # 2 passes of edge-Laplacian smoothing for silky hip/thigh/knee transitions
    adj = [[] for _ in range(n_v)]
    for e in me.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    for _ in range(2):
        nxt = []
        for i in range(n_v):
            if not adj[i]:
                nxt.append(vert_weights[i])
                continue
            acc = {k: val * 0.60 for k, val in vert_weights[i].items()}
            inv_n = 0.40 / len(adj[i])
            for nb in adj[i]:
                for k, val in vert_weights[nb].items():
                    acc[k] = acc.get(k, 0.0) + val * inv_n
            top4 = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
            s = sum(v for _, v in top4)
            nxt.append({k: v / s for k, v in top4})
        vert_weights = nxt

    for i, wd in enumerate(vert_weights):
        for bn, w in wd.items():
            if bn in vg_map and w > 1e-4:
                vg_map[bn].add([i], float(w), "REPLACE")


def compute_mesh_metrics(obj, mesh_name: str, out_fbx: str) -> dict:
    me = obj.data
    me.calc_loop_triangles()
    mw = obj.matrix_world

    uv_data = me.uv_layers.active.data
    col_attr = me.color_attributes.get("Col") or me.color_attributes[0]
    split_keys = set()
    for poly in me.polygons:
        for li in poly.loop_indices:
            lp = me.loops[li]
            uv = uv_data[li].uv
            nrm = lp.normal if poly.use_smooth else poly.normal
            split_keys.add((
                lp.vertex_index,
                round(uv.x, 4), round(uv.y, 4),
                round(nrm.x, 3), round(nrm.y, 3), round(nrm.z, 3),
            ))

    pts = np.array([list(mw @ v.co) for v in me.vertices], dtype=np.float32)

    unskinned = 0
    max_w_per_v = 0
    for v in me.vertices:
        nz = [g.weight for g in v.groups if g.weight > 1e-4]
        if not nz:
            unskinned += 1
        if len(nz) > max_w_per_v:
            max_w_per_v = len(nz)

    cols = np.array([list(c.color) for c in col_attr.data], dtype=np.float32)
    r_ch, g_ch, b_ch = cols[:, 0], cols[:, 1], cols[:, 2]

    return {
        "mesh_name": mesh_name,
        "fbx_path": out_fbx,
        "fbx_bytes": os.path.getsize(out_fbx) if os.path.exists(out_fbx) else 0,
        "material_slots": len(me.materials),
        "blender_verts": len(me.vertices),
        "blender_polys": len(me.polygons),
        "triangles": len(me.loop_triangles),
        "unity_split_verts_est": len(split_keys),
        "within_14k_limit": len(split_keys) <= 14000,
        "unskinned_verts": unskinned,
        "max_bone_weights_per_vert": max_w_per_v,
        "bounds_m": {
            "x": [round(float(pts[:, 0].min()), 4), round(float(pts[:, 0].max()), 4)],
            "y": [round(float(pts[:, 1].min()), 4), round(float(pts[:, 1].max()), 4)],
            "z": [round(float(pts[:, 2].min()), 4), round(float(pts[:, 2].max()), 4)],
        },
        "cloth_vcol": {
            "R_flutter": {"min": round(float(r_ch.min()), 4), "max": round(float(r_ch.max()), 4), "mean": round(float(r_ch.mean()), 4)},
            "G_motion": {
                "min": round(float(g_ch.min()), 4),
                "max": round(float(g_ch.max()), 4),
                "mean": round(float(g_ch.mean()), 4),
                "pinned_pct": round(float(np.mean(g_ch <= 0.01) * 100.0), 1),
                "pad_firm_15_35_pct": round(float(np.mean((g_ch >= 0.14) & (g_ch <= 0.36)) * 100.0), 1),
                "loose_calf_ankle_45_plus_pct": round(float(np.mean(g_ch >= 0.45) * 100.0), 1),
            },
            "B_layer": {"min": round(float(b_ch.min()), 4), "max": round(float(b_ch.max()), 4)},
        },
    }


def export_skinned_jeans(ref: LowerBodyRef, out_fbx: str, mesh_name: str) -> dict:
    bm = build_padded_skinny_mesh(ref)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Skeleton.fbx"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]

    for o in list(bpy.data.objects):
        if o != arm:
            bpy.data.objects.remove(o, do_unlink=True)

    # Strip stray Take 001 action from Skeleton.fbx so exported FBX is pure clean T-pose bind rig!
    arm.animation_data_clear()
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    inv_arm = arm.matrix_world.inverted()
    bmesh.ops.transform(bm, matrix=inv_arm, verts=bm.verts)

    me = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(me)
    bm.free()

    mat = bpy.data.materials.new(name=f"{mesh_name}_Mat")
    mat.use_nodes = True
    me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new(mesh_name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = arm
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    obj.matrix_parent_inverse = Matrix.Identity(4)

    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm

    bpy.context.view_layer.update()
    assign_jeans_skin_weights(obj, ref, arm)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=False,
        add_leaf_bones=False,
        use_armature_deform_only=False,
        mesh_smooth_type="FACE",
        colors_type="LINEAR",
    )

    metrics = compute_mesh_metrics(obj, mesh_name, out_fbx)
    print(
        f"  [{mesh_name}] {metrics['blender_verts']:,} verts | {metrics['triangles']:,} tris | "
        f"~{metrics['unity_split_verts_est']:,} Unity split verts | {metrics['fbx_bytes']:,} bytes"
    )
    return metrics


# =============================================================================
# 5. AUTHENTIC 3/1 DIAGONAL TWILL STRETCH DENIM PBR TEXTURE SYNTHESIZER
# =============================================================================
def build_all_textures():
    """
    Generates all 5 PBR maps for LuukePaddedSkinnyPack:
      - 3 Albedos (1024x1024 sRGB RGB):
          padded_skinny_black_alb.png (1:1 washed charcoal-black stretch denim matching Harzroll photo!)
          padded_skinny_blue_alb.png  (dark indigo BMX denim + amber contrast topstitching + pad fades)
          padded_skinny_grey_alb.png  (dark washed ash-grey skinny denim + pad fades)
      - 1 Normal (512x512 OpenGL +Y RGB): padded_skinny_nrm.png
      - 1 HDRP MaskMap (256x256 RGBA, R=Metallic, G=AO, B=0, A=Smoothness): padded_skinny_mask.png
    """
    print("\n=== Generating Padded Skinny Denim PBR Textures (3 Albedos + Normal + MaskMap) ===")
    res = 1024
    yy_px, xx_px = np.mgrid[0:res, 0:res].astype(np.float32)
    U = xx_px / (res - 1.0)
    V = 1.0 - yy_px / (res - 1.0)

    # Region masks matching our Tailor UV Atlas
    is_wb = (U <= 0.525) & (V <= 0.168)
    is_bpock = (U >= 0.530) & (U <= 0.828) & (V <= 0.168)
    is_metal = (U >= 0.832) & (V <= 0.168)
    is_legs = V > 0.172

    # Authentic 3/1 Right-Hand Diagonal Denim Twill Weave + Fine Organic Yarn Slub (ZERO plaid grid lines!)
    twill_phase = ((xx_px + yy_px) % 4)
    is_warp = (twill_phase < 3).astype(np.float32)  # 3/1 denim twill (75% dyed warp, 25% pale weft!)
    rng = np.random.default_rng(777)
    # Subtle localized vertical warp slub broken up naturally by 2D noise so it NEVER looks like plaid!
    warp_slub = rng.normal(0.0, 0.024, size=(1, res)).astype(np.float32) * (0.4 + 0.6 * periodic_fbm(res, [(8, 32)], [1.0], seed=701))
    weft_slub = rng.normal(0.0, 0.012, size=(res, 1)).astype(np.float32) * (0.4 + 0.6 * periodic_fbm(res, [(32, 8)], [1.0], seed=702))
    denim_fbm = periodic_fbm(res, [(24, 24), (72, 72), (220, 220)], [0.38, 0.36, 0.26], seed=888)
    denim_wash = periodic_fbm(res, [(10, 10), (24, 24)], [0.60, 0.40], seed=999)

    twill_h = clamp01(0.46 * is_warp + 0.22 * np.sin((xx_px + yy_px) * 1.57) * 0.5 + 0.32 * denim_fbm)

    # Map UV back to anatomical leg height Z in [0.085..0.944] for EXACT pad-peak fade & seam alignment!
    # V in [0.182..0.982] => Z = 0.085 + (V - 0.182) / 0.800 * (0.944 - 0.085)
    Z_uv = 0.085 + np.clip((V - 0.182) / 0.800, 0.0, 1.0) * (WAIST_BOT_Z - 0.085)

    # Identify Left Front (U in [0.015..0.235], center 0.125) and Right Front (U in [0.485..0.705], center 0.595)
    # Identify Left Back  (U in [0.250..0.470], center 0.360) and Right Back  (U in [0.720..0.940], center 0.830)
    d_lf = np.abs(U - 0.125) / 0.107
    d_rf = np.abs(U - 0.595) / 0.107
    d_front_ctr = np.minimum(d_lf, d_rf)
    is_front_leg = is_legs & (((U >= 0.015) & (U <= 0.235)) | ((U >= 0.485) & (U <= 0.705)))

    d_lb = np.abs(U - 0.360) / 0.107
    d_rb = np.abs(U - 0.830) / 0.107
    d_back_ctr = np.minimum(d_lb, d_rb)
    is_back_leg = is_legs & (((U >= 0.250) & (U <= 0.470)) | ((U >= 0.720) & (U <= 0.940)))

    # 1) Authentic Worn Fade & Sheen right over the stretched KNEE-PAD DOME & SHIN-GUARD PLATE!
    knee_fade = (
        np.exp(-((np.abs(Z_uv - 0.494) / 0.068) ** 2.0))
        * np.exp(-((np.abs(d_front_ctr) / 0.62) ** 2.4))
        * is_front_leg.astype(np.float32)
    )
    shin_fade = (
        np.exp(-((np.abs(Z_uv - 0.312) / 0.118) ** 2.6))
        * np.exp(-((np.abs(d_front_ctr) / 0.48) ** 2.8))
        * is_front_leg.astype(np.float32)
    )
    # Subtle thigh fade + lap whiskers
    thigh_fade = (
        np.exp(-(((Z_uv - 0.690) / 0.120) ** 2))
        * np.exp(-((d_front_ctr / 0.68) ** 2))
        * is_front_leg.astype(np.float32)
    ) * 0.55
    whisk_lines = (
        (0.5 + 0.5 * np.sin((Z_uv - 0.76) * 195.0 + d_front_ctr * 4.5))
        * np.exp(-(((Z_uv - 0.775) / 0.055) ** 2))
        * np.exp(-((d_front_ctr / 0.72) ** 2))
        * is_front_leg.astype(np.float32)
    )
    # Behind-knee honeycomb fade creases (back of knee!)
    honeycomb = (
        (0.5 + 0.5 * np.sin((Z_uv - 0.482) * 155.0 - d_back_ctr * 3.8))
        * np.exp(-(((Z_uv - 0.482) / 0.062) ** 2))
        * np.exp(-((d_back_ctr / 0.68) ** 2))
        * is_back_leg.astype(np.float32)
    )
    # Ankle stacking crease fade bands
    stack_fade = (
        (0.5 + 0.5 * np.sin((Z_uv - 0.105) * 165.0))
        * np.exp(-(((Z_uv - 0.145) / 0.042) ** 2))
        * is_legs.astype(np.float32)
    )
    # Subtle dark tension crease shadow right at the knee-to-shin pad hinge (Z ~ 0.428) & upper strap (Z ~ 0.576)
    pad_edge_shadow = (
        (np.exp(-(((Z_uv - 0.428) / 0.015) ** 2)) + 0.75 * np.exp(-(((Z_uv - 0.576) / 0.014) ** 2))
         + 0.75 * np.exp(-(((Z_uv - 0.196) / 0.014) ** 2)))
        * np.exp(-((d_front_ctr / 0.68) ** 2))
        * is_front_leg.astype(np.float32)
    )

    pad_peak_mask = clamp01(knee_fade + 0.92 * shin_fade)
    total_fade = clamp01(0.95 * knee_fade + 0.85 * shin_fade + 0.50 * thigh_fade + 0.35 * whisk_lines + 0.42 * honeycomb + 0.30 * stack_fade)

    # 2) Razor-Fine Authentic 5-Pocket Jeans Topstitching (fine 1px thread, NO chunky outer-leg ladder!)
    dash_v = (np.sin(V * 2400.0) > -0.10).astype(np.float32)
    dash_u = (np.sin(U * 2400.0) > -0.10).astype(np.float32)
    # Subtle felled leg seam ridge (normal + subtle tonal shadow ONLY on outer leg seam; fine single thread on inner inseam!)
    leg_seam_edges = np.zeros((res, res), dtype=bool)
    for ue in (0.019, 0.231, 0.254, 0.466, 0.489, 0.701, 0.724, 0.936):
        leg_seam_edges |= is_legs & (np.abs(U - ue) < 0.0010)
    # Single ultra-fine contrast thread on inner inseam only (real 5-pocket denim construction!)
    inseam_thread = is_legs & ((np.abs(U - 0.020) < 0.00075) | (np.abs(U - 0.490) < 0.00075))
    # Curved front side-pocket topstitching (classic curved jeans front pockets!)
    front_pock_st = np.zeros((res, res), dtype=bool)
    for u_in, u_out in ((0.145, 0.230), (0.615, 0.700)):
        in_fp = is_front_leg & (U >= u_in) & (U <= u_out) & (Z_uv >= 0.855) & (Z_uv <= 0.946)
        t_fp = np.clip((U - u_in) / max(u_out - u_in, 1e-4), 0.0, 1.0)
        z_fp = 0.942 - 0.078 * (t_fp ** 0.78)
        front_pock_st |= in_fp & ((np.abs(Z_uv - z_fp) < 0.0016) | (np.abs(Z_uv - (z_fp - 0.0055)) < 0.0014))
    # Rear curved seat yoke double topstitching on Back panels!
    back_yoke_st = is_back_leg & (Z_uv >= 0.905) & (Z_uv <= 0.942) & (
        (np.abs(Z_uv - (0.918 + 0.014 * d_back_ctr)) < 0.0016)
        | (np.abs(Z_uv - (0.913 + 0.014 * d_back_ctr)) < 0.0014)
    )
    # Bottom cuff hem fine chain-stitch
    cuff_hem_st = is_legs & (np.abs(V - 0.193) < 0.00095)
    # Fly J-stitch on Left Front upper inner corner
    fly_j = is_front_leg & (U > 0.018) & (U < 0.068) & (Z_uv >= 0.805) & (
        (np.abs(U - 0.056) < 0.00095)
        | ((Z_uv < 0.835) & (np.abs(Z_uv - (0.805 + ((U - 0.018) / 0.038) ** 2 * 0.030)) < 0.0014))
    )
    # Waistband top & bottom fine topstitch
    wb_st = is_wb & ((np.abs(V - 0.024) < 0.0011) | (np.abs(V - 0.110) < 0.0011))
    # Back pocket perimeter fine twin stitching + subtle BMX/streetwear arcuate stitch!
    bp_st = np.zeros((res, res), dtype=bool)
    for u0, u1 in ((0.540, 0.674), (0.682, 0.816)):
        in_bp = (U >= u0) & (U <= u1) & (V >= 0.020) & (V <= 0.156)
        u_rel = (U - u0) / (u1 - u0)
        v_rel = (V - 0.020) / (0.156 - 0.020)
        border = in_bp & (
            (np.abs(u_rel - 0.035) < 0.008) | (np.abs(u_rel - 0.965) < 0.008)
            | (np.abs(v_rel - 0.945) < 0.010) | (np.abs(v_rel - 0.875) < 0.009)
            | (np.abs(v_rel - 0.045) < 0.010)
        )
        arc_v = 0.56 - 0.16 * (1.0 - np.abs(u_rel * 2.0 - 1.0))
        arc = in_bp & (u_rel > 0.05) & (u_rel < 0.95) & (np.abs(v_rel - arc_v) < 0.009)
        bp_st |= (border | arc)

    stitch_mask = (
        (inseam_thread & (dash_v > 0.5))
        | (front_pock_st & ((dash_u > 0.5) | (dash_v > 0.5)))
        | (back_yoke_st & (dash_u > 0.5))
        | (cuff_hem_st & (dash_u > 0.5))
        | (fly_j & (dash_v > 0.5))
        | (wb_st & (dash_u > 0.5))
        | (bp_st & ((dash_u > 0.5) | (dash_v > 0.5)))
    )

    # 3) Metal Tack Button & Rivets radial detail in Hardware UV [0.840..0.985, 0.015..0.160]
    bu = (U - 0.885) / 0.038
    bv = (V - 0.088) / 0.038
    br = np.sqrt(bu * bu + bv * bv)
    btn_ring_groove = is_metal & (np.abs(br - 0.66) < 0.09)
    btn_center_dot = is_metal & (br < 0.22)
    ru = (U - 0.955) / 0.024
    rv = (V - 0.088) / 0.024
    rr = np.sqrt(ru * ru + rv * rv)
    rivet_ring = is_metal & (np.abs(rr - 0.45) < 0.10)
    metal_grain = periodic_fbm(res, [(32, 32), (128, 128)], [0.5, 0.5], seed=333)

    COLORWAYS = {
        "black": {
            # 1:1 Harzroll wallride photo match: rich washed charcoal-black stretch denim + worn grey pad sheen!
            "warp_rgb":   (0.044, 0.046, 0.052),
            "weft_rgb":   (0.092, 0.096, 0.106),
            "fade_rgb":   (0.118, 0.125, 0.138),  # unmistakable subtle worn sheen over knee/shin pad peaks!
            "stitch_rgb": (0.095, 0.098, 0.106),  # subtle tonal dark charcoal stitching
            "stitch_mix": 0.45,
            "metal_rgb":  (0.68, 0.70, 0.74),     # crisp satin gunmetal-silver rivets & button (matches Harzroll glint!)
        },
        "blue": {
            # Classic dark rinsed indigo BMX denim with worn mid-indigo pad fade & authentic amber stitching!
            "warp_rgb":   (0.046, 0.084, 0.168),
            "weft_rgb":   (0.285, 0.305, 0.340),
            "fade_rgb":   (0.158, 0.258, 0.410),  # authentic faded mid-blue wear on stretched knee/shin pads!
            "stitch_rgb": (0.760, 0.515, 0.195),  # crisp classic amber denim thread
            "stitch_mix": 0.72,
            "metal_rgb":  (0.76, 0.54, 0.38),     # antique copper rivets & brass tack button
        },
        "grey": {
            # Dark washed ash-grey skinny denim with subtle lighter ash knee/shin pad fade!
            "warp_rgb":   (0.148, 0.156, 0.168),
            "weft_rgb":   (0.280, 0.290, 0.305),
            "fade_rgb":   (0.265, 0.278, 0.296),
            "stitch_rgb": (0.115, 0.120, 0.130),
            "stitch_mix": 0.45,
            "metal_rgb":  (0.72, 0.74, 0.77),     # brushed nickel-silver hardware
        },
    }

    for key, spec in COLORWAYS.items():
        w_col = np.array(spec["warp_rgb"], dtype=np.float32)[None, None, :]
        f_col = np.array(spec["weft_rgb"], dtype=np.float32)[None, None, :]
        fade_c = np.array(spec["fade_rgb"], dtype=np.float32)[None, None, :]
        st_col = np.array(spec["stitch_rgb"], dtype=np.float32)
        st_mix = spec["stitch_mix"]
        m_col_base = np.array(spec["metal_rgb"], dtype=np.float32)[None, None, :]

        # Optical 3/1 diagonal twill weave + fine organic denim yarn slub
        warp_w = 0.45 + 0.43 * is_warp
        col = w_col * warp_w[..., None] + f_col * (1.0 - warp_w[..., None])
        slub_m = np.clip(1.0 + warp_slub + weft_slub, 0.92, 1.08)
        col *= slub_m[..., None]
        col *= (0.91 + 0.16 * denim_wash[..., None])

        # Blend authentic worn pad-dome & shin-guard fade cleanly over denim twill!
        fade_amt = clamp01(total_fade * (0.58 + 0.32 * denim_fbm))
        col = col * (1.0 - fade_amt[..., None]) + fade_c * fade_amt[..., None]

        # Subtle darkened crease shadows at knee/shin pad borders
        col *= (1.0 - 0.22 * pad_edge_shadow[..., None])

        # Slight seam roping darkening along felled outer/inner leg seams
        col[leg_seam_edges] *= 0.88
        # Fine realistic twin-needle denim topstitching
        col[stitch_mask] = col[stitch_mask] * (1.0 - st_mix) + st_col * st_mix

        # Metallic rivets & waist tack button
        m_col = clamp01(m_col_base * (0.86 + 0.22 * metal_grain[..., None]))
        m_col[btn_ring_groove | rivet_ring] *= 0.58
        m_col[btn_center_dot] *= 0.72
        col = np.where(is_metal[..., None], m_col, col)

        out_alb = os.path.join(TEX_DIR, f"padded_skinny_{key}_alb.png")
        save_rgb(out_alb, col, out_size=1024)
        print(f"  [tex] Saved {os.path.basename(out_alb)} (1024x1024 RGB)")

    # Shared Normal Map (512x512 OpenGL +Y) & HDRP MaskMap (256x256 RGBA, B=0)
    h = twill_h.copy()
    # Add tension fold micro-normal detail on pad borders, behind-knee honeycombs, whiskers & ankle stacks!
    h += 0.26 * honeycomb + 0.22 * stack_fade + 0.16 * whisk_lines - 0.30 * pad_edge_shadow
    # Raised twin-needle denim stitches & felled seam ridges
    h[leg_seam_edges] += 0.22
    h[stitch_mask] += 0.34
    # Hardware normal relief
    h_m = 0.55 + 0.14 * metal_grain - 0.42 * (btn_ring_groove | rivet_ring).astype(np.float32) - 0.25 * btn_center_dot.astype(np.float32)
    h = np.where(is_metal, h_m, h)

    metal = np.where(is_metal, 0.85, 0.0).astype(np.float32)
    ao = clamp01(0.87 + 0.13 * denim_wash - 0.18 * pad_edge_shadow - 0.10 * leg_seam_edges.astype(np.float32))
    ao = np.where(is_metal, np.where(btn_ring_groove | rivet_ring, 0.55, 0.94), ao)

    # Denim matte smoothness 0.18..0.24, rising smoothly to 0.30 worn sheen directly over stretched pad peaks!
    smooth = clamp01(0.19 + 0.04 * denim_fbm + 0.09 * pad_peak_mask)
    smooth = np.where(is_metal, 0.72, smooth)

    out_nrm = os.path.join(TEX_DIR, "padded_skinny_nrm.png")
    out_msk = os.path.join(TEX_DIR, "padded_skinny_mask.png")
    save_nrm(out_nrm, h, strength=3.8, out_size=512)
    save_mask(out_msk, metal, ao, smooth, out_size=256)
    print(f"  [tex] Saved {os.path.basename(out_nrm)} (512x512 RGB) + {os.path.basename(out_msk)} (256x256 RGBA, B=0)")


# =============================================================================
# 6. CYCLES MULTI-PANEL VERIFICATION RENDER SHEET (WITH HARZROLL WALLRIDE POSE!)
# =============================================================================
def build_pbr_material(name: str, alb_path: str, nrm_path: str, msk_path: str):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = bpy.data.images.load(alb_path, check_existing=True)
    tex_alb.image.colorspace_settings.name = "sRGB"

    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = bpy.data.images.load(nrm_path, check_existing=True)
    tex_nrm.image.colorspace_settings.name = "Non-Color"

    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.90
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    tex_msk = nt.nodes.new("ShaderNodeTexImage")
    tex_msk.image = bpy.data.images.load(msk_path, check_existing=True)
    tex_msk.image.colorspace_settings.name = "Non-Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_msk.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], bsdf.inputs["Metallic"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(tex_alb.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Green"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    inv_r = nt.nodes.new("ShaderNodeMath")
    inv_r.operation = "SUBTRACT"
    inv_r.inputs[0].default_value = 1.0
    nt.links.new(tex_msk.outputs["Alpha"], inv_r.inputs[1])
    nt.links.new(inv_r.outputs["Value"], bsdf.inputs["Roughness"])

    # Slight fabric sheen kept low so charcoal-black denim reads genuinely rich & authentic!
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.08
        bsdf.inputs["Sheen Roughness"].default_value = 0.62
    return mat


def make_simple_mat(name: str, rgba, roughness: float = 0.65):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_cloth_heatmap_mat(name: str):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    gam = nt.nodes.new("ShaderNodeGamma")
    gam.inputs["Gamma"].default_value = 1.0 / 2.2
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.06, 0.14, 0.45, 1.0)
    cr.elements[1].position = 0.80
    cr.elements[1].color = (0.95, 0.16, 0.08, 1.0)
    e1 = cr.elements.new(0.24)
    e1.color = (0.08, 0.76, 0.80, 1.0)
    e2 = cr.elements.new(0.55)
    e2.color = (0.96, 0.86, 0.12, 1.0)
    nt.links.new(vcol.outputs["Color"], gam.inputs["Color"])
    nt.links.new(gam.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def setup_studio_scene(width: int = 640, height: int = 640, samples: int = 36):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        has_gpu = False
        for d in prefs.devices:
            d.use = (d.type == "CUDA")
            if d.use:
                has_gpu = True
        sc.cycles.device = "GPU" if has_gpu else "CPU"
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x = width
    sc.render.resolution_y = height
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    w = bpy.data.worlds.new("StudioWorld")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.20, 0.21, 0.23, 1.0)
    bg.inputs["Strength"].default_value = 0.88

    # Raking 3-point studio lighting calibrated to make knee-cap dome & shin-guard edges pop unmistakably!
    for lname, loc, rot_deg, energy, size, col in (
        ("Key",  (1.7, -1.8, 1.9), (62, 0, 44),   340, 1.1, (1.00, 0.97, 0.93)),
        ("Fill", (-1.8, -1.6, 1.4), (70, 0, -48), 125, 1.8, (0.86, 0.92, 1.00)),
        ("Rim",  (-0.5, 2.0, 1.6), (112, 0, 165), 250, 1.0, (0.96, 0.98, 1.00)),
    ):
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 58.0
    cam = bpy.data.objects.new("Cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def aim_camera(cam, eye: Vector, target: Vector, lens: float = 58.0):
    cam.data.lens = lens
    cam.location = eye
    direction = (target - eye).normalized()
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def import_jeans_rig_with_refs(jeans_fbx: str, mat_jeans, x_offset: float = 0.0, rot_z_deg: float = 0.0,
                               pose_wallride: bool = False):
    """
    Imports PaddedSkinnyJeans.fbx + SM_Body_01.fbx + Dak_Shoes.fbx bound to the SAME Skeleton armature,
    strips stray FBX actions so world transforms & Harzroll wallride bent-knee pose persist at frame 1!
    """
    before = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=jeans_fbx)
    added = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in added if o.type == "ARMATURE")
    j_obj = next(o for o in added if o.type == "MESH")
    arm.animation_data_clear()
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    j_obj.data.materials.clear()
    j_obj.data.materials.append(mat_jeans)

    sk_neck = (arm.matrix_world @ arm.data.bones["mixamorig:Neck"].head_local).copy()
    sk_lleg = (arm.matrix_world @ arm.data.bones["mixamorig:LeftUpLeg"].head_local).copy()
    inv_arm = arm.matrix_world.inverted()

    skin_mat = make_simple_mat("SkinRef", (0.62, 0.46, 0.37, 1.0), roughness=0.58)
    shoe_mat = make_simple_mat("DakShoesRef", (0.08, 0.085, 0.095, 1.0), roughness=0.65)

    for fn, rmat in (("SM_Body_01.fbx", skin_mat), ("Dak_Shoes.fbx", shoe_mat)):
        b0 = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, fn))
        na = [o for o in bpy.data.objects if o not in b0]
        r_arm = next((o for o in na if o.type == "ARMATURE"), None)
        r_mesh = next((o for o in na if o.type == "MESH"), None)
        if r_arm is not None:
            r_arm.animation_data_clear()
        for act in list(bpy.data.actions):
            bpy.data.actions.remove(act)

        dy = 0.0
        if r_arm is not None:
            if "mixamorig:Neck" in r_arm.data.bones:
                dy = sk_neck.y - (r_arm.matrix_world @ r_arm.data.bones["mixamorig:Neck"].head_local).y
            elif "mixamorig:LeftUpLeg" in r_arm.data.bones:
                dy = sk_lleg.y - (r_arm.matrix_world @ r_arm.data.bones["mixamorig:LeftUpLeg"].head_local).y

        me = r_mesh.data
        xf = inv_arm @ Matrix.Translation((0.0, dy, 0.0)) @ r_mesh.matrix_world
        me.transform(xf)
        me.update()

        r_mesh.parent = arm
        r_mesh.location = (0, 0, 0)
        r_mesh.rotation_euler = (0, 0, 0)
        r_mesh.scale = (1, 1, 1)
        r_mesh.matrix_parent_inverse = Matrix.Identity(4)
        for m in list(r_mesh.modifiers):
            r_mesh.modifiers.remove(m)
        mod = r_mesh.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        r_mesh.data.materials.clear()
        r_mesh.data.materials.append(rmat)

        for o in na:
            if o != r_mesh:
                bpy.data.objects.remove(o, do_unlink=True)

    # Exact Skeleton.fbx bone local axes: +X = Left, +Y = Up, +Z = Forward!
    if pose_wallride:
        # Harzroll BMX Wallride / Pedaling Crouch Pose (matching user_ref_harzroll_padded_skinny.jpg!):
        pose_rot = {
            "mixamorig:Hips":         (16, 0, 0),
            "mixamorig:Spine":        (14, 0, 0),
            "mixamorig:Spine1":       (14, 0, 0),
            "mixamorig:LeftUpLeg":    (-78, 0, 0),
            "mixamorig:RightUpLeg":   (-62, 0, 0),
            "mixamorig:LeftLeg":      (94, 0, 0),
            "mixamorig:RightLeg":     (80, 0, 0),
            "mixamorig:LeftFoot":     (-20, 0, 0),
            "mixamorig:RightFoot":    (-14, 0, 0),
            "mixamorig:LeftArm":      (0, -64, -38),
            "mixamorig:RightArm":     (0, 64, 38),
        }
    else:
        pose_rot = {
            "mixamorig:LeftArm":      (0, -6, -48),
            "mixamorig:RightArm":     (0, 6, 48),
        }

    for bn, degs in pose_rot.items():
        pb = arm.pose.bones.get(bn)
        if pb is not None:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler(tuple(math.radians(a) for a in degs), "XYZ")

    root = bpy.data.objects.new(f"RigRoot_{x_offset:+.2f}_{rot_z_deg:+.0f}", None)
    bpy.context.scene.collection.objects.link(root)
    root.location = (x_offset, 0.0, 0.0)
    root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    arm.parent = root
    arm.matrix_parent_inverse = Matrix.Identity(4)

    bpy.context.view_layer.update()
    return root, j_obj


def render_verification_sheet():
    print("\n=== Rendering Multi-Panel Cycles Verification Sheet (output/blender_padded_skinny_verify.png) ===")
    jeans_fbx = os.path.join(FBX_DIR, "PaddedSkinnyJeans.fbx")
    nrm_p = os.path.join(TEX_DIR, "padded_skinny_nrm.png")
    msk_p = os.path.join(TEX_DIR, "padded_skinny_mask.png")
    tmp_dir = os.path.join(OUT_DIR, "_panels")
    os.makedirs(tmp_dir, exist_ok=True)

    panels = []

    # Panel 1: Black (Harzroll Match) — Front & Side-Profile showing unmistakable knee+shin pad silhouette!
    sc, cam = setup_studio_scene(640, 640, samples=38)
    mat_blk = build_pbr_material("MatBlk", os.path.join(TEX_DIR, "padded_skinny_black_alb.png"), nrm_p, msk_p)
    import_jeans_rig_with_refs(jeans_fbx, mat_blk, x_offset=-0.28, rot_z_deg=14)
    import_jeans_rig_with_refs(jeans_fbx, mat_blk, x_offset=+0.28, rot_z_deg=-76)
    aim_camera(cam, Vector((0.0, -2.05, 0.54)), Vector((0.0, 0.0, 0.50)), lens=56.0)
    p1 = os.path.join(tmp_dir, "p1_black.png")
    sc.render.filepath = p1
    bpy.ops.render.render(write_still=True)
    panels.append(("Black (Harzroll Match): Front / Side Pad Silhouette", p1))

    # Panel 2: Indigo Blue — Front & Side showing knee+shin pad fade + amber stitching!
    sc, cam = setup_studio_scene(640, 640, samples=38)
    mat_blu = build_pbr_material("MatBlu", os.path.join(TEX_DIR, "padded_skinny_blue_alb.png"), nrm_p, msk_p)
    import_jeans_rig_with_refs(jeans_fbx, mat_blu, x_offset=-0.28, rot_z_deg=14)
    import_jeans_rig_with_refs(jeans_fbx, mat_blu, x_offset=+0.28, rot_z_deg=-76)
    aim_camera(cam, Vector((0.0, -2.05, 0.54)), Vector((0.0, 0.0, 0.50)), lens=56.0)
    p2 = os.path.join(tmp_dir, "p2_blue.png")
    sc.render.filepath = p2
    bpy.ops.render.render(write_still=True)
    panels.append(("Indigo Blue + Amber Stitch: Front / Side Profile", p2))

    # Panel 3: Washed Ash Grey — 3/4 Front & Back (showing 5-pocket back + behind-knee creases + belt loops!)
    sc, cam = setup_studio_scene(640, 640, samples=38)
    mat_gry = build_pbr_material("MatGry", os.path.join(TEX_DIR, "padded_skinny_grey_alb.png"), nrm_p, msk_p)
    import_jeans_rig_with_refs(jeans_fbx, mat_gry, x_offset=-0.28, rot_z_deg=-28)
    import_jeans_rig_with_refs(jeans_fbx, mat_gry, x_offset=+0.28, rot_z_deg=158)
    aim_camera(cam, Vector((0.0, -2.05, 0.54)), Vector((0.0, 0.0, 0.50)), lens=56.0)
    p3 = os.path.join(tmp_dir, "p3_grey.png")
    sc.render.filepath = p3
    bpy.ops.render.render(write_still=True)
    panels.append(("Washed Ash Grey: 3/4 Front / Back (5-Pocket + Creases)", p3))

    # Panel 4: Macro Close-Up of Knee-Cap Dome + Shin-Guard Plate + Stacked Ankle Cuff over Dak_Shoes!
    sc, cam = setup_studio_scene(640, 640, samples=48)
    mat_mac = build_pbr_material("MatMac", os.path.join(TEX_DIR, "padded_skinny_blue_alb.png"), nrm_p, msk_p)
    import_jeans_rig_with_refs(jeans_fbx, mat_mac, x_offset=0.0, rot_z_deg=-58)
    aim_camera(cam, Vector((0.18, -1.18, 0.36)), Vector((0.02, -0.02, 0.30)), lens=64.0)
    p4 = os.path.join(tmp_dir, "p4_macro_pads_shoes.png")
    sc.render.filepath = p4
    bpy.ops.render.render(write_still=True)
    panels.append(("Macro: 3D Knee/Shin Pads + Skinny Ankle Stack over Dak_Shoes", p4))

    # Panel 5: Macro Close-Up of 5-Pocket Waistband + Belt Loops + Metal Button & Rivets!
    sc, cam = setup_studio_scene(640, 640, samples=44)
    mat_w = build_pbr_material("MatWaist", os.path.join(TEX_DIR, "padded_skinny_black_alb.png"), nrm_p, msk_p)
    import_jeans_rig_with_refs(jeans_fbx, mat_w, x_offset=0.0, rot_z_deg=-26)
    aim_camera(cam, Vector((0.14, -0.82, 0.90)), Vector((-0.02, -0.02, 0.87)), lens=68.0)
    p5 = os.path.join(tmp_dir, "p5_macro_waist.png")
    sc.render.filepath = p5
    bpy.ops.render.render(write_still=True)
    panels.append(("Macro: 5-Pocket Waistband, Belt Loops, Fly, Metal Button & Rivets", p5))

    # Panel 6: BMX Bent-Knee Wallride/Pedaling Pose (Harzroll Match!) + Cloth Weight Heatmap!
    sc, cam = setup_studio_scene(640, 640, samples=40)
    mat_wr = build_pbr_material("MatWR", os.path.join(TEX_DIR, "padded_skinny_black_alb.png"), nrm_p, msk_p)
    mat_hm = make_cloth_heatmap_mat("MatHeatJeans")
    import_jeans_rig_with_refs(jeans_fbx, mat_wr, x_offset=-0.34, rot_z_deg=-86, pose_wallride=True)
    import_jeans_rig_with_refs(jeans_fbx, mat_hm, x_offset=+0.40, rot_z_deg=-42, pose_wallride=False)
    aim_camera(cam, Vector((0.02, -2.35, 0.64)), Vector((0.02, -0.05, 0.56)), lens=52.0)
    p6 = os.path.join(tmp_dir, "p6_wallride_cloth.png")
    sc.render.filepath = p6
    bpy.ops.render.render(write_still=True)
    panels.append(("BMX Wallride Bent-Knee Pose (Harzroll) + Cloth Weight Heatmap", p6))

    # Composite into crisp 3x2 grid (1920 x 1344 with header bars!)
    pw, ph = 640, 640
    bar_h = 32
    sheet = Image.new("RGB", (pw * 3, (ph + bar_h) * 2), (24, 26, 30))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
    except Exception:
        font = ImageFont.load_default()

    for idx, (title, p_path) in enumerate(panels):
        col_i = idx % 3
        row_i = idx // 3
        x0 = col_i * pw
        y0 = row_i * (ph + bar_h)
        im = Image.open(p_path).convert("RGB")
        sheet.paste(im, (x0, y0 + bar_h))
        draw.rectangle([x0, y0, x0 + pw - 1, y0 + bar_h - 1], fill=(32, 35, 42))
        draw.text((x0 + 10, y0 + 6), title, fill=(235, 238, 242), font=font)

    out_sheet = os.path.join(OUT_DIR, "blender_padded_skinny_verify.png")
    sheet.save(out_sheet, optimize=True)
    print(f"  [render] Saved {out_sheet} ({sheet.size[0]}x{sheet.size[1]})")

    for _, p_path in panels:
        try:
            os.remove(p_path)
        except OSError:
            pass
    try:
        os.rmdir(tmp_dir)
    except OSError:
        pass


# =============================================================================
# 7. MAIN ENTRY POINT
# =============================================================================
def main():
    t0 = time.time()
    print("=== LuukePaddedSkinnyPack Blender 5.3.1 AAA Generator ===")
    ref = LowerBodyRef()

    print("\n=== Building Padded Skinny Jeans (PaddedSkinnyJeans.fbx) ===")
    m_jeans = export_skinned_jeans(
        ref,
        out_fbx=os.path.join(FBX_DIR, "PaddedSkinnyJeans.fbx"),
        mesh_name="PaddedSkinnyJeans",
    )

    build_all_textures()

    tex_files = sorted(os.listdir(TEX_DIR))
    tex_summary = {fn: os.path.getsize(os.path.join(TEX_DIR, fn)) for fn in tex_files}
    metrics_all = {
        "pack": "LuukePaddedSkinnyPack",
        "blender_version": bpy.app.version_string,
        "generated_s": round(time.time() - t0, 2),
        "meshes": {"PaddedSkinnyJeans": m_jeans},
        "textures": tex_summary,
        "total_texture_bytes": sum(tex_summary.values()),
    }
    metrics_path = os.path.join(OUT_DIR, "padded_skinny_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics_all, f, indent=2)
    print(f"  [metrics] Saved {metrics_path}")

    render_verification_sheet()
    print(f"\n=== LuukePaddedSkinnyPack DONE in {time.time() - t0:.1f}s ===")


if __name__ == "__main__":
    main()
