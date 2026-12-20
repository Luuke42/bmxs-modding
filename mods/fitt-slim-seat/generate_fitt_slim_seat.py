"""Blender 5.3 Photo-Matched Generator for the Fitt Slim Pivotal BMX Seat Pack.

Adapts the official MashBox SDK Pivotal seat base (BMX_Seat_Vanilla_Bean.fbx)
by preserving its exact pivotal seatpost mounting cradle interface (Y_min = -0.0365 m,
pivotal bolt axis at X=0, Z=0) while sculpting a film-reference ultra-slim Fit ECCD
silhouette (225 x 116 x 42 mm) photo-matched 1:1 to:
  - references/user_ref01_fit_seat_kevlar_goldpatch_script_macro.jpg
  - references/user_ref02_fit_seat_mounted_profile.jpg

Key craftsmanship & SDK compliance:
  - Single mesh, single material, single renderer (BMX_Seat SDK cap <= 10,000 verts)
  - True 3D beveled matte-black molded plastic lower bumper rim hugging bottom perimeter
  - True 3D recessed center woven patch pocket + 3D recessed longitudinal pivotal bolt slit
  - Zero-stretch physical arc-length UV atlas with dedicated high-texel gold-patch island
    and non-overlapping left/right flanks so cursive 'Fittbikes' reads upright L->R on BOTH sides
  - Strict BMX_Seat texture budget (512 RGB Albedo + 512 RGB Normal + 512 RGBA Mask = 0.665 MB <= 1.0 MB)
  - Coordinate convention (proven Blender 5.3 -> Unity FBX, zero mirroring):
      u2b(x_u, y_u, z_u) = Vector((x_u, z_u, y_u))
      export_scene.fbx(axis_forward='Z', axis_up='Y', bake_space_transform=True)
"""

from __future__ import annotations

import math
import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\fitt-slim-seat")
REF_DIR = ROOT / "references"
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"

VANILLA_SEAT_FBX = Path(
    r"C:\Users\roese\Documents\Modding\MashBoxMapsProject\Library\PackageCache"
    r"\com.mg.mashbox.sdk@b563ae72dc\Runtime\Vehicles\BMX\BMX_Seat_Vanilla_Bean.fbx"
)

for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact Unity -> Blender mapping (proven zero-mirroring with axis_forward='Z', axis_up='Y', bake_space_transform=True)
def u2b(x: float, y: float, z: float) -> Vector:
    return Vector((x, z, y))


def load_font(paths: List[str], size: int) -> ImageFont.FreeTypeFont:
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# 1. Fit Slim (225 x 116 x 42 mm) Analytic Profile Functions (Photo-Matched to ref01 + ref02)
# ---------------------------------------------------------------------------
Z_REAR = -0.1040
Z_NOSE = 0.1210
Z_LEN = Z_NOSE - Z_REAR  # 0.2250 m (225 mm)

# Control stations along Z (Unity meters: -Z rear, +Z nose, Z=0 pivotal bolt axis)
# Columns: (z, half_width, y_top_center, y_rim_bottom, crown_drop, shoulder_power)
_PROFILE_CTRL = np.array(
    [
        [-0.1040, 0.0000, -0.0038, -0.0102, 0.0012, 2.2],
        [-0.1005, 0.0255, +0.0022, -0.0124, 0.0034, 2.3],
        [-0.0940, 0.0415, +0.0044, -0.0156, 0.0046, 2.4],
        [-0.0820, 0.0528, +0.0053, -0.0188, 0.0056, 2.5],
        [-0.0680, 0.0574, +0.0055, -0.0206, 0.0062, 2.6],
        [-0.0540, 0.0580, +0.0053, -0.0210, 0.0064, 2.6],
        [-0.0360, 0.0532, +0.0049, -0.0202, 0.0062, 2.5],
        [-0.0160, 0.0450, +0.0044, -0.0186, 0.0058, 2.4],
        [+0.0040, 0.0364, +0.0041, -0.0166, 0.0053, 2.3],
        [+0.0260, 0.0290, +0.0039, -0.0144, 0.0048, 2.2],
        [+0.0520, 0.0238, +0.0035, -0.0124, 0.0044, 2.2],
        [+0.0800, 0.0212, +0.0028, -0.0110, 0.0040, 2.1],
        [+0.1020, 0.0186, +0.0015, -0.0100, 0.0035, 2.1],
        [+0.1140, 0.0132, -0.0002, -0.0094, 0.0026, 2.0],
        [+0.1190, 0.0072, -0.0020, -0.0090, 0.0016, 2.0],
        [+0.1210, 0.0000, -0.0042, -0.0088, 0.0008, 2.0],
    ],
    dtype=np.float64,
)


def _catmull_rom_1d(xs: np.ndarray, ys: np.ndarray, x: float) -> float:
    """Monotonic-guarded Catmull-Rom / PCHIP-like smooth 1D interpolation."""
    if x <= xs[0]:
        return float(ys[0])
    if x >= xs[-1]:
        return float(ys[-1])
    i = int(np.searchsorted(xs, x) - 1)
    i = max(0, min(len(xs) - 2, i))

    # Fritsch-Carlson PCHIP tangents for zero overshoot & smooth C1 curvature
    n = len(xs)
    h = np.diff(xs)
    d = np.diff(ys) / h

    def tangent(k: int) -> float:
        if k == 0:
            return float(d[0])
        if k == n - 1:
            return float(d[-1])
        if d[k - 1] * d[k] <= 0.0:
            return 0.0
        w1 = 2.0 * h[k] + h[k - 1]
        w2 = h[k] + 2.0 * h[k - 1]
        return float((w1 + w2) / (w1 / d[k - 1] + w2 / d[k]))

    m0 = tangent(i)
    m1 = tangent(i + 1)
    hi = float(xs[i + 1] - xs[i])
    t = float((x - xs[i]) / hi)
    t2 = t * t
    t3 = t2 * t
    h00 = 2 * t3 - 3 * t2 + 1
    h10 = t3 - 2 * t2 + t
    h01 = -2 * t3 + 3 * t2
    h11 = t3 - t2
    return float(h00 * ys[i] + h10 * hi * m0 + h01 * ys[i + 1] + h11 * hi * m1)


def eval_profile(z: float) -> Tuple[float, float, float, float, float]:
    """Return (half_w, y_top, y_rim, crown_drop, sh_pow) at Unity Z."""
    zs = _PROFILE_CTRL[:, 0]
    hw = max(0.0, _catmull_rom_1d(zs, _PROFILE_CTRL[:, 1], z))
    yt = _catmull_rom_1d(zs, _PROFILE_CTRL[:, 2], z)
    yr = _catmull_rom_1d(zs, _PROFILE_CTRL[:, 3], z)
    cd = max(0.0005, _catmull_rom_1d(zs, _PROFILE_CTRL[:, 4], z))
    sp = _catmull_rom_1d(zs, _PROFILE_CTRL[:, 5], z)
    return hw, yt, yr, cd, sp


def cover_cross_section_pt(z: float, s: float) -> Tuple[float, float]:
    """Evaluate Unity (X, Y) on the Kevlar outer cover at longitudinal Z and signed fraction s in [-1, 1].

    s = 0 is top centerline; s = +/-1 is the lower upholstery tuck seam directly above the molded plastic rim.
    """
    hw, y_top, y_rim, crown_drop, sh_pow = eval_profile(z)
    # Leave 3.6 mm vertical height for the beveled molded plastic lower bumper rim
    rim_h = 0.0036 * min(1.0, max(0.45, hw / 0.025))
    y_tuck = y_rim + rim_h
    if y_tuck > y_top - 0.0020:
        y_tuck = y_top - 0.0020

    sign = 1.0 if s >= 0.0 else -1.0
    a = abs(s)

    # Tight flat-deck slim saddle cross section (cf. user_ref01 + user_ref02):
    #   a in [0, 0.72]: sleek broad gently-crowned top deck
    #   a in [0.72, 1.0]: crisp tight rounded wraparound edge tucking neatly into lower plastic rim
    if a <= 0.72:
        u = a / 0.72
        # Horizontal width smoothly approaches ~94% of half_w at shoulder onset
        x = sign * hw * (0.945 * math.sin(u * math.pi * 0.5))
        y = y_top - crown_drop * (u ** sh_pow)
    else:
        u = (a - 0.72) / 0.28  # 0 at shoulder -> 1 at tuck seam
        y_sh = y_top - crown_drop
        # Smooth wraparound arc reaching exact peak hw around u=0.45, then tucking 1.2mm inward at rim
        x_sh = 0.945 * hw
        x_tuck = max(0.0, hw - 0.0014 * min(1.0, hw / 0.03))
        bulge = hw - (0.5 * (x_sh + x_tuck))
        x_mag = x_sh * (1.0 - u) + x_tuck * u + math.sin(u * math.pi) * max(0.0003, bulge * 1.15)
        # Smooth cubic drop from shoulder to tuck seam with vertical tangency around mid-flank
        y_drop = (y_sh - y_tuck) * (0.5 - 0.5 * math.cos(u * math.pi)) ** 0.92
        x = sign * x_mag
        y = y_sh - y_drop

    return x, y


# Patch parameters (centered right over pivotal bolt axis Z=0..+0.002 m, matching user_ref01 + user_ref02)
PATCH_Z_CENTER = 0.0020
PATCH_HALF_W = 0.0124   # 24.8 mm wide
PATCH_HALF_L = 0.0160   # 32.0 mm long
SLIT_HALF_W = 0.00095   # 1.9 mm wide pivotal access slit
SLIT_HALF_L = 0.0094    # 18.8 mm long pivotal access slit

# UV Atlas coordinates (100% non-overlapping, generous mipmap margins)
# Island 1 (Seamless Kevlar Cover): U in [0.02, 0.98], V_center = 0.58, V_half = 0.38 -> V in [0.20, 0.96]
UV_COVER_U0, UV_COVER_U1 = 0.02, 0.98
UV_COVER_VC = 0.58
UV_COVER_VH = 0.38
# Island 2 (Dedicated High-Res Gold Woven Patch tucked in nose-corner void):
#   At U >= 0.67 (Z >= +0.048), cover V_min >= 0.42 -> [0.68..0.98] x [0.02..0.37] has >22px margin!
UV_PATCH_U0, UV_PATCH_U1 = 0.68, 0.97
UV_PATCH_V0, UV_PATCH_V1 = 0.03, 0.37
# Island 3 (Molded Plastic Bumper Rim & Adapted SDK Underside Shell):
#   Tucked cleanly in [0.02..0.62] x [0.02..0.14] (>24px below cover V_min = 0.20!)
UV_PLASTIC_U0, UV_PLASTIC_U1 = 0.02, 0.62
UV_PLASTIC_V0, UV_PLASTIC_V1 = 0.02, 0.14


def compute_max_half_arc() -> float:
    """Measure maximum physical half-arc length across cover (for zero-stretch UV scaling)."""
    max_arc = 0.0
    for z in np.linspace(Z_REAR + 0.005, Z_NOSE - 0.005, 60):
        pts = [cover_cross_section_pt(float(z), float(s)) for s in np.linspace(0.0, 1.0, 25)]
        arc = sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]) for k in range(len(pts) - 1))
        max_arc = max(max_arc, arc)
    return max_arc


MAX_HALF_ARC = compute_max_half_arc()


def cover_uv_from_zs(z: float, s: float, half_arc_ratio: float) -> Tuple[float, float]:
    """Map (z, signed_arc_frac s in [-1,1]) -> zero-stretch UV inside Island 1."""
    u_t = (z - Z_REAR) / Z_LEN
    u = UV_COVER_U0 + (UV_COVER_U1 - UV_COVER_U0) * u_t
    v = UV_COVER_VC + UV_COVER_VH * half_arc_ratio * s
    return u, v


# ---------------------------------------------------------------------------
# 2. Parse Official MashBox SDK BMX_Seat_Vanilla_Bean.fbx Underside Shell
# ---------------------------------------------------------------------------
def _parse_float_array(block: str, key: str) -> List[float]:
    m = re.search(rf"{key}:\s*\*\d+\s*\{{\s*a:\s*([^}}]+)\}}", block)
    if not m:
        return []
    return [float(x) for x in m.group(1).replace("\n", "").split(",") if x.strip()]


def _parse_int_array(block: str, key: str) -> List[int]:
    m = re.search(rf"{key}:\s*\*\d+\s*\{{\s*a:\s*([^}}]+)\}}", block)
    if not m:
        return []
    return [int(x) for x in m.group(1).replace("\n", "").split(",") if x.strip()]


def parse_vanilla_underside_cradle(fbx_path: Path) -> Tuple[np.ndarray, List[List[int]]]:
    """Extract & slim-adapt the authentic MashBox SDK pivotal underside shell & cradle ribs."""
    txt = fbx_path.read_text(encoding="utf-8", errors="ignore")
    gm = re.search(r'Geometry:\s*(\d+),\s*"Geometry::([^"]*)",\s*"Mesh"\s*\{', txt)
    if not gm:
        raise RuntimeError(f"No Geometry block found in {fbx_path}")
    s = gm.start()
    depth = 0
    end = s
    for i in range(s, len(txt)):
        if txt[i] == "{":
            depth += 1
        elif txt[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    blk = txt[s:end]

    vr = _parse_float_array(blk, "Vertices")
    ir = _parse_int_array(blk, "PolygonVertexIndex")
    ui = _parse_int_array(blk, "UVIndex")

    pts_fbx = np.array([(vr[i], vr[i + 1], vr[i + 2]) for i in range(0, len(vr), 3)], dtype=np.float64)
    if np.abs(pts_fbx).max() > 1.0:
        pts_fbx *= 0.01
    # Vanilla Bean Unity coords: P_u = (-x_fbx, y_fbx, z_fbx)
    pts_u = np.column_stack([-pts_fbx[:, 0], pts_fbx[:, 1], pts_fbx[:, 2]])

    faces, fuvs, cv, cu = [], [], [], []
    for k, vi in enumerate(ir):
        if vi < 0:
            cv.append(~vi)
            cu.append(ui[k])
            faces.append(cv)
            fuvs.append(cu)
            cv, cu = [], []
        else:
            cv.append(vi)
            cu.append(ui[k])

    # Identify Island 0 (largest UV component = outer cover) and keep ONLY underside shell islands!
    u2f: Dict[int, List[int]] = {}
    for fi, fuv in enumerate(fuvs):
        for u in fuv:
            u2f.setdefault(u, []).append(fi)
    adj = [set() for _ in faces]
    for fl in u2f.values():
        for a in fl:
            for b in fl:
                if a != b:
                    adj[a].add(b)
    seen = set()
    comps = []
    for fi in range(len(faces)):
        if fi in seen:
            continue
        st = [fi]
        comp = []
        while st:
            c = st.pop()
            if c in seen:
                continue
            seen.add(c)
            comp.append(c)
            st.extend(adj[c] - seen)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    shell_face_indices = [fi for comp in comps[1:] for fi in comp]

    # Compact vertex list for underside shell
    used_vs = sorted({vi for fi in shell_face_indices for vi in faces[fi]})
    vmap = {old: new for new, old in enumerate(used_vs)}
    shell_pts = pts_u[used_vs].copy()
    shell_faces = [[vmap[vi] for vi in faces[fi]] for fi in shell_face_indices]

    # Adapt Vanilla underside shell to Fitt Slim while preserving exact pivotal mount socket!
    #   - Central pivotal cradle (|X| <= 0.023, Z in [-0.036, +0.036]): exact 1:1 X width & Y_min = -0.0365 m!
    #   - Outer ribs: smoothly slimmed in X and Z, tucked safely inside the slim cover envelope!
    for i in range(len(shell_pts)):
        x, y, z = shell_pts[i]
        # Scale Z slightly around pivotal center Z=0 to fit 225 mm length (Vanilla was [-0.110, +0.130])
        if z > 0.0:
            z_new = z * (0.114 / 0.1303)
        else:
            z_new = z * (0.097 / 0.1100)

        # Preserve central pivotal post cradle width 1:1 inside |x| <= 0.0225, slim outer ribs
        ax = abs(x)
        if ax <= 0.0225:
            x_new = x
        else:
            x_new = math.copysign(0.0225 + (ax - 0.0225) * 0.72, x)

        # Check slim cover envelope at z_new
        hw, y_top, y_rim, _, _ = eval_profile(z_new)
        max_x = max(0.004, hw - 0.0060)
        if abs(x_new) > max_x and abs(z_new) > 0.036:
            x_new = math.copysign(max_x, x_new)
        elif abs(x_new) > max_x and abs(x_new) > 0.023:
            x_new = math.copysign(max(0.023, max_x), x_new)

        # Keep cradle socket floor at -0.0365 m inside central cradle, lift outer skirt ribs cleanly above y_rim
        cradle_w = math.exp(-((max(0.0, abs(x_new) - 0.021) / 0.010) ** 2 + (max(0.0, abs(z_new) - 0.033) / 0.016) ** 2))
        # Clamp upper height safely below outer cover top (zero poke-through!)
        frac_x = min(0.95, abs(x_new) / max(0.005, hw))
        _, y_cov = cover_cross_section_pt(z_new, frac_x * 0.85)
        y_ceil = y_cov - 0.0032

        # Outer ribs sit tucked cleanly inside lower rim; central cradle drops to exact -0.0365 m
        y_floor = -0.0365 * cradle_w + (y_rim + 0.0008) * (1.0 - cradle_w)
        y_new = max(y_floor, min(y_ceil, y))
        shell_pts[i] = (x_new, y_new, z_new)

    print(
        f"[FittSlim] Adapted SDK underside cradle: verts={len(shell_pts)} faces={len(shell_faces)} "
        f"X[{shell_pts[:,0].min():.4f},{shell_pts[:,0].max():.4f}] "
        f"Y[{shell_pts[:,1].min():.4f},{shell_pts[:,1].max():.4f}] "
        f"Z[{shell_pts[:,2].min():.4f},{shell_pts[:,2].max():.4f}]"
    )
    return shell_pts, shell_faces


# ---------------------------------------------------------------------------
# 3. Build Sculpted AAA Fitt Slim Pivotal Mesh in Blender 5.3
# ---------------------------------------------------------------------------
def build_fitt_slim_mesh() -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVSet0")

    # Smooth cosine-bunched Z stations for dense curvature at rear tail & nose tip
    N_Z = 56
    N_S_HALF = 20  # 40 segments across width -> 41 verts per ring!
    t_lin = np.linspace(0.0, 1.0, N_Z)
    # Mild clustering near ends (0 and 1) for ultra-smooth rounded rear & nose tips
    t_smooth = 0.5 - 0.5 * np.cos(t_lin * math.pi)
    t_z = 0.65 * t_lin + 0.35 * t_smooth
    zs = Z_REAR + t_z * Z_LEN

    s_vals = np.linspace(-1.0, 1.0, 2 * N_S_HALF + 1)

    # Precompute cross-section points & physical arc ratios for zero-stretch UVs
    ring_xy: List[List[Tuple[float, float]]] = []
    ring_s_arc: List[List[float]] = []
    ring_half_arc_ratio: List[float] = []

    for zi, z in enumerate(zs):
        z_f = float(z)
        if zi == 0 or zi == N_Z - 1:
            hw, y_top, y_rim, _, _ = eval_profile(z_f)
            y_mid = 0.5 * (y_top + y_rim + 0.0030)
            ring_xy.append([(0.0, y_mid) for _ in s_vals])
            ring_s_arc.append([0.0 for _ in s_vals])
            ring_half_arc_ratio.append(0.0)
            continue

        pts = [cover_cross_section_pt(z_f, float(s)) for s in s_vals]
        # Compute physical signed arc length from center index N_S_HALF
        arcs = [0.0] * len(s_vals)
        for k in range(N_S_HALF + 1, len(s_vals)):
            arcs[k] = arcs[k - 1] + math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1])
        for k in range(N_S_HALF - 1, -1, -1):
            arcs[k] = arcs[k + 1] - math.hypot(pts[k][0] - pts[k + 1][0], pts[k][1] - pts[k + 1][1])
        half_arc = max(1e-6, arcs[-1])
        s_arc = [a / half_arc for a in arcs]
        ring_xy.append(pts)
        ring_s_arc.append(s_arc)
        ring_half_arc_ratio.append(half_arc / MAX_HALF_ARC)

    # --- PART A: Seamless Kevlar Outer Cover ---
    # Depress cover subtly (-0.8 mm) strictly beneath the 3D woven gold patch pocket so zero Z-fighting!
    rear_pole_v = bm.verts.new(u2b(0.0, ring_xy[0][N_S_HALF][1], float(zs[0])))
    nose_pole_v = bm.verts.new(u2b(0.0, ring_xy[-1][N_S_HALF][1], float(zs[-1])))

    cover_rings: List[List[bmesh.types.BMVert]] = []
    cover_uvs: List[List[Tuple[float, float]]] = []
    for zi in range(1, N_Z - 1):
        z_f = float(zs[zi])
        row_v = []
        row_uv = []
        for si in range(len(s_vals)):
            x, y = ring_xy[zi][si]
            # Subtle flush pocket recess strictly inside patch footprint (zero raised pedestal lip!)
            dx_p = abs(x) / (PATCH_HALF_W * 0.94)
            dz_p = abs(z_f - PATCH_Z_CENTER) / (PATCH_HALF_L * 0.94)
            d_box = max(dx_p, dz_p)
            if d_box < 0.98:
                recess = 0.0014 * np.clip((0.98 - d_box) / 0.22, 0.0, 1.0)
                y -= float(recess)
            row_v.append(bm.verts.new(u2b(x, y, z_f)))
            row_uv.append(cover_uv_from_zs(z_f, ring_s_arc[zi][si], ring_half_arc_ratio[zi]))
        cover_rings.append(row_v)
        cover_uvs.append(row_uv)

    def add_uv_face(verts, uvs):
        try:
            f = bm.faces.new(verts)
            f.smooth = True
            for lp, uv in zip(f.loops, uvs):
                lp[uv_layer].uv = uv
            return f
        except Exception:
            return None

    # Main cover quad strips
    for ri in range(len(cover_rings) - 1):
        r0, r1 = cover_rings[ri], cover_rings[ri + 1]
        u0, u1 = cover_uvs[ri], cover_uvs[ri + 1]
        for si in range(len(s_vals) - 1):
            add_uv_face(
                [r0[si], r0[si + 1], r1[si + 1], r1[si]],
                [u0[si], u0[si + 1], u1[si + 1], u1[si]],
            )

    # Rear & nose smooth fan caps
    rear_uv = cover_uv_from_zs(float(zs[0]), 0.0, 0.0)
    nose_uv = cover_uv_from_zs(float(zs[-1]), 0.0, 0.0)
    for si in range(len(s_vals) - 1):
        add_uv_face(
            [rear_pole_v, cover_rings[0][si + 1], cover_rings[0][si]],
            [rear_uv, cover_uvs[0][si + 1], cover_uvs[0][si]],
        )
        add_uv_face(
            [nose_pole_v, cover_rings[-1][si], cover_rings[-1][si + 1]],
            [nose_uv, cover_uvs[-1][si], cover_uvs[-1][si + 1]],
        )

    # --- PART B: True 3D Beveled Molded Matte-Black Plastic Lower Bumper Rim (cf. user_ref01) ---
    # Collect closed 360-deg perimeter loop along the cover's lower tuck seam
    perim_pts_u: List[Tuple[float, float, float]] = []
    # Right side: rear -> nose (si = -1)
    perim_pts_u.append((0.0, ring_xy[0][N_S_HALF][1], float(zs[0])))
    for zi in range(1, N_Z - 1):
        x, y = ring_xy[zi][-1]
        perim_pts_u.append((x, y, float(zs[zi])))
    perim_pts_u.append((0.0, ring_xy[-1][N_S_HALF][1], float(zs[-1])))
    # Left side: nose -> rear (si = 0)
    for zi in range(N_Z - 2, 0, -1):
        x, y = ring_xy[zi][0]
        perim_pts_u.append((x, y, float(zs[zi])))

    # Create 6-profile-ring beveled bumper lip + underside closure skirt!
    # Profile offsets: (outward_radial_m, vertical_delta_m, plastic_v_frac)
    #   0: tuck seam inner groove (matches cover edge)
    #   1: crisp upper bevel lip (protrudes +0.9 mm outward, visible in user_ref01!)
    #   2: upper vertical bumper face
    #   3: lower vertical bumper face (3.4 mm tall band)
    #   4: lower smooth radius chamfer turning under
    #   5: underside nylon shell inner lip (tucking 11 mm inward to meet SDK ribs cleanly!)
    rim_profile = [
        (-0.0005, +0.0004, 0.95),
        (+0.0009, -0.0003, 0.80),
        (+0.0011, -0.0016, 0.62),
        (+0.0008, -0.0033, 0.44),
        (-0.0008, -0.0040, 0.26),
        (-0.0110, -0.0022, 0.06),
    ]
    n_p = len(perim_pts_u)
    # Compute smooth outward 2D normals in (X, Z) along perimeter loop
    perim_norms: List[Tuple[float, float]] = []
    for k in range(n_p):
        p_prev = perim_pts_u[(k - 1) % n_p]
        p_next = perim_pts_u[(k + 1) % n_p]
        tx = p_next[0] - p_prev[0]
        tz = p_next[2] - p_prev[2]
        # Perimeter runs right-side (+X, +Z) then left-side (-X, -Z) -> outward normal is (+tz, -tx)
        nx, nz = tz, -tx
        ln = math.hypot(nx, nz) + 1e-9
        nx, nz = nx / ln, nz / ln
        # Verify outward from seat center (0, 0)
        if nx * perim_pts_u[k][0] + nz * perim_pts_u[k][2] < 0.0:
            nx, nz = -nx, -nz
        perim_norms.append((nx, nz))

    rim_rings: List[List[bmesh.types.BMVert]] = []
    rim_uvs: List[List[Tuple[float, float]]] = []
    for dr, dy, v_frac in rim_profile:
        r_v = []
        r_uv = []
        for k, (px, py, pz) in enumerate(perim_pts_u):
            nx, nz = perim_norms[k]
            hw, _, _, _, _ = eval_profile(pz)
            scale_in = min(1.0, max(0.35, hw / 0.025))
            eff_dr = dr * scale_in if dr < -0.002 else dr
            eff_dy = dy * min(1.0, max(0.55, hw / 0.020))
            qx = px + nx * eff_dr
            qz = pz + nz * eff_dr
            # Never cross centerline when tucking inward on narrow nose/tail
            if dr < -0.002:
                if px > 0.0:
                    qx = max(0.003, qx)
                elif px < 0.0:
                    qx = min(-0.003, qx)
            qy = py + eff_dy
            r_v.append(bm.verts.new(u2b(qx, qy, qz)))
            u_pl = UV_PLASTIC_U0 + (UV_PLASTIC_U1 - UV_PLASTIC_U0) * (k / n_p)
            v_pl = UV_PLASTIC_V0 + (UV_PLASTIC_V1 - UV_PLASTIC_V0) * v_frac
            r_uv.append((u_pl, v_pl))
        rim_rings.append(r_v)
        rim_uvs.append(r_uv)

    for ri in range(len(rim_rings) - 1):
        r0, r1 = rim_rings[ri], rim_rings[ri + 1]
        u0, u1 = rim_uvs[ri], rim_uvs[ri + 1]
        for k in range(n_p):
            kn = (k + 1) % n_p
            add_uv_face(
                [r0[k], r1[k], r1[kn], r0[kn]],
                [u0[k], u1[k], u1[kn], u0[kn]],
            )

    # Close underside nylon base plate cleanly inside the inner rim ring (so zero hollow underside gap!)
    base_center_v = bm.verts.new(u2b(0.0, -0.0175, 0.0))
    base_center_uv = (0.5 * (UV_PLASTIC_U0 + UV_PLASTIC_U1), UV_PLASTIC_V0 + 0.02)
    inner_ring = rim_rings[-1]
    inner_uv = rim_uvs[-1]
    for k in range(n_p):
        kn = (k + 1) % n_p
        add_uv_face(
            [inner_ring[k], base_center_v, inner_ring[kn]],
            [inner_uv[k], base_center_uv, inner_uv[kn]],
        )

    # --- PART C: True 3D Recessed Center Woven Gold Emblem Patch + Pivotal Bolt Access Slit ---
    # High-res conformed quad grid with crisp rounded corners, beveled stitched rim, and recessed 3D slit!
    def surface_top_y(x_u: float, z_u: float) -> float:
        hw, y_top, _, crown_drop, sh_pow = eval_profile(z_u)
        u_s = min(1.0, abs(x_u) / max(1e-5, 0.945 * hw))
        u_ang = math.asin(min(0.999, u_s)) / (math.pi * 0.5)
        return y_top - crown_drop * (u_ang ** sh_pow)

    NX_P = 24  # even so center column lies cleanly on X=0 pivotal slit!
    NZ_P = 28
    px_lin = np.linspace(-1.0, 1.0, NX_P + 1)
    pz_lin = np.linspace(-1.0, 1.0, NZ_P + 1)
    # Cluster points cleanly around the central pivotal slit (|px| ~ SLIT_HALF_W / PATCH_HALF_W ~ 0.077)
    px_vals = np.sign(px_lin) * (np.abs(px_lin) ** 1.25)

    patch_grid_v: List[List[bmesh.types.BMVert]] = []
    patch_grid_uv: List[List[Tuple[float, float]]] = []
    for iz, pz_n in enumerate(pz_lin):
        z_u = PATCH_Z_CENTER + float(pz_n) * PATCH_HALF_L
        row_v = []
        row_uv = []
        for ix, px_n in enumerate(px_vals):
            x_u = float(px_n) * PATCH_HALF_W
            y_surf = surface_top_y(x_u, z_u)

            # Rounded rectangular outer stitch edge bevel
            rad_corner = 0.14
            qx = max(0.0, abs(float(px_n)) - (1.0 - rad_corner))
            qz = max(0.0, abs(float(pz_n)) - (1.0 - rad_corner))
            d_edge = math.hypot(qx, qz) - rad_corner  # <= 0 inside, 0 on border
            # Flush sewn-in woven patch thickness (+0.18 mm, tapering smoothly into stitched groove at edge!)
            edge_dist = max(abs(float(px_n)), abs(float(pz_n)))
            if edge_dist > 0.90:
                t_e = (edge_dist - 0.90) / 0.10
                y_off = 0.00018 * (1.0 - t_e) - 0.00032 * t_e
            else:
                y_off = 0.00018

            # True 3D recessed pivotal bolt access slit along X=0 (centered vertically in square emblem!)
            slit_zc = PATCH_Z_CENTER + 0.0032
            dx_s = abs(x_u) / SLIT_HALF_W
            dz_s = abs(z_u - slit_zc) / SLIT_HALF_L
            if dx_s < 1.35 and dz_s < 1.08:
                wx = max(0.0, 1.0 - (dx_s / 1.35) ** 2.2)
                wz = max(0.0, 1.0 - (dz_s / 1.08) ** 4.0)
                y_off -= 0.0024 * wx * wz

            row_v.append(bm.verts.new(u2b(x_u, y_surf + y_off, z_u)))
            # Map patch UV cleanly:
            #   px_n in [-1,+1] (-X left -> +X right) => U in [UV_PATCH_U0, UV_PATCH_U1]
            #   pz_n in [-1,+1] (-Z rear -> +Z nose)  => V in [UV_PATCH_V0, UV_PATCH_V1]
            u_p = UV_PATCH_U0 + (UV_PATCH_U1 - UV_PATCH_U0) * (0.5 + 0.5 * float(px_n))
            v_p = UV_PATCH_V0 + (UV_PATCH_V1 - UV_PATCH_V0) * (0.5 + 0.5 * float(pz_n))
            row_uv.append((u_p, v_p))
        patch_grid_v.append(row_v)
        patch_grid_uv.append(row_uv)

    for iz in range(NZ_P):
        for ix in range(NX_P):
            add_uv_face(
                [
                    patch_grid_v[iz][ix],
                    patch_grid_v[iz][ix + 1],
                    patch_grid_v[iz + 1][ix + 1],
                    patch_grid_v[iz + 1][ix],
                ],
                [
                    patch_grid_uv[iz][ix],
                    patch_grid_uv[iz][ix + 1],
                    patch_grid_uv[iz + 1][ix + 1],
                    patch_grid_uv[iz + 1][ix],
                ],
            )

    # --- PART D: Adapted Official MashBox SDK Underside Pivotal Mounting Cradle & Structural Ribs ---
    shell_pts, shell_faces = parse_vanilla_underside_cradle(VANILLA_SEAT_FBX)
    sh_bvs = [bm.verts.new(u2b(float(p[0]), float(p[1]), float(p[2]))) for p in shell_pts]
    for fv in shell_faces:
        # Map underside cradle cleanly into plastic UV strip
        uvs_sh = []
        for vi in fv:
            p = shell_pts[vi]
            u_s = UV_PLASTIC_U0 + (UV_PLASTIC_U1 - UV_PLASTIC_U0) * np.clip((p[2] - Z_REAR) / Z_LEN, 0.05, 0.95)
            v_s = UV_PLASTIC_V0 + (UV_PLASTIC_V1 - UV_PLASTIC_V0) * np.clip(0.5 + p[0] / 0.14, 0.10, 0.90)
            uvs_sh.append((float(u_s), float(v_s)))
        add_uv_face([sh_bvs[vi] for vi in fv], uvs_sh)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Verify outer cover & patch normals point outward (+Z_b in Blender = +Y_u up!)
    # Check average normal Z_b of top vertices (z_b > 0.002)
    top_nz = [f.normal.z for f in bm.faces if f.calc_center_median().z > 0.0025]
    if top_nz and float(np.mean(top_nz)) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("BMX_Seat_Fitt_Slim_Black")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("BMX_Seat_Fitt_Slim_Black", mesh)
    bpy.context.collection.objects.link(obj)

    # Print exact Unity-space bounds check
    coords_b = np.array([v.co[:] for v in mesh.vertices], dtype=np.float64)
    # Remember u2b(x_u, y_u, z_u) = (x_u, z_u, y_u) -> Unity X = X_b, Y = Z_b, Z = Y_b
    ux, uy, uz = coords_b[:, 0], coords_b[:, 2], coords_b[:, 1]
    print(
        f"[FittSlim] Built mesh: verts={len(mesh.vertices)} tris={sum(len(p.vertices)-2 for p in mesh.polygons)} | "
        f"Unity X[{ux.min():.4f},{ux.max():.4f}] (W={(ux.max()-ux.min())*1000:.1f}mm) "
        f"Y[{uy.min():.4f},{uy.max():.4f}] (H={(uy.max()-uy.min())*1000:.1f}mm) "
        f"Z[{uz.min():.4f},{uz.max():.4f}] (L={(uz.max()-uz.min())*1000:.1f}mm)"
    )
    return obj


# ---------------------------------------------------------------------------
# 4. High-Resolution 2048->512 PBR Texture Synthesis (Photo-Matched to ref01 + ref02)
# ---------------------------------------------------------------------------
def height_to_normal_rgb(h: np.ndarray, strength: float = 6.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    # Unity DirectX/OpenGL tangent normal convention (matching proven OdysseyAitkenSeatPackBuilder)
    nx, ny, nz = -gx, gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def render_fittbikes_script_stamp(w: int = 960, h: int = 340) -> Tuple[np.ndarray, np.ndarray]:
    """Render clean connected cursive 'Fittbikes' script matching user_ref01 with satin-stitch embroidery texture.

    Returns (mask_fill [0..1], satin_ridge_height [0..1]) in clean L->R upright orientation.
    """
    canvas = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(canvas)

    # Clean connected calligraphic cursive script (Segoe Script Bold / Regular)
    script_font = load_font(
        [
            r"C:\Windows\Fonts\segoescb.ttf",
            r"C:\Windows\Fonts\segoesc.ttf",
            r"C:\Windows\Fonts\SCRIPTBL.TTF",
            r"C:\Windows\Fonts\brushsci.ttf",
        ],
        size=int(h * 0.56),
    )

    text = "Fittbikes"
    bb = dr.textbbox((0, 0), text, font=script_font)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    tx = (w - tw) * 0.50 - bb[0]
    ty = (h - th) * 0.48 - bb[1]

    # Pure clean connected satin-stitch calligraphy stroke (no stray disconnected arcs!)
    dr.text((tx, ty), text, fill=255, font=script_font, stroke_width=2, stroke_fill=255)

    # Slight italic forward slant (~7 deg) matching ref01 dynamic script flow
    canvas = canvas.transform(
        (w, h),
        Image.Transform.AFFINE,
        (1.0, 0.10, -h * 0.048, 0.0, 1.0, 0.0),
        resample=Image.Resampling.BICUBIC,
    )

    raw = np.asarray(canvas, dtype=np.float32) / 255.0
    # Smooth rounded satin-stitch embroidery cross-section (dome profile + subtle needle trough)
    blur_tight = np.asarray(canvas.filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0
    blur_wide = np.asarray(canvas.filter(ImageFilter.GaussianBlur(3.6)), dtype=np.float32) / 255.0
    trough = np.clip((blur_wide - blur_tight) * 1.7, 0.0, 1.0) * (1.0 - np.clip(raw * 2.0, 0.0, 1.0))

    # Fine satin-stitch perpendicular thread micro-ribbing along the strokes
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    stitch_rib = 0.5 + 0.5 * np.sin((xx * 0.72 + yy * 0.58) * math.pi)
    dome = np.clip(blur_tight * 0.65 + np.sqrt(np.clip(blur_tight, 0.0, 1.0)) * 0.35, 0.0, 1.0)
    emb_height = dome * (0.86 + 0.14 * stitch_rib) - 0.24 * trough
    return np.clip(blur_tight, 0.0, 1.0), emb_height


def render_gold_patch_artwork(pw: int, ph: int) -> Dict[str, np.ndarray]:
    """Render photo-matched antique-gold woven emblem patch (cf. user_ref01 top-left!).

    Orientation: top of image (row 0) = nose (+Z), bottom (row ph-1) = rear (-Z),
    left (col 0) = -X, right (col pw-1) = +X.
    """
    gold_im = Image.new("L", (pw, ph), 0)
    dg = ImageDraw.Draw(gold_im)

    # Outer square geometric key-shield emblem (top 68% of patch, matching ref01 proportions!)
    mx = int(pw * 0.11)
    top_y = int(ph * 0.08)
    sq_w = pw - 2 * mx
    sq_h = int(ph * 0.58)
    bot_y = top_y + sq_h
    cx = pw // 2
    cy = top_y + sq_h // 2

    bw = max(5, int(pw * 0.036))  # crisp gold border bar thickness

    # 1. Outer geometric key frame (matching Fit key-shield notched square silhouette in ref01!)
    # Top bar
    dg.rectangle([mx, top_y, pw - mx, top_y + bw], fill=245)
    # Left & right vertical outer walls
    dg.rectangle([mx, top_y, mx + bw, bot_y], fill=245)
    dg.rectangle([pw - mx - bw, top_y, pw - mx, bot_y], fill=245)
    # Bottom outer bars with iconic center keyway notch stepping inward!
    notch_gap = int(sq_w * 0.10)
    dg.rectangle([mx, bot_y - bw, cx - notch_gap, bot_y], fill=245)
    dg.rectangle([cx + notch_gap, bot_y - bw, pw - mx, bot_y], fill=245)
    # Inner vertical returns flanking bottom keyway notch
    ret_h = int(sq_h * 0.24)
    dg.rectangle([cx - notch_gap - bw, bot_y - ret_h, cx - notch_gap, bot_y], fill=240)
    dg.rectangle([cx + notch_gap, bot_y - ret_h, cx + notch_gap + bw, bot_y], fill=240)

    # 2. Inner symmetric geometric key maze / FITT stepped shoulders (cf. ref_zoom_study top-left!)
    in_pad = int(sq_w * 0.13)
    ix0, ix1 = mx + in_pad, pw - mx - in_pad
    iy0, iy1 = top_y + int(sq_h * 0.13), bot_y - int(sq_h * 0.14)
    ibw = max(4, int(pw * 0.030))

    # Left & right inward-hooking F-key brackets
    dg.rectangle([ix0, iy0, cx - int(sq_w * 0.09), iy0 + ibw], fill=235)
    dg.rectangle([cx + int(sq_w * 0.09), iy0, ix1, iy0 + ibw], fill=235)
    dg.rectangle([ix0, iy0, ix0 + ibw, iy1], fill=235)
    dg.rectangle([ix1 - ibw, iy0, ix1, iy1], fill=235)
    # Mid horizontal key teeth stepping inward toward the central crest
    mid_y = cy + int(sq_h * 0.02)
    dg.rectangle([ix0, mid_y - ibw // 2, cx - int(sq_w * 0.11), mid_y + ibw // 2], fill=230)
    dg.rectangle([cx + int(sq_w * 0.11), mid_y - ibw // 2, ix1, mid_y + ibw // 2], fill=230)
    # Bottom inner brackets
    dg.rectangle([ix0, iy1 - ibw, cx - notch_gap - bw - int(sq_w * 0.04), iy1], fill=230)
    dg.rectangle([cx + notch_gap + bw + int(sq_w * 0.04), iy1 - ibw, ix1, iy1], fill=230)

    # 3. Bold central crossed geometric FITT crest (spanning symmetrically across the pivotal slit!)
    cr_w = int(sq_w * 0.24)
    cr_h = int(sq_h * 0.26)
    cr_cy = cy - int(sq_h * 0.02)
    sw_x = max(5, int(pw * 0.034))
    # Crossed antique-gold X bars + diamond core
    dg.line([(cx - cr_w, cr_cy - cr_h), (cx + cr_w, cr_cy + cr_h)], fill=255, width=sw_x)
    dg.line([(cx + cr_w, cr_cy - cr_h), (cx - cr_w, cr_cy + cr_h)], fill=255, width=sw_x)
    # Horizontal lock bar & tiny top twin accent ticks (visible at top of ref_zoom_study!)
    dg.rectangle([cx - int(cr_w * 0.95), cr_cy - ibw // 2, cx + int(cr_w * 0.95), cr_cy + ibw // 2], fill=250)
    tick_y0 = top_y + bw + int(sq_h * 0.03)
    tick_s = max(3, int(pw * 0.022))
    dg.rectangle([cx - int(sq_w * 0.09), tick_y0, cx - int(sq_w * 0.09) + tick_s, tick_y0 + tick_s], fill=240)
    dg.rectangle([cx + int(sq_w * 0.09) - tick_s, tick_y0, cx + int(sq_w * 0.09), tick_y0 + tick_s], fill=240)

    # 4. Crisp 'EST. 2000' text + antique-gold bottom underline rule (lower 24%, cf. ref_zoom_study!)
    est_font = load_font(
        [
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\georgia.ttf",
        ],
        size=int(ph * 0.098),
    )
    est_txt = "EST. 2000"
    eb = dg.textbbox((0, 0), est_txt, font=est_font)
    etw = eb[2] - eb[0]
    eth = eb[3] - eb[1]
    ex = (pw - etw) * 0.5 - eb[0]
    ey = bot_y + int(ph * 0.048) - eb[1]
    dg.text((ex, ey), est_txt, fill=250, font=est_font, stroke_width=1, stroke_fill=245)

    # Bottom crisp gold underline bar beneath EST. 2000 (matching ref_zoom_study!)
    rule_y = ey + eb[3] + int(ph * 0.036)
    rule_h = max(4, int(ph * 0.018))
    dg.rectangle([mx + int(sq_w * 0.06), rule_y, pw - mx - int(sq_w * 0.06), rule_y + rule_h], fill=240)

    # 5. Subtle stitched dark perimeter groove around the rectangular woven patch
    border_im = Image.new("L", (pw, ph), 0)
    db = ImageDraw.Draw(border_im)
    pm = max(4, int(pw * 0.028))
    db.rounded_rectangle([pm, pm, pw - pm, ph - pm], radius=int(pw * 0.06), outline=255, width=max(3, int(pw * 0.018)))

    # 6. Central longitudinal pivotal bolt access slit (aligned cleanly with 3D slit at Z_center + 0.0032!)
    # In patch image: row 0 = +Z (+PATCH_HALF_L), row ph = -Z (-PATCH_HALF_L)
    slit_im = Image.new("L", (pw, ph), 0)
    ds = ImageDraw.Draw(slit_im)
    slit_z_frac = 0.5 - (0.0032 / (2.0 * PATCH_HALF_L))  # ~0.40 (right through center of upper square emblem!)
    slit_cy = int(slit_z_frac * ph)
    slit_ry = int((SLIT_HALF_L / (2.0 * PATCH_HALF_L)) * ph)
    slit_rx = max(3, int((SLIT_HALF_W / (2.0 * PATCH_HALF_W)) * pw * 0.85))
    ds.rounded_rectangle([cx - slit_rx, slit_cy - slit_ry, cx + slit_rx, slit_cy + slit_ry], radius=slit_rx, fill=255)

    gold_mask = np.asarray(gold_im.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0
    slit_mask = np.asarray(slit_im.filter(ImageFilter.GaussianBlur(1.4)), dtype=np.float32) / 255.0
    border_mask = np.asarray(border_im.filter(ImageFilter.GaussianBlur(1.6)), dtype=np.float32) / 255.0

    # Cut pivotal bolt slit cleanly through center of gold emblem (just like real pivotal rubber slit!)
    gold_mask = gold_mask * (1.0 - np.clip(slit_mask * 1.45, 0.0, 1.0))

    # Fine horizontal/diagonal woven metallic-gold thread micro-texture
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    weave_patch = 0.5 + 0.28 * np.sin(xx * 0.85 * math.pi) * np.cos(yy * 0.55 * math.pi) + 0.22 * np.sin(yy * 1.1 * math.pi)
    gold_thread = 0.82 + 0.34 * (0.5 + 0.5 * np.sin(xx * 0.95 * math.pi + 0.35 * np.sin(yy * 0.4)))

    return {
        "gold_mask": np.clip(gold_mask, 0.0, 1.0),
        "slit_mask": np.clip(slit_mask, 0.0, 1.0),
        "border_mask": np.clip(border_mask, 0.0, 1.0),
        "weave_patch": np.clip(weave_patch, 0.0, 1.0),
        "gold_thread": gold_thread,
    }


def build_pbr_textures(master_size: int = 2048, unity_size: int = 512) -> None:
    """Bake 2048 master PBR textures (Albedo, Normal, HDRP MaskMap) and Lanczos-downsample to 512x512."""
    S = master_size
    rng = np.random.default_rng(4242)

    # Pixel UV grids (PIL row 0 -> V=1, row S-1 -> V=0; col 0 -> U=0, col S-1 -> U=1)
    yy_i, xx_i = np.mgrid[0:S, 0:S].astype(np.float32)
    U = xx_i / (S - 1.0)
    V = 1.0 - yy_i / (S - 1.0)

    # --- 1. Base Material: Fine Isotropic Matte Kevlar / Micro-Canvas Weave (cf. user_ref01) ---
    # Authentic isotropic fine plain/basket Kevlar micro-canvas (NO diagonal corduroy stripes!)
    px_mm = U * 234.0
    py_mm = V * 197.0
    f_w = (2.0 * math.pi) / 1.40  # crisp fine ~1.40 mm Kevlar micro-weave cell
    warp = np.sin(px_mm * f_w)
    weft = np.sin(py_mm * f_w)
    # Isotropic orthogonal plain-weave crossings + subtle cross-thread offset
    kev_weave = np.clip(
        0.50 + 0.25 * warp * weft + 0.15 * np.cos(px_mm * f_w) * np.cos(py_mm * f_w),
        0.0,
        1.0,
    )

    # Organic woven fiber micro-granularity (matches tactile velvety matte Kevlar cloth in user_ref01!)
    grain_raw = rng.normal(0.0, 1.0, (S // 2, S // 2)).astype(np.float32)
    grain_im = Image.fromarray(np.clip((grain_raw * 0.24 + 0.5) * 255, 0, 255).astype(np.uint8), mode="L")
    grain_fine = np.asarray(grain_im.resize((S, S), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32) / 255.0 - 0.5
    grain_micro = rng.normal(0.0, 0.16, (S, S)).astype(np.float32)
    grain_macro = np.asarray(grain_im.resize((S // 4, S // 4), Image.Resampling.BILINEAR).resize((S, S), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0 - 0.5

    # Deep jet-black matte Kevlar (#131416 -> RGB ~17.5, 18.2, 20.0) so it stays rich deep black under HDRP!
    kev_mod = 0.86 + 0.24 * kev_weave + 0.18 * grain_fine + 0.08 * grain_micro + 0.05 * grain_macro
    alb = np.zeros((S, S, 3), dtype=np.float32)
    alb[..., 0] = 17.5 * kev_mod
    alb[..., 1] = 18.2 * kev_mod
    alb[..., 2] = 20.0 * kev_mod

    height = np.clip(0.50 + 0.095 * (kev_weave - 0.5) + 0.065 * grain_fine + 0.025 * grain_micro, 0.0, 1.0)
    metallic = np.zeros((S, S), dtype=np.float32)
    ao = np.clip(0.84 + 0.14 * kev_weave - 0.05 * np.abs(grain_fine), 0.25, 1.0)
    smoothness = np.clip(0.13 + 0.020 * kev_weave + 0.015 * grain_fine, 0.08, 0.19)

    # --- 2. Subtle Upholstery Tuck Edge Darkening along Cover Perimeter ---
    # Compute cover half-arc ratio at each pixel's Z to shade the lower tuck seam cleanly
    z_grid = Z_REAR + np.clip((U - UV_COVER_U0) / (UV_COVER_U1 - UV_COVER_U0), 0.0, 1.0) * Z_LEN
    # Fast 1D lookup table of half_arc_ratio(z)
    z_lut = np.linspace(Z_REAR, Z_NOSE, 256)
    ratio_lut = np.zeros(256, dtype=np.float32)
    for idx, zv in enumerate(z_lut):
        pts = [cover_cross_section_pt(float(zv), float(s)) for s in np.linspace(0.0, 1.0, 21)]
        arc = sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]) for k in range(len(pts) - 1))
        ratio_lut[idx] = arc / MAX_HALF_ARC
    ratio_map = np.interp(z_grid, z_lut, ratio_lut).astype(np.float32)
    s_arc_map = (V - UV_COVER_VC) / np.maximum(UV_COVER_VH * ratio_map, 0.03)
    edge_tuck = np.clip((np.abs(s_arc_map) - 0.88) / 0.12, 0.0, 1.0)
    ao *= (1.0 - 0.18 * edge_tuck)

    # --- 3. Tone-on-Tone Black-on-Black Embroidered Script ('Fittbikes') on BOTH Left & Right Flanks! ---
    # Photo-matched to user_ref01 + user_ref02: curved rear-to-mid lower flank above the plastic bumper rim!
    # Reading UPRIGHT L->R cleanly on BOTH sides:
    #   - Right flank (+X, s_arc > 0): Z from -0.078 (F, left) -> -0.008 (s, right), UP = decreasing s_arc!
    #   - Left flank  (-X, s_arc < 0): Z from -0.008 (F, left) -> -0.078 (s, right), UP = increasing s_arc!
    scr_mask_raw, scr_h_raw = render_fittbikes_script_stamp(960, 340)
    sh, sw = scr_mask_raw.shape

    def sample_script_on_flank(is_right: bool) -> Tuple[np.ndarray, np.ndarray]:
        z0, z1 = -0.075, -0.010  # refined 65 mm sweeping span along rear-mid cheek (cf. ref01!)
        s_along = (z_grid - z0) / (z1 - z0)
        if not is_right:
            s_along = 1.0 - s_along  # Left side: nose(+Z) is LEFT, rear(-Z) is RIGHT!
        abs_s = s_arc_map if is_right else -s_arc_map
        curve_shift = 0.035 * np.sin(np.clip(s_along, 0.0, 1.0) * math.pi)
        s_lo = 0.54 - curve_shift  # top of letters (closer to top deck)
        s_hi = 0.88 - curve_shift  # bottom of letters (hugging ~9 mm above lower plastic rim)
        s_up = (s_hi - abs_s) / (s_hi - s_lo)

        valid_side = (s_arc_map > 0.15) if is_right else (s_arc_map < -0.15)
        inside = valid_side & (s_along >= 0.0) & (s_along <= 1.0) & (s_up >= 0.0) & (s_up <= 1.0) & (V > 0.17)

        fx = np.clip(s_along * (sw - 1), 0.0, sw - 1.001)
        fy = np.clip((1.0 - s_up) * (sh - 1), 0.0, sh - 1.001)
        x0 = fx.astype(np.int32)
        y0 = fy.astype(np.int32)
        x1 = np.minimum(x0 + 1, sw - 1)
        y1 = np.minimum(y0 + 1, sh - 1)
        tx = (fx - x0).astype(np.float32)
        ty = (fy - y0).astype(np.float32)

        def bilin(arr):
            v00 = arr[y0, x0]
            v10 = arr[y0, x1]
            v01 = arr[y1, x0]
            v11 = arr[y1, x1]
            out = (v00 * (1 - tx) + v10 * tx) * (1 - ty) + (v01 * (1 - tx) + v11 * tx) * ty
            return np.where(inside, out, 0.0).astype(np.float32)

        return bilin(scr_mask_raw), bilin(scr_h_raw)

    m_r, h_r = sample_script_on_flank(is_right=True)
    m_l, h_l = sample_script_on_flank(is_right=False)
    scr_m = np.clip(m_r + m_l, 0.0, 1.0)
    scr_h = h_r + h_l

    # Apply stealth tone-on-tone black-on-black embroidered thread PBR response (cf. user_ref01):
    #   - Very dark rich charcoal-black thread albedo (#15171A vs #121315 matte Kevlar -> NEVER grey/white!)
    #   - Strong raised satin-stitch normal ridge (+0.38 height delta -> realistic grazing catch!)
    #   - Glossier polyester embroidery thread smoothness (~0.45 vs ~0.13 dead-matte Kevlar!)
    thread_rgb = np.array([21.5, 22.8, 25.5], dtype=np.float32)
    for ch in range(3):
        alb[..., ch] = alb[..., ch] * (1.0 - scr_m * 0.88) + thread_rgb[ch] * (scr_m * 0.88)
        alb[..., ch] *= (1.0 - np.clip(-scr_h, 0.0, 1.0) * 0.35)
    height = np.clip(height + scr_h * 0.38, 0.0, 1.0)
    smoothness = smoothness * (1.0 - scr_m) + 0.45 * scr_m
    ao = np.clip(ao - np.clip(-scr_h, 0.0, 1.0) * 0.32 + scr_m * 0.04, 0.20, 1.0)

    # --- 4. Dedicated High-Resolution Antique-Gold Woven Patch Island (UV_PATCH) ---
    # Paint with generous 14px margin bleed around [UV_PATCH_U0..U1] x [UV_PATCH_V0..V1]
    pad_px = int(S * 0.012)
    pu0 = int(round(UV_PATCH_U0 * (S - 1)))
    pu1 = int(round(UV_PATCH_U1 * (S - 1)))
    pv0 = int(round((1.0 - UV_PATCH_V1) * (S - 1)))  # top row (nose +Z)
    pv1 = int(round((1.0 - UV_PATCH_V0) * (S - 1)))  # bottom row (rear -Z)
    pw, ph = pu1 - pu0 + 1, pv1 - pv0 + 1

    # Fill padded patch region with jet-black woven patch cloth first (prevents mipmap bleed!)
    p_bg_y0, p_bg_y1 = max(0, pv0 - pad_px), min(S, pv1 + pad_px)
    p_bg_x0, p_bg_x1 = max(0, pu0 - pad_px), min(S, pu1 + pad_px)
    alb[p_bg_y0:p_bg_y1, p_bg_x0:p_bg_x1, 0] = 16.0
    alb[p_bg_y0:p_bg_y1, p_bg_x0:p_bg_x1, 1] = 17.0
    alb[p_bg_y0:p_bg_y1, p_bg_x0:p_bg_x1, 2] = 19.0
    height[p_bg_y0:p_bg_y1, p_bg_x0:p_bg_x1] = 0.46
    smoothness[p_bg_y0:p_bg_y1, p_bg_x0:p_bg_x1] = 0.18
    metallic[p_bg_y0:p_bg_y1, p_bg_x0:p_bg_x1] = 0.0
    ao[p_bg_y0:p_bg_y1, p_bg_x0:p_bg_x1] = 0.85

    pa = render_gold_patch_artwork(pw, ph)
    gm = pa["gold_mask"]
    sm = pa["slit_mask"]
    bm_p = pa["border_mask"]
    wp = pa["weave_patch"]
    gt = pa["gold_thread"]

    # Antique-gold metallic thread color (rich warm antique gold #BA903A) modulated by woven thread sheen!
    # Jet-black patch backing (#0E0F11 -> RGB 14, 15, 17), deep dark rubber slit (#060709)
    p_alb = np.zeros((ph, pw, 3), dtype=np.float32)
    bg_rgb = (13.5, 14.5, 16.5)
    gold_rgb = (192.0, 146.0, 56.0)
    slit_rgb = (6.5, 7.0, 8.5)
    for ch in range(3):
        c_bg = bg_rgb[ch] * (0.86 + 0.24 * wp) * (1.0 - 0.35 * bm_p)
        c_g = gold_rgb[ch] * gt
        c_mix = c_bg * (1.0 - gm) + c_g * gm
        p_alb[..., ch] = c_mix * (1.0 - sm) + slit_rgb[ch] * sm

    p_h = np.clip(0.46 + 0.06 * (wp - 0.5) + 0.28 * gm * gt - 0.18 * bm_p - 0.42 * sm, 0.02, 1.0)
    p_met = np.clip(0.42 * gm * (1.0 - sm), 0.0, 0.45)
    p_sm = np.clip(0.18 * (1.0 - gm) + 0.48 * gm - 0.08 * sm, 0.08, 0.52)
    p_ao = np.clip(0.86 + 0.10 * gm - 0.26 * bm_p - 0.62 * sm, 0.15, 1.0)

    alb[pv0:pv1 + 1, pu0:pu1 + 1] = p_alb
    height[pv0:pv1 + 1, pu0:pu1 + 1] = p_h
    metallic[pv0:pv1 + 1, pu0:pu1 + 1] = p_met
    smoothness[pv0:pv1 + 1, pu0:pu1 + 1] = p_sm
    ao[pv0:pv1 + 1, pu0:pu1 + 1] = p_ao

    # --- 5. Molded Matte-Black Plastic Lower Bumper Rim & Underside Shell Island (UV_PLASTIC) ---
    pl_y0 = max(0, int(round((1.0 - UV_PLASTIC_V1) * (S - 1))) - pad_px)
    pl_y1 = S
    pl_x0 = 0
    pl_x1 = min(S, int(round(UV_PLASTIC_U1 * (S - 1))) + pad_px)
    pl_grain = grain_fine[pl_y0:pl_y1, pl_x0:pl_x1]
    # Clean satin-matte molded ABS/nylon (#101113, smoothness ~0.32 -> soft rim highlight cf. ref01!)
    alb[pl_y0:pl_y1, pl_x0:pl_x1, 0] = 15.0 + 2.5 * pl_grain
    alb[pl_y0:pl_y1, pl_x0:pl_x1, 1] = 16.0 + 2.5 * pl_grain
    alb[pl_y0:pl_y1, pl_x0:pl_x1, 2] = 18.0 + 2.5 * pl_grain
    height[pl_y0:pl_y1, pl_x0:pl_x1] = 0.50 + 0.025 * pl_grain
    metallic[pl_y0:pl_y1, pl_x0:pl_x1] = 0.0
    smoothness[pl_y0:pl_y1, pl_x0:pl_x1] = 0.32 + 0.02 * pl_grain
    ao[pl_y0:pl_y1, pl_x0:pl_x1] = 0.88

    # Compute crisp Normal Map & HDRP MaskMap (R=Metallic, G=AO, B=0.5 Detail, A=Smoothness)
    # Build Normal directly at 1024 first so micro-weave & script ridges stay punchy when downsampled to 512!
    h_1k = np.asarray(
        Image.fromarray(np.clip(height * 255.0, 0, 255).astype(np.uint8), mode="L").resize((1024, 1024), Image.Resampling.LANCZOS),
        dtype=np.float32,
    ) / 255.0
    nrm_1k = height_to_normal_rgb(h_1k, strength=7.5)

    alb_im_2k = Image.fromarray(np.clip(alb, 0, 255).astype(np.uint8), mode="RGB")
    nrm_im_1k = Image.fromarray(nrm_1k, mode="RGB")
    mask_rgba_2k = np.stack(
        [
            np.clip(metallic, 0, 1),
            np.clip(ao, 0, 1),
            np.full_like(metallic, 0.5),
            np.clip(smoothness, 0, 1),
        ],
        axis=-1,
    )
    mask_im_2k = Image.fromarray(np.clip(mask_rgba_2k * 255.0, 0, 255).astype(np.uint8), mode="RGBA")

    # Save exact Unity SDK-budget textures (512/512/512 => 0.665 MB <= 1.0 MB, ZERO alpha on Alb/Nrm!)
    alb_512 = alb_im_2k.resize((unity_size, unity_size), Image.Resampling.LANCZOS)
    nrm_512 = nrm_im_1k.resize((unity_size, unity_size), Image.Resampling.LANCZOS)
    mask_512 = mask_im_2k.resize((unity_size, unity_size), Image.Resampling.LANCZOS)

    alb_512.save(TEX_DIR / "fitt_slim_alb.png")
    nrm_512.save(TEX_DIR / "fitt_slim_nrm.png")
    mask_512.save(TEX_DIR / "fitt_slim_mask.png")

    # Save 1K diagnostic copies in output/ (not packaged in Unity)
    alb_im_2k.resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "fitt_slim_alb_1k.png")
    nrm_im_1k.save(OUT_DIR / "fitt_slim_nrm_1k.png")
    mask_im_2k.resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "fitt_slim_mask_1k.png")
    print(f"[FittSlim] Saved Unity PBR textures (512x512) -> {TEX_DIR}")


# ---------------------------------------------------------------------------
# 5. Blender Material, Studio Lighting & 4-Panel Gauntlet + Icon + Cover Render
# ---------------------------------------------------------------------------
def make_blender_mat(name: str, alb_path: Path, nrm_path: Path, mask_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.24

    ia = bpy.data.images.load(str(alb_path), check_existing=True)
    ia.colorspace_settings.name = "sRGB"
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = ia
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])

    inrm = bpy.data.images.load(str(nrm_path), check_existing=True)
    inrm.colorspace_settings.name = "Non-Color"
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = inrm
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.25
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    im = bpy.data.images.load(str(mask_path), check_existing=True)
    im.colorspace_settings.name = "Non-Color"
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = im
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], bsdf.inputs["Metallic"])

    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(tm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


def setup_studio(transparent: bool = False):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    world = bpy.data.worlds.new("FittSlimWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.028, 0.031, 0.036, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    # Calibrated dark-studio lighting: keeps matte Kevlar true jet-black (#151618) while gold & script gleam!
    add_area("Key_TopRight", (0.42, -0.24, 0.46), (0.0, -0.01, 0.0), 10.5, 0.55, (1.0, 0.96, 0.90))
    add_area("Grazing_Right", (0.46, -0.10, 0.08), (0.04, -0.04, -0.01), 6.5, 0.30, (0.94, 0.97, 1.0))
    add_area("Grazing_Left", (-0.46, -0.10, 0.08), (-0.04, -0.04, -0.01), 6.2, 0.30, (0.92, 0.96, 1.0))
    add_area("Rim_Nose", (0.02, 0.52, 0.22), (0.0, 0.02, 0.0), 8.5, 0.55, (1.0, 0.98, 0.94))
    add_area("Fill_Top", (-0.15, 0.18, 0.62), (0.0, 0.0, 0.0), 3.2, 0.85, (0.86, 0.90, 1.0))


def render_cam(name, loc, target, lens, w, h, out_path, up_axis="Y"):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.005
    cd.clip_end = 10.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", up_axis).to_euler()
    scene = bpy.context.scene
    scene.camera = co
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


def main():
    print("[FittSlim] === 1. Baking 2048->512 Photo-Matched PBR Textures ===")
    build_pbr_textures(master_size=2048, unity_size=512)

    print("[FittSlim] === 2. Building Adapted Ultra-Slim Pivotal Seat Mesh ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    seat = build_fitt_slim_mesh()

    # Bind EXACT 512x512 Unity textures so Blender previews accurately reflect in-game crispness!
    mat = make_blender_mat(
        "FittSlimSeat_Black_Mat",
        TEX_DIR / "fitt_slim_alb.png",
        TEX_DIR / "fitt_slim_nrm.png",
        TEX_DIR / "fitt_slim_mask.png",
    )
    seat.data.materials.append(mat)

    # Export FBX for Unity (exact proven coordinate convention: axis_forward='Z', axis_up='Y', bake_space_transform=True)
    fbx_out = FBX_DIR / "BMX_Seat_Fitt_Slim_Black.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    seat.select_set(True)
    bpy.context.view_layer.objects.active = seat
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        apply_scale_options="FBX_SCALE_ALL",
        bake_space_transform=True,
        axis_forward="Z",
        axis_up="Y",
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        path_mode="AUTO",
    )
    print(f"[FittSlim] Exported FBX -> {fbx_out} ({fbx_out.stat().st_size} B)")

    # --- 3. Render Transparent 256x256 Shop Icon ---
    setup_studio(transparent=True)
    # 3/4 rear-right view showing ultra-slim Fit profile, antique-gold center patch & subtle script sheen
    icon_path = ICON_DIR / "BMX_Seat_Fitt_Slim_Black_Icon.png"
    render_cam("IconCam", (0.235, -0.205, 0.225), (0.0, 0.012, -0.006), 50.0, 256, 256, icon_path)
    print(f"[FittSlim] Rendered Shop Icon -> {icon_path}")

    # --- 4. Render 4-Panel Verification Gauntlet (matching user_ref01 + user_ref02!) ---
    bpy.context.scene.render.film_transparent = False
    # Blender coordinates: X=right(+X_u), Y=nose(+Z_u), Z=up(+Y_u)
    panels = [
        ("LEFT PROFILE (Upright L->R 'Fittbikes' + Ultra-Slim)",  (-0.34, -0.01, 0.095), (0.0, 0.004, -0.006), 54.0),
        ("RIGHT PROFILE (cf. user_ref02 — Mounted Slim Profile)", (0.34, -0.01, 0.095),  (0.0, 0.004, -0.006), 54.0),
        ("TOP-DOWN (Antique-Gold Patch + Pivotal Slit)",          (0.001, 0.004, 0.49),  (0.0, 0.008, 0.0),    54.0),
        ("MACRO GRAZING-LIGHT (cf. user_ref01 — Script + Patch)", (0.140, -0.160, 0.110),(0.015, -0.024, -0.004), 68.0),
    ]
    sheet = Image.new("RGB", (2000, 1500), (14, 16, 20))
    ds = ImageDraw.Draw(sheet)
    fl = load_font([r"C:\Windows\Fonts\arialbd.ttf"], 24)
    for i, (lbl, loc, tgt, lens) in enumerate(panels):
        tp = OUT_DIR / f"_tmp_gauntlet_{i}.png"
        render_cam(f"Gauntlet_{i}", loc, tgt, lens, 1000, 750, tp)
        x0, y0 = (i % 2) * 1000, (i // 2) * 750
        sheet.paste(Image.open(tp), (x0, y0))
        ds.rectangle([x0, y0, x0 + 1000, y0 + 44], fill=(10, 12, 15))
        ds.text((x0 + 18, y0 + 10), lbl, fill=(232, 206, 138), font=fl)
        tp.unlink(missing_ok=True)
    gauntlet_path = OUT_DIR / "fitt_slim_seat_gauntlet.png"
    sheet.save(gauntlet_path)
    print(f"[FittSlim] Rendered 4-Panel Gauntlet -> {gauntlet_path}")

    # --- 5. Render 1920x1080 Dark-Studio Cover ---
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0.0, 0.0, -0.044))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("StudioFloor")
    fmat.use_nodes = True
    fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if fbsdf:
        fbsdf.inputs["Base Color"].default_value = (0.012, 0.014, 0.018, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.80
        fbsdf.inputs["Specular IOR Level"].default_value = 0.15
    floor.data.materials.append(fmat)

    # Classic BMX mounted tilt (nose up 12 deg) framed completely with generous studio margin!
    seat.rotation_euler = (math.radians(11.0), 0.0, 0.0)
    cover_p = OUT_DIR / "FittSlimSeatPack_cover_1920x1080.png"
    render_cam("CoverCam", (0.31, -0.28, 0.28), (0.0, 0.010, -0.008), 50.0, 1920, 1080, cover_p)
    seat.rotation_euler = (0.0, 0.0, 0.0)
    bpy.data.objects.remove(floor, do_unlink=True)

    # Clean minimal studio typography on dark-studio cover
    cov = Image.open(cover_p).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([58, 56, 66, 144], fill=(198, 154, 62))
    dc.text((86, 52), "FITT SLIM PIVOTAL SEAT", fill=(244, 246, 250), font=load_font([r"C:\Windows\Fonts\arialbd.ttf"], 50))
    dc.text((88, 114), "MATTE KEVLAR  ·  ANTIQUE-GOLD WOVEN PATCH  ·  TONE-ON-TONE EMBROIDERY", fill=(214, 180, 102), font=load_font([r"C:\Windows\Fonts\arialbd.ttf"], 22))
    cov.save(cover_p)
    print(f"[FittSlim] Rendered Cover -> {cover_p}")

    # Save master .blend
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "fitt_slim_seat_master.blend"))
    print("[FittSlim] === DONE ===")


if __name__ == "__main__":
    main()
