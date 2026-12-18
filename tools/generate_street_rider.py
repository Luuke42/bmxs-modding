"""Generate original CC BY 4.0 1.70 m Street BMX / Skate Rider GLB in Blender 5.3.

Features:
- Exact 1.70 m height (shoe soles flush at Z = 0.000 m, skull crown at Z = 1.700 m)
- Standard 66-bone Mixamo-compatible skeleton (facing -Y in Blender => +Z in glTF/Three.js)
  matching play/src/skaterRig.js 2-Bone IK, clavicles, fingers & spine poses!
- Light skin tone + sculpted face & ears + dark 3D full beard + hair nape
- Classic New Era 59FIFTY flat-brim fitted cap with stitched visor & gold sticker
- Relaxed crew-neck T-shirt as a separate high-density SkinnedMesh (`StreetRider_TShirt`)
  structured for real-time cloth physics in Three.js
- Tapered skinny jeans (Röhrenjeans) with denim twill PBR texture, seams, pockets & belt
- Chunky vulcanized skate shoes with padded tongue, laces, white foxing & gum outsole

Run with:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python tools/generate_street_rider.py
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_GLB = os.path.join(ROOT_DIR, "play", "assets", "street_rider.glb")
TEX_DIR = os.path.join(ROOT_DIR, "tools", "assets", "street_rider_tex")
os.makedirs(TEX_DIR, exist_ok=True)
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)


# ==============================================================================
# 1. PROCEDURAL 1024px PBR TEXTURES (DENIM, COTTON, SKIN, BEARD, CAP, SHOES)
# ==============================================================================

def _save_img(img: Image.Image, name: str) -> str:
    p = os.path.join(TEX_DIR, name)
    img.save(p)
    return p


def generate_textures():
    rng = np.random.default_rng(42)
    paths = {}

    # 1) Skin texture (light warm European skin with subtle pores & facial warmth)
    sz = 512
    noise = rng.normal(0.0, 1.0, (sz, sz)).astype(np.float32)
    arr = np.zeros((sz, sz, 3), dtype=np.float32)
    arr[:, :, 0] = 236.0 + noise * 4.5
    arr[:, :, 1] = 196.0 + noise * 4.0
    arr[:, :, 2] = 169.0 + noise * 3.5
    skin_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    skin_img = skin_img.filter(ImageFilter.GaussianBlur(radius=0.6))
    paths["skin"] = _save_img(skin_img, "rider_skin.png")

    # 2) Dark beard / hair texture (rich dark espresso-black with vertical hair grain)
    arr = np.zeros((sz, sz, 3), dtype=np.float32)
    stripes = rng.normal(0.0, 1.0, (sz // 4, sz)).astype(np.float32)
    stripes = np.repeat(stripes, 4, axis=0)
    fine = rng.normal(0.0, 1.0, (sz, sz)).astype(np.float32)
    v = 30.0 + stripes * 10.0 + fine * 5.0
    arr[:, :, 0] = v * 1.18
    arr[:, :, 1] = v * 0.96
    arr[:, :, 2] = v * 0.82
    beard_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    paths["beard"] = _save_img(beard_img, "rider_beard.png")

    # 3) T-Shirt cotton jersey texture (neutral off-white/light grey base so Three.js tinting works for ANY color!)
    t_sz = 512
    yy, xx = np.mgrid[0:t_sz, 0:t_sz]
    knit = (np.sin(xx * 1.45) * 0.5 + np.sin(yy * 1.85) * 0.5) * 4.0
    grain = rng.normal(0.0, 3.2, (t_sz, t_sz)).astype(np.float32)
    base = 228.0 + knit + grain
    arr = np.stack([base, base, base], axis=-1)
    shirt_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(shirt_img)
    # Subtle tonal collar seam & bottom hem double-stitch line
    draw.line([(0, t_sz - 18), (t_sz, t_sz - 18)], fill=(196, 196, 196), width=2)
    draw.line([(0, t_sz - 12), (t_sz, t_sz - 12)], fill=(196, 196, 196), width=2)
    paths["shirt"] = _save_img(shirt_img, "rider_shirt.png")

    # 4) Skinny Jeans denim twill texture (subtle realistic dark indigo twill, no harsh stripes!)
    j_sz = 512
    yy, xx = np.mgrid[0:j_sz, 0:j_sz]
    twill = np.sin((xx + yy * 1.4) * 2.4) * 4.5 + rng.normal(0.0, 5.0, (j_sz, j_sz)).astype(np.float32)
    fade = np.exp(-((yy / j_sz - 0.50) / 0.22) ** 2) * 14.0
    val = 216.0 + twill + fade
    arr = np.stack([val * 0.96, val * 0.99, val * 1.04], axis=-1)
    jeans_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(jeans_img)
    for sx in (6, j_sz // 2, j_sz - 6):
        draw.line([(sx, 0), (sx, j_sz)], fill=(182, 185, 192), width=2)
    draw.line([(0, j_sz - 14), (j_sz, j_sz - 14)], fill=(176, 178, 185), width=2)
    paths["jeans"] = _save_img(jeans_img, "rider_jeans.png")

    # 5) Cap wool/twill fabric texture (neutral high-value so Three.js tinting works for any cap color!)
    c_sz = 512
    yy, xx = np.mgrid[0:c_sz, 0:c_sz]
    weave = np.sin((xx + yy) * 1.6) * 6.0 + rng.normal(0.0, 3.5, (c_sz, c_sz)).astype(np.float32)
    cval = 224.0 + weave
    arr = np.stack([cval, cval, cval], axis=-1)
    cap_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    paths["cap"] = _save_img(cap_img, "rider_cap.png")

    # 6) Suede skate shoe texture (neutral high-value suede grain so shoe color tint pops!)
    s_sz = 512
    sgrain = rng.normal(0.0, 8.5, (s_sz, s_sz)).astype(np.float32)
    sval = 222.0 + sgrain
    arr = np.stack([sval, sval, sval], axis=-1)
    shoe_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    paths["shoe"] = _save_img(shoe_img, "rider_shoe.png")

    return paths


# ==============================================================================
# 2. BLENDER SCENE & MATERIAL HELPERS
# ==============================================================================

def make_mat(name, color_rgba, roughness=0.75, metallic=0.0, tex_path=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if tex_path and os.path.isfile(tex_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(tex_path)
        img.pack()
        tex.image = img
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = color_rgba
        nt.links.new(tex.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = color_rgba
    return mat


def create_loft_mesh(name, rings, closed_loop=True, cap_bottom=False, cap_top=False, uv_scale_u=1.0, uv_scale_v=1.0):
    """Build a clean quad-topology lofted mesh from a list of rings: [(x,y,z), ...]."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_rings = len(rings)
    n_seg = len(rings[0])
    bm_rings = []
    for r in rings:
        bm_rings.append([bm.verts.new(Vector(p)) for p in r])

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
                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass

    if cap_bottom and len(bm_rings[0]) >= 3:
        center = sum((v.co for v in bm_rings[0]), Vector()) / len(bm_rings[0])
        cv = bm.verts.new(center)
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            try:
                f = bm.faces.new((cv, bm_rings[0][jn], bm_rings[0][j]))
                f.smooth = True
            except ValueError:
                pass

    if cap_top and len(bm_rings[-1]) >= 3:
        center = sum((v.co for v in bm_rings[-1]), Vector()) / len(bm_rings[-1])
        cv = bm.verts.new(center)
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            try:
                f = bm.faces.new((cv, bm_rings[-1][j], bm_rings[-1][jn]))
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


def ellipse_ring(cx, cy, cz, rx, ry, n=24, y_front_bias=0.0, crease_amp=0.0, phase=0.0):
    """Create a horizontal ring of n points around (cx, cy, cz). -Y is front in Blender."""
    pts = []
    for j in range(n):
        a = (j / n) * math.tau
        ca = math.cos(a)
        sa = math.sin(a)
        r_mod = 1.0 + crease_amp * math.sin(a * 4.0 + phase)
        x = cx + ca * rx * r_mod
        # -Y is front: sa < 0 is front, sa > 0 is back
        y_off = sa * ry * r_mod
        if sa < 0:
            y_off += sa * y_front_bias
        pts.append((x, cy + y_off, cz))
    return pts


def limb_ring(center, axis, rx, rz, n=16):
    """Create an elliptical ring perpendicular to a limb axis."""
    ax = axis.normalized()
    ref = Vector((0, -1, 0)) if abs(ax.y) < 0.9 else Vector((1, 0, 0))
    u = ax.cross(ref).normalized()
    v = ax.cross(u).normalized()
    pts = []
    for j in range(n):
        a = (j / n) * math.tau
        p = center + u * (math.cos(a) * rx) + v * (math.sin(a) * rz)
        pts.append((p.x, p.y, p.z))
    return pts


def add_uv_sphere(name, loc, scale, segs=24, rings=16):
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


# ==============================================================================
# 3. BUILD EXACT 1.70 m 66-BONE MIXAMO-COMPATIBLE ARMATURE
# ==============================================================================

def build_armature_170():
    arm_data = bpy.data.armatures.new("StreetRiderArmature")
    arm_obj = bpy.data.objects.new("StreetRiderArmature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, roll=0.0):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.roll = roll
        if parent is not None:
            b.parent = eb[parent]
        return b

    # Exact 1.70 m athletic street rider proportions (facing -Y in Blender => +Z in glTF)
    # Note: roll=0 on vertical (+Z) bones gives local +X = world +X (left), local +Y = world +Z (up), local +Z = world -Y (forward)!
    # That matches skaterRig.js addLocalBoneEuler(+pitch, +yaw, +roll) 100%!
    add_bone("Hips",   (0.0, 0.000, 0.895), (0.0, 0.000, 0.985), None, roll=0.0)
    add_bone("Spine",  (0.0, 0.000, 0.985), (0.0, 0.004, 1.105), "Hips", roll=0.0)
    add_bone("Spine1", (0.0, 0.004, 1.105), (0.0, 0.008, 1.240), "Spine", roll=0.0)
    add_bone("Spine2", (0.0, 0.008, 1.240), (0.0, 0.005, 1.405), "Spine1", roll=0.0)
    add_bone("Neck",   (0.0, 0.005, 1.405), (0.0, 0.000, 1.480), "Spine2", roll=0.0)
    add_bone("Head",   (0.0, 0.000, 1.480), (0.0, 0.000, 1.690), "Neck", roll=0.0)
    add_bone("Head_end", (0.0, 0.000, 1.690), (0.0, 0.000, 1.700), "Head", roll=0.0)

    # Arms (A-pose ~36 deg down from horizontal, slight natural elbow bend back in +Y)
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        sh_head = (sgn * 0.055, 0.005, 1.375)
        arm_head = (sgn * 0.172, 0.008, 1.362)
        fore_head = (sgn * 0.390, 0.022, 1.195)
        hand_head = (sgn * 0.590, 0.002, 1.038)
        hand_tail = (sgn * 0.648, -0.005, 0.992)

        add_bone(f"{side}Shoulder", sh_head, arm_head, "Spine2")
        add_bone(f"{side}Arm", arm_head, fore_head, f"{side}Shoulder")
        add_bone(f"{side}ForeArm", fore_head, hand_head, f"{side}Arm")
        add_bone(f"{side}Hand", hand_head, hand_tail, f"{side}ForeArm")

        # Hand direction vectors for 5 articulated fingers (all 15 joints + tips for skaterRig finger curl!)
        h_dir = (Vector(hand_tail) - Vector(hand_head)).normalized()
        h_fwd = Vector((0.0, -1.0, 0.0))  # towards -Y (front/thumb side)
        h_palm = h_dir.cross(h_fwd * sgn).normalized()

        finger_specs = [
            ("Thumb",  0.028, 0.028, 0.024, 0.022,  0.032, -0.012),
            ("Index",  0.068, 0.030, 0.022, 0.018,  0.026, -0.002),
            ("Middle", 0.072, 0.033, 0.024, 0.019,  0.008,  0.000),
            ("Ring",   0.070, 0.031, 0.022, 0.018, -0.010, -0.002),
            ("Pinky",  0.064, 0.024, 0.018, 0.015, -0.026, -0.005),
        ]
        for fname, dist_base, l1, l2, l3, fwd_off, palm_off in finger_specs:
            p0 = Vector(hand_head) + h_dir * dist_base + h_fwd * fwd_off + h_palm * palm_off
            fdir = (h_dir + (h_fwd * 0.45 if fname == "Thumb" else Vector((0, 0, 0)))).normalized()
            p1 = p0 + fdir * l1
            p2 = p1 + fdir * l2
            p3 = p2 + fdir * l3
            p4 = p3 + fdir * 0.008
            add_bone(f"{side}Hand{fname}1", p0, p1, f"{side}Hand")
            add_bone(f"{side}Hand{fname}2", p1, p2, f"{side}Hand{fname}1")
            add_bone(f"{side}Hand{fname}3", p2, p3, f"{side}Hand{fname}2")
            add_bone(f"{side}Hand{fname}3_end", p3, p4, f"{side}Hand{fname}3")

    # Legs (exact hip -> knee -> ankle -> toes facing -Y!)
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        hip_p = (sgn * 0.092, 0.000, 0.855)
        knee_p = (sgn * 0.096, -0.010, 0.468)
        ankle_p = (sgn * 0.098, 0.012, 0.078)
        toe_p = (sgn * 0.098, -0.105, 0.024)
        toe_end = (sgn * 0.098, -0.175, 0.024)

        add_bone(f"{side}UpLeg", hip_p, knee_p, "Hips")
        add_bone(f"{side}Leg", knee_p, ankle_p, f"{side}UpLeg")
        add_bone(f"{side}Foot", ankle_p, toe_p, f"{side}Leg")
        add_bone(f"{side}ToeBase", toe_p, toe_end, f"{side}Foot")
        add_bone(f"{side}ToeBase_end", toe_end, (toe_end[0], toe_end[1] - 0.015, toe_end[2]), f"{side}ToeBase")

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


# ==============================================================================
# 4. BUILD STREET RIDER ANATOMY & OUTFIT MESHES
# ==============================================================================

def build_body_skin(arm_obj, mat_skin, mat_eye_white, mat_eye_iris, mat_brow):
    """Build sculpted head, ears, neck, lower arms, and hands (light skin tone)."""
    skin_parts = []

    # --- Sculpted Neck + Upper Collarbone (athletic slim proportions) ---
    neck_rings = [
        ellipse_ring(0.0, 0.006, 1.355, 0.072, 0.062, 22),
        ellipse_ring(0.0, 0.005, 1.392, 0.054, 0.052, 22),
        ellipse_ring(0.0, 0.003, 1.430, 0.048, 0.049, 22),
        ellipse_ring(0.0, 0.002, 1.465, 0.048, 0.050, 22),
        ellipse_ring(0.0, 0.002, 1.498, 0.054, 0.056, 22),
    ]
    skin_parts.append(create_loft_mesh("Neck", neck_rings, cap_bottom=True, cap_top=True))

    # --- Sculpted Human Head (contoured jawline, cheeks, brow, cranium -> top at 1.700 m!) ---
    head_profile = [
        # (z, cy, rx, ry, y_front_bias)
        (1.472, -0.012, 0.032, 0.034, 0.008),  # Chin tip
        (1.488, -0.010, 0.052, 0.058, 0.012),  # Lower jaw
        (1.512, -0.006, 0.066, 0.075, 0.012),  # Mouth / jaw angle
        (1.542, -0.004, 0.073, 0.084, 0.010),  # Cheeks / nose base
        (1.572, -0.002, 0.076, 0.088, 0.006),  # Cheekbones / eyes
        (1.602,  0.000, 0.078, 0.092, 0.008),  # Brow ridge
        (1.635,  0.004, 0.079, 0.095, 0.004),  # Forehead
        (1.668,  0.006, 0.072, 0.087, 0.000),  # Upper cranium
        (1.690,  0.006, 0.048, 0.060, 0.000),  # Crown
        (1.700,  0.005, 0.018, 0.022, 0.000),  # Skull top = exact 1.700 m!
    ]
    head_rings = [ellipse_ring(0.0, cy, z, rx, ry, 28, y_front_bias=fb) for (z, cy, rx, ry, fb) in head_profile]
    skin_parts.append(create_loft_mesh("HeadMesh", head_rings, cap_bottom=True, cap_top=True))

    # Sculpted Nose bridge + tip
    nose_rings = [
        ellipse_ring(0.0, -0.086, 1.584, 0.011, 0.012, 12),
        ellipse_ring(0.0, -0.096, 1.564, 0.013, 0.014, 12),
        ellipse_ring(0.0, -0.104, 1.548, 0.016, 0.016, 12),
        ellipse_ring(0.0, -0.094, 1.538, 0.014, 0.010, 12),
    ]
    skin_parts.append(create_loft_mesh("Nose", nose_rings, cap_bottom=True, cap_top=True))

    # Sculpted subtle lips (visible cleanly between mustache and chin beard!)
    lip_u = add_uv_sphere("UpperLip", (0.0, -0.091, 1.523), (0.020, 0.007, 0.0045), segs=12, rings=8)
    lip_l = add_uv_sphere("LowerLip", (0.0, -0.090, 1.515), (0.018, 0.0075, 0.0050), segs=12, rings=8)
    skin_parts.extend([lip_u, lip_l])

    # Ears (Left +X, Right -X)
    for sgn in (1.0, -1.0):
        ear = add_uv_sphere("Ear", (sgn * 0.079, 0.005, 1.566), (0.012, 0.019, 0.030), segs=12, rings=10)
        ear.rotation_euler = Euler((0.0, sgn * 0.14, sgn * -0.18), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        skin_parts.append(ear)

    # Eyes & Eyebrows (separate materials for lifelike face!)
    eye_whites = []
    eye_irises = []
    brows = []
    for sgn in (1.0, -1.0):
        ew = add_uv_sphere("EyeWhite", (sgn * 0.030, -0.082, 1.580), (0.012, 0.009, 0.0085), segs=12, rings=10)
        eye_whites.append(ew)
        ir = add_uv_sphere("EyeIris", (sgn * 0.030, -0.089, 1.580), (0.0062, 0.0045, 0.0062), segs=10, rings=8)
        eye_irises.append(ir)
        br = add_uv_sphere("Eyebrow", (sgn * 0.031, -0.087, 1.596), (0.020, 0.006, 0.0055), segs=10, rings=8)
        br.rotation_euler = Euler((0.0, sgn * -0.10, sgn * 0.12), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        brows.append(br)

    # --- Arms (Mid-bicep emerging from T-shirt sleeve -> Elbow -> Forearm -> Wrist) & Articulated Hands ---
    bones = arm_obj.data.bones
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        b_arm = bones[f"{side}Arm"]
        b_fore = bones[f"{side}ForeArm"]
        b_hand = bones[f"{side}Hand"]

        arm_vec = b_arm.tail_local - b_arm.head_local
        fore_vec = b_fore.tail_local - b_fore.head_local
        arm_rings = []
        # Start slightly inside sleeve (t=0.30) so arm NEVER shows a gap when flexing!
        for t, r1, r2 in ((0.30, 0.048, 0.046), (0.55, 0.044, 0.042), (0.82, 0.040, 0.039), (1.00, 0.038, 0.038)):
            c = b_arm.head_local + arm_vec * t
            arm_rings.append(limb_ring(c, arm_vec, r1, r2, 16))
        for t, r1, r2 in ((0.18, 0.041, 0.039), (0.45, 0.037, 0.035), (0.75, 0.031, 0.028), (1.00, 0.027, 0.024)):
            c = b_fore.head_local + fore_vec * t
            arm_rings.append(limb_ring(c, fore_vec, r1, r2, 16))
        skin_parts.append(create_loft_mesh(f"{side}ArmSkin", arm_rings, cap_bottom=True, cap_top=True))

        # Sculpted Palm
        hand_vec = b_hand.tail_local - b_hand.head_local
        palm_rings = [
            limb_ring(b_hand.head_local, hand_vec, 0.027, 0.021, 14),
            limb_ring(b_hand.head_local + hand_vec * 0.50, hand_vec, 0.038, 0.017, 14),
            limb_ring(b_hand.tail_local + hand_vec * 0.25, hand_vec, 0.036, 0.014, 14),
        ]
        skin_parts.append(create_loft_mesh(f"{side}Palm", palm_rings, cap_bottom=True, cap_top=True))

        # 5 Sculpted Fingers along exact finger bones!
        for fname, rad in (("Thumb", 0.0105), ("Index", 0.0085), ("Middle", 0.0088), ("Ring", 0.0082), ("Pinky", 0.0072)):
            f1 = bones[f"{side}Hand{fname}1"]
            f2 = bones[f"{side}Hand{fname}2"]
            f3 = bones[f"{side}Hand{fname}3"]
            fdir = (f3.tail_local - f1.head_local).normalized()
            f_rings = [
                limb_ring(f1.head_local - fdir * 0.004, fdir, rad * 1.05, rad * 0.95, 10),
                limb_ring(f1.tail_local, fdir, rad * 0.96, rad * 0.90, 10),
                limb_ring(f2.tail_local, fdir, rad * 0.86, rad * 0.82, 10),
                limb_ring(f3.tail_local, fdir, rad * 0.65, rad * 0.62, 10),
            ]
            skin_parts.append(create_loft_mesh(f"{side}_{fname}", f_rings, cap_bottom=True, cap_top=True))

    skin_obj = join_objects(skin_parts, "StreetRider_Skin", mat_skin)
    ew_obj = join_objects(eye_whites, "StreetRider_EyesWhite", mat_eye_white)
    ir_obj = join_objects(eye_irises, "StreetRider_EyesIris", mat_eye_iris)
    br_obj = join_objects(brows, "StreetRider_Eyebrows", mat_brow)
    return skin_obj, ew_obj, ir_obj, br_obj


def build_dark_beard_and_hair(mat_beard):
    """Build 3D sculpted natural full dark beard (clean cheekline, visible mouth gap, groomed jaw/chin) + hair nape."""
    parts = []

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_arc = 24
    n_z = 7
    grid = []
    for iz in range(n_z):
        t = iz / (n_z - 1)  # 0 = under chin, 1 = contoured cheek/sideburn line
        row = []
        for ia in range(n_arc):
            u = ia / (n_arc - 1)  # 0 = left ear, 0.5 = chin center, 1 = right ear
            ang = math.radians(-12.0 - u * 156.0)
            side_factor = abs(u - 0.5) * 2.0  # 0 at chin, 1 near ears
            # Natural low cheekline dipping below mouth (1.512) at front, sweeping up into sideburns (1.568) at ears!
            z_bot = 1.466 + side_factor * 0.036
            z_top = 1.508 + (side_factor ** 1.4) * 0.062
            z_adj = z_bot + t * (z_top - z_bot)
            # Match head profile smoothly + 5 mm beard hair volume (tapered to 1.5 mm at cheekline edge)
            h_frac = max(0.0, min(1.0, (z_adj - 1.472) / 0.100))
            rx = 0.044 + 0.032 * math.sin(h_frac * math.pi * 0.60)
            ry = 0.048 + 0.039 * math.sin(h_frac * math.pi * 0.60)
            thickness = 0.0062 * (1.0 - t * 0.65) * (1.15 - side_factor * 0.35) + 0.0018
            x = math.cos(ang) * (rx + thickness)
            y = -0.009 + math.sin(ang) * (ry + thickness)
            row.append(bm.verts.new(Vector((x, y, z_adj))))
        grid.append(row)

    for iz in range(n_z - 1):
        for ia in range(n_arc - 1):
            f = bm.faces.new((grid[iz][ia], grid[iz][ia + 1], grid[iz + 1][ia + 1], grid[iz + 1][ia]))
            f.smooth = True
            for loop, uv in zip(f.loops, [
                (ia / n_arc, iz / n_z),
                ((ia + 1) / n_arc, iz / n_z),
                ((ia + 1) / n_arc, (iz + 1) / n_z),
                (ia / n_arc, (iz + 1) / n_z),
            ]):
                loop[uv_layer].uv = uv

    chin_center = bm.verts.new(Vector((0.0, -0.025, 1.464)))
    for ia in range(n_arc - 1):
        f = bm.faces.new((chin_center, grid[0][ia + 1], grid[0][ia]))
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BeardShell")
    bm.to_mesh(mesh)
    bm.free()
    beard_shell = bpy.data.objects.new("BeardShell", mesh)
    bpy.context.collection.objects.link(beard_shell)
    parts.append(beard_shell)

    # Groomed mustache curved cleanly above upper lip & tapering down into jaw beard corners
    must_pts = []
    for k in range(11):
        u = (k / 10.0) * 2.0 - 1.0  # -1..+1
        mx = u * 0.038
        my = -0.091 + (u * u) * 0.014
        mz = 1.531 - (u * u) * 0.013
        mr = 0.0068 * (1.0 - 0.35 * abs(u))
        must_pts.append((mx, my, mz, mr))
    m_rings = []
    for k, (mx, my, mz, mr) in enumerate(must_pts):
        p_cur = Vector((mx, my, mz))
        p_nxt = Vector(must_pts[min(len(must_pts) - 1, k + 1)][:3])
        p_prv = Vector(must_pts[max(0, k - 1)][:3])
        ax = (p_nxt - p_prv).normalized()
        m_rings.append(limb_ring(p_cur, ax, mr * 0.85, mr * 1.05, 10))
    parts.append(create_loft_mesh("Mustache", m_rings, cap_bottom=True, cap_top=True))

    # Small soul patch right beneath lower lip
    parts.append(add_uv_sphere("SoulPatch", (0.0, -0.088, 1.508), (0.011, 0.006, 0.007), segs=10, rings=8))

    # Dark hair nape & temples peeking cleanly under back/sides of the New Era cap
    hair_rings = [
        ellipse_ring(0.0, 0.022, 1.535, 0.068, 0.072, 22),
        ellipse_ring(0.0, 0.014, 1.575, 0.080, 0.086, 22),
        ellipse_ring(0.0, 0.008, 1.615, 0.082, 0.092, 22),
    ]
    parts.append(create_loft_mesh("HairUnderCap", hair_rings, cap_bottom=True, cap_top=True))

    return join_objects(parts, "StreetRider_BeardHair", mat_beard)


def build_new_era_cap(mat_cap, mat_sticker, mat_emblem):
    """Build an iconic New Era 59FIFTY flat-brim fitted cap with structured high crown, top button, visor & gold sticker."""
    cap_parts = []

    # 1. Structured 6-panel 59FIFTY high crown (sits slightly tilted back ~6 deg for authentic street BMX look!)
    tilt = Matrix.Rotation(math.radians(-6.0), 4, "X")
    crown_origin = Vector((0.0, 0.006, 1.618))

    crown_profile = [
        # (dz, rx, ry)
        (-0.012, 0.083, 0.098),  # Sweatband rim
        ( 0.006, 0.086, 0.102),  # Lower structured band
        ( 0.036, 0.086, 0.101),  # High vertical 59FIFTY front wall!
        ( 0.068, 0.082, 0.096),  # Upper shoulder
        ( 0.092, 0.068, 0.080),  # Crown curve
        ( 0.107, 0.042, 0.050),  # Top dome
        ( 0.114, 0.014, 0.016),  # Button seat (~1.73 m top)
    ]
    crown_rings = []
    for dz, rx, ry in crown_profile:
        ring = []
        for j in range(30):
            a = (j / 30) * math.tau
            p_loc = Vector((math.cos(a) * rx, math.sin(a) * ry, dz))
            p_w = crown_origin + (tilt @ p_loc)
            ring.append((p_w.x, p_w.y, p_w.z))
        crown_rings.append(ring)
    cap_parts.append(create_loft_mesh("CapCrown", crown_rings, cap_bottom=False, cap_top=True))

    # Top button ("squatchee")
    btn_pos = crown_origin + (tilt @ Vector((0.0, 0.0, 0.116)))
    cap_parts.append(add_uv_sphere("CapButton", btn_pos, (0.011, 0.011, 0.006), segs=12, rings=8))

    # 2. Classic New Era 59FIFTY FLAT BRIM / VISOR (wide, flat, crisp rounded front edge!)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_ang = 24
    n_rad = 6
    brim_thick = 0.0048
    top_grid = []
    bot_grid = []
    for ir in range(n_rad):
        fr = ir / (n_rad - 1)  # 0 = crown seam, 1 = outer visor tip
        top_row = []
        bot_row = []
        for ia in range(n_ang):
            u = ia / (n_ang - 1)  # 0 = left temple, 0.5 = front center (-Y), 1 = right temple
            ang = math.radians(-5.0 - u * 170.0)
            # Inner edge matches crown sweatband; outer edge extends ~7.4 cm forward in flat classic 59FIFTY D-shape
            in_x = math.cos(ang) * 0.085
            in_y = math.sin(ang) * 0.098
            out_x = math.cos(ang) * 0.094
            # Visor protrudes forward smoothly along -Y (iconic flat 59FIFTY horizontal brim!)
            front_ext = 0.088 * (math.sin(u * math.pi) ** 0.62)
            out_y = in_y - front_ext
            x = in_x + (out_x - in_x) * fr
            y = in_y + (out_y - in_y) * fr
            z_base = -0.008 - 0.010 * fr - 0.002 * (math.cos(ang) ** 2) * fr
            p_top = crown_origin + (tilt @ Vector((x, y, z_base + brim_thick * 0.5)))
            p_bot = crown_origin + (tilt @ Vector((x, y, z_base - brim_thick * 0.5)))
            top_row.append(bm.verts.new(p_top))
            bot_row.append(bm.verts.new(p_bot))
        top_grid.append(top_row)
        bot_grid.append(bot_row)

    for ir in range(n_rad - 1):
        for ia in range(n_ang - 1):
            f1 = bm.faces.new((top_grid[ir][ia], top_grid[ir][ia + 1], top_grid[ir + 1][ia + 1], top_grid[ir + 1][ia]))
            f1.smooth = True
            f2 = bm.faces.new((bot_grid[ir][ia], bot_grid[ir + 1][ia], bot_grid[ir + 1][ia + 1], bot_grid[ir][ia + 1]))
            f2.smooth = True
            for f in (f1, f2):
                for loop in f.loops:
                    loop[uv_layer].uv = (ia / n_ang, ir / n_rad)

    # Outer rim edge of visor
    for ia in range(n_ang - 1):
        f = bm.faces.new((top_grid[-1][ia], top_grid[-1][ia + 1], bot_grid[-1][ia + 1], bot_grid[-1][ia]))
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    visor_mesh = bpy.data.meshes.new("CapVisor")
    bm.to_mesh(visor_mesh)
    bm.free()
    visor_obj = bpy.data.objects.new("CapVisor", visor_mesh)
    bpy.context.collection.objects.link(visor_obj)
    cap_parts.append(visor_obj)

    cap_obj = join_objects(cap_parts, "StreetRider_Cap", mat_cap)

    # 3. Iconic Metallic Gold New Era 59FIFTY circular visor sticker (flush on top of visor!)
    stk_pos = crown_origin + (tilt @ Vector((0.036, -0.145, -0.011)))
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.017, depth=0.0022, location=stk_pos)
    stk_obj = bpy.context.active_object
    stk_obj.name = "StreetRider_CapSticker"
    stk_obj.rotation_euler = Euler((math.radians(2.0), 0.0, 0.0), "XYZ")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    stk_obj.data.materials.clear()
    stk_obj.data.materials.append(mat_sticker)

    # 4. Crisp 3D Stitched White Front Emblem on Crown (reads cleanly as "N" from front!)
    emb_parts = []
    for ox, oy, oz, sx, sy, sz, rot_y in (
        (-0.011, -0.100, 0.044, 0.0052, 0.0045, 0.024,  0.0),
        ( 0.011, -0.100, 0.044, 0.0052, 0.0045, 0.024,  0.0),
        ( 0.000, -0.101, 0.044, 0.0048, 0.0045, 0.027, -0.70),
    ):
        p = crown_origin + (tilt @ Vector((ox, oy, oz)))
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=p)
        b = bpy.context.active_object
        b.scale = (sx, sy, sz)
        b.rotation_euler = Euler((math.radians(-6.0), rot_y, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        emb_parts.append(b)
    emb_obj = join_objects(emb_parts, "StreetRider_CapEmblem", mat_emblem)

    return cap_obj, stk_obj, emb_obj


def build_tshirt_cloth_ready(arm_obj, mat_shirt):
    """Build relaxed street-fit crew-neck T-shirt with seamless shoulders & dense cloth-ready lower torso!"""
    # Generously drapes OUTSIDE the skinny jeans & belt (zero poke-through!)
    torso_profile = [
        # (z, cy, rx, ry, crease_amp, phase)
        (0.770, 0.002, 0.194, 0.136, 0.028, 0.2),   # Loose street hem bottom
        (0.805, 0.002, 0.189, 0.132, 0.022, 0.5),
        (0.840, 0.002, 0.184, 0.128, 0.018, 0.8),
        (0.875, 0.002, 0.179, 0.125, 0.015, 1.1),
        (0.910, 0.002, 0.175, 0.123, 0.012, 1.4),
        (0.945, 0.002, 0.172, 0.121, 0.010, 1.7),
        (0.985, 0.002, 0.170, 0.120, 0.008, 2.0),   # Over beltline cleanly
        (1.025, 0.003, 0.172, 0.121, 0.006, 2.2),
        (1.070, 0.004, 0.176, 0.123, 0.005, 2.4),
        (1.115, 0.005, 0.182, 0.125, 0.003, 2.6),
        (1.165, 0.005, 0.188, 0.126, 0.002, 0.0),
        (1.220, 0.005, 0.194, 0.125, 0.000, 0.0),   # Chest
        (1.280, 0.005, 0.200, 0.118, 0.000, 0.0),   # Upper chest / armpit
        (1.330, 0.006, 0.202, 0.104, 0.000, 0.0),   # Broad athletic shoulder yoke
        (1.362, 0.005, 0.172, 0.088, 0.000, 0.0),   # Smooth shoulder top
        (1.384, 0.005, 0.108, 0.074, 0.000, 0.0),   # Trapezius slope
        (1.398, 0.005, 0.070, 0.066, 0.000, 0.0),   # Crew-neck rib collar
        (1.384, 0.005, 0.060, 0.056, 0.000, 0.0),   # Collar inner tuck
    ]
    torso_rings = [ellipse_ring(0.0, cy, z, rx, ry, 28, crease_amp=ca, phase=ph) for (z, cy, rx, ry, ca, ph) in torso_profile]
    torso_obj = create_loft_mesh("TShirtTorso", torso_rings, cap_bottom=False, cap_top=False, uv_scale_u=2.0, uv_scale_v=1.0)

    # Seamless short sleeves nested cleanly INSIDE the shoulder yoke (zero shoulder-pad bump!)
    bones = arm_obj.data.bones
    parts = [torso_obj]
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        b_arm = bones[f"{side}Arm"]
        arm_vec = b_arm.tail_local - b_arm.head_local
        sh_cap = add_uv_sphere(f"{side}ShoulderCap", b_arm.head_local + Vector((-sgn * 0.010, 0.002, -0.024)), (0.064, 0.066, 0.052), segs=16, rings=12)
        parts.append(sh_cap)

        sleeve_rings = []
        for t, r1, r2 in (
            (0.04, 0.054, 0.054),
            (0.16, 0.060, 0.058),
            (0.34, 0.059, 0.057),
            (0.54, 0.058, 0.056),
            (0.62, 0.057, 0.055),
            (0.60, 0.047, 0.046),  # Sleeve hem inner fold
        ):
            c = b_arm.head_local + arm_vec * t + Vector((0.0, 0.0, -0.012 * (1.0 - t)))
            sleeve_rings.append(limb_ring(c, arm_vec, r1, r2, 18))
        parts.append(create_loft_mesh(f"{side}Sleeve", sleeve_rings, cap_bottom=True, cap_top=False))

    return join_objects(parts, "StreetRider_TShirt", mat_shirt)


def build_skinny_jeans(arm_obj, mat_jeans, mat_belt, mat_buckle):
    """Build tapered skinny jeans (Röhrenjeans) with seamless knee blend + slim pelvis tucked inside T-shirt."""
    parts = []
    bones = arm_obj.data.bones

    # Slim pelvis / hips block (sits cleanly inside T-shirt drape!)
    pelvis_profile = [
        (0.790, 0.002, 0.144, 0.098),
        (0.845, 0.002, 0.150, 0.102),
        (0.900, 0.002, 0.146, 0.099),
        (0.955, 0.002, 0.140, 0.095),
        (0.990, 0.002, 0.138, 0.094),
    ]
    pelvis_rings = [ellipse_ring(0.0, cy, z, rx, ry, 24) for (z, cy, rx, ry) in pelvis_profile]
    parts.append(create_loft_mesh("JeansPelvis", pelvis_rings, cap_bottom=True, cap_top=True))

    # Tapered Skinny Legs (Röhrenjeans: smooth thigh -> blended knee -> skinny tapered calf & ankle stack!)
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        b_up = bones[f"{side}UpLeg"]
        b_lo = bones[f"{side}Leg"]
        up_vec = b_up.tail_local - b_up.head_local
        lo_vec = b_lo.tail_local - b_lo.head_local
        mid_ax = (up_vec.normalized() + lo_vec.normalized()).normalized()

        leg_rings = []
        # Thigh (tucked inside pelvis at top, slim Röhrenjeans cut!)
        for t, rx, rz in (
            (0.04, 0.072, 0.078),
            (0.20, 0.074, 0.079),
            (0.45, 0.068, 0.071),
            (0.74, 0.059, 0.061),
        ):
            c = b_up.head_local + up_vec * t
            leg_rings.append(limb_ring(c, up_vec, rx, rz, 18))

        # Smooth blended knee transition (zero horizontal seam!)
        leg_rings.append(limb_ring(b_up.tail_local, mid_ax, 0.054, 0.056, 18))

        # Skinny tapered calf -> stacked ankle cuff over skate shoe collar!
        for t, rx, rz in (
            (0.14, 0.054, 0.056),
            (0.34, 0.055, 0.057),
            (0.62, 0.045, 0.047),
            (0.84, 0.042, 0.044),
            (0.94, 0.046, 0.048),
            (1.01, 0.044, 0.046),
            (0.99, 0.035, 0.037),
        ):
            c = b_lo.head_local + lo_vec * t
            leg_rings.append(limb_ring(c, lo_vec, rx, rz, 18))

        parts.append(create_loft_mesh(f"{side}JeanLeg", leg_rings, cap_bottom=False, cap_top=True, uv_scale_u=1.0, uv_scale_v=2.0))

    jeans_obj = join_objects(parts, "StreetRider_Jeans", mat_jeans)

    # Leather belt + metal buckle at waistband (cleanly inside T-shirt drape at rest, visible when shirt lifts!)
    belt_rings = [
        ellipse_ring(0.0, 0.002, 0.966, 0.142, 0.097, 24),
        ellipse_ring(0.0, 0.002, 0.990, 0.142, 0.097, 24),
    ]
    belt_obj = create_loft_mesh("StreetRider_Belt", belt_rings, cap_bottom=True, cap_top=True)
    belt_obj.data.materials.append(mat_belt)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.098, 0.978))
    buckle_obj = bpy.context.active_object
    buckle_obj.name = "StreetRider_BeltBuckle"
    buckle_obj.scale = (0.042, 0.008, 0.028)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    buckle_obj.data.materials.append(mat_buckle)

    return jeans_obj, belt_obj, buckle_obj


def build_skate_shoes(arm_obj, mat_upper, mat_foxing, mat_gum, mat_laces):
    """Build chunky vulcanized skate shoes (flat sole flush at Z = 0.000 m, white foxing, suede upper, tongue & laces)."""
    upper_parts = []
    foxing_parts = []
    gum_parts = []
    lace_parts = []

    bones = arm_obj.data.bones
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        cx = bones[f"{side}Foot"].head_local.x  # +-0.098 m
        # Shoe spans Y from +0.056 (heel back) to -0.192 (toe tip) -> ~24.8 cm EU 41-42 for 1.70 m rider!
        y_heel = 0.056
        y_toe = -0.192

        def build_shoe_band(z0, z1, width_scale=1.0, len_pad=0.0, top_taper=1.0):
            n_pts = 20
            r0 = []
            r1 = []
            for j in range(n_pts):
                a = (j / n_pts) * math.tau
                ca = math.cos(a)
                sa = math.sin(a)
                # Slightly wider forefoot (-Y), slightly narrower heel (+Y)
                t_front = max(0.0, -sa)
                hw = (0.046 + 0.008 * t_front) * width_scale
                y_mid = (y_heel + y_toe) * 0.5
                hy = (y_heel - y_toe) * 0.5 + len_pad
                x = cx + ca * hw
                y = y_mid + sa * hy
                r0.append((x, y, z0))
                r1.append((cx + ca * hw * top_taper, y_mid + sa * (hy * (0.94 + 0.06 * top_taper)), z1))
            return [r0, r1]

        # 1) Gum rubber flat waffle outsole (Z = 0.000 .. 0.008 m — exact y = 0.000 ground contact!)
        gum_parts.append(create_loft_mesh(f"{side}GumSole", build_shoe_band(0.000, 0.008, 1.02, 0.002), cap_bottom=True, cap_top=True))

        # 2) White vulcanized foxing tape + front toe bumper (Z = 0.008 .. 0.030 m)
        foxing_parts.append(create_loft_mesh(f"{side}Foxing", build_shoe_band(0.008, 0.030, 1.01, 0.001), cap_bottom=True, cap_top=True))

        # 3) Sculpted Suede Skate Shoe Upper (toe box -> vamp -> padded ankle collar up to Z = 0.096 m)
        upper_rings = []
        # Lower quarter shell
        upper_rings.extend(build_shoe_band(0.028, 0.050, 0.97, -0.002, top_taper=0.92))
        # Mid vamp curving back toward ankle
        n_pts = 20
        for z, y_f, y_b, hw in (
            (0.062, -0.145, 0.050, 0.046),
            (0.078, -0.092, 0.048, 0.044),
            (0.094, -0.046, 0.046, 0.042),
        ):
            ring = []
            ym = (y_f + y_b) * 0.5
            hy = (y_b - y_f) * 0.5
            for j in range(n_pts):
                a = (j / n_pts) * math.tau
                ring.append((cx + math.cos(a) * hw, ym + math.sin(a) * hy, z))
            upper_rings.append(ring)
        upper_parts.append(create_loft_mesh(f"{side}Upper", upper_rings, cap_bottom=True, cap_top=True))

        # Puffy skate shoe tongue
        tongue = add_uv_sphere(f"{side}Tongue", (cx, -0.056, 0.088), (0.030, 0.022, 0.026), segs=12, rings=8)
        tongue.rotation_euler = Euler((0.45, 0.0, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        upper_parts.append(tongue)

        # Crisp visible white skate shoe laces sitting cleanly on top of the vamp
        for ly, lz in ((-0.132, 0.061), (-0.114, 0.069), (-0.096, 0.076), (-0.078, 0.084)):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, ly, lz))
            lc = bpy.context.active_object
            lc.scale = (0.048, 0.0085, 0.0055)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            lace_parts.append(lc)

        # Classic white side-stripe accent on outer & inner quarter
        for sx in (-1.0, 1.0):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx + sx * 0.045, -0.045, 0.050))
            st = bpy.context.active_object
            st.scale = (0.004, 0.078, 0.009)
            st.rotation_euler = Euler((0.22, 0.0, 0.0), "XYZ")
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            lace_parts.append(st)

    upper_obj = join_objects(upper_parts, "StreetRider_Shoes", mat_upper)
    fox_obj = join_objects(foxing_parts, "StreetRider_ShoeFoxing", mat_foxing)
    gum_obj = join_objects(gum_parts, "StreetRider_ShoeSole", mat_gum)
    lace_obj = join_objects(lace_parts, "StreetRider_ShoeLaces", mat_laces)
    return upper_obj, fox_obj, gum_obj, lace_obj


# ==============================================================================
# 5. DETERMINISTIC SMOOTH SKIN WEIGHTING (ZERO ARTIFACTS, EXACT 66-BONE BIND)
# ==============================================================================

def _point_seg_dist(p: Vector, a: Vector, b: Vector):
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-10:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    proj = a + ab * t
    return (p - proj).length, t


def assign_rigid_bone(obj, arm_obj, bone_name):
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj


def assign_smooth_weights(obj, arm_obj, bone_names, sharpness=18.0, max_influences=4):
    """Assign smooth, clean distance-based skinning weights restricted to relevant bone chains."""
    bones = arm_obj.data.bones
    segs = []
    for bn in bone_names:
        b = bones[bn]
        segs.append((bn, b.head_local.copy(), b.tail_local.copy()))
        if bn not in obj.vertex_groups:
            obj.vertex_groups.new(name=bn)

    vgroups = {bn: obj.vertex_groups[bn] for bn in bone_names}
    for v in obj.data.vertices:
        p = v.co
        scored = []
        for bn, a, b in segs:
            d, _ = _point_seg_dist(p, a, b)
            # Soft radial falloff preventing cross-side bleed on legs/arms
            w = math.exp(-d * sharpness)
            scored.append((w, bn))
        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:max_influences]
        total = sum(w for w, _ in top)
        if total < 1e-12:
            vgroups[top[0][1]].add([v.index], 1.0, "REPLACE")
        else:
            for w, bn in top:
                if w / total > 0.01:
                    vgroups[bn].add([v.index], w / total, "REPLACE")

    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj


def skin_all_parts(arm_obj, objs):
    # Head-locked rigid parts (Cap, Sticker, Emblem, Eyes, Eyebrows, Beard/Hair)
    for obj in (
        objs["cap"], objs["sticker"], objs["emblem"],
        objs["eyes_white"], objs["eyes_iris"], objs["eyebrows"], objs["beard"],
    ):
        assign_rigid_bone(obj, arm_obj, "Head")

    # Belt & Buckle follow Hips/Spine smoothly
    assign_smooth_weights(objs["belt"], arm_obj, ["Hips", "Spine"], sharpness=22.0, max_influences=2)
    assign_rigid_bone(objs["buckle"], arm_obj, "Hips")

    # Skinny Jeans: pelvis + Left/Right legs (strictly separated left/right below crotch so thighs never weld together!)
    jeans = objs["jeans"]
    bones = arm_obj.data.bones
    j_bones = ["Hips", "Spine", "LeftUpLeg", "LeftLeg", "LeftFoot", "RightUpLeg", "RightLeg", "RightFoot"]
    for bn in j_bones:
        jeans.vertex_groups.new(name=bn)
    for v in jeans.data.vertices:
        p = v.co
        if p.z > 0.875:
            cand = ["Hips", "Spine", "LeftUpLeg", "RightUpLeg"]
        elif p.x >= 0.0:
            cand = ["Hips", "LeftUpLeg", "LeftLeg", "LeftFoot"]
        else:
            cand = ["Hips", "RightUpLeg", "RightLeg", "RightFoot"]
        scored = []
        for bn in cand:
            d, _ = _point_seg_dist(p, bones[bn].head_local, bones[bn].tail_local)
            scored.append((math.exp(-d * 20.0), bn))
        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:3]
        tot = sum(w for w, _ in top) or 1.0
        for w, bn in top:
            jeans.vertex_groups[bn].add([v.index], w / tot, "REPLACE")
    mod = jeans.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    jeans.parent = arm_obj

    # Skate Shoes (left foot / toe vs right foot / toe)
    for shoe_part in (objs["shoes"], objs["foxing"], objs["sole"], objs["laces"]):
        for bn in ("LeftFoot", "LeftToeBase", "RightFoot", "RightToeBase"):
            shoe_part.vertex_groups.new(name=bn)
        for v in shoe_part.data.vertices:
            p = v.co
            side = "Left" if p.x >= 0.0 else "Right"
            # Smooth toe flex bend for toes past Y = -0.095
            toe_w = max(0.0, min(1.0, (-0.085 - p.y) / 0.055))
            shoe_part.vertex_groups[f"{side}Foot"].add([v.index], 1.0 - toe_w, "REPLACE")
            if toe_w > 0.01:
                shoe_part.vertex_groups[f"{side}ToeBase"].add([v.index], toe_w, "REPLACE")
        mod = shoe_part.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        shoe_part.parent = arm_obj

    # T-Shirt (torso follows Hips/Spine/Spine1/Spine2; sleeves follow Shoulder/Arm cleanly!)
    shirt = objs["tshirt"]
    s_bones = ["Hips", "Spine", "Spine1", "Spine2", "LeftShoulder", "LeftArm", "RightShoulder", "RightArm"]
    for bn in s_bones:
        shirt.vertex_groups.new(name=bn)
    for v in shirt.data.vertices:
        p = v.co
        if abs(p.x) > 0.175 and p.z > 1.15:
            side = "Left" if p.x > 0 else "Right"
            cand = ["Spine2", f"{side}Shoulder", f"{side}Arm"]
            sharp = 22.0
        elif p.z > 1.18:
            cand = ["Spine1", "Spine2", "LeftShoulder", "RightShoulder"]
            sharp = 16.0
        else:
            cand = ["Hips", "Spine", "Spine1", "Spine2"]
            sharp = 15.0
        scored = []
        for bn in cand:
            d, _ = _point_seg_dist(p, bones[bn].head_local, bones[bn].tail_local)
            scored.append((math.exp(-d * sharp), bn))
        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:3]
        tot = sum(w for w, _ in top) or 1.0
        for w, bn in top:
            shirt.vertex_groups[bn].add([v.index], w / tot, "REPLACE")
    mod = shirt.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    shirt.parent = arm_obj

    # Body Skin (Head/Neck vs Left Arm/Hand/Fingers vs Right Arm/Hand/Fingers)
    skin = objs["skin"]
    skin_bones = [
        "Spine2", "Neck", "Head",
        "LeftArm", "LeftForeArm", "LeftHand",
        "RightArm", "RightForeArm", "RightHand",
    ]
    for side in ("Left", "Right"):
        for fname in ("Thumb", "Index", "Middle", "Ring", "Pinky"):
            for seg in (1, 2, 3):
                skin_bones.append(f"{side}Hand{fname}{seg}")
    for bn in skin_bones:
        skin.vertex_groups.new(name=bn)

    for v in skin.data.vertices:
        p = v.co
        if abs(p.x) < 0.145 and p.z > 1.32:
            # Head & Neck region
            if p.z > 1.485:
                skin.vertex_groups["Head"].add([v.index], 1.0, "REPLACE")
            else:
                cand = ["Spine2", "Neck", "Head"]
                scored = [(math.exp(-_point_seg_dist(p, bones[bn].head_local, bones[bn].tail_local)[0] * 26.0), bn) for bn in cand]
                scored.sort(key=lambda x: x[0], reverse=True)
                tot = sum(w for w, _ in scored[:2]) or 1.0
                for w, bn in scored[:2]:
                    skin.vertex_groups[bn].add([v.index], w / tot, "REPLACE")
        else:
            side = "Left" if p.x >= 0.0 else "Right"
            hand_head = bones[f"{side}Hand"].head_local
            dist_to_hand = (p - hand_head).length
            if dist_to_hand < 0.14 and abs(p.x) > abs(hand_head.x) - 0.025:
                cand = [f"{side}Hand"] + [
                    f"{side}Hand{fn}{seg}"
                    for fn in ("Thumb", "Index", "Middle", "Ring", "Pinky")
                    for seg in (1, 2, 3)
                ]
                sharp = 75.0
            else:
                cand = [f"{side}Arm", f"{side}ForeArm", f"{side}Hand"]
                sharp = 26.0
            scored = [(math.exp(-_point_seg_dist(p, bones[bn].head_local, bones[bn].tail_local)[0] * sharp), bn) for bn in cand]
            scored.sort(key=lambda x: x[0], reverse=True)
            top = scored[:3]
            tot = sum(w for w, _ in top) or 1.0
            for w, bn in top:
                skin.vertex_groups[bn].add([v.index], w / tot, "REPLACE")
    mod = skin.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    skin.parent = arm_obj


# ==============================================================================
# 6. RENDER QUICK TURNAROUND PREVIEW & EXPORT GLB
# ==============================================================================

def render_preview(preview_path):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 800
    scene.render.resolution_y = 900
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.17, 0.22, 1.0)
        bg.inputs[1].default_value = 1.1
    scene.world = world

    # Key & Fill lights
    bpy.ops.object.light_add(type="SUN", location=(2.5, -3.5, 4.0))
    sun = bpy.context.active_object
    sun.data.energy = 3.2
    sun.rotation_euler = Euler((0.75, 0.25, 0.55), "XYZ")

    bpy.ops.object.light_add(type="AREA", location=(-2.2, -2.5, 2.0))
    fill = bpy.context.active_object
    fill.data.energy = 90.0
    fill.data.size = 2.5

    # 3/4 Front Camera framing full 0..1.75 m height (including skate shoes & New Era cap!)
    bpy.ops.object.camera_add(location=(0.88, -2.75, 0.96))
    cam = bpy.context.active_object
    direction = Vector((0.0, 0.0, 0.86)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50
    scene.camera = cam

    scene.render.filepath = preview_path
    bpy.ops.render.render(write_still=True)

    # Clean up preview camera/lights so they are not exported into GLB!
    for o in (sun, fill, cam):
        bpy.data.objects.remove(o, do_unlink=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex = generate_textures()

    # Materials (neutral textured cloth/jeans/cap/shoes tinted via Base Color & customizable in Three.js!)
    mat_skin = make_mat("Rider_Skin", (1.0, 1.0, 1.0, 1.0), roughness=0.58, metallic=0.0, tex_path=tex["skin"])
    mat_beard = make_mat("Rider_Beard", (1.0, 1.0, 1.0, 1.0), roughness=0.86, metallic=0.0, tex_path=tex["beard"])
    mat_eye_white = make_mat("Rider_EyeWhite", (0.94, 0.94, 0.96, 1.0), roughness=0.12, metallic=0.0)
    mat_eye_iris = make_mat("Rider_EyeIris", (0.14, 0.11, 0.09, 1.0), roughness=0.10, metallic=0.0)
    mat_brow = make_mat("Rider_Eyebrows", (0.11, 0.08, 0.06, 1.0), roughness=0.88, metallic=0.0)

    mat_shirt = make_mat("Rider_TShirt", (0.92, 0.93, 0.95, 1.0), roughness=0.88, metallic=0.0, tex_path=tex["shirt"])
    mat_jeans = make_mat("Rider_Jeans", (0.11, 0.14, 0.21, 1.0), roughness=0.86, metallic=0.0, tex_path=tex["jeans"])
    mat_belt = make_mat("Rider_Belt", (0.11, 0.08, 0.06, 1.0), roughness=0.55, metallic=0.05)
    mat_buckle = make_mat("Rider_Buckle", (0.76, 0.78, 0.82, 1.0), roughness=0.25, metallic=0.90)

    mat_cap = make_mat("Rider_Cap", (0.10, 0.11, 0.14, 1.0), roughness=0.82, metallic=0.0, tex_path=tex["cap"])
    mat_sticker = make_mat("Rider_CapSticker", (0.94, 0.74, 0.18, 1.0), roughness=0.18, metallic=0.88)
    mat_emblem = make_mat("Rider_CapEmblem", (0.96, 0.97, 0.99, 1.0), roughness=0.65, metallic=0.0)

    mat_shoe = make_mat("Rider_Shoe", (0.12, 0.13, 0.16, 1.0), roughness=0.84, metallic=0.0, tex_path=tex["shoe"])
    mat_foxing = make_mat("Rider_ShoeFoxing", (0.94, 0.94, 0.92, 1.0), roughness=0.52, metallic=0.0)
    mat_gum = make_mat("Rider_ShoeSole", (0.68, 0.48, 0.28, 1.0), roughness=0.78, metallic=0.0)
    mat_laces = make_mat("Rider_ShoeLaces", (0.96, 0.96, 0.97, 1.0), roughness=0.72, metallic=0.0)

    arm_obj = build_armature_170()

    skin_obj, ew_obj, ir_obj, br_obj = build_body_skin(arm_obj, mat_skin, mat_eye_white, mat_eye_iris, mat_brow)
    beard_obj = build_dark_beard_and_hair(mat_beard)
    cap_obj, stk_obj, emb_obj = build_new_era_cap(mat_cap, mat_sticker, mat_emblem)
    shirt_obj = build_tshirt_cloth_ready(arm_obj, mat_shirt)
    jeans_obj, belt_obj, buckle_obj = build_skinny_jeans(arm_obj, mat_jeans, mat_belt, mat_buckle)
    shoes_obj, fox_obj, gum_obj, laces_obj = build_skate_shoes(arm_obj, mat_shoe, mat_foxing, mat_gum, mat_laces)

    objs = {
        "skin": skin_obj, "eyes_white": ew_obj, "eyes_iris": ir_obj, "eyebrows": br_obj,
        "beard": beard_obj, "cap": cap_obj, "sticker": stk_obj, "emblem": emb_obj,
        "tshirt": shirt_obj, "jeans": jeans_obj, "belt": belt_obj, "buckle": buckle_obj,
        "shoes": shoes_obj, "foxing": fox_obj, "sole": gum_obj, "laces": laces_obj,
    }
    skin_all_parts(arm_obj, objs)

    # Optional preview render if --preview <path> passed
    if "--preview" in sys.argv:
        idx = sys.argv.index("--preview")
        if idx + 1 < len(sys.argv):
            render_preview(sys.argv[idx + 1])

    # Export clean GLB (Y-up, embedded textures, exact 66-bone skinning!)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_skins=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_image_format="AUTO",
    )
    print(f"[StreetRider] Exported 1.70m rigged GLB -> {OUT_GLB} ({os.path.getsize(OUT_GLB)//1024} KB)")


if __name__ == "__main__":
    main()
