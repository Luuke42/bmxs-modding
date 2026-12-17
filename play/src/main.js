// Skate 3 Browser Test-Ride Engine for BMX Streets Mods (All 6 Maps)
// Three.js WebGL2 + Rigged Phase I Clone Trooper (66-bone 2-Bone IK) + Flick-It Physics
// Supports Gamepad, Keyboard, and Mobile Multi-Touch (Virtual Joystick + Flick-It Pad)
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OBJLoader } from 'three/addons/loaders/OBJLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Sky } from 'three/addons/objects/Sky.js';
import { unmirrorUnityGltf, SpatialCollider } from './collider.js';
import { SkateAudio } from './audio.js';
import { Skate3Physics } from './skatePhysics.js';
import { CloneSkaterRig } from './skaterRig.js';

const SHARED_TEX = '../mods/bockenem-skatepark/output/textures/';

// Exact Mat_0..Mat_N PBR material definitions matching each GLB's exported material indices
// Format: { tex: baseName (loads _albedo.png & _normal.png), dir?: overrideDir, rep: worldTilePerMeter,
//           rough?: number, metal?: number, tint?: hex, emissive?: hex, emissiveIntensity?: number,
//           normalScale?: number, skipCollider?: boolean, matType?: 0|1|2|3 }
export const MAPS = [
  {
    id: 'bockenem',
    name: 'Skatepark Bockenem',
    subtitle: 'Outdoor Concrete & Asphalt Plaza',
    glb: '../mods/bockenem-skatepark/output/bockenem_skatepark.glb',
    splines: '../mods/bockenem-skatepark/output/grind_splines.json',
    texDir: '../mods/bockenem-skatepark/output/textures/',
    isIndoor: false,
    skyTop: 0x2f74c6,
    skyHorizon: 0xd2e7f9,
    fogColor: 0xcbe2f5,
    fogDensity: 0.0018,
    matMap: {
      Mat_0: { tex: 'asphalt', rep: 0.34, rough: 0.86, normalScale: 0.85 },
      Mat_1: { tex: 'concrete', rep: 0.38, rough: 0.78, normalScale: 0.75 },
      Mat_2: { tex: 'galvanized_steel', rep: 0.8, rough: 0.26, metal: 0.86, normalScale: 0.5 },
      Mat_3: { tex: 'grass', rep: 0.25, rough: 0.94, normalScale: 0.7 },
      Mat_4: { tex: 'white_plaster', rep: 0.35, rough: 0.86 },
      Mat_5: { tex: 'roof_tiles', rep: 0.45, rough: 0.82, skipCollider: true },
      Mat_6: { tex: 'foliage', rep: 0.5, rough: 0.90, skipCollider: true },
      Mat_7: { rough: 0.14, metal: 0.55, tint: 0x2a3946 },
      Mat_8: { tex: 'brick_pavers', rep: 0.55, rough: 0.84 },
      Mat_9: { tex: 'brick_pavers', rep: 0.55, rough: 0.84 },
      Mat_10: { tex: 'foliage', rep: 0.5, rough: 0.90, skipCollider: true },
      Mat_11: { tex: 'bark', rep: 0.55, rough: 0.90 },
      Mat_12: { tex: 'foliage', rep: 0.5, rough: 0.90, skipCollider: true },
      Mat_15: { tex: 'foliage', rep: 0.5, rough: 0.90, skipCollider: true },
    },
  },
  {
    id: 'silberhoehe',
    name: 'Skatepark Silberhoehe',
    subtitle: 'Halle (Saale) -- 1.35x Scale Pool & Street',
    glb: '../mods/silberhoehe-skatepark/output/silberhoehe_skatepark.glb',
    splines: '../mods/silberhoehe-skatepark/output/grind_splines.json',
    texDir: '../mods/silberhoehe-skatepark/output/textures/',
    isIndoor: false,
    skyTop: 0x3679c8,
    skyHorizon: 0xd4e8f8,
    fogColor: 0xcce2f3,
    fogDensity: 0.0017,
    matMap: {
      Mat_0: { tex: 'slabs', rep: 0.36, rough: 0.82, normalScale: 0.8 },
      Mat_1: { tex: 'green_paint', rep: 0.42, rough: 0.72, normalScale: 0.65 },
      Mat_2: { tex: 'deck_pavers', rep: 0.55, rough: 0.84, normalScale: 0.85 },
      Mat_3: { tex: 'galvanized_steel', dir: SHARED_TEX, rep: 0.8, rough: 0.26, metal: 0.84 },
      Mat_4: { tex: 'asphalt', dir: SHARED_TEX, rep: 0.34, rough: 0.86 },
      Mat_5: { tex: 'grass', dir: SHARED_TEX, rep: 0.25, rough: 0.94 },
      Mat_6: { tex: 'asphalt', dir: SHARED_TEX, rep: 0.34, rough: 0.86 },
      Mat_7: { tex: 'concrete', dir: SHARED_TEX, rep: 0.38, rough: 0.80 },
      Mat_8: { tex: 'concrete', dir: SHARED_TEX, rep: 0.38, rough: 0.82, tint: 0xdcccb6 },
      Mat_12: { tex: 'foliage', dir: SHARED_TEX, rep: 0.5, rough: 0.90, skipCollider: true },
      Mat_14: { rough: 0.14, metal: 0.55, tint: 0x283442 },
      Mat_15: { tex: 'white_plaster', dir: SHARED_TEX, rep: 0.35, rough: 0.86 },
      Mat_16: { tex: 'concrete', dir: SHARED_TEX, rep: 0.40, rough: 0.80 },
      Mat_17: { tex: 'bark', dir: SHARED_TEX, rep: 0.55, rough: 0.90 },
      Mat_18: { tex: 'foliage', dir: SHARED_TEX, rep: 0.5, rough: 0.90, skipCollider: true },
    },
  },
  {
    id: 'ochtersum',
    name: 'Skatepark Ochtersum',
    subtitle: 'Hildesheim -- 1.2x Wood Miniramp & Plaza',
    glb: '../mods/ochtersum-skatepark/output/ochtersum_skatepark.glb',
    splines: '../mods/ochtersum-skatepark/output/grind_splines.json',
    texDir: '../mods/ochtersum-skatepark/output/textures/',
    isIndoor: false,
    skyTop: 0x357ac6,
    skyHorizon: 0xd6eaf9,
    fogColor: 0xcfe4f4,
    fogDensity: 0.0017,
    matMap: {
      Mat_0: { tex: 'wood', rep: 0.44, rough: 0.74, normalScale: 0.75 },
      Mat_1: { tex: 'wood_dark', rep: 0.46, rough: 0.78, normalScale: 0.75 },
      Mat_2: { tex: 'wood_white', rep: 0.44, rough: 0.76, normalScale: 0.7 },
      Mat_3: { tex: 'wood_dark', rep: 0.48, rough: 0.80, tint: 0x8a8580 },
      Mat_4: { tex: 'wood_grey', rep: 0.44, rough: 0.76, normalScale: 0.75 },
      Mat_5: { tex: 'pavers', rep: 0.52, rough: 0.84, normalScale: 0.85 },
      Mat_6: { tex: 'wood_slats', rep: 0.55, rough: 0.78, normalScale: 0.8 },
      Mat_7: { rough: 0.24, metal: 0.78, tint: 0xe64696 },
      Mat_8: { tex: 'galvanized_steel', dir: SHARED_TEX, rep: 0.8, rough: 0.26, metal: 0.85 },
      Mat_9: { tex: 'grass', dir: SHARED_TEX, rep: 0.25, rough: 0.94 },
      Mat_10: { tex: 'asphalt', dir: SHARED_TEX, rep: 0.34, rough: 0.86 },
      Mat_13: { tex: 'white_plaster', dir: SHARED_TEX, rep: 0.35, rough: 0.86 },
      Mat_16: { rough: 0.14, metal: 0.55, tint: 0x283442 },
      Mat_20: { tex: 'bark', dir: SHARED_TEX, rep: 0.55, rough: 0.90 },
      Mat_21: { tex: 'foliage', dir: SHARED_TEX, rep: 0.5, rough: 0.90, skipCollider: true },
    },
  },
  {
    id: 'troyes',
    name: 'Troyes Bowl 2014 + La Chapelle',
    subtitle: 'France -- 1.2x Twin Concrete Bowl & Plaza',
    glb: '../mods/troyes-bowl-2014/output/troyes_bowl_2014.glb',
    splines: '../mods/troyes-bowl-2014/output/grind_splines.json',
    texDir: '../mods/troyes-bowl-2014/output/textures/',
    isIndoor: false,
    skyTop: 0x2a70c4,
    skyHorizon: 0xdcedfa,
    fogColor: 0xd0e4f5,
    fogDensity: 0.0015,
    matMap: {
      Mat_0: { tex: 'bowl_concrete', rep: 0.38, rough: 0.72, normalScale: 0.75 },
      Mat_1: { tex: 'bowl_flatbottom', rep: 0.38, rough: 0.70, normalScale: 0.7 },
      Mat_2: { tex: 'bowl_wall_concrete', rep: 0.40, rough: 0.74, normalScale: 0.75 },
      Mat_3: { tex: 'deck_concrete', rep: 0.40, rough: 0.78, normalScale: 0.75 },
      Mat_4: { tex: 'chapelle_concrete', rep: 0.38, rough: 0.74, normalScale: 0.75 },
      Mat_5: { tex: 'chapelle_planter_cream', rep: 0.46, rough: 0.84, normalScale: 0.7 },
      Mat_6: { tex: 'chapelle_red_ledge', rep: 0.48, rough: 0.72, normalScale: 0.75 },
      Mat_7: { tex: 'gravel_border', rep: 0.55, rough: 0.92, normalScale: 0.9 },
      Mat_8: { tex: 'grass', dir: SHARED_TEX, rep: 0.25, rough: 0.94 },
      Mat_9: { tex: 'bark', dir: SHARED_TEX, rep: 0.55, rough: 0.90 },
      Mat_10: { tex: 'foliage', dir: SHARED_TEX, rep: 0.5, rough: 0.90, skipCollider: true },
      Mat_11: { tex: 'coping_steel', rep: 0.8, rough: 0.24, metal: 0.86 },
      Mat_13: { tex: 'grass', dir: SHARED_TEX, rep: 0.25, rough: 0.94 },
      Mat_14: { tex: 'troyes_stucco', rep: 0.42, rough: 0.84 },
      Mat_15: { tex: 'plaza_red_paving', rep: 0.52, rough: 0.82, normalScale: 0.8 },
      Mat_16: { tex: 'asphalt', dir: SHARED_TEX, rep: 0.34, rough: 0.86 },
      Mat_17: { tex: 'grass', dir: SHARED_TEX, rep: 0.25, rough: 0.94 },
      Mat_18: { tex: 'troyes_stucco', rep: 0.42, rough: 0.84 },
      Mat_20: { tex: 'hubba_rust_steel', rep: 0.75, rough: 0.58, metal: 0.58 },
    },
  },
  {
    id: 'harzroll',
    name: 'Harzroll BMX Halle',
    subtitle: 'Halberstadt -- Indoor Birch Plywood Hall',
    glb: '../mods/harzroll-bmx-halle/output/harzroll_bmx_halle.glb',
    splines: '../mods/harzroll-bmx-halle/output/grind_splines.json',
    texDir: '../mods/harzroll-bmx-halle/output/textures/',
    isIndoor: true,
    indoorBounds: { minX: -16.4, maxX: 16.4, minZ: -7.7, maxZ: 7.7, maxY: 5.85 },
    skyTop: 0x161920,
    skyHorizon: 0x262422,
    fogColor: 0x221f1c,
    fogDensity: 0.0040,
    matMap: {
      Mat_0: { tex: 'plywood_floor', rep: 0.38, rough: 0.70, normalScale: 0.85, tint: 0xeae0cc },
      Mat_1: { tex: 'brick_wall', rep: 0.48, rough: 0.86, normalScale: 1.05, tint: 0xe8d9ca },
      Mat_2: { tex: 'corrugated_steel', rep: 0.55, rough: 0.42, metal: 0.68, normalScale: 0.85 },
      Mat_3: { tex: 'frosted_window', rep: 0.35, rough: 0.32, emissive: 0xbfe2f8, emissiveIntensity: 0.85 },
      Mat_4: { tex: 'ceiling_white', rep: 0.35, rough: 0.90, tint: 0xe6e2da, skipCollider: true },
      Mat_5: { rough: 0.2, tint: 0xfff8e6, emissive: 0xfff0c8, emissiveIntensity: 2.6, skipCollider: true },
      Mat_6: { tex: 'raw_wood_side', rep: 0.50, rough: 0.84, normalScale: 0.9, tint: 0xc2a07e },
      Mat_7: { tex: 'foam_cubes', rep: 1.0, rough: 0.95, skipCollider: true },
      Mat_8: { tex: 'birch_plywood', rep: 0.42, rough: 0.66, normalScale: 0.85, tint: 0xf4ead8 },
      Mat_9: { tex: 'orange_wall_panel', rep: 0.42, rough: 0.72, normalScale: 0.75 },
      Mat_10: { tex: 'coping_steel', rep: 0.8, rough: 0.20, metal: 0.90 },
    },
  },
  {
    id: 'garden',
    name: 'Garden Miniramp',
    subtitle: 'Backyard Spine + 1.5 m Wobbel + 2 m Wallride & Pine Forest',
    glb: '../mods/garden-miniramp/output/garden_miniramp.glb',
    splines: '../mods/garden-miniramp/output/grind_splines.json',
    texDir: '../mods/garden-miniramp/output/textures/',
    foliageUrl: '../mods/garden-miniramp/output/foliage_placements.json',
    isIndoor: false,
    skyTop: 0x2c6dc2,
    skyHorizon: 0xd0e8f8,
    fogColor: 0xc8e2f3,
    fogDensity: 0.0020,
    matMap: {
      Mat_0: { tex: 'garden_grass', rep: 0.28, rough: 0.92, normalScale: 0.75 },
      Mat_1: { tex: 'dark_wood_timber', rep: 0.52, rough: 0.80, normalScale: 0.85 },
      Mat_2: { tex: 'dark_wood_ramp', rep: 0.44, rough: 0.70, normalScale: 0.8 },
      Mat_3: { tex: 'dark_wood_deck', rep: 0.48, rough: 0.76, normalScale: 0.8 },
      Mat_4: { tex: 'coping_steel', rep: 0.85, rough: 0.22, metal: 0.88, normalScale: 0.5 },
      Mat_5: { tex: 'house_wood_cladding', rep: 0.46, rough: 0.82, normalScale: 0.85 },
      Mat_6: { tex: 'roof_slate', rep: 0.55, rough: 0.84, normalScale: 0.85, skipCollider: true },
      Mat_7: { rough: 0.42, metal: 0.35, tint: 0x2a2c30 },
      Mat_8: { rough: 0.10, metal: 0.65, tint: 0x354d5f },
    },
  },
];

// ---- DOM HUD References ----
const $ = (id) => document.getElementById(id);
const hud = {
  loading: $('loadingOverlay'),
  loadingText: $('loadingText'),
  mapSelect: $('mapSelect'),
  mapSubtitle: $('mapSubtitle'),
  modeToggleBtn: $('modeToggleBtn'),
  hintStrip: $('hintStrip'),
  trickBanner: $('trickBanner'),
  comboLine: $('comboLine'),
  comboMult: $('comboMult'),
  totalScore: $('totalScore'),
  speedVal: $('speedVal'),
  statePill: $('statePill'),
  balanceWrap: $('balanceWrap'),
  balanceNeedle: $('balanceNeedle'),
  gamepadBadge: $('gamepadBadge'),
  camBtn: $('camBtn'),
  riderToggleBtn: $('riderToggleBtn'),
  muteBtn: $('muteBtn'),
  helpBtn: $('helpBtn'),
  helpModal: $('helpModal'),
  helpClose: $('helpClose'),
  markerSetBtn: $('markerSetBtn'),
  markerGoBtn: $('markerGoBtn'),
  touchToggleBtn: $('touchToggleBtn'),
  touchHud: $('touchHud'),
  joyZone: $('joyZone'),
  joyKnob: $('joyKnob'),
  flickCanvas: $('flickCanvas'),
  btnPush: $('btnPush'),
  btnPumpGrab: $('btnPumpGrab'),
  btnQuickFlip: $('btnQuickFlip'),
  btnQuickBar: $('btnQuickBar'),
};

// ---- Three.js Scene & Renderer ----
const canvas = $('gameCanvas');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc5dff4);
scene.fog = new THREE.FogExp2(0xc5dff4, 0.0018);

// Physically-based Atmospheric Sky (Preetham/Hosek-Wilkie) + Sky-PMREM IBL + RoomEnvironment IBL!
const pmrem = new THREE.PMREMGenerator(renderer);
const indoorEnvTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const sky = new Sky();
sky.scale.setScalar(300);
const skyU = sky.material.uniforms;
skyU['turbidity'].value = 3.2;
skyU['rayleigh'].value = 1.55;
skyU['mieCoefficient'].value = 0.005;
skyU['mieDirectionalG'].value = 0.82;
const sunVec = new THREE.Vector3().setFromSphericalCoords(1, THREE.MathUtils.degToRad(62), THREE.MathUtils.degToRad(38));
skyU['sunPosition'].value.copy(sunVec);
scene.add(sky);

// Bake crisp outdoor IBL directly from the atmospheric Sky so chrome, clearcoat & Clone armor reflect real sky & sun!
const skyEnvScene = new THREE.Scene();
const skyEnvClone = new Sky();
skyEnvClone.scale.setScalar(100);
Object.keys(skyU).forEach((k) => { skyEnvClone.material.uniforms[k].value = skyU[k].value; });
skyEnvScene.add(skyEnvClone);
const outdoorEnvTex = pmrem.fromScene(skyEnvScene, 0.02).texture;
pmrem.dispose();

scene.environment = outdoorEnvTex;
scene.environmentIntensity = 0.92;

const camera = new THREE.PerspectiveCamera(66, window.innerWidth / window.innerHeight, 0.12, 360);

// Permanent lighting rig (modulated cleanly per outdoor/indoor map)
const hemiLight = new THREE.HemisphereLight(0xcfe8ff, 0x6b5c49, 0.72);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xffe9c8, 2.85);
sunLight.position.set(28, 36, 22);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 1.5;
sunLight.shadow.camera.far = 110;
sunLight.shadow.camera.left = -22;
sunLight.shadow.camera.right = 22;
sunLight.shadow.camera.top = 22;
sunLight.shadow.camera.bottom = -22;
sunLight.shadow.bias = -0.00035;
sunLight.shadow.normalBias = 0.022;
scene.add(sunLight);
scene.add(sunLight.target);

// Indoor hall ceiling lights (intensity = 0 outdoors, warm industrial lamps inside Harzroll BMX Halle)
const indoorLights = [];
const indoorPositions = [
  [-10, 5.4, -3.5], [0, 5.4, -3.5], [10, 5.4, -3.5],
  [-10, 5.4, 3.5], [0, 5.4, 3.5], [10, 5.4, 3.5],
];
for (const [lx, ly, lz] of indoorPositions) {
  const pl = new THREE.PointLight(0xffdca8, 0, 24, 1.45);
  pl.position.set(lx, ly, lz);
  scene.add(pl);
  indoorLights.push(pl);
}
const indoorWindowFill = new THREE.DirectionalLight(0x9ed4ff, 0);
indoorWindowFill.position.set(0, 6, 18);
scene.add(indoorWindowFill);

// Session Marker flat ground sticker decal (NO glowing vertical beam!)
function buildMarkerStickerTexture() {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, 256, 256);
  // Crisp flat dark circle with yellow outer ring & red directional chevron
  ctx.beginPath();
  ctx.arc(128, 128, 108, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(14, 16, 20, 0.82)';
  ctx.fill();
  ctx.lineWidth = 14;
  ctx.strokeStyle = '#f5c518';
  ctx.stroke();
  // Forward arrow chevron pointing +Z (canvas top = -Y -> rotated flat to +Z)
  ctx.beginPath();
  ctx.moveTo(128, 48);
  ctx.lineTo(186, 140);
  ctx.lineTo(150, 140);
  ctx.lineTo(150, 194);
  ctx.lineTo(106, 194);
  ctx.lineTo(106, 140);
  ctx.lineTo(70, 140);
  ctx.closePath();
  ctx.fillStyle = '#e52521';
  ctx.fill();
  ctx.lineWidth = 5;
  ctx.strokeStyle = '#f5c518';
  ctx.stroke();
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const markerBeacon = new THREE.Group();
const markerRing = new THREE.Mesh(
  new THREE.PlaneGeometry(0.68, 0.68),
  new THREE.MeshBasicMaterial({
    map: buildMarkerStickerTexture(),
    transparent: true,
    opacity: 0.92,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
  })
);
markerRing.rotation.x = -Math.PI * 0.5;
markerRing.rotation.z = Math.PI; // Align arrow toward +Z when markerBeacon.rotation.y == 0
markerRing.position.y = 0.014;
markerBeacon.add(markerRing);
markerBeacon.visible = false;
scene.add(markerBeacon);

// ---- Core Systems ----
const gltfLoader = new GLTFLoader();
const objLoader = new OBJLoader();
const texLoader = new THREE.TextureLoader();
const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
const texCache = new Map();

const audio = new SkateAudio();
const collider = new SpatialCollider(2.5);
const physics = new Skate3Physics(audio);
const skater = new CloneSkaterRig();
scene.add(skater.root);

let currentMapGroup = null;
let currentMapConfig = MAPS[0];
let currentMapIdx = 0;
let isLoadingMap = false;

// ---- Texture Helper (1024px PBR Albedo + Normal Maps with World-Scale Box UVs!) ----
function getMapTexture(url, repeat = 1.0, isColor = true) {
  const key = `${url}|${repeat}|${isColor ? 'c' : 'n'}`;
  if (texCache.has(key)) return texCache.get(key);
  const tex = texLoader.load(url);
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeat, repeat);
  tex.anisotropy = maxAniso;
  texCache.set(key, tex);
  return tex;
}

// Compute crisp meter-scaled world-space box-projection UVs so every surface (flats, walls, curved transitions)
// displays sharp, uniform-density 1024px textures without stretching!
function buildBoxProjectionUVs(geometry, tilePerMeter = 0.42) {
  const pos = geometry.attributes.position;
  const nrm = geometry.attributes.normal;
  if (!pos) return;
  const arr = new Float32Array(pos.count * 2);
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    const nx = nrm ? Math.abs(nrm.getX(i)) : 0;
    const ny = nrm ? Math.abs(nrm.getY(i)) : 1;
    const nz = nrm ? Math.abs(nrm.getZ(i)) : 0;
    if (ny >= nx && ny >= nz) {
      arr[i * 2] = x * tilePerMeter;
      arr[i * 2 + 1] = z * tilePerMeter;
    } else if (nx >= nz) {
      arr[i * 2] = z * tilePerMeter;
      arr[i * 2 + 1] = y * tilePerMeter;
    } else {
      arr[i * 2] = x * tilePerMeter;
      arr[i * 2 + 1] = y * tilePerMeter;
    }
  }
  geometry.setAttribute('uv', new THREE.BufferAttribute(arr, 2));
}

function applyMapMaterials(root, mapCfg) {
  root.traverse((obj) => {
    if (!obj.isMesh) return;
    const mat = Array.isArray(obj.material) ? obj.material[0] : obj.material;
    const matName = (mat && mat.name) || '';
    const spec = mapCfg.matMap ? mapCfg.matMap[matName] : null;

    if (spec && spec.skipCollider) {
      obj.userData.skipCollider = true;
    }
    obj.castShadow = !mapCfg.isIndoor || !(spec && spec.skipCollider);
    obj.receiveShadow = true;

    if (!mat) return;
    if (spec) {
      if (spec.tex) {
        const dir = spec.dir || mapCfg.texDir;
        buildBoxProjectionUVs(obj.geometry, spec.rep || 0.42);
        mat.map = getMapTexture(`${dir}${spec.tex}_albedo.png`, 1.0, true);
        mat.normalMap = getMapTexture(`${dir}${spec.tex}_normal.png`, 1.0, false);
        const ns = spec.normalScale !== undefined ? spec.normalScale : 0.75;
        mat.normalScale = new THREE.Vector2(ns, ns);
        if (mat.color) mat.color.setHex(spec.tint !== undefined ? spec.tint : 0xffffff);
      } else if (spec.tint !== undefined && mat.color) {
        mat.color.setHex(spec.tint);
      }

      if (spec.rough !== undefined && mat.roughness !== undefined) mat.roughness = spec.rough;
      if (spec.metal !== undefined && mat.metalness !== undefined) mat.metalness = spec.metal;
      if (spec.emissive !== undefined) {
        mat.emissive = new THREE.Color(spec.emissive);
        mat.emissiveIntensity = spec.emissiveIntensity || 1.0;
      }
      if (mat.envMapIntensity !== undefined) {
        mat.envMapIntensity = spec.metal && spec.metal > 0.5 ? 1.35 : 0.65;
      }
      mat.needsUpdate = true;
    }
  });
}

// ---- REAL 3D Sketchfab Spruce & Poplar Forest Trees (InstancedMesh, CC BY 4.0) for Garden Miniramp! ----
const FOLIAGE_DIR = '../mods/bockenem-skatepark/output/foliage/';
const treeAssetCache = {};

async function loadRealTreeSpecies(species) {
  if (treeAssetCache[species]) return treeAssetCache[species];
  const [obj, barkAlb, branchAlb] = await Promise.all([
    objLoader.loadAsync(`${FOLIAGE_DIR}${species}_tree.obj`),
    texLoader.loadAsync(`${FOLIAGE_DIR}${species}_bark_albedo.png`),
    texLoader.loadAsync(`${FOLIAGE_DIR}${species}_branch_albedo.png`),
  ]);

  barkAlb.colorSpace = THREE.SRGBColorSpace;
  barkAlb.wrapS = barkAlb.wrapT = THREE.RepeatWrapping;

  branchAlb.colorSpace = THREE.SRGBColorSpace;
  branchAlb.anisotropy = Math.min(4, maxAniso);

  // Fast Lambert materials for distant forest foliage (huge GPU fillrate boost vs full PBR+normalMap on 100k leaves!)
  const barkMat = new THREE.MeshLambertMaterial({ map: barkAlb });
  const branchMat = new THREE.MeshLambertMaterial({
    map: branchAlb,
    alphaTest: 0.48,
    side: THREE.DoubleSide,
  });

  // Compute combined bounding box to normalize tree height to exact 1.0 m with base at y = 0!
  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  const hRaw = Math.max(0.1, box.max.y - box.min.y);
  const cx = (box.min.x + box.max.x) * 0.5;
  const cz = (box.min.z + box.max.z) * 0.5;
  const normScale = 1.0 / hRaw;

  const parts = [];
  obj.traverse((child) => {
    if (!child.isMesh || !child.geometry) return;
    const g = child.geometry.clone();
    g.translate(-cx, -box.min.y, -cz);
    g.scale(normScale, normScale, normScale);
    const isBranch = (child.name || '').toLowerCase().includes('branch');
    parts.push({ geometry: g, material: isBranch ? branchMat : barkMat });
  });

  treeAssetCache[species] = parts;
  return parts;
}

async function buildGardenForest(foliageUrl, parentGroup) {
  try {
    const res = await fetch(foliageUrl);
    if (!res.ok) return;
    const data = await res.json();
    // Keep the complete visible 360-degree inner forest ring (~28 closest trees) in WebGL so Garden Miniramp runs at crisp 60 FPS!
    const pickRing = (arr, maxCount) => [...arr]
      .sort((a, b) => Math.hypot(a.x, a.z) - Math.hypot(b.x, b.z))
      .slice(0, maxCount);
    const spruces = pickRing(data.spruce_trees || [], 22);
    const poplars = pickRing(data.poplar_trees || [], 8);
    const dummy = new THREE.Object3D();

    const spawnSpecies = async (species, list) => {
      if (!list.length) return;
      const parts = await loadRealTreeSpecies(species);
      for (const part of parts) {
        const im = new THREE.InstancedMesh(part.geometry, part.material, list.length);
        // Disable shadow-map pass on distant alpha-cutout trees -> massive ~8x WebGL FPS boost!
        im.castShadow = false;
        im.receiveShadow = false;
        list.forEach((tr, idx) => {
          const h = tr.height || 13.0;
          // Negate X from Unity-coord JSON so forest aligns 1:1 with unmirrored Three.js GLB!
          dummy.position.set(-tr.x, tr.y || -0.05, tr.z);
          dummy.rotation.set(0, THREE.MathUtils.degToRad(-(tr.rot_y_deg || 0)), 0);
          dummy.scale.setScalar(h);
          dummy.updateMatrix();
          im.setMatrixAt(idx, dummy.matrix);
        });
        im.instanceMatrix.needsUpdate = true;
        parentGroup.add(im);
      }
    };

    await Promise.all([
      spawnSpecies('spruce', spruces),
      spawnSpecies('poplar', poplars),
    ]);
  } catch (err) {
    console.warn('Real forest load failed:', err);
  }
}

// ---- Map Lighting & Loading ----
function configureLightingForMap(mapCfg) {
  scene.background.setHex(mapCfg.fogColor);
  scene.fog.color.setHex(mapCfg.fogColor);
  scene.fog.density = mapCfg.fogDensity;

  if (mapCfg.isIndoor) {
    sky.visible = false;
    scene.environment = indoorEnvTex;
    scene.environmentIntensity = 0.40;
    // Dramatic warm indoor overhead key light WITH real 2048px shadows (ceiling doesn't cast shadows)!
    sunLight.color.setHex(0xffe0b0);
    sunLight.intensity = 1.85;
    sunLight.castShadow = true;
    hemiLight.color.setHex(0xffe0b6);
    hemiLight.groundColor.setHex(0x3a2d20);
    hemiLight.intensity = 0.36;
    for (const pl of indoorLights) pl.intensity = 14.0;
    indoorWindowFill.intensity = 0.72;
    renderer.toneMappingExposure = 0.96;
  } else {
    sky.visible = true;
    scene.environment = outdoorEnvTex;
    scene.environmentIntensity = 0.92;
    sunLight.color.setHex(0xffe9c8);
    sunLight.intensity = 2.85;
    sunLight.castShadow = true;
    hemiLight.color.setHex(0xcfe8ff);
    hemiLight.groundColor.setHex(0x6b5c49);
    hemiLight.intensity = 0.68;
    for (const pl of indoorLights) pl.intensity = 0;
    indoorWindowFill.intensity = 0;
    renderer.toneMappingExposure = 1.04;
  }
}

async function loadMap(index) {
  if (isLoadingMap) return;
  isLoadingMap = true;
  currentMapIdx = ((index % MAPS.length) + MAPS.length) % MAPS.length;
  const mapCfg = MAPS[currentMapIdx];
  currentMapConfig = mapCfg;

  if (hud.mapSelect) hud.mapSelect.value = mapCfg.id;
  if (hud.mapSubtitle) hud.mapSubtitle.textContent = mapCfg.subtitle;
  showLoading(`Loading ${mapCfg.name}...`);

  try {
    // Dispose previous map
    if (currentMapGroup) {
      scene.remove(currentMapGroup);
      currentMapGroup.traverse((o) => {
        if (o.isMesh) {
          if (o.geometry) o.geometry.dispose();
        }
      });
      currentMapGroup = null;
    }

    configureLightingForMap(mapCfg);

    // Fetch GLB + grind_splines.json in parallel
    const [gltf, splineData] = await Promise.all([
      gltfLoader.loadAsync(mapCfg.glb),
      fetch(mapCfg.splines).then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
    ]);

    const mapGroup = new THREE.Group();
    const model = gltf.scene;
    unmirrorUnityGltf(model);
    applyMapMaterials(model, mapCfg);
    mapGroup.add(model);

    if (mapCfg.foliageUrl) {
      await buildGardenForest(mapCfg.foliageUrl, mapGroup);
    }

    scene.add(mapGroup);
    currentMapGroup = mapGroup;

    // Build spatial collider & grind splines
    const splineArr = splineData.grind_splines || splineData.splines || [];
    collider.buildFromScene(model, splineArr, mapCfg.isIndoor);
    if (mapCfg.indoorBounds) {
      collider.bounds = {
        minX: mapCfg.indoorBounds.minX,
        maxX: mapCfg.indoorBounds.maxX,
        minZ: mapCfg.indoorBounds.minZ,
        maxZ: mapCfg.indoorBounds.maxZ,
      };
    }

    // Spawn cleanly onto ground at spawn_point (negate X & yaw from Unity-coord JSON to match unmirrored Three.js GLB!)
    const sp = splineData.spawn_point || { x: 0, y: 0.4, z: 0, yaw_deg: 0 };
    const spX = -(sp.x || 0);
    const spZ = sp.z || 0;
    const spYaw = -(sp.yaw_deg || 0);
    const hit = collider.sampleGround(spX, (sp.y || 0.2) + 3.0, spZ, 8.0);
    const spawnPos = new THREE.Vector3(spX, hit ? hit.y + 0.02 : (sp.y || 0.2), spZ);
    physics.reset(spawnPos, spYaw);
    physics.showBanner(`${mapCfg.name.toUpperCase()}`);
    markerBeacon.position.copy(physics.markerPos);
    markerBeacon.visible = false;

    // Snap camera cleanly behind spawn
    snapCameraImmediate();

    // Update URL query string without reload
    const url = new URL(window.location.href);
    url.searchParams.set('map', mapCfg.id);
    window.history.replaceState({}, '', url);
  } catch (err) {
    console.error('Map load failed:', err);
    if (hud.loadingText) hud.loadingText.textContent = `Error loading ${mapCfg.name}: ${err.message}`;
    return;
  } finally {
    isLoadingMap = false;
    hideLoading();
  }
}

function showLoading(msg) {
  if (hud.loading) hud.loading.classList.remove('hidden');
  if (hud.loadingText) hud.loadingText.textContent = msg;
}
function hideLoading() {
  if (hud.loading) hud.loading.classList.add('hidden');
}

// ---- Unified Input Manager (Gamepad + Keyboard + Mobile Touch) ----
const keys = new Set();
let pendingQuickPop = false;
let pendingBabyHop = false;
let pendingDirectTrick = '';
let prevSpaceDown = false;
let cameraMode = 0; // 0 = Skate 3 Low Fisheye, 1 = High Overview

// Virtual keyboard Flick-It stick state (Arrow keys or I/J/K/L)
const kbStick = { x: 0, y: 0 };

// Mobile touch states
const touchState = {
  joyX: 0,
  joyY: 0,
  flickX: 0,
  flickY: 0,
  flickActive: false,
  flickTrail: [],
  push: false,
  pumpGrab: false,
};

window.addEventListener('keydown', (e) => {
  audio.unlock();
  const code = e.code;
  if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Tab'].includes(code)) {
    e.preventDefault();
  }
  if (!keys.has(code)) {
    if (code === 'Digit1') pendingDirectTrick = 'KICKFLIP';
    else if (code === 'Digit2') pendingDirectTrick = 'HEELFLIP';
    else if (code === 'Digit3') pendingDirectTrick = 'SHUVIT';
    else if (code === 'Digit4') pendingDirectTrick = 'TREFLIP';
    else if (code === 'KeyM') setMarker();
    else if (code === 'KeyR') gotoMarker();
    else if (code === 'KeyC') toggleCameraMode();
    else if (code === 'KeyB') pendingBabyHop = true;
    else if (code === 'KeyT') toggleOffBoardMode();
    else if (code === 'KeyP') toggleRiderVisible();
    else if (code === 'KeyV') cycleRideMode(1);
    else if (code === 'Tab' || code === 'BracketRight') loadMap(currentMapIdx + 1);
    else if (code === 'BracketLeft') loadMap(currentMapIdx - 1);
    else if (code === 'KeyH') toggleHelp();
  }
  keys.add(code);
});

window.addEventListener('keyup', (e) => {
  keys.delete(e.code);
});

// Gamepad edge-trigger memory
const prevGpButtons = new Array(20).fill(false);

function pollInput() {
  // 1. Keyboard base
  let steer = 0;
  if (keys.has('KeyA')) steer -= 1;
  if (keys.has('KeyD')) steer += 1;

  let pitch = 0;
  if (keys.has('KeyW')) pitch += 1;
  if (keys.has('KeyS')) pitch -= 1;

  let push = keys.has('KeyW') || keys.has('ShiftLeft') || keys.has('ShiftRight') || touchState.push;
  let brake = keys.has('KeyS');
  let crouch = keys.has('Space');
  let pump = keys.has('KeyQ') || keys.has('KeyE') || keys.has('Space') || touchState.pumpGrab;
  let grabLeft = keys.has('KeyQ') || touchState.pumpGrab;
  let grabRight = keys.has('KeyE');
  let manual = keys.has('KeyF');
  let l1 = false;
  let r1 = false;
  let l2 = false;
  let r2 = false;
  let r3 = false;
  let airPose = '';
  if (keys.has('Digit5')) airPose = 'SUPERMAN';
  else if (keys.has('Digit6')) airPose = 'NO_HANDER';
  else if (keys.has('Digit7')) airPose = 'TURNDOWN';
  else if (keys.has('Digit8')) airPose = 'TOBOGGAN';
  else if (keys.has('Digit9')) airPose = 'NO_FOOTER';
  else if (keys.has('Digit0') && physics.mode !== 'SKATE') airPose = 'ONE_HANDER';
  else if (keys.has('KeyU') && physics.mode !== 'SKATE') airPose = 'ONE_FOOTER';
  else if (keys.has('KeyQ') && physics.mode !== 'SKATE') airPose = 'TABLETOP';
  else if (keys.has('KeyE') && physics.mode !== 'SKATE') airPose = 'XUP';
  else if (keys.has('KeyX') && physics.mode !== 'SKATE') airPose = 'XUP_CCW';

  // Space release = quick Skate 3 Ollie / BMX Bunnyhop pop!
  if (prevSpaceDown && !crouch) {
    pendingQuickPop = true;
  }
  prevSpaceDown = crouch;

  // Virtual Keyboard Right Stick (Arrows or IJKL)
  let targetKbX = 0;
  let targetKbY = 0;
  if (keys.has('ArrowLeft') || keys.has('KeyJ')) targetKbX -= 1;
  if (keys.has('ArrowRight') || keys.has('KeyL')) targetKbX += 1;
  if (keys.has('ArrowUp') || keys.has('KeyI')) targetKbY += 1;
  if (keys.has('ArrowDown') || keys.has('KeyK')) targetKbY -= 1;
  kbStick.x += (targetKbX - kbStick.x) * 0.45;
  kbStick.y += (targetKbY - kbStick.y) * 0.45;

  let flickX = Math.abs(kbStick.x) > 0.04 ? kbStick.x : 0;
  let flickY = Math.abs(kbStick.y) > 0.04 ? kbStick.y : 0;

  // 2. Mobile touch joystick & Flick-It pad
  if (Math.abs(touchState.joyX) > 0.08) steer = touchState.joyX;
  if (Math.abs(touchState.joyY) > 0.12) pitch = touchState.joyY;
  if (touchState.joyY < -0.55) brake = true;
  if (touchState.flickActive) {
    flickX = touchState.flickX;
    flickY = touchState.flickY;
  }

  let l2Val = keys.has('KeyQ') ? 1 : 0;
  let r2Val = keys.has('KeyE') ? 1 : 0;
  let holdTrick = '';
  if (physics.mode !== 'SKATE') {
    if (keys.has('Digit1')) holdTrick = 'TAILWHIP_CW';
    else if (keys.has('Digit2')) holdTrick = 'BARSPIN_CW';
    else if (keys.has('Digit3')) holdTrick = 'TAILWHIP_CCW';
    else if (keys.has('Digit4')) holdTrick = 'CRANKFLIP';
  } else {
    if (keys.has('Digit1')) holdTrick = 'KICKFLIP';
    else if (keys.has('Digit2')) holdTrick = 'HEELFLIP';
    else if (keys.has('Digit3')) holdTrick = 'SHUVIT';
    else if (keys.has('Digit4')) holdTrick = 'TREFLIP';
  }
  if (keys.has('KeyG') || keys.has('ShiftRight')) r1 = true; // Keyboard RB/R1 equivalent for coping stalls/grinds

  // 3. Gamepad (Standard Xbox / PlayStation / DualSense mapping)
  let gpConnected = false;
  let rawLsX = 0, rawLsY = 0, rawRsX = 0, rawRsY = 0;
  const pads = navigator.getGamepads ? navigator.getGamepads() : [];
  for (const gp of pads) {
    if (!gp || !gp.connected) continue;
    gpConnected = true;

    const deadzone = (v, dz = 0.12) => (Math.abs(v) < dz ? 0 : Math.sign(v) * ((Math.abs(v) - dz) / (1 - dz)));
    const lsX = deadzone(gp.axes[0] || 0, physics.mode === 'SKATE' ? 0.10 : 0.14);
    const lsY = deadzone(-(gp.axes[1] || 0), physics.mode === 'SKATE' ? 0.10 : 0.18);
    const rsX = deadzone(gp.axes[2] || 0, 0.10);
    const rsY = deadzone(-(gp.axes[3] || 0), 0.10); // Up positive!
    rawLsX = lsX; rawLsY = lsY; rawRsX = rsX; rawRsY = rsY;

    const btn = (i) => Boolean(gp.buttons[i] && gp.buttons[i].pressed);
    const val = (i) => (gp.buttons[i] ? gp.buttons[i].value : 0);
    const justPressed = (i) => btn(i) && !prevGpButtons[i];

    if (btn(0)) { push = true; audio.unlock(); } // A / Cross = Pedal / Push / Walk Jump / Drone Up
    if (btn(1)) brake = true;                    // B / Circle = Brake / Drone Down
    if (justPressed(3)) toggleOffBoardMode();    // Y / Triangle = Dismount & Walk (Rider ON) / Free Drone Cam (Rider OFF)
    if (justPressed(12)) setMarker();            // D-Pad Up = Set Session Marker
    if (justPressed(13)) gotoMarker();           // D-Pad Down = Go to Session Marker
    if (justPressed(14)) cycleRideMode(-1);      // D-Pad Left = Prev Ride (BMX / MTB / FIXIE / BOARD)
    if (justPressed(15)) cycleRideMode(1);       // D-Pad Right = Next Ride (BMX / MTB / FIXIE / BOARD)
    if (justPressed(8)) toggleCameraMode();      // Select / View = Toggle Cam
    if (btn(11)) r3 = true;                      // R3 hold in air = subtle spin speed boost (+10%)
    if (justPressed(11)) pendingBabyHop = true;  // R3 tap on ground = Babyhop (~40 cm)
    if (justPressed(9)) cycleRideMode(1);        // Start = Cycle Ride Mode

    if (btn(4)) l1 = true;                       // L1 / LB = Left Hand (BMX) / Indy Grab (Skate)
    if (btn(5)) r1 = true;                       // R1 / RB = Right Hand / Coping Stall & Grind / Melon Grab (Skate)
    const lt = val(6);
    const rt = val(7);
    if (lt > 0.06) l2Val = Math.max(l2Val, lt);
    if (rt > 0.06) r2Val = Math.max(r2Val, rt);
    if (lt > 0.22) l2 = true;
    if (rt > 0.22) r2 = true;

    if (physics.mode === 'SKATE') {
      // SKATER XL authentic control layout:
      //   LT / RT Triggers = Carve / Lean / Steer on ground & Spin in air!
      //   Left Stick = Left Foot | Right Stick = Right Foot!
      //   L1 / R1 = Grabs in air (LT/RT stay strictly for spinning!)
      steer = THREE.MathUtils.clamp(rt - lt, -1, 1);
      grabLeft = l1;
      grabRight = r1;
      pump = (l2Val > 0.35 && r2Val > 0.35);
      // Keep flickX/flickY mirrored to back foot for legacy UI/hints
      flickX = rsX;
      flickY = rsY;
    } else {
      // BMX STREETS layout: LS = Steer / Pump / Air Spin & Flip, RS = Hop & Tricks, L1/R1 = Hands, L2/R2 = Feet!
      if (Math.abs(lsX) > 0) steer = lsX;
      if (Math.abs(lsY) > 0) pitch = lsY;
      if (Math.hypot(rsX, rsY) > 0.08) {
        flickX = rsX;
        flickY = rsY;
      }
      if (lt > 0.25) { grabLeft = true; pump = true; }
      if (rt > 0.25) { grabRight = true; pump = true; }
    }

    for (let i = 0; i < Math.min(20, gp.buttons.length); i++) {
      prevGpButtons[i] = btn(i);
    }
    break;
  }

  // Keyboard Q/E also carve/spin like LT/RT in Skate mode when no gamepad is connected
  if (!gpConnected && physics.mode === 'SKATE') {
    const trigSteer = r2Val - l2Val;
    if (Math.abs(trigSteer) > 0.05) steer = trigSteer;
  }

  if (hud.gamepadBadge) {
    hud.gamepadBadge.classList.toggle('connected', gpConnected);
    hud.gamepadBadge.textContent = gpConnected ? 'GAMEPAD READY' : 'KEYBOARD / TOUCH';
  }

  const out = {
    steer: THREE.MathUtils.clamp(steer, -1, 1),
    pitch: THREE.MathUtils.clamp(pitch, -1, 1),
    push,
    brake,
    crouch,
    pump,
    grabLeft,
    grabRight,
    manual,
    l1,
    r1,
    l2,
    r2,
    r3,
    l2Val,
    r2Val,
    holdTrick,
    airPose,
    hasGamepad: gpConnected,
    lsX: THREE.MathUtils.clamp(rawLsX, -1, 1),
    lsY: THREE.MathUtils.clamp(rawLsY, -1, 1),
    rsX: THREE.MathUtils.clamp(rawRsX, -1, 1),
    rsY: THREE.MathUtils.clamp(rawRsY, -1, 1),
    flickX: THREE.MathUtils.clamp(flickX, -1, 1),
    flickY: THREE.MathUtils.clamp(flickY, -1, 1),
    quickPop: pendingQuickPop,
    babyHop: pendingBabyHop,
    directTrick: pendingDirectTrick,
  };
  pendingQuickPop = false;
  pendingBabyHop = false;
  pendingDirectTrick = '';
  return out;
}

// ---- Mobile Multi-Touch Controls (Virtual Joystick + Visual Skate 3 Flick-It Pad) ----
function setupMobileTouchControls() {
  const isTouchDevice = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
  if (isTouchDevice && hud.touchHud) {
    hud.touchHud.classList.add('visible');
  }

  // Left Steering Joystick
  if (hud.joyZone && hud.joyKnob) {
    let joyPointerId = null;
    let cx = 0, cy = 0, radius = 48;

    const updateJoy = (clientX, clientY) => {
      const dx = clientX - cx;
      const dy = clientY - cy;
      const dist = Math.hypot(dx, dy);
      const clamped = Math.min(dist, radius);
      const ang = Math.atan2(dy, dx);
      const nx = (Math.cos(ang) * clamped) / radius;
      const ny = -(Math.sin(ang) * clamped) / radius;
      touchState.joyX = nx;
      touchState.joyY = ny;
      hud.joyKnob.style.transform = `translate(${nx * radius}px, ${-ny * radius}px)`;
    };

    hud.joyZone.addEventListener('pointerdown', (e) => {
      audio.unlock();
      e.preventDefault();
      joyPointerId = e.pointerId;
      hud.joyZone.setPointerCapture(e.pointerId);
      const rect = hud.joyZone.getBoundingClientRect();
      cx = rect.left + rect.width * 0.5;
      cy = rect.top + rect.height * 0.5;
      radius = rect.width * 0.36;
      updateJoy(e.clientX, e.clientY);
    });
    hud.joyZone.addEventListener('pointermove', (e) => {
      if (e.pointerId !== joyPointerId) return;
      e.preventDefault();
      updateJoy(e.clientX, e.clientY);
    });
    const endJoy = (e) => {
      if (e.pointerId !== joyPointerId) return;
      joyPointerId = null;
      touchState.joyX = 0;
      touchState.joyY = 0;
      hud.joyKnob.style.transform = 'translate(0px, 0px)';
    };
    hud.joyZone.addEventListener('pointerup', endJoy);
    hud.joyZone.addEventListener('pointercancel', endJoy);
  }

  // Right Skate 3 Flick-It Touch Pad with live glowing gesture trail!
  if (hud.flickCanvas) {
    const fCanvas = hud.flickCanvas;
    const fCtx = fCanvas.getContext('2d');
    let flickPointerId = null;

    const drawFlickPad = () => {
      const w = fCanvas.width;
      const h = fCanvas.height;
      fCtx.clearRect(0, 0, w, h);

      // Subtle crosshair & ring
      fCtx.strokeStyle = 'rgba(255,255,255,0.16)';
      fCtx.lineWidth = 1.5;
      fCtx.beginPath();
      fCtx.arc(w / 2, h / 2, w * 0.42, 0, Math.PI * 2);
      fCtx.stroke();
      fCtx.beginPath();
      fCtx.moveTo(w / 2, h * 0.14);
      fCtx.lineTo(w / 2, h * 0.86);
      fCtx.moveTo(w * 0.14, h / 2);
      fCtx.lineTo(w * 0.86, h / 2);
      fCtx.stroke();

      // Gesture trail
      const trail = touchState.flickTrail;
      if (trail.length > 1) {
        fCtx.strokeStyle = '#ffcb47';
        fCtx.lineWidth = 5;
        fCtx.lineCap = 'round';
        fCtx.lineJoin = 'round';
        fCtx.beginPath();
        fCtx.moveTo(trail[0].x, trail[0].y);
        for (let i = 1; i < trail.length; i++) fCtx.lineTo(trail[i].x, trail[i].y);
        fCtx.stroke();

        const tip = trail[trail.length - 1];
        fCtx.fillStyle = '#ffffff';
        fCtx.beginPath();
        fCtx.arc(tip.x, tip.y, 7, 0, Math.PI * 2);
        fCtx.fill();
      }
    };
    drawFlickPad();

    const updateFlick = (clientX, clientY) => {
      const rect = fCanvas.getBoundingClientRect();
      const px = ((clientX - rect.left) / rect.width) * fCanvas.width;
      const py = ((clientY - rect.top) / rect.height) * fCanvas.height;
      const nx = THREE.MathUtils.clamp(((clientX - rect.left) / rect.width - 0.5) * 2.3, -1, 1);
      const ny = THREE.MathUtils.clamp(-(((clientY - rect.top) / rect.height - 0.5) * 2.3), -1, 1);
      touchState.flickX = nx;
      touchState.flickY = ny;
      touchState.flickTrail.push({ x: px, y: py });
      if (touchState.flickTrail.length > 18) touchState.flickTrail.shift();
      drawFlickPad();
    };

    fCanvas.addEventListener('pointerdown', (e) => {
      audio.unlock();
      e.preventDefault();
      flickPointerId = e.pointerId;
      fCanvas.setPointerCapture(e.pointerId);
      touchState.flickActive = true;
      touchState.flickTrail = [];
      updateFlick(e.clientX, e.clientY);
    });
    fCanvas.addEventListener('pointermove', (e) => {
      if (e.pointerId !== flickPointerId) return;
      e.preventDefault();
      updateFlick(e.clientX, e.clientY);
    });
    const endFlick = (e) => {
      if (e.pointerId !== flickPointerId) return;
      flickPointerId = null;
      touchState.flickActive = false;
      touchState.flickX = 0;
      touchState.flickY = 0;
      touchState.flickTrail = [];
      drawFlickPad();
    };
    fCanvas.addEventListener('pointerup', endFlick);
    fCanvas.addEventListener('pointercancel', endFlick);
  }

  const bindHold = (el, prop) => {
    if (!el) return;
    el.addEventListener('pointerdown', (e) => { audio.unlock(); e.preventDefault(); touchState[prop] = true; el.classList.add('active'); });
    const off = () => { touchState[prop] = false; el.classList.remove('active'); };
    el.addEventListener('pointerup', off);
    el.addEventListener('pointercancel', off);
    el.addEventListener('pointerleave', off);
  };
  bindHold(hud.btnPush, 'push');
  bindHold(hud.btnPumpGrab, 'pumpGrab');
  if (hud.btnQuickFlip) {
    hud.btnQuickFlip.addEventListener('pointerdown', (e) => {
      audio.unlock();
      e.preventDefault();
      pendingDirectTrick = 'KICKFLIP';
    });
  }
  if (hud.btnQuickBar) {
    hud.btnQuickBar.addEventListener('pointerdown', (e) => {
      audio.unlock();
      e.preventDefault();
      pendingDirectTrick = 'HEELFLIP';
    });
  }
}

const RIDE_MODES = ['BMX', 'BMX24', 'MTB', 'FIXIE', 'SKATE'];
function cycleRideMode(delta = 1) {
  const idx = RIDE_MODES.indexOf(physics.mode);
  const next = RIDE_MODES[(idx + delta + RIDE_MODES.length) % RIDE_MODES.length];
  setRideMode(next);
}

// ---- Actions & UI Wiring ----
function setRideMode(mode) {
  const up = String(mode || 'BMX').toUpperCase();
  const m = RIDE_MODES.includes(up) ? up : 'BMX';
  const isBike = m !== 'SKATE';
  physics.setMode(m);
  skater.setMode(m);
  if (hud.modeToggleBtn) {
    const labels = { BMX: 'RIDE: 20" BMX', BMX24: 'RIDE: 24" BMX', MTB: 'RIDE: MTB', FIXIE: 'RIDE: FIXIE', SKATE: 'RIDE: BOARD' };
    hud.modeToggleBtn.textContent = labels[m] || 'RIDE: 20" BMX';
  }
  if (hud.btnPush) hud.btnPush.textContent = isBike ? 'PEDAL' : 'PUSH';
  if (hud.btnPumpGrab) hud.btnPumpGrab.textContent = isBike ? 'PUMP / TABLE' : 'PUMP / GRAB';
  if (hud.btnQuickFlip) hud.btnQuickFlip.textContent = isBike ? 'TAILWHIP' : 'KICKFLIP';
  if (hud.btnQuickBar) hud.btnQuickBar.textContent = isBike ? 'BARSPIN' : 'HEELFLIP';
  if (hud.hintStrip) {
    hud.hintStrip.innerHTML = isBike
      ? '<strong>W</strong> Pedal &middot; <strong>A/D</strong> Steer &middot; <strong>Space</strong> Hop &middot; <strong>1/2/6/8/0/U</strong> Tricks &middot; <strong>Q/E/X</strong> Table/X-Up &middot; <strong>V</strong> Switch Ride'
      : '<strong>W</strong> Push &middot; <strong>A/D</strong> Steer &middot; <strong>Space</strong> Ollie &middot; <strong>1-4</strong> Flips &middot; <strong>Q/E</strong> Grabs &middot; <strong>V</strong> Switch Ride';
  }
  const url = new URL(window.location.href);
  url.searchParams.set('mode', m.toLowerCase());
  window.history.replaceState({}, '', url);
}

function setMarker() {
  const viewYaw = physics.state === 'DRONE'
    ? physics.droneYaw
    : (physics.state === 'WALK' ? physics.walkCamYaw : physics.yaw);
  physics.setSessionMarker(viewYaw);
  const h = collider.sampleGround(physics.pos.x, physics.pos.y + 0.6, physics.pos.z, 3.0);
  markerBeacon.position.set(physics.pos.x, h ? h.y : physics.pos.y, physics.pos.z);
  markerBeacon.rotation.y = physics.markerYaw;
  markerBeacon.visible = true;
}
function gotoMarker() {
  physics.gotoSessionMarker();
  snapCameraImmediate();
}
// Hide character by default; user can toggle Rider On/Off via topbar button or P key
let riderVisible = false;
try {
  if (localStorage.getItem('bmxs_show_rider') === '1') riderVisible = true;
} catch { /* ignore storage errors */ }

function applyRiderVisibility(showBanner = false) {
  skater.setCharacterVisible(riderVisible);
  if (hud.riderToggleBtn) {
    hud.riderToggleBtn.textContent = riderVisible ? 'RIDER: ON' : 'RIDER: OFF';
    hud.riderToggleBtn.classList.toggle('accent', riderVisible);
  }
  try { localStorage.setItem('bmxs_show_rider', riderVisible ? '1' : '0'); } catch { /* ignore */ }
  // Seamlessly switch between Walk & Drone if toggled while off-board!
  if (physics.state === 'WALK' && !riderVisible) {
    physics.enterDroneMode(camPos.clone(), physics.walkCamYaw);
  } else if (physics.state === 'DRONE' && riderVisible) {
    const h = collider.sampleGround(physics.pos.x, physics.pos.y + 0.5, physics.pos.z, 30);
    if (h) physics.pos.y = h.y;
    physics.enterWalkMode(physics.droneYaw);
  } else if (showBanner) {
    physics.showBanner(riderVisible ? 'RIDER VISIBLE' : 'RIDER HIDDEN');
  }
}

function toggleOffBoardMode() {
  if (physics.state === 'WALK' || physics.state === 'DRONE') {
    physics.exitOffBoardMode(collider);
    snapCameraImmediate();
  } else if (riderVisible) {
    physics.enterWalkMode(camYaw);
  } else {
    physics.enterDroneMode(camPos.clone(), camYaw);
  }
}

function toggleRiderVisible() {
  riderVisible = !riderVisible;
  applyRiderVisibility(true);
}

function toggleCameraMode() {
  cameraMode = (cameraMode + 1) % 3;
  const labels = ['CAM: LOW FISHEYE', 'CAM: HIGH FOLLOW', 'CAM: 3/4 SIDE BMX'];
  if (hud.camBtn) hud.camBtn.textContent = labels[cameraMode];
  physics.showBanner(labels[cameraMode]);
}
function toggleHelp() {
  if (hud.helpModal) hud.helpModal.classList.toggle('hidden');
}

function setupUI() {
  if (hud.mapSelect) {
    hud.mapSelect.innerHTML = '';
    MAPS.forEach((m, i) => {
      const opt = document.createElement('option');
      opt.value = m.id;
      opt.textContent = `${i + 1}. ${m.name}`;
      hud.mapSelect.appendChild(opt);
    });
    hud.mapSelect.addEventListener('change', () => {
      audio.unlock();
      const idx = MAPS.findIndex((m) => m.id === hud.mapSelect.value);
      if (idx >= 0) loadMap(idx);
      hud.mapSelect.blur();
    });
  }
  if (hud.modeToggleBtn) {
    hud.modeToggleBtn.addEventListener('click', () => {
      audio.unlock();
      cycleRideMode(1);
    });
  }
  if (hud.camBtn) hud.camBtn.addEventListener('click', () => { audio.unlock(); toggleCameraMode(); });
  if (hud.riderToggleBtn) {
    hud.riderToggleBtn.addEventListener('click', () => { audio.unlock(); toggleRiderVisible(); });
  }
  applyRiderVisibility(false);
  if (hud.muteBtn) {
    hud.muteBtn.addEventListener('click', () => {
      audio.unlock();
      audio.muted = !audio.muted;
      hud.muteBtn.textContent = audio.muted ? 'SOUND: OFF' : 'SOUND: ON';
    });
  }
  if (hud.markerSetBtn) hud.markerSetBtn.addEventListener('click', () => { audio.unlock(); setMarker(); });
  if (hud.markerGoBtn) hud.markerGoBtn.addEventListener('click', () => { audio.unlock(); gotoMarker(); });
  if (hud.helpBtn) hud.helpBtn.addEventListener('click', toggleHelp);
  if (hud.helpClose) hud.helpClose.addEventListener('click', toggleHelp);
  if (hud.touchToggleBtn && hud.touchHud) {
    hud.touchToggleBtn.addEventListener('click', () => {
      hud.touchHud.classList.toggle('visible');
    });
  }
}

// ---- Skate 3 Follow Camera ----
const camPos = new THREE.Vector3(0, 2, -4);
const camLook = new THREE.Vector3(0, 1, 0);
let camYaw = 0;

function snapCameraImmediate() {
  camYaw = physics.yaw;
  const angle = cameraMode === 2 ? camYaw + 1.08 : camYaw;
  const dist = cameraMode === 0 ? 2.85 : (cameraMode === 1 ? 4.6 : 2.55);
  const height = cameraMode === 0 ? 1.08 : (cameraMode === 1 ? 2.3 : 1.02);
  camPos.set(
    physics.pos.x - Math.sin(angle) * dist,
    physics.pos.y + height,
    physics.pos.z - Math.cos(angle) * dist
  );
  camLook.set(physics.pos.x, physics.pos.y + 0.96, physics.pos.z);
  camera.position.copy(camPos);
  camera.lookAt(camLook);
}

function updateCamera(dt) {
  // 1) Free-Floating Drone Camera (Y / Triangle when Rider is OFF)
  if (physics.state === 'DRONE') {
    if (currentMapConfig.indoorBounds) {
      const ib = currentMapConfig.indoorBounds;
      physics.pos.x = THREE.MathUtils.clamp(physics.pos.x, ib.minX + 0.5, ib.maxX - 0.5);
      physics.pos.z = THREE.MathUtils.clamp(physics.pos.z, ib.minZ + 0.5, ib.maxZ - 0.5);
      physics.pos.y = THREE.MathUtils.clamp(physics.pos.y, 0.35, ib.maxY);
    }
    camPos.copy(physics.pos);
    camYaw = physics.droneYaw;
    const cp = Math.cos(physics.dronePitch);
    const sp = Math.sin(physics.dronePitch);
    camLook.set(
      camPos.x + Math.sin(physics.droneYaw) * cp * 4.0,
      camPos.y + sp * 4.0,
      camPos.z + Math.cos(physics.droneYaw) * cp * 4.0
    );
    if (Math.abs(camera.fov - 68) > 0.05) {
      camera.fov += (68 - camera.fov) * Math.min(1, dt * 6);
      camera.updateProjectionMatrix();
    }
    camera.position.copy(camPos);
    camera.lookAt(camLook);
    sunLight.position.set(camPos.x + (currentMapConfig.isIndoor ? 5 : 22), camPos.y + (currentMapConfig.isIndoor ? 16 : 28), camPos.z + (currentMapConfig.isIndoor ? 6 : 18));
    sunLight.target.position.set(camPos.x, 0, camPos.z);
    sunLight.target.updateMatrixWorld();
    return;
  }

  // 2) On-Foot Walking 3rd-Person Camera (Y / Triangle when Rider is ON)
  if (physics.state === 'WALK') {
    camYaw = physics.walkCamYaw;
    const targetPos = new THREE.Vector3(
      physics.pos.x - Math.sin(camYaw) * 3.1,
      physics.pos.y + 1.68,
      physics.pos.z - Math.cos(camYaw) * 3.1
    );
    if (currentMapConfig.indoorBounds) {
      const ib = currentMapConfig.indoorBounds;
      targetPos.x = THREE.MathUtils.clamp(targetPos.x, ib.minX + 0.5, ib.maxX - 0.5);
      targetPos.z = THREE.MathUtils.clamp(targetPos.z, ib.minZ + 0.5, ib.maxZ - 0.5);
      targetPos.y = Math.min(targetPos.y, ib.maxY);
    }
    const camGround = collider.sampleGround(targetPos.x, targetPos.y + 1.8, targetPos.z, 3.0);
    if (camGround && targetPos.y < camGround.y + 0.45) targetPos.y = camGround.y + 0.45;
    camPos.lerp(targetPos, Math.min(1, dt * 10));
    const lookTgt = new THREE.Vector3(physics.pos.x, physics.pos.y + 1.25, physics.pos.z);
    camLook.lerp(lookTgt, Math.min(1, dt * 12));
    if (Math.abs(camera.fov - 62) > 0.05) {
      camera.fov += (62 - camera.fov) * Math.min(1, dt * 6);
      camera.updateProjectionMatrix();
    }
    camera.position.copy(camPos);
    camera.lookAt(camLook);
    sunLight.position.set(physics.pos.x + (currentMapConfig.isIndoor ? 5 : 22), physics.pos.y + (currentMapConfig.isIndoor ? 16 : 28), physics.pos.z + (currentMapConfig.isIndoor ? 6 : 18));
    sunLight.target.position.set(physics.pos.x, physics.pos.y, physics.pos.z);
    sunLight.target.updateMatrixWorld();
    return;
  }

  const hSpeed = Math.hypot(physics.vel.x, physics.vel.z);
  // NEVER rotate camera when spinning in the air! Freeze camYaw while airborne so 180/360/540/720 spins look super clean!
  if (physics.state !== 'AIR') {
    const desiredYaw = hSpeed > 1.4
      ? Math.atan2(physics.vel.x, physics.vel.z)
      : physics.yaw;
    const angleDiff = Math.atan2(Math.sin(desiredYaw - camYaw), Math.cos(desiredYaw - camYaw));
    camYaw += angleDiff * Math.min(1, dt * (physics.isFakie ? 3.2 : 4.8));
  }

  const viewAngle = cameraMode === 2 ? camYaw + 1.08 : camYaw;
  const dist = cameraMode === 0 ? 2.75 + Math.min(0.65, hSpeed * 0.045) : (cameraMode === 1 ? 4.5 + Math.min(1.0, hSpeed * 0.06) : 2.55);
  const height = cameraMode === 0 ? 1.02 + (physics.state === 'AIR' ? 0.25 : 0) : (cameraMode === 1 ? 2.25 : 1.02);

  const targetPos = new THREE.Vector3(
    physics.pos.x - Math.sin(viewAngle) * dist,
    physics.pos.y + height,
    physics.pos.z - Math.cos(viewAngle) * dist
  );

  // Indoor camera clamping (Harzroll BMX Halle) so camera stays cleanly below ceiling & inside brick walls
  if (currentMapConfig.indoorBounds) {
    const ib = currentMapConfig.indoorBounds;
    targetPos.x = THREE.MathUtils.clamp(targetPos.x, ib.minX + 0.5, ib.maxX - 0.5);
    targetPos.z = THREE.MathUtils.clamp(targetPos.z, ib.minZ + 0.5, ib.maxZ - 0.5);
    targetPos.y = Math.min(targetPos.y, ib.maxY);
  }

  // Prevent camera from dipping below ramp geometry
  const camGround = collider.sampleGround(targetPos.x, targetPos.y + 1.8, targetPos.z, 3.0);
  if (camGround && targetPos.y < camGround.y + 0.42) {
    targetPos.y = camGround.y + 0.42;
  }

  camPos.lerp(targetPos, Math.min(1, dt * 8.5));
  const lookAhead = new THREE.Vector3(
    physics.pos.x + Math.sin(camYaw) * 0.85,
    physics.pos.y + (cameraMode === 0 ? 0.98 : 1.05),
    physics.pos.z + Math.cos(camYaw) * 0.85
  );
  camLook.lerp(lookAhead, Math.min(1, dt * 12));

  // Subtle Skate 3 speed FOV kick
  const targetFov = cameraMode === 0 ? 64 + Math.min(11, hSpeed * 0.78) : 58 + Math.min(6, hSpeed * 0.4);
  if (Math.abs(camera.fov - targetFov) > 0.05) {
    camera.fov += (targetFov - camera.fov) * Math.min(1, dt * 6);
    camera.updateProjectionMatrix();
  }

  camera.position.copy(camPos);
  camera.lookAt(camLook);

  // Keep directional shadow frustum centered around rider (both outdoors AND indoors for crisp BMX/ramp shadows!)
  if (currentMapConfig.isIndoor) {
    sunLight.position.set(physics.pos.x + 5, physics.pos.y + 16, physics.pos.z + 6);
    sunLight.target.position.set(physics.pos.x, physics.pos.y, physics.pos.z);
    sunLight.target.updateMatrixWorld();
  } else {
    sunLight.position.set(physics.pos.x + 22, physics.pos.y + 28, physics.pos.z + 18);
    sunLight.target.position.set(physics.pos.x, physics.pos.y, physics.pos.z);
    sunLight.target.updateMatrixWorld();
  }
}

// ---- HUD Refresh (NO trick score / NO points!) ----
function updateHUD() {
  const kmh = Math.round(Math.hypot(physics.vel.x, physics.vel.z) * 3.6);
  if (hud.speedVal) hud.speedVal.textContent = `${kmh}`;

  if (hud.statePill) {
    hud.statePill.textContent = physics.state === 'GRIND' && physics.grind
      ? physics.grind.typeName
      : physics.state === 'MANUAL'
        ? physics.manualType
        : (physics.state === 'GROUND' && physics.isFakie)
          ? 'FAKIE'
          : physics.state;
  }

  if (hud.trickBanner) {
    hud.trickBanner.textContent = '';
    hud.trickBanner.classList.remove('show');
  }
}

// ---- Main Loop ----
let lastTime = performance.now();
function animate(now) {
  requestAnimationFrame(animate);
  const dt = Math.min(0.05, Math.max(0.001, (now - lastTime) * 0.001));
  lastTime = now;

  if (!isLoadingMap && currentMapGroup) {
    const input = pollInput();
    physics.update(dt, input, collider);
    skater.update(dt, physics);
    updateCamera(dt);
    updateHUD();
  }

  renderer.render(scene, camera);
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ---- Boot ----
async function boot() {
  setupUI();
  setupMobileTouchControls();

  showLoading('Loading Phase I Clone Trooper & High-Poly 20" BMX...');
  try {
    await skater.load(gltfLoader, './assets/clone_p1_guard.glb', './assets/skateboard_825.glb', texLoader);
  } catch (err) {
    console.error('Character load failed:', err);
  }

  const params = new URLSearchParams(window.location.search);
  const reqMap = (params.get('map') || '').toLowerCase();
  const reqMode = (params.get('mode') || 'bmx').toLowerCase();
  const reqCam = parseInt(params.get('cam') || '0', 10);
  if (reqCam >= 0 && reqCam <= 2) {
    cameraMode = reqCam;
    const labels = ['CAM: LOW FISHEYE', 'CAM: HIGH FOLLOW', 'CAM: 3/4 SIDE BMX'];
    if (hud.camBtn) hud.camBtn.textContent = labels[cameraMode];
  }
  const startIdx = Math.max(0, MAPS.findIndex((m) => m.id === reqMap));
  await loadMap(startIdx);
  const upMode = reqMode.toUpperCase();
  setRideMode(RIDE_MODES.includes(upMode) ? upMode : 'BMX');

  requestAnimationFrame(animate);
}

boot();
