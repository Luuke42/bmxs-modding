// Authentic Skate 3 Physics & Flick-It Trick Engine
// Inspired by Skate 3 & SK8-ENGINE/skate-3-rust-engine mechanics (Flick-It anticipation,
// carving, pumping transitions, manuals, spline grinds, grabs, air spins, line combos).
import * as THREE from 'three';

const _up = new THREE.Vector3(0, 1, 0);
const _fwd = new THREE.Vector3();
const _right = new THREE.Vector3();
const _slopeVec = new THREE.Vector3();

const GRAVITY = 17.8; // Crisp Skate 3 arc feel (snappy hangtime without floatiness)
const MAX_PUSH_SPEED = 11.2;
const MAX_PUMP_SPEED = 15.8;

export class Skate3Physics {
  constructor(audio) {
    this.audio = audio;
    this.mode = 'SKATE'; // 'SKATE' | 'BMX'

    // World state
    this.pos = new THREE.Vector3(0, 0.2, 0);
    this.vel = new THREE.Vector3(0, 0, 0);
    this.yaw = 0; // Travel heading in radians (+Z = 0, +X = PI/2)
    this.groundNormal = new THREE.Vector3(0, 1, 0);
    this.smoothNormal = new THREE.Vector3(0, 1, 0);
    this.matType = 0;

    // Core states: 'GROUND' | 'AIR' | 'GRIND' | 'MANUAL'
    this.state = 'GROUND';
    this.airTime = 0;
    this.coyoteTime = 0;
    this.landCompress = 0; // 0..1 landing knee absorption spring
    this.crouchAmt = 0;    // 0..1 ollie / pump crouch anticipation
    this.carveLean = 0;    // -1..1 smooth carve lean
    this.pumpBoost = 0;    // visual pump extension impulse

    // Push animation cycle
    this.pushTimer = 0;
    this.pushPhase = 0;    // 0..1 when pushing
    this.pushCooldown = 0;

    // Skate 3 Flick-It right-stick history
    this.flickState = 'IDLE'; // 'IDLE' | 'ARMED_DOWN' | 'ARMED_UP'
    this.flickArmTime = 0;
    this.flickScoopX = 0;  // Tracks quarter-circle scoop for Shuvit / Tre Flip / Laser Flip
    this.prevStickX = 0;
    this.prevStickY = 0;

    // Active Air Trick animation & board spin state
    this.trickName = '';
    this.trickTimer = 0;
    this.trickDuration = 0.55;
    this.boardRoll = 0;       // Kickflip / Heelflip barrel roll
    this.boardYaw = 0;        // Shuvit / 360 Flip spin
    this.boardPitch = 0;      // Ollie nose pop / manual tilt
    this.targetRoll = 0;
    this.targetYaw = 0;
    this.trickCaught = true;
    this.airSpinAccum = 0;    // Body spin in air (180 / 360 / 540)
    this.grabType = '';       // '' | 'INDY' | 'MELON' | 'NOSEGRAB'
    this.grabAmt = 0;         // 0..1 smooth IK hand reach

    // BMX Streets trick animation state
    this.bmxBarSpin = 0;
    this.bmxTargetBarSpin = 0;
    this.bmxTailwhip = 0;
    this.bmxTargetTailwhip = 0;
    this.bmxTabletop = 0;     // 0..1 smooth tabletop roll
    this.bmxXUp = 0;          // 0..1 smooth 180 bar X-Up
    this.bmxNoHander = 0;     // 0..1 arms wide off bars!
    this.bmxTurndown = 0;     // 0..1 180 bars + steep bike turn-down!
    this.bmxSuperman = 0;     // 0..1 legs extended straight back!
    this.bmxToboggan = 0;     // 0..1 one hand grabs seat + 90 deg bars!
    this.bmxNoFooter = 0;     // 0..1 both feet kicked wide off pedals!
    this.bmxFlipPitch = 0;    // Backflip / Frontflip pitch angle
    this.bmxFlipAccum = 0;    // Accumulated flip radians in air

    // Grind state
    this.grind = null;        // { spline, t, sign, typeName, boardAngle, speed }
    this.grindCooldown = 0;
    this.grindBalance = 0;    // -1..1

    // Manual state
    this.manualType = '';     // '' | 'MANUAL' | 'NOSE MANUAL'
    this.manualBalance = 0;   // -1..1

    // Session Marker (Skate 3 signature feature!)
    this.markerPos = new THREE.Vector3(0, 0.2, 0);
    this.markerYaw = 0;

    // Scoring & Line Combo
    this.totalScore = 0;
    this.comboScore = 0;
    this.comboMult = 1;
    this.comboTricks = [];
    this.comboTimer = 0;
    this.lastBanner = '';
    this.bannerTimer = 0;
  }

  setMode(newMode) {
    this.mode = newMode === 'BMX' ? 'BMX' : 'SKATE';
    this.bmxBarSpin = 0;
    this.bmxTargetBarSpin = 0;
    this.bmxTailwhip = 0;
    this.bmxTargetTailwhip = 0;
    this.bmxTabletop = 0;
    this.bmxXUp = 0;
    this.bmxNoHander = 0;
    this.bmxTurndown = 0;
    this.bmxSuperman = 0;
    this.bmxToboggan = 0;
    this.bmxNoFooter = 0;
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardPitch = 0;
    this.grabAmt = 0;
    this.grabType = '';
    this.showBanner(this.mode === 'BMX' ? 'BMX STREETS MODE' : 'SKATE 3 MODE');
  }

  reset(pos, yawDeg = 0) {
    this.pos.copy(pos);
    this.vel.set(0, 0, 0);
    this.yaw = THREE.MathUtils.degToRad(yawDeg);
    this.groundNormal.set(0, 1, 0);
    this.smoothNormal.set(0, 1, 0);
    this.state = 'GROUND';
    this.airTime = 0;
    this.landCompress = 0;
    this.crouchAmt = 0;
    this.pushPhase = 0;
    this.pushTimer = 0;
    this.flickState = 'IDLE';
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardPitch = 0;
    this.grabType = '';
    this.grabAmt = 0;
    this.grind = null;
    this.manualType = '';
    this.comboScore = 0;
    this.comboMult = 1;
    this.comboTricks = [];
    this.markerPos.copy(pos);
    this.markerYaw = this.yaw;
  }

  setSessionMarker() {
    this.markerPos.copy(this.pos);
    this.markerPos.y += 0.15;
    this.markerYaw = this.yaw;
    this.showBanner('SESSION MARKER SET');
  }

  gotoSessionMarker() {
    this.pos.copy(this.markerPos);
    this.vel.set(0, 0, 0);
    this.yaw = this.markerYaw;
    this.state = 'GROUND';
    this.grind = null;
    this.manualType = '';
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardPitch = 0;
    this.showBanner('BACK TO MARKER');
  }

  showBanner(text) {
    this.lastBanner = text;
    this.bannerTimer = 2.0;
  }

  addComboTrick(name, pts) {
    if (!name) return;
    if (this.comboTricks[this.comboTricks.length - 1] !== name) {
      this.comboTricks.push(name);
      this.comboMult = Math.min(10, this.comboTricks.length);
    }
    this.comboScore += pts;
    this.comboTimer = 2.6;
    this.showBanner(name);
  }

  bankCombo() {
    if (this.comboScore > 0) {
      const gained = Math.round(this.comboScore * this.comboMult);
      this.totalScore += gained;
      this.showBanner(`${this.comboTricks.slice(-2).join(' + ')}  +${gained}`);
      this.comboScore = 0;
      this.comboMult = 1;
      this.comboTricks = [];
    }
  }

  update(dt, input, collider) {
    const hdt = Math.min(dt, 0.04);
    this.bannerTimer = Math.max(0, this.bannerTimer - hdt);
    this.grindCooldown = Math.max(0, this.grindCooldown - hdt);
    this.pushCooldown = Math.max(0, this.pushCooldown - hdt);
    this.landCompress = Math.max(0, this.landCompress - hdt * 3.8);
    this.pumpBoost = Math.max(0, this.pumpBoost - hdt * 3.0);

    // Combo banking timer while rolling cleanly on flat ground
    if (this.state === 'GROUND' && !this.manualType && this.comboScore > 0) {
      this.comboTimer -= hdt;
      if (this.comboTimer <= 0) this.bankCombo();
    }

    // Smooth normal interpolation for buttery transitions
    this.smoothNormal.lerp(this.groundNormal, Math.min(1, hdt * 12)).normalize();

    // Update Flick-It gesture recognizer
    this._updateFlickIt(hdt, input);

    if (this.state === 'GRIND') {
      this._stepGrind(hdt, input);
    } else if (this.state === 'AIR') {
      this._stepAir(hdt, input, collider);
    } else {
      this._stepGround(hdt, input, collider);
    }

    // Clamp to park bounds cleanly
    const b = collider.bounds;
    if (this.pos.x < b.minX) { this.pos.x = b.minX; this.vel.x = Math.abs(this.vel.x) * 0.4; }
    if (this.pos.x > b.maxX) { this.pos.x = b.maxX; this.vel.x = -Math.abs(this.vel.x) * 0.4; }
    if (this.pos.z < b.minZ) { this.pos.z = b.minZ; this.vel.z = Math.abs(this.vel.z) * 0.4; }
    if (this.pos.z > b.maxZ) { this.pos.z = b.maxZ; this.vel.z = -Math.abs(this.vel.z) * 0.4; }
    if (this.pos.y < -8.0) this.gotoSessionMarker();

    // Update WebAudio continuous sounds
    const horizSpeed = Math.hypot(this.vel.x, this.vel.z);
    if (this.audio) {
      this.audio.updateContinuous(
        horizSpeed,
        this.state === 'GROUND' || this.state === 'MANUAL',
        this.state === 'GRIND',
        this.grind ? this.grind.spline.isMetal : false,
        this.matType
      );
    }
  }

  _updateFlickIt(dt, input) {
    // Right stick (rx, ry): ry > 0 = UP, ry < 0 = DOWN (standard screen/stick up-positive!)
    const rx = input.flickX;
    const ry = input.flickY;
    const mag = Math.hypot(rx, ry);
    const vy = (ry - this.prevStickY) / Math.max(dt, 0.008);

    const canPop = this.state === 'GROUND' || this.state === 'MANUAL' || this.state === 'GRIND' || this.coyoteTime > 0;

    // 1. Arm Ollie (pull right stick DOWN) or Nollie (push right stick UP)
    if (canPop) {
      if (this.flickState === 'IDLE') {
        if (ry < -0.52) {
          this.flickState = 'ARMED_DOWN';
          this.flickArmTime = 0;
          this.flickScoopX = 0;
        } else if (ry > 0.62 && Math.abs(rx) < 0.45 && this.state !== 'MANUAL') {
          this.flickState = 'ARMED_UP';
          this.flickArmTime = 0;
          this.flickScoopX = 0;
        }
      } else if (this.flickState === 'ARMED_DOWN') {
        this.flickArmTime += dt;
        // Track scoop direction (left/right while pulled down -> Shuvit / Tre Flip / Laser Flip!)
        if (Math.abs(rx) > Math.abs(this.flickScoopX)) this.flickScoopX = rx;
        // Detect upward flick!
        if (ry > 0.32 || (vy > 3.8 && ry > -0.15)) {
          this._triggerFlickTrick(false, rx, this.flickScoopX, this.flickArmTime);
          this.flickState = 'IDLE';
        } else if (mag < 0.22 && this.flickArmTime > 0.45) {
          this.flickState = 'IDLE';
        }
      } else if (this.flickState === 'ARMED_UP') {
        this.flickArmTime += dt;
        if (Math.abs(rx) > Math.abs(this.flickScoopX)) this.flickScoopX = rx;
        // Detect downward Nollie flick!
        if (ry < -0.32 || (vy < -3.8 && ry < 0.15)) {
          this._triggerFlickTrick(true, rx, this.flickScoopX, this.flickArmTime);
          this.flickState = 'IDLE';
        } else if (mag < 0.22 && this.flickArmTime > 0.45) {
          this.flickState = 'IDLE';
        }
      }

      // Keyboard quick-ollie (Space crouch & release)
      if (input.quickPop) {
        this._triggerFlickTrick(false, input.steer * 0.4, 0, Math.max(0.18, this.crouchAmt * 0.35));
        this.flickState = 'IDLE';
      }
      // Keyboard direct trick shortcuts (Skate: Kickflip/Heelflip/Shuvit/TreFlip | BMX: Tailwhip/Barspin/Crankflip/Whip-Bar)
      if (input.directTrick) {
        this._triggerNamedTrick(input.directTrick);
        this.flickState = 'IDLE';
      }

      // Smooth crouch anticipation when armed or holding crouch/pump
      const targetCrouch = (this.flickState !== 'IDLE' || input.crouch) ? 1.0 : 0.0;
      this.crouchAmt += (targetCrouch - this.crouchAmt) * Math.min(1, dt * 14);
    } else {
      // BMX Streets controller Flick-It in mid-air:
      // LB/modifier + RS left/right (or fast flick / direct keys) throws mid-air Tailwhips & Barspins!
      if (this.mode === 'BMX' && this.trickCaught && this.airTime > 0.10) {
        if (input.directTrick) {
          this._triggerBmxAirTrick(input.directTrick);
        } else if (input.trickMod && Math.abs(rx) > 0.65 && Math.abs(this.prevStickX) <= 0.65) {
          this._triggerBmxAirTrick(rx < 0 ? 'KICKFLIP' : 'HEELFLIP');
        }
      }
      this.flickState = 'IDLE';
      this.crouchAmt += (0 - this.crouchAmt) * Math.min(1, dt * 10);
    }

    // Manual entry on ground (gentle right stick halfway down or up without full pop)
    if (this.state === 'GROUND' && this.flickState === 'IDLE') {
      if (input.manual || (ry < -0.18 && ry > -0.52 && Math.abs(rx) < 0.35)) {
        this.state = 'MANUAL';
        this.manualType = 'MANUAL';
        this.manualBalance = 0;
        this.addComboTrick('MANUAL', 80);
      } else if (ry > 0.20 && ry < 0.58 && Math.abs(rx) < 0.35) {
        this.state = 'MANUAL';
        this.manualType = 'NOSE MANUAL';
        this.manualBalance = 0;
        this.addComboTrick('NOSE MANUAL', 90);
      }
    }

    this.prevStickX = rx;
    this.prevStickY = ry;
  }

  _triggerFlickTrick(isNollie, flickX, scoopX, armTime) {
    const scoop = Math.abs(scoopX) > 0.55;
    const side = Math.abs(flickX) > 0.32 ? Math.sign(flickX) : 0;
    const charge = Math.min(1.0, 0.55 + armTime * 1.4);

    if (this.mode === 'BMX') {
      let name = isNollie ? 'NOLLIE HOP' : 'BUNNYHOP';
      let whip = 0;
      let bar = 0;
      let pts = 110;
      if (scoop && side !== 0) {
        if (scoopX < 0) { name = 'WHIP TO BARSPIN'; whip = Math.PI * 2; bar = Math.PI * 2; pts = 650; }
        else { name = 'DOUBLE BARSPIN'; bar = Math.PI * 4; pts = 580; }
      } else if (scoop) {
        name = scoopX < 0 ? 'TAILWHIP' : 'OPP TAILWHIP';
        whip = scoopX < 0 ? Math.PI * 2 : -Math.PI * 2;
        pts = 380;
      } else if (side < 0) {
        name = 'TAILWHIP';
        whip = Math.PI * 2;
        pts = 380;
      } else if (side > 0) {
        name = 'BARSPIN';
        bar = Math.PI * 2;
        pts = 320;
      }
      this._launchBmxPop(name, whip, bar, pts, charge);
      return;
    }

    let name = isNollie ? 'NOLLIE' : 'OLLIE';
    let roll = 0;
    let yaw = 0;
    let pts = 100;

    if (scoop && side !== 0) {
      if (scoopX < -0.45 && flickX > 0.20) {
        name = isNollie ? 'NOLLIE 360 FLIP' : '360 FLIP';
        roll = Math.PI * 2;
        yaw = -Math.PI * 2;
        pts = 450;
      } else if (scoopX > 0.45 && flickX < -0.20) {
        name = isNollie ? 'NOLLIE LASER FLIP' : 'LASER FLIP';
        roll = -Math.PI * 2;
        yaw = Math.PI * 2;
        pts = 480;
      } else if (scoopX < 0) {
        name = isNollie ? 'NOLLIE VARIAL KICKFLIP' : 'VARIAL KICKFLIP';
        roll = Math.PI * 2;
        yaw = -Math.PI;
        pts = 320;
      } else {
        name = isNollie ? 'NOLLIE VARIAL HEEL' : 'VARIAL HEELFLIP';
        roll = -Math.PI * 2;
        yaw = Math.PI;
        pts = 340;
      }
    } else if (scoop) {
      name = scoopX < 0 ? (isNollie ? 'NOLLIE POP SHUVIT' : 'POP SHUVIT') : (isNollie ? 'NOLLIE FS SHUVIT' : 'FS POP SHUVIT');
      yaw = scoopX < 0 ? -Math.PI : Math.PI;
      pts = 200;
    } else if (side < 0) {
      name = isNollie ? 'NOLLIE KICKFLIP' : 'KICKFLIP';
      roll = Math.PI * 2;
      pts = 240;
    } else if (side > 0) {
      name = isNollie ? 'NOLLIE HEELFLIP' : 'HEELFLIP';
      roll = -Math.PI * 2;
      pts = 250;
    }

    this._launchPop(name, roll, yaw, pts, charge);
  }

  _triggerNamedTrick(kind) {
    if (this.mode === 'BMX') {
      if (kind === 'KICKFLIP') this._launchBmxPop('TAILWHIP', Math.PI * 2, 0, 380, 0.96);
      else if (kind === 'HEELFLIP') this._launchBmxPop('BARSPIN', 0, Math.PI * 2, 320, 0.95);
      else if (kind === 'SHUVIT') this._launchBmxPop('OPP TAILWHIP', -Math.PI * 2, 0, 400, 0.96);
      else if (kind === 'TREFLIP') this._launchBmxPop('WHIP TO BARSPIN', Math.PI * 2, Math.PI * 2, 650, 1.0);
      else this._launchBmxPop('BUNNYHOP', 0, 0, 110, 0.94);
      return;
    }
    if (kind === 'KICKFLIP') this._launchPop('KICKFLIP', Math.PI * 2, 0, 240, 0.92);
    else if (kind === 'HEELFLIP') this._launchPop('HEELFLIP', -Math.PI * 2, 0, 250, 0.92);
    else if (kind === 'SHUVIT') this._launchPop('POP SHUVIT', 0, -Math.PI, 200, 0.88);
    else if (kind === 'TREFLIP') this._launchPop('360 FLIP', Math.PI * 2, -Math.PI * 2, 450, 1.0);
    else this._launchPop('OLLIE', 0, 0, 100, 0.90);
  }

  _triggerBmxAirTrick(kind) {
    this.trickTimer = 0;
    this.trickCaught = false;
    this.bmxTailwhip = 0;
    this.bmxBarSpin = 0;
    if (kind === 'KICKFLIP' || kind === 'SHUVIT') {
      this.trickName = 'AIR TAILWHIP';
      this.bmxTargetTailwhip = kind === 'SHUVIT' ? -Math.PI * 2 : Math.PI * 2;
      this.bmxTargetBarSpin = 0;
      this.trickDuration = 0.52;
      this.addComboTrick('TAILWHIP', 380);
    } else if (kind === 'TREFLIP') {
      this.trickName = 'AIR WHIP TO BAR';
      this.bmxTargetTailwhip = Math.PI * 2;
      this.bmxTargetBarSpin = Math.PI * 2;
      this.trickDuration = 0.58;
      this.addComboTrick('WHIP TO BARSPIN', 650);
    } else {
      this.trickName = 'AIR BARSPIN';
      this.bmxTargetTailwhip = 0;
      this.bmxTargetBarSpin = Math.PI * 2;
      this.trickDuration = 0.36;
      this.addComboTrick('BARSPIN', 320);
    }
    if (this.audio) this.audio.playCatch();
  }

  _launchBmxPop(name, targetWhip, targetBar, pts, charge = 0.92) {
    this._launchPop(name, 0, 0, pts, charge + 0.18);
    this.bmxTailwhip = 0;
    this.bmxBarSpin = 0;
    this.bmxTargetTailwhip = targetWhip;
    this.bmxTargetBarSpin = targetBar;
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.trickDuration = Math.abs(targetWhip) > 0 ? 0.54 : (Math.abs(targetBar) > 0 ? 0.38 : 0.34);
  }

  _launchPop(name, targetRoll, targetYaw, pts, charge = 0.9) {
    const wasGrind = this.state === 'GRIND';
    const popSpeed = (wasGrind ? 6.4 : 6.9) + charge * 1.45;

    // Pop perpendicular to the surface + upward bias (authentic transition launch!)
    const n = this.state === 'GRIND' ? _up : this.groundNormal;
    this.vel.x += n.x * popSpeed * 0.42;
    this.vel.z += n.z * popSpeed * 0.42;
    this.vel.y = Math.max(this.vel.y * 0.72, 0) + popSpeed * (0.72 + 0.28 * n.y);

    if (wasGrind) {
      this.grind = null;
      this.grindCooldown = 0.34;
    }
    this.state = 'AIR';
    this.manualType = '';
    this.airTime = 0;
    this.coyoteTime = 0;
    this.trickName = name;
    this.trickTimer = 0;
    this.trickDuration = Math.abs(targetRoll) > 0 || Math.abs(targetYaw) > 0 ? 0.46 : 0.36;
    this.targetRoll = targetRoll;
    this.targetYaw = targetYaw;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardPitch = 0.34;
    this.trickCaught = false;
    this.airSpinAccum = 0;

    this.addComboTrick(name, pts);
    if (this.audio) this.audio.playPop(charge);
  }

  _stepGround(dt, input, collider) {
    this.coyoteTime = 0.14;
    const isManual = this.state === 'MANUAL';

    // Forward & right vectors in horizontal plane
    _fwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    _right.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));

    // Carve steering (smooth Skate 3 lean)
    const steer = input.steer;
    this.carveLean += (steer - this.carveLean) * Math.min(1, dt * 11);
    const hSpeed = Math.hypot(this.vel.x, this.vel.z);
    const turnRate = (1.55 + Math.min(1.1, hSpeed * 0.11)) * (isManual ? 0.75 : 1.0);
    this.yaw -= this.carveLean * turnRate * dt;

    // Recompute forward after steer and gently align velocity toward board direction (grip/carve)
    _fwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const speedAlong = this.vel.x * _fwd.x + this.vel.z * _fwd.z;
    const grip = input.brake ? 2.5 : 8.5;
    const targetVx = _fwd.x * speedAlong;
    const targetVz = _fwd.z * speedAlong;
    this.vel.x += (targetVx - this.vel.x) * Math.min(1, dt * grip);
    this.vel.z += (targetVz - this.vel.z) * Math.min(1, dt * grip);

    // Pushing / BMX Pedaling (synchronized leg kick / crank pedal impulse!)
    const maxPush = this.mode === 'BMX' ? MAX_PUSH_SPEED * 1.15 : MAX_PUSH_SPEED;
    if (input.push && !isManual && this.pushCooldown <= 0 && speedAlong < maxPush) {
      this.pushTimer = this.mode === 'BMX' ? 0.48 : 0.56;
      this.pushCooldown = this.mode === 'BMX' ? 0.44 : 0.62;
      if (this.audio) this.audio.playPush();
    }
    if (this.pushTimer > 0) {
      this.pushTimer = Math.max(0, this.pushTimer - dt);
      const dur = this.mode === 'BMX' ? 0.48 : 0.56;
      this.pushPhase = 1.0 - this.pushTimer / dur;
      if (this.mode === 'BMX' || (this.pushPhase > 0.22 && this.pushPhase < 0.65)) {
        const accel = (maxPush - Math.max(0, speedAlong)) * 2.25 + (this.mode === 'BMX' ? 5.8 : 4.8);
        this.vel.x += _fwd.x * accel * dt;
        this.vel.z += _fwd.z * accel * dt;
      }
    } else {
      this.pushPhase = 0;
    }

    // Brake / Powerslide
    if (input.brake) {
      const drag = Math.exp(-3.8 * dt);
      this.vel.x *= drag;
      this.vel.z *= drag;
    }

    // Slope gravity acceleration (authentic downhill & transition physics!)
    const n = this.groundNormal;
    // Project gravity (0, -G, 0) onto surface tangent plane
    const gDotN = -GRAVITY * n.y;
    _slopeVec.set(-gDotN * n.x, -GRAVITY - gDotN * n.y, -gDotN * n.z);
    this.vel.addScaledVector(_slopeVec, dt);

    // Authentic Skate 3 Transition Pumping! Holding pump/crouch on curved ramp (normal.y < 0.96) adds momentum!
    const slopeSteep = 1.0 - n.y;
    if (slopeSteep > 0.04 && (input.pump || input.crouch)) {
      const curSpd = Math.hypot(this.vel.x, this.vel.z);
      if (curSpd > 0.8 && curSpd < MAX_PUMP_SPEED) {
        const dirSign = speedAlong >= 0 ? 1 : -1;
        const pumpAccel = slopeSteep * 15.5;
        this.vel.x += _fwd.x * dirSign * pumpAccel * dt;
        this.vel.z += _fwd.z * dirSign * pumpAccel * dt;
        this.pumpBoost = Math.min(1, this.pumpBoost + dt * 3.5);
      }
    }

    // Gentle rolling friction (higher on grass/gravel!)
    const fric = this.matType === 2 ? 2.4 : (isManual ? 0.32 : 0.14);
    const damp = Math.exp(-fric * dt);
    this.vel.x *= damp;
    this.vel.z *= damp;

    // Integrate position
    const prevY = this.pos.y;
    this.pos.x += this.vel.x * dt;
    this.pos.z += this.vel.z * dt;

    // Wall collision sweep
    const wallN = collider.resolveWalls(this.pos, 0.40);
    if (wallN) {
      const vn = this.vel.x * wallN.x + this.vel.z * wallN.z;
      if (vn < 0) {
        this.vel.x -= wallN.x * vn * 1.15;
        this.vel.z -= wallN.z * vn * 1.15;
      }
    }

    // Sample ground surface under rider
    const hit = collider.sampleGround(this.pos.x, this.pos.y + 0.95, this.pos.z, 1.35);
    const curHoriz = Math.hypot(this.vel.x, this.vel.z);
    if (hit) {
      const stepY = hit.y - prevY;
      // Authentic BMX Streets / Skate 3 Quarterpipe & Spine AIRS!
      // When climbing a steep transition (normal.y < 0.88) fast and cresting onto a flat deck / coping lip:
      const crestingLip = (this.groundNormal.y < 0.88 && hit.normal.y > 0.94 && (this.vel.y > 1.6 || stepY > 0.04) && curHoriz > 3.6);
      if (crestingLip) {
        this.state = 'AIR';
        this.airTime = 0;
        this.manualType = '';
        this.pos.y = Math.max(hit.y + 0.08, prevY + Math.max(0.08, this.vel.y * dt));
        // Strong vertical air launch (higher in BMX mode!)
        const airBoost = this.mode === 'BMX' ? 0.92 : 0.76;
        const launchVy = Math.max(this.vel.y * 1.15, curHoriz * airBoost + (this.mode === 'BMX' ? 2.6 : 1.9));
        this.vel.y = Math.min(13.5, launchVy);
        // Quarterpipe Air pullback: unless holding push/forward to transfer onto deck/spine,
        // gently keep horizontal momentum inside the transition so you land back in the quarter cleanly!
        if (!input.push && this.groundNormal.y < 0.78) {
          this.vel.x = this.vel.x * 0.28 + this.groundNormal.x * curHoriz * 0.22;
          this.vel.z = this.vel.z * 0.28 + this.groundNormal.z * curHoriz * 0.22;
          this.addComboTrick(this.mode === 'BMX' ? 'QUARTER AIR' : 'LIP AIR', 220);
        } else {
          this.addComboTrick(this.mode === 'BMX' ? 'BIG AIR' : 'LIP AIR', 200);
        }
        if (this.audio) this.audio.playPop(0.85);
      } else {
        this.pos.y = hit.y;
        this.groundNormal.copy(hit.normal);
        this.matType = hit.matType;
        const slopeVy = stepY / Math.max(dt, 0.008);
        this.vel.y = THREE.MathUtils.lerp(this.vel.y, THREE.MathUtils.clamp(slopeVy, -14, 14), Math.min(1, dt * 16));
      }
    } else {
      // Rolled off a ledge / coping / spine lip -> smoothly go airborne with preserved vertical boost!
      if (this.groundNormal.y < 0.88 && curHoriz > 3.2) {
        this.vel.y = Math.max(this.vel.y, curHoriz * 0.78 + 2.0);
        this.addComboTrick(this.mode === 'BMX' ? 'SPINE AIR' : 'GAP AIR', 220);
      }
      this.state = 'AIR';
      this.airTime = 0;
      this.manualType = '';
    }

    // Manual balance & pitch
    if (isManual) {
      this.manualBalance += (Math.sin(performance.now() * 0.004) * 0.42 - input.flickY * 1.4) * dt;
      this.manualBalance = THREE.MathUtils.clamp(this.manualBalance, -1, 1);
      this.comboScore += 35 * dt;
      const targetPitch = this.manualType === 'MANUAL' ? 0.24 : -0.24;
      this.boardPitch += (targetPitch - this.boardPitch) * Math.min(1, dt * 12);
      // Exit manual if speed drops too low or stick released cleanly
      if (Math.hypot(this.vel.x, this.vel.z) < 0.7 || (!input.manual && Math.abs(input.flickY) < 0.10)) {
        this.state = 'GROUND';
        this.manualType = '';
      }
    } else {
      this.boardPitch += (0 - this.boardPitch) * Math.min(1, dt * 14);
    }

    // Smoothly reset board & BMX trick angles on ground
    this.boardRoll *= Math.exp(-16 * dt);
    this.boardYaw *= Math.exp(-16 * dt);
    this.grabAmt *= Math.exp(-14 * dt);
    this.grabType = '';
    this.bmxBarSpin *= Math.exp(-16 * dt);
    this.bmxTailwhip *= Math.exp(-16 * dt);
    this.bmxTabletop *= Math.exp(-14 * dt);
    this.bmxXUp *= Math.exp(-14 * dt);
    this.bmxNoHander *= Math.exp(-14 * dt);
    this.bmxTurndown *= Math.exp(-14 * dt);
    this.bmxSuperman *= Math.exp(-14 * dt);
    this.bmxToboggan *= Math.exp(-14 * dt);
    this.bmxNoFooter *= Math.exp(-14 * dt);
    this.bmxFlipPitch *= Math.exp(-14 * dt);
  }

  _stepAir(dt, input, collider) {
    this.airTime += dt;
    this.coyoteTime = Math.max(0, this.coyoteTime - dt);

    // Gravity
    this.vel.y -= GRAVITY * dt;

    // Smooth Skate 3 air spin (left stick X)
    const spinRate = 5.4;
    const dYaw = -input.steer * spinRate * dt;
    this.yaw += dYaw;
    this.airSpinAccum += Math.abs(dYaw);

    // Grabs (Skate: Indy/Melon) OR BMX Streets Full Air Trick Suite (Controller Right-Stick Flick-It + Triggers!)
    if (this.mode === 'BMX') {
      const rx = input.flickX;
      const ry = input.flickY;
      const bothTriggers = input.grabLeft && input.grabRight;
      const mod = Boolean(input.trickMod);

      // 1. SUPERMAN (LT + RT in air, or LB + RS Down, or Key 5)
      const wantSuperman = bothTriggers || (mod && ry < -0.55) || input.airPose === 'SUPERMAN';
      this.bmxSuperman = THREE.MathUtils.clamp(this.bmxSuperman + (wantSuperman ? 1 : -1) * dt * 8.5, 0, 1);
      if (this.bmxSuperman > 0.65) this.addComboTrick('SUPERMAN', 520);

      // 2. NO HANDER (RS Up in air, or Key 6)
      const wantNoHander = (!mod && !bothTriggers && ry > 0.55 && Math.abs(rx) < 0.55 && !input.grabRight) || input.airPose === 'NO_HANDER';
      this.bmxNoHander = THREE.MathUtils.clamp(this.bmxNoHander + (wantNoHander ? 1 : -1) * dt * 10, 0, 1);
      if (this.bmxNoHander > 0.65) this.addComboTrick('NO HANDER', 340);

      // 3. TURNDOWN (RS Down in air, or Key 7)
      const wantTurndown = (!mod && !bothTriggers && ry < -0.55 && Math.abs(rx) < 0.55) || input.airPose === 'TURNDOWN';
      this.bmxTurndown = THREE.MathUtils.clamp(this.bmxTurndown + (wantTurndown ? 1 : -1) * dt * 9.5, 0, 1);
      if (this.bmxTurndown > 0.65) this.addComboTrick('TURNDOWN', 420);

      // 4. TOBOGGAN (RT + RS Up, or Key 8)
      const wantToboggan = (input.grabRight && !input.grabLeft && ry > 0.45) || input.airPose === 'TOBOGGAN';
      this.bmxToboggan = THREE.MathUtils.clamp(this.bmxToboggan + (wantToboggan ? 1 : -1) * dt * 9.5, 0, 1);
      if (this.bmxToboggan > 0.65) this.addComboTrick('TOBOGGAN', 360);

      // 5. NO FOOTER (LT + RS Left/Right, or Key 9)
      const wantNoFooter = (input.grabLeft && !input.grabRight && Math.abs(rx) > 0.45) || input.airPose === 'NO_FOOTER';
      this.bmxNoFooter = THREE.MathUtils.clamp(this.bmxNoFooter + (wantNoFooter ? 1 : -1) * dt * 10, 0, 1);
      if (this.bmxNoFooter > 0.65) this.addComboTrick('NO FOOTER', 320);

      // 6. TABLETOP (LT alone or RS Left in air)
      const wantTabletop = (!bothTriggers && !wantNoFooter && (input.grabLeft || (!mod && rx < -0.55 && Math.abs(ry) < 0.55)));
      this.bmxTabletop = THREE.MathUtils.clamp(this.bmxTabletop + (wantTabletop ? 1 : -1) * dt * 9, 0, 1);
      if (this.bmxTabletop > 0.65) this.addComboTrick('TABLETOP', 260);

      // 7. X-UP (RT alone or RS Right in air)
      const wantXUp = (!bothTriggers && !wantToboggan && (input.grabRight || (!mod && rx > 0.55 && Math.abs(ry) < 0.55)));
      this.bmxXUp = THREE.MathUtils.clamp(this.bmxXUp + (wantXUp ? 1 : -1) * dt * 10, 0, 1);
      if (this.bmxXUp > 0.65) this.addComboTrick('X-UP', 240);

      // 8. BACKFLIP / FRONTFLIP (Left Stick Down/Up or S/W in air!)
      const flipInput = input.pitch || 0;
      if (Math.abs(flipInput) > 0.55 && this.airTime > 0.08) {
        const dFlip = -flipInput * 6.4 * dt;
        this.bmxFlipPitch += dFlip;
        this.bmxFlipAccum += dFlip;
      } else {
        const nearest = Math.round(this.bmxFlipPitch / (Math.PI * 2)) * (Math.PI * 2);
        this.bmxFlipPitch += (nearest - this.bmxFlipPitch) * Math.min(1, dt * 8);
      }
    } else if (input.grabLeft) {
      this.grabType = 'INDY GRAB';
      this.grabAmt = Math.min(1, this.grabAmt + dt * 11);
      if (this.grabAmt > 0.6) this.addComboTrick('INDY GRAB', 140);
    } else if (input.grabRight) {
      this.grabType = 'MELON GRAB';
      this.grabAmt = Math.min(1, this.grabAmt + dt * 11);
      if (this.grabAmt > 0.6) this.addComboTrick('MELON GRAB', 150);
    } else {
      this.grabAmt = Math.max(0, this.grabAmt - dt * 11);
      if (this.grabAmt < 0.05) this.grabType = '';
    }

    // Advance board flip / shuvit OR BMX Tailwhip / Barspin animation
    if (!this.trickCaught) {
      this.trickTimer += dt;
      const t = Math.min(1, this.trickTimer / this.trickDuration);
      const ease = 1 - Math.pow(1 - t, 2.3);
      if (this.mode === 'BMX') {
        this.bmxTailwhip = this.bmxTargetTailwhip * ease;
        this.bmxBarSpin = this.bmxTargetBarSpin * ease;
        this.boardPitch = Math.sin(t * Math.PI) * 0.28;
        if (t >= 1) {
          this.trickCaught = true;
          this.bmxTailwhip = 0;
          this.bmxBarSpin = 0;
          if (this.audio && (Math.abs(this.bmxTargetTailwhip) > 0 || Math.abs(this.bmxTargetBarSpin) > 0)) {
            this.audio.playCatch();
          }
        }
      } else {
        this.boardRoll = this.targetRoll * ease;
        this.boardYaw = this.targetYaw * ease;
        // Classic Ollie pitch curve: nose pops up, levels out at apex!
        this.boardPitch = Math.sin(t * Math.PI) * 0.34;
        if (t >= 1) {
          this.trickCaught = true;
          this.boardRoll = 0;
          this.boardYaw = 0;
          if (this.audio && (Math.abs(this.targetRoll) > 0 || Math.abs(this.targetYaw) > 0)) {
            this.audio.playCatch();
          }
        }
      }
    } else {
      this.boardPitch += (0 - this.boardPitch) * Math.min(1, dt * 8);
    }

    // Move in air
    const prevY = this.pos.y;
    this.pos.addScaledVector(this.vel, dt);

    // Wall collision in air
    const wallN = collider.resolveWalls(this.pos, 0.40);
    if (wallN) {
      const vn = this.vel.x * wallN.x + this.vel.z * wallN.z;
      if (vn < 0) {
        this.vel.x -= wallN.x * vn * 1.1;
        this.vel.z -= wallN.z * vn * 1.1;
      }
    }

    // Spline Grind snap check when descending onto a rail / coping / ledge!
    if (this.vel.y < 1.8 && this.grindCooldown <= 0 && this.airTime > 0.09) {
      const gHit = collider.findNearestGrind(this.pos, this.vel, 0.56);
      if (gHit) {
        this._enterGrind(gHit, input);
        return;
      }
    }

    // Landing check
    if (this.vel.y <= 0.6) {
      const hit = collider.sampleGround(this.pos.x, Math.max(prevY, this.pos.y) + 0.55, this.pos.z, 2.4);
      if (hit && this.pos.y <= hit.y + 0.08) {
        const impact = Math.abs(this.vel.y) / 9.0;
        this.pos.y = hit.y;
        this.groundNormal.copy(hit.normal);
        this.matType = hit.matType;

        // Award spin & BMX flip bonus (180 / 360 / 540 / 720 + Backflip / Frontflip!)
        const deg = THREE.MathUtils.radToDeg(this.airSpinAccum);
        if (deg >= 660) this.addComboTrick('720 SPIN', 620);
        else if (deg >= 490) this.addComboTrick('540 SPIN', 420);
        else if (deg >= 300) this.addComboTrick('360 SPIN', 260);
        else if (deg >= 135) this.addComboTrick('180 SPIN', 130);

        if (this.mode === 'BMX') {
          const flipDeg = THREE.MathUtils.radToDeg(this.bmxFlipAccum);
          if (flipDeg >= 270) this.addComboTrick('BACKFLIP', 580);
          else if (flipDeg <= -270) this.addComboTrick('FRONTFLIP', 620);
        }

        // Project velocity smoothly onto landing ramp slope (butter transition landings!)
        const vn = this.vel.dot(hit.normal);
        if (vn < 0) this.vel.addScaledVector(hit.normal, -vn);
        // Align yaw gently toward velocity direction on transition landings
        if (Math.hypot(this.vel.x, this.vel.z) > 1.4 && hit.normal.y < 0.94) {
          this.yaw = Math.atan2(this.vel.x, this.vel.z);
        }

        this.state = 'GROUND';
        this.landCompress = Math.min(1.0, 0.35 + impact * 0.65);
        this.boardRoll = 0;
        this.boardYaw = 0;
        this.boardPitch = 0;
        this.grabAmt = 0;
        this.grabType = '';
        this.bmxBarSpin = 0;
        this.bmxTailwhip = 0;
        this.bmxTabletop = 0;
        this.bmxXUp = 0;
        this.bmxNoHander = 0;
        this.bmxTurndown = 0;
        this.bmxSuperman = 0;
        this.bmxToboggan = 0;
        this.bmxNoFooter = 0;
        this.bmxFlipPitch = 0;
        this.bmxFlipAccum = 0;
        if (this.audio) this.audio.playLand(impact);
      }
    }
  }

  _enterGrind(gHit, input) {
    const s = gHit.spline;
    const speedAlong = Math.abs(this.vel.x * s.dir.x + this.vel.z * s.dir.z);
    const grindSpeed = Math.max(4.4, Math.min(13.5, speedAlong * 1.06));

    // Determine grind type from approach yaw & stick input (Skate grinds OR BMX Peg Grinds!)
    const railYaw = Math.atan2(s.dir.x * gHit.sign, s.dir.z * gHit.sign);
    let relAngle = Math.atan2(Math.sin(this.yaw - railYaw), Math.cos(this.yaw - railYaw));
    let typeName = this.mode === 'BMX' ? 'DOUBLE PEG GRIND' : '50-50 GRIND';
    let boardAngle = 0;
    let pitch = 0;

    if (this.mode === 'BMX') {
      if (input.flickY < -0.25) {
        typeName = 'ICEPICK GRIND';
        pitch = 0.30;
      } else if (input.flickY > 0.25) {
        typeName = 'TOOTHPICK GRIND';
        pitch = -0.26;
      } else if (input.steer < -0.35 || relAngle < -0.45) {
        typeName = 'FEEBLE GRIND';
        boardAngle = -0.26;
      } else if (input.steer > 0.35 || relAngle > 0.45) {
        typeName = 'SMITH GRIND';
        boardAngle = 0.26;
        pitch = -0.14;
      }
    } else if (Math.abs(relAngle) > 0.65) {
      typeName = relAngle > 0 ? 'FS BOARDSLIDE' : 'BS BOARDSLIDE';
      boardAngle = Math.sign(relAngle) * (Math.PI * 0.46);
    } else if (input.flickY < -0.25) {
      typeName = '5-0 GRIND';
      pitch = 0.22;
    } else if (input.flickY > 0.25) {
      typeName = 'NOSEGRIND';
      pitch = -0.22;
    } else if (Math.abs(input.steer) > 0.45) {
      typeName = 'CROOKED GRIND';
      boardAngle = input.steer * 0.34;
      pitch = -0.18;
    }

    this.state = 'GRIND';
    this.grind = {
      spline: s,
      t: gHit.t,
      sign: gHit.sign,
      speed: grindSpeed,
      railYaw,
      typeName,
      boardAngle,
      pitch,
    };
    this.pos.copy(gHit.point);
    this.pos.y += 0.05;
    this.yaw = railYaw;
    this.groundNormal.set(0, 1, 0);
    this.boardRoll = 0;
    this.boardYaw = boardAngle;
    this.boardPitch = pitch;
    this.grindBalance = 0;
    this.landCompress = 0.35;
    this.addComboTrick(typeName, 180);
    if (this.audio) this.audio.playLand(0.45);
  }

  _stepGrind(dt, input) {
    const g = this.grind;
    if (!g) { this.state = 'AIR'; return; }

    // Advance along spline
    g.t += g.sign * g.speed * dt;
    // Slight slope speed change along inclined rails/hubbas
    g.speed = Math.max(3.2, g.speed - g.spline.dir.y * g.sign * GRAVITY * 0.55 * dt);
    this.pos.copy(g.spline.a).addScaledVector(g.spline.dir, THREE.MathUtils.clamp(g.t, 0, g.spline.len));
    this.pos.y += 0.05;
    this.vel.copy(g.spline.dir).multiplyScalar(g.sign * g.speed);
    this.yaw = g.railYaw;
    this.boardYaw += (g.boardAngle - this.boardYaw) * Math.min(1, dt * 14);
    this.boardPitch += (g.pitch - this.boardPitch) * Math.min(1, dt * 14);

    // Balance wobble & continuous grind score
    this.grindBalance += (Math.sin(performance.now() * 0.0055) * 0.45 + input.steer * 1.2) * dt;
    this.grindBalance = THREE.MathUtils.clamp(this.grindBalance, -1, 1);
    this.comboScore += 95 * dt;

    // Exit cleanly off the end of the spline
    if (g.t <= 0.02 || g.t >= g.spline.len - 0.02) {
      this.vel.y = Math.max(this.vel.y, 2.2);
      this.grind = null;
      this.grindCooldown = 0.25;
      this.state = 'AIR';
      this.airTime = 0;
      this.boardYaw = 0;
      this.boardPitch = 0;
    }
  }
}
