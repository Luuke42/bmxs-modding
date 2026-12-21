#!/usr/bin/env python3
"""
AAA / Film-Reference Blender 5.3.1 Generator for 'LuukeZipHoodiePack' BMX Streets Pack (6 Items).
2 Sculpted Oversized 3D Zip-Up Hoodie Cuts x 3 Colorways (Black, Heather Grey, Forest Green):
  Closed Zip-Up Hoodie (fbx/ZipHoodieClosed.fbx):
    - Human_Shirt_Luuke_ZipHoodie_Black
    - Human_Shirt_Luuke_ZipHoodie_Grey
    - Human_Shirt_Luuke_ZipHoodie_Green
  Open Zip-Up Hoodie over Fitted Crew-Neck Undershirt (fbx/ZipHoodieOpen.fbx, single merged 1-material mesh):
    - Human_Shirt_Luuke_ZipHoodieOpen_Black (over crisp off-white tee)
    - Human_Shirt_Luuke_ZipHoodieOpen_Grey  (over dark charcoal tee)
    - Human_Shirt_Luuke_ZipHoodieOpen_Green (over dark charcoal tee)

Features:
  - Oversized BMX/streetwear hoodie silhouette: dropped relaxed shoulders, roomy boxy torso with
    drape folds & blouson above 2x2 ribbed bottom hem, fuller sleeves with wrist stacking above ribbed cuffs
  - Full sculpted thick double-layered 3D Hood resting behind neck/collar with rolled drawstring channel & lining
  - True 3D Metal Zipper: raised twill tape + individual alternating 3D beveled metal teeth +
    3D slider body/bridge/hinged pull tab + retainer box/pin (slightly unzipped ~4cm on Closed;
    exposed metal teeth tracks on BOTH parted front edges on Open!)
  - Split Front Kangaroo Pockets with raised slanted pocket openings, ribbed lip welt & soft fullness
  - Two 3D Braided Cotton Drawstrings ('Baendel') emerging from 24-seg 3D metal grommet eyelets with
    24-seg beveled metallic aglet tips
  - Baked linear Vertex Color ('Col') for native UnityEngine.Cloth:
    R = flutter (0..1), G = motion weight (0..1), B = layer flag (1.0 hoodie/strings, 0.0 undershirt)
  - Strictly read-only MashBox SDK Skeleton.fbx / SM_Body_01.fbx / Matt_Bust.fbx / Human_Pants_Punch_WC.fbx
  - ZERO Unity calls, ZERO writes inside MashBoxMapsProject.

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python mods/luuke-zip-hoodie/generate_zip_hoodie_pack.py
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
    # OpenGL +Y tangent-space normal map (image row 0 = top = +V, row increases downward = -V)
    # dh/du = (h[x+1] - h[x-1]) * 0.5
    # dh/dv = (h[y-1] - h[y+1]) * 0.5  => np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)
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
    # HDRP MaskMap RGBA: R=Metallic, G=AO, B=0, A=Smoothness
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
# 2. SDK CHARACTER ENVELOPE, BVH COLLISION & SKINNING REFERENCE (READ-ONLY)
# =============================================================================
class CharacterRef:
    """
    Loads Skeleton.fbx, SM_Body_01.fbx, Matt_Bust.fbx, and Human_Pants_Punch_WC.fbx
    strictly READ-ONLY, aligned in exact Skeleton.fbx T-pose bone-relative space
    (meters, Blender Z-up, -Y = Front, +X = Wearer's Left).
    """

    def __init__(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Skeleton.fbx"))
        sk_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
        self.bones = {}
        for b in sk_arm.data.bones:
            self.bones[b.name] = (sk_arm.matrix_world @ b.head_local).copy()
        self.sk_hips = self.bones["mixamorig:Hips"].copy()

        self.body_verts, self.body_tris, self.body_bvh, self.body_weights, self.body_kd = self._load_ref_mesh(
            "SM_Body_01.fbx", capture_weights=True
        )
        self.bust_verts, self.bust_tris, self.bust_bvh, _, _ = self._load_ref_mesh(
            "Matt_Bust.fbx", capture_weights=False
        )
        self.pants_verts, self.pants_tris, self.pants_bvh, _, _ = self._load_ref_mesh(
            "Human_Pants_Punch_WC.fbx", capture_weights=False
        )

        self._build_torso_profile()
        self._build_arm_profile()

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

    def _build_torso_profile(self):
        self.nz = 76
        self.nt = 96
        self.z_min = 0.74
        self.z_max = 1.48
        zs = np.linspace(self.z_min, self.z_max, self.nz)
        thetas = np.linspace(-math.pi, math.pi, self.nt, endpoint=False)

        b_arr = np.array([[v.x, v.y, v.z] for v in self.body_verts], dtype=np.float32)
        p_arr = np.array([[v.x, v.y, v.z] for v in self.pants_verts], dtype=np.float32)
        u_arr = np.array([[v.x, v.y, v.z] for v in self.bust_verts], dtype=np.float32)

        bm = (b_arr[:, 2] >= 0.72) & (b_arr[:, 2] <= 1.47) & (np.abs(b_arr[:, 0]) < 0.215)
        pm = (p_arr[:, 2] >= 0.72) & (p_arr[:, 2] <= 1.02) & (np.abs(p_arr[:, 0]) < 0.220)
        um = (u_arr[:, 2] >= 1.40) & (u_arr[:, 2] <= 1.50) & (np.abs(u_arr[:, 0]) < 0.165)

        pts_body = b_arr[bm]
        pts_all = np.concatenate([pts_body, p_arr[pm], u_arr[um]], axis=0)

        self.torso_cy = 0.002

        R_body = np.zeros((self.nz, self.nt), dtype=np.float32)
        R_full = np.zeros((self.nz, self.nt), dtype=np.float32)

        for iz, zc in enumerate(zs):
            for arr, grid in ((pts_body, R_body), (pts_all, R_full)):
                sub = arr[np.abs(arr[:, 2] - zc) < 0.022]
                if len(sub) < 8:
                    sub = arr[np.abs(arr[:, 2] - zc) < 0.045]
                if len(sub) == 0:
                    continue
                ang = np.arctan2(sub[:, 0], -(sub[:, 1] - self.torso_cy))
                rad = np.sqrt(sub[:, 0] ** 2 + (sub[:, 1] - self.torso_cy) ** 2)
                for it, th in enumerate(thetas):
                    d = np.abs(np.arctan2(np.sin(ang - th), np.cos(ang - th)))
                    near = d < 0.16
                    if np.any(near):
                        grid[iz, it] = float(np.percentile(rad[near], 96))
                    else:
                        near2 = d < 0.35
                        grid[iz, it] = float(np.max(rad[near2])) if np.any(near2) else 0.10

        for grid in (R_body, R_full):
            for iz in range(1, self.nz):
                if grid[iz].max() < 0.03:
                    grid[iz] = grid[iz - 1]
            sym = np.zeros_like(grid)
            for it, th in enumerate(thetas):
                it_m = int(round(((-th + math.pi) / (2.0 * math.pi)) * self.nt)) % self.nt
                sym[:, it] = np.maximum(grid[:, it], grid[:, it_m])
            grid[:] = sym

        def smooth_envelope(grid, iters_t=4, iters_z=3):
            g = grid.copy()
            g_max = np.maximum(g, np.maximum(np.roll(g, -1, axis=1), np.roll(g, 1, axis=1)))
            g_max[1:-1] = np.maximum(g_max[1:-1], np.maximum(g[:-2], g[2:]))
            g = 0.55 * g + 0.45 * g_max
            for _ in range(iters_t):
                g = 0.25 * np.roll(g, -1, axis=1) + 0.50 * g + 0.25 * np.roll(g, 1, axis=1)
            for _ in range(iters_z):
                gn = g.copy()
                gn[1:-1] = 0.25 * g[:-2] + 0.50 * g[1:-1] + 0.25 * g[2:]
                g = gn
            return np.maximum(g, grid)

        self.R_body_tight = smooth_envelope(R_body, iters_t=3, iters_z=2)
        self.R_full_tight = smooth_envelope(R_full, iters_t=3, iters_z=2)

        # Oversized boxy hoodie drape envelope: straight boxy drop from chest/shoulders down over hips!
        R_drape = self.R_full_tight.copy()
        iz_hip = int(round((0.86 - self.z_min) / (self.z_max - self.z_min) * (self.nz - 1)))
        iz_chest = int(round((1.30 - self.z_min) / (self.z_max - self.z_min) * (self.nz - 1)))
        for it in range(self.nt):
            r_hip = R_drape[iz_hip, it]
            r_ch = R_drape[iz_chest, it]
            r_box = max(r_hip, r_ch)
            for iz in range(iz_hip, iz_chest + 1):
                t = (iz - iz_hip) / max(1, iz_chest - iz_hip)
                chord = lerp(r_hip, r_ch, t)
                # Slightly boxy streetwear hang (82% straight chord + subtle chest fullness)
                target = lerp(chord, r_box, 0.35 * math.sin(t * math.pi))
                R_drape[iz, it] = max(R_drape[iz, it], lerp(R_drape[iz, it], target, 0.85))
            for iz in range(0, iz_hip):
                R_drape[iz, it] = max(R_drape[iz, it], r_hip * 1.005)
        self.R_drape = smooth_envelope(R_drape, iters_t=6, iters_z=5)

    def _build_arm_profile(self):
        b_arr = np.array([[v.x, v.y, v.z] for v in self.body_verts], dtype=np.float32)
        self.arm_xs = np.linspace(0.18, 0.72, 28)
        self.arm_cy = np.zeros(len(self.arm_xs), dtype=np.float32)
        self.arm_cz = np.zeros(len(self.arm_xs), dtype=np.float32)
        self.arm_ry = np.zeros(len(self.arm_xs), dtype=np.float32)
        self.arm_rz = np.zeros(len(self.arm_xs), dtype=np.float32)
        for i, xc in enumerate(self.arm_xs):
            m = (np.abs(np.abs(b_arr[:, 0]) - xc) < 0.018) & (b_arr[:, 2] > 1.24)
            sub = b_arr[m]
            if len(sub) >= 6:
                y0, y1 = float(np.percentile(sub[:, 1], 2)), float(np.percentile(sub[:, 1], 98))
                z0, z1 = float(np.percentile(sub[:, 2], 2)), float(np.percentile(sub[:, 2], 98))
                self.arm_cy[i] = 0.5 * (y0 + y1)
                self.arm_cz[i] = 0.5 * (z0 + z1)
                self.arm_ry[i] = 0.5 * (y1 - y0)
                self.arm_rz[i] = 0.5 * (z1 - z0)
            elif i > 0:
                self.arm_cy[i] = self.arm_cy[i - 1]
                self.arm_cz[i] = self.arm_cz[i - 1]
                self.arm_ry[i] = self.arm_ry[i - 1]
                self.arm_rz[i] = self.arm_rz[i - 1]
        for arr in (self.arm_cy, self.arm_cz, self.arm_ry, self.arm_rz):
            for _ in range(3):
                arr[1:-1] = 0.25 * arr[:-2] + 0.50 * arr[1:-1] + 0.25 * arr[2:]

    def sample_torso_r(self, z: float, theta: float, mode: str = "drape") -> float:
        grid = self.R_drape if mode == "drape" else (self.R_full_tight if mode == "full" else self.R_body_tight)
        fz = clamp((z - self.z_min) / (self.z_max - self.z_min) * (self.nz - 1), 0.0, self.nz - 1.0001)
        iz0 = int(math.floor(fz))
        iz1 = min(self.nz - 1, iz0 + 1)
        tz = fz - iz0

        th = math.atan2(math.sin(theta), math.cos(theta))
        ft = ((th + math.pi) / (2.0 * math.pi)) * self.nt
        it0 = int(math.floor(ft)) % self.nt
        it1 = (it0 + 1) % self.nt
        tt = ft - math.floor(ft)

        v00 = grid[iz0, it0]
        v10 = grid[iz0, it1]
        v01 = grid[iz1, it0]
        v11 = grid[iz1, it1]
        return float(lerp(lerp(v00, v10, tt), lerp(v01, v11, tt), tz))

    def sample_arm(self, ax: float):
        fx = clamp((ax - self.arm_xs[0]) / (self.arm_xs[-1] - self.arm_xs[0]) * (len(self.arm_xs) - 1), 0.0, len(self.arm_xs) - 1.0001)
        i0 = int(math.floor(fx))
        i1 = min(len(self.arm_xs) - 1, i0 + 1)
        t = fx - i0
        return (
            float(lerp(self.arm_cy[i0], self.arm_cy[i1], t)),
            float(lerp(self.arm_cz[i0], self.arm_cz[i1], t)),
            float(lerp(self.arm_ry[i0], self.arm_ry[i1], t)),
            float(lerp(self.arm_rz[i0], self.arm_rz[i1], t)),
        )

    def push_outside_refs(self, pt: Vector, min_body: float = 0.012, min_pants: float = 0.010, min_bust: float = 0.010) -> Vector:
        p = pt.copy()
        for bvh, min_d, z_lo, z_hi in (
            (self.body_bvh, min_body, 0.70, 1.48),
            (self.pants_bvh, min_pants, 0.70, 1.01),
            (self.bust_bvh, min_bust, 1.38, 1.62),
        ):
            if p.z < z_lo or p.z > z_hi or min_d <= 0.0:
                continue
            loc, nrm, _, _ = bvh.find_nearest(p)
            if loc is None:
                continue
            if abs(p.x) > 0.21 and p.z > 1.24:
                cy, cz, _, _ = self.sample_arm(abs(p.x))
                out_dir = Vector((0.0, p.y - cy, p.z - cz))
            elif p.z > 1.36:
                # Upper shoulder/trapezius/collarbone normal points UPWARD & OUTWARD — never flip +Z normals downward!
                out_dir = Vector((p.x, p.y - self.torso_cy, (p.z - 1.32) * 2.5))
            else:
                out_dir = Vector((p.x, p.y - self.torso_cy, 0.0))
            if out_dir.length > 1e-4:
                out_dir.normalize()
                if nrm.dot(out_dir) < 0.0 and not (p.z > 1.38 and nrm.z > 0.35):
                    nrm = -nrm
            signed = (p - loc).dot(nrm)
            if signed < min_d:
                p = p + nrm * (min_d - signed)
        return p

    def enforce_shoulder_clearance(self, pt: Vector, min_z_clear: float = 0.022) -> Vector:
        """Guarantees top-shoulder/trapezius vertices strictly clear SM_Body_01 & Matt_Bust vertically in Z."""
        p = pt.copy()
        if p.z < 1.38 or abs(p.x) < 0.068 or abs(p.x) > 0.24:
            return p
        origin = Vector((p.x, p.y, 1.56))
        down = Vector((0.0, 0.0, -1.0))
        for bvh, clr in ((self.body_bvh, min_z_clear), (self.bust_bvh, min_z_clear - 0.003)):
            hit, nrm, _, _ = bvh.ray_cast(origin, down, 0.22)
            if hit is not None and nrm.z > 0.25 and hit.z > 1.37:
                if p.z < hit.z + clr:
                    p.z = hit.z + clr
        return p


# =============================================================================
# 3. PARAMETRIC OVERSIZED ZIP-UP HOODIE BUILDER (CLOSED & OPEN)
# =============================================================================
# Dedicated Non-Overlapping Tailor UV Atlas [0..1, 0..1]:
#   Torso Front (L+R):           U=[0.015..0.445], V=[0.505..0.985]  (center U=0.230)
#   Torso Back:                  U=[0.465..0.895], V=[0.505..0.985]  (center U=0.680)
#   Metal Hardware Strip:        U=[0.910..0.988], V=[0.505..0.985]
#       Zipper Teeth:            V=[0.510..0.710]
#       Slider / Pull / Box:     V=[0.720..0.835]
#       Grommet Eyelets:         V=[0.845..0.915]
#       Aglet Tips:              V=[0.925..0.982]
#   Left Sleeve:                 U=[0.015..0.245], V=[0.220..0.488]
#   Right Sleeve:                U=[0.260..0.490], V=[0.220..0.488]
#   Hood Outer Shell:            U=[0.505..0.755], V=[0.220..0.382]
#   Hood Inner Lining:           U=[0.505..0.755], V=[0.392..0.488]
#   Undershirt Tee (Open cut):   U=[0.770..0.988], V=[0.015..0.488]
#   2x2 Rib Knit (Hem+Cuffs+Lip):U=[0.015..0.350], V=[0.015..0.202]
#   Split Kangaroo Pockets:      U=[0.365..0.555], V=[0.015..0.202]
#   Zipper Twill Tape:           U=[0.570..0.648], V=[0.015..0.202]
#   Braided Drawstring Cords:    U=[0.660..0.755], V=[0.015..0.202]

HEM_Z_BASE = 0.806       # Sits cleanly below waist/hips, zero pants clipping!
RIB_TOP_Z = 0.870        # 6.4 cm 2x2 ribbed bottom waistband hem
ZIP_UNZIP_Z = 1.368      # Closed hoodie unzipped ~4 cm at throat showing clean neckline!


def hoodie_hem_z(theta: float) -> float:
    """Oversized hoodie ribbed bottom hem: straight streetwear line with gentle 6mm back drop."""
    c = math.cos(theta)  # +1 front, -1 back
    return HEM_Z_BASE - 0.006 * max(0.0, -c)


def hoodie_neck_z(theta: float, is_open: bool) -> float:
    """Hoodie neckline seam where hood collar welds cleanly around throat, collarbone, and nape."""
    c = math.cos(theta)
    front_dip = max(0.0, c) ** 1.45
    dip = 0.068 if is_open else 0.058
    return 1.462 - dip * front_dip


def open_hoodie_theta(z: float) -> float:
    """Half-opening angle (rad) for wide-open zip hoodie front edges."""
    t_dn = sstep(1.42, 0.81, z)
    return lerp(0.42, 0.56, t_dn ** 0.85)


def closed_throat_v_theta(z: float) -> float:
    """Subtle ~4cm V-opening right above the slightly unzipped slider on Closed hoodie."""
    if z <= ZIP_UNZIP_Z:
        return 0.0
    t = sstep(ZIP_UNZIP_Z, 1.406, z)
    return 0.16 * (t ** 1.15)


def hoodie_torso_point(ref: CharacterRef, z: float, theta: float, is_open: bool,
                       radial_extra: float = 0.0, apply_rib_taper: bool = True) -> Vector:
    """
    Evaluates the sculpted slightly oversized BMX streetwear hoodie outer fleece surface.
    Features boxy dropped-shoulder torso, natural fleece drape folds, subtle blouson fullness
    above the 2x2 ribbed hem, and stepped rib hem transition with zero pants/body clipping.
    """
    r_base = ref.sample_torso_r(z, theta, mode="drape")

    # Oversized heavyweight streetwear hoodie ease (roomier than flannel!)
    base_ease = 0.036 if is_open else 0.032
    # Extra boxy lower-torso/blouson fullness right above the ribbed hem (Z = 0.87..1.10)
    blouson = 0.013 * math.sin(sstep(0.865, 1.14, z) * math.pi)
    # Generous upper shoulder/trapezius roominess so lowered arms & BMX riding pose NEVER clip!
    shoulder_ease = 0.024 * sstep(1.24, 1.43, z)

    # Ribbed bottom waistband hem (Z <= RIB_TOP_Z = 0.870): steps gently inward ~11mm for authentic
    # elasticated hoodie rib silhouette, while staying >= 16mm clear of pants waistband!
    rib_in = 0.0
    if apply_rib_taper and z < RIB_TOP_Z + 0.012:
        t_rib = sstep(RIB_TOP_Z + 0.010, RIB_TOP_Z - 0.008, z)
        groove = -0.0028 * math.exp(-(((z - RIB_TOP_Z) / 0.005) ** 2))
        t_bot = sstep(RIB_TOP_Z, HEM_Z_BASE, z)
        rib_in = -(0.0085 + 0.0045 * t_bot) * t_rib + groove

    # Smooth transition into cozy hoodie neck opening near actual neck (Z > 1.410)
    neck_t = sstep(1.410, 1.462, z)
    neck_r = lerp(0.088, 0.095, 0.5 * (1.0 - math.cos(theta)))
    if is_open:
        neck_r += 0.006

    r = r_base + base_ease + blouson + shoulder_ease + rib_in + radial_extra

    # Sculpted heavy-fleece soft drape folds in mid/lower torso (damped inside rib band)
    fold_env = sstep(1.26, 0.90, z) * sstep(0.858, 0.885, z)
    fold = (
        0.0036 * math.sin(theta * 5.0 + 0.35)
        + 0.0022 * math.cos(theta * 8.0 - 0.65)
        + 0.0014 * math.sin(z * 38.0 + theta * 2.0) * sstep(1.06, 0.88, z)
    ) * fold_env
    r += fold

    # Subtle zipper placket welt ridge along front edge
    if not is_open:
        a_th = abs(theta)
        welt = 0.0024 * math.exp(-(((a_th - 0.09) / 0.055) ** 2)) * sstep(0.85, 0.90, z)
        r += welt
    else:
        th_o = open_hoodie_theta(z)
        d_edge = abs(theta) - th_o
        if d_edge >= 0.0:
            flare = 0.011 * sstep(1.35, 0.83, z) * math.exp(-((d_edge / 0.42) ** 2))
            r += flare

    # Converge cleanly to true hoodie neck collar radius at neckline (upper shoulder dome bridged post-armhole!)
    r = lerp(r, neck_r + radial_extra * 0.5, neck_t ** 1.35)

    x = r * math.sin(theta)
    y = ref.torso_cy - r * math.cos(theta)
    pt = Vector((x, y, z))

    min_b = 0.022 if is_open else 0.018
    min_p = 0.015 if is_open else 0.013
    pt = ref.push_outside_refs(pt, min_body=min_b, min_pants=min_p, min_bust=0.012)
    return pt


def uv_for_hoodie_torso(theta: float, z: float, is_front: bool, is_rib: bool = False) -> tuple:
    """Maps torso (theta, z) onto Front/Back fleece island OR 2x2 Rib Knit island."""
    if is_rib:
        # Map around waist circumference cleanly onto 2x2 Rib Knit strip U=[0.018..0.348], V=[0.018..0.095]
        u_frac = ((theta + math.pi) / (2.0 * math.pi)) % 1.0
        u = lerp(0.018, 0.348, u_frac)
        v = lerp(0.018, 0.095, clamp((z - HEM_Z_BASE) / (RIB_TOP_Z - HEM_Z_BASE), 0.0, 1.0))
        return (u, v)

    UV_PER_M = 0.64
    if is_front:
        arc_m = theta * 0.185
        u = clamp(0.230 + arc_m * UV_PER_M, 0.016, 0.444)
    else:
        d_back = math.atan2(math.sin(theta - math.pi), math.cos(theta - math.pi))
        arc_m = -d_back * 0.185
        u = clamp(0.680 + arc_m * UV_PER_M, 0.466, 0.894)
    v = clamp(0.512 + (z - 0.800) * UV_PER_M, 0.506, 0.984)
    return (u, v)


def add_beveled_box(bm, uv_layer, col_layer, center: Vector, ax_x: Vector, ax_y: Vector, ax_z: Vector,
                    hx: float, hy: float, hz: float, uv_rect: tuple, col_rgba: tuple, bevel_top: float = 0.82):
    """Adds a clean 8-vertex beveled 3D metallic block (tapered crown) with outward normals."""
    u0, u1, v0, v1 = uv_rect
    # Bottom 4 corners (at -hz) and tapered top 4 corners (at +hz)
    b_pts = [
        center - ax_x * hx - ax_y * hy - ax_z * hz,
        center + ax_x * hx - ax_y * hy - ax_z * hz,
        center + ax_x * hx + ax_y * hy - ax_z * hz,
        center - ax_x * hx + ax_y * hy - ax_z * hz,
    ]
    tx, ty = hx * bevel_top, hy * bevel_top
    t_pts = [
        center - ax_x * tx - ax_y * ty + ax_z * hz,
        center + ax_x * tx - ax_y * ty + ax_z * hz,
        center + ax_x * tx + ax_y * ty + ax_z * hz,
        center - ax_x * tx + ax_y * ty + ax_z * hz,
    ]
    bv = [bm.verts.new(p) for p in b_pts]
    tv = [bm.verts.new(p) for p in t_pts]

    quads = [
        (tv[0], tv[1], tv[2], tv[3]),  # top (+z)
        (bv[3], bv[2], bv[1], bv[0]),  # bottom (-z)
        (bv[0], bv[1], tv[1], tv[0]),  # -y side
        (bv[1], bv[2], tv[2], tv[1]),  # +x side
        (bv[2], bv[3], tv[3], tv[2]),  # +y side
        (bv[3], bv[0], tv[0], tv[3]),  # -x side
    ]
    uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    for q in quads:
        f = bm.faces.new(q)
        f.smooth = True
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv
            loop[col_layer] = col_rgba


def add_metal_grommet(bm, uv_layer, col_layer, center: Vector, normal: Vector, tangent_u: Vector,
                      r_outer: float = 0.0068, r_inner: float = 0.0033, height: float = 0.0026,
                      segs: int = 24, col_rgba: tuple = (0.0, 0.0, 1.0, 1.0)):
    """Adds a 24-segment sculpted 3D chamfered metallic grommet eyelet with recessed hole."""
    n = normal.normalized()
    tu = (tangent_u - n * tangent_u.dot(n)).normalized()
    tv = n.cross(tu).normalized()

    # Cross-section profile of eyelet flange (6 profile stations around torus lip)
    prof = [
        (r_outer * 1.02, -0.0006),
        (r_outer * 1.00, height * 0.45),
        (lerp(r_inner, r_outer, 0.65), height * 1.00),
        (lerp(r_inner, r_outer, 0.25), height * 0.92),
        (r_inner * 1.00, height * 0.25),
        (r_inner * 0.96, -0.0018),
    ]
    rings = []
    for rad, h in prof:
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            p = center + (tu * math.cos(ang) + tv * math.sin(ang)) * rad + n * h
            ring.append(bm.verts.new(p))
        rings.append(ring)

    # Dark inner hole backing cap so grommet never looks transparent into body
    v_hole = bm.verts.new(center - n * 0.0020)

    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        v_uv0 = lerp(0.848, 0.912, ri / (len(rings) - 1))
        v_uv1 = lerp(0.848, 0.912, (ri + 1) / (len(rings) - 1))
        for s in range(segs):
            s1 = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
            f.smooth = True
            u0 = lerp(0.914, 0.985, s / segs)
            u1 = lerp(0.914, 0.985, (s + 1) / segs)
            for loop, uv in zip(f.loops, ((u0, v_uv0), (u1, v_uv0), (u1, v_uv1), (u0, v_uv1))):
                loop[uv_layer].uv = uv
                loop[col_layer] = col_rgba

    r_in = rings[-1]
    for s in range(segs):
        s1 = (s + 1) % segs
        f = bm.faces.new((r_in[s], r_in[s1], v_hole))
        f.smooth = False
        for loop in f.loops:
            loop[uv_layer].uv = (0.950, 0.910)
            loop[col_layer] = col_rgba


def add_braided_drawstring(bm, uv_layer, col_layer, path_pts, radii, segs: int = 24,
                           aglet_len: float = 0.019, side_sign: float = 1.0):
    """
    Adds a sculpted 3D 24-segment braided cotton drawstring ('Baendel') with helical cord
    micro-texture + a 24-segment crimped metallic aglet tip at the hanging end!
    Bakes cloth motion weight ramping smoothly from 0.0 at grommet anchor -> 0.85..1.00 at hanging end!
    """
    n_pts = len(path_pts)
    # Build smooth parallel-transport frame along curve
    frames = []
    t0 = (path_pts[1] - path_pts[0]).normalized()
    up_hint = Vector((1.0, 0.0, 0.0)) if abs(t0.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    n0 = (up_hint - t0 * up_hint.dot(t0)).normalized()
    b0 = t0.cross(n0).normalized()
    frames.append((t0, n0, b0))

    for i in range(1, n_pts):
        if i < n_pts - 1:
            ti = (path_pts[i + 1] - path_pts[i - 1]).normalized()
        else:
            ti = (path_pts[i] - path_pts[i - 1]).normalized()
        prev_t, prev_n, _ = frames[-1]
        ni = (prev_n - ti * prev_n.dot(ti))
        if ni.length < 1e-5:
            ni = Vector((1.0, 0.0, 0.0))
        else:
            ni.normalize()
        bi = ti.cross(ni).normalized()
        frames.append((ti, ni, bi))

    # Cord shaft rings (stop right where metallic aglet starts!)
    cord_rings = []
    arc_lens = [0.0]
    for i in range(1, n_pts):
        arc_lens.append(arc_lens[-1] + (path_pts[i] - path_pts[i - 1]).length)
    total_len = max(arc_lens[-1], 1e-4)

    for i in range(n_pts):
        p = path_pts[i]
        t_v, n_v, b_v = frames[i]
        rad = radii[i]
        s_frac = arc_lens[i] / total_len
        ring = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            # Subtle 3-strand helical braided cord silhouette relief (+6% organic braid texture!)
            braid_r = rad * (1.0 + 0.055 * math.sin(3.0 * ang + s_frac * 34.0))
            pos = p + (n_v * math.cos(ang) + b_v * math.sin(ang)) * braid_r
            ring.append(bm.verts.new(pos))
        cord_rings.append((ring, s_frac))

    for ri in range(len(cord_rings) - 1):
        r0, s0 = cord_rings[ri]
        r1, s1 = cord_rings[ri + 1]
        # Cloth motion weight: 0.0 at grommet root -> ramps cleanly to 0.88..0.98 along hanging cord!
        m0 = 0.0 if ri == 0 else clamp(0.18 + 0.80 * (s0 ** 0.72), 0.0, 0.98)
        m1 = clamp(0.18 + 0.80 * (s1 ** 0.72), 0.0, 0.98)
        fl0 = 0.0 if ri == 0 else clamp(0.25 + 0.72 * (s0 ** 0.75), 0.0, 0.97)
        fl1 = clamp(0.25 + 0.72 * (s1 ** 0.75), 0.0, 0.97)
        v_uv0 = lerp(0.018, 0.198, s0)
        v_uv1 = lerp(0.018, 0.198, s1)
        for k in range(segs):
            k1 = (k + 1) % segs
            # Check winding: t_v points along cord, n x b = t -> (r0[k], r0[k1], r1[k1], r1[k]) points OUTWARD?
            # Edge0 = r0[k1]-r0[k] ~ +b, Edge1 = r1[k]-r0[k] ~ +t; (+b) x (+t) = +n (OUTWARD)!
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.smooth = True
            u0 = lerp(0.664, 0.752, k / segs)
            u1 = lerp(0.664, 0.752, (k + 1) / segs)
            for loop, uv, m_v, fl_v in zip(
                f.loops,
                ((u0, v_uv0), (u1, v_uv0), (u1, v_uv1), (u0, v_uv1)),
                (m0, m0, m1, m1),
                (fl0, fl0, fl1, fl1),
            ):
                loop[uv_layer].uv = uv
                loop[col_layer] = (fl_v, m_v, 1.0, 1.0)

    # Sculpted 24-segment Metallic Aglet Tip crimped seamlessly onto bottom end of cord!
    p_end = path_pts[-1]
    t_end, n_end, b_end = frames[-1]
    r_base = radii[-1] * 1.12
    # Stations along metallic aglet: crimp collar -> stepped barrel -> tapered rounded tip dome
    ag_spec = [
        (-0.0012, r_base * 0.94),
        (0.0008,  r_base * 1.08),
        (0.0022,  r_base * 1.02),
        (aglet_len * 0.55, r_base * 1.00),
        (aglet_len * 0.88, r_base * 0.92),
        (aglet_len * 0.98, r_base * 0.55),
    ]
    ag_rings = []
    for dist_a, rad_a in ag_spec:
        ring = []
        pc = p_end + t_end * dist_a
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            pos = pc + (n_end * math.cos(ang) + b_end * math.sin(ang)) * rad_a
            ring.append(bm.verts.new(pos))
        ag_rings.append(ring)

    v_tip = bm.verts.new(p_end + t_end * (aglet_len * 1.03))
    ag_col = (0.98, 1.00, 1.0, 1.0)  # Full lively bounce at aglet tip!

    # Stitch cord last ring -> aglet first ring for continuous cloth connectivity!
    last_cord_ring = cord_rings[-1][0]
    all_ag = [last_cord_ring] + ag_rings
    for ri in range(len(all_ag) - 1):
        r0, r1 = all_ag[ri], all_ag[ri + 1]
        v0 = lerp(0.928, 0.980, ri / len(ag_spec))
        v1 = lerp(0.928, 0.980, (ri + 1) / len(ag_spec))
        for k in range(segs):
            k1 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.smooth = True
            u0 = lerp(0.914, 0.985, k / segs)
            u1 = lerp(0.914, 0.985, (k + 1) / segs)
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uv_layer].uv = uv
                loop[col_layer] = ag_col

    r_last = ag_rings[-1]
    for k in range(segs):
        k1 = (k + 1) % segs
        f = bm.faces.new((r_last[k], r_last[k1], v_tip))
        f.smooth = True
        for loop in f.loops:
            loop[uv_layer].uv = (0.950, 0.978)
            loop[col_layer] = ag_col


def build_zip_hoodie_mesh(ref: CharacterRef, is_open: bool):
    """
    Constructs a watertight, film-reference sculpted Oversized Zip-Up Hoodie mesh (Closed or Open).
    Single merged mesh, 1 material slot, <= 14,000 Unity split verts, clean outward normals.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.float_color.new("Col")

    # -------------------------------------------------------------------------
    # A. OVERSIZED TORSO GRID + 2x2 RIBBED BOTTOM HEM (64/60 radial x 34 rings)
    # -------------------------------------------------------------------------
    N_U = 64 if not is_open else 60
    N_V = 34
    # Place exact ring boundary right at RIB_TOP_Z (~0.870) => iv = 4!
    # iv = 0..4: ribbed bottom waistband (5 rings, 4 quad bands)
    # iv = 4..33: oversized fleece torso up to neckline
    v_fracs = np.concatenate([
        np.linspace(0.0, 0.102, 5, endpoint=False),
        np.linspace(0.102, 1.0, N_V - 5),
    ])
    RIB_IV_TOP = 5

    if not is_open:
        base_thetas = [math.atan2(math.sin(2.0 * math.pi * iu / N_U), math.cos(2.0 * math.pi * iu / N_U)) for iu in range(N_U)]
    else:
        base_thetas = None

    def get_theta_z(iu: int, iv: int):
        fv = float(v_fracs[iv])
        if not is_open:
            th = base_thetas[iu % N_U]
        else:
            t_u = iu / (N_U - 1)
            th_est = lerp(0.46, 2.0 * math.pi - 0.46, t_u)
            th_est = math.atan2(math.sin(th_est), math.cos(th_est))
            z_e = lerp(hoodie_hem_z(th_est), hoodie_neck_z(th_est, True), fv)
            th_o = open_hoodie_theta(z_e)
            th_raw = lerp(th_o, 2.0 * math.pi - th_o, t_u)
            th = math.atan2(math.sin(th_raw), math.cos(th_raw))
        z_lo = hoodie_hem_z(th)
        z_hi = hoodie_neck_z(th, is_open)
        z = lerp(z_lo, z_hi, fv)
        return th, z

    # Exact 32-vertex armhole openings (8 quad cols x 8 quad rows => 32 boundary verts)
    arm_iv_lo = 22
    arm_iv_hi = 30
    if not is_open:
        left_iu_lo, left_iu_hi = 12, 20
        right_iu_lo, right_iu_hi = 44, 52
    else:
        left_center = int(round((math.pi * 0.5 - 0.46) / (2.0 * math.pi - 0.92) * (N_U - 1)))
        right_center = (N_U - 1) - left_center
        left_iu_lo, left_iu_hi = left_center - 4, left_center + 4
        right_iu_lo, right_iu_hi = right_center - 4, right_center + 4

    def is_armhole_quad(iu: int, iv: int) -> bool:
        if arm_iv_lo <= iv < arm_iv_hi:
            if left_iu_lo <= iu < left_iu_hi or right_iu_lo <= iu < right_iu_hi:
                return True
        return False

    def is_armhole_interior_vert(iu: int, iv: int) -> bool:
        if arm_iv_lo < iv < arm_iv_hi:
            if left_iu_lo < iu < left_iu_hi or right_iu_lo < iu < right_iu_hi:
                return True
        return False

    # Cloth motion (G) & flutter (R) calibrated per specification!
    def torso_cloth_weights(th: float, z: float, is_undershirt: bool = False):
        if is_undershirt:
            # Undershirt: 0.0 upper, 0.20..0.35 bottom hem only!
            t_hem = sstep(0.99, 0.875, z)
            m = 0.34 * (t_hem ** 1.25)
            fl = 0.20 * (t_hem ** 1.30)
            return clamp(m, 0.0, 0.35), clamp(fl, 0.0, 0.30)

        if not is_open:
            # Closed Hoodie:
            # 0.0 on collar, shoulders, upper chest/back, armpits (Z >= 1.18)
            # 0.65..0.85 on lower oversized torso & ribbed bottom hem!
            z_ramp = sstep(1.18, 0.81, z) ** 1.15
            # Slight front/side emphasis (0.84 at bottom hem front/sides, 0.72 back hem)
            side_boost = lerp(0.74, 0.84, 0.5 * (1.0 + math.cos(th)))
            m = z_ramp * side_boost
            fl = z_ramp * 0.52
            return clamp(m, 0.0, 0.85), clamp(fl, 0.0, 0.75)
        else:
            # Open Hoodie:
            # 0.0 on collar, shoulders, upper back, armpits
            # 0.80..1.00 on open hoodie front panels/flaps & tails so they billow vividly!
            th_o = open_hoodie_theta(z)
            d_edge = max(0.0, abs(th) - th_o)
            edge_prox = math.exp(-((d_edge / 0.54) ** 2))
            z_start = lerp(1.18, 1.29, edge_prox)
            z_ramp = sstep(z_start, 0.81, z) ** 1.05
            m = z_ramp * lerp(0.74, 1.00, edge_prox)
            fl = z_ramp * lerp(0.55, 0.88, edge_prox)
            return clamp(m, 0.0, 1.0), clamp(fl, 0.0, 0.95)

    # Create torso vertices
    torso_verts = [[None] * N_U for _ in range(N_V)]
    torso_meta = [[None] * N_U for _ in range(N_V)]
    for iv in range(N_V):
        for iu in range(N_U):
            if is_armhole_interior_vert(iu, iv):
                continue
            th, z = get_theta_z(iu, iv)
            pt = hoodie_torso_point(ref, z, th, is_open)
            torso_verts[iv][iu] = bm.verts.new(pt)
            torso_meta[iv][iu] = (th, z)

    armhole_boundary = set()
    for iu_lo, iu_hi in ((left_iu_lo, left_iu_hi), (right_iu_lo, right_iu_hi)):
        for iu in range(iu_lo, iu_hi + 1):
            armhole_boundary.add((iu, arm_iv_lo))
            armhole_boundary.add((iu, arm_iv_hi))
        for iv in range(arm_iv_lo, arm_iv_hi + 1):
            armhole_boundary.add((iu_lo, iv))
            armhole_boundary.add((iu_hi, iv))

    # Gentle horizontal-only relaxation to keep oversized drape silky smooth
    for _ in range(4):
        new_pos = {}
        for iv in range(N_V - 1):
            for iu in range(N_U):
                v = torso_verts[iv][iu]
                if v is None or (iu, iv) in armhole_boundary or iv == RIB_IV_TOP:
                    continue
                if not is_open and (iu <= 1 or iu >= N_U - 1):
                    continue
                if is_open and (iu <= 1 or iu >= N_U - 2):
                    continue
                nbs = []
                for diu, div in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    niv = iv + div
                    if niv < 0 or niv >= N_V:
                        continue
                    niu = (iu + diu) % N_U if not is_open else (iu + diu)
                    if niu < 0 or niu >= N_U:
                        continue
                    nv = torso_verts[niv][niu]
                    if nv is not None:
                        nbs.append(nv.co)
                if len(nbs) >= 2:
                    avg = sum(nbs, Vector((0.0, 0.0, 0.0))) / len(nbs)
                    new_pos[(iu, iv)] = Vector((lerp(v.co.x, avg.x, 0.42), lerp(v.co.y, avg.y, 0.42), v.co.z))
        for (iu, iv), np_v in new_pos.items():
            torso_verts[iv][iu].co = np_v

    # Dropped relaxed shoulder armhole ovals with STRICTLY MONOTONIC angular order (ZERO fold-over!)
    def build_armhole_loop(iu_lo: int, iu_hi: int, side_sign: float):
        coords = []
        for iu in range(iu_lo, iu_hi):
            coords.append((iu, arm_iv_lo))
        for iv in range(arm_iv_lo, arm_iv_hi):
            coords.append((iu_hi, iv))
        for iu in range(iu_hi, iu_lo, -1):
            coords.append((iu, arm_iv_hi))
        for iv in range(arm_iv_hi, arm_iv_lo, -1):
            coords.append((iu_lo, iv))
        loop_verts = [torso_verts[iv][iu] for (iu, iv) in coords]

        # Strictly monotonic uniform angular progression around oval (cy_a, cz_a):
        # Left (+X): walks bottom-front (-3pi/4) -> bottom-back -> top-back -> top-front (CCW in Y,Z)
        # Right (-X): walks bottom-back (-pi/4) -> bottom-front -> top-front -> top-back (CW in Y,Z)
        n_seg = len(loop_verts)
        cy_a, cz_a = 0.008, 1.374
        ry_target = 0.104 if is_open else 0.100
        rz_target = 0.095 if is_open else 0.092
        loop_angs = []
        for idx, v in enumerate(loop_verts):
            if side_sign > 0:
                ang = -0.75 * math.pi + (2.0 * math.pi * idx / n_seg)
            else:
                ang = -0.25 * math.pi - (2.0 * math.pi * idx / n_seg)
            loop_angs.append(ang)
            x_target = side_sign * lerp(0.188, 0.216, 0.5 * (math.sin(ang) + 1.0))
            y_target = cy_a + ry_target * math.cos(ang)
            z_target = cz_a + rz_target * math.sin(ang)
            p_new = v.co.lerp(Vector((x_target, y_target, z_target)), 0.92)
            p_new = ref.push_outside_refs(p_new, min_body=0.025, min_pants=0.0, min_bust=0.015)
            p_new = ref.enforce_shoulder_clearance(p_new, min_z_clear=0.026)
            v.co = p_new
        return loop_verts, coords, loop_angs

    left_arm_loop, _, left_arm_angs = build_armhole_loop(left_iu_lo, left_iu_hi, +1.0)
    right_arm_loop, _, right_arm_angs = build_armhole_loop(right_iu_lo, right_iu_hi, -1.0)

    # Smooth monotonic upper-shoulder yoke & collar bridge (iv = arm_iv_hi..N_V-1):
    # Eliminates any shoulder cliff / fold-over / triangular notch / skin poke-through!
    # 1) Place true neckline collar ring (iv = N_V - 1) cleanly around neck base with uniform ease
    for iu in range(N_U):
        v_top = torso_verts[N_V - 1][iu]
        th, _ = torso_meta[N_V - 1][iu]
        z_nk = hoodie_neck_z(th, is_open)
        r_nk = lerp(0.088, 0.094, 0.5 * (1.0 - math.cos(th))) + (0.005 if is_open else 0.0)
        front_w = max(0.0, math.cos(th)) ** 2.0
        p_nk_base = Vector((r_nk * math.sin(th), 0.003 - r_nk * math.cos(th), z_nk))
        p_nk = p_nk_base.lerp(Vector((v_top.co.x, v_top.co.y, z_nk)), 0.55 * front_w)
        p_nk = ref.push_outside_refs(p_nk, min_body=0.020, min_pants=0.0, min_bust=0.016)
        p_nk = ref.enforce_shoulder_clearance(p_nk, min_z_clear=0.022)
        v_top.co = p_nk
        torso_meta[N_V - 1][iu] = (th, p_nk.z)

    # 2) Gently lift the 2 columns immediately adjacent to the front/back armhole top corners at iv = arm_iv_hi
    for corner_iu, step_dir in ((left_iu_lo, -1), (left_iu_hi, +1), (right_iu_lo, -1), (right_iu_hi, +1)):
        p_corner = torso_verts[arm_iv_hi][corner_iu].co
        for k_step, w_lift in ((1, 0.62), (2, 0.28)):
            ni = corner_iu + step_dir * k_step
            if not is_open:
                ni %= N_U
            elif ni < 1 or ni >= N_U - 1:
                continue
            if (ni, arm_iv_hi) in armhole_boundary:
                continue
            vn = torso_verts[arm_iv_hi][ni]
            if vn is not None:
                vn.co.z = lerp(vn.co.z, max(vn.co.z, p_corner.z - 0.004 * k_step), w_lift)
                vn.co = ref.push_outside_refs(vn.co, min_body=0.023, min_pants=0.0, min_bust=0.015)
                vn.co = ref.enforce_shoulder_clearance(vn.co, min_z_clear=0.024)

    # 3) Bridge iv = 31 and iv = 32 monotonically & smoothly from iv = 30 (shoulder/chest/back) up to iv = 33 (collar)
    for iu in range(N_U):
        p_lo = torso_verts[arm_iv_hi][iu].co
        p_hi = torso_verts[N_V - 1][iu].co
        th, _ = torso_meta[N_V - 1][iu]
        on_shoulder = (left_iu_lo <= iu <= left_iu_hi) or (right_iu_lo <= iu <= right_iu_hi)
        side_dome = (math.sin(th) ** 2) * (0.014 if on_shoulder else 0.008)
        for iv_mid, t_b in ((arm_iv_hi + 1, 0.36), (arm_iv_hi + 2, 0.70)):
            vm = torso_verts[iv_mid][iu]
            if vm is None:
                continue
            p_interp = p_lo.lerp(p_hi, t_b)
            p_interp.z += side_dome * math.sin(t_b * math.pi)
            if not on_shoulder:
                p_interp = vm.co.lerp(p_interp, 0.72)
            p_interp = ref.push_outside_refs(p_interp, min_body=0.024, min_pants=0.0, min_bust=0.016)
            p_interp = ref.enforce_shoulder_clearance(p_interp, min_z_clear=0.025)
            vm.co = p_interp
            torso_meta[iv_mid][iu] = (th, p_interp.z)

    # 4) Tangential 3-pass smoothing on the upper shoulder yoke (iv = 31, 32) keeping collar & armhole locked!
    for _ in range(3):
        for iv_s in (arm_iv_hi + 1, arm_iv_hi + 2):
            orig_row = [torso_verts[iv_s][iu].co.copy() for iu in range(N_U)]
            for iu in range(N_U):
                if is_open and (iu == 0 or iu == N_U - 1):
                    continue
                if not is_open and (iu <= 1 or iu >= N_U - 1):
                    continue
                iu_p = (iu - 1) % N_U
                iu_n = (iu + 1) % N_U
                p_sm = orig_row[iu_p] * 0.24 + orig_row[iu] * 0.52 + orig_row[iu_n] * 0.24
                p_vavg = 0.5 * (torso_verts[iv_s - 1][iu].co + torso_verts[iv_s + 1][iu].co)
                p_sm = p_sm.lerp(p_vavg, 0.18)
                p_sm = ref.push_outside_refs(p_sm, min_body=0.024, min_pants=0.0, min_bust=0.016)
                p_sm = ref.enforce_shoulder_clearance(p_sm, min_z_clear=0.025)
                torso_verts[iv_s][iu].co = p_sm
                torso_meta[iv_s][iu] = (torso_meta[iv_s][iu][0], p_sm.z)

    # Create torso faces (skip tiny 4cm unzipped throat V-wedge on Closed top 2 rings!)
    iu_end = N_U if not is_open else (N_U - 1)
    for iv in range(N_V - 1):
        is_rib_band = iv < RIB_IV_TOP
        for iu in range(iu_end):
            if is_armhole_quad(iu, iv):
                continue
            # Slight ~4cm unzipped throat V-notch on Closed hoodie (right at center iu=0 & iu=N_U-1 for top 2 rings)
            if not is_open and iv >= N_V - 3 and iu in (0, N_U - 1):
                continue
            iu1 = (iu + 1) % N_U
            v00 = torso_verts[iv][iu]
            v10 = torso_verts[iv][iu1]
            v11 = torso_verts[iv + 1][iu1]
            v01 = torso_verts[iv + 1][iu]
            if not (v00 and v10 and v11 and v01):
                continue
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            m00, m10, m11, m01 = torso_meta[iv][iu], torso_meta[iv][iu1], torso_meta[iv + 1][iu1], torso_meta[iv + 1][iu]
            c_avg = 0.25 * sum(math.cos(m[0]) for m in (m00, m10, m11, m01))
            is_front = c_avg >= 0.0
            for loop, meta in zip(f.loops, (m00, m10, m11, m01)):
                th, z = meta
                loop[uv_layer].uv = uv_for_hoodie_torso(th, z, is_front, is_rib=is_rib_band)
                mv, fv_c = torso_cloth_weights(th, z, False)
                loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    # -------------------------------------------------------------------------
    # B. FULLER OVERSIZED SLEEVES (32 SEGS) + WRIST STACKING + RIBBED CUFFS
    # -------------------------------------------------------------------------
    def build_hoodie_sleeve(arm_loop, arm_angs, side_sign: float, uv_u_lo: float, uv_u_hi: float):
        n_seg = len(arm_loop)
        cy0 = sum(v.co.y for v in arm_loop) / n_seg
        cz0 = sum(v.co.z for v in arm_loop) / n_seg
        signed_area = 0.0
        for i in range(n_seg):
            a, b = arm_loop[i].co, arm_loop[(i + 1) % n_seg].co
            signed_area += (a.y - cy0) * (b.z - cz0) - (b.y - cy0) * (a.z - cz0)
        ordered = list(arm_loop)
        angs = list(arm_angs)
        if (side_sign > 0 and signed_area < 0) or (side_sign < 0 and signed_area > 0):
            ordered.reverse()
            angs.reverse()

        # Oversized boxy sleeve with subtle forearm blouson stacking above 2x2 ribbed wrist cuff!
        # (ax, ry_ease, rz_ease, z_droop, stack_amp, is_cuff, is_inner)
        stations = [
            (0.255, 0.038, 0.040, -0.015, 0.000, False, False),
            (0.295, 0.036, 0.038, -0.017, 0.000, False, False),
            (0.340, 0.034, 0.036, -0.018, 0.001, False, False),
            (0.385, 0.032, 0.034, -0.017, 0.002, False, False),
            (0.430, 0.030, 0.032, -0.015, 0.002, False, False),  # elbow
            (0.475, 0.029, 0.031, -0.014, 0.003, False, False),
            (0.520, 0.029, 0.031, -0.013, 0.004, False, False),
            (0.562, 0.031, 0.033, -0.012, 0.005, False, False),  # subtle forearm blouson stack 1
            (0.588, 0.026, 0.028, -0.009, 0.003, False, False),  # crease valley
            (0.610, 0.030, 0.032, -0.008, 0.005, False, False),  # blouson stack 2 puff above cuff!
            (0.625, 0.022, 0.023, -0.004, 0.001, False, False),  # gather into cuff seam
            (0.631, 0.014, 0.014, -0.001, 0.000, False, False),  # cuff seam groove
            # 2x2 Ribbed Wrist Cuff (tighter elasticated streetwear rib band, ~5.6 cm long!)
            (0.634, 0.0165, 0.0165, 0.000, 0.000, True, False),
            (0.652, 0.0155, 0.0155, 0.000, 0.000, True, False),
            (0.672, 0.0145, 0.0145, 0.000, 0.000, True, False),
            (0.688, 0.0135, 0.0135, 0.000, 0.000, True, False),  # cuff front edge
            # Thick rounded rib cuff lip + solid inner return
            (0.690, 0.0115, 0.0115, 0.000, 0.000, True, True),
            (0.686, 0.0085, 0.0085, 0.000, 0.000, True, True),
            (0.664, 0.0080, 0.0080, 0.000, 0.000, True, True),
        ]

        rings = [ordered]
        ring_ax = [0.215]
        ring_flags = [(False, False)]

        for st_idx, (ax, rye, rze, droop, s_amp, is_cuff, is_inner) in enumerate(stations):
            cy, cz, ry_arm, rz_arm = ref.sample_arm(ax)
            ry = ry_arm + rye
            rz = rz_arm + rze
            blend = sstep(0.0, 2.2, float(st_idx + 1))
            ring = []
            for i in range(n_seg):
                ang = angs[i]
                under_fold = 0.0035 * max(0.0, -math.sin(ang)) * (0.5 + 0.5 * math.sin(ax * 26.0 + ang * 2.0))
                stack_fold = s_amp * (0.55 + 0.45 * math.cos(ang * 3.0 - ax * 18.0))
                if is_cuff:
                    under_fold = 0.0
                    stack_fold = 0.0
                # Apply gravity droop ONLY to the underside & sides of sleeve (keep top shoulder/deltoid generous!)
                under_w = 0.20 + 0.80 * max(0.0, -math.sin(ang))
                droop_eff = droop * under_w if not is_cuff else 0.0
                top_lift = 0.010 * max(0.0, math.sin(ang)) * sstep(0.42, 0.23, ax) if not is_cuff else 0.0
                pt_cyl = Vector((
                    side_sign * ax,
                    cy + (ry + under_fold + stack_fold) * math.cos(ang),
                    cz + droop_eff + top_lift + (rz + under_fold * 0.85 + stack_fold) * math.sin(ang),
                ))
                if blend < 0.99:
                    p_prev = ordered[i].co
                    p_ext = Vector((side_sign * ax, p_prev.y, p_prev.z))
                    pt = p_ext.lerp(pt_cyl, blend)
                else:
                    pt = pt_cyl
                if not is_inner:
                    min_b_sl = 0.022 if (not is_cuff and ax < 0.36) else 0.013
                    pt = ref.push_outside_refs(pt, min_body=min_b_sl, min_pants=0.0, min_bust=0.0)
                ring.append(bm.verts.new(pt))
            rings.append(ring)
            ring_ax.append(ax)
            ring_flags.append((is_cuff, is_inner))

        # Cuff maps to upper half of 2x2 Rib Knit island: U=[0.018..0.348], V=[0.105..0.198]
        cuff_v_lo = 0.105 if side_sign > 0 else 0.154
        cuff_v_hi = 0.148 if side_sign > 0 else 0.198

        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            ax0, ax1 = ring_ax[ri], ring_ax[ri + 1]
            cuff1, _ = ring_flags[ri + 1]
            for i in range(n_seg):
                i1 = (i + 1) % n_seg
                f = bm.faces.new((r0[i], r0[i1], r1[i1], r1[i]))
                f.smooth = True
                uf0, uf1 = i / n_seg, (i + 1) / n_seg
                if cuff1:
                    u0, u1 = lerp(0.018, 0.348, uf0), lerp(0.018, 0.348, uf1)
                    v0 = lerp(cuff_v_lo, cuff_v_hi, clamp((ax0 - 0.631) / 0.060, 0.0, 1.0))
                    v1 = lerp(cuff_v_lo, cuff_v_hi, clamp((ax1 - 0.631) / 0.060, 0.0, 1.0))
                else:
                    u0, u1 = lerp(uv_u_lo, uv_u_hi, uf0), lerp(uv_u_lo, uv_u_hi, uf1)
                    v0 = lerp(0.486, 0.222, clamp((ax0 - 0.215) / 0.420, 0.0, 1.0))
                    v1 = lerp(0.486, 0.222, clamp((ax1 - 0.215) / 0.420, 0.0, 1.0))

                # Cloth weights on roomy forearm sleeves: 0.0 at shoulder/armpit & ribbed wrist cuffs,
                # 0.25..0.48 smooth roomy forearm drape motion!
                def sleeve_motion(ax_v: float, is_c: bool, ang_v: float):
                    if is_c or ax_v < 0.33 or ax_v > 0.625:
                        return 0.0, 0.0
                    sx = (ax_v - 0.33) / (0.625 - 0.33)
                    env = math.sin(sx * math.pi) ** 1.15
                    under_bias = lerp(0.70, 1.00, max(0.0, -math.sin(ang_v)))
                    m_s = 0.46 * env * under_bias
                    fl_s = 0.36 * env * under_bias
                    return clamp(m_s, 0.0, 0.50), clamp(fl_s, 0.0, 0.45)

                m0, fl0 = sleeve_motion(ax0, cuff1, angs[i])
                m1, fl1 = sleeve_motion(ax1, cuff1, angs[i])
                for loop, uv, mv, fv_c in zip(
                    f.loops,
                    ((u0, v0), (u1, v0), (u1, v1), (u0, v1)),
                    (m0, m0, m1, m1),
                    (fl0, fl0, fl1, fl1),
                ):
                    loop[uv_layer].uv = uv
                    loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    build_hoodie_sleeve(left_arm_loop, left_arm_angs, +1.0, 0.016, 0.244)
    build_hoodie_sleeve(right_arm_loop, right_arm_angs, -1.0, 0.261, 0.489)

    # -------------------------------------------------------------------------
    # C. TURNED 3D BOTTOM RIB HEM + OPEN FRONT FACING (SOLID THICK FABRIC!)
    # -------------------------------------------------------------------------
    hem_outer = [torso_verts[0][iu] for iu in range(N_U)]
    hem_meta = [torso_meta[0][iu] for iu in range(N_U)]
    hem_roll, hem_in = [], []
    for iu in range(N_U):
        p_o = hem_outer[iu].co
        rad = Vector((p_o.x, p_o.y - ref.torso_cy, 0.0)).normalized()
        hem_roll.append(bm.verts.new(p_o - rad * 0.0032 + Vector((0.0, 0.0, -0.0026))))
        hem_in.append(bm.verts.new(p_o - rad * 0.0060 + Vector((0.0, 0.0, 0.026))))

    for r_a, r_b in ((hem_outer, hem_roll), (hem_roll, hem_in)):
        for iu in range(iu_end):
            iu1 = (iu + 1) % N_U
            f = bm.faces.new((r_a[iu1], r_a[iu], r_b[iu], r_b[iu1]))
            f.smooth = True
            m0, m1 = hem_meta[iu], hem_meta[iu1]
            for loop, meta in zip(f.loops, (m1, m0, m0, m1)):
                th, z = meta
                loop[uv_layer].uv = uv_for_hoodie_torso(th, z, True, is_rib=True)
                mv, fv_c = torso_cloth_weights(th, z, False)
                loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    # Solid 3D turned inner fleece facing on Open hoodie parted edges (42mm deep thick lining!)
    if is_open:
        for side_idx, iu_edge in enumerate((0, N_U - 1)):
            edge_vs = [torso_verts[iv][iu_edge] for iv in range(N_V)]
            edge_ms = [torso_meta[iv][iu_edge] for iv in range(N_V)]
            roll_vs, mid_vs, in_vs = [], [], []
            tang_sign = +1.0 if side_idx == 0 else -1.0
            for iv in range(N_V):
                th, z = edge_ms[iv]
                p_o = edge_vs[iv].co
                rad = Vector((p_o.x, p_o.y - ref.torso_cy, 0.0)).normalized()
                tang = Vector((math.cos(th), math.sin(th), 0.0)) * tang_sign
                p_roll = p_o - rad * 0.0038 - tang * 0.0025
                p_mid = p_o - rad * 0.0068 + tang * 0.016
                p_in = p_o - rad * 0.0075 + tang * 0.044
                roll_vs.append(bm.verts.new(p_roll))
                mid_vs.append(bm.verts.new(p_mid))
                in_vs.append(bm.verts.new(p_in))

            for r_a, r_b, d_th in (
                (edge_vs, roll_vs, 0.0),
                (roll_vs, mid_vs, 0.10 * tang_sign),
                (mid_vs, in_vs, 0.24 * tang_sign),
            ):
                for iv in range(N_V - 1):
                    is_rib_b = iv < RIB_IV_TOP
                    if side_idx == 0:
                        f = bm.faces.new((r_a[iv], r_a[iv + 1], r_b[iv + 1], r_b[iv]))
                    else:
                        f = bm.faces.new((r_a[iv + 1], r_a[iv], r_b[iv], r_b[iv + 1]))
                    f.smooth = True
                    m0, m1 = edge_ms[iv], edge_ms[iv + 1]
                    order_m = (m0, m1, m1, m0) if side_idx == 0 else (m1, m0, m0, m1)
                    for idx_l, (loop, meta) in enumerate(zip(f.loops, order_m)):
                        th, z = meta
                        loop[uv_layer].uv = uv_for_hoodie_torso(th + (d_th if idx_l >= 2 else 0.0), z, True, is_rib=is_rib_b)
                        mv, fv_c = torso_cloth_weights(th, z, False)
                        loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    # -------------------------------------------------------------------------
    # D. FULL SCULPTED DOUBLE-LAYERED 3D HOOD (WELDED TO COLLAR + TEARDROP BACK!)
    # -------------------------------------------------------------------------
    # Topologically WELDED directly onto the torso neckline ring (torso_verts[N_V - 1]) so the
    # collar/shoulder seam is 100% manifold and sealed with ZERO dark notches or gaps in ANY pose!
    # Draped back hood refined to a realistic heavy-cotton teardrop silhouette (~0.25 m wide,
    # resting naturally centered down the upper-center back with soft organic pleats, never shelf-wide!).
    if not is_open:
        hood_iu_list = list(range(1, N_U))   # 63 verts: left throat -> left shoulder -> back -> right shoulder -> right throat
    else:
        hood_iu_list = list(range(0, N_U))   # 60 verts: left open edge -> left shoulder -> back -> right shoulder -> right open edge
    NH_U = len(hood_iu_list)

    # Profile stations along hood section s in [0..17]:
    #  s=0:     EXACT shared torso neckline vertex (100% watertight collar seam!)
    #  s=1..4:  cozy upright hood cowl hugging neck sides & sloping smoothly behind nape
    #  s=5..10: rounded, softly pleated heavy-cotton teardrop hood resting on upper-center back (~0.25 m wide!)
    #  s=11..13: plush rolled front drawstring-channel rim lip (double-layered heavy fleece fold)
    #  s=14..17: recessed inner hood lining curving back inside the hood cavity down into inner neck!
    NH_S = 18
    hood_grid = [[None] * NH_U for _ in range(NH_S)]

    for iu in range(NH_U):
        t_u = iu / (NH_U - 1)  # 0 = Left throat front, 0.5 = Back center, 1.0 = Right throat front
        alpha = (t_u - 0.5) * 2.0  # -1 = Left front, 0 = Back center, +1 = Right front
        abs_a = abs(alpha)
        src_iu = hood_iu_list[iu]
        v_collar = torso_verts[N_V - 1][src_iu]
        th, _ = torso_meta[N_V - 1][src_iu]
        p_neck = v_collar.co.copy()
        z_neck = p_neck.z
        rad = Vector((p_neck.x, p_neck.y - 0.003, 0.0))
        rad = rad.normalized() if rad.length > 1e-5 else Vector((0.0, 1.0, 0.0))

        back_w = math.sin(t_u * math.pi)             # 0 at throat tips, 1 at center back
        # Focused back-drape envelope so hood sits centered (~0.25-0.27m wide) as a soft rounded heavy-cotton drape!
        drape_w = back_w ** 1.55
        pouch_w = back_w ** 1.85                     # smooth rounded U/teardrop crown (plush heavy cotton, not pointy!)
        side_w = math.sin(2.0 * t_u * math.pi) ** 2  # gentle cowl loft along neck sides

        # Soft organic cotton drape pleats + subtle 2-panel hood center-crown seam crease
        pleat_a = 0.0055 * math.sin(t_u * math.pi * 5.0) * (back_w ** 1.35)
        pleat_b = 0.0036 * math.cos(t_u * math.pi * 7.0) * (back_w ** 1.55)
        center_seam = -0.0022 * math.exp(-((alpha / 0.085) ** 2)) * drape_w

        # Smooth arch X profile for the draped hood (~0.25-0.27 m total width => |X| <= 0.133 m!):
        arch_x_unit = -math.sin(alpha * math.pi * 0.5)
        lobe_x = -math.sin(alpha * math.pi) * 0.50 + arch_x_unit * 0.50

        # 1) Exact collar weld vertex (s = 0)
        c0 = p_neck.copy()
        # 2) Cozy neck cowl rise (follows collar smoothly up & slightly out without stepping over shoulders!)
        front_soft = sstep(0.0, 0.25, back_w)
        c_rise = Vector((
            lerp(p_neck.x * 1.03, lobe_x * 0.120, drape_w * 0.55),
            p_neck.y + lerp(0.002, 0.036, back_w),
            z_neck + lerp(0.014, 0.032, front_soft * (0.50 + 0.50 * back_w)),
        ))
        # 3) Upper hood outer fold crest (rounded heavy-cotton shoulder-blade drape, ~0.264 m max width!)
        c_back_hi = Vector((
            lerp(p_neck.x * 1.04, lobe_x * 0.134, drape_w),
            lerp(p_neck.y - 0.002, 0.198, drape_w) + pleat_a * 0.45 + center_seam,
            lerp(z_neck + 0.022, 1.434, drape_w) + pleat_b,
        ))
        # 4) Lower hanging rounded teardrop hood pouch (soft U-curve resting ~0.235m wide down to Z=1.246!)
        c_pouch = Vector((
            lerp(p_neck.x * 0.99, lobe_x * 0.122, pouch_w * 0.78 + drape_w * 0.22),
            lerp(p_neck.y - 0.003, 0.214, drape_w) + pleat_a + center_seam * 1.1,
            lerp(z_neck + 0.018, 1.246, pouch_w) + pleat_b * 1.1,
        ))
        # 5) Thick folded outer-to-rim arch draping softly behind nape (~0.250 m wide)
        c_rim_out = Vector((
            lerp(p_neck.x * 0.99, lobe_x * 0.126, drape_w),
            lerp(p_neck.y - 0.006, 0.184, drape_w) + pleat_a * 0.55,
            lerp(z_neck + 0.028, 1.384, pouch_w * 0.60 + drape_w * 0.40) + 0.008 * side_w,
        ))
        # 6) Rolled front drawstring-channel rim lip crest (clean rounded streetwear cowl hugging neck!)
        c_rim_top = Vector((
            lerp(p_neck.x * 0.95, lobe_x * 0.114, drape_w),
            lerp(p_neck.y - 0.006, 0.146, drape_w) + pleat_a * 0.30,
            lerp(z_neck + 0.032, 1.466, drape_w) + 0.007 * side_w,
        ))
        # 7) Inner hood lining hollow (shaded plush interior cavity tucked behind nape)
        c_in_mid = Vector((
            lerp(p_neck.x * 0.88, lobe_x * 0.094, drape_w),
            lerp(p_neck.y + 0.001, 0.154, drape_w),
            lerp(z_neck + 0.016, 1.356, drape_w),
        ))
        # 8) Inner collar neck return (closes cleanly down inside neck opening!)
        c_in_root = p_neck - rad * 0.006 + Vector((0.0, 0.008 * back_w, -0.016))

        ctrl = [c0, c_rise, c_back_hi, c_pouch, c_rim_out, c_rim_top, c_in_mid, c_in_root]
        n_ctrl = len(ctrl)

        hood_grid[0][iu] = v_collar  # Exact topological weld to torso neckline!
        for is_idx in range(1, NH_S):
            u_s = is_idx / (NH_S - 1) * (n_ctrl - 1)
            seg_i = min(n_ctrl - 2, int(math.floor(u_s)))
            lt = u_s - seg_i
            p_m1 = ctrl[max(0, seg_i - 1)]
            p_0 = ctrl[seg_i]
            p_1 = ctrl[seg_i + 1]
            p_2 = ctrl[min(n_ctrl - 1, seg_i + 2)]
            lt2 = lt * lt
            lt3 = lt2 * lt
            pt = 0.5 * (
                (2.0 * p_0)
                + (-p_m1 + p_1) * lt
                + (2.0 * p_m1 - 5.0 * p_0 + 4.0 * p_1 - p_2) * lt2
                + (-p_m1 + 3.0 * p_0 - 3.0 * p_1 + p_2) * lt3
            )
            # Subtle sculpted secondary fleece fold waves on outer teardrop drape (is_idx in 4..11)
            if 4 <= is_idx <= 11:
                fold_w = math.sin(((is_idx - 4) / 7.0) * math.pi) * drape_w
                pt.y += 0.0042 * math.sin(is_idx * 1.45) * fold_w
                pt.z += 0.0028 * math.cos(is_idx * 1.45 + t_u * 6.0) * fold_w

            # Guarantee zero clipping with Matt_Bust neck/head AND SM_Body_01 upper back!
            if is_idx < NH_S - 2:
                pt = ref.push_outside_refs(pt, min_body=0.015, min_pants=0.0, min_bust=0.012)
            hood_grid[is_idx][iu] = bm.verts.new(pt)

    # Smooth hood grid gently along arch (iu) keeping welded collar row (s=0) locked!
    for _ in range(3):
        for is_idx in range(1, NH_S - 1):
            orig_h = [hood_grid[is_idx][iu].co.copy() for iu in range(NH_U)]
            for iu in range(1, NH_U - 1):
                hood_grid[is_idx][iu].co = orig_h[iu - 1] * 0.22 + orig_h[iu] * 0.56 + orig_h[iu + 1] * 0.22

    # Create hood quads (Outer Shell UV V=[0.222..0.380], Inner Lining UV V=[0.394..0.486])
    in_lining_split = 12
    for is_idx in range(NH_S - 1):
        in_lining = is_idx >= in_lining_split
        for iu in range(NH_U - 1):
            v00 = hood_grid[is_idx][iu]
            v10 = hood_grid[is_idx][iu + 1]
            v11 = hood_grid[is_idx + 1][iu + 1]
            v01 = hood_grid[is_idx + 1][iu]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True

            u0 = lerp(0.508, 0.752, iu / (NH_U - 1))
            u1 = lerp(0.508, 0.752, (iu + 1) / (NH_U - 1))
            if not in_lining:
                v_uv0 = lerp(0.222, 0.380, is_idx / float(in_lining_split))
                v_uv1 = lerp(0.222, 0.380, (is_idx + 1) / float(in_lining_split))
            else:
                v_uv0 = lerp(0.394, 0.486, (is_idx - in_lining_split) / float(NH_S - 1 - in_lining_split))
                v_uv1 = lerp(0.394, 0.486, (is_idx + 1 - in_lining_split) / float(NH_S - 1 - in_lining_split))

            # Hood cloth weights:
            # 0.0 at welded neck collar & inner hood root (s <= 2 or s >= 15)
            # 0.30..0.55 on outer draped teardrop hood pouch & rim (stronger toward back center!)
            def hood_motion(s_i: int, u_i: int):
                bw = math.sin((u_i / (NH_U - 1)) * math.pi)
                sw = sstep(2.0, 5.5, float(s_i)) * (1.0 - sstep(12.5, 15.5, float(s_i)))
                m_h = 0.54 * sw * (bw ** 0.85)
                fl_h = 0.44 * sw * (bw ** 0.90)
                return clamp(m_h, 0.0, 0.55), clamp(fl_h, 0.0, 0.50)

            m00, f00 = hood_motion(is_idx, iu)
            m10, f10 = hood_motion(is_idx, iu + 1)
            m11, f11 = hood_motion(is_idx + 1, iu + 1)
            m01, f01 = hood_motion(is_idx + 1, iu)
            for loop, uv, mv, fv_c in zip(
                f.loops,
                ((u0, v_uv0), (u1, v_uv0), (u1, v_uv1), (u0, v_uv1)),
                (m00, m10, m11, m01),
                (f00, f10, f11, f01),
            ):
                loop[uv_layer].uv = uv
                loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    # Cap both front throat ends of the thick hood arch so hood rims are 100% solid & closed!
    for end_iu, flip in ((0, True), (NH_U - 1, False)):
        ring_e = [hood_grid[s][end_iu] for s in range(NH_S)]
        if flip:
            ring_e.reverse()
        try:
            fc = bm.faces.new(ring_e)
            fc.smooth = False
            for loop in fc.loops:
                loop[uv_layer].uv = (0.512 if flip else 0.748, 0.300)
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)
        except ValueError:
            pass

    # -------------------------------------------------------------------------
    # E. SPLIT FRONT KANGAROO POCKETS (RAISED SLANTED OPENING + RIBBED WELT!)
    # -------------------------------------------------------------------------
    def build_kangaroo_pocket(side_sign: float):
        """
        Builds one half of the sculpted 3D Split Front Kangaroo Pocket (Left +X or Right -X):
          - Sits from top of bottom rib band (Z=0.870) to lower chest (Z=1.080)
          - Slanted diagonal outer hand-entry opening with thick 3D rolled ribbed welt lip!
          - Soft 3D hand-pouch pillowing (+7..10mm proud of torso) & recessed dark shadow lip!
          - Cloth weights matched directly to underlying torso so pouch moves 100% in sync!
        """
        nx_p, nz_p = 7, 7
        pouch_front = [[None] * (nx_p + 1) for _ in range(nz_p + 1)]
        pouch_back = [[None] * (nx_p + 1) for _ in range(nz_p + 1)]
        pouch_meta = [[None] * (nx_p + 1) for _ in range(nz_p + 1)]

        z_bot = RIB_TOP_Z + 0.002
        z_top = 1.082

        for iz in range(nz_p + 1):
            fv = iz / nz_p  # 0 = bottom at rib seam, 1 = top of pocket
            z_cur = lerp(z_bot, z_top, fv)
            # Inner edge stays neatly beside center zipper (or open front edge!)
            if not is_open:
                th_in = side_sign * 0.115
            else:
                th_in = side_sign * (open_hoodie_theta(z_cur) + 0.095)
            # Slanted kangaroo outer edge: wide at bottom, tapering inward along diagonal hand-entry slant!
            # Below fv=0.22 (bottom corner): straight outer edge; above fv=0.22: diagonal slanted opening!
            slant_t = sstep(0.18, 1.0, fv)
            th_out_abs = lerp(0.96 if not is_open else 1.24, 0.56 if not is_open else 0.88, slant_t)
            th_out = side_sign * th_out_abs

            for ix in range(nx_p + 1):
                fu = ix / nx_p  # 0 = inner zipper side, 1 = outer slanted hand-entry edge!
                th_cur = lerp(th_in, th_out, fu)

                # Soft sculpted kangaroo hand-pocket fullness + raised thick ribbed welt right along slanted opening!
                pillow = 0.0068 * math.sin(fu * math.pi * 0.92 + 0.15) * math.sin(fv * math.pi * 0.88 + 0.18)
                is_opening_lip = (fu >= 0.82) and (fv >= 0.16)
                welt_bump = 0.0038 * sstep(0.76, 1.0, fu) * sstep(0.14, 0.30, fv)
                extra_f = 0.0032 + pillow + welt_bump
                extra_b = 0.0005

                pf = hoodie_torso_point(ref, z_cur, th_cur, is_open, radial_extra=extra_f)
                pb = hoodie_torso_point(ref, z_cur, th_cur, is_open, radial_extra=extra_b)
                pouch_front[iz][ix] = bm.verts.new(pf)
                pouch_back[iz][ix] = bm.verts.new(pb)
                pouch_meta[iz][ix] = (th_cur, z_cur, is_opening_lip)

        # UV island: Split Kangaroo Pockets U=[0.368..0.552], V=[0.018..0.198]
        u_p0 = 0.368 if side_sign > 0 else 0.464
        u_p1 = 0.456 if side_sign > 0 else 0.552

        for iz in range(nz_p):
            for ix in range(nx_p):
                v00, v10 = pouch_front[iz][ix], pouch_front[iz][ix + 1]
                v11, v01 = pouch_front[iz + 1][ix + 1], pouch_front[iz + 1][ix]
                # Ensure outward winding for both +X (fu increases toward +theta) and -X (fu increases toward -theta)!
                if side_sign > 0:
                    verts_q = (v00, v10, v11, v01)
                    metas_q = (pouch_meta[iz][ix], pouch_meta[iz][ix + 1], pouch_meta[iz + 1][ix + 1], pouch_meta[iz + 1][ix])
                    uvs_q = (
                        (lerp(u_p0, u_p1, ix / nx_p), lerp(0.018, 0.198, iz / nz_p)),
                        (lerp(u_p0, u_p1, (ix + 1) / nx_p), lerp(0.018, 0.198, iz / nz_p)),
                        (lerp(u_p0, u_p1, (ix + 1) / nx_p), lerp(0.018, 0.198, (iz + 1) / nz_p)),
                        (lerp(u_p0, u_p1, ix / nx_p), lerp(0.018, 0.198, (iz + 1) / nz_p)),
                    )
                else:
                    verts_q = (v10, v00, v01, v11)
                    metas_q = (pouch_meta[iz][ix + 1], pouch_meta[iz][ix], pouch_meta[iz + 1][ix], pouch_meta[iz + 1][ix + 1])
                    uvs_q = (
                        (lerp(u_p0, u_p1, (ix + 1) / nx_p), lerp(0.018, 0.198, iz / nz_p)),
                        (lerp(u_p0, u_p1, ix / nx_p), lerp(0.018, 0.198, iz / nz_p)),
                        (lerp(u_p0, u_p1, ix / nx_p), lerp(0.018, 0.198, (iz + 1) / nz_p)),
                        (lerp(u_p0, u_p1, (ix + 1) / nx_p), lerp(0.018, 0.198, (iz + 1) / nz_p)),
                    )

                f = bm.faces.new(verts_q)
                f.smooth = True
                # Map outer slanted welt band (ix == nx_p - 1, iz >= 1) onto ribbed trim UV!
                is_welt_quad = (ix == nx_p - 1) and (iz >= 1)
                for loop, uv, meta in zip(f.loops, uvs_q, metas_q):
                    th, z, _ = meta
                    if is_welt_quad:
                        loop[uv_layer].uv = (lerp(0.020, 0.140, (z - z_bot) / (z_top - z_bot)), lerp(0.110, 0.145, ix / nx_p))
                    else:
                        loop[uv_layer].uv = uv
                    mv, fv_c = torso_cloth_weights(th, z, False)
                    loop[col_layer] = (fv_c, mv, 1.0, 1.0)

        # Perimeter bevel side walls (including thick recessed hand-pocket opening lip along ix = nx_p!)
        perim = (
            [(0, ix) for ix in range(nx_p)]
            + [(iz, nx_p) for iz in range(nz_p)]
            + [(nz_p, ix) for ix in range(nx_p, 0, -1)]
            + [(iz, 0) for iz in range(nz_p, 0, -1)]
        )
        perim_next = perim[1:] + [perim[0]]
        for (z0, x0), (z1, x1) in zip(perim, perim_next):
            if side_sign > 0:
                q = (pouch_back[z0][x0], pouch_back[z1][x1], pouch_front[z1][x1], pouch_front[z0][x0])
            else:
                q = (pouch_back[z1][x1], pouch_back[z0][x0], pouch_front[z0][x0], pouch_front[z1][x1])
            f = bm.faces.new(q)
            f.smooth = True
            th_m, z_m, _ = pouch_meta[z0][x0]
            mv, fv_c = torso_cloth_weights(th_m, z_m, False)
            # Darken inner hand-opening wall by mapping into pocket shadow strip!
            is_open_wall = (x0 == nx_p and x1 == nx_p and z0 >= 1)
            for loop in f.loops:
                if is_open_wall:
                    loop[uv_layer].uv = (u_p1 - 0.004, 0.024)
                else:
                    loop[uv_layer].uv = (lerp(u_p0, u_p1, x0 / nx_p), lerp(0.018, 0.198, z0 / nz_p))
                loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    build_kangaroo_pocket(+1.0)
    build_kangaroo_pocket(-1.0)

    # -------------------------------------------------------------------------
    # F. TRUE 3D METAL ZIPPER (TWILL TAPE + ALTERNATING 3D TEETH + SLIDER/PULL!)
    # -------------------------------------------------------------------------
    def build_zipper_tape_strip(z_start: float, z_end: float, side_sign: float, open_mode: bool):
        """Builds a raised beveled 3D woven twill zipper tape strip along a zipper edge."""
        nz_t = 34
        zs = np.linspace(z_start, z_end, nz_t)
        # 4 cross-section points: inner-under -> inner-top -> outer-top -> outer-under
        strip_rings = []
        strip_metas = []
        for z in zs:
            if not open_mode:
                th_v = closed_throat_v_theta(float(z))
                th_edge = side_sign * (th_v + 0.008)
                th_out = side_sign * (th_v + 0.056)
            else:
                th_o = open_hoodie_theta(float(z))
                th_edge = side_sign * (th_o - 0.005)
                th_out = side_sign * (th_o + 0.048)

            p_in_b = hoodie_torso_point(ref, float(z), th_edge, is_open, radial_extra=0.0002)
            p_in_t = hoodie_torso_point(ref, float(z), th_edge, is_open, radial_extra=0.0028)
            p_ou_t = hoodie_torso_point(ref, float(z), th_out, is_open, radial_extra=0.0024)
            p_ou_b = hoodie_torso_point(ref, float(z), th_out, is_open, radial_extra=0.0001)
            strip_rings.append([bm.verts.new(p) for p in (p_in_b, p_in_t, p_ou_t, p_ou_b)])
            strip_metas.append((th_edge, float(z)))

        for iz in range(nz_t - 1):
            r0, r1 = strip_rings[iz], strip_rings[iz + 1]
            v0 = lerp(0.018, 0.198, iz / (nz_t - 1))
            v1 = lerp(0.018, 0.198, (iz + 1) / (nz_t - 1))
            th_m, z_m = strip_metas[iz]
            mv, fv_c = torso_cloth_weights(th_m, z_m, False)
            for k in range(3):
                if side_sign > 0:
                    q = (r0[k], r0[k + 1], r1[k + 1], r1[k])
                else:
                    q = (r0[k + 1], r0[k], r1[k], r1[k + 1])
                f = bm.faces.new(q)
                f.smooth = True
                u0 = lerp(0.574, 0.644, k / 3.0)
                u1 = lerp(0.574, 0.644, (k + 1) / 3.0)
                for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    loop[uv_layer].uv = uv
                    loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    def build_zipper_slider_and_pull(z_pos: float, th_pos: float, is_open_bottom: bool):
        """
        Builds a sculpted 3D chunky metal zipper slider body, U-bridge arch, and hanging
        beveled metal pull tab!
        """
        p_base = hoodie_torso_point(ref, z_pos, th_pos, is_open, radial_extra=0.0048)
        n_out = Vector((math.sin(th_pos), -math.cos(th_pos), 0.04)).normalized()
        ax_up = Vector((0.0, 0.0, 1.0))
        ax_side = ax_up.cross(n_out).normalized()
        ax_up = n_out.cross(ax_side).normalized()

        mv, fv_c = torso_cloth_weights(th_pos, z_pos, False)
        col_s = (fv_c, mv, 1.0, 1.0)
        uv_slider = (0.914, 0.984, 0.724, 0.830)

        # 1) Slider body main crown (tapered chunky metal housing: 10.5mm wide x 14mm tall x 5.5mm proud)
        add_beveled_box(
            bm, uv_layer, col_layer,
            center=p_base + n_out * 0.0022,
            ax_x=ax_side, ax_y=ax_up, ax_z=n_out,
            hx=0.0054, hy=0.0072, hz=0.0026,
            uv_rect=uv_slider, col_rgba=col_s, bevel_top=0.76,
        )
        # 2) Slider crown bridge loop holding the pull tab
        add_beveled_box(
            bm, uv_layer, col_layer,
            center=p_base + n_out * 0.0054 + ax_up * 0.0012,
            ax_x=ax_side, ax_y=ax_up, ax_z=n_out,
            hx=0.0022, hy=0.0044, hz=0.0018,
            uv_rect=uv_slider, col_rgba=col_s, bevel_top=0.80,
        )
        # 3) Hinged Metallic Pull Tab hanging naturally forward-down (~24mm long, angled out 16 deg!)
        pull_dir = (-ax_up * 0.95 + n_out * 0.30).normalized()
        pull_nrm = ax_side.cross(pull_dir).normalized()
        # Ensure pull_nrm points outward
        if pull_nrm.dot(n_out) < 0:
            pull_nrm = -pull_nrm
        p_pull_top = p_base + n_out * 0.0064 - ax_up * 0.0015
        # Upper neck of pull tab
        add_beveled_box(
            bm, uv_layer, col_layer,
            center=p_pull_top + pull_dir * 0.0055,
            ax_x=ax_side, ax_y=pull_dir, ax_z=pull_nrm,
            hx=0.0034, hy=0.0052, hz=0.0012,
            uv_rect=uv_slider, col_rgba=col_s, bevel_top=0.84,
        )
        # Wider ergonomic grip paddle at lower half of pull tab
        add_beveled_box(
            bm, uv_layer, col_layer,
            center=p_pull_top + pull_dir * 0.0165,
            ax_x=ax_side, ax_y=pull_dir, ax_z=pull_nrm,
            hx=0.0048, hy=0.0085, hz=0.0015,
            uv_rect=uv_slider, col_rgba=col_s, bevel_top=0.82,
        )

    uv_teeth = (0.914, 0.984, 0.514, 0.706)
    uv_box = (0.914, 0.984, 0.724, 0.830)

    if not is_open:
        # Closed Hoodie: Left & Right zipper tape strips + alternating interlocked 3D metal teeth up to ZIP_UNZIP_Z
        # + separated teeth along the ~4cm unzipped throat V + slider/pull at ZIP_UNZIP_Z + retainer box at bottom!
        build_zipper_tape_strip(HEM_Z_BASE + 0.004, 1.404, +1.0, open_mode=False)
        build_zipper_tape_strip(HEM_Z_BASE + 0.004, 1.404, -1.0, open_mode=False)

        # Alternating interlocking 3D metal teeth from bottom retainer (0.818) to slider (ZIP_UNZIP_Z)
        z_teeth = np.arange(HEM_Z_BASE + 0.014, ZIP_UNZIP_Z - 0.003, 0.0068)
        for idx_t, zt in enumerate(z_teeth):
            side_t = +1.0 if (idx_t % 2 == 0) else -1.0
            th_t = side_t * 0.0085  # alternating left/right interlocking teeth!
            p_t = hoodie_torso_point(ref, float(zt), th_t, False, radial_extra=0.0038)
            n_t = Vector((math.sin(th_t), -math.cos(th_t), 0.03)).normalized()
            ax_u = Vector((0.0, 0.0, 1.0))
            ax_s = ax_u.cross(n_t).normalized()
            ax_u = n_t.cross(ax_s).normalized()
            mv, fv_c = torso_cloth_weights(th_t, float(zt), False)
            add_beveled_box(
                bm, uv_layer, col_layer,
                center=p_t, ax_x=ax_s, ax_y=ax_u, ax_z=n_t,
                hx=0.0030, hy=0.0018, hz=0.0019,
                uv_rect=uv_teeth, col_rgba=(fv_c, mv, 1.0, 1.0), bevel_top=0.72,
            )

        # Separated exposed metal teeth along the ~4cm unzipped throat V-notch!
        for zt in np.arange(ZIP_UNZIP_Z + 0.008, 1.402, 0.0072):
            th_v = closed_throat_v_theta(float(zt))
            for side_t in (+1.0, -1.0):
                th_t = side_t * (th_v + 0.009)
                p_t = hoodie_torso_point(ref, float(zt), th_t, False, radial_extra=0.0038)
                n_t = Vector((math.sin(th_t), -math.cos(th_t), 0.04)).normalized()
                ax_u = Vector((0.0, 0.0, 1.0))
                ax_s = ax_u.cross(n_t).normalized()
                ax_u = n_t.cross(ax_s).normalized()
                add_beveled_box(
                    bm, uv_layer, col_layer,
                    center=p_t, ax_x=ax_s, ax_y=ax_u, ax_z=n_t,
                    hx=0.0026, hy=0.0018, hz=0.0018,
                    uv_rect=uv_teeth, col_rgba=(0.0, 0.0, 1.0, 1.0), bevel_top=0.72,
                )

        # 3D Metal Slider + Pull Tab right at unzip point (~4cm below throat!)
        build_zipper_slider_and_pull(ZIP_UNZIP_Z, 0.0, is_open_bottom=False)

        # 3D Metal Bottom Retainer Box right at bottom rib hem
        p_ret = hoodie_torso_point(ref, HEM_Z_BASE + 0.008, 0.0, False, radial_extra=0.0044)
        mv, fv_c = torso_cloth_weights(0.0, HEM_Z_BASE + 0.008, False)
        add_beveled_box(
            bm, uv_layer, col_layer,
            center=p_ret, ax_x=Vector((1.0, 0.0, 0.0)), ax_y=Vector((0.0, 0.0, 1.0)), ax_z=Vector((0.0, -1.0, 0.0)),
            hx=0.0052, hy=0.0058, hz=0.0024,
            uv_rect=uv_box, col_rgba=(fv_c, mv, 1.0, 1.0), bevel_top=0.80,
        )
    else:
        # Open Hoodie: Raised tape + EXPOSED 3D metal zipper teeth tracks on BOTH parted front edges!
        build_zipper_tape_strip(HEM_Z_BASE + 0.004, 1.396, +1.0, open_mode=True)
        build_zipper_tape_strip(HEM_Z_BASE + 0.004, 1.396, -1.0, open_mode=True)

        z_teeth_o = np.arange(HEM_Z_BASE + 0.016, 1.392, 0.0082)
        for side_t in (+1.0, -1.0):
            for zt in z_teeth_o:
                th_t = side_t * (open_hoodie_theta(float(zt)) - 0.006)
                p_t = hoodie_torso_point(ref, float(zt), th_t, True, radial_extra=0.0036)
                n_t = Vector((math.sin(th_t), -math.cos(th_t), 0.03)).normalized()
                ax_u = Vector((0.0, 0.0, 1.0))
                ax_s = ax_u.cross(n_t).normalized()
                ax_u = n_t.cross(ax_s).normalized()
                mv, fv_c = torso_cloth_weights(th_t, float(zt), False)
                add_beveled_box(
                    bm, uv_layer, col_layer,
                    center=p_t, ax_x=ax_s, ax_y=ax_u, ax_z=n_t,
                    hx=0.0028, hy=0.0020, hz=0.0019,
                    uv_rect=uv_teeth, col_rgba=(fv_c, mv, 1.0, 1.0), bevel_top=0.72,
                )

        # Bottom Metal Slider + Pull Tab + Retainer Box on Wearer's Right (-X) open edge
        th_r_bot = -open_hoodie_theta(HEM_Z_BASE + 0.022) + 0.004
        build_zipper_slider_and_pull(HEM_Z_BASE + 0.024, th_r_bot, is_open_bottom=True)
        p_box = hoodie_torso_point(ref, HEM_Z_BASE + 0.009, th_r_bot, True, radial_extra=0.0042)
        n_b = Vector((math.sin(th_r_bot), -math.cos(th_r_bot), 0.0)).normalized()
        ax_sb = Vector((0.0, 0.0, 1.0)).cross(n_b).normalized()
        mv, fv_c = torso_cloth_weights(th_r_bot, HEM_Z_BASE + 0.009, False)
        add_beveled_box(
            bm, uv_layer, col_layer,
            center=p_box, ax_x=ax_sb, ax_y=Vector((0.0, 0.0, 1.0)), ax_z=n_b,
            hx=0.0042, hy=0.0055, hz=0.0024,
            uv_rect=uv_box, col_rgba=(fv_c, mv, 1.0, 1.0), bevel_top=0.80,
        )
        # Bottom Metal Insertion Pin on Wearer's Left (+X) open edge
        th_l_bot = open_hoodie_theta(HEM_Z_BASE + 0.010) - 0.004
        p_pin = hoodie_torso_point(ref, HEM_Z_BASE + 0.010, th_l_bot, True, radial_extra=0.0038)
        n_p = Vector((math.sin(th_l_bot), -math.cos(th_l_bot), 0.0)).normalized()
        ax_sp = Vector((0.0, 0.0, 1.0)).cross(n_p).normalized()
        mv_l, fv_l = torso_cloth_weights(th_l_bot, HEM_Z_BASE + 0.010, False)
        add_beveled_box(
            bm, uv_layer, col_layer,
            center=p_pin, ax_x=ax_sp, ax_y=Vector((0.0, 0.0, 1.0)), ax_z=n_p,
            hx=0.0024, hy=0.0068, hz=0.0020,
            uv_rect=uv_box, col_rgba=(fv_l, mv_l, 1.0, 1.0), bevel_top=0.82,
        )

    # -------------------------------------------------------------------------
    # G. TWO 3D METAL GROMMET EYELETS + BRAIDED DRAWSTRINGS ('BAENDEL') + AGLETS!
    # -------------------------------------------------------------------------
    for side_s in (+1.0, -1.0):
        # Seat 24-segment 3D metal grommet PROUDLY on the outer front face of the hood throat rim!
        g_off = max(2, int(round(0.055 * (NH_U - 1))))
        iu_g = g_off if side_s > 0 else (NH_U - 1 - g_off)
        # Find the most-forward outer vertex on the front throat hood channel (is_idx in 3..12)
        front_cands = [hood_grid[s][iu_g].co for s in range(3, min(13, NH_S))]
        p_hood_front = min(front_cands, key=lambda v: v.y).copy()
        th_g = side_s * (0.48 if is_open else 0.24)
        z_g = clamp(p_hood_front.z, 1.392, 1.416)
        p_chest_ref = hoodie_torso_point(ref, z_g, th_g, is_open, radial_extra=0.004)
        n_g = Vector((math.sin(th_g) * 0.94, -math.cos(th_g) * 0.94, 0.16)).normalized()
        t_g = Vector((math.cos(th_g), math.sin(th_g), 0.0)).normalized()
        # Seat strictly forward of BOTH hood rim & chest surface so gleaming metal eyelet ring is 100% visible!
        p_g_base = Vector((
            lerp(p_chest_ref.x, p_hood_front.x, 0.55),
            min(p_hood_front.y, p_chest_ref.y) - 0.0045,
            z_g,
        ))

        # 24-segment 3D Metal Grommet Eyelet (pinned at throat!)
        add_metal_grommet(
            bm, uv_layer, col_layer,
            center=p_g_base, normal=n_g, tangent_u=t_g,
            r_outer=0.0078, r_inner=0.0036, height=0.0035,
            segs=24, col_rgba=(0.0, 0.0, 1.0, 1.0),
        )

        # Organic hanging 3D Braided Cotton Drawstring ('Baendel') emerging FROM INSIDE grommet!
        hang_len = 0.180 if side_s > 0 else 0.196
        n_st = 16
        path_pts = []
        radii = []
        for k in range(n_st):
            t = k / (n_st - 1)
            z_k = p_g_base.z - hang_len * (t ** 1.08)
            sway_x = side_s * (0.011 * math.sin(t * math.pi * 0.85) + (0.005 if side_s > 0 else -0.004) * math.sin(t * math.pi * 1.9))
            th_k = th_g + sway_x / 0.145
            if not is_open:
                p_surf = hoodie_torso_point(ref, z_k, th_k, False, radial_extra=0.0)
                chest_y = p_surf.y - 0.0125
            else:
                p_surf = hoodie_torso_point(ref, z_k, side_s * (open_hoodie_theta(z_k) + 0.06), True, radial_extra=0.0)
                chest_y = p_surf.y - 0.0120

            if k == 0:
                pk = p_g_base + n_g * 0.0005  # anchored cleanly inside center of gleaming metal grommet!
            elif k == 1:
                pk = p_g_base + n_g * 0.0085 + Vector((0.0, 0.0, -0.0075))
            else:
                out_arc = 0.0085 * math.sin(t * math.pi)
                x_k = lerp(p_g_base.x, p_surf.x * 0.94 + sway_x, sstep(0.05, 0.85, t))
                y_k = lerp(p_g_base.y - 0.007, chest_y, sstep(0.05, 0.35, t)) - out_arc * 0.45
                pk = Vector((x_k, y_k, z_k))
            path_pts.append(pk)
            radii.append(0.0030 if k > 0 else 0.0026)

        add_braided_drawstring(
            bm, uv_layer, col_layer,
            path_pts=path_pts, radii=radii,
            segs=24, aglet_len=0.020, side_sign=side_s,
        )

    # -------------------------------------------------------------------------
    # H. FITTED CREW-NECK UNDERSHIRT (MERGED SINGLE-MATERIAL MESH FOR Open!)
    # -------------------------------------------------------------------------
    if is_open:
        NT_U = 48
        NT_V = 22
        tee_verts = [[None] * NT_U for _ in range(NT_V)]
        tee_thetas = [math.atan2(math.sin(2.0 * math.pi * i / NT_U), math.cos(2.0 * math.pi * i / NT_U)) for i in range(NT_U)]
        tee_zs = [[0.0] * NT_U for _ in range(NT_V)]

        for iv in range(NT_V):
            fv = iv / (NT_V - 1)
            for iu in range(NT_U):
                th = tee_thetas[iu]
                c = math.cos(th)
                z_lo = 0.874
                z_hi = 1.442 - 0.056 * (max(0.0, c) ** 1.45)
                z = lerp(z_lo, z_hi, fv)
                tee_zs[iv][iu] = z

                r_body = ref.sample_torso_r(z, th, mode="full")
                ease = 0.009 + 0.003 * sstep(1.15, 0.90, z)
                neck_t = sstep(1.375, 1.442, z)
                r_neck = lerp(0.068, 0.073, 0.5 * (1.0 - c))
                r = lerp(r_body + ease, r_neck, neck_t ** 1.4)
                if iv >= NT_V - 3:
                    r += 0.0026 * math.sin(((iv - (NT_V - 3)) / 2.0) * math.pi * 0.75 + 0.3)

                pt = Vector((r * math.sin(th), ref.torso_cy - r * math.cos(th), z))
                pt = ref.push_outside_refs(pt, min_body=0.007, min_pants=0.006, min_bust=0.0055)
                tee_verts[iv][iu] = bm.verts.new(pt)

        # Smooth rounded 2-step crew-neck rib collar inner rim + subtle bottom hem return
        tee_col_mid, tee_col_in = [], []
        for iu in range(NT_U):
            p_top = tee_verts[NT_V - 1][iu].co
            rad = Vector((p_top.x, p_top.y - ref.torso_cy, 0.0)).normalized()
            tee_col_mid.append(bm.verts.new(p_top - rad * 0.0018 + Vector((0.0, 0.0, 0.0012))))
            tee_col_in.append(bm.verts.new(p_top - rad * 0.0042 + Vector((0.0, 0.0, -0.0085))))

        for iv in range(NT_V - 1):
            for iu in range(NT_U):
                iu1 = (iu + 1) % NT_U
                f = bm.faces.new((tee_verts[iv][iu], tee_verts[iv][iu1], tee_verts[iv + 1][iu1], tee_verts[iv + 1][iu]))
                f.smooth = True
                u0 = lerp(0.774, 0.986, iu / NT_U)
                u1 = lerp(0.774, 0.986, (iu + 1) / NT_U)
                v0 = lerp(0.018, 0.486, iv / (NT_V - 1))
                v1 = lerp(0.018, 0.486, (iv + 1) / (NT_V - 1))
                for loop, uv, z_v in zip(
                    f.loops,
                    ((u0, v0), (u1, v0), (u1, v1), (u0, v1)),
                    (tee_zs[iv][iu], tee_zs[iv][iu1], tee_zs[iv + 1][iu1], tee_zs[iv + 1][iu]),
                ):
                    loop[uv_layer].uv = uv
                    mv, fv_c = torso_cloth_weights(tee_thetas[iu], z_v, is_undershirt=True)
                    # B = 0.0 explicitly tags inner undershirt!
                    loop[col_layer] = (fv_c, mv, 0.0, 1.0)

        for r_a, r_b in ((tee_verts[NT_V - 1], tee_col_mid), (tee_col_mid, tee_col_in)):
            for iu in range(NT_U):
                iu1 = (iu + 1) % NT_U
                f = bm.faces.new((r_a[iu], r_a[iu1], r_b[iu1], r_b[iu]))
                f.smooth = True
                u0 = lerp(0.774, 0.986, iu / NT_U)
                u1 = lerp(0.774, 0.986, (iu + 1) / NT_U)
                for loop, uv in zip(f.loops, ((u0, 0.480), (u1, 0.480), (u1, 0.485), (u0, 0.485))):
                    loop[uv_layer].uv = uv
                    loop[col_layer] = (0.0, 0.0, 0.0, 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# =============================================================================
# 4. SKINNING, UNITY SPLIT VERTEX METRICS & FBX EXPORT
# =============================================================================
def assign_smooth_skin_weights(mesh_obj, ref: CharacterRef, arm_obj):
    me = mesh_obj.data
    valid_bones = set(arm_obj.data.bones.keys())
    allowed_bones = {
        "mixamorig:Hips", "mixamorig:Spine", "mixamorig:Spine1", "mixamorig:Spine2", "mixamorig:Neck",
        "mixamorig:LeftShoulder", "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
        "mixamorig:RightShoulder", "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand",
        "mixamorig:LeftUpLeg", "mixamorig:RightUpLeg",
    } & valid_bones

    vg_map = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in sorted(allowed_bones)}
    mw = mesh_obj.matrix_world
    n_v = len(me.vertices)
    vert_weights = [{} for _ in range(n_v)]

    for i, v in enumerate(me.vertices):
        p = mw @ v.co
        hits = ref.body_kd.find_n(p, 8)
        acc = {}
        w_sum = 0.0
        for (_, idx, dist) in hits:
            inv = 1.0 / ((dist + 0.008) ** 2)
            for bn, bw in ref.body_weights[idx].items():
                if bn in allowed_bones:
                    acc[bn] = acc.get(bn, 0.0) + bw * inv
                    w_sum += bw * inv

        if not acc or w_sum < 1e-6:
            acc = {"mixamorig:Spine2": 1.0}
        else:
            for bn in acc:
                acc[bn] /= w_sum

        # 1) Hood & Neck collar ONLY (never override shoulder cap |X| > 0.115 so shoulders deform with Arm/Shoulder!)
        if p.y > 0.125 and p.z > 1.22 and abs(p.x) < 0.175:
            # Back hood pouch follows Spine2 smoothly with gentle Neck touch near nape!
            t_nk = 0.14 * sstep(1.38, 1.49, p.z)
            acc = {"mixamorig:Spine2": 1.0 - t_nk, "mixamorig:Neck": t_nk}
        elif p.z > 1.415 and abs(p.x) < 0.105:
            t_nk = 0.42 * sstep(1.415, 1.49, p.z)
            acc = {"mixamorig:Spine2": 1.0 - t_nk, "mixamorig:Neck": t_nk}
        elif p.z > 1.425 and 0.105 <= abs(p.x) <= 0.190:
            # Inner trapezius/top-shoulder cap: shift excess LeftArm/RightArm weight to Shoulder/Spine2
            # to match Matt_Bust & SM_Body_01 top-shoulder deformation when arms drop in standing/BMX poses!
            side = "Left" if p.x > 0 else "Right"
            arm_bn = f"mixamorig:{side}Arm"
            sh_bn = f"mixamorig:{side}Shoulder"
            arm_w = acc.get(arm_bn, 0.0)
            damp = 0.65 * (1.0 - sstep(0.115, 0.188, abs(p.x)))
            if arm_w > 0.0 and damp > 0.0:
                shift = arm_w * damp
                acc[arm_bn] = arm_w - shift
                acc[sh_bn] = acc.get(sh_bn, 0.0) + shift * 0.65
                acc["mixamorig:Spine2"] = acc.get("mixamorig:Spine2", 0.0) + shift * 0.35

        # 2) Hanging drawstrings in front of upper chest (Y < -0.10, |X| < 0.15, Z in [1.18..1.42]):
        #    weight cleanly to Spine2/Spine1 so they stay smooth before Unity Cloth swings them!
        if p.y < -0.115 and abs(p.x) < 0.15 and 1.18 <= p.z <= 1.43:
            t_sp = sstep(1.18, 1.35, p.z)
            acc = {"mixamorig:Spine2": lerp(0.55, 0.92, t_sp), "mixamorig:Spine1": lerp(0.45, 0.08, t_sp)}

        # 3) Lower oversized hoodie hem (Z < 0.96, |X| < 0.28): anchor cleanly to Hips (zero crotch tear!)
        if p.z < 0.96 and abs(p.x) < 0.28:
            leg_w = acc.pop("mixamorig:LeftUpLeg", 0.0) + acc.pop("mixamorig:RightUpLeg", 0.0)
            if leg_w > 0.0:
                acc["mixamorig:Hips"] = acc.get("mixamorig:Hips", 0.0) + leg_w * 0.92
                if p.x > 0.03:
                    acc["mixamorig:LeftUpLeg"] = leg_w * 0.08
                elif p.x < -0.03:
                    acc["mixamorig:RightUpLeg"] = leg_w * 0.08

        # 4) Outer wrist cuffs (|X| > 0.61): clean ForeArm -> Hand blend (never fingers!)
        if abs(p.x) > 0.61 and p.z > 1.24:
            side = "Left" if p.x > 0 else "Right"
            t_h = sstep(0.635, 0.695, abs(p.x))
            acc = {f"mixamorig:{side}ForeArm": 1.0 - 0.35 * t_h, f"mixamorig:{side}Hand": 0.35 * t_h}

        tot = sum(acc.values())
        top4 = sorted(((k, val / tot) for k, val in acc.items() if val / tot > 0.005), key=lambda kv: kv[1], reverse=True)[:4]
        s4 = sum(w for _, w in top4)
        vert_weights[i] = {k: w / s4 for k, w in top4}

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
            acc = {k: val * 0.58 for k, val in vert_weights[i].items()}
            inv_n = 0.42 / len(adj[i])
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
    """Computes exact Blender verts, triangles, estimated Unity split verts, skinning & cloth stats."""
    me = obj.data
    me.calc_loop_triangles()
    mw = obj.matrix_world

    # Exact Unity split vertex count estimate: unique (vert_idx, rounded_uv, rounded_normal) across loops
    uv_data = me.uv_layers.active.data
    col_attr = me.color_attributes.get("Col") or me.color_attributes[0]
    split_keys = set()
    for poly in me.polygons:
        for li in poly.loop_indices:
            lp = me.loops[li]
            uv = uv_data[li].uv
            nrm = lp.normal if poly.use_smooth else poly.normal
            key = (
                lp.vertex_index,
                round(uv.x, 4), round(uv.y, 4),
                round(nrm.x, 3), round(nrm.y, 3), round(nrm.z, 3),
            )
            split_keys.add(key)

    pts = np.array([list(mw @ v.co) for v in me.vertices], dtype=np.float32)

    # Skinning audit: max weights/vert, unskinned count
    unskinned = 0
    max_w_per_v = 0
    for v in me.vertices:
        nz = [g.weight for g in v.groups if g.weight > 1e-4]
        if not nz:
            unskinned += 1
        if len(nz) > max_w_per_v:
            max_w_per_v = len(nz)

    # Cloth vertex color stats (R=flutter, G=motion, B=layer)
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
                "mid_25_55_pct": round(float(np.mean((g_ch >= 0.25) & (g_ch <= 0.55)) * 100.0), 1),
                "high_65_plus_pct": round(float(np.mean(g_ch >= 0.65) * 100.0), 1),
                "high_80_plus_pct": round(float(np.mean(g_ch >= 0.80) * 100.0), 1),
            },
            "B_layer": {
                "hoodie_pct": round(float(np.mean(b_ch >= 0.5) * 100.0), 1),
                "undershirt_pct": round(float(np.mean(b_ch < 0.5) * 100.0), 1),
            },
        },
    }


def export_skinned_hoodie(ref: CharacterRef, is_open: bool, out_fbx: str, mesh_name: str) -> dict:
    bm = build_zip_hoodie_mesh(ref, is_open=is_open)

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

    # Assign 1 single clean material slot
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
    assign_smooth_skin_weights(obj, ref, arm)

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
# 5. HEAVYWEIGHT BRUSHED COTTON FLEECE PBR TEXTURE SYNTHESIZER
# =============================================================================
def build_all_textures():
    """
    Generates all 10 PBR maps for LuukeZipHoodiePack:
      - 6 Albedos (1024x1024 sRGB RGB):
          hoodie_closed_{black,grey,green}_alb.png
          hoodie_open_{black,grey,green}_alb.png
      - 2 Normals (512x512 OpenGL +Y RGB):
          hoodie_closed_nrm.png, hoodie_open_nrm.png
      - 2 HDRP MaskMaps (256x256 RGBA, R=Metallic, G=AO, B=0, A=Smoothness):
          hoodie_closed_mask.png, hoodie_open_mask.png
    """
    print("\n=== Generating Heavyweight Fleece Hoodie PBR Textures (6 Albedos + 2 Normal/Mask Sets) ===")
    res = 1024
    yy_px, xx_px = np.mgrid[0:res, 0:res].astype(np.float32)
    U = xx_px / (res - 1.0)
    V = 1.0 - yy_px / (res - 1.0)

    # UV Region Masks matching our exact Tailor Atlas:
    is_metal = (U >= 0.905) & (V >= 0.500)
    is_zip_teeth = is_metal & (V <= 0.715)
    is_slider = is_metal & (V > 0.715) & (V <= 0.840)
    is_grommet = is_metal & (V > 0.840) & (V <= 0.920)
    is_aglet = is_metal & (V > 0.920)

    is_tee = (U >= 0.764) & (V <= 0.495)
    is_rib = (U <= 0.356) & (V <= 0.210)
    is_pocket = (U >= 0.360) & (U <= 0.562) & (V <= 0.210)
    is_tape = (U >= 0.565) & (U <= 0.654) & (V <= 0.210)
    is_cord = (U >= 0.655) & (U <= 0.760) & (V <= 0.210)
    is_hood_in = (U >= 0.500) & (U <= 0.760) & (V >= 0.388) & (V <= 0.495)

    # Procedural fabric micro-textures
    # 1) Heavyweight brushed cotton fleece knit (fine vertical wales + soft brushed nap)
    fleece_macro = periodic_fbm(res, [(16, 16), (48, 48)], [0.55, 0.45], seed=101)
    fleece_micro = periodic_fbm(res, [(128, 128), (256, 256)], [0.50, 0.50], seed=202)
    fleece_wales = 0.5 + 0.5 * np.sin(U * 1850.0 + fleece_macro * 2.5)
    fleece_h = 0.36 * fleece_wales + 0.44 * fleece_micro + 0.20 * fleece_macro

    # 2) Authentic speckled athletic heather grey marl (CRISP full-res 1024px knit slub flecks, ZERO blockiness!)
    heather_base = periodic_fbm(res, [(64, 32), (160, 80), (320, 224)], [0.32, 0.38, 0.30], seed=303)
    rng_h = np.random.default_rng(404)
    # Full 1024x1024 yarn speckles stretched subtly horizontally along fine knit courses (authentic jersey marl!)
    speck_raw = rng_h.random((res, res), dtype=np.float32)
    speck_slub = (
        0.44 * speck_raw
        + 0.28 * np.roll(speck_raw, 1, axis=1)
        + 0.18 * np.roll(speck_raw, -1, axis=1)
        + 0.10 * np.roll(speck_raw, 2, axis=1)
    )
    heather_dark_fleck = np.clip((0.36 - speck_slub) / 0.18, 0.0, 1.0)
    heather_light_fleck = np.clip((speck_slub - 0.64) / 0.18, 0.0, 1.0)

    # 3) Crisp 2x2 Rib Knit pattern (bold vertical rib ridges for bottom hem & wrist cuffs!)
    rib_wave = np.sin(U * 760.0)
    rib_ridge = np.clip(0.5 + 0.5 * rib_wave, 0.0, 1.0)
    rib_ridge = rib_ridge ** 0.75
    rib_knit_v = 0.5 + 0.5 * np.sin(V * 1400.0)
    rib_h = 0.72 * rib_ridge + 0.16 * rib_knit_v + 0.12 * fleece_micro

    # 4) Braided Cotton Drawstring Cord (chevron herringbone diagonal braid!)
    cord_u_loc = (U - 0.660) / 0.095
    cord_v_loc = (V - 0.015) / 0.185
    braid_a = np.sin((cord_u_loc * 26.0 + cord_v_loc * 115.0) * math.pi)
    braid_b = np.sin((-cord_u_loc * 26.0 + cord_v_loc * 115.0) * math.pi)
    braid_h = clamp01(0.5 + 0.35 * np.maximum(braid_a, braid_b) + 0.15 * fleece_micro)

    # 5) Woven Herringbone Zipper Twill Tape
    tape_u_loc = (U - 0.570) / 0.078
    tape_v_loc = (V - 0.015) / 0.185
    tape_twill = 0.5 + 0.5 * np.sin((np.abs(tape_u_loc - 0.5) * 48.0 + tape_v_loc * 210.0) * math.pi)
    tape_h = 0.65 * tape_twill + 0.35 * fleece_micro

    # 6) Undershirt fine cotton jersey + crew-neck rib band
    tee_fbm = periodic_fbm(res, [(48, 48), (128, 128)], [0.55, 0.45], seed=505)
    tee_rib = 0.5 + 0.5 * np.sin(U * 1450.0)
    is_tee_collar = is_tee & (V >= 0.445)
    tee_col_groove = 0.5 + 0.5 * np.sin(U * 980.0)

    # 7) Metal Hardware micro-brushed satin texture
    metal_brush = periodic_fbm(res, [(16, 256), (32, 512)], [0.6, 0.4], seed=606)
    # Zipper tooth bevel groove modulation in V
    teeth_ridge = 0.5 + 0.5 * np.sin(V * 320.0)
    # Slider grip lines
    slider_grip = 0.5 + 0.5 * np.sin(V * 460.0) * (np.abs(U - 0.949) < 0.022).astype(np.float32)

    COLORWAYS = {
        "black": {
            "fleece_rgb": (0.064, 0.067, 0.074),   # Rich streetwear heavyweight carbon-black fleece
            "rib_rgb":    (0.056, 0.059, 0.065),
            "lining_rgb": (0.048, 0.050, 0.056),
            "tape_rgb":   (0.052, 0.055, 0.060),
            "cord_rgb":   (0.075, 0.078, 0.086),   # Matching braided black cotton drawstring
            "metal_rgb":  (0.72, 0.74, 0.78),      # Crisp brushed satin-nickel zipper, grommets & aglets
            "tee_rgb":    (0.925, 0.918, 0.895),   # Crisp off-white tee under Open Black!
            "is_heather": False,
        },
        "grey": {
            "fleece_rgb": (0.585, 0.600, 0.620),   # Authentic speckled athletic heather grey!
            "rib_rgb":    (0.545, 0.560, 0.582),
            "lining_rgb": (0.500, 0.515, 0.535),
            "tape_rgb":   (0.460, 0.472, 0.490),
            "cord_rgb":   (0.870, 0.865, 0.845),   # Classic off-white/natural cotton hoodie drawstrings!
            "metal_rgb":  (0.78, 0.80, 0.83),      # Clean satin-nickel silver hardware
            "tee_rgb":    (0.145, 0.155, 0.172),   # Dark charcoal tee under Open Grey!
            "is_heather": True,
        },
        "green": {
            "fleece_rgb": (0.125, 0.215, 0.150),   # Deep skate forest/olive green heavyweight fleece
            "rib_rgb":    (0.110, 0.192, 0.132),
            "lining_rgb": (0.095, 0.165, 0.115),
            "tape_rgb":   (0.100, 0.170, 0.122),
            "cord_rgb":   (0.148, 0.232, 0.165),   # Matching forest-olive braided cotton drawstring
            "metal_rgb":  (0.74, 0.76, 0.79),      # Brushed antique steel/silver zipper & aglets
            "tee_rgb":    (0.145, 0.155, 0.172),   # Dark charcoal tee under Open Green!
            "is_heather": False,
        },
    }

    # Build all 6 Albedo maps (Closed & Open x Black/Grey/Green)
    for cut_name, is_open in (("closed", False), ("open", True)):
        for key, spec in COLORWAYS.items():
            base = np.array(spec["fleece_rgb"], dtype=np.float32)[None, None, :]
            if spec["is_heather"]:
                # Genuine speckled athletic heather grey marl!
                heather_mod = (
                    0.90
                    + 0.18 * heather_base
                    - 0.16 * heather_dark_fleck
                    + 0.11 * heather_light_fleck
                    + 0.04 * fleece_wales
                )
                col = np.clip(base * heather_mod[..., None], 0.0, 1.0)
                # Subtle warm/cool thread color depth in dark charcoal flecks
                col -= heather_dark_fleck[..., None] * np.array([0.055, 0.052, 0.048], dtype=np.float32)
                col = clamp01(col)
            else:
                fleece_mod = 0.90 + 0.14 * fleece_macro + 0.06 * fleece_micro + 0.03 * fleece_wales
                col = clamp01(base * fleece_mod[..., None])

            # 2x2 Rib Knit island (bottom waistband + cuffs + pocket welt)
            rib_base = np.array(spec["rib_rgb"], dtype=np.float32)[None, None, :]
            rib_mod = (0.84 + 0.24 * rib_ridge + 0.06 * fleece_micro)
            if spec["is_heather"]:
                rib_mod = rib_mod * (0.94 + 0.10 * heather_base - 0.10 * heather_dark_fleck)
            rib_col = clamp01(rib_base * rib_mod[..., None])
            col = np.where(is_rib[..., None], rib_col, col)

            # Inner hood lining (slightly deeper cosy jersey/fleece tone)
            lin_base = np.array(spec["lining_rgb"], dtype=np.float32)[None, None, :]
            lin_col = clamp01(lin_base * (0.90 + 0.15 * fleece_micro)[..., None])
            if spec["is_heather"]:
                lin_col = clamp01(lin_col * (0.93 + 0.12 * heather_base - 0.10 * heather_dark_fleck)[..., None])
            col = np.where(is_hood_in[..., None], lin_col, col)

            # Pocket subtle shadow border & stitched top/inner seam
            pock_edge = is_pocket & (
                (np.abs(V - 0.192) < 0.004) | (np.abs(U - 0.373) < 0.003) | (np.abs(U - 0.469) < 0.003)
            )
            col[pock_edge] *= 0.82
            # Dark shadow crease inside outer slanted hand-entry lip
            pock_lip_sh = is_pocket & (((U > 0.448) & (U < 0.460)) | (U > 0.544)) & (V < 0.045)
            col[pock_lip_sh] *= 0.55

            # Zipper twill tape
            tape_base = np.array(spec["tape_rgb"], dtype=np.float32)[None, None, :]
            tape_col = clamp01(tape_base * (0.88 + 0.18 * tape_twill)[..., None])
            col = np.where(is_tape[..., None], tape_col, col)

            # Braided cotton drawstrings ('Baendel')
            cord_base = np.array(spec["cord_rgb"], dtype=np.float32)[None, None, :]
            cord_col = clamp01(cord_base * (0.82 + 0.28 * braid_h)[..., None])
            col = np.where(is_cord[..., None], cord_col, col)

            # Subtle twin-needle coverstitch seam darkening along zipper edge on torso front & shoulder seams
            if not is_open:
                zip_st = (V >= 0.515) & (V <= 0.960) & ((np.abs(U - 0.214) < 0.0022) | (np.abs(U - 0.246) < 0.0022))
                col[zip_st] *= 0.80
                # Subtle cast pocket shadow under kangaroo pouches on torso front
                p_sh = (V >= 0.555) & (V <= 0.700) & (((U >= 0.145) & (U <= 0.215)) | ((U >= 0.245) & (U <= 0.315)))
                col[p_sh] *= 0.92
            else:
                for ue in (0.168, 0.292):
                    zip_st = (V >= 0.515) & (V <= 0.955) & (np.abs(U - ue) < 0.0024)
                    col[zip_st] *= 0.82

            # Undershirt jersey island (used on Open cut!)
            tee_base = np.array(spec["tee_rgb"], dtype=np.float32)[None, None, :]
            is_white_tee = spec["tee_rgb"][0] > 0.70
            t_mod = (0.96 + 0.045 * tee_fbm + 0.015 * tee_rib) if is_white_tee else (0.90 + 0.14 * tee_fbm + 0.025 * tee_rib)
            tee_col = clamp01(tee_base * t_mod[..., None])
            tee_col[is_tee & (np.abs(V - 0.445) < 0.0035)] *= 0.84
            tee_col[is_tee_collar] *= (0.93 + 0.09 * tee_col_groove[is_tee_collar, None])
            col = np.where(is_tee[..., None], tee_col, col)

            # Metallic Hardware (Zipper Teeth, Slider/Pull, Grommets, Aglets)
            m_base = np.array(spec["metal_rgb"], dtype=np.float32)[None, None, :]
            m_col = clamp01(m_base * (0.86 + 0.22 * metal_brush)[..., None])
            m_col = np.where(is_zip_teeth[..., None], clamp01(m_col * (0.85 + 0.22 * teeth_ridge[..., None])), m_col)
            # Darken inner hole of grommet at top edge of grommet UV band
            grom_hole = is_grommet & (V > 0.904)
            m_col[grom_hole] *= 0.22
            col = np.where(is_metal[..., None], m_col, col)

            out_alb = os.path.join(TEX_DIR, f"hoodie_{cut_name}_{key}_alb.png")
            save_rgb(out_alb, col, out_size=1024)
            print(f"  [tex] Saved {os.path.basename(out_alb)} (1024x1024 RGB)")

    # Build bespoke Normal (512x512 OpenGL +Y) & HDRP MaskMap (256x256 RGBA, B=0) per cut!
    stitch_dash = (np.sin(V * 440.0) > 0.0).astype(np.float32)
    for cut_name, is_open in (("closed", False), ("open", True)):
        h = fleece_h.copy()
        metal = np.zeros((res, res), dtype=np.float32)
        ao = clamp01(0.87 + 0.13 * fleece_macro)
        smooth = np.full((res, res), 0.14, dtype=np.float32)  # soft matte heavy cotton fleece (0.12..0.18!)

        # 2x2 Ribbed Hem & Wrist Cuffs
        h = np.where(is_rib, rib_h, h)
        ao = np.where(is_rib, clamp01(0.78 + 0.20 * rib_ridge), ao)
        smooth = np.where(is_rib, 0.16, smooth)

        # Hood inner lining softer matte + deeper AO inside hood cavity
        ao = np.where(is_hood_in, ao * 0.74, ao)
        smooth = np.where(is_hood_in, 0.12, smooth)

        # Hood drawstring channel stitch ridge along hood outer top edge
        hood_ch = (U >= 0.505) & (U <= 0.755) & (np.abs(V - 0.360) < 0.0032)
        h[hood_ch] -= 0.32
        ao[hood_ch] *= 0.82

        # Split Kangaroo Pocket topstitch border & shadow
        pock_st = is_pocket & ((np.abs(V - 0.192) < 0.0035) | (np.abs(U - 0.373) < 0.003) | (np.abs(U - 0.469) < 0.003))
        h[pock_st] += 0.25 * stitch_dash[pock_st] - 0.18
        ao[pock_st] *= 0.80

        # Zipper twill tape
        h = np.where(is_tape, tape_h, h)
        smooth = np.where(is_tape, 0.18, smooth)
        ao = np.where(is_tape, 0.84, ao)

        # Braided Cotton Drawstrings
        h = np.where(is_cord, braid_h, h)
        ao = np.where(is_cord, clamp01(0.80 + 0.18 * braid_h), ao)
        smooth = np.where(is_cord, 0.16, smooth)

        # Twin-needle topstitching along front zipper borders
        if not is_open:
            zst = (V >= 0.515) & (V <= 0.960) & ((np.abs(U - 0.214) < 0.0024) | (np.abs(U - 0.246) < 0.0024))
            h[zst] += 0.28 * stitch_dash[zst] - 0.16
            ao[zst] *= 0.78
        else:
            for ue in (0.168, 0.292):
                zst = (V >= 0.515) & (V <= 0.955) & (np.abs(U - ue) < 0.0024)
                h[zst] += 0.26 * stitch_dash[zst] - 0.14
                ao[zst] *= 0.80
            # Undershirt jersey normal & matte smoothness
            h_tee = 0.45 * tee_fbm + 0.35 * tee_rib
            h_tee = np.where(is_tee_collar, 0.35 * tee_fbm + 0.65 * tee_col_groove, h_tee)
            h = np.where(is_tee, h_tee, h)
            ao = np.where(is_tee, clamp01(0.84 + 0.14 * tee_fbm), ao)
            smooth = np.where(is_tee, 0.12, smooth)

        # Metal Hardware ONLY: High Metallic = 0.85, Smoothness = 0.75!
        h_m = 0.5 + 0.18 * metal_brush
        h_m = np.where(is_zip_teeth, 0.45 + 0.40 * teeth_ridge, h_m)
        h_m = np.where(is_slider, 0.50 + 0.28 * slider_grip, h_m)
        h = np.where(is_metal, h_m, h)
        metal = np.where(is_metal, 0.85, metal)
        smooth = np.where(is_metal, 0.75, smooth)
        ao = np.where(is_metal, 0.92, ao)
        # Non-metallic dark backing inside grommet center hole
        grom_hole = is_grommet & (V > 0.904)
        metal[grom_hole] = 0.0
        smooth[grom_hole] = 0.10
        ao[grom_hole] = 0.25

        out_nrm = os.path.join(TEX_DIR, f"hoodie_{cut_name}_nrm.png")
        out_msk = os.path.join(TEX_DIR, f"hoodie_{cut_name}_mask.png")
        save_nrm(out_nrm, h, strength=3.6, out_size=512)
        save_mask(out_msk, metal, ao, smooth, out_size=256)
        print(f"  [tex] Saved {os.path.basename(out_nrm)} (512x512 RGB) + {os.path.basename(out_msk)} (256x256 RGBA, B=0)")


# =============================================================================
# 6. CYCLES MULTI-PANEL VERIFICATION RENDER SHEET (WITH BMX RIDING POSE!)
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
    nrm_node.inputs["Strength"].default_value = 0.85
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    tex_msk = nt.nodes.new("ShaderNodeTexImage")
    tex_msk.image = bpy.data.images.load(msk_path, check_existing=True)
    tex_msk.image.colorspace_settings.name = "Non-Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_msk.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], bsdf.inputs["Metallic"])

    # AO multiply into albedo for Cycles crispness
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(tex_alb.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Green"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness = 1.0 - Alpha (Smoothness)
    inv_r = nt.nodes.new("ShaderNodeMath")
    inv_r.operation = "SUBTRACT"
    inv_r.inputs[0].default_value = 1.0
    nt.links.new(tex_msk.outputs["Alpha"], inv_r.inputs[1])
    nt.links.new(inv_r.outputs["Value"], bsdf.inputs["Roughness"])

    # Subtle fabric sheen on non-metallic fleece (kept subtle so black stays deep rich black!)
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.08
        bsdf.inputs["Sheen Roughness"].default_value = 0.70
    return mat


def make_simple_mat(name: str, rgba, roughness: float = 0.65):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_cloth_heatmap_mat(name: str):
    """Visualizes linear FBX Vertex Color G (motion weight) as Navy(0) -> Cyan(0.35) -> Yellow(0.70) -> Red(1.0)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    # Blender FBX re-import stores raw FBX linear floats as sRGB BYTE_COLOR -> recover exact linear via Gamma 1/2.2!
    gam = nt.nodes.new("ShaderNodeGamma")
    gam.inputs["Gamma"].default_value = 1.0 / 2.2
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.06, 0.14, 0.45, 1.0)
    cr.elements[1].position = 1.0
    cr.elements[1].color = (0.95, 0.12, 0.08, 1.0)
    e1 = cr.elements.new(0.35)
    e1.color = (0.08, 0.76, 0.80, 1.0)
    e2 = cr.elements.new(0.70)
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
    # Enable NVIDIA CUDA GPU acceleration if available (6-10x faster!), automatic fallback to CPU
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

    # Clean neutral studio grey gradient world
    w = bpy.data.worlds.new("StudioWorld")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.19, 0.20, 0.22, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    # 3-Point Studio Lighting (Key + Rim + Soft Fill)
    for lname, loc, rot_deg, energy, size, col in (
        ("Key",  (1.6, -2.2, 2.3), (58, 0, 34),   320, 1.4, (1.00, 0.97, 0.93)),
        ("Fill", (-1.9, -1.7, 1.7), (66, 0, -44), 140, 2.0, (0.88, 0.93, 1.00)),
        ("Rim",  (0.3,  2.1, 2.2), (118, 0, 172), 210, 1.3, (0.96, 0.98, 1.00)),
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
    cam_d.lens = 55.0
    cam = bpy.data.objects.new("Cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def aim_camera(cam, eye: Vector, target: Vector, lens: float = 55.0):
    cam.data.lens = lens
    cam.location = eye
    direction = (target - eye).normalized()
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def import_hoodie_rig_with_refs(hoodie_fbx: str, mat_hoodie, x_offset: float = 0.0, rot_z_deg: float = 0.0,
                                include_pants: bool = True, include_bust: bool = True, pose_bmx: bool = False):
    """
    Imports our skinned hoodie FBX + SDK Body, Bust & Pants bound/aligned onto the SAME Skeleton armature,
    clears stray FBX actions so transforms & BMX poses persist at render frame 1, and places inside a
    clean world-aligned Empty container for side-by-side layout!
    """
    before = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=hoodie_fbx)
    added = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in added if o.type == "ARMATURE")
    h_obj = next(o for o in added if o.type == "MESH")
    arm.animation_data_clear()
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    h_obj.data.materials.clear()
    h_obj.data.materials.append(mat_hoodie)

    sk_neck = (arm.matrix_world @ arm.data.bones["mixamorig:Neck"].head_local).copy()
    sk_lleg = (arm.matrix_world @ arm.data.bones["mixamorig:LeftUpLeg"].head_local).copy()
    inv_arm = arm.matrix_world.inverted()

    skin_mat = make_simple_mat("SkinRef", (0.64, 0.48, 0.39, 1.0), roughness=0.58)
    pants_mat = make_simple_mat("PantsRef", (0.11, 0.12, 0.14, 1.0), roughness=0.82)

    ref_specs = [("SM_Body_01.fbx", skin_mat, "body")]
    if include_bust:
        ref_specs.append(("Matt_Bust.fbx", skin_mat, "bust"))
    if include_pants:
        ref_specs.append(("Human_Pants_Punch_WC.fbx", pants_mat, "pants"))

    attached_meshes = [h_obj]
    for fn, rmat, kind in ref_specs:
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
        # Note: Human_Pants_Punch_WC is authored in A-pose leg splay (~5.5 deg); trim bare body legs
        # below Z=0.76 ONLY when rendering Punch_WC preview pants so splayed preview pants don't fight straight legs!
        if kind == "body" and include_pants:
            bm_b = bmesh.new()
            bm_b.from_mesh(me)
            # Keep upper body & hips intact (world Z >= 0.72 => local Y >= 72.0 in cm space!)
            del_vs = [v for v in bm_b.verts if (arm.matrix_world @ v.co).z < 0.74]
            if del_vs:
                bmesh.ops.delete(bm_b, geom=del_vs, context="VERTS")
            bm_b.to_mesh(me)
            bm_b.free()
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
        attached_meshes.append(r_mesh)

    # Exact Skeleton.fbx bone local axes: +X = Left, +Y = Up, +Z = Forward!
    if pose_bmx:
        # Authentic BMX Riding Pose: torso leaned forward, arms reaching forward to bars, knees crouched!
        pose_rot = {
            "mixamorig:Spine":         (10, 0, 0),
            "mixamorig:Spine1":        (12, 0, 0),
            "mixamorig:Spine2":        (10, 0, 0),
            "mixamorig:Neck":          (-18, 0, 0),
            "mixamorig:LeftShoulder":  (0, -10, 0),
            "mixamorig:RightShoulder": (0, 10, 0),
            "mixamorig:LeftArm":       (0, -64, -36),
            "mixamorig:RightArm":      (0, 64, 36),
            "mixamorig:LeftForeArm":   (0, -24, 0),
            "mixamorig:RightForeArm":  (0, 24, 0),
            "mixamorig:LeftUpLeg":     (-64, 0, 0),
            "mixamorig:RightUpLeg":    (-48, 0, 0),
            "mixamorig:LeftLeg":       (82, 0, 0),
            "mixamorig:RightLeg":      (64, 0, 0),
        }
    else:
        # Relaxed natural streetwear standing stance (arms angled naturally downward ~48 deg!)
        pose_rot = {
            "mixamorig:LeftArm":       (0, -6, -48),
            "mixamorig:RightArm":      (0, 6, 48),
            "mixamorig:LeftForeArm":   (0, -10, -4),
            "mixamorig:RightForeArm":  (0, 10, 4),
        }

    for bn, degs in pose_rot.items():
        pb = arm.pose.bones.get(bn)
        if pb is not None:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler(tuple(math.radians(a) for a in degs), "XYZ")

    # Parent armature under a clean world-aligned container Empty for exact world X/RotZ placement!
    root = bpy.data.objects.new(f"RigRoot_{x_offset:+.2f}_{rot_z_deg:+.0f}", None)
    bpy.context.scene.collection.objects.link(root)
    root.location = (x_offset, 0.0, 0.0)
    root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    arm.parent = root
    arm.matrix_parent_inverse = Matrix.Identity(4)

    bpy.context.view_layer.update()
    return root, attached_meshes


def render_verification_sheet():
    print("\n=== Rendering Multi-Panel Cycles Verification Sheet (output/blender_hoodie_verify.png) ===")
    closed_fbx = os.path.join(FBX_DIR, "ZipHoodieClosed.fbx")
    open_fbx = os.path.join(FBX_DIR, "ZipHoodieOpen.fbx")
    tmp_dir = os.path.join(OUT_DIR, "_panels")
    os.makedirs(tmp_dir, exist_ok=True)

    panels = []

    # Panels 1..3: Closed Black, Grey (Heather), Green — Front + Back cleanly side-by-side!
    for key, label in (("black", "Closed Black (Front / Back)"), ("grey", "Closed Heather Grey (Front / Back)"), ("green", "Closed Forest Green (Front / Back)")):
        sc, cam = setup_studio_scene(640, 640, samples=36)
        mat = build_pbr_material(
            f"MatClosed_{key}",
            os.path.join(TEX_DIR, f"hoodie_closed_{key}_alb.png"),
            os.path.join(TEX_DIR, "hoodie_closed_nrm.png"),
            os.path.join(TEX_DIR, "hoodie_closed_mask.png"),
        )
        import_hoodie_rig_with_refs(closed_fbx, mat, x_offset=-0.42, rot_z_deg=14, include_pants=True)
        import_hoodie_rig_with_refs(closed_fbx, mat, x_offset=+0.42, rot_z_deg=162, include_pants=True)
        aim_camera(cam, Vector((0.0, -2.55, 1.24)), Vector((0.0, 0.0, 1.16)), lens=52.0)
        p_out = os.path.join(tmp_dir, f"p_closed_{key}.png")
        sc.render.filepath = p_out
        bpy.ops.render.render(write_still=True)
        panels.append((label, p_out))

    # Panels 4..6: Open Black, Grey, Green — Front + 3/4 cleanly side-by-side!
    for key, label in (("black", "Open Black + Off-White Tee (Front / 3/4)"), ("grey", "Open Heather Grey + Charcoal Tee (Front / 3/4)"), ("green", "Open Forest Green + Charcoal Tee (Front / 3/4)")):
        sc, cam = setup_studio_scene(640, 640, samples=36)
        mat = build_pbr_material(
            f"MatOpen_{key}",
            os.path.join(TEX_DIR, f"hoodie_open_{key}_alb.png"),
            os.path.join(TEX_DIR, "hoodie_open_nrm.png"),
            os.path.join(TEX_DIR, "hoodie_open_mask.png"),
        )
        import_hoodie_rig_with_refs(open_fbx, mat, x_offset=-0.42, rot_z_deg=10, include_pants=True)
        import_hoodie_rig_with_refs(open_fbx, mat, x_offset=+0.42, rot_z_deg=-42, include_pants=True)
        aim_camera(cam, Vector((0.0, -2.55, 1.24)), Vector((0.0, 0.0, 1.16)), lens=52.0)
        p_out = os.path.join(tmp_dir, f"p_open_{key}.png")
        sc.render.filepath = p_out
        bpy.ops.render.render(write_still=True)
        panels.append((label, p_out))

    # Panel 7: Split 2-in-1 Macro Close-Up:
    #   Left half:  3D Hood Rim + Proud 3D Metal Grommets + Metal Zipper Teeth/Slider/Pull + Braided Strings + Aglets
    #   Right half: 2x2 Ribbed Wrist Cuff + Stacked Oversized Forearm + Split Kangaroo Pocket Welt!
    sc, cam = setup_studio_scene(320, 640, samples=48)
    mat_g = build_pbr_material(
        "MatMacro_Grey",
        os.path.join(TEX_DIR, "hoodie_closed_grey_alb.png"),
        os.path.join(TEX_DIR, "hoodie_closed_nrm.png"),
        os.path.join(TEX_DIR, "hoodie_closed_mask.png"),
    )
    import_hoodie_rig_with_refs(closed_fbx, mat_g, x_offset=0.0, rot_z_deg=20, include_pants=False)
    aim_camera(cam, Vector((0.10, -0.78, 1.38)), Vector((0.00, -0.02, 1.29)), lens=76.0)
    p_mac_l = os.path.join(tmp_dir, "p_macro_l.png")
    sc.render.filepath = p_mac_l
    bpy.ops.render.render(write_still=True)

    # Right half macro: zoomed on 2x2 Ribbed Wrist Cuff + Stacked Forearm + Split Kangaroo Pocket & Rib Hem (Forest Green!)
    sc, cam = setup_studio_scene(320, 640, samples=48)
    mat_grn = build_pbr_material(
        "MatMacro_Green",
        os.path.join(TEX_DIR, "hoodie_closed_green_alb.png"),
        os.path.join(TEX_DIR, "hoodie_closed_nrm.png"),
        os.path.join(TEX_DIR, "hoodie_closed_mask.png"),
    )
    root_r, _ = import_hoodie_rig_with_refs(closed_fbx, mat_grn, x_offset=0.0, rot_z_deg=-14, include_pants=False)
    # Pose right arm naturally across front-side hip so 2x2 Ribbed Wrist Cuff sits right beside Kangaroo Pocket & Rib Hem!
    arm_r = next(o for o in root_r.children if o.type == "ARMATURE")
    arm_r.pose.bones["mixamorig:RightArm"].rotation_euler = Euler((0.0, math.radians(18), math.radians(64)), "XYZ")
    arm_r.pose.bones["mixamorig:RightForeArm"].rotation_euler = Euler((0.0, math.radians(48), math.radians(14)), "XYZ")
    bpy.context.view_layer.update()
    aim_camera(cam, Vector((-0.30, -0.95, 1.00)), Vector((-0.18, -0.06, 0.94)), lens=68.0)
    p_mac_r = os.path.join(tmp_dir, "p_macro_r.png")
    sc.render.filepath = p_mac_r
    bpy.ops.render.render(write_still=True)

    p_macro = os.path.join(tmp_dir, "p_macro_detail.png")
    mac_comb = Image.new("RGB", (640, 640), (24, 26, 30))
    mac_comb.paste(Image.open(p_mac_l).convert("RGB"), (0, 0))
    mac_comb.paste(Image.open(p_mac_r).convert("RGB"), (320, 0))
    mac_comb.save(p_macro)
    for pf in (p_mac_l, p_mac_r):
        try:
            os.remove(pf)
        except OSError:
            pass
    panels.append(("Macro: Zipper+Grommets+Strings+Aglets | Rib Cuff+Pocket", p_macro))

    # Panel 8: BMX Riding Pose Test (Closed Green + Open Black) + Cloth Weight Heatmap cleanly side-by-side!
    sc, cam = setup_studio_scene(640, 640, samples=36)
    mat_bm_o = build_pbr_material(
        "MatBMX_OpenBlack",
        os.path.join(TEX_DIR, "hoodie_open_black_alb.png"),
        os.path.join(TEX_DIR, "hoodie_open_nrm.png"),
        os.path.join(TEX_DIR, "hoodie_open_mask.png"),
    )
    mat_heat = make_cloth_heatmap_mat("MatHeat_Open")
    import_hoodie_rig_with_refs(open_fbx, mat_bm_o, x_offset=-0.46, rot_z_deg=-58, include_pants=True, pose_bmx=True)
    import_hoodie_rig_with_refs(open_fbx, mat_heat, x_offset=+0.48, rot_z_deg=18, include_pants=True, pose_bmx=False)
    aim_camera(cam, Vector((0.0, -2.75, 1.24)), Vector((0.0, 0.0, 1.12)), lens=50.0)
    p_bmx = os.path.join(tmp_dir, "p_bmx_and_cloth.png")
    sc.render.filepath = p_bmx
    bpy.ops.render.render(write_still=True)
    panels.append(("BMX Riding Pose (Zero Clipping) + Cloth Motion Heatmap", p_bmx))

    # Composite into crisp 4x2 grid (2560 x 1344 with header bars!)
    pw, ph = 640, 640
    bar_h = 32
    sheet = Image.new("RGB", (pw * 4, (ph + bar_h) * 2), (24, 26, 30))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 17)
    except Exception:
        font = ImageFont.load_default()

    for idx, (title, p_path) in enumerate(panels):
        col_i = idx % 4
        row_i = idx // 4
        x0 = col_i * pw
        y0 = row_i * (ph + bar_h)
        im = Image.open(p_path).convert("RGB")
        sheet.paste(im, (x0, y0 + bar_h))
        draw.rectangle([x0, y0, x0 + pw - 1, y0 + bar_h - 1], fill=(32, 35, 42))
        draw.text((x0 + 10, y0 + 6), title, fill=(235, 238, 242), font=font)

    out_sheet = os.path.join(OUT_DIR, "blender_hoodie_verify.png")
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
    print("=== LuukeZipHoodiePack Blender 5.3.1 AAA Generator ===")
    ref = CharacterRef()

    print("\n=== Building Cut 1: Oversized Zip-Up Hoodie Closed (ZipHoodieClosed.fbx) ===")
    m_closed = export_skinned_hoodie(
        ref, is_open=False,
        out_fbx=os.path.join(FBX_DIR, "ZipHoodieClosed.fbx"),
        mesh_name="ZipHoodieClosed",
    )

    print("\n=== Building Cut 2: Oversized Zip-Up Hoodie Open + Undershirt (ZipHoodieOpen.fbx) ===")
    m_open = export_skinned_hoodie(
        ref, is_open=True,
        out_fbx=os.path.join(FBX_DIR, "ZipHoodieOpen.fbx"),
        mesh_name="ZipHoodieOpen",
    )

    build_all_textures()

    tex_files = sorted(os.listdir(TEX_DIR))
    tex_summary = {fn: os.path.getsize(os.path.join(TEX_DIR, fn)) for fn in tex_files}
    metrics_all = {
        "pack": "LuukeZipHoodiePack",
        "blender_version": bpy.app.version_string,
        "generated_s": round(time.time() - t0, 2),
        "meshes": {
            "ZipHoodieClosed": m_closed,
            "ZipHoodieOpen": m_open,
        },
        "textures": tex_summary,
        "total_texture_bytes": sum(tex_summary.values()),
    }
    metrics_path = os.path.join(OUT_DIR, "hoodie_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics_all, f, indent=2)
    print(f"  [metrics] Saved {metrics_path}")

    render_verification_sheet()
    print(f"\n=== LuukeZipHoodiePack DONE in {time.time() - t0:.1f}s ===")


if __name__ == "__main__":
    main()
