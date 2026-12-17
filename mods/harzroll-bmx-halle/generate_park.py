"""Generator for Harzroll BMX Halle (Halberstadt) -- Indoor BMX Streets Custom Map.

Built 1:1 from the indoor hall reference photos & SketchUp plan:
  - Enclosed industrial brick & frosted-glass indoor BMX hall (30.0 x 14.5 m -> 34.5 x 16.7 m at 1.15x scale)
  - Suspended white ceiling with 18 recessed circular lamp fixtures + exposed steel trusses
  - Luminous frosted Profilglas daylight window band along upper north wall
  - Foampit with wooden enclosure, recessed rideable bed + non-colliding 3D foam cubes & launch quarter
  - Back-west quarter, iconic 3.95 m tall vert extension quarter & NW curved bowl corner
  - Long continuous north wall quarter with weathered burnt-orange backboard
  - Center box jump + 1.45 m spine + street A-frame pyramid + up-flat-down wooden hubba + low manual pad + flatbar
  - East big quarter (2.45 m), tall angled wooden wallride, hip bank, mid quarter, wide speed roll-in & SE kicker bank
  - Spectator benches & entrance recess along south brick wall

Applies all learnings from previous maps:
  - 100% closed convex solids (verified signed_volume > 0, normal_agree = 1.00)
  - 18-segment smooth transitions + smooth_curved_normals() (no faceted quarters!)
  - Uniform map_scale applied to geometry, UVs (preserving meter scale!), grind splines, lights & spawn
  - Exports X-mirrored (Unity negates X on OBJ/glTF import -> Unity world == layout coordinates)
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
from typing import Any, Dict, List, Sequence, Tuple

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
    ("emissive_lamp", (255, 248, 224)),
    ("frosted_window", (215, 228, 236)),
    ("orange_wall_panel", (184, 88, 34)),
    ("birch_plywood", (204, 192, 170)),
    ("plywood_floor", (186, 178, 162)),
    ("raw_wood_side", (136, 112, 86)),
    ("brick_wall", (134, 102, 76)),
    ("corrugated_steel", (68, 72, 76)),
    ("ceiling_white", (222, 220, 214)),
    ("foam_cubes", (202, 200, 194)),
    ("coping_steel", (158, 162, 168)),
]


def add_foampit(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Wooden foampit box with recessed solid floor (collider) + scattered visual 3D foam cubes (no collider)."""
    xa, xb = float(o["x"][0]), float(o["x"][1])
    za, zb = float(o["z"][0]), float(o["z"][1])
    wh = float(o["wall_h"])
    by = float(o["bed_y"])
    fy = float(o["foam_top_y"])
    t = 0.18
    oid = o["id"]

    # 4 wooden containment walls
    sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (0.0, wh), (za, za + t)), f"obst_{oid}_s_raw_wood_side")
    sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (0.0, wh), (zb - t, zb)), f"obst_{oid}_n_raw_wood_side")
    sg.add_convex_solid(mesh, sg.box_pts((xa, xa + t), (0.0, wh), (za + t, zb - t)), f"obst_{oid}_w_raw_wood_side")
    sg.add_convex_solid(mesh, sg.box_pts((xb - t, xb), (0.0, wh), (za + t, zb - t)), f"obst_{oid}_e_raw_wood_side")

    # Recessed solid landing bed (y = bed_y) so bike sinks into visual cubes above it
    sg.add_convex_solid(mesh, sg.box_pts((xa + t, xb - t), (0.0, by), (za + t, zb - t)), f"obst_{oid}_bed_foam_cubes")

    # Visual 3D foam cube surface (scenery_foampit_cubes -> NO MeshCollider in Unity so rider sinks in!)
    sg.add_convex_solid(mesh, sg.box_pts((xa + t + 0.02, xb - t - 0.02), (by, fy - 0.14), (za + t + 0.02, zb - t - 0.02)), "scenery_foampit_cubes_base_foam_cubes")
    rng = np.random.default_rng(38820)
    for ix in range(9):
        for iz in range(7):
            cx = (xa + t + 0.25) + (xb - xa - 2 * t - 0.50) * ix / 8.0 + float(rng.uniform(-0.08, 0.08))
            cz = (za + t + 0.25) + (zb - za - 2 * t - 0.50) * iz / 6.0 + float(rng.uniform(-0.08, 0.08))
            sz = float(rng.uniform(0.24, 0.34))
            cy = fy - 0.16 + float(rng.uniform(-0.04, 0.10))
            mesh.add_box((cx, cy, cz), (sz, sz * 0.85, sz), rot_y_deg=float(rng.uniform(0.0, 90.0)), uv_scale=0.5, group_name=f"scenery_foampit_cubes_{ix}_{iz}_foam_cubes")


def add_wallride(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Tall wooden wallride panel mounted steeply along the north-east hall wall (Photo 1 foreground right)."""
    xa, xb = float(o["x"][0]), float(o["x"][1])
    zw = float(o["z_wall"])
    y0, y1 = float(o["y_bot"]), float(o["y_top"])
    lean = float(o["lean_in"])
    th = float(o["thickness"])
    mat = o.get("material", "birch_plywood")
    # Front riding face leans slightly inward (-Z) at bottom -> steeper near top
    z_front_bot = zw - th - lean
    z_front_top = zw - th
    pts = [
        (xa, y0, z_front_bot), (xb, y0, z_front_bot),
        (xa, y0, zw), (xb, y0, zw),
        (xa, y1, z_front_top), (xb, y1, z_front_top),
        (xa, y1, zw), (xb, y1, zw),
    ]
    sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}")
    # Supporting framing box below y0
    sg.add_convex_solid(mesh, sg.box_pts((xa, xb), (0.0, y0), (zw - th - lean, zw)), f"obst_{o['id']}_base_raw_wood_side")


def add_flatbar(mesh: MeshBuilder, fb: Dict[str, Any], splines: List[Dict[str, Any]]) -> None:
    """Low square-tube indoor flatbar rail with base plates & vertical posts (Photo 1 beside BMX)."""
    p0 = np.array(fb["p0"], float)
    p1 = np.array(fb["p1"], float)
    yb = float(fb.get("y_base", 0.0))
    fid = fb["id"]
    g = f"rail_{fid}_coping_steel"

    # Top square bar + 3 vertical support legs
    mesh.add_cylinder(tuple(p0), tuple(p1), radius=0.026, segments=8, group_name=g)
    for t in (0.06, 0.50, 0.94):
        p = p0 + (p1 - p0) * t
        mesh.add_cylinder((p[0], yb, p[2]), tuple(p), radius=0.022, segments=8, group_name=g)
        sg.add_convex_solid(
            mesh,
            sg.box_pts((p[0] - 0.08, p[0] + 0.08), (yb, yb + 0.015), (p[2] - 0.16, p[2] + 0.16)),
            f"obst_{fid}_foot_{int(t*100)}_coping_steel",
        )
    splines.append({"id": fid, "type": "rail", "p0": p0.tolist(), "p1": p1.tolist()})


def build_hall_architecture(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    """Enclosed industrial brick, frosted-glass & steel-truss indoor hall architecture."""
    H = L["hall"]
    x0, x1 = float(H["x"][0]), float(H["x"][1])
    z0, z1 = float(H["z"][0]), float(H["z"][1])
    cy = float(H["ceiling_y"])
    ry = float(H["roof_y"])
    wt = 0.35

    # Solid birch/plywood hall floor slab (y in [-0.25, 0.0])
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (-0.25, 0.0), (z0 - wt, z1 + wt)), "pad_hall_floor_plywood_floor")

    # South wall (-Z): full-height aged brick wall (left side of Photo 1)
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (-0.25, ry + 0.30), (z0 - wt, z0)), "hall_wall_south_brick_wall")

    # West wall (-X, behind foampit & vert extension): brick lower + dark corrugated steel upper
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x0), (-0.25, 4.35), (z0, z1)), "hall_wall_west_lower_brick_wall")
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x0), (4.35, ry + 0.30), (z0, z1)), "hall_wall_west_upper_corrugated_steel")

    # East wall (+X, behind big quarter & roll-in): full-height aged brick wall
    sg.add_convex_solid(mesh, sg.box_pts((x1, x1 + wt), (-0.25, ry + 0.30), (z0, z1)), "hall_wall_east_brick_wall")

    # North wall (+Z): brick lower + HUGE luminous frosted Profilglas window band (y = 2.75..cy) + dark steel fascia
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (-0.25, 2.75), (z1, z1 + wt)), "hall_wall_north_lower_brick_wall")
    sg.add_convex_solid(mesh, sg.box_pts((x0, x1), (2.75, cy), (z1, z1 + 0.14)), "hall_window_north_frosted_window")
    # Solid opaque outer backing 0.20 m behind frosted window so outdoor sun never leaks in
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (2.75, ry + 0.30), (z1 + 0.14, z1 + wt + 0.10)), "hall_wall_north_back_corrugated_steel")
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (cy, ry + 0.30), (z1, z1 + 0.14)), "hall_wall_north_fascia_corrugated_steel")

    # Heavy dark steel structural I-beam columns along north wall every ~4.5 m
    for cx in (-11.5, -7.0, -2.5, 2.0, 6.5, 11.0):
        sg.add_convex_solid(mesh, sg.box_pts((cx - 0.11, cx + 0.11), (2.75, ry), (z1 - 0.12, z1 + 0.04)), f"scenery_pillar_{int(cx+20)}_corrugated_steel")

    # Watertight opaque outer roof deck (blocks outdoor sun/sky completely!)
    sg.add_convex_solid(mesh, sg.box_pts((x0 - wt, x1 + wt), (ry, ry + 0.35), (z0 - wt, z1 + wt + 0.10)), "hall_roof_deck_corrugated_steel")

    # Suspended white ceiling panel (slightly inset on -Z and +Z showing dark steel trusses along edges, exact Photo 1 look!)
    sg.add_convex_solid(mesh, sg.box_pts((x0 + 0.7, x1 - 0.7), (cy, cy + 0.14), (z0 + 0.65, z1 - 0.65)), "hall_ceiling_slab_ceiling_white")

    # Exposed dark steel ceiling trusses running across Z in the truss gap
    for tx in (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5):
        sg.add_convex_solid(mesh, sg.box_pts((tx - 0.08, tx + 0.08), (cy + 0.14, ry), (z0, z1)), f"scenery_truss_{int(tx+20)}_corrugated_steel")

    # 18 recessed circular glowing ceiling lamp fixtures (3 x 6 grid matching Photo 1 & Photo 2!)
    for idx, lp in enumerate(L.get("ceiling_lights", [])):
        lx, ly, lz = float(lp[0]), float(lp[1]), float(lp[2])
        mesh.add_cylinder((lx, cy + 0.01, lz), (lx, cy - 0.04, lz), radius=0.28, segments=14, group_name=f"scenery_ceiling_lamp_{idx:02d}_emissive_lamp")

    # Wooden spectator benches along the south brick wall (clearly visible on left wall in Photo 1!)
    for b_idx, (bx0, bx1) in enumerate(((-5.7, -2.7), (0.6, 4.2))):
        sg.add_convex_solid(mesh, sg.box_pts((bx0, bx1), (0.42, 0.48), (z0 + 0.05, z0 + 0.52)), f"obst_bench_{b_idx}_seat_raw_wood_side")
        sg.add_convex_solid(mesh, sg.box_pts((bx0 + 0.15, bx0 + 0.25), (0.0, 0.42), (z0 + 0.08, z0 + 0.48)), f"obst_bench_{b_idx}_leg1_raw_wood_side")
        sg.add_convex_solid(mesh, sg.box_pts((bx1 - 0.25, bx1 - 0.15), (0.0, 0.42), (z0 + 0.08, z0 + 0.48)), f"obst_bench_{b_idx}_leg2_raw_wood_side")

    # Three steel doors along the south brick wall (opposite the frosted window wall)
    for d_tag, (dx0, dx1) in (("west", (-7.9, -6.3)), ("center", (-2.1, -0.5)), ("east", (5.8, 7.4))):
        sg.add_convex_solid(mesh, sg.box_pts((dx0, dx1), (0.0, 2.25), (z0 - 0.02, z0 + 0.08)), f"scenery_entrance_door_{d_tag}_corrugated_steel")

    # East doorway opening inside the walk-through gap beneath the wallride bridge
    sg.add_convex_solid(mesh, sg.box_pts((x1 - 0.08, x1 + 0.02), (0.0, 1.98), (-5.25, -3.95)), "scenery_east_doorway_corrugated_steel")


def build_park(L: Dict[str, Any], include_architecture: bool = True) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("HarzrollBMXHalle")
    splines: List[Dict[str, Any]] = []
    n_curve = int(L["hall"].get("curve_segments", 18))

    if include_architecture:
        build_hall_architecture(mesh, L)

    for o in L["obstacles"]:
        t = o["type"]
        if t == "foampit":
            add_foampit(mesh, o)
        elif t == "wallride":
            add_wallride(mesh, o)
        elif t == "bowl_corner":
            tg.add_bowl_corner(mesh, o, n_curve=n_curve, y_bot=0.0)
        elif t == "sloped_ledge":
            tg.add_sloped_ledge(mesh, o)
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
        n_seg = int(ac.get("segments", 14))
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
    """Keep light birch plywood on top/riding surfaces while assigning darker raw_wood_side to vertical ramp side walls."""
    P = np.array(mesh.positions, dtype=np.float64)
    obs_by_id = {o["id"]: o for o in L.get("obstacles", [])}
    new_indices: List[int] = []
    new_groups: List[Tuple[str, int, int]] = []

    for name, start, count in mesh.groups:
        grp_idx = mesh.indices[start:start + count]
        if not (name.startswith("obst_") and name.endswith("_birch_plywood")):
            s0 = len(new_indices)
            new_indices.extend(grp_idx)
            new_groups.append((name, s0, len(grp_idx)))
            continue

        # Match obstacle definition by longest id prefix
        matched = None
        for oid, o in obs_by_id.items():
            if name == f"obst_{oid}_birch_plywood" or name.startswith(f"obst_{oid}_"):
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
                if otype == "deck":
                    is_side = abs(fn[1]) < 0.25
                elif otype == "transition":
                    if "normal" in matched:
                        nx, nz = float(matched["normal"][0]), float(matched["normal"][1])
                        nlen = math.hypot(nx, nz)
                        nx, nz = nx / nlen, nz / nlen
                        perp = abs(fn[0] * nz - fn[2] * nx)
                        back = fn[0] * nx + fn[2] * nz
                        is_side = (perp > 0.85 and abs(fn[1]) < 0.25) or (back > 0.85 and abs(fn[1]) < 0.25)
                    else:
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
                elif otype == "deck_elev":
                    if matched and matched.get("id") == "se_wallride_board":
                        # Wallride / guardrail board keeps light birch on riding faces, darker wood on narrow edges
                        is_side = abs(fn[2]) > 0.85
                    else:
                        is_side = abs(fn[1]) < 0.25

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
            side_name = name[:-len("_birch_plywood")] + "_side_raw_wood_side"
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
        if d_eff > 0.04:
            bad_splines.append((sp["id"], round(d_eff, 4)))

    if bad_splines:
        raise SystemExit(f"Splines >4cm from geometry: {bad_splines[:10]}")

    n_solids = sum(1 for g in mesh.groups if g[0].startswith(solid_prefixes))
    print(f"[Verify] OK: {n_solids} solids (100% vol>0, normal_agree=1.00), {len(splines)} splines (max_err={max_err*100:.2f} cm)")


def render_blueprint(L: Dict[str, Any], path: str, S: float = 28.0) -> None:
    x0, x1 = L["hall"]["x"]
    z0, z1 = L["hall"]["z"]
    m = 2.0
    W, H = int((x1 - x0 + 2 * m) * S), int((z1 - z0 + 2 * m) * S) + 38
    img = Image.new("RGB", (W, H), (235, 232, 224))
    d = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - x0 + m) * S, (z1 + m - z) * S + 38)

    d.rectangle([to(x0, z1), to(x1, z0)], fill=(208, 200, 184), outline=(50, 40, 35), width=3)
    for gx in range(int(x0), int(x1) + 1, 2):
        d.line([to(gx, z0), to(gx, z1)], fill=(196, 188, 174))
    for gz in range(int(z0), int(z1) + 1, 2):
        d.line([to(x0, gz), to(x1, gz)], fill=(196, 188, 174))

    for o in L["obstacles"]:
        if "x" in o and "z" in o:
            col = (210, 210, 210) if o["type"] == "foampit" else ((184, 96, 44) if o.get("material") == "orange_wall_panel" else (218, 196, 148))
            d.rectangle([to(o["x"][0], o["z"][1]), to(o["x"][1], o["z"][0])], fill=col, outline=(60, 50, 40))
            cx, cz = 0.5 * (o["x"][0] + o["x"][1]), 0.5 * (o["z"][0] + o["z"][1])
            lx, ly = to(cx, cz)
            d.text((lx - 26, ly - 5), o["id"][:14], fill=(20, 20, 20))

    for e in L.get("grind_edges", []):
        d.line([to(e["p0"][0], e["p0"][2]), to(e["p1"][0], e["p1"][2])], fill=(220, 90, 20), width=3)
    for fb in L.get("flatbars", []):
        d.line([to(fb["p0"][0], fb["p0"][2]), to(fb["p1"][0], fb["p1"][2])], fill=(40, 80, 210), width=4)

    sp = L["spawn_point"]
    sx, sy = to(sp["x"], sp["z"])
    d.ellipse([sx - 6, sy - 6, sx + 6, sy + 6], fill=(210, 30, 180))
    d.text((sx + 8, sy - 6), "Spawn", fill=(120, 0, 110))
    d.text((10, 10), "Harzroll BMX Halle (Halberstadt) - 30.0 x 14.5 m (exports at 1.15x = 34.5 x 16.7 m). Orange = coping/edges, Blue = flatbar.", fill=(20, 20, 20))
    img.save(path)


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)

    import generate_textures
    generate_textures.generate_all(os.path.join(out, "textures"))

    # Full indoor mesh (with walls, roof, ceiling & lamps)
    mesh, splines = build_park(L, include_architecture=True)
    mesh.smooth_curved_normals(angle_deg=38.0)
    verify_geometry(mesh, splines)
    split_birch_side_walls(mesh, L)

    # Render interior previews (comparing Photo 1 & Photo 2) + cutaway overview (matching SketchUp plan!)
    render_blueprint(L, os.path.join(out, "harzroll_blueprint.png"))
    rv = sg.render_view
    # Photo 1 angle: from east deck looking west down the entire indoor hall
    rv(mesh, (13.4, 3.6, -1.8), (-11.0, 1.4, 0.8), os.path.join(out, "preview_photo1_hall_wide.png"),
       W=1200, H=750, fov_deg=72.0, fog_dist=180.0, title="Harzroll BMX Halle - Compare Photo 1 (Wide Indoor Hall View Looking West)")
    # Photo 2 angle: from center-east looking west-northwest across hubba, spine, boxjump, vert extension & frosted windows
    rv(mesh, (5.5, 3.0, -5.2), (-6.5, 1.6, 2.2), os.path.join(out, "preview_photo2_center_windows.png"),
       W=1200, H=750, fov_deg=64.0, fog_dist=180.0, title="Harzroll BMX Halle - Compare Photo 2 (Hubba, Spine, Boxjump, Vert Extension & Window Wall)")
    # East wallride bridge & SE roll-in angle
    rv(mesh, (4.2, 2.3, -4.6), (13.2, 1.9, -4.8), os.path.join(out, "preview_east_wallride.png"),
       W=1100, H=720, fov_deg=60.0, fog_dist=180.0, title="Harzroll BMX Halle - East Banks, Doorway Gap & Wallride Bridge")

    # Cutaway mesh without roof/ceiling/south wall so we can verify top-down isometric matching SketchUp!
    mesh_cut, _ = build_park(L, include_architecture=False)
    mesh_cut.smooth_curved_normals(angle_deg=38.0)
    split_birch_side_walls(mesh_cut, L)
    # Add floor + back brick & north window wall for clean SketchUp-style cutaway comparison
    sg.add_convex_solid(mesh_cut, sg.box_pts((-15.0, 15.0), (-0.25, 0.0), (-7.25, 7.25)), "pad_hall_floor_plywood_floor")
    sg.add_convex_solid(mesh_cut, sg.box_pts((-15.0, 15.0), (0.0, 2.75), (7.25, 7.55)), "hall_wall_north_lower_brick_wall")
    sg.add_convex_solid(mesh_cut, sg.box_pts((-15.0, 15.0), (2.75, 5.65), (7.25, 7.55)), "hall_window_north_frosted_window")
    sg.add_convex_solid(mesh_cut, sg.box_pts((15.0, 15.30), (0.0, 5.65), (-7.25, 7.55)), "hall_wall_east_brick_wall")
    rv(mesh_cut, (-2.0, 28.0, -24.0), (0.0, 1.0, 0.0), os.path.join(out, "preview_sketchup_cutaway.png"),
       W=1300, H=780, fov_deg=44.0, fog_dist=400.0, title="Harzroll BMX Halle - Cutaway Overview (Compare SketchUp 3D Plan)")

    # 1920x1080 RGBA thumbnail for BMX Streets Maps/ folder
    thumb_path = os.path.join(out, "Harzroll BMX Halle.png")
    rv(mesh, (13.4, 3.6, -1.8), (-11.0, 1.4, 0.8), thumb_path, W=1920, H=1080, fov_deg=72.0, fog_dist=180.0)
    Image.open(thumb_path).convert("RGBA").save(thumb_path)

    # Apply uniform map_scale to exported geometry, UVs (preserving real-world meter scale!), splines, lights & spawn
    s = float(L.get("map_scale", 1.0))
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
        "yaw_deg": float(sp_in.get("yaw_deg", -90.0)),
    }
    lights_scaled = [[round(c * s, 4) for c in lp] for lp in L.get("ceiling_lights", [])]

    export = mesh.mirrored_x()  # Unity negates X on import -> Unity world == layout coordinates
    export.export_obj(os.path.join(out, "harzroll_bmx_halle.obj"))
    mats = {name: ((*[c / 255.0 for c in sg.group_color(name)], 1.0), 0.0, 0.62) for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "harzroll_bmx_halle.glb"), group_materials=mats)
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
        f"[Harzroll] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, "
        f"{len(splines)} grind splines, {sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}"
    )


if __name__ == "__main__":
    main()
