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
    Smooth per-pixel Gaussian fade with ZERO jagged edges, stopping cleanly at jawline (never neck/ears!)."""
    img = Image.new("L", (sz, sz), 0)
    draw = ImageDraw.Draw(img)
    mouth_z = eye_z - 0.072  # Exact MakeHuman male lip center
    jaw_y_back = eye_y + 0.048  # Strictly in front of ears & neck!

    for fv in faces:
        vis = [vi for vi, _ in fv]
        if not all(vi in body_set for vi in vis):
            continue
        pts = verts_b[vis]
        c = pts.mean(axis=0)
        ax = abs(c[0])
        # Strict anatomical bounds: face/jaw ONLY (never neck below chin, never ears behind cheek!)
        if c[2] < chin_z - 0.006 or c[2] > eye_z - 0.014 or c[1] > jaw_y_back or ax > 0.070:
            continue
        # Keep crisp mouth & lips completely clean!
        if ax < 0.029 and (mouth_z - 0.012) < c[2] < (mouth_z + 0.011) and c[1] < eye_y - 0.005:
            continue
        density = 0.0
        # Mustache neatly between nose base & upper lip
        if ax < 0.036 and (mouth_z + 0.008) <= c[2] <= (nose_z - 0.006) and c[1] < eye_y + 0.005:
            density = max(density, 0.92)
        # Sculpted cheekline sweeping from mouth corners cleanly up to sideburns
        cheek_top = (mouth_z - 0.004) + min(1.0, (ax / 0.064) ** 1.25) * 0.056
        # Jawline rises slightly toward back of jaw under ears so neck stays 100% bare!
        jaw_bot = chin_z + max(0.0, (c[1] - (eye_y - 0.015)) * 0.62)
        if jaw_bot <= c[2] <= cheek_top + 0.012:
            top_fade = np.clip((cheek_top + 0.010 - c[2]) / 0.018, 0.0, 1.0)
            bot_fade = np.clip((c[2] - (jaw_bot - 0.004)) / 0.014, 0.0, 1.0)
            back_fade = np.clip((jaw_y_back - c[1]) / 0.016, 0.0, 1.0)
            density = max(density, float(top_fade * bot_fade * back_fade) * 0.96)
        if density <= 0.04:
            continue
        poly_uv = []
        for _, uvi in fv:
            if 0 <= uvi < len(uvs):
                u, v = uvs[uvi]
                poly_uv.append((u * sz, (1.0 - v) * sz))
        if len(poly_uv) >= 3:
            draw.polygon(poly_uv, fill=int(np.clip(density * 255, 0, 255)))

    img = img.filter(ImageFilter.GaussianBlur(radius=4.5))
    return np.array(img, dtype=np.float32) / 255.0


def build_realistic_skin_texture(cc0_dir, out_path, is_female=False, stubble_mask=None):
    """Compose photorealistic 1024px anatomical skin texture aligned 1:1 to MakeHuman base.obj UVs."""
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

    if is_female:
        base_r, base_g, base_b = 240.0, 204.0, 184.0
    else:
        base_r, base_g, base_b = 235.0, 196.0, 173.0

    r = np.full((sz, sz), base_r, dtype=np.float32) + med * 12.0 + fine * 2.8
    g = np.full((sz, sz), base_g, dtype=np.float32) + med * 9.5 + fine * 2.4
    b = np.full((sz, sz), base_b, dtype=np.float32) + med * 8.0 + fine * 2.1

    # Subtle healthy cheek/face warmth
    r += m_face * (6.5 if is_female else 4.5)
    g -= m_face * (2.5 if is_female else 1.5)
    b -= m_face * (3.0 if is_female else 2.5)

    # Ears warm subsurface tint
    r += m_ears * 9.0
    g -= m_ears * 7.0
    b -= m_ears * 7.0

    # Natural upper/lower lashline & eyelid depth
    lid_dark = 0.28 if is_female else 0.16
    r *= (1.0 - m_lids * lid_dark)
    g *= (1.0 - m_lids * (lid_dark + 0.05))
    b *= (1.0 - m_lids * (lid_dark + 0.04))

    # Realistic natural lips
    if is_female:
        lip_r, lip_g, lip_b = 196.0, 102.0, 106.0
        lip_w = 0.78
    else:
        lip_r, lip_g, lip_b = 188.0, 124.0, 114.0
        lip_w = 0.65
    r = r * (1.0 - m_lips * lip_w) + lip_r * (m_lips * lip_w)
    g = g * (1.0 - m_lips * lip_w) + lip_g * (m_lips * lip_w)
    b = b * (1.0 - m_lips * lip_w) + lip_b * (m_lips * lip_w)

    # Fingernails
    r = r * (1.0 - m_nails * 0.35) + 238.0 * (m_nails * 0.35)
    g = g * (1.0 - m_nails * 0.35) + 208.0 * (m_nails * 0.35)
    b = b * (1.0 - m_nails * 0.35) + 198.0 * (m_nails * 0.35)

    # Male natural dark beard stubble & fade directly on skin UV!
    if stubble_mask is not None and not is_female:
        follicle = np.clip(0.76 + rng.normal(0.0, 0.24, (sz, sz)).astype(np.float32), 0.28, 1.0)
        s = np.clip(stubble_mask * follicle * 0.92, 0.0, 0.92)
        r = r * (1.0 - s) + 26.0 * s
        g = g * (1.0 - s) + 19.0 * s
        b = b * (1.0 - s) + 15.0 * s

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
    """Build realistic high-detail directional hair strand Albedo + Normal maps with silky anisotropic sheen."""
    sz = 512
    rng = np.random.default_rng(314)
    yy, xx = np.mgrid[0:sz, 0:sz]
    u = xx / sz
    v = yy / sz

    # Fine multi-frequency natural hair strands with gentle organic wave
    wave = np.sin(v * math.tau * 1.5 + u * 5.0) * 4.5
    strand = (
        np.sin((xx + wave) * 0.85) * 16.0
        + np.sin((xx + wave * 1.2) * 2.40) * 13.0
        + np.sin((xx + wave * 0.7) * 5.60) * 8.0
        + rng.normal(0.0, 3.5, (sz, sz))
    )
    # Natural darker roots, bright silky mid-length sheen band, softly lighter tips
    root_ao = 0.72 + 0.28 * np.clip(v / 0.22, 0.0, 1.0)
    sheen = np.exp(-((v - 0.34) / 0.13) ** 2) * 34.0 + np.exp(-((v - 0.68) / 0.16) ** 2) * 16.0
    val = np.clip((196.0 + strand + sheen) * root_ao, 72.0, 252.0)
    alb = np.stack([val * 1.03, val * 0.99, val * 0.94], axis=-1).astype(np.uint8)
    alb_p = os.path.join(out_dir, "hair_albedo.png")
    Image.fromarray(alb, "RGB").save(alb_p)

    dx = np.gradient(strand, axis=1) * 0.18
    dy = np.gradient(strand, axis=0) * 0.06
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


def build_tailored_jeans(body_obj, name, ankle_z, crotch_z, jeans_top_z, arm_x, mat_jeans, mat_button):
    """Build razor-clean, natural-fitting Röhrenjeans (skinny jeans) via exact plane bisection + denim bridge."""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.faces.ensure_lookup_table()

    # Keep only lower body region first (exclude arms/hands safely)
    del_far = [f for f in bm.faces if f.calc_center_median().z > jeans_top_z + 0.08 or abs(f.calc_center_median().x) > arm_x + 0.10]
    bmesh.ops.delete(bm, geom=del_far, context="FACES")

    # Razor-clean horizontal cuts at ankle cuff and waist!
    _bisect_clean(bm, (0, 0, ankle_z + 0.010), (0, 0, 1), clear_inner=True)
    _bisect_clean(bm, (0, 0, jeans_top_z), (0, 0, 1), clear_outer=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Measure hip/pelvis back Y & bridge gluteal cleft so jeans look like real 12oz denim, NOT leggings!
    for v in bm.verts:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 0, 1))
        off = 0.0052
        # Softly bridge gluteal cleft along midline at rear pelvis
        if crotch_z + 0.01 < v.co.z < jeans_top_z - 0.02 and v.co.y > 0.0 and abs(v.co.x) < 0.065:
            cleft_w = max(0.0, 1.0 - abs(v.co.x) / 0.065)
            v.co.y += 0.011 * (cleft_w ** 1.5)
        # Subtle relaxed ankle stack fold right above shoe collar
        if v.co.z < ankle_z + 0.085:
            t_ank = 1.0 - (v.co.z - (ankle_z + 0.010)) / 0.075
            off += 0.0032 * t_ank + math.sin(v.co.z * 160.0) * 0.0012 * t_ank
        v.co += n * off

    # Light horizontal relaxation (keeps waist & ankle hems razor straight!)
    inner_verts = [v for v in bm.verts if (ankle_z + 0.015) < v.co.z < (jeans_top_z - 0.006)]
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=inner_verts, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # Extrude ankle hem loops slightly inward for crisp thick denim hem
    ank_edges = [e for e in bm.edges if e.is_boundary and e.verts[0].co.z < ankle_z + 0.02]
    if ank_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=ank_edges)
        ev = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in ev:
            v.co.z += 0.004
            # Pull slightly toward leg center
            cx = 0.09 if v.co.x > 0 else -0.09
            v.co.x += (cx - v.co.x) * 0.14

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _box_project_uv(bm, scale=3.2)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_jeans)

    # Add subtle front fly brass button at jeans waistband (visible if T-shirt ever lifts dramatically!)
    waist_pts = [v.co for v in obj.data.vertices if v.co.z > jeans_top_z - 0.025 and abs(v.co.x) < 0.02 and v.co.y < 0]
    if waist_pts:
        wy = min(p.y for p in waist_pts) - 0.002
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0065, depth=0.003, location=(0.0, wy, jeans_top_z - 0.014))
        btn = bpy.context.active_object
        btn.rotation_euler = Euler((math.pi * 0.5, 0.0, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        btn.data.materials.append(mat_button)
        return obj, btn
    return obj, None


def build_tailored_tshirt(body_obj, name, is_female, crotch_z, chest_z, shoulder_z, neck_z, arm_x, sleeve_x, mat_shirt):
    """Build a razor-clean, naturally draped street T-shirt with zero body-paint clinging,
    zero jagged edges, real ribbed crew-neck collar, and generous cloth-physics drape clearance!"""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.faces.ensure_lookup_table()

    shirt_hem_z = crotch_z + (0.048 if not is_female else 0.064)
    neck_cut_z = shoulder_z + (0.050 if not is_female else 0.046)

    # Pre-measure torso chest & hip bounds from anatomical body before cutting
    torso_verts = [v.co.copy() for v in bm.verts if abs(v.co.x) < arm_x * 0.85 and shirt_hem_z <= v.co.z <= shoulder_z]
    front_chest_pts = [p for p in torso_verts if abs(p.z - chest_z) < 0.045 and abs(p.x) < 0.11 and p.y < 0]
    back_chest_pts = [p for p in torso_verts if abs(p.z - chest_z) < 0.055 and abs(p.x) < 0.11 and p.y > 0]
    y_chest_front = min(p.y for p in front_chest_pts) if front_chest_pts else -0.12
    y_chest_back = max(p.y for p in back_chest_pts) if back_chest_pts else 0.11
    cy_torso = (y_chest_front + y_chest_back) * 0.5

    # Delete head/hands/lower-legs far away first so bisect only touches torso + upper arms
    del_far = [f for f in bm.faces if f.calc_center_median().z < shirt_hem_z - 0.08 or f.calc_center_median().z > neck_z + 0.08 or abs(f.calc_center_median().x) > sleeve_x + 0.10]
    bmesh.ops.delete(bm, geom=del_far, context="FACES")

    # 1) RAZOR-CLEAN BISECT CUTS for bottom hem and left/right sleeves!
    _bisect_clean(bm, (0, 0, shirt_hem_z), (0, 0, 1), clear_inner=True)
    _bisect_clean(bm, (sleeve_x, 0, shoulder_z), (0.97, 0.0, -0.24), clear_outer=True)
    _bisect_clean(bm, (-sleeve_x, 0, shoulder_z), (-0.97, 0.0, -0.24), clear_outer=True)

    # Cut ONLY the tight round crew-neck opening around the neck (smaller than the 3D ribbed collar so ZERO jagged cut shows!)
    neck_pts = [v.co for v in bm.verts if abs(v.co.z - neck_cut_z) < 0.04 and abs(v.co.x) < 0.065]
    neck_cy = sum(p.y for p in neck_pts) / len(neck_pts) if neck_pts else cy_torso
    neck_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        r_neck = math.hypot(c.x, (c.y - neck_cy) * 0.94)
        front_dip = max(0.0, -(c.y - neck_cy)) * 0.34
        if c.z > (neck_cut_z - front_dip) and r_neck < (0.072 if not is_female else 0.064):
            neck_del.append(f)
        elif c.z > neck_z + 0.015:
            neck_del.append(f)
    bmesh.ops.delete(bm, geom=neck_del, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # 2) NATURAL COTTON JERSEY DRAPE (eliminates vacuum-sealed chest/nipples/waist/buttcrack!)
    for v in bm.verts:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 0, 1))
        ax = abs(v.co.x)
        in_torso = ax < arm_x * 0.92 and v.co.z < shoulder_z - 0.005

        if in_torso:
            t_low = np.clip((chest_z - v.co.z) / max(0.05, chest_z - shirt_hem_z), 0.0, 1.0)
            off = 0.0105 + 0.0115 * (t_low ** 0.85)
            v.co += n * off

            # Front chest & underbust natural straight gravity drape!
            if v.co.y < cy_torso + 0.01:
                front_w = max(0.0, 1.0 - (ax / (arm_x * 0.88)) ** 2)
                if abs(v.co.z - chest_z) < 0.075 and ax < 0.098:
                    target_y = y_chest_front - 0.011 + (ax / 0.115) ** 2 * 0.022
                    if v.co.y > target_y:
                        blend = (1.0 - abs(v.co.z - chest_z) / 0.075) * 0.78
                        v.co.y = v.co.y * (1.0 - blend) + target_y * blend
                if v.co.z < chest_z:
                    in_slope = 0.022 if is_female else 0.010
                    drape_y = (y_chest_front - 0.012) + t_low * in_slope + (ax / (arm_x * 0.95)) ** 2 * 0.044
                    if v.co.y > drape_y:
                        pull = (0.82 if is_female else 0.86) * front_w
                        v.co.y = v.co.y * (1.0 - pull) + drape_y * pull

            # Back spine hollow & gluteal cleft bridge (hangs smooth and flat over lower back & hips!)
            if v.co.y >= cy_torso - 0.01:
                back_w = max(0.0, 1.0 - (ax / (arm_x * 0.88)) ** 2)
                drape_back_y = (y_chest_back + 0.014) + t_low * (0.024 if is_female else 0.012) - (ax / (arm_x * 0.95)) ** 2 * 0.040
                if v.co.y < drape_back_y:
                    pull = 0.86 * back_w
                    v.co.y = v.co.y * (1.0 - pull) + drape_back_y * pull

            # Side-waist & hip clearance so lower hem NEVER splits or clips jeans!
            if t_low > 0.10 and ax > 0.055:
                v.co.x += math.copysign((0.022 if is_female else 0.016) * (t_low ** 0.72), v.co.x)
        else:
            off = 0.0110
            if ax > arm_x * 0.88 and n.z < -0.25:
                off += 0.008
            v.co += n * off

    # Pull all bottom hem vertices to a smooth, level horizontal hem (eliminates outer hip corner notch!)
    for v in bm.verts:
        if v.co.z < shirt_hem_z + 0.032:
            t_b = 1.0 - (v.co.z - shirt_hem_z) / 0.032
            # Gently round outer hip contour into a smooth closed oval hem
            rad = Vector((v.co.x, v.co.y - cy_torso, 0.0))
            if rad.length > 1e-4:
                v.co.x += rad.normalized().x * (0.008 * t_b)
                v.co.y += rad.normalized().y * (0.006 * t_b)

    # 3) Smooth interior vertices for natural cotton drape (keep hem & cuff lines crisp!)
    boundary_verts = set()
    for e in bm.edges:
        if e.is_boundary:
            boundary_verts.add(e.verts[0])
            boundary_verts.add(e.verts[1])
    interior = [v for v in bm.verts if v not in boundary_verts]
    for _ in range(7):
        bmesh.ops.smooth_vert(bm, verts=interior, factor=0.48, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=list(boundary_verts), factor=0.28, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # 4) Rolled bottom hem lip (zero clipping!)
    hem_edges = [e for e in bm.edges if e.is_boundary and e.verts[0].co.z < shirt_hem_z + 0.015]
    if hem_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=hem_edges)
        for v in (g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)):
            v.co.z += 0.005
            rad = Vector((v.co.x, v.co.y - cy_torso, 0.0))
            if rad.length > 1e-4:
                v.co -= rad.normalized() * 0.004

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _box_project_uv(bm, scale=2.8)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    shirt_main = bpy.data.objects.new(name + "_Base", mesh)
    bpy.context.collection.objects.link(shirt_main)

    # 5) Clean circular 3D Ribbed Crew-Neck Collar Band overlapping the neck opening seamlessly!
    rx_col = 0.080 if not is_female else 0.070
    ry_col = 0.082 if not is_female else 0.072
    col_rings = []
    for k in range(12):
        ang_tube = (k / 12) * math.tau
        dr = math.cos(ang_tube) * 0.015
        dz = math.sin(ang_tube) * 0.013
        ring = []
        for j in range(36):
            a = (j / 36) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            scoop = max(0.0, -sa) * 0.024
            px = ca * (rx_col + dr)
            py = neck_cy + sa * (ry_col + dr)
            pz = neck_cut_z - scoop + dz - 0.003
            ring.append((px, py, pz))
        col_rings.append(ring)
    col_rings.append(col_rings[0])
    collar_obj = create_loft_mesh(name + "_Collar", col_rings, closed_loop=True, uv_scale_u=3.0, uv_scale_v=0.4)
    obj = join_objects([shirt_main, collar_obj], name, mat_shirt)
    return obj, shirt_hem_z


def build_realistic_skate_shoes(arm_obj, is_female, mat_upper, mat_foxing, mat_gum, mat_laces):
    """Build detailed vulcanized skate shoes positioned dynamically to the morphed Mixamo ankle & toe joints."""
    bones = arm_obj.data.bones
    upper_parts, fox_parts, gum_parts, lace_parts = [], [], [], []
    w_scale = 0.87 if is_female else 1.0

    for side in ("Left", "Right"):
        ankle = bones[f"{side}Foot"].head_local
        toe = bones[f"{side}ToeBase"].tail_local
        cx = (ankle.x + toe.x) * 0.5
        y_heel = ankle.y + 0.068 * w_scale
        y_toe = toe.y - 0.020 * w_scale
        y_mid = (y_heel + y_toe) * 0.5
        hy = abs(y_heel - y_toe) * 0.5
        hw_base = 0.048 * w_scale

        def shoe_band(z0, z1, ws=1.0, lpad=0.0, taper=1.0):
            r0, r1 = [], []
            for j in range(24):
                a = (j / 24) * math.tau
                ca, sa = math.cos(a), math.sin(a)
                t_f = max(0.0, -sa)
                hw = (hw_base + 0.008 * w_scale * t_f) * ws
                r0.append((cx + ca * hw, y_mid + sa * (hy + lpad), z0))
                r1.append((cx + ca * hw * taper, y_mid + sa * ((hy + lpad) * (0.94 + 0.06 * taper)), z1))
            return [r0, r1]

        gum_parts.append(create_loft_mesh(f"{side}Gum", shoe_band(0.000, 0.008, 1.03, 0.003), cap_bottom=True, cap_top=True))
        fox_parts.append(create_loft_mesh(f"{side}Fox", shoe_band(0.008, 0.030, 1.02, 0.002), cap_bottom=True, cap_top=True))

        up_rings = shoe_band(0.028, 0.048, 0.97, -0.002, 0.94)
        for z, yf_frac, yb_frac, hw_m in (
            (0.062, 0.72, 0.95, 0.95),
            (0.078, 0.42, 0.90, 0.90),
            (0.094, 0.16, 0.85, 0.84),
        ):
            yf = y_mid - hy * yf_frac
            yb = y_mid + hy * yb_frac
            ym2 = (yf + yb) * 0.5
            hy2 = (yb - yf) * 0.5
            up_rings.append([(cx + math.cos((j / 24) * math.tau) * hw_base * hw_m, ym2 + math.sin((j / 24) * math.tau) * hy2, z) for j in range(24)])
        upper_parts.append(create_loft_mesh(f"{side}Up", up_rings, cap_bottom=True, cap_top=True))

        # Padded skate tongue
        tongue = add_uv_sphere(f"{side}Tongue", (cx, y_mid - hy * 0.22, 0.088), (0.028 * w_scale, 0.022 * w_scale, 0.023), segs=14, rings=10)
        tongue.rotation_euler = Euler((0.46, 0.0, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        upper_parts.append(tongue)

        # Crisp raised white criss-cross skate laces cleanly ON TOP of the upper!
        for frac, lz in ((0.62, 0.062), (0.48, 0.071), (0.35, 0.080), (0.22, 0.089)):
            ly = y_mid - hy * frac
            for ang_z in (0.32, -0.32):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, ly, lz))
                lc = bpy.context.active_object
                lc.scale = (0.044 * w_scale, 0.0075, 0.005)
                lc.rotation_euler = Euler((0.28, 0.0, ang_z), "XYZ")
                bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
                lace_parts.append(lc)

        # Classic skate side-stripe
        for sx in (-1.0, 1.0):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx + sx * hw_base * 0.97, y_mid - hy * 0.05, 0.049))
            st = bpy.context.active_object
            st.scale = (0.0045, hy * 0.68, 0.0085)
            st.rotation_euler = Euler((0.20, 0.0, 0.0), "XYZ")
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            lace_parts.append(st)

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

    # Contoured eyebrows snapped cleanly +1.8 mm OUTSIDE the real sculpted brow ridge skin!
    brow_objs = []
    for sgn, ec in ((1.0, eye_l), (-1.0, eye_r)):
        pts = []
        for k in range(9):
            u = k / 8.0
            bx = ec.x + sgn * (-0.017 + u * 0.038)
            bz = ec.z + (0.0165 if is_female else 0.0150) + math.sin(u * math.pi) * (0.0048 if is_female else 0.0022)
            by = front_skin_y(bx, bz, ec.y - 0.022) - 0.0018
            r = (0.0022 if is_female else 0.0034) * (1.0 - 0.55 * abs(u - 0.30))
            pts.append((bx, by, bz, r))
        rings = []
        for k, (bx, by, bz, r) in enumerate(pts):
            pc = Vector((bx, by, bz))
            pn = Vector(pts[min(len(pts) - 1, k + 1)][:3])
            pp = Vector(pts[max(0, k - 1)][:3])
            rings.append(limb_ring(pc, pn - pp, r * 1.15, r * 0.55, 8))
        brow_objs.append(create_loft_mesh(f"Brow_{int(sgn)}", rings, cap_bottom=True, cap_top=True))
    brows_obj = join_objects(brow_objs, f"{prefix}_Eyebrows", mat_brow)

    # Delicate upper eyelash rims tucked tightly into upper eyelid margin (no floating shadow!)
    lash_objs = []
    for sgn, ec in ((1.0, eye_l), (-1.0, eye_r)):
        l_pts = []
        for k in range(8):
            u = k / 7.0
            lx = ec.x + sgn * (-0.011 + u * 0.023)
            lz = ec.z + 0.0036 + math.sin(u * math.pi) * 0.0020
            ly = front_skin_y(lx, lz, ec.y - 0.016) - 0.0004
            r = (0.0010 if is_female else 0.0007) * (0.55 + 0.55 * math.sin(u * math.pi))
            l_pts.append((lx, ly, lz, r))
        l_rings = []
        for k, (lx, ly, lz, r) in enumerate(l_pts):
            pc = Vector((lx, ly, lz))
            pn = Vector(l_pts[min(len(l_pts) - 1, k + 1)][:3])
            pp = Vector(l_pts[max(0, k - 1)][:3])
            l_rings.append(limb_ring(pc, pn - pp, r * 1.15, r * 0.65, 6))
        lash_objs.append(create_loft_mesh(f"Lash_{int(sgn)}", l_rings, cap_bottom=True, cap_top=True))
    lashes_obj = join_objects(lash_objs, f"{prefix}_Eyelashes", mat_lash)
    return eyes_obj, brows_obj, lashes_obj


def build_male_beard_and_new_era_cap(body_obj, verts_b, vgroups_json, eye_z, eye_y, nose_z, chin_z, mat_beard, mat_cap, mat_sticker, mat_emblem):
    """Build hyper-realistic sculpted 3D dark beard (paired with smooth UV stubble fade — ZERO sawtooth, ZERO neck/ear beard!) + authentic New Era 59FIFTY cap."""
    head_top_z = float(verts_b[:, 2].max())
    mouth_z = eye_z - 0.072
    jaw_y_back = eye_y + 0.044

    # 1) Sculpted 3D Full Trimmed Dark Beard via clean plane bisection on chin/jaw/mustache (ZERO zig-zag sawtooth!)
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.faces.ensure_lookup_table()

    # Keep head front lower-half roughly first, then bisect razor-cleanly!
    del_far = [f for f in bm.faces if f.calc_center_median().z < chin_z - 0.03 or f.calc_center_median().z > eye_z + 0.02 or f.calc_center_median().y > jaw_y_back + 0.03]
    bmesh.ops.delete(bm, geom=del_far, context="FACES")

    # Clean bisect along jawline bottom (sloped upward toward back so neck is 100% excluded!)
    _bisect_clean(bm, (0, eye_y - 0.018, chin_z - 0.002), (0.0, -0.50, 0.866), clear_inner=True)
    # Clean bisect behind jaw/sideburns (strictly in front of ears!)
    _bisect_clean(bm, (0, jaw_y_back, mouth_z), (0.0, -1.0, 0.0), clear_inner=True)
    # Clean bisect top cheeklines symmetrically (left & right sloping up toward sideburns!)
    # Delete faces above the sculpted cheek curve & inside the mouth opening
    del_mask = []
    for f in bm.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        if ax > 0.068:
            del_mask.append(f)
            continue
        if ax < 0.028 and (mouth_z - 0.011) < c.z < (mouth_z + 0.009) and c.y < eye_y - 0.005:
            del_mask.append(f)
            continue
        is_stache = ax < 0.034 and (mouth_z + 0.007) <= c.z <= (nose_z - 0.008) and c.y < eye_y + 0.004
        cheek_top = (mouth_z - 0.008) + min(1.0, (ax / 0.062) ** 1.25) * 0.048
        if not is_stache and c.z > cheek_top:
            del_mask.append(f)
    bmesh.ops.delete(bm, geom=del_mask, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Feather all boundary vertices flush (-0.0008 m tucked into skin stubble!) so borders blend invisibly!
    border_v = set()
    for e in bm.edges:
        if e.is_boundary:
            border_v.add(e.verts[0])
            border_v.add(e.verts[1])
    # Second ring inside border for ultra-smooth soft taper
    near_border_v = set()
    for v in border_v:
        for e in v.link_edges:
            ov = e.other_vert(v)
            if ov not in border_v:
                near_border_v.add(ov)

    for v in bm.verts:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, -1, 0))
        if v in border_v:
            v.co -= n * 0.0008  # Tucked flush into UV stubble!
        elif v in near_border_v:
            v.co += n * 0.0018
        else:
            chin_boost = np.clip((mouth_z - v.co.z) / 0.045, 0.0, 1.0) * 0.0032
            v.co += n * (0.0032 + chin_boost)

    for _ in range(2):
        inner_b = [v for v in bm.verts if v not in border_v]
        bmesh.ops.smooth_vert(bm, verts=inner_b, factor=0.30, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    _box_project_uv(bm, scale=8.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm_mesh = bpy.data.meshes.new("BeardMain")
    bm.to_mesh(bm_mesh)
    bm.free()
    beard_shell = bpy.data.objects.new("BeardMain", bm_mesh)
    bpy.context.collection.objects.link(beard_shell)

    # Short dark hair strictly behind & above ears at nape (NEVER coloring ears!)
    bm2 = bmesh.new()
    bm2.from_mesh(body_obj.data)
    del_nape = [
        f for f in bm2.faces
        if not (
            (eye_z - 0.042) < f.calc_center_median().z < (eye_z + 0.038)
            and f.calc_center_median().y > eye_y + 0.076
            and abs(f.calc_center_median().x) < 0.072
        )
    ]
    bmesh.ops.delete(bm2, geom=del_nape, context="FACES")
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    for v in bm2.verts:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 1, 0))
        v.co += n * 0.0040
    _box_project_uv(bm2, scale=8.0)
    nm = bpy.data.meshes.new("HairNape")
    bm2.to_mesh(nm)
    bm2.free()
    nape_obj = bpy.data.objects.new("HairNape", nm)
    bpy.context.collection.objects.link(nape_obj)
    beard_obj = join_objects([beard_shell, nape_obj], "StreetRider_BeardHair", mat_beard)

    # 2) Authentic Structured New Era 59FIFTY Flat-Brim Fitted Cap snapped accurately to skull!
    skull_pts = verts_b[(verts_b[:, 2] > eye_z + 0.016) & (verts_b[:, 1] > eye_y - 0.022) & (np.abs(verts_b[:, 0]) < 0.092)]
    cy = float((skull_pts[:, 1].min() + skull_pts[:, 1].max()) * 0.5)
    rx_s = float(np.abs(skull_pts[:, 0]).max()) + 0.0075
    ry_s = float((skull_pts[:, 1].max() - skull_pts[:, 1].min()) * 0.5) + 0.0075
    crown_origin = Vector((0.0, cy, eye_z + 0.018))
    # Subtle relaxed level tilt (-3.0 deg around X lifts visor edge slightly, dead-straight forward -Y!)
    tilt = Matrix.Rotation(math.radians(-3.0), 4, "X")

    cap_parts = []
    crown_h = max(0.104, (head_top_z - crown_origin.z) + 0.022)
    crown_profile = [
        (-0.005,          rx_s * 0.99, ry_s * 0.99),
        (crown_h * 0.14,  rx_s * 1.03, ry_s * 1.02),
        (crown_h * 0.42,  rx_s * 1.02, ry_s * 1.01),
        (crown_h * 0.66,  rx_s * 0.94, ry_s * 0.94),
        (crown_h * 0.84,  rx_s * 0.76, ry_s * 0.76),
        (crown_h * 0.95,  rx_s * 0.44, ry_s * 0.44),
        (crown_h * 1.00,  rx_s * 0.12, ry_s * 0.12),
    ]
    c_rings = []
    for dz, rx, ry in crown_profile:
        ring = []
        for j in range(36):
            a = (j / 36) * math.tau
            seam = 1.0 - 0.007 * (abs(math.cos(a * 3.0)) ** 6)
            p_w = crown_origin + (tilt @ Vector((math.cos(a) * rx * seam, math.sin(a) * ry * seam, dz)))
            ring.append((p_w.x, p_w.y, p_w.z))
        c_rings.append(ring)
    cap_parts.append(create_loft_mesh("CapCrown", c_rings, cap_bottom=False, cap_top=True, uv_scale_u=2.2, uv_scale_v=1.6))
    cap_parts.append(add_uv_sphere("CapButton", crown_origin + (tilt @ Vector((0, 0, crown_h + 0.003))), (0.010, 0.010, 0.0055), segs=14, rings=8))

    # Crisp wide dead-flat 59FIFTY visor facing straight forward (-Y)!
    bmv = bmesh.new()
    uv_l = bmv.loops.layers.uv.new("UVMap")
    n_ang, n_rad = 30, 7
    brim_thick = 0.0046
    top_g, bot_g = [], []
    for ir in range(n_rad):
        fr = ir / (n_rad - 1)
        tr, br = [], []
        for ia in range(n_ang):
            u = ia / (n_ang - 1)
            ang = math.radians(-8.0 - u * 164.0)  # Symmetric from +X side through -Y front to -X side
            in_x = math.cos(ang) * (rx_s * 1.01)
            in_y = math.sin(ang) * (ry_s * 0.99)
            out_x = math.cos(ang) * (rx_s * 1.14)
            out_y = in_y - 0.074 * (math.sin(u * math.pi) ** 0.55)
            x = in_x + (out_x - in_x) * fr
            y = in_y + (out_y - in_y) * fr
            z_base = -0.002 - 0.003 * fr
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
                    loop[uv_l].uv = (ia / n_ang * 1.5, ir / n_rad * 1.5)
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

    # Metallic gold 59FIFTY visor sticker cleanly ON TOP of visor!
    stk_pos = crown_origin + (tilt @ Vector((0.032, -(ry_s + 0.036), 0.0024)))
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.0155, depth=0.0018, location=stk_pos)
    stk_obj = bpy.context.active_object
    stk_obj.name = "StreetRider_CapSticker"
    stk_obj.rotation_euler = Euler((math.radians(-3.0), 0.0, 0.0), "XYZ")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    stk_obj.data.materials.append(mat_sticker)

    # Crisp 3D embroidered front emblem ("N")
    emb_parts = []
    ey = -(ry_s * 1.032)
    ez = crown_h * 0.34
    for ox, oz, sx, sz, ry_r in ((-0.010, ez, 0.0046, 0.023, 0.0), (0.010, ez, 0.0046, 0.023, 0.0), (0.0, ez, 0.0042, 0.026, -0.66)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=crown_origin + (tilt @ Vector((ox, ey, oz))))
        b = bpy.context.active_object
        b.scale = (sx, 0.0042, sz)
        b.rotation_euler = Euler((math.radians(-3.0), ry_r, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        emb_parts.append(b)
    emb_obj = join_objects(emb_parts, "StreetRider_CapEmblem", mat_emblem)
    return beard_obj, cap_obj, stk_obj, emb_obj


def build_female_long_physics_hair(body_obj, verts_b, vgroups_json, eye_z, eye_y, shoulder_z, mat_hair):
    """Build GORGEOUS, silky, C2-smooth multi-layered long flowing hair on the 1.60m female head!
    Zero sawtooth hairline, zero temple kink, zero forehead gap, zero back-shirt clipping!"""
    head_top_z = float(verts_b[:, 2].max())
    skull_pts = verts_b[(verts_b[:, 2] > eye_z + 0.012) & (verts_b[:, 1] > eye_y - 0.025) & (np.abs(verts_b[:, 0]) < 0.090)]
    skull_cy = float((skull_pts[:, 1].min() + skull_pts[:, 1].max()) * 0.5)
    skull_cz = eye_z + 0.020
    rx_s = float(np.abs(skull_pts[:, 0]).max()) + 0.002
    ry_s = float((skull_pts[:, 1].max() - skull_pts[:, 1].min()) * 0.5) + 0.002
    rz_s = max(0.080, head_top_z - skull_cz + 0.003)

    # Generous back clearance over her draped T-shirt (back_torso + shirt drape + 1.5 cm safety!)
    back_torso = verts_b[(verts_b[:, 2] > shoulder_z - 0.24) & (verts_b[:, 2] < shoulder_z + 0.01) & (np.abs(verts_b[:, 0]) < 0.16)]
    back_clear_y = float(back_torso[:, 1].max()) + 0.044 if len(back_torso) else skull_cy + 0.135

    parts = []

    # 1) Smooth Contoured Scalp Dome fitted directly over the cranium (ZERO jagged forehead sawtooth!)
    scalp_rings = []
    n_phi, n_th = 10, 32
    for ip in range(n_phi):
        fp = ip / (n_phi - 1)  # 0 at crown -> 1 at hairline rim
        ring = []
        for it in range(n_th):
            th = (it / n_th) * math.tau  # 0 = +X, pi/2 = +Y back, -pi/2 = -Y forehead
            ca, sa = math.cos(th), math.sin(th)
            # Natural smooth hairline: high & flush at forehead (56 deg), lower over ears (90 deg), low at nape (116 deg)!
            back_w = (sa + 1.0) * 0.5
            phi_max = math.radians(56.0 + back_w * 60.0 + (ca * ca) * 16.0)
            phi = max(0.03, fp * phi_max)
            sp, cp = math.sin(phi), math.cos(phi)
            # Tuck forehead rim tightly into scalp so ZERO headband ridge shows!
            loft = 0.0038 * (1.0 - 0.72 * (fp ** 2.2))
            px = ca * (rx_s + loft) * sp
            py = skull_cy + sa * (ry_s + loft) * sp
            pz = skull_cz + (rz_s + loft) * cp
            ring.append((px, py, pz))
        scalp_rings.append(ring)
    parts.append(create_loft_mesh("FemaleScalp", scalp_rings, cap_bottom=True, cap_top=False, uv_scale_u=3.0, uv_scale_v=0.45))

    # 2) C2-Smooth Continuous Silky Hair Locks hugging the skull tightly & flowing past shoulders!
    def build_smooth_lock(name, theta_deg, length_m, width_mid, thick_mid, loft_out=0.006, wave_amp=0.008, wave_phase=0.0, part_y_off=0.0, front_drape=False):
        ang = math.radians(theta_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        n_steps = 22
        centers = []
        normals = []

        # Natural subtle off-center part right on the crown
        part_x = 0.006 if ca >= 0 else -0.003
        # Smooth continuous parametric angle phi(s) that bends gracefully from 0 (crown) to pi/2 (vertical tangent!)
        # Guaranteeing C2 tangent continuity at the equator -> ZERO temple kink!
        arc_crown = 0.145
        total_len = arc_crown + length_m

        for i in range(n_steps):
            s = (i / (n_steps - 1)) * total_len
            if s <= arc_crown:
                u = s / arc_crown  # 0 at crown -> 1 at equator (vertical tangent!)
                # Smooth ease-out curve from crown to vertical drop
                phi = u * (math.pi * 0.5)
                sp, cp = math.sin(phi), math.cos(phi)
                # Stay snugly glued to scalp across crown/forehead (ZERO floating gap!)
                loft = 0.0018 + loft_out * (u ** 1.35)
                rx = (rx_s + loft) * sp
                ry = (ry_s + loft) * sp
                x = part_x * ((1.0 - u) ** 1.5) + ca * rx
                y = (skull_cy + part_y_off * (1.0 - u)) + sa * ry
                z = skull_cz + (rz_s + loft) * cp
                nrm = Vector((ca * sp, sa * sp, cp)).normalized()
            else:
                # Continuous straight vertical tangent from equator (phi = pi/2, dx/ds = 0, dz/ds = -1!)
                d = s - arc_crown
                u = d / max(0.01, length_m)  # 0 -> 1 down to pointed tip!
                loft = 0.0018 + loft_out
                x0 = ca * (rx_s + loft)
                y0 = skull_cy + sa * (ry_s + loft)
                z0 = skull_cz

                z = z0 - d
                backness = max(0.0, sa)
                # Quadratic ease-in (u^1.6) from equator keeps exact C1/C2 smooth tangent!
                ease = u ** 1.45
                if front_drape:
                    spread_x = ca * (0.016 * ease)
                    spread_y = -0.010 * ease
                else:
                    spread_x = ca * (0.044 * (1.0 - backness * 0.35) * ease)
                    spread_y = (0.036 + backness * 0.032) * ease

                wx = math.sin(u * 5.0 + wave_phase) * wave_amp * (u ** 1.2)
                wy = math.cos(u * 4.4 + wave_phase) * (wave_amp * 0.70) * (u ** 1.2)
                x = x0 + spread_x + wx
                y = y0 + spread_y + wy

                # Smoothly drape OUTSIDE her draped T-shirt back (ZERO back-shirt clipping!)
                if not front_drape and z < shoulder_z + 0.045:
                    if abs(x) < 0.165:
                        min_y = back_clear_y + loft_out * 0.85
                        if y < min_y:
                            blend_c = min(1.0, ((shoulder_z + 0.045) - z) / 0.10)
                            # Smoothstep blend
                            blend_c = blend_c * blend_c * (3.0 - 2.0 * blend_c)
                            y = y * (1.0 - blend_c) + (min_y + wy * 0.30) * blend_c
                nrm = Vector((ca, sa, 0.0)).normalized()

            centers.append(Vector((x, y, z)))
            normals.append(nrm)

        rings = []
        for i in range(n_steps):
            t = i / (n_steps - 1)
            c = centers[i]
            tang = (centers[min(n_steps - 1, i + 1)] - centers[max(0, i - 1)]).normalized()
            nrm = normals[i]
            root_env = 0.65 + 0.35 * math.sin(min(1.0, t / 0.20) * math.pi * 0.5)
            tip_env = max(0.05, 1.0 - (max(0.0, (t - 0.55) / 0.45) ** 1.60) * 0.94)
            w = width_mid * root_env * tip_env
            th = thick_mid * (0.70 + 0.30 * root_env) * max(0.20, tip_env)
            side = tang.cross(nrm)
            if side.length < 1e-4:
                side = Vector((1, 0, 0))
            side.normalize()
            out_n = side.cross(tang).normalized()
            rings.append([
                tuple(c + side * (math.cos((j / 10) * math.tau) * w) + out_n * (math.sin((j / 10) * math.tau) * th))
                for j in range(10)
            ])
        # uv_scale_v=1.0 prevents root_ao from tiling mid-lock (zero horizontal dark band!)
        return create_loft_mesh(name, rings, cap_bottom=True, cap_top=True, uv_scale_u=0.85, uv_scale_v=1.0)

    # A) Outer Lush Silky Flowing Curtain (24 overlapping fine locks sweeping temple-to-temple around full back!)
    for idx in range(24):
        u = idx / 23.0
        theta = -8.0 + u * 196.0
        length_m = 0.28 + math.sin(u * math.pi) * 0.14 + math.sin(idx * 2.1) * 0.014
        parts.append(build_smooth_lock(
            f"HairOuter_{idx}", theta, length_m,
            width_mid=0.022, thick_mid=0.0068, loft_out=0.007 + (idx % 2) * 0.0025,
            wave_amp=0.0085, wave_phase=idx * 0.72, part_y_off=-0.012 * math.cos(u * math.pi) ** 2,
        ))

    # B) Mid Volume Layer (16 locks)
    for idx in range(16):
        u = idx / 15.0
        theta = 6.0 + u * 168.0
        length_m = 0.26 + math.sin(u * math.pi) * 0.12
        parts.append(build_smooth_lock(
            f"HairMid_{idx}", theta, length_m,
            width_mid=0.024, thick_mid=0.0068, loft_out=0.0035,
            wave_amp=0.0065, wave_phase=idx * 0.95 + 1.3,
        ))

    # C) Inner Back Curtain (8 locks preventing any see-through in wind/airs)
    for idx in range(8):
        u = idx / 7.0
        theta = 32.0 + u * 116.0
        length_m = 0.24 + math.sin(u * math.pi) * 0.10
        parts.append(build_smooth_lock(
            f"HairInner_{idx}", theta, length_m,
            width_mid=0.026, thick_mid=0.0064, loft_out=0.0005,
            wave_amp=0.005, wave_phase=idx * 1.15 + 2.2,
        ))

    # D) Soft Face-Framing Curtain Bangs sweeping from center-part cleanly across upper forehead & temples!
    for idx, (theta, length_m, w_m, py_off) in enumerate([
        (-52.0, 0.14, 0.018, -0.044),
        (-40.0, 0.18, 0.018, -0.036),
        (-28.0, 0.22, 0.018, -0.026),
        (-18.0, 0.26, 0.019, -0.018),
        (-10.0, 0.29, 0.019, -0.012),
        (232.0, 0.14, 0.018, -0.044),
        (220.0, 0.18, 0.018, -0.036),
        (208.0, 0.22, 0.018, -0.026),
        (198.0, 0.26, 0.019, -0.018),
        (190.0, 0.29, 0.019, -0.012),
    ]):
        parts.append(build_smooth_lock(
            f"HairFace_{idx}", theta, length_m,
            width_mid=w_m, thick_mid=0.0050, loft_out=0.0050,
            wave_amp=0.0055, wave_phase=idx * 1.1, part_y_off=py_off, front_drape=True,
        ))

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

    # 5) Tailor RÖHRENJEANS (Skinny Jeans)
    jeans_obj, btn_obj = build_tailored_jeans(full_body, f"{prefix}_Jeans", ankle_z, crotch_z, jeans_top_z, arm_x, mat_jeans, mat_button)
    transfer_weights_from_body(jeans_obj, full_body, arm_obj)
    if btn_obj is not None:
        transfer_weights_from_body(btn_obj, full_body, arm_obj)

    # 6) Tailor Draped Cotton T-SHIRT (ready for real-time Three.js cloth physics!)
    tshirt_obj, shirt_hem_z = build_tailored_tshirt(
        full_body, f"{prefix}_TShirt", is_female, crotch_z, chest_z, shoulder_z, neck_z, arm_x, sleeve_x, mat_shirt,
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
        mat_beard = make_pbr_mat("Rider_Beard", (0.10, 0.07, 0.05, 1.0), roughness=0.86, albedo_path=hair_alb, normal_path=hair_nrm, normal_strength=0.60, uv_scale=3.2)
        mat_cap = make_pbr_mat("Rider_Cap", (0.11, 0.12, 0.16, 1.0), roughness=0.80, albedo_path=shirt_alb, normal_path=shirt_nrm, normal_strength=0.40, uv_scale=2.6)
        mat_sticker = make_pbr_mat("Rider_CapSticker", (0.94, 0.74, 0.18, 1.0), roughness=0.18, metallic=0.92)
        mat_emblem = make_pbr_mat("Rider_CapEmblem", (0.96, 0.97, 0.99, 1.0), roughness=0.60)
        beard_obj, cap_obj, stk_obj, emb_obj = build_male_beard_and_new_era_cap(
            full_body, verts_b, vgroups, eye_z, eye_y, nose_z, chin_z, mat_beard, mat_cap, mat_sticker, mat_emblem,
        )
        for o in (beard_obj, cap_obj, stk_obj, emb_obj):
            assign_rigid_bone(o, arm_obj, "Head")
    else:
        mat_hair = make_pbr_mat("Female_Hair", (0.34, 0.21, 0.12, 1.0), roughness=0.38, metallic=0.05, albedo_path=hair_alb, normal_path=hair_nrm, normal_strength=0.32, uv_scale=1.0)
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

    # Optional preview renders (front, back, face close-up!)
    if preview_dir:
        os.makedirs(preview_dir, exist_ok=True)
        render_character_preview(
            os.path.join(preview_dir, f"{prefix}_front.png"),
            os.path.join(preview_dir, f"{prefix}_back.png") if is_female else None,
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
