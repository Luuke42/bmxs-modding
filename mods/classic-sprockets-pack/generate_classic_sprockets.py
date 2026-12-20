"""Blender 5.3 AAA CNC Generator for the 4 Classic 25T BMX Sprockets Pack (ClassicSprocketsPack).

Photo-matched 1:1 to all 4 user reference photos (user_ref01..user_ref04):
  1. Fend Omicron  (user_ref01_fiend_omicron_black.jpg)  - 25T bolt-drive CNC hexagram lattice,
     flared 12 & 6 o'clock logo panels with 180-deg symmetric hand-drawn white 'FEND',
     3 o'clock horizontal stadium drive-bolt slot, 9 o'clock wide rounded window, 6 outer triangles.
  2. Hero Baseline (user_ref02_haro_baseline_black.jpg)  - 25T bolt-drive slim-rim hexagram CNC,
     tall vertical stadium cutouts at 12 & 6 o'clock, solid reinforced 3 o'clock crank-drive boss
     with oval drive-bolt hole & crisp '>>' double-chevron, 'BASELINE' box-outline etch on ~8:00
     spoke, and RAW SILVER CNC-chamfered tooth tips on the Black colorway!
  3. Snafo Ola     (user_ref03_snafu_ola_black.jpg)      - 25T symmetric chunky-spoke hexagram CNC,
     12 & 6 o'clock vertical stadium slots, 4 radial windows + 6 outer triangles, thick CNC hub
     collar with crisp 'SNAFO' at 12 o'clock & '25' at ~7:30, deep recessed outer rim shelf.
  4. Unite Rotary  (user_ref04_united_rotary_black.jpg)  - 25T 3-spoke tri-rotor CNC sprocket,
     3 thick radial spokes at 12/4/8 o'clock milled with central stadium slots, 3 huge open
     D-shaped windows at 2/6/10 o'clock, wide step-beveled outer rim with curved tone-on-tone
     engraved 'UNITE ROTARY 25T' above the 12 o'clock spoke.

All 8 items (4 designs x 2 official SDK colorways: Black & Silver):
  - BMX_Sprocket_Fend_Omicron_Black / Silver
  - BMX_Sprocket_Hero_Baseline_Black / Silver
  - BMX_Sprocket_Snafo_Ola_Black / Silver
  - BMX_Sprocket_Unite_Rotary_Black / Silver

Exact Stock BMX Streets Alignment (matching proven WtcFiveStar pipeline):
  - Chainline plane X_u = -0.003660 m (6.35 mm CNC 6061-T6 billet, X_u in [-0.006835, -0.000485] m)
  - 25T 1/8" precision chainring (102.0 mm OD, 90.2 mm root, 3.60 mm root shelf, 1.64 mm beveled tips)
  - 23.8 mm standard center bore with inset raw-machined 19 mm top-hat adapter collar gripping stock 19.7 mm spindle
  - Strictly <= 5,000 Unity verts per mesh, true 3D 45-deg CNC chamfers on both faces
  - Strictly <= 512 px textures (BMX_Sprocket SDK ContentValidationRules MaxSize=512!):
      * 8 x 512x512 RGB Albedo (1.330 MB) + 4 x 512x512 RGB Normal (0.665 MB)
      * 8 x 256x256 RGBA MaskMap (0.665 MB) => uniqueTexMB = 2.66 MB, estBundleMB = 2.13 MB!
  - 8 x 512x512 transparent RGBA shop icons + Blender 8-panel gauntlet + 1920x1080 mod.io cover.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector
from mathutils.geometry import tessellate_polygon
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\classic-sprockets-pack")
REF_DIR = ROOT / "references"
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)

FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"
FONT_TECH = r"C:\Windows\Fonts\bahnschrift.ttf"
FONT_IMPACT = r"C:\Windows\Fonts\impact.ttf"
FONT_BLACK = r"C:\Windows\Fonts\ariblk.ttf"

# ---------------------------------------------------------------------------
# Exact Stock BMX Streets Chainline & 25T 1/8" Dimensions (Meters)
# ---------------------------------------------------------------------------
X_CHAIN = -0.003660           # Exact stock BMX Streets chainline X plane
BODY_THICK = 0.006350         # True 1/4" (6.35 mm) CNC 6061-T6 plate thickness
HALF_BODY = BODY_THICK * 0.5  # 3.175 mm -> X_u in [-0.006835, -0.000485] m

N_TEETH = 25
R_TIP = 0.05100               # 51.00 mm radius -> 102.0 mm OD (exact 25T 1/8" chainring)
R_ROOT = 0.04510              # 45.10 mm tooth gullet root
HALF_SHELF = 0.00180          # 3.60 mm tooth base thickness
HALF_TIP = 0.00082            # 1.64 mm beveled tooth tip thickness
HALF_STEP_MID = 0.00248       # Circumferential machined step groove lip

# Center 23.8 mm bore + inset 19 mm top-hat spindle adapter collar
R_SPINDLE_ID = 0.00975        # 19.5 mm inner bore gripping 19.7 mm stock BB spindle
R_ADAPTER_STEP = 0.01020      # Chamfer edge of 19 mm adapter collar
R_BORE = 0.01190              # 23.8 mm standard BMX sprocket center bore
HALF_ADAPTER = 0.00255        # Slightly recessed 5.10 mm adapter sleeve

# UV mapping radius: disc occupies r <= 51.0 / (2 * 53.2) = 0.4793 centered at (0.5, 0.5)
# Unused 4 corners (centered at (0.085, 0.085) & (0.915, 0.085)) hold clean back-face metal & raw adapter!
R_UV = 0.05320
BACK_SWATCH_UV = (0.085, 0.085)
BACK_SWATCH_R = 0.060
ADAPTER_SWATCH_UV = (0.915, 0.085)
ADAPTER_SWATCH_R = 0.055

# ---------------------------------------------------------------------------
# Colorway Definitions (Official SDK Tokens: Black & Silver)
# ---------------------------------------------------------------------------
COLORWAYS = {
    "Black": {
        "slug": "black",
        "label": "ANODIZED BLACK",
        # Deep satin jet-black hard-anodized 6061-T6 aluminum
        "base_rgb": (20, 22, 26),
        "bevel_rgb": (40, 44, 50),
        "tooth_rgb": (17, 19, 23),
        "raw_tip_rgb": (210, 216, 224),  # Hero Baseline Black raw CNC silver tooth tips!
        "etch_rgb": (236, 240, 244),     # Crisp bright white laser etch
        "subtle_etch_rgb": (52, 57, 65), # Subtle tone-on-tone CNC engraving (Unite Rotary Black)
        "adapter_rgb": (156, 162, 169),  # Raw machined 19 mm steel/alloy spindle collar
        "metallic": 0.87,
        "smoothness": 0.69,
        "bevel_smooth": 0.77,
        "etch_metallic": 0.38,
        "etch_smooth": 0.32,
        "subtle_etch_metallic": 0.72,
        "subtle_etch_smooth": 0.44,
    },
    "Silver": {
        "slug": "silver",
        "label": "RAW CNC SILVER",
        # Bright brushed CNC 6061-T6 billet aluminum
        "base_rgb": (198, 204, 211),
        "bevel_rgb": (222, 228, 234),
        "tooth_rgb": (182, 188, 196),
        "raw_tip_rgb": (230, 235, 241),
        "etch_rgb": (22, 26, 32),        # Ultra-crisp dark frosted laser etch on raw silver
        "subtle_etch_rgb": (46, 52, 60), # Crisp tone-on-tone machined engraving on silver
        "adapter_rgb": (136, 142, 150),  # Slightly darker brushed steel collar for clear contrast
        "metallic": 0.93,
        "smoothness": 0.75,
        "bevel_smooth": 0.82,
        "etch_metallic": 0.08,
        "etch_smooth": 0.16,
        "subtle_etch_metallic": 0.28,
        "subtle_etch_smooth": 0.24,
    },
}

# 4 Sprocket Designs
DESIGNS = [
    {
        "key": "fend_omicron",
        "brand": "Fend",
        "model": "Omicron",
        "display": "FEND OMICRON",
        "prefix": "BMX_Sprocket_Fend_Omicron",
        "ref_file": "user_ref01_fiend_omicron_black.jpg",
        "ref_crop": (0.20, 0.43, 0.80, 0.69),
        "chamfer_w": 0.00070,
        "chamfer_d": 0.00070,
        "r_rim_face": 0.04190,
        "r_step_mid": 0.04275,
        "r_shelf": 0.04360,
        "raw_silver_tips_on_black": False,
        "subtle_etch": False,
        "tooth_phase": math.pi * 0.5,
    },
    {
        "key": "hero_baseline",
        "brand": "Hero",
        "model": "Baseline",
        "display": "HERO BASELINE",
        "prefix": "BMX_Sprocket_Hero_Baseline",
        "ref_file": "user_ref02_haro_baseline_black.jpg",
        "ref_crop": (0.08, 0.30, 0.92, 0.67),
        "chamfer_w": 0.00058,
        "chamfer_d": 0.00060,
        "r_rim_face": 0.04235,
        "r_step_mid": 0.04305,
        "r_shelf": 0.04380,
        "raw_silver_tips_on_black": True,  # Signature raw silver CNC tooth tips on Black!
        "subtle_etch": False,
        "tooth_phase": math.pi * 0.5,
    },
    {
        "key": "snafo_ola",
        "brand": "Snafo",
        "model": "Ola",
        "display": "SNAFO OLA",
        "prefix": "BMX_Sprocket_Snafo_Ola",
        "ref_file": "user_ref03_snafu_ola_black.jpg",
        "ref_crop": (0.18, 0.43, 0.82, 0.69),
        "chamfer_w": 0.00076,
        "chamfer_d": 0.00076,
        "r_rim_face": 0.04145,
        "r_step_mid": 0.04250,
        "r_shelf": 0.04360,
        "raw_silver_tips_on_black": False,
        "subtle_etch": False,
        "tooth_phase": math.pi * 0.5,
    },
    {
        "key": "unite_rotary",
        "brand": "Unite",
        "model": "Rotary",
        "display": "UNITE ROTARY",
        "prefix": "BMX_Sprocket_Unite_Rotary",
        "ref_file": "user_ref04_united_rotary_black.jpg",
        "ref_crop": (0.20, 0.33, 0.80, 0.58),
        "chamfer_w": 0.00078,
        "chamfer_d": 0.00078,
        "r_rim_face": 0.04175,
        "r_step_mid": 0.04265,
        "r_shelf": 0.04355,
        "raw_silver_tips_on_black": False,
        "subtle_etch": True,               # Subtle tone-on-tone curved engraving!
        "tooth_phase": math.pi * 0.5,
    },
]


# ---------------------------------------------------------------------------
# Coordinate Helpers (Proven Blender 5.3 -> Unity LH Meters, Zero Mirroring)
# ---------------------------------------------------------------------------
def u2b(x_u: float, y_u: float, z_u: float) -> Vector:
    return Vector((x_u, z_u, y_u))


def disc_to_unity(x_u: float, u_m: float, v_m: float) -> Tuple[float, float, float]:
    """Canonical 2D disc (u_m=3 o'clock, v_m=12 o'clock) -> Unity (x_u, y_u, z_u)."""
    return (x_u, u_m, v_m)


def disc_to_b(x_u: float, u_m: float, v_m: float) -> Vector:
    return u2b(*disc_to_unity(x_u, u_m, v_m))


def uv_front(u_m: float, v_m: float) -> Tuple[float, float]:
    """Full-disc UV mapping for outboard (-X) face & outer teeth (zero mirroring)."""
    return (0.5 + u_m / (2.0 * R_UV), 0.5 + v_m / (2.0 * R_UV))


def uv_back_clean(u_m: float, v_m: float) -> Tuple[float, float]:
    """Map inboard (+X) anodized face cleanly into the dedicated bottom-left corner swatch (zero mirrored text!)."""
    s = BACK_SWATCH_R / R_UV
    return (BACK_SWATCH_UV[0] + u_m * s, BACK_SWATCH_UV[1] + v_m * s)


def uv_adapter_clean(u_m: float, v_m: float) -> Tuple[float, float]:
    """Map back side of raw 19 mm adapter collar cleanly into bottom-right corner swatch."""
    s = ADAPTER_SWATCH_R / max(R_BORE, 1e-5)
    return (ADAPTER_SWATCH_UV[0] + u_m * s * 0.75, ADAPTER_SWATCH_UV[1] + v_m * s * 0.75)


# ---------------------------------------------------------------------------
# 2D Polygon & Analytical CNC Geometry Primitives
# ---------------------------------------------------------------------------
def ensure_ccw(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    area2 = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        area2 += x0 * y1 - x1 * y0
    return pts if area2 > 0.0 else list(reversed(pts))


def rot2d(pts: List[Tuple[float, float]], angle_rad: float) -> List[Tuple[float, float]]:
    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def fillet_polygon(
    corners: List[Tuple[float, float]],
    radii: List[float],
    arc_steps: int = 2,
) -> List[Tuple[float, float]]:
    """Round each vertex of a closed 2D polygon by a CNC end-mill corner fillet radius."""
    n = len(corners)
    out: List[Tuple[float, float]] = []
    for i in range(n):
        p_prev = np.array(corners[(i - 1) % n], dtype=float)
        p_curr = np.array(corners[i], dtype=float)
        p_next = np.array(corners[(i + 1) % n], dtype=float)
        r = radii[i]

        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        l1 = float(np.linalg.norm(v1))
        l2 = float(np.linalg.norm(v2))
        if l1 < 1e-8 or l2 < 1e-8 or r <= 1e-7:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        u1 = v1 / l1
        u2 = v2 / l2
        dot = float(np.clip(np.dot(u1, u2), -0.9999, 0.9999))
        ang = math.acos(dot)
        half_ang = 0.5 * ang
        if half_ang < 1e-4 or abs(math.pi - ang) < 1e-4:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue

        tan_half = math.tan(half_ang)
        dist = r / tan_half
        max_dist = 0.44 * min(l1, l2)
        if dist > max_dist:
            dist = max_dist
            r = dist * tan_half

        t1 = p_curr + u1 * dist
        t2 = p_curr + u2 * dist
        bis = u1 + u2
        bis_len = float(np.linalg.norm(bis))
        if bis_len < 1e-8:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        bis /= bis_len
        center = p_curr + bis * (r / math.sin(half_ang))

        a1 = math.atan2(t1[1] - center[1], t1[0] - center[0])
        a2 = math.atan2(t2[1] - center[1], t2[0] - center[0])
        da = (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi
        for s in range(arc_steps + 1):
            a = a1 + da * (s / arc_steps)
            pt = center + np.array([math.cos(a), math.sin(a)]) * r
            out.append((float(pt[0]), float(pt[1])))

    cleaned: List[Tuple[float, float]] = []
    for p in out:
        if not cleaned or math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) > 1.5e-4:
            cleaned.append(p)
    if len(cleaned) > 2 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) <= 1.5e-4:
        cleaned.pop()
    return cleaned


def offset_closed_loop(pts_ccw: List[Tuple[float, float]], offset_outward: float) -> List[Tuple[float, float]]:
    """Offset a CCW 2D polygon outward by offset_outward using mitered edge normals."""
    n = len(pts_ccw)
    out: List[Tuple[float, float]] = []
    for i in range(n):
        p0 = np.array(pts_ccw[(i - 1) % n], dtype=float)
        p1 = np.array(pts_ccw[i], dtype=float)
        p2 = np.array(pts_ccw[(i + 1) % n], dtype=float)

        e1 = p1 - p0
        e2 = p2 - p1
        l1 = float(np.linalg.norm(e1))
        l2 = float(np.linalg.norm(e2))
        e1 = e1 / max(l1, 1e-12)
        e2 = e2 / max(l2, 1e-12)
        n1 = np.array([e1[1], -e1[0]])
        n2 = np.array([e2[1], -e2[0]])

        miter = n1 + n2
        ml = float(np.linalg.norm(miter))
        if ml < 1e-6:
            m_dir = n1
            scale = 1.0
        else:
            m_dir = miter / ml
            denom = float(np.dot(m_dir, n1))
            scale = 1.0 / max(denom, 0.55)
            scale = min(scale, 1.50)
        np_pt = p1 + m_dir * (offset_outward * scale)
        out.append((float(np_pt[0]), float(np_pt[1])))
    return out


def build_circle_loop(r: float, n_seg: int, phase: float = 0.0) -> List[Tuple[float, float]]:
    pts = [(r * math.cos(phase + 2.0 * math.pi * i / n_seg),
            r * math.sin(phase + 2.0 * math.pi * i / n_seg)) for i in range(n_seg)]
    return ensure_ccw(pts)


def build_stadium_slot(
    center_r: float,
    half_len: float,
    half_w: float,
    angle_deg: float,
    cap_segs: int = 5,
) -> List[Tuple[float, float]]:
    """Build a crisp CNC radial stadium / pill slot centered at radius center_r along angle_deg."""
    # Build upright along +Y first: semicircular caps at y = center_r - (half_len - half_w) and + (half_len - half_w)
    straight_half = max(0.0001, half_len - half_w)
    yc_bot = center_r - straight_half
    yc_top = center_r + straight_half
    pts: List[Tuple[float, float]] = []
    # Top semicircle (right -> left: 0 .. pi)
    for k in range(cap_segs + 1):
        a = math.pi * (k / cap_segs)
        pts.append((half_w * math.cos(a), yc_top + half_w * math.sin(a)))
    # Bottom semicircle (left -> right: pi .. 2*pi)
    for k in range(cap_segs + 1):
        a = math.pi + math.pi * (k / cap_segs)
        pts.append((half_w * math.cos(a), yc_bot + half_w * math.sin(a)))
    pts = ensure_ccw(pts)
    return rot2d(pts, math.radians(angle_deg) - math.pi * 0.5)


def build_parallel_window(
    angle_deg: float,
    r_in: float,
    r_out: float,
    hw_in: float,
    hw_out: float,
    fillet_in: float,
    fillet_out: float,
    arc_steps: int = 2,
) -> List[Tuple[float, float]]:
    """Build a full-span CNC parallel-wall (or gently tapered) window between circular hub & outer rim."""
    # Build upright along +Y (angle = 90 deg), then rotate to angle_deg!
    ang_in = math.asin(min(0.95, hw_in / r_in))
    ang_out = math.asin(min(0.95, hw_out / r_out))
    pts: List[Tuple[float, float]] = [
        (-hw_in, r_in * math.cos(ang_in)),
        (0.0, r_in),
        (+hw_in, r_in * math.cos(ang_in)),
        (+hw_out, r_out * math.cos(ang_out)),
        (0.0, r_out),
        (-hw_out, r_out * math.cos(ang_out)),
    ]
    radii = [fillet_in, 0.0, fillet_in, fillet_out, 0.0, fillet_out]
    poly = fillet_polygon(pts, radii, arc_steps=arc_steps)
    return rot2d(ensure_ccw(poly), math.radians(angle_deg) - math.pi * 0.5)


def build_hex_triangle(
    angle_deg: float,
    d_beam: float,
    r_out: float,
    fillet_apex: float,
    fillet_outer: float,
    arc_steps: int = 2,
) -> List[Tuple[float, float]]:
    """Build an exact hexagram V-pocket rounded triangle cutout bounded by two +/-30-deg beam lines & r_out."""
    # In upright (+Y) local frame:
    #   Right wall: y = 2*d_beam + sqrt(3)*x  (x >= 0)
    #   Left  wall: y = 2*d_beam - sqrt(3)*x  (x <= 0)
    #   Apex at (0, 2*d_beam)
    # Solve intersection of right wall with x^2 + y^2 = r_out^2:
    #   x^2 + (2d + sqrt(3)x)^2 = r_out^2 => 4x^2 + 4*sqrt(3)*d*x + (4d^2 - r_out^2) = 0
    #   x = (-sqrt(3)*d + sqrt(r_out^2 - d^2)) / 2
    y_apex = 2.0 * d_beam
    disc = max(1e-9, r_out * r_out - d_beam * d_beam)
    x_out = 0.5 * (-math.sqrt(3.0) * d_beam + math.sqrt(disc))
    y_out = math.sqrt(max(1e-9, r_out * r_out - x_out * x_out))
    pts: List[Tuple[float, float]] = [
        (0.0, y_apex),
        (+x_out, y_out),
        (0.0, r_out),
        (-x_out, y_out),
    ]
    radii = [fillet_apex, fillet_outer, 0.0, fillet_outer]
    poly = fillet_polygon(pts, radii, arc_steps=arc_steps)
    return rot2d(ensure_ccw(poly), math.radians(angle_deg) - math.pi * 0.5)


# ---------------------------------------------------------------------------
# Design-Specific Photo-Matched Cutout Generators (All 4 Classic Designs!)
# ---------------------------------------------------------------------------
def build_cutouts_fend_omicron() -> Tuple[List[List[Tuple[float, float]]], Dict[str, object]]:
    """Design 1: Fend Omicron 25T (matched 1:1 to user_ref01_fiend_omicron_black.jpg).

    Exact measured hexagram layout:
      - 6 outer rounded triangles at 90, 30, -30, -90, -150, +150 deg (d_beam = 11.45 mm -> r=[25.6, 37.6] mm)
      - 5 full-span parallel windows at 60, 120, 180, -120, -60 deg (r=[16.6, 37.6] mm, hw=5.95 mm)
      - 1 horizontal crankarm drive-bolt stadium slot at 0 deg / 3 o'clock (r=[19.6, 38.0] mm, hw=4.65 mm)
      - Leaves the two iconic vertical flared panels at 12 & 6 o'clock (r=[11.9, 25.6] mm) for 'FEND'!
    """
    holes: List[List[Tuple[float, float]]] = []
    # 6 outer rounded triangles (12:00, 2:00, 4:00, 6:00, 8:00, 10:00)
    for ang in (90.0, 30.0, -30.0, -90.0, -150.0, 150.0):
        holes.append(build_hex_triangle(ang, d_beam=0.01165, r_out=0.03760, fillet_apex=0.0024, fillet_outer=0.0022, arc_steps=2))
    # 5 full-span parallel windows (1:00, 11:00, 9:00, 7:00, 5:00)
    for ang in (60.0, 120.0, 180.0, -120.0, -60.0):
        holes.append(build_parallel_window(ang, r_in=0.01660, r_out=0.03760, hw_in=0.00580, hw_out=0.00605, fillet_in=0.0026, fillet_out=0.0024, arc_steps=2))
    # 1 horizontal crankarm drive-bolt stadium slot at 3 o'clock (0 deg)
    holes.append(build_stadium_slot(center_r=0.02880, half_len=0.00920, half_w=0.00465, angle_deg=0.0, cap_segs=5))
    meta = {"bolt_centers": [(0.02880, 0.0, 0.00465)]}
    return holes, meta


def build_hero_baseline_flank_window(is_upper: bool) -> List[Tuple[float, float]]:
    """Build the +33 deg (upper) or -33 deg (lower) window flanking the 3 o'clock drive-bolt boss on Hero Baseline.

    Matched 1:1 to user_ref02_haro_baseline_black.jpg:
      - Upper/outer side follows the exact +30 deg parallel beam wall (distance hw = 7.1 mm from +30 deg axis)
      - Lower/boss-facing side angles cleanly above the reinforced 3 o'clock drive-bolt boss
        (leaving a uniform ~3.8 mm machined ring around the oval bolt hole centered at (33.0 mm, 0))!
    """
    r_in = 0.01620
    r_out = 0.03965
    # Build in local +30 deg frame first (+Y along +30 deg, +X pointing clockwise toward 3 o'clock!)
    # Upper-left side (away from 3 o'clock boss): x = -0.00705 (exact parallel beam!)
    # Lower-right side (adjacent to 3 o'clock boss): tapers slightly inward to clear boss at (33mm, 0)!
    # In +30 deg frame, boss center (33mm, 0) is at:
    #   y_b = 33*cos(30) = 28.58 mm, x_b = +33*sin(30) = +16.50 mm.
    # Boss outer radius around bolt hole: ~9.2 mm -> closest x to boss center is 16.50 - 9.20 = +7.30 mm?
    # Wait: at y=16.2mm (near hub), boss horizontal half-width is 6.0mm -> in +30 deg frame, line y_world = +6.2mm
    # gives x_local = (y_world - y_local*sin30) / (-cos30) => let's compute directly in world (u, v) coords!
    ang_axis = math.radians(30.0)
    ux, uy = math.cos(ang_axis), math.sin(ang_axis)
    nx, ny = -uy, ux  # pointing CCW (away from 3 o'clock boss!)

    # 1. Outer-CCW wall: parallel to +30 deg at +7.05 mm along n
    hw_ccw = 0.00705
    t_in_ccw = math.sqrt(r_in * r_in - hw_ccw * hw_ccw)
    t_out_ccw = math.sqrt(r_out * r_out - hw_ccw * hw_ccw)
    p_in_ccw = (t_in_ccw * ux + hw_ccw * nx, t_in_ccw * uy + hw_ccw * ny)
    p_out_ccw = (t_out_ccw * ux + hw_ccw * nx, t_out_ccw * uy + hw_ccw * ny)

    # 2. Inner-CW wall (boss side): straight line from near hub above horizontal web to outer rim above bolt boss!
    # Check user_ref02: at r_in = 16.2 mm, lower corner sits at ang = +20 deg (y = 5.54 mm -> leaves 5.54 mm half-web above 0 deg!)
    # Wait: 5.54 mm * 2 = 11.1 mm total web height at r=16.2 mm (exact match to photo where >> sits cleanly!).
    # At r_out = 39.65 mm, lower corner sits at ang = +21.5 deg (y = 14.5 mm -> well above bolt boss top y = 9.0 mm!).
    a_in_cw = math.radians(20.5)
    a_out_cw = math.radians(21.8)
    p_in_cw = (r_in * math.cos(a_in_cw), r_in * math.sin(a_in_cw))
    p_out_cw = (r_out * math.cos(a_out_cw), r_out * math.sin(a_out_cw))

    # Midpoints along inner hub arc and outer rim arc for smooth curvature
    a_mid_in = 0.5 * (math.atan2(p_in_ccw[1], p_in_ccw[0]) + a_in_cw)
    a_mid_out = 0.5 * (math.atan2(p_out_ccw[1], p_out_ccw[0]) + a_out_cw)
    p_in_mid = (r_in * math.cos(a_mid_in), r_in * math.sin(a_mid_in))
    p_out_mid = (r_out * math.cos(a_mid_out), r_out * math.sin(a_mid_out))

    pts = [p_in_cw, p_in_mid, p_in_ccw, p_out_ccw, p_out_mid, p_out_cw]
    radii = [0.0024, 0.0, 0.0025, 0.0026, 0.0, 0.0024]
    poly = ensure_ccw(fillet_polygon(pts, radii, arc_steps=2))
    if not is_upper:
        poly = ensure_ccw([(x, -y) for (x, y) in poly])
    return poly


def build_cutouts_hero_baseline() -> Tuple[List[List[Tuple[float, float]]], Dict[str, object]]:
    """Design 2: Hero Baseline 25T (matched 1:1 to user_ref02_haro_baseline_black.jpg).

    Exact measured sleek slim-rim hexagram layout:
      - 4 full-span parallel windows at 90 (12:00), 150 (10:00), -150 (8:00), -90 (6:00) deg (r=[16.0, 39.65] mm, hw=7.05 mm)
      - 2 slightly tucked flanking windows at +33 & -33 deg hugging the solid 3 o'clock drive-bolt boss
      - 5 outer rounded triangles at 60, 120, 180 (9:00), -120, -60 deg (d_beam = 10.75 mm -> r=[23.4, 39.65] mm)
      - 1 solid reinforced 3 o'clock drive-bolt boss with oval/circular drive-bolt hole at r=33.0 mm (rx=5.9, ry=4.75 mm)
      - Leaves clean ~3.7 mm parallel spokes including the ~8:00 spoke for the 'BASELINE' box-outline etch!
    """
    holes: List[List[Tuple[float, float]]] = []
    # 4 tall parallel windows (12:00, 10:00, 8:00, 6:00)
    for ang in (90.0, 150.0, -150.0, -90.0):
        holes.append(build_parallel_window(ang, r_in=0.01600, r_out=0.03965, hw_in=0.00705, hw_out=0.00705, fillet_in=0.0028, fillet_out=0.0026, arc_steps=2))
    # 2 boss-flanking windows (upper-right & lower-right)
    holes.append(build_hero_baseline_flank_window(is_upper=True))
    holes.append(build_hero_baseline_flank_window(is_upper=False))
    # 5 outer rounded triangles (1:00, 11:00, 9:00, 7:00, 5:00)
    for ang in (60.0, 120.0, 180.0, -120.0, -60.0):
        holes.append(build_hex_triangle(ang, d_beam=0.01085, r_out=0.03965, fillet_apex=0.0023, fillet_outer=0.0024, arc_steps=2))
    # 1 drive-bolt hole at 3 o'clock (0 deg, r = 33.0 mm, smooth 24-seg slightly oval CNC bolt bore!)
    bolt_pts = []
    for i in range(24):
        a = 2.0 * math.pi * i / 24
        bolt_pts.append((0.03300 + 0.00590 * math.cos(a), 0.00475 * math.sin(a)))
    holes.append(ensure_ccw(bolt_pts))
    meta = {"bolt_centers": [(0.03300, 0.0, 0.00530)]}
    return holes, meta


def build_cutouts_snafo_ola() -> Tuple[List[List[Tuple[float, float]]], Dict[str, object]]:
    """Design 3: Snafo Ola 25T (matched 1:1 to user_ref03_snafu_ola_black.jpg).

    Exact measured symmetric chunky-spoke hexagram spider:
      - Thick circular CNC hub collar (r = [11.9, 18.0] mm) carrying 'SNAFO' at 12:00 & '25' at ~7:30!
      - 12:00 (90 deg): tall vertical stadium drive-bolt slot (r=[18.2, 37.6] mm, hw=4.45 mm)
      - 6:00 (-90 deg): tall vertical rounded-rectangle window (r=[18.2, 37.6] mm, hw=5.35 mm)
      - 2:00 (30), 4:00 (-30), 8:00 (-150), 10:00 (150): 4 radial parallel windows (r=[18.2, 37.6] mm, hw=4.45 mm)
      - 1:00 (60), 3:00 (0), 5:00 (-60), 7:00 (-120), 9:00 (180), 11:00 (120): 6 outer rounded triangles
        (d_beam = 11.95 mm -> r=[25.8, 37.6] mm, crisp thick ~5.6 mm chamfered spokes!)
    """
    holes: List[List[Tuple[float, float]]] = []
    # 12:00 vertical stadium drive-bolt slot
    holes.append(build_stadium_slot(center_r=0.02790, half_len=0.00970, half_w=0.00445, angle_deg=90.0, cap_segs=5))
    # 6:00 vertical rounded window (slightly wider than 12:00, matching photo!)
    holes.append(build_parallel_window(-90.0, r_in=0.01820, r_out=0.03760, hw_in=0.00525, hw_out=0.00545, fillet_in=0.0024, fillet_out=0.0023, arc_steps=2))
    # 4 radial parallel windows (2:00, 4:00, 8:00, 10:00)
    for ang in (30.0, -30.0, -150.0, 150.0):
        holes.append(build_parallel_window(ang, r_in=0.01830, r_out=0.03760, hw_in=0.00445, hw_out=0.00455, fillet_in=0.0023, fillet_out=0.0022, arc_steps=2))
    # 6 outer rounded triangles (1:00, 3:00, 5:00, 7:00, 9:00, 11:00)
    for ang in (60.0, 0.0, -60.0, -120.0, 180.0, 120.0):
        # Slightly tighter apex on 3:00 and 9:00 matching photo (r_in ~ 25.8 mm)
        d_b = 0.01210 if ang in (0.0, 180.0) else 0.01175
        holes.append(build_hex_triangle(ang, d_beam=d_b, r_out=0.03760, fillet_apex=0.0022, fillet_outer=0.0021, arc_steps=2))
    meta = {"bolt_centers": [(0.0, 0.02790, 0.00445)]}
    return holes, meta


def build_unite_d_window(center_deg: float) -> List[Tuple[float, float]]:
    """Build one of the 3 huge open D-shaped sector windows on Unite Rotary (2:00, 6:00, 10:00).

    Matched 1:1 to user_ref04_united_rotary_black.jpg:
      - Bounded by the two thick parallel-sided radial spokes (spokes at center_deg +/- 60 deg,
        each spoke half-width = 9.0 mm near hub/rim!)
      - Inner hub arc at r_in = 18.8 mm, outer rim arc at r_out = 35.3 mm
      - Sweeps ~72 deg wide with generous ~3.8 mm CNC end-mill corner fillets!
    """
    r_in = 0.01890
    r_out = 0.03530
    spoke_hw = 0.00895  # half-width of each of the 3 thick radial spokes (17.9 mm total spoke width!)

    # Build upright along +Y (center_deg = 90 deg), bounded by the two spokes at +30 deg and +150 deg!
    # Right spoke is at +30 deg (direction (cos30, sin30)), its CCW wall (facing our window) is offset by +spoke_hw:
    #   Line: -sin(30)*x + cos(30)*y = spoke_hw => -0.5*x + (sqrt(3)/2)*y = spoke_hw
    # Let's solve exact intersections of this wall with circle r_in and circle r_out!
    # In spoke's own frame: along spoke t = sqrt(r^2 - spoke_hw^2), perp = +spoke_hw.
    def spoke_wall_pt(r: float, side_sign: float) -> Tuple[float, float]:
        # Right spoke (+30 deg, side_sign=+1 -> wall on CCW side); Left spoke (+150 deg, side_sign=-1 -> mirror x!)
        t = math.sqrt(max(1e-9, r * r - spoke_hw * spoke_hw))
        c30, s30 = math.cos(math.radians(30.0)), math.sin(math.radians(30.0))
        # Point on right spoke CCW wall: t*(c30, s30) + spoke_hw*(-s30, c30)
        xr = t * c30 - spoke_hw * s30
        yr = t * s30 + spoke_hw * c30
        return (xr * side_sign, yr)

    p_in_r = spoke_wall_pt(r_in, +1.0)
    p_in_l = spoke_wall_pt(r_in, -1.0)
    p_out_r = spoke_wall_pt(r_out, +1.0)
    p_out_l = spoke_wall_pt(r_out, -1.0)

    a_in_r = math.atan2(p_in_r[1], p_in_r[0])
    a_in_l = math.atan2(p_in_l[1], p_in_l[0])
    a_out_r = math.atan2(p_out_r[1], p_out_r[0])
    a_out_l = math.atan2(p_out_l[1], p_out_l[0])

    pts: List[Tuple[float, float]] = []
    radii: List[float] = []
    # Inner arc left -> right (3 points)
    pts.append(p_in_l); radii.append(0.0036)
    a_in_mid = 0.5 * (a_in_l + a_in_r)
    pts.append((r_in * math.cos(a_in_mid), r_in * math.sin(a_in_mid))); radii.append(0.0)
    pts.append(p_in_r); radii.append(0.0036)
    # Outer arc right -> left (5 points for silky circular D-curve!)
    n_out = 5
    for k in range(n_out):
        t = k / (n_out - 1)
        a = a_out_r + (a_out_l - a_out_r) * t
        pts.append((r_out * math.cos(a), r_out * math.sin(a)))
        radii.append(0.0040 if (k == 0 or k == n_out - 1) else 0.0)

    poly = fillet_polygon(pts, radii, arc_steps=2)
    return rot2d(ensure_ccw(poly), math.radians(center_deg) - math.pi * 0.5)


def build_cutouts_unite_rotary() -> Tuple[List[List[Tuple[float, float]]], Dict[str, object]]:
    """Design 4: Unite Rotary 25T (matched 1:1 to user_ref04_united_rotary_black.jpg).

    Exact measured tri-rotor 120-deg layout:
      - 3 thick radial spokes at 12:00 (90 deg), 4:00 (-30 deg), 8:00 (-150 deg):
          * 12:00 central stadium drive-bolt slot: slightly wider & shorter (r=[19.5, 34.8] mm, hw=4.35 mm)
            leaving wide solid outer rim above it for curved 'UNITE ROTARY 25T' engraving!
          * 4:00 & 8:00 central stadium slots: sleeker & longer (r=[18.6, 37.6] mm, hw=3.55 mm)
      - 3 huge open D-shaped windows at 2:00 (30 deg), 6:00 (-90 deg), 10:00 (150 deg) (r=[18.9, 35.3] mm)
    """
    holes: List[List[Tuple[float, float]]] = []
    # 3 spoke stadium slots
    holes.append(build_stadium_slot(center_r=0.02715, half_len=0.00765, half_w=0.00435, angle_deg=90.0, cap_segs=5))
    holes.append(build_stadium_slot(center_r=0.02810, half_len=0.00950, half_w=0.00355, angle_deg=-30.0, cap_segs=5))
    holes.append(build_stadium_slot(center_r=0.02810, half_len=0.00950, half_w=0.00355, angle_deg=-150.0, cap_segs=5))
    # 3 huge open D-windows
    for ang in (30.0, -90.0, 150.0):
        holes.append(build_unite_d_window(ang))
    meta = {"bolt_centers": [(0.0, 0.02715, 0.00435)]}
    return holes, meta


CUTOUT_BUILDERS: Dict[str, Callable[[], Tuple[List[List[Tuple[float, float]]], Dict[str, object]]]] = {
    "fend_omicron": build_cutouts_fend_omicron,
    "hero_baseline": build_cutouts_hero_baseline,
    "snafo_ola": build_cutouts_snafo_ola,
    "unite_rotary": build_cutouts_unite_rotary,
}


# ---------------------------------------------------------------------------
# 25T 1/8" Precision Tooth Ring Builder (6 verts/tooth = 150 verts/ring)
# ---------------------------------------------------------------------------
def build_25t_tooth_rings(r_rim_face: float, r_step_mid: float, r_shelf: float, base_phase: float):
    pts_rim: List[Tuple[float, float]] = []
    pts_step: List[Tuple[float, float]] = []
    pts_shelf: List[Tuple[float, float]] = []
    pts_tooth: List[Tuple[float, float]] = []

    dtheta = 2.0 * math.pi / N_TEETH
    stations = [
        (-0.118, R_TIP),
        (+0.118, R_TIP),
        (+0.238, R_ROOT + 0.52 * (R_TIP - R_ROOT)),
        (+0.382, R_ROOT),
        (+0.618, R_ROOT),
        (+0.762, R_ROOT + 0.52 * (R_TIP - R_ROOT)),
    ]

    for k in range(N_TEETH):
        ang_c = base_phase + k * dtheta
        for frac, r_t in stations:
            a = ang_c + frac * dtheta
            ca, sa = math.cos(a), math.sin(a)
            pts_rim.append((r_rim_face * ca, r_rim_face * sa))
            pts_step.append((r_step_mid * ca, r_step_mid * sa))
            pts_shelf.append((r_shelf * ca, r_shelf * sa))
            pts_tooth.append((r_t * ca, r_t * sa))

    return pts_rim, pts_step, pts_shelf, pts_tooth


# ---------------------------------------------------------------------------
# Watertight True-3D 45-Deg CNC Chamfered Sprocket Mesh Builder (<= 5,000 Unity verts)
# ---------------------------------------------------------------------------
def build_sprocket_mesh(design: dict) -> bpy.types.Object:
    key = design["key"]
    name = design["prefix"]
    chamfer_w = design["chamfer_w"]
    chamfer_d = design["chamfer_d"]
    half_inner = HALF_BODY - chamfer_d

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    ring_rim_face, ring_step_mid, ring_shelf, ring_tooth = build_25t_tooth_rings(
        design["r_rim_face"], design["r_step_mid"], design["r_shelf"], design["tooth_phase"]
    )
    bore_hole = build_circle_loop(R_BORE, 24)
    cutout_holes, _ = CUTOUT_BUILDERS[key]()
    all_holes = [bore_hole] + cutout_holes
    hole_chamfer_outer = [offset_closed_loop(h, +chamfer_w) for h in all_holes]

    x_front_face = X_CHAIN - HALF_BODY
    x_front_cham = X_CHAIN - half_inner
    x_back_cham = X_CHAIN + half_inner
    x_back_face = X_CHAIN + HALF_BODY

    coords_2d: Dict[bmesh.types.BMVert, Tuple[float, float]] = {}

    def make_ring_verts(pts2d: List[Tuple[float, float]], x_u: float) -> List[bmesh.types.BMVert]:
        vs = [bm.verts.new(disc_to_b(x_u, u, v)) for (u, v) in pts2d]
        for v, p in zip(vs, pts2d):
            coords_2d[v] = p
        return vs

    def assign_face_uvs(face: bmesh.types.BMFace, uv_mode: str) -> None:
        for loop in face.loops:
            u_m, v_m = coords_2d[loop.vert]
            if uv_mode == "front":
                loop[uv_layer].uv = uv_front(u_m, v_m)
            elif uv_mode == "back_clean":
                loop[uv_layer].uv = uv_back_clean(u_m, v_m)
            else:
                loop[uv_layer].uv = uv_adapter_clean(u_m, v_m)

    def stitch_quad_strip(
        r0: List[bmesh.types.BMVert],
        r1: List[bmesh.types.BMVert],
        flip_winding: bool,
        uv_mode: str,
        smooth: bool = True,
    ) -> None:
        n = len(r0)
        for i in range(n):
            j = (i + 1) % n
            quad = (r0[i], r0[j], r1[j], r1[i]) if not flip_winding else (r0[i], r1[i], r1[j], r0[j])
            try:
                f = bm.faces.new(quad)
                f.smooth = smooth
                assign_face_uvs(f, uv_mode)
            except ValueError:
                pass

    # 1. Tessellate flat front (-X) and back (+X) CNC billet faces
    poly_loops_2d = [ring_rim_face] + hole_chamfer_outer
    tess_input = [[Vector((p[0], p[1], 0.0)) for p in loop] for loop in poly_loops_2d]
    tris = tessellate_polygon(tess_input)

    front_face_rings: List[List[bmesh.types.BMVert]] = []
    back_face_rings: List[List[bmesh.types.BMVert]] = []
    front_flat_verts: List[bmesh.types.BMVert] = []
    back_flat_verts: List[bmesh.types.BMVert] = []

    for loop_pts in poly_loops_2d:
        fv = make_ring_verts(loop_pts, x_front_face)
        bv = make_ring_verts(loop_pts, x_back_face)
        front_face_rings.append(fv)
        back_face_rings.append(bv)
        front_flat_verts.extend(fv)
        back_flat_verts.extend(bv)

    for (i0, i1, i2) in tris:
        for verts_arr, target_nx, uv_mode in (
            (front_flat_verts, -1.0, "front"),
            (back_flat_verts, +1.0, "back_clean"),
        ):
            v0, v1, v2 = verts_arr[i0], verts_arr[i1], verts_arr[i2]
            nrm = (v1.co - v0.co).cross(v2.co - v0.co)
            if nrm.length < 1e-12:
                continue
            tri = (v0, v1, v2) if (nrm.x * target_nx > 0.0) else (v0, v2, v1)
            try:
                f = bm.faces.new(tri)
                f.smooth = False
                assign_face_uvs(f, uv_mode)
            except ValueError:
                pass

    # 2. True 3D 45-deg CNC chamfers + inner milled walls + inset 19 mm top-hat adapter collar
    for idx, hole_pts in enumerate(all_holes):
        f_outer = front_face_rings[idx + 1]
        b_outer = back_face_rings[idx + 1]
        f_inner = make_ring_verts(hole_pts, x_front_cham)
        b_inner = make_ring_verts(hole_pts, x_back_cham)

        stitch_quad_strip(f_outer, f_inner, flip_winding=True, uv_mode="front", smooth=True)
        if idx != 0:
            stitch_quad_strip(f_inner, b_inner, flip_winding=True, uv_mode="back_clean", smooth=True)
        stitch_quad_strip(b_inner, b_outer, flip_winding=True, uv_mode="back_clean", smooth=True)

        if idx == 0:
            # Inset raw machined 19 mm top-hat adapter collar inside 23.8 mm center bore
            x_ad_f = X_CHAIN - HALF_ADAPTER
            x_ad_b = X_CHAIN + HALF_ADAPTER
            x_ad_f_in = x_ad_f + 0.00040
            x_ad_b_in = x_ad_b - 0.00040

            ad_outer_pts = build_circle_loop(R_BORE - 0.00010, 24)
            ad_mid_pts = build_circle_loop(R_ADAPTER_STEP, 24)
            ad_id_pts = build_circle_loop(R_SPINDLE_ID, 24)

            af_out = make_ring_verts(ad_outer_pts, x_ad_f)
            af_mid = make_ring_verts(ad_mid_pts, x_ad_f)
            af_id = make_ring_verts(ad_id_pts, x_ad_f_in)
            ab_id = make_ring_verts(ad_id_pts, x_ad_b_in)
            ab_mid = make_ring_verts(ad_mid_pts, x_ad_b)
            ab_out = make_ring_verts(ad_outer_pts, x_ad_b)

            stitch_quad_strip(f_inner, af_out, flip_winding=True, uv_mode="front", smooth=True)
            stitch_quad_strip(af_out, af_mid, flip_winding=True, uv_mode="front", smooth=False)
            stitch_quad_strip(af_mid, af_id, flip_winding=True, uv_mode="front", smooth=True)
            stitch_quad_strip(af_id, ab_id, flip_winding=True, uv_mode="adapter_clean", smooth=True)
            stitch_quad_strip(ab_id, ab_mid, flip_winding=True, uv_mode="adapter_clean", smooth=True)
            stitch_quad_strip(ab_mid, ab_out, flip_winding=True, uv_mode="adapter_clean", smooth=False)
            stitch_quad_strip(ab_out, b_inner, flip_winding=True, uv_mode="back_clean", smooth=True)

    # 3. Outer circumferential machined step groove + sculpted 25-tooth 1/8" chainring
    f_rim = front_face_rings[0]
    b_rim = back_face_rings[0]

    f_step = make_ring_verts(ring_step_mid, X_CHAIN - HALF_STEP_MID)
    f_shelf = make_ring_verts(ring_shelf, X_CHAIN - HALF_SHELF)
    f_tip = make_ring_verts(ring_tooth, X_CHAIN - HALF_TIP)
    b_tip = make_ring_verts(ring_tooth, X_CHAIN + HALF_TIP)
    b_shelf = make_ring_verts(ring_shelf, X_CHAIN + HALF_SHELF)
    b_step = make_ring_verts(ring_step_mid, X_CHAIN + HALF_STEP_MID)

    # Front & back teeth BOTH use uv_front so Hero Baseline Black raw CNC silver tooth tips match on both faces!
    stitch_quad_strip(f_rim, f_step, flip_winding=False, uv_mode="front", smooth=True)
    stitch_quad_strip(f_step, f_shelf, flip_winding=False, uv_mode="front", smooth=True)
    stitch_quad_strip(f_shelf, f_tip, flip_winding=False, uv_mode="front", smooth=True)
    stitch_quad_strip(f_tip, b_tip, flip_winding=False, uv_mode="front", smooth=False)
    stitch_quad_strip(b_tip, b_shelf, flip_winding=False, uv_mode="front", smooth=True)
    stitch_quad_strip(b_shelf, b_step, flip_winding=False, uv_mode="front", smooth=True)
    stitch_quad_strip(b_step, b_rim, flip_winding=False, uv_mode="back_clean", smooth=True)

    # 4. Outward consistent normals + crisp machined hard edge marking (> 42 deg dihedral)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    sharp_count = 0
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.calc_face_angle(0.0) > math.radians(42.0):
                e.smooth = False
                sharp_count += 1
            else:
                e.smooth = True

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Estimate Unity vertex count (unique (vert_idx, normal_quantized, uv_quantized) across face loops)
    uv_data = mesh.uv_layers.active.data
    uniq_unity = set()
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            loop = mesh.loops[li]
            uv = uv_data[li].uv
            # Approximate Unity normal split: flat face normal if not smooth, else vertex normal
            n = poly.normal if not poly.use_smooth else mesh.vertices[loop.vertex_index].normal
            uniq_unity.add((
                loop.vertex_index,
                round(n.x, 2), round(n.y, 2), round(n.z, 2),
                round(uv.x, 3), round(uv.y, 3),
            ))

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)

    vs = [v.co for v in mesh.vertices]
    xs = [v.x for v in vs]
    ys = [v.y for v in vs]
    zs = [v.z for v in vs]
    print(
        f"[ClassicSprockets] Built '{name}': b_verts={len(mesh.vertices)}, est_unity_verts={len(uniq_unity)}, "
        f"polys={len(mesh.polygons)}, sharp_edges={sharp_count}\n"
        f"  Unity bounds: X=[{min(xs)*1000:.2f}, {max(xs)*1000:.2f}] mm (thick={(max(xs)-min(xs))*1000:.2f} mm), "
        f"Y=[{min(zs)*1000:.2f}, {max(zs)*1000:.2f}] mm, Z=[{min(ys)*1000:.2f}, {max(ys)*1000:.2f}] mm"
    )
    return obj


# ---------------------------------------------------------------------------
# 4x-Supersampled (2048 -> 512 / 256) CNC Graphics & Anti-Shimmer PBR Textures
# ---------------------------------------------------------------------------
def m_to_px(u_m: float, v_m: float, hi: int) -> Tuple[float, float]:
    """Convert physical disc coords (u_m=right, v_m=up) to PIL pixel coords (x right, y down)."""
    px = (0.5 + u_m / (2.0 * R_UV)) * hi
    py = (0.5 - v_m / (2.0 * R_UV)) * hi
    return (px, py)


def draw_curved_text(
    img: Image.Image,
    text: str,
    radius_px: float,
    center_deg_pil: float,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int, int],
    step_scale: float = 1.06,
    bottom_arc: bool = False,
) -> None:
    """Render razor-sharp text curved along a circular sprocket rim arc (PIL angle: -90 = 12 o'clock)."""
    W, H = img.size
    cx, cy = W * 0.5, H * 0.5
    dummy = ImageDraw.Draw(Image.new("RGBA", (64, 64), (0, 0, 0, 0)))
    advances = []
    for ch in text:
        bbox = dummy.textbbox((0, 0), ch, font=font)
        w = max(bbox[2] - bbox[0], font.size * 0.34)
        advances.append(w * step_scale)
    total_arc = sum(advances)
    c_rad = math.radians(center_deg_pil)
    cur = -0.5 * total_arc
    for ch, adv in zip(text, advances):
        mid = cur + 0.5 * adv
        cur += adv
        if ch == " ":
            continue
        if not bottom_arc:
            ang = c_rad + mid / radius_px
            rot_deg = -(math.degrees(ang) + 90.0)
        else:
            ang = c_rad - mid / radius_px
            rot_deg = -(math.degrees(ang) - 90.0)

        gx = cx + radius_px * math.cos(ang)
        gy = cy + radius_px * math.sin(ang)

        pad = int(font.size * 2.0)
        glyph = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glyph)
        gd.text((pad, pad), ch, font=font, fill=fill, anchor="mm")
        rot = glyph.rotate(rot_deg, resample=Image.BICUBIC, expand=False)
        img.alpha_composite(rot, (int(round(gx - pad)), int(round(gy - pad))))


def draw_fend_handdrawn_logo(canvas: Image.Image, center_u_m: float, center_v_m: float, angle_deg: float, hi: int) -> None:
    """Draw the crisp hand-drawn 'FEND' street-marker lettering matching FIEND Omicron's exact vertical panel style!"""
    # Render onto a local high-res tile (520 x 260 px), then rotate & paste cleanly!
    tw, th = 520, 260
    tile = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    w_col = (255, 255, 255, 255)
    sw = 20  # bold crisp hand-drawn stroke width

    def stroke(pts: List[Tuple[float, float]], width: int = sw) -> None:
        # Rounded caps & joints for authentic hand-lettered street marker aesthetic
        for i in range(len(pts) - 1):
            d.line([pts[i], pts[i + 1]], fill=w_col, width=width)
        r = width * 0.5
        for (px, py) in pts:
            d.ellipse((px - r, py - r, px + r, py + r), fill=w_col)

    # Letter F (tall slightly tilted edgy F, x in [44..136])
    stroke([(64, 214), (60, 46), (144, 38)], sw + 2)
    stroke([(62, 124), (126, 118)], sw - 2)

    # Letter E (compact street-hand E, x in [164..242])
    stroke([(236, 70), (170, 74), (168, 206), (242, 202)], sw)
    stroke([(170, 136), (226, 133)], sw - 2)

    # Letter N (bold dynamic diagonal N, x in [272..362])
    stroke([(276, 208), (274, 68), (356, 204), (358, 62)], sw)

    # Letter D (tall hand-drawn D with curved right belly, x in [392..474])
    stroke([(400, 210), (398, 44)], sw + 1)
    # Smooth curved belly for D (slightly oversized top & rounded bottom)
    belly = [
        (398, 52), (434, 56), (460, 82), (468, 126), (462, 174), (438, 202), (400, 208)
    ]
    stroke(belly, sw)

    # Scale tile so 'FEND' sits cleanly centered on the flat vertical panel with generous anodized margin
    px_per_m = hi / (2.0 * R_UV)
    target_w = int(round(0.0094 * px_per_m))
    target_h = int(round(0.0048 * px_per_m))
    scaled = tile.resize((target_w, target_h), Image.LANCZOS)
    if abs(angle_deg) > 0.1:
        scaled = scaled.rotate(angle_deg, resample=Image.BICUBIC, expand=True)
    cx, cy = m_to_px(center_u_m, center_v_m, hi)
    canvas.alpha_composite(scaled, (int(round(cx - scaled.width * 0.5)), int(round(cy - scaled.height * 0.5))))


def draw_hero_baseline_graphics(canvas: Image.Image, hi: int) -> None:
    """Draw Hero Baseline's exact 3 o'clock '>>' double chevron AND ~8:00 spoke 'BASELINE' box-outline etch."""
    d = ImageDraw.Draw(canvas)
    w_col = (255, 255, 255, 255)
    px_per_m = hi / (2.0 * R_UV)

    # 1. Crisp double-chevron '>>' centered at r = 18.8 mm, 3 o'clock (u = +18.8 mm, v = 0)
    for r_mid in (0.0176, 0.0199):
        hw_ch = 0.00072   # chevron stroke thickness in meters
        hh_ch = 0.00230   # half-height in meters
        tip_dx = 0.00105  # forward chevron rake
        pts_m = [
            (r_mid - hw_ch, +hh_ch),
            (r_mid + hw_ch, +hh_ch),
            (r_mid + hw_ch + tip_dx, 0.0),
            (r_mid + hw_ch, -hh_ch),
            (r_mid - hw_ch, -hh_ch),
            (r_mid - hw_ch + tip_dx, 0.0),
        ]
        d.polygon([m_to_px(u, v, hi) for (u, v) in pts_m], fill=w_col)

    # 2. Crisp 'BASELINE' box-outline etch along the lower-left spoke (between 9:00 triangle & 8:00 tall window!)
    # Verify exact spoke geometry:
    #   8:00 (-150 deg) tall window has parallel walls at +/-7.05 mm from the -150 deg ray!
    #   The spoke ABOVE that window (between 9:00 triangle and 8:00 tall window) is a straight beam
    #   parallel to -150 deg (direction u_ray = (-cos30, -sin30)), offset UP-LEFT by d_spoke = 7.05 + 1.90 = 8.95 mm!
    #   Check points along this spoke center at t = 29.0 mm from origin:
    #     u_c = -29.0*cos30 + 8.95*(-sin30) = -25.11 - 4.48 = -29.59 mm
    #     v_c = -29.0*sin30 + 8.95*(+cos30) = -14.50 + 7.75 = -6.75 mm
    #     Wait: check distance from origin: r = hypot(-29.59, -6.75) = 30.35 mm, angle = atan2(-6.75, -29.59) = -167.2 deg!
    #   Wait: check the spoke BELOW the 8:00 window? No, look at user_ref02: 'BASELINE' is at ~8:00-8:15,
    #   RIGHT BETWEEN THE 9:00 TRIANGLE AND THE 8:00 TALL WINDOW (our pixel scan found it at -165..-160 deg, r=[21.5, 38.0] mm)!
    #   EXACT MATCH!! (-167 deg, r = 29.5 mm -> slope of spoke is +30 deg, reading L->R up-right toward hub!)
    box_w_px = int(round(0.0114 * px_per_m))
    box_h_px = int(round(0.00265 * px_per_m))
    pad = 24
    tile = Image.new("RGBA", (box_w_px + pad * 2, box_h_px + pad * 2), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    x0, y0 = pad, pad
    x1, y1 = pad + box_w_px, pad + box_h_px
    bw = max(3, int(round(0.00028 * px_per_m)))
    # Sleek outline box with subtle open tech frame matching Haro Baseline's signature rectangular badge
    td.rounded_rectangle((x0, y0, x1, y1), radius=max(4, bw * 2), outline=w_col, width=bw)
    f_base = ImageFont.truetype(FONT_TECH, int(round(box_h_px * 0.72)))
    td.text(((x0 + x1) * 0.5, (y0 + y1) * 0.5 + 1), "BASELINE", font=f_base, fill=w_col, anchor="mm")

    # Rotate +30 deg CCW (so text rises up-right along the spoke from outer rim toward center bore, matching user_ref02!)
    rot_tile = tile.rotate(+30.0, resample=Image.BICUBIC, expand=True)
    # Place squarely centered on the spoke at t = 28.8 mm
    c30, s30 = math.cos(math.radians(30.0)), math.sin(math.radians(30.0))
    t_sp = 0.0288
    d_sp = 0.00895
    u_c = -t_sp * c30 - d_sp * s30
    v_c = -t_sp * s30 + d_sp * c30
    cx, cy = m_to_px(u_c, v_c, hi)
    canvas.alpha_composite(rot_tile, (int(round(cx - rot_tile.width * 0.5)), int(round(cy - rot_tile.height * 0.5))))


def draw_snafo_ola_graphics(canvas: Image.Image, hi: int) -> None:
    """Draw Snafo Ola's exact hub-ring laser-etched 'SNAFO' at 12:00 & '25' at ~7:30."""
    px_per_m = hi / (2.0 * R_UV)
    w_col = (255, 255, 255, 255)
    d = ImageDraw.Draw(canvas)

    # 1. 'SNAFO' horizontal wide-tech mark on hub collar at 12 o'clock (u=0, v=+15.2 mm)
    # Plus tiny stylized S-badge glyph directly left of SNAFO matching SNAFU's lockup silhouette!
    f_snafo = ImageFont.truetype(FONT_BLACK, int(round(0.00242 * px_per_m)))
    cx, cy = m_to_px(0.00050, 0.01515, hi)
    tw, th = int(round(0.0124 * px_per_m)), int(round(0.0038 * px_per_m))
    tile = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    td.text((tw * 0.55, th * 0.50), "SNAFO", font=f_snafo, fill=w_col, anchor="mm")
    # Small stylized emblem mark left of SNAFO
    ex, ey = tw * 0.13, th * 0.50
    er = th * 0.24
    td.polygon([
        (ex - er * 1.1, ey),
        (ex, ey - er * 0.9),
        (ex + er * 1.1, ey),
        (ex, ey + er * 0.9),
    ], fill=w_col)
    td.ellipse((ex - er * 0.35, ey - er * 0.35, ex + er * 0.35, ey + er * 0.35), fill=(0, 0, 0, 0))
    canvas.alpha_composite(tile, (int(round(cx - tw * 0.52)), int(round(cy - th * 0.50))))

    # 2. Crisp upright '25' at ~7:30 o'clock centered on hub collar (ang = -132 deg, r = 15.65 mm)
    ang_25 = math.radians(-132.0)
    u25 = 0.01565 * math.cos(ang_25)
    v25 = 0.01565 * math.sin(ang_25)
    x25, y25 = m_to_px(u25, v25, hi)
    f_25 = ImageFont.truetype(FONT_BOLD, int(round(0.00305 * px_per_m)))
    d.text((x25, y25), "25", font=f_25, fill=w_col, anchor="mm")


def draw_unite_rotary_graphics(canvas: Image.Image, hi: int) -> None:
    """Draw Unite Rotary's curved tone-on-tone engraved 'UNITE ROTARY 25T' above the 12 o'clock spoke."""
    px_per_m = hi / (2.0 * R_UV)
    r_text = 0.03835 * px_per_m  # centered cleanly on the wide 6.3 mm flat rim band [35.5 .. 41.8 mm]!
    f_rot = ImageFont.truetype(FONT_BOLD, int(round(0.00295 * px_per_m)))
    draw_curved_text(
        canvas,
        "UNITE ROTARY 25T",
        radius_px=r_text,
        center_deg_pil=-90.0,
        font=f_rot,
        fill=(255, 255, 255, 255),
        step_scale=1.08,
        bottom_arc=False,
    )


def build_laser_etch_mask(design_key: str, hi: int = 2048) -> np.ndarray:
    canvas = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    if design_key == "fend_omicron":
        # 180-deg symmetric 'FEND' on the flared 12 o'clock & 6 o'clock solid panels!
        draw_fend_handdrawn_logo(canvas, 0.0, +0.01890, 0.0, hi)
        draw_fend_handdrawn_logo(canvas, 0.0, -0.01890, 180.0, hi)
    elif design_key == "hero_baseline":
        draw_hero_baseline_graphics(canvas, hi)
    elif design_key == "snafo_ola":
        draw_snafo_ola_graphics(canvas, hi)
    elif design_key == "unite_rotary":
        draw_unite_rotary_graphics(canvas, hi)
    alpha = canvas.split()[3]
    return np.array(alpha, dtype=np.float32) / 255.0


def generate_design_textures(design: dict, seed_offset: int) -> Dict[str, Dict[str, Path]]:
    """Generate 4x-supersampled (2048 -> 512 Alb/Nrm, 256 Mask) anti-shimmer CNC PBR sets for one design."""
    HI = 2048
    OUT_ALB = 512
    OUT_NRM = 512
    OUT_MSK = 256

    key = design["key"]
    r_rim_face = design["r_rim_face"]
    r_step_mid = design["r_step_mid"]
    r_shelf = design["r_shelf"]
    chamfer_w = design["chamfer_w"]
    _, meta = CUTOUT_BUILDERS[key]()

    coords = np.linspace(-R_UV, +R_UV, HI, dtype=np.float32)
    xx, yy_pil = np.meshgrid(coords, coords)
    yy = -yy_pil  # mathematical +Y = 12 o'clock
    rr = np.hypot(xx, yy)
    ang = np.arctan2(yy, xx)

    # Corner swatch masks (bottom-left = clean back anodized face; bottom-right = clean raw adapter!)
    # Note: in PIL y-down coords, UV v=0 is bottom (y_pil = +R_UV), UV u=0 is left (x_pil = -R_UV)!
    uu_grid = 0.5 + xx / (2.0 * R_UV)
    vv_grid = 0.5 + yy / (2.0 * R_UV)
    in_back_swatch = np.hypot(uu_grid - BACK_SWATCH_UV[0], vv_grid - BACK_SWATCH_UV[1]) < (BACK_SWATCH_R + 0.03)
    in_adapter_swatch = np.hypot(uu_grid - ADAPTER_SWATCH_UV[0], vv_grid - ADAPTER_SWATCH_UV[1]) < (ADAPTER_SWATCH_R + 0.03)

    is_adapter = (rr < (R_BORE - 0.00005)) | in_adapter_swatch
    is_bore_bevel = (rr >= R_BORE - 0.00005) & (rr < R_BORE + chamfer_w + 0.0001)
    is_rim_bevel = (rr >= r_rim_face - 0.0002) & (rr < r_shelf + 0.0002)
    is_teeth = (rr >= r_shelf) & (~in_back_swatch) & (~in_adapter_swatch)

    # Calm concentric CNC lathe turning sheen + soft bead-blasted anodizing (anti-shimmer!)
    rng = np.random.default_rng(42100 + seed_offset)
    lathe_1 = np.sin(rr * (2.0 * math.pi / 0.00145)) * 0.45
    lathe_2 = np.sin(rr * (2.0 * math.pi / 0.00290) + 1.2) * 0.35
    lathe_3 = np.sin(rr * (2.0 * math.pi / 0.00540) + 0.5) * 0.20
    lathe_raw = lathe_1 + lathe_2 + lathe_3
    tooth_damp = np.where(is_teeth, 0.12, 1.0).astype(np.float32)
    lathe_wave = np.where(in_back_swatch | in_adapter_swatch, lathe_raw * 0.35, lathe_raw * tooth_damp)

    aniso = np.where(in_back_swatch | in_adapter_swatch, 0.0,
                     0.024 * np.sin(ang * 2.0 + 0.55) + 0.011 * np.cos(ang * 4.0)).astype(np.float32)

    noise_raw = rng.normal(0.0, 1.0, (HI // 2, HI // 2)).astype(np.float32)
    noise_img = Image.fromarray(np.clip(noise_raw * 30.0 + 128.0, 0, 255).astype(np.uint8), mode="L")
    noise_img = noise_img.filter(ImageFilter.GaussianBlur(radius=1.35)).resize((HI, HI), Image.BILINEAR)
    grain = (np.array(noise_img, dtype=np.float32) - 128.0) / 128.0

    # Laser-etched / CNC-engraved graphic mask (strictly on front disc, zero bleed into corner swatches)
    etch_mask = build_laser_etch_mask(key, HI)
    etch_mask = np.where(in_back_swatch | in_adapter_swatch, 0.0, etch_mask)

    # Shared 512x512 RGB Normal Map (OpenGL +Y, calm micro-lathe + crisp step groove + recessed laser etch)
    etch_depth = 0.000032 if design["subtle_etch"] else 0.000020
    height = lathe_wave * 0.000007 + grain * 0.000005 - etch_mask * etch_depth
    groove_dist = np.abs(rr - r_step_mid)
    step_depth = 0.000046 if key in ("snafo_ola", "unite_rotary") else 0.000034
    height -= np.where(in_back_swatch | in_adapter_swatch, 0.0,
                       np.exp(-((groove_dist / 0.00040) ** 2)) * step_depth)

    pix_m = (2.0 * R_UV) / HI
    dh_dx = np.gradient(height, pix_m, axis=1)
    dh_dy = np.gradient(height, pix_m, axis=0)
    strength = 0.85
    nx = -dh_dx * strength
    ny = +dh_dy * strength
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len; ny *= inv_len; nz *= inv_len

    nrm_hi = np.stack([
        np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8),
        np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8),
        np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)
    nrm_path = TEX_DIR / f"classic_{key}_nrm.png"
    Image.fromarray(nrm_hi, mode="RGB").resize((OUT_NRM, OUT_NRM), Image.LANCZOS).save(nrm_path)

    # Ambient Occlusion (bore chamfer, outer step groove, tooth roots, bolt holes; clean neutral on back swatch)
    ao = np.ones((HI, HI), dtype=np.float32) * 0.96
    ao -= np.exp(-((np.abs(rr - R_BORE) / 0.00075) ** 2)) * 0.22
    ao -= np.exp(-((np.abs(rr - r_step_mid) / 0.00062) ** 2)) * 0.17
    ao -= np.exp(-((np.abs(rr - R_ROOT) / 0.00110) ** 2)) * 0.14
    for (bu, bv, br) in meta.get("bolt_centers", []):
        r_b = np.hypot(xx - bu, yy - bv)
        ao -= np.exp(-((np.abs(r_b - br) / 0.00080) ** 2)) * 0.16
    ao = np.where(is_adapter, ao * 0.85, ao)
    ao = np.where(in_back_swatch, 0.94, ao)
    ao = np.clip(ao, 0.58, 1.0)

    # Raw CNC chamfered tooth tips mask for Hero Baseline Black (matching user_ref02 1:1!)
    # Crisp transition from jet-black anodized tooth flank to raw machined silver crest across r in [48.10 .. 49.35 mm]!
    raw_tip_mask = np.clip((rr - 0.04810) / 0.00125, 0.0, 1.0).astype(np.float32)
    raw_tip_mask = np.where(in_back_swatch | in_adapter_swatch, 0.0, raw_tip_mask)

    out_paths: Dict[str, Dict[str, Path]] = {}
    for cname, cfg in COLORWAYS.items():
        cslug = cfg["slug"]
        base_c = np.array(cfg["base_rgb"], dtype=np.float32)
        bevel_c = np.array(cfg["bevel_rgb"], dtype=np.float32)
        tooth_c = np.array(cfg["tooth_rgb"], dtype=np.float32)
        raw_tip_c = np.array(cfg["raw_tip_rgb"], dtype=np.float32)
        etch_c = np.array(cfg["subtle_etch_rgb"] if design["subtle_etch"] else cfg["etch_rgb"], dtype=np.float32)
        adapter_c = np.array(cfg["adapter_rgb"], dtype=np.float32)

        tone_mod = 1.0 + lathe_wave * 0.028 + aniso + grain * 0.015
        alb = base_c[None, None, :] * tone_mod[:, :, None]

        # Machined bevel lips slightly brighter
        bevel_factor = ((is_rim_bevel | is_bore_bevel) & (~in_back_swatch) & (~in_adapter_swatch)).astype(np.float32)[:, :, None]
        alb = alb * (1.0 - bevel_factor * 0.55) + (bevel_c[None, None, :] * tone_mod[:, :, None]) * (bevel_factor * 0.55)

        # Teeth (plus dramatic raw silver CNC chamfered tips on Hero Baseline Black!)
        if design["raw_silver_tips_on_black"] and cname == "Black":
            rt = raw_tip_mask[:, :, None]
            tooth_col = (
                tooth_c[None, None, :] * tone_mod[:, :, None] * (1.0 - rt)
                + raw_tip_c[None, None, :] * (1.0 + grain * 0.015)[:, :, None] * rt
            )
        else:
            tip_wear = np.clip((rr - (R_TIP - 0.0012)) / 0.0012, 0.0, 1.0)[:, :, None] * 0.18
            tooth_col = tooth_c[None, None, :] * tone_mod[:, :, None] * (1.0 - tip_wear) + bevel_c[None, None, :] * tip_wear
        alb = np.where(is_teeth[:, :, None], tooth_col, alb)

        # Raw 19 mm adapter collar
        ad_col = adapter_c[None, None, :] * (1.0 + lathe_wave * 0.035 + grain * 0.018)[:, :, None]
        alb = np.where(is_adapter[:, :, None], ad_col, alb)

        # Subtle crevice AO
        alb *= (0.86 + 0.14 * ao)[:, :, None]

        # Crisp laser-etched / CNC-engraved typography
        em = etch_mask[:, :, None]
        alb = alb * (1.0 - em) + etch_c[None, None, :] * em

        alb_path = TEX_DIR / f"classic_{key}_{cslug}_alb.png"
        Image.fromarray(np.clip(alb, 0, 255).astype(np.uint8), mode="RGB").resize((OUT_ALB, OUT_ALB), Image.LANCZOS).save(alb_path)

        # 256x256 RGBA HDRP MaskMap (R=Metallic, G=AO, B=0, A=Smoothness)
        met = np.full((HI, HI), cfg["metallic"], dtype=np.float32)
        sm = np.full((HI, HI), cfg["smoothness"], dtype=np.float32) + lathe_wave * 0.020 + grain * 0.012
        sm = np.where((is_rim_bevel | is_bore_bevel) & (~in_back_swatch), cfg["bevel_smooth"] + lathe_wave * 0.014, sm)
        if design["raw_silver_tips_on_black"] and cname == "Black":
            met = met * (1.0 - raw_tip_mask) + 0.94 * raw_tip_mask
            sm = sm * (1.0 - raw_tip_mask) + 0.83 * raw_tip_mask
        met = np.where(is_adapter, 0.92, met)
        sm = np.where(is_adapter, 0.62 + lathe_wave * 0.022, sm)

        e_met = cfg["subtle_etch_metallic"] if design["subtle_etch"] else cfg["etch_metallic"]
        e_sm = cfg["subtle_etch_smooth"] if design["subtle_etch"] else cfg["etch_smooth"]
        met = met * (1.0 - etch_mask) + e_met * etch_mask
        sm = sm * (1.0 - etch_mask) + e_sm * etch_mask

        mask_hi = np.stack([
            np.clip(met * 255.0, 0, 255).astype(np.uint8),
            np.clip(ao * 255.0, 0, 255).astype(np.uint8),
            np.zeros((HI, HI), dtype=np.uint8),
            np.clip(sm * 255.0, 0, 255).astype(np.uint8),
        ], axis=-1)
        mask_path = TEX_DIR / f"classic_{key}_{cslug}_mask.png"
        Image.fromarray(mask_hi, mode="RGBA").resize((OUT_MSK, OUT_MSK), Image.LANCZOS).save(mask_path)

        out_paths[cname] = {"alb": alb_path, "nrm": nrm_path, "mask": mask_path}
    print(f"[ClassicSprockets] Generated PBR set for {design['display']} (512 Alb/Nrm, 256 Mask)")
    return out_paths


# ---------------------------------------------------------------------------
# Cycles Materials, Studio Lighting, FBX Export, 512px Icons, Gauntlet & Cover
# ---------------------------------------------------------------------------
def make_cycles_material(mat_name: str, paths: Dict[str, Path]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Coat Weight"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = bpy.data.images.load(str(paths["alb"]), check_existing=True)
    tex_alb.image.colorspace_settings.name = "sRGB"

    tex_mask = nt.nodes.new("ShaderNodeTexImage")
    tex_mask.image = bpy.data.images.load(str(paths["mask"]), check_existing=True)
    tex_mask.image.colorspace_settings.name = "Non-Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_mask.outputs["Color"], sep.inputs["Color"])

    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.55
    nt.links.new(tex_alb.outputs["Color"], ao_mix.inputs[6])
    nt.links.new(sep.outputs["Green"], ao_mix.inputs[7])
    nt.links.new(ao_mix.outputs[2], bsdf.inputs["Base Color"])

    nt.links.new(sep.outputs["Red"], bsdf.inputs["Metallic"])

    inv_rough = nt.nodes.new("ShaderNodeMath")
    inv_rough.operation = "SUBTRACT"
    inv_rough.inputs[0].default_value = 1.0
    nt.links.new(tex_mask.outputs["Alpha"], inv_rough.inputs[1])
    nt.links.new(inv_rough.outputs["Value"], bsdf.inputs["Roughness"])

    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = bpy.data.images.load(str(paths["nrm"]), check_existing=True)
    tex_nrm.image.colorspace_settings.name = "Non-Color"
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.72
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def configure_cycles(samples: int = 36, res_x: int = 768, res_y: int = 768, transparent: bool = False) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"
    scene.view_settings.exposure = -0.05


def setup_studio_world_and_lights() -> List[bpy.types.Object]:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("ClassicSprocketStudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.045, 0.055, 0.068, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.46)
    e_mid.color = (0.24, 0.27, 0.32, 1.0)
    ramp.color_ramp.elements[1].position = 0.88
    ramp.color_ramp.elements[1].color = (0.80, 0.85, 0.92, 1.0)

    map_z = nt.nodes.new("ShaderNodeMapRange")
    map_z.inputs["From Min"].default_value = -1.0
    map_z.inputs["From Max"].default_value = 1.0
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], map_z.inputs["Value"])
    nt.links.new(map_z.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.98
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    lights: List[bpy.types.Object] = []

    def add_area(name: str, loc: Tuple[float, float, float], target: Tuple[float, float, float], energy: float, size: float, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)

    add_area("KeyLight", (-0.36, 0.22, 0.32), (0, 0, 0), 15.0, 0.24, (1.0, 0.98, 0.95))
    add_area("FillLight", (-0.28, -0.26, -0.10), (0, 0, 0), 6.2, 0.34, (0.86, 0.94, 1.0))
    add_area("RimLight", (0.20, 0.26, 0.24), (0, 0, 0), 10.5, 0.20, (0.94, 0.98, 1.0))
    add_area("TopStrip", (-0.12, 0.0, 0.38), (0, 0, 0), 5.2, 0.28, (1.0, 1.0, 1.0))
    return lights


def point_camera(cam: bpy.types.Object, loc: Tuple[float, float, float], target: Tuple[float, float, float], lens: float = 82.0) -> None:
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.005
    cam.data.clip_end = 10.0


def orient_upright(obj: bpy.types.Object) -> None:
    """Rotate bike-space sprocket so 12 o'clock (+v_m) is +Z_b (UP) and 3 o'clock (+u_m) is -Y_b (RIGHT from -X cam)."""
    obj.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")


def export_fbx_clean(obj: bpy.types.Object, default_mat: bpy.types.Material) -> Path:
    obj.location = Vector((0.0, 0.0, 0.0))
    obj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
    obj.scale = Vector((1.0, 1.0, 1.0))
    obj.data.materials.clear()
    obj.data.materials.append(default_mat)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    out_fbx = FBX_DIR / f"{obj.name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="Z",
        axis_up="Y",
        bake_space_transform=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="EDGE",
        use_custom_props=False,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )
    print(f"[ClassicSprockets] Exported clean FBX: {out_fbx.name} ({out_fbx.stat().st_size} bytes)")
    return out_fbx


def render_icons_gauntlet_and_cover(
    base_objs: Dict[str, bpy.types.Object],
    mats: Dict[str, Dict[str, bpy.types.Material]],
) -> None:
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new("StudioCam")
    cam = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    lights = setup_studio_world_and_lights()

    # Hide all neutral bike-space master objects during preview rendering
    for o in base_objs.values():
        o.hide_render = True

    # 1. Render all 8 transparent 512x512 RGBA shop icons (rendered at 768x768 then cropped & LANCZOS to 512x512!)
    configure_cycles(samples=32, res_x=768, res_y=768, transparent=True)
    point_camera(cam, (-0.222, -0.064, 0.036), (0.0, 0.0, 0.0), lens=70.0)
    tmp_icon = OUT_DIR / "_tmp_icon.png"

    for design in DESIGNS:
        key = design["key"]
        prev = base_objs[key].copy()
        prev.data = base_objs[key].data.copy()
        prev.hide_render = False
        scene.collection.objects.link(prev)
        orient_upright(prev)
        prev.location = Vector((-X_CHAIN, 0.0, 0.0))

        for cname in ("Black", "Silver"):
            prev.data.materials.clear()
            prev.data.materials.append(mats[key][cname])
            scene.render.filepath = str(tmp_icon)
            bpy.ops.render.render(write_still=True)
            im = Image.open(tmp_icon).convert("RGBA")
            bbox = im.getbbox()
            if bbox:
                pad = 26
                x0 = max(0, bbox[0] - pad)
                y0 = max(0, bbox[1] - pad)
                x1 = min(im.width, bbox[2] + pad)
                y1 = min(im.height, bbox[3] + pad)
                side = max(x1 - x0, y1 - y0)
                sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
                sq.paste(im.crop((x0, y0, x1, y1)), ((side - (x1 - x0)) // 2, (side - (y1 - y0)) // 2))
                im_512 = sq.resize((512, 512), Image.LANCZOS)
            else:
                im_512 = im.resize((512, 512), Image.LANCZOS)
            icon_out = ICON_DIR / f"{design['prefix']}_{cname}_Icon.png"
            im_512.save(icon_out)
            print(f"[ClassicSprockets] Rendered 512x512 RGBA icon: {icon_out.name}")

        bpy.data.objects.remove(prev, do_unlink=True)
    if tmp_icon.exists():
        tmp_icon.unlink()

    # 2. Render 8-panel (4x2) Visual Gauntlet Sheet:
    #    Row 0: Front Straight-on Silhouettes of ALL 4 designs in Black (1:1 comparison vs user_ref01..04!)
    #    Row 1: Tight 3/4 Macro Closeups (alternating Black & Silver) highlighting CNC chamfers, teeth & laser etch!
    configure_cycles(samples=24, res_x=640, res_y=560, transparent=False)

    bpy.ops.mesh.primitive_plane_add(size=1.4, location=(0.06, 0.0, 0.0), rotation=(0.0, math.radians(90.0), 0.0))
    bg_plane = bpy.context.active_object
    bg_mat = bpy.data.materials.new("StudioBackdrop")
    bg_mat.use_nodes = True
    bnt = bg_mat.node_tree
    bnt.nodes.clear()
    b_out = bnt.nodes.new("ShaderNodeOutputMaterial")
    b_em = bnt.nodes.new("ShaderNodeEmission")
    b_em.inputs["Color"].default_value = (0.025, 0.030, 0.038, 1.0)
    b_em.inputs["Strength"].default_value = 1.0
    bnt.links.new(b_em.outputs["Emission"], b_out.inputs["Surface"])
    bg_plane.data.materials.append(bg_mat)
    bg_plane.visible_glossy = False
    bg_plane.visible_diffuse = False

    # Bright neutral white backdrop plane option for straight-on silhouette row (matches studio product refs!)
    bg_white_mat = bpy.data.materials.new("WhiteBackdrop")
    bg_white_mat.use_nodes = True
    wnt = bg_white_mat.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputMaterial")
    w_em = wnt.nodes.new("ShaderNodeEmission")
    w_em.inputs["Color"].default_value = (0.76, 0.78, 0.81, 1.0)
    w_em.inputs["Strength"].default_value = 1.0
    wnt.links.new(w_em.outputs["Emission"], w_out.inputs["Surface"])

    row0_panels: List[Tuple[str, Image.Image]] = []
    row1_panels: List[Tuple[str, Image.Image]] = []
    tmp_p = OUT_DIR / "_tmp_panel.png"

    for idx, design in enumerate(DESIGNS):
        key = design["key"]
        prev = base_objs[key].copy()
        prev.data = base_objs[key].data.copy()
        prev.hide_render = False
        scene.collection.objects.link(prev)
        orient_upright(prev)
        prev.location = Vector((-X_CHAIN, 0.0, 0.0))

        # Row 0: Straight-on Front Ortho Black on bright light-grey studio backdrop (instant 1:1 photo silhouette check!)
        bg_plane.data.materials[0] = bg_white_mat
        prev.data.materials.clear()
        prev.data.materials.append(mats[key]["Black"])
        point_camera(cam, (-0.340, 0.0, 0.0), (0.0, 0.0, 0.0), lens=88.0)
        scene.render.filepath = str(tmp_p)
        bpy.ops.render.render(write_still=True)
        row0_panels.append((f"{idx+1}. {design['display']} 25T - BLACK FRONT", Image.open(tmp_p).convert("RGB")))

        # Row 1: Tight 3/4 Macro Closeup on dark studio backdrop (Black for Hero/Unite, Silver for Fend/Snafo, or Silver/Black!)
        bg_plane.data.materials[0] = bg_mat
        macro_color = "Black" if key in ("hero_baseline", "unite_rotary") else "Silver"
        prev.data.materials.clear()
        prev.data.materials.append(mats[key][macro_color])
        point_camera(cam, (-0.236, -0.098, 0.036), (0.0, 0.0, 0.002), lens=80.0)
        bpy.ops.render.render(write_still=True)
        row1_panels.append((f"MACRO 3/4 - {design['display']} ({macro_color.upper()})", Image.open(tmp_p).convert("RGB")))

        bpy.data.objects.remove(prev, do_unlink=True)

    if tmp_p.exists():
        tmp_p.unlink()

    # Compose 4x3 Gauntlet Sheet (2560 x 1680): Row 0 = real user refs, Row 1 = Black Front 3D, Row 2 = 3/4 Macro CNC!
    gauntlet = Image.new("RGB", (2560, 1680), (14, 16, 20))
    gd = ImageDraw.Draw(gauntlet)
    f_cap = ImageFont.truetype(FONT_TECH, 21)

    for col, design in enumerate(DESIGNS):
        # Row 0: Real Reference Photo crop
        ref_panel = Image.new("RGB", (640, 560), (242, 244, 246))
        ref_path = REF_DIR / design["ref_file"]
        if ref_path.exists():
            im_r = Image.open(ref_path).convert("RGB")
            rw, rh = im_r.size
            x0, y0, x1, y1 = design["ref_crop"]
            cr = im_r.crop((int(rw * x0), int(rh * y0), int(rw * x1), int(rh * y1)))
            cr.thumbnail((510, 500), Image.LANCZOS)
            ref_panel.paste(cr, ((640 - cr.width) // 2, 42 + (510 - cr.height) // 2))
        px = col * 640
        gauntlet.paste(ref_panel, (px, 0))
        gd.rectangle((px, 0, px + 640, 34), fill=(12, 16, 22))
        gd.text((px + 12, 6), f"REF {col+1}: {design['ref_file'].replace('user_ref0', '#').replace('.jpg', '').upper()}", font=f_cap, fill=(140, 225, 255))
        gd.rectangle((px, 0, px + 639, 559), outline=(44, 54, 68), width=2)

        # Row 1: 3D Black Front
        title1, pim1 = row0_panels[col]
        gauntlet.paste(pim1, (px, 560))
        gd.rectangle((px, 560, px + 640, 594), fill=(12, 16, 22))
        gd.text((px + 12, 566), title1, font=f_cap, fill=(232, 242, 248))
        gd.rectangle((px, 560, px + 639, 1119), outline=(44, 54, 68), width=2)

        # Row 2: 3/4 Macro
        title2, pim2 = row1_panels[col]
        gauntlet.paste(pim2, (px, 1120))
        gd.rectangle((px, 1120, px + 640, 1154), fill=(12, 16, 22))
        gd.text((px + 12, 1126), title2, font=f_cap, fill=(215, 238, 250))
        gd.rectangle((px, 1120, px + 639, 1679), outline=(44, 54, 68), width=2)

    gauntlet_path = OUT_DIR / "classic_sprockets_gauntlet.png"
    gauntlet.save(gauntlet_path)
    print(f"[ClassicSprockets] Saved 12-panel comparison gauntlet: {gauntlet_path}")

    # 3. Render 1920x1080 Mod.io Cover showcasing ALL 4 Classic Sprockets (alternating Black & Silver hero lineup!)
    bpy.data.objects.remove(bg_plane, do_unlink=True)

    bpy.ops.mesh.primitive_plane_add(size=2.6, location=(0.0, 0.0, -0.056))
    floor = bpy.context.active_object
    f_mat = bpy.data.materials.new("CoverFloor")
    f_mat.use_nodes = True
    fb = f_mat.node_tree.nodes.get("Principled BSDF")
    fb.inputs["Base Color"].default_value = (0.024, 0.029, 0.037, 1.0)
    fb.inputs["Roughness"].default_value = 0.22
    fb.inputs["Specular IOR Level"].default_value = 0.6
    floor.data.materials.append(f_mat)

    bpy.ops.mesh.primitive_plane_add(size=3.0, location=(0.28, 0.0, 0.0), rotation=(0.0, math.radians(90.0), 0.0))
    cov_bg = bpy.context.active_object
    cov_bg.data.materials.append(bg_mat)
    cov_bg.visible_glossy = False
    cov_bg.visible_diffuse = False

    # Place all 4 designs across the cover in an overlapping dramatic hero fan (with paired Silver/Black shadows behind!)
    # Camera sits on -X looking toward +X: +Y_b is LEFT, -Y_b is RIGHT!
    cover_placements = [
        # Back-row Silver shadow accents (subtle offset behind each Black hero so ALL 8 variants shine!)
        ("fend_omicron",  "Silver", ( 0.036, +0.168,  0.008), (math.radians(90.0), math.radians(-8.0), math.radians(-18.0))),
        ("hero_baseline", "Silver", ( 0.032, +0.058,  0.012), (math.radians(90.0), math.radians(-7.0), math.radians(-8.0))),
        ("snafo_ola",     "Silver", ( 0.032, -0.058,  0.012), (math.radians(90.0), math.radians(-7.0), math.radians(+8.0))),
        ("unite_rotary",  "Silver", ( 0.036, -0.168,  0.008), (math.radians(90.0), math.radians(-8.0), math.radians(+18.0))),
        # Front-row Hero Lineup: Black / Silver contrast so every single CNC cutout pops cleanly!
        ("fend_omicron",  "Black",  (-0.014, +0.148, -0.008), (math.radians(90.0), math.radians(-6.0), math.radians(-14.0))),
        ("hero_baseline", "Black",  (-0.020, +0.049, -0.006), (math.radians(90.0), math.radians(-5.0), math.radians(-5.0))),
        ("snafo_ola",     "Black",  (-0.020, -0.049, -0.006), (math.radians(90.0), math.radians(-5.0), math.radians(+5.0))),
        ("unite_rotary",  "Black",  (-0.014, -0.148, -0.008), (math.radians(90.0), math.radians(-6.0), math.radians(+14.0))),
    ]
    cover_objs = []
    for dkey, cname, loc, rot in cover_placements:
        co = base_objs[dkey].copy()
        co.data = base_objs[dkey].data.copy()
        co.hide_render = False
        scene.collection.objects.link(co)
        co.location = Vector(loc)
        co.rotation_euler = Euler(rot, "XYZ")
        co.data.materials.clear()
        co.data.materials.append(mats[dkey][cname])
        cover_objs.append(co)

    configure_cycles(samples=32, res_x=1920, res_y=1080, transparent=False)
    point_camera(cam, (-0.675, 0.0, 0.056), (0.0, 0.0, -0.002), lens=56.0)
    tmp_cov = OUT_DIR / "_tmp_cover.png"
    scene.render.filepath = str(tmp_cov)
    bpy.ops.render.render(write_still=True)

    cov = Image.open(tmp_cov).convert("RGBA")
    overlay = Image.new("RGBA", cov.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(190):
        a = int(175 * (1.0 - y / 190.0))
        od.line([(0, y), (1920, y)], fill=(6, 9, 14, a))
    for y in range(145):
        a = int(185 * (y / 145.0))
        od.line([(0, 1080 - 145 + y), (1920, 1080 - 145 + y)], fill=(6, 9, 14, a))

    f_title = ImageFont.truetype(FONT_IMPACT, 64)
    f_sub = ImageFont.truetype(FONT_TECH, 27)
    f_spec = ImageFont.truetype(FONT_BOLD, 23)
    od.text((64, 38), "CLASSIC 25T CNC SPROCKETS PACK", font=f_title, fill=(244, 248, 252, 255))
    od.rectangle((64, 116, 860, 121), fill=(212, 220, 230, 255))
    od.text((64, 134), "FEND OMICRON  //  HERO BASELINE  //  SNAFO OLA  //  UNITE ROTARY", font=f_sub, fill=(192, 206, 222, 242))
    od.text((64, 1004), "8 ITEMS: 4 CLASSIC 25T CNC DESIGNS  x  ANODIZED BLACK & RAW CNC SILVER", font=f_spec, fill=(214, 224, 236, 238))
    od.text((1512, 1004), "25T  |  1/8\"  |  6061-T6 CNC", font=f_spec, fill=(235, 240, 246, 245))

    cov_final = Image.alpha_composite(cov, overlay).convert("RGB")
    cover_path = OUT_DIR / "ClassicSprocketsPack_cover_1920x1080.png"
    cov_final.save(cover_path)
    if tmp_cov.exists():
        tmp_cov.unlink()
    print(f"[ClassicSprockets] Saved 1920x1080 cover: {cover_path}")

    for o in cover_objs + [floor, cov_bg, cam] + lights:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in base_objs.values():
        o.hide_render = False


def main() -> None:
    print("[ClassicSprockets] === Starting Blender 5.3 Generator (4 Classic 25T CNC Sprockets x 2 Colorways) ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)

    base_objs: Dict[str, bpy.types.Object] = {}
    mats: Dict[str, Dict[str, bpy.types.Material]] = {}

    for idx, design in enumerate(DESIGNS):
        key = design["key"]
        tex_paths = generate_design_textures(design, seed_offset=idx * 37)
        obj = build_sprocket_mesh(design)
        base_objs[key] = obj
        mats[key] = {
            cname: make_cycles_material(f"ClassicSprocket_{design['brand']}_{design['model']}_{cname}_Mat", tex_paths[cname])
            for cname in ("Black", "Silver")
        }
        export_fbx_clean(obj, mats[key]["Black"])

    # Save clean Blender 5.3 master scene containing all 4 neutral bike-space meshes + materials
    blend_path = ROOT / "classic_sprockets_master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[ClassicSprockets] Saved master .blend: {blend_path}")

    # Render all 8 transparent 512x512 shop icons, 12-panel comparison gauntlet, and 1920x1080 cover
    render_icons_gauntlet_and_cover(base_objs, mats)

    print("[ClassicSprockets] === Blender 5.3 Generation COMPLETE ===")


if __name__ == "__main__":
    main()
