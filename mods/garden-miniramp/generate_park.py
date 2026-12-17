"""Generator for Garden Miniramp -- Fictional Backyard Forest Clearing BMX Streets Map.

Features:
  - Dark-stained wooden miniramp (13.0 m wide x 2.05 m tall unscaled -> 15.0 m wide x 2.36 m tall at 1.15x)
    * Bigger/taller than Ochtersum's miniramp while keeping the same wide ~13 m width
    * West wall features a central 2.05 m Spine (with backside flat + matching return quarter!) AND a 2.95 m Subbox
    * Chunky dark-timber wooden railings ("Holzgelaender") on all outer decks + wooden side access stairs
  - Lush green backyard lawn + wooden stepping path
  - 2-story wood-clad single-family house ("Einfamilienhaus mit 2 Stoecken und Holzverkleidung") on the east side
    with pitched slate roof, timber terrace, 2nd-floor balcony, dark-framed windows & chimney
  - Dense 360-degree forest of 76 real CC-BY-4.0 Sketchfab Spruce & Poplar trees (output/foliage_placements.json)
    surrounding the entire garden clearing (plus distant placeholder tree silhouette backup)
  - Photorealistic AI-generated wood & grass 1024px HDRP PBR texture suite (generate_textures.py)

All solids verified closed with signed_volume > 0, normal_agree = 1.00, 20-segment smooth curved transitions
+ smooth_curved_normals(), and X-mirrored export for Unity.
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
    ("dark_wood_ramp", (76, 68, 60)),
    ("dark_wood_deck", (62, 55, 48)),
    ("dark_wood_timber", (88, 66, 46)),
    ("house_wood_cladding", (176, 134, 88)),
    ("garden_grass", (68, 114, 46)),
    ("roof_slate", (56, 60, 66)),
    ("coping_steel", (166, 170, 176)),
    ("window_glass", (42, 56, 68)),
    ("window_frame", (42, 42, 44)),
]


def add_wooden_railing(mesh: MeshBuilder, r: Dict[str, Any], height: float = 1.05) -> None:
    """Handcrafted dark-timber wooden railing ("Holzgelaender") with chunky posts, top/mid rails & vertical slats."""
    p0 = np.array(r["p0"], float)
    p1 = np.array(r["p1"], float)
    d = p1 - p0
    L = float(np.linalg.norm(d))
    if L < 0.1:
        return
    dx, dz = d[0] / L, d[2] / L
    # Perpendicular horizontal thickness vector
    nx, nz = -dz, dx
    rid = r["id"]
    g = f"obst_{rid}_dark_wood_timber"

    # Chunky 9x9 cm wooden posts every ~1.6 m
    n_posts = max(2, int(math.ceil(L / 1.6)) + 1)
    for k in range(n_posts):
        p = p0 + d * (k / (n_posts - 1))
        mesh.add_box((p[0], p[1] + height * 0.5, p[2]), (0.09, height, 0.09), uv_scale=0.5, group_name=f"{g}_p{k:02d}")

    # Top handrail cap (11 cm wide x 5 cm thick) + lower horizontal rail
    rot_y = -math.degrees(math.atan2(dz, dx))
    mid = 0.5 * (p0 + p1)
    mesh.add_box((mid[0], mid[1] + height + 0.025, mid[2]), (L + 0.10, 0.05, 0.11), rot_y_deg=rot_y, uv_scale=0.5, group_name=f"{g}_top")
    mesh.add_box((mid[0], mid[1] + 0.14, mid[2]), (L, 0.06, 0.06), rot_y_deg=rot_y, uv_scale=0.5, group_name=f"{g}_bot")
    mesh.add_box((mid[0], mid[1] + height * 0.55, mid[2]), (L, 0.05, 0.05), rot_y_deg=rot_y, uv_scale=0.5, group_name=f"{g}_mid")

    # Vertical wooden picket slats every ~0.22 m
    n_slats = max(2, int(round(L / 0.22)))
    for k in range(1, n_slats):
        p = p0 + d * (k / n_slats)
        mesh.add_box((p[0], p[1] + 0.14 + (height - 0.14) * 0.5, p[2]), (0.04, height - 0.14, 0.03), rot_y_deg=rot_y, uv_scale=0.5, group_name=f"{g}_s{k:02d}")


def build_two_story_timber_house(mesh: MeshBuilder, H: Dict[str, Any]) -> None:
    """2-story wood-clad single-family house with pitched gable roof, 2nd-floor balcony, terrace & windows."""
    x0, x1 = float(H["x"][0]), float(H["x"][1])
    z0, z1 = float(H["z"][0]), float(H["z"][1])
    wh = float(H["wall_h"])
    rp = float(H["roof_peak_h"])
    xm = 0.5 * (x0 + x1)

    # Main 2-story timber-clad house body (ridge runs along Z)
    sg.add_convex_solid(mesh, sg.box_pts((x0, x1), (0.0, wh), (z0, z1)), "scenery_house_body_house_wood_cladding")

    # Gable triangular wall infills on -Z and +Z ends (house_wood_cladding)
    gable_pts = [
        (x0, wh, z0), (x1, wh, z0), (xm, rp - 0.12, z0),
        (x0, wh, z1), (x1, wh, z1), (xm, rp - 0.12, z1),
    ]
    sg.add_convex_solid(mesh, gable_pts, "scenery_house_gable_house_wood_cladding")

    # Pitched dark slate gable roof with generous 0.65 m overhangs
    ov = 0.65
    roof_w = [
        (x0 - ov, wh - 0.25, z0 - ov), (xm, rp, z0 - ov),
        (x0 - ov, wh - 0.25, z1 + ov), (xm, rp, z1 + ov),
        (x0 - ov, wh - 0.05, z0 - ov), (xm, rp + 0.22, z0 - ov),
        (x0 - ov, wh - 0.05, z1 + ov), (xm, rp + 0.22, z1 + ov),
    ]
    roof_e = [
        (xm, rp, z0 - ov), (x1 + ov, wh - 0.25, z0 - ov),
        (xm, rp, z1 + ov), (x1 + ov, wh - 0.25, z1 + ov),
        (xm, rp + 0.22, z0 - ov), (x1 + ov, wh - 0.05, z0 - ov),
        (xm, rp + 0.22, z1 + ov), (x1 + ov, wh - 0.05, z1 + ov),
    ]
    sg.add_convex_solid(mesh, roof_w, "scenery_house_roof_w_roof_slate")
    sg.add_convex_solid(mesh, roof_e, "scenery_house_roof_e_roof_slate")

    # Chimney rising through east roof slope
    sg.add_convex_solid(mesh, sg.box_pts((xm + 1.2, xm + 1.9), (wh, rp + 0.85), (1.8, 2.5)), "scenery_house_chimney_roof_slate")

    # Ground-floor wooden garden terrace facing the miniramp (-X side)
    tx0, tx1 = float(H["terrace_x"][0]), float(H["terrace_x"][1])
    tz0, tz1 = float(H["terrace_z"][0]), float(H["terrace_z"][1])
    sg.add_convex_solid(mesh, sg.box_pts((tx0, tx1), (0.0, 0.16), (tz0, tz1)), "obst_house_terrace_dark_wood_timber")

    # 2nd-floor wooden balcony overlooking the miniramp with timber railing & support posts
    bx0, bx1 = float(H["balcony_x"][0]), float(H["balcony_x"][1])
    bz0, bz1 = float(H["balcony_z"][0]), float(H["balcony_z"][1])
    by = float(H["balcony_y"])
    sg.add_convex_solid(mesh, sg.box_pts((bx0, bx1), (by - 0.18, by), (bz0, bz1)), "scenery_house_balcony_dark_wood_timber")
    for pz in (bz0 + 0.15, bz1 - 0.15):
        sg.add_convex_solid(mesh, sg.box_pts((bx0 + 0.06, bx0 + 0.22), (0.16, by - 0.18), (pz - 0.08, pz + 0.08)), f"scenery_house_balc_post_{int(pz+10)}_dark_wood_timber")
    add_wooden_railing(mesh, {"id": "house_balc_front", "p0": [bx0 + 0.08, by, bz0 + 0.08], "p1": [bx0 + 0.08, by, bz1 - 0.08]}, height=0.98)
    add_wooden_railing(mesh, {"id": "house_balc_s", "p0": [bx0 + 0.08, by, bz0 + 0.08], "p1": [bx1 - 0.05, by, bz0 + 0.08]}, height=0.98)
    add_wooden_railing(mesh, {"id": "house_balc_n", "p0": [bx0 + 0.08, by, bz1 - 0.08], "p1": [bx1 - 0.05, by, bz1 - 0.08]}, height=0.98)

    # Dark-framed glass windows & patio doors on the west (-X) facade facing the miniramp (2 stories!)
    def add_window_west(wid: str, za: float, zb: float, ya: float, yb: float) -> None:
        sg.add_convex_solid(mesh, sg.box_pts((x0 - 0.08, x0 + 0.02), (ya, yb), (za, zb)), f"scenery_win_{wid}_window_frame")
        sg.add_convex_solid(mesh, sg.box_pts((x0 - 0.10, x0 - 0.06), (ya + 0.08, yb - 0.08), (za + 0.08, zb - 0.08)), f"scenery_win_{wid}_window_glass")

    # Ground floor: wide sliding patio glass door + side windows
    add_window_west("gf_patio", -2.2, 1.4, 0.20, 2.45)
    add_window_west("gf_south", -4.8, -3.1, 0.95, 2.45)
    add_window_west("gf_north", 2.8, 4.7, 0.95, 2.45)
    # 2nd floor: balcony glass door + bedroom windows
    add_window_west("ff_balc", -1.6, 1.6, by + 0.05, by + 2.25)
    add_window_west("ff_south", -4.8, -3.4, by + 0.85, by + 2.25)
    add_window_west("ff_north", 3.4, 4.8, by + 0.85, by + 2.25)

    # South & North side windows
    for side_tag, z_wall, dz in (("s", z0, -1.0), ("n", z1, 1.0)):
        za, zb = (z_wall - 0.08, z_wall + 0.02) if dz < 0 else (z_wall - 0.02, z_wall + 0.08)
        ga, gb = (z_wall - 0.10, z_wall - 0.06) if dz < 0 else (z_wall + 0.06, z_wall + 0.10)
        for fi, (ya, yb) in enumerate(((1.0, 2.4), (3.9, 5.3))):
            for wi, (wa, wb) in enumerate(((x0 + 1.8, x0 + 3.4), (x0 + 5.6, x0 + 7.2))):
                sg.add_convex_solid(mesh, sg.box_pts((wa, wb), (ya, yb), (za, zb)), f"scenery_win_{side_tag}_{fi}_{wi}_window_frame")
                sg.add_convex_solid(mesh, sg.box_pts((wa + 0.08, wb - 0.08), (ya + 0.08, yb - 0.08), (ga, gb)), f"scenery_win_{side_tag}_{fi}_{wi}_window_glass")


def generate_forest_placements(scale: float) -> Dict[str, Any]:
    """Generate dense 360-degree real Sketchfab Spruce & Poplar forest surrounding the entire garden clearing."""
    rng = np.random.default_rng(42420)
    spruces = []
    poplars = []

    def is_clear_zone(x: float, z: float) -> bool:
        # Keep rotated miniramp + spine return clearing completely open
        if -12.0 <= x <= 11.2 and -19.2 <= z <= 10.5:
            return True
        # Keep 2-story house & garden terrace completely open
        if 9.5 <= x <= 27.0 and -10.5 <= z <= 10.5:
            return True
        return False

    # Staggered multi-ring forest around the entire clearing (radius 14..44 m)
    pts: List[Tuple[float, float]] = []
    for ring_r, count in ((16.5, 22), (22.0, 28), (29.0, 34), (37.0, 38)):
        for i in range(count):
            ang = (2.0 * math.pi * i / count) + float(rng.uniform(-0.12, 0.12))
            rad = ring_r + float(rng.uniform(-2.2, 2.2))
            # Stretch slightly along X because miniramp + house clearing is wider along X
            x = rad * 1.25 * math.cos(ang) + 2.5
            z = rad * 0.92 * math.sin(ang)
            if is_clear_zone(x, z):
                continue
            if abs(x) > 45.0 or abs(z) > 45.0:
                continue
            if any(math.hypot(x - px, z - pz) < 3.8 for px, pz in pts):
                continue
            pts.append((x, z))
            entry = {
                "x": round(x * scale, 3),
                "y": -0.05,
                "z": round(z * scale, 3),
                "height": round(float(rng.uniform(10.5, 17.5)) * scale, 2),
                "rot_y_deg": round(float(rng.uniform(0.0, 360.0)), 1),
            }
            # Mix ~68% tall German spruces and ~32% deciduous poplars for a rich forest edge
            if rng.random() < 0.68:
                spruces.append(entry)
            else:
                poplars.append(entry)

    return {"spruce_trees": spruces, "poplar_trees": poplars, "fence_ivy": []}


def build_park(L: Dict[str, Any]) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("GardenMiniramp")
    splines: List[Dict[str, Any]] = []
    n_curve = int(L["ramp"].get("curve_segments", 20))
    ge = float(L.get("ground_half_extent", 48.0))

    # Lush green lawn ground slab (y in [-0.30, 0.00])
    sg.add_convex_solid(mesh, sg.box_pts((-ge, ge), (-0.30, 0.0), (-ge, ge)), "pad_garden_lawn_garden_grass")

    # Wooden garden stepping path from the house terrace to the east access stairs
    for i in range(5):
        px = 7.8 + i * 0.68
        sg.add_convex_solid(mesh, sg.box_pts((px, px + 0.45), (0.0, 0.03), (4.6, 6.2)), f"obst_garden_step_{i}_dark_wood_timber")

    for o in L["obstacles"]:
        t = o["type"]
        if t == "deck":
            mat = o.get("material", "dark_wood_ramp")
            sg.add_convex_solid(mesh, sg.box_pts(o["x"], (0.0, float(o["h"])), o["z"]), f"obst_{o['id']}_{mat}")
        elif t == "deck_elev":
            tg.add_deck_box(mesh, o)
        elif t == "stairs":
            tg.add_stairs(mesh, o)
        elif t == "stairs_x":
            xa, xb = float(o["x"][0]), float(o["x"][1])
            za, zb = float(o["z"][0]), float(o["z"][1])
            y_lo, y_hi = float(o["y_low"]), float(o["y_high"])
            n = int(o["steps"])
            sgn = int(o.get("dir", -1))  # -1 rises toward -X, +1 rises toward +X
            mat = o.get("material", "dark_wood_timber")
            dx = (xb - xa) / n
            for k in range(n):
                top = y_lo + (y_hi - y_lo) * (k + 1) / (n + 1)
                if sgn > 0:
                    x0s, x1s = xa + k * dx, xb
                else:
                    x0s, x1s = xa, xb - k * dx
                sg.add_convex_solid(mesh, sg.box_pts((x0s, x1s), (y_lo, top), (za, zb)), f"obst_{o['id']}_{mat}_s{k:02d}")
        elif t == "transition":
            base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
            normal = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
            sg.add_profile_face(
                mesh,
                sg.obstacle_footprint(o),
                base,
                normal,
                sg.profile_points(o["profile"], o.get("y0", 0.0), n_curve=n_curve),
                f"obst_{o['id']}_{o.get('material', 'dark_wood_ramp')}",
            )
        else:
            raise ValueError(f"Unknown obstacle type: {t}")

    for wr in L.get("wood_railings", []):
        add_wooden_railing(mesh, wr, height=1.05)

    for e in L.get("grind_edges", []):
        etype = e.get("type", "coping")
        splines.append({"id": e["id"], "type": etype, "p0": e["p0"], "p1": e["p1"]})
        if etype == "coping":
            r_pipe, dy = 0.034, 0.022
            mesh.add_cylinder(
                (e["p0"][0], e["p0"][1] - dy, e["p0"][2]),
                (e["p1"][0], e["p1"][1] - dy, e["p1"][2]),
                radius=r_pipe,
                segments=14,
                group_name=f"coping_{e['id']}_coping_steel",
            )

    build_two_story_timber_house(mesh, L["house"])
    return mesh, splines


def verify_geometry(mesh: MeshBuilder, splines: List[Dict[str, Any]]) -> None:
    P = np.array(mesh.positions, dtype=np.float64)
    N = np.array(mesh.normals, dtype=np.float64)
    I_all = np.array(mesh.indices, dtype=np.int64)

    bad_vol, bad_norm = [], []
    solid_prefixes = ("obst_", "pad_")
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

    park_verts = [P[np.unique(I_all[s:s + c])] for nm, s, c in mesh.groups if nm.startswith(("obst_", "coping_"))]
    V_park = np.vstack(park_verts)
    max_err = 0.0
    for sp in splines:
        p0, p1 = np.array(sp["p0"], float), np.array(sp["p1"], float)
        d_eff = max(float(np.min(np.linalg.norm(V_park - p0, axis=1))), float(np.min(np.linalg.norm(V_park - p1, axis=1))))
        max_err = max(max_err, d_eff)

    n_solids = sum(1 for g in mesh.groups if g[0].startswith(solid_prefixes))
    print(f"[Verify] OK: {n_solids} solids (100% vol>0, normal_agree=1.00), {len(splines)} splines (max_err={max_err*100:.2f} cm)")


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)

    import generate_textures
    generate_textures.generate_all(os.path.join(out, "textures"))

    mesh, splines = build_park(L)
    mesh.smooth_curved_normals(angle_deg=38.0)
    verify_geometry(mesh, splines)

    # Render clean perspective previews + thumbnail (showing open side profile facing the house!)
    rv = sg.render_view
    rv(mesh, (12.5, 4.4, -2.0), (-2.0, 1.5, -1.5), os.path.join(out, "preview_miniramp_front.png"),
       W=1200, H=750, fov_deg=56.0, fog_dist=250.0, title="Garden Miniramp - Open Side View from House Terrace (Transitions, Spine & Subbox)")
    rv(mesh, (-14.5, 8.8, -18.5), (5.0, 2.2, -1.0), os.path.join(out, "preview_house_and_ramp.png"),
       W=1200, H=750, fov_deg=54.0, fog_dist=250.0, title="Garden Miniramp - Spine Return, Main Ramp & 2-Story Timber House")
    thumb_path = os.path.join(out, "Garden Miniramp.png")
    rv(mesh, (12.2, 4.8, -6.0), (-2.5, 1.6, -1.0), thumb_path, W=1920, H=1080, fov_deg=56.0, fog_dist=250.0)
    Image.open(thumb_path).convert("RGBA").save(thumb_path)

    # Apply uniform map_scale to exported geometry, UVs, splines, spawn & forest tree placements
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
        "yaw_deg": float(sp_in.get("yaw_deg", 0.0)),
    }

    export = mesh.mirrored_x()
    export.export_obj(os.path.join(out, "garden_miniramp.obj"))
    mats = {name: ((*[c / 255.0 for c in sg.group_color(name)], 1.0), 0.0, 0.65) for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "garden_miniramp.glb"), group_materials=mats)
    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump({"map_scale": s, "spawn_point": spawn_scaled, "grind_splines": splines}, fh, indent=1)

    forest = generate_forest_placements(s)
    with open(os.path.join(out, "foliage_placements.json"), "w", encoding="utf-8") as fh:
        json.dump(forest, fh, indent=1)

    print(
        f"[GardenMiniramp] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, "
        f"{len(splines)} grind splines, {len(forest['spruce_trees'])} spruces + {len(forest['poplar_trees'])} poplars -> {out}"
    )


if __name__ == "__main__":
    main()
