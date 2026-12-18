#!/usr/bin/env python3
"""
Playwright + Pillow Contact-Sheet Generator for Luuke42 Pose Studio.

Starts a temporary localhost HTTP server for `play/`, launches headless Microsoft
Edge (no browser download required) via Playwright, drives `window.__poseStudio`,
captures WebGL frames across trick phases & camera angles, and composites labeled
contact-sheet PNGs with live IK/clearance telemetry.

Usage examples:
  python tools/capture_pose_contact_sheet.py --tricks barspin_cw,whip_hop
  python tools/capture_pose_contact_sheet.py --tricks turndown,toboggan,invert --cams side,front34,front34R,rear34
  python tools/capture_pose_contact_sheet.py --tricks all --out ./contact_sheets
"""

import argparse
import functools
import http.server
import io
import json
import mimetypes
import os
import socketserver
import sys
import threading
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAY_DIR = REPO_ROOT / "play"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".glb": "model/gltf-binary",
        ".gltf": "model/gltf+json",
        ".wasm": "application/wasm",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".svg": "image/svg+xml",
    }

    def log_message(self, format, *args):
        pass


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_static_server(root_dir: Path):
    handler = functools.partial(QuietHandler, directory=str(root_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def load_font(size: int):
    for candidate in (
        "C:/Windows/Fonts/consolab.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ):
        if os.path.exists(candidate):
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                pass
    return ImageFont.load_default()


def compose_sheet(title: str, rows: list, tile_w: int, tile_h: int) -> Image.Image:
    """rows = [ (row_label, [ (img, label, metrics_dict), ... ]), ... ]"""
    max_cols = max((len(r[1]) for r in rows), default=1)
    header_h = 46
    row_hdr_h = 24
    footer_h = 34
    pad = 8

    sheet_w = pad + max_cols * (tile_w + pad)
    sheet_h = header_h + sum(row_hdr_h + tile_h + footer_h + pad for _ in rows) + pad

    sheet = Image.new("RGB", (sheet_w, sheet_h), (14, 18, 26))
    draw = ImageDraw.Draw(sheet)
    font_title = load_font(20)
    font_row = load_font(14)
    font_tile = load_font(13)
    font_meta = load_font(11)

    draw.rectangle([0, 0, sheet_w, header_h], fill=(22, 29, 42))
    draw.text((14, 12), title, fill=(245, 196, 0), font=font_title)

    y = header_h + pad // 2
    for row_label, items in rows:
        draw.text((pad, y + 3), row_label, fill=(91, 201, 169), font=font_row)
        y += row_hdr_h
        for col_idx, (img, label, m) in enumerate(items):
            x = pad + col_idx * (tile_w + pad)
            resized = img.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            sheet.paste(resized, (x, y))
            draw.rectangle([x, y, x + tile_w - 1, y + tile_h - 1], outline=(50, 62, 82), width=1)

            # Top-left badge
            badge_w = min(tile_w - 8, max(90, len(label) * 8 + 14))
            draw.rectangle([x + 4, y + 4, x + 4 + badge_w, y + 24], fill=(12, 16, 24))
            draw.text((x + 10, y + 7), label, fill=(248, 250, 252), font=font_tile)

            # Footer metrics bar
            fy = y + tile_h
            draw.rectangle([x, fy, x + tile_w - 1, fy + footer_h], fill=(18, 24, 35))
            def safe_int(val):
                try:
                    f = float(val)
                    return 0 if (f != f) else int(round(f))
                except Exception:
                    return 0
            arm_l = safe_int(m.get("armLPct"))
            arm_r = safe_int(m.get("armRPct"))
            leg_l = safe_int(m.get("legLPct"))
            leg_r = safe_int(m.get("legRPct"))
            pitch = safe_int(m.get("bikePitchDegActual"))
            clr = safe_int(m.get("footClearCm"))
            hb_l = safe_int(m.get("hLBarCm"))
            hb_r = safe_int(m.get("hRBarCm"))
            warn = (max(arm_l, arm_r, leg_l, leg_r) >= 99) or (clr < -5)
            txt_col = (252, 165, 165) if warn else (217, 249, 157)
            line1 = f"Pitch:{pitch:+d}deg  Arm:{arm_l}/{arm_r}%  Leg:{leg_l}/{leg_r}%"
            line2 = f"FootClr:{clr:+d}cm  HandBar:{hb_l}/{hb_r}cm"
            draw.text((x + 6, fy + 3), line1, fill=txt_col, font=font_meta)
            draw.text((x + 6, fy + 18), line2, fill=(148, 163, 184), font=font_meta)

        y += tile_h + footer_h + pad

    return sheet


def launch_browser(playwright, headless: bool = True):
    gpu_args = [
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--use-gl=angle",
        "--use-angle=d3d11",
    ]
    for channel in ("msedge", "chrome", None):
        try:
            kwargs = {"headless": headless, "args": gpu_args}
            if channel:
                kwargs["channel"] = channel
            return playwright.chromium.launch(**kwargs)
        except Exception:
            continue
    # Software fallback
    return playwright.chromium.launch(
        headless=headless,
        channel="msedge",
        args=["--enable-webgl", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
    )


def main():
    parser = argparse.ArgumentParser(description="Capture Pose Studio contact sheets with Playwright")
    parser.add_argument("--tricks", default="barspin_cw,whip_hop", help="Comma-separated trick IDs or 'all'")
    parser.add_argument("--phases", default="0,60,120,180,240,300", help="Comma-separated phase degrees for animated tricks")
    parser.add_argument("--cams", default="side,front34", help="Comma-separated camera presets for phased tricks")
    parser.add_argument("--static-cams", default="side,front34,front34R,rear34", help="Camera presets for static tricks")
    parser.add_argument("--char", default="street", choices=["street", "female", "clone"])
    parser.add_argument("--height-cm", type=int, default=0, help="Override rider height in cm (e.g. 145, 160, 190)")
    parser.add_argument("--bmx-json", default="", help="Optional JSON string of BMX custom settings for applySettings")
    parser.add_argument("--mode", default="BMX", choices=["BMX", "BMX24", "MTB", "FIXIE", "SKATE"])
    parser.add_argument("--stance", type=int, default=1, help="1 = left_fwd, -1 = right_fwd")
    parser.add_argument("--handles", action="store_true", help="Show 3D drag handles in screenshots")
    parser.add_argument("--tile", default="440x330", help="Tile WxH in pixels")
    parser.add_argument("--out", default=str(REPO_ROOT / "tools" / "contact_sheets"), help="Output directory")
    parser.add_argument("--headed", action="store_true", help="Run visible browser window for debugging")
    args = parser.parse_args()

    tile_w, tile_h = (int(x) for x in args.tile.lower().split("x"))
    phases = [int(p.strip()) for p in args.phases.split(",") if p.strip()]
    cams = [c.strip() for c in args.cams.split(",") if c.strip()]
    static_cams = [c.strip() for c in args.static_cams.split(",") if c.strip()]

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    server, port = start_static_server(PLAY_DIR)
    url = f"http://127.0.0.1:{port}/pose_studio.html"
    results = []

    try:
        with sync_playwright() as p:
            browser = launch_browser(p, headless=not args.headed)
            context = browser.new_context(viewport={"width": tile_w * 2, "height": tile_h * 2}, device_scale_factor=1)
            page = context.new_page()

            console_errors = []
            page.on("pageerror", lambda err: console_errors.append(str(err)))

            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_function("() => window.__poseStudio && window.__poseStudio.isReady()", timeout=45000)

            bmx_cfg = None
            if args.bmx_json:
                p_cfg = Path(args.bmx_json)
                bmx_cfg = json.loads(p_cfg.read_text(encoding="utf-8-sig")) if p_cfg.exists() else json.loads(args.bmx_json)
            page.evaluate(
                """async ({ charId, mode, stance, showHandles, heightCm, bmxCfg }) => {
                    window.__poseStudio.setCleanViewport(true);
                    window.__poseStudio.setHandlesVisible(showHandles);
                    window.__poseStudio.setVehicle(mode);
                    window.__poseStudio.setStance(stance);
                    await window.__poseStudio.setCharacter(charId);
                    if (heightCm && heightCm > 0) window.__poseStudio.setRiderHeightCm(heightCm);
                    if (bmxCfg) window.__poseStudio.setBmxCustom(bmxCfg);
                    window.__poseStudio.renderNow();
                }""",
                {
                    "charId": args.char,
                    "mode": args.mode,
                    "stance": args.stance,
                    "showHandles": args.handles,
                    "heightCm": args.height_cm,
                    "bmxCfg": bmx_cfg,
                },
            )
            page.wait_for_timeout(200)

            all_tricks = page.evaluate("() => window.__poseStudio.listTricks()")
            trick_map = {t["id"]: t for t in all_tricks}
            if args.tricks.strip().lower() == "all":
                selected_ids = [t["id"] for t in all_tricks]
            else:
                selected_ids = [x.strip() for x in args.tricks.split(",") if x.strip()]

            canvas = page.locator("#canvasWrap canvas")

            for tid in selected_ids:
                if tid not in trick_map:
                    print(f"[WARN] Unknown trick id: {tid}", file=sys.stderr)
                    continue
                tr = trick_map[tid]
                rows = []
                trick_metrics = []

                if tr.get("hasPhase"):
                    for cam in cams:
                        row_items = []
                        for ph in phases:
                            m = page.evaluate(
                                """({ tid, ph, cam }) => {
                                    window.__poseStudio.setTrick(tid, ph);
                                    window.__poseStudio.setCamera(cam);
                                    window.__poseStudio.renderNow();
                                    return window.__poseStudio.getMetrics();
                                }""",
                                {"tid": tid, "ph": ph, "cam": cam},
                            )
                            page.wait_for_timeout(40)
                            png_bytes = canvas.screenshot(type="png")
                            img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
                            row_items.append((img, f"{ph}°", m))
                            trick_metrics.append({"cam": cam, **m})
                        rows.append((f"Camera: {cam}", row_items))
                else:
                    row_items = []
                    for cam in static_cams:
                        m = page.evaluate(
                            """({ tid, cam }) => {
                                window.__poseStudio.setTrick(tid, null);
                                window.__poseStudio.setCamera(cam);
                                window.__poseStudio.renderNow();
                                return window.__poseStudio.getMetrics();
                            }""",
                            {"tid": tid, "cam": cam},
                        )
                        page.wait_for_timeout(40)
                        png_bytes = canvas.screenshot(type="png")
                        img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
                        row_items.append((img, cam, m))
                        trick_metrics.append({"cam": cam, **m})
                    rows.append(("Multi-Angle Views", row_items))

                stance_str = "left_fwd" if args.stance >= 0 else "right_fwd"
                h_tag = f" · {args.height_cm}cm" if args.height_cm else ""
                g_tag = " · customGeo" if bmx_cfg else ""
                title = f"{tr['label']} ({tid})  |  {args.mode} · {args.char}{h_tag}{g_tag} · {stance_str}"
                sheet = compose_sheet(title, rows, tile_w, tile_h)
                suffix = (f"_{args.height_cm}cm" if args.height_cm else "") + ("_geo" if bmx_cfg else "")
                out_path = out_dir / f"sheet_{tid}_{args.char}{suffix}_{args.mode.lower()}.png"
                sheet.save(out_path, optimize=True)
                max_arm = max((max(m.get("armLPct") or 0, m.get("armRPct") or 0) for m in trick_metrics), default=0)
                max_leg = max((max(m.get("legLPct") or 0, m.get("legRPct") or 0) for m in trick_metrics), default=0)
                results.append({"trick": tid, "file": str(out_path), "frames": len(trick_metrics), "maxArmPct": max_arm, "maxLegPct": max_leg})
                print(f"[OK] Saved {out_path} ({sheet.width}x{sheet.height}) maxArm={max_arm}% maxLeg={max_leg}%")

            if console_errors:
                print(f"[PAGE ERRORS] {console_errors}", file=sys.stderr)
            browser.close()
    finally:
        server.shutdown()

    print(json.dumps({"captured": results}, indent=2))


if __name__ == "__main__":
    main()
