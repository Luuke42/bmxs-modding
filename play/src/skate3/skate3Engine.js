/**
 * play/src/skate3/skate3Engine.js
 * Complete Skate 3 Rust Engine Physics & Action State Machine (SKATE3 Mode).
 * Directly ports core dynamics from github.com/SK8-ENGINE/skate-3-rust-engine:
 *   - riding/speed_model.rs, push.rs, steering.rs, braking.rs, speed_wobble.rs, pumping/controller.rs
 *   - physics/manual/controller.rs, grind_contact/families.rs, grind_contact/balance.rs, grind_forces/{slide,launch}.rs
 *   - air/body_spin.rs, air/body_flip.rs, air/trajectory/launch.rs
 *   - animation/crouching.rs, animation/air_leg_extension.rs, animation/landing_quality.rs
 *   - input/gesture.rs (Flick-It PAT recognizer), scoring.rs & scoring_runtime/display.rs
 *
 * Writes directly onto the host Skate3Physics instance so Three.js CloneSkaterRig,
 * SkateAudio, SpatialCollider, Session Marker, Customizer, and Off-Board Walk/Drone
 * work seamlessly with all existing parks, skateboards, and characters.
 */
import * as THREE from 'three';
import {
  PointGraph,
  produceRidingIntentions,
  produceManualIntentions,
  produceAnticipationIntentions,
  produceTrickIntentions,
  BodyFlipSignal,
  PowerSlideController,
} from './inputCore.js';
import { Skate3GestureInput, mapGestureToTrick } from './flickIt.js';
import { getSkate3Difficulty } from './difficulty.js';
import {
  Skate3ScoringSession,
  gestureToCatalogId,
  composeSkate3Display,
} from './scoring.js';

const FIXED_DT = 1 / 120;
const GRAVITY = 15.8; // Authentic Skate 3 gravity (slightly floatier & punchier than Skater XL!)
const QUARTER_MAX_NY = Math.SQRT1_2; // cos(45 deg)

const _up = new THREE.Vector3(0, 1, 0);
const _fwd = new THREE.Vector3();
const _right = new THREE.Vector3();
const _tmp = new THREE.Vector3();
const _tmp2 = new THREE.Vector3();
const _prevPos = new THREE.Vector3();
const _prevN = new THREE.Vector3();

function wrapPi(a) {
  return Math.atan2(Math.sin(a), Math.cos(a));
}
function clamp(v, lo, hi) {
  return v < lo ? lo : (v > hi ? hi : v);
}

// Steering & SpeedModel PointGraphs calibrated to TU3 Skate 3 feel
const STEER_SPEED_GRAPH = new PointGraph([0.0, 0.2, 0.55, 1.0], [1.0, 0.88, 0.62, 0.36]);
const STEER_INPUT_GRAPH = new PointGraph([0.0, 0.25, 0.6, 1.0], [0.0, 0.28, 0.68, 1.0]);
const SURFACE_FRICTION = new PointGraph([0, 2, 6, 12, 20], [0.55, 0.34, 0.26, 0.34, 0.55]);
const MANUAL_FRICTION = new PointGraph([0, 3, 8, 15], [0.42, 0.28, 0.22, 0.32]);

/** Board kinematics profile for each Skate 3 Flick-It flip/shuv trick */
const TRICK_KINEMATICS = {
  Ollie:             { flip: 0,    shuv: 0,  tumble: 0.00, nollie: false, popBonus: 1.00 },
  Nollie:            { flip: 0,    shuv: 0,  tumble: 0.00, nollie: true,  popBonus: 0.98 },
  Kickflip:          { flip: 1,    shuv: 0,  tumble: 0.00, nollie: false, popBonus: 1.00 },
  Heelflip:          { flip: -1,   shuv: 0,  tumble: 0.00, nollie: false, popBonus: 1.00 },
  PopShuvit:         { flip: 0,    shuv: 1,  tumble: 0.00, nollie: false, popBonus: 0.98 },
  FSPopShuvit:       { flip: 0,    shuv: -1, tumble: 0.00, nollie: false, popBonus: 0.98 },
  '360PopShuvit':    { flip: 0,    shuv: 2,  tumble: 0.00, nollie: false, popBonus: 1.02 },
  FS360PopShuvit:    { flip: 0,    shuv: -2, tumble: 0.00, nollie: false, popBonus: 1.02 },
  VarialKickflip:    { flip: 1,    shuv: 1,  tumble: 0.08, nollie: false, popBonus: 1.01 },
  VarialHeelflip:    { flip: -1,   shuv: -1, tumble: 0.08, nollie: false, popBonus: 1.01 },
  Hardflip:          { flip: 1,    shuv: -1, tumble: 0.52, nollie: false, popBonus: 1.03 },
  InwardHeelflip:    { flip: -1,   shuv: 1,  tumble: 0.52, nollie: false, popBonus: 1.03 },
  '360Flip':         { flip: 1,    shuv: 2,  tumble: 0.24, nollie: false, popBonus: 1.05 },
  Laserflip:         { flip: -1,   shuv: -2, tumble: 0.24, nollie: false, popBonus: 1.05 },
  '360Hardflip':     { flip: 1,    shuv: -2, tumble: 0.58, nollie: false, popBonus: 1.06 },
  '360InwardHeelflip':{ flip: -1,  shuv: 2,  tumble: 0.58, nollie: false, popBonus: 1.06 },
  N_Kickflip:        { flip: 1,    shuv: 0,  tumble: 0.00, nollie: true,  popBonus: 0.98 },
  N_Heelflip:        { flip: -1,   shuv: 0,  tumble: 0.00, nollie: true,  popBonus: 0.98 },
  N_PopShuvit:       { flip: 0,    shuv: 1,  tumble: 0.00, nollie: true,  popBonus: 0.97 },
  N_FSPopShuvit:     { flip: 0,    shuv: -1, tumble: 0.00, nollie: true,  popBonus: 0.97 },
  N_360PopShuvit:    { flip: 0,    shuv: 2,  tumble: 0.00, nollie: true,  popBonus: 1.00 },
  N_FS360PopShuvit:  { flip: 0,    shuv: -2, tumble: 0.00, nollie: true,  popBonus: 1.00 },
  N_VarialKickflip:  { flip: 1,    shuv: 1,  tumble: 0.08, nollie: true,  popBonus: 0.99 },
  N_VarialHeelflip:  { flip: -1,   shuv: -1, tumble: 0.08, nollie: true,  popBonus: 0.99 },
  N_Hardflip:        { flip: 1,    shuv: -1, tumble: 0.50, nollie: true,  popBonus: 1.01 },
  N_InwardHeelflip:  { flip: -1,   shuv: 1,  tumble: 0.50, nollie: true,  popBonus: 1.01 },
  N_360Flip:         { flip: 1,    shuv: 2,  tumble: 0.24, nollie: true,  popBonus: 1.03 },
  N_Laserflip:       { flip: -1,   shuv: -2, tumble: 0.24, nollie: true,  popBonus: 1.03 },
  N_360Hardflip:     { flip: 1,    shuv: -2, tumble: 0.56, nollie: true,  popBonus: 1.04 },
  N_360InwardHeelflip:{ flip: -1,  shuv: 2,  tumble: 0.56, nollie: true,  popBonus: 1.04 },
};

/** Exact TU3 BodySpin controller (air/body_spin.rs) with 30-frame derivative ring buffer */
class Skate3BodySpin {
  constructor() {
    this.history = new Float32Array(30);
    this.histIdx = 0;
    this.prevInput = 0;
    this.smoothInput = 0;
    this.peakDeriv = 0;
    this.speed = 0;
    this.airTime = 0;
  }
  reset() {
    this.history.fill(0);
    this.histIdx = 0;
    this.prevInput = 0;
    this.smoothInput = 0;
    this.peakDeriv = 0;
    this.speed = 0;
    this.airTime = 0;
  }
  updateGround(input) {
    const delta = input - this.prevInput;
    const deriv = delta * 1.5;
    this.prevInput = input;
    const filtered = (deriv * input > 0.1) ? clamp(deriv, -1, 1) : 0;
    this.history[this.histIdx] = filtered;
    this.histIdx = (this.histIdx + 1) % 30;
    this.airTime = 0;
    this.speed = 0;
    this.smoothInput = this.smoothInput * 0.8 + input * 0.2;
  }
  updateAir(input, easySpins, maxSpinSpeed, dt) {
    if (this.airTime === 0) {
      // Scan 29 prior frames for pre-windup peak derivative (82D8C2D8)
      let peak = 0;
      for (let k = 1; k < 30; k++) {
        const idx = (this.histIdx + 30 - k) % 30;
        const decay = Math.max(0.25, 1 - k * 0.025);
        const cand = this.history[idx] * decay;
        if (Math.abs(cand) > Math.abs(peak)) peak = cand;
      }
      this.peakDeriv = peak;
    }
    const delta = input - this.prevInput;
    const deriv = delta * 1.5;
    this.prevInput = input;
    const filtered = (deriv * input > 0.1) ? clamp(deriv, -1, 1) : 0;
    if (Math.abs(filtered) > Math.abs(this.peakDeriv)) this.peakDeriv = filtered;

    this.airTime += dt;
    if (Math.abs(input) < 0.08) {
      this.smoothInput *= Math.pow(0.92, dt * 60);
    } else {
      this.smoothInput = this.smoothInput * 0.8 + input * 0.2;
    }

    const baseRate = easySpins ? Math.min(maxSpinSpeed, 7.0) : Math.min(maxSpinSpeed, 5.6);
    const windupBoost = 1.0 + Math.abs(this.peakDeriv) * (easySpins ? 0.32 : 0.22);
    // Notice sign: LS Right (+1) spins Clockwise (-yaw in Three.js Y-up), LS Left (-1) spins CCW (+yaw)
    const targetSpeed = -this.smoothInput * baseRate * windupBoost;
    const accel = (easySpins ? 24.0 : 16.0) * dt;
    const diff = clamp(targetSpeed - this.speed, -accel, accel);
    this.speed += diff;
    return this.speed;
  }
}

export class Skate3RustEngine {
  /** @param {import('../skatePhysics.js').Skate3Physics} host */
  constructor(host) {
    this.host = host;
    this.gestures = new Skate3GestureInput();
    this.scoring = new Skate3ScoringSession();
    this.bodySpin = new Skate3BodySpin();
    this.bodyFlipSignal = new BodyFlipSignal(0.35, 0.78);
    this.powerslide = new PowerSlideController();

    this.prevPad = { a: false, x: false, b: false, rb: false, lt: 0, rt: 0, lx: 0, ly: 0, rx: 0, ry: 0 };
    this.aHeldTime = 0;
    this.xHeldTime = 0;

    // Riding / SpeedModel / Steering / Wobble / Pumping states
    this.targetSpeed = 0;
    this.dampedTurn = 0;
    this.pushSteerScalar = 1.0;
    this.deckTilt = 0;
    this.truckActTime = 0;
    this.wobblePhase = 0;
    this.wobbleTime = 0;
    this.crouchFraction = 0;
    this.crouchVel = 0;
    this.pumpTimer = 0;
    this.prevGroundNormal = new THREE.Vector3(0, 1, 0);

    // Manual PID controller state (physics/manual/controller.rs)
    this.manualElapsed = 0;
    this.manualAngle = 0;
    this.manualFilteredErr = 0;
    this.manualAngCorr = 0;
    this.manualHoldTimer = 0;
    this.manualNoiseTime = 0;

    // Air / Trick / Flip / Grab / BodyFlip / Special states
    this.activeTrickRaw = '';
    this.activeCatalogId = '';
    this.flipCount = 1;
    this.flipProgress = 0;
    this.shuvProgress = 0;
    this.flipSign = 0;
    this.shuvSign = 0;
    this.targetFlips = 0;
    this.targetShuvs = 0;
    this.tumbleStrength = 0;
    this.isNollieTrick = false;
    this.trickSpinAccum = 0;
    this.airSpinStartYaw = 0;
    this.airLaunchFakie = false;
    this.airLaunchSwitch = false;
    this.lateFlipUsed = false;
    this.underflipUsed = false;
    this.fingerflipUsed = false;
    this.fingerflipTimer = 0;
    this.darkCatchActive = false;

    // Body Flip (air/body_flip.rs)
    this.bodyFlipActive = false;
    this.bodyFlipDir = 0; // +1 = Frontflip, -1 = Backflip
    this.bodyFlipAngle = 0;
    this.bodyFlipSpeed = 0;
    this.bodyFlipCount = 0;

    // Special Tricks: Hippy Jump, Footplant/Boneless/No-Comply, Handplant, Coffin, Grabs
    this.hippyActive = false;
    this.hippyY = 0;
    this.hippyVy = 0;
    this.hippyYaw = 0;
    this.hippyCooldown = 0;

    this.footplantTimer = 0;
    this.footplantSide = 0;
    this.footplantType = '';

    this.handplantActive = false;
    this.handplantTimer = 0;
    this.handplantSide = 1;
    this.handplantPoint = new THREE.Vector3();
    this.handplantNormal = new THREE.Vector3(0, 1, 0);
    this.handplantEntrySpeed = 0;

    this.coffinActive = false;
    this.noFootActive = false;
    this.oneFootSide = 0; // 0=none, 1=front, -1=back
    this.airwalkActive = false;
    this.christAirActive = false;
    this.supermanActive = false;
    this.grabCatalogId = '';
    this.grabName = '';
    this.grabTweakX = 0;
    this.grabTweakY = 0;

    // Grind state (families.rs, balance.rs, launch.rs)
    this.grindSpline = null;
    this.grindT = 0;
    this.grindSign = 1;
    this.grindSpeed = 0;
    this.grindFamily = '50-50';
    this.grindCatalogId = 'fs_50_50';
    this.grindExitLeanDeg = 0;
    this.grindElapsed = 0;
    this.grindCooldown = 0;
    this.grindEnergy = 1.0;
    this.grindLockYawOffset = 0;
    this.grindLockPitch = 0;
    this.grindLockRoll = 0;
    this.grindSide = 1; // +1 = FS, -1 = BS
    this.grindGrabActive = false;

    // Air leg extension (animation/air_leg_extension.rs)
    this.airLegExt = 0;
    this.pushCooldown = 0;
    this.revertTimer = 0;
    this.revertDir = 0;
    this.simAccum = 0;
    this.simTime = 0;
    this.noGroundFrames = 0;
    this.crouchJumpCharge = 0;
    this.lastAnticNollie = false;
    this.lastAnticActive = false;
    this._audioOpts = { slipAmt: 0 };

    // Push telemetry into host
    this._syncPoseFields();
  }

  reset() {
    this.gestures.reset();
    this.scoring.resetAll();
    this.bodySpin.reset();
    this.bodyFlipSignal.reset();
    this.powerslide.reset();
    this.targetSpeed = 0;
    this.dampedTurn = 0;
    this.deckTilt = 0;
    this.wobblePhase = 0;
    this.wobbleTime = 0;
    this.crouchFraction = 0;
    this.manualElapsed = 0;
    this.manualHoldTimer = 0;
    this.activeTrickRaw = '';
    this.activeCatalogId = '';
    this.bodyFlipActive = false;
    this.bodyFlipAngle = 0;
    this.bodyFlipSpeed = 0;
    this.bodyFlipCount = 0;
    this.bodyFlipSignal.takeoffTime = 0;
    this.hippyActive = false;
    this.hippyY = 0;
    this.hippyVy = 0;
    this.hippyYaw = 0;
    this.footplantTimer = 0;
    this.handplantActive = false;
    this.coffinActive = false;
    this.noFootActive = false;
    this.oneFootSide = 0;
    this.airwalkActive = false;
    this.christAirActive = false;
    this.supermanActive = false;
    this.darkCatchActive = false;
    this.fingerflipTimer = 0;
    this.grindSpline = null;
    this.grindCooldown = 0;
    this.grindEnergy = 1.0;
    this.revertTimer = 0;
    this.simAccum = 0;
    this._syncPoseFields();
  }

  _diff() {
    const s = this.host.settings || {};
    return getSkate3Difficulty(s.skate3Difficulty || 'normal');
  }

  _isMirrored() {
    // Regular (footSign > 0) = mirrored false; Goofy or Switch-Regular (footSign < 0) = mirrored true
    return this.host.getFootSign() < 0;
  }

  /** Build normalized Skate 3 Xbox/PlayStation pad struct from main.js unified input */
  _extractPad(input) {
    // Support BOTH gamepad AND keyboard/touch seamlessly!
    const hasGp = Boolean(input.hasGamepad);
    const lx = hasGp ? input.lsX : input.steer;
    const ly = hasGp ? input.lsY : input.pitch;
    const rx = hasGp ? input.rsX : input.flickX;
    const ry = hasGp ? input.rsY : input.flickY;
    const lt = hasGp ? input.l2Val : (input.grabLeft ? 1 : input.l2Val);
    const rt = hasGp ? input.r2Val : (input.grabRight ? 1 : input.r2Val);
    return {
      lx: clamp(lx, -1, 1),
      ly: clamp(ly, -1, 1),
      rx: clamp(rx, -1, 1),
      ry: clamp(ry, -1, 1),
      lt: clamp(lt, 0, 1),
      rt: clamp(rt, 0, 1),
      a: Boolean(input.push),       // A / Cross / W / Shift = Regular Push (or One-Foot Right in air)
      x: Boolean(input.mongoPush),  // X / Square / N = Mongo Push (or One-Foot Left in air)
      b: Boolean(input.brake),      // B / Circle / S = Brake / No-Foot Air / Christ Air (with grab)
      rb: Boolean(input.r1),        // RB / R1 / E = DarkCatch / Handplant / Grab World
      lb: Boolean(input.l1),        // LB / L1
      hippyJump: Boolean(input.s3HippyJump),
      quickPop: Boolean(input.quickPop),
      directTrick: input.directTrick || '',
      crouchBtn: Boolean(input.crouch),
      manualBtn: Boolean(input.manual),
      aHeldTime: this.aHeldTime,
      xHeldTime: this.xHeldTime,
    };
  }

  /** Main per-frame entry called by Skate3Physics.update when mode === 'SKATE3' */
  update(dt, input, collider) {
    const h = this.host;
    const frameDt = Math.min(dt, 0.05);
    const pad = this._extractPad(input);
    const diff = this._diff();

    // Update held timers for A/X push buttons (matching DerivedControllerInput 825992D8)
    this.aHeldTime = pad.a ? (this.aHeldTime + frameDt) : 0;
    this.xHeldTime = pad.x ? (this.xHeldTime + frameDt) : 0;
    pad.aHeldTime = this.aHeldTime;
    pad.xHeldTime = this.xHeldTime;

    // 1. Run 60Hz Flick-It Gesture Recognizer (gesture.rs & gesture_input.rs)
    const grabbingNow = pad.lt > 0.12 || pad.rt > 0.12;
    const pushingNow = pad.a || pad.x;
    const gest = this.gestures.step(
      frameDt,
      pad.lx, pad.ly,
      pad.rx, pad.ry,
      diff.id,
      h.state,
      grabbingNow,
      pushingNow
    );

    // Latch frame-scoped events across fixed substeps
    let pendingGroundGest = gest.groundEvent;
    let pendingAirGest = gest.airEvent;
    let pendingFingerGest = gest.fingerEvent;
    let pendingLeftGest = gest.leftEvent;
    const holdPattern = gest.holdPattern;

    // Keyboard quick-pop (Space release) -> Ollie or Nollie if holding W/Up
    if (pad.quickPop && (h.state === 'GROUND' || h.state === 'MANUAL' || h.state === 'GRIND')) {
      const quickName = pad.ly > 0.5 && h.state !== 'MANUAL' ? 'Nollie' : 'Ollie';
      pendingGroundGest = { name: quickName, strength: clamp(0.45 + this.crouchJumpCharge * 0.55, 0.45, 1.0) };
    }
    // Keyboard 1-4 direct Skate 3 tricks (also works for quick testing!)
    if (pad.directTrick && (h.state === 'GROUND' || h.state === 'MANUAL' || h.state === 'GRIND')) {
      const mapDirect = {
        KICKFLIP: 'Kickflip',
        HEELFLIP: 'Heelflip',
        SHUVIT: 'PopShuvit',
        TREFLIP: '360Flip',
        HARDFLIP: 'Hardflip',
        LASERFLIP: 'Laserflip',
        INWARD: 'InwardHeelflip',
      };
      const mapped = mapDirect[pad.directTrick] || 'Kickflip';
      pendingGroundGest = { name: mapped, strength: 0.92 };
    }

    // Clear one-frame landing impulses on host
    h.landImpulse = 0;
    h.landSpinImpulse = 0;
    h.landLatImpulse = 0;
    h.landFwdImpulse = 0;

    // Fixed 120Hz physics substeps
    this.simAccum = Math.min(this.simAccum + frameDt, FIXED_DT * 6);
    while (this.simAccum >= FIXED_DT) {
      this.simAccum -= FIXED_DT;
      this.simTime += FIXED_DT;
      this._stepFixed(
        FIXED_DT,
        pad,
        diff,
        collider,
        pendingGroundGest,
        pendingAirGest,
        pendingFingerGest,
        pendingLeftGest,
        holdPattern
      );
      pendingGroundGest = null;
      pendingAirGest = null;
      pendingFingerGest = null;
      pendingLeftGest = null;
    }

    // Store prevPad for rising-edge intents next frame
    this.prevPad.a = pad.a;
    this.prevPad.x = pad.x;
    this.prevPad.b = pad.b;
    this.prevPad.rb = pad.rb;
    this.prevPad.lt = pad.lt;
    this.prevPad.rt = pad.rt;
    this.prevPad.lx = pad.lx;
    this.prevPad.ly = pad.ly;
    this.prevPad.rx = pad.rx;
    this.prevPad.ry = pad.ry;

    // Tick audio & banner timers
    if (h.bannerTimer > 0) h.bannerTimer = Math.max(0, h.bannerTimer - frameDt);
    this._updateAudio(frameDt);
    this._syncPoseFields();
  }

  _stepFixed(dt, pad, diff, collider, groundGest, airGest, fingerGest, leftGest, holdPattern) {
    const h = this.host;
    const riding = produceRidingIntentions(pad, this.prevPad, 0, { automaticPushEnabled: false });
    const manualInt = produceManualIntentions(pad.rx, pad.ry, 0);
    const antic = produceAnticipationIntentions(pad.rx, pad.ry);
    const trickInt = produceTrickIntentions(pad, this.prevPad);

    if (this.grindCooldown > 0) this.grindCooldown = Math.max(0, this.grindCooldown - dt);
    if (this.pushCooldown > 0) this.pushCooldown = Math.max(0, this.pushCooldown - dt);
    if (this.hippyCooldown > 0) this.hippyCooldown = Math.max(0, this.hippyCooldown - dt);
    if (this.footplantTimer > 0) this.footplantTimer = Math.max(0, this.footplantTimer - dt);
    if (this.fingerflipTimer > 0) this.fingerflipTimer = Math.max(0, this.fingerflipTimer - dt);
    if (h.bailTimer > 0) h.bailTimer = Math.max(0, h.bailTimer - dt);

    // Body-flip signal window (runs every tick, input/body_flip_signal.rs)
    const canFlipTime = h.state === 'AIR' && (h.airTime < 0.72 || h.vel.y > -1.5);
    const frontReq = (leftGest && leftGest.name === 'FrontFlip') || ((trickInt.leftAirGrab || trickInt.rightAirGrab) && pad.ly > 0.75 && canFlipTime);
    const backReq = (leftGest && leftGest.name === 'BackFlip') || ((trickInt.leftAirGrab || trickInt.rightAirGrab) && pad.ly < -0.75 && canFlipTime);
    const flipSig = this.bodyFlipSignal.update(frontReq, backReq, h.state === 'AIR', dt);
    if (flipSig >= 0 && !this.bodyFlipActive && h.state === 'AIR') {
      this.bodyFlipActive = true;
      this.bodyFlipDir = flipSig === 0 ? 1 : -1; // +1 Frontflip, -1 Backflip
      this.bodyFlipSpeed = this.bodyFlipDir * (diff.perfectBodyFlips ? 7.6 : 6.4);
      const flipName = flipSig === 0 ? 'Frontflip' : 'Backflip';
      h.showBanner(this.christAirActive ? 'MIRACLE WHIP' : flipName.toUpperCase());
    }

    // Track crouch charge when holding anticipation stick or Space
    const anticHold = antic.active && antic.mag > 0.52 && (Math.abs(antic.angle) < 0.85 || Math.abs(antic.angle) > 2.25);
    if (h.state === 'GROUND' || h.state === 'MANUAL') {
      if (anticHold || pad.crouchBtn) {
        this.crouchJumpCharge = Math.min(1.0, this.crouchJumpCharge + dt * 2.4);
        this.lastAnticActive = true;
        this.lastAnticNollie = anticHold ? (Math.abs(antic.angle) > 2.25) : (pad.ly > 0.5);
      } else {
        this.crouchJumpCharge = Math.max(0, this.crouchJumpCharge - dt * 3.8);
        if (this.crouchJumpCharge < 0.05) this.lastAnticActive = false;
      }
    } else {
      this.crouchJumpCharge = 0;
    }

    // Dispatch by state
    if (this.handplantActive) {
      this._stepHandplant(dt, pad, trickInt, diff);
    } else if (h.state === 'GRIND') {
      this._stepGrind(dt, pad, riding, trickInt, diff, collider, groundGest);
    } else if (h.state === 'AIR') {
      this._stepAir(dt, pad, riding, trickInt, diff, collider, airGest, fingerGest, holdPattern);
    } else {
      this._stepGroundOrManual(dt, pad, riding, manualInt, antic, trickInt, diff, collider, groundGest, leftGest);
    }

    // Advance scoring timers (Session::settle_line)
    const collectorActive = h.state === 'AIR' || h.state === 'GRIND' || h.state === 'MANUAL'
      || this.powerslide.active || this.handplantActive || this.hippyActive || this.coffinActive;
    this.scoring.tick(dt, collectorActive);

    // Sync comboTricks array & banner info on host for unified HUD
    h.comboTricks = this.scoring.sequenceTricks.length > 0
      ? this.scoring.sequenceTricks
      : this.scoring.lineTricks;

    // Spin skateboard urethane wheels smoothly from forward ground speed
    const wheelRate = (h.state === 'GROUND' || h.state === 'MANUAL') ? (h.signedSpeed / 0.027) : (h.signedSpeed / 0.027) * 0.4;
    h.frontWheelOmega = wheelRate;
    h.rearWheelOmega = wheelRate;
    h.frontWheelAngle += wheelRate * dt;
    h.rearWheelAngle += wheelRate * dt;

    // Smooth visual basis (smoothNormal & smoothRideFwd)
    const nRate = h.state === 'AIR' ? 4.5 : 14.0;
    h.smoothNormal.lerp(h.groundNormal, Math.min(1, nRate * dt)).normalize();
    _fwd.set(Math.sin(h.yaw), 0, Math.cos(h.yaw));
    _fwd.addScaledVector(h.smoothNormal, -_fwd.dot(h.smoothNormal));
    if (_fwd.lengthSq() > 1e-6) {
      _fwd.normalize();
      h.smoothRideFwd.lerp(_fwd, Math.min(1, 18.0 * dt)).normalize();
    }

    // Keep skater inside valid park bounds (never fall into void)
    if (h.pos.y < -15) {
      h.gotoSessionMarker();
      this.reset();
    }
  }

  _stepGroundOrManual(dt, pad, riding, manualInt, antic, trickInt, diff, collider, groundGest, leftGest) {
    const h = this.host;
    this.bodySpin.updateGround(riding.bodySpin);
    this.grindEnergy = Math.min(1.0, this.grindEnergy + dt * 0.9);
    this.darkCatchActive = false;
    this.noFootActive = false;
    this.oneFootSide = 0;
    this.airwalkActive = false;
    this.christAirActive = false;
    this.supermanActive = false;

    // 1. Sample ground along surface normal (supports flat, banks, quarterpipes, bowls!)
    _prevPos.copy(h.pos);
    _prevN.copy(h.groundNormal);
    const hit = collider.sampleAlongNormal(h.pos, h.groundNormal, 1.35, 0.55)
      || collider.sampleGround(h.pos.x, h.pos.y + 0.65, h.pos.z, 1.5);

    if (!hit) {
      this.noGroundFrames++;
      if (this.noGroundFrames >= 3) {
        this._enterAirFromRollOff(pad, diff);
        return;
      }
    } else {
      this.noGroundFrames = 0;
      h.pos.y = hit.y;
      h.groundNormal.lerp(hit.normal, Math.min(1, 22 * dt)).normalize();
      h.surfaceMat = hit.matType || 0;
    }

    // Local tangent forward & right vectors
    _fwd.set(Math.sin(h.yaw), 0, Math.cos(h.yaw));
    _fwd.addScaledVector(h.groundNormal, -_fwd.dot(h.groundNormal));
    if (_fwd.lengthSq() < 1e-5) _fwd.set(Math.sin(h.yaw), 0, Math.cos(h.yaw));
    _fwd.normalize();
    _right.crossVectors(h.groundNormal, _fwd).normalize();

    const prevSpd = h.vel.length();
    let signedSpd = h.vel.dot(_fwd);
    let absSpd = Math.abs(signedSpd);

    // 2. Ground Specials: Coffin (LT+RT + A/X), Hippy Jump (A+X held & released or U), Boneless/Fastplant, No-Comply
    this.coffinActive = trickInt.leftGroundGrab && trickInt.rightGroundGrab && (pad.a || pad.x);
    if (this.coffinActive) {
      h.grabAmt = Math.min(1, h.grabAmt + dt * 8);
      h.grabType = 'COFFIN';
      this.scoring.creditContinuous('coffin', 'Coffin', dt, 150);
    } else if (trickInt.leftGroundGrab && trickInt.rightGroundGrab) {
      h.grabAmt = Math.min(1, h.grabAmt + dt * 7);
      h.grabType = 'DOUBLE GRAB';
    } else if (trickInt.leftGroundGrab) {
      h.grabAmt = Math.min(1, h.grabAmt + dt * 7);
      h.grabType = 'INDY GRAB';
    } else if (trickInt.rightGroundGrab) {
      h.grabAmt = Math.min(1, h.grabAmt + dt * 7);
      h.grabType = 'MELON GRAB';
    } else {
      h.grabAmt = Math.max(0, h.grabAmt - dt * 10);
      if (h.grabAmt < 0.02) h.grabType = '';
    }

    // Hippy Jump (X+A together or U key): board keeps rolling while rider leaps vertically!
    if (this.hippyActive) {
      this.hippyVy -= GRAVITY * dt;
      this.hippyY += this.hippyVy * dt;
      this.hippyYaw += -riding.bodySpin * 4.8 * dt;
      if (this.hippyY <= 0 && this.hippyVy < 0) {
        this.hippyY = 0;
        this.hippyVy = 0;
        this.hippyActive = false;
        this.hippyCooldown = 0.25;
        const turns = Math.round(this.hippyYaw / Math.PI);
        if (Math.abs(turns) % 2 === 1) {
          h.isSwitch = !h.isSwitch;
        }
        const catId = turns === 0 ? 'hippyjump' : (turns > 0 ? 'hippyjump_fs180' : 'hippyjump_bs180');
        const disp = composeSkate3Display(catId, 0, 0, h.isSwitch, h.isFakie, !h.isGoofy);
        this.scoring.addTrick(catId, disp.fullName, 1.0);
        this.scoring.publishLanding('CLEAN', 0, 0);
        h.showBanner(disp.fullName.toUpperCase());
        h.landImpulse = 1.6;
        if (h.audio) h.audio.playLand(0.45, 'SKATE');
        this.hippyYaw = 0;
      }
    } else if (riding.hippyJumpHeld && this.hippyCooldown <= 0 && !this.coffinActive && h.state === 'GROUND') {
      this.hippyActive = true;
      this.hippyY = 0.02;
      this.hippyVy = 5.4;
      this.hippyYaw = 0;
      h.showBanner('HIPPY JUMP');
      if (h.audio) h.audio.playPop(0.5, 'SKATE');
    }

    // Boneless / Fastplant: Ground grab (LT or RT) + Push tap (A or X)
    if (!this.hippyActive && !this.coffinActive && (trickInt.leftGroundGrab || trickInt.rightGroundGrab)
        && (trickInt.newOneFootRight || trickInt.newOneFootLeft)) {
      const isBs = trickInt.rightGroundGrab && !trickInt.leftGroundGrab;
      const isFast = trickInt.newOneFootLeft;
      const catId = isFast ? (isBs ? 'bsfastplant' : 'fsfastplant') : (isBs ? 'bsboneless' : 'fsboneless');
      this.footplantTimer = 0.36;
      this.footplantSide = isBs ? -1 : 1;
      this.footplantType = isFast ? 'FASTPLANT' : 'BONELESS';
      this._launchSpecialJump(catId, diff.jumpMaxHeight * 1.12, pad, diff);
      return;
    }

    // 3. Handplant trigger near quarterpipe coping (holding RB/R1 when riding fast up steep transition!)
    if (trickInt.grabWorld && h.groundNormal.y < 0.78 && h.vel.y > 1.8 && collider.distToNearestCoping) {
      const copDist = collider.distToNearestCoping(h.pos);
      if (copDist < 0.95) {
        this._enterHandplant(h.pos, h.groundNormal, riding.turn, absSpd);
        return;
      }
    }

    // 4. Flick-It Launch Check! (Ground / Manual -> Air)
    if (groundGest && !this.hippyActive && !this.coffinActive) {
      const group = h.state === 'MANUAL'
        ? (h.manualType === 'NOSE MANUAL' ? 'Nose' : 'Tail')
        : 'Square';
      // Check No-Comply: popping while A/X was just tapped
      if ((this.aHeldTime > 0 && this.aHeldTime < 0.22) || (this.xHeldTime > 0 && this.xHeldTime < 0.22)) {
        const turnSign = Math.abs(pad.lx) > 0.35 ? (pad.lx > 0 ? 1 : -1) : 0;
        const catId = turnSign === 0 ? 'nocomply' : (turnSign > 0 ? 'no_comply_bs180' : 'no_comply_fs180');
        this.footplantTimer = 0.30;
        this.footplantSide = 1;
        this.footplantType = 'NO-COMPLY';
        this._launchSpecialJump(catId, diff.jumpMinHeight + 0.22, pad, diff, turnSign * Math.PI);
        return;
      }
      const mapped = mapGestureToTrick(groundGest.name, this._isMirrored(), trickInt.darkCatch, group);
      this._launchFlickItTrick(mapped, groundGest.strength, pad, diff, h.state === 'MANUAL', trickInt.darkCatch);
      return;
    }

    // 5. Revert (quick 180 spin on ground via left-stick SlideFs180 / SlideBs180)
    if (leftGest && (leftGest.name === 'SlideFs180' || leftGest.name === 'SlideBs180') && absSpd > 2.2 && this.revertTimer <= 0) {
      this.revertTimer = 0.32;
      this.revertDir = leftGest.name === 'SlideFs180' ? 1 : -1;
      const catId = this.revertDir > 0 ? 'fsrevert' : 'bsrevert';
      const disp = composeSkate3Display(catId, 0, 0, h.isSwitch, h.isFakie, !h.isGoofy);
      this.scoring.addTrick(catId, disp.fullName, 1.0);
      this.scoring.publishLanding('CLEAN', 0, 0);
      h.showBanner(disp.fullName.toUpperCase());
      if (h.audio) h.audio.playLand(0.35, 'SKATE');
    }
    if (this.revertTimer > 0) {
      this.revertTimer = Math.max(0, this.revertTimer - dt);
      h.yaw = wrapPi(h.yaw + this.revertDir * (Math.PI / 0.32) * dt);
      h.revertSlip = this.revertDir * Math.sin((this.revertTimer / 0.32) * Math.PI);
      if (this.revertTimer === 0) {
        h.isSwitch = !h.isSwitch;
        h.revertSlip = 0;
      }
    }

    // 6. Manual / Nose Manual entry & PID Balance (physics/manual/controller.rs + manual_intentions.rs)
    const manualStickZone = (manualInt.hasManual && Math.abs(pad.ry) > 0.22 && Math.abs(pad.ry) < 0.88 && Math.abs(pad.rx) < 0.42) || pad.manualBtn;
    if (manualStickZone && !this.coffinActive && !this.hippyActive && !this.powerslide.active && absSpd > 0.8) {
      this.manualHoldTimer += dt;
      if (h.state !== 'MANUAL' && this.manualHoldTimer > 0.085) {
        h.state = 'MANUAL';
        const isNose = pad.manualBtn ? (pad.ly > 0.2) : (pad.ry > 0);
        h.manualType = isNose ? 'NOSE MANUAL' : 'MANUAL';
        this.manualElapsed = 0;
        this.manualAngle = 0;
        this.manualFilteredErr = 0;
        this.manualAngCorr = 0;
        h.showBanner(h.manualType);
      }
    } else {
      this.manualHoldTimer = 0;
      if (h.state === 'MANUAL') {
        h.state = 'GROUND';
        this.scoring.publishLanding('CLEAN', 0, 0);
        h.manualType = '';
        h.manualBalance = 0;
      }
    }

    if (h.state === 'MANUAL') {
      this.manualElapsed += dt;
      this.manualNoiseTime += dt;
      const isNose = h.manualType === 'NOSE MANUAL';
      const sign = isNose ? 1 : -1;
      const inputBal = pad.manualBtn ? sign * 0.55 : clamp(pad.ry, -1, 1);
      // TU3 CalcManualEffect procedural sine disturbance + speed scaling
      const noise = Math.sin(this.manualNoiseTime * 2.4 * Math.PI * 2) * (diff.id === 2 ? 0.14 : 0.06);
      const speedNoiseScale = clamp(absSpd / 10, 0.25, 1.0);
      const targetAngle = sign * (0.20 + Math.abs(inputBal) * 0.14) + noise * speedNoiseScale;
      const err = clamp(targetAngle - this.manualAngle, -0.35, 0.35);
      this.manualFilteredErr = this.manualFilteredErr * 0.95 + err * 0.05;
      const kp = diff.manualCorrectiveForce ? 14.0 : 8.5;
      const ki = diff.manualCorrectiveForce ? 3.5 : 1.5;
      const kd = 5.5;
      const dAng = (err * kp + this.manualFilteredErr * ki - this.manualAngCorr * kd) * dt;
      this.manualAngCorr += dAng;
      this.manualAngle = clamp(this.manualAngle + this.manualAngCorr * dt, -0.42, 0.42);
      h.boardPitch = isNose ? -Math.abs(this.manualAngle) : Math.abs(this.manualAngle);
      h.manualBalance = clamp((this.manualAngle - sign * 0.24) * 3.5, -1, 1);
      const catId = isNose ? 'nosemanual' : 'tailmanual';
      this.scoring.creditContinuous(catId, h.manualType, dt, 130);

      // ManualBrake tail/nose scrape if pulled past 0.9 in Hardcore
      if (manualInt.hasManualBrake && !diff.manualCorrectiveForce) {
        signedSpd *= Math.max(0, 1 - 1.6 * dt);
      }
    } else {
      h.boardPitch += (0 - h.boardPitch) * Math.min(1, 16 * dt);
      h.manualBalance = 0;
    }

    // 7. Powerslide Controller (input/power_sliding.rs)
    const ps = this.powerslide.update(h.state === 'GROUND', absSpd, riding, Math.cos(h.slipAngle || 0), dt);
    if (ps.started) {
      const catId = ps.dir > 0 ? 'fspowerslide' : 'bspowerslide';
      h.showBanner(ps.dir > 0 ? 'FS POWERSLIDE' : 'BS POWERSLIDE');
      if (h.audio) h.audio.playLand(0.30, 'SKATE');
    }
    if (ps.active) {
      const psTargetYaw = ps.dir * 1.18;
      h.boardYaw += (psTargetYaw - h.boardYaw) * Math.min(1, 14 * dt);
      h.slipAngle = ps.dir * 0.65;
      signedSpd = Math.sign(signedSpd) * Math.max(0, absSpd - (5.8 + absSpd * 0.45) * dt);
      absSpd = Math.abs(signedSpd);
      const catId = ps.dir > 0 ? 'fspowerslide' : 'bspowerslide';
      this.scoring.creditContinuous(catId, ps.dir > 0 ? 'FS Powerslide' : 'BS Powerslide', dt, 110);
    } else {
      if (ps.exited) this.scoring.publishLanding('CLEAN', 0, 0);
      h.boardYaw += (0 - h.boardYaw) * Math.min(1, 16 * dt);
      h.slipAngle *= Math.max(0, 1 - 12 * dt);
    }

    // 8. Push Propulsion (riding/push.rs — speed-blended low/high DV + Regular/Mongo push animation!)
    if ((riding.rightPush || riding.leftPush) && !this.coffinActive && !ps.active && h.state === 'GROUND') {
      if (h.pushPhase <= 0.001 && this.pushCooldown <= 0) {
        h.pushPhase = 0.01;
        // Regular stance: A (rightPush) = regular back foot, X (leftPush) = mongo front foot; flipped when Goofy/Switch!
        const regularFoot = h.getFootSign() > 0;
        h.isMongoPush = regularFoot ? (riding.leftPush && !riding.rightPush) : (riding.rightPush && !riding.leftPush);
        if (h.audio) h.audio.playPush('SKATE');
      }
    }
    if (h.state === 'MANUAL') {
      // Never carry an in-progress push stroke into Manual / Nose Manual!
      h.pushPhase = 0;
    } else if (h.pushPhase > 0) {
      const prevPhase = h.pushPhase;
      h.pushPhase += dt / 0.52;
      // Peak foot-ground contact push impulse at phase 0.36..0.52 (riding/push.rs)
      if (prevPhase < 0.40 && h.pushPhase >= 0.40) {
        const speedFrac = clamp(absSpd / diff.maxPushSpeed, 0, 1);
        const dvLimit = (1 - speedFrac) * diff.pushLowDV + speedFrac * diff.pushHighDV;
        const nextSpd = Math.min(diff.maxPushSpeed, absSpd + dvLimit);
        signedSpd = (signedSpd >= -0.2 ? 1 : -1) * nextSpd;
        absSpd = Math.abs(signedSpd);
        this.targetSpeed = Math.max(this.targetSpeed, absSpd);
      }
      if (h.pushPhase >= 1.0) {
        h.pushPhase = 0;
        this.pushCooldown = 0.08;
      }
    }

    // 9. Braking (riding/braking.rs)
    if (riding.brake && !this.coffinActive) {
      const brakeDecel = 7.8;
      if (absSpd < 0.45) {
        signedSpd = 0;
      } else {
        signedSpd -= Math.sign(signedSpd) * brakeDecel * dt;
      }
      absSpd = Math.abs(signedSpd);
      this.targetSpeed = absSpd;
    }

    // 10. Transition Pumping Controller (riding/pumping/controller.rs)
    const normalDelta = _prevN.distanceTo(h.groundNormal) / Math.max(dt, 1e-4);
    const onTransition = h.groundNormal.y < 0.96 && normalDelta > 0.12;
    const intentionalPump = (pad.lt > 0.25 || pad.rt > 0.25 || pad.crouchBtn || pad.ly > 0.5) && h.state === 'GROUND';
    if (onTransition && absSpd > 1.2) {
      const pumpGain = (intentionalPump ? 1.0 : 0.35) * diff.pumpEffectFactor * Math.min(2.2, normalDelta * 0.45);
      const maxPumpSpd = 15.8;
      if (absSpd < maxPumpSpd) {
        const boost = Math.min(maxPumpSpd - absSpd, pumpGain * 5.2 * dt);
        signedSpd += (signedSpd >= 0 ? 1 : -1) * boost;
        absSpd = Math.abs(signedSpd);
        this.targetSpeed = Math.max(this.targetSpeed, absSpd);
      }
      h.pumpBoost = Math.min(1, h.pumpBoost + dt * 5);
    } else {
      h.pumpBoost = Math.max(0, h.pumpBoost - dt * 4);
    }

    // 11. SpeedModel (riding/speed_model.rs): slope gravity, coffin boost, surface & manual friction
    const slopeGravity = clamp(-_fwd.y * GRAVITY, -14.0, 14.0) * dt;
    const coffinBoost = this.coffinActive ? (3.2 * dt) : 0;
    const surfFric = -SURFACE_FRICTION.evaluate(absSpd) * dt;
    const manFric = h.state === 'MANUAL' ? (-MANUAL_FRICTION.evaluate(absSpd) * dt) : 0;
    signedSpd += slopeGravity + Math.sign(signedSpd || 1) * coffinBoost;
    if (Math.abs(signedSpd) > 0.02) {
      const drag = Math.abs(surfFric + manFric);
      signedSpd = Math.sign(signedSpd) * Math.max(0, Math.abs(signedSpd) - drag);
    } else if (Math.abs(slopeGravity) < 0.002) {
      signedSpd = 0;
    }
    absSpd = Math.abs(signedSpd);

    // 12. Steering + TruckSteeringState + SpeedWobble (riding/steering.rs & speed_wobble.rs)
    let rawTurn = riding.turn;
    if (riding.hasHardTurn) rawTurn = rawTurn >= 0 ? 1 : -1;
    this.dampedTurn = this.dampedTurn * 0.80 + rawTurn * 0.20;
    this.pushSteerScalar = clamp(
      this.pushSteerScalar + (h.pushPhase > 0 ? -0.04 : 0.05),
      0.55,
      1.0
    );
    const hardScalar = 1.0 + Math.abs(riding.hardTurn) * 0.45;
    const spdScalar = STEER_SPEED_GRAPH.evaluate(clamp(absSpd / 14.0, 0, 1));
    const inpScalar = STEER_INPUT_GRAPH.evaluate(Math.abs(this.dampedTurn));
    const manScalar = h.state === 'MANUAL' ? 0.72 : 1.0;
    let steerTilt = this.dampedTurn * inpScalar * spdScalar * hardScalar * this.pushSteerScalar * manScalar;

    // Speed Wobble above onset threshold (reduced when crouching!)
    if (absSpd > diff.speedWobbleOnset && diff.speedWobbleStrength > 0) {
      this.wobbleTime += dt;
      const spdFrac = clamp((absSpd - diff.speedWobbleOnset) / 8.0, 0, 1);
      const crouchDamp = 1.0 - this.crouchFraction * 0.65;
      this.wobblePhase += (9.5 + spdFrac * 7.0) * dt;
      const wobble = Math.sin(this.wobblePhase) * diff.speedWobbleStrength * spdFrac * crouchDamp;
      steerTilt = (steerTilt + wobble) * 0.78;
    } else {
      this.wobbleTime = 0;
    }

    this.deckTilt = this.deckTilt * 0.82 + steerTilt * 0.18;
    const yawRate = -this.deckTilt * (2.6 + Math.min(2.2, absSpd * 0.22));
    h.yaw = wrapPi(h.yaw + yawRate * dt);
    h.yawRate = yawRate;
    h.carveLean = clamp(this.deckTilt * 1.4, -1, 1);
    h.rollAngle = clamp(this.deckTilt * 0.42, -0.42, 0.42);
    h.boardRoll += (0 - h.boardRoll) * Math.min(1, 16 * dt);

    // Update velocity & integrate position along surface
    _fwd.set(Math.sin(h.yaw), 0, Math.cos(h.yaw));
    _fwd.addScaledVector(h.groundNormal, -_fwd.dot(h.groundNormal));
    if (_fwd.lengthSq() > 1e-6) _fwd.normalize();
    h.vel.copy(_fwd).multiplyScalar(signedSpd);
    h.pos.addScaledVector(h.vel, dt);

    // Wall collision on ground
    const wallN = collider.resolveWalls(h.pos, 0.34, onTransition, h.groundNormal);
    if (wallN) {
      const vn = h.vel.dot(wallN);
      if (vn < 0) {
        h.vel.addScaledVector(wallN, -vn * 1.15);
        signedSpd = h.vel.dot(_fwd);
        absSpd = Math.abs(signedSpd);
      }
    }

    // Natural air launch when riding fast over a quarterpipe lip (normal.y < cos(45°))!
    if (h.groundNormal.y < QUARTER_MAX_NY && h.vel.y > 2.4) {
      const ahead = collider.sampleAlongNormal(
        _tmp.copy(h.pos).addScaledVector(_fwd, 0.42),
        h.groundNormal,
        0.95,
        0.45
      );
      if (!ahead) {
        this._enterAirFromVertLip(pad, diff);
        return;
      }
    }

    // Crouching animation fraction (animation/crouching.rs)
    const targetCrouch = clamp(
      Math.max(riding.crouch, riding.hardTurnCrouch, this.crouchJumpCharge * 0.85, this.coffinActive ? 0.95 : 0),
      0,
      1
    );
    this.crouchFraction += (targetCrouch - this.crouchFraction) * Math.min(1, 12 * dt);
    h.crouchAmt = this.crouchFraction;

    // Telemetry updates
    h.signedSpeed = signedSpd;
    h.isFakie = signedSpd < -0.35;
    h.accelFwd = (absSpd - prevSpd) / Math.max(dt, 1e-4);
    h.centripetalG = onTransition ? Math.min(3.0, (absSpd * absSpd * normalDelta) / 9.81) : 0;
  }

  /** Launch from Flick-It gesture with exact Skate 3 pop height, vert alignment & board spin */
  _launchFlickItTrick(trickName, strength, pad, diff, fromManual, darkCatch) {
    const h = this.host;
    const kin = TRICK_KINEMATICS[trickName] || TRICK_KINEMATICS.Ollie;
    const minH = fromManual ? diff.jumpManualMinHeight : diff.jumpMinHeight;
    const maxH = diff.jumpMaxHeight;
    const charge = clamp(Math.max(strength, this.crouchJumpCharge), 0.15, 1.0);
    const targetH = (minH + (maxH - minH) * charge) * kin.popBonus;
    const popVy = Math.sqrt(2 * GRAVITY * targetH);

    // Apply exact Skate 3 Quarter-Pipe Transition Launch Alignment (air/trajectory/launch.rs + docs/physics/quarter-pipe-transition-input.md!)
    const onSteepVert = h.groundNormal.y < QUARTER_MAX_NY && h.vel.y > 0.6;
    if (onSteepVert) {
      const lean = clamp(pad.ly - 0.25, -1, 1);
      // Aligned launch direction: world up minus ground normal scaled by lean * 0.35
      _tmp.copy(_up).addScaledVector(h.groundNormal, -lean * 0.35).normalize();
      const speed = Math.max(h.vel.length(), popVy * 0.95);
      h.vel.copy(_tmp).multiplyScalar(speed);
      h.vel.y = Math.max(h.vel.y, popVy * 1.12);
    } else {
      h.vel.addScaledVector(h.groundNormal, popVy);
      h.vel.y = Math.max(h.vel.y, popVy);
    }

    h.pos.addScaledVector(h.groundNormal, 0.06);
    h.state = 'AIR';
    h.airTime = 0;
    h.manualType = '';
    h.manualBalance = 0;
    h.pushPhase = 0;
    h.crouchAmt = 0;
    this.powerslide.reset();
    this.coffinActive = false;

    this.activeTrickRaw = trickName;
    this.isNollieTrick = kin.nollie;
    this.flipSign = kin.flip * (this._isMirrored() ? -1 : 1);
    this.shuvSign = kin.shuv !== 0 ? Math.sign(kin.shuv) * (this._isMirrored() ? -1 : 1) : 0;
    this.targetFlips = Math.abs(kin.flip);
    this.targetShuvs = Math.abs(kin.shuv);
    this.tumbleStrength = kin.tumble;
    this.flipCount = Math.max(1, this.targetFlips);
    this.flipProgress = 0;
    this.shuvProgress = 0;
    this.lateFlipUsed = false;
    this.underflipUsed = false;
    this.fingerflipUsed = false;
    this.darkCatchActive = Boolean(darkCatch) && this.targetFlips > 0;

    this.bodyFlipActive = false;
    this.bodyFlipAngle = 0;
    this.bodyFlipSpeed = 0;
    this.bodyFlipCount = 0;
    this.bodyFlipSignal.takeoffTime = 0;
    this.trickSpinAccum = 0;
    this.airSpinStartYaw = h.yaw;
    this.airLaunchFakie = h.isFakie;
    this.airLaunchSwitch = h.isSwitch;

    // Configure host trick animation signals for CloneSkaterRig
    const dur = clamp(0.36 + this.targetShuvs * 0.08 + (this.targetFlips > 0 ? 0.05 : 0), 0.30, 0.62);
    h.trickTimer = 0;
    h.trickDuration = dur;
    h.trickCaught = (this.targetFlips === 0 && this.targetShuvs === 0);
    h.targetRoll = this.flipSign * Math.PI * 2 * (this.darkCatchActive ? 0.5 : 1.0);
    h.targetYaw = this.shuvSign * Math.PI * this.targetShuvs;
    h.boardRollVel = h.targetRoll / dur;
    h.boardYawVel = h.targetYaw / dur;
    h.boardPitch = this.isNollieTrick ? -0.34 : 0.38;
    h.skateAirYaw = 0;
    h.skateFlickDirX = this.flipSign;
    h.skateFlickDirY = this.isNollieTrick ? -0.4 : 0.4;

    const catId = gestureToCatalogId(trickName, this.flipCount, this.darkCatchActive, false);
    this.activeCatalogId = catId;
    const disp = composeSkate3Display(catId, 0, 0, h.isSwitch, h.isFakie, !h.isGoofy);
    this.scoring.stanceBadges = disp.stance;
    this.scoring.addTrick(catId, disp.fullName, 1.0);
    h.showBanner(disp.fullName.toUpperCase());
    if (h.audio) h.audio.playPop(clamp(0.55 + charge * 0.45, 0.5, 1.0), 'SKATE');
  }

  _launchSpecialJump(catId, targetH, pad, diff, bonusYaw = 0) {
    const h = this.host;
    const popVy = Math.sqrt(2 * GRAVITY * targetH);
    h.vel.y = Math.max(h.vel.y, popVy);
    h.pos.y += 0.06;
    h.state = 'AIR';
    h.airTime = 0;
    h.manualType = '';
    h.pushPhase = 0;
    h.trickTimer = 0;
    h.trickDuration = 0.38;
    h.trickCaught = true;
    h.targetRoll = 0;
    h.targetYaw = 0;
    h.boardRollVel = 0;
    h.boardYawVel = 0;
    h.boardPitch = 0.25;
    this.activeTrickRaw = catId;
    this.activeCatalogId = catId;
    this.targetFlips = 0;
    this.targetShuvs = 0;
    this.bodyFlipActive = false;
    this.bodyFlipAngle = 0;
    this.bodyFlipCount = 0;
    this.trickSpinAccum = bonusYaw;
    this.airLaunchFakie = h.isFakie;
    this.airLaunchSwitch = h.isSwitch;
    if (bonusYaw !== 0) h.yaw = wrapPi(h.yaw + bonusYaw * 0.35);

    const disp = composeSkate3Display(catId, 0, 0, h.isSwitch, h.isFakie, !h.isGoofy);
    this.scoring.addTrick(catId, disp.fullName, 1.0);
    h.showBanner(disp.fullName.toUpperCase());
    if (h.audio) h.audio.playPop(0.85, 'SKATE');
  }

  _enterAirFromRollOff(pad, diff) {
    const h = this.host;
    h.state = 'AIR';
    h.airTime = 0;
    h.ledgeDropFlag = true;
    h.trickTimer = 0;
    h.trickDuration = 0.35;
    h.trickCaught = true;
    h.targetRoll = 0;
    h.targetYaw = 0;
    h.boardRollVel = 0;
    h.boardYawVel = 0;
    this.activeTrickRaw = '';
    this.activeCatalogId = '';
    this.targetFlips = 0;
    this.targetShuvs = 0;
    this.bodyFlipActive = false;
    this.bodyFlipAngle = 0;
    this.bodyFlipCount = 0;
    this.trickSpinAccum = 0;
    this.airLaunchFakie = h.isFakie;
    this.airLaunchSwitch = h.isSwitch;
  }

  _enterAirFromVertLip(pad, diff) {
    const h = this.host;
    const lean = clamp(pad.ly - 0.25, -1, 1);
    _tmp.copy(_up).addScaledVector(h.groundNormal, -lean * 0.32).normalize();
    const spd = Math.max(h.vel.length(), 5.5);
    h.vel.copy(_tmp).multiplyScalar(spd);
    h.pos.addScaledVector(h.groundNormal, 0.08);
    h.state = 'AIR';
    h.airTime = 0;
    h.ledgeDropFlag = false;
    h.trickTimer = 0;
    h.trickDuration = 0.35;
    h.trickCaught = true;
    h.targetRoll = 0;
    h.targetYaw = 0;
    h.boardRollVel = 0;
    h.boardYawVel = 0;
    this.activeTrickRaw = '';
    this.activeCatalogId = '';
    this.targetFlips = 0;
    this.targetShuvs = 0;
    this.bodyFlipActive = false;
    this.bodyFlipAngle = 0;
    this.bodyFlipCount = 0;
    this.trickSpinAccum = 0;
    this.airLaunchFakie = h.isFakie;
    this.airLaunchSwitch = h.isSwitch;
  }

  _stepAir(dt, pad, riding, trickInt, diff, collider, airGest, fingerGest, holdPattern) {
    const h = this.host;
    h.airTime += dt;
    h.trickTimer += dt;
    h.ledgeDropFlag = false;

    // 1. Gravity & Air Position Integration
    _prevPos.copy(h.pos);
    h.vel.y -= GRAVITY * dt;
    h.pos.addScaledVector(h.vel, dt);

    // Wall collision in air
    const wallN = collider.resolveWalls(h.pos, 0.36, false, null);
    if (wallN) {
      const vn = h.vel.dot(wallN);
      if (vn < 0) h.vel.addScaledVector(wallN, -vn * 1.05);
    }

    // 2. Body Spin (air/body_spin.rs)
    const spinSpeed = this.bodySpin.updateAir(riding.bodySpin, diff.easyBodySpins, diff.maxAutoBodySpinSpeed, dt);
    const dYaw = spinSpeed * dt;
    h.yaw = wrapPi(h.yaw + dYaw);
    h.airYawVel = spinSpeed;
    this.trickSpinAccum += dYaw;
    h.skateAirYaw = clamp(spinSpeed * 0.08, -0.45, 0.45);

    // 3. Body Flip (air/body_flip.rs — PerfectBodyFlips braking vs manual Hardcore!)
    if (this.bodyFlipActive) {
      const fullTurn = Math.PI * 2;
      if (diff.perfectBodyFlips) {
        const remRate = (fullTurn - Math.abs(this.bodyFlipAngle)) * 12.0;
        const sgn = this.bodyFlipSpeed >= 0 ? 1 : -1;
        if (Math.abs(this.bodyFlipSpeed) >= remRate) {
          this.bodyFlipSpeed = sgn * remRate;
        }
        this.bodyFlipAngle = clamp(this.bodyFlipAngle + this.bodyFlipSpeed * dt, -fullTurn, fullTurn);
        if (Math.abs(this.bodyFlipAngle) >= fullTurn - 0.04) {
          this.bodyFlipAngle = 0;
          this.bodyFlipSpeed = 0;
          this.bodyFlipActive = false;
          this.bodyFlipCount += this.bodyFlipDir;
        }
      } else {
        const req = (pad.ly > 0.3 ? 1 : (pad.ly < -0.3 ? -1 : this.bodyFlipDir)) * 6.8;
        this.bodyFlipSpeed += (req - this.bodyFlipSpeed) * Math.min(1, 6 * dt);
        this.bodyFlipAngle += this.bodyFlipSpeed * dt;
        if (Math.abs(this.bodyFlipAngle) >= fullTurn) {
          this.bodyFlipAngle -= Math.sign(this.bodyFlipAngle) * fullTurn;
          this.bodyFlipCount += Math.sign(this.bodyFlipSpeed);
          if (!(trickInt.leftAirGrab || trickInt.rightAirGrab)) {
            this.bodyFlipActive = false;
          }
        }
      }
    }

    // 4. Board Flip & Shuvit Rotation + Multi-Flip Hold + DarkCatch + Underflips + Late Flips
    if (!h.trickCaught) {
      const dur = Math.max(0.24, h.trickDuration);
      const step = dt / dur;

      // DarkCatch toggle mid-flip when RB/R1 is pressed!
      if (trickInt.newDarkCatch && this.targetFlips > 0 && !this.darkCatchActive) {
        this.darkCatchActive = true;
        const catId = gestureToCatalogId(this.activeTrickRaw, this.flipCount, true, false);
        this.activeCatalogId = catId;
        const disp = composeSkate3Display(catId, 0, 0, this.airLaunchSwitch, this.airLaunchFakie, !h.isGoofy);
        this.scoring.addTrick(catId, disp.fullName, 1.0);
        h.showBanner(disp.fullName.toUpperCase());
      }

      // Underflip: flicking opposite while mid-flip!
      if (!this.underflipUsed && airGest && this.flipProgress > 0.35 && this.flipProgress < 0.90 && this.targetFlips > 0) {
        this.underflipUsed = true;
        this.flipSign = -this.flipSign;
        this.flipProgress = 0.20;
        const catId = gestureToCatalogId(this.activeTrickRaw, this.flipCount, false, true);
        this.activeCatalogId = catId;
        const disp = composeSkate3Display(catId, 0, 0, this.airLaunchSwitch, this.airLaunchFakie, !h.isGoofy);
        this.scoring.addTrick(catId, disp.fullName, 1.0);
        h.showBanner(disp.fullName.toUpperCase());
        if (h.audio) h.audio.playPop(0.55, 'SKATE');
      }

      this.flipProgress += step;
      this.shuvProgress += step;

      // Multi-flip continuation while holding Flick-It pattern (HoldPattern -> Double/Triple/Quad Flip!)
      const targetFlipFrac = this.darkCatchActive ? 0.5 : 1.0;
      if (holdPattern && this.targetFlips > 0 && !this.darkCatchActive && this.flipProgress >= this.flipCount - 0.06 && this.flipCount < 4) {
        this.flipCount += 1;
        const catId = gestureToCatalogId(this.activeTrickRaw, this.flipCount, false, false);
        this.activeCatalogId = catId;
        const disp = composeSkate3Display(catId, 0, 0, this.airLaunchSwitch, this.airLaunchFakie, !h.isGoofy);
        this.scoring.addTrick(catId, disp.fullName, 1.0);
        h.showBanner(disp.fullName.toUpperCase());
      }

      const flipTarget = this.darkCatchActive ? 0.5 : this.flipCount;
      const clampedFlipP = Math.min(flipTarget, this.flipProgress);
      const clampedShuvP = Math.min(1.0, this.shuvProgress);

      h.boardRoll = this.flipSign * clampedFlipP * Math.PI * 2;
      h.boardYaw = this.shuvSign * clampedShuvP * Math.PI * this.targetShuvs;
      const arc = Math.sin(Math.min(1, clampedFlipP) * Math.PI);
      h.boardPitch = (this.isNollieTrick ? -0.26 : 0.30) * arc + this.tumbleStrength * arc * 0.85;

      if (this.flipProgress >= flipTarget && this.shuvProgress >= 1.0) {
        h.trickCaught = true;
        h.boardRoll = this.darkCatchActive ? Math.PI : 0;
        h.boardYaw = 0;
        h.boardRollVel = 0;
        h.boardYawVel = 0;
        if (h.audio) h.audio.playCatch('SKATE');
      }
    } else {
      // Board already caught: check Late Flips, Fingerflips, Grabs, One-Foot, No-Foot!
      const targetRoll = this.darkCatchActive ? Math.PI : 0;
      h.boardRoll += (targetRoll - h.boardRoll) * Math.min(1, 14 * dt);
      h.boardYaw += (0 - h.boardYaw) * Math.min(1, 14 * dt);
      h.boardPitch += (0 - h.boardPitch) * Math.min(1, 8 * dt);

      // Late Flip when not grabbing (skater_air.pat)
      if (!this.lateFlipUsed && airGest && !(trickInt.leftAirGrab || trickInt.rightAirGrab) && h.airTime > 0.16) {
        this.lateFlipUsed = true;
        const mapped = mapGestureToTrick(airGest.name, this._isMirrored(), false, 'Square');
        const isShuv = mapped.includes('Shuvit');
        const isHeel = mapped.includes('Heelflip');
        const isFs = mapped.includes('FS');
        this.flipSign = isShuv ? 0 : (isHeel ? -1 : 1) * (this._isMirrored() ? -1 : 1);
        this.shuvSign = isShuv ? (isFs ? -1 : 1) * (this._isMirrored() ? -1 : 1) : 0;
        this.targetFlips = isShuv ? 0 : 1;
        this.targetShuvs = isShuv ? 1 : 0;
        this.flipCount = 1;
        this.flipProgress = 0;
        this.shuvProgress = 0;
        this.darkCatchActive = false;
        h.trickCaught = false;
        h.trickTimer = 0;
        h.trickDuration = 0.28;
        const catId = gestureToCatalogId(mapped, 1, false, false);
        this.activeCatalogId = catId;
        const disp = composeSkate3Display(catId, 0, 0, this.airLaunchSwitch, this.airLaunchFakie, !h.isGoofy);
        this.scoring.addTrick(catId, disp.fullName, 1.0);
        h.showBanner(disp.fullName.toUpperCase());
        if (h.audio) h.audio.playPop(0.6, 'SKATE');
      }

      // Grabs, Tweaks, Christ Air, Superman, Coffin, Airwalk, Fingerflips, One-Foot, No-Foot!
      this._updateAirGrabsAndSpecials(dt, pad, trickInt, fingerGest);
    }

    // 5. Handplant mid-air catch near coping (RB/R1)
    if (trickInt.grabWorld && h.airTime > 0.08 && h.vel.y > -2.5 && collider.distToNearestCoping) {
      const copDist = collider.distToNearestCoping(h.pos);
      if (copDist < 0.85) {
        this._enterHandplant(h.pos, h.groundNormal, riding.turn, h.vel.length());
        return;
      }
    }

    // 6. Air Leg Extension (animation/air_leg_extension.rs)
    if (h.vel.y > 0) {
      this.airLegExt = Math.max(0, this.airLegExt - 2.6 * dt);
    } else {
      this.airLegExt = Math.min(1, this.airLegExt + 1.8 * dt);
    }

    // 7. Grind Lock-In Check (difficulty grindLockDist + families.rs)
    if (this.grindCooldown <= 0 && h.vel.y < 2.2 && !this.bodyFlipActive) {
      const gHit = collider.findNearestGrind(h.pos, h.vel, diff.grindLockDist);
      if (gHit && gHit.spline) {
        this._enterGrind(gHit, pad, trickInt, diff);
        return;
      }
    }

    // 8. Ground Landing Detection (vert landing or downward sweep)
    let landHit = null;
    if (h.vel.y < 1.2) {
      landHit = collider.findVertLanding(h.pos, _prevPos, h.vel, h.groundNormal)
        || collider.sampleGround(h.pos.x, _prevPos.y + 0.35, h.pos.z, Math.max(0.75, Math.abs(h.vel.y) * dt + 0.45));
      if (landHit && h.pos.y <= landHit.y + 0.06) {
        this._landOnGround(landHit, pad, diff);
        return;
      }
    }

    // Gently return normal toward world up in air
    h.groundNormal.lerp(_up, Math.min(1, 3.2 * dt)).normalize();
  }

  /** Complete Skate 3 Air Grab / Tweak / Special / Fingerflip Matrix */
  _updateAirGrabsAndSpecials(dt, pad, trickInt, fingerGest) {
    const h = this.host;
    const lg = trickInt.leftAirGrab;
    const rg = trickInt.rightAirGrab;
    const rx = pad.rx;
    const ry = pad.ry;
    const rMag = Math.hypot(rx, ry);

    this.grabTweakX = rx;
    this.grabTweakY = ry;
    this.christAirActive = false;
    this.supermanActive = false;
    this.coffinActive = false;
    this.airwalkActive = false;
    this.noFootActive = false;
    this.oneFootSide = 0;

    if (lg || rg) {
      h.grabAmt = Math.min(1, h.grabAmt + dt * 9.0);
      let catId = 'fsgrab';
      let gType = 'INDY GRAB';

      if (lg && rg) {
        if (trickInt.dismount) {
          catId = 'superman'; gType = 'SUPERMAN'; this.supermanActive = true;
        } else if (trickInt.oneFootLeft || trickInt.oneFootRight) {
          catId = 'coffin'; gType = 'COFFIN'; this.coffinActive = true;
        } else if (ry > 0.45) {
          catId = 'rocketair'; gType = 'ROCKET AIR';
        } else {
          catId = 'dblgrab'; gType = 'DOUBLE GRAB';
        }
      } else if (trickInt.dismount) {
        // Single trigger + B = CHRIST AIR! (Becomes Miracle Whip with Backflip/Frontflip!)
        catId = 'christ_air'; gType = 'CHRIST AIR'; this.christAirActive = true;
      } else if (ry > 0.45) {
        // Nosegrab / Crail / Airwalk
        if (trickInt.oneFootLeft || trickInt.oneFootRight) {
          catId = 'nosegrab_airwalk'; gType = 'AIRWALK'; this.airwalkActive = true;
        } else if (rg && rx < -0.35) {
          catId = 'crailgrab'; gType = 'CRAIL GRAB';
        } else if (rx < -0.35) {
          catId = 'nosegrab_left'; gType = 'NOSEBONE';
        } else {
          catId = 'nosegrab'; gType = 'NOSEGRAB';
        }
      } else if (ry < -0.45) {
        // Tailgrab / Seatbelt / Benihana / Tailwalk
        if (trickInt.oneFootLeft || trickInt.oneFootRight) {
          catId = 'tailgrab_airwalk'; gType = 'TAILWALK'; this.airwalkActive = true;
        } else if (lg && rx > 0.35) {
          catId = 'seatbeltgrab'; gType = 'SEATBELT GRAB';
        } else if (rx > 0.35) {
          catId = 'tailgrab_right'; gType = 'BENIHANA';
        } else {
          catId = 'tailgrab'; gType = 'TAILGRAB';
        }
      } else if (lg) {
        // Left Trigger grabs: FS Grab (Indy) / Mute / Japan / Stiffy / Lien
        if (rx < -0.45) {
          catId = ry < -0.25 ? 'mutegrab_down' : 'mutegrab';
          gType = ry < -0.25 ? 'JAPAN AIR' : 'MUTE GRAB';
        } else if (rx > 0.45) {
          catId = 'fsgrab_right'; gType = 'STIFFY';
        } else if (trickInt.oneFootRight) {
          catId = 'fs_onefoot_right'; gType = 'ONE-FOOT INDY'; this.oneFootSide = 1;
        } else if (trickInt.oneFootLeft) {
          catId = 'fs_backfoot'; gType = 'BACKFOOT INDY'; this.oneFootSide = -1;
        } else {
          catId = 'fsgrab'; gType = 'INDY GRAB';
        }
      } else {
        // Right Trigger grabs: BS Grab (Melon) / Method / Stalefish / Roastbeef
        if (rx > 0.45) {
          catId = ry > 0.25 ? 'stalegrab_up' : 'stalegrab';
          gType = ry > 0.25 ? 'ROASTBEEF' : 'STALEFISH';
        } else if (rx < -0.45) {
          catId = 'bsgrab_left'; gType = 'METHOD';
        } else if (trickInt.oneFootLeft) {
          catId = 'bs_onefoot_front'; gType = 'ONE-FOOT MELON'; this.oneFootSide = 1;
        } else if (trickInt.oneFootRight) {
          catId = 'bs_onefoot_behind'; gType = 'BACKFOOT MELON'; this.oneFootSide = -1;
        } else {
          catId = 'bsgrab'; gType = 'MELON GRAB';
        }
      }

      // Fingerflip while grabbing (skater_fingerflip.pat)!
      if (fingerGest && !this.fingerflipUsed) {
        this.fingerflipUsed = true;
        this.fingerflipTimer = 0.32;
        const isVarial = fingerGest.name === 'FS_Varial' || fingerGest.name === 'BS_Varial';
        const fCat = isVarial
          ? (fingerGest.name === 'FS_Varial' ? 'fsgrabvarial_fingerflip' : 'bsgrabvarial_fingerflip')
          : (catId.includes('nose') ? 'nosegrab_fingerflip'
            : catId.includes('tail') ? 'tailgrab_fingerflip'
            : catId.includes('mute') ? 'mutegrab_fingerflip'
            : catId.includes('stale') ? 'stalegrab_fingerflip'
            : rg && !lg ? 'bsgrab_fingerflip' : 'fsgrab_fingerflip');
        this.flipSign = this._isMirrored() ? -1 : 1;
        this.shuvSign = isVarial ? (fingerGest.name === 'FS_Varial' ? -1 : 1) : 0;
        this.targetFlips = 1;
        this.targetShuvs = isVarial ? 1 : 0;
        this.flipCount = 1;
        this.flipProgress = 0;
        this.shuvProgress = 0;
        h.trickCaught = false;
        h.trickTimer = 0;
        h.trickDuration = 0.28;
        this.activeCatalogId = fCat;
        const disp = composeSkate3Display(fCat, 0, this.bodyFlipCount || (this.bodyFlipActive ? this.bodyFlipDir : 0), this.airLaunchSwitch, this.airLaunchFakie, !h.isGoofy);
        this.scoring.addTrick(fCat, disp.fullName, 1.0);
        h.showBanner(disp.fullName.toUpperCase());
        if (h.audio) h.audio.playPop(0.5, 'SKATE');
        return;
      }

      h.grabType = gType;
      if (this.grabCatalogId !== catId) {
        this.grabCatalogId = catId;
        this.grabName = gType;
        this.activeCatalogId = catId;
        const disp = composeSkate3Display(catId, 0, this.bodyFlipCount || (this.bodyFlipActive ? this.bodyFlipDir : 0), this.airLaunchSwitch, this.airLaunchFakie, !h.isGoofy);
        this.scoring.addTrick(catId, disp.fullName, 1.0);
        h.showBanner(disp.fullName.toUpperCase());
      }
    } else {
      h.grabAmt = Math.max(0, h.grabAmt - dt * 11);
      if (h.grabAmt < 0.02) {
        h.grabType = '';
        this.grabCatalogId = '';
        this.grabName = '';
      }
      // No-Foot Air (B alone in air) or One-Foot Ollie (A/X alone in air)
      if (trickInt.dismount) {
        this.noFootActive = true;
        if (this.activeCatalogId !== 'nofoot_air') {
          this.activeCatalogId = 'nofoot_air';
          this.scoring.addTrick('nofoot_air', 'No-Foot Air', 1.0);
          h.showBanner('NO-FOOT AIR');
        }
      } else if (trickInt.oneFootRight || trickInt.oneFootLeft) {
        this.oneFootSide = trickInt.oneFootRight ? 1 : -1;
        const catId = this.oneFootSide > 0 ? 'ollie_onefoot_front' : 'ollie_onefoot_back';
        if (this.activeCatalogId !== catId) {
          this.activeCatalogId = catId;
          this.scoring.addTrick(catId, this.oneFootSide > 0 ? 'One-Foot Ollie' : 'Backfoot Ollie', 1.0);
          h.showBanner(this.oneFootSide > 0 ? 'ONE-FOOT OLLIE' : 'BACKFOOT OLLIE');
        }
      }
    }
  }

  /** Enter Grind & Classify all 17 Skate 3 Grind/Slide Families (families.rs) */
  _enterGrind(gHit, pad, trickInt, diff) {
    const h = this.host;
    const spline = gHit.spline;
    this.grindSpline = spline;
    this.grindT = gHit.t;
    this.grindSign = gHit.sign;
    this.grindElapsed = 0;
    this.grindExitLeanDeg = 0;
    this.grindGrabActive = false;

    const dirX = spline.dir.x * this.grindSign;
    const dirY = spline.dir.y * this.grindSign;
    const dirZ = spline.dir.z * this.grindSign;
    const splineYaw = Math.atan2(dirX, dirZ);
    const speedAlong = h.vel.x * dirX + h.vel.y * dirY + h.vel.z * dirZ;
    this.grindSpeed = Math.max(2.4, Math.abs(speedAlong), Math.hypot(h.vel.x, h.vel.z) * 0.85);

    const relYaw = wrapPi(h.yaw - splineYaw);
    const absRelYaw = Math.abs(relYaw);
    // FS vs BS classification based on skater chest facing relative to rail approach
    const chestSide = h.getFootSign();
    const isFs = (relYaw * chestSide) <= 0;
    this.grindSide = isFs ? 1 : -1;
    const prefix = isFs ? 'fs' : 'bs';
    const rx = pad.rx;
    const ry = pad.ry;

    let fam = '50_50';
    let yawOff = 0;
    let pitchOff = 0;
    let rollOff = 0;

    if (this.darkCatchActive) {
      fam = 'darkslide';
      yawOff = 0;
      pitchOff = 0;
      rollOff = Math.PI;
    } else if (absRelYaw > 0.65 && absRelYaw < 2.45) {
      // Slide families: Boardslide / Lipslide / Noseslide / Tailslide / Bluntslide / Nosebluntslide
      const slideSign = relYaw >= 0 ? 1 : -1;
      if (ry > 0.45) {
        fam = Math.abs(rx) > 0.4 ? 'noseblunt' : 'noseslide';
        yawOff = slideSign * 1.48;
        pitchOff = fam === 'noseblunt' ? 0.46 : -0.18;
      } else if (ry < -0.45) {
        fam = Math.abs(rx) > 0.4 ? 'blunt' : 'tailslide';
        yawOff = slideSign * 1.48;
        pitchOff = fam === 'blunt' ? -0.46 : 0.18;
      } else {
        fam = isFs ? 'board' : 'lip';
        yawOff = slideSign * 1.52;
        pitchOff = 0;
      }
    } else {
      // Truck grind families: 50-50, 5-0, Nosegrind, Crooked, Overcrook, Smith, Feeble, Salad, Willy, Overwilly
      const isBackwards = absRelYaw > 2.2;
      if (ry > 0.38) {
        if (rx > 0.35) { fam = 'crook'; yawOff = -0.36; pitchOff = -0.22; }
        else if (rx < -0.35) { fam = 'overcrook'; yawOff = 0.36; pitchOff = -0.22; }
        else { fam = 'nosegrind'; yawOff = 0; pitchOff = -0.24; }
      } else if (ry < -0.38) {
        if (rx > 0.35) { fam = 'smith'; yawOff = 0.32; pitchOff = 0.24; rollOff = -0.18; }
        else if (rx < -0.35) { fam = 'feeble'; yawOff = -0.32; pitchOff = 0.24; rollOff = 0.18; }
        else { fam = '5_o'; yawOff = 0; pitchOff = 0.26; }
      } else if (Math.abs(rx) > 0.55) {
        fam = rx > 0 ? 'salad' : 'willy';
        yawOff = rx > 0 ? -0.28 : 0.28;
        pitchOff = rx > 0 ? 0.20 : -0.18;
      } else {
        fam = '50_50';
        yawOff = 0;
        pitchOff = 0;
      }
      if (isBackwards) yawOff = wrapPi(yawOff + Math.PI);
    }

    const catId = `${prefix}_${fam}`;
    this.grindFamily = fam;
    this.grindCatalogId = catId;
    this.grindLockYawOffset = yawOff;
    this.grindLockPitch = pitchOff;
    this.grindLockRoll = rollOff;

    h.state = 'GRIND';
    h.pos.copy(gHit.point);
    h.pos.y += 0.04;
    h.yaw = splineYaw;
    h.boardYaw = yawOff;
    h.boardPitch = pitchOff;
    h.boardRoll = rollOff;
    h.groundNormal.set(0, 1, 0);
    h.trickCaught = true;
    h.airTime = 0;
    h.grabAmt = 0;
    h.grabType = '';
    this.bodyFlipActive = false;
    this.bodyFlipAngle = 0;

    // Bank prior air flip trick into combo before starting grind!
    const turns = Math.round(this.trickSpinAccum / Math.PI);
    if (turns !== 0) {
      this.scoring.accumulated += Math.abs(turns) * 100;
    }
    const disp = composeSkate3Display(catId, 0, 0, h.isSwitch, h.isFakie, !h.isGoofy);
    h.grindType = disp.baseName.toUpperCase();
    h.grindBalance = 0;
    this.scoring.addTrick(catId, disp.fullName, 1.0);
    h.showBanner(disp.fullName.toUpperCase());
    if (h.audio) h.audio.playGrindLock(Boolean(spline.type === 'metal' || spline.type === 'coping'), 'SKATE');
  }

  _stepGrind(dt, pad, riding, trickInt, diff, collider, groundGest) {
    const h = this.host;
    const spline = this.grindSpline;
    if (!spline) {
      h.state = 'AIR';
      return;
    }

    this.grindElapsed += dt;
    const dirX = spline.dir.x * this.grindSign;
    const dirY = spline.dir.y * this.grindSign;
    const dirZ = spline.dir.z * this.grindSign;

    // Slope gravity along spline + authentic rail/ledge friction
    const friction = spline.type === 'coping' || spline.type === 'metal' ? 0.52 : 0.88;
    this.grindSpeed = Math.max(0.8, this.grindSpeed + (-dirY * GRAVITY - friction) * dt);
    this.grindT += this.grindSign * this.grindSpeed * dt;

    // Grind Grab variants (holding LT or RT during grind!)
    if ((trickInt.leftAirGrab || trickInt.rightAirGrab) && !this.darkCatchActive) {
      h.grabAmt = Math.min(1, h.grabAmt + dt * 8);
      h.grabType = trickInt.leftAirGrab ? 'NOSEGRAB' : 'TAILGRAB';
      if (!this.grindGrabActive) {
        this.grindGrabActive = true;
        const grabCat = this.grindFamily === '5_o'
          ? `${this.grindSide > 0 ? 'fs' : 'bs'}_5_o_nosegrab`
          : `${this.grindSide > 0 ? 'fs' : 'bs'}_50_50_${trickInt.leftAirGrab ? 'fsgrab' : 'bsgrab'}`;
        const disp = composeSkate3Display(grabCat, 0, 0, h.isSwitch, h.isFakie, !h.isGoofy);
        this.scoring.addTrick(grabCat, disp.fullName, 0.8);
        h.showBanner(disp.fullName.toUpperCase());
      }
    } else {
      h.grabAmt = Math.max(0, h.grabAmt - dt * 10);
      if (h.grabAmt < 0.02) h.grabType = '';
    }

    // Grind Exit Lean balance (physics/grind_contact/balance.rs)
    const leanInput = pad.lx;
    h.grindBalance = clamp(h.grindBalance + (leanInput * 1.15 - h.grindBalance * 2.2) * dt, -1, 1);
    if (this.grindElapsed > 2.2 && Math.abs(leanInput) > 0.65) {
      this.grindExitLeanDeg += dt * 28;
    } else {
      this.grindExitLeanDeg = Math.max(0, this.grindExitLeanDeg - dt * 35);
    }

    // Flick-It Pop Out of Grind (physics/grind_forces/launch.rs — exact energy cost 0.6 & 1.8m/s lateral!)
    if (groundGest) {
      const isSlide = this.grindFamily === 'board' || this.grindFamily === 'lip';
      const isTip = this.grindFamily === 'noseslide' || this.grindFamily === 'tailslide' || this.grindFamily === 'blunt' || this.grindFamily === 'noseblunt';
      const popLow = isSlide ? diff.boardslidePopLow : (isTip ? diff.tipslidePopLow : diff.standardGrindPopLow);
      const popHigh = isSlide ? diff.boardslidePopHigh : (isTip ? diff.tipslidePopHigh : diff.standardGrindPopHigh);
      const popVy = (popLow + (popHigh - popLow) * groundGest.strength) * 1.03;

      // Lateral pop-out across rail (clamped to 1.8 m/s matching launch.rs L61!)
      _tmp.set(dirX, dirY, dirZ).normalize();
      _right.crossVectors(_up, _tmp).normalize();
      const latSpeed = clamp(-pad.lx * 1.8, -1.8, 1.8);
      h.vel.set(dirX * this.grindSpeed, Math.max(popVy, dirY * this.grindSpeed + popVy * 0.85), dirZ * this.grindSpeed);
      h.vel.addScaledVector(_right, latSpeed);

      this.grindEnergy = Math.max(0, this.grindEnergy - 0.6);
      this.grindSpline = null;
      this.grindCooldown = 0.24;
      h.grindType = '';
      h.grabAmt = 0;
      h.grabType = '';

      if (this.darkCatchActive) {
        // Darkslide flip-out!
        this.darkCatchActive = false;
        this._launchSpecialJump('darkslideout_bsstraight', 0.48, pad, diff);
        h.boardRoll = Math.PI;
        h.trickCaught = false;
        this.flipSign = 1;
        this.targetFlips = 1;
        this.flipProgress = 0.5;
      } else {
        const mapped = mapGestureToTrick(groundGest.name, this._isMirrored(), trickInt.darkCatch, 'Square');
        this._launchFlickItTrick(mapped, groundGest.strength, pad, diff, false, trickInt.darkCatch);
        h.vel.y = Math.max(h.vel.y, popVy);
      }
      return;
    }

    // Spline end / chaining (collider.findConnectedSpline) or forced lean exit (> 28 deg)
    const pastEnd = (this.grindSign > 0 && this.grindT >= spline.len) || (this.grindSign < 0 && this.grindT <= 0);
    if (pastEnd) {
      const next = collider.findConnectedSpline(spline, this.grindSign > 0, _tmp.set(dirX, dirY, dirZ));
      if (next && next.spline) {
        this.grindSpline = next.spline;
        this.grindT = next.t;
        this.grindSign = next.sign;
      } else {
        // Clean roll-off end of rail/ledge!
        h.vel.set(dirX * this.grindSpeed, dirY * this.grindSpeed + 0.6, dirZ * this.grindSpeed);
        this.grindSpline = null;
        this.grindCooldown = 0.22;
        h.grindType = '';
        h.state = 'AIR';
        h.airTime = 0;
        h.trickCaught = true;
        return;
      }
    } else if (this.grindExitLeanDeg > 28.0) {
      _tmp.set(dirX, dirY, dirZ).normalize();
      _right.crossVectors(_up, _tmp).normalize();
      h.vel.set(dirX * this.grindSpeed, 1.4, dirZ * this.grindSpeed).addScaledVector(_right, -Math.sign(pad.lx || 1) * 1.6);
      this.grindSpline = null;
      this.grindCooldown = 0.28;
      h.grindType = '';
      h.state = 'AIR';
      h.airTime = 0;
      h.trickCaught = true;
      return;
    }

    // Update position & board lock pose along active spline
    const curSpline = this.grindSpline;
    const clampedT = clamp(this.grindT, 0, curSpline.len);
    h.pos.copy(curSpline.a).addScaledVector(curSpline.dir, clampedT);
    h.pos.y += 0.04;
    h.yaw = Math.atan2(curSpline.dir.x * this.grindSign, curSpline.dir.z * this.grindSign);
    h.vel.set(curSpline.dir.x * this.grindSign * this.grindSpeed, curSpline.dir.y * this.grindSign * this.grindSpeed, curSpline.dir.z * this.grindSign * this.grindSpeed);
    h.signedSpeed = this.grindSpeed;
    h.boardYaw = this.grindLockYawOffset + h.grindBalance * 0.12;
    h.boardPitch = this.grindLockPitch;
    h.boardRoll = this.grindLockRoll + h.grindBalance * 0.14;
    this.scoring.creditContinuous(this.grindCatalogId, h.grindType, dt, 185);
  }

  /** Enter Inverted Coping Handplant (RB/R1 at quarterpipe lip) */
  _enterHandplant(pos, normal, turnInput, entrySpeed) {
    const h = this.host;
    this.handplantActive = true;
    this.handplantTimer = 0;
    this.handplantSide = turnInput >= 0 ? 1 : -1;
    this.handplantPoint.copy(pos);
    this.handplantNormal.copy(normal).normalize();
    this.handplantEntrySpeed = Math.max(4.8, entrySpeed);
    h.state = 'AIR';
    h.vel.set(0, 0, 0);
    h.trickCaught = true;
    h.grabAmt = 1.0;
    h.grabType = 'HANDPLANT';
    const catId = this.handplantSide > 0 ? 'fs_handplant' : 'bs_handplant';
    const disp = composeSkate3Display(catId, 0, 0, h.isSwitch, h.isFakie, !h.isGoofy);
    this.scoring.addTrick(catId, disp.fullName, 1.0);
    h.showBanner(disp.fullName.toUpperCase());
    if (h.audio) h.audio.playCatch('SKATE');
  }

  _stepHandplant(dt, pad, trickInt, diff) {
    const h = this.host;
    this.handplantTimer += dt;
    this.grabTweakX = pad.rx;
    this.grabTweakY = pad.ry;
    this.oneFootSide = trickInt.oneFootRight ? 1 : (trickInt.oneFootLeft ? -1 : 0);
    this.noFootActive = trickInt.dismount;

    h.pos.copy(this.handplantPoint);
    h.pos.y += 0.32 + Math.sin(this.handplantTimer * 3.0) * 0.04;
    h.vel.set(0, 0, 0);
    h.boardPitch = 0.25 + pad.ry * 0.25;
    h.boardRoll = pad.rx * 0.35;
    this.scoring.creditContinuous(this.handplantSide > 0 ? 'fs_handplant' : 'bs_handplant', 'Handplant', dt, 210);

    // Release RB/R1 or max 2.2s -> drop smoothly back into the quarterpipe!
    if (!trickInt.grabWorld || this.handplantTimer > 2.2) {
      this.handplantActive = false;
      h.grabAmt = 0;
      h.grabType = '';
      this.oneFootSide = 0;
      this.noFootActive = false;
      // Push back into the transition with stored speed
      h.vel.copy(this.handplantNormal).multiplyScalar(this.handplantEntrySpeed * 0.55);
      h.vel.y = 1.6;
      h.yaw = wrapPi(h.yaw + Math.PI);
      h.state = 'AIR';
      h.airTime = 0.05;
    }
  }

  /** Landing Quality Evaluator (animation/landing_quality.rs) & Score Publication */
  _landOnGround(hit, pad, diff) {
    const h = this.host;
    const impactVy = Math.abs(h.vel.y);
    h.pos.y = hit.y;
    h.groundNormal.copy(hit.normal).normalize();
    h.surfaceMat = hit.matType || 0;

    // Project velocity onto landing plane
    const vn = h.vel.dot(h.groundNormal);
    if (vn < 0) h.vel.addScaledVector(h.groundNormal, -vn);

    // Compute forward vs sideways landing alignment (landing_quality.rs)
    _fwd.set(Math.sin(h.yaw), 0, Math.cos(h.yaw));
    _fwd.addScaledVector(h.groundNormal, -_fwd.dot(h.groundNormal));
    if (_fwd.lengthSq() > 1e-6) _fwd.normalize();
    _right.crossVectors(h.groundNormal, _fwd).normalize();

    const fwdSpd = h.vel.dot(_fwd);
    const sideSpd = h.vel.dot(_right);
    const planarSpd = Math.hypot(fwdSpd, sideSpd);
    const alignDot = planarSpd > 0.8 ? Math.abs(fwdSpd) / planarSpd : 1.0;

    // Snap yaw if landing within clean/sketchy cone, or detect bail!
    const upsideDownBoard = this.darkCatchActive || (!h.trickCaught && Math.abs(wrapPi(h.boardRoll)) > 1.05);
    const badBodyFlip = this.bodyFlipActive && Math.abs(wrapPi(this.bodyFlipAngle)) > 0.95;
    const bailsEnabled = Boolean(h.settings && h.settings.bailsEnabled) || diff.bailOnBadLanding;
    const shouldBail = bailsEnabled && (upsideDownBoard || badBodyFlip || (alignDot < 0.42 && planarSpd > 4.5));

    let quality = 'CLEAN';
    if (shouldBail) {
      quality = 'BAIL';
    } else if (upsideDownBoard || badBodyFlip || alignDot < 0.78 || Math.abs(sideSpd) > 2.8) {
      quality = 'SKETCHY';
    }

    // Compute completed 180° spin turns for Skate 3 trick naming & stance toggle
    const spinTurns = Math.round(this.trickSpinAccum / Math.PI);
    const totalBodyFlips = this.bodyFlipCount;
    if (Math.abs(spinTurns) % 2 === 1 && fwdSpd >= -0.3) {
      h.isSwitch = !h.isSwitch;
    }

    // Align travel smoothly onto board heading (preserving momentum!)
    if (planarSpd > 0.5) {
      const sign = fwdSpd >= -0.25 ? 1 : -1;
      const keepFrac = quality === 'CLEAN' ? 0.96 : (quality === 'SKETCHY' ? 0.80 : 0.45);
      h.vel.copy(_fwd).multiplyScalar(sign * planarSpd * keepFrac);
    }

    h.state = 'GROUND';
    h.airTime = 0;
    h.trickCaught = true;
    h.boardRoll = 0;
    h.boardYaw = 0;
    h.boardPitch = 0;
    h.boardRollVel = 0;
    h.boardYawVel = 0;
    h.grabAmt = 0;
    h.grabType = '';
    h.skateAirYaw = 0;
    this.darkCatchActive = false;
    this.bodyFlipActive = false;
    this.bodyFlipAngle = 0;
    this.bodyFlipSpeed = 0;
    this.noFootActive = false;
    this.oneFootSide = 0;
    this.airwalkActive = false;
    this.christAirActive = false;
    this.supermanActive = false;
    this.coffinActive = false;

    // Trigger crisp physical impact springs on CloneSkaterRig (light knee flex on flatland ollies, solid absorb on big drops)
    const sinImpact = clamp(impactVy / Math.max(2.0, Math.hypot(planarSpd, impactVy)), 0.15, 1.0);
    const effImpact = impactVy * (0.32 + 0.68 * Math.pow(sinImpact, 1.25));
    const softAbs = Math.min(4.2, effImpact) * 0.32;
    const dropEx = Math.max(0, effImpact - 4.2);
    h.landImpulse = clamp(softAbs + dropEx * 1.05 + dropEx * dropEx * 0.16, 0.35, 9.5);
    h.landSpinImpulse = clamp(this.bodySpin.speed * 0.7, -9, 9);
    h.landLatImpulse = clamp(sideSpd * 0.9, -7, 7);

    // Finalize trick display name & publish score!
    if (this.activeCatalogId || spinTurns !== 0 || totalBodyFlips !== 0) {
      const disp = composeSkate3Display(
        this.activeCatalogId || null,
        spinTurns,
        totalBodyFlips,
        this.airLaunchSwitch,
        this.airLaunchFakie,
        !h.isGoofy
      );
      if (quality === 'BAIL') {
        this.scoring.bail();
        h.bailTimer = 1.25;
        h.bailDir = sideSpd >= 0 ? 1 : -1;
        h.showBanner('BAIL — WIPEOUT');
        if (h.audio) h.audio.playLand(1.35, 'SKATE');
      } else {
        this.scoring.activeTrickName = disp.fullName;
        this.scoring.publishLanding(quality, spinTurns, totalBodyFlips);
        const tag = quality === 'SKETCHY' ? ' (SKETCHY)' : '';
        h.showBanner(`${disp.fullName.toUpperCase()}${tag}`);
        if (h.audio) h.audio.playLand(clamp(impactVy / 10, 0.25, 1.0), 'SKATE');
      }
    } else if (impactVy > 1.8) {
      if (h.audio) h.audio.playLand(clamp(impactVy / 10, 0.2, 0.9), 'SKATE');
    }

    this.activeCatalogId = '';
    this.activeTrickRaw = '';
    this.trickSpinAccum = 0;
    this.bodyFlipCount = 0;
  }

  _updateAudio(dt) {
    const h = this.host;
    if (!h.audio || typeof h.audio.updateContinuous !== 'function') return;
    const grounded = h.state === 'GROUND' || h.state === 'MANUAL';
    const grinding = h.state === 'GRIND';
    const spd = grinding ? this.grindSpeed : h.vel.length();
    const isMetal = Boolean(grinding && this.grindSpline && (this.grindSpline.type === 'metal' || this.grindSpline.type === 'coping'));
    this._audioOpts.slipAmt = this.powerslide.active ? 0.95 : Math.abs(h.revertSlip || 0);
    h.audio.updateContinuous(spd, grounded, grinding, isMetal, h.surfaceMat || 0, 'SKATE', this._audioOpts);
  }

  /** Publish Skate 3 procedural animation & HUD state onto host */
  _syncPoseFields() {
    const h = this.host;
    h.s3BodyFlipAngle = this.bodyFlipActive ? this.bodyFlipAngle : 0;
    h.s3HippyJumpY = this.hippyActive ? this.hippyY : 0;
    h.s3HippyYaw = this.hippyActive ? this.hippyYaw : 0;
    h.s3DarkCatch = this.darkCatchActive;
    h.s3Handplant = this.handplantActive;
    h.s3HandplantSide = this.handplantSide;
    h.s3Footplant = this.footplantTimer > 0 ? clamp(this.footplantTimer / 0.36, 0, 1) : 0;
    h.s3FootplantSide = this.footplantSide;
    h.s3NoFootAir = this.noFootActive;
    h.s3OneFoot = this.oneFootSide;
    h.s3Airwalk = this.airwalkActive;
    h.s3ChristAir = this.christAirActive;
    h.s3Superman = this.supermanActive;
    h.s3Coffin = this.coffinActive;
    h.s3Fingerflip = this.fingerflipTimer > 0 ? clamp(this.fingerflipTimer / 0.32, 0, 1) : 0;
    h.s3GrabTweakX = this.grabTweakX;
    h.s3GrabTweakY = this.grabTweakY;
    h.s3AirLegExt = this.airLegExt;
    h.s3PowerslideDir = this.powerslide.active ? this.powerslide.dir : 0;
    h.s3StickTrail = this.gestures.stickTrail;
    h.s3Scoring = this.scoring;
  }

  getHudSnapshot() {
    const sc = this.scoring;
    const diff = this._diff();
    return {
      difficulty: diff.label,
      difficultyKey: diff.key,
      lineScore: Math.round(sc.lineScore),
      sequenceScore: sc.getLiveSequenceScore(),
      completedLines: Math.round(sc.completedLines),
      bestLine: Math.round(sc.bestLine),
      multiplier: sc.multiplier,
      lineTimerFrac: sc.getLineTimerFraction(),
      activeTrick: sc.activeTrickName || sc.lastLandedLabel,
      landingQuality: sc.landingQuality,
      stanceBadges: sc.stanceBadges,
      stickTrail: this.gestures.stickTrail,
    };
  }
}
