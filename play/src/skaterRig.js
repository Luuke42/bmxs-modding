// Rigged Phase I Clone Trooper (66-bone Analytical 2-Bone IK Skate 3 + BMX Streets Animator) + 8.25" Skateboard + 20" BMX + Grind Sparks
import * as THREE from 'three';
import { BmxBikeRig } from './bmxBike.js';

const _vA = new THREE.Vector3();
const _vB = new THREE.Vector3();
const _vFrom = new THREE.Vector3();
const _vTo = new THREE.Vector3();
const _qRot = new THREE.Quaternion();
const _qParent = new THREE.Quaternion();
const _qParentInv = new THREE.Quaternion();
const _qDelta = new THREE.Quaternion();
const _qId = new THREE.Quaternion();
const _eul = new THREE.Euler();
const _up = new THREE.Vector3(0, 1, 0);

function aimBoneWorldDir(bone, child, worldDir, weight = 1.0) {
  if (!bone || !child || !bone.parent) return;
  bone.getWorldPosition(_vA);
  child.getWorldPosition(_vB);
  _vFrom.subVectors(_vB, _vA);
  if (_vFrom.lengthSq() < 1e-10 || worldDir.lengthSq() < 1e-10) return;

  _vTo.copy(worldDir).normalize();
  _qRot.setFromUnitVectors(_vFrom.normalize(), _vTo);
  if (weight < 1.0) _qRot.slerp(_qId, 1.0 - weight);
  bone.parent.getWorldQuaternion(_qParent);
  _qParentInv.copy(_qParent).invert();
  _qDelta.copy(_qParentInv).multiply(_qRot).multiply(_qParent);
  bone.quaternion.premultiply(_qDelta);
  bone.updateMatrixWorld(true);
}

/**
 * Analytical 2-bone IK solver in world space: computes exact mid-joint (knee / elbow) world position
 * given rootPos, targetPos, limb lengths (L1, L2), and pole direction (knee-forward / elbow-back).
 */
function solveTwoBoneMid(rootPos, targetPos, L1, L2, poleDir, outMid) {
  const toTarget = _vFrom.subVectors(targetPos, rootPos);
  let dist = toTarget.length();
  const minD = Math.abs(L1 - L2) + 0.02;
  const maxD = (L1 + L2) * 0.992;
  if (dist < 1e-5) {
    outMid.copy(rootPos).addScaledVector(poleDir, L1);
    return;
  }
  const dir = _vTo.copy(toTarget).multiplyScalar(1 / dist);
  dist = Math.max(minD, Math.min(maxD, dist));

  // Law of cosines for angle at root
  const cosA = THREE.MathUtils.clamp((L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist), -1, 1);
  const sinA = Math.sqrt(Math.max(0, 1 - cosA * cosA));

  // Gram-Schmidt orthogonal pole vector
  const bendDir = new THREE.Vector3().copy(poleDir).addScaledVector(dir, -poleDir.dot(dir));
  if (bendDir.lengthSq() < 1e-6) bendDir.set(0, 0, 1);
  bendDir.normalize();

  outMid.copy(rootPos)
    .addScaledVector(dir, cosA * L1)
    .addScaledVector(bendDir, sinA * L1);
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

    // Skateboard pivot (spins independently during Kickflip/Heelflip/Shuvit/360 Flip!)
    this.boardPivot = new THREE.Group();
    this.slopeGroup.add(this.boardPivot);
    this.boardMesh = null;

    // 20" Street BMX Bike Rig (shown in BMX Streets mode!)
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
    this.hipsRestLocalY = 0;
    this.modelScale = 1;
    this.legL1 = 0.42;
    this.legL2 = 0.40;
    this.armL1 = 0.28;
    this.armL2 = 0.27;
    this.ready = false;

    // Physics-based spring-damper body looseness (organic landing compression, torso inertia & sway!)
    this.sprHipY = 0;
    this.sprHipVy = 0;
    this.sprPitch = 0;
    this.sprPitchV = 0;
    this.sprRoll = 0;
    this.sprRollV = 0;
    this.sprHeadPitch = 0;
    this.sprHeadPitchV = 0;
    this.prevVelY = 0;

    // Grind spark pool
    this.sparks = [];
    this.sparkGroup = new THREE.Group();
    this.root.add(this.sparkGroup);
    const sGeo = new THREE.BoxGeometry(0.025, 0.025, 0.09);
    const sMat = new THREE.MeshBasicMaterial({ color: 0xffd260 });
    for (let i = 0; i < 18; i++) {
      const m = new THREE.Mesh(sGeo, sMat);
      m.visible = false;
      this.sparkGroup.add(m);
      this.sparks.push({ mesh: m, vel: new THREE.Vector3(), life: 0 });
    }
  }

  async load(gltfLoader, cloneUrl, boardUrl, texLoader = null) {
    // 0. Kick off loading real high-poly BMX parts (Stolen E-Train v2, KHE MAC2+ Tanwall, Odyssey Aitken Seat)
    if (texLoader) {
      this.bmx.loadRealParts(gltfLoader, texLoader);
    }
    // 1. Load 8.25" skateboard GLB (fallback to procedural board if unavailable)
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
      // Scale to realistic 0.81 m skateboard length and align long axis along +Z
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

    // 2. Load rigged Phase I Clone Trooper GLB (66 Mixamo joints!)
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
        const base = obj.name.split('_')[0];
        if (!this.bones[base]) this.bones[base] = obj;
        this.restQuats.set(obj, obj.quaternion.clone());
      }
    });

    scene.updateMatrixWorld(true);
    // Measure skeleton height directly from bones (matching Order42 cloneTrooper.ts!)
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

    // Measure exact world limb segment lengths for analytical 2-bone IK!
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
    if (this.mode === 'SKATE') {
      this.charPivot.position.set(0, 0, 0);
      this.charPivot.rotation.set(0, 0, 0);
    }
  }

  update(dt, phys) {
    if (phys.mode && phys.mode !== this.mode) this.setMode(phys.mode);

    // 1. Place root at rider world position & smoothly align to ramp slope normal
    this.root.position.copy(phys.pos);
    const slopeQuat = new THREE.Quaternion().setFromUnitVectors(_up, phys.smoothNormal);
    const yawQuat = new THREE.Quaternion().setFromAxisAngle(_up, phys.yaw);
    this.slopeGroup.quaternion.copy(slopeQuat).multiply(yawQuat);

    if (this.mode === 'BMX') {
      this.bmx.update(dt, phys);
      this._updateSparks(dt, phys);
      if (this.ready) this._updateBmxPose(dt, phys);
      return;
    }

    // 2. Board transform (tilt on carve, pitch on manual/ollie, roll/yaw on flip/shuvit/grind)
    const airLift = phys.state === 'AIR' ? Math.sin(Math.min(1, phys.trickTimer / 0.36) * Math.PI) * 0.14 : 0;
    this.boardPivot.position.set(0, 0.0 + airLift, 0);
    const carveRoll = phys.state === 'GROUND' ? -phys.carveLean * 0.16 : 0;
    this.boardPivot.rotation.order = 'YXZ';
    this.boardPivot.rotation.set(-phys.boardPitch, phys.boardYaw, phys.boardRoll + carveRoll);

    // 3. Update sparks during metal grinds
    this._updateSparks(dt, phys);

    if (!this.ready) return;

    // 4. Reset all skeleton bones to exact bind-pose rest quaternions
    for (const [bone, q] of this.restQuats) {
      bone.quaternion.copy(q);
    }

    const B = this.bones;
    const tNow = performance.now() * 0.001;
    const hSpeed = Math.hypot(phys.vel.x, phys.vel.z);

    // Athletic Skate 3 posture parameters
    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const pushing = phys.pushPhase > 0.001;

    // Pelvis vertical drop (athletic knee bend + crouch anticipation + landing absorption + air tuck!)
    const baseSquat = 0.09 + Math.min(0.06, hSpeed * 0.005);
    const crouchDrop = phys.crouchAmt * 0.24 + phys.landCompress * 0.20 + (isGrind ? 0.12 : 0) + (isManual ? 0.08 : 0);
    const pushBob = pushing ? Math.sin(phys.pushPhase * Math.PI) * 0.10 : 0;
    const airTuck = isAir ? Math.sin(Math.min(1, phys.airTime / 0.55) * Math.PI) * 0.14 + phys.grabAmt * 0.16 : 0;
    const totalDrop = Math.min(0.36, baseSquat + crouchDrop + pushBob - airTuck * 0.35);

    // Sideways Regular skateboard stance: Left foot front (+Z), Right foot back (-Z), chest faces -X (yaw = -1.12 rad)!
    const stanceYaw = THREE.MathUtils.lerp(-1.12, -0.32, pushing ? Math.sin(phys.pushPhase * Math.PI) : 0)
      + (isGrind ? phys.boardYaw * 0.55 : 0);

    // Shift pelvis slightly in local character space + drop height
    if (B.Hips) {
      const localDrop = totalDrop / this.modelScale;
      B.Hips.position.y = this.hipsRestLocalY - localDrop;
      const swayX = (isGrind ? phys.grindBalance * 0.08 : isManual ? phys.manualBalance * 0.06 : phys.carveLean * 0.06);
      const leanPitch = 0.14 + phys.crouchAmt * 0.24 + phys.landCompress * 0.18 + phys.grabAmt * 0.32;
      const leanRoll = -phys.carveLean * 0.14 + (isGrind ? -phys.grindBalance * 0.18 : 0);
      addLocalBoneEuler(B.Hips, leanPitch, stanceYaw, leanRoll + swayX * 0.5);
    }

    // Counter-rotate Spine & Shoulders slightly toward travel direction (+Z) for natural athletic flow
    const spineTwist = -stanceYaw * 0.36;
    const spineBend = 0.06 + phys.crouchAmt * 0.12 + phys.grabAmt * 0.18;
    addLocalBoneEuler(B.Spine, spineBend * 0.4, spineTwist * 0.35, 0);
    addLocalBoneEuler(B.Spine1, spineBend * 0.35, spineTwist * 0.35, 0);
    addLocalBoneEuler(B.Spine2, spineBend * 0.25, spineTwist * 0.30, 0);

    // Keep Helmet / Head looking straight ahead down the line!
    const headLookYaw = -stanceYaw * 0.62 - phys.carveLean * 0.18;
    const headPitch = -0.10 - phys.crouchAmt * 0.14 - phys.grabAmt * 0.18;
    addLocalBoneEuler(B.Neck, headPitch * 0.4, headLookYaw * 0.45, 0);
    addLocalBoneEuler(B.Head, headPitch * 0.6, headLookYaw * 0.55, 0);

    this.root.updateMatrixWorld(true);

    // 5. Compute exact world targets for FRONT FOOT (Left) and BACK FOOT (Right) on the board!
    const boardTopY = 0.098;
    const frontLocal = new THREE.Vector3(0.02, boardTopY, 0.20);
    const backLocal = new THREE.Vector3(-0.02, boardTopY, -0.25);

    if (pushing) {
      // Authentic Skate 3 push stroke: back foot (Right, -X side) swings off board, strikes concrete, pushes back!
      const p = phys.pushPhase;
      const swingZ = Math.sin(p * Math.PI * 2.0) * 0.32 - 0.12;
      const groundTouch = Math.sin(Math.min(1, Math.max(0, (p - 0.15) / 0.60)) * Math.PI);
      backLocal.set(
        -0.24 * Math.sin(p * Math.PI),
        THREE.MathUtils.lerp(boardTopY + 0.05, 0.01, groundTouch),
        swingZ
      );
    } else if (isAir) {
      // Stylish Skate 3 Ollie / Flip leg tuck & flick!
      const t = Math.min(1, phys.trickTimer / Math.max(0.25, phys.trickDuration));
      const tuck = Math.sin(Math.min(1, phys.airTime / 0.52) * Math.PI);
      const flickWave = !phys.trickCaught && Math.abs(phys.targetRoll) > 0.5
        ? Math.sin(Math.min(1, t * 1.6) * Math.PI) * Math.sign(phys.targetRoll)
        : 0;
      frontLocal.set(
        -0.04 + flickWave * 0.16,
        boardTopY + 0.22 + tuck * 0.22,
        0.22 + Math.abs(flickWave) * 0.14
      );
      backLocal.set(
        0.04,
        boardTopY + (t < 0.22 ? 0.02 : 0.20 + tuck * 0.20),
        -0.26 - (t < 0.22 ? 0.06 : 0)
      );
    } else if (isManual) {
      const dir = phys.manualType === 'MANUAL' ? 1 : -1;
      frontLocal.y += dir * 0.055;
      backLocal.y -= dir * 0.045;
    }

    // Transform board-local foot targets into world space (using boardPivot on ground/grind/manual, slopeGroup in air)
    const footFrame = isAir ? this.slopeGroup : this.boardPivot;
    const frontWorld = frontLocal.clone().applyMatrix4(footFrame.matrixWorld);
    const backWorld = backLocal.clone().applyMatrix4(footFrame.matrixWorld);

    // Knee forward pole vector (points perpendicular-outward from sideways stance so knees never fold backward!)
    const kneePole = new THREE.Vector3(Math.sin(stanceYaw) * 0.85, 0.12, Math.cos(stanceYaw) * 0.55)
      .applyQuaternion(this.slopeGroup.quaternion)
      .normalize();

    this._solveLegIK(B.LeftUpLeg, B.LeftLeg, B.LeftFoot, B.LeftToeBase, frontWorld, kneePole, stanceYaw, false);
    this._solveLegIK(B.RightUpLeg, B.RightLeg, B.RightFoot, B.RightToeBase, backWorld, kneePole, stanceYaw, pushing);

    // 6. Analytical 2-Bone Arm IK (athletic counterbalance, pushing swing, grind balance, AND board grabs!)
    const balance = isGrind ? phys.grindBalance : (isManual ? phys.manualBalance : phys.carveLean * 0.45);
    const spread = (isAir ? 0.52 : isGrind ? 0.62 : isManual ? 0.50 : 0.34) + phys.crouchAmt * 0.10;
    const armY = 0.96 - totalDrop + (isAir ? 0.22 : isGrind ? 0.14 : 0) + Math.sin(tNow * 3.2) * 0.018;

    // Front arm (Left = +X/+Z) & Back arm (Right = -X/-Z) in slopeGroup local space
    const leftHandLocal = new THREE.Vector3(
      0.22 + spread * 0.38,
      armY + balance * 0.16,
      0.34 + (pushing ? -Math.sin(phys.pushPhase * Math.PI * 2) * 0.22 : 0.08)
    );
    const rightHandLocal = new THREE.Vector3(
      -0.24 - spread * 0.38,
      armY - balance * 0.16,
      -0.30 + (pushing ? Math.sin(phys.pushPhase * Math.PI * 2) * 0.24 : -0.06)
    );

    // Actual Hand-to-Board IK during Grabs!
    if (phys.grabAmt > 0.02) {
      const grabEdge = new THREE.Vector3(phys.grabType === 'INDY GRAB' ? -0.11 : 0.11, boardTopY + 0.06, 0.02)
        .applyMatrix4(this.boardPivot.matrixWorld);
      const grabInSlope = this.slopeGroup.worldToLocal(grabEdge.clone());
      if (phys.grabType === 'INDY GRAB') {
        rightHandLocal.lerp(grabInSlope, phys.grabAmt);
        leftHandLocal.y += phys.grabAmt * 0.28;
      } else {
        leftHandLocal.lerp(grabInSlope, phys.grabAmt);
        rightHandLocal.y += phys.grabAmt * 0.28;
      }
    }

    const lHandW = leftHandLocal.applyMatrix4(this.slopeGroup.matrixWorld);
    const rHandW = rightHandLocal.applyMatrix4(this.slopeGroup.matrixWorld);
    const elbowPoleL = new THREE.Vector3(0.75, -0.35, -0.45).applyQuaternion(this.slopeGroup.quaternion).normalize();
    const elbowPoleR = new THREE.Vector3(-0.75, -0.35, -0.45).applyQuaternion(this.slopeGroup.quaternion).normalize();

    this._solveArmIK(B.LeftArm, B.LeftForeArm, B.LeftHand, lHandW, elbowPoleL);
    this._solveArmIK(B.RightArm, B.RightForeArm, B.RightHand, rHandW, elbowPoleR);
  }

  _updateBmxPose(dt, phys) {
    // Reset all skeleton bones to exact bind-pose rest quaternions
    for (const [bone, q] of this.restQuats) {
      bone.quaternion.copy(q);
    }
    const B = this.bones;
    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const pedaling = phys.pushPhase > 0.001;

    const td = phys.bmxTurndown || 0;
    const sup = phys.bmxSuperman || 0;
    const nh = phys.bmxNoHander || 0;
    const tb = phys.bmxToboggan || 0;
    const nf = phys.bmxNoFooter || 0;
    const tuck = phys.tuckAmt || 0;
    const hopT = isAir && !phys.trickCaught ? (phys.bmxHopPhase || 0) : 0;

    // ---- Physics-Based Spring-Damper Body Looseness! ----
    // Inject landing impact & transition G-force compression into the body springs!
    const hdt = Math.min(dt, 0.04);
    if (phys.landImpulse > 0.2) {
      this.sprHipVy -= phys.landImpulse * 0.42;
      this.sprPitchV += phys.landImpulse * 0.65;
      this.sprHeadPitchV += phys.landImpulse * 0.95;
    }
    // Transition G-force compression when pumping up a curved ramp
    const dvY = (phys.vel.y - this.prevVelY) / Math.max(hdt, 0.008);
    this.prevVelY = phys.vel.y;
    const gCompress = phys.state === 'GROUND' && phys.groundNormal.y < 0.92 ? THREE.MathUtils.clamp(-dvY * 0.004, -0.04, 0.09) : 0;

    // Integrate damped harmonic springs (loose athletic suspension feel!)
    const hipForce = (-gCompress - this.sprHipY) * 62.0 - this.sprHipVy * 9.8;
    this.sprHipVy += hipForce * hdt;
    this.sprHipY = THREE.MathUtils.clamp(this.sprHipY + this.sprHipVy * hdt, -0.26, 0.14);

    const pitchForce = (0 - this.sprPitch) * 48.0 - this.sprPitchV * 8.5;
    this.sprPitchV += pitchForce * hdt;
    this.sprPitch = THREE.MathUtils.clamp(this.sprPitch + this.sprPitchV * hdt, -0.32, 0.48);

    const targetBodyRoll = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? (phys.rollAngle || 0) : 0;
    const rollForce = (targetBodyRoll - this.sprRoll) * 42.0 - this.sprRollV * 8.2;
    this.sprRollV += rollForce * hdt;
    this.sprRoll = THREE.MathUtils.clamp(this.sprRoll + this.sprRollV * hdt, -0.58, 0.58);

    const headForce = (0 - this.sprHeadPitch) * 54.0 - this.sprHeadPitchV * 7.8;
    this.sprHeadPitchV += headForce * hdt;
    this.sprHeadPitch = THREE.MathUtils.clamp(this.sprHeadPitch + this.sprHeadPitchV * hdt, -0.35, 0.45);

    const hopPullBack = isAir && !phys.bmxIsNollie && hopT > 0
      ? (hopT < 0.40 ? Math.sin((hopT / 0.40) * Math.PI) * -0.14 : Math.sin(((hopT - 0.40) / 0.60) * Math.PI) * 0.06)
      : (isAir && phys.bmxIsNollie && hopT > 0 ? Math.sin(hopT * Math.PI) * 0.12 : 0);
    const hopTuckLift = isAir && hopT > 0.18 ? Math.sin(Math.min(1, (hopT - 0.18) / 0.72) * Math.PI) * 0.08 : 0;

    const manualBack = isManual ? (phys.manualType === 'MANUAL' ? -0.16 : 0.15) : 0;
    const preloadFwd = phys.crouchAmt * 0.06;
    const airLift = isAir ? Math.sin(Math.min(1, phys.airTime / 0.55) * Math.PI) * 0.05 + hopTuckLift : 0;
    this.charPivot.position.set(
      isAir ? phys.bmxTabletop * -0.10 + td * 0.10 : 0,
      0.20 + airLift + sup * 0.24,
      -0.06 + manualBack + preloadFwd + hopPullBack - sup * 0.42
    );
    this.charPivot.rotation.order = 'YXZ';
    this.charPivot.rotation.set(
      -(phys.bmxFlipPitch || 0) - phys.boardPitch * 0.38 + sup * 0.72 - td * 0.24,
      (isGrind ? phys.boardYaw * 0.75 : 0) - td * 0.42,
      this.sprRoll + (isAir ? phys.bmxTabletop * 0.36 - td * 0.22 : 0)
    );

    // Athletic forward-facing BMX street attack stance + spring-damper landing absorption + 110cm Tuck squat!
    const pedalBob = pedaling ? Math.sin(phys.pushPhase * Math.PI * 2) * 0.05 : 0;
    const hopKneeTuck = (isAir && hopT > 0.22 ? Math.sin(Math.min(1, (hopT - 0.22) / 0.70) * Math.PI) * 0.12 : 0) + tuck * 0.22;
    const squat = Math.max(0.04, 0.14 + phys.crouchAmt * 0.22 - this.sprHipY + hopKneeTuck + pedalBob + (isGrind ? 0.08 : 0) - sup * 0.14 - nh * 0.08);
    if (B.Hips) {
      B.Hips.position.y = this.hipsRestLocalY - squat / this.modelScale;
      const hipPitch = 0.36 + phys.crouchAmt * 0.18 + this.sprPitch - (isManual ? 0.16 : 0) - nh * 0.30 + sup * 0.42 + tuck * 0.16;
      const hipRoll = (isGrind ? -phys.grindBalance * 0.14 : 0) - this.sprRoll * 0.15;
      addLocalBoneEuler(B.Hips, hipPitch, td * 0.55, hipRoll);
    }

    // Loose spring-damped spine & head looking down the line (looks slightly back over shoulder in Fakie!)
    const fakieLook = phys.isFakie ? 0.42 : 0;
    addLocalBoneEuler(B.Spine, 0.12 + this.sprPitch * 0.35 - nh * 0.12, -td * 0.22 + fakieLook * 0.25, 0);
    addLocalBoneEuler(B.Spine1, 0.10 + this.sprPitch * 0.25 - nh * 0.10, -td * 0.18 + fakieLook * 0.25, 0);
    addLocalBoneEuler(B.Spine2, 0.08 - nh * 0.08, -td * 0.15 + fakieLook * 0.2, 0);
    addLocalBoneEuler(B.Neck, -0.26 + this.sprHeadPitch * 0.4 + nh * 0.16, -phys.carveLean * 0.12 + fakieLook * 0.45, 0);
    addLocalBoneEuler(B.Head, -0.30 + this.sprHeadPitch * 0.6 + nh * 0.18, -phys.carveLean * 0.15 + fakieLook * 0.55, 0);

    this.root.updateMatrixWorld(true);

    // 1. Exact Pedal IK for both boots:
    //    - Tailwhip CW/CCW: kicking foot visibly shoves frame sideways, knees tuck over top tube, stomp back on catch!
    //    - Barspin & No Hander: knees pinch cleanly inward onto the seat!
    const lPedW = new THREE.Vector3();
    const rPedW = new THREE.Vector3();
    this.bmx.leftPedalAnchor.getWorldPosition(lPedW);
    this.bmx.rightPedalAnchor.getWorldPosition(rPedW);

    const whipActive = Math.abs(phys.bmxTailwhip) > 0.12 && !phys.trickCaught;
    if (whipActive) {
      const t = Math.min(1, phys.trickTimer / Math.max(0.25, phys.trickDuration));
      const cw = phys.bmxTargetTailwhip < 0; // true = CW (L1+L2+RS Left -> left foot kicks!)
      const lift = Math.sin(t * Math.PI);
      const kickPulse = t < 0.28 ? Math.sin((t / 0.28) * Math.PI) : 0;
      const kickSide = cw ? -0.16 : 0.16;
      const lHover = new THREE.Vector3(
        0.18 + (cw ? kickSide * kickPulse : 0),
        0.54 + lift * 0.18,
        -0.04 - lift * 0.08
      ).applyMatrix4(this.slopeGroup.matrixWorld);
      const rHover = new THREE.Vector3(
        -0.18 + (!cw ? kickSide * kickPulse : 0),
        0.52 + lift * 0.16,
        -0.12 - lift * 0.06
      ).applyMatrix4(this.slopeGroup.matrixWorld);
      const blend = Math.min(1, lift * 1.65);
      lPedW.lerp(lHover, blend);
      rPedW.lerp(rHover, blend);
    }
    if (sup > 0.02) {
      const lSup = new THREE.Vector3(0.16, 1.05, -1.18).applyMatrix4(this.slopeGroup.matrixWorld);
      const rSup = new THREE.Vector3(-0.16, 1.02, -1.18).applyMatrix4(this.slopeGroup.matrixWorld);
      lPedW.lerp(lSup, sup);
      rPedW.lerp(rSup, sup);
    } else if (nf > 0.02) {
      const lNf = new THREE.Vector3(0.58, 0.48, 0.12).applyMatrix4(this.slopeGroup.matrixWorld);
      const rNf = new THREE.Vector3(-0.58, 0.48, -0.08).applyMatrix4(this.slopeGroup.matrixWorld);
      lPedW.lerp(lNf, nf);
      rPedW.lerp(rNf, nf);
    }

    const barSpinActive = Math.abs(phys.bmxBarSpin) > 0.12 && !phys.trickCaught;
    const pinchSeat = (barSpinActive ? 0.5 : 0) + nh * 0.65;
    const kneePoleL = new THREE.Vector3(td * 0.45 - pinchSeat * 0.35, 0.20, 1.0).applyQuaternion(this.slopeGroup.quaternion).normalize();
    const kneePoleR = new THREE.Vector3(td * 0.45 + pinchSeat * 0.35, 0.20, 1.0).applyQuaternion(this.slopeGroup.quaternion).normalize();
    this._solveLegIK(B.LeftUpLeg, B.LeftLeg, B.LeftFoot, B.LeftToeBase, lPedW, kneePoleL, 0, true);
    this._solveLegIK(B.RightUpLeg, B.RightLeg, B.RightFoot, B.RightToeBase, rPedW, kneePoleR, 0, true);

    // 2. Exact Handlebar Grip IK for both hands:
    //    - Barspin CW (R1 + RS Back): Right hand throws (0..0.28), Left hand hovers & catches (0.72..1.0)!
    //    - Barspin CCW (L1 + RS Back): Left hand throws (0..0.28), Right hand hovers & catches (0.72..1.0)!
    //    - No Hander (L1 + R1 + RS Up): Both arms sweep wide & back!
    //    - Toboggan: Right hand grabs Odyssey Aitken seat!
    const lGripW = new THREE.Vector3();
    const rGripW = new THREE.Vector3();
    this.bmx.leftGripAnchor.getWorldPosition(lGripW);
    this.bmx.rightGripAnchor.getWorldPosition(rGripW);

    if (barSpinActive) {
      const t = Math.min(1, phys.trickTimer / Math.max(0.2, phys.trickDuration));
      const cw = phys.bmxTargetBarSpin < 0; // true = CW (right hand throws!)
      // Throw hand releases slightly later (t > 0.22) and catches last; catch hand releases immediately and catches early (t > 0.72)!
      const throwRel = t < 0.18 ? 0 : Math.sin(Math.min(1, (t - 0.18) / 0.78) * Math.PI);
      const catchRel = Math.sin(Math.min(1, t / 0.80) * Math.PI);
      const lRel = cw ? catchRel : throwRel;
      const rRel = cw ? throwRel : catchRel;

      const lHover = new THREE.Vector3(0.36, 1.06 + lRel * 0.08, 0.34).applyMatrix4(this.slopeGroup.matrixWorld);
      const rHover = new THREE.Vector3(-0.36, 1.06 + rRel * 0.08, 0.34).applyMatrix4(this.slopeGroup.matrixWorld);
      lGripW.lerp(lHover, Math.min(1, lRel * 1.6));
      rGripW.lerp(rHover, Math.min(1, rRel * 1.6));
    }
    if (nh > 0.02) {
      // No Hander: arms swept wide & backward with athletic posture while knees pinch seat!
      const lWide = new THREE.Vector3(0.78, 1.32, -0.22).applyMatrix4(this.slopeGroup.matrixWorld);
      const rWide = new THREE.Vector3(-0.78, 1.32, -0.22).applyMatrix4(this.slopeGroup.matrixWorld);
      lGripW.lerp(lWide, nh);
      rGripW.lerp(rWide, nh);
    } else if (tb > 0.02) {
      const seatW = new THREE.Vector3();
      this.bmx.seatHolder.getWorldPosition(seatW);
      rGripW.lerp(seatW, tb);
    }

    // Outward-downward elbow poles (+X for left arm, -X for right arm) so shoulders & arms never twist inward!
    const elbowPoleL = new THREE.Vector3(0.85, -0.42, -0.35).applyQuaternion(this.slopeGroup.quaternion).normalize();
    const elbowPoleR = new THREE.Vector3(-0.85, -0.42, -0.35).applyQuaternion(this.slopeGroup.quaternion).normalize();
    this._solveArmIK(B.LeftArm, B.LeftForeArm, B.LeftHand, lGripW, elbowPoleL);
    this._solveArmIK(B.RightArm, B.RightForeArm, B.RightHand, rGripW, elbowPoleR);

    // Curl Clone Trooper fingers around handlebar grips when holding the bars!
    const gripCurl = (barSpinActive || nh > 0.3) ? 0.15 : 0.85;
    for (const side of ['Left', 'Right']) {
      for (const f of ['Index', 'Middle', 'Ring', 'Pinky']) {
        addLocalBoneEuler(B[`${side}Hand${f}1`], 0, 0, (side === 'Left' ? 1 : -1) * gripCurl * 0.65);
        addLocalBoneEuler(B[`${side}Hand${f}2`], 0, 0, (side === 'Left' ? 1 : -1) * gripCurl * 0.75);
      }
    }
  }

  _solveLegIK(upLeg, leg, foot, toe, targetWorld, poleWorld, stanceYaw, isPushingFoot) {
    if (!upLeg || !leg || !foot) return;
    const hipW = new THREE.Vector3();
    upLeg.getWorldPosition(hipW);
    const kneeW = new THREE.Vector3();
    solveTwoBoneMid(hipW, targetWorld, this.legL1, this.legL2, poleWorld, kneeW);

    aimBoneWorldDir(upLeg, leg, new THREE.Vector3().subVectors(kneeW, hipW), 1.0);
    leg.getWorldPosition(kneeW);
    aimBoneWorldDir(leg, foot, new THREE.Vector3().subVectors(targetWorld, kneeW), 1.0);

    // Keep boot sole planted flat along the skateboard deck (or forward along +Z during push stroke)
    if (toe) {
      const footDirLocal = isPushingFoot
        ? new THREE.Vector3(0, -0.08, 1)
        : new THREE.Vector3(Math.sin(stanceYaw), -0.06, Math.cos(stanceYaw) * 0.45);
      const footDirWorld = footDirLocal.applyQuaternion(this.slopeGroup.quaternion).normalize();
      aimBoneWorldDir(foot, toe, footDirWorld, 0.85);
    }
  }

  _solveArmIK(arm, foreArm, hand, targetWorld, poleWorld) {
    if (!arm || !foreArm || !hand) return;
    const shW = new THREE.Vector3();
    arm.getWorldPosition(shW);
    const elbowW = new THREE.Vector3();
    solveTwoBoneMid(shW, targetWorld, this.armL1, this.armL2, poleWorld, elbowW);

    aimBoneWorldDir(arm, foreArm, new THREE.Vector3().subVectors(elbowW, shW), 1.0);
    foreArm.getWorldPosition(elbowW);
    aimBoneWorldDir(foreArm, hand, new THREE.Vector3().subVectors(targetWorld, elbowW), 1.0);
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
