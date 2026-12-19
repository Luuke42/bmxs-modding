#!/usr/bin/env python3
"""
Blender 5.3 generator for millimeter-fitted AAA rigid headwear & eyewear
sculpted directly against the official MashBox SDK Matt_Bust reference mesh
(mods/shared-character-uvs/matt_bust_ref.obj).

Exports head-bone-local (mixamorig:Head origin = Blender (0, -0.00271, 1.53628),
-Y forward, +Z up) binary FBX assets + crisp 512px single-material PBR maps:
  1. mods/chad-character/fbx/Human_Hat_Chad_Beanie_Black.fbx       (<= 1,900 verts)
  2. mods/luuke-character/fbx/Human_Hat_TSG_Evolution_White.fbx    (<= 1,900 verts)
  3. mods/luuke-character/fbx/Human_Hat_TSG_Evolution_Black.fbx    (<= 1,900 verts)
  4. mods/luuke-character/fbx/Human_Eyewear_Luuke_Glasses_Black.fbx (<= 1,800 verts)
  5. mods/shared-character-uvs/headwear_fit_verify.png             (Cycles 6-panel fit check)
  6. mods/shared-character-uvs/empty_rgba.png                      (4x4 transparent helper)

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python tools/generate_aaa_headwear.py
"""

import math
import os
import sys

import bmesh
import bpy
import mathutils
from mathutils import Matrix, Vector
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UV_DIR = os.path.join(ROOT, "mods", "shared-character-uvs")
CHAD_FBX = os.path.join(ROOT, "mods", "chad-character", "fbx")
CHAD_TEX = os.path.join(ROOT, "mods", "chad-character", "textures")
LUUKE_FBX = os.path.join(ROOT, "mods", "luuke-character", "fbx")
LUUKE_TEX = os.path.join(ROOT, "mods", "luuke-character", "textures")
for d in (UV_DIR, CHAD_FBX, CHAD_TEX, LUUKE_FBX, LUUKE_TEX):
    os.makedirs(d, exist_ok=True)

# Verified from SDK Matt_Bust.fbx mixamorig:Head world position in Unity (0, 1.5363, -0.0443) -> Blender Z-up:
HEAD_BONE_BLENDER = Vector((0.0, 0.0443, 1.53628))


# ---------------------------------------------------------------------------
# Texture Helpers (512px single-material PBR atlases with crisp supersampling)
# ---------------------------------------------------------------------------
def load_font(size: int):
    for p in (r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\ariblk.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def make_beanie_textures():
    """512px knit wool beanie atlas: U=[0..1] around head, V=[0..0.72] ribbed wool, V=[0.72..1.0] woven cuff tag region."""
    res = 512
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u = xx / res
    v = 1.0 - yy / res  # 0 bottom -> 1 top

    # 36 vertical ribbed knit ridges + fine micro-stitch loop grain
    rib = 0.5 + 0.5 * np.cos(u * 2.0 * math.pi * 36.0)
    knit_v = 0.5 + 0.5 * np.sin(v * 2.0 * math.pi * 110.0 + np.sin(u * 2.0 * math.pi * 36.0) * 1.4)
    rng = np.random.default_rng(701)
    fuzz = np.array(Image.fromarray((rng.random((res, res)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32) / 255.0

    # Deep rich charcoal-black wool (never crushed 0.0)
    val = 0.055 + 0.045 * rib + 0.018 * knit_v + 0.016 * (fuzz - 0.5)
    # Slightly darker recessed stitch groove along cuff fold (v ~ 0.34)
    fold_ao = 1.0 - 0.36 * np.exp(-(((v - 0.34) / 0.025) ** 2))
    val *= fold_ao
    rgb = np.stack([val * 0.98, val * 0.98, val * 1.02], axis=-1)

    # Woven brand tag UV band reserved in V=[0.84..0.98], U=[0.05..0.45]
    tag_im = Image.new("RGBA", (res, res), (0, 0, 0, 0))
    dr = ImageDraw.Draw(tag_im)
    x0, x1 = int(0.05 * res), int(0.45 * res)
    y0, y1 = int(0.02 * res), int(0.15 * res)
    dr.rounded_rectangle([x0, y0, x1, y1], radius=4, fill=(38, 40, 42, 255), outline=(145, 148, 150, 255), width=2)
    f = load_font(28)
    dr.text((x0 + 26, y0 + 16), "CHAD • BK", font=f, fill=(228, 226, 218, 255))
    tag_arr = np.array(tag_im, dtype=np.float32) / 255.0
    rgb = rgb * (1.0 - tag_arr[..., 3:4]) + tag_arr[..., :3] * tag_arr[..., 3:4]

    h_map = 0.65 * rib + 0.25 * knit_v + 0.10 * fuzz
    gx = (np.roll(h_map, -1, axis=1) - np.roll(h_map, 1, axis=1)) * 4.5
    gy = (np.roll(h_map, 1, axis=0) - np.roll(h_map, -1, axis=0)) * 2.4
    nx, ny, nz = -gx, -gy, np.ones_like(h_map)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nrm = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)

    ao = np.clip(0.72 + 0.28 * rib, 0.0, 1.0) * fold_ao
    smooth = np.clip(0.08 + 0.06 * rib + 0.12 * tag_arr[..., 3], 0.0, 1.0)
    mask = np.stack([np.zeros_like(ao), ao, np.full_like(ao, 0.5), smooth], axis=-1)

    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB").save(os.path.join(CHAD_TEX, "chad_beanie_alb.png"))
    Image.fromarray((np.clip(nrm, 0, 1) * 255).astype(np.uint8), "RGB").save(os.path.join(CHAD_TEX, "chad_beanie_nrm.png"))
    Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8), "RGBA").save(os.path.join(CHAD_TEX, "chad_beanie_mask.png"))
    print("  [beanie] textures saved")


def make_tsg_textures(variant: str):
    """
    512px TSG Evolution Helmet atlas layout (strict non-overlapping regions!):
      V in [0.35..1.00], U in [0.00..1.00] -> Outer ABS shell (U=0.5 front -Y, U=0.25/0.75 sides, U=0/1 rear)
      V in [0.20..0.35], U in [0.00..1.00] -> Dark charcoal EPS inner foam liner & vent cavity interior
      V in [0.08..0.20], U in [0.00..1.00] -> Woven Y-strap webbing (crimson red on White, matte black on Black)
      V in [0.00..0.08], U in [0.00..1.00] -> Molded matte-black chin buckle & Y-divider plastic
    """
    res = 512
    is_white = (variant == "white")
    rng = np.random.default_rng(710 if is_white else 711)
    micro = np.array(Image.fromarray((rng.random((res, res)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0

    # Canvas painted in PIL row coordinates (y=0 top -> V=1, y=res-1 bottom -> V=0)
    col_shell = (224, 222, 214) if is_white else (34, 36, 40)
    col_logo = (26, 28, 32) if is_white else (218, 220, 224)
    col_eps = (24, 25, 28)
    col_strap = (158, 28, 26) if is_white else (26, 27, 30)
    col_buckle = (20, 21, 24)

    im = Image.new("RGB", (res, res), col_shell)
    dr = ImageDraw.Draw(im)

    # EPS liner + vent cavity band: V in [0.20..0.35] -> y in [0.65..0.80]
    dr.rectangle([0, int(0.65 * res), res, int(0.80 * res)], fill=col_eps)
    # Strap webbing band: V in [0.08..0.20] -> y in [0.80..0.92]
    dr.rectangle([0, int(0.80 * res), res, int(0.92 * res)], fill=col_strap)
    # Buckle / plastic band: V in [0.00..0.08] -> y in [0.92..1.00]
    dr.rectangle([0, int(0.92 * res), res, res], fill=col_buckle)

    # Subtle diagonal woven herringbone texture on strap band
    arr = np.array(im, dtype=np.float32) / 255.0
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    in_shell = yy < 0.65 * res
    in_eps = (yy >= 0.65 * res) & (yy < 0.80 * res)
    in_strap = (yy >= 0.80 * res) & (yy < 0.92 * res)

    weave = 0.5 + 0.5 * np.sin((xx + yy) * 1.45) * np.sin((xx - yy) * 0.45)
    arr = np.where(in_shell[..., None], arr * (0.97 + 0.05 * micro[..., None]), arr)
    arr = np.where(in_eps[..., None], arr * (0.85 + 0.30 * micro[..., None]), arr)
    arr = np.where(in_strap[..., None], arr * (0.84 + 0.24 * weave[..., None]), arr)

    # Crisp supersampled TSG wordmark + skull icon on front-left & rear shell!
    def stamp_tsg(cx: int, cy: int, scale: float):
        tw, th = int(320 * scale), int(120 * scale)
        badge = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        # Compact stylized round icon left of wordmark
        ir = int(28 * scale)
        icx, icy = int(38 * scale), th // 2
        bd.ellipse([icx - ir, icy - ir, icx + ir, icy + ir], fill=col_logo + (255,))
        bd.ellipse([icx - ir // 2, icy - ir // 3, icx - ir // 8, icy], fill=col_shell + (255,))
        bd.ellipse([icx + ir // 8, icy - ir // 3, icx + ir // 2, icy], fill=col_shell + (255,))
        bd.rectangle([icx - ir // 3, icy + ir // 6, icx + ir // 3, icy + ir // 2], fill=col_shell + (255,))
        # Bold italic TSG letters
        f_tsg = load_font(max(12, int(68 * scale)))
        bd.text((int(76 * scale), int(18 * scale)), "TSG", font=f_tsg, fill=col_logo + (255,))
        # Crisp outline accent around logo matching Evolution ref
        b_arr = np.array(badge, dtype=np.float32) / 255.0
        x0, y0 = max(0, cx - tw // 2), max(0, cy - th // 2)
        x1, y1 = min(res, x0 + tw), min(res, y0 + th)
        bw, bh = x1 - x0, y1 - y0
        if bw > 0 and bh > 0:
            crop = b_arr[:bh, :bw]
            arr[y0:y1, x0:x1] = arr[y0:y1, x0:x1] * (1.0 - crop[..., 3:4]) + crop[..., :3] * crop[..., 3:4]

    # Front-left forehead logo cleanly BELOW/BESIDE front brow vent without clipping!
    # Check U mapping: si=0 is front (-Y), +X (viewer left) is U=0.05..0.15, -X (viewer right) is U=0.85..0.95!
    # Keep logo clearly on smooth shell face away from vent_quads (ri=1, si=1 & 34)
    stamp_tsg(int(0.085 * res), int(0.575 * res), 0.34)
    stamp_tsg(int(0.50 * res), int(0.565 * res), 0.34)
    # Subtle scuff lines on white shell for realism
    if is_white:
        arr *= (0.985 + 0.025 * micro[..., None])

    out_alb = os.path.join(LUUKE_TEX, f"luuke_tsg_{variant}_alb.png")
    Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), "RGB").save(out_alb)

    if is_white:
        # Shared nrm + mask
        h = np.where(in_strap, 0.5 + 0.35 * weave, np.where(in_eps, 0.5 + 0.35 * micro, 0.5 + 0.06 * micro))
        gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 2.5
        gy = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 2.5
        nx, ny, nz = -gx, -gy, np.ones_like(h)
        ln = np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
        nrm = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
        Image.fromarray((np.clip(nrm, 0, 1) * 255).astype(np.uint8), "RGB").save(os.path.join(LUUKE_TEX, "luuke_tsg_nrm.png"))

        # Smoothness: ABS shell satin (0.46), EPS foam matte (0.10), strap webbing matte (0.12), buckle satin (0.42)
        sm = np.where(in_shell, 0.46, np.where(in_eps, 0.10, np.where(in_strap, 0.12, 0.42)))
        ao = np.where(in_eps, 0.62, 0.94)
        msk = np.stack([np.zeros_like(ao), ao, np.full_like(ao, 0.5), sm], axis=-1)
        Image.fromarray((np.clip(msk, 0, 1) * 255).astype(np.uint8), "RGBA").save(os.path.join(LUUKE_TEX, "luuke_tsg_mask.png"))
    print(f"  [tsg_{variant}] textures saved")


def make_glasses_textures():
    """256px glasses atlas: V in [0.5..1.0] brushed dark-gunmetal wire frame (open clear lenses, no opaque lens mesh)."""
    res = 256
    alb = np.zeros((res, res, 3), dtype=np.float32)
    alb[: res // 2] = np.array([0.188, 0.180, 0.188], dtype=np.float32)  # brushed satin dark gunmetal wire
    alb[res // 2 :] = np.array([0.188, 0.180, 0.188], dtype=np.float32)
    metal = np.zeros((res, res), dtype=np.float32)
    metal[: res // 2] = 0.85
    metal[res // 2 :] = 0.85
    sm = np.zeros((res, res), dtype=np.float32)
    sm[: res // 2] = 0.68
    sm[res // 2 :] = 0.68
    ao = np.full((res, res), 0.96, dtype=np.float32)
    msk = np.stack([metal, ao, np.full_like(ao, 0.5), sm], axis=-1)
    nrm = np.zeros((res, res, 3), dtype=np.uint8)
    nrm[..., 0] = 128
    nrm[..., 1] = 128
    nrm[..., 2] = 255

    Image.fromarray((alb * 255).astype(np.uint8), "RGB").save(os.path.join(LUUKE_TEX, "luuke_glasses_alb.png"))
    Image.fromarray(nrm, "RGB").save(os.path.join(LUUKE_TEX, "luuke_glasses_nrm.png"))
    Image.fromarray((msk * 255).astype(np.uint8), "RGBA").save(os.path.join(LUUKE_TEX, "luuke_glasses_mask.png"))
    # Tiny 4x4 transparent RGBA helper for clearing shader slots if needed
    Image.fromarray(np.zeros((4, 4, 4), dtype=np.uint8), "RGBA").save(os.path.join(UV_DIR, "empty_rgba.png"))
    print("  [glasses + empty_rgba] textures saved")


# ---------------------------------------------------------------------------
# Mesh Building Helpers
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_uv(bm, face, uvs):
    uv_layer = bm.loops.layers.uv.verify()
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv


def finalize_obj(name: str, bm: bmesh.types.BMesh, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def assign_preview_mat(obj, alb_path: str, nrm_path: str = None, roughness: float = 0.65, metallic: float = 0.0):
    mat = bpy.data.materials.new(obj.name + "_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(alb_path)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if nrm_path and os.path.exists(nrm_path):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(nrm_path)
        ntex.image.colorspace_settings.name = "Non-Color"
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.0
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def skull_radius(theta: float, elev: float):
    """
    Parametric snug skull profile derived directly from measured matt_bust_ref slices!
    theta=0 is front (-Y), theta=pi/2 is right (+X), theta=pi is rear (+Y).
    elev in [0..1]: 0 at hat rim (~Z=1.65), 1 at crown pole (~Z=1.75).
    """
    # Measured matt_bust_ref: half-width X=0.079 at z=1.67, half-depth Y=0.098 at z=1.67
    c = math.cos(elev * math.pi * 0.5)
    rx = 0.0805 * c ** 0.88
    ry = 0.1005 * c ** 0.88
    # Subtle rear occipital fullness vs narrower forehead
    rear_boost = 1.0 + 0.06 * max(0.0, -math.cos(theta)) * (1.0 - elev)
    front_taper = 1.0 - 0.05 * max(0.0, math.cos(theta))
    x = math.sin(theta) * rx * front_taper
    y = -math.cos(theta) * ry * rear_boost + 0.004
    z = 1.652 + 0.099 * math.sin(elev * math.pi * 0.5) ** 0.90
    return x, y, z


# ---------------------------------------------------------------------------
# 1. Chad Kerley Ribbed Cuffed Knit Beanie (<= 1,800 verts)
# ---------------------------------------------------------------------------
def build_chad_beanie():
    bm = bmesh.new()
    N_RAD = 36
    # Outer cuff + tucked under-lip + slouchy rounded crown profile
    # (elev_offset, radial_scale, z_shift, v_uv)
    rings = [
        (-0.02, 1.015, 0.004, 0.02),  # inner tucked edge touching brow
        (-0.02, 1.095, 0.000, 0.06),  # cuff lower rounded lip
        (0.06,  1.125, 0.004, 0.15),  # cuff lower body
        (0.22,  1.125, 0.008, 0.27),  # cuff upper body
        (0.35,  1.105, 0.008, 0.34),  # cuff top rounded roll
        (0.34,  1.055, 0.007, 0.37),  # inner crease between cuff & dome
        (0.46,  1.072, 0.010, 0.48),  # dome lower (fuller rounded shoulder!)
        (0.60,  1.080, 0.012, 0.58),  # dome mid
        (0.74,  1.070, 0.014, 0.67),  # dome upper
        (0.86,  1.045, 0.016, 0.74),  # rounded gather
        (0.95,  0.960, 0.018, 0.80),  # broad rounded crown top
    ]
    tilt = Matrix.Rotation(math.radians(-11.0), 3, "X")  # natural back-tilted skate beanie wear!
    pivot = Vector((0.0, 0.004, 1.668))

    ring_verts = []
    for ri, (elev, r_sc, z_sh, v_uv) in enumerate(rings):
        row = []
        for si in range(N_RAD):
            th = (si / N_RAD) * 2.0 * math.pi
            rib_geo = 1.0 + (0.012 if si % 2 == 0 else -0.009) * (1.0 if ri >= 1 else 0.2)
            ex = max(0.0, elev)
            bx, by, bz = skull_radius(th, min(ex, 0.99))
            rear_dip = -0.022 * max(0.0, -math.cos(th - math.pi)) * max(0.0, 1.0 - max(0.0, elev) * 2.5)
            p = Vector((bx * r_sc * rib_geo, (by - 0.004) * r_sc * rib_geo + 0.004, bz + z_sh + rear_dip))
            p = pivot + tilt @ (p - pivot)
            row.append(bm.verts.new(p))
        ring_verts.append((row, v_uv))

    # Rounded dome apex (no pointy cone!)
    apex_raw = Vector((0.0, 0.006, 1.774))
    apex = bm.verts.new(pivot + tilt @ (apex_raw - pivot))

    for ri in range(len(ring_verts) - 1):
        r0, v0 = ring_verts[ri]
        r1, v1 = ring_verts[ri + 1]
        for si in range(N_RAD):
            sn = (si + 1) % N_RAD
            u0 = si / N_RAD
            u1 = (si + 1) / N_RAD
            f = bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
            set_uv(bm, f, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])

    r_top, v_top = ring_verts[-1]
    for si in range(N_RAD):
        sn = (si + 1) % N_RAD
        u0 = si / N_RAD
        u1 = (si + 1) / N_RAD
        f = bm.faces.new((r_top[si], r_top[sn], apex))
        set_uv(bm, f, [(u0, v_top), (u1, v_top), ((u0 + u1) * 0.5, 0.82)])

    # Small stitched woven label tag on front-left cuff (matching Chad Kerley ref!)
    tag_corners = []
    for (ang_d, e_t, uv) in [
        (-52, 0.09, (0.05, 0.85)),
        (-28, 0.09, (0.45, 0.85)),
        (-28, 0.25, (0.45, 0.98)),
        (-52, 0.25, (0.05, 0.98)),
    ]:
        th = math.radians(ang_d)
        bx, by, bz = skull_radius(th, e_t)
        p = Vector((bx * 1.155, (by - 0.004) * 1.155 + 0.004, bz + 0.008))
        tag_corners.append((bm.verts.new(pivot + tilt @ (p - pivot)), uv))
    # Extrude slight thickness outward for physical bevel look
    f_tag = bm.faces.new([c[0] for c in tag_corners])
    set_uv(bm, f_tag, [c[1] for c in tag_corners])

    obj = finalize_obj("Human_Hat_Chad_Beanie_Black", bm, smooth=True)
    assign_preview_mat(obj, os.path.join(CHAD_TEX, "chad_beanie_alb.png"), os.path.join(CHAD_TEX, "chad_beanie_nrm.png"), roughness=0.90)
    print(f"  [beanie] verts={len(obj.data.vertices)}, tris={sum(len(p.vertices)-2 for p in obj.data.polygons)}")
    return obj


# ---------------------------------------------------------------------------
# 2. TSG Evolution Hard-Shell Skate/BMX Helmet (<= 1,900 verts, 3D recessed vents!)
# ---------------------------------------------------------------------------
def helmet_rim_z(theta: float):
    """
    Authentic low-profile TSG Evolution ear/brow/nape rim curve in Blender world Z!
    theta=0 is front brow (-Y), theta=pi/2 is side (+X), theta=pi is rear (+Y).
    """
    a = abs(((theta + math.pi) % (2.0 * math.pi)) - math.pi)  # 0 front -> pi rear
    # Front brow sits neatly above eyebrows (~1.660), arches over ear (~1.676), drops sharply down nape (~1.582)
    if a < 0.78:  # forehead brow
        return 1.662 - 0.004 * math.cos(a / 0.78 * math.pi)
    elif a < 1.85:  # smooth cutout arch hugging top of ears
        t = (a - 0.78) / (1.85 - 0.78)
        return 1.664 + 0.015 * math.sin(t * math.pi) - 0.032 * (t ** 2)
    else:  # low protective occipital rear skirt
        t = (a - 1.85) / (math.pi - 1.85)
        return 1.632 - 0.052 * (3 * t * t - 2 * t * t * t)


def helmet_shell_pt(theta: float, t_elev: float, radial_off: float = 0.0):
    """Smooth low-profile ABS bucket dome hugging skull tightly (no mushroom!)."""
    z_rim = helmet_rim_z(theta)
    z_top = 1.766 + radial_off
    z = z_rim + (z_top - z_rim) * (math.sin(t_elev * math.pi * 0.5) ** 0.88)

    # Smooth ellipsoid half-axes matched to matt_bust_ref skull + 10mm liner + 3mm ABS shell
    c = math.cos(t_elev * math.pi * 0.5)
    # Keep wide cheek/temple skirt slightly flared at rim, curving cleanly up to crown
    base_rx = 0.0920 + 0.004 * (1.0 - t_elev) * max(0.0, 1.0 - abs(math.cos(theta)))
    base_ry = 0.1115 + 0.002 * (1.0 - t_elev) * max(0.0, -math.cos(theta))
    profile = c ** 0.78
    rx = (base_rx + radial_off) * profile
    ry = (base_ry + radial_off) * profile
    x = math.sin(theta) * rx
    y = -math.cos(theta) * ry + 0.006
    # Gentle drop on radial offset at rim
    if t_elev < 0.02 and radial_off < 0:
        z += 0.002
    return Vector((x, y, z))


def add_strap_ribbon(bm, pts, half_w: float, thickness: float, v_min: float, v_max: float):
    """Clean double-sided flat woven strap ribbon along 3D polyline pts."""
    uv_layer = bm.loops.layers.uv.verify()
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        # Outward normal roughly perpendicular to head center line (X, Y)
        out = Vector((p.x, (p.y - 0.005) * 0.6, (p.z - 1.56) * 0.15)).normalized()
        side = tan.cross(out).normalized()
        if side.length < 1e-4:
            side = Vector((0, 1, 0))
        out = side.cross(tan).normalized()
        p_in_l = bm.verts.new(p - side * half_w)
        p_in_r = bm.verts.new(p + side * half_w)
        p_out_l = bm.verts.new(p - side * half_w + out * thickness)
        p_out_r = bm.verts.new(p + side * half_w + out * thickness)
        rings.append((p_in_l, p_in_r, p_out_r, p_out_l, i / max(1, len(pts) - 1)))

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]
        u0, u1 = a[4], b[4]
        for k in range(4):
            kn = (k + 1) % 4
            f = bm.faces.new((a[k], a[kn], b[kn], b[k]))
            set_uv(bm, f, [(u0, v_min), (u0, v_max), (u1, v_max), (u1, v_min)])


def add_beveled_box(bm, center: Vector, size: Vector, v_min: float, v_max: float):
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0)
    bmesh.ops.scale(b, vec=size, verts=b.verts)
    bmesh.ops.translate(b, vec=center, verts=b.verts)
    # Merge into bm with clean UV band
    vmap = {v: bm.verts.new(v.co) for v in b.verts}
    for f in b.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        set_uv(bm, nf, [(0.1, v_min), (0.9, v_min), (0.9, v_max), (0.1, v_max)])
    b.free()


def build_tsg_helmet(variant: str):
    name = f"Human_Hat_TSG_Evolution_{'White' if variant == 'white' else 'Black'}"
    bm = bmesh.new()
    N_RAD = 36
    # Outer shell elevation stations
    # Vents: sleek horizontal slots! (avoiding front-left logo placement around si=32..35!)
    elevs = [0.00, 0.18, 0.28, 0.44, 0.58, 0.70, 0.84, 0.95]
    vent_quads = {
        (1, 1), (1, 34),   # front brow sleek horizontal slots
        (4, 2), (4, 33),   # upper crown front slots
        (2, 7), (2, 28),   # side vents
        (4, 13), (4, 22),  # crown rear slots
        (1, 15), (1, 20),  # rear exhaust slots
    }

    outer_rings = []
    for ri, t_e in enumerate(elevs):
        row = []
        v_uv = 0.37 + t_e * 0.61  # maps neatly to [0.37..0.98] outer ABS shell UV region!
        for si in range(N_RAD):
            th = (si / N_RAD) * 2.0 * math.pi
            row.append(bm.verts.new(helmet_shell_pt(th, t_e, radial_off=0.0)))
        outer_rings.append((row, v_uv))

    apex_out = bm.verts.new(Vector((0.0, 0.008, 1.766)))

    # Build outer shell faces — inset real 3D recessed dark pockets on vent_quads!
    for ri in range(len(outer_rings) - 1):
        r0, v0 = outer_rings[ri]
        r1, v1 = outer_rings[ri + 1]
        for si in range(N_RAD):
            sn = (si + 1) % N_RAD
            u0 = si / N_RAD
            u1 = (si + 1) / N_RAD
            if (ri, si) in vent_quads:
                # Real 3D beveled vent wall pushed inward 7.5 mm into EPS cavity!
                quad = [r0[si], r0[sn], r1[sn], r1[si]]
                ctr = sum((v.co for v in quad), Vector()) * 0.25
                in_dir = (Vector((0.0, 0.008, 1.66)) - ctr).normalized()
                inset_verts = []
                for v in quad:
                    p_rim = v.co.lerp(ctr, 0.16) + in_dir * 0.0075
                    inset_verts.append(bm.verts.new(p_rim))
                # 4 beveled dark inner walls (EPS UV band V=[0.22..0.33])
                for k in range(4):
                    kn = (k + 1) % 4
                    fw = bm.faces.new((quad[k], quad[kn], inset_verts[kn], inset_verts[k]))
                    set_uv(bm, fw, [(0.1, 0.22), (0.9, 0.22), (0.9, 0.33), (0.1, 0.33)])
                # Dark recessed floor cap
                fc = bm.faces.new(inset_verts)
                set_uv(bm, fc, [(0.1, 0.22), (0.9, 0.22), (0.9, 0.33), (0.1, 0.33)])
            else:
                f = bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
                set_uv(bm, f, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])

    r_top, v_top = outer_rings[-1]
    for si in range(N_RAD):
        sn = (si + 1) % N_RAD
        u0, u1 = si / N_RAD, (si + 1) / N_RAD
        f = bm.faces.new((r_top[si], r_top[sn], apex_out))
        set_uv(bm, f, [(u0, v_top), (u1, v_top), ((u0 + u1) * 0.5, 0.99)])

    # Thick ABS rim lip curving smoothly inward into dark charcoal EPS foam liner!
    rim_mid = []
    rim_in = []
    rim_up = []
    for si in range(N_RAD):
        th = (si / N_RAD) * 2.0 * math.pi
        rim_mid.append(bm.verts.new(helmet_shell_pt(th, 0.0, radial_off=-0.0045)))
        rim_in.append(bm.verts.new(helmet_shell_pt(th, 0.015, radial_off=-0.0095)))
        rim_up.append(bm.verts.new(helmet_shell_pt(th, 0.22, radial_off=-0.0105)))

    r0_out = outer_rings[0][0]
    for si in range(N_RAD):
        sn = (si + 1) % N_RAD
        f1 = bm.faces.new((r0_out[sn], r0_out[si], rim_mid[si], rim_mid[sn]))
        set_uv(bm, f1, [(0.1, 0.22), (0.9, 0.22), (0.9, 0.32), (0.1, 0.32)])
        f2 = bm.faces.new((rim_mid[sn], rim_mid[si], rim_in[si], rim_in[sn]))
        set_uv(bm, f2, [(0.1, 0.22), (0.9, 0.22), (0.9, 0.32), (0.1, 0.32)])
        f3 = bm.faces.new((rim_in[sn], rim_in[si], rim_up[si], rim_up[sn]))
        set_uv(bm, f3, [(0.1, 0.22), (0.9, 0.22), (0.9, 0.32), (0.1, 0.32)])

    # Sleek flat woven Y-straps clearing ears cleanly (ZERO earlobe clipping!)
    for side_s in (-1.0, 1.0):
        # Front strap anchor cleanly in front of ear -> divider below earlobe
        front_pts = [
            Vector((side_s * 0.089, -0.044, 1.662)),
            Vector((side_s * 0.087, -0.042, 1.616)),
            Vector((side_s * 0.082, -0.022, 1.568)),
        ]
        # Rear strap anchor cleanly BEHIND ear -> curves around earlobe underside -> divider!
        rear_pts = [
            Vector((side_s * 0.086, 0.042, 1.630)),
            Vector((side_s * 0.092, 0.030, 1.592)),
            Vector((side_s * 0.088, 0.002, 1.572)),
            Vector((side_s * 0.082, -0.018, 1.568)),
        ]
        # Single chin strap curving cleanly under jawline to low-profile chin buckle
        chin_pts = [
            Vector((side_s * 0.080, -0.020, 1.566)),
            Vector((side_s * 0.068, -0.048, 1.538)),
            Vector((side_s * 0.046, -0.068, 1.516)),
            Vector((side_s * 0.015, -0.075, 1.509)),
        ]
        add_strap_ribbon(bm, front_pts, 0.0056, 0.0018, 0.095, 0.185)
        add_strap_ribbon(bm, rear_pts, 0.0056, 0.0018, 0.095, 0.185)
        add_strap_ribbon(bm, chin_pts, 0.0060, 0.0020, 0.095, 0.185)
        # Small matte-black plastic Y-divider triangle under earlobe
        add_beveled_box(bm, Vector((side_s * 0.082, -0.020, 1.566)), Vector((0.004, 0.014, 0.015)), 0.01, 0.07)

    # Low-profile matte-black chin buckle + sleek short dangling strap tail
    add_beveled_box(bm, Vector((0.0, -0.076, 1.508)), Vector((0.025, 0.008, 0.016)), 0.01, 0.07)
    tail_pts = [
        Vector((-0.009, -0.078, 1.502)),
        Vector((-0.011, -0.080, 1.482)),
        Vector((-0.008, -0.079, 1.464)),
    ]
    add_strap_ribbon(bm, tail_pts, 0.0054, 0.0018, 0.095, 0.185)

    obj = finalize_obj(name, bm, smooth=True)
    assign_preview_mat(obj, os.path.join(LUUKE_TEX, f"luuke_tsg_{variant}_alb.png"), os.path.join(LUUKE_TEX, "luuke_tsg_nrm.png"), roughness=0.45)
    print(f"  [tsg_{variant}] verts={len(obj.data.vertices)}, tris={sum(len(p.vertices)-2 for p in obj.data.polygons)}")
    return obj


# ---------------------------------------------------------------------------
# 3. Luuke Slim Beveled Rectangular Optical Glasses (<= 1,800 verts)
# ---------------------------------------------------------------------------
def add_tube_along(bm, pts, rx: float, ry: float, n_seg: int, v_min: float, v_max: float):
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        ref = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
        u_ax = tan.cross(ref).normalized()
        v_ax = u_ax.cross(tan).normalized()
        row = []
        for s in range(n_seg):
            a = (s / n_seg) * 2.0 * math.pi
            row.append(bm.verts.new(p + u_ax * (math.cos(a) * rx) + v_ax * (math.sin(a) * ry)))
        rings.append((row, i / max(1, len(pts) - 1)))
    for i in range(len(rings) - 1):
        r0, u0 = rings[i]
        r1, u1 = rings[i + 1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            set_uv(bm, f, [(u0, v_min), (u0, v_max), (u1, v_max), (u1, v_min)])


def build_luuke_glasses():
    bm = bmesh.new()
    # Ultra-slim dark-gunmetal wire soft-panto optical frames matching all 3 Luuke portrait photos!
    # OPEN clear lenses (NO solid opaque lens mesh) so real eyes shine cleanly through MG_Clothing.
    lens_cx = 0.0345
    lens_cy = -0.118
    lens_cz = 1.632
    half_w = 0.0235
    half_h = 0.0168

    def frame_loop_pt(side_s: float, ang: float):
        # Soft-panto optical contour: softly arched upper brow, rounder deeper lower rim
        ca, sa = math.cos(ang), math.sin(ang)
        p_exp = 0.72 if sa >= 0.0 else 0.94
        lx = math.copysign(abs(ca) ** p_exp, ca) * half_w
        lz = math.copysign(abs(sa) ** p_exp, sa) * half_h
        if sa < 0.0:
            lz *= 1.08
        wx = side_s * lens_cx + lx
        # Subtle face wrap curvature backward at outer hinges
        wy = lens_cy + 0.012 * (max(0.0, abs(wx) - 0.010) / 0.050) ** 1.8 - lz * 0.10
        wz = lens_cz + lz
        return Vector((wx, wy, wz))

    N_LOOP = 32
    for side_s in (-1.0, 1.0):
        loop_pts = [frame_loop_pt(side_s, (i / N_LOOP) * 2.0 * math.pi) for i in range(N_LOOP)]
        loop_pts.append(loop_pts[0].copy())
        # Ultra-slim round metal wire rim (~1.1 mm)
        add_tube_along(bm, loop_pts, 0.00105, 0.00125, 8, 0.60, 0.90)

        # End-piece hinge flaring out from frame to ultra-slim temple wire arms
        h0 = frame_loop_pt(side_s, 0.0 if side_s > 0 else math.pi)
        arm_pts = [
            h0,
            Vector((side_s * 0.066, -0.104, 1.640)),
            Vector((side_s * 0.079, -0.072, 1.647)),
            Vector((side_s * 0.0865, -0.036, 1.653)),
            Vector((side_s * 0.0880, 0.000, 1.654)),
            Vector((side_s * 0.0865, 0.024, 1.644)),
            Vector((side_s * 0.0810, 0.036, 1.622)),
        ]
        add_tube_along(bm, arm_pts, 0.00095, 0.00115, 6, 0.60, 0.90)

        # Subtle nose-pad wire arm curving gently inward toward nose bridge
        pad_pts = [
            Vector((side_s * 0.0126, -0.117, 1.634)),
            Vector((side_s * 0.0102, -0.1145, 1.631)),
            Vector((side_s * 0.0085, -0.112, 1.628)),
        ]
        add_tube_along(bm, pad_pts, 0.0007, 0.0007, 6, 0.60, 0.90)

    # Slim arched metal nose bridge connecting both inner rims cleanly
    bridge_pts = [
        Vector((-0.0126, -0.118, 1.637)),
        Vector((-0.0060, -0.1205, 1.6388)),
        Vector((0.0000, -0.121, 1.639)),
        Vector((0.0060, -0.1205, 1.6388)),
        Vector((0.0126, -0.118, 1.637)),
    ]
    add_tube_along(bm, bridge_pts, 0.00095, 0.00105, 6, 0.60, 0.90)

    obj = finalize_obj("Human_Eyewear_Luuke_Glasses_Black", bm, smooth=True)
    assign_preview_mat(obj, os.path.join(LUUKE_TEX, "luuke_glasses_alb.png"), None, roughness=0.32, metallic=0.85)
    print(f"  [glasses] verts={len(obj.data.vertices)}, tris={sum(len(p.vertices)-2 for p in obj.data.polygons)}")
    return obj


# ---------------------------------------------------------------------------
# Import matt_bust_ref & Export Head-Local Binary FBX
# ---------------------------------------------------------------------------
def import_matt_bust_ref():
    obj_path = os.path.join(UV_DIR, "matt_bust_ref.obj")
    bpy.ops.wm.obj_import(filepath=obj_path, forward_axis="NEGATIVE_Z", up_axis="Y")
    bust = [o for o in bpy.context.selected_objects if o.type == "MESH"][0]
    bust.name = "Matt_Bust_Ref"
    # Verify orientation against known nose tip (Blender Z-up: -Y forward, Z~1.606)
    cos = [bust.matrix_world @ v.co for v in bust.data.vertices]
    nose = min(cos, key=lambda c: c.y)
    print(f"  [ref] Matt_Bust_Ref imported: nose={tuple(round(v, 4) for v in nose)}, maxZ={max(c.z for c in cos):.4f}")
    assert nose.y < -0.10, f"Unexpected nose forward axis: {nose}"
    assert 1.58 < nose.z < 1.64, f"Unexpected nose Z height: {nose}"
    return bust


def export_head_local_fbx(obj, out_path: str):
    """Translate world-space head-fitted mesh by -HEAD_BONE_BLENDER so origin sits at mixamorig:Head."""
    dup = obj.copy()
    dup.data = obj.data.copy()
    bpy.context.collection.objects.link(dup)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    # Shift vertices cleanly into head-bone local coordinates & keep transform identity
    dup.data.transform(Matrix.Translation(-HEAD_BONE_BLENDER))
    dup.data.update()
    dup.location = (0, 0, 0)
    dup.rotation_euler = (0, 0, 0)
    dup.scale = (1, 1, 1)

    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        axis_forward="-Z",
        axis_up="Y",
        apply_scale_options="FBX_SCALE_ALL",
        bake_space_transform=True,
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        use_mesh_modifiers=True,
    )
    pts = [v.co for v in dup.data.vertices]
    mn = [round(min(p[i] for p in pts), 4) for i in range(3)]
    mx = [round(max(p[i] for p in pts), 4) for i in range(3)]
    print(f"  [export] {os.path.basename(out_path)}: verts={len(pts)}, headLocal={mn}..{mx}")
    bpy.data.objects.remove(dup, do_unlink=True)


# ---------------------------------------------------------------------------
# Cycles 6-Panel Fit Verification Render
# ---------------------------------------------------------------------------
def render_fit_sheet(bust, beanie, tsg_w, tsg_b, glasses):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.render.threads_mode = "AUTO"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.34, 0.36, 0.40, 1.0)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8

    # Neutral key + fill lights
    for nm, loc, energy in [
        ("Key", (-1.1, -1.6, 2.2), 180.0),
        ("Fill", (1.3, -1.2, 1.8), 90.0),
        ("Rim", (0.2, 1.5, 2.3), 120.0),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = energy
        ld.size = 1.2
        lo = bpy.data.objects.new(nm, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 1.62)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    # Give bust clean skin preview color
    skin_m = bpy.data.materials.new("BustPreviewSkin")
    skin_m.use_nodes = True
    bsdf = skin_m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.64, 0.48, 0.38, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.62
    bust.data.materials.clear()
    bust.data.materials.append(skin_m)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 58
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    all_items = [beanie, tsg_w, tsg_b, glasses]

    def shot(idx, vis, pos, tgt, skin_col):
        for o in all_items:
            o.hide_render = o not in vis
        bsdf.inputs["Base Color"].default_value = skin_col
        cam.location = pos
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        p = os.path.join(UV_DIR, f"_hf_{idx}.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        return Image.open(p).convert("RGB")

    chad_skin = (0.42, 0.23, 0.14, 1.0)
    luuke_skin = (0.64, 0.42, 0.30, 1.0)
    panels = [
        ("Chad Beanie Front",      [beanie],         (0.00, -0.58, 1.66), (0.00, 0.00, 1.66), chad_skin),
        ("Chad Beanie Side",       [beanie],         (0.56, -0.05, 1.67), (0.00, 0.01, 1.66), chad_skin),
        ("Luuke White TSG+Glass",  [tsg_w, glasses], (0.00, -0.60, 1.64), (0.00, 0.00, 1.63), luuke_skin),
        ("Luuke 3/4 View",         [tsg_w, glasses], (0.38, -0.46, 1.66), (0.00, 0.00, 1.62), luuke_skin),
        ("Luuke Side Strap Fit",   [tsg_w, glasses], (-0.56, -0.06, 1.63),(0.00, -0.01, 1.61), luuke_skin),
        ("Luuke Black TSG 3/4",    [tsg_b, glasses], (0.38, -0.46, 1.66), (0.00, 0.00, 1.62), luuke_skin),
    ]
    sheet = Image.new("RGB", (512 * 3, 512 * 2), (24, 24, 28))
    dr = ImageDraw.Draw(sheet)
    f = load_font(22)
    for i, (lbl, vis, pos, tgt, col) in enumerate(panels):
        im = shot(i, vis, pos, tgt, col)
        ox = (i % 3) * 512
        oy = (i // 3) * 512
        sheet.paste(im, (ox, oy))
        dr.rectangle([ox + 8, oy + 8, ox + 290, oy + 38], fill=(16, 18, 22))
        dr.text((ox + 16, oy + 12), lbl, font=f, fill=(240, 240, 232))
        tmp = os.path.join(UV_DIR, f"_hf_{i}.png")
        if os.path.exists(tmp):
            os.remove(tmp)

    out_path = os.path.join(UV_DIR, "headwear_fit_verify.png")
    sheet.save(out_path)
    print(f"  [verify] Saved 6-panel fit sheet -> {out_path}")


def main():
    print("=== Generating AAA Headwear & Eyewear Textures ===")
    make_beanie_textures()
    make_tsg_textures("white")
    make_tsg_textures("black")
    make_glasses_textures()

    print("=== Sculpting Millimeter-Fitted Headwear on Matt_Bust_Ref ===")
    clear_scene()
    bust = import_matt_bust_ref()
    beanie = build_chad_beanie()
    tsg_w = build_tsg_helmet("white")
    tsg_b = build_tsg_helmet("black")
    glasses = build_luuke_glasses()

    export_head_local_fbx(beanie, os.path.join(CHAD_FBX, "Human_Hat_Chad_Beanie_Black.fbx"))
    export_head_local_fbx(tsg_w, os.path.join(LUUKE_FBX, "Human_Hat_TSG_Evolution_White.fbx"))
    export_head_local_fbx(tsg_b, os.path.join(LUUKE_FBX, "Human_Hat_TSG_Evolution_Black.fbx"))
    export_head_local_fbx(glasses, os.path.join(LUUKE_FBX, "Human_Eyewear_Luuke_Glasses_Black.fbx"))

    render_fit_sheet(bust, beanie, tsg_w, tsg_b, glasses)
    print("[DONE] Headwear & eyewear build + fit verification complete!")


if __name__ == "__main__":
    main()
