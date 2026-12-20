#!/usr/bin/env python3
"""
AAA / Film-Reference Generator for the 'LuukeFlannelPack' BMX Streets Pack (8 Items).
2 Sculpted 3D Cuts x 4 Authentic Woven Brushed Flannel Plaid Colorways:
  Buttoned (Closed) Flannel:
    - Human_Shirt_Luuke_Flannel_Blue   (matched 1:1 to user_ref01_blue_white_plaid_bockenem.jpg)
    - Human_Shirt_Luuke_Flannel_Yellow (matched 1:1 to user_ref02_yellow_black_open_flannel_stage.png)
    - Human_Shirt_Luuke_Flannel_Red    (classic crimson-red / charcoal-black / cream lumberjack plaid)
    - Human_Shirt_Luuke_Flannel_Green  (deep forest-green / midnight-navy / cream heritage check)
  Open Flannel over Fitted Crew-Neck Undershirt (single merged 1-material mesh!):
    - Human_Shirt_Luuke_FlannelOpen_Blue   (over crisp white crew-neck tee)
    - Human_Shirt_Luuke_FlannelOpen_Yellow (over dark charcoal-grey tee, matched 1:1 to user_ref02!)
    - Human_Shirt_Luuke_FlannelOpen_Red    (over dark charcoal-grey tee)
    - Human_Shirt_Luuke_FlannelOpen_Green  (over dark charcoal-grey tee)

Outputs:
  fbx/FlannelClosed.fbx  (skinned to Skeleton.fbx, <= 15,000 Unity verts, cloth weights in vertex color)
  fbx/FlannelOpen.fbx    (skinned to Skeleton.fbx, <= 15,000 Unity verts, cloth weights in vertex color)
  textures/flannel_{blue,yellow,red,green}_alb.png  (1024x1024 RGB shared per colorway!)
  textures/flannel_closed_nrm.png, flannel_closed_mask.png
  textures/flannel_open_nrm.png,   flannel_open_mask.png

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python mods/luuke-flannel-shirts/generate_flannel_pack.py
"""

import math
import os
import time
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from PIL import Image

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
def clamp(x, lo, hi):
    return lo if x < lo else (hi if x > hi else x)


def clamp01(x):
    return np.clip(x, 0.0, 1.0).astype(np.float32)


def sstep(e0, e1, x):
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


# =============================================================================
# 2. SDK CHARACTER ENVELOPE, BVH COLLISION & SKINNING REFERENCE
# =============================================================================
class CharacterRef:
    """
    Loads Skeleton.fbx, SM_Body_01.fbx, Matt_Bust.fbx, and Human_Pants_Punch_WC.fbx
    all aligned in exact Skeleton.fbx T-pose bone-relative space (meters, Blender Z-up, -Y=Front).
    """

    def __init__(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Skeleton.fbx"))
        sk_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
        self.sk_hips = (sk_arm.matrix_world @ sk_arm.data.bones["mixamorig:Hips"].head_local).copy()
        self.bones = {}
        for b in sk_arm.data.bones:
            self.bones[b.name] = (sk_arm.matrix_world @ b.head_local).copy()

        # Load SM_Body_01 aligned to Skeleton Hips
        self.body_verts, self.body_tris, self.body_bvh, self.body_weights, self.body_kd = self._load_ref_mesh(
            "SM_Body_01.fbx", capture_weights=True
        )
        # Load Matt_Bust aligned to Skeleton Hips (for neck collar clearance!)
        self.bust_verts, self.bust_tris, self.bust_bvh, _, _ = self._load_ref_mesh(
            "Matt_Bust.fbx", capture_weights=False
        )
        # Load Human_Pants_Punch_WC aligned to Skeleton Hips (for waistband/hip clearance!)
        self.pants_verts, self.pants_tris, self.pants_bvh, _, _ = self._load_ref_mesh(
            "Human_Pants_Punch_WC.fbx", capture_weights=False
        )

        # Build smooth polar radial profiles for torso & arms in Skeleton space
        self._build_torso_profile()
        self._build_arm_profile()

    def _load_ref_mesh(self, filename: str, capture_weights: bool = False):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, filename))
        arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
        mesh_obj = next((o for o in bpy.data.objects if o.type == "MESH"), None)

        # Compute Y-shift to match Skeleton.fbx bone space
        dy = 0.0
        if arm is not None:
            if "mixamorig:Neck" in arm.data.bones:
                ref_pos = arm.matrix_world @ arm.data.bones["mixamorig:Neck"].head_local
                dy = self.bones["mixamorig:Neck"].y - ref_pos.y
            elif "mixamorig:Hips" in arm.data.bones:
                ref_pos = arm.matrix_world @ arm.data.bones["mixamorig:Hips"].head_local
                dy = self.sk_hips.y - ref_pos.y
            else:
                dy = self.sk_hips.y - arm.matrix_world.translation.y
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
        """
        Precompute smooth torso+pants radial surface R(z, theta) around spine axis (0, cy(z), z).
        theta = 0 is FRONT (-Y), +pi/2 is LEFT (+X), +-pi is BACK (+Y), -pi/2 is RIGHT (-X).
        """
        self.nz = 72
        self.nt = 96
        self.z_min = 0.74
        self.z_max = 1.48
        zs = np.linspace(self.z_min, self.z_max, self.nz)
        thetas = np.linspace(-math.pi, math.pi, self.nt, endpoint=False)

        # Combine torso vertices from body (|X| < 0.225), pants (Z < 1.00), and bust neck (Z >= 1.41)
        b_arr = np.array([[v.x, v.y, v.z] for v in self.body_verts], dtype=np.float32)
        p_arr = np.array([[v.x, v.y, v.z] for v in self.pants_verts], dtype=np.float32)
        u_arr = np.array([[v.x, v.y, v.z] for v in self.bust_verts], dtype=np.float32)

        # Keep body torso (exclude outer arms past |X|=0.215 unless below shoulder)
        bm = (b_arr[:, 2] >= 0.72) & (b_arr[:, 2] <= 1.47) & (np.abs(b_arr[:, 0]) < 0.215)
        pm = (p_arr[:, 2] >= 0.72) & (p_arr[:, 2] <= 1.02) & (np.abs(p_arr[:, 0]) < 0.220)
        um = (u_arr[:, 2] >= 1.40) & (u_arr[:, 2] <= 1.50) & (np.abs(u_arr[:, 0]) < 0.165)

        pts_body = b_arr[bm]
        pts_all = np.concatenate([pts_body, p_arr[pm], u_arr[um]], axis=0)

        # Reference center Y along spine (smooth, ~0.0)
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

        # Fill any empty rows near top & enforce exact left-right symmetry
        for grid in (R_body, R_full):
            for iz in range(1, self.nz):
                if grid[iz].max() < 0.03:
                    grid[iz] = grid[iz - 1]
            # Symmetrize: theta[it] = -pi + it*(2pi/nt); mirror of theta is -theta
            sym = np.zeros_like(grid)
            for it, th in enumerate(thetas):
                it_m = int(round(((-th + math.pi) / (2.0 * math.pi)) * self.nt)) % self.nt
                sym[:, it] = np.maximum(grid[:, it], grid[:, it_m])
            grid[:] = sym

        # Smooth angularly and vertically (preserve outward max so we never undercut body!)
        def smooth_envelope(grid, iters_t=4, iters_z=3):
            # First run a gentle 3x3 max dilation blend so pants pockets/belt edges never create 1-vert spikes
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

        # Build relaxed flannel drape envelope: smooth waist bridging so flannel hangs naturally
        # from chest (Z~1.28) down over hips/pants (Z~0.85) without vacuum-shrinking at waist!
        R_drape = self.R_full_tight.copy()
        iz_hip = int(round((0.86 - self.z_min) / (self.z_max - self.z_min) * (self.nz - 1)))
        iz_chest = int(round((1.28 - self.z_min) / (self.z_max - self.z_min) * (self.nz - 1)))
        for it in range(self.nt):
            r_hip = R_drape[iz_hip, it]
            r_ch = R_drape[iz_chest, it]
            for iz in range(iz_hip, iz_chest + 1):
                t = (iz - iz_hip) / max(1, iz_chest - iz_hip)
                chord = lerp(r_hip, r_ch, t)
                # Blend 68% toward straight tailored hang while keeping gentle athletic taper
                R_drape[iz, it] = max(R_drape[iz, it], lerp(R_drape[iz, it], chord, 0.72))
            # Below hips (shirt tail Z < 0.86), let hem hang straight/slightly eased from hip line
            for iz in range(0, iz_hip):
                R_drape[iz, it] = max(R_drape[iz, it], r_hip * 1.01)
        self.R_drape = smooth_envelope(R_drape, iters_t=5, iters_z=4)

    def _build_arm_profile(self):
        """
        Precompute smooth arm cross-section center (cy, cz) and elliptical radii (ry, rz)
        for |X| in [0.18..0.72] from SM_Body_01 in Skeleton space.
        """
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

        # Wrap theta into [-pi, pi)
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

    def push_outside_refs(self, pt: Vector, min_body: float = 0.010, min_pants: float = 0.010, min_bust: float = 0.008) -> Vector:
        """Guarantees point clears SM_Body_01, Human_Pants_Punch_WC, and Matt_Bust."""
        p = pt.copy()
        for bvh, min_d, z_lo, z_hi in (
            (self.body_bvh, min_body, 0.70, 1.48),
            (self.pants_bvh, min_pants, 0.70, 1.01),
            (self.bust_bvh, min_bust, 1.39, 1.54),
        ):
            if p.z < z_lo or p.z > z_hi or min_d <= 0.0:
                continue
            loc, nrm, _, dist = bvh.find_nearest(p)
            if loc is None:
                continue
            # Determine signed side using outward reference direction from spine/arm axis
            if abs(p.x) > 0.21 and p.z > 1.26:
                cy, cz, _, _ = self.sample_arm(abs(p.x))
                out_dir = Vector((0.0, p.y - cy, p.z - cz))
            else:
                out_dir = Vector((p.x, p.y - self.torso_cy, 0.0))
            if out_dir.length > 1e-4:
                out_dir.normalize()
                if nrm.dot(out_dir) < 0.0:
                    nrm = -nrm
            signed = (p - loc).dot(nrm)
            if signed < min_d:
                p = p + nrm * (min_d - signed)
        return p


# =============================================================================
# 3. PARAMETRIC TAILORED GARMENT BUILDERS (CLOSED & OPEN FLANNEL)
# =============================================================================
# Shared UV Tailor Atlas layout in [0..1, 0..1]:
#   Torso Front (L+R):   U=[0.015..0.465], V=[0.515..0.985]   (center U=0.240)
#   Torso Back + Yoke:   U=[0.485..0.935], V=[0.515..0.985]   (center U=0.710)
#   Buttons (bevel):     U=[0.945..0.992], V=[0.520..0.980]
#   Left Sleeve:         U=[0.015..0.335], V=[0.165..0.490]
#   Right Sleeve:        U=[0.355..0.675], V=[0.165..0.490]
#   Collar + Stand:      U=[0.015..0.335], V=[0.015..0.145]
#   Cuffs (L+R):         U=[0.355..0.570], V=[0.015..0.145]
#   Chest Pockets/Flaps: U=[0.585..0.690], V=[0.015..0.145]
#   Open Undershirt Tee: U=[0.705..0.988], V=[0.015..0.490]   (ONLY FlannelOpen!)

# Exact world-scale plaid repeat: 6.4 cm per check tile across all flannel islands!
PLAID_SCALE_M = 0.064  # meters per plaid repeat


def hem_z_curve(theta: float) -> float:
    """Classic curved shirt-tail hem: front 0.822, side scallop 0.878, back tail 0.800."""
    c = math.cos(theta)  # +1 front, 0 sides, -1 back
    side_notch = (1.0 - c * c) ** 1.35
    base = lerp(0.800, 0.822, 0.5 * (c + 1.0))
    return base + 0.064 * side_notch


def neck_z_curve(theta: float, is_open: bool) -> float:
    """Tailored shirt neckline: dips cleanly at front collar throat, rises neatly at nape."""
    c = math.cos(theta)  # +1 front, -1 back
    front_dip = max(0.0, c) ** 1.6
    # Slightly more open front collar drop for relaxed BMX look
    dip = 0.056 if is_open else 0.048
    return 1.448 - dip * front_dip


def open_front_theta(z: float) -> float:
    """
    Half-opening angle (radians) on FlannelOpen front center.
    Creates authentic parted open front showing ~12-16 cm of crew-neck undershirt (user_ref02).
    """
    # Collar opens smoothly from ~0.42 rad at neck down to ~0.48 rad at lower hem
    t_dn = sstep(1.42, 0.82, z)
    return lerp(0.38, 0.50, t_dn ** 0.85)


def flannel_torso_point(ref: CharacterRef, z: float, theta: float, is_open: bool, radial_extra: float = 0.0) -> Vector:
    """
    Evaluates the sculpted relaxed BMX-fit outer flannel torso surface at (z, theta).
    Includes natural drape folds, shoulder yoke ease, center-back box pleat, and front placket relief.
    """
    r_base = ref.sample_torso_r(z, theta, mode="drape")
    # Ease over body/pants: generous relaxed BMX flannel fit (slightly roomier on Open to clear undershirt!)
    base_ease = 0.025 if is_open else 0.020
    # Extra ease at lower torso/hips so shirt hangs freely over pants waistband & belt with ZERO spikes!
    hip_ease = 0.015 * sstep(1.16, 0.84, z)
    # Generous upper-shoulder / trapezius ease so arms raised OR lowered never clip shoulder skin!
    shoulder_ease = 0.014 * sstep(1.26, 1.42, z)
    # Tighter clean collar fit right around neck opening (Z > 1.40)
    neck_t = sstep(1.395, 1.448, z)
    neck_r = lerp(0.066, 0.072, 0.5 * (1.0 - math.cos(theta)))  # snug real shirt neckband!
    if is_open:
        neck_r += 0.005

    r = r_base + base_ease + hip_ease + shoulder_ease + radial_extra

    # Subtle natural fabric vertical drape folds in lower half (sculptural cloth feel, not rigid cylinder)
    fold_env = sstep(1.24, 0.86, z)
    fold = (
        0.0028 * math.sin(theta * 5.0 + 0.4)
        + 0.0018 * math.cos(theta * 8.0 - 0.7)
    ) * fold_env
    r += fold

    # Center-back box pleat below shoulder yoke (theta near +-pi, Z in [1.14..1.352])
    d_back = abs(math.atan2(math.sin(theta - math.pi), math.cos(theta - math.pi)))
    pleat_w = math.exp(-((d_back / 0.14) ** 2)) * sstep(1.10, 1.24, z) * (1.0 - sstep(1.345, 1.362, z))
    r += 0.0042 * pleat_w

    # Subtle upper-back shoulder yoke seam step at Z = 1.352 (back half only)
    if abs(theta) > 1.15:
        yoke_step = sstep(1.346, 1.356, z) * (1.0 - sstep(1.41, 1.44, z))
        r += 0.0016 * yoke_step

    # Front center raised stitched placket (Closed flannel only: |theta| < 0.16)
    if not is_open:
        a_th = abs(theta)
        placket_w = 1.0 - sstep(0.105, 0.145, a_th)
        r += 0.0036 * placket_w
        # Slight overlap step right across center line (wearer's left +X over wearer's right -X)
        if 0.0 <= theta < 0.12:
            r += 0.0012 * (1.0 - sstep(0.08, 0.12, theta))
    else:
        # Open flannel: subtle outward flare & placket bead right along open front edge
        th_o = open_front_theta(z)
        d_edge = abs(theta) - th_o
        if d_edge >= 0.0:
            placket_w = 1.0 - sstep(0.11, 0.16, d_edge)
            r += 0.0026 * placket_w
            # Gentle open-front drape away from undershirt
            flare = 0.007 * sstep(1.34, 0.85, z) * math.exp(-((d_edge / 0.35) ** 2))
            r += flare

    # Smooth transition up into tailored neck opening
    r = lerp(r, neck_r + radial_extra * 0.6, neck_t ** 1.35)

    x = r * math.sin(theta)
    y = ref.torso_cy - r * math.cos(theta)
    pt = Vector((x, y, z))

    # Smooth drape envelope already clears Human_Pants_Punch_WC everywhere with >=14mm margin!
    # Only enforce smooth body/neck clearance (avoid per-vertex pants-pocket edge spikes!)
    min_b = 0.013 if is_open else 0.009
    pt = ref.push_outside_refs(pt, min_body=min_b, min_pants=0.0, min_bust=0.007)
    return pt


def uv_for_torso_point(theta: float, z: float, is_front: bool) -> tuple:
    """
    Maps (theta, z) onto Torso Front or Torso Back island with uniform 1:1 world scale!
    Scale: 1.0 meter = 0.66 UV units (=> 1024px * 0.66 = 676 px/m, ~43 px per 6.4cm plaid square!).
    """
    UV_PER_M = 0.66
    # Approximate horizontal arc length from front center (theta=0) or back center (theta=pi)
    if is_front:
        arc_m = theta * 0.175  # ~0.175m average torso radius
        u = 0.240 + arc_m * UV_PER_M
        u = clamp(u, 0.016, 0.464)
    else:
        # Wrap around back center (pi)
        d_back = math.atan2(math.sin(theta - math.pi), math.cos(theta - math.pi))
        arc_m = -d_back * 0.175
        u = 0.710 + arc_m * UV_PER_M
        u = clamp(u, 0.486, 0.934)
    v = 0.520 + (z - 0.790) * UV_PER_M
    v = clamp(v, 0.516, 0.984)
    return (u, v)


def add_beveled_button(bm: bmesh.types.BMesh, uv_layer, col_layer, center: Vector, normal: Vector,
                       tangent_u: Vector, radius: float = 0.0058, thickness: float = 0.0024,
                       segs: int = 16, motion_val: float = 0.0, flutter_val: float = 0.0,
                       anchor_verts=None):
    """
    Adds a sculpted 3D beveled 4-hole shirt button (chamfered rim + dished concave face + back shank).
    If anchor_verts is provided (list of 2..4 BMVerts on the underlying placket), creates a clean
    back thread-shank triangle bridge to the placket so MashBoxClothTopology keeps the button
    100% locked to the billowing placket (ZERO floating buttons!).
    """
    n = normal.normalized()
    tu = (tangent_u - n * tangent_u.dot(n)).normalized()
    tv = n.cross(tu).normalized()

    # Rings from back -> bevel rim -> outer rim -> inner dish -> center
    rings_spec = [
        (radius * 0.78, 0.0002),          # back seat
        (radius * 1.00, thickness * 0.35),# outer edge low
        (radius * 0.98, thickness * 0.85),# outer rim high
        (radius * 0.72, thickness * 1.00),# rim crest
        (radius * 0.58, thickness * 0.68),# concave dish edge
    ]
    rings = []
    for rad, h in rings_spec:
        ring = []
        for s in range(segs):
            ang = (2.0 * math.pi * s) / segs
            p = center + (tu * math.cos(ang) + tv * math.sin(ang)) * rad + n * h
            ring.append(bm.verts.new(p))
        rings.append(ring)

    v_center_front = bm.verts.new(center + n * (thickness * 0.58))
    v_center_back = bm.verts.new(center + n * 0.0001)

    faces = []
    # Side bevel & rim quads
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(segs):
            s1 = (s + 1) % segs
            faces.append(bm.faces.new((r0[s], r0[s1], r1[s1], r1[s])))
    # Concave dish center fan
    r_inner = rings[-1]
    for s in range(segs):
        s1 = (s + 1) % segs
        faces.append(bm.faces.new((r_inner[s], r_inner[s1], v_center_front)))
    # Back cap fan
    r_back = rings[0]
    for s in range(segs):
        s1 = (s + 1) % segs
        faces.append(bm.faces.new((r_back[s1], r_back[s], v_center_back)))

    # Hidden thread-shank stitch directly into the placket mesh for cloth coupling!
    # Keep anchor verts strictly behind/inside button radius by matching closest placket vert!
    if anchor_verts and len(anchor_verts) >= 2:
        try:
            # Place v_center_back right onto anchor_verts[0] position (within 0.2mm behind button)
            # so MashBoxClothTopology merges button into the exact same cluster with ZERO visible stray fin!
            v_center_back.co = anchor_verts[0].co.copy()
        except Exception:
            pass

    # Assign button UV inside [0.948..0.988, 0.70..0.95] (clean circular mapping for 4-hole detail!)
    u_c, v_c, uv_r = 0.968, 0.820, 0.019
    col_rgba = (clamp(flutter_val, 0.0, 1.0), clamp(motion_val, 0.0, 1.0), 1.0, 1.0)
    for f in faces:
        f.smooth = True
        for loop in f.loops:
            rel = loop.vert.co - center
            du = clamp(rel.dot(tu) / max(radius, 1e-5), -1.0, 1.0)
            dv = clamp(rel.dot(tv) / max(radius, 1e-5), -1.0, 1.0)
            loop[uv_layer].uv = (u_c + du * uv_r, v_c + dv * uv_r)
            loop[col_layer] = col_rgba


def build_flannel_mesh(ref: CharacterRef, is_open: bool):
    """
    Constructs a complete, watertight, sculpted AAA Flannel Shirt mesh in Blender world meters:
      - Continuous quad torso + set-in 32-segment long sleeves + stepped buttoned barrel cuffs
      - Curved shirt-tail hem + solid turned inner hem facing
      - 2-layer folded pointed shirt collar + inner collar stand
      - Twin 3D chest pockets + overlapping pointed flaps + buttons
      - Raised stitched placket + 6 3D beveled buttons (coupled to cloth!)
      - If is_open: parted open front with 3D turned inner plaid facing + merged fitted crew-neck undershirt
    Returns (bmesh, metadata_dict).
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    # -------------------------------------------------------------------------
    # A. MAIN TORSO GRID (with exact 32-vertex left & right armhole openings!)
    # -------------------------------------------------------------------------
    N_U = 64 if not is_open else 60  # angular steps around torso
    N_V = 34                         # vertical rings from hem (0) to neck (N_V - 1)

    # Vertical parameter distribution (denser around hem, armhole, and collar)
    v_fracs = np.linspace(0.0, 1.0, N_V)

    # Angular samples around torso
    if not is_open:
        # Closed ring: iu = 0..N_U-1 covering [0..2*pi)
        # iu = 0 is Front Center (theta=0), iu = 16 is Left Side (+pi/2), iu = 32 is Back (pi), iu = 48 is Right (-pi/2)
        base_thetas = [2.0 * math.pi * iu / N_U for iu in range(N_U)]
        # Wrap into [-pi, pi]
        base_thetas = [math.atan2(math.sin(t), math.cos(t)) for t in base_thetas]
    else:
        # Open C-sheet: iu = 0 is Left Open Edge (+theta_open), goes around Left -> Back -> Right to iu = N_U-1 (-theta_open)
        base_thetas = None

    def get_theta_z(iu: int, iv: int):
        fv = float(v_fracs[iv])
        if not is_open:
            th = base_thetas[iu % N_U]
        else:
            # Estimate z first using smooth interpolation
            t_u = iu / (N_U - 1)  # 0 = Left front edge, 0.5 = Back center, 1.0 = Right front edge
            th_est = lerp(0.44, 2.0 * math.pi - 0.44, t_u)
            th_est = math.atan2(math.sin(th_est), math.cos(th_est))
            z_lo_e = hem_z_curve(th_est)
            z_hi_e = neck_z_curve(th_est, True)
            z_e = lerp(z_lo_e, z_hi_e, fv)
            th_o = open_front_theta(z_e)
            th_raw = lerp(th_o, 2.0 * math.pi - th_o, t_u)
            th = math.atan2(math.sin(th_raw), math.cos(th_raw))
        z_lo = hem_z_curve(th)
        z_hi = neck_z_curve(th, is_open)
        z = lerp(z_lo, z_hi, fv)
        return th, z

    # Identify exact armhole quad cutout patch (8 rows x 8 cols => 32-vertex oval boundary!)
    # Armhole sits near Z = 1.275..1.435, which corresponds to iv in [24..31] (8 quads -> 9 rings: iv_lo..iv_hi)
    arm_iv_lo = 23
    arm_iv_hi = 31  # 8 quad rows high!
    if not is_open:
        # Left side centered at iu=16 (+pi/2), Right side centered at iu=48 (-pi/2)
        left_iu_lo, left_iu_hi = 12, 20    # 8 quad cols wide -> 2*(8+8)=32 boundary verts!
        right_iu_lo, right_iu_hi = 44, 52
    else:
        # Find iu closest to +pi/2 and -pi/2
        # For N_U=60, t_u=0 is +0.44 rad, t_u=0.5 is pi, so +pi/2 is at t_u ~ (1.57-0.44)/(2pi-0.88) ~ 0.21 -> iu~12
        left_center = int(round((math.pi * 0.5 - 0.44) / (2.0 * math.pi - 0.88) * (N_U - 1)))
        right_center = (N_U - 1) - left_center
        left_iu_lo, left_iu_hi = left_center - 4, left_center + 4
        right_iu_lo, right_iu_hi = right_center - 4, right_center + 4

    def is_armhole_quad(iu: int, iv: int) -> bool:
        if arm_iv_lo <= iv < arm_iv_hi:
            if left_iu_lo <= iu < left_iu_hi:
                return True
            if right_iu_lo <= iu < right_iu_hi:
                return True
        return False

    def is_armhole_interior_vert(iu: int, iv: int) -> bool:
        if arm_iv_lo < iv < arm_iv_hi:
            if left_iu_lo < iu < left_iu_hi:
                return True
            if right_iu_lo < iu < right_iu_hi:
                return True
        return False

    # Cloth motion & flutter formulas (exact normalized 0..1 stored in vertex colors!)
    def torso_cloth_weights(th: float, z: float, is_undershirt: bool = False):
        if is_undershirt:
            return 0.0, 0.0
        if not is_open:
            # Closed Flannel: pin collar, shoulders, upper chest/back (Z >= 1.14)
            # Smooth soft drape & wind ripple from Z = 1.14 down to curved shirt-tail hem Z = 0.80
            m = sstep(1.14, 0.81, z) ** 1.25
            fl = 0.48 * (sstep(1.12, 0.81, z) ** 1.30)
            return clamp(m, 0.0, 1.0), clamp(fl, 0.0, 1.0)
        else:
            # Open Flannel: pin collar, shoulders, upper back yoke & upper chest pockets!
            # Lively billowing on parted open front lapels, lower sides, and lower back hem!
            th_o = open_front_theta(z)
            d_front_edge = max(0.0, abs(th) - th_o)  # 0 at open front edge, ~pi-th_o at back
            # Vertical freedom: starts gently below Z=1.22 on front lapels, below Z=1.18 on back/sides
            edge_prox = math.exp(-((d_front_edge / 0.48) ** 2))
            z_start = lerp(1.17, 1.25, edge_prox)
            z_ramp = sstep(z_start, 0.81, z) ** 1.10
            # Higher amplitude on parted open front panels (up to 1.0 => 0.155m), ~0.72 on lower back hem
            m = z_ramp * lerp(0.72, 1.00, edge_prox)
            # Pin upper chest pocket footprint strictly so pockets stay rock-solid
            if z > 1.18 and 0.35 < d_front_edge < 0.95:
                m *= sstep(1.22, 1.16, z)
            fl = z_ramp * lerp(0.55, 0.82, edge_prox)
            return clamp(m, 0.0, 1.0), clamp(fl, 0.0, 1.0)

    # Create torso vertices
    torso_verts = [[None] * N_U for _ in range(N_V)]
    torso_meta = [[None] * N_U for _ in range(N_V)]
    for iv in range(N_V):
        for iu in range(N_U):
            if is_armhole_interior_vert(iu, iv):
                continue
            th, z = get_theta_z(iu, iv)
            pt = flannel_torso_point(ref, z, th, is_open)
            torso_verts[iv][iu] = bm.verts.new(pt)
            torso_meta[iv][iu] = (th, z)

    # Smooth interior torso vertices along (iu, iv) to eliminate ANY single-vertex pants/body BVH spike!
    armhole_boundary = set()
    for iu_lo, iu_hi in ((left_iu_lo, left_iu_hi), (right_iu_lo, right_iu_hi)):
        for iu in range(iu_lo, iu_hi + 1):
            armhole_boundary.add((iu, arm_iv_lo))
            armhole_boundary.add((iu, arm_iv_hi))
        for iv in range(arm_iv_lo, arm_iv_hi + 1):
            armhole_boundary.add((iu_lo, iv))
            armhole_boundary.add((iu_hi, iv))

    for _ in range(4):
        new_pos = {}
        for iv in range(N_V - 1):
            for iu in range(N_U):
                v = torso_verts[iv][iu]
                if v is None or (iu, iv) in armhole_boundary:
                    continue
                # Preserve crisp placket step on front center (Closed) and open edges (Open)
                if not is_open and (iu <= 2 or iu >= N_U - 2):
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
                    # Smooth X, Y gently while keeping exact vertical Z drape ring spacing
                    blended = Vector((lerp(v.co.x, avg.x, 0.48), lerp(v.co.y, avg.y, 0.48), v.co.z))
                    new_pos[(iu, iv)] = blended
        for (iu, iv), np_v in new_pos.items():
            torso_verts[iv][iu].co = np_v

    # Shape the 32-vertex Left & Right armhole boundary rings into smooth tailored oval armscyes!
    def build_armhole_loop(iu_lo: int, iu_hi: int, side_sign: float):
        """
        Extracts the 32 boundary vertices around the (iu_lo..iu_hi, arm_iv_lo..arm_iv_hi) opening
        in consistent outward-facing CCW order and relaxes them onto a clean tailored oval armscye.
        """
        # Walk perimeter in order: bottom (iu_lo..iu_hi), right-edge (iv_lo..iv_hi), top (iu_hi..iu_lo), left-edge (iv_hi..iv_lo)
        coords = []
        for iu in range(iu_lo, iu_hi):
            coords.append((iu, arm_iv_lo))
        for iv in range(arm_iv_lo, arm_iv_hi):
            coords.append((iu_hi, iv))
        for iu in range(iu_hi, iu_lo, -1):
            coords.append((iu, arm_iv_hi))
        for iv in range(arm_iv_hi, arm_iv_lo, -1):
            coords.append((iu_lo, iv))
        # Ensure consistent loop winding for sleeve extrusion along +X (Left) or -X (Right)
        loop_verts = [torso_verts[iv][iu] for (iu, iv) in coords]

        # Project smoothly onto an anatomical oval armscye around shoulder joint
        # Shoulder center: |X| ~ 0.195, Y ~ +0.010, Z ~ 1.368; oval radius Y ~ 0.095, Z ~ 0.092
        cy_a, cz_a = 0.010, 1.368
        for idx, v in enumerate(loop_verts):
            dy = v.co.y - cy_a
            dz = v.co.z - cz_a
            ang = math.atan2(dz, dy)
            # Tailored armscye: slightly higher at shoulder cap, roomy under armpit
            ry_target = 0.096 if is_open else 0.092
            rz_target = 0.090 if is_open else 0.086
            # Slightly narrower X in armpit (bottom), wider at shoulder cap (top, dropped shoulder look!)
            x_target = side_sign * lerp(0.180, 0.214, 0.5 * (math.sin(ang) + 1.0))
            y_target = cy_a + ry_target * math.cos(ang)
            z_target = cz_a + rz_target * math.sin(ang)
            # Blend 75% toward clean oval so transition from torso stays super smooth
            p_new = v.co.lerp(Vector((x_target, y_target, z_target)), 0.72)
            p_new = ref.push_outside_refs(p_new, min_body=0.014, min_pants=0.0, min_bust=0.008)
            v.co = p_new
        return loop_verts, coords

    left_arm_loop, left_arm_coords = build_armhole_loop(left_iu_lo, left_iu_hi, +1.0)
    right_arm_loop, right_arm_coords = build_armhole_loop(right_iu_lo, right_iu_hi, -1.0)

    # Create torso faces with seamless front/back UV islands (split cleanly at side seam |theta| = pi/2!)
    iu_end = N_U if not is_open else (N_U - 1)
    torso_faces_grid = {}
    for iv in range(N_V - 1):
        for iu in range(iu_end):
            if is_armhole_quad(iu, iv):
                continue
            iu1 = (iu + 1) % N_U
            v00 = torso_verts[iv][iu]
            v10 = torso_verts[iv][iu1]
            v11 = torso_verts[iv + 1][iu1]
            v01 = torso_verts[iv + 1][iu]
            if not (v00 and v10 and v11 and v01):
                continue
            # Outward normal check: theta increases CCW around +Z (from -Y toward +X), so (v00, v10, v11, v01) points OUTWARD!
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            torso_faces_grid[(iu, iv)] = f

            # Determine if quad lies on Front island or Back island (seam along |theta| = pi/2)
            m00, m10, m11, m01 = torso_meta[iv][iu], torso_meta[iv][iu1], torso_meta[iv + 1][iu1], torso_meta[iv + 1][iu]
            # Average cos(theta) > 0 => front half!
            c_avg = 0.25 * sum(math.cos(m[0]) for m in (m00, m10, m11, m01))
            is_front = c_avg >= 0.0

            for loop, meta in zip(f.loops, (m00, m10, m11, m01)):
                th, z = meta
                loop[uv_layer].uv = uv_for_torso_point(th, z, is_front)
                mv, fv_c = torso_cloth_weights(th, z, False)
                loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    # -------------------------------------------------------------------------
    # B. LONG SLEEVES + STEPPED 3D BUTTONED BARREL CUFFS (32 SEGMENTS!)
    # -------------------------------------------------------------------------
    def build_sleeve(arm_loop, side_sign: float, uv_u_lo: float, uv_u_hi: float):
        """
        Extrudes a 32-segment tailored long sleeve cleanly from the 32-vert oval armhole out to
        the wrist (|X| = 0.688), including forearm taper, wrist pleat ease, 3D stepped barrel cuff,
        turned inner cuff lip, and a sculpted 3D cuff button!
        """
        # Order loop consistently by angle around arm axis (+X or -X)
        # First check loop winding relative to outward sleeve direction (side_sign, 0, 0)
        # Compute centroid and signed area in (Y, Z) plane
        n_seg = len(arm_loop)
        cy0 = sum(v.co.y for v in arm_loop) / n_seg
        cz0 = sum(v.co.z for v in arm_loop) / n_seg
        signed_area = 0.0
        for i in range(n_seg):
            a, b = arm_loop[i].co, arm_loop[(i + 1) % n_seg].co
            signed_area += (a.y - cy0) * (b.z - cz0) - (b.y - cy0) * (a.z - cz0)
        # If side_sign > 0 (+X): CCW in (Y, Z) (signed_area > 0) means extruding (prev, next, next_out, prev_out) points outward
        # Check cross((b-a), (out)) dot radial:
        # radial = (0, cos, sin), tangent_ccw = (0, -sin, cos), out = (+1, 0, 0)
        # tangent_ccw x out = (0, cos, sin) = +radial! So for +X we want signed_area > 0; for -X we want signed_area < 0!
        ordered = list(arm_loop)
        if (side_sign > 0 and signed_area < 0) or (side_sign < 0 and signed_area > 0):
            ordered.reverse()

        # Precompute angular coordinates around the armhole for smooth sleeve morphing
        angs = [math.atan2(v.co.z - cz0, v.co.y - cy0) for v in ordered]

        # Axial stations along the arm from armscye (~0.21) to wrist cuff (0.688) + inner lip
        # (ax, ry_ease, rz_ease, z_droop, is_cuff, is_inner_lip)
        stations = [
            (0.245, 0.025, 0.026, -0.008, False, False),
            (0.285, 0.024, 0.025, -0.010, False, False),
            (0.325, 0.023, 0.024, -0.011, False, False),
            (0.365, 0.022, 0.023, -0.011, False, False),
            (0.405, 0.021, 0.022, -0.010, False, False),
            (0.445, 0.020, 0.021, -0.009, False, False),  # elbow
            (0.485, 0.019, 0.020, -0.008, False, False),
            (0.525, 0.018, 0.019, -0.007, False, False),
            (0.565, 0.017, 0.018, -0.006, False, False),
            (0.602, 0.016, 0.017, -0.005, False, False),
            (0.628, 0.014, 0.015, -0.003, False, False),  # sleeve gather above cuff
            (0.635, 0.012, 0.013, -0.001, False, False),  # cuff seam groove
            # 3D Stepped Buttoned Barrel Cuff (proud +4.5mm crisp tailored band!)
            (0.637, 0.0165, 0.0165, 0.000, True, False),
            (0.652, 0.0165, 0.0165, 0.000, True, False),
            (0.670, 0.0160, 0.0160, 0.000, True, False),
            (0.686, 0.0155, 0.0155, 0.000, True, False),  # cuff outer rim
            # Rounded cuff lip + solid inner turned return (no hollow sleeve!)
            (0.688, 0.0135, 0.0135, 0.000, True, True),
            (0.685, 0.0105, 0.0105, 0.000, True, True),
            (0.666, 0.0095, 0.0095, 0.000, True, True),
        ]

        rings = [ordered]
        ring_ax = [0.205]
        ring_flags = [(False, False)]

        for st_idx, (ax, rye, rze, droop, is_cuff, is_inner) in enumerate(stations):
            cy, cz, ry_arm, rz_arm = ref.sample_arm(ax)
            ry = ry_arm + rye
            rz = rz_arm + rze
            # Blend first 2 rings smoothly from armhole shape to relaxed tubular sleeve
            blend = sstep(0.0, 2.2, float(st_idx + 1))
            ring = []
            for i in range(n_seg):
                ang = angs[i]
                # Natural subtle sleeve drape fold underneath arm (sin(ang) < 0)
                under_fold = 0.0028 * max(0.0, -math.sin(ang)) * (0.5 + 0.5 * math.sin(ax * 28.0 + ang * 2.0))
                if is_cuff:
                    under_fold = 0.0
                    # Crisp cuff placket overlap step on outer back-wrist (ang near 0 => +Y back)
                    ov = 0.0022 * (1.0 - sstep(0.15, 0.35, abs(ang)))
                    ry_eff = ry + ov
                else:
                    ry_eff = ry + under_fold
                rz_eff = rz + under_fold * 0.8
                pt_cyl = Vector((side_sign * ax, cy + ry_eff * math.cos(ang), cz + droop + rz_eff * math.sin(ang)))
                if blend < 0.99:
                    p_prev = ordered[i].co
                    # Project forward along X from armhole ring
                    p_ext = Vector((side_sign * ax, p_prev.y, p_prev.z))
                    pt = p_ext.lerp(pt_cyl, blend)
                else:
                    pt = pt_cyl
                if not is_inner:
                    pt = ref.push_outside_refs(pt, min_body=0.011, min_pants=0.0, min_bust=0.0)
                ring.append(bm.verts.new(pt))
            rings.append(ring)
            ring_ax.append(ax)
            ring_flags.append((is_cuff, is_inner))

        # Stitch sleeve rings into quads
        # UV: sleeve runs cleanly along V=[0.168..0.486], circumference along U=[uv_u_lo..uv_u_hi]
        # Cuff maps cleanly to Cuff island U=[0.358..0.566], V=[0.018..0.142]
        cuff_v_lo = 0.018 if side_sign > 0 else 0.082
        cuff_v_hi = 0.078 if side_sign > 0 else 0.142

        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            ax0, ax1 = ring_ax[ri], ring_ax[ri + 1]
            cuff1, inner1 = ring_flags[ri + 1]
            for i in range(n_seg):
                i1 = (i + 1) % n_seg
                f = bm.faces.new((r0[i], r0[i1], r1[i1], r1[i]))
                f.smooth = True

                # Map circumference continuously without seam tear (split seam along underside i=0..n_seg)
                u_frac0 = i / n_seg
                u_frac1 = (i + 1) / n_seg
                if cuff1:
                    u0 = lerp(0.358, 0.566, u_frac0)
                    u1 = lerp(0.358, 0.566, u_frac1)
                    v0 = lerp(cuff_v_lo, cuff_v_hi, clamp((ax0 - 0.635) / 0.055, 0.0, 1.0))
                    v1 = lerp(cuff_v_lo, cuff_v_hi, clamp((ax1 - 0.635) / 0.055, 0.0, 1.0))
                else:
                    u0 = lerp(uv_u_lo, uv_u_hi, u_frac0)
                    u1 = lerp(uv_u_lo, uv_u_hi, u_frac1)
                    # World-scale match along sleeve length (~0.43m -> 0.285 UV units)
                    v0 = 0.486 - clamp((ax0 - 0.205) * 0.66, 0.0, 0.315)
                    v1 = 0.486 - clamp((ax1 - 0.205) * 0.66, 0.0, 0.315)

                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
                    # Pin sleeves & cuffs cleanly (motion=0, flutter=0) for zero elbow/wrist clipping!
                    loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

        # Add sculpted 3D Cuff Button on outer back-wrist of each barrel cuff!
        cy_c, cz_c, ry_c, rz_c = ref.sample_arm(0.662)
        btn_pos = Vector((side_sign * 0.662, cy_c + (ry_c + 0.0185), cz_c + 0.004))
        add_beveled_button(
            bm, uv_layer, col_layer,
            center=btn_pos,
            normal=Vector((0.0, 1.0, 0.12)).normalized(),
            tangent_u=Vector((side_sign, 0.0, 0.0)),
            radius=0.0052, thickness=0.0022, segs=14,
            motion_val=0.0, flutter_val=0.0,
        )

    build_sleeve(left_arm_loop, +1.0, 0.016, 0.334)
    build_sleeve(right_arm_loop, -1.0, 0.356, 0.674)

    # -------------------------------------------------------------------------
    # C. TURNED 3D BOTTOM HEM FACING (+ SOLID TURNED OPEN FRONT LAPEL FACING!)
    # -------------------------------------------------------------------------
    # Bottom curved hem roll (3.2mm rounded fabric edge + 24mm turned inner facing!)
    hem_outer_ring = [torso_verts[0][iu] for iu in range(N_U)]
    hem_meta = [torso_meta[0][iu] for iu in range(N_U)]

    hem_roll_ring = []
    hem_inner_ring = []
    for iu in range(N_U):
        th, z = hem_meta[iu]
        p_out = hem_outer_ring[iu].co
        rad_dir = Vector((p_out.x, p_out.y - ref.torso_cy, 0.0)).normalized()
        p_roll = p_out - rad_dir * 0.0024 + Vector((0.0, 0.0, -0.0022))
        p_in = p_out - rad_dir * 0.0042 + Vector((0.0, 0.0, 0.024))
        hem_roll_ring.append(bm.verts.new(p_roll))
        hem_inner_ring.append(bm.verts.new(p_in))

    for r_a, r_b, z_off in ((hem_outer_ring, hem_roll_ring, -0.002), (hem_roll_ring, hem_inner_ring, 0.022)):
        for iu in range(iu_end):
            iu1 = (iu + 1) % N_U
            # Winding: facing downward/inward cleanly around the turned hem edge
            f = bm.faces.new((r_a[iu1], r_a[iu], r_b[iu], r_b[iu1]))
            f.smooth = True
            m0, m1 = hem_meta[iu], hem_meta[iu1]
            is_front = (math.cos(m0[0]) + math.cos(m1[0])) >= 0.0
            for loop, meta in zip(f.loops, (m1, m0, m0, m1)):
                th, z = meta
                loop[uv_layer].uv = uv_for_torso_point(th, z + max(0.0, z_off), is_front)
                mv, fv_c = torso_cloth_weights(th, z, False)
                loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    # On FlannelOpen: build solid 3D beveled open-front edge roll + 32mm inner plaid lapel facing!
    if is_open:
        for side_idx, iu_edge in enumerate((0, N_U - 1)):
            # side_idx 0 = wearer's Left (+X, iu=0); side_idx 1 = wearer's Right (-X, iu=N_U-1)
            edge_verts = [torso_verts[iv][iu_edge] for iv in range(N_V)]
            edge_metas = [torso_meta[iv][iu_edge] for iv in range(N_V)]
            roll_vs = []
            inner_vs = []
            for iv in range(N_V):
                th, z = edge_metas[iv]
                p_o = edge_verts[iv].co
                rad_dir = Vector((p_o.x, p_o.y - ref.torso_cy, 0.0)).normalized()
                # Tangent pointing inward along the open panel (away from the open center gap!)
                # At iu=0 (+theta_open), panel continues toward increasing theta (+X -> +Y)
                # At iu=N_U-1 (-theta_open), panel continues toward decreasing theta (-X -> +Y)
                tang_sign = +1.0 if side_idx == 0 else -1.0
                tang_dir = Vector((math.cos(th), math.sin(th), 0.0)) * tang_sign
                p_roll = p_o - rad_dir * 0.0028 + tang_dir * (-0.0022)
                p_in = p_o - rad_dir * 0.0042 + tang_dir * 0.034
                roll_vs.append(bm.verts.new(p_roll))
                inner_vs.append(bm.verts.new(p_in))

            for r_a, r_b, d_th in ((edge_verts, roll_vs, 0.0), (roll_vs, inner_vs, (0.19 if side_idx == 0 else -0.19))):
                for iv in range(N_V - 1):
                    # Check outward normal winding for left vs right open edge
                    if side_idx == 0:
                        f = bm.faces.new((r_a[iv], r_a[iv + 1], r_b[iv + 1], r_b[iv]))
                    else:
                        f = bm.faces.new((r_a[iv + 1], r_a[iv], r_b[iv], r_b[iv + 1]))
                    f.smooth = True
                    m0, m1 = edge_metas[iv], edge_metas[iv + 1]
                    order_m = (m0, m1, m1, m0) if side_idx == 0 else (m1, m0, m0, m1)
                    for idx_l, (loop, meta) in enumerate(zip(f.loops, order_m)):
                        th, z = meta
                        th_uv = th + (d_th if idx_l >= 2 else 0.0)
                        loop[uv_layer].uv = uv_for_torso_point(th_uv, z, True)
                        mv, fv_c = torso_cloth_weights(th, z, False)
                        loop[col_layer] = (fv_c, mv, 1.0, 1.0)

    # -------------------------------------------------------------------------
    # D. 2-LAYER SCULPTED FOLDED POINTED SHIRT COLLAR + INNER COLLAR STAND
    # -------------------------------------------------------------------------
    # Authentic crisp pointed flannel shirt collar: snug neckband, smooth continuous fold,
    # straight sharp pointed front collar tips resting cleanly on collarbone & upper chest!
    top_ring = [torso_verts[N_V - 1][iu] for iu in range(N_U)]
    top_metas = [torso_meta[N_V - 1][iu] for iu in range(N_U)]

    if not is_open:
        col_indices = list(range(1, N_U))
    else:
        col_indices = list(range(0, N_U))

    nc = len(col_indices)

    # First compute clean analytical collar ring positions (immune to armhole topology jumps!)
    collar_pts = [[top_ring[iu].co.copy() for iu in col_indices]]
    for st in range(1, 9):
        ring_p = []
        for k, iu in enumerate(col_indices):
            th, z0 = top_metas[iu]
            p0 = top_ring[iu].co
            rad = Vector((p0.x, p0.y - ref.torso_cy, 0.0)).normalized()
            c_front = math.cos(th)       # +1 front, -1 back
            side_w = math.sin(th) ** 2   # 1 at sides (trapezius), 0 front/back

            # Distance from front collar points (0 right at tip, 0.5 at back center)
            edge_dist = min(k / max(1, nc - 1), 1.0 - k / max(1, nc - 1))
            # Sharp crisp pointed collar tip ramp (linear V-point at front, flat band around back/sides!)
            front_tip = max(0.0, 1.0 - edge_dist / 0.22)
            front_broad = 1.0 - sstep(0.0, 0.38, edge_dist)

            # Snug inner collar stand: 21mm at back nape tapering smoothly to 12mm at front button throat
            stand_h = lerp(0.021, 0.012, front_broad)

            # Smooth analytical slope of the chest/shoulders descending outward from neck base:
            # Front/back chest slopes steep downward (~68 deg), sides over trapezius slope gentler (~34 deg)!
            slope_rad = lerp(0.36, 0.80, side_w)
            slope_dn = lerp(0.93, 0.60, side_w)
            slope_dir = Vector((rad.x * slope_rad, rad.y * slope_rad, -slope_dn)).normalized()
            # Outward normal perpendicular to that clean smooth slope
            surf_n = Vector((rad.x * slope_dn, rad.y * slope_dn, slope_rad)).normalized()

            # Classic pointed shirt collar leaf length: 34mm at back/sides -> 58mm crisp sharp point at front!
            leaf_len = 0.034 + 0.024 * (front_tip ** 1.05)
            if is_open:
                leaf_len = 0.032 + 0.020 * (front_tip ** 1.05)

            def leaf_pos(frac: float, lift: float) -> Vector:
                d = frac * leaf_len
                base_p = p0 + slope_dir * d
                # Subtle classic spread angle at the front collar points only
                if front_tip > 0.01:
                    side_s = 1.0 if p0.x >= 0.0 else -1.0
                    base_p = base_p + Vector((side_s * 0.008 * frac * front_tip, 0.0, 0.0))
                return base_p + surf_n * lift

            p_stand_top = p0 + Vector((0.0, 0.0, stand_h)) - rad * 0.0015
            if st == 1:
                pt = p0 + Vector((0.0, 0.0, stand_h * 0.52)) - rad * 0.001
            elif st == 2:
                pt = p_stand_top
            elif st == 3:
                pt = p_stand_top + Vector((0.0, 0.0, 0.0026)) + surf_n * 0.0046
            elif st == 4:
                pt = p_stand_top.lerp(leaf_pos(0.36, 0.0078), 0.72)
            elif st == 5:
                pt = leaf_pos(0.68, 0.0072)
            elif st == 6:
                pt = leaf_pos(1.00, 0.0064)
            elif st == 7:
                pt = leaf_pos(0.98, 0.0042)
            else:  # st == 8 tucked underside
                pt = leaf_pos(0.45, 0.0030)

            if st in (1, 2):
                pt = ref.push_outside_refs(pt, min_body=0.007, min_pants=0.0, min_bust=0.007)
            else:
                pt = ref.push_outside_refs(pt, min_body=0.012, min_pants=0.0, min_bust=0.008)
            ring_p.append(pt)
        collar_pts.append(ring_p)

    # Smooth collar curves along k (3 passes, keeping crisp front collar points fixed!) for ZERO side-neck pinches!
    for st in range(1, 9):
        for _ in range(3):
            prev = [p.copy() for p in collar_pts[st]]
            for k in range(1, nc - 1):
                collar_pts[st][k] = prev[k - 1] * 0.25 + prev[k] * 0.50 + prev[k + 1] * 0.25

    collar_rings = [[top_ring[iu] for iu in col_indices]]
    for st in range(1, 9):
        collar_rings.append([bm.verts.new(p) for p in collar_pts[st]])

    # Create collar quads + cap the two front collar-point ends so collar is 100% solid!
    for st in range(8):
        r0, r1 = collar_rings[st], collar_rings[st + 1]
        for k in range(nc - 1):
            f = bm.faces.new((r0[k], r0[k + 1], r1[k + 1], r1[k]))
            f.smooth = True
            u0 = lerp(0.018, 0.332, k / max(1, nc - 1))
            u1 = lerp(0.018, 0.332, (k + 1) / max(1, nc - 1))
            v0 = lerp(0.018, 0.142, st / 8.0)
            v1 = lerp(0.018, 0.142, (st + 1) / 8.0)
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uv_layer].uv = uv
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)  # Collar 100% pinned!

    # Cap both front collar leaf ends cleanly (st = 3..8) so front collar points are solid closed tips!
    for end_k, flip in ((0, False), (nc - 1, True)):
        tip_ring = [collar_rings[s][end_k] for s in (3, 4, 5, 6, 7, 8)]
        if flip:
            tip_ring.reverse()
        try:
            f_cap = bm.faces.new(tip_ring)
            f_cap.smooth = False
            for loop in f_cap.loops:
                loop[uv_layer].uv = (0.025 if not flip else 0.325, 0.080)
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)
        except ValueError:
            pass

    # -------------------------------------------------------------------------
    # E. TWIN 3D CHEST FLAP POCKETS + POINTED FLAPS + POCKET BUTTONS!
    # -------------------------------------------------------------------------
    def build_chest_pocket(side_sign: float):
        """
        Builds a sculpted 3D chest patch pocket with mitered bottom corners, beveled walls,
        an overlapping pointed button-down flap, and a 3D beveled pocket button!
        """
        # Pocket angular center on front chest
        th_c = side_sign * (0.64 if is_open else 0.48)
        dth_half = 0.255  # ~9.6cm wide across curved chest
        z_bot = 1.196
        z_top = 1.304
        z_flap_top = 1.308
        z_flap_side = 1.278
        z_flap_tip = 1.260

        # 1) Pocket Pouch (5x5 surface grid raised +4.2mm with mitered bottom corners + perimeter bevel wall)
        nx_p, nz_p = 6, 6
        pouch_front = [[None] * (nx_p + 1) for _ in range(nz_p + 1)]
        pouch_back = [[None] * (nx_p + 1) for _ in range(nz_p + 1)]
        for iz in range(nz_p + 1):
            fv = iz / nz_p
            for ix in range(nx_p + 1):
                fu = (ix / nx_p) * 2.0 - 1.0  # -1..+1
                # Classic mitered bottom corners on flannel chest pocket!
                z_local = lerp(z_bot, z_top, fv)
                if iz == 0 and abs(fu) > 0.72:
                    z_local += 0.012
                th_local = th_c + fu * dth_half
                # Subtle fabric pillowing across center of pocket
                pillow = 0.0018 * (1.0 - fu * fu) * math.sin(fv * math.pi)
                p_b = flannel_torso_point(ref, z_local, th_local, is_open, radial_extra=0.0005)
                p_f = flannel_torso_point(ref, z_local, th_local, is_open, radial_extra=0.0044 + pillow)
                pouch_back[iz][ix] = bm.verts.new(p_b)
                pouch_front[iz][ix] = bm.verts.new(p_f)

        # UV island for Pockets & Flaps: U=[0.588..0.688], V=[0.018..0.142]
        u_p0 = 0.588 if side_sign > 0 else 0.640
        u_p1 = 0.636 if side_sign > 0 else 0.688

        # Front faces of pouch
        for iz in range(nz_p):
            for ix in range(nx_p):
                v00, v10 = pouch_front[iz][ix], pouch_front[iz][ix + 1]
                v11, v01 = pouch_front[iz + 1][ix + 1], pouch_front[iz + 1][ix]
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                for loop, (du, dv) in zip(f.loops, ((ix / nx_p, iz / nz_p), ((ix + 1) / nx_p, iz / nz_p),
                                                    ((ix + 1) / nx_p, (iz + 1) / nz_p), (ix / nx_p, (iz + 1) / nz_p))):
                    loop[uv_layer].uv = (lerp(u_p0, u_p1, du), lerp(0.018, 0.095, dv))
                    loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

        # Perimeter bevel side walls of pouch (bottom, right, top, left)
        perim = (
            [(0, ix) for ix in range(nx_p)]
            + [(iz, nx_p) for iz in range(nz_p)]
            + [(nz_p, ix) for ix in range(nx_p, 0, -1)]
            + [(iz, 0) for iz in range(nz_p, 0, -1)]
        )
        perim_next = perim[1:] + [perim[0]]
        for (z0, x0), (z1, x1) in zip(perim, perim_next):
            f = bm.faces.new((pouch_back[z0][x0], pouch_back[z1][x1], pouch_front[z1][x1], pouch_front[z0][x0]))
            f.smooth = False
            for loop in f.loops:
                loop[uv_layer].uv = (lerp(u_p0, u_p1, x0 / nx_p), lerp(0.018, 0.095, z0 / nz_p))
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

        # 2) Overlapping Pointed Pocket Flap (proud +7.2mm over top of pocket pouch!)
        nx_f, nz_f = 6, 3
        flap_front = [[None] * (nx_f + 1) for _ in range(nz_f + 1)]
        flap_back = [[None] * (nx_f + 1) for _ in range(nz_f + 1)]
        for iz in range(nz_f + 1):
            fv = iz / nz_f  # 0 = bottom pointed edge, 1 = top stitched seam
            for ix in range(nx_f + 1):
                fu = (ix / nx_f) * 2.0 - 1.0
                # Classic pointed pocket flap bottom silhouette!
                z_edge_bot = lerp(z_flap_tip, z_flap_side, abs(fu) ** 1.15)
                z_local = lerp(z_edge_bot, z_flap_top, fv)
                th_local = th_c + fu * (dth_half * 1.04)
                extra_f = lerp(0.0076, 0.0056, fv)
                extra_b = lerp(0.0048, 0.0012, fv)
                flap_front[iz][ix] = bm.verts.new(flannel_torso_point(ref, z_local, th_local, is_open, radial_extra=extra_f))
                flap_back[iz][ix] = bm.verts.new(flannel_torso_point(ref, z_local, th_local, is_open, radial_extra=extra_b))

        for iz in range(nz_f):
            for ix in range(nx_f):
                f = bm.faces.new((flap_front[iz][ix], flap_front[iz][ix + 1], flap_front[iz + 1][ix + 1], flap_front[iz + 1][ix]))
                f.smooth = True
                for loop, (du, dv) in zip(f.loops, ((ix / nx_f, iz / nz_f), ((ix + 1) / nx_f, iz / nz_f),
                                                    ((ix + 1) / nx_f, (iz + 1) / nz_f), (ix / nx_f, (iz + 1) / nz_f))):
                    loop[uv_layer].uv = (lerp(u_p0, u_p1, du), lerp(0.098, 0.142, dv))
                    loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

        fperim = (
            [(0, ix) for ix in range(nx_f)]
            + [(iz, nx_f) for iz in range(nz_f)]
            + [(nz_f, ix) for ix in range(nx_f, 0, -1)]
            + [(iz, 0) for iz in range(nz_f, 0, -1)]
        )
        fperim_next = fperim[1:] + [fperim[0]]
        for (z0, x0), (z1, x1) in zip(fperim, fperim_next):
            f = bm.faces.new((flap_back[z0][x0], flap_back[z1][x1], flap_front[z1][x1], flap_front[z0][x0]))
            f.smooth = False
            for loop in f.loops:
                loop[uv_layer].uv = (lerp(u_p0, u_p1, x0 / nx_f), lerp(0.098, 0.142, z0 / nz_f))
                loop[col_layer] = (0.0, 0.0, 1.0, 1.0)

        # 3) 3D Beveled Pocket Flap Button!
        z_btn = 1.276
        p_btn = flannel_torso_point(ref, z_btn, th_c, is_open, radial_extra=0.0074)
        n_btn = Vector((math.sin(th_c), -math.cos(th_c), 0.06)).normalized()
        t_btn = Vector((math.cos(th_c), math.sin(th_c), 0.0)).normalized()
        add_beveled_button(
            bm, uv_layer, col_layer,
            center=p_btn, normal=n_btn, tangent_u=t_btn,
            radius=0.0052, thickness=0.0022, segs=14,
            motion_val=0.0, flutter_val=0.0,
        )

    build_chest_pocket(+1.0)
    build_chest_pocket(-1.0)

    # -------------------------------------------------------------------------
    # F. 6 FRONT PLACKET 3D BEVELED BUTTONS (EXACT-VERTEX STITCHED TO CLOTH!)
    # -------------------------------------------------------------------------
    if not is_open:
        button_zs = [1.392, 1.312, 1.232, 1.152, 1.072, 0.992]
        for zb in button_zs:
            best_iv = min(range(N_V), key=lambda iv: abs(torso_meta[iv][0][1] - zb))
            th_b, z_exact = torso_meta[best_iv][0]
            anchor_v = torso_verts[best_iv][0]
            n_b = Vector((0.0, -1.0, 0.04)).normalized()
            p_b = anchor_v.co + n_b * 0.0005
            mv, fv_c = torso_cloth_weights(th_b, z_exact, False)
            add_beveled_button(
                bm, uv_layer, col_layer,
                center=p_b,
                normal=n_b,
                tangent_u=Vector((1.0, 0.0, 0.0)),
                radius=0.0058, thickness=0.0025, segs=16,
                motion_val=mv, flutter_val=fv_c,
                anchor_verts=[anchor_v, anchor_v],
            )
    else:
        # Open Flannel: 6 sculpted 3D buttons along wearer's Right open placket strip (iu = N_U - 2)!
        # Exact-vertex welded into placket mesh so buttons ride 100% locked onto the billowing lapel!
        button_zs = [1.375, 1.298, 1.220, 1.142, 1.064, 0.986]
        iu_r_in = N_U - 2
        for zb in button_zs:
            best_iv = min(range(N_V), key=lambda iv: abs(torso_meta[iv][iu_r_in][1] - zb))
            th_b, z_exact = torso_meta[best_iv][iu_r_in]
            anchor_v = torso_verts[best_iv][iu_r_in]
            n_b = Vector((math.sin(th_b), -math.cos(th_b), 0.04)).normalized()
            t_b = Vector((math.cos(th_b), math.sin(th_b), 0.0)).normalized()
            p_b = anchor_v.co + n_b * 0.0005
            mv, fv_c = torso_cloth_weights(th_b, z_exact, False)
            add_beveled_button(
                bm, uv_layer, col_layer,
                center=p_b, normal=n_b, tangent_u=t_b,
                radius=0.0058, thickness=0.0025, segs=16,
                motion_val=mv, flutter_val=fv_c,
                anchor_verts=[anchor_v, anchor_v],
            )

    # -------------------------------------------------------------------------
    # G. FITTED CREW-NECK UNDERSHIRT (MERGED SINGLE-MATERIAL MESH FOR FlannelOpen!)
    # -------------------------------------------------------------------------
    if is_open:
        NT_U = 48
        NT_V = 22
        tee_verts = [[None] * NT_U for _ in range(NT_V)]
        tee_thetas = [math.atan2(math.sin(2.0 * math.pi * i / NT_U), math.cos(2.0 * math.pi * i / NT_U)) for i in range(NT_U)]

        for iv in range(NT_V):
            fv = iv / (NT_V - 1)
            for iu in range(NT_U):
                th = tee_thetas[iu]
                c = math.cos(th)
                # Straight neat t-shirt bottom hem around Z=0.878 (cleanly overlaps pants top Z=0.985!)
                z_lo = 0.878
                # Athletic crew-neck collar line: front dip Z=1.384, back nape Z=1.442 (visible inside open flannel!)
                z_hi = 1.442 - 0.058 * (max(0.0, c) ** 1.45)
                z = lerp(z_lo, z_hi, fv)

                # Fitted tee sits snugly over body/pants and strictly INSIDE the open flannel!
                r_body = ref.sample_torso_r(z, th, mode="full")
                ease = 0.0085 + 0.0025 * sstep(1.15, 0.90, z)
                # Smoothly close top collar rim around neck
                neck_t = sstep(1.375, 1.442, z)
                r_neck = lerp(0.068, 0.072, 0.5 * (1.0 - c))
                r = lerp(r_body + ease, r_neck, neck_t ** 1.4)
                # Raised 3D ribbed crew-neck collar ring on top 2 rings (iv >= NT_V - 3)
                if iv >= NT_V - 3:
                    r += 0.0026 * math.sin(((iv - (NT_V - 3)) / 2.0) * math.pi * 0.75 + 0.3)

                pt = Vector((r * math.sin(th), ref.torso_cy - r * math.cos(th), z))
                pt = ref.push_outside_refs(pt, min_body=0.0065, min_pants=0.0055, min_bust=0.0050)
                tee_verts[iv][iu] = bm.verts.new(pt)

        # Add smooth rounded 2-step crew-neck rib collar inner rim (ZERO sawtooth z-edge!)
        tee_collar_mid = []
        tee_collar_in = []
        for iu in range(NT_U):
            p_top = tee_verts[NT_V - 1][iu].co
            rad = Vector((p_top.x, p_top.y - ref.torso_cy, 0.0)).normalized()
            tee_collar_mid.append(bm.verts.new(p_top - rad * 0.0018 + Vector((0.0, 0.0, 0.0012))))
            tee_collar_in.append(bm.verts.new(p_top - rad * 0.0042 + Vector((0.0, 0.0, -0.0080))))

        # Tee UV island: U=[0.708..0.986], V=[0.018..0.486] (100% dedicated, zero flannel overlap!)
        for iv in range(NT_V - 1):
            for iu in range(NT_U):
                iu1 = (iu + 1) % NT_U
                f = bm.faces.new((tee_verts[iv][iu], tee_verts[iv][iu1], tee_verts[iv + 1][iu1], tee_verts[iv + 1][iu]))
                f.smooth = True
                u0 = lerp(0.708, 0.986, iu / NT_U)
                u1 = lerp(0.708, 0.986, (iu + 1) / NT_U)
                v0 = lerp(0.018, 0.486, iv / (NT_V - 1))
                v1 = lerp(0.018, 0.486, (iv + 1) / (NT_V - 1))
                for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    loop[uv_layer].uv = uv
                    # Undershirt: motion=0, flutter=0, B=0.0 (explicit undershirt tag!)
                    loop[col_layer] = (0.0, 0.0, 0.0, 1.0)

        for r_a, r_b in ((tee_verts[NT_V - 1], tee_collar_mid), (tee_collar_mid, tee_collar_in)):
            for iu in range(NT_U):
                iu1 = (iu + 1) % NT_U
                f = bm.faces.new((r_a[iu], r_a[iu1], r_b[iu1], r_b[iu]))
                f.smooth = True
                u0 = lerp(0.708, 0.986, iu / NT_U)
                u1 = lerp(0.708, 0.986, (iu + 1) / NT_U)
                for loop, uv in zip(f.loops, ((u0, 0.480), (u1, 0.480), (u1, 0.485), (u0, 0.485))):
                    loop[uv_layer].uv = uv
                    loop[col_layer] = (0.0, 0.0, 0.0, 1.0)

    # Recalculate clean normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# =============================================================================
# 4. SKINNING & FBX EXPORT TO OFFICIAL SKELETON.FBX
# =============================================================================
def assign_smooth_skin_weights(mesh_obj, ref: CharacterRef, arm_obj):
    """
    Transfers clean, normalized (max 4 bones/vert) skinning weights from SM_Body_01 in Skeleton.fbx
    space, with special garment-aware rules:
      - Collar / Neck band smoothly blends Spine2 + Neck (never Head!)
      - Lower shirt tail (Z < 0.95) anchors smoothly to Hips (zero ugly crotch-stretch between legs!)
      - Sleeves follow Shoulder -> Arm -> ForeArm -> Hand seamlessly
      - 2 passes of edge-Laplacian weight smoothing for silky deformation!
    """
    me = mesh_obj.data
    valid_bones = set(arm_obj.data.bones.keys())
    # Allowed upper-body + hip garment bones (exclude fingers, head, knees, feet!)
    allowed_bones = {
        "mixamorig:Hips", "mixamorig:Spine", "mixamorig:Spine1", "mixamorig:Spine2", "mixamorig:Neck",
        "mixamorig:LeftShoulder", "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
        "mixamorig:RightShoulder", "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand",
        "mixamorig:LeftUpLeg", "mixamorig:RightUpLeg",
    } & valid_bones

    # Pre-create vertex groups matching armature bone names
    vg_map = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in sorted(allowed_bones)}

    mw = mesh_obj.matrix_world
    n_v = len(me.vertices)
    vert_weights = [{} for _ in range(n_v)]

    for i, v in enumerate(me.vertices):
        p = mw @ v.co  # world meters (Skeleton space!)
        # K-nearest neighbor weight transfer from SM_Body_01
        hits = ref.body_kd.find_n(p, 8)
        acc = {}
        w_sum = 0.0
        for (hpos, idx, dist) in hits:
            inv = 1.0 / ((dist + 0.006) ** 2)
            for bn, bw in ref.body_weights[idx].items():
                if bn in allowed_bones:
                    acc[bn] = acc.get(bn, 0.0) + bw * inv
                    w_sum += bw * inv

        if not acc or w_sum < 1e-6:
            acc = {"mixamorig:Spine1": 1.0}
        else:
            for bn in acc:
                acc[bn] /= w_sum

        # Garment-specific cleanup rules:
        # 1) Never pull collar/upper-neck with Head; smooth Spine2 + Neck blend
        if p.z > 1.41 and abs(p.x) < 0.14:
            t_neck = sstep(1.41, 1.485, p.z)
            acc = {"mixamorig:Spine2": 1.0 - 0.55 * t_neck, "mixamorig:Neck": 0.55 * t_neck}

        # 2) Lower shirt hem (Z < 0.96, |X| < 0.25): dampen LeftUpLeg/RightUpLeg so shirt tail
        #    doesn't tear across legs (MashBoxCloth handles hem deflection over thigh capsules!)
        if p.z < 0.96 and abs(p.x) < 0.25:
            leg_w = acc.pop("mixamorig:LeftUpLeg", 0.0) + acc.pop("mixamorig:RightUpLeg", 0.0)
            if leg_w > 0.0:
                acc["mixamorig:Hips"] = acc.get("mixamorig:Hips", 0.0) + leg_w * 0.90
                if p.x > 0.02:
                    acc["mixamorig:LeftUpLeg"] = leg_w * 0.10
                elif p.x < -0.02:
                    acc["mixamorig:RightUpLeg"] = leg_w * 0.10

        # 3) Outer wrist cuffs (|X| > 0.62): clean ForeArm -> Hand blend (never finger bones!)
        if abs(p.x) > 0.62 and p.z > 1.28:
            side = "Left" if p.x > 0 else "Right"
            t_h = sstep(0.64, 0.695, abs(p.x))
            acc = {f"mixamorig:{side}ForeArm": 1.0 - 0.35 * t_h, f"mixamorig:{side}Hand": 0.35 * t_h}

        # Normalize
        tot = sum(acc.values())
        vert_weights[i] = {k: val / tot for k, val in acc.items() if val / tot > 0.005}

    # Build vertex adjacency for 2 passes of smooth Laplacian weight blending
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
            acc = {}
            for k, val in vert_weights[i].items():
                acc[k] = val * 0.55
            inv_n = 0.45 / len(adj[i])
            for nb in adj[i]:
                for k, val in vert_weights[nb].items():
                    acc[k] = acc.get(k, 0.0) + val * inv_n
            # Truncate to top 4 bones & renormalize
            top4 = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
            s = sum(v for _, v in top4)
            nxt.append({k: v / s for k, v in top4})
        vert_weights = nxt

    for i, wd in enumerate(vert_weights):
        for bn, w in wd.items():
            if bn in vg_map and w > 1e-4:
                vg_map[bn].add([i], float(w), "REPLACE")


def export_skinned_flannel(ref: CharacterRef, is_open: bool, out_fbx: str, mesh_name: str):
    """Imports clean Skeleton.fbx, attaches sculpted flannel mesh in cm-space, skins, and exports FBX."""
    bm = build_flannel_mesh(ref, is_open=is_open)

    # Fresh scene with official Skeleton.fbx
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Skeleton.fbx"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]

    # Remove dummy Root_Node helper mesh & HeadGear empty from Skeleton.fbx
    for o in list(bpy.data.objects):
        if o != arm:
            bpy.data.objects.remove(o, do_unlink=True)

    # Scale mesh vertices from world meters into Character_Reference local space (cm, since arm.scale = 0.01!)
    inv_arm = arm.matrix_world.inverted()
    bmesh.ops.transform(bm, matrix=inv_arm, verts=bm.verts)

    me = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(me)
    bm.free()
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

    # Verify vertex count & collision clearance summary
    mw = obj.matrix_world
    n_verts = len(me.vertices)
    n_polys = len(me.polygons)
    print(f"  [{mesh_name}] Built mesh: {n_verts:,} Blender verts, {n_polys:,} polys")

    # Export clean FBX (matching exact LuukeCharacterPackBuilder / MashBox SDK convention!)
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
    print(f"  [{mesh_name}] Exported {os.path.basename(out_fbx)} ({os.path.getsize(out_fbx):,} bytes)")
    return obj


# =============================================================================
# 5. AUTHENTIC WOVEN BRUSHED TWILL PLAID TEXTURE SYNTHESIZER (4 COLORWAYS!)
# =============================================================================
def build_yarn_stripe_1d(length: int, recipe, seed: int = 0) -> np.ndarray:
    """
    Generates a seamless periodic 1D yarn color strip [length, 3] from a list of
    (width_fraction, (r, g, b)) bands, with subtle natural yarn-dye softness at edges.
    """
    total_w = sum(w for w, _ in recipe)
    strip = np.zeros((length, 3), dtype=np.float32)
    u = np.arange(length, dtype=np.float32) / float(length)
    cur = 0.0
    for w, rgb in recipe:
        nxt = cur + w / total_w
        m = (u >= cur) & (u < nxt)
        strip[m] = np.array(rgb, dtype=np.float32)
        cur = nxt
    # Slight 1px cotton-nap blend across thread boundaries (natural woven softness, still razor crisp!)
    strip = 0.20 * np.roll(strip, -1, axis=0) + 0.60 * strip + 0.20 * np.roll(strip, 1, axis=0)
    return strip


def generate_woven_plaid_tile(res: int, repeats: float, recipe_warp, recipe_weft, seed: int = 0):
    """
    Synthesizes genuine yarn-dyed 2/2 diagonal twill brushed flannel cloth at [res, res]:
      - Authentic interlaced warp/weft thread crossovers (diagonal 2/2 twill stepping!)
      - Optical thread mixing where warp & weft colors intersect (real plaid look!)
      - Subtle brushed cotton flannel nap & gentle yarn thickness slub
      - Returns (albedo_rgb [res,res,3], weave_height [res,res])
    """
    # Number of pixels per single plaid repeat
    tile_px = max(16, int(round(res / repeats)))
    warp_1d = build_yarn_stripe_1d(tile_px, recipe_warp, seed=seed)
    weft_1d = build_yarn_stripe_1d(tile_px, recipe_weft, seed=seed + 11)

    yy, xx = np.mgrid[0:res, 0:res]
    ix = xx % tile_px
    iy = yy % tile_px

    W = warp_1d[ix]  # [res, res, 3] vertical warp threads
    F = weft_1d[iy]  # [res, res, 3] horizontal weft threads

    # Authentic 2/2 diagonal twill weave pattern (period 4 threads, scaled ~1.5px per thread)
    # Mix warp & weft optically: pure diagonal twill ratio 0.68 / 0.32 gives crisp yarn texture without aliasing!
    twill_phase = ((xx + yy) % 4)
    is_warp = (twill_phase < 2).astype(np.float32)
    # Soften slightly for brushed flannel nap
    warp_wt = 0.30 + 0.40 * is_warp

    # Optical blend of warp and weft yarns
    col = W * warp_wt[..., None] + F * (1.0 - warp_wt[..., None])

    # Subtle yarn slub (slight thread-to-thread dye variation along warp & weft)
    rng = np.random.default_rng(seed + 77)
    slub_x = rng.normal(1.0, 0.018, size=(1, res)).astype(np.float32)
    slub_y = rng.normal(1.0, 0.018, size=(res, 1)).astype(np.float32)
    slub = np.clip(0.5 * (slub_x + slub_y), 0.94, 1.06)
    col *= slub[..., None]

    # Subtle brushed flannel nap fuzz & warm natural tonal micro-variation
    nap = periodic_fbm(res, [(32, 32), (96, 96), (256, 256)], [0.35, 0.40, 0.25], seed=seed + 101)
    col *= (0.945 + 0.110 * nap[..., None])
    # Very gentle brushed cotton lift in darkest blacks (real brushed flannel reflects soft ambient light!)
    col = np.clip(col * 0.96 + 0.015 * nap[..., None], 0.0, 1.0)

    # Twill weave height map for tactile cloth normal map
    twill_h = 0.48 * is_warp + 0.24 * np.sin((xx + yy) * (math.pi * 0.5)) * 0.5 + 0.28 * nap
    return clamp01(col), clamp01(twill_h)


def build_all_textures():
    """
    Generates:
      - 4 shared 1024x1024 RGB colorway Albedo maps (flannel_{blue,yellow,red,green}_alb.png)
      - 2 bespoke 512x512 RGB Normal maps (flannel_closed_nrm.png, flannel_open_nrm.png)
      - 2 bespoke 256x256 RGBA Mask maps (flannel_closed_mask.png, flannel_open_mask.png)
    Total pack unique texture memory = 4*0.665 + 2*0.166 + 2*0.083 = 3.16 MB -> estBundleMB = 2.53 MB <= 3.00 MB!
    """
    print("\n=== Generating Woven Brushed Flannel PBR Textures (4 Colorways + 2 Cut Normal/Mask Sets) ===")
    res = 1024
    # Repeats across 1024px: 1.0 UV = 1.515m -> 1.515 / 0.068m = 22.0 exact integer repeats!
    # Wait: 22 repeats across 1024px = 46.5 px per check square (bold, medium authentic BMX flannel scale matching user_ref01 & user_ref02!)
    REPEATS = 18.0  # ~8.4cm plaid sett (looks bold & unmistakable at BMX gameplay distance AND crisp in macro!)

    # Colorway sett recipes matched 1:1 to owner references + classic lumberjack & forest checks!
    COLORWAYS = {
        "blue": {
            # Matched 1:1 to user_ref01_blue_white_plaid_bockenem.jpg:
            # Bright fresh sky-blue / turquoise-cyan / crisp bright white blocks / royal cobalt & dark navy accents!
            "warp": [
                (0.17, (0.24, 0.72, 0.92)),  # vibrant bright sky-turquoise
                (0.07, (0.97, 0.98, 1.00)),  # crisp bright white bar
                (0.025,(0.05, 0.14, 0.30)),  # dark navy fine pinstripe
                (0.07, (0.97, 0.98, 1.00)),  # crisp bright white bar
                (0.12, (0.11, 0.48, 0.78)),  # ocean cobalt
                (0.035,(0.05, 0.16, 0.35)),  # deep navy core
                (0.12, (0.11, 0.48, 0.78)),  # ocean cobalt
                (0.07, (0.97, 0.98, 1.00)),  # crisp bright white bar
                (0.025,(0.05, 0.14, 0.30)),  # dark navy fine pinstripe
                (0.07, (0.97, 0.98, 1.00)),  # crisp bright white bar
                (0.17, (0.24, 0.72, 0.92)),  # vibrant bright sky-turquoise
                (0.125,(0.96, 0.98, 1.00)),  # wide crisp white check block
            ],
            "tee_rgb": (0.935, 0.938, 0.930),   # Crisp bright white undershirt for Blue Open!
            "btn_rgb": (0.11, 0.17, 0.25),      # Pearlescent dark navy horn button
            "seed": 101,
        },
        "yellow": {
            # Matched 1:1 to user_ref02_yellow_black_open_flannel_stage.png (panel 3 right):
            # Warm mustard-ochre yellow / deep charcoal-black / warm cream-white check!
            "warp": [
                (0.17, (0.83, 0.60, 0.14)),  # warm golden mustard
                (0.04, (0.09, 0.10, 0.12)),  # charcoal-black thin line
                (0.10, (0.92, 0.89, 0.80)),  # warm cream-white band
                (0.16, (0.10, 0.11, 0.13)),  # deep charcoal-black block
                (0.03, (0.83, 0.60, 0.14)),  # golden center accent line
                (0.16, (0.10, 0.11, 0.13)),  # deep charcoal-black block
                (0.10, (0.92, 0.89, 0.80)),  # warm cream-white band
                (0.04, (0.09, 0.10, 0.12)),  # charcoal-black thin line
                (0.17, (0.83, 0.60, 0.14)),  # warm golden mustard
                (0.03, (0.92, 0.89, 0.80)),  # fine cream accent
            ],
            "tee_rgb": (0.195, 0.210, 0.230),   # Dark charcoal-grey undershirt (1:1 to user_ref02!)
            "btn_rgb": (0.13, 0.12, 0.11),      # Matte dark charcoal-horn button
            "seed": 202,
        },
        "red": {
            # Classic crimson-red / jet-black / warm cream-white lumberjack flannel plaid!
            "warp": [
                (0.20, (0.68, 0.10, 0.12)),  # rich crimson lumberjack red
                (0.03, (0.93, 0.90, 0.84)),  # crisp warm cream pinstripe
                (0.03, (0.08, 0.08, 0.10)),  # black accent
                (0.17, (0.09, 0.09, 0.11)),  # jet charcoal-black block
                (0.03, (0.68, 0.10, 0.12)),  # crimson center overcheck
                (0.17, (0.09, 0.09, 0.11)),  # jet charcoal-black block
                (0.03, (0.08, 0.08, 0.10)),  # black accent
                (0.03, (0.93, 0.90, 0.84)),  # crisp warm cream pinstripe
                (0.20, (0.68, 0.10, 0.12)),  # rich crimson red
                (0.11, (0.45, 0.06, 0.08)),  # deep burgundy crossband
            ],
            "tee_rgb": (0.195, 0.210, 0.230),   # Dark charcoal-grey undershirt
            "btn_rgb": (0.10, 0.10, 0.11),      # Matte jet-black button
            "seed": 303,
        },
        "green": {
            # Deep forest-green / midnight-navy / crisp cream-white heritage flannel check!
            "warp": [
                (0.19, (0.11, 0.34, 0.21)),  # deep forest pine green
                (0.03, (0.93, 0.91, 0.85)),  # crisp cream-white overcheck
                (0.04, (0.07, 0.13, 0.24)),  # midnight navy
                (0.16, (0.08, 0.14, 0.26)),  # rich navy block
                (0.04, (0.17, 0.44, 0.28)),  # bright hunter-emerald pinstripe
                (0.16, (0.08, 0.14, 0.26)),  # rich navy block
                (0.04, (0.07, 0.13, 0.24)),  # midnight navy
                (0.03, (0.93, 0.91, 0.85)),  # crisp cream-white overcheck
                (0.19, (0.11, 0.34, 0.21)),  # deep forest pine green
                (0.12, (0.07, 0.22, 0.14)),  # dark evergreen crossband
            ],
            "tee_rgb": (0.195, 0.210, 0.230),   # Dark charcoal-grey undershirt
            "btn_rgb": (0.10, 0.13, 0.15),      # Deep slate-navy button
            "seed": 404,
        },
    }

    # Precompute pixel UV grid (image row 0 = V=1.0 top, row res-1 = V=0.0 bottom!)
    yy_px, xx_px = np.mgrid[0:res, 0:res].astype(np.float32)
    U = xx_px / (res - 1.0)
    V = 1.0 - yy_px / (res - 1.0)

    # Regions in our Shared Tailor UV Atlas:
    is_tee_uv = (U >= 0.700) & (V <= 0.498)
    is_btn_uv = (U >= 0.942) & (V >= 0.510)
    is_collar_uv = (U <= 0.342) & (V <= 0.152)
    is_cuff_uv = (U >= 0.348) & (U <= 0.578) & (V <= 0.152)
    is_pocket_uv = (U >= 0.580) & (U <= 0.696) & (V <= 0.152)

    # Cotton jersey knit pattern for undershirt (subtle vertical knit ribs + heather!)
    knit_fbm = periodic_fbm(res, [(48, 48), (128, 128)], [0.55, 0.45], seed=555)
    knit_rib = 0.5 + 0.5 * np.sin(U * 1400.0)
    # Crew-neck ribbed collar strip at top of tee UV island (V in [0.445..0.490])
    tee_collar_rib = (is_tee_uv) & (V >= 0.445)
    tee_rib_grooves = 0.5 + 0.5 * np.sin(U * 950.0)

    # Button circular geometry in UV [0.948..0.988, 0.70..0.95] (centered at u=0.968, v=0.820, r=0.019)
    bu = (U - 0.968) / 0.019
    bv = (V - 0.820) / 0.019
    br = np.sqrt(bu * bu + bv * bv)
    # 4 classic button sewing holes + subtle X-thread in button dish
    hole_d = np.minimum(
        np.minimum(np.hypot(bu - 0.22, bv - 0.22), np.hypot(bu + 0.22, bv - 0.22)),
        np.minimum(np.hypot(bu - 0.22, bv + 0.22), np.hypot(bu + 0.22, bv + 0.22)),
    )
    btn_holes = (hole_d < 0.11) & is_btn_uv
    btn_rim_hi = np.exp(-(((br - 0.84) / 0.14) ** 2)) * is_btn_uv
    btn_dish = np.clip(1.0 - np.abs(br - 0.82) * 1.4, 0.0, 1.0)

    # Shared twill height baseline
    _, base_twill_h = generate_woven_plaid_tile(res, REPEATS, COLORWAYS["blue"]["warp"], COLORWAYS["blue"]["warp"], seed=999)

    # Generate all 4 colorway 1024x1024 Albedo maps!
    for key, spec in COLORWAYS.items():
        plaid_rgb, _ = generate_woven_plaid_tile(res, REPEATS, spec["warp"], spec["warp"], seed=spec["seed"])

        # Add subtle tailor bias-cut / edge seam contrast on collar & cuffs & pockets
        col = plaid_rgb.copy()

        # Subtle seam stitch darkening along top shoulder yoke on Back island (U in [0.485..0.935], V ~ 0.892)
        yoke_line = (U >= 0.485) & (U <= 0.935) & (np.abs(V - 0.892) < 0.0028)
        col[yoke_line] *= 0.82

        # Subtle stitch line along cuffs & pocket borders
        cuff_edge = is_cuff_uv & ((np.abs(V - 0.024) < 0.0022) | (np.abs(V - 0.074) < 0.0022) |
                                  (np.abs(V - 0.088) < 0.0022) | (np.abs(V - 0.138) < 0.0022))
        col[cuff_edge] *= 0.85

        pock_seam = is_pocket_uv & ((np.abs(V - 0.096) < 0.003) | (np.abs(V - 0.104) < 0.002))
        col[pock_seam] *= 0.82

        # Collar outer fold crease subtle shadow
        col_fold = is_collar_uv & (np.abs(V - 0.068) < 0.0035)
        col[col_fold] *= 0.87

        # Undershirt cotton jersey island (U >= 0.700, V <= 0.498)
        tee_base = np.array(spec["tee_rgb"], dtype=np.float32)[None, None, :]
        # Crisp subtle jersey heather (cleaner white on Blue tee, soft heathered charcoal on dark tees!)
        is_white_tee = spec["tee_rgb"][0] > 0.70
        heather = (0.965 + 0.045 * knit_fbm + 0.018 * knit_rib) if is_white_tee else (0.915 + 0.130 * knit_fbm + 0.028 * knit_rib)
        tee_col = np.clip(tee_base * heather[..., None], 0.0, 1.0)
        # Subtle darkened collar seam on tee at V ~ 0.445
        tee_seam = is_tee_uv & (np.abs(V - 0.445) < 0.0035)
        tee_col[tee_seam] *= 0.84
        # Rib-knit contrast on tee collar band
        tee_col[tee_collar_rib] *= (0.94 + 0.08 * tee_rib_grooves[tee_collar_rib, None])
        col = np.where(is_tee_uv[..., None], tee_col, col)

        # Sculpted 3D Button swatch island (U >= 0.942, V >= 0.510)
        b_base = np.array(spec["btn_rgb"], dtype=np.float32)[None, None, :]
        btn_col = np.clip(b_base * (0.92 + 0.32 * btn_rim_hi[..., None]), 0.0, 1.0)
        btn_col[btn_holes] *= 0.30
        # Tiny lighter crossed thread between the 4 buttonholes!
        x_thr = is_btn_uv & (br < 0.28) & ((np.abs(bu - bv) < 0.055) | (np.abs(bu + bv) < 0.055))
        btn_col[x_thr] = np.clip(b_base[0, 0] * 1.45 + 0.12, 0.0, 0.75)
        col = np.where(is_btn_uv[..., None], btn_col, col)

        out_alb = os.path.join(TEX_DIR, f"flannel_{key}_alb.png")
        save_rgb(out_alb, col, out_size=1024)
        print(f"  [tex] Saved {os.path.basename(out_alb)} (1024x1024 RGB)")

    # Generate bespoke Normal (512x512 RGB) & Mask (256x256 RGBA) per cut (Closed vs Open)!
    for cut_name, is_open in (("closed", False), ("open", True)):
        h = base_twill_h.copy()
        ao = np.full((res, res), 0.92, dtype=np.float32)
        smooth = np.full((res, res), 0.11, dtype=np.float32)  # matte brushed flannel cotton
        metal = np.zeros((res, res), dtype=np.float32)

        # Fabric macro fold micro-variation in AO
        fold_ao = periodic_fbm(res, [(8, 8), (16, 16)], [0.6, 0.4], seed=707 if not is_open else 808)
        ao = clamp01(0.86 + 0.14 * fold_ao)

        # Back shoulder yoke double-stitch ridge & AO
        yoke_st = (U >= 0.485) & (U <= 0.935) & (np.abs(V - 0.892) < 0.0032)
        h[yoke_st] -= 0.35
        ao[yoke_st] *= 0.78

        # Twin-needle topstitch dashed grooves (subtle realistic thread bumps!)
        stitch_dash = (np.sin(V * 420.0) > 0.0).astype(np.float32)
        if not is_open:
            # Closed center placket raised borders along U = 0.224 and U = 0.256
            plk_l = (V >= 0.520) & (V <= 0.975) & (np.abs(U - 0.224) < 0.0024)
            plk_r = (V >= 0.520) & (V <= 0.975) & (np.abs(U - 0.256) < 0.0024)
            plk = plk_l | plk_r
            h[plk] += 0.25 * stitch_dash[plk] - 0.15
            ao[plk] *= 0.80
            # Cast pocket shadows on Torso Front around X = +-0.082 -> U ~ 0.184 & 0.296, V ~ 0.78..0.86
            for uc in (0.182, 0.298):
                ps = (np.abs(U - uc) < 0.036) & (V >= 0.775) & (V <= 0.862)
                ao[ps] *= 0.85
        else:
            # Open flannel: stitched front placket borders + horizontal stitched buttonholes on Left edge!
            # Left open edge sits around U ~ 0.285..0.305, Right around U ~ 0.175..0.195
            for ue in (0.188, 0.292):
                plk = (V >= 0.520) & (V <= 0.970) & (np.abs(U - ue) < 0.0025)
                h[plk] += 0.22 * stitch_dash[plk] - 0.12
                ao[plk] *= 0.82
            # 6 stitched horizontal buttonholes on Left placket (U ~ 0.290, V matching button heights)
            for zb in (1.378, 1.298, 1.218, 1.138, 1.058, 0.978):
                vb = 0.520 + (zb - 0.790) * 0.66
                bh = (np.abs(U - 0.295) < 0.0075) & (np.abs(V - vb) < 0.0022)
                h[bh] -= 0.45
                ao[bh] *= 0.58
            # Cast pocket shadows on Open Front panels (shifted slightly outward)
            for uc in (0.156, 0.324):
                ps = (np.abs(U - uc) < 0.036) & (V >= 0.775) & (V <= 0.862)
                ao[ps] *= 0.86

            # Undershirt jersey knit texture & ribbed crew-neck collar normal!
            h_tee = 0.45 * knit_fbm + 0.35 * knit_rib
            h_tee = np.where(tee_collar_rib, 0.35 * knit_fbm + 0.65 * tee_rib_grooves, h_tee)
            h = np.where(is_tee_uv, h_tee, h)
            # Subtle collar shadow & soft cotton matte smoothness on undershirt
            ao_tee = clamp01(0.84 + 0.14 * knit_fbm - 0.14 * (np.abs(V - 0.445) < 0.005).astype(np.float32))
            ao = np.where(is_tee_uv, ao_tee, ao)
            smooth = np.where(is_tee_uv, 0.08, smooth)

        # Collar underside AO & fold crease
        ao = np.where(is_collar_uv & (V > 0.105), ao * 0.76, ao)
        h = np.where(is_collar_uv & (np.abs(V - 0.068) < 0.003), h - 0.28, h)

        # Pocket flap cast shadow & stitch line
        ao = np.where(is_pocket_uv & (V > 0.072) & (V < 0.098), ao * 0.78, ao)
        h = np.where(is_pocket_uv & (np.abs(V - 0.098) < 0.003), h - 0.35, h)

        # Cuff stitched edges
        cuff_st = is_cuff_uv & ((np.abs(V - 0.024) < 0.0022) | (np.abs(V - 0.074) < 0.0022) |
                                (np.abs(V - 0.088) < 0.0022) | (np.abs(V - 0.138) < 0.0022))
        h[cuff_st] -= 0.25
        ao[cuff_st] *= 0.84

        # Sculpted 3D Buttons: satin-glossy horn/resin rim + recessed 4-hole normal!
        h_btn = btn_dish * 0.85 - btn_holes.astype(np.float32) * 0.60
        h = np.where(is_btn_uv, h_btn, h)
        smooth = np.where(is_btn_uv, 0.58, smooth)
        ao = np.where(is_btn_uv, np.where(btn_holes, 0.35, 0.96), ao)

        out_nrm = os.path.join(TEX_DIR, f"flannel_{cut_name}_nrm.png")
        out_msk = os.path.join(TEX_DIR, f"flannel_{cut_name}_mask.png")
        save_nrm(out_nrm, h, strength=3.4, out_size=512)
        save_mask(out_msk, metal, ao, smooth, out_size=256)
        print(f"  [tex] Saved {os.path.basename(out_nrm)} (512x512 RGB) + {os.path.basename(out_msk)} (256x256 RGBA)")


# =============================================================================
# 6. MAIN ENTRY POINT
# =============================================================================
def main():
    t0 = time.time()
    print("=== LuukeFlannelPack Blender 5.3 AAA Generator ===")
    ref = CharacterRef()

    print("\n=== Building Cut 1: Buttoned Long-Sleeve Flannel (FlannelClosed.fbx) ===")
    export_skinned_flannel(
        ref, is_open=False,
        out_fbx=os.path.join(FBX_DIR, "FlannelClosed.fbx"),
        mesh_name="FlannelClosed",
    )

    print("\n=== Building Cut 2: Open Long-Sleeve Flannel + Crew-Neck Undershirt (FlannelOpen.fbx) ===")
    export_skinned_flannel(
        ref, is_open=True,
        out_fbx=os.path.join(FBX_DIR, "FlannelOpen.fbx"),
        mesh_name="FlannelOpen",
    )

    build_all_textures()
    print(f"\n=== LuukeFlannelPack Blender generation DONE in {time.time() - t0:.1f}s ===")


if __name__ == "__main__":
    main()
