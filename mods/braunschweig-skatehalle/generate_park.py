"""Generator for Skatehalle Braunschweig ("Why'O'Land" / SC Walhalla e.V.) -- Indoor BMX Streets Custom Map.

Faithfully models the ~1,800 m2 indoor skate & BMX hall at Boecklerstrasse 30, 38102 Braunschweig
based on real SC Walhalla reference photography (2017-2026):
  - 48.0 x 36.0 m industrial hall (55.2 x 41.4 m at 1.15x BMX Streets flow scale)
  - Scuffed dark charcoal industrial concrete floor with faded yellow warehouse lane stripes
  - Whitewashed masonry perimeter walls with dark lower dado, blue-grey I-beam pilasters & terracotta-red crane rails
  - Pitched corrugated steel roof with open daylight skylight strips & ochre-yellow steel lattice roof trusses
  - Signature North "Endless Quarter" (2.20 m -> 2.75 m C1 waterfall -> 3.60 m vert extension) linking NW & NE curved corner bowls
  - East 2.80 m speed roll-in, 2.65 m big BMX quarter with 3.45 m subbox, and SE bank-to-wallride
  - Central BMX Jumpbox with 90-deg transfer hip, 1.55 m spine, and Twin-Hubba Funbox Pyramid with A-frame rail
  - West 8.2 m wide wooden Miniramp with 2.25 m extension & 1.65 m spine transfer into NW bowl
  - South Street Plaza (two-tier manual pad, 5 m flatbar, Euro-gap/4-stair/down-rail, street bank & quarter)
  - Authentic SC Walhalla Cafeteria booth, Skateboard-Deck Mezzanine Gallery, and Concert/DJ Stage

Guarantees:
  - 100% closed convex solids (verified signed_volume > 0, normal_agree >= 0.999)
  - 20-segment smooth curved transitions + smooth_curved_normals(38.0)
  - Exact world-space grind_splines.json verified to < 1 cm accuracy against rideable geometry
  - X-mirrored OBJ export for Unity (Unity negates X on import -> Unity world == layout coordinates)
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))

_spec_s = importlib.util.spec_from_file_location(
    "silberhoehe_gen",
    os.path.join(HERE, "..", "silberhoehe-skatepark", "generate_park.py"),
)
sg = importlib.util.module_from_spec(_spec_s)
_spec_s.loader.exec_module(sg)

_spec_t = importlib.util.spec_from_file_location(
    "troyes_gen",
    os.path.join(HERE, "..", "troyes-bowl-2014", "generate_park.py"),
)
tg = importlib.util.module_from_spec(_spec_t)
_spec_t.loader.exec_module(tg)

MeshBuilder = sg.MeshBuilder

sg.COLORS[:0] = [
    ("emissive_lamp", (255, 250, 232)),
    ("frosted_window", (218, 234, 246)),
    ("burgundy_wall_panel", (118, 52, 48)),
    ("dark_ramp_surface", (92, 82, 72)),
    ("birch_plywood", (196, 176, 146)),
    ("hall_concrete_floor", (86, 88, 86)),
    ("raw_wood_side", (128, 104, 78)),
    ("stage_wood", (64, 54, 46)),
    ("white_hall_wall", (214, 212, 205)),
    ("wall_dado_dark", (68, 62, 58)),
    ("blue_steel_beam", (64, 86, 118)),
    ("red_crane_beam", (156, 70, 52)),
    ("truss_ochre_steel", (174, 134, 62)),
    ("roof_deck_light", (178, 180, 176)),
    ("steel_plate", (172, 178, 184)),
    ("coping_steel", (156, 162, 168)),
]


def add_wallride_x(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Tall wooden wallride panel mounted steeply along +X east deck."""
    xw = float(o["x_wall"])
    za, zb = float(o["z"][0]), float(o["z"][1])
    y0, y1 = float(o["y_bot"]), float(o["y_top"])
    lean = float(o["lean_in"])
    th = float(o["thickness"])
    mat = o.get("material", "dark_ramp_surface")
    # Riding face faces -X: bottom sits slightly forward (xw - th - lean), top leans back toward xw - th
    x_front_bot = xw - th - lean
    x_front_top = xw - th
    pts = [
        (x_front_bot, y0, za), (x_front_bot, y0, zb),
        (xw, y0, za), (xw, y0, zb),
        (x_front_top, y1, za), (x_front_top, y1, zb),
        (xw, y1, za), (xw, y1, zb),
    ]
    sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}")


def add_sloped_deck_x(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Closed solid deck sloping linearly in height along X (for Endless Quarter waterfall backing)."""
    xa, xb = float(o["x"][0]), float(o["x"][1])
    za, zb = float(o["z"][0]), float(o["z"][1])
    h0, h1 = float(o["h"][0]), float(o["h"][1])
    mat = o.get("material", "birch_plywood")
    pts = [
        (xa, 0.0, za), (xa, 0.0, zb),
        (xb, 0.0, za), (xb, 0.0, zb),
        (xa, h0, za), (xa, h0, zb),
        (xb, h1, za), (xb, h1, zb),
    ]
    sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}")


def add_stairs_x(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Wooden stair set stepping up along X (+1 rises toward +X, -1 rises toward -X)."""
    xa, xb = float(o["x"][0]), float(o["x"][1])
    za, zb = float(o["z"][0]), float(o["z"][1])
    y_lo, y_hi = float(o["y_low"]), float(o["y_high"])
    n = int(o["steps"])
    sgn = int(o.get("dir", 1))
    mat = o.get("material", "raw_wood_side")
    dx = (xb - xa) / n
    for k in range(n):
        top = y_lo + (y_hi - y_lo) * (k + 1) / (n + 1)
        if sgn > 0:
            x0, x1 = xa + k * dx, xb
        else:
            x0, x1 = xa, xb - k * dx
        sg.add_convex_solid(mesh, sg.box_pts((x0, x1), (y_lo, top), (za, zb)), f"obst_{o['id']}_s{k:02d}_{mat}")


def add_flatbar(mesh: MeshBuilder, fb: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    """Indoor flatbar / sloped street rail with legs and steel footplates."""
    p0 = np.array(fb["p0"], float)
    p1 = np.array(fb["p1"], float)
    yb = float(fb.get("y_base", 0.0))
    fid = fb["id"]
    g = f"rail_{fid}_coping_steel"

    mesh.add_cylinder(tuple(p0), tuple(p1), radius=0.028, segments=10, group_name=g)
    n_legs = 3 if np.linalg.norm(p1 - p0) > 2.6 else 2
    ts = (0.06, 0.50, 0.94) if n_legs == 3 else (0.08, 0.92)
    for t in ts:
        p = p0 + (p1 - p0) * t
        leg_bot = yb
        # Keep sloped rail feet cleanly touching underlying bank or floor
        if "funbox_aframe_e" in fid or "funbox_aframe_w" in fid:
            leg_bot = max(0.0, p[1] - 0.42)
        elif "down_rail" in fid:
            leg_bot = max(0.0, min(0.85, p[1] - 0.42))
        if p[1] - leg_bot > 0.04:
            mesh.add_cylinder((p[0], leg_bot, p[2]), tuple(p), radius=0.022, segments=8, group_name=g)
            if leg_bot < 0.02:
                sg.add_convex_solid(
                    mesh,
                    sg.box_pts((p[0] - 0.09, p[0] + 0.09), (0.0, 0.016), (p[2] - 0.16, p[2] + 0.16)),
                    f"obst_{fid}_foot_{int(t * 100)}_coping_steel",
                )
    splines.append({"id": fid, "type": "rail", "p0": p0.tolist(), "p1": p1.tolist()})


def add_bottom_transition_plates(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Thin silver sheet-metal entry plates at the floor lip of every ground-level birch ramp (real Why'O'Land detail)."""
    plate_len = 0.28
    plate_h = 0.008
    for o in L["obstacles"]:
        if o["type"] != "transition" or o.get("y0", 0.0) > 0.01:
            continue
        oid = o["id"]
        if "axis" not in o:
            continue
        ax = o["axis"]
        d = int(o["dir"])
        b = float(o["base"])
        if ax == "x":
            za, zb = float(o["z"][0]) + 0.02, float(o["z"][1]) - 0.02
            xa, xb = (b - plate_len, b + 0.02) if d > 0 else (b - 0.02, b + plate_len)
        else:
            xa, xb = float(o["x"][0]) + 0.02, float(o["x"][1]) - 0.02
            za, zb = (b - plate_len, b + 0.02) if d > 0 else (b - 0.02, b + plate_len)
        # Visual plate strip (scenery_ so it never disrupts smooth wheel collider transition!)
        sg.add_convex_solid(
            mesh,
            sg.box_pts((xa, xb), (0.0, plate_h), (za, zb)),
            f"scenery_plate_{oid}_steel_plate",
        )


def build_hall_architecture(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Authentic SC Walhalla / Why'O'Land industrial hall architecture (48 x 36 m)."""
    H = L["hall"]
    x0, x1 = float(H["x"][0]), float(H["x"][1])
    z0, z1 = float(H["z"][0]), float(H["z"][1])
    ey = float(H["eave_y"])
    ry = float(H["ridge_y"])
    wt = 0.40
    dado_h = 1.15

    # 1. Industrial scuffed dark charcoal concrete floor slab (y in [-0.30, 0.0])
    sg.add_convex_solid(
        mesh,
        sg.box_pts((x0 - wt, x1 + wt), (-0.30, 0.0), (z0 - wt, z1 + wt)),
        "pad_hall_floor_hall_concrete_floor",
    )

    # 2. North wall (+Z): dark dado + whitewashed industrial masonry wall + blue steel pilasters + red crane rail
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (-0.30, dado_h), (z1, z1 + wt)), "hall_wall_north_dado_wall_dado_dark")
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (dado_h, ey + 0.25), (z1, z1 + wt)), "hall_wall_north_upper_white_hall_wall")

    # 3. South wall (-Z): dark dado + whitewashed industrial masonry wall
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (-0.30, dado_h), (z0 - wt, z0)), "hall_wall_south_dado_wall_dado_dark")
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (dado_h, ey + 0.25), (z0 - wt, z0)), "hall_wall_south_upper_white_hall_wall")

    # 4. West (-X) & East (+X) end walls with industrial clerestory daylight window bands (y = 4.95..6.35)
    for side, wx0, wx1 in (("west", x0 - wt, x0), ("east", x1, x1 + wt)):
        sg.add_convex_solid(mesh, sg.box_pts((wx0, wx1), (-0.30, dado_h), (z0, z1)), f"hall_wall_{side}_dado_wall_dado_dark")
        sg.add_convex_solid(mesh, sg.box_pts((wx0, wx1), (dado_h, 4.95), (z0, z1)), f"hall_wall_{side}_mid_white_hall_wall")
        # Clerestory daylight window band across central 24 m (Z in [-12, +12]), solid walls at corners
        sg.add_convex_solid(mesh, sg.box_pts((wx0, wx1), (4.95, ey + 0.15), (z0, -12.0)), f"hall_wall_{side}_cl_s_white_hall_wall")
        sg.add_convex_solid(mesh, sg.box_pts((wx0, wx1), (4.95, ey + 0.15), (12.0, z1)), f"hall_wall_{side}_cl_n_white_hall_wall")
        sg.add_convex_solid(mesh, sg.box_pts((wx0, wx1), (6.35, ey + 0.15), (-12.0, 12.0)), f"hall_wall_{side}_cl_top_white_hall_wall")
        # Frosted clerestory window panes (scenery_window_ -> non-shadow-casting in HDRP so sunlight streams in!)
        sg.add_convex_solid(mesh, sg.box_pts((wx0 + 0.12, wx1 - 0.12), (4.95, 6.35), (-12.0, 12.0)), f"scenery_window_{side}_clerestory_frosted_window")
        # Triangular pitched gable attic triangles (left & right of ridge z = 0)
        g_pts_s = [
            (wx0, ey, z0), (wx1, ey, z0), (wx0, ey, 0.0), (wx1, ey, 0.0),
            (wx0, ry + 0.15, 0.0), (wx1, ry + 0.15, 0.0),
        ]
        g_pts_n = [
            (wx0, ey, 0.0), (wx1, ey, 0.0), (wx0, ey, z1), (wx1, ey, z1),
            (wx0, ry + 0.15, 0.0), (wx1, ry + 0.15, 0.0),
        ]
        sg.add_convex_solid(mesh, g_pts_s, f"hall_gable_{side}_s_white_hall_wall")
        sg.add_convex_solid(mesh, g_pts_n, f"hall_gable_{side}_n_white_hall_wall")

    # 5. Blue-grey vertical steel pilasters every 6 m along North & South walls + iconic terracotta-red horizontal crane rail!
    for px in (-21.0, -15.0, -9.0, -3.0, 3.0, 9.0, 15.0, 21.0):
        sg.add_convex_solid(mesh, sg.box_pts((px - 0.13, px + 0.13), (0.0, ey), (z1 - 0.22, z1 + 0.02)), f"scenery_pilaster_n_{int(px+30)}_blue_steel_beam")
        sg.add_convex_solid(mesh, sg.box_pts((px - 0.13, px + 0.13), (0.0, ey), (z0 - 0.02, z0 + 0.22)), f"scenery_pilaster_s_{int(px+30)}_blue_steel_beam")
    # Horizontal terracotta-red overhead crane rail beams (exact detail from 2020 rebuild photos!)
    sg.add_convex_solid(mesh, sg.box_pts((x0, x1), (5.88, 6.32), (z1 - 0.34, z1)), "scenery_crane_rail_n_red_crane_beam")
    sg.add_convex_solid(mesh, sg.box_pts((x0, x1), (5.88, 6.32), (z0, z0 + 0.34)), "scenery_crane_rail_s_red_crane_beam")

    # 6. Pitched Industrial Roof Deck with two continuous Translucent Skylight Strips (Z in [-10.0..-7.4] and [+7.4..+10.0])
    def roof_y(z: float) -> float:
        return ry - (ry - ey) * (abs(z) / 18.0)

    rt = 0.24
    # Split roof into 5 solid strips + 2 frosted skylight bands (skylight bands are scenery_window_ so real sun rays stream in!)
    roof_bands = [
        ("s_outer", -18.4, -10.0, False),
        ("s_sky",   -10.0,  -7.4, True),
        ("s_inner",  -7.4,   0.0, False),
        ("n_inner",   0.0,   7.4, False),
        ("n_sky",     7.4,  10.0, True),
        ("n_outer",  10.0,  18.4, False),
    ]
    for tag, za, zb, is_sky in roof_bands:
        ya, yb = roof_y(za), roof_y(zb)
        if is_sky:
            # Split skylight lengthwise into translucent bays between roof trusses
            for bx in range(-21, 21, 6):
                pts_sk = [
                    (bx + 0.35, ya + 0.02, za), (bx + 5.65, ya + 0.02, za),
                    (bx + 0.35, yb + 0.02, zb), (bx + 5.65, yb + 0.02, zb),
                    (bx + 0.35, ya + 0.14, za), (bx + 5.65, ya + 0.14, za),
                    (bx + 0.35, yb + 0.14, zb), (bx + 5.65, yb + 0.14, zb),
                ]
                sg.add_convex_solid(mesh, pts_sk, f"scenery_window_roof_{tag}_{bx+30}_frosted_window")
        else:
            pts_rf = [
                (x0 - wt, ya, za), (x1 + wt, ya, za),
                (x0 - wt, yb, zb), (x1 + wt, yb, zb),
                (x0 - wt, ya + rt, za), (x1 + wt, ya + rt, za),
                (x0 - wt, yb + rt, zb), (x1 + wt, yb + rt, zb),
            ]
            sg.add_convex_solid(mesh, pts_rf, f"hall_roof_{tag}_roof_deck_light")

    # 7. Exposed Ochre-Yellow Steel Roof Trusses spanning Z = -18..+18 every 6 m (X = -21..+21)
    for tx in (-21.0, -15.0, -9.0, -3.0, 3.0, 9.0, 15.0, 21.0):
        # Bottom horizontal chord at y = 6.20..6.36
        sg.add_convex_solid(mesh, sg.box_pts((tx - 0.08, tx + 0.08), (6.20, 6.36), (z0, z1)), f"scenery_truss_bot_{int(tx+30)}_truss_ochre_steel")
        # Top pitched chords (south & north halves)
        pts_ts = [
            (tx - 0.08, ey - 0.08, z0), (tx + 0.08, ey - 0.08, z0),
            (tx - 0.08, ry - 0.08, 0.0), (tx + 0.08, ry - 0.08, 0.0),
            (tx - 0.08, ey + 0.08, z0), (tx + 0.08, ey + 0.08, z0),
            (tx - 0.08, ry + 0.08, 0.0), (tx + 0.08, ry + 0.08, 0.0),
        ]
        pts_tn = [
            (tx - 0.08, ry - 0.08, 0.0), (tx + 0.08, ry - 0.08, 0.0),
            (tx - 0.08, ey - 0.08, z1), (tx + 0.08, ey - 0.08, z1),
            (tx - 0.08, ry + 0.08, 0.0), (tx + 0.08, ry + 0.08, 0.0),
            (tx - 0.08, ey + 0.08, z1), (tx + 0.08, ey + 0.08, z1),
        ]
        sg.add_convex_solid(mesh, pts_ts, f"scenery_truss_tops_{int(tx+30)}_truss_ochre_steel")
        sg.add_convex_solid(mesh, pts_tn, f"scenery_truss_topn_{int(tx+30)}_truss_ochre_steel")
        # Vertical truss web posts every 4.5 m
        for wz in (-13.5, -9.0, -4.5, 0.0, 4.5, 9.0, 13.5):
            wy_top = roof_y(wz) - 0.06
            if wy_top > 6.45:
                sg.add_convex_solid(
                    mesh,
                    sg.box_pts((tx - 0.055, tx + 0.055), (6.34, wy_top), (wz - 0.055, wz + 0.055)),
                    f"scenery_truss_web_{int(tx+30)}_{int(wz+20)}_truss_ochre_steel",
                )

    # Longitudinal steel purlins connecting trusses along X
    for pz in (-13.5, -7.2, 0.0, 7.2, 13.5):
        py = roof_y(pz) - 0.14
        sg.add_convex_solid(mesh, sg.box_pts((x0, x1), (py - 0.07, py + 0.07), (pz - 0.06, pz + 0.06)), f"scenery_purlin_{int(pz+20)}_truss_ochre_steel")

    # 8. Linear Industrial High-Bay LED / Fluorescent Shop Light Fixtures (3 long rows of 5 = 15 fixtures!)
    for idx, lp in enumerate(L.get("ceiling_lights", [])):
        lx, ly, lz = float(lp[0]), float(lp[1]), float(lp[2])
        # Housing + glowing tube diffuser
        sg.add_convex_solid(mesh, sg.box_pts((lx - 1.15, lx + 1.15), (ly + 0.02, ly + 0.14), (lz - 0.16, lz + 0.16)), f"scenery_lamp_body_{idx:02d}_blue_steel_beam")
        sg.add_convex_solid(mesh, sg.box_pts((lx - 1.10, lx + 1.10), (ly - 0.05, ly + 0.02), (lz - 0.12, lz + 0.12)), f"scenery_ceiling_lamp_{idx:02d}_emissive_lamp")

    # 9. SC Walhalla Cafeteria / Office Booth & Upper Mezzanine Gallery along South Wall (X = [-6.5, +13.5], Z = [-18.0, -14.2])
    # Solid lower whitewashed café enclosure (solid collider) with doorway opening at X = [+1.5, +3.5]
    sg.add_convex_solid(mesh, sg.box_pts((-6.5, 1.5), (0.0, 2.95), (-18.0, -14.2)), "hall_cafe_booth_w_white_hall_wall")
    sg.add_convex_solid(mesh, sg.box_pts((3.5, 13.5), (0.0, 2.95), (-18.0, -14.2)), "hall_cafe_booth_e_white_hall_wall")
    sg.add_convex_solid(mesh, sg.box_pts((1.5, 3.5), (0.0, 1.08), (-14.55, -14.2)), "hall_cafe_counter_raw_wood_side")
    sg.add_convex_solid(mesh, sg.box_pts((1.5, 3.5), (2.25, 2.95), (-18.0, -14.2)), "hall_cafe_lintel_white_hall_wall")
    sg.add_convex_solid(mesh, sg.box_pts((1.5, 3.5), (0.0, 2.25), (-18.0, -17.5)), "hall_cafe_back_wall_dado_dark")
    # Mezzanine upper gallery deck slab (y = 2.95..3.14)
    sg.add_convex_solid(mesh, sg.box_pts((-6.8, 13.8), (2.95, 3.14), (-18.0, -14.0)), "hall_cafe_mezz_deck_raw_wood_side")
    # Wooden mezzanine gallery handrail posts & top rail (y = 3.14..4.15)
    for rx in (-6.6, -3.5, -0.5, 2.5, 5.5, 8.5, 11.5, 13.6):
        sg.add_convex_solid(mesh, sg.box_pts((rx - 0.06, rx + 0.06), (3.14, 4.15), (-14.12, -14.0)), f"scenery_mezz_post_{int(rx+20)}_raw_wood_side")
    sg.add_convex_solid(mesh, sg.box_pts((-6.8, 13.8), (4.05, 4.16), (-14.14, -13.98)), "scenery_mezz_toprail_raw_wood_side")


def build_park(L: Dict[str, Any], include_architecture: bool = True) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("BraunschweigSkatehalle")
    splines: List[Dict[str, Any]] = []
    n_curve = int(L["hall"].get("curve_segments", 20))

    if include_architecture:
        build_hall_architecture(mesh, L)

    for o in L["obstacles"]:
        t = o["type"]
        if t == "wallride_x":
            add_wallride_x(mesh, o)
        elif t == "bowl_corner":
            tg.add_bowl_corner(mesh, o, n_curve=n_curve, y_bot=0.0)
        elif t == "waterfall_z":
            tg.add_waterfall(mesh, o, axis="z", n_curve=n_curve)
        elif t == "sloped_deck_x":
            add_sloped_deck_x(mesh, o)
        elif t == "sloped_ledge":
            tg.add_sloped_ledge(mesh, o)
        elif t == "stairs_x":
            add_stairs_x(mesh, o)
        elif t == "deck_elev":
            tg.add_deck_box(mesh, o)
        elif t == "deck":
            mat = o.get("material", "birch_plywood")
            if "footprint" in o:
                fp = o["footprint"]
                h_d = float(o["h"])
                pts = [(p[0], 0.0, p[1]) for p in fp] + [(p[0], h_d, p[1]) for p in fp]
                sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}")
            else:
                sg.add_convex_solid(mesh, sg.box_pts(o["x"], (0.0, float(o["h"])), o["z"]), f"obst_{o['id']}_{mat}")
        elif t == "transition":
            if "normal" in o:
                base = (float(o["base"][0]), float(o["base"][1]))
                nlen = math.hypot(float(o["normal"][0]), float(o["normal"][1]))
                normal = (float(o["normal"][0]) / nlen, float(o["normal"][1]) / nlen)
            else:
                base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
                normal = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
            sg.add_profile_face(
                mesh,
                sg.obstacle_footprint(o),
                base,
                normal,
                sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=n_curve),
                f"obst_{o['id']}_{o.get('material', 'birch_plywood')}",
            )
        else:
            raise ValueError(f"Unknown obstacle type: {t}")

    add_bottom_transition_plates(mesh, L)

    for fb in L.get("flatbars", []):
        add_flatbar(mesh, fb, splines)

    for e in L.get("grind_edges", []):
        etype = e.get("type", "coping")
        splines.append({"id": e["id"], "type": etype, "p0": e["p0"], "p1": e["p1"]})
        if etype == "coping":
            r_pipe, dy = 0.032, 0.022
            mesh.add_cylinder(
                (e["p0"][0], e["p0"][1] - dy, e["p0"][2]),
                (e["p1"][0], e["p1"][1] - dy, e["p1"][2]),
                radius=r_pipe,
                segments=12,
                group_name=f"coping_{e['id']}_coping_steel",
            )
        elif etype == "angle":
            tg.add_custom_angle(mesh, e, "coping_steel")

    for ac in L.get("arc_copings", []):
        cx, cz = float(ac["center"][0]), float(ac["center"][1])
        rad, y = float(ac["radius"]), float(ac["y"])
        a0, a1 = float(ac["angles"][0]), float(ac["angles"][1])
        n_seg = int(ac.get("segments", 12))
        r_pipe, dy = 0.032, 0.022
        for k in range(n_seg):
            b0 = math.radians(a0 + (a1 - a0) * k / n_seg)
            b1 = math.radians(a0 + (a1 - a0) * (k + 1) / n_seg)
            p0 = [round(cx + rad * math.cos(b0), 4), y, round(cz + rad * math.sin(b0), 4)]
            p1 = [round(cx + rad * math.cos(b1), 4), y, round(cz + rad * math.sin(b1), 4)]
            splines.append({"id": f"{ac['id']}_{k:02d}", "type": "coping", "p0": p0, "p1": p1})
            mesh.add_cylinder(
                (p0[0], p0[1] - dy, p0[2]),
                (p1[0], p1[1] - dy, p1[2]),
                radius=r_pipe,
                segments=10,
                group_name=f"coping_{ac['id']}_{k:02d}_coping_steel",
            )

    return mesh, splines


def split_birch_side_walls(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Keep light birch plywood / Skatelite on riding surfaces while assigning raw wood framing to vertical side walls."""
    P = np.array(mesh.positions, dtype=np.float64)
    obs_by_id = {o["id"]: o for o in L.get("obstacles", [])}
    new_indices: List[int] = []
    new_groups: List[Tuple[str, int, int]] = []

    for name, start, count in mesh.groups:
        grp_idx = mesh.indices[start:start + count]
        if not (name.startswith("obst_") and (name.endswith("_birch_plywood") or name.endswith("_dark_ramp_surface"))):
            s0 = len(new_indices)
            new_indices.extend(grp_idx)
            new_groups.append((name, s0, len(grp_idx)))
            continue

        suffix = "_birch_plywood" if name.endswith("_birch_plywood") else "_dark_ramp_surface"
        matched = None
        for oid, o in obs_by_id.items():
            if name == f"obst_{oid}{suffix}" or name.startswith(f"obst_{oid}_"):
                if matched is None or len(oid) > len(matched["id"]):
                    matched = o

        top_idx: List[int] = []
        side_idx: List[int] = []
        for k in range(0, len(grp_idx), 3):
            i0, i1, i2 = grp_idx[k], grp_idx[k + 1], grp_idx[k + 2]
            p0, p1, p2 = P[i0], P[i1], P[i2]
            fn = np.cross(p1 - p0, p2 - p0)
            flen = float(np.linalg.norm(fn))
            is_side = False
            if flen > 1e-10:
                fn = fn / flen
                otype = matched["type"] if matched else "deck"
                if otype in ("deck", "sloped_deck_x"):
                    is_side = abs(fn[1]) < 0.25
                elif otype == "transition":
                    axis = matched.get("axis", "x")
                    d_sign = float(matched.get("dir", 1))
                    if axis == "x":
                        is_side = (abs(fn[2]) > 0.85 and abs(fn[1]) < 0.25) or (fn[0] * d_sign > 0.85 and abs(fn[1]) < 0.25)
                    else:
                        is_side = (abs(fn[0]) > 0.85 and abs(fn[1]) < 0.25) or (fn[2] * d_sign > 0.85 and abs(fn[1]) < 0.25)
                elif otype == "bowl_corner":
                    cx, cz = float(matched["center"][0]), float(matched["center"][1])
                    tc = (p0 + p1 + p2) / 3.0
                    outward = (tc[0] - cx) * fn[0] + (tc[2] - cz) * fn[2]
                    is_side = abs(fn[1]) < 0.25 and outward > 0.02
                elif otype == "wallride_x":
                    # Riding face points toward -X; narrow sides/back get raw_wood_side
                    is_side = fn[0] > -0.40

            if is_side:
                side_idx.extend((i0, i1, i2))
            else:
                top_idx.extend((i0, i1, i2))

        if top_idx:
            s0 = len(new_indices)
            new_indices.extend(top_idx)
            new_groups.append((name, s0, len(top_idx)))
        if side_idx:
            s0 = len(new_indices)
            new_indices.extend(side_idx)
            side_name = name[:-len(suffix)] + "_side_raw_wood_side"
            new_groups.append((side_name, s0, len(side_idx)))

    mesh.indices = new_indices
    mesh.groups = new_groups


def verify_geometry(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    P = np.array(mesh.positions, dtype=np.float64)
    N = np.array(mesh.normals, dtype=np.float64)
    I_all = np.array(mesh.indices, dtype=np.int64)

    bad_vol, bad_norm = [], []
    solid_prefixes = ("obst_", "pad_", "hall_")
    for name, start, count in mesh.groups:
        if not name.startswith(solid_prefixes):
            continue
        vol = sg.signed_volume(mesh, start, count)
        if vol <= 0.0:
            bad_vol.append((name, vol))
        tris = I_all[start:start + count].reshape(-1, 3)
        fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
        lens = np.linalg.norm(fn, axis=1, keepdims=True)
        valid = lens[:, 0] > 1e-10
        if np.any(valid):
            fn_u = fn[valid] / lens[valid]
            vn_avg = N[tris[valid]].mean(axis=1)
            agree = float(np.mean(np.einsum("ij,ij->i", fn_u, vn_avg) > 0.0))
            if agree < 0.999:
                bad_norm.append((name, agree))

    if bad_vol:
        raise SystemExit(f"Inside-out solids ({len(bad_vol)}): {bad_vol[:10]}")
    if bad_norm:
        raise SystemExit(f"Normal disagreement ({len(bad_norm)}): {bad_norm[:10]}")

    park_verts = [P[np.unique(I_all[s:s + c])] for nm, s, c in mesh.groups if nm.startswith(("obst_", "coping_", "rail_"))]
    V_park = np.vstack(park_verts)
    max_err = 0.0
    bad_splines = []
    for sp in splines:
        p0, p1 = np.array(sp["p0"], float), np.array(sp["p1"], float)
        d0 = float(np.min(np.linalg.norm(V_park - p0, axis=1)))
        d1 = float(np.min(np.linalg.norm(V_park - p1, axis=1)))
        d_eff = max(d0, d1)
        max_err = max(max_err, d_eff)
        if d_eff > 0.01:
            bad_splines.append((sp["id"], round(d_eff * 100.0, 2)))

    if bad_splines:
        raise SystemExit(f"Splines >1cm from geometry: {bad_splines[:12]}")

    n_solids = sum(1 for g in mesh.groups if g[0].startswith(solid_prefixes))
    print(f"[Verify] OK: {n_solids} solids (100% vol>0, normal_agree>=0.999), {len(splines)} splines (max_err={max_err*100:.2f} cm)")


def render_blueprint(L: Dict[str, Any], path: str, S: float = 22.0) -> None:
    x0, x1 = L["hall"]["x"]
    z0, z1 = L["hall"]["z"]
    m = 2.0
    W, H = int((x1 - x0 + 2 * m) * S), int((z1 - z0 + 2 * m) * S) + 42
    img = Image.new("RGB", (W, H), (234, 232, 226))
    d = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - x0 + m) * S, (z1 + m - z) * S + 42)

    d.rectangle([to(x0, z1), to(x1, z0)], fill=(96, 98, 96), outline=(36, 36, 36), width=3)
    for gx in range(int(x0), int(x1) + 1, 4):
        d.line([to(gx, z0), to(gx, z1)], fill=(112, 114, 112))
    for gz in range(int(z0), int(z1) + 1, 4):
        d.line([to(x0, gz), to(x1, gz)], fill=(112, 114, 112))

    # Cafeteria & Stage zone tint
    d.rectangle([to(-6.5, -14.2), to(13.5, -18.0)], fill=(210, 206, 198), outline=(50, 48, 44))
    d.text(to(-2.0, -15.6), "SC Walhalla Cafeteria & Deck Gallery", fill=(30, 30, 30))

    for o in L["obstacles"]:
        if "x" in o and "z" in o:
            mat = o.get("material", "birch_plywood")
            if mat == "stage_wood":
                col = (94, 78, 66)
            elif mat == "dark_ramp_surface":
                col = (128, 114, 100)
            elif mat == "raw_wood_side":
                col = (162, 134, 102)
            else:
                col = (214, 194, 158)
            d.rectangle([to(o["x"][0], o["z"][1]), to(o["x"][1], o["z"][0])], fill=col, outline=(52, 44, 34))
            cx, cz = 0.5 * (o["x"][0] + o["x"][1]), 0.5 * (o["z"][0] + o["z"][1])
            lx, ly = to(cx, cz)
            d.text((lx - 26, ly - 5), o["id"][:14], fill=(18, 18, 18))

    for e in L.get("grind_edges", []):
        d.line([to(e["p0"][0], e["p0"][2]), to(e["p1"][0], e["p1"][2])], fill=(240, 110, 24), width=3)
    for fb in L.get("flatbars", []):
        d.line([to(fb["p0"][0], fb["p0"][2]), to(fb["p1"][0], fb["p1"][2])], fill=(60, 140, 255), width=4)

    sp = L["spawn_point"]
    sx, sy = to(sp["x"], sp["z"])
    d.ellipse([sx - 6, sy - 6, sx + 6, sy + 6], fill=(235, 45, 195))
    d.text((sx + 8, sy - 6), "Spawn", fill=(255, 220, 250))
    d.text(
        (10, 12),
        "Skatehalle Braunschweig (Why'O'Land / SC Walhalla) - 48x36 m (55.2x41.4 m at 1.15x). Orange=Coping/Ledges, Blue=Rails.",
        fill=(24, 24, 24),
    )
    img.save(path)


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)

    mesh, splines = build_park(L, include_architecture=True)
    mesh.smooth_curved_normals(angle_deg=38.0)
    verify_geometry(mesh, splines)
    split_birch_side_walls(mesh, L)

    render_blueprint(L, os.path.join(out, "braunschweig_blueprint.png"))

    # Cutaway preview for quick spatial sanity check before Blender upgrade
    rv = sg.render_view
    mesh_cut, _ = build_park(L, include_architecture=False)
    mesh_cut.smooth_curved_normals(angle_deg=38.0)
    split_birch_side_walls(mesh_cut, L)
    sg.add_convex_solid(mesh_cut, sg.box_pts((-24.0, 24.0), (-0.30, 0.0), (-18.0, 18.0)), "pad_hall_floor_hall_concrete_floor")
    rv(
        mesh_cut,
        (26.0, 32.0, -30.0),
        (0.0, 1.0, 0.0),
        os.path.join(out, "preview_cutaway.png"),
        W=1280,
        H=720,
        fov_deg=48.0,
        fog_dist=400.0,
        title="Skatehalle Braunschweig (Why'O'Land) - Cutaway Layout Verification",
    )

    # Apply uniform map_scale to exported geometry, UVs (preserving meter scale!), splines, lights & spawn
    s = float(L.get("map_scale", 1.15))
    if abs(s - 1.0) > 1e-9:
        mesh.positions = [(x * s, y * s, z * s) for x, y, z in mesh.positions]
        mesh.uvs = [(u * s, v * s) for u, v in mesh.uvs]
        for sp in splines:
            sp["p0"] = [round(v * s, 4) for v in sp["p0"]]
            sp["p1"] = [round(v * s, 4) for v in sp["p1"]]
    sp_in = L["spawn_point"]
    spawn_scaled = {
        "x": round(float(sp_in["x"]) * s, 4),
        "y": round(float(sp_in["y"]) * s, 4),
        "z": round(float(sp_in["z"]) * s, 4),
        "yaw_deg": float(sp_in.get("yaw_deg", -82.0)),
    }
    lights_scaled = [[round(c * s, 4) for c in lp] for lp in L.get("ceiling_lights", [])]

    export = mesh.mirrored_x()  # Unity negates X on import -> Unity world == layout coordinates
    base_obj_path = os.path.join(out, "braunschweig_skatehalle_base.obj")
    obj_path = os.path.join(out, "braunschweig_skatehalle.obj")
    export.export_obj(base_obj_path)
    export.export_obj(obj_path)

    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "map_scale": s,
                "spawn_point": spawn_scaled,
                "ceiling_lights": lights_scaled,
                "grind_splines": splines,
            },
            fh,
            indent=1,
        )

    print(
        f"[Braunschweig] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, "
        f"{len(splines)} grind splines, {sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}"
    )


if __name__ == "__main__":
    main()
