"""Generate Character 'Chad' (Chad Kerley reference) for BOTH:
  1. Browsergame GLB: play/assets/chad_rider.glb (52-bone Mixamo rig, embedded PBR textures)
  2. Official BMX Streets Teil-Mod FBXs (6 items matching MashBox SDK ContentValidationRules.asset):
     - Human_Body_Chad_Athletic_Unique.fbx    (skinned to Skeleton.fbx T-pose, warm tan + silver wristwatch)
     - Human_Bust_Chad_Face_Unique.fbx        (skinned to Skeleton.fbx T-pose, dark eyes, goatee, nape hair, ear studs)
     - Human_Hat_Chad_Beanie_Black.fbx        (rigid head-local, 36-rib cuffed black beanie + woven left tag)
     - Human_Shirt_Chad_NikeSB_White.fbx      (skinned to Skeleton.fbx T-pose, un-mirrored 4-layer NIKE SB tee)
     - Human_Pants_Chad_Woodland_Camo.fbx       (skinned to Skeleton.fbx T-pose, relaxed asymmetric woodland camo)
     - Human_Shoes_Chad_NikeSB_Black.fbx        (skinned to Skeleton.fbx T-pose, black suede + white cupsole + gold Swooshes)
  3. 256x256 transparent RGBA shop icons + 3x2 visual review contact sheet (preview_chad_sheet.png).

Run:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python tools/generate_chad_character.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_GLB = os.path.join(ROOT_DIR, "play", "assets", "street_rider.glb")
LUUKE_EXTRACTED = os.path.join(ROOT_DIR, "mods", "luuke-character", "extracted")
SDK_SKELETON_FBX = r"C:\Users\roese\Documents\Modding\MashBoxMapsProject\Library\PackageCache\com.mg.mashbox.sdk@b563ae72dc\Runtime\Characters\Human\Skeleton.fbx"

OUT_GLB = os.path.join(ROOT_DIR, "play", "assets", "chad_rider.glb")
MOD_DIR = os.path.join(ROOT_DIR, "mods", "chad-character")
TEX_DIR = os.path.join(MOD_DIR, "textures")
FBX_DIR = os.path.join(MOD_DIR, "fbx")
ICON_DIR = os.path.join(MOD_DIR, "icons")
PREVIEW_PARTS = os.path.join(MOD_DIR, "preview_parts")
PREVIEW_SHEET = os.path.join(MOD_DIR, "preview_chad_sheet.png")

for d in (TEX_DIR, FBX_DIR, ICON_DIR, PREVIEW_PARTS):
    os.makedirs(d, exist_ok=True)


# ==============================================================================
# 1. PROCEDURAL PBR TEXTURES & 2x SUPERSAMPLED GRAPHICS
# ==============================================================================

def _load_bold_font(size: int):
    for p in (
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbi.ttf",
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _shear_and_paste(canvas: Image.Image, layer: Image.Image, shear: float = -0.22):
    w, h = layer.size
    # Affine transform: x' = x + shear * (y - h/2)
    sheared = layer.transform(
        (w, h),
        Image.Transform.AFFINE,
        (1.0, -shear, shear * h * 0.5, 0.0, 1.0, 0.0),
        resample=Image.Resampling.BICUBIC,
    )
    canvas.alpha_composite(sheared)


def _draw_nike_swoosh_poly(cx: float, cy: float, width: float, height: float):
    """Smooth classic Nike Swoosh polygon pointing up-right."""
    # Normalized control points in [-0.5..0.5]
    upper = [
        (-0.33, -0.02), (-0.42, 0.14), (-0.42, 0.28), (-0.31, 0.36),
        (-0.14, 0.33), (0.08, 0.21), (0.34, 0.04), (0.50, -0.10),
    ]
    lower = [
        (0.50, -0.10), (0.31, -0.01), (0.04, 0.11), (-0.18, 0.17),
        (-0.30, 0.15), (-0.34, 0.08), (-0.33, -0.02),
    ]
    return [(cx + px * width, cy + py * height) for px, py in (upper + lower)]


def _draw_nike_sb_layer(size: int, color_rgba, ox: int, oy: int, scale: float, include_sb: bool = True) -> Image.Image:
    """Render one crisp italic 'NIKE' + Swoosh (+ optional bold 'SB') layer on transparent RGBA."""
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    txt_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dr = ImageDraw.Draw(txt_layer)

    nike_font = _load_bold_font(int(172 * scale))
    text = "NIKE"
    bbox = dr.textbbox((0, 0), text, font=nike_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = ox - tw * 0.56
    ty = oy - th * 0.90
    dr.text((tx, ty), text, font=nike_font, fill=color_rgba)

    if include_sb:
        sb_font = _load_bold_font(int(108 * scale))
        dr.text((ox + int(56 * scale), oy + int(22 * scale)), "SB", font=sb_font, fill=color_rgba)

    _shear_and_paste(layer, txt_layer, shear=-0.26)

    # Draw sweeping Swoosh underneath NIKE overlapping bottom slightly (matches reference tee!)
    sw_dr = ImageDraw.Draw(layer)
    poly = _draw_nike_swoosh_poly(
        cx=ox + 18 * scale,
        cy=oy + 42 * scale,
        width=520 * scale,
        height=230 * scale,
    )
    sw_dr.polygon(poly, fill=color_rgba)
    return layer


def _generate_tileable_noise(h: int, w: int, seed: int, freq_x: int, freq_y: int) -> np.ndarray:
    """Seamless periodic smooth noise in [0, 1] using bilinearly upsampled wrapped grid."""
    rng = np.random.default_rng(seed)
    grid = rng.random((freq_y, freq_x), dtype=np.float32)
    # Periodic FFT-friendly smooth upsample via PIL after tiling 3x3
    tiled = np.tile(grid, (3, 3))
    im = Image.fromarray((tiled * 255.0).astype(np.uint8), mode="L")
    im = im.resize((w * 3, h * 3), Image.Resampling.BICUBIC)
    arr = np.array(im, dtype=np.float32)[h:2 * h, w:2 * w] / 255.0
    return arr


def generate_chad_textures():
    paths = {}

    # 1. Warm medium-tan / caramel-bronze athletic skin + clean cheeks + dark-brown chin goatee
    src_skin = os.path.join(LUUKE_EXTRACTED, "StreetRider_skin.png")
    skin_arr = np.array(Image.open(src_skin).convert("RGB"), dtype=np.float32)
    h, w, _ = skin_arr.shape
    clean_patch = skin_arr[200:450, 120:380]
    clean_mean = clean_patch.mean(axis=(0, 1))
    # Shift toward Chad Kerley's warm golden-tan / caramel-bronze complexion
    tan_gain = np.array([0.87, 0.78, 0.66], dtype=np.float32)
    lum = skin_arr.mean(axis=-1)
    yy, xx = np.mgrid[0:h, 0:w]
    beard_zone = (xx > 800) & (xx < 1015) & (yy > 380) & (yy < 650)
    nape_zone = (xx > 720) & (yy > 880)
    dark_mask = np.clip((clean_mean.mean() - 12.0 - lum) / 46.0, 0.0, 1.0)

    skin_tan = skin_arr * tan_gain
    target_skin = clean_mean * tan_gain
    # Subtle short dark-brown chin goatee & thin soul-patch (clean cheeks, centered at y=528.7)
    rng_b = np.random.default_rng(7711)
    beard_col = np.array([38.0, 29.0, 22.0], dtype=np.float32)
    hair_grain = rng_b.uniform(0.0, 1.0, (h, w)).astype(np.float32)
    hair_strand = (hair_grain > 0.25).astype(np.float32) * rng_b.uniform(0.65, 1.0, (h, w)).astype(np.float32)
    face_cy = 528.7
    in_soul = ((xx - 936.0) / 8.0) ** 2 + ((yy - face_cy) / 14.0) ** 2 <= 1.0
    in_goatee = ((xx - 965.0) / 21.0) ** 2 + ((yy - face_cy) / 30.0) ** 2 <= 1.0
    in_stache = ((xx - 903.0) / 6.0) ** 2 + ((yy - face_cy) / 26.0) ** 2 <= 1.0
    soul_m = np.array(Image.fromarray((in_soul.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    goatee_m = np.array(Image.fromarray((in_goatee.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), dtype=np.float32) / 255.0
    stache_m = np.array(Image.fromarray((in_stache.astype(np.float32) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    keep_hair = np.clip(0.82 * goatee_m + 0.65 * soul_m + 0.20 * stache_m, 0.0, 1.0) * (0.45 + 0.55 * hair_strand)

    out_skin = skin_tan.copy()
    bm = beard_zone.astype(np.float32) * dark_mask
    for c in range(3):
        clean_v = skin_tan[..., c] * (1.0 - bm * 0.92) + target_skin[c] * (bm * 0.92)
        out_skin[..., c] = clean_v * (1.0 - keep_hair * 0.72) + (beard_col[c] + hair_grain * 10.0) * (keep_hair * 0.72)
    # Dark espresso-brown nape hairline
    nm = nape_zone.astype(np.float32) * dark_mask
    for c in range(3):
        out_skin[..., c] = out_skin[..., c] * (1.0 - nm * 0.80) + (beard_col[c] * 0.88) * (nm * 0.80)

    p_skin = os.path.join(TEX_DIR, "chad_skin_albedo.png")
    Image.fromarray(np.clip(out_skin, 0, 255).astype(np.uint8), "RGB").save(p_skin)
    paths["skin"] = p_skin

    # Dark espresso-brown eyes
    eye_src = Image.open(os.path.join(LUUKE_EXTRACTED, "StreetRider_eye.png")).convert("RGB")
    e_arr = np.array(eye_src, dtype=np.float32)
    e_lum = e_arr.mean(axis=-1)
    # Darken iris pixels into rich warm espresso brown (less glare under strong sunlight)
    iris_m = ((e_lum < 185.0) & (e_lum > 18.0)).astype(np.float32)[..., None]
    e_dark = e_arr * (1.0 - iris_m * 0.78) + np.array([28.0, 18.0, 11.0])[None, None, :] * (iris_m * 0.78)
    p_eye = os.path.join(TEX_DIR, "chad_eye_albedo.png")
    Image.fromarray(np.clip(e_dark, 0, 255).astype(np.uint8), "RGB").save(p_eye)
    paths["eye"] = p_eye

    # Body atlas (512x512): skin U in [0.00..0.85], brushed silver watch swatch U in [0.85..1.00]
    body_atlas = Image.new("RGB", (512, 512), (200, 204, 210))
    body_skin_r = Image.open(p_skin).convert("RGB").resize((435, 512), Image.Resampling.LANCZOS)
    body_atlas.paste(body_skin_r, (0, 0))
    rng_w = np.random.default_rng(101)
    # Brushed steel grain in right strip
    sw_w = np.full((512, 77, 3), [198.0, 202.0, 208.0], dtype=np.float32) + rng_w.normal(0.0, 6.0, (512, 1, 1))
    sw_w[320:, :, :] = np.array([34.0, 38.0, 44.0], dtype=np.float32)  # dark watch face dial swatch
    body_atlas.paste(Image.fromarray(np.clip(sw_w, 0, 255).astype(np.uint8), "RGB"), (435, 0))
    p_body_atlas = os.path.join(TEX_DIR, "chad_body_atlas.png")
    body_atlas.save(p_body_atlas)
    paths["body_atlas"] = p_body_atlas

    # Bust atlas (1024x1024): skin [0..0.75, 0..1], eyes [0.75..1, 0.5..1], hair/brows [0.75..1, 0.25..0.5], ear studs [0.75..1, 0..0.25]
    bust_atlas = Image.new("RGB", (1024, 1024), (36, 26, 20))
    bust_atlas.paste(Image.open(p_skin).convert("RGB").resize((768, 1024), Image.Resampling.LANCZOS), (0, 0))
    bust_atlas.paste(Image.open(p_eye).convert("RGB").resize((256, 512), Image.Resampling.LANCZOS), (768, 0))
    rng_h = np.random.default_rng(88)
    hair_sw = np.full((256, 256, 3), [34.0, 25.0, 19.0], dtype=np.float32) + rng_h.normal(0.0, 4.5, (256, 256, 1))
    bust_atlas.paste(Image.fromarray(np.clip(hair_sw, 0, 255).astype(np.uint8), "RGB"), (768, 512))
    stud_sw = np.full((256, 256, 3), [228.0, 230.0, 236.0], dtype=np.float32) + rng_h.normal(0.0, 3.0, (256, 256, 1))
    bust_atlas.paste(Image.fromarray(np.clip(stud_sw, 0, 255).astype(np.uint8), "RGB"), (768, 768))
    p_bust_atlas = os.path.join(TEX_DIR, "chad_bust_atlas.png")
    bust_atlas.save(p_bust_atlas)
    paths["bust_atlas"] = p_bust_atlas

    # 2. Black Ribbed-Knit Beanie Albedo + Normal Map + Single-Material Atlas (rich matte jet-black knit!)
    bh, bw = 1024, 1024
    rng_bn = np.random.default_rng(202)
    byy, bxx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    # 48 fine vertical knit ribs + subtle horizontal purl stitches
    rib = 0.5 + 0.5 * np.sin((bxx / bw) * 48.0 * 2.0 * math.pi)
    stitch = 0.5 + 0.5 * np.sin((byy / bh) * 210.0 * 2.0 * math.pi + rib * 1.2)
    fuzz = rng_bn.normal(0.0, 2.2, (bh, bw)).astype(np.float32)
    knit_lum = 10.5 + 7.0 * (rib ** 1.2) + 2.5 * stitch + fuzz
    beanie_rgb = np.stack([knit_lum * 0.98, knit_lum * 0.99, knit_lum * 1.03], axis=-1)
    p_beanie_alb = os.path.join(TEX_DIR, "chad_beanie_albedo.png")
    Image.fromarray(np.clip(beanie_rgb, 0, 255).astype(np.uint8), "RGB").save(p_beanie_alb)
    paths["beanie_alb"] = p_beanie_alb

    # Beanie atlas: top 80% matte black knit wool, bottom strip y=820..1024 woven off-white/grey tag swatch
    beanie_atlas = Image.fromarray(np.clip(beanie_rgb, 0, 255).astype(np.uint8), "RGB").resize((1024, 1024))
    bdr = ImageDraw.Draw(beanie_atlas)
    bdr.rectangle([0, 820, 1023, 1023], fill=(214, 212, 206))
    bdr.rectangle([180, 875, 840, 912], fill=(42, 44, 48))
    bdr.rectangle([280, 932, 740, 956], fill=(95, 97, 102))
    p_beanie_atlas = os.path.join(TEX_DIR, "chad_beanie_atlas.png")
    beanie_atlas.save(p_beanie_atlas)
    paths["beanie_atlas"] = p_beanie_atlas

    # Fine ribbed knit tangent-space normal map (512x512)
    nh, nw = 512, 512
    nyy, nxx = np.mgrid[0:nh, 0:nw].astype(np.float32)
    h_field = 0.65 * np.sin((nxx / nw) * 48.0 * 2.0 * math.pi) + 0.35 * np.sin((nyy / nh) * 160.0 * 2.0 * math.pi)
    dx = np.roll(h_field, -1, axis=1) - np.roll(h_field, 1, axis=1)
    dy = np.roll(h_field, -1, axis=0) - np.roll(h_field, 1, axis=0)
    nz = np.ones_like(dx) * 1.85
    nlen = np.sqrt(dx * dx + dy * dy + nz * nz)
    nrm_rgb = np.stack([(-dx / nlen * 0.5 + 0.5), (dy / nlen * 0.5 + 0.5), (nz / nlen * 0.5 + 0.5)], axis=-1)
    p_beanie_nrm = os.path.join(TEX_DIR, "chad_beanie_nrm.png")
    Image.fromarray(np.clip(nrm_rgb * 255.0, 0, 255).astype(np.uint8), "RGB").save(p_beanie_nrm)
    paths["beanie_nrm"] = p_beanie_nrm

    # 3. Crisp White Cotton Crew-Neck Tee + 4-Layer Cascading 'NIKE SB' Graphic (1024x1024, 2x supersampled!)
    c_alb = np.array(Image.open(os.path.join(LUUKE_EXTRACTED, "cotton_alb.png")).convert("RGB").resize((1024, 1024)), dtype=np.float32)
    c_lum = c_alb.mean(axis=-1, keepdims=True)
    c_detail = np.clip((c_lum / max(1.0, c_lum.mean())), 0.90, 1.06)
    shirt_base = np.clip(np.array([242.0, 241.0, 237.0], dtype=np.float32)[None, None, :] * c_detail, 0, 255).astype(np.uint8)
    shirt_img = Image.fromarray(shirt_base, "RGB").convert("RGBA")

    # 2x supersample graphic canvas matching left half U in [0.04..0.48] -> X in [41..491] -> center X=266 (532 @ 2x)
    gsize = 2048
    gfx = Image.new("RGBA", (gsize, gsize), (0, 0, 0, 0))
    # Larger, centered 4-layer descending diagonal cascade spanning chest & upper stomach!
    layers = [
        # (color_rgba, ox, oy, scale, include_sb)
        ((64, 68, 62, 255),   492, 510, 0.94, False),  # back-top dark charcoal
        ((134, 146, 62, 255), 504, 635, 0.96, False),  # olive moss
        ((194, 212, 42, 255), 516, 760, 0.99, True),   # chartreuse
        ((244, 240, 38, 255), 528, 885, 1.02, True),   # neon volt yellow hero + SB
    ]
    for col, ox, oy, sc, inc_sb in layers:
        gfx.alpha_composite(_draw_nike_sb_layer(gsize, col, ox, oy, sc, inc_sb))

    gfx_1k = gfx.resize((1024, 1024), Image.Resampling.LANCZOS)
    # Clamp graphic strictly inside left half [42..492] so ZERO bleed into white back/sleeves!
    mask = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(mask).rectangle([42, 120, 492, 920], fill=255)
    shirt_img.paste(gfx_1k, (0, 0), Image.composite(gfx_1k.split()[3], Image.new("L", (1024, 1024), 0), mask))
    p_shirt = os.path.join(TEX_DIR, "chad_shirt_albedo.png")
    shirt_img.convert("RGB").save(p_shirt)
    paths["shirt_alb"] = p_shirt
    paths["shirt_nrm"] = os.path.join(LUUKE_EXTRACTED, "cotton_nrm.png")

    # 4. Seamless 4-Color US Woodland Camo Twill (1024x1024)
    ch, cw = 1024, 1024
    # Layered organic blob fields using seamless periodic noise
    n_base = 0.62 * _generate_tileable_noise(ch, cw, 301, 6, 8) + 0.38 * _generate_tileable_noise(ch, cw, 302, 13, 17)
    n_brown = 0.60 * _generate_tileable_noise(ch, cw, 303, 7, 9) + 0.40 * _generate_tileable_noise(ch, cw, 304, 14, 18)
    n_black = 0.58 * _generate_tileable_noise(ch, cw, 305, 8, 11) + 0.42 * _generate_tileable_noise(ch, cw, 306, 17, 21)

    c_olive = np.array([69.0, 77.0, 50.0], dtype=np.float32)    # #454D32
    c_green = np.array([45.0, 56.0, 34.0], dtype=np.float32)    # #2D3822
    c_brown = np.array([77.0, 59.0, 38.0], dtype=np.float32)    # #4D3B26
    c_black = np.array([29.0, 31.0, 28.0], dtype=np.float32)    # #1D1F1C

    camo = np.broadcast_to(c_olive, (ch, cw, 3)).copy()
    m_green = (n_base > 0.46)
    m_brown = (n_brown > 0.54)
    m_black = (n_black > 0.63)
    camo[m_green] = c_green
    camo[m_brown] = c_brown
    camo[m_black] = c_black
    # Soft anti-aliased edge feel
    camo_im = Image.fromarray(camo.astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.8))
    camo = np.array(camo_im, dtype=np.float32)
    # Blend subtle authentic twill fabric weave from extracted denim_alb
    d_alb = np.array(Image.open(os.path.join(LUUKE_EXTRACTED, "denim_alb.png")).convert("RGB").resize((cw, ch)), dtype=np.float32)
    d_lum = d_alb.mean(axis=-1, keepdims=True)
    d_detail = np.clip((d_lum / max(1.0, d_lum.mean())), 0.78, 1.18)
    camo = np.clip(camo * d_detail, 0, 255).astype(np.uint8)
    p_pants = os.path.join(TEX_DIR, "chad_pants_albedo.png")
    Image.fromarray(camo, "RGB").save(p_pants)
    paths["pants_alb"] = p_pants
    paths["pants_nrm"] = os.path.join(LUUKE_EXTRACTED, "denim_nrm.png")

    # 5. Matte Black Suede Skate Shoes + Crisp White Cupsole + Antique-Gold Swoosh Atlas (512x512)
    sh_alb = np.array(Image.open(os.path.join(LUUKE_EXTRACTED, "shoe_alb.png")).convert("RGB"), dtype=np.float32)
    sh_lum = sh_alb.mean(axis=-1, keepdims=True)
    sh_detail = np.clip((sh_lum / max(1.0, sh_lum.mean())), 0.74, 1.24)
    shoe_rgb = np.clip(np.array([25.0, 26.0, 29.0], dtype=np.float32)[None, None, :] * sh_detail, 0, 255).astype(np.uint8)
    p_shoe = os.path.join(TEX_DIR, "chad_shoes_albedo.png")
    Image.fromarray(shoe_rgb, "RGB").save(p_shoe)
    paths["shoe_alb"] = p_shoe
    paths["shoe_nrm"] = os.path.join(LUUKE_EXTRACTED, "shoe_nrm.png")

    # Single-material shoes atlas: upper y=0..388 (v in [0.24..1.00]), bottom strip y=388..512 (v in [0.00..0.24])
    shoes_atlas = Image.new("RGB", (512, 512), (25, 26, 29))
    shoes_atlas.paste(Image.open(p_shoe).convert("RGB").resize((512, 388), Image.Resampling.LANCZOS), (0, 0))
    sdr = ImageDraw.Draw(shoes_atlas)
    sdr.rectangle([0, 388, 127, 511], fill=(20, 21, 23))       # dark rubber outsole, center (0.125, 0.12)
    sdr.rectangle([128, 388, 255, 511], fill=(242, 241, 236))  # crisp bright white cupsole foxing, center (0.375, 0.12)
    sdr.rectangle([256, 388, 383, 511], fill=(18, 19, 22))     # matte black laces, center (0.625, 0.12)
    sdr.rectangle([384, 388, 511, 511], fill=(208, 174, 82))   # metallic antique-gold Swoosh, center (0.875, 0.12)
    p_shoes_atlas = os.path.join(TEX_DIR, "chad_shoes_atlas.png")
    shoes_atlas.save(p_shoes_atlas)
    paths["shoes_atlas"] = p_shoes_atlas

    return paths


# ==============================================================================
# 2. MATERIAL & SKINNING HELPERS
# ==============================================================================

def _make_pbr_mat(name, base_color=(0.8, 0.8, 0.8, 1.0), alb_path=None, nrm_path=None,
                  roughness=0.65, metallic=0.0, nrm_strength=0.65, sheen=0.0):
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
    obj.parent = arm_obj
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    vg.add([v.index for v in obj.data.vertices], 1.0, 'REPLACE')
    mod = obj.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm_obj


def _ensure_uvmap(obj):
    uv = obj.data.uv_layers.active
    if uv is None:
        uv = obj.data.uv_layers.new(name="UVMap")
        obj.data.uv_layers.active = uv
    uv.name = "UVMap"
    return uv


# ==============================================================================
# 3. CHAD 3D GEOMETRY SCULPTING (BEANIE, TEE UVs, CAMO PANTS, SWOOSH, WATCH, STUDS)
# ==============================================================================

def _build_ribbed_beanie(beanie_mat, tag_mat, arm_obj):
    """Black ribbed-knit cuffed beanie tilted ~7 deg back + woven left tag on cuff (+X)."""
    pivot = Vector((0.0, -0.050, 1.616))
    tilt = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(-7.5), 4, 'X') @ Matrix.Translation(-pivot)

    cx, cy, cz = 0.0, -0.050, 1.622
    rx, ry, rz = 0.088, 0.109, 0.106  # snug matte ribbed knit beanie hugging skull & upper ears
    n_u, n_v = 72, 22
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def rib_bump(ang):
        return 0.0010 * math.sin(ang * 48.0)

    # Outer dome shell (from rim z_elev=-0.02 up to crown)
    grid = []
    for iv in range(n_v + 1):
        fv = iv / n_v
        elev = -0.03 + fv * (math.pi * 0.5 + 0.03)
        ce, se = math.cos(elev), math.sin(elev)
        row = []
        for iu in range(n_u):
            ang = (iu / n_u) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            rb = rib_bump(ang) * (1.0 - 0.55 * (fv ** 2.0))
            # Soft rounded top slouch
            slouch_y = 0.014 * (fv ** 1.5)
            # Subtle ear coverage drop on back/sides
            rear_drop = -0.018 * max(0.0, math.sin(ang)) * ((1.0 - fv) ** 1.6)
            p = Vector((
                cx + ca * (rx * ce + rb),
                cy + sa * (ry * ce + rb) + slouch_y,
                cz + se * rz + rear_drop,
            ))
            row.append(bm.verts.new(tilt @ p))
        grid.append(row)

    for iv in range(n_v):
        for iu in range(n_u):
            ju = (iu + 1) % n_u
            f = bm.faces.new((grid[iv][iu], grid[iv][ju], grid[iv + 1][ju], grid[iv + 1][iu]))
            f.material_index = 0
            f.smooth = True
            u0, u1 = iu / n_u, (iu + 1) / n_u
            v0, v1 = 0.25 + (iv / n_v) * 0.72, 0.25 + ((iv + 1) / n_v) * 0.72
            for lp, uv_pt in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv_pt

    # Thick folded cuff (~5.4 cm tall, bulging 0.8 cm outward around rim)
    cuff_rows = []
    cuff_n_v = 7
    for iv in range(cuff_n_v + 1):
        fc = iv / cuff_n_v  # 0=bottom rolled edge, 1=top fold edge
        bulge = 0.0050 + 0.0028 * math.sin(fc * math.pi)
        z_local = cz - 0.006 + fc * 0.056
        row = []
        for iu in range(n_u):
            ang = (iu / n_u) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            rb = rib_bump(ang) * 1.15
            rear_drop = -0.017 * max(0.0, math.sin(ang)) * (1.0 - 0.35 * fc)
            # Tuck top & bottom edges slightly in so cuff looks authentically folded
            tuck = -0.0035 if (iv == 0 or iv == cuff_n_v) else 0.0
            p = Vector((
                cx + ca * (rx + bulge + tuck + rb),
                cy + sa * (ry + bulge + tuck + rb),
                z_local + rear_drop,
            ))
            row.append(bm.verts.new(tilt @ p))
        cuff_rows.append(row)

    for iv in range(cuff_n_v):
        for iu in range(n_u):
            ju = (iu + 1) % n_u
            f = bm.faces.new((cuff_rows[iv][iu], cuff_rows[iv][ju], cuff_rows[iv + 1][ju], cuff_rows[iv + 1][iu]))
            f.material_index = 0
            f.smooth = True
            u0, u1 = iu / n_u, (iu + 1) / n_u
            v0, v1 = 0.24 + (iv / cuff_n_v) * 0.22, 0.24 + ((iv + 1) / cuff_n_v) * 0.22
            for lp, uv_pt in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv_pt

    # Cap bottom cuff inward slightly so no hollow edge shows from below
    inner_row = []
    for iu in range(n_u):
        ang = (iu / n_u) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        rear_drop = -0.017 * max(0.0, math.sin(ang))
        p = Vector((cx + ca * (rx - 0.008), cy + sa * (ry - 0.008), cz - 0.004 + rear_drop))
        inner_row.append(bm.verts.new(tilt @ p))
    for iu in range(n_u):
        ju = (iu + 1) % n_u
        f = bm.faces.new((inner_row[iu], inner_row[ju], cuff_rows[0][ju], cuff_rows[0][iu]))
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.35)

    # Small off-white/grey rectangular woven tag on wearer's LEFT (+X) front-side cuff!
    tag_angs = [math.radians(-38.0), math.radians(-28.0), math.radians(-18.0)]
    tag_zs = [cz + 0.011, cz + 0.029]
    tag_grid = []
    for z_t in tag_zs:
        trow = []
        for ta in tag_angs:
            ca, sa = math.cos(ta), math.sin(ta)
            p = Vector((cx + ca * (rx + 0.0092), cy + sa * (ry + 0.0092), z_t))
            trow.append(bm.verts.new(tilt @ p))
        tag_grid.append(trow)
    for k in range(len(tag_angs) - 1):
        f = bm.faces.new((tag_grid[0][k], tag_grid[0][k + 1], tag_grid[1][k + 1], tag_grid[1][k]))
        f.material_index = 1
        f.smooth = True
        u0, u1 = k / (len(tag_angs) - 1), (k + 1) / (len(tag_angs) - 1)
        for lp, uv_pt in zip(f.loops, ((u0, 0.02), (u1, 0.02), (u1, 0.16), (u0, 0.16))):
            lp[uv_layer].uv = uv_pt

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Chad_Beanie")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Chad_Beanie", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(beanie_mat)
    obj.data.materials.append(tag_mat)
    _skin_rigid_to_bone(obj, arm_obj, "Head")
    return obj


def _build_ear_studs(skin_obj, silver_mat, arm_obj):
    """Tiny brushed-silver stud earrings positioned on Chad's actual lower earlobes."""
    bm = bmesh.new()
    for sgn in (-1.0, 1.0):
        # Find lower earlobe vertex tightly on flesh (zero floating!)
        cands = [v.co for v in skin_obj.data.vertices if 1.555 <= v.co.z <= 1.572 and v.co.x * sgn > 0.068 and -0.056 <= v.co.y <= -0.024]
        if cands:
            p = max(cands, key=lambda c: c.x * sgn - abs(c.z - 1.563) * 0.5)
            loc = p + Vector((-sgn * 0.0008, -0.0005, 0.0))
        else:
            loc = Vector((sgn * 0.080, -0.036, 1.563))
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0032, matrix=Matrix.Translation(loc))
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Chad_EarStuds")
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new("Chad_EarStuds", mesh)
    bpy.context.collection.objects.link(obj)
    _set_obj_mat(obj, silver_mat)
    _skin_rigid_to_bone(obj, arm_obj, "Head")
    return obj


def _build_nape_hair(hair_mat, arm_obj):
    """Short dark espresso-brown nape hair tucked cleanly beneath black beanie rear cuff."""
    bm = bmesh.new()
    tufts = [
        ((0.0, 0.031, 1.572), (0.056, 0.016, 0.022)),
        ((-0.044, 0.012, 1.579), (0.022, 0.014, 0.019)),
        ((0.044, 0.012, 1.579), (0.022, 0.014, 0.019)),
    ]
    for tc, ts in tufts:
        m = Matrix.Translation(tc) @ Matrix.Diagonal((ts[0], ts[1], ts[2], 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=m)
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Chad_HairNape")
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new("Chad_HairNape", mesh)
    bpy.context.collection.objects.link(obj)
    _set_obj_mat(obj, hair_mat)
    _skin_rigid_to_bone(obj, arm_obj, "Head")
    return obj


def _build_right_wristwatch(skin_obj, silver_mat, arm_obj):
    """Brushed-silver metal link wristwatch hugging Chad's actual right wrist (RightForeArm)."""
    fb = arm_obj.data.bones["RightForeArm"]
    hb = arm_obj.data.bones["RightHand"]
    p_elbow = arm_obj.matrix_world @ fb.head_local
    p_wrist = arm_obj.matrix_world @ hb.head_local
    axis = (p_wrist - p_elbow).normalized()
    center = p_wrist - axis * 0.028

    up_ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    t1 = axis.cross(up_ref).normalized()
    t2 = axis.cross(t1).normalized()

    # Sample exact oval wrist contour per angle from Chad_Skin so watch band hugs tightly with ZERO gap!
    n_seg = 24
    slice_pts = []
    for v in skin_obj.data.vertices:
        d_vec = v.co - center
        axial = d_vec.dot(axis)
        if abs(axial) < 0.018:
            perp = d_vec - axis * axial
            rad = perp.length
            if 0.012 < rad < 0.048:
                slice_pts.append((perp.dot(t1), perp.dot(t2)))
    radii = []
    for i in range(n_seg):
        a = (i / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        best = 0.018
        if slice_pts:
            near = []
            for p1, p2 in slice_pts:
                pa = math.atan2(p2, p1)
                diff = abs((pa - a + math.pi) % (2 * math.pi) - math.pi)
                if diff < 0.45:
                    near.append(p1 * ca + p2 * sa)
            if near:
                best = max(0.016, min(0.032, sorted(near)[int(len(near) * 0.65)]))
        radii.append(best + 0.0012)
    radii_s = [0.25 * radii[(i - 1) % n_seg] + 0.50 * radii[i] + 0.25 * radii[(i + 1) % n_seg] for i in range(n_seg)]
    band_t = 0.0030
    half_w = 0.0072

    bm = bmesh.new()
    ri0, ri1, ro0, ro1 = [], [], [], []
    for i in range(n_seg):
        a = (i / n_seg) * 2.0 * math.pi
        radial = t1 * math.cos(a) + t2 * math.sin(a)
        r_in = radii_s[i]
        r_out = r_in + band_t
        ri0.append(bm.verts.new(center - axis * half_w + radial * r_in))
        ri1.append(bm.verts.new(center + axis * half_w + radial * r_in))
        ro0.append(bm.verts.new(center - axis * half_w + radial * r_out))
        ro1.append(bm.verts.new(center + axis * half_w + radial * r_out))
    for i in range(n_seg):
        j = (i + 1) % n_seg
        for q in (
            (ro0[i], ro0[j], ro1[j], ro1[i]),
            (ri1[i], ri1[j], ri0[j], ri0[i]),
            (ro1[i], ro1[j], ri1[j], ri1[i]),
            (ri0[i], ri0[j], ro0[j], ro0[i]),
        ):
            f = bm.faces.new(q)
            f.smooth = True

    # Sleek metallic round watch case hugging outer wrist top
    out_dir = (t2 if t2.z > 0 else -t2)
    top_idx = max(range(n_seg), key=lambda idx: (t1 * math.cos((idx / n_seg) * 2 * math.pi) + t2 * math.sin((idx / n_seg) * 2 * math.pi)).dot(out_dir))
    case_pos = center + out_dir * (radii_s[top_idx] + band_t + 0.0014)
    case_mat = Matrix.Translation(case_pos) @ out_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=18, radius1=0.0135, radius2=0.0128, depth=0.0055, matrix=case_mat)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Chad_Watch")
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new("Chad_Watch", mesh)
    bpy.context.collection.objects.link(obj)
    _set_obj_mat(obj, silver_mat)
    _skin_rigid_to_bone(obj, arm_obj, "RightForeArm")
    return obj


def _sculpt_longline_crewneck_and_uvs(shirt_obj, skin_obj):
    """Snug round crew-neck collar, relaxed longline hem with subtle front scoop, and UN-MIRRORED front torso UVs!"""
    # 1. Light shoulder clearance + gentle front throat fill so natural skin sits cleanly inside crew-neck (anatomically intact!)
    bm_sk = bmesh.new()
    bm_sk.from_mesh(skin_obj.data)
    for v in bm_sk.verts:
        p = v.co
        if 1.33 <= p.z <= 1.468 and abs(p.x) > 0.062:
            t = min(1.0, (abs(p.x) - 0.062) / 0.048) * min(1.0, (1.468 - p.z) / 0.032)
            p.z -= 0.004 * t
            if p.y < 0.025:
                p.y += 0.003 * t
        elif 1.34 <= p.z <= 1.425 and abs(p.x) < 0.065 and p.y < -0.02:
            p.y -= 0.006
    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    bm_sk.to_mesh(skin_obj.data); bm_sk.free()

    # 2. Close 3.5 cm front collar gap & wrap rear collar over traps + longline scoop hem
    bm = bmesh.new()
    bm.from_mesh(shirt_obj.data)
    for v in bm.verts:
        p = v.co
        if p.z > 1.385 and abs(p.x) < 0.125:
            zw = min(1.0, (p.z - 1.385) / 0.055)
            xw = max(0.0, 1.0 - (abs(p.x) / 0.125) ** 2.0)
            if p.y < -0.055:
                p.y += 0.022 * zw * xw * min(1.0, (-0.055 - p.y) / 0.055)
                p.z -= 0.008 * zw * xw
            elif p.y > 0.015:
                p.y += 0.010 * zw * xw
                p.z += 0.006 * zw * xw
        # Relaxed longline hem (~Z=0.865) with slight rounded front/back scoop drape
        if p.z < 1.06:
            t_hem = max(0.0, min(1.0, (1.06 - p.z) / 0.21))
            scoop = -0.022 * max(0.0, 1.0 - (abs(p.x) / 0.16) ** 2.0) if p.y < 0.03 else -0.010
            p.z += scoop * (t_hem ** 1.4)
            rad = math.hypot(p.x, p.y)
            if rad > 0.01:
                flare = 0.018 * (t_hem ** 1.25)
                p.x += (p.x / rad) * flare
                p.y += (p.y / rad) * flare
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(shirt_obj.data); bm.free()

    # 3. RE-PROJECT FRONT TORSO UVs LEFT-TO-RIGHT (un-mirrored!) into U in [0.04, 0.48], back/sleeves into white right half [0.54, 0.96]
    uv = _ensure_uvmap(shirt_obj)
    mesh = shirt_obj.data
    vs = [v.co for v in mesh.vertices]
    z_min = min(v.z for v in vs)
    z_max = max(v.z for v in vs)
    z_span = max(0.01, z_max - z_min)

    for poly in mesh.polygons:
        c = poly.center
        is_front_torso = (poly.normal.y < -0.20) and (c.y < 0.0) and (abs(c.x) < 0.195)
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            if is_front_torso:
                # Viewer left (-X) -> U=0.04, Viewer right (+X) -> U=0.48 (UN-MIRRORED left-to-right!)
                u_val = 0.04 + ((v.x + 0.195) / 0.390) * 0.44
                v_val = 0.04 + ((v.z - z_min) / z_span) * 0.92
                uv.data[li].uv = (max(0.04, min(0.48, u_val)), max(0.04, min(0.96, v_val)))
            else:
                # Map back/sleeves/inside cleanly into pure white cotton right half [0.54..0.96]
                ou = uv.data[li].uv[0] % 1.0
                ov = uv.data[li].uv[1] % 1.0
                uv.data[li].uv = (0.54 + ou * 0.42, 0.04 + ov * 0.92)


def _sculpt_relaxed_camo_pants(pants_obj):
    """Widen knees/calves/ankles into relaxed straight-leg streetwear camo pants + subtle ankle folds + break UV symmetry."""
    bm = bmesh.new()
    bm.from_mesh(pants_obj.data)
    # Estimate per-slice leg centerline for both legs (Z < 0.68)
    for sgn in (-1.0, 1.0):
        leg_verts = [v for v in bm.verts if v.co.z < 0.72 and v.co.x * sgn > 0.015]
        # Build smooth centers at Z bands
        for v in leg_verts:
            z = v.co.z
            band = [lv.co for lv in leg_verts if abs(lv.co.z - z) < 0.045]
            if not band:
                continue
            cx = sum(p.x for p in band) / len(band)
            cy = sum(p.y for p in band) / len(band)
            dx = v.co.x - cx
            dy = v.co.y - cy
            rad = math.hypot(dx, dy)
            if rad < 0.005:
                continue
            # Relaxed flare: +1.1 cm at upper thigh -> +1.8 cm around knee/calf -> +1.4 cm at ankle
            t_low = max(0.0, min(1.0, (0.72 - z) / 0.64))
            add_r = 0.011 + 0.007 * math.sin(t_low * math.pi * 0.85)
            # Subtle ankle fabric stacking ripples
            if z < 0.24:
                ripple = 0.0038 * math.sin((z - 0.08) * 95.0 + sgn * 1.1)
                add_r += ripple
            v.co.x += (dx / rad) * add_r
            v.co.y += (dy / rad) * add_r
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(pants_obj.data); bm.free()

    # Shift right-leg UVs by +0.37 in U so camo pattern is asymmetric (NOT mirrored!)
    uv = _ensure_uvmap(pants_obj)
    for poly in pants_obj.data.polygons:
        if poly.center.x < -0.01:
            for li in poly.loop_indices:
                u0, v0 = uv.data[li].uv
                uv.data[li].uv = ((u0 + 0.37) % 1.0, v0)


def _build_shoe_swooshes(shoes_obj, gold_mat, arm_obj):
    """Build 4 flush 3D curved metallic antique-gold Nike Swooshes conformed via KDTree onto both sides of both shoes."""
    kd = KDTree(len(shoes_obj.data.vertices))
    for i, v in enumerate(shoes_obj.data.vertices):
        kd.insert(v.co, i)
    kd.balance()

    # Base Swoosh spine (local Y forward->back, Z vertical)
    spine = [
        (-0.112, 0.068, 0.0040),
        (-0.116, 0.061, 0.0056),
        (-0.104, 0.056, 0.0062),
        (-0.082, 0.059, 0.0050),
        (-0.054, 0.066, 0.0036),
        (-0.025, 0.075, 0.0022),
        (-0.002, 0.084, 0.0010),
    ]

    bm = bmesh.new()
    for shoe_sgn in (-1.0, 1.0):  # Right (-X), Left (+X)
        x_mid = shoe_sgn * 0.188
        for side_sgn in (-1.0, 1.0):  # Lateral & medial panels
            row_top = []
            row_bot = []
            for sy, sz, half_h in spine:
                # Cast from far outside side panel to nearest actual shoe suede vertex!
                probe = Vector((x_mid + side_sgn * 0.065, sy, sz))
                hit_co, hit_idx, _dist = kd.find(probe)
                # Slightly outward offset along horizontal lateral normal
                nrm = shoes_obj.data.vertices[hit_idx].normal
                out = Vector((nrm.x, nrm.y * 0.25, nrm.z * 0.25))
                if out.x * side_sgn < 0.15:
                    out = Vector((side_sgn, 0.0, 0.10))
                out.normalize()
                p_top = Vector((hit_co.x, sy, sz + half_h)) + out * 0.0014
                p_bot = Vector((hit_co.x, sy, sz - half_h)) + out * 0.0014
                row_top.append(bm.verts.new(p_top))
                row_bot.append(bm.verts.new(p_bot))
            for k in range(len(spine) - 1):
                if side_sgn > 0:
                    f = bm.faces.new((row_bot[k], row_bot[k + 1], row_top[k + 1], row_top[k]))
                else:
                    f = bm.faces.new((row_top[k], row_top[k + 1], row_bot[k + 1], row_bot[k]))
                f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Chad_ShoeSwoosh")
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new("Chad_ShoeSwoosh", mesh)
    bpy.context.collection.objects.link(obj)
    _set_obj_mat(obj, gold_mat)

    # Transfer exact skin weights from nearest vertex on Chad_Shoes
    obj.parent = arm_obj
    shoe_vg_names = [vg.name for vg in shoes_obj.vertex_groups]
    for gn in shoe_vg_names:
        obj.vertex_groups.new(name=gn)
    for v in obj.data.vertices:
        _co, idx_s, _d = kd.find(v.co)
        sv = shoes_obj.data.vertices[idx_s]
        for g in sv.groups:
            if g.weight > 1e-4:
                obj.vertex_groups[shoe_vg_names[g.group]].add([v.index], g.weight, 'REPLACE')
    mod = obj.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm_obj
    return obj


# ==============================================================================
# 4. STUDIO RENDERING HELPERS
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
        ("Key", (-1.8, -2.6, 2.8), 165.0, 1.6),
        ("Fill", (2.2, -1.8, 1.8), 80.0, 2.0),
        ("Rim", (0.2, 2.6, 2.4), 115.0, 1.8),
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
    print("[ChadGen] Step 1: Generating Chad PBR textures & 4-layer NIKE SB graphic...")
    tex = generate_chad_textures()

    print("[ChadGen] Step 2: Importing street_rider.glb & sculpting Chad...")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)

    for drop_name in ("StreetRider_Cap", "StreetRider_CapEmblem", "Icosphere", "Cylinder"):
        obj = bpy.data.objects.get(drop_name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)

    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    arm.name = "StreetRiderArmature"

    # Build Chad PBR materials
    mat_skin = _make_pbr_mat("Chad_Skin", alb_path=tex["skin"], roughness=0.56)
    mat_eye = _make_pbr_mat("Chad_Eyes_Mat", alb_path=tex["eye"], roughness=0.28)
    mat_shirt = _make_pbr_mat("Chad_TShirt", alb_path=tex["shirt_alb"], nrm_path=tex["shirt_nrm"], roughness=0.84, nrm_strength=0.60, sheen=0.35)
    mat_pants = _make_pbr_mat("Chad_Pants", alb_path=tex["pants_alb"], nrm_path=tex["pants_nrm"], roughness=0.86, nrm_strength=0.72, sheen=0.22)
    mat_shoe = _make_pbr_mat("Chad_Shoes", alb_path=tex["shoe_alb"], nrm_path=tex["shoe_nrm"], roughness=0.84, nrm_strength=0.62)
    mat_sole = _make_pbr_mat("Chad_ShoeSole", base_color=(0.06, 0.06, 0.065, 1.0), roughness=0.78)
    mat_fox = _make_pbr_mat("Chad_ShoeFoxing", base_color=(0.94, 0.94, 0.92, 1.0), roughness=0.64)
    mat_lace = _make_pbr_mat("Chad_ShoeLaces", base_color=(0.06, 0.06, 0.07, 1.0), roughness=0.90)
    mat_gold = _make_pbr_mat("Chad_ShoeGoldSwoosh", base_color=(0.815, 0.682, 0.322, 1.0), roughness=0.26, metallic=0.88)
    mat_beanie = _make_pbr_mat("Chad_Beanie_Mat", alb_path=tex["beanie_alb"], nrm_path=tex["beanie_nrm"], roughness=0.98, nrm_strength=0.45, sheen=0.06)
    mat_tag = _make_pbr_mat("Chad_BeanieTag_Mat", base_color=(0.82, 0.81, 0.78, 1.0), roughness=0.82)
    mat_hair = _make_pbr_mat("Chad_Hair_Mat", base_color=(0.08, 0.06, 0.045, 1.0), roughness=0.84)
    mat_silver = _make_pbr_mat("Chad_SilverMetal_Mat", base_color=(0.80, 0.82, 0.85, 1.0), roughness=0.22, metallic=0.92)

    rename_map = {
        "StreetRider_Skin": ("Chad_Skin", mat_skin),
        "StreetRider_TShirt": ("Chad_TShirt", mat_shirt),
        "StreetRider_Jeans": ("Chad_Pants", mat_pants),
        "StreetRider_Shoes": ("Chad_Shoes", mat_shoe),
        "StreetRider_ShoeSole": ("Chad_ShoeSole", mat_sole),
        "StreetRider_ShoeFoxing": ("Chad_ShoeFoxing", mat_fox),
        "StreetRider_ShoeLaces": ("Chad_ShoeLaces", mat_lace),
        "StreetRider_Eyes": ("Chad_Eyes", mat_eye),
        "StreetRider_Eyebrows": ("Chad_Eyebrows", mat_hair),
        "StreetRider_Eyelashes": ("Chad_Eyelashes", mat_hair),
    }
    for old, (new, mat) in rename_map.items():
        obj = bpy.data.objects.get(old)
        if obj:
            obj.name = new
            _set_obj_mat(obj, mat)

    skin_obj = bpy.data.objects["Chad_Skin"]
    shirt_obj = bpy.data.objects["Chad_TShirt"]
    pants_obj = bpy.data.objects["Chad_Pants"]
    shoes_obj = bpy.data.objects["Chad_Shoes"]

    _sculpt_longline_crewneck_and_uvs(shirt_obj, skin_obj)
    _sculpt_relaxed_camo_pants(pants_obj)
    _build_shoe_swooshes(shoes_obj, mat_gold, arm)
    _build_ribbed_beanie(mat_beanie, mat_tag, arm)
    _build_nape_hair(mat_hair, arm)
    _build_ear_studs(skin_obj, mat_silver, arm)
    watch_obj = _build_right_wristwatch(skin_obj, mat_silver, arm)

    # Save intact master blend FIRST so BMX Streets FBXs & shop icons use anatomically intact skin!
    blend_path = os.path.join(MOD_DIR, "chad_master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    # Export #1: Browsergame GLB (recess hidden shirt-covered shoulder/trap skin ONLY for GLB crouch poses, then restore!)
    orig_skin_cos = [v.co.copy() for v in skin_obj.data.vertices]
    for v in skin_obj.data.vertices:
        p = v.co
        if 1.26 <= p.z <= 1.455 and 0.055 <= abs(p.x) <= 0.245:
            p.z -= 0.020
            p.x -= math.copysign(0.012, p.x)
            p.y *= 0.84
    skin_obj.data.update()

    print(f"[ChadGen] Step 3: Exporting Browsergame GLB -> {OUT_GLB}")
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

    for v, co in zip(skin_obj.data.vertices, orig_skin_cos):
        v.co = co
    skin_obj.data.update()

    # Step 4: Render 3x2 Review Contact Sheet + 6 Shop Icons
    print("[ChadGen] Step 4: Rendering visual review sheet & 256x256 RGBA shop icons...")
    _setup_studio_world_and_lights()
    _render_cam((-0.14, -0.58, 1.63), (0.0, -0.09, 1.60), 62, 512, 512, os.path.join(PREVIEW_PARTS, "face_beanie.png"), False)
    _render_cam((0.0, -2.58, 0.96), (0.0, 0.0, 0.92), 50, 512, 512, os.path.join(PREVIEW_PARTS, "full_front.png"), False)
    _render_cam((-2.40, -0.70, 0.96), (0.0, 0.0, 0.92), 50, 512, 512, os.path.join(PREVIEW_PARTS, "full_side.png"), False)
    _render_cam((0.30, 2.38, 0.96), (0.0, 0.0, 0.92), 50, 512, 512, os.path.join(PREVIEW_PARTS, "full_back.png"), False)
    _render_cam((-0.55, -0.82, 0.16), (-0.12, -0.08, 0.10), 50, 512, 512, os.path.join(PREVIEW_PARTS, "shoes_camo.png"), False)
    watch_c = arm.matrix_world @ arm.data.bones["RightHand"].head_local
    _render_cam((watch_c.x - 0.18, watch_c.y - 0.36, watch_c.z + 0.18), (watch_c.x + 0.02, watch_c.y + 0.02, watch_c.z + 0.02), 55, 512, 512, os.path.join(PREVIEW_PARTS, "watch_detail.png"), False)

    sheet = Image.new("RGB", (1536, 1024), (24, 26, 30))
    dr = ImageDraw.Draw(sheet)
    panels = [
        ("face_beanie.png", 0, 0, "Portrait: Chad + Ribbed Black Beanie + Goatee + Studs"),
        ("full_front.png", 512, 0, "Full Body Front (NIKE SB Tee + Woodland Camo + Gold Shoes)"),
        ("full_side.png", 1024, 0, "Full Body Side Profile (Right Wristwatch + Cuff Tag)"),
        ("full_back.png", 0, 512, "Full Body Rear (Clean White Back + Asymmetric Camo)"),
        ("shoes_camo.png", 512, 512, "Close-Up: Black Suede + White Cupsole + Gold Swoosh"),
        ("watch_detail.png", 1024, 512, "Close-Up: Brushed-Silver Right Wristwatch"),
    ]
    for fn, ox, oy, label in panels:
        im = Image.open(os.path.join(PREVIEW_PARTS, fn)).convert("RGB")
        sheet.paste(im, (ox, oy))
        dr.rectangle([ox, oy, ox + 512, oy + 26], fill=(16, 18, 22))
        dr.text((ox + 10, oy + 7), label, fill=(244, 240, 38))
    sheet.save(PREVIEW_SHEET)
    print(f"  Review contact sheet saved -> {PREVIEW_SHEET}")

    all_meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    def render_icon(item_name, show_names, cam_loc, look_at, lens=55):
        for o in all_meshes:
            o.hide_render = (o.name not in show_names)
        _render_cam(cam_loc, look_at, lens, 256, 256, os.path.join(ICON_DIR, f"{item_name}_Icon.png"), True)

    render_icon("Human_Body_Chad_Athletic_Unique", {"Chad_Skin", "Chad_Watch"}, (0.0, -2.15, 0.90), (0.0, 0.0, 0.90), 48)
    render_icon("Human_Bust_Chad_Face_Unique", {"Chad_Skin", "Chad_Eyes", "Chad_Eyebrows", "Chad_Eyelashes", "Chad_HairNape", "Chad_EarStuds"}, (-0.10, -0.52, 1.60), (0.0, -0.06, 1.57), 62)
    render_icon("Human_Hat_Chad_Beanie_Black", {"Chad_Beanie"}, (0.30, -0.44, 1.72), (0.0, -0.05, 1.64), 50)
    render_icon("Human_Shirt_Chad_NikeSB_White", {"Chad_TShirt"}, (0.0, -1.32, 1.16), (0.0, 0.0, 1.15), 50)
    render_icon("Human_Pants_Chad_Woodland_Camo", {"Chad_Pants"}, (0.0, -1.68, 0.54), (0.0, 0.0, 0.52), 50)
    render_icon("Human_Shoes_Chad_NikeSB_Black", {"Chad_Shoes", "Chad_ShoeSole", "Chad_ShoeFoxing", "Chad_ShoeLaces", "Chad_ShoeSwoosh"}, (-0.42, -0.56, 0.24), (0.0, -0.10, 0.05), 48)

    # Step 5: Export 6 Official BMX Streets Teil-Mod FBXs (EXACTLY 1 material each!)
    print("[ChadGen] Step 5: Exporting 6 BMX Streets Teil-Mod FBXs...")
    head_bone = arm.data.bones["Head"]
    head_pivot = arm.matrix_world @ head_bone.head_local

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
                du = math.floor(sum(uv.data[li].uv[0] for li in lis) / len(lis))
                dv = math.floor(sum(uv.data[li].uv[1] for li in lis) / len(lis))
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

    def export_rigid_headgear(item_name, objs, uv_remap_fn, single_mat_name):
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
            dup.data.transform(Matrix.Translation(-head_pivot) @ src.matrix_world)
            dup.matrix_world = Matrix.Identity(4)
            dup.hide_render = False
            dup.hide_viewport = False
            _ensure_uvmap(dup)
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

    def pose_to_sdk_tpose(l_arm, sdk_arm):
        bpy.context.view_layer.objects.active = l_arm
        bpy.ops.object.mode_set(mode='POSE')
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
        for o in list(bpy.data.objects):
            if o.type == 'MESH' and o.parent == sdk_arm:
                bpy.data.objects.remove(o, do_unlink=True)

        pose_to_sdk_tpose(l_arm, sdk_arm)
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
            if z_clip is not None and nm == "Chad_Skin":
                bm = bmesh.new()
                bm.from_mesh(dup.data)
                to_del = [v for v in bm.verts if (v.co.z < z_clip if keep_above else v.co.z >= z_clip)]
                if to_del:
                    bmesh.ops.delete(bm, geom=to_del, context='VERTS')
                bm.to_mesh(dup.data); bm.free()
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

    def _remap_beanie_uv(_nm, obj):
        # Outer knit shell (mat 0) keeps UV in [0.24..0.97]; cuff woven tag (mat 1) maps to bottom strip swatch
        _set_uv_point(obj, 0.50, 0.08, only_mat_idx=1)

    def _remap_body_uv(nm, obj):
        if nm == "Chad_Skin":
            _remap_uv_rect(obj, 0.00, 0.85, 0.00, 1.00)
        elif nm == "Chad_Watch":
            _set_uv_point(obj, 0.92, 0.65)

    def _remap_bust_uv(nm, obj):
        if nm == "Chad_Skin":
            _remap_uv_rect(obj, 0.00, 0.75, 0.00, 1.00)
        elif nm == "Chad_Eyes":
            _remap_uv_rect(obj, 0.75, 1.00, 0.50, 1.00)
        elif nm == "Chad_EarStuds":
            _set_uv_point(obj, 0.875, 0.125)
        else:
            _set_uv_point(obj, 0.875, 0.375)

    def _remap_shoes_uv(nm, obj):
        if nm == "Chad_Shoes":
            _remap_uv_rect(obj, 0.00, 1.00, 0.25, 0.98, wrap_per_face=True)
        elif nm == "Chad_ShoeSole":
            _set_uv_point(obj, 0.125, 0.12)
        elif nm == "Chad_ShoeFoxing":
            _set_uv_point(obj, 0.375, 0.12)
        elif nm == "Chad_ShoeLaces":
            _set_uv_point(obj, 0.625, 0.12)
        elif nm == "Chad_ShoeSwoosh":
            _set_uv_point(obj, 0.875, 0.12)

    export_rigid_headgear("Human_Hat_Chad_Beanie_Black", ["Chad_Beanie"], _remap_beanie_uv, "Chad_Beanie_Atlas")
    export_skinned_part("Human_Body_Chad_Athletic_Unique", ["Chad_Skin", "Chad_Watch"], z_clip=1.455, keep_above=False, uv_remap_fn=_remap_body_uv, single_mat_name="Chad_Body_Atlas")
    export_skinned_part("Human_Bust_Chad_Face_Unique", ["Chad_Skin", "Chad_Eyes", "Chad_Eyebrows", "Chad_Eyelashes", "Chad_HairNape", "Chad_EarStuds"], z_clip=1.445, keep_above=True, uv_remap_fn=_remap_bust_uv, single_mat_name="Chad_Bust_Atlas")
    export_skinned_part("Human_Shirt_Chad_NikeSB_White", ["Chad_TShirt"], single_mat_name="Chad_Shirt_Mat")
    export_skinned_part("Human_Pants_Chad_Woodland_Camo", ["Chad_Pants"], single_mat_name="Chad_Pants_Mat")
    export_skinned_part("Human_Shoes_Chad_NikeSB_Black", ["Chad_Shoes", "Chad_ShoeSole", "Chad_ShoeFoxing", "Chad_ShoeLaces", "Chad_ShoeSwoosh"], uv_remap_fn=_remap_shoes_uv, single_mat_name="Chad_Shoes_Atlas")

    print("[ChadGen] DONE! All GLB, 6 FBXs, 6 Icons, and preview_chad_sheet.png generated!")


if __name__ == "__main__":
    main()
