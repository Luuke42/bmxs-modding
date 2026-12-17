// Skate 3 Browser Test-Ride Engine for BMX Streets Mods (All 6 Maps)
// Three.js WebGL2 + Rigged Phase I Clone Trooper (66-bone 2-Bone IK) + Flick-It Physics
// Supports Gamepad, Keyboard, and Mobile Multi-Touch (Virtual Joystick + Flick-It Pad)
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { unmirrorUnityGltf, SpatialCollider } from './collider.js';
import { SkateAudio } from './audio.js';
import { Skate3Physics } from './skatePhysics.js';
import { CloneSkaterRig } from './skaterRig.js';

export const MAPS = [
  {
    id: 'bockenem',
    name: 'Skatepark Bockenem',
    subtitle: 'Outdoor Concrete & Asphalt Plaza',
    glb: '../mods/bockenem-skatepark/output/bockenem_skatepark.glb',
    splines: '../mods/bockenem-skatepark/output/grind_splines.json',
    texDir: '../mods/bockenem-skatepark/output/textures/',
    isIndoor: false,
    skyTop: 0x3b78c2,
    skyHorizon: 0xcbe3f7,
    fogColor: 0xc5dff4,
    fogDensity: 0.0022,
    textures: [
      ['asphalt', 'asphalt_albedo.png', 0.35],
      ['pad_', 'asphalt_albedo.png', 0.35],
      ['concrete', 'concrete_albedo.png', 0.45],
      ['obst_', 'concrete_albedo.png', 0.45],
      ['paver', 'brick_pavers_albedo.png', 0.55],
      ['grass', 'grass_albedo.png', 0.25],
      ['bark', 'bark_albedo.png', 0.6],
      ['foliage', 'foliage_albedo.png', 0.6],
      ['steel', 'galvanized_steel_albedo.png', 1.0],
      ['coping', 'galvanized_steel_albedo.png', 1.0],
      ['rail', 'galvanized_steel_albedo.png', 1.0],
      ['roof', 'roof_tiles_albedo.png', 0.5],
      ['plaster', 'white_plaster_albedo.png', 0.4],
      ['wood', 'wood_cladding_albedo.png', 0.5],
    ],
  },
  {
    id: 'silberhoehe',
    name: 'Skatepark Silberhoehe',
    subtitle: 'Halle (Saale) -- 1.35x Scale Pool & Street',
    glb: '../mods/silberhoehe-skatepark/output/silberhoehe_skatepark.glb',
    splines: '../mods/silberhoehe-skatepark/output/grind_splines.json',
    texDir: '../mods/silberhoehe-skatepark/output/textures/',
    isIndoor: false,
    skyTop: 0x4580c8,
    skyHorizon: 0xd0e4f5,
    fogColor: 0xc8dff0,
    fogDensity: 0.0020,
    textures: [
      ['green', 'green_paint_albedo.png', 0.42],
      ['pool', 'green_paint_albedo.png', 0.42],
      ['paver', 'deck_pavers_albedo.png', 0.55],
      ['deck', 'deck_pavers_albedo.png', 0.55],
      ['slab', 'slabs_albedo.png', 0.35],
      ['pad_', 'slabs_albedo.png', 0.35],
      ['concrete', 'slabs_albedo.png', 0.45],
      ['obst_', 'slabs_albedo.png', 0.45],
    ],
  },
  {
    id: 'ochtersum',
    name: 'Skatepark Ochtersum',
    subtitle: 'Hildesheim -- 1.2x Wood Miniramp & Plaza',
    glb: '../mods/ochtersum-skatepark/output/ochtersum_skatepark.glb',
    splines: '../mods/ochtersum-skatepark/output/grind_splines.json',
    texDir: '../mods/ochtersum-skatepark/output/textures/',
    isIndoor: false,
    skyTop: 0x3f7ec8,
    skyHorizon: 0xd2e6f7,
    fogColor: 0xcbe0f2,
    fogDensity: 0.0020,
    textures: [
      ['paver', 'pavers_albedo.png', 0.55],
      ['pad_', 'pavers_albedo.png', 0.55],
      ['slat', 'wood_slats_albedo.png', 0.6],
      ['dark', 'wood_dark_albedo.png', 0.5],
      ['grey', 'wood_grey_albedo.png', 0.5],
      ['white', 'wood_white_albedo.png', 0.5],
      ['wood', 'wood_albedo.png', 0.5],
      ['obst_', 'wood_albedo.png', 0.5],
    ],
  },
  {
    id: 'troyes',
    name: 'Troyes Bowl 2014 + La Chapelle',
    subtitle: 'France -- 1.2x Twin Concrete Bowl & Plaza',
    glb: '../mods/troyes-bowl-2014/output/troyes_bowl_2014.glb',
    splines: '../mods/troyes-bowl-2014/output/grind_splines.json',
    texDir: '../mods/troyes-bowl-2014/output/textures/',
    isIndoor: false,
    skyTop: 0x2f74c6,
    skyHorizon: 0xd9e9f8,
    fogColor: 0xcce0f3,
    fogDensity: 0.0018,
    textures: [
      ['flatbottom', 'bowl_flatbottom_albedo.png', 0.4],
      ['bowl_wall', 'bowl_wall_concrete_albedo.png', 0.45],
      ['bowl', 'bowl_concrete_albedo.png', 0.45],
      ['chapelle_red', 'chapelle_red_ledge_albedo.png', 0.55],
      ['planter', 'chapelle_planter_cream_albedo.png', 0.5],
      ['chapelle', 'chapelle_concrete_albedo.png', 0.42],
      ['plaza_red', 'plaza_red_paving_albedo.png', 0.55],
      ['gravel', 'gravel_border_albedo.png', 0.6],
      ['hubba', 'hubba_rust_steel_albedo.png', 0.8],
      ['coping', 'coping_steel_albedo.png', 1.0],
      ['stucco', 'troyes_stucco_albedo.png', 0.45],
      ['deck', 'deck_concrete_albedo.png', 0.42],
      ['concrete', 'bowl_concrete_albedo.png', 0.42],
      ['obst_', 'bowl_concrete_albedo.png', 0.42],
    ],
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
    fogDensity: 0.0045,
    textures: [
      ['birch', 'birch_plywood_albedo.png', 0.45],
      ['plywood_floor', 'plywood_floor_albedo.png', 0.40],
      ['floor', 'plywood_floor_albedo.png', 0.40],
      ['brick', 'brick_wall_albedo.png', 0.5],
      ['ceiling', 'ceiling_white_albedo.png', 0.35],
      ['coping', 'coping_steel_albedo.png', 1.0],
      ['corrugated', 'corrugated_steel_albedo.png', 0.6],
      ['foam', 'foam_cubes_albedo.png', 1.2],
      ['frosted', 'frosted_window_albedo.png', 0.4],
      ['window', 'frosted_window_albedo.png', 0.4],
      ['orange', 'orange_wall_panel_albedo.png', 0.45],
      ['raw_wood', 'raw_wood_side_albedo.png', 0.5],
      ['obst_', 'birch_plywood_albedo.png', 0.45],
    ],
  },
  {
    id: 'garden',
    name: 'Garden Miniramp',
    subtitle: 'Backyard Dark-Wood Miniramp & Pine Forest',
    glb: '../mods/garden-miniramp/output/garden_miniramp.glb',
    splines: '../mods/garden-miniramp/output/grind_splines.json',
    texDir: '../mods/garden-miniramp/output/textures/',
    foliageUrl: '../mods/garden-miniramp/output/foliage_placements.json',
    isIndoor: false,
    skyTop: 0x326ec0,
    skyHorizon: 0xcbe5f5,
    fogColor: 0xc4def0,
    fogDensity: 0.0024,
    textures: [
      ['dark_wood_ramp', 'dark_wood_ramp_albedo.png', 0.5],
      ['ramp', 'dark_wood_ramp_albedo.png', 0.5],
      ['dark_wood_deck', 'dark_wood_deck_albedo.png', 0.55],
      ['deck', 'dark_wood_deck_albedo.png', 0.55],
      ['timber', 'dark_wood_timber_albedo.png', 0.6],
      ['railing', 'dark_wood_timber_albedo.png', 0.6],
      ['stair', 'dark_wood_timber_albedo.png', 0.6],
      ['house', 'house_wood_cladding_albedo.png', 0.5],
      ['roof', 'roof_slate_albedo.png', 0.6],
      ['grass', 'garden_grass_albedo.png', 0.25],
      ['ground', 'garden_grass_albedo.png', 0.25],
      ['coping', 'coping_steel_albedo.png', 1.0],
      ['obst_', 'dark_wood_ramp_albedo.png', 0.5],
    ],
  },
];

// ---- DOM HUD References ----
const $ = (id) => document.getElementById(id);
const hud = {
  loading: $('loadingOverlay'),
  loadingText: $('loadingText'),
  mapSelect: $('mapSelect'),
  mapSubtitle: $('mapSubtitle'),
  modeSkateBtn: $('modeSkateBtn'),
  modeBmxBtn: $('modeBmxBtn'),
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
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc5dff4);
scene.fog = new THREE.FogExp2(0xc5dff4, 0.0022);

const camera = new THREE.PerspectiveCamera(66, window.innerWidth / window.innerHeight, 0.12, 320);

// Permanent lighting rig (modulated cleanly per outdoor/indoor map)
const hemiLight = new THREE.HemisphereLight(0xdaf0ff, 0x60584e, 0.95);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xfff5e2, 2.25);
sunLight.position.set(28, 42, 22);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 2;
sunLight.shadow.camera.far = 120;
sunLight.shadow.camera.left = -28;
sunLight.shadow.camera.right = 28;
sunLight.shadow.camera.top = 28;
sunLight.shadow.camera.bottom = -28;
sunLight.shadow.bias = -0.0005;
sunLight.shadow.normalBias = 0.025;
scene.add(sunLight);
scene.add(sunLight.target);

// Indoor hall ceiling lights (intensity = 0 outdoors, lit inside Harzroll BMX Halle)
const indoorLights = [];
const indoorPositions = [
  [-10, 5.4, -3.5], [0, 5.4, -3.5], [10, 5.4, -3.5],
  [-10, 5.4, 3.5], [0, 5.4, 3.5], [10, 5.4, 3.5],
];
for (const [lx, ly, lz] of indoorPositions) {
  const pl = new THREE.PointLight(0xffe7c2, 0, 26, 1.35);
  pl.position.set(lx, ly, lz);
  scene.add(pl);
  indoorLights.push(pl);
}
const indoorWindowFill = new THREE.DirectionalLight(0xc2e2ff, 0);
indoorWindowFill.position.set(0, 6, 18);
scene.add(indoorWindowFill);

// Procedural gradient sky dome (hidden indoors)
const skyGeo = new THREE.SphereGeometry(220, 24, 16);
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  uniforms: {
    topColor: { value: new THREE.Color(0x3b78c2) },
    horizonColor: { value: new THREE.Color(0xcbe3f7) },
  },
  vertexShader: `
    varying vec3 vWorldPos;
    void main() {
      vec4 wp = modelMatrix * vec4(position, 1.0);
      vWorldPos = wp.xyz;
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  fragmentShader: `
    uniform vec3 topColor;
    uniform vec3 horizonColor;
    varying vec3 vWorldPos;
    void main() {
      float h = normalize(vWorldPos).y;
      float t = pow(clamp(h, 0.0, 1.0), 0.55);
      gl_FragColor = vec4(mix(horizonColor, topColor, t), 1.0);
    }
  `,
});
const skyDome = new THREE.Mesh(skyGeo, skyMat);
scene.add(skyDome);

// Session Marker glowing visual beacon
const markerBeacon = new THREE.Group();
const markerRing = new THREE.Mesh(
  new THREE.RingGeometry(0.32, 0.44, 24),
  new THREE.MeshBasicMaterial({ color: 0xffc83d, side: THREE.DoubleSide, transparent: true, opacity: 0.85 })
);
markerRing.rotation.x = -Math.PI * 0.5;
markerRing.position.y = 0.04;
const markerBeam = new THREE.Mesh(
  new THREE.CylinderGeometry(0.03, 0.03, 1.6, 8),
  new THREE.MeshBasicMaterial({ color: 0xffc83d, transparent: true, opacity: 0.45 })
);
markerBeam.position.y = 0.8;
markerBeacon.add(markerRing, markerBeam);
markerBeacon.visible = false;
scene.add(markerBeacon);

// ---- Core Systems ----
const gltfLoader = new GLTFLoader();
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

// ---- Texture Helper ----
function getMapTexture(url, repeat = 0.5) {
  const key = `${url}|${repeat}`;
  if (texCache.has(key)) return texCache.get(key);
  const tex = texLoader.load(url);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeat, repeat);
  tex.anisotropy = maxAniso;
  texCache.set(key, tex);
  return tex;
}

function ensurePlanarUVs(geometry) {
  const uv = geometry.attributes.uv;
  if (uv && uv.count > 0) {
    // Check if UVs are non-degenerate
    let minU = Infinity, maxU = -Infinity;
    const sampleN = Math.min(uv.count, 60);
    for (let i = 0; i < sampleN; i++) {
      const u = uv.getX(i);
      if (u < minU) minU = u;
      if (u > maxU) maxU = u;
    }
    if (maxU - minU > 0.001) return;
  }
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
      arr[i * 2] = x * 0.5;
      arr[i * 2 + 1] = z * 0.5;
    } else if (nx >= nz) {
      arr[i * 2] = z * 0.5;
      arr[i * 2 + 1] = y * 0.5;
    } else {
      arr[i * 2] = x * 0.5;
      arr[i * 2 + 1] = y * 0.5;
    }
  }
  geometry.setAttribute('uv', new THREE.BufferAttribute(arr, 2));
}

function applyMapMaterials(root, mapCfg) {
  root.traverse((obj) => {
    if (!obj.isMesh) return;
    const name = `${obj.name || ''} ${(obj.material && obj.material.name) || ''}`.toLowerCase();
    obj.castShadow = !mapCfg.isIndoor || (!name.includes('ceiling') && !name.includes('roof'));
    obj.receiveShadow = true;

    // Make Harzroll roof/ceiling single-sided from below so camera never hits dark outer face
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (let i = 0; i < mats.length; i++) {
      const mat = mats[i];
      if (!mat) continue;

      if (name.includes('emissive_lamp')) {
        mat.color.setHex(0xfff8e6);
        mat.emissive = new THREE.Color(0xfff1cc);
        mat.emissiveIntensity = 2.4;
        mat.roughness = 0.2;
        continue;
      }
      if (name.includes('frosted_window') || (mapCfg.isIndoor && name.includes('window'))) {
        mat.emissive = new THREE.Color(0xbce0f6);
        mat.emissiveIntensity = 0.72;
        mat.roughness = 0.35;
      }

      // Match PBR albedo texture from output/textures/
      if (mapCfg.texDir && mapCfg.textures) {
        for (const [substr, file, rep] of mapCfg.textures) {
          if (name.includes(substr)) {
            ensurePlanarUVs(obj.geometry);
            mat.map = getMapTexture(mapCfg.texDir + file, rep);
            // Neutralize base tint slightly so albedo texture shows crisp true colors
            if (mat.color) mat.color.lerp(new THREE.Color(0xffffff), 0.78);
            if (mat.roughness !== undefined) {
              mat.roughness = name.includes('coping') || name.includes('steel') || name.includes('rail') ? 0.28 : 0.78;
            }
            if (mat.metalness !== undefined) {
              mat.metalness = name.includes('coping') || name.includes('steel') || name.includes('rail') ? 0.78 : 0.04;
            }
            mat.needsUpdate = true;
            break;
          }
        }
      }
    }
  });
}

// ---- Stylized Instanced Pine & Poplar Forest for Garden Miniramp ----
async function buildGardenForest(foliageUrl, parentGroup) {
  try {
    const res = await fetch(foliageUrl);
    if (!res.ok) return;
    const data = await res.json();
    const spruces = data.spruce_trees || [];
    const poplars = data.poplar_trees || [];
    const allTrees = [
      ...spruces.map((t) => ({ ...t, kind: 'spruce' })),
      ...poplars.map((t) => ({ ...t, kind: 'poplar' })),
    ];
    if (allTrees.length === 0) return;

    const trunkGeo = new THREE.CylinderGeometry(0.14, 0.26, 1.0, 7);
    trunkGeo.translate(0, 0.5, 0);
    const trunkMat = new THREE.MeshStandardMaterial({ color: 0x4b3523, roughness: 0.92 });
    const trunkMesh = new THREE.InstancedMesh(trunkGeo, trunkMat, allTrees.length);
    trunkMesh.castShadow = true;
    trunkMesh.receiveShadow = true;

    const coneGeo1 = new THREE.ConeGeometry(0.28, 0.45, 7);
    const coneMat1 = new THREE.MeshStandardMaterial({ color: 0x244625, roughness: 0.88 });
    const coneMat2 = new THREE.MeshStandardMaterial({ color: 0x2e592d, roughness: 0.86 });
    const tier1 = new THREE.InstancedMesh(coneGeo1, coneMat1, allTrees.length);
    const tier2 = new THREE.InstancedMesh(coneGeo1, coneMat2, allTrees.length);
    const tier3 = new THREE.InstancedMesh(coneGeo1, coneMat1, allTrees.length);
    tier1.castShadow = true;
    tier2.castShadow = true;

    const dummy = new THREE.Object3D();
    allTrees.forEach((tr, idx) => {
      const h = tr.height || 12.0;
      const rotY = THREE.MathUtils.degToRad(tr.rot_y_deg || 0);
      const y0 = tr.y || 0;

      // Trunk
      dummy.position.set(tr.x, y0, tr.z);
      dummy.rotation.set(0, rotY, 0);
      dummy.scale.set(h * 0.08, h * 0.42, h * 0.08);
      dummy.updateMatrix();
      trunkMesh.setMatrixAt(idx, dummy.matrix);

      // Lower canopy tier
      const rScale = tr.kind === 'poplar' ? h * 0.72 : h * 1.0;
      dummy.position.set(tr.x, y0 + h * 0.46, tr.z);
      dummy.scale.set(rScale, h * 0.95, rScale);
      dummy.updateMatrix();
      tier1.setMatrixAt(idx, dummy.matrix);

      // Middle canopy tier
      dummy.position.set(tr.x, y0 + h * 0.68, tr.z);
      dummy.scale.set(rScale * 0.76, h * 0.82, rScale * 0.76);
      dummy.updateMatrix();
      tier2.setMatrixAt(idx, dummy.matrix);

      // Top canopy tier
      dummy.position.set(tr.x, y0 + h * 0.86, tr.z);
      dummy.scale.set(rScale * 0.48, h * 0.64, rScale * 0.48);
      dummy.updateMatrix();
      tier3.setMatrixAt(idx, dummy.matrix);
    });

    trunkMesh.instanceMatrix.needsUpdate = true;
    tier1.instanceMatrix.needsUpdate = true;
    tier2.instanceMatrix.needsUpdate = true;
    tier3.instanceMatrix.needsUpdate = true;
    parentGroup.add(trunkMesh, tier1, tier2, tier3);
  } catch {
    // Non-critical visual enhancement
  }
}

// ---- Map Lighting & Loading ----
function configureLightingForMap(mapCfg) {
  scene.background.setHex(mapCfg.fogColor);
  scene.fog.color.setHex(mapCfg.fogColor);
  scene.fog.density = mapCfg.fogDensity;

  if (mapCfg.isIndoor) {
    skyDome.visible = false;
    sunLight.intensity = 0.15;
    sunLight.castShadow = false;
    hemiLight.color.setHex(0xffe6c4);
    hemiLight.groundColor.setHex(0x4a3b2c);
    hemiLight.intensity = 0.78;
    for (const pl of indoorLights) pl.intensity = 18.0;
    indoorWindowFill.intensity = 0.95;
    renderer.toneMappingExposure = 1.15;
  } else {
    skyDome.visible = true;
    skyMat.uniforms.topColor.value.setHex(mapCfg.skyTop);
    skyMat.uniforms.horizonColor.value.setHex(mapCfg.skyHorizon);
    sunLight.intensity = 2.25;
    sunLight.castShadow = true;
    hemiLight.color.setHex(0xdaf0ff);
    hemiLight.groundColor.setHex(0x635b50);
    hemiLight.intensity = 0.95;
    for (const pl of indoorLights) pl.intensity = 0;
    indoorWindowFill.intensity = 0;
    renderer.toneMappingExposure = 1.06;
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

    // Spawn cleanly onto ground at spawn_point
    const sp = splineData.spawn_point || { x: 0, y: 0.4, z: 0, yaw_deg: 0 };
    const hit = collider.sampleGround(sp.x, (sp.y || 0.2) + 3.0, sp.z, 8.0);
    const spawnPos = new THREE.Vector3(sp.x, hit ? hit.y + 0.02 : (sp.y || 0.2), sp.z);
    physics.reset(spawnPos, sp.yaw_deg || 0);
    physics.showBanner(`${mapCfg.name.toUpperCase()}  (${splineArr.length} GRIND SPLINES)`);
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
    else if (code === 'KeyV') setRideMode(physics.mode === 'BMX' ? 'SKATE' : 'BMX');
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

  // 3. Gamepad (Standard Xbox / PlayStation / DualSense mapping)
  let gpConnected = false;
  const pads = navigator.getGamepads ? navigator.getGamepads() : [];
  for (const gp of pads) {
    if (!gp || !gp.connected) continue;
    gpConnected = true;

    const deadzone = (v, dz = 0.14) => (Math.abs(v) < dz ? 0 : Math.sign(v) * ((Math.abs(v) - dz) / (1 - dz)));
    const lsX = deadzone(gp.axes[0] || 0, 0.14);
    const lsY = deadzone(-(gp.axes[1] || 0), 0.18);
    const rsX = deadzone(gp.axes[2] || 0, 0.10);
    const rsY = deadzone(-(gp.axes[3] || 0), 0.10); // Up positive!

    if (Math.abs(lsX) > 0) steer = lsX;
    if (Math.abs(lsY) > 0) pitch = lsY;
    if (lsY < -0.55) brake = true;
    if (Math.hypot(rsX, rsY) > 0.08) {
      flickX = rsX;
      flickY = rsY;
    }

    const btn = (i) => Boolean(gp.buttons[i] && gp.buttons[i].pressed);
    const val = (i) => (gp.buttons[i] ? gp.buttons[i].value : 0);
    const justPressed = (i) => btn(i) && !prevGpButtons[i];

    if (btn(0)) { push = true; audio.unlock(); } // A / Cross = Push / Pedal
    if (btn(1)) brake = true;                    // B / Circle = Brake
    if (justPressed(2)) pendingDirectTrick = 'KICKFLIP'; // X / Square = Kickflip / Tailwhip
    if (justPressed(3)) gotoMarker();            // Y / Triangle = Goto Session Marker
    if (justPressed(12)) setMarker();            // D-Pad Up = Set Session Marker
    if (justPressed(4)) loadMap(currentMapIdx - 1); // LB = Prev Map
    if (justPressed(5)) loadMap(currentMapIdx + 1); // RB = Next Map
    if (justPressed(8) || justPressed(11)) toggleCameraMode(); // Select or R3 = Toggle Cam
    if (justPressed(9)) setRideMode(physics.mode === 'BMX' ? 'SKATE' : 'BMX'); // Start = Toggle Skate / BMX

    if (val(6) > 0.25) { grabLeft = true; pump = true; }  // LT = Indy / Tabletop / Pump
    if (val(7) > 0.25) { grabRight = true; pump = true; } // RT = Melon / X-Up / Pump

    for (let i = 0; i < Math.min(20, gp.buttons.length); i++) {
      prevGpButtons[i] = btn(i);
    }
    break;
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
    flickX: THREE.MathUtils.clamp(flickX, -1, 1),
    flickY: THREE.MathUtils.clamp(flickY, -1, 1),
    quickPop: pendingQuickPop,
    directTrick: pendingDirectTrick,
  };
  pendingQuickPop = false;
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

// ---- Actions & UI Wiring ----
function setRideMode(mode) {
  const m = mode === 'BMX' ? 'BMX' : 'SKATE';
  physics.setMode(m);
  skater.setMode(m);
  if (hud.modeSkateBtn) hud.modeSkateBtn.classList.toggle('accent', m === 'SKATE');
  if (hud.modeBmxBtn) hud.modeBmxBtn.classList.toggle('accent', m === 'BMX');
  if (hud.btnPush) hud.btnPush.textContent = m === 'BMX' ? 'PEDAL' : 'PUSH';
  if (hud.btnPumpGrab) hud.btnPumpGrab.textContent = m === 'BMX' ? 'PUMP / TABLE' : 'PUMP / GRAB';
  if (hud.btnQuickFlip) hud.btnQuickFlip.textContent = m === 'BMX' ? 'TAILWHIP' : 'KICKFLIP';
  if (hud.btnQuickBar) hud.btnQuickBar.textContent = m === 'BMX' ? 'BARSPIN' : 'HEELFLIP';
  if (hud.hintStrip) {
    hud.hintStrip.innerHTML = m === 'BMX'
      ? '<strong>W</strong> Pedal &nbsp;|&nbsp; <strong>A/D</strong> Carve/360 &nbsp;|&nbsp; <strong>W/S (Air)</strong> Back/Frontflip &nbsp;|&nbsp; <strong>Space</strong> Bunnyhop &nbsp;|&nbsp; <strong>1/2/4</strong> Tailwhip/Barspin/Whip-Bar &nbsp;|&nbsp; <strong>Q/E</strong> Tabletop/X-Up &nbsp;|&nbsp; <strong>V</strong> Skate Mode'
      : '<strong>W / Shift</strong> Push &nbsp;|&nbsp; <strong>A/D</strong> Carve/Spin &nbsp;|&nbsp; <strong>Space</strong> Ollie/Pump &nbsp;|&nbsp; <strong>Arrows / IJKL / RS</strong> Flick-It &nbsp;|&nbsp; <strong>1-4</strong> Flip Tricks &nbsp;|&nbsp; <strong>Q/E</strong> Grabs/Pump &nbsp;|&nbsp; <strong>V</strong> BMX Mode';
  }
  const url = new URL(window.location.href);
  url.searchParams.set('mode', m.toLowerCase());
  window.history.replaceState({}, '', url);
}

function setMarker() {
  physics.setSessionMarker();
  markerBeacon.position.copy(physics.markerPos);
  markerBeacon.visible = true;
}
function gotoMarker() {
  physics.gotoSessionMarker();
  snapCameraImmediate();
}
function toggleCameraMode() {
  cameraMode = (cameraMode + 1) % 2;
  if (hud.camBtn) hud.camBtn.textContent = cameraMode === 0 ? 'CAM: LOW FISHEYE' : 'CAM: HIGH FOLLOW';
  physics.showBanner(cameraMode === 0 ? 'CAMERA: SKATE 3 LOW FISHEYE' : 'CAMERA: HIGH OVERVIEW');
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
  if (hud.modeSkateBtn) hud.modeSkateBtn.addEventListener('click', () => { audio.unlock(); setRideMode('SKATE'); });
  if (hud.modeBmxBtn) hud.modeBmxBtn.addEventListener('click', () => { audio.unlock(); setRideMode('BMX'); });
  if (hud.camBtn) hud.camBtn.addEventListener('click', () => { audio.unlock(); toggleCameraMode(); });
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
  const dist = cameraMode === 0 ? 2.85 : 4.6;
  const height = cameraMode === 0 ? 1.08 : 2.3;
  camPos.set(
    physics.pos.x - Math.sin(camYaw) * dist,
    physics.pos.y + height,
    physics.pos.z - Math.cos(camYaw) * dist
  );
  camLook.set(physics.pos.x, physics.pos.y + 1.02, physics.pos.z);
  camera.position.copy(camPos);
  camera.lookAt(camLook);
}

function updateCamera(dt) {
  const hSpeed = Math.hypot(physics.vel.x, physics.vel.z);
  // Follow travel velocity when rolling fast, otherwise follow board yaw
  const desiredYaw = hSpeed > 1.8 && physics.state !== 'AIR'
    ? Math.atan2(physics.vel.x, physics.vel.z)
    : physics.yaw;

  const angleDiff = Math.atan2(Math.sin(desiredYaw - camYaw), Math.cos(desiredYaw - camYaw));
  camYaw += angleDiff * Math.min(1, dt * (physics.state === 'AIR' ? 1.8 : 4.8));

  const dist = cameraMode === 0 ? 2.75 + Math.min(0.65, hSpeed * 0.045) : 4.5 + Math.min(1.0, hSpeed * 0.06);
  const height = cameraMode === 0 ? 1.02 + (physics.state === 'AIR' ? 0.25 : 0) : 2.25;

  const targetPos = new THREE.Vector3(
    physics.pos.x - Math.sin(camYaw) * dist,
    physics.pos.y + height,
    physics.pos.z - Math.cos(camYaw) * dist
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

  // Keep directional shadow frustum centered around skater for crisp shadows everywhere in park
  if (!currentMapConfig.isIndoor) {
    sunLight.position.set(physics.pos.x + 24, physics.pos.y + 38, physics.pos.z + 18);
    sunLight.target.position.set(physics.pos.x, physics.pos.y, physics.pos.z);
    sunLight.target.updateMatrixWorld();
  }
}

// ---- HUD Refresh ----
function updateHUD() {
  const kmh = Math.round(Math.hypot(physics.vel.x, physics.vel.z) * 3.6);
  if (hud.speedVal) hud.speedVal.textContent = `${kmh}`;
  if (hud.totalScore) hud.totalScore.textContent = Math.round(physics.totalScore).toLocaleString();

  if (hud.statePill) {
    hud.statePill.textContent = physics.state === 'GRIND' && physics.grind
      ? physics.grind.typeName
      : physics.state === 'MANUAL'
        ? physics.manualType
        : physics.state;
  }

  if (hud.trickBanner) {
    if (physics.bannerTimer > 0 && physics.lastBanner) {
      hud.trickBanner.textContent = physics.lastBanner;
      hud.trickBanner.classList.add('show');
    } else {
      hud.trickBanner.classList.remove('show');
    }
  }

  if (hud.comboLine && hud.comboMult) {
    if (physics.comboScore > 0) {
      hud.comboLine.textContent = `${physics.comboTricks.slice(-4).join(' + ')}  (${Math.round(physics.comboScore)})`;
      hud.comboMult.textContent = `x${physics.comboMult}`;
      hud.comboMult.style.opacity = '1';
    } else {
      hud.comboLine.textContent = '';
      hud.comboMult.style.opacity = '0';
    }
  }

  if (hud.balanceWrap && hud.balanceNeedle) {
    const showBal = physics.state === 'MANUAL' || physics.state === 'GRIND';
    hud.balanceWrap.classList.toggle('show', showBal);
    if (showBal) {
      const val = physics.state === 'GRIND' ? physics.grindBalance : physics.manualBalance;
      hud.balanceNeedle.style.left = `${50 + val * 44}%`;
    }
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

  if (markerBeacon.visible) {
    markerRing.rotation.z += dt * 1.8;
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

  showLoading('Loading Phase I Clone Trooper & Skateboard...');
  try {
    await skater.load(gltfLoader, './assets/clone_p1_guard.glb', './assets/skateboard_825.glb');
  } catch (err) {
    console.error('Character load failed:', err);
  }

  const params = new URLSearchParams(window.location.search);
  const reqMap = (params.get('map') || '').toLowerCase();
  const reqMode = (params.get('mode') || 'bmx').toLowerCase();
  const startIdx = Math.max(0, MAPS.findIndex((m) => m.id === reqMap));
  await loadMap(startIdx);
  setRideMode(reqMode === 'skate' ? 'SKATE' : 'BMX');

  requestAnimationFrame(animate);
}

boot();
