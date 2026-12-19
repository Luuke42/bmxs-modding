// Multi-Bike Realistic 3D Bicycle Rig:
//   1. BMX   -- 20" Street BMX (21" Top Tube, 9" Rise x 28" Wide Bars, 2.5" Fat Tires, Slammed Pivotal Seat, 4 Pegs)
//              Upgrades asynchronously with real Stolen E-Train v2 GLB, KHE MAC2+ 2.5" scaled tires & Odyssey Aitken seat!
//   2. MTB   -- 26" Hardtail Dirt-Jump / Park Mountainbike (Working 100mm Telescoping Suspension Fork, Rigid Hardtail Rear,
//              26"x2.35" Knobby Tires, 160mm Disc Rotors & Calipers, 760mm Wide MTB Riser Bars, Low DJ Saddle)
//   3. FIXIE -- 700c Street Fixed-Gear Track Bike (Horizontal Steel Track Frame, 45mm Deep Aero Rims, 28mm Slick Tires,
//              48T Chainring + Locked Fixed Cog Crank Drivetrain, 560mm Street Riser Bars, Brakeless)
// Guaranteed mathematically exact y = 0.000 m tire contact on all 3 bikes!
import * as THREE from 'three';

const BIKE_SPECS = {
  BMX: {
    wheelRadius: 0.262,    // 20" x 2.50" chunky street tires (outer radius 262 mm)
    rearZ: -0.3550,
    frontZ: 0.5470,        // Exact 21.0" street BMX wheelbase (0.902 m) with 76.0 deg head angle & compact 309mm street fork!
    htOrigin: new THREE.Vector3(0, 0.6191, 0.4289),
    headAngle: THREE.MathUtils.degToRad(14.01), // True 76.0 deg Street BMX Headtube Angle (matches Stolen E-Train v2 @ 3.6 deg!)
    bbPos: [0, 0.3008, -0.0119], // Authentic 11.8" BMX bottom bracket height!
    hasSuspension: false,
    fixedGear: false,
  },
  BMX24: {
    wheelRadius: 0.305,    // 24" x 2.30" street/park cruiser BMX tires
    rearZ: -0.3900,
    frontZ: 0.6150,        // 21.75" cruiser top tube -> wheelbase 1.005 m
    htOrigin: new THREE.Vector3(0, 0.6550, 0.4550),
    headAngle: THREE.MathUtils.degToRad(17.5), // 72.5 deg cruiser head angle
    bbPos: [0, 0.3380, -0.0180],
    hasSuspension: false,
    fixedGear: false,
  },
  MTB: {
    wheelRadius: 0.330,    // 26" x 2.35" knobby dirt-jump tires
    rearZ: -0.4050,
    frontZ: 0.6550,        // 1.060 m dirt-jump hardtail wheelbase
    htOrigin: new THREE.Vector3(0, 0.7250, 0.4380),
    headAngle: THREE.MathUtils.degToRad(21.5), // 68.5 deg DJ head angle
    bbPos: [0, 0.3420, -0.0220],
    hasSuspension: true,
    fixedGear: false,
  },
  FIXIE: {
    wheelRadius: 0.350,    // 700 x 28c track wheels
    rearZ: -0.4100,
    frontZ: 0.5900,        // 1.000 m tight track wheelbase
    htOrigin: new THREE.Vector3(0, 0.7720, 0.4380),
    headAngle: THREE.MathUtils.degToRad(16.5), // 73.5 deg sharp track head angle
    bbPos: [0, 0.3360, -0.0260],
    hasSuspension: false,
    fixedGear: true,
  },
};

const FRAME_GEO_PRESETS = {
  BMX: {
    street_short:   { sz: 0.94, sy: 0.95 },
    allround:       { sz: 1.00, sy: 1.00 },
    park_long:      { sz: 1.06, sy: 0.97 },
    tall_standover: { sz: 1.03, sy: 1.09 },
  },
  BMX24: {
    compact: { sz: 0.95, sy: 0.96 },
    std:     { sz: 1.00, sy: 1.00 },
    long:    { sz: 1.06, sy: 1.04 },
  },
  MTB: {
    dj:       { sz: 0.94, sy: 0.95 },
    trail:    { sz: 1.00, sy: 1.00 },
    freeride: { sz: 1.07, sy: 1.05 },
  },
  FIXIE: {
    crit: { sz: 0.95, sy: 0.96 },
    std:  { sz: 1.00, sy: 1.00 },
    long: { sz: 1.06, sy: 1.05 },
  },
};

const BAR_HEIGHT_PRESETS = {
  BMX:   { '7.5': -0.044, '8.5': -0.018, '9.0': 0.0, '9.75': 0.026, '10.5': 0.055 },
  BMX24: { low: -0.036, std: 0.0, tall: 0.042 },
  MTB:   { low: -0.030, std: 0.0, tall: 0.045 },
  FIXIE: { low: -0.038, std: 0.0, tall: 0.042 },
};

// Photorealistic Metallic / Matte Finish Presets for Chromoly Frames & CNC Hardware
const METAL_FINISH_PRESETS = {
  matte: {
    metalness: 0.08,
    roughness: 0.84,
    clearcoat: 0.0,
    clearcoatRoughness: 0.80,
    envMapIntensity: 0.45,
    normalKey: 'matteNormal',
    roughKey: 'matteRough',
    normalScale: 0.34,
  },
  satin: {
    metalness: 0.72,
    roughness: 0.36,
    clearcoat: 0.24,
    clearcoatRoughness: 0.30,
    envMapIntensity: 1.35,
    normalKey: 'brushedNormal',
    roughKey: 'brushedRough',
    normalScale: 0.26,
  },
  metallic: {
    metalness: 0.90,
    roughness: 0.18,
    clearcoat: 1.0,
    clearcoatRoughness: 0.06,
    envMapIntensity: 2.15,
    normalKey: 'flakeNormal',
    roughKey: 'flakeRough',
    normalScale: 0.20,
  },
  raw: {
    metalness: 0.95,
    roughness: 0.26,
    clearcoat: 0.46,
    clearcoatRoughness: 0.20,
    envMapIntensity: 1.88,
    normalKey: 'brushedNormal',
    roughKey: 'brushedRough',
    normalScale: 0.36,
  },
  chrome: {
    metalness: 0.99,
    roughness: 0.05,
    clearcoat: 1.0,
    clearcoatRoughness: 0.03,
    envMapIntensity: 2.25,
    normalKey: null,
    roughKey: null,
    normalScale: 0.0,
  },
};

let _cachedPbrTextures = null;
function _makeDeterministicHash(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function _buildHeightToNormalAndRough(size, heightFn, roughFn, normalStrength = 2.0, repeat = 4) {
  if (typeof document === 'undefined') return { normal: null, rough: null };
  const heights = new Float32Array(size * size);
  const roughs = new Uint8Array(size * size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const idx = y * size + x;
      heights[idx] = heightFn(x, y, size);
      roughs[idx] = Math.max(0, Math.min(255, Math.round(roughFn(x, y, size) * 255)));
    }
  }
  const nCanvas = document.createElement('canvas');
  nCanvas.width = size;
  nCanvas.height = size;
  const nCtx = nCanvas.getContext('2d');
  const nImg = nCtx.createImageData(size, size);
  const nd = nImg.data;

  const rCanvas = document.createElement('canvas');
  rCanvas.width = size;
  rCanvas.height = size;
  const rCtx = rCanvas.getContext('2d');
  const rImg = rCtx.createImageData(size, size);
  const rd = rImg.data;

  for (let y = 0; y < size; y++) {
    const ym = (y - 1 + size) & (size - 1);
    const yp = (y + 1) & (size - 1);
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) & (size - 1);
      const xp = (x + 1) & (size - 1);
      const dX = (heights[y * size + xp] - heights[y * size + xm]) * normalStrength;
      const dY = (heights[yp * size + x] - heights[ym * size + x]) * normalStrength;
      let nx = -dX;
      let ny = -dY;
      let nz = 1.0;
      const invLen = 1.0 / Math.hypot(nx, ny, nz);
      nx *= invLen; ny *= invLen; nz *= invLen;
      const p = (y * size + x) * 4;
      nd[p] = Math.round((nx * 0.5 + 0.5) * 255);
      nd[p + 1] = Math.round((ny * 0.5 + 0.5) * 255);
      nd[p + 2] = Math.round((nz * 0.5 + 0.5) * 255);
      nd[p + 3] = 255;

      const rv = roughs[y * size + x];
      rd[p] = rv; rd[p + 1] = rv; rd[p + 2] = rv; rd[p + 3] = 255;
    }
  }
  nCtx.putImageData(nImg, 0, 0);
  rCtx.putImageData(rImg, 0, 0);

  const normal = new THREE.CanvasTexture(nCanvas);
  normal.wrapS = normal.wrapT = THREE.RepeatWrapping;
  normal.repeat.set(repeat, repeat);
  normal.colorSpace = THREE.NoColorSpace;

  const rough = new THREE.CanvasTexture(rCanvas);
  rough.wrapS = rough.wrapT = THREE.RepeatWrapping;
  rough.repeat.set(repeat, repeat);
  rough.colorSpace = THREE.NoColorSpace;
  return { normal, rough };
}

function getBmxPbrTextures() {
  if (_cachedPbrTextures) return _cachedPbrTextures;
  if (typeof document === 'undefined') {
    _cachedPbrTextures = {};
    return _cachedPbrTextures;
  }
  const N = 256;
  const randA = _makeDeterministicHash(4201);
  const gridA = new Float32Array(N * N);
  for (let i = 0; i < gridA.length; i++) gridA[i] = randA();

  const randB = _makeDeterministicHash(7717);
  const gridB = new Float32Array(N * N);
  for (let i = 0; i < gridB.length; i++) gridB[i] = randB();

  // 1) Matte powder-coat micro-grain (subtle bead-blasted texture, matte light scatter)
  const matte = _buildHeightToNormalAndRough(
    N,
    (x, y, s) => {
      const i = y * s + x;
      const low = 0.25 * (gridA[i] + gridA[((y >> 1) * s) + (x >> 1)] + gridA[(((y + 1) & (s - 1)) * s) + x] + gridA[(y * s) + ((x + 1) & (s - 1))]);
      return low * 0.65 + gridA[i] * 0.35;
    },
    (x, y, s) => 0.84 + (gridA[y * s + x] - 0.5) * 0.16,
    1.35,
    6
  );

  // 2) Anisotropic brushed steel / CNC satin grain
  const rowBias = new Float32Array(N);
  for (let y = 0; y < N; y++) rowBias[y] = randB();
  const brushed = _buildHeightToNormalAndRough(
    N,
    (x, y, s) => {
      const streak = rowBias[y] * 0.62 + rowBias[(y + 1) & (s - 1)] * 0.23;
      const micro = gridB[y * s + ((x >> 2) & (s - 1))] * 0.15;
      return streak + micro;
    },
    (x, y, s) => 0.76 + (rowBias[y] - 0.5) * 0.24 + (gridB[y * s + x] - 0.5) * 0.08,
    1.6,
    5
  );

  // 3) Automotive metallic paint micro-flake sparkle
  const flake = _buildHeightToNormalAndRough(
    N,
    (x, y, s) => {
      const g = gridA[y * s + x];
      return g > 0.72 ? (g - 0.72) * 3.2 : g * 0.18;
    },
    (x, y, s) => {
      const g = gridA[y * s + x];
      return g > 0.78 ? 0.62 : 0.94 + (g - 0.5) * 0.10;
    },
    1.15,
    8
  );

  // 4) Injection-molded Nylon / Fiberglass plastic pedal micro-pebble grain
  const nylon = _buildHeightToNormalAndRough(
    N,
    (x, y, s) => {
      const sx = (x >> 1) & (s - 1);
      const sy = (y >> 1) & (s - 1);
      return gridB[sy * s + sx] * 0.55 + gridA[y * s + x] * 0.45;
    },
    (x, y, s) => 0.78 + (gridB[y * s + x] - 0.5) * 0.22,
    1.85,
    8
  );

  // 5) Soft Kraton rubber mushroom-ribbed grip surface
  const grip = _buildHeightToNormalAndRough(
    N,
    (x, y, s) => {
      const rib = Math.sin((x / s) * Math.PI * 2 * 24) * 0.36;
      const micro = (gridA[y * s + x] - 0.5) * 0.42;
      return 0.5 + rib + micro;
    },
    (x, y, s) => 0.90 + (gridA[y * s + x] - 0.5) * 0.14,
    2.4,
    6
  );

  // 6) Vulcanized street rubber tire compound (matte micro-knurling + chalky rubber roughness)
  const tireRubber = _buildHeightToNormalAndRough(
    N,
    (x, y, s) => {
      const u = (x / s) * 16;
      const v = (y / s) * 16;
      const knurl = (Math.sin(u * Math.PI * 2) * Math.sin(v * Math.PI * 2)) * 0.28;
      const micro = (gridB[y * s + x] - 0.5) * 0.48;
      return 0.5 + knurl + micro;
    },
    (x, y, s) => 0.88 + (gridB[y * s + x] - 0.5) * 0.16,
    2.2,
    8
  );

  _cachedPbrTextures = {
    matteNormal: matte.normal,
    matteRough: matte.rough,
    brushedNormal: brushed.normal,
    brushedRough: brushed.rough,
    flakeNormal: flake.normal,
    flakeRough: flake.rough,
    nylonNormal: nylon.normal,
    nylonRough: nylon.rough,
    gripNormal: grip.normal,
    gripRough: grip.rough,
    tireRubberNormal: tireRubber.normal,
    tireRubberRough: tireRubber.rough,
  };
  return _cachedPbrTextures;
}

function ensureBoxUVs(geo, tileScale = 12.0) {
  if (!geo || !geo.attributes || !geo.attributes.position || geo.attributes.uv) return;
  const pos = geo.attributes.position;
  if (!geo.attributes.normal) geo.computeVertexNormals();
  const nrm = geo.attributes.normal;
  const count = pos.count;
  const uvs = new Float32Array(count * 2);
  for (let i = 0; i < count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const ax = Math.abs(nrm ? nrm.getX(i) : 0);
    const ay = Math.abs(nrm ? nrm.getY(i) : 1);
    const az = Math.abs(nrm ? nrm.getZ(i) : 0);
    if (ay >= ax && ay >= az) {
      uvs[i * 2] = x * tileScale;
      uvs[i * 2 + 1] = z * tileScale;
    } else if (ax >= ay && ax >= az) {
      uvs[i * 2] = z * tileScale;
      uvs[i * 2 + 1] = y * tileScale;
    } else {
      uvs[i * 2] = x * tileScale;
      uvs[i * 2 + 1] = y * tileScale;
    }
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
}

function applyMetalFinish(mat, finishKey, tex) {
  if (!mat) return;
  const p = METAL_FINISH_PRESETS[finishKey] || METAL_FINISH_PRESETS.metallic;
  mat.metalness = p.metalness;
  mat.roughness = p.roughness;
  if ('clearcoat' in mat) {
    mat.clearcoat = p.clearcoat;
    mat.clearcoatRoughness = p.clearcoatRoughness;
  }
  mat.envMapIntensity = p.envMapIntensity;
  const nMap = (tex && p.normalKey) ? (tex[p.normalKey] || null) : null;
  const rMap = (tex && p.roughKey) ? (tex[p.roughKey] || null) : null;
  if (mat.normalMap !== nMap || mat.roughnessMap !== rMap) {
    mat.normalMap = nMap;
    mat.roughnessMap = rMap;
    mat.needsUpdate = true;
  }
  if (mat.normalScale) {
    mat.normalScale.set(p.normalScale, p.normalScale);
  }
}

function makePivotGroup(parent, px, py, pz) {
  const pivot = new THREE.Group();
  pivot.position.set(px, py, pz);
  const inner = new THREE.Group();
  inner.position.set(-px, -py, -pz);
  pivot.add(inner);
  parent.add(pivot);
  return { pivot, inner };
}

const FRAME_PITCH_RAD = THREE.MathUtils.degToRad(3.6);
const BMX_HT_TOP = [0, 0.6778, 0.4142];
const BMX_HT_BOT = [0, 0.5604, 0.4435];
const BMX_SEAT_CLAMP = [0, 0.5176, -0.0909];

function makeTube(p0, p1, rTop, rBot, mat, segs = 12) {
  const a = new THREE.Vector3(...p0);
  const b = new THREE.Vector3(...p1);
  const dir = new THREE.Vector3().subVectors(b, a);
  const len = dir.length();
  const geo = new THREE.CylinderGeometry(rTop, rBot, len, segs);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.copy(a).addScaledVector(dir, 0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function makeCurvedTube(points, radius, mat, tubularSegs = 36, radialSegs = 12) {
  const curve = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)), false, 'catmullrom', 0.28);
  const geo = new THREE.TubeGeometry(curve, tubularSegs, radius, radialSegs, false);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function mergeSimpleGeometries(geometries) {
  if (!geometries || geometries.length === 0) return new THREE.BufferGeometry();
  let totalVerts = 0;
  const nonIndexed = [];
  for (let i = 0; i < geometries.length; i++) {
    const src = geometries[i];
    if (src.index) {
      const g = src.toNonIndexed();
      src.dispose(); // Prevent indexed source geometry memory leak!
      nonIndexed.push(g);
      totalVerts += g.attributes.position.count;
    } else {
      nonIndexed.push(src);
      totalVerts += src.attributes.position.count;
    }
  }
  const positions = new Float32Array(totalVerts * 3);
  const normals = new Float32Array(totalVerts * 3);
  let offset = 0;
  for (let i = 0; i < nonIndexed.length; i++) {
    const g = nonIndexed[i];
    if (!g.attributes.normal) g.computeVertexNormals();
    const p = g.attributes.position.array;
    const n = g.attributes.normal.array;
    positions.set(p, offset);
    normals.set(n, offset);
    offset += p.length;
    g.dispose();
  }
  const merged = new THREE.BufferGeometry();
  merged.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  merged.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  return merged;
}

const _sharedWheelMats = {
  rotor: null,
  treadSmooth: null,
  treadKnobby: null,
  sidewalls: new Map(),
};
function _getSharedWheelMat(kind, colorHex) {
  if (kind === 'rotor') {
    if (!_sharedWheelMats.rotor) _sharedWheelMats.rotor = new THREE.MeshStandardMaterial({ color: 0xd6dce4, metalness: 0.92, roughness: 0.24 });
    return _sharedWheelMats.rotor;
  }
  if (kind === 'treadKnobby') {
    if (!_sharedWheelMats.treadKnobby) _sharedWheelMats.treadKnobby = new THREE.MeshStandardMaterial({ color: 0x1a1c20, roughness: 0.92, metalness: 0.0, envMapIntensity: 0.22 });
    return _sharedWheelMats.treadKnobby;
  }
  if (kind === 'treadSmooth') {
    if (!_sharedWheelMats.treadSmooth) _sharedWheelMats.treadSmooth = new THREE.MeshStandardMaterial({ color: 0x202328, roughness: 0.92, metalness: 0.0, envMapIntensity: 0.22 });
    return _sharedWheelMats.treadSmooth;
  }
  let m = _sharedWheelMats.sidewalls.get(colorHex);
  if (!m) {
    m = new THREE.MeshStandardMaterial({ color: colorHex, roughness: 0.88, metalness: 0.0, envMapIntensity: 0.24 });
    _sharedWheelMats.sidewalls.set(colorHex, m);
  }
  return m;
}

const _mPos = new THREE.Vector3();
const _mQuat = new THREE.Quaternion();
const _mScale = new THREE.Vector3(1, 1, 1);
const _mMat = new THREE.Matrix4();
const _mUp = new THREE.Vector3(0, 1, 0);
const _mEul = new THREE.Euler(0, 0, 0, 'XYZ');

function buildGenericWheel({
  outerRadius,
  tireTubeR,
  rimRadius,
  rimTubeR,
  rimDepthScale = 1.35,
  nSpokes = 24,
  nLugs = 32,
  lugSize = [0.044, 0.006, 0.015],
  knobby = false,
  sidewallColor = 0xe9e2d0,
  rimMat,
  hubMat,
  spokeMat,
  nippleMat,
  accentMat,
  tireMat,
  tanMat = null,
  isRear = false,
  discRotor = false,
  fixedCog = false,
  addFallbackTire = true,
}) {
  const g = new THREE.Group();

  // Alloy / aero rim
  const rimOuter = new THREE.Mesh(new THREE.TorusGeometry(rimRadius, rimTubeR, 12, 40), rimMat);
  rimOuter.rotation.y = Math.PI * 0.5;
  rimOuter.scale.set(1, 1, rimDepthScale);
  rimOuter.castShadow = true;
  g.add(rimOuter);

  // Merged Hub body + spoke flanges (3 -> 1 draw call!)
  const hubGeos = [];
  const hb = new THREE.CylinderGeometry(0.017, 0.017, 0.088, 16);
  hb.rotateZ(Math.PI * 0.5);
  hubGeos.push(hb);
  for (const fx of [-0.032, 0.032]) {
    const fl = new THREE.CylinderGeometry(0.028, 0.028, 0.006, 18);
    fl.rotateZ(Math.PI * 0.5);
    fl.translate(fx, 0, 0);
    hubGeos.push(fl);
  }
  const hubMesh = new THREE.Mesh(mergeSimpleGeometries(hubGeos), hubMat);
  hubMesh.castShadow = true;
  g.add(hubMesh);

  if (isRear) {
    const cogR = fixedCog ? 0.034 : 0.022;
    const driver = new THREE.Mesh(new THREE.CylinderGeometry(cogR, cogR, 0.014, 16), nippleMat);
    driver.rotation.z = Math.PI * 0.5;
    driver.position.x = -0.044;
    g.add(driver);
  }
  if (discRotor) {
    // Merged 160 mm stainless hydraulic brake rotor (shared material, 1 draw call!)
    const rotorMat = _getSharedWheelMat('rotor');
    const rDisc = new THREE.CylinderGeometry(0.080, 0.080, 0.003, 24);
    rDisc.rotateZ(Math.PI * 0.5);
    rDisc.translate(0.044, 0, 0);
    const rRing = new THREE.TorusGeometry(0.068, 0.005, 6, 24);
    rRing.rotateY(Math.PI * 0.5);
    rRing.translate(0.044, 0, 0);
    g.add(new THREE.Mesh(mergeSimpleGeometries([rDisc, rRing]), rotorMat));
  }

  // Merged laced stainless spokes (24-32 draw calls -> 2 draw calls: stainless + 2 accent!)
  const spokeR = rimRadius - rimTubeR * 0.8;
  const stdSpokeGeos = [];
  const accSpokeGeos = [];
  const pHub = new THREE.Vector3();
  const pRim = new THREE.Vector3();
  const dir = new THREE.Vector3();
  for (let i = 0; i < nSpokes; i++) {
    const ang = (i / nSpokes) * Math.PI * 2;
    const side = i % 2 === 0 ? 1 : -1;
    const crossDir = (Math.floor(i / 2) % 2 === 0 ? 1 : -1) * 0.24;
    pHub.set(side * 0.031, Math.sin(ang + crossDir) * 0.024, Math.cos(ang + crossDir) * 0.024);
    pRim.set(side * 0.004, Math.sin(ang) * spokeR, Math.cos(ang) * spokeR);
    dir.subVectors(pRim, pHub);
    const len = dir.length();
    const sg = new THREE.CylinderGeometry(0.0024, 0.0024, len, 5);
    _mPos.copy(pHub).addScaledVector(dir, 0.5);
    _mQuat.setFromUnitVectors(_mUp, dir.multiplyScalar(1 / len));
    _mScale.set(1, 1, 1);
    _mMat.compose(_mPos, _mQuat, _mScale);
    sg.applyMatrix4(_mMat);
    if (i === 0 || i === 1) accSpokeGeos.push(sg);
    else stdSpokeGeos.push(sg);
  }
  // Merge rim decal into accent spoke batch!
  const decalGeo = new THREE.BoxGeometry(0.024, 0.016, 0.058);
  decalGeo.translate(0, rimRadius, 0);
  accSpokeGeos.push(decalGeo);
  g.add(new THREE.Mesh(mergeSimpleGeometries(stdSpokeGeos), spokeMat));
  g.add(new THREE.Mesh(mergeSimpleGeometries(accSpokeGeos), accentMat));

  const valve = new THREE.Mesh(new THREE.CylinderGeometry(0.0032, 0.0032, 0.032, 6), nippleMat);
  valve.position.set(0, -(rimRadius - 0.020), 0);
  g.add(valve);

  // Merged 3D tread lugs (32-42 draw calls -> 1 draw call, shared material!)
  const treadLugMat = _getSharedWheelMat(knobby ? 'treadKnobby' : 'treadSmooth');
  const lugGeos = [];
  const rLug = outerRadius - lugSize[1] * 0.35;
  for (let i = 0; i < nLugs; i++) {
    const a = (i / nLugs) * Math.PI * 2;
    const lg = new THREE.BoxGeometry(lugSize[0], lugSize[1], lugSize[2]);
    _mPos.set(knobby ? (i % 2 === 0 ? 0.012 : -0.012) : 0, Math.sin(a) * rLug, Math.cos(a) * rLug);
    _mEul.set(Math.PI * 0.5 - a, (i % 2 === 0 ? 1 : -1) * (knobby ? 0.22 : 0.34), 0, 'XYZ');
    _mQuat.setFromEuler(_mEul);
    _mScale.set(1, 1, 1);
    _mMat.compose(_mPos, _mQuat, _mScale);
    lg.applyMatrix4(_mMat);
    lugGeos.push(lg);
  }
  // Merged sidewall hot-patch markers (kept inside fallbackTire so real KHE MAC2+ tires stay 100% clean!)
  const sidewallPatchMat = _getSharedWheelMat('sidewall', sidewallColor);
  const patchGeos = [];
  const patchR = rimRadius + (outerRadius - rimRadius) * 0.35;
  const patchX = Math.max(0.014, tireTubeR * 0.86);
  for (const ang of [0, Math.PI]) {
    for (const sx of [-patchX, patchX]) {
      const pg = new THREE.BoxGeometry(0.004, 0.014, 0.068);
      _mPos.set(sx, Math.sin(ang) * patchR, Math.cos(ang) * patchR);
      _mEul.set(-ang, 0, 0, 'XYZ');
      _mQuat.setFromEuler(_mEul);
      _mScale.set(1, 1, 1);
      _mMat.compose(_mPos, _mQuat, _mScale);
      pg.applyMatrix4(_mMat);
      patchGeos.push(pg);
    }
  }

  let fallbackTire = null;
  let tanwallMesh = null;
  if (addFallbackTire) {
    fallbackTire = new THREE.Group();
    const torusMajor = outerRadius - tireTubeR;
    const tire = new THREE.Mesh(new THREE.TorusGeometry(torusMajor, tireTubeR, 16, 40), tireMat);
    tire.rotation.y = Math.PI * 0.5;
    tire.castShadow = true;
    fallbackTire.add(tire);
    fallbackTire.add(new THREE.Mesh(mergeSimpleGeometries(lugGeos), treadLugMat));
    fallbackTire.add(new THREE.Mesh(mergeSimpleGeometries(patchGeos), sidewallPatchMat));
    if (tanMat) {
      const tanGeos = [];
      for (const sx of [-tireTubeR * 0.62, tireTubeR * 0.62]) {
        const wg = new THREE.TorusGeometry(rimRadius + 0.006, tireTubeR * 0.36, 10, 32);
        wg.rotateY(Math.PI * 0.5);
        wg.translate(sx, 0, 0);
        tanGeos.push(wg);
      }
      tanwallMesh = new THREE.Mesh(mergeSimpleGeometries(tanGeos), tanMat);
      fallbackTire.add(tanwallMesh);
    }
    g.add(fallbackTire);
  } else {
    g.add(new THREE.Mesh(mergeSimpleGeometries(lugGeos), treadLugMat));
    g.add(new THREE.Mesh(mergeSimpleGeometries(patchGeos), sidewallPatchMat));
  }
  return { group: g, fallbackTire, tanwallMesh, hubMesh };
}

// =============================================================================
// ADAPTIVE HALF-LINK BMX CHAIN + DYNAMIC CNC SPROCKET (19-30T) & REAR COG (8-13T)
// =============================================================================
const CHAIN_PITCH = 0.0127; // Authentic 1/2" (12.7 mm) BMX Half-Link chain pitch!
const BMX_CHAINLINE_X = -0.047;

function gearPitchRadius(teeth) {
  const t = Math.max(8, Math.min(48, Math.round(Number(teeth) || 25)));
  return CHAIN_PITCH / (2 * Math.sin(Math.PI / t));
}

function buildGearShape(teeth, pitchR, innerHoleR, addSpokes = false) {
  const shape = new THREE.Shape();
  const toothH = 0.0033;
  const valleyD = 0.0026;
  const rTip = pitchR + toothH;
  const rRoot = Math.max(innerHoleR + 0.0035, pitchR - valleyD);
  const step = (Math.PI * 2) / teeth;

  for (let i = 0; i < teeth; i++) {
    const a0 = i * step;
    const aRootL = a0 + step * 0.14;
    const aTipL  = a0 + step * 0.36;
    const aTipR  = a0 + step * 0.64;
    const aRootR = a0 + step * 0.86;
    const pts = [
      [Math.cos(a0) * rRoot, Math.sin(a0) * rRoot],
      [Math.cos(aRootL) * rRoot, Math.sin(aRootL) * rRoot],
      [Math.cos(aTipL) * rTip, Math.sin(aTipL) * rTip],
      [Math.cos(aTipR) * rTip, Math.sin(aTipR) * rTip],
      [Math.cos(aRootR) * rRoot, Math.sin(aRootR) * rRoot],
    ];
    for (let j = 0; j < pts.length; j++) {
      if (i === 0 && j === 0) shape.moveTo(pts[j][0], pts[j][1]);
      else shape.lineTo(pts[j][0], pts[j][1]);
    }
  }
  shape.closePath();

  // Central spindle bore
  const bore = new THREE.Path();
  bore.absarc(0, 0, innerHoleR, 0, Math.PI * 2, true);
  shape.holes.push(bore);

  // 5 machined CNC spoke windows for front BMX sprocket
  if (addSpokes && rRoot > 0.029) {
    const rWinIn = Math.max(innerHoleR + 0.0068, rRoot * 0.36);
    const rWinOut = rRoot - 0.0072;
    if (rWinOut - rWinIn > 0.0065) {
      const nSpokes = 5;
      const wStep = (Math.PI * 2) / nSpokes;
      const padA = 0.24;
      for (let s = 0; s < nSpokes; s++) {
        const aA = s * wStep + padA;
        const aB = (s + 1) * wStep - padA;
        const hole = new THREE.Path();
        const segs = 6;
        for (let k = 0; k <= segs; k++) {
          const a = aA + (aB - aA) * (k / segs);
          const px = Math.cos(a) * rWinOut;
          const py = Math.sin(a) * rWinOut;
          if (k === 0) hole.moveTo(px, py);
          else hole.lineTo(px, py);
        }
        for (let k = segs; k >= 0; k--) {
          const a = aA + (aB - aA) * (k / segs);
          hole.lineTo(Math.cos(a) * rWinIn, Math.sin(a) * rWinIn);
        }
        hole.closePath();
        shape.holes.push(hole);
      }
    }
  }
  return shape;
}

function buildCncSprocketMesh(teeth, bodyMat, boltMat) {
  const t = Math.max(19, Math.min(30, Math.round(Number(teeth) || 25)));
  const pitchR = gearPitchRadius(t);
  const g = new THREE.Group();
  const thick = 0.0048;
  const shape = buildGearShape(t, pitchR, 0.0112, true);
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: thick,
    bevelEnabled: true,
    bevelThickness: 0.0008,
    bevelSize: 0.0007,
    bevelSegments: 2,
    curveSegments: 10,
  });
  geo.translate(0, 0, -thick * 0.5);
  geo.rotateY(Math.PI * 0.5);
  ensureBoxUVs(geo, 6.0);
  const disc = new THREE.Mesh(geo, bodyMat);
  disc.castShadow = true;
  disc.receiveShadow = true;
  g.add(disc);

  // Machined 19mm spindle hat washer + stainless crank drive bolt
  const hatGeo = new THREE.CylinderGeometry(0.0145, 0.0145, 0.0076, 18);
  hatGeo.rotateZ(Math.PI * 0.5);
  const hat = new THREE.Mesh(hatGeo, boltMat);
  g.add(hat);

  const boltDist = Math.min(pitchR - 0.011, 0.026);
  const boltGeo = new THREE.CylinderGeometry(0.0046, 0.0046, 0.011, 8);
  boltGeo.rotateZ(Math.PI * 0.5);
  const bolt = new THREE.Mesh(boltGeo, boltMat);
  bolt.position.set(-0.002, 0, -boltDist);
  g.add(bolt);
  return g;
}

function buildRearDriverMesh(teeth, driverMat) {
  const t = Math.max(8, Math.min(13, Math.round(Number(teeth) || 9)));
  const pitchR = gearPitchRadius(t);
  const g = new THREE.Group();
  const thick = 0.0044;
  const shape = buildGearShape(t, pitchR, 0.0076, false);
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: thick,
    bevelEnabled: true,
    bevelThickness: 0.0006,
    bevelSize: 0.0005,
    bevelSegments: 1,
    curveSegments: 8,
  });
  geo.translate(0, 0, -thick * 0.5);
  geo.rotateY(Math.PI * 0.5);
  ensureBoxUVs(geo, 18.0);
  const cog = new THREE.Mesh(geo, driverMat);
  cog.castShadow = true;
  g.add(cog);

  // Hardened driver barrel + 14mm rear chromoly axle protruding cleanly through hub
  const barrel = new THREE.CylinderGeometry(Math.max(0.011, pitchR - 0.0045), Math.max(0.011, pitchR - 0.0045), 0.011, 16);
  barrel.rotateZ(Math.PI * 0.5);
  const barrelMesh = new THREE.Mesh(barrel, driverMat);
  barrelMesh.position.x = 0.002;
  g.add(barrelMesh);
  return g;
}

let _sharedHalfLinkPlateGeo = null;
let _sharedHalfLinkPinGeo = null;

function getHalfLinkGeometries() {
  if (_sharedHalfLinkPlateGeo && _sharedHalfLinkPinGeo) {
    return { plateGeo: _sharedHalfLinkPlateGeo, pinGeo: _sharedHalfLinkPinGeo };
  }
  const L = CHAIN_PITCH; // 0.0127 m per half-link
  const plateGeos = [];
  // Iconic Shadow Interlock / Cult Half-Link stepped S-bend plates (wide rear tail -> angled S-step -> narrow front nose!)
  // Rear tail sits at x = +-0.0046 (outer width 10.6 mm) wrapping cleanly OVER preceding link's narrow front nose at x = +-0.0033 (width 7.8 mm)!
  const plateT = 0.0014;
  const hEnd = 0.0076;
  const hMid = 0.0064;
  for (const side of [-1, 1]) {
    const xWide = side * 0.00465;
    const xNarr = side * 0.00325;
    const xStep = (xWide + xNarr) * 0.5;
    // 1. Wide rear lobe around pin 0 (z = -0.0024 .. +0.0044)
    const rearLobe = new THREE.BoxGeometry(plateT, hEnd, 0.0066);
    rearLobe.translate(xWide, 0, 0.0011);
    plateGeos.push(rearLobe);
    // 2. Angled S-bend joggle bridge (z = +0.0038 .. +0.0086)
    const stepBar = new THREE.BoxGeometry(plateT * 1.12, hMid, 0.0054);
    stepBar.rotateY(side * -0.28);
    stepBar.translate(xStep, 0, L * 0.49);
    plateGeos.push(stepBar);
    // 3. Narrow front nose around pin 1 (z = +0.0082 .. +0.0150)
    const frontNose = new THREE.BoxGeometry(plateT, hEnd * 0.96, 0.0064);
    frontNose.translate(xNarr, 0, L - 0.0010);
    plateGeos.push(frontNose);
  }
  _sharedHalfLinkPlateGeo = mergeSimpleGeometries(plateGeos);
  ensureBoxUVs(_sharedHalfLinkPlateGeo, 28.0);

  // Hardened steel roller + solid flush rivet pin centered at z = 0
  const roller = new THREE.CylinderGeometry(0.0036, 0.0036, 0.0052, 10);
  roller.rotateZ(Math.PI * 0.5);
  const pin = new THREE.CylinderGeometry(0.00165, 0.00165, 0.0114, 8);
  pin.rotateZ(Math.PI * 0.5);
  _sharedHalfLinkPinGeo = mergeSimpleGeometries([roller, pin]);
  ensureBoxUVs(_sharedHalfLinkPinGeo, 28.0);

  return { plateGeo: _sharedHalfLinkPlateGeo, pinGeo: _sharedHalfLinkPinGeo };
}

class AdaptiveHalfLinkChain {
  constructor(plateMat, pinMat, chainlineX = BMX_CHAINLINE_X) {
    this.chainlineX = chainlineX;
    this.maxLinks = 128;
    const { plateGeo, pinGeo } = getHalfLinkGeometries();
    this.group = new THREE.Group();
    this.plateInst = new THREE.InstancedMesh(plateGeo, plateMat, this.maxLinks);
    this.pinInst = new THREE.InstancedMesh(pinGeo, pinMat, this.maxLinks);
    this.plateInst.castShadow = true;
    this.plateInst.receiveShadow = true;
    this.plateInst.frustumCulled = false;
    this.pinInst.frustumCulled = false;
    this.group.add(this.plateInst, this.pinInst);

    this.frontTeeth = 25;
    this.rearTeeth = 9;
    this.frontRadius = gearPitchRadius(25);
    this.rearRadius = gearPitchRadius(9);
    this.chainstayLen = 0.345;
    this.loopLen = 0.90;
    this.numLinks = 71;
    this.phase = 0;

    // Cached closed-loop geometry parameters
    this._zf = 0; this._yf = 0;
    this._zr = 0; this._yr = 0;
    this._aTop = 0; this._aBot = 0;
    this._frontArc = Math.PI;
    this._rearArc = Math.PI;
    this._lTan = 0.34;
    this._lFront = 0.16;
    this._lRear = 0.06;
    this._fTopZ = 0; this._fTopY = 0;
    this._rTopZ = 0; this._rTopY = 0;
    this._fBotZ = 0; this._fBotY = 0;
    this._rBotZ = 0; this._rBotY = 0;
    this._pA = { z: 0, y: 0 };
    this._pB = { z: 0, y: 0 };
  }

  configure(bbY, bbZ, rearY, rearZ, frontTeeth, rearTeeth) {
    this.frontTeeth = Math.max(19, Math.min(30, Math.round(Number(frontTeeth) || 25)));
    this.rearTeeth = Math.max(8, Math.min(13, Math.round(Number(rearTeeth) || 9)));
    this.frontRadius = gearPitchRadius(this.frontTeeth);
    this.rearRadius = gearPitchRadius(this.rearTeeth);

    this._zf = bbZ;
    this._yf = bbY;
    this._zr = rearZ;
    this._yr = rearY;

    const dz = bbZ - rearZ;
    const dy = bbY - rearY;
    const D = Math.max(0.14, Math.hypot(dz, dy));
    this.chainstayLen = D;

    const Rf = this.frontRadius;
    const Rr = this.rearRadius;
    const phi = Math.atan2(dy, dz);
    const gamma = Math.asin(THREE.MathUtils.clamp((Rf - Rr) / D, -0.92, 0.92));

    const aTop = phi + Math.PI * 0.5 + gamma;
    const aBot = phi - Math.PI * 0.5 - gamma;
    this._aTop = aTop;
    this._aBot = aBot;
    this._frontArc = Math.PI + 2 * gamma;
    this._rearArc = Math.PI - 2 * gamma;

    this._fTopZ = bbZ + Rf * Math.cos(aTop);
    this._fTopY = bbY + Rf * Math.sin(aTop);
    this._rTopZ = rearZ + Rr * Math.cos(aTop);
    this._rTopY = rearY + Rr * Math.sin(aTop);

    this._fBotZ = bbZ + Rf * Math.cos(aBot);
    this._fBotY = bbY + Rf * Math.sin(aBot);
    this._rBotZ = rearZ + Rr * Math.cos(aBot);
    this._rBotY = rearY + Rr * Math.sin(aBot);

    this._lTan = Math.sqrt(Math.max(1e-5, D * D - (Rf - Rr) * (Rf - Rr)));
    this._lFront = Rf * this._frontArc;
    this._lRear = Rr * this._rearArc;
    this.loopLen = 2 * this._lTan + this._lFront + this._lRear;

    // Exact adaptive Half-Link count (12.7 mm per half-link!) for ANY chainstay length & gear combo!
    this.numLinks = Math.max(40, Math.min(this.maxLinks, Math.round(this.loopLen / CHAIN_PITCH)));
    this.plateInst.count = this.numLinks;
    this.pinInst.count = this.numLinks;
    this.phase = ((this.phase % this.loopLen) + this.loopLen) % this.loopLen;
    this._updateInstances();
  }

  _samplePoint(sRaw, out) {
    const L = this.loopLen;
    let s = ((sRaw % L) + L) % L;
    // Segment 1: Top tension run (Rear Top -> Front Top)
    if (s < this._lTan) {
      const u = s / this._lTan;
      out.z = this._rTopZ + (this._fTopZ - this._rTopZ) * u;
      out.y = this._rTopY + (this._fTopY - this._rTopY) * u;
      return;
    }
    s -= this._lTan;
    // Segment 2: Front sprocket wrap (aTop clockwise down through phi to aBot)
    if (s < this._lFront) {
      const u = s / this._lFront;
      const a = this._aTop - u * this._frontArc;
      out.z = this._zf + this.frontRadius * Math.cos(a);
      out.y = this._yf + this.frontRadius * Math.sin(a);
      return;
    }
    s -= this._lFront;
    // Segment 3: Bottom slack run (Front Bottom -> Rear Bottom, tiny realistic 1.5mm sag!)
    if (s < this._lTan) {
      const u = s / this._lTan;
      const sag = -0.0014 * Math.sin(u * Math.PI);
      out.z = this._fBotZ + (this._rBotZ - this._fBotZ) * u;
      out.y = this._fBotY + (this._rBotY - this._fBotY) * u + sag;
      return;
    }
    s -= this._lTan;
    // Segment 4: Rear driver cog wrap (aBot clockwise around back to aTop)
    const u = Math.min(1, s / Math.max(1e-5, this._lRear));
    const a = this._aBot - u * this._rearArc;
    out.z = this._zr + this.rearRadius * Math.cos(a);
    out.y = this._yr + this.rearRadius * Math.sin(a);
  }

  _updateInstances() {
    const N = this.numLinks;
    const step = this.loopLen / N;
    const pA = this._pA;
    const pB = this._pB;
    const cx = this.chainlineX;
    for (let i = 0; i < N; i++) {
      const s0 = this.phase + i * step;
      this._samplePoint(s0, pA);
      this._samplePoint(s0 + step, pB);
      const dy = pB.y - pA.y;
      const dz = pB.z - pA.z;
      const segLen = Math.max(0.004, Math.hypot(dy, dz));
      const rx = -Math.atan2(dy, dz);
      _mPos.set(cx, pA.y, pA.z);
      _mEul.set(rx, 0, 0);
      _mQuat.setFromEuler(_mEul);
      _mScale.set(1, 1, segLen / CHAIN_PITCH);
      _mMat.compose(_mPos, _mQuat, _mScale);
      this.plateInst.setMatrixAt(i, _mMat);

      _mScale.set(1, 1, 1);
      _mMat.compose(_mPos, _mQuat, _mScale);
      this.pinInst.setMatrixAt(i, _mMat);
    }
    this.plateInst.instanceMatrix.needsUpdate = true;
    this.pinInst.instanceMatrix.needsUpdate = true;
  }

  advance(dArc) {
    if (!Number.isFinite(dArc) || Math.abs(dArc) < 1e-5) return;
    const L = this.loopLen;
    this.phase = ((this.phase + dArc) % L + L) % L;
    this._updateInstances();
  }
}

function buildCrankAndPedals({ bbPos, crankLen, chainringR, rearZ, rearY, rearCogR, crankMat, ringMat, pedalMat, chainMat, addStraps = false }) {
  const container = new THREE.Group();

  const procBb = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.076, 16), pedalMat);
  procBb.rotation.z = Math.PI * 0.5;
  procBb.position.set(...bbPos);
  container.add(procBb);

  const procSprocket = new THREE.Group();
  const sprocket = new THREE.Mesh(new THREE.CylinderGeometry(chainringR, chainringR, 0.007, 28), ringMat);
  sprocket.rotation.z = Math.PI * 0.5;
  sprocket.position.set(-0.048, bbPos[1], bbPos[2]);
  sprocket.castShadow = true;
  procSprocket.add(sprocket);

  const sprocketInner = new THREE.Mesh(new THREE.TorusGeometry(chainringR * 0.68, 0.005, 8, 22), pedalMat);
  sprocketInner.rotation.y = Math.PI * 0.5;
  sprocketInner.position.set(-0.048, bbPos[1], bbPos[2]);
  procSprocket.add(sprocketInner);
  container.add(procSprocket);

  // Fallback static chain runs (hidden on BMX & BMX24 where real AdaptiveHalfLinkChain is active!)
  const procChain = new THREE.Group();
  procChain.add(
    makeTube([-0.046, bbPos[1] + chainringR * 0.92, bbPos[2] - 0.01], [-0.045, rearY + rearCogR, rearZ], 0.0046, 0.0046, chainMat, 6),
    makeTube([-0.046, bbPos[1] - chainringR * 0.92, bbPos[2] - 0.01], [-0.045, rearY - rearCogR, rearZ], 0.0046, 0.0046, chainMat, 6)
  );
  container.add(procChain);

  const crankPivot = new THREE.Group();
  crankPivot.position.set(...bbPos);
  container.add(crankPivot);

  const procCranks = new THREE.Group();
  procCranks.add(
    makeTube([0.068, 0, 0], [0.072, 0, crankLen], 0.010, 0.013, crankMat, 10),
    makeTube([-0.068, 0, 0], [-0.072, 0, -crankLen], 0.010, 0.013, crankMat, 10)
  );
  for (const sx of [-0.072, 0.072]) {
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.012, 12), ringMat);
    cap.rotation.z = Math.PI * 0.5;
    cap.position.set(sx, 0, 0);
    procCranks.add(cap);
  }
  crankPivot.add(procCranks);

  const pedGeo = new THREE.BoxGeometry(0.104, 0.020, 0.100);
  const leftPedalMesh = new THREE.Group();
  leftPedalMesh.position.set(0.125, 0, crankLen);
  const leftPedalFallback = new THREE.Mesh(pedGeo, pedalMat);
  leftPedalFallback.castShadow = true;
  leftPedalMesh.add(leftPedalFallback);
  crankPivot.add(leftPedalMesh);

  const rightPedalMesh = new THREE.Group();
  rightPedalMesh.position.set(-0.125, 0, -crankLen);
  const rightPedalFallback = new THREE.Mesh(pedGeo, pedalMat);
  rightPedalFallback.castShadow = true;
  rightPedalMesh.add(rightPedalFallback);
  crankPivot.add(rightPedalMesh);

  if (addStraps) {
    // Classic fixed-gear velcro foot retention straps
    const strapMat = new THREE.MeshStandardMaterial({ color: 0x1e2228, roughness: 0.88 });
    const strapGeo = new THREE.BoxGeometry(0.106, 0.018, 0.048);
    for (const pm of [leftPedalMesh, rightPedalMesh]) {
      const st = new THREE.Mesh(strapGeo, strapMat);
      st.position.set(0, 0.018, 0.008);
      pm.add(st);
    }
  }

  const leftPedalAnchor = new THREE.Object3D();
  leftPedalAnchor.position.set(0, 0.102, -0.028);
  leftPedalMesh.add(leftPedalAnchor);

  const rightPedalAnchor = new THREE.Object3D();
  rightPedalAnchor.position.set(0, 0.102, -0.028);
  rightPedalMesh.add(rightPedalAnchor);

  return {
    container, crankPivot, leftPedalMesh, rightPedalMesh, leftPedalAnchor, rightPedalAnchor,
    procBb, procSprocket, procChain, procCranks, leftPedalFallback, rightPedalFallback,
  };
}

function buildContactShadowTexture() {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 256;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(64, 128, 12, 64, 128, 62);
  g.addColorStop(0.0, 'rgba(0,0,0,0.52)');
  g.addColorStop(0.55, 'rgba(0,0,0,0.22)');
  g.addColorStop(1.0, 'rgba(0,0,0,0.0)');
  ctx.fillStyle = g;
  ctx.scale(1, 2);
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class BmxBikeRig {
  constructor() {
    this.root = new THREE.Group();
    this.bikeStyle = 'BMX';
    this.ankleToSole = 0.092;

    // Grounded contact shadow decal
    this.contactShadow = new THREE.Mesh(
      new THREE.PlaneGeometry(0.58, 1.58),
      new THREE.MeshBasicMaterial({
        map: buildContactShadowTexture(),
        transparent: true,
        depthWrite: false,
        opacity: 0.78,
      })
    );
    this.contactShadow.rotation.x = -Math.PI * 0.5;
    this.contactShadow.position.set(0, 0.008, 0.07);
    this.root.add(this.contactShadow);

    // Tilt/roll pivot at ground level (y = 0.000)
    this.tiltPivot = new THREE.Group();
    this.root.add(this.tiltPivot);

    // Headtube pivot (dynamically aligned to active bike's headtube origin & head angle!)
    this.headAnchor = new THREE.Group();
    this.tiltPivot.add(this.headAnchor);

    // 1) Frame Tailwhip Pivot
    this.frameSpinPivot = new THREE.Group();
    this.headAnchor.add(this.frameSpinPivot);
    this.frameUnTilt = new THREE.Group();
    this.frameSpinPivot.add(this.frameUnTilt);
    this.frameSpace = new THREE.Group();
    this.frameUnTilt.add(this.frameSpace);

    // 2) Bar/Fork Barspin Pivot
    this.barSpinPivot = new THREE.Group();
    this.headAnchor.add(this.barSpinPivot);
    this.barUnTilt = new THREE.Group();
    this.barSpinPivot.add(this.barUnTilt);
    this.barSpace = new THREE.Group();
    this.barUnTilt.add(this.barSpace);

    // Shared photorealistic PBR micro-textures & neutral hardware materials
    const pbrTex = getBmxPbrTextures();
    this._pbrTex = pbrTex;

    const kashimaMat = new THREE.MeshPhysicalMaterial({ color: 0xd9a74a, metalness: 0.94, roughness: 0.12, clearcoat: 0.65, clearcoatRoughness: 0.08, envMapIntensity: 1.75 });
    const chromeHardwareMat = new THREE.MeshPhysicalMaterial({
      color: 0xe8edf4, metalness: 0.97, roughness: 0.10, clearcoat: 0.85, clearcoatRoughness: 0.06, envMapIntensity: 1.85,
      normalMap: pbrTex.brushedNormal || null, normalScale: new THREE.Vector2(0.08, 0.08),
    });
    const darkHardwareMat = new THREE.MeshPhysicalMaterial({
      color: 0x1a1d22, metalness: 0.78, roughness: 0.30, clearcoat: 0.25, clearcoatRoughness: 0.28, envMapIntensity: 1.25,
      normalMap: pbrTex.brushedNormal || null, roughnessMap: pbrTex.brushedRough || null, normalScale: new THREE.Vector2(0.18, 0.18),
    });
    const spokeMat = new THREE.MeshStandardMaterial({ color: 0xd2d8e0, metalness: 0.94, roughness: 0.18, envMapIntensity: 1.55 });
    const tanWallBaseMat = new THREE.MeshPhysicalMaterial({
      color: 0xc29359, roughness: 0.90, metalness: 0.0, sheen: 0.16, sheenRoughness: 0.92, sheenColor: new THREE.Color(0xd9b382),
      envMapIntensity: 0.22, normalMap: pbrTex.tireRubberNormal || null, roughnessMap: pbrTex.tireRubberRough || null, normalScale: new THREE.Vector2(0.35, 0.35),
    });

    const makeBikeMaterials = (frameHex, accentHex, barHex, forkHex, rimHex, seatHex, crankHex, metalOpts = {}) => {
      const frameMat = new THREE.MeshPhysicalMaterial({ color: frameHex });
      const barsMat = new THREE.MeshPhysicalMaterial({ color: barHex });
      const forkMat = new THREE.MeshPhysicalMaterial({ color: forkHex });
      const rimsMat = new THREE.MeshPhysicalMaterial({ color: rimHex });
      const accentMat = new THREE.MeshPhysicalMaterial({ color: accentHex });
      const cranksMat = new THREE.MeshPhysicalMaterial({ color: crankHex });
      applyMetalFinish(frameMat, metalOpts.frameFinish || 'metallic', pbrTex);
      const pFin = metalOpts.partsFinish || 'metallic';
      applyMetalFinish(barsMat, pFin, pbrTex);
      applyMetalFinish(forkMat, pFin, pbrTex);
      applyMetalFinish(rimsMat, pFin, pbrTex);
      applyMetalFinish(accentMat, pFin, pbrTex);
      applyMetalFinish(cranksMat, pFin, pbrTex);
      return {
        frame: frameMat,
        bars: barsMat,
        fork: forkMat,
        // Authentic Kraton soft matte rubber grips (zero metallic shine, tactile rubber ribs & subtle velvet sheen!)
        grips: new THREE.MeshPhysicalMaterial({
          color: 0x141517,
          metalness: 0.0,
          roughness: 0.92,
          clearcoat: 0.0,
          sheen: 0.28,
          sheenRoughness: 0.86,
          sheenColor: new THREE.Color(0x3a3d42),
          envMapIntensity: 0.22,
          normalMap: pbrTex.gripNormal || null,
          roughnessMap: pbrTex.gripRough || null,
          normalScale: new THREE.Vector2(0.65, 0.65),
        }),
        // Injection-molded fiberglass-reinforced Nylon plastic pedals (authentic matte-satin composite!)
        pedals: new THREE.MeshPhysicalMaterial({
          color: 0x1d1f23,
          metalness: 0.0,
          roughness: 0.58,
          clearcoat: 0.14,
          clearcoatRoughness: 0.48,
          envMapIntensity: 0.48,
          normalMap: pbrTex.nylonNormal || null,
          roughnessMap: pbrTex.nylonRough || null,
          normalScale: new THREE.Vector2(0.42, 0.42),
        }),
        // Vulcanized matte street rubber tires (zero metallic shine, micro-knurled rubber grain & dry rubber scatter!)
        tires: new THREE.MeshPhysicalMaterial({
          color: 0x17181b,
          metalness: 0.0,
          roughness: 0.92,
          clearcoat: 0.0,
          sheen: 0.20,
          sheenRoughness: 0.92,
          sheenColor: new THREE.Color(0x42454a),
          envMapIntensity: 0.20,
          normalMap: pbrTex.tireRubberNormal || null,
          roughnessMap: pbrTex.tireRubberRough || null,
          normalScale: new THREE.Vector2(0.55, 0.55),
        }),
        rims: rimsMat,
        // Matte suede/vinyl stitched BMX saddle
        seat: new THREE.MeshPhysicalMaterial({
          color: seatHex,
          metalness: 0.0,
          roughness: 0.86,
          sheen: 0.34,
          sheenRoughness: 0.82,
          sheenColor: new THREE.Color(0x4a4540),
          envMapIntensity: 0.28,
          normalMap: pbrTex.matteNormal || null,
          roughnessMap: pbrTex.matteRough || null,
          normalScale: new THREE.Vector2(0.32, 0.32),
        }),
        // Scuffed CNC/Nylon street pegs
        pegs: new THREE.MeshPhysicalMaterial({
          color: 0x202226,
          metalness: 0.18,
          roughness: 0.52,
          clearcoat: 0.10,
          clearcoatRoughness: 0.48,
          envMapIntensity: 0.62,
          normalMap: pbrTex.nylonNormal || null,
          roughnessMap: pbrTex.nylonRough || null,
          normalScale: new THREE.Vector2(0.34, 0.34),
        }),
        accent: accentMat,
        cranks: cranksMat,
        // Hardened Half-Link BMX chain steel side plates
        chain: new THREE.MeshPhysicalMaterial({
          color: 0xc4cbd4,
          metalness: 0.92,
          roughness: 0.24,
          clearcoat: 0.35,
          clearcoatRoughness: 0.20,
          envMapIntensity: 1.65,
          normalMap: pbrTex.brushedNormal || null,
          roughnessMap: pbrTex.brushedRough || null,
          normalScale: new THREE.Vector2(0.18, 0.18),
        }),
      };
    };

    this.bikeMats = {
      BMX: makeBikeMaterials(0x5bc9a9, 0xe6a82e, 0xe8edf4, 0xe8edf4, 0x16181c, 0x1c1917, 0xe8edf4, { frameFinish: 'metallic', partsFinish: 'metallic' }),
      BMX24: makeBikeMaterials(0xb84a2a, 0xe6a82e, 0xe8edf4, 0xe8edf4, 0x16181c, 0x1c1917, 0xe8edf4, { frameFinish: 'metallic', partsFinish: 'metallic' }),
      MTB: makeBikeMaterials(0xd4451f, 0xf46a20, 0x1a1d22, 0xd4451f, 0x16181c, 0x1c1917, 0x1a1d22, { frameFinish: 'satin', partsFinish: 'matte' }),
      FIXIE: makeBikeMaterials(0x1c4587, 0xe8edf4, 0xe8edf4, 0x1c4587, 0x16181c, 0x1c1917, 0xe8edf4, { frameFinish: 'metallic', partsFinish: 'chrome' }),
    };
    this.frameMat = this.bikeMats.BMX.frame;
    this.bmx24FrameMat = this.bikeMats.BMX24.frame;
    this.mtbFrameMat = this.bikeMats.MTB.frame;
    this._lastSettings = null;
    this._bmxTextures = {};
    this._bmxRealTires = [];
    this._bmxRealSeatMat = null;
    this._bmxRealTireMat = null;
    this.darkHardwareMat = darkHardwareMat;
    this.chromeHardwareMat = chromeHardwareMat;
    this.frontTireSquash = 0;
    this.frontTireSquashV = 0;
    this.rearTireSquash = 0;
    this.rearTireSquashV = 0;

    // Non-rotating wheel-squash wrapper: allows real-time vertical tire contact-patch flattening
    // + sidewall bulge perpendicular to the ground even while the inner wheel spins at 50 rad/s!
    const wrapWheelSquash = (wheelGrp, parent, x, y, z) => {
      const sq = new THREE.Group();
      sq.position.set(x, y, z);
      wheelGrp.position.set(0, 0, 0);
      sq.add(wheelGrp);
      parent.add(sq);
      return sq;
    };

    this.variants = {};

    // =========================================================================
    // VARIANT 1: 20" STREET BMX (21" TT, 9"x28" BARS, 2.5" TIRES, SLAMMED SEAT)
    // =========================================================================
    {
      const S = BIKE_SPECS.BMX;
      const M = this.bikeMats.BMX;
      const frameGrp = new THREE.Group();
      const barGrp = new THREE.Group();
      this.frameSpace.add(frameGrp);
      this.barSpace.add(barGrp);
      const chassis = makePivotGroup(frameGrp, 0, S.wheelRadius, S.rearZ);

      // Fallback / Classic 21" TT frame (toggled vs real stolen_etrain_frame v1/v2)
      const fallbackFrame = new THREE.Group();
      const rearL = [0.056, S.wheelRadius, S.rearZ];
      const rearR = [-0.056, S.wheelRadius, S.rearZ];
      fallbackFrame.add(
        makeTube(BMX_HT_TOP, BMX_HT_BOT, 0.019, 0.019, M.frame, 14),
        makeTube(BMX_HT_TOP, BMX_SEAT_CLAMP, 0.0155, 0.0155, M.frame, 14),
        makeTube(BMX_HT_BOT, S.bbPos, 0.018, 0.018, M.frame, 14),
        makeTube(BMX_SEAT_CLAMP, S.bbPos, 0.0155, 0.0155, M.frame, 14),
        makeTube([0.032, S.bbPos[1], S.bbPos[2]], rearL, 0.011, 0.0085, M.frame, 10),
        makeTube([-0.032, S.bbPos[1], S.bbPos[2]], rearR, 0.011, 0.0085, M.frame, 10),
        makeTube([0.018, BMX_SEAT_CLAMP[1] - 0.02, BMX_SEAT_CLAMP[2] + 0.006], rearL, 0.0095, 0.008, M.frame, 10),
        makeTube([-0.018, BMX_SEAT_CLAMP[1] - 0.02, BMX_SEAT_CLAMP[2] + 0.006], rearR, 0.0095, 0.008, M.frame, 10)
      );
      chassis.inner.add(fallbackFrame);

      const realFrameV2Holder = new THREE.Group();
      const realFrameV1Holder = new THREE.Group();
      const realFrameStreetProHolder = new THREE.Group();
      const realFrameWandererHolder = new THREE.Group();
      realFrameV1Holder.visible = false;
      realFrameStreetProHolder.visible = false;
      realFrameWandererHolder.visible = false;
      chassis.inner.add(realFrameV2Holder, realFrameV1Holder, realFrameStreetProHolder, realFrameWandererHolder);

      // ADJUSTABLE PIVOTAL SEAT + TELESCOPING 25.4mm SEATPOST (default: parallel to top tube!)
      const seatPostPivot = new THREE.Group();
      seatPostPivot.position.set(BMX_SEAT_CLAMP[0], BMX_SEAT_CLAMP[1], BMX_SEAT_CLAMP[2]);
      chassis.inner.add(seatPostPivot);
      const seatClampCollar = new THREE.Mesh(new THREE.CylinderGeometry(0.0182, 0.0182, 0.016, 16), M.accent);
      seatClampCollar.castShadow = true;
      seatPostPivot.add(seatClampCollar);
      const seatPostTube = new THREE.Mesh(new THREE.CylinderGeometry(0.0124, 0.0124, 1.0, 16), darkHardwareMat);
      seatPostTube.castShadow = true;
      seatPostPivot.add(seatPostTube);

      const seatHolder = new THREE.Group();
      seatHolder.position.set(BMX_SEAT_CLAMP[0], BMX_SEAT_CLAMP[1] + 0.016, BMX_SEAT_CLAMP[2] - 0.006);
      seatHolder.rotation.x = -0.14; // Tilted back parallel to sloping BMX top tube!
      chassis.inner.add(seatHolder);
      const pivotalSeatHolder = new THREE.Group();
      const aitkenSeatHolder = new THREE.Group();
      aitkenSeatHolder.visible = false;
      seatHolder.add(pivotalSeatHolder, aitkenSeatHolder);
      const fallbackSeat = new THREE.Mesh(new THREE.BoxGeometry(0.128, 0.048, 0.232), M.seat);
      fallbackSeat.rotation.x = -0.22;
      fallbackSeat.castShadow = true;
      seatHolder.add(fallbackSeat);

      // Cranks, Dynamic CNC Sprocket (19-30T), Adaptive Half-Link Chain & Pedals
      const drive = buildCrankAndPedals({
        bbPos: S.bbPos,
        crankLen: 0.170,
        chainringR: gearPitchRadius(25),
        rearZ: S.rearZ,
        rearY: S.wheelRadius,
        rearCogR: gearPitchRadius(9),
        crankMat: M.cranks,
        ringMat: M.accent,
        pedalMat: M.pedals,
        chainMat: M.chain,
      });
      drive.procChain.visible = false;
      drive.procSprocket.visible = false;
      frameGrp.add(drive.container);

      const dynSprocketHolder = new THREE.Group();
      dynSprocketHolder.position.set(BMX_CHAINLINE_X, 0, 0);
      drive.crankPivot.add(dynSprocketHolder);

      const halfLinkChain = new AdaptiveHalfLinkChain(M.chain, chromeHardwareMat, BMX_CHAINLINE_X);
      frameGrp.add(halfLinkChain.group);

      // Rear 20" x 2.50" Fat Tire Wheel + Dynamic 8-13T Driver Cog + 2 Steel Pegs
      const rw = buildGenericWheel({
        outerRadius: S.wheelRadius,
        tireTubeR: 0.045,
        rimRadius: 0.194,
        rimTubeR: 0.014,
        nSpokes: 24,
        nLugs: 32,
        lugSize: [0.044, 0.006, 0.015],
        rimMat: M.rims, hubMat: M.accent, spokeMat, nippleMat: chromeHardwareMat, accentMat: M.accent, tireMat: M.tires, tanMat: tanWallBaseMat, isRear: true,
      });
      const dynDriverHolder = new THREE.Group();
      dynDriverHolder.position.set(BMX_CHAINLINE_X, 0, 0);
      rw.group.add(dynDriverHolder);
      const rwSquash = wrapWheelSquash(rw.group, frameGrp, 0, S.wheelRadius, S.rearZ);

      const leftPegs = [];
      const rightPegs = [];
      const pegMounts = [];
      for (const sx of [-0.108, 0.108]) {
        const pegGrp = new THREE.Group();
        const pegFallback = new THREE.Group();
        const peg = new THREE.Mesh(new THREE.CylinderGeometry(0.019, 0.019, 0.112, 16), M.pegs);
        peg.rotation.z = Math.PI * 0.5;
        peg.position.set(sx, S.wheelRadius, S.rearZ);
        peg.castShadow = true;
        pegFallback.add(peg);
        const endCap = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.019, 0.012, 16), chromeHardwareMat);
        endCap.rotation.z = Math.PI * 0.5;
        endCap.position.set(sx + Math.sign(sx) * 0.056, S.wheelRadius, S.rearZ);
        pegFallback.add(endCap);
        pegGrp.add(pegFallback);
        frameGrp.add(pegGrp);
        pegMounts.push({ grp: pegGrp, fallback: pegFallback, side: Math.sign(sx), pos: [Math.sign(sx) * 0.054, S.wheelRadius, S.rearZ] });
        if (sx > 0) leftPegs.push(pegGrp);
        else rightPegs.push(pegGrp);
      }

      // Tapered Chromoly Fork + Exact Steerer-Aligned CNC Top-Load Stem (ZERO offset or air gap!)
      const frontL = [0.052, S.wheelRadius, S.frontZ];
      const frontR = [-0.052, S.wheelRadius, S.frontZ];
      const forkCrownY = BMX_HT_BOT[1] - 0.008;
      const forkCrownZ = BMX_HT_BOT[2] + 0.003;
      const forkCrownL = [0.030, forkCrownY - 0.006, forkCrownZ + 0.004];
      const forkCrownR = [-0.030, forkCrownY - 0.006, forkCrownZ + 0.004];
      const cosH = Math.cos(S.headAngle);
      const sinH = Math.sin(S.headAngle);
      const steererTop = [0, BMX_HT_TOP[1] + 0.055 * cosH, BMX_HT_TOP[2] - 0.055 * sinH];
      barGrp.add(makeTube([0, forkCrownY, forkCrownZ], steererTop, 0.0115, 0.0115, darkHardwareMat, 14));

      const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.020, 0.023, 0.022, 16), M.fork);
      crown.position.set(0, forkCrownY, forkCrownZ);
      crown.rotation.x = -S.headAngle;
      barGrp.add(crown);

      const forkMidL = [0.048, 0.295, S.frontZ - 0.026];
      const forkMidR = [-0.048, 0.295, S.frontZ - 0.026];
      const forkLegs = makePivotGroup(barGrp, 0, forkCrownY, forkCrownZ);
      const procForkLegs = new THREE.Group();
      procForkLegs.add(
        makeTube([0, forkCrownY, forkCrownZ], forkCrownL, 0.014, 0.014, M.fork, 10),
        makeTube([0, forkCrownY, forkCrownZ], forkCrownR, 0.014, 0.014, M.fork, 10),
        makeTube(forkCrownL, forkMidL, 0.0155, 0.0115, M.fork, 12),
        makeTube(forkCrownR, forkMidR, 0.0155, 0.0115, M.fork, 12),
        makeTube(forkMidL, frontL, 0.011, 0.010, M.fork, 10),
        makeTube(forkMidR, frontR, 0.011, 0.010, M.fork, 10)
      );
      const realForkProHolder = new THREE.Group();
      const realForkStreetProHolder = new THREE.Group();
      const realForkWandererHolder = new THREE.Group();
      realForkProHolder.visible = false;
      realForkStreetProHolder.visible = false;
      realForkWandererHolder.visible = false;
      forkLegs.inner.add(procForkLegs, realForkProHolder, realForkStreetProHolder, realForkWandererHolder);

      // Exact Steerer-Aligned Stem Mount (origin = BMX_HT_TOP, rotated -headAngle -> 100% coaxial with headtube & fork steerer!)
      const stemMount = new THREE.Group();
      stemMount.position.set(BMX_HT_TOP[0], BMX_HT_TOP[1], BMX_HT_TOP[2]);
      stemMount.rotation.x = -S.headAngle;
      barGrp.add(stemMount);

      const procStem = new THREE.Group();
      const headset = new THREE.Mesh(new THREE.CylinderGeometry(0.0175, 0.023, 0.018, 18), darkHardwareMat);
      headset.position.set(0, 0.009, 0);
      procStem.add(headset);
      const stemSteerBarrel = new THREE.Mesh(new THREE.CylinderGeometry(0.021, 0.021, 0.034, 18), M.accent);
      stemSteerBarrel.position.set(0, 0.038, 0);
      stemSteerBarrel.castShadow = true;
      procStem.add(stemSteerBarrel);
      const stemBody = new THREE.Mesh(new THREE.BoxGeometry(0.046, 0.030, 0.062), M.accent);
      stemBody.position.set(0, 0.039, 0.026);
      stemBody.castShadow = true;
      procStem.add(stemBody);
      const topCap = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.006, 16), darkHardwareMat);
      topCap.position.set(0, 0.058, 0);
      procStem.add(topCap);
      const stemCap = new THREE.Mesh(new THREE.BoxGeometry(0.048, 0.016, 0.036), M.accent);
      stemCap.position.set(0, 0.058, 0.050);
      stemCap.castShadow = true;
      procStem.add(stemCap);
      stemMount.add(procStem);

      // Exact handlebar clamp center in barGrp space transformed from stem-local cradle (0, 0.054, 0.050)!
      const barClampY = BMX_HT_TOP[1] + 0.054 * cosH + 0.050 * sinH;
      const barClampZ = BMX_HT_TOP[2] - 0.054 * sinH + 0.050 * cosH;

      // Switchable BMX Bar Variants:
      //   Outer barAngle pivot rotates concentrically inside the stem clamp (default -9 deg = parallel to 76.0 deg fork legs, ZERO forward lean!)
      //   Inner barRise pivot scales bar height smoothly out of the stem clamp along the tilted uprights!
      const barAngle = makePivotGroup(barGrp, 0, barClampY, barClampZ);
      const barBaseTiltRad = -THREE.MathUtils.degToRad(9.0);
      barAngle.pivot.rotation.x = barBaseTiltRad;
      const barRise = makePivotGroup(barAngle.inner, 0, barClampY, barClampZ);
      const bmxBarStyles = {};
      const gripMounts = [];
      const addBarEndsAndGrips = (grp, xIn, xOut, yIn, yOut, zIn, zOut) => {
        const fallbackL = new THREE.Group();
        fallbackL.add(makeTube([xIn, yIn, zIn], [xOut, yOut, zOut], 0.0160, 0.0160, M.grips, 14));
        const barEndL = new THREE.Mesh(new THREE.CylinderGeometry(0.0158, 0.0158, 0.012, 12), M.accent);
        barEndL.position.set(xOut + 0.004, yOut, zOut - 0.002);
        barEndL.rotation.z = Math.PI * 0.5;
        fallbackL.add(barEndL);
        grp.add(fallbackL);

        const fallbackR = new THREE.Group();
        fallbackR.add(makeTube([-xIn, yIn, zIn], [-xOut, yOut, zOut], 0.0160, 0.0160, M.grips, 14));
        const barEndR = new THREE.Mesh(new THREE.CylinderGeometry(0.0158, 0.0158, 0.012, 12), M.accent);
        barEndR.position.set(-(xOut + 0.004), yOut, zOut - 0.002);
        barEndR.rotation.z = Math.PI * 0.5;
        fallbackR.add(barEndR);
        grp.add(fallbackR);

        gripMounts.push(
          { grp, fallback: fallbackL, start: [xIn, yIn, zIn], end: [xOut, yOut, zOut] },
          { grp, fallback: fallbackR, start: [-xIn, yIn, zIn], end: [-xOut, yOut, zOut] }
        );
      };

      // Style A: 9.25" 2-Piece Street (authentic 9.25" = 235 mm rise seated cleanly in top-load stem -> grip at 0.97m!)
      const bar2pc = new THREE.Group();
      const barCurvePts = [
        [0.370, barClampY + 0.236, barClampZ - 0.072],
        [0.240, barClampY + 0.228, barClampZ - 0.028],
        [0.186, barClampY + 0.206, barClampZ - 0.018],
        [0.092, barClampY + 0.028, barClampZ - 0.002],
        [0.052, barClampY, barClampZ],
        [0.000, barClampY, barClampZ],
        [-0.052, barClampY, barClampZ],
        [-0.092, barClampY + 0.028, barClampZ - 0.002],
        [-0.186, barClampY + 0.206, barClampZ - 0.018],
        [-0.240, barClampY + 0.228, barClampZ - 0.028],
        [-0.370, barClampY + 0.236, barClampZ - 0.072],
      ];
      bar2pc.add(makeCurvedTube(barCurvePts, 0.0114, M.bars, 52, 12));
      bar2pc.add(makeTube([0.166, barClampY + 0.162, barClampZ - 0.014], [-0.166, barClampY + 0.162, barClampZ - 0.014], 0.0092, 0.0092, M.bars, 10));
      addBarEndsAndGrips(bar2pc, 0.246, 0.374, barClampY + 0.228, barClampY + 0.236, barClampZ - 0.029, barClampZ - 0.074);
      barRise.inner.add(bar2pc);
      bmxBarStyles['2pc_9'] = { group: bar2pc, grip: [0.324, barClampY + 0.232, barClampZ - 0.056] };

      // Style B: 9.75" 4-Piece Welded Street Bars
      const bar4pc = new THREE.Group();
      bar4pc.add(
        makeTube([0.145, barClampY, barClampZ], [-0.145, barClampY, barClampZ], 0.0114, 0.0114, M.bars, 12),
        makeTube([0.145, barClampY, barClampZ], [0.184, barClampY + 0.252, barClampZ - 0.020], 0.0114, 0.0114, M.bars, 12),
        makeTube([-0.145, barClampY, barClampZ], [-0.184, barClampY + 0.252, barClampZ - 0.020], 0.0114, 0.0114, M.bars, 12),
        makeTube([0.184, barClampY + 0.252, barClampZ - 0.020], [0.376, barClampY + 0.260, barClampZ - 0.072], 0.0114, 0.0114, M.bars, 12),
        makeTube([-0.184, barClampY + 0.252, barClampZ - 0.020], [-0.376, barClampY + 0.260, barClampZ - 0.072], 0.0114, 0.0114, M.bars, 12),
        makeTube([0.172, barClampY + 0.186, barClampZ - 0.015], [-0.172, barClampY + 0.186, barClampZ - 0.015], 0.0095, 0.0095, M.bars, 10)
      );
      addBarEndsAndGrips(bar4pc, 0.246, 0.376, barClampY + 0.254, barClampY + 0.260, barClampZ - 0.032, barClampZ - 0.072);
      bar4pc.visible = false;
      barRise.inner.add(bar4pc);
      bmxBarStyles['4pc_95'] = { group: bar4pc, grip: [0.324, barClampY + 0.257, barClampZ - 0.056] };

      // Style C: 8.25" Low Park Bars
      const barPark = new THREE.Group();
      const parkPts = [
        [0.342, barClampY + 0.200, barClampZ - 0.062],
        [0.222, barClampY + 0.193, barClampZ - 0.024],
        [0.172, barClampY + 0.174, barClampZ - 0.015],
        [0.088, barClampY + 0.024, barClampZ - 0.002],
        [0.050, barClampY, barClampZ],
        [0.000, barClampY, barClampZ],
        [-0.050, barClampY, barClampZ],
        [-0.088, barClampY + 0.024, barClampZ - 0.002],
        [-0.172, barClampY + 0.174, barClampZ - 0.015],
        [-0.222, barClampY + 0.193, barClampZ - 0.024],
        [-0.342, barClampY + 0.200, barClampZ - 0.062],
      ];
      barPark.add(makeCurvedTube(parkPts, 0.0110, M.bars, 48, 12));
      barPark.add(makeTube([0.152, barClampY + 0.136, barClampZ - 0.012], [-0.152, barClampY + 0.136, barClampZ - 0.012], 0.0088, 0.0088, M.bars, 10));
      addBarEndsAndGrips(barPark, 0.228, 0.346, barClampY + 0.193, barClampY + 0.200, barClampZ - 0.026, barClampZ - 0.064);
      barPark.visible = false;
      barRise.inner.add(barPark);
      bmxBarStyles['low_park'] = { group: barPark, grip: [0.300, barClampY + 0.197, barClampZ - 0.050] };

      const leftGripCenter = new THREE.Object3D();
      leftGripCenter.position.set(0.324, barClampY + 0.232, barClampZ - 0.056);
      barGrp.add(leftGripCenter);
      const rightGripCenter = new THREE.Object3D();
      rightGripCenter.position.set(-0.324, barClampY + 0.232, barClampZ - 0.056);
      barGrp.add(rightGripCenter);
      const leftGripAnchor = new THREE.Object3D();
      leftGripAnchor.position.set(0.324, barClampY + 0.266, barClampZ - 0.121);
      barGrp.add(leftGripAnchor);
      const rightGripAnchor = new THREE.Object3D();
      rightGripAnchor.position.set(-0.324, barClampY + 0.266, barClampZ - 0.121);
      barGrp.add(rightGripAnchor);

      // Front 20" x 2.50" Fat Tire Wheel + 2 Steel Pegs
      const fw = buildGenericWheel({
        outerRadius: S.wheelRadius,
        tireTubeR: 0.045,
        rimRadius: 0.194,
        rimTubeR: 0.014,
        nSpokes: 24,
        nLugs: 32,
        lugSize: [0.044, 0.006, 0.015],
        rimMat: M.rims, hubMat: M.accent, spokeMat, nippleMat: chromeHardwareMat, accentMat: M.accent, tireMat: M.tires, tanMat: tanWallBaseMat, isRear: false,
      });
      const fwSquash = wrapWheelSquash(fw.group, barGrp, 0, S.wheelRadius, S.frontZ);

      const frontPegs = [];
      for (const sx of [-0.104, 0.104]) {
        const pegGrp = new THREE.Group();
        const pegFallback = new THREE.Group();
        const peg = new THREE.Mesh(new THREE.CylinderGeometry(0.019, 0.019, 0.112, 16), M.pegs);
        peg.rotation.z = Math.PI * 0.5;
        peg.position.set(sx, S.wheelRadius, S.frontZ);
        peg.castShadow = true;
        pegFallback.add(peg);
        const endCap = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.019, 0.012, 16), chromeHardwareMat);
        endCap.rotation.z = Math.PI * 0.5;
        endCap.position.set(sx + Math.sign(sx) * 0.056, S.wheelRadius, S.frontZ);
        pegFallback.add(endCap);
        pegGrp.add(pegFallback);
        barGrp.add(pegGrp);
        pegMounts.push({ grp: pegGrp, fallback: pegFallback, side: Math.sign(sx), pos: [Math.sign(sx) * 0.050, S.wheelRadius, S.frontZ] });
        frontPegs.push({ obj: pegGrp, baseY: 0 });
        if (sx > 0) leftPegs.push(pegGrp);
        else rightPegs.push(pegGrp);
      }

      this.variants.BMX = {
        spec: S, liveSpec: { ...S, htOrigin: S.htOrigin.clone() }, mats: M, frameGrp, barGrp,
        chassisPivot: chassis.pivot, chassisPivotZ: S.rearZ,
        forkLegsPivot: forkLegs.pivot, forkCrownY, frontPegs,
        procForkLegs, realForkProHolder, realForkStreetProHolder, realForkWandererHolder,
        stemMount, procStem, gripMounts, pegMounts, rearHubFallback: rw.hubMesh,
        hasProFork: false,
        barAnglePivot: barAngle.pivot, barBaseTiltRad,
        barRisePivot: barRise.pivot, barClampY, barClampZ, baseBarRise: 0.232,
        defaultGrip: [
          0.324,
          barClampY + 0.232 * Math.cos(barBaseTiltRad) - (-0.056) * Math.sin(barBaseTiltRad),
          barClampZ + 0.232 * Math.sin(barBaseTiltRad) + (-0.056) * Math.cos(barBaseTiltRad),
        ],
        geoHtDY: 0, geoHtDZ: 0, riderFit: { barHeightDelta: 0, reachDelta: 0, bbHeightDelta: 0 },
        fallbackFrame, realFrameV2Holder, realFrameV1Holder, realFrameStreetProHolder, realFrameWandererHolder,
        hasRealV2: false, hasRealV1: false, hasStreetPro: false, hasWanderer: false, hasPivotalSeat: false, hasAitkenSeat: false,
        seatHolder, seatPostPivot, seatPostTube, seatClampPos: [...BMX_SEAT_CLAMP], seatHtTopPos: [...BMX_HT_TOP], seatBaseFlatRad: 0.22,
        pivotalSeatHolder, aitkenSeatHolder, fallbackSeat, barStyles: bmxBarStyles,
        dynSprocketHolder, dynDriverHolder, halfLinkChain, frontTeeth: 0, rearTeeth: 0,
        leftPegs, rightPegs,
        rearWheel: rw.group, frontWheel: fw.group,
        rearWheelSquash: rwSquash, frontWheelSquash: fwSquash,
        rearFallbackTire: rw.fallbackTire, frontFallbackTire: fw.fallbackTire,
        rearTanwall: rw.tanwallMesh, frontTanwall: fw.tanwallMesh,
        leftGripCenter, rightGripCenter, leftGripAnchor, rightGripAnchor, ...drive,
      };
    }

    // =========================================================================
    // VARIANT 1B: 24" STREET / PARK CRUISER BMX (21.75" TT, 24" WHEELS, PEGS)
    // =========================================================================
    {
      const S = BIKE_SPECS.BMX24;
      const M = this.bikeMats.BMX24;
      const frameGrp = new THREE.Group();
      const barGrp = new THREE.Group();
      this.frameSpace.add(frameGrp);
      this.barSpace.add(barGrp);
      const chassis = makePivotGroup(frameGrp, 0, S.wheelRadius, S.rearZ);

      const htTop = [0, 0.712, 0.437];
      const htBot = [0, 0.596, 0.473];
      const seatClamp = [0, 0.592, -0.118];
      const rearL = [0.058, S.wheelRadius, S.rearZ];
      const rearR = [-0.058, S.wheelRadius, S.rearZ];
      chassis.inner.add(
        makeTube(htTop, htBot, 0.019, 0.019, M.frame, 14),
        makeTube(htTop, seatClamp, 0.016, 0.016, M.frame, 14),
        makeTube(htBot, S.bbPos, 0.0185, 0.0185, M.frame, 14),
        makeTube(seatClamp, S.bbPos, 0.016, 0.016, M.frame, 14),
        makeTube([0.034, S.bbPos[1], S.bbPos[2]], rearL, 0.0115, 0.009, M.frame, 10),
        makeTube([-0.034, S.bbPos[1], S.bbPos[2]], rearR, 0.0115, 0.009, M.frame, 10),
        makeTube([0.020, seatClamp[1] - 0.022, seatClamp[2] + 0.006], rearL, 0.010, 0.0085, M.frame, 10),
        makeTube([-0.020, seatClamp[1] - 0.022, seatClamp[2] + 0.006], rearR, 0.010, 0.0085, M.frame, 10)
      );

      // Adjustable pivotal cruiser seat + telescoping 25.4mm seatpost (parallel to top tube!)
      const seatPostPivot24 = new THREE.Group();
      seatPostPivot24.position.set(seatClamp[0], seatClamp[1], seatClamp[2]);
      chassis.inner.add(seatPostPivot24);
      const seatClampCollar24 = new THREE.Mesh(new THREE.CylinderGeometry(0.0186, 0.0186, 0.016, 16), M.accent);
      seatPostPivot24.add(seatClampCollar24);
      const seatPostTube24 = new THREE.Mesh(new THREE.CylinderGeometry(0.0126, 0.0126, 1.0, 16), darkHardwareMat);
      seatPostPivot24.add(seatPostTube24);

      const seatHolder = new THREE.Group();
      seatHolder.position.set(seatClamp[0], seatClamp[1] + 0.018, seatClamp[2] - 0.006);
      seatHolder.rotation.x = 0.0;
      chassis.inner.add(seatHolder);
      const seat24 = new THREE.Mesh(new THREE.BoxGeometry(0.130, 0.048, 0.236), M.seat);
      seat24.rotation.x = -0.22;
      seat24.castShadow = true;
      seatHolder.add(seat24);

      const drive = buildCrankAndPedals({
        bbPos: S.bbPos,
        crankLen: 0.175,
        chainringR: gearPitchRadius(25),
        rearZ: S.rearZ,
        rearY: S.wheelRadius,
        rearCogR: gearPitchRadius(9),
        crankMat: M.cranks,
        ringMat: M.accent,
        pedalMat: M.pedals,
        chainMat: M.chain,
      });
      drive.procChain.visible = false;
      drive.procSprocket.visible = false;
      frameGrp.add(drive.container);

      const dynSprocketHolder24 = new THREE.Group();
      dynSprocketHolder24.position.set(BMX_CHAINLINE_X, 0, 0);
      drive.crankPivot.add(dynSprocketHolder24);

      const halfLinkChain24 = new AdaptiveHalfLinkChain(M.chain, chromeHardwareMat, BMX_CHAINLINE_X);
      frameGrp.add(halfLinkChain24.group);

      // Rear 24" x 2.30" cruiser wheel + Dynamic Driver Cog + 2 pegs
      const rw = buildGenericWheel({
        outerRadius: S.wheelRadius,
        tireTubeR: 0.042,
        rimRadius: 0.242,
        rimTubeR: 0.014,
        nSpokes: 28,
        nLugs: 36,
        lugSize: [0.040, 0.0055, 0.015],
        rimMat: M.rims, hubMat: M.accent, spokeMat, nippleMat: chromeHardwareMat, accentMat: M.accent, tireMat: M.tires, tanMat: tanWallBaseMat, isRear: true,
      });
      const dynDriverHolder24 = new THREE.Group();
      dynDriverHolder24.position.set(BMX_CHAINLINE_X, 0, 0);
      rw.group.add(dynDriverHolder24);
      const rwSquash24 = wrapWheelSquash(rw.group, frameGrp, 0, S.wheelRadius, S.rearZ);

      const leftPegs24 = [];
      const rightPegs24 = [];
      for (const sx of [-0.108, 0.108]) {
        const peg = new THREE.Mesh(new THREE.CylinderGeometry(0.019, 0.019, 0.112, 16), M.pegs);
        peg.rotation.z = Math.PI * 0.5;
        peg.position.set(sx, S.wheelRadius, S.rearZ);
        peg.castShadow = true;
        frameGrp.add(peg);
        if (sx > 0) leftPegs24.push(peg);
        else rightPegs24.push(peg);
      }

      // Rigid 24" Chromoly Fork + Top-Load Stem + Switchable 2pc / 4pc Cruiser Bars!
      const forkCrownY = htBot[1] - 0.008;
      const forkCrownZ = htBot[2] + 0.003;
      const steererTop = [0, htTop[1] + 0.052, htTop[2] - 0.016];
      barGrp.add(makeTube([0, forkCrownY, forkCrownZ], steererTop, 0.0145, 0.0145, darkHardwareMat, 14));
      const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.021, 0.024, 0.024, 16), M.fork);
      crown.position.set(0, forkCrownY, forkCrownZ);
      crown.rotation.x = -S.headAngle;
      barGrp.add(crown);
      const forkLegs24 = makePivotGroup(barGrp, 0, forkCrownY, forkCrownZ);
      for (const sx of [1, -1]) {
        const fc = [sx * 0.030, forkCrownY - 0.006, forkCrownZ + 0.004];
        const fm = [sx * 0.048, S.wheelRadius + 0.040, S.frontZ - 0.026];
        const fa = [sx * 0.052, S.wheelRadius, S.frontZ];
        forkLegs24.inner.add(
          makeTube([0, forkCrownY, forkCrownZ], fc, 0.014, 0.014, M.fork, 10),
          makeTube(fc, fm, 0.0155, 0.0115, M.fork, 12),
          makeTube(fm, fa, 0.011, 0.010, M.fork, 10)
        );
      }

      // Exact Steerer-Aligned Stem Mount on 24" Cruiser too!
      const cosH24 = Math.cos(S.headAngle);
      const sinH24 = Math.sin(S.headAngle);
      const stemMount24 = new THREE.Group();
      stemMount24.position.set(htTop[0], htTop[1], htTop[2]);
      stemMount24.rotation.x = -S.headAngle;
      barGrp.add(stemMount24);
      const procStem24 = new THREE.Group();
      const stemBody24 = new THREE.Mesh(new THREE.BoxGeometry(0.046, 0.030, 0.062), M.accent);
      stemBody24.position.set(0, 0.039, 0.026);
      stemBody24.castShadow = true;
      procStem24.add(stemBody24);
      stemMount24.add(procStem24);
      const barY = htTop[1] + 0.054 * cosH24 + 0.050 * sinH24;
      const barZ = htTop[2] - 0.054 * sinH24 + 0.050 * cosH24;

      const barAngle24 = makePivotGroup(barGrp, 0, barY, barZ);
      const barBaseTiltRad24 = -THREE.MathUtils.degToRad(11.5);
      barAngle24.pivot.rotation.x = barBaseTiltRad24;
      const barRise24 = makePivotGroup(barAngle24.inner, 0, barY, barZ);
      const cBarStyles = {};
      const c2pc = new THREE.Group();
      const cruiserBarPts = [
        [0.370, barY + 0.205, barZ - 0.072],
        [0.240, barY + 0.198, barZ - 0.028],
        [0.184, barY + 0.178, barZ - 0.015],
        [0.090, barY + 0.026, barZ - 0.003],
        [0.052, barY, barZ],
        [0.000, barY, barZ],
        [-0.052, barY, barZ],
        [-0.090, barY + 0.026, barZ - 0.003],
        [-0.184, barY + 0.178, barZ - 0.015],
        [-0.240, barY + 0.198, barZ - 0.028],
        [-0.370, barY + 0.205, barZ - 0.072],
      ];
      c2pc.add(makeCurvedTube(cruiserBarPts, 0.0114, M.bars, 52, 12));
      c2pc.add(makeTube([0.162, barY + 0.140, barZ - 0.012], [-0.162, barY + 0.140, barZ - 0.012], 0.009, 0.009, M.bars, 10));
      c2pc.add(
        makeTube([0.245, barY + 0.198, barZ - 0.030], [0.374, barY + 0.205, barZ - 0.074], 0.0158, 0.0158, M.grips, 14),
        makeTube([-0.245, barY + 0.198, barZ - 0.030], [-0.374, barY + 0.205, barZ - 0.074], 0.0158, 0.0158, M.grips, 14)
      );
      barRise24.inner.add(c2pc);
      cBarStyles['2pc_cruiser'] = { group: c2pc, grip: [0.324, barY + 0.202, barZ - 0.056] };

      const c4pc = new THREE.Group();
      c4pc.add(
        makeTube([0.140, barY, barZ], [-0.140, barY, barZ], 0.0114, 0.0114, M.bars, 12),
        makeTube([0.140, barY, barZ], [0.182, barY + 0.222, barZ - 0.016], 0.0114, 0.0114, M.bars, 12),
        makeTube([-0.140, barY, barZ], [-0.182, barY + 0.222, barZ - 0.016], 0.0114, 0.0114, M.bars, 12),
        makeTube([0.182, barY + 0.222, barZ - 0.016], [0.374, barY + 0.230, barZ - 0.072], 0.0114, 0.0114, M.bars, 12),
        makeTube([-0.182, barY + 0.222, barZ - 0.016], [-0.374, barY + 0.230, barZ - 0.072], 0.0114, 0.0114, M.bars, 12),
        makeTube([0.170, barY + 0.168, barZ - 0.012], [-0.170, barY + 0.168, barZ - 0.012], 0.0092, 0.0092, M.bars, 10),
        makeTube([0.245, barY + 0.224, barZ - 0.032], [0.374, barY + 0.230, barZ - 0.072], 0.0158, 0.0158, M.grips, 14),
        makeTube([-0.245, barY + 0.224, barZ - 0.032], [-0.374, barY + 0.230, barZ - 0.072], 0.0158, 0.0158, M.grips, 14)
      );
      c4pc.visible = false;
      barRise24.inner.add(c4pc);
      cBarStyles['4pc_cruiser'] = { group: c4pc, grip: [0.324, barY + 0.227, barZ - 0.056] };

      const leftGripCenter = new THREE.Object3D();
      leftGripCenter.position.set(0.324, barY + 0.202, barZ - 0.056);
      barGrp.add(leftGripCenter);
      const rightGripCenter = new THREE.Object3D();
      rightGripCenter.position.set(-0.324, barY + 0.202, barZ - 0.056);
      barGrp.add(rightGripCenter);
      const leftGripAnchor = new THREE.Object3D();
      leftGripAnchor.position.set(0.324, barY + 0.236, barZ - 0.121);
      barGrp.add(leftGripAnchor);
      const rightGripAnchor = new THREE.Object3D();
      rightGripAnchor.position.set(-0.324, barY + 0.236, barZ - 0.121);
      barGrp.add(rightGripAnchor);

      // Front 24" x 2.30" cruiser wheel + 2 pegs
      const fw = buildGenericWheel({
        outerRadius: S.wheelRadius,
        tireTubeR: 0.042,
        rimRadius: 0.242,
        rimTubeR: 0.014,
        nSpokes: 28,
        nLugs: 36,
        lugSize: [0.040, 0.0055, 0.015],
        rimMat: M.rims, hubMat: M.accent, spokeMat, nippleMat: chromeHardwareMat, accentMat: M.accent, tireMat: M.tires, tanMat: tanWallBaseMat, isRear: false,
      });
      const fwSquash24 = wrapWheelSquash(fw.group, barGrp, 0, S.wheelRadius, S.frontZ);

      const frontPegs24 = [];
      for (const sx of [-0.104, 0.104]) {
        const peg = new THREE.Mesh(new THREE.CylinderGeometry(0.019, 0.019, 0.112, 16), M.pegs);
        peg.rotation.z = Math.PI * 0.5;
        peg.position.set(sx, S.wheelRadius, S.frontZ);
        peg.castShadow = true;
        barGrp.add(peg);
        frontPegs24.push({ obj: peg, baseY: S.wheelRadius });
        if (sx > 0) leftPegs24.push(peg);
        else rightPegs24.push(peg);
      }

      this.variants.BMX24 = {
        spec: S, liveSpec: { ...S, htOrigin: S.htOrigin.clone() }, mats: M, frameGrp, barGrp,
        chassisPivot: chassis.pivot, chassisPivotZ: S.rearZ,
        forkLegsPivot: forkLegs24.pivot, forkCrownY, frontPegs: frontPegs24,
        stemMount: stemMount24, procStem: procStem24,
        barAnglePivot: barAngle24.pivot, barBaseTiltRad: barBaseTiltRad24,
        barRisePivot: barRise24.pivot, barClampY: barY, barClampZ: barZ, baseBarRise: 0.202,
        defaultGrip: [
          0.324,
          barY + 0.202 * Math.cos(barBaseTiltRad24) - (-0.056) * Math.sin(barBaseTiltRad24),
          barZ + 0.202 * Math.sin(barBaseTiltRad24) + (-0.056) * Math.cos(barBaseTiltRad24),
        ],
        geoHtDY: 0, geoHtDZ: 0, riderFit: { barHeightDelta: 0, reachDelta: 0, bbHeightDelta: 0 },
        seatHolder, seatPostPivot: seatPostPivot24, seatPostTube: seatPostTube24, seatClampPos: [...seatClamp], seatHtTopPos: [...htTop], seatBaseFlatRad: 0.22,
        fallbackSeat: seat24, barStyles: cBarStyles,
        dynSprocketHolder: dynSprocketHolder24, dynDriverHolder: dynDriverHolder24, halfLinkChain: halfLinkChain24, frontTeeth: 0, rearTeeth: 0,
        leftPegs: leftPegs24, rightPegs: rightPegs24,
        rearWheel: rw.group, frontWheel: fw.group,
        rearWheelSquash: rwSquash24, frontWheelSquash: fwSquash24,
        rearTanwall: rw.tanwallMesh, frontTanwall: fw.tanwallMesh,
        leftGripCenter, rightGripCenter, leftGripAnchor, rightGripAnchor, ...drive,
      };
    }

    // =========================================================================
    // VARIANT 2: 26" HARDTAIL DIRT-JUMP / PARK MOUNTAINBIKE (FRONT SUSPENSION!)
    // =========================================================================
    {
      const S = BIKE_SPECS.MTB;
      const M = this.bikeMats.MTB;
      const frameGrp = new THREE.Group();
      const barGrp = new THREE.Group();
      this.frameSpace.add(frameGrp);
      this.barSpace.add(barGrp);
      const swPivot = [0, S.bbPos[1] + 0.015, S.bbPos[2] - 0.030];
      // Scale MTB front triangle around swingarm pivot Z so rear swingarm & wheel stay 100% locked at y=0!
      const chassis = makePivotGroup(frameGrp, 0, S.wheelRadius, swPivot[2]);

      // Front triangle of hydroformed MTB frame
      const htTop = [0, 0.785, 0.415];
      const htBot = [0, 0.665, 0.462];
      const seatTop = [0, 0.585, -0.115];
      chassis.inner.add(
        makeTube(htTop, htBot, 0.026, 0.028, M.frame, 16),
        makeTube(htTop, seatTop, 0.022, 0.019, M.frame, 14),
        makeTube(htBot, S.bbPos, 0.025, 0.023, M.frame, 14),
        makeTube(seatTop, S.bbPos, 0.019, 0.019, M.frame, 14),
        makeTube([0, 0.640, 0.380], [0, 0.745, 0.345], 0.014, 0.014, M.frame, 10)
      );
      const clamp = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.020, 14), M.accent);
      clamp.position.set(...seatTop);
      clamp.rotation.x = -0.32;
      chassis.inner.add(clamp);

      const rearSwingarm = new THREE.Group();
      rearSwingarm.position.set(...swPivot);
      frameGrp.add(rearSwingarm);
      const swingarmLen = Math.abs(S.rearZ - swPivot[2]);
      const toSw = (p) => [p[0] - swPivot[0], p[1] - swPivot[1], p[2] - swPivot[2]];
      const rearLSw = toSw([0.062, S.wheelRadius, S.rearZ]);
      const rearRSw = toSw([-0.062, S.wheelRadius, S.rearZ]);
      const topStayLSw = toSw([0.026, seatTop[1] - 0.045, seatTop[2] - 0.008]);
      const topStayRSw = toSw([-0.026, seatTop[1] - 0.045, seatTop[2] - 0.008]);
      rearSwingarm.add(
        makeTube(toSw([0.036, swPivot[1], swPivot[2]]), rearLSw, 0.013, 0.010, M.frame, 10),
        makeTube(toSw([-0.036, swPivot[1], swPivot[2]]), rearRSw, 0.013, 0.010, M.frame, 10),
        makeTube(topStayLSw, rearLSw, 0.011, 0.009, M.frame, 10),
        makeTube(topStayRSw, rearRSw, 0.011, 0.009, M.frame, 10)
      );
      const rearCal = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.042, 0.050), darkHardwareMat);
      rearCal.position.set(...toSw([0.056, S.wheelRadius + 0.072, S.rearZ + 0.028]));
      rearSwingarm.add(rearCal);

      const rearShockGroup = new THREE.Group();
      const shockBody = makeTube([0, 0.625, 0.145], [0, 0.505, -0.025], 0.019, 0.019, darkHardwareMat, 14);
      const shockShaft = new THREE.Group();
      shockShaft.add(makeTube([0, 0.545, 0.030], [0, 0.435, -0.105], 0.012, 0.012, kashimaMat, 12));
      const shockAxis = new THREE.Vector3(0, 0.625 - 0.435, 0.145 - (-0.105)).normalize();
      const rockerLink = new THREE.Group();
      rockerLink.position.set(0, 0.515, -0.092);
      rockerLink.add(
        makeTube([0.026, 0, 0], [0.026, -0.030, -0.068], 0.010, 0.010, M.accent, 10),
        makeTube([-0.026, 0, 0], [-0.026, -0.030, -0.068], 0.010, 0.010, M.accent, 10)
      );
      rearShockGroup.add(shockBody, shockShaft, rockerLink);
      rearShockGroup.visible = false;
      chassis.inner.add(rearShockGroup);

      const seatPostTop = [0, seatTop[1] + 0.040, seatTop[2] - 0.012];
      chassis.inner.add(makeTube(seatTop, seatPostTop, 0.014, 0.014, darkHardwareMat, 12));
      const seatHolder = new THREE.Group();
      seatHolder.position.set(seatPostTop[0], seatPostTop[1] + 0.022, seatPostTop[2] - 0.006);
      seatHolder.rotation.x = 0.24;
      chassis.inner.add(seatHolder);
      const mtbSeat = new THREE.Mesh(new THREE.BoxGeometry(0.132, 0.044, 0.248), M.seat);
      mtbSeat.castShadow = true;
      seatHolder.add(mtbSeat);

      const drive = buildCrankAndPedals({
        bbPos: S.bbPos,
        crankLen: 0.172,
        chainringR: 0.066,
        rearZ: S.rearZ,
        rearY: S.wheelRadius,
        rearCogR: 0.024,
        crankMat: M.cranks,
        ringMat: M.accent,
        pedalMat: M.pedals,
        chainMat: darkHardwareMat,
      });
      frameGrp.add(drive.container);

      const rw = buildGenericWheel({
        outerRadius: S.wheelRadius,
        tireTubeR: 0.042,
        rimRadius: 0.270,
        rimTubeR: 0.015,
        nSpokes: 32,
        nLugs: 42,
        lugSize: [0.026, 0.009, 0.017],
        knobby: true,
        sidewallColor: 0xf46a20,
        rimMat: M.rims, hubMat: M.accent, spokeMat, nippleMat: chromeHardwareMat, accentMat: M.accent, tireMat: M.tires,
        isRear: true, discRotor: true,
      });
      const rwSquashMtb = wrapWheelSquash(rw.group, rearSwingarm, ...toSw([0, S.wheelRadius, S.rearZ]));

      const forkAxis = new THREE.Vector3(0, -Math.cos(S.headAngle), Math.sin(S.headAngle)).normalize();
      const crownY = htBot[1] - 0.012;
      const crownZ = htBot[2] + 0.004;
      const steererTop = [0, htTop[1] + 0.056, htTop[2] - 0.022];
      barGrp.add(makeTube([0, crownY, crownZ], steererTop, 0.015, 0.015, darkHardwareMat, 14));

      const crownBar = new THREE.Mesh(new THREE.BoxGeometry(0.156, 0.030, 0.042), darkHardwareMat);
      crownBar.position.set(0, crownY, crownZ + 0.008);
      crownBar.rotation.x = -S.headAngle;
      crownBar.castShadow = true;
      barGrp.add(crownBar);

      const stanchionLen = 0.275;
      for (const sx of [0.062, -0.062]) {
        const pTop = [sx, crownY - 0.005, crownZ + 0.010];
        const pBot = [sx, pTop[1] + forkAxis.y * stanchionLen, pTop[2] + forkAxis.z * stanchionLen];
        barGrp.add(makeTube(pTop, pBot, 0.017, 0.017, kashimaMat, 16));
        const dial = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.015, 0.012, 12), sx > 0 ? M.accent : darkHardwareMat);
        dial.position.set(sx, crownY + 0.018, crownZ + 0.004);
        dial.rotation.x = -S.headAngle;
        barGrp.add(dial);
      }

      const forkLower = new THREE.Group();
      barGrp.add(forkLower);
      const sealDist = 0.198;
      for (const sx of [0.062, -0.062]) {
        const pSeal = [sx, crownY - 0.005 + forkAxis.y * sealDist, crownZ + 0.010 + forkAxis.z * sealDist];
        const pAxle = [sx, S.wheelRadius, S.frontZ];
        const seal = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.016, 16), darkHardwareMat);
        seal.position.set(...pSeal);
        seal.rotation.x = -S.headAngle;
        forkLower.add(seal);
        forkLower.add(makeTube(pSeal, pAxle, 0.022, 0.018, M.fork, 14));
      }
      const archY = crownY - 0.005 + forkAxis.y * (sealDist + 0.018);
      const archZ = crownZ + 0.010 + forkAxis.z * (sealDist + 0.018);
      const archPts = [
        [0.062, archY, archZ],
        [0.044, archY + 0.042, archZ + 0.016],
        [0.000, archY + 0.056, archZ + 0.022],
        [-0.044, archY + 0.042, archZ + 0.016],
        [-0.062, archY, archZ],
      ];
      forkLower.add(makeCurvedTube(archPts, 0.011, M.fork, 20, 10));

      const frontCal = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.044, 0.052), darkHardwareMat);
      frontCal.position.set(0.054, S.wheelRadius + 0.068, S.frontZ - 0.042);
      forkLower.add(frontCal);

      const fw = buildGenericWheel({
        outerRadius: S.wheelRadius,
        tireTubeR: 0.042,
        rimRadius: 0.270,
        rimTubeR: 0.015,
        nSpokes: 32,
        nLugs: 42,
        lugSize: [0.026, 0.009, 0.017],
        knobby: true,
        sidewallColor: 0xf46a20,
        rimMat: M.rims, hubMat: M.accent, spokeMat, nippleMat: chromeHardwareMat, accentMat: M.accent, tireMat: M.tires,
        isRear: false, discRotor: true,
      });
      const fwSquashMtb = wrapWheelSquash(fw.group, forkLower, 0, S.wheelRadius, S.frontZ);

      const headset = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.027, 0.026, 16), darkHardwareMat);
      headset.position.set(0, htTop[1] + 0.012, htTop[2] - 0.005);
      headset.rotation.x = -S.headAngle;
      barGrp.add(headset);

      // Extended steerer spacer sleeve + movable cockpitPivot for MTB Bar Height!
      const mtbSpacerExt = makeTube(
        [0, htTop[1] + 0.015, htTop[2] - 0.006],
        [0, htTop[1] + 0.110, htTop[2] - 0.042],
        0.0155, 0.0155, darkHardwareMat, 14
      );
      barGrp.add(mtbSpacerExt);

      const mtbCockpit = new THREE.Group();
      barGrp.add(mtbCockpit);

      const stemY = htTop[1] + 0.044;
      const stemZ = htTop[2] - 0.016;
      const stemBody = new THREE.Mesh(new THREE.BoxGeometry(0.048, 0.036, 0.060), M.accent);
      stemBody.position.set(0, stemY, stemZ + 0.018);
      stemBody.castShadow = true;
      mtbCockpit.add(stemBody);

      const barY = stemY + 0.006;
      const barZ = stemZ + 0.042;
      const mtbBarPts = [
        [0.390, barY + 0.068, barZ - 0.064],
        [0.210, barY + 0.056, barZ - 0.020],
        [0.105, barY + 0.008, barZ - 0.002],
        [0.000, barY, barZ],
        [-0.105, barY + 0.008, barZ - 0.002],
        [-0.210, barY + 0.056, barZ - 0.020],
        [-0.390, barY + 0.068, barZ - 0.064],
      ];
      mtbCockpit.add(makeCurvedTube(mtbBarPts, 0.0135, M.bars, 42, 12));
      mtbCockpit.add(
        makeTube([0.245, barY + 0.059, barZ - 0.028], [0.392, barY + 0.068, barZ - 0.065], 0.0162, 0.0162, M.grips, 14),
        makeTube([-0.245, barY + 0.059, barZ - 0.028], [-0.392, barY + 0.068, barZ - 0.065], 0.0162, 0.0162, M.grips, 14)
      );
      for (const sx of [1, -1]) {
        const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.0168, 0.0168, 0.012, 12), M.accent);
        collar.position.set(sx * 0.245, barY + 0.059, barZ - 0.028);
        collar.rotation.z = Math.PI * 0.5;
        mtbCockpit.add(collar);
        const leverBody = new THREE.Mesh(new THREE.BoxGeometry(0.030, 0.022, 0.036), darkHardwareMat);
        leverBody.position.set(sx * 0.224, barY + 0.054, barZ - 0.012);
        mtbCockpit.add(leverBody);
        mtbCockpit.add(makeTube([sx * 0.232, barY + 0.048, barZ + 0.005], [sx * 0.285, barY + 0.046, barZ - 0.002], 0.005, 0.004, chromeHardwareMat, 6));
      }

      const leftGripCenter = new THREE.Object3D();
      leftGripCenter.position.set(0.335, barY + 0.065, barZ - 0.050);
      mtbCockpit.add(leftGripCenter);
      const rightGripCenter = new THREE.Object3D();
      rightGripCenter.position.set(-0.335, barY + 0.065, barZ - 0.050);
      mtbCockpit.add(rightGripCenter);
      const leftGripAnchor = new THREE.Object3D();
      leftGripAnchor.position.set(0.335, barY + 0.099, barZ - 0.115);
      mtbCockpit.add(leftGripAnchor);
      const rightGripAnchor = new THREE.Object3D();
      rightGripAnchor.position.set(-0.335, barY + 0.099, barZ - 0.115);
      mtbCockpit.add(rightGripAnchor);

      this.variants.MTB = {
        spec: S, liveSpec: { ...S, htOrigin: S.htOrigin.clone() }, mats: M, frameGrp, barGrp,
        chassisPivot: chassis.pivot, chassisPivotZ: swPivot[2],
        cockpitPivot: mtbCockpit, spacerExt: mtbSpacerExt, defaultGrip: [0.335, barY + 0.065, barZ - 0.050],
        forkGeoBaseY: 0, geoHtDY: 0, geoHtDZ: 0, riderFit: { barHeightDelta: 0, reachDelta: 0, bbHeightDelta: 0 },
        seatHolder, fallbackSeat: mtbSeat, forkLower, forkAxis,
        rearSwingarm, swingarmLen, rearShockGroup, shockShaft, shockAxis, rockerLink,
        rearWheel: rw.group, frontWheel: fw.group,
        rearWheelSquash: rwSquashMtb, frontWheelSquash: fwSquashMtb,
        leftGripCenter, rightGripCenter, leftGripAnchor, rightGripAnchor, ...drive,
      };
    }

    // =========================================================================
    // VARIANT 3: 700c STREET FIXED-GEAR TRACK BIKE (LOCKED FIXED COG!)
    // =========================================================================
    {
      const S = BIKE_SPECS.FIXIE;
      const M = this.bikeMats.FIXIE;
      const frameGrp = new THREE.Group();
      const barGrp = new THREE.Group();
      this.frameSpace.add(frameGrp);
      this.barSpace.add(barGrp);
      const chassis = makePivotGroup(frameGrp, 0, S.wheelRadius, S.rearZ);

      const htTop = [0, 0.825, 0.422];
      const htBot = [0, 0.715, 0.455];
      const seatTop = [0, 0.818, -0.148];
      const rearL = [0.054, S.wheelRadius, S.rearZ];
      const rearR = [-0.054, S.wheelRadius, S.rearZ];
      chassis.inner.add(
        makeTube(htTop, htBot, 0.017, 0.017, M.frame, 14),
        makeTube(htTop, seatTop, 0.0145, 0.0145, M.frame, 14),
        makeTube(htBot, S.bbPos, 0.0165, 0.0165, M.frame, 14),
        makeTube(seatTop, S.bbPos, 0.0150, 0.0150, M.frame, 14),
        makeTube([0.030, S.bbPos[1], S.bbPos[2]], rearL, 0.010, 0.008, M.frame, 10),
        makeTube([-0.030, S.bbPos[1], S.bbPos[2]], rearR, 0.010, 0.008, M.frame, 10),
        makeTube([0.016, seatTop[1] - 0.025, seatTop[2] + 0.006], rearL, 0.0085, 0.0075, M.frame, 10),
        makeTube([-0.016, seatTop[1] - 0.025, seatTop[2] + 0.006], rearR, 0.0085, 0.0075, M.frame, 10)
      );

      const seatPostTop = [0, seatTop[1] + 0.068, seatTop[2] - 0.018];
      chassis.inner.add(makeTube(seatTop, seatPostTop, 0.0135, 0.0135, M.cranks, 12));
      const seatHolder = new THREE.Group();
      seatHolder.position.set(seatPostTop[0], seatPostTop[1] + 0.016, seatPostTop[2] - 0.002);
      seatHolder.rotation.x = 0.04;
      chassis.inner.add(seatHolder);
      const fixieSeat = new THREE.Mesh(new THREE.BoxGeometry(0.118, 0.034, 0.268), M.seat);
      fixieSeat.castShadow = true;
      seatHolder.add(fixieSeat);

      const drive = buildCrankAndPedals({
        bbPos: S.bbPos,
        crankLen: 0.165,
        chainringR: 0.098,
        rearZ: S.rearZ,
        rearY: S.wheelRadius,
        rearCogR: 0.034,
        crankMat: M.cranks,
        ringMat: M.cranks,
        pedalMat: M.pedals,
        chainMat: chromeHardwareMat,
        addStraps: true,
      });
      frameGrp.add(drive.container);

      const rw = buildGenericWheel({
        outerRadius: S.wheelRadius,
        tireTubeR: 0.022,
        rimRadius: 0.312,
        rimTubeR: 0.022,
        rimDepthScale: 0.65,
        nSpokes: 28,
        nLugs: 28,
        lugSize: [0.020, 0.003, 0.012],
        sidewallColor: 0xe8edf4,
        rimMat: M.rims, hubMat: M.cranks, spokeMat, nippleMat: chromeHardwareMat, accentMat: M.cranks, tireMat: M.tires,
        isRear: true, fixedCog: true,
      });
      const rwSquashFixie = wrapWheelSquash(rw.group, frameGrp, 0, S.wheelRadius, S.rearZ);

      const crownY = htBot[1] - 0.008;
      const crownZ = htBot[2] + 0.003;
      const steererTop = [0, htTop[1] + 0.048, htTop[2] - 0.014];
      barGrp.add(makeTube([0, crownY, crownZ], steererTop, 0.014, 0.014, M.bars, 12));

      const crown = new THREE.Mesh(new THREE.BoxGeometry(0.088, 0.022, 0.030), M.bars);
      crown.position.set(0, crownY, crownZ + 0.004);
      crown.rotation.x = -S.headAngle;
      barGrp.add(crown);

      const forkLegsFixie = makePivotGroup(barGrp, 0, crownY, crownZ);
      for (const sx of [0.042, -0.042]) {
        forkLegsFixie.inner.add(makeTube([sx * 0.72, crownY - 0.004, crownZ + 0.006], [sx, S.wheelRadius, S.frontZ], 0.013, 0.009, M.frame, 12));
      }

      const fixieSpacerExt = makeTube(
        [0, htTop[1] + 0.010, htTop[2] - 0.003],
        [0, htTop[1] + 0.105, htTop[2] - 0.032],
        0.014, 0.014, M.bars, 12
      );
      barGrp.add(fixieSpacerExt);

      const fixieCockpit = new THREE.Group();
      barGrp.add(fixieCockpit);

      const stemY = htTop[1] + 0.038;
      const stemZ = htTop[2] - 0.011;
      fixieCockpit.add(makeTube([0, stemY, stemZ], [0, stemY + 0.004, stemZ + 0.085], 0.015, 0.015, M.bars, 12));
      const barY = stemY + 0.004;
      const barZ = stemZ + 0.085;

      // Switchable Fixie Bars: 560mm Riser vs Track Bullhorn
      const fixieBarStyles = {};
      const fRiser = new THREE.Group();
      const fixieBarPts = [
        [0.285, barY + 0.044, barZ - 0.036],
        [0.145, barY + 0.036, barZ - 0.010],
        [0.075, barY + 0.006, barZ - 0.002],
        [0.000, barY, barZ],
        [-0.075, barY + 0.006, barZ - 0.002],
        [-0.145, barY + 0.036, barZ - 0.010],
        [-0.285, barY + 0.044, barZ - 0.036],
      ];
      fRiser.add(makeCurvedTube(fixieBarPts, 0.0115, M.bars, 36, 12));
      fRiser.add(
        makeTube([0.165, barY + 0.038, barZ - 0.014], [0.287, barY + 0.044, barZ - 0.037], 0.0150, 0.0150, M.grips, 14),
        makeTube([-0.165, barY + 0.038, barZ - 0.014], [-0.287, barY + 0.044, barZ - 0.037], 0.0150, 0.0150, M.grips, 14)
      );
      fixieCockpit.add(fRiser);
      fixieBarStyles.riser = { group: fRiser, grip: [0.240, barY + 0.042, barZ - 0.028] };

      const fBullhorn = new THREE.Group();
      const bullPts = [
        [0.215, barY + 0.024, barZ + 0.145],
        [0.215, barY - 0.008, barZ + 0.055],
        [0.195, barY - 0.006, barZ + 0.005],
        [0.000, barY, barZ],
        [-0.195, barY - 0.006, barZ + 0.005],
        [-0.215, barY - 0.008, barZ + 0.055],
        [-0.215, barY + 0.024, barZ + 0.145],
      ];
      fBullhorn.add(makeCurvedTube(bullPts, 0.0115, M.bars, 44, 12));
      fBullhorn.add(
        makeTube([0.215, barY - 0.006, barZ + 0.040], [0.215, barY + 0.024, barZ + 0.146], 0.0148, 0.0148, M.grips, 14),
        makeTube([-0.215, barY - 0.006, barZ + 0.040], [-0.215, barY + 0.024, barZ + 0.146], 0.0148, 0.0148, M.grips, 14)
      );
      fBullhorn.visible = false;
      fixieCockpit.add(fBullhorn);
      fixieBarStyles.bullhorn = { group: fBullhorn, grip: [0.215, barY + 0.012, barZ + 0.095] };

      const leftGripCenter = new THREE.Object3D();
      leftGripCenter.position.set(0.240, barY + 0.042, barZ - 0.028);
      fixieCockpit.add(leftGripCenter);
      const rightGripCenter = new THREE.Object3D();
      rightGripCenter.position.set(-0.240, barY + 0.042, barZ - 0.028);
      fixieCockpit.add(rightGripCenter);
      const leftGripAnchor = new THREE.Object3D();
      leftGripAnchor.position.set(0.240, barY + 0.076, barZ - 0.093);
      fixieCockpit.add(leftGripAnchor);
      const rightGripAnchor = new THREE.Object3D();
      rightGripAnchor.position.set(-0.240, barY + 0.076, barZ - 0.093);
      fixieCockpit.add(rightGripAnchor);

      const fw = buildGenericWheel({
        outerRadius: S.wheelRadius,
        tireTubeR: 0.022,
        rimRadius: 0.312,
        rimTubeR: 0.022,
        rimDepthScale: 0.65,
        nSpokes: 28,
        nLugs: 28,
        lugSize: [0.020, 0.003, 0.012],
        sidewallColor: 0xe8edf4,
        rimMat: M.rims, hubMat: M.cranks, spokeMat, nippleMat: chromeHardwareMat, accentMat: M.cranks, tireMat: M.tires,
        isRear: false,
      });
      const fwSquashFixie = wrapWheelSquash(fw.group, barGrp, 0, S.wheelRadius, S.frontZ);

      this.variants.FIXIE = {
        spec: S, liveSpec: { ...S, htOrigin: S.htOrigin.clone() }, mats: M, frameGrp, barGrp,
        chassisPivot: chassis.pivot, chassisPivotZ: S.rearZ,
        forkLegsPivot: forkLegsFixie.pivot, forkCrownY: crownY,
        cockpitPivot: fixieCockpit, spacerExt: fixieSpacerExt, defaultGrip: [0.240, barY + 0.042, barZ - 0.028],
        geoHtDY: 0, geoHtDZ: 0, riderFit: { barHeightDelta: 0, reachDelta: 0, bbHeightDelta: 0 },
        seatHolder, barStyles: fixieBarStyles,
        rearWheel: rw.group, frontWheel: fw.group,
        rearWheelSquash: rwSquashFixie, frontWheelSquash: fwSquashFixie,
        leftGripCenter, rightGripCenter, leftGripAnchor, rightGripAnchor, ...drive,
      };
    }

    this.wheelAngle = 0;
    this.crankAngle = 0.0;
    this._lastCrankStance = 1;
    this.forkTravel = 0; // Live physics-driven MTB front suspension travel (m)
    this.rearTravel = 0; // Live physics-driven MTB rear shock/tire travel (m)
    this._gripBackW = new THREE.Vector3();
    this._gripUpW = new THREE.Vector3();
    this._gripBarQ = new THREE.Quaternion();
    this._gripRefQ = new THREE.Quaternion();
    this._barTmpA = new THREE.Vector3();
    this._barTmpB = new THREE.Vector3();
    this.airWhipRoll = 0;
    this.airWhipPitch = 0;
    this.airWhipDropY = 0;
    this._syncDrivetrain(this.variants.BMX, 25, 9, 0, 0);
    this._syncDrivetrain(this.variants.BMX24, 25, 9, 0, 0);
    this._syncSeatSetup(this.variants.BMX, 1, 1, 0, 0);
    this._syncSeatSetup(this.variants.BMX24, 1, 1, 0, 0);
    this.setBikeStyle('BMX');
  }

  _syncDrivetrain(variant, frontTeeth = 25, rearTeeth = 9, bbShiftY = 0, bbShiftZ = 0) {
    if (!variant || !variant.halfLinkChain) return;
    const fT = Math.max(19, Math.min(30, Math.round(Number(frontTeeth) || 25)));
    const rT = Math.max(8, Math.min(13, Math.round(Number(rearTeeth) || 9)));

    const disposeChildren = (grp) => {
      if (!grp) return;
      while (grp.children.length > 0) {
        const ch = grp.children[0];
        grp.remove(ch);
        ch.traverse((o) => { if (o.isMesh && o.geometry) o.geometry.dispose(); });
      }
    };

    if (variant.dynSprocketHolder && variant.frontTeeth !== fT) {
      disposeChildren(variant.dynSprocketHolder);
      variant.dynSprocketHolder.add(buildCncSprocketMesh(fT, variant.mats.accent, this.chromeHardwareMat));
      variant.frontTeeth = fT;
    }
    if (variant.dynDriverHolder && variant.rearTeeth !== rT) {
      disposeChildren(variant.dynDriverHolder);
      variant.dynDriverHolder.add(buildRearDriverMesh(rT, this.chromeHardwareMat));
      variant.rearTeeth = rT;
    }

    const S = variant.spec;
    const liveBbY = S.bbPos[1] + bbShiftY;
    const liveBbZ = S.bbPos[2] + bbShiftZ;
    variant.halfLinkChain.configure(liveBbY, liveBbZ, S.wheelRadius, S.rearZ, fT, rT);
  }

  _syncSeatSetup(variant, sy = 1, sz = 1, seatHeightCm = 0, seatAngleDeg = 0) {
    if (!variant || !variant.seatHolder || !variant.seatClampPos) return;
    const S = variant.spec;
    const [cx, cy, cz] = variant.seatClampPos;
    const [hx, hy, hz] = variant.seatHtTopPos || [0, cy + 0.19, cz + 0.49];

    // Live scaled seat-tube axis (keeps telescoping seatpost 100% coaxial across all frame geometries!)
    const stDy = (cy - S.bbPos[1]) * sy;
    const stDz = (cz - S.bbPos[2]) * sz;
    const stLen = Math.hypot(stDy, stDz) || 1;
    const stAxisY = stDy / stLen;
    const stAxisZ = stDz / stLen;

    // Live top-tube slope angle so default 0 deg tilts the saddle cleanly BACK parallel to the top tube!
    const ttDy = (hy - cy) * sy;
    const ttDz = (hz - cz) * sz;
    const ttAngle = Math.atan2(ttDy, Math.max(0.1, ttDz));

    const hM = THREE.MathUtils.clamp((Number(seatHeightCm) || 0) * 0.01, -0.012, 0.165);
    const baseOffY = 0.016;
    const baseOffZ = -0.006;
    variant.seatHolder.position.set(
      cx,
      cy + baseOffY + (hM * stAxisY) / sy,
      cz + baseOffZ + (hM * stAxisZ) / sz
    );
    const flatOff = variant.seatBaseFlatRad ?? 0.22;
    const userRad = THREE.MathUtils.degToRad(THREE.MathUtils.clamp(Number(seatAngleDeg) || 0, -18, 18));
    variant.seatHolder.rotation.x = flatOff - ttAngle * 0.94 - userRad;

    if (variant.seatPostPivot && variant.seatPostTube) {
      variant.seatPostPivot.scale.set(1, 1 / sy, 1 / sz);
      // Tilt seatpost along exact scaled seat tube (positive stAxisY, negative stAxisZ -> rotation.x < 0)
      const postTilt = Math.atan2(stAxisZ, stAxisY);
      variant.seatPostPivot.rotation.x = postTilt;
      const postAboveClamp = Math.max(0.014, hM + 0.018);
      const embedDepth = 0.022;
      const totalPostLen = postAboveClamp + embedDepth;
      variant.seatPostTube.scale.set(1, totalPostLen, 1);
      variant.seatPostTube.position.set(0, (postAboveClamp - embedDepth) * 0.5, 0);
      variant.seatPostTube.visible = totalPostLen > 0.020;
    }
  }

  _applyBikeGeometry(bikeKey, variant, geoKey, barStyleKey, barHeightKey, barAngleDeg = 0, extra = null) {
    if (!variant) return;
    const S = variant.spec;
    const geoMap = FRAME_GEO_PRESETS[bikeKey] || {};
    const geo = geoMap[geoKey] || Object.values(geoMap)[0] || { sz: 1, sy: 1 };
    const sz = geo.sz ?? 1;
    const sy = geo.sy ?? 1;

    const bhMap = BAR_HEIGHT_PRESETS[bikeKey] || {};
    const barDeltaY = bhMap[barHeightKey] ?? 0;

    // 1. Scale frame chassis around pivot (rear axle on BMX/BMX24/Fixie, swingarm pivot on MTB)
    if (variant.chassisPivot) {
      variant.chassisPivot.scale.set(1, sy, sz);
    }
    if (variant.seatHolder) {
      variant.seatHolder.scale.set(1, 1 / sy, 1 / sz);
    }

    // Move BB/cranks/pedals smoothly with frame geometry (keeping chainring/cranks 100% circular!)
    const pivZ = variant.chassisPivotZ ?? S.rearZ;
    const bbShiftY = (S.bbPos[1] - S.wheelRadius) * (sy - 1);
    const bbShiftZ = (S.bbPos[2] - pivZ) * (sz - 1);
    if (variant.container) {
      variant.container.position.set(0, bbShiftY, bbShiftZ);
    }

    // Update Adaptive Half-Link Chain + Dynamic Sprocket/Driver & Adjustable Seatpost/Angle!
    if (variant.halfLinkChain) {
      const fT = extra && extra.frontTeeth != null ? extra.frontTeeth : (variant.frontTeeth || 25);
      const rT = extra && extra.rearTeeth != null ? extra.rearTeeth : (variant.rearTeeth || 9);
      this._syncDrivetrain(variant, fT, rT, bbShiftY, bbShiftZ);
    }
    if (variant.seatClampPos) {
      const sh = extra && extra.seatHeight != null ? extra.seatHeight : 0;
      const sa = extra && extra.seatAngle != null ? extra.seatAngle : 0;
      this._syncSeatSetup(variant, sy, sz, sh, sa);
    }

    // 2. Compute shifted headtube origin & keep front wheel glued to exact y = 0.000 m!
    const dHtY = (S.htOrigin.y - S.wheelRadius) * (sy - 1);
    const dHtZ = (S.htOrigin.z - pivZ) * (sz - 1);
    variant.geoHtDY = dHtY;
    variant.geoHtDZ = dHtZ;
    if (variant.liveSpec) {
      variant.liveSpec.frontZ = S.frontZ + dHtZ;
      variant.liveSpec.htOrigin.set(S.htOrigin.x, S.htOrigin.y + dHtY, S.htOrigin.z + dHtZ);
    }

    if (variant.forkLegsPivot && variant.forkCrownY !== undefined) {
      const baseLen = Math.max(0.08, variant.forkCrownY - S.wheelRadius);
      variant.forkLegsPivot.scale.set(1, (baseLen + dHtY) / baseLen, 1);
      const fwPosNode = variant.frontWheelSquash || variant.frontWheel;
      if (fwPosNode) {
        fwPosNode.position.y = S.wheelRadius - dHtY;
      }
      if (variant.frontPegs) {
        for (let i = 0; i < variant.frontPegs.length; i++) {
          const fp = variant.frontPegs[i];
          fp.obj.position.y = fp.baseY - dHtY;
        }
      }
    } else if (variant.forkLower) {
      // MTB telescoping fork keeps front wheel locked at y = 0.000 m via base offset along fork
      variant.forkGeoBaseY = -dHtY;
      variant.forkLower.position.set(0, variant.forkGeoBaseY - variant.forkAxis.y * this.forkTravel, -variant.forkAxis.z * this.forkTravel);
    }

    // 3. Apply Bar Style + Bar Height & compute exact grip positions + Rider IK fit deltas!
    let activeGrip = variant.defaultGrip || [0.32, 0.90, 0.36];
    if (variant.barStyles) {
      const targetKey = variant.barStyles[barStyleKey] ? barStyleKey : Object.keys(variant.barStyles)[0];
      for (const [k, info] of Object.entries(variant.barStyles)) {
        const show = k === targetKey;
        info.group.visible = show;
        if (show && info.grip) activeGrip = info.grip;
      }
    }

    let effGripY = activeGrip[1];
    let effGripZ = activeGrip[2];

    if (variant.barRisePivot && variant.barClampY !== undefined) {
      // BMX / 24" Cruiser: scale bar rise smoothly out of stem clamp + rotate cleanly around clamp axis (barAngleDeg)!
      const baseRise = variant.baseBarRise || 0.24;
      const riseScale = THREE.MathUtils.clamp((baseRise + barDeltaY) / baseRise, 0.68, 1.38);
      variant.barRisePivot.scale.set(1, riseScale, 1);
      const tiltRad = (variant.barBaseTiltRad || 0) + THREE.MathUtils.degToRad(Number(barAngleDeg) || 0);
      if (variant.barAnglePivot) {
        variant.barAnglePivot.rotation.x = tiltRad;
      }
      const clampZ = variant.barClampZ ?? 0;
      const rawDy = (activeGrip[1] - variant.barClampY) * riseScale;
      const rawDz = activeGrip[2] - clampZ;
      const cosT = Math.cos(tiltRad);
      const sinT = Math.sin(tiltRad);
      effGripY = variant.barClampY + rawDy * cosT - rawDz * sinT;
      effGripZ = clampZ + rawDy * sinT + rawDz * cosT;
      const gx = activeGrip[0];
      variant.leftGripCenter.position.set(gx, effGripY, effGripZ);
      variant.rightGripCenter.position.set(-gx, effGripY, effGripZ);
      variant.leftGripAnchor.position.set(gx, effGripY + 0.034, effGripZ - 0.065);
      variant.rightGripAnchor.position.set(-gx, effGripY + 0.034, effGripZ - 0.065);
    } else if (variant.cockpitPivot) {
      // MTB / Fixie: slide stem + bars along steerer axis with spacers
      const offY = barDeltaY * Math.cos(S.headAngle);
      const offZ = -barDeltaY * Math.sin(S.headAngle);
      variant.cockpitPivot.position.set(0, offY, offZ);
      if (variant.spacerExt) {
        variant.spacerExt.visible = barDeltaY > -0.015;
      }
      if (variant.barStyles) {
        const gx = activeGrip[0];
        variant.leftGripCenter.position.set(gx, activeGrip[1], activeGrip[2]);
        variant.rightGripCenter.position.set(-gx, activeGrip[1], activeGrip[2]);
        variant.leftGripAnchor.position.set(gx, activeGrip[1] + 0.034, activeGrip[2] - 0.065);
        variant.rightGripAnchor.position.set(-gx, activeGrip[1] + 0.034, activeGrip[2] - 0.065);
      }
      effGripY = activeGrip[1] + offY;
      effGripZ = activeGrip[2] + offZ;
    }

    const defG = variant.defaultGrip || activeGrip;
    variant.riderFit.barHeightDelta = (effGripY - defG[1]) + dHtY;
    variant.riderFit.reachDelta = (effGripZ - defG[2]) + dHtZ - bbShiftZ;
    variant.riderFit.bbHeightDelta = bbShiftY;
  }

  _syncActiveHeadAnchor() {
    const v = this.activeVariant;
    if (!v) return;
    const S = v.spec;
    const htY = S.htOrigin.y + (v.geoHtDY || 0);
    const htZ = S.htOrigin.z + (v.geoHtDZ || 0);
    this.headAnchor.position.set(S.htOrigin.x, htY, htZ);
    this.headAnchor.rotation.x = -S.headAngle;
    this.frameUnTilt.rotation.x = S.headAngle;
    this.frameSpace.position.set(-S.htOrigin.x, -htY, -htZ);
    this.barUnTilt.rotation.x = S.headAngle;
    this.barSpace.position.set(-S.htOrigin.x, -S.htOrigin.y, -S.htOrigin.z);
    this.riderFit = v.riderFit;
  }

  applySettings(settings) {
    if (!settings) return;
    this._lastSettings = settings;

    // 1. BMX 20" (colors + frame / geo / bar / barHeight / tire / seat / pegs)
    const bmx = this.variants.BMX;
    if (bmx && bmx.mats) {
      const M = bmx.mats;
      if (settings.bmxFrameColor) M.frame.color.set(settings.bmxFrameColor);
      if (settings.bmxBarColor) M.bars.color.set(settings.bmxBarColor);
      if (settings.bmxForkColor) M.fork.color.set(settings.bmxForkColor);
      if (settings.bmxGripColor) M.grips.color.set(settings.bmxGripColor);
      if (settings.bmxPedalColor && M.pedals) M.pedals.color.set(settings.bmxPedalColor);
      if (settings.bmxTireColor) M.tires.color.set(settings.bmxTireColor);
      if (settings.bmxRimColor) M.rims.color.set(settings.bmxRimColor);
      if (settings.bmxSeatColor) M.seat.color.set(settings.bmxSeatColor);
      if (settings.bmxPegColor) M.pegs.color.set(settings.bmxPegColor);
      if (settings.bmxAccentColor) M.accent.color.set(settings.bmxAccentColor);
      if (settings.bmxCrankColor) M.cranks.color.set(settings.bmxCrankColor);
      if (settings.bmxChainColor && M.chain) M.chain.color.set(settings.bmxChainColor);

      // Apply selectable Matte / Satin / Metallic / Raw Steel / Chrome finishes!
      const fFinish = settings.bmxFrameFinish || 'metallic';
      const pFinish = settings.bmxPartsFinish || 'metallic';
      applyMetalFinish(M.frame, fFinish, this._pbrTex);
      applyMetalFinish(M.bars, pFinish, this._pbrTex);
      applyMetalFinish(M.fork, pFinish, this._pbrTex);
      applyMetalFinish(M.rims, pFinish, this._pbrTex);
      applyMetalFinish(M.accent, pFinish, this._pbrTex);
      applyMetalFinish(M.cranks, pFinish, this._pbrTex);

      const fStyle = settings.bmxFrameStyle || 'etrain_v2';
      const showV2 = fStyle === 'etrain_v2' && bmx.hasRealV2;
      const showV1 = fStyle === 'etrain_v1' && bmx.hasRealV1;
      const showSP = fStyle === 'streetpro' && bmx.hasStreetPro;
      const showWN = fStyle === 'wanderer' && bmx.hasWanderer;
      bmx.realFrameV2Holder.visible = showV2;
      bmx.realFrameV1Holder.visible = showV1;
      if (bmx.realFrameStreetProHolder) bmx.realFrameStreetProHolder.visible = showSP;
      if (bmx.realFrameWandererHolder) bmx.realFrameWandererHolder.visible = showWN;
      bmx.fallbackFrame.visible = !showV2 && !showV1 && !showSP && !showWN;
      if (bmx.realForkStreetProHolder) bmx.realForkStreetProHolder.visible = showSP;
      if (bmx.realForkWandererHolder) bmx.realForkWandererHolder.visible = showWN;
      const showProFork = !showSP && !showWN && bmx.hasProFork;
      if (bmx.realForkProHolder) bmx.realForkProHolder.visible = showProFork;
      if (bmx.procForkLegs) bmx.procForkLegs.visible = !showSP && !showWN && !showProFork;

      this._applyBikeGeometry(
        'BMX',
        bmx,
        settings.bmxFrameGeo || 'allround',
        settings.bmxBarStyle || '2pc_9',
        settings.bmxBarHeight || '9.0',
        settings.bmxBarAngle ?? 0,
        {
          frontTeeth: settings.bmxFrontTeeth ?? 25,
          rearTeeth: settings.bmxRearTeeth ?? 9,
          seatHeight: settings.bmxSeatHeight ?? 0,
          seatAngle: settings.bmxSeatAngle ?? 0,
        }
      );

      // Tire style (KHE MAC2+ Tanwall / Blackwall / Custom Color with real tread normal + AO!)
      const tStyle = settings.bmxTireStyle || 'khe_tanwall';
      if (this._bmxRealTireMat) {
        const tex = this._bmxTextures;
        if (tStyle === 'khe_tanwall' && tex.tireTan) {
          this._bmxRealTireMat.map = tex.tireTan;
          this._bmxRealTireMat.color.set(0xffffff);
        } else if (tStyle === 'khe_blackwall' && tex.tireBlack) {
          this._bmxRealTireMat.map = tex.tireBlack;
          this._bmxRealTireMat.color.set(0xffffff);
        } else {
          this._bmxRealTireMat.map = tex.tireAo || null;
          this._bmxRealTireMat.color.set(settings.bmxTireColor || '#1c1d21');
        }
        this._bmxRealTireMat.needsUpdate = true;
      }
      if (bmx.rearTanwall) bmx.rearTanwall.visible = tStyle === 'khe_tanwall';
      if (bmx.frontTanwall) bmx.frontTanwall.visible = tStyle === 'khe_tanwall';

      // Seat style (Sculpted Fat Pivotal / Odyssey Aitken Black / Brown / Custom!)
      const sStyle = settings.bmxSeatStyle || 'pivotal_fat';
      const usePivotal = sStyle === 'pivotal_fat' && bmx.hasPivotalSeat;
      if (bmx.pivotalSeatHolder) bmx.pivotalSeatHolder.visible = usePivotal;
      if (bmx.aitkenSeatHolder) bmx.aitkenSeatHolder.visible = !usePivotal && bmx.hasAitkenSeat;
      if (bmx.fallbackSeat) bmx.fallbackSeat.visible = !usePivotal && !bmx.hasAitkenSeat;
      if (this._bmxRealSeatMat) {
        const tex = this._bmxTextures;
        if (sStyle === 'aitken_black' && tex.seatBlack) {
          this._bmxRealSeatMat.map = tex.seatBlack;
          this._bmxRealSeatMat.color.set(0xffffff);
        } else if (sStyle === 'aitken_brown' && tex.seatBrown) {
          this._bmxRealSeatMat.map = tex.seatBrown;
          this._bmxRealSeatMat.color.set(0xffffff);
        } else {
          this._bmxRealSeatMat.map = null;
          this._bmxRealSeatMat.color.set(settings.bmxSeatColor || '#1c1917');
        }
        this._bmxRealSeatMat.needsUpdate = true;
      }

      const pegMode = settings.bmxPegs || 'four';
      const showL = pegMode === 'four' || pegMode === 'left';
      const showR = pegMode === 'four' || pegMode === 'right';
      for (let i = 0; i < bmx.leftPegs.length; i++) bmx.leftPegs[i].visible = showL;
      for (let i = 0; i < bmx.rightPegs.length; i++) bmx.rightPegs[i].visible = showR;
    }

    // 2. 24" Cruiser BMX (completely independent!)
    const c24 = this.variants.BMX24;
    if (c24 && c24.mats) {
      const M = c24.mats;
      if (settings.bmx24FrameColor) M.frame.color.set(settings.bmx24FrameColor);
      if (settings.bmx24BarColor) M.bars.color.set(settings.bmx24BarColor);
      if (settings.bmx24ForkColor) M.fork.color.set(settings.bmx24ForkColor);
      if (settings.bmx24GripColor) M.grips.color.set(settings.bmx24GripColor);
      if (settings.bmx24PedalColor && M.pedals) M.pedals.color.set(settings.bmx24PedalColor);
      if (settings.bmx24RimColor) M.rims.color.set(settings.bmx24RimColor);
      if (settings.bmx24SeatColor) M.seat.color.set(settings.bmx24SeatColor);
      if (settings.bmx24PegColor) M.pegs.color.set(settings.bmx24PegColor);
      if (settings.bmx24AccentColor) M.accent.color.set(settings.bmx24AccentColor);

      const f24Fin = settings.bmx24FrameFinish || 'metallic';
      applyMetalFinish(M.frame, f24Fin, this._pbrTex);
      applyMetalFinish(M.bars, f24Fin, this._pbrTex);
      applyMetalFinish(M.fork, f24Fin, this._pbrTex);
      applyMetalFinish(M.rims, f24Fin, this._pbrTex);
      applyMetalFinish(M.accent, f24Fin, this._pbrTex);
      applyMetalFinish(M.cranks, f24Fin, this._pbrTex);

      const tStyle24 = settings.bmx24TireStyle || 'tanwall';
      M.tires.color.set(tStyle24 === 'custom' ? (settings.bmx24TireColor || '#16171a') : '#16171a');
      if (c24.rearTanwall) c24.rearTanwall.visible = tStyle24 === 'tanwall';
      if (c24.frontTanwall) c24.frontTanwall.visible = tStyle24 === 'tanwall';

      this._applyBikeGeometry(
        'BMX24',
        c24,
        settings.bmx24FrameGeo || 'std',
        settings.bmx24BarStyle || '2pc_cruiser',
        settings.bmx24BarHeight || 'std',
        settings.bmx24BarAngle ?? 0,
        {
          frontTeeth: settings.bmx24FrontTeeth ?? 25,
          rearTeeth: settings.bmx24RearTeeth ?? 9,
          seatHeight: settings.bmx24SeatHeight ?? 0,
          seatAngle: settings.bmx24SeatAngle ?? 0,
        }
      );

      const pegMode24 = settings.bmx24Pegs || 'four';
      const showL24 = pegMode24 === 'four' || pegMode24 === 'left';
      const showR24 = pegMode24 === 'four' || pegMode24 === 'right';
      for (let i = 0; i < c24.leftPegs.length; i++) c24.leftPegs[i].visible = showL24;
      for (let i = 0; i < c24.rightPegs.length; i++) c24.rightPegs[i].visible = showR24;
    }

    // 3. MTB 26" (completely independent!)
    const mtb = this.variants.MTB;
    if (mtb && mtb.mats) {
      const M = mtb.mats;
      if (settings.mtbFrameColor) M.frame.color.set(settings.mtbFrameColor);
      if (settings.mtbForkColor) M.fork.color.set(settings.mtbForkColor);
      if (settings.mtbBarColor) M.bars.color.set(settings.mtbBarColor);
      if (settings.mtbGripColor) M.grips.color.set(settings.mtbGripColor);
      if (settings.mtbTireColor) M.tires.color.set(settings.mtbTireColor);
      if (settings.mtbRimColor) M.rims.color.set(settings.mtbRimColor);
      if (settings.mtbSeatColor) M.seat.color.set(settings.mtbSeatColor);
      if (settings.mtbAccentColor) M.accent.color.set(settings.mtbAccentColor);
      if (mtb.rearShockGroup) {
        mtb.rearShockGroup.visible = settings.mtbSuspType === 'fullsus';
      }
      this._applyBikeGeometry('MTB', mtb, settings.mtbFrameGeo || 'trail', null, settings.mtbBarHeight || 'std');
    }

    // 4. Fixie 700c (completely independent!)
    const fix = this.variants.FIXIE;
    if (fix && fix.mats) {
      const M = fix.mats;
      if (settings.fixieFrameColor) M.frame.color.set(settings.fixieFrameColor);
      if (settings.fixieBarColor) M.bars.color.set(settings.fixieBarColor);
      if (settings.fixieGripColor) M.grips.color.set(settings.fixieGripColor);
      if (settings.fixieTireColor) M.tires.color.set(settings.fixieTireColor);
      if (settings.fixieRimColor) M.rims.color.set(settings.fixieRimColor);
      if (settings.fixieSeatColor) M.seat.color.set(settings.fixieSeatColor);
      if (settings.fixieCrankColor) M.cranks.color.set(settings.fixieCrankColor);
      this._applyBikeGeometry('FIXIE', fix, settings.fixieFrameGeo || 'std', settings.fixieBarStyle || 'riser', settings.fixieBarHeight || 'std');
    }

    this._syncActiveHeadAnchor();
  }

  /**
   * Zero-GC world-aligned wrist grip targets!
   * Offsets wrists behind & above rubber grip centers in BIKE FRAME space (tiltPivot) instead of barGrp space,
   * so wrists NEVER twist through the front of the handlebars during X-Up 180/250, Turndown, or Toboggan!
   */
  getWorldGripTargets(outLeftW, outRightW, outLeftCenterW, outRightCenterW, bikeWorldQ, palmLen = 0.098, barAlignBlend = 0) {
    this.leftGripCenter.getWorldPosition(outLeftCenterW);
    this.rightGripCenter.getWorldPosition(outRightCenterW);
    // Calibrate wrist offset directly from character's actual wrist-to-knuckle palmLen so knuckles sit RIGHT on top-front
    // of the 32mm rubber grip and curled fingers wrap directly around the grip cylinder (zero forward air gap!)
    // During a clicked Turndown (180-230 deg), rider's torso rotates WITH the bars so wrists align cleanly to barSpace!
    if (barAlignBlend > 0.01 && this.barSpace) {
      this.barSpace.getWorldQuaternion(this._gripBarQ);
      this._gripRefQ.copy(bikeWorldQ).slerp(this._gripBarQ, THREE.MathUtils.clamp(barAlignBlend, 0, 1));
    } else {
      this._gripRefQ.copy(bikeWorldQ);
    }
    const backOff = -(palmLen * 1.03);
    const upOff = 0.008;
    this._gripBackW.set(0, 0, backOff).applyQuaternion(this._gripRefQ);
    this._gripUpW.set(0, upOff, 0).applyQuaternion(this._gripRefQ);
    outLeftW.copy(outLeftCenterW).add(this._gripBackW).add(this._gripUpW);
    outRightW.copy(outRightCenterW).add(this._gripBackW).add(this._gripUpW);
  }

  /**
   * Zero-GC live handlebar midpoint in world space (exact for ALL bar heights 7.5"-10.5" & all 4 bike types!).
   */
  getWorldBarCenter(outCenterW) {
    this.leftGripCenter.getWorldPosition(this._barTmpA);
    this.rightGripCenter.getWorldPosition(this._barTmpB);
    outCenterW.copy(this._barTmpA).add(this._barTmpB).multiplyScalar(0.5);
    return outCenterW;
  }

  setAnkleToSole(val) {
    this.ankleToSole = val;
    for (const v of Object.values(this.variants)) {
      v.leftPedalAnchor.position.y = 0.010 + val;
      v.rightPedalAnchor.position.y = 0.010 + val;
    }
  }

  setBikeStyle(style) {
    const key = this.variants[style] ? style : 'BMX';
    this.bikeStyle = key;
    const v = this.variants[key];

    for (const [k, item] of Object.entries(this.variants)) {
      const show = k === key;
      item.frameGrp.visible = show;
      item.barGrp.visible = show;
    }

    // Expose active bike's live IK anchors & geometry-adjusted spec to SkaterRig!
    this.activeSpec = v.liveSpec || v.spec;
    this.activeVariant = v;
    this.leftPedalAnchor = v.leftPedalAnchor;
    this.rightPedalAnchor = v.rightPedalAnchor;
    this.leftGripCenter = v.leftGripCenter;
    this.rightGripCenter = v.rightGripCenter;
    this.leftGripAnchor = v.leftGripAnchor;
    this.rightGripAnchor = v.rightGripAnchor;
    this.seatHolder = v.seatHolder;
    this.forkTravel = 0;
    this.rearTravel = 0;
    this._syncActiveHeadAnchor();
  }

  /**
   * Asynchronously upgrade the BMX variant with the REAL high-poly GLBs & 2K PBR textures!
   */
  async loadRealParts(gltfLoader, texLoader) {
    const bmx = this.variants.BMX;
    const S = bmx.spec;
    const M = bmx.mats;

    const mountFrame = (fScene, holder) => {
      fScene.traverse((o) => {
        if (o.isMesh) {
          ensureBoxUVs(o.geometry, 8.0);
          o.castShadow = true;
          o.receiveShadow = true;
          o.material = M.frame;
        }
      });
      const framePivot = new THREE.Group();
      framePivot.position.set(0, S.wheelRadius, S.rearZ);
      framePivot.rotation.x = -FRAME_PITCH_RAD;
      framePivot.scale.set(1.0, 1.0, 1.036);
      fScene.position.set(0, 0.0174, 0.3449);
      framePivot.add(fScene);
      holder.add(framePivot);
    };

    const safeTex = (url, isColor) => texLoader
      ? texLoader.loadAsync(url).then((t) => {
          t.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
          t.flipY = false;
          return t;
        }).catch(() => null)
      : Promise.resolve(null);

    const loadCcbyBmx = async (url, prefix, frameHolder, forkHolder, flagKey) => {
      try {
        const g = await gltfLoader.loadAsync(url);
        const fMesh = g.scene.getObjectByName(`${prefix}_Frame`);
        const kMesh = g.scene.getObjectByName(`${prefix}_Fork`);
        if (fMesh && frameHolder) {
          fMesh.traverse((o) => {
            if (o.isMesh) {
              ensureBoxUVs(o.geometry, 8.0);
              o.castShadow = true;
              o.receiveShadow = true;
              o.material = M.frame;
            }
          });
          frameHolder.add(fMesh);
        }
        if (kMesh && forkHolder) {
          kMesh.traverse((o) => {
            if (o.isMesh) {
              ensureBoxUVs(o.geometry, 8.0);
              o.castShadow = true;
              o.receiveShadow = true;
              o.material = M.fork;
            }
          });
          forkHolder.add(kMesh);
        }
        bmx[flagKey] = Boolean(fMesh);
      } catch (e) {
        console.warn(`CC-BY BMX ${prefix} not loaded:`, e);
      }
    };

    // Load ALL real BMX GLBs & 2K PBR textures in parallel for fast startup!
    await Promise.all([
      // 1a. Stolen E-Train v2
      gltfLoader.loadAsync('../mods/stolen-etrain-frame/output/stolen_etrain_frame_v2.glb')
        .then((fGltf) => { mountFrame(fGltf.scene, bmx.realFrameV2Holder); bmx.hasRealV2 = true; })
        .catch((e) => console.warn('Fallback BMX frame v2 kept:', e)),

      // 1b. Stolen E-Train v1
      gltfLoader.loadAsync('../mods/stolen-etrain-frame/output/stolen_etrain_frame.glb')
        .then((fGltf1) => { mountFrame(fGltf1.scene, bmx.realFrameV1Holder); bmx.hasRealV1 = true; })
        .catch((e) => console.warn('BMX frame v1 not loaded:', e)),

      // 2. KHE MAC2+ Tires
      Promise.all([
        gltfLoader.loadAsync('../mods/khe-mac2-tires/output/khe_mac2_tire.glb'),
        safeTex('../mods/khe-mac2-tires/output/khe_mac2_albedo_tanwall.png', true),
        safeTex('../mods/khe-mac2-tires/output/khe_mac2_albedo_blackwall.png', true),
        safeTex('../mods/khe-mac2-tires/output/khe_mac2_ao.png', true),
        safeTex('../mods/khe-mac2-tires/output/khe_mac2_normal.png', false),
      ]).then(([tGltf, tTan, tBlk, tAo, tNrm]) => {
        this._bmxTextures.tireTan = tTan;
        this._bmxTextures.tireBlack = tBlk;
        this._bmxTextures.tireAo = tAo;
        const realTireMat = new THREE.MeshPhysicalMaterial({
          map: tTan,
          normalMap: tNrm,
          normalScale: new THREE.Vector2(2.6, 2.6),
          bumpMap: tNrm,
          bumpScale: 0.016,
          roughnessMap: (this._pbrTex && this._pbrTex.tireRubberRough) || null,
          roughness: 0.92,
          metalness: 0.0,
          clearcoat: 0.0,
          sheen: 0.20,
          sheenRoughness: 0.92,
          sheenColor: new THREE.Color(0x45474b),
          envMapIntensity: 0.22,
        });
        this._bmxRealTireMat = realTireMat;
        const rScale = S.wheelRadius / 0.257;
        const prepTire = (root) => {
          root.scale.set(1.10, rScale, rScale);
          root.traverse((o) => {
            if (o.isMesh) {
              o.castShadow = true;
              o.receiveShadow = true;
              o.material = realTireMat;
            }
          });
          return root;
        };
        bmx.rearWheel.add(prepTire(tGltf.scene));
        bmx.frontWheel.add(prepTire(tGltf.scene.clone(true)));
        if (bmx.rearFallbackTire) bmx.rearFallbackTire.visible = false;
        if (bmx.frontFallbackTire) bmx.frontFallbackTire.visible = false;
      }).catch((e) => console.warn('Fallback BMX tires kept:', e)),

      // 3. Odyssey Aitken Quilted Pivotal Seat
      Promise.all([
        gltfLoader.loadAsync('../mods/odyssey-aitken-seat/output/odyssey_aitken_pivotal_seat.glb'),
        safeTex('../mods/odyssey-aitken-seat/output/aitken_albedo_black.png', true),
        safeTex('../mods/odyssey-aitken-seat/output/aitken_albedo_brown.png', true),
        safeTex('../mods/odyssey-aitken-seat/output/aitken_normal.png', false),
      ]).then(([sGltf, sBlk, sBrn, sNrm]) => {
        this._bmxTextures.seatBlack = sBlk;
        this._bmxTextures.seatBrown = sBrn;
        const realSeatMat = new THREE.MeshPhysicalMaterial({
          map: sBlk,
          normalMap: sNrm,
          normalScale: new THREE.Vector2(1.05, 1.05),
          roughness: 0.88,
          metalness: 0.0,
          sheen: 0.30,
          sheenRoughness: 0.84,
          sheenColor: new THREE.Color(0x4a4540),
          envMapIntensity: 0.26,
        });
        this._bmxRealSeatMat = realSeatMat;
        sGltf.scene.traverse((o) => {
          if (o.isMesh) {
            o.castShadow = true;
            o.receiveShadow = true;
            o.material = realSeatMat;
          }
        });
        bmx.aitkenSeatHolder.add(sGltf.scene);
        bmx.hasAitkenSeat = true;
        bmx.fallbackSeat.visible = false;
      }).catch((e) => console.warn('Fallback BMX seat kept:', e)),

      // 4. Sculpted Fat Pivotal Seat
      gltfLoader.loadAsync('assets/bmx_pivotal_seat.glb?v=0.2.0').then((pGltf) => {
        const mountPivotal = (targetVariant, scale = 1.0) => {
          if (!targetVariant || !targetVariant.seatHolder) return;
          const clone = pGltf.scene.clone(true);
          clone.scale.setScalar(scale);
          clone.traverse((o) => {
            if (!o.isMesh) return;
            if (o.name && o.name.includes('Post') && targetVariant.seatPostTube) {
              // Replaced by real coaxial telescoping 25.4mm Pivotal seatpost (zero kink at steep seat angles!)
              o.visible = false;
              return;
            }
            o.castShadow = true;
            o.receiveShadow = true;
            o.material = (o.name && o.name.includes('Post')) ? this.darkHardwareMat : targetVariant.mats.seat;
          });
          if (targetVariant.pivotalSeatHolder) {
            targetVariant.pivotalSeatHolder.add(clone);
            targetVariant.hasPivotalSeat = true;
          } else {
            targetVariant.seatHolder.add(clone);
          }
          if (targetVariant.fallbackSeat) targetVariant.fallbackSeat.visible = false;
        };
        mountPivotal(this.variants.BMX, 1.0);
        mountPivotal(this.variants.BMX24, 1.04);
        mountPivotal(this.variants.MTB, 1.05);
      }).catch((e) => console.warn('Sculpted Pivotal seat not loaded:', e)),

      // 5. CC-BY-4.0 Street Pro 20" & Wanderer Street articulated Frames + Forks
      loadCcbyBmx('assets/bmx_streetpro.glb?v=0.2.0', 'SP', bmx.realFrameStreetProHolder, bmx.realForkStreetProHolder, 'hasStreetPro'),
      loadCcbyBmx('assets/bmx_wanderer.glb?v=0.2.0', 'WN', bmx.realFrameWandererHolder, bmx.realForkWandererHolder, 'hasWanderer'),

      // 6. Photorealistic Blender 5.3 Pro BMX Hardware Pack
      gltfLoader.loadAsync('assets/bmx_pro_parts.glb?v=0.2.9').then((proGltf) => {
        const proScene = proGltf.scene;
        const bindProMats = (obj, vmats) => {
          obj.traverse((o) => {
            if (!o.isMesh) return;
            ensureBoxUVs(o.geometry, 14.0);
            o.castShadow = true;
            o.receiveShadow = true;
            const nm = o.name || '';
            if (nm.includes('Hardware')) o.material = this.chromeHardwareMat;
            else if (nm.includes('Pedal_Body') || nm.includes('Guard')) o.material = vmats.pedals || this.darkHardwareMat;
            else if (nm.includes('Dark') || nm.includes('BB_Caps')) o.material = this.darkHardwareMat;
            else if (nm.includes('Stem_Body') || nm.includes('Sprocket_Body') || nm.includes('BarEnd') || nm.includes('Hub_Rear_Body')) o.material = vmats.accent;
            else if (nm.includes('Cranks_Body')) o.material = vmats.cranks;
            else if (nm.includes('Fork_Body')) o.material = vmats.fork;
            else if (nm.includes('Grip_Rubber')) o.material = vmats.grips;
            else if (nm.includes('Peg_Sleeve')) o.material = vmats.pegs;
          });
        };

        const srcStem = proScene.getObjectByName('BMX_Stem');
        const srcPedal = proScene.getObjectByName('BMX_Pedal');
        const srcBB = proScene.getObjectByName('BMX_BB');
        const srcCranks = proScene.getObjectByName('BMX_Cranks');
        const srcSprocket = proScene.getObjectByName('BMX_Sprocket_25T');
        const srcGrip = proScene.getObjectByName('BMX_Grip');
        const srcFork = proScene.getObjectByName('BMX_Fork_Pro');
        const srcPeg = proScene.getObjectByName('BMX_Peg');
        const srcHubRear = proScene.getObjectByName('BMX_Hub_Rear');

        if (srcStem) {
          for (const vk of ['BMX', 'BMX24']) {
            const v = this.variants[vk];
            if (!v || !v.stemMount) continue;
            const st = srcStem.clone(true);
            bindProMats(st, v.mats);
            v.stemMount.add(st);
            if (v.procStem) v.procStem.visible = false;
          }
        }
        if (srcPedal) {
          for (const v of Object.values(this.variants)) {
            if (!v || !v.leftPedalMesh || !v.rightPedalMesh) continue;
            const pL = srcPedal.clone(true);
            bindProMats(pL, v.mats);
            v.leftPedalMesh.add(pL);
            const pR = srcPedal.clone(true);
            pR.rotation.y = Math.PI;
            bindProMats(pR, v.mats);
            v.rightPedalMesh.add(pR);
            if (v.leftPedalFallback) v.leftPedalFallback.visible = false;
            if (v.rightPedalFallback) v.rightPedalFallback.visible = false;
          }
        }
        for (const vk of ['BMX', 'BMX24']) {
          const v = this.variants[vk];
          if (!v) continue;
          const cScale = vk === 'BMX24' ? (0.175 / 0.170) : 1.0;
          if (srcBB && v.container) {
            const bb = srcBB.clone(true);
            bb.position.set(...v.spec.bbPos);
            bindProMats(bb, v.mats);
            v.container.add(bb);
            if (v.procBb) v.procBb.visible = false;
          }
          if (srcCranks && v.crankPivot) {
            const cr = srcCranks.clone(true);
            cr.scale.set(1.0, 1.0, cScale);
            bindProMats(cr, v.mats);
            v.crankPivot.add(cr);
            if (v.procCranks) v.procCranks.visible = false;
          }
          if (srcSprocket && v.crankPivot && !v.dynSprocketHolder) {
            const sp = srcSprocket.clone(true);
            sp.position.set(-0.048, 0, 0);
            if (vk === 'BMX24') sp.scale.setScalar(1.04);
            bindProMats(sp, v.mats);
            v.crankPivot.add(sp);
            if (v.procSprocket) v.procSprocket.visible = false;
          }
        }
        if (srcFork && bmx.realForkProHolder) {
          const fk = srcFork.clone(true);
          bindProMats(fk, M);
          bmx.realForkProHolder.add(fk);
          bmx.hasProFork = true;
        }
        if (srcGrip && bmx.gripMounts) {
          const xAxis = new THREE.Vector3(1, 0, 0);
          const vA = new THREE.Vector3();
          const vB = new THREE.Vector3();
          const dir = new THREE.Vector3();
          for (const gm of bmx.gripMounts) {
            vA.set(...gm.start);
            vB.set(...gm.end);
            dir.subVectors(vB, vA);
            const len = dir.length();
            const gObj = srcGrip.clone(true);
            gObj.position.copy(vA);
            gObj.quaternion.setFromUnitVectors(xAxis, dir.normalize());
            gObj.scale.set(len / 0.138, 1.0, 1.0);
            bindProMats(gObj, M);
            gm.grp.add(gObj);
            if (gm.fallback) gm.fallback.visible = false;
          }
        }
        if (srcPeg && bmx.pegMounts) {
          for (const pm of bmx.pegMounts) {
            const pg = srcPeg.clone(true);
            pg.position.set(...pm.pos);
            if (pm.side < 0) pg.rotation.y = Math.PI;
            bindProMats(pg, M);
            pm.grp.add(pg);
            if (pm.fallback) pm.fallback.visible = false;
          }
        }
        if (srcHubRear && bmx.rearWheel) {
          const hr = srcHubRear.clone(true);
          bindProMats(hr, M);
          // Hide static 9T GLB cog so our dynamic 8-13T CNC driver cog renders cleanly at exact chainline!
          if (bmx.dynDriverHolder) {
            hr.traverse((o) => { if (o.isMesh && o.name && o.name.includes('Hardware')) o.visible = false; });
          }
          bmx.rearWheel.add(hr);
          if (bmx.rearHubFallback) bmx.rearHubFallback.visible = false;
        }
      }).catch((e) => console.warn('Pro BMX parts GLB not loaded:', e)),
    ]);

    if (this._lastSettings) {
      this.applySettings(this._lastSettings);
    } else {
      this.applySettings({});
    }
  }

  _stepTireSquash(hdt, phys, v, S) {
    // Real-Time Tire Contact-Patch Compression ("Reifen eindellen") driven by landing impulses,
    // rear-wheel-first touchdown, transition centripetal G, manual load & rider+bike mass!
    const grounded = phys.state === 'GROUND' || phys.state === 'MANUAL' || phys.state === 'WALLRIDE';
    const isManRear = phys.state === 'MANUAL' && phys.manualType === 'MANUAL';
    const isManFront = phys.state === 'MANUAL' && phys.manualType === 'NOSE MANUAL';
    const frontTouching = grounded && !isManRear;
    const rearTouching = grounded && !isManFront;

    const massLoad = phys.getMassMetrics ? phys.getMassMetrics().impactMult : 1.0;
    const centG = Math.max(0, phys.centripetalG || 0);
    // Fat 2.4-2.5" BMX tires visibly deform up to ~23 mm (8.8% of radius); skinny 700c Fixie tires ~4.2%!
    const maxSquash = S.fixedGear ? 0.042 : (S.hasSuspension ? 0.068 : 0.092);
    const stiffness = S.fixedGear ? 210.0 : 145.0;
    const damping = S.fixedGear ? 21.0 : 14.5;

    // Impulses from rear-wheel-first landing, dual landing, or heavy transition compression
    const fImp = (phys.frontTireImpulse || 0) + (!phys.rearLandFirst && phys.landImpulse > 0.2 ? phys.landImpulse * 0.55 : 0);
    const rImp = (phys.rearTireImpulse || 0) + (phys.landImpulse > 0.2 ? phys.landImpulse * (phys.rearLandFirst ? 0.85 : 0.62) : 0);
    if (fImp > 0.15 && frontTouching) {
      this.frontTireSquashV += Math.min(10.0, fImp) * 0.22 * massLoad;
    }
    if (rImp > 0.15 && rearTouching) {
      this.rearTireSquashV += Math.min(10.0, rImp) * 0.24 * massLoad;
    }

    const gSquash = THREE.MathUtils.clamp(centG * 0.0042 * massLoad, 0, maxSquash * 0.52);
    const crouchSquash = (phys.crouchAmt || 0) * 0.012 * massLoad;
    const landStatic = (phys.landCompress || 0) * 0.036 * massLoad;
    const tgtFront = frontTouching
      ? THREE.MathUtils.clamp((0.008 + gSquash + crouchSquash + landStatic * 0.85 + (isManFront ? 0.028 : 0)) * massLoad, 0, maxSquash)
      : 0;
    const tgtRear = rearTouching
      ? THREE.MathUtils.clamp((0.011 + gSquash + crouchSquash * 1.15 + landStatic + (isManRear ? 0.032 : 0)) * massLoad, 0, maxSquash)
      : 0;

    this.frontTireSquashV += ((tgtFront - this.frontTireSquash) * stiffness - this.frontTireSquashV * damping) * hdt;
    this.frontTireSquash = THREE.MathUtils.clamp(this.frontTireSquash + this.frontTireSquashV * hdt, 0, maxSquash);
    if (!frontTouching) {
      this.frontTireSquash *= Math.exp(-18 * hdt);
      this.frontTireSquashV *= Math.exp(-16 * hdt);
    }

    this.rearTireSquashV += ((tgtRear - this.rearTireSquash) * stiffness - this.rearTireSquashV * damping) * hdt;
    this.rearTireSquash = THREE.MathUtils.clamp(this.rearTireSquash + this.rearTireSquashV * hdt, 0, maxSquash);
    if (!rearTouching) {
      this.rearTireSquash *= Math.exp(-18 * hdt);
      this.rearTireSquashV *= Math.exp(-16 * hdt);
    }

    if (v.frontWheelSquash) {
      const sf = this.frontTireSquash;
      v.frontWheelSquash.scale.set(1 + sf * 0.62, 1 - sf, 1 + sf * 0.22);
    }
    if (v.rearWheelSquash) {
      const sr = this.rearTireSquash;
      v.rearWheelSquash.scale.set(1 + sr * 0.62, 1 - sr, 1 + sr * 0.22);
    }
  }

  update(dt, phys) {
    if (phys.mode && phys.mode !== 'SKATE' && phys.mode !== this.bikeStyle) {
      this.setBikeStyle(phys.mode);
    }
    const v = this.activeVariant;
    const S = this.activeSpec;
    const hdt = Math.min(dt, 0.04);

    // 1. Rotate front & rear wheels independently from live physics angular velocity/angle
    //    (rear brake/fixie skid locks rear wheel while front rolls; manuals free-coast lifted wheel; air brake stops rear wheel!)
    const signedSpd = phys.signedSpeed !== undefined ? phys.signedSpeed : Math.hypot(phys.vel.x, phys.vel.z);
    const fixieSkidding = S.fixedGear && Boolean(phys.fixieSkidAmt > 0.15) && phys.state === 'GROUND';
    const hasSplitWheels = Number.isFinite(phys.frontWheelAngle) && Number.isFinite(phys.rearWheelAngle)
      && (Math.abs(phys.frontWheelAngle) > 1e-6 || Math.abs(phys.rearWheelAngle) > 1e-6 || Math.abs(phys.frontWheelOmega || 0) > 1e-4 || Math.abs(phys.rearWheelOmega || 0) > 1e-4);
    const prevWheelAngle = this.wheelAngle;
    if (hasSplitWheels) {
      v.frontWheel.rotation.x = phys.frontWheelAngle;
      v.rearWheel.rotation.x = phys.rearWheelAngle;
      this.wheelAngle = phys.rearWheelAngle;
    } else {
      const dWheelFallback = (phys.state === 'GROUND' || phys.state === 'MANUAL' || phys.state === 'WALLRIDE')
        ? (signedSpd / S.wheelRadius) * hdt
        : (signedSpd / S.wheelRadius) * hdt * 0.72;
      this.wheelAngle += dWheelFallback;
      v.frontWheel.rotation.x = this.wheelAngle;
      if (!fixieSkidding) {
        v.rearWheel.rotation.x = this.wheelAngle;
      }
    }
    const dWheel = THREE.MathUtils.clamp(this.wheelAngle - prevWheelAngle, -2.5, 2.5);

    this.contactShadow.visible = phys.state === 'GROUND' || phys.state === 'MANUAL' || phys.state === 'WALLRIDE';

    // 2. Crank drivetrain:
    //    - FIXIE: 100% mechanically locked fixed-cog drivetrain (pedals spin forward rolling forward, BACKWARD in fakie, LOCK on skid!)
    //    - BMX / MTB Cassette: back-pedals visibly in fakie! Freecoaster: holds cranks level in fakie!
    //    - Forward pedaling cadence scales cleanly with ground speed!
    const td = phys.bmxTurndown || 0;
    const tdDir = phys.bmxTurndownDir || 1;
    const tdAng = (phys.bmxTurndownAngle !== undefined && phys.bmxTurndownAngle !== 0)
      ? phys.bmxTurndownAngle
      : (td * Math.PI * tdDir);
    const tdBase = THREE.MathUtils.clamp(Math.abs(tdAng) / Math.PI, 0, 1);
    const tdOver = phys.bmxTurndownOverclick !== undefined
      ? THREE.MathUtils.clamp(phys.bmxTurndownOverclick, 0, 1)
      : THREE.MathUtils.clamp((Math.abs(tdAng) - Math.PI) / ((50 * Math.PI) / 180), 0, 1);

    const prevCrankAngle = this.crankAngle;
    const stanceSign = (phys.getFootSign ? phys.getFootSign() : 1); // +1 = Left foot fwd (Regular), -1 = Right foot fwd (Goofy)
    const stanceCrankOff = stanceSign < 0 ? Math.PI : 0;
    if (this._lastCrankStance !== stanceSign) {
      this._lastCrankStance = stanceSign;
      this.crankAngle = Math.round((this.crankAngle - stanceCrankOff) / (Math.PI * 2)) * (Math.PI * 2) + stanceCrankOff;
    }
    const crankFlipAngle = (phys.state === 'AIR' && !phys.trickCaught && !S.fixedGear) ? (phys.bmxCrankflip || 0) : 0;
    const isCassetteFakie = !S.fixedGear && phys.isFakie && (phys.state === 'GROUND' || (phys.state === 'MANUAL' && phys.manualType !== 'NOSE MANUAL')) && (phys.settings?.bmxHubType !== 'freecoaster');
    const gearBackRatio = (v.frontTeeth && v.rearTeeth) ? (v.rearTeeth / v.frontTeeth) : 0.36;
    const isEtPedaling = phys.state === 'AIR' && (phys.bmxEtAmt || 0) > 0.05 && Math.abs(crankFlipAngle) < 0.01;
    if (isEtPedaling) {
      // Iconic mid-air E.T. trick: crisp forward sky-pedaling cadence (~1.9 rev/s) driving cranks, pedals & half-link chain!
      this.crankAngle += hdt * (12.0 * THREE.MathUtils.clamp(phys.bmxEtAmt || 1, 0.25, 1.0));
    } else if (S.fixedGear) {
      if (fixieSkidding) {
        const nearestLevel = Math.round((this.crankAngle - stanceCrankOff) / (Math.PI * 2)) * (Math.PI * 2) + stanceCrankOff;
        this.crankAngle += (nearestLevel - this.crankAngle) * Math.min(1, hdt * 14);
      } else {
        this.crankAngle += dWheel * 0.56;
      }
    } else if (isCassetteFakie) {
      this.crankAngle += dWheel * gearBackRatio; // Mechanically exact rearT/frontT Cassette back-pedaling in fakie!
    } else if (phys.state === 'GROUND' && phys.pushPhase > 0.001 && !phys.isFakie) {
      const cadence = THREE.MathUtils.clamp((5.8 + Math.abs(signedSpd) * 0.55) * (gearBackRatio / 0.36), 4.6, 13.0);
      this.crankAngle += hdt * cadence;
    } else if (Math.abs(crankFlipAngle) < 0.01) {
      // Real BMX Turndown cranks in ~70-82 deg forward ("Kurbeln reingetreten") so BOTH legs extend straight along the frame!
      const tdCrankOff = phys.state === 'AIR' ? (tdBase * (Math.PI * 0.38) + tdOver * (Math.PI * 0.06)) : 0;
      const baseLevel = Math.round((this.crankAngle - stanceCrankOff - tdCrankOff) / (Math.PI * 2)) * (Math.PI * 2) + stanceCrankOff;
      const targetCrank = baseLevel + tdCrankOff;
      this.crankAngle += (targetCrank - this.crankAngle) * Math.min(1, hdt * (tdBase > 0.02 ? 18 : 9));
    }
    const dCrank = this.crankAngle - prevCrankAngle;
    if (v.halfLinkChain && Math.abs(dCrank) > 1e-5) {
      v.halfLinkChain.advance(dCrank * v.halfLinkChain.frontRadius);
    }
    const totalCrankAngle = this.crankAngle + crankFlipAngle;
    v.crankPivot.rotation.x = totalCrankAngle;
    v.leftPedalMesh.rotation.x = -totalCrankAngle;
    v.rightPedalMesh.rotation.x = -totalCrankAngle;

    // 3. Direct Physics-Coupled MTB Suspension (100% synced with skatePhysics.js mtbForkComp & mtbRearComp!)
    //    - Hardtail: rearSwingarm stays 100% rigid (zero dropout detachment!)
    //    - Full-Sus: rearSwingarm hinges cleanly around main BB pivot + shock piston & rocker compress!
    //    - NO redundant forkPitchComp (skatePhysics.js already drives chassis suspPitch in phys.boardPitch!)
    const isFullSus = Boolean(S.hasSuspension && phys.settings && phys.settings.mtbSuspType === 'fullsus');
    if (S.hasSuspension && v.forkLower) {
      const physFork = THREE.MathUtils.clamp(phys.mtbForkComp || 0, 0, 0.18);
      const physRear = isFullSus ? THREE.MathUtils.clamp(phys.mtbRearComp || 0, 0, 0.16) : 0;
      this.forkTravel += (physFork - this.forkTravel) * Math.min(1, hdt * 28);
      this.rearTravel += (physRear - this.rearTravel) * Math.min(1, hdt * 28);
      v.forkLower.position.set(0, (v.forkGeoBaseY || 0) - v.forkAxis.y * this.forkTravel, -v.forkAxis.z * this.forkTravel);
      if (v.rearSwingarm) {
        // Right-handed +X rotation lifts -Z rear axle UPWARD by rearTravel (y' = y0*cos - (-0.353)*sin > 0) while keeping hub locked in dropouts!
        const swAng = isFullSus ? Math.atan2(this.rearTravel, v.swingarmLen || 0.36) : 0;
        v.rearSwingarm.rotation.x = swAng;
        if (v.shockShaft && v.shockAxis) {
          const shockSlide = this.rearTravel * 0.42;
          v.shockShaft.position.set(0, v.shockAxis.y * shockSlide, v.shockAxis.z * shockSlide);
        }
        if (v.rockerLink) {
          v.rockerLink.rotation.x = swAng * 1.15;
        }
      }
    }

    // 4. Single-track bicycle roll-into-turn + pronounced out-of-saddle pedal sprint rock (live BMX Streets sheet 01: ~+-8 deg!)
    const pedalRock = (phys.state === 'GROUND' && (phys.pushPhase > 0.001 || (S.fixedGear && Math.abs(signedSpd) > 2.0 && !fixieSkidding)) && !phys.isFakie)
      ? Math.cos(this.crankAngle) * (S.fixedGear ? 0.048 : 0.132)
      : 0;
    const carveRoll = (phys.state === 'GROUND' || phys.state === 'MANUAL' || phys.state === 'GRIND') ? (phys.rollAngle || 0) + pedalRock : 0;

    // 5. Physics-driven Tailwhip & Footjam Whip circular handlebar motion
    const footjamActive = Boolean(phys.whipActive && phys.whipMode === 'FOOTJAM');
    const airWhipActive = Boolean(phys.state === 'AIR' && phys.whipActive && phys.whipMode === 'AIR');
    const whipBarX = phys.whipBarX || 0;
    const whipBarY = phys.whipBarY || 0;
    const whipBarZ = phys.whipBarZ || 0;
    const whipDrive = phys.whipBarDrive || 0;
    const kickRecoilX = (airWhipActive || footjamActive) ? -(phys.whipDir || 0) * (phys.whipKickForce || 0) * 0.016 : 0;

    // Clean, controlled whip tilt (~+-7 deg roll, ~+-6 deg pitch) + bike drops ~10cm below rider's straight arms!
    let whipEnv = 0;
    if (airWhipActive) {
      const wDir = phys.whipDir || -1;
      const inE = THREE.MathUtils.clamp((phys.whipElapsed || 0) / 0.07, 0, 1);
      const remC = Math.abs((wDir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      const outE = phys.whipCatching ? THREE.MathUtils.clamp((remC - 0.05) / 0.65, 0, 1) : 1.0;
      whipEnv = inE * outE;
    }
    const whipDescendFade = airWhipActive
      ? THREE.MathUtils.clamp(((phys.vel ? phys.vel.y : 0) + 1.2) / 2.4, 0, 1) * whipEnv
      : 0;
    const whipRoll = airWhipActive
      ? (-whipBarX * 1.45 + kickRecoilX * 1.35) * Math.max(0.25, whipEnv)
      : (footjamActive ? (-whipBarX * 1.65 + kickRecoilX * 1.1) : 0);
    const whipPitch = airWhipActive
      ? (whipBarZ * 0.45 * whipDescendFade)
      : (footjamActive ? (whipBarZ * 1.35) : 0);
    const whipBarTwist = (airWhipActive || footjamActive) ? (phys.whipBarTwist || 0) : 0;
    const whipBikeDropY = -0.098 * whipEnv;
    const whipOrbitX = airWhipActive ? (whipBarX + kickRecoilX) : 0;
    const whipOrbitY = airWhipActive ? (whipBarY + whipBikeDropY) : 0;
    const whipOrbitZ = airWhipActive ? whipBarZ : 0;
    this.airWhipRoll = airWhipActive ? whipRoll : 0;
    this.airWhipPitch = airWhipActive ? whipPitch : 0;
    this.airWhipDropY = whipBikeDropY;

    const inv = phys.bmxInvert || 0;
    const invDir = phys.bmxInvertDir || 1;
    const lb = phys.bmxLookback || 0;
    const lbDir = phys.bmxLookbackDir || 1;
    const tb = phys.bmxToboggan || 0;
    const tbDir = phys.bmxTobogganDir || 1;
    const nh = phys.bmxNoHander || 0;
    const oh = phys.bmxOneHander || 0;
    const ohSide = phys.bmxOneHanderSide || 1;
    const of = phys.bmxOneFooter || 0;
    const ofSide = phys.bmxOneFooterSide || 1;
    const cc = phys.bmxCanCan || 0;
    const ccSide = phys.bmxCanCanSide || -1;
    const dumped = phys.bmxDumpedSpin || 0;

    // Step real-time tire contact-patch squash ("Reifen eindellen")
    this._stepTireSquash(hdt, phys, v, S);

    const xupAng = phys.bmxXUpAngle || 0;
    const xupOver = (phys.state === 'AIR' || phys.state === 'GRIND' || (phys.state === 'MANUAL' && phys.manualType === 'MANUAL'))
      ? THREE.MathUtils.clamp((Math.abs(xupAng) - Math.PI) / ((70 * Math.PI) / 180), 0, 1)
      : 0;
    const xupTweakRoll = xupOver * Math.sign(xupAng || 1) * 0.16;

    // Differentiated BMX trick bike geometry (matched 1:1 to Harz video & pro references!):
    // - INVERT / TABLETOP: folded ~85 deg flat sideways (1.48 rad) underneath upright rider + bars turned -0.38 rad!
    // - LOOKBACK: pushed flat sideways (roll 1.06 rad, yaw 0.42 rad, bars 0.42 rad) with extended pushing legs!
    // - TRUE TURNDOWN (Clicked 180 deg -> Overclicked 230 deg!): steep nose-up (0.94 -> 1.16 rad = ~62-75 deg!) + sideways kick yaw & clearance roll!
    // - TOBOGGAN: nose-down (-0.48 rad) + bars ~83 deg sideways!
    // - TUCK NO HANDER: ~25 deg nose-up (0.44 rad) tucked tightly into rider lap/thighs (matching 56.36s video)!
    // - DUMPED 360: ~26 deg nose-up (0.44 rad) underneath compact athletic spinning rider (matching 51.60s video)!
    const airRoll = phys.state === 'AIR'
      ? (phys.bmxTabletop * 1.42 + inv * 1.44 * invDir + lb * 1.06 * lbDir + (tdBase * 0.30 + tdOver * 0.12) * tdDir + whipRoll + (phys.airQuarterRoll || 0) + (phys.gyroPrecessRoll || 0) * 0.35 + xupTweakRoll - tb * 0.14 * tbDir - oh * 0.10 * ohSide - of * 0.10 * ofSide + cc * 0.16 * ccSide)
      : (footjamActive ? whipRoll : 0);
    const airPitch = (phys.bmxFlipPitch || 0) + tdBase * 1.04 + tdOver * 0.14 + lb * 0.14 - tb * 0.46 + inv * 0.16 + nh * 0.44 + dumped * 0.44 + whipPitch;
    // MTB uses exact 1:1 suspension dive pitch; BMX/BMX24 keep exact *1.15 matching _exactBmxPegOffsets (0.000 mm peg contact!)
    const wtPitch = phys.state === 'GROUND' ? (phys.weightTransferPitch || 0) : 0;
    const pitch = -(phys.boardPitch + wtPitch) * (S.hasSuspension ? 1.0 : 1.15) - airPitch;
    const airStickYaw = phys.state === 'AIR' ? (phys.airStickYaw || 0) : 0;
    // Conservation of angular momentum: during Turndown, frame kicks OPPOSITE (-tdDir) while bars & shoulders counter-rotate (+tdDir)!
    const turndownYaw = -(tdBase * 0.24 + tdOver * 0.14) * tdDir + lb * 0.42 * lbDir + inv * 0.14 * invDir + airStickYaw;
    const slideYaw = 0;

    // Mathematically EXACT 0.000 mm tire-ground contact pivot INCLUDING real-time tire squash & MTB suspension!
    let pivotLiftY = 0;
    let pivotShiftZ = 0;
    if (phys.state === 'MANUAL' || phys.state === 'GROUND') {
      const cp = Math.cos(pitch);
      const sp = Math.sin(pitch);
      const rollComp = footjamActive ? Math.cos(airRoll) : 1.0;
      const effFrontR = S.wheelRadius * (1 - this.frontTireSquash);
      const effRearR = S.wheelRadius * (1 - this.rearTireSquash);
      const frontAxleY = S.wheelRadius + (S.hasSuspension ? this.forkTravel * Math.cos(S.headAngle) : 0);
      const frontAxleZ = S.frontZ - (S.hasSuspension ? this.forkTravel * Math.sin(S.headAngle) : 0);
      const rearAxleY = S.wheelRadius + (isFullSus ? this.rearTravel : 0);
      const yRearBottom = rearAxleY * cp * rollComp - S.rearZ * sp - effRearR;
      const yFrontBottom = frontAxleY * cp * rollComp - frontAxleZ * sp - effFrontR;
      pivotLiftY = THREE.MathUtils.clamp(-Math.min(yRearBottom, yFrontBottom), -0.24, 0.45);
      if (pitch > 0.01 && !S.hasSuspension) {
        pivotShiftZ = S.frontZ - (S.wheelRadius * sp + S.frontZ * cp);
      } else if (pitch > 0.05 && S.hasSuspension && phys.manualType === 'NOSE MANUAL') {
        pivotShiftZ = frontAxleZ - (frontAxleY * sp + frontAxleZ * cp);
      } else if (pitch < -0.01) {
        pivotShiftZ = S.rearZ - (rearAxleY * sp + S.rearZ * cp);
      }
    }
    const sagLift = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? Math.max(0, phys.wheelSagY || 0) : 0;
    const tuckLiftY = phys.state === 'AIR' ? (phys.tuckAmt || 0) * 0.14 : 0;
    this.tiltPivot.position.set(whipOrbitX, pivotLiftY + sagLift + whipOrbitY + tuckLiftY, pivotShiftZ + whipOrbitZ);
    this.tiltPivot.rotation.order = 'YXZ';
    this.tiltPivot.rotation.set(pitch, (phys.state === 'GRIND' ? phys.boardYaw : slideYaw) + turndownYaw, carveRoll + airRoll);

    // Handlebar steering (+ counter-steer during drift, fixie skid, or crooked Tailwhip landing scrub!)
    const steerSign = phys.isFakie ? -1 : 1;
    const driftCounterSteer = Math.max(phys.rearSlideAmt || 0, phys.fixieSkidAmt || 0, Math.min(1, Math.abs(phys.revertSlip || 0) * 1.6)) * (phys.slipAngle || 0) * 0.42;
    const steerAngle = phys.state === 'GROUND' || phys.state === 'MANUAL'
      ? (-phys.carveLean * 0.34 * steerSign + driftCounterSteer)
      : 0;
    const barExtras = xupAng
      + tdAng
      + lb * 0.42 * lbDir
      - inv * 0.36 * invDir
      + tb * Math.PI * 0.38 * tbDir
      + whipBarTwist;
    this.barSpinPivot.rotation.y = steerAngle + (phys.bmxBarSpin || 0) + barExtras;
    this.frameSpinPivot.rotation.y = phys.bmxTailwhip || 0;
  }
}
