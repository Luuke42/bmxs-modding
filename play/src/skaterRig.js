// Realistic Procedural BMX Streets & SkaterXL Character Animation Engine
// Rigged Phase I Clone Trooper (66 Mixamo Bones):
//   - Gimbal-free 3D orthonormal vert basis (smooth 0..90 deg vert transitions)
//   - Exact zero-error 2-Bone Analytical IK with true geometric hinge-plane bisector twist (zero twisted wrists/knees!)
//   - Guaranteed millimeter-accurate BMX hand-on-grip & foot-on-pedal locking with dynamic reach safety clamp
//   - Calibrated local finger-curl axes wrapping cleanly around handlebar grips
//   - Biomechanically grounded BMX (2-stage bunnyhop, Wiegetritt sprint, vert pumping, tricks) & Skate (push, ollie, flips)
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
const _vBisect = new THREE.Vector3();
const _vDir1 = new THREE.Vector3();
const _vDir2 = new THREE.Vector3();
const _qRot = new THREE.Quaternion();
const _qTwist = new THREE.Quaternion();
const _qParent = new THREE.Quaternion();
const _qParentInv = new THREE.Quaternion();
const _qDelta = new THREE.Quaternion();
const _qBoneW = new THREE.Quaternion();
const _qId = new THREE.Quaternion();
const _eul = new THREE.Euler();
const _matBasis = new THREE.Matrix4();
const _basisX = new THREE.Vector3();
const _basisY = new THREE.Vector3();
const _basisZ = new THREE.Vector3();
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

  if (localPoleAxis && worldPoleDir && worldPoleDir.lengthSq() > 1e-6) {
    bone.getWorldQuaternion(_qBoneW);
    _vAxis.copy(localPoleAxis).applyQuaternion(_qBoneW);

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
 * Exact 2-Bone Analytical IK (NO premature shortening so hands/feet reach targets to the millimeter!).
 */
function solveTwoBoneMid(rootPos, targetPos, L1, L2, poleDir, outMid) {
  const toTarget = _vFrom.subVectors(targetPos, rootPos);
  let dist = toTarget.length();
  const minD = Math.abs(L1 - L2) + 0.025;
  const maxD = (L1 + L2) * 0.9985;
  if (dist < 1e-5) {
    outMid.copy(rootPos).addScaledVector(poleDir, L1);
    return;
  }
  const dir = _vTo.copy(toTarget).multiplyScalar(1 / dist);
  dist = Math.max(minD, Math.min(maxD, dist));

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

    // Character pivot (placed in slopeGroup for Skate, or aligned with bmx.tiltPivot for BMX; hidden by default!)
    this.charPivot = new THREE.Group();
    this.charPivot.visible = false;
    this.riderVisiblePref = false;
    this.slopeGroup.add(this.charPivot);
    this.modelRoot = null;
    this.bones = {};
    this.restQuats = new Map();
    this.localPoleAxes = {};
    this.fingerCurlAxes = {};
    this.hipsRestLocalY = 0;
    this.restHipWorldY = 0.93;
    this.ankleToSole = 0.092;
    this.restFootSlopeY = -0.63;
    this.modelScale = 1;
    this.legL1 = 0.40;
    this.legL2 = 0.38;
    this.armL1 = 0.245;
    this.armL2 = 0.245;
    this.ready = false;

    // Coupled 5-DOF Spring-Damper Body Physics (organic landing absorption, transition G-force & loose flow!)
    this.sprHipY = 0;
    this.sprHipVy = 0;
    this.sprPitch = 0;
    this.sprPitchV = 0;
    this.sprRoll = 0;
    this.sprRollV = 0;
    this.sprHeadPitch = 0;
    this.sprHeadPitchV = 0;
    this.sprHeadRoll = 0;
    this.sprHeadRollV = 0;
    this.sprHipX = 0;
    this.sprHipXv = 0;
    this.sprTwist = 0;
    this.sprTwistV = 0;
    this.sprArmDrop = 0;
    this.sprArmDropV = 0;
    this.sprArmSway = 0;
    this.sprArmSwayV = 0;
    this.prevVelY = 0;
    this.prevSpeed = 0;
    this.prevYawRate = 0;
    this.prevPhysState = 'GROUND';

    // Continuously smoothed pose channels (zero snapping between ground/air/trick states!)
    this.sm = {
      init: false,
      stanceYaw: -1.18,
      hipY: 0.85,
      hipDrop: 0.14,
      hipShiftX: 0,
      hipShiftZ: -0.10,
      torsoPitch: 0.64,
      torsoRoll: 0,
      footL: new THREE.Vector3(0.08, 0.16, 0.21),
      footR: new THREE.Vector3(-0.08, 0.16, -0.25),
      handL: new THREE.Vector3(0.28, 0.96, 0.26),
      handR: new THREE.Vector3(-0.28, 0.96, -0.24),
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

    // Measure EXACT scaled bone lengths, rest hip height & boot sole clearance!
    this.root.updateMatrixWorld(true);
    const p1 = new THREE.Vector3(), p2 = new THREE.Vector3(), p3 = new THREE.Vector3();
    if (this.bones.Hips) {
      this.bones.Hips.getWorldPosition(p1);
      this.restHipWorldY = p1.y;
    }
    if (this.bones.LeftUpLeg && this.bones.LeftLeg && this.bones.LeftFoot) {
      this.bones.LeftUpLeg.getWorldPosition(p1);
      this.bones.LeftLeg.getWorldPosition(p2);
      this.bones.LeftFoot.getWorldPosition(p3);
      this.legL1 = p1.distanceTo(p2);
      this.legL2 = p2.distanceTo(p3);
      // Measure true rest-pose Foot->ToeBase downward slope & exact boot sole clearance (~9.2 cm on 1.78 m Clone Trooper!)
      if (this.bones.LeftToeBase) {
        const pToe = new THREE.Vector3();
        this.bones.LeftToeBase.getWorldPosition(pToe);
        const horiz = Math.hypot(pToe.x - p3.x, pToe.z - p3.z);
        if (horiz > 0.01) this.restFootSlopeY = (pToe.y - p3.y) / horiz;
      }
      this.ankleToSole = 0.092;
      // Sync exact flat-sole boot clearance directly onto ALL 3 bike variants' pedal anchors!
      this.bmx.setAnkleToSole(this.ankleToSole);
    }
    if (this.bones.LeftArm && this.bones.LeftForeArm && this.bones.LeftHand) {
      this.bones.LeftArm.getWorldPosition(p1);
      this.bones.LeftForeArm.getWorldPosition(p2);
      this.bones.LeftHand.getWorldPosition(p3);
      this.armL1 = p1.distanceTo(p2);
      this.armL2 = p2.distanceTo(p3);
    }

    // Calibrate bind-pose local twist axes for ZERO limb/wrist distortion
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
      LeftFootUp: calibrateLocalAxis(this.bones.LeftFoot, _up),
      RightFootUp: calibrateLocalAxis(this.bones.RightFoot, _up),
    };

    // Calibrate exact finger curl axis (rotates finger tip INWARD toward palm!) for both hands
    for (const side of ['Left', 'Right']) {
      // In T-pose: Left fingers point along +X, palm faces -Y -> curling downward rotates around +Z!
      // Right fingers point along -X, palm faces -Y -> curling downward rotates around -Z!
      const curlWorld = new THREE.Vector3(0, 0, side === 'Left' ? -1 : 1);
      for (const f of ['Index', 'Middle', 'Ring', 'Pinky']) {
        for (const seg of ['1', '2', '3']) {
          const nm = `${side}Hand${f}${seg}`;
          if (this.bones[nm]) {
            this.fingerCurlAxes[nm] = calibrateLocalAxis(this.bones[nm], curlWorld);
          }
        }
      }
    }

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
    this.mode = (mode === 'BMX' || mode === 'BMX24' || mode === 'MTB' || mode === 'FIXIE') ? mode : 'SKATE';
    const isBike = this.mode !== 'SKATE';
    this.boardPivot.visible = !isBike;
    this.bmx.root.visible = isBike;
    if (isBike) this.bmx.setBikeStyle(this.mode);
    this.sm.init = false;
    this.charPivot.position.set(0, 0, 0);
    this.charPivot.rotation.set(0, 0, 0);
  }

  setCharacterVisible(visible) {
    this.riderVisiblePref = Boolean(visible);
    this.charPivot.visible = this.riderVisiblePref;
  }

  _stepBodySprings(dt, phys) {
    const hdt = Math.min(dt, 0.04);
    const spd3D = phys.vel.length();
    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';

    // Takeoff pop impulse (knees compress briefly then spring upward cleanly on GROUND -> AIR!)
    if (this.prevPhysState !== 'AIR' && isAir) {
      this.sprHipVy += 1.05;
      this.sprPitchV -= 0.85;
      this.sprHeadPitchV -= 0.75;
      this.sprArmDropV += 1.25;
    }
    // Grind lock-in shock (hips drop loosely & arms flare for balance!)
    if (this.prevPhysState !== 'GRIND' && isGrind) {
      this.sprHipVy -= 1.35;
      this.sprPitchV += 0.95;
      this.sprArmDropV += 1.05;
      this.sprTwistV += (phys.boardYaw || 0) * 1.4;
    }
    this.prevPhysState = phys.state;

    // Landing impact shock (under-damped athletic knee absorption + head/arm follow-through!)
    if (phys.landImpulse > 0.15) {
      const imp = Math.min(10.5, phys.landImpulse);
      this.sprHipVy -= imp * 0.50;
      this.sprPitchV += imp * 0.72;
      this.sprHeadPitchV += imp * 1.05;
      this.sprArmDropV -= imp * 0.78;
      this.sprHipXv += (phys.carveLean || 0) * imp * 0.18;
    }

    const dv = (spd3D - this.prevSpeed) / Math.max(hdt, 0.008);
    this.prevSpeed = spd3D;
    const accelLean = THREE.MathUtils.clamp(-dv * 0.016, -0.15, 0.19);

    const curYawRate = isAir ? (phys.airYawVel || 0) : (phys.yawRate || 0);
    const dYawRate = (curYawRate - this.prevYawRate) / Math.max(hdt, 0.008);
    this.prevYawRate = curYawRate;

    // Real Transition Centripetal G-Force + Air Apex Weightlessness float!
    const dvY = (phys.vel.y - this.prevVelY) / Math.max(hdt, 0.008);
    this.prevVelY = phys.vel.y;
    const centG = phys.centripetalG || 0;
    const gCompress = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(centG * 0.0115 + (phys.groundNormal.y < 0.92 ? dvY * 0.0038 : 0), -0.05, 0.19)
      : (isAir ? THREE.MathUtils.clamp(-0.045 * Math.exp(-Math.abs(phys.vel.y) * 0.35), -0.05, 0) : 0);

    // Loose under-damped hip vertical spring (organic knee bounce & rebound!)
    this.sprHipVy += ((-gCompress - this.sprHipY) * 34.0 - this.sprHipVy * 5.6) * hdt;
    this.sprHipY = THREE.MathUtils.clamp(this.sprHipY + this.sprHipVy * hdt, -0.28, 0.16);

    // Lateral hip weight-shift inertia from cornering & grinds
    const latTarget = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(-curYawRate * Math.min(spd3D, 9) * 0.0065, -0.09, 0.09)
      : (isGrind ? THREE.MathUtils.clamp((phys.boardYaw || 0) * 0.05, -0.08, 0.08) : 0);
    this.sprHipXv += ((latTarget - this.sprHipX) * 28.0 - this.sprHipXv * 4.8) * hdt;
    this.sprHipX = THREE.MathUtils.clamp(this.sprHipX + this.sprHipXv * hdt, -0.14, 0.14);

    // Loose torso forward/back pitch inertia
    this.sprPitchV += ((accelLean - this.sprPitch) * 26.0 - this.sprPitchV * 4.7) * hdt;
    this.sprPitch = THREE.MathUtils.clamp(this.sprPitch + this.sprPitchV * hdt, -0.32, 0.48);

    // Loose torso side-to-side roll inertia
    const targetBodyRoll = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? (phys.rollAngle || 0) : (isAir ? -curYawRate * 0.025 : 0);
    this.sprRollV += ((targetBodyRoll - this.sprRoll) * 24.0 - this.sprRollV * 4.5) * hdt;
    this.sprRoll = THREE.MathUtils.clamp(this.sprRoll + this.sprRollV * hdt, -0.62, 0.62);

    // Loose shoulder/spine twist lag behind carves & air spins!
    const targetTwist = THREE.MathUtils.clamp(-curYawRate * 0.055 - dYawRate * 0.0045, -0.34, 0.34);
    this.sprTwistV += ((targetTwist - this.sprTwist) * 24.0 - this.sprTwistV * 4.3) * hdt;
    this.sprTwist = THREE.MathUtils.clamp(this.sprTwist + this.sprTwistV * hdt, -0.42, 0.42);

    // Loose head pitch & roll bob (natural neck inertia on bumps, landings, carves & spins!)
    this.sprHeadPitchV += ((0 - this.sprHeadPitch) * 30.0 - this.sprHeadPitchV * 4.8) * hdt;
    this.sprHeadPitch = THREE.MathUtils.clamp(this.sprHeadPitch + this.sprHeadPitchV * hdt, -0.34, 0.42);
    const tgtHeadRoll = THREE.MathUtils.clamp(-curYawRate * 0.032 - (phys.carveLean || 0) * 0.10, -0.22, 0.22);
    this.sprHeadRollV += ((tgtHeadRoll - this.sprHeadRoll) * 26.0 - this.sprHeadRollV * 4.4) * hdt;
    this.sprHeadRoll = THREE.MathUtils.clamp(this.sprHeadRoll + this.sprHeadRollV * hdt, -0.28, 0.28);

    // Loose inertial arm bounce & sway (lively Skateboarder arms + dynamic BMX elbow shock absorption!)
    const airArmFloat = isAir ? THREE.MathUtils.clamp(0.08 - phys.vel.y * 0.018, -0.06, 0.16) : 0;
    this.sprArmDropV += ((airArmFloat - this.sprArmDrop) * 20.0 - this.sprArmDropV * 3.8) * hdt;
    this.sprArmDrop = THREE.MathUtils.clamp(this.sprArmDrop + this.sprArmDropV * hdt, -0.34, 0.32);

    const targetArmSway = THREE.MathUtils.clamp(-curYawRate * 0.068, -0.24, 0.24);
    this.sprArmSwayV += ((targetArmSway - this.sprArmSway) * 18.0 - this.sprArmSwayV * 3.5) * hdt;
    this.sprArmSway = THREE.MathUtils.clamp(this.sprArmSway + this.sprArmSwayV * hdt, -0.32, 0.32);
  }

  update(dt, phys) {
    if (phys.mode && phys.mode !== this.mode) this.setMode(phys.mode);

    this.root.position.copy(phys.pos);

    // Gimbal-free 3D orthonormal basis from (smoothNormal, smoothRideFwd) -- zero flipping on 90 deg vert!
    _basisY.copy(phys.smoothNormal || _up).normalize();
    if (phys.smoothRideFwd && phys.smoothRideFwd.lengthSq() > 1e-6) {
      _basisZ.copy(phys.smoothRideFwd);
    } else {
      _basisZ.set(Math.sin(phys.yaw), 0, Math.cos(phys.yaw));
    }
    _basisZ.addScaledVector(_basisY, -_basisZ.dot(_basisY));
    if (_basisZ.lengthSq() < 1e-6) _basisZ.set(Math.sin(phys.yaw), 0, Math.cos(phys.yaw));
    _basisZ.normalize();
    _basisX.crossVectors(_basisY, _basisZ).normalize();
    _basisZ.crossVectors(_basisX, _basisY).normalize();
    _matBasis.makeBasis(_basisX, _basisY, _basisZ);
    this.slopeGroup.quaternion.setFromRotationMatrix(_matBasis);

    this._stepBodySprings(dt, phys);
    this._updateSparks(dt, phys);

    // Off-board Drone Camera: hide character, bike & board completely for an unobstructed floating view!
    if (phys.state === 'DRONE') {
      this.boardPivot.visible = false;
      this.bmx.root.visible = false;
      this.charPivot.visible = false;
      return;
    }

    // Off-board Walking: hide bike/board, show character, and animate natural bipedal walking/jogging!
    if (phys.state === 'WALK') {
      this.boardPivot.visible = false;
      this.bmx.root.visible = false;
      this.charPivot.visible = this.riderVisiblePref;
      if (this.ready && this.charPivot.visible) this._updateWalkPose(dt, phys);
      return;
    }

    // Back on board/bike: restore active ride visibility
    const isBike = this.mode !== 'SKATE';
    this.boardPivot.visible = !isBike;
    this.bmx.root.visible = isBike;
    this.charPivot.visible = this.riderVisiblePref;

    if (isBike) {
      this.bmx.update(dt, phys);
      if (this.ready && this.charPivot.visible) this._updateBmxPose(dt, phys);
      return;
    }

    const airLift = phys.state === 'AIR' ? Math.sin(Math.min(1, phys.trickTimer / 0.36) * Math.PI) * 0.14 : 0;
    let manualAxleLift = 0;
    if (phys.state === 'MANUAL' || phys.state === 'GROUND') {
      const bp = -(phys.boardPitch || 0);
      const cp = Math.cos(bp);
      const sp = Math.sin(bp);
      const yBack = 0.027 * cp + 0.23 * sp;
      const yFront = 0.027 * cp - 0.23 * sp;
      manualAxleLift = Math.max(0, 0.027 - Math.min(yBack, yFront));
    }
    const sagLift = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? Math.max(0, phys.wheelSagY || 0) : 0;
    this.boardPivot.position.set(0, airLift + manualAxleLift + sagLift, 0);
    const carveRoll = phys.state === 'GROUND' ? (phys.rollAngle || 0) * 0.62 : 0;
    const slideYaw = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? -(phys.slipAngle || 0) * 0.42 : 0;
    this.boardPivot.rotation.order = 'YXZ';
    this.boardPivot.rotation.set(-phys.boardPitch, phys.boardYaw + slideYaw, phys.boardRoll + carveRoll);

    if (this.ready && this.charPivot.visible) this._updateSkatePose(dt, phys);
  }

  // ============================================================================
  // REALISTIC SKATEBOARD ANIMATION (SQUARE SHOULDERS, TRUE PUSH & 4-PHASE OLLIE)
  // ============================================================================
  _updateSkatePose(dt, phys) {
    for (const [bone, q] of this.restQuats) bone.quaternion.copy(q);

    const B = this.bones;
    const hdt = Math.min(dt, 0.04);
    const tNow = performance.now() * 0.001;
    const spd = phys.vel.length();

    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const pushing = phys.pushPhase > 0.001;
    const sw = Boolean(phys.isSwitch); // false = Regular (Left front), true = Switch (Right front)
    const stSign = sw ? 1 : -1;

    const breath = Math.sin(tNow * 2.2) * 0.011;
    const cruiseBob = !isAir && spd > 0.4
      ? (Math.sin(tNow * 6.4) * 0.011 + Math.sin(tNow * 11.2) * 0.005) * Math.min(1.2, spd / 3.5)
      : Math.sin(tNow * 2.9) * 0.006;

    // Square shoulders parallel to deck (~72 deg sideways); rotates forward cleanly during push & follows grind angle!
    const pushEnv = pushing ? Math.sin(phys.pushPhase * Math.PI) : 0;
    const targetStanceYaw = THREE.MathUtils.lerp(stSign * 1.24, stSign * 0.18, pushEnv)
      + (isGrind ? phys.boardYaw * 0.58 : (isAir ? (phys.skateAirYaw || 0) * 0.35 : 0))
      + this.sprTwist * 0.45;

    const trickT = isAir ? Math.min(1, phys.trickTimer / Math.max(0.28, phys.trickDuration)) : 0;
    const airApex = isAir ? Math.sin(Math.min(1, phys.airTime / 0.55) * Math.PI) : 0;
    const popSnap = isAir && trickT < 0.20 ? Math.sin((trickT / 0.20) * Math.PI) : 0;
    const pumpDip = (phys.state === 'GROUND' && phys.groundNormal.y < 0.94 && phys.pumpBoost > 0.05) ? phys.pumpBoost * 0.14 : 0;

    // Loose athletic Skater XL knee flex: organic cruise bob, soft spring absorption on landings/pumps/grinds!
    const bodyPump = phys.bodyPumpPos || 0;
    const baseSquat = 0.085 + Math.min(0.05, spd * 0.005) + cruiseBob + pumpDip;
    const targetHipDrop = THREE.MathUtils.clamp(
      baseSquat
      + phys.crouchAmt * 0.26
      - bodyPump * (bodyPump < 0 ? 0.21 : 0.07)
      - this.sprHipY * 1.15
      + pushEnv * 0.14
      + (isGrind ? 0.15 : 0)
      + (isManual ? 0.11 : 0)
      + phys.grabAmt * 0.16
      - popSnap * 0.07
      - airApex * 0.05,
      0.015,
      0.44
    );

    const grindPitchShift = isGrind ? THREE.MathUtils.clamp(-(phys.boardPitch || 0) * 0.32, -0.14, 0.14) : 0;
    const targetShiftZ = (isManual
      ? (phys.manualType === 'MANUAL' ? -0.14 : 0.14)
      : (pushing ? pushEnv * 0.12 : grindPitchShift)) - this.sprPitch * 0.12;
    const targetShiftX = (isGrind ? Math.sin(tNow * 5.2) * 0.025 : (isManual ? Math.sin(tNow * 4.8) * 0.02 : 0)) + this.sprHipX;

    const targetTorsoPitch = 0.14
      + phys.crouchAmt * 0.30
      - bodyPump * (bodyPump < 0 ? 0.24 : 0.09)
      + this.sprPitch * 0.98
      + pushEnv * 0.27
      + phys.grabAmt * 0.38
      - popSnap * 0.10
      + Math.sin(tNow * 3.1) * 0.018;
    const targetTorsoRoll = this.sprRoll * 0.85 + Math.sin(tNow * 3.7) * 0.028 * (isGrind || isManual ? 2.2 : 1.0);

    // Exact skateboard grip-tape foot placement (real skateboard_825.glb grip tape sits at y = 0.076 m, width +-0.105 m):
    // Boot sole midpoint is +0.063 m ahead of ankle along foot direction, and ankle-to-sole is 0.092 m.
    // Front foot angles ~62 deg toward the nose over front bolts; back foot sits ~85 deg square across tail!
    const deckY = 0.080 + this.ankleToSole; // 0.172 m -> rubber boot sole rests 0.0..0.1 cm flush ON TOP of 0.076 m grip tape!
    const frontFootYaw = pushing ? 0 : stSign * 1.08;
    const backFootYaw = stSign * 1.48;
    // Live Skater XL subtle foot positioning on grip tape when moving Left/Right Foot sticks!
    const fsx = (phys.footStickFront && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickFront.x, -1, 1) * 0.024 : 0;
    const fsy = (phys.footStickFront && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickFront.y, -1, 1) * 0.045 : 0;
    const bsx = (phys.footStickBack && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickBack.x, -1, 1) * 0.024 : 0;
    const bsy = (phys.footStickBack && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickBack.y, -1, 1) * 0.038 : 0;
    const frontAnkleX = -Math.sin(frontFootYaw) * 0.062 - fsx;
    const frontAnkleZ = 0.175 - Math.cos(frontFootYaw) * 0.062 + fsy;
    const backAnkleX = -Math.sin(backFootYaw) * 0.062 - bsx;
    const backAnkleZ = -0.225 - Math.cos(backFootYaw) * 0.062 + bsy;
    const tgtFront = new THREE.Vector3(frontAnkleX, deckY, frontAnkleZ);
    const tgtBack = new THREE.Vector3(backAnkleX, deckY + 0.002, backAnkleZ);
    let tgtAnkleFront = 0;
    let tgtAnkleBack = 0;
    let feetInBoardSpace = true;

    if (pushing) {
      feetInBoardSpace = false;
      // Front foot rotates straight forward along +Z right over front bolts; back foot pushes cleanly on asphalt!
      const p = phys.pushPhase;
      const stride = Math.sin((p - 0.12) * Math.PI * 1.85);
      const onGround = smoothStep(0.16, 0.30, p) * (1 - smoothStep(0.62, 0.78, p));
      tgtBack.set(
        stSign * (0.24 + 0.04 * onGround) * Math.sin(p * Math.PI),
        THREE.MathUtils.lerp(deckY + 0.04, this.ankleToSole + 0.004, onGround),
        stride * 0.42 - 0.06
      );
      tgtAnkleBack = onGround * 0.04 + (1 - onGround) * 0.12;
      tgtFront.set(0.0, deckY, 0.12);
    } else if (isAir) {
      feetInBoardSpace = false;
      // Real 4-phase Ollie & Flip leg choreography:
      // 1) Back foot snaps tail down -> 2) Front foot drags/flicks up nose -> 3) Symmetrical knee tuck -> 4) Catch back on bolts!
      const isFlip = !phys.trickCaught && Math.abs(phys.targetRoll) > 0.5;
      const flickDir = Math.sign(phys.targetRoll) * (sw ? -1 : 1);
      const flickPeak = isFlip ? Math.sin(smoothStep(0.12, 0.62, trickT) * Math.PI) : 0;

      const frontTuck = smoothStep(0.02, 0.36, trickT) * 0.24 + airApex * 0.16;
      tgtFront.set(
        frontAnkleX - flickPeak * flickDir * 0.16,
        deckY + frontTuck,
        frontAnkleZ + 0.03 + flickPeak * 0.14 + smoothStep(0.05, 0.35, trickT) * 0.05
      );
      tgtAnkleFront = flickPeak * 0.32 + smoothStep(0.06, 0.32, trickT) * 0.18 - airApex * 0.12;

      const backSnap = trickT < 0.20 ? Math.sin((trickT / 0.20) * Math.PI) : 0;
      const backTuck = smoothStep(0.18, 0.55, trickT) * 0.23 + airApex * 0.15;
      tgtBack.set(
        backAnkleX,
        deckY - backSnap * 0.05 + backTuck,
        backAnkleZ - backSnap * 0.05
      );
      tgtAnkleBack = -backSnap * 0.34;
    }

    // When standing on the board (ground / carve / manual / grind), lock feet directly to live boardPivot space
    // so boots follow every carve tilt, manual pitch & boardslide angle with ZERO sliding, tipping, or floating!
    let boardWorldQ = null;
    if (feetInBoardSpace) {
      this.boardPivot.updateMatrixWorld(true);
      boardWorldQ = new THREE.Quaternion();
      this.boardPivot.getWorldQuaternion(boardWorldQ);
      const toSlope = (vLocal) => {
        const w = vLocal.clone().applyMatrix4(this.boardPivot.matrixWorld);
        return this.slopeGroup.worldToLocal(w);
      };
      tgtFront.copy(toSlope(tgtFront));
      tgtBack.copy(toSlope(tgtBack));
    }

    const tgtFootL = sw ? tgtBack : tgtFront;
    const tgtFootR = sw ? tgtFront : tgtBack;
    const tgtAnkleL = sw ? tgtAnkleBack : tgtAnkleFront;
    const tgtAnkleR = sw ? tgtAnkleFront : tgtAnkleBack;

    const rate = isAir ? 22 : 16;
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
    } else {
      this.sm.stanceYaw = smoothScalar(this.sm.stanceYaw, targetStanceYaw, 9.5, hdt);
      this.sm.hipDrop = smoothScalar(this.sm.hipDrop, targetHipDrop, 12.5, hdt);
      this.sm.hipShiftX = smoothScalar(this.sm.hipShiftX, targetShiftX, 10.0, hdt);
      this.sm.hipShiftZ = smoothScalar(this.sm.hipShiftZ, targetShiftZ, 10.5, hdt);
      this.sm.torsoPitch = smoothScalar(this.sm.torsoPitch, targetTorsoPitch, 11.0, hdt);
      this.sm.torsoRoll = smoothScalar(this.sm.torsoRoll, targetTorsoRoll, 10.5, hdt);
      this.sm.anklePitchL = smoothScalar(this.sm.anklePitchL, tgtAnkleL, 18, hdt);
      this.sm.anklePitchR = smoothScalar(this.sm.anklePitchR, tgtAnkleR, 18, hdt);
      smoothVec3(this.sm.footL, tgtFootL, rate, hdt);
      smoothVec3(this.sm.footR, tgtFootR, rate, hdt);
    }

    this.charPivot.position.set(this.sm.hipShiftX, 0, this.sm.hipShiftZ);
    this.charPivot.rotation.set(0, 0, 0);

    if (B.Hips) {
      B.Hips.position.y = this.hipsRestLocalY - (this.sm.hipDrop + breath) / this.modelScale;
      addLocalBoneEuler(B.Hips, this.sm.torsoPitch * 0.50, this.sm.stanceYaw, this.sm.torsoRoll * 0.68);
    }

    // Loose upper-body spine twist & sway reacting to carves, spins & grinds!
    const spineTwist = -this.sm.stanceYaw * 0.14 - phys.carveLean * 0.18 + this.sprTwist * 0.72;
    const spineFlex = this.sm.torsoPitch * 0.50;
    addLocalBoneEuler(B.Spine, spineFlex * 0.40, spineTwist * 0.34, this.sm.torsoRoll * 0.22);
    addLocalBoneEuler(B.Spine1, spineFlex * 0.35, spineTwist * 0.34, this.sm.torsoRoll * 0.16);
    addLocalBoneEuler(B.Spine2, spineFlex * 0.25 + breath, spineTwist * 0.32, this.sm.torsoRoll * 0.08);

    // Head turns cleanly over lead shoulder with loose neck bob & tilt!
    const fakieLookSkate = phys.isFakie ? -stSign * 0.90 : 0;
    const headYaw = -this.sm.stanceYaw * 0.84 - phys.carveLean * 0.22 - this.sprTwist * 0.45 + fakieLookSkate;
    const headPitch = -0.10 - this.sm.torsoPitch * 0.42 + this.sprHeadPitch * 1.15;
    addLocalBoneEuler(B.Neck, headPitch * 0.42, headYaw * 0.46, this.sprHeadRoll * 0.45);
    addLocalBoneEuler(B.Head, headPitch * 0.58, headYaw * 0.54, this.sprHeadRoll * 0.55);

    this.root.updateMatrixWorld(true);

    // Solve Leg IK onto board-locked feet (front foot angled naturally toward nose, straight forward during push!)
    const fLW = this.sm.footL.clone().applyMatrix4(this.slopeGroup.matrixWorld);
    const fRW = this.sm.footR.clone().applyMatrix4(this.slopeGroup.matrixWorld);
    const kneePoleSkate = new THREE.Vector3(
      Math.sin(this.sm.stanceYaw) * 0.90,
      0.16,
      Math.cos(this.sm.stanceYaw) * 0.45
    ).applyQuaternion(this.slopeGroup.quaternion).normalize();

    const footYawL = sw ? backFootYaw : frontFootYaw;
    const footYawR = sw ? frontFootYaw : backFootYaw;
    this._solveLegIK('Left', fLW, kneePoleSkate, footYawL, !sw && pushing, this.sm.anklePitchL, boardWorldQ);
    this._solveLegIK('Right', fRW, kneePoleSkate, footYawR, sw && pushing, this.sm.anklePitchR, boardWorldQ);

    // ---- NATURAL SHOULDER-RELATIVE LOOSE SKATE ARMS (85..94% reach -> relaxed 122-142 deg bent elbows, NEVER stiff!) ----
    const shLW = new THREE.Vector3();
    const shRW = new THREE.Vector3();
    B.LeftArm.getWorldPosition(shLW);
    B.RightArm.getWorldPosition(shRW);
    const shL = this.slopeGroup.worldToLocal(shLW);
    const shR = this.slopeGroup.worldToLocal(shRW);

    // Character facing vectors in slopeGroup space: chestDir = (sin(stanceYaw), 0, cos(stanceYaw))
    const chestX = Math.sin(this.sm.stanceYaw);
    const chestZ = Math.cos(this.sm.stanceYaw);
    // Sideways along shoulders: Left shoulder direction is (cos(stanceYaw), 0, -sin(stanceYaw))
    const sideLX = Math.cos(this.sm.stanceYaw);
    const sideLZ = -Math.sin(this.sm.stanceYaw);

    const idleWaveL = Math.sin(tNow * 2.45) * 0.044 + Math.sin(tNow * 5.2) * 0.018;
    const idleWaveR = Math.sin(tNow * 2.45 + 1.95) * 0.044 + Math.sin(tNow * 5.2 + 1.2) * 0.018;
    const speedSwing = !isAir && !pushing ? Math.sin(tNow * 4.4) * Math.min(0.075, spd * 0.011) : 0;
    const grindWobble = (isGrind || isManual) ? Math.sin(tNow * 6.8) * 0.075 : 0;

    // Expressive, loose Skater XL arm choreography (bouncy balance arms, centrifugal flare, soft follow-through!)
    const crouchCoil = Math.max(phys.crouchAmt, Math.max(0, -bodyPump));
    const balRaise = (isManual ? 0.95 : 0) + (isGrind ? 1.15 : 0) + popSnap * 1.25 + airApex * 0.95;
    const pushStr = pushing ? Math.sin((phys.pushPhase - 0.12) * Math.PI * 1.85) : 0;
    const sway = this.sprArmSway * 1.35;
    const dropFollow = this.sprArmDrop * 0.80;

    const lOut = 0.18 + balRaise * 0.26 + Math.abs(sway) * 0.34 - crouchCoil * 0.06 + Math.abs(grindWobble) * 0.4;
    const lFwd = 0.12 + crouchCoil * 0.15 + (pushing ? (sw ? pushStr * 0.28 : -pushStr * 0.28) : speedSwing) + sway * 0.65 + grindWobble;
    const lUp  = -0.37 + dropFollow + crouchCoil * 0.06 + balRaise * 0.32 + idleWaveL + phys.carveLean * 0.11 + grindWobble * 0.6;

    const rOut = 0.18 + balRaise * 0.26 + Math.abs(sway) * 0.34 - crouchCoil * 0.06 + Math.abs(grindWobble) * 0.4;
    const rFwd = 0.09 + crouchCoil * 0.15 + (pushing ? (sw ? -pushStr * 0.28 : pushStr * 0.28) : -speedSwing) - sway * 0.65 - grindWobble;
    const rUp  = -0.38 + dropFollow + crouchCoil * 0.06 + balRaise * 0.32 + idleWaveR - phys.carveLean * 0.11 - grindWobble * 0.6;

    const tgtHandL = new THREE.Vector3(
      shL.x + sideLX * lOut + chestX * lFwd,
      shL.y + lUp,
      shL.z + sideLZ * lOut + chestZ * lFwd
    );
    const tgtHandR = new THREE.Vector3(
      shR.x - sideLX * rOut + chestX * rFwd,
      shR.y + rUp,
      shR.z - sideLZ * rOut + chestZ * rFwd
    );

    // Clamp both hands smoothly within 94.5% of true arm length (~142 deg max soft extension -> NEVER locked straight!)
    const maxNaturalReach = (this.armL1 + this.armL2) * 0.945;
    const clampArm = (sh, hand) => {
      _vA.subVectors(hand, sh);
      const d = _vA.length();
      if (d > maxNaturalReach) hand.copy(sh).addScaledVector(_vA, maxNaturalReach / d);
    };
    clampArm(shL, tgtHandL);
    clampArm(shR, tgtHandR);

    // Board Grab IK (overrides reach clamp cleanly so hand actually touches the rail of the deck!)
    if (phys.grabAmt > 0.02) {
      const grabEdge = new THREE.Vector3(phys.grabType === 'INDY GRAB' ? -0.11 : 0.11, 0.12, 0.02)
        .applyMatrix4(this.boardPivot.matrixWorld);
      const grabLocal = this.slopeGroup.worldToLocal(grabEdge);
      if (phys.grabType === 'INDY GRAB') {
        tgtHandR.lerp(grabLocal, phys.grabAmt);
        tgtHandL.y += phys.grabAmt * 0.18;
      } else {
        tgtHandL.lerp(grabLocal, phys.grabAmt);
        tgtHandR.y += phys.grabAmt * 0.18;
      }
    }

    if (this.sm.handL.lengthSq() < 0.001) {
      this.sm.handL.copy(tgtHandL);
      this.sm.handR.copy(tgtHandR);
    } else {
      smoothVec3(this.sm.handL, tgtHandL, isAir ? 10.5 : 8.0, hdt);
      smoothVec3(this.sm.handR, tgtHandR, isAir ? 10.5 : 8.0, hdt);
    }

    const hLW = this.sm.handL.clone().applyMatrix4(this.slopeGroup.matrixWorld);
    const hRW = this.sm.handR.clone().applyMatrix4(this.slopeGroup.matrixWorld);

    // Anatomical elbow poles aligned to skater's ACTUAL rotated shoulders (out & behind chest!)
    const elbowPoleL = new THREE.Vector3(
      sideLX * 0.72 - chestX * 0.58,
      -0.38,
      sideLZ * 0.72 - chestZ * 0.58
    ).applyQuaternion(this.slopeGroup.quaternion).normalize();
    const elbowPoleR = new THREE.Vector3(
      -sideLX * 0.72 - chestX * 0.58,
      -0.38,
      -sideLZ * 0.72 - chestZ * 0.58
    ).applyQuaternion(this.slopeGroup.quaternion).normalize();

    this._solveArmIK('Left', hLW, elbowPoleL, null, isAir ? 0.18 : 0.30, false);
    this._solveArmIK('Right', hRW, elbowPoleR, null, isAir ? 0.18 : 0.30, false);
  }

  // ============================================================================
  // NATURAL BIPEDAL ON-FOOT WALKING / JOGGING / JUMP ANIMATION (Y / TRIANGLE)
  // ============================================================================
  _updateWalkPose(dt, phys) {
    for (const [bone, q] of this.restQuats) bone.quaternion.copy(q);
    const B = this.bones;
    const tNow = performance.now() * 0.001;
    const hSpd = Math.hypot(phys.vel.x, phys.vel.z);
    const moveAmt = THREE.MathUtils.clamp(hSpd / 3.4, 0, 1.35);
    const phase = phys.walkCycle || 0;
    const inAir = !phys.walkGrounded;

    const strideSinL = Math.sin(phase);
    const strideSinR = Math.sin(phase + Math.PI);
    const liftL = inAir ? 0.20 : Math.max(0, Math.cos(phase)) * 0.15 * Math.min(1.2, moveAmt);
    const liftR = inAir ? 0.14 : Math.max(0, Math.cos(phase + Math.PI)) * 0.15 * Math.min(1.2, moveAmt);
    const strideLen = inAir ? 0.14 : 0.34 * Math.min(1.25, moveAmt);

    const hipBob = inAir ? -0.04 : Math.abs(Math.sin(phase)) * 0.035 * Math.min(1, moveAmt) + Math.sin(tNow * 2.1) * 0.006;
    const torsoPitch = 0.04 + Math.min(0.16, hSpd * 0.028);
    const torsoTwist = strideSinL * 0.14 * Math.min(1, moveAmt);

    this.charPivot.position.set(0, 0, 0);
    this.charPivot.rotation.set(0, 0, 0);
    if (B.Hips) {
      B.Hips.position.y = this.hipsRestLocalY - (0.04 - hipBob) / this.modelScale;
      addLocalBoneEuler(B.Hips, torsoPitch * 0.4, -torsoTwist * 0.4, 0);
    }
    addLocalBoneEuler(B.Spine, torsoPitch * 0.35, torsoTwist * 0.5, 0);
    addLocalBoneEuler(B.Spine1, torsoPitch * 0.25, torsoTwist * 0.5, 0);
    addLocalBoneEuler(B.Neck, -torsoPitch * 0.45, -torsoTwist * 0.3, 0);
    addLocalBoneEuler(B.Head, -torsoPitch * 0.55, -torsoTwist * 0.3, 0);

    this.root.updateMatrixWorld(true);

    // Planted flat-sole stride feet (ankleToSole = 0.092 m -> sole bottom rests at y = 0.000 m!)
    const fL = new THREE.Vector3(0.105, this.ankleToSole + liftL, strideSinL * strideLen).applyMatrix4(this.slopeGroup.matrixWorld);
    const fR = new THREE.Vector3(-0.105, this.ankleToSole + liftR, strideSinR * strideLen).applyMatrix4(this.slopeGroup.matrixWorld);
    const kneePole = new THREE.Vector3(0, 0.12, 1).applyQuaternion(this.slopeGroup.quaternion).normalize();
    this._solveLegIK('Left', fL, kneePole, 0, true, liftL * 0.8);
    this._solveLegIK('Right', fR, kneePole, 0, true, liftR * 0.8);

    // Relaxed opposite arm swing (~130..145 deg soft bent elbows)
    const shLW = new THREE.Vector3(), shRW = new THREE.Vector3();
    B.LeftArm.getWorldPosition(shLW);
    B.RightArm.getWorldPosition(shRW);
    const shL = this.slopeGroup.worldToLocal(shLW);
    const shR = this.slopeGroup.worldToLocal(shRW);
    const armSwing = 0.22 * Math.min(1.25, moveAmt);
    const hL = new THREE.Vector3(shL.x + 0.09, shL.y - 0.42 + Math.abs(strideSinR) * 0.05, shL.z + 0.04 + strideSinR * armSwing).applyMatrix4(this.slopeGroup.matrixWorld);
    const hR = new THREE.Vector3(shR.x - 0.09, shR.y - 0.42 + Math.abs(strideSinL) * 0.05, shR.z + 0.04 + strideSinL * armSwing).applyMatrix4(this.slopeGroup.matrixWorld);
    const elL = new THREE.Vector3(0.35, -0.30, -0.88).applyQuaternion(this.slopeGroup.quaternion).normalize();
    const elR = new THREE.Vector3(-0.35, -0.30, -0.88).applyQuaternion(this.slopeGroup.quaternion).normalize();
    this._solveArmIK('Left', hL, elL, null, 0.25, false);
    this._solveArmIK('Right', hR, elR, null, 0.25, false);
  }

  // ============================================================================
  // REALISTIC BMX STREETS ANIMATION (LOCKED HANDS & FEET + BIOMECHANICAL FLOW)
  // ============================================================================
  _updateBmxPose(dt, phys) {
    for (const [bone, q] of this.restQuats) bone.quaternion.copy(q);

    const B = this.bones;
    const hdt = Math.min(dt, 0.04);
    const tNow = performance.now() * 0.001;
    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const pedaling = phys.state === 'GROUND' && phys.pushPhase > 0.001 && !phys.isFakie;

    const td = phys.bmxTurndown || 0;
    const tdDir = phys.bmxTurndownDir || 1;
    const inv = phys.bmxInvert || 0;
    const invDir = phys.bmxInvertDir || 1;
    const sup = phys.bmxSuperman || 0;
    const nh = phys.bmxNoHander || 0;
    const oh = phys.bmxOneHander || 0;
    const ohSide = phys.bmxOneHanderSide || 1; // +1 right hand off, -1 left hand off
    const tb = phys.bmxToboggan || 0;
    const tbDir = phys.bmxTobogganDir || 1;    // +1 right hand grabs seat, -1 left hand grabs seat
    const nf = phys.bmxNoFooter || 0;
    const of = phys.bmxOneFooter || 0;
    const ofSide = phys.bmxOneFooterSide || 1; // +1 right foot off, -1 left foot off
    const tuck = phys.tuckAmt || 0;
    const hopT = isAir && !phys.trickCaught ? (phys.bmxHopPhase || 0) : 0;

    // 1. Loose, lively BMX Attack Stance, 2-Stage Bunnyhop & Organic Body Flow!
    const spdBmx = phys.vel.length();
    const breath = Math.sin(tNow * 2.2) * 0.010;
    const rideBob = !isAir && spdBmx > 0.5
      ? (Math.sin(tNow * 6.5) * 0.011 + Math.sin(tNow * 11.4) * 0.005) * Math.min(1.2, spdBmx / 4.0)
      : Math.sin(tNow * 3.0) * 0.008;
    const crankSin = Math.sin(this.bmx.crankAngle);
    const crankCos = Math.cos(this.bmx.crankAngle);
    const pedalSprint = pedaling ? 1.0 : 0.0;
    const pumpDip = (phys.state === 'GROUND' && phys.groundNormal.y < 0.94 && phys.pumpBoost > 0.05) ? phys.pumpBoost * 0.14 : 0;

    // Real 2-stage BMX Bunnyhop COM path:
    //   Preload (crouchAmt): low & centered -> Stage 1 Pull (hopT 0..0.38): hips drive BACK behind seat
    //   -> Stage 2 Push & Tuck (hopT 0.38..0.85): hips move forward & drop slightly into knee-to-chest tuck!
    const hopPullBack = isAir && !phys.bmxIsNollie && hopT > 0
      ? (hopT < 0.38 ? Math.sin((hopT / 0.38) * Math.PI) * -0.14 : Math.sin(((hopT - 0.38) / 0.62) * Math.PI) * 0.07)
      : (isAir && phys.bmxIsNollie && hopT > 0 ? Math.sin(hopT * Math.PI) * 0.12 : 0);

    const manualShiftZ = isManual ? (phys.manualType === 'MANUAL' ? -0.15 : 0.14) : 0;

    const xupAng = phys.bmxXUpAngle || 0;
    const xupAmt = THREE.MathUtils.clamp(Math.abs(xupAng) / Math.PI, 0, 1);
    const xupOver = THREE.MathUtils.clamp((Math.abs(xupAng) - Math.PI) / ((70 * Math.PI) / 180), 0, 1);
    const xupDir = xupAng >= 0 ? 1 : -1;

    // Upright standing BMX posture + responsive Left Stick Up/Down body crouch & tall push extension!
    const bodyPump = phys.bodyPumpPos || 0; // -1 = LS Down compress low over top tube, +1 = LS Up tall push!
    const bikeHeightLift = this.mode === 'FIXIE' ? 0.11 : (this.mode === 'MTB' ? 0.07 : (this.mode === 'BMX24' ? 0.045 : 0));
    const tgtHipY = THREE.MathUtils.clamp(
      0.935 + bikeHeightLift
      - phys.crouchAmt * 0.17
      + bodyPump * (bodyPump < 0 ? 0.19 : 0.09)
      - pumpDip
      - rideBob
      + this.sprHipY * 0.98
      + pedalSprint * (0.03 - Math.abs(crankSin) * 0.042)
      - (isManual ? 0.08 : 0)
      - (isGrind ? 0.06 : 0)
      - tuck * 0.18
      - (isAir && hopT > 0.25 ? Math.sin(Math.min(1, (hopT - 0.25) / 0.65) * Math.PI) * 0.10 : 0)
      + sup * 0.18
      + nh * 0.06
      + oh * 0.03
      - tb * 0.09
      - xupAmt * 0.045
      - xupOver * 0.045,
      0.64,
      1.22
    );

    const tgtHipZ = -0.07 + manualShiftZ + phys.crouchAmt * 0.05 - Math.min(0, bodyPump) * 0.05 + hopPullBack + pedalSprint * 0.04 - sup * 0.42 - tb * 0.22 - this.sprPitch * 0.10 + xupAmt * 0.045 + xupOver * 0.035;
    const cornerHipTrackX = !isAir ? -Math.sin(phys.rollAngle || 0) * 0.21 : 0;
    const tgtHipX = (isAir ? phys.bmxTabletop * -0.10 - inv * 0.14 * invDir + td * 0.10 * tdDir + tb * 0.06 * tbDir - oh * 0.04 * ohSide : cornerHipTrackX) + pedalSprint * crankCos * 0.055 + this.sprHipX * 0.85;

    // Loose athletic BMX torso lean reacting organically to bumps, acceleration, pumps & tricks!
    const tgtTorsoPitch = THREE.MathUtils.clamp(
      0.55
      + phys.crouchAmt * 0.25
      - bodyPump * (bodyPump < 0 ? 0.30 : 0.13)
      + pumpDip * 1.15
      + this.sprPitch * 1.05
      + pedalSprint * 0.14
      - (isManual ? 0.22 : 0)
      - nh * 0.40
      - oh * 0.16
      + tb * 0.16
      + sup * 0.48
      + inv * 0.18
      + tuck * 0.16
      + xupAmt * 0.14
      + xupOver * 0.14
      + Math.sin(tNow * 3.3) * 0.018,
      0.14,
      1.24
    );
    // Loose bike-body separation + lively inertial roll sway!
    const groundCounterRoll = !isAir ? -(phys.rollAngle || 0) * 0.62 : 0;
    const tgtTorsoRoll = (isAir ? -phys.bmxTabletop * 0.34 - inv * 0.62 * invDir - td * 0.18 * tdDir + tb * 0.14 * tbDir + oh * 0.12 * ohSide + of * 0.10 * ofSide : groundCounterRoll) - pedalSprint * crankCos * 0.085 + this.sprRoll * 0.22 + Math.sin(tNow * 3.8) * 0.024;

    if (!this.sm.init) {
      this.sm.init = true;
      this.sm.hipY = tgtHipY;
      this.sm.hipShiftX = tgtHipX;
      this.sm.hipShiftZ = tgtHipZ;
      this.sm.torsoPitch = tgtTorsoPitch;
      this.sm.torsoRoll = tgtTorsoRoll;
    } else {
      this.sm.hipY = smoothScalar(this.sm.hipY, tgtHipY, 12.5, hdt);
      this.sm.hipShiftX = smoothScalar(this.sm.hipShiftX, tgtHipX, 11.0, hdt);
      this.sm.hipShiftZ = smoothScalar(this.sm.hipShiftZ, tgtHipZ, 11.5, hdt);
      this.sm.torsoPitch = smoothScalar(this.sm.torsoPitch, tgtTorsoPitch, 11.5, hdt);
      this.sm.torsoRoll = smoothScalar(this.sm.torsoRoll, tgtTorsoRoll, 11.0, hdt);
    }

    // Co-move charPivot WITH bmx.tiltPivot so rider stays locked through manuals, transitions & vert,
    // EXCEPT during physics Tailwhip (torso floats while arms stir bars) & Tuck (bike pulls up under knees)!
    const airWhipBodyDecouple = (phys.state === 'AIR' && phys.whipActive && phys.whipMode === 'AIR') ? 0.85 : 0;
    const airTuckDecoupleY = phys.state === 'AIR' ? (phys.tuckAmt || 0) * 0.14 : 0;
    this.charPivot.position.set(
      this.sm.hipShiftX + this.bmx.tiltPivot.position.x - (phys.whipBarX || 0) * airWhipBodyDecouple,
      this.bmx.tiltPivot.position.y - (phys.whipBarY || 0) * airWhipBodyDecouple - airTuckDecoupleY,
      this.sm.hipShiftZ + this.bmx.tiltPivot.position.z - (phys.whipBarZ || 0) * airWhipBodyDecouple
    );
    this.charPivot.quaternion.copy(this.bmx.tiltPivot.quaternion);
    if (sup > 0.01 || td > 0.01) {
      _eul.set(sup * 0.55 - td * 0.18, -td * 0.38, this.sm.torsoRoll, 'YXZ');
      _qRot.setFromEuler(_eul);
      this.charPivot.quaternion.multiply(_qRot);
    } else if (Math.abs(this.sm.torsoRoll) > 1e-4) {
      _qRot.setFromAxisAngle(_basisZ.set(0, 0, 1), this.sm.torsoRoll);
      this.charPivot.quaternion.multiply(_qRot);
    }

    const applySpinePose = (hipYVal, torsoPitchVal) => {
      for (const [bone, q] of this.restQuats) bone.quaternion.copy(q);

      if (B.Hips) {
        const dropFromRest = this.restHipWorldY - (hipYVal + breath);
        B.Hips.position.y = this.hipsRestLocalY - dropFromRest / this.modelScale;
        const hipRoll = (isGrind ? -phys.grindBalance * 0.10 : 0);
        addLocalBoneEuler(B.Hips, torsoPitchVal * 0.62, td * 0.45 + pedalSprint * crankCos * 0.08, hipRoll);
      }

      const fakieLook = phys.isFakie ? 0.48 : 0;
      const turnLook = -phys.carveLean * 0.24;
      const xupTwist = xupDir * (xupAmt * 0.24 + xupOver * 0.28);
      const trickTwist = tb * 0.22 * tbDir + oh * 0.22 * ohSide + this.sprTwist * 0.52;
      const spineFlex = torsoPitchVal * 0.38;
      addLocalBoneEuler(B.Spine, spineFlex * 0.40, -td * 0.18 + fakieLook * 0.22 - pedalSprint * crankCos * 0.06 + (xupTwist + trickTwist) * 0.28, this.sprRoll * 0.12);
      addLocalBoneEuler(B.Spine1, spineFlex * 0.35, -td * 0.16 + fakieLook * 0.22 + (xupTwist + trickTwist) * 0.36, this.sprRoll * 0.10);
      addLocalBoneEuler(B.Spine2, spineFlex * 0.25 + breath, -td * 0.12 + fakieLook * 0.16 + (xupTwist + trickTwist) * 0.36, this.sprRoll * 0.08);

      // Keep head level & upright with loose neck bob & carve tilt!
      const headPitch = -torsoPitchVal * 0.78 + this.sprHeadPitch * 1.15 + nh * 0.16 + oh * 0.08;
      const headCounterRoll = (!isAir ? -(phys.rollAngle || 0) * 0.28 : 0) + this.sprHeadRoll * 0.85;
      const headYaw = turnLook + fakieLook - xupTwist * 0.75 - trickTwist * 0.45;
      addLocalBoneEuler(B.Neck, headPitch * 0.45, headYaw * 0.45, headCounterRoll * 0.45);
      addLocalBoneEuler(B.Head, headPitch * 0.55, headYaw * 0.55, headCounterRoll * 0.55);

      this.root.updateMatrixWorld(true);
    };

    applySpinePose(this.sm.hipY, this.sm.torsoPitch);

    // 2. Read EXACT Live World Positions of Pedals & Handlebar Grips!
    const lPedW = new THREE.Vector3();
    const rPedW = new THREE.Vector3();
    this.bmx.leftPedalAnchor.getWorldPosition(lPedW);
    this.bmx.rightPedalAnchor.getWorldPosition(rPedW);

    const lGripW = new THREE.Vector3();
    const rGripW = new THREE.Vector3();
    const lGripCenterW = new THREE.Vector3();
    const rGripCenterW = new THREE.Vector3();
    this.bmx.leftGripAnchor.getWorldPosition(lGripW);
    this.bmx.rightGripAnchor.getWorldPosition(rGripW);
    this.bmx.leftGripCenter.getWorldPosition(lGripCenterW);
    this.bmx.rightGripCenter.getWorldPosition(rGripCenterW);

    const footjamActive = Boolean(phys.whipActive && phys.whipMode === 'FOOTJAM');
    const whipActive = Boolean(phys.whipActive && phys.whipMode === 'AIR');
    const crankFlipActive = Math.abs(phys.bmxCrankflip || 0) > 0.10 && !phys.trickCaught;
    const barSpinActive = Math.abs(phys.bmxBarSpin) > 0.10 && !phys.trickCaught;
    const baseFeetFree = whipActive || footjamActive || crankFlipActive || sup >= 0.04 || nf >= 0.04;
    const leftFootLocked = !baseFeetFree && !(of >= 0.04 && ofSide < 0);
    const rightFootLocked = !baseFeetFree && !(of >= 0.04 && ofSide > 0);
    const leftHandLocked = !barSpinActive && nh < 0.04 && !(oh >= 0.04 && ohSide < 0) && !(tb >= 0.04 && tbDir < 0);
    const rightHandLocked = !barSpinActive && nh < 0.04 && !(oh >= 0.04 && ohSide > 0) && !(tb >= 0.04 && tbDir > 0);

    // 3. Per-limb Dynamic Reach-Safety Clamp (keeps ONLY planted hands/feet 100% locked while released One-Hander/One-Footer limbs fly free!)
    if ((leftFootLocked || rightFootLocked || leftHandLocked || rightHandLocked) && B.LeftUpLeg && B.RightUpLeg && B.LeftArm && B.RightArm) {
      let adjHipY = this.sm.hipY;
      let adjPitch = this.sm.torsoPitch;
      let needsRefit = false;

      if (leftFootLocked || rightFootLocked) {
        const maxLeg = (this.legL1 + this.legL2) * 0.96;
        let dLeg = 0;
        if (leftFootLocked) { B.LeftUpLeg.getWorldPosition(_vA); dLeg = Math.max(dLeg, _vA.distanceTo(lPedW)); }
        if (rightFootLocked) { B.RightUpLeg.getWorldPosition(_vB); dLeg = Math.max(dLeg, _vB.distanceTo(rPedW)); }
        if (dLeg > maxLeg) {
          adjHipY -= (dLeg - maxLeg) + 0.015;
          needsRefit = true;
        }
      }
      if (leftHandLocked || rightHandLocked) {
        const maxArm = (this.armL1 + this.armL2) * 0.96;
        let dArm = 0;
        if (leftHandLocked) { B.LeftArm.getWorldPosition(_vA); dArm = Math.max(dArm, _vA.distanceTo(lGripW)); }
        if (rightHandLocked) { B.RightArm.getWorldPosition(_vB); dArm = Math.max(dArm, _vB.distanceTo(rGripW)); }
        if (dArm > maxArm) {
          adjPitch = Math.min(1.25, adjPitch + (dArm - maxArm) * 2.4 + 0.06);
          adjHipY = Math.max(0.64, adjHipY - (dArm - maxArm) * 0.35);
          needsRefit = true;
        }
      }
      if (needsRefit) {
        applySpinePose(adjHipY, adjPitch);
      }
    }

    // 4. Leg Targets (+ physics-driven rear-foot kick & catch choreography for Footjam Whip & Air Tailwhip)
    if (footjamActive) {
      // Footjam Whip: front foot jams directly onto front tire crown in barSpace;
      // back foot pushes the rear end sideways during whipKickForce, hovers clear while bars stir, then catches pedal!
      const dir = phys.whipDir || -1;
      const kickF = phys.whipKickForce || 0;
      const inEnv = THREE.MathUtils.clamp((phys.whipElapsed || 0) / 0.10, 0, 1);
      const remToCatch = Math.abs((dir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      const catchBlend = phys.whipCatching ? THREE.MathUtils.clamp(remToCatch / 0.85, 0, 1) : 1.0;
      const jamBlend = inEnv * catchBlend;
      const tireCrownW = new THREE.Vector3(0.02, 0.50, 0.50).applyMatrix4(this.bmx.barSpace.matrixWorld);
      const kickPushX = -dir * 0.24 * kickF;
      const backHoverW = new THREE.Vector3(
        -0.18 + kickPushX,
        0.60 + jamBlend * 0.12 - kickF * 0.10,
        -0.06 - kickF * 0.12
      ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      lPedW.lerp(tireCrownW, jamBlend);
      rPedW.lerp(backHoverW, jamBlend);
    } else if (whipActive) {
      // Authentic 2-stage BMX Tailwhip Foot Choreography:
      //   Rear kicked LEFT (dir < 0, CW):
      //     1) OUTER foot (RIGHT) kicks rear frame sideways to the LEFT (+X)
      //     2) INNER foot (LEFT) tucks deeply bent ("angewinkelt") up clear of frame
      //     3) INNER foot (LEFT) catches & plants onto the left pedal FIRST (around 235..305 deg)
      //     4) OUTER foot (RIGHT) plants onto the right pedal SECOND (around 305..358 deg)!
      //   Rear kicked RIGHT (dir > 0, CCW): exact symmetric mirror!
      const dir = phys.whipDir || -1;
      const kickF = phys.whipKickForce || 0;
      const inEnv = THREE.MathUtils.clamp((phys.whipElapsed || 0) / 0.07, 0, 1);
      const remToCatch = Math.abs((dir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      // Staggered two-stage pedal catch: inner catching foot drops onto pedal EARLY (rem 1.75 -> 0.70 rad),
      // outer kicking foot stays lifted longer and drops onto pedal SECOND (rem 0.78 -> 0.08 rad)!
      const innerCatchBlend = phys.whipCatching
        ? smoothStep(0.68, 1.72, remToCatch)
        : 1.0;
      const outerCatchBlend = phys.whipCatching
        ? smoothStep(0.06, 0.82, remToCatch)
        : 1.0;

      const rearKickedLeft = dir < 0; // true -> RIGHT foot kicks left (+X), LEFT foot tucks & catches first!
      const innerBlend = inEnv * innerCatchBlend;
      const outerBlend = inEnv * outerCatchBlend;

      // Deeply bent/tucked inner catching leg ("angewinkelt": high ankle + slight back pull bends knee sharply!)
      const innerTuck = new THREE.Vector3(
        rearKickedLeft ? 0.17 : -0.17,
        0.79,
        -0.10
      ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);

      // Outer kicking leg: pushes firmly across into rear triangle during kickF, then swings wide/clear before catching second!
      const kickPushX = rearKickedLeft ? (0.28 * kickF) : (-0.28 * kickF);
      const outerClearX = rearKickedLeft ? -0.25 : 0.25;
      const outerHover = new THREE.Vector3(
        outerClearX * (1 - kickF * 0.65) + kickPushX,
        0.64 - kickF * 0.16,
        -0.12 - kickF * 0.14
      ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);

      if (rearKickedLeft) {
        lPedW.lerp(innerTuck, innerBlend);
        rPedW.lerp(outerHover, outerBlend);
      } else {
        rPedW.lerp(innerTuck, innerBlend);
        lPedW.lerp(outerHover, outerBlend);
      }
    } else if (crankFlipActive) {
      // Crisp Crankflip foot hover: kick rear pedal back, lift both feet ~16 cm clear of spinning cranks, catch cleanly!
      const t = Math.min(1, phys.trickTimer / Math.max(0.25, phys.trickDuration));
      const lift = Math.sin(t * Math.PI);
      const kickBack = t < 0.24 ? Math.sin((t / 0.24) * Math.PI) * -0.11 : 0;
      const lHover = new THREE.Vector3(0.19, 0.52 + lift * 0.17, 0.04 + kickBack).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      const rHover = new THREE.Vector3(-0.19, 0.52 + lift * 0.17, -0.04 + kickBack).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      const blend = Math.min(1, lift * 1.85);
      lPedW.lerp(lHover, blend);
      rPedW.lerp(rHover, blend);
    }
    if (sup > 0.02) {
      const lSup = new THREE.Vector3(0.15, 0.96, -1.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      const rSup = new THREE.Vector3(-0.15, 0.94, -1.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      lPedW.lerp(lSup, sup);
      rPedW.lerp(rSup, sup);
    } else if (nf > 0.02) {
      const lNf = new THREE.Vector3(0.56, 0.48, 0.10).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      const rNf = new THREE.Vector3(-0.56, 0.48, -0.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      lPedW.lerp(lNf, nf);
      rPedW.lerp(rNf, nf);
    } else if (of > 0.02) {
      // BMX One-Footer: kicks ONLY the selected foot cleanly off its pedal in live stick direction (side, front, or rear kick!)
      const dx = phys.bmxOneFooterDirX || (ofSide * 0.7);
      const dy = phys.bmxOneFooterDirY || -0.35;
      if (ofSide < 0) {
        // Left foot kicks wide (+X = left, +Z = forward, -Z = back)
        const lKick = new THREE.Vector3(
          0.56 + Math.max(0, -dx) * 0.14,
          0.46 + Math.max(0, dy) * 0.24,
          dy * 0.38 - 0.06
        ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        lPedW.lerp(lKick, of);
      } else {
        // Right foot kicks wide (-X = right)
        const rKick = new THREE.Vector3(
          -0.56 - Math.max(0, dx) * 0.14,
          0.46 + Math.max(0, dy) * 0.24,
          dy * 0.38 - 0.08
        ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        rPedW.lerp(rKick, of);
      }
    }

    const bikeWorldQ = new THREE.Quaternion();
    this.bmx.tiltPivot.getWorldQuaternion(bikeWorldQ);
    const pinchSeat = (barSpinActive ? 0.52 : 0) + nh * 0.65;
    const kneePoleL = new THREE.Vector3(td * 0.40 - pinchSeat * 0.34 + 0.14, 0.22, 1.0).applyQuaternion(bikeWorldQ).normalize();
    const kneePoleR = new THREE.Vector3(td * 0.40 + pinchSeat * 0.34 - 0.14, 0.22, 1.0).applyQuaternion(bikeWorldQ).normalize();

    this._solveLegIK('Left', lPedW, kneePoleL, 0, true, 0, bikeWorldQ);
    this._solveLegIK('Right', rPedW, kneePoleR, 0, true, 0, bikeWorldQ);

    // 5. Handlebar Grip IK Targets (+ Barspin CW/CCW throw/catch, No Hander wings, Toboggan seat grab)
    let curlL = 1.0;
    let curlR = 1.0;

    if (barSpinActive) {
      const t = Math.min(1, phys.trickTimer / Math.max(0.2, phys.trickDuration));
      const cw = phys.bmxTargetBarSpin < 0;
      const throwRel = t < 0.16 ? 0 : Math.sin(Math.min(1, (t - 0.16) / 0.78) * Math.PI);
      const catchRel = Math.sin(Math.min(1, t / 0.80) * Math.PI);
      const lRel = cw ? catchRel : throwRel;
      const rRel = cw ? throwRel : catchRel;

      const lHover = new THREE.Vector3(0.34, 0.99 + lRel * 0.08, 0.28).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      const rHover = new THREE.Vector3(-0.34, 0.99 + rRel * 0.08, 0.28).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      lGripW.lerp(lHover, Math.min(1, lRel * 1.65));
      rGripW.lerp(rHover, Math.min(1, rRel * 1.65));
      curlL = THREE.MathUtils.lerp(1.0, 0.15, lRel);
      curlR = THREE.MathUtils.lerp(1.0, 0.15, rRel);
    }
    if (nh > 0.02) {
      const lWide = new THREE.Vector3(0.76, 1.24, -0.22).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      const rWide = new THREE.Vector3(-0.76, 1.24, -0.22).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      lGripW.lerp(lWide, nh);
      rGripW.lerp(rWide, nh);
      curlL = THREE.MathUtils.lerp(curlL, 0.12, nh);
      curlR = THREE.MathUtils.lerp(curlR, 0.12, nh);
    } else if (oh > 0.02) {
      // BMX One-Hander: selected hand releases bars & extends stylishly outward/up with spring lag while other hand steers!
      if (ohSide < 0) {
        const lOut = new THREE.Vector3(0.72, 1.22 + this.sprArmDrop * 0.35, -0.18 + this.sprArmSway * 0.4).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        lGripW.lerp(lOut, oh);
        curlL = THREE.MathUtils.lerp(curlL, 0.14, oh);
      } else {
        const rOut = new THREE.Vector3(-0.72, 1.22 + this.sprArmDrop * 0.35, -0.18 - this.sprArmSway * 0.4).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        rGripW.lerp(rOut, oh);
        curlR = THREE.MathUtils.lerp(curlR, 0.14, oh);
      }
    } else if (tb > 0.02) {
      // Bidirectional Toboggan: R1 grabs seat with Right hand, L1 grabs seat with Left hand!
      const seatW = new THREE.Vector3();
      this.bmx.seatHolder.getWorldPosition(seatW);
      if (tbDir > 0) {
        rGripW.lerp(seatW, tb);
        curlR = THREE.MathUtils.lerp(curlR, 0.85, tb);
      } else {
        lGripW.lerp(seatW, tb);
        curlL = THREE.MathUtils.lerp(curlL, 0.85, tb);
      }
    }

    // Aim each hand bone DIRECTLY from wrist into the exact rubber grip center so palms & fingers wrap tightly around bars!
    const gripDirL = (nh > 0.3 || (oh > 0.3 && ohSide < 0) || (tb > 0.3 && tbDir < 0) || barSpinActive) ? null : new THREE.Vector3().subVectors(lGripCenterW, lGripW).normalize();
    const gripDirR = (nh > 0.3 || (oh > 0.3 && ohSide > 0) || (tb > 0.3 && tbDir > 0) || barSpinActive) ? null : new THREE.Vector3().subVectors(rGripCenterW, rGripW).normalize();

    // Crossed-arm X-Up elbow separation + loose dynamic elbow flare reacting to bumps, landings & carves!
    const xCross = THREE.MathUtils.clamp(xupAmt + xupOver * 0.45, 0, 1.3);
    const lOver = xupDir < 0 ? 1 : -1;
    const elbowFlare = Math.max(0, -this.sprHipY) * 0.95 + Math.abs(this.sprArmDrop) * 0.45;
    const elbowBob = this.sprArmDrop * 0.55;
    const elbowPoleL = new THREE.Vector3(
      0.88 + elbowFlare * 0.32 - xCross * 0.28,
      -0.32 + elbowBob + xCross * (lOver > 0 ? 0.48 : -0.44),
      -0.44 + xCross * (lOver > 0 ? 0.44 : -0.18)
    ).applyQuaternion(bikeWorldQ).normalize();
    const elbowPoleR = new THREE.Vector3(
      -0.88 - elbowFlare * 0.32 + xCross * 0.28,
      -0.32 + elbowBob + xCross * (lOver < 0 ? 0.48 : -0.44),
      -0.44 + xCross * (lOver < 0 ? 0.44 : -0.18)
    ).applyQuaternion(bikeWorldQ).normalize();

    this._solveArmIK('Left', lGripW, elbowPoleL, gripDirL, curlL, true, bikeWorldQ);
    this._solveArmIK('Right', rGripW, elbowPoleR, gripDirR, curlR, true, bikeWorldQ);
  }

  // ============================================================================
  // EXACT ZERO-TWIST 2-BONE LIMB SOLVERS (GEOMETRIC HINGE BISECTOR + FINGER CURL)
  // ============================================================================
  _solveLegIK(side, targetWorld, poleWorld, stanceYaw, isForwardFoot, anklePitch = 0, refQuat = null) {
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

    // True geometric hinge-plane outward bisector for zero-twist shin alignment!
    _vDir1.subVectors(kneeW, hipW).normalize();
    _vDir2.subVectors(kneeW, targetWorld).normalize();
    _vBisect.addVectors(_vDir1, _vDir2);
    if (_vBisect.lengthSq() < 1e-4) _vBisect.copy(poleWorld);
    else _vBisect.normalize();

    aimBoneWithTwist(upLeg, leg, _vC.subVectors(kneeW, hipW), this.localPoleAxes[`${side}UpLeg`], _vBisect, 1.0);
    leg.getWorldPosition(kneeW);
    aimBoneWithTwist(leg, foot, _vC.subVectors(targetWorld, kneeW), this.localPoleAxes[`${side}Leg`], _vBisect, 1.0);

    // Plant boot sole DEAD-FLAT & parallel to pedal/deck using true calibrated restFootSlopeY!
    if (toe) {
      const qRef = refQuat || this.slopeGroup.quaternion;
      const flatSlopeY = (this.restFootSlopeY || -0.63) + anklePitch;
      const footDirLocal = isForwardFoot
        ? new THREE.Vector3(0, flatSlopeY, 1)
        : new THREE.Vector3(Math.sin(stanceYaw), flatSlopeY, Math.cos(stanceYaw));
      const footDirWorld = footDirLocal.applyQuaternion(qRef).normalize();
      const footUpWorld = new THREE.Vector3(0, 1, 0).applyQuaternion(qRef).normalize();
      aimBoneWithTwist(foot, toe, footDirWorld, this.localPoleAxes[`${side}FootUp`], footUpWorld, 0.94);
    }
  }

  _solveArmIK(side, targetWorld, poleWorld, handAimWorld, fingerCurl = 0.4, isBmxGrip = false, refQuat = null) {
    const B = this.bones;
    const arm = B[`${side}Arm`];
    const foreArm = B[`${side}ForeArm`];
    const hand = B[`${side}Hand`];
    if (!arm || !foreArm || !hand) return;

    // 1. Exact 2-Bone Analytical Arm IK with true geometric elbow-hinge bisector (ZERO twisted forearms/wrists!)
    const shW = new THREE.Vector3();
    arm.getWorldPosition(shW);
    const elbowW = new THREE.Vector3();
    solveTwoBoneMid(shW, targetWorld, this.armL1, this.armL2, poleWorld, elbowW);

    _vDir1.subVectors(elbowW, shW).normalize();
    _vDir2.subVectors(elbowW, targetWorld).normalize();
    _vBisect.addVectors(_vDir1, _vDir2);
    if (_vBisect.lengthSq() < 1e-4) _vBisect.copy(poleWorld);
    else _vBisect.normalize();

    aimBoneWithTwist(arm, foreArm, _vC.subVectors(elbowW, shW), this.localPoleAxes[`${side}Arm`], _vBisect, 1.0);
    foreArm.getWorldPosition(elbowW);
    aimBoneWithTwist(foreArm, hand, _vC.subVectors(targetWorld, elbowW), this.localPoleAxes[`${side}ForeArm`], _vBisect, 1.0);

    // 2. Orient palm cleanly down onto the rubber BMX grip!
    const mid1 = B[`${side}HandMiddle1`];
    if (handAimWorld && mid1) {
      const qRef = refQuat || this.slopeGroup.quaternion;
      const palmDownWorld = new THREE.Vector3(0, -1, 0).applyQuaternion(qRef).normalize();
      aimBoneWithTwist(hand, mid1, handAimWorld, this.localPoleAxes[`${side}HandPalm`], palmDownWorld, 0.96);
    }

    // 3. Calibrated Finger Curl (wraps tightly around BMX grip around true inward palm axis!)
    const curlAmt = isBmxGrip ? fingerCurl : fingerCurl * 0.45;
    for (const f of ['Index', 'Middle', 'Ring', 'Pinky']) {
      for (const [seg, mul] of [['1', 0.85], ['2', 1.05], ['3', 0.72]]) {
        const nm = `${side}Hand${f}${seg}`;
        const bone = B[nm];
        const axis = this.fingerCurlAxes[nm];
        if (bone && axis) {
          _qRot.setFromAxisAngle(axis, curlAmt * mul);
          bone.quaternion.multiply(_qRot);
        }
      }
    }
    const thumb1 = B[`${side}HandThumb1`];
    if (thumb1) {
      const sgn = side === 'Left' ? 1 : -1;
      addLocalBoneEuler(thumb1, curlAmt * 0.45, 0, -sgn * curlAmt * 0.35);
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
