"""Blender 5.3 Texture Baker & Pack Builder for the Ulysses Legend Mid Pivotal Seat Pack.

Reuses the official MashBox SDK Mid Pivotal seat mesh (BMX_Seat_Vanilla_Bean.fbx)
verbatim (721 verts, 1,438 tris, molded ribbed underside nylon shell, native UVSet0)
and bakes all 3 photo-matched variants directly onto its native UVs:
  - BMX_Seat_Ulysses_LegendMid_Black   (top-only diamond waffle + diagonal LEGEND/ULYSSES + triplanar Kevlar wrap)
  - BMX_Seat_Ulysses_LegendMid_Brown   (classic saddle brown top-only quilted vinyl + triplanar Kevlar wrap)
  - BMX_Seat_Ulysses_LegendWolf_Black  (Nightwolf fur artwork + golden crescent eyes on woven canvas, NO quilt!)

Output budgets (strict BMX_Seat SDK caps: 512/512/256 <= 1 MB per item):
  - fbx/BMX_Seat_Ulysses_LegendMid.fbx (verbatim copy of SDK BMX_Seat_Vanilla_Bean.fbx)
  - textures/aitken_{black,brown,wolf}_alb.png (512x512 RGB)
  - textures/aitken_{quilt,wolf}_nrm.png       (512x512 RGB)
  - textures/aitken_{,wolf_}mask.png            (256x256 RGBA)
  - icons/BMX_Seat_Ulysses_Legend{Mid_Black,Mid_Brown,Wolf_Black}_Icon.png (256x256 RGBA)
  - output/aitken_seat_verify.png, output/UlyssesLegendSeatPack_cover_1920x1080.png
"""

from __future__ import annotations

import math
import os
import re
import shutil
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(r"C:\Users\roese\Documents\Modding\bmxs-modding\mods\odyssey-aitken-seat")
REF_DIR = ROOT / "references"
FBX_DIR = ROOT / "fbx"
TEX_DIR = ROOT / "textures"
ICON_DIR = ROOT / "icons"
OUT_DIR = ROOT / "output"
VANILLA_SEAT_FBX = Path(
    r"C:\Users\roese\Documents\Modding\MashBoxMapsProject\Library\PackageCache"
    r"\com.mg.mashbox.sdk@b563ae72dc\Runtime\Vehicles\BMX\BMX_Seat_Vanilla_Bean.fbx"
)
for d in (FBX_DIR, TEX_DIR, ICON_DIR, OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\bahnschrift.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# ASCII FBX Parser for official MashBox SDK BMX_Seat_Vanilla_Bean.fbx
# ---------------------------------------------------------------------------
def _parse_float_array(block: str, key: str) -> List[float]:
    m = re.search(rf"{key}:\s*\*\d+\s*\{{\s*a:\s*([^}}]+)\}}", block)
    if not m:
        return []
    return [float(x) for x in m.group(1).replace("\n", "").split(",") if x.strip()]


def _parse_int_array(block: str, key: str) -> List[int]:
    m = re.search(rf"{key}:\s*\*\d+\s*\{{\s*a:\s*([^}}]+)\}}", block)
    if not m:
        return []
    return [int(x) for x in m.group(1).replace("\n", "").split(",") if x.strip()]


def parse_vanilla_seat_fbx(fbx_path: Path) -> Dict:
    """Parse vertices (m), triangle indices, UVSet0 coords, smooth Unity normals & cover mask."""
    txt = fbx_path.read_text(encoding="utf-8", errors="ignore")
    gm = re.search(r'Geometry:\s*(\d+),\s*"Geometry::([^"]*)",\s*"Mesh"\s*\{', txt)
    if not gm:
        raise RuntimeError(f"No Geometry block found in {fbx_path}")

    start = gm.start()
    depth = 0
    end = start
    for i in range(start, len(txt)):
        ch = txt[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    blk = txt[start:end]

    verts_raw = _parse_float_array(blk, "Vertices")
    idx_raw = _parse_int_array(blk, "PolygonVertexIndex")
    uv_raw = _parse_float_array(blk, "UV")
    uv_idx = _parse_int_array(blk, "UVIndex")

    pts_fbx = np.array(
        [(verts_raw[i], verts_raw[i + 1], verts_raw[i + 2]) for i in range(0, len(verts_raw), 3)],
        dtype=np.float64,
    )
    max_extent = float(np.abs(pts_fbx).max())
    scale = 0.01 if max_extent > 1.0 else 1.0
    pts_fbx *= scale

    # Unity left-handed coordinates: P_u = (-x_fbx, y_fbx, z_fbx)
    #   +X = rider right, +Y = up, +Z = nose (+0.1303 m), -Z = rear (-0.1100 m)
    pts_u = np.column_stack([-pts_fbx[:, 0], pts_fbx[:, 1], pts_fbx[:, 2]])
    uvs = np.array(
        [(uv_raw[i], uv_raw[i + 1]) for i in range(0, len(uv_raw), 2)],
        dtype=np.float64,
    )

    faces: List[List[int]] = []
    face_uvs: List[List[int]] = []
    cur_v: List[int] = []
    cur_uv: List[int] = []
    for k, vi in enumerate(idx_raw):
        if vi < 0:
            cur_v.append(~vi)
            cur_uv.append(uv_idx[k])
            faces.append(cur_v)
            face_uvs.append(cur_uv)
            cur_v = []
            cur_uv = []
        else:
            cur_v.append(vi)
            cur_uv.append(uv_idx[k])

    # UV connected components -> largest island (Island 0, 626 faces) is outer cover!
    uv_to_faces: Dict[int, List[int]] = {}
    for fi, fuv in enumerate(face_uvs):
        for ui in fuv:
            uv_to_faces.setdefault(ui, []).append(fi)
    adj: List[set] = [set() for _ in range(len(faces))]
    for flist in uv_to_faces.values():
        for a in flist:
            for b in flist:
                if a != b:
                    adj[a].add(b)
    seen = set()
    comps: List[List[int]] = []
    for fi in range(len(faces)):
        if fi in seen:
            continue
        stack = [fi]
        comp: List[int] = []
        while stack:
            c = stack.pop()
            if c in seen:
                continue
            seen.add(c)
            comp.append(c)
            stack.extend(adj[c] - seen)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    cover_faces = set(comps[0])

    # Fan-triangulate faces
    tris_v: List[Tuple[int, int, int]] = []
    tris_uv: List[Tuple[int, int, int]] = []
    tris_cover: List[bool] = []
    for fi, (fv, fuv) in enumerate(zip(faces, face_uvs)):
        is_c = fi in cover_faces
        for m in range(1, len(fv) - 1):
            tris_v.append((fv[0], fv[m], fv[m + 1]))
            tris_uv.append((fuv[0], fuv[m], fuv[m + 1]))
            tris_cover.append(is_c)

    # Area-weighted smooth vertex normals in Unity space
    norms_u = np.zeros_like(pts_u)
    for (i0, i1, i2) in tris_v:
        e1 = pts_u[i1] - pts_u[i0]
        e2 = pts_u[i2] - pts_u[i0]
        n = np.cross(e1, e2)
        norms_u[i0] += n
        norms_u[i1] += n
        norms_u[i2] += n
    ln = np.linalg.norm(norms_u, axis=1, keepdims=True)
    norms_u = norms_u / np.maximum(ln, 1e-12)

    top_mask = pts_u[:, 1] > 0.020
    if top_mask.any() and float(norms_u[top_mask, 1].mean()) < 0.0:
        norms_u = -norms_u

    print(
        f"[LegendSeat] Parsed {fbx_path.name}: verts={len(pts_u)} tris={len(tris_v)} "
        f"cover_tris={sum(tris_cover)} islands={len(comps)} | "
        f"Unity X[{pts_u[:,0].min():.4f},{pts_u[:,0].max():.4f}] "
        f"Y[{pts_u[:,1].min():.4f},{pts_u[:,1].max():.4f}] "
        f"Z[{pts_u[:,2].min():.4f},{pts_u[:,2].max():.4f}]"
    )
    return {
        "pts_fbx": pts_fbx,
        "pts_u": pts_u,
        "norms_u": norms_u,
        "uvs": uvs,
        "faces": faces,
        "face_uvs": face_uvs,
        "tris_v": tris_v,
        "tris_uv": tris_uv,
        "tris_cover": tris_cover,
    }


def rasterize_uv_attributes(mesh_data: Dict, S: int) -> Dict[str, np.ndarray]:
    """Barycentrically rasterize 3D Unity position, smooth normal & cover mask onto UVSet0 (PNG top-down)."""
    pts_u = mesh_data["pts_u"]
    norms_u = mesh_data["norms_u"]
    uvs = mesh_data["uvs"]
    tris_v = mesh_data["tris_v"]
    tris_uv = mesh_data["tris_uv"]
    tris_cover = mesh_data["tris_cover"]

    pos_buf = np.zeros((S, S, 3), dtype=np.float32)
    nrm_buf = np.zeros((S, S, 3), dtype=np.float32)
    cover_buf = np.zeros((S, S), dtype=np.float32)
    valid_buf = np.zeros((S, S), dtype=np.float32)

    eps = -1e-4
    for (i0, i1, i2), (u0i, u1i, u2i), is_c in zip(tris_v, tris_uv, tris_cover):
        p0 = uvs[u0i]
        p1 = uvs[u1i]
        p2 = uvs[u2i]
        x0, y0 = p0[0] * (S - 1), (1.0 - p0[1]) * (S - 1)
        x1, y1 = p1[0] * (S - 1), (1.0 - p1[1]) * (S - 1)
        x2, y2 = p2[0] * (S - 1), (1.0 - p2[1]) * (S - 1)

        min_x = max(0, int(math.floor(min(x0, x1, x2))))
        max_x = min(S - 1, int(math.ceil(max(x0, x1, x2))))
        min_y = max(0, int(math.floor(min(y0, y1, y2))))
        max_y = min(S - 1, int(math.ceil(max(y0, y1, y2))))
        if min_x > max_x or min_y > max_y:
            continue

        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-10:
            continue

        gx = np.arange(min_x, max_x + 1, dtype=np.float64)[None, :]
        gy = np.arange(min_y, max_y + 1, dtype=np.float64)[:, None]
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / denom
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / denom
        w2 = 1.0 - w0 - w1
        inside = (w0 >= eps) & (w1 >= eps) & (w2 >= eps)
        if not inside.any():
            continue

        ys_i, xs_i = np.where(inside)
        py = min_y + ys_i
        px = min_x + xs_i
        bw0 = w0[ys_i, xs_i][:, None]
        bw1 = w1[ys_i, xs_i][:, None]
        bw2 = w2[ys_i, xs_i][:, None]

        pos_buf[py, px] = (bw0 * pts_u[i0] + bw1 * pts_u[i1] + bw2 * pts_u[i2]).astype(np.float32)
        nrm_buf[py, px] = (bw0 * norms_u[i0] + bw1 * norms_u[i1] + bw2 * norms_u[i2]).astype(np.float32)
        cover_buf[py, px] = 1.0 if is_c else 0.0
        valid_buf[py, px] = 1.0

    # Dilate outward 10 px across UV island margins so mipmaps never bleed black seams!
    v_cur = valid_buf > 0.5
    p_cur = pos_buf.copy()
    n_cur = nrm_buf.copy()
    c_cur = cover_buf.copy()
    for _ in range(10):
        # 4+4 neighbor accumulation
        cnt = np.zeros((S, S), dtype=np.float32)
        p_sum = np.zeros((S, S, 3), dtype=np.float32)
        n_sum = np.zeros((S, S, 3), dtype=np.float32)
        c_sum = np.zeros((S, S), dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            vs = np.roll(np.roll(v_cur, dy, axis=0), dx, axis=1)
            if dy == 1:
                vs[0, :] = False
            elif dy == -1:
                vs[-1, :] = False
            if dx == 1:
                vs[:, 0] = False
            elif dx == -1:
                vs[:, -1] = False
            w = vs.astype(np.float32)
            cnt += w
            p_sum += np.roll(np.roll(p_cur, dy, axis=0), dx, axis=1) * w[..., None]
            n_sum += np.roll(np.roll(n_cur, dy, axis=0), dx, axis=1) * w[..., None]
            c_sum += np.roll(np.roll(c_cur, dy, axis=0), dx, axis=1) * w
        fill = (~v_cur) & (cnt > 0.0)
        if not fill.any():
            break
        inv_c = 1.0 / cnt[fill]
        p_cur[fill] = p_sum[fill] * inv_c[:, None]
        n_cur[fill] = n_sum[fill] * inv_c[:, None]
        c_cur[fill] = np.round(c_sum[fill] * inv_c)
        v_cur[fill] = True

    ln = np.linalg.norm(n_cur, axis=-1, keepdims=True)
    n_cur = n_cur / np.maximum(ln, 1e-8)

    return {
        "X": p_cur[..., 0],
        "Y": p_cur[..., 1],
        "Z": p_cur[..., 2],
        "Nx": n_cur[..., 0],
        "Ny": n_cur[..., 1],
        "Nz": n_cur[..., 2],
        "is_cover": c_cur,
        "valid": valid_buf,
    }


def sample_canonical_topdown(canvas: np.ndarray, X_u: np.ndarray, Z_u: np.ndarray, x_min=-0.075, x_max=0.075, z_min=-0.115, z_max=0.135) -> np.ndarray:
    """Bilinearly sample a canonical top-down canvas (nose=+Z_u at row 0, +X_u at col W-1) into UVSet0 space."""
    H, W = canvas.shape[:2]
    fx = (X_u - x_min) / (x_max - x_min) * (W - 1)
    fy = (z_max - Z_u) / (z_max - z_min) * (H - 1)
    inside = (fx >= 0.0) & (fx <= W - 1.0) & (fy >= 0.0) & (fy <= H - 1.0)
    fxc = np.clip(fx, 0.0, W - 1.001)
    fyc = np.clip(fy, 0.0, H - 1.001)
    x0 = fxc.astype(np.int32)
    y0 = fyc.astype(np.int32)
    x1 = np.minimum(x0 + 1, W - 1)
    y1 = np.minimum(y0 + 1, H - 1)
    tx = (fxc - x0).astype(np.float32)
    ty = (fyc - y0).astype(np.float32)

    if canvas.ndim == 2:
        v00 = canvas[y0, x0]
        v10 = canvas[y0, x1]
        v01 = canvas[y1, x0]
        v11 = canvas[y1, x1]
        out = (v00 * (1 - tx) + v10 * tx) * (1 - ty) + (v01 * (1 - tx) + v11 * tx) * ty
        return np.where(inside, out, 0.0).astype(np.float32)
    else:
        tx3 = tx[..., None]
        ty3 = ty[..., None]
        v00 = canvas[y0, x0]
        v10 = canvas[y0, x1]
        v01 = canvas[y1, x0]
        v11 = canvas[y1, x1]
        out = (v00 * (1 - tx3) + v10 * tx3) * (1 - ty3) + (v01 * (1 - tx3) + v11 * tx3) * ty3
        return np.where(inside[..., None], out, 0.0).astype(np.float32)


def height_to_normal_rgb(h: np.ndarray, strength: float = 6.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def pack_mask(metallic: np.ndarray, ao: np.ndarray, smoothness: np.ndarray) -> np.ndarray:
    detail = np.full(metallic.shape, 0.5, dtype=np.float32)
    rgba = np.stack([np.clip(metallic, 0, 1), np.clip(ao, 0, 1), detail, np.clip(smoothness, 0, 1)], axis=-1)
    return np.clip(rgba * 255.0, 0, 255).astype(np.uint8)


def _gauss_float(arr: np.ndarray, radius: float) -> np.ndarray:
    im = Image.fromarray(np.clip(arr, 0.0, 1.0) * 255.0).convert("L")
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255.0


def build_pivotal_patch_canvas(S: int, x_min=-0.075, x_max=0.075, z_min=-0.115, z_max=0.135) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Canonical top-down oval stitched radial-sun PIVOTAL patch centered at (X_u=0, Z_u=0)."""
    cx = (0.0 - x_min) / (x_max - x_min) * (S - 1)
    cy = (z_max - 0.0) / (z_max - z_min) * (S - 1)
    rx_p = 0.0175 / (x_max - x_min) * (S - 1)
    ry_p = 0.0255 / (z_max - z_min) * (S - 1)

    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    pr = np.sqrt(((xx - cx) / rx_p) ** 2 + ((yy - cy) / ry_p) ** 2)
    patch_mask = np.clip((1.0 - pr) / 0.055, 0.0, 1.0)
    patch_ring = np.exp(-((pr - 0.92) / 0.060) ** 2)

    emb = Image.new("L", (S, S), 0)
    ed = ImageDraw.Draw(emb)
    for deg in range(0, 360, 8):
        a0, a1 = math.radians(deg), math.radians(deg + 4.5)
        ed.line(
            [
                (cx + math.cos(a0) * rx_p * 0.90, cy + math.sin(a0) * ry_p * 0.90),
                (cx + math.cos(a1) * rx_p * 0.90, cy + math.sin(a1) * ry_p * 0.90),
            ],
            fill=180,
            width=max(2, int(S * 0.0024)),
        )
    ed.ellipse([cx - rx_p, cy - ry_p, cx + rx_p, cy + ry_p], outline=210, width=max(3, int(S * 0.0040)))
    ed.line([(cx, cy - ry_p * 0.72), (cx, cy + ry_p * 0.72)], fill=255, width=max(5, int(S * 0.0072)))

    wy = cy - ry_p * 0.25
    wr = rx_p * 0.44
    ed.ellipse([cx - wr, wy - wr * 0.78, cx + wr, wy + wr * 0.78], outline=220, width=max(3, int(S * 0.0038)))
    ed.ellipse([cx - wr * 0.42, wy - wr * 0.38, cx + wr * 0.42, wy + wr * 0.38], outline=220, width=max(2, int(S * 0.0028)))
    for ang_d in range(0, 360, 45):
        ar = math.radians(ang_d)
        ed.line(
            [
                (cx + math.cos(ar) * wr * 0.22, wy + math.sin(ar) * wr * 0.20),
                (cx + math.cos(ar) * wr * 1.18, wy + math.sin(ar) * wr * 0.95),
            ],
            fill=215,
            width=max(2, int(S * 0.0024)),
        )
    f_piv = load_font(int(ry_p * 0.29), bold=True)
    bb_p = ed.textbbox((0, 0), "PIVOTAL", font=f_piv)
    ed.text((cx - (bb_p[2] - bb_p[0]) * 0.5, cy + ry_p * 0.20), "PIVOTAL", fill=225, font=f_piv)

    emb_blur = np.asarray(emb.filter(ImageFilter.GaussianBlur(max(1.0, S * 0.0014))), dtype=np.float32) / 255.0
    slit_mask = np.clip((np.asarray(emb, dtype=np.float32) / 255.0 - 0.90) * 10.0, 0.0, 1.0) * patch_mask
    return patch_mask, patch_ring, emb_blur * patch_mask, slit_mask


def build_all_seat_textures(mesh_data: Dict, size: int = 1024) -> None:
    S = size
    uv_attr = rasterize_uv_attributes(mesh_data, S)
    X_u = uv_attr["X"]
    Y_u = uv_attr["Y"]
    Z_u = uv_attr["Z"]
    Nx = uv_attr["Nx"]
    Ny = uv_attr["Ny"]
    Nz = uv_attr["Nz"]
    is_cover = uv_attr["is_cover"]
    is_shell = 1.0 - is_cover

    # Smooth cover normal Ny so diamond/karo boundary glides cleanly around the curved top shoulder
    Ny_pos = np.clip(Ny, 0.0, 1.0) * is_cover
    Ny_sm = _gauss_float(Ny_pos, radius=5.0)
    side_extra = 0.12 * np.clip((np.abs(X_u) - 0.015) / 0.035, 0.0, 1.0) * np.clip((Z_u + 0.085) / 0.045, 0.0, 1.0)
    ny_thresh = 0.48 + side_extra + 0.28 * np.clip((Z_u - 0.082) / 0.044, 0.0, 1.0)
    above_lip = (Y_u > 0.004).astype(np.float32)
    d_ny = (Ny_sm - ny_thresh) * above_lip - (1.0 - above_lip)
    top_quilt_mask = np.clip((d_ny + 0.035) / 0.070, 0.0, 1.0) * is_cover
    perimeter_groove = np.exp(-(d_ny / 0.042) ** 2) * is_cover * above_lip

    rng = np.random.default_rng(2026)
    pebble = rng.normal(0.0, 0.020, (S, S)).astype(np.float32)
    pebble_blur = (
        np.asarray(
            Image.fromarray(np.clip((pebble * 8.0 + 0.5) * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)),
            dtype=np.float32,
        )
        / 255.0
        - 0.5
    )

    # Triplanar isotropic ballistic Kevlar weave (720 cycles/m) — zero stretching on side walls, rear & nose!
    kf = 720.0 * math.pi
    w_xz = 0.5 + 0.30 * np.sin(X_u * kf) * np.sin(Z_u * kf) + 0.20 * np.cos(X_u * kf + 0.5 * math.pi) * np.cos(Z_u * kf)
    w_yz = 0.5 + 0.30 * np.sin(Y_u * kf) * np.sin(Z_u * kf) + 0.20 * np.cos(Y_u * kf + 0.5 * math.pi) * np.cos(Z_u * kf)
    w_xy = 0.5 + 0.30 * np.sin(X_u * kf) * np.sin(Y_u * kf) + 0.20 * np.cos(X_u * kf + 0.5 * math.pi) * np.cos(Y_u * kf)
    wx, wy, wz = Nx * Nx, Ny * Ny, Nz * Nz
    wsum = np.maximum(wx + wy + wz, 1e-6)
    kev_weave = np.clip((w_xz * wy + w_yz * wx + w_xy * wz) / wsum, 0.0, 1.0)
    kev_h = np.clip(0.48 + 0.16 * (kev_weave - 0.5) + pebble_blur * 0.06, 0.0, 1.0)
    shell_h = np.clip(0.50 + rng.normal(0.0, 0.012, (S, S)).astype(np.float32), 0.0, 1.0)

    # Physical 19.5 mm 45-degree Diamond/Karo Quilt on (X_u, Z_u)
    pitch_m = 0.0195
    rp = (X_u + Z_u) / (pitch_m * math.sqrt(2.0))
    rq = (X_u - Z_u) / (pitch_m * math.sqrt(2.0))
    fp = np.abs((rp - np.floor(rp)) - 0.5) * 2.0
    fq = np.abs((rq - np.floor(rq)) - 0.5) * 2.0
    seam_dist = np.minimum(1.0 - fp, 1.0 - fq)
    pillow = np.clip(seam_dist / 0.28, 0.0, 1.0) ** 0.50
    seam_groove = np.exp(-(seam_dist / 0.058) ** 2)
    stitch_dash = ((np.sin(rp * 18.0 * math.pi) * np.sin(rq * 18.0 * math.pi)) > 0.1).astype(np.float32) * np.exp(-(seam_dist / 0.032) ** 2)
    quilt_only_h = np.clip(0.26 + 0.62 * pillow - 0.30 * seam_groove - 0.06 * stitch_dash, 0.05, 1.0)

    # Canonical Top-Down Decal Projection (ZERO mirroring, ZERO UV distortion!)
    x_min, x_max, z_min, z_max = -0.075, 0.075, -0.115, 0.135
    p_mask_c, p_ring_c, p_emb_c, p_slit_c = build_pivotal_patch_canvas(S, x_min, x_max, z_min, z_max)

    # Bold diagonal LEGEND / ULYSSES emboss on rear-right top cheek (X_u = +0.029 m, Z_u = -0.049 m, cf. 31928.jpg!)
    brand_c = Image.new("L", (S, S), 0)
    stamp = Image.new("L", (int(S * 0.36), int(S * 0.14)), 0)
    sd = ImageDraw.Draw(stamp)
    f_leg = load_font(int(S * 0.062), bold=True)
    f_uly = load_font(int(S * 0.038), bold=True)
    sd.text((6, 4), "LEGEND", fill=255, font=f_leg)
    sd.text((8, int(S * 0.072)), "ULYSSES", fill=240, font=f_uly)
    # Tilt parallel to the rear-right contour in top-down space (nose=TOP, rear=BOTTOM, +X_u=RIGHT)
    stamp_rot = stamp.rotate(48, resample=Image.Resampling.BICUBIC, expand=True)
    bx_c = int((0.029 - x_min) / (x_max - x_min) * (S - 1))
    by_c = int((z_max - (-0.049)) / (z_max - z_min) * (S - 1))
    brand_c.paste(stamp_rot, (bx_c - stamp_rot.width // 2, by_c - stamp_rot.height // 2), stamp_rot)
    brand_np_c = np.asarray(brand_c.filter(ImageFilter.GaussianBlur(max(0.9, S * 0.0012))), dtype=np.float32) / 255.0

    # Sample canonical canvases into UVSet0 space
    patch_mask = sample_canonical_topdown(p_mask_c, X_u, Z_u, x_min, x_max, z_min, z_max) * top_quilt_mask
    patch_ring = sample_canonical_topdown(p_ring_c, X_u, Z_u, x_min, x_max, z_min, z_max) * top_quilt_mask
    patch_emb = sample_canonical_topdown(p_emb_c, X_u, Z_u, x_min, x_max, z_min, z_max) * patch_mask
    slit_mask = sample_canonical_topdown(p_slit_c, X_u, Z_u, x_min, x_max, z_min, z_max) * patch_mask
    brand_raw = sample_canonical_topdown(brand_np_c, X_u, Z_u, x_min, x_max, z_min, z_max)
    brand_mask = brand_raw * (1.0 - patch_mask) * (top_quilt_mask > 0.65).astype(np.float32)

    # Combine quilted top height + triplanar Kevlar wrap + molded underside nylon shell
    top_inner_h = quilt_only_h * (1.0 - patch_mask) + (0.50 + 0.24 * patch_ring - 0.34 * patch_emb) * patch_mask
    top_inner_h = np.clip(top_inner_h - 0.42 * brand_mask + pebble_blur * 0.08, 0.0, 1.0)
    cover_h = top_inner_h * top_quilt_mask + kev_h * (1.0 - top_quilt_mask)
    cover_h = np.clip(cover_h - 0.28 * perimeter_groove, 0.05, 1.0)
    q_height = cover_h * is_cover + shell_h * is_shell

    non_quilt_wrap = np.clip(is_cover - top_quilt_mask, 0.0, 1.0)
    seam_masked = seam_groove * top_quilt_mask * (1.0 - patch_mask)

    q_nrm = height_to_normal_rgb(q_height, strength=9.0)
    ao = np.clip(
        (0.50 + 0.56 * q_height - 0.26 * seam_masked - 0.18 * brand_mask - 0.35 * slit_mask) * top_quilt_mask
        + (0.84 + 0.14 * kev_weave) * non_quilt_wrap
        + 0.82 * is_shell
        - 0.28 * perimeter_groove,
        0.10,
        1.0,
    )
    smoothness = np.clip(
        (0.26 + 0.07 * q_height - 0.10 * seam_masked - 0.06 * patch_mask) * top_quilt_mask
        + (0.16 + 0.04 * kev_weave) * non_quilt_wrap
        + 0.26 * is_shell,
        0.08,
        0.42,
    )
    mask_rgba = pack_mask(np.zeros_like(q_height), ao, smoothness)

    Image.fromarray(q_nrm, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_quilt_nrm.png")
    Image.fromarray(mask_rgba, mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_mask.png")
    Image.fromarray(q_nrm, mode="RGB").save(OUT_DIR / "aitken_quilt_nrm_1k.png")
    Image.fromarray(mask_rgba, mode="RGBA").save(OUT_DIR / "aitken_mask_1k.png")

    def save_quilted_albedo(top_rgb, skirt_rgb, patch_rgb, shell_rgb, slug):
        shade = 0.72 + 0.42 * q_height - 0.18 * seam_masked - 0.16 * brand_mask
        welt_mul = 1.0 - 0.26 * perimeter_groove
        rgb = np.zeros((S, S, 3), dtype=np.float32)
        for ch in range(3):
            c_top = top_rgb[ch] * shade * (1.0 - patch_mask) + patch_rgb[ch] * (0.86 + 0.20 * patch_ring - 0.65 * slit_mask) * patch_mask
            c_sk = skirt_rgb[ch] * (0.86 + 0.22 * kev_weave)
            c_sh = shell_rgb[ch]
            rgb[..., ch] = (c_top * top_quilt_mask + c_sk * non_quilt_wrap + c_sh * is_shell) * welt_mul
        im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")
        im.save(OUT_DIR / f"aitken_{slug}_alb_1k.png")
        im.resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / f"aitken_{slug}_alb.png")

    save_quilted_albedo((27, 27, 30), (19, 19, 22), (16, 16, 19), (16, 16, 18), "black")
    save_quilted_albedo((78, 46, 29), (48, 29, 19), (28, 20, 14), (18, 16, 14), "brown")

    # ------------------------------------------------------------------
    # PART B: Nightwolf ("Wolf") Edition on smooth woven ballistic Kevlar (ZERO quilt!)
    # ------------------------------------------------------------------
    wolf_ref_path = REF_DIR / "31932.jpg"
    wolf_alb = np.zeros((S, S, 3), dtype=np.float32)
    for ch, base_c in enumerate((22.0, 22.0, 25.0)):
        wolf_alb[..., ch] = base_c * (0.88 + 0.24 * kev_weave)

    if wolf_ref_path.exists():
        wref = Image.open(wolf_ref_path).convert("RGB")
        warr = np.asarray(wref, dtype=np.float32)
        lum = 0.299 * warr[..., 0] + 0.587 * warr[..., 1] + 0.114 * warr[..., 2]
        ys, xs = np.where(lum < 238.0)
        crop = wref.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
        # Flip vertically so nose (bottom of 31932.jpg) sits at TOP (+Z_u = +0.1303)
        crop_flipped = crop.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

        # Build canonical Nightwolf artwork canvas spanning X_u[-0.0675..+0.0675], Z_u[-0.1100..+0.1303]
        cw, ch_i = S, S
        crop_rs = crop_flipped.resize((cw, ch_i), Image.Resampling.BICUBIC)
        crop_rs = crop_rs.filter(ImageFilter.UnsharpMask(radius=1.8, percent=135, threshold=4))
        w_patch = np.asarray(crop_rs, dtype=np.float32)

        w_lum = 0.299 * w_patch[..., 0] + 0.587 * w_patch[..., 1] + 0.114 * w_patch[..., 2]
        w_sat = np.max(w_patch, axis=-1) - np.min(w_patch, axis=-1)
        inside_raw = np.clip((195.0 - w_lum) / 38.0, 0.0, 1.0)
        inside_im = Image.fromarray((inside_raw * 255.0).astype(np.uint8), mode="L").filter(ImageFilter.MinFilter(5))
        inside = np.asarray(inside_im, dtype=np.float32) / 255.0
        yellow_eye = ((w_patch[..., 0] > 160) & (w_patch[..., 1] > 130) & (w_patch[..., 2] < 105) & (w_sat > 55)).astype(np.float32)
        valid_mask = np.maximum(inside, yellow_eye)

        fur_norm = np.clip((w_lum[..., None] - 18.0) / 210.0, 0.0, 1.0)
        fur_boost = 15.0 + 115.0 * (fur_norm ** 1.38)
        fur_rgb = np.concatenate([fur_boost * 0.97, fur_boost * 0.99, fur_boost * 1.03], axis=-1)
        eye_rgb = np.array([248.0, 212.0, 20.0], dtype=np.float32)[None, None, :]
        wolf_canvas_rgb = fur_rgb * (1.0 - yellow_eye)[..., None] + eye_rgb * yellow_eye[..., None]

        # Sharpen golden crescent eyes cleanly on canonical canvas
        eye_boost = Image.new("RGBA", (cw, ch_i), (0, 0, 0, 0))
        for eye_side in (-1, 1):
            half_w = cw // 2
            sx0 = 0 if eye_side == -1 else half_w
            sx1 = half_w if eye_side == -1 else cw
            eye_sub = yellow_eye[:, sx0:sx1]
            if eye_sub.sum() > 8:
                eys, exs = np.where(eye_sub > 0.5)
                ecx = sx0 + float(exs.mean())
                ecy = float(eys.mean())
                pe_im = Image.new("RGBA", (96, 64), (0, 0, 0, 0))
                pe = ImageDraw.Draw(pe_im)
                pe.pieslice([14, 10, 82, 54], start=10, end=170, fill=(248, 212, 18, 255))
                rot_ang = -16 if eye_side == -1 else 16
                pr = pe_im.rotate(rot_ang, resample=Image.Resampling.BICUBIC, expand=True)
                eye_boost.paste(pr, (int(ecx - pr.width / 2), int(ecy - pr.height / 2)), pr)
        eb = np.asarray(eye_boost.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32)
        ea = eb[..., 3:4] / 255.0
        wolf_canvas_rgb = eb[..., :3] * ea + wolf_canvas_rgb * (1.0 - ea)
        wolf_canvas_a = np.maximum(valid_mask, eb[..., 3] / 255.0)

        w_rgb_uv = sample_canonical_topdown(wolf_canvas_rgb, X_u, Z_u, -0.0675, 0.0675, -0.1100, 0.1303)
        w_a_uv = sample_canonical_topdown(wolf_canvas_a, X_u, Z_u, -0.0675, 0.0675, -0.1100, 0.1303)
        eye_uv = sample_canonical_topdown(yellow_eye, X_u, Z_u, -0.0675, 0.0675, -0.1100, 0.1303)
        # Fade artwork smoothly into dark ballistic Kevlar below curved shoulder tuck
        tuck_fade = np.clip((Ny_sm - 0.28) / 0.25, 0.0, 1.0) * above_lip * is_cover
        w_blend = np.maximum(w_a_uv * tuck_fade, eye_uv * is_cover)[..., None]
        weave_mod = np.where(eye_uv > 0.3, 1.0, 0.86 + 0.28 * kev_weave)[..., None]
        wolf_alb = (w_rgb_uv * weave_mod) * w_blend + wolf_alb * (1.0 - w_blend)

    # Clean dark stitched Pivotal oval patch + slit on Nightwolf (NO Odyssey sun logo per 31932.jpg!)
    pw_c = Image.new("L", (S, S), 0)
    pwd = ImageDraw.Draw(pw_c)
    pcx = (0.0 - x_min) / (x_max - x_min) * (S - 1)
    pcy = (z_max - 0.0) / (z_max - z_min) * (S - 1)
    prx = 0.0155 / (x_max - x_min) * (S - 1)
    pry = 0.0225 / (z_max - z_min) * (S - 1)
    for deg in range(0, 360, 10):
        a0, a1 = math.radians(deg), math.radians(deg + 5.5)
        pwd.line(
            [
                (pcx + math.cos(a0) * prx * 0.88, pcy + math.sin(a0) * pry * 0.88),
                (pcx + math.cos(a1) * prx * 0.88, pcy + math.sin(a1) * pry * 0.88),
            ],
            fill=150,
            width=max(2, int(S * 0.0022)),
        )
    pwd.ellipse([pcx - prx, pcy - pry, pcx + prx, pcy + pry], outline=200, width=max(3, int(S * 0.0036)))
    pwd.line([(pcx, pcy - pry * 0.72), (pcx, pcy + pry * 0.72)], fill=255, width=max(5, int(S * 0.0068)))
    pw_emb_c = np.asarray(pw_c.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0
    pw_slit_c = np.clip((np.asarray(pw_c, dtype=np.float32) / 255.0 - 0.90) * 10.0, 0.0, 1.0)
    pw_patch = sample_canonical_topdown(p_mask_c, X_u, Z_u, x_min, x_max, z_min, z_max) * is_cover * (Ny_sm > 0.40).astype(np.float32)
    pw_ring = sample_canonical_topdown(p_ring_c, X_u, Z_u, x_min, x_max, z_min, z_max) * pw_patch
    pw_emb = sample_canonical_topdown(pw_emb_c, X_u, Z_u, x_min, x_max, z_min, z_max) * pw_patch
    pw_slit = sample_canonical_topdown(pw_slit_c, X_u, Z_u, x_min, x_max, z_min, z_max) * pw_patch

    wolf_patch_rgb = np.array([18.0, 18.0, 21.0], dtype=np.float32)[None, None, :] * (0.90 + 0.16 * pw_ring[..., None] - 0.70 * pw_slit[..., None])
    pm = (pw_patch * 0.92)[..., None]
    wolf_alb = wolf_patch_rgb * pm + wolf_alb * (1.0 - pm)
    for ch, cval in enumerate((16.0, 16.0, 18.0)):
        wolf_alb[..., ch] = wolf_alb[..., ch] * is_cover + cval * is_shell

    wolf_im = Image.fromarray(np.clip(wolf_alb, 0, 255).astype(np.uint8), mode="RGB")
    wolf_im.save(OUT_DIR / "aitken_wolf_alb_1k.png")
    wolf_im.resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_wolf_alb.png")

    wolf_h = np.clip(
        (kev_h * (1.0 - pw_patch) + (0.48 + 0.22 * pw_ring - 0.30 * pw_emb) * pw_patch) * is_cover
        + shell_h * is_shell,
        0.0,
        1.0,
    )
    wolf_nrm = height_to_normal_rgb(wolf_h, strength=4.2)
    Image.fromarray(wolf_nrm, mode="RGB").save(OUT_DIR / "aitken_wolf_nrm_1k.png")
    Image.fromarray(wolf_nrm, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_wolf_nrm.png")

    wolf_ao = np.clip((0.84 + 0.14 * kev_weave - 0.35 * pw_slit) * is_cover + 0.82 * is_shell, 0.25, 1.0)
    wolf_smooth = np.clip((0.18 + 0.04 * kev_weave) * is_cover + 0.26 * is_shell, 0.10, 0.32)
    wolf_mask_rgba = pack_mask(np.zeros_like(wolf_h), wolf_ao, wolf_smooth)
    Image.fromarray(wolf_mask_rgba, mode="RGBA").save(OUT_DIR / "aitken_wolf_mask_1k.png")
    Image.fromarray(wolf_mask_rgba, mode="RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(TEX_DIR / "aitken_wolf_mask.png")


# ---------------------------------------------------------------------------
# Blender Preview Scene Builder (uses exact parsed Vanilla_Bean mesh + UVSet0)
# ---------------------------------------------------------------------------
def build_blender_preview_mesh(mesh_data: Dict) -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVSet0")
    pts_fbx = mesh_data["pts_fbx"]
    uvs = mesh_data["uvs"]
    bvs = [bm.verts.new(Vector((float(-p[0]), float(p[2]), float(p[1])))) for p in pts_fbx]
    for fv, fuv in zip(mesh_data["faces"], mesh_data["face_uvs"]):
        try:
            f = bm.faces.new([bvs[i] for i in reversed(fv)])
            f.smooth = True
            for lp, ui in zip(f.loops, reversed(fuv)):
                lp[uv_layer].uv = (float(uvs[ui][0]), float(uvs[ui][1]))
        except Exception:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BMX_Seat_Ulysses_LegendMid")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("BMX_Seat_Ulysses_LegendMid", mesh)
    bpy.context.collection.objects.link(obj)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj


def make_mat(name: str, alb_path: Path, nrm_path: Path, mask_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.34

    ia = bpy.data.images.load(str(alb_path), check_existing=True)
    ia.colorspace_settings.name = "sRGB"
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = ia
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])

    inrm = bpy.data.images.load(str(nrm_path), check_existing=True)
    inrm.colorspace_settings.name = "Non-Color"
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = inrm
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.15
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    im = bpy.data.images.load(str(mask_path), check_existing=True)
    im.colorspace_settings.name = "Non-Color"
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = im
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(tm.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    return mat


def setup_studio(transparent: bool = False):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    world = bpy.data.worlds.new("SeatWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.10, 0.11, 0.125, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (0.42, -0.32, 0.65), (0.0, 0.01, 0.0), 38.0, 0.85, (1.0, 0.97, 0.94))
    add_area("Fill", (-0.52, 0.32, 0.38), (0.0, 0.01, 0.0), 22.0, 1.0, (0.84, 0.89, 1.0))
    add_area("Rim", (0.0, 0.52, 0.28), (0.0, 0.01, 0.0), 28.0, 0.8, (1.0, 0.98, 0.96))
    add_area("Under", (0.18, -0.22, -0.52), (0.0, 0.0, -0.01), 16.0, 0.8, (0.95, 0.96, 1.0))


def render_cam(name, loc, target, lens, w, h, out_path):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.005
    cd.clip_end = 10.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene = bpy.context.scene
    scene.camera = co
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co, do_unlink=True)
    bpy.data.cameras.remove(cd, do_unlink=True)


def main():
    print("[LegendSeat] === 1. Copying Official SDK BMX_Seat_Vanilla_Bean.fbx Verbatim ===")
    if not VANILLA_SEAT_FBX.exists():
        raise FileNotFoundError(f"Missing SDK seat FBX: {VANILLA_SEAT_FBX}")
    dst_fbx = FBX_DIR / "BMX_Seat_Ulysses_LegendMid.fbx"
    shutil.copy2(VANILLA_SEAT_FBX, dst_fbx)
    print(f"[LegendSeat] Copied {VANILLA_SEAT_FBX.name} -> {dst_fbx} ({dst_fbx.stat().st_size} B)")

    print("[LegendSeat] === 2. Baking Black / Brown / Nightwolf onto Native UVSet0 ===")
    mesh_data = parse_vanilla_seat_fbx(VANILLA_SEAT_FBX)
    build_all_seat_textures(mesh_data, size=1024)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat_blk = make_mat("Legend_Black", OUT_DIR / "aitken_black_alb_1k.png", OUT_DIR / "aitken_quilt_nrm_1k.png", OUT_DIR / "aitken_mask_1k.png")
    mat_brn = make_mat("Legend_Brown", OUT_DIR / "aitken_brown_alb_1k.png", OUT_DIR / "aitken_quilt_nrm_1k.png", OUT_DIR / "aitken_mask_1k.png")
    mat_wlf = make_mat("Legend_Wolf",  OUT_DIR / "aitken_wolf_alb_1k.png",  OUT_DIR / "aitken_wolf_nrm_1k.png",  OUT_DIR / "aitken_wolf_mask_1k.png")

    seat = build_blender_preview_mesh(mesh_data)
    seat.data.materials.append(mat_blk)

    # Export preview GLB only (DO NOT overwrite verbatim SDK FBX!)
    bpy.ops.object.select_all(action="DESELECT")
    seat.select_set(True)
    bpy.context.view_layer.objects.active = seat
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_DIR / "ulysses_legend_pivotal_seat.glb"),
        export_format="GLB",
        use_selection=True,
    )

    # Render 3 transparent 256x256 shop icons
    setup_studio(transparent=True)
    icon_specs = [
        (mat_blk, "BMX_Seat_Ulysses_LegendMid_Black_Icon.png"),
        (mat_brn, "BMX_Seat_Ulysses_LegendMid_Brown_Icon.png"),
        (mat_wlf, "BMX_Seat_Ulysses_LegendWolf_Black_Icon.png"),
    ]
    for mat, fname in icon_specs:
        seat.data.materials[0] = mat
        render_cam(f"Icon_{fname}", (0.26, -0.17, 0.28), (0.0, 0.01, 0.005), 50.0, 256, 256, ICON_DIR / fname)

    # Render 6-panel Gauntlet comparison sheet matching 31928-31932!
    bpy.context.scene.render.film_transparent = False
    panels = [
        ("BLACK TOP-DOWN (cf. 31928)",  mat_blk, (0.001, 0.01, 0.50),  (0.0, 0.01, 0.005), 48.0),
        ("BLACK 3/4 (cf. 31929)",       mat_blk, (0.24, -0.25, 0.24),  (0.0, 0.00, 0.01),  46.0),
        ("BLACK SIDE (cf. 31930)",      mat_blk, (0.44, 0.01, 0.03),   (0.0, 0.01, 0.00),  48.0),
        ("WOLF TOP-DOWN (cf. 31932)",   mat_wlf, (0.001, 0.01, 0.50),  (0.0, 0.01, 0.005), 48.0),
        ("WOLF 3/4 (cf. 31931)",        mat_wlf, (0.24, -0.22, 0.27),  (0.0, 0.01, 0.005), 46.0),
        ("BROWN 3/4",                   mat_brn, (0.24, -0.25, 0.24),  (0.0, 0.00, 0.01),  46.0),
    ]
    sheet = Image.new("RGB", (2400, 1200), (20, 22, 26))
    ds = ImageDraw.Draw(sheet)
    fl = load_font(22, bold=True)
    for i, (lbl, mat, loc, tgt, lens) in enumerate(panels):
        seat.data.materials[0] = mat
        tp = OUT_DIR / f"_tmp_seat_{i}.png"
        render_cam(f"Verify_{i}", loc, tgt, lens, 800, 600, tp)
        x0, y0 = (i % 3) * 800, (i // 3) * 600
        sheet.paste(Image.open(tp), (x0, y0))
        ds.text((x0 + 18, y0 + 14), lbl, fill=(240, 243, 248), font=fl)
        tp.unlink(missing_ok=True)
    sheet.save(OUT_DIR / "aitken_seat_verify.png")

    # Render 1920x1080 3-seat mod.io cover (Black left, Nightwolf center, Brown right)
    seat_wlf = bpy.data.objects.new("Seat_Wolf_Cover", seat.data.copy())
    seat_wlf.data.materials[0] = mat_wlf
    bpy.context.collection.objects.link(seat_wlf)
    seat_brn = bpy.data.objects.new("Seat_Brown_Cover", seat.data.copy())
    seat_brn.data.materials[0] = mat_brn
    bpy.context.collection.objects.link(seat_brn)

    seat.data.materials[0] = mat_blk
    seat.location = Vector((-0.165, 0.0, 0.0))
    seat_wlf.location = Vector((0.0, 0.0, 0.0))
    seat_brn.location = Vector((0.165, 0.0, 0.0))
    cover_p = OUT_DIR / "UlyssesLegendSeatPack_cover_1920x1080.png"
    render_cam("CoverCam", (0.34, -0.44, 0.68), (0.0, 0.00, 0.00), 38.0, 1920, 1080, cover_p)
    cov = Image.open(cover_p).convert("RGB")
    dc = ImageDraw.Draw(cov)
    dc.rectangle([48, 48, 54, 126], fill=(245, 210, 22))
    dc.text((70, 44), "ULYSSES LEGEND PIVOTAL SEAT PACK", fill=(242, 244, 247), font=load_font(42, bold=True))
    dc.text((72, 96), "BLACK  ·  NIGHTWOLF  ·  BROWN   |   SDK MID BASE  ·  TOP-ONLY QUILT  ·  KEVLAR WRAP", fill=(192, 198, 210), font=load_font(20, bold=True))
    cov.save(cover_p)

    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "aitken_seat_master.blend"))
    print("[LegendSeat] === DONE ===")


if __name__ == "__main__":
    main()
