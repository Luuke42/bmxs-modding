/**
 * play/src/skate3/difficulty.js
 * Direct port of Skate 3 Difficulty Profiles (crates/skate-game/src/difficulty.rs &
 * custom_difficulty.rs) and Retail Camera Angle Shots (docs/hails-additions/21-low-camera.md).
 */

export const SKATE3_DIFFICULTIES = {
  easy: {
    id: 0,
    key: 'easy',
    label: 'Easy',
    jumpMinHeight: 0.56,
    jumpManualMinHeight: 0.44,
    jumpMaxHeight: 1.02,
    grindLockDist: 0.88,
    standardGrindPopLow: 3.8,
    standardGrindPopHigh: 5.8,
    boardslidePopLow: 3.6,
    boardslidePopHigh: 5.5,
    tipslidePopLow: 3.5,
    tipslidePopHigh: 5.4,
    easyBodySpins: true,
    perfectBodyFlips: true,
    maxAutoBodySpinSpeed: 10.5,
    pumpEffectFactor: 1.35,
    pumpAbsorptionFactor: 0.75,
    speedWobbleOnset: 15.5,
    speedWobbleStrength: 0.08,
    manualCorrectiveForce: true,
    manualCorrectionThreshold: 0.45,
    forgivingSurface: true,
    bailOnBadLanding: false,
    badLandingScale: 0.65,
    maxPushSpeed: 9.6,
    pushLowDV: 2.35,
    pushHighDV: 1.15,
  },
  normal: {
    id: 1,
    key: 'normal',
    label: 'Normal',
    jumpMinHeight: 0.46,
    jumpManualMinHeight: 0.36,
    jumpMaxHeight: 0.86,
    grindLockDist: 0.62,
    standardGrindPopLow: 3.3,
    standardGrindPopHigh: 5.1,
    boardslidePopLow: 3.1,
    boardslidePopHigh: 4.8,
    tipslidePopLow: 3.0,
    tipslidePopHigh: 4.7,
    easyBodySpins: true,
    perfectBodyFlips: true,
    maxAutoBodySpinSpeed: 9.2,
    pumpEffectFactor: 1.15,
    pumpAbsorptionFactor: 0.90,
    speedWobbleOnset: 13.0,
    speedWobbleStrength: 0.16,
    manualCorrectiveForce: true,
    manualCorrectionThreshold: 0.60,
    forgivingSurface: true,
    bailOnBadLanding: false,
    badLandingScale: 1.0,
    maxPushSpeed: 8.8,
    pushLowDV: 2.10,
    pushHighDV: 0.95,
  },
  hardcore: {
    id: 2,
    key: 'hardcore',
    label: 'Hardcore',
    jumpMinHeight: 0.36,
    jumpManualMinHeight: 0.28,
    jumpMaxHeight: 0.68,
    grindLockDist: 0.36,
    standardGrindPopLow: 2.7,
    standardGrindPopHigh: 4.3,
    boardslidePopLow: 2.5,
    boardslidePopHigh: 4.0,
    tipslidePopLow: 2.5,
    tipslidePopHigh: 3.9,
    easyBodySpins: false,
    perfectBodyFlips: false,
    maxAutoBodySpinSpeed: 7.4,
    pumpEffectFactor: 0.95,
    pumpAbsorptionFactor: 1.05,
    speedWobbleOnset: 10.5,
    speedWobbleStrength: 0.30,
    manualCorrectiveForce: false,
    manualCorrectionThreshold: 0.90,
    forgivingSurface: false,
    bailOnBadLanding: true,
    badLandingScale: 1.35,
    maxPushSpeed: 8.2,
    pushLowDV: 1.85,
    pushHighDV: 0.80,
  },
};

export function getSkate3Difficulty(key = 'normal') {
  const k = String(key || 'normal').toLowerCase();
  return SKATE3_DIFFICULTIES[k] || SKATE3_DIFFICULTIES.normal;
}

/**
 * Exact Skate 3 Retail Camera Shot Parameters from docs/hails-additions/21-low-camera.md:
 *   Low:  closer (1.5–2.5 m), low elevation (-5°..+7°), upward framing pitch (-2°..-10°), board offset 0.6–0.9 m
 *   High: wider  (2.25–4.4 m), elevated (17°..30°), slight downward framing pitch (0°..+5°), board offset 1.0 m
 */
export const SKATE3_CAMERA_SHOTS = {
  low: {
    chaseSlow:   { dist: 1.85, elevDeg: 7,   pitchDeg: -4,  boardOffset: 0.85, fov: 62 },
    chaseFast:   { dist: 2.50, elevDeg: 5,   pitchDeg: -2,  boardOffset: 0.90, fov: 68 },
    grind:       { dist: 1.65, elevDeg: 7,   pitchDeg: -8,  boardOffset: 0.65, fov: 64 },
    manual:      { dist: 1.55, elevDeg: 3,   pitchDeg: -6,  boardOffset: 0.72, fov: 62 },
    air:         { dist: 2.45, elevDeg: 6,   pitchDeg: -5,  boardOffset: 0.85, fov: 66 },
  },
  high: {
    chaseSlow:   { dist: 3.05, elevDeg: 26,  pitchDeg: 3,   boardOffset: 1.00, fov: 58 },
    chaseFast:   { dist: 4.10, elevDeg: 24,  pitchDeg: 5,   boardOffset: 1.00, fov: 64 },
    grind:       { dist: 2.90, elevDeg: 17,  pitchDeg: 5,   boardOffset: 1.00, fov: 60 },
    manual:      { dist: 2.35, elevDeg: 19,  pitchDeg: 0,   boardOffset: 1.00, fov: 58 },
    air:         { dist: 3.60, elevDeg: 22,  pitchDeg: 4,   boardOffset: 1.00, fov: 62 },
  },
};
