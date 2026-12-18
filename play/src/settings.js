/**
 * settings.js — Comprehensive Live Physics, Vehicle Customizer, Camera, Graphics & Audio Tuning
 * Modeled to exceed Skater XL (XXL Mod 3 + BabboSettings) and BMX Streets 2.0.
 * Zero per-frame allocations; persisted automatically to localStorage.
 */

const STORAGE_KEY = 'luuke42_play_settings_v2';

export const CUSTOMIZER_DEFAULTS = {
  // BMX 20"
  bmxFrameStyle: 'etrain_v2',   // 'etrain_v2' | 'etrain_v1' | 'classic'
  bmxFrameGeo: 'allround',      // 'street_short' | 'allround' | 'park_long' | 'tall_standover'
  bmxFrameColor: '#5bc9a9',
  bmxBarStyle: '2pc_9',         // '2pc_9' | '4pc_95' | 'low_park'
  bmxBarHeight: '9.0',          // '7.5' | '8.5' | '9.0' | '9.75' | '10.5'
  bmxBarColor: '#e8edf4',
  bmxForkColor: '#e8edf4',
  bmxGripColor: '#141517',
  bmxTireStyle: 'khe_tanwall',  // 'khe_tanwall' | 'khe_blackwall' | 'custom'
  bmxTireColor: '#1c1d21',
  bmxRimColor: '#16181c',
  bmxSeatStyle: 'aitken_black', // 'aitken_black' | 'aitken_brown' | 'custom'
  bmxSeatColor: '#1c1917',
  bmxPegs: 'four',              // 'four' | 'left' | 'right' | 'none'
  bmxPegColor: '#202226',
  bmxHubType: 'cassette',       // 'cassette' | 'freecoaster'
  bmxAccentColor: '#e6a82e',
  bmxCrankColor: '#e8edf4',

  // 24" Cruiser BMX
  bmx24FrameGeo: 'std',         // 'compact' | 'std' | 'long'
  bmx24FrameColor: '#b84a2a',
  bmx24BarStyle: '2pc_cruiser', // '2pc_cruiser' | '4pc_cruiser'
  bmx24BarHeight: 'std',        // 'low' | 'std' | 'tall'
  bmx24BarColor: '#e8edf4',
  bmx24ForkColor: '#e8edf4',
  bmx24GripColor: '#141517',
  bmx24TireStyle: 'tanwall',    // 'tanwall' | 'blackwall' | 'custom'
  bmx24TireColor: '#16171a',
  bmx24RimColor: '#16181c',
  bmx24SeatColor: '#1c1917',
  bmx24Pegs: 'four',            // 'four' | 'left' | 'right' | 'none'
  bmx24PegColor: '#202226',
  bmx24AccentColor: '#e6a82e',

  // MTB 26"
  mtbSuspType: 'hardtail',      // 'hardtail' | 'fullsus'
  mtbFrameGeo: 'trail',         // 'dj' | 'trail' | 'freeride'
  mtbFrameColor: '#d4451f',
  mtbForkTravel: 0.14,          // 0.10 .. 0.18
  mtbForkColor: '#d4451f',
  mtbBarHeight: 'std',          // 'low' | 'std' | 'tall'
  mtbBarColor: '#1a1d22',
  mtbGripColor: '#141517',
  mtbTireColor: '#16171a',
  mtbRimColor: '#16181c',
  mtbSeatColor: '#1c1917',
  mtbAccentColor: '#f46a20',

  // Fixie 700c
  fixieFrameGeo: 'std',         // 'crit' | 'std' | 'long'
  fixieFrameColor: '#1c4587',
  fixieBarStyle: 'riser',       // 'riser' | 'bullhorn'
  fixieBarHeight: 'std',        // 'low' | 'std' | 'tall'
  fixieBarColor: '#e8edf4',
  fixieGripColor: '#141517',
  fixieTireColor: '#16171a',
  fixieRimColor: '#16181c',
  fixieSeatColor: '#1c1917',
  fixieCrankColor: '#e8edf4',

  // Rider (1.70m Street Rider with Cloth Physics vs Clone Trooper)
  riderChar: 'street',          // 'street' | 'clone'
  riderShirtColor: '#ebedf0',
  riderJeansColor: '#222c40',
  riderShoeColor: '#1f2228',
  riderCapColor: '#181b22',

  // Skateboard
  skateDeckShape: '825',        // '825' | '800' | '850' | 'cruiser'
  skateDeckGraphic: 'stripes',  // 'stripes' | 'solid' | 'wood' | 'checkered'
  skateDeckColor: '#1f232c',
  skateGripStyle: 'classic',    // 'classic' | 'stripe' | 'clear'
  skateGripColor: '#18191c',
  skateTruckStyle: 'standard',  // 'standard' | 'low' | 'wide'
  skateTruckColor: '#cfd6de',
  skateWheelSize: '54',         // '52' | '54' | '56'
  skateWheelColor: '#f0ead8',
};

export const CUSTOMIZER_KEYS = new Set(Object.keys(CUSTOMIZER_DEFAULTS));

// Color presets: 6 curated swatches per part (+ HTML color picker rendered inline in Customizer UI)
const SWATCH_FRAME = ['#5bc9a9', '#181b20', '#d8e0e8', '#d62828', '#1d5bbf', '#f5c400'];
const SWATCH_METAL = ['#e8edf4', '#1a1d22', '#e6a82e', '#5bc9a9', '#d62828', '#f2f4f7'];
const SWATCH_GRIP  = ['#141517', '#b8844c', '#7c3aed', '#5bc9a9', '#e02819', '#e8ecf2'];
const SWATCH_TIRE  = ['#1c1d21', '#c29359', '#6b7280', '#e6dec8', '#c92a2a', '#46b89a'];
const SWATCH_RIM   = ['#16181c', '#e2e8f0', '#e6a82e', '#d62828', '#2563eb', '#5bc9a9'];
const SWATCH_SEAT  = ['#1c1917', '#6b4423', '#b5834b', '#7f1d1d', '#3f4f2f', '#e5e7eb'];
const SWATCH_ACCENT = ['#e6a82e', '#1a1d22', '#e8edf4', '#5bc9a9', '#e02819', '#9333ea'];
const SWATCH_MTB   = ['#d4451f', '#181b20', '#2d6a4f', '#2563eb', '#d8e0e8', '#f5c400'];
const SWATCH_FIXIE = ['#1c4587', '#181b20', '#e8edf4', '#c92a2a', '#2d6a4f', '#f5c400'];
const SWATCH_DECK  = ['#1f232c', '#d4a872', '#d62828', '#5bc9a9', '#f5c400', '#2563eb'];
const SWATCH_GRIP_SK = ['#18191c', '#374151', '#b91c1c', '#3da88a', '#d4a700', '#e5e7eb'];
const SWATCH_TRUCK = ['#cfd6de', '#1c1f24', '#e6a82e', '#d62828', '#2563eb', '#5bc9a9'];
const SWATCH_WHEEL = ['#f0ead8', '#ffffff', '#f5c400', '#f46a20', '#5bc9a9', '#1c1e22'];

export const CUSTOMIZER_SCHEMA = [
  {
    id: 'BMX',
    label: 'BMX 20"',
    parts: [
      {
        title: 'Rahmen & Geometrie',
        partKey: 'bmxFrameStyle',
        partOptions: [
          { value: 'etrain_v2', label: 'Stolen E-Train v2' },
          { value: 'etrain_v1', label: 'Stolen E-Train v1' },
          { value: 'classic', label: 'Classic Street' },
        ],
        subPartKey: 'bmxFrameGeo',
        subPartOptions: [
          { value: 'street_short', label: '20.5" Kurz (Tech)' },
          { value: 'allround', label: '21.0" Standard' },
          { value: 'park_long', label: '21.5" Lang (Park)' },
          { value: 'tall_standover', label: '21.25" Hoch' },
        ],
        colorKey: 'bmxFrameColor',
        swatches: SWATCH_FRAME,
      },
      {
        title: 'Lenker & Höhe',
        partKey: 'bmxBarStyle',
        partOptions: [
          { value: '2pc_9', label: '2-Piece' },
          { value: '4pc_95', label: '4-Piece' },
          { value: 'low_park', label: 'Park Compact' },
        ],
        subPartKey: 'bmxBarHeight',
        subPartOptions: [
          { value: '7.5', label: '7.5" Low' },
          { value: '8.5', label: '8.5" Mid' },
          { value: '9.0', label: '9.0" Std' },
          { value: '9.75', label: '9.75" Tall' },
          { value: '10.5', label: '10.5" XL' },
        ],
        colorKey: 'bmxBarColor',
        swatches: SWATCH_METAL,
      },
      {
        title: 'Gabel',
        colorKey: 'bmxForkColor',
        swatches: SWATCH_METAL,
      },
      {
        title: 'Griffe',
        colorKey: 'bmxGripColor',
        swatches: SWATCH_GRIP,
      },
      {
        title: 'Reifen',
        partKey: 'bmxTireStyle',
        partOptions: [
          { value: 'khe_tanwall', label: 'KHE MAC2+ Tanwall' },
          { value: 'khe_blackwall', label: 'KHE MAC2+ Blackwall' },
          { value: 'custom', label: 'Custom Farbe' },
        ],
        colorKey: 'bmxTireColor',
        swatches: SWATCH_TIRE,
      },
      {
        title: 'Felgen',
        colorKey: 'bmxRimColor',
        swatches: SWATCH_RIM,
      },
      {
        title: 'Sattel',
        partKey: 'bmxSeatStyle',
        partOptions: [
          { value: 'aitken_black', label: 'Aitken Black' },
          { value: 'aitken_brown', label: 'Aitken Brown' },
          { value: 'custom', label: 'Custom Farbe' },
        ],
        colorKey: 'bmxSeatColor',
        swatches: SWATCH_SEAT,
      },
      {
        title: 'Pegs',
        partKey: 'bmxPegs',
        partOptions: [
          { value: 'four', label: '4 Pegs' },
          { value: 'left', label: '2 Links' },
          { value: 'right', label: '2 Rechts' },
          { value: 'none', label: 'Pegless' },
        ],
        colorKey: 'bmxPegColor',
        swatches: SWATCH_RIM,
      },
      {
        title: 'Nabe, Vorbau & Kettenblatt',
        partKey: 'bmxHubType',
        partOptions: [
          { value: 'cassette', label: 'Cassette' },
          { value: 'freecoaster', label: 'Freecoaster' },
        ],
        colorKey: 'bmxAccentColor',
        swatches: SWATCH_ACCENT,
      },
      {
        title: 'Kurbel',
        colorKey: 'bmxCrankColor',
        swatches: SWATCH_METAL,
      },
    ],
  },
  {
    id: 'BMX24',
    label: '24" Cruiser',
    parts: [
      {
        title: 'Rahmen & Geometrie',
        partKey: 'bmx24FrameGeo',
        partOptions: [
          { value: 'compact', label: 'Kompakt Street' },
          { value: 'std', label: 'Standard Cruiser' },
          { value: 'long', label: 'Lang Race/Trail' },
        ],
        colorKey: 'bmx24FrameColor',
        swatches: ['#b84a2a', '#181b20', '#d8e0e8', '#5bc9a9', '#1d5bbf', '#f5c400'],
      },
      {
        title: 'Lenker & Höhe',
        partKey: 'bmx24BarStyle',
        partOptions: [
          { value: '2pc_cruiser', label: '2-Piece' },
          { value: '4pc_cruiser', label: '4-Piece' },
        ],
        subPartKey: 'bmx24BarHeight',
        subPartOptions: [
          { value: 'low', label: '6.5" Low' },
          { value: 'std', label: '7.75" Std' },
          { value: 'tall', label: '9.0" Tall' },
        ],
        colorKey: 'bmx24BarColor',
        swatches: SWATCH_METAL,
      },
      {
        title: 'Gabel',
        colorKey: 'bmx24ForkColor',
        swatches: SWATCH_METAL,
      },
      {
        title: 'Griffe',
        colorKey: 'bmx24GripColor',
        swatches: SWATCH_GRIP,
      },
      {
        title: 'Reifen',
        partKey: 'bmx24TireStyle',
        partOptions: [
          { value: 'tanwall', label: 'Tanwall' },
          { value: 'blackwall', label: 'Blackwall' },
          { value: 'custom', label: 'Custom Farbe' },
        ],
        colorKey: 'bmx24TireColor',
        swatches: SWATCH_TIRE,
      },
      {
        title: 'Felgen',
        colorKey: 'bmx24RimColor',
        swatches: SWATCH_RIM,
      },
      {
        title: 'Sattel',
        colorKey: 'bmx24SeatColor',
        swatches: SWATCH_SEAT,
      },
      {
        title: 'Pegs',
        partKey: 'bmx24Pegs',
        partOptions: [
          { value: 'four', label: '4 Pegs' },
          { value: 'left', label: '2 Links' },
          { value: 'right', label: '2 Rechts' },
          { value: 'none', label: 'Pegless' },
        ],
        colorKey: 'bmx24PegColor',
        swatches: SWATCH_RIM,
      },
      {
        title: 'Vorbau & Akzente',
        colorKey: 'bmx24AccentColor',
        swatches: SWATCH_ACCENT,
      },
    ],
  },
  {
    id: 'MTB',
    label: 'MTB 26"',
    parts: [
      {
        title: 'Rahmen & Geometrie',
        partKey: 'mtbSuspType',
        partOptions: [
          { value: 'hardtail', label: 'Hardtail DJ' },
          { value: 'fullsus', label: 'Full-Suspension' },
        ],
        subPartKey: 'mtbFrameGeo',
        subPartOptions: [
          { value: 'dj', label: 'Kompakt DJ' },
          { value: 'trail', label: 'Trail Std' },
          { value: 'freeride', label: 'Lang Freeride' },
        ],
        colorKey: 'mtbFrameColor',
        swatches: SWATCH_MTB,
      },
      {
        title: 'Federgabel',
        partKey: 'mtbForkTravel',
        partValueType: 'number',
        partOptions: [
          { value: 0.10, label: '100mm DJ' },
          { value: 0.14, label: '140mm Trail' },
          { value: 0.17, label: '170mm Freeride' },
        ],
        colorKey: 'mtbForkColor',
        swatches: ['#d4451f', '#1a1d22', '#f46a20', '#e8edf4', '#2563eb', '#5bc9a9'],
      },
      {
        title: 'Lenker & Höhe',
        partKey: 'mtbBarHeight',
        partOptions: [
          { value: 'low', label: 'Flat XC' },
          { value: 'std', label: '30mm Riser' },
          { value: 'tall', label: '65mm High-Rise' },
        ],
        colorKey: 'mtbBarColor',
        swatches: SWATCH_METAL,
      },
      {
        title: 'Griffe',
        colorKey: 'mtbGripColor',
        swatches: SWATCH_GRIP,
      },
      {
        title: 'Reifen',
        colorKey: 'mtbTireColor',
        swatches: SWATCH_TIRE,
      },
      {
        title: 'Felgen',
        colorKey: 'mtbRimColor',
        swatches: SWATCH_RIM,
      },
      {
        title: 'Sattel',
        colorKey: 'mtbSeatColor',
        swatches: SWATCH_SEAT,
      },
      {
        title: 'Vorbau, Naben & Rocker',
        colorKey: 'mtbAccentColor',
        swatches: ['#f46a20', '#d9a74a', '#1a1d22', '#5bc9a9', '#e02819', '#9333ea'],
      },
    ],
  },
  {
    id: 'FIXIE',
    label: 'Fixie',
    parts: [
      {
        title: 'Rahmen & Geometrie',
        partKey: 'fixieFrameGeo',
        partOptions: [
          { value: 'crit', label: 'Kurz Crit/Track' },
          { value: 'std', label: 'Standard Track' },
          { value: 'long', label: 'Lang Urban' },
        ],
        colorKey: 'fixieFrameColor',
        swatches: SWATCH_FIXIE,
      },
      {
        title: 'Lenker & Höhe',
        partKey: 'fixieBarStyle',
        partOptions: [
          { value: 'riser', label: '560mm Riser' },
          { value: 'bullhorn', label: 'Track Bullhorn' },
        ],
        subPartKey: 'fixieBarHeight',
        subPartOptions: [
          { value: 'low', label: 'Slammed' },
          { value: 'std', label: 'Standard' },
          { value: 'tall', label: 'Hoch / Comfort' },
        ],
        colorKey: 'fixieBarColor',
        swatches: SWATCH_METAL,
      },
      {
        title: 'Griffe / Tape',
        colorKey: 'fixieGripColor',
        swatches: SWATCH_GRIP,
      },
      {
        title: 'Reifen',
        colorKey: 'fixieTireColor',
        swatches: SWATCH_TIRE,
      },
      {
        title: 'Aero-Felgen',
        colorKey: 'fixieRimColor',
        swatches: SWATCH_RIM,
      },
      {
        title: 'Sattel',
        colorKey: 'fixieSeatColor',
        swatches: SWATCH_SEAT,
      },
      {
        title: 'Kurbel & Kettenblatt',
        colorKey: 'fixieCrankColor',
        swatches: SWATCH_METAL,
      },
    ],
  },
  {
    id: 'SKATE',
    label: 'Board',
    parts: [
      {
        title: 'Deck',
        partKey: 'skateDeckShape',
        partOptions: [
          { value: '825', label: '8.25" Popsicle' },
          { value: '800', label: '8.0" Street' },
          { value: '850', label: '8.5" Bowl' },
          { value: 'cruiser', label: 'Cruiser' },
        ],
        subPartKey: 'skateDeckGraphic',
        subPartOptions: [
          { value: 'stripes', label: 'Luuke42 Stripes' },
          { value: 'solid', label: 'Clean Solid' },
          { value: 'wood', label: 'Wood Stain' },
          { value: 'checkered', label: 'Checkered' },
        ],
        colorKey: 'skateDeckColor',
        swatches: SWATCH_DECK,
      },
      {
        title: 'Griptape',
        partKey: 'skateGripStyle',
        partOptions: [
          { value: 'classic', label: 'Classic' },
          { value: 'stripe', label: 'Stripe Cutout' },
          { value: 'clear', label: 'Clear Grip' },
        ],
        colorKey: 'skateGripColor',
        swatches: SWATCH_GRIP_SK,
      },
      {
        title: 'Achsen (Trucks)',
        partKey: 'skateTruckStyle',
        partOptions: [
          { value: 'standard', label: 'Standard 144' },
          { value: 'low', label: 'Hollow Low' },
          { value: 'wide', label: 'Wide 159' },
        ],
        colorKey: 'skateTruckColor',
        swatches: SWATCH_TRUCK,
      },
      {
        title: 'Rollen (Wheels)',
        partKey: 'skateWheelSize',
        partOptions: [
          { value: '52', label: '52mm Street' },
          { value: '54', label: '54mm Classic' },
          { value: '56', label: '56mm Park' },
        ],
        colorKey: 'skateWheelColor',
        swatches: SWATCH_WHEEL,
      },
    ],
  },
  {
    id: 'RIDER',
    label: 'Rider',
    isRiderTab: true,
    parts: [
      {
        title: 'Charakter',
        partKey: 'riderChar',
        partOptions: [
          { value: 'street', label: 'Street Rider (1.70m)' },
          { value: 'clone', label: 'Clone Trooper' },
        ],
      },
      {
        title: 'T-Shirt (Cloth Physics)',
        colorKey: 'riderShirtColor',
        swatches: ['#ebedf0', '#181b20', '#4a5260', '#5bc9a9', '#8c2228', '#3c4a35'],
      },
      {
        title: 'Röhrenjeans',
        colorKey: 'riderJeansColor',
        swatches: ['#222c40', '#181a1f', '#557299', '#353a44', '#384232', '#7c6d56'],
      },
      {
        title: 'Skaterschuhe',
        colorKey: 'riderShoeColor',
        swatches: ['#1f2228', '#6e1f26', '#1f304d', '#264636', '#646b75', '#dfd8c8'],
      },
      {
        title: 'New Era Cap',
        colorKey: 'riderCapColor',
        swatches: ['#181b22', '#1b2944', '#a61d24', '#1f4531', '#44a88d', '#5b626e'],
      },
    ],
  },
];

const _BASE_PHYSICS = {
  // Core Physics
  gravity: 17.6,
  bmxHopPower: 1.0,
  skatePopForce: 1.0,
  highPopMult: 1.24,
  flipSpeed: 1.0,
  scoopSpeed: 1.0,
  airSpinSpeed: 1.0,
  pumpPower: 1.05,
  pushPower: 1.0,
  maxSpeed: 14.5,
  rollingDrag: 1.0,
  // Realism & Assists (XXL Mod 3 / BMX Streets 2.0)
  manualCatchMode: 'semi',      // 'auto' | 'semi' | 'manual'
  grindFriction: 1.0,           // 0.3 = waxed, 1.0 = street, 1.8 = crusty concrete
  grindMagnet: 0.62,            // snap radius multiplier
  transferAssist: 0.25,         // 0 = 100% pure physics, 1 = strong auto-transfer
  bailSensitivity: 0.65,        // 0 = off, 0.65 = realistic, 1.0 = hardcore
  // Controls
  stance: 'regular',            // 'regular' | 'goofy'
  stickDeadzone: 0.11,
  steerSensitivity: 1.0,
  // Suspension / Truck physics tuning
  mtbSpringStiffness: 1.0,      // 0.6..1.6
  mtbReboundDamping: 1.0,       // 0.5..1.6
  skateTruckTightness: 1.0,     // 0.5 = loose surfy, 1.5 = tight tech
  // Camera (BabboSettings)
  camFovOffset: 0,              // -15 .. +25 deg
  camDistScale: 1.0,            // 0.6 .. 1.6
  camHeightOffset: 0.0,         // -0.5 .. +1.0 m
  camStiffness: 1.0,            // 0.4 .. 2.0
  camAirTrack: 0.55,            // 0 = frozen yaw, 1 = full air tracking
  camImpactShake: 0.75,         // 0 .. 1.5
  camFisheyeVignette: 0.45,     // 0 .. 1.0
  camWallClipAvoid: true,
  // Graphics & HUD
  shadowQuality: 'high',        // 'high' | 'medium' | 'off'
  dprCap: 1.5,                  // 0.75 .. 2.0
  showHudTelemetry: true,
  showFps: true,
  // Audio
  masterVol: 0.85,
  rollVol: 0.80,
  grindVol: 0.90,
  trickVol: 0.90,
  hubVol: 0.85,
};

export const PRESETS = {
  realistic: {
    label: 'Realistic Pro (Default)',
    ..._BASE_PHYSICS,
    ...CUSTOMIZER_DEFAULTS,
  },
  bmxStreets2: {
    label: 'BMX Streets 2.0',
    ..._BASE_PHYSICS,
    ...CUSTOMIZER_DEFAULTS,
    gravity: 17.2,
    bmxHopPower: 1.06,
    highPopMult: 1.22,
    airSpinSpeed: 1.08,
    pumpPower: 1.18,
    pushPower: 1.05,
    maxSpeed: 15.2,
    rollingDrag: 0.92,
    grindFriction: 0.75,
    grindMagnet: 0.80,
    transferAssist: 0.45,
    bailSensitivity: 0.45,
    stickDeadzone: 0.10,
    steerSensitivity: 1.05,
    bmxHubType: 'freecoaster',
    camFovOffset: 4,
    camDistScale: 1.05,
    camHeightOffset: 0.08,
    camStiffness: 1.15,
    camAirTrack: 0.65,
    camImpactShake: 0.65,
    camFisheyeVignette: 0.30,
  },
  skaterXlXxl: {
    label: 'Skater XL XXL (Sim)',
    ..._BASE_PHYSICS,
    ...CUSTOMIZER_DEFAULTS,
    gravity: 19.2,
    bmxHopPower: 0.96,
    skatePopForce: 0.94,
    highPopMult: 1.28,
    flipSpeed: 1.06,
    scoopSpeed: 1.04,
    airSpinSpeed: 0.92,
    pumpPower: 0.95,
    pushPower: 0.96,
    maxSpeed: 13.4,
    rollingDrag: 1.08,
    manualCatchMode: 'manual',
    grindFriction: 1.10,
    grindMagnet: 0.48,
    transferAssist: 0.08,
    bailSensitivity: 0.85,
    stickDeadzone: 0.09,
    steerSensitivity: 0.95,
    skateTruckTightness: 0.85,
    camFovOffset: 8,
    camDistScale: 0.88,
    camHeightOffset: -0.15,
    camStiffness: 0.92,
    camAirTrack: 0.40,
    camImpactShake: 0.85,
    camFisheyeVignette: 0.72,
    rollVol: 0.85,
    grindVol: 0.95,
    trickVol: 0.95,
    hubVol: 0.80,
  },
  mtbFreeride: {
    label: 'MTB Trail & Dirt',
    ..._BASE_PHYSICS,
    ...CUSTOMIZER_DEFAULTS,
    gravity: 17.8,
    bmxHopPower: 1.08,
    pumpPower: 1.25,
    pushPower: 1.15,
    maxSpeed: 17.5,
    rollingDrag: 0.88,
    grindMagnet: 0.55,
    transferAssist: 0.20,
    bailSensitivity: 0.55,
    stickDeadzone: 0.10,
    mtbSuspType: 'fullsus',
    mtbForkTravel: 0.17,
    mtbSpringStiffness: 0.92,
    mtbReboundDamping: 1.10,
    camFovOffset: 6,
    camDistScale: 1.12,
    camHeightOffset: 0.15,
    camStiffness: 1.05,
    camAirTrack: 0.75,
    camImpactShake: 0.95,
    camFisheyeVignette: 0.25,
    rollVol: 0.85,
    grindVol: 0.85,
    hubVol: 0.95,
  },
  arcadeFlow: {
    label: 'Arcade Flow',
    ..._BASE_PHYSICS,
    ...CUSTOMIZER_DEFAULTS,
    gravity: 15.2,
    bmxHopPower: 1.22,
    skatePopForce: 1.20,
    highPopMult: 1.28,
    flipSpeed: 1.15,
    scoopSpeed: 1.15,
    airSpinSpeed: 1.25,
    pumpPower: 1.35,
    pushPower: 1.20,
    maxSpeed: 17.5,
    rollingDrag: 0.78,
    manualCatchMode: 'auto',
    grindFriction: 0.45,
    grindMagnet: 1.10,
    transferAssist: 0.70,
    bailSensitivity: 0.0,
    stickDeadzone: 0.10,
    steerSensitivity: 1.12,
    camFovOffset: 4,
    camDistScale: 1.05,
    camHeightOffset: 0.10,
    camStiffness: 1.20,
    camAirTrack: 0.75,
    camImpactShake: 0.55,
    camFisheyeVignette: 0.25,
    rollVol: 0.75,
  },
};

export const SETTINGS_SCHEMA = [
  {
    group: 'Physics & Feel',
    items: [
      { key: 'gravity', label: 'Gravity (m/s²)', type: 'range', min: 11.0, max: 23.0, step: 0.2 },
      { key: 'bmxHopPower', label: 'BMX / MTB Hop Power', type: 'range', min: 0.65, max: 1.50, step: 0.02 },
      { key: 'skatePopForce', label: 'Skate Pop Force', type: 'range', min: 0.65, max: 1.50, step: 0.02 },
      { key: 'highPopMult', label: 'High Pop Multiplier', type: 'range', min: 1.05, max: 1.45, step: 0.01 },
      { key: 'flipSpeed', label: 'Board Flip Speed', type: 'range', min: 0.65, max: 1.60, step: 0.02 },
      { key: 'scoopSpeed', label: 'Board Scoop Speed', type: 'range', min: 0.65, max: 1.60, step: 0.02 },
      { key: 'airSpinSpeed', label: 'Air Spin Rate', type: 'range', min: 0.65, max: 1.60, step: 0.02 },
      { key: 'pumpPower', label: 'Transition Pump Power', type: 'range', min: 0.50, max: 1.75, step: 0.05 },
      { key: 'pushPower', label: 'Pedal / Push Power', type: 'range', min: 0.60, max: 1.60, step: 0.05 },
      { key: 'maxSpeed', label: 'Top Speed (m/s)', type: 'range', min: 10.0, max: 22.0, step: 0.5 },
      { key: 'rollingDrag', label: 'Rolling Resistance', type: 'range', min: 0.50, max: 1.60, step: 0.04 },
    ],
  },
  {
    group: 'Realism & Assists (XXL / BMXS)',
    items: [
      { key: 'manualCatchMode', label: 'Skate Trick Catch', type: 'select', options: [
        { value: 'auto', label: 'Auto Catch' },
        { value: 'semi', label: 'Semi-Manual (Catch Boost)' },
        { value: 'manual', label: 'Full Manual Catch (XXL Sim)' },
      ]},
      { key: 'grindFriction', label: 'Grind Friction (Wax ↔ Crust)', type: 'range', min: 0.25, max: 1.80, step: 0.05 },
      { key: 'grindMagnet', label: 'Grind Snap Magnet', type: 'range', min: 0.25, max: 1.35, step: 0.05 },
      { key: 'transferAssist', label: 'Ramp / Transfer Assist', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'bailSensitivity', label: 'Bail & Impact Realism', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'stance', label: 'Default Stance', type: 'select', options: [
        { value: 'regular', label: 'Regular (Left Fwd)' },
        { value: 'goofy', label: 'Goofy (Right Fwd)' },
      ]},
      { key: 'stickDeadzone', label: 'Gamepad Deadzone', type: 'range', min: 0.03, max: 0.25, step: 0.01 },
      { key: 'steerSensitivity', label: 'Steer / Carve Sensitivity', type: 'range', min: 0.60, max: 1.60, step: 0.05 },
    ],
  },
  {
    group: 'Suspension & Trucks Tuning',
    items: [
      { key: 'bmxHubType', label: 'BMX Rear Hub', type: 'select', options: [
        { value: 'cassette', label: 'Cassette (Buzz + Fakie Pedal)' },
        { value: 'freecoaster', label: 'Freecoaster (Silent Fakie)' },
      ]},
      { key: 'mtbSuspType', label: 'MTB Suspension Frame', type: 'select', options: [
        { value: 'hardtail', label: 'Hardtail Dirt Jumper' },
        { value: 'fullsus', label: 'Full-Suspension Trail/Slopestyle' },
      ]},
      { key: 'mtbForkTravel', label: 'MTB Fork Travel (m)', type: 'range', min: 0.10, max: 0.18, step: 0.01 },
      { key: 'mtbSpringStiffness', label: 'MTB Suspension Spring', type: 'range', min: 0.60, max: 1.60, step: 0.05 },
      { key: 'mtbReboundDamping', label: 'MTB Rebound Damping', type: 'range', min: 0.50, max: 1.60, step: 0.05 },
      { key: 'skateTruckTightness', label: 'Skate Truck Tightness', type: 'range', min: 0.50, max: 1.60, step: 0.05 },
    ],
  },
  {
    group: 'Camera (BabboSettings)',
    items: [
      { key: 'camFovOffset', label: 'FOV Offset (deg)', type: 'range', min: -15, max: 25, step: 1 },
      { key: 'camDistScale', label: 'Camera Distance', type: 'range', min: 0.60, max: 1.60, step: 0.05 },
      { key: 'camHeightOffset', label: 'Camera Height (m)', type: 'range', min: -0.45, max: 1.00, step: 0.05 },
      { key: 'camStiffness', label: 'Follow Stiffness', type: 'range', min: 0.40, max: 2.00, step: 0.05 },
      { key: 'camAirTrack', label: 'Air Yaw Tracking', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'camImpactShake', label: 'Landing Camera Impact', type: 'range', min: 0.0, max: 1.50, step: 0.05 },
      { key: 'camFisheyeVignette', label: 'VX1000 Fisheye Vignette', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'camWallClipAvoid', label: 'Wall Occlusion Raycast', type: 'checkbox' },
    ],
  },
  {
    group: 'Graphics, HUD & Audio',
    items: [
      { key: 'shadowQuality', label: 'Shadow Quality', type: 'select', options: [
        { value: 'high', label: 'High (2048 Soft)' },
        { value: 'medium', label: 'Medium (1024 Fast)' },
        { value: 'off', label: 'Off (Max FPS)' },
      ]},
      { key: 'dprCap', label: 'Render Resolution Scale', type: 'range', min: 0.75, max: 2.0, step: 0.25 },
      { key: 'showHudTelemetry', label: 'Show Speed & Trick HUD', type: 'checkbox' },
      { key: 'showFps', label: 'Show FPS Counter', type: 'checkbox' },
      { key: 'masterVol', label: 'Master Volume', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'rollVol', label: 'Tire / Wheel Roll Vol', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'grindVol', label: 'Grind & Coping Vol', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'trickVol', label: 'Pop / Catch / Impact Vol', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'hubVol', label: 'Cassette Hub Buzz Vol', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
    ],
  },
];

// Build unified validator map covering BOTH SETTINGS_SCHEMA and CUSTOMIZER_SCHEMA
const _SCHEMA_BY_KEY = new Map();
for (const grp of SETTINGS_SCHEMA) {
  for (const item of grp.items) _SCHEMA_BY_KEY.set(item.key, item);
}
for (const veh of CUSTOMIZER_SCHEMA) {
  for (const p of veh.parts) {
    if (p.colorKey && !_SCHEMA_BY_KEY.has(p.colorKey)) {
      _SCHEMA_BY_KEY.set(p.colorKey, { key: p.colorKey, type: 'color' });
    }
    if (p.partKey && !_SCHEMA_BY_KEY.has(p.partKey)) {
      if (p.partValueType === 'number') {
        _SCHEMA_BY_KEY.set(p.partKey, { key: p.partKey, type: 'range', min: 0.10, max: 0.18, step: 0.01 });
      } else {
        _SCHEMA_BY_KEY.set(p.partKey, { key: p.partKey, type: 'select', options: p.partOptions });
      }
    }
    if (p.subPartKey && !_SCHEMA_BY_KEY.has(p.subPartKey)) {
      _SCHEMA_BY_KEY.set(p.subPartKey, { key: p.subPartKey, type: 'select', options: p.subPartOptions });
    }
  }
}

function _sanitizeValue(key, rawVal) {
  const defVal = PRESETS.realistic[key];
  if (defVal === undefined) return undefined;
  const spec = _SCHEMA_BY_KEY.get(key);
  if (!spec) return rawVal;
  if (spec.type === 'range') {
    const n = Number(rawVal);
    if (!Number.isFinite(n)) return defVal;
    return Math.min(spec.max, Math.max(spec.min, n));
  }
  if (spec.type === 'checkbox') {
    return Boolean(rawVal);
  }
  if (spec.type === 'select') {
    const valid = spec.options.some((o) => o.value === rawVal);
    return valid ? rawVal : defVal;
  }
  if (spec.type === 'color') {
    return (typeof rawVal === 'string' && /^#[0-9a-fA-F]{6}$/.test(rawVal)) ? rawVal.toLowerCase() : defVal;
  }
  return rawVal;
}

export class GameSettings {
  constructor() {
    this.activePreset = 'realistic';
    this.values = { ...PRESETS.realistic };
    delete this.values.label;
    this._listeners = new Set();
    this._saveTimer = null;
    this.load();
    if (typeof window !== 'undefined') {
      window.addEventListener('pagehide', () => this._flushSave());
    }
  }

  get(key) {
    return this.values[key];
  }

  set(key, val) {
    const clean = _sanitizeValue(key, val);
    if (clean === undefined || this.values[key] === clean) return;
    this.values[key] = clean;
    if (!CUSTOMIZER_KEYS.has(key)) {
      this.activePreset = 'custom';
    }
    this._scheduleSave();
    this._emit(key, clean);
  }

  applyPreset(presetId) {
    const p = PRESETS[presetId];
    if (!p) return;
    this.activePreset = presetId;
    for (const k of Object.keys(PRESETS.realistic)) {
      if (k === 'label') continue;
      // Keep user's custom colors/parts intact when switching physics presets
      if (CUSTOMIZER_KEYS.has(k) && k !== 'bmxHubType' && k !== 'mtbSuspType' && k !== 'mtbForkTravel') continue;
      if (p[k] !== undefined) this.values[k] = _sanitizeValue(k, p[k]);
    }
    this._flushSave();
    this._emit('*', presetId);
  }

  resetVehicleCustomization(vehicleId) {
    const veh = CUSTOMIZER_SCHEMA.find((v) => v.id === vehicleId);
    if (!veh) return;
    for (const p of veh.parts) {
      for (const k of [p.partKey, p.subPartKey, p.colorKey]) {
        if (k && CUSTOMIZER_DEFAULTS[k] !== undefined) {
          this.values[k] = CUSTOMIZER_DEFAULTS[k];
        }
      }
    }
    this._flushSave();
    this._emit('*', 'customizer_reset');
  }

  resetDefaults() {
    this.activePreset = 'realistic';
    for (const k of Object.keys(PRESETS.realistic)) {
      if (k === 'label') continue;
      this.values[k] = _sanitizeValue(k, PRESETS.realistic[k]);
    }
    this._flushSave();
    this._emit('*', 'realistic');
  }

  exportJSON() {
    return JSON.stringify({ preset: this.activePreset, values: this.values }, null, 2);
  }

  importJSON(jsonStr) {
    try {
      const parsed = typeof jsonStr === 'string' ? JSON.parse(jsonStr) : jsonStr;
      if (!parsed || typeof parsed !== 'object') return false;
      const src = parsed.values || parsed;
      this.activePreset = (parsed.preset && (PRESETS[parsed.preset] || parsed.preset === 'custom')) ? parsed.preset : 'custom';
      for (const k of Object.keys(PRESETS.realistic)) {
        if (k === 'label') continue;
        if (src[k] !== undefined) this.values[k] = _sanitizeValue(k, src[k]);
      }
      this._flushSave();
      this._emit('*', this.activePreset);
      return true;
    } catch {
      return false;
    }
  }

  onChange(fn) {
    this._listeners.add(fn);
    return () => this._listeners.delete(fn);
  }

  _emit(key, val) {
    for (const fn of this._listeners) {
      try { fn(key, val, this.values); } catch {}
    }
  }

  _scheduleSave() {
    if (this._saveTimer !== null) return;
    this._saveTimer = setTimeout(() => {
      this._saveTimer = null;
      this.save();
    }, 200);
  }

  _flushSave() {
    if (this._saveTimer !== null) {
      clearTimeout(this._saveTimer);
      this._saveTimer = null;
    }
    this.save();
  }

  save() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        preset: this.activePreset,
        values: this.values,
      }));
    } catch {}
  }

  load() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (parsed && parsed.preset && (PRESETS[parsed.preset] || parsed.preset === 'custom')) {
        this.activePreset = parsed.preset;
      }
      if (parsed && parsed.values) {
        for (const k of Object.keys(PRESETS.realistic)) {
          if (k === 'label') continue;
          if (parsed.values[k] !== undefined) {
            this.values[k] = _sanitizeValue(k, parsed.values[k]);
          }
        }
      }
    } catch {}
  }
}
