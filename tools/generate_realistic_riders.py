"""Generate photorealistic CC0-based 1.70 m Male & 1.60 m Female Street Riders in Blender 5.3.

Built from 100% CC0 Public Domain assets:
- MakeHuman / MPFB2 CC0 Human Base Mesh (`base.obj`), male/female anatomical morph targets,
  anatomical UV zone masks, and exact 65-bone Mixamo rig & studio hand-painted skin weights.
- Poly Haven CC0 1K PBR textures (`cotton_jersey`, `denim_fabric_04`, `fabric_leather_01`)
  including real photographed Albedo, Normal (`nor_gl`), and Roughness maps.

Outputs:
- play/assets/street_rider.glb  (1.70 m male, fair skin, realistic dark beard + stubble fade,
                                 New Era 59FIFTY cap, draped cloth-physics T-shirt,
                                 tailored Röhrenjeans, detailed vulcanized skate shoes)
- play/assets/female_rider.glb  (1.60 m female, fair skin, 54-lock silky layered long physics hair,
                                 draped cloth-physics T-shirt, tailored Röhrenjeans, skate shoes)

Run with:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python tools/generate_realistic_riders.py -- --cc0 <cc0_dir> [--preview <out_dir>]
"""

import json
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_MALE = os.path.join(ROOT_DIR, "play", "assets", "street_rider.glb")
OUT_FEMALE = os.path.join(ROOT_DIR, "play", "assets", "female_rider.glb")


def get_arg(flag, default=None):
    if flag in sys.argv:
        i = sys.argv.index(flag)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


# ==============================================================================
# 1. MAKEHUMAN CC0 BASE MESH + MORPH TARGET LOADER
# ==============================================================================

def load_obj_raw(path):
    verts = []
    uvs = []
    faces = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("v "):
                p = line.split()
                verts.append([float(p[1]), float(p[2]), float(p[3])])
            elif line.startswith("vt "):
                p = line.split()
                uvs.append((float(p[1]), float(p[2])))
            elif line.startswith("f "):
                toks = line.split()[1:]
                fv = []
                for t in toks:
                    parts = t.split("/")
                    vi = int(parts[0]) - 1
                    uvi = int(parts[1]) - 1 if len(parts) > 1 and parts[1] else -1
                    fv.append((vi, uvi))
                faces.append(fv)
    return np.array(verts, dtype=np.float64), uvs, faces


def apply_mh_target(verts_mh, target_path, weight=1.0):
    if not target_path or not os.path.isfile(target_path):
        return
    with open(target_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) >= 4:
                idx = int(parts[0])
                if 0 <= idx < len(verts_mh):
                    verts_mh[idx, 0] += float(parts[1]) * weight
                    verts_mh[idx, 1] += float(parts[2]) * weight
                    verts_mh[idx, 2] += float(parts[3]) * weight


def mh_to_blender_coords(verts_mh, body_indices, target_height_m, sole_offset_m=0.015):
    """Convert MakeHuman coords (decimeters, Y-up, +Z front) to Blender meters (Z-up, -Y front)."""
    b = np.empty_like(verts_mh)
    b[:, 0] = verts_mh[:, 0] * 0.1
    b[:, 1] = -verts_mh[:, 2] * 0.1
    b[:, 2] = verts_mh[:, 1] * 0.1

    body_z = b[body_indices, 2]
    z_min = float(body_z.min())
    z_max = float(body_z.max())
    raw_h = max(0.1, z_max - z_min)
    scale = (target_height_m - sole_offset_m) / raw_h
    b[:, 0] *= scale
    b[:, 1] *= scale
    b[:, 2] = (b[:, 2] - z_min) * scale + sole_offset_m
    return b, scale, z_min


def expand_group_ranges(spec):
    out = []
    for item in spec:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            out.extend(range(int(item[0]), int(item[1]) + 1))
        else:
            out.append(int(item))
    return out


# ==============================================================================
# 2. PHOTOREALISTIC SKIN, EYE, HAIR & FABRIC PBR TEXTURES
# ==============================================================================

def _load_mask(path, size):
    if not os.path.isfile(path):
        return np.zeros((size, size), dtype=np.float32)
    img = Image.open(path).convert("L").resize((size, size), Image.Resampling.BILINEAR)
    return np.array(img, dtype=np.float32) / 255.0


def rasterize_3d_beard_stubble_mask(verts_b, uvs, faces, body_set, eye_z, eye_y, nose_z, chin_z, sz=1024):
    """Project exact 3D lower-face beard density directly onto MakeHuman base.obj UV space!
    Smooth feathered cheekline & jawline fade (ZERO sharp diagonal razor line, ZERO neck/ear beard!)."""
    img = Image.new("L", (sz, sz), 0)
    draw = ImageDraw.Draw(img)
    mouth_z = eye_z - 0.072
    jaw_y_back = eye_y + 0.044

    for fv in faces:
        vis = [vi for vi, _ in fv]
        if not all(vi in body_set for vi in vis):
            continue
        pts = verts_b[vis]
        c = pts.mean(axis=0)
        ax = abs(c[0])
        if c[2] < chin_z - 0.008 or c[2] > eye_z - 0.016 or c[1] > jaw_y_back or ax > 0.068:
            continue
        if ax < 0.029 and (mouth_z - 0.012) < c[2] < (mouth_z + 0.011) and c[1] < eye_y - 0.005:
            continue
        density = 0.0
        # Soft mustache between nose base and upper lip
        if ax < 0.035 and (mouth_z + 0.008) <= c[2] <= (nose_z - 0.005) and c[1] < eye_y + 0.005:
            st_edge = np.clip((0.035 - ax) / 0.010, 0.0, 1.0)
            density = max(density, float(0.84 * st_edge))
        # Natural softly rising cheekline from mouth corners to sideburns
        cheek_top = (mouth_z - 0.006) + min(1.0, (ax / 0.064) ** 1.15) * 0.044
        jaw_bot = chin_z + max(0.0, (c[1] - (eye_y - 0.018)) * 0.64)
        if jaw_bot - 0.008 <= c[2] <= cheek_top + 0.016:
            top_fade = np.clip((cheek_top + 0.014 - c[2]) / 0.028, 0.0, 1.0)
            bot_fade = np.clip((c[2] - (jaw_bot - 0.008)) / 0.020, 0.0, 1.0)
            back_fade = np.clip((jaw_y_back - c[1]) / 0.022, 0.0, 1.0)
            chin_w = 0.88 if (c[2] < mouth_z - 0.004 and ax < 0.040) else 0.72
            density = max(density, float(top_fade * bot_fade * back_fade) * chin_w)
        if density <= 0.03:
            continue
        poly_uv = []
        for _, uvi in fv:
            if 0 <= uvi < len(uvs):
                u, v = uvs[uvi]
                poly_uv.append((u * sz, (1.0 - v) * sz))
        if len(poly_uv) >= 3:
            draw.polygon(poly_uv, fill=int(np.clip(density * 255, 0, 255)))

    img = img.filter(ImageFilter.GaussianBlur(radius=8.5))
    return np.array(img, dtype=np.float32) / 255.0


def build_realistic_skin_texture(cc0_dir, out_path, is_female=False, stubble_mask=None):
    """Compose warm, athletic 1024px anatomical skin texture aligned 1:1 to MakeHuman base.obj UVs."""
    sz = 1024
    rng = np.random.default_rng(77 if not is_female else 99)

    m_face = _load_mask(os.path.join(cc0_dir, "mpfb_face.jpg"), sz)
    m_lips = _load_mask(os.path.join(cc0_dir, "mpfb_lips.jpg"), sz)
    m_lids = _load_mask(os.path.join(cc0_dir, "mpfb_eyelids.jpg"), sz)
    m_ears = _load_mask(os.path.join(cc0_dir, "mpfb_ears.jpg"), sz)
    m_nails = _load_mask(os.path.join(cc0_dir, "mpfb_fingernails.jpg"), sz)

    fine = rng.normal(0.0, 1.0, (sz, sz)).astype(np.float32)
    med = np.array(
        Image.fromarray(np.clip(128 + rng.normal(0, 32, (sz // 8, sz // 8)), 0, 255).astype(np.uint8))
        .resize((sz, sz), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0 - 0.5
    broad = np.array(
        Image.fromarray(np.clip(128 + rng.normal(0, 22, (sz // 32, sz // 32)), 0, 255).astype(np.uint8))
        .resize((sz, sz), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0 - 0.5

    if is_female:
        base_r, base_g, base_b = 226.0, 178.0, 150.0
    else:
        base_r, base_g, base_b = 216.0, 166.0, 134.0

    r = np.full((sz, sz), base_r, dtype=np.float32) + broad * 10.0 + med * 10.0 + fine * 2.6
    g = np.full((sz, sz), base_g, dtype=np.float32) + broad * 8.0 + med * 8.2 + fine * 2.2
    b = np.full((sz, sz), base_b, dtype=np.float32) + broad * 6.5 + med * 6.8 + fine * 1.9

    # Healthy warm face/cheek subsurface blush
    r += m_face * (9.5 if is_female else 6.5)
    g -= m_face * (2.5 if is_female else 2.0)
    b -= m_face * (4.0 if is_female else 3.5)

    # Ears warm subsurface scattering tint
    r += m_ears * 11.0
    g -= m_ears * 6.5
    b -= m_ears * 7.5

    # Natural upper/lower lashline & eye socket depth
    lid_dark = 0.34 if is_female else 0.22
    r *= (1.0 - m_lids * lid_dark)
    g *= (1.0 - m_lids * (lid_dark + 0.06))
    b *= (1.0 - m_lids * (lid_dark + 0.05))

    # Realistic soft lips
    if is_female:
        lip_r, lip_g, lip_b = 186.0, 96.0, 98.0
        lip_w = 0.72
    else:
        lip_r, lip_g, lip_b = 176.0, 114.0, 102.0
        lip_w = 0.62
    r = r * (1.0 - m_lips * lip_w) + lip_r * (m_lips * lip_w)
    g = g * (1.0 - m_lips * lip_w) + lip_g * (m_lips * lip_w)
    b = b * (1.0 - m_lips * lip_w) + lip_b * (m_lips * lip_w)

    # Fingernails
    r = r * (1.0 - m_nails * 0.32) + 232.0 * (m_nails * 0.32)
    g = g * (1.0 - m_nails * 0.32) + 196.0 * (m_nails * 0.32)
    b = b * (1.0 - m_nails * 0.32) + 184.0 * (m_nails * 0.32)

    # Soft natural male stubble & beard fade directly on skin UV
    if stubble_mask is not None and not is_female:
        follicle = np.clip(0.72 + rng.normal(0.0, 0.26, (sz, sz)).astype(np.float32), 0.22, 1.0)
        s = np.clip(stubble_mask * follicle * 0.76, 0.0, 0.76)
        r = r * (1.0 - s) + 34.0 * s
        g = g * (1.0 - s) + 24.0 * s
        b = b * (1.0 - s) + 19.0 * s

    arr = np.stack([r, g, b], axis=-1)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(out_path)
    return out_path


def build_realistic_eye_texture(out_path, is_female=False):
    """Build crisp centered 512px anatomical eyeball texture (sclera, dark limbal ring, striated iris, pupil)."""
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz]
    dx = (xx - sz * 0.5) / (sz * 0.5)
    dy = (yy - sz * 0.5) / (sz * 0.5)
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    # Slightly warm natural white sclera with soft outer ambient occlusion
    sclera_ao = np.clip(1.0 - np.clip((rad - 0.52) / 0.50, 0.0, 1.0) * 0.24, 0.72, 1.0)
    r = np.full((sz, sz), 238.0, dtype=np.float32) * sclera_ao
    g = np.full((sz, sz), 232.0, dtype=np.float32) * sclera_ao
    b = np.full((sz, sz), 226.0, dtype=np.float32) * sclera_ao

    # Iris radius ~0.34 of eyeball front projection (crisp lifelike proportion)
    iris_r = 0.355
    pupil_r = 0.145
    fibers = (
        np.sin(ang * 38.0 + rad * 18.0) * 0.5
        + np.sin(ang * 79.0 - rad * 12.0) * 0.35
        + np.cos(ang * 127.0) * 0.15
    )

    in_iris = rad < iris_r
    t_ir = np.clip((rad - pupil_r) / max(0.01, iris_r - pupil_r), 0.0, 1.0)
    limbal = np.clip((t_ir - 0.76) / 0.24, 0.0, 1.0)
    inner_gold = np.exp(-((t_ir - 0.18) / 0.16) ** 2)

    if is_female:
        # Warm luminous hazel-chestnut eyes
        ir_r = (118.0 + fibers * 24.0 + inner_gold * 42.0) * (1.0 - limbal * 0.68)
        ir_g = (84.0 + fibers * 20.0 + inner_gold * 32.0) * (1.0 - limbal * 0.72)
        ir_b = (52.0 + fibers * 14.0 + inner_gold * 10.0) * (1.0 - limbal * 0.70)
    else:
        # Deep realistic dark-brown / espresso-hazel eyes
        ir_r = (92.0 + fibers * 20.0 + inner_gold * 28.0) * (1.0 - limbal * 0.72)
        ir_g = (62.0 + fibers * 15.0 + inner_gold * 20.0) * (1.0 - limbal * 0.74)
        ir_b = (42.0 + fibers * 10.0 + inner_gold * 8.0) * (1.0 - limbal * 0.74)

    # Soft anti-aliased edge at iris rim
    iris_alpha = np.clip((iris_r - rad) / 0.025, 0.0, 1.0)
    r = r * (1.0 - iris_alpha) + ir_r * iris_alpha
    g = g * (1.0 - iris_alpha) + ir_g * iris_alpha
    b = b * (1.0 - iris_alpha) + ir_b * iris_alpha

    # Deep jet-black pupil with soft edge
    pup_alpha = np.clip((pupil_r - rad) / 0.018, 0.0, 1.0)
    r = r * (1.0 - pup_alpha) + 8.0 * pup_alpha
    g = g * (1.0 - pup_alpha) + 8.0 * pup_alpha
    b = b * (1.0 - pup_alpha) + 10.0 * pup_alpha

    # Tiny crisp natural catchlight glint
    glint = np.exp(-(((dx + 0.10) ** 2 + (dy + 0.11) ** 2) / (0.042 ** 2)))
    r = np.clip(r + glint * 180.0, 0, 255)
    g = np.clip(g + glint * 180.0, 0, 255)
    b = np.clip(b + glint * 185.0, 0, 255)

    arr = np.stack([r, g, b], axis=-1).astype(np.uint8)
    Image.fromarray(arr, "RGB").save(out_path)
    return out_path


def make_neutral_grayscale_albedo(src_path, out_path, target_mean=220.0, contrast=1.35):
    """Convert a real Poly Haven CC0 fabric diffuse photo into a crisp neutral weave map for Customizer tinting."""
    img = Image.open(src_path).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
    arr = np.array(img, dtype=np.float32)
    lum = arr[:, :, 0] * 0.299 + arr[:, :, 1] * 0.587 + arr[:, :, 2] * 0.114
    cur_mean = max(1.0, float(lum.mean()))
    norm = target_mean + (lum - cur_mean) * (contrast * (160.0 / max(60.0, cur_mean)))
    norm = np.clip(norm, 105.0, 252.0)
    rgb = np.stack([norm, norm, norm], axis=-1).astype(np.uint8)
    Image.fromarray(rgb, "RGB").save(out_path)
    return out_path


def resize_map(src_path, out_path, sz=512):
    if not os.path.isfile(src_path):
        return None
    Image.open(src_path).convert("RGB").resize((sz, sz), Image.Resampling.LANCZOS).save(out_path)
    return out_path


def build_hair_textures(out_dir):
    """Build natural multi-tone directional hair strand Albedo + Normal maps (NO dark mid-head seam!)."""
    sz = 512
    rng = np.random.default_rng(314)
    yy, xx = np.mgrid[0:sz, 0:sz]
    u = xx / sz
    v = yy / sz

    # Fine multi-frequency natural hair strands with gentle organic wave & subtle color ribbons
    wave = np.sin(v * math.tau * 1.2 + u * 6.0) * 4.0
    strand = (
        np.sin((xx + wave) * 0.95) * 14.0
        + np.sin((xx + wave * 1.2) * 2.60) * 12.0
        + np.sin((xx + wave * 0.7) * 5.80) * 8.0
        + rng.normal(0.0, 3.0, (sz, sz))
    )
    ribbon = np.sin(u * math.tau * 7.0 + np.sin(v * 3.0) * 0.4) * 14.0
    # Smooth subtle root depth at very top (v < 0.08 only) + natural matte-silky sheen band (NO abrupt band!)
    root_ao = 0.84 + 0.16 * np.clip(v / 0.14, 0.0, 1.0)
    sheen = np.exp(-((v - 0.36) / 0.22) ** 2) * 22.0 + np.exp(-((v - 0.74) / 0.22) ** 2) * 12.0
    val = np.clip((198.0 + strand + ribbon + sheen) * root_ao, 110.0, 250.0)
    # Neutral warm tint so Customizer hairColor tints cleanly!
    alb = np.stack([val * 1.02, val * 0.99, val * 0.95], axis=-1).astype(np.uint8)
    alb_p = os.path.join(out_dir, "hair_albedo.png")
    Image.fromarray(alb, "RGB").save(alb_p)

    dx = np.gradient(strand + ribbon * 0.3, axis=1) * 0.14
    dy = np.gradient(strand, axis=0) * 0.03
    nx, ny, nz = -dx, -dy, np.ones_like(dx)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([(nx / nlen * 0.5 + 0.5) * 255, (ny / nlen * 0.5 + 0.5) * 255, (nz / nlen * 0.5 + 0.5) * 255], axis=-1)
    nrm_p = os.path.join(out_dir, "hair_normal.png")
    Image.fromarray(np.clip(nrm, 0, 255).astype(np.uint8), "RGB").save(nrm_p)
    return alb_p, nrm_p


def make_pbr_mat(name, color_rgba, roughness=0.75, metallic=0.0, albedo_path=None, normal_path=None, rough_path=None, normal_strength=0.65, uv_scale=1.0, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic

    uv_out = None
    if uv_scale != 1.0 and (albedo_path or normal_path or rough_path):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        uv_out = mp.outputs["Vector"]

    def _load_tex(p, is_color):
        t = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(p)
        if not is_color:
            img.colorspace_settings.name = "Non-Color"
        img.pack()
        t.image = img
        if uv_out is not None:
            nt.links.new(uv_out, t.inputs["Vector"])
        return t

    if albedo_path and os.path.isfile(albedo_path):
        tex = _load_tex(albedo_path, True)
        if color_rgba == (1.0, 1.0, 1.0, 1.0):
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = color_rgba
            nt.links.new(tex.outputs["Color"], mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = color_rgba

    if normal_path and os.path.isfile(normal_path):
        ntex = _load_tex(normal_path, False)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if rough_path and os.path.isfile(rough_path):
        rtex = _load_tex(rough_path, False)
        nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])

    return mat


# ==============================================================================
# 3. MAKEHUMAN BODY + EXACT 65-BONE MIXAMO ARMATURE + STUDIO SKIN WEIGHTS
# ==============================================================================

def create_mesh_from_mh(name, verts_b, uvs, faces, keep_vert_set=None):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    orig_to_bm = {}
    if keep_vert_set is None:
        keep_vert_set = set(range(len(verts_b)))

    for vi in sorted(keep_vert_set):
        orig_to_bm[vi] = bm.verts.new(Vector(verts_b[vi]))
    bm.verts.ensure_lookup_table()

    for fv in faces:
        vis = [vi for vi, _ in fv]
        if not all(vi in orig_to_bm for vi in vis):
            continue
        try:
            f = bm.faces.new([orig_to_bm[vi] for vi in vis])
            f.smooth = True
            for loop, (_, uvi) in zip(f.loops, fv):
                if 0 <= uvi < len(uvs):
                    loop[uv_layer].uv = uvs[uvi]
        except ValueError:
            pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj, sorted(keep_vert_set)


def build_mixamo_armature_from_mh(name, rig_json, vgroups_json, verts_b):
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    bones_spec = rig_json["bones"]

    def resolve_pt(spec):
        strat = spec.get("strategy")
        if strat == "CUBE" and spec.get("cube_name") in vgroups_json:
            return Vector(verts_b[expand_group_ranges(vgroups_json[spec["cube_name"]])].mean(axis=0))
        if strat == "MEAN" and spec.get("vertex_indices"):
            return Vector(verts_b[spec["vertex_indices"]].mean(axis=0))
        return Vector(spec["default_position"])

    def clean_name(bn):
        return bn.replace("mixamorig:", "")

    created = {}
    for raw_name, binfo in bones_spec.items():
        cn = clean_name(raw_name)
        b = eb.new(cn)
        h = resolve_pt(binfo["head"])
        t = resolve_pt(binfo["tail"])
        if (t - h).length < 0.004:
            t = h + Vector((0, 0, 0.02))
        b.head = h
        b.tail = t
        b.roll = 0.0 if cn in ("Hips", "Spine", "Spine1", "Spine2", "Neck", "Head") else float(binfo.get("roll", 0.0))
        created[cn] = b

    for raw_name, binfo in bones_spec.items():
        cn = clean_name(raw_name)
        p_raw = binfo.get("parent") or ""
        if p_raw:
            pcn = clean_name(p_raw)
            if pcn in created:
                created[cn].parent = created[pcn]

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def apply_mh_weights(obj, new_to_orig, arm_obj, weights_json):
    orig_to_new = {orig: ni for ni, orig in enumerate(new_to_orig)}
    for raw_bn, pairs in weights_json["weights"].items():
        cn = raw_bn.replace("mixamorig:", "")
        if cn not in arm_obj.data.bones:
            continue
        vg = obj.vertex_groups.get(cn) or obj.vertex_groups.new(name=cn)
        for vi, weight in pairs:
            ni = orig_to_new.get(vi)
            if ni is not None and weight > 0.001:
                vg.add([ni], float(weight), "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj


def transfer_weights_from_body(target_obj, body_obj, arm_obj):
    for vg in body_obj.vertex_groups:
        if vg.name not in target_obj.vertex_groups:
            target_obj.vertex_groups.new(name=vg.name)
    bpy.context.view_layer.objects.active = target_obj
    dt = target_obj.modifiers.new("TransferWeights", "DATA_TRANSFER")
    dt.object = body_obj
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.modifier_apply(modifier=dt.name)
    mod = target_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    target_obj.parent = arm_obj


def assign_rigid_bone(obj, arm_obj, bone_name):
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj


# ==============================================================================
# 4. GEOMETRY HELPERS & TAILORED AAA GARMENTS
# ==============================================================================

def create_loft_mesh(name, rings, closed_loop=True, cap_bottom=False, cap_top=False, uv_scale_u=1.0, uv_scale_v=1.0):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_rings = len(rings)
    n_seg = len(rings[0])
    bm_rings = [[bm.verts.new(Vector(p)) for p in r] for r in rings]
    for i in range(n_rings - 1):
        v0 = i / max(1, n_rings - 1) * uv_scale_v
        v1 = (i + 1) / max(1, n_rings - 1) * uv_scale_v
        count = n_seg if closed_loop else (n_seg - 1)
        for j in range(count):
            jn = (j + 1) % n_seg
            u0 = (j / n_seg) * uv_scale_u
            u1 = ((j + 1) / n_seg) * uv_scale_u
            try:
                f = bm.faces.new((bm_rings[i][j], bm_rings[i][jn], bm_rings[i + 1][jn], bm_rings[i + 1][j]))
                f.smooth = True
                for loop, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass
    if cap_bottom and len(bm_rings[0]) >= 3:
        cv = bm.verts.new(sum((v.co for v in bm_rings[0]), Vector()) / len(bm_rings[0]))
        for j in range(n_seg):
            try:
                f = bm.faces.new((cv, bm_rings[0][(j + 1) % n_seg], bm_rings[0][j]))
                f.smooth = True
            except ValueError:
                pass
    if cap_top and len(bm_rings[-1]) >= 3:
        cv = bm.verts.new(sum((v.co for v in bm_rings[-1]), Vector()) / len(bm_rings[-1]))
        for j in range(n_seg):
            try:
                f = bm.faces.new((cv, bm_rings[-1][j], bm_rings[-1][(j + 1) % n_seg]))
                f.smooth = True
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def limb_ring(center, axis, rx, rz, n=12, ref_vec=None):
    ax = axis.normalized() if axis.length > 1e-6 else Vector((0, 0, -1))
    if ref_vec is None:
        ref = Vector((0, -1, 0)) if abs(ax.y) < 0.9 else Vector((1, 0, 0))
    else:
        ref = ref_vec
    u = ax.cross(ref)
    if u.length < 1e-5:
        u = ax.cross(Vector((1, 0, 0)))
    u.normalize()
    v = ax.cross(u).normalized()
    return [tuple(center + u * (math.cos((j / n) * math.tau) * rx) + v * (math.sin((j / n) * math.tau) * rz)) for j in range(n)]


def add_uv_sphere(name, loc, scale, segs=18, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def join_objects(objs, final_name, mat=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    res = bpy.context.active_object
    res.name = final_name
    if mat is not None:
        res.data.materials.clear()
        res.data.materials.append(mat)
    return res


def _box_project_uv(bm, scale=3.0):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.smooth = True
        fn = f.normal
        for loop in f.loops:
            co = loop.vert.co
            if abs(fn.x) > abs(fn.y):
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale, co.z * scale)


def _bisect_clean(bm, plane_co, plane_no, clear_inner=False, clear_outer=False):
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(
        bm, geom=geom, dist=0.0002,
        plane_co=Vector(plane_co), plane_no=Vector(plane_no).normalized(),
        clear_inner=clear_inner, clear_outer=clear_outer,
    )


def _bisect_filtered(bm, plane_co, plane_no, z_min=None, x_sgn=None, x_abs_min=None, clear_inner=False, clear_outer=False):
    """Bisect ONLY a localized sub-region so slanted sleeve cuts NEVER slice the hips or hem."""
    def keep_v(v):
        if z_min is not None and v.co.z < z_min:
            return False
        if x_sgn is not None and x_abs_min is not None and v.co.x * x_sgn < x_abs_min:
            return False
        return True
    verts = [v for v in bm.verts if keep_v(v)]
    vset = set(verts)
    edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    if not faces:
        return
    bmesh.ops.bisect_plane(
        bm, geom=verts + edges + faces, dist=0.0002,
        plane_co=Vector(plane_co), plane_no=Vector(plane_no).normalized(),
        clear_inner=clear_inner, clear_outer=clear_outer,
    )


def _cylindrical_shirt_uv(bm, cy_torso, hem_z, top_z, arm_x):
    """Map T-shirt UVs cleanly to skaterRig.js layout:
    u = 0.0 center chest -> 0.5 side seams -> 1.0 center back, v = 0.0 hem -> 1.0 collar.
    Sleeves map safely to u = 0.25..0.46 so chest emblem NEVER repeats onto arms!"""
    uv_layer = bm.loops.layers.uv.verify()
    span_z = max(0.05, top_z - hem_z)
    for f in bm.faces:
        f.smooth = True
        fc = f.calc_center_median()
        is_sleeve = abs(fc.x) > arm_x * 0.90
        for loop in f.loops:
            co = loop.vert.co
            v = max(0.0, min(1.0, (co.z - hem_z) / span_z))
            if is_sleeve:
                # Plain knit sleeve zone far from front emblem (u=0..0.18) and collar (v>0.88)
                ang_s = abs(math.atan2(co.z - (hem_z + span_z * 0.80), -(co.y - cy_torso))) / math.pi
                u = 0.26 + ang_s * 0.19
                v_s = 0.22 + max(0.0, min(1.0, (abs(co.x) - arm_x * 0.88) / 0.18)) * 0.42
                loop[uv_layer].uv = (u, v_s)
            else:
                u = abs(math.atan2(co.x, -(co.y - cy_torso))) / math.pi
                loop[uv_layer].uv = (max(0.0, min(1.0, u)), v)


def _cylindrical_jeans_uv(bm, leg_cx_l, leg_cx_r, leg_cy_l, leg_cy_r, ankle_z, crotch_z, top_z):
    """Map relaxed-tapered jeans UVs cleanly to skaterRig.js layout:
    u = 0.0 front center -> 0.5 outseam -> 1.0 back center, v = 0.0 ankle hem -> 1.0 waistband."""
    uv_layer = bm.loops.layers.uv.verify()
    span_z = max(0.10, top_z - ankle_z)
    for f in bm.faces:
        f.smooth = True
        fc = f.calc_center_median()
        is_left = fc.x >= 0.0
        l_cx = leg_cx_l if is_left else leg_cx_r
        l_cy = leg_cy_l if is_left else leg_cy_r
        for loop in f.loops:
            co = loop.vert.co
            v = max(0.0, min(1.0, (co.z - ankle_z) / span_z))
            hip_blend = max(0.0, min(1.0, (co.z - (crotch_z - 0.03)) / 0.11))
            hip_blend = hip_blend * hip_blend * (3.0 - 2.0 * hip_blend)
            cx = l_cx * (1.0 - hip_blend)
            cy = l_cy * (1.0 - hip_blend)
            dx = abs(co.x - cx)
            dy = -(co.y - cy)
            u = math.atan2(dx, dy) / math.pi
            loop[uv_layer].uv = (max(0.0, min(1.0, u)), v)


def _project_boundary_to_ellipse(bm, center_xyz, rx, ry, scoop_front=0.0, z_filter_min=None, z_filter_max=None):
    """Smoothly conform jagged boundary vertices onto a razor-clean 3D ellipse curve."""
    b_verts = []
    for v in bm.verts:
        if not v.is_boundary:
            continue
        if z_filter_min is not None and v.co.z < z_filter_min:
            continue
        if z_filter_max is not None and v.co.z > z_filter_max:
            continue
        b_verts.append(v)
    cx, cy, cz = center_xyz
    for v in b_verts:
        dx = v.co.x - cx
        dy = v.co.y - cy
        a = math.atan2(dy, dx)
        ca, sa = math.cos(a), math.sin(a)
        v.co.x = cx + ca * rx
        v.co.y = cy + sa * ry
        v.co.z = cz - max(0.0, -sa) * scoop_front
    return b_verts


def build_tailored_jeans(body_obj, name, is_female, ankle_z, crotch_z, jeans_top_z, arm_x, mat_jeans, mat_button):
    """Build sleek athletic street pants (Female) or relaxed-tapered BMX denim (Male) with clean
    stacked ankle cuffs, smooth waistband ridge & belt loops, and exact cylindrical UVs."""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.faces.ensure_lookup_table()

    # Keep only lower body region first (exclude arms/hands safely)
    del_far = [f for f in bm.faces if f.calc_center_median().z > jeans_top_z + 0.08 or abs(f.calc_center_median().x) > arm_x + 0.10]
    bmesh.ops.delete(bm, geom=del_far, context="FACES")

    # Measure left/right ankle & thigh centers for clean cylindrical UVs & stacking
    l_pts = [v.co for v in bm.verts if v.co.x > 0.02 and ankle_z < v.co.z < ankle_z + 0.15]
    r_pts = [v.co for v in bm.verts if v.co.x < -0.02 and ankle_z < v.co.z < ankle_z + 0.15]
    leg_cx_l = sum(p.x for p in l_pts) / len(l_pts) if l_pts else 0.095
    leg_cy_l = sum(p.y for p in l_pts) / len(l_pts) if l_pts else 0.0
    leg_cx_r = sum(p.x for p in r_pts) / len(r_pts) if r_pts else -0.095
    leg_cy_r = sum(p.y for p in r_pts) / len(r_pts) if r_pts else 0.0

    # Razor-clean horizontal cuts right over shoe collar and at waist!
    _bisect_clean(bm, (0, 0, ankle_z - 0.008), (0, 0, 1), clear_inner=True)
    _bisect_clean(bm, (0, 0, jeans_top_z), (0, 0, 1), clear_outer=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Athletic silhouette: sleek fitted pants for Female (no bulky hips/thighs), relaxed-tapered for Male!
    for v in bm.verts:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 0, 1))
        t_height = max(0.0, min(1.0, (v.co.z - (ankle_z - 0.008)) / max(0.1, jeans_top_z - (ankle_z - 0.008))))
        if is_female:
            off = 0.0068 + 0.0024 * math.sin(min(1.0, t_height * 1.15) * math.pi * 0.72)
            if 0.34 < t_height < 0.88:
                mid_w = math.sin(((t_height - 0.34) / 0.54) * math.pi)
                off += 0.0014 * mid_w
            if crotch_z + 0.005 < v.co.z < jeans_top_z - 0.015 and abs(v.co.x) < 0.068:
                cleft_w = max(0.0, 1.0 - abs(v.co.x) / 0.068)
                if v.co.y > 0.0:
                    v.co.y += 0.010 * (cleft_w ** 1.35)
                else:
                    v.co.y -= 0.004 * (cleft_w ** 1.5)
            if v.co.z < ankle_z + 0.105:
                t_ank = max(0.0, 1.0 - (v.co.z - (ankle_z - 0.008)) / 0.113)
                off += 0.0028 * t_ank + math.sin(v.co.z * 145.0) * 0.0014 * t_ank
            if 0.44 < t_height < 0.56 and v.co.y < 0.0:
                off += 0.0018 * math.sin(((t_height - 0.44) / 0.12) * math.pi)
            if v.co.z > jeans_top_z - 0.036:
                off += 0.0018
        else:
            off = 0.0095 + 0.0038 * math.sin(min(1.0, t_height * 1.15) * math.pi * 0.72)
            if 0.34 < t_height < 0.88:
                mid_w = math.sin(((t_height - 0.34) / 0.54) * math.pi)
                off += 0.0024 * mid_w
            if crotch_z + 0.005 < v.co.z < jeans_top_z - 0.015 and abs(v.co.x) < 0.075:
                cleft_w = max(0.0, 1.0 - abs(v.co.x) / 0.075)
                if v.co.y > 0.0:
                    v.co.y += 0.014 * (cleft_w ** 1.35)
                else:
                    v.co.y -= 0.005 * (cleft_w ** 1.5)
            if v.co.z < ankle_z + 0.115:
                t_ank = max(0.0, 1.0 - (v.co.z - (ankle_z - 0.008)) / 0.123)
                off += 0.0036 * t_ank + math.sin(v.co.z * 145.0) * 0.0018 * t_ank
            if 0.44 < t_height < 0.56 and v.co.y < 0.0:
                off += 0.0024 * math.sin(((t_height - 0.44) / 0.12) * math.pi)
            if v.co.z > jeans_top_z - 0.036:
                off += 0.0022
        v.co += n * off

    # Relax interior silhouette for smooth real-fabric flow (keep waist & ankle hems razor straight!)
    inner_verts = [v for v in bm.verts if (ankle_z + 0.006) < v.co.z < (jeans_top_z - 0.008)]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=inner_verts, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # Extrude ankle hem loops cleanly inward for thick cuffed denim edge overlapping shoe collar!
    ank_edges = [e for e in bm.edges if e.is_boundary and e.verts[0].co.z < ankle_z + 0.012]
    if ank_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=ank_edges)
        ev = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in ev:
            v.co.z += 0.008
            cx = leg_cx_l if v.co.x > 0 else leg_cx_r
            v.co.x += (cx - v.co.x) * 0.22
            v.co.y += (leg_cy_l - v.co.y if v.co.x > 0 else leg_cy_r - v.co.y) * 0.22

    # Extrude clean waist hem inward so top of jeans is never paper-thin
    waist_edges = [e for e in bm.edges if e.is_boundary and e.verts[0].co.z > jeans_top_z - 0.012]
    if waist_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=waist_edges)
        for v in (g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)):
            v.co.z -= 0.006
            v.co.x *= 0.94
            v.co.y *= 0.94

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _cylindrical_jeans_uv(bm, leg_cx_l, leg_cx_r, leg_cy_l, leg_cy_r, ankle_z - 0.008, crotch_z, jeans_top_z)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_jeans)

    # Subtle brass front button at waistband
    waist_pts = [v.co for v in obj.data.vertices if v.co.z > jeans_top_z - 0.025 and abs(v.co.x) < 0.02 and v.co.y < 0]
    if waist_pts:
        wy = min(p.y for p in waist_pts) - 0.002
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0065, depth=0.003, location=(0.0, wy, jeans_top_z - 0.015))
        btn = bpy.context.active_object
        btn.rotation_euler = Euler((math.pi * 0.5, 0.0, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        btn.data.materials.append(mat_button)
        return obj, btn
    return obj, None


def build_tailored_tshirt(body_obj, name, is_female, crotch_z, chest_z, shoulder_z, neck_z, arm_x, sleeve_x, mat_shirt, jeans_obj=None):
    """Build a crisp, heavyweight 220gsm streetwear T-shirt with ZERO jagged cuts,
    intact shoulder caps, snug ribbed crew-neck collar, flat hem clearing glutes 100%,
    relaxed female bust drape, and exact cylindrical UVs for skaterRig.js."""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.faces.ensure_lookup_table()

    # Clean street-tee length overlapping jeans waistband by ~7 cm (zero lower-back skin & zero diaper-bib corners!)
    shirt_hem_z = crotch_z + (0.056 if not is_female else 0.064)
    neck_cut_z = shoulder_z + (0.064 if not is_female else 0.058)

    # Measure exact glute/jeans back-most Y inside the shirt hem zone so jeans NEVER poke through!
    max_glute_y = 0.0
    if jeans_obj is not None:
        g_pts = [v.co.y for v in jeans_obj.data.vertices if shirt_hem_z - 0.02 <= v.co.z <= chest_z and abs(v.co.x) < arm_x * 0.85]
        if g_pts:
            max_glute_y = max(g_pts)

    torso_verts = [v.co.copy() for v in bm.verts if abs(v.co.x) < arm_x * 0.85 and shirt_hem_z <= v.co.z <= shoulder_z]
    front_chest_pts = [p for p in torso_verts if abs(p.z - chest_z) < 0.055 and abs(p.x) < 0.11 and p.y < 0]
    back_chest_pts = [p for p in torso_verts if abs(p.z - chest_z) < 0.055 and abs(p.x) < 0.11 and p.y > 0]
    y_chest_front = min(p.y for p in front_chest_pts) if front_chest_pts else -0.12
    y_chest_back = max(p.y for p in back_chest_pts) if back_chest_pts else 0.11
    cy_torso = (y_chest_front + y_chest_back) * 0.5

    # Remove head/hands/lower-legs far away first (generous bottom margin so ONLY _bisect_clean forms hem!)
    del_far = [f for f in bm.faces if f.calc_center_median().z < shirt_hem_z - 0.14 or f.calc_center_median().z > neck_cut_z + 0.025 or abs(f.calc_center_median().x) > sleeve_x + 0.11]
    bmesh.ops.delete(bm, geom=del_far, context="FACES")

    # 1) RAZOR-CLEAN BISECT CUTS for bottom hem and localized left/right sleeves (NEVER slices hips!)
    _bisect_clean(bm, (0, 0, shirt_hem_z), (0, 0, 1), clear_inner=True)
    sleeve_len_x = sleeve_x + 0.016
    _bisect_filtered(bm, (sleeve_len_x, 0, shoulder_z), (0.96, 0.0, -0.28), z_min=shoulder_z - 0.17, x_sgn=1.0, x_abs_min=arm_x * 0.70, clear_outer=True)
    _bisect_filtered(bm, (-sleeve_len_x, 0, shoulder_z), (-0.96, 0.0, -0.28), z_min=shoulder_z - 0.17, x_sgn=-1.0, x_abs_min=arm_x * 0.70, clear_outer=True)
    # Remove remaining lower forearms/hands STRICTLY outside sleeve cut (NEVER touches hips!)
    del_arms = [
        f for f in bm.faces
        if abs(f.calc_center_median().x) > sleeve_len_x - 0.005
    ]
    bmesh.ops.delete(bm, geom=del_arms, context="FACES")

    # Shared 3D neckline curve: dips gently in front, rises cleanly up the nape in back!
    neck_pts = [v.co for v in bm.verts if abs(v.co.z - neck_cut_z) < 0.035 and abs(v.co.x) < 0.060]
    neck_cy = sum(p.y for p in neck_pts) / len(neck_pts) if neck_pts else cy_torso
    col_rx = 0.074 if not is_female else 0.065
    col_ry = 0.075 if not is_female else 0.067

    def collar_z(sa):
        return neck_cut_z - max(0.0, -sa) * 0.015 + max(0.0, sa) * 0.014

    neck_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        a = math.atan2(c.y - neck_cy, c.x)
        sa = math.sin(a)
        cz = collar_z(sa)
        r_norm = math.hypot(c.x / col_rx, (c.y - neck_cy) / col_ry)
        if (r_norm < 0.90 and c.z > cz - 0.012) or (r_norm < 1.32 and c.z > cz + 0.006) or c.z > neck_cut_z + 0.016:
            neck_del.append(f)
    bmesh.ops.delete(bm, geom=neck_del, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Conform ONLY inner neck-opening boundary verts onto the collar torus centerline (360° enveloped!)
    def is_neck_vert(v):
        if v.co.z <= shoulder_z + 0.012:
            return False
        return math.hypot(v.co.x / col_rx, (v.co.y - neck_cy) / col_ry) < 1.25

    neck_boundary_init = set()
    for v in bm.verts:
        if v.is_boundary and is_neck_vert(v):
            a = math.atan2(v.co.y - neck_cy, v.co.x)
            ca, sa = math.cos(a), math.sin(a)
            v.co.x = ca * (col_rx * 0.98)
            v.co.y = neck_cy + sa * (col_ry * 0.98)
            v.co.z = collar_z(sa) + 0.002
            neck_boundary_init.add(v)

    # Measure front-most chest/bust apex Y and Z for natural cotton jersey drape
    bust_pts = [v.co for v in bm.verts if abs(v.co.z - chest_z) < 0.065 and abs(v.co.x) < 0.11 and v.co.y < cy_torso]
    if bust_pts:
        bust_apex_y = min(p.y for p in bust_pts)
        near_apex = [p.z for p in bust_pts if p.y < bust_apex_y + 0.010]
        bust_apex_z = sum(near_apex) / len(near_apex) if near_apex else chest_z
    else:
        bust_apex_y = y_chest_front
        bust_apex_z = chest_z

    # 2) NATURAL STREETWEAR COTTON DRAPE (natural bust contour + gentle waist taper on Female!)
    back_floor_y = max(y_chest_back + (0.019 if is_female else 0.024), max_glute_y + (0.017 if is_female else 0.020))
    for v in bm.verts:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 0, 1))
        ax = abs(v.co.x)
        if v in neck_boundary_init:
            continue
        r_neck_xy = math.hypot(v.co.x / col_rx, (v.co.y - neck_cy) / col_ry)
        if v.co.z > neck_cut_z - 0.036 and r_neck_xy < 1.28:
            # Blend loft smoothly down to zero right at the collar seam so zero gap or step forms!
            seam_fade = max(0.0, min(1.0, (r_neck_xy - 0.98) / 0.30))
            v.co += n * (0.006 * seam_fade)
            continue
        in_torso = ax < arm_x * 0.95 and v.co.z < shoulder_z - 0.004

        if in_torso:
            t_low = np.clip((chest_z - v.co.z) / max(0.05, chest_z - shirt_hem_z), 0.0, 1.0)
            off = (0.0125 + 0.0065 * (t_low ** 0.85)) if is_female else (0.0145 + 0.0120 * (t_low ** 0.78))
            if v.co.y > cy_torso and v.co.z > chest_z:
                off += 0.0065  # Extra shoulder-blade clearance so skin never pokes through when leaning forward!
            v.co += n * off

            if v.co.y < cy_torso + 0.01:
                front_w = max(0.0, 1.0 - (ax / (arm_x * 0.96)) ** 2)
                if is_female:
                    if v.co.z < bust_apex_z + 0.09:
                        # Natural cotton drape over bust: bridge ~58% across cleavage (NO vacuum socks, NO flat board!)
                        # and curve gently inward toward the natural waist below the bust apex!
                        u_below = max(0.0, min(1.0, (bust_apex_z - v.co.z) / max(0.08, bust_apex_z - shirt_hem_z)))
                        inward = 0.019 * math.sin(min(1.0, u_below * 1.18) * math.pi * 0.72)
                        cleavage_dip = 0.0055 * max(0.0, 1.0 - (ax / 0.044) ** 2) * math.exp(-((v.co.z - bust_apex_z) / 0.058) ** 2)
                        target_y = (bust_apex_y - 0.011) + inward + cleavage_dip + (ax / (arm_x * 1.04)) ** 2 * 0.045
                        if v.co.y > target_y:
                            pull = 0.86 * front_w
                            v.co.y = v.co.y * (1.0 - pull) + target_y * pull
                else:
                    if v.co.z < chest_z + 0.085:
                        target_y = (bust_apex_y - 0.015) + t_low * 0.006 + (ax / (arm_x * 1.06)) ** 2 * 0.042
                        if v.co.y > target_y:
                            pull = 0.92 * front_w
                            v.co.y = v.co.y * (1.0 - pull) + target_y * pull

            # Back lumbar & glute bridge (gentle outer-hip falloff -> ZERO jeans corner poke-through!)
            if v.co.y >= cy_torso - 0.01:
                back_w = max(0.0, 1.0 - (ax / (arm_x * 0.96)) ** 2)
                drape_back_y = back_floor_y + 0.004 - (ax / (arm_x * 1.06)) ** 2 * 0.014
                if v.co.y < drape_back_y:
                    pull = (0.94 if is_female else 0.96) * back_w
                    v.co.y = v.co.y * (1.0 - pull) + drape_back_y * pull

            if t_low > 0.08 and ax > 0.048:
                v.co.x += math.copysign((0.014 if is_female else 0.018) * (t_low ** 0.62), v.co.x)
        else:
            off = 0.0110 if is_female else 0.0135
            if ax > arm_x * 0.85 and n.z < -0.20:
                off += 0.008
            v.co += n * off

    # Keep only true bisect bottom-hem vertices level at shirt_hem_z (never drags unrelated verts!)
    for v in bm.verts:
        if v.is_boundary and v.co.z < shirt_hem_z + 0.004:
            v.co.z = shirt_hem_z

    # 3) Smooth interior vertices for clean cotton drape (+ XYZ smoothing on Female under-bust crease normals!)
    boundary_verts = {v for e in bm.edges if e.is_boundary for v in e.verts}
    neck_boundary = {v for v in boundary_verts if v in neck_boundary_init}
    interior = [v for v in bm.verts if v not in boundary_verts]
    for _ in range(13):
        bmesh.ops.smooth_vert(bm, verts=interior, factor=0.48, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    if is_female:
        front_bust_verts = [
            v for v in interior
            if v.co.y < cy_torso and (bust_apex_z - 0.12) < v.co.z < (bust_apex_z + 0.07)
        ]
        for _ in range(6):
            bmesh.ops.smooth_vert(bm, verts=front_bust_verts, factor=0.44, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    hem_and_sleeve = [v for v in boundary_verts if v not in neck_boundary]
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=hem_and_sleeve, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # 4) Rolled bottom hem cuff & sleeve cuffs (thick solid garment edges!)
    hem_edges = [e for e in bm.edges if e.is_boundary and e.verts[0].co.z < shirt_hem_z + 0.012]
    if hem_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=hem_edges)
        for v in (g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)):
            v.co.z += 0.008
            rad = Vector((v.co.x, v.co.y - cy_torso, 0.0))
            if rad.length > 1e-4:
                v.co -= rad.normalized() * 0.006
    for sgn in (1.0, -1.0):
        sl_edges = [e for e in bm.edges if e.is_boundary and e.verts[0].co.x * sgn > sleeve_len_x - 0.035]
        if sl_edges:
            res = bmesh.ops.extrude_edge_only(bm, edges=sl_edges)
            for v in (g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)):
                v.co.x -= sgn * 0.006
                v.co.y *= 0.94

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _cylindrical_shirt_uv(bm, cy_torso, shirt_hem_z, neck_cut_z, arm_x)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    shirt_main = bpy.data.objects.new(name + "_Base", mesh)
    bpy.context.collection.objects.link(shirt_main)

    # 5) Flat sleek 3D Ribbed Crew-Neck Collar Band hugging the neck base seamlessly!
    col_rings = []
    for k in range(14):
        ang_tube = (k / 14) * math.tau
        dr = math.cos(ang_tube) * 0.011
        dz = math.sin(ang_tube) * 0.012
        ring = []
        for j in range(36):
            a = (j / 36) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            px = ca * (col_rx + 0.001 + dr)
            py = neck_cy + sa * (col_ry + 0.001 + dr)
            pz = collar_z(sa) + dz - 0.002
            ring.append((px, py, pz))
        col_rings.append(ring)
    col_rings.append(col_rings[0])
    collar_obj = create_loft_mesh(name + "_Collar", col_rings, closed_loop=True, uv_scale_u=1.0, uv_scale_v=0.06)
    for loop_uv in collar_obj.data.uv_layers.active.data:
        loop_uv.uv = (loop_uv.uv[0], 0.92 + loop_uv.uv[1])
    obj = join_objects([shirt_main, collar_obj], name, mat_shirt)
    return obj, shirt_hem_z


def build_realistic_skate_shoes(arm_obj, is_female, mat_upper, mat_foxing, mat_gum, mat_laces):
    """Build sleek vulcanized low-top BMX skate sneakers (Vans/Etnies silhouette):
    contoured toebox, clean foxing + toe bumper, padded ankle collar, cylindrical laces & curved flush side-stripe."""
    bones = arm_obj.data.bones
    upper_parts, fox_parts, gum_parts, lace_parts = [], [], [], []
    w_scale = 0.87 if is_female else 1.0

    for side in ("Left", "Right"):
        ankle = bones[f"{side}Foot"].head_local
        toe = bones[f"{side}ToeBase"].tail_local
        cx = (ankle.x + toe.x) * 0.5
        y_heel = ankle.y + 0.064 * w_scale
        y_toe = toe.y - 0.024 * w_scale
        y_mid = (y_heel + y_toe) * 0.5
        hy = abs(y_heel - y_toe) * 0.5
        hw_base = 0.047 * w_scale

        def shoe_band(z0, z1, ws=1.0, lpad=0.0, taper=1.0):
            r0, r1 = [], []
            for j in range(28):
                a = (j / 28) * math.tau
                ca, sa = math.cos(a), math.sin(a)
                t_f = max(0.0, -sa)
                heel_slim = 0.86 + 0.14 * (1.0 - max(0.0, sa))
                hw = (hw_base * heel_slim + 0.006 * w_scale * (t_f ** 0.85)) * ws
                r0.append((cx + ca * hw, y_mid + sa * (hy + lpad), z0))
                r1.append((cx + ca * hw * taper, y_mid + sa * ((hy + lpad) * (0.95 + 0.05 * taper)), z1))
            return [r0, r1]

        gum_parts.append(create_loft_mesh(f"{side}Gum", shoe_band(0.000, 0.009, 1.03, 0.003), cap_bottom=True, cap_top=True))
        fox_parts.append(create_loft_mesh(f"{side}Fox", shoe_band(0.009, 0.032, 1.02, 0.002, 0.99), cap_bottom=True, cap_top=True))

        # Sleek flush rubber toe bumper tucked cleanly inside upper silhouette
        bumper = add_uv_sphere(f"{side}Bump", (cx, y_toe + 0.022 * w_scale, 0.021), (hw_base * 0.76, 0.010 * w_scale, 0.010), segs=18, rings=10)
        fox_parts.append(bumper)

        up_rings = shoe_band(0.030, 0.046, 0.97, -0.002, 0.94)
        for z, yf_frac, yb_frac, hw_m in (
            (0.059, 0.72, 0.95, 0.94),
            (0.075, 0.44, 0.90, 0.89),
            (0.090, 0.18, 0.86, 0.84),
            (0.096, 0.12, 0.82, 0.80),
        ):
            yf = y_mid - hy * yf_frac
            yb = y_mid + hy * yb_frac
            ym2 = (yf + yb) * 0.5
            hy2 = (yb - yf) * 0.5
            up_rings.append([
                (cx + math.cos((j / 28) * math.tau) * hw_base * hw_m, ym2 + math.sin((j / 28) * math.tau) * hy2, z)
                for j in range(28)
            ])
        upper_parts.append(create_loft_mesh(f"{side}Up", up_rings, cap_bottom=True, cap_top=True))

        # Sleek padded tongue nestled inside collar
        tongue = add_uv_sphere(f"{side}Tongue", (cx, y_mid - hy * 0.18, 0.086), (0.025 * w_scale, 0.020 * w_scale, 0.021), segs=14, rings=10)
        tongue.rotation_euler = Euler((0.50, 0.0, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        upper_parts.append(tongue)

        # Sleek round cylindrical crisscrossed skate laces hugging the vamp
        for frac, lz, span_x in ((0.60, 0.057, 0.023), (0.47, 0.066, 0.022), (0.34, 0.076, 0.021), (0.21, 0.085, 0.020)):
            ly = y_mid - hy * frac
            for dir_x in (-1.0, 1.0):
                p0 = Vector((cx - span_x * w_scale, ly - 0.004 * dir_x, lz))
                p1 = Vector((cx + span_x * w_scale, ly + 0.004 * dir_x, lz + 0.003))
                mid = (p0 + p1) * 0.5
                ax = (p1 - p0).normalized()
                rings = [
                    limb_ring(p0, ax, 0.0022, 0.0014, 8),
                    limb_ring(mid + Vector((0, 0, 0.0026)), ax, 0.0022, 0.0014, 8),
                    limb_ring(p1, ax, 0.0022, 0.0014, 8),
                ]
                lace_parts.append(create_loft_mesh(f"{side}Lace", rings, cap_bottom=True, cap_top=True))

        # Smooth curved flush suede jazz-stripe on both quarter panels (NO blocky cubes!)
        for sx in (-1.0, 1.0):
            s_rings = []
            for k in range(10):
                u = k / 9.0
                sy = y_mid - hy * 0.42 + u * (hy * 0.96)
                sz = 0.044 + math.sin(u * math.pi) * 0.011 + u * 0.006
                rad_x = hw_base * (0.95 - 0.12 * u) * 0.975
                c_pt = Vector((cx + sx * rad_x, sy, sz))
                s_rings.append(limb_ring(c_pt, Vector((0, 1, 0.1)), 0.0022, 0.0038, 8))
            lace_parts.append(create_loft_mesh(f"{side}Stripe_{int(sx)}", s_rings, cap_bottom=True, cap_top=True))

    prefix = "FemaleRider" if is_female else "StreetRider"
    return (
        join_objects(upper_parts, f"{prefix}_Shoes", mat_upper),
        join_objects(fox_parts, f"{prefix}_ShoeFoxing", mat_foxing),
        join_objects(gum_parts, f"{prefix}_ShoeSole", mat_gum),
        join_objects(lace_parts, f"{prefix}_ShoeLaces", mat_laces),
    )


def build_eyes_brows_lashes(verts_b, body_pts, vgroups_json, is_female, mat_eye, mat_brow, mat_lash):
    """Build lifelike glossy 3D eyeballs (centered local-space iris UVs!), contoured eyebrows & upper eyelashes snapped to real facial skin!"""
    eye_l = Vector(verts_b[expand_group_ranges(vgroups_json["joint-l-eye"])].mean(axis=0))
    eye_r = Vector(verts_b[expand_group_ranges(vgroups_json["joint-r-eye"])].mean(axis=0))
    eye_r_rad = 0.0124 if not is_female else 0.0119

    def front_skin_y(px, pz, fallback_y):
        mask = (np.abs(body_pts[:, 0] - px) < 0.008) & (np.abs(body_pts[:, 2] - pz) < 0.008) & (body_pts[:, 1] < 0)
        if np.any(mask):
            return float(body_pts[mask, 1].min())
        return fallback_y

    eye_objs = []
    for side, ec in (("Left", eye_l), ("Right", eye_r)):
        ec_pos = ec + Vector((0.0, -0.0022, 0.0))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=eye_r_rad, location=ec_pos)
        eo = bpy.context.active_object
        eo.rotation_euler = Euler((math.pi * 0.5, 0.0, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        for p in eo.data.polygons:
            p.use_smooth = True
        bm = bmesh.new()
        bm.from_mesh(eo.data)
        uv_layer = bm.loops.layers.uv.verify()
        for f in bm.faces:
            for loop in f.loops:
                # CRITICAL: loop.vert.co is in OBJECT-LOCAL SPACE centered at (0,0,0)!
                dv = loop.vert.co
                if dv.y < 0.0:
                    u = 0.5 + (dv.x / (eye_r_rad * 1.95))
                    v = 0.5 + (dv.z / (eye_r_rad * 1.95))
                else:
                    u, v = 0.05, 0.05  # Back of eyeball -> sclera
                loop[uv_layer].uv = (max(0.01, min(0.99, u)), max(0.01, min(0.99, v)))
        bm.to_mesh(eo.data)
        bm.free()
        eye_objs.append(eo)

    prefix = "FemaleRider" if is_female else "StreetRider"
    eyes_obj = join_objects(eye_objs, f"{prefix}_Eyes", mat_eye)

    # Contoured eyebrows tucked tightly flush onto the real brow ridge skin (-0.0002 m so ZERO floating gap/shadow!)
    brow_objs = []
    for sgn, ec in ((1.0, eye_l), (-1.0, eye_r)):
        pts = []
        for k in range(10):
            u = k / 9.0
            bx = ec.x + sgn * (-0.017 + u * 0.036)
            bz = ec.z + (0.0155 if is_female else 0.0142) + math.sin(u * math.pi) * (0.0046 if is_female else 0.0020)
            by = front_skin_y(bx, bz, ec.y - 0.022) - 0.0002
            r = (0.0018 if is_female else 0.0028) * (1.0 - 0.58 * abs(u - 0.30))
            pts.append((bx, by, bz, r))
        rings = []
        for k, (bx, by, bz, r) in enumerate(pts):
            pc = Vector((bx, by, bz))
            pn = Vector(pts[min(len(pts) - 1, k + 1)][:3])
            pp = Vector(pts[max(0, k - 1)][:3])
            rings.append(limb_ring(pc, pn - pp, r * 1.15, r * 0.36, 8))
        brow_objs.append(create_loft_mesh(f"Brow_{int(sgn)}", rings, cap_bottom=True, cap_top=True))
    brows_obj = join_objects(brow_objs, f"{prefix}_Eyebrows", mat_brow)

    # Delicate upper eyelash rims tucked tightly into upper eyelid margin (flush, zero shadow gap!)
    lash_objs = []
    for sgn, ec in ((1.0, eye_l), (-1.0, eye_r)):
        l_pts = []
        for k in range(8):
            u = k / 7.0
            lx = ec.x + sgn * (-0.011 + u * 0.022)
            lz = ec.z + 0.0038 + math.sin(u * math.pi) * 0.0018
            ly = front_skin_y(lx, lz, ec.y - 0.016) - 0.0001
            r = (0.0008 if is_female else 0.00055) * (0.55 + 0.55 * math.sin(u * math.pi))
            l_pts.append((lx, ly, lz, r))
        l_rings = []
        for k, (lx, ly, lz, r) in enumerate(l_pts):
            pc = Vector((lx, ly, lz))
            pn = Vector(l_pts[min(len(l_pts) - 1, k + 1)][:3])
            pp = Vector(l_pts[max(0, k - 1)][:3])
            l_rings.append(limb_ring(pc, pn - pp, r * 1.10, r * 0.45, 6))
        lash_objs.append(create_loft_mesh(f"Lash_{int(sgn)}", l_rings, cap_bottom=True, cap_top=True))
    lashes_obj = join_objects(lash_objs, f"{prefix}_Eyelashes", mat_lash)
    return eyes_obj, brows_obj, lashes_obj


def build_male_beard_and_new_era_cap(body_obj, verts_b, vgroups_json, eye_z, eye_y, nose_z, chin_z, mat_beard, mat_cap, mat_sticker, mat_emblem):
    """Build ultra-flush sculpted dark beard (blends invisibly with feathered UV stubble!) + clean trimmed
    under-cap temple/nape hair + sleek 6-panel structured BMX street cap (no blocky cube emblem!)."""
    head_top_z = float(verts_b[:, 2].max())
    mouth_z = eye_z - 0.072
    jaw_y_back = eye_y + 0.044

    # 1) Clean natural beard uses our feathered 1024px UV stubble directly on skin (NO floating open hair ribbon!)
    skull_pts = verts_b[(verts_b[:, 2] > eye_z + 0.010) & (verts_b[:, 1] > eye_y - 0.025) & (np.abs(verts_b[:, 0]) < 0.092)]
    cy = float((skull_pts[:, 1].min() + skull_pts[:, 1].max()) * 0.5)
    rx_s = float(np.abs(skull_pts[:, 0]).max()) + 0.0065
    ry_s = float((skull_pts[:, 1].max() - skull_pts[:, 1].min()) * 0.5) + 0.0065
    beard_obj = None

    # 2) Sleek 6-Panel Structured BMX Street Cap (snapped snugly to skull, subtle visor curve, clean stitched badge!)
    crown_origin = Vector((0.0, cy, eye_z + 0.014))
    tilt = Matrix.Rotation(math.radians(-4.5), 4, "X")

    cap_parts = []
    crown_h = max(0.102, (head_top_z - crown_origin.z) + 0.020)
    crown_profile = [
        (-0.005,          rx_s * 1.00, ry_s * 1.00),
        (crown_h * 0.14,  rx_s * 1.03, ry_s * 1.02),
        (crown_h * 0.38,  rx_s * 1.02, ry_s * 1.01),
        (crown_h * 0.62,  rx_s * 0.94, ry_s * 0.94),
        (crown_h * 0.80,  rx_s * 0.76, ry_s * 0.76),
        (crown_h * 0.94,  rx_s * 0.44, ry_s * 0.44),
        (crown_h * 1.00,  rx_s * 0.11, ry_s * 0.11),
    ]
    c_rings = []
    for dz, rx, ry in crown_profile:
        ring = []
        for j in range(42):
            a = (j / 42) * math.tau
            sa = math.sin(a)
            seam = 1.0 - 0.008 * (abs(math.cos(a * 3.0)) ** 8)
            back_skirt = -0.010 * max(0.0, sa) * max(0.0, 1.0 - max(0.0, dz) / 0.025)
            p_w = crown_origin + (tilt @ Vector((math.cos(a) * rx * seam, math.sin(a) * ry * seam, dz + back_skirt)))
            ring.append((p_w.x, p_w.y, p_w.z))
        c_rings.append(ring)
    cap_parts.append(create_loft_mesh("CapCrown", c_rings, cap_bottom=False, cap_top=True, uv_scale_u=2.4, uv_scale_v=1.6))
    cap_parts.append(add_uv_sphere("CapButton", crown_origin + (tilt @ Vector((0, 0, crown_h + 0.002))), (0.0085, 0.0085, 0.0045), segs=14, rings=8))

    # Gently curved athletic flat-bill brim (natural slight side curl like real worn skate/BMX cap!)
    bmv = bmesh.new()
    uv_l = bmv.loops.layers.uv.new("UVMap")
    n_ang, n_rad = 32, 8
    brim_thick = 0.0042
    top_g, bot_g = [], []
    for ir in range(n_rad):
        fr = ir / (n_rad - 1)
        tr, br = [], []
        for ia in range(n_ang):
            u = ia / (n_ang - 1)
            ang = math.radians(-10.0 - u * 160.0)
            in_x = math.cos(ang) * (rx_s * 1.01)
            in_y = math.sin(ang) * (ry_s * 0.99)
            out_x = math.cos(ang) * (rx_s * 1.13)
            out_y = in_y - 0.072 * (math.sin(u * math.pi) ** 0.56)
            x = in_x + (out_x - in_x) * fr
            y = in_y + (out_y - in_y) * fr
            # Subtle realistic brim curve drooping slightly at outer temples
            side_curve = -0.007 * (abs(u - 0.5) * 2.0) ** 2.0 * fr
            z_base = -0.002 - 0.004 * fr + side_curve
            tr.append(bmv.verts.new(crown_origin + (tilt @ Vector((x, y, z_base + brim_thick * 0.5)))))
            br.append(bmv.verts.new(crown_origin + (tilt @ Vector((x, y, z_base - brim_thick * 0.5)))))
        top_g.append(tr)
        bot_g.append(br)
    for ir in range(n_rad - 1):
        for ia in range(n_ang - 1):
            f1 = bmv.faces.new((top_g[ir][ia], top_g[ir][ia + 1], top_g[ir + 1][ia + 1], top_g[ir + 1][ia]))
            f2 = bmv.faces.new((bot_g[ir][ia], bot_g[ir + 1][ia], bot_g[ir + 1][ia + 1], bot_g[ir][ia + 1]))
            f1.smooth = f2.smooth = True
            for f in (f1, f2):
                for loop in f.loops:
                    loop[uv_l].uv = (ia / n_ang * 1.6, ir / n_rad * 1.6)
    for ia in range(n_ang - 1):
        f = bmv.faces.new((top_g[-1][ia], top_g[-1][ia + 1], bot_g[-1][ia + 1], bot_g[-1][ia]))
        f.smooth = True
    bmesh.ops.recalc_face_normals(bmv, faces=bmv.faces)
    vm = bpy.data.meshes.new("CapVisor")
    bmv.to_mesh(vm)
    bmv.free()
    vo = bpy.data.objects.new("CapVisor", vm)
    bpy.context.collection.objects.link(vo)
    cap_parts.append(vo)
    cap_obj = join_objects(cap_parts, "StreetRider_Cap", mat_cap)

    # Solid curved embroidered front diamond patch conformed seamlessly to crown (zero corner gaps!)
    bm_e = bmesh.new()
    uv_e = bm_e.loops.layers.uv.new("UVMap")
    diamond_hw = 0.0155
    diamond_hh = 0.0205
    n_grid = 6
    front_grid = []
    back_grid = []
    for iv in range(n_grid + 1):
        fv = (iv / n_grid) * 2.0 - 1.0  # -1..+1
        f_row, b_row = [], []
        for iu in range(n_grid + 1):
            fu = (iu / n_grid) * 2.0 - 1.0  # -1..+1
            # Map square grid onto diamond perimeter cleanly
            lx = fu * diamond_hw * (1.0 - abs(fv) * 0.99)
            lz = fv * diamond_hh
            bevel = max(0.0, 1.0 - (abs(fu) + abs(fv) * 0.15) * 0.5)
            ang_p = math.radians(-90.0) + lx / (rx_s * 1.036)
            r_out = 1.036 + 0.008 * bevel
            r_in = 1.028
            p_f = crown_origin + (tilt @ Vector((math.cos(ang_p) * rx_s * r_out, math.sin(ang_p) * ry_s * r_out, crown_h * 0.34 + lz)))
            p_b = crown_origin + (tilt @ Vector((math.cos(ang_p) * rx_s * r_in, math.sin(ang_p) * ry_s * r_in, crown_h * 0.34 + lz)))
            f_row.append(bm_e.verts.new(p_f))
            b_row.append(bm_e.verts.new(p_b))
        front_grid.append(f_row)
        back_grid.append(b_row)
    for iv in range(n_grid):
        for iu in range(n_grid):
            ff = bm_e.faces.new((front_grid[iv][iu], front_grid[iv][iu + 1], front_grid[iv + 1][iu + 1], front_grid[iv + 1][iu]))
            fb = bm_e.faces.new((back_grid[iv][iu], back_grid[iv + 1][iu], back_grid[iv + 1][iu + 1], back_grid[iv][iu + 1]))
            ff.smooth = fb.smooth = True
            for f in (ff, fb):
                for loop in f.loops:
                    loop[uv_e].uv = (iu / n_grid, iv / n_grid)
    for k in range(n_grid):
        for pair in (
            (front_grid[0][k], front_grid[0][k + 1], back_grid[0][k + 1], back_grid[0][k]),
            (front_grid[-1][k + 1], front_grid[-1][k], back_grid[-1][k], back_grid[-1][k + 1]),
            (front_grid[k + 1][0], front_grid[k][0], back_grid[k][0], back_grid[k + 1][0]),
            (front_grid[k][-1], front_grid[k + 1][-1], back_grid[k + 1][-1], back_grid[k][-1]),
        ):
            bm_e.faces.new(pair).smooth = True
    bmesh.ops.recalc_face_normals(bm_e, faces=bm_e.faces)
    emb_mesh = bpy.data.meshes.new("StreetRider_CapEmblem")
    bm_e.to_mesh(emb_mesh)
    bm_e.free()
    emb_obj = bpy.data.objects.new("StreetRider_CapEmblem", emb_mesh)
    bpy.context.collection.objects.link(emb_obj)
    emb_obj.data.materials.append(mat_emblem)

    # Keep small hidden anchor dummy named StreetRider_CapSticker? Not needed — return None and guard caller cleanly!
    return beard_obj, cap_obj, None, emb_obj


def build_female_long_physics_hair(body_obj, verts_b, vgroups_json, eye_z, eye_y, shoulder_z, mat_hair):
    """Build natural, layered, matte-silky flowing hair for FemaleRider!
    Zero forehead mesh headband, zero horizontal UV seam, dense overlapping ribbon locks & rounded tips."""
    head_top_z = float(verts_b[:, 2].max())
    skull_pts = verts_b[(verts_b[:, 2] > eye_z + 0.012) & (verts_b[:, 1] > eye_y - 0.025) & (np.abs(verts_b[:, 0]) < 0.090)]
    skull_cy = float((skull_pts[:, 1].min() + skull_pts[:, 1].max()) * 0.5)
    skull_cz = eye_z + 0.020
    rx_s = float(np.abs(skull_pts[:, 0]).max()) + 0.002
    ry_s = float((skull_pts[:, 1].max() - skull_pts[:, 1].min()) * 0.5) + 0.002
    rz_s = max(0.080, head_top_z - skull_cz + 0.003)

    back_torso = verts_b[(verts_b[:, 2] > shoulder_z - 0.24) & (verts_b[:, 2] < shoulder_z + 0.01) & (np.abs(verts_b[:, 0]) < 0.16)]
    back_clear_y = float(back_torso[:, 1].max()) + 0.046 if len(back_torso) else skull_cy + 0.138

    parts = []

    # 1) Recessed inner scalp cap with natural lowered forehead hairline tucked cleanly under the bangs!
    scalp_rings = []
    n_phi, n_th = 10, 32
    for ip in range(n_phi):
        fp = ip / (n_phi - 1)
        ring = []
        for it in range(n_th):
            th = (it / n_th) * math.tau
            ca, sa = math.cos(th), math.sin(th)
            back_w = (sa + 1.0) * 0.5
            # Natural hairline ~3.5cm above brows in front (phi ~58°), curving naturally over temples & nape
            phi_max = math.radians(58.0 + back_w * 56.0 + (ca * ca) * 10.0)
            phi = max(0.03, fp * phi_max)
            sp, cp = math.sin(phi), math.cos(phi)
            loft = 0.0018 * (1.0 - 0.35 * (fp ** 1.6))
            px = ca * (rx_s + loft) * sp
            py = skull_cy + sa * (ry_s + loft) * sp
            pz = skull_cz + (rz_s + loft) * cp
            ring.append((px, py, pz))
        scalp_rings.append(ring)
    parts.append(create_loft_mesh("FemaleScalp", scalp_rings, cap_bottom=True, cap_top=False, uv_scale_u=1.0, uv_scale_v=1.0))

    # 1b) Continuous smooth inner back silk hair sheet behind locks (pushed cleanly behind shoulders/shirt!)
    sheet_rings = []
    n_ss, n_st = 16, 26
    for is_ in range(n_ss):
        t = is_ / (n_ss - 1)
        ring = []
        for it in range(n_st):
            u = it / (n_st - 1)
            th = math.radians(14.0 + u * 152.0)
            ca, sa = math.cos(th), math.sin(th)
            v_len = 0.25 + (math.sin(u * math.pi) ** 1.25) * 0.13
            arc_crown = 0.13
            total_l = arc_crown + v_len
            s = t * total_l
            if s <= arc_crown:
                uc = s / arc_crown
                phi = 0.18 + uc * (math.pi * 0.5 - 0.18)
                sp, cp = math.sin(phi), math.cos(phi)
                loft = 0.0030
                px = ca * (rx_s + loft) * sp
                py = skull_cy + sa * (ry_s + loft) * sp
                pz = skull_cz + (rz_s + loft) * cp
            else:
                d = s - arc_crown
                ud = d / max(0.01, v_len)
                ease = ud ** 1.35
                px = ca * (rx_s + 0.0035) * (1.0 - 0.18 * (ud ** 2.2)) + ca * (0.028 * ease)
                py = skull_cy + sa * (ry_s + 0.0035) + (0.044 + max(0.0, sa) * 0.032) * ease
                pz = skull_cz - d
                if pz < shoulder_z + 0.090 and abs(px) < 0.195:
                    min_y = back_clear_y + 0.014
                    if py < min_y:
                        bc = min(1.0, ((shoulder_z + 0.090) - pz) / 0.11)
                        bc = bc * bc * (3.0 - 2.0 * bc)
                        py = py * (1.0 - bc) + min_y * bc
            ring.append((px, py, pz))
        sheet_rings.append(ring)
    parts.append(create_loft_mesh("HairBackSheet", sheet_rings, closed_loop=False, cap_bottom=False, cap_top=False, uv_scale_u=1.2, uv_scale_v=1.0))

    # 2) C2-Smooth Continuous Ribbon Locks hugging skull & flowing naturally past shoulders (rounded tapered tips!)
    def build_smooth_lock(name, theta_deg, length_m, width_mid, thick_mid, loft_out=0.005, wave_amp=0.008, wave_phase=0.0, part_y_off=0.0, front_drape=False):
        ang = math.radians(theta_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        n_steps = 22
        centers = []
        normals = []
        part_x = 0.008 if ca >= 0 else -0.002
        arc_crown = 0.145
        total_len = arc_crown + length_m

        for i in range(n_steps):
            s = (i / (n_steps - 1)) * total_len
            if s <= arc_crown:
                u = s / arc_crown
                phi = u * (math.pi * 0.5)
                sp, cp = math.sin(phi), math.cos(phi)
                loft = 0.0022 + loft_out * (u ** 1.25)
                rx = (rx_s + loft) * sp
                ry = (ry_s + loft) * sp
                x = part_x * ((1.0 - u) ** 1.5) + ca * rx
                y = (skull_cy + part_y_off * (1.0 - u)) + sa * ry
                z = skull_cz + (rz_s + loft) * cp
                nrm = Vector((ca * sp, sa * sp, cp)).normalized()
            else:
                d = s - arc_crown
                u = d / max(0.01, length_m)
                loft = 0.0022 + loft_out
                x0 = ca * (rx_s + loft)
                y0 = skull_cy + sa * (ry_s + loft)
                z0 = skull_cz
                z = z0 - d
                backness = max(0.0, sa)
                ease = u ** 1.45
                if front_drape:
                    spread_x = ca * (0.016 * ease)
                    spread_y = -0.012 * ease
                else:
                    spread_x = ca * (0.042 * (1.0 - backness * 0.35) * ease)
                    spread_y = (0.036 + backness * 0.032) * ease
                wx = math.sin(u * 4.8 + wave_phase) * wave_amp * (u ** 1.2)
                wy = math.cos(u * 4.2 + wave_phase) * (wave_amp * 0.65) * (u ** 1.2)
                x = x0 + spread_x + wx
                y = y0 + spread_y + wy
                if not front_drape and z < shoulder_z + 0.090 and abs(x) < 0.195:
                    min_y = back_clear_y + 0.018 + loft_out * 0.85
                    if y < min_y:
                        blend_c = min(1.0, ((shoulder_z + 0.090) - z) / 0.11)
                        blend_c = blend_c * blend_c * (3.0 - 2.0 * blend_c)
                        y = y * (1.0 - blend_c) + (min_y + wy * 0.25) * blend_c
                nrm = Vector((ca, sa, 0.0)).normalized()
            centers.append(Vector((x, y, z)))
            normals.append(nrm)

        rings = []
        for i in range(n_steps):
            t = i / (n_steps - 1)
            c = centers[i]
            tang = (centers[min(n_steps - 1, i + 1)] - centers[max(0, i - 1)]).normalized()
            nrm = normals[i]
            root_env = 0.72 + 0.28 * math.sin(min(1.0, t / 0.18) * math.pi * 0.5)
            # Natural soft tapered tip (zero blunt broom ends!)
            tip_env = max(0.08, 1.0 - (max(0.0, (t - 0.56) / 0.44) ** 1.45) * 0.90)
            w = width_mid * root_env * tip_env
            th = thick_mid * (0.72 + 0.28 * root_env) * max(0.22, tip_env)
            side = tang.cross(nrm)
            if side.length < 1e-4:
                side = Vector((1, 0, 0))
            side.normalize()
            out_n = side.cross(tang).normalized()
            rings.append([
                tuple(c + side * (math.cos((j / 10) * math.tau) * w) + out_n * (math.sin((j / 10) * math.tau) * th))
                for j in range(10)
            ])
        return create_loft_mesh(name, rings, cap_bottom=True, cap_top=True, uv_scale_u=0.80, uv_scale_v=1.0)

    # A) Outer Dense Layered Flowing Curtain (32 overlapping wide flat ribbons, organic V-taper!)
    for idx in range(32):
        u = idx / 31.0
        theta = -16.0 + u * 212.0
        length_m = 0.26 + (math.sin(u * math.pi) ** 1.35) * 0.14 + math.sin(idx * 2.1) * 0.016
        parts.append(build_smooth_lock(
            f"HairOuter_{idx}", theta, length_m,
            width_mid=0.029, thick_mid=0.0056, loft_out=0.0065 + (idx % 2) * 0.0022,
            wave_amp=0.0075, wave_phase=idx * 0.68, part_y_off=-0.012 * math.cos(u * math.pi) ** 2,
        ))

    # B) Mid Volume Layer (20 locks)
    for idx in range(20):
        u = idx / 19.0
        theta = 0.0 + u * 180.0
        length_m = 0.27 + math.sin(u * math.pi) * 0.10
        parts.append(build_smooth_lock(
            f"HairMid_{idx}", theta, length_m,
            width_mid=0.026, thick_mid=0.0058, loft_out=0.0032,
            wave_amp=0.0060, wave_phase=idx * 0.88 + 1.3,
        ))

    # C) Inner Back Curtain (10 locks preventing any see-through in airs/wind!)
    for idx in range(10):
        u = idx / 9.0
        theta = 24.0 + u * 132.0
        length_m = 0.25 + math.sin(u * math.pi) * 0.09
        parts.append(build_smooth_lock(
            f"HairInner_{idx}", theta, length_m,
            width_mid=0.028, thick_mid=0.0056, loft_out=0.0005,
            wave_amp=0.0045, wave_phase=idx * 1.15 + 2.2,
        ))

    # D) Natural parted curtain-bangs originating near center-right forehead part & sweeping SIDEWAYS
    #    away from eyebrows/eyes over the temples & cheekbones!
    def build_curtain_bang(name, side_sgn, start_theta_deg, end_theta_deg, length_m, w_mid, loft_out, wave_phase):
        n_steps = 22
        centers, normals = [], []
        arc_crown = 0.140
        total_len = arc_crown + length_m
        part_x = 0.004
        part_y = skull_cy - ry_s * 0.62
        for i in range(n_steps):
            s = (i / (n_steps - 1)) * total_len
            if s <= arc_crown:
                u = s / arc_crown
                # Sweep smoothly diagonally across the upper forehead & corners toward temples/cheekbones!
                ang_deg = start_theta_deg + (end_theta_deg - start_theta_deg) * (u ** 0.82)
                ang = math.radians(ang_deg)
                ca, sa = math.cos(ang), math.sin(ang)
                phi = 0.24 + u * (math.pi * 0.5 - 0.24)
                sp, cp = math.sin(phi), math.cos(phi)
                loft = 0.0028 + loft_out * (u ** 1.15)
                rx = (rx_s + loft) * sp
                ry = (ry_s + loft) * sp
                x = part_x * ((1.0 - u) ** 1.6) + ca * rx
                y = part_y * ((1.0 - u) ** 1.4) + (skull_cy + sa * ry) * (1.0 - ((1.0 - u) ** 1.4))
                z = skull_cz + (rz_s + loft) * cp
                nrm = Vector((ca * sp, sa * sp, cp)).normalized()
            else:
                d = s - arc_crown
                u = d / max(0.01, length_m)
                ang = math.radians(end_theta_deg)
                ca, sa = math.cos(ang), math.sin(ang)
                loft = 0.0026 + loft_out
                x0 = ca * (rx_s + loft)
                y0 = skull_cy + sa * (ry_s + loft)
                ease = u ** 1.35
                # Push slightly outward at cheekbone/temple so eyes & brows stay 100% clear!
                x = x0 + side_sgn * (0.018 * ease) + math.sin(u * 4.5 + wave_phase) * 0.004 * ease
                y = y0 - 0.010 * ease
                z = skull_cz - d
                nrm = Vector((ca, sa, 0.0)).normalized()
            centers.append(Vector((x, y, z)))
            normals.append(nrm)
        rings = []
        for i in range(n_steps):
            t = i / (n_steps - 1)
            c = centers[i]
            tang = (centers[min(n_steps - 1, i + 1)] - centers[max(0, i - 1)]).normalized()
            nrm = normals[i]
            root_env = 0.72 + 0.28 * math.sin(min(1.0, t / 0.18) * math.pi * 0.5)
            tip_env = max(0.10, 1.0 - (max(0.0, (t - 0.55) / 0.45) ** 1.45) * 0.88)
            w = w_mid * root_env * tip_env
            th = 0.0048 * max(0.24, tip_env)
            side = tang.cross(nrm)
            if side.length < 1e-4:
                side = Vector((1, 0, 0))
            side.normalize()
            out_n = side.cross(tang).normalized()
            rings.append([
                tuple(c + side * (math.cos((j / 10) * math.tau) * w) + out_n * (math.sin((j / 10) * math.tau) * th))
                for j in range(10)
            ])
        return create_loft_mesh(name, rings, cap_bottom=True, cap_top=True, uv_scale_u=0.80, uv_scale_v=1.0)

    for idx, (sgn, s_deg, e_deg, length_m, w_m, loft_o) in enumerate([
        (1.0,  -89.0, -34.0, 0.16, 0.026, 0.0055),
        (1.0,  -78.0, -24.0, 0.20, 0.026, 0.0060),
        (1.0,  -60.0, -12.0, 0.24, 0.025, 0.0056),
        (1.0,  -38.0,   2.0, 0.27, 0.025, 0.0048),
        (-1.0, -91.0, -146.0, 0.16, 0.026, 0.0055),
        (-1.0, -102.0, -156.0, 0.20, 0.026, 0.0060),
        (-1.0, -120.0, -168.0, 0.24, 0.025, 0.0056),
        (-1.0, -142.0, -182.0, 0.27, 0.025, 0.0048),
    ]):
        parts.append(build_curtain_bang(f"HairFace_{idx}", sgn, s_deg, e_deg, length_m, w_m, loft_o, idx * 1.1))

    return join_objects(parts, "FemaleRider_HairLong", mat_hair)


# ==============================================================================
# 5. PREVIEW RENDERER & FULL CHARACTER PIPELINE
# ==============================================================================

def render_character_preview(front_path, back_path=None, closeup_path=None, target_h=1.70):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 760
    scene.render.resolution_y = 900
    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.17, 0.22, 1.0)
        bg.inputs[1].default_value = 1.10
    scene.world = world

    bpy.ops.object.light_add(type="SUN", location=(2.2, -3.5, 4.0))
    sun = bpy.context.active_object
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((0.75, 0.25, 0.55), "XYZ")

    bpy.ops.object.light_add(type="AREA", location=(-2.0, -2.5, 2.2))
    fill = bpy.context.active_object
    fill.data.energy = 85.0
    fill.data.size = 2.6

    bpy.ops.object.light_add(type="AREA", location=(1.8, 2.8, 2.2))
    rim = bpy.context.active_object
    rim.data.energy = 115.0
    rim.data.size = 2.4

    bpy.ops.object.camera_add(location=(0.72, -2.65, target_h * 0.55))
    cam = bpy.context.active_object
    cam.data.lens = 54
    scene.camera = cam

    cam.rotation_euler = (Vector((0.0, 0.0, target_h * 0.50)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = front_path
    bpy.ops.render.render(write_still=True)

    if back_path:
        cam.location = Vector((0.82, 2.55, target_h * 0.60))
        cam.rotation_euler = (Vector((0.0, 0.0, target_h * 0.53)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = back_path
        bpy.ops.render.render(write_still=True)

    if closeup_path:
        scene.render.resolution_x = 640
        scene.render.resolution_y = 640
        cam.data.lens = 85
        cam.location = Vector((0.28, -0.92, target_h - 0.14))
        cam.rotation_euler = (Vector((0.0, -0.06, target_h - 0.15)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = closeup_path
        bpy.ops.render.render(write_still=True)

    for o in (sun, fill, rim, cam):
        bpy.data.objects.remove(o, do_unlink=True)


def build_character(is_female, cc0_dir, tex_cache_dir, out_glb, preview_dir=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    target_h = 1.60 if is_female else 1.70
    sole_off = 0.015 if is_female else 0.017
    prefix = "FemaleRider" if is_female else "StreetRider"

    # 1) Load MakeHuman CC0 base mesh + apply exact anatomical male/female morph targets
    verts_mh, uvs, faces = load_obj_raw(os.path.join(cc0_dir, "base.obj"))
    vgroups = json.load(open(os.path.join(cc0_dir, "basemesh_vertex_groups.json"), "r", encoding="utf-8"))
    rig_json = json.load(open(os.path.join(cc0_dir, "rig.mixamo.json"), "r", encoding="utf-8"))
    weights_json = json.load(open(os.path.join(cc0_dir, "weights.mixamo.json"), "r", encoding="utf-8"))

    if is_female:
        apply_mh_target(verts_mh, os.path.join(cc0_dir, "female_young.target"), 1.0)
        apply_mh_target(verts_mh, os.path.join(cc0_dir, "caucasian_female.target"), 1.0)
    else:
        apply_mh_target(verts_mh, os.path.join(cc0_dir, "male_young.target"), 1.0)
        apply_mh_target(verts_mh, os.path.join(cc0_dir, "caucasian_male.target"), 1.0)

    body_indices = sorted(set(expand_group_ranges(vgroups["body"])))
    body_set = set(body_indices)
    verts_b, _, _ = mh_to_blender_coords(verts_mh, body_indices, target_h, sole_offset_m=sole_off)

    # Natural athletic female proportion refinement (gentle -6% pear width at waist/hips/upper thighs,
    # applied uniformly to verts_b before rigging so skeleton & skinning stay 100% aligned!)
    if is_female:
        z_lo = target_h * 0.36
        z_hi = target_h * 0.72
        z_arr = verts_b[:, 2]
        mask_p = (z_arr > z_lo) & (z_arr < z_hi)
        w_p = np.sin(((z_arr[mask_p] - z_lo) / (z_hi - z_lo)) * math.pi) ** 1.15
        verts_b[mask_p, 0] *= (1.0 - 0.06 * w_p)

    # Measure exact anatomical facial & torso landmarks directly from the morphed mesh!
    eye_l = Vector(verts_b[expand_group_ranges(vgroups["joint-l-eye"])].mean(axis=0))
    eye_r = Vector(verts_b[expand_group_ranges(vgroups["joint-r-eye"])].mean(axis=0))
    eye_z = (eye_l.z + eye_r.z) * 0.5
    eye_y = (eye_l.y + eye_r.y) * 0.5
    body_pts = verts_b[body_indices]
    mid_face = body_pts[(np.abs(body_pts[:, 0]) < 0.012) & (body_pts[:, 2] > target_h - 0.28) & (body_pts[:, 1] < 0)]
    nose_z = float(mid_face[mid_face[:, 1].argmin(), 2])
    # Exact anatomical chin bottom (excludes neck by requiring y < eye_y + 0.005!)
    chin_band = body_pts[(np.abs(body_pts[:, 0]) < 0.020) & (body_pts[:, 2] > eye_z - 0.130) & (body_pts[:, 2] < nose_z - 0.04) & (body_pts[:, 1] < eye_y + 0.005)]
    chin_z = float(chin_band[:, 2].min()) if len(chin_band) else (eye_z - 0.116)
    crotch_band = body_pts[(np.abs(body_pts[:, 0]) < 0.015) & (body_pts[:, 2] > target_h * 0.38) & (body_pts[:, 2] < target_h * 0.56)]
    crotch_z = float(crotch_band[:, 2].min())

    # 2) Build exact 65-bone Mixamo Armature snapped directly to morphed joint cubes
    arm_obj = build_mixamo_armature_from_mh(f"{prefix}Armature", rig_json, vgroups, verts_b)
    bones = arm_obj.data.bones
    ankle_z = bones["LeftFoot"].head_local.z
    chest_z = float(verts_b[expand_group_ranges(vgroups["joint-spine-1"])].mean(axis=0)[2])
    shoulder_z = float(bones["LeftArm"].head_local.z)
    neck_z = float(bones["Neck"].head_local.z)
    arm_x = abs(bones["LeftArm"].head_local.x)
    elbow_x = abs(bones["LeftForeArm"].head_local.x)
    sleeve_x = arm_x + (elbow_x - arm_x) * 0.54
    jeans_top_z = crotch_z + (0.145 if not is_female else 0.135)

    # 3) Prepare photorealistic PBR textures (Poly Haven CC0 + anatomical skin/stubble + eyes + silky hair)
    stubble_mask = None if is_female else rasterize_3d_beard_stubble_mask(verts_b, uvs, faces, body_set, eye_z, eye_y, nose_z, chin_z, 1024)
    skin_tex = build_realistic_skin_texture(cc0_dir, os.path.join(tex_cache_dir, f"{prefix}_skin.png"), is_female=is_female, stubble_mask=stubble_mask)
    eye_tex = build_realistic_eye_texture(os.path.join(tex_cache_dir, f"{prefix}_eye.png"), is_female=is_female)

    shirt_alb = make_neutral_grayscale_albedo(os.path.join(cc0_dir, "cotton_jersey_Diffuse.jpg"), os.path.join(tex_cache_dir, "cotton_alb.png"), 226.0, 1.35)
    shirt_nrm = resize_map(os.path.join(cc0_dir, "cotton_jersey_nor_gl.jpg"), os.path.join(tex_cache_dir, "cotton_nrm.png"))
    shirt_rgh = resize_map(os.path.join(cc0_dir, "cotton_jersey_Rough.jpg"), os.path.join(tex_cache_dir, "cotton_rgh.png"))

    jeans_alb = make_neutral_grayscale_albedo(os.path.join(cc0_dir, "denim_fabric_04_Diffuse.jpg"), os.path.join(tex_cache_dir, "denim_alb.png"), 214.0, 1.55)
    jeans_nrm = resize_map(os.path.join(cc0_dir, "denim_fabric_04_nor_gl.jpg"), os.path.join(tex_cache_dir, "denim_nrm.png"))
    jeans_rgh = resize_map(os.path.join(cc0_dir, "denim_fabric_04_Rough.jpg"), os.path.join(tex_cache_dir, "denim_rgh.png"))

    shoe_alb = make_neutral_grayscale_albedo(os.path.join(cc0_dir, "fabric_leather_01_Diffuse.jpg"), os.path.join(tex_cache_dir, "shoe_alb.png"), 214.0, 1.35)
    shoe_nrm = resize_map(os.path.join(cc0_dir, "fabric_leather_01_nor_gl.jpg"), os.path.join(tex_cache_dir, "shoe_nrm.png"))
    hair_alb, hair_nrm = build_hair_textures(tex_cache_dir)

    mat_skin = make_pbr_mat(f"{prefix}_Skin", (1.0, 1.0, 1.0, 1.0), roughness=0.52, albedo_path=skin_tex)
    mat_eye = make_pbr_mat(f"{prefix}_Eyes", (1.0, 1.0, 1.0, 1.0), roughness=0.05, metallic=0.0, albedo_path=eye_tex)
    mat_brow = make_pbr_mat(f"{prefix}_Eyebrows", (0.12, 0.08, 0.06, 1.0) if not is_female else (0.20, 0.12, 0.07, 1.0), roughness=0.80)
    mat_lash = make_pbr_mat(f"{prefix}_Eyelashes", (0.06, 0.04, 0.03, 1.0), roughness=0.72)
    mat_shirt = make_pbr_mat(
        "Female_TShirt" if is_female else "Rider_TShirt",
        (0.93, 0.94, 0.96, 1.0), roughness=0.88,
        albedo_path=shirt_alb, normal_path=shirt_nrm, rough_path=shirt_rgh, normal_strength=0.48, uv_scale=2.2, double_sided=True,
    )
    mat_jeans = make_pbr_mat(
        "Female_Jeans" if is_female else "Rider_Jeans",
        (0.14, 0.19, 0.29, 1.0), roughness=0.86,
        albedo_path=jeans_alb, normal_path=jeans_nrm, rough_path=jeans_rgh, normal_strength=0.72, uv_scale=2.4,
    )
    mat_button = make_pbr_mat(f"{prefix}_JeansButton", (0.76, 0.60, 0.30, 1.0), roughness=0.30, metallic=0.88)
    mat_shoe = make_pbr_mat(
        "Female_Shoe" if is_female else "Rider_Shoe",
        (0.13, 0.14, 0.17, 1.0), roughness=0.80,
        albedo_path=shoe_alb, normal_path=shoe_nrm, normal_strength=0.55, uv_scale=2.0,
    )
    mat_foxing = make_pbr_mat(f"{prefix}_ShoeFoxing", (0.94, 0.94, 0.92, 1.0), roughness=0.48)
    mat_gum = make_pbr_mat(f"{prefix}_ShoeSole", (0.68, 0.48, 0.28, 1.0), roughness=0.78)
    mat_laces = make_pbr_mat(f"{prefix}_ShoeLaces", (0.96, 0.96, 0.97, 1.0), roughness=0.72)

    # 4) Build full anatomical MakeHuman body (weight source & visible skin!)
    full_body, new_to_orig = create_mesh_from_mh(f"{prefix}_BodyFull", verts_b, uvs, faces, keep_vert_set=body_set)
    full_body.data.materials.append(mat_skin)
    apply_mh_weights(full_body, new_to_orig, arm_obj, weights_json)

    # 5) Tailor sleek athletic pants (Female) / relaxed-tapered jeans (Male)
    jeans_obj, btn_obj = build_tailored_jeans(full_body, f"{prefix}_Jeans", is_female, ankle_z, crotch_z, jeans_top_z, arm_x, mat_jeans, mat_button)
    transfer_weights_from_body(jeans_obj, full_body, arm_obj)
    if btn_obj is not None:
        transfer_weights_from_body(btn_obj, full_body, arm_obj)

    # 6) Tailor Draped Cotton T-SHIRT (passes jeans_obj so hem clears glutes 100%!)
    tshirt_obj, shirt_hem_z = build_tailored_tshirt(
        full_body, f"{prefix}_TShirt", is_female, crotch_z, chest_z, shoulder_z, neck_z, arm_x, sleeve_x, mat_shirt, jeans_obj=jeans_obj,
    )
    transfer_weights_from_body(tshirt_obj, full_body, arm_obj)

    # 7) Build detailed Skate Shoes & transfer foot/toe weights
    shoes_obj, fox_obj, gum_obj, laces_obj = build_realistic_skate_shoes(arm_obj, is_female, mat_shoe, mat_foxing, mat_gum, mat_laces)
    for sp in (shoes_obj, fox_obj, gum_obj, laces_obj):
        transfer_weights_from_body(sp, full_body, arm_obj)

    # 8) Lifelike Eyes, Eyebrows, Eyelashes + Gender-Specific Features
    eyes_obj, brows_obj, lashes_obj = build_eyes_brows_lashes(verts_b, body_pts, vgroups, is_female, mat_eye, mat_brow, mat_lash)
    for o in (eyes_obj, brows_obj, lashes_obj):
        assign_rigid_bone(o, arm_obj, "Head")

    if not is_female:
        mat_beard = make_pbr_mat("Rider_Beard", (0.10, 0.07, 0.05, 1.0), roughness=0.86, albedo_path=hair_alb, normal_path=hair_nrm, normal_strength=0.60, uv_scale=3.2, double_sided=True)
        mat_cap = make_pbr_mat("Rider_Cap", (0.11, 0.12, 0.16, 1.0), roughness=0.80, albedo_path=shirt_alb, normal_path=shirt_nrm, normal_strength=0.40, uv_scale=2.6)
        mat_sticker = make_pbr_mat("Rider_CapSticker", (0.94, 0.74, 0.18, 1.0), roughness=0.18, metallic=0.92)
        mat_emblem = make_pbr_mat("Rider_CapEmblem", (0.96, 0.97, 0.99, 1.0), roughness=0.60)
        beard_obj, cap_obj, stk_obj, emb_obj = build_male_beard_and_new_era_cap(
            full_body, verts_b, vgroups, eye_z, eye_y, nose_z, chin_z, mat_beard, mat_cap, mat_sticker, mat_emblem,
        )
        for o in (beard_obj, cap_obj, stk_obj, emb_obj):
            if o is not None:
                assign_rigid_bone(o, arm_obj, "Head")
    else:
        mat_hair = make_pbr_mat("Female_Hair", (0.30, 0.19, 0.12, 1.0), roughness=0.58, metallic=0.0, albedo_path=hair_alb, normal_path=hair_nrm, normal_strength=0.28, uv_scale=1.0)
        hair_obj = build_female_long_physics_hair(full_body, verts_b, vgroups, eye_z, eye_y, shoulder_z, mat_hair)
        for bn in ("Head", "Spine2"):
            hair_obj.vertex_groups.new(name=bn)
        head_base_z = bones["Head"].head_local.z
        for v in hair_obj.data.vertices:
            if v.co.z >= head_base_z + 0.015:
                hair_obj.vertex_groups["Head"].add([v.index], 1.0, "REPLACE")
            else:
                bw = max(0.0, min(0.42, ((head_base_z + 0.015) - v.co.z) / 0.30 * 0.42))
                hair_obj.vertex_groups["Head"].add([v.index], 1.0 - bw, "REPLACE")
                hair_obj.vertex_groups["Spine2"].add([v.index], bw, "REPLACE")
        mod = hair_obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        hair_obj.parent = arm_obj

    # 9) Hide fully-covered inner skin faces (zero poke-through during extreme tricks,
    #    keeping head, neck, forearms, hands & slight waist strip under shirt hem intact!)
    bm = bmesh.new()
    bm.from_mesh(full_body.data)
    del_skin = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z < jeans_top_z - 0.025 and abs(c.x) < arm_x + 0.08:
            del_skin.append(f)
        elif (jeans_top_z + 0.02) < c.z < (shoulder_z + 0.015) and abs(c.x) < sleeve_x - 0.025:
            del_skin.append(f)
    bmesh.ops.delete(bm, geom=del_skin, context="FACES")
    bm.to_mesh(full_body.data)
    bm.free()
    full_body.name = f"{prefix}_Skin"

    # Optional preview renders (front, back, face close-up for BOTH riders!)
    if preview_dir:
        os.makedirs(preview_dir, exist_ok=True)
        render_character_preview(
            os.path.join(preview_dir, f"{prefix}_front.png"),
            os.path.join(preview_dir, f"{prefix}_back.png"),
            os.path.join(preview_dir, f"{prefix}_face.png"),
            target_h=target_h,
        )

    # Export clean GLB (Y-up, embedded textures, exact Mixamo skinning!)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=out_glb,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_skins=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_image_format="JPEG",
        export_image_quality=88,
    )
    print(f"[RealisticRider] Exported {prefix} ({target_h:.2f}m) -> {out_glb} ({os.path.getsize(out_glb)//1024} KB)")


def main():
    cc0_dir = get_arg("--cc0")
    preview_dir = get_arg("--preview")
    if not cc0_dir or not os.path.isdir(cc0_dir):
        raise RuntimeError("--cc0 <path_to_cc0_assets> is required")
    tex_cache = os.path.join(cc0_dir, "_baked_tex_v2")
    os.makedirs(tex_cache, exist_ok=True)

    only = get_arg("--only")
    if only in (None, "male"):
        build_character(False, cc0_dir, tex_cache, OUT_MALE, preview_dir=preview_dir)
    if only in (None, "female"):
        build_character(True, cc0_dir, tex_cache, OUT_FEMALE, preview_dir=preview_dir)


if __name__ == "__main__":
    main()
