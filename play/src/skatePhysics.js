// Authentic Physics-Driven Action Sports Engine (BMX Streets 2.0 + Skater XL XXL + Hardtail MTB)
// 120Hz fixed-timestep rigid-body dynamics: 2-stage hops, real MTB suspension, manual catch,
// inverted-pendulum manuals & grinds, multi-segment spline chaining, rhythmic pumping & bails.
import * as THREE from 'three';
import { PRESETS, computeMassMetrics } from './settings.js';
import { Skate3RustEngine } from './skate3/skate3Engine.js';

const _up = new THREE.Vector3(0, 1, 0);
const _fwd = new THREE.Vector3();
const _right = new THREE.Vector3();
const _slopeVec = new THREE.Vector3();
const _qRotN = new THREE.Quaternion();
const _prevN = new THREE.Vector3();
const _prevPos = new THREE.Vector3();
const _tmpV = new THREE.Vector3();
const _tmpV2 = new THREE.Vector3();
const _tmpV3 = new THREE.Vector3();
const _tmpV4 = new THREE.Vector3();

const FIXED_DT = 1 / 120;
const GRAVITY = 17.6;
const MAX_PUMP_SPEED = 14.5;  // Baseline high-quarter pump speed
const QUARTER_MAX_NY = Math.SQRT1_2; // cos(45 deg) = 0.7071 -> ramps steeper than 45 deg act as Quarterpipes!
const SPIN_LABELS = ['', '', 'DOUBLE', 'TRIPLE', 'QUAD', 'QUINT'];

export const VEHICLE_PROFILES = {
  BMX: {
    label: 'BMX 20"',
    mass: 11.2,
    wheelRadius: 0.262,
    wheelbase: 0.939,
    halfWB: 0.47,
    maxPushSpeed: 8.4,
    maxPumpSpeed: 15.2,
    hopVy: Math.sqrt(2 * 17.2 * 0.76),
    tuckVy: Math.sqrt(2 * 17.2 * 1.04),
    babyVy: Math.sqrt(2 * 17.2 * 0.46),
    rollingDrag: 1.0,
    carveGrip: 13.5,
    spinInertia: 1.0,
    hasPegs: true,
    hasSuspension: false,
  },
  BMX24: {
    label: 'BMX 24" Cruiser',
    mass: 12.6,
    wheelRadius: 0.305,
    wheelbase: 1.005,
    halfWB: 0.50,
    maxPushSpeed: 9.0,
    maxPumpSpeed: 15.8,
    hopVy: Math.sqrt(2 * 17.6 * 0.68),
    tuckVy: Math.sqrt(2 * 17.6 * 0.96),
    babyVy: Math.sqrt(2 * 17.6 * 0.35),
    rollingDrag: 0.90,
    carveGrip: 14.0,
    spinInertia: 1.16,
    hasPegs: true,
    hasSuspension: false,
  },
  MTB: {
    label: 'MTB Dirt / Trail',
    mass: 14.4,
    wheelRadius: 0.330,
    wheelbase: 1.08,
    halfWB: 0.54,
    maxPushSpeed: 10.6,
    maxPumpSpeed: 17.6,
    hopVy: Math.sqrt(2 * 17.6 * 0.66),
    tuckVy: Math.sqrt(2 * 17.6 * 0.96),
    babyVy: Math.sqrt(2 * 17.6 * 0.34),
    rollingDrag: 0.78,
    carveGrip: 15.2,
    spinInertia: 1.26,
    hasPegs: false,
    hasSuspension: true,
  },
  FIXIE: {
    label: 'Fixed Gear 700c',
    mass: 9.6,
    wheelRadius: 0.350,
    wheelbase: 1.00,
    halfWB: 0.50,
    maxPushSpeed: 11.4,
    maxPumpSpeed: 17.8,
    hopVy: Math.sqrt(2 * 17.6 * 0.56),
    tuckVy: Math.sqrt(2 * 17.6 * 0.80),
    babyVy: Math.sqrt(2 * 17.6 * 0.30),
    rollingDrag: 0.68,
    carveGrip: 12.2,
    spinInertia: 1.38,
    hasPegs: false,
    hasSuspension: false,
  },
  SKATE: {
    label: 'Skateboard',
    mass: 3.1,
    wheelRadius: 0.055,
    wheelbase: 0.46,
    halfWB: 0.24,
    maxPushSpeed: 7.5,
    maxPumpSpeed: 13.8,
    hopVy: Math.sqrt(2 * 17.6 * 0.68),
    tuckVy: Math.sqrt(2 * 17.6 * 0.86),
    babyVy: Math.sqrt(2 * 17.6 * 0.36),
    rollingDrag: 1.15,
    carveGrip: 9.4,
    spinInertia: 0.86,
    hasPegs: false,
    hasSuspension: false,
  },
  SKATE3: {
    label: 'Skate 3 Engine',
    mass: 3.1,
    wheelRadius: 0.055,
    wheelbase: 0.46,
    halfWB: 0.24,
    maxPushSpeed: 8.8,
    maxPumpSpeed: 15.8,
    hopVy: Math.sqrt(2 * 15.8 * 0.68),
    tuckVy: Math.sqrt(2 * 15.8 * 0.86),
    babyVy: Math.sqrt(2 * 15.8 * 0.36),
    rollingDrag: 1.0,
    carveGrip: 10.2,
    spinInertia: 0.86,
    hasPegs: false,
    hasSuspension: false,
  },
};

function _wrapPi(a) {
  return Math.atan2(Math.sin(a), Math.cos(a));
}

export class Skate3Physics {
  constructor(audio) {
    this.audio = audio;
    this.settings = { ...PRESETS.realistic };
    this._simAccum = 0;
    this._simTime = 0;
    this._latchedQuickPop = false;
    this._latchedBabyHop = false;
    this._latchedDirectTrick = null;
    this._latchedCatchTrick = false;
    this._latchedCatchFoot = '';
    this._frameFlickVx = 0;
    this._frameFlickVy = 0;
    this._frameFrontVx = 0;
    this._frameFrontVy = 0;
    this._frameBackVx = 0;
    this._frameBackVy = 0;
    this._prevFrameFlickX = 0;
    this._prevFrameFlickY = 0;
    this._prevFrameFrontX = 0;
    this._prevFrameFrontY = 0;
    this._prevFrameBackX = 0;
    this._prevFrameBackY = 0;
    this.mode = 'BMX'; // 'BMX' | 'SKATE' | 'SKATE3' | 'MTB' | 'BMX24' | 'FIXIE'
    this.fixieSkidAmt = 0;
    this.grindType = '';
    this.s3 = new Skate3RustEngine(this);

    // Real MTB Spring-Damper Suspension Physics (Hardtail & Full-Suspension)
    this.mtbForkComp = 0;       // meters compressed (0 .. mtbForkTravel)
    this.mtbForkVel = 0;        // m/s
    this.mtbRearComp = 0;       // rear tire/shock compression
    this.mtbRearVel = 0;
    this.mtbForkRatio = 0;      // 0..1 normalized fork travel
    this.mtbRearRatio = 0;      // 0..1 normalized rear travel
    this.mtbBottomOut = 0;      // 0..1 bottom-out impulse pulse
    this.mtbPreloadBoost = 0;   // elastic rebound pop energy stored by preloading suspension
    this._prevFWheelH = 0;
    this._prevRWheelH = 0;
    this._hasPrevWheelH = false;
    this._frontBumpVel = 0;
    this._rearBumpVel = 0;

    // Skater XL XXL Mod 3 Manual Catch & 3D Board Dynamics
    this.boardRollVel = 0;      // live flip rad/s
    this.boardYawVel = 0;       // live shuvit rad/s
    this.boardTumblePitch = 0;  // 3D vertical nose-tumble (Hardflip / Inward Heel / 360 Flip)
    this.catchWindowActive = false;
    this.catchFoot = 'BOTH';    // 'FRONT' | 'BACK' | 'BOTH'
    this.skateCatchTimer = 0;   // Elapsed seconds since air catch (drives single-foot stomp animation)
    this._pendingSemiCatch = false;
    this._pendingCatchFoot = 'BOTH';
    this.prevCatchPressed = false;
    this.skateFlipRevsDone = 0;
    this.skateShuvRevsDone = 0;
    this._catchSnapActive = false;
    this.skateFlickDirX = 0;       // Signed flick X (-1..1) for front-foot animation
    this.skateFlickDirY = 0;       // Signed forward/back flick component (>0 = nose-dipped diagonal kick!)
    this.skateFlickPitchBias = 0;  // Continuous flip pitch tilt (negative = boned forward-dipped kickflip!)
    this.skateFlickIntensity = 1.0;// 0.60..1.55 flick strength scaling boardRollVel
    this.skateScoopDepth = 1.0;    // 0.55..1.65 scoop travel scaling boardYawVel & back-foot sweep
    this.xlPeakScoopVx = 0;        // Peak back-stick lateral scoop speed during armed windup
    this.isGoofy = false;       // Stance preference (separate from Switch!)
    this.bmxFakiePedalPhase = 0; // Cassette hub back-pedaling rotation in fakie!

    // Realistic Bail / Impact State
    this.bailPitch = 0;
    this.bailReason = '';

    // Clean Trick Line History (NO points, just live trick sequence!)
    this.comboTricks = [];
    this.comboClearTimer = 0;
    this.lastImpactIntensity = 0; // consumed by camera shake in main.js
    this.pumpPulseTimer = 0;
    this.pumpCooldown = 0;
    this.prevPumpHeld = false;
    this.manualReleaseTimer = 0;
    this.bmxStage1Lift = 0;       // 0..1 BMX 2-stage front-wheel preload lift energy

    // Full Rigid-Body Rotational Wheel, Gyroscopic, Aerodynamic & G-Force Simulation
    this.frontWheelOmega = 0;     // Front wheel angular velocity (rad/s)
    this.rearWheelOmega = 0;      // Rear wheel angular velocity (rad/s)
    this.frontWheelAngle = 0;     // Integrated front wheel rotation (rad)
    this.rearWheelAngle = 0;      // Integrated rear wheel rotation (rad)
    this.wheelGyroL = 0;          // Total spinning-wheel angular momentum L = I_f*w_f + I_r*w_r (N*m*s)
    this.gyroPrecessRoll = 0;     // Gyroscopic precession roll torque response (rad)
    this.gyroPitchRate = 0;       // Conservation-of-angular-momentum mid-air wheel brake/pedal pitch rate (rad/s)
    this.aeroDragN = 0;           // Live quadratic aerodynamic drag force 0.5*rho*CdA*v^2 (N)
    this.aeroWindLocal = new THREE.Vector3(); // Apparent wind vector (right, up, fwd) in rider-local space (m/s)
    this.centrifugalG = 0;        // Lateral cornering centrifugal G-force v*omega_yaw/g (G)
    this.longG = 0;               // Longitudinal acceleration/braking G-force (G)
    this.normalG = 1.0;           // Normal load factor (1 + centripetalG/g on ground/ramps, 0 in freefall air)
    this.weightTransferPitch = 0; // Braking nose-dive & hard-accel rear-squat pitch transfer (rad)
    this._windClock = 0;

    // Pre-allocated zero-GC scratch containers
    this._telemetryOut = {
      mode: 'BMX', state: 'GROUND', speedKmh: 0, speedMs: 0, isFakie: false, isSwitch: false,
      stanceLabel: 'CASSETTE', manualType: '', manualBalance: 0, grindType: '', grindBalance: 0,
      balanceActive: false, balanceValue: 0, mtbForkRatio: 0, mtbRearRatio: 0, mtbBottomOut: 0,
      catchWindowActive: false, bailActive: false, lastBanner: '', bannerTimer: 0, comboTricks: this.comboTricks,
    };
    this._audioOptsOut = {
      isFakie: false, isPedaling: false, hubType: 'cassette', slipAmt: 0, mtbForkVel: 0, mtbBottomOut: 0,
    };
    this._pegOffOut = { latOffset: 0, yOffset: 0 };
    this._bmxGrindOut = { typeName: '', boardAngle: 0, pitch: 0, latOffset: 0, yOffset: 0 };
    this._skateGrindOut = { typeName: '', boardAngle: 0, pitch: 0, roll: 0, latOffset: 0, yOffset: 0 };
    this._flatHitOut = { point: new THREE.Vector3(), y: 0, normal: new THREE.Vector3(0, 1, 0), matType: 0 };

    // World state
    this.pos = new THREE.Vector3(0, 0.2, 0);
    this.vel = new THREE.Vector3(0, 0, 0);
    this.yaw = 0; // Travel heading in radians (+Z = 0, +X = PI/2)
    this.groundNormal = new THREE.Vector3(0, 1, 0);
    this.smoothNormal = new THREE.Vector3(0, 1, 0);
    this.rideFwd = new THREE.Vector3(0, 0, 1);
    this.smoothRideFwd = new THREE.Vector3(0, 0, 1);
    this.launchNormal = new THREE.Vector3(0, 1, 0);
    this._recentSteepNormal = new THREE.Vector3(0, 1, 0);
    this._recentSteepTimer = 0;
    this.activeTransfer = null;
    this.lastSteerInput = 0;
    this.lastTriggerLean = 0;
    this.lastR1 = false;
    this.lastInput = null;
    this.bmxSpinHoldKind = '';
    this.bmxSpinCount = 1;
    this.bmxQueuedTrick = '';
    this.bmxQueuedTrickTimer = 0;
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
    this.landSpinImpulse = 0; // Signed angular velocity (rad/s) absorbed at touchdown for rider torso follow-through
    this.landLatImpulse = 0;  // Signed lateral momentum scrub (m/s along +X left) on crooked/sideways landings
    this.landFwdImpulse = 0;  // Signed longitudinal shock (m/s) on landing impact / upslope case
    this.ledgeDropFlag = false; // True on the exact frame the vehicle rolls off a ledge/sharp edge (no fake pop!)
    this.ledgeRollOffTimer = 0; // Active briefly after rolling off a ledge for natural nose-drop vehicle inertia
    this.vehiclePitchVel = 0; // Independent vehicle chassis pitch angular velocity (rad/s)
    this.accelFwd = 0;     // Real local-frame longitudinal vehicle acceleration (m/s^2)
    this.accelLat = 0;     // Real local-frame lateral vehicle acceleration (m/s^2)
    this._prevStepVel = new THREE.Vector3();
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
    this.whipKickDur = 0.105;
    this._resetWhipPhysics();
    this.tuckApplied = false; // Whether tuck was applied on current hop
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
    this.bailTimer = 0;        // Brief bike tip-over / wash-out recovery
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
    this.pushDuration = 0.58;
    this.pushPhase = 0;    // 0..1 when pushing
    this.pushCooldown = 0;
    this.isMongoPush = false; // True when pushing Skate mongo (front foot pushes, back foot stays on rear!)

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
    this.airSpinSigned = 0;   // Signed cumulative air spin for Spin Assist
    this.airStartYaw = 0;     // Takeoff yaw reference for Spin Assist
    this.quarterTurnDir = 0;  // Locked turn-in direction (+1 CCW / -1 CW) for Quarterpipe Spin Assist
    this.quarterSteerEngaged = false; // True once player touches steer during a Quarter Air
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
    this.bmxTurndown = 0;          // 0..1.35 normalized Turndown intensity (1.0 = 180 deg clicked, ~1.28 = 230 deg overclick!)
    this.bmxTurndownActive = false;
    this.bmxTurndownDir = 1;       // +1 or -1 handlebar & body twist direction
    this.bmxTurndownSource = '';   // 'GP' | 'KB'
    this.bmxTurndownAngle = 0;     // Live physical bar angle in rad (0 -> +-180 deg -> +-230 deg overclick!)
    this.bmxTurndownVel = 0;       // Live Turndown bar angular velocity (rad/s)
    this.bmxTurndownOverclick = 0; // 0..1 live tweak/overclick past 180 deg toward 230 deg
    this.bmxLookback = 0;     // 0..1 R1+L1+RS Down-Left/Right flat sideways Lookback!
    this.bmxLookbackDir = 1;
    this.bmxDumpedSpin = 0;   // 0..1 Upright pencil-straight Dumped 360 (RS Back while spinning)!
    this.isOppoWhip = false;  // true when Tailwhip kicks with front foot (Oppo Tailwhip)
    this.bmxWhipInAir = false;// true whenever current air included a BMX Air Tailwhip (for level 2-wheel landing)
    this.rearLandFirst = false;
    this.rearLandSettle = 0;
    this.rearTireImpulse = 0;
    this.frontTireImpulse = 0;
    this._pendingFrontTireImp = 0;
    this.fakieLandTimer = 0;
    this.bmxSuperman = 0;     // 0..1 legs extended straight back (L1+L2+R2+RS Up)!
    this.bmxToboggan = 0;     // 0..1 one hand grabs seat + +-90 deg bars + nose dive!
    this.bmxTobogganDir = 1;  // +1 right hand grabs seat (R1), -1 left hand grabs seat (L1)
    this.bmxNoFooter = 0;     // 0..1 both feet kicked wide off pedals
    this.bmxOneFooter = 0;    // 0..1 single foot kicked off pedal (L2/R2 + RS)!
    this.bmxOneFooterSide = 1;// +1 right foot off (R2), -1 left foot off (L2)
    this.bmxOneFooterDirX = 0;
    this.bmxOneFooterDirY = 0;
    this.bmxCanCan = 0;       // 0..1 single leg swung OVER top tube to opposite side (L2+RS Right / R2+RS Left / N / O)!
    this.bmxCanCanSide = -1;  // -1 = Left leg over top tube to Right (Can-Can), +1 = Right leg over to Left (Oppo Can-Can)
    this.bmxCanCanAnnounced = false;
    this.bmxEtAmt = 0;        // 0..1 mid-air E.T. sky-pedaling trick (Gas / Pedal in AIR!)
    this.bmxEtTimer = 0;      // Hold duration in air before awarding E.T. combo trick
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
    this.grind = null;
    this.grindType = '';
    if (this.s3) this.s3.reset();        // { spline, t, sign, typeName, boardAngle, speed }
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

  getProfile() {
    return VEHICLE_PROFILES[this.mode] || VEHICLE_PROFILES.BMX;
  }

  getGravity() {
    return (this.settings && Number.isFinite(this.settings.gravity)) ? this.settings.gravity : GRAVITY;
  }

  getMassMetrics() {
    const s = this.settings || PRESETS.realistic;
    const sig = `${this.mode}|${s.riderChar}|${s.riderWeightKg}|${s.bmxFrameStyle}|${s.bmxFrameGeo}|${s.bmxBarStyle}|${s.bmxBarHeight}|${s.bmxPegs}|${s.bmxHubType}|${s.bmx24FrameGeo}|${s.bmx24BarStyle}|${s.bmx24BarHeight}|${s.bmx24Pegs}|${s.mtbSuspType}|${s.mtbFrameGeo}|${s.mtbForkTravel}|${s.mtbBarHeight}|${s.fixieFrameGeo}|${s.fixieBarStyle}|${s.fixieBarHeight}|${s.skateDeckShape}|${s.skateTruckStyle}|${s.skateWheelSize}`;
    if (this._massCacheSig !== sig) {
      this._massCacheSig = sig;
      this._massCache = computeMassMetrics(this.mode, s);
    }
    return this._massCache;
  }

  setSettings(settingsObj) {
    if (!settingsObj) return;
    this.settings = settingsObj;
    this.isGoofy = settingsObj.stance === 'goofy';
    this._massCacheSig = '';
  }

  getFootSign() {
    // Regular=false -> +1; Goofy=true -> -1; Switch flips the active foot sign via XOR!
    return (this.isGoofy !== Boolean(this.isSwitch)) ? -1 : 1;
  }

  hasPegOnSide(sideSign) {
    const prof = this.getProfile();
    if (!prof.hasPegs) return false;
    const pegCfg = this.mode === 'BMX24'
      ? ((this.settings && this.settings.bmx24Pegs) || 'four')
      : ((this.settings && this.settings.bmxPegs) || 'four');
    if (pegCfg === 'none') return false;
    if (pegCfg === 'four') return true;
    // sideSign > 0 = approached from right -> Left pegs grind; sideSign < 0 -> Right pegs grind
    if (pegCfg === 'left') return sideSign > 0;
    if (pegCfg === 'right') return sideSign < 0;
    return true;
  }

  _stepSuspension(dt, input, landImpact = 0) {
    const prof = this.getProfile();
    if (!prof.hasSuspension) {
      this.mtbForkComp *= Math.exp(-16 * dt);
      this.mtbForkVel = 0;
      this.mtbRearComp *= Math.exp(-16 * dt);
      this.mtbRearVel = 0;
      this.mtbForkRatio = 0;
      this.mtbRearRatio = 0;
      this.mtbBottomOut = Math.max(0, this.mtbBottomOut - dt * 6);
      this.mtbPreloadBoost *= Math.exp(-8 * dt);
      this._frontBumpVel = 0;
      this._rearBumpVel = 0;
      return;
    }

    const s = this.settings || PRESETS.realistic;
    const isFullSus = s.mtbSuspType === 'fullsus';
    const maxTravel = THREE.MathUtils.clamp(s.mtbForkTravel || 0.14, 0.10, 0.18);
    const maxRear = isFullSus ? THREE.MathUtils.clamp(maxTravel * 0.92, 0.10, 0.16) : 0.045;
    const stiffMult = THREE.MathUtils.clamp(s.mtbSpringStiffness || 1.0, 0.60, 1.60);
    const dampMult = THREE.MathUtils.clamp(s.mtbReboundDamping || 1.0, 0.50, 1.60);

    // Nominal reference stiffness (so changing mtbSpringStiffness genuinely changes sag & compression depth!)
    const kRefFront = 185;
    const kFront = kRefFront * stiffMult;
    const cComp = 16.5 * Math.sqrt(stiffMult);
    const cReb = 22.0 * dampMult;

    const grounded = this.state === 'GROUND' || this.state === 'MANUAL' || this.state === 'WALLRIDE';
    const frontLoaded = grounded && this.manualType !== 'MANUAL';
    const rearLoaded = grounded && this.manualType !== 'NOSE MANUAL';

    // Static sag (~20% at nominal stiffness) + rider/bike mass load + centripetal transition G + crouch preload + brake dive
    const mass = this.getMassMetrics();
    const gLoad = grounded ? (1.0 + Math.min(2.2, this.centripetalG / this.getGravity())) * mass.suspLoadMult : 0.0;
    const crouchLoad = ((this.crouchAmt || 0) * 0.44 + Math.max(0, -(this.bodyPumpPos || 0)) * 0.40) * mass.suspLoadMult;
    const noseLoad = this.manualType === 'NOSE MANUAL' ? 0.58 * mass.suspLoadMult : 0;
    const brakeDive = (grounded && input && input.brake && Math.abs(this.signedSpeed) > 1.5) ? 0.36 * mass.suspLoadMult : 0;
    const extForceFront = frontLoaded ? (0.20 * gLoad + crouchLoad + noseLoad + brakeDive) * maxTravel * kRefFront : 0;

    if (landImpact > 0.05) {
      this.mtbForkVel += Math.min(4.2, landImpact * 0.56 * mass.suspLoadMult);
      this.mtbRearVel += Math.min(isFullSus ? 3.8 : 2.7, landImpact * (isFullSus ? 0.50 : 0.38) * mass.suspLoadMult);
    }
    // Feed real wheel-terrain bump excitations from dual-contact probes into suspension velocity!
    if (frontLoaded && Math.abs(this._frontBumpVel) > 0.02) {
      this.mtbForkVel += THREE.MathUtils.clamp(this._frontBumpVel * 0.65, -1.8, 2.4);
    }
    if (rearLoaded && Math.abs(this._rearBumpVel) > 0.02) {
      this.mtbRearVel += THREE.MathUtils.clamp(this._rearBumpVel * (isFullSus ? 0.60 : 0.35), -1.4, 2.0);
    }
    this._frontBumpVel = 0;
    this._rearBumpVel = 0;

    // Progressive air-spring ramp-up near bottom-out
    const ratio = THREE.MathUtils.clamp(this.mtbForkComp / maxTravel, 0, 1.15);
    const progFactor = 1.0 + ratio * ratio * 1.45;
    const dampFront = this.mtbForkVel >= 0 ? cComp : cReb;
    const accFront = extForceFront - kFront * progFactor * this.mtbForkComp - dampFront * this.mtbForkVel;
    this.mtbForkVel += accFront * dt;
    this.mtbForkComp += this.mtbForkVel * dt;

    if (this.mtbForkComp >= maxTravel) {
      this.mtbForkComp = maxTravel;
      if (this.mtbForkVel > 0.45) {
        this.mtbBottomOut = Math.min(1, this.mtbForkVel * 0.38);
      }
      this.mtbForkVel = Math.min(0, -this.mtbForkVel * 0.15);
    } else if (this.mtbForkComp < 0) {
      this.mtbForkComp = 0;
      this.mtbForkVel = Math.max(0, this.mtbForkVel);
    }

    // Rear shock (Full-Sus 100..160mm) or Hardtail tire/frame flex (45mm), with clean stop clamping!
    const kRefRear = isFullSus ? 210 : 340;
    const kRear = kRefRear * stiffMult;
    const rearDamp = this.mtbRearVel >= 0 ? (isFullSus ? 18.0 : 26.0) : (isFullSus ? 24.0 * dampMult : 28.0);
    const extRear = rearLoaded ? (0.18 * gLoad + crouchLoad * 0.65 + (this.manualType === 'MANUAL' ? 0.48 : 0)) * maxRear * kRefRear : 0;
    const rearRatioNow = THREE.MathUtils.clamp(this.mtbRearComp / maxRear, 0, 1.15);
    const accRear = extRear - kRear * (1.0 + rearRatioNow * rearRatioNow * 1.2) * this.mtbRearComp - rearDamp * this.mtbRearVel;
    this.mtbRearVel += accRear * dt;
    this.mtbRearComp += this.mtbRearVel * dt;
    if (this.mtbRearComp >= maxRear) {
      this.mtbRearComp = maxRear;
      if (isFullSus && this.mtbRearVel > 0.55) {
        this.mtbBottomOut = Math.max(this.mtbBottomOut, Math.min(1, this.mtbRearVel * 0.32));
      }
      this.mtbRearVel = Math.min(0, -this.mtbRearVel * 0.12);
    } else if (this.mtbRearComp < 0) {
      this.mtbRearComp = 0;
      this.mtbRearVel = Math.max(0, this.mtbRearVel);
    }

    this.mtbForkRatio = THREE.MathUtils.clamp(this.mtbForkComp / maxTravel, 0, 1);
    this.mtbRearRatio = THREE.MathUtils.clamp(this.mtbRearComp / maxRear, 0, 1);
    this.mtbBottomOut = Math.max(0, this.mtbBottomOut - dt * 5.0);

    // Store elastic preload energy when suspension is compressed on ground -> boosts bunnyhop rebound pop!
    const combinedPreload = isFullSus ? (this.mtbForkRatio * 0.6 + this.mtbRearRatio * 0.4) : this.mtbForkRatio;
    if (grounded && combinedPreload > 0.24) {
      this.mtbPreloadBoost = Math.max(this.mtbPreloadBoost, Math.min(1.0, (combinedPreload - 0.18) * 1.35));
    } else {
      this.mtbPreloadBoost = Math.max(0, this.mtbPreloadBoost - dt * 2.6);
    }
  }

  _triggerBail(reason, dir = 1, severity = 0.78) {
    if (!this.settings || !this.settings.bailsEnabled) return false;
    const sens = Number.isFinite(this.settings.bailSensitivity) ? this.settings.bailSensitivity : 0.65;
    if (sens <= 0.04) return false;
    this.bailTimer = THREE.MathUtils.clamp(0.55 + severity * 0.35, 0.55, 0.92);
    this.bailDir = dir >= 0 ? 1 : -1;
    this.bailPitch = THREE.MathUtils.clamp(severity * 0.65, 0.25, 0.85);
    this.bailReason = reason || 'BAIL';
    this.comboTricks.length = 0;
    this.comboClearTimer = 0;
    this.manualType = '';
    this.grind = null;
    this.grindType = '';
    if (this.s3) this.s3.reset();
    this.wallride = null;
    this.activeTransfer = null;
    this.lastImpactIntensity = Math.max(this.lastImpactIntensity, 0.85);
    this.showBanner(`BAIL! (${this.bailReason})`);
    if (this.audio) this.audio.playLand(1.25, this.mode);
    return true;
  }

  getTelemetry() {
    const spdMs = this.vel.length();
    const gRatio = this.state === 'GRIND' ? this.grindBalance : 0;
    const mRatio = this.state === 'MANUAL' ? this.manualBalance : 0;
    const out = this._telemetryOut;
    out.mode = this.mode;
    out.state = this.state;
    out.speedKmh = spdMs * 3.6;
    out.speedMs = spdMs;
    out.isFakie = this.isFakie;
    out.isSwitch = this.isSwitch;
    out.stanceLabel = (this.mode === 'SKATE' || this.mode === 'SKATE3')
      ? (this.isSwitch ? 'SWITCH' : (this.isGoofy ? 'GOOFY' : 'REGULAR'))
      : this.isFakie
        ? 'FAKIE'
        : this.mode === 'FIXIE'
          ? 'FIXED COG'
          : this.mode === 'MTB'
            ? (this.settings?.mtbSuspType === 'fullsus' ? 'FULL-SUS' : 'HARDTAIL')
            : (this.settings?.bmxHubType === 'freecoaster' ? 'FREECOASTER' : 'CASSETTE');
    out.manualType = this.manualType;
    out.manualBalance = mRatio;
    out.grindType = this.mode === 'SKATE3' ? (this.grindType || '') : (this.grind ? this.grind.typeName : '');
    out.grindBalance = gRatio;
    out.s3 = this.mode === 'SKATE3' && this.s3 ? this.s3.getHudSnapshot() : null;
    out.balanceActive = false;
    out.balanceValue = 0;
    out.mtbForkRatio = this.mtbForkRatio;
    out.mtbRearRatio = this.mtbRearRatio;
    out.mtbBottomOut = this.mtbBottomOut;
    out.catchWindowActive = this.catchWindowActive;
    out.bailActive = this.bailTimer > 0;
    out.lastBanner = this.lastBanner;
    out.bannerTimer = this.bannerTimer;
    out.comboTricks = this.comboTricks;
    return out;
  }

  setMode(newMode) {
    const up = String(newMode || 'SKATE').toUpperCase();
    this.mode = (up === 'BMX' || up === 'BMX24' || up === 'MTB' || up === 'FIXIE' || up === 'SKATE3') ? up : 'SKATE';
    // Never carry Skateboard Switch stance onto bikes (otherwise BMX getFootSign() flips and swaps Normal <-> Oppo Whip!)
    if (this.mode !== 'SKATE' && this.mode !== 'SKATE3') this.isSwitch = false;
    if (this.s3) this.s3.reset();
    this.grindType = '';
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
    this.bmxXUpHoldTimer = 0;
    this.bmxXUpOnGround = false;
    this._prevAirR1 = false;
    this._prevAirL1 = false;
    this.bmxNoHander = 0;
    this.bmxOneHander = 0;
    this.bmxTurndown = 0;
    this.bmxTurndownActive = false;
    this.bmxTurndownSource = '';
    this.bmxTurndownAngle = 0;
    this.bmxTurndownVel = 0;
    this.bmxTurndownOverclick = 0;
    this.bmxLookback = 0;
    this.bmxDumpedSpin = 0;
    this.bmxSuperman = 0;
    this.bmxToboggan = 0;
    this.bmxNoFooter = 0;
    this.bmxOneFooter = 0;
    this.bmxCanCan = 0;
    this.bmxCanCanSide = -1;
    this.bmxCanCanAnnounced = false;
    this.bmxEtAmt = 0;
    this.bmxEtTimer = 0;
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
    const modeBanners = { BMX: 'BMX 20" STREET', BMX24: 'BMX 24" CRUISER', MTB: (this.settings?.mtbSuspType === 'fullsus' ? 'FULL-SUS MTB' : 'HARDTAIL MTB'), FIXIE: 'FIXED GEAR 700C', SKATE: 'SKATEBOARD', SKATE3: 'SKATE 3 ENGINE' };
    this.showBanner(modeBanners[this.mode] || 'BMX 20" STREET');
    // Preserve momentum & flow seamlessly across instant vehicle swaps, while clearing cross-vehicle transient states!
    this.mtbForkComp = 0;
    this.mtbForkVel = 0;
    this.mtbRearComp = 0;
    this.mtbRearVel = 0;
    this.mtbForkRatio = 0;
    this.mtbRearRatio = 0;
    this.mtbPreloadBoost = 0;
    this._hasPrevWheelH = false;
    this.boardRollVel = 0;
    this.boardYawVel = 0;
    this.boardTumblePitch = 0;
    this.catchWindowActive = false;
    this._catchSnapActive = false;
    this.skateCatchTimer = 0;
    this._pendingSemiCatch = false;
    this._pendingCatchFoot = 'BOTH';
    this.skateFlickDirX = 0;
    this.skateFlickDirY = 0;
    this.skateFlickPitchBias = 0;
    this.skateFlickIntensity = 1.0;
    this.frontWheelOmega = 0;
    this.rearWheelOmega = 0;
    this.frontWheelAngle = 0;
    this.rearWheelAngle = 0;
    this.wheelGyroL = 0;
    this.gyroPrecessRoll = 0;
    this.gyroPitchRate = 0;
    this.aeroDragN = 0;
    this.aeroWindLocal.set(0, 0, 0);
    this.centrifugalG = 0;
    this.longG = 0;
    this.normalG = 1.0;
    this.weightTransferPitch = 0;
    this.skateScoopDepth = 1.0;
    this.xlPeakScoopVx = 0;
    this.isMongoPush = false;
    this.prevCatchPressed = false;
    this.fakieSliderActive = false;
    this.fakieSliderTimer = 0;
    this.tailspinTimer = 0;
    this.tailspinVel = 0;
    this.kickturnTimer = 0;
    this.flickState = 'IDLE';
    this.xlPopStance = '';
    this.xlIsNollie = false;
    this.skateFlipDir = 0;
    this.skateShuvSteps = 0;
    this.bmxIsNollie = false;
    this.bmxStage1Lift = 0;
    this.gyroPrecessRoll = 0;
    this.gyroPitchRate = 0;
    this.weightTransferPitch = 0;
    this.trickCaught = true;
    if (this.mode === 'SKATE' && this.settings) {
      this.isGoofy = this.settings.stance === 'goofy';
    }
    if (this.state === 'GRIND' && this.grind) {
      const sideSign = this.grind.sideSign || 1;
      if (this.grind.isStall) {
        // Preserve coping stall when swapping vehicles mid-stall!
        this.grind.speed = 0;
        this.grind.typeName = this.isBike ? (this.hasPegOnSide(sideSign) ? 'COPING STALL' : 'TIRE TAP / DISASTER') : 'TAIL STALL';
        this.grind.boardAngle = this.isBike && !this.hasPegOnSide(sideSign) ? Math.PI * 0.45 : 0;
        this.grind.pitch = this.isBike ? 0 : 0.22;
        this.grind.yOffset = this.isBike ? 0.0 : -0.028;
        this.grind.latOffset = 0;
      } else {
        if (this.isBike) {
          const gp = this._resolveBmxGrindPose(0, 0, sideSign);
          this.grind.typeName = gp.typeName;
          this.grind.boardAngle = gp.boardAngle;
          this.grind.pitch = gp.pitch;
          this.grind.latOffset = gp.latOffset;
          this.grind.yOffset = gp.yOffset;
        } else {
          const sgp = this._resolveSkateGrindPose(this.lastInput, this.grind.relAngle || 0, sideSign, 0);
          this.grind.typeName = sgp.typeName;
          this.grind.boardAngle = sgp.boardAngle;
          this.grind.pitch = sgp.pitch;
          this.grind.roll = sgp.roll || 0;
          this.grind.latOffset = sgp.latOffset;
          this.grind.yOffset = sgp.yOffset;
        }
        this.grind.speed = Math.max(0.85, this.grind.speed);
      }
    }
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
    this.bmxTurndown = 0;
    this.bmxTurndownActive = false;
    this.bmxTurndownSource = '';
    this.bmxTurndownAngle = 0;
    this.bmxTurndownVel = 0;
    this.bmxTurndownOverclick = 0;
    this.grabType = '';
    this.grabAmt = 0;
    this.grind = null;
    this.grindType = '';
    if (this.s3) this.s3.reset();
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
    this.bailPitch = 0;
    this.bailReason = '';
    this.mtbForkComp = 0;
    this.mtbForkVel = 0;
    this.mtbRearComp = 0;
    this.mtbRearVel = 0;
    this.mtbForkRatio = 0;
    this.mtbRearRatio = 0;
    this.mtbBottomOut = 0;
    this.mtbPreloadBoost = 0;
    this._hasPrevWheelH = false;
    this.boardRollVel = 0;
    this.boardYawVel = 0;
    this.boardTumblePitch = 0;
    this.catchWindowActive = false;
    this._catchSnapActive = false;
    this.skateCatchTimer = 0;
    this._pendingSemiCatch = false;
    this._pendingCatchFoot = 'BOTH';
    this.skateFlickDirX = 0;
    this.skateFlickDirY = 0;
    this.skateFlickPitchBias = 0;
    this.skateFlickIntensity = 1.0;
    this.frontWheelOmega = 0;
    this.rearWheelOmega = 0;
    this.frontWheelAngle = 0;
    this.rearWheelAngle = 0;
    this.wheelGyroL = 0;
    this.gyroPrecessRoll = 0;
    this.gyroPitchRate = 0;
    this.aeroDragN = 0;
    this.aeroWindLocal.set(0, 0, 0);
    this.centrifugalG = 0;
    this.longG = 0;
    this.normalG = 1.0;
    this.weightTransferPitch = 0;
    this.skateScoopDepth = 1.0;
    this.xlPeakScoopVx = 0;
    this.isMongoPush = false;
    this.prevCatchPressed = false;
    this.bmxStage1Lift = 0;
    this.pumpCooldown = 0;
    this.manualReleaseTimer = 0;
    this.isGoofy = Boolean(this.settings && this.settings.stance === 'goofy');
    this.isSwitch = false;
    this.comboTricks.length = 0;
    this.comboClearTimer = 0;
    this.manualExitHopTimer = 0;
    this.manualExitHopKind = '';
    this.rollAngle = 0;
    this.rollVel = 0;
    this.isFakie = false;
    this.kickturnTimer = 0;
    this._resetWhipPhysics();
    this.prevFootjamCombo = false;
    this.signedSpeed = 0;
    this.tuckAmt = 0;
    this.tuckApplied = false;
    this._recentSteepNormal.set(0, 1, 0);
    this._recentSteepTimer = 0;
    this.landImpulse = 0;
    this.landSpinImpulse = 0;
    this.landLatImpulse = 0;
    this.landFwdImpulse = 0;
    this.ledgeDropFlag = false;
    this.ledgeRollOffTimer = 0;
    this.vehiclePitchVel = 0;
    this.accelFwd = 0;
    this.accelLat = 0;
    this._prevStepVel.set(0, 0, 0);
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
    this.bmxWhipInAir = false;
    this.bmxInvert = 0;
    this.bmxXUp = 0;
    this.bmxXUpActive = false;
    this.bmxXUpDir = -1;
    this.bmxXUpBumper = '';
    this.bmxXUpAngle = 0;
    this.bmxXUpVel = 0;
    this.bmxXUpTweak = 0;
    this.bmxXUpHoldTimer = 0;
    this.bmxXUpOnGround = false;
    this._prevAirR1 = false;
    this._prevAirL1 = false;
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
    this.grindType = '';
    if (this.s3) this.s3.reset();
    this.wallride = null;
    this.wallrideCooldown = 0;
    this.wallrideCandidate = null;
    this.manualType = '';
    this.manualPivotVel = 0;
    this.fakieSliderActive = false;
    this.bailTimer = 0;
    this.bailPitch = 0;
    this.bailReason = '';
    this.mtbForkComp = 0;
    this.mtbForkVel = 0;
    this.mtbRearComp = 0;
    this.mtbRearVel = 0;
    this.mtbForkRatio = 0;
    this.mtbRearRatio = 0;
    this.mtbBottomOut = 0;
    this.mtbPreloadBoost = 0;
    this._hasPrevWheelH = false;
    this.boardRollVel = 0;
    this.boardYawVel = 0;
    this.boardTumblePitch = 0;
    this.catchWindowActive = false;
    this._catchSnapActive = false;
    this.skateCatchTimer = 0;
    this._pendingSemiCatch = false;
    this._pendingCatchFoot = 'BOTH';
    this.skateFlickDirX = 0;
    this.skateFlickDirY = 0;
    this.skateFlickPitchBias = 0;
    this.skateFlickIntensity = 1.0;
    this.frontWheelOmega = 0;
    this.rearWheelOmega = 0;
    this.frontWheelAngle = 0;
    this.rearWheelAngle = 0;
    this.wheelGyroL = 0;
    this.gyroPrecessRoll = 0;
    this.gyroPitchRate = 0;
    this.aeroDragN = 0;
    this.aeroWindLocal.set(0, 0, 0);
    this.centrifugalG = 0;
    this.longG = 0;
    this.normalG = 1.0;
    this.weightTransferPitch = 0;
    this.skateScoopDepth = 1.0;
    this.xlPeakScoopVx = 0;
    this.isMongoPush = false;
    this.prevCatchPressed = false;
    this.bmxStage1Lift = 0;
    this.pumpCooldown = 0;
    this.manualReleaseTimer = 0;
    this.isGoofy = Boolean(this.settings && this.settings.stance === 'goofy');
    this.isSwitch = false;
    this.comboTricks.length = 0;
    this.comboClearTimer = 0;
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
    this.bmxWhipInAir = false;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardPitch = 0;
    this.showBanner('BACK TO MARKER');
  }

  showBanner(_text) {
    // Permanently disabled per user rule: NO trick displays or center banners (desktop & mobile).
    this.lastBanner = '';
    this.bannerTimer = 0;
  }

  addComboTrick(_name, _pts = 0) {
    // Permanently disabled per user rule: NO trick banners, combo lines, or point displays.
    this.lastBanner = '';
    this.bannerTimer = 0;
    this.comboTricks.length = 0;
    this.comboClearTimer = 0;
  }

  bankCombo() {
    // Intentionally disabled: no trick points!
  }

  enterWalkMode(camYaw = this.yaw) {
    this.state = 'WALK';
    this.grind = null;
    this.grindType = '';
    if (this.s3) this.s3.reset();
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
    this.grindType = '';
    if (this.s3) this.s3.reset();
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
      if (this.audio) this.audio.playPop(0.5, this.mode);
    }

    this.vel.y -= this.getGravity() * dt;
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
    this.lastSteerInput = (input.steer || 0) * ((this.settings && this.settings.steerSensitivity) || 1.0);
    this.lastTriggerLean = THREE.MathUtils.clamp((input.r2Val || 0) - (input.l2Val || 0), -1, 1);
    this.lastR1 = Boolean(input.r1);

    const frameDt = Math.min(Math.max(dt, 0.0001), 0.05);
    const velDt = Math.max(frameDt, 0.006);

    // Delegate cleanly to the ported Skate 3 Rust Engine when in SKATE3 mode (preserving WALK/DRONE off-board!)
    if (this.mode === 'SKATE3' && this.state !== 'WALK' && this.state !== 'DRONE' && this.s3) {
      this.s3.update(frameDt, input, collider);
      return;
    }

    // Latch one-shot edge triggers BEFORE substep loop so 144Hz/240Hz frames with steps===0 NEVER drop inputs!
    if (input.quickPop) this._latchedQuickPop = true;
    if (input.babyHop) this._latchedBabyHop = true;
    if (input.directTrick) this._latchedDirectTrick = input.directTrick;
    if (input.catchTrick) {
      this._latchedCatchTrick = true;
      const l3IsFront = this.getFootSign() > 0;
      if (input.l3 && !input.r3) this._latchedCatchFoot = l3IsFront ? 'FRONT' : 'BACK';
      else if (input.r3 && !input.l3) this._latchedCatchFoot = l3IsFront ? 'BACK' : 'FRONT';
      else this._latchedCatchFoot = 'BOTH';
    }

    // Frame-rate-independent stick derivative velocities computed once per render frame (Goofy: Right Stick = Front Foot!)
    const rightFootFwd = this.getFootSign() < 0;
    const fxNow = rightFootFwd ? (input.rsX || 0) : (input.lsX || 0);
    const fyNow = rightFootFwd ? (input.rsY || 0) : (input.lsY || 0);
    const bxNow = rightFootFwd ? (input.lsX || 0) : (input.rsX || 0);
    const byNow = rightFootFwd ? (input.lsY || 0) : (input.rsY || 0);
    const flickXNow = input.flickX || 0;
    const flickYNow = input.flickY || 0;
    this._frameFrontVx = (fxNow - this._prevFrameFrontX) / velDt;
    this._frameFrontVy = (fyNow - this._prevFrameFrontY) / velDt;
    this._frameBackVx = (bxNow - this._prevFrameBackX) / velDt;
    this._frameBackVy = (byNow - this._prevFrameBackY) / velDt;
    this._frameFlickVx = (flickXNow - this._prevFrameFlickX) / velDt;
    this._frameFlickVy = (flickYNow - this._prevFrameFlickY) / velDt;
    this._prevFrameFrontX = fxNow;
    this._prevFrameFrontY = fyNow;
    this._prevFrameBackX = bxNow;
    this._prevFrameBackY = byNow;
    this._prevFrameFlickX = flickXNow;
    this._prevFrameFlickY = flickYNow;

    this._simAccum += frameDt;
    let steps = 0;
    const maxSteps = 6;

    if (!this._subInput) this._subInput = {};
    const subIn = this._subInput;
    Object.assign(subIn, input);
    if (this.settings && this.settings.steerSensitivity && this.settings.steerSensitivity !== 1.0) {
      subIn.steer = THREE.MathUtils.clamp((input.steer || 0) * this.settings.steerSensitivity, -1, 1);
    }

    // Clear one-frame landing impulses UNCONDITIONALLY on every render frame (prevents 2x-3x double-impulse crouch on 144Hz/240Hz monitors!)
    this.landImpulse = 0;
    this.landSpinImpulse = 0;
    this.landLatImpulse = 0;
    this.landFwdImpulse = 0;
    this.ledgeDropFlag = false;
    this.rearTireImpulse = 0;
    this.frontTireImpulse = 0;

    while (this._simAccum >= FIXED_DT && steps < maxSteps) {
      if (steps === 0) {
        subIn.quickPop = this._latchedQuickPop;
        subIn.babyHop = this._latchedBabyHop;
        subIn.directTrick = this._latchedDirectTrick;
        subIn.catchTrick = this._latchedCatchTrick;
        subIn._catchFoot = this._latchedCatchFoot;
        this._latchedQuickPop = false;
        this._latchedBabyHop = false;
        this._latchedDirectTrick = null;
        this._latchedCatchTrick = false;
        this._latchedCatchFoot = '';
      } else {
        subIn.quickPop = false;
        subIn.babyHop = false;
        subIn.directTrick = null;
        subIn.catchTrick = false;
        subIn._catchFoot = '';
      }
      this._stepFixed(FIXED_DT, subIn, collider);
      this._simAccum -= FIXED_DT;
      steps++;
    }
    if (steps === 0) {
      this.smoothNormal.lerp(this.groundNormal, Math.min(1, frameDt * 18)).normalize();
      this.smoothRideFwd.lerp(this.rideFwd, Math.min(1, frameDt * 20));
      this.smoothRideFwd.addScaledVector(this.smoothNormal, -this.smoothRideFwd.dot(this.smoothNormal));
      if (this.smoothRideFwd.lengthSq() > 1e-6) this.smoothRideFwd.normalize();
    } else if (this._simAccum > FIXED_DT * 2) {
      this._simAccum = 0;
    }

    // Update WebAudio continuous sounds once per render frame (zero-GC scratch opts!)
    const horizSpeed = Math.hypot(this.vel.x, this.vel.z);
    if (this.audio) {
      const ao = this._audioOptsOut;
      ao.isFakie = this.isFakie;
      ao.isPedaling = this.pushTimer > 0 || (this.state === 'AIR' && (this.bmxEtAmt || 0) > 0.2);
      ao.hubType = (this.settings && this.settings.bmxHubType) || 'cassette';
      ao.slipAmt = Math.min(1, Math.abs(this.slipAngle) * 1.4 + this.rearSlideAmt + this.fixieSkidAmt);
      ao.mtbForkVel = this.mtbForkVel;
      ao.mtbBottomOut = this.mtbBottomOut;
      this.audio.updateContinuous(
        horizSpeed,
        this.state === 'GROUND' || this.state === 'MANUAL' || this.state === 'WALLRIDE',
        this.state === 'GRIND',
        this.grind ? this.grind.spline.isMetal : false,
        this.matType,
        this.mode,
        ao
      );
    }
  }

  _stepFixed(hdt, input, collider) {
    this._simTime += hdt;
    this.bannerTimer = Math.max(0, this.bannerTimer - hdt);
    this.grindCooldown = Math.max(0, this.grindCooldown - hdt);
    this.wallrideCooldown = Math.max(0, this.wallrideCooldown - hdt);
    this.pushCooldown = Math.max(0, this.pushCooldown - hdt);
    this.pumpCooldown = Math.max(0, this.pumpCooldown - hdt);
    this.landCompress = Math.max(0, this.landCompress - hdt * 6.5);
    this._recentSteepTimer = Math.max(0, this._recentSteepTimer - hdt);
    this.fakieLandTimer = Math.max(0, this.fakieLandTimer - hdt);
    if (this.rearLandSettle > 0) {
      this.rearLandSettle = Math.max(0, this.rearLandSettle - hdt);
      if (this.rearLandSettle <= 0) {
        if (this._pendingFrontTireImp > 0.15) {
          this.frontTireImpulse = Math.max(this.frontTireImpulse, this._pendingFrontTireImp);
          this._pendingFrontTireImp = 0;
        }
        this.rearLandFirst = false;
      }
    }
    this.pumpBoost = Math.max(0, this.pumpBoost - hdt * 3.0);
    if (this.state === 'GROUND' && this.comboTricks.length > 0 && this.bailTimer <= 0) {
      this.comboClearTimer = Math.max(0, this.comboClearTimer - hdt);
      if (this.comboClearTimer <= 0) this.comboTricks.length = 0;
    }

    // Smooth normal & 3D tangent forward basis for gimbal-free 0..90 deg vert transitions & realistic slanted Vert Airs!
    if (this.state === 'AIR') {
      if (this.activeTransfer) {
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
        const steepness = THREE.MathUtils.clamp((0.92 - this.launchNormal.y) / 0.62, 0.42, 1.0);
        const tiltWeight = this.vel.y > 1.2
          ? 0.80 * steepness
          : (this.vel.y < -1.2 ? 0.88 * steepness : 0.78 * steepness);
        _tmpV.copy(_up).lerp(this.launchNormal, tiltWeight).normalize();
        _tmpV.y = Math.max(_tmpV.y, 0.24);
        _tmpV.normalize();
        this.groundNormal.lerp(_tmpV, Math.min(1, hdt * 6.5)).normalize();
      } else if (this.wallrideCandidate && this.wallrideCandidate.tHit < 0.25) {
        const approachFrac = THREE.MathUtils.clamp(1.0 - this.wallrideCandidate.tHit / 0.25, 0.15, 1.0);
        _tmpV.copy(_up).lerp(this.wallrideCandidate.normal, approachFrac * 0.78).normalize();
        this.groundNormal.lerp(_tmpV, Math.min(1, hdt * 11.5)).normalize();
      } else {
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
      if (this.mode === 'SKATE' && input.hasGamepad) {
        this._updateSkaterXL(hdt, input);
      } else {
        this._updateFlickIt(hdt, input);
      }

      if (this.state === 'GRIND') {
        this._stepGrind(hdt, input, collider);
      } else if (this.state === 'WALLRIDE') {
        this._stepWallride(hdt, input, collider);
      } else if (this.state === 'AIR') {
        this._stepAir(hdt, input, collider);
      } else {
        this._stepGround(hdt, input, collider);
      }

      this._stepSuspension(hdt, input, this.landImpulse);
    }

    // Clamp to park bounds cleanly
    const b = collider.bounds;
    if (this.pos.x < b.minX) { this.pos.x = b.minX; this.vel.x = Math.abs(this.vel.x) * 0.4; }
    if (this.pos.x > b.maxX) { this.pos.x = b.maxX; this.vel.x = -Math.abs(this.vel.x) * 0.4; }
    if (this.pos.z < b.minZ) { this.pos.z = b.minZ; this.vel.z = Math.abs(this.vel.z) * 0.4; }
    if (this.pos.z > b.maxZ) { this.pos.z = b.maxZ; this.vel.z = -Math.abs(this.vel.z) * 0.4; }
    if (this.pos.y < -8.0) this.gotoSessionMarker();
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
    const stSign = this.getFootSign(); // Regular: +1 (LS=front), Goofy: -1 (RS=front); Switch XOR-flips cleanly!
    const rightFootFwd = stSign < 0;
    const fx = rightFootFwd ? (input.rsX || 0) : (input.lsX || 0);
    const fy = rightFootFwd ? (input.rsY || 0) : (input.lsY || 0);
    const bx = rightFootFwd ? (input.lsX || 0) : (input.rsX || 0);
    const by = rightFootFwd ? (input.lsY || 0) : (input.rsY || 0);

    this.footStickFront.x = fx;
    this.footStickFront.y = fy;
    this.footStickBack.x = bx;
    this.footStickBack.y = by;

    const fVx = this._frameFrontVx;
    const fVy = this._frameFrontVy;
    const bVx = this._frameBackVx;
    const bVy = this._frameBackVy;

    const canPop = this.state === 'GROUND' || this.state === 'MANUAL' || this.state === 'GRIND' || this.coyoteTime > 0;
    const trigSteer = THREE.MathUtils.clamp((input.r2Val || 0) - (input.l2Val || 0), -1, 1);

    if (canPop) {
      if (input.babyHop) {
        this._launchBabyHop();
        this.xlPopStance = '';
        this.manualHoldTimer = 0;
      } else if (this.state === 'MANUAL') {
        // Inside Manual / Nose Manual: NEVER arm xlPopStance in the balancing stick direction (prevents accidental pop while balancing!).
        // Pop out cleanly on deliberate opposite-direction snap across center OR sharp flick of the free foot!
        this.xlPopStance = '';
        if (this.manualType === 'MANUAL') {
          const snapPop = (by > 0.28 && bVy > 2.4) || (Math.abs(fx) > 0.56 && Math.abs(fVx) > 2.6);
          if (snapPop) {
            this._launchSkaterXLPop(false, bx, Math.abs(bx) * 0.9, bVx, fx, fy, fVx, fVy, stSign, 0.22, false);
          }
        } else if (this.manualType === 'NOSE MANUAL') {
          const snapPop = (fy < -0.28 && fVy < -2.4) || (Math.abs(bx) > 0.56 && Math.abs(bVx) > 2.6);
          if (snapPop) {
            this._launchSkaterXLPop(true, fx, Math.abs(fx) * 0.9, fVx, bx, by, bVx, bVy, stSign, 0.22, false);
          }
        }
      } else if (this.xlPopStance === '') {
        // Arm Tail Pop (Back Foot Stick pulled DOWN) or Nollie Pop (Front Foot Stick pushed UP).
        // Inside GRIND, require a deeper rim pull (0.78) so holding 5-0/Nosegrind/Smith/Crooked never pops out accidentally!
        const popArmThresh = this.state === 'GRIND' ? 0.78 : 0.58;
        if (by < -popArmThresh) {
          this.xlPopStance = 'TAIL';
          this.xlArmTime = 0;
          this.xlScoopX = bx;
          this.xlScoopArc = 0;
          this.xlPeakScoopVx = Math.abs(bVx);
          this.xlHighPop = false;
          this.manualHoldTimer = 0;
        } else if (fy > popArmThresh && this.manualType !== 'MANUAL') {
          this.xlPopStance = 'NOSE';
          this.xlArmTime = 0;
          this.xlScoopX = fx;
          this.xlScoopArc = 0;
          this.xlPeakScoopVx = Math.abs(fVx);
          this.xlHighPop = false;
          this.manualHoldTimer = 0;
        }
      } else if (this.xlPopStance === 'TAIL') {
        this.xlArmTime += dt;
        // Track continuous back-foot scoop arc & speed along stick rim (deeper/faster scoop = faster shuvit & wider foot travel!)
        if (Math.abs(bx) > Math.abs(this.xlScoopX)) this.xlScoopX = bx;
        if (Math.abs(bVx) > this.xlPeakScoopVx) this.xlPeakScoopVx = Math.abs(bVx);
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
          this._launchSkaterXLPop(false, this.xlScoopX, this.xlScoopArc, this.xlPeakScoopVx, fx, fy, fVx, fVy, stSign, this.xlArmTime, this.xlHighPop);
          this.xlPopStance = '';
        }
      } else if (this.xlPopStance === 'NOSE') {
        this.xlArmTime += dt;
        if (Math.abs(fx) > Math.abs(this.xlScoopX)) this.xlScoopX = fx;
        if (Math.abs(fVx) > this.xlPeakScoopVx) this.xlPeakScoopVx = Math.abs(fVx);
        const prevAng = Math.atan2(this.prevFrontX, this.prevFrontY);
        const curAng = Math.atan2(fx, fy);
        const dAng = Math.atan2(Math.sin(curAng - prevAng), Math.cos(curAng - prevAng));
        if (Math.hypot(fx, fy) > 0.45) this.xlScoopArc += Math.abs(dAng);
        if (by > 0.45) this.xlHighPop = true; // Pushing BOTH sticks up = High Nollie!
        this.skateSpinWindup += (-trigSteer * 3.8 - this.skateSpinWindup) * Math.min(1, dt * 8);

        const backFlickNow = (Math.abs(bx) > 0.42 && Math.abs(bVx) > 2.2) || Math.abs(bx) > 0.68;
        const frontReleased = fy < 0.22 || (fVy < -3.0 && fy < 0.46) || (Math.abs(this.xlScoopX) > 0.60 && fy < 0.35);
        if (frontReleased || (this.xlArmTime > 0.05 && backFlickNow && fy < 0.52)) {
          this._launchSkaterXLPop(true, this.xlScoopX, this.xlScoopArc, this.xlPeakScoopVx, bx, by, bVx, bVy, stSign, this.xlArmTime, this.xlHighPop);
          this.xlPopStance = '';
        }
      }

      if (this.xlPopStance === '') {
        this.skateSpinWindup *= Math.exp(-8 * dt);
      }

      // Keyboard/touch fallbacks if used simultaneously
      if (input.quickPop) {
        this._launchSkaterXLPop(false, 0, 0, 0, fx, fy, fVx, fVy, stSign, 0.22, false);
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
      // 1) Delayed mid-air flick right after popping Ollie/Shuvit -> upgrades cleanly into Kickflip / Heelflip / Varial / Tre / Hardflip / Inward Heel
      //    preserving subtle flick angle (diagonal forward -> nose-dipped boned flip!) AND flick intensity (harder flick -> faster roll!)
      const flickX = this.xlIsNollie ? bx : fx;
      const flickY = this.xlIsNollie ? by : fy;
      const flickVx = this.xlIsNollie ? bVx : fVx;
      const flickVy = this.xlIsNollie ? bVy : fVy;
      const prevFX = this.xlIsNollie ? this.prevBackX : this.prevFrontX;
      if (this.skateFlipDir === 0 && this.airTime > 0.01 && this.airTime < 0.28 && Math.abs(flickX) > 0.38 && Math.abs(prevFX) <= 0.38) {
        const fDir = (flickX * stSign < 0) ? 1 : -1; // Regular: Left = Kickflip (+1), Right = Heelflip (-1)!
        const roll = -fDir * stSign * Math.PI * 2;   // Match _launchSkaterXLPop sign convention!
        const flipSpdMult = THREE.MathUtils.clamp((this.settings && this.settings.flipSpeed) || 1.0, 0.55, 1.65) * this.getMassMetrics().vehTrickMult;
        const fMag = Math.hypot(flickX, flickY);
        const fVelMag = Math.hypot(flickVx, flickVy);
        const fwdAxis = this.xlIsNollie ? -flickY : flickY;
        const diagRatio = fMag > 0.12 ? THREE.MathUtils.clamp(fwdAxis / fMag, -1, 1) : 0;
        const flickIntensity = THREE.MathUtils.clamp(
          0.56 + THREE.MathUtils.clamp((fMag - 0.30) / 0.70, 0, 1) * 0.56 + THREE.MathUtils.clamp(fVelMag / 11.0, 0, 1) * 0.44,
          0.58,
          1.56
        );
        const pitchBias = diagRatio > 0.10
          ? (this.xlIsNollie ? 1 : -1) * diagRatio * 0.52
          : (diagRatio < -0.10 ? (this.xlIsNollie ? 1 : -1) * diagRatio * 0.26 : 0);

        this.skateFlipDir = fDir;
        this.skateFlipCount = 1;
        this.skateFlickDirX = THREE.MathUtils.clamp(flickX * stSign, -1, 1);
        this.skateFlickDirY = diagRatio;
        this.skateFlickPitchBias = pitchBias;
        this.skateFlickIntensity = flickIntensity;
        this.targetRoll = roll;
        this.trickCaught = false;
        this.catchWindowActive = true;
        this._catchSnapActive = false;
        this._pendingSemiCatch = false;
        this.skateCatchTimer = 0;
        this.trickTimer = Math.min(this.trickTimer, 0.06);
        const flipDur = THREE.MathUtils.clamp(0.42 / (flipSpdMult * flickIntensity), 0.18, 0.72);
        this.trickDuration = Math.max(flipDur, this.skateShuvSteps !== 0 ? this.trickDuration : 0);
        this.boardRollVel = roll / flipDur;
        this.trickName = this._nameSkateTrick(this.skateShuvSteps, this.skateFlipDir, 1, this.xlIsNollie, sw);
        this.addComboTrick(this.trickName);
        if (this.audio) this.audio.playPop(0.5, this.mode);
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

  _launchSkaterXLPop(isNollie, scoopX, scoopArc, scoopVx, flickX, flickY, flickVx, flickVy, stSign, armTime, isHighPop) {
    // 1. Shuvit steps & continuous scoop depth from back-foot (or nose-foot for Nollie) scoop:
    //    |scoopX| > 0.28 = 180 Shuvit; deep rim sweep (|scoopX| > 0.76 or scoopArc > 0.85) = 360 Shuvit!
    //    Deeper / faster scoop scales boardYawVel AND back-foot scoop travel continuously!
    const normScoop = scoopX * stSign; // < 0 = BS Shuvit (Tre / Varial Flip / Inward Heel), > 0 = FS Shuvit (Hardflip / Laser / Varial Heel)
    let shuvSteps = 0;
    let scoopDepth = 1.0;
    if (Math.abs(normScoop) > 0.28) {
      const is360 = Math.abs(normScoop) > 0.76 || scoopArc > 0.85;
      shuvSteps = Math.sign(normScoop) * (is360 ? 2 : 1);
      scoopDepth = THREE.MathUtils.clamp(
        0.55
        + THREE.MathUtils.clamp((Math.abs(normScoop) - 0.28) / 0.72, 0, 1) * 0.60
        + THREE.MathUtils.clamp(scoopArc / 1.35, 0, 1) * 0.28
        + THREE.MathUtils.clamp(Math.abs(scoopVx || 0) / 10.0, 0, 1) * 0.22,
        0.55,
        1.65
      );
    }

    // 2. Flip direction, angle-dependent nose-dip pitch bias & velocity-driven flip speed:
    //    - Pure sideways flick (flickY ~ 0): level flat flip
    //    - Diagonal-forward flick (flickY > 0 on Ollie / < 0 on Nollie): boned forward-dipped nose flip!
    //    - Harder / faster stick flick: proportionally faster boardRollVel!
    const normFlick = flickX * stSign;
    let flipDir = 0;
    let flickIntensity = 1.0;
    let flickPitchBias = 0;
    let flickDiagY = 0;
    if (Math.abs(normFlick) > 0.30 || Math.abs(flickVx) > 2.6) {
      const fVal = Math.abs(normFlick) > 0.18 ? normFlick : (flickVx * stSign);
      flipDir = fVal < 0 ? 1 : -1;
      const fMag = Math.hypot(flickX, flickY || 0);
      const fVelMag = Math.hypot(flickVx || 0, flickVy || 0);
      const fwdAxis = isNollie ? -(flickY || 0) : (flickY || 0);
      flickDiagY = fMag > 0.12 ? THREE.MathUtils.clamp(fwdAxis / fMag, -1, 1) : 0;
      flickIntensity = THREE.MathUtils.clamp(
        0.56
        + THREE.MathUtils.clamp((fMag - 0.30) / 0.70, 0, 1) * 0.56
        + THREE.MathUtils.clamp(fVelMag / 11.0, 0, 1) * 0.44,
        0.58,
        1.56
      );
      if (flickDiagY > 0.10) {
        flickPitchBias = (isNollie ? 1 : -1) * flickDiagY * 0.52;
      } else if (flickDiagY < -0.10) {
        flickPitchBias = (isNollie ? 1 : -1) * flickDiagY * 0.26;
      }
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
    this.skateFlickDirX = flipDir !== 0 ? THREE.MathUtils.clamp(normFlick, -1, 1) : 0;
    this.skateFlickDirY = flickDiagY;
    this.skateFlickPitchBias = flickPitchBias;
    this.skateFlickIntensity = flickIntensity;
    this.skateScoopDepth = scoopDepth;

    this._launchPop(name, roll, yaw, 0, charge);
    // Carry LT/RT pre-windup spin into conserved Skateboard air angular momentum!
    if (Math.abs(this.skateSpinWindup) > 0.25) {
      this.airAngularMomentum = THREE.MathUtils.clamp(this.airAngularMomentum + this.skateSpinWindup * 0.78, -5.2, 5.2);
      this.airYawVel = THREE.MathUtils.clamp(this.airYawVel + this.skateSpinWindup * 0.72, -5.0, 5.0);
      this.skateSpinWindup = 0;
    }
  }

  _updateFlickIt(dt, input) {
    // Right stick (rx, ry): ry > 0 = UP, ry < 0 = DOWN (standard screen/stick up-positive!)
    const rx = input.flickX;
    const ry = input.flickY;
    const mag = Math.hypot(rx, ry);
    const vy = this._frameFlickVy;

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
      this._prevAirR1 = false;
      this._prevAirL1 = false;
      if (this.state === 'GROUND') this.bmxXUpHoldTimer = 0;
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

      // Clear any mid-air trick queue once grounded so next jump starts fresh
      this.bmxQueuedTrick = '';
      this.bmxQueuedTrickTimer = 0;

      // Smooth crouch anticipation when armed or holding crouch/pump
      const targetCrouch = (this.flickState !== 'IDLE' || input.crouch) ? 1.0 : 0.0;
      this.crouchAmt += (targetCrouch - this.crouchAmt) * Math.min(1, dt * 14);
    } else {
      // AIR-ONLY BMX Streets Trick Combos -- forgiving latched detection, BUTTONS FIRST -> STICK SECOND ("Stick spaeter"):
      //   Hold R1 -> pull RS Down = Barspin CW   | Hold L1 -> pull RS Down = Barspin CCW
      //   Hold L2+R2 -> pull RS Left/Right = Tailwhip CW/CCW | Hold L2+R2 -> pull RS Down = Crankflip
      //   Latched hysteresis (re-arms at |axis| < 0.25, fires at |axis| > 0.36) -> ZERO dead-zone gap even on slow stick pulls!
      const noActiveSpin = this.trickCaught || (!this.whipActive && !this.bmxTargetBarSpin && !this.bmxTargetCrankflip);
      if (this.isBike && this.state === 'AIR') {
        const l1 = Boolean(input.l1);
        const r1 = Boolean(input.r1);
        const l2 = Boolean(input.l2);
        const r2 = Boolean(input.r2);
        const r1JustAir = r1 && !this._prevAirR1;
        const l1JustAir = l1 && !this._prevAirL1;

        // Re-arm each direction cleanly whenever stick returns near center or opposite half
        if (ry > -0.20) { this.airStickArmedDown = true; this.airStickDownWait = 0; }
        if (rx > -0.25) { this.airStickArmedLeft = true; this.airStickLeftWait = 0; }
        if (rx < 0.25) { this.airStickArmedRight = true; this.airStickRightWait = 0; }

        // Forgiving ~+-67 deg bottom wedge for Barspin (R1/L1 + RS pulled back — no need to hit dead-straight 6 o'clock!)
        const inBarDown = ry < -0.26 && Math.abs(ry) >= Math.abs(rx) * 0.42;
        const inDown = ry < -0.34 && Math.abs(ry) >= Math.abs(rx) * 0.48;
        const inLeft = rx < -0.38 && Math.abs(rx) >= Math.abs(ry) * 0.55;
        const inRight = rx > 0.38 && Math.abs(rx) >= Math.abs(ry) * 0.55;
        const deepXUp = this.bmxXUpActive && Math.abs(this.bmxXUpAngle || 0) >= 0.65;

        // Decay any queued mid-air follow-up trick so stale inputs expire cleanly
        if (this.bmxQueuedTrickTimer > 0) {
          this.bmxQueuedTrickTimer = Math.max(0, this.bmxQueuedTrickTimer - dt);
          if (this.bmxQueuedTrickTimer <= 0) this.bmxQueuedTrick = '';
        }

        // Detect requested BMX air trick (works BOTH when idle AND mid-trick for seamless chaining & Whip-to-Oppo-Whip reversal!)
        // Barspin triggers cleanly in BOTH input orders: Hold R1/L1 -> pull RS back, OR pull RS back -> press R1/L1!
        let requestedKind = '';
        let consumeArm = '';
        if (input.directTrick) {
          requestedKind = input.directTrick;
        } else if (!deepXUp && r1 && !l1 && inBarDown && (this.airStickArmedDown || r1JustAir)) {
          requestedKind = 'BARSPIN_CW';
          consumeArm = 'down';
        } else if (!deepXUp && l1 && !r1 && inBarDown && (this.airStickArmedDown || l1JustAir)) {
          requestedKind = 'BARSPIN_CCW';
          consumeArm = 'down';
        } else if (l2 && r2 && !l1 && !r1 && inLeft && this.airStickArmedLeft) {
          requestedKind = 'TAILWHIP_CW';
          consumeArm = 'left';
        } else if (l2 && r2 && !l1 && !r1 && inRight && this.airStickArmedRight) {
          requestedKind = 'TAILWHIP_CCW';
          consumeArm = 'right';
        } else if (this.mode !== 'FIXIE' && l2 && r2 && !l1 && !r1 && inDown && this.airStickArmedDown) {
          requestedKind = 'CRANKFLIP';
          consumeArm = 'down';
        }

        let triggered = false;
        if (requestedKind) {
          const normReq = this._normalizeBmxTrickKind(requestedKind);
          if (noActiveSpin) {
            this._triggerBmxAirTrick(normReq);
            triggered = true;
          } else if (normReq && normReq !== this.bmxSpinHoldKind) {
            // Mid-trick seamless chaining!
            // If player triggers Opposite Tailwhip while current whip is already near catch (within ~42 deg),
            // kick the rear triangle STRAIGHT BACK immediately; otherwise queue it for zero-pause rebound at catch!
            const isOppWhip = this.whipActive && this.whipMode === 'AIR'
              && ((normReq === 'TAILWHIP_CW' && this.whipDir > 0) || (normReq === 'TAILWHIP_CCW' && this.whipDir < 0));
            const curRem = isOppWhip
              ? Math.abs((this.whipDir * this.whipTargetRevs * Math.PI * 2) - (this.bmxTailwhip || 0))
              : 99;
            if (isOppWhip && curRem <= 0.72) {
              this._reverseWhipNow(normReq === 'TAILWHIP_CW' ? -1 : 1);
            } else {
              this.bmxQueuedTrick = normReq;
              this.bmxQueuedTrickTimer = 0.85;
            }
            triggered = true;
          }
          if (triggered) {
            if (consumeArm === 'down') this.airStickArmedDown = false;
            else if (consumeArm === 'left') this.airStickArmedLeft = false;
            else if (consumeArm === 'right') this.airStickArmedRight = false;
          }
        }

        // Forgiving grace window before disarming stick-without-button (220ms for down so R1/L1 slightly after stick pull still fires!)
        if (!triggered) {
          if (inBarDown && !(r1 || l1 || (l2 && r2))) {
            this.airStickDownWait += dt;
            if (this.airStickDownWait > 0.22) this.airStickArmedDown = false;
          }
          if (inLeft && !(l2 && r2)) {
            this.airStickLeftWait += dt;
            if (this.airStickLeftWait > 0.065) this.airStickArmedLeft = false;
          }
          if (inRight && !(l2 && r2)) {
            this.airStickRightWait += dt;
            if (this.airStickRightWait > 0.065) this.airStickArmedRight = false;
          }
        }
        this._prevAirR1 = r1;
        this._prevAirL1 = l1;
      }
      this.flickState = 'IDLE';
      this.manualHoldTimer = 0;
      this.manualHoldDir = 0;
      this.crouchAmt += (0 - this.crouchAmt) * Math.min(1, dt * 10);
    }

    // Hold-threshold Manual / Nose Manual on ground (only in half-zone 0.16..0.64 held ~0.14s!)
    // Allows pulling straight into X-Up Manual / X-Up Nose Manual or Can-Can Manual while holding X-Up / Can-Can!
    if (this.state === 'GROUND' && this.flickState === 'IDLE') {
      const noBtns = !input.l1 && !input.r1 && !input.l2 && !input.r2;
      const xupComboBtns = this.isBike && this.bmxXUpActive && !(input.l1 && input.r1) && !(input.l2 && input.r2);
      const canCanComboBtns = this.isBike && (this.bmxCanCan > 0.2 || input.airPose === 'CAN_CAN' || input.airPose === 'OPPO_CAN_CAN') && !(input.l2 && input.r2);
      const manualBtnsOk = noBtns || xupComboBtns || canCanComboBtns;
      const inManZone = manualBtnsOk && ry < -0.16 && ry > -0.64 && Math.abs(rx) < 0.45;
      const inNoseZone = manualBtnsOk && ry > 0.16 && ry < 0.64 && Math.abs(rx) < 0.45;
      const manPrefix = (this.isBike && this.bmxXUpActive ? (this.bmxXUpDir > 0 ? 'OPPO X-UP ' : 'X-UP ') : '')
        + (this.isBike && this.bmxCanCan > 0.35 ? (this.bmxCanCanSide > 0 ? 'OPPO CAN-CAN ' : 'CAN-CAN ') : '');
      if (input.manual) {
        this.state = 'MANUAL';
        this.manualType = 'MANUAL';
        this.manualBalance = 0;
        this.manualPitch = 0.20;
        this.addComboTrick(`${manPrefix}MANUAL`);
      } else if (inManZone) {
        if (this.manualHoldDir === -1) this.manualHoldTimer += dt;
        else { this.manualHoldDir = -1; this.manualHoldTimer = dt; }
        if (this.manualHoldTimer >= 0.15) {
          this.state = 'MANUAL';
          this.manualType = 'MANUAL';
          this.manualBalance = 0;
          this.manualPitch = 0.20;
          this.manualHoldTimer = 0;
          this.addComboTrick(`${manPrefix}MANUAL`);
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
          this.addComboTrick(`${manPrefix}NOSE MANUAL`);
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
    const popPush = Math.abs(this.lastSteerInput) > 0.20 ? (-this.lastSteerInput * 0.85) : 0;
    const rawL = (this.carveMomentum * 0.85 + popPush) * scale;
    this.airAngularMomentum = THREE.MathUtils.clamp(rawL, -6.8, 6.8);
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

    const prof = this.getProfile();
    const gScale = Math.sqrt(this.getGravity() / GRAVITY);
    const hopMult = THREE.MathUtils.clamp((this.settings && this.settings.bmxHopPower) || 1.0, 0.55, 1.55) * this.getMassMetrics().hopMult;
    this.vel.addScaledVector(_right, pullLocalX);
    this.vel.addScaledVector(_fwd, pullLocalZ);
    this.vel.y = (isBaby ? prof.babyVy * 1.12 : prof.hopVy * 0.96) * hopMult * gScale;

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
    this.airSpinSigned = 0;
    this.airStartYaw = this.yaw;
    this.quarterTurnDir = 0;
    this.quarterSteerEngaged = false;
    this.tuckApplied = false;
    this.tuckAmt = 0;
    this.launchNormal.set(0, 1, 0);
    // Carry subtle rotational reaction momentum from the swinging rear frame
    this.airAngularMomentum = THREE.MathUtils.clamp(omega * 0.22, -2.6, 2.6);
    this.airSpinInertia = 1.0;
    this.airYawVel = this.airAngularMomentum;
    this.airFlipVel = 0;

    this.addComboTrick('FOOTJAM WHIP HOP-OUT');
    if (this.audio) this.audio.playPop(0.85, this.mode);
  }

  _launchBabyHop() {
    // R3 (~38 cm) crisp Babyhop scaled by vehicle profile, gravity & hop/pop setting
    const n = this.state === 'GRIND' ? _up : this.groundNormal;
    const prof = this.getProfile();
    const s = this.settings || PRESETS.realistic;
    const gScale = Math.sqrt(this.getGravity() / GRAVITY);
    const powerMult = (this.isBike
      ? THREE.MathUtils.clamp(s.bmxHopPower || 1.0, 0.55, 1.55)
      : THREE.MathUtils.clamp(s.skatePopForce || 1.0, 0.55, 1.55)) * this.getMassMetrics().hopMult;
    if (this.state === 'GRIND') {
      this.grind = null;
    this.grindType = '';
    if (this.s3) this.s3.reset();
      this.grindCooldown = 0.32;
    }
    this.vel.y = Math.max(0, this.vel.y * 0.4) + prof.babyVy * powerMult * gScale;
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
    this.airSpinSigned = 0;
    this.airStartYaw = this.yaw;
    this.quarterTurnDir = 0;
    this.quarterSteerEngaged = false;
    this.bmxIsNollie = false;
    this.bmxHopPhase = 0;
    this._resetWhipPhysics();
    this.bmxBarSpin = 0;
    this.bmxTargetBarSpin = 0;
    this.bmxCrankflip = 0;
    this.bmxTargetCrankflip = 0;
    this.bmxSpinHoldKind = '';
    this.bmxQueuedTrick = '';
    this.bmxQueuedTrickTimer = 0;
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.tuckApplied = true; // Babyhop stays low (~20 cm)
    this.tuckAmt = 0;
    this.launchNormal.copy(n.y < QUARTER_MAX_NY ? n : _up);
    this.addComboTrick('BABYHOP');
    if (this.audio) this.audio.playPop(0.45, this.mode);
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

    const stSign = this.getFootSign();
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

    this.xlIsNollie = isNollie;
    this.skateFlipDir = roll === 0 ? 0 : (Math.sign(roll) === -stSign ? 1 : -1);
    this.skateShuvSteps = yaw === 0 ? 0 : Math.round(yaw / (Math.PI * stSign));
    this.skateFlipCount = 1;
    this.skateShuvCount = Math.max(1, Math.abs(this.skateShuvSteps));
    this.skateFlickDirX = side !== 0 ? THREE.MathUtils.clamp(flickX * stSign, -1, 1) : 0;
    const flickDiag = side !== 0 ? THREE.MathUtils.clamp((isNollie ? -this.prevStickY : this.prevStickY) * 0.65, -0.6, 0.85) : 0;
    this.skateFlickDirY = flickDiag;
    this.skateFlickPitchBias = side !== 0 && flickDiag > 0.10 ? (isNollie ? 1 : -1) * flickDiag * 0.44 : 0;
    this.skateFlickIntensity = side !== 0 ? THREE.MathUtils.clamp(0.75 + Math.abs(flickX) * 0.50, 0.75, 1.30) : 1.0;
    this.skateScoopDepth = scoop ? THREE.MathUtils.clamp(0.72 + Math.abs(scoopX) * 0.68, 0.72, 1.45) : 1.0;

    this._launchPop(name, roll, yaw, pts, charge);
  }

  _triggerNamedTrick(kind) {
    if (this.isBike) {
      if (kind === 'KICKFLIP' || kind === 'TAILWHIP_CW') this._launchBmxPop('TAILWHIP CW', -Math.PI * 2, 0, 380, 0.96, false);
      else if (kind === 'HEELFLIP' || kind === 'BARSPIN_CW') this._launchBmxPop('BARSPIN CW', 0, -Math.PI * 2, 320, 0.95, false);
      else if (kind === 'BARSPIN_CCW') this._launchBmxPop('BARSPIN CCW', 0, Math.PI * 2, 330, 0.95, false);
      else if (kind === 'SHUVIT' || kind === 'TAILWHIP_CCW') this._launchBmxPop('TAILWHIP CCW', Math.PI * 2, 0, 400, 0.96, false);
      else if (kind === 'CRANKFLIP') {
        this._launchBmxPop('CRANKFLIP', 0, 0, 340, 0.94, false);
        this.bmxTargetCrankflip = -Math.PI * 2;
        this.bmxSpinHoldKind = 'CRANKFLIP';
        this.trickDuration = 0.36;
      }
      else if (kind === 'TREFLIP') this._launchBmxPop('WHIP TO BARSPIN', -Math.PI * 2, -Math.PI * 2, 650, 1.0, false);
      else this._launchBmxPop('BUNNYHOP', 0, 0, 120, 0.94, false);
      return;
    }
    const stSign = this.getFootSign();
    if (kind === 'KICKFLIP') {
      this.xlIsNollie = false; this.skateShuvSteps = 0; this.skateFlipDir = 1; this.skateFlipCount = 1;
      this.skateFlickDirX = -0.85; this.skateFlickDirY = 0.25; this.skateFlickPitchBias = -0.14; this.skateFlickIntensity = 1.05; this.skateScoopDepth = 1.0;
      this._launchPop('KICKFLIP', -stSign * Math.PI * 2, 0, 240, 0.92);
    } else if (kind === 'HEELFLIP') {
      this.xlIsNollie = false; this.skateShuvSteps = 0; this.skateFlipDir = -1; this.skateFlipCount = 1;
      this.skateFlickDirX = 0.85; this.skateFlickDirY = 0.25; this.skateFlickPitchBias = -0.14; this.skateFlickIntensity = 1.05; this.skateScoopDepth = 1.0;
      this._launchPop('HEELFLIP', stSign * Math.PI * 2, 0, 250, 0.92);
    } else if (kind === 'SHUVIT') {
      this.xlIsNollie = false; this.skateShuvSteps = -1; this.skateFlipDir = 0; this.skateFlipCount = 1; this.skateShuvCount = 1;
      this.skateFlickDirX = 0; this.skateFlickDirY = 0; this.skateFlickPitchBias = 0; this.skateFlickIntensity = 1.0; this.skateScoopDepth = 1.05;
      this._launchPop('POP SHUVIT', 0, -Math.PI, 200, 0.88);
    } else if (kind === 'TREFLIP') {
      this.xlIsNollie = false; this.skateShuvSteps = -2; this.skateFlipDir = 1; this.skateFlipCount = 1; this.skateShuvCount = 2;
      this.skateFlickDirX = -0.75; this.skateFlickDirY = 0.20; this.skateFlickPitchBias = -0.10; this.skateFlickIntensity = 1.05; this.skateScoopDepth = 1.32;
      this._launchPop('360 FLIP', -stSign * Math.PI * 2, -Math.PI * 2, 450, 1.0);
    } else {
      this.xlIsNollie = false; this.skateShuvSteps = 0; this.skateFlipDir = 0; this.skateFlipCount = 1;
      this.skateFlickDirX = 0; this.skateFlickDirY = 0; this.skateFlickPitchBias = 0; this.skateFlickIntensity = 1.0; this.skateScoopDepth = 1.0;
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
    this.isOppoWhip = false;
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
    if (mode === 'AIR') this.bmxWhipInAir = true;
    this.whipDir = sgn;
    // Left Foot Forward (getFootSign=+1): kicking rear LEFT (+X) & spinning CW (sgn=-1) = NORMAL Tailwhip; CCW (sgn=+1) = OPPO Tailwhip.
    // Right Foot Forward (getFootSign=-1): exact mirror (CCW sgn=+1 = NORMAL, CW sgn=-1 = OPPO).
    this.isOppoWhip = (sgn === this.getFootSign());
    this.whipKickDur = mode === 'FOOTJAM' ? 0.125 : 0.072;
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
    const barRadius = isFootjam ? 0.062 : 0.068;
    const maxSpinOmega = isFootjam ? 11.4 : 23.2;
    const kickPeakN = isFootjam ? 225 : 565;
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
      const wantDrive = !this.whipCatching && this.whipElapsed > (isFootjam ? 0.028 : 0.014);
      const driveTarget = wantDrive ? 1.0 : 0.0;
      const driveRate = wantDrive ? (isFootjam ? 19.0 : 26.0) : (isFootjam ? 22.0 : 28.0);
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
      this.whipBarX = dir * barRadius * 1.05 * this.whipBarDrive * sideWave;
      this.whipBarZ = -barRadius * 0.95 * this.whipBarDrive * backWave;
      this.whipBarY = Math.sin(p) * (isFootjam ? 0.012 : 0.018) * this.whipBarDrive;
      this.whipBarTwist = -dir * sideWave * (isFootjam ? 0.24 : 0.26) * this.whipBarDrive;

      // Rigid-body inertial handlebar drive torque (phase-locked Hula-Hoop couple drives frame rotation in direction dir)
      const wDrive = THREE.MathUtils.clamp(Math.abs(this.whipOmega) * (isFootjam ? 1.18 : 1.26), isFootjam ? 11.4 : 20.6, isFootjam ? 13.8 : 26.2);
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
      const tauGrav = -WHIP_MASS * this.getGravity() * WHIP_L_COM * Math.sin(tiltRad) * Math.sin(theta) * 0.14;
      const tauDamp = -(isFootjam ? 0.42 : 0.26) * this.whipOmega - (isFootjam ? 0.042 : 0.026) * this.whipOmega * Math.abs(this.whipOmega);

      // 4) Multi-whip continuation, SEAMLESS WHIP-TO-OPPO-WHIP REBOUND, OR physical foot catch
      const absTheta = Math.abs(theta);
      const targetAbs = this.whipTargetRevs * Math.PI * 2;
      const queuedOppWhip = !isFootjam && (
        (this.bmxQueuedTrick === 'TAILWHIP_CW' && dir > 0) ||
        (this.bmxQueuedTrick === 'TAILWHIP_CCW' && dir < 0)
      );
      if (queuedOppWhip && absTheta >= targetAbs - 0.42) {
        // Elastic foot-rebound reversal: rear end bounces straight off rider's shoe into opposite 360 whip (ZERO pause!)
        const newDir = this.bmxQueuedTrick === 'TAILWHIP_CW' ? -1 : 1;
        this.bmxQueuedTrick = '';
        this.bmxQueuedTrickTimer = 0;
        this._reverseWhipNow(newDir);
        return false;
      }
      const catchStartMargin = isFootjam ? 0.82 : 0.62;
      if (!this.whipCatching && absTheta >= targetAbs - catchStartMargin) {
        if (stillHeld && !queuedOppWhip && !this.bmxQueuedTrick && this.whipTargetRevs < maxRevs) {
          this.whipTargetRevs++;
          this.bmxTargetTailwhip = dir * this.whipTargetRevs * Math.PI * 2;
          const prefix = SPIN_LABELS[this.whipTargetRevs] || `${this.whipTargetRevs}X`;
          if (isFootjam) {
            this.showBanner(`${prefix} FOOTJAM WHIP`);
          } else {
            this.bmxSpinCount = this.whipTargetRevs;
            this.addComboTrick(`${prefix} TAILWHIP`);
          }
        } else if (!queuedOppWhip) {
          this.whipCatching = true;
        }
      }

      let tauCatch = 0;
      if (this.whipCatching) {
        const targetAngle = dir * this.whipTargetRevs * Math.PI * 2;
        const err = targetAngle - theta;
        // Feet intercept the arriving pedals with snappy critically-damped braking (fits cleanly inside a flat Bunnyhop!)
        const catchK = isFootjam ? 210.0 : 340.0;
        const catchD = isFootjam ? 28.0 : 34.0;
        const catchLim = isFootjam ? 240 : 360;
        tauCatch = THREE.MathUtils.clamp(err * catchK - this.whipOmega * catchD, -catchLim, catchLim);
        const passedTarget = (dir > 0 && theta >= targetAngle - 0.07) || (dir < 0 && theta <= targetAngle + 0.07);
        const maxWhipTime = 2.4 + Math.max(0, this.whipTargetRevs - 1) * 0.85;
        const catchOmegaLim = isFootjam ? 7.5 : 12.5;
        if ((passedTarget && Math.abs(this.whipOmega) < catchOmegaLim) || (Math.abs(err) < 0.09 && Math.abs(this.whipOmega) < 4.5) || this.whipElapsed > maxWhipTime) {
          this.bmxTailwhip = targetAngle;
          finished = true;
          break;
        }
      }

      this.whipKickTorque = tauKick;
      this.whipBarTorque = tauBar;

      // Vehicle mass & peg extremity inertia physically slows/speeds Tailwhip angular acceleration (alpha = tau / I)!
      const effWhipI = WHIP_INERTIA / Math.max(0.70, this.getMassMetrics().vehTrickMult);
      const alpha = (tauKick + tauBar + tauGrav + tauDamp + tauCatch) / effWhipI;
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
          if (this.audio) this.audio.playCatch(this.mode);
        } else {
          this.boardPitch = 0;
          if (fwdVec) this.vel.addScaledVector(fwdVec, 1.8); // Clean roll-out after landing back on pedals
          if (this.audio) this.audio.playLand(0.45, this.mode);
        }
      } else {
        this.bmxSpinCount = 1;
        if (this.bmxQueuedTrick) {
          const nextKind = this.bmxQueuedTrick;
          this.bmxQueuedTrick = '';
          this.bmxQueuedTrickTimer = 0;
          this._triggerBmxAirTrick(nextKind);
          return true;
        }
        if (Math.abs(this.bmxTargetBarSpin) < 0.01 && Math.abs(this.bmxTargetCrankflip) < 0.01) {
          this.trickCaught = true;
          this.bmxSpinHoldKind = '';
        }
        if (this.audio) this.audio.playCatch(this.mode);
      }
      return true;
    }

    if (isFootjam) {
      this.footjamWhipTimer = 1.0; // Signal active ground Footjam Whip to camera/rig
    }
    return false;
  }

  _normalizeBmxTrickKind(kind) {
    if (kind === 'KICKFLIP' || kind === 'TAILWHIP_CW') return 'TAILWHIP_CW';
    if (kind === 'SHUVIT' || kind === 'TAILWHIP_CCW') return 'TAILWHIP_CCW';
    if (kind === 'HEELFLIP' || kind === 'BARSPIN_CW') return 'BARSPIN_CW';
    if (kind === 'BARSPIN_CCW') return 'BARSPIN_CCW';
    if (kind === 'TREFLIP' || kind === 'CRANKFLIP') return 'CRANKFLIP';
    return '';
  }

  _reverseWhipNow(newDir) {
    // Seamless Whip-to-Oppo-Whip (Whipback) elastic foot rebound:
    // Preserves continuous frame angle across 0/360 deg (zero visual snap!), reverses whipDir,
    // imparts crisp rebound kick angular velocity + full kick impulse!
    const sgn = newDir >= 0 ? 1 : -1;
    const prevTarget = (this.whipDir || -1) * (this.whipTargetRevs || 1) * Math.PI * 2;
    const residual = THREE.MathUtils.clamp((this.bmxTailwhip || 0) - prevTarget, -0.75, 0.75);
    this.whipActive = true;
    this.whipMode = 'AIR';
    this.whipDir = sgn;
    // Left Foot Forward (getFootSign=+1): kicking rear LEFT (+X) & spinning CW (sgn=-1) = NORMAL Tailwhip; CCW (sgn=+1) = OPPO Tailwhip.
    // Right Foot Forward (getFootSign=-1): exact mirror (CCW sgn=+1 = NORMAL, CW sgn=-1 = OPPO).
    this.isOppoWhip = (sgn === this.getFootSign());
    this.bmxSpinHoldKind = sgn < 0 ? 'TAILWHIP_CW' : 'TAILWHIP_CCW';
    this.bmxSpinCount = 1;
    this.whipTargetRevs = 1;
    this.whipCatching = false;
    this.bmxTailwhip = residual;
    this.bmxTargetTailwhip = sgn * Math.PI * 2;
    this.whipOmega = sgn * 8.4; // Crisp elastic shoe-rebound kick right back the opposite way!
    this.whipKickDur = 0.078;
    this.whipKickTimer = this.whipKickDur;
    this.whipKickForce = 1.0;
    this.whipElapsed = 0.045; // Keeps hover & leg blends smooth without 1-frame snap!
    this.trickTimer = 0;
    this.trickDuration = 0.40;
    this.trickCaught = false;
    this.trickName = this.isOppoWhip ? 'OPPO WHIPBACK' : 'WHIPBACK';
    this.addComboTrick(this.isOppoWhip ? 'OPPO TAILWHIP' : 'TAILWHIP');
    if (this.audio) this.audio.playCatch(this.mode);
  }

  _triggerBmxAirTrick(kind) {
    kind = this._normalizeBmxTrickKind(kind) || kind;
    this.trickTimer = 0;
    this.trickCaught = false;
    this._resetWhipPhysics();
    this.bmxBarSpin = 0;
    this.bmxCrankflip = 0;
    this.bmxTargetBarSpin = 0;
    this.bmxTargetCrankflip = 0;
    this.bmxSpinCount = 1;
    this.bmxSpinHoldKind = '';
    this.bmxQueuedTrick = '';
    this.bmxQueuedTrickTimer = 0;
    if (kind === 'TAILWHIP_CW' || kind === 'KICKFLIP') {
      this.bmxSpinHoldKind = 'TAILWHIP_CW';
      this._startWhipPhysics('AIR', -1); // Foot kick + circular bar drive CW (-Y rotation)
      this.trickName = this.isOppoWhip ? 'OPPO TAILWHIP' : 'TAILWHIP';
      this.trickDuration = 0.40;
      this.addComboTrick(this.trickName);
    } else if (kind === 'TAILWHIP_CCW' || kind === 'SHUVIT') {
      this.bmxSpinHoldKind = 'TAILWHIP_CCW';
      this._startWhipPhysics('AIR', 1); // Foot kick + circular bar drive CCW (+Y rotation)
      this.trickName = this.isOppoWhip ? 'OPPO TAILWHIP' : 'TAILWHIP';
      this.trickDuration = 0.40;
      this.addComboTrick(this.trickName);
    } else if (kind === 'BARSPIN_CW' || kind === 'HEELFLIP') {
      this.bmxXUpActive = false;
      this.bmxXUpTweak = 0;
      this.bmxXUpHoldTimer = 0;
      this.bmxOneHander = 0;
      this.bmxToboggan = 0;
      this.bmxTabletop = 0;
      this.trickName = 'BARSPIN CW';
      this.bmxSpinHoldKind = 'BARSPIN_CW';
      this.bmxTargetBarSpin = -Math.PI * 2; // Clockwise viewed from top (-Y rotation!)
      this.trickDuration = 0.35; // Crisp, readable 9-frame Hop Barspin tempo (still fits Double/Triple on big hops!)
      this.addComboTrick('BARSPIN CW');
    } else if (kind === 'BARSPIN_CCW') {
      this.bmxXUpActive = false;
      this.bmxXUpTweak = 0;
      this.bmxXUpHoldTimer = 0;
      this.bmxOneHander = 0;
      this.bmxToboggan = 0;
      this.bmxTabletop = 0;
      this.trickName = 'BARSPIN CCW';
      this.bmxSpinHoldKind = 'BARSPIN_CCW';
      this.bmxTargetBarSpin = Math.PI * 2; // Counter-clockwise viewed from top (+Y rotation!)
      this.trickDuration = 0.35;
      this.addComboTrick('BARSPIN CCW');
    } else if (kind === 'CRANKFLIP' || kind === 'TREFLIP') {
      this.trickName = 'CRANKFLIP';
      this.bmxSpinHoldKind = 'CRANKFLIP';
      this.bmxTargetCrankflip = -Math.PI * 2; // Cranks kick rapidly backward (-X rotation!)
      this.trickDuration = 0.34;
      this.addComboTrick('CRANKFLIP');
    }
    if (this.audio) this.audio.playCatch(this.mode);
  }

  _isHoldingBmxSpin(kind, input) {
    if (!kind || !input) return false;
    const rx = input.flickX || 0;
    const ry = input.flickY || 0;
    if (input.holdTrick === kind) return true;
    if (kind === 'TAILWHIP_CW') return Boolean(input.l2 && input.r2 && rx < -0.32);
    if (kind === 'TAILWHIP_CCW') return Boolean(input.l2 && input.r2 && rx > 0.32);
    if (kind === 'CRANKFLIP') return Boolean(input.l2 && input.r2 && ry < -0.32);
    if (kind === 'BARSPIN_CW') return Boolean(input.r1 && !input.l1 && ry < -0.24 && Math.abs(ry) >= Math.abs(rx) * 0.35);
    if (kind === 'BARSPIN_CCW') return Boolean(input.l1 && !input.r1 && ry < -0.24 && Math.abs(ry) >= Math.abs(rx) * 0.35);
    return false;
  }

  _stepBmxXUp(dt, input, context = 'AIR') {
    // Physics-based BMX X-Up (both directions!), 180 deg -> 250 deg Tweaking & Combos:
    //   - R1 + RS Right = CW X-Up (-180 deg), L1 + RS Right = CCW Oppo X-Up (+180 deg), or KB E / X!
    //   - Works & combos seamlessly in AIR, MANUAL (X-Up Manual!), NOSE MANUAL (X-Up Nose Manual!), GRIND (X-Up Grind!) & X-Up Ride!
    //   - Stacks cleanly with Can-Can & One-Footer (only blocked if BOTH L2 & R2 are pressed for Whip/Tuck)!
    const XUP_BASE_RAD = Math.PI;                  // 180 deg
    const XUP_MAX_RAD = (250 * Math.PI) / 180;     // 250 deg tweaked X-Up
    const ctx = typeof context === 'boolean' ? (context ? 'GROUND' : 'AIR') : context;
    const isGroundOnly = ctx === 'GROUND' || ctx === 'NOSE_MANUAL';
    const canStartFresh = ctx === 'AIR' || ctx === 'GRIND' || ctx === 'MANUAL';
    const allowTweak = ctx === 'AIR' || ctx === 'GRIND' || ctx === 'MANUAL';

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
    const bothFeet = Boolean(input && input.l2 && input.r2);
    const brake = Boolean(input && input.brake);
    const rx = (input && input.flickX) || 0;
    const ry = (input && input.flickY) || 0;
    const mag = Math.hypot(rx, ry);
    const kbCW = Boolean(input && input.airPose === 'XUP');
    const kbCCW = Boolean(input && input.airPose === 'XUP_CCW');

    const barSpinBusy = Math.abs(this.bmxTargetBarSpin || 0) > 0.01 || Math.abs(this.bmxBarSpin || 0) > 0.15;
    const otherPoseBusy = (this.bmxNoHander || 0) > 0.25 || (this.bmxOneHander || 0) > 0.25 || (this.bmxToboggan || 0) > 0.25
      || (this.bmxInvert || 0) > 0.25 || (this.bmxTurndown || 0) > 0.25 || (this.bmxLookback || 0) > 0.25
      || (this.bmxSuperman || 0) > 0.25 || (this.bmxTabletop || 0) > 0.25;
    const blocked = this.whipActive || barSpinBusy || this.fakieSliderActive;

    const announceXUp = (isCW) => {
      const base = isCW ? 'X-UP' : 'OPPO X-UP';
      const ccTag = (this.bmxCanCan || 0) > 0.45 ? (this.bmxCanCanSide > 0 ? ' OPPO CAN-CAN' : ' CAN-CAN') : '';
      if (ctx === 'GRIND' && this.grind && this.grind.typeName) {
        this.addComboTrick(`${base}${ccTag} ${this.grind.typeName}`);
      } else if (ctx === 'MANUAL') {
        this.addComboTrick(`${base}${ccTag} MANUAL`);
      } else if (ctx === 'NOSE_MANUAL') {
        this.addComboTrick(`${base}${ccTag} NOSE MANUAL`);
      } else {
        this.addComboTrick(`${base}${ccTag}`);
      }
    };

    if (blocked) {
      this.bmxXUpActive = false;
      this.bmxXUpOnGround = false;
      this.bmxXUpTweak = 0;
    } else if (canStartFresh) {
      this.bmxXUpOnGround = false;
      if (!this.bmxXUpActive && !otherPoseBusy) {
        // In Manual, rider already holds RS slightly back (ry ~ -0.35), so allow ry down to -0.68 when pulling RS Right!
        const ryOk = ctx === 'MANUAL' ? (ry > -0.68 && ry < 0.28) : (Math.abs(ry) < 0.32);
        const wantSideR = r1 && !l1 && !bothFeet && rx > 0.50 && ryOk;
        const wantSideL = l1 && !r1 && !bothFeet && rx > 0.50 && ryOk;
        if (wantSideR || wantSideL) {
          this.bmxXUpHoldTimer = (this.bmxXUpHoldTimer || 0) + dt;
          if (this.bmxXUpHoldTimer >= 0.055) {
            this.bmxXUpActive = true;
            this.bmxXUpDir = wantSideR ? -1 : 1;
            this.bmxXUpBumper = wantSideR ? 'R1' : 'L1';
            this.bmxXUpHoldTimer = 0;
            announceXUp(wantSideR);
          }
        } else {
          this.bmxXUpHoldTimer = 0;
          if (kbCW) {
            this.bmxXUpActive = true;
            this.bmxXUpDir = -1;
            this.bmxXUpBumper = 'KB_CW';
            announceXUp(true);
          } else if (kbCCW) {
            this.bmxXUpActive = true;
            this.bmxXUpDir = 1;
            this.bmxXUpBumper = 'KB_CCW';
            announceXUp(false);
          }
        }
      }

      if (this.bmxXUpActive) {
        const stillHeld = !brake && (
          (this.bmxXUpBumper === 'R1' && r1 && !l1 && !bothFeet)
          || (this.bmxXUpBumper === 'L1' && l1 && !r1 && !bothFeet)
          || (this.bmxXUpBumper === 'KB_CW' && kbCW)
          || (this.bmxXUpBumper === 'KB_CCW' && kbCCW)
        );
        if (!stillHeld) {
          this.bmxXUpActive = false;
          this.bmxXUpTweak = 0;
        } else if (allowTweak && (this.bmxXUpBumper === 'R1' || this.bmxXUpBumper === 'L1')) {
          if (mag > 0.24 && !(ctx === 'MANUAL' && Math.abs(rx) < 0.25 && ry < -0.15)) {
            const uX = rx / mag;
            const angleFromEntry = Math.acos(THREE.MathUtils.clamp(uX, -1, 1));
            const dirFactor = THREE.MathUtils.clamp((angleFromEntry - 0.14) / (Math.PI * 0.42), 0, 1);
            const magFactor = THREE.MathUtils.clamp((mag - 0.24) / 0.45, 0, 1);
            this.bmxXUpTweak = dirFactor * magFactor;
          } else {
            this.bmxXUpTweak = 0;
          }
        } else if (allowTweak) {
          this.bmxXUpTweak = THREE.MathUtils.clamp((mag - 0.20) / 0.60, 0, 1);
        } else {
          this.bmxXUpTweak = 0;
        }
      }
    } else {
      // 2-Wheel GROUND / NOSE MANUAL: keep active X-Up Ride / X-Up Nose Manual locked at +-180 deg while bumper (or E/X) stays held!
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
    const k = this.bmxXUpActive ? (isGroundOnly ? 260.0 : 210.0) : 195.0;
    const c = this.bmxXUpActive ? (isGroundOnly ? 30.0 : 25.5) : 25.0;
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

  _stepBmxTurndown(dt, input, context = 'AIR') {
    // Physics-based BMX Turndown with progressive Tweak & Overclicking (180 deg clicked -> 230 deg overclicked!):
    //   - Entry: R1 + L1 + RS Straight Down (or KB 7). Slight RS left/right bias sets Regular vs Oppo Turndown direction!
    //   - Latched while R1 + L1 (or KB 7) stays held so sweeping RS away from Down smoothly tweaks & overclicks
    //     from +-180 deg all the way to +-230 deg without switching into Lookback or Invert!
    const TD_BASE_RAD = Math.PI;                   // 180 deg crisp clicked Turndown
    const TD_MAX_RAD = (230 * Math.PI) / 180;      // 230 deg pro overclicked Turndown
    const isAir = context === 'AIR';

    if (!this.isBike) {
      this.bmxTurndownActive = false;
      this.bmxTurndownSource = '';
      this.bmxTurndownAngle = 0;
      this.bmxTurndownVel = 0;
      this.bmxTurndownOverclick = 0;
      this.bmxTurndown = 0;
      return;
    }

    const l1 = Boolean(input && input.l1);
    const r1 = Boolean(input && input.r1);
    const rx = (input && input.flickX) || 0;
    const ry = (input && input.flickY) || 0;
    const mag = Math.hypot(rx, ry);
    const kbTD = Boolean(input && input.airPose === 'TURNDOWN');

    const barSpinBusy = Math.abs(this.bmxTargetBarSpin || 0) > 0.01 || Math.abs(this.bmxBarSpin || 0) > 0.15;
    const otherPoseBusy = (this.bmxNoHander || 0) > 0.25 || (this.bmxOneHander || 0) > 0.25
      || (this.bmxToboggan || 0) > 0.25 || (this.bmxInvert || 0) > 0.25 || (this.bmxLookback || 0) > 0.25
      || (this.bmxSuperman || 0) > 0.25 || (this.bmxTabletop || 0) > 0.25;
    const blocked = !isAir || this.whipActive || this.bmxXUpActive || barSpinBusy || this.fakieSliderActive;

    let targetOverclick = 0;
    if (blocked) {
      this.bmxTurndownActive = false;
      this.bmxTurndownSource = '';
    } else {
      if (!this.bmxTurndownActive && !otherPoseBusy) {
        const wantGP = l1 && r1 && ry < -0.46 && Math.abs(rx) < 0.44;
        if (wantGP) {
          this.bmxTurndownActive = true;
          this.bmxTurndownSource = 'GP';
          // Left foot forward (getFootSign() = +1) turns bars CW / rechtsrum (-1); Right foot forward turns CCW / linksrum (+1).
          this.bmxTurndownDir = Math.abs(rx) > 0.12 ? -Math.sign(rx) : -this.getFootSign();
        } else if (kbTD) {
          this.bmxTurndownActive = true;
          this.bmxTurndownSource = 'KB';
          this.bmxTurndownDir = Math.abs(rx) > 0.12 ? -Math.sign(rx) : -this.getFootSign();
        }
      }

      if (this.bmxTurndownActive) {
        const stillHeld = (this.bmxTurndownSource === 'GP' && l1 && r1)
          || (this.bmxTurndownSource === 'KB' && kbTD);
        if (!stillHeld) {
          this.bmxTurndownActive = false;
          this.bmxTurndownSource = '';
        } else if (this.bmxTurndownSource === 'GP') {
          // Sweep RS away from Straight Down (0, -1) toward sideways/up while holding R1+L1 to tweak & overclick 180 -> 230 deg!
          if (mag > 0.24) {
            const uDown = -ry / mag; // +1 at Straight Down, 0 sideways, -1 Straight Up
            const angleFromDown = Math.acos(THREE.MathUtils.clamp(uDown, -1, 1));
            const dirFactor = THREE.MathUtils.clamp((angleFromDown - 0.18) / (Math.PI * 0.46), 0, 1);
            const magFactor = THREE.MathUtils.clamp((mag - 0.24) / 0.46, 0, 1);
            targetOverclick = dirFactor * magFactor;
          }
        } else {
          // Keyboard 7 + any Arrow/IJKL stick input smoothly tweaks & overclicks 180 -> 230 deg!
          targetOverclick = THREE.MathUtils.clamp((mag - 0.20) / 0.55, 0, 1);
        }
      }
    }

    const targetAngle = this.bmxTurndownActive
      ? this.bmxTurndownDir * (TD_BASE_RAD + targetOverclick * (TD_MAX_RAD - TD_BASE_RAD))
      : 0;

    // 2nd-order physical handlebar & body-click spring-damper (crisp muscular click to 180 deg, gnarly overclick to 230 deg, smooth unwind!)
    const k = this.bmxTurndownActive ? 195.0 : 185.0;
    const c = this.bmxTurndownActive ? 23.5 : 24.0;
    const subDt = Math.min(dt, 0.05) * 0.5;
    for (let s = 0; s < 2; s++) {
      const err = targetAngle - this.bmxTurndownAngle;
      const accel = err * k - this.bmxTurndownVel * c;
      this.bmxTurndownVel += accel * subDt;
      this.bmxTurndownAngle += this.bmxTurndownVel * subDt;
    }
    if (!this.bmxTurndownActive && Math.abs(this.bmxTurndownAngle) < 0.01 && Math.abs(this.bmxTurndownVel) < 0.06) {
      this.bmxTurndownAngle = 0;
      this.bmxTurndownVel = 0;
    }
    const absAng = Math.abs(this.bmxTurndownAngle);
    this.bmxTurndown = THREE.MathUtils.clamp(absAng / TD_BASE_RAD, 0, 1.35);
    this.bmxTurndownOverclick = THREE.MathUtils.clamp((absAng - TD_BASE_RAD) / (TD_MAX_RAD - TD_BASE_RAD), 0, 1);
  }

  _stepBmxCanCan(dt, input, context = 'AIR') {
    // BMX Can-Can & Oppo Can-Can (swing one leg OVER top tube to opposite side of frame!):
    //   - L2 + RS Right (or KB N): CAN-CAN (Left leg swings over top tube to Right side!)
    //   - R2 + RS Left (or KB O): OPPO CAN-CAN (Right leg swings over top tube to Left side!)
    //   - Works & combos seamlessly in AIR, GRIND (Can-Can Grind!), MANUAL (Can-Can Manual!) & NOSE MANUAL, and stacks with X-Up!
    if (!this.isBike || context === 'GROUND' || this.whipActive || this.bmxNoFooter > 0.2 || this.bmxSuperman > 0.2 || Math.abs(this.bmxCrankflip || 0) > 0.05) {
      this.bmxCanCan = Math.max(0, (this.bmxCanCan || 0) - dt * 11);
      if (this.bmxCanCan < 0.05) this.bmxCanCanAnnounced = false;
      return;
    }
    const l2 = Boolean(input && input.l2);
    const r2 = Boolean(input && input.r2);
    const rx = (input && input.flickX) || 0;
    const kbCC = Boolean(input && input.airPose === 'CAN_CAN');
    const kbOppoCC = Boolean(input && input.airPose === 'OPPO_CAN_CAN');
    const holdInCombo = (context === 'GRIND' || context === 'MANUAL' || context === 'NOSE_MANUAL') && this.bmxCanCan > 0.35;

    const wantL = kbCC || (l2 && !r2 && (rx > 0.34 || (holdInCombo && this.bmxCanCanSide < 0)));
    const wantR = kbOppoCC || (r2 && !l2 && (rx < -0.34 || (holdInCombo && this.bmxCanCanSide > 0)));
    const wantCC = wantL || wantR;

    if (wantL) this.bmxCanCanSide = -1;
    else if (wantR) this.bmxCanCanSide = 1;

    this.bmxCanCan = THREE.MathUtils.clamp((this.bmxCanCan || 0) + (wantCC ? 1 : -1) * dt * 10.5, 0, 1);
    if (this.bmxCanCan > 0.62 && !this.bmxCanCanAnnounced) {
      this.bmxCanCanAnnounced = true;
      const xupPre = this.bmxXUpActive ? (this.bmxXUpDir > 0 ? 'OPPO X-UP ' : 'X-UP ') : '';
      const base = this.bmxCanCanSide > 0 ? 'OPPO CAN-CAN' : 'CAN-CAN';
      if (context === 'GRIND' && this.grind && this.grind.typeName) {
        this.addComboTrick(`${xupPre}${base} ${this.grind.typeName}`, 220);
      } else if (context === 'MANUAL') {
        this.addComboTrick(`${xupPre}${base} MANUAL`, 200);
      } else if (context === 'NOSE_MANUAL') {
        this.addComboTrick(`${xupPre}${base} NOSE MANUAL`, 200);
      } else {
        this.addComboTrick(`${xupPre}${base}`, 180);
      }
    } else if (this.bmxCanCan < 0.15) {
      this.bmxCanCanAnnounced = false;
    }
  }

  _tryCopingStallOrGrind(n, collider) {
    if (!this.lastR1 || !collider || this.grindCooldown > 0) return false;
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
    const assist = THREE.MathUtils.clamp((this.settings && Number.isFinite(this.settings.transferAssist)) ? this.settings.transferAssist : 0.25, 0, 1);
    if (assist <= 0.01) {
      // 0% assist = 100% pure unassisted ballistic physics (never hijacks vel.y or vel.xz!)
      this.activeTransfer = null;
      return;
    }
    const g = this.getGravity();
    const vy = THREE.MathUtils.clamp(launchVy, 4.4, 11.4);
    this.vel.y = THREE.MathUtils.lerp(this.vel.y, vy, Math.min(1, assist * 1.25));
    const dy = this.pos.y - tf.y;
    const disc = Math.max(0.25, this.vel.y * this.vel.y + 2 * g * Math.max(-0.45, dy));
    const T = Math.max(0.26, (this.vel.y + Math.sqrt(disc)) / g);

    let reqVx = (tf.x - this.pos.x) / T;
    let reqVz = (tf.z - this.pos.z) / T;
    const reqSpd = Math.hypot(reqVx, reqVz);
    if (reqSpd > 10.5) {
      reqVx = (reqVx / reqSpd) * 10.5;
      reqVz = (reqVz / reqSpd) * 10.5;
    }
    const blend = assist * 0.78;
    this.vel.x = THREE.MathUtils.lerp(this.vel.x, reqVx, blend);
    this.vel.z = THREE.MathUtils.lerp(this.vel.z, reqVz, blend);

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
    // Use recent >45 deg ramp normal if rider popped within 0.14s of cresting onto the top lip/deck!
    const useLipGrace = n.y >= QUARTER_MAX_NY && this._recentSteepTimer > 0 && this._recentSteepNormal.y < QUARTER_MAX_NY;
    const effN = useLipGrace ? this._recentSteepNormal : n;
    const ridingUpSlope = (effN.y < 0.94 && (this.vel.y > 0.25 || curHoriz > 1.8)) || useLipGrace;
    this.activeTransfer = null;

    if (!ridingUpSlope) {
      // Flat ground / deck / grind pop
      this.airQuarterRoll = 0;
      this.vel.y = Math.max(0, this.vel.y * 0.45) + baseVy;
      return defaultName;
    }

    this._captureQuarterAirBank(effN);

    // Exact > 45 deg Quarterpipe Rule:
    //   - Any ramp steeper than 45 deg (effN.y < cos(45 deg) = 0.7071) acts as a Quarterpipe when popping at the top!
    //   - Ramps <= 45 deg (banks / rollers) launch naturally forward as a Bank / Flyout!
    const isSteepQuarter = effN.y < QUARTER_MAX_NY;
    const spd3D = this.vel.length();
    const assist = THREE.MathUtils.clamp((this.settings && Number.isFinite(this.settings.transferAssist)) ? this.settings.transferAssist : 0.25, 0, 1);
    _tmpV4.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    if (this.isFakie) _tmpV4.negate();
    const transfer = (col && assist > 0.01) ? col.findSpineOrHipTransfer(this.pos, _tmpV4, effN, this.lastSteerInput) : null;

    if (isSteepQuarter) {
      this.launchNormal.copy(effN);
      this._recentSteepTimer = 0;
      if (transfer && assist > 0.01) {
        const isSpine = transfer.kind === 'SPINE TRANSFER';
        const targetVy = isSpine
          ? Math.min(8.6, Math.max(4.8, spd3D * 0.68 + baseVy * 0.42))
          : Math.min(10.6, Math.max(5.4, spd3D * 0.80 + baseVy * 0.50));
        this._engageBallisticTransfer(transfer, targetVy);
        const popVn = this.vel.dot(effN);
        if (popVn < 0.35) this.vel.addScaledVector(effN, 0.35 - popVn);
        return defaultName === 'BUNNYHOP' || defaultName === 'OLLIE' ? transfer.kind : defaultName;
      }
      // Pop at top of ANY >45 deg ramp: stay cleanly INSIDE the quarter arc & drop right back in (unless holding Forward for Flyout)!
      const wantFlyout = (this.lastPitchInput || 0) > 0.45;
      this.vel.y = Math.min(13.2, Math.max(this.vel.y + baseVy * 0.62, spd3D * 0.88 + baseVy * 0.35));
      const hLen = Math.hypot(effN.x, effN.z);
      const nx = hLen > 1e-4 ? effN.x / hLen : 0;
      const nz = hLen > 1e-4 ? effN.z / hLen : 0;
      if (!wantFlyout) {
        this.pos.x += nx * 0.14;
        this.pos.z += nz * 0.14;
      }
      const tx = -nz, tz = nx; // Tangent parallel to coping edge (preserved for pure physical hip transfers!)
      const vTan = this.vel.x * tx + this.vel.z * tz;
      const vNorm = this.vel.x * nx + this.vel.z * nz;
      let outNorm;
      if (wantFlyout) {
        outNorm = Math.min(vNorm, -1.25);
      } else {
        // On 46..70 deg ramps, pull cleanly back into the transition so you drop right back into the ramp like a real Quarterpipe!
        const bankComp = THREE.MathUtils.clamp((effN.y - 0.18) / 0.52, 0, 1);
        const minInward = Math.max(0.42 + bankComp * 0.55, Math.min(1.65, spd3D * (0.11 + bankComp * 0.08))) * (0.72 + assist * 0.45);
        outNorm = Math.max(minInward, vNorm * (1.0 - assist * 0.45) + minInward * 0.40);
      }
      const outTan = vTan * (1.0 - assist * 0.14);
      this.vel.x = tx * outTan + nx * outNorm;
      this.vel.z = tz * outTan + nz * outNorm;
      // Never allow a mid-ramp pop to launch INTO the curved ramp surface (vel . effN < 0)!
      const popVn = this.vel.dot(effN);
      if (popVn < 0.35) {
        this.vel.addScaledVector(effN, 0.35 - popVn);
      }
      return defaultName === 'BUNNYHOP' || defaultName === 'OLLIE' ? (wantFlyout ? 'FLYOUT' : (effN.y < 0.30 ? 'VERT AIR' : 'QUARTER AIR')) : defaultName;
    }

    if (transfer && transfer.dist < 3.6 && assist > 0.01) {
      this.launchNormal.copy(effN);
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
    // True 2-stage vehicle-distinct bunnyhop:
    //   Stage 1 (RS Down pull) lifts front wheel (bmxStage1Lift 0..1), converting into full Stage-2 rear-wheel tuck height (prof.hopVy -> prof.tuckVy)!
    const wasGrind = this.state === 'GRIND';
    const prevGrind = this.grind;
    const prof = this.getProfile();
    const s = this.settings || PRESETS.realistic;
    const gravScale = Math.sqrt(this.getGravity() / GRAVITY);
    const stage1Frac = THREE.MathUtils.clamp(Math.max(this.bmxStage1Lift || 0, (charge - 0.55) / 0.45), 0, 1);
    const rawTargetVy = THREE.MathUtils.lerp(prof.hopVy * 0.86, prof.tuckVy, stage1Frac);
    const mtbReboundMult = prof.hasSuspension ? (1.0 + this.mtbPreloadBoost * 0.19) : 1.0;
    const pumpMult = 1.0 + this.hopPumpBonus * 0.13 + Math.max(0, this.bodyPumpPos) * 0.04;
    const hopMult = THREE.MathUtils.clamp(s.bmxHopPower || 1.0, 0.55, 1.55) * this.getMassMetrics().hopMult;
    const baseVy = (isNollie ? prof.hopVy * 0.90 : rawTargetVy) * pumpMult * mtbReboundMult * hopMult * gravScale;
    this.hopPumpBonus = 0;
    this.hopPumpTimer = 0;
    this.pumpPreload = 0;
    this.bmxStage1Lift = 0;
    if (prof.hasSuspension) {
      this.mtbForkVel = -Math.max(1.2, this.mtbForkComp * 14.0);
      this.mtbPreloadBoost = 0;
    }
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
    this.grindType = '';
    if (this.s3) this.s3.reset();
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
    this.airSpinSigned = 0;
    this.airStartYaw = this.yaw;
    this.quarterTurnDir = 0;
    this.quarterSteerEngaged = false;
    this.bmxIsNollie = isNollie;
    this.bmxHopPhase = 0;
    this._resetWhipPhysics();
    this.bmxBarSpin = 0;
    if (Math.abs(targetWhip) > 0) {
      this._startWhipPhysics('AIR', Math.sign(targetWhip));
      this.trickName = this.isOppoWhip ? 'OPPO TAILWHIP' : 'TAILWHIP';
    }
    this.bmxTargetBarSpin = targetBar;
    this.bmxSpinCount = 1;
    this.bmxSpinHoldKind = targetWhip < 0 && targetBar === 0 ? 'TAILWHIP_CW'
      : (targetWhip > 0 && targetBar === 0 ? 'TAILWHIP_CCW'
      : (targetBar < 0 && targetWhip === 0 ? 'BARSPIN_CW'
      : (targetBar > 0 && targetWhip === 0 ? 'BARSPIN_CCW' : '')));
    this.bmxQueuedTrick = '';
    this.bmxQueuedTrickTimer = 0;
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.tuckApplied = false;
    this.tuckAmt = 0;
    this.trickDuration = Math.abs(targetWhip) > 0 ? 0.50 : (Math.abs(targetBar) > 0 ? 0.36 : 0.46);

    this.addComboTrick(this.isFakie && resolvedName === 'BUNNYHOP' ? 'HALF CAB HOP' : resolvedName, pts);
    if (this.audio) this.audio.playPop(charge, this.mode);
  }

  _launchPop(name, targetRoll, targetYaw, pts, charge = 0.9) {
    const wasGrind = this.state === 'GRIND';
    const prevGrind = this.grind;
    const prof = this.getProfile();
    const s = this.settings || PRESETS.realistic;
    const gravScale = Math.sqrt(this.getGravity() / GRAVITY);
    const mass = this.getMassMetrics();
    const popForce = THREE.MathUtils.clamp(s.skatePopForce || 1.0, 0.55, 1.55) * mass.hopMult;
    const highMult = this.xlHighPop ? THREE.MathUtils.clamp(s.highPopMult || 1.24, 1.05, 1.48) : 1.0;
    const pumpMult = 1.0 + this.hopPumpBonus * 0.14 + Math.max(0, this.bodyPumpPos) * 0.04;
    const popSpeed = prof.hopVy * THREE.MathUtils.clamp(0.84 + charge * 0.20, 0.80, 1.15) * popForce * highMult * pumpMult * gravScale;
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
    this.grindType = '';
    if (this.s3) this.s3.reset();
      this.grindCooldown = 0.36;
    } else if (Math.abs(this.lastTriggerLean) > 0.14 && !this.activeTransfer) {
      _right.set(-Math.cos(this.yaw), 0, Math.sin(this.yaw));
      this.vel.addScaledVector(_right, this.lastTriggerLean * 2.4);
    }
    this.state = 'AIR';
    this.manualType = '';
    this.airTime = 0;
    this.coyoteTime = 0;
    // Carry pre-carve rotational momentum into conserved Skateboard airAngularMomentum!
    this.airAngularMomentum = THREE.MathUtils.clamp(this.carveWindup * 0.45, -2.6, 2.6);
    this.airYawVel = this.airAngularMomentum;
    this.airFlipVel = 0;
    this.trickName = resolvedName;
    this.trickTimer = 0;
    const flipSpdMult = THREE.MathUtils.clamp((s && s.flipSpeed) || 1.0, 0.55, 1.65) * mass.vehTrickMult;
    const scoopSpdMult = THREE.MathUtils.clamp((s && s.scoopSpeed) || 1.0, 0.55, 1.65) * mass.vehTrickMult;
    const flickInt = THREE.MathUtils.clamp(this.skateFlickIntensity || 1.0, 0.58, 1.56);
    const scoopD = THREE.MathUtils.clamp(this.skateScoopDepth || 1.0, 0.55, 1.65);
    const hasFlip = Math.abs(targetRoll) > 0.1;
    const hasShuv = Math.abs(targetYaw) > 0.1;
    const baseDur = hasFlip && hasShuv ? 0.46 : (hasFlip ? 0.42 : (hasShuv ? 0.40 : 0.36));
    const flipDur = hasFlip ? THREE.MathUtils.clamp(baseDur / (flipSpdMult * flickInt), 0.18, 0.78) : baseDur;
    const shuvDur = hasShuv ? THREE.MathUtils.clamp(baseDur / (scoopSpdMult * scoopD), 0.18, 0.78) : baseDur;
    this.trickDuration = hasFlip && hasShuv ? Math.max(flipDur, shuvDur) : (hasFlip ? flipDur : (hasShuv ? shuvDur : baseDur));
    this.targetRoll = targetRoll;
    this.targetYaw = targetYaw;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardTumblePitch = 0;
    this.boardRollVel = hasFlip ? (targetRoll / flipDur) : 0;
    this.boardYawVel = hasShuv ? (targetYaw / shuvDur) : 0;
    this.boardPitch = this.xlIsNollie ? -0.32 : 0.36;
    this.trickCaught = !hasFlip && !hasShuv;
    this.catchWindowActive = hasFlip || hasShuv;
    this.catchFoot = 'BOTH';
    this.skateCatchTimer = 0;
    this._pendingSemiCatch = false;
    this._pendingCatchFoot = 'BOTH';
    this.isMongoPush = false;
    this.skateFlipRevsDone = 0;
    this.skateShuvRevsDone = 0;
    this.airSpinAccum = 0;
    this.airSpinSigned = 0;
    this.airStartYaw = this.yaw;
    this.quarterTurnDir = 0;
    this.quarterSteerEngaged = false;

    this.addComboTrick(resolvedName, pts);
    if (this.audio) this.audio.playPop(charge, this.mode);
  }

  _stepGround(dt, input, collider) {
    this.coyoteTime = 0.14;
    const isManual = this.state === 'MANUAL';
    const isNoseManual = isManual && this.manualType === 'NOSE MANUAL';
    const n = this.groundNormal;

    // Keep persistent 3D surface-tangent forward vector strictly orthogonal to groundNormal (works 0..90 deg vert!)
    this.rideFwd.addScaledVector(n, -this.rideFwd.dot(n));
    if (this.rideFwd.lengthSq() < 1e-6) {
      this.rideFwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      this.rideFwd.addScaledVector(n, -this.rideFwd.dot(n));
      if (this.rideFwd.lengthSq() < 1e-6) {
        // Orthogonal tangent fallback on 90 deg vertical walls where yaw aligns with normal
        _tmpV2.set(Math.abs(n.y) < 0.9 ? 0 : 1, Math.abs(n.y) < 0.9 ? 1 : 0, 0);
        this.rideFwd.crossVectors(n, _tmpV2);
      }
    }
    this.rideFwd.normalize();
    _fwd.copy(this.rideFwd);
    _right.crossVectors(n, _fwd).normalize();

    // True 3D signed speed along ramp tangent (+ forward, - Freecoaster Fakie!)
    let rawAlong = this.vel.dot(_fwd);
    this.signedSpeed = rawAlong;
    this.isFakie = rawAlong < -0.35;

    // Skateboard: pressing Gas/Push while rolling backwards (Fakie) seamlessly flips heading & stance (Regular <-> Switch)
    // Never flip stance while in a Nose Manual!
    if (this.isFakie && this.mode === 'SKATE' && input.push && !isNoseManual) {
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
    this.lastPitchInput = input.pitch || 0;
    const spd3D = this.vel.length();
    const fixieSkidNow = this.mode === 'FIXIE' && Boolean(input.brake && !input.r1 && !input.l1) && !isManual && !this.isFakie && !this.whipActive && spd3D > 1.4;
    this.fixieSkidAmt += ((fixieSkidNow ? 1 : 0) - this.fixieSkidAmt) * Math.min(1, dt * 14);
    const dualTriggerSlide = (this.isBike && (input.l2Val > 0.35 && input.r2Val > 0.35) && !isManual) || fixieSkidNow;
    const trigLean = (this.isBike && !dualTriggerSlide) ? this.lastTriggerLean : 0; // Bike LT/RT bank lean (Skate uses LT/RT directly as steer!)
    this.carveLean += (steer - this.carveLean) * Math.min(1, dt * 9.5);

    const maxDelta = this.isBike
      ? THREE.MathUtils.lerp(0.46, 0.20, Math.min(1, spd3D / 14.0)) // Real BMX Streets SteerPerVelMult curve
      : THREE.MathUtils.lerp(0.50, 0.25, Math.min(1, spd3D / 11.0));
    const prof = this.getProfile();
    const s = this.settings || PRESETS.realistic;
    const g = this.getGravity();
    const truckFactor = this.mode === 'SKATE' ? (1.0 / THREE.MathUtils.clamp(s.skateTruckTightness || 1.0, 0.45, 1.65)) : 1.0;
    const bowlCarveBoost = n.y < 0.88 ? 1.28 : 1.0;
    // Real BMX Streets HandlingSettings._inputCurve (quadratic snap outSlope=2)
    const curvedSteer = this.isBike
      ? Math.sign(this.carveLean) * (1.0 - Math.pow(1.0 - Math.min(1, Math.abs(this.carveLean)), 2))
      : this.carveLean;
    const combinedSteer = THREE.MathUtils.clamp((curvedSteer + trigLean * 0.34) * truckFactor * bowlCarveBoost, -1.35, 1.35);
    const delta = combinedSteer * maxDelta;
    const activeWB = prof.wheelbase;
    const kinYawRate = -(Math.max(1.2, spd3D) / activeWB) * Math.tan(delta) * 0.84;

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
      if (this.audio) this.audio.playPush(this.mode);
    }

    if (this.fakieSliderActive) {
      this.fakieSliderTimer += dt;
      const velDir = spd3D > 0.2 ? _tmpV2.copy(this.vel).multiplyScalar(1 / spd3D) : _tmpV2.copy(this.rideFwd).negate();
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
      // Subtle rear-wheel Tailspin tap: finishes small under-rotations up to a strict 45 deg (PI/4) max!
      const MAX_TAILSPIN_RAD = Math.PI * 0.25;
      this.tailspinTimer = Math.max(0, this.tailspinTimer - dt);
      const spinDir = Math.sign(this.tailspinVel || 1);
      const steerAssist = -steer * spinDir; // >0 = steering WITH tailspin, <0 = braking tailspin
      if (steerAssist > 0.12) {
        this.tailspinVel += spinDir * steerAssist * 1.4 * dt;
        this.tailspinVel *= Math.exp(-6.5 * dt);
      } else if (steerAssist < -0.15) {
        this.tailspinVel *= Math.exp(-14.0 * dt);
      } else {
        this.tailspinVel *= Math.exp(-9.5 * dt);
      }
      this.tailspinVel = THREE.MathUtils.clamp(this.tailspinVel, -4.8, 4.8);
      const remRad = Math.max(0, MAX_TAILSPIN_RAD - this.tailspinAccum);
      const taper = remRad < 0.26 ? Math.max(0.25, remRad / 0.26) : 1.0;
      const stepAng = Math.min(remRad, Math.abs(this.tailspinVel) * taper * dt);
      this.yawRate = spinDir * (stepAng / Math.max(dt, 1e-4));
      this.tailspinAccum += stepAng;
      if (this.tailspinAccum >= 0.45 && !this.tailspinAnnounced) {
        this.tailspinAnnounced = true;
        this.addComboTrick('TAILSPIN');
      }
      if (this.tailspinAccum >= MAX_TAILSPIN_RAD - 0.002 || Math.abs(this.tailspinVel) < 0.45 || this.tailspinTimer <= 0) {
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
          const manualScale = isManual ? 0.72 : (this.isMongoPush && this.pushPhase > 0.12 && this.pushPhase < 0.78 ? 0.74 : 1.0);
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

    // Realistic BMX/Skate cornering lean (BMX Streets live sheet 02: ~18-21 deg lean, ~450ms L->R reversal)
    const clampedSigned = THREE.MathUtils.clamp(this.signedSpeed, -11.5, 11.5);
    const latAccel = clampedSigned * (-this.yawRate);
    const baseCarveRoll = this.isBike
      ? THREE.MathUtils.clamp(
          Math.atan2(latAccel * 0.52, g) * 0.72 + this.carveLean * 0.11 * (this.isFakie ? -1 : 1),
          -0.38,
          0.38
        )
      : THREE.MathUtils.clamp(
          Math.atan2(latAccel * 0.36, g) * 0.56 + this.carveLean * 0.04 * (this.isFakie ? -1 : 1),
          -0.36,
          0.36
        );
    // Bike/Skate bail & tip-over tumble recovery
    if (this.bailTimer > 0) {
      this.bailTimer = Math.max(0, this.bailTimer - dt);
      const recovering = this.bailTimer <= 0.22;
      const targetBailRoll = recovering ? 0 : (this.bailDir * 1.38);
      this.rollAngle += (targetBailRoll - this.rollAngle) * Math.min(1, dt * 11.5);
      this.bailPitch += ((recovering ? 0 : this.bailPitch) - this.bailPitch) * Math.min(1, dt * 8.0);
      this.rollVel = 0;
      this.vel.multiplyScalar(Math.exp(-4.6 * dt));
      this.yawRate *= Math.exp(-6.0 * dt);
      this.pushPhase = 0;
      this.pushTimer = 0;
      if (this.bailTimer <= 0) {
        this.bailPitch = 0;
        this.bailReason = '';
      }
    } else {
      const sliderLean = this.fakieSliderActive ? (-this.fakieSliderDir * 0.36) : 0;
      const skateTruckLean = this.mode === 'SKATE' ? (this.carveLean * 0.10 * truckFactor) : 0;
      const targetRoll = THREE.MathUtils.clamp(baseCarveRoll + trigLean * 0.22 + sliderLean + skateTruckLean + this.gyroPrecessRoll * 0.45, -0.50, 0.50);
      // Spinning wheel gyroscopic angular momentum increases high-speed roll stability naturally!
      // BMX tuned to real BMX Streets ~450ms smooth L->R carve lean reversal (sheet 02).
      const rollK = this.isBike ? 52.0 : 58.0;
      const gyroRollDamp = (this.isBike ? 10.6 : 12.0) + Math.min(5.5, Math.abs(this.wheelGyroL) * 0.24);
      const rollAcc = (targetRoll - this.rollAngle) * rollK - this.rollVel * gyroRollDamp;
      this.rollVel += rollAcc * dt;
      this.rollAngle = THREE.MathUtils.clamp(this.rollAngle + this.rollVel * dt, -0.50, 0.50);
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

    // True 2-Stage Preload Lever:
    //   - BMX/MTB: arming RS Down actively pulls the front wheel up into Stage-1 manual lift (0..0.32 rad),
    //     storing real Stage-1 pitch energy (`bmxStage1Lift`) converted into Stage-2 rear-wheel tuck on flick-up!
    //   - Skate: tail/nose crouch lever preload before pop snap!
    const armDown = this.flickState === 'ARMED_DOWN' || this.xlPopStance === 'TAIL';
    const armUp = this.flickState === 'ARMED_UP' || this.xlPopStance === 'NOSE';
    const armCharge = Math.min(1, this.flickArmTime * 4.2);
    if (this.isBike && armDown) {
      this.bmxStage1Lift = THREE.MathUtils.clamp(this.bmxStage1Lift + dt * 4.8, 0, 1);
    } else {
      this.bmxStage1Lift = Math.max(0, this.bmxStage1Lift - dt * 6.5);
    }
    const targetPreload = this.isBike
      ? (armDown ? (0.06 + 0.26 * this.bmxStage1Lift) : (armUp ? -(0.03 + 0.045 * armCharge) : 0))
      : (armDown ? 0.065 : (armUp ? -0.055 : 0));
    this.preloadPitch += (targetPreload - this.preloadPitch) * Math.min(1, dt * 16);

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
    this.revertSlip *= Math.exp(-5.4 * dt);

    if (this.kickturnTimer <= 0) {
      const isBmx = this.isBike;
      const brakeSlide = (input.brake && Math.abs(this.carveLean) > 0.25) || dualTriggerSlide;
      const baseGrip = prof.carveGrip || (isBmx ? 13.5 : 9.4);
      const isRevertScrub = Math.abs(this.revertSlip) > 0.04;
      const latGrip = this.fakieSliderActive
        ? 0.14
        : ((isManualPivotActive || this.tailspinTimer > 0)
          ? 0.22
          : (dualTriggerSlide
            ? 1.25
            : (brakeSlide
              ? baseGrip * 0.24
              : (isRevertScrub
                ? baseGrip * 0.36
                : (input.brake ? baseGrip * 0.38 : (this.isFakie ? baseGrip * 0.60 : baseGrip))))));
      this.vel.addScaledVector(_right, -vLat * Math.min(1, dt * latGrip));
      const slipScrub = (this.fakieSliderActive || isManualPivotActive || this.tailspinTimer > 0)
        ? 0.05
        : (Math.min(1.0, Math.abs(vLat) * 0.24 + this.rearSlideAmt * 0.35 + (isRevertScrub ? 0.22 : 0)) * (dualTriggerSlide ? 1.85 : (brakeSlide ? 3.2 : 0.85)));
      if (slipScrub > 0.05 && Math.abs(speedAlong) > 0.8) {
        this.vel.addScaledVector(_fwd, -Math.sign(speedAlong) * slipScrub * dt);
      }
      if (Math.abs(this.revertSlip) > 0.02 && Math.abs(vLat) > 0.30) {
        // revertSlip carries the signed angle from rideFwd -> vel around +n, so +revD reverts rideFwd cleanly back toward travel!
        const revD = this.revertSlip * Math.min(1, dt * 5.2);
        _qRotN.setFromAxisAngle(n, revD);
        this.rideFwd.applyQuaternion(_qRotN).normalize();
        if (Math.hypot(this.rideFwd.x, this.rideFwd.z) > 0.2) {
          this.yaw = Math.atan2(this.rideFwd.x, this.rideFwd.z);
        }
      }
    }

    // Vehicle-distinct Pedal / Push acceleration & Momentum-based BMX Fakie Kickturn
    const pushMult = THREE.MathUtils.clamp(s.pushPower || 1.0, 0.55, 1.65);
    const globalSpeedCap = THREE.MathUtils.clamp(s.maxSpeed || MAX_PUMP_SPEED, 9.0, 24.0);
    const maxPush = Math.min(globalSpeedCap, prof.maxPushSpeed * pushMult);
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
      if (this.audio) this.audio.playPop(0.55, this.mode);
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
    } else if (isNoseManual) {
      // Nose Manual: rear wheel is in the air -> pressing Gas/Pedal does NOTHING (no drive, no fakie kickturn, no sound)!
      this.pushPhase = 0;
      this.pushTimer = 0;
      this.isMongoPush = false;
    } else if (this.isFakie) {
      // BMX Rear Hub Physics: Cassette requires back-pedaling in fakie (instant pedal pressure kick-out!) vs Freecoaster silent coasting!
      const isCassette = this.isBike && this.mode !== 'FIXIE' && (s.bmxHubType !== 'freecoaster');
      if (isCassette) {
        this.bmxFakiePedalPhase -= Math.abs(rawAlong) * dt * 4.8;
        this.vel.multiplyScalar(Math.exp(-0.04 * dt)); // Realistic greased cassette back-pedal drag
      }
      if (this.isBike && input.push) {
        const fakieSpd = Math.abs(rawAlong);
        const hubKickBoost = isCassette ? 1.18 : 1.0; // Cassette pedal-pressure gives snappier fakie kickturn!
        const frac = THREE.MathUtils.clamp((fakieSpd * hubKickBoost) / 3.2, 0.24, 1.0);
        this.kickturnTargetAngle = frac * Math.PI;
        this.kickturnDur = (0.18 + frac * 0.26) / (isCassette ? 1.12 : 1.0);
        this.kickturnTimer = this.kickturnDur;
        this.kickturnDir = Math.abs(steer) > 0.12 ? -Math.sign(steer) : -1;
        this.showBanner(frac >= 0.85 ? (isCassette ? 'PEDAL-PRESSURE 180' : 'KICKTURN 180') : 'KICKTURN');
        if (this.audio) this.audio.playPush(this.mode);
      }
      this.pushPhase = 0;
      this.pushTimer = 0;
    } else {
      const wantMongo = !this.isBike && Boolean(input.mongoPush);
      const wantPush = Boolean(input.push) || wantMongo;
      if (wantPush && !isManual && this.pushCooldown <= 0 && speedAlong < maxPush) {
        // Freecoaster has a tiny initial pedal-engagement slack (~0.06s) vs Cassette instant snap!
        // Mongo push takes slightly longer (0.64s vs 0.58s) due to 2-step front-foot return & weight shift!
        this.isMongoPush = wantMongo;
        this.pushDuration = this.isBike ? 0.66 : (wantMongo ? 0.64 : 0.58); // Real BMX Streets sheet 01: ~0.68 s/rev sprint
        this.pushTimer = this.pushDuration;
        this.pushCooldown = this.isBike ? 0.56 : (wantMongo ? 0.68 : 0.62);
        if (this.audio) this.audio.playPush(this.mode);
      }
      if (!isManual && this.pushTimer > 0) {
        this.pushTimer = Math.max(0, this.pushTimer - dt);
        const dur = this.pushDuration || (this.isBike ? 0.66 : 0.58);
        this.pushPhase = 1.0 - this.pushTimer / dur;
        const fcSlack = (this.isBike && s.bmxHubType === 'freecoaster' && this.mode !== 'FIXIE') ? 0.10 : 0.0;
        const skateDrive = !this.isBike && (this.isMongoPush
          ? (this.pushPhase > 0.20 && this.pushPhase < 0.62)
          : (this.pushPhase > 0.22 && this.pushPhase < 0.64));
        if ((this.isBike && this.pushPhase > fcSlack) || skateDrive) {
          let gearTopMult = 1.0;
          let gearAccelMult = 1.0;
          if (this.mode === 'BMX' || this.mode === 'BMX24') {
            const fT = this.mode === 'BMX24' ? (s.bmx24FrontTeeth ?? 25) : (s.bmxFrontTeeth ?? 25);
            const rT = this.mode === 'BMX24' ? (s.bmx24RearTeeth ?? 9) : (s.bmxRearTeeth ?? 9);
            const relRatio = (fT / Math.max(1, rT)) / (25 / 9);
            gearTopMult = THREE.MathUtils.clamp(Math.pow(relRatio, 0.28), 0.86, 1.16);
            gearAccelMult = THREE.MathUtils.clamp(1.0 / Math.pow(relRatio, 0.30), 0.86, 1.16);
          }
          const effMaxPush = maxPush * gearTopMult;
          const headroom = Math.max(0, effMaxPush - Math.max(0, speedAlong));
          const mongoEff = this.isMongoPush ? 0.94 : 1.0;
          // Two-lobe pedal downstroke power pulse on BMX (sheet 01 standing sprint cadence!)
          const downstrokePulse = this.isBike ? (0.78 + 0.44 * Math.abs(Math.sin(this.pushPhase * Math.PI * 2))) : 1.0;
          const accel = (headroom * 1.15 + 2.35) * this.getMassMetrics().accelMult * gearAccelMult * mongoEff * downstrokePulse;
          this.vel.addScaledVector(_fwd, accel * dt);
        }
      } else {
        this.pushPhase = 0;
        this.isMongoPush = false;
      }
    }

    // Brake / Powerslide (BMX Streets sheet 08: ~1.0s smooth controlled stop)
    if (input.brake) {
      this.vel.multiplyScalar(Math.exp((this.isBike ? -3.4 : -3.8) * dt));
    }

    // Slope gravity projected onto 3D surface tangent plane (heavier total mass carries slightly stronger downhill drive!)
    const gDotN = -g * n.y;
    const massSlope = this.getMassMetrics();
    _slopeVec.set(-gDotN * n.x, -g - gDotN * n.y, -gDotN * n.z);
    const slopeDrive = _slopeVec.y < 0 ? massSlope.slopeGravMult : (1.0 / massSlope.slopeGravMult);
    this.vel.addScaledVector(_slopeVec, dt * slopeDrive);

    // Realistic Body Up/Down Compression & Rhythmic Pumping via Left Stick Y (input.pitch: -1 = crouch, +1 = extend!)
    // Ignore keyboard W-as-gas pitch when in a Nose Manual so pressing Gas does nothing at all!
    const rawPumpPitch = (isNoseManual && input.push && !input.hasGamepad) ? 0 : (input.pitch || 0);
    const targetBodyPump = THREE.MathUtils.clamp(rawPumpPitch, -1, 1);
    const prevBodyPump = this.bodyPumpPos;
    this.bodyPumpPos += (targetBodyPump - this.bodyPumpPos) * Math.min(1, dt * 13);
    this.bodyPumpVel = (this.bodyPumpPos - prevBodyPump) / Math.max(dt, 0.004);

    // Charge elastic leg compression when crouching down; convert into explosive up-pump on active crouch -> extend!
    if (this.bodyPumpPos < -0.18 || (input.crouch && !this.prevPumpHeld)) {
      this.pumpPreload = Math.min(1.0, this.pumpPreload + Math.max(0.35, Math.abs(this.bodyPumpPos)) * dt * 3.8);
    } else {
      this.pumpPreload = Math.max(0, this.pumpPreload - dt * 1.9);
    }
    // Deliberate timed pump trigger with anti-spam 0.45s cooldown!
    const pumpBtnNow = Boolean(input.pump);
    if (pumpBtnNow && !this.prevPumpHeld && this.pumpCooldown <= 0) {
      this.pumpPulseTimer = 0.26;
      this.pumpCooldown = 0.45;
    }
    this.prevPumpHeld = pumpBtnNow;
    if (this.pumpPulseTimer > 0) this.pumpPulseTimer = Math.max(0, this.pumpPulseTimer - dt);

    if (this.hopPumpTimer > 0) {
      this.hopPumpTimer = Math.max(0, this.hopPumpTimer - dt);
      if (this.hopPumpTimer <= 0) this.hopPumpBonus = 0;
    }
    if ((this.bodyPumpVel > 1.0 && this.bodyPumpPos > -0.15) || (targetBodyPump > 0.45 && this.pumpPreload > 0.12)) {
      this.hopPumpBonus = Math.max(this.hopPumpBonus, Math.min(1.0, 0.35 + this.pumpPreload * 0.65));
      this.hopPumpTimer = 0.38;
    }

    // 1) True Transition & Concave Bowl Pumping (BMX Streets / Skater XL feel):
    //    - Holding Crouch / Pump / Stick-Down while dropping down a transition or compressing through a concave curve builds smooth, natural flow!
    //    - Rhythmic crouch -> extend gives an extra pro-pump surge!
    const slopeSteep = 1.0 - n.y;
    const isDownslope = this.vel.y < -0.05;
    const hasConcaveCurve = this.centripetalG > 0.45;
    const pumpableTerrain = hasConcaveCurve || (slopeSteep > 0.03 && isDownslope);
    const pumpPower = THREE.MathUtils.clamp(s.pumpPower || 1.05, 0.40, 1.80);
    const holdingPumpCrouch = Boolean(input.crouch || input.pump || (input.pitch || 0) < -0.22);
    const activeExtendPump = (this.bodyPumpVel > 0.35 && this.pumpPreload > 0.06) || (this.pumpPulseTimer > 0 && pumpableTerrain);
    const activePump = pumpableTerrain && (holdingPumpCrouch || activeExtendPump);
    const maxPumpCap = Math.min(globalSpeedCap * 1.18, prof.maxPumpSpeed * (0.88 + pumpPower * 0.22));
    if (activePump && this.bailTimer <= 0) {
      const curSpd = this.vel.length();
      if (curSpd > 0.5 && curSpd < maxPumpCap) {
        const dirSign = speedAlong >= 0 ? 1 : -1;
        const holdFactor = activeExtendPump
          ? (0.95 + this.pumpPreload * 0.95 + Math.min(0.45, Math.max(0, this.bodyPumpVel) * 0.14))
          : 0.88;
        const rhythmMult = holdFactor * pumpPower;
        const slopeTerm = isDownslope ? (Math.min(1.20, slopeSteep * 2.15) * 10.6) : 0;
        const centTerm = hasConcaveCurve ? (Math.min(1.45, this.centripetalG * 0.12) * 8.6) : 0;
        const pumpAccel = (slopeTerm + centTerm) * rhythmMult;
        this.vel.addScaledVector(_fwd, dirSign * pumpAccel * dt);
        this.pumpBoost = Math.min(1, this.pumpBoost + dt * 4.2);
        if (activeExtendPump) this.pumpPreload = Math.max(0, this.pumpPreload - dt * 1.4);
      }
    }

    // 2) Carve Pumping & Flat LS Down->Up Surge (matches live BMX Streets sheet 08: crouch->extend generates real flow!)
    const carveMag = Math.min(1.0, Math.max(Math.abs(this.carveLean), Math.abs(this.rollAngle) * 1.6));
    const pumpMotion = Math.min(1.5, Math.abs(this.bodyPumpVel) * 0.34 + (this.hopPumpTimer > 0.15 ? 0.50 : 0));
    if (carveMag > 0.24 && pumpMotion > 0.25 && !isManual && this.bailTimer <= 0) {
      const curSpd = this.vel.length();
      const carveCap = maxPush * 1.16;
      if (curSpd > 0.8 && curSpd < carveCap) {
        const dirSign = speedAlong >= 0 ? 1 : -1;
        const headroom = Math.max(0.15, (carveCap - curSpd) / carveCap);
        const carveAccel = carveMag * pumpMotion * 4.3 * pumpPower * (0.45 + headroom * 0.85);
        this.vel.addScaledVector(_fwd, dirSign * carveAccel * dt);
        this.pumpBoost = Math.min(1, this.pumpBoost + dt * 2.5);
      }
    } else if (this.isBike && !isManual && this.bailTimer <= 0 && this.bodyPumpVel > 1.2 && this.pumpPreload > 0.16) {
      const curSpd = this.vel.length();
      const flatCap = maxPush * 1.06;
      if (curSpd > 0.6 && curSpd < flatCap) {
        const dirSign = speedAlong >= 0 ? 1 : -1;
        const flatPumpAccel = Math.min(5.2, (1.8 + this.pumpPreload * 3.0) * pumpPower);
        this.vel.addScaledVector(_fwd, dirSign * flatPumpAccel * dt);
        this.pumpBoost = Math.min(1, this.pumpBoost + dt * 3.2);
      }
    }

    // Vehicle-distinct rolling resistance scaled by total mass momentum inertia!
    // Ultra-low friction on curved transitions/bowls (n.y < 0.88) preserves full miniramp & bowl flow!
    const dragMult = THREE.MathUtils.clamp(s.rollingDrag || 1.0, 0.35, 2.0) * prof.rollingDrag * massSlope.dragMult;
    const baseFric = this.matType === 2 ? 2.2 : (isManual ? 0.28 : (n.y < 0.88 ? 0.015 : 0.098));
    this.vel.multiplyScalar(Math.exp(-baseFric * dragMult * dt));

    // Real spinning-wheel gyroscopics, quadratic aero drag, centrifugal cornering scrub & weight transfer!
    this._stepWheelAndForceDynamics(dt, input, prof, true, isManual, n);

    // Substepped 3D integration + TRUE Wheel-Curvature Sphere Collision
    _prevPos.copy(this.pos);
    const wheelRadius = prof.wheelRadius;
    const stepLen = this.vel.length() * dt;
    const maxSubStep = Math.max(0.06, wheelRadius * 0.72);
    const subSteps = Math.max(1, Math.min(6, Math.ceil(stepLen / maxSubStep)));
    const subDt = dt / subSteps;
    let wallN = null;
    for (let sIdx = 0; sIdx < subSteps; sIdx++) {
      this.pos.addScaledVector(this.vel, subDt);
      const wn = collider.resolveWheelCollision(this.pos, n, wheelRadius, n.y >= 0.94);
      if (wn) {
        wallN = wn;
        const vn = this.vel.dot(wn);
        if (vn < 0) {
          const preSpd = this.vel.length();
          const impactCos = preSpd > 0.05 ? (-vn) / preSpd : 1.0;
          this.vel.addScaledVector(wn, -vn);
          // Only trigger hard brick-wall slam on flat ground against true walls (NEVER kill transition speed!)
          if (n.y >= 0.94 && impactCos > 0.72) {
            if (preSpd > 8.2 && impactCos > 0.78 && this.bailTimer <= 0) {
              this._triggerBail('WALL SLAM', this.carveLean >= 0 ? 1 : -1, Math.min(1, (preSpd - 6.5) / 5.5));
            }
            this.vel.multiplyScalar(0.18);
            break;
          }
        }
      }
    }

    // 3D Surface-Normal tracking with concave-transition curve anticipation:
    // Smoothly catches curved quarterpipe/bowl/miniramp transitions on BOTH Skateboards & Bikes at any speed!
    const probeStart = n.y > 0.90 ? Math.max(0.24, wheelRadius * 1.10) : 0.78;
    const curSpdPre = this.vel.length();
    const moveDir = curSpdPre > 0.4 ? _tmpV4.copy(this.vel).multiplyScalar(1 / curSpdPre) : null;
    let hit = collider.sampleAlongNormal(this.pos, n, 1.45, probeStart, moveDir);
    if (!hit && n.y > 0.82) {
      const flatHit = collider.sampleGround(this.pos.x, this.pos.y + Math.max(0.18, wheelRadius * 1.05), this.pos.z, 1.45);
      if (flatHit) {
        const fh = this._flatHitOut;
        fh.point.set(this.pos.x, flatHit.y, this.pos.z);
        fh.y = flatHit.y;
        fh.normal.copy(flatHit.normal);
        fh.matType = flatHit.matType;
        hit = fh;
      }
    }

    // Track recent >45 deg ramp normal (0.14s lip-grace) so popping right at the crest of any >45 deg ramp works as a Quarterpipe!
    if (n.y < QUARTER_MAX_NY && this.vel.y > 0.25) {
      this._recentSteepNormal.copy(n);
      this._recentSteepTimer = 0.14;
    }

    // Ledge / Sharp Convex Edge Separation:
    // A rolling bike/board has real horizontal inertia — it must NEVER snap/teleport vertically down a ledge drop
    // or glue magnetically down a sharp convex cliff! Concave transitions (flat -> quarterpipe UP) & quarterpipe crests are preserved.
    const curSpd3D = this.vel.length();
    let rolledOffLedge = false;
    if (hit && n.y > 0.72) {
      const dropAlongN = (this.pos.x - hit.point.x) * n.x + (this.pos.y - hit.point.y) * n.y + (this.pos.z - hit.point.z) * n.z;
      const maxAttachDrop = n.y > 0.85 ? 0.14 : 0.24;
      const velDotNewN = curSpd3D > 0.4 ? (this.vel.dot(hit.normal) / curSpd3D) : 0;
      // Convex downward kink from a flat/gentle deck onto a steep drop-off (surface tilts AWAY in travel direction!)
      const sharpConvexEdge = velDotNewN > 0.15 && hit.normal.y < n.y - 0.18 && (
        (hit.normal.y < 0.72 && curSpd3D > 2.2) ||
        (hit.normal.y < 0.45 && curSpd3D > 1.2)
      );
      if (dropAlongN > maxAttachDrop || sharpConvexEdge) {
        hit = null;
        rolledOffLedge = true;
      }
    }

    if (hit) {
      // Natural convex coping lip separation for ANY ramp steeper than 45 deg (n.y < cos(45 deg) = 0.7071)!
      // Gentle banks <= 45 deg roll smoothly over onto the deck unless the rider pops!
      const convexLipCrest = (n.y < QUARTER_MAX_NY && hit.normal.y > 0.82 && (hit.normal.y - n.y) > 0.16 && this.vel.y > 1.40);
      const hitFlatDeckFromTrans = (n.y < QUARTER_MAX_NY && hit.normal.y > 0.90 && this.vel.y > 0.05);
      const wantRollOntoDeck = (input.pitch || 0) > 0.48;
      const crestingLip = (convexLipCrest || hitFlatDeckFromTrans) && !wantRollOntoDeck && this.vel.y > 1.25 && curSpd3D > 1.6;
      if (crestingLip) {
        this._launchVertAir(n, collider, hit.point.y + 0.04);
      } else if (hitFlatDeckFromTrans && !wantRollOntoDeck) {
        // Low-speed coping reach without holding Forward: stay inside transition and let gravity roll rider back down fakie!
        this.pos.copy(_prevPos);
        this.vel.multiplyScalar(-0.18);
        this.groundNormal.copy(n);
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

        // Dual-Contact Independent Front & Rear Wheel/Truck Ground Probes (uses prof.halfWB + feeds MTB bump excitation!)
        const halfWB = prof.halfWB;
        _tmpV.copy(this.pos).addScaledVector(this.rideFwd, halfWB);
        const fWheel = collider.sampleWheelContact(_tmpV, hit.normal, 0.55, 0.36);
        _tmpV.copy(this.pos).addScaledVector(this.rideFwd, -halfWB);
        const rWheel = collider.sampleWheelContact(_tmpV, hit.normal, 0.55, 0.36);
        this.frontWheelGround = Boolean(fWheel && Math.abs(fWheel.height) < 0.24);
        this.rearWheelGround = Boolean(rWheel && Math.abs(rWheel.height) < 0.24);
        if (fWheel && rWheel) {
          const fH = THREE.MathUtils.clamp(fWheel.height, -0.22, 0.22);
          const rH = THREE.MathUtils.clamp(rWheel.height, -0.22, 0.22);
          if (this._hasPrevWheelH && prof.hasSuspension) {
            this._frontBumpVel = THREE.MathUtils.clamp((fH - this._prevFWheelH) / Math.max(dt, 0.004), -4.5, 4.5);
            this._rearBumpVel = THREE.MathUtils.clamp((rH - this._prevRWheelH) / Math.max(dt, 0.004), -4.5, 4.5);
          }
          this._prevFWheelH = fH;
          this._prevRWheelH = rH;
          this._hasPrevWheelH = true;
          const rawPitch = THREE.MathUtils.clamp(Math.atan2(fH - rH, halfWB * 2), -0.36, 0.36);
          this.wheelSlopePitch += (rawPitch - this.wheelSlopePitch) * Math.min(1, dt * 18);
          const sag = THREE.MathUtils.clamp((fH + rH) * 0.45, -0.02, 0.055);
          this.wheelSagY += (sag - this.wheelSagY) * Math.min(1, dt * 18);
        } else if (!this.frontWheelGround && this.rearWheelGround && hit.normal.y > 0.82 && curSpd3D > 0.6 && !isManual) {
          // Front wheel is already hanging past a ledge edge while rear wheel is still on top -> authentic front-first nose dip!
          const dipTarget = -THREE.MathUtils.clamp(0.18 - curSpd3D * 0.010, 0.06, 0.20);
          this.wheelSlopePitch += (dipTarget - this.wheelSlopePitch) * Math.min(1, dt * 14);
          this._hasPrevWheelH = false;
        } else {
          this._hasPrevWheelH = false;
          this.wheelSlopePitch *= Math.exp(-12 * dt);
          this.wheelSagY *= Math.exp(-12 * dt);
        }
      }
    } else {
      // Rolled straight past the coping edge of a 90 deg vert wall, quarterpipe, or spine -> pure momentum (NO auto-hop!)
      if (!rolledOffLedge && n.y < 0.86 && this.vel.y > 1.75) {
        this._launchVertAir(n, collider, this.pos.y + 0.02);
      } else {
        this.launchNormal.copy(n.y < 0.80 ? n : _up);
        this.state = 'AIR';
        this.airTime = 0;
        this.manualType = '';
        this.tuckApplied = false;
        // Rolling off a ledge/drop: preserve horizontal inertia & apply real front-wheel-first gravity torque (slower = more nose dip!)
        const invMassI = 1.0 / Math.max(0.75, prof.spinInertia || 1.0);
        const rollPitchKick = -THREE.MathUtils.clamp((0.45 + 1.55 / Math.max(1.5, curSpd3D)) * 0.62 * invMassI, 0.28, 1.35);
        this.vehiclePitchVel = isManual ? 0.15 : rollPitchKick;
        this.ledgeDropFlag = true;
        this.ledgeRollOffTimer = 0.28;
      }
    }

    // Real local-frame linear acceleration for independent rider mass-spring inertia!
    const invDtA = 1 / Math.max(dt, 0.004);
    const dvX = (this.vel.x - this._prevStepVel.x) * invDtA;
    const dvY = (this.vel.y - this._prevStepVel.y) * invDtA;
    const dvZ = (this.vel.z - this._prevStepVel.z) * invDtA;
    const rawAccFwd = THREE.MathUtils.clamp(dvX * _fwd.x + dvY * _fwd.y + dvZ * _fwd.z, -24, 24);
    const rawAccLat = THREE.MathUtils.clamp(dvX * _right.x + dvY * _right.y + dvZ * _right.z, -24, 24);
    this.accelFwd += (rawAccFwd - this.accelFwd) * Math.min(1, dt * 16);
    this.accelLat += (rawAccLat - this.accelLat) * Math.min(1, dt * 16);
    this._prevStepVel.copy(this.vel);

    // Auto-Balanced Manual / Nose Manual (always held smoothly without balance bar or loop-out bails)
    if (isManual) {
      const mSign = this.manualType === 'MANUAL' ? 1 : -1;
      const manStickY = (this.mode === 'SKATE' && input.hasGamepad)
        ? (this.manualType === 'NOSE MANUAL' ? this.footStickFront.y : this.footStickBack.y)
        : input.flickY;
      const sweetPitch = (this.isBike ? (mSign > 0 ? 0.42 : -0.34) : mSign * 0.22) + this.wheelSlopePitch * 0.42;
      const inertiaTorque = THREE.MathUtils.clamp(accelAlong * 0.018, -0.07, 0.07);
      const subtleBreath = Math.sin(this._simTime * 2.4) * 0.012;
      const targetPitch = THREE.MathUtils.clamp(sweetPitch + inertiaTorque + subtleBreath, this.isBike ? -0.44 : -0.36, this.isBike ? 0.54 : 0.36);
      const pAcc = (targetPitch - this.manualPitch) * 32.0 - this.manualPitchVel * 11.2;
      this.manualPitchVel += pAcc * dt;
      this.manualPitch = THREE.MathUtils.clamp(this.manualPitch + this.manualPitchVel * dt, this.isBike ? -0.46 : -0.38, this.isBike ? 0.56 : 0.38);
      this.manualBalance = 0;

      this.boardPitch = THREE.MathUtils.clamp(this.manualPitch, -0.52, 0.58);
      const comboTweakingManual = this.isBike && (
        this.bmxXUpActive
        || (this.bmxCanCan || 0) > 0.20
        || Boolean((input.r1 || input.l1 || input.l2 || input.r2) && Math.abs(input.flickX || 0) > 0.30)
      );
      const stickInReleaseZone = this.manualType === 'MANUAL'
        ? (comboTweakingManual ? (manStickY > 0.16) : (manStickY > -0.05))
        : (comboTweakingManual ? (manStickY < -0.16) : (manStickY < 0.05));
      if (!input.manual && stickInReleaseZone) {
        this.manualReleaseTimer += dt;
      } else {
        this.manualReleaseTimer = 0;
      }
      if (this.state === 'MANUAL' && (Math.hypot(this.vel.x, this.vel.z) < 0.35 || (!input.manual && this.manualReleaseTimer >= 0.12))) {
        this.manualExitHopKind = this.manualType === 'MANUAL' ? 'MANUAL' : 'NOSE';
        this.manualExitHopTimer = 0.20;
        this.state = 'GROUND';
        this.manualType = '';
        this.manualPitchVel = 0;
        this.manualPivotVel = 0;
        this.manualBalance = 0;
        this.manualReleaseTimer = 0;
      }
    } else if (this.tailspinTimer > 0) {
      const spinFrac = THREE.MathUtils.clamp(Math.abs(this.tailspinVel) / 4.0, 0.35, 1.0);
      const targetTailPitch = 0.24 * spinFrac;
      this.boardPitch += (targetTailPitch - this.boardPitch) * Math.min(1, dt * 16);
    } else if (this.kickturnTimer <= 0 && this.footjamWhipTimer <= 0) {
      this.manualPitch *= Math.exp(-14 * dt);
      this.manualPitchVel *= Math.exp(-14 * dt);
      this.manualBalance *= Math.exp(-12 * dt);
      // Couple live MTB suspension fork compression into chassis dive pitch!
      const suspPitch = prof.hasSuspension ? -Math.atan2(this.mtbForkComp - this.mtbRearComp, prof.wheelbase) : 0;
      const targetGroundPitch = this.wheelSlopePitch * 0.65 + this.preloadPitch + suspPitch + (this.bailTimer > 0 ? this.bailPitch * 0.4 : 0);
      // Smooth rear-wheel-first landing settle (~100 ms ba-dum touchdown instead of 1-frame nose slam!)
      const pitchSettleRate = this.rearLandSettle > 0 ? 11.5 : 16;
      this.boardPitch += (targetGroundPitch - this.boardPitch) * Math.min(1, dt * pitchSettleRate);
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
    const groundCtx = isManual ? (this.manualType === 'NOSE MANUAL' ? 'NOSE_MANUAL' : 'MANUAL') : 'GROUND';
    this._stepBmxXUp(dt, input, groundCtx);
    this._stepBmxTurndown(dt, input, groundCtx);
    this._stepBmxCanCan(dt, input, groundCtx);
    this.bmxNoHander *= Math.exp(-14 * dt);
    this.bmxOneHander *= Math.exp(-14 * dt);
    this.bmxLookback *= Math.exp(-14 * dt);
    this.bmxDumpedSpin *= Math.exp(-14 * dt);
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
    this.airSpinAccum = 0;
    this.airSpinSigned = 0;
    this.airStartYaw = this.yaw;
    this.quarterTurnDir = 0;
    this.quarterSteerEngaged = false;
    this.manualType = '';
    this.tuckApplied = false;
    this._captureCarveAngularMomentum(this.isBike ? 1.0 : 0.45);
    this.airFlipVel = 0;
    this.pos.y = Math.max(this.pos.y, minY);

    // Pure momentum launch off coping lip (ZERO artificial automatic hop/boost; zero-GC scratch vector!)
    const assist = THREE.MathUtils.clamp((this.settings && Number.isFinite(this.settings.transferAssist)) ? this.settings.transferAssist : 0.25, 0, 1);
    _tmpV4.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    if (this.isFakie) _tmpV4.negate();
    const transferTarget = assist > 0.01 ? collider.findSpineOrHipTransfer(this.pos, _tmpV4, n, this.lastSteerInput) : null;

    if (transferTarget && this.vel.y > 2.8 && assist > 0.01) {
      const trueVy = Math.min(11.0, Math.max(2.8, this.vel.y));
      this._engageBallisticTransfer(transferTarget, trueVy);
      this.addComboTrick(transferTarget.kind);
    } else {
      // Pure Vert / Quarterpipe Air: stay cleanly INSIDE the transition arc unless holding Forward (Flyout)!
      const wantFlyout = (this.lastPitchInput || 0) > 0.45;
      this.vel.y = Math.min(13.2, Math.max(0, this.vel.y));
      const hLen = Math.hypot(n.x, n.z);
      const nx = hLen > 1e-4 ? n.x / hLen : 0;
      const nz = hLen > 1e-4 ? n.z / hLen : 0;
      if (!wantFlyout) {
        this.pos.x += nx * 0.12;
        this.pos.z += nz * 0.12;
      }
      const tx = -nz, tz = nx;
      const vTan = this.vel.x * tx + this.vel.z * tz;
      const vNorm = this.vel.x * nx + this.vel.z * nz;
      let outNorm;
      if (wantFlyout) {
        outNorm = Math.min(vNorm, -1.15);
      } else {
        const minInward = Math.max(0.28, Math.min(0.95, spd3D * 0.08)) * (0.65 + assist * 0.55);
        outNorm = Math.max(minInward, vNorm * (1.0 - assist * 0.45) + minInward * 0.35);
      }
      const outTan = vTan * (1.0 - assist * 0.14);
      this.vel.x = tx * outTan + nx * outNorm;
      this.vel.z = tz * outTan + nz * outNorm;
      if (this.vel.y > 2.8) {
        this.addComboTrick(wantFlyout ? 'FLYOUT' : (n.y < 0.30 ? 'VERT AIR' : 'QUARTER AIR'));
      }
    }
  }

  _finishLanding(hitPoint, hitNormal, matType) {
    // Capture TRUE perpendicular impact speed BEFORE projecting velocity onto hitNormal!
    // Dropping smoothly down a 90 deg vert wall has ~0 normalImpactSpd (zero false slam/bottom-out!)
    const normalImpactSpd = Math.max(0, -this.vel.dot(hitNormal));
    const impact = normalImpactSpd / 9.0;
    const preLandFlipRem = Math.abs(_wrapPi(this.bmxFlipPitch));
    const preLandBoardRollRem = Math.abs(_wrapPi(this.boardRoll));
    const preLandBarRem = Math.abs(_wrapPi(this.bmxBarSpin));
    const preLandTrickCaught = this.trickCaught;
    const preLandWhipActive = this.isBike && this.whipActive && this.whipMode === 'AIR';
    const preLandWasWhip = preLandWhipActive || Boolean(this.isBike && this.bmxWhipInAir);
    const preLandWhipRem = preLandWhipActive ? _wrapPi(this.bmxTailwhip) : 0;
    const preLandWhipAbsRem = Math.abs(preLandWhipRem);
    const inp = this.lastInput;
    const wantFootjamCarry = preLandWhipActive && hitNormal.y > 0.72 && Boolean(inp && inp.brake) && preLandWhipAbsRem > 0.55;
    // Under-/over-rotated Air Tailwhip (e.g. 340 deg -> 20 deg short, up to +-60 deg):
    // Both wheels touch down simultaneously and the ENTIRE BMX lands visibly skewed by the remaining rear-frame angle!
    const whipCrookedLand = preLandWhipActive && !wantFootjamCarry && preLandWhipAbsRem > 0.035 && preLandWhipAbsRem <= 1.05;
    const whipCrashMidSpin = preLandWhipActive && !wantFootjamCarry && preLandWhipAbsRem > 1.05;
    const whipSkewYaw = whipCrookedLand
      ? preLandWhipRem
      : (whipCrashMidSpin ? THREE.MathUtils.clamp(preLandWhipRem, -1.02, 1.02) : 0);
    const preLandSpd = Math.hypot(this.vel.x, this.vel.z);
    const s = this.settings || PRESETS.realistic;
    const bailSens = (s && s.bailsEnabled && Number.isFinite(s.bailSensitivity)) ? s.bailSensitivity : 0;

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

    // Real Bail Evaluation BEFORE wiping trick/flip angles!
    let bailedOnLanding = false;
    if (bailSens > 0.05) {
      const flipThresh = THREE.MathUtils.lerp(1.95, 1.05, bailSens);
      if (this.isBike && preLandFlipRem > flipThresh) {
        bailedOnLanding = this._triggerBail('UNDERSPUN FLIP', 1, 0.92);
      } else if (whipCrashMidSpin && bailSens > 0.12) {
        bailedOnLanding = this._triggerBail('UNDERSPUN WHIP', Math.sign(preLandWhipRem || 1), 0.74);
      } else if (!this.isBike && !preLandTrickCaught && preLandBoardRollRem > THREE.MathUtils.lerp(1.45, 0.72, bailSens)) {
        const strictCatch = s.manualCatchMode === 'manual' || bailSens >= 0.55;
        if (strictCatch) {
          bailedOnLanding = this._triggerBail('MISSED CATCH', this.boardRoll >= 0 ? 1 : -1, 0.76);
        }
      } else if (this.isBike && !preLandTrickCaught && preLandBarRem > 1.15 && bailSens >= 0.65) {
        bailedOnLanding = this._triggerBail('MISSED BARSPIN', 1, 0.68);
      }
    }

    // Capture pre-projection velocity & air spin momentum BEFORE zeroing them at touchdown!
    const preVelX = this.vel.x, preVelY = this.vel.y, preVelZ = this.vel.z;
    const preLandSpinVel = this.airYawVel || 0;
    const preLandSpinAccum = this.airSpinAccum || 0;
    const preLandSpinSign = Math.sign(preLandSpinVel || this.airSpinSigned || 0);

    // Project 3D velocity smoothly onto landing slope / 90 deg vert wall (100% momentum preserved on vert re-entry!)
    const vn = this.vel.dot(hitNormal);
    if (vn < 0) this.vel.addScaledVector(hitNormal, -vn);

    // Transfer any under-/over-rotated Tailwhip angle (e.g. 340 deg -> +20 deg) directly into the whole BMX's landing heading!
    if (Math.abs(whipSkewYaw) > 0.001) {
      this.yaw += whipSkewYaw;
    }

    // Compute clean 3D surface-tangent rideFwd matching rider yaw (or downhill fall-line on steep vert re-entry!)
    _tmpV.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    _tmpV.addScaledVector(hitNormal, -_tmpV.dot(hitNormal));
    if (hitNormal.y < 0.55 && this.vel.lengthSq() > 1.0) {
      _tmpV2.copy(this.vel).normalize();
      _tmpV3.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      const facingDown = _tmpV3.x * hitNormal.x + _tmpV3.z * hitNormal.z;
      const movingDown = this.vel.y < 0.25;
      if (movingDown && facingDown < -0.35) {
        this.rideFwd.copy(_tmpV2).negate();
        this.isFakie = true;
        if (!bailedOnLanding) this.showBanner('FAKIE');
      } else {
        this.rideFwd.copy(_tmpV2);
        this.isFakie = false;
      }
      if (Math.abs(whipSkewYaw) > 0.001) {
        _qRotN.setFromAxisAngle(hitNormal, whipSkewYaw);
        this.rideFwd.applyQuaternion(_qRotN).normalize();
      }
    } else {
      if (_tmpV.lengthSq() > 1e-5) this.rideFwd.copy(_tmpV).normalize();
      else this.rideFwd.set(0, -1, 0);
      const landAlong = this.vel.dot(this.rideFwd);
      const landSpd = this.vel.length();
      if (landAlong < -0.5) {
        this.isFakie = true;
        this.revertSlip = 0;
        if (!bailedOnLanding) this.showBanner('FAKIE');
      } else if (landSpd > (whipCrookedLand ? 1.2 : 2.2) && hitNormal.y > (whipCrookedLand ? 0.55 : 0.72)) {
        _tmpV2.copy(this.vel).normalize();
        const cosMis = THREE.MathUtils.clamp(_tmpV2.dot(this.rideFwd), -1, 1);
        const misAng = Math.acos(cosMis);
        const revertMin = whipCrookedLand ? 0.05 : 0.30;
        if (!bailedOnLanding && !whipCrookedLand && bailSens >= 0.55 && misAng > 1.18 && misAng < 1.98 && preLandSpd > 6.4) {
          const crossY = this.rideFwd.z * _tmpV2.x - this.rideFwd.x * _tmpV2.z;
          bailedOnLanding = this._triggerBail('SIDEWAYS SLAM', Math.sign(crossY || 1), 0.72);
        } else if (misAng > revertMin && misAng < 1.18) {
          const crossY = this.rideFwd.z * _tmpV2.x - this.rideFwd.x * _tmpV2.z;
          this.revertSlip = Math.sign(crossY || 1) * misAng;
          this.slipAngle = THREE.MathUtils.clamp(this.revertSlip * 0.85, -0.75, 0.75);
        } else {
          this.revertSlip = 0;
        }
      } else if (!whipCrookedLand && landSpd > 1.4 && hitNormal.y < 0.94) {
        _tmpV2.copy(this.vel).normalize();
        if (_tmpV2.dot(this.rideFwd) > 0.35) {
          this.rideFwd.lerp(_tmpV2, 0.65).normalize();
        }
      } else if (whipCrookedLand) {
        this.revertSlip = 0;
      }
    }
    if (Math.hypot(this.rideFwd.x, this.rideFwd.z) > 0.22) {
      this.yaw = Math.atan2(this.rideFwd.x, this.rideFwd.z);
    }
    if (Math.abs(whipSkewYaw) > 0.001) {
      // Snap smoothRideFwd immediately to the crooked landing heading so resetting bmxTailwhip=0 has ZERO 1-frame snap-back!
      this.smoothRideFwd.copy(this.rideFwd);
    }

    const landSpinVel = this.airYawVel;
    const landPitch = this.boardPitch;
    // Compute exact rider-visible rotational, lateral & longitudinal landing momentum impulses!
    // 1) Spin-exit angular momentum: tires bite ground and stop spinning, while rider torso/shoulders carry the spin!
    const spinCarry = preLandSpinVel + (preLandSpinAccum > 1.1 && preLandSpinSign !== 0 ? preLandSpinSign * Math.min(3.2, preLandSpinAccum * 0.42) : 0);
    this.landSpinImpulse = THREE.MathUtils.clamp(spinCarry, -14.0, 14.0);
    // 2) Crooked / sideways landing lateral momentum along rider +X (LEFT = cross(hitNormal, rideFwd))!
    _right.crossVectors(hitNormal, this.rideFwd);
    if (_right.lengthSq() > 1e-6) _right.normalize();
    else _right.set(1, 0, 0);
    const landVLat = this.vel.dot(_right);
    const landSpdNow = this.vel.length();
    const revertLat = (this.revertSlip || 0) * Math.min(8.5, landSpdNow) * 0.65;
    this.landLatImpulse = THREE.MathUtils.clamp(landVLat + revertLat, -10.0, 10.0);
    // 3) Longitudinal deceleration shock (casing/flat impact throws rider weight forward!)
    const preAlong = preVelX * this.rideFwd.x + preVelY * this.rideFwd.y + preVelZ * this.rideFwd.z;
    const postAlong = this.vel.dot(this.rideFwd);
    this.landFwdImpulse = THREE.MathUtils.clamp(postAlong - preAlong - normalImpactSpd * 0.22, -9.0, 6.0);
    // 4) Independent vehicle chassis lateral tire-bite roll kick & pitch settle on crooked/heavy landings!
    this.rollVel += THREE.MathUtils.clamp(-this.landLatImpulse * 0.52, -3.6, 3.6);
    this.vehiclePitchVel = 0;
    this.ledgeRollOffTimer = 0;
    this._prevStepVel.copy(this.vel);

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
        const landXUpOrCanCan = this.isBike && (this.bmxXUpActive || (this.bmxCanCan || 0) > 0.20) && !(inp.l1 && inp.r1) && !(inp.l2 && inp.r2);
        const landManBtnsOk = landNoBtns || landXUpOrCanCan;
        wantLandManual = landManBtnsOk && (inp.manual || (inp.flickY < -0.16 && inp.flickY > -0.78 && Math.abs(inp.flickX) < 0.56));
        wantLandNose = landManBtnsOk && (inp.flickY > 0.16 && inp.flickY < 0.78 && Math.abs(inp.flickX) < 0.56);
      }
    }
    const landComboPre = (this.isBike && this.bmxXUpActive && Math.abs(this.bmxXUpAngle || 0) > 1.4 ? (this.bmxXUpDir > 0 ? 'OPPO X-UP ' : 'X-UP ') : '')
      + (this.isBike && (this.bmxCanCan || 0) > 0.35 ? (this.bmxCanCanSide > 0 ? 'OPPO CAN-CAN ' : 'CAN-CAN ') : '');
    // BMX Rear-Wheel Tailspin: landing on rear wheel (manual OR nose-up pitch OR pulling RS slightly back) while spinning continues pivoting smoothly on the rear tire!
    const landedRearWithSpin = this.isBike && !preLandWasWhip && hitNormal.y > 0.72 && Math.abs(landSpinVel) > 1.8 && (wantLandManual || landPitch > 0.04 || (inp && inp.flickY < -0.12));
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
      this.addComboTrick(`${landComboPre}MANUAL`);
    } else if (wantLandNose) {
      this.state = 'MANUAL';
      this.manualType = 'NOSE MANUAL';
      this.manualPitch = -0.24;
      this.manualPitchVel = 0;
      this.boardPitch = -0.24;
      this.manualPivotVel = Math.abs(landSpinVel) > 1.4 ? THREE.MathUtils.clamp(landSpinVel * 0.78, -9.0, 9.0) : 0;
      this.addComboTrick(`${landComboPre}NOSE MANUAL`);
    } else if (landedRearWithSpin) {
      this.state = 'GROUND';
      this.tailspinVel = THREE.MathUtils.clamp(landSpinVel * 0.42, -4.6, 4.6);
      this.tailspinTimer = 0.26;
      this.boardPitch = Math.max(0.14, Math.min(0.24, landPitch));
    } else {
      this.state = 'GROUND';
      // Tailwhip landings always hit BOTH wheels flat & simultaneously (never front-wheel-first or rear-only!)
      if (this.isBike && !preLandWasWhip && (landPitch > 0.14 || this.isFakie) && hitNormal.y > 0.75) {
        this.boardPitch = THREE.MathUtils.clamp(Math.max(landPitch, this.isFakie ? 0.24 : 0.16), 0.14, 0.42);
        this.rearLandFirst = true;
        this.rearLandSettle = 0.11;
      } else {
        this.boardPitch = 0;
        this.rearLandFirst = false;
        this.rearLandSettle = 0;
      }
    }

    // Optional Intentional Air-to-Footjam Whip Continuity (ONLY when rider explicitly holds Brake/Footjam while mid-whip!):
    let continueWhipOnGround = false;
    if (wantFootjamCarry) {
      const dir = this.whipDir || (this.whipOmega >= 0 ? 1 : -1);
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

    // True physics-based landing impact severity (depends on BOTH impact velocity AND trajectory grazing angle!):
    //   - Fast & far jump (shallow angle -> small sinAngle) or downslope landing rolls smoothly with light absorb!
    //   - Flat Bunnyhop (medium vPerp + forward speed) absorbs crisply (~5-7cm) with NO heavy drop crouch!
    //   - Steep/vertical big drop (e.g. 2m drop from standstill -> sinAngle ~ 1.0, high vPerp) hits hard -> deep drop compression!
    const impactMass = this.getMassMetrics().impactMult;
    const landTanSpd = this.vel.length();
    const sinImpactAngle = normalImpactSpd / Math.max(0.35, Math.hypot(normalImpactSpd, landTanSpd));
    const angleHarshness = 0.30 + 0.70 * Math.pow(sinImpactAngle, 1.25);
    const effImpactSpd = normalImpactSpd * angleHarshness;
    const softAbsorb = Math.min(3.6, effImpactSpd) * 0.28;
    const dropExcess = Math.max(0, effImpactSpd - 3.6);
    const heavyDrop = dropExcess * 1.05 + dropExcess * dropExcess * 0.18;
    this.landImpulse = Math.min(10.5, (softAbsorb + heavyDrop) * impactMass);
    this.landImpactAngleSin = sinImpactAngle;
    this.landEffImpactSpd = effImpactSpd;
    const effImpactNorm = THREE.MathUtils.clamp(effImpactSpd / 6.5, 0, 1.5);
    if (this.rearLandFirst) {
      this.rearTireImpulse = this.landImpulse * 1.10;
      this._pendingFrontTireImp = this.landImpulse * 0.68;
    } else if (preLandWasWhip && !wantLandManual && !wantLandNose && !continueWhipOnGround) {
      // Simultaneous flat 2-wheel Tailwhip touchdown -> identical front & rear tire compression!
      this.rearTireImpulse = this.landImpulse * 0.85;
      this.frontTireImpulse = this.landImpulse * 0.85;
      this._pendingFrontTireImp = 0;
    } else {
      this.rearTireImpulse = this.landImpulse * 0.82;
      this.frontTireImpulse = this.landImpulse * 0.76;
      this._pendingFrontTireImp = 0;
    }
    this.bmxWhipInAir = false;
    if (this.isFakie && this.isBike) {
      this.fakieLandTimer = Math.min(0.28, 0.12 + effImpactNorm * 0.14);
    }
    this.lastImpactIntensity = Math.max(this.lastImpactIntensity, Math.min(1.5, effImpactNorm * 0.95 * impactMass));
    this.landCompress = Math.min(1.0, (0.12 + effImpactNorm * 0.78) * Math.sqrt(impactMass));
    this.tuckAmt = 0;
    this.boardRoll = 0;
    this.boardYaw = 0;
    this.boardRollVel = 0;
    this.boardYawVel = 0;
    this.boardTumblePitch = 0;
    this.catchWindowActive = false;
    this._catchSnapActive = false;
    this.trickCaught = true;
    this.grabAmt = 0;
    this.bmxTurndown = 0;
    this.bmxTurndownActive = false;
    this.bmxTurndownSource = '';
    this.bmxTurndownAngle = 0;
    this.bmxTurndownVel = 0;
    this.bmxTurndownOverclick = 0;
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
    this.bmxTurndownActive = false;
    this.bmxTurndownSource = '';
    this.bmxTurndownAngle = 0;
    this.bmxTurndownVel = 0;
    this.bmxTurndownOverclick = 0;
    this.bmxLookback = 0;
    this.bmxDumpedSpin = 0;
    this.bmxSuperman = 0;
    this.bmxToboggan = 0;
    this.bmxNoFooter = 0;
    this.bmxOneFooter = 0;
    const keepCanCanManual = this.isBike && this.state === 'MANUAL' && (this.bmxCanCan || 0) > 0.20 && inp && (
      (this.bmxCanCanSide < 0 && (inp.l2 || inp.airPose === 'CAN_CAN'))
      || (this.bmxCanCanSide > 0 && (inp.r2 || inp.airPose === 'OPPO_CAN_CAN'))
    );
    if (!keepCanCanManual) {
      this.bmxCanCan = 0;
      this.bmxCanCanAnnounced = false;
    }
    this.bmxEtAmt = 0;
    this.bmxEtTimer = 0;
    this.skateAirYaw = 0;
    this.skateAirPitch = 0;
    this.skateAirRoll = 0;
    this.bmxFlipPitch = 0;
    this.bmxFlipAccum = 0;
    this.airStickPitch = 0;
    this.airStickYaw = 0;
    this.airQuarterRoll = 0;
    if (this.audio && !bailedOnLanding) this.audio.playLand(impact, this.mode);
  }

  _stepWheelAndForceDynamics(dt, input, prof, isGround, isManual, surfNormal) {
    // Complete real-world rotational & translational force solver:
    //   1. Independent Front & Rear spinning wheel angular velocities (omega) & bearing decay
    //   2. Conservation of angular momentum in air: Rear Brake stops rear wheel -> Nose dips DOWN;
    //      Pedal Kick accelerates rear wheel -> Nose lifts UP!
    //   3. Wheel gyroscopic angular momentum L = I_w * (w_f + w_r) -> high-speed roll stabilization & precession torque
    //   4. Quadratic aerodynamic drag F_aero = 0.5 * rho * CdA(posture, build) * v^2
    //   5. Centrifugal cornering G-force & high-G tire scrub + longitudinal braking/accel weight transfer
    //   6. Apparent wind vector in rider-local space (drives realistic cloth & hair forces!)
    const g = this.getGravity();
    const mass = this.getMassMetrics();
    const totalMass = Math.max(40, mass.totalMass || 81);
    const wheelR = Math.max(0.025, prof.wheelRadius || 0.254);
    const isBike = this.isBike;
    this._windClock = (this._windClock || 0) + dt;

    // Real wheel rotational moment of inertia I = m_rim_tire * R^2 (kg*m^2 per wheel)
    let iWheel = 0.094; // 20" BMX
    if (this.mode === 'BMX24') iWheel = 0.153;
    else if (this.mode === 'MTB') iWheel = 0.236;
    else if (this.mode === 'FIXIE') iWheel = 0.165;
    else if (this.mode === 'SKATE') iWheel = 0.00018;

    const signedSpd = this.signedSpeed || 0;
    const targetRollOmega = signedSpd / wheelR;
    const isRearManual = isManual && this.manualType === 'MANUAL';
    const isNoseManual = isManual && this.manualType === 'NOSE MANUAL';
    const isRearLocked = isGround && isBike && !isRearManual && (
      (this.mode === 'FIXIE' && (this.fixieSkidAmt || 0) > 0.15)
      || (Boolean(input && input.brake) && Math.abs(signedSpd) > 0.85)
    );

    const prevFrontW = this.frontWheelOmega;
    const prevRearW = this.rearWheelOmega;

    if (isGround) {
      // Front wheel: rolls without slip on 2-wheel ground & nose manual; free-coasts with bearing drag during rear manual!
      if (isRearManual) {
        this.frontWheelOmega *= Math.exp(-0.48 * dt);
      } else {
        this.frontWheelOmega += (targetRollOmega - this.frontWheelOmega) * Math.min(1, dt * 36.0);
      }
      // Rear wheel: locked during skid/hard rear brake; free-coasts during nose manual; rolls with slight drive slip on pedal!
      if (isRearLocked) {
        this.rearWheelOmega *= Math.exp(-26.0 * dt);
      } else if (isNoseManual) {
        this.rearWheelOmega *= Math.exp(-0.52 * dt);
      } else {
        const driveSlip = (isBike && this.pushPhase > 0.05 && !this.isFakie) ? 1.05 : 1.0;
        this.rearWheelOmega += (targetRollOmega * driveSlip - this.rearWheelOmega) * Math.min(1, dt * 34.0);
      }
      this.gyroPitchRate *= Math.exp(-14.0 * dt);
    } else {
      // AIR: spinning wheels retain true rotational inertia & coast down via hub bearing friction!
      const bearingDrag = isBike ? 0.34 : 0.72;
      this.frontWheelOmega *= Math.exp(-bearingDrag * dt);
      this.rearWheelOmega *= Math.exp(-bearingDrag * dt);

      // Authentic BMX/MTB mid-air wheel angular momentum transfer (Brake Tap = Nose Dip, Pedal Kick = Nose Lift!):
      let dRearW = 0;
      if (isBike && !this.whipActive && !this.bmxXUpActive) {
        if (input && input.brake && Math.abs(this.rearWheelOmega) > 0.8) {
          const nextW = this.rearWheelOmega * Math.exp(-14.5 * dt);
          dRearW = nextW - this.rearWheelOmega;
          this.rearWheelOmega = nextW;
        } else if (input && input.push && !this.isFakie) {
          const targetKickW = Math.max(this.rearWheelOmega, 46.0);
          const nextW = this.rearWheelOmega + (targetKickW - this.rearWheelOmega) * Math.min(1, dt * 7.5);
          dRearW = nextW - this.rearWheelOmega;
          this.rearWheelOmega = nextW;
        }
      }
      if (Math.abs(dRearW) > 1e-4) {
        // Conservation of angular momentum: delta_omega_pitch = -(I_wheel / I_chassis_pitch) * delta_omega_rear
        // (Negative rear wheel deceleration -> positive nose-down pitch impulse; positive pedal spin-up -> gentle nose-up!)
        const iChassisPitch = Math.max(1.8, (mass.vehicleMass || 11) * 0.22 + (mass.riderMass || 70) * 0.045);
        const etGyroDamp = (this.bmxEtAmt || 0) > 0.10 ? 0.35 : 1.0;
        const pitchImp = (-iWheel / iChassisPitch) * dRearW * 1.85 * etGyroDamp;
        this.gyroPitchRate = THREE.MathUtils.clamp(this.gyroPitchRate + pitchImp, -2.6, 2.6);
      }
      this.gyroPitchRate *= Math.exp(-3.6 * dt);
      if (Math.abs(this.gyroPitchRate) > 0.015 && this.trickCaught && Math.abs(this.bmxFlipPitch) < 0.25) {
        // Note: in bmxBike.js boardPitch > 0 = nose UP, boardPitch < 0 = nose DOWN -> rear brake (dRearW < 0) dips nose DOWN!
        this.boardPitch = THREE.MathUtils.clamp(this.boardPitch - this.gyroPitchRate * dt, -0.78, 0.78);
      }
    }

    // Integrate visual wheel angles (keep bounded smoothly to avoid float precision loss on very long sessions)
    this.frontWheelAngle += this.frontWheelOmega * dt;
    this.rearWheelAngle += this.rearWheelOmega * dt;
    const TWO_PI_BIG = Math.PI * 2000;
    if (Math.abs(this.frontWheelAngle) > TWO_PI_BIG) this.frontWheelAngle %= (Math.PI * 2);
    if (Math.abs(this.rearWheelAngle) > TWO_PI_BIG) this.rearWheelAngle %= (Math.PI * 2);

    // 2. Spinning-Wheel Gyroscopic Angular Momentum L & Precession Torque (tau = omega_yaw x L_wheels)
    const wheelAngMom = iWheel * (this.frontWheelOmega + this.rearWheelOmega);
    this.wheelGyroL = THREE.MathUtils.clamp(wheelAngMom, -45, 45);
    const activeYawRate = isGround ? (this.yawRate || 0) : (this.airYawVel || 0);
    // Right-hand precession: steering/yawing with fast-spinning wheels exerts a proportional roll torque!
    const precessTarget = THREE.MathUtils.clamp(activeYawRate * this.wheelGyroL * 0.0024, -0.14, 0.14);
    this.gyroPrecessRoll += (precessTarget - this.gyroPrecessRoll) * Math.min(1, dt * 12.0);

    // 3. Quadratic Aerodynamic Drag: F_d = 0.5 * rho * CdA * v^2
    //    Crouching/tucking reduces frontal CdA by up to ~32%! Lighter/smaller rider has proportionally lower frontal area.
    const spd = this.vel.length();
    const sizeScale = Math.pow(Math.max(45, mass.riderMass || 70) / 70, 0.52);
    const baseCdA = (this.mode === 'SKATE' ? 0.34 : (this.mode === 'FIXIE' ? 0.38 : 0.44)) * sizeScale;
    const postureAero = THREE.MathUtils.clamp(1.0 - (this.crouchAmt || 0) * 0.28 - (this.tuckAmt || 0) * 0.22, 0.58, 1.05);
    const effCdA = baseCdA * postureAero;
    const aeroDragForce = 0.5 * 1.225 * effCdA * spd * spd; // Newtons
    this.aeroDragN = aeroDragForce;
    // Apply real quadratic aerodynamic deceleration (balanced with rolling resistance so medium-speed flow stays crisp
    // while high-speed 12-18 m/s drag & crouch aero advantage are physically genuine!)
    if (spd > 0.35) {
      const rampAtten = (isGround && surfNormal && surfNormal.y < 0.88) ? 0.06 : (isGround ? 0.26 : 0.24);
      const aAero = Math.min(2.8, (aeroDragForce / totalMass) * rampAtten);
      const scale = Math.max(0.5, 1.0 - (aAero * dt) / spd);
      this.vel.multiplyScalar(scale);
    }

    // 4. Centrifugal Cornering G-Force, High-G Tire Scrub & Longitudinal Braking/Accel Weight Transfer
    const latG = isGround ? THREE.MathUtils.clamp((signedSpd * (-activeYawRate)) / g, -1.8, 1.8) : 0;
    this.centrifugalG += (latG - this.centrifugalG) * Math.min(1, dt * 16.0);
    if (isGround && !isManual && Math.abs(this.centrifugalG) > 0.72 && surfNormal && surfNormal.y > 0.86) {
      // High-G carving scrubs realistic lateral tire energy (cornering induced drag)
      const excessG = Math.min(1.1, Math.abs(this.centrifugalG) - 0.72);
      this.vel.multiplyScalar(Math.exp(-excessG * 0.42 * dt));
    }

    const rawLongG = THREE.MathUtils.clamp((this.accelFwd || 0) / g, -1.6, 1.6);
    this.longG += (rawLongG - this.longG) * Math.min(1, dt * 14.0);
    const rawNormalG = isGround ? THREE.MathUtils.clamp((surfNormal ? surfNormal.y : 1) + (this.centripetalG || 0) / g, 0.25, 3.2) : 0.0;
    this.normalG += (rawNormalG - this.normalG) * Math.min(1, dt * 15.0);

    // Braking pitches nose forward & loads front fork; hard acceleration squats rear!
    const wtTarget = isGround && !isManual ? THREE.MathUtils.clamp(this.longG * 0.085, -0.10, 0.09) : 0;
    this.weightTransferPitch += (wtTarget - this.weightTransferPitch) * Math.min(1, dt * 11.0);
    if (isGround && this.mode === 'MTB' && Math.abs(this.longG) > 0.08) {
      // Braking dives MTB fork (+forkVel, -rearVel); acceleration squats rear shock (+rearVel, -forkVel)
      this.mtbForkVel += (-this.longG * 0.42) * dt;
      this.mtbRearVel += (this.longG * 0.36) * dt;
    }

    // 5. True Apparent Wind Vector in Rider-Local Space (x = rider left +X, y = up +Y, z = forward +Z)
    //    Includes ambient outdoor breeze + exact opposite of 3D velocity vector so cloth & hair blow physically!
    const breezeX = Math.sin(this._windClock * 0.55) * 0.55 + Math.cos(this._windClock * 1.23) * 0.28;
    const breezeZ = Math.cos(this._windClock * 0.41) * 0.48 + Math.sin(this._windClock * 0.97) * 0.24;
    const relWx = breezeX - this.vel.x;
    const relWy = -this.vel.y;
    const relWz = breezeZ - this.vel.z;
    const cy = Math.cos(this.yaw || 0);
    const sy = Math.sin(this.yaw || 0);
    // Rider local axes: +Z = (sy, 0, cy), +X (left) = (cy, 0, -sy)
    this.aeroWindLocal.set(
      relWx * cy - relWz * sy,
      relWy,
      relWx * sy + relWz * cy
    );
    // Suppress unused var lint if needed
    void prevFrontW;
    void prevRearW;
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
    if (this.ledgeRollOffTimer > 0) this.ledgeRollOffTimer = Math.max(0, this.ledgeRollOffTimer - dt);
    this.accelFwd *= Math.exp(-8 * dt);
    this.accelLat *= Math.exp(-8 * dt);
    this._prevStepVel.copy(this.vel);

    const prof = this.getProfile();
    const s = this.settings || PRESETS.realistic;
    const g = this.getGravity();

    // Live Gravity
    this.vel.y -= g * dt;

    // Real mid-air spinning-wheel gyroscopics (rear-brake nose-dip & pedal-kick nose-lift),
    // quadratic aerodynamic air drag, precession & apparent wind vector!
    this._stepWheelAndForceDynamics(dt, input, prof, false, false, _up);

    // Real 3D Air Spin Angular Momentum Conservation (omega = L / I(t)), scaled by rider body inertia (m*h^2) & vehicle inertia!
    const massAir = this.getMassMetrics();
    const r3SpinBoost = input.r3 ? 1.10 : 1.0;
    const spinSpeedMult = THREE.MathUtils.clamp(s.airSpinSpeed || 1.0, 0.55, 1.65);
    const invVehicleI = (1.0 / (prof.spinInertia || 1.0)) * massAir.bodySpinMult;
    const tuckSpinMult = (1.0 + this.tuckAmt * 0.24 + (this.crouchAmt || 0) * 0.12) * r3SpinBoost * spinSpeedMult * invVehicleI;
    const steerCmd = Math.abs(input.steer) > 0.06 ? -input.steer : 0; // + = CCW/Left, - = CW/Right
    const spinMode = (s && s.spinAssistMode) || 'smart'; // 'off' | 'smart' | 'auto180' | 'arcade'
    const spinStrength = spinMode === 'off' ? 0 : THREE.MathUtils.clamp((s && Number.isFinite(s.spinAssistStrength)) ? s.spinAssistStrength : 0.60, 0, 1);

    if (this.isBike) {
      const hasL = Math.abs(this.airAngularMomentum) > 0.30;
      const aligned = hasL && steerCmd !== 0 && Math.sign(steerCmd) === Math.sign(this.airAngularMomentum);
      const opposing = hasL && steerCmd !== 0 && Math.sign(steerCmd) !== Math.sign(this.airAngularMomentum);

      // Dynamic rotational inertia I(t): tucking & looking over shoulder shrinks I -> controlled spin from conserved L!
      let targetI = 1.0;
      if (aligned) {
        targetI = THREE.MathUtils.lerp(0.95, 0.64, Math.abs(steerCmd));
        targetI /= (1.0 + this.tuckAmt * 0.16 + (this.crouchAmt || 0) * 0.06) * r3SpinBoost;
      } else if (steerCmd === 0) {
        targetI = 1.65; // Open up arms & legs to slow spin and spot the landing!
      }
      this.airSpinInertia += (targetI - this.airSpinInertia) * Math.min(1, dt * 18.0);

      // Angular momentum conservation (minimal air drag while spinning with L; active damping when spotting/countering)
      if (aligned) {
        this.airAngularMomentum *= Math.exp(-0.22 * dt);
      } else if (opposing) {
        this.airAngularMomentum *= Math.exp(-9.5 * dt);
      } else {
        this.airAngularMomentum *= Math.exp(-5.2 * dt);
      }

      const omegaMomentum = this.airAngularMomentum / Math.max(0.48, this.airSpinInertia * (prof.spinInertia || 1.0));
      const shoulderScale = aligned
        ? THREE.MathUtils.clamp(1.0 - Math.abs(this.airAngularMomentum) / 5.2, 0.10, 1.0)
        : 1.0;
      const assistBoost = (spinMode === 'arcade' ? 2.8 : (spinMode === 'auto180' ? 1.35 : 0)) * spinStrength;
      const omegaShoulder = steerCmd * (4.6 * shoulderScale + assistBoost) * tuckSpinMult;
      const targetAirYawVel = THREE.MathUtils.clamp(omegaMomentum + omegaShoulder, -13.5, 13.5);
      const yawResp = steerCmd !== 0 ? 19.0 : 14.0;
      this.airYawVel += (targetAirYawVel - this.airYawVel) * Math.min(1, dt * yawResp);
    } else {
      // Conserved Skateboard angular momentum (carries LT/RT shoulder windup cleanly; limits zero-windup mid-air twist!)
      const hasL = Math.abs(this.airAngularMomentum) > 0.25;
      const aligned = hasL && steerCmd !== 0 && Math.sign(steerCmd) === Math.sign(this.airAngularMomentum);
      const opposing = hasL && steerCmd !== 0 && Math.sign(steerCmd) !== Math.sign(this.airAngularMomentum);
      if (aligned) {
        this.airAngularMomentum *= Math.exp(-0.25 * dt);
      } else if (opposing) {
        this.airAngularMomentum *= Math.exp(-9.0 * dt);
      } else {
        this.airAngularMomentum *= Math.exp(-1.4 * dt);
      }
      const omegaL = this.airAngularMomentum / Math.max(0.62, prof.spinInertia || 0.86);
      const shoulderCap = aligned ? THREE.MathUtils.clamp(1.0 - Math.abs(this.airAngularMomentum) / 4.5, 0.15, 1.0) : 1.0;
      const assistBoost = (spinMode === 'arcade' ? 2.4 : (spinMode === 'auto180' ? 1.15 : 0)) * spinStrength;
      const omegaTwist = steerCmd * (3.6 * shoulderCap + assistBoost) * tuckSpinMult;
      const targetAirYawVel = THREE.MathUtils.clamp(omegaL + omegaTwist, -9.8, 9.8);
      const yawResp = steerCmd !== 0 ? 15.0 : 8.5;
      this.airYawVel += (targetAirYawVel - this.airYawVel) * Math.min(1, dt * yawResp);
    }

    // Configurable Spin Assist + Dedicated Quarterpipe / Bowl Turn-In Assist (>45 deg ramps)!
    const qMode = (s && s.quarterSpinAssist) || 'auto'; // 'auto' | 'assist' | 'off'
    const isQuarterAir = this.launchNormal.y < QUARTER_MAX_NY && !this.activeTransfer && (Math.hypot(this.launchNormal.x, this.launchNormal.z) > 0.20);
    const effStrength = isQuarterAir && qMode !== 'off'
      ? Math.max(spinStrength, qMode === 'auto' ? 0.72 : 0.55)
      : spinStrength;

    if (effStrength > 0.01 && this.airTime > 0.05) {
      const snapDeg = Number((s && s.spinSnapIncrement) || '180');
      const snapRad = THREE.MathUtils.degToRad((snapDeg === 90 || snapDeg === 360) ? snapDeg : 180);

      // Natural reference heading:
      //   - Quarterpipe / Miniramp / Bowl Air: straight DOWN the transition (downRampYaw)!
      //   - Active transfer: transfer target downYaw
      //   - Flat / Bank: live horizontal travel vector
      let refYaw = this.airStartYaw;
      if (this.activeTransfer && Number.isFinite(this.activeTransfer.downYaw)) {
        refYaw = this.activeTransfer.downYaw;
      } else if (isQuarterAir) {
        refYaw = Math.atan2(this.launchNormal.x, this.launchNormal.z);
      } else if (Math.hypot(this.vel.x, this.vel.z) > 1.2) {
        refYaw = Math.atan2(this.vel.x, this.vel.z);
      }

      const rel = _wrapPi(this.yaw - refYaw);

      // 1) DEDICATED QUARTERPIPE / MINIRAMP / BOWL SPIN ASSIST:
      //    Cleanly rotates rider 180 deg around to face straight DOWN the transition (rel -> 0)
      //    so Quarter Airs, 360 Airs & 540 Airs drop straight back in without awkward sideways landings!
      if (isQuarterAir && qMode !== 'off') {
        // Lock a consistent turn direction (+1 CCW / -1 CW) so auto-180 never oscillates across +-180 deg!
        if (steerCmd !== 0) {
          this.quarterTurnDir = Math.sign(steerCmd);
          if (Math.abs(steerCmd) > 0.14) this.quarterSteerEngaged = true;
        } else if (!this.quarterTurnDir) {
          if (Math.abs(this.airYawVel) > 0.45) this.quarterTurnDir = Math.sign(this.airYawVel);
          else if (Math.abs(this.airQuarterRoll) > 0.08) this.quarterTurnDir = -Math.sign(this.airQuarterRoll);
          else if (Math.abs(this.lastSteerInput) > 0.10) this.quarterTurnDir = -Math.sign(this.lastSteerInput);
          else this.quarterTurnDir = this.getFootSign ? this.getFootSign() : 1;
        }

        const wantQuarterTurnIn = (qMode === 'auto' || (qMode === 'assist' && this.quarterSteerEngaged))
          && !input.brake
          && this.airTime > 0.04
          && this.airSpinAccum < Math.PI * 1.15;
        const userSpunInQuarter = this.airSpinAccum > 0.25 || Math.abs(this.airYawVel) > 0.9 || steerCmd !== 0;

        if (wantQuarterTurnIn && steerCmd === 0) {
          // Smoothly rotate around in quarterTurnDir toward rel = 0 (facing straight down the transition!)
          // Compute signed angular distance in quarterTurnDir so a 180 deg turn never reverses mid-way!
          let errDown = _wrapPi(0 - rel);
          if (Math.abs(rel) > Math.PI * 0.72) {
            errDown = this.quarterTurnDir * Math.max(Math.abs(errDown), Math.PI * 0.72);
          }
          // Time-aware turn rate: completes 180 deg cleanly across medium & big Quarter Airs!
          const apexFactor = this.vel.y < 1.5 ? 1.25 : 0.96;
          const qKp = (11.5 + 12.5 * effStrength) * apexFactor;
          const qMaxW = (8.2 + 5.2 * effStrength);
          const desiredW = THREE.MathUtils.clamp(errDown * qKp, -qMaxW, qMaxW);
          const blend = (14.5 + 11.5 * effStrength) * apexFactor;
          this.airYawVel += (desiredW - this.airYawVel) * Math.min(1, dt * blend);
          if (Math.abs(errDown) < 0.32) {
            this.airAngularMomentum *= Math.exp(-(12.0 + 10.0 * effStrength) * dt);
          }
        } else if (userSpunInQuarter && (steerCmd === 0 || (this.vel.y < -0.6 && Math.abs(_wrapPi(Math.round(rel / snapRad) * snapRad - rel)) < 0.65))) {
          // Player spun actively in the quarter (180 / 360 / 540 Air) -> snap cleanly to nearest 180/360 aligned with transition!
          const lead = THREE.MathUtils.clamp(this.airYawVel * (0.11 + 0.05 * effStrength), -snapRad * 0.48, snapRad * 0.48);
          let kTarget = Math.round((rel + lead) / snapRad);
          if (steerCmd === 0 && this.airSpinAccum > 0.48 && Math.abs(rel) > 0.42 && Math.abs(rel) < Math.PI * 0.78 && snapDeg === 180) {
            // Bias partial quarter turns toward facing down the ramp (k=0) for clean forward re-entry!
            if (Math.sign(this.airYawVel || this.quarterTurnDir) === Math.sign(-rel)) kTarget = 0;
          }
          const targetRel = kTarget * snapRad;
          const err = _wrapPi(targetRel - rel);
          const kp = (15.5 + 11.5 * effStrength) * effStrength;
          const maxW = (7.2 + 4.2 * effStrength);
          const desiredW = THREE.MathUtils.clamp(err * kp, -maxW, maxW);
          const blend = (steerCmd === 0 ? 15.0 : 6.5) * effStrength;
          this.airYawVel += (desiredW - this.airYawVel) * Math.min(1, dt * blend);
          if (steerCmd === 0 && Math.abs(err) < 0.35) {
            this.airAngularMomentum *= Math.exp(-(9.0 + 10.0 * effStrength) * dt);
          }
        }
      } else if (spinStrength > 0.01) {
        // 2) FLAT / BANK / TRANSFER SPIN ASSIST
        const spinStarted = this.airSpinAccum > 0.45 || Math.abs(this.airYawVel) > 1.2;
        const leadTime = spinMode === 'arcade' ? 0.15 : (spinMode === 'auto180' ? 0.12 : 0.075);
        const lead = THREE.MathUtils.clamp(this.airYawVel * leadTime, -snapRad * 0.48, snapRad * 0.48);
        let kTarget = Math.round((rel + lead) / snapRad);

        // In auto180/arcade: if player started spinning (> ~36 deg) and released stick before midpoint, bias toward completing the spin!
        if ((spinMode === 'auto180' || spinMode === 'arcade') && steerCmd === 0 && this.airSpinAccum > 0.62 && kTarget === 0) {
          const spinDir = Math.sign(this.airYawVel || this.airSpinSigned || 1);
          const relWithDir = rel * spinDir;
          if (relWithDir > snapRad * (spinMode === 'arcade' ? 0.18 : 0.28)) {
            kTarget = spinDir;
          }
        }

        const targetRel = kTarget * snapRad;
        const err = _wrapPi(targetRel - rel);
        const stickReleased = steerCmd === 0;
        const descendingNearTarget = this.vel.y < -1.0 && Math.abs(err) < 0.58;

        if (spinStarted && (stickReleased || (spinMode !== 'smart' && descendingNearTarget))) {
          const kp = (spinMode === 'arcade' ? 24.0 : (spinMode === 'auto180' ? 18.0 : 13.5)) * spinStrength;
          const maxAssistW = (spinMode === 'arcade' ? 10.5 : (spinMode === 'auto180' ? 8.2 : 5.8)) * spinStrength;
          const desiredW = THREE.MathUtils.clamp(err * kp, -maxAssistW, maxAssistW);
          const blendRate = (stickReleased ? (spinMode === 'arcade' ? 18.0 : (spinMode === 'auto180' ? 13.5 : 9.5)) : 5.5) * spinStrength;
          this.airYawVel += (desiredW - this.airYawVel) * Math.min(1, dt * blendRate);
          // Bleed residual angular momentum smoothly once approaching the snap target to prevent overshoot
          if (stickReleased && Math.abs(err) < 0.36) {
            this.airAngularMomentum *= Math.exp(-(8.0 + 10.0 * spinStrength) * dt);
          }
        }
      }
    }

    const dYaw = this.airYawVel * dt;
    this.yaw += dYaw;
    this.airSpinAccum += Math.abs(dYaw);
    this.airSpinSigned += dYaw;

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

    // TUCK (L2 + R2 + RS Up): physically pulls bike +22 cm higher under rider COM cleanly (ZERO fake mid-air boost at transferAssist=0!)
    if (this.isBike) {
      const wantTuck = Boolean(input.l2 && input.r2 && !input.l1 && !input.r1 && input.flickY > 0.38);
      const assist = THREE.MathUtils.clamp(Number.isFinite(s.transferAssist) ? s.transferAssist : 0.25, 0, 1);
      if (wantTuck && !this.tuckApplied && this.airTime < 0.22 && this.vel.y > 0.6) {
        this.tuckApplied = true;
        if (assist > 0.05) {
          this.vel.y += assist * 0.48;
        }
        this.addComboTrick('TUCK BUNNYHOP');
      }
      this.tuckAmt = THREE.MathUtils.clamp(this.tuckAmt + (wantTuck ? 1 : -1) * dt * 11, 0, 1);

      // Smooth Ballistic Spine / Hip / Transition Transfer Guidance (strictly scaled by transferAssist; 0 = pure physics!)
      if (assist > 0.01) {
        let tf = this.activeTransfer;
        if (!tf && this.vel.y < 2.2 && this.airTime > 0.10) {
          tf = collider.findTransferLanding(this.pos, this.vel, this.yaw);
        }
        if (tf) {
          const dy = Math.max(0.08, this.pos.y - tf.y);
          const disc = Math.max(0.05, this.vel.y * this.vel.y + 2 * g * dy);
          const tRem = Math.max(0.10, Math.min(1.4, (this.vel.y + Math.sqrt(disc)) / g));
          const desiredVx = (tf.x - this.pos.x) / tRem;
          const desiredVz = (tf.z - this.pos.z) / tRem;
          const errVx = desiredVx - this.vel.x;
          const errVz = desiredVz - this.vel.z;
          const errLen = Math.hypot(errVx, errVz);
          const maxAccel = (this.activeTransfer ? 6.2 : 3.0) * assist;
          const maxErr = this.activeTransfer ? 6.5 : 4.2;
          if (errLen > 0.10 && errLen < maxErr) {
            const accel = Math.min(maxAccel, errLen * 3.4 * assist);
            this.vel.x += (errVx / errLen) * accel * dt;
            this.vel.z += (errVz / errLen) * accel * dt;
          }

          if (Math.abs(input.steer) < 0.16 && !this.isFakie) {
            const yawErr = Math.atan2(Math.sin(tf.downYaw - this.yaw), Math.cos(tf.downYaw - this.yaw));
            if (Math.abs(yawErr) < 1.65) {
              const alignRate = (this.activeTransfer ? 4.8 : 2.4) * assist;
              this.yaw += yawErr * Math.min(1, dt * alignRate);
            }
          }

          if (this.vel.y < 1.0 && dy < 2.8 && this.trickCaught && Math.abs(this.bmxFlipPitch) < 0.25 && this.bmxTurndown < 0.1) {
            const slopePitch = -Math.min(0.42, Math.acos(THREE.MathUtils.clamp(tf.normal.y, 0.20, 1)) * 0.52);
            this.boardPitch += (slopePitch - this.boardPitch) * Math.min(1, dt * 6.5);
          }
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
      // Pulling RS Back while spinning (> 2.2 rad/s) engages authentic upright "Dumped 360" standing spin stance!
      const wantDumped = !anyHand && !anyFoot && ry < -0.30 && Math.abs(this.airYawVel || 0) > 2.2 && !this.whipActive && !this.bmxXUpActive;
      this.bmxDumpedSpin = THREE.MathUtils.clamp(this.bmxDumpedSpin + (wantDumped ? 1 : -1) * dt * 8.5, 0, 1);

      const targetAirTilt = (!anyHand && !anyFoot) ? (-ry * 0.35) : 0;
      const targetAirYaw = (!anyHand && !anyFoot) ? (-rx * (Math.PI * 0.25)) : 0;
      this.airStickPitch += (targetAirTilt - this.airStickPitch) * Math.min(1, dt * 11);
      this.airStickYaw += (targetAirYaw - this.airStickYaw) * Math.min(1, dt * 11);

      // 3a. TRUE TURNDOWN WITH PROGRESSIVE TWEAK & OVERCLICKING (R1 + L1 + RS Down -> 180 deg click, sweep RS -> 230 deg overclick!):
      //     Stepped BEFORE other R1+L1 poses so latching Turndown locks out Lookback/Invert/No-Hander while tweaking!
      this._stepBmxTurndown(dt, input, 'AIR');

      // Hands stirring bars during an active Tailwhip/Footjam Hop-Out OR locked into X-Up / Turndown physically cannot trigger conflicting grabs!
      const canPose = !this.whipActive && !this.bmxXUpActive && !this.bmxTurndownActive;

      // 1. TUCK NO HANDER: L1 + R1 + RS Up (or Keyboard 6) -- AnimatorData _overallSpeedMult = 1.8
      const wantNoHander = canPose && ((l1 && r1 && ry > 0.48 && Math.abs(rx) < 0.45) || input.airPose === 'NO_HANDER');
      this.bmxNoHander = THREE.MathUtils.clamp(this.bmxNoHander + (wantNoHander ? 1 : -1) * dt * 9.5, 0, 1);

      // 2. INVERT: R1 + L1 + RS Left (or mirrored RS Right for Oppo Invert, or Keyboard I!) -- _overallSpeedMult = 2.5
      const wantInvertL = canPose && l1 && r1 && rx < -0.45 && Math.abs(ry) < 0.38;
      const wantInvertR = canPose && l1 && r1 && rx > 0.45 && Math.abs(ry) < 0.38;
      if (wantInvertL) this.bmxInvertDir = 1;
      else if (wantInvertR) this.bmxInvertDir = -1;
      const wantInvert = wantInvertL || wantInvertR || (canPose && input.airPose === 'INVERT');
      this.bmxInvert = THREE.MathUtils.clamp(this.bmxInvert + (wantInvert ? 1 : -1) * dt * 13.0, 0, 1);

      // 3b. LOOKBACK: R1 + L1 + RS Down-Right / Down-Left (or Keyboard L) -- _overallSpeedMult = 2.5
      const wantLbR = canPose && l1 && r1 && rx > 0.36 && ry < -0.28;
      const wantLbL = canPose && l1 && r1 && rx < -0.36 && ry < -0.28;
      if (wantLbR) this.bmxLookbackDir = 1;
      else if (wantLbL) this.bmxLookbackDir = -1;
      const wantLookback = wantLbR || wantLbL || (canPose && input.airPose === 'LOOKBACK');
      this.bmxLookback = THREE.MathUtils.clamp(this.bmxLookback + (wantLookback ? 1 : -1) * dt * 13.0, 0, 1);

      // 4. SUPERMAN: L1 + L2 + R2 + RS Up (or Keyboard 5) -- _overallSpeedMult = 1.8
      const wantSuperman = canPose && ((l1 && l2 && r2 && ry > 0.48) || input.airPose === 'SUPERMAN');
      this.bmxSuperman = THREE.MathUtils.clamp(this.bmxSuperman + (wantSuperman ? 1 : -1) * dt * 9.5, 0, 1);
      if (this.bmxSuperman > 0.65) this.addComboTrick('SUPERMAN');

      // 5. NO FOOTER: (L1 or R1) + L2 + R2 + RS Down (or Keyboard 9) -- _overallSpeedMult = 2.5
      const wantNoFooter = canPose && ((anyHand && l2 && r2 && ry < -0.42) || input.airPose === 'NO_FOOTER');
      this.bmxNoFooter = THREE.MathUtils.clamp(this.bmxNoFooter + (wantNoFooter ? 1 : -1) * dt * 13.0, 0, 1);
      if (this.bmxNoFooter > 0.65) this.addComboTrick('NO FOOTER');

      // 5b. CAN-CAN / OPPO CAN-CAN (L2 + RS Right = Left leg over top tube, R2 + RS Left = Right leg over top tube, or KB N / O)
      this._stepBmxCanCan(dt, input, 'AIR');

      // 5c. ONE FOOTER (Left Foot = L2 + RS Left/Down, Right Foot = R2 + RS Right/Down, or Keyboard U):
      //     Can be combined simultaneously with One-Hander, Toboggan, or X-Up!
      const rsMag = Math.hypot(rx, ry);
      const wantOneFootL = !this.whipActive && this.bmxNoFooter < 0.05 && this.bmxSuperman < 0.05 && this.bmxCanCan < 0.25 && l2 && !r2 && rsMag > 0.40 && rx <= 0.34;
      const wantOneFootR = !this.whipActive && this.bmxNoFooter < 0.05 && this.bmxSuperman < 0.05 && this.bmxCanCan < 0.25 && r2 && !l2 && rsMag > 0.40 && rx >= -0.34;
      const wantOneFooter = wantOneFootL || wantOneFootR || (canPose && input.airPose === 'ONE_FOOTER');
      if (wantOneFootL) this.bmxOneFooterSide = -1;
      else if (wantOneFootR || input.airPose === 'ONE_FOOTER') this.bmxOneFooterSide = 1;
      if (wantOneFooter) {
        const tgtDx = rsMag > 0.25 ? rx : (this.bmxOneFooterSide * 0.7);
        const tgtDy = rsMag > 0.25 ? ry : -0.35;
        this.bmxOneFooterDirX += (tgtDx - this.bmxOneFooterDirX) * Math.min(1, dt * 14);
        this.bmxOneFooterDirY += (tgtDy - this.bmxOneFooterDirY) * Math.min(1, dt * 14);
      }
      this.bmxOneFooter = THREE.MathUtils.clamp(this.bmxOneFooter + (wantOneFooter ? 1 : -1) * dt * 13.0, 0, 1);
      if (this.bmxOneFooter > 0.65) this.addComboTrick(this.bmxOneFooterSide > 0 ? 'ONE FOOTER' : 'LEFT ONE FOOTER');

      // 6. ONE HANDER (R1 + RS Straight Up = Right Hand off, L1 + RS Straight Up = Left Hand off, or Keyboard 0): _overallSpeedMult = 2.5
      const wantOneHandR = canPose && r1 && !l1 && ry > 0.48 && Math.abs(rx) < 0.40;
      const wantOneHandL = canPose && l1 && !r1 && ry > 0.48 && Math.abs(rx) < 0.40;
      const wantOneHander = wantOneHandR || wantOneHandL || (canPose && input.airPose === 'ONE_HANDER');
      if (wantOneHandR || input.airPose === 'ONE_HANDER') this.bmxOneHanderSide = 1;
      else if (wantOneHandL) this.bmxOneHanderSide = -1;
      this.bmxOneHander = THREE.MathUtils.clamp(this.bmxOneHander + (wantOneHander ? 1 : -1) * dt * 13.0, 0, 1);
      if (this.bmxOneHander > 0.65) this.addComboTrick(this.bmxOneHanderSide > 0 ? 'ONE HANDER' : 'LEFT ONE HANDER');

      // 6b. TOBOGGAN (R1/L1 + RS Up-Left or Up-Right, or Keyboard 8): _overallSpeedMult = 1.25 (stylish drawn-out grab!)
      const wantTbgR = canPose && r1 && !l1 && ry > 0.30 && Math.abs(rx) > 0.34;
      const wantTbgL = canPose && l1 && !r1 && ry > 0.30 && Math.abs(rx) > 0.34;
      const wantToboggan = wantTbgR || wantTbgL || (canPose && input.airPose === 'TOBOGGAN');
      if (wantTbgR || input.airPose === 'TOBOGGAN') this.bmxTobogganDir = 1;
      else if (wantTbgL) this.bmxTobogganDir = -1;
      this.bmxToboggan = THREE.MathUtils.clamp(this.bmxToboggan + (wantToboggan ? 1 : -1) * dt * 7.8, 0, 1);
      if (this.bmxToboggan > 0.65) this.addComboTrick(this.bmxTobogganDir > 0 ? 'TOBOGGAN' : 'OPPO TOBOGGAN');

      // 7. TABLETOP: single bumper (R1 or L1) + RS Pure Left -- _overallSpeedMult = 3.0 (instant crisp snap!)
      const wantTabletop = canPose && (((l1 !== r1) && !anyFoot && rx < -0.54 && Math.abs(ry) < 0.28) || input.airPose === 'TABLETOP');
      this.bmxTabletop = THREE.MathUtils.clamp(this.bmxTabletop + (wantTabletop ? 1 : -1) * dt * 15.0, 0, 1);
      if (this.bmxTabletop > 0.65) this.addComboTrick('TABLETOP');

      // 8. X-UP (CW via R1 + RS Right, CCW via L1 + RS Right; move RS to tweak 180 deg -> 250 deg; combos into X-Up Manual & X-Up Grind!)
      this._stepBmxXUp(dt, input, 'AIR');

      // 8b. E.T. (Pedaling / Gas in mid-air — iconic BMX sky-pedaling trick!)
      const canEt = !this.whipActive
        && this.bmxNoFooter < 0.05
        && this.bmxOneFooter < 0.05
        && this.bmxCanCan < 0.05
        && this.bmxSuperman < 0.05
        && Math.abs(this.bmxCrankflip || 0) < 0.05;
      const wantEt = canEt && Boolean(input.push) && this.airTime > 0.06;
      this.bmxEtAmt = THREE.MathUtils.clamp(this.bmxEtAmt + (wantEt ? 1 : -1) * dt * 11, 0, 1);
      if (wantEt) {
        const prevEtT = this.bmxEtTimer;
        this.bmxEtTimer += dt;
        if (prevEtT < 0.16 && this.bmxEtTimer >= 0.16) {
          this.addComboTrick('E.T.', 200);
          if (this.audio) this.audio.playPush(this.mode);
        }
      } else {
        this.bmxEtTimer = 0;
      }

      // 9. BACKFLIP / FRONTFLIP with strict +-22.5 deg (45 deg total) vertical cone & real angular acceleration!
      //    - Diagonal up/down (e.g. 45 deg spin+lean) NEVER triggers pitch/flip (cos(22.5 deg) = 0.92388).
      //    - Real torque/inertia ramp: normal ~0.55-0.60s flat bunnyhop rotates <= ~45 deg max; big 1.5s+ ramp airs still complete full flips!
      const lsX = input.steer || 0;
      const lsY = input.pitch || 0;
      const lsMag = Math.hypot(lsX, lsY);
      const inFlipCone = lsMag > 0.52 && (Math.abs(lsY) / lsMag) >= 0.92388;
      if (inFlipCone && this.airTime > 0.08) {
        const dirSign = -Math.sign(lsY);
        const magScale = THREE.MathUtils.clamp((Math.abs(lsY) - 0.52) / 0.48, 0.25, 1.0);
        const flipAccel = 4.9 * (0.90 + 0.10 * spinSpeedMult) * (1.0 + this.tuckAmt * 0.16);
        const maxFlipVel = 5.5 * (0.85 + 0.15 * spinSpeedMult) * (1.0 + this.tuckAmt * 0.15);
        const targetFlipVel = dirSign * maxFlipVel * magScale;
        if (Math.sign(this.airFlipVel) !== dirSign && Math.abs(this.airFlipVel) > 0.1) {
          this.airFlipVel *= Math.exp(-12 * dt);
        }
        const stepVel = flipAccel * magScale * dt;
        if (Math.abs(targetFlipVel - this.airFlipVel) <= stepVel) {
          this.airFlipVel = targetFlipVel;
        } else {
          this.airFlipVel += Math.sign(targetFlipVel - this.airFlipVel) * stepVel;
        }
        const dFlip = this.airFlipVel * dt;
        this.bmxFlipPitch += dFlip;
        this.bmxFlipAccum += dFlip;
      } else {
        this.airFlipVel *= Math.exp(-10 * dt);
        const nearest = Math.round(this.bmxFlipPitch / (Math.PI * 2)) * (Math.PI * 2);
        this.bmxFlipPitch += (nearest - this.bmxFlipPitch) * Math.min(1, dt * 8.5);
      }
    } else if (input.grabLeft || input.grabRight) {
      // Authentic Stance-Aware Skateboard Grabs (Regular: Left/front hand = MELON, Right/back hand = INDY; Goofy/Switch mirrors!)
      const fy = input.hasGamepad ? (this.footStickFront.y || 0) : (input.flickY || 0);
      const by = input.hasGamepad ? (this.footStickBack.y || 0) : (input.flickY || 0);
      const frontIsLeft = this.getFootSign() > 0;
      let gType = '';
      if (fy > 0.42 || (!input.hasGamepad && input.pitch > 0.45)) {
        gType = 'NOSEGRAB';
      } else if (by < -0.42 || (!input.hasGamepad && input.pitch < -0.45)) {
        gType = 'TAILGRAB';
      } else if (input.grabLeft) {
        gType = frontIsLeft ? 'MELON GRAB' : 'INDY GRAB';
      } else {
        gType = frontIsLeft ? 'INDY GRAB' : 'MELON GRAB';
      }
      this.grabType = gType;
      this.grabAmt = Math.min(1, this.grabAmt + dt * 11);
      if (this.grabAmt > 0.6) this.addComboTrick(gType, 150);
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
            const prefix = SPIN_LABELS[this.bmxSpinCount] || `${this.bmxSpinCount}X`;
            this.bmxTargetBarSpin += barDir * Math.PI * 2;
            this.trickDuration = Math.max(this.trickDuration, this.trickTimer + 0.34);
            this.addComboTrick(`${prefix} BARSPIN`);
          }
          const newRem = Math.abs(this.bmxTargetBarSpin - this.bmxBarSpin);
          const barMassRate = massAir.vehTrickMult;
          const spinSpeed = (holdingBar ? 19.5 : THREE.MathUtils.clamp(newRem * 6.8 + 10.5, 10.5, 20.5)) * barMassRate;
          const stepBar = Math.min(newRem, spinSpeed * dt);
          this.bmxBarSpin += barDir * stepBar;
          const barChainCutoff = this.bmxQueuedTrick ? 0.24 : 0.03;
          if (newRem - stepBar < barChainCutoff) {
            this.bmxBarSpin = 0;
            this.bmxTargetBarSpin = 0;
            barSpinActiveNow = false;
            if (this.bmxQueuedTrick) {
              const nextKind = this.bmxQueuedTrick;
              this.bmxQueuedTrick = '';
              this.bmxQueuedTrickTimer = 0;
              this._triggerBmxAirTrick(nextKind);
              barSpinActiveNow = Math.abs(this.bmxTargetBarSpin) > 0.01;
            } else if (this.audio) {
              this.audio.playCatch(this.mode);
            }
          }
        }
        // Seamless multi-spin extension for Crankflips when player keeps holding input
        if (!this.whipActive && !barSpinActiveNow && stillHeld && this.bmxSpinCount < 5 && this.trickTimer >= this.trickDuration * 0.86) {
          if (this.bmxSpinHoldKind === 'CRANKFLIP') {
            this.bmxSpinCount++;
            const prefix = SPIN_LABELS[this.bmxSpinCount] || `${this.bmxSpinCount}X`;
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
          // Smoothly level out from Footjam hop-out so BOTH wheels touch down together!
          const fjAsc = THREE.MathUtils.clamp((this.vel.y + 0.4) / 2.2, 0, 1);
          const targetWhipPitch = (this.whipCatching ? 0.0 : -0.06 * fjAsc) + this.airStickPitch * 0.35;
          this.boardPitch += (targetWhipPitch - this.boardPitch) * Math.min(1, dt * 14.0);
        } else if (this.whipActive && this.whipMode === 'AIR') {
          // Level Tailwhip pitch (~0 deg) so BOTH front & rear wheels hang level and touch down simultaneously!
          const whipPitchTarget = this.airStickPitch * 0.30;
          this.boardPitch += (whipPitchTarget - this.boardPitch) * Math.min(1, dt * 16.0);
        } else if (this.bmxIsNollie) {
          this.boardPitch = -Math.sin(Math.min(1, t * 1.25) * Math.PI) * 0.36 + this.airStickPitch;
        } else if (barSpinActiveNow) {
          // Level Hop Barspin parallel to ground (0 deg!) so front leg extends straight & knees pinch seat cleanly!
          const barPitchTarget = 0.0 + this.airStickPitch * 0.30;
          this.boardPitch += (barPitchTarget - this.boardPitch) * Math.min(1, dt * 16);
        } else {
          // Live BMX Streets 2-Stage Bunnyhop curve (sheet 03: crisp ~30 deg nose-up rip at t=0.30, flat apex touchdown):
          const pull = t < 0.30
            ? Math.sin((t / 0.30) * Math.PI * 0.5)
            : Math.cos(((t - 0.30) / 0.70) * Math.PI * 0.5);
          const vertScale = this.launchNormal.y < 0.80 ? 0.45 : 1.0;
          const tuckPhase = THREE.MathUtils.clamp((t - 0.22) / 0.26, 0, 1);
          const tuckNoseDip = -(this.tuckAmt || 0) * 0.28 * vertScale * tuckPhase * tuckPhase * (3 - 2 * tuckPhase);
          this.boardPitch = pull * 0.54 * vertScale + tuckNoseDip + this.airStickPitch;
        }
        if (t >= 1 && !this.whipActive && !barSpinActiveNow) {
          const hadCrank = Math.abs(this.bmxTargetCrankflip) > 0;
          if (this.bmxQueuedTrick) {
            const nextKind = this.bmxQueuedTrick;
            this.bmxQueuedTrick = '';
            this.bmxQueuedTrickTimer = 0;
            this._triggerBmxAirTrick(nextKind);
          } else {
            this.trickCaught = true;
            this.bmxBarSpin = 0;
            this.bmxTargetBarSpin = 0;
            this.bmxCrankflip = 0;
            this.bmxTargetCrankflip = 0;
            this.bmxSpinHoldKind = '';
            this.bmxSpinCount = 1;
            if (this.audio && hadCrank) {
              this.audio.playCatch(this.mode);
            }
          }
        }
      } else {
        // Skater XL XXL Mod 3 Physics-Driven Flip & Shuvit + Manual / Semi / Auto Catch!
        const stSign = this.getFootSign();
        const catchMode = (s && s.manualCatchMode) || 'semi'; // 'auto' | 'semi' | 'manual'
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

        const noSpinTrick = Math.abs(this.targetRoll) < 0.05 && Math.abs(this.targetYaw) < 0.05 && Math.abs(this.boardRollVel) < 0.5 && Math.abs(this.boardYawVel) < 0.5;
        const flipSpdMult = THREE.MathUtils.clamp((s && s.flipSpeed) || 1.0, 0.55, 1.65);
        const scoopSpdMult = THREE.MathUtils.clamp((s && s.scoopSpeed) || 1.0, 0.55, 1.65);
        this.catchWindowActive = !noSpinTrick && this.airTime > 0.14;

        // Manual Catch Trigger: L3 / R3 / F / Space (input.catchTrick) snaps board smoothly under feet!
        const catchPressed = Boolean(input.catchTrick || input.r3 || input.l3);
        const catchEdge = catchPressed && !this.prevCatchPressed;
        this.prevCatchPressed = catchPressed;

        if (!noSpinTrick && (catchMode === 'manual' || catchMode === 'semi')) {
          // Live mid-air scoop follow-through: pushing the scoop stick further right after pop accelerates the shuvit & extends foot travel!
          if (this.skateShuvSteps !== 0 && this.airTime < 0.26 && Math.sign(scoopHoldX) === Math.sign(this.skateShuvSteps) && Math.abs(scoopHoldX) > 0.38) {
            const liveDepth = THREE.MathUtils.clamp(0.55 + ((Math.abs(scoopHoldX) - 0.28) / 0.72) * 0.95, 0.55, 1.65);
            if (liveDepth > this.skateScoopDepth) {
              const ratio = liveDepth / Math.max(0.55, this.skateScoopDepth);
              this.skateScoopDepth = liveDepth;
              this.boardYawVel *= THREE.MathUtils.clamp(ratio, 1.0, 1.45);
            }
          }
          const rollRate = Math.abs(this.boardRollVel) > 0.1 ? this.boardRollVel : (this.targetRoll / Math.max(0.24, this.trickDuration));
          const yawRateB = Math.abs(this.boardYawVel) > 0.1 ? this.boardYawVel : (this.targetYaw / Math.max(0.24, this.trickDuration));
          const holdBoostRoll = holdingFlip ? 1.06 : 1.0;
          const holdBoostYaw = holdingShuv ? 1.06 : 1.0;
          this.boardRoll += rollRate * holdBoostRoll * dt;
          this.boardYaw += yawRateB * holdBoostYaw * dt;

          // Authentic 3D vertical nose-tumble + flick-angle nose-dip pitch bias (diagonal forward flick dips nose forward!)
          const isVerticalFlip = (this.skateFlipDir !== 0 && this.skateShuvSteps !== 0);
          const isHardOrInward = isVerticalFlip && (Math.sign(this.skateFlipDir) === Math.sign(this.skateShuvSteps));
          const tumbleAmp = isHardOrInward ? 0.88 : (isVerticalFlip ? 0.36 : 0.0);
          this.boardTumblePitch = Math.sin(Math.abs(this.boardRoll) * 0.5) * tumbleAmp * (this.xlIsNollie ? -1 : 1);
          const phaseNorm = Math.min(1, this.trickTimer / Math.max(0.20, this.trickDuration));
          const fwdDipFrac = THREE.MathUtils.clamp(this.skateFlickDirY || 0, 0, 1);
          // Pure side flick keeps natural Ollie pop pitch; diagonal-forward flick levels out & dips nose forward cleanly!
          const basePopPitch = (this.xlIsNollie ? -0.30 : 0.32) * (1.0 - fwdDipFrac * 0.65);
          const flickArc = Math.sin(THREE.MathUtils.clamp((phaseNorm - 0.06) / 0.94, 0, 1) * Math.PI);
          this.boardPitch = Math.sin(phaseNorm * Math.PI) * basePopPitch + (this.skateFlickPitchBias || 0) * flickArc + this.boardTumblePitch;

          // Live Multi-Flip & Multi-Shuv naming upgrades!
          const curFlipRevs = Math.floor((Math.abs(this.boardRoll) + 0.55) / (Math.PI * 2));
          if (this.skateFlipDir !== 0 && curFlipRevs > this.skateFlipCount && curFlipRevs <= 4) {
            this.skateFlipCount = curFlipRevs;
            this.trickName = this._nameSkateTrick(this.skateShuvSteps, this.skateFlipDir, this.skateFlipCount, this.xlIsNollie, Boolean(this.isSwitch));
            this.addComboTrick(this.trickName);
          }
          const curShuvSteps = Math.floor((Math.abs(this.boardYaw) + 0.55) / Math.PI);
          if (this.skateShuvSteps !== 0 && curShuvSteps > Math.abs(this.skateShuvSteps) && curShuvSteps <= 3) {
            this.skateShuvSteps = Math.sign(this.skateShuvSteps) * curShuvSteps;
            this.targetYaw = this.skateShuvSteps * Math.PI * stSign;
            this.trickName = this._nameSkateTrick(this.skateShuvSteps, this.skateFlipDir, this.skateFlipCount, this.xlIsNollie, Boolean(this.isSwitch));
            this.addComboTrick(this.trickName);
          }

          // Strict Catch Window for auto/manual, plus responsive buffered stick-click catch (L3 / R3) in Semi-Auto mode!
          const rollErr = Math.abs(_wrapPi(this.boardRoll));
          const minShuvDone = Math.abs(this.boardYaw) >= Math.max(0, Math.abs(this.targetYaw) - 0.72);
          const yawParityTarget = (Math.abs(this.skateShuvSteps) % 2 === 1) ? Math.PI : 0;
          const yawErr = Math.abs(_wrapPi(this.boardYaw - yawParityTarget));
          const nearCatchWindow = (this.skateFlipDir === 0 || rollErr < 0.78)
            && (this.skateShuvSteps === 0 || (minShuvDone && yawErr < 0.72));
          const semiCatchWindow = (this.skateFlipDir === 0 || rollErr < 1.18)
            && (this.skateShuvSteps === 0 || yawErr < 1.05);
          const semiAutoDue = catchMode === 'semi' && !holdingFlip && !holdingShuv
            && ((this.trickTimer >= this.trickDuration * 0.96 && nearCatchWindow)
              || (this.vel.y < -2.0 && nearCatchWindow));
          const manualTrigger = catchEdge && this.airTime > 0.10;

          // Stance-aware L3 / R3 foot mapping (Regular: L3=FRONT, R3=BACK; Goofy/Switch: R3=FRONT, L3=BACK!)
          const l3IsFront = stSign > 0;
          const reqFoot = input._catchFoot
            || (input.l3 && !input.r3 ? (l3IsFront ? 'FRONT' : 'BACK')
              : (input.r3 && !input.l3 ? (l3IsFront ? 'BACK' : 'FRONT') : 'BOTH'));

          if (manualTrigger && catchMode === 'semi' && !semiCatchWindow) {
            // Pressed L3/R3 early while board is still upside-down: buffer catch to snap immediately when grip turns upright!
            this._pendingSemiCatch = true;
            this._pendingCatchFoot = reqFoot;
          }

          const bufferedSemiDue = catchMode === 'semi' && this._pendingSemiCatch && semiCatchWindow;

          if (manualTrigger || bufferedSemiDue || semiAutoDue) {
            if (manualTrigger && !nearCatchWindow && catchMode === 'manual') {
              this.boardRollVel *= 0.35;
              this.boardYawVel *= 0.35;
            } else if (!manualTrigger || catchMode !== 'semi' || semiCatchWindow) {
              // Smooth spring-damped Stomp Catch (no 45 deg 1-frame teleport snap!)
              this.trickCaught = true;
              this.catchWindowActive = false;
              this._catchSnapActive = true;
              this.skateCatchTimer = 0.001;
              this.catchFoot = bufferedSemiDue ? this._pendingCatchFoot : (manualTrigger ? reqFoot : 'BOTH');
              this._pendingSemiCatch = false;
              this.boardRoll = _wrapPi(this.boardRoll);
              this.boardYaw = _wrapPi(this.boardYaw - yawParityTarget);
              this.boardRollVel = 0;
              this.boardYawVel = 0;
              if ((manualTrigger || bufferedSemiDue) && this.vel.y > -1.2) {
                const footTag = this.catchFoot === 'FRONT' ? 'FRONT CATCH' : (this.catchFoot === 'BACK' ? 'BACK CATCH' : 'STOMP');
                this.addComboTrick(`${this.trickName} (${footTag})`);
              }
              if (this.audio) this.audio.playCatch(this.mode);
            }
          }
        } else {
          // Auto-catch mode OR straight Ollie/Nollie dual-stick air angling
          if (holdingFlip && this.skateFlipCount < 4 && this.trickTimer >= this.trickDuration * 0.82) {
            this.skateFlipCount++;
            this.targetRoll += -this.skateFlipDir * stSign * Math.PI * 2;
            this.trickDuration += 0.32 / flipSpdMult;
            this.trickName = this._nameSkateTrick(this.skateShuvSteps, this.skateFlipDir, this.skateFlipCount, this.xlIsNollie, Boolean(this.isSwitch));
            this.addComboTrick(this.trickName);
          } else if (holdingShuv && Math.abs(this.skateShuvSteps) < 3 && this.trickTimer >= this.trickDuration * 0.82) {
            const sgn = Math.sign(this.skateShuvSteps);
            this.skateShuvSteps += sgn;
            this.targetYaw += sgn * Math.PI * stSign;
            this.trickDuration += 0.30 / scoopSpdMult;
            this.trickName = this._nameSkateTrick(this.skateShuvSteps, 0, 1, this.xlIsNollie, Boolean(this.isSwitch));
            this.addComboTrick(this.trickName);
          }

          const t = Math.min(1, this.trickTimer / this.trickDuration);
          const ease = (holdingFlip || holdingShuv) ? t : (1 - Math.pow(1 - t, 2.15));
          if (noSpinTrick && input.hasGamepad && this.airTime > 0.10) {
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
            const isVerticalFlip = (this.skateFlipDir !== 0 && this.skateShuvSteps !== 0);
            const isHardOrInward = isVerticalFlip && (Math.sign(this.skateFlipDir) === Math.sign(this.skateShuvSteps));
            this.boardTumblePitch = Math.sin(t * Math.PI) * (isHardOrInward ? 0.85 : (isVerticalFlip ? 0.34 : 0));
            this.boardRoll = this.targetRoll * ease;
            this.boardYaw = this.targetYaw * ease;
            this.boardPitch = Math.sin(Math.min(1, t) * Math.PI) * (this.xlIsNollie ? -0.30 : 0.34) + this.boardTumblePitch;
          }
          if (t >= 1) {
            this.trickCaught = true;
            this.catchWindowActive = false;
            this.boardTumblePitch = 0;
            if (!noSpinTrick) {
              this.boardRoll = 0;
              this.boardYaw = 0;
            }
            this.skateFlipCount = 1;
            if (this.audio && (Math.abs(this.targetRoll) > 0 || Math.abs(this.targetYaw) > 0)) {
              this.audio.playCatch(this.mode);
            }
          }
        }
      }
    } else {
      if (this.skateCatchTimer > 0) this.skateCatchTimer += dt;
      // Smooth spring-damped catch settle (~0.07s) so caught boards never teleport 45 deg in 1 frame!
      if (this._catchSnapActive) {
        const snapRate = Math.min(1, dt * 36);
        this.boardRoll += (0 - this.boardRoll) * snapRate;
        this.boardYaw += (0 - this.boardYaw) * snapRate;
        this.boardTumblePitch += (0 - this.boardTumblePitch) * snapRate;
        if (Math.abs(this.boardRoll) < 0.015 && Math.abs(this.boardYaw) < 0.015) {
          this.boardRoll = 0;
          this.boardYaw = 0;
          this.boardTumblePitch = 0;
          this._catchSnapActive = false;
        }
      } else if (this.mode === 'SKATE' && input.hasGamepad) {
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
        const tuckNoseDip = (this.isBike && !this.bmxWhipInAir) ? -(this.tuckAmt || 0) * 0.28 : 0;
        const etSkyFloat = this.isBike ? (this.bmxEtAmt || 0) * 0.10 : 0;
        if (Math.abs(this.vehiclePitchVel) > 0.01) {
          // Independent vehicle pitch inertia (e.g. front-wheel-first nose drop when rolling off a ledge!)
          this.boardPitch = THREE.MathUtils.clamp(this.boardPitch + this.vehiclePitchVel * dt, -0.40, 0.42);
          this.vehiclePitchVel *= Math.exp(-3.4 * dt);
          if (Math.abs(this.airStickPitch) > 0.05 || etSkyFloat > 0.01) {
            this.boardPitch += (this.airStickPitch + tuckNoseDip + etSkyFloat - this.boardPitch) * Math.min(1, dt * 8);
          }
        } else {
          const targetAirPitch = this.isBike ? (this.airStickPitch + tuckNoseDip + etSkyFloat) : 0;
          this.boardPitch += (targetAirPitch - this.boardPitch) * Math.min(1, dt * 10);
        }
      }
    }

    // Move in air
    _prevPos.copy(this.pos);
    const prevY = this.pos.y;
    this.pos.addScaledVector(this.vel, dt);

    // Spline Grind / Coping Stall snap check + Predictive ZEM lateral pull (matches BMX Streets GrindMagnetZEM!)
    if (this.vel.y < 1.8 && this.grindCooldown <= 0 && this.airTime > 0.08) {
      const magMult = THREE.MathUtils.clamp((s && Number.isFinite(s.grindMagnet)) ? s.grindMagnet : 0.78, 0.25, 1.45);
      const snapR = 0.56 * (0.55 + magMult * 0.72);
      const gHit = collider.findNearestGrind(this.pos, this.vel, snapR);
      if (gHit && (gHit.spline.type !== 'coping' || input.r1)) {
        const alongRail = Math.abs(this.vel.x * gHit.spline.dir.x + this.vel.z * gHit.spline.dir.z);
        const isStall = gHit.spline.type === 'coping' && alongRail <= 2.4;
        const dropN = this.launchNormal.y < 0.85
          ? _tmpV4.set(this.launchNormal.x, 0, this.launchNormal.z).normalize()
          : _tmpV4.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw)).normalize();
        this._enterGrind(gHit, input, isStall, dropN);
        return;
      } else if (this.isBike && this.vel.y <= 0.6 && this.vel.length() > 1.2) {
        // Predictive Zero-Effort Miss (ZEM) guidance pull toward nearby rail/ledge before lock-in!
        const zHit = collider.findNearestGrind(this.pos, this.vel, snapR * 1.65);
        if (zHit && (zHit.spline.type !== 'coping' || input.r1)) {
          const dX = zHit.point.x - this.pos.x;
          const dZ = zHit.point.z - this.pos.z;
          const dH = Math.hypot(dX, dZ);
          const dirX = zHit.spline.dir.x, dirZ = zHit.spline.dir.z;
          const vLen = Math.max(0.5, Math.hypot(this.vel.x, this.vel.z));
          const alignDot = Math.abs((this.vel.x * dirX + this.vel.z * dirZ) / vLen);
          if (dH > 0.08 && alignDot > 0.48 && (zHit.point.y - this.pos.y) < 0.85) {
            const dyFall = Math.max(0.06, this.pos.y - zHit.point.y);
            const tgo = Math.max(0.06, Math.min(0.36, dyFall / Math.max(0.8, Math.abs(this.vel.y) + 1.4) - 0.025));
            const zemX = dX - this.vel.x * tgo * 0.25;
            const zemZ = dZ - this.vel.z * tgo * 0.25;
            const maxA = 6.5 * magMult;
            const ax = THREE.MathUtils.clamp(2.6 * zemX / Math.max(0.02, tgo * tgo), -maxA, maxA);
            const az = THREE.MathUtils.clamp(2.6 * zemZ / Math.max(0.02, tgo * tgo), -maxA, maxA);
            this.vel.x += ax * dt * 0.35;
            this.vel.z += az * dt * 0.35;
          }
        }
      }
    }

    // 1) Automatic Ballistic Wallride Detection (>= 45 deg into wall face, ONLY when landing on wall face & NOT clearing/landing on top!)
    //    Runs BEFORE findVertLanding so jumping onto a wall triggers a true Wallride (while re-entering the SAME vert wall uses findVertLanding!)
    this.wallrideCandidate = (this.wallrideCooldown <= 0 && this.airTime > 0.04 && collider.findWallrideCandidate)
      ? collider.findWallrideCandidate(this.pos, this.vel, g, 2.5)
      : null;
    if (this.wallrideCandidate && this.launchNormal.y < 0.72 && this.wallrideCandidate.normal.dot(this.launchNormal) > 0.85) {
      this.wallrideCandidate = null; // Same vert wall we just aired out of -> handle as clean vert re-entry below
    }
    if (this.wallrideCandidate && this.wallrideCandidate.distPerp <= 0.46 && this.vel.dot(this.wallrideCandidate.normal) <= 0.4) {
      this._enterWallride(this.wallrideCandidate, input);
      return;
    }

    // 2) Vert / Steep Transition Re-Entry Check BEFORE resolveWalls so falling back into 60..90 deg transitions NEVER bounces!
    if (this.vel.y <= 1.2 && this.airTime > 0.06) {
      const vHit = collider.findVertLanding(this.pos, _prevPos, this.vel, this.launchNormal);
      if (vHit) {
        this._finishLanding(vHit.point, vHit.normal, vHit.matType);
        return;
      }
    }

    // 3) Swept 3D Segment Anti-Tunneling Guard (prevents rising/fast hops from piercing through jumpbox takeoffs, decks, or side walls!)
    //    Only triggers when velocity is strictly moving INTO the front face (vel . n < -0.10), so outward launches never false-trigger!
    if (collider.sweepSegment) {
      const swHit = collider.sweepSegment(_prevPos, this.pos);
      if (swHit && this.vel.dot(swHit.normal) < -0.04) {
        if (swHit.normal.y >= 0.14) {
          this._finishLanding(swHit.point, swHit.normal, swHit.matType);
          return;
        }
        // Vertical exterior wall crossed in one step -> push cleanly outside & remove inward velocity
        this.pos.copy(swHit.point).addScaledVector(swHit.normal, 0.30);
        const vnW = this.vel.dot(swHit.normal);
        if (vnW < 0) this.vel.addScaledVector(swHit.normal, -vnW * 1.1);
      }
    }

    // Wall collision in air (exempt remembered transition launch face briefly at takeoff so quarter/vert airs never clip the lip!)
    const wallIgnore = (this.launchNormal.y < 0.86 && this.airTime < 0.24) ? this.launchNormal : null;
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
        _tmpV3.set(this.pos.x, hit.y, this.pos.z);
        this._finishLanding(_tmpV3, hit.normal, hit.matType);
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
    this.grindType = '';
    if (this.s3) this.s3.reset();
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
    this.bmxWhipInAir = false;
    this.trickCaught = true;

    this.addComboTrick('WALLRIDE');
    if (this.audio) this.audio.playLand(0.45, this.mode);
  }

  _stepWallride(dt, input, collider) {
    const wr = this.wallride;
    if (!wr) { this.state = 'AIR'; return; }
    wr.timer += dt;

    const wn = wr.normal;
    // Reduced wall-friction gravity lets the rider carve a realistic arc along the vertical wall!
    this.vel.y -= this.getGravity() * 0.54 * dt;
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
        _tmpV3.set(this.pos.x, floorHit.y, this.pos.z);
        this._finishLanding(_tmpV3, floorHit.normal, floorHit.matType);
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
      if (this.audio) this.audio.playPop(0.85, this.mode);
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
    const pz = this.mode === 'BMX24' ? (isFrontPeg ? 0.6150 : -0.3900) : (isFrontPeg ? 0.5470 : -0.3550);
    const p = -boardPitch * 1.15;
    const cp = Math.cos(p);
    const sp = Math.sin(p);
    const cy = Math.cos(boardYaw);
    const sy = Math.sin(boardYaw);
    const yPegBot = PEG_BOT_Y * cp - pz * sp;
    const z1 = pz * cp + PEG_BOT_Y * sp;
    const xPeg = px * cy + z1 * sy;
    const out = this._pegOffOut;
    out.latOffset = xPeg;
    out.yOffset = -yPegBot;
    return out;
  }

  _resolveBmxGrindPose(rx, ry, sideSign) {
    const out = this._bmxGrindOut;
    // Peg Validation: MTB, Fixie, and pegless BMX execute authentic Pedal / BB Bash Grinds instead of invisible 20" BMX pegs!
    if (!this.hasPegOnSide(sideSign)) {
      const prof = this.getProfile();
      const bbY = -(prof.wheelRadius - 0.045);
      if (ry < -0.26) {
        out.typeName = 'REAR TIRE / PEDAL GRIND'; out.boardAngle = sideSign * 0.16; out.pitch = 0.22; out.latOffset = sideSign * 0.13; out.yOffset = bbY + 0.03;
        return out;
      }
      if (ry > 0.26) {
        out.typeName = 'NOSE / FORK BASH'; out.boardAngle = -sideSign * 0.14; out.pitch = -0.20; out.latOffset = sideSign * 0.12; out.yOffset = bbY + 0.02;
        return out;
      }
      out.typeName = this.mode === 'MTB' ? 'PEDAL / BASHGUARD GRIND' : 'PEDAL GRIND'; out.boardAngle = sideSign * 0.10; out.pitch = 0.02; out.latOffset = sideSign * 0.14; out.yOffset = bbY;
      return out;
    }
    if (ry < -0.24 && Math.abs(rx) > 0.24) {
      const pitch = 0.229;
      const boardAngle = sideSign * 0.24;
      const off = this._exactBmxPegOffsets(pitch, boardAngle, sideSign, false);
      out.typeName = 'FEEBLE GRIND'; out.boardAngle = boardAngle; out.pitch = pitch; out.latOffset = off.latOffset; out.yOffset = off.yOffset;
      return out;
    }
    if (ry > 0.24 && Math.abs(rx) > 0.24) {
      const pitch = -0.229;
      const boardAngle = -sideSign * 0.24;
      const off = this._exactBmxPegOffsets(pitch, boardAngle, sideSign, true);
      out.typeName = 'SMITH GRIND'; out.boardAngle = boardAngle; out.pitch = pitch; out.latOffset = off.latOffset; out.yOffset = off.yOffset;
      return out;
    }
    if (ry < -0.32 && Math.abs(rx) <= 0.30) {
      const pitch = 0.34;
      const off = this._exactBmxPegOffsets(pitch, 0, sideSign, false);
      out.typeName = 'ICEPICK GRIND'; out.boardAngle = 0; out.pitch = pitch; out.latOffset = off.latOffset; out.yOffset = off.yOffset;
      return out;
    }
    if (ry > 0.32 && Math.abs(rx) <= 0.30) {
      const pitch = -0.26;
      const off = this._exactBmxPegOffsets(pitch, 0, sideSign, true);
      out.typeName = 'NOSEGRIND'; out.boardAngle = 0; out.pitch = pitch; out.latOffset = off.latOffset; out.yOffset = off.yOffset;
      return out;
    }
    const off = this._exactBmxPegOffsets(0, 0, sideSign, false);
    out.typeName = 'DOUBLE PEG GRIND'; out.boardAngle = 0; out.pitch = 0; out.latOffset = off.latOffset; out.yOffset = off.yOffset;
    return out;
  }

  _setSkateGrind(typeName, boardAngle, pitch, roll, latOffset, yOffset) {
    const out = this._skateGrindOut;
    out.typeName = typeName;
    out.boardAngle = boardAngle;
    out.pitch = pitch;
    out.roll = roll;
    out.latOffset = latOffset;
    out.yOffset = yOffset;
    return out;
  }

  _resolveSkateGrindPose(input, relAngle, sideSign, curBoardYaw = 0) {
    const hasDual = Boolean(input && input.hasGamepad);
    const fx = hasDual ? (this.footStickFront.x || 0) : (input ? (input.steer || 0) * 0.7 : 0);
    const fy = hasDual ? (this.footStickFront.y || 0) : (input && input.flickY > 0.2 ? input.flickY : 0);
    const bx = hasDual ? (this.footStickBack.x || 0) : 0;
    const by = hasDual ? (this.footStickBack.y || 0) : (input && input.flickY < -0.2 ? input.flickY : 0);

    const stickYaw = THREE.MathUtils.clamp((bx - fx) * 0.82, -1.48, 1.48);
    const combinedYaw = Math.abs(stickYaw) > 0.35 ? stickYaw : (Math.abs(curBoardYaw) > 0.62 ? curBoardYaw : relAngle);
    const frontPush = Math.max(0, fy);
    const frontDip = Math.max(0, -fy);
    const backPush = Math.max(0, -by);
    const backLift = Math.max(0, by);

    const TRUCK_Y = -0.028;
    const DECK_Y = -0.070;

    if (Math.abs(combinedYaw) > 0.84 || Math.abs(bx - fx) > 1.05) {
      const sDir = Math.sign(combinedYaw || sideSign || 1);
      const slideYaw = sDir * (Math.PI * 0.47) + THREE.MathUtils.clamp((bx - fx) * 0.08, -0.14, 0.14);
      if (frontPush > 0.28 && backPush < 0.25) {
        const isBlunt = frontPush > 0.68 || backLift > 0.35;
        return this._setSkateGrind(
          isBlunt ? 'NOSEBLUNTSLIDE' : 'NOSESLIDE',
          slideYaw, isBlunt ? -0.34 : -0.10, sDir * (isBlunt ? 0.24 : 0.10),
          -Math.sin(slideYaw) * 0.28, isBlunt ? -0.048 : DECK_Y
        );
      }
      if (backPush > 0.28 && frontPush < 0.25) {
        const isBlunt = backPush > 0.68 || frontDip > 0.35;
        return this._setSkateGrind(
          isBlunt ? 'BLUNTSLIDE' : 'TAILSLIDE',
          slideYaw, isBlunt ? 0.34 : 0.10, -sDir * (isBlunt ? 0.24 : 0.10),
          Math.sin(slideYaw) * 0.28, isBlunt ? -0.048 : DECK_Y
        );
      }
      return this._setSkateGrind(
        sDir > 0 ? 'FS BOARDSLIDE' : 'BS BOARDSLIDE',
        slideYaw,
        THREE.MathUtils.clamp((backPush - frontPush) * 0.18, -0.14, 0.14),
        THREE.MathUtils.clamp((fx + bx) * 0.12, -0.18, 0.18),
        0, DECK_Y
      );
    }

    if (frontPush > 0.24 && frontPush >= backPush + 0.12) {
      const crookCmd = Math.abs(fx) > Math.abs(bx - fx) * 0.6 ? -fx : (bx - fx) * 0.55;
      if (Math.abs(crookCmd) > 0.24) {
        const ang = THREE.MathUtils.clamp(crookCmd * 0.52, -0.46, 0.46);
        return this._setSkateGrind(
          Math.sign(ang) === sideSign ? 'OVERCROOK' : 'CROOKED GRIND',
          ang, -0.26 - Math.min(0.10, frontPush * 0.08),
          THREE.MathUtils.clamp(-ang * 0.48, -0.24, 0.24),
          -Math.sin(ang) * 0.23, TRUCK_Y + 0.008
        );
      }
      return this._setSkateGrind(
        'NOSEGRIND',
        THREE.MathUtils.clamp(stickYaw * 0.18, -0.14, 0.14),
        -0.22 - frontPush * 0.08,
        THREE.MathUtils.clamp((fx + bx) * 0.10, -0.12, 0.12),
        0, TRUCK_Y + 0.006
      );
    }

    if (backPush > 0.24 && backPush >= frontPush + 0.12) {
      const tailAngCmd = Math.abs(fx - bx) > 0.26 ? (bx - fx) * 0.50 : -bx * 0.45;
      if (frontDip > 0.18 || Math.abs(tailAngCmd) > 0.24) {
        const angSign = Math.abs(tailAngCmd) > 0.12 ? Math.sign(tailAngCmd) : sideSign;
        const ang = THREE.MathUtils.clamp(Math.abs(tailAngCmd) > 0.16 ? tailAngCmd * 0.72 : angSign * 0.34, -0.46, 0.46);
        const latOffset = Math.sin(ang) * 0.23;
        if (frontDip > 0.18) {
          return this._setSkateGrind(
            Math.sign(ang) === -sideSign ? 'FEEBLE GRIND' : 'SMITH GRIND',
            ang, -0.12 - frontDip * 0.10,
            THREE.MathUtils.clamp(-ang * 0.55, -0.28, 0.28),
            latOffset, TRUCK_Y + 0.006
          );
        }
        return this._setSkateGrind(
          Math.sign(ang) === -sideSign ? 'SUSKI GRIND' : 'SALAD GRIND',
          ang, 0.22 + backPush * 0.06,
          THREE.MathUtils.clamp(ang * 0.32, -0.20, 0.20),
          latOffset, TRUCK_Y + 0.006
        );
      }
      return this._setSkateGrind(
        '5-0 GRIND',
        THREE.MathUtils.clamp(stickYaw * 0.18, -0.14, 0.14),
        0.22 + backPush * 0.08,
        THREE.MathUtils.clamp((fx + bx) * 0.10, -0.12, 0.12),
        0, TRUCK_Y + 0.006
      );
    }

    if (Math.abs(fx) > 0.45 && Math.abs(bx) < 0.30) {
      const ang = THREE.MathUtils.clamp(-fx * 0.42, -0.40, 0.40);
      return this._setSkateGrind(
        Math.sign(ang) === sideSign ? 'OVERCROOK' : 'CROOKED GRIND',
        ang, -0.22, -ang * 0.42, -Math.sin(ang) * 0.23, TRUCK_Y + 0.006
      );
    }

    return this._setSkateGrind(
      '50-50 GRIND',
      THREE.MathUtils.clamp(stickYaw * 0.28, -0.24, 0.24),
      THREE.MathUtils.clamp((backPush - frontPush) * 0.18, -0.12, 0.12),
      THREE.MathUtils.clamp((fx + bx) * 0.12, -0.14, 0.14),
      0, TRUCK_Y
    );
  }

  _enterGrind(gHit, input, isStall = false, dropNormal = null) {
    const s = gHit.spline;
    // Full 3D entry speed along rail (preserves steep down-rail velocity!)
    const speedAlong = Math.abs(this.vel.x * s.dir.x + this.vel.y * s.dir.y + this.vel.z * s.dir.z);
    const maxGrindSpd = THREE.MathUtils.clamp((this.settings?.maxSpeed || MAX_PUMP_SPEED) * 1.15, 11.0, 24.0);
    const grindSpeed = isStall ? 0 : Math.max(0.85, Math.min(maxGrindSpd, speedAlong * 0.98));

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
      if (!this.hasPegOnSide(sideSign)) {
        // Pegless BMX / MTB / Fixie Coping Stalls: authentic Tire Tap / Nose Tap / Disaster (zero invisible pegs!)
        if (ry < -0.25) {
          typeName = 'REAR TIRE TAP'; pitch = 0.26; yOffset = 0.0;
        } else if (ry > 0.25) {
          typeName = 'NOSE TIRE TAP'; pitch = -0.24; yOffset = 0.0;
        } else {
          typeName = 'DISASTER'; boardAngle = Math.PI * 0.45; yOffset = 0.0;
        }
      } else if (ry < -0.25) {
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
    this.bmxWhipInAir = false;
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
      balanceVel: 0,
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
    this.grindBalance = THREE.MathUtils.clamp(relAngle * 0.18, -0.35, 0.35);
    this.landCompress = 0.35;
    const grindComboPre = (this.isBike && this.bmxXUpActive && Math.abs(this.bmxXUpAngle || 0) > 1.2 ? (this.bmxXUpDir > 0 ? 'OPPO X-UP ' : 'X-UP ') : '')
      + (this.isBike && (this.bmxCanCan || 0) > 0.35 ? (this.bmxCanCanSide > 0 ? 'OPPO CAN-CAN ' : 'CAN-CAN ') : '');
    this.addComboTrick(`${grindComboPre}${typeName}`, 180);
    if (this.audio) this.audio.playGrindLock(Boolean(s.isMetal), this.mode);
  }

  _stepGrind(dt, input, collider) {
    const g = this.grind;
    if (!g) { this.state = 'AIR'; return; }
    const s = this.settings || PRESETS.realistic;
    const grav = this.getGravity();

    // Allow seamless BMX X-Up Grind & Can-Can Grind combos (landing in OR starting/tweaking/releasing mid-Grind or Coping Stall!)
    if (this.isBike) {
      this._stepBmxXUp(dt, input, 'GRIND');
      this._stepBmxCanCan(dt, input, 'GRIND');
    }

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
    this.grindType = '';
    if (this.s3) this.s3.reset();
        this.grindCooldown = 0.34;
        this.state = 'AIR';
        this.airTime = 0;
        this.boardYaw = 0;
        this.boardPitch = 0;
      }
      return;
    }

    // Live mid-grind BMX & Skater XL dual-stick grind adjustment / combo switching!
    // Lock current grind pose while holding bumpers/triggers for X-Up Grind or Can-Can Grind so RS tweaking never swaps grind type!
    const grindComboBtns = Boolean(input.l1 || input.r1 || input.l2 || input.r2 || this.bmxXUpActive || (this.bmxCanCan || 0) > 0.20);
    if (this.isBike && this.flickState === 'IDLE' && !grindComboBtns) {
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

    // True Physics-Driven Grind Speed: real slope gravity + material-aware rail/ledge friction (NO infinite uphill clamp!)
    const slopeAccel = -g.spline.dir.y * g.sign * grav * 0.86;
    const baseFric = g.spline.baseFriction !== undefined ? g.spline.baseFriction : (g.spline.isMetal ? 0.55 : 1.15);
    const fricSetting = THREE.MathUtils.clamp((s && Number.isFinite(s.grindFriction)) ? s.grindFriction : 1.0, 0.20, 2.20);
    // Wooden deck boardslides & pegless bash grinds have slightly more friction than steel pegs/trucks on metal rails
    const contactFricMult = (this.mode === 'SKATE' && Math.abs(g.boardAngle || 0) > 0.7)
      ? 1.18
      : (this.isBike && !this.hasPegOnSide(g.sideSign || 1) ? 1.40 : 1.0);
    const grindDecel = baseFric * fricSetting * contactFricMult;
    const maxGrindSpd = THREE.MathUtils.clamp((s && s.maxSpeed ? s.maxSpeed : MAX_PUMP_SPEED) * 1.15, 11.0, 24.0);
    g.speed = Math.min(maxGrindSpd, g.speed + slopeAccel * dt - Math.sign(g.speed || 1) * grindDecel * dt);

    // If rider runs out of momentum going uphill on a rail/ledge, smoothly drop off instead of gliding forever!
    if (g.speed < 0.45) {
      const offSign = g.sideSign || 1;
      this.vel.set((g.rightX || 0) * offSign * 1.1, 0.4, (g.rightZ || 0) * offSign * 1.1);
      this.grind = null;
    this.grindType = '';
    if (this.s3) this.s3.reset();
      this.grindCooldown = 0.32;
      this.grindBalance = 0;
      this.state = 'AIR';
      this.airTime = 0;
      this.boardYaw = 0;
      this.boardPitch = 0;
      return;
    }

    g.t += g.sign * g.speed * dt;
    g.curLatOffset += (g.latOffset - g.curLatOffset) * Math.min(1, dt * 14);
    g.curYOffset += (g.yOffset - g.curYOffset) * Math.min(1, dt * 14);

    // Auto-Balanced Grind (balance is always held smoothly — no rail slip-off)
    const grindSteer = Math.abs(this.lastTriggerLean) > 0.08 ? this.lastTriggerLean : (input.steer || 0);
    this.grindBalance *= Math.exp(-12 * dt);
    g.balanceVel = 0;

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
      this.boardRoll += ((g.roll || 0) + this.grindBalance * 0.14 - this.boardRoll) * Math.min(1, dt * 14);
    }

    // Visual roll tracks live grind balance + subtle rider lean!
    const targetGrindRoll = THREE.MathUtils.clamp(grindSteer * 0.12 + this.grindBalance * 0.24, -0.30, 0.30);
    this.rollAngle += (targetGrindRoll - this.rollAngle) * Math.min(1, dt * 12);

    // FEEBLE GRIND INTENTIONAL STEER ROLL-OUT (requires strong deliberate >0.55 steer held 0.20s or LT/RT lean so balance micro-corrections never eject you!)
    if (this.isBike && g.typeName === 'FEEBLE GRIND') {
      const steerVal = input.steer || 0;
      const intentExit = Math.abs(steerVal) > 0.55 || (Math.abs(steerVal) > 0.32 && Math.abs(this.lastTriggerLean) > 0.35);
      if (intentExit) {
        g.feebleSteerTime = (g.feebleSteerTime || 0) + dt;
        this.boardYaw += (-steerVal * 0.48 - (this.boardYaw - g.boardAngle)) * Math.min(1, dt * 10);
        if (g.feebleSteerTime >= 0.20) {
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

          // Hard over-steer (>0.78) or tipping awkwardly off the coping can cause a realistic wash-out / bike tip-over when Bails are enabled!
          const hardOverSteer = Math.abs(steerVal) > 0.80 && (Math.abs(this.lastTriggerLean) > 0.35 || !towardDeck);
          if (hardOverSteer && s && s.bailsEnabled && (Number.isFinite(s.bailSensitivity) ? s.bailSensitivity : 0.65) > 0.04) {
            this.bailTimer = 0.62;
            this.bailDir = exitDirSign;
            this.rollAngle = exitDirSign * 0.55;
          }

          this.grind = null;
    this.grindType = '';
    if (this.s3) this.s3.reset();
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

    // Multi-Segment Spline Chaining (curved bowl copings & kinked handrails grind seamlessly!)
    const atStart = g.t <= 0.02 && g.sign < 0;
    const atEnd = g.t >= g.spline.len - 0.02 && g.sign > 0;
    if (atStart || atEnd) {
      const endIdx = atEnd ? 1 : 0;
      const overshoot = atEnd ? Math.max(0, g.t - g.spline.len) : Math.max(0, -g.t);
      _tmpV2.copy(g.spline.dir).multiplyScalar(g.sign);
      const nextSeg = (collider && collider.findConnectedSpline)
        ? collider.findConnectedSpline(g.spline, endIdx, _tmpV2)
        : null;
      if (nextSeg && nextSeg.spline) {
        const ns = nextSeg.spline;
        const nSign = nextSeg.sign;
        const rfX = ns.dir.x * nSign;
        const rfZ = ns.dir.z * nSign;
        const rLen = Math.hypot(rfX, rfZ) || 1;
        g.spline = ns;
        g.sign = nSign;
        g.t = nSign > 0 ? Math.min(ns.len - 0.03, 0.03 + overshoot) : Math.max(0.03, ns.len - 0.03 - overshoot);
        g.railYaw = Math.atan2(rfX, rfZ);
        g.rightX = -rfZ / rLen;
        g.rightZ = rfX / rLen;
        return;
      }

      // True end of rail/ledge -> clean natural exit momentum!
      this.vel.y = Math.max(this.vel.y, 1.35);
      this.grind = null;
    this.grindType = '';
    if (this.s3) this.s3.reset();
      this.grindCooldown = 0.25;
      this.grindBalance = 0;
      this.state = 'AIR';
      this.airTime = 0;
      this.boardYaw = 0;
      this.boardPitch = 0;
    }
  }
}
