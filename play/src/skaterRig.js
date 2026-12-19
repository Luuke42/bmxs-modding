// Realistic Procedural BMX Streets & SkaterXL Character Animation Engine
// Rigged Phase I Clone Trooper (66 Mixamo Bones):
//   - Gimbal-free 3D orthonormal vert basis (smooth 0..90 deg vert transitions)
//   - Exact zero-error 2-Bone Analytical IK with true geometric hinge-plane bisector twist (zero twisted wrists/knees!)
//   - Guaranteed millimeter-accurate BMX hand-on-grip & foot-on-pedal locking with dynamic reach safety clamp
//   - Calibrated local finger-curl axes wrapping cleanly around handlebar grips
//   - Biomechanically grounded BMX (2-stage bunnyhop, Wiegetritt sprint, vert pumping, tricks) & Skate (push, ollie, flips)
import * as THREE from 'three';
import { BmxBikeRig } from './bmxBike.js';
import { loadSkatePushMocap, sampleSkatePushMocap, createSkatePushSample } from './mocapClips.js';

const _mocapPush = createSkatePushSample();

const _vA = new THREE.Vector3();
const _vB = new THREE.Vector3();
const _vC = new THREE.Vector3();
const _vFrom = new THREE.Vector3();
const _vTo = new THREE.Vector3();
const _vAxis = new THREE.Vector3();
const _vProj1 = new THREE.Vector3();
const _vProj2 = new THREE.Vector3();
const _vOrtho = new THREE.Vector3();
const _vBisect = new THREE.Vector3();
const _vDir1 = new THREE.Vector3();
const _vDir2 = new THREE.Vector3();
const _qRot = new THREE.Quaternion();
const _axisX = new THREE.Vector3(1, 0, 0);
const _qTwist = new THREE.Quaternion();
const _qParent = new THREE.Quaternion();
const _qParentInv = new THREE.Quaternion();
const _qDelta = new THREE.Quaternion();
const _qBoneW = new THREE.Quaternion();
const _qId = new THREE.Quaternion();
const _eul = new THREE.Euler();
const _matBasis = new THREE.Matrix4();
const _basisX = new THREE.Vector3();
const _basisY = new THREE.Vector3();
const _basisZ = new THREE.Vector3();
const _up = new THREE.Vector3(0, 1, 0);

// Zero-GC scratch vectors & quaternions for 120-240Hz IK & pose solving
const _skTgtFront = new THREE.Vector3();
const _skTgtBack = new THREE.Vector3();
const _skFootLW = new THREE.Vector3();
const _skFootRW = new THREE.Vector3();
const _skKneePoleL = new THREE.Vector3();
const _skKneePoleR = new THREE.Vector3();
const _skShLW = new THREE.Vector3();
const _skShRW = new THREE.Vector3();
const _skHandL = new THREE.Vector3();
const _skHandR = new THREE.Vector3();
const _skHandLW = new THREE.Vector3();
const _skHandRW = new THREE.Vector3();
const _skElbowL = new THREE.Vector3();
const _skElbowR = new THREE.Vector3();
const _skGrabW = new THREE.Vector3();
const _skBoardQ = new THREE.Quaternion();
const _skBikeQ = new THREE.Quaternion();
const _skPedLW = new THREE.Vector3();
const _skPedRW = new THREE.Vector3();
const _skGripLW = new THREE.Vector3();
const _skGripRW = new THREE.Vector3();
const _skGripLCW = new THREE.Vector3();
const _skGripRCW = new THREE.Vector3();
const _skGripDirL = new THREE.Vector3();
const _skGripDirR = new THREE.Vector3();
const _skHipW = new THREE.Vector3();
const _skMidW = new THREE.Vector3();
const _skFootDir = new THREE.Vector3();
const _skFootUp = new THREE.Vector3();
const _skPalmDown = new THREE.Vector3();
const _skTmp1 = new THREE.Vector3();
const _skTmp2 = new THREE.Vector3();
const _skTmp3 = new THREE.Vector3();
const _skBarCW = new THREE.Vector3();
const _skBarCLoc = new THREE.Vector3();
const _skSeatLoc = new THREE.Vector3();

/**
 * Exact sagittal-plane (Y-Z) Law-of-Cosines torso hinge solver:
 * Computes the forward torso pitch (rad from +Y toward +Z) so the rider's
 * shoulders naturally sit at `desiredArmFrac * armLen` from the live handlebar
 * center — automatically adapting to ANY character height (1.35m..2.00m) AND
 * ANY BMX geometry (bar height, bar tilt, top tube reach, chainstay, BB height)!
 */
function solveBmxSagittalPitch(hipY, hipZ, barY, barZ, torsoLen, armLen, desiredArmFrac, latDiff = 0.13) {
  const dy = barY - hipY;
  const dz = barZ - hipZ;
  const L = Math.max(0.12, Math.hypot(dy, dz));
  const targetArm = Math.max(0.16, armLen * desiredArmFrac);
  const armSag = Math.sqrt(Math.max(0.025, targetArm * targetArm - latDiff * latDiff));
  const baseAngle = Math.atan2(dz, dy); // angle from +Y toward +Z
  const cosA = THREE.MathUtils.clamp(
    (torsoLen * torsoLen + L * L - armSag * armSag) / Math.max(1e-4, 2 * torsoLen * L),
    -0.985,
    0.985
  );
  return THREE.MathUtils.clamp(baseAngle - Math.acos(cosA), 0.14, 1.44);
}
const _skStableQ = new THREE.Quaternion();
const _skWhipInvQ = new THREE.Quaternion();
const _skWhipOriginW = new THREE.Vector3();
const _skMatInv = new THREE.Matrix4();
const _zAxis = new THREE.Vector3(0, 0, 1);
const _deltaRoot = new THREE.Vector3();

const FINGER_NAMES = ['Index', 'Middle', 'Ring', 'Pinky'];
const FINGER_SEGS = [['1', 1.06], ['2', 1.32], ['3', 1.02]];

function smoothScalar(cur, target, rate, dt) {
  return cur + (target - cur) * (1 - Math.exp(-rate * dt));
}

function smoothVec3(cur, target, rate, dt) {
  const a = 1 - Math.exp(-rate * dt);
  cur.x += (target.x - cur.x) * a;
  cur.y += (target.y - cur.y) * a;
  cur.z += (target.z - cur.z) * a;
}

function smoothStep(edge0, edge1, x) {
  const t = THREE.MathUtils.clamp((x - edge0) / Math.max(1e-5, edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

// ============================================================================
// PHOTOREALISTIC PROCEDURAL GARMENT PBR TEXTURES (Cotton Tee, Denim, Suede, Twill)
// Built once via HTML5 Canvas, zero external fetches, multiplies cleanly with customizer colors!
// ============================================================================
let _cachedOutfitPbr = null;

function _buildNormalFromHeight(heightBuf, w, h, strength = 2.0) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  const img = ctx.createImageData(w, h);
  const d = img.data;
  for (let y = 0; y < h; y++) {
    const ym = (y - 1 + h) % h;
    const yp = (y + 1) % h;
    for (let x = 0; x < w; x++) {
      const xm = (x - 1 + w) % w;
      const xp = (x + 1) % w;
      const dx = (heightBuf[y * w + xp] - heightBuf[y * w + xm]) * strength;
      const dy = (heightBuf[yp * w + x] - heightBuf[ym * w + x]) * strength;
      const nx = -dx;
      const ny = -dy;
      const nz = 1.0;
      const inv = 1.0 / Math.hypot(nx, ny, nz);
      const o = (y * w + x) * 4;
      d[o] = Math.round((nx * inv * 0.5 + 0.5) * 255);
      d[o + 1] = Math.round((ny * inv * 0.5 + 0.5) * 255);
      d[o + 2] = Math.round((nz * inv * 0.5 + 0.5) * 255);
      d[o + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  return tex;
}

function getOutfitPbrTextures() {
  if (_cachedOutfitPbr) return _cachedOutfitPbr;
  if (typeof document === 'undefined') return null;

  const h2 = (x, y) => {
    let n = Math.imul(x, 374761393) + Math.imul(y, 668265263);
    n = Math.imul(n ^ (n >>> 13), 1274126177);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
  };

  // 1. HEAVYWEIGHT STREETWEAR COTTON T-SHIRT (512x512 Albedo + Normal + Roughness)
  //    UV: u = 0.0 center chest -> 0.5 side seams -> 1.0 center back (100% seamless!)
  //        v = 0.0 bottom hem (canvas y=H) -> 1.0 collar (canvas y=0)
  const SW = 512, SH = 512;
  const sAlbC = document.createElement('canvas'); sAlbC.width = SW; sAlbC.height = SH;
  const sAlbCtx = sAlbC.getContext('2d');
  const sAlbImg = sAlbCtx.createImageData(SW, SH);
  const sRghC = document.createElement('canvas'); sRghC.width = SW; sRghC.height = SH;
  const sRghCtx = sRghC.getContext('2d');
  const sRghImg = sRghCtx.createImageData(SW, SH);
  const sHeight = new Float32Array(SW * SH);

  for (let py = 0; py < SH; py++) {
    const v = 1.0 - py / (SH - 1);
    for (let px = 0; px < SW; px++) {
      const u = px / (SW - 1);
      const idx = py * SW + px;
      const o = idx * 4;

      const knit = Math.sin(px * 1.45) * 0.5 + Math.cos(py * 2.1 + (px & 1) * 1.5) * 0.5;
      const grain = h2(px, py) - 0.5;
      const slub = (h2(px >> 2, py >> 1) - 0.5) * 0.7;

      const sideAO = 1.0 - Math.exp(-Math.pow((u - 0.50) / 0.045, 2)) * 0.14;
      const vertGrad = 0.90 + 0.11 * Math.sin(Math.min(1, v) * Math.PI * 0.78);
      const softFold = Math.sin(u * Math.PI * 7.0 + v * 4.5) * 0.022 + Math.cos(u * Math.PI * 11.0 - v * 6.0) * 0.014;

      let val = (224 + knit * 7.5 + grain * 14 + slub * 11) * sideAO * vertGrad * (1.0 + softFold);
      let hVal = 0.5 + knit * 0.12 + grain * 0.08 + softFold * 1.4;
      let rVal = 232 + grain * 14 - knit * 6;

      // Ribbed crew-neck collar (v > 0.895) + double-needle collar seam
      if (v > 0.895) {
        const rib = Math.sin(px * 0.85) * 0.5 + 0.5;
        val = val * (0.86 + rib * 0.15);
        hVal += rib * 0.30;
        rVal = 240;
      }
      if (Math.abs(v - 0.893) < 0.007 || Math.abs(v - 0.882) < 0.004) {
        const dash = ((px >> 2) & 1) ? 0.82 : 0.95;
        val *= dash;
        hVal -= 0.14;
      }

      // Double-needle bottom hem (v < 0.068) + twin horizontal stitch lines
      if (v < 0.068) {
        const pucker = Math.sin(px * 0.18) * 0.035;
        val *= (0.93 + pucker);
        hVal += 0.08 + pucker * 1.6;
      }
      if (Math.abs(v - 0.064) < 0.004 || Math.abs(v - 0.052) < 0.004) {
        const dash = ((px >> 2) & 1) ? 0.74 : 0.96;
        val *= dash;
        hVal += ((px >> 2) & 1) ? 0.14 : -0.06;
      }

      // Vertical side-seam twin stitch (u ~ 0.50)
      if (Math.abs(u - 0.50) < 0.005) {
        val *= 0.80;
        hVal -= 0.18;
      } else if (Math.abs(Math.abs(u - 0.50) - 0.011) < 0.003) {
        const dash = ((py >> 2) & 1) ? 0.78 : 0.97;
        val *= dash;
        hVal += 0.10;
      }

      sAlbImg.data[o] = Math.max(0, Math.min(255, Math.round(val)));
      sAlbImg.data[o + 1] = Math.max(0, Math.min(255, Math.round(val * 0.992)));
      sAlbImg.data[o + 2] = Math.max(0, Math.min(255, Math.round(val * 0.978)));
      sAlbImg.data[o + 3] = 255;

      const rv = Math.max(120, Math.min(255, Math.round(rVal)));
      sRghImg.data[o] = rv; sRghImg.data[o + 1] = rv; sRghImg.data[o + 2] = rv; sRghImg.data[o + 3] = 255;
      sHeight[idx] = hVal;
    }
  }
  sAlbCtx.putImageData(sAlbImg, 0, 0);
  sRghCtx.putImageData(sRghImg, 0, 0);

  // Symmetric Streetwear Chest Emblem at u = 0.00..0.175, v = 0.56..0.77 (works on dark AND light shirts!)
  const drawPrint = (ctx, isRough) => {
    ctx.save();
    const pxW = SW * 0.175;
    const pyTop = SH * 0.235;
    const pyH = SH * 0.205;
    // Outer crisp frame box (dark charcoal base + bright off-white streetwear graphic lines that pop on dark AND light tees!)
    ctx.fillStyle = isRough ? 'rgb(168,168,168)' : 'rgba(34, 39, 48, 0.86)';
    ctx.fillRect(0, pyTop, pxW, pyH);
    ctx.fillStyle = isRough ? 'rgb(154,154,154)' : 'rgba(255, 253, 248, 0.98)';
    ctx.fillRect(0, pyTop + 6, pxW - 6, 6);
    ctx.fillRect(0, pyTop + pyH - 12, pxW - 6, 6);
    ctx.fillRect(pxW - 12, pyTop + 6, 6, pyH - 12);
    ctx.beginPath();
    ctx.moveTo(0, pyTop + 28);
    ctx.lineTo(pxW * 0.56, pyTop + pyH * 0.55);
    ctx.lineTo(pxW * 0.74, pyTop + pyH * 0.55);
    ctx.lineTo(0, pyTop + 14);
    ctx.closePath();
    ctx.fill();
    ctx.fillRect(0, pyTop + pyH * 0.63, pxW * 0.74, 7);
    ctx.fillRect(0, pyTop + pyH * 0.75, pxW * 0.54, 5);
    if (!isRough) {
      ctx.fillStyle = 'rgba(218, 215, 210, 0.26)';
      for (let k = 0; k < 220; k++) {
        ctx.fillRect(h2(k, 17) * pxW, pyTop + h2(k, 91) * pyH, 1.5, 1.5);
      }
    }
    // Clean solid streetwear back (matches live BMX Streets sheet 12 — no faint shield emblem on back!)
    ctx.restore();
  };
  drawPrint(sAlbCtx, false);
  drawPrint(sRghCtx, true);

  const shirtMap = new THREE.CanvasTexture(sAlbC);
  shirtMap.colorSpace = THREE.SRGBColorSpace;
  shirtMap.wrapS = THREE.ClampToEdgeWrapping;
  shirtMap.wrapT = THREE.ClampToEdgeWrapping;
  shirtMap.anisotropy = 4;
  const shirtRough = new THREE.CanvasTexture(sRghC);
  shirtRough.wrapS = THREE.ClampToEdgeWrapping;
  shirtRough.wrapT = THREE.ClampToEdgeWrapping;
  const shirtNormal = _buildNormalFromHeight(sHeight, SW, SH, 1.85);

  // 2. HEAVYWEIGHT STONEWASHED SKATER/BMX DENIM JEANS (512x512 Albedo + Normal + Roughness)
  const JW = 512, JH = 512;
  const jAlbC = document.createElement('canvas'); jAlbC.width = JW; jAlbC.height = JH;
  const jAlbCtx = jAlbC.getContext('2d');
  const jAlbImg = jAlbCtx.createImageData(JW, JH);
  const jRghC = document.createElement('canvas'); jRghC.width = JW; jRghC.height = JH;
  const jRghCtx = jRghC.getContext('2d');
  const jRghImg = jRghCtx.createImageData(JW, JH);
  const jHeight = new Float32Array(JW * JH);

  for (let py = 0; py < JH; py++) {
    const v = 1.0 - py / (JH - 1);
    for (let px = 0; px < JW; px++) {
      const u = px / (JW - 1);
      const idx = py * JW + px;
      const o = idx * 4;

      const twillPhase = (px + py) & 3;
      const twill = twillPhase === 0 ? 1.16 : (twillPhase === 1 ? 1.04 : 0.90);
      const warpLine = Math.sin(px * 1.55) * 0.045;
      const weftSlub = (h2(px >> 3, py) - 0.5) * 0.12;
      const micro = (h2(px, py) - 0.5) * 0.09;

      const frontDist = u / 0.30;
      const frontFade = Math.exp(-frontDist * frontDist) * Math.exp(-Math.pow((v - 0.53) / 0.27, 2)) * 0.34;
      const whiskZone = Math.exp(-Math.pow(u / 0.24, 2)) * Math.exp(-Math.pow((v - 0.80) / 0.085, 2));
      const whisker = Math.max(0, Math.sin(v * 115.0 + u * 24.0)) * whiskZone * 0.24;
      const hcZone = Math.exp(-Math.pow((1.0 - u) / 0.26, 2)) * Math.exp(-Math.pow((v - 0.44) / 0.09, 2));
      const honeycomb = Math.max(0, Math.sin(v * 95.0 - u * 18.0)) * hcZone * 0.16;
      const seamAO = 1.0 - Math.exp(-Math.pow((u - 0.50) / 0.032, 2)) * 0.24;
      const ropingFade = v < 0.055 ? (Math.sin(px * 0.38 + py * 0.45) * 0.12) : 0;

      const lum = (196 * twill * (1.0 + warpLine + weftSlub + micro + frontFade + whisker + honeycomb + ropingFade)) * seamAO;
      let r = lum * 0.94;
      let g = lum * 0.97;
      let b = lum * 1.04;
      let hVal = 0.5 + (twill - 1.0) * 0.65 + warpLine * 0.8 + whisker * 0.5 + honeycomb * 0.35 + ropingFade * 0.9;
      let rgh = 232 - frontFade * 36 + micro * 28;

      if (v > 0.915) {
        r *= 0.88; g *= 0.90; b *= 0.93;
        hVal += 0.16;
      }
      if (Math.abs(v - 0.914) < 0.005 || Math.abs(v - 0.985) < 0.005) {
        if ((px >> 2) & 1) { r = 138; g = 144; b = 154; hVal += 0.18; rgh = 205; }
      }
      if (Math.abs(u - 0.50) < 0.004) {
        r *= 0.68; g *= 0.70; b *= 0.74;
        hVal -= 0.24;
      } else if (Math.abs(Math.abs(u - 0.50) - 0.010) < 0.0032) {
        if ((py >> 2) & 1) { r = 138; g = 144; b = 154; hVal += 0.16; rgh = 200; }
      }
      if (Math.abs(v - 0.044) < 0.0045) {
        if ((px >> 2) & 1) { r = 138; g = 144; b = 154; hVal += 0.18; rgh = 204; }
      }

      jAlbImg.data[o] = Math.max(0, Math.min(255, Math.round(r)));
      jAlbImg.data[o + 1] = Math.max(0, Math.min(255, Math.round(g)));
      jAlbImg.data[o + 2] = Math.max(0, Math.min(255, Math.round(b)));
      jAlbImg.data[o + 3] = 255;

      const rv = Math.max(110, Math.min(255, Math.round(rgh)));
      jRghImg.data[o] = rv; jRghImg.data[o + 1] = rv; jRghImg.data[o + 2] = rv; jRghImg.data[o + 3] = 255;
      jHeight[idx] = hVal;
    }
  }
  jAlbCtx.putImageData(jAlbImg, 0, 0);
  jRghCtx.putImageData(jRghImg, 0, 0);

  // Denim Pockets, Belt Loops & Tonal Stitching (subtle slate-grey thread -> clean charcoal skate pants & blue denim!)
  jAlbCtx.save();
  jAlbCtx.strokeStyle = 'rgba(155, 160, 170, 0.48)';
  jAlbCtx.lineWidth = 2.0;
  jAlbCtx.setLineDash([5, 3]);
  jAlbCtx.beginPath();
  jAlbCtx.moveTo(JW * 0.19, JH * 0.09);
  jAlbCtx.quadraticCurveTo(JW * 0.24, JH * 0.20, JW * 0.48, JH * 0.21);
  jAlbCtx.stroke();
  jAlbCtx.beginPath();
  jAlbCtx.moveTo(JW * 0.055, JH * 0.09);
  jAlbCtx.lineTo(JW * 0.055, JH * 0.20);
  jAlbCtx.quadraticCurveTo(JW * 0.055, JH * 0.23, JW * 0.005, JH * 0.235);
  jAlbCtx.stroke();
  jAlbCtx.fillStyle = 'rgba(0, 0, 0, 0.10)';
  jAlbCtx.fillRect(JW * 0.68, JH * 0.155, JW * 0.24, JH * 0.16);
  jAlbCtx.strokeRect(JW * 0.68, JH * 0.155, JW * 0.24, JH * 0.16);
  jAlbCtx.beginPath();
  jAlbCtx.moveTo(JW * 0.685, JH * 0.215);
  jAlbCtx.quadraticCurveTo(JW * 0.74, JH * 0.255, JW * 0.80, JH * 0.235);
  jAlbCtx.quadraticCurveTo(JW * 0.86, JH * 0.255, JW * 0.915, JH * 0.215);
  jAlbCtx.stroke();
  jAlbCtx.setLineDash([]);
  for (const bu of [0.16, 0.47, 0.84]) {
    jAlbCtx.fillStyle = 'rgba(140, 150, 168, 0.45)';
    jAlbCtx.fillRect(JW * bu - 5, JH * 0.015, 10, JH * 0.075);
    jAlbCtx.strokeStyle = 'rgba(155, 160, 170, 0.45)';
    jAlbCtx.lineWidth = 1.6;
    jAlbCtx.strokeRect(JW * bu - 5, JH * 0.015, 10, JH * 0.075);
  }
  for (const [ru, rv] of [[0.195, 0.10], [0.465, 0.205]]) {
    jAlbCtx.fillStyle = '#d9985a';
    jAlbCtx.beginPath();
    jAlbCtx.arc(JW * ru, JH * rv, 3.6, 0, Math.PI * 2);
    jAlbCtx.fill();
    jAlbCtx.strokeStyle = '#6b421c';
    jAlbCtx.lineWidth = 1.0;
    jAlbCtx.stroke();
  }
  jAlbCtx.restore();

  const jeansMap = new THREE.CanvasTexture(jAlbC);
  jeansMap.colorSpace = THREE.SRGBColorSpace;
  jeansMap.wrapS = THREE.ClampToEdgeWrapping;
  jeansMap.wrapT = THREE.ClampToEdgeWrapping;
  jeansMap.anisotropy = 4;
  const jeansRough = new THREE.CanvasTexture(jRghC);
  jeansRough.wrapS = THREE.ClampToEdgeWrapping;
  jeansRough.wrapT = THREE.ClampToEdgeWrapping;
  const jeansNormal = _buildNormalFromHeight(jHeight, JW, JH, 2.25);

  // 3. SUEDE / CANVAS SKATE SHOE & WOVEN TWILL CAP MICRO-GRAIN (256x256 tiling)
  const MW = 256, MH = 256;
  const shoeC = document.createElement('canvas'); shoeC.width = MW; shoeC.height = MH;
  const shoeCtx = shoeC.getContext('2d');
  const shoeImg = shoeCtx.createImageData(MW, MH);
  const shoeH = new Float32Array(MW * MH);
  const capC = document.createElement('canvas'); capC.width = MW; capC.height = MH;
  const capCtx = capC.getContext('2d');
  const capImg = capCtx.createImageData(MW, MH);
  const capH = new Float32Array(MW * MH);
  for (let py = 0; py < MH; py++) {
    for (let px = 0; px < MW; px++) {
      const idx = py * MW + px;
      const o = idx * 4;
      const nS = (h2(px, py) - 0.5) * 34 + (h2(px >> 1, py >> 1) - 0.5) * 22;
      const wv = ((px & 3) === 0 || (py & 3) === 0) ? -6 : 4;
      const sv = Math.max(0, Math.min(255, Math.round(218 + nS + wv)));
      shoeImg.data[o] = sv; shoeImg.data[o + 1] = sv; shoeImg.data[o + 2] = sv; shoeImg.data[o + 3] = 255;
      shoeH[idx] = 0.5 + (nS + wv) / 90.0;

      const twC = ((px + py) & 3) === 0 ? 16 : -6;
      const nC = (h2(px, py) - 0.5) * 20;
      const cv = Math.max(0, Math.min(255, Math.round(216 + twC + nC)));
      capImg.data[o] = cv; capImg.data[o + 1] = cv; capImg.data[o + 2] = cv; capImg.data[o + 3] = 255;
      capH[idx] = 0.5 + (twC + nC) / 70.0;
    }
  }
  shoeCtx.putImageData(shoeImg, 0, 0);
  capCtx.putImageData(capImg, 0, 0);
  const shoeMap = new THREE.CanvasTexture(shoeC);
  shoeMap.colorSpace = THREE.SRGBColorSpace;
  shoeMap.wrapS = THREE.RepeatWrapping; shoeMap.wrapT = THREE.RepeatWrapping; shoeMap.repeat.set(3, 3);
  const shoeNormal = _buildNormalFromHeight(shoeH, MW, MH, 1.9);
  shoeNormal.wrapS = THREE.RepeatWrapping; shoeNormal.wrapT = THREE.RepeatWrapping; shoeNormal.repeat.set(3, 3);

  const capMap = new THREE.CanvasTexture(capC);
  capMap.colorSpace = THREE.SRGBColorSpace;
  capMap.wrapS = THREE.RepeatWrapping; capMap.wrapT = THREE.RepeatWrapping; capMap.repeat.set(3, 3);
  const capNormal = _buildNormalFromHeight(capH, MW, MH, 1.7);
  capNormal.wrapS = THREE.RepeatWrapping; capNormal.wrapT = THREE.RepeatWrapping; capNormal.repeat.set(3, 3);

  _cachedOutfitPbr = {
    shirtMap, shirtNormal, shirtRough,
    jeansMap, jeansNormal, jeansRough,
    shoeMap, shoeNormal,
    capMap, capNormal,
  };
  return _cachedOutfitPbr;
}

function updateBoneOnly(bone) {
  if (!bone) return;
  bone.updateMatrix();
  if (bone.parent) {
    bone.matrixWorld.multiplyMatrices(bone.parent.matrixWorld, bone.matrix);
  } else {
    bone.matrixWorld.copy(bone.matrix);
  }
}

function updateTwoBoneChain(b0, b1, b2) {
  updateBoneOnly(b0);
  if (b1) updateBoneOnly(b1);
  if (b2) updateBoneOnly(b2);
}

function applyWorldDeltaToBone(bone, qWorldDelta, child1 = null, child2 = null) {
  if (!bone || !bone.parent) return;
  bone.parent.getWorldQuaternion(_qParent);
  _qParentInv.copy(_qParent).invert();
  _qDelta.copy(_qParentInv).multiply(qWorldDelta).multiply(_qParent);
  bone.quaternion.premultiply(_qDelta);
  // Targeted 2-3 bone matrix update instead of traversing 30+ finger descendants recursively!
  updateTwoBoneChain(bone, child1, child2);
}

function aimBoneWithTwist(bone, child, worldDir, localPoleAxis, worldPoleDir, weight = 1.0, grandChild = null) {
  if (!bone || !child || !bone.parent) return;
  bone.getWorldPosition(_vA);
  child.getWorldPosition(_vB);
  _vFrom.subVectors(_vB, _vA);
  if (_vFrom.lengthSq() < 1e-10 || worldDir.lengthSq() < 1e-10) return;

  _vTo.copy(worldDir).normalize();
  _qRot.setFromUnitVectors(_vFrom.normalize(), _vTo);
  if (weight < 1.0) _qRot.slerp(_qId, 1.0 - weight);
  applyWorldDeltaToBone(bone, _qRot, child, grandChild);

  if (localPoleAxis && worldPoleDir && worldPoleDir.lengthSq() > 1e-6) {
    bone.getWorldQuaternion(_qBoneW);
    _vAxis.copy(localPoleAxis).applyQuaternion(_qBoneW);

    _vProj1.copy(_vAxis).addScaledVector(_vTo, -_vAxis.dot(_vTo));
    _vProj2.copy(worldPoleDir).addScaledVector(_vTo, -worldPoleDir.dot(_vTo));
    if (_vProj1.lengthSq() > 1e-6 && _vProj2.lengthSq() > 1e-6) {
      _vProj1.normalize();
      _vProj2.normalize();
      const cosA = THREE.MathUtils.clamp(_vProj1.dot(_vProj2), -1, 1);
      _vOrtho.crossVectors(_vProj1, _vProj2);
      const sinA = _vOrtho.dot(_vTo);
      const twistAng = Math.atan2(sinA, cosA) * weight;
      if (Math.abs(twistAng) > 1e-4) {
        _qTwist.setFromAxisAngle(_vTo, twistAng);
        applyWorldDeltaToBone(bone, _qTwist, child, grandChild);
      }
    }
  }
}

/**
 * Exact 2-Bone Analytical IK (NO premature shortening so hands/feet reach targets to the millimeter!).
 */
function solveTwoBoneMid(rootPos, targetPos, L1, L2, poleDir, outMid) {
  const toTarget = _vFrom.subVectors(targetPos, rootPos);
  let dist = toTarget.length();
  const minD = Math.abs(L1 - L2) + 0.025;
  const maxD = (L1 + L2) * 0.9985;
  if (dist < 1e-5) {
    outMid.copy(rootPos).addScaledVector(poleDir, L1);
    return;
  }
  const dir = _vTo.copy(toTarget).multiplyScalar(1 / dist);
  dist = Math.max(minD, Math.min(maxD, dist));

  const cosA = THREE.MathUtils.clamp((L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist), -1, 1);
  const sinA = Math.sqrt(Math.max(0, 1 - cosA * cosA));

  _vOrtho.copy(poleDir).addScaledVector(dir, -poleDir.dot(dir));
  if (_vOrtho.lengthSq() < 1e-6) _vOrtho.set(0, 0, 1);
  _vOrtho.normalize();

  outMid.copy(rootPos)
    .addScaledVector(dir, cosA * L1)
    .addScaledVector(_vOrtho, sinA * L1);
}

function addLocalBoneEuler(bone, rx, ry, rz) {
  if (!bone) return;
  _eul.set(rx, ry, rz, 'YXZ');
  _qRot.setFromEuler(_eul);
  bone.quaternion.multiply(_qRot);
}

export class CloneSkaterRig {
  constructor() {
    this.root = new THREE.Group();
    this.slopeGroup = new THREE.Group();
    this.root.add(this.slopeGroup);

    // Skateboard pivot
    this.boardPivot = new THREE.Group();
    this.slopeGroup.add(this.boardPivot);
    this.boardMesh = null;

    // 20" Street BMX / MTB / Fixie Rig
    this.bmx = new BmxBikeRig();
    this.bmx.root.visible = true;
    this.slopeGroup.add(this.bmx.root);
    this.mode = 'BMX';
    this.boardPivot.visible = false;

    // Skateboard articulated wheel, truck & customizable part references
    this.skateWheels = [];
    this.skateTrucks = [];
    this.skateWheelAngle = 0;
    this.skateDeckMat = null;
    this.skateGripMat = null;
    this.skatePlyMat = null;
    this.skateTruckMat = null;
    this.skateWheelMat = null;
    this._skateBoardParts = null;
    this._lastSkateCfg = '';
    this._deckTexCanvas = null;
    this._deckTex = null;
    this._gripTexCanvas = null;
    this._gripTex = null;

    // Character pivot (supports multiple switchable 66-bone rigs + real-time T-Shirt cloth physics!)
    this.charPivot = new THREE.Group();
    this.charPivot.visible = true;
    this.riderVisiblePref = true;
    this.slopeGroup.add(this.charPivot);
    this.characters = {};
    this.activeCharId = 'street';
    this.targetHeight = 1.70;
    this.heightScale = 1.70 / 1.78;
    this.activeCloth = null;
    this._clothState = {
      back: 0, backV: 0,
      side: 0, sideV: 0,
      lift: 0, liftV: 0,
      twist: 0, twistV: 0,
      hemBack: 0, hemBackV: 0,
      hemLift: 0, hemLiftV: 0,
      sleeveFlare: 0, sleeveFlareV: 0,
      phase: 0,
    };
    this.activePants = null;
    this._pantsState = {
      backL: 0, backLV: 0, sideL: 0, sideLV: 0, liftL: 0, liftLV: 0,
      backR: 0, backRV: 0, sideR: 0, sideRV: 0, liftR: 0, liftRV: 0,
      phase: 0,
      prevFootL: new THREE.Vector3(),
      prevFootR: new THREE.Vector3(),
      hasPrevFeet: false,
    };
    this.activeHair = null;
    this._hairState = {
      back: 0, backV: 0,
      side: 0, sideV: 0,
      lift: 0, liftV: 0,
      twist: 0, twistV: 0,
      tipBack: 0, tipBackV: 0,
      tipSide: 0, tipSideV: 0,
      tipLift: 0, tipLiftV: 0,
      gravX: 0, gravY: -1, gravZ: 0,
      phase: 0,
    };
    this._clothGravQ = new THREE.Quaternion();
    this._clothGravV = new THREE.Vector3();
    this._clothFootV = new THREE.Vector3();
    this.modelRoot = null;
    this.bones = {};
    this.restQuats = new Map();
    this._restBones = [];
    this._restQuatsArr = [];
    this.limbBones = { Left: null, Right: null };
    this.localPoleAxes = {};
    this.fingerCurlAxes = {};
    this._prevRootPos = new THREE.Vector3();
    this._hasPrevRootPos = false;
    this.hipsRestLocalY = 0;
    this.restHipWorldY = 0.895;
    this.ankleToSole = 0.078;
    this.restFootSlopeY = -0.63;
    this.modelScale = 1;
    this.legL1 = 0.39;
    this.legL2 = 0.39;
    this.armL1 = 0.27;
    this.armL2 = 0.25;
    this.torsoLen = 0.45;
    this.shoulderHalfW = 0.17;
    this.customHeightCm = 0; // 0 = use character's native height (170 / 160 / 178 cm)
    this.ready = false;
    loadSkatePushMocap();

    // Coupled 5-DOF Spring-Damper Body Physics (organic landing absorption, transition G-force & loose flow!)
    this.sprHipY = 0;
    this.sprHipVy = 0;
    this.sprPitch = 0;
    this.sprPitchV = 0;
    this.sprRoll = 0;
    this.sprRollV = 0;
    this.sprHeadPitch = 0;
    this.sprHeadPitchV = 0;
    this.sprHeadRoll = 0;
    this.sprHeadRollV = 0;
    this.sprHipX = 0;
    this.sprHipXv = 0;
    this.sprHipZ = 0;
    this.sprHipZv = 0;
    this.sprTwist = 0;
    this.sprTwistV = 0;
    this.sprArmDrop = 0;
    this.sprArmDropV = 0;
    this.sprArmSway = 0;
    this.sprArmSwayV = 0;
    this.prevVelY = 0;
    this.prevSpeed = 0;
    this.prevYawRate = 0;
    this.prevPhysState = 'GROUND';

    // Continuously smoothed pose channels (zero snapping between ground/air/trick states!)
    this.sm = {
      init: false,
      stanceYaw: -1.18,
      hipY: 0.85,
      hipDrop: 0.14,
      hipShiftX: 0,
      hipShiftZ: -0.10,
      torsoPitch: 0.64,
      torsoRoll: 0,
      footL: new THREE.Vector3(0.08, 0.16, 0.21),
      footR: new THREE.Vector3(-0.08, 0.16, -0.25),
      handL: new THREE.Vector3(0.28, 0.96, 0.26),
      handR: new THREE.Vector3(-0.28, 0.96, -0.24),
      anklePitchL: 0,
      anklePitchR: 0,
      barEnv: 0,
      kneePoleL: new THREE.Vector3(0.14, 0.22, 1.0),
      kneePoleR: new THREE.Vector3(-0.14, 0.22, 1.0),
      elbowPoleL: new THREE.Vector3(0.88, -0.32, -0.44),
      elbowPoleR: new THREE.Vector3(-0.88, -0.32, -0.44),
    };

    // Grind spark & tire dust particle pools (contact-point accurate + scale fade!)
    this.sparks = [];
    this.sparkGroup = new THREE.Group();
    this.root.add(this.sparkGroup);
    const sGeo = new THREE.BoxGeometry(0.022, 0.022, 0.095);
    const sMat = new THREE.MeshBasicMaterial({ color: 0xffd260 });
    for (let i = 0; i < 20; i++) {
      const m = new THREE.Mesh(sGeo, sMat);
      m.visible = false;
      this.sparkGroup.add(m);
      this.sparks.push({ mesh: m, vel: new THREE.Vector3(), life: 0, maxLife: 0.25 });
    }
    this.dust = [];
    const dGeo = new THREE.IcosahedronGeometry(0.055, 0);
    const dMat = new THREE.MeshBasicMaterial({ color: 0xc8c2b4, transparent: true, opacity: 0.42, depthWrite: false });
    for (let i = 0; i < 14; i++) {
      const m = new THREE.Mesh(dGeo, dMat);
      m.visible = false;
      this.sparkGroup.add(m);
      this.dust.push({ mesh: m, vel: new THREE.Vector3(), life: 0, maxLife: 0.45 });
    }
    this._animTime = 0;
  }

  applySettings(settings) {
    if (!settings) return;
    this.bmx.applySettings(settings);
    this._applySkateCustomization(settings);
    if (settings.riderChar) {
      const baseKey = settings.riderChar === 'luuke_black' ? 'luuke' : settings.riderChar;
      if (this.characters[baseKey] && this.activeCharVariant !== settings.riderChar) {
        this.setCharacterId(settings.riderChar);
      }
    }
    if (settings.riderHeightCm != null && Number(settings.riderHeightCm) !== this.customHeightCm) {
      this.setRiderHeightCm(settings.riderHeightCm);
    }
    for (const cid of ['street', 'female']) {
      const ch = this.characters[cid];
      if (!ch || !ch.outfitMats) continue;
      const om = ch.outfitMats;
      if (settings.riderShirtColor && om.shirt) om.shirt.color.set(settings.riderShirtColor);
      if (settings.riderJeansColor && om.jeans) om.jeans.color.set(settings.riderJeansColor);
      if (settings.riderShoeColor && om.shoes) om.shoes.color.set(settings.riderShoeColor);
      if (settings.riderCapColor && om.cap) om.cap.color.set(settings.riderCapColor);
      if (settings.riderHairColor && om.hair) om.hair.color.set(settings.riderHairColor);
    }
  }

  _buildCustomSkateboard() {
    // Clear previous board geometry if rebuilt
    while (this.boardPivot.children.length > 0) {
      this.boardPivot.remove(this.boardPivot.children[0]);
    }
    this.skateWheels = [];
    this.skateTrucks = [];

    if (!this._deckTexCanvas) {
      this._deckTexCanvas = document.createElement('canvas');
      this._deckTexCanvas.width = 512;
      this._deckTexCanvas.height = 1024;
      this._deckTex = new THREE.CanvasTexture(this._deckTexCanvas);
      this._deckTex.colorSpace = THREE.SRGBColorSpace;
    }
    if (!this._gripTexCanvas) {
      this._gripTexCanvas = document.createElement('canvas');
      this._gripTexCanvas.width = 256;
      this._gripTexCanvas.height = 512;
      this._gripTex = new THREE.CanvasTexture(this._gripTexCanvas);
      this._gripTex.colorSpace = THREE.SRGBColorSpace;
    }

    this.skateDeckMat = new THREE.MeshStandardMaterial({
      map: this._deckTex,
      roughness: 0.42,
      metalness: 0.05,
    });
    this.skateGripMat = new THREE.MeshStandardMaterial({
      map: this._gripTex,
      roughness: 0.96,
      metalness: 0.02,
      transparent: true,
      opacity: 1.0,
    });
    this.skatePlyMat = new THREE.MeshStandardMaterial({
      color: 0xd9b37c,
      roughness: 0.72,
      metalness: 0.02,
    });
    this.skateTruckMat = new THREE.MeshStandardMaterial({
      color: 0xcfd6de,
      metalness: 0.86,
      roughness: 0.22,
      envMapIntensity: 1.35,
    });
    this.skateWheelMat = new THREE.MeshStandardMaterial({
      color: 0xf0ead8,
      roughness: 0.44,
      metalness: 0.02,
    });
    const bushingMat = new THREE.MeshStandardMaterial({ color: 0x22262f, roughness: 0.75 });
    const bearingMat = new THREE.MeshStandardMaterial({ color: 0xc82820, metalness: 0.65, roughness: 0.28 });

    const boardGroup = new THREE.Group();
    this.boardPivot.add(boardGroup);
    this.boardMesh = boardGroup;

    // Build contoured deck geometry (top griptape mesh, bottom graphic mesh, 7-ply rail edge mesh)
    const deckGroup = new THREE.Group();
    boardGroup.add(deckGroup);

    const buildDeckGeos = (halfW, length, isCruiser) => {
      const thick = 0.011;
      const z0 = -length * 0.5;
      const lenSteps = 32;
      const widthSteps = 10;

      const deckHalfW = (s) => {
        if (isCruiser) {
          if (s < 0.14) return halfW * 0.84 * Math.sqrt(Math.max(0.02, 1 - Math.pow(1 - s / 0.14, 2)));
          if (s > 0.74) {
            const t = (1 - s) / 0.26;
            return halfW * (0.28 + 0.72 * Math.pow(Math.max(0, t), 0.55));
          }
          return halfW * (0.86 + 0.14 * Math.sin(s * Math.PI));
        }
        if (s < 0.14) return halfW * Math.sqrt(Math.max(0.01, 1 - Math.pow(1 - s / 0.14, 2)));
        if (s > 0.86) return halfW * Math.sqrt(Math.max(0.01, 1 - Math.pow(1 - (1 - s) / 0.14, 2)));
        return halfW;
      };
      const deckKickY = (s) => {
        if (s < 0.21) return 0.046 * Math.pow((0.21 - s) / 0.21, 1.65);
        if (s > 0.79) return (isCruiser ? 0.032 : 0.049) * Math.pow((s - 0.79) / 0.21, 1.65);
        return 0;
      };

      const topPos = [], topUv = [], topIdx = [];
      const botPos = [], botUv = [], botIdx = [];
      const sidePos = [], sideIdx = [];

      for (let i = 0; i <= lenSteps; i++) {
        const s = 0.002 + 0.996 * (i / lenSteps);
        const z = z0 + s * length;
        const hw = Math.max(0.003, deckHalfW(s));
        const kick = deckKickY(s);
        const concEnv = Math.sin(s * Math.PI);
        for (let j = 0; j <= widthSteps; j++) {
          const xn = -1 + 2 * (j / widthSteps);
          const x = xn * hw;
          const concave = 0.010 * xn * xn * concEnv;
          const yt = kick + concave + thick * 0.5;
          const yb = kick + concave - thick * 0.5;
          const u = 0.5 + (x / (halfW * 2.05));
          topPos.push(x, yt, z);
          topUv.push(u, s);
          botPos.push(x, yb, z);
          botUv.push(u, s);
        }
      }
      const stride = widthSteps + 1;
      for (let i = 0; i < lenSteps; i++) {
        for (let j = 0; j < widthSteps; j++) {
          const a = i * stride + j;
          const b = a + 1;
          const c = (i + 1) * stride + j + 1;
          const d = (i + 1) * stride + j;
          // Top face (+Y)
          topIdx.push(a, d, c, a, c, b);
          // Bottom face (-Y)
          botIdx.push(a, b, c, a, c, d);
        }
      }
      // Side ply edges (left & right rails)
      const addSideStrip = (jCol, flip) => {
        const base = sidePos.length / 3;
        for (let i = 0; i <= lenSteps; i++) {
          const k = (i * stride + jCol) * 3;
          sidePos.push(topPos[k], topPos[k + 1], topPos[k + 2]);
          sidePos.push(botPos[k], botPos[k + 1], botPos[k + 2]);
        }
        for (let i = 0; i < lenSteps; i++) {
          const t0 = base + i * 2;
          const b0 = t0 + 1;
          const t1 = t0 + 2;
          const b1 = t0 + 3;
          if (flip) sideIdx.push(t0, b0, b1, t0, b1, t1);
          else sideIdx.push(t0, t1, b1, t0, b1, b0);
        }
      };
      addSideStrip(0, true);
      addSideStrip(widthSteps, false);

      const mkGeo = (pos, uv, idx) => {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        if (uv) g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
        g.setIndex(idx);
        g.computeVertexNormals();
        return g;
      };
      return {
        topGeo: mkGeo(topPos, topUv, topIdx),
        botGeo: mkGeo(botPos, botUv, botIdx),
        sideGeo: mkGeo(sidePos, null, sideIdx),
      };
    };

    const shapeSpecs = {
      '825':     { halfW: 0.1048, length: 0.808, cruiser: false },
      '800':     { halfW: 0.1005, length: 0.798, cruiser: false },
      '850':     { halfW: 0.1105, length: 0.822, cruiser: false },
      'cruiser': { halfW: 0.1160, length: 0.785, cruiser: true },
    };
    const deckShapes = {};
    for (const [key, sp] of Object.entries(shapeSpecs)) {
      const g = new THREE.Group();
      const geos = buildDeckGeos(sp.halfW, sp.length, sp.cruiser);
      const topMesh = new THREE.Mesh(geos.topGeo, this.skateGripMat);
      const botMesh = new THREE.Mesh(geos.botGeo, this.skateDeckMat);
      const sideMesh = new THREE.Mesh(geos.sideGeo, this.skatePlyMat);
      topMesh.castShadow = true; topMesh.receiveShadow = true;
      botMesh.castShadow = true; botMesh.receiveShadow = true;
      sideMesh.castShadow = true;
      g.add(topMesh, botMesh, sideMesh);
      g.visible = key === '825';
      deckGroup.add(g);
      deckShapes[key] = g;
    }

    // Articulated Trucks + Spinning Urethane Wheels (scaled cleanly per truck style & wheel size!)
    const truckAssemblies = [];
    const wheelMeshes = [];
    const wGeo = new THREE.CylinderGeometry(0.027, 0.027, 0.032, 20);
    wGeo.rotateZ(Math.PI * 0.5);
    const bGeo = new THREE.CylinderGeometry(0.011, 0.011, 0.0335, 12);
    bGeo.rotateZ(Math.PI * 0.5);

    for (const tz of [0.181, -0.181]) {
      const baseplate = new THREE.Mesh(new THREE.BoxGeometry(0.052, 0.010, 0.068), this.skateTruckMat);
      baseplate.position.set(0, -0.010, tz);
      baseplate.castShadow = true;
      deckGroup.add(baseplate);

      const kingpin = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.013, 0.036, 12), bushingMat);
      kingpin.position.set(0, -0.030, tz);
      deckGroup.add(kingpin);

      const truckPivot = new THREE.Group();
      truckPivot.position.set(0, -0.048, tz);
      deckGroup.add(truckPivot);

      const hanger = new THREE.Mesh(new THREE.CylinderGeometry(0.0105, 0.0105, 0.144, 14), this.skateTruckMat);
      hanger.rotation.z = Math.PI * 0.5;
      hanger.castShadow = true;
      truckPivot.add(hanger);

      const axle = new THREE.Mesh(new THREE.CylinderGeometry(0.0045, 0.0045, 0.212, 10), this.skateTruckMat);
      axle.rotation.z = Math.PI * 0.5;
      truckPivot.add(axle);

      const wheelHolders = [];
      for (const sx of [-0.084, 0.084]) {
        const wGrp = new THREE.Group();
        wGrp.position.set(sx, 0, 0);
        const wMesh = new THREE.Mesh(wGeo, this.skateWheelMat);
        wMesh.castShadow = true;
        const bMesh = new THREE.Mesh(bGeo, bearingMat);
        wGrp.add(wMesh, bMesh);
        truckPivot.add(wGrp);
        wheelHolders.push({ grp: wGrp, sign: Math.sign(sx) });
        wheelMeshes.push(wGrp);
        this.skateWheels.push({ mesh: wGrp, baseQuat: wGrp.quaternion.clone(), axis: new THREE.Vector3(1, 0, 0) });
      }
      this.skateTrucks.push({ mesh: truckPivot, baseQuat: truckPivot.quaternion.clone(), axis: new THREE.Vector3(0, 0, 1) });
      truckAssemblies.push({ baseplate, kingpin, truckPivot, hanger, axle, wheelHolders });
    }

    this._skateBoardParts = { boardGroup, deckGroup, deckShapes, truckAssemblies, wheelMeshes };
    this._paintSkateDeckTexture('#1f232c', 'stripes');
    this._paintSkateGripTexture('#18191c', 'classic');
    // Default ground lock: deckGroup y = 0.048 + 0.027 = 0.075m (wheel bottom touches y = 0.000 m!)
    deckGroup.position.y = 0.075;
  }

  _paintSkateDeckTexture(hexColor, graphicStyle) {
    if (!this._deckTexCanvas || !this._deckTex) return;
    const c = this._deckTexCanvas;
    const ctx = c.getContext('2d');
    const w = c.width;
    const h = c.height;

    // Base fill
    ctx.fillStyle = hexColor || '#1f232c';
    ctx.fillRect(0, 0, w, h);

    // Subtle maple grain overlay
    ctx.save();
    ctx.globalAlpha = graphicStyle === 'wood' ? 0.36 : 0.10;
    for (let x = 0; x < w; x += 6) {
      ctx.fillStyle = (x % 12 === 0) ? '#2b1b0e' : '#f3dcb8';
      ctx.fillRect(x, 0, 2, h);
    }
    ctx.restore();

    if (graphicStyle === 'stripes') {
      // Iconic Luuke42 diagonal racing stripes over chosen deck color
      ctx.fillStyle = 'rgba(245, 196, 0, 0.92)';
      ctx.beginPath();
      ctx.moveTo(w * 0.08, h * 0.34);
      ctx.lineTo(w * 0.92, h * 0.24);
      ctx.lineTo(w * 0.92, h * 0.38);
      ctx.lineTo(w * 0.08, h * 0.48);
      ctx.closePath();
      ctx.fill();

      ctx.fillStyle = 'rgba(224, 40, 25, 0.90)';
      ctx.beginPath();
      ctx.moveTo(w * 0.08, h * 0.52);
      ctx.lineTo(w * 0.92, h * 0.42);
      ctx.lineTo(w * 0.92, h * 0.54);
      ctx.lineTo(w * 0.08, h * 0.64);
      ctx.closePath();
      ctx.fill();

      ctx.fillStyle = 'rgba(255, 255, 255, 0.85)';
      ctx.font = 'bold 46px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('LUUKE42', w * 0.5, h * 0.75);
    } else if (graphicStyle === 'checkered') {
      const sq = 48;
      ctx.fillStyle = 'rgba(255, 255, 255, 0.28)';
      for (let y = 0; y < h; y += sq) {
        for (let x = 0; x < w; x += sq) {
          if (((x / sq) + (y / sq)) % 2 === 0) ctx.fillRect(x, y, sq, sq);
        }
      }
    } else if (graphicStyle === 'wood') {
      // Natural stained maple ply + subtle center rail pin-stripe
      ctx.fillStyle = 'rgba(255, 255, 255, 0.14)';
      ctx.fillRect(w * 0.48, h * 0.14, w * 0.04, h * 0.72);
    }
    this._deckTex.needsUpdate = true;
  }

  _paintSkateGripTexture(hexColor, gripStyle) {
    if (!this._gripTexCanvas || !this._gripTex || !this.skateGripMat) return;
    const c = this._gripTexCanvas;
    const ctx = c.getContext('2d');
    const w = c.width;
    const h = c.height;

    if (gripStyle === 'clear') {
      ctx.fillStyle = '#c9a36f';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = hexColor || '#18191c';
      ctx.globalAlpha = 0.25;
      ctx.fillRect(0, 0, w, h);
      ctx.globalAlpha = 1.0;
    } else {
      ctx.fillStyle = hexColor || '#18191c';
      ctx.fillRect(0, 0, w, h);
    }

    // Crisp sandpaper grit speckles
    for (let i = 0; i < 1800; i++) {
      const gx = (i * 73) % w;
      const gy = (i * 137) % h;
      ctx.fillStyle = (i % 3 === 0) ? 'rgba(255,255,255,0.09)' : 'rgba(0,0,0,0.16)';
      ctx.fillRect(gx, gy, 2, 2);
    }

    if (gripStyle === 'stripe') {
      ctx.fillStyle = '#d4a872';
      ctx.fillRect(0, h * 0.24, w, h * 0.032);
    }
    this._gripTex.needsUpdate = true;
  }

  _applySkateCustomization(settings) {
    if (!this._skateBoardParts || !settings) return;
    const parts = this._skateBoardParts;

    // 1. Deck shape
    const shape = settings.skateDeckShape || '825';
    for (const [k, grp] of Object.entries(parts.deckShapes)) {
      grp.visible = k === shape;
    }

    // 2. Deck graphic & color (redraw canvas only when changed!)
    const deckColor = settings.skateDeckColor || '#1f232c';
    const deckGraphic = settings.skateDeckGraphic || 'stripes';
    const gripColor = settings.skateGripColor || '#18191c';
    const gripStyle = settings.skateGripStyle || 'classic';
    const texSig = `${deckColor}|${deckGraphic}|${gripColor}|${gripStyle}`;
    if (this._lastSkateCfg !== texSig) {
      this._lastSkateCfg = texSig;
      this._paintSkateDeckTexture(deckColor, deckGraphic);
      this._paintSkateGripTexture(gripColor, gripStyle);
    }

    // 3. Truck style & color
    const truckStyle = settings.skateTruckStyle || 'standard';
    if (this.skateTruckMat && settings.skateTruckColor) {
      this.skateTruckMat.color.set(settings.skateTruckColor);
    }
    const truckWidthScale = truckStyle === 'wide' ? 1.12 : (truckStyle === 'low' ? 0.96 : 1.0);
    const truckDropY = truckStyle === 'low' ? -0.042 : -0.048;

    // 4. Wheel size & color (exact ground lock y = 0.000 m!)
    const wSize = settings.skateWheelSize || '54';
    const wScale = wSize === '52' ? (52 / 54) : (wSize === '56' ? (56 / 54) : 1.0);
    const wheelR = 0.027 * wScale;
    if (this.skateWheelMat && settings.skateWheelColor) {
      this.skateWheelMat.color.set(settings.skateWheelColor);
    }
    for (let i = 0; i < parts.truckAssemblies.length; i++) {
      const ta = parts.truckAssemblies[i];
      ta.truckPivot.position.y = truckDropY;
      ta.hanger.scale.set(1, truckWidthScale, 1); // rotated Z 90deg -> local Y is world X width!
      ta.axle.scale.set(1, truckWidthScale, 1);
      for (let j = 0; j < ta.wheelHolders.length; j++) {
        const wh = ta.wheelHolders[j];
        wh.grp.position.x = wh.sign * 0.084 * truckWidthScale;
        wh.grp.scale.set(wScale, wScale, wScale);
      }
    }
    parts.deckGroup.position.y = Math.abs(truckDropY) + wheelR;
  }

  _initShirtCloth(mesh, preserveUv = false) {
    if (!mesh || !mesh.geometry) return null;
    const geom = mesh.geometry;
    const posAttr = geom.attributes.position;
    if (!posAttr) return null;
    const count = posAttr.count;
    const basePos = new Float32Array(posAttr.array);

    // Measure shirt torso bounds dynamically (works seamlessly for 1.70 m male & 1.60 m female!)
    let yMin = Infinity, yMax = -Infinity;
    for (let i = 0; i < count; i++) {
      const y = basePos[i * 3 + 1];
      if (y < yMin) yMin = y;
      if (y > yMax) yMax = y;
    }
    const spanY = Math.max(0.25, yMax - yMin);
    const chestY = yMin + spanY * 0.64;

    // Estimate waist/hip torso half-extents near lower third of shirt
    let maxTorsoX = 0.14, maxTorsoZ = 0.10;
    let sumZ = 0, cntZ = 0;
    for (let i = 0; i < count; i++) {
      const x = basePos[i * 3];
      const y = basePos[i * 3 + 1];
      const z = basePos[i * 3 + 2];
      if (y < yMin + spanY * 0.35 && Math.abs(x) < 0.24) {
        if (Math.abs(x) > maxTorsoX) maxTorsoX = Math.abs(x);
        sumZ += z;
        cntZ++;
      }
    }
    const centerZ = cntZ > 0 ? sumZ / cntZ : 0;
    for (let i = 0; i < count; i++) {
      const x = basePos[i * 3];
      const y = basePos[i * 3 + 1];
      const z = basePos[i * 3 + 2];
      if (y < yMin + spanY * 0.35 && Math.abs(x) < 0.24) {
        const dz = Math.abs(z - centerZ);
        if (dz > maxTorsoZ) maxTorsoZ = dz;
      }
    }
    const sleeveCutX = Math.max(0.185, maxTorsoX * 1.12);
    const minRx = Math.max(0.118, maxTorsoX * 0.84);
    const minRz = Math.max(0.088, maxTorsoZ * 0.84);

    // Lean straight streetwear drape on lower shirt hem (zero hip ballooning — matches BMX Streets sheet 12!)
    const idxList = [];
    const wList = [];
    const angList = [];
    const hList = [];
    const sleeveList = [];
    for (let i = 0; i < count; i++) {
      let x = basePos[i * 3];
      let y = basePos[i * 3 + 1];
      let z = basePos[i * 3 + 2];
      if (y < chestY && Math.abs(x) < sleeveCutX) {
        const hNorm = THREE.MathUtils.clamp((chestY - y) / Math.max(0.12, chestY - yMin), 0, 1);
        const w = Math.pow(hNorm, 1.38);
        const ang = Math.atan2(z - centerZ, x);
        // Lean straight hem hang + subtle downward tail drape (no outward radial puff over glutes!)
        const ease = 1.0 + 0.022 * hNorm;
        const fold = Math.cos(ang * 4.0 + hNorm * 1.6) * 0.0014 * w;
        const backDrop = (z - centerZ < 0 ? 0.65 : 0.45) * Math.pow(hNorm, 1.6) * 0.008;
        x = x * ease + Math.cos(ang) * fold;
        y = y - backDrop;
        z = centerZ + (z - centerZ) * ease + Math.sin(ang) * fold;
        basePos[i * 3] = x;
        basePos[i * 3 + 1] = y;
        basePos[i * 3 + 2] = z;
        posAttr.array[i * 3] = x;
        posAttr.array[i * 3 + 1] = y;
        posAttr.array[i * 3 + 2] = z;
        if (w > 0.005) {
          idxList.push(i);
          wList.push(w);
          angList.push(ang);
          hList.push(hNorm);
          sleeveList.push(0);
        }
      } else if (Math.abs(x) >= sleeveCutX && y < yMax - spanY * 0.14) {
        // Short-sleeve cuff vertices: light aerodynamic flutter & inertia ripple!
        const sNorm = THREE.MathUtils.clamp((Math.abs(x) - sleeveCutX) / 0.11, 0, 1);
        const w = Math.pow(sNorm, 1.25) * 0.42;
        if (w > 0.01) {
          idxList.push(i);
          wList.push(w);
          angList.push(Math.atan2(z - centerZ, y - (yMax - spanY * 0.28)));
          hList.push(sNorm);
          sleeveList.push(x >= 0 ? 1 : -1);
        }
      }
    }
    // Preserve custom Blender UVs (e.g. Chad's un-mirrored NIKE SB chest print & Luuke's V-neck);
    // only bake symmetric procedural UVs for default Street/Female riders!
    if (!preserveUv) {
      const uvArr = new Float32Array(count * 2);
      for (let i = 0; i < count; i++) {
        const gx = basePos[i * 3];
        const gy = basePos[i * 3 + 1];
        const gz = basePos[i * 3 + 2] - centerZ;
        const vCoord = THREE.MathUtils.clamp((gy - yMin) / spanY, 0, 1);
        let uCoord;
        if (Math.abs(gx) >= sleeveCutX) {
          const slv = THREE.MathUtils.clamp((Math.abs(gx) - sleeveCutX) / 0.14, 0, 1);
          uCoord = 0.56 + slv * 0.24;
        } else {
          uCoord = Math.abs(Math.atan2(gx, gz)) / Math.PI;
        }
        uvArr[i * 2] = uCoord;
        uvArr[i * 2 + 1] = vCoord;
      }
      geom.setAttribute('uv', new THREE.BufferAttribute(uvArr, 2));
    }
    posAttr.needsUpdate = true;
    geom.computeVertexNormals();
    if (idxList.length === 0) return null;
    return {
      mesh,
      geom,
      posAttr,
      basePos,
      indices: new Int32Array(idxList),
      weights: new Float32Array(wList),
      angles: new Float32Array(angList),
      heights: new Float32Array(hList),
      sleeveSide: new Int8Array(sleeveList),
      centerZ,
      minRx,
      minRz,
    };
  }

  _stepShirtCloth(dt, phys) {
    const cloth = this.activeCloth;
    if (!cloth || !this.charPivot.visible) return;
    const hdt = Math.min(dt, 0.04);
    const cs = this._clothState;

    // 1. Live apparent wind vector in rider-local space (x=+left, y=+up, z=+fwd)
    const aw = phys.aeroWindLocal;
    const fwdX = Math.sin(phys.yaw || 0);
    const fwdZ = Math.cos(phys.yaw || 0);
    const vx = phys.vel ? phys.vel.x : 0;
    const vy = phys.vel ? phys.vel.y : 0;
    const vz = phys.vel ? phys.vel.z : 0;
    const windFwd = (aw && Number.isFinite(aw.z)) ? aw.z : -(vx * fwdX + vz * fwdZ);
    const windSide = (aw && Number.isFinite(aw.x)) ? aw.x : -(vx * fwdZ - vz * fwdX);
    const windUp = (aw && Number.isFinite(aw.y)) ? aw.y : -vy;
    const windSpd = Math.hypot(windFwd, windSide, windUp * 0.65);
    const isAir = phys.state === 'AIR';
    const yawRate = isAir ? (phys.airYawVel || 0) : (phys.yawRate || 0);
    const latG = phys.centrifugalG || 0;
    const longG = phys.longG || 0;

    // 2. Project true world gravity (0, -1, 0) into torso-local space so loose tee drapes DOWN when leaning forward!
    let torsoGravZ = 0;
    let torsoGravX = 0;
    const spineBone = this.bones && (this.bones.Spine1 || this.bones.Spine);
    if (spineBone) {
      spineBone.getWorldQuaternion(this._clothGravQ).invert();
      this._clothGravV.set(0, -1, 0).applyQuaternion(this._clothGravQ);
      torsoGravZ = THREE.MathUtils.clamp(this._clothGravV.z, -0.85, 0.85);
      torsoGravX = THREE.MathUtils.clamp(this._clothGravV.x, -0.75, 0.75);
    }

    // Quadratic aerodynamic pressure (v * |v|) + longitudinal inertia + forward-lean gravity drape!
    const aeroFwd = Math.sign(windFwd) * Math.min(1.0, (windFwd * windFwd) / 170.0);
    const aeroSide = Math.sign(windSide) * Math.min(1.0, (windSide * windSide) / 135.0);
    const windTarget = THREE.MathUtils.clamp(
      aeroFwd * 0.022 - longG * 0.010 + torsoGravZ * 0.010,
      -0.028,
      0.020
    );
    const airLiftTarget = isAir
      ? THREE.MathUtils.clamp(windUp * 0.0042 + 0.006 + (phys.tuckAmt || 0) * 0.008, -0.012, 0.026)
      : THREE.MathUtils.clamp(-this.sprHipVy * 0.012 - Math.max(0, (phys.normalG || 1) - 1.0) * 0.006, -0.016, 0.016);

    if (phys.landImpulse > 0.20) {
      const imp = Math.min(9.5, phys.landImpulse);
      cs.liftV -= imp * 0.105;
      cs.hemLiftV -= imp * 0.135;
      cs.backV += imp * 0.024;
    }
    if (Math.abs(phys.landSpinImpulse || 0) > 0.5) {
      cs.twistV += THREE.MathUtils.clamp(phys.landSpinImpulse * 0.14, -1.1, 1.1);
    }
    if (Math.abs(phys.landLatImpulse || 0) > 0.4) {
      cs.sideV += THREE.MathUtils.clamp(phys.landLatImpulse * 0.065, -0.52, 0.52);
    }
    const sideTarget = THREE.MathUtils.clamp(
      aeroSide * 0.026 - latG * 0.018 - (phys.carveLean || 0) * 0.010 + torsoGravX * 0.014 + yawRate * 0.005,
      -0.038,
      0.038
    );
    const twistTarget = THREE.MathUtils.clamp(-yawRate * 0.028, -0.18, 0.18);
    const sleeveTarget = THREE.MathUtils.clamp(Math.min(1, windSpd / 12.0) * 0.012 + (isAir ? 0.006 : 0), 0, 0.020);

    // Band 1: Mid-torso spring-damper (crisp flat cotton drape — zero hip ballooning!)
    cs.backV += ((windTarget - cs.back) * 52.0 - cs.backV * 8.0) * hdt;
    cs.back = THREE.MathUtils.clamp(cs.back + cs.backV * hdt, -0.030, 0.024);

    cs.sideV += ((sideTarget - cs.side) * 44.0 - cs.sideV * 7.2) * hdt;
    cs.side = THREE.MathUtils.clamp(cs.side + cs.sideV * hdt, -0.028, 0.028);

    cs.liftV += ((airLiftTarget - cs.lift) * 56.0 - cs.liftV * 7.0) * hdt;
    cs.lift = THREE.MathUtils.clamp(cs.lift + cs.liftV * hdt, -0.020, 0.026);

    cs.twistV += ((twistTarget - cs.twist) * 36.0 - cs.twistV * 5.8) * hdt;
    cs.twist = THREE.MathUtils.clamp(cs.twist + cs.twistV * hdt, -0.18, 0.18);

    // Band 2: Lower hem secondary trailing spring (gentle organic cotton lag without outward puff!)
    cs.hemBackV += ((cs.back * 1.08 - cs.hemBack) * 38.0 - cs.hemBackV * 6.4) * hdt;
    cs.hemBack = THREE.MathUtils.clamp(cs.hemBack + cs.hemBackV * hdt, -0.036, 0.028);

    cs.hemLiftV += ((cs.lift * 1.05 - cs.hemLift) * 42.0 - cs.hemLiftV * 6.2) * hdt;
    cs.hemLift = THREE.MathUtils.clamp(cs.hemLift + cs.hemLiftV * hdt, -0.022, 0.030);

    cs.sleeveFlareV += ((sleeveTarget - cs.sleeveFlare) * 48.0 - cs.sleeveFlareV * 7.2) * hdt;
    cs.sleeveFlare = THREE.MathUtils.clamp(cs.sleeveFlare + cs.sleeveFlareV * hdt, 0, 0.022);

    // Centrifugal spin hem flare (omega^2 * r)
    const centSpinFlare = Math.min(0.018, (yawRate * yawRate) * 0.00032);
    const flutterFreq = 4.8 + windSpd * 1.85 + (isAir ? 4.2 : 0);
    cs.phase += flutterFreq * hdt;
    const flutterAmp = THREE.MathUtils.clamp(0.0018 + windSpd * 0.0012 + (isAir ? 0.0055 : 0), 0.0018, 0.017);

    const arr = cloth.posAttr.array;
    const base = cloth.basePos;
    const indices = cloth.indices;
    const weights = cloth.weights;
    const angles = cloth.angles;
    const heights = cloth.heights;
    const sleeveSide = cloth.sleeveSide;
    const ph = cs.phase;
    const cz = cloth.centerZ;
    const minRx = cloth.minRx;
    const minRz = cloth.minRz;

    for (let k = 0; k < indices.length; k++) {
      const vi = indices[k];
      const o = vi * 3;
      const bx = base[o];
      const by = base[o + 1];
      const bz = base[o + 2] - cz;
      const w = weights[k];
      const ang = angles[k];
      const hn = heights[k];
      const slv = sleeveSide[k];

      if (slv !== 0) {
        const sRip = Math.sin(ph * 1.15 - hn * 5.2 + ang * 2.0) * flutterAmp * 0.72 * w;
        arr[o] = bx + slv * (cs.sleeveFlare * hn * 0.35);
        arr[o + 1] = by + (cs.lift * 0.32 + Math.abs(sRip) * 0.45) * w;
        arr[o + 2] = bz + cz + cs.back * 0.48 * w + sRip;
        continue;
      }

      const ripple = (
        Math.sin(ph - hn * 5.2 + ang * 2.0) * 0.65 +
        Math.cos(ph * 1.38 - hn * 7.4 - ang * 1.0) * 0.35
      ) * flutterAmp * w;

      const cA = Math.cos(ang);
      const sA = Math.sin(ang);
      const effBack = cs.back * (1 - hn) + cs.hemBack * hn;
      const effLift = cs.lift * (1 - hn) + cs.hemLift * hn;
      const rearBias = sA < 0 ? (1.0 + (-sA) * 0.28) : 0.78;
      const flare = (Math.max(0, effLift) * 0.20 * rearBias + Math.abs(effBack) * 0.14 + Math.abs(cs.twist) * 0.04 + centSpinFlare * 0.6) * w;

      const tw = cs.twist * w;
      const cosT = Math.cos(tw);
      const sinT = Math.sin(tw);
      const rx = bx * cosT - bz * sinT;
      const rz = bx * sinT + bz * cosT;

      let nx = rx + cs.side * w + cA * (flare + ripple);
      let ny = by + effLift * w * rearBias + Math.abs(ripple) * 0.40;
      let nz = rz + effBack * w * rearBias + sA * (flare + ripple);

      const normD = Math.hypot(nx / minRx, nz / minRz);
      if (normD > 1e-4 && normD < 1.0) {
        const push = 1.0 / normD;
        nx *= push;
        nz *= push;
      }

      arr[o] = nx;
      arr[o + 1] = ny;
      arr[o + 2] = nz + cz;
    }

    cloth.posAttr.needsUpdate = true;
    cloth.geom.computeVertexNormals();
  }

  _initPantsCloth(mesh, preserveUv = false) {
    // 1) Procedurally tailor slim GLB jeans into looser relaxed-baggy skater/BMX denim (snug waist,
    //    roomy thigh/knee/calf/cuff with natural vertical drape folds & stacked shoe-top hem!).
    // 2) Precompute per-leg cloth metadata for independent Left/Right leg wind, motion & gravity physics!
    if (!mesh || !mesh.geometry) return null;
    const geom = mesh.geometry;
    const posAttr = geom.attributes.position;
    if (!posAttr) return null;
    const count = posAttr.count;
    const origPos = new Float32Array(posAttr.array);

    let yMin = Infinity, yMax = -Infinity;
    for (let i = 0; i < count; i++) {
      const y = origPos[i * 3 + 1];
      if (y < yMin) yMin = y;
      if (y > yMax) yMax = y;
    }
    const spanY = Math.max(0.35, yMax - yMin);
    const crotchY = yMin + spanY * 0.56;
    const waistPinY = yMax - spanY * 0.095;

    const BINS = 14;
    const sumXL = new Float32Array(BINS), sumZL = new Float32Array(BINS), cntL = new Float32Array(BINS);
    const sumXR = new Float32Array(BINS), sumZR = new Float32Array(BINS), cntR = new Float32Array(BINS);
    let sumPelvZ = 0, cntPelv = 0;
    for (let i = 0; i < count; i++) {
      const x = origPos[i * 3];
      const y = origPos[i * 3 + 1];
      const z = origPos[i * 3 + 2];
      if (y >= crotchY) {
        sumPelvZ += z;
        cntPelv++;
      }
      const b = Math.min(BINS - 1, Math.max(0, Math.floor(((y - yMin) / spanY) * BINS)));
      if (x >= 0) { sumXL[b] += x; sumZL[b] += z; cntL[b]++; }
      else { sumXR[b] += x; sumZR[b] += z; cntR[b]++; }
    }
    const pelvCz = cntPelv > 0 ? sumPelvZ / cntPelv : 0.015;
    const cxL = new Float32Array(BINS), czL = new Float32Array(BINS);
    const cxR = new Float32Array(BINS), czR = new Float32Array(BINS);
    for (let b = 0; b < BINS; b++) {
      cxL[b] = cntL[b] > 0 ? sumXL[b] / cntL[b] : 0.10;
      czL[b] = cntL[b] > 0 ? sumZL[b] / cntL[b] : pelvCz;
      cxR[b] = cntR[b] > 0 ? sumXR[b] / cntR[b] : -0.10;
      czR[b] = cntR[b] > 0 ? sumZR[b] / cntR[b] : pelvCz;
    }

    const basePos = new Float32Array(origPos);
    const idxList = [];
    const wList = [];
    const sideList = [];
    const cxList = [];
    const czList = [];
    const minRadList = [];
    const angList = [];
    const hList = [];

    for (let i = 0; i < count; i++) {
      const ox = origPos[i * 3];
      const oy = origPos[i * 3 + 1];
      const oz = origPos[i * 3 + 2];
      if (oy >= waistPinY) continue;

      const hDown = THREE.MathUtils.clamp((waistPinY - oy) / Math.max(0.25, waistPinY - yMin), 0, 1);
      const b = Math.min(BINS - 1, Math.max(0, Math.floor(((oy - yMin) / spanY) * BINS)));
      const legSign = ox >= 0 ? 1 : -1;

      const legBlend = smoothStep(crotchY + spanY * 0.08, crotchY - spanY * 0.08, oy);
      const legCx = legSign > 0 ? cxL[b] : cxR[b];
      const legCz = legSign > 0 ? czL[b] : czR[b];
      const cx = legCx * legBlend;
      const cz = pelvCz * (1 - legBlend) + legCz * legBlend;

      const dx = ox - cx;
      const dz = oz - cz;
      const rOrig = Math.hypot(dx, dz);
      const ang = Math.atan2(dz, dx);

      // Authentic relaxed-baggy skater/BMX cut profile (roomy fore-aft & calf/cuff drape WITHOUT flaring knees wider than BMX pedals!)
      const thighEase = smoothStep(0.0, 0.30, hDown) * 0.13;
      const kneeCalfBag = smoothStep(0.22, 0.78, hDown) * 0.22;
      const cuffTaper = smoothStep(0.86, 1.0, hDown) * 0.04;
      let radialBoost = thighEase + kneeCalfBag - cuffTaper;

      // Prevent inner-seam clipping between left & right thighs near the crotch
      const isInnerSeam = (dx * legSign) < 0 && oy > (yMin + spanY * 0.34);
      if (isInnerSeam) {
        const innerFactor = THREE.MathUtils.clamp(Math.abs(dx) / Math.max(0.04, rOrig), 0, 1);
        radialBoost *= (1.0 - innerFactor * 0.62);
      }

      const drapeFold = (
        Math.cos(ang * 3.0 + hDown * 2.2 + legSign * 0.8) * 0.0034 +
        Math.sin(ang * 4.0 - hDown * 3.2) * 0.0014
      ) * smoothStep(0.14, 0.55, hDown);
      const cuffStack = Math.sin(hDown * 16.0 + ang * 2.0) * 0.0020 * smoothStep(0.76, 1.0, hDown);

      const extraR = rOrig * radialBoost + drapeFold + cuffStack;
      // Favor clean fore-aft baggy drape (1.10x) & moderate lateral X ease (0.72x) so legs stay neatly aligned over BMX pedals!
      const nx = cx + dx + (rOrig > 1e-4 ? (dx / rOrig) * extraR * 0.72 : 0);
      const nz = cz + dz + (rOrig > 1e-4 ? (dz / rOrig) * extraR * 1.10 : 0);
      const ny = oy - smoothStep(0.12, 0.85, hDown) * 0.009;

      basePos[i * 3] = nx;
      basePos[i * 3 + 1] = ny;
      basePos[i * 3 + 2] = nz;
      posAttr.array[i * 3] = nx;
      posAttr.array[i * 3 + 1] = ny;
      posAttr.array[i * 3 + 2] = nz;

      const clothW = Math.pow(smoothStep(0.16, 1.0, hDown), 1.35) * (0.28 + 0.72 * legBlend);
      if (clothW > 0.008) {
        idxList.push(i);
        wList.push(clothW);
        sideList.push(legSign);
        cxList.push(cx);
        czList.push(cz);
        minRadList.push(Math.max(0.032, rOrig * 1.03));
        angList.push(ang);
        hList.push(hDown);
      }
    }

    // Preserve custom Blender UVs (e.g. Chad's asymmetric woodland camo & Luuke's grey denim)!
    if (!preserveUv) {
      const jUvArr = new Float32Array(count * 2);
      for (let i = 0; i < count; i++) {
        const ox = origPos[i * 3];
        const oy = origPos[i * 3 + 1];
        const oz = origPos[i * 3 + 2];
        const b = Math.min(BINS - 1, Math.max(0, Math.floor(((oy - yMin) / spanY) * BINS)));
        const legSign = ox >= 0 ? 1 : -1;
        const legBlend = smoothStep(crotchY + spanY * 0.08, crotchY - spanY * 0.08, oy);
        const legCx = legSign > 0 ? cxL[b] : cxR[b];
        const legCz = legSign > 0 ? czL[b] : czR[b];
        const cx = legCx * legBlend;
        const cz = pelvCz * (1 - legBlend) + legCz * legBlend;
        const dx = ox - cx;
        const dz = oz - cz;
        jUvArr[i * 2] = Math.abs(Math.atan2(dx, dz)) / Math.PI;
        jUvArr[i * 2 + 1] = THREE.MathUtils.clamp((oy - yMin) / spanY, 0, 1);
      }
      geom.setAttribute('uv', new THREE.BufferAttribute(jUvArr, 2));
    }
    posAttr.needsUpdate = true;
    geom.computeVertexNormals();

    if (idxList.length === 0) return null;
    return {
      mesh,
      geom,
      posAttr,
      basePos,
      indices: new Int32Array(idxList),
      weights: new Float32Array(wList),
      legSides: new Int8Array(sideList),
      centersX: new Float32Array(cxList),
      centersZ: new Float32Array(czList),
      minRads: new Float32Array(minRadList),
      angles: new Float32Array(angList),
      heights: new Float32Array(hList),
    };
  }

  _stepPantsCloth(dt, phys) {
    const pants = this.activePants;
    if (!pants || !this.charPivot.visible) return;
    const hdt = Math.min(dt, 0.04);
    const ps = this._pantsState;
    const B = this.bones;

    const aw = phys.aeroWindLocal;
    const fwdX = Math.sin(phys.yaw || 0);
    const fwdZ = Math.cos(phys.yaw || 0);
    const vx = phys.vel ? phys.vel.x : 0;
    const vy = phys.vel ? phys.vel.y : 0;
    const vz = phys.vel ? phys.vel.z : 0;
    const windFwd = (aw && Number.isFinite(aw.z)) ? aw.z : -(vx * fwdX + vz * fwdZ);
    const windSide = (aw && Number.isFinite(aw.x)) ? aw.x : -(vx * fwdZ - vz * fwdX);
    const windUp = (aw && Number.isFinite(aw.y)) ? aw.y : -vy;
    const windSpd = Math.hypot(windFwd, windSide, windUp * 0.5);
    const isAir = phys.state === 'AIR';
    const yawRate = isAir ? (phys.airYawVel || 0) : (phys.yawRate || 0);
    const latG = phys.centrifugalG || 0;

    // Independent Left & Right foot velocities in rider-local space so pushes, whips & flicks whip each pant leg!
    let footVelLX = 0, footVelLY = 0, footVelLZ = 0;
    let footVelRX = 0, footVelRY = 0, footVelRZ = 0;
    if (B && B.LeftFoot && B.RightFoot && this.charPivot) {
      const invQ = this._clothGravQ;
      this.charPivot.getWorldQuaternion(invQ).invert();
      B.LeftFoot.getWorldPosition(this._clothFootV);
      if (ps.hasPrevFeet && hdt > 1e-4) {
        const dlx = (this._clothFootV.x - ps.prevFootL.x) / hdt;
        const dly = (this._clothFootV.y - ps.prevFootL.y) / hdt;
        const dlz = (this._clothFootV.z - ps.prevFootL.z) / hdt;
        this._clothGravV.set(dlx - vx, dly - vy, dlz - vz).applyQuaternion(invQ);
        footVelLX = THREE.MathUtils.clamp(this._clothGravV.x, -6, 6);
        footVelLY = THREE.MathUtils.clamp(this._clothGravV.y, -6, 6);
        footVelLZ = THREE.MathUtils.clamp(this._clothGravV.z, -6, 6);
      }
      ps.prevFootL.copy(this._clothFootV);

      B.RightFoot.getWorldPosition(this._clothFootV);
      if (ps.hasPrevFeet && hdt > 1e-4) {
        const drx = (this._clothFootV.x - ps.prevFootR.x) / hdt;
        const dry = (this._clothFootV.y - ps.prevFootR.y) / hdt;
        const drz = (this._clothFootV.z - ps.prevFootR.z) / hdt;
        this._clothGravV.set(drx - vx, dry - vy, drz - vz).applyQuaternion(invQ);
        footVelRX = THREE.MathUtils.clamp(this._clothGravV.x, -6, 6);
        footVelRY = THREE.MathUtils.clamp(this._clothGravV.y, -6, 6);
        footVelRZ = THREE.MathUtils.clamp(this._clothGravV.z, -6, 6);
      }
      ps.prevFootR.copy(this._clothFootV);
      ps.hasPrevFeet = true;
    }

    const aeroBack = Math.sign(windFwd) * Math.min(1.0, (windFwd * windFwd) / 145.0) * 0.038;
    const aeroSide = Math.sign(windSide) * Math.min(1.0, (windSide * windSide) / 120.0) * 0.026;
    const baseLift = isAir
      ? THREE.MathUtils.clamp(windUp * 0.0075 + 0.014, -0.016, 0.048)
      : THREE.MathUtils.clamp(-this.sprHipVy * 0.012 - Math.max(0, (phys.normalG || 1) - 1.0) * 0.008, -0.022, 0.020);

    if (phys.landImpulse > 0.20) {
      const imp = Math.min(9.0, phys.landImpulse);
      ps.liftLV -= imp * 0.095;
      ps.liftRV -= imp * 0.095;
      ps.backLV += imp * 0.018;
      ps.backRV += imp * 0.018;
    }

    const tgtBackL = THREE.MathUtils.clamp(aeroBack - footVelLZ * 0.0075, -0.052, 0.042);
    const tgtSideL = THREE.MathUtils.clamp(aeroSide - latG * 0.014 - footVelLX * 0.0068, -0.042, 0.042);
    const tgtLiftL = THREE.MathUtils.clamp(baseLift - footVelLY * 0.0065, -0.028, 0.056);

    const tgtBackR = THREE.MathUtils.clamp(aeroBack - footVelRZ * 0.0075, -0.052, 0.042);
    const tgtSideR = THREE.MathUtils.clamp(aeroSide - latG * 0.014 - footVelRX * 0.0068, -0.042, 0.042);
    const tgtLiftR = THREE.MathUtils.clamp(baseLift - footVelRY * 0.0065, -0.028, 0.056);

    const kP = 48.0, dP = 7.4;
    ps.backLV += ((tgtBackL - ps.backL) * kP - ps.backLV * dP) * hdt;
    ps.backL = THREE.MathUtils.clamp(ps.backL + ps.backLV * hdt, -0.058, 0.048);
    ps.sideLV += ((tgtSideL - ps.sideL) * kP - ps.sideLV * dP) * hdt;
    ps.sideL = THREE.MathUtils.clamp(ps.sideL + ps.sideLV * hdt, -0.046, 0.046);
    ps.liftLV += ((tgtLiftL - ps.liftL) * 52.0 - ps.liftLV * 6.8) * hdt;
    ps.liftL = THREE.MathUtils.clamp(ps.liftL + ps.liftLV * hdt, -0.032, 0.062);

    ps.backRV += ((tgtBackR - ps.backR) * kP - ps.backRV * dP) * hdt;
    ps.backR = THREE.MathUtils.clamp(ps.backR + ps.backRV * hdt, -0.058, 0.048);
    ps.sideRV += ((tgtSideR - ps.sideR) * kP - ps.sideRV * dP) * hdt;
    ps.sideR = THREE.MathUtils.clamp(ps.sideR + ps.sideRV * hdt, -0.046, 0.046);
    ps.liftRV += ((tgtLiftR - ps.liftR) * 52.0 - ps.liftRV * 6.8) * hdt;
    ps.liftR = THREE.MathUtils.clamp(ps.liftR + ps.liftRV * hdt, -0.032, 0.062);

    const flutterFreq = 5.4 + windSpd * 2.15 + (isAir ? 4.5 : 0);
    ps.phase += flutterFreq * hdt;
    const flutterAmp = THREE.MathUtils.clamp(0.0014 + windSpd * 0.00145 + (isAir ? 0.0062 : 0), 0.0014, 0.022);
    const spinFlare = Math.min(0.018, (yawRate * yawRate) * 0.00032);

    const arr = pants.posAttr.array;
    const base = pants.basePos;
    const indices = pants.indices;
    const weights = pants.weights;
    const legSides = pants.legSides;
    const centersX = pants.centersX;
    const centersZ = pants.centersZ;
    const minRads = pants.minRads;
    const angles = pants.angles;
    const heights = pants.heights;
    const ph = ps.phase;

    for (let k = 0; k < indices.length; k++) {
      const vi = indices[k];
      const o = vi * 3;
      const bx = base[o];
      const by = base[o + 1];
      const bz = base[o + 2];
      const w = weights[k];
      const isL = legSides[k] > 0;
      const cx = centersX[k];
      const cz = centersZ[k];
      const ang = angles[k];
      const hn = heights[k];

      const back = isL ? ps.backL : ps.backR;
      const side = isL ? ps.sideL : ps.sideR;
      const lift = isL ? ps.liftL : ps.liftR;

      const phaseOff = isL ? 0.0 : 1.7;
      const ripple = (
        Math.sin(ph + phaseOff - hn * 9.5 + ang * 3.0) * 0.62 +
        Math.cos(ph * 1.52 - phaseOff - hn * 13.0 - ang * 2.0) * 0.38
      ) * flutterAmp * w;

      const cA = Math.cos(ang);
      const sA = Math.sin(ang);
      const rearBillow = sA < 0 ? (1.0 + (-sA) * 0.68) : 0.58;
      const radialFlare = (Math.max(0, lift) * 0.38 + Math.abs(back) * 0.22 + spinFlare) * w;

      let rx = (bx - cx) + side * w + cA * (radialFlare + ripple);
      let rz = (bz - cz) + back * w * rearBillow + sA * (radialFlare + ripple);
      const ny = by + lift * w + Math.abs(ripple) * 0.25;

      const rNow = Math.hypot(rx, rz);
      const minR = minRads[k];
      if (rNow > 1e-4 && rNow < minR) {
        const push = minR / rNow;
        rx *= push;
        rz *= push;
      }

      arr[o] = cx + rx;
      arr[o + 1] = ny;
      arr[o + 2] = cz + rz;
    }

    pants.posAttr.needsUpdate = true;
    pants.geom.computeVertexNormals();
  }

  _buildStreetThermalSleeves(bones) {
    // Iconic BMX Streets layered look: fitted matte off-white thermal long-sleeves extending seamlessly from inside dark short sleeves to wrists!
    if (!bones || !bones.LeftForeArm || !bones.RightForeArm || !bones.LeftHand || !bones.RightHand) return;
    const sleeveMat = THREE.MeshPhysicalMaterial
      ? new THREE.MeshPhysicalMaterial({
          name: 'StreetThermalLongSleeve',
          color: new THREE.Color('#d8d6d0'),
          roughness: 0.92,
          metalness: 0.0,
          sheen: 0.30,
          sheenRoughness: 0.88,
          sheenColor: new THREE.Color(0xf2f0ea),
          envMapIntensity: 0.58,
        })
      : new THREE.MeshStandardMaterial({ color: 0xd8d6d0, roughness: 0.92, metalness: 0.0 });
    const pElb = new THREE.Vector3();
    const pWri = new THREE.Vector3();
    const wScale = new THREE.Vector3();
    const qInv = new THREE.Quaternion();
    const upY = new THREE.Vector3(0, 1, 0);
    for (const side of ['Left', 'Right']) {
      const fa = bones[`${side}ForeArm`];
      const hd = bones[`${side}Hand`];
      fa.getWorldPosition(pElb);
      hd.getWorldPosition(pWri);
      fa.getWorldScale(wScale);
      const sInv = 1.0 / Math.max(0.001, (Math.abs(wScale.x) + Math.abs(wScale.y) + Math.abs(wScale.z)) / 3.0);
      const worldLen = Math.max(0.16, pElb.distanceTo(pWri));
      const localLen = worldLen * sInv;
      const dirLocal = pWri.clone().sub(pElb).normalize();
      fa.getWorldQuaternion(qInv).invert();
      dirLocal.applyQuaternion(qInv).normalize();
      // Fitted tapered sleeve starting cleanly at elbow (with smooth rounded sphere elbow cap!) down to ribbed wrist cuff
      const rElbow = 0.035 * sInv;
      const rWrist = 0.025 * sInv;
      const geo = new THREE.CylinderGeometry(rWrist, rElbow, localLen * 0.94, 16, 4);
      const mesh = new THREE.Mesh(geo, sleeveMat);
      mesh.name = `StreetThermalSleeve_${side}`;
      mesh.quaternion.setFromUnitVectors(upY, dirLocal);
      mesh.position.copy(dirLocal).multiplyScalar(localLen * 0.48);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      fa.add(mesh);
      // Smooth rounded elbow cap (eliminates flat hollow cylinder end peeking behind bent elbows!)
      const capGeo = new THREE.SphereGeometry(rElbow * 0.99, 12, 10);
      const capMesh = new THREE.Mesh(capGeo, sleeveMat);
      capMesh.name = `StreetThermalElbow_${side}`;
      capMesh.position.copy(dirLocal).multiplyScalar(localLen * 0.015);
      capMesh.castShadow = true;
      capMesh.receiveShadow = true;
      fa.add(capMesh);
      // Fitted ribbed thermal wrist cuff
      const cuffGeo = new THREE.CylinderGeometry(rWrist * 1.05, rWrist * 1.04, localLen * 0.08, 16, 1);
      const cuff = new THREE.Mesh(cuffGeo, sleeveMat);
      cuff.name = `StreetThermalCuff_${side}`;
      cuff.quaternion.copy(mesh.quaternion);
      cuff.position.copy(dirLocal).multiplyScalar(localLen * 0.91);
      cuff.castShadow = false;
      cuff.receiveShadow = true;
      fa.add(cuff);
    }
  }

  _buildStreetCapHair(bones, outfitMats) {
    // Clean smooth close-cropped hairline strip tucked flush under the cap rim (ZERO spiky triangles!)
    if (!bones || !bones.Head) return null;
    const hairMat = new THREE.MeshStandardMaterial({
      color: 0x261d17,
      roughness: 0.90,
      metalness: 0.02,
      side: THREE.DoubleSide,
    });
    outfitMats.hair = hairMat;

    const geo = new THREE.CylinderGeometry(0.080, 0.077, 0.032, 20, 1, true, Math.PI * 0.56, Math.PI * 0.88);
    const hairMesh = new THREE.Mesh(geo, hairMat);
    hairMesh.position.set(0, 0.034, -0.004);
    hairMesh.name = 'StreetCapHairLocks';
    hairMesh.castShadow = false;
    hairMesh.receiveShadow = true;
    bones.Head.add(hairMesh);
    return hairMesh;
  }

  _initLongHairPhysics(mesh, opts = {}) {
    if (!mesh || !mesh.geometry) return null;
    const geom = mesh.geometry;
    const posAttr = geom.attributes.position;
    if (!posAttr) return null;
    const count = posAttr.count;
    const basePos = new Float32Array(posAttr.array);
    const isShortCapHair = Boolean(opts.isShortCapHair);

    let yMin = Infinity, yMax = -Infinity;
    let sumZ = 0;
    for (let i = 0; i < count; i++) {
      const y = basePos[i * 3 + 1];
      if (y < yMin) yMin = y;
      if (y > yMax) yMax = y;
      sumZ += basePos[i * 3 + 2];
    }
    const avgZ = isShortCapHair ? 0.0 : (sumZ / Math.max(1, count));
    const pinY = isShortCapHair ? (yMax - 0.014) : (yMax - 0.135);
    const dropSpan = Math.max(isShortCapHair ? 0.06 : 0.18, pinY - yMin);

    const idxList = [];
    const wList = [];
    const angList = [];
    const hList = [];
    const frontList = [];
    for (let i = 0; i < count; i++) {
      const x = basePos[i * 3];
      const y = basePos[i * 3 + 1];
      const z = basePos[i * 3 + 2];
      if (y < pinY) {
        const hNorm = THREE.MathUtils.clamp((pinY - y) / dropSpan, 0, 1);
        const w = Math.pow(hNorm, isShortCapHair ? 1.25 : 1.32);
        if (w > 0.004) {
          idxList.push(i);
          wList.push(w);
          angList.push(Math.atan2(x, -(z - avgZ)));
          hList.push(hNorm);
          frontList.push((!isShortCapHair && (z - avgZ) > 0.035) ? 1 : 0);
        }
      }
    }
    if (idxList.length === 0) return null;
    return {
      mesh,
      geom,
      posAttr,
      basePos,
      indices: new Int32Array(idxList),
      weights: new Float32Array(wList),
      angles: new Float32Array(angList),
      heights: new Float32Array(hList),
      isFront: new Uint8Array(frontList),
      avgZ,
      isShortCapHair,
    };
  }

  _stepLongHairPhysics(dt, phys) {
    const hair = this.activeHair;
    if (!hair || !this.charPivot.visible) return;
    const hdt = Math.min(dt, 0.04);
    const hs = this._hairState;
    const ampScale = hair.isShortCapHair ? 0.36 : 1.0;

    const aw = phys.aeroWindLocal;
    const fwdX = Math.sin(phys.yaw || 0);
    const fwdZ = Math.cos(phys.yaw || 0);
    const vx = phys.vel ? phys.vel.x : 0;
    const vy = phys.vel ? phys.vel.y : 0;
    const vz = phys.vel ? phys.vel.z : 0;
    const windFwd = (aw && Number.isFinite(aw.z)) ? aw.z : -(vx * fwdX + vz * fwdZ);
    const windSide = (aw && Number.isFinite(aw.x)) ? aw.x : -(vx * fwdZ - vz * fwdX);
    const windUp = (aw && Number.isFinite(aw.y)) ? aw.y : -vy;
    const windSpd = Math.hypot(windFwd, windSide, windUp * 0.65);
    const isAir = phys.state === 'AIR';
    const yawRate = isAir ? (phys.airYawVel || 0) : (phys.yawRate || 0);
    const latG = phys.centrifugalG || 0;
    const longG = phys.longG || 0;

    // Project true world gravity (0, -1, 0) into B.Head local space so hair drapes DOWN when leaning forward/flipping!
    let headGravX = 0, headGravZ = 0;
    if (this.bones && this.bones.Head) {
      this.bones.Head.getWorldQuaternion(this._clothGravQ).invert();
      this._clothGravV.set(0, -1, 0).applyQuaternion(this._clothGravQ);
      const gWeight = isAir ? 0.22 : 1.0;
      headGravX = THREE.MathUtils.clamp(this._clothGravV.x * gWeight, -0.9, 0.9);
      headGravZ = THREE.MathUtils.clamp(this._clothGravV.z * gWeight, -0.9, 0.9);
    }

    const aeroBack = Math.sign(windFwd) * Math.min(1.0, (windFwd * windFwd) / 115.0) * 0.26;
    const aeroSide = Math.sign(windSide) * Math.min(1.0, (windSide * windSide) / 95.0) * 0.16;
    const windTarget = THREE.MathUtils.clamp(
      (aeroBack - longG * 0.055 + headGravZ * 0.095) * ampScale,
      -0.30 * ampScale,
      0.13 * ampScale
    );
    const airLiftTarget = (isAir
      ? THREE.MathUtils.clamp(windUp * 0.024 + 0.052, -0.05, 0.21)
      : THREE.MathUtils.clamp(-this.sprHipVy * 0.036 + Math.min(0.055, windSpd * 0.0045) - Math.max(0, (phys.normalG || 1) - 1.0) * 0.022, -0.05, 0.095)) * ampScale;
    if (phys.landImpulse > 0.25) {
      const imp = Math.min(8.5, phys.landImpulse);
      hs.liftV -= imp * 0.25 * ampScale;
      hs.tipLiftV -= imp * 0.34 * ampScale;
      hs.backV += imp * 0.065 * ampScale;
    }
    if (Math.abs(phys.landSpinImpulse || 0) > 0.5) {
      hs.twistV += THREE.MathUtils.clamp(phys.landSpinImpulse * 0.36, -3.4, 3.4);
    }
    if (Math.abs(phys.landLatImpulse || 0) > 0.4) {
      hs.sideV += THREE.MathUtils.clamp(phys.landLatImpulse * 0.19 * ampScale, -1.7, 1.7);
      hs.tipSideV += THREE.MathUtils.clamp(phys.landLatImpulse * 0.26 * ampScale, -2.2, 2.2);
    }
    const sideTarget = THREE.MathUtils.clamp(
      (aeroSide - latG * 0.072 - (phys.carveLean || 0) * 0.055 + headGravX * 0.085 + yawRate * 0.026) * ampScale,
      -0.21 * ampScale,
      0.21 * ampScale
    );
    const twistTarget = THREE.MathUtils.clamp(-yawRate * 0.105, -0.58, 0.58);

    // Tier 1: Mid-length spring-damper
    hs.backV += ((windTarget - hs.back) * 29.0 - hs.backV * 4.5) * hdt;
    hs.back = THREE.MathUtils.clamp(hs.back + hs.backV * hdt, -0.34 * ampScale, 0.15 * ampScale);

    hs.sideV += ((sideTarget - hs.side) * 26.0 - hs.sideV * 4.3) * hdt;
    hs.side = THREE.MathUtils.clamp(hs.side + hs.sideV * hdt, -0.24 * ampScale, 0.24 * ampScale);

    hs.liftV += ((airLiftTarget - hs.lift) * 30.0 - hs.liftV * 4.4) * hdt;
    hs.lift = THREE.MathUtils.clamp(hs.lift + hs.liftV * hdt, -0.09 * ampScale, 0.26 * ampScale);

    hs.twistV += ((twistTarget - hs.twist) * 24.0 - hs.twistV * 4.1) * hdt;
    hs.twist = THREE.MathUtils.clamp(hs.twist + hs.twistV * hdt, -0.68, 0.68);

    // Tier 2: Hair tip secondary cascade spring (organic S-curve whip!)
    hs.tipBackV += ((hs.back * 1.24 - hs.tipBack) * 20.0 - hs.tipBackV * 3.5) * hdt;
    hs.tipBack = THREE.MathUtils.clamp(hs.tipBack + hs.tipBackV * hdt, -0.40 * ampScale, 0.18 * ampScale);

    hs.tipSideV += ((hs.side * 1.24 - hs.tipSide) * 19.0 - hs.tipSideV * 3.4) * hdt;
    hs.tipSide = THREE.MathUtils.clamp(hs.tipSide + hs.tipSideV * hdt, -0.29 * ampScale, 0.29 * ampScale);

    hs.tipLiftV += ((hs.lift * 1.20 - hs.tipLift) * 22.0 - hs.tipLiftV * 3.4) * hdt;
    hs.tipLift = THREE.MathUtils.clamp(hs.tipLift + hs.tipLiftV * hdt, -0.12 * ampScale, 0.31 * ampScale);

    const spinCentFan = Math.min(0.14 * ampScale, (yawRate * yawRate) * 0.0024 * ampScale);
    const waveFreq = 3.8 + windSpd * 1.95 + (isAir ? 4.4 : 0);
    hs.phase += waveFreq * hdt;
    const waveAmp = THREE.MathUtils.clamp((0.0045 + windSpd * 0.0036 + (isAir ? 0.015 : 0)) * ampScale, 0.002, 0.046);

    const arr = hair.posAttr.array;
    const base = hair.basePos;
    const indices = hair.indices;
    const weights = hair.weights;
    const angles = hair.angles;
    const heights = hair.heights;
    const isFront = hair.isFront;
    const ph = hs.phase;
    const cz = hair.avgZ;

    for (let k = 0; k < indices.length; k++) {
      const vi = indices[k];
      const o = vi * 3;
      const bx = base[o];
      const by = base[o + 1];
      const bz = base[o + 2] - cz;
      const frontDamp = isFront[k] ? 0.44 : 1.0;
      const w = weights[k] * frontDamp;
      const ang = angles[k];
      const hn = heights[k];

      const bVal = hs.back * (1 - hn) + hs.tipBack * hn;
      const sVal = hs.side * (1 - hn) + hs.tipSide * hn;
      const lVal = hs.lift * (1 - hn) + hs.tipLift * hn;

      const sWave = (
        Math.sin(ph - hn * 6.8 + ang * 2.8) * 0.58 +
        Math.cos(ph * 1.44 - hn * 9.8 - ang * 2.1) * 0.42
      ) * waveAmp * w;

      const tw = hs.twist * w * (hair.isShortCapHair ? 0.45 : 1.0);
      const cosT = Math.cos(tw);
      const sinT = Math.sin(tw);
      const rx = bx * cosT - bz * sinT;
      const rz = bx * sinT + bz * cosT;

      const backDisp = bVal * w;
      const sideDisp = sVal * w;
      const arcLift = Math.min(0.11 * ampScale, (backDisp * backDisp + sideDisp * sideDisp) * 1.18);
      const radialFan = (Math.abs(bVal) * 0.18 + Math.max(0, lVal) * 0.26 + spinCentFan) * w;
      const fanX = Math.sin(ang) * radialFan;
      const fanZ = -Math.cos(ang) * radialFan * 0.65;

      let nx = rx + sideDisp + fanX + sWave * 0.85;
      let ny = by + lVal * w + arcLift + Math.abs(sWave) * 0.25;
      let nz = rz + backDisp + fanZ + sWave * 0.65;

      if (!hair.isShortCapHair && !isFront[k] && Math.abs(nx) < 0.14 && nz > -0.025) {
        nz = -0.025 - Math.abs(sWave) * 0.2;
      }

      arr[o] = nx;
      arr[o + 1] = ny;
      arr[o + 2] = nz + cz;
    }

    hair.posAttr.needsUpdate = true;
    hair.geom.computeVertexNormals();
  }

  _initCharacterFromScene(charId, scene, opts = {}) {
    const bones = {};
    const restQuats = new Map();
    const restBones = [];
    const restQuatsArr = [];
    const outfitMats = { shirt: null, jeans: null, shoes: null, cap: null, hair: null };
    let shirtMesh = null;
    let jeansMesh = null;
    let hairMesh = null;

    const outfitPbr = getOutfitPbrTextures();
    scene.traverse((obj) => {
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        if (obj.isSkinnedMesh) obj.frustumCulled = false;
        const onm = (obj.name || '').toLowerCase();
        if (onm.includes('eyebrow') || onm.includes('eyelash') || onm.includes('brow') || onm.includes('lash')) {
          obj.castShadow = false;
        }
        if (onm.includes('tshirt')) shirtMesh = obj;
        if (onm.includes('jeans')) jeansMesh = obj;
        if (onm.includes('hairlong') || onm.includes('hair_long')) hairMesh = obj;
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (let mi = 0; mi < mats.length; mi++) {
          let mat = mats[mi];
          if (mat && mat.isMeshStandardMaterial) {
            mat.envMapIntensity = 0.92;
            const mnm = (mat.name || '').toLowerCase();
            const isCustomChar = charId === 'luuke' || charId === 'chad';
            if (mnm.includes('tshirt') && !isCustomChar) {
              if (outfitPbr && THREE.MeshPhysicalMaterial) {
                const physMat = new THREE.MeshPhysicalMaterial({
                  name: mat.name,
                  color: new THREE.Color('#24262a'),
                  map: outfitPbr.shirtMap,
                  normalMap: outfitPbr.shirtNormal,
                  normalScale: new THREE.Vector2(0.75, 0.75),
                  roughnessMap: outfitPbr.shirtRough,
                  roughness: 1.0,
                  metalness: 0.0,
                  sheen: 0.36,
                  sheenRoughness: 0.82,
                  sheenColor: new THREE.Color(0xc8c6c0),
                  envMapIntensity: 0.68,
                });
                if (charId === 'street') {
                  // Crisp thin ~1.5cm off-white undershirt hem peeking beneath dark streetwear tee (independent of tee tint!)
                  physMat.customProgramCacheKey = () => 'street_layered_tee_v2';
                  physMat.onBeforeCompile = (shader) => {
                    shader.fragmentShader = shader.fragmentShader.replace(
                      '#include <map_fragment>',
                      `#include <map_fragment>
#ifdef USE_MAP
  if (vMapUv.y < 0.044) {
    float hemShade = smoothstep(0.028, 0.044, vMapUv.y);
    float underMask = 1.0 - smoothstep(0.020, 0.028, vMapUv.y);
    diffuseColor.rgb = mix(diffuseColor.rgb * mix(0.68, 1.0, hemShade), vec3(0.76, 0.75, 0.71), underMask);
  }
#endif`
                    );
                  };
                }
                if (Array.isArray(obj.material)) obj.material[mi] = physMat;
                else obj.material = physMat;
                mat = physMat;
              }
              outfitMats.shirt = mat;
              if (!shirtMesh) shirtMesh = obj;
            } else if (mnm.includes('jeans') && !mnm.includes('button') && !isCustomChar) {
              if (outfitPbr && THREE.MeshPhysicalMaterial) {
                const physMat = new THREE.MeshPhysicalMaterial({
                  name: mat.name,
                  color: new THREE.Color('#2d2d2b'),
                  map: outfitPbr.jeansMap,
                  normalMap: outfitPbr.jeansNormal,
                  normalScale: new THREE.Vector2(0.85, 0.85),
                  roughnessMap: outfitPbr.jeansRough,
                  roughness: 1.0,
                  metalness: 0.0,
                  sheen: 0.28,
                  sheenRoughness: 0.84,
                  sheenColor: new THREE.Color(0x9ea2a8),
                  envMapIntensity: 0.68,
                });
                if (Array.isArray(obj.material)) obj.material[mi] = physMat;
                else obj.material = physMat;
                mat = physMat;
              }
              outfitMats.jeans = mat;
              if (!jeansMesh) jeansMesh = obj;
            } else if (charId === 'luuke' && mnm.includes('glasseslens')) {
              if (THREE.MeshPhysicalMaterial) {
                const lensMat = new THREE.MeshPhysicalMaterial({
                  name: mat.name,
                  color: new THREE.Color(0xd8e8f8),
                  transparent: true,
                  opacity: 0.24,
                  roughness: 0.06,
                  metalness: 0.05,
                  depthWrite: false,
                });
                if (Array.isArray(obj.material)) obj.material[mi] = lensMat;
                else obj.material = lensMat;
                mat = lensMat;
              }
            } else if (isCustomChar && (mnm.includes('tshirt') || mnm.includes('jeans') || (charId === 'chad' && mnm.includes('pants')))) {
              if (mnm.includes('tshirt')) {
                mat.side = THREE.DoubleSide;
                outfitMats.shirt = mat;
                if (!shirtMesh) shirtMesh = obj;
              }
              if (mnm.includes('jeans') || (charId === 'chad' && mnm.includes('pants'))) {
                outfitMats.jeans = mat;
                if (!jeansMesh) jeansMesh = obj;
              }
            } else if (!isCustomChar && (mnm === 'rider_shoe' || mnm === 'female_shoe' || (mnm.includes('shoe') && !mnm.includes('fox') && !mnm.includes('sole') && !mnm.includes('lace')))) {
              if (outfitPbr) {
                mat.map = outfitPbr.shoeMap;
                mat.normalMap = outfitPbr.shoeNormal;
                mat.normalScale = new THREE.Vector2(0.70, 0.70);
                mat.roughness = 0.86;
              }
              outfitMats.shoes = mat;
            } else if (mnm === 'rider_cap' || (mnm.includes('cap') && !mnm.includes('stick') && !mnm.includes('emblem'))) {
              if (outfitPbr) {
                mat.map = outfitPbr.capMap;
                mat.normalMap = outfitPbr.capNormal;
                mat.normalScale = new THREE.Vector2(0.65, 0.65);
                mat.roughness = 0.88;
              }
              outfitMats.cap = mat;
            } else if (mnm === 'female_hair' || (mnm.includes('hair') && !mnm.includes('beard'))) {
              if (THREE.MeshPhysicalMaterial) {
                const hairMat = new THREE.MeshPhysicalMaterial({
                  name: mat.name,
                  color: mat.color ? mat.color.clone() : new THREE.Color('#6b4226'),
                  map: mat.map || null,
                  normalMap: mat.normalMap || null,
                  normalScale: new THREE.Vector2(0.32, 0.32),
                  roughness: 0.60,
                  metalness: 0.0,
                  sheen: 0.26,
                  sheenRoughness: 0.65,
                  sheenColor: new THREE.Color(0xc9b098),
                  envMapIntensity: 0.62,
                });
                if (Array.isArray(obj.material)) obj.material[mi] = hairMat;
                else obj.material = hairMat;
                mat = hairMat;
              }
              outfitMats.hair = mat;
              if (!hairMesh) hairMesh = obj;
            } else if (mnm.includes('_skin')) {
              if (THREE.MeshPhysicalMaterial && mat.map) {
                const skinMat = new THREE.MeshPhysicalMaterial({
                  name: mat.name,
                  color: mat.color ? mat.color.clone() : new THREE.Color(0xffffff),
                  map: mat.map,
                  roughness: 0.58,
                  metalness: 0.0,
                  sheen: 0.20,
                  sheenRoughness: 0.72,
                  sheenColor: new THREE.Color(0xffc9a8),
                  envMapIntensity: 0.78,
                });
                if (Array.isArray(obj.material)) obj.material[mi] = skinMat;
                else obj.material = skinMat;
                mat = skinMat;
              }
            }
            mat.needsUpdate = true;
          }
        }
      }
      if (obj.isBone) {
        const cleanName = obj.name.replace(/_\d+$/, '');
        if (!bones[cleanName]) bones[cleanName] = obj;
        const rq = obj.quaternion.clone();
        restQuats.set(obj, rq);
        restBones.push(obj);
        restQuatsArr.push(rq);
      }
    });

    scene.updateMatrixWorld(true);
    let minY = Infinity, maxY = -Infinity;
    const tmp = new THREE.Vector3();
    scene.traverse((o) => {
      if (!o.isBone) return;
      o.getWorldPosition(tmp);
      if (tmp.y < minY) minY = tmp.y;
      if (tmp.y > maxY) maxY = tmp.y;
    });
    const targetHeight = opts.targetHeight || 1.78;
    const rawH = Math.max(0.1, (maxY - minY) * 1.04);
    const scale = opts.exactMetric ? 1.0 : (targetHeight / rawH);

    // Self-calibrate facing (+Z) from LeftFoot -> LeftToeBase
    let yawFix = 0;
    if (bones.LeftFoot && bones.LeftToeBase) {
      const fp = new THREE.Vector3();
      const tp = new THREE.Vector3();
      bones.LeftFoot.getWorldPosition(fp);
      bones.LeftToeBase.getWorldPosition(tp);
      if (tp.z - fp.z < -0.001) yawFix = Math.PI;
    }

    const holder = new THREE.Group();
    holder.scale.setScalar(scale);
    holder.rotation.y = yawFix;
    const hipsW = new THREE.Vector3();
    let hipsRestLocalY = 0;
    if (bones.Hips) {
      bones.Hips.getWorldPosition(hipsW);
      hipsRestLocalY = bones.Hips.position.y;
    }
    const groundY = opts.exactMetric ? 0.0 : (minY - rawH * 0.03);
    const cosY = Math.cos(yawFix);
    holder.position.set(-hipsW.x * scale * cosY, -groundY * scale, -hipsW.z * scale * cosY);
    holder.add(scene);
    holder.visible = false;
    this.charPivot.add(holder);

    // Measure EXACT scaled bone lengths, rest hip height & sole clearance!
    this.root.updateMatrixWorld(true);
    const p1 = new THREE.Vector3(), p2 = new THREE.Vector3(), p3 = new THREE.Vector3();
    let restHipWorldY = 0.93;
    let legL1 = 0.40, legL2 = 0.38, armL1 = 0.245, armL2 = 0.245;
    let restFootSlopeY = -0.63;
    const ankleToSole = opts.ankleToSole || 0.092;
    if (bones.Hips) {
      bones.Hips.getWorldPosition(p1);
      restHipWorldY = p1.y;
    }
    if (bones.LeftUpLeg && bones.LeftLeg && bones.LeftFoot) {
      bones.LeftUpLeg.getWorldPosition(p1);
      bones.LeftLeg.getWorldPosition(p2);
      bones.LeftFoot.getWorldPosition(p3);
      legL1 = p1.distanceTo(p2);
      legL2 = p2.distanceTo(p3);
      if (bones.LeftToeBase) {
        const pToe = new THREE.Vector3();
        bones.LeftToeBase.getWorldPosition(pToe);
        const horiz = Math.hypot(pToe.x - p3.x, pToe.z - p3.z);
        if (horiz > 0.01) restFootSlopeY = (pToe.y - p3.y) / horiz;
      }
    }
    if (bones.LeftArm && bones.LeftForeArm && bones.LeftHand) {
      bones.LeftArm.getWorldPosition(p1);
      bones.LeftForeArm.getWorldPosition(p2);
      bones.LeftHand.getWorldPosition(p3);
      armL1 = p1.distanceTo(p2);
      armL2 = p2.distanceTo(p3);
    }
    let torsoLen = 0.45 * (targetHeight / 1.70);
    let shoulderHalfW = 0.17 * (targetHeight / 1.70);
    if (bones.Hips && bones.LeftArm && bones.RightArm) {
      bones.Hips.getWorldPosition(p1);
      bones.LeftArm.getWorldPosition(p2);
      bones.RightArm.getWorldPosition(p3);
      shoulderHalfW = Math.max(0.10, p2.distanceTo(p3) * 0.5);
      p2.add(p3).multiplyScalar(0.5);
      torsoLen = Math.max(0.28, p1.distanceTo(p2));
    }

    const calibrateLocalAxis = (bone, worldDir) => {
      if (!bone) return null;
      const qInv = new THREE.Quaternion();
      bone.getWorldQuaternion(qInv).invert();
      return worldDir.clone().normalize().applyQuaternion(qInv).normalize();
    };
    const worldFwd = new THREE.Vector3(0, 0, 1);
    const worldBack = new THREE.Vector3(0, 0, -1);
    const worldDown = new THREE.Vector3(0, -1, 0);
    const localPoleAxes = {
      LeftUpLeg: calibrateLocalAxis(bones.LeftUpLeg, worldFwd),
      LeftLeg: calibrateLocalAxis(bones.LeftLeg, worldFwd),
      RightUpLeg: calibrateLocalAxis(bones.RightUpLeg, worldFwd),
      RightLeg: calibrateLocalAxis(bones.RightLeg, worldFwd),
      LeftArm: calibrateLocalAxis(bones.LeftArm, worldBack),
      LeftForeArm: calibrateLocalAxis(bones.LeftForeArm, worldBack),
      RightArm: calibrateLocalAxis(bones.RightArm, worldBack),
      RightForeArm: calibrateLocalAxis(bones.RightForeArm, worldBack),
      LeftHandPalm: calibrateLocalAxis(bones.LeftHand, worldDown),
      RightHandPalm: calibrateLocalAxis(bones.RightHand, worldDown),
      LeftFootUp: calibrateLocalAxis(bones.LeftFoot, _up),
      RightFootUp: calibrateLocalAxis(bones.RightFoot, _up),
      LeftShoulderShrug: calibrateLocalAxis(bones.LeftShoulder, new THREE.Vector3(0, 0, 1)),
      RightShoulderShrug: calibrateLocalAxis(bones.RightShoulder, new THREE.Vector3(0, 0, -1)),
      LeftShoulderProtract: calibrateLocalAxis(bones.LeftShoulder, new THREE.Vector3(0, -1, 0)),
      RightShoulderProtract: calibrateLocalAxis(bones.RightShoulder, new THREE.Vector3(0, 1, 0)),
    };

    const fingerCurlAxes = {};
    const limbBones = { Left: null, Right: null };
    let measuredPalmLen = 0.098;
    for (const side of ['Left', 'Right']) {
      const sgn = side === 'Left' ? 1 : -1;
      const handBone = bones[`${side}Hand`];
      const mid1Bone = bones[`${side}HandMiddle1`];
      const idx1Bone = bones[`${side}HandIndex1`];
      const pnk1Bone = bones[`${side}HandPinky1`];
      const th1Bone = bones[`${side}HandThumb1`];
      const th2Bone = bones[`${side}HandThumb2`];
      const th3Bone = bones[`${side}HandThumb3`];

      // Exact rig-agnostic anatomical palm normal & finger-curl hinge axis from rest hand bone geometry!
      // Works identically for T-pose (Clone) AND 45 deg A-pose (Street Rider / Female Rider) with ZERO twist error!
      let palmW = worldDown.clone();
      let curlAxisW = new THREE.Vector3(0, 0, -sgn);
      if (handBone && mid1Bone && idx1Bone && pnk1Bone) {
        const pH = new THREE.Vector3(), pM = new THREE.Vector3(), pI = new THREE.Vector3(), pP = new THREE.Vector3();
        handBone.getWorldPosition(pH);
        mid1Bone.getWorldPosition(pM);
        idx1Bone.getWorldPosition(pI);
        pnk1Bone.getWorldPosition(pP);
        if (side === 'Left') measuredPalmLen = THREE.MathUtils.clamp(pH.distanceTo(pM), 0.065, 0.135);
        const handFwdW = pM.clone().sub(pH).normalize();
        const knuckleSpanW = pI.clone().sub(pP).normalize(); // Pinky -> Index across knuckles
        // Left hand: handFwd x (Index-Pinky) points OUT of palm; Right hand: (Index-Pinky) x handFwd points OUT of palm!
        palmW = (sgn > 0
          ? new THREE.Vector3().crossVectors(handFwdW, knuckleSpanW)
          : new THREE.Vector3().crossVectors(knuckleSpanW, handFwdW)
        ).normalize();
        // Right-hand curl hinge axis: rotating handFwdW by +angle around curlAxisW swings fingers TOWARD palmW!
        curlAxisW = new THREE.Vector3().crossVectors(handFwdW, palmW).normalize();
      }
      const palmAxis = calibrateLocalAxis(handBone, palmW) || localPoleAxes[`${side}HandPalm`];

      const fingers = [];
      for (const f of FINGER_NAMES) {
        for (const [seg, mul] of FINGER_SEGS) {
          const nm = `${side}Hand${f}${seg}`;
          if (bones[nm]) {
            const axis = calibrateLocalAxis(bones[nm], curlAxisW);
            fingerCurlAxes[nm] = axis;
            fingers.push({ bone: bones[nm], axis, mul });
          }
        }
      }

      // Calibrate Thumb1..3 so thumb dips under the 32mm grip (+curlAxisW) and wraps FORWARD & OUTWARD (-sgn*palmW) to meet index/middle fingertips!
      const thumbSegs = [];
      if (th1Bone && th2Bone) {
        const axDip1 = calibrateLocalAxis(th1Bone, curlAxisW);
        const axWrap1 = calibrateLocalAxis(th1Bone, palmW.clone().multiplyScalar(-sgn));
        if (axDip1) thumbSegs.push({ bone: th1Bone, axis: axDip1, mul: 0.52 });
        if (axWrap1) thumbSegs.push({ bone: th1Bone, axis: axWrap1, mul: 0.58 });
        if (th2Bone) {
          const axWrap2 = calibrateLocalAxis(th2Bone, palmW.clone().multiplyScalar(-sgn));
          const axUp2 = calibrateLocalAxis(th2Bone, curlAxisW.clone().negate());
          if (axWrap2) thumbSegs.push({ bone: th2Bone, axis: axWrap2, mul: 0.65 });
          if (axUp2) thumbSegs.push({ bone: th2Bone, axis: axUp2, mul: 0.36 });
        }
        if (th3Bone) {
          const axWrap3 = calibrateLocalAxis(th3Bone, palmW.clone().multiplyScalar(-sgn));
          const axUp3 = calibrateLocalAxis(th3Bone, curlAxisW.clone().negate());
          if (axWrap3) thumbSegs.push({ bone: th3Bone, axis: axWrap3, mul: 0.55 });
          if (axUp3) thumbSegs.push({ bone: th3Bone, axis: axUp3, mul: 0.30 });
        }
      }

      limbBones[side] = {
        upLeg: bones[`${side}UpLeg`],
        leg: bones[`${side}Leg`],
        foot: bones[`${side}Foot`],
        toe: bones[`${side}ToeBase`],
        upLegAxis: localPoleAxes[`${side}UpLeg`],
        legAxis: localPoleAxes[`${side}Leg`],
        footUpAxis: localPoleAxes[`${side}FootUp`],
        arm: bones[`${side}Arm`],
        foreArm: bones[`${side}ForeArm`],
        hand: handBone,
        mid1: mid1Bone,
        thumb1: th1Bone,
        armAxis: localPoleAxes[`${side}Arm`],
        foreArmAxis: localPoleAxes[`${side}ForeArm`],
        palmAxis,
        fingers,
        thumbSegs,
        sgn,
      };
    }

    const preserveGarmentUv = charId === 'chad' || charId === 'luuke';
    const cloth = shirtMesh ? this._initShirtCloth(shirtMesh, preserveGarmentUv) : null;
    const pants = jeansMesh ? this._initPantsCloth(jeansMesh, preserveGarmentUv) : null;
    let isShortCapHair = false;
    if (!hairMesh && charId === 'street' && bones.Head) {
      hairMesh = this._buildStreetCapHair(bones, outfitMats);
      isShortCapHair = Boolean(hairMesh);
    }
    if (charId === 'street') {
      this._buildStreetThermalSleeves(bones);
    }
    const hair = hairMesh ? this._initLongHairPhysics(hairMesh, { isShortCapHair }) : null;
    this.characters[charId] = {
      id: charId,
      holder,
      bones,
      restQuats,
      restBones,
      restQuatsArr,
      limbBones,
      localPoleAxes,
      fingerCurlAxes,
      modelScale: scale,
      baseHolderPos: holder.position.clone(),
      hipsRestLocalY,
      restHipWorldY,
      legL1,
      legL2,
      armL1,
      armL2,
      torsoLen,
      shoulderHalfW,
      palmLen: measuredPalmLen,
      ankleToSole,
      restFootSlopeY,
      targetHeight,
      cloth,
      pants,
      hair,
      outfitMats,
    };
  }

  _applyActiveHeightScaling(entry) {
    if (!entry) return;
    const desiredM = (this.customHeightCm && this.customHeightCm >= 120 && this.customHeightCm <= 215)
      ? (this.customHeightCm * 0.01)
      : entry.targetHeight;
    const r = desiredM / Math.max(0.5, entry.targetHeight);
    entry.holder.scale.setScalar(entry.modelScale * r);
    if (entry.baseHolderPos) {
      entry.holder.position.copy(entry.baseHolderPos).multiplyScalar(r);
    }
    this.modelScale = entry.modelScale * r;
    this.hipsRestLocalY = entry.hipsRestLocalY;
    this.restHipWorldY = entry.restHipWorldY * r;
    this.legL1 = entry.legL1 * r;
    this.legL2 = entry.legL2 * r;
    this.armL1 = entry.armL1 * r;
    this.armL2 = entry.armL2 * r;
    this.torsoLen = (entry.torsoLen || 0.45) * r;
    this.shoulderHalfW = (entry.shoulderHalfW || 0.17) * r;
    this.palmLen = (entry.palmLen || 0.098) * r;
    this.ankleToSole = entry.ankleToSole * r;
    this.restFootSlopeY = entry.restFootSlopeY;
    this.targetHeight = desiredM;
    this.heightScale = desiredM / 1.78;
    this.bmx.setAnkleToSole(this.ankleToSole);
  }

  setRiderHeightCm(cm) {
    const val = Number(cm) || 0;
    this.customHeightCm = val > 0 ? THREE.MathUtils.clamp(val, 125, 210) : 0;
    const entry = this.characters[this.activeCharId];
    if (entry) {
      this._applyActiveHeightScaling(entry);
      this.sm.init = false;
    }
  }

  setCharacterId(charId) {
    const wantBlackTsg = charId === 'luuke_black';
    const baseKey = wantBlackTsg ? 'luuke' : charId;
    const entry = this.characters[baseKey] || this.characters.luuke || this.characters.chad || this.characters.street || this.characters.female || this.characters.clone;
    if (!entry) return;
    this.activeCharId = entry.id;
    this.activeCharVariant = wantBlackTsg ? 'luuke_black' : entry.id;
    for (const [k, item] of Object.entries(this.characters)) {
      item.holder.visible = k === entry.id;
    }
    if (entry.id === 'luuke') {
      entry.holder.traverse((o) => {
        if (!o.name) return;
        if (o.name.includes('Luuke_TSG_White')) o.visible = !wantBlackTsg;
        if (o.name.includes('Luuke_TSG_Black')) o.visible = wantBlackTsg;
      });
    }
    this.modelRoot = entry.holder;
    this.bones = entry.bones;
    this.restQuats = entry.restQuats;
    this._restBones = entry.restBones;
    this._restQuatsArr = entry.restQuatsArr;
    this.limbBones = entry.limbBones;
    this.localPoleAxes = entry.localPoleAxes;
    this.fingerCurlAxes = entry.fingerCurlAxes;
    this.activeCloth = entry.cloth;
    this.activePants = entry.pants || null;
    this.activeHair = entry.hair;
    this._pantsState.hasPrevFeet = false;
    this._applyActiveHeightScaling(entry);
    this.sm.init = false;
    this.ready = true;
  }

  async load(gltfLoader, cloneUrl, boardUrl, texLoader = null, streetUrl = './assets/street_rider.glb', femaleUrl = './assets/female_rider.glb', luukeUrl = './assets/luuke_rider.glb', chadUrl = './assets/chad_rider.glb') {
    if (texLoader) {
      this.bmx.loadRealParts(gltfLoader, texLoader);
    }

    // 1. Build multi-part customizable 3D skateboard (independent Deck, Griptape, Trucks & Spinning Wheels!)
    this._buildCustomSkateboard();

    // 2. Load Luuke (1.74 m), Chad (1.78 m), Street Rider (1.70 m), Female Rider (1.60 m), & Phase I Clone Trooper!
    const loadSafe = (url) => gltfLoader.loadAsync(url).catch((e) => {
      console.warn('Character GLB load skipped:', url, e);
      return null;
    });
    const [streetGltf, femaleGltf, cloneGltf, luukeGltf, chadGltf] = await Promise.all([
      loadSafe(streetUrl),
      loadSafe(femaleUrl),
      loadSafe(cloneUrl),
      loadSafe(luukeUrl),
      loadSafe(chadUrl),
    ]);

    if (streetGltf) {
      this._initCharacterFromScene('street', streetGltf.scene, {
        targetHeight: 1.70,
        exactMetric: true,
        ankleToSole: 0.078,
      });
    }
    if (luukeGltf) {
      this._initCharacterFromScene('luuke', luukeGltf.scene, {
        targetHeight: 1.74,
        exactMetric: true,
        ankleToSole: 0.078,
      });
    }
    if (chadGltf) {
      this._initCharacterFromScene('chad', chadGltf.scene, {
        targetHeight: 1.78,
        exactMetric: true,
        ankleToSole: 0.078,
      });
    }
    if (femaleGltf) {
      this._initCharacterFromScene('female', femaleGltf.scene, {
        targetHeight: 1.60,
        exactMetric: true,
        ankleToSole: 0.072,
      });
    }
    if (cloneGltf) {
      this._initCharacterFromScene('clone', cloneGltf.scene, {
        targetHeight: 1.78,
        exactMetric: false,
        ankleToSole: 0.092,
      });
    }

    this.setCharacterId(this.characters.street ? 'street' : (this.characters.female ? 'female' : 'clone'));
  }

  _resetBonesFast() {
    const bones = this._restBones;
    const quats = this._restQuatsArr;
    for (let i = 0; i < bones.length; i++) {
      bones[i].quaternion.copy(quats[i]);
    }
  }

  _applyClavicles(shrugAmt, protractL, protractR) {
    const B = this.bones;
    const axSL = this.localPoleAxes.LeftShoulderShrug;
    const axSR = this.localPoleAxes.RightShoulderShrug;
    const axPL = this.localPoleAxes.LeftShoulderProtract;
    const axPR = this.localPoleAxes.RightShoulderProtract;
    if (B.LeftShoulder) {
      if (axSL && Math.abs(shrugAmt) > 1e-4) {
        _qRot.setFromAxisAngle(axSL, shrugAmt);
        B.LeftShoulder.quaternion.multiply(_qRot);
      }
      if (axPL && Math.abs(protractL) > 1e-4) {
        _qRot.setFromAxisAngle(axPL, protractL);
        B.LeftShoulder.quaternion.multiply(_qRot);
      }
    }
    if (B.RightShoulder) {
      if (axSR && Math.abs(shrugAmt) > 1e-4) {
        _qRot.setFromAxisAngle(axSR, shrugAmt);
        B.RightShoulder.quaternion.multiply(_qRot);
      }
      if (axPR && Math.abs(protractR) > 1e-4) {
        _qRot.setFromAxisAngle(axPR, protractR);
        B.RightShoulder.quaternion.multiply(_qRot);
      }
    }
  }

  _buildFallbackBoard() {
    this.skateDeckMat = new THREE.MeshStandardMaterial({ color: 0x1f232c, roughness: 0.88 });
    const deck = new THREE.Mesh(new THREE.BoxGeometry(0.21, 0.014, 0.80), this.skateDeckMat);
    deck.position.y = 0.088;
    deck.castShadow = true;
    this.boardPivot.add(deck);

    const truckMat = new THREE.MeshStandardMaterial({ color: 0xcfd6de, metalness: 0.85, roughness: 0.25 });
    const wGeo = new THREE.CylinderGeometry(0.027, 0.027, 0.032, 12);
    wGeo.rotateZ(Math.PI * 0.5);
    const wMat = new THREE.MeshStandardMaterial({ color: 0xf0ead8, roughness: 0.42 });
    for (const z of [-0.23, 0.23]) {
      const truck = new THREE.Group();
      truck.position.set(0, 0.048, z);
      const hanger = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.018, 0.024), truckMat);
      hanger.position.y = -0.018;
      truck.add(hanger);
      for (const x of [-0.085, 0.085]) {
        const w = new THREE.Mesh(wGeo, wMat);
        w.position.set(x, -0.020, 0);
        truck.add(w);
        this.skateWheels.push({ mesh: w, baseQuat: w.quaternion.clone(), axis: new THREE.Vector3(1, 0, 0) });
      }
      this.boardPivot.add(truck);
      this.skateTrucks.push({ mesh: truck, baseQuat: truck.quaternion.clone(), axis: new THREE.Vector3(0, 0, 1) });
    }
  }

  setMode(mode) {
    this.mode = (mode === 'BMX' || mode === 'BMX24' || mode === 'MTB' || mode === 'FIXIE' || mode === 'SKATE3') ? mode : 'SKATE';
    const isBike = this.mode !== 'SKATE' && this.mode !== 'SKATE3';
    this.boardPivot.visible = !isBike;
    this.bmx.root.visible = isBike;
    if (isBike) this.bmx.setBikeStyle(this.mode);
    this.sm.init = false;
    this.charPivot.position.set(0, 0, 0);
    this.charPivot.rotation.set(0, 0, 0);
  }

  setCharacterVisible(visible) {
    this.riderVisiblePref = Boolean(visible);
    this.charPivot.visible = this.riderVisiblePref;
  }

  _stepBodySprings(dt, phys) {
    const hdt = Math.min(dt, 0.04);
    const spd3D = phys.vel.length();
    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const riderKg = (phys.settings && Number.isFinite(phys.settings.riderWeightKg)) ? phys.settings.riderWeightKg : 70;
    const massScale = THREE.MathUtils.clamp(Math.sqrt(riderKg / 70), 0.78, 1.28);

    // Takeoff pop impulse vs Ledge Roll-Off zero-G unload (distinct independent rider inertia!)
    if (this.prevPhysState !== 'AIR' && isAir) {
      if (phys.ledgeDropFlag || (phys.ledgeRollOffTimer || 0) > 0.15) {
        // Bike/board rolled off a ledge underneath rider -> brief weightless float & gentle counter-pitch (NO fake bunnyhop pop!)
        this.sprHipVy += 0.42;
        this.sprHipZv -= 0.24;
        this.sprPitchV -= 0.38;
        this.sprHeadPitchV += 0.28;
        this.sprArmDropV += 0.55;
      } else {
        this.sprHipVy += 1.05;
        this.sprPitchV -= 0.85;
        this.sprHeadPitchV -= 0.75;
        this.sprArmDropV += 1.25;
      }
    }
    // Grind lock-in shock (hips drop loosely & arms flare for balance!)
    if (this.prevPhysState !== 'GRIND' && isGrind) {
      this.sprHipVy -= 1.35;
      this.sprPitchV += 0.95;
      this.sprArmDropV += 1.05;
      this.sprTwistV += (phys.boardYaw || 0) * 1.4;
    }
    this.prevPhysState = phys.state;

    // Landing impact shock (calibrated to live BMX Streets sheets 03 & 09: fast ~240ms recovery, shallow crisp absorb!)
    if (phys.landImpulse > 0.15) {
      const imp = Math.min(10.5, phys.landImpulse);
      this.sprHipVy -= imp * 0.28 * massScale;
      this.sprPitchV += imp * 0.28 * massScale;
      this.sprHeadPitchV += imp * 0.28;
      this.sprArmDropV -= imp * 0.30;
      this.sprHipXv += (phys.carveLean || 0) * imp * 0.12;
    }
    // Visible Fast-Spin Touchdown Follow-Through:
    // Tires bite and stop the bike's yaw abruptly while rider's upper body, shoulders & arms carry the spin's angular momentum!
    if (Math.abs(phys.landSpinImpulse || 0) > 0.45) {
      const sp = THREE.MathUtils.clamp(phys.landSpinImpulse, -12.0, 12.0);
      this.sprTwistV += sp * 0.88 * massScale;
      this.sprHipXv += sp * 0.065 * massScale;
      this.sprRollV -= sp * 0.15 * massScale;
      this.sprArmSwayV += sp * 0.62 * massScale;
      this.sprHeadRollV += sp * 0.16;
    }
    // Visible Crooked / Sideways Landing Momentum:
    // Bike/board scrubs & reverts laterally underneath while rider COM whips sideways into the momentum direction then catches!
    if (Math.abs(phys.landLatImpulse || 0) > 0.35) {
      const lat = THREE.MathUtils.clamp(phys.landLatImpulse, -9.0, 9.0);
      this.sprHipXv += lat * 0.48 * massScale;
      this.sprRollV -= lat * 0.72 * massScale;
      this.sprTwistV -= lat * 0.44 * massScale;
      this.sprHipVy -= Math.abs(lat) * 0.10 * massScale;
      this.sprArmSwayV += lat * 0.56 * massScale;
      this.sprHeadRollV += lat * 0.28;
    }
    // Longitudinal Landing Deceleration / Upslope Case Throw
    if (Math.abs(phys.landFwdImpulse || 0) > 0.4) {
      const fImp = THREE.MathUtils.clamp(phys.landFwdImpulse, -8.5, 6.0);
      this.sprHipZv -= fImp * 0.075 * massScale;
      this.sprPitchV -= fImp * 0.22 * massScale;
    }

    const dv = (spd3D - this.prevSpeed) / Math.max(hdt, 0.008);
    this.prevSpeed = spd3D;
    const accFwd = Number.isFinite(phys.accelFwd) ? phys.accelFwd : dv;
    const accLat = Number.isFinite(phys.accelLat) ? phys.accelLat : 0;
    const accelLean = THREE.MathUtils.clamp(-accFwd * 0.019, -0.20, 0.24);
    const accelHipZTarget = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(-accFwd * 0.0095 * massScale, -0.10, 0.10)
      : 0;

    const curYawRate = isAir ? (phys.airYawVel || 0) : (phys.yawRate || 0);
    const dYawRate = (curYawRate - this.prevYawRate) / Math.max(hdt, 0.008);
    this.prevYawRate = curYawRate;

    // Real Transition Centripetal G-Force + Air Apex Weightlessness float!
    const dvY = (phys.vel.y - this.prevVelY) / Math.max(hdt, 0.008);
    this.prevVelY = phys.vel.y;
    const centG = phys.centripetalG || 0;
    const gCompress = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(centG * 0.0115 + (phys.groundNormal.y < 0.92 ? dvY * 0.0038 : 0), -0.05, 0.19)
      : (isAir ? THREE.MathUtils.clamp(-0.045 * Math.exp(-Math.abs(phys.vel.y) * 0.35), -0.05, 0) : 0);

    const slipPullX = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp((phys.revertSlip || 0) * 0.16 + (phys.slipAngle || 0) * 0.11 - accLat * 0.006, -0.14, 0.14)
      : 0;
    const latTarget = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(-curYawRate * Math.min(spd3D, 9) * 0.0072 + slipPullX, -0.18, 0.18)
      : (isGrind ? THREE.MathUtils.clamp((phys.boardYaw || 0) * 0.05, -0.09, 0.09) : 0);
    const slipRollAdd = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(-(phys.revertSlip || 0) * 0.34 - (phys.slipAngle || 0) * 0.18, -0.34, 0.34)
      : 0;
    const targetBodyRoll = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? ((phys.rollAngle || 0) + slipRollAdd)
      : (isAir ? -curYawRate * 0.008 : 0);
    const targetTwist = THREE.MathUtils.clamp(-curYawRate * 0.055 - dYawRate * 0.0045 - (phys.revertSlip || 0) * 0.26, -0.45, 0.45);
    const airSpotPitch = isAir
      ? THREE.MathUtils.clamp(-phys.vel.y * 0.042, -0.14, 0.28)
      : (phys.groundNormal && phys.groundNormal.y < 0.94
        ? THREE.MathUtils.clamp(-(1 - phys.groundNormal.y) * (phys.vel.y >= 0 ? 0.52 : -0.30), -0.26, 0.20)
        : 0);
    const tgtHeadRoll = THREE.MathUtils.clamp(
      isAir ? (-curYawRate * 0.006) : (-curYawRate * 0.032 - (phys.carveLean || 0) * 0.12),
      -0.18,
      0.18
    );
    const airArmFloat = isAir ? THREE.MathUtils.clamp(0.08 - phys.vel.y * 0.018, -0.06, 0.16) : 0;
    const targetArmSway = THREE.MathUtils.clamp(-curYawRate * 0.068, -0.30, 0.30);

    // Substep impact/inertia springs at <= 1/120s so stiff athletic absorption (peak ~80ms, settle ~300ms) is rock-solid at 20-240 FPS!
    const sprSteps = Math.max(1, Math.ceil(hdt / 0.008333));
    const subDt = hdt / sprSteps;
    for (let i = 0; i < sprSteps; i++) {
      // Crisp BMX Streets athletic hip vertical impact spring (k=240, d=28 -> peak ~60ms, 95% settled ~230ms!)
      this.sprHipVy += ((-gCompress - this.sprHipY) * 240.0 - this.sprHipVy * 28.0) * subDt;
      this.sprHipY = THREE.MathUtils.clamp(this.sprHipY + this.sprHipVy * subDt, -0.11, 0.11);

      // Independent fore/aft rider center-of-mass inertia relative to bike/board
      this.sprHipZv += ((accelHipZTarget - this.sprHipZ) * 42.0 - this.sprHipZv * 7.2) * subDt;
      this.sprHipZ = THREE.MathUtils.clamp(this.sprHipZ + this.sprHipZv * subDt, -0.13, 0.13);

      // Lateral hip weight-shift inertia from cornering, crooked revert scrubs & grinds
      this.sprHipXv += ((latTarget - this.sprHipX) * 30.0 - this.sprHipXv * 5.2) * subDt;
      this.sprHipX = THREE.MathUtils.clamp(this.sprHipX + this.sprHipXv * subDt, -0.22, 0.22);

      // Snappy torso forward/back pitch shock absorb (k=195, d=24 -> fast ~230ms settle, subtle max 10 deg!)
      this.sprPitchV += ((accelLean - this.sprPitch) * 195.0 - this.sprPitchV * 24.0) * subDt;
      this.sprPitch = THREE.MathUtils.clamp(this.sprPitch + this.sprPitchV * subDt, -0.18, 0.16);

      // Torso side-to-side roll inertia
      this.sprRollV += ((targetBodyRoll - this.sprRoll) * 26.0 - this.sprRollV * 4.8) * subDt;
      this.sprRoll = THREE.MathUtils.clamp(this.sprRoll + this.sprRollV * subDt, -0.72, 0.72);

      // Shoulder/spine twist inertia behind carves, air spins & fast-spin landing follow-through
      this.sprTwistV += ((targetTwist - this.sprTwist) * 24.0 - this.sprTwistV * 4.4) * subDt;
      this.sprTwist = THREE.MathUtils.clamp(this.sprTwist + this.sprTwistV * subDt, -0.78, 0.78);

      // Crisp head pitch & roll inertia (active air spotting + subtle bump absorb without slow neck flop)
      const bumpPitch = THREE.MathUtils.clamp(-this.sprHipVy * 0.075, -0.12, 0.14);
      this.sprHeadPitchV += (((airSpotPitch + bumpPitch) - this.sprHeadPitch) * 100.0 - this.sprHeadPitchV * 15.0) * subDt;
      this.sprHeadPitch = THREE.MathUtils.clamp(this.sprHeadPitch + this.sprHeadPitchV * subDt, -0.26, 0.24);

      this.sprHeadRollV += ((tgtHeadRoll - this.sprHeadRoll) * 24.0 - this.sprHeadRollV * 4.8) * subDt;
      this.sprHeadRoll = THREE.MathUtils.clamp(this.sprHeadRoll + this.sprHeadRollV * subDt, -0.22, 0.22);

      // Crisp athletic arm bounce & sway
      this.sprArmDropV += ((airArmFloat - this.sprArmDrop) * 120.0 - this.sprArmDropV * 16.5) * subDt;
      this.sprArmDrop = THREE.MathUtils.clamp(this.sprArmDrop + this.sprArmDropV * subDt, -0.17, 0.24);

      this.sprArmSwayV += ((targetArmSway - this.sprArmSway) * 22.0 - this.sprArmSwayV * 4.2) * subDt;
      this.sprArmSway = THREE.MathUtils.clamp(this.sprArmSway + this.sprArmSwayV * subDt, -0.48, 0.48);
    }
  }

  update(dt, phys) {
    if (phys.mode && phys.mode !== this.mode) this.setMode(phys.mode);

    this.root.position.copy(phys.pos);

    // Gimbal-free 3D orthonormal basis from (smoothNormal, smoothRideFwd) -- zero flipping on 90 deg vert!
    _basisY.copy(phys.smoothNormal || _up).normalize();
    if (phys.smoothRideFwd && phys.smoothRideFwd.lengthSq() > 1e-6) {
      _basisZ.copy(phys.smoothRideFwd);
    } else {
      _basisZ.set(Math.sin(phys.yaw), 0, Math.cos(phys.yaw));
    }
    _basisZ.addScaledVector(_basisY, -_basisZ.dot(_basisY));
    if (_basisZ.lengthSq() < 1e-6) _basisZ.set(Math.sin(phys.yaw), 0, Math.cos(phys.yaw));
    _basisZ.normalize();
    _basisX.crossVectors(_basisY, _basisZ).normalize();
    _basisZ.crossVectors(_basisX, _basisY).normalize();
    _matBasis.makeBasis(_basisX, _basisY, _basisZ);
    this.slopeGroup.quaternion.setFromRotationMatrix(_matBasis);

    this._animTime += Math.min(dt, 0.04);
    this._stepBodySprings(dt, phys);
    this._updateSparks(dt, phys);

    // Off-board Drone Camera: hide character, bike & board completely for an unobstructed floating view!
    if (phys.state === 'DRONE') {
      this.boardPivot.visible = false;
      this.bmx.root.visible = false;
      this.charPivot.visible = false;
      return;
    }

    // Off-board Walking: hide bike/board, show character, and animate natural bipedal walking/jogging!
    if (phys.state === 'WALK') {
      this.boardPivot.visible = false;
      this.bmx.root.visible = false;
      this.charPivot.visible = this.riderVisiblePref;
      if (this.ready && this.charPivot.visible) {
        this._updateWalkPose(dt, phys);
        this._stepShirtCloth(dt, phys);
        this._stepPantsCloth(dt, phys);
        this._stepLongHairPhysics(dt, phys);
      }
      return;
    }

    // Back on board/bike: restore active ride visibility
    const isBike = this.mode !== 'SKATE' && this.mode !== 'SKATE3';
    this.boardPivot.visible = !isBike;
    this.bmx.root.visible = isBike;
    this.charPivot.visible = this.riderVisiblePref;

    if (isBike) {
      this.bmx.update(dt, phys);
      if (this.ready && this.charPivot.visible) {
        this._updateBmxPose(dt, phys);
        this._stepShirtCloth(dt, phys);
        this._stepPantsCloth(dt, phys);
        this._stepLongHairPhysics(dt, phys);
      }
      return;
    }

    // Direct order42/src/player/skate.ts board lift & grab tweaks!
    const trickDurVis = Math.max(0.25, phys.trickDuration || 0.40);
    const flippingVis = phys.state === 'AIR' && !phys.trickCaught && (Math.abs(phys.targetRoll || 0) > 0.4 || Math.abs(phys.targetYaw || 0) > 0.4 || Math.abs(phys.boardRollVel || 0) > 0.8 || Math.abs(phys.boardYawVel || 0) > 0.8);
    const flipArcVis = flippingVis ? Math.sin(Math.min(1, (phys.trickTimer || 0) / trickDurVis) * Math.PI) : 0;
    const grabLiftVis = (phys.grabAmt || 0) * 0.12;
    const manualLiftVis = phys.state === 'MANUAL' ? 0.035 : 0;
    const airLift = phys.state === 'AIR'
      ? (flipArcVis * 0.18 + grabLiftVis)
      : manualLiftVis;
    let manualAxleLift = 0;
    if (phys.state === 'MANUAL' || phys.state === 'GROUND') {
      const bp = -(phys.boardPitch || 0);
      const cp = Math.cos(bp);
      const sp = Math.sin(bp);
      const yBack = 0.027 * cp + 0.23 * sp;
      const yFront = 0.027 * cp - 0.23 * sp;
      manualAxleLift = Math.max(0, 0.027 - Math.min(yBack, yFront));
    }
    const sagLift = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? Math.max(0, phys.wheelSagY || 0) : 0;
    // Expressive grab board tweaks (adapted from order42 + full Skate 3 grab/special matrix!)
    const gAmtVis = phys.grabAmt || 0;
    const gTypeVis = phys.grabType || '';
    const fSignVis = phys.getFootSign ? phys.getFootSign() : (phys.isSwitch ? -1 : 1);
    const s3Tx = phys.s3GrabTweakX || 0;
    const s3Ty = phys.s3GrabTweakY || 0;
    let grabPitchAdd = 0, grabRollAdd = 0, grabYawAdd = 0;
    let boardOffX = 0, boardOffY = 0, boardOffZ = 0;
    if (gAmtVis > 0.01) {
      if (gTypeVis === 'CHRIST AIR') {
        // Hold board vertically directly inside the outstretched rear hand at shoulder height!
        boardOffX = 0.02 * fSignVis * gAmtVis;
        boardOffY = 1.42 * gAmtVis;
        boardOffZ = -0.76 * gAmtVis;
        grabRollAdd = 1.50 * fSignVis * gAmtVis;
        grabPitchAdd = 0.14 * gAmtVis;
      } else if (gTypeVis === 'SUPERMAN') {
        // Board held cleanly in front of outstretched hands while body flies horizontally behind!
        boardOffY = 0.68 * gAmtVis;
        boardOffZ = 0.96 * gAmtVis;
        grabPitchAdd = -0.24 * gAmtVis;
      } else if (gTypeVis === 'HANDPLANT') {
        // Board held cleanly at feet/top-hand height (~1.38m) while skater is inverted over coping!
        boardOffY = 1.38 * gAmtVis;
        boardOffZ = 0.06 * gAmtVis;
        grabRollAdd = 0.22 * (phys.s3HandplantSide || 1) * gAmtVis;
        grabPitchAdd = 0.14 * gAmtVis;
      } else if (gTypeVis === 'ROCKET AIR') {
        grabPitchAdd = -0.78 * gAmtVis;
        boardOffY = 0.14 * gAmtVis;
      } else if (gTypeVis === 'METHOD' || gTypeVis === 'METHOD AIR') {
        grabRollAdd = 0.62 * fSignVis * gAmtVis;
        grabPitchAdd = -0.26 * gAmtVis;
        grabYawAdd = 0.28 * fSignVis * gAmtVis;
      } else if (gTypeVis === 'JAPAN AIR') {
        grabRollAdd = -0.72 * fSignVis * gAmtVis;
        grabPitchAdd = -0.22 * gAmtVis;
      } else if (gTypeVis === 'STIFFY' || gTypeVis === 'NOSEBONE') {
        grabPitchAdd = -0.56 * gAmtVis;
        boardOffZ = 0.14 * gAmtVis;
      } else if (gTypeVis === 'BENIHANA') {
        grabPitchAdd = 0.52 * gAmtVis;
        grabYawAdd = -0.35 * fSignVis * gAmtVis;
      } else if (gTypeVis === 'AIRWALK') {
        boardOffY = 0.44 * gAmtVis;
        grabPitchAdd = -0.32 * gAmtVis;
        grabRollAdd = s3Tx * 0.22 * gAmtVis;
      } else if (gTypeVis === 'TAILWALK') {
        boardOffY = 0.44 * gAmtVis;
        grabPitchAdd = 0.32 * gAmtVis;
        grabRollAdd = s3Tx * 0.22 * gAmtVis;
      } else if (gTypeVis === 'NOSEGRAB' || gTypeVis === 'CRAIL GRAB') {
        grabPitchAdd = (-0.44 - s3Ty * 0.18) * gAmtVis;
        grabRollAdd = s3Tx * 0.25 * gAmtVis;
      } else if (gTypeVis === 'TAILGRAB' || gTypeVis === 'SEATBELT GRAB') {
        grabPitchAdd = (0.44 - s3Ty * 0.18) * gAmtVis;
        grabRollAdd = s3Tx * 0.25 * gAmtVis;
      } else if (gTypeVis === 'INDY GRAB' || gTypeVis === 'MUTE GRAB' || gTypeVis === 'WEDDLE GRAB' || gTypeVis === 'LIEN AIR' || gTypeVis === 'INDY POKE') {
        grabRollAdd = (-0.28 * fSignVis + s3Tx * 0.26) * gAmtVis;
        grabPitchAdd = (-0.08 - s3Ty * 0.24) * gAmtVis;
      } else if (gTypeVis === 'COFFIN' || gTypeVis === 'DOUBLE GRAB') {
        grabPitchAdd = 0;
      } else {
        grabRollAdd = (0.30 * fSignVis + s3Tx * 0.26) * gAmtVis;
        grabPitchAdd = (-0.14 - s3Ty * 0.24) * gAmtVis;
      }
    }
    this.boardPivot.position.set(boardOffX, airLift + manualAxleLift + sagLift + boardOffY, boardOffZ);
    const carveRoll = phys.state === 'GROUND' ? (phys.rollAngle || 0) * 0.62 : 0;
    const slideYaw = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? -(phys.slipAngle || 0) * 0.42 : 0;
    this.boardPivot.rotation.order = 'YXZ';
    this.boardPivot.rotation.set(-(phys.boardPitch + grabPitchAdd), phys.boardYaw + slideYaw + grabYawAdd, phys.boardRoll + carveRoll + grabRollAdd);

    // Skate 3 Body Flip (Frontflip / Backflip / Miracle Whip): rotate entire slopeGroup around COM!
    const s3FlipAng = phys.s3BodyFlipAngle || 0;
    if (Math.abs(s3FlipAng) > 0.001) {
      _qRot.setFromAxisAngle(_axisX, s3FlipAng);
      this.slopeGroup.quaternion.multiply(_qRot);
    }

    // Articulate skateboard urethane wheels (synced to live independent front/rear wheel angular momentum!) & truck carve lean
    const hdt = Math.min(dt, 0.04);
    const signedSpd = phys.signedSpeed !== undefined ? phys.signedSpeed : phys.vel.length();
    const hasSplitSkW = Number.isFinite(phys.frontWheelAngle) && Number.isFinite(phys.rearWheelAngle)
      && (Math.abs(phys.frontWheelAngle) > 1e-6 || Math.abs(phys.rearWheelAngle) > 1e-6 || Math.abs(phys.frontWheelOmega || 0) > 1e-4);
    if (!hasSplitSkW) {
      const dSkWheel = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? (signedSpd / 0.027) * hdt : (signedSpd / 0.027) * hdt * 0.45;
      this.skateWheelAngle += dSkWheel;
    }
    for (let i = 0; i < this.skateWheels.length; i++) {
      const w = this.skateWheels[i];
      const angW = hasSplitSkW ? (i < 2 ? phys.rearWheelAngle : phys.frontWheelAngle) : this.skateWheelAngle;
      _qRot.setFromAxisAngle(w.axis, angW);
      w.mesh.quaternion.copy(w.baseQuat).multiply(_qRot);
    }
    const truckTilt = THREE.MathUtils.clamp((phys.carveLean || 0) * 0.16, -0.22, 0.22);
    for (let i = 0; i < this.skateTrucks.length; i++) {
      const tr = this.skateTrucks[i];
      _qRot.setFromAxisAngle(tr.axis, truckTilt);
      tr.mesh.quaternion.copy(tr.baseQuat).multiply(_qRot);
    }

    if (this.ready && this.charPivot.visible) {
      this._updateSkatePose(dt, phys);
      this._stepShirtCloth(dt, phys);
      this._stepPantsCloth(dt, phys);
      this._stepLongHairPhysics(dt, phys);
    }
  }

  // ============================================================================
  // REALISTIC SKATEBOARD ANIMATION (SQUARE SHOULDERS, TRUE PUSH & 4-PHASE OLLIE)
  // ============================================================================
  _updateSkatePose(dt, phys) {
    this._resetBonesFast();

    const B = this.bones;
    const hdt = Math.min(dt, 0.04);
    const tNow = this._animTime;
    const spd = phys.vel.length();

    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const pushing = phys.pushPhase > 0.001;
    const bailing = (phys.bailTimer || 0) > 0;
    // Respect Regular, Goofy, AND Switch accurately via phys.getFootSign()!
    const footSign = phys.getFootSign ? phys.getFootSign() : (phys.isSwitch ? -1 : 1);
    const sw = footSign < 0; // false = Left foot front (Regular / Switch-Goofy), true = Right foot front (Goofy / Switch-Regular)
    const stSign = sw ? 1 : -1;

    const breath = Math.sin(tNow * 2.2) * 0.011;
    const cruiseBob = !isAir && spd > 0.4
      ? (Math.sin(tNow * 6.4) * 0.011 + Math.sin(tNow * 11.2) * 0.005) * Math.min(1.2, spd / 3.5)
      : Math.sin(tNow * 2.9) * 0.006;

    const isMongo = pushing && Boolean(phys.isMongoPush);
    const pushEnv = pushing ? Math.sin(phys.pushPhase * Math.PI) : 0;
    const pushStroke = pushing
      ? Math.sin(THREE.MathUtils.clamp((phys.pushPhase - 0.16) / 0.56, 0, 1) * Math.PI)
      : 0;
    // Real Mixamo skateboarding push mocap (auto-scaled to rider height & mirrored for Regular/Goofy/Mongo!)
    const useMocapPush = pushing && !bailing && !isAir && !isGrind && sampleSkatePushMocap(phys.pushPhase, _mocapPush);
    const mcW = useMocapPush
      ? smoothStep(0.0, 0.10, phys.pushPhase) * (1.0 - smoothStep(0.88, 1.0, phys.pushPhase))
      : 0;
    const mcLeftPushes = isMongo ? !sw : sw;
    const mcMir = mcLeftPushes ? 1 : -1;
    const mcSwap = !mcLeftPushes;
    const mcLegLen = Math.max(0.65, (this.legL1 || 0.39) + (this.legL2 || 0.39));
    const mcArmLen = Math.max(0.42, (this.armL1 || 0.27) + (this.armL2 || 0.25));
    // Open hips & chest forward toward travel direction during push; clean ~80 deg sideways stance when riding (order42 style!)
    const pushTargetYaw = isMongo ? (stSign * 0.30) : (stSign * 0.16);
    let targetStanceYaw = THREE.MathUtils.lerp(stSign * 1.48, pushTargetYaw, pushEnv)
      + (isGrind ? phys.boardYaw * 0.52 : (isAir ? (phys.skateAirYaw || 0) * 0.35 : 0))
      + this.sprTwist * 0.45;
    if (mcW > 0.001) {
      const mcYaw = _mocapPush.hipYaw * mcMir;
      targetStanceYaw = THREE.MathUtils.lerp(targetStanceYaw, mcYaw + this.sprTwist * 0.35, mcW);
    }

    const trickT = isAir ? Math.min(1, phys.trickTimer / Math.max(0.24, phys.trickDuration)) : 0;
    const airApex = isAir ? Math.sin(Math.min(1, phys.airTime / 0.52) * Math.PI) : 0;
    const popSnap = isAir && trickT < 0.18 ? Math.sin((trickT / 0.18) * Math.PI) : 0;
    // Direct port of order42/src/player/skate.ts L1887-1922 posture & hipDrop!
    const rampPump = !isAir && !isGrind ? THREE.MathUtils.clamp((1 - (phys.groundNormal?.y ?? 1)) * 0.16, 0, 0.10) : 0;
    const pumpDip = (phys.state === 'GROUND' && phys.groundNormal.y < 0.94 && phys.pumpBoost > 0.05) ? phys.pumpBoost * 0.10 : 0;
    const airKneeTuck = isAir ? THREE.MathUtils.clamp(0.14 + Math.max(0, 1 - Math.abs(phys.vel.y) / 6.5) * 0.10, 0.10, 0.24) : 0;

    const bodyPump = phys.bodyPumpPos || 0;
    const baseSquat = (0.095 + Math.min(0.036, spd * 0.004) + cruiseBob + pumpDip + rampPump) * (1.0 - pushEnv * 0.34);
    const pushSquat = pushing
      ? (isMongo ? (pushEnv * 0.025 + pushStroke * 0.050) : (pushEnv * 0.012 + pushStroke * 0.038))
      : 0;
    const isFlippingNow = isAir && !phys.trickCaught && (Math.abs(phys.targetRoll || 0) > 0.4 || Math.abs(phys.targetYaw || 0) > 0.4 || Math.abs(phys.boardRollVel || 0) > 0.8 || Math.abs(phys.boardYawVel || 0) > 0.8);
    // Skater XL athletic knee tuck on Ollies, Flips & Grinds (deep springy knees, zero locked straight legs!)
    let targetHipDrop = THREE.MathUtils.clamp(
      baseSquat
      + phys.crouchAmt * 0.26
      - bodyPump * (bodyPump < 0 ? 0.18 : 0.06)
      + pushSquat
      + (isGrind ? 0.14 : 0)
      + (isManual ? 0.10 : 0)
      + phys.grabAmt * 0.08
      + (bailing ? 0.24 : 0)
      - popSnap * 0.05
      + airKneeTuck * (isFlippingNow ? 0.82 : 0.88)
      - (isFlippingNow ? 0.02 : 0),
      0.03,
      0.36
    );
    if (mcW > 0.001) {
      const mcDrop = THREE.MathUtils.clamp(0.125 + _mocapPush.hip[1] * mcLegLen, 0.095, 0.28);
      targetHipDrop = THREE.MathUtils.lerp(targetHipDrop, mcDrop + phys.crouchAmt * 0.14, mcW);
    }

    const manBalShift = isManual ? (phys.manualBalance || 0) * (phys.manualType === 'MANUAL' ? -0.07 : 0.07) : 0;
    const grindPitchShift = isGrind ? THREE.MathUtils.clamp(-(phys.boardPitch || 0) * 0.32, -0.14, 0.14) : 0;
    // Regular Push shifts weight FORWARD over front bolts (+0.14m); Mongo Push shifts weight BACK over rear bolts (-0.15m)!
    const mongoRecenter = isMongo ? smoothStep(0.76, 1.0, phys.pushPhase) * 0.085 : 0;
    const pushShiftZ = pushing
      ? (isMongo ? (-pushEnv * 0.155 + mongoRecenter) : (pushEnv * 0.14))
      : 0;
    const pushShiftX = pushing
      ? (isMongo ? (stSign * 0.045 * pushEnv) : (-stSign * 0.042 * pushEnv))
      : 0;
    let targetShiftZ = (isManual
      ? ((phys.manualType === 'MANUAL' ? -0.13 : 0.13) + manBalShift)
      : (pushing ? pushShiftZ : grindPitchShift)) + this.sprHipZ * 0.85;
    const grindBalShiftX = isGrind ? THREE.MathUtils.clamp((phys.grindBalance || 0) * 0.08, -0.09, 0.09) : 0;
    let targetShiftX = (isGrind ? grindBalShiftX + Math.sin(tNow * 5.2) * 0.015 : (isManual ? Math.sin(tNow * 4.8) * 0.018 : pushShiftX)) + this.sprHipX;
    if (mcW > 0.001) {
      const mcHipX = _mocapPush.hip[0] * mcLegLen * mcMir;
      const mcHipZ = _mocapPush.hip[2] * mcLegLen + (isMongo ? -0.26 : 0);
      targetShiftX = THREE.MathUtils.lerp(targetShiftX, mcHipX + this.sprHipX * 0.5, mcW);
      targetShiftZ = THREE.MathUtils.lerp(targetShiftZ, mcHipZ + this.sprHipZ * 0.5, mcW);
    }

    // Exact order42 upright athletic torso pitch (0.13 + crouch*0.28 — clean relaxed posture, NOT hunched!)
    const pushPitchAdd = pushing
      ? (isMongo ? (pushEnv * 0.05 + pushStroke * 0.08) : (-pushEnv * 0.03 + pushStroke * 0.06))
      : 0;
    let targetTorsoPitch = THREE.MathUtils.clamp(
      0.22
      + phys.crouchAmt * 0.28
      + rampPump * 0.55
      - bodyPump * (bodyPump < 0 ? 0.18 : 0.07)
      + pushPitchAdd
      + (isGrind ? 0.16 : 0)
      + (isManual ? 0.10 : 0)
      + phys.grabAmt * 0.30
      + (bailing ? 0.38 : 0)
      - popSnap * 0.06
      + airKneeTuck * 0.52
      + Math.sin(tNow * 3.1) * 0.015,
      0.06,
      0.72
    );
    // Lateral torso lean for Manuals, Grinds & Carves (matching order42/src/player/skate.ts!)
    const manualRollLean = isManual ? (phys.manualType === 'MANUAL' ? 0.16 : -0.16) * -stSign : 0;
    const grindPinchRoll = isGrind ? THREE.MathUtils.clamp((phys.grindBalance || 0) * 0.22 - (phys.boardPitch || 0) * 0.45 * -stSign, -0.28, 0.28) : 0;
    const bailRollAdd = bailing ? (phys.bailDir || 1) * 0.65 : 0;
    const pushRollAdd = pushing ? (isMongo ? (stSign * 0.09 * pushEnv) : (-stSign * 0.05 * pushEnv)) : 0;
    let targetTorsoRoll = this.sprRoll * 0.82 + manualRollLean + grindPinchRoll + bailRollAdd + pushRollAdd + Math.sin(tNow * 3.7) * 0.020 * (isGrind || isManual ? 2.0 : 1.0);
    if (mcW > 0.001) {
      const mcPitch = THREE.MathUtils.clamp(_mocapPush.torsoPitch + 0.19, 0.18, 0.58);
      const mcRoll = THREE.MathUtils.clamp(_mocapPush.torsoRoll * mcMir, -0.32, 0.32);
      targetTorsoPitch = THREE.MathUtils.lerp(targetTorsoPitch, mcPitch, mcW);
      targetTorsoRoll = THREE.MathUtils.lerp(targetTorsoRoll, mcRoll + this.sprRoll * 0.45, mcW);
    }

    const deckY = 0.080 + this.ankleToSole;
    // Both feet pivot cleanly forward during push (Regular: front stays forward over nose; Mongo: back stays forward over rear!)
    let frontFootYaw = pushing
      ? THREE.MathUtils.lerp(stSign * 1.08, isMongo ? (-stSign * 0.05) : (stSign * 0.10), pushEnv)
      : stSign * 1.08;
    let backFootYaw = pushing
      ? THREE.MathUtils.lerp(stSign * 1.48, isMongo ? (stSign * 0.20) : (stSign * 0.06), pushEnv)
      : stSign * 1.48;
    const fsx = (phys.footStickFront && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickFront.x, -1, 1) * 0.024 : 0;
    const fsy = (phys.footStickFront && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickFront.y, -1, 1) * 0.045 : 0;
    const bsx = (phys.footStickBack && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickBack.x, -1, 1) * 0.024 : 0;
    const bsy = (phys.footStickBack && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickBack.y, -1, 1) * 0.038 : 0;
    const frontAnkleX = -Math.sin(frontFootYaw) * 0.062 - fsx;
    const frontAnkleZ = 0.175 - Math.cos(frontFootYaw) * 0.062 + fsy;
    const backAnkleX = -Math.sin(backFootYaw) * 0.062 - bsx;
    const backAnkleZ = -0.225 - Math.cos(backFootYaw) * 0.062 + bsy;
    _skTgtFront.set(frontAnkleX, deckY, frontAnkleZ);
    _skTgtBack.set(backAnkleX, deckY + 0.002, backAnkleZ);
    let tgtAnkleFront = (phys.carveLean || 0) * 0.08;
    let tgtAnkleBack = -(phys.carveLean || 0) * 0.06;
    let feetInBoardSpace = !bailing;
    let pushStrideNorm = 0; // +1 = pushing foot forward, -1 = pushing foot driven back behind hip (drives contralateral arm swing!)

    const s3HippyY = phys.s3HippyJumpY || 0;
    const s3Coffin = Boolean(phys.s3Coffin);
    const s3Christ = Boolean(phys.s3ChristAir);
    const s3Superman = Boolean(phys.s3Superman);
    const s3Handplant = Boolean(phys.s3Handplant);
    const s3Airwalk = Boolean(phys.s3Airwalk);
    const s3NoFoot = Boolean(phys.s3NoFootAir);
    const s3OneFoot = phys.s3OneFoot || 0;
    const s3Footplant = phys.s3Footplant || 0;
    const s3Dark = Boolean(phys.s3DarkCatch);

    if (bailing) {
      feetInBoardSpace = false;
      _skTgtFront.set(0.22, deckY + 0.18, 0.24);
      _skTgtBack.set(-0.22, deckY + 0.12, -0.20);
      tgtAnkleFront = 0.22;
      tgtAnkleBack = -0.22;
    } else if (s3HippyY > 0.01) {
      // SKATE 3 HIPPY JUMP: Skater leaps cleanly off the rolling board!
      feetInBoardSpace = false;
      const tuck = Math.min(0.24, s3HippyY * 0.42);
      _skTgtFront.set(frontAnkleX, deckY + s3HippyY + tuck, frontAnkleZ + 0.04);
      _skTgtBack.set(backAnkleX, deckY + s3HippyY + tuck * 0.9, backAnkleZ - 0.04);
      tgtAnkleFront = 0.18;
      tgtAnkleBack = -0.14;
    } else if (s3Coffin) {
      // SKATE 3 COFFIN: Lying flat on back ON TOP of the deck, legs extended cleanly over nose!
      feetInBoardSpace = false;
      _skTgtFront.set(-0.08, deckY + 0.14, 0.58);
      _skTgtBack.set(0.08, deckY + 0.14, 0.52);
      tgtAnkleFront = -0.40;
      tgtAnkleBack = -0.40;
    } else if (s3Christ) {
      // SKATE 3 CHRIST AIR / MIRACLE WHIP: Body stretched vertical, feet together below hips!
      feetInBoardSpace = false;
      _skTgtFront.set(-0.07, deckY + 0.10, 0.05);
      _skTgtBack.set(0.07, deckY + 0.06, -0.05);
      tgtAnkleFront = -0.25;
      tgtAnkleBack = -0.25;
    } else if (s3Superman) {
      // SKATE 3 SUPERMAN: Legs kicked straight back horizontally behind the board!
      feetInBoardSpace = false;
      _skTgtFront.set(-0.11, deckY + 0.62, -0.95);
      _skTgtBack.set(0.11, deckY + 0.58, -0.98);
      tgtAnkleFront = -0.55;
      tgtAnkleBack = -0.55;
    } else if (s3Handplant) {
      // SKATE 3 HANDPLANT: Inverted over coping with feet cleanly planted on the overhead board!
      feetInBoardSpace = false;
      const kickF = s3NoFoot || s3OneFoot > 0 ? 0.26 : 0;
      const kickB = s3NoFoot || s3OneFoot < 0 ? 0.26 : 0;
      _skTgtFront.set(frontAnkleX + kickF * stSign, 1.38 + kickF * 0.16, frontAnkleZ + 0.06);
      _skTgtBack.set(backAnkleX - kickB * stSign, 1.36 + kickB * 0.16, backAnkleZ + 0.06);
    } else if (s3Footplant > 0.05 && isAir) {
      // SKATE 3 BONELESS / FASTPLANT / NO-COMPLY: Stepping foot drops & kicks off ground!
      feetInBoardSpace = false;
      const sideX = (phys.s3FootplantSide || 1) * 0.24;
      _skTgtFront.set(frontAnkleX + sideX * s3Footplant, deckY - 0.14 * s3Footplant, frontAnkleZ + 0.10 * s3Footplant);
      _skTgtBack.set(backAnkleX, deckY + 0.14, backAnkleZ);
    } else if (pushing) {
      feetInBoardSpace = false;
      const p = phys.pushPhase;
      const hSc = this.heightScale || 1.0;
      if (mcW > 0.001) {
        // ---- REAL MIXAMO MOCAP SKATEBOARD PUSH (Regular, Goofy, Switch & Mongo!) ----
        const rawPfX = _mocapPush.pushFoot[0] * mcLegLen * mcMir;
        const rawPfZ = _mocapPush.pushFoot[2] * mcLegLen;
        // Keep forward swing skimming low above the concrete (avoid high marching knee!) while keeping natural rear kick-back lift
        const fwdSkimScale = rawPfZ > 0.02 ? 0.48 : 0.82;
        const pfY = this.ankleToSole + _mocapPush.pushFoot[1] * mcLegLen * fwdSkimScale;
        const plantYawMc = _mocapPush.plantFootYaw * mcMir;
        const pushYawMc = _mocapPush.pushFootYaw * mcMir;
        if (!isMongo) {
          const pfX = rawPfX;
          const pfZ = rawPfZ;
          _skTgtBack.set(
            THREE.MathUtils.lerp(backAnkleX, pfX, mcW),
            THREE.MathUtils.lerp(deckY + 0.002, pfY, mcW),
            THREE.MathUtils.lerp(backAnkleZ, pfZ, mcW)
          );
          tgtAnkleBack = _mocapPush.pushAnklePitch * mcW;
          _skTgtFront.set(-stSign * 0.010 * mcW, deckY, THREE.MathUtils.lerp(frontAnkleZ, 0.175, mcW));
          tgtAnkleFront = 0.04 * pushStroke;
          frontFootYaw = THREE.MathUtils.lerp(stSign * 1.08, plantYawMc, mcW);
          backFootYaw = THREE.MathUtils.lerp(stSign * 1.48, pushYawMc, mcW);
          pushStrideNorm = THREE.MathUtils.clamp((pfZ + 0.02) / (0.42 * hSc), -1, 1);
        } else {
          // Mongo Push: shift mocap stride cleanly back onto rear-foot anchor (-0.26m) & step smoothly off/onto front bolts (+0.175m)!
          const mongoPhaseW = smoothStep(0.0, 0.22, p) * (1.0 - smoothStep(0.74, 1.0, p));
          const pfX = rawPfX * 0.92;
          const pfZ = THREE.MathUtils.clamp(rawPfZ - 0.22, -0.30 * hSc, 0.32 * hSc);
          _skTgtFront.set(
            THREE.MathUtils.lerp(frontAnkleX, pfX, mongoPhaseW),
            THREE.MathUtils.lerp(deckY, pfY, mongoPhaseW),
            THREE.MathUtils.lerp(frontAnkleZ, pfZ, mongoPhaseW)
          );
          tgtAnkleFront = _mocapPush.pushAnklePitch * mongoPhaseW;
          _skTgtBack.set(stSign * 0.010 * mcW, deckY + 0.002, THREE.MathUtils.lerp(backAnkleZ, -0.205, mcW));
          tgtAnkleBack = 0.06 * pushStroke;
          backFootYaw = THREE.MathUtils.lerp(stSign * 1.48, plantYawMc, mcW);
          frontFootYaw = THREE.MathUtils.lerp(stSign * 1.08, pushYawMc, mongoPhaseW);
          pushStrideNorm = THREE.MathUtils.clamp((pfZ - 0.02) / (0.34 * hSc), -1, 1);
        }
      } else if (!isMongo) {
        // ---- AUTHENTIC 4-PHASE REGULAR PUSH (Front foot planted on nose bolts, Back foot pushes beside deck!) ----
        const pushSideX = stSign * 0.25 * hSc; // Right side (-X) for Regular, Left side (+X) for Goofy -> ZERO leg crossing!
        const pushFwdZ = 0.34 * hSc;
        const pushBackZ = -0.37 * hSc;
        let px = backAnkleX;
        let py = deckY + 0.002;
        let pz = backAnkleZ;
        let pAnk = 0;
        if (p < 0.22) {
          // Phase 1: Lift off tail & swing cleanly forward beside front truck
          const u = smoothStep(0.0, 0.22, p);
          px = THREE.MathUtils.lerp(backAnkleX, pushSideX, u);
          pz = THREE.MathUtils.lerp(backAnkleZ, pushFwdZ, u);
          py = THREE.MathUtils.lerp(deckY + 0.01, this.ankleToSole + 0.006, u) + Math.sin(u * Math.PI) * 0.055;
          pAnk = u * 0.16;
        } else if (p < 0.58) {
          // Phase 2: Solid sole plant on concrete & full rear hip-extension drive stroke!
          const u = (p - 0.22) / 0.36;
          px = pushSideX * (1.0 + Math.sin(u * Math.PI) * 0.06);
          pz = THREE.MathUtils.lerp(pushFwdZ, pushBackZ, u);
          py = this.ankleToSole + 0.002 + smoothStep(0.74, 1.0, u) * 0.024;
          pAnk = THREE.MathUtils.lerp(0.10, -0.30, smoothStep(0.15, 0.95, u));
        } else if (p < 0.78) {
          // Phase 3: Crisp toe-off lift behind tail & recovery knee flex
          const u = smoothStep(0.58, 0.78, p);
          px = THREE.MathUtils.lerp(pushSideX, pushSideX * 0.84, u);
          pz = THREE.MathUtils.lerp(pushBackZ, -0.28 * hSc, u);
          py = THREE.MathUtils.lerp(this.ankleToSole + 0.026, deckY + 0.088, u);
          pAnk = THREE.MathUtils.lerp(-0.28, 0.04, u);
        } else {
          // Phase 4: Fluid 1-step return directly onto rear bolts/tail
          const u = smoothStep(0.78, 1.0, p);
          px = THREE.MathUtils.lerp(pushSideX * 0.84, backAnkleX, u);
          pz = THREE.MathUtils.lerp(-0.28 * hSc, backAnkleZ, u);
          py = THREE.MathUtils.lerp(deckY + 0.088, deckY + 0.002, u);
          pAnk = THREE.MathUtils.lerp(0.04, 0, u);
        }
        _skTgtBack.set(px, py, pz);
        tgtAnkleBack = pAnk;
        // Front foot planted straight over front bolts bearing 100% weight!
        _skTgtFront.set(-stSign * 0.015 * pushEnv, deckY, THREE.MathUtils.lerp(frontAnkleZ, 0.165, pushEnv));
        tgtAnkleFront = 0.04 * pushStroke;
        pushStrideNorm = THREE.MathUtils.clamp((pz + 0.02) / (0.36 * hSc), -1, 1);
      } else {
        // ---- AUTHENTIC 4-PHASE MONGO PUSH (Back foot planted on rear bolts, Front foot pushes on heel-side!) ----
        const mongoSideX = -stSign * 0.25 * hSc; // Left heel-side (+X) for Regular, Right (-X) for Goofy -> anatomical hip alignment!
        const mongoFwdZ = 0.37 * hSc;
        const mongoBackZ = -0.28 * hSc;
        let px = frontAnkleX;
        let py = deckY;
        let pz = frontAnkleZ;
        let pAnk = 0;
        if (p < 0.20) {
          // Phase 1: Step front foot off nose & reach far forward beside front truck
          const u = smoothStep(0.0, 0.20, p);
          px = THREE.MathUtils.lerp(frontAnkleX, mongoSideX, u);
          pz = THREE.MathUtils.lerp(frontAnkleZ, mongoFwdZ, u);
          py = THREE.MathUtils.lerp(deckY + 0.01, this.ankleToSole + 0.006, u) + Math.sin(u * Math.PI) * 0.045;
          pAnk = u * 0.18;
        } else if (p < 0.56) {
          // Phase 2: Heel-side asphalt strike & drive backward past front truck!
          const u = (p - 0.20) / 0.36;
          px = mongoSideX * (1.0 + Math.sin(u * Math.PI) * 0.08);
          pz = THREE.MathUtils.lerp(mongoFwdZ, mongoBackZ, u);
          py = this.ankleToSole + 0.002 + smoothStep(0.74, 1.0, u) * 0.024;
          pAnk = THREE.MathUtils.lerp(0.12, -0.28, smoothStep(0.15, 0.95, u));
        } else if (p < 0.78) {
          // Phase 3: Lift off ground & swing front foot back forward toward nose
          const u = smoothStep(0.56, 0.78, p);
          px = THREE.MathUtils.lerp(mongoSideX, mongoSideX * 0.80, u);
          pz = THREE.MathUtils.lerp(mongoBackZ, 0.10 * hSc, u);
          py = THREE.MathUtils.lerp(this.ankleToSole + 0.026, deckY + 0.092, u);
          pAnk = THREE.MathUtils.lerp(-0.24, 0.08, u);
        } else {
          // Phase 4: Step back onto front bolts (2-step mongo recovery!)
          const u = smoothStep(0.78, 1.0, p);
          px = THREE.MathUtils.lerp(mongoSideX * 0.80, frontAnkleX, u);
          pz = THREE.MathUtils.lerp(0.10 * hSc, frontAnkleZ, u);
          py = THREE.MathUtils.lerp(deckY + 0.092, deckY, u);
          pAnk = THREE.MathUtils.lerp(0.08, 0, u);
        }
        _skTgtFront.set(px, py, pz);
        tgtAnkleFront = pAnk;
        // Back foot stays firmly anchored on rear bolts bearing full weight!
        _skTgtBack.set(stSign * 0.015 * pushEnv, deckY + 0.002, THREE.MathUtils.lerp(backAnkleZ, -0.195, pushEnv));
        tgtAnkleBack = 0.08 * pushStroke;
        pushStrideNorm = THREE.MathUtils.clamp((pz - 0.05) / (0.33 * hSc), -1, 1);
      }
    } else if (isAir) {
      const isNollie = Boolean(phys.xlIsNollie);
      const isFlip = !phys.trickCaught && (Math.abs(phys.targetRoll) > 0.5 || Math.abs(phys.boardRollVel || 0) > 1.0);
      const isShuv = !phys.trickCaught && (Math.abs(phys.skateShuvSteps || 0) > 0 || Math.abs(phys.targetYaw) > 0.5);
      // Lock feet IMMEDIATELY onto boardPivot bolts once caught OR on boned straight Ollies/Nollies!
      // On L3 / R3 single-foot catch, the catching foot stomps onto the bolts first while the trailing foot settles right behind!
      if ((phys.trickCaught && phys.airTime > 0.10) || (!isFlip && !isShuv && trickT > 0.28)) {
        if (s3Airwalk) {
          // SKATE 3 AIRWALK / TAILWALK: Dynamic scissor-kick off the board!
          feetInBoardSpace = false;
          _skTgtFront.set(frontAnkleX - stSign * 0.22, deckY + 0.26, frontAnkleZ + 0.28);
          _skTgtBack.set(backAnkleX + stSign * 0.24, deckY + 0.10, backAnkleZ - 0.26);
          tgtAnkleFront = 0.35;
          tgtAnkleBack = -0.40;
        } else if (s3NoFoot) {
          // SKATE 3 NO-FOOT AIR: Both feet kicked wide off the deck!
          feetInBoardSpace = false;
          _skTgtFront.set(frontAnkleX - stSign * 0.26, deckY + 0.32, frontAnkleZ + 0.10);
          _skTgtBack.set(backAnkleX - stSign * 0.26, deckY + 0.32, backAnkleZ - 0.10);
        } else if (s3OneFoot !== 0) {
          // SKATE 3 ONE-FOOT AIR / ONE-FOOT GRAB: Front or back foot kicked out clearly!
          feetInBoardSpace = false;
          const bY = (this.boardPivot.position.y || 0) + deckY;
          if (s3OneFoot > 0) {
            _skTgtFront.set(frontAnkleX - stSign * 0.26, bY + 0.24, frontAnkleZ + 0.20);
            _skTgtBack.set(backAnkleX, bY, backAnkleZ);
          } else {
            _skTgtFront.set(frontAnkleX, bY, frontAnkleZ);
            _skTgtBack.set(backAnkleX - stSign * 0.26, bY + 0.24, backAnkleZ - 0.20);
          }
        } else {
          feetInBoardSpace = true;
          const stompFlex = phys.grabAmt * 0.04 + (s3Dark ? 0.025 : 0);
          const catchLag = (phys.skateCatchTimer > 0 && phys.skateCatchTimer < 0.16)
            ? (1.0 - smoothStep(0.02, 0.14, phys.skateCatchTimer))
            : 0;
          const frontLagY = (phys.catchFoot === 'BACK') ? (catchLag * 0.095) : 0;
          const backLagY = (phys.catchFoot === 'FRONT') ? (catchLag * 0.095) : 0;
          const darkSpread = s3Dark ? 0.065 : 0;
          _skTgtFront.set(frontAnkleX, deckY + stompFlex + frontLagY, frontAnkleZ + darkSpread);
          _skTgtBack.set(backAnkleX, deckY + stompFlex + backLagY, backAnkleZ - darkSpread);
          tgtAnkleFront = -0.05 + frontLagY * 1.4;
          tgtAnkleBack = -0.05 + backLagY * 1.4;
        }
      } else {
        feetInBoardSpace = false;
        // Authentic 10-frame Skater XL Ollie/Nollie + Nuanced Flick Direction/Intensity + Variable-Depth Shuvit Scoop:
        //   - Diagonal-forward flick (skateFlickDirY > 0) extends front foot further past the nose (boned ninja-kick!)
        //   - Harder flick (skateFlickIntensity) sharpens kick reach & ankle snap
        //   - Deeper Shuvit scoop (skateScoopDepth) sweeps back foot noticeably further!
        const flickDir = phys.skateFlipDir ? (-phys.skateFlipDir * footSign) : Math.sign(phys.targetRoll || phys.boardRollVel || 1);
        const shuvDir = phys.skateShuvSteps ? (Math.sign(phys.skateShuvSteps) * footSign) : Math.sign(phys.targetYaw || -1);
        const flickFwdDiag = THREE.MathUtils.clamp(phys.skateFlickDirY || 0, -0.45, 1.0);
        const flickInt = THREE.MathUtils.clamp(phys.skateFlickIntensity || 1.0, 0.60, 1.55);
        const scoopScale = THREE.MathUtils.clamp(phys.skateScoopDepth || 1.0, 0.55, 1.65);
        // Tight, realistic order42/Skater XL air foot heights (feet stay close over the rising board — never 35 cm floating gap!)
        const flickPeak = isFlip ? Math.sin(smoothStep(0.06, 0.56, trickT) * Math.PI) : 0;
        const scoopPeak = isShuv ? Math.sin(smoothStep(0.02, 0.38, trickT) * Math.PI) : 0;
        const popSnapPeak = trickT < 0.20 ? Math.sin((trickT / 0.20) * Math.PI) : 0;
        const ankleDrag = smoothStep(0.04, 0.32, trickT) * (1 - smoothStep(0.44, 0.72, trickT));
        const boneForward = smoothStep(0.22, 0.60, trickT) * (1 - smoothStep(0.75, 1.0, trickT));
        const boardRiseY = this.boardPivot.position.y || 0;
        const grabTuck = phys.grabAmt * 0.06;
        const dragTuck = boardRiseY + smoothStep(0.02, 0.32, trickT) * 0.14 + flickPeak * 0.09 + grabTuck;
        const popTuck = boardRiseY + smoothStep(0.12, 0.48, trickT) * 0.14 + grabTuck;
        const flickLatReach = (0.11 + 0.040 * flickInt) * (1.0 - Math.max(0, flickFwdDiag) * 0.22);
        const flickFwdReach = (0.11 + Math.max(0, flickFwdDiag) * 0.16) * (0.76 + 0.24 * flickInt);
        const flickLiftAdd = Math.max(0, flickFwdDiag) * 0.04 * flickPeak;
        const scoopLatReach = 0.125 * scoopScale;
        const scoopBackReach = 0.05 * scoopScale;

        if (isNollie) {
          _skTgtFront.set(
            frontAnkleX + scoopPeak * shuvDir * scoopLatReach,
            deckY - popSnapPeak * 0.08 + popTuck,
            frontAnkleZ + popSnapPeak * 0.06 + scoopPeak * scoopBackReach
          );
          tgtAnkleFront = -popSnapPeak * 0.44 + scoopPeak * (0.18 * scoopScale);

          _skTgtBack.set(
            backAnkleX - flickPeak * flickDir * flickLatReach,
            deckY + dragTuck + flickLiftAdd,
            backAnkleZ - 0.03 - flickPeak * flickFwdReach - ankleDrag * 0.06 - boneForward * 0.06
          );
          tgtAnkleBack = flickPeak * (0.32 + 0.12 * flickInt) + ankleDrag * 0.42 - boneForward * 0.14;
        } else {
          _skTgtFront.set(
            frontAnkleX - flickPeak * flickDir * flickLatReach,
            deckY + dragTuck + flickLiftAdd,
            frontAnkleZ + 0.03 + flickPeak * flickFwdReach + ankleDrag * 0.06 + boneForward * 0.06
          );
          tgtAnkleFront = flickPeak * (0.32 + 0.12 * flickInt) + ankleDrag * 0.42 - boneForward * 0.14;

          _skTgtBack.set(
            backAnkleX + scoopPeak * shuvDir * scoopLatReach,
            deckY - popSnapPeak * 0.08 + popTuck,
            backAnkleZ - popSnapPeak * 0.06 - scoopPeak * scoopBackReach
          );
          tgtAnkleBack = -popSnapPeak * 0.44 - scoopPeak * (0.20 * scoopScale);
        }
      }
    }

    let boardWorldQ = null;
    if (feetInBoardSpace) {
      this.boardPivot.updateMatrixWorld(true);
      this.boardPivot.getWorldQuaternion(_skBoardQ);
      boardWorldQ = _skBoardQ;
      _skTgtFront.applyMatrix4(this.boardPivot.matrixWorld);
      this.slopeGroup.worldToLocal(_skTgtFront);
      _skTgtBack.applyMatrix4(this.boardPivot.matrixWorld);
      this.slopeGroup.worldToLocal(_skTgtBack);
      // Automatically plant front foot on whichever bolts lead forward when a 180 Shuvit/Varial flipped the deck nose-to-tail (order42!)
      if (_skTgtFront.z < _skTgtBack.z - 0.05) {
        const tx = _skTgtFront.x, ty = _skTgtFront.y, tz = _skTgtFront.z;
        _skTgtFront.copy(_skTgtBack);
        _skTgtBack.set(tx, ty, tz);
      }
    }

    const tgtFootL = sw ? _skTgtBack : _skTgtFront;
    const tgtFootR = sw ? _skTgtFront : _skTgtBack;
    const tgtAnkleL = sw ? tgtAnkleBack : tgtAnkleFront;
    const tgtAnkleR = sw ? tgtAnkleFront : tgtAnkleBack;

    const rate = isAir ? 24 : 16;
    if (!this.sm.init) {
      this.sm.init = true;
      this.sm.stanceYaw = targetStanceYaw;
      this.sm.hipDrop = targetHipDrop;
      this.sm.hipShiftX = targetShiftX;
      this.sm.hipShiftZ = targetShiftZ;
      this.sm.torsoPitch = targetTorsoPitch;
      this.sm.torsoRoll = targetTorsoRoll;
      this.sm.footL.copy(tgtFootL);
      this.sm.footR.copy(tgtFootR);
    } else {
      this.sm.stanceYaw = smoothScalar(this.sm.stanceYaw, targetStanceYaw, 9.5, hdt);
      this.sm.hipDrop = smoothScalar(this.sm.hipDrop, targetHipDrop, 12.5, hdt);
      this.sm.hipShiftX = smoothScalar(this.sm.hipShiftX, targetShiftX, 10.0, hdt);
      this.sm.hipShiftZ = smoothScalar(this.sm.hipShiftZ, targetShiftZ, 10.5, hdt);
      this.sm.torsoPitch = smoothScalar(this.sm.torsoPitch, targetTorsoPitch, 11.0, hdt);
      this.sm.torsoRoll = smoothScalar(this.sm.torsoRoll, targetTorsoRoll, 10.5, hdt);
      this.sm.anklePitchL = smoothScalar(this.sm.anklePitchL, tgtAnkleL, 18, hdt);
      this.sm.anklePitchR = smoothScalar(this.sm.anklePitchR, tgtAnkleR, 18, hdt);
      smoothVec3(this.sm.footL, tgtFootL, rate, hdt);
      smoothVec3(this.sm.footR, tgtFootR, rate, hdt);
    }

    // Exact order42/src/player/skate.ts L1906 + Skate 3 Hippy Jump / Coffin / Superman / Handplant root offsets!
    const charAirLiftY = (isAir ? ((this.boardPivot.position.y || 0) * 0.44 + (isFlippingNow ? 0.08 : 0)) : 0)
      + s3HippyY
      + (s3Coffin ? 0.24 : 0)
      + (s3Superman ? 0.36 : 0)
      + (s3Handplant ? 1.56 : 0);
    const charOffZ = (s3Coffin ? 0.62 : 0) + (s3Superman ? -0.52 : 0);
    const liveHipDrop = THREE.MathUtils.clamp(this.sm.hipDrop - this.sprHipY * 0.85, 0.02, 0.32);
    const liveTorsoPitch = THREE.MathUtils.clamp(this.sm.torsoPitch + this.sprPitch * 0.65, 0.04, 0.66);
    const liveShiftZ = this.sm.hipShiftZ - this.sprPitch * 0.05;
    this.charPivot.position.set(this.sm.hipShiftX, charAirLiftY, liveShiftZ + charOffZ);
    if (s3Coffin) {
      // Rotate flat onto back along +Z (facing skyward, back resting directly on top of deck!)
      this.charPivot.rotation.set(-1.44, 0, 0);
    } else if (s3Superman) {
      this.charPivot.rotation.set(1.36, 0, 0);
    } else if (s3Handplant) {
      // Inverted cleanly with head at ~0.52m, planting hand at y=0.05m coping, feet overhead at 1.38m!
      this.charPivot.rotation.set(Math.PI, 0, 0);
    } else {
      this.charPivot.rotation.set(0, phys.s3HippyYaw || 0, 0);
    }

    if (B.Hips) {
      B.Hips.position.y = this.hipsRestLocalY - (liveHipDrop + breath) / this.modelScale;
      addLocalBoneEuler(B.Hips, liveTorsoPitch * 0.50, this.sm.stanceYaw, this.sm.torsoRoll * 0.68);
    }

    // Expressive Skate 3 / order42 shoulder counter-rotation on Boardslides & Powerslides!
    const boardslideTwist = (isGrind && Math.abs(phys.boardYaw || 0) > 0.55) ? (-0.52 * -stSign) : 0;
    const powerslideTwist = (!isAir && !isGrind && Math.abs(phys.slipAngle || 0) > 0.18) ? (-0.42 * Math.sign(phys.slipAngle)) : 0;
    const pushTwist = pushing ? (pushStrideNorm * (isMongo ? -0.16 : 0.16) * stSign * pushEnv) : 0;
    let spineTwist = -this.sm.stanceYaw * 0.16 - phys.carveLean * 0.20 + this.sprTwist * 0.92 + pushTwist + boardslideTwist + powerslideTwist;
    if (mcW > 0.001) {
      spineTwist = THREE.MathUtils.lerp(spineTwist, THREE.MathUtils.clamp(_mocapPush.spineTwist * mcMir, -0.58, 0.58) + this.sprTwist * 0.4, mcW);
    }
    const spineFlex = liveTorsoPitch * 0.50;
    addLocalBoneEuler(B.Spine, spineFlex * 0.40, spineTwist * 0.34, this.sm.torsoRoll * 0.22);
    addLocalBoneEuler(B.Spine1, spineFlex * 0.35, spineTwist * 0.34, this.sm.torsoRoll * 0.16);
    addLocalBoneEuler(B.Spine2, spineFlex * 0.25 + breath, spineTwist * 0.32, this.sm.torsoRoll * 0.08);

    // Calibrated symmetrical Clavicle shrug & reach animation!
    const clavRaise = (isManual || isGrind ? 0.10 : 0) + phys.grabAmt * 0.09 + (bailing ? 0.18 : 0) + (isMongo ? 0.05 * pushEnv : 0);
    const clavProt = THREE.MathUtils.clamp((phys.carveLean || 0) * 0.06 + this.sprArmSway * 0.14, -0.14, 0.14);
    this._applyClavicles(clavRaise, clavProt, -clavProt);

    // Lively, non-rigid Skateboarder head: leads carves & air spins, spots flips/grinds/landings, natural micro-sway!
    const fakieLookSkate = phys.isFakie ? -stSign * 0.90 : 0;
    const skateSpinSpot = isAir ? THREE.MathUtils.clamp((phys.airYawVel || 0) * 0.085, -0.56, 0.56) : 0;
    const aliveGazeYaw = Math.sin(tNow * 1.55) * 0.048 + Math.sin(tNow * 3.2) * 0.018;
    const aliveGazePitch = Math.cos(tNow * 2.05) * 0.032;
    const aliveGazeRoll = Math.sin(tNow * 1.85 + 0.9) * 0.035;
    const pushStepGlance = pushing ? (smoothStep(0.70, 0.92, phys.pushPhase) * (1.0 - smoothStep(0.92, 1.0, phys.pushPhase)) * 0.16) : 0;
    const boardWatchPitch = phys.crouchAmt * 0.30
      + (isAir && !phys.trickCaught ? 0.48 : (isAir ? 0.26 : 0))
      + (isGrind ? 0.30 : 0)
      + (isManual ? 0.22 : 0)
      + pushStepGlance
      + phys.grabAmt * 0.22;
    let headYaw = -this.sm.stanceYaw * 0.84 - phys.carveLean * 0.42 + skateSpinSpot - this.sprTwist * 0.35 + fakieLookSkate + aliveGazeYaw;
    let headPitch = -0.06 - liveTorsoPitch * 0.46 + boardWatchPitch + this.sprHeadPitch * 1.05 + aliveGazePitch + (bailing ? 0.35 : 0);
    if (mcW > 0.001) {
      headYaw = THREE.MathUtils.lerp(headYaw, THREE.MathUtils.clamp(_mocapPush.headYawRel * mcMir, -0.75, 0.75) + fakieLookSkate + aliveGazeYaw * 0.5, mcW * 0.85);
      headPitch = THREE.MathUtils.lerp(headPitch, THREE.MathUtils.clamp(_mocapPush.headPitchWorld - liveTorsoPitch * 0.45, -0.35, 0.45) + aliveGazePitch * 0.5, mcW * 0.75);
    }
    const headRoll = this.sprHeadRoll * 1.15 - (phys.rollAngle || 0) * 0.38 + aliveGazeRoll;
    addLocalBoneEuler(B.Neck, headPitch * 0.42, headYaw * 0.46, headRoll * 0.45);
    addLocalBoneEuler(B.Head, headPitch * 0.58, headYaw * 0.54, headRoll * 0.55);

    this.root.updateMatrixWorld(true);

    // Exact order42/src/player/skate.ts L1978-1979 outward athletic knee bend poles (riderFwd +- 0.24*fwd — clean, NOT frog-splayed!)
    _skFootLW.copy(this.sm.footL).applyMatrix4(this.slopeGroup.matrixWorld);
    _skFootRW.copy(this.sm.footR).applyMatrix4(this.slopeGroup.matrixWorld);
    const kneeFaceX = Math.sin(this.sm.stanceYaw);
    const kneeFaceZ = Math.cos(this.sm.stanceYaw);
    const frontKneeZ = kneeFaceZ + 0.24;
    const backKneeZ = kneeFaceZ - 0.24;
    const poleLZ = sw ? backKneeZ : frontKneeZ;
    const poleRZ = sw ? frontKneeZ : backKneeZ;
    _skKneePoleL.set(
      THREE.MathUtils.lerp(kneeFaceX, 0.14, pushEnv),
      THREE.MathUtils.lerp(0.12, 0.20, pushEnv),
      THREE.MathUtils.lerp(poleLZ, 0.96, pushEnv)
    );
    _skKneePoleR.set(
      THREE.MathUtils.lerp(kneeFaceX, -0.14, pushEnv),
      THREE.MathUtils.lerp(0.12, 0.20, pushEnv),
      THREE.MathUtils.lerp(poleRZ, 0.96, pushEnv)
    );
    if (mcW > 0.001) {
      const kL = mcSwap ? _mocapPush.kneeR : _mocapPush.kneeL;
      const kR = mcSwap ? _mocapPush.kneeL : _mocapPush.kneeR;
      _skKneePoleL.lerp(_vA.set(kL[0] * mcMir, kL[1], kL[2]), mcW);
      _skKneePoleR.lerp(_vA.set(kR[0] * mcMir, kR[1], kR[2]), mcW);
    }
    _skKneePoleL.applyQuaternion(this.slopeGroup.quaternion).normalize();
    _skKneePoleR.applyQuaternion(this.slopeGroup.quaternion).normalize();

    const footYawL = sw ? backFootYaw : frontFootYaw;
    const footYawR = sw ? frontFootYaw : backFootYaw;
    this._solveLegIK('Left', _skFootLW, _skKneePoleL, footYawL, false, this.sm.anklePitchL, boardWorldQ);
    this._solveLegIK('Right', _skFootRW, _skKneePoleR, footYawR, false, this.sm.anklePitchR, boardWorldQ);

    // ---- NATURAL SHOULDER-RELATIVE LOOSE SKATE ARMS (ZERO-GC!) ----
    B.LeftArm.getWorldPosition(_skShLW);
    B.RightArm.getWorldPosition(_skShRW);
    const shL = this.slopeGroup.worldToLocal(_skShLW);
    const shR = this.slopeGroup.worldToLocal(_skShRW);

    const chestX = Math.sin(this.sm.stanceYaw);
    const chestZ = Math.cos(this.sm.stanceYaw);
    const sideLX = Math.cos(this.sm.stanceYaw);
    const sideLZ = -Math.sin(this.sm.stanceYaw);

    const idleWaveL = Math.sin(tNow * 2.45) * 0.044 + Math.sin(tNow * 5.2) * 0.018;
    const idleWaveR = Math.sin(tNow * 2.45 + 1.95) * 0.044 + Math.sin(tNow * 5.2 + 1.2) * 0.018;
    const speedSwing = !isAir && !pushing ? Math.sin(tNow * 4.4) * Math.min(0.075, spd * 0.011) : 0;
    const grindWobble = (isGrind || isManual) ? (Math.sin(tNow * 6.8) * 0.065 + (phys.grindBalance || phys.manualBalance || 0) * 0.09) : 0;

    // Authentic Skater XL wide athletic balance arms on Air, Manuals & Grinds (relaxed loose hang when cruising!)
    const crouchCoil = Math.max(phys.crouchAmt, Math.max(0, -bodyPump));
    const balAir = isAir ? 1.0 : 0.0;
    const balMan = isManual ? 0.85 : 0.0;
    const balGrind = isGrind ? 0.90 : 0.0;
    const balRaise = THREE.MathUtils.clamp((isManual ? 0.65 : 0) + (isGrind ? 0.78 : 0) + popSnap * 0.60 + (isAir ? 0.95 : 0), 0, 1.0);
    const leftLegPushes = isMongo ? !sw : sw;
    const armPushL = pushing ? (leftLegPushes ? -pushStrideNorm : pushStrideNorm) * pushEnv : 0;
    const armPushR = -armPushL;
    const pushArmOut = isMongo ? (0.03 * pushEnv) : (pushing ? (-0.05 * pushEnv) : 0);
    const pushArmUp = isMongo ? (0.02 * pushEnv) : (pushing ? (-0.02 * pushEnv) : 0);
    const sway = this.sprArmSway * 0.82;
    const dropFollow = this.sprArmDrop * 0.55;

    const lOut = 0.22 + pushArmOut + balAir * 0.28 + balMan * 0.20 + balGrind * 0.24 + Math.abs(sway) * 0.14 + crouchCoil * 0.08 + Math.abs(grindWobble) * 0.18 + (bailing ? 0.16 : 0);
    const lFwd = 0.12 - balAir * 0.10 + crouchCoil * 0.14 + (pushing ? (armPushL * 0.20) : speedSwing) + sway * 0.30 + grindWobble * 0.65 + (bailing ? 0.14 : 0);
    const lUp  = -0.34 + pushArmUp + dropFollow - crouchCoil * 0.06 + balAir * 0.30 + balMan * 0.18 + balGrind * 0.22 + Math.max(0, armPushL) * 0.07 + idleWaveL + phys.carveLean * 0.08 + grindWobble * 0.36 + (bailing ? 0.18 : 0);

    const rOut = 0.22 + pushArmOut + balAir * 0.28 + balMan * 0.20 + balGrind * 0.24 + Math.abs(sway) * 0.14 + crouchCoil * 0.08 + Math.abs(grindWobble) * 0.18 + (bailing ? 0.16 : 0);
    const rFwd = 0.10 - balAir * 0.10 + crouchCoil * 0.14 + (pushing ? (armPushR * 0.20) : -speedSwing) - sway * 0.30 - grindWobble * 0.65 + (bailing ? 0.14 : 0);
    const rUp  = -0.35 + pushArmUp + dropFollow - crouchCoil * 0.06 + balAir * 0.28 + balMan * 0.16 + balGrind * 0.20 + Math.max(0, armPushR) * 0.07 + idleWaveR - phys.carveLean * 0.08 - grindWobble * 0.36 + (bailing ? 0.18 : 0);

    _skHandL.set(shL.x + sideLX * lOut + chestX * lFwd, shL.y + lUp, shL.z + sideLZ * lOut + chestZ * lFwd);
    _skHandR.set(shR.x - sideLX * rOut + chestX * rFwd, shR.y + rUp, shR.z - sideLZ * rOut + chestZ * rFwd);

    if (mcW > 0.001) {
      const mhL = mcSwap ? _mocapPush.handR : _mocapPush.handL;
      const mhR = mcSwap ? _mocapPush.handL : _mocapPush.handR;
      // Athletic bent-elbow skater swing: lift hands slightly off straight-arm hang & amplify dynamic counter-swing!
      _skHandL.lerp(_vA.set(
        shL.x + mhL[0] * mcArmLen * 1.18 * mcMir,
        shL.y + (mhL[1] * 0.78 + 0.06) * mcArmLen,
        shL.z + mhL[2] * mcArmLen * 1.38 + 0.06
      ), mcW);
      _skHandR.lerp(_vA.set(
        shR.x + mhR[0] * mcArmLen * 1.18 * mcMir,
        shR.y + (mhR[1] * 0.78 + 0.06) * mcArmLen,
        shR.z + mhR[2] * mcArmLen * 1.38 + 0.06
      ), mcW);
    }

    // Cap free-arm reach at 83% so elbows stay comfortably bent (~110-125 deg) just like order42 / Skater XL!
    const maxNaturalReach = (this.armL1 + this.armL2) * (isAir || isGrind ? 0.90 : 0.84);
    _vA.subVectors(_skHandL, shL);
    let dA = _vA.length();
    if (dA > maxNaturalReach) _skHandL.copy(shL).addScaledVector(_vA, maxNaturalReach / dA);
    _vA.subVectors(_skHandR, shR);
    dA = _vA.length();
    if (dA > maxNaturalReach) _skHandR.copy(shR).addScaledVector(_vA, maxNaturalReach / dA);

    // Stance-Aware Board Grab IK (Full Skate 3 Grab Matrix + Christ Air / Superman / Coffin / Double Grab / Handplant!)
    if (phys.grabAmt > 0.02 && !bailing) {
      const gType = phys.grabType || '';
      if (gType === 'CHRIST AIR') {
        // Iconic wide-open Christ Air arms: holding board out on one side, opposite arm spread full!
        _skHandL.set(shL.x + sideLX * 0.58, shL.y + 0.08, shL.z + sideLZ * 0.58);
        _skHandR.set(shR.x - sideLX * 0.58, shR.y + 0.08, shR.z - sideLZ * 0.58);
      } else if (gType === 'COFFIN') {
        // Arms folded calmly over chest while riding Coffin!
        _skHandL.set(shL.x - sideLX * 0.12 + chestX * 0.22, shL.y - 0.18, shL.z - sideLZ * 0.12 + chestZ * 0.22);
        _skHandR.set(shR.x + sideLX * 0.12 + chestX * 0.22, shR.y - 0.18, shR.z + sideLZ * 0.12 + chestZ * 0.22);
      } else if (gType === 'HANDPLANT') {
        // One hand planted down on coping (y ~ 0.04), other hand grabbing board overhead!
        const plantRight = (phys.s3HandplantSide || 1) > 0;
        _skGrabW.set(0.08, 0.05, 0.02).applyMatrix4(this.boardPivot.matrixWorld);
        this.slopeGroup.worldToLocal(_skGrabW);
        if (plantRight) {
          _skHandR.set(0.08, 0.04, 0.04);
          _skHandL.copy(_skGrabW);
        } else {
          _skHandL.set(-0.08, 0.04, 0.04);
          _skHandR.copy(_skGrabW);
        }
      } else if (gType === 'DOUBLE GRAB' || gType === 'ROCKET AIR' || gType === 'SUPERMAN') {
        // BOTH hands grab the board (sides for Double/Superman, nose for Rocket Air!)
        const zL = gType === 'ROCKET AIR' ? 0.34 : 0.08;
        const zR = gType === 'ROCKET AIR' ? 0.34 : -0.08;
        _skGrabW.set(0.10, 0.12, zL).applyMatrix4(this.boardPivot.matrixWorld);
        this.slopeGroup.worldToLocal(_skGrabW);
        _skHandL.lerp(_skGrabW, phys.grabAmt);
        _skGrabW.set(-0.10, 0.12, zR).applyMatrix4(this.boardPivot.matrixWorld);
        this.slopeGroup.worldToLocal(_skGrabW);
        _skHandR.lerp(_skGrabW, phys.grabAmt);
      } else {
        let gx = 0, gy = 0.11, gz = 0.02;
        let useRightHand = true;
        if (gType === 'NOSEGRAB' || gType === 'NOSEBONE' || gType === 'AIRWALK') {
          gx = 0; gy = 0.13; gz = 0.34;
          useRightHand = sw;
        } else if (gType === 'CRAIL GRAB') {
          gx = 0; gy = 0.13; gz = 0.34;
          useRightHand = !sw; // Back hand grabs nose!
        } else if (gType === 'TAILGRAB' || gType === 'BENIHANA' || gType === 'TAILWALK') {
          gx = 0; gy = 0.13; gz = -0.34;
          useRightHand = !sw;
        } else if (gType === 'SEATBELT GRAB') {
          gx = 0; gy = 0.13; gz = -0.34;
          useRightHand = sw; // Front hand reaches back to tail!
        } else if (gType === 'MUTE GRAB' || gType === 'JAPAN AIR' || gType === 'WEDDLE GRAB') {
          gx = sw ? 0.105 : -0.105; gy = 0.11; gz = 0.06;
          useRightHand = sw; // Front hand grabs toe-side!
        } else if (gType === 'STALEFISH' || gType === 'ROASTBEEF') {
          gx = sw ? -0.105 : 0.105; gy = 0.11; gz = -0.04;
          useRightHand = !sw; // Back hand grabs heel-side!
        } else if (gType === 'INDY GRAB' || gType === 'STIFFY' || gType === 'INDY POKE' || gType === 'LIEN AIR') {
          gx = sw ? 0.105 : -0.105; gy = 0.11; gz = 0.02;
          useRightHand = !sw;
        } else {
          // MELON / METHOD / CROSSBONE: Front hand grabs heel-side!
          gx = sw ? -0.105 : 0.105; gy = 0.11; gz = 0.02;
          useRightHand = sw;
        }
        _skGrabW.set(gx, gy, gz).applyMatrix4(this.boardPivot.matrixWorld);
        this.slopeGroup.worldToLocal(_skGrabW);
        if (useRightHand) {
          _skHandR.lerp(_skGrabW, phys.grabAmt);
          _skHandL.y += phys.grabAmt * 0.24;
          _vA.subVectors(_skHandL, shL);
          dA = _vA.length();
          if (dA > maxNaturalReach) _skHandL.copy(shL).addScaledVector(_vA, maxNaturalReach / dA);
        } else {
          _skHandL.lerp(_skGrabW, phys.grabAmt);
          _skHandR.y += phys.grabAmt * 0.24;
          _vA.subVectors(_skHandR, shR);
          dA = _vA.length();
          if (dA > maxNaturalReach) _skHandR.copy(shR).addScaledVector(_vA, maxNaturalReach / dA);
        }
      }
    }

    if (this.sm.handL.lengthSq() < 0.001) {
      this.sm.handL.copy(_skHandL);
      this.sm.handR.copy(_skHandR);
    } else {
      smoothVec3(this.sm.handL, _skHandL, isAir ? 11.5 : 8.5, hdt);
      smoothVec3(this.sm.handR, _skHandR, isAir ? 11.5 : 8.5, hdt);
    }

    _skHandLW.copy(this.sm.handL).applyMatrix4(this.slopeGroup.matrixWorld);
    _skHandRW.copy(this.sm.handR).applyMatrix4(this.slopeGroup.matrixWorld);

    // Exact order42/src/entities/avatar.ts L426 elbow pole: elbows point cleanly BACK & DOWN!
    _skElbowL.set(sideLX * 0.48 - chestX * 0.65, -0.52, sideLZ * 0.48 - chestZ * 0.65);
    _skElbowR.set(-sideLX * 0.48 - chestX * 0.65, -0.52, -sideLZ * 0.48 - chestZ * 0.65);
    if (mcW > 0.001) {
      const meL = mcSwap ? _mocapPush.elbowR : _mocapPush.elbowL;
      const meR = mcSwap ? _mocapPush.elbowL : _mocapPush.elbowR;
      _skElbowL.lerp(_vA.set(meL[0] * mcMir, meL[1], meL[2]), mcW);
      _skElbowR.lerp(_vA.set(meR[0] * mcMir, meR[1], meR[2]), mcW);
    }
    _skElbowL.applyQuaternion(this.slopeGroup.quaternion).normalize();
    _skElbowR.applyQuaternion(this.slopeGroup.quaternion).normalize();

    const grabCurlL = (phys.grabAmt > 0.2 && ((phys.grabType === 'MELON GRAB' && !sw) || (phys.grabType === 'NOSEGRAB' && !sw) || (phys.grabType === 'INDY GRAB' && sw) || (phys.grabType === 'TAILGRAB' && sw))) ? 0.85 : (isAir ? 0.18 : 0.30);
    const grabCurlR = (phys.grabAmt > 0.2 && ((phys.grabType === 'INDY GRAB' && !sw) || (phys.grabType === 'TAILGRAB' && !sw) || (phys.grabType === 'MELON GRAB' && sw) || (phys.grabType === 'NOSEGRAB' && sw))) ? 0.85 : (isAir ? 0.18 : 0.30);
    this._solveArmIK('Left', _skHandLW, _skElbowL, null, grabCurlL, false);
    this._solveArmIK('Right', _skHandRW, _skElbowR, null, grabCurlR, false);
  }

  // ============================================================================
  // NATURAL BIPEDAL ON-FOOT WALKING / JOGGING / JUMP ANIMATION (ZERO-GC!)
  // ============================================================================
  _updateWalkPose(dt, phys) {
    this._resetBonesFast();
    const B = this.bones;
    const tNow = this._animTime;
    const hSpd = Math.hypot(phys.vel.x, phys.vel.z);
    const moveAmt = THREE.MathUtils.clamp(hSpd / 3.4, 0, 1.35);
    const phase = phys.walkCycle || 0;
    const inAir = !phys.walkGrounded;

    const strideSinL = Math.sin(phase);
    const strideSinR = Math.sin(phase + Math.PI);
    const liftL = inAir ? 0.20 : Math.max(0, Math.cos(phase)) * 0.15 * Math.min(1.2, moveAmt);
    const liftR = inAir ? 0.14 : Math.max(0, Math.cos(phase + Math.PI)) * 0.15 * Math.min(1.2, moveAmt);
    const strideLen = inAir ? 0.14 : 0.34 * Math.min(1.25, moveAmt);

    const hipBob = inAir ? -0.04 : Math.abs(Math.sin(phase)) * 0.035 * Math.min(1, moveAmt) + Math.sin(tNow * 2.1) * 0.006;
    const torsoPitch = 0.04 + Math.min(0.16, hSpd * 0.028);
    const torsoTwist = strideSinL * 0.14 * Math.min(1, moveAmt);

    this.charPivot.position.set(0, 0, 0);
    this.charPivot.rotation.set(0, 0, 0);
    if (B.Hips) {
      B.Hips.position.y = this.hipsRestLocalY - (0.04 - hipBob) / this.modelScale;
      addLocalBoneEuler(B.Hips, torsoPitch * 0.4, -torsoTwist * 0.4, 0);
    }
    addLocalBoneEuler(B.Spine, torsoPitch * 0.35, torsoTwist * 0.5, 0);
    addLocalBoneEuler(B.Spine1, torsoPitch * 0.25, torsoTwist * 0.5, 0);
    addLocalBoneEuler(B.Neck, -torsoPitch * 0.45, -torsoTwist * 0.3, 0);
    addLocalBoneEuler(B.Head, -torsoPitch * 0.55, -torsoTwist * 0.3, 0);

    this.root.updateMatrixWorld(true);

    _skFootLW.set(0.105, this.ankleToSole + liftL, strideSinL * strideLen).applyMatrix4(this.slopeGroup.matrixWorld);
    _skFootRW.set(-0.105, this.ankleToSole + liftR, strideSinR * strideLen).applyMatrix4(this.slopeGroup.matrixWorld);
    _skKneePoleL.set(0, 0.12, 1).applyQuaternion(this.slopeGroup.quaternion).normalize();
    this._solveLegIK('Left', _skFootLW, _skKneePoleL, 0, true, liftL * 0.8);
    this._solveLegIK('Right', _skFootRW, _skKneePoleL, 0, true, liftR * 0.8);

    B.LeftArm.getWorldPosition(_skShLW);
    B.RightArm.getWorldPosition(_skShRW);
    const shL = this.slopeGroup.worldToLocal(_skShLW);
    const shR = this.slopeGroup.worldToLocal(_skShRW);
    const armSwing = 0.22 * Math.min(1.25, moveAmt);
    _skHandLW.set(shL.x + 0.09, shL.y - 0.42 + Math.abs(strideSinR) * 0.05, shL.z + 0.04 + strideSinR * armSwing).applyMatrix4(this.slopeGroup.matrixWorld);
    _skHandRW.set(shR.x - 0.09, shR.y - 0.42 + Math.abs(strideSinL) * 0.05, shR.z + 0.04 + strideSinL * armSwing).applyMatrix4(this.slopeGroup.matrixWorld);
    _skElbowL.set(0.35, -0.30, -0.88).applyQuaternion(this.slopeGroup.quaternion).normalize();
    _skElbowR.set(-0.35, -0.30, -0.88).applyQuaternion(this.slopeGroup.quaternion).normalize();
    this._solveArmIK('Left', _skHandLW, _skElbowL, null, 0.25, false);
    this._solveArmIK('Right', _skHandRW, _skElbowR, null, 0.25, false);
  }

  // ============================================================================
  // REALISTIC BMX / MTB / FIXIE ANIMATION (ZERO-GC, GEOMETRY-SCALED, CLAVICLES!)
  // ============================================================================
  _applyBmxSpinePose(phys, hipYVal, torsoPitchVal, breath, isAir, isGrind, isManual, bailing, td, tdOver, tdDir, lb, lbDir, dumped, whipHover, nh, oh, ohSide, tb, tbDir, pedalSprint, crankCos, xupDir, xupAmt, xupOver, mtbSuspDrop) {
    const B = this.bones;
    this._resetBonesFast();

    const invAmt = phys.bmxInvert || 0;
    const invSide = phys.bmxInvertDir || 1;
    if (B.Hips) {
      const dropFromRest = this.restHipWorldY - (hipYVal + breath);
      B.Hips.position.y = this.hipsRestLocalY - dropFromRest / this.modelScale;
      const hipRoll = (isGrind ? -phys.grindBalance * 0.12 : 0) + this.sprRoll * (dumped > 0.2 ? 0.04 : 0.14);
      const hipTwistMomentum = this.sprTwist * (dumped > 0.2 ? 0.06 : 0.22);
      addLocalBoneEuler(B.Hips, torsoPitchVal * 0.62, (td * 0.18 + tdOver * 0.08) * tdDir + lb * 0.24 * lbDir - invAmt * 0.12 * invSide + pedalSprint * crankCos * 0.08 + hipTwistMomentum, hipRoll);
    }

    const fakieLook = phys.isFakie ? 0.68 : 0;
    const turnLook = -phys.carveLean * 0.24;
    const xupSwing = -Math.sin(phys.bmxXUpAngle || 0);
    const xupTwist = xupSwing * 0.24 + xupDir * (xupOver * 0.08);
    // Pro 9-frame Barspin upper-torso follow-through twist (follows throw hand across belly, counter-turns into catch!)
    let barSpinTwist = 0;
    const barSpinNow = !bailing && Math.abs(phys.bmxBarSpin || 0) > 0.08 && !phys.trickCaught;
    if (barSpinNow) {
      const bp = ((Math.abs(phys.bmxBarSpin || 0) % (Math.PI * 2)) / (Math.PI * 2));
      const bCw = (phys.bmxTargetBarSpin || phys.bmxBarSpin) < 0;
      const bDir = bCw ? 1 : -1; // CW: right hand throws toward left (+Y spine twist)
      const throwTw = Math.sin(THREE.MathUtils.clamp(bp / 0.44, 0, 1) * Math.PI) * 0.24;
      const catchTw = -Math.sin(THREE.MathUtils.clamp((bp - 0.62) / 0.36, 0, 1) * Math.PI) * 0.14;
      barSpinTwist = bDir * (throwTw + catchTw);
    }
    // Dumped 360: clean athletic upper-shoulder lead (keeps BOTH hands locked flush at ~85% while head spots over leading shoulder!)
    const dumpedSpinTwist = dumped * Math.sign(phys.airYawVel || 1) * 0.20;
    // Turndown (180 deg clicked -> 230 deg overclicked): pelvis (~110-126 deg) + spine (~48-69 deg) counter-rotate
    // cleanly WITH the turned handlebars (~168-210 deg total vs bike frame) so shoulders stay squarely aligned with grips!
    const turndownTwist = (td * 0.85 + tdOver * 0.36) * tdDir;
    // Lookback: clean spine twist aligning shoulders with turned bars & rear wheel!
    const lookbackTwist = lb * 0.44 * lbDir;
    // Invert: slight shoulder alignment toward upper/lower grips (-invSide)
    const invTwist = -invAmt * 0.14 * invSide;
    // Tailwhip natural shoulder pumping follow-through (keeps both arms <= 92% as bars twist during hula-hoop orbit!)
    const whipPumpTwist = whipHover * (phys.whipBarTwist || 0) * 0.90;
    // Toboggan: gentle counter-twist (-tbDir) keeps seat-grab arm ~90% & bar arm clean ~55%!
    const trickTwist = -tb * 0.04 * tbDir + oh * 0.22 * ohSide + turndownTwist + lookbackTwist + invTwist + dumpedSpinTwist + barSpinTwist + whipPumpTwist + this.sprTwist * (dumped > 0.2 ? 0.14 : 0.82);
    const spineFlex = torsoPitchVal * 0.38;
    const spineRoll = this.sprRoll * (dumped > 0.2 ? 0.04 : 0.28) + (td * 0.03 + tdOver * 0.015) * tdDir;
    addLocalBoneEuler(B.Spine, spineFlex * 0.40, fakieLook * 0.22 - pedalSprint * crankCos * 0.06 + (xupTwist + trickTwist) * 0.28, spineRoll);
    addLocalBoneEuler(B.Spine1, spineFlex * 0.35, fakieLook * 0.22 + (xupTwist + trickTwist) * 0.36, spineRoll * 0.85);
    addLocalBoneEuler(B.Spine2, spineFlex * 0.25 + breath, fakieLook * 0.16 + (xupTwist + trickTwist) * 0.36, spineRoll * 0.65);

    // Calibrated symmetrical Clavicle shrug & reach coupling (pumps, landings, MTB fork, X-Up, High-V Tuck No-Hander, Spin Follow-Through!)
    const clavLoad = THREE.MathUtils.clamp(-this.sprHipY * 0.44 + mtbSuspDrop * 1.15 + (isManual ? -0.10 : 0) + nh * 0.20 + xupAmt * 0.18 + (bailing ? 0.22 : 0), -0.16, 0.28);
    const clavProtract = xupAmt * 0.36;
    const clavAsym = THREE.MathUtils.clamp(-xupSwing * 0.08 + turndownTwist * 0.22 + (phys.carveLean || 0) * 0.06 + this.sprTwist * 0.22, -0.28, 0.28);
    this._applyClavicles(clavLoad, clavProtract + clavAsym, clavProtract - clavAsym);

    // Lively, World-Horizon-Stabilized BMX Head:
    //   - Properly counter-rolls AND yaw-projects against charPivot tilt so head NEVER cranks sideways or stares at the sky
    //     on Cruising, Manuals, Barspins, Tuck No Handers, Inverts, Turndowns, Lookbacks, Toboggans, or Dumped 360s!
    const tHead = this._animTime || 0;
    const bmxSpinSpot = isAir ? THREE.MathUtils.clamp((phys.airYawVel || 0) * (dumped > 0.2 ? 0.045 : (td > 0.1 ? 0.04 : 0.125)), -0.82, 0.82) : 0;
    const bmxBarWatch = barSpinNow ? 0.52 : 0;
    const bmxAliveYaw = Math.sin(tHead * 1.50) * 0.036 + Math.sin(tHead * 3.1) * 0.012;
    const bmxAlivePitch = Math.cos(tHead * 1.95) * 0.022;
    const bmxAliveRoll = Math.sin(tHead * 1.80 + 0.7) * 0.020;

    // Measure how much charPivot is pitched nose-up (+Y of forward axis) and rolled around +Z (-X of up axis -> true signed +Z roll!)
    _skTmp3.set(0, 0, 1).applyQuaternion(this.charPivot.quaternion);
    const charNoseUpPitch = Math.asin(THREE.MathUtils.clamp(_skTmp3.y, -0.85, 0.85));
    _skTmp2.set(0, 1, 0).applyQuaternion(this.charPivot.quaternion);
    const charRollTilt = Math.atan2(-_skTmp2.x, Math.max(0.25, _skTmp2.y));

    const tdHeadMask = 1.0 - td;
    const headYaw = THREE.MathUtils.clamp(
      (-phys.carveLean * 0.62)
      + bmxSpinSpot
      + fakieLook
      - xupTwist * 0.65
      + (td * 0.16 + tdOver * 0.10) * tdDir
      + lb * 0.60 * lbDir
      + invAmt * 0.10 * invSide
      + dumped * Math.sign(phys.airYawVel || 1) * 0.52
      - (-tb * 0.05 * tbDir + oh * 0.22 * ohSide + whipPumpTwist + this.sprTwist * (dumped > 0.2 ? 0.10 : 0.35)) * 0.40
      + bmxAliveYaw,
      -0.88,
      0.88
    );

    // Yaw-projected horizon roll/pitch stabilization: when head turns sideways (Lookback), torso roll maps cleanly to pitch instead of neck-crank roll!
    const rollStabWeight = (isAir && !bailing) ? (0.72 + invAmt * 0.16 + lb * 0.12) * tdHeadMask : 0;
    const horizonRollComp = (!isAir && !bailing)
      ? -(phys.rollAngle || 0) * 0.42
      : -charRollTilt * rollStabWeight * Math.cos(headYaw);
    const horizonPitchComp = (isAir && !bailing)
      ? charRollTilt * rollStabWeight * 0.55 * Math.sin(headYaw)
      : 0;

    const headPitch = THREE.MathUtils.clamp(
      -torsoPitchVal * (0.88 * tdHeadMask)
      + charNoseUpPitch * (0.84 * tdHeadMask)
      + horizonPitchComp
      + this.sprHeadPitch * 0.95
      + (phys.crouchAmt || 0) * 0.08
      + (isManual ? 0.06 : 0)
      + (isGrind ? 0.14 : 0)
      + bmxBarWatch
      + whipHover * 0.54
      + td * 0.16 + tdOver * 0.08
      + nh * 0.14
      + invAmt * 0.10
      - lb * 0.02
      + dumped * 0.12
      + oh * 0.04
      + bmxAlivePitch
      + (bailing ? 0.30 : 0),
      -0.78,
      0.72
    );
    const headCounterRoll = THREE.MathUtils.clamp(
      horizonRollComp
      + this.sprHeadRoll * (dumped > 0.2 ? 0.15 : 0.75)
      + bmxAliveRoll,
      -0.62,
      0.62
    );
    addLocalBoneEuler(B.Neck, headPitch * 0.45, headYaw * 0.45, headCounterRoll * 0.45);
    addLocalBoneEuler(B.Head, headPitch * 0.55, headYaw * 0.55, headCounterRoll * 0.55);

    // Targeted character-only matrix refresh (avoids traversing all 4 bike variants + sparks on refit!)
    this.charPivot.updateMatrixWorld(true);
  }

  _updateBmxPose(dt, phys) {
    const B = this.bones;
    const hdt = Math.min(dt, 0.04);
    const tNow = this._animTime;
    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const bailing = (phys.bailTimer || 0) > 0;
    const bailEnv = bailing ? smoothStep(0, 0.22, phys.bailTimer) : 0;
    const pedaling = phys.state === 'GROUND' && phys.pushPhase > 0.001 && !phys.isFakie && !bailing;
    const S = this.bmx.activeSpec;

    const tdRaw = phys.bmxTurndown || 0;
    const tdDir = phys.bmxTurndownDir || 1;
    const tdAng = (phys.bmxTurndownAngle !== undefined && phys.bmxTurndownAngle !== 0)
      ? phys.bmxTurndownAngle
      : (tdRaw * Math.PI * tdDir);
    const td = THREE.MathUtils.clamp(Math.abs(tdAng) / Math.PI, 0, 1);
    const tdOver = phys.bmxTurndownOverclick !== undefined
      ? THREE.MathUtils.clamp(phys.bmxTurndownOverclick, 0, 1)
      : THREE.MathUtils.clamp((Math.abs(tdAng) - Math.PI) / ((50 * Math.PI) / 180), 0, 1);
    const lb = phys.bmxLookback || 0;
    const lbDir = phys.bmxLookbackDir || 1;
    const dumped = isAir ? (phys.bmxDumpedSpin || 0) : 0;
    const inv = phys.bmxInvert || 0;
    const invDir = phys.bmxInvertDir || 1;
    const sup = phys.bmxSuperman || 0;
    const nh = phys.bmxNoHander || 0;
    const oh = phys.bmxOneHander || 0;
    const ohSide = phys.bmxOneHanderSide || 1;
    const tb = phys.bmxToboggan || 0;
    const tbDir = phys.bmxTobogganDir || 1;
    const nf = phys.bmxNoFooter || 0;
    const of = phys.bmxOneFooter || 0;
    const ofSide = phys.bmxOneFooterSide || 1;
    const cc = !bailing ? (phys.bmxCanCan || 0) : 0;
    const ccSide = phys.bmxCanCanSide || -1;
    const et = isAir && !bailing ? (phys.bmxEtAmt || 0) : 0;
    const tuck = phys.tuckAmt || 0;
    const hopT = isAir && !phys.trickCaught ? (phys.bmxHopPhase || 0) : 0;
    const barSpinRaw = !bailing && Math.abs(phys.bmxBarSpin || 0) > 0.03 && !phys.trickCaught;
    let barTargetEnv = 0;
    if (barSpinRaw) {
      const absBar = Math.abs(phys.bmxBarSpin || 0);
      const remBar = Math.abs((phys.bmxTargetBarSpin || 0) - (phys.bmxBarSpin || 0));
      const barIn = smoothStep(0.02, 0.52, absBar);
      const barOut = Math.abs(phys.bmxTargetBarSpin || 0) > 0.1 ? smoothStep(0.0, 0.72, remBar) : 1.0;
      barTargetEnv = barIn * barOut;
    }
    const barEnv = this.sm.init ? smoothScalar(this.sm.barEnv, barTargetEnv, 12.5, hdt) : barTargetEnv;
    this.sm.barEnv = barEnv;
    const barSpinPre = barEnv > 0.02;
    const whipAirActive = !bailing && isAir && Boolean(phys.whipActive && phys.whipMode === 'AIR');
    let whipHover = 0;
    if (whipAirActive) {
      const wDir = phys.whipDir || -1;
      const inE = smoothStep(0.0, 0.065, phys.whipElapsed || 0);
      const remC = Math.abs((wDir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      const outE = phys.whipCatching ? smoothStep(0.04, 0.72, remC) : 1.0;
      whipHover = inE * outE;
    }
    const isOppoWhip = Boolean(whipAirActive && phys.isOppoWhip);
    const fakieLandEnv = (!isAir && !bailing && (phys.fakieLandTimer || 0) > 0)
      ? smoothStep(0, 0.14, phys.fakieLandTimer)
      : 0;

    // 1. Live Procedural Geometry & Rider-Height Solver (100% adaptive to ANY rider height & ANY BMX geometry!)
    //    Matched frame-by-frame to Harz BMX video (88.60s cruise, 91.00s manual, 34.87s-35.51s hop/tuck,
    //    32.40s turndown, 56.36s tuck no-hander, 60.63s invert/table, 51.60s dumped 360, 115.87s barspin).
    this.root.updateMatrixWorld(true);
    this.bmx.getWorldBarCenter(_skBarCW);
    _skMatInv.copy(this.bmx.tiltPivot.matrixWorld).invert();
    _skBarCLoc.copy(_skBarCW).applyMatrix4(_skMatInv);
    this.bmx.seatHolder.getWorldPosition(_skSeatLoc);
    _skSeatLoc.applyMatrix4(_skMatInv);

    const legLen = Math.max(0.50, (this.legL1 || 0.39) + (this.legL2 || 0.39));
    const armLen = Math.max(0.34, (this.armL1 || 0.27) + (this.armL2 || 0.25));
    const torsoLen = Math.max(0.28, this.torsoLen || 0.45 * (this.heightScale || 1.0));
    const shHalfW = Math.max(0.10, this.shoulderHalfW || 0.17 * (this.heightScale || 1.0));
    const bbY = S.bbPos[1];
    const bbZ = S.bbPos[2];
    const hSc = this.heightScale || 1.0;

    const spdBmx = phys.vel.length();
    const breath = Math.sin(tNow * 2.2) * 0.008;
    const rideBob = !isAir && spdBmx > 0.5
      ? (Math.sin(tNow * 6.5) * 0.010 + Math.sin(tNow * 11.4) * 0.004) * Math.min(1.2, spdBmx / 4.0)
      : Math.sin(tNow * 3.0) * 0.006;
    const crankSin = Math.sin(this.bmx.crankAngle);
    const crankCos = Math.cos(this.bmx.crankAngle);
    const pedalSprint = Math.max(pedaling ? 1.0 : 0.0, et * 0.95);
    const pumpDip = (phys.state === 'GROUND' && phys.groundNormal.y < 0.94 && phys.pumpBoost > 0.05) ? phys.pumpBoost * 0.12 : 0;

    // Couple rider hip absorption directly to live MTB suspension compression!
    const mtbSuspDrop = S.hasSuspension ? ((phys.mtbForkComp || 0) * 0.42 + (phys.mtbRearComp || 0) * 0.55) : 0;

    // 2-Stage Bunnyhop COM trajectory (matched to 34.87s-35.51s Harz video!):
    //   - Stage 1 (hopT 0..0.38): legs explode tall (~94%), torso stands upright pulling bars toward hips!
    //   - Stage 2 (hopT 0.38..0.95): bike levels out, knees scoop neatly under hips while chest stays ABOVE top tube!
    const hopStage1Ext = (isAir && !phys.bmxIsNollie && hopT > 0 && hopT < 0.38 && !barSpinPre && !whipHover)
      ? Math.sin((hopT / 0.38) * Math.PI)
      : 0;
    const hopStage2Scoop = (isAir && !phys.bmxIsNollie && hopT >= 0.34 && !barSpinPre && !whipHover)
      ? Math.sin(Math.min(1, (hopT - 0.34) / 0.60) * Math.PI)
      : 0;
    const hopPullBack = isAir && !phys.bmxIsNollie && hopT > 0
      ? (hopStage1Ext * (-0.06 * legLen) - hopStage2Scoop * (0.11 * legLen))
      : (isAir && phys.bmxIsNollie && hopT > 0 ? Math.sin(hopT * Math.PI) * (0.14 * legLen) : 0);

    // Straight-arm Manual hang-back (matched to live BMX Streets sheet 05 & Harz 91.00s!)
    const manBal = isManual ? (phys.manualBalance || 0) : 0;
    const isNoseMan = isManual && phys.manualType !== 'MANUAL';
    const manualShiftZ = isManual
      ? (isNoseMan ? (0.42 * legLen - manBal * 0.06) : (-0.09 * legLen + manBal * 0.06))
      : 0;

    const xupAng = phys.bmxXUpAngle || 0;
    const xupAmt = THREE.MathUtils.clamp(Math.abs(xupAng) / Math.PI, 0, 1);
    const xupOver = THREE.MathUtils.clamp((Math.abs(xupAng) - Math.PI) / ((70 * Math.PI) / 180), 0, 1);
    const xupDir = xupAng >= 0 ? 1 : -1;

    const bodyPump = phys.bodyPumpPos || 0;

    // Tall athletic BMX standing baseline scaled directly from live BB height + live legLen!
    // Matches 88.60s / 108.30s / 112.55s Harz video (~90-94% leg extension, tall relaxed athletic stance!)
    const standHipY = bbY + legLen * 0.925;
    const standHipZ = bbZ - legLen * 0.30;

    let rawHipY = standHipY
      - phys.crouchAmt * (0.24 * legLen)
      - mtbSuspDrop
      + bodyPump * (bodyPump < 0 ? 0.22 * legLen : 0.08 * legLen)
      - pumpDip
      - rideBob
      + pedalSprint * (0.025 * legLen - Math.abs(crankSin) * 0.045 * legLen)
      - (isManual ? (isNoseMan ? 0.04 * legLen : 0.05 * legLen) : 0)
      - fakieLandEnv * (0.08 * legLen)
      - (isGrind ? 0.06 * legLen : 0)
      + hopStage1Ext * (0.055 * legLen)
      - hopStage2Scoop * (0.04 * legLen)
      - tuck * (0.04 * legLen)
      + dumped * (0.02 * legLen)
      + whipHover * (isOppoWhip ? 0.04 * legLen : -0.015 * legLen)
      + phys.bmxTabletop * (0.09 * legLen)
      - td * (0.26 * legLen) - tdOver * (0.02 * legLen)
      - inv * (0.18 * legLen)
      + lb * (0.00 * legLen)
      + sup * (0.14 * legLen)
      - nh * (0.02 * legLen)
      + oh * (0.02 * legLen)
      + et * (0.03 * legLen)
      - tb * (0.14 * legLen)
      - barEnv * (0.02 * legLen)
      - xupAmt * (0.06 * legLen)
      - xupOver * (0.02 * legLen)
      - (bailing ? 0.22 * legLen : 0);

    // Procedural live seat-clearance guard (automatically clears high or angled custom seats!)
    const hipZPre = standHipZ
      + manualShiftZ
      - (phys.isFakie ? 0.05 * legLen : 0)
      - fakieLandEnv * (0.10 * legLen)
      + (phys.bmxStage1Lift || 0) * (-0.08 * legLen)
      - phys.crouchAmt * (0.08 * legLen)
      - Math.min(0, bodyPump) * (0.06 * legLen)
      + hopPullBack
      - tuck * (0.06 * legLen)
      - barEnv * (0.11 * legLen)
      + dumped * (0.08 * legLen)
      + whipHover * (isOppoWhip ? 0.30 * legLen : 0.34 * legLen)
      + phys.bmxTabletop * (0.10 * legLen)
      + td * (0.78 * legLen) + tdOver * (0.02 * legLen)
      + inv * (0.06 * legLen)
      + lb * (0.04 * legLen)
      + nh * (Math.max(0.10, _skBarCLoc.z - standHipZ - 0.30 * hSc))
      + pedalSprint * (0.09 * legLen)
      - sup * (0.42 * legLen)
      - tb * (0.08 * legLen)
      + this.sprHipZ * 0.90
      + xupAmt * (0.16 * legLen) + xupOver * (0.06 * legLen);

    if (!bailing && !inv && !nh && !whipHover && td < 0.25 && hipZPre > _skSeatLoc.z - 0.14 && hipZPre < _skSeatLoc.z + 0.12) {
      rawHipY = Math.max(rawHipY, _skSeatLoc.y + 0.085 * hSc);
    }

    const maxHipY = bbY + legLen * 1.02;
    const tgtHipY = THREE.MathUtils.clamp(rawHipY, bbY + legLen * 0.42, maxHipY);
    const tgtHipZ = hipZPre;
    const cornerHipTrackX = (!isAir && !bailing) ? -Math.sin(phys.rollAngle || 0) * (0.24 * legLen) : 0;
    const grindBalShiftX = isGrind ? THREE.MathUtils.clamp((phys.grindBalance || 0) * 0.07, -0.08, 0.08) : 0;
    const whipBarRollTrackX = whipHover * -Math.sin(this.bmx.airWhipRoll || 0) * 0.55;
    const canCanHipX = cc * ccSide * (0.09 * legLen);
    // CRITICAL INVERT FIX: When bike rolls +85 deg around +Z (invDir=+1), bike-local +X points WORLD UP!
    // Shifting hip toward +invDir keeps rider cleanly ABOVE/BESIDE the flat folded bike (matching 60.63s Harz video)!
    const tgtHipX = (isAir
      ? phys.bmxTabletop * (0.16 * legLen) + inv * (0.13 * legLen) * invDir - lb * (0.08 * legLen) * lbDir - (td * 0.16 + tdOver * 0.02) * legLen * tdDir + tb * (0.05 * legLen) * tbDir - oh * (0.04 * legLen) * ohSide + whipBarRollTrackX
      : (cornerHipTrackX + grindBalShiftX)) + canCanHipX + pedalSprint * crankCos * 0.075 + this.sprHipX * 0.95;

    // Exact Analytical Sagittal Torso Pitch Solver (auto-adapts to rider height, bar height, bar tilt, reach & tricks!)
    const desiredArmFrac = THREE.MathUtils.clamp(
      0.84
      - phys.crouchAmt * 0.10
      + (isManual && !isNoseMan ? 0.11 : 0)
      + hopStage1Ext * 0.04
      + hopStage2Scoop * 0.02
      + tuck * 0.01
      - phys.bmxTabletop * 0.06
      - xupAmt * 0.14
      - xupOver * 0.04
      + tb * 0.02
      - td * 0.08
      - Math.sin(td * Math.PI) * 0.10
      - tdOver * 0.04,
      0.66,
      0.95
    );
    // For X-Up & Overclicked Turndown, grips sweep across/wide -> widen lateral arm offset so sagittal torso solver centers chest cleanly!
    const baseLatDiff = Math.max(0.06, 0.30 - shHalfW);
    const xupLatDiff = Math.min(armLen * 0.72, 0.28 + shHalfW * 0.75);
    const gripLatDiff = THREE.MathUtils.lerp(baseLatDiff, xupLatDiff, THREE.MathUtils.clamp(Math.max(xupAmt, td * 0.55 + tdOver * 0.35), 0, 1));
    const solvedTorsoPitch = solveBmxSagittalPitch(
      tgtHipY,
      tgtHipZ,
      _skBarCLoc.y,
      _skBarCLoc.z,
      torsoLen,
      armLen,
      desiredArmFrac,
      gripLatDiff
    );

    const maxTorsoPitch = 1.44;
    const normalTorsoPitch = THREE.MathUtils.clamp(
      solvedTorsoPitch
      + phys.crouchAmt * 0.16
      + mtbSuspDrop * 0.85
      - bodyPump * (bodyPump < 0 ? 0.20 : 0.10)
      + pumpDip * 0.85
      + pedalSprint * 0.04
      - (isManual && !isNoseMan ? 0.12 : 0)
      - fakieLandEnv * 0.08
      - hopStage1Ext * 0.24
      + hopStage2Scoop * 0.02
      + tuck * 0.04
      - dumped * 0.30
      - lb * 0.10
      + (isOppoWhip ? -whipHover * 0.14 : whipHover * 0.20)
      + barEnv * 0.16
      + nh * 0.42
      - oh * 0.12
      - et * 0.08
      - tb * 0.32
      + sup * 0.36
      - phys.bmxTabletop * 0.22
      - inv * 0.12
      + xupAmt * 0.04
      + bailEnv * 0.28
      + Math.sin(tNow * 3.3) * 0.015,
      0.14,
      maxTorsoPitch
    );
    // During Turndown, charPivot + spine turn cleanly with the bars while head & chest stay above the stem!
    const tdTargetPitch = 0.16 + tdOver * 0.04;
    const tgtTorsoPitch = THREE.MathUtils.lerp(normalTorsoPitch, tdTargetPitch, td);
    // Flat 85 deg Tabletop / Invert: strong counter-roll (-1.18*invDir) keeps rider upright/athletic above the folded bike!
    const groundCounterRoll = (!isAir && !bailing) ? -(phys.rollAngle || 0) * 0.62 : 0;
    const tgtTorsoRoll = (isAir
      ? -phys.bmxTabletop * 1.12 - inv * 1.18 * invDir - lb * 0.56 * lbDir - (td * 0.14 + tdOver * 0.14) * tdDir + tb * 0.14 * tbDir + oh * 0.12 * ohSide + of * 0.10 * ofSide
      : groundCounterRoll) - cc * ccSide * 0.13 - pedalSprint * crankCos * 0.130 + this.sprRoll * (dumped > 0.2 ? 0.04 : (isAir ? 0.22 : 0.46)) + Math.sin(tNow * 3.8) * 0.016;

    const wasInit = this.sm.init;
    if (!this.sm.init) {
      this.sm.init = true;
      this.sm.hipY = tgtHipY;
      this.sm.hipShiftX = tgtHipX;
      this.sm.hipShiftZ = tgtHipZ;
      this.sm.torsoPitch = tgtTorsoPitch;
      this.sm.torsoRoll = tgtTorsoRoll;
    } else {
      const trickUrgency = Math.max(barEnv, whipHover);
      const fastPose = 13.5 + trickUrgency * 4.5;
      const fastShift = 12.0 + trickUrgency * 4.5;
      this.sm.hipY = smoothScalar(this.sm.hipY, tgtHipY, fastPose, hdt);
      this.sm.hipShiftX = smoothScalar(this.sm.hipShiftX, tgtHipX, fastShift, hdt);
      this.sm.hipShiftZ = smoothScalar(this.sm.hipShiftZ, tgtHipZ, fastShift, hdt);
      this.sm.torsoPitch = smoothScalar(this.sm.torsoPitch, tgtTorsoPitch, fastShift, hdt);
      this.sm.torsoRoll = smoothScalar(this.sm.torsoRoll, tgtTorsoRoll, 11.5, hdt);
    }

    // Decouple rider body from Tailwhip handlebar orbit, bike-drop & whipRoll/whipPitch oscillation!
    // Keeps rider hovering solidly above bike while allowing natural ~45% shoulder follow so ALL Whip Arms stay <= 93%!
    const airWhipBodyDecouple = whipAirActive ? 0.55 : 0;
    const airWhipDropComp = whipAirActive ? -(this.bmx.airWhipDropY || 0) : 0;
    const airTuckDecoupleY = 0; // Bike already rises cleanly via tuckLiftY; never shove rider head below bars!

    // Build stable bike orientation (during Air Tailwhip, strip airWhipRoll, -airWhipPitch AND vertical-headtube nose-down pitch
    // so rider stays rock-solid upright in air space while ONLY the bike/headtube pitches & orbits underneath!)
    _skStableQ.copy(this.bmx.tiltPivot.quaternion);
    if (whipAirActive) {
      const noseDownComp = -(phys.boardPitch || 0) * (S.hasSuspension ? 1.0 : 1.15) * 0.90 * whipHover;
      _eul.set(-(this.bmx.airWhipPitch || 0) + noseDownComp, 0, this.bmx.airWhipRoll || 0, 'YXZ');
      _skWhipInvQ.setFromEuler(_eul).invert();
      _skStableQ.multiply(_skWhipInvQ);
    }

    // Build hip-centered rider orientation in stable bike frame:
    const tdPelvisYaw = (td * 1.92 + tdOver * 0.28) * tdDir;
    this.charPivot.quaternion.copy(_skStableQ);
    if (sup > 0.01 || td > 0.01 || lb > 0.01 || nh > 0.01 || dumped > 0.01 || inv > 0.01) {
      _eul.set(
        sup * 0.55 + td * 0.08 + lb * 0.08 + nh * 0.24 + dumped * 0.14 + inv * 0.04,
        tdPelvisYaw + lb * 0.18 * lbDir,
        this.sm.torsoRoll,
        'YXZ'
      );
      _qRot.setFromEuler(_eul);
      this.charPivot.quaternion.multiply(_qRot);
    } else if (Math.abs(this.sm.torsoRoll) > 1e-4) {
      _qRot.setFromAxisAngle(_basisZ.set(0, 0, 1), this.sm.torsoRoll);
      this.charPivot.quaternion.multiply(_qRot);
    }

    const liveHipY = THREE.MathUtils.clamp(this.sm.hipY + this.sprHipY * 0.90, bbY + legLen * 0.40, maxHipY + legLen * 0.02);
    const liveHipZ = this.sm.hipShiftZ - this.sprPitch * 0.06;
    const liveTorsoPitch = THREE.MathUtils.clamp(this.sm.torsoPitch + this.sprPitch * 0.70, 0.08, maxTorsoPitch + 0.04);

    _skTmp1.set(this.sm.hipShiftX, liveHipY + airWhipDropComp, liveHipZ).applyQuaternion(_skStableQ);
    _skTmp2.set(0, liveHipY, 0).applyQuaternion(this.charPivot.quaternion);
    this.charPivot.position.set(
      _skTmp1.x - _skTmp2.x + this.bmx.tiltPivot.position.x - (phys.whipBarX || 0) * airWhipBodyDecouple,
      _skTmp1.y - _skTmp2.y + this.bmx.tiltPivot.position.y - (phys.whipBarY || 0) * airWhipBodyDecouple - airTuckDecoupleY,
      _skTmp1.z - _skTmp2.z + this.bmx.tiltPivot.position.z - (phys.whipBarZ || 0) * airWhipBodyDecouple
    );

    // Update root + bike world matrices ONCE, then _applyBmxSpinePose updates only charPivot!
    this.root.updateMatrixWorld(true);
    this._applyBmxSpinePose(phys, liveHipY, liveTorsoPitch, breath, isAir, isGrind, isManual, bailing, td, tdOver, tdDir, lb, lbDir, dumped, whipHover, nh, oh, ohSide, tb, tbDir, pedalSprint, crankCos, xupDir, xupAmt, xupOver, mtbSuspDrop);

    // 2. Read EXACT Live World Positions of Pedals & Frame-Aligned Handlebar Grips (zero-GC, zero X-Up wrist twist!)
    this.bmx.tiltPivot.getWorldQuaternion(_skBikeQ);
    this.bmx.leftPedalAnchor.getWorldPosition(_skPedLW);
    this.bmx.rightPedalAnchor.getWorldPosition(_skPedRW);
    this.bmx.getWorldGripTargets(_skGripLW, _skGripRW, _skGripLCW, _skGripRCW, _skBikeQ, this.palmLen || 0.098, td);
    // During deep X-Up bar cross, slide both closed hands smoothly inward along the rubber grip (still 100% wrapped!)
    // so arms cross naturally with slight elbow bend instead of locking rigid at 100%!
    if (xupAmt > 0.05) {
      const slideIn = Math.min(0.115, xupAmt * 0.115);
      _skTmp1.subVectors(_skGripRW, _skGripLW).normalize();
      _skGripLW.addScaledVector(_skTmp1, slideIn);
      _skGripRW.addScaledVector(_skTmp1, -slideIn);
    }
    const gripRefQ = td > 0.01 ? this.bmx._gripRefQ : _skBikeQ;

    const footjamActive = !bailing && Boolean(phys.whipActive && phys.whipMode === 'FOOTJAM');
    const whipActive = !bailing && Boolean(phys.whipActive && phys.whipMode === 'AIR');
    const crankFlipActive = !bailing && Math.abs(phys.bmxCrankflip || 0) > 0.10 && !phys.trickCaught;
    const barSpinActive = !bailing && Math.abs(phys.bmxBarSpin) > 0.10 && !phys.trickCaught;
    const baseFeetFree = bailing || whipActive || footjamActive || crankFlipActive || sup >= 0.04 || nf >= 0.04;
    const leftFootLocked = !baseFeetFree && !(of >= 0.04 && ofSide < 0) && !(cc >= 0.04 && ccSide < 0);
    const rightFootLocked = !baseFeetFree && !(of >= 0.04 && ofSide > 0) && !(cc >= 0.04 && ccSide > 0);
    const leftHandLocked = !bailing && !barSpinActive && nh < 0.04 && !(oh >= 0.04 && ohSide < 0) && !(tb >= 0.04 && tbDir < 0);
    const rightHandLocked = !bailing && !barSpinActive && nh < 0.04 && !(oh >= 0.04 && ohSide > 0) && !(tb >= 0.04 && tbDir > 0);

    // 3. Per-limb Dynamic Reach-Safety Clamp
    if ((leftFootLocked || rightFootLocked || leftHandLocked || rightHandLocked) && B.LeftUpLeg && B.RightUpLeg && B.LeftArm && B.RightArm) {
      let adjHipY = liveHipY;
      let adjPitch = liveTorsoPitch;
      let needsRefit = false;

      if (leftFootLocked || rightFootLocked) {
        const maxLeg = (this.legL1 + this.legL2) * 0.96;
        let dLeg = 0;
        if (leftFootLocked) { B.LeftUpLeg.getWorldPosition(_vA); dLeg = Math.max(dLeg, _vA.distanceTo(_skPedLW)); }
        if (rightFootLocked) { B.RightUpLeg.getWorldPosition(_vB); dLeg = Math.max(dLeg, _vB.distanceTo(_skPedRW)); }
        if (dLeg > maxLeg) {
          adjHipY -= (dLeg - maxLeg) * 1.15; // Smooth continuous proportional clamp (zero step pop!)
          needsRefit = true;
        }
      }
      if (leftHandLocked || rightHandLocked) {
        const maxArm = (this.armL1 + this.armL2) * 0.96;
        let dArm = 0;
        if (leftHandLocked) { B.LeftArm.getWorldPosition(_vA); dArm = Math.max(dArm, _vA.distanceTo(_skGripLW)); }
        if (rightHandLocked) { B.RightArm.getWorldPosition(_vB); dArm = Math.max(dArm, _vB.distanceTo(_skGripRW)); }
        if (dArm > maxArm) {
          adjPitch = Math.min(maxTorsoPitch + 0.08, adjPitch + (dArm - maxArm) * 2.8);
          adjHipY = Math.max(0.60, adjHipY - (dArm - maxArm) * (td > 0.2 ? 0.14 : 0.35));
          needsRefit = true;
        }
      }
      if (needsRefit) {
        this._applyBmxSpinePose(phys, adjHipY, adjPitch, breath, isAir, isGrind, isManual, bailing, td, tdOver, tdDir, lb, lbDir, dumped, whipHover, nh, oh, ohSide, tb, tbDir, pedalSprint, crankCos, xupDir, xupAmt, xupOver, mtbSuspDrop);
      }
    }

    // Geometry-scaled heights (works cleanly across 20" BMX, 24" Cruiser, 26" MTB & 700c Fixie with zero clipping!)
    const wheelTopY = S.wheelRadius * 2.0;
    const barTopY = _skBarCLoc.y;

    // 4. Leg Targets (geometry-scaled, Oppo Tailwhip front kick, compact Hop-Whip vs Big-Air Whip!)
    let whipAnkleOffsetL = 0;
    let whipAnkleOffsetR = 0;
    if (bailEnv > 0.01) {
      _skTmp1.set(0.32, bbY + 0.24, -0.18).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.32, bbY + 0.20, -0.22).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skPedLW.lerp(_skTmp1, bailEnv * 0.85);
      _skPedRW.lerp(_skTmp2, bailEnv * 0.85);
    } else if (footjamActive) {
      const dir = phys.whipDir || -1;
      const kickF = phys.whipKickForce || 0;
      const inEnv = THREE.MathUtils.clamp((phys.whipElapsed || 0) / 0.10, 0, 1);
      const remToCatch = Math.abs((dir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      const catchBlend = phys.whipCatching ? THREE.MathUtils.clamp(remToCatch / 0.85, 0, 1) : 1.0;
      const jamBlend = inEnv * catchBlend;
      _skTmp1.set(0.02, wheelTopY + 0.015, S.frontZ - 0.08).applyMatrix4(this.bmx.barSpace.matrixWorld);
      const kickPushX = -dir * 0.24 * kickF;
      _skTmp2.set(-0.18 + kickPushX, bbY + 0.28 + jamBlend * 0.12 - kickF * 0.10, -0.06 - kickF * 0.12).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skPedLW.lerp(_skTmp1, jamBlend);
      _skPedRW.lerp(_skTmp2, jamBlend);
    } else if (whipActive) {
      // 4-PHASE REFERENCE-MATCHED TAILWHIP & OPPO TAILWHIP LEG CHOREOGRAPHY:
      //   Computed in rock-solid upright rider space (B.Hips + charPivot world quat) so feet NEVER wobble
      //   with whipRoll and NEVER chase sideways spinning pedals 100 deg before catch!
      const dir = phys.whipDir || -1;
      const kickF = phys.whipKickForce || 0;
      const hSc = this.heightScale || 1.0;
      const inBlend = smoothStep(0.0, 0.055, phys.whipElapsed || 0);
      const remToCatch = Math.abs((dir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      // Strict clearance: BOTH feet stay 100% CLEAR ABOVE spinning frame until frame is within ~41 deg of catch!
      const catchLegOff = phys.whipCatching ? smoothStep(0.14, 0.72, remToCatch) : 1.0;
      const kickLegOff = phys.whipCatching ? smoothStep(0.02, 0.46, remToCatch) : 1.0;
      const catchBlend = inBlend * catchLegOff;
      const kickBlend = inBlend * kickLegOff;

      B.Hips.getWorldPosition(_skWhipOriginW);
      this.charPivot.getWorldQuaternion(_skStableQ);
      const frontIsLeft = (phys.getFootSign ? phys.getFootSign() : 1) > 0;

      if (isOppoWhip) {
        // OPPO TAILWHIP (front foot kicks straight forward & HIGH like ref 138cf00b; back foot tucks compact over top tube!):
        const kickSide = frontIsLeft ? 1 : -1;
        // Front kick foot: crisp straight ~90% forward-outward karate kick (thigh stays cleanly OUTSIDE & BELOW shirt hem -> ZERO shirt poke!), toes flexed up!
        _skTmp1.set(
          kickSide * (0.38 + kickF * 0.05) * hSc,
          (-0.21 + kickF * 0.03) * hSc,
          (0.64 + kickF * 0.05) * hSc
        ).applyQuaternion(_skStableQ).add(_skWhipOriginW);
        // Back catch foot: compact athletic tuck (~100 deg knee) right over seat/top-tube ready to stomp pedal!
        _skTmp2.set(
          -kickSide * 0.13 * hSc,
          -0.20 * hSc,
          -0.22 * hSc
        ).applyQuaternion(_skStableQ).add(_skWhipOriginW);
        if (frontIsLeft) {
          _skPedLW.lerp(_skTmp1, kickBlend);
          _skPedRW.lerp(_skTmp2, catchBlend);
          whipAnkleOffsetL = 0.34 * kickBlend;
        } else {
          _skPedRW.lerp(_skTmp1, kickBlend);
          _skPedLW.lerp(_skTmp2, catchBlend);
          whipAnkleOffsetR = 0.34 * kickBlend;
        }
      } else {
        // NORMAL TAILWHIP (matched to live BMX Streets sheet 10: explosive diagonal kick-out at ~60 deg ->
        //   HIGH compact double-knee tuck right above headset/bars at ~115..265 deg -> crisp stomp catch at ~275..360 deg!):
        const sideSgn = -dir; // +1 LEFT when dir = -1 (CW), mirrored -1 RIGHT when dir = +1 (CCW)
        const phiDeg = ((Math.abs(phys.bmxTailwhip || 0) % (Math.PI * 2)) * 180) / Math.PI;
        const kickOut = smoothStep(12, 62, phiDeg) * (1.0 - smoothStep(84, 126, phiDeg));
        const tuckHigh = smoothStep(76, 120, phiDeg) * (1.0 - smoothStep(262, 322, phiDeg));
        const bigAirFrac = smoothStep(0.26, 0.54, phys.airTime || 0);

        // Kick foot: shoots straight diagonally down-out (~60 deg), then pulls tightly UP into paired high tuck over bars!
        const kickBaseX = sideSgn * 0.16;
        const kickBaseY = -0.34;
        const kickBaseZ = -0.10;
        const kickExtX = sideSgn * (0.44 + kickF * 0.04 + bigAirFrac * 0.04);
        const kickExtY = -0.46 + kickF * 0.02;
        const kickExtZ = THREE.MathUtils.lerp(-0.24, -0.46, bigAirFrac);
        const tuckFootLX = sideSgn * 0.12;
        const tuckFootLY = -0.22;
        const tuckFootLZ = 0.02;

        const kickX = THREE.MathUtils.lerp(THREE.MathUtils.lerp(kickBaseX, kickExtX, kickOut), tuckFootLX, tuckHigh) * hSc;
        const kickY = THREE.MathUtils.lerp(THREE.MathUtils.lerp(kickBaseY, kickExtY, kickOut), tuckFootLY, tuckHigh) * hSc;
        const kickZ = THREE.MathUtils.lerp(THREE.MathUtils.lerp(kickBaseZ, kickExtZ, kickOut), tuckFootLZ, tuckHigh) * hSc;
        _skTmp2.set(kickX, kickY, kickZ).applyQuaternion(_skStableQ).add(_skWhipOriginW);

        // Catch foot: hovers poised beside top tube -> tucks tightly UP beside kick knee right over headset/bars!
        const catchBaseX = -sideSgn * 0.14;
        const catchBaseY = -0.34;
        const catchBaseZ = -0.10;
        const tuckFootCX = -sideSgn * 0.12;
        const tuckFootCY = -0.20;
        const tuckFootCZ = 0.04;

        const catchX = THREE.MathUtils.lerp(catchBaseX, tuckFootCX, tuckHigh) * hSc;
        const catchY = THREE.MathUtils.lerp(catchBaseY, tuckFootCY, tuckHigh) * hSc;
        const catchZ = THREE.MathUtils.lerp(catchBaseZ, tuckFootCZ, tuckHigh) * hSc;
        _skTmp1.set(catchX, catchY, catchZ).applyQuaternion(_skStableQ).add(_skWhipOriginW);

        // Assign kick to the leg on the SAME side as the sweeping rear wheel (sideSgn > 0 -> Left leg kicks left; ZERO leg crossover!)
        if (sideSgn > 0) {
          _skPedLW.lerp(_skTmp2, kickBlend);
          _skPedRW.lerp(_skTmp1, catchBlend);
          whipAnkleOffsetL = -0.18 * kickOut * kickBlend;
        } else {
          _skPedRW.lerp(_skTmp2, kickBlend);
          _skPedLW.lerp(_skTmp1, catchBlend);
          whipAnkleOffsetR = -0.18 * kickOut * kickBlend;
        }
      }
    } else if (crankFlipActive) {
      const t = Math.min(1, phys.trickTimer / Math.max(0.25, phys.trickDuration));
      const lift = Math.sin(t * Math.PI);
      const kickBack = t < 0.24 ? Math.sin((t / 0.24) * Math.PI) * -0.11 : 0;
      _skTmp1.set(0.19, bbY + 0.20 + lift * 0.17, 0.04 + kickBack).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.19, bbY + 0.20 + lift * 0.17, -0.04 + kickBack).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      const blend = Math.min(1, lift * 1.85);
      _skPedLW.lerp(_skTmp1, blend);
      _skPedRW.lerp(_skTmp2, blend);
    }
    if (!bailing && sup > 0.02) {
      _skTmp1.set(0.15, bbY + 0.64, -1.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.15, bbY + 0.62, -1.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skPedLW.lerp(_skTmp1, sup);
      _skPedRW.lerp(_skTmp2, sup);
    } else if (!bailing && nf > 0.02) {
      _skTmp1.set(0.54, bbY + 0.18, 0.10).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.54, bbY + 0.18, -0.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skPedLW.lerp(_skTmp1, nf);
      _skPedRW.lerp(_skTmp2, nf);
    } else if (!bailing && cc > 0.02) {
      // Authentic BMX CAN-CAN / OPPO CAN-CAN:
      // Parabolic top-tube clearance arc (arcLift = sin(cc * PI) * 0.28) swings the kicking leg cleanly OVER the top tube
      // onto the OPPOSITE side of the bike — works cleanly in AIR, GRIND (Can-Can Grind!) and MANUAL (Can-Can Manual!)
      const arcLift = Math.sin(cc * Math.PI) * 0.28;
      if (ccSide < 0) {
        // Left leg swings OVER top tube to Right side (-X)
        _skTmp1.set(-0.34, bbY + 0.24 + arcLift, 0.28).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skPedLW.lerp(_skTmp1, cc);
      } else {
        // Right leg swings OVER top tube to Left side (+X)
        _skTmp2.set(0.34, bbY + 0.24 + arcLift, 0.28).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skPedRW.lerp(_skTmp2, cc);
      }
    } else if (!bailing && of > 0.02) {
      const dx = phys.bmxOneFooterDirX || (ofSide * 0.7);
      const dy = phys.bmxOneFooterDirY || -0.35;
      if (ofSide < 0) {
        _skTmp1.set(0.54 + Math.max(0, -dx) * 0.14, bbY + 0.16 + Math.max(0, dy) * 0.22, dy * 0.38 - 0.06).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skPedLW.lerp(_skTmp1, of);
      } else {
        _skTmp2.set(-0.54 - Math.max(0, dx) * 0.14, bbY + 0.16 + Math.max(0, dy) * 0.22, dy * 0.38 - 0.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skPedRW.lerp(_skTmp2, of);
      }
    }

    // Dynamic Ankle Heel-Drop (heels drop on landings/manuals; aggressive toe-dip on Stage-2 bunnyhop scoop!)
    const hopScoopAnkle = (isAir && hopT > 0.16 && hopT < 0.76) ? -Math.sin(((hopT - 0.16) / 0.60) * Math.PI) * 0.44 : 0;
    const tuckAnkle = -tuck * 0.24;
    const landHeelDrop = Math.max(0, -this.sprHipY) * 0.68 + mtbSuspDrop * 1.2 + (isManual ? 0.18 : 0) + fakieLandEnv * 0.20;
    const bmxAnkleTgtL = THREE.MathUtils.clamp(landHeelDrop + hopScoopAnkle + tuckAnkle + whipAnkleOffsetL, -0.44, 0.36);
    const bmxAnkleTgtR = THREE.MathUtils.clamp(landHeelDrop + hopScoopAnkle + tuckAnkle + whipAnkleOffsetR, -0.44, 0.36);
    this.sm.anklePitchL = smoothScalar(this.sm.anklePitchL, bmxAnkleTgtL, 18.0, hdt);
    this.sm.anklePitchR = smoothScalar(this.sm.anklePitchR, bmxAnkleTgtR, 18.0, hdt);
    const bmxAnklePitchL = this.sm.anklePitchL;
    const bmxAnklePitchR = this.sm.anklePitchR;

    // Knees (continuously smoothed local knee poles -> ZERO 1-frame knee snaps & anatomical seat pinch without knee crossover!):
    const pinchSeat = barEnv * 0.62 + nh * 0.56;
    const invKneeShift = inv * 0.78 * invDir;
    const lbKneeShift = lb * 0.36 * lbDir;
    const legRefQ = whipActive ? _skStableQ : _skBikeQ;
    // Keep BMX knees tucked cleanly IN-LINE directly over the pedals & top tube (never flared wider than the feet!);
    // during Turndown rotate knee poles naturally with the turned pelvis (tdPelvisYaw) so knees NEVER twist in hip sockets!
    const baseKneeLX = invKneeShift + lbKneeShift - pinchSeat * 0.36 - (1.0 - inv * 0.85) * 0.18;
    const baseKneeRX = invKneeShift + lbKneeShift + pinchSeat * 0.36 + (1.0 - inv * 0.85) * 0.18;
    const baseKneeY = 0.22 + inv * 0.25;
    let tgtKneeLX = baseKneeLX, tgtKneeLY = baseKneeY, tgtKneeLZ = 1.0;
    let tgtKneeRX = baseKneeRX, tgtKneeRY = baseKneeY, tgtKneeRZ = 1.0;
    if (td > 0.02 && !whipActive) {
      const sTd = Math.sin(tdPelvisYaw);
      const cTd = Math.cos(tdPelvisYaw);
      tgtKneeLX = THREE.MathUtils.lerp(tgtKneeLX, sTd + 0.12 * cTd, td);
      tgtKneeLY = THREE.MathUtils.lerp(tgtKneeLY, 0.18, td);
      tgtKneeLZ = THREE.MathUtils.lerp(tgtKneeLZ, cTd - 0.12 * sTd, td);
      tgtKneeRX = THREE.MathUtils.lerp(tgtKneeRX, sTd - 0.12 * cTd, td);
      tgtKneeRY = THREE.MathUtils.lerp(tgtKneeRY, 0.18, td);
      tgtKneeRZ = THREE.MathUtils.lerp(tgtKneeRZ, cTd + 0.12 * sTd, td);
    }
    if (whipActive) {
      const frontIsLeft = (phys.getFootSign ? phys.getFootSign() : 1) > 0;
      const oppoL = isOppoWhip && frontIsLeft;
      const oppoR = isOppoWhip && !frontIsLeft;
      const wBlend = THREE.MathUtils.clamp(whipHover * 1.35, 0, 1);
      // Match live BMX Streets sheet 10: paired knees lifted tightly forward/up directly over spinning frame!
      tgtKneeLX = THREE.MathUtils.lerp(baseKneeLX, oppoL ? 0.88 : 0.14, wBlend);
      tgtKneeLY = THREE.MathUtils.lerp(baseKneeY, oppoL ? -0.10 : 0.34, wBlend);
      tgtKneeLZ = THREE.MathUtils.lerp(1.0, oppoL ? 0.46 : 0.92, wBlend);
      tgtKneeRX = THREE.MathUtils.lerp(baseKneeRX, oppoR ? -0.88 : -0.14, wBlend);
      tgtKneeRY = THREE.MathUtils.lerp(baseKneeY, oppoR ? -0.10 : 0.34, wBlend);
      tgtKneeRZ = THREE.MathUtils.lerp(1.0, oppoR ? 0.46 : 0.92, wBlend);
    }
    if (cc > 0.02 && !whipActive) {
      // Sweep the Can-Can knee pole smoothly across & above the top tube so the thigh/knee NEVER clips the frame!
      if (ccSide < 0) {
        tgtKneeLX = THREE.MathUtils.lerp(tgtKneeLX, -0.42, cc);
        tgtKneeLY = THREE.MathUtils.lerp(tgtKneeLY, 0.42, cc);
        tgtKneeLZ = THREE.MathUtils.lerp(tgtKneeLZ, 0.85, cc);
      } else {
        tgtKneeRX = THREE.MathUtils.lerp(tgtKneeRX, 0.42, cc);
        tgtKneeRY = THREE.MathUtils.lerp(tgtKneeRY, 0.42, cc);
        tgtKneeRZ = THREE.MathUtils.lerp(tgtKneeRZ, 0.85, cc);
      }
    }
    _skTmp1.set(tgtKneeLX, tgtKneeLY, tgtKneeLZ);
    _skTmp2.set(tgtKneeRX, tgtKneeRY, tgtKneeRZ);
    if (!wasInit) {
      this.sm.kneePoleL.copy(_skTmp1);
      this.sm.kneePoleR.copy(_skTmp2);
    } else {
      smoothVec3(this.sm.kneePoleL, _skTmp1, 12.0, hdt);
      smoothVec3(this.sm.kneePoleR, _skTmp2, 12.0, hdt);
    }
    _skKneePoleL.copy(this.sm.kneePoleL).applyQuaternion(legRefQ).normalize();
    _skKneePoleR.copy(this.sm.kneePoleR).applyQuaternion(legRefQ).normalize();

    this._solveLegIK('Left', _skPedLW, _skKneePoleL, 0, true, bmxAnklePitchL, legRefQ);
    this._solveLegIK('Right', _skPedRW, _skKneePoleR, 0, true, bmxAnklePitchR, legRefQ);

    // 5. Handlebar Grip IK Targets:
    //   - Exact 9-Frame Pro Hop Barspin (verified by 3D bar-sweep trigonometry & 10 reference photos!):
    //     CW (-Y): Right hand throws Right grip across belly (0 -> 125 deg), releases (125 -> 155 deg) to chest hover,
    //              Left hand releases immediately (0 -> 25 deg), hovers open above stem, CATCHES Left grip at belly (~240-270 deg),
    //              Right hand snaps back onto returning Right grip (310 -> 350 deg)! CCW is exact mirror!
    //   - Lap-tucked High-V Tuck No Hander (+28 deg above shoulders, wide spread open fingers!)
    //   - Toboggan grabbing seat NOSE with straight bar arm!
    let curlL = 1.0;
    let curlR = 1.0;
    let barFreeL = false;
    let barFreeR = false;
    let barHoverAmtL = 0;
    let barHoverAmtR = 0;
    let barWorkL = 0;
    let barWorkR = 0;

    if (bailEnv > 0.01) {
      _skTmp1.set(0.42, barTopY + 0.14, 0.12).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.42, barTopY + 0.14, 0.12).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skGripLW.lerp(_skTmp1, bailEnv * 0.88);
      _skGripRW.lerp(_skTmp2, bailEnv * 0.88);
      curlL = THREE.MathUtils.lerp(1.0, 0.15, bailEnv);
      curlR = THREE.MathUtils.lerp(1.0, 0.15, bailEnv);
    } else if (barSpinActive) {
      // Live handlebar midpoint in tiltPivot local space (adapts 100% automatically to 7.5"-10.5" bars & all 4 bikes!)
      this.bmx.getWorldBarCenter(_skBarCW);
      _skMatInv.copy(this.bmx.tiltPivot.matrixWorld).invert();
      _skBarCLoc.copy(_skBarCW).applyMatrix4(_skMatInv);

      // Normalized single-rev barspin phase p in [0, 1) -> works for Single, Double & Triple Barspins!
      const absAng = Math.abs(phys.bmxBarSpin || 0);
      const p = ((absAng % (Math.PI * 2)) / (Math.PI * 2));
      const cw = (phys.bmxTargetBarSpin || phys.bmxBarSpin) < 0;

      // Throw hand pushes across belly 0..130 deg (p=0..0.36), releases 130..158 deg, hovers clear above sweep, re-grips AFTER catch hand (318..355 deg)!
      const throwOff = smoothStep(0.35, 0.44, p) * (1.0 - smoothStep(0.88, 0.985, p));
      // Catch (non-throwing) hand lifts up & opens FIRST (0..22 deg, p=0..0.06), hovers open & high ready to catch,
      // then CATCHES the bar FIRST right at 270 deg (p=0.69..0.76 -> locked on grip at 270 deg!)
      const catchOff = smoothStep(0.005, 0.06, p) * (1.0 - smoothStep(0.69, 0.76, p));
      const lOff = cw ? catchOff : throwOff;
      const rOff = cw ? throwOff : catchOff;
      barFreeL = lOff > 0.22;
      barFreeR = rOff > 0.22;
      barHoverAmtL = lOff;
      barHoverAmtR = rOff;
      // Track active belly-sweep hand so elbow stays cleanly elevated above ribs
      barWorkL = (1.0 - lOff) * (cw ? smoothStep(0.68, 0.80, p) * (1.0 - smoothStep(0.90, 0.99, p)) : Math.sin(THREE.MathUtils.clamp(p / 0.42, 0, 1) * Math.PI));
      barWorkR = (1.0 - rOff) * (cw ? Math.sin(THREE.MathUtils.clamp(p / 0.42, 0, 1) * Math.PI) : smoothStep(0.68, 0.80, p) * (1.0 - smoothStep(0.90, 0.99, p)));

      // Catch (non-throwing) hand visibly lifts UP & OPENS cleanly above bar plane before catching at 270 deg;
      // Throw hand hovers smoothly clear after release until re-gripping at ~330 deg!
      const lHoverX = cw ? 0.22 : 0.30;
      const lHoverY = _skBarCLoc.y + (cw ? 0.14 : 0.10);
      const lHoverZ = _skBarCLoc.z - (cw ? 0.10 : 0.14);
      const rHoverX = cw ? -0.30 : -0.22;
      const rHoverY = _skBarCLoc.y + (cw ? 0.10 : 0.14);
      const rHoverZ = _skBarCLoc.z - (cw ? 0.14 : 0.10);

      _skTmp1.set(lHoverX, lHoverY, lHoverZ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(rHoverX, rHoverY, rHoverZ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skGripLW.lerp(_skTmp1, lOff);
      _skGripRW.lerp(_skTmp2, rOff);
      curlL = THREE.MathUtils.lerp(1.0, 0.04, lOff);
      curlR = THREE.MathUtils.lerp(1.0, 0.04, rOff);
    }
    if (!bailing && nh > 0.02 && B.LeftArm && B.RightArm) {
      // Real Harz Video Tuck No Hander (56.36s-56.42s): bars tucked tight into lap, BOTH arms thrown WIDE & STRAIGHT like wings!
      const nhReach = (this.armL1 + this.armL2) * 0.94;
      B.LeftArm.getWorldPosition(_skShLW);
      B.RightArm.getWorldPosition(_skShRW);
      _skTmp1.set(0.98, 0.22, -0.10).normalize().applyQuaternion(this.slopeGroup.quaternion).multiplyScalar(nhReach).add(_skShLW);
      _skTmp2.set(-0.98, 0.22, -0.10).normalize().applyQuaternion(this.slopeGroup.quaternion).multiplyScalar(nhReach).add(_skShRW);
      _skGripLW.lerp(_skTmp1, nh);
      _skGripRW.lerp(_skTmp2, nh);
      curlL = THREE.MathUtils.lerp(curlL, 0.06, nh);
      curlR = THREE.MathUtils.lerp(curlR, 0.06, nh);
    } else if (!bailing && oh > 0.02) {
      if (ohSide < 0) {
        _skTmp1.set(0.56, barTopY + 0.24 + this.sprArmDrop * 0.30, -0.14 + this.sprArmSway * 0.35).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skGripLW.lerp(_skTmp1, oh);
        curlL = THREE.MathUtils.lerp(curlL, 0.12, oh);
      } else {
        _skTmp2.set(-0.56, barTopY + 0.24 + this.sprArmDrop * 0.30, -0.14 - this.sprArmSway * 0.35).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skGripRW.lerp(_skTmp2, oh);
        curlR = THREE.MathUtils.lerp(curlR, 0.12, oh);
      }
    } else if (!bailing && tb > 0.02) {
      // Toboggan (T-Bog): Grab hand cleanly grips SEAT NOSE in front of tucked knees while bar arm stays straight!
      this.bmx.seatHolder.getWorldPosition(_skTmp1);
      _skTmp2.set(0, 0.032, 0.085).applyQuaternion(_skBikeQ);
      _skTmp1.add(_skTmp2);
      if (tbDir > 0) {
        _skGripRW.lerp(_skTmp1, tb);
        curlR = THREE.MathUtils.lerp(curlR, 0.88, tb);
      } else {
        _skGripLW.lerp(_skTmp1, tb);
        curlL = THREE.MathUtils.lerp(curlL, 0.88, tb);
      }
    }

    const freeL = bailing || nh > 0.3 || (oh > 0.3 && ohSide < 0) || (tb > 0.3 && tbDir < 0);
    const freeR = bailing || nh > 0.3 || (oh > 0.3 && ohSide > 0) || (tb > 0.3 && tbDir > 0);
    // Aim wrist cleanly toward top-front of the 32mm grip (+0.020m up) so palm hugs back-top, knuckles sit right above the bar,
    // and all 4 curled fingers wrap tightly around the front & underside of the rubber grip!
    const _gripAimUp = _skTmp3.set(0, 0.020, 0).applyQuaternion(gripRefQ);
    let gripDirL = null;
    if (!freeL) {
      _skGripDirL.copy(_skGripLCW).add(_gripAimUp).sub(_skGripLW).normalize();
      if (barHoverAmtL > 0.01) {
        _skTmp1.subVectors(_skBarCW, _skGripLW).normalize();
        _skGripDirL.lerp(_skTmp1, smoothStep(0.05, 0.35, barHoverAmtL)).normalize();
      }
      gripDirL = _skGripDirL;
    }
    let gripDirR = null;
    if (!freeR) {
      _skGripDirR.copy(_skGripRCW).add(_gripAimUp).sub(_skGripRW).normalize();
      if (barHoverAmtR > 0.01) {
        _skTmp2.subVectors(_skBarCW, _skGripRW).normalize();
        _skGripDirR.lerp(_skTmp2, smoothStep(0.05, 0.35, barHoverAmtR)).normalize();
      }
      gripDirR = _skGripDirR;
    }

    // Smoothly blended Elbow Poles (continuous barHoverAmtL/R + smooth Tuck No Hander blend -> ZERO 1-frame elbow snap!)
    const invElbX_L = inv * (invDir > 0 ? 0.38 : -0.22);
    const invElbX_R = inv * (invDir > 0 ? 0.22 : -0.38);
    const invElbY_L = inv * (invDir > 0 ? 0.42 : 0.30);
    const invElbY_R = inv * (invDir > 0 ? 0.30 : 0.42);
    // Turndown 180 -> 230 deg Overclick elbow poles (evaluated in bar-aligned gripRefQ: +X/-X = wide outward beside
    // helmet/bars, -Y = down along frame, +0.44 Z cancels default -0.44 Z so elbows NEVER chicken-wing behind back!):
    const tdElbL_X = td * 0.52;
    const tdElbR_X = -td * 0.52;
    const tdElbL_Y = -td * 0.12;
    const tdElbR_Y = -td * 0.12;
    const tdElbL_Z = td * 0.44;
    const tdElbR_Z = td * 0.44;
    const xCross = THREE.MathUtils.clamp(xupAmt + xupOver * 0.45, 0, 1.3);
    const lOver = xupDir < 0 ? 1 : -1;
    const hopStage1PullElbow = (isAir && !phys.bmxIsNollie && hopT > 0 && hopT < 0.38 && !barSpinPre && !whipHover)
      ? Math.sin((hopT / 0.38) * Math.PI)
      : 0;
    const elbowFlare = Math.max(0, -this.sprHipY) * 1.15 + Math.abs(this.sprArmDrop) * 0.45 + mtbSuspDrop * 1.4 + hopStage1PullElbow * 0.46;
    const elbowBob = this.sprArmDrop * 0.55;
    const nhElbBlend = smoothStep(0.10, 0.72, nh);
    const rawElbLX = 0.88 + elbowFlare * 0.38 - xCross * 0.28 + invElbX_L + tdElbL_X;
    const rawElbLY = -0.32 + elbowBob + invElbY_L + tdElbL_Y + barWorkL * 0.18 - barHoverAmtL * 0.22 + xCross * (lOver > 0 ? 0.48 : -0.44);
    const rawElbLZ = -0.44 + tdElbL_Z - inv * (invDir > 0 ? 0.10 : 0.32) - barHoverAmtL * 0.14 + xCross * (lOver > 0 ? 0.44 : -0.18);
    const rawElbRX = -0.88 - elbowFlare * 0.38 + xCross * 0.28 + invElbX_R + tdElbR_X;
    const rawElbRY = -0.32 + elbowBob + invElbY_R + tdElbR_Y + barWorkR * 0.18 - barHoverAmtR * 0.22 + xCross * (lOver < 0 ? 0.48 : -0.44);
    const rawElbRZ = -0.44 + tdElbR_Z - inv * (invDir > 0 ? 0.32 : 0.10) - barHoverAmtR * 0.14 + xCross * (lOver < 0 ? 0.44 : -0.18);

    _skTmp1.set(
      THREE.MathUtils.lerp(rawElbLX, 0.18, nhElbBlend),
      THREE.MathUtils.lerp(rawElbLY, -0.88, nhElbBlend),
      THREE.MathUtils.lerp(rawElbLZ, -0.44, nhElbBlend)
    );
    _skTmp2.set(
      THREE.MathUtils.lerp(rawElbRX, -0.18, nhElbBlend),
      THREE.MathUtils.lerp(rawElbRY, -0.88, nhElbBlend),
      THREE.MathUtils.lerp(rawElbRZ, -0.44, nhElbBlend)
    );
    if (!wasInit) {
      this.sm.elbowPoleL.copy(_skTmp1);
      this.sm.elbowPoleR.copy(_skTmp2);
    } else {
      smoothVec3(this.sm.elbowPoleL, _skTmp1, 13.5, hdt);
      smoothVec3(this.sm.elbowPoleR, _skTmp2, 13.5, hdt);
    }
    const elbowRefQ = nhElbBlend > 0.65 ? this.slopeGroup.quaternion : gripRefQ;
    _skElbowL.copy(this.sm.elbowPoleL).applyQuaternion(elbowRefQ).normalize();
    _skElbowR.copy(this.sm.elbowPoleR).applyQuaternion(elbowRefQ).normalize();

    this._solveArmIK('Left', _skGripLW, _skElbowL, gripDirL, curlL, true, gripRefQ);
    this._solveArmIK('Right', _skGripRW, _skElbowR, gripDirR, curlR, true, gripRefQ);
  }

  // ============================================================================
  // EXACT ZERO-TWIST, TRUE ZERO-GC 2-BONE LIMB SOLVERS (PRE-CACHED BONE TABLES!)
  // ============================================================================
  _solveLegIK(side, targetWorld, poleWorld, stanceYaw, isForwardFoot, anklePitch = 0, refQuat = null) {
    const L = this.limbBones[side];
    if (!L || !L.upLeg || !L.leg || !L.foot) return;

    L.upLeg.getWorldPosition(_skHipW);
    solveTwoBoneMid(_skHipW, targetWorld, this.legL1, this.legL2, poleWorld, _skMidW);

    _vDir1.subVectors(_skMidW, _skHipW).normalize();
    _vDir2.subVectors(_skMidW, targetWorld).normalize();
    _vBisect.addVectors(_vDir1, _vDir2);
    if (_vBisect.lengthSq() < 1e-4) _vBisect.copy(poleWorld);
    else _vBisect.normalize();

    aimBoneWithTwist(L.upLeg, L.leg, _vC.subVectors(_skMidW, _skHipW), L.upLegAxis, _vBisect, 1.0, L.foot);
    L.leg.getWorldPosition(_skMidW);
    aimBoneWithTwist(L.leg, L.foot, _vC.subVectors(targetWorld, _skMidW), L.legAxis, _vBisect, 1.0, L.toe);

    if (L.toe) {
      const qRef = refQuat || this.slopeGroup.quaternion;
      const flatSlopeY = (this.restFootSlopeY || -0.63) + anklePitch;
      if (isForwardFoot) _skFootDir.set(0, flatSlopeY, 1);
      else _skFootDir.set(Math.sin(stanceYaw), flatSlopeY, Math.cos(stanceYaw));
      _skFootDir.applyQuaternion(qRef).normalize();
      _skFootUp.set(0, 1, 0).applyQuaternion(qRef).normalize();
      aimBoneWithTwist(L.foot, L.toe, _skFootDir, L.footUpAxis, _skFootUp, 0.94);
    }
  }

  _solveArmIK(side, targetWorld, poleWorld, handAimWorld, fingerCurl = 0.4, isBmxGrip = false, refQuat = null) {
    const L = this.limbBones[side];
    if (!L || !L.arm || !L.foreArm || !L.hand) return;

    L.arm.getWorldPosition(_skHipW);
    solveTwoBoneMid(_skHipW, targetWorld, this.armL1, this.armL2, poleWorld, _skMidW);

    _vDir1.subVectors(_skMidW, _skHipW).normalize();
    _vDir2.subVectors(_skMidW, targetWorld).normalize();
    _vBisect.addVectors(_vDir1, _vDir2);
    if (_vBisect.lengthSq() < 1e-4) _vBisect.copy(poleWorld);
    else _vBisect.normalize();

    aimBoneWithTwist(L.arm, L.foreArm, _vC.subVectors(_skMidW, _skHipW), L.armAxis, _vBisect, 1.0, L.hand);
    L.foreArm.getWorldPosition(_skMidW);
    aimBoneWithTwist(L.foreArm, L.hand, _vC.subVectors(targetWorld, _skMidW), L.foreArmAxis, _vBisect, 1.0, L.mid1);

    if (handAimWorld && L.mid1) {
      const qRef = refQuat || this.slopeGroup.quaternion;
      _skPalmDown.set(0, -1, 0).applyQuaternion(qRef).normalize();
      aimBoneWithTwist(L.hand, L.mid1, handAimWorld, L.palmAxis, _skPalmDown, 0.96);
    }

    const curlAmt = isBmxGrip ? fingerCurl : fingerCurl * 0.35;
    const fingers = L.fingers;
    for (let i = 0; i < fingers.length; i++) {
      const f = fingers[i];
      _qRot.setFromAxisAngle(f.axis, curlAmt * f.mul);
      f.bone.quaternion.multiply(_qRot);
    }
    if (L.thumbSegs && L.thumbSegs.length > 0) {
      for (let i = 0; i < L.thumbSegs.length; i++) {
        const ts = L.thumbSegs[i];
        _qRot.setFromAxisAngle(ts.axis, curlAmt * ts.mul);
        ts.bone.quaternion.multiply(_qRot);
      }
    } else if (L.thumb1) {
      addLocalBoneEuler(L.thumb1, curlAmt * 0.45, 0, -L.sgn * curlAmt * 0.35);
    }
  }

  _updateSparks(dt, phys) {
    // True world-space inertial particle motion: subtract root delta each frame so sparks & dust trail behind naturally!
    if (this._hasPrevRootPos) {
      _deltaRoot.subVectors(phys.pos, this._prevRootPos);
      // Clear particles cleanly on session-marker / map teleports so sparks never streak across the park!
      if (_deltaRoot.lengthSq() > 25) {
        for (let i = 0; i < this.sparks.length; i++) { this.sparks[i].life = 0; this.sparks[i].mesh.visible = false; }
        for (let i = 0; i < this.dust.length; i++) { this.dust[i].life = 0; this.dust[i].mesh.visible = false; }
        _deltaRoot.set(0, 0, 0);
      }
    } else {
      _deltaRoot.set(0, 0, 0);
      this._hasPrevRootPos = true;
    }
    this._prevRootPos.copy(phys.pos);

    const g = phys.grind;
    const emitSpark = phys.state === 'GRIND' && g && g.spline && g.spline.isMetal && !g.isStall && (g.speed || 0) > 1.2;
    const contactX = emitSpark ? (-(g.rightX || 0) * (g.curLatOffset || 0)) : 0;
    const contactY = emitSpark ? Math.max(0.02, -(g.curYOffset || 0)) : 0.04;
    const contactZ = emitSpark ? (-(g.rightZ || 0) * (g.curLatOffset || 0)) : 0;

    for (let i = 0; i < this.sparks.length; i++) {
      const sp = this.sparks[i];
      if (sp.life > 0) {
        sp.life -= dt;
        sp.vel.y -= 13.5 * dt;
        sp.mesh.position.sub(_deltaRoot).addScaledVector(sp.vel, dt);
        const sFrac = Math.max(0.05, sp.life / sp.maxLife);
        sp.mesh.scale.set(sFrac, sFrac, 0.5 + sFrac * 0.9);
        // Orient elongated spark streak along its true 3D flight velocity!
        const vLen = sp.vel.length();
        if (vLen > 0.2) {
          _vFrom.copy(sp.vel).multiplyScalar(1 / vLen);
          sp.mesh.quaternion.setFromUnitVectors(_zAxis, _vFrom);
        }
        if (sp.life <= 0) sp.mesh.visible = false;
      } else if (emitSpark && Math.random() < 0.52) {
        sp.maxLife = 0.14 + Math.random() * 0.18;
        sp.life = sp.maxLife;
        sp.mesh.visible = true;
        sp.mesh.scale.set(1, 1, 1);
        sp.mesh.position.set(
          contactX + (Math.random() - 0.5) * 0.08,
          contactY + (Math.random() - 0.5) * 0.04,
          contactZ + (Math.random() - 0.5) * 0.18
        );
        sp.vel.set(
          -phys.vel.x * 0.25 + (Math.random() - 0.5) * 2.4,
          1.2 + Math.random() * 2.2,
          -phys.vel.z * 0.25 + (Math.random() - 0.5) * 2.4
        );
      }
    }

    // Tire skid / powerslide dust particles spawned at TRUE rear tire/truck contact patch & trailing in world space!
    const slipEmit = phys.state === 'GROUND' && (
      (phys.rearSlideAmt || 0) > 0.25 || (phys.fixieSkidAmt || 0) > 0.25 || phys.fakieSliderActive || Math.abs(phys.slipAngle || 0) > 0.35
    ) && phys.vel.length() > 2.2;
    const rearPatchZ = (this.mode === 'SKATE' || this.mode === 'SKATE3') ? -0.23 : (this.bmx.activeSpec ? this.bmx.activeSpec.rearZ : -0.36);
    for (let i = 0; i < this.dust.length; i++) {
      const d = this.dust[i];
      if (d.life > 0) {
        d.life -= dt;
        d.vel.multiplyScalar(Math.exp(-3.2 * dt));
        d.vel.y += 0.42 * dt;
        d.mesh.position.sub(_deltaRoot).addScaledVector(d.vel, dt);
        const p = 1.0 - Math.max(0, d.life / d.maxLife);
        const sc = 0.65 + p * 1.9;
        d.mesh.scale.setScalar(sc * (1.0 - p * 0.65));
        if (d.life <= 0) d.mesh.visible = false;
      } else if (slipEmit && Math.random() < 0.42) {
        d.maxLife = 0.30 + Math.random() * 0.24;
        d.life = d.maxLife;
        d.mesh.visible = true;
        d.mesh.scale.setScalar(0.65);
        _skTmp1.set((Math.random() - 0.5) * 0.12, 0.05, rearPatchZ + (Math.random() - 0.5) * 0.10).applyQuaternion(this.slopeGroup.quaternion);
        d.mesh.position.copy(_skTmp1);
        d.vel.set((Math.random() - 0.5) * 0.9, 0.35 + Math.random() * 0.55, (Math.random() - 0.5) * 0.9);
      }
    }
  }
}
