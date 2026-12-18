#!/usr/bin/env python3
"""
Same-Angle Video-vs-3D Animation Gauntlet Harness for BMX Streets / Skater XL.

Composites high-resolution side-by-side comparison PNGs:
  TOP ROW:    Real reference video frames extracted at exact trick timestamps via imageio-ffmpeg.
  BOTTOM ROW: Exact same-angle 3D Playwright renders from play/pose_studio.html + IK telemetry.

Usage:
  python tools/run_animation_gauntlet.py --mode bmx --video ref.mp4 --tricks all --out ./gauntlet_bmx
  python tools/run_animation_gauntlet.py --mode bmx --video ref.mp4 --tricks tabletop,turndown_seq,xup_seq --out ./gauntlet_bmx
  python tools/run_animation_gauntlet.py --mode skate --video xl.mp4 --spec-json skate_specs.json --tricks all --out ./gauntlet_skate
"""

import argparse
import functools
import http.server
import io
import json
import os
import socketserver
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAY_DIR = REPO_ROOT / "play"

BMX_TRICK_SPECS = {
    "cruise": {
        "trick": "cruise", "label": "Cruise / Ride Stance",
        "t_start": 7.35, "t_end": 7.95,
        "cam": [90, 10, 3.3, 0.88], "phases": None,
        "static_cams": [[90, 10, 3.3, 0.88], [75, 10, 3.3, 0.88], [45, 12, 3.3, 0.88], [135, 12, 3.3, 0.88], [180, 10, 3.3, 0.88]],
    },
    "manual": {
        "trick": "manual", "label": "Manual",
        "t_start": 90.75, "t_end": 91.45,
        "cam": [95, 8, 3.3, 0.85], "phases": None,
        "static_cams": [[95, 8, 3.3, 0.85], [80, 10, 3.3, 0.85], [50, 12, 3.3, 0.85], [140, 10, 3.3, 0.85], [180, 8, 3.3, 0.85]],
    },
    "bunnyhop": {
        "trick": "bunnyhop", "label": "Bunnyhop / Hip Tuck Air",
        "t_start": 34.45, "t_end": 35.60,
        "cam": [82, 8, 3.5, 0.92], "phases": [15, 70, 130, 185, 245, 315],
    },
    "tabletop": {
        "trick": "tabletop", "label": "Tabletop (Harz 32s)",
        "t_start": 32.00, "t_end": 32.73,
        "cam": [90, 10, 3.3, 0.95], "phases": [35, 105, 155, 195, 245, 305],
    },
    "invert_seq": {
        "trick": "invert_seq", "label": "Invert Front34 (Harz 60s)",
        "t_start": 60.20, "t_end": 61.06,
        "cam": [42, 10, 3.3, 0.95], "phases": [35, 105, 155, 195, 245, 305],
    },
    "turndown_seq": {
        "trick": "turndown_seq", "label": "Turndown Side-Rear34 (Harz 46s)",
        "t_start": 46.35, "t_end": 47.08,
        "cam": [145, 10, 3.3, 0.95], "phases": [30, 95, 155, 205, 255, 320],
    },
    "turndown_rear": {
        "trick": "turndown_seq", "label": "Turndown Rear (Harz 08s)",
        "t_start": 8.25, "t_end": 8.98,
        "cam": [180, 8, 3.3, 0.95], "phases": [30, 95, 155, 205, 255, 320],
    },
    "barspin_cw": {
        "trick": "barspin_cw", "label": "Barspin (Harz 37.8s)",
        "t_start": 37.80, "t_end": 38.53,
        "cam": [48, 8, 3.3, 0.92], "phases": [15, 75, 145, 220, 280, 340],
    },
    "nohander_seq": {
        "trick": "nohander_seq", "label": "Tuck No Hander Rear (Harz 56s)",
        "t_start": 55.90, "t_end": 56.70,
        "cam": [175, 10, 3.3, 0.92], "phases": [30, 95, 160, 205, 255, 320],
    },
    "dumped360_seq": {
        "trick": "dumped360_seq", "label": "Dumped 360 (Harz 04.5s)",
        "t_start": 4.50, "t_end": 5.25,
        "cam": [55, 10, 3.4, 0.95], "phases": [20, 85, 150, 215, 275, 330],
    },
    "xup_seq": {
        "trick": "xup_seq", "label": "X-Up (Harz 66.8s)",
        "t_start": 66.80, "t_end": 67.60,
        "cam": [42, 10, 3.3, 0.92], "phases": [30, 95, 160, 205, 255, 320],
    },
    "fakie": {
        "trick": "fakie", "label": "180 Fakie / Back-Pedal (Harz 91.5s)",
        "t_start": 91.20, "t_end": 93.00,
        "cam": [95, 10, 3.4, 0.85], "phases": [0, 72, 144, 216, 288, 348],
    },
}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".glb": "model/gltf-binary",
        ".png": "image/png",
        ".jpg": "image/jpeg",
    }

    def log_message(self, format, *args):
        pass


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_server(root_dir: Path):
    handler = functools.partial(QuietHandler, directory=str(root_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server, server.server_address[1]


def load_font(size: int):
    for p in ("C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def extract_video_frames(video_path: str, t_start: float, t_end: float, count: int, tile_w: int, tile_h: int):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    frames = []
    times = [t_start] if count == 1 else [t_start + (t_end - t_start) * i / (count - 1) for i in range(count)]
    with tempfile.TemporaryDirectory() as td:
        for i, ts in enumerate(times):
            out_img = Path(td) / f"f_{i}.jpg"
            cmd = [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{ts:.3f}", "-i", video_path,
                "-frames:v", "1", "-q:v", "3", str(out_img),
            ]
            subprocess.run(cmd, check=False)
            if out_img.exists():
                im = Image.open(out_img).convert("RGB")
                # Center-crop/fit preserving aspect ratio
                src_ar = im.width / max(1, im.height)
                dst_ar = tile_w / max(1, tile_h)
                if src_ar > dst_ar:
                    new_w = int(im.height * dst_ar)
                    x0 = (im.width - new_w) // 2
                    im = im.crop((x0, 0, x0 + new_w, im.height))
                else:
                    new_h = int(im.width / dst_ar)
                    y0 = (im.height - new_h) // 2
                    im = im.crop((0, y0, im.width, y0 + new_h))
                frames.append((im.resize((tile_w, tile_h), Image.Resampling.LANCZOS), f"{ts:.2f}s"))
            else:
                frames.append((Image.new("RGB", (tile_w, tile_h), (30, 30, 35)), f"{ts:.2f}s (missing)"))
    return frames


def compose_gauntlet_strip(title: str, video_frames: list, render_items: list, tile_w: int, tile_h: int) -> Image.Image:
    cols = max(len(video_frames), len(render_items), 1)
    pad = 8
    hdr_h = 44
    row_lbl_h = 22
    foot_h = 34
    w = pad + cols * (tile_w + pad)
    h = hdr_h + row_lbl_h + tile_h + pad + row_lbl_h + tile_h + foot_h + pad * 2
    img = Image.new("RGB", (w, h), (13, 17, 24))
    dr = ImageDraw.Draw(img)
    f_title = load_font(19)
    f_row = load_font(13)
    f_badge = load_font(12)
    f_meta = load_font(11)

    dr.rectangle([0, 0, w, hdr_h], fill=(22, 29, 42))
    dr.text((14, 11), title, fill=(245, 196, 0), font=f_title)

    y = hdr_h + 6
    dr.text((pad, y + 2), "REAL VIDEO BENCHMARK (Reference Footage)", fill=(56, 189, 248), font=f_row)
    y += row_lbl_h
    for i, (vf, vlbl) in enumerate(video_frames):
        x = pad + i * (tile_w + pad)
        img.paste(vf, (x, y))
        dr.rectangle([x, y, x + tile_w - 1, y + tile_h - 1], outline=(56, 100, 140), width=1)
        dr.rectangle([x + 4, y + 4, x + 76, y + 22], fill=(10, 14, 22))
        dr.text((x + 8, y + 6), vlbl, fill=(248, 250, 252), font=f_badge)

    y += tile_h + pad
    dr.text((pad, y + 2), "3D PROCEDURAL RENDER (Exact Same Camera Angle + Telemetry)", fill=(132, 204, 22), font=f_row)
    y += row_lbl_h

    def safe_int(v):
        try:
            fv = float(v)
            return 0 if (fv != fv) else int(round(fv))
        except Exception:
            return 0

    for i, (rf, rlbl, m) in enumerate(render_items):
        x = pad + i * (tile_w + pad)
        img.paste(rf.resize((tile_w, tile_h), Image.Resampling.LANCZOS), (x, y))
        dr.rectangle([x, y, x + tile_w - 1, y + tile_h - 1], outline=(60, 82, 55), width=1)
        bw = min(tile_w - 8, max(72, len(rlbl) * 8 + 14))
        dr.rectangle([x + 4, y + 4, x + 4 + bw, y + 22], fill=(10, 14, 22))
        dr.text((x + 8, y + 6), rlbl, fill=(248, 250, 252), font=f_badge)
        fy = y + tile_h
        dr.rectangle([x, fy, x + tile_w - 1, fy + foot_h], fill=(18, 24, 35))
        al, ar = safe_int(m.get("armLPct")), safe_int(m.get("armRPct"))
        ll, lr = safe_int(m.get("legLPct")), safe_int(m.get("legRPct"))
        pitch = safe_int(m.get("bikePitchDegActual"))
        clr = safe_int(m.get("footClearCm"))
        hbl, hbr = safe_int(m.get("hLBarCm")), safe_int(m.get("hRBarCm"))
        warn = max(al, ar, ll, lr) >= 98
        col = (252, 165, 165) if warn else (217, 249, 157)
        dr.text((x + 6, fy + 3), f"P:{pitch:+d}deg A:{al}/{ar}% L:{ll}/{lr}%", fill=col, font=f_meta)
        dr.text((x + 6, fy + 18), f"Clr:{clr:+d}cm Bar:{hbl}/{hbr}cm", fill=(148, 163, 184), font=f_meta)

    return img


def launch_browser(p):
    gpu_args = ["--enable-webgl", "--ignore-gpu-blocklist", "--use-gl=angle", "--use-angle=d3d11"]
    for ch in ("msedge", "chrome", None):
        try:
            kw = {"headless": True, "args": gpu_args}
            if ch:
                kw["channel"] = ch
            return p.chromium.launch(**kw)
        except Exception:
            continue
    return p.chromium.launch(headless=True, channel="msedge", args=["--enable-webgl", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="bmx", choices=["bmx", "skate"])
    ap.add_argument("--video", required=True)
    ap.add_argument("--spec-json", default="")
    ap.add_argument("--tricks", default="all")
    ap.add_argument("--out", required=True)
    ap.add_argument("--char", default="street", choices=["street", "female", "clone"])
    ap.add_argument("--stance", type=int, default=1)
    ap.add_argument("--height-cm", type=int, default=0)
    ap.add_argument("--custom-bmx", default="")
    ap.add_argument("--tile", default="320x250")
    args = ap.parse_args()

    tile_w, tile_h = (int(x) for x in args.tile.lower().split("x"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.spec_json:
        specs = json.loads(Path(args.spec_json).read_text(encoding="utf-8-sig"))
    else:
        specs = BMX_TRICK_SPECS

    selected = list(specs.keys()) if args.tricks.strip().lower() == "all" else [x.strip() for x in args.tricks.split(",") if x.strip()]
    bmx_cfg = json.loads(args.custom_bmx) if args.custom_bmx else None
    mode_name = "BMX" if args.mode == "bmx" else "SKATE"

    server, port = start_server(PLAY_DIR)
    url = f"http://127.0.0.1:{port}/pose_studio.html"
    summary = []
    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            ctx = browser.new_context(viewport={"width": tile_w * 2, "height": tile_h * 2}, device_scale_factor=1)
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_function("() => window.__poseStudio && window.__poseStudio.isReady()", timeout=45000)
            page.evaluate(
                """async ({ charId, mode, stance, heightCm, bmxCfg }) => {
                    window.__poseStudio.setCleanViewport(true);
                    window.__poseStudio.setHandlesVisible(false);
                    window.__poseStudio.setVehicle(mode);
                    window.__poseStudio.setStance(stance);
                    await window.__poseStudio.setCharacter(charId);
                    if (heightCm > 0) window.__poseStudio.setRiderHeightCm(heightCm);
                    if (bmxCfg) window.__poseStudio.setBmxCustom(bmxCfg);
                    window.__poseStudio.renderNow();
                }""",
                {"charId": args.char, "mode": mode_name, "stance": args.stance, "heightCm": args.height_cm, "bmxCfg": bmx_cfg},
            )
            page.wait_for_timeout(150)
            canvas = page.locator("#canvasWrap canvas")

            for key in selected:
                sp = specs.get(key)
                if not sp:
                    print(f"[WARN] Unknown trick spec: {key}", file=sys.stderr)
                    continue
                phases = sp.get("phases")
                cams = sp.get("static_cams")
                n = len(phases) if phases else len(cams)
                vframes = extract_video_frames(args.video, sp["t_start"], sp["t_end"], n, tile_w, tile_h)
                ritems = []
                max_a, max_l = 0, 0
                if phases:
                    az, el, dist, ty = sp["cam"]
                    for ph in phases:
                        m = page.evaluate(
                            """({ tid, ph, az, el, dist, ty }) => {
                                window.__poseStudio.setTrick(tid, ph);
                                window.__poseStudio.setCustomCamera(az, el, dist, ty);
                                window.__poseStudio.renderNow();
                                return window.__poseStudio.getMetrics();
                            }""",
                            {"tid": sp["trick"], "ph": ph, "az": az, "el": el, "dist": dist, "ty": ty},
                        )
                        page.wait_for_timeout(30)
                        im = Image.open(io.BytesIO(canvas.screenshot(type="png"))).convert("RGB")
                        ritems.append((im, f"{ph}deg", m))
                        max_a = max(max_a, int(m.get("armLPct") or 0), int(m.get("armRPct") or 0))
                        max_l = max(max_l, int(m.get("legLPct") or 0), int(m.get("legRPct") or 0))
                else:
                    for ci, (az, el, dist, ty) in enumerate(cams):
                        m = page.evaluate(
                            """({ tid, az, el, dist, ty }) => {
                                window.__poseStudio.setTrick(tid, null);
                                window.__poseStudio.setCustomCamera(az, el, dist, ty);
                                window.__poseStudio.renderNow();
                                return window.__poseStudio.getMetrics();
                            }""",
                            {"tid": sp["trick"], "az": az, "el": el, "dist": dist, "ty": ty},
                        )
                        page.wait_for_timeout(30)
                        im = Image.open(io.BytesIO(canvas.screenshot(type="png"))).convert("RGB")
                        ritems.append((im, f"az{az}", m))
                        max_a = max(max_a, int(m.get("armLPct") or 0), int(m.get("armRPct") or 0))
                        max_l = max(max_l, int(m.get("legLPct") or 0), int(m.get("legRPct") or 0))

                stance_lbl = "left_fwd" if args.stance >= 0 else "right_fwd"
                h_lbl = f" {args.height_cm}cm" if args.height_cm else ""
                g_lbl = " customGeo" if bmx_cfg else ""
                strip = compose_gauntlet_strip(
                    f"GAUNTLET: {sp['label']}  |  {mode_name} · {args.char}{h_lbl}{g_lbl} · {stance_lbl}",
                    vframes, ritems, tile_w, tile_h,
                )
                out_p = out_dir / f"gauntlet_{key}_{args.char}{'_geo' if bmx_cfg else ''}.png"
                strip.save(out_p, optimize=True)
                summary.append({"key": key, "file": str(out_p), "maxArmPct": max_a, "maxLegPct": max_l})
                print(f"[OK] {key}: {out_p} maxArm={max_a}% maxLeg={max_l}%")
            if errs:
                print(f"[PAGE ERRORS] {errs}", file=sys.stderr)
            browser.close()
    finally:
        server.shutdown()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
