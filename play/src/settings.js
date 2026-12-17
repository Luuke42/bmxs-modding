/**
 * settings.js — Comprehensive Live Physics, Vehicle, Camera, Graphics & Audio Tuning
 * Modeled to exceed Skater XL (XXL Mod 3 + BabboSettings) and BMX Streets 2.0.
 * Zero per-frame allocations; persisted automatically to localStorage.
 */

const STORAGE_KEY = 'luuke42_play_settings_v2';

export const PRESETS = {
  realistic: {
    label: 'Realistic Pro (Default)',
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
    manualBalanceDiff: 0.65,      // 0 = locked/easy, 1 = true realistic pendulum
    grindBalanceDiff: 0.55,       // 0 = locked, 1 = realistic balance
    grindFriction: 1.0,           // 0.3 = waxed, 1.0 = street, 1.8 = crusty concrete
    grindMagnet: 0.62,            // snap radius multiplier
    transferAssist: 0.25,         // 0 = 100% pure physics, 1 = strong auto-transfer
    bailSensitivity: 0.65,        // 0 = off, 0.65 = realistic, 1.0 = hardcore
    // Controls
    stance: 'regular',            // 'regular' | 'goofy'
    stickDeadzone: 0.11,
    steerSensitivity: 1.0,
    // Vehicle Garage (BMX / MTB / Skate)
    bmxHubType: 'cassette',       // 'cassette' | 'freecoaster'
    bmxPegs: 'four',              // 'four' | 'left' | 'right' | 'none'
    bmxFrameColor: '#5bc9a9',     // Stolen Mint default
    mtbSuspType: 'hardtail',      // 'hardtail' | 'fullsus'
    mtbForkTravel: 0.14,          // 100..180mm (meters)
    mtbSpringStiffness: 1.0,      // 0.6..1.6
    mtbReboundDamping: 1.0,       // 0.5..1.6
    mtbFrameColor: '#d4451f',
    skateTruckTightness: 1.0,     // 0.5 = loose surfy, 1.5 = tight tech
    skateDeckColor: '#1f232c',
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
    showBalanceMeter: true,
    showFps: true,
    // Audio
    masterVol: 0.85,
    rollVol: 0.80,
    grindVol: 0.90,
    trickVol: 0.90,
    hubVol: 0.85,
  },
  bmxStreets2: {
    label: 'BMX Streets 2.0',
    gravity: 17.2,
    bmxHopPower: 1.06,
    skatePopForce: 1.0,
    highPopMult: 1.22,
    flipSpeed: 1.0,
    scoopSpeed: 1.0,
    airSpinSpeed: 1.08,
    pumpPower: 1.18,
    pushPower: 1.05,
    maxSpeed: 15.2,
    rollingDrag: 0.92,
    manualCatchMode: 'semi',
    manualBalanceDiff: 0.45,
    grindBalanceDiff: 0.35,
    grindFriction: 0.75,
    grindMagnet: 0.80,
    transferAssist: 0.45,
    bailSensitivity: 0.45,
    stance: 'regular',
    stickDeadzone: 0.10,
    steerSensitivity: 1.05,
    bmxHubType: 'freecoaster',
    bmxPegs: 'four',
    bmxFrameColor: '#5bc9a9',
    mtbSuspType: 'hardtail',
    mtbForkTravel: 0.14,
    mtbSpringStiffness: 1.0,
    mtbReboundDamping: 1.0,
    mtbFrameColor: '#d4451f',
    skateTruckTightness: 1.0,
    skateDeckColor: '#1f232c',
    camFovOffset: 4,
    camDistScale: 1.05,
    camHeightOffset: 0.08,
    camStiffness: 1.15,
    camAirTrack: 0.65,
    camImpactShake: 0.65,
    camFisheyeVignette: 0.30,
    camWallClipAvoid: true,
    shadowQuality: 'high',
    dprCap: 1.5,
    showHudTelemetry: true,
    showBalanceMeter: true,
    showFps: true,
    masterVol: 0.85,
    rollVol: 0.80,
    grindVol: 0.90,
    trickVol: 0.90,
    hubVol: 0.85,
  },
  skaterXlXxl: {
    label: 'Skater XL XXL (Sim)',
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
    manualBalanceDiff: 0.85,
    grindBalanceDiff: 0.75,
    grindFriction: 1.10,
    grindMagnet: 0.48,
    transferAssist: 0.08,
    bailSensitivity: 0.85,
    stance: 'regular',
    stickDeadzone: 0.09,
    steerSensitivity: 0.95,
    bmxHubType: 'cassette',
    bmxPegs: 'four',
    bmxFrameColor: '#5bc9a9',
    mtbSuspType: 'hardtail',
    mtbForkTravel: 0.14,
    mtbSpringStiffness: 1.0,
    mtbReboundDamping: 1.0,
    mtbFrameColor: '#d4451f',
    skateTruckTightness: 0.85,
    skateDeckColor: '#1f232c',
    camFovOffset: 8,
    camDistScale: 0.88,
    camHeightOffset: -0.15,
    camStiffness: 0.92,
    camAirTrack: 0.40,
    camImpactShake: 0.85,
    camFisheyeVignette: 0.72,
    camWallClipAvoid: true,
    shadowQuality: 'high',
    dprCap: 1.5,
    showHudTelemetry: true,
    showBalanceMeter: true,
    showFps: true,
    masterVol: 0.85,
    rollVol: 0.85,
    grindVol: 0.95,
    trickVol: 0.95,
    hubVol: 0.80,
  },
  mtbFreeride: {
    label: 'MTB Trail & Dirt',
    gravity: 17.8,
    bmxHopPower: 1.08,
    skatePopForce: 1.0,
    highPopMult: 1.24,
    flipSpeed: 1.0,
    scoopSpeed: 1.0,
    airSpinSpeed: 1.0,
    pumpPower: 1.25,
    pushPower: 1.15,
    maxSpeed: 17.5,
    rollingDrag: 0.88,
    manualCatchMode: 'semi',
    manualBalanceDiff: 0.55,
    grindBalanceDiff: 0.50,
    grindFriction: 1.0,
    grindMagnet: 0.55,
    transferAssist: 0.20,
    bailSensitivity: 0.55,
    stance: 'regular',
    stickDeadzone: 0.10,
    steerSensitivity: 1.0,
    bmxHubType: 'cassette',
    bmxPegs: 'none',
    bmxFrameColor: '#5bc9a9',
    mtbSuspType: 'fullsus',
    mtbForkTravel: 0.17,
    mtbSpringStiffness: 0.92,
    mtbReboundDamping: 1.10,
    mtbFrameColor: '#e85d1a',
    skateTruckTightness: 1.0,
    skateDeckColor: '#1f232c',
    camFovOffset: 6,
    camDistScale: 1.12,
    camHeightOffset: 0.15,
    camStiffness: 1.05,
    camAirTrack: 0.75,
    camImpactShake: 0.95,
    camFisheyeVignette: 0.25,
    camWallClipAvoid: true,
    shadowQuality: 'high',
    dprCap: 1.5,
    showHudTelemetry: true,
    showBalanceMeter: true,
    showFps: true,
    masterVol: 0.85,
    rollVol: 0.85,
    grindVol: 0.85,
    trickVol: 0.90,
    hubVol: 0.95,
  },
  arcadeFlow: {
    label: 'Arcade Flow',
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
    manualBalanceDiff: 0.15,
    grindBalanceDiff: 0.10,
    grindFriction: 0.45,
    grindMagnet: 1.10,
    transferAssist: 0.70,
    bailSensitivity: 0.0,
    stance: 'regular',
    stickDeadzone: 0.10,
    steerSensitivity: 1.12,
    bmxHubType: 'freecoaster',
    bmxPegs: 'four',
    bmxFrameColor: '#5bc9a9',
    mtbSuspType: 'fullsus',
    mtbForkTravel: 0.16,
    mtbSpringStiffness: 1.0,
    mtbReboundDamping: 1.0,
    mtbFrameColor: '#d4451f',
    skateTruckTightness: 1.0,
    skateDeckColor: '#1f232c',
    camFovOffset: 4,
    camDistScale: 1.05,
    camHeightOffset: 0.10,
    camStiffness: 1.20,
    camAirTrack: 0.75,
    camImpactShake: 0.55,
    camFisheyeVignette: 0.25,
    camWallClipAvoid: true,
    shadowQuality: 'high',
    dprCap: 1.5,
    showHudTelemetry: true,
    showBalanceMeter: true,
    showFps: true,
    masterVol: 0.85,
    rollVol: 0.75,
    grindVol: 0.90,
    trickVol: 0.90,
    hubVol: 0.85,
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
      { key: 'manualBalanceDiff', label: 'Manual Balance Difficulty', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'grindBalanceDiff', label: 'Grind Balance Difficulty', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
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
    group: 'Garage (BMX / MTB / Board)',
    items: [
      { key: 'bmxHubType', label: 'BMX Rear Hub', type: 'select', options: [
        { value: 'cassette', label: 'Cassette (Buzz + Fakie Pedal)' },
        { value: 'freecoaster', label: 'Freecoaster (Silent Fakie)' },
      ]},
      { key: 'bmxPegs', label: 'BMX Peg Setup', type: 'select', options: [
        { value: 'four', label: '4 Pegs (Street)' },
        { value: 'left', label: '2 Pegs (Left)' },
        { value: 'right', label: '2 Pegs (Right)' },
        { value: 'none', label: 'Pegless (Park/Trails)' },
      ]},
      { key: 'bmxFrameColor', label: 'BMX Frame Paint', type: 'color' },
      { key: 'mtbSuspType', label: 'MTB Suspension Frame', type: 'select', options: [
        { value: 'hardtail', label: 'Hardtail Dirt Jumper' },
        { value: 'fullsus', label: 'Full-Suspension Trail/Slopestyle' },
      ]},
      { key: 'mtbForkTravel', label: 'MTB Fork Travel (m)', type: 'range', min: 0.10, max: 0.18, step: 0.01 },
      { key: 'mtbSpringStiffness', label: 'MTB Suspension Spring', type: 'range', min: 0.60, max: 1.60, step: 0.05 },
      { key: 'mtbReboundDamping', label: 'MTB Rebound Damping', type: 'range', min: 0.50, max: 1.60, step: 0.05 },
      { key: 'mtbFrameColor', label: 'MTB Frame Paint', type: 'color' },
      { key: 'skateTruckTightness', label: 'Skate Truck Tightness', type: 'range', min: 0.50, max: 1.60, step: 0.05 },
      { key: 'skateDeckColor', label: 'Skate Deck Tint', type: 'color' },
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
      { key: 'showBalanceMeter', label: 'Show Balance Meter', type: 'checkbox' },
      { key: 'showFps', label: 'Show FPS Counter', type: 'checkbox' },
      { key: 'masterVol', label: 'Master Volume', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'rollVol', label: 'Tire / Wheel Roll Vol', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'grindVol', label: 'Grind & Coping Vol', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'trickVol', label: 'Pop / Catch / Impact Vol', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
      { key: 'hubVol', label: 'Cassette Hub Buzz Vol', type: 'range', min: 0.0, max: 1.0, step: 0.05 },
    ],
  },
];

const _SCHEMA_BY_KEY = new Map();
for (const grp of SETTINGS_SCHEMA) {
  for (const item of grp.items) _SCHEMA_BY_KEY.set(item.key, item);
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
    return (typeof rawVal === 'string' && /^#[0-9a-fA-F]{6}$/.test(rawVal)) ? rawVal : defVal;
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
    this.activePreset = 'custom';
    this._scheduleSave();
    this._emit(key, clean);
  }

  applyPreset(presetId) {
    const p = PRESETS[presetId];
    if (!p) return;
    this.activePreset = presetId;
    for (const k of Object.keys(PRESETS.realistic)) {
      if (k === 'label') continue;
      if (p[k] !== undefined) this.values[k] = _sanitizeValue(k, p[k]);
    }
    this._flushSave();
    this._emit('*', presetId);
  }

  resetDefaults() {
    this.applyPreset('realistic');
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
