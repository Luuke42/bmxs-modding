#!/usr/bin/env python3
"""
AAA / Film-Reference Blender 5.3.1 Generator for 'LuukeRoundEyewear' BMX Streets Pack (4 Items).
2 Distinct Rigid Head-Local Eyewear Meshes (0 bones/armature, single merged mesh, 1 material slot,
<= 4,500 Unity split verts each, >= 24 segments on ALL circular/cylindrical forms, non-overlapping UV0):

  1. fbx/RoundGlasses.fbx (Full-size ~49 mm circular optical wire-frame glasses):
     - Human_Eyewear_Luuke_RoundGlasses_Black
     - Human_Eyewear_Luuke_RoundGlasses_Gold
  2. fbx/SmallRoundShades.fbx (Compact ~39.5 mm 90s-BMX / John-Lennon small round sunglasses):
     - Human_Eyewear_Luuke_SmallRoundShades_Black
     - Human_Eyewear_Luuke_SmallRoundShades_Gold

Strictly aligned in official MashBox SDK mixamorig:Head-local coordinates (matched to
Human_Eyewear_Luuke_Glasses_Black.fbx and verified directly on Matt_Bust.fbx with ZERO clipping!).
Read-only reference reads ONLY — ZERO Unity calls, ZERO writes inside MashBoxMapsProject.

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python mods/luuke-round-eyewear/generate_round_eyewear_pack.py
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
from PIL import Image, ImageDraw, ImageFont

MOD_DIR = os.path.dirname(os.path.abspath(__file__))
SDK_HUMAN = r"C:\Users\roese\Documents\Modding\MashBoxMapsProject\Library\PackageCache\com.mg.mashbox.sdk@b563ae72dc\Runtime\Characters\Human"
REF_GLASSES_FBX = r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\luuke-character\fbx\Human_Eyewear_Luuke_Glasses_Black.fbx"
FBX_DIR = os.path.join(MOD_DIR, "fbx")
TEX_DIR = os.path.join(MOD_DIR, "textures")
OUT_DIR = os.path.join(MOD_DIR, "output")

for d in (FBX_DIR, TEX_DIR, OUT_DIR):
    os.makedirs(d, exist_ok=True)


# =============================================================================
# 1. MATH & IMAGE UTILITIES
# =============================================================================
def clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else (hi if x > hi else x)


def clamp01(x: np.ndarray) -> np.ndarray:
    return np.clip(x, 0.0, 1.0).astype(np.float32)


def lerp(a, b, t):
    return a + (b - a) * t


def sstep(e0: float, e1: float, x: float) -> float:
    d = e1 - e0
    if abs(d) < 1e-7:
        return 1.0 if x >= e0 else 0.0
    t = clamp((x - e0) / d, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def catmull_rom_sample(pts, n_samples: int):
    """Resamples a 3D polyline smoothly with Catmull-Rom spline interpolation."""
    pts = [Vector(p) for p in pts]
    n_c = len(pts)
    if n_c < 2:
        return pts
    out = []
    for i in range(n_samples):
        u = (i / max(1, n_samples - 1)) * (n_c - 1)
        seg = min(n_c - 2, int(math.floor(u)))
        t = u - seg
        p0 = pts[max(0, seg - 1)]
        p1 = pts[seg]
        p2 = pts[seg + 1]
        p3 = pts[min(n_c - 1, seg + 2)]
        t2 = t * t
        t3 = t2 * t
        p = 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * t
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
        )
        out.append(p)
    return out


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


def height_to_normal_u8(h: np.ndarray, strength: float = 2.6) -> np.ndarray:
    """Converts height map to OpenGL +Y tangent-space normal map."""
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
    """HDRP MaskMap RGBA: R=Metallic, G=AO, B=0, A=Smoothness."""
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
# 2. READ-ONLY MATT_BUST HEAD-LOCAL REFERENCE (ZERO WRITES TO SDK!)
# =============================================================================
class HeadBustRef:
    """
    Loads Matt_Bust.fbx strictly READ-ONLY in mixamorig:Head-local coordinates (meters,
    Blender Z-up: +X = Wearer's Left, -Y = Front, +Z = Up) so eyewear fits Matt_Bust,
    Luuke, and future riders with exact nose-pad contact and ZERO face/temple/ear clipping.
    """

    def __init__(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Matt_Bust.fbx"))
        arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        mesh_o = next(o for o in bpy.data.objects if o.type == "MESH")
        self.head_pos = (arm.matrix_world @ arm.data.bones["mixamorig:Head"].head_local).copy()
        me = mesh_o.data
        me.calc_loop_triangles()
        mw = mesh_o.matrix_world
        self.verts = [(mw @ v.co) - self.head_pos for v in me.vertices]
        self.tris = [tuple(lt.vertices) for lt in me.loop_triangles]
        self.bvh = BVHTree.FromPolygons(self.verts, self.tris)

        # Also capture reference glasses bounds (read-only!) for telemetry comparison
        self.ref_glasses_bounds = None
        if os.path.exists(REF_GLASSES_FBX):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.wm.fbx_import(filepath=REF_GLASSES_FBX)
            go = next((o for o in bpy.data.objects if o.type == "MESH"), None)
            if go is not None:
                pts = np.array([list(go.matrix_world @ v.co) for v in go.data.vertices], dtype=np.float32)
                self.ref_glasses_bounds = {
                    "x": [round(float(pts[:, 0].min()), 4), round(float(pts[:, 0].max()), 4)],
                    "y": [round(float(pts[:, 1].min()), 4), round(float(pts[:, 1].max()), 4)],
                    "z": [round(float(pts[:, 2].min()), 4), round(float(pts[:, 2].max()), 4)],
                }

    def push_outside_head(self, pt: Vector, min_clear: float = 0.0025) -> Vector:
        """Pushes a point gently outward from Matt_Bust surface if closer than min_clear."""
        p = pt.copy()
        loc, nrm, _, _ = self.bvh.find_nearest(p)
        if loc is None:
            return p
        out_hint = Vector((p.x, p.y + 0.02, p.z - 0.09))
        if out_hint.length > 1e-5 and nrm.dot(out_hint) < 0.0:
            nrm = -nrm
        signed = (p - loc).dot(nrm)
        if signed < min_clear:
            p = p + nrm * (min_clear - signed)
        return p

    def surface_hit_from_side(self, y: float, z: float, side_sign: float) -> float:
        """Finds outer head surface |X| at (y, z) on given side."""
        origin = Vector((side_sign * 0.16, y, z))
        direction = Vector((-side_sign, 0.0, 0.0))
        hit, _, _, _ = self.bvh.ray_cast(origin, direction, 0.15)
        return abs(hit.x) if hit is not None else 0.078


# =============================================================================
# 3. UV ATLAS LAYOUT (4 CLEAN NON-OVERLAPPING QUADRANTS, ZERO BLEED)
# =============================================================================
#   Q1 Metal Frame:         U=[0.02..0.48], V=[0.52..0.98]
#     - Main Brushed Metal: U=[0.02..0.34], V=[0.52..0.98]
#     - Hinge Screws/Bezel: U=[0.36..0.48], V=[0.52..0.98]
#   Q2 Lenses:              U=[0.52..0.98], V=[0.52..0.98]
#     - Left Lens Circle:   center=(0.64, 0.75), r=0.105
#     - Right Lens Circle:  center=(0.86, 0.75), r=0.105
#   Q3 Temple-Tip Sleeves:  U=[0.02..0.48], V=[0.02..0.48]
#   Q4 Silicone Nose Pads:  U=[0.52..0.98], V=[0.02..0.48]

UV_METAL_MAIN = (0.03, 0.33, 0.53, 0.97)
UV_METAL_SCREW = (0.37, 0.47, 0.54, 0.72)
UV_METAL_HINGE = (0.37, 0.47, 0.75, 0.97)
UV_TIP_SLEEVE = (0.03, 0.47, 0.03, 0.47)
UV_NOSE_PAD = (0.54, 0.96, 0.04, 0.46)


# =============================================================================
# 4. AAA PROCEDURAL EYEWEAR GEOMETRY PRIMITIVES (>= 24 SEGS EVERYWHERE!)
# =============================================================================
def parallel_transport_frames(pts, init_up: Vector = None):
    """Builds twist-free smooth (T, N, B) frames along a 3D curve."""
    n = len(pts)
    frames = []
    t0 = (pts[1] - pts[0]).normalized()
    up = init_up.copy() if init_up is not None else Vector((0.0, 0.0, 1.0))
    if abs(t0.dot(up)) > 0.92:
        up = Vector((0.0, -1.0, 0.0)) if abs(t0.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    n0 = (up - t0 * up.dot(t0)).normalized()
    b0 = t0.cross(n0).normalized()
    frames.append((t0, n0, b0))
    for i in range(1, n):
        if i < n - 1:
            ti = (pts[i + 1] - pts[i - 1]).normalized()
        else:
            ti = (pts[i] - pts[i - 1]).normalized()
        _, prev_n, _ = frames[-1]
        ni = prev_n - ti * prev_n.dot(ti)
        if ni.length < 1e-5:
            ni = Vector((0.0, 0.0, 1.0))
            if abs(ti.dot(ni)) > 0.92:
                ni = Vector((1.0, 0.0, 0.0))
            ni = (ni - ti * ni.dot(ti)).normalized()
        else:
            ni.normalize()
        bi = ti.cross(ni).normalized()
        frames.append((ti, ni, bi))
    return frames


def add_swept_tube(
    bm, uv_layer, pts, radii_n, radii_b, segs: int = 24,
    uv_rect=UV_METAL_MAIN, cap_start: bool = True, cap_end: bool = True,
    init_up: Vector = None, superellipse_p: float = 2.0,
    station_uv_rects=None,
):
    """
    Sweeps a smooth, beveled >=24-segment elliptical/superelliptical tube along `pts`.
    `superellipse_p > 2` produces sleek chamfered-rectangular/oval metal wire profiles.
    `station_uv_rects` optionally switches UV islands per segment (e.g. metal shaft -> ear tip sleeve!).
    """
    n_pts = len(pts)
    frames = parallel_transport_frames(pts, init_up=init_up)
    rings = []
    for i in range(n_pts):
        p = pts[i]
        _, nv, bv = frames[i]
        rn = radii_n[i] if isinstance(radii_n, (list, tuple, np.ndarray)) else radii_n
        rb = radii_b[i] if isinstance(radii_b, (list, tuple, np.ndarray)) else radii_b
        p_exp = superellipse_p[i] if isinstance(superellipse_p, (list, tuple, np.ndarray)) else superellipse_p
        ring = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            ca, sa = math.cos(ang), math.sin(ang)
            if abs(p_exp - 2.0) > 0.05:
                exp = 2.0 / p_exp
                cn = math.copysign(abs(ca) ** exp, ca)
                sn = math.copysign(abs(sa) ** exp, sa)
            else:
                cn, sn = ca, sa
            pos = p + nv * (rn * cn) + bv * (rb * sn)
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    # Side quads: check winding — ring k -> k+1 goes along +B at ang=0 (+N), i -> i+1 goes along +T;
    # (+B) x (+T) = +N (OUTWARD!)
    for i in range(n_pts - 1):
        r0, r1 = rings[i], rings[i + 1]
        u0, u1, v0, v1 = station_uv_rects[i] if station_uv_rects is not None else uv_rect
        va = lerp(v0, v1, i / (n_pts - 1))
        vb = lerp(v0, v1, (i + 1) / (n_pts - 1))
        for k in range(segs):
            k1 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.smooth = True
            ua = lerp(u0, u1, k / segs)
            ub = lerp(u0, u1, (k + 1) / segs)
            for loop, uv in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                loop[uv_layer].uv = uv

    if cap_start:
        t0, _, _ = frames[0]
        vc = bm.verts.new(pts[0] - t0 * (0.35 * (radii_n[0] if isinstance(radii_n, (list, tuple, np.ndarray)) else radii_n)))
        u0, u1, v0, v1 = station_uv_rects[0] if station_uv_rects is not None else uv_rect
        uc, vc_uv = 0.5 * (u0 + u1), v0
        for k in range(segs):
            k1 = (k + 1) % segs
            f = bm.faces.new((rings[0][k1], rings[0][k], vc))
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (uc, vc_uv)

    if cap_end:
        te, _, _ = frames[-1]
        re = radii_n[-1] if isinstance(radii_n, (list, tuple, np.ndarray)) else radii_n
        vc = bm.verts.new(pts[-1] + te * (0.45 * re))
        u0, u1, v0, v1 = station_uv_rects[-1] if station_uv_rects is not None else uv_rect
        uc, vc_uv = 0.5 * (u0 + u1), v1
        for k in range(segs):
            k1 = (k + 1) % segs
            f = bm.faces.new((rings[-1][k], rings[-1][k1], vc))
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (uc, vc_uv)

    return rings


def add_beveled_eyewire_rim(
    bm, uv_layer, center: Vector, ax_right: Vector, ax_up: Vector, ax_fwd: Vector,
    r_lens: float, rim_radial: float = 0.0019, rim_depth: float = 0.0026,
    segs: int = 36, uv_rect=UV_METAL_MAIN,
):
    """
    Builds a crisp, finely beveled circular optical eye-wire metal rim (`>= 36` circle segs)
    with an 8-point chamfered octagonal-grooved cross-section (inner lens groove + beveled
    front/back rims + sleek cylindrical outer bezel wall).
    `ax_fwd` points toward viewer (-Y in Blender world).
    """
    hr = rim_depth * 0.5
    # 8-point closed cross-section profile in (dr_from_lens_edge, dfwd_along_ax_fwd):
    # Walks CCW around cross section so outward surface normals point cleanly OUT of the wire!
    prof = [
        (-0.0004, +hr * 0.45),               # 0: inner front lens-retaining lip
        (+rim_radial * 0.28, +hr * 1.00),    # 1: front inner chamfer crown
        (+rim_radial * 0.78, +hr * 1.00),    # 2: front outer chamfer crown
        (+rim_radial * 1.00, +hr * 0.55),    # 3: outer front bevel shoulder
        (+rim_radial * 1.00, -hr * 0.55),    # 4: outer back bevel shoulder
        (+rim_radial * 0.78, -hr * 1.00),    # 5: back outer chamfer crown
        (+rim_radial * 0.28, -hr * 1.00),    # 6: back inner chamfer crown
        (-0.0004, -hr * 0.45),               # 7: inner back lens-retaining lip
    ]
    np_p = len(prof)
    rings = []
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        radial_dir = ax_right * math.cos(ang) + ax_up * math.sin(ang)
        ring = []
        for dr, df in prof:
            p = center + radial_dir * (r_lens + dr) + ax_fwd * df
            ring.append(bm.verts.new(p))
        rings.append(ring)

    u0, u1, v0, v1 = uv_rect
    for s in range(segs):
        s1 = (s + 1) % segs
        ua = lerp(u0, u1, s / segs)
        ub = lerp(u0, u1, (s + 1) / segs)
        for p_i in range(np_p):
            p_n = (p_i + 1) % np_p
            va = lerp(v0, v1, p_i / np_p)
            vb = lerp(v0, v1, (p_i + 1) / np_p)
            # Check orientation: s -> s1 is tangent (+CCW around ax_fwd), p_i -> p_n is CCW around +tangent
            f = bm.faces.new((rings[s][p_i], rings[s1][p_i], rings[s1][p_n], rings[s][p_n]))
            f.smooth = True
            for loop, uv in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                loop[uv_layer].uv = uv


def add_curved_lens(
    bm, uv_layer, center: Vector, ax_right: Vector, ax_up: Vector, ax_fwd: Vector,
    r_lens: float, dome_depth: float = 0.0022, thickness: float = 0.0008,
    segs: int = 32, uv_center=(0.64, 0.75), uv_radius: float = 0.105,
):
    """
    Builds a smooth double-sided meniscus curved circular lens (`>= 32` segs, mid ring + pole)
    seated cleanly inside the eye-wire rim groove. Front face convex (+ax_fwd), back face concave (-ax_fwd).
    """
    # Concentric fractional radii from rim inward to center
    fracs = [1.005, 0.56]  # 1.005 seats 0.1mm inside rim groove -> ZERO light leak gap!
    for is_back in (False, True):
        z_off = -thickness if is_back else 0.0
        rings = []
        for fr in fracs:
            # Spherical dome sagitta: 0 at rim (fr=1), full dome_depth at center (fr=0)
            sag = dome_depth * max(0.0, 1.0 - min(1.0, fr) ** 2)
            ring = []
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                radial_dir = ax_right * math.cos(ang) + ax_up * math.sin(ang)
                p = center + radial_dir * (r_lens * fr) + ax_fwd * (sag + z_off)
                ring.append(bm.verts.new(p))
            rings.append(ring)

        v_pole = bm.verts.new(center + ax_fwd * (dome_depth + z_off))
        uc, vc = uv_center

        # Outer & mid annular rings
        for ri in range(len(rings) - 1):
            r_out, r_in = rings[ri], rings[ri + 1]
            fo, fi = min(1.0, fracs[ri]), min(1.0, fracs[ri + 1])
            for s in range(segs):
                s1 = (s + 1) % segs
                a0 = 2.0 * math.pi * s / segs
                a1 = 2.0 * math.pi * s1 / segs
                uv_o0 = (uc + uv_radius * fo * math.cos(a0), vc + uv_radius * fo * math.sin(a0))
                uv_o1 = (uc + uv_radius * fo * math.cos(a1), vc + uv_radius * fo * math.sin(a1))
                uv_i1 = (uc + uv_radius * fi * math.cos(a1), vc + uv_radius * fi * math.sin(a1))
                uv_i0 = (uc + uv_radius * fi * math.cos(a0), vc + uv_radius * fi * math.sin(a0))
                if not is_back:
                    f = bm.faces.new((r_out[s], r_out[s1], r_in[s1], r_in[s]))
                    uvs = (uv_o0, uv_o1, uv_i1, uv_i0)
                else:
                    f = bm.faces.new((r_out[s1], r_out[s], r_in[s], r_in[s1]))
                    uvs = (uv_o1, uv_o0, uv_i0, uv_i1)
                f.smooth = True
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv

        # Inner cap fan to center pole
        r_inner = rings[-1]
        fi = fracs[-1]
        for s in range(segs):
            s1 = (s + 1) % segs
            a0 = 2.0 * math.pi * s / segs
            a1 = 2.0 * math.pi * s1 / segs
            uv0 = (uc + uv_radius * fi * math.cos(a0), vc + uv_radius * fi * math.sin(a0))
            uv1 = (uc + uv_radius * fi * math.cos(a1), vc + uv_radius * fi * math.sin(a1))
            if not is_back:
                f = bm.faces.new((r_inner[s], r_inner[s1], v_pole))
                uvs = (uv0, uv1, (uc, vc))
            else:
                f = bm.faces.new((r_inner[s1], r_inner[s], v_pole))
                uvs = (uv1, uv0, (uc, vc))
            f.smooth = True
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def add_hinge_and_screw(
    bm, uv_layer, center: Vector, ax_up: Vector, ax_out: Vector,
    barrel_r: float = 0.00165, barrel_h: float = 0.0042, segs: int = 24,
):
    """
    Builds a crisp 24-segment metallic barrel hinge + chamfered top/bottom recessed screw heads!
    """
    ax_u = ax_up.normalized()
    ax_x = (ax_out - ax_u * ax_out.dot(ax_u)).normalized()
    ax_y = ax_u.cross(ax_x).normalized()

    # Profile stations along vertical hinge axis: (z_off, radius, uv_rect)
    hh = barrel_h * 0.5
    specs = [
        (-hh - 0.00050, barrel_r * 0.66, UV_METAL_SCREW),  # bottom screw bevel
        (-hh,           barrel_r * 0.88, UV_METAL_HINGE),  # barrel bottom chamfer
        (-hh + 0.00050, barrel_r * 1.00, UV_METAL_HINGE),  # barrel lower knuckle
        (0.0,           barrel_r * 1.05, UV_METAL_HINGE),  # central interlocking knuckle flange
        (+hh - 0.00050, barrel_r * 1.00, UV_METAL_HINGE),  # barrel upper knuckle
        (+hh,           barrel_r * 0.88, UV_METAL_HINGE),  # barrel top chamfer
        (+hh + 0.00050, barrel_r * 0.66, UV_METAL_SCREW),  # top screw head crown
    ]
    rings = []
    for dz, rad, _ in specs:
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            p = center + ax_u * dz + (ax_x * math.cos(ang) + ax_y * math.sin(ang)) * rad
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        u0, u1, v0, v1 = specs[ri][2]
        va = lerp(v0, v1, ri / (len(rings) - 1))
        vb = lerp(v0, v1, (ri + 1) / (len(rings) - 1))
        for s in range(segs):
            s1 = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
            f.smooth = True
            ua = lerp(u0, u1, s / segs)
            ub = lerp(u0, u1, (s + 1) / segs)
            for loop, uv in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                loop[uv_layer].uv = uv

    # Planar UV-mapped top & bottom screw caps (shows crisp screwdriver slot from normal map!)
    us0, us1, vs0, vs1 = UV_METAL_SCREW
    uc, vc = 0.5 * (us0 + us1), 0.5 * (vs0 + vs1)
    ru, rv = 0.42 * (us1 - us0), 0.42 * (vs1 - vs0)
    for is_top, ring, z_cap in ((True, rings[-1], +hh + 0.00062), (False, rings[0], -hh - 0.00062)):
        vp = bm.verts.new(center + ax_u * z_cap)
        for s in range(segs):
            s1 = (s + 1) % segs
            a0 = 2.0 * math.pi * s / segs
            a1 = 2.0 * math.pi * s1 / segs
            uv0 = (uc + ru * math.cos(a0), vc + rv * math.sin(a0))
            uv1 = (uc + ru * math.cos(a1), vc + rv * math.sin(a1))
            if is_top:
                f = bm.faces.new((ring[s], ring[s1], vp))
                uvs = (uv0, uv1, (uc, vc))
            else:
                f = bm.faces.new((ring[s1], ring[s], vp))
                uvs = (uv1, uv0, (uc, vc))
            f.smooth = False
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def add_silicone_nose_pad(
    bm, uv_layer, center: Vector, normal_in: Vector, ax_up: Vector,
    half_h: float = 0.0054, half_w: float = 0.0031, half_t: float = 0.0012, segs: int = 24,
):
    """
    Builds a sculpted contoured teardrop-oval silicone nose pad (`>= 24` perimeter segs x 3 pillow rings)
    resting accurately against the side of the nose bridge!
    """
    n = normal_in.normalized()
    u_ax = (ax_up - n * ax_up.dot(n)).normalized()
    w_ax = n.cross(u_ax).normalized()

    # 3 smooth cross-sectional thickness layers from outer back (-n) -> rim (0) -> soft skin-contact cushion (+n)
    layers = [
        (-half_t * 0.85, 0.55),
        (-half_t * 0.25, 0.96),
        (+half_t * 0.35, 0.94),
        (+half_t * 0.92, 0.52),
    ]
    rings = []
    for dn, sc in layers:
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            # Subtle anatomical teardrop taper: slightly narrower at top (+u), fuller at bottom (-u)!
            su = math.sin(ang)
            cu = math.cos(ang)
            taper = 1.0 - 0.16 * su
            p = center + n * dn + u_ax * (half_h * sc * su) + w_ax * (half_w * sc * taper * cu)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    u0, u1, v0, v1 = UV_NOSE_PAD
    uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    ru, rv = 0.42 * (u1 - u0), 0.42 * (v1 - v0)

    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(segs):
            s1 = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (uc, vc)

    for is_front, ring, dn_cap in ((False, rings[0], -half_t), (True, rings[-1], +half_t)):
        vp = bm.verts.new(center + n * dn_cap)
        for s in range(segs):
            s1 = (s + 1) % segs
            a0 = 2.0 * math.pi * s / segs
            a1 = 2.0 * math.pi * s1 / segs
            uv0 = (uc + ru * 0.65 * math.cos(a0), vc + rv * 0.65 * math.sin(a0))
            uv1 = (uc + ru * 0.65 * math.cos(a1), vc + rv * 0.65 * math.sin(a1))
            if is_front:
                f = bm.faces.new((ring[s], ring[s1], vp))
                uvs = (uv0, uv1, (uc, vc))
            else:
                f = bm.faces.new((ring[s1], ring[s], vp))
                uvs = (uv1, uv0, (uc, vc))
            f.smooth = True
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


# =============================================================================
# 5. COMPLETE EYEWEAR BUILDER (ROUND GLASSES & SMALL ROUND SHADES)
# =============================================================================
def build_eyewear_bmesh(ref: HeadBustRef, style: str):
    """
    Constructs either:
      - style == "round_glasses": Full-size ~49 mm round wire-frame optical glasses
      - style == "small_shades":  Compact ~39.5 mm classic 90s-BMX / John-Lennon small round sunglasses
    in exact mixamorig:Head-local space (meters, Blender world: +X=Left, -Y=Front, +Z=Up).
    """
    is_small = (style == "small_shades")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Optical sizing & face-aligned placement calibrated directly to Matt_Bust & Luuke_Bust!
    if not is_small:
        r_lens = 0.0245          # 49.0 mm circular optical diameter
        x_center = 0.0375        # 75.0 mm optical center spacing (inner edge X=13.0mm, outer X=62.0mm)
        z_center = 0.0995        # spans Z=[0.0750..0.1240], perfectly centered over eyes!
        y_center = -0.1565       # cleanly forward of nose ridge (-0.149) & brows (-0.141)
        rim_radial = 0.00185     # refined thin wire-frame rim
        rim_depth = 0.00255
        dome_depth = 0.0020      # subtle optical meniscus curvature
        wrap_deg = 6.5           # subtle anatomical face-form wrap
        panto_deg = 5.5          # classic optical pantoscopic tilt
    else:
        r_lens = 0.01975         # 39.5 mm compact circular sunglasses diameter (~20% smaller, ~35% smaller area!)
        x_center = 0.0345        # 69.0 mm vintage spacing (inner edge X=14.75mm, outer X=54.25mm)
        z_center = 0.1005        # spans Z=[0.0808..0.1203], crisp compact silhouette right over eyes!
        y_center = -0.1568       # identical clean nose-bridge alignment
        rim_radial = 0.00195     # fine crisp vintage metal rim
        rim_depth = 0.00275
        dome_depth = 0.0028      # subtly convex sunglasses base-curve dome
        wrap_deg = 6.0
        panto_deg = 4.5

    # Local lens frames (Left +X and Right -X)
    lens_frames = {}
    for side in (+1.0, -1.0):
        c_lens = Vector((side * x_center, y_center, z_center))
        # Rotate frame: yaw outward slightly around Z (wrap) + pitch top forward around X (pantoscopic tilt)
        yaw = math.radians(-side * wrap_deg)
        pitch = math.radians(panto_deg)  # tilts +Z slightly toward -Y (forward)!
        rot = Euler((pitch, 0.0, yaw), "XYZ").to_matrix()
        ax_r = (rot @ Vector((1.0, 0.0, 0.0))).normalized()
        ax_u = (rot @ Vector((0.0, 0.0, 1.0))).normalized()
        ax_f = (rot @ Vector((0.0, -1.0, 0.0))).normalized()
        lens_frames[side] = (c_lens, ax_r, ax_u, ax_f)

        # 1) Finely beveled circular metal eye-wire rim (32 segments!)
        add_beveled_eyewire_rim(
            bm, uv_layer, c_lens, ax_r, ax_u, ax_f,
            r_lens=r_lens, rim_radial=rim_radial, rim_depth=rim_depth,
            segs=32, uv_rect=UV_METAL_MAIN,
        )

        # 2) Curved optical / sunglasses lens (32 segments, double-sided!)
        uv_c = (0.64, 0.75) if side > 0 else (0.86, 0.75)
        add_curved_lens(
            bm, uv_layer, c_lens, ax_r, ax_u, ax_f,
            r_lens=r_lens, dome_depth=dome_depth, thickness=0.00075,
            segs=32, uv_center=uv_c, uv_radius=0.105,
        )

    # Helper to query exact point on Left (+1) or Right (-1) outer metal rim at angle `ang_deg`
    # (0 deg = wearer's left +X, 90 deg = top +Z, 180 deg = wearer's right -X)
    def rim_point(side: float, ang_deg: float, extra_r: float = 0.0, extra_f: float = 0.0) -> Vector:
        c, ax_r, ax_u, ax_f = lens_frames[side]
        a = math.radians(ang_deg)
        return c + (ax_r * math.cos(a) + ax_u * math.sin(a)) * (r_lens + rim_radial * 0.55 + extra_r) + ax_f * extra_f

    # 3) Sculpted Arched Curved Nose Bridge (24 cross-section segments!)
    # Joins inner-upper rims smoothly with subtle soldered collar swellings at both ends
    br_ang_l = 166.0 if not is_small else 168.0
    br_ang_r = 180.0 - br_ang_l
    p_br_l = rim_point(+1.0, br_ang_l, extra_r=-0.0002)
    p_br_r = rim_point(-1.0, br_ang_r, extra_r=-0.0002)
    arch_z = p_br_l.z + (0.0052 if not is_small else 0.0046)
    arch_y = min(p_br_l.y, p_br_r.y) - 0.0024
    br_ctrl = [
        p_br_l,
        Vector((p_br_l.x * 0.62, lerp(p_br_l.y, arch_y, 0.75), lerp(p_br_l.z, arch_z, 0.78))),
        Vector((0.0, arch_y, arch_z)),
        Vector((p_br_r.x * 0.62, lerp(p_br_r.y, arch_y, 0.75), lerp(p_br_r.z, arch_z, 0.78))),
        p_br_r,
    ]
    br_pts = catmull_rom_sample(br_ctrl, 9)
    # Tapered sculptural wire profile: slightly thicker soldered collar ends -> sleek arched bridge center!
    br_rn, br_rb = [], []
    for i in range(len(br_pts)):
        t = i / (len(br_pts) - 1)
        end_collar = math.exp(-((min(t, 1.0 - t) / 0.14) ** 2))
        rn = (0.00105 if not is_small else 0.00100) + 0.00040 * end_collar
        rb = (0.00125 if not is_small else 0.00120) + 0.00035 * end_collar
        br_rn.append(rn)
        br_rb.append(rb)
    add_swept_tube(
        bm, uv_layer, br_pts, br_rn, br_rb, segs=24,
        uv_rect=UV_METAL_MAIN, cap_start=False, cap_end=False,
        init_up=Vector((0.0, 0.0, 1.0)), superellipse_p=2.3,
    )

    # 3b) Small Round Sunglasses Classic Thin Top Brow Bar (24 segments!)
    if is_small:
        p_tb_l = rim_point(+1.0, 112.0, extra_r=-0.0001)
        p_tb_r = rim_point(-1.0, 68.0, extra_r=-0.0001)
        tb_z = p_tb_l.z + 0.0022
        tb_y = min(p_tb_l.y, p_tb_r.y) - 0.0022
        tb_ctrl = [
            p_tb_l,
            Vector((p_tb_l.x * 0.55, lerp(p_tb_l.y, tb_y, 0.75), lerp(p_tb_l.z, tb_z, 0.80))),
            Vector((0.0, tb_y, tb_z)),
            Vector((p_tb_r.x * 0.55, lerp(p_tb_r.y, tb_y, 0.75), lerp(p_tb_r.z, tb_z, 0.80))),
            p_tb_r,
        ]
        tb_pts = catmull_rom_sample(tb_ctrl, 9)
        tb_r = [0.00080 + 0.00030 * math.exp(-((min(i / 8.0, 1.0 - i / 8.0) / 0.14) ** 2)) for i in range(9)]
        add_swept_tube(
            bm, uv_layer, tb_pts, tb_r, [r * 1.15 for r in tb_r], segs=24,
            uv_rect=UV_METAL_MAIN, cap_start=False, cap_end=False,
            init_up=Vector((0.0, 0.0, 1.0)), superellipse_p=2.2,
        )

    # 4) Sculpted 3D Nose-Pad Arms (24 segs) + Contoured Oval Silicone Nose Pads (24 segs)
    # Rest accurately on Matt_Bust & Luuke nose sides (X ~ +-0.0102, Y ~ -0.1455, Z ~ 0.097)!
    for side in (+1.0, -1.0):
        ang_np = 188.0 if side > 0 else -8.0
        p_rim_np = rim_point(side, ang_np, extra_r=-0.0003, extra_f=-0.0005)
        # Target pad center right against nose wall with 1.2mm cushion clearance so ZERO skin poke-through!
        p_pad_raw = Vector((side * 0.0110, -0.1455, 0.0968))
        p_pad = ref.push_outside_head(p_pad_raw, min_clear=0.0014)
        # Keep strictly symmetric X/Y/Z cleanly
        p_pad.x = side * max(0.0102, abs(p_pad.x))
        p_pad.y = min(p_pad.y, -0.1445)

        # Swan-neck curved metal wire arm reaching cleanly from inner rim -> back of nose pad!
        arm_ctrl = [
            p_rim_np,
            Vector((lerp(p_rim_np.x, p_pad.x, 0.35), lerp(p_rim_np.y, p_pad.y, 0.35), p_rim_np.z - 0.0022)),
            Vector((lerp(p_rim_np.x, p_pad.x, 0.80) + side * 0.0014, p_pad.y - 0.0032, p_pad.z - 0.0030)),
            p_pad + Vector((side * 0.0011, -0.0008, 0.0)),
        ]
        arm_pts = catmull_rom_sample(arm_ctrl, 6)
        add_swept_tube(
            bm, uv_layer, arm_pts, 0.00052, 0.00052, segs=24,
            uv_rect=UV_METAL_MAIN, cap_start=False, cap_end=True,
            init_up=Vector((0.0, 0.0, 1.0)),
        )

        # Contoured oval silicone nose pad angled cleanly flush with nose wall!
        pad_nrm = Vector((-side * 0.78, 0.60, -0.16)).normalized()
        add_silicone_nose_pad(
            bm, uv_layer, center=p_pad, normal_in=pad_nrm,
            ax_up=Vector((0.0, 0.14, 1.0)),
            half_h=0.0052, half_w=0.0029, half_t=0.0011, segs=24,
        )

    # 5) Beveled End-Piece Lugs + 24-Seg Barrel Hinges + Recessed Screw Heads +
    #    Slim Ergonomic Temple Arms curving smoothly over the ears with shaped Temple-Tip Sleeves!
    for side in (+1.0, -1.0):
        ang_ep = 12.0 if side > 0 else 168.0
        p_rim_ep = rim_point(side, ang_ep, extra_r=-0.0002)

        # Hinge center aligned identically to proven REF GLASSES width (~68.5 mm half-width!)
        x_hinge = side * 0.0686
        y_hinge = -0.1455 if not is_small else -0.1445
        z_hinge = p_rim_ep.z

        # Sculpted curved end-piece lug bridging outer rim -> hinge barrel (longer iconic flared lug on small shades!)
        p_lug_mid = Vector((
            lerp(p_rim_ep.x, x_hinge, 0.62),
            lerp(p_rim_ep.y, y_hinge, 0.25) - 0.0008,
            z_hinge + 0.0003,
        ))
        p_lug_corner = Vector((x_hinge, lerp(p_rim_ep.y, y_hinge, 0.62), z_hinge))
        p_hinge = Vector((x_hinge, y_hinge, z_hinge))

        lug_pts = catmull_rom_sample([p_rim_ep, p_lug_mid, p_lug_corner, p_hinge], 6)
        lug_rn = [lerp(0.00135, 0.00160, i / 5.0) for i in range(6)]
        lug_rb = [lerp(0.00145, 0.00175, i / 5.0) for i in range(6)]
        add_swept_tube(
            bm, uv_layer, lug_pts, lug_rn, lug_rb, segs=24,
            uv_rect=UV_METAL_HINGE, cap_start=False, cap_end=False,
            init_up=Vector((0.0, 0.0, 1.0)), superellipse_p=3.2,
        )

        # 24-segment Vertical Barrel Hinge + Chamfered Micro Screw Heads (top & bottom!)
        add_hinge_and_screw(
            bm, uv_layer, center=p_hinge,
            ax_up=Vector((0.0, 0.0, 1.0)),
            ax_out=Vector((side, 0.0, 0.0)),
            barrel_r=0.00170, barrel_h=0.0044, segs=24,
        )

        # Slim Ergonomic Temple Arm + Shaped Contoured Temple-Tip Ear Sleeve!
        x_t1 = side * max(0.0738, ref.surface_hit_from_side(-0.110, 0.109, side) + 0.0032)
        x_t2 = side * max(0.0792, ref.surface_hit_from_side(-0.080, 0.114, side) + 0.0032)
        x_t3 = side * max(0.0818, ref.surface_hit_from_side(-0.055, 0.116, side) + 0.0032)

        temple_ctrl = [
            p_hinge,
            Vector((lerp(x_hinge, x_t1, 0.45), -0.1300, lerp(z_hinge, 0.1085, 0.50))),
            Vector((x_t1, -0.1080, 0.1105)),
            Vector((x_t2, -0.0780, 0.1148)),
            Vector((x_t3, -0.0480, 0.1165)),               # smoothly approaches top of ear
            Vector((side * 0.0822, -0.0320, 0.1148)),      # rests right over top ear-to-skull crease!
            Vector((side * 0.0800, -0.0185, 0.1045)),      # ergonomic downward curve behind upper ear
            Vector((side * 0.0760, -0.0090, 0.0905)),      # hugs behind ear pinna
            Vector((side * 0.0728, -0.0038, 0.0795)),      # extended tapered contoured temple tip!
        ]
        n_t = 15
        t_pts = catmull_rom_sample(temple_ctrl, n_t)

        # Build authentic wire-to-sleeve stepped thickness & UV switch (stations 0..7 metal, 8..14 contoured ear sleeve!)
        t_rn = []   # vertical half-height (along Z/up)
        t_rb = []   # lateral half-width (along X)
        t_pe = []   # superellipse sharpness (beveled wire -> smooth ergonomic oval paddle!)
        t_uvs = []
        sleeve_start = 8
        for i in range(n_t):
            if i < sleeve_start:
                f_m = i / float(sleeve_start - 1)
                hinge_flare = 0.00055 * math.exp(-((f_m / 0.16) ** 2))
                rn = 0.00110 + hinge_flare
                rb = 0.00085 + hinge_flare * 0.65
                pe = 2.8
            else:
                f_s = (i - sleeve_start) / float(n_t - 1 - sleeve_start)
                swell = math.sin(clamp(f_s * 0.82 + 0.14, 0.0, 1.0) * math.pi)
                tip_taper = 1.0 - 0.35 * (f_s ** 3.0)
                rn = (0.00175 + 0.00080 * swell) * tip_taper
                rb = (0.00125 + 0.00028 * swell) * tip_taper
                pe = 2.4
            t_rn.append(rn)
            t_rb.append(rb)
            t_pe.append(pe)
            if i < n_t - 1:
                t_uvs.append(UV_METAL_MAIN if i < sleeve_start else UV_TIP_SLEEVE)

        add_swept_tube(
            bm, uv_layer, t_pts, t_rn, t_rb, segs=24,
            cap_start=False, cap_end=True,
            init_up=Vector((0.0, 0.0, 1.0)),
            superellipse_p=t_pe,
            station_uv_rects=t_uvs,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# =============================================================================
# 6. RIGID HEAD-LOCAL FBX EXPORT & EXACT METRICS AUDIT
# =============================================================================
def compute_eyewear_metrics(fbx_path: str, mesh_name: str, style: str, ref: HeadBustRef) -> dict:
    """Re-imports the exported FBX strictly cleanly to measure exact Unity-ready metrics & bounds."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=fbx_path)

    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(arms) == 0, f"Expected 0 armatures in {fbx_path}, got {len(arms)}"
    assert len(meshes) == 1, f"Expected 1 merged mesh in {fbx_path}, got {len(meshes)}"
    obj = meshes[0]
    me = obj.data
    me.calc_loop_triangles()

    # Exact Unity split vertex estimate: unique (vert_idx, uv, normal)
    uv_data = me.uv_layers.active.data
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

    pts_l = np.array([list(v.co) for v in me.vertices], dtype=np.float32)
    pts_w = np.array([list(obj.matrix_world @ v.co) for v in me.vertices], dtype=np.float32)

    # Check UV0 bounds cleanly inside [0, 1]
    uvs = np.array([[d.uv.x, d.uv.y] for d in uv_data], dtype=np.float32)

    # Check face clipping against Matt_Bust (excluding silicone nose pads which intentionally touch nose sides)
    min_front_dist = 999.0
    for p_arr in pts_w:
        p = Vector(p_arr.tolist())
        # Check front frame & lenses away from nose-pad contact zone (|X| > 0.016, Y < -0.12)
        if abs(p.x) > 0.016 and p.y < -0.12:
            loc, nrm, _, dist = ref.bvh.find_nearest(p)
            if loc is not None and dist < min_front_dist:
                min_front_dist = float(dist)

    return {
        "mesh_name": mesh_name,
        "style": style,
        "fbx_path": fbx_path,
        "fbx_bytes": os.path.getsize(fbx_path),
        "bones_count": 0,
        "armature_count": len(arms),
        "mesh_count": len(meshes),
        "material_slots": len(me.materials),
        "blender_verts": len(me.vertices),
        "blender_polys": len(me.polygons),
        "triangles": len(me.loop_triangles),
        "unity_split_verts_est": len(split_keys),
        "within_4500_limit": len(split_keys) <= 4500,
        "reimport_rot_deg": [round(math.degrees(a), 2) for a in obj.rotation_euler],
        "reimport_scale": [round(s, 4) for s in obj.scale],
        "head_local_bounds_blender_world_m": {
            "x": [round(float(pts_w[:, 0].min()), 4), round(float(pts_w[:, 0].max()), 4)],
            "y": [round(float(pts_w[:, 1].min()), 4), round(float(pts_w[:, 1].max()), 4)],
            "z": [round(float(pts_w[:, 2].min()), 4), round(float(pts_w[:, 2].max()), 4)],
        },
        "head_local_bounds_unity_local_m": {
            "x": [round(float(pts_l[:, 0].min()), 4), round(float(pts_l[:, 0].max()), 4)],
            "y_up": [round(float(pts_l[:, 1].min()), 4), round(float(pts_l[:, 1].max()), 4)],
            "z_fwd": [round(float(pts_l[:, 2].min()), 4), round(float(pts_l[:, 2].max()), 4)],
        },
        "lens_diameter_mm": 49.0 if style == "round_glasses" else 39.5,
        "min_front_face_clearance_mm": round(min_front_dist * 1000.0, 2),
        "uv0_bounds": {
            "u": [round(float(uvs[:, 0].min()), 4), round(float(uvs[:, 0].max()), 4)],
            "v": [round(float(uvs[:, 1].min()), 4), round(float(uvs[:, 1].max()), 4)],
        },
    }


def export_rigid_eyewear(ref: HeadBustRef, style: str, out_fbx: str, mesh_name: str) -> dict:
    bm = build_eyewear_bmesh(ref, style=style)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(me)
    bm.free()

    mat = bpy.data.materials.new(name=f"{mesh_name}_Mat")
    mat.use_nodes = True
    me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new(mesh_name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    # Match Human_Eyewear_Luuke_Glasses_Black.fbx exact head-local FBX convention:
    # bake_space_transform=True with axis_forward='-Z', axis_up='Y' bakes Unity Y-up, +Z-forward
    # directly into mesh verts so Unity mounts at localPosition=0, localRotation=identity, localScale=1!
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Z",
        axis_up="Y",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        bake_space_transform=True,
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        add_leaf_bones=False,
    )

    metrics = compute_eyewear_metrics(out_fbx, mesh_name, style, ref)
    print(
        f"  [{mesh_name}] {metrics['blender_verts']:,} verts | {metrics['triangles']:,} tris | "
        f"~{metrics['unity_split_verts_est']:,} Unity split verts (<=4500: {metrics['within_4500_limit']}) | "
        f"{metrics['fbx_bytes']:,} bytes | rot={metrics['reimport_rot_deg']}"
    )
    return metrics


# =============================================================================
# 7. AAA PBR TEXTURE SYNTHESIZER (512 RGB ALB + 256 NRM + 256 HDRP MASKMAP)
# =============================================================================
def build_all_eyewear_textures():
    """
    Generates all 8 PBR textures strictly within Human_Eyewear SDK limits (<= 512 px, <= 0.5 MB/item):
      Round Glasses:
        - round_glasses_black_alb.png (512x512 sRGB RGB)
        - round_glasses_gold_alb.png  (512x512 sRGB RGB)
        - round_glasses_nrm.png       (256x256 OpenGL +Y RGB)
        - round_glasses_mask.png      (256x256 HDRP MaskMap RGBA, B=0)
      Small Round Shades:
        - small_shades_black_alb.png  (512x512 sRGB RGB)
        - small_shades_gold_alb.png   (512x512 sRGB RGB)
        - small_shades_nrm.png        (256x256 OpenGL +Y RGB)
        - small_shades_mask.png       (256x256 HDRP MaskMap RGBA, B=0)
    """
    print("\n=== Generating AAA Eyewear PBR Textures (4x 512 Albedo + 2x 256 Normal + 2x 256 HDRP MaskMap) ===")
    res = 512
    yy_px, xx_px = np.mgrid[0:res, 0:res].astype(np.float32)
    U = xx_px / (res - 1.0)
    V = 1.0 - yy_px / (res - 1.0)

    # Clean non-overlapping 4-quadrant UV masks (exact split at U=0.50, V=0.50 so ZERO mip bleed!)
    q_metal = (U < 0.50) & (V >= 0.50)
    q_screw = (U >= 0.355) & (U < 0.495) & (V >= 0.515) & (V < 0.735)
    q_lens = (U >= 0.50) & (V >= 0.50)
    q_tip = (U < 0.50) & (V < 0.50)
    q_pad = (U >= 0.50) & (V < 0.50)

    # Brushed metal micro-grain (anisotropic fine lines along U & V)
    brush_fine = periodic_fbm(res, [(8, 128), (16, 256)], [0.55, 0.45], seed=701)
    brush_soft = periodic_fbm(res, [(16, 16), (48, 48)], [0.60, 0.40], seed=702)

    # Crisp hinge screw-slot relief centered in UV_METAL_SCREW = (0.37..0.47, 0.54..0.72)
    su = (U - 0.42) / 0.042
    sv = (V - 0.63) / 0.075
    s_rad = np.sqrt(su * su + sv * sv)
    screw_slot = np.exp(-((sv / 0.14) ** 2)) * (s_rad < 0.72).astype(np.float32) * q_screw.astype(np.float32)
    screw_ring = np.exp(-(((s_rad - 0.80) / 0.09) ** 2)) * q_screw.astype(np.float32)

    # Radial coordinates inside Left & Right lens circles
    dl_l = np.sqrt(((U - 0.64) / 0.105) ** 2 + ((V - 0.75) / 0.105) ** 2)
    dl_r = np.sqrt(((U - 0.86) / 0.105) ** 2 + ((V - 0.75) / 0.105) ** 2)
    lens_r = np.minimum(dl_l, dl_r)
    lens_edge_ao = clamp01(1.0 - 0.18 * np.clip((lens_r - 0.78) / 0.28, 0.0, 1.0))
    # Subtle diagonal anti-reflective glass gradient (upper-left to lower-right)
    lens_diag = clamp01(0.5 + 0.35 * ((U - 0.75) * 2.2 + (V - 0.75) * 2.2))

    # Tortoiseshell organic mottled pattern for Gold variants' ear tips!
    tort_a = periodic_fbm(res, [(10, 14), (24, 32), (48, 64)], [0.48, 0.34, 0.18], seed=803)
    tort_b = periodic_fbm(res, [(14, 10), (32, 24)], [0.60, 0.40], seed=804)
    tort_mottle = clamp01((tort_a * 0.65 + tort_b * 0.35 - 0.28) / 0.44)

    # Subtle matte acetate micro-pebble for black ear tips
    tip_micro = periodic_fbm(res, [(64, 64), (128, 128)], [0.55, 0.45], seed=805)

    # Nose-pad soft frosted silicone center-to-edge cushion shading
    np_d = np.sqrt(((U - 0.75) / 0.20) ** 2 + ((V - 0.25) / 0.20) ** 2)
    pad_grad = clamp01(1.0 - 0.22 * np.clip(np_d, 0.0, 1.2))

    def compose_albedo(metal_rgb, lens_inner_rgb, lens_outer_rgb, tip_dark_rgb, tip_light_rgb, pad_rgb, use_tortoise: bool):
        col = np.zeros((res, res, 3), dtype=np.float32)

        # Q1: Brushed metal frame
        m_base = np.array(metal_rgb, dtype=np.float32)[None, None, :]
        m_mod = 0.88 + 0.18 * brush_fine + 0.06 * brush_soft
        m_col = clamp01(m_base * m_mod[..., None])
        # Subtle recessed darkening inside hinge screw slot
        m_col *= (1.0 - 0.55 * screw_slot - 0.18 * screw_ring)[..., None]
        col = np.where(q_metal[..., None], m_col, col)

        # Q2: Optical / Sunglasses lenses
        l_in = np.array(lens_inner_rgb, dtype=np.float32)[None, None, :]
        l_ou = np.array(lens_outer_rgb, dtype=np.float32)[None, None, :]
        l_t = clamp01(lens_r * 0.65 + lens_diag * 0.25)
        l_col = l_in * (1.0 - l_t[..., None]) + l_ou * l_t[..., None]
        l_col *= (0.86 + 0.14 * lens_edge_ao)[..., None]
        col = np.where(q_lens[..., None], clamp01(l_col), col)

        # Q3: Contoured Temple-Tip Ear Sleeves
        td = np.array(tip_dark_rgb, dtype=np.float32)[None, None, :]
        tl = np.array(tip_light_rgb, dtype=np.float32)[None, None, :]
        if use_tortoise:
            t_col = td * (1.0 - tort_mottle[..., None]) + tl * tort_mottle[..., None]
            t_col *= (0.94 + 0.10 * tip_micro)[..., None]
        else:
            t_col = td * (0.90 + 0.18 * tip_micro)[..., None]
        col = np.where(q_tip[..., None], clamp01(t_col), col)

        # Q4: Contoured Warm-Translucent Silicone Nose Pads
        p_base = np.array(pad_rgb, dtype=np.float32)[None, None, :]
        p_col = clamp01(p_base * (0.90 + 0.14 * pad_grad + 0.04 * tip_micro)[..., None])
        col = np.where(q_pad[..., None], p_col, col)
        return col

    # 1) Round Glasses — Black (satin matte-black metal + crisp cool-grey/clear optical glass + warm silicone pads)
    alb_rg_black = compose_albedo(
        metal_rgb=(0.088, 0.092, 0.100),
        lens_inner_rgb=(0.76, 0.82, 0.87),
        lens_outer_rgb=(0.62, 0.69, 0.76),
        tip_dark_rgb=(0.068, 0.070, 0.075),
        tip_light_rgb=(0.095, 0.098, 0.105),
        pad_rgb=(0.86, 0.81, 0.74),
        use_tortoise=False,
    )
    save_rgb(os.path.join(TEX_DIR, "round_glasses_black_alb.png"), alb_rg_black, out_size=512)

    # 2) Round Glasses — Gold (rich brushed warm gold + clean optical glass + cream/amber-tortoise ear tips!)
    alb_rg_gold = compose_albedo(
        metal_rgb=(0.86, 0.68, 0.30),
        lens_inner_rgb=(0.80, 0.84, 0.87),
        lens_outer_rgb=(0.68, 0.73, 0.78),
        tip_dark_rgb=(0.30, 0.18, 0.09),
        tip_light_rgb=(0.86, 0.72, 0.50),   # warm cream/amber tortoise ear tips!
        pad_rgb=(0.90, 0.85, 0.76),
        use_tortoise=True,
    )
    save_rgb(os.path.join(TEX_DIR, "round_glasses_gold_alb.png"), alb_rg_gold, out_size=512)

    # 3) Small Round Sunglasses — Black (sleek satin black + deep pitch-dark charcoal-green/black G-15 lenses!)
    alb_ss_black = compose_albedo(
        metal_rgb=(0.078, 0.082, 0.088),
        lens_inner_rgb=(0.030, 0.044, 0.036),   # authentic pitch-dark G-15 green-charcoal tint!
        lens_outer_rgb=(0.018, 0.028, 0.023),
        tip_dark_rgb=(0.060, 0.062, 0.066),
        tip_light_rgb=(0.085, 0.088, 0.092),
        pad_rgb=(0.74, 0.72, 0.68),
        use_tortoise=False,
    )
    save_rgb(os.path.join(TEX_DIR, "small_shades_black_alb.png"), alb_ss_black, out_size=512)

    # 4) Small Round Sunglasses — Gold (warm brushed gold + deep dark espresso/charcoal lenses + dark tortoise tips!)
    alb_ss_gold = compose_albedo(
        metal_rgb=(0.88, 0.70, 0.29),
        lens_inner_rgb=(0.046, 0.034, 0.025),   # deep dark espresso/charcoal vintage lenses!
        lens_outer_rgb=(0.026, 0.020, 0.016),
        tip_dark_rgb=(0.11, 0.06, 0.03),
        tip_light_rgb=(0.44, 0.24, 0.10),       # rich dark tortoiseshell ear tips!
        pad_rgb=(0.86, 0.80, 0.71),
        use_tortoise=True,
    )
    save_rgb(os.path.join(TEX_DIR, "small_shades_gold_alb.png"), alb_ss_gold, out_size=512)

    # Normals (256x256 OpenGL +Y) & HDRP MaskMaps (256x256 RGBA, R=Metallic, G=AO, B=0, A=Smoothness)
    for prefix, is_shades in (("round_glasses", False), ("small_shades", True)):
        h = np.full((res, res), 0.5, dtype=np.float32)
        # Subtle brushed metal micro-grain + crisp recessed hinge screw-slot relief
        h_metal = 0.5 + 0.14 * brush_fine - 0.45 * screw_slot - 0.16 * screw_ring
        h = np.where(q_metal, h_metal, h)
        # Perfectly optically smooth glass lenses (zero waviness!)
        h = np.where(q_lens, 0.5, h)
        # Fine tactile matte texture on ear tips & soft frosted micro-grain on nose pads
        h = np.where(q_tip, 0.5 + 0.08 * tip_micro, h)
        h = np.where(q_pad, 0.5 + 0.04 * tip_micro, h)

        metal = np.zeros((res, res), dtype=np.float32)
        ao = np.full((res, res), 0.94, dtype=np.float32)
        smooth = np.full((res, res), 0.40, dtype=np.float32)

        if not is_shades:
            # Round Glasses MaskMap spec:
            # R metallic: 0.90 metal / 0.08 optical lenses / 0.0 tips & pads
            # A smoothness: 0.95 lenses / 0.78 metal / 0.35 ear tips / 0.42 pads
            metal = np.where(q_metal, 0.90, metal)
            metal = np.where(q_lens, 0.08, metal)
            smooth = np.where(q_metal, 0.78, smooth)
            smooth = np.where(q_lens, 0.95, smooth)
            smooth = np.where(q_tip, 0.35, smooth)
            smooth = np.where(q_pad, 0.42, smooth)
        else:
            # Small Round Sunglasses MaskMap spec:
            # R metallic: 0.92 metal / 0.22 subtle metallic sheen on dark sunglasses lenses / 0.0 tips & pads
            # A smoothness: 0.96 mirror-gloss dark lenses / 0.80 metal / 0.38 ear tips / 0.42 pads
            metal = np.where(q_metal, 0.92, metal)
            metal = np.where(q_lens, 0.22, metal)
            smooth = np.where(q_metal, 0.80, smooth)
            smooth = np.where(q_lens, 0.96, smooth)
            smooth = np.where(q_tip, 0.38, smooth)
            smooth = np.where(q_pad, 0.42, smooth)

        ao = np.where(q_metal, clamp01(0.92 + 0.06 * brush_soft - 0.35 * screw_slot), ao)
        ao = np.where(q_lens, lens_edge_ao, ao)
        ao = np.where(q_tip, 0.90, ao)
        ao = np.where(q_pad, clamp01(0.86 + 0.10 * pad_grad), ao)

        save_nrm(os.path.join(TEX_DIR, f"{prefix}_nrm.png"), h, strength=2.6, out_size=256)
        save_mask(os.path.join(TEX_DIR, f"{prefix}_mask.png"), metal, ao, smooth, out_size=256)
        print(f"  [tex] Saved {prefix}_{{black,gold}}_alb.png (512 RGB) + {prefix}_nrm.png (256) + {prefix}_mask.png (256 RGBA, B=0)")


# =============================================================================
# 8. 6-PANEL CYCLES VERIFICATION SHEET ON MATT_BUST.FBX
# =============================================================================
def build_eyewear_cycles_mat(name: str, alb_path: str, nrm_path: str, msk_path: str, optical_clear_glass: bool):
    """
    Builds Cycles Principled BSDF driven directly by our exact Albedo, Normal & HDRP MaskMap.
    For Round Glasses optical lenses (UV U>=0.5, V>=0.5), enables realistic physical thin-glass
    optical transmission so Matt's eyes show clearly through the curved lenses with crisp glossy
    glass highlights, while Small Round Shades remain deep dark mirror-gloss sunglasses!
    """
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

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(tex_alb.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Green"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    inv_r = nt.nodes.new("ShaderNodeMath")
    inv_r.operation = "SUBTRACT"
    inv_r.inputs[0].default_value = 1.0
    nt.links.new(tex_msk.outputs["Alpha"], inv_r.inputs[1])
    nt.links.new(inv_r.outputs["Value"], bsdf.inputs["Roughness"])

    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.35
        bsdf.inputs["Coat Roughness"].default_value = 0.04

    # On Round Glasses optical lenses (Q2: U>0.5, V>0.5), blend crystal-clear thin optical glass
    # (IOR 1.50, subtle cool-grey tint + glossy reflection) so eyes are clearly visible through lenses!
    if optical_clear_glass:
        uv_node = nt.nodes.new("ShaderNodeTexCoord")
        sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(uv_node.outputs["UV"], sep_uv.inputs["Vector"])

        gt_u = nt.nodes.new("ShaderNodeMath")
        gt_u.operation = "GREATER_THAN"
        gt_u.inputs[1].default_value = 0.50
        nt.links.new(sep_uv.outputs["X"], gt_u.inputs[0])

        gt_v = nt.nodes.new("ShaderNodeMath")
        gt_v.operation = "GREATER_THAN"
        gt_v.inputs[1].default_value = 0.50
        nt.links.new(sep_uv.outputs["Y"], gt_v.inputs[0])

        is_lens = nt.nodes.new("ShaderNodeMath")
        is_lens.operation = "MULTIPLY"
        nt.links.new(gt_u.outputs["Value"], is_lens.inputs[0])
        nt.links.new(gt_v.outputs["Value"], is_lens.inputs[1])

        # Architectural thin-glass mix: 76% transparent tinted optical pass + 24% glossy Fresnel specular reflection!
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        transp.inputs["Color"].default_value = (0.90, 0.93, 0.96, 1.0)
        gloss = nt.nodes.new("ShaderNodeBsdfGlossy")
        gloss.inputs["Color"].default_value = (0.92, 0.96, 1.00, 1.0)
        gloss.inputs["Roughness"].default_value = 0.04
        fres = nt.nodes.new("ShaderNodeFresnel")
        fres.inputs["IOR"].default_value = 1.48
        # Boost minimum subtle optical glare slightly so thin lens contour reads crisply in studio lighting
        fres_add = nt.nodes.new("ShaderNodeMath")
        fres_add.operation = "MULTIPLY_ADD"
        fres_add.inputs[1].default_value = 0.65
        fres_add.inputs[2].default_value = 0.10
        fres_add.use_clamp = True
        nt.links.new(fres.outputs["Fac"], fres_add.inputs[0])

        lens_mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(fres_add.outputs["Value"], lens_mix.inputs["Fac"])
        nt.links.new(transp.outputs["BSDF"], lens_mix.inputs[1])
        nt.links.new(gloss.outputs["BSDF"], lens_mix.inputs[2])

        final_mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(is_lens.outputs["Value"], final_mix.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], final_mix.inputs[1])
        nt.links.new(lens_mix.outputs["Shader"], final_mix.inputs[2])
        nt.links.new(final_mix.outputs["Shader"], out.inputs["Surface"])

    return mat


def make_bust_skin_mat():
    mat = bpy.data.materials.new("MattBustSkin")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.50, 0.36, 0.28, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.60
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.10
    return mat


def setup_eyewear_studio(width: int = 640, height: int = 560, samples: int = 44):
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
    sc.cycles.max_bounces = 8
    sc.cycles.transparent_max_bounces = 8
    sc.render.resolution_x = width
    sc.render.resolution_y = height
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    # Clean neutral studio world with balanced reflection tone for gold/black frames & glossy lenses!
    w = bpy.data.worlds.new("EyewearStudioWorld")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.17, 0.18, 0.21, 1.0)
    bg.inputs["Strength"].default_value = 0.72

    # Balanced 4-point eyewear studio softbox rig (zero skin washout, crisp metal & lens highlights!)
    for lname, loc, rot_deg, energy, size, col in (
        ("KeyBox",  (0.55, -0.75, 0.52), (55, 0, 36),   22, 0.42, (1.00, 0.97, 0.92)),
        ("FillBox", (-0.65, -0.60, 0.32), (68, 0, -48), 11, 0.55, (0.86, 0.92, 1.00)),
        ("TopCard", (0.00, -0.35, 0.72), (24, 0, 0),    12, 0.65, (0.98, 0.99, 1.00)),
        ("RimBox",  (0.20,  0.65, 0.45), (120, 0, 165), 16, 0.40, (0.96, 0.98, 1.00)),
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
    cam_d.lens = 72.0
    cam_d.clip_start = 0.01
    cam = bpy.data.objects.new("Cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def aim_camera(cam, eye: Vector, target: Vector, lens: float = 72.0):
    cam.data.lens = lens
    cam.location = eye
    direction = (target - eye).normalized()
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def mount_bust_and_eyewear(fbx_path: str, mat_eyewear, x_offset: float = 0.0, rot_z_deg: float = 0.0, include_bust: bool = True):
    """
    Mounts Matt_Bust.fbx shifted cleanly to mixamorig:Head origin (0,0,0) and parents our re-imported
    rigid head-local eyewear FBX directly at (0,0,0) — identical to Unity mixamorig:Head attachment!
    """
    root = bpy.data.objects.new(f"HeadMount_{x_offset:+.2f}_{rot_z_deg:+.0f}", None)
    bpy.context.scene.collection.objects.link(root)
    root.location = (x_offset, 0.0, 0.0)
    root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))

    if include_bust:
        b0 = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=os.path.join(SDK_HUMAN, "Matt_Bust.fbx"))
        added = [o for o in bpy.data.objects if o not in b0]
        arm = next(o for o in added if o.type == "ARMATURE")
        bust = next(o for o in added if o.type == "MESH")
        head_pos = (arm.matrix_world @ arm.data.bones["mixamorig:Head"].head_local).copy()
        me = bust.data
        me.transform(Matrix.Translation(-head_pos) @ bust.matrix_world)
        me.update()
        bust.parent = root
        bust.location = (0, 0, 0)
        bust.rotation_euler = (0, 0, 0)
        bust.scale = (1, 1, 1)
        bust.matrix_parent_inverse = Matrix.Identity(4)
        for m in list(bust.modifiers):
            bust.modifiers.remove(m)
        bust.data.materials.clear()
        bust.data.materials.append(make_bust_skin_mat())
        for o in added:
            if o != bust:
                bpy.data.objects.remove(o, do_unlink=True)

    b1 = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=fbx_path)
    added_g = [o for o in bpy.data.objects if o not in b1]
    g_obj = next(o for o in added_g if o.type == "MESH")
    g_obj.data.materials.clear()
    g_obj.data.materials.append(mat_eyewear)
    g_obj.parent = root
    g_obj.matrix_parent_inverse = Matrix.Identity(4)
    bpy.context.view_layer.update()
    return root, g_obj


def render_eyewear_verification_sheet():
    print("\n=== Rendering 6-Panel Cycles Eyewear Verification Sheet (output/blender_eyewear_verify.png) ===")
    rg_fbx = os.path.join(FBX_DIR, "RoundGlasses.fbx")
    ss_fbx = os.path.join(FBX_DIR, "SmallRoundShades.fbx")
    tmp_dir = os.path.join(OUT_DIR, "_panels")
    os.makedirs(tmp_dir, exist_ok=True)

    pw, ph = 640, 560
    panels = []

    # Panel 1: Round Glasses — Black (Front + 3/4 on Matt_Bust)
    sc, cam = setup_eyewear_studio(pw, ph, samples=44)
    mat_rgb = build_eyewear_cycles_mat(
        "MatRG_Black",
        os.path.join(TEX_DIR, "round_glasses_black_alb.png"),
        os.path.join(TEX_DIR, "round_glasses_nrm.png"),
        os.path.join(TEX_DIR, "round_glasses_mask.png"),
        optical_clear_glass=True,
    )
    mount_bust_and_eyewear(rg_fbx, mat_rgb, x_offset=-0.140, rot_z_deg=6)
    mount_bust_and_eyewear(rg_fbx, mat_rgb, x_offset=+0.145, rot_z_deg=-38)
    aim_camera(cam, Vector((0.0, -0.94, 0.115)), Vector((0.0, -0.04, 0.088)), lens=70.0)
    p1 = os.path.join(tmp_dir, "p1_rg_black.png")
    sc.render.filepath = p1
    bpy.ops.render.render(write_still=True)
    panels.append(("Round Glasses Black — Front / 3/4 (49 mm Optical)", p1))

    # Panel 2: Round Glasses — Gold (Side Ear-Fit + 3/4 on Matt_Bust)
    sc, cam = setup_eyewear_studio(pw, ph, samples=44)
    mat_rgg = build_eyewear_cycles_mat(
        "MatRG_Gold",
        os.path.join(TEX_DIR, "round_glasses_gold_alb.png"),
        os.path.join(TEX_DIR, "round_glasses_nrm.png"),
        os.path.join(TEX_DIR, "round_glasses_mask.png"),
        optical_clear_glass=True,
    )
    mount_bust_and_eyewear(rg_fbx, mat_rgg, x_offset=-0.155, rot_z_deg=86)
    mount_bust_and_eyewear(rg_fbx, mat_rgg, x_offset=+0.155, rot_z_deg=-32)
    aim_camera(cam, Vector((0.0, -0.96, 0.112)), Vector((0.0, -0.04, 0.088)), lens=70.0)
    p2 = os.path.join(tmp_dir, "p2_rg_gold_side.png")
    sc.render.filepath = p2
    bpy.ops.render.render(write_still=True)
    panels.append(("Round Glasses Gold — Side Ear-Fit / 3/4", p2))

    # Panel 3: Small Round Shades — Black (Front + 3/4 on Matt_Bust)
    sc, cam = setup_eyewear_studio(pw, ph, samples=44)
    mat_ssb = build_eyewear_cycles_mat(
        "MatSS_Black",
        os.path.join(TEX_DIR, "small_shades_black_alb.png"),
        os.path.join(TEX_DIR, "small_shades_nrm.png"),
        os.path.join(TEX_DIR, "small_shades_mask.png"),
        optical_clear_glass=False,
    )
    mount_bust_and_eyewear(ss_fbx, mat_ssb, x_offset=-0.140, rot_z_deg=6)
    mount_bust_and_eyewear(ss_fbx, mat_ssb, x_offset=+0.145, rot_z_deg=-38)
    aim_camera(cam, Vector((0.0, -0.94, 0.115)), Vector((0.0, -0.04, 0.088)), lens=70.0)
    p3 = os.path.join(tmp_dir, "p3_ss_black.png")
    sc.render.filepath = p3
    bpy.ops.render.render(write_still=True)
    panels.append(("Small Round Shades Black — Front / 3/4 (39.5 mm G-15)", p3))

    # Panel 4: Small Round Shades — Gold (Side Ear-Fit + 3/4 on Matt_Bust)
    sc, cam = setup_eyewear_studio(pw, ph, samples=44)
    mat_ssg = build_eyewear_cycles_mat(
        "MatSS_Gold",
        os.path.join(TEX_DIR, "small_shades_gold_alb.png"),
        os.path.join(TEX_DIR, "small_shades_nrm.png"),
        os.path.join(TEX_DIR, "small_shades_mask.png"),
        optical_clear_glass=False,
    )
    mount_bust_and_eyewear(ss_fbx, mat_ssg, x_offset=-0.155, rot_z_deg=86)
    mount_bust_and_eyewear(ss_fbx, mat_ssg, x_offset=+0.155, rot_z_deg=-32)
    aim_camera(cam, Vector((0.0, -0.96, 0.112)), Vector((0.0, -0.04, 0.088)), lens=70.0)
    p4 = os.path.join(tmp_dir, "p4_ss_gold_side.png")
    sc.render.filepath = p4
    bpy.ops.render.render(write_still=True)
    panels.append(("Small Round Shades Gold — Side Ear-Fit / 3/4", p4))

    # Panel 5: Hero Macro Close-Up showing Nose Bridge, 3D Nose Pads on Nose, Beveled Rim, Curved Lens & Barrel Hinge!
    sc, cam = setup_eyewear_studio(pw, ph, samples=56)
    mat_mac_rg = build_eyewear_cycles_mat(
        "MatMacro_RG_Gold",
        os.path.join(TEX_DIR, "round_glasses_gold_alb.png"),
        os.path.join(TEX_DIR, "round_glasses_nrm.png"),
        os.path.join(TEX_DIR, "round_glasses_mask.png"),
        optical_clear_glass=True,
    )
    mount_bust_and_eyewear(rg_fbx, mat_mac_rg, x_offset=0.0, rot_z_deg=-24)
    aim_camera(cam, Vector((0.105, -0.455, 0.126)), Vector((0.014, -0.148, 0.098)), lens=80.0)
    p5 = os.path.join(tmp_dir, "p5_macro_detail.png")
    sc.render.filepath = p5
    bpy.ops.render.render(write_still=True)
    panels.append(("Macro Detail: Bridge, Silicone Nose Pads, Rim & Hinge Screw", p5))

    # Panel 6: Direct Side-by-Side Size & Lens Comparison (49 mm Round Glasses vs 39.5 mm Small Round Shades!)
    sc, cam = setup_eyewear_studio(pw, ph, samples=56)
    mat_cmp_rg = build_eyewear_cycles_mat(
        "MatCmp_RG_Gold",
        os.path.join(TEX_DIR, "round_glasses_gold_alb.png"),
        os.path.join(TEX_DIR, "round_glasses_nrm.png"),
        os.path.join(TEX_DIR, "round_glasses_mask.png"),
        optical_clear_glass=True,
    )
    mat_cmp_ss = build_eyewear_cycles_mat(
        "MatCmp_SS_Gold",
        os.path.join(TEX_DIR, "small_shades_gold_alb.png"),
        os.path.join(TEX_DIR, "small_shades_nrm.png"),
        os.path.join(TEX_DIR, "small_shades_mask.png"),
        optical_clear_glass=False,
    )
    # Place BOTH bare eyewear frames side-by-side cleanly separated at IDENTICAL scale & distance!
    mount_bust_and_eyewear(rg_fbx, mat_cmp_rg, x_offset=-0.086, rot_z_deg=8, include_bust=False)
    mount_bust_and_eyewear(ss_fbx, mat_cmp_ss, x_offset=+0.086, rot_z_deg=-8, include_bust=False)
    bpy.ops.mesh.primitive_plane_add(size=1.4, location=(0.0, 0.05, 0.05), rotation=(math.radians(90), 0.0, 0.0))
    bg_card = bpy.context.active_object
    bg_m = bpy.data.materials.new("BackdropCard")
    bg_m.use_nodes = True
    bg_m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.32, 0.36, 1.0)
    bg_m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    bg_card.data.materials.append(bg_m)

    aim_camera(cam, Vector((0.0, -0.66, 0.132)), Vector((0.0, -0.145, 0.098)), lens=70.0)
    p6 = os.path.join(tmp_dir, "p6_size_compare.png")
    sc.render.filepath = p6
    bpy.ops.render.render(write_still=True)
    panels.append(("Size & Lens Compare: 49 mm Optical vs 39.5 mm Dark Shades", p6))

    # Composite into crisp 3x2 sheet (1920 x 1184 with header bars!)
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

    out_sheet = os.path.join(OUT_DIR, "blender_eyewear_verify.png")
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
# 9. MAIN ENTRY POINT
# =============================================================================
def main():
    t0 = time.time()
    print("=== LuukeRoundEyewear Blender 5.3.1 AAA Generator ===")
    ref = HeadBustRef()

    print("\n=== Building Eyewear 1: Full-Size Round Optical Glasses (RoundGlasses.fbx) ===")
    m_round = export_rigid_eyewear(
        ref, style="round_glasses",
        out_fbx=os.path.join(FBX_DIR, "RoundGlasses.fbx"),
        mesh_name="RoundGlasses",
    )

    print("\n=== Building Eyewear 2: Compact Small Round Sunglasses (SmallRoundShades.fbx) ===")
    m_small = export_rigid_eyewear(
        ref, style="small_shades",
        out_fbx=os.path.join(FBX_DIR, "SmallRoundShades.fbx"),
        mesh_name="SmallRoundShades",
    )

    build_all_eyewear_textures()

    tex_files = sorted(os.listdir(TEX_DIR))
    tex_summary = {}
    for fn in tex_files:
        fp = os.path.join(TEX_DIR, fn)
        im = Image.open(fp)
        tex_summary[fn] = {
            "bytes": os.path.getsize(fp),
            "size": list(im.size),
            "mode": im.mode,
        }

    # Estimate Unity BC1/BC5/BC7 VRAM per item (strictly <= 0.50 MB Human_Eyewear cap!)
    # 512 RGB (BC1 + mips = 174.8 KB) + 256 NRM (BC5 + mips = 87.4 KB) + 256 Mask RGBA (BC7 + mips = 87.4 KB) = 349.5 KB (~0.33 MB!)
    metrics_all = {
        "pack": "LuukeRoundEyewear",
        "blender_version": bpy.app.version_string,
        "generated_s": round(time.time() - t0, 2),
        "reference_glasses_bounds_m": ref.ref_glasses_bounds,
        "meshes": {
            "RoundGlasses": m_round,
            "SmallRoundShades": m_small,
        },
        "textures": tex_summary,
        "est_unity_vram_mb_per_item": 0.33,
        "within_sdk_eyewear_limits": (
            m_round["within_4500_limit"]
            and m_small["within_4500_limit"]
            and m_round["bones_count"] == 0
            and m_small["bones_count"] == 0
            and m_round["material_slots"] == 1
            and m_small["material_slots"] == 1
        ),
    }

    metrics_path = os.path.join(OUT_DIR, "eyewear_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics_all, f, indent=2)
    print(f"  [metrics] Saved {metrics_path}")

    render_eyewear_verification_sheet()
    print(f"\n=== LuukeRoundEyewear DONE in {time.time() - t0:.1f}s ===")


if __name__ == "__main__":
    main()
