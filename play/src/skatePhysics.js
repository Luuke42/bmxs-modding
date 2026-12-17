// Authentic Skate 3 Physics & Flick-It Trick Engine
// Inspired by Skate 3 & SK8-ENGINE/skate-3-rust-engine mechanics (Flick-It anticipation,
// carving, pumping transitions, manuals, spline grinds, grabs, air spins, line combos).
import * as THREE from 'three';

const _up = new THREE.Vector3(0, 1, 0);
const _fwd = new THREE.Vector3();
const _right = new THREE.Vector3();
const _slopeVec = new THREE.Vector3();
const _qRotN = new THREE.Quaternion();
const _prevN = new THREE.Vector3();
const _prevPos = new THREE.Vector3();
const _tmpV = new THREE.Vector3();

const GRAVITY = 17.8;
const MAX_PUSH_SPEED = 7.6;   // Realistic park pedal/push speed (~27 km/h max on flat!)
const MAX_PUMP_SPEED = 13.5;  // Realistic high-quarter / big-ramp pump speed (~48 km/h)
const HOP_STD_VY = Math.sqrt(2 * GRAVITY * 0.70);   // Exact 70 cm standard bunnyhop (4.99 m/s)
const HOP_TUCK_VY = Math.sqrt(2 * GRAVITY * 1.10);  // Exact 110 cm tucked bunnyhop (6.26 m/s)
const HOP_BABY_VY = Math.sqrt(2 * GRAVITY * 0.40);  // Exact 40 cm R3 babyhop (3.77 m/s)
const WHEELBASE = 0.92;       // Single-track bicycle wheelbase (m)

export class Skate3Physics {
  constructor(audio) {
    this.audio = audio;
    this.mode = 'SKATE'; // 'SKATE' | 'BMX' | 'MTB' | 'FIXIE'
    this.fixieSkidAmt = 0;

    // World state
    this.pos = new THREE.Vector3(0, 0.2, 0);
    this.vel = new THREE.Vector3(0, 0, 0);
    this.yaw = 0; // Travel heading in radians (+Z = 0, +X = PI/2)
    this.groundNormal = new THREE.Vector3(0, 1, 0);
    this.smoothNormal = new THREE.Vector3(0, 1, 0);
    this.rideFwd = new THREE.Vector3(0, 0, 1);
    this.smoothRideFwd = new THREE.Vector3(0, 0, 1);
    this.launchNormal = new THREE.Vector3(0, 1, 0);
    this.activeTransfer = null;
    this.lastSteerInput = 0;
    this.lastTriggerLean = 0;
    this.lastR1 = false;
    this.lastInput = null;
    this.bmxSpinHoldKind = '';
    this.bmxSpinCount = 1;
    this.matType = 0;

    // Core states: 'GROUND' | 'AIR' | 'GRIND' | 'MANUAL' | 'WALK' | 'DRONE'
    this.state = 'GROUND';
    this.walkCycle = 0;
    this.walkGrounded = true;
    this.walkCamYaw = 0;
    this.droneYaw = 0;
    this.dronePitch = -0.12;
    this.airTime = 0;
    this.coyoteTime = 0;
    this.landCompress = 0; // 0..1 landing knee absorption spring
    this.landImpulse = 0;  // Raw vertical impact speed for spring-damper body physics
    this.crouchAmt = 0;    // 0..1 ollie / pump crouch anticipation
    this.carveLean = 0;    // -1..1 smooth steering input
    this.rollAngle = 0;    // Single-track bicycle lean angle (rad, + = lean RIGHT into right turn!)
    this.rollVel = 0;      // Single-track roll angular velocity
    this.yawRate = 0;      // Current yaw angular velocity (rad/s)
    this.signedSpeed = 0;  // + forward, - fakie (backward!)
    this.isFakie = false;  // Freecoaster fakie rolling state!
    this.isSwitch = false; // Skateboard Regular (false) vs Switch (true) stance!
    this.kickturnTimer = 0; // Active BMX momentum-based fakie-out kickturn timer
    this.kickturnDur = 0.42;
    this.kickturnDir = -1;
    this.kickturnTargetAngle = Math.PI;
    this.footjamWhipTimer = 0; // Active (>0) during B/Circle + R1/RB ground Footjam Tailwhip
    this.footjamWhipDir = -1;
    this.prevFootjamCombo = false;

    // Physics-driven Tailwhip / Footjam Whip rigid-body dynamics (rear foot-kick torque + circular handlebar Hula-Hoop drive!)
    this.whipActive = false;
    this.whipMode = '';        // '' | 'AIR' | 'FOOTJAM'
    this.whipDir = 0;          // -1 = CW (-Y), +1 = CCW (+Y)
    this.whipOmega = 0;        // Real frame angular velocity around headtube [rad/s]
    this.whipKickTimer = 0;    // Remaining initial rear-foot push duration [s]
    this.whipKickDur = 0.105;  // Total foot-kick impulse duration [s]
    this.whipKickForce = 0;    // Normalized 0..1 active foot push force on rear triangle
    this.whipBarDrive = 0;     // 0..1 active circular handlebar orbit drive strength
    this.whipBarX = 0;         // Real circular handlebar orbit offset X [m] (+X left, -X right)
    this.whipBarZ = 0;         // Real circular handlebar orbit offset Z [m] (+Z fwd, -Z back)
    this.whipBarY = 0;         // Subtle vertical bar-stirring pump [m]
    this.whipBarTwist = 0;     // Rhythmic handlebar twist synced to circular drive [rad]
    this.whipTargetRevs = 1;   // Target full 360 revolutions (increments seamlessly when held)
    this.whipCatching = false; // True when rider stops stirring and catches frame with feet
    this.whipElapsed = 0;      // Elapsed seconds since foot kick started
    this.whipKickTorque = 0;   // Telemetry: instantaneous foot-kick torque [N*m]
    this.whipBarTorque = 0;    // Telemetry: instantaneous circular-bar drive torque [N*m]
    this.tuckApplied = false; // Whether 110cm tuck boost was applied on current hop
    this.tuckAmt = 0;      // 0..1 smooth knee tuck animation
    this.pumpBoost = 0;    // visual pump extension impulse
    this.bodyPumpPos = 0;  // -1 (LS Down crouch) .. +1 (LS Up tall push/extend)
    this.bodyPumpVel = 0;  // derivative of bodyPumpPos (>0 pushing up!)
    this.pumpPreload = 0;  // 0..1 stored leg compression energy from crouching
    this.hopPumpBonus = 0; // 0..1 timed upward-pump boost right before hop
    this.hopPumpTimer = 0;

    // Clean-room 2-Wheel BMX / 2-Truck Skateboard vehicle dynamics
    this.wheelSlopePitch = 0;  // Real front-vs-rear axle terrain slope pitch (rad)
    this.wheelSagY = 0;        // Vertical crest/trough clearance along normal
    this.frontWheelGround = true;
    this.rearWheelGround = true;
    this.centripetalG = 0;     // Real transition centripetal acceleration v * |dN/dt| (m/s^2)
    this.slipAngle = 0;        // Real lateral tire / 99A urethane slip angle (rad)
    this.revertSlip = 0;       // Post-landing off-axis revert/scrub angle
    this.manualPitch = 0;      // Inverted-pendulum manual / nose-manual pitch
    this.manualPitchVel = 0;
    this.manualPivotVel = 0;   // Momentum-driven Fakie Manual / Nose Manual 180+ swing velocity
    this.tailspinVel = 0;      // Rear-wheel landing spin continuation (360 Tailtap / Tailspin)
    this.tailspinTimer = 0;    // Remaining rear-wheel tailspin rollout window
    this.tailspinAccum = 0;    // Degrees rotated on rear wheel during tailspin
    this.fakieSliderActive = false; // Kevin Porter Fakie Slider (R1 / L1 during Fakie!)
    this.fakieSliderDir = 0;   // -1 = CW (R1), +1 = CCW (L1)
    this.fakieSliderTimer = 0;
    this.bailTimer = 0;        // Brief bike tip-over / wash-out recovery (e.g., over-steering out of a Feeble!)
    this.bailDir = 1;
    this.manualExitHopTimer = 0; // Brief window when snapping RS from Manual -> Up to pop out cleanly
    this.manualExitHopKind = ''; // 'MANUAL' | 'NOSE'
    this.preloadPitch = 0;     // 2-stage Skate tail-snap lever preload (BMX stays level until jump!)
    this.airYawVel = 0;        // Real 3D air spin angular velocity (rad/s) with rotational inertia
    this.airFlipVel = 0;       // Real 3D backflip/frontflip angular velocity (rad/s)
    this.carveWindup = 0;      // Pre-carve yawRate memory
    this.carveMomentum = 0;    // Physics pre-carve angular momentum built by ground tire cornering torque!
    this.airAngularMomentum = 0; // Conserved air angular momentum L = I * omega carried off the ground
    this.airSpinInertia = 1.0; // Normalized body+bike rotational inertia I(t) (tuck lowers I -> pirouette speedup!)
    this.prevSpeedAlong = 0;   // For longitudinal inertia weight transfer (accel/brake pitch)

    // Push animation cycle
    this.pushTimer = 0;
    this.pushPhase = 0;    // 0..1 when pushing
    this.pushCooldown = 0;

    // Skate 3 / Skater XL dual-stick foot state
    this.flickState = 'IDLE'; // 'IDLE' | 'ARMED_DOWN' | 'ARMED_UP'
    this.flickArmTime = 0;
    this.flickCenterTime = 0; // Time stick has actually rested in neutral center (prevents canceling mid-flick!)
    this.flickScoopX = 0;  // Tracks quarter-circle scoop for Shuvit / Tre Flip / Laser Flip
    this.prevStickX = 0;
    this.prevStickY = 0;
    this.footStickFront = { x: 0, y: 0 }; // Live Skater XL front-foot stick (LS Regular / RS Switch)
    this.footStickBack = { x: 0, y: 0 };  // Live Skater XL back-foot stick  (RS Regular / LS Switch)
    this.prevFrontX = 0;
    this.prevFrontY = 0;
    this.prevBackX = 0;
    this.prevBackY = 0;
    this.xlPopStance = '';   // '' | 'TAIL' | 'NOSE'
    this.xlArmTime = 0;
    this.xlScoopX = 0;       // Max signed lateral scoop while armed
    this.xlScoopArc = 0;     // Cumulative rim sweep for 180 vs 360 Shuvit / Tre / Laser / 360 Inward Heel!
    this.xlHighPop = false;
    this.xlIsNollie = false;
    this.skateShuvSteps = 0; // -2,-1,0,+1,+2
    this.skateFlipDir = 0;   // -1 Heelflip, 0 none, +1 Kickflip
    this.skateFlipCount = 1; // 1 = Single, 2 = Double, 3 = Triple, 4 = Quad!
    this.skateShuvCount = 1;
    this.skateSpinWindup = 0; // LT/RT pre-pop shoulder spin windup in Skate mode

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
    this.bmxBarSpinVel = 0;
    this.airStickArmedDown = true;
    this.airStickArmedLeft = true;
    this.airStickArmedRight = true;
    this.airStickDownWait = 0;
    this.airStickLeftWait = 0;
    this.airStickRightWait = 0;
    this._resetWhipPhysics();
    this.bmxCrankflip = 0;
    this.bmxTargetCrankflip = 0;
    this.bmxHopPhase = 0;     // 0..1 normalized 3-phase bunnyhop/nollie curve
    this.bmxIsNollie = false; // true when popping Nollie (rear lifts first)
    this.bmxTabletop = 0;     // 0..1 smooth tabletop roll
    this.bmxInvert = 0;       // 0..1 R1+L1+RS Left/Right steep BMX Invert!
    this.bmxInvertDir = 1;    // +1 left invert, -1 right oppo invert
    this.bmxXUp = 0;          // 0..1.4 normalized X-Up intensity
    this.bmxXUpActive = false;
    this.bmxXUpDir = -1;      // -1 = CW (R1 + RS Right), +1 = CCW / Oppo (L1 + RS Right)
    this.bmxXUpBumper = '';   // 'R1' | 'L1' | 'KB_CW' | 'KB_CCW'
    this.bmxXUpAngle = 0;     // Live handlebar X-Up angle in rad (0 -> +-180 deg -> +-250 deg tweak!)
    this.bmxXUpVel = 0;       // Live handlebar X-Up angular velocity (rad/s)
    this.bmxXUpTweak = 0;     // 0..1 tweak past 180 deg toward 250 deg
    this.bmxXUpOnGround = false; // True when landing & riding in X-Up Ride!
    this.bmxNoHander = 0;     // 0..1 arms wide off bars (L1+R1+RS Up)!
    this.bmxOneHander = 0;    // 0..1 single hand off bars (R1/L1 + RS Up)!
    this.bmxOneHanderSide = 1;// +1 right hand off (R1), -1 left hand off (L1)
    this.bmxTurndown = 0;     // 0..1 R1+L1+RS Down-Right turndown!
    this.bmxTurndownDir = 1;
    this.bmxSuperman = 0;     // 0..1 legs extended straight back (L1+L2+R2+RS Up)!
    this.bmxToboggan = 0;     // 0..1 one hand grabs seat + +-90 deg bars + nose dive!
    this.bmxTobogganDir = 1;  // +1 right hand grabs seat (R1), -1 left hand grabs seat (L1)
    this.bmxNoFooter = 0;     // 0..1 both feet kicked wide off pedals
    this.bmxOneFooter = 0;    // 0..1 single foot kicked off pedal (L2/R2 + RS)!
    this.bmxOneFooterSide = 1;// +1 right foot off (R2), -1 left foot off (L2)
    this.bmxOneFooterDirX = 0;
    this.bmxOneFooterDirY = 0;
    this.skateAirYaw = 0;     // Skater XL dual-stick air board yaw for setting up grinds!
    this.skateAirPitch = 0;   // Skater XL dual-stick air board pitch for setting up grinds!
    this.skateAirRoll = 0;    // Skater XL dual-stick air board tilt/pinch for crooks/smiths!
    this.bmxFlipPitch = 0;    // Backflip / Frontflip pitch angle
    this.bmxFlipAccum = 0;    // Accumulated flip radians in air
    this.airStickPitch = 0;   // +-20 deg gentle RS pitch in air when NO triggers/bumpers held
    this.airStickYaw = 0;     // +-45 deg stylish RS sideways tweak/yaw in air when NO triggers/bumpers held
    this.airQuarterRoll = 0;  // Persistent sideways bank angle maintained throughout quarterpipe airs & flyouts!
    this.rearSlideAmt = 0;    // 0..1 LT+RT rear-wheel drift / skid intensity
    this.manualHoldTimer = 0; // Hold duration in half-stick manual zone before triggering
    this.manualHoldDir = 0;   // -1 manual, +1 nose manual

    // Grind state
    this.grind = null;        // { spline, t, sign, typeName, boardAngle, speed }
    this.grindCooldown = 0;
    this.grindBalance = 0;    // -1..1

    // Automatic Wallride state
    this.wallride = null;     // { normal, horizTan, timer, matType }
    this.wallrideCooldown = 0;
    this.wallrideCandidate = null;

    // Manual state
    this.manualType = '';     // '' | 'MANUAL' | 'NOSE MANUAL'
    this.manualBalance = 0;   // -1..1

    // Session Marker (Skate 3 signature feature!)
    this.markerPos = new THREE.Vector3(0, 0.2, 0);
    this.markerYaw = 0;
    this.markerNormal = new THREE.Vector3(0, 1, 0);

    // Trick display banner (NO trick score / NO points!)
    this.lastBanner = '';
    this.bannerTimer = 0;
  }

  get isBike() {
    return this.mode !== 'SKATE';
  }

  setMode(newMode) {
    const up = String(newMode || 'SKATE').toUpperCase();
    this.mode = (up === 'BMX' || up === 'BMX24' || up === 'MTB' || up === 'FIXIE') ? up : 'SKATE';
    this.fixieSkidAmt = 0;
    this.bmxBarSpin = 0;
    this.bmxTargetBarSpin = 0;
    this._resetWhipPhysics();
    this.bmxCrankflip = 0;
    this.bmxTargetCrankflip = 0;
    this.bmxTabletop = 0;
    this.bmxInvert = 0;
    this.bmxXUp = 0;
    this.bmxXUpActive = false;
    this.bmxXUpDir = -1;
    this.bmxXUpBumper = '';
    this.bmxXUpAngle = 0;
    this.bmxXUpVel = 0;
    this.bmxXUpTweak = 0;
    this.bmxXUpOnGround = false;
    this.bmxNoHander = 0;
    this.bmxOneHander = 0;
    this.bmxTurndown = 0;
    this.bmxSuperman = 0;
    this.bmxToboggan = 0;
    this.bmxNoFooter = 0;
    this.bmxOneFooter = 0;
    this.skateAirYaw = 0;
    this.skateAirPitch = 0;
    this.skateAirRoll = 0;
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.airStickPitch = 0;
    this.airStickYaw = 0;
    this.airQuarterRoll = 0;
    this.rearSlideAmt = 0;
    this.manualHoldTimer = 0;
    this.manualHoldDir = 0;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardPitch = 0;
    this.grabAmt = 0;
    this.grabType = '';
    const modeBanners = { BMX: 'BMX STREETS MODE', BMX24: '24" CRUISER BMX', MTB: 'HARDTAIL MTB MODE', FIXIE: 'FIXED GEAR MODE', SKATE: 'SKATE MODE' };
    this.showBanner(modeBanners[this.mode] || 'BMX STREETS MODE');
  }

  reset(pos, yawDeg = 0) {
    this.pos.copy(pos);
    this.vel.set(0, 0, 0);
    this.yaw = THREE.MathUtils.degToRad(yawDeg);
    this.groundNormal.set(0, 1, 0);
    this.smoothNormal.set(0, 1, 0);
    this.rideFwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw)).normalize();
    this.smoothRideFwd.copy(this.rideFwd);
    this.launchNormal.set(0, 1, 0);
    this.activeTransfer = null;
    this.wallride = null;
    this.wallrideCandidate = null;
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
    this.wallride = null;
    this.wallrideCooldown = 0;
    this.wallrideCandidate = null;
    this.manualType = '';
    this.manualPivotVel = 0;
    this.tailspinVel = 0;
    this.tailspinTimer = 0;
    this.tailspinAccum = 0;
    this.fakieSliderActive = false;
    this.fakieSliderDir = 0;
    this.fakieSliderTimer = 0;
    this.bailTimer = 0;
    this.manualExitHopTimer = 0;
    this.manualExitHopKind = '';
    this.rollAngle = 0;
    this.rollVel = 0;
    this.isFakie = false;
    this.isSwitch = false;
    this.kickturnTimer = 0;
    this._resetWhipPhysics();
    this.prevFootjamCombo = false;
    this.signedSpeed = 0;
    this.tuckAmt = 0;
    this.tuckApplied = false;
    this.landImpulse = 0;
    this.bodyPumpPos = 0;
    this.bodyPumpVel = 0;
    this.pumpPreload = 0;
    this.hopPumpBonus = 0;
    this.hopPumpTimer = 0;
    this.wheelSlopePitch = 0;
    this.wheelSagY = 0;
    this.frontWheelGround = true;
    this.rearWheelGround = true;
    this.centripetalG = 0;
    this.slipAngle = 0;
    this.revertSlip = 0;
    this.manualPitch = 0;
    this.manualPitchVel = 0;
    this.preloadPitch = 0;
    this.airYawVel = 0;
    this.airFlipVel = 0;
    this.carveWindup = 0;
    this.carveMomentum = 0;
    this.airAngularMomentum = 0;
    this.airSpinInertia = 1.0;
    this.prevSpeedAlong = 0;
    this.bmxCrankflip = 0;
    this.bmxTargetCrankflip = 0;
    this.bmxInvert = 0;
    this.bmxXUp = 0;
    this.bmxXUpActive = false;
    this.bmxXUpDir = -1;
    this.bmxXUpBumper = '';
    this.bmxXUpAngle = 0;
    this.bmxXUpVel = 0;
    this.bmxXUpTweak = 0;
    this.bmxXUpOnGround = false;
    this.airStickPitch = 0;
    this.airStickYaw = 0;
    this.airQuarterRoll = 0;
    this.rearSlideAmt = 0;
    this.manualHoldTimer = 0;
    this.manualHoldDir = 0;
    this.xlPopStance = '';
    this.xlArmTime = 0;
    this.xlScoopX = 0;
    this.xlScoopArc = 0;
    this.xlHighPop = false;
    this.skateShuvSteps = 0;
    this.skateFlipDir = 0;
    this.skateFlipCount = 1;
    this.skateShuvCount = 1;
    this.skateSpinWindup = 0;
    this.footStickFront.x = 0; this.footStickFront.y = 0;
    this.footStickBack.x = 0; this.footStickBack.y = 0;
    this.walkCycle = 0;
    this.walkGrounded = true;
    this.walkCamYaw = this.yaw;
    this.droneYaw = this.yaw;
    this.dronePitch = -0.12;
    this.markerPos.copy(pos);
    this.markerYaw = this.yaw;
    this.markerNormal.set(0, 1, 0);
  }

  setSessionMarker(overrideYaw = null) {
    this.markerPos.copy(this.pos);
    this.markerPos.y += 0.10;
    if (overrideYaw !== null && Number.isFinite(overrideYaw)) {
      this.markerYaw = overrideYaw;
    } else if (this.state === 'DRONE') {
      this.markerYaw = this.droneYaw;
    } else if (this.state === 'WALK') {
      this.markerYaw = this.walkCamYaw;
    } else {
      this.markerYaw = Math.hypot(this.rideFwd.x, this.rideFwd.z) > 0.2
        ? Math.atan2(this.rideFwd.x, this.rideFwd.z)
        : this.yaw;
    }
    this.markerNormal.copy(this.groundNormal.y > 0.5 ? this.groundNormal : _up).normalize();
    this.showBanner('SESSION MARKER SET');
  }

  gotoSessionMarker() {
    this.pos.copy(this.markerPos);
    this.vel.set(0, 0, 0);
    this.yaw = this.markerYaw;
    this.groundNormal.copy(this.markerNormal);
    this.smoothNormal.copy(this.markerNormal);
    this.rideFwd.set(Math.sin(this.markerYaw), 0, Math.cos(this.markerYaw));
    this.rideFwd.addScaledVector(this.groundNormal, -this.rideFwd.dot(this.groundNormal));
    if (this.rideFwd.lengthSq() > 1e-6) this.rideFwd.normalize();
    else this.rideFwd.set(Math.sin(this.markerYaw), 0, Math.cos(this.markerYaw));
    this.smoothRideFwd.copy(this.rideFwd);
    this.walkCamYaw = this.markerYaw;
    this.droneYaw = this.markerYaw;
    this.state = 'GROUND';
    this.grind = null;
    this.wallride = null;
    this.wallrideCooldown = 0;
    this.wallrideCandidate = null;
    this.manualType = '';
    this.manualPivotVel = 0;
    this.fakieSliderActive = false;
    this.bailTimer = 0;
    this.tailspinTimer = 0;
    this.tailspinVel = 0;
    this.kickturnTimer = 0;
    this.isFakie = false;
    this.rollAngle = 0;
    this.rollVel = 0;
    this.yawRate = 0;
    this.carveLean = 0;
    this.carveWindup = 0;
    this.carveMomentum = 0;
    this.airYawVel = 0;
    this.airAngularMomentum = 0;
    this.airQuarterRoll = 0;
    this._resetWhipPhysics();
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardPitch = 0;
    this.showBanner('BACK TO MARKER');
  }

  showBanner(text) {
    this.lastBanner = text;
    this.bannerTimer = 1.9;
  }

  addComboTrick(name, _pts = 0) {
    if (!name) return;
    this.showBanner(name);
  }

  bankCombo() {
    // Intentionally disabled: no trick points!
  }

  enterWalkMode(camYaw = this.yaw) {
    this.state = 'WALK';
    this.grind = null;
    this.wallride = null;
    this.wallrideCooldown = 0;
    this.wallrideCandidate = null;
    this.manualType = '';
    this.activeTransfer = null;
    this.vel.set(0, 0, 0);
    this.groundNormal.set(0, 1, 0);
    this.smoothNormal.set(0, 1, 0);
    this.walkCamYaw = camYaw;
    this.walkGrounded = true;
    this.isFakie = false;
    this.rollAngle = 0;
    this.boardPitch = 0;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.showBanner('ON FOOT');
  }

  enterDroneMode(startPos, camYaw = this.yaw) {
    this.state = 'DRONE';
    this.grind = null;
    this.wallride = null;
    this.wallrideCooldown = 0;
    this.wallrideCandidate = null;
    this.manualType = '';
    this.activeTransfer = null;
    this.pos.copy(startPos);
    this.vel.set(0, 0, 0);
    this.droneYaw = camYaw;
    this.dronePitch = -0.12;
    this.groundNormal.set(0, 1, 0);
    this.smoothNormal.set(0, 1, 0);
    this.isFakie = false;
    this.showBanner('DRONE CAMERA');
  }

  exitOffBoardMode(collider) {
    const wasDrone = this.state === 'DRONE';
    const targetYaw = wasDrone ? this.droneYaw : this.yaw;
    let spawn = this.pos.clone();
    if (collider) {
      const hit = collider.sampleGround(spawn.x, spawn.y + 0.8, spawn.z, wasDrone ? 32.0 : 4.0);
      if (hit) {
        spawn.y = hit.y;
        this.groundNormal.copy(hit.normal);
        this.smoothNormal.copy(hit.normal);
      } else if (wasDrone) {
        spawn.copy(this.markerPos);
        this.groundNormal.set(0, 1, 0);
        this.smoothNormal.set(0, 1, 0);
      }
    }
    this.pos.copy(spawn);
    this.vel.set(0, 0, 0);
    this.yaw = targetYaw;
    this.rideFwd.set(Math.sin(targetYaw), 0, Math.cos(targetYaw));
    this.rideFwd.addScaledVector(this.groundNormal, -this.rideFwd.dot(this.groundNormal));
    if (this.rideFwd.lengthSq() > 1e-6) this.rideFwd.normalize();
    else this.rideFwd.set(Math.sin(targetYaw), 0, Math.cos(targetYaw));
    this.smoothRideFwd.copy(this.rideFwd);
    this.state = 'GROUND';
    this.isFakie = false;
    this.rollAngle = 0;
    this.rollVel = 0;
    this.boardPitch = 0;
    this.boardRoll = 0;
    this.boardYaw = 0;
    const rideLabels = { BMX: 'RIDE BMX', BMX24: 'RIDE 24" BMX', MTB: 'RIDE MTB', FIXIE: 'RIDE FIXIE', SKATE: 'RIDE BOARD' };
    this.showBanner(rideLabels[this.mode] || 'RIDE BMX');
  }

  _stepWalk(dt, input, collider) {
    // Right stick / Arrows orbit camera around walking character
    const lookX = input.hasGamepad ? (input.rsX || 0) : (input.flickX || 0);
    this.walkCamYaw -= lookX * 2.5 * dt;

    // Left stick / WASD moves camera-relative!
    const moveX = input.hasGamepad ? (input.lsX || 0) : (input.steer || 0);
    const moveZ = input.hasGamepad ? (input.lsY || 0) : (input.pitch || 0);
    const moveMag = Math.min(1, Math.hypot(moveX, moveZ));
    const sprint = Boolean(input.r1 || input.l2 || input.r2 || (input.push && !input.hasGamepad));
    const walkSpd = sprint ? 5.8 : 3.3;

    if (moveMag > 0.08) {
      const fwdX = Math.sin(this.walkCamYaw);
      const fwdZ = Math.cos(this.walkCamYaw);
      // RH right vector for (fwdX, 0, fwdZ) is (-fwdZ, 0, fwdX)
      const rightX = -fwdZ;
      const rightZ = fwdX;
      const dirX = fwdX * moveZ + rightX * moveX;
      const dirZ = fwdZ * moveZ + rightZ * moveX;
      const dLen = Math.hypot(dirX, dirZ) || 1;
      const nx = dirX / dLen;
      const nz = dirZ / dLen;
      this.vel.x += (nx * walkSpd * moveMag - this.vel.x) * Math.min(1, dt * 14);
      this.vel.z += (nz * walkSpd * moveMag - this.vel.z) * Math.min(1, dt * 14);
      const tgtYaw = Math.atan2(nx, nz);
      const diff = Math.atan2(Math.sin(tgtYaw - this.yaw), Math.cos(tgtYaw - this.yaw));
      this.yaw += diff * Math.min(1, dt * 12);
    } else {
      this.vel.x *= Math.exp(-14 * dt);
      this.vel.z *= Math.exp(-14 * dt);
    }

    // Jump on foot (Space / A / R3)
    const wantJump = Boolean(input.quickPop || input.babyHop || (input.hasGamepad && input.push));
    if (this.walkGrounded && wantJump) {
      this.vel.y = 5.8;
      this.walkGrounded = false;
      if (this.audio) this.audio.playPop(0.5);
    }

    this.vel.y -= GRAVITY * dt;
    this.pos.addScaledVector(this.vel, dt);

    // Wall collision (keeps walker outside walls while letting feet step up 0.45 m stairs/curbs!)
    const wn = collider.resolveWheelCollision(this.pos, _up, 0.24, true);
    if (wn) {
      const vn = this.vel.x * wn.x + this.vel.z * wn.z;
      if (vn < 0) {
        this.vel.x -= wn.x * vn;
        this.vel.z -= wn.z * vn;
      }
    }

    const hit = collider.sampleGround(this.pos.x, this.pos.y + 0.55, this.pos.z, 2.5);
    if (hit && this.vel.y <= 0.4 && this.pos.y <= hit.y + 0.14) {
      this.pos.y = hit.y;
      this.vel.y = 0;
      this.walkGrounded = true;
    } else if (!hit || this.pos.y > hit.y + 0.24) {
      this.walkGrounded = false;
    }

    this.groundNormal.set(0, 1, 0);
    this.rideFwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const hSpd = Math.hypot(this.vel.x, this.vel.z);
    if (this.walkGrounded && hSpd > 0.15) {
      this.walkCycle += hSpd * dt * 2.55;
    }
  }

  _stepDrone(dt, input) {
    // Right stick / Arrows look around freely (Yaw + Pitch)
    const lookX = input.hasGamepad ? (input.rsX || 0) : (input.flickX || 0);
    const lookY = input.hasGamepad ? (input.rsY || 0) : (input.flickY || 0);
    this.droneYaw -= lookX * 2.4 * dt;
    this.dronePitch = THREE.MathUtils.clamp(this.dronePitch + lookY * 1.9 * dt, -1.25, 1.25);

    // Left stick / WASD fly smoothly in 3D drone frame; RT/Space/A = Up, LT/B = Down, R1/Shift = Boost!
    const moveX = input.hasGamepad ? (input.lsX || 0) : (input.steer || 0);
    const moveZ = input.hasGamepad ? (input.lsY || 0) : (input.pitch || 0);
    const upVal = Math.max(input.r2Val || 0, (input.crouch || (input.hasGamepad && input.push)) ? 1 : 0);
    const downVal = Math.max(input.l2Val || 0, (input.hasGamepad && input.brake) ? 1 : 0);
    const moveY = upVal - downVal;

    const boost = Boolean(input.r1 || (!input.hasGamepad && input.push));
    const flySpd = boost ? 16.5 : 8.5;

    const cp = Math.cos(this.dronePitch);
    const sp = Math.sin(this.dronePitch);
    const fwdX = Math.sin(this.droneYaw) * cp;
    const fwdY = sp;
    const fwdZ = Math.cos(this.droneYaw) * cp;
    const rightX = -Math.cos(this.droneYaw);
    const rightZ = Math.sin(this.droneYaw);

    const tgtVx = (fwdX * moveZ + rightX * moveX) * flySpd;
    const tgtVy = (fwdY * moveZ + moveY * 0.85) * flySpd;
    const tgtVz = (fwdZ * moveZ + rightZ * moveX) * flySpd;

    this.vel.x += (tgtVx - this.vel.x) * Math.min(1, dt * 8.5);
    this.vel.y += (tgtVy - this.vel.y) * Math.min(1, dt * 8.5);
    this.vel.z += (tgtVz - this.vel.z) * Math.min(1, dt * 8.5);
    this.pos.addScaledVector(this.vel, dt);
    this.pos.y = Math.max(0.35, this.pos.y);
    this.yaw = this.droneYaw;
  }

  update(dt, input, collider) {
    this._collider = collider;
    this.lastInput = input;
    this.lastSteerInput = input.steer || 0;
    this.lastTriggerLean = THREE.MathUtils.clamp((input.r2Val || 0) - (input.l2Val || 0), -1, 1);
    this.lastR1 = Boolean(input.r1);
    const hdt = Math.min(dt, 0.04);
    this.bannerTimer = Math.max(0, this.bannerTimer - hdt);
    this.grindCooldown = Math.max(0, this.grindCooldown - hdt);
    this.wallrideCooldown = Math.max(0, this.wallrideCooldown - hdt);
    this.pushCooldown = Math.max(0, this.pushCooldown - hdt);
    this.landCompress = Math.max(0, this.landCompress - hdt * 3.8);
    this.landImpulse = 0;
    this.pumpBoost = Math.max(0, this.pumpBoost - hdt * 3.0);

    // Smooth normal & 3D tangent forward basis for gimbal-free 0..90 deg vert transitions & realistic slanted Vert Airs!
    if (this.state === 'AIR') {
      if (this.activeTransfer) {
        // Spine / Hip / Box transfer: stay pitched along launch transition on rise, then smoothly arch into landing slope!
        if (this.vel.y > 1.6 && this.launchNormal.y < 0.85) {
          _tmpV.copy(_up).lerp(this.launchNormal, 0.58).normalize();
        } else if (this.vel.y > -0.6) {
          _tmpV.copy(_up).lerp(this.activeTransfer.normal, 0.44).normalize();
        } else {
          _tmpV.copy(_up).lerp(this.activeTransfer.normal, 0.78).normalize();
        }
        _tmpV.y = Math.max(_tmpV.y, 0.42);
        _tmpV.normalize();
        this.groundNormal.lerp(_tmpV, Math.min(1, hdt * 5.8)).normalize();
      } else if (this.launchNormal.y < 0.88) {
        // Real BMX/Skate Vert & Quarterpipe Air: keep bike & rider strongly banked sideways to the quarter wall throughout the entire air!
        const steepness = THREE.MathUtils.clamp((0.92 - this.launchNormal.y) / 0.62, 0.42, 1.0);
        const tiltWeight = this.vel.y > 1.2
          ? 0.80 * steepness
          : (this.vel.y < -1.2 ? 0.88 * steepness : 0.78 * steepness);
        _tmpV.copy(_up).lerp(this.launchNormal, tiltWeight).normalize();
        _tmpV.y = Math.max(_tmpV.y, 0.24); // Strong ~55..76 deg quarterpipe bank without gimbal lock!
        _tmpV.normalize();
        this.groundNormal.lerp(_tmpV, Math.min(1, hdt * 6.5)).normalize();
      } else if (this.wallrideCandidate && this.wallrideCandidate.tHit < 0.25) {
        // Confirmed ballistic wallride impact imminent -> pre-bank bike smoothly into the wall face!
        // (If jump clears wall or lands on top, wallrideCandidate is null so bike stays 100% level!)
        const approachFrac = THREE.MathUtils.clamp(1.0 - this.wallrideCandidate.tHit / 0.25, 0.15, 1.0);
        _tmpV.copy(_up).lerp(this.wallrideCandidate.normal, approachFrac * 0.78).normalize();
        this.groundNormal.lerp(_tmpV, Math.min(1, hdt * 11.5)).normalize();
      } else {
        // Flatground Bunnyhop / Ollie / Flyout: level cleanly to horizontal
        this.groundNormal.lerp(_up, Math.min(1, hdt * 4.5)).normalize();
      }
      this.rideFwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      this.rideFwd.addScaledVector(this.groundNormal, -this.rideFwd.dot(this.groundNormal));
      if (this.rideFwd.lengthSq() > 1e-6) this.rideFwd.normalize();
      else this.rideFwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    }
    this.smoothNormal.lerp(this.groundNormal, Math.min(1, hdt * 16)).normalize();
    this.smoothRideFwd.lerp(this.rideFwd, Math.min(1, hdt * 18));
    this.smoothRideFwd.addScaledVector(this.smoothNormal, -this.smoothRideFwd.dot(this.smoothNormal));
    if (this.smoothRideFwd.lengthSq() > 1e-6) this.smoothRideFwd.normalize();
    else this.smoothRideFwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));

    // Off-board Walking & Free-Floating Drone Camera bypass riding trick logic cleanly!
    if (this.state === 'DRONE') {
      this._stepDrone(hdt, input);
    } else if (this.state === 'WALK') {
      this._stepWalk(hdt, input, collider);
    } else {
      // Update Flick-It / Skater XL dual-stick gesture recognizer
      if (this.mode === 'SKATE' && input.hasGamepad) {
        this._updateSkaterXL(hdt, input);
      } else {
        this._updateFlickIt(hdt, input);
      }

      if (this.state === 'GRIND') {
        this._stepGrind(hdt, input);
      } else if (this.state === 'WALLRIDE') {
        this._stepWallride(hdt, input, collider);
      } else if (this.state === 'AIR') {
        this._stepAir(hdt, input, collider);
      } else {
        this._stepGround(hdt, input, collider);
      }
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

  _nameSkateTrick(shuvSteps, flipDir, flipCount, isNollie, isSwitch) {
    const absShuv = Math.abs(shuvSteps);
    const shuvSign = Math.sign(shuvSteps); // -1 = BS Shuvit, +1 = FS Shuvit
    let base = 'OLLIE';
    if (flipDir === 0) {
      if (absShuv === 0) base = isNollie ? 'NOLLIE' : 'OLLIE';
      else if (absShuv === 1) base = shuvSign < 0 ? 'POP SHUVIT' : 'FS POP SHUVIT';
      else if (absShuv === 2) base = shuvSign < 0 ? '360 SHUVIT' : 'FS 360 SHUVIT';
      else base = shuvSign < 0 ? '540 SHUVIT' : 'FS 540 SHUVIT';
    } else if (absShuv === 0) {
      const fName = flipDir > 0 ? 'KICKFLIP' : 'HEELFLIP';
      const mult = flipCount === 2 ? 'DOUBLE ' : (flipCount === 3 ? 'TRIPLE ' : (flipCount >= 4 ? 'QUAD ' : ''));
      base = `${mult}${fName}`;
    } else if (absShuv === 1) {
      const mult = flipCount === 2 ? 'DOUBLE ' : (flipCount >= 3 ? 'TRIPLE ' : '');
      if (flipDir > 0) base = shuvSign < 0 ? `${mult}VARIAL KICKFLIP` : `${mult}HARDFLIP`;
      else base = shuvSign > 0 ? `${mult}VARIAL HEELFLIP` : `${mult}INWARD HEELFLIP`;
    } else {
      const mult = flipCount === 2 ? 'DOUBLE ' : (flipCount >= 3 ? 'TRIPLE ' : '');
      if (flipDir > 0) base = shuvSign < 0 ? `${mult}360 FLIP` : `${mult}360 HARDFLIP`;
      else base = shuvSign > 0 ? `${mult}LASER FLIP` : `${mult}360 INWARD HEELFLIP`;
    }
    if (isNollie && base !== 'NOLLIE') return `NOLLIE ${base}`;
    if (!isNollie && isSwitch) return `SWITCH ${base}`;
    return base;
  }

  _updateSkaterXL(dt, input) {
    // Authentic Skater XL Dual-Stick Foot Control:
    //   Left Stick = Left Foot | Right Stick = Right Foot (automatically mirrored for Switch!)
    //   LT / RT Triggers = Carve / Lean / Pre-Windup & Air Spin!
    const sw = Boolean(this.isSwitch);
    const stSign = sw ? -1 : 1; // Regular: LS=front, RS=back, left(-)=Kickflip/BS-Shuvit; Switch mirrors cleanly!
    const fx = sw ? (input.rsX || 0) : (input.lsX || 0);
    const fy = sw ? (input.rsY || 0) : (input.lsY || 0);
    const bx = sw ? (input.lsX || 0) : (input.rsX || 0);
    const by = sw ? (input.lsY || 0) : (input.rsY || 0);

    this.footStickFront.x = fx;
    this.footStickFront.y = fy;
    this.footStickBack.x = bx;
    this.footStickBack.y = by;

    const fVx = (fx - this.prevFrontX) / Math.max(dt, 0.008);
    const fVy = (fy - this.prevFrontY) / Math.max(dt, 0.008);
    const bVx = (bx - this.prevBackX) / Math.max(dt, 0.008);
    const bVy = (by - this.prevBackY) / Math.max(dt, 0.008);

    const canPop = this.state === 'GROUND' || this.state === 'MANUAL' || this.state === 'GRIND' || this.coyoteTime > 0;
    const trigSteer = THREE.MathUtils.clamp((input.r2Val || 0) - (input.l2Val || 0), -1, 1);

    if (canPop) {
      if (input.babyHop) {
        this._launchBabyHop();
        this.xlPopStance = '';
        this.manualHoldTimer = 0;
      } else if (this.xlPopStance === '') {
        // Arm Tail Pop (Back Foot Stick pulled DOWN) or Nollie Pop (Front Foot Stick pushed UP).
        // Inside GRIND, require a deeper rim pull (0.78) so holding 5-0/Nosegrind/Smith/Crooked never pops out accidentally!
        const popArmThresh = this.state === 'GRIND' ? 0.78 : 0.58;
        if (by < -popArmThresh) {
          this.xlPopStance = 'TAIL';
          this.xlArmTime = 0;
          this.xlScoopX = bx;
          this.xlScoopArc = 0;
          this.xlHighPop = false;
          this.manualHoldTimer = 0;
        } else if (fy > popArmThresh && this.manualType !== 'MANUAL') {
          this.xlPopStance = 'NOSE';
          this.xlArmTime = 0;
          this.xlScoopX = fx;
          this.xlScoopArc = 0;
          this.xlHighPop = false;
          this.manualHoldTimer = 0;
        }
      } else if (this.xlPopStance === 'TAIL') {
        this.xlArmTime += dt;
        // Track continuous back-foot scoop arc along the stick rim (small scoop = 180 Shuvit, wide scoop = 360 Shuvit!)
        if (Math.abs(bx) > Math.abs(this.xlScoopX)) this.xlScoopX = bx;
        const prevAng = Math.atan2(this.prevBackX, -this.prevBackY);
        const curAng = Math.atan2(bx, -by);
        const dAng = Math.atan2(Math.sin(curAng - prevAng), Math.cos(curAng - prevAng));
        if (Math.hypot(bx, by) > 0.45) this.xlScoopArc += Math.abs(dAng);
        if (fy < -0.45) this.xlHighPop = true; // Pulling BOTH sticks down = Skater XL High Pop!
        // Wind up shoulders with LT/RT while crouched for instant 180/360 spin!
        this.skateSpinWindup += (-trigSteer * 3.8 - this.skateSpinWindup) * Math.min(1, dt * 8);

        // Pop triggers on releasing back stick toward center / snapping up, OR sharp front-foot flick!
        const frontFlickNow = (Math.abs(fx) > 0.42 && Math.abs(fVx) > 2.2) || Math.abs(fx) > 0.68;
        const backReleased = by > -0.22 || (bVy > 3.0 && by > -0.46) || (Math.abs(this.xlScoopX) > 0.60 && by > -0.35);
        if (backReleased || (this.xlArmTime > 0.05 && frontFlickNow && by > -0.52)) {
          this._launchSkaterXLPop(false, this.xlScoopX, this.xlScoopArc, fx, fVx, stSign, this.xlArmTime, this.xlHighPop);
          this.xlPopStance = '';
        }
      } else if (this.xlPopStance === 'NOSE') {
        this.xlArmTime += dt;
        if (Math.abs(fx) > Math.abs(this.xlScoopX)) this.xlScoopX = fx;
        const prevAng = Math.atan2(this.prevFrontX, this.prevFrontY);
        const curAng = Math.atan2(fx, fy);
        const dAng = Math.atan2(Math.sin(curAng - prevAng), Math.cos(curAng - prevAng));
        if (Math.hypot(fx, fy) > 0.45) this.xlScoopArc += Math.abs(dAng);
        if (by > 0.45) this.xlHighPop = true; // Pushing BOTH sticks up = High Nollie!
        this.skateSpinWindup += (-trigSteer * 3.8 - this.skateSpinWindup) * Math.min(1, dt * 8);

        const backFlickNow = (Math.abs(bx) > 0.42 && Math.abs(bVx) > 2.2) || Math.abs(bx) > 0.68;
        const frontReleased = fy < 0.22 || (fVy < -3.0 && fy < 0.46) || (Math.abs(this.xlScoopX) > 0.60 && fy < 0.35);
        if (frontReleased || (this.xlArmTime > 0.05 && backFlickNow && fy < 0.52)) {
          this._launchSkaterXLPop(true, this.xlScoopX, this.xlScoopArc, bx, bVx, stSign, this.xlArmTime, this.xlHighPop);
          this.xlPopStance = '';
        }
      }

      if (this.xlPopStance === '') {
        this.skateSpinWindup *= Math.exp(-8 * dt);
      }

      // Keyboard/touch fallbacks if used simultaneously
      if (input.quickPop) {
        this._launchSkaterXLPop(false, 0, 0, fx, 0, stSign, 0.22, false);
        this.xlPopStance = '';
      }
      if (input.directTrick) {
        this._triggerNamedTrick(input.directTrick);
        this.xlPopStance = '';
      }

      const targetCrouch = (this.xlPopStance !== '' || input.crouch) ? (this.xlHighPop ? 1.0 : 0.85) : 0.0;
      this.crouchAmt += (targetCrouch - this.crouchAmt) * Math.min(1, dt * 14);
    } else {
      // IN AIR (Skater XL):
      // 1) Delayed mid-air flick right after popping Ollie/Shuvit -> upgrades cleanly into Kickflip / Heelflip / Varial / Tre / Hardflip / Inward Heel!
      const flickX = this.xlIsNollie ? bx : fx;
      const prevFX = this.xlIsNollie ? this.prevBackX : this.prevFrontX;
      if (this.skateFlipDir === 0 && this.airTime > 0.01 && this.airTime < 0.28 && Math.abs(flickX) > 0.42 && Math.abs(prevFX) <= 0.42) {
        const fDir = (flickX * stSign < 0) ? 1 : -1; // Regular: Left = Kickflip (+1), Right = Heelflip (-1)!
        this.skateFlipDir = fDir;
        this.skateFlipCount = 1;
        this.targetRoll = fDir * Math.PI * 2;
        this.trickCaught = false;
        this.trickTimer = Math.min(this.trickTimer, 0.06);
        this.trickDuration = Math.max(this.trickDuration, 0.42);
        this.trickName = this._nameSkateTrick(this.skateShuvSteps, this.skateFlipDir, 1, this.xlIsNollie, sw);
        this.addComboTrick(this.trickName);
        if (this.audio) this.audio.playPop(0.5);
      }
      this.xlPopStance = '';
      this.manualHoldTimer = 0;
      this.manualHoldDir = 0;
      this.crouchAmt += (0 - this.crouchAmt) * Math.min(1, dt * 10);
    }

    // Skater XL Dual-Stick Hold-Threshold Manuals:
    //   Back Foot held halfway DOWN (-0.58..-0.18) -> MANUAL | Front Foot held halfway UP (0.18..0.58) -> NOSE MANUAL!
    if (this.state === 'GROUND' && this.xlPopStance === '') {
      const inManZone = by < -0.18 && by > -0.58 && Math.abs(bx) < 0.42 && Math.abs(fy) < 0.45;
      const inNoseZone = fy > 0.18 && fy < 0.58 && Math.abs(fx) < 0.42 && Math.abs(by) < 0.45;
      if (inManZone) {
        if (this.manualHoldDir === -1) this.manualHoldTimer += dt;
        else { this.manualHoldDir = -1; this.manualHoldTimer = dt; }
        if (this.manualHoldTimer >= 0.14) {
          this.state = 'MANUAL';
          this.manualType = 'MANUAL';
          this.manualBalance = 0;
          this.manualPitch = 0.20;
          this.manualHoldTimer = 0;
          this.addComboTrick('MANUAL');
        }
      } else if (inNoseZone) {
        if (this.manualHoldDir === 1) this.manualHoldTimer += dt;
        else { this.manualHoldDir = 1; this.manualHoldTimer = dt; }
        if (this.manualHoldTimer >= 0.14) {
          this.state = 'MANUAL';
          this.manualType = 'NOSE MANUAL';
          this.manualBalance = 0;
          this.manualPitch = -0.20;
          this.manualHoldTimer = 0;
          this.addComboTrick('NOSE MANUAL');
        }
      } else {
        this.manualHoldTimer = 0;
        this.manualHoldDir = 0;
      }
    }

    this.prevFrontX = fx;
    this.prevFrontY = fy;
    this.prevBackX = bx;
    this.prevBackY = by;
  }

  _launchSkaterXLPop(isNollie, scoopX, scoopArc, flickX, flickVx, stSign, armTime, isHighPop) {
    // 1. Shuvit steps from back-foot (or nose-foot for Nollie) scoop:
    //    |scoopX| > 0.30 = 180 Shuvit; deep rim sweep (|scoopX| > 0.76 or scoopArc > 0.85) = 360 Shuvit!
    const normScoop = scoopX * stSign; // < 0 = BS Shuvit (Tre / Varial Flip / Inward Heel), > 0 = FS Shuvit (Hardflip / Laser / Varial Heel)
    let shuvSteps = 0;
    if (Math.abs(normScoop) > 0.30) {
      const is360 = Math.abs(normScoop) > 0.76 || scoopArc > 0.85;
      shuvSteps = Math.sign(normScoop) * (is360 ? 2 : 1);
    }

    // 2. Flip direction from flick foot stick (Front Foot on Ollie, Back Foot on Nollie):
    //    Regular: Left (<0) = Kickflip (+1), Right (>0) = Heelflip (-1); Switch mirrors via stSign!
    const normFlick = flickX * stSign;
    let flipDir = 0;
    if (Math.abs(normFlick) > 0.34 || Math.abs(flickVx) > 2.8) {
      const fVal = Math.abs(normFlick) > 0.20 ? normFlick : (flickVx * stSign);
      flipDir = fVal < 0 ? 1 : -1;
    }

    // Right-handed Three.js (+Z fwd, +Y up, +X left):
    // Regular (stSign=+1, toes -X, heels +X): Kickflip (+1) pushes heel edge down (-Z roll = -2pi); Heelflip (-1) pushes toe edge down (+Z roll = +2pi)!
    const roll = -flipDir * stSign * Math.PI * 2;
    const yaw = shuvSteps * Math.PI * stSign;
    const charge = THREE.MathUtils.clamp((isHighPop ? 1.15 : 0.75) + armTime * 1.1, 0.70, 1.22);
    const name = this._nameSkateTrick(shuvSteps, flipDir, 1, isNollie, Boolean(this.isSwitch));

    this.xlIsNollie = isNollie;
    this.skateShuvSteps = shuvSteps;
    this.skateFlipDir = flipDir;
    this.skateFlipCount = 1;
    this.skateShuvCount = Math.max(1, Math.abs(shuvSteps));

    this._launchPop(name, roll, yaw, 0, charge);
    // Carry LT/RT pre-windup spin into the air!
    if (Math.abs(this.skateSpinWindup) > 0.25) {
      this.airYawVel = THREE.MathUtils.clamp(this.airYawVel + this.skateSpinWindup * 0.75, -5.4, 5.4);
      this.skateSpinWindup = 0;
    }
  }

  _updateFlickIt(dt, input) {
    // Right stick (rx, ry): ry > 0 = UP, ry < 0 = DOWN (standard screen/stick up-positive!)
    const rx = input.flickX;
    const ry = input.flickY;
    const mag = Math.hypot(rx, ry);
    const vy = (ry - this.prevStickY) / Math.max(dt, 0.008);

    const airButtons = this.state === 'AIR' && (input.l1 || input.r1 || input.l2 || input.r2 || Boolean(input.directTrick));
    const canPop = !airButtons && (this.state === 'GROUND' || this.state === 'MANUAL' || this.state === 'GRIND' || this.state === 'WALLRIDE' || this.coyoteTime > 0);

    // 1. Arm Ollie/Bunnyhop (pull RS all the way DOWN < -0.72) or Nollie (push RS all the way UP > 0.72)
    //    Half-zone (0.18..0.68) stays reserved for hold-threshold Manual / Nose Manual!
    if (canPop) {
      this.airStickArmedDown = true;
      this.airStickArmedLeft = true;
      this.airStickArmedRight = true;
      this.airStickDownWait = 0;
      this.airStickLeftWait = 0;
      this.airStickRightWait = 0;
      if (this.manualExitHopTimer > 0) this.manualExitHopTimer = Math.max(0, this.manualExitHopTimer - dt);
      if (this.state === 'WALLRIDE') {
        // Allow hopping cleanly off a Wallride at any time via RS Up, RS Down->Up, R3 Babyhop, or Space!
        if (input.babyHop || input.quickPop || (ry > 0.34 && this.prevStickY <= 0.34)) {
          this._exitWallride(true, input);
          this.flickState = 'IDLE';
          this.manualHoldTimer = 0;
        }
      } else if (this.whipActive && this.whipMode === 'FOOTJAM') {
        // Allow hopping out of a Footjam Whip AT ANY MOMENT via R3, Space, full RS Up (>0.74), or RS Down->Up!
        // Keep RS half-forward zone (0.16..0.72) reserved so rider can hold RS forward for seamless Nose Manual <-> Footjam Whip!
        if (input.babyHop) {
          this._launchFootjamHopOut(true, input);
          this.flickState = 'IDLE';
          this.manualHoldTimer = 0;
        } else if (input.quickPop || (ry > 0.74 && this.prevStickY <= 0.74)) {
          this._launchFootjamHopOut(false, input);
          this.flickState = 'IDLE';
          this.manualHoldTimer = 0;
        } else if (ry < -0.60) {
          this.flickState = 'ARMED_DOWN';
        } else if (this.flickState === 'ARMED_DOWN' && ry > 0.28) {
          this._launchFootjamHopOut(false, input);
          this.flickState = 'IDLE';
          this.manualHoldTimer = 0;
        }
      } else if (input.babyHop) {
        this._launchBabyHop();
        this.flickState = 'IDLE';
        this.manualHoldTimer = 0;
      } else if (this.state === 'MANUAL') {
        // Inside Manual / Nose Manual: NEVER arm ground flickState (fixes manual glitch!).
        // Pop out cleanly ONLY by snapping RS cleanly across center to the opposite side!
        this.flickState = 'IDLE';
        if (this.manualType === 'MANUAL' && ry > 0.34) {
          this._triggerFlickTrick(false, rx, 0, 0.24);
        } else if (this.manualType === 'NOSE MANUAL' && ry < -0.34) {
          this._triggerFlickTrick(true, rx, 0, 0.24);
        }
      } else if (this.manualExitHopTimer > 0 && ((this.manualExitHopKind === 'MANUAL' && ry > 0.34) || (this.manualExitHopKind === 'NOSE' && ry < -0.34))) {
        const isNollieExit = this.manualExitHopKind === 'NOSE';
        this.manualExitHopTimer = 0;
        this.manualExitHopKind = '';
        this._triggerFlickTrick(isNollieExit, rx, 0, 0.24);
        this.flickState = 'IDLE';
      } else if (this.flickState === 'IDLE') {
        if (ry < -0.64) {
          this.flickState = 'ARMED_DOWN';
          this.flickArmTime = 0;
          this.flickCenterTime = 0;
          this.flickScoopX = 0;
          this.manualHoldTimer = 0;
        } else if (ry > 0.64 && Math.abs(rx) < 0.48) {
          this.flickState = 'ARMED_UP';
          this.flickArmTime = 0;
          this.flickCenterTime = 0;
          this.flickScoopX = 0;
          this.manualHoldTimer = 0;
        }
      } else if (this.flickState === 'ARMED_DOWN') {
        this.flickArmTime += dt;
        // Track scoop direction (for Skate Shuvit / Tre Flip / Laser Flip)
        if (Math.abs(rx) > Math.abs(this.flickScoopX)) this.flickScoopX = rx;
        // STRICT upward flick past center (ry > 0.28): releasing stick from down -> center NEVER hops,
        // while passing through center on the way UP stays armed for 180 ms so every Bunnyhop triggers reliably!
        if (ry > 0.28) {
          this._triggerFlickTrick(false, rx, this.flickScoopX, this.flickArmTime);
          this.flickState = 'IDLE';
          this.flickCenterTime = 0;
        } else if (Math.abs(ry) < 0.24 && mag < 0.30) {
          this.flickCenterTime += dt;
          if (this.flickCenterTime >= 0.18) {
            this.flickState = 'IDLE';
            this.flickCenterTime = 0;
          }
        } else {
          this.flickCenterTime = 0;
        }
      } else if (this.flickState === 'ARMED_UP') {
        this.flickArmTime += dt;
        if (Math.abs(rx) > Math.abs(this.flickScoopX)) this.flickScoopX = rx;
        // STRICT downward Nollie flick past center (ry < -0.28): releasing stick from up -> center NEVER hops!
        if (ry < -0.28) {
          this._triggerFlickTrick(true, rx, this.flickScoopX, this.flickArmTime);
          this.flickState = 'IDLE';
          this.flickCenterTime = 0;
        } else if (Math.abs(ry) < 0.24 && mag < 0.30) {
          this.flickCenterTime += dt;
          if (this.flickCenterTime >= 0.18) {
            this.flickState = 'IDLE';
            this.flickCenterTime = 0;
          }
        } else {
          this.flickCenterTime = 0;
        }
      }

      // Keyboard quick-ollie (Space crouch & release)
      if (input.quickPop && this.state !== 'AIR') {
        this._triggerFlickTrick(false, input.steer * 0.4, 0, Math.max(0.18, this.crouchAmt * 0.35));
        this.flickState = 'IDLE';
      }
      // Keyboard direct trick shortcuts
      if (input.directTrick && this.state !== 'AIR') {
        this._triggerNamedTrick(input.directTrick);
        this.flickState = 'IDLE';
      }

      // Smooth crouch anticipation when armed or holding crouch/pump
      const targetCrouch = (this.flickState !== 'IDLE' || input.crouch) ? 1.0 : 0.0;
      this.crouchAmt += (targetCrouch - this.crouchAmt) * Math.min(1, dt * 14);
    } else {
      // AIR-ONLY BMX Streets Trick Combos -- forgiving latched detection, BUTTONS FIRST -> STICK SECOND ("Stick spaeter"):
      //   Hold R1 -> pull RS Down = Barspin CW   | Hold L1 -> pull RS Down = Barspin CCW
      //   Hold L2+R2 -> pull RS Left/Right = Tailwhip CW/CCW | Hold L2+R2 -> pull RS Down = Crankflip
      //   Latched hysteresis (re-arms at |axis| < 0.25, fires at |axis| > 0.36) -> ZERO dead-zone gap even on slow stick pulls!
      const noActiveSpin = this.trickCaught || (!this.whipActive && !this.bmxTargetBarSpin && !this.bmxTargetCrankflip);
      if (this.isBike && this.airTime > 0.015) {
        const l1 = Boolean(input.l1);
        const r1 = Boolean(input.r1);
        const l2 = Boolean(input.l2);
        const r2 = Boolean(input.r2);

        // Re-arm each direction cleanly whenever stick returns near center or opposite half
        if (ry > -0.25) { this.airStickArmedDown = true; this.airStickDownWait = 0; }
        if (rx > -0.25) { this.airStickArmedLeft = true; this.airStickLeftWait = 0; }
        if (rx < 0.25) { this.airStickArmedRight = true; this.airStickRightWait = 0; }

        const inDown = ry < -0.36 && Math.abs(ry) >= Math.abs(rx) * 0.50;
        const inLeft = rx < -0.38 && Math.abs(rx) >= Math.abs(ry) * 0.55;
        const inRight = rx > 0.38 && Math.abs(rx) >= Math.abs(ry) * 0.55;

        let triggered = false;
        if (noActiveSpin) {
          if (input.directTrick) {
            this._triggerBmxAirTrick(input.directTrick);
            triggered = true;
          } else if (!this.bmxXUpActive && r1 && !l1 && inDown && this.airStickArmedDown) {
            this._triggerBmxAirTrick('BARSPIN_CW');
            this.airStickArmedDown = false;
            triggered = true;
          } else if (!this.bmxXUpActive && l1 && !r1 && inDown && this.airStickArmedDown) {
            this._triggerBmxAirTrick('BARSPIN_CCW');
            this.airStickArmedDown = false;
            triggered = true;
          } else if (l2 && r2 && !l1 && !r1 && inLeft && this.airStickArmedLeft) {
            this._triggerBmxAirTrick('TAILWHIP_CW');
            this.airStickArmedLeft = false;
            triggered = true;
          } else if (l2 && r2 && !l1 && !r1 && inRight && this.airStickArmedRight) {
            this._triggerBmxAirTrick('TAILWHIP_CCW');
            this.airStickArmedRight = false;
            triggered = true;
          } else if (this.mode !== 'FIXIE' && l2 && r2 && !l1 && !r1 && inDown && this.airStickArmedDown) {
            this._triggerBmxAirTrick('CRANKFLIP');
            this.airStickArmedDown = false;
            triggered = true;
          }
        }

        // Enforce "Stick second": if stick sits pushed WITHOUT the required button for > 45 ms, disarm until centered!
        if (!triggered) {
          if (inDown && !(r1 || l1 || (l2 && r2))) {
            this.airStickDownWait += dt;
            if (this.airStickDownWait > 0.045) this.airStickArmedDown = false;
          }
          if (inLeft && !(l2 && r2)) {
            this.airStickLeftWait += dt;
            if (this.airStickLeftWait > 0.045) this.airStickArmedLeft = false;
          }
          if (inRight && !(l2 && r2)) {
            this.airStickRightWait += dt;
            if (this.airStickRightWait > 0.045) this.airStickArmedRight = false;
          }
        }
      }
      this.flickState = 'IDLE';
      this.manualHoldTimer = 0;
      this.manualHoldDir = 0;
      this.crouchAmt += (0 - this.crouchAmt) * Math.min(1, dt * 10);
    }

    // Hold-threshold Manual / Nose Manual on ground (only in half-zone 0.16..0.64 held ~0.14s, no bumpers/triggers!)
    if (this.state === 'GROUND' && this.flickState === 'IDLE') {
      const noBtns = !input.l1 && !input.r1 && !input.l2 && !input.r2;
      const inManZone = noBtns && ry < -0.16 && ry > -0.64 && Math.abs(rx) < 0.45;
      const inNoseZone = noBtns && ry > 0.16 && ry < 0.64 && Math.abs(rx) < 0.45;
      if (input.manual) {
        this.state = 'MANUAL';
        this.manualType = 'MANUAL';
        this.manualBalance = 0;
        this.manualPitch = 0.20;
        this.addComboTrick('MANUAL');
      } else if (inManZone) {
        if (this.manualHoldDir === -1) this.manualHoldTimer += dt;
        else { this.manualHoldDir = -1; this.manualHoldTimer = dt; }
        if (this.manualHoldTimer >= 0.15) {
          this.state = 'MANUAL';
          this.manualType = 'MANUAL';
          this.manualBalance = 0;
          this.manualPitch = 0.20;
          this.manualHoldTimer = 0;
          this.addComboTrick('MANUAL');
        }
      } else if (inNoseZone) {
        if (this.manualHoldDir === 1) this.manualHoldTimer += dt;
        else { this.manualHoldDir = 1; this.manualHoldTimer = dt; }
        if (this.manualHoldTimer >= 0.15) {
          this.state = 'MANUAL';
          this.manualType = 'NOSE MANUAL';
          this.manualBalance = 0;
          this.manualPitch = -0.20;
          this.manualHoldTimer = 0;
          this.addComboTrick('NOSE MANUAL');
        }
      } else {
        this.manualHoldTimer = 0;
        this.manualHoldDir = 0;
      }
    }

    this.prevStickX = rx;
    this.prevStickY = ry;
  }

  _captureCarveAngularMomentum(scale = 1.0) {
    // Convert pre-carve ground cornering torque + takeoff push into conserved air angular momentum L = I0 * omega0!
    // Carving briefly right before popping loads real L (required for flat 360s); straight takeoff gives L ~ 0!
    const popPush = Math.abs(this.lastSteerInput) > 0.20 ? (-this.lastSteerInput * 1.05) : 0;
    const rawL = (this.carveMomentum + popPush) * scale;
    this.airAngularMomentum = THREE.MathUtils.clamp(rawL, -8.8, 8.8);
    this.airSpinInertia = 1.0;
    this.airYawVel = this.airAngularMomentum;
  }

  _launchFootjamHopOut(isBaby = false, input = null) {
    // Physics-based centrifugal + tangential launch out of an active Footjam Whip!
    // Wherever the swinging rear triangle currently points (theta) and swings (omega) pulls the whole bike,
    // while strictly conserving the rear frame's live angle, angular velocity & circular handlebar drive into AIR!
    const theta = this.bmxTailwhip || 0;
    const dir = this.whipDir || (this.whipOmega >= 0 ? 1 : -1);
    // Preserve full physical angular momentum of the spinning frame (if hopping early during foot-kick,
    // the upward push-off adds real tangential impulse so the whip never stalls out mid-air!)
    if (Math.abs(this.whipOmega || 0) < 7.2) {
      this.whipOmega = dir * Math.max(Math.abs(this.whipOmega || 0) + 3.2, 7.2);
    }
    const omega = this.whipOmega;
    const absW = Math.min(13.5, Math.abs(omega));

    // Local bike basis: +Z = forward (rideFwd), +X = left (_right = cross(n, _fwd))
    const n = this.groundNormal;
    _fwd.copy(this.rideFwd);
    if (_fwd.lengthSq() < 1e-6) _fwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    _fwd.normalize();
    _right.crossVectors(n, _fwd).normalize();

    // Rear assembly COM unit radial vector (centrifugal pull outward toward rear end) & tangential velocity vector:
    // At theta=0 rear is (0, 0, -1); rotated by +theta around +Y -> (-sin(theta), 0, -cos(theta))
    const erX = -Math.sin(theta);
    const erZ = -Math.cos(theta);
    const spinSign = Math.sign(omega || dir);
    const etX = spinSign * (-Math.cos(theta));
    const etZ = spinSign * (Math.sin(theta));

    // Centrifugal force (~ omega^2) + tangential release momentum (~ omega)
    const centSpd = THREE.MathUtils.clamp((absW * absW) * 0.044, 1.5, 4.8);
    const tanSpd = THREE.MathUtils.clamp(absW * 0.16, 0.35, 1.8);
    const pullLocalX = erX * centSpd + etX * tanSpd;
    const pullLocalZ = erZ * centSpd + etZ * tanSpd;

    this.vel.addScaledVector(_right, pullLocalX);
    this.vel.addScaledVector(_fwd, pullLocalZ);
    this.vel.y = isBaby ? HOP_BABY_VY * 1.12 : HOP_STD_VY * 0.96;

    // Transition seamlessly into AIR while preserving live frame angle, kick impulse, bar drive & angular velocity!
    const stillHoldingFootjam = Boolean(input && input.brake && (dir > 0 ? input.r1 : input.l1));
    if (this.whipCatching && stillHoldingFootjam && this.whipTargetRevs < 5) {
      // Hopping out near catch while still holding the Footjam combo keeps driving into the next revolution!
      this.whipCatching = false;
      this.whipTargetRevs++;
      this.bmxTargetTailwhip = dir * this.whipTargetRevs * Math.PI * 2;
    }
    this.state = 'AIR';
    this.manualType = '';
    this.airTime = 0;
    this.coyoteTime = 0;
    this.whipActive = true;
    this.whipMode = 'AIR';
    this.whipFromFootjam = true;
    this.footjamWhipTimer = 0;
    this.trickCaught = false;
    this.trickTimer = 0;
    this.trickDuration = 0.62;
    this.trickName = 'FOOTJAM WHIP HOP-OUT';
    this.bmxSpinHoldKind = dir < 0 ? 'TAILWHIP_CW' : 'TAILWHIP_CCW';
    this.bmxHopPhase = 0;
    this.bmxIsNollie = false;
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.airSpinAccum = 0;
    this.tuckApplied = false;
    this.tuckAmt = 0;
    this.launchNormal.set(0, 1, 0);
    // Carry subtle rotational reaction momentum from the swinging rear frame
    this.airAngularMomentum = THREE.MathUtils.clamp(omega * 0.22, -2.6, 2.6);
    this.airSpinInertia = 1.0;
    this.airYawVel = this.airAngularMomentum;
    this.airFlipVel = 0;

    this.addComboTrick('FOOTJAM WHIP HOP-OUT');
    if (this.audio) this.audio.playPop(0.85);
  }

  _launchBabyHop() {
    // R3 (~40 cm) crisp Babyhop for both BMX & Skateboard
    const n = this.state === 'GRIND' ? _up : this.groundNormal;
    if (this.state === 'GRIND') {
      this.grind = null;
      this.grindCooldown = 0.32;
    }
    this.vel.y = Math.max(0, this.vel.y * 0.4) + HOP_BABY_VY;
    this.state = 'AIR';
    this.manualType = '';
    this.airTime = 0;
    this.coyoteTime = 0;
    this._captureCarveAngularMomentum(this.isBike ? 0.80 : 0.55);
    this.airFlipVel = 0;
    this.trickName = 'BABYHOP';
    this.trickTimer = 0;
    this.trickDuration = 0.36;
    this.trickCaught = false;
    this.airSpinAccum = 0;
    this.bmxIsNollie = false;
    this.bmxHopPhase = 0;
    this._resetWhipPhysics();
    this.bmxBarSpin = 0;
    this.bmxTargetBarSpin = 0;
    this.bmxCrankflip = 0;
    this.bmxTargetCrankflip = 0;
    this.bmxSpinHoldKind = '';
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.tuckApplied = true; // Babyhop stays low (~20 cm)
    this.tuckAmt = 0;
    this.launchNormal.copy(n.y < 0.78 ? n : _up);
    this.addComboTrick('BABYHOP');
    if (this.audio) this.audio.playPop(0.45);
  }

  _triggerFlickTrick(isNollie, flickX, scoopX, armTime) {
    const scoop = Math.abs(scoopX) > 0.55;
    const side = Math.abs(flickX) > 0.32 ? Math.sign(flickX) : 0;
    const charge = Math.min(1.0, 0.55 + armTime * 1.4);

    if (this.isBike) {
      // BMX Streets authentic rule: pure RS Flick ALWAYS pops a clean Bunnyhop / Nollie!
      // All BMX tricks (Tailwhip, Barspin, Crankflip, Invert, Turndown) are triggered in AIR with R1/L1/R2/L2!
      const name = isNollie ? 'NOLLIE' : 'BUNNYHOP';
      this._launchBmxPop(name, 0, 0, 0, charge, isNollie);
      return;
    }

    let name = isNollie ? 'NOLLIE' : 'OLLIE';
    let roll = 0;
    let yaw = 0;
    let pts = 100;

    const stSign = this.isSwitch ? -1 : 1;
    if (scoop && side !== 0) {
      if (scoopX < -0.45 && flickX > 0.20) {
        name = isNollie ? 'NOLLIE 360 FLIP' : '360 FLIP';
        roll = -stSign * Math.PI * 2;
        yaw = -Math.PI * 2;
        pts = 450;
      } else if (scoopX > 0.45 && flickX < -0.20) {
        name = isNollie ? 'NOLLIE LASER FLIP' : 'LASER FLIP';
        roll = stSign * Math.PI * 2;
        yaw = Math.PI * 2;
        pts = 480;
      } else if (scoopX < 0) {
        name = isNollie ? 'NOLLIE VARIAL KICKFLIP' : 'VARIAL KICKFLIP';
        roll = -stSign * Math.PI * 2;
        yaw = -Math.PI;
        pts = 320;
      } else {
        name = isNollie ? 'NOLLIE VARIAL HEEL' : 'VARIAL HEELFLIP';
        roll = stSign * Math.PI * 2;
        yaw = Math.PI;
        pts = 340;
      }
    } else if (scoop) {
      name = scoopX < 0 ? (isNollie ? 'NOLLIE POP SHUVIT' : 'POP SHUVIT') : (isNollie ? 'NOLLIE FS SHUVIT' : 'FS POP SHUVIT');
      yaw = scoopX < 0 ? -Math.PI : Math.PI;
      pts = 200;
    } else if (side < 0) {
      name = isNollie ? 'NOLLIE KICKFLIP' : 'KICKFLIP';
      roll = -stSign * Math.PI * 2;
      pts = 240;
    } else if (side > 0) {
      name = isNollie ? 'NOLLIE HEELFLIP' : 'HEELFLIP';
      roll = stSign * Math.PI * 2;
      pts = 250;
    }

    this._launchPop(name, roll, yaw, pts, charge);
  }

  _triggerNamedTrick(kind) {
    if (this.isBike) {
      if (kind === 'KICKFLIP' || kind === 'TAILWHIP_CW') this._launchBmxPop('TAILWHIP CW', -Math.PI * 2, 0, 380, 0.96, false);
      else if (kind === 'HEELFLIP' || kind === 'BARSPIN_CW') this._launchBmxPop('BARSPIN CW', 0, -Math.PI * 2, 320, 0.95, false);
      else if (kind === 'BARSPIN_CCW') this._launchBmxPop('BARSPIN CCW', 0, Math.PI * 2, 330, 0.95, false);
      else if (kind === 'SHUVIT' || kind === 'TAILWHIP_CCW') this._launchBmxPop('TAILWHIP CCW', Math.PI * 2, 0, 400, 0.96, false);
      else if (kind === 'TREFLIP') this._launchBmxPop('WHIP TO BARSPIN', -Math.PI * 2, -Math.PI * 2, 650, 1.0, false);
      else this._launchBmxPop('BUNNYHOP', 0, 0, 120, 0.94, false);
      return;
    }
    const stSign = this.isSwitch ? -1 : 1;
    if (kind === 'KICKFLIP') {
      this.xlIsNollie = false; this.skateShuvSteps = 0; this.skateFlipDir = 1; this.skateFlipCount = 1;
      this._launchPop('KICKFLIP', -stSign * Math.PI * 2, 0, 240, 0.92);
    } else if (kind === 'HEELFLIP') {
      this.xlIsNollie = false; this.skateShuvSteps = 0; this.skateFlipDir = -1; this.skateFlipCount = 1;
      this._launchPop('HEELFLIP', stSign * Math.PI * 2, 0, 250, 0.92);
    } else if (kind === 'SHUVIT') {
      this.xlIsNollie = false; this.skateShuvSteps = -1; this.skateFlipDir = 0; this.skateFlipCount = 1; this.skateShuvCount = 1;
      this._launchPop('POP SHUVIT', 0, -Math.PI, 200, 0.88);
    } else if (kind === 'TREFLIP') {
      this.xlIsNollie = false; this.skateShuvSteps = -2; this.skateFlipDir = 1; this.skateFlipCount = 1; this.skateShuvCount = 2;
      this._launchPop('360 FLIP', -stSign * Math.PI * 2, -Math.PI * 2, 450, 1.0);
    } else {
      this.xlIsNollie = false; this.skateShuvSteps = 0; this.skateFlipDir = 0; this.skateFlipCount = 1;
      this._launchPop('OLLIE', 0, 0, 100, 0.90);
    }
  }

  _resetWhipPhysics() {
    this.whipActive = false;
    this.whipMode = '';
    this.whipFromFootjam = false;
    this.whipDir = 0;
    this.whipOmega = 0;
    this.whipKickTimer = 0;
    this.whipKickForce = 0;
    this.whipBarDrive = 0;
    this.whipBarX = 0;
    this.whipBarZ = 0;
    this.whipBarY = 0;
    this.whipBarTwist = 0;
    this.whipTargetRevs = 1;
    this.whipCatching = false;
    this.whipElapsed = 0;
    this.whipKickTorque = 0;
    this.whipBarTorque = 0;
    this.bmxTailwhip = 0;
    this.bmxTargetTailwhip = 0;
    this.footjamWhipTimer = 0;
  }

  _startWhipPhysics(mode, dir) {
    this._resetWhipPhysics();
    const sgn = dir >= 0 ? 1 : -1;
    this.whipActive = true;
    this.whipMode = mode; // 'AIR' | 'FOOTJAM'
    this.whipDir = sgn;
    this.whipKickDur = mode === 'FOOTJAM' ? 0.125 : 0.105;
    this.whipKickTimer = this.whipKickDur;
    this.whipTargetRevs = 1;
    this.bmxTargetTailwhip = sgn * Math.PI * 2;
    if (mode === 'FOOTJAM') {
      this.footjamWhipTimer = 1.0; // Kept >0 until physics catch finishes
      this.footjamWhipDir = sgn;
    }
  }

  _stepWhipPhysics(dt, stillHeld, fwdVec = null, wantNoseOut = false) {
    // True rigid-body BMX Tailwhip / Footjam Whip dynamics around the 75 deg headtube axis:
    //   1. Initial foot push force at rear triangle/pedals (tau_kick = r_rear x F_kick) launches frame out.
    //   2. Circular handlebar motion ("Hula-Hoop" pivot orbit a_bar) generates inertial torque
    //      tau_bar = (r_COM x (-m_frame * a_bar))_y that actually drives the 360+ rotation!
    //   3. Tilted headtube gravity pendulum + headset bearing drag create organic speed modulation.
    //   4. Releasing input stops the circular bar motion and engages the foot/pedal spring-damper catch.
    if (!this.whipActive) return false;

    const WHIP_MASS = 5.8;       // kg: Chromoly frame + 20" rear wheel + cranks + seat
    const WHIP_L_COM = 0.44;     // m: headtube axis to rear-assembly COM
    const WHIP_L_KICK = 0.62;    // m: headtube axis to rear pedal/chainstay kick lever arm
    const WHIP_INERTIA = 1.28;   // kg*m^2: rotational inertia around headtube axis

    const isFootjam = this.whipMode === 'FOOTJAM';
    const dir = this.whipDir || -1;
    const barRadius = isFootjam ? 0.072 : 0.092;
    const maxSpinOmega = isFootjam ? 11.4 : 15.6;
    const kickPeakN = isFootjam ? 225 : 265;
    const maxRevs = isFootjam ? 3 : 5;
    const subSteps = 4;
    const subDt = Math.min(dt, 0.05) / subSteps;

    let finished = false;

    for (let s = 0; s < subSteps; s++) {
      this.whipElapsed += subDt;
      const theta = this.bmxTailwhip;

      // 1) Rear-foot kick impulse (pushes rear triangle sideways off the pedals)
      let tauKick = 0;
      if (this.whipKickTimer > 0) {
        const kp = 1.0 - this.whipKickTimer / Math.max(0.02, this.whipKickDur);
        const kickEnv = Math.sin(THREE.MathUtils.clamp(kp, 0, 1) * Math.PI);
        this.whipKickForce = kickEnv;
        tauKick = dir * kickPeakN * WHIP_L_KICK * kickEnv;
        this.whipKickTimer = Math.max(0, this.whipKickTimer - subDt);
      } else {
        this.whipKickForce *= Math.exp(-26 * subDt);
      }

      // 2) Circular handlebar motion (stirring the bars in a 3D circle drives frame rotation!)
      const wantDrive = !this.whipCatching && this.whipElapsed > 0.028;
      const driveTarget = wantDrive ? 1.0 : 0.0;
      const driveRate = wantDrive ? 19.0 : 22.0;
      this.whipBarDrive += (driveTarget - this.whipBarDrive) * Math.min(1, subDt * driveRate);

      // Authentic BMX Tailwhip handlebar path per revolution (p = |theta| mod 2pi in 0..2pi):
      //   When rear is kicked LEFT (dir = -1): bars sweep RIGHT (-X) -> BACK-CENTER (x=0, z<0) -> back to ORIGIN (0, 0)!
      //   When rear is kicked RIGHT (dir = +1): exact mirror LEFT (+X) -> BACK-CENTER -> ORIGIN!
      const phi = Math.max(0, dir * theta);
      const p = ((phi % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2);
      const sHalf = Math.sin(p * 0.5);
      const cHalfPos = Math.max(0, Math.cos(p * 0.5));
      const sideWave = Math.pow(sHalf, 1.05) * cHalfPos * 2.15; // 0 at 0 deg -> ~1.1 at 85 deg -> 0 at 180..360 deg!
      const backWave = sHalf * sHalf;                            // 0 at 0 deg -> 1.0 at 180 deg (back-center) -> 0 at 360 deg!
      this.whipBarX = dir * barRadius * 1.15 * this.whipBarDrive * sideWave;
      this.whipBarZ = -barRadius * 1.25 * this.whipBarDrive * backWave;
      this.whipBarY = Math.sin(p) * (isFootjam ? 0.014 : 0.024) * this.whipBarDrive;
      this.whipBarTwist = -dir * sideWave * (isFootjam ? 0.28 : 0.38) * this.whipBarDrive;

      // Rigid-body inertial handlebar drive torque (phase-locked Hula-Hoop couple drives frame rotation in direction dir)
      const wDrive = THREE.MathUtils.clamp(Math.abs(this.whipOmega) * 1.18, isFootjam ? 11.4 : 14.6, isFootjam ? 13.8 : 18.2);
      const orbitDriveX = -dir * barRadius * this.whipBarDrive * Math.cos(theta);
      const orbitDriveZ = dir * barRadius * this.whipBarDrive * Math.sin(theta);
      const ax = -(wDrive * wDrive) * orbitDriveX;
      const az = -(wDrive * wDrive) * orbitDriveZ;
      const rx = -WHIP_L_COM * Math.sin(theta);
      const rz = -WHIP_L_COM * Math.cos(theta);
      const rawTauBar = WHIP_MASS * (rz * (-ax) - rx * (-az));
      const armHeadroom = THREE.MathUtils.clamp(1.25 - Math.abs(this.whipOmega) / maxSpinOmega, 0.14, 1.0);
      const armPulse = 1.0 + 0.14 * Math.cos(2.0 * theta); // Natural shoulder/elbow push-pull cadence
      const tauBar = rawTauBar * armHeadroom * armPulse * this.whipBarDrive;

      // 3) Tilted headtube gravity pendulum + headset bearing / aerodynamic drag
      const tiltRad = isFootjam ? 0.68 : 0.34;
      const tauGrav = -WHIP_MASS * GRAVITY * WHIP_L_COM * Math.sin(tiltRad) * Math.sin(theta) * 0.14;
      const tauDamp = -(isFootjam ? 0.42 : 0.34) * this.whipOmega - 0.042 * this.whipOmega * Math.abs(this.whipOmega);

      // 4) Multi-whip continuation (keep stirring bars if held) OR physical foot catch
      const absTheta = Math.abs(theta);
      const targetAbs = this.whipTargetRevs * Math.PI * 2;
      if (!this.whipCatching && absTheta >= targetAbs - 0.82) {
        if (stillHeld && this.whipTargetRevs < maxRevs) {
          this.whipTargetRevs++;
          this.bmxTargetTailwhip = dir * this.whipTargetRevs * Math.PI * 2;
          const labels = ['', '', 'DOUBLE', 'TRIPLE', 'QUAD', 'QUINT'];
          const prefix = labels[this.whipTargetRevs] || `${this.whipTargetRevs}X`;
          if (isFootjam) {
            this.showBanner(`${prefix} FOOTJAM WHIP`);
          } else {
            this.bmxSpinCount = this.whipTargetRevs;
            this.addComboTrick(`${prefix} TAILWHIP`);
          }
        } else {
          this.whipCatching = true;
        }
      }

      let tauCatch = 0;
      if (this.whipCatching) {
        const targetAngle = dir * this.whipTargetRevs * Math.PI * 2;
        const err = targetAngle - theta;
        // Feet intercept the arriving pedals with strong critically-damped braking (zero awkward overshoot oscillation!)
        tauCatch = THREE.MathUtils.clamp(err * 210.0 - this.whipOmega * 28.0, -240, 240);
        const passedTarget = (dir > 0 && theta >= targetAngle - 0.06) || (dir < 0 && theta <= targetAngle + 0.06);
        const maxWhipTime = 2.4 + Math.max(0, this.whipTargetRevs - 1) * 0.85;
        if ((passedTarget && Math.abs(this.whipOmega) < 7.5) || (Math.abs(err) < 0.08 && Math.abs(this.whipOmega) < 3.2) || this.whipElapsed > maxWhipTime) {
          this.bmxTailwhip = targetAngle;
          finished = true;
          break;
        }
      }

      this.whipKickTorque = tauKick;
      this.whipBarTorque = tauBar;

      const alpha = (tauKick + tauBar + tauGrav + tauDamp + tauCatch) / WHIP_INERTIA;
      this.whipOmega += alpha * subDt;
      this.bmxTailwhip += this.whipOmega * subDt;
    }

    if (finished) {
      const wasFootjam = isFootjam;
      const entrySpd = this.footjamEntrySpd || 2.4;
      this._resetWhipPhysics();
      if (wasFootjam) {
        if (wantNoseOut) {
          // Seamless Footjam Whip -> Nose Manual rollout (rear wheel NEVER touches ground!)
          this.state = 'MANUAL';
          this.manualType = 'NOSE MANUAL';
          this.manualPitch = -0.26;
          this.manualPitchVel = 0;
          this.manualBalance = 0;
          this.boardPitch = -0.26;
          if (fwdVec) {
            const curSpd = this.vel.dot(fwdVec);
            const targetSpd = Math.max(2.6, Math.min(5.2, entrySpd * 0.75));
            if (curSpd < targetSpd) this.vel.addScaledVector(fwdVec, targetSpd - curSpd);
          }
          this.showBanner('NOSE MANUAL');
          if (this.audio) this.audio.playCatch();
        } else {
          this.boardPitch = 0;
          if (fwdVec) this.vel.addScaledVector(fwdVec, 1.8); // Clean roll-out after landing back on pedals
          if (this.audio) this.audio.playLand(0.45);
        }
      } else {
        this.bmxSpinCount = 1;
        if (Math.abs(this.bmxTargetBarSpin) < 0.01 && Math.abs(this.bmxTargetCrankflip) < 0.01) {
          this.trickCaught = true;
          this.bmxSpinHoldKind = '';
        }
        if (this.audio) this.audio.playCatch();
      }
      return true;
    }

    if (isFootjam) {
      this.footjamWhipTimer = 1.0; // Signal active ground Footjam Whip to camera/rig
    }
    return false;
  }

  _triggerBmxAirTrick(kind) {
    this.trickTimer = 0;
    this.trickCaught = false;
    this._resetWhipPhysics();
    this.bmxBarSpin = 0;
    this.bmxCrankflip = 0;
    this.bmxTargetBarSpin = 0;
    this.bmxTargetCrankflip = 0;
    this.bmxSpinCount = 1;
    this.bmxSpinHoldKind = '';
    if (kind === 'TAILWHIP_CW' || kind === 'KICKFLIP') {
      this.trickName = 'TAILWHIP CW';
      this.bmxSpinHoldKind = 'TAILWHIP_CW';
      this._startWhipPhysics('AIR', -1); // Foot kick + circular bar drive CW (-Y rotation)
      this.trickDuration = 0.56;
      this.addComboTrick('TAILWHIP CW');
    } else if (kind === 'TAILWHIP_CCW' || kind === 'SHUVIT') {
      this.trickName = 'TAILWHIP CCW';
      this.bmxSpinHoldKind = 'TAILWHIP_CCW';
      this._startWhipPhysics('AIR', 1); // Foot kick + circular bar drive CCW (+Y rotation)
      this.trickDuration = 0.56;
      this.addComboTrick('TAILWHIP CCW');
    } else if (kind === 'BARSPIN_CW' || kind === 'HEELFLIP') {
      this.trickName = 'BARSPIN CW';
      this.bmxSpinHoldKind = 'BARSPIN_CW';
      this.bmxTargetBarSpin = -Math.PI * 2; // Clockwise viewed from top (-Y rotation!)
      this.trickDuration = 0.26; // Snappy so Double/Triple Barspin lands cleanly even on flat hops!
      this.addComboTrick('BARSPIN CW');
    } else if (kind === 'BARSPIN_CCW') {
      this.trickName = 'BARSPIN CCW';
      this.bmxSpinHoldKind = 'BARSPIN_CCW';
      this.bmxTargetBarSpin = Math.PI * 2; // Counter-clockwise viewed from top (+Y rotation!)
      this.trickDuration = 0.26;
      this.addComboTrick('BARSPIN CCW');
    } else if (kind === 'CRANKFLIP' || kind === 'TREFLIP') {
      this.trickName = 'CRANKFLIP';
      this.bmxSpinHoldKind = 'CRANKFLIP';
      this.bmxTargetCrankflip = -Math.PI * 2; // Cranks kick rapidly backward (-X rotation!)
      this.trickDuration = 0.34;
      this.addComboTrick('CRANKFLIP');
    }
    if (this.audio) this.audio.playCatch();
  }

  _isHoldingBmxSpin(kind, input) {
    if (!kind || !input) return false;
    const rx = input.flickX || 0;
    const ry = input.flickY || 0;
    if (input.holdTrick === kind) return true;
    if (kind === 'TAILWHIP_CW') return Boolean(input.l2 && input.r2 && rx < -0.32);
    if (kind === 'TAILWHIP_CCW') return Boolean(input.l2 && input.r2 && rx > 0.32);
    if (kind === 'CRANKFLIP') return Boolean(input.l2 && input.r2 && ry < -0.32);
    if (kind === 'BARSPIN_CW') return Boolean(input.r1 && !input.l1 && ry < -0.30);
    if (kind === 'BARSPIN_CCW') return Boolean(input.l1 && !input.r1 && ry < -0.30);
    return false;
  }

  _stepBmxXUp(dt, input, isGround) {
    // Physics-based BMX X-Up (both directions!), 180 deg -> 250 deg Tweaking & X-Up Ride on landing:
    //   - R1 + RS Right = CW X-Up (-180 deg), L1 + RS Right = CCW Oppo X-Up (+180 deg)
    //   - Moving RS into any other direction while still holding the bumper smoothly tweaks X-Up to +-250 deg!
    //   - Holding bumper through touchdown keeps bars at +-180 deg via tire-ground castor torque (X-Up Ride)!
    const XUP_BASE_RAD = Math.PI;                  // 180 deg
    const XUP_MAX_RAD = (250 * Math.PI) / 180;     // 250 deg tweaked X-Up

    if (!this.isBike) {
      this.bmxXUpActive = false;
      this.bmxXUpOnGround = false;
      this.bmxXUpTweak = 0;
      this.bmxXUpAngle = 0;
      this.bmxXUpVel = 0;
      this.bmxXUp = 0;
      return;
    }

    const l1 = Boolean(input && input.l1);
    const r1 = Boolean(input && input.r1);
    const anyFoot = Boolean(input && (input.l2 || input.r2));
    const brake = Boolean(input && input.brake);
    const rx = (input && input.flickX) || 0;
    const ry = (input && input.flickY) || 0;
    const mag = Math.hypot(rx, ry);
    const kbCW = Boolean(input && input.airPose === 'XUP');
    const kbCCW = Boolean(input && input.airPose === 'XUP_CCW');

    const barSpinBusy = Math.abs(this.bmxTargetBarSpin || 0) > 0.01 || Math.abs(this.bmxBarSpin || 0) > 0.15;
    const otherPoseBusy = (this.bmxNoHander || 0) > 0.25 || (this.bmxOneHander || 0) > 0.25 || (this.bmxToboggan || 0) > 0.25
      || (this.bmxInvert || 0) > 0.25 || (this.bmxTurndown || 0) > 0.25
      || (this.bmxSuperman || 0) > 0.25 || (this.bmxTabletop || 0) > 0.25;
    const blocked = this.whipActive || barSpinBusy || this.fakieSliderActive;

    if (blocked) {
      this.bmxXUpActive = false;
      this.bmxXUpOnGround = false;
      this.bmxXUpTweak = 0;
    } else if (!isGround) {
      this.bmxXUpOnGround = false;
      if (!this.bmxXUpActive && !otherPoseBusy) {
        if (r1 && !l1 && !anyFoot && rx > 0.48 && Math.abs(ry) < 0.40) {
          this.bmxXUpActive = true;
          this.bmxXUpDir = -1; // CW (-180 -> -250 deg)
          this.bmxXUpBumper = 'R1';
          this.addComboTrick('X-UP');
        } else if (l1 && !r1 && !anyFoot && rx > 0.48 && Math.abs(ry) < 0.40) {
          this.bmxXUpActive = true;
          this.bmxXUpDir = 1;  // CCW / Oppo (+180 -> +250 deg)
          this.bmxXUpBumper = 'L1';
          this.addComboTrick('OPPO X-UP');
        } else if (kbCW) {
          this.bmxXUpActive = true;
          this.bmxXUpDir = -1;
          this.bmxXUpBumper = 'KB_CW';
          this.addComboTrick('X-UP');
        } else if (kbCCW) {
          this.bmxXUpActive = true;
          this.bmxXUpDir = 1;
          this.bmxXUpBumper = 'KB_CCW';
          this.addComboTrick('OPPO X-UP');
        }
      }

      if (this.bmxXUpActive) {
        const stillHeld = (this.bmxXUpBumper === 'R1' && r1 && !l1 && !anyFoot)
          || (this.bmxXUpBumper === 'L1' && l1 && !r1 && !anyFoot)
          || (this.bmxXUpBumper === 'KB_CW' && kbCW)
          || (this.bmxXUpBumper === 'KB_CCW' && kbCCW);
        if (!stillHeld) {
          this.bmxXUpActive = false;
          this.bmxXUpTweak = 0;
        } else if (this.bmxXUpBumper === 'R1' || this.bmxXUpBumper === 'L1') {
          // Moving RS into ANY other direction away from entry (+1, 0) smoothly tweaks X-Up from 180 deg -> full 250 deg!
          // Centering RS while keeping bumper held holds clean 180 deg ready to land in X-Up Ride!
          if (mag > 0.24) {
            const uX = rx / mag;
            const angleFromEntry = Math.acos(THREE.MathUtils.clamp(uX, -1, 1)); // 0 at Right, pi/2 at Up/Down, pi at Left
            const dirFactor = THREE.MathUtils.clamp((angleFromEntry - 0.14) / (Math.PI * 0.42), 0, 1);
            const magFactor = THREE.MathUtils.clamp((mag - 0.24) / 0.45, 0, 1);
            this.bmxXUpTweak = dirFactor * magFactor;
          } else {
            this.bmxXUpTweak = 0;
          }
        } else {
          // Keyboard tweaking: press any Arrow / IJKL key while holding E / X
          this.bmxXUpTweak = THREE.MathUtils.clamp((mag - 0.20) / 0.60, 0, 1);
        }
      }
    } else {
      // GROUND / MANUAL: X-Up Ride continues as long as the rider keeps holding the X-Up bumper (or E/X)!
      // Front tire castor self-aligning torque holds the front wheel straight along travel at exact +-180 deg.
      if (this.bmxXUpActive) {
        const stillRideHeld = !brake && (
          (this.bmxXUpBumper === 'R1' && r1 && !l1)
          || (this.bmxXUpBumper === 'L1' && l1 && !r1)
          || (this.bmxXUpBumper === 'KB_CW' && kbCW)
          || (this.bmxXUpBumper === 'KB_CCW' && kbCCW)
        );
        if (!stillRideHeld) {
          this.bmxXUpActive = false;
          this.bmxXUpOnGround = false;
        } else {
          this.bmxXUpOnGround = true;
        }
      }
      this.bmxXUpTweak = 0;
    }

    const targetAngle = this.bmxXUpActive
      ? this.bmxXUpDir * (XUP_BASE_RAD + this.bmxXUpTweak * (XUP_MAX_RAD - XUP_BASE_RAD))
      : 0;

    // 2nd-order physical handlebar spring-damper (crisp muscular turn, castor alignment on ground, smooth unwind!)
    const k = this.bmxXUpActive ? (isGround ? 260.0 : 210.0) : 195.0;
    const c = this.bmxXUpActive ? (isGround ? 30.0 : 25.5) : 25.0;
    const subDt = Math.min(dt, 0.05) * 0.5;
    for (let s = 0; s < 2; s++) {
      const err = targetAngle - this.bmxXUpAngle;
      const accel = err * k - this.bmxXUpVel * c;
      this.bmxXUpVel += accel * subDt;
      this.bmxXUpAngle += this.bmxXUpVel * subDt;
    }
    if (!this.bmxXUpActive && Math.abs(this.bmxXUpAngle) < 0.01 && Math.abs(this.bmxXUpVel) < 0.06) {
      this.bmxXUpAngle = 0;
      this.bmxXUpVel = 0;
    }
    this.bmxXUp = THREE.MathUtils.clamp(Math.abs(this.bmxXUpAngle) / Math.PI, 0, 1.4);
  }

  _tryCopingStallOrGrind(n, collider) {
    if (!this.lastR1 || this.bmxXUpActive || !collider || this.grindCooldown > 0) return false;
    const gHit = collider.findNearestGrind(this.pos, this.vel, 1.45);
    if (!gHit || gHit.spline.type !== 'coping') return false;
    const s = gHit.spline;
    const speedAlong = Math.abs(this.vel.x * s.dir.x + this.vel.z * s.dir.z);
    const hLen = Math.hypot(n.x, n.z);
    const dropNormal = hLen > 1e-4 ? new THREE.Vector3(n.x / hLen, 0, n.z / hLen) : new THREE.Vector3(0, 0, -1);
    const isStall = speedAlong <= 2.4;
    this._enterGrind(gHit, this.lastInput || { steer: 0, flickY: 0 }, isStall, dropNormal);
    return true;
  }

  _engageBallisticTransfer(tf, launchVy) {
    const vy = THREE.MathUtils.clamp(launchVy, 4.4, 11.2);
    this.vel.y = vy;
    const dy = this.pos.y - tf.y;
    const disc = Math.max(0.25, vy * vy + 2 * GRAVITY * Math.max(-0.45, dy));
    const T = Math.max(0.26, (vy + Math.sqrt(disc)) / GRAVITY);

    let reqVx = (tf.x - this.pos.x) / T;
    let reqVz = (tf.z - this.pos.z) / T;
    const reqSpd = Math.hypot(reqVx, reqVz);
    if (reqSpd > 9.8) {
      reqVx = (reqVx / reqSpd) * 9.8;
      reqVz = (reqVz / reqSpd) * 9.8;
    }
    // Blend 78% toward exact ballistic parabola at launch so arc looks natural & lands dead-center in transition!
    this.vel.x = THREE.MathUtils.lerp(this.vel.x, reqVx, 0.78);
    this.vel.z = THREE.MathUtils.lerp(this.vel.z, reqVz, 0.78);

    this.activeTransfer = {
      x: tf.x,
      y: tf.y,
      z: tf.z,
      normal: tf.normal.clone(),
      downYaw: tf.downYaw,
      kind: tf.kind || 'TRANSFER',
    };
  }

  _captureQuarterAirBank(n) {
    // Preserve authentic sideways bank angle when launching out of ANY quarterpipe / transition (air, hip, transfer, or flyout)!
    if (!n || n.y >= 0.91) {
      this.airQuarterRoll = 0;
      return;
    }
    const steep = THREE.MathUtils.clamp((0.92 - n.y) / 0.55, 0.35, 1.0);
    // Determine natural lean side from live cornering roll, steering carve, or diagonal ramp approach angle
    const crossY = this.rideFwd.z * n.x - this.rideFwd.x * n.z;
    const rawSide = this.rollAngle * 1.4 + this.carveLean * 0.45 + crossY * 0.85;
    const bankSign = Math.abs(rawSide) > 0.08 ? Math.sign(rawSide) : (Math.abs(this.lastSteerInput) > 0.08 ? Math.sign(this.lastSteerInput) : 0);
    if (bankSign !== 0) {
      const mag = THREE.MathUtils.clamp(Math.abs(this.rollAngle) * 1.1 + 0.24 + steep * 0.32, 0.26, 0.68);
      this.airQuarterRoll = bankSign * mag;
    } else {
      this.airQuarterRoll = 0;
    }
  }

  _applyTransitionPopIntent(baseVy, n, defaultName) {
    const curHoriz = Math.hypot(this.vel.x, this.vel.z);
    const col = this._collider;
    const distCoping = col ? col.distToNearestCoping(this.pos) : Infinity;
    const ridingUpSlope = n.y < 0.94 && (this.vel.y > 0.25 || curHoriz > 1.8);
    this.activeTransfer = null;

    if (!ridingUpSlope) {
      // Flat ground / deck / grind pop
      this.airQuarterRoll = 0;
      this.vel.y = Math.max(0, this.vel.y * 0.45) + baseVy;
      return defaultName;
    }

    this._captureQuarterAirBank(n);

    // Determine rider intent from WHERE in the quarterpipe/spine/hip they popped:
    const nearCoping = n.y < 0.72 || distCoping < 1.15;
    const spd3D = this.vel.length();
    const approachDir = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    if (this.isFakie) approachDir.negate();
    const transfer = col ? col.findSpineOrHipTransfer(this.pos, approachDir, n, this.lastSteerInput) : null;

    if (nearCoping) {
      this.launchNormal.copy(n);
      if (transfer) {
        // Automatic Ballistic Spine / Hip / Box Transfer!
        const isSpine = transfer.kind === 'SPINE TRANSFER';
        const targetVy = isSpine
          ? Math.min(8.6, Math.max(4.8, spd3D * 0.68 + baseVy * 0.42))
          : Math.min(10.6, Math.max(5.4, spd3D * 0.80 + baseVy * 0.50));
        this._engageBallisticTransfer(transfer, targetVy);
        return defaultName === 'BUNNYHOP' || defaultName === 'OLLIE' ? transfer.kind : defaultName;
      }
      // Late pop near coping on a quarterpipe / vert -> straight UP Vert Air landing back inside the transition!
      this.vel.y = Math.min(13.2, Math.max(this.vel.y + baseVy * 0.65, spd3D * 0.96 + 2.2));
      const hLen = Math.hypot(n.x, n.z);
      const nx = hLen > 1e-4 ? n.x / hLen : 0;
      const nz = hLen > 1e-4 ? n.z / hLen : 0;
      const pullIn = Math.max(0.65, Math.min(1.6, spd3D * 0.14));
      this.vel.x = this.vel.x * 0.12 + nx * pullIn;
      this.vel.z = this.vel.z * 0.12 + nz * pullIn;
      return defaultName === 'BUNNYHOP' || defaultName === 'OLLIE' ? (n.y < 0.30 ? 'VERT AIR' : 'QUARTER AIR') : defaultName;
    }

    // Early pop in lower/mid quarterpipe -> check if aimed straight over a nearby spine/hip first, else Flyout onto deck!
    if (transfer && transfer.dist < 3.6) {
      this.launchNormal.copy(n);
      this._engageBallisticTransfer(transfer, Math.min(9.2, Math.max(5.2, this.vel.y * 0.8 + baseVy * 0.78)));
      return defaultName === 'BUNNYHOP' || defaultName === 'OLLIE' ? transfer.kind : defaultName;
    }

    this.launchNormal.set(0, 1, 0);
    const fwdX = Math.sin(this.yaw);
    const fwdZ = Math.cos(this.yaw);
    const dirSign = this.isFakie ? -1 : 1;
    this.vel.x += fwdX * dirSign * 1.45;
    this.vel.z += fwdZ * dirSign * 1.45;
    this.vel.y = Math.min(10.8, Math.max(this.vel.y * 0.88, 1.0) + baseVy * 1.02);
    return defaultName === 'BUNNYHOP' || defaultName === 'OLLIE' ? 'FLYOUT' : defaultName;
  }

  _launchBmxPop(name, targetWhip, targetBar, pts, charge = 0.92, isNollie = false) {
    // Exact realistic BMX bunnyhop heights: 70 cm standard (4.99 m/s), ~92 cm with LS Down->Up pre-pump, 110+ cm with Tuck!
    const wasGrind = this.state === 'GRIND';
    const prevGrind = this.grind;
    const pumpMult = 1.0 + this.hopPumpBonus * 0.15 + Math.max(0, this.bodyPumpPos) * 0.05;
    const baseVy = (isNollie ? HOP_STD_VY * 0.92 : HOP_STD_VY) * pumpMult;
    this.hopPumpBonus = 0;
    this.hopPumpTimer = 0;
    this.pumpPreload = 0;
    const n = wasGrind ? _up : this.groundNormal;

    // RB / R1 held near coping -> lock directly into Coping Stall or Coping Grind instead of airing!
    if (!wasGrind && n.y < 0.90 && this._tryCopingStallOrGrind(n, this._collider)) {
      return;
    }

    const resolvedName = this._applyTransitionPopIntent(baseVy, n, name);

    if (wasGrind && prevGrind) {
      // Directional hop OUT of Grind or Stall using LT/RT lean OR Left Stick direction!
      const sideExit = Math.abs(this.lastTriggerLean) > 0.14 ? this.lastTriggerLean : this.lastSteerInput;
      if (prevGrind.isStall && prevGrind.dropNormal) {
        this.vel.x = prevGrind.dropNormal.x * 2.4;
        this.vel.z = prevGrind.dropNormal.z * 2.4;
        if (Math.abs(sideExit) > 0.14) {
          const rx = -prevGrind.dropNormal.z;
          const rz = prevGrind.dropNormal.x;
          this.vel.x += rx * sideExit * 2.2;
          this.vel.z += rz * sideExit * 2.2;
        }
        this.yaw = Math.atan2(this.vel.x, this.vel.z);
        this.vel.y = Math.max(this.vel.y, 3.2);
      } else if (Math.abs(sideExit) > 0.12) {
        const rfX = prevGrind.spline.dir.x * prevGrind.sign;
        const rfZ = prevGrind.spline.dir.z * prevGrind.sign;
        const rLen = Math.hypot(rfX, rfZ) || 1;
        // Three.js RH perpendicular RIGHT vector for heading (rfX, 0, rfZ) is (-rfZ, 0, rfX)
        const rightX = -rfZ / rLen;
        const rightZ = rfX / rLen;
        this.vel.x += rightX * sideExit * 3.25;
        this.vel.z += rightZ * sideExit * 3.25;
        this.pos.x += rightX * Math.sign(sideExit) * 0.10;
        this.pos.z += rightZ * Math.sign(sideExit) * 0.10;
      }
      this.grind = null;
      this.grindCooldown = 0.36;
    } else if (Math.abs(this.lastTriggerLean) > 0.14 && !this.activeTransfer) {
      // LT / RT leaned sideways Bunnyhop!
      _right.set(-Math.cos(this.yaw), 0, Math.sin(this.yaw));
      this.vel.addScaledVector(_right, this.lastTriggerLean * 2.65);
    }

    this.state = 'AIR';
    const wasManual = this.manualType !== '';
    this.manualType = '';
    this.fakieSliderActive = false;
    this.airTime = 0;
    this.coyoteTime = 0;
    // Capture true pre-carve / Fakie-Manual angular momentum L = I * omega into the air (required for flat 360s & Fullcabs!)
    this._captureCarveAngularMomentum(wasManual ? 1.12 : 1.0);
    this.airFlipVel = 0;
    this.bmxCrankflip = 0;
    this.bmxTargetCrankflip = 0;
    this.trickName = resolvedName;
    this.trickTimer = 0;
    this.trickCaught = false;
    this.airSpinAccum = 0;
    this.bmxIsNollie = isNollie;
    this.bmxHopPhase = 0;
    this._resetWhipPhysics();
    this.bmxBarSpin = 0;
    if (Math.abs(targetWhip) > 0) {
      this._startWhipPhysics('AIR', Math.sign(targetWhip));
    }
    this.bmxTargetBarSpin = targetBar;
    this.bmxSpinCount = 1;
    this.bmxSpinHoldKind = targetWhip < 0 && targetBar === 0 ? 'TAILWHIP_CW'
      : (targetWhip > 0 && targetBar === 0 ? 'TAILWHIP_CCW'
      : (targetBar < 0 && targetWhip === 0 ? 'BARSPIN_CW'
      : (targetBar > 0 && targetWhip === 0 ? 'BARSPIN_CCW' : '')));
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.tuckApplied = false;
    this.tuckAmt = 0;
    this.trickDuration = Math.abs(targetWhip) > 0 ? 0.50 : (Math.abs(targetBar) > 0 ? 0.36 : 0.46);

    this.addComboTrick(this.isFakie && resolvedName === 'BUNNYHOP' ? 'HALF CAB HOP' : resolvedName, pts);
    if (this.audio) this.audio.playPop(charge);
  }

  _launchPop(name, targetRoll, targetYaw, pts, charge = 0.9) {
    const wasGrind = this.state === 'GRIND';
    const prevGrind = this.grind;
    const pumpMult = 1.0 + this.hopPumpBonus * 0.15 + Math.max(0, this.bodyPumpPos) * 0.05;
    const popSpeed = HOP_STD_VY * (0.90 + charge * 0.14) * pumpMult;
    this.hopPumpBonus = 0;
    this.hopPumpTimer = 0;
    this.pumpPreload = 0;
    const n = wasGrind ? _up : this.groundNormal;

    if (!wasGrind && n.y < 0.90 && this._tryCopingStallOrGrind(n, this._collider)) {
      return;
    }

    const resolvedName = this._applyTransitionPopIntent(popSpeed, n, name);

    if (wasGrind && prevGrind) {
      const sideExit = Math.abs(this.lastTriggerLean) > 0.14 ? this.lastTriggerLean : this.lastSteerInput;
      if (prevGrind.isStall && prevGrind.dropNormal) {
        this.vel.x = prevGrind.dropNormal.x * 2.4;
        this.vel.z = prevGrind.dropNormal.z * 2.4;
        this.yaw = Math.atan2(this.vel.x, this.vel.z);
        this.vel.y = Math.max(this.vel.y, 3.0);
      } else if (Math.abs(sideExit) > 0.12) {
        const rfX = prevGrind.spline.dir.x * prevGrind.sign;
        const rfZ = prevGrind.spline.dir.z * prevGrind.sign;
        const rLen = Math.hypot(rfX, rfZ) || 1;
        this.vel.x += (-rfZ / rLen) * sideExit * 3.1;
        this.vel.z += (rfX / rLen) * sideExit * 3.1;
      }
      this.grind = null;
      this.grindCooldown = 0.36;
    } else if (Math.abs(this.lastTriggerLean) > 0.14 && !this.activeTransfer) {
      _right.set(-Math.cos(this.yaw), 0, Math.sin(this.yaw));
      this.vel.addScaledVector(_right, this.lastTriggerLean * 2.4);
    }
    this.state = 'AIR';
    this.manualType = '';
    this.airTime = 0;
    this.coyoteTime = 0;
    // Carry subtle pre-carve rotational momentum into Ollie / Flip spins
    this.airYawVel = THREE.MathUtils.clamp(this.carveWindup * 0.40, -2.4, 2.4);
    this.airFlipVel = 0;
    this.trickName = resolvedName;
    this.trickTimer = 0;
    this.trickDuration = Math.abs(targetRoll) > 0 || Math.abs(targetYaw) > 0 ? 0.46 : 0.38;
    this.targetRoll = targetRoll;
    this.targetYaw = targetYaw;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardPitch = 0.34;
    this.trickCaught = false;
    this.airSpinAccum = 0;

    this.addComboTrick(resolvedName, pts);
    if (this.audio) this.audio.playPop(charge);
  }

  _stepGround(dt, input, collider) {
    this.coyoteTime = 0.14;
    const isManual = this.state === 'MANUAL';
    const n = this.groundNormal;

    // Keep persistent 3D surface-tangent forward vector strictly orthogonal to groundNormal (works 0..90 deg vert!)
    this.rideFwd.addScaledVector(n, -this.rideFwd.dot(n));
    if (this.rideFwd.lengthSq() < 1e-6) {
      this.rideFwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      this.rideFwd.addScaledVector(n, -this.rideFwd.dot(n));
    }
    this.rideFwd.normalize();
    _fwd.copy(this.rideFwd);
    _right.crossVectors(n, _fwd).normalize();

    // True 3D signed speed along ramp tangent (+ forward, - Freecoaster Fakie!)
    let rawAlong = this.vel.dot(_fwd);
    this.signedSpeed = rawAlong;
    this.isFakie = rawAlong < -0.35;

    // Skateboard: pressing Gas/Push while rolling backwards (Fakie) seamlessly flips heading & stance (Regular <-> Switch)
    if (this.isFakie && this.mode === 'SKATE' && input.push) {
      this.rideFwd.negate();
      _fwd.copy(this.rideFwd);
      this.yaw = Math.atan2(Math.sin(this.yaw + Math.PI), Math.cos(this.yaw + Math.PI));
      this.isSwitch = !this.isSwitch;
      this.isFakie = false;
      rawAlong = this.vel.dot(_fwd);
      this.signedSpeed = rawAlong;
      this.showBanner(this.isSwitch ? 'SWITCH STANCE' : 'REGULAR STANCE');
    }

    // Smooth, controlled BMX/MTB/Fixie/Skate steering + LT+RT rear-wheel drift / Fixie locked-cog skid!
    const steer = input.steer; // +1 = steer RIGHT, -1 = steer LEFT (Bikes: LS | Skate Gamepad: LT/RT Triggers!)
    const spd3D = this.vel.length();
    const fixieSkidNow = this.mode === 'FIXIE' && Boolean(input.brake && !input.r1 && !input.l1) && !isManual && !this.isFakie && !this.whipActive && spd3D > 1.4;
    this.fixieSkidAmt += ((fixieSkidNow ? 1 : 0) - this.fixieSkidAmt) * Math.min(1, dt * 14);
    const dualTriggerSlide = (this.isBike && (input.l2Val > 0.35 && input.r2Val > 0.35) && !isManual) || fixieSkidNow;
    const trigLean = (this.isBike && !dualTriggerSlide) ? this.lastTriggerLean : 0; // Bike LT/RT bank lean (Skate uses LT/RT directly as steer!)
    this.carveLean += (steer - this.carveLean) * Math.min(1, dt * 9.5);

    const maxDelta = THREE.MathUtils.lerp(0.50, 0.25, Math.min(1, spd3D / 11.0));
    const combinedSteer = THREE.MathUtils.clamp(this.carveLean + trigLean * 0.34, -1.15, 1.15);
    const delta = combinedSteer * maxDelta;
    const activeWB = this.mode === 'MTB' ? 1.06 : (this.mode === 'BMX24' ? 1.005 : (this.mode === 'FIXIE' ? 1.00 : 0.939));
    const kinYawRate = -(Math.max(1.2, spd3D) / activeWB) * Math.tan(delta) * 0.80;

    // Physics-based Manual / Nose Manual Swing-Pivot (Fakie Manual whips front wheel around with momentum; Nose Manual whips rear around!)
    // + Rear-wheel Tailspin continuation after landing on rear wheel from a spin!
    const wantNoseSwing = isManual && this.manualType === 'NOSE MANUAL' && spd3D > 0.45 && Math.abs(steer) > 0.12 && (!this.isFakie || Math.abs(this.manualPivotVel) > 1.2);
    const wantFakieSwing = isManual && this.manualType === 'MANUAL' && spd3D > 0.45 && Math.abs(steer) > 0.12 && (this.isFakie || Math.abs(this.manualPivotVel) > 1.2);
    const isManualPivotActive = wantNoseSwing || wantFakieSwing;
    const isNosePivot = wantNoseSwing;
    const isFakieManPivot = wantFakieSwing;

    // Kevin Porter Fakie Slider: pressing R1 (CW) or L1 (CCW) while rolling Fakie throws the bike broadside into a controllable slider!
    // Left Stick in slide direction slides all the way out to forward (180 Kevin Porter slide-out); opposite/neutral holds & extends the slider!
    const sliderBtnR1 = this.isBike && Boolean(input.r1 && !input.l1 && !input.brake);
    const sliderBtnL1 = this.isBike && Boolean(input.l1 && !input.r1 && !input.brake);
    const sliderBtnAny = sliderBtnR1 || sliderBtnL1;
    if (!this.fakieSliderActive && sliderBtnAny && this.isFakie && !isManual && !this.whipActive && !this.bmxXUpActive && this.kickturnTimer <= 0 && this.tailspinTimer <= 0 && spd3D > 1.0) {
      this.fakieSliderActive = true;
      this.fakieSliderDir = sliderBtnR1 ? -1 : 1; // R1 = CW (-Y), L1 = CCW (+Y)
      this.fakieSliderTimer = 0;
      this.yawRate = this.fakieSliderDir * 5.8;
      this.showBanner('FAKIE SLIDER');
      if (this.audio) this.audio.playPush();
    }

    if (this.fakieSliderActive) {
      this.fakieSliderTimer += dt;
      const velDir = spd3D > 0.2 ? this.vel.clone().multiplyScalar(1 / spd3D) : this.rideFwd.clone().negate();
      // Signed angle from pure Fakie (0) -> 90 deg broadside (+PI/2) -> full 180 forward slide-out (+PI)
      const cosSlide = THREE.MathUtils.clamp(-this.rideFwd.dot(velDir), -1, 1);
      const crossN = _tmpV.crossVectors(velDir, this.rideFwd).dot(n);
      const signedAng = Math.atan2(crossN * (-this.fakieSliderDir), cosSlide);
      const steerInSlideDir = -steer * this.fakieSliderDir; // >0 = push LS in slide direction to slide OUT forward!
      const holdingSlider = this.fakieSliderDir < 0 ? sliderBtnR1 : sliderBtnL1;

      if (!holdingSlider || spd3D < 0.65 || isManual || this.whipActive) {
        this.fakieSliderActive = false;
        if (signedAng > Math.PI * 0.60 && spd3D >= 0.65) {
          this.rideFwd.copy(velDir);
          if (Math.hypot(this.rideFwd.x, this.rideFwd.z) > 0.22) this.yaw = Math.atan2(this.rideFwd.x, this.rideFwd.z);
          this.isFakie = false;
          this.showBanner('SLIDER OUT');
        }
      } else if (steerInSlideDir > 0.14) {
        // Steering WITH slider direction -> Kevin Porter smooth 180 slide-out into forward riding!
        const outRate = this.fakieSliderDir * (3.4 + steerInSlideDir * 5.2);
        this.yawRate += (outRate - this.yawRate) * Math.min(1, dt * 14.0);
        if (signedAng >= Math.PI * 0.86) {
          this.rideFwd.copy(velDir);
          if (Math.hypot(this.rideFwd.x, this.rideFwd.z) > 0.22) this.yaw = Math.atan2(this.rideFwd.x, this.rideFwd.z);
          this.isFakie = false;
          this.fakieSliderActive = false;
          this.yawRate = 0;
          this.showBanner('SLIDER OUT');
        }
      } else if (steerInSlideDir < -0.14) {
        // Steering AGAINST slide-out -> dig back in to keep sliding longer or pull back toward Fakie!
        const holdAng = THREE.MathUtils.clamp(Math.PI * 0.44 - Math.abs(steerInSlideDir) * 0.52, 0.28, Math.PI * 0.48);
        const holdRate = THREE.MathUtils.clamp((holdAng - signedAng) * 5.2, -5.5, 5.5) * this.fakieSliderDir;
        this.yawRate += (holdRate - this.yawRate) * Math.min(1, dt * 12.0);
      } else {
        // Neutral LS while holding R1/L1 -> lock cleanly into ~85 deg broadside Fakie Slider!
        const broadsideRate = THREE.MathUtils.clamp((Math.PI * 0.47 - signedAng) * 5.0, -6.2, 6.2) * this.fakieSliderDir;
        this.yawRate += (broadsideRate - this.yawRate) * Math.min(1, dt * 12.0);
      }
      // Realistic tire scrub during broadside slider (gentle enough to pull long Kevin Porter sliders!)
      this.vel.multiplyScalar(Math.exp(-1.10 * dt));
    } else if (this.tailspinTimer > 0 && this.isBike) {
      // Rear-wheel Tailspin rollout: conserve remaining landing spin momentum around rear tire!
      this.tailspinTimer = Math.max(0, this.tailspinTimer - dt);
      const spinDir = Math.sign(this.tailspinVel || 1);
      const steerAssist = -steer * spinDir; // >0 = steering WITH tailspin, <0 = braking tailspin
      if (steerAssist > 0.12) {
        this.tailspinVel += spinDir * steerAssist * 4.5 * dt;
        this.tailspinVel *= Math.exp(-2.4 * dt);
      } else if (steerAssist < -0.15) {
        this.tailspinVel *= Math.exp(-11.0 * dt);
      } else {
        this.tailspinVel *= Math.exp(-4.6 * dt);
      }
      this.tailspinVel = THREE.MathUtils.clamp(this.tailspinVel, -9.8, 9.8);
      this.yawRate = this.tailspinVel;
      this.tailspinAccum += Math.abs(this.tailspinVel * dt);
      if (this.tailspinAccum >= 0.55 && !this.tailspinAnnounced) {
        this.tailspinAnnounced = true;
        this.addComboTrick('TAILSPIN');
      }
      if (Math.abs(this.tailspinVel) < 0.65 || this.tailspinTimer <= 0) {
        this.tailspinTimer = 0;
        this.tailspinVel = 0;
      }
    } else if (isManualPivotActive) {
      // Strong momentum-driven swing around the grounded tire: stays alive right through 90 -> 180 deg!
      const steerMag = Math.abs(steer);
      const progSteer = Math.sign(steer) * (0.35 + 0.65 * steerMag * steerMag);
      const swingSpeed = THREE.MathUtils.clamp(3.8 + spd3D * 1.15, 4.2, 9.4);
      const targetPivot = -progSteer * swingSpeed;
      this.manualPivotVel += (targetPivot - this.manualPivotVel) * Math.min(1, dt * 13.5);
      this.yawRate = this.manualPivotVel;
    } else {
      // Bleed residual manual pivot momentum smoothly if still in manual, or zero on 2-wheel ground
      if (isManual && Math.abs(this.manualPivotVel) > 0.25) {
        this.manualPivotVel *= Math.exp(-6.5 * dt);
        this.yawRate = this.manualPivotVel;
      } else {
        this.manualPivotVel = 0;
        if (dualTriggerSlide && spd3D > 1.0 && Math.abs(steer) > 0.08) {
          // Physical BMX Skidding (LT+RT + direction): rear tire breaks loose and swings heading into the drift!
          const skidYaw = -steer * THREE.MathUtils.clamp(2.6 + spd3D * 0.42, 2.8, 5.2);
          this.yawRate += (skidYaw - this.yawRate) * Math.min(1, dt * 12.0);
        } else {
          const manualScale = isManual ? 0.72 : 1.0;
          this.yawRate = THREE.MathUtils.clamp(kinYawRate * manualScale, -3.4, 3.4);
        }
      }
    }

    // Rotate rideFwd around current surface normal!
    if (Math.abs(this.yawRate) > 1e-5) {
      _qRotN.setFromAxisAngle(n, this.yawRate * dt);
      this.rideFwd.applyQuaternion(_qRotN).normalize();
    }
    // Keep horizontal yaw synced whenever not riding purely straight up 90 deg vert
    if (Math.hypot(this.rideFwd.x, this.rideFwd.z) > 0.22) {
      this.yaw = Math.atan2(this.rideFwd.x, this.rideFwd.z);
    }

    // Realistic BMX/Skate cornering lean (gentle ~14..21 deg in tight turns; up to ~27 deg with active LT/RT bank lean -- never 45 deg MotoGP!)
    const clampedSigned = THREE.MathUtils.clamp(this.signedSpeed, -11.5, 11.5);
    const latAccel = clampedSigned * (-this.yawRate);
    const baseCarveRoll = THREE.MathUtils.clamp(
      Math.atan2(latAccel * 0.36, GRAVITY) * 0.56 + this.carveLean * 0.04 * (this.isFakie ? -1 : 1),
      -0.36,
      0.36
    );
    // Bike tip-over / wash-out recovery (e.g. rolling out too steeply / aggressively from a Feeble grind!)
    if (this.bailTimer > 0) {
      this.bailTimer = Math.max(0, this.bailTimer - dt);
      const targetBailRoll = this.bailTimer > 0.16 ? (this.bailDir * 1.32) : 0; // Tips ~76 deg onto its side, then picks back up!
      this.rollAngle += (targetBailRoll - this.rollAngle) * Math.min(1, dt * 11.0);
      this.rollVel = 0;
      this.vel.multiplyScalar(Math.exp(-4.2 * dt));
      this.yawRate *= Math.exp(-5.0 * dt);
      this.pushPhase = 0;
      this.pushTimer = 0;
    } else {
      const sliderLean = this.fakieSliderActive ? (-this.fakieSliderDir * 0.36) : 0;
      const targetRoll = THREE.MathUtils.clamp(baseCarveRoll + trigLean * 0.22 + sliderLean, -0.48, 0.48);
      const rollAcc = (targetRoll - this.rollAngle) * 58.0 - this.rollVel * 12.0;
      this.rollVel += rollAcc * dt;
      this.rollAngle = THREE.MathUtils.clamp(this.rollAngle + this.rollVel * dt, -0.48, 0.48);
    }

    // Track pre-carve & Fakie-Manual angular momentum built by ground tire cornering torque!
    // Carving briefly right before popping loads real angular momentum L into the jump (enabling flat 360s)!
    const windupRate = isFakieManPivot ? 14.0 : 8.5;
    this.carveWindup += (this.yawRate - this.carveWindup) * Math.min(1, dt * windupRate);
    const activeCornering = Math.abs(this.yawRate) > 0.25 || Math.abs(combinedSteer) > 0.16;
    if (activeCornering) {
      const spdFactor = THREE.MathUtils.clamp(spd3D / 3.0, 0.40, 1.15);
      const manualMult = isFakieManPivot ? 1.20 : 1.0;
      const targetCarveL = THREE.MathUtils.clamp(
        (this.yawRate * 2.55 - combinedSteer * 1.95 * spdFactor - this.rollAngle * 1.65) * manualMult,
        -8.6,
        8.6
      );
      this.carveMomentum += (targetCarveL - this.carveMomentum) * Math.min(1, dt * (isFakieManPivot ? 15.0 : 12.0));
    } else {
      // Riding straight bleeds off pre-carve angular momentum cleanly (must carve shortly before pop!)
      this.carveMomentum *= Math.exp(-5.4 * dt);
    }

    // 2-Stage Preload Lever: Skate tilts tail slightly when arming; BMX stays 100% level until actual jump!
    const armDown = this.flickState === 'ARMED_DOWN' || this.xlPopStance === 'TAIL';
    const armUp = this.flickState === 'ARMED_UP' || this.xlPopStance === 'NOSE';
    const targetPreload = this.isBike
      ? 0
      : (armDown ? 0.055 : (armUp ? -0.045 : 0));
    this.preloadPitch += (targetPreload - this.preloadPitch) * Math.min(1, dt * 15);

    // Project & align 3D velocity with REAL tire / 99A urethane lateral slip, LT+RT Rear Drift & Nosey/Fakie Pivots!
    _fwd.copy(this.rideFwd);
    const vnClean = this.vel.dot(n);
    this.vel.addScaledVector(n, -vnClean); // Keep velocity strictly tangent to ramp
    const speedAlong = this.vel.dot(_fwd);
    const vLat = this.vel.dot(_right);
    const accelAlong = THREE.MathUtils.clamp((speedAlong - this.prevSpeedAlong) / Math.max(dt, 0.008), -18, 18);
    this.prevSpeedAlong = speedAlong;

    // LT + RT held simultaneously while riding -> kick rear tire loose into a controlled BMX drift/skid!
    const targetRearSlide = (dualTriggerSlide && spd3D > 1.2) ? 1.0 : 0.0;
    this.rearSlideAmt += (targetRearSlide - this.rearSlideAmt) * Math.min(1, dt * 11);

    // True physical slip angle only (ZERO fake visual slideKick offset -> bike rolls cleanly where it points when skid ends!)
    const rawSlip = (Math.abs(speedAlong) + Math.abs(vLat) > 0.6
      ? Math.atan2(vLat, Math.max(0.85, Math.abs(speedAlong)))
      : 0);
    this.slipAngle += (THREE.MathUtils.clamp(rawSlip, -0.82, 0.82) - this.slipAngle) * Math.min(1, dt * 13);
    this.revertSlip *= Math.exp(-9.0 * dt);

    if (this.kickturnTimer <= 0) {
      const isBmx = this.isBike;
      const brakeSlide = (input.brake && Math.abs(this.carveLean) > 0.25) || dualTriggerSlide;
      // During Fakie Slider, Nose/Fakie Manual Pivot, or Tailspin, keep lateral grip minimal so momentum slides freely!
      const latGrip = this.fakieSliderActive
        ? 0.14
        : ((isManualPivotActive || this.tailspinTimer > 0)
          ? 0.22
          : (dualTriggerSlide
            ? 1.25
            : (brakeSlide
              ? (isBmx ? 3.2 : 2.2)
              : (input.brake ? (isBmx ? 5.0 : 3.2) : (this.isFakie ? (isBmx ? 7.8 : 6.4) : (isBmx ? 13.5 : 9.4))))));
      this.vel.addScaledVector(_right, -vLat * Math.min(1, dt * latGrip));
      const slipScrub = (this.fakieSliderActive || isManualPivotActive || this.tailspinTimer > 0)
        ? 0.05
        : (Math.min(1.0, Math.abs(vLat) * 0.24 + this.rearSlideAmt * 0.35) * (dualTriggerSlide ? 1.85 : (brakeSlide ? 3.2 : 0.85)));
      if (slipScrub > 0.05 && Math.abs(speedAlong) > 0.8) {
        this.vel.addScaledVector(_fwd, -Math.sign(speedAlong) * slipScrub * dt);
      }
      if (Math.abs(this.revertSlip) > 0.02 && Math.abs(vLat) > 0.35) {
        const revD = -this.revertSlip * Math.min(1, dt * 7.5);
        _qRotN.setFromAxisAngle(n, revD);
        this.rideFwd.applyQuaternion(_qRotN).normalize();
      }
    }

    // Realistic Pedal / Push acceleration & Momentum-based BMX Fakie Kickturn (only turns as far as current fakie speed allows for 180!)
    const maxPush = MAX_PUSH_SPEED;
    // B / Circle + R1 / L1 on ground OR seamlessly from Nose Manual -> Physics-based BMX FOOTJAM WHIP
    // (B/Circle + R1 = +1 CCW; B/Circle + L1 = -1 CW! Hold RS half-forward at catch to roll right back into Nose Manual!)
    const footjamR1 = this.isBike && Boolean(input.brake && input.r1 && !input.l1);
    const footjamL1 = this.isBike && Boolean(input.brake && input.l1 && !input.r1);
    const footjamComboNow = footjamR1 || footjamL1;
    if (!this.whipActive && footjamComboNow && !this.prevFootjamCombo && this.kickturnTimer <= 0) {
      const fromNose = this.state === 'MANUAL' && this.manualType === 'NOSE MANUAL';
      this.footjamFromNose = fromNose;
      this.footjamStartPitch = fromNose ? Math.min(-0.22, this.boardPitch) : 0;
      this.footjamEntrySpd = Math.max(2.2, spd3D);
      this.state = 'GROUND';
      this.manualType = '';
      this.manualPivotVel = 0;
      const fjDir = footjamR1 ? 1 : -1;
      this._startWhipPhysics('FOOTJAM', fjDir);
      this.showBanner(fromNose ? 'NOSE MANUAL -> FOOTJAM WHIP' : 'FOOTJAM WHIP');
      if (this.audio) this.audio.playPop(0.55);
    }
    this.prevFootjamCombo = footjamComboNow;

    if (this.whipActive && this.whipMode === 'FOOTJAM') {
      const wantNoseOut = Boolean(input.flickY > 0.16 && input.flickY < 0.72 && Math.abs(input.flickX) < 0.48);
      // Front tire jammed on ground (gentler braking when rolling in/out of Nose Manual so flow stays alive!)
      const brakeRate = (this.footjamFromNose || wantNoseOut) ? 4.6 : 10.5;
      this.vel.multiplyScalar(Math.exp(-brakeRate * dt));
      const noseIn = THREE.MathUtils.clamp(this.whipElapsed / 0.11, 0, 1);
      const startP = this.footjamFromNose ? (this.footjamStartPitch || -0.26) : 0;
      const targetNose = this.whipCatching
        ? (wantNoseOut ? -0.26 : -0.14)
        : THREE.MathUtils.lerp(startP, -0.38, Math.sin(noseIn * Math.PI * 0.5));
      this.boardPitch += (targetNose - this.boardPitch) * Math.min(1, dt * 16);
      this.pushPhase = 0;
      this.pushTimer = 0;
      const holdFootjam = Boolean(input.brake && (this.footjamWhipDir > 0 ? input.r1 : input.l1));
      this._stepWhipPhysics(dt, holdFootjam, _fwd, wantNoseOut);
    } else if (this.kickturnTimer > 0) {
      const prevP = 1.0 - this.kickturnTimer / this.kickturnDur;
      this.kickturnTimer = Math.max(0, this.kickturnTimer - dt);
      const curP = 1.0 - this.kickturnTimer / this.kickturnDur;
      const easePrev = prevP * prevP * (3 - 2 * prevP);
      const easeCur = curP * curP * (3 - 2 * curP);
      const dYaw = (easeCur - easePrev) * this.kickturnTargetAngle * this.kickturnDir;
      _qRotN.setFromAxisAngle(n, dYaw);
      this.rideFwd.applyQuaternion(_qRotN).normalize();
      if (Math.hypot(this.rideFwd.x, this.rideFwd.z) > 0.22) {
        this.yaw = Math.atan2(this.rideFwd.x, this.rideFwd.z);
      }
      const liftScale = this.kickturnTargetAngle / Math.PI;
      this.boardPitch = Math.sin(curP * Math.PI) * 0.28 * Math.max(0.45, liftScale);
      this.pushPhase = 0;
      this.pushTimer = 0;
      if (this.kickturnTimer <= 0) {
        if (this.kickturnTargetAngle >= Math.PI * 0.72 || this.vel.dot(this.rideFwd) > -0.2) {
          this.isFakie = false;
        }
        this.boardPitch = 0;
      }
    } else if (this.isFakie) {
      if (this.isBike && input.push) {
        // Momentum determines how far the kickturn swings: >= 3.2 m/s = full 180, slower = proportional partial turn!
        const fakieSpd = Math.abs(rawAlong);
        const frac = THREE.MathUtils.clamp(fakieSpd / 3.2, 0.22, 1.0);
        this.kickturnTargetAngle = frac * Math.PI;
        this.kickturnDur = 0.18 + frac * 0.26;
        this.kickturnTimer = this.kickturnDur;
        this.kickturnDir = Math.abs(steer) > 0.12 ? -Math.sign(steer) : -1;
        this.showBanner(frac >= 0.85 ? 'KICKTURN 180' : 'KICKTURN');
        if (this.audio) this.audio.playPush();
      }
      this.pushPhase = 0;
      this.pushTimer = 0;
    } else {
      if (input.push && !isManual && this.pushCooldown <= 0 && speedAlong < maxPush) {
        this.pushTimer = this.isBike ? 0.52 : 0.58;
        this.pushCooldown = this.isBike ? 0.48 : 0.64;
        if (this.audio) this.audio.playPush();
      }
      if (this.pushTimer > 0) {
        this.pushTimer = Math.max(0, this.pushTimer - dt);
        const dur = this.isBike ? 0.52 : 0.58;
        this.pushPhase = 1.0 - this.pushTimer / dur;
        if (this.isBike || (this.pushPhase > 0.22 && this.pushPhase < 0.65)) {
          const headroom = Math.max(0, maxPush - Math.max(0, speedAlong));
          const accel = headroom * 1.15 + 2.2;
          this.vel.addScaledVector(_fwd, accel * dt);
        }
      } else {
        this.pushPhase = 0;
      }
    }

    // Brake / Powerslide
    if (input.brake) {
      this.vel.multiplyScalar(Math.exp(-3.8 * dt));
    }

    // Slope gravity projected onto 3D surface tangent plane (at 90 deg vert, gives exact -G vertically!)
    const gDotN = -GRAVITY * n.y;
    _slopeVec.set(-gDotN * n.x, -GRAVITY - gDotN * n.y, -gDotN * n.z);
    this.vel.addScaledVector(_slopeVec, dt);

    // Realistic Body Up/Down Compression & Pumping via Left Stick Y (input.pitch: -1 = crouch down, +1 = push/extend up!)
    const targetBodyPump = THREE.MathUtils.clamp(input.pitch || 0, -1, 1);
    const prevBodyPump = this.bodyPumpPos;
    this.bodyPumpPos += (targetBodyPump - this.bodyPumpPos) * Math.min(1, dt * 13);
    this.bodyPumpVel = (this.bodyPumpPos - prevBodyPump) / Math.max(dt, 0.008);

    // Charge elastic leg compression when crouching down; convert into explosive up-pump when pushing stick UP!
    if (this.bodyPumpPos < -0.18) {
      this.pumpPreload = Math.min(1.0, this.pumpPreload + Math.abs(this.bodyPumpPos) * dt * 3.8);
    } else {
      this.pumpPreload = Math.max(0, this.pumpPreload - dt * 1.9);
    }
    if (this.hopPumpTimer > 0) {
      this.hopPumpTimer = Math.max(0, this.hopPumpTimer - dt);
      if (this.hopPumpTimer <= 0) this.hopPumpBonus = 0;
    }
    if ((this.bodyPumpVel > 1.0 && this.bodyPumpPos > -0.15) || (targetBodyPump > 0.45 && this.pumpPreload > 0.12)) {
      this.hopPumpBonus = Math.max(this.hopPumpBonus, Math.min(1.0, 0.35 + this.pumpPreload * 0.65));
      this.hopPumpTimer = 0.38;
    }

    // 1) True Curvature Centripetal G-Force & Conservation-of-Energy Transition / Roller Pumping:
    //    Work done pushing COM inward (LS Up) against centripetal acceleration a_c = v * |dN/dt| converts cleanly into speed!
    const slopeSteep = 1.0 - n.y;
    const upPumpActive = this.bodyPumpVel > 0.35 || this.bodyPumpPos > 0.28 || input.pump || input.crouch;
    if ((slopeSteep > 0.03 || this.centripetalG > 1.2) && upPumpActive) {
      const curSpd = this.vel.length();
      if (curSpd > 0.6 && curSpd < MAX_PUMP_SPEED) {
        const dirSign = speedAlong >= 0 ? 1 : -1;
        const rhythmMult = 0.72 + this.pumpPreload * 0.75 + Math.min(0.45, Math.max(0, this.bodyPumpVel) * 0.14);
        const slopeTerm = Math.min(1.0, slopeSteep * 1.45) * 9.2;
        const centTerm = Math.min(1.25, this.centripetalG * 0.085) * 6.2;
        const pumpAccel = (slopeTerm + centTerm) * rhythmMult;
        this.vel.addScaledVector(_fwd, dirSign * pumpAccel * dt);
        this.pumpBoost = Math.min(1, this.pumpBoost + dt * 3.8);
      }
    }

    // 2) Carve Pumping on Flat & Berms: pumping body (LS Down/Up) while carving/leaning generates realistic forward speed!
    const carveMag = Math.min(1.0, Math.max(Math.abs(this.carveLean), Math.abs(this.rollAngle) * 1.6));
    const pumpMotion = Math.min(1.5, Math.abs(this.bodyPumpVel) * 0.32 + (this.hopPumpTimer > 0.15 ? 0.55 : 0));
    if (carveMag > 0.24 && pumpMotion > 0.22 && !isManual) {
      const curSpd = this.vel.length();
      const carveCap = MAX_PUSH_SPEED * 1.15;
      if (curSpd > 0.8 && curSpd < carveCap) {
        const dirSign = speedAlong >= 0 ? 1 : -1;
        const headroom = Math.max(0.15, (carveCap - curSpd) / carveCap);
        const carveAccel = carveMag * pumpMotion * 4.4 * (0.45 + headroom * 0.85);
        this.vel.addScaledVector(_fwd, dirSign * carveAccel * dt);
        this.pumpBoost = Math.min(1, this.pumpBoost + dt * 2.5);
      }
    }

    // Gentle rolling friction (nearly frictionless on smooth wood/concrete vert!)
    const fric = this.matType === 2 ? 2.4 : (isManual ? 0.30 : (n.y < 0.85 ? 0.05 : 0.13));
    this.vel.multiplyScalar(Math.exp(-fric * dt));

    // Substepped 3D integration + TRUE Wheel-Curvature Sphere Collision (BMX 20" R=0.257m, Skate R=0.055m)!
    // Wheel radius & contact angle physically determine what rolls smoothly (transitions, banks, small lips) vs what stops (curbs/walls)!
    _prevPos.copy(this.pos);
    const wheelRadius = this.mode === 'MTB' ? 0.330 : (this.mode === 'FIXIE' ? 0.350 : (this.mode === 'BMX24' ? 0.305 : (this.isBike ? 0.262 : 0.055)));
    const stepLen = this.vel.length() * dt;
    const maxSubStep = wheelRadius * 0.72;
    const subSteps = Math.max(1, Math.min(6, Math.ceil(stepLen / maxSubStep)));
    const subDt = dt / subSteps;
    let wallN = null;
    for (let s = 0; s < subSteps; s++) {
      this.pos.addScaledVector(this.vel, subDt);
      const wn = collider.resolveWheelCollision(this.pos, n, wheelRadius, true);
      if (wn) {
        wallN = wn;
        const vn = this.vel.dot(wn);
        if (vn < 0) {
          const preSpd = this.vel.length();
          const impactCos = preSpd > 0.05 ? (-vn) / preSpd : 1.0;
          this.vel.addScaledVector(wn, -vn);
          // Head-on impact against a curb/wall above wheel climb arc stops cleanly; glancing wall brushes slide!
          if (impactCos > 0.65) {
            this.vel.multiplyScalar(0.12);
            break;
          }
        }
      }
    }

    // 3D Surface-Normal tracking:
    // On flat ground (n.y > 0.90), startOffset matches wheel climb arc (0.58 * R: ~15 cm BMX, ~4 cm Skate) so
    // smooth transitions catch seamlessly while 50 cm curbs NEVER snap/teleport the rider on top!
    const probeStart = n.y > 0.90 ? Math.max(0.05, wheelRadius * 0.62) : 0.62;
    let hit = collider.sampleAlongNormal(this.pos, n, 1.35, probeStart);
    if (!hit && n.y > 0.82) {
      const flatHit = collider.sampleGround(this.pos.x, this.pos.y + Math.max(0.06, wheelRadius * 0.65), this.pos.z, 1.45);
      if (flatHit) {
        hit = {
          point: new THREE.Vector3(this.pos.x, flatHit.y, this.pos.z),
          y: flatHit.y,
          normal: flatHit.normal,
          matType: flatHit.matType,
        };
      }
    }

    const curSpd3D = this.vel.length();
    if (hit) {
      // Natural momentum carry over coping lip: NO automatic hop! Only leave ground if true upward speed > 3.2 m/s!
      const crestingLip = (n.y < 0.72 && hit.normal.y > 0.90 && this.vel.y > 3.2 && curSpd3D > 3.6);
      if (crestingLip) {
        this._launchVertAir(n, collider, hit.point.y + 0.04);
      } else {
        // Stay smoothly attached to the transition / vert surface and rotate velocity & rideFwd by exact ramp curvature!
        _prevN.copy(n);
        this.pos.copy(hit.point);
        this.groundNormal.copy(hit.normal);
        this.matType = hit.matType;

        if (_prevN.dot(hit.normal) < 0.999999 && _prevN.dot(hit.normal) > 0.2) {
          // Real transition centripetal acceleration a_c = v * |dN/dt| (concave transitions compress rider & store pump energy!)
          const dN = _prevN.distanceTo(hit.normal);
          const rawCentG = Math.min(28.0, (dN / Math.max(dt, 0.008)) * curSpd3D);
          this.centripetalG += (rawCentG - this.centripetalG) * Math.min(1, dt * 12);

          _qRotN.setFromUnitVectors(_prevN, hit.normal);
          this.vel.applyQuaternion(_qRotN);
          this.rideFwd.applyQuaternion(_qRotN);
          this.rideFwd.addScaledVector(hit.normal, -this.rideFwd.dot(hit.normal));
          if (this.rideFwd.lengthSq() > 1e-6) this.rideFwd.normalize();
        } else {
          this.centripetalG *= Math.exp(-10 * dt);
        }
        // Keep velocity strictly tangent to the new normal
        const remVn = this.vel.dot(hit.normal);
        this.vel.addScaledVector(hit.normal, -remVn);

        // Dual-Contact Independent Front & Rear Wheel/Truck Ground Probes:
        // Measures true wheelbase pitch across rollers, wobbels, spines, banks & transition entries!
        const halfWB = this.mode === 'MTB' ? 0.53 : (this.mode === 'BMX24' ? 0.50 : (this.mode === 'FIXIE' ? 0.50 : (this.isBike ? 0.47 : 0.24)));
        _tmpV.copy(this.pos).addScaledVector(this.rideFwd, halfWB);
        const fWheel = collider.sampleWheelContact(_tmpV, hit.normal, 0.55, 0.36);
        _tmpV.copy(this.pos).addScaledVector(this.rideFwd, -halfWB);
        const rWheel = collider.sampleWheelContact(_tmpV, hit.normal, 0.55, 0.36);
        this.frontWheelGround = Boolean(fWheel && Math.abs(fWheel.height) < 0.24);
        this.rearWheelGround = Boolean(rWheel && Math.abs(rWheel.height) < 0.24);
        if (fWheel && rWheel) {
          const fH = THREE.MathUtils.clamp(fWheel.height, -0.22, 0.22);
          const rH = THREE.MathUtils.clamp(rWheel.height, -0.22, 0.22);
          const rawPitch = THREE.MathUtils.clamp(Math.atan2(fH - rH, halfWB * 2), -0.36, 0.36);
          this.wheelSlopePitch += (rawPitch - this.wheelSlopePitch) * Math.min(1, dt * 18);
          // Lift slightly on concave transitions so front/rear tires never clip into the curved ramp face!
          const sag = THREE.MathUtils.clamp((fH + rH) * 0.45, -0.02, 0.055);
          this.wheelSagY += (sag - this.wheelSagY) * Math.min(1, dt * 18);
        } else {
          this.wheelSlopePitch *= Math.exp(-12 * dt);
          this.wheelSagY *= Math.exp(-12 * dt);
        }
      }
    } else {
      // Rolled straight past the coping edge of a 90 deg vert wall, quarterpipe, or spine -> pure momentum (NO auto-hop!)
      if (n.y < 0.85 && this.vel.y > 2.6) {
        this._launchVertAir(n, collider, this.pos.y + 0.02);
      } else {
        this.launchNormal.copy(n.y < 0.80 ? n : _up);
        this.state = 'AIR';
        this.airTime = 0;
        this.manualType = '';
        this.tuckApplied = false;
      }
    }

    // Real Inverted-Pendulum Center-of-Mass (COM) Manual / Nose Manual Balance Physics!
    if (isManual) {
      const mSign = this.manualType === 'MANUAL' ? 1 : -1;
      const manStickY = (this.mode === 'SKATE' && input.hasGamepad)
        ? (this.manualType === 'NOSE MANUAL' ? this.footStickFront.y : this.footStickBack.y)
        : input.flickY;
      // Sweet spot angle + live terrain wheelbase pitch + longitudinal accel inertia
      const sweetPitch = mSign * (this.isBike ? 0.26 : 0.22) + this.wheelSlopePitch * 0.35;
      const stickBias = THREE.MathUtils.clamp((-manStickY - mSign * 0.36) * 0.14, -0.09, 0.09);
      const inertiaTorque = THREE.MathUtils.clamp(accelAlong * 0.014, -0.05, 0.05);
      const targetPitch = THREE.MathUtils.clamp(sweetPitch + stickBias + inertiaTorque, -0.38, 0.38);
      // Critically damped spring-pendulum around grounded rear/front axle (zero glitching or bouncing!)
      const pAcc = (targetPitch - this.manualPitch) * 38.0 - this.manualPitchVel * 11.5;
      this.manualPitchVel += pAcc * dt;
      this.manualPitch = THREE.MathUtils.clamp(this.manualPitch + this.manualPitchVel * dt, -0.40, 0.40);
      this.manualBalance = THREE.MathUtils.clamp((this.manualPitch - sweetPitch) * 4.5, -1, 1);
      this.boardPitch = this.manualPitch;
      // Clean directional exit: releasing stick back to center (or opposite side) cleanly drops out of manual!
      const stickReleased = this.manualType === 'MANUAL' ? (manStickY > -0.12) : (manStickY < 0.12);
      if (Math.hypot(this.vel.x, this.vel.z) < 0.35 || (!input.manual && stickReleased)) {
        this.manualExitHopKind = this.manualType === 'MANUAL' ? 'MANUAL' : 'NOSE';
        this.manualExitHopTimer = 0.20; // Allows snapping cleanly across center into a pop out of manual!
        this.state = 'GROUND';
        this.manualType = '';
        this.manualPitchVel = 0;
        this.manualPivotVel = 0;
      }
    } else if (this.tailspinTimer > 0) {
      // Keep front wheel lifted smoothly while pivoting on rear wheel during Tailspin!
      const spinFrac = THREE.MathUtils.clamp(Math.abs(this.tailspinVel) / 4.0, 0.35, 1.0);
      const targetTailPitch = 0.24 * spinFrac;
      this.boardPitch += (targetTailPitch - this.boardPitch) * Math.min(1, dt * 16);
    } else if (this.kickturnTimer <= 0 && this.footjamWhipTimer <= 0) {
      this.manualPitch *= Math.exp(-14 * dt);
      this.manualPitchVel *= Math.exp(-14 * dt);
      // Combine natural wheelbase terrain pitch + 2-stage hop preload lever pitch!
      const targetGroundPitch = this.wheelSlopePitch * 0.65 + this.preloadPitch;
      this.boardPitch += (targetGroundPitch - this.boardPitch) * Math.min(1, dt * 15);
    }

    // Smoothly reset board & BMX trick angles on ground
    this.boardRoll *= Math.exp(-16 * dt);
    this.boardYaw *= Math.exp(-16 * dt);
    this.grabAmt *= Math.exp(-14 * dt);
    this.grabType = '';
    this.bmxBarSpin *= Math.exp(-16 * dt);
    if (this.footjamWhipTimer <= 0) this.bmxTailwhip *= Math.exp(-16 * dt);
    this.bmxCrankflip *= Math.exp(-16 * dt);
    this.bmxTabletop *= Math.exp(-14 * dt);
    this.bmxInvert *= Math.exp(-14 * dt);
    this._stepBmxXUp(dt, input, true);
    this.bmxNoHander *= Math.exp(-14 * dt);
    this.bmxOneHander *= Math.exp(-14 * dt);
    this.bmxTurndown *= Math.exp(-14 * dt);
    this.bmxSuperman *= Math.exp(-14 * dt);
    this.bmxToboggan *= Math.exp(-14 * dt);
    this.bmxNoFooter *= Math.exp(-14 * dt);
    this.bmxOneFooter *= Math.exp(-14 * dt);
    this.skateAirYaw *= Math.exp(-14 * dt);
    this.skateAirPitch *= Math.exp(-14 * dt);
    this.skateAirRoll *= Math.exp(-14 * dt);
    this.bmxFlipPitch *= Math.exp(-14 * dt);
    this.airStickPitch *= Math.exp(-14 * dt);
    this.airStickYaw *= Math.exp(-14 * dt);
  }

  _launchVertAir(n, collider, minY) {
    // RB / R1 held at coping -> lock cleanly into Coping Stall or Coping Grind!
    if (this._tryCopingStallOrGrind(n, collider)) {
      return;
    }

    const spd3D = this.vel.length();
    this.launchNormal.copy(n);
    this._captureQuarterAirBank(n);
    this.activeTransfer = null;
    this.state = 'AIR';
    this.airTime = 0;
    this.manualType = '';
    this.tuckApplied = false;
    this._captureCarveAngularMomentum(this.isBike ? 1.0 : 0.45);
    this.airFlipVel = 0;
    this.pos.y = Math.max(this.pos.y, minY);

    // Pure momentum launch off coping lip (ZERO artificial automatic hop/boost -- want extra height? Pop!)
    const approachDir = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    if (this.isFakie) approachDir.negate();
    const transferTarget = collider.findSpineOrHipTransfer(this.pos, approachDir, n, this.lastSteerInput);

    if (transferTarget && this.vel.y > 2.8) {
      // Preserve true upward momentum into spine/hip transfer without adding any fake hop kick
      const trueVy = Math.min(11.0, Math.max(2.8, this.vel.y));
      this._engageBallisticTransfer(transferTarget, trueVy);
      this.addComboTrick(transferTarget.kind);
    } else {
      // Pure Vert / Quarterpipe Air: keep EXACT real upward velocity (ZERO +1.4 m/s free hop!)
      this.vel.y = Math.min(13.2, Math.max(0, this.vel.y));
      const hLen = Math.hypot(n.x, n.z);
      const nx = hLen > 1e-4 ? n.x / hLen : 0;
      const nz = hLen > 1e-4 ? n.z / hLen : 0;
      this.pos.x += nx * 0.10;
      this.pos.z += nz * 0.10;
      const pullIn = Math.max(0.20, Math.min(0.85, spd3D * 0.06));
      this.vel.x = this.vel.x * 0.14 + nx * pullIn;
      this.vel.z = this.vel.z * 0.14 + nz * pullIn;
      if (this.vel.y > 3.6) {
        this.addComboTrick(n.y < 0.30 ? 'VERT AIR' : 'QUARTER AIR');
      }
    }
  }

  _finishLanding(hitPoint, hitNormal, matType) {
    const impact = Math.abs(this.vel.y) / 9.0;
    this.pos.copy(hitPoint);
    this.groundNormal.copy(hitNormal);
    this.matType = matType;

    // Award spin & BMX flip banner
    const deg = THREE.MathUtils.radToDeg(this.airSpinAccum);
    if (deg >= 660) this.addComboTrick('720 SPIN');
    else if (deg >= 490) this.addComboTrick('540 SPIN');
    else if (deg >= 300) this.addComboTrick('360 SPIN');
    else if (deg >= 135) this.addComboTrick('180 SPIN');

    if (this.isBike) {
      const flipDeg = THREE.MathUtils.radToDeg(this.bmxFlipAccum);
      if (flipDeg >= 270) this.addComboTrick('BACKFLIP');
      else if (flipDeg <= -270) this.addComboTrick('FRONTFLIP');
    }

    // Project 3D velocity smoothly onto landing slope / 90 deg vert wall (100% momentum preserved on vert re-entry!)
    const vn = this.vel.dot(hitNormal);
    if (vn < 0) this.vel.addScaledVector(hitNormal, -vn);

    // Compute clean 3D surface-tangent rideFwd matching rider yaw (or downhill fall-line on steep vert re-entry!)
    _tmpV.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    _tmpV.addScaledVector(hitNormal, -_tmpV.dot(hitNormal));
    if (hitNormal.y < 0.55 && this.vel.lengthSq() > 1.0) {
      // Steep vert / quarter re-entry: align rideFwd directly along downhill velocity (or opposite if landing fakie)
      const velDir = this.vel.clone().normalize();
      const horizLook = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      const facingDown = horizLook.x * hitNormal.x + horizLook.z * hitNormal.z;
      if (facingDown < -0.35) {
        // Landed facing UP the vert wall (didn't spin 180) -> smooth Freecoaster Fakie re-entry!
        this.rideFwd.copy(velDir).negate();
        this.isFakie = true;
        this.showBanner('FAKIE');
      } else {
        this.rideFwd.copy(velDir);
        this.isFakie = false;
      }
    } else {
      if (_tmpV.lengthSq() > 1e-5) this.rideFwd.copy(_tmpV).normalize();
      else this.rideFwd.set(0, -1, 0);
      const landAlong = this.vel.dot(this.rideFwd);
      const landSpd = this.vel.length();
      // Detect landing heading misalignment relative to velocity -> Fakie (>125 deg) or realistic Revert/Scrub (18..62 deg)!
      if (landAlong < -0.5) {
        this.isFakie = true;
        this.revertSlip = 0;
        this.showBanner('FAKIE');
      } else if (landSpd > 2.2 && hitNormal.y > 0.72) {
        const velDir = this.vel.clone().normalize();
        const cosMis = THREE.MathUtils.clamp(velDir.dot(this.rideFwd), -1, 1);
        const misAng = Math.acos(cosMis);
        if (misAng > 0.30 && misAng < 1.12) {
          // Sideways landing -> realistic urethane revert / BMX tire scrub (keeps lateral velocity briefly & scrubs cleanly into line!)
          const crossY = this.rideFwd.z * velDir.x - this.rideFwd.x * velDir.z;
          this.revertSlip = Math.sign(crossY || 1) * misAng;
          this.slipAngle = THREE.MathUtils.clamp(this.revertSlip * 0.75, -0.70, 0.70);
        } else {
          this.revertSlip = 0;
        }
      } else if (landSpd > 1.4 && hitNormal.y < 0.94) {
        const velDir = this.vel.clone().normalize();
        if (velDir.dot(this.rideFwd) > 0.35) {
          this.rideFwd.lerp(velDir, 0.65).normalize();
        }
      }
    }
    if (Math.hypot(this.rideFwd.x, this.rideFwd.z) > 0.22) {
      this.yaw = Math.atan2(this.rideFwd.x, this.rideFwd.z);
    }

    const landSpinVel = this.airYawVel;
    const landPitch = this.boardPitch;
    this.airYawVel = 0;
    this.airAngularMomentum = 0;
    this.airSpinInertia = 1.0;
    this.airFlipVel = 0;
    this.centripetalG = 0;
    this.launchNormal.set(0, 1, 0);
    this.activeTransfer = null;
    this.wallride = null;
    this.wallrideCandidate = null;

    // Land directly into Manual / Nose Manual if holding manual stick in half-zone at touchdown!
    const inp = this.lastInput;
    const landHSpd = Math.hypot(this.vel.x, this.vel.z);
    let wantLandManual = false;
    let wantLandNose = false;
    if (hitNormal.y > 0.78 && landHSpd > 0.5 && inp) {
      if (this.mode === 'SKATE' && inp.hasGamepad) {
        const by = this.footStickBack.y;
        const bx = this.footStickBack.x;
        const fy = this.footStickFront.y;
        const fx = this.footStickFront.x;
        wantLandManual = inp.manual || (by < -0.18 && by > -0.62 && Math.abs(bx) < 0.45);
        wantLandNose = !wantLandManual && (fy > 0.18 && fy < 0.62 && Math.abs(fx) < 0.45);
      } else {
        const landNoBtns = !inp.l1 && !inp.r1 && !inp.l2 && !inp.r2;
        wantLandManual = landNoBtns && (inp.manual || (inp.flickY < -0.16 && inp.flickY > -0.78 && Math.abs(inp.flickX) < 0.48));
        wantLandNose = landNoBtns && (inp.flickY > 0.16 && inp.flickY < 0.78 && Math.abs(inp.flickX) < 0.48);
      }
    }
    // BMX Rear-Wheel Tailspin: landing on rear wheel (manual OR nose-up pitch OR pulling RS slightly back) while spinning continues pivoting smoothly on the rear tire!
    const landedRearWithSpin = this.isBike && hitNormal.y > 0.72 && Math.abs(landSpinVel) > 1.8 && (wantLandManual || landPitch > 0.04 || (inp && inp.flickY < -0.12));
    this.tailspinTimer = 0;
    this.tailspinVel = 0;
    this.tailspinAccum = 0;
    this.tailspinAnnounced = false;
    if (wantLandManual) {
      this.state = 'MANUAL';
      this.manualType = 'MANUAL';
      this.manualPitch = 0.24;
      this.manualPitchVel = 0;
      this.boardPitch = 0.24;
      this.manualPivotVel = Math.abs(landSpinVel) > 1.4 ? THREE.MathUtils.clamp(landSpinVel * 0.78, -9.0, 9.0) : 0;
      this.addComboTrick('MANUAL');
    } else if (wantLandNose) {
      this.state = 'MANUAL';
      this.manualType = 'NOSE MANUAL';
      this.manualPitch = -0.24;
      this.manualPitchVel = 0;
      this.boardPitch = -0.24;
      this.manualPivotVel = Math.abs(landSpinVel) > 1.4 ? THREE.MathUtils.clamp(landSpinVel * 0.78, -9.0, 9.0) : 0;
      this.addComboTrick('NOSE MANUAL');
    } else if (landedRearWithSpin) {
      this.state = 'GROUND';
      this.tailspinVel = THREE.MathUtils.clamp(landSpinVel * 0.78, -9.2, 9.2);
      this.tailspinTimer = 0.48;
      this.boardPitch = Math.max(0.22, landPitch);
    } else {
      this.state = 'GROUND';
      this.boardPitch = 0;
    }

    // Physics-based Whip Landing Continuity:
    // If the front wheel touches ground while the rear triangle is STILL mid-whip (> ~31 deg from catch),
    // DO NOT abort/snap the whip back to 0! Transition physically into a front-wheel Footjam pivot so
    // the swinging rear frame conserves its live angle & angular momentum until the pedals catch cleanly!
    let continueWhipOnGround = false;
    if (this.isBike && this.whipActive && hitNormal.y > 0.72) {
      const dir = this.whipDir || (this.whipOmega >= 0 ? 1 : -1);
      const targetAngle = dir * (this.whipTargetRevs || 1) * Math.PI * 2;
      const absRem = Math.abs(targetAngle - (this.bmxTailwhip || 0));
      if (absRem > 0.55) {
        continueWhipOnGround = true;
        this.state = 'GROUND';
        this.manualType = '';
        this.tailspinTimer = 0;
        this.tailspinVel = 0;
        this.whipMode = 'FOOTJAM';
        this.footjamWhipTimer = 1.0;
        this.footjamWhipDir = dir;
        this.footjamFromNose = true;
        this.footjamStartPitch = Math.min(-0.34, landPitch || -0.34);
        this.footjamEntrySpd = Math.max(2.2, landHSpd);
        this.boardPitch = this.footjamStartPitch;
      }
    }

    this.landImpulse = Math.min(12.0, Math.abs(this.vel.y) * 0.45 + impact * 5.8);
    this.landCompress = Math.min(1.0, 0.32 + impact * 0.62);
    this.tuckAmt = 0;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.grabAmt = 0;
    this.grabType = '';
    this.bmxBarSpin = 0;
    if (!continueWhipOnGround) {
      this._resetWhipPhysics();
    }
    this.bmxCrankflip = 0;
    this.bmxTargetCrankflip = 0;
    this.bmxTabletop = 0;
    this.bmxInvert = 0;
    // Allow landing straight into X-Up Ride when holding the X-Up bumper/key!
    const keepXUpRide = this.isBike && this.bmxXUpActive && Math.abs(this.bmxXUpAngle) > 1.65 && inp && !inp.brake && (
      (this.bmxXUpBumper === 'R1' && inp.r1 && !inp.l1)
      || (this.bmxXUpBumper === 'L1' && inp.l1 && !inp.r1)
      || (this.bmxXUpBumper === 'KB_CW' && inp.airPose === 'XUP')
      || (this.bmxXUpBumper === 'KB_CCW' && inp.airPose === 'XUP_CCW')
    );
    if (keepXUpRide) {
      this.bmxXUpOnGround = true;
      this.bmxXUpTweak = 0;
    } else {
      this.bmxXUpActive = false;
      this.bmxXUpOnGround = false;
      this.bmxXUpTweak = 0;
    }
    this.bmxNoHander = 0;
    this.bmxOneHander = 0;
    this.bmxTurndown = 0;
    this.bmxSuperman = 0;
    this.bmxToboggan = 0;
    this.bmxNoFooter = 0;
    this.bmxOneFooter = 0;
    this.skateAirYaw = 0;
    this.skateAirPitch = 0;
    this.skateAirRoll = 0;
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.airStickPitch = 0;
    this.airStickYaw = 0;
    this.airQuarterRoll = 0;
    if (this.audio) this.audio.playLand(impact);
  }

  _stepAir(dt, input, collider) {
    this.airTime += dt;
    this.coyoteTime = Math.max(0, this.coyoteTime - dt);
    this.pushTimer = 0;
    this.pushPhase = 0;
    this.bodyPumpPos *= Math.exp(-8 * dt);
    this.bodyPumpVel = 0;
    this.hopPumpTimer = 0;
    this.hopPumpBonus = 0;

    // Gravity
    this.vel.y -= GRAVITY * dt;

    // Real 3D Air Spin Angular Momentum Conservation (omega = L / I(t)):
    //   - BMX: Pre-carving shortly before takeoff loads ground torque into conserved angular momentum L.
    //     Pulling LS in spin direction + tucking shrinks body inertia I(t) (pirouette effect -> clean 360 on flat!).
    //     Jumping dead-straight (L ~ 0) only allows limited mid-air shoulder counter-rotation (~160-185 deg, no free 360!).
    //     Releasing LS opens the body (I rises) and spots the landing cleanly!
    const r3SpinBoost = input.r3 ? 1.10 : 1.0;
    const tuckSpinMult = (1.0 + this.tuckAmt * 0.24 + (this.crouchAmt || 0) * 0.12) * r3SpinBoost;
    if (this.isBike) {
      const steerCmd = Math.abs(input.steer) > 0.06 ? -input.steer : 0; // + = CCW/Left, - = CW/Right
      const hasL = Math.abs(this.airAngularMomentum) > 0.30;
      const aligned = hasL && steerCmd !== 0 && Math.sign(steerCmd) === Math.sign(this.airAngularMomentum);
      const opposing = hasL && steerCmd !== 0 && Math.sign(steerCmd) !== Math.sign(this.airAngularMomentum);

      // Dynamic rotational inertia I(t): tucking & looking over shoulder shrinks I -> faster spin from conserved L!
      let targetI = 1.0;
      if (aligned) {
        targetI = THREE.MathUtils.lerp(0.92, 0.50, Math.abs(steerCmd));
        targetI /= (1.0 + this.tuckAmt * 0.20 + (this.crouchAmt || 0) * 0.08) * r3SpinBoost;
      } else if (steerCmd === 0) {
        targetI = 1.65; // Open up arms & legs to slow spin and spot the landing!
      }
      this.airSpinInertia += (targetI - this.airSpinInertia) * Math.min(1, dt * 18.0);

      // Angular momentum conservation (minimal air drag while spinning with L; active damping when spotting/countering)
      if (aligned) {
        this.airAngularMomentum *= Math.exp(-0.18 * dt);
      } else if (opposing) {
        this.airAngularMomentum *= Math.exp(-9.5 * dt);
      } else {
        this.airAngularMomentum *= Math.exp(-5.2 * dt);
      }

      const omegaMomentum = this.airAngularMomentum / Math.max(0.36, this.airSpinInertia);
      // Limited mid-air shoulder torque when L ~ 0 (~165-185 deg straight hop, blends smoothly down when L dominates)
      const shoulderScale = aligned
        ? THREE.MathUtils.clamp(1.0 - Math.abs(this.airAngularMomentum) / 5.5, 0.10, 1.0)
        : 1.0;
      const omegaShoulder = steerCmd * 5.8 * tuckSpinMult * shoulderScale;
      const targetAirYawVel = THREE.MathUtils.clamp(omegaMomentum + omegaShoulder, -17.5, 17.5);
      const yawResp = steerCmd !== 0 ? 22.0 : 14.0;
      this.airYawVel += (targetAirYawVel - this.airYawVel) * Math.min(1, dt * yawResp);
    } else {
      const targetAirYawVel = Math.abs(input.steer) > 0.06 ? -input.steer * 5.6 * tuckSpinMult : 0;
      const yawResp = Math.abs(input.steer) > 0.06 ? 16.5 : 10.5;
      this.airYawVel += (targetAirYawVel - this.airYawVel) * Math.min(1, dt * yawResp);
    }
    const dYaw = this.airYawVel * dt;
    this.yaw += dYaw;
    this.airSpinAccum += Math.abs(dYaw);

    this.centripetalG *= Math.exp(-10 * dt);
    this.wheelSlopePitch *= Math.exp(-10 * dt);
    this.wheelSagY *= Math.exp(-12 * dt);
    this.slipAngle *= Math.exp(-10 * dt);
    this.preloadPitch *= Math.exp(-14 * dt);

    // Smoothly decay ground single-track roll in air, while KEEPING quarterpipe sideways bank (airQuarterRoll) alive!
    this.rollAngle *= Math.exp(-5 * dt);
    this.rollVel *= Math.exp(-8 * dt);
    if (this.launchNormal.y < 0.88 && Math.abs(this.airQuarterRoll) < 0.06 && Math.abs(input.steer || 0) > 0.14) {
      // Turning mid-air in a straight-launched quarterpipe air smoothly banks the bike sideways into the turn!
      const tgtBank = Math.sign(input.steer) * THREE.MathUtils.clamp(0.32 + (0.90 - this.launchNormal.y) * 0.45, 0.32, 0.66);
      this.airQuarterRoll += (tgtBank - this.airQuarterRoll) * Math.min(1, dt * 7.5);
    }

    // TUCK (L2 + R2 + RS Up): boosts Bunnyhop height (~70 cm -> ~115 cm) AND pulls bike +22 cm higher under rider throughout air!
    if (this.isBike) {
      const wantTuck = Boolean(input.l2 && input.r2 && !input.l1 && !input.r1 && input.flickY > 0.38);
      if (wantTuck && !this.tuckApplied && this.airTime < 0.28 && this.vel.y > 0.3) {
        this.tuckApplied = true;
        // Add velocity delta so peak height lifts noticeably (~1.15 m instead of 0.70 m!)
        const boost = Math.max(0.55, HOP_TUCK_VY - this.vel.y);
        this.vel.y += Math.min(HOP_TUCK_VY - HOP_STD_VY + 0.35, boost);
        this.addComboTrick('TUCK BUNNYHOP');
      }
      this.tuckAmt = THREE.MathUtils.clamp(this.tuckAmt + (wantTuck ? 1 : -1) * dt * 11, 0, 1);

      // Smooth Ballistic Spine / Hip / Transition Transfer Guidance:
      // Uses locked launch transfer target (or discovers one mid-air!) to gently steer the parabola,
      // align heading along the landing fall-line, and nose-in smoothly onto the transition curve!
      let tf = this.activeTransfer;
      if (!tf && this.vel.y < 2.2 && this.airTime > 0.10) {
        tf = collider.findTransferLanding(this.pos, this.vel, this.yaw);
      }
      if (tf) {
        const dy = Math.max(0.08, this.pos.y - tf.y);
        const disc = Math.max(0.05, this.vel.y * this.vel.y + 2 * GRAVITY * dy);
        const tRem = Math.max(0.10, Math.min(1.4, (this.vel.y + Math.sqrt(disc)) / GRAVITY));
        const desiredVx = (tf.x - this.pos.x) / tRem;
        const desiredVz = (tf.z - this.pos.z) / tRem;
        const errVx = desiredVx - this.vel.x;
        const errVz = desiredVz - this.vel.z;
        const errLen = Math.hypot(errVx, errVz);
        // Smooth, realistic parabolic correction (stronger for locked Spine/Hip transfers, subtle for free jumps)
        const maxAccel = this.activeTransfer ? 6.5 : 3.2;
        const maxErr = this.activeTransfer ? 6.5 : 4.2;
        if (errLen > 0.10 && errLen < maxErr) {
          const accel = Math.min(maxAccel, errLen * 3.4);
          this.vel.x += (errVx / errLen) * accel * dt;
          this.vel.z += (errVz / errLen) * accel * dt;
        }

        // Smoothly align bike yaw toward landing transition fall-line unless player is manually spinning!
        if (Math.abs(input.steer) < 0.16 && !this.isFakie) {
          const yawErr = Math.atan2(Math.sin(tf.downYaw - this.yaw), Math.cos(tf.downYaw - this.yaw));
          if (Math.abs(yawErr) < 1.65) {
            const alignRate = this.activeTransfer ? 5.2 : 2.6;
            this.yaw += yawErr * Math.min(1, dt * alignRate);
          }
        }

        // Butter nose-in landing pitch matching the landing transition slope during descent!
        if (this.vel.y < 1.0 && dy < 2.8 && this.trickCaught && Math.abs(this.bmxFlipPitch) < 0.25 && this.bmxTurndown < 0.1) {
          const slopePitch = -Math.min(0.42, Math.acos(THREE.MathUtils.clamp(tf.normal.y, 0.20, 1)) * 0.52);
          this.boardPitch += (slopePitch - this.boardPitch) * Math.min(1, dt * 6.5);
        }
      }
    }

    // Grabs (Skate: Indy/Melon) OR STRICTLY Button-Gated BMX Streets Air Tricks:
    //   ZERO tricks without R1/L1/R2/L2! Pure RS Up/Down tilts bike gently ~+-20 deg!
    if (this.isBike) {
      const rx = input.flickX;
      const ry = input.flickY;
      const l1 = Boolean(input.l1);
      const r1 = Boolean(input.r1);
      const l2 = Boolean(input.l2);
      const r2 = Boolean(input.r2);
      const anyHand = l1 || r1;
      const anyFoot = l2 || r2;

      // Pure RS with NO triggers & NO bumpers -> gentle +-20 deg pitch (RS Up/Down) & stylish +-45 deg bike tweak/yaw (RS Left/Right)!
      const targetAirTilt = (!anyHand && !anyFoot) ? (-ry * 0.35) : 0;
      const targetAirYaw = (!anyHand && !anyFoot) ? (-rx * (Math.PI * 0.25)) : 0;
      this.airStickPitch += (targetAirTilt - this.airStickPitch) * Math.min(1, dt * 11);
      this.airStickYaw += (targetAirYaw - this.airStickYaw) * Math.min(1, dt * 11);

      // Hands stirring bars during an active Tailwhip/Footjam Hop-Out OR locked into X-Up physically cannot trigger conflicting grabs!
      const canPose = !this.whipActive && !this.bmxXUpActive;

      // 1. NO HANDER: L1 + R1 + RS Up (or Keyboard 6)
      const wantNoHander = canPose && ((l1 && r1 && ry > 0.48 && Math.abs(rx) < 0.45) || input.airPose === 'NO_HANDER');
      this.bmxNoHander = THREE.MathUtils.clamp(this.bmxNoHander + (wantNoHander ? 1 : -1) * dt * 10, 0, 1);
      if (this.bmxNoHander > 0.65) this.addComboTrick('NO HANDER');

      // 2. INVERT: R1 + L1 + RS Left (or mirrored RS Right for Oppo Invert!)
      const wantInvertL = canPose && l1 && r1 && rx < -0.45 && Math.abs(ry) < 0.42;
      const wantInvertR = canPose && l1 && r1 && rx > 0.45 && Math.abs(ry) < 0.42;
      if (wantInvertL) this.bmxInvertDir = 1;
      else if (wantInvertR) this.bmxInvertDir = -1;
      const wantInvert = wantInvertL || wantInvertR || (canPose && input.airPose === 'INVERT');
      this.bmxInvert = THREE.MathUtils.clamp(this.bmxInvert + (wantInvert ? 1 : -1) * dt * 9.5, 0, 1);
      if (this.bmxInvert > 0.65) this.addComboTrick(this.bmxInvertDir > 0 ? 'INVERT' : 'OPPO INVERT');

      // 3. TURNDOWN: R1 + L1 + RS Down-Right (or mirrored Down-Left!)
      const wantTdR = canPose && l1 && r1 && rx > 0.34 && ry < -0.34;
      const wantTdL = canPose && l1 && r1 && rx < -0.34 && ry < -0.34;
      if (wantTdR) this.bmxTurndownDir = 1;
      else if (wantTdL) this.bmxTurndownDir = -1;
      const wantTurndown = wantTdR || wantTdL || (canPose && input.airPose === 'TURNDOWN');
      this.bmxTurndown = THREE.MathUtils.clamp(this.bmxTurndown + (wantTurndown ? 1 : -1) * dt * 9.5, 0, 1);
      if (this.bmxTurndown > 0.65) this.addComboTrick('TURNDOWN');

      // 4. SUPERMAN: L1 + L2 + R2 + RS Up (or Keyboard 5) -- keeps L2 + R2 + RS Up 100% dedicated to TUCK!
      const wantSuperman = canPose && ((l1 && l2 && r2 && ry > 0.48) || input.airPose === 'SUPERMAN');
      this.bmxSuperman = THREE.MathUtils.clamp(this.bmxSuperman + (wantSuperman ? 1 : -1) * dt * 8.5, 0, 1);
      if (this.bmxSuperman > 0.65) this.addComboTrick('SUPERMAN');

      // 5. NO FOOTER: (L1 or R1) + L2 + R2 + RS Down (or Keyboard 9) -- both feet wide off pedals!
      const wantNoFooter = canPose && ((anyHand && l2 && r2 && ry < -0.42) || input.airPose === 'NO_FOOTER');
      this.bmxNoFooter = THREE.MathUtils.clamp(this.bmxNoFooter + (wantNoFooter ? 1 : -1) * dt * 10, 0, 1);
      if (this.bmxNoFooter > 0.65) this.addComboTrick('NO FOOTER');

      // 5b. ONE FOOTER (Left Foot = L2 + RS, Right Foot = R2 + RS, or Keyboard U):
      //     Can be combined simultaneously with One-Hander or Toboggan for authentic BMX combos!
      const rsMag = Math.hypot(rx, ry);
      const wantOneFootL = canPose && l2 && !r2 && rsMag > 0.40;
      const wantOneFootR = canPose && r2 && !l2 && rsMag > 0.40;
      const wantOneFooter = wantOneFootL || wantOneFootR || (canPose && input.airPose === 'ONE_FOOTER');
      if (wantOneFootL) this.bmxOneFooterSide = -1;
      else if (wantOneFootR || input.airPose === 'ONE_FOOTER') this.bmxOneFooterSide = 1;
      if (wantOneFooter) {
        const tgtDx = rsMag > 0.25 ? rx : (this.bmxOneFooterSide * 0.7);
        const tgtDy = rsMag > 0.25 ? ry : -0.35;
        this.bmxOneFooterDirX += (tgtDx - this.bmxOneFooterDirX) * Math.min(1, dt * 14);
        this.bmxOneFooterDirY += (tgtDy - this.bmxOneFooterDirY) * Math.min(1, dt * 14);
      }
      this.bmxOneFooter = THREE.MathUtils.clamp(this.bmxOneFooter + (wantOneFooter ? 1 : -1) * dt * 11, 0, 1);
      if (this.bmxOneFooter > 0.65) this.addComboTrick(this.bmxOneFooterSide > 0 ? 'ONE FOOTER' : 'LEFT ONE FOOTER');

      // 6. ONE HANDER (R1 + RS Straight Up = Right Hand off, L1 + RS Straight Up = Left Hand off, or Keyboard 0):
      //    Matches L1+R1+RS Up = No Hander! Works seamlessly alongside One-Footer!
      const wantOneHandR = canPose && r1 && !l1 && ry > 0.48 && Math.abs(rx) < 0.40;
      const wantOneHandL = canPose && l1 && !r1 && ry > 0.48 && Math.abs(rx) < 0.40;
      const wantOneHander = wantOneHandR || wantOneHandL || (canPose && input.airPose === 'ONE_HANDER');
      if (wantOneHandR || input.airPose === 'ONE_HANDER') this.bmxOneHanderSide = 1;
      else if (wantOneHandL) this.bmxOneHanderSide = -1;
      this.bmxOneHander = THREE.MathUtils.clamp(this.bmxOneHander + (wantOneHander ? 1 : -1) * dt * 11, 0, 1);
      if (this.bmxOneHander > 0.65) this.addComboTrick(this.bmxOneHanderSide > 0 ? 'ONE HANDER' : 'LEFT ONE HANDER');

      // 6b. TOBOGGAN (R1/L1 + RS Up-Left or Up-Right, or Keyboard 8):
      //     Right hand (R1) or Left hand (L1) grabs seat while other hand turns bars +-90 deg & dips nose steep!
      const wantTbgR = canPose && r1 && !l1 && ry > 0.30 && Math.abs(rx) > 0.34;
      const wantTbgL = canPose && l1 && !r1 && ry > 0.30 && Math.abs(rx) > 0.34;
      const wantToboggan = wantTbgR || wantTbgL || (canPose && input.airPose === 'TOBOGGAN');
      if (wantTbgR || input.airPose === 'TOBOGGAN') this.bmxTobogganDir = 1;
      else if (wantTbgL) this.bmxTobogganDir = -1;
      this.bmxToboggan = THREE.MathUtils.clamp(this.bmxToboggan + (wantToboggan ? 1 : -1) * dt * 10, 0, 1);
      if (this.bmxToboggan > 0.65) this.addComboTrick(this.bmxTobogganDir > 0 ? 'TOBOGGAN' : 'OPPO TOBOGGAN');

      // 7. TABLETOP: single bumper (R1 or L1) + RS Left (pure left, never collides with Toboggan!)
      const wantTabletop = canPose && (((l1 !== r1) && !anyFoot && rx < -0.50 && Math.abs(ry) < 0.40) || input.airPose === 'TABLETOP');
      this.bmxTabletop = THREE.MathUtils.clamp(this.bmxTabletop + (wantTabletop ? 1 : -1) * dt * 9, 0, 1);
      if (this.bmxTabletop > 0.65) this.addComboTrick('TABLETOP');

      // 8. X-UP (CW via R1 + RS Right, CCW via L1 + RS Right; move RS to tweak 180 deg -> 250 deg; hold to land in X-Up Ride!)
      this._stepBmxXUp(dt, input, false);

      // 9. BACKFLIP / FRONTFLIP with real rotational inertia & crisp upright spotting on release!
      const flipInput = input.pitch || 0;
      if (Math.abs(flipInput) > 0.52 && this.airTime > 0.08) {
        const targetFlipVel = -flipInput * 6.5 * tuckSpinMult;
        this.airFlipVel += (targetFlipVel - this.airFlipVel) * Math.min(1, dt * 15.0);
        const dFlip = this.airFlipVel * dt;
        this.bmxFlipPitch += dFlip;
        this.bmxFlipAccum += dFlip;
      } else {
        this.airFlipVel *= Math.exp(-10 * dt);
        const nearest = Math.round(this.bmxFlipPitch / (Math.PI * 2)) * (Math.PI * 2);
        this.bmxFlipPitch += (nearest - this.bmxFlipPitch) * Math.min(1, dt * 8.5);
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

    // Advance board flip / shuvit OR BMX Tailwhip / Barspin animation (HOLD for Double/Triple/Quad Whips & Barspins!)
    if (!this.trickCaught) {
      this.trickTimer += dt;
      if (this.isBike) {
        const stillHeld = this._isHoldingBmxSpin(this.bmxSpinHoldKind, input);
        // Physics-driven Air Tailwhip (foot kick at rear + circular bar motion around headtube!)
        if (this.whipActive && this.whipMode === 'AIR') {
          const holdFootjamAir = Boolean(this.whipFromFootjam && input.brake && (this.whipDir > 0 ? input.r1 : input.l1));
          const holdWhip = holdFootjamAir || (stillHeld && (this.bmxSpinHoldKind === 'TAILWHIP_CW' || this.bmxSpinHoldKind === 'TAILWHIP_CCW'));
          this._stepWhipPhysics(dt, holdWhip);
        }
        // Smooth, continuous Barspin rotation (snappy 23.5 rad/s throw -> ~0.27s per 360, zero jump on hold/release!)
        let barSpinActiveNow = Math.abs(this.bmxTargetBarSpin) > 0.01;
        if (barSpinActiveNow) {
          const barDir = Math.sign(this.bmxTargetBarSpin);
          const remBar = Math.abs(this.bmxTargetBarSpin - this.bmxBarSpin);
          const holdingBar = stillHeld && (this.bmxSpinHoldKind === 'BARSPIN_CW' || this.bmxSpinHoldKind === 'BARSPIN_CCW');
          if (holdingBar && this.bmxSpinCount < 5 && remBar < 1.15) {
            this.bmxSpinCount++;
            const labels = ['', '', 'DOUBLE', 'TRIPLE', 'QUAD', 'QUINT'];
            const prefix = labels[this.bmxSpinCount] || `${this.bmxSpinCount}X`;
            this.bmxTargetBarSpin += barDir * Math.PI * 2;
            this.trickDuration = Math.max(this.trickDuration, this.trickTimer + 0.28);
            this.addComboTrick(`${prefix} BARSPIN`);
          }
          const newRem = Math.abs(this.bmxTargetBarSpin - this.bmxBarSpin);
          const spinSpeed = holdingBar ? 24.0 : THREE.MathUtils.clamp(newRem * 10.5 + 8.5, 8.5, 25.5);
          const stepBar = Math.min(newRem, spinSpeed * dt);
          this.bmxBarSpin += barDir * stepBar;
          if (newRem - stepBar < 0.03) {
            this.bmxBarSpin = 0;
            this.bmxTargetBarSpin = 0;
            barSpinActiveNow = false;
            if (this.audio) this.audio.playCatch();
          }
        }
        // Seamless multi-spin extension for Crankflips when player keeps holding input
        if (!this.whipActive && !barSpinActiveNow && stillHeld && this.bmxSpinCount < 5 && this.trickTimer >= this.trickDuration * 0.86) {
          if (this.bmxSpinHoldKind === 'CRANKFLIP') {
            this.bmxSpinCount++;
            const labels = ['', '', 'DOUBLE', 'TRIPLE', 'QUAD', 'QUINT'];
            const prefix = labels[this.bmxSpinCount] || `${this.bmxSpinCount}X`;
            this.bmxTargetCrankflip -= Math.PI * 2;
            this.trickDuration += 0.30;
            this.addComboTrick(`${prefix} CRANKFLIP`);
          }
        }
        const t = Math.min(1, this.trickTimer / this.trickDuration);
        const ease = stillHeld ? t : (1 - Math.pow(1 - t, 2.0));
        this.bmxHopPhase = Math.min(1, t);
        this.bmxCrankflip = this.bmxTargetCrankflip * ease;
        if (this.whipActive && this.whipMode === 'AIR' && this.whipFromFootjam) {
          // Smooth physical pitch transition from Footjam endo into air tailwhip (no abrupt 1-frame snap!)
          const targetWhipPitch = (this.whipCatching ? -0.02 : -0.14) + this.airStickPitch;
          this.boardPitch += (targetWhipPitch - this.boardPitch) * Math.min(1, dt * 9.5);
        } else if (this.bmxIsNollie) {
          this.boardPitch = -Math.sin(Math.min(1, t * 1.25) * Math.PI) * 0.34 + this.airStickPitch;
        } else {
          const pull = t < 0.38 ? Math.sin((t / 0.38) * Math.PI * 0.5) : Math.cos(((t - 0.38) / 0.62) * Math.PI * 0.5);
          const vertScale = this.launchNormal.y < 0.80 ? 0.45 : 1.0;
          this.boardPitch = pull * 0.42 * vertScale + this.airStickPitch;
        }
        if (t >= 1 && !this.whipActive && !barSpinActiveNow) {
          const hadCrank = Math.abs(this.bmxTargetCrankflip) > 0;
          this.trickCaught = true;
          this.bmxBarSpin = 0;
          this.bmxTargetBarSpin = 0;
          this.bmxCrankflip = 0;
          this.bmxTargetCrankflip = 0;
          this.bmxSpinHoldKind = '';
          this.bmxSpinCount = 1;
          if (this.audio && hadCrank) {
            this.audio.playCatch();
          }
        }
      } else {
        // Skater XL Continuous Flip & Shuvit Holding (HOLD flick stick or keyboard 1/2/3/4 for Double / Triple / Quad Flips & 360 Shuvits!)
        const stSign = this.isSwitch ? -1 : 1;
        const flickHoldX = (this.xlIsNollie ? this.footStickBack.x : this.footStickFront.x) * stSign;
        const scoopHoldX = (this.xlIsNollie ? this.footStickFront.x : this.footStickBack.x) * stSign;
        const holdingFlip = (this.skateFlipDir !== 0) && (
          (input.hasGamepad && (this.skateFlipDir > 0 ? flickHoldX < -0.36 : flickHoldX > 0.36)) ||
          (input.holdTrick === 'KICKFLIP' && this.skateFlipDir > 0) ||
          (input.holdTrick === 'HEELFLIP' && this.skateFlipDir < 0) ||
          (input.holdTrick === 'TREFLIP' && this.skateFlipDir > 0)
        );
        const holdingShuv = (this.skateFlipDir === 0 && this.skateShuvSteps !== 0) && (
          (input.hasGamepad && Math.sign(scoopHoldX) === Math.sign(this.skateShuvSteps) && Math.abs(scoopHoldX) > 0.36) ||
          input.holdTrick === 'SHUVIT'
        );

        if (holdingFlip && this.skateFlipCount < 4 && this.trickTimer >= this.trickDuration * 0.82) {
          this.skateFlipCount++;
          this.targetRoll += -this.skateFlipDir * stSign * Math.PI * 2;
          this.trickDuration += 0.32;
          this.trickName = this._nameSkateTrick(this.skateShuvSteps, this.skateFlipDir, this.skateFlipCount, this.xlIsNollie, Boolean(this.isSwitch));
          this.addComboTrick(this.trickName);
        } else if (holdingShuv && Math.abs(this.skateShuvSteps) < 3 && this.trickTimer >= this.trickDuration * 0.82) {
          const sgn = Math.sign(this.skateShuvSteps);
          this.skateShuvSteps += sgn;
          this.targetYaw += sgn * Math.PI * stSign;
          this.trickDuration += 0.30;
          this.trickName = this._nameSkateTrick(this.skateShuvSteps, 0, 1, this.xlIsNollie, Boolean(this.isSwitch));
          this.addComboTrick(this.trickName);
        }

        const t = Math.min(1, this.trickTimer / this.trickDuration);
        const ease = (holdingFlip || holdingShuv) ? t : (1 - Math.pow(1 - t, 2.15));
        const noSpinTrick = Math.abs(this.targetRoll) < 0.05 && Math.abs(this.targetYaw) < 0.05;
        if (noSpinTrick && input.hasGamepad && this.airTime > 0.10) {
          // Skater XL live dual-stick air board angling on straight Ollie/Nollie so you can pre-position board for grinds!
          const fx = this.footStickFront.x || 0;
          const fy = this.footStickFront.y || 0;
          const bx = this.footStickBack.x || 0;
          const by = this.footStickBack.y || 0;
          const tgtYaw = THREE.MathUtils.clamp((bx - fx) * 0.78, -1.42, 1.42);
          const tgtPitch = THREE.MathUtils.clamp((-by * 0.34) + (-fy * 0.34), -0.40, 0.40);
          const tgtRoll = THREE.MathUtils.clamp((fx + bx) * 0.14, -0.24, 0.24);
          this.skateAirYaw += (tgtYaw - this.skateAirYaw) * Math.min(1, dt * 13);
          this.skateAirPitch += (tgtPitch - this.skateAirPitch) * Math.min(1, dt * 13);
          this.skateAirRoll += (tgtRoll - this.skateAirRoll) * Math.min(1, dt * 13);
          this.boardYaw = this.skateAirYaw;
          this.boardRoll = this.skateAirRoll;
          this.boardPitch = Math.sin(Math.min(1, t) * Math.PI) * (this.xlIsNollie ? -0.22 : 0.26) + this.skateAirPitch;
        } else {
          this.boardRoll = this.targetRoll * ease;
          this.boardYaw = this.targetYaw * ease;
          this.boardPitch = Math.sin(Math.min(1, t) * Math.PI) * (this.xlIsNollie ? -0.30 : 0.34);
        }
        if (t >= 1) {
          this.trickCaught = true;
          if (!noSpinTrick) {
            this.boardRoll = 0;
            this.boardYaw = 0;
          }
          this.skateFlipCount = 1;
          if (this.audio && (Math.abs(this.targetRoll) > 0 || Math.abs(this.targetYaw) > 0)) {
            this.audio.playCatch();
          }
        }
      }
    } else {
      if (this.mode === 'SKATE' && input.hasGamepad) {
        // Skater XL dual-stick air board positioning after catch -> angle nose/tail & yaw cleanly into any grind!
        const fx = this.footStickFront.x || 0;
        const fy = this.footStickFront.y || 0;
        const bx = this.footStickBack.x || 0;
        const by = this.footStickBack.y || 0;
        const tgtYaw = THREE.MathUtils.clamp((bx - fx) * 0.78, -1.42, 1.42);
        const tgtPitch = THREE.MathUtils.clamp((-by * 0.34) + (-fy * 0.34), -0.40, 0.40);
        const tgtRoll = THREE.MathUtils.clamp((fx + bx) * 0.14, -0.24, 0.24);
        this.skateAirYaw += (tgtYaw - this.skateAirYaw) * Math.min(1, dt * 14);
        this.skateAirPitch += (tgtPitch - this.skateAirPitch) * Math.min(1, dt * 14);
        this.skateAirRoll += (tgtRoll - this.skateAirRoll) * Math.min(1, dt * 14);
        this.boardYaw += (this.skateAirYaw - this.boardYaw) * Math.min(1, dt * 14);
        this.boardPitch += (this.skateAirPitch - this.boardPitch) * Math.min(1, dt * 14);
        this.boardRoll += (this.skateAirRoll - this.boardRoll) * Math.min(1, dt * 14);
      } else {
        const targetAirPitch = this.isBike ? this.airStickPitch : 0;
        this.boardPitch += (targetAirPitch - this.boardPitch) * Math.min(1, dt * 10);
      }
    }

    // Move in air
    _prevPos.copy(this.pos);
    const prevY = this.pos.y;
    this.pos.addScaledVector(this.vel, dt);

    // Spline Grind / Coping Stall snap check:
    //   - Flatbars, rails & ledges ALWAYS snap when descending onto them
    //   - Quarterpipe COPINGS ONLY snap when holding RB / R1 (otherwise clean Air / Flyout / Transfer!)
    if (this.vel.y < 1.8 && this.grindCooldown <= 0 && this.airTime > 0.09) {
      const gHit = collider.findNearestGrind(this.pos, this.vel, 0.56);
      if (gHit && (gHit.spline.type !== 'coping' || input.r1)) {
        const alongRail = Math.abs(this.vel.x * gHit.spline.dir.x + this.vel.z * gHit.spline.dir.z);
        const isStall = gHit.spline.type === 'coping' && alongRail <= 2.4;
        const dropN = this.launchNormal.y < 0.85
          ? new THREE.Vector3(this.launchNormal.x, 0, this.launchNormal.z).normalize()
          : new THREE.Vector3(-Math.sin(this.yaw), 0, -Math.cos(this.yaw)).normalize();
        this._enterGrind(gHit, input, isStall, dropN);
        return;
      }
    }

    // 1) Automatic Ballistic Wallride Detection (>= 45 deg into wall face, ONLY when landing on wall face & NOT clearing/landing on top!)
    //    Runs BEFORE findVertLanding so jumping onto a wall triggers a true Wallride (while re-entering the SAME vert wall uses findVertLanding!)
    this.wallrideCandidate = (this.wallrideCooldown <= 0 && this.airTime > 0.04 && collider.findWallrideCandidate)
      ? collider.findWallrideCandidate(this.pos, this.vel, GRAVITY, 2.5)
      : null;
    if (this.wallrideCandidate && this.launchNormal.y < 0.72 && this.wallrideCandidate.normal.dot(this.launchNormal) > 0.85) {
      this.wallrideCandidate = null; // Same vert wall we just aired out of -> handle as clean vert re-entry below
    }
    if (this.wallrideCandidate && this.wallrideCandidate.distPerp <= 0.46 && this.vel.dot(this.wallrideCandidate.normal) <= 0.4) {
      this._enterWallride(this.wallrideCandidate, input);
      return;
    }

    // 2) Vert / Steep Transition Re-Entry Check BEFORE resolveWalls so falling back into 90 deg vert NEVER bounces!
    if (this.vel.y <= 0.8 && this.airTime > 0.08) {
      const vHit = collider.findVertLanding(this.pos, _prevPos, this.vel, this.launchNormal);
      if (vHit) {
        this._finishLanding(vHit.point, vHit.normal, vHit.matType);
        return;
      }
    }

    // Wall collision in air (exempt remembered vert launch wall so high vert airs never clip/bounce off the vert lip!)
    const wallIgnore = this.launchNormal.y < 0.75 ? this.launchNormal : null;
    const wallN = collider.resolveWalls(this.pos, 0.36, false, wallIgnore);
    if (wallN) {
      const vn = this.vel.x * wallN.x + this.vel.z * wallN.z;
      if (vn < 0) {
        this.vel.x -= wallN.x * vn * 1.1;
        this.vel.z -= wallN.z * vn * 1.1;
      }
    }

    // 2) Standard downward ground/bank/deck landing check (sweeps from max(prevY, pos.y) + 0.90)
    if (this.vel.y <= 0.8) {
      const hit = collider.sampleGround(this.pos.x, Math.max(prevY, this.pos.y) + 0.90, this.pos.z, 3.2);
      if (hit && this.pos.y <= hit.y + 0.14) {
        this._finishLanding(new THREE.Vector3(this.pos.x, hit.y, this.pos.z), hit.normal, hit.matType);
      }
    }
  }

  _enterWallride(cand, input) {
    const wn = cand.normal.clone().normalize();
    const hSpd = Math.hypot(this.vel.x, this.vel.z);

    // Build horizontal tangent along the wall face in the rider's approach direction (or steer direction if nearly 90 deg)
    const tanRight = new THREE.Vector3(-wn.z, 0, wn.x);
    if (tanRight.lengthSq() > 1e-6) tanRight.normalize();
    else tanRight.set(1, 0, 0);

    let alongDot = this.vel.x * tanRight.x + this.vel.z * tanRight.z;
    let tanSign = Math.abs(alongDot) > 0.35
      ? Math.sign(alongDot)
      : (Math.abs(input.steer || 0) > 0.12 ? -Math.sign(input.steer) : 1);
    const horizTan = tanRight.clone().multiplyScalar(tanSign);

    // Convert approach speed smoothly into wallride arc (horizontal wall speed + subtle upward carve!)
    const wallAlongSpd = Math.max(Math.abs(alongDot), hSpd * 0.72, 3.6);
    const wallUpSpd = THREE.MathUtils.clamp(this.vel.y * 0.72 + hSpd * 0.26, -1.2, 5.2);

    this.pos.x = cand.point.x + wn.x * 0.02;
    this.pos.z = cand.point.z + wn.z * 0.02;
    this.vel.set(horizTan.x * wallAlongSpd, wallUpSpd, horizTan.z * wallAlongSpd);
    this.groundNormal.copy(wn);
    this.rideFwd.copy(this.vel).normalize();
    this.yaw = Math.atan2(horizTan.x, horizTan.z);
    this.signedSpeed = this.vel.length();

    this.state = 'WALLRIDE';
    this.wallride = {
      normal: wn,
      horizTan,
      timer: 0,
      matType: cand.matType,
    };
    this.wallrideCandidate = null;
    this.manualType = '';
    this.grind = null;
    this.activeTransfer = null;
    this.launchNormal.copy(wn);
    this.airYawVel = 0;
    this.airAngularMomentum = 0;
    this.airSpinInertia = 1.0;
    this.airFlipVel = 0;
    this.tuckAmt = 0;
    this.boardPitch = 0;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.bmxFlipPitch = 0;
    this.airStickPitch = 0;
    this.airStickYaw = 0;
    this._resetWhipPhysics();
    this.trickCaught = true;

    this.addComboTrick('WALLRIDE');
    if (this.audio) this.audio.playLand(0.45);
  }

  _stepWallride(dt, input, collider) {
    const wr = this.wallride;
    if (!wr) { this.state = 'AIR'; return; }
    wr.timer += dt;

    const wn = wr.normal;
    // Reduced wall-friction gravity lets the rider carve a realistic arc along the vertical wall!
    this.vel.y -= GRAVITY * 0.54 * dt;
    // Keep velocity strictly tangent to the wall plane
    const vn = this.vel.dot(wn);
    this.vel.addScaledVector(wn, -vn);
    // Gentle rolling friction along wall
    this.vel.multiplyScalar(Math.exp(-0.28 * dt));

    // Steering on wall lets rider subtly carve higher/lower along the wall arc
    if (Math.abs(input.steer || 0) > 0.12) {
      const steerSign = (wr.horizTan.z * wn.x - wr.horizTan.x * wn.z) >= 0 ? 1 : -1;
      this.vel.y += -input.steer * steerSign * 2.2 * dt;
    }

    this.pos.addScaledVector(this.vel, dt);

    // Continuously verify wall geometry behind both tires
    const probe = collider.sampleAlongNormal(this.pos, wn, 0.85, 0.45);
    if (!probe || Math.abs(probe.normal.y) > 0.35 || probe.normal.dot(wn) < 0.70) {
      // Wall ended horizontally or vertically -> peel off cleanly into AIR!
      this._exitWallride(false, input);
      return;
    }

    // Snap tires flush to wall surface & orient bike tangent to wall arc
    this.pos.x = probe.point.x + probe.normal.x * 0.02;
    this.pos.z = probe.point.z + probe.normal.z * 0.02;
    wr.normal.lerp(probe.normal, Math.min(1, dt * 16)).normalize();
    this.groundNormal.copy(wr.normal);

    const spd = this.vel.length();
    this.signedSpeed = spd;
    if (spd > 0.25) {
      this.rideFwd.copy(this.vel).multiplyScalar(1 / spd);
      this.yaw = Math.atan2(wr.horizTan.x, wr.horizTan.z);
    }

    // Check floor landing if descending back to ground level
    if (this.vel.y < -0.2) {
      const floorHit = collider.sampleGround(this.pos.x + wn.x * 0.35, this.pos.y + 0.45, this.pos.z + wn.z * 0.35, 2.5);
      if (floorHit && this.pos.y <= floorHit.y + 0.16) {
        this.pos.x += wn.x * 0.35;
        this.pos.z += wn.z * 0.35;
        this.wallride = null;
        this.wallrideCooldown = 0.32;
        this._finishLanding(new THREE.Vector3(this.pos.x, floorHit.y, this.pos.z), floorHit.normal, floorHit.matType);
        return;
      }
    }

    // Natural peel-off when speed drops too low or max wallride arc duration reached
    if (spd < 1.8 || wr.timer > 1.35) {
      this._exitWallride(false, input);
    }
  }

  _exitWallride(hopOut, input) {
    const wr = this.wallride;
    const wn = wr ? wr.normal.clone() : new THREE.Vector3(0, 1, 0);
    this.wallride = null;
    this.wallrideCandidate = null;
    this.wallrideCooldown = 0.35;
    this.state = 'AIR';
    this.airTime = 0;
    this.coyoteTime = 0;
    this.launchNormal.set(0, 1, 0);

    // Push cleanly away from wall face (+ strong pop upward & outward on manual hop-out!)
    const pushOut = hopOut ? 3.8 : 2.1;
    this.pos.addScaledVector(wn, 0.22);
    this.vel.addScaledVector(wn, pushOut);
    if (hopOut) {
      this.vel.y = Math.max(this.vel.y * 0.55, 0) + (this.isBike ? 4.6 : 4.2);
      this.trickName = 'WALLRIDE POP';
      this.trickTimer = 0;
      this.trickDuration = 0.42;
      this.trickCaught = false;
      this.addComboTrick('WALLRIDE POP');
      if (this.audio) this.audio.playPop(0.85);
    }
    if (Math.hypot(this.vel.x, this.vel.z) > 0.5) {
      this.yaw = Math.atan2(this.vel.x, this.vel.z);
    }
  }

  _exactBmxPegOffsets(boardPitch, boardYaw, sideSign, isFrontPeg) {
    // Mathematically EXACT 0.000 mm peg-bottom contact on copings & rails matching BmxBikeRig (20" BMX & 24" Cruiser)!
    const wheelR = this.mode === 'BMX24' ? 0.305 : 0.262;
    const PEG_BOT_Y = wheelR - 0.019;
    const px = sideSign * (isFrontPeg ? 0.104 : 0.108);
    const pz = this.mode === 'BMX24' ? (isFrontPeg ? 0.6150 : -0.3900) : (isFrontPeg ? 0.5840 : -0.3550);
    const p = -boardPitch * 1.15;
    const cp = Math.cos(p);
    const sp = Math.sin(p);
    const cy = Math.cos(boardYaw);
    const sy = Math.sin(boardYaw);
    const yPegBot = PEG_BOT_Y * cp - pz * sp;
    const z1 = pz * cp + PEG_BOT_Y * sp;
    const xPeg = px * cy + z1 * sy;
    return { latOffset: xPeg, yOffset: -yPegBot };
  }

  _resolveBmxGrindPose(rx, ry, sideSign) {
    // Exact BMX Streets right-stick grind selector with 0.0 mm mathematically locked peg contact on coping/rail:
    //   Neutral                -> DOUBLE PEG GRIND (both pegs flush on coping/rail!)
    //   Down-Left / Down-Right -> FEEBLE GRIND (rear peg flush at 0.0 mm on coping AND front tire flush at 0.0 mm on deck!)
    //   Up-Left / Up-Right     -> SMITH GRIND (front peg flush at 0.0 mm on coping AND rear tire flush at 0.0 mm on deck!)
    //   Straight Back (Down)   -> ICEPICK GRIND (rear peg flush on coping, front wheel high)
    //   Straight Forward (Up)  -> NOSEGRIND (front peg flush on coping, rear wheel high)
    if (ry < -0.24 && Math.abs(rx) > 0.24) {
      const pitch = 0.229; // Exact angle where rear peg bottom == front tire bottom == 0.0 mm!
      const boardAngle = sideSign * 0.24;
      const off = this._exactBmxPegOffsets(pitch, boardAngle, sideSign, false);
      return { typeName: 'FEEBLE GRIND', boardAngle, pitch, latOffset: off.latOffset, yOffset: off.yOffset };
    }
    if (ry > 0.24 && Math.abs(rx) > 0.24) {
      const pitch = -0.229; // Exact angle where front peg bottom == rear tire bottom == 0.0 mm!
      const boardAngle = -sideSign * 0.24;
      const off = this._exactBmxPegOffsets(pitch, boardAngle, sideSign, true);
      return { typeName: 'SMITH GRIND', boardAngle, pitch, latOffset: off.latOffset, yOffset: off.yOffset };
    }
    if (ry < -0.32 && Math.abs(rx) <= 0.30) {
      const pitch = 0.34;
      const off = this._exactBmxPegOffsets(pitch, 0, sideSign, false);
      return { typeName: 'ICEPICK GRIND', boardAngle: 0, pitch, latOffset: off.latOffset, yOffset: off.yOffset };
    }
    if (ry > 0.32 && Math.abs(rx) <= 0.30) {
      const pitch = -0.26;
      const off = this._exactBmxPegOffsets(pitch, 0, sideSign, true);
      return { typeName: 'NOSEGRIND', boardAngle: 0, pitch, latOffset: off.latOffset, yOffset: off.yOffset };
    }
    const off = this._exactBmxPegOffsets(0, 0, sideSign, false);
    return { typeName: 'DOUBLE PEG GRIND', boardAngle: 0, pitch: 0, latOffset: off.latOffset, yOffset: off.yOffset };
  }

  _resolveSkateGrindPose(input, relAngle, sideSign, curBoardYaw = 0) {
    // Authentic Skater XL Dual-Stick Skateboard Grind & Slide Solver:
    //   Each stick controls one foot (Front Foot & Back Foot, automatically mirrored for Switch!):
    //   - Push sticks opposite sideways (|bx - fx| > 0.78) OR approach sideways -> Boardslide / Lipslide / Tailslide / Noseslide / Bluntslide!
    //   - Front Foot Up (fy > 0.24) -> Nosegrind; + sideways foot angle -> Crooked / Overcrook!
    //   - Back Foot Down (by < -0.24) -> 5-0; + Front Foot down/side -> Smith / Feeble; + sideways tail -> Salad / Suski!
    //   - Both neutral -> 50-50 Grind (with live micro-tweaking from both sticks!)
    // Exact 0.0 mm rail contact heights: Truck hanger yOffset = -0.028 m | Deck belly slide yOffset = -0.070 m!
    const hasDual = Boolean(input && input.hasGamepad);
    const fx = hasDual ? (this.footStickFront.x || 0) : (input ? (input.steer || 0) * 0.7 : 0);
    const fy = hasDual ? (this.footStickFront.y || 0) : (input && input.flickY > 0.2 ? input.flickY : 0);
    const bx = hasDual ? (this.footStickBack.x || 0) : 0;
    const by = hasDual ? (this.footStickBack.y || 0) : (input && input.flickY < -0.2 ? input.flickY : 0);

    // Dual-stick board yaw command (Three.js RH: Front Right (+fx) & Back Left (-bx) -> negative Y yaw = nose right!)
    const stickYaw = THREE.MathUtils.clamp((bx - fx) * 0.82, -1.48, 1.48);
    const combinedYaw = Math.abs(stickYaw) > 0.35 ? stickYaw : (Math.abs(curBoardYaw) > 0.62 ? curBoardYaw : relAngle);
    const frontPush = Math.max(0, fy);      // Front foot pushed toward nose
    const frontDip = Math.max(0, -fy);      // Front foot dipped down (Smith / Feeble dip!)
    const backPush = Math.max(0, -by);      // Back foot pushed toward tail
    const backLift = Math.max(0, by);       // Back foot pushed forward/up

    const TRUCK_Y = -0.028; // Truck hanger flush on rail/coping
    const DECK_Y = -0.070;  // Wooden deck belly flush on rail/coping

    // 1) CROSS-RAIL SLIDES (board angled > ~48 deg across rail via opposite sticks OR sideways approach!)
    if (Math.abs(combinedYaw) > 0.84 || Math.abs(bx - fx) > 1.05) {
      const sDir = Math.sign(combinedYaw || sideSign || 1);
      const slideYaw = sDir * (Math.PI * 0.47) + THREE.MathUtils.clamp((bx - fx) * 0.08, -0.14, 0.14);
      // Nose-weighted slide -> Noseslide / Nosebluntslide (shift board so nose z=+0.30 sits directly over rail!)
      if (frontPush > 0.28 && backPush < 0.25) {
        const isBlunt = frontPush > 0.68 || backLift > 0.35;
        const pitch = isBlunt ? -0.34 : -0.10;
        const roll = sDir * (isBlunt ? 0.24 : 0.10);
        const latOffset = -Math.sin(slideYaw) * 0.28;
        return {
          typeName: isBlunt ? 'NOSEBLUNTSLIDE' : 'NOSESLIDE',
          boardAngle: slideYaw,
          pitch,
          roll,
          latOffset,
          yOffset: isBlunt ? -0.048 : DECK_Y,
        };
      }
      // Tail-weighted slide -> Tailslide / Bluntslide (shift board so tail z=-0.30 sits directly over rail!)
      if (backPush > 0.28 && frontPush < 0.25) {
        const isBlunt = backPush > 0.68 || frontDip > 0.35;
        const pitch = isBlunt ? 0.34 : 0.10;
        const roll = -sDir * (isBlunt ? 0.24 : 0.10);
        const latOffset = Math.sin(slideYaw) * 0.28;
        return {
          typeName: isBlunt ? 'BLUNTSLIDE' : 'TAILSLIDE',
          boardAngle: slideYaw,
          pitch,
          roll,
          latOffset,
          yOffset: isBlunt ? -0.048 : DECK_Y,
        };
      }
      // Center deck slide -> FS / BS Boardslide!
      const pitch = THREE.MathUtils.clamp((backPush - frontPush) * 0.18, -0.14, 0.14);
      const roll = THREE.MathUtils.clamp((fx + bx) * 0.12, -0.18, 0.18);
      return {
        typeName: sDir > 0 ? 'FS BOARDSLIDE' : 'BS BOARDSLIDE',
        boardAngle: slideYaw,
        pitch,
        roll,
        latOffset: 0,
        yOffset: DECK_Y,
      };
    }

    // 2) FRONT-TRUCK GRINDS (Front foot pushed forward/up onto nose: Nosegrind / Crooked / Overcrook!)
    if (frontPush > 0.24 && frontPush >= backPush + 0.12) {
      const crookCmd = Math.abs(fx) > Math.abs(bx - fx) * 0.6 ? -fx : (bx - fx) * 0.55;
      if (Math.abs(crookCmd) > 0.24) {
        const ang = THREE.MathUtils.clamp(crookCmd * 0.52, -0.46, 0.46);
        const isOvercrook = Math.sign(ang) === sideSign;
        const pitch = -0.26 - Math.min(0.10, frontPush * 0.08);
        const roll = THREE.MathUtils.clamp(-ang * 0.48, -0.24, 0.24);
        const latOffset = -Math.sin(ang) * 0.23;
        return {
          typeName: isOvercrook ? 'OVERCROOK' : 'CROOKED GRIND',
          boardAngle: ang,
          pitch,
          roll,
          latOffset,
          yOffset: TRUCK_Y + 0.008,
        };
      }
      return {
        typeName: 'NOSEGRIND',
        boardAngle: THREE.MathUtils.clamp(stickYaw * 0.18, -0.14, 0.14),
        pitch: -0.22 - frontPush * 0.08,
        roll: THREE.MathUtils.clamp((fx + bx) * 0.10, -0.12, 0.12),
        latOffset: 0,
        yOffset: TRUCK_Y + 0.006,
      };
    }

    // 3) BACK-TRUCK GRINDS (Back foot pulled down onto tail: 5-0 / Smith / Feeble / Salad / Suski!)
    if (backPush > 0.24 && backPush >= frontPush + 0.12) {
      const tailAngCmd = Math.abs(fx - bx) > 0.26 ? (bx - fx) * 0.50 : -bx * 0.45;
      if (frontDip > 0.18 || Math.abs(tailAngCmd) > 0.24) {
        const angSign = Math.abs(tailAngCmd) > 0.12 ? Math.sign(tailAngCmd) : sideSign;
        const ang = THREE.MathUtils.clamp(
          Math.abs(tailAngCmd) > 0.16 ? tailAngCmd * 0.72 : angSign * 0.34,
          -0.46,
          0.46
        );
        const latOffset = Math.sin(ang) * 0.23;
        if (frontDip > 0.18) {
          const isFeeble = Math.sign(ang) === -sideSign;
          return {
            typeName: isFeeble ? 'FEEBLE GRIND' : 'SMITH GRIND',
            boardAngle: ang,
            pitch: -0.12 - frontDip * 0.10,
            roll: THREE.MathUtils.clamp(-ang * 0.55, -0.28, 0.28),
            latOffset,
            yOffset: TRUCK_Y + 0.006,
          };
        }
        const isSuski = Math.sign(ang) === -sideSign;
        return {
          typeName: isSuski ? 'SUSKI GRIND' : 'SALAD GRIND',
          boardAngle: ang,
          pitch: 0.22 + backPush * 0.06,
          roll: THREE.MathUtils.clamp(ang * 0.32, -0.20, 0.20),
          latOffset,
          yOffset: TRUCK_Y + 0.006,
        };
      }
      return {
        typeName: '5-0 GRIND',
        boardAngle: THREE.MathUtils.clamp(stickYaw * 0.18, -0.14, 0.14),
        pitch: 0.22 + backPush * 0.08,
        roll: THREE.MathUtils.clamp((fx + bx) * 0.10, -0.12, 0.12),
        latOffset: 0,
        yOffset: TRUCK_Y + 0.006,
      };
    }

    // 4) ANGLED WITHOUT HEAVY PITCH: strong front-stick push sets Crooked / Overcrook smoothly, gentle keeps 50-50 with live micro-tweak!
    if (Math.abs(fx) > 0.45 && Math.abs(bx) < 0.30) {
      const ang = THREE.MathUtils.clamp(-fx * 0.42, -0.40, 0.40);
      return {
        typeName: Math.sign(ang) === sideSign ? 'OVERCROOK' : 'CROOKED GRIND',
        boardAngle: ang,
        pitch: -0.22,
        roll: -ang * 0.42,
        latOffset: -Math.sin(ang) * 0.23,
        yOffset: TRUCK_Y + 0.006,
      };
    }

    return {
      typeName: '50-50 GRIND',
      boardAngle: THREE.MathUtils.clamp(stickYaw * 0.28, -0.24, 0.24),
      pitch: THREE.MathUtils.clamp((backPush - frontPush) * 0.18, -0.12, 0.12),
      roll: THREE.MathUtils.clamp((fx + bx) * 0.12, -0.14, 0.14),
      latOffset: 0,
      yOffset: TRUCK_Y,
    };
  }

  _enterGrind(gHit, input, isStall = false, dropNormal = null) {
    const s = gHit.spline;
    const speedAlong = Math.abs(this.vel.x * s.dir.x + this.vel.z * s.dir.z);
    const grindSpeed = isStall ? 0 : Math.max(4.4, Math.min(13.5, speedAlong * 1.06));

    // Determine exact approach side of the rail/ledge (+1 = approached from Right of rail -> Left pegs grind; -1 = Left -> Right pegs!)
    const railYaw = Math.atan2(s.dir.x * gHit.sign, s.dir.z * gHit.sign);
    const rfX = s.dir.x * gHit.sign;
    const rfZ = s.dir.z * gHit.sign;
    const rLen = Math.hypot(rfX, rfZ) || 1;
    const rightX = -rfZ / rLen;
    const rightZ = rfX / rLen;
    const dxApproach = this.pos.x - gHit.point.x;
    const dzApproach = this.pos.z - gHit.point.z;
    const latDot = dxApproach * rightX + dzApproach * rightZ;
    const sideSign = latDot >= 0 ? 1 : -1;

    let relAngle = Math.atan2(Math.sin(this.yaw - railYaw), Math.cos(this.yaw - railYaw));
    let typeName = isStall
      ? (this.isBike ? 'COPING STALL' : 'TAIL STALL')
      : (this.isBike ? 'DOUBLE PEG GRIND' : '50-50 GRIND');
    let boardAngle = 0;
    let pitch = 0;
    let roll = 0;
    let latOffset = 0;
    let yOffset = 0.05;

    const rx = input.flickX || 0;
    const ry = input.flickY || 0;

    if (isStall && this.isBike) {
      if (ry < -0.25) {
        typeName = 'ICEPICK STALL'; pitch = 0.34;
        const off = this._exactBmxPegOffsets(pitch, 0, sideSign, false);
        latOffset = off.latOffset; yOffset = off.yOffset;
      } else if (ry > 0.25) {
        typeName = 'NOSE STALL'; pitch = -0.26;
        const off = this._exactBmxPegOffsets(pitch, 0, sideSign, true);
        latOffset = off.latOffset; yOffset = off.yOffset;
      } else if (Math.abs(input.steer) > 0.35) {
        typeName = 'DOUBLE PEG STALL';
        const off = this._exactBmxPegOffsets(0, 0, sideSign, false);
        latOffset = off.latOffset; yOffset = off.yOffset;
      } else {
        typeName = 'TIRE TAP / DISASTER'; boardAngle = Math.PI * 0.45; yOffset = 0.0;
      }
    } else if (this.isBike) {
      const gp = this._resolveBmxGrindPose(rx, ry, sideSign);
      typeName = gp.typeName;
      boardAngle = gp.boardAngle;
      pitch = gp.pitch;
      latOffset = gp.latOffset;
      yOffset = gp.yOffset;
    } else {
      const sgp = this._resolveSkateGrindPose(input, relAngle, sideSign, this.boardYaw || 0);
      typeName = isStall ? (sgp.pitch < -0.15 ? 'NOSE STALL' : 'TAIL STALL') : sgp.typeName;
      boardAngle = sgp.boardAngle;
      pitch = sgp.pitch;
      roll = sgp.roll || 0;
      latOffset = sgp.latOffset;
      yOffset = sgp.yOffset;
    }

    this.state = 'GRIND';
    this.activeTransfer = null;
    this.grind = {
      spline: s,
      t: gHit.t,
      sign: gHit.sign,
      speed: grindSpeed,
      railYaw,
      rightX,
      rightZ,
      sideSign,
      relAngle,
      latOffset,
      curLatOffset: latOffset,
      yOffset,
      curYOffset: yOffset,
      typeName,
      boardAngle,
      pitch,
      roll,
      isStall,
      dropNormal: dropNormal ? dropNormal.clone() : null,
      stallTime: 0,
      feebleSteerTime: 0,
    };
    this.pos.set(
      gHit.point.x + rightX * latOffset,
      Math.max(0.01, gHit.point.y + yOffset),
      gHit.point.z + rightZ * latOffset
    );
    this.yaw = isStall && dropNormal ? Math.atan2(dropNormal.x, dropNormal.z) : railYaw;
    this.groundNormal.set(0, 1, 0);
    this.boardRoll = roll;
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

    if (g.isStall) {
      // Perched cleanly on coping stall: hold until player pops (Space/RS), pulls back (S/LS Down), or drops in!
      g.stallTime += dt;
      const basePt = _tmpV.copy(g.spline.a).addScaledVector(g.spline.dir, THREE.MathUtils.clamp(g.t, 0, g.spline.len));
      this.pos.set(basePt.x, Math.max(0.01, basePt.y + (g.yOffset || 0.05)), basePt.z);
      this.vel.set(0, 0, 0);
      this.boardYaw += (g.boardAngle - this.boardYaw) * Math.min(1, dt * 14);
      this.boardPitch += (g.pitch - this.boardPitch) * Math.min(1, dt * 14);
      this.grindBalance = 0;

      // Pull back, brake, or release RB/R1 after 0.25s with lean to drop smoothly back into the transition!
      if (g.stallTime > 0.25 && (input.brake || input.pitch < -0.45 || (!input.r1 && Math.abs(this.lastTriggerLean) > 0.35))) {
        const dn = g.dropNormal || new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
        this.vel.set(dn.x * 2.4, 1.5, dn.z * 2.4);
        this.yaw = Math.atan2(dn.x, dn.z);
        this.grind = null;
        this.grindCooldown = 0.34;
        this.state = 'AIR';
        this.airTime = 0;
        this.boardYaw = 0;
        this.boardPitch = 0;
      }
      return;
    }

    // Live mid-grind BMX & Skater XL dual-stick grind adjustment / combo switching!
    if (this.isBike && this.flickState === 'IDLE') {
      const gp = this._resolveBmxGrindPose(input.flickX || 0, input.flickY || 0, g.sideSign || 1);
      if (gp.typeName !== g.typeName) {
        g.typeName = gp.typeName;
        this.addComboTrick(gp.typeName);
      }
      g.boardAngle = gp.boardAngle;
      g.pitch = gp.pitch;
      g.latOffset = gp.latOffset;
      g.yOffset = gp.yOffset;
    } else if (this.mode === 'SKATE' && this.xlPopStance === '') {
      // Skater XL dual-stick live grind/slide control: move Front & Back foot sticks to angle, dip, or transition grinds!
      const dualActive = input.hasGamepad && (
        Math.hypot(this.footStickFront.x, this.footStickFront.y) > 0.16 ||
        Math.hypot(this.footStickBack.x, this.footStickBack.y) > 0.16
      );
      if (dualActive) {
        const sgp = this._resolveSkateGrindPose(input, g.relAngle || 0, g.sideSign || 1, g.boardAngle || 0);
        if (sgp.typeName !== g.typeName) {
          g.typeName = sgp.typeName;
          this.addComboTrick(sgp.typeName);
        }
        g.boardAngle = sgp.boardAngle;
        g.pitch = sgp.pitch;
        g.roll = sgp.roll || 0;
        g.latOffset = sgp.latOffset;
        g.yOffset = sgp.yOffset;
      }
    }

    // Advance along spline keeping approach-side peg/truck/deck cleanly on the rail/ledge!
    g.t += g.sign * g.speed * dt;
    g.speed = Math.max(3.2, g.speed - g.spline.dir.y * g.sign * GRAVITY * 0.55 * dt);
    g.curLatOffset += (g.latOffset - g.curLatOffset) * Math.min(1, dt * 14);
    g.curYOffset += (g.yOffset - g.curYOffset) * Math.min(1, dt * 14);

    const railPt = _tmpV.copy(g.spline.a).addScaledVector(g.spline.dir, THREE.MathUtils.clamp(g.t, 0, g.spline.len));
    this.pos.set(
      railPt.x + (g.rightX || 0) * g.curLatOffset,
      Math.max(0.01, railPt.y + g.curYOffset),
      railPt.z + (g.rightZ || 0) * g.curLatOffset
    );
    this.vel.copy(g.spline.dir).multiplyScalar(g.sign * g.speed);
    this.yaw = g.railYaw;
    this.boardYaw += (g.boardAngle - this.boardYaw) * Math.min(1, dt * 14);
    this.boardPitch += (g.pitch - this.boardPitch) * Math.min(1, dt * 14);
    if (this.mode === 'SKATE') {
      this.boardRoll += ((g.roll || 0) - this.boardRoll) * Math.min(1, dt * 14);
    }

    // Lean bike gently when pressing LT/RT or steering while grinding (capped so pegs stay flush on coping!)
    const grindLean = Math.abs(this.lastTriggerLean) > 0.1 ? this.lastTriggerLean : input.steer * 0.5;
    this.rollAngle += (THREE.MathUtils.clamp(grindLean * 0.16, -0.14, 0.14) - this.rollAngle) * Math.min(1, dt * 12);

    // FEEBLE GRIND AUTOMATIC STEER ROLL-OUT (and realistic tip-over / bail if steered too hard over the edge!)
    if (this.isBike && g.typeName === 'FEEBLE GRIND') {
      const steerVal = input.steer || 0;
      if (Math.abs(steerVal) > 0.24) {
        g.feebleSteerTime = (g.feebleSteerTime || 0) + dt;
        // Visually begin turning front tire & leaning out of the feeble before detaching
        this.boardYaw += (-steerVal * 0.48 - (this.boardYaw - g.boardAngle)) * Math.min(1, dt * 10);
        if (g.feebleSteerTime >= 0.12) {
          // Roll automatically out of the Feeble in the steering direction!
          // rightVec = (-rfZ, 0, rfX) points to rider's RIGHT (+steer); steering LEFT (-steer) moves along -rightVec.
          const exitDirSign = Math.sign(steerVal); // +1 = steer right (+rightVec), -1 = steer left (-rightVec)
          const towardDeck = exitDirSign === -(g.sideSign || 1); // Deck is on -sideSign*rightVec side
          const exitLatSpd = Math.max(1.8, Math.abs(steerVal) * 3.0);
          this.vel.x += (g.rightX || 0) * exitDirSign * exitLatSpd;
          this.vel.z += (g.rightZ || 0) * exitDirSign * exitLatSpd;
          this.pos.x += (g.rightX || 0) * exitDirSign * 0.18;
          this.pos.z += (g.rightZ || 0) * exitDirSign * 0.18;
          // Lift gently to coping/deck height so rear tire clears coping cleanly when rolling onto deck
          this.pos.y = Math.max(this.pos.y, railPt.y + 0.04);
          this.vel.y = towardDeck ? 0.55 : 0.95;

          const newYaw = Math.atan2(this.vel.x, this.vel.z);
          this.yaw = newYaw;
          this.rideFwd.set(Math.sin(newYaw), 0, Math.cos(newYaw));
          this.smoothRideFwd.copy(this.rideFwd);

          // Hard over-steer (>0.78) or tipping awkwardly off the coping can cause a realistic wash-out / bike tip-over!
          const hardOverSteer = Math.abs(steerVal) > 0.80 && (Math.abs(this.lastTriggerLean) > 0.35 || !towardDeck);
          if (hardOverSteer) {
            this.bailTimer = 0.62;
            this.bailDir = exitDirSign;
            this.rollAngle = exitDirSign * 0.55;
          }

          this.grind = null;
          this.grindCooldown = 0.36;
          this.state = towardDeck ? 'GROUND' : 'AIR';
          this.airTime = 0;
          this.boardYaw = 0;
          this.boardPitch = 0;
          return;
        }
      } else {
        g.feebleSteerTime = Math.max(0, (g.feebleSteerTime || 0) - dt * 2.5);
      }
    } else {
      g.feebleSteerTime = 0;
    }

    this.grindBalance = 0;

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
