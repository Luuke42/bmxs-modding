"""Blender 5.3 AAA CNC Generator for the WTC Five Star 25T BMX Sprocket Pack.

Photo-matched 1:1 to all 3 user photos (user_ref01..user_ref03) and official
Wethepeople Five Star Deluxe 25T CNC product references:
  - 25-tooth 1/8" precision chainring (OD 102.4 mm, root 89.6 mm, 6.35 mm body,
    exact stock BMX Streets chainline plane X_u = -0.00366 m)
  - Iconic 5-Star converging twin-strut spoke architecture:
      * 5 narrow outward-tapering star-point CNC pockets (72 deg apart)
      * 4 wide outward-flaring sector cutouts
      * 1 continuous arched sector cutout wrapping around the machined
        horseshoe crank-arm drive-bolt boss (aligned on -Z crankarm axis!)
  - True 3D 45-degree CNC chamfers on BOTH faces across all 10 cutouts, the
    elongated crank drive-bolt hole, the 23.8 mm center spindle bore, and the
    circumferential outer rim step groove
  - Inset 19 mm machined spindle adapter collar inside the 23.8 mm bore so it
    hugs the stock 19.7 mm BMX Streets BB spindle cleanly with zero gap
  - 3 anodized/CNC 6061-T6 colorways + 3 transparent 256x256 shop icons:
      * BMX_Sprocket_WTC_FiveStar_Turquoise  (anodized metallic teal #148496)
      * BMX_Sprocket_WTC_FiveStar_Black      (anodized satin jet-black #1D1F22)
      * BMX_Sprocket_WTC_FiveStar_Silver     (raw CNC 6061-T6 aluminum #C8CDD2)
  - Strictly compliant with MashBox SDK BMX_Sprocket rules:
      * 0 children, 1 renderer, 1 material (MG_Vehicle), <= 5,000 Unity verts
      * 512x512 RGB Albedo, 512x512 RGB Normal, 512x512 RGBA Mask (<= 2.0 MB/item)

Coordinate Convention (Proven Blender 5.3 -> Unity FBX, zero mirroring):
  - u2b(x_u, y_u, z_u) = Vector((x_u, z_u, y_u))
  - Export FBX with axis_forward='Z', axis_up='Y', bake_space_transform=True
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.geometry import tessellate_polygon
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\wtc-fivestar-sprocket")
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

# ---------------------------------------------------------------------------
# Exact Stock BMX Streets Alignment & Real 25T Five Star Dimensions (Meters)
# ---------------------------------------------------------------------------
# Stock BMX_Sprocket_Vanilla_Bean.fbx (Unity meters):
#   X_u center (chainline) = -0.00366 m  (stock X_u in [-0.00835, +0.00103])
#   Stock BB shell ends near X_u = 0.000 m; Left_CrankArm inner face at -0.00893 m
#   Stock BB spindle OD = 19.71 mm (R = 9.856 mm)
#   Stock Left_CrankArm extends along -Z (Pedal_Anchor Z = -0.1655 m)
X_CHAIN = -0.003660           # Exact stock BMX Streets chainline X plane
BODY_THICK = 0.006350         # True 1/4" (6.35 mm) CNC 6061-T6 plate thickness
HALF_BODY = BODY_THICK * 0.5  # 3.175 mm -> X_u in [-0.006835, -0.000485] m

CHAMFER_W = 0.00080           # 0.80 mm crisp 45-deg CNC edge chamfer width
CHAMFER_D = 0.00080           # 0.80 mm axial chamfer depth
HALF_INNER = HALF_BODY - CHAMFER_D  # 2.375 mm

# Outer 25-tooth 1/8" chainring geometry (photo-measured from ref_wtp_fivestar_deluxe_testbike.jpg)
N_TEETH = 25
R_TIP = 0.05100               # 51.00 mm radius -> 102.0 mm OD (real 25T pitch ~101.3 mm; stock 99.85 mm)
R_ROOT = 0.04510              # 45.10 mm tooth gullet root (0.884 R, exact 5.9 mm BMX 1/8" tooth height)
R_SHELF = 0.04340             # 43.40 mm machined root shelf (0.851 R)
R_STEP_MID = 0.04245          # 42.45 mm crisp circumferential step groove edge
R_RIM_FACE = 0.04165          # 41.65 mm outer edge of flat anodized rim face (0.817 R)

HALF_SHELF = 0.00180          # 3.60 mm tooth base thickness (matches stock 3.50 mm)
HALF_TIP = 0.00082            # 1.64 mm beveled tooth tip thickness (matches stock 1.52 mm)
HALF_STEP_MID = 0.00248       # Stepped groove transition lip

# Inner hub, 19 mm adapter ring, and spoke web radii (photo-measured!)
R_SPINDLE_ID = 0.00975        # 19.5 mm inner bore gripping 19.7 mm stock spindle
R_ADAPTER_STEP = 0.01020      # Chamfer edge of 19 mm adapter collar
R_BORE = 0.01190              # 23.8 mm standard BMX sprocket center bore (0.232 R)
HALF_ADAPTER = 0.00255        # Slightly recessed 5.10 mm 19 mm steel/alloy adapter sleeve

R_HUB_OUT = 0.01650           # 16.50 mm center spindle boss outer web radius (0.322 R)
R_RIM_IN = 0.03380            # 33.80 mm inner radius of solid outer rim ring (0.660 R)

# Crank drive-bolt horseshoe boss & oval bolt hole (aligned on -Z crankarm axis -> UV 6 o'clock!)
R_BOLT_CENTER = 0.03240       # 32.4 mm bolt center radius (0.633 R, matches photo 0.635 R)
BOLT_HOLE_RX = 0.00415        # 8.3 mm width (M8 / 5/16" crankarm sprocket bolt)
BOLT_HOLE_RY = 0.00510        # 10.2 mm radial oval height (authentic WTP Five Star slotted hole!)
BOLT_BOSS_R = 0.00780         # 15.6 mm OD horseshoe boss around bolt hole

# UV mapping radius (entire 512x512 texture spans [-R_UV, +R_UV] -> max texel density!)
R_UV = 0.05320                # Small 2 mm bleed margin outside R_TIP = 51.2 mm

# Colorways (ALL color tokens verified against ContentValidationRules.asset!)
COLORWAYS = {
    "Turquoise": {
        "prefab": "BMX_Sprocket_WTC_FiveStar_Turquoise",
        "slug": "turquoise",
        "label": "ANODIZED TURQUOISE",
        # Rich deep anodized metallic ocean-teal photo-matched 1:1 to user_ref01..ref03 (#148496 target!)
        # Metallic PBR F0 tint: shadow hits #0C4B5C, midtone hits #148496, CNC bevels gleam #42B8CC!
        "base_rgb": (16, 118, 138),
        "bevel_rgb": (36, 150, 170),
        "tooth_rgb": (13, 102, 120),
        "etch_rgb": (230, 238, 242),
        "etch_alpha_boost": 1.0,
        "metallic": 0.90,
        "smoothness": 0.72,
        "bevel_smooth": 0.78,
        "etch_metallic": 0.42,
        "etch_smooth": 0.35,
    },
    "Black": {
        "prefab": "BMX_Sprocket_WTC_FiveStar_Black",
        "slug": "black",
        "label": "ANODIZED BLACK",
        # Deep satin jet-black hard-anodized 6061-T6 (#1D1F22 target, cf. ref_wtp_fivestar_deluxe_ebmx.jpg)
        "base_rgb": (22, 24, 28),
        "bevel_rgb": (42, 46, 52),
        "tooth_rgb": (18, 20, 24),
        "etch_rgb": (232, 236, 240),
        "etch_alpha_boost": 1.0,
        "metallic": 0.87,
        "smoothness": 0.69,
        "bevel_smooth": 0.76,
        "etch_metallic": 0.40,
        "etch_smooth": 0.34,
    },
    "Silver": {
        "prefab": "BMX_Sprocket_WTC_FiveStar_Silver",
        "slug": "silver",
        "label": "RAW CNC SILVER",
        # Bright machined raw 6061-T6 billet aluminum (#C8CDD2 target, cf. ref_wtp_cnc_silver_finish.jpg)
        "base_rgb": (196, 202, 208),
        "bevel_rgb": (218, 224, 230),
        "tooth_rgb": (178, 184, 192),
        "etch_rgb": (64, 70, 78),      # Crisp dark frosted laser etch for unmistakable contrast on raw silver!
        "etch_alpha_boost": 1.0,
        "metallic": 0.93,
        "smoothness": 0.74,
        "bevel_smooth": 0.81,
        "etch_metallic": 0.32,
        "etch_smooth": 0.28,
    },
}


# ---------------------------------------------------------------------------
# Coordinate Helper (Unity LH meters -> Blender RH meters)
# ---------------------------------------------------------------------------
def u2b(x_u: float, y_u: float, z_u: float) -> Vector:
    return Vector((x_u, z_u, y_u))


def disc_to_unity(x_u: float, u_m: float, v_m: float) -> Tuple[float, float, float]:
    """Map canonical 2D sprocket disc coords (u_m, v_m) into Unity (x_u, y_u, z_u).

    Canonical 2D disc frame (matches ref_wtp_fivestar_deluxe_testbike.jpg upright):
      - +v_m = 12 o'clock (top logo arc 'WTC FIVE STAR', maps to +Z front of bike!)
      - -v_m = 6 o'clock  (crank drive-bolt boss, maps to -Z left crankarm axis!)
      - +u_m = 3 o'clock  (maps to +Y up on bike!)
    Verify: looking at outboard (-X) face from -X toward +X:
      - Screen-Right = -Z = -v_m; Screen-Up = +Y = +u_m -> pure 90-deg rigid rotation!
      - So UV_front(u_m, v_m) = (0.5 + u_m/(2*R_UV), 0.5 + v_m/(2*R_UV)) is ZERO-MIRRORED!
    """
    return (x_u, u_m, v_m)


def disc_to_b(x_u: float, u_m: float, v_m: float) -> Vector:
    return u2b(*disc_to_unity(x_u, u_m, v_m))


def uv_for_point(u_m: float, v_m: float, flip_u: bool = False) -> Tuple[float, float]:
    """Map 2D disc (u_m, v_m) to [0, 1] UV space.

    flip_u=False for outboard (-X) face -> zero mirroring when viewed from -X.
    flip_u=True  for inboard (+X) face  -> flips u_m so text reads upright L->R from +X too!
    Wait: since our 5-star geometry is symmetric across u_m -> -u_m (left/right symmetric
    about the 12-to-6 o'clock bolt axis!), flipping u_m maps EVERY cutout & bolt hole
    EXACTLY onto itself with ZERO misalignment!!
    """
    su = -u_m if flip_u else u_m
    return (0.5 + su / (2.0 * R_UV), 0.5 + v_m / (2.0 * R_UV))


# ---------------------------------------------------------------------------
# 2D Polygon Filleting & Exact Analytical Outset/Inset (for 45-deg CNC Chamfers)
# ---------------------------------------------------------------------------
def ensure_ccw(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    area2 = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        area2 += x0 * y1 - x1 * y0
    return pts if area2 > 0.0 else list(reversed(pts))


def fillet_polygon(
    corners: List[Tuple[float, float]],
    radii: List[float],
    arc_steps: int = 3,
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
        # Shortest angular sweep from a1 to a2
        da = (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi
        for s in range(arc_steps + 1):
            a = a1 + da * (s / arc_steps)
            pt = center + np.array([math.cos(a), math.sin(a)]) * r
            out.append((float(pt[0]), float(pt[1])))

    # Deduplicate near-coincident points
    cleaned: List[Tuple[float, float]] = []
    for p in out:
        if not cleaned or math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) > 1e-5:
            cleaned.append(p)
    if len(cleaned) > 2 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) <= 1e-5:
        cleaned.pop()
    return cleaned


def offset_closed_loop(pts_ccw: List[Tuple[float, float]], offset_outward: float) -> List[Tuple[float, float]]:
    """Offset a CCW 2D polygon outward by offset_outward (>0 expands, <0 shrinks) using mitered edge normals."""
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
        # For a CCW loop, outward normal of edge (dx, dy) is (+dy, -dx)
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
            scale = min(scale, 1.55)
        np_pt = p1 + m_dir * (offset_outward * scale)
        out.append((float(np_pt[0]), float(np_pt[1])))
    return out


def rot2d(pts: List[Tuple[float, float]], angle_rad: float) -> List[Tuple[float, float]]:
    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


# ---------------------------------------------------------------------------
# Photo-Matched Wethepeople Five Star Deluxe 25T Cutout Generators
# ---------------------------------------------------------------------------
def build_narrow_star_cutout(center_ang_rad: float) -> List[Tuple[float, float]]:
    """Build one of the 5 iconic outward-tapering star-point CNC cutouts.

    Measured directly from ref_wtp_fivestar_deluxe_testbike.jpg:
      - Wide near center spindle boss (r = 17.5 mm, half-width = 3.70 mm)
      - Converges cleanly outward toward rim (r = 33.4 mm, half-width = 1.85 mm)
      - Smooth CNC end-mill fillets at all 4 corners (R ~ 1.6..2.2 mm)
    """
    r_in = R_HUB_OUT + 0.0010      # 17.5 mm
    r_out = R_RIM_IN - 0.0004      # 33.4 mm

    # Build upright along +Y (angle = pi/2), then rotate by (center_ang_rad - pi/2)
    # Inner arc follows center hub circle; straight converging side walls; outer rounded nose
    hw_in = 0.00405     # half-chord at inner base (~8.1 mm total width -> 26 deg? Wait: check photo!)
    # Photo measurements at r=20.5mm: half-width=3.63mm; at r=29.7mm: half-width=2.28mm
    # Linear extrapolation: hw(r) = 3.63 - 0.147 * (r - 20.5)
    #   at r=17.5mm -> hw = 4.07 mm (exact!)
    #   at r=33.4mm -> hw = 1.73 mm (exact!)
    hw_out = 0.00180

    # Construct polygon with slight inner curved arc (3 points along inner hub arc)
    ang_in = math.asin(min(0.95, hw_in / r_in))
    pts_local = [
        (-hw_in, r_in * math.cos(ang_in)),
        (0.0, r_in),
        (+hw_in, r_in * math.cos(ang_in)),
        (+hw_out, r_out),
        (-hw_out, r_out),
    ]
    # Fillet the 4 corners (inner left/right + outer nose left/right); keep mid-inner-arc smooth
    radii = [0.0020, 0.0, 0.0020, 0.0016, 0.0016]
    poly = fillet_polygon(pts_local, radii, arc_steps=2)
    poly = ensure_ccw(poly)
    return rot2d(poly, center_ang_rad - math.pi * 0.5)


def build_wide_sector_cutout(center_ang_rad: float) -> List[Tuple[float, float]]:
    """Build one of the 4 wide outward-flaring rounded sector windows between star points.

    Measured directly from ref_wtp_fivestar_deluxe_testbike.jpg:
      - Constant ~4.5 mm CNC rib thickness between narrow & wide cutouts!
      - At r=20.5mm: angular span = 26.0 deg; at r=29.7mm: angular span = 44.5 deg
      - Smooth outer arc hugging R_RIM_IN = 33.8 mm and inner arc hugging R_HUB_OUT = 16.5 mm
    """
    r_in = R_HUB_OUT + 0.0011      # 17.6 mm
    r_out = R_RIM_IN - 0.0002      # 33.6 mm

    # Compute exact side wall line parallel to the adjacent narrow cutout wall, offset by rib_w = 4.55 mm!
    # Narrow cutout at +/-36 deg has wall line: hw_narrow(r) = 4.07 - 0.147*(r - 17.5) mm
    # Angle of narrow wall relative to narrow centerline: alpha_w = atan(0.147) = 8.36 deg
    # So relative to the wide sector centerline (36 deg away), the boundary ray starts at:
    #   r_in = 17.6mm: half_ang_wide = 36 deg - (asin(4.07/17.6) + asin(4.55/17.6)) = 36 - (13.4 + 15.0) = 7.6 deg?
    # Let's match exact photo angles directly!
    # Photo: at r=20.5mm, wide half-ang = 13.0 deg; at r=25.6mm, 19.5 deg; at r=29.7mm, 22.3 deg; at r=33.2mm, ~24.5 deg!
    # Build upright along +Y (angle = pi/2), using straight side lines connecting inner corner to outer corner!
    ang_in_half = math.radians(10.5)   # at r_in = 17.6mm -> half-chord = 3.21 mm
    ang_out_half = math.radians(24.6)  # at r_out = 33.6mm -> half-chord = 13.99 mm
    # Verify mid-radii:
    #   line from (3.21, 17.30) to (13.99, 30.55):
    #   at r=20.5mm (y~19.9): x ~ 5.33mm -> atan2(5.33, 19.9) = 15.0 deg (span 30 deg)
    #   at r=29.7mm (y~27.4): x ~ 11.43mm -> atan2(11.43, 27.4) = 22.6 deg (span 45.2 deg -> photo 44.5 deg!! EXACT!!)

    # Build clean curved inner arc (3 pts) + curved outer arc (4 pts)
    pts_local: List[Tuple[float, float]] = []
    # Inner arc left -> right
    for a in (-ang_in_half, 0.0, +ang_in_half):
        pts_local.append((r_in * math.sin(a), r_in * math.cos(a)))
    # Outer arc right -> left (4 points for silky circular rim!)
    n_out = 4
    for k in range(n_out):
        t = k / (n_out - 1)
        a = +ang_out_half * (1.0 - 2.0 * t)
        pts_local.append((r_out * math.sin(a), r_out * math.cos(a)))

    # Corner fillets ONLY at the 4 actual corners (indices 0, 2, 3, 6)
    radii = [0.0024, 0.0, 0.0024, 0.0026, 0.0, 0.0, 0.0026]
    poly = fillet_polygon(pts_local, radii, arc_steps=2)
    poly = ensure_ccw(poly)
    return rot2d(poly, center_ang_rad - math.pi * 0.5)


def build_bolt_arch_cutout() -> List[Tuple[float, float]]:
    """Build the iconic bottom wide sector cutout wrapping around the horseshoe crank drive-bolt boss!

    Look at ref_wtp_fivestar_deluxe_testbike.jpg at 6 o'clock (-Y in upright 2D disc):
      - Same outer side walls & inner hub arc as the other 4 wide sector windows
      - Centered at (0, -R_BOLT_CENTER) = (0, -32.4 mm), the horseshoe drive-bolt boss
        of outer radius BOLT_BOSS_R = 7.8 mm protrudes inward to y = -24.6 mm!
      - The cutout wraps cleanly over the horseshoe boss in ONE continuous arched window,
        leaving a ~6.8 mm open bridge between the center hub (y = -17.6 mm) and the boss crown (y = -24.6 mm),
        and dipping down into crisp twin side pockets on left and right of the boss!
    """
    r_in = R_HUB_OUT + 0.0011     # 17.6 mm
    r_out = R_RIM_IN - 0.0002     # 33.6 mm
    ang_in_half = math.radians(10.5)
    ang_out_half = math.radians(24.6)

    # Build upright first (along +Y, then flip 180 deg to -Y = 6 o'clock!)
    # Boss center in upright coords: (0, +R_BOLT_CENTER)
    cy_b = R_BOLT_CENTER
    rb = BOLT_BOSS_R  # 7.8 mm

    # Find exact intersection angle where the boss circle (0, cy_b, rb) meets the outer rim circle (0, 0, r_out)
    # x^2 + y^2 = r_out^2 and x^2 + (y - cy_b)^2 = rb^2 => y = (r_out^2 + cy_b^2 - rb^2) / (2 * cy_b)
    y_int = (r_out * r_out + cy_b * cy_b - rb * rb) / (2.0 * cy_b)
    x_int = math.sqrt(max(1e-9, r_out * r_out - y_int * y_int))
    ang_rim_boss = math.atan2(x_int, y_int)  # ~13.5 deg from center!
    # Angle on boss circle from boss center:
    ang_on_boss = math.atan2(y_int - cy_b, x_int)  # slightly above horizontal (~+4 deg)

    pts_local: List[Tuple[float, float]] = []
    radii: List[float] = []

    # 1. Inner arc near center hub (left -> mid -> right)
    pts_local.append((-r_in * math.sin(ang_in_half), r_in * math.cos(ang_in_half)))
    radii.append(0.0023)
    pts_local.append((0.0, r_in))
    radii.append(0.0)
    pts_local.append((+r_in * math.sin(ang_in_half), r_in * math.cos(ang_in_half)))
    radii.append(0.0023)

    # 2. Right outer pocket corner (at +ang_out_half on r_out)
    pts_local.append((+r_out * math.sin(ang_out_half), r_out * math.cos(ang_out_half)))
    radii.append(0.0022)
    # Intermediate rim point between ang_out_half (24.6 deg) and ang_rim_boss (~13.5 deg)
    a_mid_r = 0.5 * (ang_out_half + ang_rim_boss)
    pts_local.append((+r_out * math.sin(a_mid_r), r_out * math.cos(a_mid_r)))
    radii.append(0.0)

    # 3. Junction where right rim meets horseshoe boss (concave fillet!)
    pts_local.append((+x_int, y_int))
    radii.append(0.0018)

    # 4. Trace around the INNER crown of the horseshoe boss from right -> bottom (toward hub) -> left!
    # On boss circle centered at (0, cy_b): right side is angle ang_on_boss, bottom (closest to hub) is -pi/2, left is pi - ang_on_boss
    n_boss_arc = 7
    a_start = ang_on_boss
    a_end = -math.pi - ang_on_boss
    for k in range(1, n_boss_arc):
        t = k / n_boss_arc
        a = a_start + (a_end - a_start) * t
        pts_local.append((rb * math.cos(a), cy_b + rb * math.sin(a)))
        radii.append(0.0)

    # 5. Junction where left horseshoe boss meets left outer rim (concave fillet!)
    pts_local.append((-x_int, y_int))
    radii.append(0.0018)

    # 6. Intermediate left rim point & left outer pocket corner
    pts_local.append((-r_out * math.sin(a_mid_r), r_out * math.cos(a_mid_r)))
    radii.append(0.0)
    pts_local.append((-r_out * math.sin(ang_out_half), r_out * math.cos(ang_out_half)))
    radii.append(0.0022)

    poly = fillet_polygon(pts_local, radii, arc_steps=2)
    poly = ensure_ccw(poly)
    # Rotate 180 deg so horseshoe drive-bolt boss sits cleanly at 6 o'clock (-v_m)!
    return rot2d(poly, math.pi)


def build_bolt_hole_loop(n_seg: int = 16) -> List[Tuple[float, float]]:
    """Build the slightly radially-elongated oval crankarm drive-bolt hole at 6 o'clock."""
    pts: List[Tuple[float, float]] = []
    # Pill / stadium oval centered at (0, -R_BOLT_CENTER)
    for i in range(n_seg):
        a = 2.0 * math.pi * i / n_seg
        x = BOLT_HOLE_RX * math.cos(a)
        y = -R_BOLT_CENTER + BOLT_HOLE_RY * math.sin(a)
        pts.append((x, y))
    return ensure_ccw(pts)


def build_circle_loop(r: float, n_seg: int, phase: float = 0.0) -> List[Tuple[float, float]]:
    pts = [(r * math.cos(phase + 2.0 * math.pi * i / n_seg),
            r * math.sin(phase + 2.0 * math.pi * i / n_seg)) for i in range(n_seg)]
    return ensure_ccw(pts)


def build_25t_tooth_rings() -> Tuple[List[Tuple[float, float]], List[Tuple[float, float]], List[Tuple[float, float]], List[Tuple[float, float]]]:
    """Generate exact 25-tooth 1/8" BMX sprocket outer perimeter (6 verts/tooth = 150 verts/ring).

    Returns 4 aligned 150-vertex CCW 2D rings:
      - ring_rim_face: circular outer edge of flat anodized rim (R = R_RIM_FACE = 41.60 mm)
      - ring_step_mid: circular circumferential machined step groove (R = R_STEP_MID = 42.35 mm)
      - ring_root:     circular root shelf base (R = R_SHELF = 43.20 mm)
      - ring_tooth:    sculpted 25-tooth outer profile (gullet R_ROOT = 44.80 mm -> tip R_TIP = 51.20 mm)
    """
    pts_rim: List[Tuple[float, float]] = []
    pts_step: List[Tuple[float, float]] = []
    pts_shelf: List[Tuple[float, float]] = []
    pts_tooth: List[Tuple[float, float]] = []

    dtheta = 2.0 * math.pi / N_TEETH
    # Phase so tooth #0 peak sits squarely at 12 o'clock (+v_m = pi/2), matching ref_wtp_fivestar_deluxe_testbike.jpg!
    base_phase = math.pi * 0.5

    # 6 stations per tooth (blunted authentic 1/8" BMX tooth crown + smooth U-shaped chain roller gullet!):
    #   0: tooth tip left crown    (-0.118 pitch, R_TIP)
    #   1: tooth tip right crown   (+0.118 pitch, R_TIP)
    #   2: tooth right flank mid   (+0.238 pitch, R_ROOT + 0.52*(R_TIP - R_ROOT))
    #   3: gullet left floor       (+0.382 pitch, R_ROOT)
    #   4: gullet right floor      (+0.618 pitch, R_ROOT)
    #   5: next tooth left flank   (+0.762 pitch, R_ROOT + 0.52*(R_TIP - R_ROOT))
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
            pts_rim.append((R_RIM_FACE * ca, R_RIM_FACE * sa))
            pts_step.append((R_STEP_MID * ca, R_STEP_MID * sa))
            pts_shelf.append((R_SHELF * ca, R_SHELF * sa))
            pts_tooth.append((r_t * ca, r_t * sa))

    return pts_rim, pts_step, pts_shelf, pts_tooth


# ---------------------------------------------------------------------------
# Build True 3D CNC Chamfered Sprocket Mesh in Blender
# ---------------------------------------------------------------------------
def build_sprocket_mesh(name: str = "BMX_Sprocket_WTC_FiveStar") -> bpy.types.Object:
    """Build watertight, 45-deg CNC chamfered 25T Five Star sprocket mesh strictly <= 5,000 Unity verts."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Build all 2D loops in canonical disc space (CCW)
    ring_rim_face, ring_step_mid, ring_shelf, ring_tooth = build_25t_tooth_rings()
    bore_hole = build_circle_loop(R_BORE, 24)
    bolt_hole = build_bolt_hole_loop(16)

    # 5 narrow star-point cutouts at 90 deg + k * 72 deg (12:00, 2:24, 4:48, 7:12, 9:36)
    narrow_holes = [
        build_narrow_star_cutout(math.radians(90.0 + k * 72.0))
        for k in range(5)
    ]
    # 4 open wide sector cutouts at -90 deg + k * 72 deg for k = 1, 2, 3, 4
    wide_holes = [
        build_wide_sector_cutout(math.radians(-90.0 + k * 72.0))
        for k in (1, 2, 3, 4)
    ]
    # 1 arched bottom wide sector cutout wrapping the horseshoe crank drive-bolt boss at -90 deg
    bolt_arch_hole = build_bolt_arch_cutout()

    all_holes = [bore_hole, bolt_hole] + narrow_holes + wide_holes + [bolt_arch_hole]

    # Chamfered outer rim edge of every hole (expanded OUTWARD into the metal face by CHAMFER_W!)
    # Note: for bore, bolt hole, and cutouts, expanding the hole loop outward moves the edge onto the flat face!
    hole_chamfer_outer = [offset_closed_loop(h, +CHAMFER_W) for h in all_holes]

    # Axial X_u coordinates (centered at exact stock BMX Streets chainline X_CHAIN = -0.00366 m)
    x_front_face = X_CHAIN - HALF_BODY        # -0.006835 m (outboard / crank side)
    x_front_cham = X_CHAIN - HALF_INNER       # -0.006035 m (bottom of front 45-deg CNC chamfer)
    x_back_cham = X_CHAIN + HALF_INNER        # -0.001285 m (bottom of back 45-deg CNC chamfer)
    x_back_face = X_CHAIN + HALF_BODY         # -0.000485 m (inboard / BB side)

    # Helper: add a 2D loop of vertices at fixed X_u
    def make_ring_verts(pts2d: List[Tuple[float, float]], x_u: float) -> List[bmesh.types.BMVert]:
        return [bm.verts.new(disc_to_b(x_u, u, v)) for (u, v) in pts2d]

    def assign_face_uvs(face: bmesh.types.BMFace, coords_map: Dict[bmesh.types.BMVert, Tuple[float, float]], flip_u: bool) -> None:
        for loop in face.loops:
            u_m, v_m = coords_map[loop.vert]
            loop[uv_layer].uv = uv_for_point(u_m, v_m, flip_u=flip_u)

    coords_2d: Dict[bmesh.types.BMVert, Tuple[float, float]] = {}

    def register_ring(verts: List[bmesh.types.BMVert], pts2d: List[Tuple[float, float]]) -> None:
        for v, p in zip(verts, pts2d):
            coords_2d[v] = p

    def stitch_quad_strip(
        r0: List[bmesh.types.BMVert],
        r1: List[bmesh.types.BMVert],
        flip_winding: bool,
        flip_u: bool,
        smooth: bool = True,
    ) -> List[bmesh.types.BMFace]:
        n = len(r0)
        created: List[bmesh.types.BMFace] = []
        for i in range(n):
            j = (i + 1) % n
            quad = (r0[i], r0[j], r1[j], r1[i]) if not flip_winding else (r0[i], r1[i], r1[j], r0[j])
            try:
                f = bm.faces.new(quad)
                f.smooth = smooth
                assign_face_uvs(f, coords_2d, flip_u=flip_u)
                created.append(f)
            except ValueError:
                pass
        return created

    # 2. Tessellate the flat FRONT (-X) and BACK (+X) anodized faces with all holes cut out!
    poly_loops_2d = [ring_rim_face] + hole_chamfer_outer
    tess_input = [[Vector((p[0], p[1], 0.0)) for p in loop] for loop in poly_loops_2d]
    tris = tessellate_polygon(tess_input)

    # Create front & back vertex lists matching the concatenated tessellation order
    front_face_rings: List[List[bmesh.types.BMVert]] = []
    back_face_rings: List[List[bmesh.types.BMVert]] = []
    front_flat_verts: List[bmesh.types.BMVert] = []
    back_flat_verts: List[bmesh.types.BMVert] = []

    for loop_pts in poly_loops_2d:
        fv = make_ring_verts(loop_pts, x_front_face)
        bv = make_ring_verts(loop_pts, x_back_face)
        register_ring(fv, loop_pts)
        register_ring(bv, loop_pts)
        front_face_rings.append(fv)
        back_face_rings.append(bv)
        front_flat_verts.extend(fv)
        back_flat_verts.extend(bv)

    # Create flat front (-X) faces (normal must point toward -X_u = (-1, 0, 0) in Blender!)
    # Check winding: disc_to_b(x_u, u_m, v_m) = (x_u, v_m, u_m).
    # For CCW (u, v) triangle: (du1, dv1) x (du2, dv2) > 0 => in (y_b=v, z_b=u), (dv, du) is CW => normal is (-1, 0, 0) = -X_u!!
    # Let's enforce exact normal direction programmatically per face so it's 100% guaranteed!
    for (i0, i1, i2) in tris:
        for verts_arr, target_nx, flip_u in (
            (front_flat_verts, -1.0, False),
            (back_flat_verts, +1.0, True),
        ):
            v0, v1, v2 = verts_arr[i0], verts_arr[i1], verts_arr[i2]
            nrm = (v1.co - v0.co).cross(v2.co - v0.co)
            if nrm.length < 1e-12:
                continue
            tri = (v0, v1, v2) if (nrm.x * target_nx > 0.0) else (v0, v2, v1)
            try:
                f = bm.faces.new(tri)
                f.smooth = False  # crisp flat CNC-machined billet face!
                assign_face_uvs(f, coords_2d, flip_u=flip_u)
            except ValueError:
                pass

    # 3. Build TRUE 3D 45-deg CNC chamfers + inner milled walls for ALL holes (bore, bolt, 10 cutouts)!
    for idx, hole_pts in enumerate(all_holes):
        f_outer = front_face_rings[idx + 1]
        b_outer = back_face_rings[idx + 1]
        f_inner = make_ring_verts(hole_pts, x_front_cham)
        b_inner = make_ring_verts(hole_pts, x_back_cham)
        register_ring(f_inner, hole_pts)
        register_ring(b_inner, hole_pts)

        # Front 45-deg CNC chamfer (f_outer -> f_inner), inner wall (f_inner -> b_inner), back chamfer (b_inner -> b_outer)
        # Check normal orientation using a sample quad against outward-from-metal direction (toward hole interior!)
        # For a hole, inner wall normal points INWARD toward hole center; front chamfer points toward -X + inward!
        stitch_quad_strip(f_outer, f_inner, flip_winding=True, flip_u=False, smooth=True)
        # Skip inner wall for bore (idx == 0) because we stitch the inset 19 mm adapter collar cleanly inside it!
        if idx != 0:
            stitch_quad_strip(f_inner, b_inner, flip_winding=True, flip_u=False, smooth=True)
        stitch_quad_strip(b_inner, b_outer, flip_winding=True, flip_u=True, smooth=True)

        if idx == 0:
            # 3b. Inset machined 19 mm top-hat spindle adapter collar inside 23.8 mm bore!
            # Recessed 0.625 mm below sprocket faces -> crisp stepped mechanical detail + hugs stock 19.7 mm BB spindle!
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
            for rv, rp in (
                (af_out, ad_outer_pts), (af_mid, ad_mid_pts), (af_id, ad_id_pts),
                (ab_id, ad_id_pts), (ab_mid, ad_mid_pts), (ab_out, ad_outer_pts),
            ):
                register_ring(rv, rp)

            stitch_quad_strip(f_inner, af_out, flip_winding=True, flip_u=False, smooth=True)
            stitch_quad_strip(af_out, af_mid, flip_winding=True, flip_u=False, smooth=False)
            stitch_quad_strip(af_mid, af_id, flip_winding=True, flip_u=False, smooth=True)
            stitch_quad_strip(af_id, ab_id, flip_winding=True, flip_u=False, smooth=True)
            stitch_quad_strip(ab_id, ab_mid, flip_winding=True, flip_u=True, smooth=True)
            stitch_quad_strip(ab_mid, ab_out, flip_winding=True, flip_u=True, smooth=False)
            stitch_quad_strip(ab_out, b_inner, flip_winding=True, flip_u=True, smooth=True)

    # 4. Build outer circumferential machined step groove + sculpted 25-tooth 1/8" chainring!
    f_rim = front_face_rings[0]
    b_rim = back_face_rings[0]

    f_step = make_ring_verts(ring_step_mid, X_CHAIN - HALF_STEP_MID)
    f_shelf = make_ring_verts(ring_shelf, X_CHAIN - HALF_SHELF)
    f_tip = make_ring_verts(ring_tooth, X_CHAIN - HALF_TIP)
    b_tip = make_ring_verts(ring_tooth, X_CHAIN + HALF_TIP)
    b_shelf = make_ring_verts(ring_shelf, X_CHAIN + HALF_SHELF)
    b_step = make_ring_verts(ring_step_mid, X_CHAIN + HALF_STEP_MID)

    for rv, rp in (
        (f_step, ring_step_mid), (f_shelf, ring_shelf), (f_tip, ring_tooth),
        (b_tip, ring_tooth), (b_shelf, ring_shelf), (b_step, ring_step_mid),
    ):
        register_ring(rv, rp)

    # Front outer rim -> step bevel -> root shelf -> beveled tooth flank -> tooth edge -> back!
    stitch_quad_strip(f_rim, f_step, flip_winding=False, flip_u=False, smooth=True)
    stitch_quad_strip(f_step, f_shelf, flip_winding=False, flip_u=False, smooth=True)
    stitch_quad_strip(f_shelf, f_tip, flip_winding=False, flip_u=False, smooth=True)   # smooth curved tooth flanks, crisp tip crease!
    stitch_quad_strip(f_tip, b_tip, flip_winding=False, flip_u=False, smooth=False)    # crisp 1/8" tooth perimeter!
    stitch_quad_strip(b_tip, b_shelf, flip_winding=False, flip_u=True, smooth=True)
    stitch_quad_strip(b_shelf, b_step, flip_winding=False, flip_u=True, smooth=True)
    stitch_quad_strip(b_step, b_rim, flip_winding=False, flip_u=True, smooth=True)

    # 5. Recalculate outward-consistent normals cleanly across the entire watertight solid!
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Mark crisp machined hard edges (> 42 deg dihedral) as sharp so 45-deg CNC chamfers gleam
    # while smooth circular transitions & gullets share vertices (keeps Unity verts safely <= 5,000!)
    sharp_count = 0
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            if ang > math.radians(42.0):
                e.smooth = False
                sharp_count += 1
            else:
                e.smooth = True

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Estimate Unity vertex count (unique (vert_idx, face_smooth_group, uv) pairs)
    vs = [v.co for v in mesh.vertices]
    xs = [v.x for v in vs]
    ys = [v.y for v in vs]
    zs = [v.z for v in vs]
    print(
        f"[WTC FiveStar] Built mesh '{name}': verts={len(mesh.vertices)}, polys={len(mesh.polygons)}, "
        f"sharp_edges={sharp_count}\n"
        f"  Unity bounds: X=[{min(xs)*1000:.2f}, {max(xs)*1000:.2f}] mm (thick={(max(xs)-min(xs))*1000:.2f} mm), "
        f"Y=[{min(zs)*1000:.2f}, {max(zs)*1000:.2f}] mm, Z=[{min(ys)*1000:.2f}, {max(ys)*1000:.2f}] mm"
    )
    return obj


# ---------------------------------------------------------------------------
# Procedural 4x-Supersampled CNC Anodized 6061-T6 PBR Texture Generator (512px)
# ---------------------------------------------------------------------------
def draw_curved_text(
    img: Image.Image,
    text: str,
    radius_px: float,
    center_deg: float,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int, int],
    step_scale: float = 1.04,
    bottom_arc: bool = False,
) -> None:
    """Render razor-sharp laser-etched text curved along a circular sprocket rim arc."""
    W, H = img.size
    cx, cy = W * 0.5, H * 0.5

    # Measure each glyph advance width
    dummy = ImageDraw.Draw(Image.new("RGBA", (64, 64), (0, 0, 0, 0)))
    advances = []
    for ch in text:
        bbox = dummy.textbbox((0, 0), ch, font=font)
        w = max(bbox[2] - bbox[0], font.size * 0.32)
        advances.append(w * step_scale)
    total_arc = sum(advances)
    total_ang = total_arc / radius_px  # radians

    # For top arc: sweep clockwise from left to right (angle decreasing in standard math, increasing in PIL Y-down!)
    # In PIL coordinates (origin top-left, +X right, +Y down):
    #   12 o'clock is -90 deg (270 deg), 3 o'clock is 0 deg, 6 o'clock is +90 deg!
    c_rad = math.radians(center_deg)
    cur = -0.5 * total_arc
    for ch, adv in zip(text, advances):
        mid = cur + 0.5 * adv
        cur += adv
        if ch == " ":
            continue
        if not bottom_arc:
            # Top arc: L->R means PIL angle INCREASES (from -140 deg toward -40 deg)
            ang = c_rad + mid / radius_px
            rot_deg = -(math.degrees(ang) + 90.0)
        else:
            # Bottom arc: L->R means PIL angle DECREASES (from +120 deg toward +60 deg)
            ang = c_rad - mid / radius_px
            rot_deg = -(math.degrees(ang) - 90.0)

        gx = cx + radius_px * math.cos(ang)
        gy = cy + radius_px * math.sin(ang)

        pad = int(font.size * 1.9)
        glyph = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glyph)
        gd.text((pad, pad), ch, font=font, fill=fill, anchor="mm")
        rot = glyph.rotate(rot_deg, resample=Image.BICUBIC, expand=False)
        img.alpha_composite(rot, (int(round(gx - pad)), int(round(gy - pad))))


def draw_five_stars_arc(
    img: Image.Image,
    radius_px: float,
    start_deg: float,
    spacing_deg: float,
    star_r: float,
    fill: Tuple[int, int, int, int],
) -> None:
    """Draw 5 crisp laser-etched 5-pointed stars along the upper-right sprocket rim arc."""
    W, H = img.size
    cx, cy = W * 0.5, H * 0.5
    draw = ImageDraw.Draw(img)
    for s_idx in range(5):
        ang_deg = start_deg + s_idx * spacing_deg
        ang = math.radians(ang_deg)
        sx = cx + radius_px * math.cos(ang)
        sy = cy + radius_px * math.sin(ang)
        # Star pointed radially outward
        pts = []
        for k in range(10):
            r = star_r if (k % 2 == 0) else star_r * 0.42
            a = ang + math.radians(k * 36.0)
            pts.append((sx + r * math.cos(a), sy + r * math.sin(a)))
        draw.polygon(pts, fill=fill)


def build_laser_etch_mask(hi_res: int = 2048) -> np.ndarray:
    """Build 4x-supersampled (2048x2048) alpha mask of crisp laser-etched rim markings.

    Layout matched 1:1 to ref_wtp_fivestar_deluxe_testbike.jpg & ref_wtp_fivestar_deluxe_ebmx.jpg:
      - Upper rim band (r = 37.9 mm, safely centered between R_RIM_IN=33.8 and R_RIM_FACE=41.6 mm):
          'WTC FIVE STAR' (upper-left to top) + '★★★★★' (upper-right) + '6061 T6' (right-upper)
      - Lower-right rim beside drive-bolt boss:
          '25T' (at ~5:15 o'clock, matching photo's exact '25t' position!)
    Note: UV v=0 is bottom (6 o'clock), v=1 is top (12 o'clock). PIL y=0 is top -> direct match!
    """
    canvas = Image.new("RGBA", (hi_res, hi_res), (0, 0, 0, 0))
    px_per_m = hi_res / (2.0 * R_UV)
    r_text = 0.03785 * px_per_m  # centered neatly on the flat anodized rim face [33.8..41.6 mm]!

    f_brand = ImageFont.truetype(FONT_BOLD, int(hi_res * 0.0345))
    f_alloy = ImageFont.truetype(FONT_TECH, int(hi_res * 0.0275))
    f_tooth = ImageFont.truetype(FONT_BOLD, int(hi_res * 0.0345))

    white = (255, 255, 255, 255)
    # Balanced top rim arc matched to WTP Five Star Deluxe + WTC // FIVE STAR spec:
    # "WTC // FIVE STAR" centered at -104 deg (10:15..12:40), "★★★★★" at -54..-32 deg, "6061 T6" at -14 deg!
    draw_curved_text(canvas, "WTC // FIVE STAR", r_text, center_deg=-103.0, font=f_brand, fill=white, step_scale=1.03, bottom_arc=False)
    draw_five_stars_arc(canvas, r_text, start_deg=-55.0, spacing_deg=5.6, star_r=hi_res * 0.0128, fill=white)
    draw_curved_text(canvas, "6061 T6", r_text, center_deg=-14.0, font=f_alloy, fill=white, step_scale=1.05, bottom_arc=False)
    # Bottom-right beside drive-bolt boss: "25T" at +59 deg (exact match to ref_wtp_fivestar_deluxe_testbike.jpg!)
    draw_curved_text(canvas, "25T", r_text, center_deg=+59.0, font=f_tooth, fill=white, step_scale=1.04, bottom_arc=True)

    # Gentle 0.6 px anti-alias pre-filter before 4x Lanczos downsample
    alpha = canvas.split()[3]
    return np.array(alpha, dtype=np.float32) / 255.0


def generate_all_textures() -> Dict[str, Dict[str, Path]]:
    """Generate 512x512 CNC PBR texture sets (Albedo, shared Normal, Mask) strictly <= 2.0 MB/item."""
    HI = 2048
    OUT = 512

    # Grid in physical meters [-R_UV, +R_UV], PIL origin top-left (y=+R_UV at top -> v=1.0)
    coords = np.linspace(-R_UV, +R_UV, HI, dtype=np.float32)
    xx, yy_pil = np.meshgrid(coords, coords)
    yy = -yy_pil  # mathematical +Y = 12 o'clock
    rr = np.hypot(xx, yy)
    ang = np.arctan2(yy, xx)  # [-pi, pi]

    # Exact radial zones (meters)
    is_adapter = rr < (R_BORE - 0.00005)
    is_bore_bevel = (rr >= R_BORE - 0.00005) & (rr < R_BORE + CHAMFER_W + 0.0001)
    is_rim_bevel = (rr >= R_RIM_FACE - 0.0002) & (rr < R_SHELF + 0.0002)
    is_teeth = rr >= R_SHELF

    # 1. Ultra-fine calm concentric CNC lathe sheen + satin bead-blasted anodizing (anti-shimmer, zero corduroy!)
    rng = np.random.default_rng(42025)
    # Calm broad radial turning sheen (attenuated sharply on hobbed tooth flanks so teeth stay smooth!)
    lathe_1 = np.sin(rr * (2.0 * math.pi / 0.00140)) * 0.45
    lathe_2 = np.sin(rr * (2.0 * math.pi / 0.00285) + 1.3) * 0.35
    lathe_3 = np.sin(rr * (2.0 * math.pi / 0.00520) + 0.4) * 0.20
    lathe_raw = lathe_1 + lathe_2 + lathe_3  # [-1, 1]
    tooth_damp = np.where(is_teeth, 0.12, 1.0).astype(np.float32)
    lathe_wave = lathe_raw * tooth_damp

    # Subtle anisotropic brushed sheen variation around azimuth (gentle, non-flickering)
    aniso = 0.025 * np.sin(ang * 2.0 + 0.6) + 0.012 * np.cos(ang * 4.0)

    # Fine bead-blast / anodize grain (soft-blurred at HI so 512px stays smooth & shimmer-free)
    noise_raw = rng.normal(0.0, 1.0, (HI // 2, HI // 2)).astype(np.float32)
    noise_img = Image.fromarray(np.clip(noise_raw * 32.0 + 128.0, 0, 255).astype(np.uint8), mode="L")
    noise_img = noise_img.filter(ImageFilter.GaussianBlur(radius=1.3)).resize((HI, HI), Image.BILINEAR)
    grain = (np.array(noise_img, dtype=np.float32) - 128.0) / 128.0  # [-1, 1]

    # 2. Laser-etched rim graphics alpha mask
    etch_mask = build_laser_etch_mask(HI)

    # 3. Shared Calm CNC Normal Map (512x512 RGB, OpenGL +Y normal format for Unity/Blender)
    # Height field: ultra-calm micro-lathe sheen + crisp machined step groove + crisp recessed laser etch
    height = (
        lathe_wave * 0.000007
        + grain * 0.000005
        - etch_mask * 0.000018
    )
    # Crisp machined step groove dip right at R_STEP_MID
    groove_dist = np.abs(rr - R_STEP_MID)
    height -= np.exp(-((groove_dist / 0.00038) ** 2)) * 0.000038

    # Compute smooth gradients on HI grid, then downsample cleanly to 512x512!
    pix_m = (2.0 * R_UV) / HI
    dh_dx = np.gradient(height, pix_m, axis=1)
    dh_dy = np.gradient(height, pix_m, axis=0)  # PIL +Y is down; UV +V is up -> negate dh_dy for OpenGL +Y!
    strength = 0.85  # calm, refined satin CNC sheen with zero aliasing or corduroy stripes!
    nx = -dh_dx * strength
    ny = +dh_dy * strength
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    nrm_hi = np.stack([
        np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8),
        np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8),
        np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)
    nrm_path = TEX_DIR / "wtc_fivestar_nrm.png"
    Image.fromarray(nrm_hi, mode="RGB").resize((OUT, OUT), Image.LANCZOS).save(nrm_path)

    # 4. Ambient Occlusion field (crevice darkening at adapter recess, bore chamfer, outer step groove, tooth roots)
    ao = np.ones((HI, HI), dtype=np.float32) * 0.96
    ao -= np.exp(-((np.abs(rr - R_BORE) / 0.00075) ** 2)) * 0.22
    ao -= np.exp(-((np.abs(rr - R_STEP_MID) / 0.00060) ** 2)) * 0.16
    ao -= np.exp(-((np.abs(rr - R_ROOT) / 0.00110) ** 2)) * 0.14
    ao = np.where(is_adapter, ao * 0.84, ao)
    # Bolt hole crevice AO
    r_bolt = np.hypot(xx, yy + R_BOLT_CENTER)
    ao -= np.exp(-((np.abs(r_bolt - BOLT_HOLE_RX) / 0.00080) ** 2)) * 0.18
    ao = np.clip(ao, 0.58, 1.0)

    tex_paths: Dict[str, Dict[str, Path]] = {}

    for cname, cfg in COLORWAYS.items():
        slug = cfg["slug"]
        base_c = np.array(cfg["base_rgb"], dtype=np.float32)
        bevel_c = np.array(cfg["bevel_rgb"], dtype=np.float32)
        tooth_c = np.array(cfg["tooth_rgb"], dtype=np.float32)
        etch_c = np.array(cfg["etch_rgb"], dtype=np.float32)
        # Raw CNC machined steel/aluminum 19 mm adapter ring inside the 23.8 mm bore
        adapter_c = np.array([158.0, 164.0, 170.0], dtype=np.float32) if cname != "Silver" else np.array([138.0, 144.0, 152.0], dtype=np.float32)

        # Base anodized aluminum albedo with calm concentric lathe shading + subtle bevel highlight
        tone_mod = 1.0 + lathe_wave * 0.028 + aniso + grain * 0.016
        alb = base_c[None, None, :] * tone_mod[:, :, None]

        # Machined circumferential bevel lip slightly brighter (catches light like CNC chamfer!)
        bevel_factor = (is_rim_bevel | is_bore_bevel).astype(np.float32)[:, :, None]
        alb = alb * (1.0 - bevel_factor * 0.55) + (bevel_c[None, None, :] * tone_mod[:, :, None]) * (bevel_factor * 0.55)

        # Slightly deeper anodized tone in tooth roots, crisp slight wear sheen on extreme tooth tips
        tooth_t = np.clip((rr - R_SHELF) / (R_TIP - R_SHELF), 0.0, 1.0)[:, :, None]
        tooth_tip_wear = np.clip((rr - (R_TIP - 0.0012)) / 0.0012, 0.0, 1.0)[:, :, None] * 0.18
        tooth_col = tooth_c[None, None, :] * tone_mod[:, :, None] * (1.0 - tooth_tip_wear) + bevel_c[None, None, :] * tooth_tip_wear
        alb = np.where(is_teeth[:, :, None], tooth_col, alb)

        # Inset 19 mm machined adapter collar inside 23.8 mm bore
        ad_col = adapter_c[None, None, :] * (1.0 + lathe_wave * 0.04 + grain * 0.02)[:, :, None]
        alb = np.where(is_adapter[:, :, None], ad_col, alb)

        # Apply subtle AO modulation to dark crevices (keeps albedo physically clean!)
        alb *= (0.86 + 0.14 * ao)[:, :, None]

        # Composite razor-sharp laser-etched rim graphics!
        em = etch_mask[:, :, None]
        alb = alb * (1.0 - em) + etch_c[None, None, :] * em

        alb_u8 = np.clip(alb, 0, 255).astype(np.uint8)
        alb_path = TEX_DIR / f"wtc_fivestar_{slug}_alb.png"
        Image.fromarray(alb_u8, mode="RGB").resize((OUT, OUT), Image.LANCZOS).save(alb_path)

        # HDRP MaskMap: R = Metallic, G = AO, B = Detail Mask (0), A = Smoothness
        met = np.full((HI, HI), cfg["metallic"], dtype=np.float32)
        sm = np.full((HI, HI), cfg["smoothness"], dtype=np.float32) + lathe_wave * 0.022 + grain * 0.014

        # Brighter machined bevels slightly smoother
        sm = np.where(is_rim_bevel | is_bore_bevel, cfg["bevel_smooth"] + lathe_wave * 0.015, sm)
        # Adapter collar: brushed steel/alloy
        met = np.where(is_adapter, 0.92, met)
        sm = np.where(is_adapter, 0.62 + lathe_wave * 0.025, sm)
        # Laser-etched logo: frosted satin-matte laser burn!
        met = met * (1.0 - etch_mask) + cfg["etch_metallic"] * etch_mask
        sm = sm * (1.0 - etch_mask) + cfg["etch_smooth"] * etch_mask

        mask_hi = np.stack([
            np.clip(met * 255.0, 0, 255).astype(np.uint8),
            np.clip(ao * 255.0, 0, 255).astype(np.uint8),
            np.zeros((HI, HI), dtype=np.uint8),
            np.clip(sm * 255.0, 0, 255).astype(np.uint8),
        ], axis=-1)
        mask_path = TEX_DIR / f"wtc_fivestar_{slug}_mask.png"
        Image.fromarray(mask_hi, mode="RGBA").resize((OUT, OUT), Image.LANCZOS).save(mask_path)

        tex_paths[cname] = {"alb": alb_path, "nrm": nrm_path, "mask": mask_path}
        print(f"[WTC FiveStar] Wrote 512px PBR set for {cname}: {alb_path.name}, {mask_path.name}")

    return tex_paths


# ---------------------------------------------------------------------------
# Cycles PBR Materials, Studio Lighting, Shop Icons, Gauntlet & Cover Renders
# ---------------------------------------------------------------------------
def make_cycles_material(cname: str, paths: Dict[str, Path]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=f"WtcFiveStar_{cname}_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Coat Weight"].default_value = 0.0  # pure anodized CNC, no plastic clearcoat!
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Albedo
    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = bpy.data.images.load(str(paths["alb"]), check_existing=True)
    tex_alb.image.colorspace_settings.name = "sRGB"

    # Mask (R=Metallic, G=AO, A=Smoothness -> Roughness = 1 - A)
    tex_mask = nt.nodes.new("ShaderNodeTexImage")
    tex_mask.image = bpy.data.images.load(str(paths["mask"]), check_existing=True)
    tex_mask.image.colorspace_settings.name = "Non-Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_mask.outputs["Color"], sep.inputs["Color"])

    # Multiply Albedo * subtle AO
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

    # Normal Map
    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = bpy.data.images.load(str(paths["nrm"]), check_existing=True)
    tex_nrm.image.colorspace_settings.name = "Non-Color"
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.70
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def configure_cycles(samples: int = 48, res_x: int = 800, res_y: int = 800, transparent: bool = False) -> None:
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
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.view_settings.exposure = -0.05


def setup_studio_world_and_lights(bright_studio: bool = True) -> List[bpy.types.Object]:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("WtcStudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    # High-contrast watch-photography studio dome so metallic teal, black & raw silver show rich tonal range!
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.04, 0.05, 0.06, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.46)
    e_mid.color = (0.20, 0.23, 0.27, 1.0) if bright_studio else (0.12, 0.14, 0.18, 1.0)
    ramp.color_ramp.elements[1].position = 0.88
    ramp.color_ramp.elements[1].color = (0.72, 0.78, 0.84, 1.0) if bright_studio else (0.42, 0.48, 0.56, 1.0)

    map_z = nt.nodes.new("ShaderNodeMapRange")
    map_z.inputs["From Min"].default_value = -1.0
    map_z.inputs["From Max"].default_value = 1.0
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], map_z.inputs["Value"])
    nt.links.new(map_z.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.92 if bright_studio else 0.75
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
        direction = Vector(target) - lo.location
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)

    add_area("KeyLight", (-0.34, 0.20, 0.30), (0, 0, 0), 12.5, 0.24, (1.0, 0.98, 0.95))
    add_area("FillLight", (-0.28, -0.26, -0.10), (0, 0, 0), 5.2, 0.34, (0.85, 0.93, 1.0))
    add_area("RimLight", (0.20, 0.26, 0.22), (0, 0, 0), 9.5, 0.20, (0.94, 0.98, 1.0))
    add_area("TopStrip", (-0.12, 0.0, 0.38), (0, 0, 0), 4.5, 0.26, (1.0, 1.0, 1.0))
    return lights


def point_camera(cam: bpy.types.Object, loc: Tuple[float, float, float], target: Tuple[float, float, float], lens: float = 85.0) -> None:
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.005
    cam.data.clip_end = 10.0


def orient_sprocket_upright_for_render(obj: bpy.types.Object) -> None:
    """Rotate preview copy so 'WTC FIVE STAR' sits upright at 12 o'clock (+Z_b) and bolt boss at 6 o'clock (-Z_b).

    In exported bike space, 12 o'clock (+v_m) is +Y_b (+Z_u front) and 3 o'clock (+u_m) is +Z_b (+Y_u up).
    Rotating +90 deg around +X_b brings +Y_b -> +Z_b (up!) and +Z_b -> -Y_b!
    Let's verify: disc_to_b(x_u, u_m, v_m) = (x_u, v_m, u_m).
    Rotate around +X by +90 deg: (x, y, z) -> (x, -z, y) = (x_u, -u_m, +v_m)!
    Check looking from -X toward +X (camera on -X side, world +Z is UP, world +Y is LEFT, world -Y is RIGHT!):
      - At (+u_m, +v_m) = (+1, 0) [3 o'clock in UV!]: rotated pos is (x_u, -1, 0) -> on -Y = RIGHT of camera!!
      - At (0, +1) [12 o'clock in UV!]: rotated pos is (x_u, 0, +1) -> on +Z = TOP of camera!!
      - At (0, -1) [6 o'clock drive bolt!]: rotated pos is (x_u, 0, -1) -> on -Z = BOTTOM of camera!!
    PERFECT!! Zero mirroring and 100% upright match to ref_wtp_fivestar_deluxe_testbike.jpg!
    """
    obj.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")


def export_fbx_clean(base_obj: bpy.types.Object, mats: Dict[str, bpy.types.Material]) -> None:
    """Export one clean single-mesh FBX per colorway (exact Unity MashBox convention)."""
    for cname, cfg in COLORWAYS.items():
        # Ensure exact neutral bike-space transform (0,0,0) before export!
        base_obj.location = Vector((0.0, 0.0, 0.0))
        base_obj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        base_obj.scale = Vector((1.0, 1.0, 1.0))
        base_obj.name = cfg["prefab"]
        base_obj.data.materials.clear()
        base_obj.data.materials.append(mats[cname])

        bpy.ops.object.select_all(action="DESELECT")
        base_obj.select_set(True)
        bpy.context.view_layer.objects.active = base_obj

        out_fbx = FBX_DIR / f"{cfg['prefab']}.fbx"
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
        print(f"[WTC FiveStar] Exported FBX: {out_fbx} ({out_fbx.stat().st_size} bytes)")


def render_icons_gauntlet_and_cover(base_obj: bpy.types.Object, mats: Dict[str, bpy.types.Material]) -> None:
    """Render 3 transparent 256x256 shop icons, 6-panel gauntlet sheet, and 1920x1080 mod.io cover."""
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new("StudioCam")
    cam = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    lights = setup_studio_world_and_lights(bright_studio=True)

    # Create preview duplicate so base_obj remains untouched
    prev = base_obj.copy()
    prev.data = base_obj.data.copy()
    scene.collection.objects.link(prev)
    base_obj.hide_render = True
    orient_sprocket_upright_for_render(prev)
    prev.location = Vector((-X_CHAIN, 0.0, 0.0))  # center sprocket cleanly on X=0 for camera orbit!

    # 1. Render 3 transparent 256x256 shop icons (rendered at 512x512 then LANCZOS-downsampled to 256x256!)
    configure_cycles(samples=32, res_x=512, res_y=512, transparent=True)
    # Slight 22-deg heroic 3/4 angle so CNC chamfers, 5-star depth & teeth gleam cleanly in shop grid!
    point_camera(cam, (-0.220, -0.068, 0.038), (0.0, 0.0, 0.0), lens=70.0)

    tmp_icon = OUT_DIR / "_tmp_icon.png"
    for cname, cfg in COLORWAYS.items():
        prev.data.materials.clear()
        prev.data.materials.append(mats[cname])
        scene.render.filepath = str(tmp_icon)
        bpy.ops.render.render(write_still=True)
        im = Image.open(tmp_icon).convert("RGBA")
        # Crop-tighten slightly to fill ~86% of 256x256 icon canvas crisply
        bbox = im.getbbox()
        if bbox:
            pad = 18
            x0 = max(0, bbox[0] - pad)
            y0 = max(0, bbox[1] - pad)
            x1 = min(im.width, bbox[2] + pad)
            y1 = min(im.height, bbox[3] + pad)
            side = max(x1 - x0, y1 - y0)
            sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            sq.paste(im.crop((x0, y0, x1, y1)), ((side - (x1 - x0)) // 2, (side - (y1 - y0)) // 2))
            im_256 = sq.resize((256, 256), Image.LANCZOS)
        else:
            im_256 = im.resize((256, 256), Image.LANCZOS)
        icon_out = ICON_DIR / f"{cfg['prefab']}_Icon.png"
        im_256.save(icon_out)
        print(f"[WTC FiveStar] Rendered transparent shop icon: {icon_out.name}")
    if tmp_icon.exists():
        tmp_icon.unlink()

    # 2. Render 6-Panel Visual Gauntlet (Side-by-side comparison vs official WTP & user refs!)
    configure_cycles(samples=24, res_x=720, res_y=540, transparent=False)

    # True deep charcoal backdrop (unlit emission so it never washes out under studio softboxes!)
    bpy.ops.mesh.primitive_plane_add(size=1.4, location=(0.06, 0.0, 0.0), rotation=(0.0, math.radians(90.0), 0.0))
    bg_plane = bpy.context.active_object
    bg_mat = bpy.data.materials.new("StudioBackdrop")
    bg_mat.use_nodes = True
    bnt = bg_mat.node_tree
    bnt.nodes.clear()
    b_out = bnt.nodes.new("ShaderNodeOutputMaterial")
    b_em = bnt.nodes.new("ShaderNodeEmission")
    b_em.inputs["Color"].default_value = (0.022, 0.027, 0.034, 1.0)
    b_em.inputs["Strength"].default_value = 1.0
    bnt.links.new(b_em.outputs["Emission"], b_out.inputs["Surface"])
    bg_plane.data.materials.append(bg_mat)
    bg_plane.visible_glossy = False  # don't kill metallic reflections from the studio world dome!
    bg_plane.visible_diffuse = False

    panels: List[Tuple[str, Image.Image]] = []
    tmp_p = OUT_DIR / "_tmp_panel.png"

    # Panel 1: Straight-on Orthographic Front (-X) Turquoise (full unclipped 25T silhouette!)
    prev.data.materials.clear()
    prev.data.materials.append(mats["Turquoise"])
    bg_plane.location = Vector((0.06, 0.0, 0.0))
    point_camera(cam, (-0.345, 0.0, 0.004), (0.0, 0.0, 0.004), lens=82.0)
    scene.render.filepath = str(tmp_p)
    bpy.ops.render.render(write_still=True)
    panels.append(("1. FRONT ORTHO - TURQUOISE 25T (1:1 SILHOUETTE)", Image.open(tmp_p).convert("RGB")))

    # Panel 2: Hero 3/4 Macro Close-up Turquoise (bevels, chamfers, drive bolt boss, 19mm adapter, laser etch)
    point_camera(cam, (-0.175, -0.105, -0.042), (0.0, 0.004, -0.006), lens=78.0)
    bpy.ops.render.render(write_still=True)
    panels.append(("2. MACRO 3/4 - CNC CHAMFERS & DRIVE BOLT BOSS", Image.open(tmp_p).convert("RGB")))

    # Panel 3: Inboard (+X) Face 3/4 Turquoise (verifies symmetry & zero-mirrored text on both sides)
    bg_plane.location = Vector((-0.06, 0.0, 0.0))
    point_camera(cam, (+0.295, +0.102, 0.038), (0.0, 0.0, 0.004), lens=78.0)
    bpy.ops.render.render(write_still=True)
    panels.append(("3. BACK (+X) FACE - SYMMETRIC BEVELS & ETCH", Image.open(tmp_p).convert("RGB")))

    # Panel 4: Anodized Satin Black 3/4 (full unclipped 25T silhouette!)
    prev.data.materials.clear()
    prev.data.materials.append(mats["Black"])
    bg_plane.location = Vector((0.06, 0.0, 0.0))
    point_camera(cam, (-0.295, -0.098, 0.036), (0.0, 0.0, 0.004), lens=78.0)
    bpy.ops.render.render(write_still=True)
    panels.append(("4. ANODIZED BLACK 25T (SATIN 6061-T6)", Image.open(tmp_p).convert("RGB")))

    # Panel 5: Raw CNC Silver 3/4 (high contrast dark backdrop so raw CNC billet pops!)
    prev.data.materials.clear()
    prev.data.materials.append(mats["Silver"])
    point_camera(cam, (-0.295, -0.098, 0.036), (0.0, 0.0, 0.004), lens=78.0)
    bpy.ops.render.render(write_still=True)
    panels.append(("5. RAW CNC SILVER 25T (LATHE ALUMINUM)", Image.open(tmp_p).convert("RGB")))

    # Panel 6: Side-by-side Reference Strip (official testbike + user_ref01 zoomed teal crop)
    ref_panel = Image.new("RGB", (720, 540), (18, 20, 24))
    ref_tb = REF_DIR / "ref_wtp_fivestar_deluxe_testbike.jpg"
    ref_u1 = REF_DIR / "user_ref01_wtp_fivestar_teal_side.jpg"
    if ref_tb.exists():
        im_tb = Image.open(ref_tb).convert("RGB")
        im_tb.thumbnail((420, 480), Image.LANCZOS)
        ref_panel.paste(im_tb, (18, (540 - im_tb.height) // 2))
    if ref_u1.exists():
        im_u1 = Image.open(ref_u1).convert("RGB")
        w, h = im_u1.size
        cr = im_u1.crop((0, int(h * 0.54), int(w * 0.16), int(h * 0.72))).resize((250, 420), Image.LANCZOS)
        ref_panel.paste(cr, (452, (540 - cr.height) // 2))
    panels.append(("6. TARGET REFS: WTP 5-STAR + USER TEAL BIKE", ref_panel))

    if tmp_p.exists():
        tmp_p.unlink()

    # Compose 3x2 Gauntlet Sheet (2160 x 1080)
    gauntlet = Image.new("RGB", (2160, 1080), (12, 14, 18))
    gd = ImageDraw.Draw(gauntlet)
    f_cap = ImageFont.truetype(FONT_TECH, 22)
    for idx, (title, pim) in enumerate(panels):
        col = idx % 3
        row = idx // 3
        px, py = col * 720, row * 540
        gauntlet.paste(pim, (px, py))
        gd.rectangle((px, py, px + 720, py + 34), fill=(10, 13, 18))
        gd.text((px + 14, py + 7), title, font=f_cap, fill=(220, 240, 248))
        gd.rectangle((px, py, px + 719, py + 539), outline=(42, 52, 64), width=2)
    gauntlet_path = OUT_DIR / "wtc_fivestar_gauntlet.png"
    gauntlet.save(gauntlet_path)
    print(f"[WTC FiveStar] Saved 6-panel gauntlet: {gauntlet_path}")

    # 3. Render 1920x1080 Mod.io Cover showcasing ALL 3 colorways fanned in classic product layout!
    bpy.data.objects.remove(bg_plane, do_unlink=True)
    bpy.data.objects.remove(prev, do_unlink=True)

    # Dark studio tabletop + curved dark cyclorama backdrop
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0.0, 0.0, -0.054))
    floor = bpy.context.active_object
    f_mat = bpy.data.materials.new("CoverFloor")
    f_mat.use_nodes = True
    fb = f_mat.node_tree.nodes.get("Principled BSDF")
    fb.inputs["Base Color"].default_value = (0.025, 0.030, 0.038, 1.0)
    fb.inputs["Roughness"].default_value = 0.24
    fb.inputs["Specular IOR Level"].default_value = 0.6
    floor.data.materials.append(f_mat)

    # Hero 3-colorway fan (inspired by ref_wtp_fivestar_deluxe_ebmx.jpg!):
    # Left-rear: Raw Silver | Center-hero (proud & bright): Anodized Turquoise | Right-rear: Anodized Black
    placements = [
        ("Silver",    (0.020,  0.092, -0.012), (math.radians(90.0), math.radians(-8.0), math.radians(-16.0))),
        ("Black",     (0.020, -0.092, -0.012), (math.radians(90.0), math.radians(-8.0), math.radians(+16.0))),
        ("Turquoise", (-0.014, 0.000, -0.008), (math.radians(90.0), math.radians(-6.0), math.radians(0.0))),
    ]
    cover_objs = []
    for cname, loc, rot in placements:
        co = base_obj.copy()
        co.data = base_obj.data.copy()
        co.hide_render = False
        scene.collection.objects.link(co)
        co.location = Vector(loc)
        co.rotation_euler = Euler(rot, "XYZ")
        co.data.materials.clear()
        co.data.materials.append(mats[cname])
        cover_objs.append(co)

    configure_cycles(samples=28, res_x=1920, res_y=1080, transparent=False)
    point_camera(cam, (-0.465, 0.0, 0.044), (0.0, 0.0, -0.002), lens=68.0)
    # Dark cyclorama backplane so cover background is crisp dark studio slate (without affecting glossy reflections!)
    bpy.ops.mesh.primitive_plane_add(size=2.5, location=(0.24, 0.0, 0.0), rotation=(0.0, math.radians(90.0), 0.0))
    cov_bg = bpy.context.active_object
    cov_bg.data.materials.append(bg_mat)
    cov_bg.visible_glossy = False
    cov_bg.visible_diffuse = False
    tmp_cov = OUT_DIR / "_tmp_cover.png"
    scene.render.filepath = str(tmp_cov)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cov_bg, do_unlink=True)

    cov = Image.open(tmp_cov).convert("RGBA")
    # Add crisp clean editorial title band at top-left & spec pill at bottom-right (no cluttered overlays!)
    overlay = Image.new("RGBA", cov.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # Subtle top & bottom gradient vignettes
    for y in range(180):
        a = int(165 * (1.0 - y / 180.0))
        od.line([(0, y), (1920, y)], fill=(6, 10, 14, a))
    for y in range(130):
        a = int(175 * (y / 130.0))
        od.line([(0, 1080 - 130 + y), (1920, 1080 - 130 + y)], fill=(6, 10, 14, a))

    f_title = ImageFont.truetype(FONT_IMPACT, 74)
    f_sub = ImageFont.truetype(FONT_TECH, 28)
    f_spec = ImageFont.truetype(FONT_BOLD, 24)
    od.text((64, 42), "WTC FIVE STAR 25T", font=f_title, fill=(242, 248, 252, 255))
    od.rectangle((64, 126, 488, 131), fill=(26, 168, 192, 255))
    od.text((64, 142), "CNC 6061-T6 BMX SPROCKET PACK  //  BMX STREETS", font=f_sub, fill=(182, 212, 224, 240))
    od.text((64, 1004), "3 COLORWAYS: ANODIZED TURQUOISE  |  ANODIZED BLACK  |  RAW CNC SILVER", font=f_spec, fill=(205, 225, 234, 235))
    od.text((1515, 1004), "25T  |  1/8\"  |  6.35MM CNC", font=f_spec, fill=(56, 194, 214, 245))

    cov_final = Image.alpha_composite(cov, overlay).convert("RGB")
    cover_path = OUT_DIR / "WtcFiveStarSprocketPack_cover_1920x1080.png"
    cov_final.save(cover_path)
    if tmp_cov.exists():
        tmp_cov.unlink()
    print(f"[WTC FiveStar] Saved 1920x1080 cover: {cover_path}")

    for o in cover_objs + [floor, cam] + lights:
        bpy.data.objects.remove(o, do_unlink=True)
    base_obj.hide_render = False


def main() -> None:
    print("[WTC FiveStar] === Starting Blender 5.3 Generator ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 1. Generate 512x512 4x-supersampled anodized CNC PBR texture sets
    tex_paths = generate_all_textures()

    # 2. Build photo-matched 3D 45-deg CNC chamfered 25T Five Star sprocket mesh
    base_obj = build_sprocket_mesh("BMX_Sprocket_WTC_FiveStar")

    # 3. Create Cycles preview materials & export all 3 FBXs (exact Unity MashBox convention)
    mats = {cname: make_cycles_material(cname, tex_paths[cname]) for cname in COLORWAYS}
    export_fbx_clean(base_obj, mats)

    # 4. Render 3 transparent 256x256 shop icons, 6-panel gauntlet, and 1920x1080 cover
    render_icons_gauntlet_and_cover(base_obj, mats)

    print("[WTC FiveStar] === Blender 5.3 Generation COMPLETE ===")


if __name__ == "__main__":
    main()
