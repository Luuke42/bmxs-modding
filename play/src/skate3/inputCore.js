/**
 * play/src/skate3/inputCore.js
 * Direct port of skate-3-rust-engine/crates/skate-core/src:
 *   - point_graph.rs (PointGraph<N>)
 *   - input/angle.rs (left_stick_angle)
 *   - input/steering_intentions.rs
 *   - input/riding_intentions.rs
 *   - input/manual_intentions.rs
 *   - input/trick_intentions.rs
 *   - input/anticipation_intentions.rs
 *   - input/body_flip_signal.rs
 *   - input/power_sliding.rs
 *
 * Preserves the exact Skate 3 TU3 thresholds, math, and intent semantics.
 */

export class PointGraph {
  /**
   * @param {number[]} x Monotonically non-decreasing knot X coordinates
   * @param {number[]} y Corresponding knot Y values
   */
  constructor(x, y) {
    this.x = x;
    this.y = y;
    this.n = x.length;
  }

  /** TU3 PointGraph::Evaluate (0x82481E10) */
  evaluate(input) {
    const n = this.n;
    const xs = this.x;
    const ys = this.y;
    if (input < xs[0]) return ys[0];
    if (!(input < xs[n - 1])) return ys[n - 1];
    for (let upper = 1; upper < n; upper++) {
      if (!(input < xs[upper])) continue;
      const lower = upper - 1;
      const width = xs[upper] - xs[lower];
      if (width <= 0) return ys[upper];
      const slope = (ys[upper] - ys[lower]) / width;
      return slope * (input - xs[lower]) + ys[lower];
    }
    return ys[0];
  }
}

/**
 * TU3 left_stick_angle (input/angle.rs):
 * angle = 0 when stick is straight DOWN (0, -1),
 * angle = +/-PI when stick is straight UP (0, +1),
 * angle = +PI/2 when stick is RIGHT (+1, 0),
 * angle = -PI/2 when stick is LEFT (-1, 0).
 */
export function leftStickAngle(x, y) {
  if (x === 0 && y === 0) return 0;
  return Math.atan2(x, -y);
}

/**
 * TU3 steering_intentions::produce (825999F0).
 * Consumes left stick [x, y] (y positive UP) and returns { turn, hardTurn, hardTurnCrouch }.
 */
export function produceSteeringIntentions(lx, ly, actorFlags = 0) {
  const allowed = (actorFlags & 1) === 0;
  if (!allowed) {
    return { turn: 0, hasTurn: false, hardTurn: 0, hasHardTurn: false, hardTurnCrouch: 0 };
  }
  const angle = leftStickAngle(lx, ly);
  const absAngle = Math.abs(angle);
  const length = (lx === 0 && ly === 0) ? 0 : Math.hypot(lx, ly);
  const signedLength = lx >= 0 ? length : -length;

  // 0x40433333 = 3.05, 0x40166666 = 2.35, 0x3fb6db6d = 1/0.7 = 1.4285715
  let turn;
  if (ly > 0) {
    if (absAngle > 3.05) {
      turn = 0;
    } else if (absAngle > 2.35) {
      turn = ((3.05 - absAngle) * 1.4285715) * signedLength;
    } else {
      turn = signedLength;
    }
  } else {
    turn = lx;
  }

  // 0x3f666666 = 0.9, 0x3fb1eb85 = 1.39, 0x3f68f5c3 = 0.91, 0xc0055556 = -2.0833335
  const active = length > 0.9 && !(absAngle > 1.39) && !(absAngle < 0.91);
  let hard = (absAngle - 1.39) * -2.0833335;
  if (hard < 0.001) hard = 0.001;
  hard = angle >= 0 ? hard : -hard;

  return {
    turn,
    hasTurn: turn !== 0,
    hardTurn: active ? hard : 0,
    hasHardTurn: active,
    hardTurnCrouch: active ? Math.abs(hard * 0.85) : 0,
  };
}

/**
 * TU3 riding_intentions::produce (825999F0):
 * Push, Brake, BodySpin, KickTurn, Steering, Crouch, LeftSlide/RightSlide (Powerslide), GrabWorld.
 */
export function produceRidingIntentions(pad, prevPad, actorFlags = 0, prefs = {}) {
  const lx = pad.lx;
  const ly = pad.ly;
  const allowedPush = (actorFlags & (1 << 11)) === 0;
  let rightPush = Boolean(pad.a) && allowedPush;
  let leftPush = Boolean(pad.x) && allowedPush;
  let newRight = rightPush && (!prevPad.a || pad.aHeldTime < 0.3);
  let newLeft = leftPush && (!prevPad.x || pad.xHeldTime < 0.3);

  const angle = leftStickAngle(lx, ly);
  const fromForward = angle >= 0 ? (Math.PI - angle) : (-Math.PI - angle);
  const length = Math.hypot(lx, ly);

  if (prefs.automaticPushEnabled && allowedPush && !(rightPush || leftPush)
      && Math.abs(fromForward) < 0.6 && length > 0.8) {
    if (prefs.automaticPushRight !== false) {
      rightPush = true;
      newRight = true;
    } else {
      leftPush = true;
      newLeft = true;
    }
  }
  if ((actorFlags & (1 << 6)) !== 0 && rightPush && leftPush) {
    rightPush = false;
    leftPush = false;
    newRight = false;
    newLeft = false;
  }

  const steering = produceSteeringIntentions(lx, ly, actorFlags);
  const lt = pad.lt;
  const rt = pad.rt;
  const trigMax = Math.max(lt, rt);
  const crouchActive = Math.abs(angle) > 1.92 || lt > 0 || rt > 0;
  const crouch = crouchActive ? trigMax : 0;

  // TU3 Powerslide intent windows (8259A430..A50C)
  const SLIDE_SCALE = 0.28004956;
  const HALF_PI = Math.PI * 0.5;
  let rightSlideStart = false;
  let leftSlideStart = false;
  let leftSlide = null;
  let rightSlide = null;
  if ((actorFlags & (1 << 8)) === 0 && length > 0.9) {
    if (angle > 0 && angle < 0.91) rightSlideStart = true;
    if (angle > -0.91 && angle < 0) leftSlideStart = true;
    if (angle > -2.0 && angle < HALF_PI) leftSlide = -((angle + 2.0) * SLIDE_SCALE);
    if (angle > -HALF_PI && angle < 2.0) rightSlide = (2.0 - angle) * SLIDE_SCALE;
  }

  return {
    brake: Boolean(pad.b) && (actorFlags & (1 << 7)) === 0,
    newPush: newRight || newLeft,
    rightPush,
    leftPush,
    pushing: rightPush || leftPush,
    hippyJumpHeld: Boolean(pad.a && pad.x) || Boolean(pad.hippyJump),
    bodySpin: (actorFlags & (1 << 1)) === 0 ? lx : 0,
    kickTurn: (actorFlags & 1) === 0 ? lx : 0,
    turn: steering.turn,
    hasTurn: steering.hasTurn,
    hardTurn: steering.hardTurn,
    hasHardTurn: steering.hasHardTurn,
    hardTurnCrouch: steering.hardTurnCrouch,
    crouch,
    rightSlideStart,
    leftSlideStart,
    leftSlide,
    rightSlide,
    grabWorld: Boolean(pad.rb),
  };
}

/**
 * TU3 manual_intentions::produce (8259BA28):
 * Continuous Manual & ManualBrake (> 0.9 stick magnitude).
 */
export function produceManualIntentions(rx, ry, actorFlags = 0) {
  if ((actorFlags & (1 << 9)) !== 0) {
    return { hasManual: false, manual: 0, hasManualBrake: false, manualBrake: 0 };
  }
  const length = Math.hypot(rx, ry);
  const hasManual = ry !== 0 && length > 0.12;
  const manual = hasManual ? (ry > 0 ? length : -length) : 0;
  // 0x3f666666 = 0.9, 0x411ffffe = 10.0
  const hasManualBrake = length > 0.9;
  const brakeMag = hasManualBrake ? (length - 0.9) * 10.0 : 0;
  return {
    hasManual,
    manual,
    hasManualBrake,
    manualBrake: hasManualBrake ? (ry > 0 ? brakeMag : -brakeMag) : 0,
  };
}

/**
 * TU3 anticipation_intentions::produce (8259AD0C..AD40):
 * Right-stick anticipation angle & magnitude (tail hold -> Ollie crouch, nose hold -> Nollie crouch).
 */
export function produceAnticipationIntentions(rx, ry) {
  if (rx === 0 && ry === 0) return { active: false, mag: 0, angle: 0 };
  return {
    active: true,
    mag: Math.hypot(rx, ry),
    angle: leftStickAngle(rx, ry), // 0 = straight down (Ollie), +/-PI = straight up (Nollie)
  };
}

/**
 * TU3 trick_intentions::produce (825999F0):
 * Ground/Air Grabs, DarkCatch (B or RB), Dismount/NoFoot (B), BoardAdjust, TweakX/Y, HandPlant tweaks.
 */
export function produceTrickIntentions(pad, prevPad) {
  const lt = pad.lt;
  const rt = pad.rt;
  const rx = pad.rx;
  const ry = pad.ry;

  // Ground grabs require full trigger press (or digital keyboard grab >= 0.95); air grabs any positive trigger
  const leftGroundGrab = lt >= 0.95;
  const rightGroundGrab = rt >= 0.95;
  const leftAirGrab = lt > 0.08;
  const rightAirGrab = rt > 0.08;

  const dismount = Boolean(pad.b);
  const newDismount = dismount && !prevPad.b;

  // TU3 dark_flags = B (bit 20) | RB (bit 28)
  const darkCatch = Boolean(pad.rb);
  const newDarkCatch = darkCatch && !prevPad.rb;

  const boardAdjustMag = Math.hypot(rx, ry);
  const boardAdjustAngle = boardAdjustMag > 0 ? Math.atan2(rx, -ry) : 0;

  return {
    leftGroundGrab,
    rightGroundGrab,
    leftAirGrab,
    rightAirGrab,
    dismount,
    newDismount,
    darkCatch,
    newDarkCatch,
    grabWorld: Boolean(pad.rb),
    boardAdjustMag,
    boardAdjustAngle,
    tweakX: rx,
    tweakY: ry,
    oneFootRight: Boolean(pad.a),
    oneFootLeft: Boolean(pad.x),
    newOneFootRight: Boolean(pad.a && !prevPad.a),
    newOneFootLeft: Boolean(pad.x && !prevPad.x),
  };
}

/**
 * TU3 BodyFlippingSignal (82BA3380/35E0/3790) from input/body_flip_signal.rs.
 * Keeps gesture & takeoff windows open so FrontFlip/BackFlip trigger smoothly right at takeoff.
 */
export class BodyFlipSignal {
  constructor(gestureWindow = 0.28, takeoffWindow = 0.35) {
    this.gestureWindow = gestureWindow;
    this.takeoffWindow = takeoffWindow;
    this.gestureTime = gestureWindow;
    this.takeoffTime = takeoffWindow;
    this.selected = -1; // 0 = FrontFlip, 1 = BackFlip
  }

  reset() {
    this.gestureTime = this.gestureWindow;
    this.takeoffTime = this.takeoffWindow;
    this.selected = -1;
  }

  /**
   * @param {boolean} frontPresent FrontFlip gesture active
   * @param {boolean} backPresent BackFlip gesture active
   * @param {boolean} inAir True when filtered category == AIR (2)
   * @param {number} dt Timestep
   * @returns {number} -1 = none, 0 = FrontFlip, 1 = BackFlip
   */
  update(frontPresent, backPresent, inAir, dt) {
    if (frontPresent) {
      this.gestureTime = 0;
      this.selected = 0;
    } else if (backPresent) {
      this.gestureTime = 0;
      this.selected = 1;
    } else {
      this.gestureTime = Math.min(this.gestureTime + dt, this.gestureWindow);
    }

    const gestureOk = this.gestureTime < this.gestureWindow;
    if (inAir) {
      this.takeoffTime = Math.min(this.takeoffTime + dt, this.takeoffWindow);
    } else {
      this.takeoffTime = 0;
    }
    const takeoffOk = this.takeoffTime > 0 && this.takeoffTime < this.takeoffWindow;
    return (gestureOk && takeoffOk) ? this.selected : -1;
  }
}

/**
 * TU3 PowerSliding controller (82BB28E8) from input/power_sliding.rs.
 */
export class PowerSlideController {
  constructor() {
    this.elapsed = 0;
    this.prevRight = 0;
    this.prevLeft = 0;
    this.active = false;
    this.dir = 0; // -1 = left (BS/FS), +1 = right
    this.slideTime = 0;
    this.minSpeed = 2.6;
    this.minSlideTime = 0.22;
    this.stopTime = new PointGraph([0.0, 0.35, 0.7, 1.0], [0.55, 0.42, 0.26, 0.14]);
  }

  reset() {
    this.elapsed = 0;
    this.prevRight = 0;
    this.prevLeft = 0;
    this.active = false;
    this.dir = 0;
    this.slideTime = 0;
  }

  update(onGround, speed, ridingIntents, alignment, dt) {
    const right = ridingIntents.rightSlide ?? 0;
    const left = ridingIntents.leftSlide ?? 0;
    if (!onGround) {
      this.active = false;
      this.dir = 0;
      this.slideTime = 0;
      this.elapsed = 0;
      this.prevRight = right;
      this.prevLeft = left;
      return { active: false, started: false, exited: false, dir: 0 };
    }

    const fast = speed > this.minSpeed;
    let started = false;
    let exited = false;

    if (!this.active) {
      if (fast && ridingIntents.rightSlideStart && this.prevRight < right) {
        this.active = true;
        this.dir = 1;
        this.slideTime = 0;
        this.elapsed = 0;
        started = true;
      } else if (fast && ridingIntents.leftSlideStart && this.prevLeft > left) {
        this.active = true;
        this.dir = -1;
        this.slideTime = 0;
        this.elapsed = 0;
        started = true;
      }
    } else {
      this.slideTime += dt;
      const stopThresh = this.stopTime.evaluate(Math.abs(alignment));
      const lowSideSlip = Math.abs(alignment) > 0.88;
      this.elapsed = lowSideSlip ? this.elapsed + dt : 0;
      const stop = this.elapsed > stopThresh;
      const holding = this.dir > 0 ? (ridingIntents.rightSlide !== null) : (ridingIntents.leftSlide !== null);
      if (this.slideTime > this.minSlideTime && (!holding || !fast || stop)) {
        this.active = false;
        this.dir = 0;
        exited = true;
      }
    }

    this.prevRight = right;
    this.prevLeft = left;
    return { active: this.active, started, exited, dir: this.dir };
  }
}
