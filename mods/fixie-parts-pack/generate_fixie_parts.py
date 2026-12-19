"""Blender 5.3 Generator for Clean Decal-Free Fixie Track Parts Pack (BMX Streets / mod.io).

Designs 4 sculpted urban Fixie / Track components in exact Unity MashBox SDK anchor
coordinates (exported with axis_forward='Z', axis_up='Y', bake_space_transform=True so
Unity imports +X right, +Y up, +Z forward identically):
  - BMX_Frame_Fixie_Track_{Black,White,Blue}  (hydroformed aero pursuit track frame)
  - BMX_Forks_Fixie_Aero_{Black,White,Blue}   (bladed aero track fork, 256px <= 0.5 MB)
  - BMX_Stem_Fixie_Track_{Black,White,Blue}   (75mm CNC horizontal ahead track stem)
  - BMX_Bars_Fixie_Riser_{Black,White,Blue}   (580mm tapered 31.8->22.2mm low-rise bar)

ZERO decals, ZERO stripes, ZERO logos, ZERO text — pure solid anodized/painted finishes
with raw brushed-silver machined dropouts & bearing chamfers only.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\fixie-parts-pack")
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Coordinate helper: Unity (X right, Y up, Z forward) -> Blender (-x, z, y)
# Exported with axis_forward='Z', axis_up='Y', bake_space_transform=True.
# ---------------------------------------------------------------------------
def u2b(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


def uvec(x: float, y: float, z: float) -> Vector:
    return Vector((-x, z, y))


# Exact MashBox SDK Anchor Coordinates (Unity meters)
FRAME_FORKS_ANCHOR = (0.0, -0.0573, 0.0)
FRAME_HEADSET_ANCHOR = (0.0, 0.0820, 0.0)
FRAME_BB_ANCHOR = (0.0, -0.1769, -0.4947)
FRAME_SEATCLAMP_ANCHOR = (0.0, 0.1780, -0.5175)
FRAME_REAR_WHEEL_ANCHOR = (0.0, -0.1361, -0.8469)

FORKS_FRONT_WHEEL_ANCHOR = (0.0, -0.3166, 0.0140)
STEM_BARS_ANCHOR = (0.0, 0.0220, 0.0750)

COLORWAYS: List[Tuple[str, str, Dict]] = [
    (
        "Black",
        "black",
        {
            "frame_rgb": (0.082, 0.086, 0.096),
            "frame_metal": 0.72,
            "frame_smooth": 0.56,
            "fork_rgb": (0.070, 0.074, 0.082),
            "fork_metal": 0.16,
            "fork_smooth": 0.42,
            "stem_rgb": (0.090, 0.094, 0.104),
            "stem_metal": 0.84,
            "stem_smooth": 0.56,
            "bars_rgb": (0.084, 0.088, 0.098),
            "bars_metal": 0.76,
            "bars_smooth": 0.46,
            "coat": 0.72,
        },
    ),
    (
        "White",
        "white",
        {
            "frame_rgb": (0.910, 0.915, 0.925),
            "frame_metal": 0.05,
            "frame_smooth": 0.78,
            "fork_rgb": (0.905, 0.910, 0.922),
            "fork_metal": 0.04,
            "fork_smooth": 0.76,
            "stem_rgb": (0.900, 0.906, 0.918),
            "stem_metal": 0.06,
            "stem_smooth": 0.74,
            "bars_rgb": (0.905, 0.910, 0.922),
            "bars_metal": 0.05,
            "bars_smooth": 0.72,
            "coat": 0.82,
        },
    ),
    (
        "Blue",
        "blue",
        {
            "frame_rgb": (0.072, 0.145, 0.305),
            "frame_metal": 0.38,
            "frame_smooth": 0.72,
            "fork_rgb": (0.068, 0.138, 0.292),
            "fork_metal": 0.34,
            "fork_smooth": 0.70,
            "stem_rgb": (0.076, 0.150, 0.312),
            "stem_metal": 0.44,
            "stem_smooth": 0.68,
            "bars_rgb": (0.074, 0.146, 0.306),
            "bars_metal": 0.40,
            "bars_smooth": 0.66,
            "coat": 0.80,
        },
    ),
]


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\bahnschrift.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def height_to_normal_rgb(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def pack_mask(metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray) -> np.ndarray:
    h, w = metallic.shape
    detail = np.full((h, w), 0.5, dtype=np.float32)
    rgba = np.stack(
        [
            np.clip(metallic, 0.0, 1.0),
            np.clip(ao, 0.0, 1.0),
            detail,
            np.clip(smoothness, 0.0, 1.0),
        ],
        axis=-1,
    )
    return np.clip(rgba * 255.0, 0, 255).astype(np.uint8)


def save_png(path: Path, arr: np.ndarray) -> None:
    mode = "RGBA" if arr.shape[-1] == 4 else "RGB"
    Image.fromarray(arr, mode=mode).save(path)


def clean_stale_outputs() -> None:
    for p in FBX_DIR.glob("*.fbx"):
        p.unlink()
    for p in ICON_DIR.glob("*.png"):
        p.unlink()
    for p in TEX_DIR.glob("fixie_*.png"):
        p.unlink()


# ---------------------------------------------------------------------------
# Clean Solid-Paint PBR Textures (ZERO Decals, ZERO Stripes, ZERO Logos)
#   Frame: 1024 Alb / 512 Nrm / 512 Mask  (<= 4 MB)
#   Forks:  256 Alb / 256 Nrm / 256 Mask  (<= 0.5 MB STRICT!)
#   Stem:   512 Alb / 256 Nrm / 256 Mask  (<= 1 MB)
#   Bars:   512 Alb / 256 Nrm / 256 Mask  (<= 1 MB)
# ---------------------------------------------------------------------------
def generate_all_textures() -> None:
    silver = np.array([0.80, 0.82, 0.85], dtype=np.float32)

    # ---- FRAME (1024 Alb, 512 Nrm, 512 Mask) ----
    S = 1024
    rng = np.random.default_rng(4201)
    micro = rng.normal(0.0, 0.006, (S, S)).astype(np.float32)
    brush = np.repeat(rng.normal(0.0, 0.005, (S, 1)).astype(np.float32), S, axis=1) + micro
    h_frame = 0.5 + brush * 0.55

    def set_frame_band(alb, m, sm, h_arr, v0, v1, rgb, m_val, s_val, h_val=0.54):
        y0 = int((1.0 - v1) * S)
        y1 = int((1.0 - v0) * S)
        alb[y0:y1, :] = rgb
        m[y0:y1, :] = m_val
        sm[y0:y1, :] = s_val
        if h_arr is not None:
            h_arr[y0:y1, :] = h_val

    for idx, (_, slug, cfg) in enumerate(COLORWAYS):
        base = np.array(cfg["frame_rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + brush[..., None] * 0.35, 0.02, 0.96)
        metal = np.full((S, S), cfg["frame_metal"], dtype=np.float32)
        smooth = np.clip(np.full((S, S), cfg["frame_smooth"], dtype=np.float32) + micro * 0.4, 0.05, 0.95)
        ao = np.full((S, S), 0.95, dtype=np.float32)
        h_tmp = h_frame.copy() if idx == 0 else None

        # Only subtle raw brushed-silver machined mechanical accents (dropouts, BB faces, head-tube bearing seats)
        set_frame_band(alb, metal, smooth, h_tmp, 0.00, 0.068, silver, 0.96, 0.80, 0.56)
        for sy in range(int((1.0 - 0.068) * S), S):
            alb[sy, :] *= (0.95 + 0.05 * math.sin(sy * 0.9))
        set_frame_band(alb, metal, smooth, h_tmp, 0.162, 0.184, silver, 0.96, 0.82, 0.55)
        set_frame_band(alb, metal, smooth, h_tmp, 0.294, 0.316, silver, 0.96, 0.82, 0.55)

        save_png(TEX_DIR / f"fixie_frame_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS).save(
            TEX_DIR / f"fixie_frame_{slug}_mask.png"
        )
        if idx == 0 and h_tmp is not None:
            Image.fromarray(height_to_normal_rgb(h_tmp, strength=2.4), mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(
                TEX_DIR / "fixie_frame_nrm.png"
            )

    # ---- FORKS (256 Alb, 256 Nrm, 256 Mask -- STRICT <= 0.5 MB!) ----
    SF = 256
    yy, xx = np.mgrid[0:SF, 0:SF].astype(np.float32) / SF
    twill = 0.5 + 0.25 * np.sin((xx * 56.0 + yy * 56.0) * math.pi * 2.0) + 0.25 * np.sin((xx * 56.0 - yy * 56.0) * math.pi * 2.0)
    h_fork = 0.5 + 0.05 * twill

    for idx, (_, slug, cfg) in enumerate(COLORWAYS):
        base = np.array(cfg["fork_rgb"], dtype=np.float32)
        tw_amp = 0.020 if slug == "black" else 0.008
        alb = np.clip(base[None, None, :] + (twill - 0.5)[..., None] * tw_amp, 0.02, 0.96)
        metal = np.full((SF, SF), cfg["fork_metal"], dtype=np.float32)
        smooth = np.clip(np.full((SF, SF), cfg["fork_smooth"], dtype=np.float32) + (twill - 0.5) * 0.04, 0.05, 0.95)
        ao = np.full((SF, SF), 0.95, dtype=np.float32)

        # Machined silver fork crown seat & stainless dropout faces
        y_crown = int((1.0 - 0.76) * SF)
        alb[:y_crown, :] = np.array([0.78, 0.80, 0.83], dtype=np.float32)
        metal[:y_crown, :] = 0.96
        smooth[:y_crown, :] = 0.78
        y_drop = int((1.0 - 0.16) * SF)
        alb[y_drop:, :] = np.array([0.80, 0.82, 0.85], dtype=np.float32)
        metal[y_drop:, :] = 0.96
        smooth[y_drop:, :] = 0.80

        save_png(TEX_DIR / f"fixie_fork_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        save_png(TEX_DIR / f"fixie_fork_{slug}_mask.png", pack_mask(metal, ao, smooth))
        if idx == 0:
            hf = h_fork.copy()
            hf[:y_crown, :] = 0.54
            hf[y_drop:, :] = 0.56
            save_png(TEX_DIR / "fixie_fork_nrm.png", height_to_normal_rgb(hf, strength=1.8))

    # ---- STEM (512 Alb, 256 Nrm, 256 Mask) ----
    SS = 512
    rng_s = np.random.default_rng(4203)
    yys, _ = np.mgrid[0:SS, 0:SS].astype(np.float32) / SS
    toolpath = np.sin(yys * 180.0 * math.pi) * 0.008 + rng_s.normal(0.0, 0.004, (SS, SS)).astype(np.float32)
    h_stem = 0.5 + toolpath * 1.2

    for idx, (_, slug, cfg) in enumerate(COLORWAYS):
        base = np.array(cfg["stem_rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + toolpath[..., None] * 0.5, 0.02, 0.96)
        metal = np.full((SS, SS), cfg["stem_metal"], dtype=np.float32)
        smooth = np.clip(np.full((SS, SS), cfg["stem_smooth"], dtype=np.float32) + toolpath, 0.05, 0.95)
        ao = np.full((SS, SS), 0.95, dtype=np.float32)

        # Machined raw-silver CNC chamfer accents
        y_acc = int((1.0 - 0.24) * SS)
        alb[y_acc:, :] = np.array([0.82, 0.84, 0.87], dtype=np.float32)
        metal[y_acc:, :] = 0.98
        smooth[y_acc:, :] = 0.82

        save_png(TEX_DIR / f"fixie_stem_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(
            TEX_DIR / f"fixie_stem_{slug}_mask.png"
        )
        if idx == 0:
            hs = h_stem.copy()
            hs[y_acc:, :] = 0.56
            Image.fromarray(height_to_normal_rgb(hs, strength=2.4), mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(
                TEX_DIR / "fixie_stem_nrm.png"
            )

    # ---- BARS (512 Alb, 256 Nrm, 256 Mask -- 100% pure solid bead-blasted finish!) ----
    SB = 512
    rng_b = np.random.default_rng(4204)
    bead = rng_b.normal(0.0, 0.010, (SB, SB)).astype(np.float32)
    h_bars = 0.5 + bead * 0.9

    for idx, (_, slug, cfg) in enumerate(COLORWAYS):
        base = np.array(cfg["bars_rgb"], dtype=np.float32)
        alb = np.clip(base[None, None, :] + bead[..., None] * 0.28, 0.02, 0.96)
        metal = np.full((SB, SB), cfg["bars_metal"], dtype=np.float32)
        smooth = np.clip(np.full((SB, SB), cfg["bars_smooth"], dtype=np.float32) - bead * 0.25, 0.05, 0.95)
        ao = np.full((SB, SB), 0.95, dtype=np.float32)

        save_png(TEX_DIR / f"fixie_bars_{slug}_alb.png", np.clip(alb * 255.0, 0, 255).astype(np.uint8))
        Image.fromarray(pack_mask(metal, ao, smooth), mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(
            TEX_DIR / f"fixie_bars_{slug}_mask.png"
        )
        if idx == 0:
            Image.fromarray(height_to_normal_rgb(h_bars, strength=2.0), mode="RGB").resize((256, 256), Image.Resampling.LANCZOS).save(
                TEX_DIR / "fixie_bars_nrm.png"
            )


# ---------------------------------------------------------------------------
# BMesh Lofting & Geometry Helpers
# ---------------------------------------------------------------------------
def _frame_from_tangent(t: Vector, up_hint: Vector = Vector((0.0, 0.0, 1.0))) -> Tuple[Vector, Vector]:
    t_n = t.normalized()
    if abs(t_n.dot(up_hint)) > 0.94:
        up_hint = Vector((1.0, 0.0, 0.0))
    b1 = t_n.cross(up_hint).normalized()
    b2 = t_n.cross(b1).normalized()
    return b1, b2


def add_lofted_tube(
    bm: bmesh.types.BMesh,
    uv_layer,
    points_u: List[Tuple[float, float, float]],
    radii_xy: List[Tuple[float, float]],
    seg: int = 20,
    v_range: Tuple[float, float] = (0.0, 1.0),
    u_range: Tuple[float, float] = (0.0, 1.0),
    cap_start: bool = True,
    cap_end: bool = True,
    up_hint: Vector = Vector((0.0, 0.0, 1.0)),
    shape_fn: Optional[Callable[[float, float, float], Tuple[float, float]]] = None,
) -> None:
    n = len(points_u)
    pts_b = [u2b(*p) for p in points_u]
    rings = []
    v0, v1 = v_range
    u0, u1 = u_range

    for i in range(n):
        if i == 0:
            tang = pts_b[1] - pts_b[0]
        elif i == n - 1:
            tang = pts_b[-1] - pts_b[-2]
        else:
            tang = pts_b[i + 1] - pts_b[i - 1]
        b1, b2 = _frame_from_tangent(tang, up_hint=up_hint)
        rx, ry = radii_xy[i]
        ring = []
        for s in range(seg):
            ang = (2.0 * math.pi * s) / seg
            cx = math.cos(ang) * rx
            cy = math.sin(ang) * ry
            if shape_fn is not None:
                cx, cy = shape_fn(ang, rx, ry)
            ring.append(bm.verts.new(pts_b[i] + b1 * cx + b2 * cy))
        rings.append(ring)

    for i in range(n - 1):
        tv0 = v0 + (v1 - v0) * (i / (n - 1))
        tv1 = v0 + (v1 - v0) * ((i + 1) / (n - 1))
        for s in range(seg):
            sn = (s + 1) % seg
            tu0 = u0 + (u1 - u0) * (s / seg)
            tu1 = u0 + (u1 - u0) * ((s + 1) / seg)
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.smooth = True
            f.loops[0][uv_layer].uv = (tu0, tv0)
            f.loops[1][uv_layer].uv = (tu1, tv0)
            f.loops[2][uv_layer].uv = (tu1, tv1)
            f.loops[3][uv_layer].uv = (tu0, tv1)

    if cap_start:
        f = bm.faces.new(list(reversed(rings[0])))
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (0.5 * (u0 + u1), v0)
    if cap_end:
        f = bm.faces.new(rings[-1])
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (0.5 * (u0 + u1), v1)


def add_cylinder_u(
    bm, uv_layer, p0_u, p1_u, r0, r1=None, seg=20, v_range=(0.0, 1.0),
    u_range=(0.0, 1.0), up_hint=Vector((0.0, 0.0, 1.0)), cap=True,
):
    if r1 is None:
        r1 = r0
    add_lofted_tube(bm, uv_layer, [p0_u, p1_u], [(r0, r0), (r1, r1)], seg=seg, v_range=v_range, u_range=u_range, cap_start=cap, cap_end=cap, up_hint=up_hint)


def add_box_u(bm, uv_layer, center_u, size_u, v_range=(0.0, 0.06), u_range=(0.1, 0.9)):
    cx, cy, cz = center_u
    res = bmesh.ops.create_cube(bm, size=1.0)
    mat = Matrix.Translation(u2b(cx, cy, cz)) @ Matrix.Diagonal((size_u[0], size_u[2], size_u[1], 1.0))
    bmesh.ops.transform(bm, matrix=mat, verts=res["verts"])
    u0, u1 = u_range
    v0, v1 = v_range
    vset = set(res["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.smooth = False
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv


def add_weld_ring(bm, uv_layer, center_u, axis_u, major_r, minor_r=0.0022, maj_seg=16, min_seg=6, v_val=0.40):
    c = u2b(*center_u)
    t = uvec(*axis_u).normalized()
    b1, b2 = _frame_from_tangent(t)
    rings = []
    for i in range(maj_seg):
        a = 2.0 * math.pi * i / maj_seg
        radial = b1 * math.cos(a) + b2 * math.sin(a)
        rc = c + radial * major_r
        ring = [bm.verts.new(rc + radial * (math.cos(2.0 * math.pi * j / min_seg) * minor_r) + t * (math.sin(2.0 * math.pi * j / min_seg) * minor_r)) for j in range(min_seg)]
        rings.append(ring)
    for i in range(maj_seg):
        inext = (i + 1) % maj_seg
        for j in range(min_seg):
            jnext = (j + 1) % min_seg
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, v_val)


def add_track_dropout_plate(bm, uv_layer, side, x_inner, thickness, axle_y, axle_z, v_range=(0.005, 0.062), rear=True):
    xc = (x_inner + thickness * 0.5) * side
    if rear:
        add_box_u(bm, uv_layer, (xc, axle_y, axle_z + 0.026), (thickness, 0.036, 0.026), v_range=v_range)
        add_box_u(bm, uv_layer, (xc, axle_y + 0.0115, axle_z - 0.004), (thickness, 0.012, 0.038), v_range=v_range)
        add_box_u(bm, uv_layer, (xc, axle_y - 0.0115, axle_z - 0.004), (thickness, 0.012, 0.038), v_range=v_range)
        add_cylinder_u(bm, uv_layer, (x_inner * side, axle_y + 0.0115, axle_z - 0.022), ((x_inner + thickness) * side, axle_y + 0.0115, axle_z - 0.022), 0.006, 0.006, seg=10, v_range=v_range)
        add_cylinder_u(bm, uv_layer, (x_inner * side, axle_y - 0.0115, axle_z - 0.022), ((x_inner + thickness) * side, axle_y - 0.0115, axle_z - 0.022), 0.006, 0.006, seg=10, v_range=v_range)
    else:
        add_cylinder_u(bm, uv_layer, (x_inner * side, axle_y + 0.008, axle_z), ((x_inner + thickness) * side, axle_y + 0.008, axle_z), 0.0125, 0.0125, seg=14, v_range=v_range)
        add_box_u(bm, uv_layer, (xc, axle_y - 0.002, axle_z + 0.0085), (thickness, 0.018, 0.008), v_range=v_range)
        add_box_u(bm, uv_layer, (xc, axle_y - 0.002, axle_z - 0.0085), (thickness, 0.018, 0.008), v_range=v_range)


def finalize_mesh_obj(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, angle_deg: float = 38.0) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
    mod = obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
    mod.split_angle = math.radians(angle_deg)
    mod.use_edge_angle = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    return obj


def make_pbr_mat(name: str, alb_file: str, nrm_file: str, mask_file: str, coat: float = 0.72) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.08

    img_a = bpy.data.images.load(str(TEX_DIR / alb_file), check_existing=True)
    img_a.colorspace_settings.name = 'sRGB'
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = img_a
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])

    img_n = bpy.data.images.load(str(TEX_DIR / nrm_file), check_existing=True)
    img_n.colorspace_settings.name = 'Non-Color'
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img_n
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    img_m = bpy.data.images.load(str(TEX_DIR / mask_file), check_existing=True)
    img_m.colorspace_settings.name = 'Non-Color'
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = img_m
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], bsdf.inputs["Metallic"])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(tm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


# ---------------------------------------------------------------------------
# Sculpted Fixie Track Meshes
# ---------------------------------------------------------------------------
def build_fixie_frame(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    ht_pts = [(0.0, -0.0573, 0.0), (0.0, -0.0480, 0.0), (0.0, -0.0360, 0.0), (0.0, 0.0600, 0.0), (0.0, 0.0725, 0.0), (0.0, 0.0820, 0.0)]
    ht_rad = [(0.0245, 0.0245), (0.0252, 0.0252), (0.0230, 0.0230), (0.0226, 0.0226), (0.0244, 0.0244), (0.0238, 0.0238)]
    add_lofted_tube(bm, uv, ht_pts, ht_rad, seg=24, v_range=(0.162, 0.316), up_hint=Vector((0.0, 1.0, 0.0)))

    def aero_shape(ang: float, rx: float, ry: float) -> Tuple[float, float]:
        cx = math.cos(ang) * rx
        cy = math.sin(ang) * ry
        if cx < 0:
            cy *= 0.86
        return cx, cy

    dt_p0, dt_p1 = Vector((0.0, -0.024, -0.012)), Vector((0.0, -0.1769, -0.4947))
    dt_pts = [tuple(dt_p0.lerp(dt_p1, t)) for t in (0.0, 0.2, 0.5, 0.8, 1.0)]
    dt_rad = [(0.0165, 0.0225), (0.0160, 0.0218), (0.0158, 0.0212), (0.0166, 0.0204), (0.0175, 0.0195)]
    add_lofted_tube(bm, uv, dt_pts, dt_rad, seg=24, v_range=(0.45, 0.90), shape_fn=aero_shape, up_hint=Vector((0.0, 0.0, 1.0)))

    tt_p0, tt_p1 = Vector((0.0, 0.062, -0.010)), Vector((0.0, 0.156, -0.514))
    tt_pts = [tuple(tt_p0.lerp(tt_p1, t)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
    tt_rad = [(0.0135, 0.0172), (0.0131, 0.0167), (0.0128, 0.0162), (0.0131, 0.0167), (0.0138, 0.0174)]
    add_lofted_tube(bm, uv, tt_pts, tt_rad, seg=24, v_range=(0.45, 0.85), up_hint=Vector((0.0, 0.0, 1.0)))

    st_p0, st_p1 = Vector(FRAME_BB_ANCHOR), Vector(FRAME_SEATCLAMP_ANCHOR)
    st_pts = [tuple(st_p0.lerp(st_p1, t)) for t in (0.0, 0.35, 0.75, 0.92, 1.0)]
    st_rad = [(0.0165, 0.0165), (0.0159, 0.0159), (0.0159, 0.0159), (0.0164, 0.0164), (0.0176, 0.0176)]
    add_lofted_tube(bm, uv, st_pts, st_rad, seg=20, v_range=(0.40, 0.80), up_hint=Vector((0.0, 1.0, 0.0)))

    # Seat collar & machined silver clamp bolt
    add_cylinder_u(bm, uv, tuple(st_p0.lerp(st_p1, 0.91)), tuple(st_p1), 0.0192, 0.0192, seg=20, v_range=(0.40, 0.60), up_hint=Vector((0.0, 1.0, 0.0)))
    add_box_u(bm, uv, (0.0, FRAME_SEATCLAMP_ANCHOR[1] - 0.014, FRAME_SEATCLAMP_ANCHOR[2] - 0.020), (0.014, 0.016, 0.014), v_range=(0.01, 0.058))

    # 68mm BSA BB shell with raw brushed-silver machined end faces
    bb_y, bb_z = FRAME_BB_ANCHOR[1], FRAME_BB_ANCHOR[2]
    add_cylinder_u(bm, uv, (-0.036, bb_y, bb_z), (0.036, bb_y, bb_z), 0.0215, 0.0215, seg=22, v_range=(0.40, 0.65), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (-0.0385, bb_y, bb_z), (-0.035, bb_y, bb_z), 0.0222, 0.0222, seg=22, v_range=(0.01, 0.058), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (0.035, bb_y, bb_z), (0.0385, bb_y, bb_z), 0.0222, 0.0222, seg=22, v_range=(0.01, 0.058), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (-0.0392, bb_y, bb_z), (0.0392, bb_y, bb_z), 0.0155, 0.0155, seg=20, v_range=(0.01, 0.058), up_hint=Vector((0.0, 0.0, 1.0)))

    rw_y, rw_z = FRAME_REAR_WHEEL_ANCHOR[1], FRAME_REAR_WHEEL_ANCHOR[2]
    for side in (-1, 1):
        cs_pts = [(0.024 * side, bb_y + 0.002, bb_z - 0.012), (0.044 * side, bb_y + 0.008, bb_z - 0.085), (0.052 * side, (bb_y + rw_y) * 0.52, (bb_z + rw_z) * 0.52), (0.051 * side, rw_y - 0.008, rw_z + 0.032)]
        cs_rad = [(0.0095, 0.0135), (0.0090, 0.0128), (0.0085, 0.0118), (0.0078, 0.0102)]
        add_lofted_tube(bm, uv, cs_pts, cs_rad, seg=14, v_range=(0.42, 0.82), up_hint=Vector((0.0, 0.0, 1.0)))

        ss_pts = [(0.016 * side, 0.146, -0.514), (0.038 * side, 0.095, -0.600), (0.050 * side, -0.020, -0.715), (0.051 * side, rw_y + 0.018, rw_z + 0.034)]
        ss_rad = [(0.0082, 0.0092), (0.0078, 0.0088), (0.0072, 0.0082), (0.0068, 0.0076)]
        add_lofted_tube(bm, uv, ss_pts, ss_rad, seg=14, v_range=(0.42, 0.82), up_hint=Vector((0.0, 0.0, 1.0)))

        add_track_dropout_plate(bm, uv, side, x_inner=0.049, thickness=0.006, axle_y=rw_y, axle_z=rw_z, rear=True)

    add_cylinder_u(bm, uv, (-0.041, 0.068, -0.625), (0.041, 0.068, -0.625), 0.0068, 0.0068, seg=12, v_range=(0.45, 0.65))
    add_cylinder_u(bm, uv, (-0.045, bb_y + 0.009, bb_z - 0.095), (0.045, bb_y + 0.009, bb_z - 0.095), 0.0072, 0.0072, seg=12, v_range=(0.45, 0.65))

    add_weld_ring(bm, uv, (0.0, -0.028, -0.020), (0.0, -0.30, -0.95), 0.0205, 0.0024, v_val=0.55)
    add_weld_ring(bm, uv, (0.0, 0.060, -0.020), (0.0, 0.18, -0.98), 0.0160, 0.0020, v_val=0.55)
    add_weld_ring(bm, uv, (0.0, bb_y + 0.018, bb_z + 0.012), (0.0, 0.30, 0.95), 0.0195, 0.0024, v_val=0.55)
    add_weld_ring(bm, uv, (0.0, 0.155, -0.506), (0.0, -0.18, 0.98), 0.0155, 0.0020, v_val=0.55)

    return finalize_mesh_obj("BMX_Frame_Fixie_Track", bm, mat, angle_deg=38.0)


def build_fixie_fork(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    add_cylinder_u(bm, uv, (0.0, -0.008, 0.0), (0.0, 0.174, 0.0), 0.0143, 0.0143, seg=20, v_range=(0.78, 0.98), up_hint=Vector((0.0, 1.0, 0.0)))
    add_cylinder_u(bm, uv, (0.0, -0.008, 0.0), (0.0, 0.004, 0.0), 0.0225, 0.0198, seg=22, v_range=(0.78, 0.96), up_hint=Vector((0.0, 1.0, 0.0)))

    crown_pts = [(-0.044, -0.016, 0.0), (-0.022, -0.011, 0.003), (0.0, -0.008, 0.004), (0.022, -0.011, 0.003), (0.044, -0.016, 0.0)]
    crown_rad = [(0.0145, 0.0205), (0.0165, 0.0225), (0.0180, 0.0245), (0.0165, 0.0225), (0.0145, 0.0205)]
    add_lofted_tube(bm, uv, crown_pts, crown_rad, seg=18, v_range=(0.78, 0.98), up_hint=Vector((0.0, 0.0, 1.0)))

    fw_y, fw_z = FORKS_FRONT_WHEEL_ANCHOR[1], FORKS_FRONT_WHEEL_ANCHOR[2]
    for side in (-1, 1):
        leg_pts = [(0.036 * side, -0.014, 0.001), (0.044 * side, -0.095, 0.0045), (0.049 * side, -0.205, 0.0095), (0.050 * side, fw_y + 0.015, fw_z)]
        leg_rad = [(0.0095, 0.0215), (0.0088, 0.0195), (0.0076, 0.0155), (0.0068, 0.0115)]
        add_lofted_tube(bm, uv, leg_pts, leg_rad, seg=18, v_range=(0.20, 0.72), up_hint=Vector((0.0, 0.0, 1.0)))
        add_track_dropout_plate(bm, uv, side, x_inner=0.0475, thickness=0.005, axle_y=fw_y, axle_z=fw_z, v_range=(0.01, 0.14), rear=False)

    return finalize_mesh_obj("BMX_Forks_Fixie_Aero", bm, mat, angle_deg=38.0)


def build_fixie_stem(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    add_cylinder_u(bm, uv, (0.0, 0.0, 0.0), (0.0, 0.036, 0.0), 0.0198, 0.0198, seg=24, v_range=(0.34, 0.90), up_hint=Vector((0.0, 1.0, 0.0)))
    add_cylinder_u(bm, uv, (0.0, 0.0335, 0.0), (0.0, 0.0362, 0.0), 0.0196, 0.0182, seg=24, v_range=(0.02, 0.22), up_hint=Vector((0.0, 1.0, 0.0)))
    add_cylinder_u(bm, uv, (0.0, -0.0002, 0.0), (0.0, 0.0025, 0.0), 0.0182, 0.0196, seg=24, v_range=(0.02, 0.22), up_hint=Vector((0.0, 1.0, 0.0)))

    add_box_u(bm, uv, (-0.010, 0.018, -0.018), (0.011, 0.032, 0.016), v_range=(0.35, 0.85))
    add_box_u(bm, uv, (0.010, 0.018, -0.018), (0.011, 0.032, 0.016), v_range=(0.35, 0.85))
    add_cylinder_u(bm, uv, (-0.0165, 0.010, -0.0175), (0.0165, 0.010, -0.0175), 0.0046, 0.0046, seg=10, v_range=(0.04, 0.20))
    add_cylinder_u(bm, uv, (-0.0165, 0.026, -0.0175), (0.0165, 0.026, -0.0175), 0.0046, 0.0046, seg=10, v_range=(0.04, 0.20))

    arm_pts = [(0.0, 0.0185, 0.008), (0.0, 0.0205, 0.034), (0.0, 0.0220, 0.062)]
    arm_rad = [(0.0165, 0.0155), (0.0148, 0.0135), (0.0172, 0.0155)]
    add_lofted_tube(bm, uv, arm_pts, arm_rad, seg=16, v_range=(0.34, 0.90), up_hint=Vector((0.0, 0.0, 1.0)))

    by, bz = STEM_BARS_ANCHOR[1], STEM_BARS_ANCHOR[2]
    add_cylinder_u(bm, uv, (-0.0205, by, bz), (0.0205, by, bz), 0.0208, 0.0208, seg=24, v_range=(0.34, 0.90), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (-0.0218, by, bz), (-0.0195, by, bz), 0.0192, 0.0212, seg=24, v_range=(0.02, 0.22), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (0.0195, by, bz), (0.0218, by, bz), 0.0212, 0.0192, seg=24, v_range=(0.02, 0.22), up_hint=Vector((0.0, 0.0, 1.0)))
    add_cylinder_u(bm, uv, (-0.0222, by, bz), (0.0222, by, bz), 0.0156, 0.0156, seg=22, v_range=(0.34, 0.50), up_hint=Vector((0.0, 0.0, 1.0)))
    for bx in (-0.0135, 0.0135):
        for dy in (-0.0120, 0.0120):
            add_cylinder_u(bm, uv, (bx, by + dy, bz + 0.002), (bx, by + dy, bz + 0.0195), 0.0056, 0.0050, seg=10, v_range=(0.04, 0.22))
    add_box_u(bm, uv, (0.0, by + 0.012, bz + 0.016), (0.036, 0.0075, 0.0075), v_range=(0.34, 0.85))
    add_box_u(bm, uv, (0.0, by - 0.012, bz + 0.016), (0.036, 0.0075, 0.0075), v_range=(0.34, 0.85))

    return finalize_mesh_obj("BMX_Stem_Fixie_Track", bm, mat, angle_deg=35.0)


def build_fixie_bars(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    right_ctrl = [
        (0.000, 0.0000,  0.0000, 0.0159),
        (0.028, 0.0000,  0.0000, 0.0159),
        (0.052, 0.0006, -0.0002, 0.0152),
        (0.068, 0.0028, -0.0009, 0.0140),
        (0.084, 0.0080, -0.0024, 0.0128),
        (0.100, 0.0158, -0.0042, 0.0120),
        (0.118, 0.0265, -0.0063, 0.0114),
        (0.136, 0.0378, -0.0086, 0.0112),
        (0.156, 0.0472, -0.0108, 0.0111),
        (0.178, 0.0532, -0.0129, 0.0111),
        (0.205, 0.0560, -0.0153, 0.0111),
        (0.245, 0.0572, -0.0185, 0.0111),
        (0.290, 0.0580, -0.0220, 0.0111),
    ]
    pts_u = [(-x, y, z) for x, y, z, _ in reversed(right_ctrl[1:])] + [(x, y, z) for x, y, z, _ in right_ctrl]
    rads = [(r, r) for _, _, _, r in reversed(right_ctrl[1:])] + [(r, r) for _, _, _, r in right_ctrl]

    add_lofted_tube(bm, uv, pts_u, rads, seg=22, v_range=(0.0, 1.0), u_range=(0.0, 1.0), up_hint=Vector((0.0, 1.0, 0.0)))
    return finalize_mesh_obj("BMX_Bars_Fixie_Riser", bm, mat, angle_deg=38.0)


def export_single_fbx(obj: bpy.types.Object, filepath: Path) -> None:
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(filepath),
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        bake_space_transform=True,
        axis_forward='Z',
        axis_up='Y',
        object_types={'MESH'},
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
        path_mode='AUTO',
    )
    obj.select_set(False)


def setup_studio_scene(transparent: bool = False) -> None:
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    scene.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.060, 0.072, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    add_area("KeyLight", (2.2, -2.0, 2.2), (0.0, -0.35, 0.0), 260.0, 2.4, (1.0, 0.97, 0.93))
    add_area("FillLight", (-2.2, -1.6, 1.0), (0.0, -0.35, 0.0), 120.0, 2.6, (0.80, 0.88, 1.0))
    add_area("RimLight", (-1.0, 2.2, 1.6), (0.0, -0.35, 0.0), 210.0, 2.2, (0.94, 0.96, 1.0))
    add_area("TopStrip", (0.0, -0.4, 2.5), (0.0, -0.35, 0.0), 125.0, 2.6, (0.96, 0.97, 1.0))


def render_camera(name, loc, target, lens, w, h, out_path):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 20.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene = bpy.context.scene
    scene.camera = co
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


def render_item_icon(obj, all_objs, out_path, loc_rel, lens=55.0):
    for o in all_objs:
        o.hide_render = (o != obj)
    obj.hide_render = False
    bpy.context.view_layer.update()
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    center = sum(pts, Vector((0, 0, 0))) / 8.0
    render_camera(f"IconCam_{obj.name}", (center.x + loc_rel[0], center.y + loc_rel[1], center.z + loc_rel[2]), tuple(center), lens, 256, 256, out_path)
    for o in all_objs:
        o.hide_render = False


def make_studio_backdrop():
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in [(-4.2, -3.5, -0.50), (-4.2, 3.2, -0.50), (4.2, 3.2, -0.50), (4.2, -3.5, -0.50)]]
    bm.faces.new(vs)
    mesh = bpy.data.meshes.new("StudioBackdrop")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("StudioBackdrop", mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("BackdropMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.10, 0.108, 0.125, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    obj.data.materials.append(mat)
    return obj


def assemble_frameset(tag: str, base_objs: Dict[str, bpy.types.Object], mats: Dict[str, bpy.types.Material], offset_x: float) -> bpy.types.Object:
    root = bpy.data.objects.new(f"FixieAssembly_{tag}", None)
    bpy.context.collection.objects.link(root)
    root.location = Vector((offset_x, 0.0, 0.0))
    root.rotation_euler = Euler((math.radians(-15.44), 0.0, 0.0), 'XYZ')

    def clone(key: str, parent, loc):
        src = base_objs[key]
        dup = bpy.data.objects.new(f"{src.name}_{tag}", src.data.copy())
        dup.data.materials.clear()
        dup.data.materials.append(mats[key])
        bpy.context.collection.objects.link(dup)
        dup.parent = parent
        dup.location = loc
        return dup

    fr = clone("frame", root, Vector((0.0, 0.0, 0.0)))
    clone("fork", fr, u2b(*FRAME_FORKS_ANCHOR))
    st = clone("stem", fr, u2b(FRAME_HEADSET_ANCHOR[0], FRAME_HEADSET_ANCHOR[1] + 0.015, FRAME_HEADSET_ANCHOR[2]))
    clone("bars", st, u2b(*STEM_BARS_ANCHOR))
    return root


def main() -> None:
    print("[FixiePack] === Cleaning stale decals/Luuke42 files & generating 3 clean colorways ===")
    clean_stale_outputs()
    generate_all_textures()

    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Build 4 clean base meshes with Black materials initially
    mats_by_color: Dict[str, Dict[str, bpy.types.Material]] = {}
    for color_name, slug, cfg in COLORWAYS:
        mats_by_color[color_name] = {
            "frame": make_pbr_mat(f"Fixie_Frame_{color_name}", f"fixie_frame_{slug}_alb.png", "fixie_frame_nrm.png", f"fixie_frame_{slug}_mask.png", coat=cfg["coat"]),
            "fork": make_pbr_mat(f"Fixie_Fork_{color_name}", f"fixie_fork_{slug}_alb.png", "fixie_fork_nrm.png", f"fixie_fork_{slug}_mask.png", coat=cfg["coat"]),
            "stem": make_pbr_mat(f"Fixie_Stem_{color_name}", f"fixie_stem_{slug}_alb.png", "fixie_stem_nrm.png", f"fixie_stem_{slug}_mask.png", coat=cfg["coat"] * 0.65),
            "bars": make_pbr_mat(f"Fixie_Bars_{color_name}", f"fixie_bars_{slug}_alb.png", "fixie_bars_nrm.png", f"fixie_bars_{slug}_mask.png", coat=cfg["coat"] * 0.65),
        }

    base_objs = {
        "frame": build_fixie_frame(mats_by_color["Black"]["frame"]),
        "fork": build_fixie_fork(mats_by_color["Black"]["fork"]),
        "stem": build_fixie_stem(mats_by_color["Black"]["stem"]),
        "bars": build_fixie_bars(mats_by_color["Black"]["bars"]),
    }
    part_list = list(base_objs.values())

    print("[FixiePack] === Exporting 4 Clean Base FBXs (axis_forward='Z', axis_up='Y') ===")
    for key, obj in base_objs.items():
        vs = [v.co for v in obj.data.vertices]
        xs, ys, zs = [-v.x for v in vs], [v.z for v in vs], [v.y for v in vs]
        out_fbx = FBX_DIR / f"{obj.name}.fbx"
        export_single_fbx(obj, out_fbx)
        print(f"  {obj.name:28s}: verts={len(vs):4d} tris={len(obj.data.polygons):4d} | Unity Z[{min(zs):.4f},{max(zs):.4f}] | {out_fbx.stat().st_size} B")

    print("[FixiePack] === Rendering 12 Transparent Shop Icons (Black, White, Blue) ===")
    setup_studio_scene(transparent=True)
    icon_specs = [
        ("frame", "BMX_Frame_Fixie_Track", (1.28, 0.0, 0.16), 48.0),
        ("fork",  "BMX_Forks_Fixie_Aero",  (0.72, 0.18, 0.08), 50.0),
        ("stem",  "BMX_Stem_Fixie_Track",  (0.19, 0.10, 0.11), 55.0),
        ("bars",  "BMX_Bars_Fixie_Riser",  (0.36, 0.72, 0.24), 48.0),
    ]
    for color_name, _, _ in COLORWAYS:
        for key, item_prefix, cam_rel, lens in icon_specs:
            obj = base_objs[key]
            obj.data.materials.clear()
            obj.data.materials.append(mats_by_color[color_name][key])
            render_item_icon(obj, part_list, ICON_DIR / f"{item_prefix}_{color_name}_Icon.png", cam_rel, lens=lens)

    # Hide base single objects, assemble all 3 colorways side-by-side for mod.io cover & showcase!
    for o in part_list:
        o.hide_render = True

    bpy.context.scene.render.film_transparent = False
    backdrop = make_studio_backdrop()
    assemble_frameset("White", base_objs, mats_by_color["White"], offset_x=0.66)
    assemble_frameset("Black", base_objs, mats_by_color["Black"], offset_x=0.0)
    assemble_frameset("Blue", base_objs, mats_by_color["Blue"], offset_x=-0.66)
    bpy.context.view_layer.update()

    cover_path = OUT_DIR / "FixiePartsPack_cover_1920x1080.png"
    render_camera("CoverCam", (2.15, -1.68, 0.34), (0.0, -0.34, -0.05), 37.0, 1920, 1080, cover_path)

    side_tmp = OUT_DIR / "_tmp_side.png"
    cockpit_tmp = OUT_DIR / "_tmp_cockpit.png"
    render_camera("SideCam", (2.05, -0.38, 0.04), (0.0, -0.38, -0.02), 44.0, 960, 720, side_tmp)
    render_camera("CockpitCam", (0.58, 0.42, 0.42), (0.0, -0.03, 0.14), 52.0, 960, 720, cockpit_tmp)

    sheet = Image.new("RGB", (1920, 720), (16, 18, 22))
    sheet.paste(Image.open(side_tmp), (0, 0))
    sheet.paste(Image.open(cockpit_tmp), (960, 0))
    d = ImageDraw.Draw(sheet)
    f_lbl = load_font(22, bold=True)
    d.text((22, 18), "CLEAN DECAL-FREE FIXIE TRIO (DARK BLUE / BLACK / WHITE)", fill=(235, 238, 242), font=f_lbl)
    d.text((982, 18), "COCKPIT CLOSEUP (CNC STEM + 31.8 LOW-RISE BAR)", fill=(235, 238, 242), font=f_lbl)
    showcase_path = OUT_DIR / "FixiePartsPack_showcase.png"
    sheet.save(showcase_path)
    side_tmp.unlink(missing_ok=True)
    cockpit_tmp.unlink(missing_ok=True)

    # Clean mod.io cover header (NO LUUKE42!)
    cov = Image.open(cover_path).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 128], fill=(224, 228, 235))
    dc.text((70, 44), "FIXIE TRACK PARTS PACK", fill=(242, 244, 247), font=load_font(44, bold=True))
    dc.text((72, 98), "FRAME  |  AERO FORK  |  CNC STEM  |  LOW-RISE BARS   ·   BLACK  ·  WHITE  ·  DARK BLUE", fill=(186, 192, 204), font=load_font(20, bold=True))
    cov.save(cover_path)

    bpy.data.objects.remove(backdrop, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "fixie_parts_master.blend"))
    print(f"[FixiePack] === DONE! 12 items, cover: {cover_path} ===")


if __name__ == "__main__":
    main()
