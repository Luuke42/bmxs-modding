/**
 * settings.js — Comprehensive Live Physics, Vehicle Customizer, Camera, Graphics & Audio Tuning
 * Modeled to exceed Skater XL (XXL Mod 3 + BabboSettings) and BMX Streets 2.0.
 * Zero per-frame allocations; persisted automatically to localStorage.
 */

const STORAGE_KEY = 'luuke42_play_settings_v2';

export const CUSTOMIZER_DEFAULTS = {
  // BMX 20"
  bmxFrameStyle: 'etrain_v2',   // 'etrain_v2' | 'etrain_v1' | 'streetpro' | 'wanderer' | 'classic'
  bmxFrameGeo: 'allround',      // 'street_short' | 'allround' | 'park_long' | 'tall_standover'
  bmxFrameFinish: 'metallic',   // 'matte' | 'satin' | 'metallic' | 'raw' | 'chrome'
  bmxPartsFinish: 'metallic',   // 'matte' | 'satin' | 'metallic' | 'chrome'
  bmxFrameColor: '#56d8c4',
  bmxBarStyle: '2pc_9',         // '2pc_9' | '4pc_95' | 'low_park'
  bmxBarHeight: '9.0',          // '7.5' | '8.5' | '9.0' | '9.75' | '10.5'
  bmxBarAngle: 0,               // -12 .. +12 deg (0 deg = parallel zur Gabel, nicht nach vorne geneigt!)
  bmxBarColor: '#1e2024',
  bmxForkColor: '#1e2024',
  bmxGripColor: '#141517',
  bmxPedalColor: '#1d1f23',     // Injection-molded Nylon composite plastic pedals
  bmxTireStyle: 'khe_blackwall',  // 'khe_tanwall' | 'khe_blackwall' | 'custom'
  bmxTireColor: '#1c1d21',
  bmxRimColor: '#16181c',
  bmxSeatStyle: 'pivotal_fat',  // 'pivotal_fat' | 'aitken_black' | 'aitken_brown' | 'custom'
  bmxSeatColor: '#1c1917',
  bmxSeatHeight: 0,             // -1 .. +16 cm along seat tube (0 = slammed default)
  bmxSeatAngle: 0,              // -18 .. +18 deg (0 = parallel to top tube, tilted back!)
  bmxPegs: 'four',              // 'four' | 'left' | 'right' | 'none'
  bmxPegColor: '#202226',
  bmxHubType: 'cassette',       // 'cassette' | 'freecoaster'
  bmxFrontTeeth: 25,            // 19 .. 30T front sprocket (default 25T)
  bmxRearTeeth: 9,              // 8 .. 13T rear hub driver (default 9T)
  bmxChainColor: '#c4cbd4',     // Adaptive Half-Link chain finish color
  bmxAccentColor: '#e6a82e',
  bmxCrankColor: '#e8edf4',

  // 24" Cruiser BMX
  bmx24FrameGeo: 'std',         // 'compact' | 'std' | 'long'
  bmx24FrameFinish: 'metallic', // 'matte' | 'satin' | 'metallic' | 'raw' | 'chrome'
  bmx24FrameColor: '#b84a2a',
  bmx24BarStyle: '2pc_cruiser', // '2pc_cruiser' | '4pc_cruiser'
  bmx24BarHeight: 'std',        // 'low' | 'std' | 'tall'
  bmx24BarAngle: 0,             // -12 .. +12 deg (0 deg = parallel zur Gabel)
  bmx24BarColor: '#e8edf4',
  bmx24ForkColor: '#e8edf4',
  bmx24GripColor: '#141517',
  bmx24PedalColor: '#1d1f23',
  bmx24TireStyle: 'tanwall',    // 'tanwall' | 'blackwall' | 'custom'
  bmx24TireColor: '#16171a',
  bmx24RimColor: '#16181c',
  bmx24SeatColor: '#1c1917',
  bmx24SeatHeight: 0,           // -1 .. +16 cm along seat tube
  bmx24SeatAngle: 0,            // -18 .. +18 deg (0 = parallel to top tube)
  bmx24FrontTeeth: 25,          // 19 .. 30T front sprocket
  bmx24RearTeeth: 9,            // 8 .. 13T rear hub driver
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

  // Rider (1.70m Street Rider, 1.60m Female Rider with Physics Hair, 1.74m Luuke, Clone Trooper)
  riderChar: 'street',          // 'street' | 'female' | 'luuke' | 'luuke_black' | 'clone'
  riderHeightCm: 170,           // 135 .. 200 cm (procedural IK adapts automatically to any height!)
  riderWeightKg: 70,            // 42 .. 115 kg (auto-synced to 70 / 54 / 92 on character switch!)
  riderHairColor: '#261d17',    // Physics hair tint (Female long hair & Street cap hairline)
  riderShirtColor: '#24262a',
  riderJeansColor: '#2d2d2b',
  riderShoeColor: '#1d1f23',
  riderCapColor: '#3a3830',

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
const SWATCH_PEDAL = ['#1d1f23', '#3b3f47', '#b8844c', '#5bc9a9', '#d62828', '#e6a82e'];
const SWATCH_TIRE  = ['#1c1d21', '#c29359', '#6b7280', '#e6dec8', '#c92a2a', '#46b89a'];
const SWATCH_RIM   = ['#16181c', '#e2e8f0', '#e6a82e', '#d62828', '#2563eb', '#5bc9a9'];
const SWATCH_SEAT  = ['#1c1917', '#6b4423', '#b5834b', '#7f1d1d', '#3f4f2f', '#e5e7eb'];
const SWATCH_CHAIN = ['#c4cbd4', '#1d1f24', '#d8a334', '#b86b3a', '#8c949e', '#5bc9a9'];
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
          { value: 'streetpro', label: 'Street Pro 20"' },
          { value: 'wanderer', label: 'Wanderer Street' },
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
        title: 'Metall-Finish (Rahmen & Teile)',
        partKey: 'bmxFrameFinish',
        partOptions: [
          { value: 'matte', label: 'Matt' },
          { value: 'satin', label: 'Satin' },
          { value: 'metallic', label: 'Metallic' },
          { value: 'raw', label: 'Raw Steel' },
          { value: 'chrome', label: 'Chrom' },
        ],
        subPartKey: 'bmxPartsFinish',
        subPartOptions: [
          { value: 'matte', label: 'Teile: Matt' },
          { value: 'satin', label: 'Teile: Satin' },
          { value: 'metallic', label: 'Teile: Metallic' },
          { value: 'chrome', label: 'Teile: Chrom' },
        ],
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
        title: 'Lenker-Neigung (0° = Gabel-Linie)',
        rangeKey: 'bmxBarAngle',
        min: -12,
        max: 12,
        step: 1,
        unit: '°',
      },
      {
        title: 'Gabel',
        colorKey: 'bmxForkColor',
        swatches: SWATCH_METAL,
      },
      {
        title: 'Gummigriffe (Kraton)',
        colorKey: 'bmxGripColor',
        swatches: SWATCH_GRIP,
      },
      {
        title: 'Plastik-Pedale (Nylon)',
        colorKey: 'bmxPedalColor',
        swatches: SWATCH_PEDAL,
      },
      {
        title: 'Gummireifen',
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
          { value: 'pivotal_fat', label: 'Fat Pivotal (Sculpted)' },
          { value: 'aitken_black', label: 'Aitken Black' },
          { value: 'aitken_brown', label: 'Aitken Brown' },
          { value: 'custom', label: 'Aitken Custom' },
        ],
        colorKey: 'bmxSeatColor',
        swatches: SWATCH_SEAT,
      },
      {
        title: 'Sattelhöhe',
        rangeKey: 'bmxSeatHeight',
        min: -1,
        max: 16,
        step: 0.5,
        unit: 'cm',
      },
      {
        title: 'Sattel-Neigung (0° = Oberrohr)',
        rangeKey: 'bmxSeatAngle',
        min: -18,
        max: 18,
        step: 1,
        unit: '°',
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
        title: 'Kettenblatt vorne (19–30T)',
        rangeKey: 'bmxFrontTeeth',
        min: 19,
        max: 30,
        step: 1,
        unit: 'T',
      },
      {
        title: 'Ritzel hinten (8–13T)',
        rangeKey: 'bmxRearTeeth',
        min: 8,
        max: 13,
        step: 1,
        unit: 'T',
      },
      {
        title: 'Half-Link Kette',
        colorKey: 'bmxChainColor',
        swatches: SWATCH_CHAIN,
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
        title: 'Metall-Finish',
        partKey: 'bmx24FrameFinish',
        partOptions: [
          { value: 'matte', label: 'Matt' },
          { value: 'satin', label: 'Satin' },
          { value: 'metallic', label: 'Metallic' },
          { value: 'raw', label: 'Raw Steel' },
          { value: 'chrome', label: 'Chrom' },
        ],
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
        title: 'Lenker-Neigung (0° = Gabel-Linie)',
        rangeKey: 'bmx24BarAngle',
        min: -12,
        max: 12,
        step: 1,
        unit: '°',
      },
      {
        title: 'Gabel',
        colorKey: 'bmx24ForkColor',
        swatches: SWATCH_METAL,
      },
      {
        title: 'Gummigriffe (Kraton)',
        colorKey: 'bmx24GripColor',
        swatches: SWATCH_GRIP,
      },
      {
        title: 'Plastik-Pedale (Nylon)',
        colorKey: 'bmx24PedalColor',
        swatches: SWATCH_PEDAL,
      },
      {
        title: 'Gummireifen',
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
        title: 'Sattelhöhe',
        rangeKey: 'bmx24SeatHeight',
        min: -1,
        max: 16,
        step: 0.5,
        unit: 'cm',
      },
      {
        title: 'Sattel-Neigung (0° = Oberrohr)',
        rangeKey: 'bmx24SeatAngle',
        min: -18,
        max: 18,
        step: 1,
        unit: '°',
      },
      {
        title: 'Kettenblatt vorne (19–30T)',
        rangeKey: 'bmx24FrontTeeth',
        min: 19,
        max: 30,
        step: 1,
        unit: 'T',
      },
      {
        title: 'Ritzel hinten (8–13T)',
        rangeKey: 'bmx24RearTeeth',
        min: 8,
        max: 13,
        step: 1,
        unit: 'T',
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
          { value: 'street', label: 'Street (1.70m)' },
          { value: 'female', label: 'Female (1.60m)' },
          { value: 'luuke', label: 'Luuke — TSG Weiß (1.74m)' },
          { value: 'luuke_black', label: 'Luuke — TSG Schwarz (1.74m)' },
          { value: 'chad', label: 'Chad (1.78m)' },
          { value: 'clone', label: 'Clone (1.78m)' },
        ],
      },
      {
        title: 'Körpergröße (Prozedural-IK)',
        rangeKey: 'riderHeightCm',
        min: 135,
        max: 200,
        step: 1,
        unit: 'cm',
      },
      {
        title: 'Körpergewicht (Physik)',
        rangeKey: 'riderWeightKg',
        min: 42,
        max: 115,
        step: 1,
        unit: 'kg',
      },
      {
        title: 'Haarfarbe (Female Physics Hair)',
        colorKey: 'riderHairColor',
        swatches: ['#6b4226', '#d4aa62', '#1c1816', '#a84426', '#3d2618', '#e6dec8'],
      },
      {
        title: 'T-Shirt (Cloth Physics)',
        colorKey: 'riderShirtColor',
        swatches: ['#3f4754', '#e4dfd5', '#1d2026', '#4c6154', '#7d2a30', '#48887b'],
      },
      {
        title: 'Baggy Jeans (Cloth Physics)',
        colorKey: 'riderJeansColor',
        swatches: ['#4a648c', '#2b313a', '#6886ad', '#485242', '#82735c', '#3c4557'],
      },
      {
        title: 'Skaterschuhe',
        colorKey: 'riderShoeColor',
        swatches: ['#1f2228', '#6e1f26', '#1f304d', '#264636', '#646b75', '#dfd8c8'],
      },
      {
        title: 'New Era Cap (Street)',
        colorKey: 'riderCapColor',
        swatches: ['#181b22', '#1b2944', '#a61d24', '#1f4531', '#44a88d', '#5b626e'],
      },
    ],
  },
];

export const RIDER_DEFAULT_WEIGHTS = {
  street: 70,
  female: 54,
  luuke: 72,
  luuke_black: 72,
  chad: 76,
  clone: 92,
};

export const RIDER_HEIGHTS_M = {
  street: 1.70,
  female: 1.60,
  luuke: 1.74,
  luuke_black: 1.74,
  chad: 1.78,
  clone: 1.78,
};

export function computeRiderMassKg(values = CUSTOMIZER_DEFAULTS) {
  const charId = (values && values.riderChar) || 'street';
  const fallback = RIDER_DEFAULT_WEIGHTS[charId] ?? 70;
  const raw = Number(values && values.riderWeightKg);
  if (!Number.isFinite(raw) || raw < 35) return fallback;
  return Math.max(42, Math.min(115, raw));
}

export function computeVehicleMassKg(mode = 'BMX', values = CUSTOMIZER_DEFAULTS) {
  const s = values || CUSTOMIZER_DEFAULTS;
  if (mode === 'BMX') {
    let m = 10.6;
    if (s.bmxFrameStyle === 'etrain_v1') m += 0.25;
    else if (s.bmxFrameStyle === 'streetpro') m -= 0.18;
    else if (s.bmxFrameStyle === 'wanderer') m += 0.16;
    else if (s.bmxFrameStyle === 'classic') m += 0.35;
    if (s.bmxFrameGeo === 'street_short') m -= 0.15;
    else if (s.bmxFrameGeo === 'park_long') m += 0.20;
    else if (s.bmxFrameGeo === 'tall_standover') m += 0.25;
    if (s.bmxBarStyle === '4pc_95') m += 0.28;
    else if (s.bmxBarStyle === 'low_park') m -= 0.12;
    const bh = Number(s.bmxBarHeight);
    if (Number.isFinite(bh)) m += (bh - 9.0) * 0.11;
    if (s.bmxPegs === 'four') m += 0.96;
    else if (s.bmxPegs === 'left' || s.bmxPegs === 'right') m += 0.48;
    if (s.bmxHubType === 'freecoaster') m += 0.18;
    return Math.round(m * 100) / 100;
  }
  if (mode === 'BMX24') {
    let m = 12.2;
    if (s.bmx24FrameGeo === 'compact') m -= 0.20;
    else if (s.bmx24FrameGeo === 'long') m += 0.35;
    if (s.bmx24BarStyle === '4pc_cruiser') m += 0.30;
    if (s.bmx24BarHeight === 'low') m -= 0.12;
    else if (s.bmx24BarHeight === 'tall') m += 0.18;
    if (s.bmx24Pegs === 'four') m += 1.04;
    else if (s.bmx24Pegs === 'left' || s.bmx24Pegs === 'right') m += 0.52;
    return Math.round(m * 100) / 100;
  }
  if (mode === 'MTB') {
    let m = s.mtbSuspType === 'fullsus' ? 14.9 : 12.6;
    if (s.mtbFrameGeo === 'dj') m -= 0.35;
    else if (s.mtbFrameGeo === 'freeride') m += 0.75;
    const trav = Number(s.mtbForkTravel);
    if (Number.isFinite(trav)) m += Math.max(0, trav - 0.10) * 14.0;
    if (s.mtbBarHeight === 'low') m -= 0.08;
    else if (s.mtbBarHeight === 'tall') m += 0.12;
    return Math.round(m * 100) / 100;
  }
  if (mode === 'FIXIE') {
    let m = 8.6;
    if (s.fixieFrameGeo === 'crit') m -= 0.25;
    else if (s.fixieFrameGeo === 'long') m += 0.30;
    if (s.fixieBarStyle === 'bullhorn') m += 0.08;
    if (s.fixieBarHeight === 'low') m -= 0.06;
    else if (s.fixieBarHeight === 'tall') m += 0.10;
    return Math.round(m * 100) / 100;
  }
  // SKATE
  let m = 2.65;
  if (s.skateDeckShape === '800') m -= 0.12;
  else if (s.skateDeckShape === '850') m += 0.18;
  else if (s.skateDeckShape === 'cruiser') m += 0.32;
  if (s.skateTruckStyle === 'low') m -= 0.14;
  else if (s.skateTruckStyle === 'wide') m += 0.18;
  if (s.skateWheelSize === '52') m -= 0.06;
  else if (s.skateWheelSize === '56') m += 0.09;
  return Math.round(m * 100) / 100;
}

const _CLAMP = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

export function computeMassMetrics(mode = 'BMX', values = CUSTOMIZER_DEFAULTS) {
  const s = values || CUSTOMIZER_DEFAULTS;
  const charId = s.riderChar || 'street';
  const riderMass = computeRiderMassKg(s);
  const riderHeight = RIDER_HEIGHTS_M[charId] || 1.70;
  const vehicleMass = computeVehicleMassKg(mode, s);
  const totalMass = riderMass + vehicleMass;

  // Reference baseline: 70 kg Street Rider (1.70 m) + nominal mode ride
  const refVeh = mode === 'SKATE' ? 2.65
    : (mode === 'FIXIE' ? 8.6 : (mode === 'MTB' ? 13.16 : (mode === 'BMX24' ? 13.24 : 11.56)));
  const refTotal = 70.0 + refVeh;
  const totalRatio = totalMass / refTotal;

  // 1) Acceleration: F/m with physiological strength scaling (m_rider^0.42 / m_total)
  const powerRatio = Math.pow(riderMass / 70.0, 0.42);
  const accelMult = _CLAMP(powerRatio / totalRatio, 0.78, 1.24);

  // 2) Rolling momentum retention: heavier total mass resists deceleration better on flats/transitions!
  const dragMult = _CLAMP(Math.pow(refTotal / totalMass, 0.38), 0.78, 1.22);
  const slopeGravMult = _CLAMP(Math.pow(totalRatio, 0.16), 0.92, 1.10);

  // 3) Hop / Ollie power-to-weight (lighter rider + lighter pegless/hollow ride pops crisper!)
  const hopMult = _CLAMP(Math.pow(powerRatio / totalRatio, 0.48), 0.88, 1.13);

  // 4) Body air spin inertia: I_body ~ m_rider * h^2 (compact 1.60m/54kg spins noticeably faster!)
  const refBodyI = 70.0 * 1.70 * 1.70;
  const curBodyI = riderMass * riderHeight * riderHeight;
  const bodySpinMult = _CLAMP(Math.pow(refBodyI / curBodyI, 0.36), 0.84, 1.20);

  // 5) Vehicle trick rotational inertia (pegless BMX whips/bars & light 8.0" skate flip faster!)
  const vehRatio = vehicleMass / refVeh;
  const vehTrickMult = _CLAMP(Math.pow(1.0 / vehRatio, 0.72), 0.78, 1.24);

  // 6) Suspension static sag & impact compression load
  const suspLoadMult = _CLAMP(totalMass / 83.0, 0.68, 1.38);

  // 7) Landing impact shock & camera/audio weight
  const impactMult = _CLAMP(Math.pow(totalRatio, 0.60), 0.76, 1.32);

  return {
    riderMass,
    riderHeight,
    vehicleMass,
    totalMass: Math.round(totalMass * 100) / 100,
    accelMult,
    dragMult,
    slopeGravMult,
    hopMult,
    bodySpinMult,
    vehTrickMult,
    suspLoadMult,
    impactMult,
  };
}

const _BASE_PHYSICS = {
  // Core Physics (Calibrated to live BMX Streets Bockenem measurements: ~690ms hop, ~240ms land recover)
  gravity: 17.2,
  bmxHopPower: 1.0,
  skatePopForce: 1.0,
  highPopMult: 1.24,
  flipSpeed: 1.04,
  scoopSpeed: 1.02,
  airSpinSpeed: 1.0,
  pumpPower: 1.14,
  pushPower: 1.0,
  maxSpeed: 14.5,
  rollingDrag: 1.0,
  // Realism & Assists (XXL Mod 3 / BMX Streets 2.0)
  manualCatchMode: 'semi',      // 'auto' | 'semi' | 'manual'
  spinAssistMode: 'smart',      // 'off' | 'smart' | 'auto180' | 'arcade'
  spinAssistStrength: 0.78,     // 0.0 .. 1.0 angular snap & completion strength (SpinLandAssistScale ~0.991)
  quarterSpinAssist: 'auto',    // 'auto' (Auto 180 Turn-In) | 'assist' (On Steer) | 'off'
  spinSnapIncrement: '180',     // '90' | '180' | '360'
  grindFriction: 1.0,           // 0.3 = waxed, 1.0 = street, 1.8 = crusty concrete
  grindMagnet: 0.78,            // ZEM snap radius multiplier
  transferAssist: 0.24,         // 0 = 100% pure physics, 1 = strong auto-transfer
  bailsEnabled: false,          // Default OFF: smooth uninterrupted riding; toggle ON in settings for realistic bails
  bailSensitivity: 0.65,        // 0 = off, 0.65 = realistic, 1.0 = hardcore (active when bailsEnabled = true)
  // Skate 3 Rust Engine Mode (SKATE3)
  skate3Difficulty: 'normal',   // 'easy' | 'normal' | 'hardcore'
  skate3CameraAngle: 'low',     // 'low' | 'high' (exact TU3 camera_shots!)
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
    gravity: 16.4,
    bmxHopPower: 1.04,
    highPopMult: 1.20,
    airSpinSpeed: 1.08,
    pumpPower: 1.22,
    pushPower: 1.04,
    maxSpeed: 15.2,
    rollingDrag: 0.94,
    grindFriction: 0.72,
    grindMagnet: 0.92,
    transferAssist: 0.42,
    spinAssistMode: 'auto180',
    spinAssistStrength: 0.80,
    quarterSpinAssist: 'auto',
    spinSnapIncrement: '180',
    bailSensitivity: 0.45,
    stickDeadzone: 0.10,
    steerSensitivity: 1.05,
    bmxHubType: 'freecoaster',
    camFovOffset: 0,
    camDistScale: 1.0,
    camHeightOffset: 0.0,
    camStiffness: 1.0,
    camAirTrack: 0.62,
    camImpactShake: 0.55,
    camFisheyeVignette: 0.0,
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
    spinAssistMode: 'off',
    spinAssistStrength: 0.0,
    quarterSpinAssist: 'off',
    spinSnapIncrement: '180',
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
    spinAssistMode: 'arcade',
    spinAssistStrength: 0.90,
    quarterSpinAssist: 'auto',
    spinSnapIncrement: '180',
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
      { key: 'spinAssistMode', label: 'Spin Assist Modus', type: 'select', options: [
        { value: 'off', label: 'Aus (100% Manuell)' },
        { value: 'smart', label: 'Smart Snap (Ausrichten bei Release)' },
        { value: 'auto180', label: 'Auto-Complete (180°/360° durchziehen)' },
        { value: 'arcade', label: 'Arcade Lock-In (Voll-Assist)' },
      ]},
      { key: 'spinAssistStrength', label: 'Spin Assist Stärke', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'quarterSpinAssist', label: 'Quarterpipe Spin Assist', type: 'select', options: [
        { value: 'auto', label: 'Auto 180° Turn-In (Quarter Air)' },
        { value: 'assist', label: 'Bei Lenken eindrehen (Fakie möglich)' },
        { value: 'off', label: 'Aus (Manuell)' },
      ]},
      { key: 'spinSnapIncrement', label: 'Spin Rastung (Winkel)', type: 'select', options: [
        { value: '180', label: '180° (180 / 360 / 540 / 720)' },
        { value: '360', label: '360° (nur vorwärts landen)' },
        { value: '90', label: '90° (Hips / Quarters / 270)' },
      ]},
      { key: 'grindFriction', label: 'Grind Friction (Wax ↔ Crust)', type: 'range', min: 0.25, max: 1.80, step: 0.05 },
      { key: 'grindMagnet', label: 'Grind Snap Magnet', type: 'range', min: 0.25, max: 1.35, step: 0.05 },
      { key: 'transferAssist', label: 'Ramp / Transfer Assist', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'bailsEnabled', label: 'Bails aktivieren (Stürze an/aus)', type: 'checkbox' },
      { key: 'bailSensitivity', label: 'Bail & Impact Realism', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'skate3Difficulty', label: 'Skate 3 Schwierigkeit', type: 'select', options: [
        { value: 'easy', label: 'Easy (Hoher Pop, Auto-Flips & Grind-Assist)' },
        { value: 'normal', label: 'Normal (Original Skate 3 Balance)' },
        { value: 'hardcore', label: 'Hardcore (Realistischer Pop, Manuelle Flips & Bails)' },
      ]},
      { key: 'skate3CameraAngle', label: 'Skate 3 Kamera-Winkel', type: 'select', options: [
        { value: 'low', label: 'Low Camera (Nah am Board — Skate 3 Classic)' },
        { value: 'high', label: 'High Camera (Übersicht — Skate 3 High)' },
      ]},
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
      { key: 'showHudTelemetry', label: 'Show Speed HUD', type: 'checkbox' },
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
    if (p.rangeKey && !_SCHEMA_BY_KEY.has(p.rangeKey)) {
      _SCHEMA_BY_KEY.set(p.rangeKey, { key: p.rangeKey, type: 'range', min: p.min, max: p.max, step: p.step || 1 });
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
    if (key === 'riderChar' && RIDER_DEFAULT_WEIGHTS[clean] !== undefined) {
      this.values.riderWeightKg = RIDER_DEFAULT_WEIGHTS[clean];
      if (RIDER_HEIGHTS_M[clean] !== undefined) {
        this.values.riderHeightCm = Math.round(RIDER_HEIGHTS_M[clean] * 100);
      }
    }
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
      for (const k of [p.partKey, p.subPartKey, p.colorKey, p.rangeKey]) {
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
