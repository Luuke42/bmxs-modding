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
# Geometry of the Stolen E-Train.
# Published (livebmx.ru / raenshop.ru, see references/README.md): top tube 20.5" (also sold as 20.75"),
# chainstay 13.75", head angle 74.5 deg, Spanish BB, integrated headset, integrated seat clamp,
# non-removable U-brake mounts, 2270 g. Owner's spec sheet (2026-12-14): TT 20.5"/20.75", CS 13.75",
# HA 74.5, SA 71, BB height 11.75", frame height (standover) 8.5" (the last four estimated by the owner).
# The catalog photos are perspective shots, so they are only used
# for tube shapes and the position of details, not for lengths or angles.
# ---------------------------------------------------------------------------------------------
TOP_TUBE_SIZE_IN = 20.75  # the E-Train came in 20.5" and 20.75"; the owner rides the 20.75"
GEOMETRY: Dict[str, float] = {
    "top_tube_effective": TOP_TUBE_SIZE_IN * IN,  # horizontal, head tube top -> seat tube axis
    "head_angle_deg": 74.5,
    "seat_angle_deg": 71.0,
    "seat_tube_length": 8.5 * IN,       # frame height / standover 8.5" (owner's spec), BB center -> top of seat tube
    "head_tube_length": 0.118,
    "head_tube_od": 0.0445,             # integrated 1-1/8" headset
    "ht_top_above_st_top": 0.140,       # real 20" BMX fork crown (~24cm above BB) -> HT center ~30cm above BB -> exact 74.5 deg HA in BMX Streets!
    "chainstay": 13.85 * IN,            # generous 2.40" tire clearance (matches heavensgate 13.9" rear triangle)
    "bb_rise_above_axle": 11.75 * IN - 0.262,  # BB height 11.75" (owner's spec) minus 20 x 2.4" wheel radius
    "top_tube_od": 0.0286,              # at the seat tube; flares towards the head tube (photo)
    "top_tube_od_front": 0.0330,
    "down_tube_od": 0.0381,
    "down_tube_od_front": 0.0430,       # flared down tube / head tube junction (photo)
    "head_tube_flare_od": 0.0500,       # lower head tube widens to the bottom cup (photo)
    "seat_tube_od": 0.0286,             # 25.4 mm seat post
    "chainstay_od": 0.0205,
    "seatstay_od": 0.0160,
    "bb_shell_od": 0.0415,              # Spanish BB shell
    "bb_shell_width": 0.073,
    "hub_spacing": 0.110,
    "dropout_thickness": 0.006,
    "axle_slot_width": 0.0145,          # 14 mm axle
    "clamp_height": 0.030,              # integrated seat clamp collar
    "gusset_thickness": 0.005,
    "s_cutout_height": 0.046,           # height of the S cut through the front of the head tube
    "s_cutout_width": 0.028,            # narrower than the 44.5 mm tube so it stays on the front face
    "s_cutout_center": 0.56,            # along the head tube, 0 = bottom, 1 = top
}

# Version 2 (owner's comparison values, 2026-12-14): TT 21.0" (or 21.3"), CS 13.4"-13.9", HA 74.75,
# SA 71, BB height 11.5", frame height (standover) 9". The axle sits slammed at 13.4"; the dropout slot
# leaves room back to 13.9".
VARIANTS: Dict[str, Dict[str, float]] = {
    "": {},  # version 1: GEOMETRY as above -> stolen_etrain_frame.glb, frame_*_preview.png
    "_v2": {
        "top_tube_effective": 21.0 * IN,  # set to 21.3 * IN for the longer option
        "head_angle_deg": 74.75,
        "seat_angle_deg": 71.0,
        "seat_tube_length": 9.0 * IN,
        "ht_top_above_st_top": 0.130,       # matches heavensgate HT height (~0.356m above BB) -> exact 74.75 deg HA!
        "chainstay": 13.75 * IN,            # clean clearance for 2.40" BMX Streets rear tires (zero clipping!)
        "bb_rise_above_axle": 11.5 * IN - 0.262,
        # Tube sizes measured from the Stolen Sureshot side view (references/ref05_sureshot_side.jpg),
        # scaled by the BB shell and the 120 mm head tube: straight tubes, no flares
        "top_tube_od": 0.0318,        # 1.25"
        "top_tube_od_front": 0.0318,
        "down_tube_od": 0.0350,       # 1.375"
        "down_tube_od_front": 0.0350,
        "seat_tube_od": 0.0286,       # 1.125"
        "chainstay_od": 0.0254,       # 1"
        "seatstay_od": 0.0200,
        "head_tube_flare_od": 0.0470,
    },
}

# Mint / "Tiffany" gloss, sampled from references/ref01_etrain_side_catalog.jpg (sRGB ~141,216,193), linear here
PAINT_RGB = (0.27, 0.69, 0.54)
CUT_RGB = (0.012, 0.012, 0.014)  # inside of the head tube seen through the S cut-out and vent holes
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
    # Curved script S like the real cut-out (Script MT Bold is closest to the owner's photo)
    for name in ("SCRIPTBL.TTF", "segoescb.ttf", "BRUSHSCI.TTF", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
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


def build_frame(g: Dict[str, float] = GEOMETRY) -> Tuple[MeshBuilder, Dict[str, Tuple[float, float, float]]]:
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
    # effective top tube: horizontal from the head tube top to the seat tube axis at that same height
    ht_top_y = st_top[1] + g["ht_top_above_st_top"]
    ht_top = (st_at_y(ht_top_y)[0] + g["top_tube_effective"], ht_top_y)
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

    # the top tube joins the seat tube just below the cast clamp, so the forward-facing ears stay free
    tt_rear = st_at_y(st_top[1] - (g["clamp_height"] + g["top_tube_od"] * 0.5 - 0.004))
    tt_front = ht_at_y(ht_top[1] - 0.023)
    mesh.add_cylinder(v(*tt_rear), v(*tt_front), radius=g["top_tube_od"] * 0.5, segments=20,
                      group_name="frame_top_tube", radius_end=g["top_tube_od_front"] * 0.5)

    dt_front = ht_at_y(ht_bot[1] + 0.025)
    mesh.add_cylinder(v(0.012, 0.008), v(*dt_front), radius=g["down_tube_od"] * 0.5, segments=24,
                      group_name="frame_down_tube", radius_end=g["down_tube_od_front"] * 0.5)
    # flared lower head tube (cone over the lowest 20 %, below the S cut-out)
    ht_mid = (ht_top[0] + ht_down[0] * g["head_tube_length"] * 0.80, ht_top[1] + ht_down[1] * g["head_tube_length"] * 0.80)
    mesh.add_cylinder(v(*ht_mid), v(*ht_bot), radius=g["head_tube_od"] * 0.5, segments=28,
                      group_name="frame_head_tube", radius_end=g["head_tube_flare_od"] * 0.5)

    # small gusset on top of the top tube / head tube junction (photo)
    tt_dir = (tt_front[0] - tt_rear[0], tt_front[1] - tt_rear[1])
    tt_len = math.hypot(*tt_dir)
    tt_u = (tt_dir[0] / tt_len, tt_dir[1] / tt_len)
    tt_n = (-tt_u[1], tt_u[0])  # up, perpendicular to the top tube
    r_front = g["top_tube_od_front"] * 0.5
    gp0 = (tt_front[0] - tt_u[0] * 0.050 + tt_n[0] * r_front * 0.6, tt_front[1] - tt_u[1] * 0.050 + tt_n[1] * r_front * 0.6)
    gp1 = ht_at_y(ht_top[1] - 0.006)
    gp2 = ht_at_y(tt_front[1])
    img, _, gz0, gy0 = polygon_mask([gp0, (gp1[0] - 0.008, gp1[1]), gp2], PLATE_RES)
    add_masked_plate(mesh, np.array(img) > 127, gz0, gy0, PLATE_RES, 0.0, 0.006, "frame_tt_gusset")

    # three cable guide tabs under the top tube (photo: about 22 %, 43 % and 66 % from the seat tube)
    for f in (0.22, 0.43, 0.66):
        rr = g["top_tube_od"] * 0.5 + (g["top_tube_od_front"] - g["top_tube_od"]) * 0.5 * f
        c = (tt_rear[0] + tt_dir[0] * f - tt_n[0] * (rr + 0.004), tt_rear[1] + tt_dir[1] * f - tt_n[1] * (rr + 0.004))
        mesh.add_box((0.0, c[1], c[0]), (0.004, 0.010, 0.007), group_name="frame_cable_guides")

    tube(mesh, v(0.0, 0.0), v(*st_top), g["seat_tube_od"], "frame_seat_tube")

    # Bottom bracket shell (along X)
    hw = g["bb_shell_width"] * 0.5
    tube(mesh, (-hw, 0.0, 0.0), (hw, 0.0, 0.0), g["bb_shell_od"], "frame_bb_shell", 28)

    # --- Rear triangle (S-bend flared stays for generous 2.40" BMX tire clearance — ZERO clipping!) ---
    drop_x = g["hub_spacing"] * 0.5 + g["dropout_thickness"] * 0.5
    for sx in (-1.0, 1.0):
        # 2-segment flared chainstay: widens rapidly to X=±0.047m well ahead of the tire sidewall (z = -0.075m)
        cs_front = (sx * (hw - 0.008), -0.004, -0.016)
        cs_bend  = (sx * 0.047, axle[1] * 0.22 - 0.002, -0.072)
        cs_rear  = (sx * (drop_x - 0.002), axle[1] + 0.004, axle[0] + 0.020)
        tube(mesh, cs_front, cs_bend, g["chainstay_od"], "frame_chainstay")
        tube(mesh, cs_bend, cs_rear, g["chainstay_od"], "frame_chainstay")

        # 2-segment flared wishbone seatstay: widens to X=±0.048m at tire crown height so fat 2.40" tires never clip!
        ss_top_zy = st_at_y(st_top[1] - 0.036)
        ss_top  = (sx * 0.013, ss_top_zy[1], ss_top_zy[0] - 0.006)
        ss_bend = (sx * 0.048, ss_top_zy[1] * 0.78 + axle[1] * 0.22, ss_top_zy[0] - 0.052)
        ss_rear = (sx * (drop_x - 0.002), axle[1] + 0.022, axle[0] + 0.014)
        tube(mesh, ss_top, ss_bend, g["seatstay_od"], "frame_seatstay")
        tube(mesh, ss_bend, ss_rear, g["seatstay_od"], "frame_seatstay")
        # non-removable U-brake post on the outer flared section (well clear of the tire!)
        f = 0.26
        bp = [ss_bend[i] + (ss_rear[i] - ss_bend[i]) * f for i in range(3)]
        sd = (ss_rear[2] - ss_bend[2], ss_rear[1] - ss_bend[1])
        sl = math.hypot(*sd)
        inward = (sd[1] / sl, -sd[0] / sl)
        if inward[1] > 0:
            inward = (-inward[0], -inward[1])
        b0 = (bp[0], bp[1] + inward[1] * 0.004, bp[2] + inward[0] * 0.004)
        b1 = (bp[0], bp[1] + inward[1] * 0.016, bp[2] + inward[0] * 0.016)
        mesh.add_cylinder(b0, b1, radius=0.0042, segments=12, group_name="frame_brake_mounts")

    # Dropouts: 6 mm plates with an open horizontal axle slot (real through-cut)
    az, ay = axle
    drop_poly = [
        (az - 0.024, ay - 0.016), (az + 0.030, ay - 0.020), (az + 0.040, ay + 0.004),
        (az + 0.030, ay + 0.034), (az + 0.004, ay + 0.036), (az - 0.022, ay + 0.016),
    ]
    img, d, z0, y0 = polygon_mask(drop_poly, PLATE_RES)
    sw = g["axle_slot_width"]
    # closed (front) end of the slot = slammed axle position; the slot opens to the rear (> 13 mm travel)
    slot = [(az - 0.040, ay - sw / 2), (az, ay - sw / 2), (az, ay + sw / 2), (az - 0.040, ay + sw / 2)]
    d.polygon([((z - z0) / PLATE_RES, (y - y0) / PLATE_RES) for z, y in slot], fill=0)
    r_px = sw / 2 / PLATE_RES
    cz, cy = (az - z0) / PLATE_RES, (ay - y0) / PLATE_RES
    d.ellipse([cz - r_px, cy - r_px, cz + r_px, cy + r_px], fill=0)
    drop_mask = np.array(img) > 127
    for sx in (-1.0, 1.0):
        add_masked_plate(mesh, drop_mask, z0, y0, PLATE_RES, sx * drop_x, g["dropout_thickness"], "frame_dropout")

    # --- Reversed integrated seat clamp, investment cast: one-piece collar that blends into the seat
    # tube, with ears/slot/bolt facing FORWARD ---
    u = st_dir
    fwd = (u[1], -u[0])  # perpendicular to the seat tube, pointing forward
    c_top = st_top
    c_bot = (st_top[0] - u[0] * g["clamp_height"], st_top[1] - u[1] * g["clamp_height"])
    collar_od = g["seat_tube_od"] + 0.0055
    tube(mesh, v(*c_bot), v(*c_top), collar_od, "frame_seat_clamp_collar", 24)
    # cast transition: smooth taper from the seat tube up into the collar
    t_bot = (c_bot[0] - u[0] * 0.016, c_bot[1] - u[1] * 0.016)
    mesh.add_cylinder(v(*t_bot), v(*c_bot), radius=g["seat_tube_od"] * 0.5, segments=24,
                      group_name="frame_seat_clamp_collar", radius_end=collar_od * 0.5)
    # rounded top lip of the casting
    lip = (c_top[0] + u[0] * 0.002, c_top[1] + u[1] * 0.002)
    mesh.add_cylinder(v(*c_top), v(*lip), radius=collar_od * 0.5, segments=24,
                      group_name="frame_seat_clamp_collar", radius_end=collar_od * 0.5 - 0.0015)
    mid = ((c_top[0] + c_bot[0]) * 0.5, (c_top[1] + c_bot[1]) * 0.5)
    ear_off = (g["seat_tube_od"] + 0.0055) * 0.5 + 0.005
    ear_c = (mid[0] + fwd[0] * ear_off, mid[1] + fwd[1] * ear_off)
    for sx in (-1.0, 1.0):
        mesh.add_box((sx * 0.0052, ear_c[1], ear_c[0]), (0.0062, 0.020, 0.012), rot_y_deg=0.0, group_name="frame_seat_clamp_ears")
        # cast web joining each ear to the collar (no welded tab look)
        web_c = (mid[0] + fwd[0] * (ear_off - 0.006), mid[1] + fwd[1] * (ear_off - 0.006))
        mesh.add_box((sx * 0.0052, web_c[1], web_c[0]), (0.0062, 0.024, 0.010), rot_y_deg=0.0, group_name="frame_seat_clamp_ears")
    bolt_c = (ear_c[0] + fwd[0] * 0.001, ear_c[1] + fwd[1] * 0.001)
    mesh.add_cylinder((-0.013, bolt_c[1], bolt_c[0]), (0.013, bolt_c[1], bolt_c[0]), radius=0.003, segments=10, group_name="clamp_bolt_steel")
    mesh.add_cylinder((0.008, bolt_c[1], bolt_c[0]), (0.013, bolt_c[1], bolt_c[0]), radius=0.0052, segments=6, group_name="clamp_bolt_steel")
    mesh.add_cylinder((-0.013, bolt_c[1], bolt_c[0]), (-0.0085, bolt_c[1], bolt_c[0]), radius=0.0055, segments=6, group_name="clamp_bolt_steel")

    # --- "S" cut through the FRONT of the head tube + two vent holes above it ---
    # From the owner's photo (references/ref02_etrain_owner_photo.jpg): there is no gusset plate; the S
    # sits on the front face of the head tube and reads when looking at the bike head-on. Modelled as a
    # dark inlay that follows the tube surface, so it reads as a through-cut in game without booleans.
    axis = (-ht_down[0], -ht_down[1])          # (z, y), pointing up the steering axis
    perp = (axis[1], -axis[0])                 # (z, y), forward, perpendicular to the axis
    r_ht = g["head_tube_od"] * 0.5
    frac = g["s_cutout_center"]
    centre = (ht_bot[0] + axis[0] * g["head_tube_length"] * frac, ht_bot[1] + axis[1] * g["head_tube_length"] * frac)

    def ht_local_to_world(xl: float, al: float, bl: float):
        return (xl, centre[1] + axis[1] * al + perp[1] * bl, centre[0] + axis[0] * al + perp[0] * bl)

    def add_local_box(x0: float, x1: float, a0: float, a1: float, b0: float, b1: float, group: str) -> None:
        start = mesh.begin_group(group)
        corners = {}
        for ix, xx in enumerate((x0, x1)):
            for ia, aa in enumerate((a0, a1)):
                for ib, bb in enumerate((b0, b1)):
                    corners[(ix, ia, ib)] = ht_local_to_world(xx, aa, bb)
        faces = [  # (fixed axis, value index, normal in local (x, a, b))
            ((0, 1), (1, 0, 0)), ((0, 0), (-1, 0, 0)), ((1, 1), (0, 1, 0)),
            ((1, 0), (0, -1, 0)), ((2, 1), (0, 0, 1)), ((2, 0), (0, 0, -1)),
        ]
        for (ax, val), nl in faces:
            n_world = (nl[0], axis[1] * nl[1] + perp[1] * nl[2], axis[0] * nl[1] + perp[0] * nl[2])
            others = [k for k in range(3) if k != ax]
            quad = [(0, 0), (1, 0), (1, 1), (0, 1)]
            idx = []
            for q in quad:
                key = [0, 0, 0]
                key[ax] = val
                key[others[0]], key[others[1]] = q
                idx.append(mesh.add_vertex(corners[tuple(key)], n_world))
            p0, p1, p2 = (np.array(mesh.positions[i]) for i in idx[:3])
            if np.dot(np.cross(p1 - p0, p2 - p0), np.array(n_world)) < 0:
                idx.reverse()
            mesh.add_quad(*idx)
        mesh.end_group(group, start)

    res = 0.0005
    h_px = int(g["s_cutout_height"] / res)
    glyph = s_glyph(h_px)
    # keep the script glyph's own proportions, only limit the width to the front face of the tube
    w_px = min(glyph.width, int(g["s_cutout_width"] / res))
    glyph = glyph.resize((w_px, h_px), Image.LANCZOS)
    gmask = np.array(glyph) > 110
    gh, gw = gmask.shape
    max_seg = 4  # px per box across the tube, keeps the inlay tight to the curved surface
    # Looking at the head tube from the front (camera looking backwards, up = steering axis) the viewer's
    # right is +X, so glyph columns map to +X and the S reads correctly head-on.
    for r in range(gh):
        a1 = (gh / 2 - r) * res  # image row 0 = top of the S
        a0 = a1 - res
        c = 0
        while c < gw:
            if not gmask[r, c]:
                c += 1
                continue
            c0 = c
            while c < gw and gmask[r, c] and c - c0 < max_seg:
                c += 1
            x0 = (c0 - gw / 2) * res
            x1 = (c - gw / 2) * res
            xmax = max(abs(x0), abs(x1))
            b_out = math.sqrt(max(r_ht * r_ht - xmax * xmax, 0.0)) + 0.0004
            add_local_box(x0, x1, a0, a1, r_ht * 0.55, b_out, "frame_s_cutout_dark")
    # two small vent holes above the S on the front face
    for k in range(2):
        al = g["head_tube_length"] * (0.86 - frac) - k * 0.008
        h_in = ht_local_to_world(0.0, al, r_ht * 0.6)
        h_out = ht_local_to_world(0.0, al, r_ht + 0.0004)
        mesh.add_cylinder(h_in, h_out, radius=0.0019, segments=10, group_name="frame_s_cutout_dark")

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
    """Orthographic side view from -X (forward to the right), painter-sorted so the near side is on top."""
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
    for ti in np.argsort(-depth):  # view from -X (drive side): +Z (forward) is to the right
        a, b, c = I[ti]
        n = N[a] + N[b] + N[c]
        shade = 0.45 + 0.55 * max(0.0, float(np.dot(n / (np.linalg.norm(n) + 1e-9), np.array([-0.55, 0.55, 0.62]))))
        grp = str(group_of[ti])
        col = (150, 156, 165) if "bolt" in grp else ((14, 14, 16) if "cutout_dark" in grp else (118, 180, 160))
        col = tuple(int(min(255, ch * shade + 30 * shade)) for ch in col)
        d.polygon([to_px(P[k][2], P[k][1]) for k in (a, b, c)], fill=col)
    # wheels (20" x 2.4") for scale
    for key in ("rear_axle",):
        _, y, z = points[key]
        r = 0.262 * S
        x0, y0 = to_px(z, y)
        d.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], outline=(160, 160, 170), width=2)
    d.text((20, 20), "Stolen E-Train style frame - side view (from -X), wheel circle = 20 x 2.4", fill=(30, 30, 30))
    img.save(path)



def render_front_preview(mesh: MeshBuilder, points, path: str) -> None:
    """Head-on view of the head tube (camera looking backwards along the head tube normal, up = steering axis)."""
    _, ty, tz = points["head_tube_top"]
    _, by, bz = points["head_tube_bottom"]
    axis = np.array([0.0, ty - by, tz - bz])
    axis /= np.linalg.norm(axis)
    fwd = np.array([0.0, -axis[2], axis[1]])  # perpendicular to the axis, pointing forward (+Z)
    if fwd[2] < 0:
        fwd = -fwd
    centre = np.array([0.0, (ty + by) / 2, (tz + bz) / 2])
    W, H, S = 600, 800, 5000.0
    img = Image.new("RGB", (W, H), (236, 238, 242))
    d = ImageDraw.Draw(img)
    P = np.array(mesh.positions) - centre
    N = np.array(mesh.normals)
    I = np.array(mesh.indices).reshape(-1, 3)
    group_of = np.empty(len(I), dtype=object)
    for name, start, count in mesh.groups:
        group_of[start // 3:(start + count) // 3] = name
    px = W / 2 + P[:, 0] * S
    py = H / 2 - (P @ axis) * S
    depth = (P @ fwd)[I].mean(axis=1)
    light = np.array([0.35, 0.55, 0.0]) + fwd * 0.75
    light /= np.linalg.norm(light)
    for ti in np.argsort(depth):
        a, b, c = I[ti]
        if max(abs(px[a] - W / 2), abs(py[a] - H / 2)) > W:
            continue
        n = N[a] + N[b] + N[c]
        shade = 0.40 + 0.60 * max(0.0, float(np.dot(n / (np.linalg.norm(n) + 1e-9), light)))
        grp = str(group_of[ti])
        col = (150, 156, 165) if "bolt" in grp else ((14, 14, 16) if "cutout_dark" in grp else (118, 180, 160))
        col = tuple(int(min(255, ch * shade + 30 * shade)) for ch in col)
        d.polygon([(px[k], py[k]) for k in (a, b, c)], fill=col)
    d.text((12, 12), "Head tube, front view (looking backwards)", fill=(30, 30, 30))
    img.save(path)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(here, "output")
    os.makedirs(out_dir, exist_ok=True)
    generate_textures(out_dir)
    for suffix, overrides in VARIANTS.items():
        g = dict(GEOMETRY)
        g.update(overrides)
        mesh, points = build_frame(g)
        mesh.export_obj(os.path.join(out_dir, f"stolen_etrain_frame{suffix}.obj"))
        mats = {}
        for name, _, _ in mesh.groups:
            if "bolt" in name:
                mats[name] = ((0.62, 0.63, 0.65, 1.0), 0.9, 0.35)
            elif "cutout_dark" in name:
                mats[name] = ((*CUT_RGB, 1.0), 0.0, 0.8)
            else:
                mats[name] = ((*PAINT_RGB, 1.0), 0.15, 0.22)
        mesh.export_glb(os.path.join(out_dir, f"stolen_etrain_frame{suffix}.glb"), group_materials=mats)
        render_side_preview(mesh, points, os.path.join(out_dir, f"frame_side_preview{suffix}.png"))
        render_front_preview(mesh, points, os.path.join(out_dir, f"frame_front_preview{suffix}.png"))
        print(f"[Frame{suffix or ' v1'}] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris")
        for k, p in points.items():
            print(f"  {k:16s} z={p[2]:+.3f} y={p[1]:+.3f}")


if __name__ == "__main__":
    main()
