"""Parametric 3D generator for Skatepark Bockenem (BMX Streets Custom Map).

Reads layout.json and generates:
- output/bockenem_skatepark.obj (grouped meshes for Unity/Blender import)
- output/bockenem_skatepark.glb (standalone glTF 2.0 preview mesh)
- output/grind_splines.json (start/end coordinates for rails, copings & ledges)
- output/bockenem_blueprint.png (dimensioned top-down plan view)
- output/asphalt_albedo.png, asphalt_normal.png, asphalt_hdrp_maskmap.png
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))

from mesh_utils import MeshBuilder, height_to_normal, pack_hdrp_mask_map


def rotate_xz(x: float, z: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return (x * c + z * s, -x * s + z * c)


def add_extruded_profile(
    mesh: MeshBuilder,
    profile_yz: List[Tuple[float, float]],
    width_x: float,
    origin: Tuple[float, float, float],
    rot_y_deg: float,
    group_name: str,
) -> None:
    """Extrude a closed 2D (z_local, y_local) ramp profile along local X [-w/2, +w/2]."""
    start = mesh.begin_group(group_name)
    ox, oy, oz = origin
    hx = width_x * 0.5

    def to_world(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        rx, rz = rotate_xz(lx, lz, rot_y_deg)
        return (ox + rx, oy + ly, oz + rz)

    def n_world(nx: float, ny: float, nz: float) -> Tuple[float, float, float]:
        rx, rz = rotate_xz(nx, nz, rot_y_deg)
        return (rx, ny, rz)

    n_pts = len(profile_yz)
    # Extruded strip around perimeter
    dist_acc = 0.0
    for i in range(n_pts):
        z0, y0 = profile_yz[i]
        z1, y1 = profile_yz[(i + 1) % n_pts]
        dz, dy = z1 - z0, y1 - y0
        seg_len = math.hypot(dz, dy)
        if seg_len < 1e-6:
            continue
        # Outward normal for clockwise profile in (z, y)
        nz_loc = -dy / seg_len
        ny_loc = dz / seg_len
        nw = n_world(0.0, ny_loc, nz_loc)

        v0 = mesh.add_vertex(to_world(-hx, y0, z0), nw, (0.0, dist_acc))
        v1 = mesh.add_vertex(to_world(hx, y0, z0), nw, (width_x, dist_acc))
        v2 = mesh.add_vertex(to_world(hx, y1, z1), nw, (width_x, dist_acc + seg_len))
        v3 = mesh.add_vertex(to_world(-hx, y1, z1), nw, (0.0, dist_acc + seg_len))
        mesh.add_quad(v0, v1, v2, v3)
        dist_acc += seg_len

    # Side caps via fan from profile centroid (valid for star-shaped ramp profiles)
    cz = sum(p[0] for p in profile_yz) / n_pts
    cy = sum(p[1] for p in profile_yz) / n_pts

    # Left cap (-hx, normal -X)
    n_left = n_world(-1.0, 0.0, 0.0)
    c_left = mesh.add_vertex(to_world(-hx, cy, cz), n_left, (cz, cy))
    ring_l = [mesh.add_vertex(to_world(-hx, y, z), n_left, (z, y)) for z, y in profile_yz]
    for i in range(n_pts):
        mesh.add_triangle(c_left, ring_l[i], ring_l[(i + 1) % n_pts])

    # Right cap (+hx, normal +X)
    n_right = n_world(1.0, 0.0, 0.0)
    c_right = mesh.add_vertex(to_world(hx, cy, cz), n_right, (cz, cy))
    ring_r = [mesh.add_vertex(to_world(hx, y, z), n_right, (z, y)) for z, y in profile_yz]
    for i in range(n_pts):
        mesh.add_triangle(c_right, ring_r[(i + 1) % n_pts], ring_r[i])

    mesh.end_group(group_name, start)


def build_quarter_pipe(
    mesh: MeshBuilder,
    qp: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    h = float(qp["height"])
    r = max(float(qp["radius"]), h + 0.05)
    deck = float(qp["deck_depth"])
    w = float(qp["width"])
    rot = float(qp["rot_y_deg"])
    ox, oz = float(qp["x"]), float(qp["z"])

    # Local +Z is the ride-in front lip, -Z is the rear deck.
    theta_max = math.acos(max(-1.0, min(1.0, (r - h) / r)))
    run_len = r * math.sin(theta_max)
    steps = 16

    profile: List[Tuple[float, float]] = []
    # Curve from bottom lip (z = +run_len, y = 0) up to coping (z = 0, y = h)
    for i in range(steps + 1):
        t = i / steps
        ang = theta_max * (1.0 - t)
        z_loc = r * math.sin(ang)
        y_loc = r - r * math.cos(ang)
        profile.append((z_loc, y_loc))
    # Rear deck & base
    profile.append((-deck, h))
    profile.append((-deck, 0.0))

    # Reverse so (z, y) winding gives outward normals
    profile.reverse()
    add_extruded_profile(mesh, profile, w, (ox, 0.0, oz), rot, qp["id"])

    # Steel coping tube along top lip (local z = 0, y = h)
    p0_xz = rotate_xz(-w * 0.5, 0.0, rot)
    p1_xz = rotate_xz(w * 0.5, 0.0, rot)
    p0 = (ox + p0_xz[0], h + 0.015, oz + p0_xz[1])
    p1 = (ox + p1_xz[0], h + 0.015, oz + p1_xz[1])
    mesh.add_cylinder(p0, p1, radius=0.032, segments=12, group_name=f"{qp['id']}_coping")
    splines.append({"id": f"{qp['id']}_coping", "type": "coping", "p0": list(p0), "p1": list(p1)})


def build_bank(mesh: MeshBuilder, bank: Dict[str, Any]) -> None:
    h = float(bank["height"])
    slope = float(bank["slope_length"])
    deck = float(bank["deck_depth"])
    w = float(bank["width"])
    rot = float(bank["rot_y_deg"])
    ox, oz = float(bank["x"]), float(bank["z"])

    profile = [
        (-deck, 0.0),
        (-deck, h),
        (0.0, h),
        (slope, 0.0),
    ]
    add_extruded_profile(mesh, profile, w, (ox, 0.0, oz), rot, bank["id"])


def build_funbox(
    mesh: MeshBuilder,
    fb: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    ox, oz = float(fb["x"]), float(fb["z"])
    dw = float(fb["deck_width_x"])
    dl = float(fb["deck_length_z"])
    h = float(fb["height"])
    rl = float(fb["ramp_length"])

    # Center flat deck box
    mesh.add_box((ox, h * 0.5, oz), (dw, h, dl), group_name=f"{fb['id']}_deck")

    # Left & right approach banks along X (-X and +X)
    west_profile = [(0.0, 0.0), (0.0, h), (rl, 0.0)]
    add_extruded_profile(mesh, west_profile, dl, (ox - dw * 0.5, 0.0, oz), -90.0, f"{fb['id']}_bank_west")
    add_extruded_profile(mesh, west_profile, dl, (ox + dw * 0.5, 0.0, oz), 90.0, f"{fb['id']}_bank_east")

    # Optional hubba ledge along the north (+Z / -Z) edge of the east bank
    if fb.get("has_hubba_ledge", True):
        ledge_h = 0.42
        ledge_w = 0.48
        lz = oz - dl * 0.5 + ledge_w * 0.5
        hubba_profile = [
            (0.0, 0.0),
            (0.0, h + ledge_h),
            (rl, ledge_h),
            (rl, 0.0),
        ]
        add_extruded_profile(mesh, hubba_profile, ledge_w, (ox + dw * 0.5, 0.0, lz), 90.0, f"{fb['id']}_hubba")
        p0 = (ox + dw * 0.5, h + ledge_h, lz)
        p1 = (ox + dw * 0.5 + rl, ledge_h, lz)
        splines.append({"id": f"{fb['id']}_hubba_edge", "type": "ledge", "p0": list(p0), "p1": list(p1)})

    # Optional down rail along the south side of the east bank
    if fb.get("has_down_rail", True):
        rz = oz + dl * 0.5 - 0.35
        r_start = (ox + dw * 0.5, h + 0.36, rz)
        r_end = (ox + dw * 0.5 + rl + 0.15, 0.36, rz)
        mesh.add_cylinder(r_start, r_end, radius=0.028, segments=12, group_name=f"{fb['id']}_rail")
        mesh.add_cylinder((r_start[0], h, rz), r_start, radius=0.022, segments=8, group_name=f"{fb['id']}_rail_post0")
        mesh.add_cylinder((r_end[0], 0.0, rz), r_end, radius=0.022, segments=8, group_name=f"{fb['id']}_rail_post1")
        splines.append({"id": f"{fb['id']}_down_rail", "type": "rail", "p0": list(r_start), "p1": list(r_end)})


def build_ledge(
    mesh: MeshBuilder,
    ledge: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    ox, oz = float(ledge["x"]), float(ledge["z"])
    lx, wz, h = float(ledge["length_x"]), float(ledge["width_z"]), float(ledge["height"])
    rot = float(ledge["rot_y_deg"])
    mesh.add_box((ox, h * 0.5, oz), (lx, h, wz), rot_y_deg=rot, group_name=ledge["id"])

    # Metal angle-iron coping strips on both long edges
    for side, sgn in (("front", 1.0), ("back", -1.0)):
        p0_xz = rotate_xz(-lx * 0.5, sgn * wz * 0.5, rot)
        p1_xz = rotate_xz(lx * 0.5, sgn * wz * 0.5, rot)
        p0 = (ox + p0_xz[0], h, oz + p0_xz[1])
        p1 = (ox + p1_xz[0], h, oz + p1_xz[1])
        splines.append({"id": f"{ledge['id']}_{side}", "type": "ledge", "p0": list(p0), "p1": list(p1)})


def build_flatbar(
    mesh: MeshBuilder,
    fb: Dict[str, Any],
    splines: List[Dict[str, Any]],
) -> None:
    ox, oz = float(fb["x"]), float(fb["z"])
    length = float(fb["length"])
    h = float(fb["height"])
    rad = float(fb.get("radius", 0.03))
    rot = float(fb["rot_y_deg"])

    p0_xz = rotate_xz(-length * 0.5, 0.0, rot)
    p1_xz = rotate_xz(length * 0.5, 0.0, rot)
    p0 = (ox + p0_xz[0], h, oz + p0_xz[1])
    p1 = (ox + p1_xz[0], h, oz + p1_xz[1])
    mesh.add_cylinder(p0, p1, radius=rad, segments=12, group_name=f"{fb['id']}_bar")

    for idx, t in enumerate((-0.44, 0.44)):
        px, pz = rotate_xz(length * t, 0.0, rot)
        mesh.add_cylinder((ox + px, 0.0, oz + pz), (ox + px, h, oz + pz), radius=0.022, segments=8, group_name=f"{fb['id']}_leg{idx}")
        mesh.add_box((ox + px, 0.015, oz + pz), (0.14, 0.03, 0.48), rot_y_deg=rot, group_name=f"{fb['id']}_foot{idx}")

    splines.append({"id": fb["id"], "type": "rail", "p0": list(p0), "p1": list(p1)})


def generate_asphalt_textures(out_dir: str, size: int = 1024) -> None:
    """Generate tileable weathered asphalt PBR textures (Albedo, Normal, HDRP MaskMap)."""
    rng = np.random.default_rng(42)
    base_noise = rng.random((size, size), dtype=np.float32)

    # Multi-octave tileable grain via FFT smoothing
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    freq = np.sqrt(fx * fx + fy * fy)

    spec = np.fft.fft2(base_noise)
    macro = np.real(np.fft.ifft2(spec * np.exp(-((freq * 16.0) ** 2)))).astype(np.float32)
    macro = (macro - macro.min()) / (macro.max() - macro.min() + 1e-6)

    pebble = np.real(np.fft.ifft2(spec * np.exp(-((freq * 2.2) ** 2)))).astype(np.float32)
    pebble = (pebble - pebble.min()) / (pebble.max() - pebble.min() + 1e-6)

    fine = rng.normal(0.5, 0.14, (size, size)).astype(np.float32)
    fine = np.clip(fine, 0.0, 1.0)

    height = np.clip(0.35 * macro + 0.45 * pebble + 0.20 * fine, 0.0, 1.0)

    # Dark charcoal-grey weathered asphalt with subtle aggregate speckles
    luma = 54.0 + macro * 20.0 + pebble * 26.0 + (fine - 0.5) * 24.0
    albedo = np.stack([luma * 0.98, luma * 0.99, luma * 1.03], axis=-1)
    albedo_img = Image.fromarray(np.clip(albedo, 0, 255).astype(np.uint8), mode="RGB")
    albedo_img.save(os.path.join(out_dir, "asphalt_albedo.png"))

    normal_img = height_to_normal(height, strength=3.5)
    normal_img.save(os.path.join(out_dir, "asphalt_normal.png"))

    metallic = np.zeros_like(height)
    ao = np.clip(0.65 + 0.35 * height, 0.0, 1.0)
    detail = np.ones_like(height) * 0.5
    roughness = np.clip(0.76 + (1.0 - macro) * 0.16, 0.0, 1.0)
    mask_img = pack_hdrp_mask_map(metallic, ao, detail, roughness)
    mask_img.save(os.path.join(out_dir, "asphalt_hdrp_maskmap.png"))


def render_blueprint(layout: Dict[str, Any], out_path: str) -> None:
    """Render a top-down dimensioned blueprint preview PNG for easy photo comparison."""
    w_img, h_img = 1400, 900
    img = Image.new("RGB", (w_img, h_img), (20, 24, 30))
    draw = ImageDraw.Draw(img)

    pad_w = float(layout["pad"]["width_x"])
    pad_l = float(layout["pad"]["length_z"])
    scale = min((w_img - 180) / pad_w, (h_img - 180) / pad_l)
    cx, cy = w_img * 0.5, h_img * 0.5

    def to_px(wx: float, wz: float) -> Tuple[float, float]:
        return (cx + wx * scale, cy + wz * scale)

    # 1m grid
    x0, y0 = to_px(-pad_w * 0.5, -pad_l * 0.5)
    x1, y1 = to_px(pad_w * 0.5, pad_l * 0.5)
    draw.rectangle([x0, y0, x1, y1], fill=(42, 46, 54), outline=(180, 190, 200), width=3)

    for gx in range(int(-pad_w // 2), int(pad_w // 2) + 1, 2):
        px, _ = to_px(gx, 0)
        draw.line([(px, y0), (px, y1)], fill=(55, 60, 70), width=1)
    for gz in range(int(-pad_l // 2), int(pad_l // 2) + 1, 2):
        _, py = to_px(0, gz)
        draw.line([(x0, py), (x1, py)], fill=(55, 60, 70), width=1)

    def draw_rect_rotated(ox: float, oz: float, rw: float, rl: float, rot_deg: float, fill: Tuple[int, int, int], label: str) -> None:
        corners = [(-rw * 0.5, -rl * 0.5), (rw * 0.5, -rl * 0.5), (rw * 0.5, rl * 0.5), (-rw * 0.5, rl * 0.5)]
        pts = []
        for lx, lz in corners:
            rx, rz = rotate_xz(lx, lz, rot_deg)
            pts.append(to_px(ox + rx, oz + rz))
        draw.polygon(pts, fill=fill, outline=(235, 240, 245))
        tx, ty = to_px(ox, oz)
        draw.text((tx - 35, ty - 6), label, fill=(255, 255, 255))

    for qp in layout.get("quarter_pipes", []):
        draw_rect_rotated(qp["x"], qp["z"], qp["width"], qp["deck_depth"] + 1.8, qp["rot_y_deg"], (64, 128, 175), qp["id"])
    for bk in layout.get("banks", []):
        draw_rect_rotated(bk["x"], bk["z"], bk["width"], bk["deck_depth"] + bk["slope_length"], bk["rot_y_deg"], (76, 150, 118), bk["id"])
    for fb in layout.get("funboxes", []):
        draw_rect_rotated(fb["x"], fb["z"], fb["deck_width_x"] + 2 * fb["ramp_length"], fb["deck_length_z"], 0.0, (175, 118, 62), fb["id"])
    for lg in layout.get("ledges", []):
        draw_rect_rotated(lg["x"], lg["z"], lg["length_x"], lg["width_z"], lg["rot_y_deg"], (140, 92, 165), lg["id"])
    for bar in layout.get("flatbars", []):
        draw_rect_rotated(bar["x"], bar["z"], bar["length"], 0.25, bar["rot_y_deg"], (220, 82, 82), bar["id"])

    sp = layout["spawn_point"]
    sx, sy = to_px(sp["x"], sp["z"])
    draw.ellipse([sx - 8, sy - 8, sx + 8, sy + 8], fill=(80, 235, 120), outline=(255, 255, 255), width=2)
    draw.text((sx + 12, sy - 6), "SPAWN", fill=(80, 235, 120))

    draw.text((28, 20), f"{layout['name']}  |  Pad: {pad_w:.1f}m x {pad_l:.1f}m  |  2m grid", fill=(230, 235, 240))
    draw.text((28, 42), f"Location: {layout['location']}  (Drop real photos into references/ to refine 1:1)", fill=(165, 175, 190))
    img.save(out_path)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(here, "output")
    os.makedirs(out_dir, exist_ok=True)

    with open(os.path.join(here, "layout.json"), "r", encoding="utf-8") as f:
        layout = json.load(f)

    mesh = MeshBuilder("BockenemSkatepark")
    splines: List[Dict[str, Any]] = []

    pad = layout["pad"]
    pw, pl, pt = float(pad["width_x"]), float(pad["length_z"]), float(pad["thickness"])
    ch = float(pad.get("curb_height", 0.14))

    # Main asphalt pad (top surface at Y = 0)
    mesh.add_box((0.0, -pt * 0.5, 0.0), (pw, pt, pl), uv_scale=0.5, group_name="asphalt_pad")

    # Perimeter concrete curbs
    mesh.add_box((0.0, ch * 0.5, -pl * 0.5 - 0.15), (pw + 0.6, ch, 0.3), group_name="curb_north")
    mesh.add_box((0.0, ch * 0.5, pl * 0.5 + 0.15), (pw + 0.6, ch, 0.3), group_name="curb_south")
    mesh.add_box((-pw * 0.5 - 0.15, ch * 0.5, 0.0), (0.3, ch, pl), group_name="curb_west")
    mesh.add_box((pw * 0.5 + 0.15, ch * 0.5, 0.0), (0.3, ch, pl), group_name="curb_east")

    for qp in layout.get("quarter_pipes", []):
        build_quarter_pipe(mesh, qp, splines)
    for bk in layout.get("banks", []):
        build_bank(mesh, bk)
    for fb in layout.get("funboxes", []):
        build_funbox(mesh, fb, splines)
    for lg in layout.get("ledges", []):
        build_ledge(mesh, lg, splines)
    for bar in layout.get("flatbars", []):
        build_flatbar(mesh, bar, splines)

    generate_asphalt_textures(out_dir)

    obj_path = os.path.join(out_dir, "bockenem_skatepark.obj")
    glb_path = os.path.join(out_dir, "bockenem_skatepark.glb")
    splines_path = os.path.join(out_dir, "grind_splines.json")
    blueprint_path = os.path.join(out_dir, "bockenem_blueprint.png")

    mesh.export_obj(obj_path)
    mesh.export_glb(glb_path, albedo_png_path=os.path.join(out_dir, "asphalt_albedo.png"), roughness=0.85)
    with open(splines_path, "w", encoding="utf-8") as f:
        json.dump({"spawn_point": layout["spawn_point"], "grind_splines": splines}, f, indent=2)
    render_blueprint(layout, blueprint_path)

    print(f"[Bockenem] Generated {len(mesh.positions)} verts, {len(mesh.indices)//3} tris, {len(splines)} grind splines -> {out_dir}")


if __name__ == "__main__":
    main()
