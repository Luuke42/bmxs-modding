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
import { GameSettings, PRESETS, SETTINGS_SCHEMA, CUSTOMIZER_SCHEMA, CUSTOMIZER_KEYS, computeMassMetrics } from './settings.js';
import { SKATE3_CAMERA_SHOTS } from './skate3/difficulty.js';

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
    foliageUrl: '../mods/bockenem-skatepark/output/foliage/foliage_placements.json',
    hideMaterials: ['Mat_10', 'Mat_11', 'Mat_12', 'Mat_15'],
    isIndoor: false,
    skyTop: 0x245aa8,
    skyHorizon: 0x8fb7e2,
    fogColor: 0x7ea6d6,
    fogDensity: 0.00055,
    matMap: {
      Mat_0: { tex: 'asphalt', rep: 0.34, rough: 0.90, normalScale: 0.95, tint: 0xb8bcc2 },
      Mat_1: { tex: 'concrete', rep: 0.38, rough: 0.74, normalScale: 0.70, tint: 0xf4f0e6 },
      Mat_2: { tex: 'galvanized_steel', rep: 0.8, rough: 0.26, metal: 0.86, normalScale: 0.5 },
      Mat_3: { tex: 'grass', rep: 0.25, rough: 0.95, normalScale: 0.7, tint: 0x99ae7a },
      Mat_4: { tex: 'white_plaster', rep: 0.35, rough: 0.86, tint: 0xf2eee6 },
      Mat_5: { tex: 'roof_tiles', rep: 0.45, rough: 0.82, skipCollider: true },
      Mat_6: { tex: 'foliage', rep: 0.5, rough: 0.92, tint: 0x6c7a52, skipCollider: true },
      Mat_7: { rough: 0.14, metal: 0.55, tint: 0x2a3946 },
      Mat_8: { tex: 'brick_pavers', rep: 0.55, rough: 0.84, tint: 0xdca98c },
      Mat_9: { tex: 'brick_pavers', rep: 0.55, rough: 0.84, tint: 0xdca98c },
      Mat_10: { tex: 'foliage', rep: 0.5, rough: 0.90, skipCollider: true },
      Mat_11: { tex: 'bark', rep: 0.55, rough: 0.90, skipCollider: true },
      Mat_12: { tex: 'foliage', rep: 0.5, rough: 0.90, skipCollider: true },
      Mat_15: { tex: 'foliage', rep: 0.5, rough: 0.90, skipCollider: true },
      // Secret Waldbad Bockenem Freibad (Mat_17..Mat_26)
      Mat_17: { tex: 'foliage', rep: 0.65, rough: 0.90, normalScale: 0.85, tint: 0xa6c486 },
      Mat_18: { tex: 'pool_deck', rep: 0.52, rough: 0.80, normalScale: 0.75 },
      Mat_19: { tex: 'pool_tile', rep: 0.72, rough: 0.24, normalScale: 0.85 },
      Mat_20: { rough: 0.52, metal: 0.05, tint: 0xf0f4f8 },
      Mat_21: { tex: 'concrete', rep: 0.48, rough: 0.68, normalScale: 0.60, tint: 0xf4ecdc },
      Mat_22: { tex: 'pool_plaster', rep: 0.36, rough: 0.48, normalScale: 0.55 },
      Mat_23: { rough: 0.55, tint: 0x1b4288, skipCollider: true },
      Mat_24: { rough: 0.22, metal: 0.08, tint: 0xf5be18 },
      Mat_25: { tex: 'wood_cladding', rep: 0.48, rough: 0.78, normalScale: 0.75, tint: 0xffe0b2 },
      Mat_26: { rough: 0.76, tint: 0xd43630 },
      // Named GLB materials (v0.3.20 photorealistic Waldbad Bockenem pool overhaul — preserve embedded PBR textures!)
      Mat_RoofTile: { skipCollider: true },
      Mat_DarkRubber: { skipCollider: true, noShadow: true },
      Mat_Freibad_HedgeFoliage: { skipCollider: true },
      Mat_Freibad_DarkTrim: { skipCollider: true, noShadow: true },
      Mat_Freibad_LaneBlue: { skipCollider: true, noShadow: true },
      Mat_Freibad_DebrisLeaf: { skipCollider: true, noShadow: true },
      Mat_Freibad_CalciumStain: { skipCollider: true, noShadow: true },
      Mat_Freibad_Rope: { skipCollider: true, noShadow: true },
      Mat_Freibad_SignWaldbad: { skipCollider: true, noShadow: true },
      Mat_Freibad_KioskMenu: { skipCollider: true, noShadow: true },
      Mat_Freibad_DepthShallow: { skipCollider: true, noShadow: true },
      Mat_Freibad_DepthDeep: { skipCollider: true, noShadow: true },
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
  {
    id: 'braunschweig',
    name: 'Skatehalle Braunschweig (Walhalla)',
    subtitle: "Why'O'Land (SC Walhalla) -- 1,800 m2 Indoor BMX & Skate Hall",
    glb: '../mods/braunschweig-skatehalle/output/braunschweig_skatehalle.glb',
    splines: '../mods/braunschweig-skatehalle/output/grind_splines.json',
    texDir: '../mods/braunschweig-skatehalle/output/textures/',
    isIndoor: true,
    skipSceneryColliders: true,
    indoorBounds: { minX: -15.4, maxX: 15.4, minZ: -29.8, maxZ: 29.8, maxY: 6.75 },
    indoorLightConfig: {
      color: 0xfff3de,
      intensity: 24.0,
      distance: 38.0,
      decay: 1.28,
      sunColor: 0xfff0d6,
      sunIntensity: 2.05,
      hemiColor: 0xfff0dc,
      hemiGround: 0x423a32,
      hemiIntensity: 0.56,
      envIntensity: 0.55,
      windowFillIntensity: 0.85,
      exposure: 1.04,
      positions: [
        [-18.0, 6.7, -11.0], [0.0, 6.7, -11.0], [18.0, 6.7, -11.0],
        [-18.0, 6.7,  11.0], [0.0, 6.7,  11.0], [18.0, 6.7,  11.0],
      ],
    },
    skyTop: 0x1a1e24,
    skyHorizon: 0x2a2926,
    fogColor: 0x242422,
    fogDensity: 0.0022,
    // Named GLB materials preserve embedded 1024px PBR textures (albedo + normal + ORM)!
    matMap: {
      Mat_BS_HallFloor: { noShadow: true },
      Mat_BS_RoofDeck: { skipCollider: true, noShadow: true },
      Mat_BS_FrostedWindow: { skipCollider: true, noShadow: true, emissive: 0xcce4fa, emissiveIntensity: 1.15 },
      Mat_BS_EmissiveLamp: { skipCollider: true, noShadow: true, emissive: 0xfff4d8, emissiveIntensity: 2.6 },
      Mat_BS_TrussOchre: { skipCollider: true, noShadow: true },
      Mat_BS_BlueBeam: { skipCollider: true },
      Mat_BS_RedCrane: { skipCollider: true },
      Mat_BS_SteelPlate: { skipCollider: true, noShadow: true },
      Mat_BS_HazardStripe: { skipCollider: true },
      Mat_BS_BannerWalhalla: { skipCollider: true, noShadow: true, doubleSided: true },
      Mat_BS_BannerStage: { skipCollider: true, noShadow: true, doubleSided: true },
      Mat_BS_SignCafe: { skipCollider: true, noShadow: true, doubleSided: true },
      Mat_BS_SignExit: { skipCollider: true, noShadow: true, doubleSided: true, emissive: 0x44e880, emissiveIntensity: 0.75 },
      Mat_BS_Luuke42: { skipCollider: true, noShadow: true, doubleSided: true },
    },
  },
];

// ---- DOM HUD References ----
const $ = (id) => document.getElementById(id);
const hud = {
  loading: $('loadingOverlay'),
  loadingText: $('loadingText'),
  vignette: $('vignetteOverlay'),
  mapSelect: $('mapSelect'),
  mapSubtitle: $('mapSubtitle'),
  vehBtns: Array.from(document.querySelectorAll('.vehBtn')),
  hintStrip: $('hintStrip'),
  trickBanner: $('trickBanner'),
  comboLine: $('comboLine'),
  catchPrompt: $('catchPrompt'),
  s3Hud: $('s3Hud'),
  s3FlickCanvas: $('s3FlickCanvas'),
  s3LineScore: $('s3LineScore'),
  s3MultBadge: $('s3MultBadge'),
  s3TimerFill: $('s3TimerFill'),
  s3SeqScore: $('s3SeqScore'),
  s3QualityPill: $('s3QualityPill'),
  s3DiffBtn: $('s3DiffBtn'),
  s3CamBtn: $('s3CamBtn'),
  telemetryCluster: $('telemetryCluster'),
  speedVal: $('speedVal'),
  statePill: $('statePill'),
  stancePill: $('stancePill'),
  fpsBadge: $('fpsBadge'),
  mtbSuspWrap: $('mtbSuspWrap'),
  mtbForkBar: $('mtbForkBar'),
  mtbRearBar: $('mtbRearBar'),
  topbar: $('topbar'),
  topbarToggleBtn: $('topbarToggleBtn'),
  topbarToggleIcon: $('topbarToggleIcon'),
  topbarToggleLabel: $('topbarToggleLabel'),
  topbarModeChip: $('topbarModeChip'),
  customizerBtn: $('customizerBtn'),
  customizerDrawer: $('customizerDrawer'),
  customizerCloseBtn: $('customizerCloseBtn'),
  customizerDoneBtn: $('customizerDoneBtn'),
  customizerCamBtn: $('customizerCamBtn'),
  customizerTabs: $('customizerTabs'),
  customizerWeightBar: $('customizerWeightBar'),
  customizerBody: $('customizerBody'),
  customizerResetBtn: $('customizerResetBtn'),
  gamepadBadge: $('gamepadBadge'),
  camBtn: $('camBtn'),
  riderToggleBtn: $('riderToggleBtn'),
  riderCharSelect: $('riderCharSelect'),
  muteBtn: $('muteBtn'),
  settingsBtn: $('settingsBtn'),
  settingsDrawer: $('settingsDrawer'),
  settingsCloseBtn: $('settingsCloseBtn'),
  presetBar: $('presetBar'),
  settingsBody: $('settingsBody'),
  settingsResetBtn: $('settingsResetBtn'),
  settingsExportBtn: $('settingsExportBtn'),
  settingsImportBtn: $('settingsImportBtn'),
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
const roomEnv = new RoomEnvironment();
const indoorEnvTex = pmrem.fromScene(roomEnv, 0.04).texture;
roomEnv.dispose();

// Crisp deep cobalt-blue late-afternoon Sky Dome (matches BMX Streets clear sky without Preetham HDR washout!)
const sunVec = new THREE.Vector3().setFromSphericalCoords(1, THREE.MathUtils.degToRad(62), THREE.MathUtils.degToRad(116));
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  uniforms: {
    uTop: { value: new THREE.Color(0x1b4b94) },
    uMid: { value: new THREE.Color(0x4a82c4) },
    uHorizon: { value: new THREE.Color(0x8cb5df) },
    uGround: { value: new THREE.Color(0x6e859c) },
    uSunDir: { value: sunVec.clone().normalize() },
    uSunColor: { value: new THREE.Color(0xffe6bd) },
  },
  vertexShader: `
    varying vec3 vWorldDir;
    void main() {
      vec4 wp = modelMatrix * vec4(position, 1.0);
      vWorldDir = normalize(position);
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  fragmentShader: `
    uniform vec3 uTop, uMid, uHorizon, uGround, uSunDir, uSunColor;
    varying vec3 vWorldDir;
    void main() {
      vec3 d = normalize(vWorldDir);
      float h = clamp(d.y, 0.0, 1.0);
      vec3 col = mix(uHorizon, uMid, smoothstep(0.0, 0.28, h));
      col = mix(col, uTop, smoothstep(0.24, 0.82, h));
      if (d.y < 0.0) col = mix(uHorizon, uGround, clamp(-d.y * 5.0, 0.0, 1.0));
      float sunAmt = max(dot(d, normalize(uSunDir)), 0.0);
      col += uSunColor * (pow(sunAmt, 14.0) * 0.22 + pow(sunAmt, 220.0) * 1.15);
      gl_FragColor = vec4(col, 1.0);
    }
  `,
});
const sky = new THREE.Mesh(new THREE.SphereGeometry(300, 32, 20), skyMat);
scene.add(sky);

// Bake crisp outdoor IBL from deep sky dome + sunlit concrete ground bounce + dark horizon band
const skyEnvScene = new THREE.Scene();
const skyEnvClone = new THREE.Mesh(new THREE.SphereGeometry(100, 24, 14), skyMat.clone());
skyEnvScene.add(skyEnvClone);
const envGroundGeo = new THREE.CircleGeometry(95, 32);
const envGroundMat = new THREE.MeshBasicMaterial({ color: 0x7c7870, side: THREE.DoubleSide });
const envGround = new THREE.Mesh(envGroundGeo, envGroundMat);
envGround.rotation.x = -Math.PI * 0.5;
envGround.position.y = -2.2;
skyEnvScene.add(envGround);
const envHorizonGeo = new THREE.CylinderGeometry(88, 88, 9.5, 32, 1, true);
const envHorizonMat = new THREE.MeshBasicMaterial({ color: 0x2d3a46, side: THREE.BackSide });
const envHorizon = new THREE.Mesh(envHorizonGeo, envHorizonMat);
envHorizon.position.y = 2.4;
skyEnvScene.add(envHorizon);
const outdoorEnvTex = pmrem.fromScene(skyEnvScene, 0.015).texture;
skyEnvClone.geometry.dispose();
skyEnvClone.material.dispose();
envGroundGeo.dispose();
envGroundMat.dispose();
envHorizonGeo.dispose();
envHorizonMat.dispose();
pmrem.dispose();

scene.environment = outdoorEnvTex;
scene.environmentIntensity = 1.05;

const camera = new THREE.PerspectiveCamera(66, window.innerWidth / window.innerHeight, 0.12, 360);

// Permanent lighting rig (modulated cleanly per outdoor/indoor map)
const hemiLight = new THREE.HemisphereLight(0x8cc0f5, 0x5b5244, 0.85);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xffe5c0, 3.15);
sunLight.position.copy(sunVec).multiplyScalar(52);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 1.5;
sunLight.shadow.camera.far = 140;
sunLight.shadow.camera.left = -34;
sunLight.shadow.camera.right = 34;
sunLight.shadow.camera.top = 34;
sunLight.shadow.camera.bottom = -34;
sunLight.shadow.bias = -0.0004;
sunLight.shadow.normalBias = 0.025;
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

const settings = new GameSettings();
const audio = new SkateAudio();
const collider = new SpatialCollider(2.5);
const physics = new Skate3Physics(audio);
const skater = new CloneSkaterRig();
scene.add(skater.root);

physics.setSettings(settings.values);
audio.setSettings(settings.values);
skater.applySettings(settings.values);

let shadowTexelWorld = 68 / 2048;
let _lastShadowEnabled = renderer.shadowMap.enabled;
let _lastDprApplied = -1;
const _GRAPHICS_KEYS = new Set(['shadowQuality', 'dprCap', 'showHudTelemetry', 'showFps', 'camFisheyeVignette']);
const _RIG_KEYS = new Set([...CUSTOMIZER_KEYS, 'mtbForkTravel']);
const _AUDIO_KEYS = new Set(['masterVol', 'rollVol', 'grindVol', 'trickVol', 'hubVol']);

function applyGraphicsSettings() {
  const s = settings.values;
  const targetDpr = Math.min(window.devicePixelRatio || 1, s.dprCap || 1.5);
  if (Math.abs(targetDpr - _lastDprApplied) > 0.001) {
    _lastDprApplied = targetDpr;
    renderer.setPixelRatio(targetDpr);
    renderer.setSize(window.innerWidth, window.innerHeight, false);
  }
  const sq = s.shadowQuality || 'high';
  const wantShadows = sq !== 'off';
  if (!wantShadows) {
    renderer.shadowMap.enabled = false;
    sunLight.castShadow = false;
    if (sunLight.shadow.map) {
      sunLight.shadow.map.dispose();
      sunLight.shadow.map = null;
    }
  } else {
    const res = sq === 'medium' ? 1024 : 2048;
    renderer.shadowMap.enabled = true;
    sunLight.castShadow = true;
    shadowTexelWorld = 68 / res;
    if (sunLight.shadow.mapSize.width !== res) {
      sunLight.shadow.mapSize.set(res, res);
      if (sunLight.shadow.map) {
        sunLight.shadow.map.dispose();
        sunLight.shadow.map = null;
      }
    }
  }
  // Recompile scene materials ONLY when shadowMap.enabled flips so disabling shadows clears stale shadow maps!
  if (_lastShadowEnabled !== renderer.shadowMap.enabled) {
    _lastShadowEnabled = renderer.shadowMap.enabled;
    scene.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (let i = 0; i < mats.length; i++) {
        if (mats[i]) mats[i].needsUpdate = true;
      }
    });
  }
  if (hud.telemetryCluster) hud.telemetryCluster.classList.toggle('teleHidden', !s.showHudTelemetry);
  if (hud.fpsBadge) hud.fpsBadge.classList.toggle('hidden', !s.showFps);
  updateVignette();
}

function updateVignette() {
  if (!hud.vignette) return;
  const v = settings.values.camFisheyeVignette ?? 0.45;
  hud.vignette.style.opacity = cameraMode === 0 ? String(THREE.MathUtils.clamp(v, 0, 1)) : '0';
}

settings.onChange((key) => {
  const isBulk = key === '*';
  physics.setSettings(settings.values);
  if (isBulk || _AUDIO_KEYS.has(key)) audio.setSettings(settings.values);
  if (isBulk || _RIG_KEYS.has(key)) skater.applySettings(settings.values);
  if (isBulk || _GRAPHICS_KEYS.has(key)) applyGraphicsSettings();
});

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
    if (mapCfg.hideMaterials && mapCfg.hideMaterials.includes(matName)) {
      obj.visible = false;
      obj.castShadow = false;
      obj.receiveShadow = false;
      obj.userData.skipCollider = true;
      return;
    }
    const spec = mapCfg.matMap ? mapCfg.matMap[matName] : null;

    if ((spec && spec.skipCollider) || (mapCfg.skipSceneryColliders && (obj.name || '').toLowerCase().startsWith('scenery_'))) {
      obj.userData.skipCollider = true;
    }
    // Disable castShadow on flat ground / asphalt / grass / floor meshes for crisp GPU shadow pass speed!
    const texName = (spec && spec.tex) ? spec.tex : '';
    const isFlatGround = texName === 'asphalt' || texName === 'grass' || texName === 'garden_grass'
      || texName === 'slabs' || texName === 'plywood_floor' || texName === 'bowl_flatbottom' || texName === 'gravel_border'
      || matName === 'Mat_Asphalt' || matName === 'Mat_Grass' || matName === 'Mat_BS_HallFloor';
    obj.castShadow = !isFlatGround && !(spec && spec.noShadow) && (!mapCfg.isIndoor || !(spec && spec.skipCollider));
    obj.receiveShadow = true;

    if (!mat) return;
    if (spec) {
      if (spec.tex) {
        const dir = spec.dir || mapCfg.texDir;
        buildBoxProjectionUVs(obj.geometry, spec.rep || 0.42);
        const newMap = getMapTexture(`${dir}${spec.tex}_albedo.png`, 1.0, true);
        const newNormal = getMapTexture(`${dir}${spec.tex}_normal.png`, 1.0, false);
        if (mat.map && mat.map !== newMap && !isCachedTex(mat.map)) mat.map.dispose();
        if (mat.normalMap && mat.normalMap !== newNormal && !isCachedTex(mat.normalMap)) mat.normalMap.dispose();
        mat.map = newMap;
        mat.normalMap = newNormal;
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
      if (spec.doubleSided) {
        mat.side = THREE.DoubleSide;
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

  if (species === 'ivy') {
    const [obj, ivyAlb] = await Promise.all([
      objLoader.loadAsync(`${FOLIAGE_DIR}ivy_fence.obj`),
      texLoader.loadAsync(`${FOLIAGE_DIR}ivy_albedo.png`),
    ]);
    ivyAlb.colorSpace = THREE.SRGBColorSpace;
    ivyAlb.anisotropy = Math.min(4, maxAniso);
    const ivyMat = new THREE.MeshLambertMaterial({
      color: 0xdce2c4,
      map: ivyAlb,
      alphaTest: 0.42,
      side: THREE.DoubleSide,
    });
    const ivyDepthMat = new THREE.MeshDepthMaterial({
      depthPacking: THREE.RGBADepthPacking,
      map: ivyAlb,
      alphaTest: 0.45,
    });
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
      child.geometry.dispose();
      if (child.material && child.material.dispose) child.material.dispose();
      g.translate(-cx, -box.min.y, -cz);
      g.scale(normScale, normScale, normScale);
      parts.push({ geometry: g, material: ivyMat, depthMaterial: ivyDepthMat, isBranch: true });
    });
    treeAssetCache[species] = parts;
    return parts;
  }

  const [obj, barkAlb, branchAlb] = await Promise.all([
    objLoader.loadAsync(`${FOLIAGE_DIR}${species}_tree.obj`),
    texLoader.loadAsync(`${FOLIAGE_DIR}${species}_bark_albedo.png`),
    texLoader.loadAsync(`${FOLIAGE_DIR}${species}_branch_albedo.png`),
  ]);

  barkAlb.colorSpace = THREE.SRGBColorSpace;
  barkAlb.wrapS = barkAlb.wrapT = THREE.RepeatWrapping;

  branchAlb.colorSpace = THREE.SRGBColorSpace;
  branchAlb.anisotropy = Math.min(4, maxAniso);

  // Warm olive-pine foliage tint & alpha-cutout depth material for crisp dappled conifer shadows!
  const barkMat = new THREE.MeshLambertMaterial({ color: 0xe2d8ca, map: barkAlb });
  const branchMat = new THREE.MeshLambertMaterial({
    color: 0xe6e4cc,
    map: branchAlb,
    alphaTest: 0.42,
    side: THREE.DoubleSide,
  });
  const branchDepthMat = new THREE.MeshDepthMaterial({
    depthPacking: THREE.RGBADepthPacking,
    map: branchAlb,
    alphaTest: 0.45,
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
    child.geometry.dispose();
    if (child.material && child.material.dispose) child.material.dispose();
    g.translate(-cx, -box.min.y, -cz);
    g.scale(normScale, normScale, normScale);
    const isBranch = (child.name || '').toLowerCase().includes('branch');
    parts.push({
      geometry: g,
      material: isBranch ? branchMat : barkMat,
      depthMaterial: isBranch ? branchDepthMat : null,
      isBranch,
    });
  });

  treeAssetCache[species] = parts;
  return parts;
}

async function buildMapFoliage(foliageUrl, parentGroup, mapCfg) {
  try {
    const res = await fetch(foliageUrl);
    if (!res.ok) return;
    const data = await res.json();
    const isBockenem = mapCfg && mapCfg.id === 'bockenem';
    const pickRing = (arr, maxCount) => [...arr]
      .sort((a, b) => Math.hypot(a.x, a.z) - Math.hypot(b.x, b.z))
      .slice(0, maxCount);
    const spruces = pickRing(data.spruce_trees || [], isBockenem ? 160 : 22);
    const poplars = pickRing(data.poplar_trees || [], isBockenem ? 80 : 8);
    const ivies = isBockenem ? pickRing(data.fence_ivy || [], 72) : [];
    const dummy = new THREE.Object3D();

    const addInstancedGroup = (parts, list, castShadowFlag) => {
      if (!list.length) return;
      for (const part of parts) {
        const im = new THREE.InstancedMesh(part.geometry, part.material, list.length);
        im.castShadow = castShadowFlag;
        im.receiveShadow = false;
        if (castShadowFlag && part.depthMaterial) {
          im.customDepthMaterial = part.depthMaterial;
        }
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

    const spawnSpecies = async (species, list, shadowMaxCount) => {
      if (!list.length) return;
      const parts = await loadRealTreeSpecies(species);
      if (isBockenem && shadowMaxCount > 0) {
        const inner = [];
        const outer = [];
        for (let i = 0; i < list.length; i++) {
          const tr = list[i];
          if (inner.length < shadowMaxCount && Math.hypot(tr.x, tr.z) < 56) inner.push(tr);
          else outer.push(tr);
        }
        addInstancedGroup(parts, inner, true);
        addInstancedGroup(parts, outer, false);
      } else {
        addInstancedGroup(parts, list, false);
      }
    };

    await Promise.all([
      spawnSpecies('spruce', spruces, 28),
      spawnSpecies('poplar', poplars, 10),
      spawnSpecies('ivy', ivies, 0),
    ]);
  } catch (err) {
    console.warn('Real forest load failed:', err);
  }
}

const _TEX_SLOTS = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap', 'aoMap', 'bumpMap', 'alphaMap'];
function isCachedTex(tex) {
  if (!tex) return false;
  for (const cached of texCache.values()) {
    if (cached === tex) return true;
  }
  return false;
}

// ---- Map Lighting & Loading ----
function configureLightingForMap(mapCfg) {
  scene.background.setHex(mapCfg.fogColor);
  scene.fog.color.setHex(mapCfg.fogColor);
  scene.fog.density = mapCfg.fogDensity;
  const allowShadows = (settings.values.shadowQuality || 'high') !== 'off';

  if (mapCfg.isIndoor) {
    const ic = mapCfg.indoorLightConfig || null;
    sky.visible = false;
    scene.environment = indoorEnvTex;
    scene.environmentIntensity = ic ? ic.envIntensity : 0.40;
    // Dramatic warm indoor overhead key light WITH real 2048px shadows (ceiling doesn't cast shadows)!
    sunLight.color.setHex(ic ? ic.sunColor : 0xffe0b0);
    sunLight.intensity = ic ? ic.sunIntensity : 1.85;
    sunLight.castShadow = allowShadows;
    hemiLight.color.setHex(ic ? ic.hemiColor : 0xffe0b6);
    hemiLight.groundColor.setHex(ic ? ic.hemiGround : 0x3a2d20);
    hemiLight.intensity = ic ? ic.hemiIntensity : 0.36;
    const posList = (ic && ic.positions) ? ic.positions : indoorPositions;
    for (let i = 0; i < indoorLights.length; i++) {
      const pl = indoorLights[i];
      const p = posList[i] || indoorPositions[i];
      pl.position.set(p[0], p[1], p[2]);
      pl.color.setHex(ic ? ic.color : 0xffdca8);
      pl.distance = ic ? ic.distance : 24;
      pl.decay = ic ? ic.decay : 1.45;
      pl.intensity = ic ? ic.intensity : 14.0;
    }
    indoorWindowFill.intensity = ic ? ic.windowFillIntensity : 0.72;
    renderer.toneMappingExposure = ic ? ic.exposure : 0.96;
  } else {
    sky.visible = true;
    scene.environment = outdoorEnvTex;
    scene.environmentIntensity = 0.95;
    sunLight.color.setHex(0xffe5c0);
    sunLight.intensity = 3.15;
    sunLight.castShadow = allowShadows;
    hemiLight.color.setHex(0x8cc0f5);
    hemiLight.groundColor.setHex(0x5b5244);
    hemiLight.intensity = 0.85;
    for (const pl of indoorLights) pl.intensity = 0;
    indoorWindowFill.intensity = 0;
    renderer.toneMappingExposure = 1.02;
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
    // Dispose previous map geometries, InstancedMesh instance buffers, materials AND non-shared textures (zero VRAM leak!)
    if (currentMapGroup) {
      scene.remove(currentMapGroup);
      currentMapGroup.traverse((o) => {
        if (o.isInstancedMesh) {
          o.dispose(); // Frees per-instance GPU matrix buffer while keeping shared treeAssetCache geometry/material intact!
          return;
        }
        if (o.isMesh) {
          if (o.geometry) o.geometry.dispose();
          const mats = Array.isArray(o.material) ? o.material : [o.material];
          for (let i = 0; i < mats.length; i++) {
            const m = mats[i];
            if (!m) continue;
            for (let s = 0; s < _TEX_SLOTS.length; s++) {
              const t = m[_TEX_SLOTS[s]];
              if (t && !isCachedTex(t) && t.dispose) t.dispose();
            }
            if (m.dispose) m.dispose();
          }
        }
      });
      for (const [k, tex] of texCache.entries()) {
        if (!k.startsWith(SHARED_TEX)) {
          tex.dispose();
          texCache.delete(k);
        }
      }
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
      await buildMapFoliage(mapCfg.foliageUrl, mapGroup, mapCfg);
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

    // Update URL query string without reload (safe on file:// / restricted origins)
    try {
      const url = new URL(window.location.href);
      url.searchParams.set('map', mapCfg.id);
      window.history.replaceState({}, '', url);
    } catch { /* ignore history restrictions */ }

    hideLoading();
  } catch (err) {
    console.error('Map load failed:', err);
    if (hud.loadingText) hud.loadingText.textContent = `Error loading ${mapCfg.name}: ${err.message}`;
  } finally {
    isLoadingMap = false;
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
let pendingCatchTrick = false;
let pendingDirectTrick = '';
let prevSpaceDown = false;
let spaceUsedForCatch = false;
let cameraMode = 0; // 0=VX1000 Fisheye, 1=Pro Follow, 2=Close Street, 3=3/4 Filmer, 4=First-Person POV
const CAMERA_LABELS = [
  'CAM: VX1000 FISHEYE',
  'CAM: PRO FOLLOW',
  'CAM: CLOSE STREET',
  'CAM: 3/4 FILMER',
  'CAM: FIRST PERSON',
];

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

function isTypingInUI(target) {
  if (!target) return false;
  const tag = target.tagName;
  if (tag === 'TEXTAREA' || tag === 'SELECT') return true;
  if (tag === 'INPUT') {
    const t = (target.type || '').toLowerCase();
    return t === 'text' || t === 'search' || t === 'number' || t === 'email' || t === 'password' || t === 'url';
  }
  return false;
}

window.addEventListener('keydown', (e) => {
  audio.unlock();
  const code = e.code;
  if (code === 'Escape') {
    e.preventDefault();
    if (hud.helpModal && !hud.helpModal.classList.contains('hidden')) {
      toggleHelp();
    } else if (hud.customizerDrawer && hud.customizerDrawer.classList.contains('open')) {
      toggleCustomizerDrawer(false);
    } else {
      toggleSettingsDrawer();
    }
    return;
  }
  if (isTypingInUI(e.target)) return;

  if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Tab', 'F1', 'F2', 'F3', 'F4', 'F5', 'F6'].includes(code)) {
    e.preventDefault();
  }
  if (!keys.has(code)) {
    const isAnySkate = physics.mode === 'SKATE' || physics.mode === 'SKATE3';
    if (code === 'F1') setRideMode('BMX');
    else if (code === 'F2') setRideMode('SKATE');
    else if (code === 'F3') setRideMode('MTB');
    else if (code === 'F4') setRideMode('BMX24');
    else if (code === 'F5') setRideMode('FIXIE');
    else if (code === 'F6') setRideMode('SKATE3');
    else if (code === 'Digit1') pendingDirectTrick = !isAnySkate ? 'TAILWHIP_CW' : 'KICKFLIP';
    else if (code === 'Digit2') pendingDirectTrick = !isAnySkate ? 'BARSPIN_CW' : 'HEELFLIP';
    else if (code === 'Digit3') pendingDirectTrick = !isAnySkate ? 'TAILWHIP_CCW' : 'SHUVIT';
    else if (code === 'Digit4') pendingDirectTrick = !isAnySkate ? 'CRANKFLIP' : 'TREFLIP';
    else if (code === 'Digit5' && physics.mode === 'SKATE3') pendingDirectTrick = 'HARDFLIP';
    else if (code === 'Digit6' && physics.mode === 'SKATE3') pendingDirectTrick = 'LASERFLIP';
    else if (code === 'Digit7' && physics.mode === 'SKATE3') pendingDirectTrick = 'INWARD';
    else if (code === 'KeyM') setMarker();
    else if (code === 'KeyR') gotoMarker();
    else if (code === 'KeyC') toggleCameraMode();
    else if (code === 'KeyB') pendingBabyHop = true;
    else if (code === 'KeyT') toggleOffBoardMode();
    else if (code === 'KeyP') toggleRiderVisible();
    else if (code === 'KeyV') cycleRideMode(1);
    else if (code === 'Tab' || code === 'BracketRight') loadMap(currentMapIdx + 1);
    else if (code === 'BracketLeft') loadMap(currentMapIdx - 1);
    else if (code === 'KeyG') toggleCustomizerDrawer();
    else if (code === 'KeyH') toggleHelp();
    else if ((code === 'Space' || code === 'KeyF') && physics.state === 'AIR') {
      pendingCatchTrick = true;
      if (code === 'Space') spaceUsedForCatch = true;
    }
  }
  keys.add(code);
});

window.addEventListener('keyup', (e) => {
  keys.delete(e.code);
});

window.addEventListener('blur', () => {
  keys.clear();
  prevSpaceDown = false;
  spaceUsedForCatch = false;
  kbStick.x = 0;
  kbStick.y = 0;
  touchState.joyX = 0;
  touchState.joyY = 0;
  touchState.flickX = 0;
  touchState.flickY = 0;
  touchState.flickActive = false;
  touchState.flickTrail.length = 0;
  touchState.push = false;
  touchState.pumpGrab = false;
});

// Gamepad edge-trigger memory + radial deadzone + zero-GC reusable input struct
const prevGpButtons = new Array(20).fill(false);
let _lastGpConnected = null;
let _gpActiveMode = false; // True only when gamepad actually drove input (so an idle plugged-in pad never breaks keyboard!)
const _radialOut = { x: 0, y: 0 };
const _inputOut = {
  steer: 0, pitch: 0, push: false, mongoPush: false, brake: false, crouch: false, pump: false,
  grabLeft: false, grabRight: false, manual: false,
  l1: false, r1: false, l2: false, r2: false, l3: false, r3: false,
  l2Val: 0, r2Val: 0, holdTrick: '', airPose: '', hasGamepad: false,
  lsX: 0, lsY: 0, rsX: 0, rsY: 0, flickX: 0, flickY: 0,
  quickPop: false, babyHop: false, catchTrick: false, directTrick: '', s3HippyJump: false,
};

function _applyRadialDeadzone(rawX, rawY, dz) {
  const mag = Math.hypot(rawX, rawY);
  if (mag < dz) {
    _radialOut.x = 0;
    _radialOut.y = 0;
    return _radialOut;
  }
  const scaled = Math.min(1, (mag - dz) / Math.max(0.05, 1 - dz));
  const inv = scaled / mag;
  _radialOut.x = rawX * inv;
  _radialOut.y = rawY * inv;
  return _radialOut;
}

function pollInput() {
  const isSkate = physics.mode === 'SKATE';
  const isSkate3 = physics.mode === 'SKATE3';
  const isAnySkate = isSkate || isSkate3;

  // 1. Keyboard base
  let steer = 0;
  if (keys.has('KeyA')) steer -= 1;
  if (keys.has('KeyD')) steer += 1;

  let pitch = 0;
  if (keys.has('KeyW')) pitch += 1;
  if (keys.has('KeyS')) pitch -= 1;

  let push = keys.has('KeyW') || keys.has('ShiftLeft') || keys.has('ShiftRight') || touchState.push;
  let mongoPush = isAnySkate && keys.has('KeyN');
  let s3HippyJump = isSkate3 && keys.has('KeyU');
  let brake = keys.has('KeyS');
  let crouch = keys.has('Space');
  // In Skate modes, Z/X trigger Left/Right grabs (LT/RT in Skate 3, L1/R1 in Skater XL); E = RB Darkcatch/Handplant in Skate 3!
  let pump = isAnySkate
    ? (keys.has('Space') || touchState.pumpGrab)
    : (keys.has('KeyQ') || keys.has('KeyE') || keys.has('Space') || touchState.pumpGrab);
  let grabLeft = isAnySkate
    ? (keys.has('KeyZ') || touchState.pumpGrab)
    : (keys.has('KeyQ') || touchState.pumpGrab);
  let grabRight = isAnySkate ? keys.has('KeyX') : keys.has('KeyE');
  let manual = keys.has('KeyF');
  let l1 = isAnySkate && keys.has('KeyZ');
  let r1 = isSkate ? keys.has('KeyX') : (isSkate3 ? keys.has('KeyE') : false);
  let l2 = false;
  let r2 = false;
  let l3 = false;
  let r3 = false;
  let catchTrick = pendingCatchTrick;
  let airPose = '';
  if (!isSkate3) {
    if (keys.has('Digit5')) airPose = 'SUPERMAN';
    else if (keys.has('Digit6')) airPose = 'NO_HANDER';
    else if (keys.has('Digit7')) airPose = 'TURNDOWN';
    else if (keys.has('KeyL') && !isAnySkate) airPose = 'LOOKBACK';
    else if (keys.has('KeyI') && !isAnySkate) airPose = 'INVERT';
    else if (keys.has('Digit8')) airPose = 'TOBOGGAN';
    else if (keys.has('Digit9')) airPose = 'NO_FOOTER';
    else if (keys.has('Digit0') && !isAnySkate) airPose = 'ONE_HANDER';
    else if (keys.has('KeyU') && !isAnySkate) airPose = 'ONE_FOOTER';
    else if (keys.has('KeyQ') && !isAnySkate) airPose = 'TABLETOP';
    else if (keys.has('KeyE') && !isAnySkate) airPose = 'XUP';
    else if (keys.has('KeyX') && !isAnySkate) airPose = 'XUP_CCW';
    else if (keys.has('KeyN') && !isAnySkate) airPose = 'CAN_CAN';
    else if (keys.has('KeyO') && !isAnySkate) airPose = 'OPPO_CAN_CAN';
  }

  // Space release = quick Skate 3 Ollie / BMX Bunnyhop pop (suppressed if Space was pressed mid-air to catch!)
  if (prevSpaceDown && !crouch) {
    if (!spaceUsedForCatch) {
      pendingQuickPop = true;
    }
    spaceUsedForCatch = false;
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

  // Detect active keyboard/touch input so an idle plugged-in gamepad yields cleanly to keyboard!
  const kbOrTouchActive = keys.size > 0 || touchState.flickActive || touchState.push || touchState.pumpGrab
    || Math.abs(touchState.joyX) > 0.08 || Math.abs(touchState.joyY) > 0.12;
  if (kbOrTouchActive) _gpActiveMode = false;

  // 2. Mobile touch joystick & Flick-It pad
  if (Math.abs(touchState.joyX) > 0.08) steer = touchState.joyX;
  if (Math.abs(touchState.joyY) > 0.12) pitch = touchState.joyY;
  if (touchState.joyY < -0.55) brake = true;
  if (touchState.flickActive) {
    flickX = touchState.flickX;
    flickY = touchState.flickY;
  }

  let l2Val = isSkate3 ? (keys.has('KeyZ') ? 1 : 0) : (keys.has('KeyQ') ? 1 : 0);
  let r2Val = isSkate3 ? (keys.has('KeyX') ? 1 : 0) : (keys.has('KeyE') ? 1 : 0);
  let holdTrick = '';
  if (!isAnySkate) {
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
  if (!isSkate3 && (keys.has('KeyG') || keys.has('ShiftRight'))) r1 = true; // Keyboard RB/R1 equivalent for coping stalls/grinds

  // 3. Gamepad (Standard Xbox / PlayStation / DualSense mapping with radial scaled deadzone)
  let gpConnected = false;
  let rawLsX = 0, rawLsY = 0, rawRsX = 0, rawRsY = 0;
  const baseDz = settings.values.stickDeadzone ?? 0.11;
  const pads = navigator.getGamepads ? navigator.getGamepads() : null;
  if (pads) {
    for (let p = 0; p < pads.length; p++) {
      const gp = pads[p];
      if (!gp || !gp.connected) continue;
      gpConnected = true;

      const lsDz = isAnySkate ? baseDz : Math.min(0.26, baseDz + 0.02);
      const ls = _applyRadialDeadzone(gp.axes[0] || 0, -(gp.axes[1] || 0), lsDz);
      const lsX = ls.x;
      const lsY = ls.y;
      const rs = _applyRadialDeadzone(gp.axes[2] || 0, -(gp.axes[3] || 0), baseDz); // Up positive!
      const rsX = rs.x;
      const rsY = rs.y;
      rawLsX = lsX; rawLsY = lsY; rawRsX = rsX; rawRsY = rsY;

      const btns = gp.buttons;
      const bLen = Math.min(20, btns.length);
      const btn = (i) => i < bLen && Boolean(btns[i] && btns[i].pressed);
      const val = (i) => (i < bLen && btns[i]) ? btns[i].value : 0;
      const justPressed = (i) => btn(i) && !prevGpButtons[i];

      const lt = val(6);
      const rt = val(7);
      let anyGpBtn = false;
      for (let i = 0; i < bLen; i++) {
        if (btn(i)) { anyGpBtn = true; break; }
      }
      const gpInputNow = anyGpBtn || lt > 0.08 || rt > 0.08 || Math.hypot(lsX, lsY) > 0.04 || Math.hypot(rsX, rsY) > 0.04;
      if (gpInputNow) _gpActiveMode = true;

      if (btn(0)) { push = true; audio.unlock(); } // A / Cross (X) = Pedal / Regular Push / Walk Jump / Drone Up
      if (btn(2)) { mongoPush = true; audio.unlock(); } // X / Square (□) = Skate Mongo Push!
      if (btn(1)) brake = true;                    // B / Circle = Brake / Drone Down
      if (justPressed(3)) toggleOffBoardMode();    // Y / Triangle = Dismount & Walk / Free Drone Cam
      if (justPressed(12)) setMarker();            // D-Pad Up = Set Session Marker
      if (justPressed(13)) gotoMarker();           // D-Pad Down = Go to Session Marker
      if (justPressed(14)) cycleRideMode(-1);      // D-Pad Left = Prev Ride
      if (justPressed(15)) cycleRideMode(1);       // D-Pad Right = Next Ride
      if (justPressed(8)) toggleCameraMode();      // Select / View = Toggle Cam
      if (btn(10)) l3 = true;                      // L3 = Left-foot Catch in air
      if (btn(11)) r3 = true;                      // R3 = Right-foot Catch / subtle spin boost in air
      if (physics.state === 'AIR' && (justPressed(10) || justPressed(11))) {
        catchTrick = true;
      } else if (physics.state !== 'AIR' && justPressed(11)) {
        pendingBabyHop = true;                     // R3 tap on ground = Babyhop (~40 cm)
      }
      if (justPressed(9)) toggleSettingsDrawer();  // Start = Live Tuning Drawer

      if (btn(4)) l1 = true;                       // L1 / LB = Left Hand (BMX) / Indy Grab (Skate)
      if (btn(5)) r1 = true;                       // R1 / RB = Right Hand / Coping Stall & Grind / Melon Grab (Skate)
      if (lt > 0.06) l2Val = Math.max(l2Val, lt);
      if (rt > 0.06) r2Val = Math.max(r2Val, rt);
      if (lt > 0.22) l2 = true;
      if (rt > 0.22) r2 = true;

      if (isSkate) {
        // SKATER XL authentic control layout (only overrides keyboard when gamepad controls are actively used!)
        const trigSteer = THREE.MathUtils.clamp(rt - lt, -1, 1);
        if (Math.abs(trigSteer) > 0.04) steer = trigSteer;
        if (btn(4)) grabLeft = true;
        if (btn(5)) grabRight = true;
        if (lt > 0.35 && rt > 0.35) pump = true;
        if (Math.hypot(rsX, rsY) > 0.04) {
          flickX = rsX;
          flickY = rsY;
        }
      } else if (isSkate3) {
        // SKATE 3 authentic control layout (LS = Steer/Spin/BodyFlip, RS = Flick-It/Manual/Tweaks, LT/RT = Grabs, RB = Darkcatch/Handplant!)
        if (Math.abs(lsX) > 0) steer = lsX;
        if (Math.abs(lsY) > 0) pitch = lsY;
        if (Math.hypot(rsX, rsY) > 0.04) {
          flickX = rsX;
          flickY = rsY;
        }
        if (lt > 0.08) { grabLeft = true; pump = true; }
        if (rt > 0.08) { grabRight = true; pump = true; }
      } else {
        // BMX STREETS layout: LS = Steer / Pump / Air Spin & Flip, RS = Hop & Tricks, L1/R1 = Hands, L2/R2 = Feet!
        if (Math.abs(lsX) > 0) steer = lsX;
        if (Math.abs(lsY) > 0) pitch = lsY;
        if (Math.hypot(rsX, rsY) > 0.04) {
          flickX = rsX;
          flickY = rsY;
        }
        if (lt > 0.25) { grabLeft = true; pump = true; }
        if (rt > 0.25) { grabRight = true; pump = true; }
      }

      for (let i = 0; i < bLen; i++) {
        prevGpButtons[i] = btn(i);
      }
      break;
    }
  }

  // Cleanly reset gamepad state if disconnected mid-hold
  if (!gpConnected) {
    _gpActiveMode = false;
    for (let i = 0; i < prevGpButtons.length; i++) prevGpButtons[i] = false;
  }

  // Keyboard Q/E also carve/spin like LT/RT in Skate mode when keyboard is driving
  if (!_gpActiveMode && isSkate) {
    const trigSteer = r2Val - l2Val;
    if (Math.abs(trigSteer) > 0.05) steer = trigSteer;
  }

  if (hud.gamepadBadge && _lastGpConnected !== gpConnected) {
    _lastGpConnected = gpConnected;
    hud.gamepadBadge.classList.toggle('connected', gpConnected);
    hud.gamepadBadge.textContent = gpConnected ? 'GAMEPAD READY' : 'KEYBOARD / TOUCH';
  }

  _inputOut.steer = THREE.MathUtils.clamp(steer, -1, 1);
  _inputOut.pitch = THREE.MathUtils.clamp(pitch, -1, 1);
  _inputOut.push = push;
  _inputOut.mongoPush = mongoPush;
  _inputOut.brake = brake;
  _inputOut.crouch = crouch;
  _inputOut.pump = pump;
  _inputOut.grabLeft = grabLeft;
  _inputOut.grabRight = grabRight;
  _inputOut.manual = manual;
  _inputOut.l1 = l1;
  _inputOut.r1 = r1;
  _inputOut.l2 = l2;
  _inputOut.r2 = r2;
  _inputOut.l3 = l3;
  _inputOut.r3 = r3;
  _inputOut.l2Val = l2Val;
  _inputOut.r2Val = r2Val;
  _inputOut.holdTrick = holdTrick;
  _inputOut.airPose = airPose;
  _inputOut.hasGamepad = gpConnected && _gpActiveMode;
  _inputOut.lsX = THREE.MathUtils.clamp(rawLsX, -1, 1);
  _inputOut.lsY = THREE.MathUtils.clamp(rawLsY, -1, 1);
  _inputOut.rsX = THREE.MathUtils.clamp(rawRsX, -1, 1);
  _inputOut.rsY = THREE.MathUtils.clamp(rawRsY, -1, 1);
  _inputOut.flickX = THREE.MathUtils.clamp(flickX, -1, 1);
  _inputOut.flickY = THREE.MathUtils.clamp(flickY, -1, 1);
  _inputOut.quickPop = pendingQuickPop;
  _inputOut.babyHop = pendingBabyHop;
  _inputOut.catchTrick = catchTrick;
  _inputOut.directTrick = pendingDirectTrick;
  _inputOut.s3HippyJump = s3HippyJump;

  pendingQuickPop = false;
  pendingBabyHop = false;
  pendingCatchTrick = false;
  pendingDirectTrick = '';
  return _inputOut;
}

// ---- Mobile Multi-Touch Controls (Virtual Joystick + Visual Skate 3 Flick-It Pad) ----
function setupMobileTouchControls() {
  const isTouchDevice = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
  if (isTouchDevice && hud.touchHud) {
    hud.touchHud.classList.add('visible');
    document.body.classList.add('touchVisible');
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

const RIDE_MODES = ['BMX', 'SKATE', 'SKATE3', 'MTB', 'BMX24', 'FIXIE'];
function cycleRideMode(delta = 1) {
  const idx = RIDE_MODES.indexOf(physics.mode);
  const next = RIDE_MODES[(idx + delta + RIDE_MODES.length) % RIDE_MODES.length];
  setRideMode(next);
}

// ---- Actions & UI Wiring ----
function setRideMode(mode) {
  const up = String(mode || 'BMX').toUpperCase();
  const m = RIDE_MODES.includes(up) ? up : 'BMX';
  const isBike = m !== 'SKATE' && m !== 'SKATE3';
  const isSkate3 = m === 'SKATE3';
  physics.setMode(m);
  skater.setMode(m);

  if (hud.vehBtns && hud.vehBtns.length) {
    for (let i = 0; i < hud.vehBtns.length; i++) {
      const btn = hud.vehBtns[i];
      btn.classList.toggle('active', btn.dataset.mode === m);
    }
  }
  if (hud.topbarModeChip) {
    hud.topbarModeChip.textContent = m === 'BMX24' ? '24"' : (isSkate3 ? 'SKATE 3' : m);
  }
  if (hud.s3Hud) {
    hud.s3Hud.classList.toggle('visible', isSkate3);
  }
  if (hud.mtbSuspWrap) {
    hud.mtbSuspWrap.classList.toggle('show', m === 'MTB');
  }
  const custKey = isSkate3 ? 'SKATE' : m;
  if (hud.customizerDrawer && hud.customizerDrawer.classList.contains('open') && activeCustomizerVehicle !== 'RIDER' && activeCustomizerVehicle !== custKey) {
    activeCustomizerVehicle = custKey;
    renderCustomizerBody(custKey);
  }

  if (hud.btnPush) hud.btnPush.textContent = isBike ? 'PEDAL' : 'PUSH';
  if (hud.btnPumpGrab) hud.btnPumpGrab.textContent = isBike ? 'PUMP / TABLE' : 'PUMP / GRAB';
  if (hud.btnQuickFlip) hud.btnQuickFlip.textContent = isBike ? 'TAILWHIP' : 'KICKFLIP';
  if (hud.btnQuickBar) hud.btnQuickBar.textContent = isBike ? 'BARSPIN' : 'HEELFLIP';
  if (hud.hintStrip) {
    hud.hintStrip.innerHTML = isSkate3
      ? '<strong>SKATE 3 ENGINE:</strong> <strong>LS/WASD</strong> Steer &amp; Flips &middot; <strong>RS/Arrows</strong> Flick-It &amp; Manual &middot; <strong>Z/X (LT/RT)</strong> Grabs &middot; <strong>E (RB)</strong> Darkcatch/Handplant &middot; <strong>U (A+X)</strong> Hippy &middot; <strong>1-7</strong> Flips'
      : isBike
        ? '<strong>W</strong> Pedal &middot; <strong>A/D</strong> Steer &middot; <strong>Space</strong> Hop &middot; <strong>1-4</strong> Whips/Bars &middot; <strong>F1-F6</strong> Rides &middot; <strong>G</strong> Customize &middot; <strong>Esc</strong> Tuning'
        : '<strong>W</strong> Push &middot; <strong>A/D/Q/E</strong> Carve/Spin &middot; <strong>Space</strong> Ollie &amp; Catch &middot; <strong>1-4</strong> Flips &middot; <strong>F1-F6</strong> Rides &middot; <strong>G</strong> Customize &middot; <strong>Esc</strong> Tuning';
  }
  try {
    const url = new URL(window.location.href);
    url.searchParams.set('mode', m.toLowerCase());
    window.history.replaceState({}, '', url);
  } catch { /* ignore history restrictions */ }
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

// Show full IK rider by default; user can toggle Rider On/Off via topbar button or P key
let riderVisible = true;
try {
  if (localStorage.getItem('bmxs_show_rider') === '0') riderVisible = false;
} catch { /* ignore storage errors */ }

let _lastEffectiveRiderVis = null;
function syncEffectiveRiderVisibility() {
  const isFpv = cameraMode === 4 && physics.state !== 'WALK' && physics.state !== 'DRONE';
  const effective = riderVisible && !isFpv;
  if (_lastEffectiveRiderVis !== effective) {
    _lastEffectiveRiderVis = effective;
    skater.setCharacterVisible(effective);
  }
}

function applyRiderVisibility(showBanner = false) {
  syncEffectiveRiderVisibility();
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
    syncEffectiveRiderVisibility();
    snapCameraImmediate();
  } else if (riderVisible) {
    physics.enterWalkMode(camYaw);
    syncEffectiveRiderVisibility();
  } else {
    physics.enterDroneMode(camPos.clone(), camYaw);
    syncEffectiveRiderVisibility();
  }
}

function toggleRiderVisible() {
  riderVisible = !riderVisible;
  applyRiderVisibility(true);
}

function toggleCameraMode() {
  cameraMode = (cameraMode + 1) % CAMERA_LABELS.length;
  if (cameraMode === 4) fpvYaw = physics.yaw;
  if (hud.camBtn) hud.camBtn.textContent = CAMERA_LABELS[cameraMode];
  updateVignette();
  syncEffectiveRiderVisibility();
  physics.showBanner(CAMERA_LABELS[cameraMode]);
}

function toggleHelp() {
  if (hud.helpModal) hud.helpModal.classList.toggle('hidden');
}

let topbarCollapsed = false;
function setTopbarCollapsed(collapsed) {
  topbarCollapsed = Boolean(collapsed);
  document.body.classList.toggle('topbarCollapsed', topbarCollapsed);
  if (hud.topbarToggleBtn) {
    hud.topbarToggleBtn.setAttribute('aria-expanded', topbarCollapsed ? 'false' : 'true');
    hud.topbarToggleBtn.classList.toggle('active', !topbarCollapsed);
  }
  if (hud.topbarToggleIcon) hud.topbarToggleIcon.textContent = topbarCollapsed ? '\u2630' : '\u2715';
  if (hud.topbarToggleLabel) hud.topbarToggleLabel.textContent = topbarCollapsed ? 'Menü' : 'Ausblenden';
}

let activeCustomizerVehicle = 'BMX';
const _customizerTabBtns = new Map();
const _customizerPartUi = new Map();

function toggleCustomizerDrawer(forceOpen) {
  if (!hud.customizerDrawer) return;
  const open = typeof forceOpen === 'boolean'
    ? forceOpen
    : !hud.customizerDrawer.classList.contains('open');
  if (open && hud.settingsDrawer && hud.settingsDrawer.classList.contains('open')) {
    toggleSettingsDrawer(false);
  }
  if (open && window.innerWidth <= 820) {
    setTopbarCollapsed(true);
  }
  hud.customizerDrawer.classList.toggle('open', open);
  hud.customizerDrawer.setAttribute('aria-hidden', open ? 'false' : 'true');
  hud.customizerDrawer.inert = !open;
  if (open) {
    const modeKey = physics.mode === 'SKATE3' ? 'SKATE' : physics.mode;
    activeCustomizerVehicle = CUSTOMIZER_SCHEMA.some((v) => v.id === modeKey) ? modeKey : 'BMX';
    renderCustomizerBody(activeCustomizerVehicle);
  } else if (document.activeElement && hud.customizerDrawer.contains(document.activeElement)) {
    document.activeElement.blur();
  }
  if (hud.customizerBtn) hud.customizerBtn.classList.toggle('active', open);
}

function toggleSettingsDrawer(forceOpen) {
  if (!hud.settingsDrawer) return;
  const open = typeof forceOpen === 'boolean'
    ? forceOpen
    : !hud.settingsDrawer.classList.contains('open');
  if (open && hud.customizerDrawer && hud.customizerDrawer.classList.contains('open')) {
    toggleCustomizerDrawer(false);
  }
  if (open && window.innerWidth <= 820) {
    setTopbarCollapsed(true);
  }
  hud.settingsDrawer.classList.toggle('open', open);
  hud.settingsDrawer.setAttribute('aria-hidden', open ? 'false' : 'true');
  hud.settingsDrawer.inert = !open;
  if (!open && document.activeElement && hud.settingsDrawer.contains(document.activeElement)) {
    document.activeElement.blur();
  }
  if (hud.settingsBtn) hud.settingsBtn.classList.toggle('accent', open);
}

// Auto-switch texture-based parts to 'custom' when the user picks a custom color so changes show immediately!
const _COLOR_AUTO_STYLE = {
  bmxTireColor: { styleKey: 'bmxTireStyle', customVal: 'custom' },
  bmxSeatColor: { styleKey: 'bmxSeatStyle', customVal: 'custom' },
  bmx24TireColor: { styleKey: 'bmx24TireStyle', customVal: 'custom' },
};

function syncCustomizerUI() {
  if (hud.riderCharSelect && settings.values.riderChar) {
    hud.riderCharSelect.value = settings.values.riderChar;
  }
  for (const [id, btn] of _customizerTabBtns.entries()) {
    btn.classList.toggle('active', id === activeCustomizerVehicle);
  }
  if (hud.customizerWeightBar) {
    const modeForMass = (activeCustomizerVehicle && activeCustomizerVehicle !== 'RIDER')
      ? activeCustomizerVehicle
      : (physics.mode || 'BMX');
    const vehSchema = CUSTOMIZER_SCHEMA.find((v) => v.id === modeForMass);
    const vehLbl = vehSchema ? vehSchema.label : modeForMass;
    const m = computeMassMetrics(modeForMass, settings.values);
    hud.customizerWeightBar.innerHTML =
      `<span>Rider: <strong>${m.riderMass.toFixed(0)} kg</strong></span>` +
      `<span>${vehLbl}: <strong>${m.vehicleMass.toFixed(1)} kg</strong></span>` +
      `<span>Gesamt: <strong>${m.totalMass.toFixed(1)} kg</strong></span>`;
  }
  for (const entry of _customizerPartUi.values()) {
    if (entry.partKey && entry.partBtns) {
      const cur = settings.values[entry.partKey];
      for (const { btn, value } of entry.partBtns) {
        btn.classList.toggle('active', entry.partValueType === 'number' ? Math.abs(Number(cur) - Number(value)) < 0.015 : cur === value);
      }
    }
    if (entry.subPartKey && entry.subPartBtns) {
      const cur = settings.values[entry.subPartKey];
      for (const { btn, value } of entry.subPartBtns) {
        btn.classList.toggle('active', cur === value);
      }
    }
    if (entry.rangeKey && entry.rangeInput) {
      const val = Number(settings.values[entry.rangeKey]);
      if (Number.isFinite(val)) {
        entry.rangeInput.value = String(val);
        if (entry.hexBadge) {
          if (entry.rangeUnit === '°') {
            const sign = val > 0 ? '+' : '';
            const isSeat = entry.rangeKey.includes('Seat');
            const hint = val === 0
              ? ' (Parallel)'
              : (isSeat ? (val > 0 ? ' (Steiler)' : ' (Flacher)') : (val > 0 ? ' (Vor)' : ' (Zurück)'));
            entry.hexBadge.textContent = `${sign}${val.toFixed(0)}°${hint}`;
          } else if (entry.rangeUnit === 'cm') {
            const sign = val > 0 ? '+' : '';
            entry.hexBadge.textContent = `${sign}${val.toFixed(1)} cm`;
          } else if (entry.rangeUnit === 'T') {
            entry.hexBadge.textContent = `${val.toFixed(0)}T`;
          } else {
            entry.hexBadge.textContent = `${val.toFixed(0)} ${entry.rangeUnit || ''}`.trim();
          }
        }
      }
    }
    if (entry.colorKey) {
      const hex = String(settings.values[entry.colorKey] || '#ffffff').toLowerCase();
      if (entry.picker && entry.picker.value.toLowerCase() !== hex) {
        entry.picker.value = hex;
      }
      if (entry.hexBadge) entry.hexBadge.textContent = hex.toUpperCase();
      if (entry.swatches) {
        for (const { btn, hex: swHex } of entry.swatches) {
          btn.classList.toggle('active', swHex.toLowerCase() === hex);
        }
      }
    }
  }
}

function renderCustomizerBody(vehicleId) {
  const veh = CUSTOMIZER_SCHEMA.find((v) => v.id === vehicleId) || CUSTOMIZER_SCHEMA[0];
  activeCustomizerVehicle = veh.id;
  if (hud.customizerResetBtn) hud.customizerResetBtn.textContent = `Reset ${veh.label}`;
  if (!hud.customizerBody) return;
  hud.customizerBody.innerHTML = '';
  _customizerPartUi.clear();

  for (let idx = 0; idx < veh.parts.length; idx++) {
    const part = veh.parts[idx];
    const card = document.createElement('div');
    card.className = 'custPartCard';

    const head = document.createElement('div');
    head.className = 'custPartHead';
    const titleEl = document.createElement('span');
    titleEl.className = 'custPartTitle';
    titleEl.textContent = part.title;
    head.appendChild(titleEl);

    let hexBadge = null;
    if (part.colorKey || part.rangeKey) {
      hexBadge = document.createElement('span');
      hexBadge.className = 'custHexBadge';
      head.appendChild(hexBadge);
    }
    card.appendChild(head);

    const uiEntry = {
      partKey: part.partKey || null,
      partValueType: part.partValueType || 'string',
      partBtns: [],
      subPartKey: part.subPartKey || null,
      subPartBtns: [],
      rangeKey: part.rangeKey || null,
      rangeUnit: part.unit || '',
      rangeInput: null,
      colorKey: part.colorKey || null,
      swatches: [],
      picker: null,
      hexBadge,
    };

    const addOptionRow = (key, options, targetArr, isNumeric) => {
      const row = document.createElement('div');
      row.className = 'custOptRow';
      for (const opt of options) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'custOptBtn';
        b.textContent = opt.label;
        b.addEventListener('click', () => {
          audio.unlock();
          settings.set(key, isNumeric ? Number(opt.value) : opt.value);
          b.blur();
        });
        row.appendChild(b);
        targetArr.push({ btn: b, value: opt.value });
      }
      card.appendChild(row);
    };

    if (part.partKey && part.partOptions) {
      addOptionRow(part.partKey, part.partOptions, uiEntry.partBtns, part.partValueType === 'number');
    }
    if (part.subPartKey && part.subPartOptions) {
      addOptionRow(part.subPartKey, part.subPartOptions, uiEntry.subPartBtns, false);
    }
    if (part.rangeKey) {
      const rWrap = document.createElement('div');
      rWrap.className = 'custRangeWrap';
      const rIn = document.createElement('input');
      rIn.type = 'range';
      rIn.min = String(part.min ?? 42);
      rIn.max = String(part.max ?? 115);
      rIn.step = String(part.step ?? 1);
      rIn.value = String(settings.values[part.rangeKey] ?? 70);
      rIn.addEventListener('input', () => {
        settings.set(part.rangeKey, Number(rIn.value));
      });
      rIn.addEventListener('change', () => rIn.blur());
      rWrap.appendChild(rIn);
      uiEntry.rangeInput = rIn;
      card.appendChild(rWrap);
    }

    if (part.colorKey && part.swatches) {
      const colorRow = document.createElement('div');
      colorRow.className = 'custColorRow';
      const applyColor = (hexVal) => {
        const auto = _COLOR_AUTO_STYLE[part.colorKey];
        if (auto && settings.values[auto.styleKey] !== auto.customVal) {
          settings.set(auto.styleKey, auto.customVal);
        }
        settings.set(part.colorKey, hexVal);
      };
      // 6 Color Swatch Options
      for (const swHex of part.swatches.slice(0, 6)) {
        const sw = document.createElement('button');
        sw.type = 'button';
        sw.className = 'custSwatch';
        sw.style.backgroundColor = swHex;
        sw.title = swHex.toUpperCase();
        sw.setAttribute('aria-label', `${part.title} Farbe ${swHex}`);
        sw.addEventListener('click', () => {
          audio.unlock();
          applyColor(swHex);
          sw.blur();
        });
        colorRow.appendChild(sw);
        uiEntry.swatches.push({ btn: sw, hex: swHex });
      }
      // Inline Color Picker
      const pickerWrap = document.createElement('label');
      pickerWrap.className = 'custPickerWrap';
      pickerWrap.title = 'Eigene Farbe wählen';
      const picker = document.createElement('input');
      picker.type = 'color';
      picker.value = String(settings.values[part.colorKey] || '#ffffff');
      picker.addEventListener('input', () => applyColor(picker.value));
      picker.addEventListener('change', () => picker.blur());
      const pickerLbl = document.createElement('span');
      pickerLbl.textContent = 'Picker';
      pickerWrap.appendChild(picker);
      pickerWrap.appendChild(pickerLbl);
      colorRow.appendChild(pickerWrap);
      uiEntry.picker = picker;
      card.appendChild(colorRow);
    }

    _customizerPartUi.set(`${veh.id}_${idx}`, uiEntry);
    hud.customizerBody.appendChild(card);
  }
  syncCustomizerUI();
}

function buildCustomizerDrawer() {
  if (hud.customizerDrawer) {
    hud.customizerDrawer.setAttribute('aria-hidden', 'true');
    hud.customizerDrawer.inert = true;
  }
  if (hud.customizerTabs) {
    hud.customizerTabs.innerHTML = '';
    _customizerTabBtns.clear();
    for (const veh of CUSTOMIZER_SCHEMA) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'custTabBtn';
      btn.textContent = veh.label;
      btn.addEventListener('click', () => {
        audio.unlock();
        activeCustomizerVehicle = veh.id;
        if (!veh.isRiderTab && physics.mode !== veh.id) setRideMode(veh.id);
        renderCustomizerBody(veh.id);
        btn.blur();
      });
      hud.customizerTabs.appendChild(btn);
      _customizerTabBtns.set(veh.id, btn);
    }
  }
  renderCustomizerBody(activeCustomizerVehicle);
  settings.onChange(() => syncCustomizerUI());
}

// ---- Live Tuning Settings Drawer Builder ----
const _settingControls = new Map();
const _presetButtons = new Map();

function formatSettingVal(spec, val) {
  if (spec.type !== 'range') return String(val);
  const step = spec.step || 0.01;
  const dec = step >= 1 ? 0 : (step >= 0.1 ? 1 : 2);
  return Number(val).toFixed(dec);
}

function syncSettingsUI(changedKey = '*') {
  for (const [presetId, btn] of _presetButtons.entries()) {
    btn.classList.toggle('active', settings.activePreset === presetId);
  }
  if (changedKey && changedKey !== '*') {
    const entry = _settingControls.get(changedKey);
    if (!entry) return;
    const val = settings.values[changedKey];
    if (entry.spec.type === 'checkbox') entry.input.checked = Boolean(val);
    else if (entry.spec.type === 'range') {
      entry.input.value = String(val);
      if (entry.valEl) entry.valEl.textContent = formatSettingVal(entry.spec, val);
    } else entry.input.value = String(val);
    return;
  }
  for (const [key, entry] of _settingControls.entries()) {
    const val = settings.values[key];
    if (entry.spec.type === 'checkbox') {
      entry.input.checked = Boolean(val);
    } else if (entry.spec.type === 'range') {
      entry.input.value = String(val);
      if (entry.valEl) entry.valEl.textContent = formatSettingVal(entry.spec, val);
    } else {
      entry.input.value = String(val);
    }
  }
}

function buildSettingsDrawer() {
  if (hud.settingsDrawer) {
    hud.settingsDrawer.setAttribute('aria-hidden', 'true');
    hud.settingsDrawer.inert = true;
  }
  if (hud.presetBar) {
    hud.presetBar.innerHTML = '';
    _presetButtons.clear();
    for (const [presetId, preset] of Object.entries(PRESETS)) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'presetBtn';
      btn.textContent = preset.label;
      btn.addEventListener('click', () => {
        audio.unlock();
        settings.applyPreset(presetId);
        btn.blur();
        physics.showBanner(`PRESET: ${preset.label.toUpperCase()}`);
      });
      hud.presetBar.appendChild(btn);
      _presetButtons.set(presetId, btn);
    }
  }

  if (hud.settingsBody) {
    hud.settingsBody.innerHTML = '';
    _settingControls.clear();
    for (const group of SETTINGS_SCHEMA) {
      const card = document.createElement('div');
      card.className = 'setGroup';
      const title = document.createElement('h3');
      title.textContent = group.group;
      card.appendChild(title);

      for (const spec of group.items) {
        const row = document.createElement('div');
        row.className = 'setRow';

        const lbl = document.createElement('label');
        lbl.className = 'setLabel';
        lbl.textContent = spec.label;
        const inputId = `set_${spec.key}`;
        lbl.htmlFor = inputId;
        row.appendChild(lbl);

        let input = null;
        let valEl = null;

        if (spec.type === 'range') {
          valEl = document.createElement('span');
          valEl.className = 'setVal';
          valEl.textContent = formatSettingVal(spec, settings.values[spec.key]);
          row.appendChild(valEl);

          const wrap = document.createElement('div');
          wrap.className = 'setCtrlWrap';
          input = document.createElement('input');
          input.type = 'range';
          input.id = inputId;
          input.min = String(spec.min);
          input.max = String(spec.max);
          input.step = String(spec.step);
          input.value = String(settings.values[spec.key]);
          input.addEventListener('input', () => {
            const num = parseFloat(input.value);
            if (valEl) valEl.textContent = formatSettingVal(spec, num);
            settings.set(spec.key, num);
          });
          input.addEventListener('change', () => input.blur());
          wrap.appendChild(input);
          row.appendChild(wrap);
        } else if (spec.type === 'select') {
          const wrap = document.createElement('div');
          wrap.className = 'setCtrlWrap';
          input = document.createElement('select');
          input.id = inputId;
          for (const opt of spec.options) {
            const o = document.createElement('option');
            o.value = opt.value;
            o.textContent = opt.label;
            input.appendChild(o);
          }
          input.value = String(settings.values[spec.key]);
          input.addEventListener('change', () => {
            settings.set(spec.key, input.value);
            input.blur();
          });
          wrap.appendChild(input);
          row.appendChild(wrap);
        } else if (spec.type === 'checkbox') {
          input = document.createElement('input');
          input.type = 'checkbox';
          input.id = inputId;
          input.checked = Boolean(settings.values[spec.key]);
          input.addEventListener('change', () => {
            settings.set(spec.key, input.checked);
            input.blur();
          });
          row.appendChild(input);
        } else if (spec.type === 'color') {
          input = document.createElement('input');
          input.type = 'color';
          input.id = inputId;
          input.value = String(settings.values[spec.key]);
          input.addEventListener('input', () => {
            settings.set(spec.key, input.value);
          });
          input.addEventListener('change', () => input.blur());
          row.appendChild(input);
        }

        if (input) {
          _settingControls.set(spec.key, { spec, input, valEl });
        }
        card.appendChild(row);
      }

      hud.settingsBody.appendChild(card);
    }
  }

  syncSettingsUI('*');
  settings.onChange((key) => syncSettingsUI(key));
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

  if (hud.vehBtns && hud.vehBtns.length) {
    for (let i = 0; i < hud.vehBtns.length; i++) {
      const btn = hud.vehBtns[i];
      btn.addEventListener('click', () => {
        audio.unlock();
        setRideMode(btn.dataset.mode);
        btn.blur();
      });
    }
  }

  if (hud.camBtn) hud.camBtn.addEventListener('click', () => { audio.unlock(); toggleCameraMode(); hud.camBtn.blur(); });
  if (hud.s3DiffBtn) {
    const order = ['easy', 'normal', 'hardcore'];
    hud.s3DiffBtn.addEventListener('click', () => {
      audio.unlock();
      const cur = String(settings.values.skate3Difficulty || 'normal').toLowerCase();
      const next = order[(order.indexOf(cur) + 1) % order.length];
      settings.set('skate3Difficulty', next);
      hud.s3DiffBtn.blur();
    });
  }
  if (hud.s3CamBtn) {
    hud.s3CamBtn.addEventListener('click', () => {
      audio.unlock();
      const cur = String(settings.values.skate3CameraAngle || 'low').toLowerCase();
      settings.set('skate3CameraAngle', cur === 'low' ? 'high' : 'low');
      hud.s3CamBtn.blur();
    });
  }
  if (hud.riderToggleBtn) {
    hud.riderToggleBtn.addEventListener('click', () => { audio.unlock(); toggleRiderVisible(); hud.riderToggleBtn.blur(); });
  }
  if (hud.riderCharSelect) {
    hud.riderCharSelect.value = settings.values.riderChar || 'street';
    hud.riderCharSelect.addEventListener('change', () => {
      audio.unlock();
      settings.set('riderChar', hud.riderCharSelect.value);
      hud.riderCharSelect.blur();
    });
  }
  applyRiderVisibility(false);

  if (hud.muteBtn) {
    hud.muteBtn.addEventListener('click', () => {
      audio.unlock();
      audio.setMuted(!audio.muted);
      hud.muteBtn.textContent = audio.muted ? 'SOUND: OFF' : 'SOUND: ON';
      hud.muteBtn.blur();
    });
  }

  if (hud.topbarToggleBtn) {
    hud.topbarToggleBtn.addEventListener('click', () => {
      audio.unlock();
      setTopbarCollapsed(!topbarCollapsed);
      hud.topbarToggleBtn.blur();
    });
  }
  // Auto-collapse top menu on narrow mobile screens for an unobstructed ride view
  setTopbarCollapsed(window.innerWidth <= 820);

  if (hud.customizerBtn) hud.customizerBtn.addEventListener('click', () => { audio.unlock(); toggleCustomizerDrawer(); hud.customizerBtn.blur(); });
  if (hud.customizerCloseBtn) hud.customizerCloseBtn.addEventListener('click', () => { toggleCustomizerDrawer(false); hud.customizerCloseBtn.blur(); });
  if (hud.customizerDoneBtn) hud.customizerDoneBtn.addEventListener('click', () => { toggleCustomizerDrawer(false); hud.customizerDoneBtn.blur(); });
  if (hud.customizerCamBtn) hud.customizerCamBtn.addEventListener('click', () => { audio.unlock(); toggleCameraMode(); hud.customizerCamBtn.blur(); });
  if (hud.customizerResetBtn) {
    hud.customizerResetBtn.addEventListener('click', () => {
      audio.unlock();
      settings.resetVehicleCustomization(activeCustomizerVehicle);
      physics.showBanner(`${activeCustomizerVehicle} RESET`);
      hud.customizerResetBtn.blur();
    });
  }

  if (hud.settingsBtn) hud.settingsBtn.addEventListener('click', () => { audio.unlock(); toggleSettingsDrawer(); hud.settingsBtn.blur(); });
  if (hud.settingsCloseBtn) hud.settingsCloseBtn.addEventListener('click', () => { toggleSettingsDrawer(false); hud.settingsCloseBtn.blur(); });
  if (hud.settingsResetBtn) {
    hud.settingsResetBtn.addEventListener('click', () => {
      settings.resetDefaults();
      physics.showBanner('SETTINGS RESET');
      hud.settingsResetBtn.blur();
    });
  }
  let _exportResetTimer = null;
  if (hud.settingsExportBtn) {
    hud.settingsExportBtn.addEventListener('click', async () => {
      const json = settings.exportJSON();
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(json);
          hud.settingsExportBtn.textContent = 'COPIED!';
          if (_exportResetTimer) clearTimeout(_exportResetTimer);
          _exportResetTimer = setTimeout(() => {
            _exportResetTimer = null;
            if (hud.settingsExportBtn) hud.settingsExportBtn.textContent = 'Copy JSON';
          }, 1200);
          return;
        }
      } catch { /* fallback below */ }
      window.prompt('Copy your Luuke42 Play settings JSON:', json);
    });
  }
  if (hud.settingsImportBtn) {
    hud.settingsImportBtn.addEventListener('click', () => {
      const raw = window.prompt('Paste Luuke42 Play settings JSON:');
      if (!raw) return;
      const ok = settings.importJSON(raw);
      physics.showBanner(ok ? 'SETTINGS IMPORTED' : 'INVALID JSON');
    });
  }

  if (hud.markerSetBtn) hud.markerSetBtn.addEventListener('click', () => { audio.unlock(); setMarker(); });
  if (hud.markerGoBtn) hud.markerGoBtn.addEventListener('click', () => { audio.unlock(); gotoMarker(); });
  if (hud.helpBtn) hud.helpBtn.addEventListener('click', toggleHelp);
  if (hud.helpClose) hud.helpClose.addEventListener('click', toggleHelp);
  if (hud.touchToggleBtn && hud.touchHud) {
    hud.touchToggleBtn.addEventListener('click', () => {
      const vis = hud.touchHud.classList.toggle('visible');
      document.body.classList.toggle('touchVisible', vis);
    });
  }
}

// ---- 5-Mode BabboSettings Filmer Camera (Zero-GC + Asymmetric Wall Raycast + Substepped Impact Spring) ----
const camPos = new THREE.Vector3(0, 2, -4);
const camLook = new THREE.Vector3(0, 1, 0);
const _camTargetPos = new THREE.Vector3();
const _camLookTgt = new THREE.Vector3();
const _camPivot = new THREE.Vector3();
const _camRayDir = new THREE.Vector3();
const _fpvFwd = new THREE.Vector3();
const _fpvRight = new THREE.Vector3();
const _fpvUp = new THREE.Vector3();
const _fpvQuat = new THREE.Quaternion();
const _sunDir = new THREE.Vector3();
const _sunRight = new THREE.Vector3();
const _sunUp = new THREE.Vector3();
const _sunWorldUp = new THREE.Vector3(0, 1, 0);
let camYaw = 0;
let fpvYaw = 0;
let _camOccDist = 3.2;
let camShakeOffset = 0;
let camShakeVel = 0;

function updateSunShadow(cx, cy, cz) {
  if (!sunLight.castShadow) return;
  const ox = currentMapConfig.isIndoor ? 5 : sunVec.x * 52;
  const oy = currentMapConfig.isIndoor ? 16 : sunVec.y * 52;
  const oz = currentMapConfig.isIndoor ? 6 : sunVec.z * 52;
  _sunDir.set(ox, oy, oz).normalize();
  _sunRight.crossVectors(_sunWorldUp, _sunDir).normalize();
  _sunUp.crossVectors(_sunDir, _sunRight).normalize();

  // Snap target in LIGHT-SPACE right/up texel coordinates (eliminates diagonal shadow crawl/shimmer!)
  const step = shadowTexelWorld > 0 ? shadowTexelWorld : (68 / 2048);
  const dotR = cx * _sunRight.x + cy * _sunRight.y + cz * _sunRight.z;
  const dotU = cx * _sunUp.x + cy * _sunUp.y + cz * _sunUp.z;
  const dotD = cx * _sunDir.x + cy * _sunDir.y + cz * _sunDir.z;
  const snapR = Math.round(dotR / step) * step;
  const snapU = Math.round(dotU / step) * step;
  const sx = _sunRight.x * snapR + _sunUp.x * snapU + _sunDir.x * dotD;
  const sy = _sunRight.y * snapR + _sunUp.y * snapU + _sunDir.y * dotD;
  const sz = _sunRight.z * snapR + _sunUp.z * snapU + _sunDir.z * dotD;

  sunLight.position.set(sx + ox, sy + oy, sz + oz);
  sunLight.target.position.set(sx, sy, sz);
  sunLight.target.updateMatrixWorld();
}

function clampIndoorCamera(vec) {
  if (!currentMapConfig.indoorBounds) return;
  const ib = currentMapConfig.indoorBounds;
  vec.x = THREE.MathUtils.clamp(vec.x, ib.minX + 0.5, ib.maxX - 0.5);
  vec.z = THREE.MathUtils.clamp(vec.z, ib.minZ + 0.5, ib.maxZ - 0.5);
  vec.y = THREE.MathUtils.clamp(vec.y, 0.35, ib.maxY);
}

function snapCameraImmediate() {
  camYaw = physics.yaw;
  fpvYaw = physics.yaw;
  camShakeOffset = 0;
  camShakeVel = 0;
  camera.up.set(0, 1, 0);
  const s = settings.values;
  const distScale = s.camDistScale ?? 1.0;
  const hOff = s.camHeightOffset ?? 0.0;
  let angle = camYaw;
  let dist = 2.45 * distScale;
  let height = 0.88 + hOff;
  if (physics.mode === 'SKATE3' && cameraMode < 3) {
    // Authentic Skate 3 Retail Low / High Camera Angle Shots (docs/hails-additions/21-low-camera.md)
    const angleKey = (s.skate3CameraAngle || 'low') === 'high' ? 'high' : 'low';
    const bank = SKATE3_CAMERA_SHOTS[angleKey];
    const spdBlend = THREE.MathUtils.clamp(hSpeed / 10.0, 0, 1);
    let shot;
    if (physics.state === 'GRIND') shot = bank.grind;
    else if (physics.state === 'MANUAL') shot = bank.manual;
    else if (physics.state === 'AIR') shot = bank.air;
    else {
      shot = {
        dist: THREE.MathUtils.lerp(bank.chaseSlow.dist, bank.chaseFast.dist, spdBlend),
        elevDeg: THREE.MathUtils.lerp(bank.chaseSlow.elevDeg, bank.chaseFast.elevDeg, spdBlend),
        pitchDeg: THREE.MathUtils.lerp(bank.chaseSlow.pitchDeg, bank.chaseFast.pitchDeg, spdBlend),
        boardOffset: THREE.MathUtils.lerp(bank.chaseSlow.boardOffset, bank.chaseFast.boardOffset, spdBlend),
        fov: THREE.MathUtils.lerp(bank.chaseSlow.fov, bank.chaseFast.fov, spdBlend),
      };
    }
    const elevRad = THREE.MathUtils.degToRad(shot.elevDeg);
    baseDist = shot.dist * Math.cos(elevRad);
    speedDist = 0;
    baseHeight = Math.max(0.38, shot.boardOffset + shot.dist * Math.sin(elevRad) * (angleKey === 'low' ? 0.55 : 0.72));
    lookH = shot.boardOffset + (angleKey === 'low' ? 0.14 : -0.05) - Math.tan(THREE.MathUtils.degToRad(shot.pitchDeg)) * 0.65;
    baseFov = shot.fov;
  } else if (physics.isBike && cameraMode === 0) {
    dist = 2.42 * distScale;
    height = 1.10 + hOff;
  } else if (cameraMode === 1) { dist = 3.4 * distScale; height = 1.42 + hOff; }
  else if (cameraMode === 2) { dist = 2.15 * distScale; height = 1.12 + hOff; }
  else if (cameraMode === 3) { angle = camYaw + 0.88; dist = 2.75 * distScale; height = 1.06 + hOff; }
  else if (cameraMode === 4) { dist = -0.16; height = 1.54; }
  _camOccDist = Math.max(0.65, Math.abs(dist));

  camPos.set(
    physics.pos.x - Math.sin(angle) * dist,
    physics.pos.y + height,
    physics.pos.z - Math.cos(angle) * dist
  );
  clampIndoorCamera(camPos);
  camLook.set(
    physics.pos.x + Math.sin(camYaw) * (cameraMode === 4 ? 4.0 : 0.8),
    physics.pos.y + (cameraMode === 4 ? 1.42 : 0.96),
    physics.pos.z + Math.cos(camYaw) * (cameraMode === 4 ? 4.0 : 0.8)
  );
  camera.position.copy(camPos);
  camera.lookAt(camLook);
  updateSunShadow(physics.pos.x, physics.pos.y, physics.pos.z);
}

function _expAlpha(rate, dt) {
  return 1 - Math.exp(-rate * dt);
}

function updateCamera(dt) {
  const s = settings.values;
  syncEffectiveRiderVisibility();

  // 1) Free-Floating Drone Camera (Y / Triangle when Rider is OFF)
  if (physics.state === 'DRONE') {
    camera.up.set(0, 1, 0);
    clampIndoorCamera(physics.pos);
    camPos.copy(physics.pos);
    camYaw = physics.droneYaw;
    const cp = Math.cos(physics.dronePitch);
    const sp = Math.sin(physics.dronePitch);
    camLook.set(
      camPos.x + Math.sin(physics.droneYaw) * cp * 4.0,
      camPos.y + sp * 4.0,
      camPos.z + Math.cos(physics.droneYaw) * cp * 4.0
    );
    const droneFov = THREE.MathUtils.clamp(68 + (s.camFovOffset || 0), 42, 110);
    if (Math.abs(camera.fov - droneFov) > 0.05) {
      camera.fov += (droneFov - camera.fov) * _expAlpha(6, dt);
      camera.updateProjectionMatrix();
    }
    camera.position.copy(camPos);
    camera.lookAt(camLook);
    updateSunShadow(camPos.x, 0, camPos.z);
    return;
  }

  // 2) On-Foot Walking 3rd-Person Camera (Y / Triangle when Rider is ON)
  if (physics.state === 'WALK') {
    camera.up.set(0, 1, 0);
    camYaw = physics.walkCamYaw;
    _camTargetPos.set(
      physics.pos.x - Math.sin(camYaw) * 3.1,
      physics.pos.y + 1.68,
      physics.pos.z - Math.cos(camYaw) * 3.1
    );
    if (s.camWallClipAvoid !== false) {
      _camPivot.set(physics.pos.x, physics.pos.y + 1.28, physics.pos.z);
      const safeDist = collider.raycastCamera(_camPivot, _camTargetPos, 0.28, 0.65);
      _camRayDir.subVectors(_camTargetPos, _camPivot);
      const fullDist = _camRayDir.length();
      if (fullDist > 0.01 && safeDist < fullDist - 0.01) {
        _camTargetPos.copy(_camPivot).addScaledVector(_camRayDir, safeDist / fullDist);
      }
    }
    const camGround = collider.sampleGround(_camTargetPos.x, _camTargetPos.y + 0.42, _camTargetPos.z, 2.2);
    if (camGround && _camTargetPos.y < camGround.y + 0.42) _camTargetPos.y = camGround.y + 0.42;
    clampIndoorCamera(_camTargetPos);

    camPos.lerp(_camTargetPos, _expAlpha(10, dt));
    if (s.camWallClipAvoid !== false) {
      const postSafe = collider.raycastCamera(_camPivot, camPos, 0.24, 0.60);
      _camRayDir.subVectors(camPos, _camPivot);
      const postLen = _camRayDir.length();
      if (postLen > 0.01 && postSafe < postLen - 0.01) {
        camPos.copy(_camPivot).addScaledVector(_camRayDir, postSafe / postLen);
      }
    }
    _camLookTgt.set(physics.pos.x, physics.pos.y + 1.25, physics.pos.z);
    camLook.lerp(_camLookTgt, _expAlpha(12, dt));
    const walkFov = THREE.MathUtils.clamp(62 + (s.camFovOffset || 0), 42, 110);
    if (Math.abs(camera.fov - walkFov) > 0.05) {
      camera.fov += (walkFov - camera.fov) * _expAlpha(6, dt);
      camera.updateProjectionMatrix();
    }
    camera.position.copy(camPos);
    camera.lookAt(camLook);
    updateSunShadow(physics.pos.x, physics.pos.y, physics.pos.z);
    return;
  }

  // Consume landing impact impulse & substep damped spring at <= 1/120s (stable at 20-240 FPS!)
  if (physics.lastImpactIntensity > 0.01) {
    const shakeGain = s.camImpactShake ?? 0.75;
    camShakeVel -= Math.min(1.6, physics.lastImpactIntensity) * 2.6 * shakeGain;
    physics.lastImpactIntensity = 0;
  }
  const subSteps = Math.max(1, Math.ceil(dt * 120));
  const subDt = dt / subSteps;
  for (let i = 0; i < subSteps; i++) {
    const shakeAcc = -190 * camShakeOffset - 18 * camShakeVel;
    camShakeVel += shakeAcc * subDt;
    camShakeOffset += camShakeVel * subDt;
  }
  camShakeOffset = THREE.MathUtils.clamp(camShakeOffset, -0.34, 0.22);

  const hSpeed = Math.hypot(physics.vel.x, physics.vel.z);
  const stiffness = THREE.MathUtils.clamp(s.camStiffness ?? 1.0, 0.35, 2.2);
  const airTrack = THREE.MathUtils.clamp(s.camAirTrack ?? 0.55, 0, 1);

  if (physics.state !== 'AIR') {
    const desiredYaw = hSpeed > 1.4
      ? Math.atan2(physics.vel.x, physics.vel.z)
      : physics.yaw;
    const angleDiff = Math.atan2(Math.sin(desiredYaw - camYaw), Math.cos(desiredYaw - camYaw));
    // Live BMX Streets sheet 02: smooth ~450ms carve yaw lag so bike leans visibly across viewport before camera trails!
    const followRate = physics.isFakie ? 3.0 : (physics.isBike ? 3.8 : 5.0);
    camYaw += angleDiff * _expAlpha(followRate * stiffness, dt);
  } else if (airTrack > 0.01 && hSpeed > 1.5) {
    // Follow flight velocity heading smoothly (never body spin yaw) so 360/720 spins stay crisp while transfers track!
    const flightYaw = Math.atan2(physics.vel.x, physics.vel.z);
    const angleDiff = Math.atan2(Math.sin(flightYaw - camYaw), Math.cos(flightYaw - camYaw));
    camYaw += angleDiff * _expAlpha(3.6 * airTrack, dt);
  }

  // 3) First-Person Helmet POV Camera (Mode 4 — zero Fakie 180 snap, zero speed lag, follows smoothNormal & flips!)
  if (cameraMode === 4) {
    const yawDiff = Math.atan2(Math.sin(physics.yaw - fpvYaw), Math.cos(physics.yaw - fpvYaw));
    fpvYaw += yawDiff * _expAlpha(18, dt);
    const sinY = Math.sin(fpvYaw);
    const cosY = Math.cos(fpvYaw);
    const sn = physics.smoothNormal || _sunWorldUp;
    const headH = (physics.isBike ? 1.52 : 1.56) - (physics.crouchAmt || 0) * 0.24 + camShakeOffset * 0.42;

    // Directly mounted on helmet along rider surface normal (zero world-space lag at 15 m/s!)
    camPos.set(
      physics.pos.x + sn.x * headH + sinY * 0.16,
      physics.pos.y + sn.y * headH + 0.04,
      physics.pos.z + sn.z * headH + cosY * 0.16
    );
    clampIndoorCamera(camPos);

    // Build orthonormal helmet basis supporting full Backflips / Frontflips without gimbal lock!
    _fpvFwd.set(sinY, 0, cosY);
    _fpvUp.copy(sn).normalize();
    _fpvRight.crossVectors(_fpvUp, _fpvFwd);
    if (_fpvRight.lengthSq() < 1e-4) _fpvRight.set(cosY, 0, -sinY);
    else _fpvRight.normalize();
    _fpvFwd.crossVectors(_fpvRight, _fpvUp).normalize();

    const slopePitch = THREE.MathUtils.clamp((physics.vel.y || 0) * 0.032, -0.26, 0.22);
    const totalPitch = (physics.bmxFlipPitch || 0) + slopePitch - 0.10 + camShakeOffset * 0.28;
    _fpvQuat.setFromAxisAngle(_fpvRight, -totalPitch);
    _fpvFwd.applyQuaternion(_fpvQuat);
    _fpvUp.applyQuaternion(_fpvQuat);

    camera.up.copy(_fpvUp);
    camLook.copy(camPos).addScaledVector(_fpvFwd, 5.0);

    const fpvFov = THREE.MathUtils.clamp(80 + Math.min(12, hSpeed * 0.85) + (s.camFovOffset || 0), 50, 118);
    if (Math.abs(camera.fov - fpvFov) > 0.05) {
      camera.fov += (fpvFov - camera.fov) * _expAlpha(8, dt);
      camera.updateProjectionMatrix();
    }
    camera.position.copy(camPos);
    camera.lookAt(camLook);
    updateSunShadow(physics.pos.x, physics.pos.y, physics.pos.z);
    return;
  }

  camera.up.set(0, 1, 0);

  // 4) 3rd-Person Filmer Modes (0: VX1000 Fisheye, 1: Pro Follow, 2: Close Street, 3: 3/4 Filmer)
  const distScale = THREE.MathUtils.clamp(s.camDistScale ?? 1.0, 0.55, 1.7);
  const hOff = s.camHeightOffset ?? 0.0;
  let viewAngle = camYaw;
  let baseDist = 2.45;
  let speedDist = Math.min(0.55, hSpeed * 0.042);
  let baseHeight = 0.86 + (physics.state === 'AIR' ? 0.22 : 0);
  let lookH = 0.94;
  let baseFov = 72 + Math.min(12, hSpeed * 0.82);

  if (physics.mode === 'SKATE3' && cameraMode < 3) {
    // Authentic Skate 3 Retail Low / High Camera Angle Shots (docs/hails-additions/21-low-camera.md)
    const angleKey = (s.skate3CameraAngle || 'low') === 'high' ? 'high' : 'low';
    const bank = SKATE3_CAMERA_SHOTS[angleKey];
    const spdBlend = THREE.MathUtils.clamp(hSpeed / 10.0, 0, 1);
    let shot;
    if (physics.state === 'GRIND') shot = bank.grind;
    else if (physics.state === 'MANUAL') shot = bank.manual;
    else if (physics.state === 'AIR') shot = bank.air;
    else {
      shot = {
        dist: THREE.MathUtils.lerp(bank.chaseSlow.dist, bank.chaseFast.dist, spdBlend),
        elevDeg: THREE.MathUtils.lerp(bank.chaseSlow.elevDeg, bank.chaseFast.elevDeg, spdBlend),
        pitchDeg: THREE.MathUtils.lerp(bank.chaseSlow.pitchDeg, bank.chaseFast.pitchDeg, spdBlend),
        boardOffset: THREE.MathUtils.lerp(bank.chaseSlow.boardOffset, bank.chaseFast.boardOffset, spdBlend),
        fov: THREE.MathUtils.lerp(bank.chaseSlow.fov, bank.chaseFast.fov, spdBlend),
      };
    }
    const elevRad = THREE.MathUtils.degToRad(shot.elevDeg);
    baseDist = shot.dist * Math.cos(elevRad);
    speedDist = 0;
    baseHeight = Math.max(0.38, shot.boardOffset + shot.dist * Math.sin(elevRad) * (angleKey === 'low' ? 0.55 : 0.72));
    lookH = shot.boardOffset + (angleKey === 'low' ? 0.14 : -0.05) - Math.tan(THREE.MathUtils.degToRad(shot.pitchDeg)) * 0.65;
    baseFov = shot.fov;
  } else if (physics.isBike && cameraMode === 0) {
    // Live BMX Streets Follow Camera (matched to Bockenem sheets 01-09: low-behind ~1.10m, ~68-72% rider height, clean FOV!)
    baseDist = 2.42;
    speedDist = Math.min(0.42, hSpeed * 0.036);
    baseHeight = 1.10 + (physics.state === 'AIR' ? 0.14 : 0);
    lookH = 1.04;
    baseFov = 61 + Math.min(8, hSpeed * 0.52);
  } else if (cameraMode === 1) {
    baseDist = 3.35;
    speedDist = Math.min(0.85, hSpeed * 0.055);
    baseHeight = 1.42 + (physics.state === 'AIR' ? 0.18 : 0);
    lookH = 1.04;
    baseFov = 63 + Math.min(8, hSpeed * 0.50);
  } else if (cameraMode === 2) {
    baseDist = 2.12;
    speedDist = Math.min(0.45, hSpeed * 0.035);
    baseHeight = 1.10 + (physics.state === 'AIR' ? 0.15 : 0);
    lookH = 0.98;
    baseFov = 66 + Math.min(9, hSpeed * 0.60);
  } else if (cameraMode === 3) {
    viewAngle = camYaw + 0.88;
    baseDist = 2.70;
    speedDist = Math.min(0.50, hSpeed * 0.038);
    baseHeight = 1.04 + (physics.state === 'AIR' ? 0.20 : 0);
    lookH = 0.98;
    baseFov = 62 + Math.min(7, hSpeed * 0.45);
  }

  const dist = (baseDist + speedDist) * distScale;
  const height = Math.max(0.32, baseHeight + hOff);

  _camTargetPos.set(
    physics.pos.x - Math.sin(viewAngle) * dist,
    physics.pos.y + height + camShakeOffset * 0.65,
    physics.pos.z - Math.cos(viewAngle) * dist
  );

  // Surface-normal-aware pivot so vert walls & wallrides NEVER produce false self-occlusion!
  const sn = physics.smoothNormal || _sunWorldUp;
  _camPivot.set(
    physics.pos.x + sn.x * 0.55,
    physics.pos.y + sn.y * 0.55 + 0.52,
    physics.pos.z + sn.z * 0.55
  );

  // Zero-GC Asymmetric Wall-Occlusion Raycast (fast pull-in, smooth zoom-out!)
  if (s.camWallClipAvoid !== false) {
    _camRayDir.subVectors(_camTargetPos, _camPivot);
    const fullDist = _camRayDir.length();
    const safeDist = collider.raycastCamera(_camPivot, _camTargetPos, 0.28, 0.65);
    const occRate = safeDist < _camOccDist ? 36 : 6.5;
    _camOccDist += (safeDist - _camOccDist) * _expAlpha(occRate, dt);
    const clampedDist = Math.min(safeDist, Math.min(fullDist, _camOccDist));
    if (fullDist > 0.01 && clampedDist < fullDist - 0.005) {
      _camTargetPos.copy(_camPivot).addScaledVector(_camRayDir, clampedDist / fullDist);
    }
  }

  // Prevent camera from dipping below ramp geometry (probe +0.42m above cam, NOT +1.8m so overhead decks don't teleport!)
  const camGround = collider.sampleGround(_camTargetPos.x, _camTargetPos.y + 0.42, _camTargetPos.z, 2.2);
  if (camGround && _camTargetPos.y < camGround.y + 0.36) {
    _camTargetPos.y = camGround.y + 0.36;
  }

  // Re-clamp indoor bounds AFTER ground probe so Harzroll ceiling/walls are never breached
  clampIndoorCamera(_camTargetPos);

  camPos.lerp(_camTargetPos, _expAlpha(8.8 * stiffness, dt));

  // Hard post-lerp wall occlusion guard: camPos can NEVER lag behind a wall during rapid turns!
  if (s.camWallClipAvoid !== false) {
    const postSafe = collider.raycastCamera(_camPivot, camPos, 0.24, 0.60);
    _camRayDir.subVectors(camPos, _camPivot);
    const postLen = _camRayDir.length();
    if (postLen > 0.01 && postSafe < postLen - 0.005) {
      camPos.copy(_camPivot).addScaledVector(_camRayDir, postSafe / postLen);
    }
  }
  clampIndoorCamera(camPos);

  _camLookTgt.set(
    physics.pos.x + Math.sin(camYaw) * 0.82,
    physics.pos.y + lookH + camShakeOffset * 0.35,
    physics.pos.z + Math.cos(camYaw) * 0.82
  );
  camLook.lerp(_camLookTgt, _expAlpha(12.5 * stiffness, dt));

  const targetFov = THREE.MathUtils.clamp(baseFov + (s.camFovOffset || 0), 42, 118);
  if (Math.abs(camera.fov - targetFov) > 0.05) {
    camera.fov += (targetFov - camera.fov) * _expAlpha(6, dt);
    camera.updateProjectionMatrix();
  }

  camera.position.copy(camPos);
  camera.lookAt(camLook);

  // Light-space texel-snapped directional shadow frustum (zero shadow crawl/shimmer!)
  updateSunShadow(physics.pos.x, physics.pos.y, physics.pos.z);
}

// ---- Zero-Thrash GPU-Composited Pro Telemetry & Trick Banner HUD ----
const _hudCache = {
  speed: -1,
  state: '',
  stance: '',
  bannerText: '',
  bannerShown: false,
  bannerBail: false,
  comboLen: 0,
  comboLast: '',
  comboShown: false,
  catchShown: false,
  balanceShown: false,
  balancePx: 9999,
  forkPct: -1,
  rearPct: -1,
};
let _fpsFrames = 0;
let _fpsAccum = 0;

function updateHUD(dt) {
  const s = settings.values;
  const tel = physics.getTelemetry();

  // 1. Speedometer, State & Stance (diff-checked so DOM is untouched unless value changed!)
  if (s.showHudTelemetry) {
    const kmh = Math.round(tel.speedKmh);
    if (hud.speedVal && _hudCache.speed !== kmh) {
      _hudCache.speed = kmh;
      hud.speedVal.textContent = String(kmh);
    }

    const stLabel = tel.state === 'GRIND' && tel.grindType
      ? tel.grindType
      : tel.state === 'MANUAL' && tel.manualType
        ? tel.manualType
        : (tel.state === 'GROUND' && tel.isFakie)
          ? 'FAKIE'
          : tel.state;
    if (hud.statePill && _hudCache.state !== stLabel) {
      _hudCache.state = stLabel;
      hud.statePill.textContent = stLabel;
    }

    if (hud.stancePill && _hudCache.stance !== tel.stanceLabel) {
      _hudCache.stance = tel.stanceLabel;
      hud.stancePill.textContent = tel.stanceLabel;
    }

    // MTB Live Fork & Rear Shock Travel Bars (GPU-composited scaleX — zero layout reflow!)
    if (tel.mode === 'MTB') {
      const fPct = Math.round(THREE.MathUtils.clamp(tel.mtbForkRatio, 0, 1) * 100);
      const rPct = Math.round(THREE.MathUtils.clamp(tel.mtbRearRatio, 0, 1) * 100);
      if (hud.mtbForkBar && _hudCache.forkPct !== fPct) {
        _hudCache.forkPct = fPct;
        hud.mtbForkBar.style.transform = `scaleX(${(fPct * 0.01).toFixed(2)})`;
      }
      if (hud.mtbRearBar && _hudCache.rearPct !== rPct) {
        _hudCache.rearPct = rPct;
        hud.mtbRearBar.style.transform = `scaleX(${(rPct * 0.01).toFixed(2)})`;
      }
    }
  }

  // 2 & 3. Trick Banner & Combo Line intentionally disabled (user preference: no trick displays on screen)
  if (hud.trickBanner && _hudCache.bannerShown) {
    _hudCache.bannerShown = false;
    hud.trickBanner.classList.remove('show', 'bail');
    hud.trickBanner.textContent = '';
  }
  if (hud.comboLine && _hudCache.comboShown) {
    _hudCache.comboShown = false;
    hud.comboLine.classList.remove('show');
    hud.comboLine.textContent = '';
  }

  // 4. Manual/Semi Catch Window Prompt (Skater XL XXL style — hidden in SKATE3 mode)
  if (hud.catchPrompt) {
    const showCatch = s.showHudTelemetry && tel.mode === 'SKATE' && Boolean(tel.catchWindowActive) && s.manualCatchMode !== 'auto';
    if (_hudCache.catchShown !== showCatch) {
      _hudCache.catchShown = showCatch;
      hud.catchPrompt.classList.toggle('show', showCatch);
    }
  }

  // 4b. Skate 3 Engine Scoreboard, Multiplier, Line Timer & Live Flick-It Stick Canvas
  if (tel.mode === 'SKATE3' && tel.s3) {
    const s3 = tel.s3;
    if (hud.s3LineScore && _hudCache.s3Line !== s3.lineScore) {
      _hudCache.s3Line = s3.lineScore;
      hud.s3LineScore.textContent = String(s3.lineScore);
    }
    if (hud.s3SeqScore && _hudCache.s3Seq !== s3.sequenceScore) {
      _hudCache.s3Seq = s3.sequenceScore;
      hud.s3SeqScore.textContent = String(s3.sequenceScore);
    }
    const multTxt = `${s3.multiplier}x`;
    if (hud.s3MultBadge && _hudCache.s3Mult !== multTxt) {
      _hudCache.s3Mult = multTxt;
      hud.s3MultBadge.textContent = multTxt;
      hud.s3MultBadge.classList.toggle('m15', s3.multiplier >= 1.5 && s3.multiplier < 2.0);
      hud.s3MultBadge.classList.toggle('m20', s3.multiplier >= 2.0 && s3.multiplier < 3.0);
      hud.s3MultBadge.classList.toggle('m30', s3.multiplier >= 3.0);
    }
    if (hud.s3TimerFill) {
      hud.s3TimerFill.style.transform = `scaleX(${s3.lineTimerFrac.toFixed(3)})`;
    }
    if (hud.s3QualityPill && _hudCache.s3Qual !== s3.landingQuality) {
      _hudCache.s3Qual = s3.landingQuality;
      hud.s3QualityPill.textContent = s3.landingQuality || '';
      hud.s3QualityPill.className = s3.landingQuality ? s3.landingQuality.toLowerCase() : '';
    }
    const diffLabel = `Diff: ${s3.difficulty}`;
    if (hud.s3DiffBtn && _hudCache.s3Diff !== diffLabel) {
      _hudCache.s3Diff = diffLabel;
      hud.s3DiffBtn.textContent = diffLabel;
    }
    const camLabel = `Cam: ${(s.skate3CameraAngle || 'low') === 'high' ? 'High' : 'Low'}`;
    if (hud.s3CamBtn && _hudCache.s3Cam !== camLabel) {
      _hudCache.s3Cam = camLabel;
      hud.s3CamBtn.textContent = camLabel;
    }
    if (hud.s3FlickCanvas) {
      const ctx = hud.s3FlickCanvas.getContext('2d');
      const w = hud.s3FlickCanvas.width;
      const h = hud.s3FlickCanvas.height;
      ctx.clearRect(0, 0, w, h);
      ctx.strokeStyle = 'rgba(255,255,255,0.16)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(w / 2, h / 2, w * 0.42, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(w / 2, h * 0.14); ctx.lineTo(w / 2, h * 0.86);
      ctx.moveTo(w * 0.14, h / 2); ctx.lineTo(w * 0.86, h / 2);
      ctx.stroke();
      const tr = s3.stickTrail;
      if (tr && tr.length > 0) {
        ctx.strokeStyle = '#f5c400';
        ctx.lineWidth = 5;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.beginPath();
        for (let i = 0; i < tr.length; i++) {
          const px = w * 0.5 + tr[i][0] * (w * 0.38);
          const py = h * 0.5 - tr[i][1] * (h * 0.38);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }
        ctx.stroke();
        const tip = tr[tr.length - 1];
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(w * 0.5 + tip[0] * (w * 0.38), h * 0.5 - tip[1] * (h * 0.38), 6, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  // 5. 4 Hz Throttled FPS Counter (independent of showHudTelemetry!)
  if (s.showFps && hud.fpsBadge) {
    _fpsFrames++;
    _fpsAccum += dt;
    if (_fpsAccum >= 0.25) {
      const fps = Math.round(_fpsFrames / _fpsAccum);
      hud.fpsBadge.textContent = `${fps} FPS`;
      _fpsFrames = 0;
      _fpsAccum = 0;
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
    updateHUD(dt);
    renderer.render(scene, camera);
  }
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ---- Boot ----
async function boot() {
  applyGraphicsSettings();
  setupUI();
  buildSettingsDrawer();
  buildCustomizerDrawer();
  setupMobileTouchControls();

  showLoading('Loading Rider IK & High-Poly BMX / MTB / Skateboard...');
  try {
    await skater.load(
      gltfLoader,
      './assets/clone_p1_guard.glb',
      './assets/skateboard_825.glb',
      texLoader,
      './assets/street_rider.glb?v=0.3.15',
      './assets/female_rider.glb?v=0.3.15',
      './assets/luuke_rider.glb?v=0.3.19',
      './assets/chad_rider.glb?v=0.3.21'
    );
    // Re-apply persisted garage settings now that skateDeckMat & bike rigs are loaded!
    skater.applySettings(settings.values);
  } catch (err) {
    console.error('Character load failed:', err);
  }

  const params = new URLSearchParams(window.location.search);
  const reqMap = (params.get('map') || '').toLowerCase();
  const reqMode = (params.get('mode') || 'bmx').toLowerCase();
  const reqCam = parseInt(params.get('cam') || '0', 10);
  if (reqCam >= 0 && reqCam < CAMERA_LABELS.length) {
    cameraMode = reqCam;
    if (hud.camBtn) hud.camBtn.textContent = CAMERA_LABELS[cameraMode];
  }
  updateVignette();
  syncEffectiveRiderVisibility();

  const startIdx = Math.max(0, MAPS.findIndex((m) => m.id === reqMap));
  await loadMap(startIdx);
  const upMode = reqMode.toUpperCase();
  setRideMode(RIDE_MODES.includes(upMode) ? upMode : 'BMX');
  const reqChar = (params.get('char') || '').toLowerCase();
  if (reqChar && ['luuke', 'luuke_black', 'chad', 'street', 'female', 'clone'].includes(reqChar)) {
    skater.setCharacterId(reqChar);
    if (hud.riderCharSelect) hud.riderCharSelect.value = reqChar;
  }

  requestAnimationFrame(animate);
}

boot();
