"""Build a single-file, zero-dependency WebGL 3D Viewer (viewer/index.html) for Phone & PC.

Works:
- Offline on PC (double-click viewer/index.html — zero server, zero CORS, zero CDN)
- Offline on Phone (copy viewer/index.html to Files app / browser)
- Live on Phone & PC via GitHub Pages (https://luuke42.github.io/<repo>/)

Embeds all 4 mods:
  1. Skatepark Bockenem (Jugendtreff Konfetti) — multi-material + Scenery & Grind Splines toggles
  2. KHE MAC2+ BMX Tire (20" x 2.30") — Blackwall & Tanwall texture variants
  3. Odyssey Aitken Pivotal Seat — Classic Black & Vintage Brown quilted variants
  4. SkaterXL 8.25" Skateboard — Grip tape & custom deck graphic
"""

from __future__ import annotations

import base64
import io
import json
import os
import sys
from typing import Any, Dict, List, Tuple

from PIL import Image

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))
sys.path.insert(0, os.path.join(ROOT_DIR, "mods", "bockenem-skatepark"))
sys.path.insert(0, os.path.join(ROOT_DIR, "mods", "khe-mac2-tires"))
sys.path.insert(0, os.path.join(ROOT_DIR, "mods", "odyssey-aitken-seat"))
sys.path.insert(0, os.path.join(ROOT_DIR, "mods", "skaterxl-skateboard"))

import generate_park  # type: ignore
import generate_seat  # type: ignore
import generate_skateboard  # type: ignore
import generate_tire  # type: ignore
from mesh_utils import MeshBuilder


def encode_image_data_uri(path: str, max_size: int = 768, quality: int = 86) -> str:
    """Resize and base64-encode a texture as a compact JPEG data URI for fast mobile loading."""
    img = Image.open(path).convert("RGB")
    if max(img.size) > max_size:
        img = img.resize((max_size, max_size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def pack_mesh_for_viewer(
    mesh: MeshBuilder,
    color_fn=None,
    scenery_prefix: str = "scenery_",
    quantize: int = 4,
    flip_z: bool = False,
) -> Dict[str, Any]:
    """Serialize a MeshBuilder into compact JSON arrays grouped by material/scenery."""
    pos_flat: List[float] = []
    norm_flat: List[float] = []
    uv_flat: List[float] = []
    z_sign = -1.0 if flip_z else 1.0

    for x, y, z in mesh.positions:
        pos_flat.extend([round(x, quantize), round(y, quantize), round(z * z_sign, quantize)])
    for nx, ny, nz in mesh.normals:
        norm_flat.extend([round(nx, 3), round(ny, 3), round(nz * z_sign, 3)])
    for u, v in mesh.uvs:
        uv_flat.extend([round(u, 4), round(1.0 - v, 4)])

    def maybe_flip_indices(idxs: List[int]) -> List[int]:
        if not flip_z:
            return list(idxs)
        out: List[int] = []
        for i in range(0, len(idxs), 3):
            out.extend([idxs[i], idxs[i + 2], idxs[i + 1]])
        return out

    batches: List[Dict[str, Any]] = []
    if color_fn and mesh.groups:
        # Group indices by (is_scenery, r, g, b, specular)
        buckets: Dict[Tuple[bool, float, float, float, float], List[int]] = {}
        for gname, start, count in mesh.groups:
            r, g, b = color_fn(gname)
            gl = gname.lower()
            is_scenery = gl.startswith(scenery_prefix)
            is_metal = ("metal" in gl) or ("railing" in gl) or ("flatbar" in gl)
            spec = 0.72 if is_metal else (0.08 if ("asphalt" in gl or "grass" in gl or "canopy" in gl or "hedge" in gl) else 0.22)
            key = (is_scenery, round(r / 255.0, 3), round(g / 255.0, 3), round(b / 255.0, 3), spec)
            buckets.setdefault(key, []).extend(mesh.indices[start : start + count])

        for (is_scenery, r, g, b, spec), idxs in buckets.items():
            batches.append({
                "scenery": is_scenery,
                "color": [r, g, b],
                "spec": spec,
                "indices": maybe_flip_indices(idxs),
            })
    else:
        batches.append({
            "scenery": False,
            "color": [1.0, 1.0, 1.0],
            "spec": 0.25,
            "indices": maybe_flip_indices(mesh.indices),
        })

    return {
        "positions": pos_flat,
        "normals": norm_flat,
        "uvs": uv_flat,
        "batches": batches,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<title>BMX Streets Mods — Interactive 3D Viewer (Bockenem & Parts)</title>
<style>
  :root {
    --bg: #0f131a;
    --panel: rgba(16, 21, 29, 0.84);
    --border: rgba(255, 255, 255, 0.12);
    --accent: #f5b935;
    --accent-dim: rgba(245, 185, 53, 0.18);
    --text: #eef2f7;
    --muted: #9aa7b8;
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body {
    margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
    background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    touch-action: none; user-select: none;
  }
  #glCanvas {
    display: block; width: 100%; height: 100%;
    cursor: grab;
  }
  #glCanvas:active { cursor: grabbing; }

  /* Top model tabs */
  .top-bar {
    position: fixed; top: 10px; left: 10px; right: 10px;
    display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
    z-index: 10; pointer-events: none;
  }
  .pill-group {
    display: flex; flex-wrap: nowrap; overflow-x: auto; gap: 6px;
    background: var(--panel); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
    border: 1px solid var(--border); border-radius: 14px; padding: 6px;
    pointer-events: auto; max-width: 100%; scrollbar-width: none;
  }
  .pill-group::-webkit-scrollbar { display: none; }
  .btn {
    border: 1px solid transparent; background: transparent; color: var(--muted);
    padding: 7px 12px; border-radius: 10px; font-size: 13px; font-weight: 600;
    cursor: pointer; white-space: nowrap; transition: all 0.15s ease;
  }
  .btn:hover { color: var(--text); background: rgba(255,255,255,0.06); }
  .btn.active {
    color: #111; background: var(--accent); border-color: var(--accent);
  }
  .btn.toggle-on {
    color: var(--accent); background: var(--accent-dim); border-color: rgba(245, 185, 53, 0.45);
  }

  /* Info badge */
  .info-badge {
    position: fixed; top: 64px; left: 12px; z-index: 9;
    background: var(--panel); backdrop-filter: blur(8px);
    border: 1px solid var(--border); border-radius: 12px;
    padding: 8px 12px; font-size: 12px; line-height: 1.45;
    max-width: min(360px, calc(100vw - 24px)); pointer-events: none;
  }
  .info-badge strong { color: var(--accent); font-size: 13px; display: block; margin-bottom: 2px; }
  .info-badge span { color: var(--muted); }

  /* Bottom controls bar */
  .bottom-bar {
    position: fixed; bottom: 12px; left: 10px; right: 10px;
    display: flex; flex-direction: column; align-items: center; gap: 8px;
    z-index: 10; pointer-events: none;
  }
  .controls-row {
    display: flex; flex-wrap: wrap; justify-content: center; gap: 5px;
    background: var(--panel); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
    border: 1px solid var(--border); border-radius: 14px; padding: 6px;
    pointer-events: auto; max-width: 100%;
  }
  .hint {
    font-size: 11px; color: rgba(235,242,250,0.72);
    background: rgba(12,16,22,0.68); padding: 4px 10px; border-radius: 999px;
    border: 1px solid rgba(255,255,255,0.08);
  }
  @media (max-width: 640px) {
    .btn { padding: 7px 10px; font-size: 12px; }
    .info-badge { top: 58px; font-size: 11px; padding: 6px 10px; }
  }
</style>
</head>
<body>
<canvas id="glCanvas"></canvas>

<div class="top-bar">
  <div class="pill-group" id="modelTabs"></div>
</div>

<div class="info-badge" id="infoBadge">
  <strong id="infoTitle">Skatepark Bockenem</strong>
  <span id="infoDesc">Loading 3D scene...</span>
</div>

<div class="bottom-bar">
  <div class="controls-row" id="contextControls"></div>
  <div class="hint" id="controlHint">Drag: Orbit &bull; Pinch / Scroll: Zoom &bull; 2-Finger / Right-Drag: Pan &bull; Double-Tap / R: Reset</div>
</div>

<script>
const MODELS = __MODELS_JSON__;

// === Minimal Mat4 & Vec3 math ===
function v3Sub(a, b) { return [a[0]-b[0], a[1]-b[1], a[2]-b[2]]; }
function v3Add(a, b) { return [a[0]+b[0], a[1]+b[1], a[2]+b[2]]; }
function v3Scale(a, s) { return [a[0]*s, a[1]*s, a[2]*s]; }
function v3Dot(a, b) { return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]; }
function v3Cross(a, b) { return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]; }
function v3Norm(a) {
  const l = Math.hypot(a[0], a[1], a[2]) || 1;
  return [a[0]/l, a[1]/l, a[2]/l];
}

function mat4Perspective(fovRad, aspect, near, far) {
  const f = 1.0 / Math.tan(fovRad / 2);
  const nf = 1 / (near - far);
  return new Float32Array([
    f / aspect, 0, 0, 0,
    0, f, 0, 0,
    0, 0, (far + near) * nf, -1,
    0, 0, 2 * far * near * nf, 0
  ]);
}

function mat4LookAt(eye, target, up) {
  const z = v3Norm(v3Sub(eye, target));
  const x = v3Norm(v3Cross(up, z));
  const y = v3Cross(z, x);
  return new Float32Array([
    x[0], y[0], z[0], 0,
    x[1], y[1], z[1], 0,
    x[2], y[2], z[2], 0,
    -v3Dot(x, eye), -v3Dot(y, eye), -v3Dot(z, eye), 1
  ]);
}

function mat4Mul(a, b) {
  const out = new Float32Array(16);
  for (let c = 0; c < 4; c++) {
    for (let r = 0; r < 4; r++) {
      out[c*4 + r] =
        a[0*4 + r] * b[c*4 + 0] +
        a[1*4 + r] * b[c*4 + 1] +
        a[2*4 + r] * b[c*4 + 2] +
        a[3*4 + r] * b[c*4 + 3];
    }
  }
  return out;
}

// === WebGL Initialization ===
const canvas = document.getElementById("glCanvas");
const gl = canvas.getContext("webgl", { antialias: true, alpha: false });
if (!gl) {
  document.getElementById("infoDesc").textContent = "WebGL is not supported in this browser.";
  throw new Error("WebGL unavailable");
}
// Enable 32-bit indices if available (fallback to 16-bit since our models are < 65k verts!)
const uintExt = gl.getExtension("OES_element_index_uint");

const VS_SRC = `
attribute vec3 aPos;
attribute vec3 aNorm;
attribute vec2 aUv;
uniform mat4 uMVP;
varying vec3 vWorldPos;
varying vec3 vNorm;
varying vec2 vUv;
void main() {
  vWorldPos = aPos;
  vNorm = aNorm;
  vUv = aUv;
  gl_Position = uMVP * vec4(aPos, 1.0);
}
`;

const FS_SRC = `
precision mediump float;
varying vec3 vWorldPos;
varying vec3 vNorm;
varying vec2 vUv;
uniform vec3 uCamPos;
uniform vec3 uBaseColor;
uniform float uSpecStrength;
uniform float uUseTex;
uniform float uFlatMode;
uniform sampler2D uTex;
uniform vec3 uFogColor;
uniform float uFogStart;
uniform float uFogEnd;

void main() {
  vec3 base = uUseTex > 0.5 ? texture2D(uTex, vUv).rgb * uBaseColor : uBaseColor;
  if (uFlatMode > 0.5) {
    gl_FragColor = vec4(base, 1.0);
    return;
  }
  vec3 N = normalize(vNorm);
  vec3 V = normalize(uCamPos - vWorldPos);
  if (dot(N, V) < 0.0) N = -N;

  // Sun key light + subtle warm rim + hemisphere sky/ground ambient
  vec3 L1 = normalize(vec3(-0.42, 0.80, 0.43));
  vec3 L2 = normalize(vec3(0.55, 0.35, -0.60));
  float diff1 = max(dot(N, L1), 0.0);
  float diff2 = max(dot(N, L2), 0.0);

  vec3 H = normalize(L1 + V);
  float spec = pow(max(dot(N, H), 0.0), 36.0) * uSpecStrength;

  float hemi = N.y * 0.5 + 0.5;
  vec3 ambient = mix(vec3(0.24, 0.25, 0.27), vec3(0.42, 0.47, 0.54), hemi);
  vec3 lit = base * (ambient + vec3(0.68, 0.66, 0.62) * diff1 + vec3(0.18, 0.21, 0.25) * diff2) + vec3(spec);

  float dist = length(uCamPos - vWorldPos);
  float fog = clamp((dist - uFogStart) / max(0.001, (uFogEnd - uFogStart)), 0.0, 0.55);
  vec3 col = mix(lit, uFogColor, fog);
  gl_FragColor = vec4(col, 1.0);
}
`;

function compileShader(type, src) {
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
    throw new Error(gl.getShaderInfoLog(s));
  }
  return s;
}

const prog = gl.createProgram();
gl.attachShader(prog, compileShader(gl.VERTEX_SHADER, VS_SRC));
gl.attachShader(prog, compileShader(gl.FRAGMENT_SHADER, FS_SRC));
gl.linkProgram(prog);
gl.useProgram(prog);

const loc = {
  aPos: gl.getAttribLocation(prog, "aPos"),
  aNorm: gl.getAttribLocation(prog, "aNorm"),
  aUv: gl.getAttribLocation(prog, "aUv"),
  uMVP: gl.getUniformLocation(prog, "uMVP"),
  uCamPos: gl.getUniformLocation(prog, "uCamPos"),
  uBaseColor: gl.getUniformLocation(prog, "uBaseColor"),
  uSpecStrength: gl.getUniformLocation(prog, "uSpecStrength"),
  uUseTex: gl.getUniformLocation(prog, "uUseTex"),
  uFlatMode: gl.getUniformLocation(prog, "uFlatMode"),
  uTex: gl.getUniformLocation(prog, "uTex"),
  uFogColor: gl.getUniformLocation(prog, "uFogColor"),
  uFogStart: gl.getUniformLocation(prog, "uFogStart"),
  uFogEnd: gl.getUniformLocation(prog, "uFogEnd"),
};

// === Scene State ===
let currentModelId = "bockenem";
let showScenery = true;
let showSplines = true;
let wireframeMode = false;
let autoSpin = false;
let activeVariant = 0;

// Spherical orbit camera
const cam = {
  target: [0, 0.8, 0],
  yaw: 0.72,
  pitch: 0.52,
  dist: 26,
  minDist: 0.15,
  maxDist: 80,
};

let gpuCache = {};

function createTextureFromDataURI(uri) {
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([80, 80, 80, 255]));
  const img = new Image();
  img.onload = () => {
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.generateMipmap(gl.TEXTURE_2D);
  };
  img.src = uri;
  return tex;
}

function getGpuModel(id) {
  if (gpuCache[id]) return gpuCache[id];
  const m = MODELS[id];
  const posBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(m.mesh.positions), gl.STATIC_DRAW);

  const normBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, normBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(m.mesh.normals), gl.STATIC_DRAW);

  const uvBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, uvBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(m.mesh.uvs), gl.STATIC_DRAW);

  const idxType = uintExt ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT;
  const batches = m.mesh.batches.map(b => {
    const ib = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    const arr = uintExt ? new Uint32Array(b.indices) : new Uint16Array(b.indices);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, arr, gl.STATIC_DRAW);

    // Wireframe line pairs
    const wire = [];
    for (let i = 0; i < b.indices.length; i += 3) {
      wire.push(b.indices[i], b.indices[i+1], b.indices[i+1], b.indices[i+2], b.indices[i+2], b.indices[i]);
    }
    const wb = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, wb);
    const warr = uintExt ? new Uint32Array(wire) : new Uint16Array(wire);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, warr, gl.STATIC_DRAW);

    return {
      scenery: b.scenery,
      color: b.color,
      spec: b.spec,
      ibo: ib,
      count: b.indices.length,
      wbo: wb,
      wcount: wire.length,
    };
  });

  // Optional grind splines line buffer
  let splineBuf = null, splineCount = 0;
  if (m.splines && m.splines.length) {
    const pts = [];
    for (const sp of m.splines) {
      pts.push(sp.p0[0], sp.p0[1] + 0.035, sp.p0[2]);
      pts.push(sp.p1[0], sp.p1[1] + 0.035, sp.p1[2]);
    }
    splineBuf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, splineBuf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(pts), gl.STATIC_DRAW);
    splineCount = pts.length / 3;
  }

  const textures = (m.textures || []).map(t => ({
    label: t.label,
    tex: createTextureFromDataURI(t.dataUri)
  }));

  gpuCache[id] = { posBuf, normBuf, uvBuf, batches, idxType, splineBuf, splineCount, textures };
  return gpuCache[id];
}

function applyPreset(p) {
  cam.target = [...p.target];
  cam.yaw = p.yaw;
  cam.pitch = p.pitch;
  cam.dist = p.dist;
}

function selectModel(id) {
  currentModelId = id;
  activeVariant = 0;
  const m = MODELS[id];
  cam.minDist = m.minDist;
  cam.maxDist = m.maxDist;
  autoSpin = !!m.defaultSpin;
  applyPreset(m.presets[0]);

  document.getElementById("infoTitle").textContent = m.title;
  document.getElementById("infoDesc").textContent = m.subtitle;
  rebuildUI();
}

function rebuildUI() {
  const tabs = document.getElementById("modelTabs");
  tabs.innerHTML = "";
  for (const id of Object.keys(MODELS)) {
    const b = document.createElement("button");
    b.className = "btn" + (id === currentModelId ? " active" : "");
    b.textContent = MODELS[id].tabLabel;
    b.onclick = () => selectModel(id);
    tabs.appendChild(b);
  }

  const ctrl = document.getElementById("contextControls");
  ctrl.innerHTML = "";
  const m = MODELS[currentModelId];

  // Camera presets
  for (const p of m.presets) {
    const b = document.createElement("button");
    b.className = "btn";
    b.textContent = p.label;
    b.onclick = () => { autoSpin = false; applyPreset(p); rebuildUI(); };
    ctrl.appendChild(b);
  }

  // Texture variant buttons (for tire & seat)
  if (m.textures && m.textures.length > 1) {
    m.textures.forEach((t, idx) => {
      const b = document.createElement("button");
      b.className = "btn" + (activeVariant === idx ? " toggle-on" : "");
      b.textContent = t.label;
      b.onclick = () => { activeVariant = idx; rebuildUI(); };
      ctrl.appendChild(b);
    });
  }

  // Park-specific toggles
  if (currentModelId === "bockenem") {
    const scBtn = document.createElement("button");
    scBtn.className = "btn" + (showScenery ? " toggle-on" : "");
    scBtn.textContent = showScenery ? "Scenery: ON" : "Scenery: OFF";
    scBtn.onclick = () => { showScenery = !showScenery; rebuildUI(); };
    ctrl.appendChild(scBtn);

    const spBtn = document.createElement("button");
    spBtn.className = "btn" + (showSplines ? " toggle-on" : "");
    spBtn.textContent = showSplines ? "Grind Splines: ON" : "Grind Splines: OFF";
    spBtn.onclick = () => { showSplines = !showSplines; rebuildUI(); };
    ctrl.appendChild(spBtn);
  } else {
    const spinBtn = document.createElement("button");
    spinBtn.className = "btn" + (autoSpin ? " toggle-on" : "");
    spinBtn.textContent = autoSpin ? "Spin: ON" : "Spin: OFF";
    spinBtn.onclick = () => { autoSpin = !autoSpin; rebuildUI(); };
    ctrl.appendChild(spinBtn);
  }

  const wfBtn = document.createElement("button");
  wfBtn.className = "btn" + (wireframeMode ? " toggle-on" : "");
  wfBtn.textContent = wireframeMode ? "Wireframe: ON" : "Wireframe";
  wfBtn.onclick = () => { wireframeMode = !wireframeMode; rebuildUI(); };
  ctrl.appendChild(wfBtn);
}

// === Mouse & Multi-Touch Orbit / Zoom / Pan ===
let isDragging = false, dragMode = "orbit", lastX = 0, lastY = 0;
let activeTouches = new Map();
let lastPinchDist = 0, lastTapTime = 0;

function panCamera(dx, dy) {
  const speed = cam.dist * 0.0014;
  const cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw);
  const cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
  const eye = [
    cam.target[0] + cam.dist * cp * sy,
    cam.target[1] + cam.dist * sp,
    cam.target[2] + cam.dist * cp * cy
  ];
  const fwd = v3Norm(v3Sub(cam.target, eye));
  const right = v3Norm(v3Cross(fwd, [0, 1, 0]));
  const up = v3Cross(right, fwd);
  cam.target = v3Add(cam.target, v3Scale(right, -dx * speed));
  cam.target = v3Add(cam.target, v3Scale(up, dy * speed));
}

canvas.addEventListener("contextmenu", e => e.preventDefault());

canvas.addEventListener("mousedown", e => {
  autoSpin = false;
  isDragging = true;
  dragMode = (e.button === 2 || e.shiftKey) ? "pan" : "orbit";
  lastX = e.clientX; lastY = e.clientY;
});

window.addEventListener("mousemove", e => {
  if (!isDragging) return;
  const dx = e.clientX - lastX;
  const dy = e.clientY - lastY;
  lastX = e.clientX; lastY = e.clientY;
  if (dragMode === "pan") {
    panCamera(dx, dy);
  } else {
    cam.yaw -= dx * 0.0065;
    cam.pitch = Math.max(-1.42, Math.min(1.52, cam.pitch + dy * 0.0065));
  }
});

window.addEventListener("mouseup", () => { isDragging = false; });

canvas.addEventListener("wheel", e => {
  e.preventDefault();
  const factor = Math.exp(e.deltaY * 0.0011);
  cam.dist = Math.max(cam.minDist, Math.min(cam.maxDist, cam.dist * factor));
}, { passive: false });

window.addEventListener("keydown", e => {
  if (e.key === "r" || e.key === "R") {
    applyPreset(MODELS[currentModelId].presets[0]);
  }
});

// Touch events for iOS & Android phones
canvas.addEventListener("touchstart", e => {
  e.preventDefault();
  autoSpin = false;
  const now = Date.now();
  if (e.touches.length === 1 && now - lastTapTime < 280) {
    applyPreset(MODELS[currentModelId].presets[0]);
  }
  if (e.touches.length === 1) lastTapTime = now;

  for (const t of e.changedTouches) activeTouches.set(t.identifier, { x: t.clientX, y: t.clientY });
  if (activeTouches.size === 2) {
    const pts = Array.from(activeTouches.values());
    lastPinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
  }
}, { passive: false });

canvas.addEventListener("touchmove", e => {
  e.preventDefault();
  if (e.touches.length === 1 && activeTouches.size === 1) {
    const t = e.touches[0];
    const prev = activeTouches.get(t.identifier);
    if (prev) {
      const dx = t.clientX - prev.x;
      const dy = t.clientY - prev.y;
      cam.yaw -= dx * 0.0075;
      cam.pitch = Math.max(-1.42, Math.min(1.52, cam.pitch + dy * 0.0075));
      prev.x = t.clientX; prev.y = t.clientY;
    }
  } else if (e.touches.length === 2) {
    const t0 = e.touches[0], t1 = e.touches[1];
    const p0 = activeTouches.get(t0.identifier);
    const p1 = activeTouches.get(t1.identifier);
    if (p0 && p1) {
      const oldMidX = (p0.x + p1.x) * 0.5, oldMidY = (p0.y + p1.y) * 0.5;
      const newMidX = (t0.clientX + t1.clientX) * 0.5, newMidY = (t0.clientY + t1.clientY) * 0.5;
      panCamera(newMidX - oldMidX, newMidY - oldMidY);

      const dist = Math.hypot(t0.clientX - t1.clientX, t0.clientY - t1.clientY);
      if (lastPinchDist > 4 && dist > 4) {
        cam.dist = Math.max(cam.minDist, Math.min(cam.maxDist, cam.dist * (lastPinchDist / dist)));
      }
      lastPinchDist = dist;
      p0.x = t0.clientX; p0.y = t0.clientY;
      p1.x = t1.clientX; p1.y = t1.clientY;
    }
  }
}, { passive: false });

canvas.addEventListener("touchend", e => {
  for (const t of e.changedTouches) activeTouches.delete(t.identifier);
  lastPinchDist = 0;
});
canvas.addEventListener("touchcancel", e => {
  for (const t of e.changedTouches) activeTouches.delete(t.identifier);
  lastPinchDist = 0;
});

// === Render Loop ===
function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = Math.floor(window.innerWidth * dpr);
  const h = Math.floor(window.innerHeight * dpr);
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w; canvas.height = h;
    gl.viewport(0, 0, w, h);
  }
}

let lastTime = performance.now();
function render(now) {
  const dt = Math.min(0.05, (now - lastTime) * 0.001);
  lastTime = now;
  resize();

  if (autoSpin) cam.yaw += dt * 0.45;

  const isPark = currentModelId === "bockenem";
  const bg = isPark ? [0.69, 0.78, 0.86] : [0.09, 0.11, 0.15];
  gl.clearColor(bg[0], bg[1], bg[2], 1.0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);

  const eye = [
    cam.target[0] + cam.dist * Math.cos(cam.pitch) * Math.sin(cam.yaw),
    cam.target[1] + cam.dist * Math.sin(cam.pitch),
    cam.target[2] + cam.dist * Math.cos(cam.pitch) * Math.cos(cam.yaw)
  ];

  const proj = mat4Perspective(48 * Math.PI / 180, canvas.width / Math.max(1, canvas.height), cam.minDist * 0.25, cam.maxDist * 3.0);
  const view = mat4LookAt(eye, cam.target, [0, 1, 0]);
  const mvp = mat4Mul(proj, view);

  gl.uniformMatrix4fv(loc.uMVP, false, mvp);
  gl.uniform3fv(loc.uCamPos, eye);
  gl.uniform3fv(loc.uFogColor, bg);
  gl.uniform1f(loc.uFogStart, isPark ? 38.0 : 8.0);
  gl.uniform1f(loc.uFogEnd, isPark ? 95.0 : 24.0);

  const gpu = getGpuModel(currentModelId);
  gl.bindBuffer(gl.ARRAY_BUFFER, gpu.posBuf);
  gl.enableVertexAttribArray(loc.aPos);
  gl.vertexAttribPointer(loc.aPos, 3, gl.FLOAT, false, 0, 0);

  gl.bindBuffer(gl.ARRAY_BUFFER, gpu.normBuf);
  gl.enableVertexAttribArray(loc.aNorm);
  gl.vertexAttribPointer(loc.aNorm, 3, gl.FLOAT, false, 0, 0);

  gl.bindBuffer(gl.ARRAY_BUFFER, gpu.uvBuf);
  gl.enableVertexAttribArray(loc.aUv);
  gl.vertexAttribPointer(loc.aUv, 2, gl.FLOAT, false, 0, 0);

  const hasTex = gpu.textures.length > 0;
  if (hasTex) {
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, gpu.textures[activeVariant % gpu.textures.length].tex);
    gl.uniform1i(loc.uTex, 0);
  }
  gl.uniform1f(loc.uUseTex, hasTex ? 1.0 : 0.0);
  gl.uniform1f(loc.uFlatMode, 0.0);

  for (const b of gpu.batches) {
    if (b.scenery && !showScenery) continue;
    gl.uniform3fv(loc.uBaseColor, b.color);
    gl.uniform1f(loc.uSpecStrength, b.spec);
    if (wireframeMode) {
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.wbo);
      gl.drawElements(gl.LINES, b.wcount, gpu.idxType, 0);
    } else {
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.ibo);
      gl.drawElements(gl.TRIANGLES, b.count, gpu.idxType, 0);
    }
  }

  // Draw glowing BMX Streets grind splines overlay on Bockenem
  if (isPark && showSplines && gpu.splineBuf && gpu.splineCount > 0) {
    gl.bindBuffer(gl.ARRAY_BUFFER, gpu.splineBuf);
    gl.vertexAttribPointer(loc.aPos, 3, gl.FLOAT, false, 0, 0);
    gl.disableVertexAttribArray(loc.aNorm);
    gl.disableVertexAttribArray(loc.aUv);
    gl.uniform1f(loc.uUseTex, 0.0);
    gl.uniform1f(loc.uFlatMode, 1.0);
    gl.uniform3fv(loc.uBaseColor, [1.0, 0.72, 0.10]);
    gl.lineWidth(2.0);
    gl.drawArrays(gl.LINES, 0, gpu.splineCount);
  }

  requestAnimationFrame(render);
}

selectModel("bockenem");
requestAnimationFrame(render);
</script>
</body>
</html>
"""


def main() -> None:
    # 1. Skatepark Bockenem (Full with scenery + grind splines)
    park_dir = os.path.join(ROOT_DIR, "mods", "bockenem-skatepark")
    with open(os.path.join(park_dir, "layout.json"), "r", encoding="utf-8") as f:
        park_layout = json.load(f)
    park_mesh, park_splines_raw = generate_park.build_park_meshes(park_layout, include_scenery=True)
    # Convert Unity left-handed (+Z North, +X East) -> OpenGL right-handed (-Z North, +X East)
    park_data = pack_mesh_for_viewer(park_mesh, color_fn=generate_park.group_preview_color, quantize=3, flip_z=True)
    park_splines = [
        {
            "id": sp["id"],
            "type": sp["type"],
            "p0": [sp["p0"][0], sp["p0"][1], -sp["p0"][2]],
            "p1": [sp["p1"][0], sp["p1"][1], -sp["p1"][2]],
        }
        for sp in park_splines_raw
    ]

    # 2. KHE MAC2+ Tire
    tire_dir = os.path.join(ROOT_DIR, "mods", "khe-mac2-tires")
    tire_mesh = generate_tire.build_tire_mesh()
    tire_data = pack_mesh_for_viewer(tire_mesh, quantize=4)

    # 3. Odyssey Aitken Pivotal Seat
    seat_dir = os.path.join(ROOT_DIR, "mods", "odyssey-aitken-seat")
    seat_mesh = generate_seat.build_seat_mesh()
    seat_data = pack_mesh_for_viewer(seat_mesh, quantize=4)

    # 4. SkaterXL 8.25" Skateboard
    board_dir = os.path.join(ROOT_DIR, "mods", "skaterxl-skateboard")
    board_mesh = generate_skateboard.build_skateboard_mesh()
    board_data = pack_mesh_for_viewer(board_mesh, quantize=4)

    models_payload = {
        "bockenem": {
            "tabLabel": "Bockenem Park",
            "title": "Skatepark Bockenem — Jugendtreff Konfetti",
            "subtitle": "1:1 Populär precast concrete park • 11 grind splines • Toggle Scenery or camera presets below",
            "mesh": park_data,
            "splines": park_splines,
            "textures": [],
            "minDist": 4.0,
            "maxDist": 65.0,
            "defaultSpin": False,
            "presets": [
                {"label": "Wide SW (ref07)", "target": [-2.2, 1.3, -2.5], "yaw": -0.44, "pitch": 0.08, "dist": 23.5},
                {"label": "Isometric", "target": [-1.8, 0.8, 0.0], "yaw": -0.68, "pitch": 0.56, "dist": 35.0},
                {"label": "Looking North (ref04)", "target": [2.8, 1.0, -2.5], "yaw": -0.15, "pitch": 0.09, "dist": 15.5},
                {"label": "Looking South (ref05)", "target": [2.8, 1.0, 2.5], "yaw": 2.95, "pitch": 0.12, "dist": 15.5},
                {"label": "Top-Down", "target": [-1.8, 0.0, -0.5], "yaw": 0.0, "pitch": 1.50, "dist": 40.0},
            ],
        },
        "tire": {
            "tabLabel": "KHE MAC2+ Tire",
            "title": "KHE MAC2+ BMX Tire (20\" × 2.30\")",
            "subtitle": "ETRTO 55-406 folding micro-tread park tire • Switch Blackwall / Tanwall below",
            "mesh": tire_data,
            "splines": [],
            "textures": [
                {"label": "Blackwall", "dataUri": encode_image_data_uri(os.path.join(tire_dir, "output", "khe_mac2_albedo_blackwall.png"), max_size=1024, quality=88)},
                {"label": "Tanwall", "dataUri": encode_image_data_uri(os.path.join(tire_dir, "output", "khe_mac2_albedo_tanwall.png"), max_size=1024, quality=88)},
            ],
            "minDist": 0.30,
            "maxDist": 2.2,
            "defaultSpin": True,
            "presets": [
                {"label": "3/4 View", "target": [0.0, 0.0, 0.0], "yaw": 0.95, "pitch": 0.28, "dist": 0.78},
                {"label": "Sidewall", "target": [0.0, 0.0, 0.0], "yaw": 1.57, "pitch": 0.02, "dist": 0.72},
                {"label": "Tread", "target": [0.0, 0.0, 0.0], "yaw": 0.0, "pitch": 0.20, "dist": 0.72},
            ],
        },
        "seat": {
            "tabLabel": "Odyssey Aitken Seat",
            "title": "Odyssey Aitken Pivotal BMX Seat",
            "subtitle": "238 × 128 mm mid-padded quilted diamond cover + Pivotal mount boss",
            "mesh": seat_data,
            "splines": [],
            "textures": [
                {"label": "Classic Black", "dataUri": encode_image_data_uri(os.path.join(seat_dir, "output", "aitken_albedo_black.png"), max_size=768, quality=88)},
                {"label": "Vintage Brown", "dataUri": encode_image_data_uri(os.path.join(seat_dir, "output", "aitken_albedo_brown.png"), max_size=768, quality=88)},
            ],
            "minDist": 0.16,
            "maxDist": 1.2,
            "defaultSpin": True,
            "presets": [
                {"label": "3/4 Top", "target": [0.0, 0.02, 0.0], "yaw": 0.75, "pitch": 0.55, "dist": 0.38},
                {"label": "Top Quilt", "target": [0.0, 0.02, 0.0], "yaw": 0.0, "pitch": 1.48, "dist": 0.36},
                {"label": "Side Profile", "target": [0.0, 0.02, 0.0], "yaw": 1.57, "pitch": 0.08, "dist": 0.38},
            ],
        },
        "skateboard": {
            "tabLabel": "Skateboard 8.25\"",
            "title": "SkaterXL Mod — 8.25\" Popsicle Skateboard",
            "subtitle": "Concave 7-ply maple deck, griptape, trucks & 54mm wheels (MelonLoader IL2CPP mod)",
            "mesh": board_data,
            "splines": [],
            "textures": [
                {"label": "Grip & Deck", "dataUri": encode_image_data_uri(os.path.join(board_dir, "output", "deck_albedo.png"), max_size=768, quality=86)},
            ],
            "minDist": 0.35,
            "maxDist": 3.0,
            "defaultSpin": True,
            "presets": [
                {"label": "3/4 View", "target": [0.0, 0.0, 0.0], "yaw": 0.85, "pitch": 0.42, "dist": 1.05},
                {"label": "Bottom Graphic", "target": [0.0, -0.02, 0.0], "yaw": 0.70, "pitch": -0.75, "dist": 1.05},
                {"label": "Top Grip", "target": [0.0, 0.02, 0.0], "yaw": 0.0, "pitch": 1.48, "dist": 1.15},
            ],
        },
    }

    html_out = HTML_TEMPLATE.replace("__MODELS_JSON__", json.dumps(models_payload, separators=(",", ":")))

    viewer_dir = os.path.join(ROOT_DIR, "viewer")
    os.makedirs(viewer_dir, exist_ok=True)
    viewer_path = os.path.join(viewer_dir, "index.html")
    with open(viewer_path, "w", encoding="utf-8") as f:
        f.write(html_out)

    # Also write a lightweight root redirect index.html so GitHub Pages on root opens the viewer immediately
    root_index = os.path.join(ROOT_DIR, "index.html")
    with open(root_index, "w", encoding="utf-8") as f:
        f.write(
            '<!DOCTYPE html><html><head><meta charset="utf-8">'
            '<meta http-equiv="refresh" content="0; url=viewer/index.html">'
            '<title>BMX Streets Mods 3D Viewer</title></head>'
            '<body style="background:#0f131a;color:#eef2f7;font-family:sans-serif;padding:24px;">'
            'Redirecting to <a style="color:#f5b935" href="viewer/index.html">BMX Streets Mods 3D Viewer</a>...'
            '</body></html>\n'
        )

    size_kb = os.path.getsize(viewer_path) / 1024.0
    print(f"[Viewer] Built self-contained mobile+PC 3D viewer ({size_kb:.1f} KB) -> {viewer_path}")


if __name__ == "__main__":
    main()
