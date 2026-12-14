"""Parametric 3D BMX frame in the style of the Stolen Bikes "E-Train" (street frame).

Special features requested by the owner:
  * reversed integrated seat clamp: slot, clamp ears and bolt face FORWARD (+Z) instead of backwards
  * "S" cut-out in the front: a gusset plate between top tube, down tube and head tube with a
    through-going S-shaped hole

All dimensions live in GEOMETRY below (meters / degrees) so they can be tuned against photos.

Coordinates (meters): origin = bottom bracket center, +Y up, +Z forward (towards the head tube),
X = lateral (frame is symmetric in X).

Outputs (output/):
  - stolen_etrain_frame.obj / .glb   (groups: frame_*, clamp_bolt_*)
  - frame_albedo.png, frame_normal.png, frame_hdrp_maskmap.png  (paint, 1024 px)
  - frame_side_preview.png           (orthographic side view for checking proportions)
"""

from __future__ import annotations

import math
import os
import sys
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))

from mesh_utils import MeshBuilder, height_to_normal, pack_hdrp_mask_map  # noqa: E402

IN = 0.0254

# ---------------------------------------------------------------------------------------------
# Geometry (typical modern street frame; tune against photos of the real frame)
# ---------------------------------------------------------------------------------------------
GEOMETRY: Dict[str, float] = {
    "top_tube_effective": 20.75 * IN,   # horizontal, head tube top -> seat tube axis
    "head_angle_deg": 75.5,
    "seat_angle_deg": 71.0,
    "seat_tube_length": 9.0 * IN,       # BB center -> top of seat tube
    "head_tube_length": 0.120,
    "head_tube_od": 0.0445,             # integrated 1-1/8" headset
    "ht_top_above_st_top": 0.035,       # top tube rises slightly towards the head tube
    "chainstay": 13.0 * IN,             # slammed
    "bb_rise_above_axle": 0.033,        # BB height ~11.6" with 20" x 2.4" tyres
    "top_tube_od": 0.0286,
    "down_tube_od": 0.0381,
    "seat_tube_od": 0.0286,             # 25.4 mm seat post
    "chainstay_od": 0.0205,
    "seatstay_od": 0.0160,
    "bb_shell_od": 0.0415,              # Mid BB
    "bb_shell_width": 0.073,
    "hub_spacing": 0.110,
    "dropout_thickness": 0.006,
    "axle_slot_width": 0.0145,          # 14 mm axle
    "clamp_height": 0.030,              # integrated seat clamp collar
    "gusset_thickness": 0.005,
    "s_cutout_height": 0.030,           # height of the S hole
}

PAINT_RGB = (0.035, 0.035, 0.04)  # gloss black placeholder until the real colour is known
PLATE_RES = 0.0006                # 0.6 mm raster for plates with holes (dropouts, S gusset)


def v(z: float, y: float, x: float = 0.0) -> Tuple[float, float, float]:
    return (x, y, z)


def tube(mesh: MeshBuilder, p0, p1, od: float, group: str, seg: int = 20) -> None:
    mesh.add_cylinder(p0, p1, radius=od * 0.5, segments=seg, group_name=group)


def add_masked_plate(
    mesh: MeshBuilder,
    mask: np.ndarray,
    z0: float,
    y0: float,
    res: float,
    x_center: float,
    thickness: float,
    group: str,
) -> None:
    """Extrude a 2D boolean mask (rows = +Y, cols = +Z, row 0 at y0) along X.
    Runs of solid pixels are merged greedily into boxes, so holes become real through-cuts."""
    h, w = mask.shape
    open_runs: Dict[Tuple[int, int], int] = {}  # (c0, c1) -> start row
    boxes: List[Tuple[int, int, int, int]] = []

    def row_runs(r: int) -> List[Tuple[int, int]]:
        runs, c = [], 0
        row = mask[r]
        while c < w:
            if row[c]:
                c0 = c
                while c < w and row[c]:
                    c += 1
                runs.append((c0, c))
            else:
                c += 1
        return runs

    for r in range(h + 1):
        cur = set(row_runs(r)) if r < h else set()
        for key in list(open_runs):
            if key not in cur:
                boxes.append((open_runs.pop(key), r, key[0], key[1]))
        for key in cur:
            open_runs.setdefault(key, r)

    for r0, r1, c0, c1 in boxes:
        zc = z0 + (c0 + c1) * 0.5 * res
        yc = y0 + (r0 + r1) * 0.5 * res
        mesh.add_box((x_center, yc, zc), (thickness, (r1 - r0) * res, (c1 - c0) * res), group_name=group)


def polygon_mask(poly_zy: List[Tuple[float, float]], res: float, pad: float = 0.002):
    zs = [p[0] for p in poly_zy]
    ys = [p[1] for p in poly_zy]
    z0, y0 = min(zs) - pad, min(ys) - pad
    w = int(math.ceil((max(zs) - z0 + pad) / res))
    h = int(math.ceil((max(ys) - y0 + pad) / res))
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    d.polygon([((z - z0) / res, (y - y0) / res) for z, y in poly_zy], fill=255)
    return img, d, z0, y0


def s_glyph(height_px: int) -> Image.Image:
    """Bold 'S' glyph as an L-mode mask (white = cut)."""
    for name in ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(name, int(height_px * 1.35))
            break
        except OSError:
            font = None
    if font is None:
        font = ImageFont.load_default()
    tmp = Image.new("L", (height_px * 3, height_px * 3), 0)
    ImageDraw.Draw(tmp).text((height_px * 0.5, height_px * 0.2), "S", fill=255, font=font)
    bbox = tmp.getbbox() or (0, 0, 1, 1)
    glyph = tmp.crop(bbox)
    scale = height_px / max(1, glyph.height)
    return glyph.resize((max(1, int(glyph.width * scale)), height_px), Image.LANCZOS)


def build_frame() -> Tuple[MeshBuilder, Dict[str, Tuple[float, float, float]]]:
    g = GEOMETRY
    mesh = MeshBuilder("StolenETrainFrame")
    sa = math.radians(g["seat_angle_deg"])
    ha = math.radians(g["head_angle_deg"])

    # Seat tube axis (from BB, leaning back)
    st_dir = (-math.cos(sa), math.sin(sa))  # (z, y)

    def st_at_y(y: float) -> Tuple[float, float]:
        t = y / st_dir[1]
        return (t * st_dir[0], y)

    st_top = (st_dir[0] * g["seat_tube_length"], st_dir[1] * g["seat_tube_length"])

    # Head tube axis
    ht_top = (st_top[0] + g["top_tube_effective"], st_top[1] + g["ht_top_above_st_top"])
    ht_down = (math.cos(ha), -math.sin(ha))  # moving down the steering axis goes forward
    ht_bot = (ht_top[0] + ht_down[0] * g["head_tube_length"], ht_top[1] + ht_down[1] * g["head_tube_length"])

    def ht_at_y(y: float) -> Tuple[float, float]:
        s = (ht_top[1] - y) / -ht_down[1]
        return (ht_top[0] + ht_down[0] * s, y)

    # Rear axle
    cs = g["chainstay"]
    rise = g["bb_rise_above_axle"]
    axle = (-math.sqrt(cs * cs - rise * rise), -rise)

    # --- Main tubes ---
    tube(mesh, v(*ht_top), v(*ht_bot), g["head_tube_od"], "frame_head_tube", 28)
    for end, sgn in ((ht_top, 1.0), (ht_bot, -1.0)):  # headset cup lips
        a = v(end[0], end[1])
        b = v(end[0] - ht_down[0] * 0.004 * sgn, end[1] - ht_down[1] * 0.004 * sgn)
        tube(mesh, a, b, g["head_tube_od"] + 0.003, "frame_head_tube", 28)

    tt_rear = st_at_y(st_top[1] - 0.013)
    tt_front = ht_at_y(ht_top[1] - 0.023)
    tube(mesh, v(*tt_rear), v(*tt_front), g["top_tube_od"], "frame_top_tube")

    dt_front = ht_at_y(ht_bot[1] + 0.025)
    tube(mesh, v(0.012, 0.008), v(*dt_front), g["down_tube_od"], "frame_down_tube", 24)

    tube(mesh, v(0.0, 0.0), v(*st_top), g["seat_tube_od"], "frame_seat_tube")

    # Bottom bracket shell (along X)
    hw = g["bb_shell_width"] * 0.5
    tube(mesh, (-hw, 0.0, 0.0), (hw, 0.0, 0.0), g["bb_shell_od"], "frame_bb_shell", 28)

    # --- Rear triangle ---
    drop_x = g["hub_spacing"] * 0.5 + g["dropout_thickness"] * 0.5
    for sx in (-1.0, 1.0):
        cs_front = (sx * (hw - 0.008), -0.004, -0.018)
        cs_rear = (sx * (drop_x - 0.002), axle[1] + 0.004, axle[0] + 0.020)
        tube(mesh, cs_front, cs_rear, g["chainstay_od"], "frame_chainstay")
        ss_top_zy = st_at_y(st_top[1] - 0.040)
        ss_top = (sx * 0.011, ss_top_zy[1], ss_top_zy[0] - 0.006)
        ss_rear = (sx * (drop_x - 0.002), axle[1] + 0.022, axle[0] + 0.014)
        tube(mesh, ss_top, ss_rear, g["seatstay_od"], "frame_seatstay")

    # Dropouts: 6 mm plates with an open horizontal axle slot (real through-cut)
    az, ay = axle
    drop_poly = [
        (az - 0.024, ay - 0.016), (az + 0.030, ay - 0.020), (az + 0.040, ay + 0.004),
        (az + 0.030, ay + 0.034), (az + 0.004, ay + 0.036), (az - 0.022, ay + 0.016),
    ]
    img, d, z0, y0 = polygon_mask(drop_poly, PLATE_RES)
    sw = g["axle_slot_width"]
    slot = [(az - 0.040, ay - sw / 2), (az + 0.006, ay - sw / 2), (az + 0.006, ay + sw / 2), (az - 0.040, ay + sw / 2)]
    d.polygon([((z - z0) / PLATE_RES, (y - y0) / PLATE_RES) for z, y in slot], fill=0)
    r_px = sw / 2 / PLATE_RES
    cz, cy = (az + 0.006 - z0) / PLATE_RES, (ay - y0) / PLATE_RES
    d.ellipse([cz - r_px, cy - r_px, cz + r_px, cy + r_px], fill=0)
    drop_mask = np.array(img) > 127
    for sx in (-1.0, 1.0):
        add_masked_plate(mesh, drop_mask, z0, y0, PLATE_RES, sx * drop_x, g["dropout_thickness"], "frame_dropout")

    # --- Reversed integrated seat clamp: collar + ears/slot/bolt facing FORWARD ---
    u = st_dir
    fwd = (u[1], -u[0])  # perpendicular to the seat tube, pointing forward
    c_top = st_top
    c_bot = (st_top[0] - u[0] * g["clamp_height"], st_top[1] - u[1] * g["clamp_height"])
    tube(mesh, v(*c_bot), v(*c_top), g["seat_tube_od"] + 0.0055, "frame_seat_clamp_collar", 24)
    mid = ((c_top[0] + c_bot[0]) * 0.5, (c_top[1] + c_bot[1]) * 0.5)
    ear_off = (g["seat_tube_od"] + 0.0055) * 0.5 + 0.005
    ear_c = (mid[0] + fwd[0] * ear_off, mid[1] + fwd[1] * ear_off)
    for sx in (-1.0, 1.0):
        mesh.add_box((sx * 0.0052, ear_c[1], ear_c[0]), (0.0062, 0.020, 0.012), rot_y_deg=0.0, group_name="frame_seat_clamp_ears")
    bolt_c = (ear_c[0] + fwd[0] * 0.001, ear_c[1] + fwd[1] * 0.001)
    mesh.add_cylinder((-0.013, bolt_c[1], bolt_c[0]), (0.013, bolt_c[1], bolt_c[0]), radius=0.003, segments=10, group_name="clamp_bolt_steel")
    mesh.add_cylinder((0.008, bolt_c[1], bolt_c[0]), (0.013, bolt_c[1], bolt_c[0]), radius=0.0052, segments=6, group_name="clamp_bolt_steel")
    mesh.add_cylinder((-0.013, bolt_c[1], bolt_c[0]), (-0.0085, bolt_c[1], bolt_c[0]), radius=0.0055, segments=6, group_name="clamp_bolt_steel")

    # --- Front gusset with "S" cut-out between top tube, down tube and head tube ---
    def along(p0, p1, dist):
        dz, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dz, dy)
        return (p1[0] - dz / L * dist, p1[1] - dy / L * dist)

    gl = 0.085  # gusset length back from the head tube
    tt_r = g["top_tube_od"] * 0.5
    dt_r = g["down_tube_od"] * 0.5
    tt_a = along(tt_rear, tt_front, 0.0)
    tt_b = along(tt_rear, tt_front, gl)
    dt_a = along((0.012, 0.008), dt_front, 0.0)
    dt_b = along((0.012, 0.008), dt_front, gl)
    gusset = [
        (tt_a[0] - 0.006, tt_a[1] - tt_r * 0.4),
        (tt_b[0], tt_b[1] - tt_r * 0.4),
        (dt_b[0], dt_b[1] + dt_r * 0.4),
        (dt_a[0] - 0.006, dt_a[1] + dt_r * 0.4),
    ]
    img, d, z0, y0 = polygon_mask(gusset, PLATE_RES)
    hole_h = int(g["s_cutout_height"] / PLATE_RES)
    glyph = s_glyph(hole_h)
    gc_z = sum(p[0] for p in gusset) / 4 + 0.006
    gc_y = sum(p[1] for p in gusset) / 4
    # PIL rows grow downwards = +Y here, so flip the glyph vertically to read correctly from the side
    glyph = glyph.transpose(Image.FLIP_TOP_BOTTOM)
    px = int((gc_z - z0) / PLATE_RES - glyph.width / 2)
    py = int((gc_y - y0) / PLATE_RES - glyph.height / 2)
    img.paste(0, (px, py), glyph)
    gusset_mask = np.array(img) > 127
    add_masked_plate(mesh, gusset_mask, z0, y0, PLATE_RES, 0.0, g["gusset_thickness"], "frame_gusset_s_cutout")

    points = {"bb": (0.0, 0.0, 0.0), "rear_axle": (0.0, axle[1], axle[0]), "head_tube_top": (0.0, ht_top[1], ht_top[0]),
              "head_tube_bottom": (0.0, ht_bot[1], ht_bot[0]), "seat_tube_top": (0.0, st_top[1], st_top[0])}
    return mesh, points


def generate_textures(out_dir: str, size: int = 1024) -> None:
    rng = np.random.default_rng(42)
    base = np.array(PAINT_RGB, dtype=np.float32)
    noise = rng.normal(0.0, 0.012, (size, size, 1)).astype(np.float32)
    albedo = np.clip(base[None, None, :] + noise, 0.0, 1.0) ** (1 / 2.2)
    Image.fromarray((albedo * 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "frame_albedo.png"))
    height = rng.normal(0.0, 1.0, (size, size)).astype(np.float32)
    height = (height - height.min()) / (height.max() - height.min()) * 0.08
    height_to_normal(height, strength=1.5).save(os.path.join(out_dir, "frame_normal.png"))
    ones = np.ones((size, size), np.float32)
    pack_hdrp_mask_map(ones * 0.15, ones, ones * 0.0, ones * 0.22).save(os.path.join(out_dir, "frame_hdrp_maskmap.png"))


def render_side_preview(mesh: MeshBuilder, points, path: str) -> None:
    """Orthographic side view (from +X), painter-sorted by X so the near side is on top."""
    W, H, S = 1400, 800, 1500.0
    img = Image.new("RGB", (W, H), (236, 238, 242))
    d = ImageDraw.Draw(img)
    P = np.array(mesh.positions)
    N = np.array(mesh.normals)
    I = np.array(mesh.indices).reshape(-1, 3)
    cz, cy = 0.05, 0.08

    def to_px(z: float, y: float) -> Tuple[float, float]:
        return (W * 0.5 + (z - cz) * S, H * 0.5 - (y - cy) * S)

    group_of = np.empty(len(I), dtype=object)
    for name, start, count in mesh.groups:
        group_of[start // 3:(start + count) // 3] = name
    depth = P[I].mean(axis=1)[:, 0]
    for ti in np.argsort(depth):
        a, b, c = I[ti]
        n = N[a] + N[b] + N[c]
        shade = 0.45 + 0.55 * max(0.0, float(np.dot(n / (np.linalg.norm(n) + 1e-9), np.array([0.55, 0.55, 0.62]))))
        col = (150, 156, 165) if "bolt" in str(group_of[ti]) else (40, 42, 48)
        col = tuple(int(min(255, ch * shade + 30 * shade)) for ch in col)
        d.polygon([to_px(P[k][2], P[k][1]) for k in (a, b, c)], fill=col)
    # wheels (20" x 2.4") for scale
    for key in ("rear_axle",):
        _, y, z = points[key]
        r = 0.262 * S
        x0, y0 = to_px(z, y)
        d.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], outline=(160, 160, 170), width=2)
    d.text((20, 20), "Stolen E-Train style frame - side view (from +X), wheel circle = 20 x 2.4", fill=(30, 30, 30))
    img.save(path)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(here, "output")
    os.makedirs(out_dir, exist_ok=True)
    mesh, points = build_frame()
    mesh.export_obj(os.path.join(out_dir, "stolen_etrain_frame.obj"))
    mats = {}
    for name, _, _ in mesh.groups:
        if "bolt" in name:
            mats[name] = ((0.62, 0.63, 0.65, 1.0), 0.9, 0.35)
        else:
            mats[name] = ((*PAINT_RGB, 1.0), 0.15, 0.22)
    mesh.export_glb(os.path.join(out_dir, "stolen_etrain_frame.glb"), group_materials=mats)
    generate_textures(out_dir)
    render_side_preview(mesh, points, os.path.join(out_dir, "frame_side_preview.png"))
    print(f"[Frame] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris -> {out_dir}")
    for k, p in points.items():
        print(f"  {k:16s} z={p[2]:+.3f} y={p[1]:+.3f}")


if __name__ == "__main__":
    main()
