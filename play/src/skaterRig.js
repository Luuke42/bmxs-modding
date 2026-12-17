// Ultra-High AAA Procedural Character Animation Engine (SkaterXL + BMX Streets Style)
// Rigged Phase I Clone Trooper (66 Mixamo Bones):
//   - Twist-controlled Orthonormal Analytical 2-Bone IK (zero knee/elbow twist distortion!)
//   - Automatic Clavicle (Shoulder) Reach & Shrug follow
//   - Exact World-Space Hand Palm/Grip & Boot Sole Orientation + Articulated Finger Curl
//   - Continuous Critically-Damped Pose Target Smoothing (zero frame-snapping between states!)
//   - Coupled 5-DOF Spring-Damper Body Physics (organic landing absorption, transition G-force & arm follow-through)
//   - Authentic 4-phase SkaterXL Ollie/Kickflip/Push/Manual/Grind & BMX Streets Bunnyhop/Tuck/Wiegetritt/Trick Choreography
import * as THREE from 'three';
import { BmxBikeRig } from './bmxBike.js';

const _vA = new THREE.Vector3();
const _vB = new THREE.Vector3();
const _vC = new THREE.Vector3();
const _vFrom = new THREE.Vector3();
const _vTo = new THREE.Vector3();
const _vAxis = new THREE.Vector3();
const _vProj1 = new THREE.Vector3();
const _vProj2 = new THREE.Vector3();
const _vOrtho = new THREE.Vector3();
const _qRot = new THREE.Quaternion();
const _qTwist = new THREE.Quaternion();
const _qParent = new THREE.Quaternion();
const _qParentInv = new THREE.Quaternion();
const _qDelta = new THREE.Quaternion();
const _qBoneW = new THREE.Quaternion();
const _qId = new THREE.Quaternion();
const _eul = new THREE.Euler();
const _up = new THREE.Vector3(0, 1, 0);

function smoothScalar(cur, target, rate, dt) {
  return cur + (target - cur) * (1 - Math.exp(-rate * dt));
}

function smoothVec3(cur, target, rate, dt) {
  const a = 1 - Math.exp(-rate * dt);
  cur.x += (target.x - cur.x) * a;
  cur.y += (target.y - cur.y) * a;
  cur.z += (target.z - cur.z) * a;
}

function smoothStep(edge0, edge1, x) {
  const t = THREE.MathUtils.clamp((x - edge0) / Math.max(1e-5, edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

function applyWorldDeltaToBone(bone, qWorldDelta) {
  if (!bone || !bone.parent) return;
  bone.parent.getWorldQuaternion(_qParent);
  _qParentInv.copy(_qParent).invert();
  _qDelta.copy(_qParentInv).multiply(qWorldDelta).multiply(_qParent);
  bone.quaternion.premultiply(_qDelta);
  bone.updateMatrixWorld(true);
}

/**
 * Aims bone->child along `worldDir`, and optionally controls the bone's roll/twist around its axis
 * by aligning its calibrated `localPoleAxis` toward `worldPoleDir` (prevents twisted knees & elbows!).
 */
function aimBoneWithTwist(bone, child, worldDir, localPoleAxis, worldPoleDir, weight = 1.0) {
  if (!bone || !child || !bone.parent) return;
  bone.getWorldPosition(_vA);
  child.getWorldPosition(_vB);
  _vFrom.subVectors(_vB, _vA);
  if (_vFrom.lengthSq() < 1e-10 || worldDir.lengthSq() < 1e-10) return;

  _vTo.copy(worldDir).normalize();
  _qRot.setFromUnitVectors(_vFrom.normalize(), _vTo);
  if (weight < 1.0) _qRot.slerp(_qId, 1.0 - weight);
  applyWorldDeltaToBone(bone, _qRot);

  // Twist correction around the aligned bone axis (`_vTo`) so knee/elbow hinge faces exact pole!
  if (localPoleAxis && worldPoleDir && worldPoleDir.lengthSq() > 1e-6) {
    bone.getWorldQuaternion(_qBoneW);
    _vAxis.copy(localPoleAxis).applyQuaternion(_qBoneW);

    // Project current local pole & desired world pole onto plane perpendicular to bone axis `_vTo`
    _vProj1.copy(_vAxis).addScaledVector(_vTo, -_vAxis.dot(_vTo));
    _vProj2.copy(worldPoleDir).addScaledVector(_vTo, -worldPoleDir.dot(_vTo));
    if (_vProj1.lengthSq() > 1e-6 && _vProj2.lengthSq() > 1e-6) {
      _vProj1.normalize();
      _vProj2.normalize();
      const cosA = THREE.MathUtils.clamp(_vProj1.dot(_vProj2), -1, 1);
      _vOrtho.crossVectors(_vProj1, _vProj2);
      const sinA = _vOrtho.dot(_vTo);
      const twistAng = Math.atan2(sinA, cosA) * weight;
      if (Math.abs(twistAng) > 1e-4) {
        _qTwist.setFromAxisAngle(_vTo, twistAng);
        applyWorldDeltaToBone(bone, _qTwist);
      }
    }
  }
}

/**
 * Analytical 2-Bone IK with soft knee/elbow hyper-extension damping (never snaps straight!).
 */
function solveTwoBoneMid(rootPos, targetPos, L1, L2, poleDir, outMid) {
  const toTarget = _vFrom.subVectors(targetPos, rootPos);
  let dist = toTarget.length();
  const minD = Math.abs(L1 - L2) + 0.03;
  const rawMax = (L1 + L2) * 0.985;
  if (dist < 1e-5) {
    outMid.copy(rootPos).addScaledVector(poleDir, L1);
    return;
  }
  const dir = _vTo.copy(toTarget).multiplyScalar(1 / dist);
  // Soft knee/elbow knee-lock cushion in last 6% of extension so limbs stay naturally fluid!
  const softStart = rawMax * 0.93;
  if (dist > softStart) {
    const excess = (dist - softStart) / Math.max(0.01, rawMax - softStart);
    dist = softStart + (rawMax - softStart) * Math.tanh(excess);
  }
  dist = Math.max(minD, Math.min(rawMax, dist));

  const cosA = THREE.MathUtils.clamp((L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist), -1, 1);
  const sinA = Math.sqrt(Math.max(0, 1 - cosA * cosA));

  _vOrtho.copy(poleDir).addScaledVector(dir, -poleDir.dot(dir));
  if (_vOrtho.lengthSq() < 1e-6) _vOrtho.set(0, 0, 1);
  _vOrtho.normalize();

  outMid.copy(rootPos)
    .addScaledVector(dir, cosA * L1)
    .addScaledVector(_vOrtho, sinA * L1);
}

function addLocalBoneEuler(bone, rx, ry, rz) {
  if (!bone) return;
  _eul.set(rx, ry, rz, 'YXZ');
  _qRot.setFromEuler(_eul);
  bone.quaternion.multiply(_qRot);
}

export class CloneSkaterRig {
  constructor() {
    this.root = new THREE.Group();
    this.slopeGroup = new THREE.Group();
    this.root.add(this.slopeGroup);

    // Skateboard pivot
    this.boardPivot = new THREE.Group();
    this.slopeGroup.add(this.boardPivot);
    this.boardMesh = null;

    // 20" Street BMX Bike Rig
    this.bmx = new BmxBikeRig();
    this.bmx.root.visible = false;
    this.slopeGroup.add(this.bmx.root);
    this.mode = 'SKATE';

    // Skater character pivot
    this.charPivot = new THREE.Group();
    this.slopeGroup.add(this.charPivot);
    this.modelRoot = null;
    this.bones = {};
    this.restQuats = new Map();
    this.localPoleAxes = {}; // Calibrated per-bone bind-pose hinge axes for zero-twist IK!
    this.hipsRestLocalY = 0;
    this.modelScale = 1;
    this.legL1 = 0.42;
    this.legL2 = 0.40;
    this.armL1 = 0.28;
    this.armL2 = 0.27;
    this.ready = false;

    // Coupled 5-DOF Spring-Damper Body Physics (organic looseness, landing shock & follow-through!)
    this.sprHipY = 0;
    this.sprHipVy = 0;
    this.sprPitch = 0;
    this.sprPitchV = 0;
    this.sprRoll = 0;
    this.sprRollV = 0;
    this.sprHeadPitch = 0;
    this.sprHeadPitchV = 0;
    this.sprArmDrop = 0;
    this.sprArmDropV = 0;
    this.prevVelY = 0;
    this.prevSpeed = 0;

    // Continuously smoothed pose channels (eliminates EVERY harsh frame-pop between states!)
    this.sm = {
      init: false,
      stanceYaw: -1.12,
      hipDrop: 0.14,
      hipShiftX: 0,
      hipShiftZ: 0,
      torsoPitch: 0.18,
      torsoRoll: 0,
      headYaw: 0,
      headPitch: -0.1,
      footL: new THREE.Vector3(0.1, 0.15, 0.2),
      footR: new THREE.Vector3(-0.1, 0.15, -0.2),
      handL: new THREE.Vector3(0.32, 1.0, 0.35),
      handR: new THREE.Vector3(-0.32, 1.0, -0.25),
      gripCurlL: 0.4,
      gripCurlR: 0.4,
      anklePitchL: 0,
      anklePitchR: 0,
    };

    // Grind spark pool
    this.sparks = [];
    this.sparkGroup = new THREE.Group();
    this.root.add(this.sparkGroup);
    const sGeo = new THREE.BoxGeometry(0.024, 0.024, 0.095);
    const sMat = new THREE.MeshBasicMaterial({ color: 0xffd260 });
    for (let i = 0; i < 18; i++) {
      const m = new THREE.Mesh(sGeo, sMat);
      m.visible = false;
      this.sparkGroup.add(m);
      this.sparks.push({ mesh: m, vel: new THREE.Vector3(), life: 0 });
    }
  }

  async load(gltfLoader, cloneUrl, boardUrl, texLoader = null) {
    if (texLoader) {
      this.bmx.loadRealParts(gltfLoader, texLoader);
    }

    // 1. Load 8.25" skateboard GLB
    try {
      const bGltf = await gltfLoader.loadAsync(boardUrl);
      const bScene = bGltf.scene;
      bScene.traverse((o) => {
        if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; }
      });
      bScene.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(bScene);
      const size = new THREE.Vector3();
      const center = new THREE.Vector3();
      box.getSize(size);
      box.getCenter(center);
      const longDim = Math.max(size.x, size.z, 0.1);
      const s = 0.81 / longDim;
      bScene.scale.setScalar(s);
      if (size.x > size.z) bScene.rotation.y = Math.PI * 0.5;
      bScene.position.set(-center.x * s, -box.min.y * s, -center.z * s);
      if (size.x > size.z) bScene.position.set(-center.z * s, -box.min.y * s, center.x * s);
      this.boardPivot.add(bScene);
      this.boardMesh = bScene;
    } catch {
      this._buildFallbackBoard();
    }

    // 2. Load rigged Phase I Clone Trooper GLB (66 Mixamo joints)
    const cGltf = await gltfLoader.loadAsync(cloneUrl);
    const scene = cGltf.scene;
    scene.traverse((obj) => {
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        if (obj.isSkinnedMesh) obj.frustumCulled = false;
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const mat of mats) {
          if (mat && mat.isMeshStandardMaterial) {
            mat.envMapIntensity = 1.1;
            mat.needsUpdate = true;
          }
        }
      }
      if (obj.isBone) {
        // Strip trailing _NNN index cleanly without colliding `_end` bones with main joints!
        const cleanName = obj.name.replace(/_\d+$/, '');
        if (!this.bones[cleanName]) this.bones[cleanName] = obj;
        this.restQuats.set(obj, obj.quaternion.clone());
      }
    });

    scene.updateMatrixWorld(true);
    let minY = Infinity, maxY = -Infinity;
    const tmp = new THREE.Vector3();
    scene.traverse((o) => {
      if (!o.isBone) return;
      o.getWorldPosition(tmp);
      if (tmp.y < minY) minY = tmp.y;
      if (tmp.y > maxY) maxY = tmp.y;
    });
    const rawH = Math.max(0.1, (maxY - minY) * 1.04);
    const scale = 1.78 / rawH;
    this.modelScale = scale;

    // Self-calibrate facing (+Z) from LeftFoot -> LeftToeBase
    let yawFix = 0;
    if (this.bones.LeftFoot && this.bones.LeftToeBase) {
      const fp = new THREE.Vector3();
      const tp = new THREE.Vector3();
      this.bones.LeftFoot.getWorldPosition(fp);
      this.bones.LeftToeBase.getWorldPosition(tp);
      if (tp.z - fp.z < -0.001) yawFix = Math.PI;
    }

    const holder = new THREE.Group();
    holder.scale.setScalar(scale);
    holder.rotation.y = yawFix;
    const hipsW = new THREE.Vector3();
    if (this.bones.Hips) {
      this.bones.Hips.getWorldPosition(hipsW);
      this.hipsRestLocalY = this.bones.Hips.position.y;
    }
    const groundY = minY - rawH * 0.03;
    const cosY = Math.cos(yawFix);
    holder.position.set(-hipsW.x * scale * cosY, -groundY * scale, -hipsW.z * scale * cosY);
    holder.add(scene);
    this.charPivot.add(holder);
    this.modelRoot = holder;

    // Measure exact limb lengths & calibrate bind-pose twist pole axes for ZERO limb twist distortion!
    this.root.updateMatrixWorld(true);
    const p1 = new THREE.Vector3(), p2 = new THREE.Vector3(), p3 = new THREE.Vector3();
    if (this.bones.LeftUpLeg && this.bones.LeftLeg && this.bones.LeftFoot) {
      this.bones.LeftUpLeg.getWorldPosition(p1);
      this.bones.LeftLeg.getWorldPosition(p2);
      this.bones.LeftFoot.getWorldPosition(p3);
      this.legL1 = p1.distanceTo(p2);
      this.legL2 = p2.distanceTo(p3);
    }
    if (this.bones.LeftArm && this.bones.LeftForeArm && this.bones.LeftHand) {
      this.bones.LeftArm.getWorldPosition(p1);
      this.bones.LeftForeArm.getWorldPosition(p2);
      this.bones.LeftHand.getWorldPosition(p3);
      this.armL1 = p1.distanceTo(p2);
      this.armL2 = p2.distanceTo(p3);
    }

    // Calibrate which local axis of each limb points along world +Z (knees forward) or -Z (elbows back) in bind pose!
    const calibrateLocalAxis = (bone, worldDir) => {
      if (!bone) return null;
      const qInv = new THREE.Quaternion();
      bone.getWorldQuaternion(qInv).invert();
      return worldDir.clone().normalize().applyQuaternion(qInv).normalize();
    };
    const worldFwd = new THREE.Vector3(0, 0, 1);
    const worldBack = new THREE.Vector3(0, 0, -1);
    const worldDown = new THREE.Vector3(0, -1, 0);
    this.localPoleAxes = {
      LeftUpLeg: calibrateLocalAxis(this.bones.LeftUpLeg, worldFwd),
      LeftLeg: calibrateLocalAxis(this.bones.LeftLeg, worldFwd),
      RightUpLeg: calibrateLocalAxis(this.bones.RightUpLeg, worldFwd),
      RightLeg: calibrateLocalAxis(this.bones.RightLeg, worldFwd),
      LeftArm: calibrateLocalAxis(this.bones.LeftArm, worldBack),
      LeftForeArm: calibrateLocalAxis(this.bones.LeftForeArm, worldBack),
      RightArm: calibrateLocalAxis(this.bones.RightArm, worldBack),
      RightForeArm: calibrateLocalAxis(this.bones.RightForeArm, worldBack),
      LeftHandPalm: calibrateLocalAxis(this.bones.LeftHand, worldDown),
      RightHandPalm: calibrateLocalAxis(this.bones.RightHand, worldDown),
    };

    this.ready = true;
  }

  _buildFallbackBoard() {
    const deck = new THREE.Mesh(
      new THREE.BoxGeometry(0.21, 0.014, 0.80),
      new THREE.MeshStandardMaterial({ color: 0x1e2024, roughness: 0.9 })
    );
    deck.position.y = 0.088;
    deck.castShadow = true;
    this.boardPivot.add(deck);

    const wGeo = new THREE.CylinderGeometry(0.027, 0.027, 0.032, 12);
    wGeo.rotateZ(Math.PI * 0.5);
    const wMat = new THREE.MeshStandardMaterial({ color: 0xf0ead8, roughness: 0.4 });
    for (const z of [-0.23, 0.23]) {
      for (const x of [-0.085, 0.085]) {
        const w = new THREE.Mesh(wGeo, wMat);
        w.position.set(x, 0.028, z);
        this.boardPivot.add(w);
      }
    }
  }

  setMode(mode) {
    this.mode = mode === 'BMX' ? 'BMX' : 'SKATE';
    this.boardPivot.visible = this.mode === 'SKATE';
    this.bmx.root.visible = this.mode === 'BMX';
    this.sm.init = false;
    if (this.mode === 'SKATE') {
      this.charPivot.position.set(0, 0, 0);
      this.charPivot.rotation.set(0, 0, 0);
    }
  }

  _stepBodySprings(dt, phys) {
    const hdt = Math.min(dt, 0.04);
    const hSpeed = Math.hypot(phys.vel.x, phys.vel.z);

    // 1. Landing impact impulse -> soft organic multi-joint shock absorption!
    if (phys.landImpulse > 0.2) {
      const imp = Math.min(10.0, phys.landImpulse);
      this.sprHipVy -= imp * 0.44;
      this.sprPitchV += imp * 0.62;
      this.sprHeadPitchV += imp * 0.92;
      this.sprArmDropV -= imp * 0.55;
    }

    // 2. Longitudinal acceleration inertia (leaning slightly forward on brake, back on burst!)
    const dvHoriz = (hSpeed - this.prevSpeed) / Math.max(hdt, 0.008);
    this.prevSpeed = hSpeed;
    const accelLean = THREE.MathUtils.clamp(-dvHoriz * 0.012, -0.10, 0.14);

    // 3. Transition G-force compression when pumping curved ramps
    const dvY = (phys.vel.y - this.prevVelY) / Math.max(hdt, 0.008);
    this.prevVelY = phys.vel.y;
    const gCompress = phys.state === 'GROUND' && phys.groundNormal.y < 0.92
      ? THREE.MathUtils.clamp(-dvY * 0.0045, -0.04, 0.10)
      : 0;

    // Critically-damped loose spring integration
    this.sprHipVy += ((-gCompress - this.sprHipY) * 58.0 - this.sprHipVy * 9.6) * hdt;
    this.sprHipY = THREE.MathUtils.clamp(this.sprHipY + this.sprHipVy * hdt, -0.26, 0.14);

    this.sprPitchV += ((accelLean - this.sprPitch) * 44.0 - this.sprPitchV * 8.2) * hdt;
    this.sprPitch = THREE.MathUtils.clamp(this.sprPitch + this.sprPitchV * hdt, -0.30, 0.45);

    const targetBodyRoll = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? (phys.rollAngle || 0) : 0;
    this.sprRollV += ((targetBodyRoll - this.sprRoll) * 42.0 - this.sprRollV * 8.0) * hdt;
    this.sprRoll = THREE.MathUtils.clamp(this.sprRoll + this.sprRollV * hdt, -0.58, 0.58);

    this.sprHeadPitchV += ((0 - this.sprHeadPitch) * 50.0 - this.sprHeadPitchV * 7.6) * hdt;
    this.sprHeadPitch = THREE.MathUtils.clamp(this.sprHeadPitch + this.sprHeadPitchV * hdt, -0.32, 0.42);

    this.sprArmDropV += ((0 - this.sprArmDrop) * 34.0 - this.sprArmDropV * 6.8) * hdt;
    this.sprArmDrop = THREE.MathUtils.clamp(this.sprArmDrop + this.sprArmDropV * hdt, -0.28, 0.24);
  }

  update(dt, phys) {
    if (phys.mode && phys.mode !== this.mode) this.setMode(phys.mode);

    this.root.position.copy(phys.pos);
    const slopeQuat = new THREE.Quaternion().setFromUnitVectors(_up, phys.smoothNormal);
    const yawQuat = new THREE.Quaternion().setFromAxisAngle(_up, phys.yaw);
    this.slopeGroup.quaternion.copy(slopeQuat).multiply(yawQuat);

    this._stepBodySprings(dt, phys);
    this._updateSparks(dt, phys);

    if (this.mode === 'BMX') {
      this.bmx.update(dt, phys);
      if (this.ready) this._updateBmxPose(dt, phys);
      return;
    }

    // Skateboard transform (authentic carve roll, manual tilt, ollie pop curve & flip/shuv spins!)
    const airLift = phys.state === 'AIR' ? Math.sin(Math.min(1, phys.trickTimer / 0.36) * Math.PI) * 0.14 : 0;
    this.boardPivot.position.set(0, airLift, 0);
    const carveRoll = phys.state === 'GROUND' ? (phys.rollAngle || 0) * 0.65 : 0;
    this.boardPivot.rotation.order = 'YXZ';
    this.boardPivot.rotation.set(-phys.boardPitch, phys.boardYaw, phys.boardRoll + carveRoll);

    if (this.ready) this._updateSkatePose(dt, phys);
  }

  // ============================================================================
  // ULTRA-HIGH SKATERXL SKATEBOARD ANIMATION SYSTEM
  // ============================================================================
  _updateSkatePose(dt, phys) {
    for (const [bone, q] of this.restQuats) bone.quaternion.copy(q);

    const B = this.bones;
    const hdt = Math.min(dt, 0.04);
    const tNow = performance.now() * 0.001;
    const hSpeed = Math.hypot(phys.vel.x, phys.vel.z);

    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const pushing = phys.pushPhase > 0.001;
    const sw = Boolean(phys.isSwitch); // false = Regular (Left front, chest -X), true = Switch (Right front, chest +X)
    const stSign = sw ? 1 : -1;

    // 1. Target Pelvis, Stance & Spine (SkaterXL loose natural posture, mirrored cleanly for Regular vs Switch!)
    const breath = Math.sin(tNow * 2.1) * 0.012;
    const cruiseBob = !isAir && hSpeed > 0.5 ? Math.sin(tNow * 6.5) * 0.008 : 0;

    // Push stroke turns hips & shoulders smoothly forward (+Z); Regular = -63 deg, Switch = +63 deg!
    const pushEnv = pushing ? Math.sin(phys.pushPhase * Math.PI) : 0;
    const targetStanceYaw = THREE.MathUtils.lerp(stSign * 1.10, stSign * 0.22, pushEnv) + (isGrind ? phys.boardYaw * 0.52 : 0);

    // Asymmetric Ollie/Flip air knee tuck: rises cleanly, tucks at apex, extends softly for landing!
    const trickT = isAir ? Math.min(1, phys.trickTimer / Math.max(0.28, phys.trickDuration)) : 0;
    const airApex = isAir ? Math.sin(Math.min(1, phys.airTime / 0.58) * Math.PI) : 0;
    const popExplosion = isAir && trickT < 0.22 ? Math.sin((trickT / 0.22) * Math.PI) : 0;

    const baseSquat = 0.11 + Math.min(0.05, hSpeed * 0.006) + cruiseBob;
    const targetHipDrop = THREE.MathUtils.clamp(
      baseSquat
      + phys.crouchAmt * 0.26
      - this.sprHipY
      + pushEnv * 0.14
      + (isGrind ? 0.14 : 0)
      + (isManual ? 0.10 : 0)
      + phys.grabAmt * 0.14
      - popExplosion * 0.09
      - airApex * 0.06,
      0.03,
      0.40
    );

    const targetShiftZ = isManual
      ? (phys.manualType === 'MANUAL' ? -0.14 : 0.14)
      : (pushing ? pushEnv * 0.12 : 0);
    const targetShiftX = isGrind ? phys.grindBalance * 0.08 : (isManual ? phys.manualBalance * 0.06 : 0);

    const targetTorsoPitch = 0.14
      + phys.crouchAmt * 0.26
      + this.sprPitch * 0.85
      + pushEnv * 0.22
      + phys.grabAmt * 0.34
      - popExplosion * 0.10;
    const targetTorsoRoll = this.sprRoll * 0.72 + (isGrind ? -phys.grindBalance * 0.16 : 0);

    // 2. Target Foot Positions (mirrored cleanly for Regular vs Switch stance!)
    const boardTopY = 0.162; // Ankle height above 0.092 m deck top so boot soles rest FLUSH on grip tape!
    const tgtFront = new THREE.Vector3(sw ? -0.02 : 0.02, boardTopY, 0.21);
    const tgtBack = new THREE.Vector3(sw ? 0.02 : -0.02, boardTopY, -0.25);
    let tgtAnkleFront = 0;
    let tgtAnkleBack = 0;

    if (pushing) {
      // Authentic SkaterXL Push: back leg (Right in Regular, Left in Switch!) swings & pushes off asphalt!
      const p = phys.pushPhase;
      const forwardReach = Math.sin(p * Math.PI * 2.0);
      const groundDip = smoothStep(0.14, 0.32, p) * (1 - smoothStep(0.62, 0.84, p));
      tgtBack.set(
        stSign * 0.25 * Math.sin(p * Math.PI),
        THREE.MathUtils.lerp(boardTopY + 0.06, 0.075, groundDip),
        forwardReach * 0.36 - 0.10
      );
      tgtAnkleBack = -groundDip * 0.22 + (1 - groundDip) * 0.15;
      tgtFront.set(sw ? -0.02 : 0.02, boardTopY, 0.20);
    } else if (isAir) {
      // SkaterXL 4-Phase Ollie / Flip Leg Choreography!
      const isFlip = !phys.trickCaught && Math.abs(phys.targetRoll) > 0.5;
      const flickDir = Math.sign(phys.targetRoll) * (sw ? -1 : 1);
      const flickPeak = isFlip ? Math.sin(smoothStep(0.12, 0.65, trickT) * Math.PI) : 0;

      const frontLift = smoothStep(0.0, 0.38, trickT) * 0.26 + airApex * 0.16;
      tgtFront.set(
        (sw ? -0.02 : 0.02) - flickPeak * flickDir * 0.19,
        boardTopY + frontLift,
        0.22 + flickPeak * 0.15
      );
      tgtAnkleFront = flickPeak * 0.38 - airApex * 0.18;

      const backPopSnap = trickT < 0.22 ? Math.sin((trickT / 0.22) * Math.PI) : 0;
      const backLift = smoothStep(0.18, 0.58, trickT) * 0.25 + airApex * 0.15;
      tgtBack.set(
        sw ? 0.02 : -0.02,
        boardTopY - backPopSnap * 0.06 + backLift,
        -0.26 - backPopSnap * 0.06
      );
      tgtAnkleBack = -backPopSnap * 0.45;
    } else if (isManual) {
      const dir = phys.manualType === 'MANUAL' ? 1 : -1;
      tgtFront.y += dir * 0.055;
      tgtBack.y -= dir * 0.045;
    } else if (isGrind) {
      const cB = Math.cos(phys.boardYaw), sB = Math.sin(phys.boardYaw);
      const fx = tgtFront.x * cB + tgtFront.z * sB;
      const fz = -tgtFront.x * sB + tgtFront.z * cB;
      const bx = tgtBack.x * cB + tgtBack.z * sB;
      const bz = -tgtBack.x * sB + tgtBack.z * cB;
      tgtFront.set(fx, boardTopY + phys.boardPitch * 0.16, fz);
      tgtBack.set(bx, boardTopY - phys.boardPitch * 0.16, bz);
    }

    // Map Front/Back targets to actual Left/Right legs based on Regular vs Switch!
    const tgtFootL = sw ? tgtBack : tgtFront;
    const tgtFootR = sw ? tgtFront : tgtBack;
    const tgtAnkleL = sw ? tgtAnkleBack : tgtAnkleFront;
    const tgtAnkleR = sw ? tgtAnkleFront : tgtAnkleBack;

    // 3. Target Hand Positions (SkaterXL loose arms, mirrored for Regular vs Switch!)
    const bal = isGrind ? phys.grindBalance : (isManual ? phys.manualBalance : phys.carveLean * 0.4);
    const waveL = Math.sin(tNow * 2.6) * 0.032;
    const waveR = Math.sin(tNow * 2.6 + 1.4) * 0.032;

    const armHeightBase = 0.88 - targetHipDrop * 0.72 + this.sprArmDrop * 0.55
      - phys.crouchAmt * 0.14
      + popExplosion * 0.34
      + airApex * 0.22
      + (isGrind ? 0.18 : 0)
      + (isManual ? 0.14 : 0);

    const armSpread = 0.28 + phys.crouchAmt * 0.08 + popExplosion * 0.26 + airApex * 0.20 + (isGrind ? 0.28 : 0) + (isManual ? 0.22 : 0);
    const pushSwing = pushing ? Math.sin(phys.pushPhase * Math.PI * 2) * 0.28 : 0;

    const tgtHandL = new THREE.Vector3(
      0.16 + armSpread * 0.45,
      armHeightBase + bal * 0.18 + waveL,
      (sw ? -0.28 + pushSwing : 0.30 - pushSwing) + (sw ? -0.06 : 0.08) + phys.crouchAmt * 0.08
    );
    const tgtHandR = new THREE.Vector3(
      -0.18 - armSpread * 0.45,
      armHeightBase - bal * 0.18 + waveR,
      (sw ? 0.30 - pushSwing : -0.28 + pushSwing) + (sw ? 0.08 : -0.06) + phys.crouchAmt * 0.10
    );

    // Smooth Hand-to-Board Grab IK
    if (phys.grabAmt > 0.02) {
      const grabEdge = new THREE.Vector3(phys.grabType === 'INDY GRAB' ? -0.11 : 0.11, 0.16, 0.02)
        .applyMatrix4(this.boardPivot.matrixWorld);
      const grabLocal = this.slopeGroup.worldToLocal(grabEdge);
      if (phys.grabType === 'INDY GRAB') {
        tgtHandR.lerp(grabLocal, phys.grabAmt);
        tgtHandL.y += phys.grabAmt * 0.32;
        tgtHandL.x += phys.grabAmt * 0.16;
      } else {
        tgtHandL.lerp(grabLocal, phys.grabAmt);
        tgtHandR.y += phys.grabAmt * 0.32;
        tgtHandR.x -= phys.grabAmt * 0.16;
      }
    }

    // 4. Critically-Damped Continuous Smoothing across ALL pose channels (ZERO snapping!)
    const rate = isAir ? 22 : 14;
    if (!this.sm.init) {
      this.sm.init = true;
      this.sm.stanceYaw = targetStanceYaw;
      this.sm.hipDrop = targetHipDrop;
      this.sm.hipShiftX = targetShiftX;
      this.sm.hipShiftZ = targetShiftZ;
      this.sm.torsoPitch = targetTorsoPitch;
      this.sm.torsoRoll = targetTorsoRoll;
      this.sm.footL.copy(tgtFootL);
      this.sm.footR.copy(tgtFootR);
      this.sm.handL.copy(tgtHandL);
      this.sm.handR.copy(tgtHandR);
    } else {
      this.sm.stanceYaw = smoothScalar(this.sm.stanceYaw, targetStanceYaw, 12, hdt);
      this.sm.hipDrop = smoothScalar(this.sm.hipDrop, targetHipDrop, 18, hdt);
      this.sm.hipShiftX = smoothScalar(this.sm.hipShiftX, targetShiftX, 14, hdt);
      this.sm.hipShiftZ = smoothScalar(this.sm.hipShiftZ, targetShiftZ, 14, hdt);
      this.sm.torsoPitch = smoothScalar(this.sm.torsoPitch, targetTorsoPitch, 16, hdt);
      this.sm.torsoRoll = smoothScalar(this.sm.torsoRoll, targetTorsoRoll, 16, hdt);
      this.sm.anklePitchL = smoothScalar(this.sm.anklePitchL, tgtAnkleL, 22, hdt);
      this.sm.anklePitchR = smoothScalar(this.sm.anklePitchR, tgtAnkleR, 22, hdt);
      smoothVec3(this.sm.footL, tgtFootL, rate, hdt);
      smoothVec3(this.sm.footR, tgtFootR, rate, hdt);
      smoothVec3(this.sm.handL, tgtHandL, 14, hdt);
      smoothVec3(this.sm.handR, tgtHandR, 14, hdt);
    }

    // 5. Apply Pelvis, Counter-Rotated Spine, Breathing & Look-Ahead Head
    this.charPivot.position.set(this.sm.hipShiftX, 0, this.sm.hipShiftZ);
    this.charPivot.rotation.set(0, 0, 0);

    if (B.Hips) {
      B.Hips.position.y = this.hipsRestLocalY - (this.sm.hipDrop + breath) / this.modelScale;
      addLocalBoneEuler(B.Hips, this.sm.torsoPitch * 0.65, this.sm.stanceYaw, this.sm.torsoRoll * 0.75);
    }

    const spineTwist = -this.sm.stanceYaw * 0.34;
    const spineFlex = this.sm.torsoPitch * 0.45;
    addLocalBoneEuler(B.Spine, spineFlex * 0.40, spineTwist * 0.34, this.sm.torsoRoll * 0.15);
    addLocalBoneEuler(B.Spine1, spineFlex * 0.35, spineTwist * 0.34, this.sm.torsoRoll * 0.10);
    addLocalBoneEuler(B.Spine2, spineFlex * 0.25 + breath * 1.4, spineTwist * 0.32, 0);

    // Look ahead into your turn direction (or glance back over shoulder while rolling Fakie before pushing!)
    const fakieLookSkate = phys.isFakie ? -stSign * 0.95 : 0;
    const headYaw = -this.sm.stanceYaw * 0.66 - phys.carveLean * 0.24 + fakieLookSkate;
    const headPitch = -0.14 - this.sm.torsoPitch * 0.48 + this.sprHeadPitch;
    addLocalBoneEuler(B.Neck, headPitch * 0.42, headYaw * 0.46, 0);
    addLocalBoneEuler(B.Head, headPitch * 0.58, headYaw * 0.54, 0);

    this.root.updateMatrixWorld(true);

    // 6. Solve Twist-Free 2-Bone Leg IK + Flat Sole Orientation
    const fLW = this.sm.footL.clone().applyMatrix4(this.slopeGroup.matrixWorld);
    const fRW = this.sm.footR.clone().applyMatrix4(this.slopeGroup.matrixWorld);
    const kneePoleSkate = new THREE.Vector3(
      Math.sin(this.sm.stanceYaw) * 0.90,
      0.16,
      Math.cos(this.sm.stanceYaw) * 0.45
    ).applyQuaternion(this.slopeGroup.quaternion).normalize();

    this._solveLegIK('Left', fLW, kneePoleSkate, this.sm.stanceYaw, sw && pushing, this.sm.anklePitchL);
    this._solveLegIK('Right', fRW, kneePoleSkate, this.sm.stanceYaw, !sw && pushing, this.sm.anklePitchR);

    // 7. Solve Clavicle Follow + Twist-Free 2-Bone Arm IK + Loose Relaxed Fingers
    const hLW = this.sm.handL.clone().applyMatrix4(this.slopeGroup.matrixWorld);
    const hRW = this.sm.handR.clone().applyMatrix4(this.slopeGroup.matrixWorld);
    const elbowPoleL = new THREE.Vector3(0.72, -0.45, -0.42).applyQuaternion(this.slopeGroup.quaternion).normalize();
    const elbowPoleR = new THREE.Vector3(-0.72, -0.45, -0.42).applyQuaternion(this.slopeGroup.quaternion).normalize();

    this._solveArmIK('Left', hLW, elbowPoleL, null, 0.32);
    this._solveArmIK('Right', hRW, elbowPoleR, null, 0.32);
  }

  // ============================================================================
  // ULTRA-HIGH BMX STREETS ANIMATION SYSTEM
  // ============================================================================
  _updateBmxPose(dt, phys) {
    for (const [bone, q] of this.restQuats) bone.quaternion.copy(q);

    const B = this.bones;
    const hdt = Math.min(dt, 0.04);
    const tNow = performance.now() * 0.001;
    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const pedaling = phys.pushPhase > 0.001 && !phys.isFakie;

    const td = phys.bmxTurndown || 0;
    const sup = phys.bmxSuperman || 0;
    const nh = phys.bmxNoHander || 0;
    const tb = phys.bmxToboggan || 0;
    const nf = phys.bmxNoFooter || 0;
    const tuck = phys.tuckAmt || 0;
    const hopT = isAir && !phys.trickCaught ? (phys.bmxHopPhase || 0) : 0;

    // 1. 4-Phase Bunnyhop & Out-of-the-Saddle Wiegetritt Body Flow!
    const breath = Math.sin(tNow * 2.2) * 0.010;
    const crankSin = Math.sin(this.bmx.crankAngle);
    const crankCos = Math.cos(this.bmx.crankAngle);
    const pedalSprint = pedaling ? 1.0 : 0.0;

    // Bunnyhop weight transfer: Preload forward -> Pull-up backward -> Tuck & Level forward!
    const hopPullBack = isAir && !phys.bmxIsNollie && hopT > 0
      ? (hopT < 0.40 ? Math.sin((hopT / 0.40) * Math.PI) * -0.16 : Math.sin(((hopT - 0.40) / 0.60) * Math.PI) * 0.07)
      : (isAir && phys.bmxIsNollie && hopT > 0 ? Math.sin(hopT * Math.PI) * 0.14 : 0);
    const hopTuckLift = isAir && hopT > 0.16 ? Math.sin(Math.min(1, (hopT - 0.16) / 0.72) * Math.PI) * 0.09 : 0;

    const manualShiftZ = isManual ? (phys.manualType === 'MANUAL' ? -0.17 : 0.16) : 0;
    const tgtHipZ = -0.06 + manualShiftZ + phys.crouchAmt * 0.07 + hopPullBack + pedalSprint * 0.05 - sup * 0.44;
    const tgtHipX = (isAir ? phys.bmxTabletop * -0.12 + td * 0.12 : 0) + pedalSprint * crankCos * 0.035;
    const tgtHipDrop = THREE.MathUtils.clamp(
      0.13
      + phys.crouchAmt * 0.22
      - this.sprHipY
      + (isAir && hopT > 0.22 ? Math.sin(Math.min(1, (hopT - 0.22) / 0.70) * Math.PI) * 0.12 : 0)
      + tuck * 0.24
      + pedalSprint * (Math.abs(crankSin) * 0.045 - 0.035) // Rises out of saddle when sprinting!
      + (isGrind ? 0.08 : 0)
      - sup * 0.14
      - nh * 0.08,
      0.03,
      0.40
    );

    const tgtTorsoPitch = 0.34
      + phys.crouchAmt * 0.20
      + this.sprPitch * 0.85
      + pedalSprint * 0.10
      - (isManual ? 0.16 : 0)
      - nh * 0.32
      + sup * 0.44
      + tuck * 0.16;
    const tgtTorsoRoll = this.sprRoll + (isAir ? phys.bmxTabletop * 0.38 - td * 0.24 : 0) - pedalSprint * crankCos * 0.06;

    if (!this.sm.init) {
      this.sm.init = true;
      this.sm.hipDrop = tgtHipDrop;
      this.sm.hipShiftX = tgtHipX;
      this.sm.hipShiftZ = tgtHipZ;
      this.sm.torsoPitch = tgtTorsoPitch;
      this.sm.torsoRoll = tgtTorsoRoll;
    } else {
      this.sm.hipDrop = smoothScalar(this.sm.hipDrop, tgtHipDrop, 18, hdt);
      this.sm.hipShiftX = smoothScalar(this.sm.hipShiftX, tgtHipX, 16, hdt);
      this.sm.hipShiftZ = smoothScalar(this.sm.hipShiftZ, tgtHipZ, 16, hdt);
      this.sm.torsoPitch = smoothScalar(this.sm.torsoPitch, tgtTorsoPitch, 16, hdt);
      this.sm.torsoRoll = smoothScalar(this.sm.torsoRoll, tgtTorsoRoll, 16, hdt);
    }

    const airLift = isAir ? Math.sin(Math.min(1, phys.airTime / 0.55) * Math.PI) * 0.05 + hopTuckLift : 0;
    this.charPivot.position.set(this.sm.hipShiftX, 0.20 + airLift + sup * 0.24, this.sm.hipShiftZ);
    this.charPivot.rotation.order = 'YXZ';
    this.charPivot.rotation.set(
      -(phys.bmxFlipPitch || 0) - phys.boardPitch * 0.38 + sup * 0.72 - td * 0.24,
      (isGrind ? phys.boardYaw * 0.75 : 0) - td * 0.44,
      this.sm.torsoRoll
    );

    if (B.Hips) {
      B.Hips.position.y = this.hipsRestLocalY - (this.sm.hipDrop + breath) / this.modelScale;
      const hipRoll = (isGrind ? -phys.grindBalance * 0.14 : 0) - this.sm.torsoRoll * 0.15;
      addLocalBoneEuler(B.Hips, this.sm.torsoPitch * 0.72, td * 0.58 + pedalSprint * crankCos * 0.08, hipRoll);
    }

    // Loose spring-damped spine & look-ahead head (turns naturally over shoulder in Fakie!)
    const fakieLook = phys.isFakie ? 0.46 : 0;
    const turnLook = -phys.carveLean * 0.22;
    const spineFlex = this.sm.torsoPitch * 0.38;
    addLocalBoneEuler(B.Spine, spineFlex * 0.40, -td * 0.22 + fakieLook * 0.24 - pedalSprint * crankCos * 0.06, 0);
    addLocalBoneEuler(B.Spine1, spineFlex * 0.35, -td * 0.18 + fakieLook * 0.24, 0);
    addLocalBoneEuler(B.Spine2, spineFlex * 0.25 + breath * 1.4, -td * 0.15 + fakieLook * 0.18, 0);

    const headPitch = -0.24 - this.sm.torsoPitch * 0.42 + this.sprHeadPitch + nh * 0.14;
    addLocalBoneEuler(B.Neck, headPitch * 0.44, turnLook * 0.45 + fakieLook * 0.45, 0);
    addLocalBoneEuler(B.Head, headPitch * 0.56, turnLook * 0.55 + fakieLook * 0.55, 0);

    this.root.updateMatrixWorld(true);

    // 2. Exact Pedal IK Targets (+ smooth trick choreography for Tailwhip CW/CCW, Superman, No Footer!)
    const lPedW = new THREE.Vector3();
    const rPedW = new THREE.Vector3();
    this.bmx.leftPedalAnchor.getWorldPosition(lPedW);
    this.bmx.rightPedalAnchor.getWorldPosition(rPedW);

    const whipActive = Math.abs(phys.bmxTailwhip) > 0.10 && !phys.trickCaught;
    if (whipActive) {
      const t = Math.min(1, phys.trickTimer / Math.max(0.25, phys.trickDuration));
      const cw = phys.bmxTargetTailwhip < 0;
      const lift = Math.sin(t * Math.PI);
      const kickPulse = t < 0.28 ? Math.sin((t / 0.28) * Math.PI) : 0;
      const kickSide = cw ? -0.18 : 0.18;
      const lHover = new THREE.Vector3(0.18 + (cw ? kickSide * kickPulse : 0), 0.56 + lift * 0.18, -0.04 - lift * 0.08).applyMatrix4(this.slopeGroup.matrixWorld);
      const rHover = new THREE.Vector3(-0.18 + (!cw ? kickSide * kickPulse : 0), 0.54 + lift * 0.16, -0.12 - lift * 0.06).applyMatrix4(this.slopeGroup.matrixWorld);
      const blend = Math.min(1, lift * 1.75);
      lPedW.lerp(lHover, blend);
      rPedW.lerp(rHover, blend);
    }
    if (sup > 0.02) {
      const lSup = new THREE.Vector3(0.16, 1.08, -1.20).applyMatrix4(this.slopeGroup.matrixWorld);
      const rSup = new THREE.Vector3(-0.16, 1.05, -1.20).applyMatrix4(this.slopeGroup.matrixWorld);
      lPedW.lerp(lSup, sup);
      rPedW.lerp(rSup, sup);
    } else if (nf > 0.02) {
      const lNf = new THREE.Vector3(0.60, 0.50, 0.12).applyMatrix4(this.slopeGroup.matrixWorld);
      const rNf = new THREE.Vector3(-0.60, 0.50, -0.08).applyMatrix4(this.slopeGroup.matrixWorld);
      lPedW.lerp(lNf, nf);
      rPedW.lerp(rNf, nf);
    }

    const barSpinActive = Math.abs(phys.bmxBarSpin) > 0.10 && !phys.trickCaught;
    const pinchSeat = (barSpinActive ? 0.55 : 0) + nh * 0.70;
    const kneePoleL = new THREE.Vector3(td * 0.45 - pinchSeat * 0.36 + 0.12, 0.22, 1.0).applyQuaternion(this.slopeGroup.quaternion).normalize();
    const kneePoleR = new THREE.Vector3(td * 0.45 + pinchSeat * 0.36 - 0.12, 0.22, 1.0).applyQuaternion(this.slopeGroup.quaternion).normalize();

    this._solveLegIK('Left', lPedW, kneePoleL, 0, true, 0);
    this._solveLegIK('Right', rPedW, kneePoleR, 0, true, 0);

    // 3. Exact Handlebar Grip IK Targets (+ Barspin CW/CCW throw/catch, No Hander wings, Toboggan seat grab!)
    const lGripW = new THREE.Vector3();
    const rGripW = new THREE.Vector3();
    this.bmx.leftGripAnchor.getWorldPosition(lGripW);
    this.bmx.rightGripAnchor.getWorldPosition(rGripW);

    let curlL = 0.92;
    let curlR = 0.92;

    if (barSpinActive) {
      const t = Math.min(1, phys.trickTimer / Math.max(0.2, phys.trickDuration));
      const cw = phys.bmxTargetBarSpin < 0;
      const throwRel = t < 0.18 ? 0 : Math.sin(Math.min(1, (t - 0.18) / 0.78) * Math.PI);
      const catchRel = Math.sin(Math.min(1, t / 0.80) * Math.PI);
      const lRel = cw ? catchRel : throwRel;
      const rRel = cw ? throwRel : catchRel;

      const lHover = new THREE.Vector3(0.36, 1.08 + lRel * 0.08, 0.34).applyMatrix4(this.slopeGroup.matrixWorld);
      const rHover = new THREE.Vector3(-0.36, 1.08 + rRel * 0.08, 0.34).applyMatrix4(this.slopeGroup.matrixWorld);
      lGripW.lerp(lHover, Math.min(1, lRel * 1.65));
      rGripW.lerp(rHover, Math.min(1, rRel * 1.65));
      curlL = THREE.MathUtils.lerp(0.92, 0.18, lRel);
      curlR = THREE.MathUtils.lerp(0.92, 0.18, rRel);
    }
    if (nh > 0.02) {
      const lWide = new THREE.Vector3(0.80, 1.30, -0.24).applyMatrix4(this.slopeGroup.matrixWorld);
      const rWide = new THREE.Vector3(-0.80, 1.30, -0.24).applyMatrix4(this.slopeGroup.matrixWorld);
      lGripW.lerp(lWide, nh);
      rGripW.lerp(rWide, nh);
      curlL = THREE.MathUtils.lerp(curlL, 0.15, nh);
      curlR = THREE.MathUtils.lerp(curlR, 0.15, nh);
    } else if (tb > 0.02) {
      const seatW = new THREE.Vector3();
      this.bmx.seatHolder.getWorldPosition(seatW);
      rGripW.lerp(seatW, tb);
    }

    // Desired palm-forward direction along handlebar grips (points forward-down over bars!)
    const barWorldQ = new THREE.Quaternion();
    this.bmx.barSpace.getWorldQuaternion(barWorldQ);
    const gripDirL = nh > 0.3 ? null : new THREE.Vector3(-0.12, -0.28, 0.95).applyQuaternion(barWorldQ).normalize();
    const gripDirR = (nh > 0.3 || tb > 0.3) ? null : new THREE.Vector3(0.12, -0.28, 0.95).applyQuaternion(barWorldQ).normalize();

    const elbowPoleL = new THREE.Vector3(0.86, -0.44, -0.34).applyQuaternion(this.slopeGroup.quaternion).normalize();
    const elbowPoleR = new THREE.Vector3(-0.86, -0.44, -0.34).applyQuaternion(this.slopeGroup.quaternion).normalize();

    this._solveArmIK('Left', lGripW, elbowPoleL, gripDirL, curlL);
    this._solveArmIK('Right', rGripW, elbowPoleR, gripDirR, curlR);
  }

  // ============================================================================
  // TWIST-FREE 2-BONE LIMB SOLVERS + CLAVICLE FOLLOW + HAND/FOOT ORIENTATION
  // ============================================================================
  _solveLegIK(side, targetWorld, poleWorld, stanceYaw, isForwardFoot, anklePitch = 0) {
    const B = this.bones;
    const upLeg = B[`${side}UpLeg`];
    const leg = B[`${side}Leg`];
    const foot = B[`${side}Foot`];
    const toe = B[`${side}ToeBase`];
    if (!upLeg || !leg || !foot) return;

    const hipW = new THREE.Vector3();
    upLeg.getWorldPosition(hipW);
    const kneeW = new THREE.Vector3();
    solveTwoBoneMid(hipW, targetWorld, this.legL1, this.legL2, poleWorld, kneeW);

    aimBoneWithTwist(upLeg, leg, _vC.subVectors(kneeW, hipW), this.localPoleAxes[`${side}UpLeg`], poleWorld, 1.0);
    leg.getWorldPosition(kneeW);
    aimBoneWithTwist(leg, foot, _vC.subVectors(targetWorld, kneeW), this.localPoleAxes[`${side}Leg`], poleWorld, 1.0);

    // Plant boot sole cleanly parallel to deck/pedal + optional SkaterXL pop/flick ankle articulation!
    if (toe) {
      const footDirLocal = isForwardFoot
        ? new THREE.Vector3(0, -0.06 + anklePitch, 1)
        : new THREE.Vector3(Math.sin(stanceYaw), -0.05 + anklePitch, Math.cos(stanceYaw) * 0.45);
      const footDirWorld = footDirLocal.applyQuaternion(this.slopeGroup.quaternion).normalize();
      aimBoneWithTwist(foot, toe, footDirWorld, null, null, 0.90);
    }
  }

  _solveArmIK(side, targetWorld, poleWorld, handAimWorld, fingerCurl = 0.4) {
    const B = this.bones;
    const clavicle = B[`${side}Shoulder`];
    const arm = B[`${side}Arm`];
    const foreArm = B[`${side}ForeArm`];
    const hand = B[`${side}Hand`];
    if (!arm || !foreArm || !hand) return;

    // 1. Automatic Clavicle (Shoulder) Follow: lifts & reaches naturally 28% toward hand target!
    if (clavicle) {
      const clavW = new THREE.Vector3();
      clavicle.getWorldPosition(clavW);
      aimBoneWithTwist(clavicle, arm, _vC.subVectors(targetWorld, clavW), null, null, 0.28);
    }

    // 2. Twist-Controlled Analytical 2-Bone Arm IK (zero twisted elbows/shoulders!)
    const shW = new THREE.Vector3();
    arm.getWorldPosition(shW);
    const elbowW = new THREE.Vector3();
    solveTwoBoneMid(shW, targetWorld, this.armL1, this.armL2, poleWorld, elbowW);

    aimBoneWithTwist(arm, foreArm, _vC.subVectors(elbowW, shW), this.localPoleAxes[`${side}Arm`], poleWorld, 1.0);
    foreArm.getWorldPosition(elbowW);
    aimBoneWithTwist(foreArm, hand, _vC.subVectors(targetWorld, elbowW), this.localPoleAxes[`${side}ForeArm`], poleWorld, 1.0);

    // 3. Orient Hand Palm cleanly onto BMX Grip (or natural relaxed skate alignment)
    const mid1 = B[`${side}HandMiddle1`];
    if (handAimWorld && mid1) {
      const palmDownWorld = new THREE.Vector3(0, -1, 0).applyQuaternion(this.slopeGroup.quaternion).normalize();
      aimBoneWithTwist(hand, mid1, handAimWorld, this.localPoleAxes[`${side}HandPalm`], palmDownWorld, 0.92);
    }

    // 4. Articulated Finger Curl (wraps smoothly around BMX grips, relaxes open in air/skate!)
    const sign = side === 'Left' ? 1 : -1;
    for (const f of ['Index', 'Middle', 'Ring', 'Pinky']) {
      addLocalBoneEuler(B[`${side}Hand${f}1`], 0, 0, sign * fingerCurl * 0.62);
      addLocalBoneEuler(B[`${side}Hand${f}2`], 0, 0, sign * fingerCurl * 0.78);
      addLocalBoneEuler(B[`${side}Hand${f}3`], 0, 0, sign * fingerCurl * 0.55);
    }
    if (B[`${side}HandThumb1`]) {
      addLocalBoneEuler(B[`${side}HandThumb1`], fingerCurl * 0.35, 0, -sign * fingerCurl * 0.25);
    }
  }

  _updateSparks(dt, phys) {
    const emit = phys.state === 'GRIND' && phys.grind && phys.grind.spline.isMetal;
    for (const sp of this.sparks) {
      if (sp.life > 0) {
        sp.life -= dt;
        sp.vel.y -= 12 * dt;
        sp.mesh.position.addScaledVector(sp.vel, dt);
        if (sp.life <= 0) sp.mesh.visible = false;
      } else if (emit && Math.random() < 0.45) {
        sp.life = 0.14 + Math.random() * 0.16;
        sp.mesh.visible = true;
        sp.mesh.position.set((Math.random() - 0.5) * 0.12, 0.04, (Math.random() - 0.5) * 0.24);
        sp.vel.set((Math.random() - 0.5) * 2.8, 1.0 + Math.random() * 2.2, (Math.random() - 0.5) * 2.8);
      }
    }
  }
}
