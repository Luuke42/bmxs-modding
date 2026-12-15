"""Skatepark Ochtersum (Hildesheim), the old wooden park: generates output/ from layout.json.

The ramp primitives (profiles, closed convex solids, steel angles, trees, preview renderer) come from the
Silberhoehe generator (../silberhoehe-skatepark/generate_park.py), which is loaded as a module.

Coordinates: meters, +Z = up in the owner's plan (north-west), +X = plan right (north-east). The exports are
X-mirrored like the other maps, because Unity negates X on import.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import random
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("silberhoehe_gen", os.path.join(HERE, "..", "silberhoehe-skatepark", "generate_park.py"))
sg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sg)
MeshBuilder = sg.MeshBuilder

# preview colours for the Ochtersum materials (checked before the Silberhoehe list)
sg.COLORS[:0] = [
    ("wood_slats", (60, 55, 52)), ("wood_grey", (146, 143, 139)), ("wood_white", (206, 207, 202)),
    ("wood_dark", (80, 79, 77)), ("wood", (104, 88, 80)), ("pink", (226, 70, 150)), ("pavers", (142, 134, 125)),
    ("concrete_steps", (200, 200, 196)), ("concrete", (168, 166, 160)), ("ballnet", (70, 90, 70)), ("bin_red", (190, 40, 40)),
    ("goal_white", (240, 240, 240)),
]


def add_handrail(mesh: MeshBuilder, r: Dict[str, Any], surface_y) -> None:
    """Pink round rail (ref01, ref09, ref10) on posts down to the surface below each post."""
    p0, p1 = np.array(r["p0"], float), np.array(r["p1"], float)
    g = f"rail_{r['id']}_pink_metal"
    mesh.add_cylinder(tuple(p0), tuple(p1), radius=0.024, segments=12, group_name=g)
    ln = float(np.linalg.norm(p1 - p0))
    n_posts = max(2, int(ln // 1.6) + 1)
    for k in range(n_posts):
        t = 0.06 + 0.88 * k / (n_posts - 1)
        q = p0 + (p1 - p0) * t
        mesh.add_cylinder((q[0], surface_y(q[0], q[2]) - 0.02, q[2]), tuple(q), radius=0.022, segments=10, group_name=g)


def add_sloped_transition(mesh: MeshBuilder, o: Dict[str, Any]) -> None:
    """Transition along Z whose whole profile (transition and deck) falls linearly along X: the profile is scaled
    from heights[0] at x[0] to heights[1] at x[1] (quarter with a sloping top, ref12). Built from `slices` strips
    along X; every strip and profile segment is one closed convex solid."""
    prof = sg.profile_points(o["profile"], 0.0)
    H = max(y for _, y in prof)
    xa, xb = o["x"]
    h0, h1 = o["heights"]
    n = o.get("slices", 10)
    mat = o.get("material", "wood")
    for i in range(n):
        xs = (xa + (xb - xa) * i / n, xa + (xb - xa) * (i + 1) / n)
        sc = [(h0 + (h1 - h0) * (x - xa) / (xb - xa)) / H for x in xs]
        for k, ((d0, y0), (d1, y1)) in enumerate(zip(prof, prof[1:])):
            if d1 - d0 < 1e-6:
                continue
            pts = []
            for x, s in zip(xs, sc):
                for d, y in ((d0, y0), (d1, y1)):
                    z = o["base"] + o["dir"] * d
                    pts.append((x, 0.0, z))
                    if y * s > 1e-4:
                        pts.append((x, y * s, z))
            sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_{mat}_x{i:02d}_s{k:02d}")


SIDE_PANEL_MATERIALS = ("wood", "wood_grey", "wood_slats")


def add_side_panels(mesh: MeshBuilder, o: Dict[str, Any], off: float = 0.005, th: float = 0.02) -> None:
    """White painted plywood side walls on both ends of a wooden ramp (owner: side walls are white wood).
    The ramp solid keeps its own material; a thin panel follows the profile 5 mm outside each end face.
    Every profile segment of a panel is one closed convex solid."""
    if o["type"] not in ("transition", "face", "sloped_transition") or o.get("material") not in SIDE_PANEL_MATERIALS:
        return
    if o["type"] == "face":
        B, n = tuple(o["base"]), tuple(o["normal"])
    elif o["axis"] == "x":
        B, n = (o["base"], 0.0), (float(o["dir"]), 0.0)
    else:
        B, n = (0.0, o["base"]), (0.0, float(o["dir"]))
    ln = math.hypot(*n)
    n = (n[0] / ln, n[1] / ln)
    t = (-n[1], n[0])
    fp = sg.obstacle_footprint(o)
    ts = [(x - B[0]) * t[0] + (z - B[1]) * t[1] for x, z in fp]
    prof = sg.profile_points(o["profile"], o.get("y0", 0.0))
    for side, (t_face, sgn) in enumerate(((min(ts), -1.0), (max(ts), 1.0))):
        scale = 1.0
        if o["type"] == "sloped_transition":
            H = max(y for _, y in prof)
            x_side = B[0] + t[0] * t_face
            xa, xb = o["x"]
            h0, h1 = o["heights"]
            scale = (h0 + (h1 - h0) * (x_side - xa) / (xb - xa)) / H
        for k, ((d0, y0), (d1, y1)) in enumerate(zip(prof, prof[1:])):
            if d1 - d0 < 1e-6 or max(y0, y1) * scale < 1e-3:
                continue
            pts = []
            for tt in (t_face + sgn * off, t_face + sgn * (off + th)):
                for d, y in ((d0, y0), (d1, y1)):
                    x, z = B[0] + n[0] * d + t[0] * tt, B[1] + n[1] * d + t[1] * tt
                    pts.append((x, 0.0, z))
                    if y * scale > 1e-4:
                        pts.append((x, y * scale, z))
            sg.add_convex_solid(mesh, pts, f"obst_{o['id']}_side{side}_s{k:02d}_wood_white")


def surface_height(L: Dict[str, Any], x: float, z: float) -> float:
    """Height of the highest obstacle surface at (x, z), used to stand posts on ramps."""
    best = 0.0
    for o in L["obstacles"]:
        fp = sg.obstacle_footprint(o)
        if not point_in_poly((x, z), fp):
            continue
        if o["type"] == "deck":
            best = max(best, o["h"])
            continue
        if o["type"] == "transition":
            base = (o["base"], 0.0) if o["axis"] == "x" else (0.0, o["base"])
            nrm = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
        elif o["type"] == "face":
            base, nrm = tuple(o["base"]), tuple(o["normal"])
        else:
            continue
        ln = math.hypot(*nrm)
        d = ((x - base[0]) * nrm[0] + (z - base[1]) * nrm[1]) / ln
        prof = sg.profile_points(o["profile"], o.get("y0", 0.0))
        for (d0, y0), (d1, y1) in zip(prof, prof[1:]):
            if d0 <= d <= d1 and d1 > d0:
                best = max(best, y0 + (y1 - y0) * (d - d0) / (d1 - d0))
    return best


def point_in_poly(p: Tuple[float, float], poly) -> bool:
    x, z = p
    inside = False
    for i in range(len(poly)):
        (x0, z0), (x1, z1) = poly[i], poly[(i + 1) % len(poly)]
        if (z0 > z) != (z1 > z) and x < x0 + (x1 - x0) * (z - z0) / (z1 - z0):
            inside = not inside
    return inside


def build_surroundings(mesh: MeshBuilder, L: Dict[str, Any]) -> None:
    s = L["scenery"]
    le = s["lawn_extent"]
    sg.add_convex_solid(mesh, sg.box_pts(le["x"], (-0.20, -0.02), le["z"]), "scenery_lawn_grass", uv_scale=0.2)
    for k, r in enumerate(s.get("roads", [])):
        sg.add_strip(mesh, r["a"], r["b"], r["w"], (-0.10, 0.0), f"scenery_road_{k}_path_asphalt")
    for k, r in enumerate(s.get("footpaths", [])):
        sg.add_strip(mesh, r["a"], r["b"], r["w"], (-0.10, -0.006 - 0.0005 * k), f"scenery_footpath_{k}_path_asphalt")
    # football pitch: touch line and a small goal
    pt = s["pitch"]
    start = mesh.begin_group("scenery_pitch_lines_path_white_base")
    mesh.add_box((pt["x"][0], -0.012, sum(pt["z"]) / 2), (0.12, 0.012, pt["z"][1] - pt["z"][0]))
    mesh.end_group("scenery_pitch_lines_path_white_base", start)
    gl = pt["goal"]
    g = "scenery_pitch_goal_white"
    gz0, gz1 = gl["z"] - gl["width"] / 2, gl["z"] + gl["width"] / 2
    for gz in (gz0, gz1):
        mesh.add_cylinder((gl["x"], 0.0, gz), (gl["x"], gl["height"], gz), radius=0.05, segments=10, group_name=g)
    mesh.add_cylinder((gl["x"], gl["height"], gz0), (gl["x"], gl["height"], gz1), radius=0.05, segments=10, group_name=g)
    # ball-stop net: poles with top and bottom wires and a few horizontal lines
    bn = s["ball_net"]
    g = "scenery_ballnet_fence_metal"
    z = bn["z"][0]
    while z <= bn["z"][1] + 1e-6:
        mesh.add_cylinder((bn["x"], -0.05, z), (bn["x"], bn["height"], z), radius=0.04, segments=8, group_name=g)
        z += 5.0
    for hh in np.linspace(0.3, bn["height"], 8):
        mesh.add_cylinder((bn["x"], hh, bn["z"][0]), (bn["x"], hh, bn["z"][1]), radius=0.006, segments=5, group_name=g)
    # small white building with a gable roof
    th = s["toilet_house"]
    sg.add_convex_solid(mesh, sg.box_pts(th["x"], (0.0, th["h"]), th["z"]), "scenery_toilet_house_white_base_walls", uv_scale=0.25)
    xm = sum(th["x"]) / 2
    sg.add_convex_solid(mesh, sg.box_pts(th["x"], (th["h"],), th["z"]) + [(xm, th["h"] + 1.0, th["z"][0]), (xm, th["h"] + 1.0, th["z"][1])],
                        "scenery_toilet_house_roof")
    for bx, bz in s.get("bike_racks", []):
        sg.add_bike_rack(mesh, bx, bz)
    if "bin" in s:
        bx, bz = s["bin"]
        mesh.add_cylinder((bx, 0.0, bz), (bx, 0.9, bz), radius=0.22, segments=14, group_name="scenery_bin_red")
    for k, hr in enumerate(s.get("highrises", [])):
        sg.add_building(mesh, hr["x"], hr["z"], hr["h"], f"highrise_{k}_white_base", int(hr["h"] // 3))
    # trees: rows and a seeded wood on the left, never on the pad, paths or roads
    rng = random.Random(1999)
    pieces = L["pad"]["pieces"]

    def free(x: float, z: float) -> bool:
        for poly in pieces:
            cx = sum(p[0] for p in poly) / len(poly)
            cz = sum(p[1] for p in poly) / len(poly)
            grown = [(cx + (px - cx) * 1.0 + math.copysign(2.0, px - cx), cz + (pz - cz) * 1.0 + math.copysign(2.0, pz - cz)) for px, pz in poly]
            if point_in_poly((x, z), grown):
                return False
        for r in s.get("roads", []) + s.get("footpaths", []):
            (ax, az), (bx_, bz_) = r["a"], r["b"]
            dx, dz = bx_ - ax, bz_ - az
            t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
            if math.hypot(x - ax - t * dx, z - az - t * dz) < r["w"] / 2 + 2.0:
                return False
        if abs(x - s["ball_net"]["x"]) < 1.2:
            return False
        th_ = s["toilet_house"]
        return not (th_["x"][0] - 3 < x < th_["x"][1] + 3 and th_["z"][0] - 3 < z < th_["z"][1] + 3)

    trees: List[Tuple[float, float]] = []
    for row in s.get("tree_rows", []):
        (ax, az), (bx_, bz_) = row["a"], row["b"]
        n = max(1, int(math.hypot(bx_ - ax, bz_ - az) // row["step"]))
        for k in range(n + 1):
            x, z = ax + (bx_ - ax) * k / n, az + (bz_ - az) * k / n
            if free(x, z):
                trees.append((x, z))
    wd = s["woods_left"]
    placed = 0
    for _ in range(3000):
        if placed >= wd["count"]:
            break
        x, z = rng.uniform(*wd["x"]), rng.uniform(*wd["z"])
        if free(x, z) and all(math.hypot(x - a, z - b) > 3.6 for a, b in trees):
            trees.append((x, z))
            placed += 1
    for k, (x, z) in enumerate(trees):
        sg.add_tree(mesh, x, z, k)


def build_park(L: Dict[str, Any], include_scenery: bool = True) -> Tuple[MeshBuilder, List[Dict[str, Any]]]:
    mesh = MeshBuilder("OchtersumSkatepark")
    splines: List[Dict[str, Any]] = []
    p = L["pad"]
    for k, poly in enumerate(p["pieces"]):
        pts = [(x, -p["thickness"], z) for x, z in poly] + [(x, 0.0, z) for x, z in poly]
        sg.add_convex_solid(mesh, pts, f"pad_pavers_{k}")
    for o in L["obstacles"]:
        if o["type"] == "sloped_transition":
            add_sloped_transition(mesh, o)
        elif o["type"] == "wall":
            # closed wooden wall from the ground; footprint corners 0/3 at top[0], 1/2 at top[1]
            fp, (t0, t1) = o["footprint"], o["top"]
            tops = (t0, t1, t1, t0)
            sg.add_convex_solid(mesh, [(x, 0.0, z) for x, z in fp] + [(x, t, z) for (x, z), t in zip(fp, tops)],
                                f"obst_{o['id']}_{o.get('material', 'wood_grey')}")
        else:
            sg.build_obstacle(mesh, o, splines)
        add_side_panels(mesh, o)
    for r in L.get("railings", []):
        sg.add_railing(mesh, r)
    for r in L.get("handrails", []):
        add_handrail(mesh, r, lambda x, z: surface_height(L, x, z))
        splines.append({"id": f"{r['id']}", "type": "rail", "p0": r["p0"], "p1": r["p1"]})
    for e in L.get("grind_edges", []):
        splines.append({"id": e["id"], "type": e.get("type", "coping"), "p0": e["p0"], "p1": e["p1"]})
        if e.get("type", "coping") == "coping":
            r, dy = 0.03, 0.025
            a = (e["p0"][0], e["p0"][1] - dy, e["p0"][2])
            b = (e["p1"][0], e["p1"][1] - dy, e["p1"][2])
            mesh.add_cylinder(a, b, radius=r, segments=12, group_name=f"coping_{e['id']}_metal")
        elif e["type"] == "angle":
            sg.add_steel_angle(mesh, e)
    if include_scenery:
        build_surroundings(mesh, L)
    return mesh, splines


def render_blueprint(L: Dict[str, Any], path: str, S: float = 22.0) -> None:
    xs = [x for poly in L["pad"]["pieces"] for x, _ in poly]
    zs = [z for poly in L["pad"]["pieces"] for _, z in poly]
    m = 3.0
    x0, x1, z0, z1 = min(xs) - m, max(xs) + m, min(zs) - m, max(zs) + m
    img = Image.new("RGB", (int((x1 - x0) * S), int((z1 - z0) * S) + 40), (150, 190, 120))
    d = ImageDraw.Draw(img)

    def to(x: float, z: float) -> Tuple[float, float]:
        return ((x - x0) * S, (z1 - z) * S + 40)

    for poly in L["pad"]["pieces"]:
        d.polygon([to(x, z) for x, z in poly], fill=(176, 150, 140))
    for x in range(int(x0), int(x1) + 1):
        d.line([to(x, z0), to(x, z1)], fill=(160, 140, 132))
    for z in range(int(z0), int(z1) + 1):
        d.line([to(x0, z), to(x1, z)], fill=(160, 140, 132))
    for o in L["obstacles"]:
        fp = sg.obstacle_footprint(o)
        col = (96, 78, 70) if "wood" in o.get("material", "") else (196, 194, 188)
        if o["type"] == "wall":
            col = (200, 40, 40)
        d.polygon([to(x, z) for x, z in fp], fill=col, outline=(30, 30, 30))
    for e in L.get("grind_edges", []):
        d.line([to(e["p0"][0], e["p0"][2]), to(e["p1"][0], e["p1"][2])], fill=(240, 130, 20), width=3)
    for r in L.get("handrails", []):
        d.line([to(r["p0"][0], r["p0"][2]), to(r["p1"][0], r["p1"][2])], fill=(230, 60, 160), width=4)
    for o in L["obstacles"]:
        if o["type"] == "wall":
            a, b = o["footprint"][0], o["footprint"][1]
            d.line([to(*a), to(*b)], fill=(200, 40, 40), width=4)
    for r in L.get("railings", []):
        d.line([to(r["p0"][0], r["p0"][2]), to(r["p1"][0], r["p1"][2])], fill=(200, 40, 40), width=3)
    for o in L["obstacles"]:
        if o["id"].startswith("stair_step") or "divider" in o["id"] or o["type"] == "wall":
            continue
        fp = sg.obstacle_footprint(o)
        cx = sum(q[0] for q in fp) / len(fp)
        cz = sum(q[1] for q in fp) / len(fp)
        if o["type"] == "deck":
            label = f"{o['id']}\nh={o['h']} m"
        else:
            prof = sg.profile_points(o["profile"], o.get("y0", 0.0))
            label = f"{o['id']}\nmax {max(y for _, y in prof):.2f} m"
            if o["type"] == "sloped_transition":
                label = f"{o['id']}\n{o['heights'][0]:.2f} -> {o['heights'][1]:.2f} m"
            if o["type"] in ("transition", "sloped_transition"):
                nrm = (o["dir"], 0.0) if o["axis"] == "x" else (0.0, o["dir"])
            else:
                nrm = tuple(o["normal"])
            ln = math.hypot(*nrm)
            tip = (cx + nrm[0] / ln * 0.9, cz + nrm[1] / ln * 0.9)
            d.line([to(cx, cz), to(*tip)], fill=(250, 250, 250), width=3)
            tp = to(*tip)
            d.ellipse([tp[0] - 4, tp[1] - 4, tp[0] + 4, tp[1] + 4], fill=(250, 250, 250))
        lx, ly = to(cx, cz)
        d.text((lx - 30, ly + 6), label, fill=(0, 0, 0))
    sp = L["spawn_point"]
    c = to(sp["x"], sp["z"])
    d.ellipse([c[0] - 7, c[1] - 7, c[0] + 7, c[1] + 7], fill=(220, 30, 200))
    d.text((c[0] + 9, c[1] - 6), "Spawn", fill=(120, 0, 110))
    d.text((8, 6), "Skatepark Ochtersum (old wooden park) - after the owner's plan, up = north-west. 1 grid = 1 m.", fill=(0, 0, 0))
    d.text((8, 20), "Dark = wood, light = concrete. Arrow = rising direction (dot = high side). Orange = grind edges, pink = rails, red = closed wooden walls", fill=(0, 0, 0))
    img.save(path)


def main() -> None:
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as fh:
        L = json.load(fh)
    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)
    import generate_textures  # wood, slats, pavers
    generate_textures.generate_all(os.path.join(out, "textures"))

    mesh, splines = build_park(L)
    bad = []
    for name, start, count in mesh.groups:
        if name.startswith(("obst_", "pad_")):
            vol = sg.signed_volume(mesh, start, count)
            if vol <= 0:
                bad.append((name, vol))
    if bad:
        raise SystemExit(f"Inside-out solids: {bad}")

    export = mesh.mirrored_x()  # Unity negates X on import -> world == layout coordinates
    export.export_obj(os.path.join(out, "ochtersum_skatepark.obj"))
    mats = {name: ((*[c / 255 for c in sg.group_color(name)], 1.0), 0.0, 0.6) for name, _, _ in export.groups}
    export.export_glb(os.path.join(out, "ochtersum_skatepark.glb"), group_materials=mats)
    with open(os.path.join(out, "grind_splines.json"), "w", encoding="utf-8") as fh:
        json.dump({"map_scale": L["map_scale"], "spawn_point": L["spawn_point"], "grind_splines": splines}, fh, indent=1)

    render_blueprint(L, os.path.join(out, "ochtersum_blueprint.png"))
    rv = sg.render_view
    rv(mesh, (8.0, 1.7, -3.0), (-6.0, 1.0, 16.0), os.path.join(out, "preview_up_funbox_quarter_mannypads.png"),
       title="Looking up (north-west): funbox with pink rail, steep quarter, miniramp, manny pads (compare ref01)")
    rv(mesh, (-5.0, 1.7, -8.0), (-4.0, 1.0, 18.0), os.path.join(out, "preview_up_miniramp.png"),
       title="Towards the miniramp and the steep quarter (compare ref03, ref05)")
    rv(mesh, (-4.0, 1.4, 17.5), (6.0, 1.0, 17.5), os.path.join(out, "preview_miniramp_side.png"),
       title="Miniramp from the side (compare ref07)")
    rv(mesh, (4.5, 1.7, -4.0), (4.5, 0.8, -20.0), os.path.join(out, "preview_down_plateau.png"),
       title="Looking down (south-east) at the plateau: London gap, curb, stairs with bank and rail, curb, bank, flyout quarter, wallride (compare ref11, ref13)")
    rv(mesh, (4.5, 2.6, -21.0), (0.0, 0.5, 10.0), os.path.join(out, "preview_from_plateau.png"),
       title="From the plateau looking up (compare ref09)")
    rv(mesh, (34.0, 26.0, -30.0), (0.0, 0.0, 0.0), os.path.join(out, "preview_overview.png"), fov_deg=55.0,
       title="Overview (plan up = north-west is to the left of the image)")
    # Near-isometric views: far, high camera with a narrow field of view (almost parallel projection)
    rv(mesh, (0.0, 72.0, -72.0), (0.0, 0.0, 0.0), os.path.join(out, "iso_looking_up.png"), W=1100, H=1100, fov_deg=31.0, fog_dist=900.0,
       title="Isometric view looking up (north-west, plan up)")
    rv(mesh, (0.0, 72.0, 72.0), (0.0, 0.0, 0.0), os.path.join(out, "iso_looking_down.png"), W=1100, H=1100, fov_deg=31.0, fog_dist=900.0,
       title="Isometric view looking down (south-east, plan down)")
    rv(mesh, (78.0, 60.0, 0.0), (0.0, 0.0, 0.0), os.path.join(out, "iso_from_right.png"), W=1400, H=900, fov_deg=36.0, fog_dist=900.0,
       title="Isometric view turned 90 deg: from plan-right looking left (miniramp on the right, plateau on the left)")
    rv(mesh, (16.0, 7.0, -18.0), (-2.0, 0.0, 4.0), os.path.join(out, "Skatepark Ochtersum.png"), W=1024, H=576)
    print(f"[Ochtersum] {len(mesh.positions)} verts / {len(mesh.indices) // 3} tris, {len(splines)} grind splines, "
          f"{sum(1 for g in mesh.groups if g[0].startswith('obst_'))} obstacle solids -> {out}")


if __name__ == "__main__":
    main()
