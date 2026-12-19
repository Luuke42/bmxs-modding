"""Generate Character 'Luuke' for BOTH:
  1. Browsergame GLB: play/assets/luuke_rider.glb (52-bone Mixamo rig, White & Black TSG toggles)
  2. Official BMX Streets Teil-Mod FBXs (8 items matching MashBox SDK ContentValidationRules.json):
     - Human_Body_Luuke_Athletic_Unique.fbx   (skinned to Character_Reference T-pose)
     - Human_Bust_Luuke_Face_Unique.fbx       (skinned to Character_Reference T-pose)
     - Human_Shirt_Luuke_VNeck_White.fbx      (skinned to Character_Reference T-pose)
     - Human_Pants_Luuke_Jeans_Grey.fbx       (skinned to Character_Reference T-pose)
     - Human_Shoes_Luuke_LowTop_Black.fbx     (skinned to Character_Reference T-pose)
     - Human_Hat_TSG_Evolution_White.fbx      (rigid head-local, no skeleton, crimson red straps!)
     - Human_Hat_TSG_Evolution_Black.fbx      (rigid head-local, no skeleton, stealth black straps!)
     - Human_Eyewear_Luuke_Glasses_Black.fbx  (rigid head-local, no skeleton, thin dark frame!)
  3. 256x256 transparent RGBA shop icons + multi-angle visual review contact sheet.

Run:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python tools/generate_luuke_character.py
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion, Euler
from mathutils.kdtree import KDTree
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_GLB = os.path.join(ROOT_DIR, "play", "assets", "street_rider.glb")
SDK_SKELETON_FBX = r"C:\Users\roese\Documents\Modding\MashBoxMapsProject\Library\PackageCache\com.mg.mashbox.sdk@b563ae72dc\Runtime\Characters\Human\Skeleton.fbx"
OUT_GLB = os.path.join(ROOT_DIR, "play", "assets", "luuke_rider.glb")
MOD_DIR = os.path.join(ROOT_DIR, "mods", "luuke-character")
TEX_DIR = os.path.join(MOD_DIR, "textures")
FBX_DIR = os.path.join(MOD_DIR, "fbx")
ICON_DIR = os.path.join(MOD_DIR, "icons")
EXTRACTED_DIR = os.path.join(MOD_DIR, "extracted")
PREVIEW_SHEET = os.path.join(MOD_DIR, "preview_luuke_sheet.png")

for d in (TEX_DIR, FBX_DIR, ICON_DIR, EXTRACTED_DIR):
    os.makedirs(d, exist_ok=True)


# ==============================================================================
# 1. CUSTOM LUUKE PBR TEXTURES (SKIN, TSG WHITE/BLACK, V-NECK, GREY JEANS, SHOES)
# ==============================================================================

def _draw_tsg_logo_and_emblem(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: float, stroke_col, fill_col, bg_col):
    """Draw the iconic outlined 'TSG' slanted wordmark + circular devil-head badge."""
    # Small circular TSG devil emblem on the left of the wordmark
    r = int(28 * scale)
    ex, ey = cx - int(112 * scale), cy + int(2 * scale)
    draw.ellipse([ex - r, ey - r, ex + r, ey + r], fill=stroke_col)
    ri = int(22 * scale)
    draw.ellipse([ex - ri, ey - ri, ex + ri, ey + ri], fill=bg_col)
    # Horns & smiling devil silhouette inside badge
    horn_l = [(ex - int(16 * scale), ey - int(2 * scale)), (ex - int(20 * scale), ey - int(20 * scale)), (ex - int(5 * scale), ey - int(11 * scale))]
    horn_r = [(ex + int(16 * scale), ey - int(2 * scale)), (ex + int(20 * scale), ey - int(20 * scale)), (ex + int(5 * scale), ey - int(11 * scale))]
    draw.polygon(horn_l, fill=stroke_col)
    draw.polygon(horn_r, fill=stroke_col)
    draw.ellipse([ex - int(13 * scale), ey - int(10 * scale), ex + int(13 * scale), ey + int(14 * scale)], fill=stroke_col)
    draw.polygon([(ex - int(6 * scale), ey - int(2 * scale)), (ex - int(2 * scale), ey - int(1 * scale)), (ex - int(5 * scale), ey + int(3 * scale))], fill=bg_col)
    draw.polygon([(ex + int(6 * scale), ey - int(2 * scale)), (ex + int(2 * scale), ey - int(1 * scale)), (ex + int(5 * scale), ey + int(3 * scale))], fill=bg_col)
    draw.arc([ex - int(7 * scale), ey + int(1 * scale), ex + int(7 * scale), ey + int(10 * scale)], 15, 165, fill=bg_col, width=max(2, int(2.5 * scale)))

    # Bold outlined slanted 'TSG' letters (hand-drawn vector polygons for razor crispness)
    w_t = max(2, int(4.5 * scale))
    # T
    tx = cx - int(72 * scale)
    ty = cy - int(24 * scale)
    t_poly = [
        (tx + 0, ty + 0), (tx + int(56 * scale), ty + 0), (tx + int(51 * scale), ty + int(14 * scale)),
        (tx + int(33 * scale), ty + int(14 * scale)), (tx + int(23 * scale), ty + int(48 * scale)),
        (tx + int(7 * scale), ty + int(48 * scale)), (tx + int(17 * scale), ty + int(14 * scale)),
        (tx - int(5 * scale), ty + int(14 * scale)),
    ]
    draw.polygon(t_poly, fill=fill_col, outline=stroke_col, width=w_t)

    # S (chunky blocky slanted S)
    sx = cx - int(16 * scale)
    sy = cy - int(24 * scale)
    s_outer = [
        (sx + int(14 * scale), sy + 0), (sx + int(60 * scale), sy + 0), (sx + int(56 * scale), sy + int(13 * scale)),
        (sx + int(22 * scale), sy + int(13 * scale)), (sx + int(20 * scale), sy + int(19 * scale)),
        (sx + int(54 * scale), sy + int(19 * scale)), (sx + int(47 * scale), sy + int(48 * scale)),
        (sx + int(0 * scale), sy + int(48 * scale)), (sx + int(4 * scale), sy + int(35 * scale)),
        (sx + int(36 * scale), sy + int(35 * scale)), (sx + int(38 * scale), sy + int(29 * scale)),
        (sx + int(5 * scale), sy + int(29 * scale)),
    ]
    draw.polygon(s_outer, fill=fill_col, outline=stroke_col, width=w_t)

    # G (chunky slanted G)
    gx = cx + int(44 * scale)
    gy = cy - int(24 * scale)
    g_poly = [
        (gx + int(14 * scale), gy + 0), (gx + int(64 * scale), gy + 0), (gx + int(59 * scale), gy + int(13 * scale)),
        (gx + int(24 * scale), gy + int(13 * scale)), (gx + int(17 * scale), gy + int(35 * scale)),
        (gx + int(43 * scale), gy + int(35 * scale)), (gx + int(45 * scale), gy + int(27 * scale)),
        (gx + int(30 * scale), gy + int(27 * scale)), (gx + int(33 * scale), gy + int(18 * scale)),
        (gx + int(61 * scale), gy + int(18 * scale)), (gx + int(53 * scale), gy + int(48 * scale)),
        (gx + int(2 * scale), gy + int(48 * scale)),
    ]
    draw.polygon(g_poly, fill=fill_col, outline=stroke_col, width=w_t)


def generate_luuke_textures():
    """Generate all Luuke PBR textures in mods/luuke-character/textures/."""
    paths = {}

    # 1. Fair sun-kissed skin + clean cheeks + light dirty-blonde mustache, goatee & jawline stubble
    src_skin = os.path.join(EXTRACTED_DIR, "StreetRider_skin.png")
    skin_arr = np.array(Image.open(src_skin).convert("RGB"), dtype=np.float32)
    h, w, _ = skin_arr.shape
    # Sample clean cheek tone from left side of UV map (guaranteed pure skin!)
    clean_patch = skin_arr[200:450, 120:380]
    clean_mean = clean_patch.mean(axis=(0, 1))
    # Brighten slightly toward Luuke's fair natural Central-European tone (subtle warm pink undertone)
    fair_gain = np.array([1.05, 1.01, 0.99], dtype=np.float32)
    # Detect dark beard pixels on right side (x > 650) and bottom-right nape hairline (x > 700, y > 860)
    lum = skin_arr.mean(axis=-1)
    yy, xx = np.mgrid[0:h, 0:w]
    # Face area in rotated UV: mouth center around (x=925, y=512), eyes around (x=855, y=482 & 542)
    beard_zone = (xx > 800) & (xx < 1015) & (yy > 380) & (yy < 650)
    nape_zone = (xx > 720) & (yy > 880)
    dark_mask = np.clip((clean_mean.mean() - 12.0 - lum) / 48.0, 0.0, 1.0)
    # Lighten heavy dark beard on cheeks back toward clean skin, keeping light dirty-blonde stubble on chin/mustache!
    is_stubble = (xx > 875) & (yy > 410) & (yy < 614)
    skin_clean = skin_arr * fair_gain
    # Soft dirty-blonde facial hair tint (exact measured symmetry axis y=528.7 — ZERO offset, NO blobs!)
    rng_b = np.random.default_rng(4242)
    blonde_beard_col = np.array([108.0, 82.0, 56.0], dtype=np.float32)
    hair_grain = rng_b.uniform(0.0, 1.0, (h, w)).astype(np.float32)
    hair_strand = (hair_grain > 0.30).astype(np.float32) * rng_b.uniform(0.65, 1.0, (h, w)).astype(np.float32)
    face_cy = 528.7
    in_stache = ((xx - 902.0) / 11.5) ** 2 + ((yy - face_cy) / 38.0) ** 2 <= 1.0
    in_soul = ((xx - 934.0) / 8.0) ** 2 + ((yy - face_cy) / 12.0) ** 2 <= 1.0
    in_goatee = ((xx - 964.0) / 26.0) ** 2 + ((yy - face_cy) / 42.0) ** 2 <= 1.0
    in_jaw_light = ((xx - 946.0) / 40.0) ** 2 + ((yy - face_cy) / 86.0) ** 2 <= 1.0
    stache_m = np.array(Image.fromarray((in_stache.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), dtype=np.float32) / 255.0
    soul_m = np.array(Image.fromarray((in_soul.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    goatee_m = np.array(Image.fromarray((in_goatee.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), dtype=np.float32) / 255.0
    jaw_m = np.array(Image.fromarray((in_jaw_light.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)), dtype=np.float32) / 255.0
    keep_hair = np.clip(0.92 * stache_m + 0.78 * soul_m + 0.80 * goatee_m + 0.14 * jaw_m, 0.0, 1.0)
    keep_hair = keep_hair * (0.48 + 0.52 * hair_strand)

    # Replace dark cheek pixels with fair skin, then layer crisp dirty-blonde hair texture
    target_skin = clean_mean * fair_gain
    out_skin = skin_clean.copy()
    bm = (beard_zone.astype(np.float32)) * dark_mask
    for c in range(3):
        no_hair_val = skin_clean[..., c] * (1.0 - bm * 0.90) + target_skin[c] * (bm * 0.90)
        hair_val = no_hair_val * (1.0 - keep_hair * 0.78) + (blonde_beard_col[c] - (1.0 - hair_grain) * 14.0) * (keep_hair * 0.78)
        out_skin[..., c] = hair_val

    # Soften nape hairline to dirty-blonde instead of jet black
    nm = nape_zone.astype(np.float32) * dark_mask
    for c in range(3):
        out_skin[..., c] = out_skin[..., c] * (1.0 - nm * 0.72) + (blonde_beard_col[c] * 0.92) * (nm * 0.72)

    p_skin = os.path.join(TEX_DIR, "luuke_skin_albedo.png")
    Image.fromarray(np.clip(out_skin, 0, 255).astype(np.uint8), "RGB").save(p_skin)
    paths["skin"] = p_skin

    # 2. Clean White Cotton V-Neck T-Shirt Albedo (keeping authentic cotton micro-weave from extracted map)
    c_alb = np.array(Image.open(os.path.join(EXTRACTED_DIR, "cotton_alb.png")).convert("RGB"), dtype=np.float32)
    c_lum = c_alb.mean(axis=-1, keepdims=True)
    c_detail = np.clip((c_lum / max(1.0, c_lum.mean())), 0.86, 1.08)
    shirt_rgb = np.clip(np.array([238.0, 236.0, 231.0], dtype=np.float32)[None, None, :] * c_detail, 0, 255).astype(np.uint8)
    p_shirt = os.path.join(TEX_DIR, "luuke_shirt_albedo.png")
    Image.fromarray(shirt_rgb, "RGB").save(p_shirt)
    paths["shirt_alb"] = p_shirt
    paths["shirt_nrm"] = os.path.join(EXTRACTED_DIR, "cotton_nrm.png")

    # 3. Washed Light-Grey Slim Denim Jeans Albedo (matching uploaded_media_1 & 2!)
    d_alb = np.array(Image.open(os.path.join(EXTRACTED_DIR, "denim_alb.png")).convert("RGB"), dtype=np.float32)
    d_lum = d_alb.mean(axis=-1, keepdims=True)
    d_detail = np.clip((d_lum / max(1.0, d_lum.mean())), 0.78, 1.18)
    # Subtle twill fade: slightly lighter around thighs/knees
    dy_g = np.linspace(0, 1, d_alb.shape[0], dtype=np.float32)[:, None, None]
    fade = 1.0 + 0.06 * np.sin(dy_g * math.pi)
    # Washed medium/light-grey denim (matches uploaded_media_1 & 2, rich weave contrast!)
    jeans_rgb = np.clip(np.array([144.0, 148.0, 152.0], dtype=np.float32)[None, None, :] * d_detail * fade, 0, 255).astype(np.uint8)
    p_jeans = os.path.join(TEX_DIR, "luuke_jeans_albedo.png")
    Image.fromarray(jeans_rgb, "RGB").save(p_jeans)
    paths["jeans_alb"] = p_jeans
    paths["jeans_nrm"] = os.path.join(EXTRACTED_DIR, "denim_nrm.png")

    # 4. Matte Black Low-Top Skate Shoes Albedo
    sh_alb = np.array(Image.open(os.path.join(EXTRACTED_DIR, "shoe_alb.png")).convert("RGB"), dtype=np.float32)
    sh_lum = sh_alb.mean(axis=-1, keepdims=True)
    sh_detail = np.clip((sh_lum / max(1.0, sh_lum.mean())), 0.75, 1.25)
    shoe_rgb = np.clip(np.array([32.0, 33.0, 36.0], dtype=np.float32)[None, None, :] * sh_detail, 0, 255).astype(np.uint8)
    p_shoe = os.path.join(TEX_DIR, "luuke_shoes_albedo.png")
    Image.fromarray(shoe_rgb, "RGB").save(p_shoe)
    paths["shoe_alb"] = p_shoe
    paths["shoe_nrm"] = os.path.join(EXTRACTED_DIR, "shoe_nrm.png")

    # 5. TSG Evolution Helmet Textures (1024x1024 cylindrical wrap: u=0.5 front center, u=0.35 wearer's right/front-left!)
    for variant, base_hex, stroke, fill in (
        ("white", (234, 233, 228), (22, 22, 24), (242, 241, 236)),
        ("black", (28, 29, 32), (235, 235, 232), (34, 35, 39)),
    ):
        rng = np.random.default_rng(77 if variant == "white" else 78)
        img = Image.new("RGB", (1024, 1024), base_hex)
        arr = np.array(img, dtype=np.float32)
        # Subtle matte ABS micro-grain so it never looks like flat plastic
        noise = rng.normal(0.0, 2.2, (1024, 1024, 1)).astype(np.float32)
        arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr, "RGB")
        dr = ImageDraw.Draw(img)
        # Front-right brow logo (matches uploaded_media_0: wearer's right = screen-left in selfie!)
        _draw_tsg_logo_and_emblem(dr, cx=395, cy=615, scale=0.72, stroke_col=stroke, fill_col=fill, bg_col=base_hex)
        # Rear-center smaller TSG emblem
        _draw_tsg_logo_and_emblem(dr, cx=995, cy=640, scale=0.45, stroke_col=stroke, fill_col=fill, bg_col=base_hex)
        _draw_tsg_logo_and_emblem(dr, cx=30, cy=640, scale=0.45, stroke_col=stroke, fill_col=fill, bg_col=base_hex)
        p_h = os.path.join(TEX_DIR, f"luuke_tsg_{variant}_albedo.png")
        img.save(p_h)
        paths[f"tsg_{variant}"] = p_h

        # Single-material UV atlas for BMX Streets (outer shell keeps v in [0.28..0.98]; bottom strip v in [0.00..0.20] holds swatches)
        atlas = img.copy()
        adr = ImageDraw.Draw(atlas)
        liner_c = (143, 16, 16) if variant == "white" else (18, 18, 20)
        strap_c = (165, 18, 16) if variant == "white" else (16, 16, 18)
        adr.rectangle([0, 800, 255, 1023], fill=liner_c)          # u in [0.00, 0.25], center (0.125, 0.11)
        adr.rectangle([256, 800, 511, 1023], fill=strap_c)        # u in [0.25, 0.50], center (0.375, 0.11)
        adr.rectangle([512, 800, 767, 1023], fill=(14, 14, 16))   # u in [0.50, 0.75], center (0.625, 0.11)
        adr.rectangle([768, 800, 1023, 1023], fill=(7, 7, 9))     # u in [0.75, 1.00], center (0.875, 0.11)
        p_ha = os.path.join(TEX_DIR, f"luuke_tsg_{variant}_atlas.png")
        atlas.save(p_ha)
        paths[f"tsg_{variant}_atlas"] = p_ha

    # 6. Single-material UV atlases for BMX Streets (MG_Clothing allows MAX 1 material per Human_* item!)
    # 6a. Glasses frame (256x256 dark gunmetal with subtle micro-grain)
    rng_g = np.random.default_rng(79)
    g_arr = np.full((256, 256, 3), [18.0, 19.0, 23.0], dtype=np.float32) + rng_g.normal(0.0, 1.8, (256, 256, 1)).astype(np.float32)
    p_ga = os.path.join(TEX_DIR, "luuke_glasses_atlas.png")
    Image.fromarray(np.clip(g_arr, 0, 255).astype(np.uint8), "RGB").save(p_ga)
    paths["glasses_atlas"] = p_ga

    # 6b. Bust atlas (1024x1024: skin 0..768x0..1024, eyes 768..1024x0..512, dirty-blonde hair/brow 768..1024x512..1024)
    bust_atlas = Image.new("RGB", (1024, 1024), (97, 71, 46))
    skin_img = Image.open(p_skin).convert("RGB").resize((768, 1024), Image.Resampling.LANCZOS)
    bust_atlas.paste(skin_img, (0, 0))
    eye_src = os.path.join(EXTRACTED_DIR, "StreetRider_eye.png")
    eye_img = Image.open(eye_src).convert("RGB").resize((256, 512), Image.Resampling.LANCZOS)
    bust_atlas.paste(eye_img, (768, 0))
    rng_h = np.random.default_rng(80)
    hair_sw = np.full((512, 256, 3), [97.0, 71.0, 46.0], dtype=np.float32) + rng_h.normal(0.0, 6.0, (512, 256, 1)).astype(np.float32)
    bust_atlas.paste(Image.fromarray(np.clip(hair_sw, 0, 255).astype(np.uint8), "RGB"), (768, 512))
    p_ba = os.path.join(TEX_DIR, "luuke_bust_atlas.png")
    bust_atlas.save(p_ba)
    paths["bust_atlas"] = p_ba

    # 6c. Pants + belt atlas (512x512: jeans top 80% y=0..410, bottom strip y=410..512 holds belt/buckle/loops)
    pants_atlas = Image.new("RGB", (512, 512), (144, 148, 152))
    jeans_top = Image.open(p_jeans).convert("RGB").resize((512, 410), Image.Resampling.LANCZOS)
    pants_atlas.paste(jeans_top, (0, 0))
    pdr = ImageDraw.Draw(pants_atlas)
    pdr.rectangle([0, 410, 219, 511], fill=(16, 16, 19))      # belt, center (0.21, 0.10)
    pdr.rectangle([220, 410, 359, 511], fill=(196, 200, 206)) # silver buckle, center (0.56, 0.10)
    pdr.rectangle([360, 410, 511, 511], fill=(144, 148, 152)) # grey denim loops, center (0.85, 0.10)
    p_pa = os.path.join(TEX_DIR, "luuke_pants_atlas.png")
    pants_atlas.save(p_pa)
    paths["pants_atlas"] = p_pa

    # 6d. Shoes atlas (512x512: upper top 80% y=0..410, bottom strip y=410..512 holds sole/foxing/laces)
    shoes_atlas = Image.new("RGB", (512, 512), (32, 33, 36))
    shoes_top = Image.open(p_shoe).convert("RGB").resize((512, 410), Image.Resampling.LANCZOS)
    shoes_atlas.paste(shoes_top, (0, 0))
    sdr = ImageDraw.Draw(shoes_atlas)
    sdr.rectangle([0, 410, 169, 511], fill=(18, 18, 20))      # dark sole, center (0.16, 0.10)
    sdr.rectangle([170, 410, 341, 511], fill=(224, 222, 214)) # off-white foxing, center (0.50, 0.10)
    sdr.rectangle([342, 410, 511, 511], fill=(22, 22, 25))    # matte black laces, center (0.83, 0.10)
    p_sa = os.path.join(TEX_DIR, "luuke_shoes_atlas.png")
    shoes_atlas.save(p_sa)
    paths["shoes_atlas"] = p_sa

    return paths


# ==============================================================================
# 2. MATERIAL BUILDER HELPERS
# ==============================================================================

def _make_pbr_mat(name, base_color=(0.8, 0.8, 0.8, 1.0), alb_path=None, nrm_path=None,
                  roughness=0.65, metallic=0.0, nrm_strength=0.65, alpha=1.0, sheen=0.0):
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = 'BLEND' if hasattr(mat, 'blend_method') else 'HASHED'
    if sheen > 0.0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if alb_path and os.path.exists(alb_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(alb_path, check_existing=True)
        tex.image.colorspace_settings.name = 'sRGB'
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if nrm_path and os.path.exists(nrm_path):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(nrm_path, check_existing=True)
        ntex.image.colorspace_settings.name = 'Non-Color'
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nrm_strength
        nt.links.new(ntex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _set_obj_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def _skin_rigid_to_bone(obj, arm_obj, bone_name):
    """Parent obj to arm_obj and assign 100% weight to bone_name."""
    obj.parent = arm_obj
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    all_idx = [v.index for v in obj.data.vertices]
    vg.add(all_idx, 1.0, 'REPLACE')
    mod = obj.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm_obj


def _assign_smooth_waist_weights(obj, arm_obj):
    obj.parent = arm_obj
    vg = obj.vertex_groups.get("Hips") or obj.vertex_groups.new(name="Hips")
    vg_sp = obj.vertex_groups.get("Spine") or obj.vertex_groups.new(name="Spine")
    for v in obj.data.vertices:
        t = max(0.0, min(1.0, (v.co.z - 0.935) / 0.045))
        vg.add([v.index], 1.0 - t * 0.25, 'REPLACE')
        if t > 0.0:
            vg_sp.add([v.index], t * 0.25, 'REPLACE')
    mod = obj.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm_obj


# ==============================================================================
# 3. 3D ACCESSORY & GARMENT SCULPTING (TSG HELMET, GLASSES, V-NECK, BELT, BEARD)
# ==============================================================================

def _build_tsg_helmet(name, shell_mat, liner_mat, strap_mat, buckle_mat, vent_mat, arm_obj=None):
    """Sculpt an authentic low-profile TSG Evolution skate/BMX helmet centered on measured cranium.
    Front is -Y, cranium center at (0, -0.052, 1.632), eyebrows Z=1.615, ears at (x=+-0.085, y=-0.038, z=1.585)."""
    cx, cy, cz = 0.0, -0.050, 1.628
    rx, ry, rz = 0.095, 0.118, 0.095  # slightly generous matte ABS shell over skull + foam liner
    thick = 0.015

    bm = bmesh.new()
    n_u, n_v = 48, 20

    def rim_z_drop(ang):
        # ang = 0 -> +X (left), pi/2 -> +Y (rear), pi -> -X (right), 3pi/2 -> -Y (front brow)
        # Front brow sits level around Z=1.626; slight ear scallop above ears; deep occipital rear drop!
        front_w = max(0.0, -math.sin(ang)) ** 2.0
        rear_w = max(0.0, math.sin(ang)) ** 1.6
        side_w = (math.cos(ang) ** 2.0)
        return -0.002 * front_w - 0.036 * rear_w + 0.004 * side_w

    outer_grid = []
    inner_grid = []
    for iv in range(n_v + 1):
        # v=0 -> bottom rim, v=1 -> crown pole
        fv = iv / n_v
        row_o, row_i = [], []
        for iu in range(n_u):
            ang = (iu / n_u) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            drop = rim_z_drop(ang)
            # Spherical dome flattened softly at crown (classic TSG Evolution profile!)
            elev = -0.18 + fv * (math.pi * 0.5 + 0.18)
            ce = math.cos(elev)
            se = math.sin(elev)
            # Slight wider jaw/temple flare near bottom rim
            flare = 1.0 + 0.04 * (1.0 - fv) ** 2.0
            px = cx + ca * rx * ce * flare
            py = cy + sa * ry * ce * flare
            pz = cz + se * rz + drop * ((1.0 - fv) ** 1.8)
            vo = bm.verts.new((px, py, pz))
            # Inner shell offset inward along radial vector
            pix = cx + ca * (rx - thick) * ce * flare
            piy = cy + sa * (ry - thick) * ce * flare
            piz = cz + se * (rz - thick) + drop * ((1.0 - fv) ** 1.8) + 0.003 * (1.0 - fv)
            vi = bm.verts.new((pix, piy, piz))
            row_o.append(vo)
            row_i.append(vi)
        outer_grid.append(row_o)
        inner_grid.append(row_i)

    uv_layer = bm.loops.layers.uv.new("UVMap")

    def uv_cyl(ang, fv):
        # Map front (-Y, ang = 3*pi/2) to u = 0.5, wearer's right (-X, ang = pi) to u = 0.25!
        u = ((ang - math.pi * 0.5) / (2.0 * math.pi)) % 1.0
        # Shift so -Y (front) is center (u = 0.5)
        u = (u + 1.0) % 1.0
        # Keep v in [0.55..0.98] for top dome so TSG wordmark sits nicely around cy=615/1024 (v~0.40 -> flip)
        v = 0.28 + fv * 0.70
        return (u, v)

    # Outer shell faces (mat 0 = shell)
    for iv in range(n_v):
        for iu in range(n_u):
            ju = (iu + 1) % n_u
            f = bm.faces.new((outer_grid[iv][iu], outer_grid[iv][ju], outer_grid[iv + 1][ju], outer_grid[iv + 1][iu]))
            f.material_index = 0
            f.smooth = True
            for lp, (au, fv) in zip(f.loops, ((iu / n_u * 2 * math.pi, iv / n_v), (ju / n_u * 2 * math.pi, iv / n_v),
                                              (ju / n_u * 2 * math.pi, (iv + 1) / n_v), (iu / n_u * 2 * math.pi, (iv + 1) / n_v))):
                lp[uv_layer].uv = uv_cyl(au, fv)

    # Inner comfort foam shell (mat 1 = liner)
    for iv in range(n_v):
        for iu in range(n_u):
            ju = (iu + 1) % n_u
            f = bm.faces.new((inner_grid[iv][iu], inner_grid[iv + 1][iu], inner_grid[iv + 1][ju], inner_grid[iv][ju]))
            f.material_index = 1
            f.smooth = True

    # Thick rounded rim lip connecting outer & inner bottom edges (mat 1 = crimson/dark liner peeks under brow!)
    for iu in range(n_u):
        ju = (iu + 1) % n_u
        f = bm.faces.new((outer_grid[0][iu], inner_grid[0][iu], inner_grid[0][ju], outer_grid[0][ju]))
        f.material_index = 1
        f.smooth = True

    # 12 sleek narrow oval TSG Evolution vent slots seated flush on shell (front brow + top + rear)
    vent_specs = [
        (-112, 34, 0.015, 0.0048), (-68, 34, 0.015, 0.0048),
        (-148, 28, 0.013, 0.0046), (-32, 28, 0.013, 0.0046),
        (-126, 60, 0.014, 0.0046), (-54, 60, 0.014, 0.0046),
        (165, 42, 0.014, 0.0046), (15, 42, 0.014, 0.0046),
        (126, 48, 0.013, 0.0046), (54, 48, 0.013, 0.0046),
        (106, 18, 0.015, 0.0048), (74, 18, 0.015, 0.0048),
    ]
    for az_d, el_d, vw, vh in vent_specs:
        ang = math.radians(az_d)
        el = math.radians(el_d)
        ce, se = math.cos(el), math.sin(el)
        ca, sa = math.cos(ang), math.sin(ang)
        vc = Vector((cx + ca * (rx + 0.0008) * ce, cy + sa * (ry + 0.0008) * ce, cz + se * (rz + 0.0008)))
        nrm = Vector((ca * ce, sa * ce, se)).normalized()
        tan = Vector((-sa, ca, 0.0)).normalized()
        bit = nrm.cross(tan).normalized()
        vring = []
        for k in range(12):
            ka = (k / 12.0) * 2.0 * math.pi
            p_raw = vc + tan * (math.cos(ka) * vw) + bit * (math.sin(ka) * vh)
            # Project each oval vertex radially onto exact ellipsoid (+0.0022 m proud) so zero vents clip shell!
            rel = Vector(((p_raw.x - cx) / rx, (p_raw.y - cy) / ry, (p_raw.z - cz) / rz)).normalized()
            p = Vector((cx + rel.x * (rx + 0.0022), cy + rel.y * (ry + 0.0022), cz + rel.z * (rz + 0.0022)))
            vring.append(bm.verts.new(p))
        vf = bm.faces.new(vring)
        vf.material_index = 4
        vf.smooth = False

    # Y-split chin straps wrapping smoothly past cheeks & under chin + buckle + dangling strap tail!
    def add_strap_ribbon(pts, half_w=0.0085, mat_idx=2, thick_s=0.003):
        prev = None
        for idx, pt in enumerate(pts):
            p = Vector(pt)
            p_prev = Vector(pts[max(0, idx - 1)])
            p_next = Vector(pts[min(len(pts) - 1, idx + 1)])
            t_dir = (p_next - p_prev).normalized()
            out_dir = Vector((p.x, p.y + 0.06, 0.0)).normalized()
            if out_dir.length < 1e-4:
                out_dir = Vector((0, -1, 0))
            side = t_dir.cross(out_dir).normalized() * half_w
            v0 = bm.verts.new(p - side + out_dir * thick_s)
            v1 = bm.verts.new(p + side + out_dir * thick_s)
            v2 = bm.verts.new(p + side)
            v3 = bm.verts.new(p - side)
            cur = (v0, v1, v2, v3)
            if prev is not None:
                for k in range(4):
                    kn = (k + 1) % 4
                    f = bm.faces.new((prev[k], prev[kn], cur[kn], cur[k]))
                    f.material_index = mat_idx
                    f.smooth = True
            prev = cur

    for sgn in (-1.0, 1.0):
        # Front Y-branch tucked cleanly inside helmet foam rim & hugging cheek/jaw smoothly
        add_strap_ribbon([
            (sgn * 0.080, -0.095, 1.616),
            (sgn * 0.082, -0.084, 1.586),
            (sgn * 0.078, -0.086, 1.554),
            (sgn * 0.068, -0.090, 1.522),
            (sgn * 0.050, -0.100, 1.498),
            (sgn * 0.026, -0.110, 1.482),
            (0.0, -0.114, 1.476),
        ], half_w=0.0068, mat_idx=2, thick_s=0.0026)
        # Rear Y-branch tucked cleanly inside ear-cutout rim
        add_strap_ribbon([
            (sgn * 0.084, -0.012, 1.614),
            (sgn * 0.083, -0.036, 1.584),
            (sgn * 0.077, -0.064, 1.552),
            (sgn * 0.068, -0.090, 1.522),
        ], half_w=0.0068, mat_idx=2, thick_s=0.0026)

    # Dangling crimson/black folded strap tail under chin (matches uploaded_media_0!)
    add_strap_ribbon([
        (0.012, -0.118, 1.476),
        (0.015, -0.123, 1.448),
        (0.013, -0.121, 1.425),
        (0.008, -0.116, 1.444),
    ], half_w=0.007, mat_idx=2)

    # Quick-release matte-black buckle under chin (wearer's left side)
    b_res = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((-0.022, -0.113, 1.481)) @ Matrix.Diagonal((0.024, 0.014, 0.018, 1.0)))
    for v in b_res["verts"]:
        for f in v.link_faces:
            f.material_index = 3

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for _m in (shell_mat, liner_mat, strap_mat, buckle_mat, vent_mat):
        obj.data.materials.append(_m)
    if arm_obj:
        _skin_rigid_to_bone(obj, arm_obj, "Head")
    return obj


def _build_glasses(frame_mat, lens_mat, arm_obj=None):
    """Build sleek rectangular thin-rim dark glasses matching uploaded_media_0!
    Eyes at (+-0.0282, -0.1278, 1.5956), nose tip Y=-0.1695, temples back to ears (+-0.078, -0.036, 1.599)."""
    bm_f = bmesh.new()
    bm_l = bmesh.new()

    lens_w, lens_h = 0.022, 0.0125  # 44x25 mm sleek rectangular lenses
    frame_r = 0.0018
    ly_front = -0.155
    lz_mid = 1.594

    def add_tube_seg(bm, p0, p1, r, segs=6):
        v0, v1 = Vector(p0), Vector(p1)
        ax = v1 - v0
        ln = ax.length
        if ln < 1e-6:
            return
        ax.normalize()
        up = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
        t1 = ax.cross(up).normalized()
        t2 = ax.cross(t1).normalized()
        r0, r1 = [], []
        for k in range(segs):
            a = (k / segs) * 2.0 * math.pi
            d = t1 * (math.cos(a) * r) + t2 * (math.sin(a) * r)
            r0.append(bm.verts.new(v0 + d))
            r1.append(bm.verts.new(v1 + d))
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.smooth = True

    # Left & Right rounded-rectangular rims + translucent lens panes
    for sgn in (-1.0, 1.0):
        ecx = sgn * 0.029
        # Slightly wrap rim curve outward around cheekbones
        pts = []
        for a_dx, a_dz in (
            (-lens_w, lens_h * 0.85), (-lens_w * 0.82, lens_h), (lens_w * 0.82, lens_h), (lens_w, lens_h * 0.85),
            (lens_w, -lens_h * 0.72), (lens_w * 0.78, -lens_h), (-lens_w * 0.78, -lens_h), (-lens_w, -lens_h * 0.72),
        ):
            wx = ecx + a_dx
            wz = lz_mid + a_dz
            wy = ly_front + abs(wx) * 0.14
            pts.append((wx, wy, wz))
        for k in range(len(pts)):
            add_tube_seg(bm_f, pts[k], pts[(k + 1) % len(pts)], frame_r, segs=6)
        # Thin lens pane
        lvs = [bm_l.verts.new(p) for p in pts]
        lf = bm_l.faces.new(lvs)
        lf.smooth = False
        # Hinge block + slim temple arm curving back over ear
        hx = ecx + sgn * (lens_w + 0.002)
        hy = ly_front + abs(hx) * 0.14
        add_tube_seg(bm_f, (hx, hy, lz_mid + 0.008), (sgn * 0.072, -0.095, 1.599), 0.0017, segs=6)
        add_tube_seg(bm_f, (sgn * 0.072, -0.095, 1.599), (sgn * 0.080, -0.036, 1.596), 0.0016, segs=6)
        add_tube_seg(bm_f, (sgn * 0.080, -0.036, 1.596), (sgn * 0.077, -0.015, 1.576), 0.0018, segs=6)

    # Slim nose bridge
    add_tube_seg(bm_f, (-0.008, ly_front + 0.001, lz_mid + 0.006), (0.008, ly_front + 0.001, lz_mid + 0.006), 0.0016, segs=6)

    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)
    mf = bpy.data.meshes.new("Luuke_GlassesFrame")
    bm_f.to_mesh(mf); bm_f.free()
    ml = bpy.data.meshes.new("Luuke_GlassesLenses")
    bm_l.to_mesh(ml); bm_l.free()

    of = bpy.data.objects.new("Luuke_GlassesFrame", mf)
    ol = bpy.data.objects.new("Luuke_GlassesLenses", ml)
    bpy.context.collection.objects.link(of)
    bpy.context.collection.objects.link(ol)
    _set_obj_mat(of, frame_mat)
    _set_obj_mat(ol, lens_mat)
    if arm_obj:
        _skin_rigid_to_bone(of, arm_obj, "Head")
        _skin_rigid_to_bone(ol, arm_obj, "Head")
    return of, ol


def _build_facial_and_nape_hair(hair_mat, arm_obj=None):
    """Subtle dirty-blonde rear nape hair peeking cleanly beneath TSG helmet rim (zero ear bumps, zero facial blobs)."""
    bm = bmesh.new()
    tufts = [
        ((0.0, 0.029, 1.576), (0.052, 0.015, 0.024)),
        ((-0.036, 0.018, 1.580), (0.022, 0.014, 0.020)),
        ((0.036, 0.018, 1.580), (0.022, 0.014, 0.020)),
    ]
    for (tc, ts) in tufts:
        m = Matrix.Translation(tc) @ Matrix.Diagonal((ts[0], ts[1], ts[2], 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=m)
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Luuke_HairAndBeard")
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new("Luuke_HairAndBeard", mesh)
    bpy.context.collection.objects.link(obj)
    _set_obj_mat(obj, hair_mat)
    if arm_obj:
        _skin_rigid_to_bone(obj, arm_obj, "Head")
    return obj


def _build_leather_belt(jeans_obj, belt_mat, buckle_mat, loop_mat, arm_obj=None):
    """Wrap a crisp 3.5 cm black leather belt + brushed silver buckle + 5 grey denim belt loops around jeans waist."""
    # Sample exact waist cross section from jeans mesh around Z = 0.942 m
    pts = [v.co for v in jeans_obj.data.vertices if 0.922 <= v.co.z <= 0.960]
    n_seg = 40
    # Compute outer contour radius per angle
    cx = sum(p.x for p in pts) / len(pts)
    cy = sum(p.y for p in pts) / len(pts)
    radii = []
    for i in range(n_seg):
        ang = (i / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        best = 0.11
        for p in pts:
            pa = math.atan2(p.y - cy, p.x - cx)
            diff = abs((pa - ang + math.pi) % (2 * math.pi) - math.pi)
            if diff < 0.22:
                d = (p.x - cx) * ca + (p.y - cy) * sa
                if d > best:
                    best = d
        radii.append(best + 0.0045)  # snug 4.5 mm outside denim waistband
    # Light circular smoothing so belt strap wraps smoothly
    radii_s = [0.25 * radii[(i - 1) % n_seg] + 0.50 * radii[i] + 0.25 * radii[(i + 1) % n_seg] for i in range(n_seg)]

    bm = bmesh.new()
    z0, z1 = 0.924, 0.958
    t_b = 0.0055
    ring_i0, ring_i1, ring_o0, ring_o1 = [], [], [], []
    for i in range(n_seg):
        ang = (i / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        r = radii_s[i]
        ring_i0.append(bm.verts.new((cx + ca * r, cy + sa * r, z0)))
        ring_i1.append(bm.verts.new((cx + ca * r, cy + sa * r, z1)))
        ring_o0.append(bm.verts.new((cx + ca * (r + t_b), cy + sa * (r + t_b), z0)))
        ring_o1.append(bm.verts.new((cx + ca * (r + t_b), cy + sa * (r + t_b), z1)))
    for i in range(n_seg):
        j = (i + 1) % n_seg
        for q in (
            (ring_o0[i], ring_o0[j], ring_o1[j], ring_o1[i]),
            (ring_i1[i], ring_i1[j], ring_i0[j], ring_i0[i]),
            (ring_o1[i], ring_o1[j], ring_i1[j], ring_i1[i]),
            (ring_i0[i], ring_i0[j], ring_o0[j], ring_o0[i]),
        ):
            f = bm.faces.new(q)
            f.material_index = 0
            f.smooth = True

    # Brushed silver rectangular buckle at front center (-Y)
    r_front = radii_s[int(n_seg * 0.75)] + t_b
    bk_m = Matrix.Translation((cx, cy - r_front - 0.003, 0.5 * (z0 + z1))) @ Matrix.Diagonal((0.044, 0.009, 0.040, 1.0))
    bk = bmesh.ops.create_cube(bm, size=1.0, matrix=bk_m)
    for v in bk["verts"]:
        for f in v.link_faces:
            f.material_index = 1

    # 5 grey denim belt loops (matches uploaded_media_2 rear view!)
    for ld in (25, 110, 180, 250, 335):
        idx = int(round((ld / 360.0) * n_seg)) % n_seg
        ang = (idx / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        r = radii_s[idx] + t_b + 0.002
        lp_m = Matrix.Translation((cx + ca * r, cy + sa * r, 0.5 * (z0 + z1))) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Diagonal((0.006, 0.013, 0.046, 1.0))
        lp = bmesh.ops.create_cube(bm, size=1.0, matrix=lp_m)
        for v in lp["verts"]:
            for f in v.link_faces:
                f.material_index = 2

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Luuke_Belt")
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new("Luuke_Belt", mesh)
    bpy.context.collection.objects.link(obj)
    for _m in (belt_mat, buckle_mat, loop_mat):
        obj.data.materials.append(_m)
    if arm_obj:
        _assign_smooth_waist_weights(obj, arm_obj)
    return obj


def _sculpt_vneck_and_clearance(shirt_obj, skin_obj):
    """Form Luuke's clean open white V-neck collar, snug side/back collar hug (closing base wide scoop gap),
    fitted waist-length hem (matching reference photos & preventing thigh/butt split), and sync collar bone weights."""
    # 1. Extend front-chest skin boundary downward behind V-neck & gently recess hidden shoulder skin
    bm_sk = bmesh.new()
    bm_sk.from_mesh(skin_obj.data)
    for v in bm_sk.verts:
        p = v.co
        if v.is_boundary and 1.355 <= p.z <= 1.395 and p.y < -0.015 and abs(p.x) < 0.12:
            p.z -= 0.032
            p.y += 0.004
        if 1.34 <= p.z <= 1.465 and abs(p.x) > 0.075:
            t = min(1.0, (abs(p.x) - 0.075) / 0.045) * min(1.0, (1.465 - p.z) / 0.035)
            p.z -= 0.006 * t
            if p.y < 0.02:
                p.y += 0.005 * t
    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    bm_sk.to_mesh(skin_obj.data)
    bm_sk.free()

    # 2. Clean V-neck, snug side/back collar hug & fitted waist-length hem on shirt_obj
    bm = bmesh.new()
    bm.from_mesh(shirt_obj.data)
    for v in bm.verts:
        p = v.co
        # Front upper chest neckline V-cutout
        if p.y < -0.045 and p.z > 1.375 and abs(p.x) < 0.078:
            nx = abs(p.x) / 0.078
            v_shape = max(0.0, 1.0 - nx) ** 1.65
            z_w = max(0.0, min(1.0, (p.z - 1.375) / 0.055))
            p.z -= 0.036 * v_shape * z_w
            p.y -= 0.009 * v_shape * z_w
        # Snug side/back collar hug (closes the wide base scoop opening around sides of neck/trapezius)
        if p.z > 1.395 and 0.052 < abs(p.x) < 0.135 and p.y > -0.060:
            zw = min(1.0, (p.z - 1.395) / 0.045)
            xw = math.sin(math.pi * max(0.0, min(1.0, (abs(p.x) - 0.052) / 0.083)))
            cw = zw * xw
            p.x -= math.copysign(0.015 * cw, p.x)
            p.z += 0.014 * cw
            if p.y < 0.0:
                p.y -= 0.005 * cw
        # Fitted waist-length hem (lifts baggy Z=0.855 tail up to waist/belt level Z~0.925)
        if p.z < 1.08:
            t_hem = max(0.0, min(1.0, (1.08 - p.z) / 0.225))
            p.z += 0.068 * (t_hem ** 1.15)
            rad = math.hypot(p.x, p.y)
            if rad > 0.01:
                flare = 0.014 * (t_hem ** 1.3)
                p.x += (p.x / rad) * flare
                p.y += (p.y / rad) * flare
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(shirt_obj.data)
    bm.free()

    # 3. Sync upper-collar bone weights from skin_obj -> shirt_obj via KDTree (keep original smooth hip/leg weights on hem!)
    kd = KDTree(len(skin_obj.data.vertices))
    for i, sv in enumerate(skin_obj.data.vertices):
        kd.insert(sv.co, i)
    kd.balance()

    skin_vg_names = [vg.name for vg in skin_obj.vertex_groups]
    for gname in skin_vg_names:
        if shirt_obj.vertex_groups.get(gname) is None:
            shirt_obj.vertex_groups.new(name=gname)
    shirt_all_vgs = list(shirt_obj.vertex_groups)

    for v in shirt_obj.data.vertices:
        if v.co.z > 1.395 and abs(v.co.x) < 0.13:
            _co_sk, idx_sk, dist = kd.find(v.co)
            if dist < 0.055:
                sv = skin_obj.data.vertices[idx_sk]
                sw_map = {}
                w_sum = 0.0
                for g in sv.groups:
                    if g.weight > 1e-5:
                        gn = skin_vg_names[g.group]
                        sw_map[gn] = g.weight
                        w_sum += g.weight
                if w_sum > 1e-5:
                    for vg in shirt_all_vgs:
                        vg.remove([v.index])
                    for gn, wt in sw_map.items():
                        shirt_obj.vertex_groups[gn].add([v.index], wt / w_sum, 'REPLACE')


# ==============================================================================
# 4. STUDIO ICON & MULTI-ANGLE REVIEW CONTACT SHEET RENDERERS
# ==============================================================================

def _setup_studio_world_and_lights():
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items else 'BLENDER_EEVEE'
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = 'RGBA'
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.78, 0.80, 0.84, 1.0)
        bg.inputs["Strength"].default_value = 0.72
    for name, loc, energy, sz in (
        ("Key", (-1.8, -2.6, 2.8), 160.0, 1.6),
        ("Fill", (2.2, -1.8, 1.8), 75.0, 2.0),
        ("Rim", (0.2, 2.6, 2.4), 110.0, 1.8),
    ):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = sz
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((0.0, 0.0, 1.0)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def _render_cam(cam_loc, look_at, lens_mm, width, height, out_path, transparent=True):
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.film_transparent = transparent
    cd = bpy.data.cameras.new("RenderCam")
    cd.lens = lens_mm
    co = bpy.data.objects.new("RenderCam", cd)
    bpy.context.collection.objects.link(co)
    co.location = cam_loc
    direction = Vector(look_at) - Vector(cam_loc)
    co.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = co
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


# ==============================================================================
# 5. MAIN BUILD PIPELINE
# ==============================================================================

def main():
    print("[LuukeGen] Step 1: Generating custom Luuke PBR textures & TSG decals...")
    tex = generate_luuke_textures()

    print("[LuukeGen] Step 2: Importing street_rider.glb & sculpting Luuke...")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)

    # Remove old cap / stray icosphere
    for drop_name in ("StreetRider_Cap", "StreetRider_CapEmblem", "Icosphere", "Cylinder"):
        obj = bpy.data.objects.get(drop_name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)

    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    arm.name = "StreetRiderArmature"

    # Build clean Luuke PBR materials
    mat_skin = _make_pbr_mat("Luuke_Skin", alb_path=tex["skin"], roughness=0.58)
    mat_shirt = _make_pbr_mat("Luuke_TShirt", alb_path=tex["shirt_alb"], nrm_path=tex["shirt_nrm"], roughness=0.84, nrm_strength=0.65, sheen=0.35)
    mat_jeans = _make_pbr_mat("Luuke_Jeans", alb_path=tex["jeans_alb"], nrm_path=tex["jeans_nrm"], roughness=0.86, nrm_strength=0.78, sheen=0.25)
    mat_shoe = _make_pbr_mat("Luuke_Shoes", alb_path=tex["shoe_alb"], nrm_path=tex["shoe_nrm"], roughness=0.82, nrm_strength=0.6)
    mat_sole = _make_pbr_mat("Luuke_ShoeSole", base_color=(0.06, 0.06, 0.065, 1.0), roughness=0.78)
    mat_fox = _make_pbr_mat("Luuke_ShoeFoxing", base_color=(0.86, 0.85, 0.82, 1.0), roughness=0.72)
    mat_lace = _make_pbr_mat("Luuke_ShoeLaces", base_color=(0.08, 0.08, 0.09, 1.0), roughness=0.90)
    mat_tsg_w = _make_pbr_mat("Luuke_TSG_White_Mat", alb_path=tex["tsg_white"], roughness=0.56)
    mat_tsg_b = _make_pbr_mat("Luuke_TSG_Black_Mat", alb_path=tex["tsg_black"], roughness=0.54)
    mat_liner_red = _make_pbr_mat("Luuke_TSG_LinerRed", base_color=(0.56, 0.06, 0.06, 1.0), roughness=0.92)
    mat_liner_blk = _make_pbr_mat("Luuke_TSG_LinerBlack", base_color=(0.07, 0.07, 0.08, 1.0), roughness=0.92)
    mat_strap_red = _make_pbr_mat("Luuke_TSG_StrapRed", base_color=(0.64, 0.07, 0.06, 1.0), roughness=0.78)
    mat_strap_blk = _make_pbr_mat("Luuke_TSG_StrapBlack", base_color=(0.06, 0.06, 0.07, 1.0), roughness=0.78)
    mat_buckle = _make_pbr_mat("Luuke_TSG_Buckle", base_color=(0.05, 0.05, 0.055, 1.0), roughness=0.45)
    mat_vent = _make_pbr_mat("Luuke_TSG_Vent", base_color=(0.02, 0.02, 0.025, 1.0), roughness=0.90)
    mat_glasses_f = _make_pbr_mat("Luuke_GlassesFrame_Mat", base_color=(0.04, 0.04, 0.048, 1.0), roughness=0.28, metallic=0.82)
    mat_glasses_l = _make_pbr_mat("Luuke_GlassesLens_Mat", base_color=(0.82, 0.90, 0.96, 1.0), roughness=0.06, metallic=0.05, alpha=0.26)
    mat_hair = _make_pbr_mat("Luuke_HairBeard_Mat", base_color=(0.38, 0.28, 0.18, 1.0), roughness=0.82)
    mat_belt = _make_pbr_mat("Luuke_Belt_Mat", base_color=(0.045, 0.045, 0.05, 1.0), roughness=0.46)
    mat_buckle_metal = _make_pbr_mat("Luuke_BeltBuckle_Mat", base_color=(0.76, 0.78, 0.80, 1.0), roughness=0.22, metallic=0.92)

    # Rename & re-texture existing body/garment meshes
    rename_map = {
        "StreetRider_Skin": ("Luuke_Skin", mat_skin),
        "StreetRider_TShirt": ("Luuke_TShirt", mat_shirt),
        "StreetRider_Jeans": ("Luuke_Jeans", mat_jeans),
        "StreetRider_Shoes": ("Luuke_Shoes", mat_shoe),
        "StreetRider_ShoeSole": ("Luuke_ShoeSole", mat_sole),
        "StreetRider_ShoeFoxing": ("Luuke_ShoeFoxing", mat_fox),
        "StreetRider_ShoeLaces": ("Luuke_ShoeLaces", mat_lace),
        "StreetRider_Eyes": ("Luuke_Eyes", None),
        "StreetRider_Eyebrows": ("Luuke_Eyebrows", mat_hair),
        "StreetRider_Eyelashes": ("Luuke_Eyelashes", mat_hair),
    }
    for old, (new, mat) in rename_map.items():
        obj = bpy.data.objects.get(old)
        if obj:
            obj.name = new
            if mat is not None:
                _set_obj_mat(obj, mat)

    # Sculpt Luuke's V-neck collar, leather belt + silver buckle, rectangular glasses, beard/nape hair & BOTH TSG helmets!
    shirt_obj = bpy.data.objects["Luuke_TShirt"]
    skin_obj = bpy.data.objects["Luuke_Skin"]
    jeans_obj = bpy.data.objects["Luuke_Jeans"]
    _sculpt_vneck_and_clearance(shirt_obj, skin_obj)
    belt_obj = _build_leather_belt(jeans_obj, mat_belt, mat_buckle_metal, mat_jeans, arm_obj=arm)
    glasses_f, glasses_l = _build_glasses(mat_glasses_f, mat_glasses_l, arm_obj=arm)
    hair_obj = _build_facial_and_nape_hair(mat_hair, arm_obj=arm)
    tsg_white = _build_tsg_helmet("Luuke_TSG_White", mat_tsg_w, mat_liner_red, mat_strap_red, mat_buckle, mat_vent, arm_obj=arm)
    tsg_black = _build_tsg_helmet("Luuke_TSG_Black", mat_tsg_b, mat_liner_blk, mat_strap_blk, mat_buckle, mat_vent, arm_obj=arm)

    # Export #1: Browsergame GLB (with BOTH helmets embedded so JS switches instantly!)
    print(f"[LuukeGen] Step 3: Exporting Browsergame GLB -> {OUT_GLB}")
    tsg_black.hide_render = True
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format='GLB',
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_skins=True,
        export_def_bones=False,
    )
    print(f"  GLB saved ({os.path.getsize(OUT_GLB)} bytes)")

    # Save blend snapshot so we can render previews/icons and export Teil-Mod FBXs cleanly
    blend_path = os.path.join(MOD_DIR, "luuke_master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    # ==============================================================================
    # Step 4: Render Visual Review Contact Sheet + 256x256 Shop Icons
    # ==============================================================================
    print("[LuukeGen] Step 4: Rendering visual review sheet & 256x256 RGBA shop icons...")
    _setup_studio_world_and_lights()
    tmp_dir = os.path.join(MOD_DIR, "preview_parts")
    os.makedirs(tmp_dir, exist_ok=True)

    # Contact sheet shots (white TSG visible, black hidden)
    tsg_white.hide_render = False
    tsg_black.hide_render = True
    _render_cam((-0.14, -0.58, 1.62), (0.0, -0.09, 1.59), 65, 512, 512, os.path.join(tmp_dir, "face_white.png"), False)
    _render_cam((0.0, -2.55, 0.95), (0.0, 0.0, 0.92), 50, 512, 512, os.path.join(tmp_dir, "full_front.png"), False)
    _render_cam((-2.35, -0.75, 0.96), (0.0, 0.0, 0.92), 50, 512, 512, os.path.join(tmp_dir, "full_side.png"), False)
    _render_cam((0.35, 2.35, 0.96), (0.0, 0.0, 0.92), 50, 512, 512, os.path.join(tmp_dir, "full_back.png"), False)
    # Black TSG close-up
    tsg_white.hide_render = True
    tsg_black.hide_render = False
    _render_cam((-0.24, -0.54, 1.67), (0.0, -0.06, 1.62), 58, 512, 512, os.path.join(tmp_dir, "face_black.png"), False)
    tsg_white.hide_render = False
    tsg_black.hide_render = True

    # Stitch 3x2 contact sheet
    sheet = Image.new("RGB", (1536, 1024), (24, 26, 30))
    dr = ImageDraw.Draw(sheet)
    panels = [
        ("face_white.png", 0, 0, "Portrait: Luuke + Glasses + Goatee + TSG White"),
        ("full_front.png", 512, 0, "Full Body Front (White V-Neck + Light-Grey Jeans)"),
        ("full_side.png", 1024, 0, "Full Body Side Profile"),
        ("full_back.png", 0, 512, "Full Body Rear (Black Belt + Loops + Jeans)"),
        ("face_black.png", 512, 512, "Portrait: TSG Evolution Matte Black"),
    ]
    for fn, ox, oy, label in panels:
        im = Image.open(os.path.join(tmp_dir, fn)).convert("RGB")
        sheet.paste(im, (ox, oy))
        dr.rectangle([ox, oy, ox + 512, oy + 26], fill=(16, 18, 22))
        dr.text((ox + 10, oy + 7), label, fill=(242, 200, 32))
    sheet.save(PREVIEW_SHEET)
    print(f"  Review contact sheet saved -> {PREVIEW_SHEET}")

    # Render crisp 256x256 RGBA transparent icons for all 8 BMX Streets Teil-Mods
    all_meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    def render_icon(item_name, show_names, cam_loc, look_at, lens=55):
        for o in all_meshes:
            o.hide_render = (o.name not in show_names)
        _render_cam(cam_loc, look_at, lens, 256, 256, os.path.join(ICON_DIR, f"{item_name}_Icon.png"), True)

    render_icon("Human_Hat_TSG_Evolution_White", {"Luuke_TSG_White"}, (-0.28, -0.45, 1.72), (0.0, -0.05, 1.61), 50)
    render_icon("Human_Hat_TSG_Evolution_Black", {"Luuke_TSG_Black"}, (-0.28, -0.45, 1.72), (0.0, -0.05, 1.61), 50)
    render_icon("Human_Eyewear_Luuke_Glasses_Black", {"Luuke_GlassesFrame", "Luuke_GlassesLenses"}, (-0.12, -0.34, 1.61), (0.0, -0.10, 1.59), 52)
    render_icon("Human_Bust_Luuke_Face_Unique", {"Luuke_Skin", "Luuke_Eyes", "Luuke_Eyebrows", "Luuke_Eyelashes", "Luuke_HairAndBeard"}, (-0.10, -0.52, 1.60), (0.0, -0.06, 1.57), 62)
    render_icon("Human_Body_Luuke_Athletic_Unique", {"Luuke_Skin"}, (0.0, -2.15, 0.90), (0.0, 0.0, 0.90), 48)
    render_icon("Human_Shirt_Luuke_VNeck_White", {"Luuke_TShirt"}, (0.0, -1.25, 1.18), (0.0, 0.0, 1.16), 50)
    render_icon("Human_Pants_Luuke_Jeans_Grey", {"Luuke_Jeans", "Luuke_Belt"}, (0.0, -1.65, 0.56), (0.0, 0.0, 0.54), 50)
    render_icon("Human_Shoes_Luuke_LowTop_Black", {"Luuke_Shoes", "Luuke_ShoeSole", "Luuke_ShoeFoxing", "Luuke_ShoeLaces"}, (-0.42, -0.56, 0.24), (0.0, -0.10, 0.05), 48)
    for o in all_meshes:
        o.hide_render = False
    tsg_black.hide_render = True

    # ==============================================================================
    # Step 5: Export 8 Official BMX Streets Teil-Mod FBXs (aligned to Skeleton.fbx!)
    # ==============================================================================
    print("[LuukeGen] Step 5: Exporting 8 BMX Streets Teil-Mod FBXs...")

    # First: Export the 3 RIGID HEAD-LOCAL Headgear FBXs (pivot = mixamorig:Head, NO skeleton/weights!)
    head_bone = arm.data.bones["Head"]
    head_pivot = arm.matrix_world @ head_bone.head_local
    print(f"  Head pivot in Luuke world coords: {tuple(round(v, 4) for v in head_pivot)}")

    # Single-material consolidation helpers for official BMX Streets SDK rules (max 1 material per Human_* item)
    def _ensure_uvmap(obj):
        mesh = obj.data
        uv = mesh.uv_layers.active
        if uv is None:
            uv = mesh.uv_layers.new(name="UVMap")
            mesh.uv_layers.active = uv
        uv.name = "UVMap"
        return uv

    def _set_uv_point(obj, u, v, only_mat_idx=None):
        uv = _ensure_uvmap(obj)
        for poly in obj.data.polygons:
            if only_mat_idx is not None and poly.material_index != only_mat_idx:
                continue
            for li in poly.loop_indices:
                uv.data[li].uv = (u, v)

    def _remap_uv_rect(obj, u0, u1, v0, v1, wrap_per_face=False):
        uv = _ensure_uvmap(obj)
        if wrap_per_face:
            for poly in obj.data.polygons:
                lis = poly.loop_indices
                if not lis:
                    continue
                mean_u = sum(uv.data[li].uv[0] for li in lis) / len(lis)
                mean_v = sum(uv.data[li].uv[1] for li in lis) / len(lis)
                du = math.floor(mean_u)
                dv = math.floor(mean_v)
                for li in lis:
                    lu = max(0.0, min(1.0, uv.data[li].uv[0] - du))
                    lv = max(0.0, min(1.0, uv.data[li].uv[1] - dv))
                    uv.data[li].uv = (u0 + lu * (u1 - u0), v0 + lv * (v1 - v0))
        else:
            for d in uv.data:
                lu = max(0.0, min(1.0, d.uv[0]))
                lv = max(0.0, min(1.0, d.uv[1]))
                d.uv = (u0 + lu * (u1 - u0), v0 + lv * (v1 - v0))

    def _collapse_to_single_material(obj, single_mat_name):
        _ensure_uvmap(obj)
        mat = bpy.data.materials.get(single_mat_name) or bpy.data.materials.new(name=single_mat_name)
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        for poly in obj.data.polygons:
            poly.material_index = 0

    def export_rigid_headgear(item_name, objs, uv_remap_fn=None, single_mat_name=None):
        bpy.ops.wm.open_mainfile(filepath=blend_path)
        copies = []
        for nm in objs:
            src = bpy.data.objects[nm]
            dup = src.copy()
            dup.data = src.data.copy()
            bpy.context.collection.objects.link(dup)
            dup.parent = None
            dup.modifiers.clear()
            dup.vertex_groups.clear()
            # Bake current world transform & translate so origin (0,0,0) IS the Head bone pivot!
            mat = Matrix.Translation(-head_pivot) @ src.matrix_world
            dup.data.transform(mat)
            dup.matrix_world = Matrix.Identity(4)
            dup.hide_render = False
            dup.hide_viewport = False
            _ensure_uvmap(dup)
            if uv_remap_fn is not None:
                uv_remap_fn(nm, dup)
            copies.append(dup)
        bpy.ops.object.select_all(action='DESELECT')
        for c in copies:
            c.select_set(True)
        bpy.context.view_layer.objects.active = copies[0]
        if len(copies) > 1:
            bpy.ops.object.join()
        joined = bpy.context.view_layer.objects.active
        joined.name = item_name
        joined.data.name = item_name
        if single_mat_name:
            _collapse_to_single_material(joined, single_mat_name)
        out_fbx = os.path.join(FBX_DIR, f"{item_name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=out_fbx,
            use_selection=True,
            object_types={'MESH'},
            bake_space_transform=False,
            add_leaf_bones=False,
            use_armature_deform_only=True,
            axis_forward='-Z',
            axis_up='Y',
            path_mode='AUTO',
        )
        print(f"  exported rigid headgear: {item_name}.fbx ({os.path.getsize(out_fbx)} bytes, mats={len(joined.data.materials)})")

    def _remap_tsg_uv(_nm, obj):
        # Keep mat_idx 0 (outer shell + TSG logo, v in [0.28..0.98]) untouched; map swatches in bottom strip
        _set_uv_point(obj, 0.125, 0.11, only_mat_idx=1)  # liner foam
        _set_uv_point(obj, 0.375, 0.11, only_mat_idx=2)  # chin straps
        _set_uv_point(obj, 0.625, 0.11, only_mat_idx=3)  # buckle
        _set_uv_point(obj, 0.875, 0.11, only_mat_idx=4)  # vents

    def _remap_glasses_uv(_nm, obj):
        _set_uv_point(obj, 0.5, 0.5)

    export_rigid_headgear("Human_Hat_TSG_Evolution_White", ["Luuke_TSG_White"], _remap_tsg_uv, "Luuke_TSG_White_Atlas")
    export_rigid_headgear("Human_Hat_TSG_Evolution_Black", ["Luuke_TSG_Black"], _remap_tsg_uv, "Luuke_TSG_Black_Atlas")
    # Omit opaque lens quads in BMX Streets because MG_Clothing is opaque; keep thin dark rims so eyes stay clear
    export_rigid_headgear("Human_Eyewear_Luuke_Glasses_Black", ["Luuke_GlassesFrame"], _remap_glasses_uv, "Luuke_Glasses_Atlas")

    # Second: Skinned T-pose Teil-Mod FBXs retargeted cleanly onto official SDK Skeleton.fbx!
    def pose_luuke_to_sdk_tpose(l_arm, sdk_arm):
        bpy.context.view_layer.objects.active = l_arm
        bpy.ops.object.mode_set(mode='POSE')
        # Align key limb directions from Luuke A-pose to exact Skeleton.fbx T-pose!
        align_pairs = [
            ("LeftArm", "LeftForeArm", "mixamorig:LeftArm", "mixamorig:LeftForeArm"),
            ("LeftForeArm", "LeftHand", "mixamorig:LeftForeArm", "mixamorig:LeftHand"),
            ("RightArm", "RightForeArm", "mixamorig:RightArm", "mixamorig:RightForeArm"),
            ("RightForeArm", "RightHand", "mixamorig:RightForeArm", "mixamorig:RightHand"),
            ("LeftUpLeg", "LeftLeg", "mixamorig:LeftUpLeg", "mixamorig:LeftLeg"),
            ("LeftLeg", "LeftFoot", "mixamorig:LeftLeg", "mixamorig:LeftFoot"),
            ("RightUpLeg", "RightLeg", "mixamorig:RightUpLeg", "mixamorig:RightLeg"),
            ("RightLeg", "RightFoot", "mixamorig:RightLeg", "mixamorig:RightFoot"),
        ]
        for l_b0, l_b1, s_b0, s_b1 in align_pairs:
            bpy.context.view_layer.update()
            pb = l_arm.pose.bones[l_b0]
            pb_c = l_arm.pose.bones[l_b1]
            cur_dir = ((l_arm.matrix_world @ pb_c.head) - (l_arm.matrix_world @ pb.head)).normalized()
            sb0 = sdk_arm.data.bones[s_b0]
            sb1 = sdk_arm.data.bones[s_b1]
            tgt_dir = ((sdk_arm.matrix_world @ sb1.head_local) - (sdk_arm.matrix_world @ sb0.head_local)).normalized()
            rot_w = cur_dir.rotation_difference(tgt_dir)
            bone_m_w = l_arm.matrix_world @ pb.matrix
            new_m_w = Matrix.Translation(bone_m_w.translation) @ rot_w.to_matrix().to_4x4() @ bone_m_w.to_3x3().to_4x4()
            pb.matrix = l_arm.matrix_world.inverted() @ new_m_w
            bpy.context.view_layer.update()
        bpy.ops.object.mode_set(mode='OBJECT')

    def export_skinned_part(item_name, src_names, z_clip=None, keep_above=True, uv_remap_fn=None, single_mat_name=None):
        bpy.ops.wm.open_mainfile(filepath=blend_path)
        l_arm = bpy.data.objects["StreetRiderArmature"]
        bpy.ops.import_scene.fbx(filepath=SDK_SKELETON_FBX)
        sdk_arm = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o != l_arm][0]
        # Remove Skeleton.fbx's tiny Root_Node cube mesh
        for o in list(bpy.data.objects):
            if o.type == 'MESH' and o.parent == sdk_arm:
                bpy.data.objects.remove(o, do_unlink=True)

        pose_luuke_to_sdk_tpose(l_arm, sdk_arm)

        # Compute hip offset & uniform height scale to match Skeleton.fbx (Hips Z = 0.9521)
        l_hips_z = (l_arm.matrix_world @ l_arm.pose.bones["Hips"].head).z
        s_hips_z = (sdk_arm.matrix_world @ sdk_arm.data.bones["mixamorig:Hips"].head_local).z
        z_shift = s_hips_z - l_hips_z

        baked = []
        depsgraph = bpy.context.evaluated_depsgraph_get()
        for nm in src_names:
            src = bpy.data.objects[nm]
            ev = src.evaluated_get(depsgraph)
            me = bpy.data.meshes.new_from_object(ev)
            me.transform(Matrix.Translation((0.0, 0.0, z_shift)) @ src.matrix_world)
            dup = bpy.data.objects.new(nm + "_Skinned", me)
            bpy.context.collection.objects.link(dup)
            # Copy exact vertex group weights and rename to mixamorig:*
            for vg_src in src.vertex_groups:
                tgt_name = vg_src.name if vg_src.name.startswith("mixamorig:") else f"mixamorig:{vg_src.name}"
                if tgt_name in sdk_arm.data.bones:
                    vg_dst = dup.vertex_groups.new(name=tgt_name)
                    for v in src.data.vertices:
                        try:
                            w = vg_src.weight(v.index)
                            if w > 1e-4:
                                vg_dst.add([v.index], w, 'REPLACE')
                        except RuntimeError:
                            pass
            # Optional clean neck split for Body vs Bust
            if z_clip is not None and nm == "Luuke_Skin":
                bm = bmesh.new()
                bm.from_mesh(dup.data)
                to_del = [v for v in bm.verts if (v.co.z < z_clip if keep_above else v.co.z >= z_clip)]
                if to_del:
                    bmesh.ops.delete(bm, geom=to_del, context='VERTS')
                bm.to_mesh(dup.data)
                bm.free()
            _ensure_uvmap(dup)
            if uv_remap_fn is not None:
                uv_remap_fn(nm, dup)
            dup.parent = sdk_arm
            amod = dup.modifiers.new("Armature", 'ARMATURE')
            amod.object = sdk_arm
            dup.hide_render = False
            dup.hide_viewport = False
            baked.append(dup)

        bpy.ops.object.select_all(action='DESELECT')
        for b in baked:
            b.select_set(True)
        bpy.context.view_layer.objects.active = baked[0]
        if len(baked) > 1:
            bpy.ops.object.join()
        joined = bpy.context.view_layer.objects.active
        joined.name = item_name
        joined.data.name = item_name
        if single_mat_name:
            _collapse_to_single_material(joined, single_mat_name)

        # Export joined skinned mesh + Character_Reference skeleton
        bpy.ops.object.select_all(action='DESELECT')
        sdk_arm.select_set(True)
        joined.select_set(True)
        bpy.context.view_layer.objects.active = sdk_arm
        out_fbx = os.path.join(FBX_DIR, f"{item_name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=out_fbx,
            use_selection=True,
            object_types={'ARMATURE', 'MESH'},
            bake_space_transform=False,
            add_leaf_bones=False,
            use_armature_deform_only=False,
            axis_forward='-Z',
            axis_up='Y',
            path_mode='AUTO',
        )
        print(f"  exported skinned part: {item_name}.fbx ({os.path.getsize(out_fbx)} bytes, mats={len(joined.data.materials)})")

    def _remap_bust_uv(nm, obj):
        if nm == "Luuke_Skin":
            _remap_uv_rect(obj, 0.00, 0.75, 0.00, 1.00)
        elif nm == "Luuke_Eyes":
            _remap_uv_rect(obj, 0.75, 1.00, 0.50, 1.00)
        else:
            _set_uv_point(obj, 0.875, 0.25)

    def _remap_pants_uv(nm, obj):
        if nm == "Luuke_Jeans":
            _remap_uv_rect(obj, 0.00, 1.00, 0.22, 0.98, wrap_per_face=True)
        elif nm == "Luuke_Belt":
            _set_uv_point(obj, 0.21, 0.10, only_mat_idx=0)  # black leather belt
            _set_uv_point(obj, 0.56, 0.10, only_mat_idx=1)  # brushed silver buckle
            _set_uv_point(obj, 0.85, 0.10, only_mat_idx=2)  # grey denim loops

    def _remap_shoes_uv(nm, obj):
        if nm == "Luuke_Shoes":
            _remap_uv_rect(obj, 0.00, 1.00, 0.22, 0.98, wrap_per_face=True)
        elif nm == "Luuke_ShoeSole":
            _set_uv_point(obj, 0.16, 0.10)
        elif nm == "Luuke_ShoeFoxing":
            _set_uv_point(obj, 0.50, 0.10)
        elif nm == "Luuke_ShoeLaces":
            _set_uv_point(obj, 0.83, 0.10)

    export_skinned_part("Human_Body_Luuke_Athletic_Unique", ["Luuke_Skin"], z_clip=1.455, keep_above=False)
    export_skinned_part("Human_Bust_Luuke_Face_Unique", ["Luuke_Skin", "Luuke_Eyes", "Luuke_Eyebrows", "Luuke_Eyelashes", "Luuke_HairAndBeard"], z_clip=1.445, keep_above=True, uv_remap_fn=_remap_bust_uv, single_mat_name="Luuke_Bust_Atlas")
    export_skinned_part("Human_Shirt_Luuke_VNeck_White", ["Luuke_TShirt"])
    export_skinned_part("Human_Pants_Luuke_Jeans_Grey", ["Luuke_Jeans", "Luuke_Belt"], uv_remap_fn=_remap_pants_uv, single_mat_name="Luuke_Pants_Atlas")
    export_skinned_part("Human_Shoes_Luuke_LowTop_Black", ["Luuke_Shoes", "Luuke_ShoeSole", "Luuke_ShoeFoxing", "Luuke_ShoeLaces"], uv_remap_fn=_remap_shoes_uv, single_mat_name="Luuke_Shoes_Atlas")

    print("[LuukeGen] DONE! All GLB, 8 FBXs, 8 Icons, and preview_luuke_sheet.png generated!")


if __name__ == "__main__":
    main()
