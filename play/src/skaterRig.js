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

// Zero-GC scratch vectors & quaternions for 120-240Hz IK & pose solving
const _skTgtFront = new THREE.Vector3();
const _skTgtBack = new THREE.Vector3();
const _skFootLW = new THREE.Vector3();
const _skFootRW = new THREE.Vector3();
const _skKneePoleL = new THREE.Vector3();
const _skKneePoleR = new THREE.Vector3();
const _skShLW = new THREE.Vector3();
const _skShRW = new THREE.Vector3();
const _skHandL = new THREE.Vector3();
const _skHandR = new THREE.Vector3();
const _skHandLW = new THREE.Vector3();
const _skHandRW = new THREE.Vector3();
const _skElbowL = new THREE.Vector3();
const _skElbowR = new THREE.Vector3();
const _skGrabW = new THREE.Vector3();
const _skBoardQ = new THREE.Quaternion();
const _skBikeQ = new THREE.Quaternion();
const _skPedLW = new THREE.Vector3();
const _skPedRW = new THREE.Vector3();
const _skGripLW = new THREE.Vector3();
const _skGripRW = new THREE.Vector3();
const _skGripLCW = new THREE.Vector3();
const _skGripRCW = new THREE.Vector3();
const _skGripDirL = new THREE.Vector3();
const _skGripDirR = new THREE.Vector3();
const _skHipW = new THREE.Vector3();
const _skMidW = new THREE.Vector3();
const _skFootDir = new THREE.Vector3();
const _skFootUp = new THREE.Vector3();
const _skPalmDown = new THREE.Vector3();
const _skTmp1 = new THREE.Vector3();
const _skTmp2 = new THREE.Vector3();
const _skTmp3 = new THREE.Vector3();
const _skBarCW = new THREE.Vector3();
const _skBarCLoc = new THREE.Vector3();
const _skStableQ = new THREE.Quaternion();
const _skWhipInvQ = new THREE.Quaternion();
const _skWhipOriginW = new THREE.Vector3();
const _skMatInv = new THREE.Matrix4();
const _zAxis = new THREE.Vector3(0, 0, 1);
const _deltaRoot = new THREE.Vector3();

const FINGER_NAMES = ['Index', 'Middle', 'Ring', 'Pinky'];
const FINGER_SEGS = [['1', 0.85], ['2', 1.05], ['3', 0.72]];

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

function updateBoneOnly(bone) {
  if (!bone) return;
  bone.updateMatrix();
  if (bone.parent) {
    bone.matrixWorld.multiplyMatrices(bone.parent.matrixWorld, bone.matrix);
  } else {
    bone.matrixWorld.copy(bone.matrix);
  }
}

function updateTwoBoneChain(b0, b1, b2) {
  updateBoneOnly(b0);
  if (b1) updateBoneOnly(b1);
  if (b2) updateBoneOnly(b2);
}

function applyWorldDeltaToBone(bone, qWorldDelta, child1 = null, child2 = null) {
  if (!bone || !bone.parent) return;
  bone.parent.getWorldQuaternion(_qParent);
  _qParentInv.copy(_qParent).invert();
  _qDelta.copy(_qParentInv).multiply(qWorldDelta).multiply(_qParent);
  bone.quaternion.premultiply(_qDelta);
  // Targeted 2-3 bone matrix update instead of traversing 30+ finger descendants recursively!
  updateTwoBoneChain(bone, child1, child2);
}

function aimBoneWithTwist(bone, child, worldDir, localPoleAxis, worldPoleDir, weight = 1.0, grandChild = null) {
  if (!bone || !child || !bone.parent) return;
  bone.getWorldPosition(_vA);
  child.getWorldPosition(_vB);
  _vFrom.subVectors(_vB, _vA);
  if (_vFrom.lengthSq() < 1e-10 || worldDir.lengthSq() < 1e-10) return;

  _vTo.copy(worldDir).normalize();
  _qRot.setFromUnitVectors(_vFrom.normalize(), _vTo);
  if (weight < 1.0) _qRot.slerp(_qId, 1.0 - weight);
  applyWorldDeltaToBone(bone, _qRot, child, grandChild);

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
        applyWorldDeltaToBone(bone, _qTwist, child, grandChild);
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

    // 20" Street BMX / MTB / Fixie Rig
    this.bmx = new BmxBikeRig();
    this.bmx.root.visible = true;
    this.slopeGroup.add(this.bmx.root);
    this.mode = 'BMX';
    this.boardPivot.visible = false;

    // Skateboard articulated wheel, truck & customizable part references
    this.skateWheels = [];
    this.skateTrucks = [];
    this.skateWheelAngle = 0;
    this.skateDeckMat = null;
    this.skateGripMat = null;
    this.skatePlyMat = null;
    this.skateTruckMat = null;
    this.skateWheelMat = null;
    this._skateBoardParts = null;
    this._lastSkateCfg = '';
    this._deckTexCanvas = null;
    this._deckTex = null;
    this._gripTexCanvas = null;
    this._gripTex = null;

    // Character pivot (supports multiple switchable 66-bone rigs + real-time T-Shirt cloth physics!)
    this.charPivot = new THREE.Group();
    this.charPivot.visible = true;
    this.riderVisiblePref = true;
    this.slopeGroup.add(this.charPivot);
    this.characters = {};
    this.activeCharId = 'street';
    this.targetHeight = 1.70;
    this.heightScale = 1.70 / 1.78;
    this.activeCloth = null;
    this._clothState = {
      back: 0, backV: 0,
      side: 0, sideV: 0,
      lift: 0, liftV: 0,
      twist: 0, twistV: 0,
      phase: 0,
    };
    this.activeHair = null;
    this._hairState = {
      back: 0, backV: 0,
      side: 0, sideV: 0,
      lift: 0, liftV: 0,
      twist: 0, twistV: 0,
      phase: 0,
    };
    this.modelRoot = null;
    this.bones = {};
    this.restQuats = new Map();
    this._restBones = [];
    this._restQuatsArr = [];
    this.limbBones = { Left: null, Right: null };
    this.localPoleAxes = {};
    this.fingerCurlAxes = {};
    this._prevRootPos = new THREE.Vector3();
    this._hasPrevRootPos = false;
    this.hipsRestLocalY = 0;
    this.restHipWorldY = 0.895;
    this.ankleToSole = 0.078;
    this.restFootSlopeY = -0.63;
    this.modelScale = 1;
    this.legL1 = 0.39;
    this.legL2 = 0.39;
    this.armL1 = 0.27;
    this.armL2 = 0.25;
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
    this.sprHipZ = 0;
    this.sprHipZv = 0;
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
      barEnv: 0,
      kneePoleL: new THREE.Vector3(0.14, 0.22, 1.0),
      kneePoleR: new THREE.Vector3(-0.14, 0.22, 1.0),
      elbowPoleL: new THREE.Vector3(0.88, -0.32, -0.44),
      elbowPoleR: new THREE.Vector3(-0.88, -0.32, -0.44),
    };

    // Grind spark & tire dust particle pools (contact-point accurate + scale fade!)
    this.sparks = [];
    this.sparkGroup = new THREE.Group();
    this.root.add(this.sparkGroup);
    const sGeo = new THREE.BoxGeometry(0.022, 0.022, 0.095);
    const sMat = new THREE.MeshBasicMaterial({ color: 0xffd260 });
    for (let i = 0; i < 20; i++) {
      const m = new THREE.Mesh(sGeo, sMat);
      m.visible = false;
      this.sparkGroup.add(m);
      this.sparks.push({ mesh: m, vel: new THREE.Vector3(), life: 0, maxLife: 0.25 });
    }
    this.dust = [];
    const dGeo = new THREE.IcosahedronGeometry(0.055, 0);
    const dMat = new THREE.MeshBasicMaterial({ color: 0xc8c2b4, transparent: true, opacity: 0.42, depthWrite: false });
    for (let i = 0; i < 14; i++) {
      const m = new THREE.Mesh(dGeo, dMat);
      m.visible = false;
      this.sparkGroup.add(m);
      this.dust.push({ mesh: m, vel: new THREE.Vector3(), life: 0, maxLife: 0.45 });
    }
    this._animTime = 0;
  }

  applySettings(settings) {
    if (!settings) return;
    this.bmx.applySettings(settings);
    this._applySkateCustomization(settings);
    if (settings.riderChar && this.characters[settings.riderChar] && this.activeCharId !== settings.riderChar) {
      this.setCharacterId(settings.riderChar);
    }
    for (const cid of ['street', 'female']) {
      const ch = this.characters[cid];
      if (!ch || !ch.outfitMats) continue;
      const om = ch.outfitMats;
      if (settings.riderShirtColor && om.shirt) om.shirt.color.set(settings.riderShirtColor);
      if (settings.riderJeansColor && om.jeans) om.jeans.color.set(settings.riderJeansColor);
      if (settings.riderShoeColor && om.shoes) om.shoes.color.set(settings.riderShoeColor);
      if (settings.riderCapColor && om.cap) om.cap.color.set(settings.riderCapColor);
      if (settings.riderHairColor && om.hair) om.hair.color.set(settings.riderHairColor);
    }
  }

  _buildCustomSkateboard() {
    // Clear previous board geometry if rebuilt
    while (this.boardPivot.children.length > 0) {
      this.boardPivot.remove(this.boardPivot.children[0]);
    }
    this.skateWheels = [];
    this.skateTrucks = [];

    if (!this._deckTexCanvas) {
      this._deckTexCanvas = document.createElement('canvas');
      this._deckTexCanvas.width = 512;
      this._deckTexCanvas.height = 1024;
      this._deckTex = new THREE.CanvasTexture(this._deckTexCanvas);
      this._deckTex.colorSpace = THREE.SRGBColorSpace;
    }
    if (!this._gripTexCanvas) {
      this._gripTexCanvas = document.createElement('canvas');
      this._gripTexCanvas.width = 256;
      this._gripTexCanvas.height = 512;
      this._gripTex = new THREE.CanvasTexture(this._gripTexCanvas);
      this._gripTex.colorSpace = THREE.SRGBColorSpace;
    }

    this.skateDeckMat = new THREE.MeshStandardMaterial({
      map: this._deckTex,
      roughness: 0.42,
      metalness: 0.05,
    });
    this.skateGripMat = new THREE.MeshStandardMaterial({
      map: this._gripTex,
      roughness: 0.96,
      metalness: 0.02,
      transparent: true,
      opacity: 1.0,
    });
    this.skatePlyMat = new THREE.MeshStandardMaterial({
      color: 0xd9b37c,
      roughness: 0.72,
      metalness: 0.02,
    });
    this.skateTruckMat = new THREE.MeshStandardMaterial({
      color: 0xcfd6de,
      metalness: 0.86,
      roughness: 0.22,
      envMapIntensity: 1.35,
    });
    this.skateWheelMat = new THREE.MeshStandardMaterial({
      color: 0xf0ead8,
      roughness: 0.44,
      metalness: 0.02,
    });
    const bushingMat = new THREE.MeshStandardMaterial({ color: 0x22262f, roughness: 0.75 });
    const bearingMat = new THREE.MeshStandardMaterial({ color: 0xc82820, metalness: 0.65, roughness: 0.28 });

    const boardGroup = new THREE.Group();
    this.boardPivot.add(boardGroup);
    this.boardMesh = boardGroup;

    // Build contoured deck geometry (top griptape mesh, bottom graphic mesh, 7-ply rail edge mesh)
    const deckGroup = new THREE.Group();
    boardGroup.add(deckGroup);

    const buildDeckGeos = (halfW, length, isCruiser) => {
      const thick = 0.011;
      const z0 = -length * 0.5;
      const lenSteps = 32;
      const widthSteps = 10;

      const deckHalfW = (s) => {
        if (isCruiser) {
          if (s < 0.14) return halfW * 0.84 * Math.sqrt(Math.max(0.02, 1 - Math.pow(1 - s / 0.14, 2)));
          if (s > 0.74) {
            const t = (1 - s) / 0.26;
            return halfW * (0.28 + 0.72 * Math.pow(Math.max(0, t), 0.55));
          }
          return halfW * (0.86 + 0.14 * Math.sin(s * Math.PI));
        }
        if (s < 0.14) return halfW * Math.sqrt(Math.max(0.01, 1 - Math.pow(1 - s / 0.14, 2)));
        if (s > 0.86) return halfW * Math.sqrt(Math.max(0.01, 1 - Math.pow(1 - (1 - s) / 0.14, 2)));
        return halfW;
      };
      const deckKickY = (s) => {
        if (s < 0.21) return 0.046 * Math.pow((0.21 - s) / 0.21, 1.65);
        if (s > 0.79) return (isCruiser ? 0.032 : 0.049) * Math.pow((s - 0.79) / 0.21, 1.65);
        return 0;
      };

      const topPos = [], topUv = [], topIdx = [];
      const botPos = [], botUv = [], botIdx = [];
      const sidePos = [], sideIdx = [];

      for (let i = 0; i <= lenSteps; i++) {
        const s = 0.002 + 0.996 * (i / lenSteps);
        const z = z0 + s * length;
        const hw = Math.max(0.003, deckHalfW(s));
        const kick = deckKickY(s);
        const concEnv = Math.sin(s * Math.PI);
        for (let j = 0; j <= widthSteps; j++) {
          const xn = -1 + 2 * (j / widthSteps);
          const x = xn * hw;
          const concave = 0.010 * xn * xn * concEnv;
          const yt = kick + concave + thick * 0.5;
          const yb = kick + concave - thick * 0.5;
          const u = 0.5 + (x / (halfW * 2.05));
          topPos.push(x, yt, z);
          topUv.push(u, s);
          botPos.push(x, yb, z);
          botUv.push(u, s);
        }
      }
      const stride = widthSteps + 1;
      for (let i = 0; i < lenSteps; i++) {
        for (let j = 0; j < widthSteps; j++) {
          const a = i * stride + j;
          const b = a + 1;
          const c = (i + 1) * stride + j + 1;
          const d = (i + 1) * stride + j;
          // Top face (+Y)
          topIdx.push(a, d, c, a, c, b);
          // Bottom face (-Y)
          botIdx.push(a, b, c, a, c, d);
        }
      }
      // Side ply edges (left & right rails)
      const addSideStrip = (jCol, flip) => {
        const base = sidePos.length / 3;
        for (let i = 0; i <= lenSteps; i++) {
          const k = (i * stride + jCol) * 3;
          sidePos.push(topPos[k], topPos[k + 1], topPos[k + 2]);
          sidePos.push(botPos[k], botPos[k + 1], botPos[k + 2]);
        }
        for (let i = 0; i < lenSteps; i++) {
          const t0 = base + i * 2;
          const b0 = t0 + 1;
          const t1 = t0 + 2;
          const b1 = t0 + 3;
          if (flip) sideIdx.push(t0, b0, b1, t0, b1, t1);
          else sideIdx.push(t0, t1, b1, t0, b1, b0);
        }
      };
      addSideStrip(0, true);
      addSideStrip(widthSteps, false);

      const mkGeo = (pos, uv, idx) => {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        if (uv) g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
        g.setIndex(idx);
        g.computeVertexNormals();
        return g;
      };
      return {
        topGeo: mkGeo(topPos, topUv, topIdx),
        botGeo: mkGeo(botPos, botUv, botIdx),
        sideGeo: mkGeo(sidePos, null, sideIdx),
      };
    };

    const shapeSpecs = {
      '825':     { halfW: 0.1048, length: 0.808, cruiser: false },
      '800':     { halfW: 0.1005, length: 0.798, cruiser: false },
      '850':     { halfW: 0.1105, length: 0.822, cruiser: false },
      'cruiser': { halfW: 0.1160, length: 0.785, cruiser: true },
    };
    const deckShapes = {};
    for (const [key, sp] of Object.entries(shapeSpecs)) {
      const g = new THREE.Group();
      const geos = buildDeckGeos(sp.halfW, sp.length, sp.cruiser);
      const topMesh = new THREE.Mesh(geos.topGeo, this.skateGripMat);
      const botMesh = new THREE.Mesh(geos.botGeo, this.skateDeckMat);
      const sideMesh = new THREE.Mesh(geos.sideGeo, this.skatePlyMat);
      topMesh.castShadow = true; topMesh.receiveShadow = true;
      botMesh.castShadow = true; botMesh.receiveShadow = true;
      sideMesh.castShadow = true;
      g.add(topMesh, botMesh, sideMesh);
      g.visible = key === '825';
      deckGroup.add(g);
      deckShapes[key] = g;
    }

    // Articulated Trucks + Spinning Urethane Wheels (scaled cleanly per truck style & wheel size!)
    const truckAssemblies = [];
    const wheelMeshes = [];
    const wGeo = new THREE.CylinderGeometry(0.027, 0.027, 0.032, 20);
    wGeo.rotateZ(Math.PI * 0.5);
    const bGeo = new THREE.CylinderGeometry(0.011, 0.011, 0.0335, 12);
    bGeo.rotateZ(Math.PI * 0.5);

    for (const tz of [0.181, -0.181]) {
      const baseplate = new THREE.Mesh(new THREE.BoxGeometry(0.052, 0.010, 0.068), this.skateTruckMat);
      baseplate.position.set(0, -0.010, tz);
      baseplate.castShadow = true;
      deckGroup.add(baseplate);

      const kingpin = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.013, 0.036, 12), bushingMat);
      kingpin.position.set(0, -0.030, tz);
      deckGroup.add(kingpin);

      const truckPivot = new THREE.Group();
      truckPivot.position.set(0, -0.048, tz);
      deckGroup.add(truckPivot);

      const hanger = new THREE.Mesh(new THREE.CylinderGeometry(0.0105, 0.0105, 0.144, 14), this.skateTruckMat);
      hanger.rotation.z = Math.PI * 0.5;
      hanger.castShadow = true;
      truckPivot.add(hanger);

      const axle = new THREE.Mesh(new THREE.CylinderGeometry(0.0045, 0.0045, 0.212, 10), this.skateTruckMat);
      axle.rotation.z = Math.PI * 0.5;
      truckPivot.add(axle);

      const wheelHolders = [];
      for (const sx of [-0.084, 0.084]) {
        const wGrp = new THREE.Group();
        wGrp.position.set(sx, 0, 0);
        const wMesh = new THREE.Mesh(wGeo, this.skateWheelMat);
        wMesh.castShadow = true;
        const bMesh = new THREE.Mesh(bGeo, bearingMat);
        wGrp.add(wMesh, bMesh);
        truckPivot.add(wGrp);
        wheelHolders.push({ grp: wGrp, sign: Math.sign(sx) });
        wheelMeshes.push(wGrp);
        this.skateWheels.push({ mesh: wGrp, baseQuat: wGrp.quaternion.clone(), axis: new THREE.Vector3(1, 0, 0) });
      }
      this.skateTrucks.push({ mesh: truckPivot, baseQuat: truckPivot.quaternion.clone(), axis: new THREE.Vector3(0, 0, 1) });
      truckAssemblies.push({ baseplate, kingpin, truckPivot, hanger, axle, wheelHolders });
    }

    this._skateBoardParts = { boardGroup, deckGroup, deckShapes, truckAssemblies, wheelMeshes };
    this._paintSkateDeckTexture('#1f232c', 'stripes');
    this._paintSkateGripTexture('#18191c', 'classic');
    // Default ground lock: deckGroup y = 0.048 + 0.027 = 0.075m (wheel bottom touches y = 0.000 m!)
    deckGroup.position.y = 0.075;
  }

  _paintSkateDeckTexture(hexColor, graphicStyle) {
    if (!this._deckTexCanvas || !this._deckTex) return;
    const c = this._deckTexCanvas;
    const ctx = c.getContext('2d');
    const w = c.width;
    const h = c.height;

    // Base fill
    ctx.fillStyle = hexColor || '#1f232c';
    ctx.fillRect(0, 0, w, h);

    // Subtle maple grain overlay
    ctx.save();
    ctx.globalAlpha = graphicStyle === 'wood' ? 0.36 : 0.10;
    for (let x = 0; x < w; x += 6) {
      ctx.fillStyle = (x % 12 === 0) ? '#2b1b0e' : '#f3dcb8';
      ctx.fillRect(x, 0, 2, h);
    }
    ctx.restore();

    if (graphicStyle === 'stripes') {
      // Iconic Luuke42 diagonal racing stripes over chosen deck color
      ctx.fillStyle = 'rgba(245, 196, 0, 0.92)';
      ctx.beginPath();
      ctx.moveTo(w * 0.08, h * 0.34);
      ctx.lineTo(w * 0.92, h * 0.24);
      ctx.lineTo(w * 0.92, h * 0.38);
      ctx.lineTo(w * 0.08, h * 0.48);
      ctx.closePath();
      ctx.fill();

      ctx.fillStyle = 'rgba(224, 40, 25, 0.90)';
      ctx.beginPath();
      ctx.moveTo(w * 0.08, h * 0.52);
      ctx.lineTo(w * 0.92, h * 0.42);
      ctx.lineTo(w * 0.92, h * 0.54);
      ctx.lineTo(w * 0.08, h * 0.64);
      ctx.closePath();
      ctx.fill();

      ctx.fillStyle = 'rgba(255, 255, 255, 0.85)';
      ctx.font = 'bold 46px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('LUUKE42', w * 0.5, h * 0.75);
    } else if (graphicStyle === 'checkered') {
      const sq = 48;
      ctx.fillStyle = 'rgba(255, 255, 255, 0.28)';
      for (let y = 0; y < h; y += sq) {
        for (let x = 0; x < w; x += sq) {
          if (((x / sq) + (y / sq)) % 2 === 0) ctx.fillRect(x, y, sq, sq);
        }
      }
    } else if (graphicStyle === 'wood') {
      // Natural stained maple ply + subtle center rail pin-stripe
      ctx.fillStyle = 'rgba(255, 255, 255, 0.14)';
      ctx.fillRect(w * 0.48, h * 0.14, w * 0.04, h * 0.72);
    }
    this._deckTex.needsUpdate = true;
  }

  _paintSkateGripTexture(hexColor, gripStyle) {
    if (!this._gripTexCanvas || !this._gripTex || !this.skateGripMat) return;
    const c = this._gripTexCanvas;
    const ctx = c.getContext('2d');
    const w = c.width;
    const h = c.height;

    if (gripStyle === 'clear') {
      ctx.fillStyle = '#c9a36f';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = hexColor || '#18191c';
      ctx.globalAlpha = 0.25;
      ctx.fillRect(0, 0, w, h);
      ctx.globalAlpha = 1.0;
    } else {
      ctx.fillStyle = hexColor || '#18191c';
      ctx.fillRect(0, 0, w, h);
    }

    // Crisp sandpaper grit speckles
    for (let i = 0; i < 1800; i++) {
      const gx = (i * 73) % w;
      const gy = (i * 137) % h;
      ctx.fillStyle = (i % 3 === 0) ? 'rgba(255,255,255,0.09)' : 'rgba(0,0,0,0.16)';
      ctx.fillRect(gx, gy, 2, 2);
    }

    if (gripStyle === 'stripe') {
      ctx.fillStyle = '#d4a872';
      ctx.fillRect(0, h * 0.24, w, h * 0.032);
    }
    this._gripTex.needsUpdate = true;
  }

  _applySkateCustomization(settings) {
    if (!this._skateBoardParts || !settings) return;
    const parts = this._skateBoardParts;

    // 1. Deck shape
    const shape = settings.skateDeckShape || '825';
    for (const [k, grp] of Object.entries(parts.deckShapes)) {
      grp.visible = k === shape;
    }

    // 2. Deck graphic & color (redraw canvas only when changed!)
    const deckColor = settings.skateDeckColor || '#1f232c';
    const deckGraphic = settings.skateDeckGraphic || 'stripes';
    const gripColor = settings.skateGripColor || '#18191c';
    const gripStyle = settings.skateGripStyle || 'classic';
    const texSig = `${deckColor}|${deckGraphic}|${gripColor}|${gripStyle}`;
    if (this._lastSkateCfg !== texSig) {
      this._lastSkateCfg = texSig;
      this._paintSkateDeckTexture(deckColor, deckGraphic);
      this._paintSkateGripTexture(gripColor, gripStyle);
    }

    // 3. Truck style & color
    const truckStyle = settings.skateTruckStyle || 'standard';
    if (this.skateTruckMat && settings.skateTruckColor) {
      this.skateTruckMat.color.set(settings.skateTruckColor);
    }
    const truckWidthScale = truckStyle === 'wide' ? 1.12 : (truckStyle === 'low' ? 0.96 : 1.0);
    const truckDropY = truckStyle === 'low' ? -0.042 : -0.048;

    // 4. Wheel size & color (exact ground lock y = 0.000 m!)
    const wSize = settings.skateWheelSize || '54';
    const wScale = wSize === '52' ? (52 / 54) : (wSize === '56' ? (56 / 54) : 1.0);
    const wheelR = 0.027 * wScale;
    if (this.skateWheelMat && settings.skateWheelColor) {
      this.skateWheelMat.color.set(settings.skateWheelColor);
    }
    for (let i = 0; i < parts.truckAssemblies.length; i++) {
      const ta = parts.truckAssemblies[i];
      ta.truckPivot.position.y = truckDropY;
      ta.hanger.scale.set(1, truckWidthScale, 1); // rotated Z 90deg -> local Y is world X width!
      ta.axle.scale.set(1, truckWidthScale, 1);
      for (let j = 0; j < ta.wheelHolders.length; j++) {
        const wh = ta.wheelHolders[j];
        wh.grp.position.x = wh.sign * 0.084 * truckWidthScale;
        wh.grp.scale.set(wScale, wScale, wScale);
      }
    }
    parts.deckGroup.position.y = Math.abs(truckDropY) + wheelR;
  }

  _initShirtCloth(mesh) {
    if (!mesh || !mesh.geometry) return null;
    const geom = mesh.geometry;
    const posAttr = geom.attributes.position;
    if (!posAttr) return null;
    const count = posAttr.count;
    const basePos = new Float32Array(posAttr.array);

    // Measure shirt torso bounds dynamically (works seamlessly for 1.70 m male & 1.60 m female!)
    let yMin = Infinity, yMax = -Infinity;
    for (let i = 0; i < count; i++) {
      const y = basePos[i * 3 + 1];
      if (y < yMin) yMin = y;
      if (y > yMax) yMax = y;
    }
    const spanY = Math.max(0.25, yMax - yMin);
    const chestY = yMin + spanY * 0.64;

    // Estimate waist/hip torso half-extents near lower third of shirt
    let maxTorsoX = 0.14, maxTorsoZ = 0.10;
    let sumZ = 0, cntZ = 0;
    for (let i = 0; i < count; i++) {
      const x = basePos[i * 3];
      const y = basePos[i * 3 + 1];
      const z = basePos[i * 3 + 2];
      if (y < yMin + spanY * 0.35 && Math.abs(x) < 0.24) {
        if (Math.abs(x) > maxTorsoX) maxTorsoX = Math.abs(x);
        sumZ += z;
        cntZ++;
      }
    }
    const centerZ = cntZ > 0 ? sumZ / cntZ : 0;
    for (let i = 0; i < count; i++) {
      const x = basePos[i * 3];
      const y = basePos[i * 3 + 1];
      const z = basePos[i * 3 + 2];
      if (y < yMin + spanY * 0.35 && Math.abs(x) < 0.24) {
        const dz = Math.abs(z - centerZ);
        if (dz > maxTorsoZ) maxTorsoZ = dz;
      }
    }
    const sleeveCutX = Math.max(0.185, maxTorsoX * 1.12);
    const minRx = Math.max(0.125, maxTorsoX * 0.89);
    const minRz = Math.max(0.095, maxTorsoZ * 0.89);

    const idxList = [];
    const wList = [];
    const angList = [];
    const hList = [];
    for (let i = 0; i < count; i++) {
      const x = basePos[i * 3];
      const y = basePos[i * 3 + 1];
      const z = basePos[i * 3 + 2];
      if (y < chestY && Math.abs(x) < sleeveCutX) {
        const hNorm = THREE.MathUtils.clamp((chestY - y) / Math.max(0.12, chestY - yMin), 0, 1);
        const w = Math.pow(hNorm, 1.45);
        if (w > 0.005) {
          idxList.push(i);
          wList.push(w);
          angList.push(Math.atan2(z - centerZ, x));
          hList.push(hNorm);
        }
      }
    }
    if (idxList.length === 0) return null;
    return {
      mesh,
      geom,
      posAttr,
      basePos,
      indices: new Int32Array(idxList),
      weights: new Float32Array(wList),
      angles: new Float32Array(angList),
      heights: new Float32Array(hList),
      centerZ,
      minRx,
      minRz,
    };
  }

  _stepShirtCloth(dt, phys) {
    const cloth = this.activeCloth;
    if (!cloth || !this.charPivot.visible) return;
    const hdt = Math.min(dt, 0.04);
    const cs = this._clothState;

    const fwdX = Math.sin(phys.yaw || 0);
    const fwdZ = Math.cos(phys.yaw || 0);
    const vx = phys.vel ? phys.vel.x : 0;
    const vy = phys.vel ? phys.vel.y : 0;
    const vz = phys.vel ? phys.vel.z : 0;
    const fwdSpd = vx * fwdX + vz * fwdZ;
    const sideSpd = vx * fwdZ - vz * fwdX;
    const absSpd = Math.hypot(vx, vz);
    const isAir = phys.state === 'AIR';
    const yawRate = isAir ? (phys.airYawVel || 0) : (phys.yawRate || 0);

    const windTarget = THREE.MathUtils.clamp(
      -Math.sign(fwdSpd) * Math.min(1.0, Math.pow(Math.abs(fwdSpd) / 11.5, 1.45)) * 0.052,
      -0.060,
      0.036
    );
    const airLiftTarget = isAir
      ? THREE.MathUtils.clamp(-vy * 0.0115 + 0.018 + (phys.tuckAmt || 0) * 0.024, -0.022, 0.095)
      : THREE.MathUtils.clamp(-this.sprHipVy * 0.018, -0.026, 0.036);
    if (phys.landImpulse > 0.20) {
      // Crisp downward cloth snap on landing impact (Bunnyhop ref Frames 17-20!)
      cs.liftV -= Math.min(9.5, phys.landImpulse) * 0.135;
      cs.backV += Math.min(9.5, phys.landImpulse) * 0.035;
    }
    if (Math.abs(phys.landSpinImpulse || 0) > 0.5) {
      cs.twistV += THREE.MathUtils.clamp(phys.landSpinImpulse * 0.14, -1.2, 1.2);
    }
    if (Math.abs(phys.landLatImpulse || 0) > 0.4) {
      cs.sideV += THREE.MathUtils.clamp(phys.landLatImpulse * 0.08, -0.65, 0.65);
    }
    const sideTarget = THREE.MathUtils.clamp(
      -sideSpd * 0.0045 - (phys.carveLean || 0) * 0.022 + yawRate * 0.006,
      -0.045,
      0.045
    );
    const twistTarget = THREE.MathUtils.clamp(-yawRate * 0.032, -0.18, 0.18);

    cs.backV += ((windTarget - cs.back) * 42.0 - cs.backV * 6.4) * hdt;
    cs.back = THREE.MathUtils.clamp(cs.back + cs.backV * hdt, -0.088, 0.052);

    cs.sideV += ((sideTarget - cs.side) * 38.0 - cs.sideV * 6.0) * hdt;
    cs.side = THREE.MathUtils.clamp(cs.side + cs.sideV * hdt, -0.055, 0.055);

    cs.liftV += ((airLiftTarget - cs.lift) * 48.0 - cs.liftV * 5.4) * hdt;
    cs.lift = THREE.MathUtils.clamp(cs.lift + cs.liftV * hdt, -0.038, 0.105);

    cs.twistV += ((twistTarget - cs.twist) * 34.0 - cs.twistV * 5.2) * hdt;
    cs.twist = THREE.MathUtils.clamp(cs.twist + cs.twistV * hdt, -0.24, 0.24);

    const flutterFreq = 4.2 + absSpd * 1.65 + (isAir ? 4.2 : 0);
    cs.phase += flutterFreq * hdt;
    const flutterAmp = THREE.MathUtils.clamp(0.0022 + absSpd * 0.0014 + (isAir ? 0.0075 : 0), 0.002, 0.024);

    const arr = cloth.posAttr.array;
    const base = cloth.basePos;
    const indices = cloth.indices;
    const weights = cloth.weights;
    const angles = cloth.angles;
    const heights = cloth.heights;
    const ph = cs.phase;
    const cz = cloth.centerZ;
    const minRx = cloth.minRx;
    const minRz = cloth.minRz;

    for (let k = 0; k < indices.length; k++) {
      const vi = indices[k];
      const o = vi * 3;
      const bx = base[o];
      const by = base[o + 1];
      const bz = base[o + 2] - cz;
      const w = weights[k];
      const ang = angles[k];
      const hn = heights[k];

      const ripple = (
        Math.sin(ph - hn * 7.5 + ang * 3.0) * 0.62 +
        Math.cos(ph * 1.43 - hn * 10.5 - ang * 2.0) * 0.38
      ) * flutterAmp * w;

      const cA = Math.cos(ang);
      const sA = Math.sin(ang);
      // Rear-hem billow boost (Frames 14-16: back of tee balloons up & off lower back during air descent!)
      const rearBias = sA < 0 ? (1.0 + (-sA) * 0.72) : 0.78;
      const flare = (Math.max(0, cs.lift) * 0.82 * rearBias + Math.abs(cs.back) * 0.34 + Math.abs(cs.twist) * 0.08) * w;

      const tw = cs.twist * w;
      const cosT = Math.cos(tw);
      const sinT = Math.sin(tw);
      const rx = bx * cosT - bz * sinT;
      const rz = bx * sinT + bz * cosT;

      let nx = rx + cs.side * w + cA * (flare + ripple);
      let ny = by + cs.lift * w * rearBias + Math.abs(ripple) * 0.38;
      let nz = rz + cs.back * w * rearBias + sA * (flare + ripple);

      const normD = Math.hypot(nx / minRx, nz / minRz);
      if (normD > 1e-4 && normD < 1.0) {
        const push = 1.0 / normD;
        nx *= push;
        nz *= push;
      }

      arr[o] = nx;
      arr[o + 1] = ny;
      arr[o + 2] = nz + cz;
    }

    cloth.posAttr.needsUpdate = true;
    cloth.geom.computeVertexNormals();
  }

  _initLongHairPhysics(mesh) {
    if (!mesh || !mesh.geometry) return null;
    const geom = mesh.geometry;
    const posAttr = geom.attributes.position;
    if (!posAttr) return null;
    const count = posAttr.count;
    const basePos = new Float32Array(posAttr.array);

    let yMin = Infinity, yMax = -Infinity;
    let sumZ = 0;
    for (let i = 0; i < count; i++) {
      const y = basePos[i * 3 + 1];
      if (y < yMin) yMin = y;
      if (y > yMax) yMax = y;
      sumZ += basePos[i * 3 + 2];
    }
    const avgZ = sumZ / Math.max(1, count);
    // Pin scalp & upper crown tightly (top ~13 cm), let full flowing locks below move freely!
    const pinY = yMax - 0.135;
    const dropSpan = Math.max(0.18, pinY - yMin);

    const idxList = [];
    const wList = [];
    const angList = [];
    const hList = [];
    const frontList = [];
    for (let i = 0; i < count; i++) {
      const x = basePos[i * 3];
      const y = basePos[i * 3 + 1];
      const z = basePos[i * 3 + 2];
      if (y < pinY) {
        const hNorm = THREE.MathUtils.clamp((pinY - y) / dropSpan, 0, 1);
        const w = Math.pow(hNorm, 1.32);
        if (w > 0.004) {
          idxList.push(i);
          wList.push(w);
          angList.push(Math.atan2(x, -(z - avgZ)));
          hList.push(hNorm);
          // Front face-framing locks (+Z in glTF) get gentler sway so they frame cheeks cleanly!
          frontList.push((z - avgZ) > 0.035 ? 1 : 0);
        }
      }
    }
    if (idxList.length === 0) return null;
    return {
      mesh,
      geom,
      posAttr,
      basePos,
      indices: new Int32Array(idxList),
      weights: new Float32Array(wList),
      angles: new Float32Array(angList),
      heights: new Float32Array(hList),
      isFront: new Uint8Array(frontList),
      avgZ,
    };
  }

  _stepLongHairPhysics(dt, phys) {
    const hair = this.activeHair;
    if (!hair || !this.charPivot.visible) return;
    const hdt = Math.min(dt, 0.04);
    const hs = this._hairState;

    const fwdX = Math.sin(phys.yaw || 0);
    const fwdZ = Math.cos(phys.yaw || 0);
    const vx = phys.vel ? phys.vel.x : 0;
    const vy = phys.vel ? phys.vel.y : 0;
    const vz = phys.vel ? phys.vel.z : 0;
    const fwdSpd = vx * fwdX + vz * fwdZ;
    const sideSpd = vx * fwdZ - vz * fwdX;
    const absSpd = Math.hypot(vx, vz);
    const isAir = phys.state === 'AIR';
    const yawRate = isAir ? (phys.airYawVel || 0) : (phys.yawRate || 0);

    // 1. Streaming wind trail behind shoulders (-Z in glTF) scales richly with speed^1.35!
    const windTarget = THREE.MathUtils.clamp(
      -Math.sign(fwdSpd) * Math.min(1.0, Math.pow(Math.abs(fwdSpd) / 10.0, 1.35)) * 0.24,
      -0.28,
      0.09
    );
    // 2. Vertical float & arc lift during airs/drops; snappy downward whip on landing!
    const airLiftTarget = isAir
      ? THREE.MathUtils.clamp(-vy * 0.024 + 0.045, -0.045, 0.19)
      : THREE.MathUtils.clamp(-this.sprHipVy * 0.032 + Math.min(0.05, absSpd * 0.004), -0.04, 0.085);
    if (phys.landImpulse > 0.25) {
      hs.liftV -= Math.min(8.0, phys.landImpulse) * 0.24;
      hs.backV += Math.min(6.0, phys.landImpulse) * 0.06;
    }
    if (Math.abs(phys.landSpinImpulse || 0) > 0.5) {
      hs.twistV += THREE.MathUtils.clamp(phys.landSpinImpulse * 0.34, -3.2, 3.2);
    }
    if (Math.abs(phys.landLatImpulse || 0) > 0.4) {
      hs.sideV += THREE.MathUtils.clamp(phys.landLatImpulse * 0.18, -1.6, 1.6);
    }
    // 3. Centrifugal spin whip & lateral carve flow
    const sideTarget = THREE.MathUtils.clamp(
      -sideSpd * 0.016 - (phys.carveLean || 0) * 0.085 + yawRate * 0.026,
      -0.18,
      0.18
    );
    const twistTarget = THREE.MathUtils.clamp(-yawRate * 0.095, -0.52, 0.52);

    // Flowing silk-weight spring-damper (more elastic & expressive than cotton shirt!)
    hs.backV += ((windTarget - hs.back) * 28.0 - hs.backV * 4.6) * hdt;
    hs.back = THREE.MathUtils.clamp(hs.back + hs.backV * hdt, -0.32, 0.12);

    hs.sideV += ((sideTarget - hs.side) * 26.0 - hs.sideV * 4.4) * hdt;
    hs.side = THREE.MathUtils.clamp(hs.side + hs.sideV * hdt, -0.22, 0.22);

    hs.liftV += ((airLiftTarget - hs.lift) * 30.0 - hs.liftV * 4.5) * hdt;
    hs.lift = THREE.MathUtils.clamp(hs.lift + hs.liftV * hdt, -0.08, 0.24);

    hs.twistV += ((twistTarget - hs.twist) * 24.0 - hs.twistV * 4.2) * hdt;
    hs.twist = THREE.MathUtils.clamp(hs.twist + hs.twistV * hdt, -0.62, 0.62);

    const waveFreq = 3.6 + absSpd * 1.8 + (isAir ? 4.2 : 0);
    hs.phase += waveFreq * hdt;
    const waveAmp = THREE.MathUtils.clamp(0.004 + absSpd * 0.0032 + (isAir ? 0.014 : 0), 0.004, 0.042);

    const arr = hair.posAttr.array;
    const base = hair.basePos;
    const indices = hair.indices;
    const weights = hair.weights;
    const angles = hair.angles;
    const heights = hair.heights;
    const isFront = hair.isFront;
    const ph = hs.phase;
    const cz = hair.avgZ;

    for (let k = 0; k < indices.length; k++) {
      const vi = indices[k];
      const o = vi * 3;
      const bx = base[o];
      const by = base[o + 1];
      const bz = base[o + 2] - cz;
      const frontDamp = isFront[k] ? 0.42 : 1.0;
      const w = weights[k] * frontDamp;
      const ang = angles[k];
      const hn = heights[k];

      // Silky traveling strand wave along hair length & azimuth
      const sWave = (
        Math.sin(ph - hn * 6.2 + ang * 2.4) * 0.62 +
        Math.cos(ph * 1.38 - hn * 9.0 - ang * 1.8) * 0.38
      ) * waveAmp * w;

      // Centrifugal spin fan-out around neck axis
      const tw = hs.twist * w;
      const cosT = Math.cos(tw);
      const sinT = Math.sin(tw);
      const rx = bx * cosT - bz * sinT;
      const rz = bx * sinT + bz * cosT;

      // Natural parabolic arc: as hair streams backward/sideways, tips also lift slightly so strand length stays authentic!
      const backDisp = hs.back * w;
      const sideDisp = hs.side * w;
      const arcLift = Math.min(0.10, (backDisp * backDisp + sideDisp * sideDisp) * 1.15);
      const fanX = Math.sin(ang) * (Math.abs(hs.back) * 0.18 + Math.max(0, hs.lift) * 0.25) * w;

      let nx = rx + sideDisp + fanX + sWave * 0.85;
      let ny = by + hs.lift * w + arcLift + Math.abs(sWave) * 0.25;
      let nz = rz + backDisp + sWave * 0.65;

      // Keep back locks strictly outside neck & upper torso (never poke forward through chest/face!)
      if (!isFront[k] && Math.abs(nx) < 0.14 && nz > -0.025) {
        nz = -0.025 - Math.abs(sWave) * 0.2;
      }

      arr[o] = nx;
      arr[o + 1] = ny;
      arr[o + 2] = nz + cz;
    }

    hair.posAttr.needsUpdate = true;
    hair.geom.computeVertexNormals();
  }

  _initCharacterFromScene(charId, scene, opts = {}) {
    const bones = {};
    const restQuats = new Map();
    const restBones = [];
    const restQuatsArr = [];
    const outfitMats = { shirt: null, jeans: null, shoes: null, cap: null, hair: null };
    let shirtMesh = null;
    let hairMesh = null;

    scene.traverse((obj) => {
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        if (obj.isSkinnedMesh) obj.frustumCulled = false;
        const onm = (obj.name || '').toLowerCase();
        if (onm.includes('tshirt')) shirtMesh = obj;
        if (onm.includes('hairlong') || onm.includes('hair_long')) hairMesh = obj;
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const mat of mats) {
          if (mat && mat.isMeshStandardMaterial) {
            mat.envMapIntensity = 1.05;
            mat.needsUpdate = true;
            const mnm = (mat.name || '').toLowerCase();
            if (mnm.includes('tshirt')) {
              outfitMats.shirt = mat;
              if (!shirtMesh) shirtMesh = obj;
            } else if (mnm.includes('jeans')) {
              outfitMats.jeans = mat;
            } else if (mnm === 'rider_shoe' || mnm === 'female_shoe' || (mnm.includes('shoe') && !mnm.includes('fox') && !mnm.includes('sole') && !mnm.includes('lace'))) {
              outfitMats.shoes = mat;
            } else if (mnm === 'rider_cap' || (mnm.includes('cap') && !mnm.includes('stick') && !mnm.includes('emblem'))) {
              outfitMats.cap = mat;
            } else if (mnm === 'female_hair' || (mnm.includes('hair') && !mnm.includes('beard'))) {
              outfitMats.hair = mat;
              if (!hairMesh) hairMesh = obj;
            }
          }
        }
      }
      if (obj.isBone) {
        const cleanName = obj.name.replace(/_\d+$/, '');
        if (!bones[cleanName]) bones[cleanName] = obj;
        const rq = obj.quaternion.clone();
        restQuats.set(obj, rq);
        restBones.push(obj);
        restQuatsArr.push(rq);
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
    const targetHeight = opts.targetHeight || 1.78;
    const rawH = Math.max(0.1, (maxY - minY) * 1.04);
    const scale = opts.exactMetric ? 1.0 : (targetHeight / rawH);

    // Self-calibrate facing (+Z) from LeftFoot -> LeftToeBase
    let yawFix = 0;
    if (bones.LeftFoot && bones.LeftToeBase) {
      const fp = new THREE.Vector3();
      const tp = new THREE.Vector3();
      bones.LeftFoot.getWorldPosition(fp);
      bones.LeftToeBase.getWorldPosition(tp);
      if (tp.z - fp.z < -0.001) yawFix = Math.PI;
    }

    const holder = new THREE.Group();
    holder.scale.setScalar(scale);
    holder.rotation.y = yawFix;
    const hipsW = new THREE.Vector3();
    let hipsRestLocalY = 0;
    if (bones.Hips) {
      bones.Hips.getWorldPosition(hipsW);
      hipsRestLocalY = bones.Hips.position.y;
    }
    const groundY = opts.exactMetric ? 0.0 : (minY - rawH * 0.03);
    const cosY = Math.cos(yawFix);
    holder.position.set(-hipsW.x * scale * cosY, -groundY * scale, -hipsW.z * scale * cosY);
    holder.add(scene);
    holder.visible = false;
    this.charPivot.add(holder);

    // Measure EXACT scaled bone lengths, rest hip height & sole clearance!
    this.root.updateMatrixWorld(true);
    const p1 = new THREE.Vector3(), p2 = new THREE.Vector3(), p3 = new THREE.Vector3();
    let restHipWorldY = 0.93;
    let legL1 = 0.40, legL2 = 0.38, armL1 = 0.245, armL2 = 0.245;
    let restFootSlopeY = -0.63;
    const ankleToSole = opts.ankleToSole || 0.092;
    if (bones.Hips) {
      bones.Hips.getWorldPosition(p1);
      restHipWorldY = p1.y;
    }
    if (bones.LeftUpLeg && bones.LeftLeg && bones.LeftFoot) {
      bones.LeftUpLeg.getWorldPosition(p1);
      bones.LeftLeg.getWorldPosition(p2);
      bones.LeftFoot.getWorldPosition(p3);
      legL1 = p1.distanceTo(p2);
      legL2 = p2.distanceTo(p3);
      if (bones.LeftToeBase) {
        const pToe = new THREE.Vector3();
        bones.LeftToeBase.getWorldPosition(pToe);
        const horiz = Math.hypot(pToe.x - p3.x, pToe.z - p3.z);
        if (horiz > 0.01) restFootSlopeY = (pToe.y - p3.y) / horiz;
      }
    }
    if (bones.LeftArm && bones.LeftForeArm && bones.LeftHand) {
      bones.LeftArm.getWorldPosition(p1);
      bones.LeftForeArm.getWorldPosition(p2);
      bones.LeftHand.getWorldPosition(p3);
      armL1 = p1.distanceTo(p2);
      armL2 = p2.distanceTo(p3);
    }

    const calibrateLocalAxis = (bone, worldDir) => {
      if (!bone) return null;
      const qInv = new THREE.Quaternion();
      bone.getWorldQuaternion(qInv).invert();
      return worldDir.clone().normalize().applyQuaternion(qInv).normalize();
    };
    const worldFwd = new THREE.Vector3(0, 0, 1);
    const worldBack = new THREE.Vector3(0, 0, -1);
    const worldDown = new THREE.Vector3(0, -1, 0);
    const localPoleAxes = {
      LeftUpLeg: calibrateLocalAxis(bones.LeftUpLeg, worldFwd),
      LeftLeg: calibrateLocalAxis(bones.LeftLeg, worldFwd),
      RightUpLeg: calibrateLocalAxis(bones.RightUpLeg, worldFwd),
      RightLeg: calibrateLocalAxis(bones.RightLeg, worldFwd),
      LeftArm: calibrateLocalAxis(bones.LeftArm, worldBack),
      LeftForeArm: calibrateLocalAxis(bones.LeftForeArm, worldBack),
      RightArm: calibrateLocalAxis(bones.RightArm, worldBack),
      RightForeArm: calibrateLocalAxis(bones.RightForeArm, worldBack),
      LeftHandPalm: calibrateLocalAxis(bones.LeftHand, worldDown),
      RightHandPalm: calibrateLocalAxis(bones.RightHand, worldDown),
      LeftFootUp: calibrateLocalAxis(bones.LeftFoot, _up),
      RightFootUp: calibrateLocalAxis(bones.RightFoot, _up),
      LeftShoulderShrug: calibrateLocalAxis(bones.LeftShoulder, new THREE.Vector3(0, 0, 1)),
      RightShoulderShrug: calibrateLocalAxis(bones.RightShoulder, new THREE.Vector3(0, 0, -1)),
      LeftShoulderProtract: calibrateLocalAxis(bones.LeftShoulder, new THREE.Vector3(0, -1, 0)),
      RightShoulderProtract: calibrateLocalAxis(bones.RightShoulder, new THREE.Vector3(0, 1, 0)),
    };

    const fingerCurlAxes = {};
    const limbBones = { Left: null, Right: null };
    for (const side of ['Left', 'Right']) {
      const curlWorld = new THREE.Vector3(0, 0, side === 'Left' ? -1 : 1);
      const fingers = [];
      for (const f of FINGER_NAMES) {
        for (const [seg, mul] of FINGER_SEGS) {
          const nm = `${side}Hand${f}${seg}`;
          if (bones[nm]) {
            const axis = calibrateLocalAxis(bones[nm], curlWorld);
            fingerCurlAxes[nm] = axis;
            fingers.push({ bone: bones[nm], axis, mul });
          }
        }
      }
      limbBones[side] = {
        upLeg: bones[`${side}UpLeg`],
        leg: bones[`${side}Leg`],
        foot: bones[`${side}Foot`],
        toe: bones[`${side}ToeBase`],
        upLegAxis: localPoleAxes[`${side}UpLeg`],
        legAxis: localPoleAxes[`${side}Leg`],
        footUpAxis: localPoleAxes[`${side}FootUp`],
        arm: bones[`${side}Arm`],
        foreArm: bones[`${side}ForeArm`],
        hand: bones[`${side}Hand`],
        mid1: bones[`${side}HandMiddle1`],
        thumb1: bones[`${side}HandThumb1`],
        armAxis: localPoleAxes[`${side}Arm`],
        foreArmAxis: localPoleAxes[`${side}ForeArm`],
        palmAxis: localPoleAxes[`${side}HandPalm`],
        fingers,
        sgn: side === 'Left' ? 1 : -1,
      };
    }

    const cloth = shirtMesh ? this._initShirtCloth(shirtMesh) : null;
    const hair = hairMesh ? this._initLongHairPhysics(hairMesh) : null;
    this.characters[charId] = {
      id: charId,
      holder,
      bones,
      restQuats,
      restBones,
      restQuatsArr,
      limbBones,
      localPoleAxes,
      fingerCurlAxes,
      modelScale: scale,
      hipsRestLocalY,
      restHipWorldY,
      legL1,
      legL2,
      armL1,
      armL2,
      ankleToSole,
      restFootSlopeY,
      targetHeight,
      cloth,
      hair,
      outfitMats,
    };
  }

  setCharacterId(charId) {
    const entry = this.characters[charId] || this.characters.street || this.characters.female || this.characters.clone;
    if (!entry) return;
    this.activeCharId = entry.id;
    for (const [k, item] of Object.entries(this.characters)) {
      item.holder.visible = k === entry.id;
    }
    this.modelRoot = entry.holder;
    this.bones = entry.bones;
    this.restQuats = entry.restQuats;
    this._restBones = entry.restBones;
    this._restQuatsArr = entry.restQuatsArr;
    this.limbBones = entry.limbBones;
    this.localPoleAxes = entry.localPoleAxes;
    this.fingerCurlAxes = entry.fingerCurlAxes;
    this.modelScale = entry.modelScale;
    this.hipsRestLocalY = entry.hipsRestLocalY;
    this.restHipWorldY = entry.restHipWorldY;
    this.legL1 = entry.legL1;
    this.legL2 = entry.legL2;
    this.armL1 = entry.armL1;
    this.armL2 = entry.armL2;
    this.ankleToSole = entry.ankleToSole;
    this.restFootSlopeY = entry.restFootSlopeY;
    this.targetHeight = entry.targetHeight;
    this.heightScale = entry.targetHeight / 1.78;
    this.activeCloth = entry.cloth;
    this.activeHair = entry.hair;
    this.bmx.setAnkleToSole(this.ankleToSole);
    this.sm.init = false;
    this.ready = true;
  }

  async load(gltfLoader, cloneUrl, boardUrl, texLoader = null, streetUrl = './assets/street_rider.glb', femaleUrl = './assets/female_rider.glb') {
    if (texLoader) {
      this.bmx.loadRealParts(gltfLoader, texLoader);
    }

    // 1. Build multi-part customizable 3D skateboard (independent Deck, Griptape, Trucks & Spinning Wheels!)
    this._buildCustomSkateboard();

    // 2. Load 1.70 m Street Rider, 1.60 m Female Rider (with long physics hair!), & Phase I Clone Trooper!
    const loadSafe = (url) => gltfLoader.loadAsync(url).catch((e) => {
      console.warn('Character GLB load skipped:', url, e);
      return null;
    });
    const [streetGltf, femaleGltf, cloneGltf] = await Promise.all([
      loadSafe(streetUrl),
      loadSafe(femaleUrl),
      loadSafe(cloneUrl),
    ]);

    if (streetGltf) {
      this._initCharacterFromScene('street', streetGltf.scene, {
        targetHeight: 1.70,
        exactMetric: true,
        ankleToSole: 0.078,
      });
    }
    if (femaleGltf) {
      this._initCharacterFromScene('female', femaleGltf.scene, {
        targetHeight: 1.60,
        exactMetric: true,
        ankleToSole: 0.072,
      });
    }
    if (cloneGltf) {
      this._initCharacterFromScene('clone', cloneGltf.scene, {
        targetHeight: 1.78,
        exactMetric: false,
        ankleToSole: 0.092,
      });
    }

    this.setCharacterId(this.characters.street ? 'street' : (this.characters.female ? 'female' : 'clone'));
  }

  _resetBonesFast() {
    const bones = this._restBones;
    const quats = this._restQuatsArr;
    for (let i = 0; i < bones.length; i++) {
      bones[i].quaternion.copy(quats[i]);
    }
  }

  _applyClavicles(shrugAmt, protractL, protractR) {
    const B = this.bones;
    const axSL = this.localPoleAxes.LeftShoulderShrug;
    const axSR = this.localPoleAxes.RightShoulderShrug;
    const axPL = this.localPoleAxes.LeftShoulderProtract;
    const axPR = this.localPoleAxes.RightShoulderProtract;
    if (B.LeftShoulder) {
      if (axSL && Math.abs(shrugAmt) > 1e-4) {
        _qRot.setFromAxisAngle(axSL, shrugAmt);
        B.LeftShoulder.quaternion.multiply(_qRot);
      }
      if (axPL && Math.abs(protractL) > 1e-4) {
        _qRot.setFromAxisAngle(axPL, protractL);
        B.LeftShoulder.quaternion.multiply(_qRot);
      }
    }
    if (B.RightShoulder) {
      if (axSR && Math.abs(shrugAmt) > 1e-4) {
        _qRot.setFromAxisAngle(axSR, shrugAmt);
        B.RightShoulder.quaternion.multiply(_qRot);
      }
      if (axPR && Math.abs(protractR) > 1e-4) {
        _qRot.setFromAxisAngle(axPR, protractR);
        B.RightShoulder.quaternion.multiply(_qRot);
      }
    }
  }

  _buildFallbackBoard() {
    this.skateDeckMat = new THREE.MeshStandardMaterial({ color: 0x1f232c, roughness: 0.88 });
    const deck = new THREE.Mesh(new THREE.BoxGeometry(0.21, 0.014, 0.80), this.skateDeckMat);
    deck.position.y = 0.088;
    deck.castShadow = true;
    this.boardPivot.add(deck);

    const truckMat = new THREE.MeshStandardMaterial({ color: 0xcfd6de, metalness: 0.85, roughness: 0.25 });
    const wGeo = new THREE.CylinderGeometry(0.027, 0.027, 0.032, 12);
    wGeo.rotateZ(Math.PI * 0.5);
    const wMat = new THREE.MeshStandardMaterial({ color: 0xf0ead8, roughness: 0.42 });
    for (const z of [-0.23, 0.23]) {
      const truck = new THREE.Group();
      truck.position.set(0, 0.048, z);
      const hanger = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.018, 0.024), truckMat);
      hanger.position.y = -0.018;
      truck.add(hanger);
      for (const x of [-0.085, 0.085]) {
        const w = new THREE.Mesh(wGeo, wMat);
        w.position.set(x, -0.020, 0);
        truck.add(w);
        this.skateWheels.push({ mesh: w, baseQuat: w.quaternion.clone(), axis: new THREE.Vector3(1, 0, 0) });
      }
      this.boardPivot.add(truck);
      this.skateTrucks.push({ mesh: truck, baseQuat: truck.quaternion.clone(), axis: new THREE.Vector3(0, 0, 1) });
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
    const riderKg = (phys.settings && Number.isFinite(phys.settings.riderWeightKg)) ? phys.settings.riderWeightKg : 70;
    const massScale = THREE.MathUtils.clamp(Math.sqrt(riderKg / 70), 0.78, 1.28);

    // Takeoff pop impulse vs Ledge Roll-Off zero-G unload (distinct independent rider inertia!)
    if (this.prevPhysState !== 'AIR' && isAir) {
      if (phys.ledgeDropFlag || (phys.ledgeRollOffTimer || 0) > 0.15) {
        // Bike/board rolled off a ledge underneath rider -> brief weightless float & gentle counter-pitch (NO fake bunnyhop pop!)
        this.sprHipVy += 0.42;
        this.sprHipZv -= 0.24;
        this.sprPitchV -= 0.38;
        this.sprHeadPitchV += 0.28;
        this.sprArmDropV += 0.55;
      } else {
        this.sprHipVy += 1.05;
        this.sprPitchV -= 0.85;
        this.sprHeadPitchV -= 0.75;
        this.sprArmDropV += 1.25;
      }
    }
    // Grind lock-in shock (hips drop loosely & arms flare for balance!)
    if (this.prevPhysState !== 'GRIND' && isGrind) {
      this.sprHipVy -= 1.35;
      this.sprPitchV += 0.95;
      this.sprArmDropV += 1.05;
      this.sprTwistV += (phys.boardYaw || 0) * 1.4;
    }
    this.prevPhysState = phys.state;

    // Landing impact shock (crisp-heavy 2-stage athletic knee absorption + independent rotational/lateral momentum carry-through!)
    if (phys.landImpulse > 0.15) {
      const imp = Math.min(11.5, phys.landImpulse);
      this.sprHipVy -= imp * 0.64 * massScale;
      this.sprPitchV += imp * 0.88 * massScale;
      this.sprHeadPitchV += imp * 1.18;
      this.sprArmDropV -= imp * 0.92;
      this.sprHipXv += (phys.carveLean || 0) * imp * 0.20;
    }
    // Visible Fast-Spin Touchdown Follow-Through:
    // Tires bite and stop the bike's yaw abruptly while rider's upper body, shoulders & arms carry the spin's angular momentum!
    if (Math.abs(phys.landSpinImpulse || 0) > 0.45) {
      const sp = THREE.MathUtils.clamp(phys.landSpinImpulse, -12.0, 12.0);
      this.sprTwistV += sp * 0.88 * massScale;
      this.sprHipXv += sp * 0.065 * massScale;
      this.sprRollV -= sp * 0.15 * massScale;
      this.sprArmSwayV += sp * 0.62 * massScale;
      this.sprHeadRollV += sp * 0.16;
    }
    // Visible Crooked / Sideways Landing Momentum:
    // Bike/board scrubs & reverts laterally underneath while rider COM whips sideways into the momentum direction then catches!
    if (Math.abs(phys.landLatImpulse || 0) > 0.35) {
      const lat = THREE.MathUtils.clamp(phys.landLatImpulse, -9.0, 9.0);
      this.sprHipXv += lat * 0.48 * massScale;
      this.sprRollV -= lat * 0.72 * massScale;
      this.sprTwistV -= lat * 0.44 * massScale;
      this.sprHipVy -= Math.abs(lat) * 0.22 * massScale;
      this.sprArmSwayV += lat * 0.56 * massScale;
      this.sprHeadRollV += lat * 0.28;
    }
    // Longitudinal Landing Deceleration / Upslope Case Throw
    if (Math.abs(phys.landFwdImpulse || 0) > 0.4) {
      const fImp = THREE.MathUtils.clamp(phys.landFwdImpulse, -8.5, 6.0);
      this.sprHipZv -= fImp * 0.075 * massScale;
      this.sprPitchV -= fImp * 0.32 * massScale;
    }

    const dv = (spd3D - this.prevSpeed) / Math.max(hdt, 0.008);
    this.prevSpeed = spd3D;
    const accFwd = Number.isFinite(phys.accelFwd) ? phys.accelFwd : dv;
    const accLat = Number.isFinite(phys.accelLat) ? phys.accelLat : 0;
    const accelLean = THREE.MathUtils.clamp(-accFwd * 0.019, -0.20, 0.24);
    const accelHipZTarget = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(-accFwd * 0.0095 * massScale, -0.10, 0.10)
      : 0;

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

    // Loose under-damped hip vertical spring (deep 35cm impact squash & crisp rebound!)
    this.sprHipVy += ((-gCompress - this.sprHipY) * 32.0 - this.sprHipVy * 5.0) * hdt;
    this.sprHipY = THREE.MathUtils.clamp(this.sprHipY + this.sprHipVy * hdt, -0.35, 0.18);

    // Independent fore/aft rider center-of-mass inertia relative to bike/board!
    this.sprHipZv += ((accelHipZTarget - this.sprHipZ) * 24.0 - this.sprHipZv * 4.4) * hdt;
    this.sprHipZ = THREE.MathUtils.clamp(this.sprHipZ + this.sprHipZv * hdt, -0.14, 0.14);

    // Lateral hip weight-shift inertia from cornering, crooked revert scrubs & grinds
    const slipPullX = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp((phys.revertSlip || 0) * 0.16 + (phys.slipAngle || 0) * 0.11 - accLat * 0.006, -0.14, 0.14)
      : 0;
    const latTarget = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(-curYawRate * Math.min(spd3D, 9) * 0.0072 + slipPullX, -0.18, 0.18)
      : (isGrind ? THREE.MathUtils.clamp((phys.boardYaw || 0) * 0.05, -0.09, 0.09) : 0);
    this.sprHipXv += ((latTarget - this.sprHipX) * 22.0 - this.sprHipXv * 3.8) * hdt;
    this.sprHipX = THREE.MathUtils.clamp(this.sprHipX + this.sprHipXv * hdt, -0.24, 0.24);

    // Loose torso forward/back pitch inertia
    this.sprPitchV += ((accelLean - this.sprPitch) * 25.0 - this.sprPitchV * 4.4) * hdt;
    this.sprPitch = THREE.MathUtils.clamp(this.sprPitch + this.sprPitchV * hdt, -0.36, 0.52);

    // Loose torso side-to-side roll inertia (kept subtle in air spins so Dumped 360 stays dead-vertical!)
    const slipRollAdd = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? THREE.MathUtils.clamp(-(phys.revertSlip || 0) * 0.34 - (phys.slipAngle || 0) * 0.18, -0.34, 0.34)
      : 0;
    const targetBodyRoll = (phys.state === 'GROUND' || phys.state === 'MANUAL')
      ? ((phys.rollAngle || 0) + slipRollAdd)
      : (isAir ? -curYawRate * 0.008 : 0);
    this.sprRollV += ((targetBodyRoll - this.sprRoll) * 21.0 - this.sprRollV * 3.9) * hdt;
    this.sprRoll = THREE.MathUtils.clamp(this.sprRoll + this.sprRollV * hdt, -0.72, 0.72);

    // Loose shoulder/spine twist inertia behind carves, air spins & fast-spin landing follow-through!
    const targetTwist = THREE.MathUtils.clamp(-curYawRate * 0.055 - dYawRate * 0.0045 - (phys.revertSlip || 0) * 0.26, -0.45, 0.45);
    this.sprTwistV += ((targetTwist - this.sprTwist) * 20.0 - this.sprTwistV * 3.6) * hdt;
    this.sprTwist = THREE.MathUtils.clamp(this.sprTwist + this.sprTwistV * hdt, -0.78, 0.78);

    // Lively, loose head pitch & roll inertia (active air landing spotting, transition look-ahead & organic bump bob!)
    const airSpotPitch = isAir
      ? THREE.MathUtils.clamp(-phys.vel.y * 0.042, -0.14, 0.28)
      : (phys.groundNormal && phys.groundNormal.y < 0.94
        ? THREE.MathUtils.clamp(-(1 - phys.groundNormal.y) * (phys.vel.y >= 0 ? 0.52 : -0.30), -0.26, 0.20)
        : 0);
    const bumpPitch = THREE.MathUtils.clamp(-this.sprHipVy * 0.14, -0.22, 0.26);
    this.sprHeadPitchV += (((airSpotPitch + bumpPitch) - this.sprHeadPitch) * 18.0 - this.sprHeadPitchV * 3.4) * hdt;
    this.sprHeadPitch = THREE.MathUtils.clamp(this.sprHeadPitch + this.sprHeadPitchV * hdt, -0.40, 0.48);

    // Keep head roll crisp & upright in air spins (no awkward sideways neck flop on 360s!)
    const tgtHeadRoll = THREE.MathUtils.clamp(
      isAir ? (-curYawRate * 0.006) : (-curYawRate * 0.032 - (phys.carveLean || 0) * 0.12),
      -0.18,
      0.18
    );
    this.sprHeadRollV += ((tgtHeadRoll - this.sprHeadRoll) * 17.0 - this.sprHeadRollV * 3.3) * hdt;
    this.sprHeadRoll = THREE.MathUtils.clamp(this.sprHeadRoll + this.sprHeadRollV * hdt, -0.24, 0.24);

    // Loose inertial arm bounce & sway (lively Skateboarder arms + dynamic BMX elbow shock absorption!)
    const airArmFloat = isAir ? THREE.MathUtils.clamp(0.08 - phys.vel.y * 0.018, -0.06, 0.16) : 0;
    this.sprArmDropV += ((airArmFloat - this.sprArmDrop) * 20.0 - this.sprArmDropV * 3.8) * hdt;
    this.sprArmDrop = THREE.MathUtils.clamp(this.sprArmDrop + this.sprArmDropV * hdt, -0.34, 0.32);

    const targetArmSway = THREE.MathUtils.clamp(-curYawRate * 0.068, -0.30, 0.30);
    this.sprArmSwayV += ((targetArmSway - this.sprArmSway) * 16.0 - this.sprArmSwayV * 3.1) * hdt;
    this.sprArmSway = THREE.MathUtils.clamp(this.sprArmSway + this.sprArmSwayV * hdt, -0.52, 0.52);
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

    this._animTime += Math.min(dt, 0.04);
    this._stepBodySprings(dt, phys);
    this._updateSparks(dt, phys);
    this._stepShirtCloth(dt, phys);
    this._stepLongHairPhysics(dt, phys);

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

    // Articulate skateboard urethane wheels & truck hanger carve lean safely around calibrated local axes!
    const hdt = Math.min(dt, 0.04);
    const signedSpd = phys.signedSpeed !== undefined ? phys.signedSpeed : phys.vel.length();
    const dSkWheel = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? (signedSpd / 0.027) * hdt : (signedSpd / 0.027) * hdt * 0.45;
    this.skateWheelAngle += dSkWheel;
    for (let i = 0; i < this.skateWheels.length; i++) {
      const w = this.skateWheels[i];
      _qRot.setFromAxisAngle(w.axis, this.skateWheelAngle);
      w.mesh.quaternion.copy(w.baseQuat).multiply(_qRot);
    }
    const truckTilt = THREE.MathUtils.clamp((phys.carveLean || 0) * 0.16, -0.22, 0.22);
    for (let i = 0; i < this.skateTrucks.length; i++) {
      const tr = this.skateTrucks[i];
      _qRot.setFromAxisAngle(tr.axis, truckTilt);
      tr.mesh.quaternion.copy(tr.baseQuat).multiply(_qRot);
    }

    if (this.ready && this.charPivot.visible) this._updateSkatePose(dt, phys);
  }

  // ============================================================================
  // REALISTIC SKATEBOARD ANIMATION (SQUARE SHOULDERS, TRUE PUSH & 4-PHASE OLLIE)
  // ============================================================================
  _updateSkatePose(dt, phys) {
    this._resetBonesFast();

    const B = this.bones;
    const hdt = Math.min(dt, 0.04);
    const tNow = this._animTime;
    const spd = phys.vel.length();

    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const pushing = phys.pushPhase > 0.001;
    const bailing = (phys.bailTimer || 0) > 0;
    // Respect Regular, Goofy, AND Switch accurately via phys.getFootSign()!
    const footSign = phys.getFootSign ? phys.getFootSign() : (phys.isSwitch ? -1 : 1);
    const sw = footSign < 0; // false = Left foot front (Regular / Switch-Goofy), true = Right foot front (Goofy / Switch-Regular)
    const stSign = sw ? 1 : -1;

    const breath = Math.sin(tNow * 2.2) * 0.011;
    const cruiseBob = !isAir && spd > 0.4
      ? (Math.sin(tNow * 6.4) * 0.011 + Math.sin(tNow * 11.2) * 0.005) * Math.min(1.2, spd / 3.5)
      : Math.sin(tNow * 2.9) * 0.006;

    const isMongo = pushing && Boolean(phys.isMongoPush);
    const pushEnv = pushing ? Math.sin(phys.pushPhase * Math.PI) : 0;
    const pushStroke = pushing
      ? Math.sin(THREE.MathUtils.clamp((phys.pushPhase - 0.16) / 0.56, 0, 1) * Math.PI)
      : 0;
    // Open hips & chest forward toward travel direction during push (Mongo opens slightly less & counter-rotates!)
    const pushTargetYaw = isMongo ? (stSign * 0.30) : (stSign * 0.16);
    const targetStanceYaw = THREE.MathUtils.lerp(stSign * 1.24, pushTargetYaw, pushEnv)
      + (isGrind ? phys.boardYaw * 0.58 : (isAir ? (phys.skateAirYaw || 0) * 0.35 : 0))
      + this.sprTwist * 0.45;

    const trickT = isAir ? Math.min(1, phys.trickTimer / Math.max(0.28, phys.trickDuration)) : 0;
    const airApex = isAir ? Math.sin(Math.min(1, phys.airTime / 0.55) * Math.PI) : 0;
    const popSnap = isAir && trickT < 0.20 ? Math.sin((trickT / 0.20) * Math.PI) : 0;
    const pumpDip = (phys.state === 'GROUND' && phys.groundNormal.y < 0.94 && phys.pumpBoost > 0.05) ? phys.pumpBoost * 0.14 : 0;

    // Athletic forward-hinged Skater XL stance (bent knees + chest leaned over deck; upright athletic glide during Push!)
    const bodyPump = phys.bodyPumpPos || 0;
    const baseSquat = (0.155 + Math.min(0.055, spd * 0.006) + cruiseBob + pumpDip) * (1.0 - pushEnv * 0.36);
    const pushSquat = pushing
      ? (isMongo ? (pushEnv * 0.028 + pushStroke * 0.058) : (pushEnv * 0.012 + pushStroke * 0.042))
      : 0;
    const targetHipDrop = THREE.MathUtils.clamp(
      baseSquat
      + phys.crouchAmt * 0.25
      - bodyPump * (bodyPump < 0 ? 0.21 : 0.07)
      - this.sprHipY * 1.15
      + pushSquat
      + (isGrind ? 0.14 : 0)
      + (isManual ? 0.10 : 0)
      + phys.grabAmt * 0.22
      + (bailing ? 0.26 : 0)
      - popSnap * 0.08
      - airApex * 0.05,
      0.04,
      0.48
    );

    const manBalShift = isManual ? (phys.manualBalance || 0) * (phys.manualType === 'MANUAL' ? -0.07 : 0.07) : 0;
    const grindPitchShift = isGrind ? THREE.MathUtils.clamp(-(phys.boardPitch || 0) * 0.32, -0.14, 0.14) : 0;
    // Regular Push shifts weight FORWARD over front bolts (+0.14m); Mongo Push shifts weight BACK over rear bolts (-0.15m)!
    const mongoRecenter = isMongo ? smoothStep(0.76, 1.0, phys.pushPhase) * 0.085 : 0;
    const pushShiftZ = pushing
      ? (isMongo ? (-pushEnv * 0.155 + mongoRecenter) : (pushEnv * 0.14))
      : 0;
    const pushShiftX = pushing
      ? (isMongo ? (stSign * 0.045 * pushEnv) : (-stSign * 0.042 * pushEnv))
      : 0;
    const targetShiftZ = (isManual
      ? ((phys.manualType === 'MANUAL' ? -0.13 : 0.13) + manBalShift)
      : (pushing ? pushShiftZ : grindPitchShift)) - this.sprPitch * 0.12 + this.sprHipZ * 0.90;
    const grindBalShiftX = isGrind ? THREE.MathUtils.clamp((phys.grindBalance || 0) * 0.08, -0.09, 0.09) : 0;
    const targetShiftX = (isGrind ? grindBalShiftX + Math.sin(tNow * 5.2) * 0.015 : (isManual ? Math.sin(tNow * 4.8) * 0.018 : pushShiftX)) + this.sprHipX;

    // Upright athletic forward lean during Push (~21 deg Regular, ~27 deg Mongo — never hunched nose-to-knee!)
    const pushPitchAdd = pushing
      ? (isMongo ? (-pushEnv * 0.03 + pushStroke * 0.09) : (-pushEnv * 0.12 + pushStroke * 0.07))
      : 0;
    const targetTorsoPitch = 0.44
      + phys.crouchAmt * 0.42
      - bodyPump * (bodyPump < 0 ? 0.24 : 0.09)
      + this.sprPitch * 1.05
      + pushPitchAdd
      + (isGrind ? 0.14 : 0)
      + (isManual ? 0.12 : 0)
      + phys.grabAmt * 0.36
      + (bailing ? 0.42 : 0)
      - popSnap * 0.14
      + Math.sin(tNow * 3.1) * 0.022;
    const grindPinchRoll = isGrind ? THREE.MathUtils.clamp((phys.grindBalance || 0) * 0.24, -0.26, 0.26) : 0;
    const bailRollAdd = bailing ? (phys.bailDir || 1) * 0.65 : 0;
    const pushRollAdd = pushing ? (isMongo ? (stSign * 0.09 * pushEnv) : (-stSign * 0.05 * pushEnv)) : 0;
    const targetTorsoRoll = this.sprRoll * 0.85 + grindPinchRoll + bailRollAdd + pushRollAdd + Math.sin(tNow * 3.7) * 0.024 * (isGrind || isManual ? 2.0 : 1.0);

    const deckY = 0.080 + this.ankleToSole;
    // Both feet pivot cleanly forward during push (Regular: front stays forward over nose; Mongo: back stays forward over rear!)
    let frontFootYaw = pushing
      ? THREE.MathUtils.lerp(stSign * 1.08, isMongo ? (-stSign * 0.05) : (stSign * 0.10), pushEnv)
      : stSign * 1.08;
    let backFootYaw = pushing
      ? THREE.MathUtils.lerp(stSign * 1.48, isMongo ? (stSign * 0.20) : (stSign * 0.06), pushEnv)
      : stSign * 1.48;
    const fsx = (phys.footStickFront && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickFront.x, -1, 1) * 0.024 : 0;
    const fsy = (phys.footStickFront && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickFront.y, -1, 1) * 0.045 : 0;
    const bsx = (phys.footStickBack && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickBack.x, -1, 1) * 0.024 : 0;
    const bsy = (phys.footStickBack && !pushing && !isAir) ? THREE.MathUtils.clamp(phys.footStickBack.y, -1, 1) * 0.038 : 0;
    const frontAnkleX = -Math.sin(frontFootYaw) * 0.062 - fsx;
    const frontAnkleZ = 0.175 - Math.cos(frontFootYaw) * 0.062 + fsy;
    const backAnkleX = -Math.sin(backFootYaw) * 0.062 - bsx;
    const backAnkleZ = -0.225 - Math.cos(backFootYaw) * 0.062 + bsy;
    _skTgtFront.set(frontAnkleX, deckY, frontAnkleZ);
    _skTgtBack.set(backAnkleX, deckY + 0.002, backAnkleZ);
    let tgtAnkleFront = (phys.carveLean || 0) * 0.08;
    let tgtAnkleBack = -(phys.carveLean || 0) * 0.06;
    let feetInBoardSpace = !bailing;
    let pushStrideNorm = 0; // +1 = pushing foot forward, -1 = pushing foot driven back behind hip (drives contralateral arm swing!)

    if (bailing) {
      feetInBoardSpace = false;
      _skTgtFront.set(0.22, deckY + 0.18, 0.24);
      _skTgtBack.set(-0.22, deckY + 0.12, -0.20);
      tgtAnkleFront = 0.22;
      tgtAnkleBack = -0.22;
    } else if (pushing) {
      feetInBoardSpace = false;
      const p = phys.pushPhase;
      const hSc = this.heightScale || 1.0;
      if (!isMongo) {
        // ---- AUTHENTIC 4-PHASE REGULAR PUSH (Front foot planted on nose bolts, Back foot pushes beside deck!) ----
        const pushSideX = stSign * 0.25 * hSc; // Right side (-X) for Regular, Left side (+X) for Goofy -> ZERO leg crossing!
        const pushFwdZ = 0.34 * hSc;
        const pushBackZ = -0.37 * hSc;
        let px = backAnkleX;
        let py = deckY + 0.002;
        let pz = backAnkleZ;
        let pAnk = 0;
        if (p < 0.22) {
          // Phase 1: Lift off tail & swing cleanly forward beside front truck
          const u = smoothStep(0.0, 0.22, p);
          px = THREE.MathUtils.lerp(backAnkleX, pushSideX, u);
          pz = THREE.MathUtils.lerp(backAnkleZ, pushFwdZ, u);
          py = THREE.MathUtils.lerp(deckY + 0.01, this.ankleToSole + 0.006, u) + Math.sin(u * Math.PI) * 0.055;
          pAnk = u * 0.16;
        } else if (p < 0.58) {
          // Phase 2: Solid sole plant on concrete & full rear hip-extension drive stroke!
          const u = (p - 0.22) / 0.36;
          px = pushSideX * (1.0 + Math.sin(u * Math.PI) * 0.06);
          pz = THREE.MathUtils.lerp(pushFwdZ, pushBackZ, u);
          py = this.ankleToSole + 0.002 + smoothStep(0.74, 1.0, u) * 0.024;
          pAnk = THREE.MathUtils.lerp(0.10, -0.30, smoothStep(0.15, 0.95, u));
        } else if (p < 0.78) {
          // Phase 3: Crisp toe-off lift behind tail & recovery knee flex
          const u = smoothStep(0.58, 0.78, p);
          px = THREE.MathUtils.lerp(pushSideX, pushSideX * 0.84, u);
          pz = THREE.MathUtils.lerp(pushBackZ, -0.28 * hSc, u);
          py = THREE.MathUtils.lerp(this.ankleToSole + 0.026, deckY + 0.088, u);
          pAnk = THREE.MathUtils.lerp(-0.28, 0.04, u);
        } else {
          // Phase 4: Fluid 1-step return directly onto rear bolts/tail
          const u = smoothStep(0.78, 1.0, p);
          px = THREE.MathUtils.lerp(pushSideX * 0.84, backAnkleX, u);
          pz = THREE.MathUtils.lerp(-0.28 * hSc, backAnkleZ, u);
          py = THREE.MathUtils.lerp(deckY + 0.088, deckY + 0.002, u);
          pAnk = THREE.MathUtils.lerp(0.04, 0, u);
        }
        _skTgtBack.set(px, py, pz);
        tgtAnkleBack = pAnk;
        // Front foot planted straight over front bolts bearing 100% weight!
        _skTgtFront.set(-stSign * 0.015 * pushEnv, deckY, THREE.MathUtils.lerp(frontAnkleZ, 0.165, pushEnv));
        tgtAnkleFront = 0.04 * pushStroke;
        pushStrideNorm = THREE.MathUtils.clamp((pz + 0.02) / (0.36 * hSc), -1, 1);
      } else {
        // ---- AUTHENTIC 4-PHASE MONGO PUSH (Back foot planted on rear bolts, Front foot pushes on heel-side!) ----
        const mongoSideX = -stSign * 0.25 * hSc; // Left heel-side (+X) for Regular, Right (-X) for Goofy -> anatomical hip alignment!
        const mongoFwdZ = 0.37 * hSc;
        const mongoBackZ = -0.28 * hSc;
        let px = frontAnkleX;
        let py = deckY;
        let pz = frontAnkleZ;
        let pAnk = 0;
        if (p < 0.20) {
          // Phase 1: Step front foot off nose & reach far forward beside front truck
          const u = smoothStep(0.0, 0.20, p);
          px = THREE.MathUtils.lerp(frontAnkleX, mongoSideX, u);
          pz = THREE.MathUtils.lerp(frontAnkleZ, mongoFwdZ, u);
          py = THREE.MathUtils.lerp(deckY + 0.01, this.ankleToSole + 0.006, u) + Math.sin(u * Math.PI) * 0.045;
          pAnk = u * 0.18;
        } else if (p < 0.56) {
          // Phase 2: Heel-side asphalt strike & drive backward past front truck!
          const u = (p - 0.20) / 0.36;
          px = mongoSideX * (1.0 + Math.sin(u * Math.PI) * 0.08);
          pz = THREE.MathUtils.lerp(mongoFwdZ, mongoBackZ, u);
          py = this.ankleToSole + 0.002 + smoothStep(0.74, 1.0, u) * 0.024;
          pAnk = THREE.MathUtils.lerp(0.12, -0.28, smoothStep(0.15, 0.95, u));
        } else if (p < 0.78) {
          // Phase 3: Lift off ground & swing front foot back forward toward nose
          const u = smoothStep(0.56, 0.78, p);
          px = THREE.MathUtils.lerp(mongoSideX, mongoSideX * 0.80, u);
          pz = THREE.MathUtils.lerp(mongoBackZ, 0.10 * hSc, u);
          py = THREE.MathUtils.lerp(this.ankleToSole + 0.026, deckY + 0.092, u);
          pAnk = THREE.MathUtils.lerp(-0.24, 0.08, u);
        } else {
          // Phase 4: Step back onto front bolts (2-step mongo recovery!)
          const u = smoothStep(0.78, 1.0, p);
          px = THREE.MathUtils.lerp(mongoSideX * 0.80, frontAnkleX, u);
          pz = THREE.MathUtils.lerp(0.10 * hSc, frontAnkleZ, u);
          py = THREE.MathUtils.lerp(deckY + 0.092, deckY, u);
          pAnk = THREE.MathUtils.lerp(0.08, 0, u);
        }
        _skTgtFront.set(px, py, pz);
        tgtAnkleFront = pAnk;
        // Back foot stays firmly anchored on rear bolts bearing full weight!
        _skTgtBack.set(stSign * 0.015 * pushEnv, deckY + 0.002, THREE.MathUtils.lerp(backAnkleZ, -0.195, pushEnv));
        tgtAnkleBack = 0.08 * pushStroke;
        pushStrideNorm = THREE.MathUtils.clamp((pz - 0.05) / (0.33 * hSc), -1, 1);
      }
    } else if (isAir) {
      const isNollie = Boolean(phys.xlIsNollie);
      const isFlip = !phys.trickCaught && (Math.abs(phys.targetRoll) > 0.5 || Math.abs(phys.boardRollVel || 0) > 1.0);
      const isShuv = !phys.trickCaught && (Math.abs(phys.skateShuvSteps || 0) > 0 || Math.abs(phys.targetYaw) > 0.5);
      // Lock feet IMMEDIATELY onto boardPivot bolts once caught OR on boned straight Ollies/Nollies!
      // On L3 / R3 single-foot catch, the catching foot stomps onto the bolts first while the trailing foot settles right behind!
      if ((phys.trickCaught && phys.airTime > 0.10) || (!isFlip && !isShuv && trickT > 0.28)) {
        feetInBoardSpace = true;
        const stompFlex = phys.grabAmt * 0.04;
        const catchLag = (phys.skateCatchTimer > 0 && phys.skateCatchTimer < 0.16)
          ? (1.0 - smoothStep(0.02, 0.14, phys.skateCatchTimer))
          : 0;
        const frontLagY = (phys.catchFoot === 'BACK') ? (catchLag * 0.095) : 0;
        const backLagY = (phys.catchFoot === 'FRONT') ? (catchLag * 0.095) : 0;
        _skTgtFront.set(frontAnkleX, deckY + stompFlex + frontLagY, frontAnkleZ);
        _skTgtBack.set(backAnkleX, deckY + stompFlex + backLagY, backAnkleZ);
        tgtAnkleFront = -0.05 + frontLagY * 1.4;
        tgtAnkleBack = -0.05 + backLagY * 1.4;
      } else {
        feetInBoardSpace = false;
        // Authentic 10-frame Skater XL Ollie/Nollie + Nuanced Flick Direction/Intensity + Variable-Depth Shuvit Scoop:
        //   - Diagonal-forward flick (skateFlickDirY > 0) extends front foot further past the nose (boned ninja-kick!)
        //   - Harder flick (skateFlickIntensity) sharpens kick reach & ankle snap
        //   - Deeper Shuvit scoop (skateScoopDepth) sweeps back foot noticeably further!
        const flickDir = phys.skateFlipDir ? (-phys.skateFlipDir * footSign) : Math.sign(phys.targetRoll || phys.boardRollVel || 1);
        const shuvDir = phys.skateShuvSteps ? (Math.sign(phys.skateShuvSteps) * footSign) : Math.sign(phys.targetYaw || -1);
        const flickFwdDiag = THREE.MathUtils.clamp(phys.skateFlickDirY || 0, -0.45, 1.0);
        const flickInt = THREE.MathUtils.clamp(phys.skateFlickIntensity || 1.0, 0.60, 1.55);
        const scoopScale = THREE.MathUtils.clamp(phys.skateScoopDepth || 1.0, 0.55, 1.65);
        const flickPeak = isFlip ? Math.sin(smoothStep(0.08, 0.58, trickT) * Math.PI) : 0;
        const scoopPeak = isShuv ? Math.sin(smoothStep(0.02, 0.38, trickT) * Math.PI) : 0;
        const popSnapPeak = trickT < 0.22 ? Math.sin((trickT / 0.22) * Math.PI) : 0;
        const ankleDrag = smoothStep(0.05, 0.34, trickT) * (1 - smoothStep(0.45, 0.72, trickT));
        const boneForward = smoothStep(0.24, 0.62, trickT) * (1 - smoothStep(0.75, 1.0, trickT));
        const grabTuck = phys.grabAmt * 0.14;
        const dragTuck = smoothStep(0.02, 0.34, trickT) * 0.21 + airApex * 0.13 + grabTuck;
        const popTuck = smoothStep(0.18, 0.54, trickT) * 0.19 + airApex * 0.12 + grabTuck;
        const flickLatReach = (0.13 + 0.045 * flickInt) * (1.0 - Math.max(0, flickFwdDiag) * 0.22);
        const flickFwdReach = (0.12 + Math.max(0, flickFwdDiag) * 0.18) * (0.76 + 0.24 * flickInt);
        const flickLiftAdd = Math.max(0, flickFwdDiag) * 0.045 * flickPeak;
        const scoopLatReach = 0.135 * scoopScale;
        const scoopBackReach = 0.055 * scoopScale;

        if (isNollie) {
          _skTgtFront.set(
            frontAnkleX + scoopPeak * shuvDir * scoopLatReach,
            deckY - popSnapPeak * 0.08 + popTuck,
            frontAnkleZ + popSnapPeak * 0.06 + scoopPeak * scoopBackReach
          );
          tgtAnkleFront = -popSnapPeak * 0.44 + scoopPeak * (0.18 * scoopScale);

          _skTgtBack.set(
            backAnkleX - flickPeak * flickDir * flickLatReach,
            deckY + dragTuck + flickLiftAdd,
            backAnkleZ - 0.03 - flickPeak * flickFwdReach - ankleDrag * 0.06 - boneForward * 0.06
          );
          tgtAnkleBack = flickPeak * (0.32 + 0.12 * flickInt) + ankleDrag * 0.42 - boneForward * 0.14;
        } else {
          _skTgtFront.set(
            frontAnkleX - flickPeak * flickDir * flickLatReach,
            deckY + dragTuck + flickLiftAdd,
            frontAnkleZ + 0.03 + flickPeak * flickFwdReach + ankleDrag * 0.06 + boneForward * 0.06
          );
          tgtAnkleFront = flickPeak * (0.32 + 0.12 * flickInt) + ankleDrag * 0.42 - boneForward * 0.14;

          _skTgtBack.set(
            backAnkleX + scoopPeak * shuvDir * scoopLatReach,
            deckY - popSnapPeak * 0.08 + popTuck,
            backAnkleZ - popSnapPeak * 0.06 - scoopPeak * scoopBackReach
          );
          tgtAnkleBack = -popSnapPeak * 0.44 - scoopPeak * (0.20 * scoopScale);
        }
      }
    }

    let boardWorldQ = null;
    if (feetInBoardSpace) {
      this.boardPivot.updateMatrixWorld(true);
      this.boardPivot.getWorldQuaternion(_skBoardQ);
      boardWorldQ = _skBoardQ;
      _skTgtFront.applyMatrix4(this.boardPivot.matrixWorld);
      this.slopeGroup.worldToLocal(_skTgtFront);
      _skTgtBack.applyMatrix4(this.boardPivot.matrixWorld);
      this.slopeGroup.worldToLocal(_skTgtBack);
    }

    const tgtFootL = sw ? _skTgtBack : _skTgtFront;
    const tgtFootR = sw ? _skTgtFront : _skTgtBack;
    const tgtAnkleL = sw ? tgtAnkleBack : tgtAnkleFront;
    const tgtAnkleR = sw ? tgtAnkleFront : tgtAnkleBack;

    const rate = isAir ? 24 : 16;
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

    const pushTwist = pushing ? (pushStrideNorm * (isMongo ? -0.16 : 0.16) * stSign * pushEnv) : 0;
    const spineTwist = -this.sm.stanceYaw * 0.14 - phys.carveLean * 0.18 + this.sprTwist * 0.92 + pushTwist;
    const spineFlex = this.sm.torsoPitch * 0.50;
    addLocalBoneEuler(B.Spine, spineFlex * 0.40, spineTwist * 0.34, this.sm.torsoRoll * 0.22);
    addLocalBoneEuler(B.Spine1, spineFlex * 0.35, spineTwist * 0.34, this.sm.torsoRoll * 0.16);
    addLocalBoneEuler(B.Spine2, spineFlex * 0.25 + breath, spineTwist * 0.32, this.sm.torsoRoll * 0.08);

    // Calibrated symmetrical Clavicle shrug & reach animation!
    const clavRaise = (isManual || isGrind ? 0.10 : 0) + phys.grabAmt * 0.09 + (bailing ? 0.18 : 0) + (isMongo ? 0.05 * pushEnv : 0);
    const clavProt = THREE.MathUtils.clamp((phys.carveLean || 0) * 0.06 + this.sprArmSway * 0.14, -0.14, 0.14);
    this._applyClavicles(clavRaise, clavProt, -clavProt);

    // Lively, non-rigid Skateboarder head: leads carves & air spins, spots flips/grinds/landings, natural micro-sway!
    const fakieLookSkate = phys.isFakie ? -stSign * 0.90 : 0;
    const skateSpinSpot = isAir ? THREE.MathUtils.clamp((phys.airYawVel || 0) * 0.085, -0.56, 0.56) : 0;
    const aliveGazeYaw = Math.sin(tNow * 1.55) * 0.048 + Math.sin(tNow * 3.2) * 0.018;
    const aliveGazePitch = Math.cos(tNow * 2.05) * 0.032;
    const aliveGazeRoll = Math.sin(tNow * 1.85 + 0.9) * 0.035;
    const pushStepGlance = pushing ? (smoothStep(0.70, 0.92, phys.pushPhase) * (1.0 - smoothStep(0.92, 1.0, phys.pushPhase)) * 0.16) : 0;
    const boardWatchPitch = phys.crouchAmt * 0.26
      + (isAir && !phys.trickCaught ? 0.34 : 0)
      + (isGrind ? 0.22 : 0)
      + (isManual ? 0.16 : 0)
      + pushStepGlance
      + phys.grabAmt * 0.20;
    const headYaw = -this.sm.stanceYaw * 0.84 - phys.carveLean * 0.42 + skateSpinSpot - this.sprTwist * 0.35 + fakieLookSkate + aliveGazeYaw;
    const headPitch = -0.06 - this.sm.torsoPitch * 0.46 + boardWatchPitch + this.sprHeadPitch * 1.25 + aliveGazePitch + (bailing ? 0.35 : 0);
    const headRoll = this.sprHeadRoll * 1.15 - (phys.rollAngle || 0) * 0.38 + aliveGazeRoll;
    addLocalBoneEuler(B.Neck, headPitch * 0.42, headYaw * 0.46, headRoll * 0.45);
    addLocalBoneEuler(B.Head, headPitch * 0.58, headYaw * 0.54, headRoll * 0.55);

    this.root.updateMatrixWorld(true);

    // Solve Leg IK onto board-locked or pushing feet (per-leg anatomical knee poles during push!)
    _skFootLW.copy(this.sm.footL).applyMatrix4(this.slopeGroup.matrixWorld);
    _skFootRW.copy(this.sm.footR).applyMatrix4(this.slopeGroup.matrixWorld);
    const basePoleX = Math.sin(this.sm.stanceYaw) * 0.90;
    const basePoleZ = Math.cos(this.sm.stanceYaw) * 0.45;
    _skKneePoleL.set(
      THREE.MathUtils.lerp(basePoleX, 0.18, pushEnv),
      THREE.MathUtils.lerp(0.16, 0.22, pushEnv),
      THREE.MathUtils.lerp(basePoleZ, 0.96, pushEnv)
    ).applyQuaternion(this.slopeGroup.quaternion).normalize();
    _skKneePoleR.set(
      THREE.MathUtils.lerp(basePoleX, -0.18, pushEnv),
      THREE.MathUtils.lerp(0.16, 0.22, pushEnv),
      THREE.MathUtils.lerp(basePoleZ, 0.96, pushEnv)
    ).applyQuaternion(this.slopeGroup.quaternion).normalize();

    const footYawL = sw ? backFootYaw : frontFootYaw;
    const footYawR = sw ? frontFootYaw : backFootYaw;
    this._solveLegIK('Left', _skFootLW, _skKneePoleL, footYawL, false, this.sm.anklePitchL, boardWorldQ);
    this._solveLegIK('Right', _skFootRW, _skKneePoleR, footYawR, false, this.sm.anklePitchR, boardWorldQ);

    // ---- NATURAL SHOULDER-RELATIVE LOOSE SKATE ARMS (ZERO-GC!) ----
    B.LeftArm.getWorldPosition(_skShLW);
    B.RightArm.getWorldPosition(_skShRW);
    const shL = this.slopeGroup.worldToLocal(_skShLW);
    const shR = this.slopeGroup.worldToLocal(_skShRW);

    const chestX = Math.sin(this.sm.stanceYaw);
    const chestZ = Math.cos(this.sm.stanceYaw);
    const sideLX = Math.cos(this.sm.stanceYaw);
    const sideLZ = -Math.sin(this.sm.stanceYaw);

    const idleWaveL = Math.sin(tNow * 2.45) * 0.044 + Math.sin(tNow * 5.2) * 0.018;
    const idleWaveR = Math.sin(tNow * 2.45 + 1.95) * 0.044 + Math.sin(tNow * 5.2 + 1.2) * 0.018;
    const speedSwing = !isAir && !pushing ? Math.sin(tNow * 4.4) * Math.min(0.075, spd * 0.011) : 0;
    const grindWobble = (isGrind || isManual) ? (Math.sin(tNow * 6.8) * 0.065 + (phys.grindBalance || phys.manualBalance || 0) * 0.09) : 0;

    // 10-Frame Ollie & Contralateral Push / Mongo Arm Choreography:
    //   - Regular Push: opposite arm swings forward as back leg drives back (natural running counterbalance!)
    //   - Mongo Push: wider balance arms + contralateral swing opposing the pushing front leg!
    const crouchCoil = Math.max(phys.crouchAmt, Math.max(0, -bodyPump));
    const balRaise = (isManual ? 0.85 : 0) + (isGrind ? 1.0 : 0) + popSnap * 1.25 + airApex * 0.82;
    // Contralateral sign: Left arm moves WITH right leg (+stride) and OPPOSITE left leg (-stride)!
    const leftLegPushes = isMongo ? !sw : sw;
    const armPushL = pushing ? (leftLegPushes ? -pushStrideNorm : pushStrideNorm) * pushEnv : 0;
    const armPushR = -armPushL;
    // Relaxed bent-elbow push arms (Regular stays compact & natural; Mongo flares slightly wider for rear-truck balance!)
    const pushArmOut = isMongo ? (0.04 * pushEnv) : (pushing ? (-0.05 * pushEnv) : 0);
    const pushArmUp = isMongo ? (0.04 * pushEnv) : (pushing ? (-0.02 * pushEnv) : 0);
    const sway = this.sprArmSway * 1.35;
    const dropFollow = this.sprArmDrop * 0.90;

    const lOut = 0.17 + pushArmOut + balRaise * 0.24 + Math.abs(sway) * 0.30 - crouchCoil * 0.12 + Math.abs(grindWobble) * 0.36 + (bailing ? 0.20 : 0);
    const lFwd = 0.11 + crouchCoil * 0.22 + (pushing ? (armPushL * 0.21) : speedSwing) + sway * 0.58 + grindWobble + (bailing ? 0.22 : 0);
    const lUp  = -0.35 + pushArmUp + dropFollow - crouchCoil * 0.11 + balRaise * 0.29 + Math.max(0, armPushL) * 0.09 + idleWaveL + phys.carveLean * 0.11 + grindWobble * 0.55 + (bailing ? 0.25 : 0);

    const rOut = 0.17 + pushArmOut + balRaise * 0.24 + Math.abs(sway) * 0.30 - crouchCoil * 0.12 + Math.abs(grindWobble) * 0.36 + (bailing ? 0.20 : 0);
    const rFwd = 0.09 + crouchCoil * 0.22 + (pushing ? (armPushR * 0.21) : -speedSwing) - sway * 0.58 - grindWobble + (bailing ? 0.22 : 0);
    const rUp  = -0.36 + pushArmUp + dropFollow - crouchCoil * 0.11 + balRaise * 0.29 + Math.max(0, armPushR) * 0.09 + idleWaveR - phys.carveLean * 0.11 - grindWobble * 0.55 + (bailing ? 0.25 : 0);

    _skHandL.set(shL.x + sideLX * lOut + chestX * lFwd, shL.y + lUp, shL.z + sideLZ * lOut + chestZ * lFwd);
    _skHandR.set(shR.x - sideLX * rOut + chestX * rFwd, shR.y + rUp, shR.z - sideLZ * rOut + chestZ * rFwd);

    const maxNaturalReach = (this.armL1 + this.armL2) * 0.945;
    _vA.subVectors(_skHandL, shL);
    let dA = _vA.length();
    if (dA > maxNaturalReach) _skHandL.copy(shL).addScaledVector(_vA, maxNaturalReach / dA);
    _vA.subVectors(_skHandR, shR);
    dA = _vA.length();
    if (dA > maxNaturalReach) _skHandR.copy(shR).addScaledVector(_vA, maxNaturalReach / dA);

    // Stance-Aware Board Grab IK (INDY / MELON / NOSEGRAB / TAILGRAB!)
    if (phys.grabAmt > 0.02 && !bailing) {
      const gType = phys.grabType || '';
      let gx = 0, gy = 0.11, gz = 0.02;
      let useRightHand = true;
      if (gType === 'NOSEGRAB') {
        gx = 0; gy = 0.13; gz = 0.34;
        useRightHand = sw; // Front hand grabs nose!
      } else if (gType === 'TAILGRAB') {
        gx = 0; gy = 0.13; gz = -0.34;
        useRightHand = !sw; // Back hand grabs tail!
      } else if (gType === 'INDY GRAB') {
        // Back hand grabs toe-side edge between feet
        gx = sw ? 0.105 : -0.105; gy = 0.11; gz = 0.02;
        useRightHand = !sw;
      } else {
        // MELON GRAB: Front hand reaches across/behind to heel-side edge!
        gx = sw ? -0.105 : 0.105; gy = 0.11; gz = 0.02;
        useRightHand = sw;
      }
      _skGrabW.set(gx, gy, gz).applyMatrix4(this.boardPivot.matrixWorld);
      this.slopeGroup.worldToLocal(_skGrabW);
      if (useRightHand) {
        _skHandR.lerp(_skGrabW, phys.grabAmt);
        _skHandL.y += phys.grabAmt * 0.20;
        _vA.subVectors(_skHandL, shL);
        dA = _vA.length();
        if (dA > maxNaturalReach) _skHandL.copy(shL).addScaledVector(_vA, maxNaturalReach / dA);
      } else {
        _skHandL.lerp(_skGrabW, phys.grabAmt);
        _skHandR.y += phys.grabAmt * 0.20;
        _vA.subVectors(_skHandR, shR);
        dA = _vA.length();
        if (dA > maxNaturalReach) _skHandR.copy(shR).addScaledVector(_vA, maxNaturalReach / dA);
      }
    }

    if (this.sm.handL.lengthSq() < 0.001) {
      this.sm.handL.copy(_skHandL);
      this.sm.handR.copy(_skHandR);
    } else {
      smoothVec3(this.sm.handL, _skHandL, isAir ? 11.5 : 8.5, hdt);
      smoothVec3(this.sm.handR, _skHandR, isAir ? 11.5 : 8.5, hdt);
    }

    _skHandLW.copy(this.sm.handL).applyMatrix4(this.slopeGroup.matrixWorld);
    _skHandRW.copy(this.sm.handR).applyMatrix4(this.slopeGroup.matrixWorld);

    _skElbowL.set(sideLX * 0.72 - chestX * 0.58, -0.38, sideLZ * 0.72 - chestZ * 0.58).applyQuaternion(this.slopeGroup.quaternion).normalize();
    _skElbowR.set(-sideLX * 0.72 - chestX * 0.58, -0.38, -sideLZ * 0.72 - chestZ * 0.58).applyQuaternion(this.slopeGroup.quaternion).normalize();

    const grabCurlL = (phys.grabAmt > 0.2 && ((phys.grabType === 'MELON GRAB' && !sw) || (phys.grabType === 'NOSEGRAB' && !sw) || (phys.grabType === 'INDY GRAB' && sw) || (phys.grabType === 'TAILGRAB' && sw))) ? 0.85 : (isAir ? 0.18 : 0.30);
    const grabCurlR = (phys.grabAmt > 0.2 && ((phys.grabType === 'INDY GRAB' && !sw) || (phys.grabType === 'TAILGRAB' && !sw) || (phys.grabType === 'MELON GRAB' && sw) || (phys.grabType === 'NOSEGRAB' && sw))) ? 0.85 : (isAir ? 0.18 : 0.30);
    this._solveArmIK('Left', _skHandLW, _skElbowL, null, grabCurlL, false);
    this._solveArmIK('Right', _skHandRW, _skElbowR, null, grabCurlR, false);
  }

  // ============================================================================
  // NATURAL BIPEDAL ON-FOOT WALKING / JOGGING / JUMP ANIMATION (ZERO-GC!)
  // ============================================================================
  _updateWalkPose(dt, phys) {
    this._resetBonesFast();
    const B = this.bones;
    const tNow = this._animTime;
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

    _skFootLW.set(0.105, this.ankleToSole + liftL, strideSinL * strideLen).applyMatrix4(this.slopeGroup.matrixWorld);
    _skFootRW.set(-0.105, this.ankleToSole + liftR, strideSinR * strideLen).applyMatrix4(this.slopeGroup.matrixWorld);
    _skKneePoleL.set(0, 0.12, 1).applyQuaternion(this.slopeGroup.quaternion).normalize();
    this._solveLegIK('Left', _skFootLW, _skKneePoleL, 0, true, liftL * 0.8);
    this._solveLegIK('Right', _skFootRW, _skKneePoleL, 0, true, liftR * 0.8);

    B.LeftArm.getWorldPosition(_skShLW);
    B.RightArm.getWorldPosition(_skShRW);
    const shL = this.slopeGroup.worldToLocal(_skShLW);
    const shR = this.slopeGroup.worldToLocal(_skShRW);
    const armSwing = 0.22 * Math.min(1.25, moveAmt);
    _skHandLW.set(shL.x + 0.09, shL.y - 0.42 + Math.abs(strideSinR) * 0.05, shL.z + 0.04 + strideSinR * armSwing).applyMatrix4(this.slopeGroup.matrixWorld);
    _skHandRW.set(shR.x - 0.09, shR.y - 0.42 + Math.abs(strideSinL) * 0.05, shR.z + 0.04 + strideSinL * armSwing).applyMatrix4(this.slopeGroup.matrixWorld);
    _skElbowL.set(0.35, -0.30, -0.88).applyQuaternion(this.slopeGroup.quaternion).normalize();
    _skElbowR.set(-0.35, -0.30, -0.88).applyQuaternion(this.slopeGroup.quaternion).normalize();
    this._solveArmIK('Left', _skHandLW, _skElbowL, null, 0.25, false);
    this._solveArmIK('Right', _skHandRW, _skElbowR, null, 0.25, false);
  }

  // ============================================================================
  // REALISTIC BMX / MTB / FIXIE ANIMATION (ZERO-GC, GEOMETRY-SCALED, CLAVICLES!)
  // ============================================================================
  _applyBmxSpinePose(phys, hipYVal, torsoPitchVal, breath, isAir, isGrind, isManual, bailing, td, tdDir, lb, lbDir, dumped, whipHover, nh, oh, ohSide, tb, tbDir, pedalSprint, crankCos, xupDir, xupAmt, xupOver, mtbSuspDrop) {
    const B = this.bones;
    this._resetBonesFast();

    const invAmt = phys.bmxInvert || 0;
    const invSide = phys.bmxInvertDir || 1;
    if (B.Hips) {
      const dropFromRest = this.restHipWorldY - (hipYVal + breath);
      B.Hips.position.y = this.hipsRestLocalY - dropFromRest / this.modelScale;
      const hipRoll = (isGrind ? -phys.grindBalance * 0.12 : 0) + this.sprRoll * (dumped > 0.2 ? 0.04 : 0.14);
      const hipTwistMomentum = this.sprTwist * (dumped > 0.2 ? 0.06 : 0.22);
      addLocalBoneEuler(B.Hips, torsoPitchVal * 0.62, td * 0.16 * tdDir + lb * 0.24 * lbDir - invAmt * 0.12 * invSide + pedalSprint * crankCos * 0.08 + hipTwistMomentum, hipRoll);
    }

    const fakieLook = phys.isFakie ? 0.48 : 0;
    const turnLook = -phys.carveLean * 0.24;
    const xupTwist = xupDir * (xupAmt * 0.24 + xupOver * 0.28);
    // Pro 9-frame Barspin upper-torso follow-through twist (follows throw hand across belly, counter-turns into catch!)
    let barSpinTwist = 0;
    const barSpinNow = !bailing && Math.abs(phys.bmxBarSpin || 0) > 0.08 && !phys.trickCaught;
    if (barSpinNow) {
      const bp = ((Math.abs(phys.bmxBarSpin || 0) % (Math.PI * 2)) / (Math.PI * 2));
      const bCw = (phys.bmxTargetBarSpin || phys.bmxBarSpin) < 0;
      const bDir = bCw ? 1 : -1; // CW: right hand throws toward left (+Y spine twist)
      const throwTw = Math.sin(THREE.MathUtils.clamp(bp / 0.44, 0, 1) * Math.PI) * 0.24;
      const catchTw = -Math.sin(THREE.MathUtils.clamp((bp - 0.62) / 0.36, 0, 1) * Math.PI) * 0.14;
      barSpinTwist = bDir * (throwTw + catchTw);
    }
    // Dumped 360: clean athletic upper-shoulder lead (keeps BOTH hands locked flush at ~85% while head spots over leading shoulder!)
    const dumpedSpinTwist = dumped * Math.sign(phys.airYawVel || 1) * 0.20;
    // Turndown: upper torso twists cleanly WITH the turned bars (+tdDir) while lying low over the stem so BOTH arms reach naturally in front of chest!
    const turndownTwist = td * 0.30 * tdDir;
    // Lookback: clean spine twist aligning shoulders with turned bars & rear wheel!
    const lookbackTwist = lb * 0.44 * lbDir;
    // Invert: slight shoulder alignment toward upper/lower grips (-invSide)
    const invTwist = -invAmt * 0.14 * invSide;
    // Tailwhip natural shoulder pumping follow-through (keeps both arms <= 92% as bars twist during hula-hoop orbit!)
    const whipPumpTwist = whipHover * (phys.whipBarTwist || 0) * 0.90;
    // Toboggan: gentle counter-twist (-tbDir) keeps seat-grab arm ~90% & bar arm clean ~55%!
    const trickTwist = -tb * 0.04 * tbDir + oh * 0.22 * ohSide + turndownTwist + lookbackTwist + invTwist + dumpedSpinTwist + barSpinTwist + whipPumpTwist + this.sprTwist * (dumped > 0.2 ? 0.14 : 0.82);
    const spineFlex = torsoPitchVal * 0.38;
    const spineRoll = this.sprRoll * (dumped > 0.2 ? 0.04 : 0.28);
    addLocalBoneEuler(B.Spine, spineFlex * 0.40, fakieLook * 0.22 - pedalSprint * crankCos * 0.06 + (xupTwist + trickTwist) * 0.28, spineRoll);
    addLocalBoneEuler(B.Spine1, spineFlex * 0.35, fakieLook * 0.22 + (xupTwist + trickTwist) * 0.36, spineRoll * 0.85);
    addLocalBoneEuler(B.Spine2, spineFlex * 0.25 + breath, fakieLook * 0.16 + (xupTwist + trickTwist) * 0.36, spineRoll * 0.65);

    // Calibrated symmetrical Clavicle shrug & reach coupling (pumps, landings, MTB fork, X-Up, High-V Tuck No-Hander, Spin Follow-Through!)
    const clavLoad = THREE.MathUtils.clamp(-this.sprHipY * 0.44 + mtbSuspDrop * 1.15 + (isManual ? -0.10 : 0) + nh * 0.20 + (bailing ? 0.22 : 0), -0.16, 0.25);
    const clavAsym = THREE.MathUtils.clamp(xupTwist * 0.20 + (phys.carveLean || 0) * 0.06 + this.sprTwist * 0.22, -0.24, 0.24);
    this._applyClavicles(clavLoad, clavAsym, -clavAsym);

    // Lively, World-Horizon-Stabilized BMX Head:
    //   - Properly counter-rolls AND yaw-projects against charPivot tilt so head NEVER cranks sideways or stares at the sky
    //     on Cruising, Manuals, Barspins, Tuck No Handers, Inverts, Turndowns, Lookbacks, Toboggans, or Dumped 360s!
    const tHead = this._animTime || 0;
    const bmxSpinSpot = isAir ? THREE.MathUtils.clamp((phys.airYawVel || 0) * (dumped > 0.2 ? 0.045 : 0.065), -0.45, 0.45) : 0;
    const bmxBarWatch = barSpinNow ? 0.38 : 0;
    const bmxAliveYaw = Math.sin(tHead * 1.50) * 0.036 + Math.sin(tHead * 3.1) * 0.012;
    const bmxAlivePitch = Math.cos(tHead * 1.95) * 0.022;
    const bmxAliveRoll = Math.sin(tHead * 1.80 + 0.7) * 0.020;

    // Measure how much charPivot is pitched nose-up (+Y of forward axis) and rolled around +Z (-X of up axis -> true signed +Z roll!)
    _skTmp3.set(0, 0, 1).applyQuaternion(this.charPivot.quaternion);
    const charNoseUpPitch = Math.asin(THREE.MathUtils.clamp(_skTmp3.y, -0.85, 0.85));
    _skTmp2.set(0, 1, 0).applyQuaternion(this.charPivot.quaternion);
    const charRollTilt = Math.atan2(-_skTmp2.x, Math.max(0.25, _skTmp2.y));

    const headYaw = THREE.MathUtils.clamp(
      (-phys.carveLean * 0.44)
      + bmxSpinSpot
      + fakieLook
      - xupTwist * 0.65
      - td * 0.28 * tdDir
      + lb * 0.60 * lbDir
      + invAmt * 0.10 * invSide
      + dumped * Math.sign(phys.airYawVel || 1) * 0.34
      - (-tb * 0.05 * tbDir + oh * 0.22 * ohSide + whipPumpTwist + this.sprTwist * (dumped > 0.2 ? 0.10 : 0.35)) * 0.40
      + bmxAliveYaw,
      -0.88,
      0.88
    );

    // Yaw-projected horizon roll/pitch stabilization: when head turns sideways (Lookback), torso roll maps cleanly to pitch instead of neck-crank roll!
    const rollStabWeight = (isAir && !bailing) ? (0.72 + invAmt * 0.16 + lb * 0.12) : 0;
    const horizonRollComp = (!isAir && !bailing)
      ? -(phys.rollAngle || 0) * 0.42
      : -charRollTilt * rollStabWeight * Math.cos(headYaw);
    const horizonPitchComp = (isAir && !bailing)
      ? charRollTilt * rollStabWeight * 0.55 * Math.sin(headYaw)
      : 0;

    const headPitch = THREE.MathUtils.clamp(
      -torsoPitchVal * 0.80
      + charNoseUpPitch * 0.86
      + horizonPitchComp
      + this.sprHeadPitch * 0.95
      + (phys.crouchAmt || 0) * 0.14
      + (isManual ? 0.08 : 0)
      + (isGrind ? 0.14 : 0)
      + bmxBarWatch
      + whipHover * 0.54
      + td * 0.24
      + nh * 0.26
      + invAmt * 0.16
      - lb * 0.02
      + dumped * 0.16
      + oh * 0.06
      + bmxAlivePitch
      + (bailing ? 0.30 : 0),
      -0.68,
      0.72
    );
    const headCounterRoll = THREE.MathUtils.clamp(
      horizonRollComp
      + this.sprHeadRoll * (dumped > 0.2 ? 0.15 : 0.75)
      + bmxAliveRoll,
      -0.62,
      0.62
    );
    addLocalBoneEuler(B.Neck, headPitch * 0.45, headYaw * 0.45, headCounterRoll * 0.45);
    addLocalBoneEuler(B.Head, headPitch * 0.55, headYaw * 0.55, headCounterRoll * 0.55);

    // Targeted character-only matrix refresh (avoids traversing all 4 bike variants + sparks on refit!)
    this.charPivot.updateMatrixWorld(true);
  }

  _updateBmxPose(dt, phys) {
    const B = this.bones;
    const hdt = Math.min(dt, 0.04);
    const tNow = this._animTime;
    const isAir = phys.state === 'AIR';
    const isGrind = phys.state === 'GRIND';
    const isManual = phys.state === 'MANUAL';
    const bailing = (phys.bailTimer || 0) > 0;
    const bailEnv = bailing ? smoothStep(0, 0.22, phys.bailTimer) : 0;
    const pedaling = phys.state === 'GROUND' && phys.pushPhase > 0.001 && !phys.isFakie && !bailing;
    const S = this.bmx.activeSpec;

    const td = phys.bmxTurndown || 0;
    const tdDir = phys.bmxTurndownDir || 1;
    const lb = phys.bmxLookback || 0;
    const lbDir = phys.bmxLookbackDir || 1;
    const dumped = isAir ? (phys.bmxDumpedSpin || 0) : 0;
    const inv = phys.bmxInvert || 0;
    const invDir = phys.bmxInvertDir || 1;
    const sup = phys.bmxSuperman || 0;
    const nh = phys.bmxNoHander || 0;
    const oh = phys.bmxOneHander || 0;
    const ohSide = phys.bmxOneHanderSide || 1;
    const tb = phys.bmxToboggan || 0;
    const tbDir = phys.bmxTobogganDir || 1;
    const nf = phys.bmxNoFooter || 0;
    const of = phys.bmxOneFooter || 0;
    const ofSide = phys.bmxOneFooterSide || 1;
    const tuck = phys.tuckAmt || 0;
    const hopT = isAir && !phys.trickCaught ? (phys.bmxHopPhase || 0) : 0;
    const barSpinRaw = !bailing && Math.abs(phys.bmxBarSpin || 0) > 0.03 && !phys.trickCaught;
    let barTargetEnv = 0;
    if (barSpinRaw) {
      const absBar = Math.abs(phys.bmxBarSpin || 0);
      const remBar = Math.abs((phys.bmxTargetBarSpin || 0) - (phys.bmxBarSpin || 0));
      const barIn = smoothStep(0.02, 0.52, absBar);
      const barOut = Math.abs(phys.bmxTargetBarSpin || 0) > 0.1 ? smoothStep(0.0, 0.72, remBar) : 1.0;
      barTargetEnv = barIn * barOut;
    }
    const barEnv = this.sm.init ? smoothScalar(this.sm.barEnv, barTargetEnv, 12.5, hdt) : barTargetEnv;
    this.sm.barEnv = barEnv;
    const barSpinPre = barEnv > 0.02;
    const whipAirActive = !bailing && isAir && Boolean(phys.whipActive && phys.whipMode === 'AIR');
    let whipHover = 0;
    if (whipAirActive) {
      const wDir = phys.whipDir || -1;
      const inE = smoothStep(0.0, 0.065, phys.whipElapsed || 0);
      const remC = Math.abs((wDir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      const outE = phys.whipCatching ? smoothStep(0.04, 0.72, remC) : 1.0;
      whipHover = inE * outE;
    }
    const isOppoWhip = Boolean(whipAirActive && phys.isOppoWhip);
    const fakieLandEnv = (!isAir && !bailing && (phys.fakieLandTimer || 0) > 0)
      ? smoothStep(0, 0.22, phys.fakieLandTimer)
      : 0;

    // 1. High Relaxed Cruising Stance ("ausgangslage") vs Deep Preload, 20-Frame Bunnyhop & Deep 35cm Landing Squash!
    const spdBmx = phys.vel.length();
    const breath = Math.sin(tNow * 2.2) * 0.010;
    const rideBob = !isAir && spdBmx > 0.5
      ? (Math.sin(tNow * 6.5) * 0.011 + Math.sin(tNow * 11.4) * 0.005) * Math.min(1.2, spdBmx / 4.0)
      : Math.sin(tNow * 3.0) * 0.008;
    const crankSin = Math.sin(this.bmx.crankAngle);
    const crankCos = Math.cos(this.bmx.crankAngle);
    const pedalSprint = pedaling ? 1.0 : 0.0;
    const pumpDip = (phys.state === 'GROUND' && phys.groundNormal.y < 0.94 && phys.pumpBoost > 0.05) ? phys.pumpBoost * 0.14 : 0;

    // Couple rider hip absorption directly to live MTB suspension compression!
    const mtbSuspDrop = S.hasSuspension ? ((phys.mtbForkComp || 0) * 0.42 + (phys.mtbRearComp || 0) * 0.55) : 0;

    // 20-frame 2-Stage Bunnyhop COM trajectory:
    //   - Stage 1 (hopT 0..0.34): hips explode UP & shift back as legs extend straight to 100% at liftoff!
    //   - Stage 2 (hopT 0.34..1.0): knees scoop up & hips move back over rear tire on tucked apex!
    const hopStage1Ext = (isAir && !phys.bmxIsNollie && hopT > 0 && hopT < 0.36 && !barSpinPre && !whipHover)
      ? Math.sin((hopT / 0.36) * Math.PI)
      : 0;
    const hopStage2Scoop = (isAir && !phys.bmxIsNollie && hopT >= 0.32 && !barSpinPre && !whipHover)
      ? Math.sin(Math.min(1, (hopT - 0.32) / 0.62) * Math.PI)
      : 0;
    const hopPullBack = isAir && !phys.bmxIsNollie && hopT > 0
      ? (hopStage1Ext * -0.14 - hopStage2Scoop * 0.10)
      : (isAir && phys.bmxIsNollie && hopT > 0 ? Math.sin(hopT * Math.PI) * 0.12 : 0);

    // Authentic straight-arm Manual hang-back (hips super low & back behind rear axle, palms locked flush on grips <= 94%!)
    const manBal = isManual ? (phys.manualBalance || 0) : 0;
    const manualShiftZ = isManual
      ? (phys.manualType === 'MANUAL' ? (-0.095 + manBal * 0.05) : (0.22 - manBal * 0.05))
      : 0;

    const xupAng = phys.bmxXUpAngle || 0;
    const xupAmt = THREE.MathUtils.clamp(Math.abs(xupAng) / Math.PI, 0, 1);
    const xupOver = THREE.MathUtils.clamp((Math.abs(xupAng) - Math.PI) / ((70 * Math.PI) / 180), 0, 1);
    const xupDir = xupAng >= 0 ? 1 : -1;

    const bodyPump = phys.bodyPumpPos || 0;
    const fit = this.bmx.riderFit || { barHeightDelta: 0, reachDelta: 0, bbHeightDelta: 0 };
    const fitBarY = fit.barHeightDelta || 0;
    const fitReach = fit.reachDelta || 0;
    const fitBbY = fit.bbHeightDelta || 0;
    const bikeHeightLift = (this.mode === 'FIXIE' ? 0.11 : (this.mode === 'MTB' ? 0.075 : (this.mode === 'BMX24' ? 0.045 : 0)))
      + fitBarY * 0.34
      + fitBbY * 0.85;
    // Athletic BMX Cruising Stance: butt back behind seat (Z ~ -0.20m), hips ~15cm above seat,
    // torso hinged ~47 deg forward (0.82 rad) with relaxed ~22 deg knee & elbow flex!
    const baseRiderHipY = 0.945 * (this.heightScale || 1.0);
    const tgtHipY = THREE.MathUtils.clamp(
      baseRiderHipY + bikeHeightLift
      - phys.crouchAmt * 0.22
      - mtbSuspDrop
      + bodyPump * (bodyPump < 0 ? 0.20 : 0.09)
      - pumpDip
      - rideBob
      + this.sprHipY * 1.05
      + pedalSprint * (0.03 - Math.abs(crankSin) * 0.042)
      - (isManual ? 0.16 : 0)
      - fakieLandEnv * 0.15
      - (isGrind ? 0.07 : 0)
      + hopStage1Ext * 0.09
      - hopStage2Scoop * 0.12
      - tuck * 0.21
      + dumped * 0.14
      + whipHover * (isOppoWhip ? 0.042 : 0.010)
      + td * 0.15
      - inv * 0.12
      + lb * 0.11
      + sup * 0.18
      + nh * 0.02
      + oh * 0.03
      - tb * 0.20
      + barEnv * 0.035
      - xupAmt * 0.045
      - xupOver * 0.045
      - (bailing ? 0.20 : 0),
      0.60,
      1.32
    );

    const stage1PullZ = (phys.bmxStage1Lift || 0) * -0.10;
    const tgtHipZ = -0.20 + fitReach * 0.55 - fitBarY * 0.14
      + manualShiftZ
      - fakieLandEnv * 0.18
      + stage1PullZ
      - phys.crouchAmt * 0.04
      - Math.min(0, bodyPump) * 0.05
      + hopPullBack
      - tuck * 0.16
      - barEnv * 0.130
      + dumped * 0.18
      + whipHover * (isOppoWhip ? 0.205 : 0.210)
      + td * 0.01
      + inv * 0.06
      + lb * 0.09
      + nh * 0.34
      + pedalSprint * 0.06
      - sup * 0.36
      - tb * 0.18
      - this.sprPitch * 0.10
      + this.sprHipZ * 0.90
      + xupAmt * 0.045 + xupOver * 0.035;
    const cornerHipTrackX = (!isAir && !bailing) ? -Math.sin(phys.rollAngle || 0) * 0.21 : 0;
    const grindBalShiftX = isGrind ? THREE.MathUtils.clamp((phys.grindBalance || 0) * 0.07, -0.08, 0.08) : 0;
    const whipBarRollTrackX = whipHover * -Math.sin(this.bmx.airWhipRoll || 0) * 0.55;
    const tgtHipX = (isAir
      ? phys.bmxTabletop * -0.14 - inv * 0.26 * invDir - lb * 0.12 * lbDir - td * 0.08 * tdDir + tb * 0.06 * tbDir - oh * 0.04 * ohSide + whipBarRollTrackX
      : (cornerHipTrackX + grindBalShiftX)) + pedalSprint * crankCos * 0.055 + this.sprHipX * 0.95;

    // Torso pitch calibrated with athletic BMX hinge baseline (~47 deg forward = 0.82 rad):
    //   - Cruise: ~0.82 rad (~47 deg forward hinge, butt back over rear of seat!)
    //   - Preload crouch: chest dives low near bars (+0.36 -> ~68 deg)
    //   - Tucked Apex: completely horizontal back (+0.48 -> ~75-85 deg!)
    //   - Dumped 360: pencil-straight upright (-0.68 -> ~8 deg!)
    //   - True Turndown: torso folds low & horizontal over turned bars (+0.38 + charPitch 0.32 -> shoulders centered between both grips!)
    //   - Oppo Tailwhip: upright chest clearance above straight front karate kick (-0.20 -> ZERO shirt poke!)
    //   - Manual: pulled back against straight bars (-0.19)
    const tgtTorsoPitch = THREE.MathUtils.clamp(
      0.82
      - fitBarY * 1.65
      + fitReach * 1.15
      + phys.crouchAmt * 0.36
      + mtbSuspDrop * 1.05
      - bodyPump * (bodyPump < 0 ? 0.28 : 0.13)
      + pumpDip * 1.05
      + this.sprPitch * 1.05
      + pedalSprint * 0.10
      - (isManual ? 0.19 : 0)
      - fakieLandEnv * 0.12
      - hopStage1Ext * 0.34
      + hopStage2Scoop * 0.18
      + tuck * 0.48
      - dumped * 0.68
      + td * 0.38
      + lb * 0.04
      + (isOppoWhip ? -whipHover * 0.20 : whipHover * 0.02)
      + barEnv * 0.18
      + nh * 0.06
      - oh * 0.16
      + tb * 0.14
      + sup * 0.38
      - inv * 0.06
      + xupAmt * 0.10
      + xupOver * 0.10
      + bailEnv * 0.28
      + Math.sin(tNow * 3.3) * 0.018,
      0.08,
      1.52
    );
    // Flat 90 deg Tabletop / Invert / Lookback / Turndown: hip-centered torso counter-roll so shoulders align symmetrically with grips!
    const groundCounterRoll = (!isAir && !bailing) ? -(phys.rollAngle || 0) * 0.62 : 0;
    const tgtTorsoRoll = (isAir
      ? -phys.bmxTabletop * 0.62 - inv * 0.86 * invDir - lb * 0.46 * lbDir - td * 0.14 * tdDir + tb * 0.14 * tbDir + oh * 0.12 * ohSide + of * 0.10 * ofSide
      : groundCounterRoll) - pedalSprint * crankCos * 0.085 + this.sprRoll * (dumped > 0.2 ? 0.04 : (isAir ? 0.22 : 0.46)) + Math.sin(tNow * 3.8) * 0.018;

    const wasInit = this.sm.init;
    if (!this.sm.init) {
      this.sm.init = true;
      this.sm.hipY = tgtHipY;
      this.sm.hipShiftX = tgtHipX;
      this.sm.hipShiftZ = tgtHipZ;
      this.sm.torsoPitch = tgtTorsoPitch;
      this.sm.torsoRoll = tgtTorsoRoll;
    } else {
      const trickUrgency = Math.max(barEnv, whipHover);
      const fastPose = 13.5 + trickUrgency * 4.5;
      const fastShift = 12.0 + trickUrgency * 4.5;
      this.sm.hipY = smoothScalar(this.sm.hipY, tgtHipY, fastPose, hdt);
      this.sm.hipShiftX = smoothScalar(this.sm.hipShiftX, tgtHipX, fastShift, hdt);
      this.sm.hipShiftZ = smoothScalar(this.sm.hipShiftZ, tgtHipZ, fastShift, hdt);
      this.sm.torsoPitch = smoothScalar(this.sm.torsoPitch, tgtTorsoPitch, fastShift, hdt);
      this.sm.torsoRoll = smoothScalar(this.sm.torsoRoll, tgtTorsoRoll, 11.5, hdt);
    }

    // Decouple rider body from Tailwhip handlebar orbit, bike-drop & whipRoll/whipPitch oscillation!
    // Keeps rider hovering solidly above bike while allowing natural ~45% shoulder follow so ALL Whip Arms stay <= 93%!
    const airWhipBodyDecouple = whipAirActive ? 0.55 : 0;
    const airWhipDropComp = whipAirActive ? -(this.bmx.airWhipDropY || 0) : 0;
    const airTuckDecoupleY = phys.state === 'AIR' ? (phys.tuckAmt || 0) * 0.16 : 0;

    // Build stable bike orientation (during Air Tailwhip, strip airWhipRoll, -airWhipPitch AND vertical-headtube nose-down pitch
    // so rider stays rock-solid upright in air space while ONLY the bike/headtube pitches & orbits underneath!)
    _skStableQ.copy(this.bmx.tiltPivot.quaternion);
    if (whipAirActive) {
      const noseDownComp = -(phys.boardPitch || 0) * (S.hasSuspension ? 1.0 : 1.15) * 0.90 * whipHover;
      _eul.set(-(this.bmx.airWhipPitch || 0) + noseDownComp, 0, this.bmx.airWhipRoll || 0, 'YXZ');
      _skWhipInvQ.setFromEuler(_eul).invert();
      _skStableQ.multiply(_skWhipInvQ);
    }

    // Build hip-centered rider orientation in stable bike frame:
    // Pivoting charPivot around live hip height (this.sm.hipY) instead of ground y=0 keeps hips anchored at exact
    // (hipShiftX, hipY, hipShiftZ) during 60 deg Turndowns, 95 deg Inverts, Lookbacks, Tuck No Handers & Dumped 360s,
    // while reducing identically (0 offset) for Cruising, Manuals, Barspins & Tailwhips!
    this.charPivot.quaternion.copy(_skStableQ);
    if (sup > 0.01 || td > 0.01 || lb > 0.01 || nh > 0.01 || dumped > 0.01 || inv > 0.01) {
      _eul.set(
        sup * 0.55 + td * 0.32 + lb * 0.08 + nh * 0.50 + dumped * 0.62 + inv * 0.06,
        td * 0.14 * tdDir + lb * 0.18 * lbDir,
        this.sm.torsoRoll,
        'YXZ'
      );
      _qRot.setFromEuler(_eul);
      this.charPivot.quaternion.multiply(_qRot);
    } else if (Math.abs(this.sm.torsoRoll) > 1e-4) {
      _qRot.setFromAxisAngle(_basisZ.set(0, 0, 1), this.sm.torsoRoll);
      this.charPivot.quaternion.multiply(_qRot);
    }

    _skTmp1.set(this.sm.hipShiftX, this.sm.hipY + airWhipDropComp, this.sm.hipShiftZ).applyQuaternion(_skStableQ);
    _skTmp2.set(0, this.sm.hipY, 0).applyQuaternion(this.charPivot.quaternion);
    this.charPivot.position.set(
      _skTmp1.x - _skTmp2.x + this.bmx.tiltPivot.position.x - (phys.whipBarX || 0) * airWhipBodyDecouple,
      _skTmp1.y - _skTmp2.y + this.bmx.tiltPivot.position.y - (phys.whipBarY || 0) * airWhipBodyDecouple - airTuckDecoupleY,
      _skTmp1.z - _skTmp2.z + this.bmx.tiltPivot.position.z - (phys.whipBarZ || 0) * airWhipBodyDecouple
    );

    // Update root + bike world matrices ONCE, then _applyBmxSpinePose updates only charPivot!
    this.root.updateMatrixWorld(true);
    this._applyBmxSpinePose(phys, this.sm.hipY, this.sm.torsoPitch, breath, isAir, isGrind, isManual, bailing, td, tdDir, lb, lbDir, dumped, whipHover, nh, oh, ohSide, tb, tbDir, pedalSprint, crankCos, xupDir, xupAmt, xupOver, mtbSuspDrop);

    // 2. Read EXACT Live World Positions of Pedals & Frame-Aligned Handlebar Grips (zero-GC, zero X-Up wrist twist!)
    this.bmx.tiltPivot.getWorldQuaternion(_skBikeQ);
    this.bmx.leftPedalAnchor.getWorldPosition(_skPedLW);
    this.bmx.rightPedalAnchor.getWorldPosition(_skPedRW);
    this.bmx.getWorldGripTargets(_skGripLW, _skGripRW, _skGripLCW, _skGripRCW, _skBikeQ);

    const footjamActive = !bailing && Boolean(phys.whipActive && phys.whipMode === 'FOOTJAM');
    const whipActive = !bailing && Boolean(phys.whipActive && phys.whipMode === 'AIR');
    const crankFlipActive = !bailing && Math.abs(phys.bmxCrankflip || 0) > 0.10 && !phys.trickCaught;
    const barSpinActive = !bailing && Math.abs(phys.bmxBarSpin) > 0.10 && !phys.trickCaught;
    const baseFeetFree = bailing || whipActive || footjamActive || crankFlipActive || sup >= 0.04 || nf >= 0.04;
    const leftFootLocked = !baseFeetFree && !(of >= 0.04 && ofSide < 0);
    const rightFootLocked = !baseFeetFree && !(of >= 0.04 && ofSide > 0);
    const leftHandLocked = !bailing && !barSpinActive && nh < 0.04 && !(oh >= 0.04 && ohSide < 0) && !(tb >= 0.04 && tbDir < 0);
    const rightHandLocked = !bailing && !barSpinActive && nh < 0.04 && !(oh >= 0.04 && ohSide > 0) && !(tb >= 0.04 && tbDir > 0);

    // 3. Per-limb Dynamic Reach-Safety Clamp
    if ((leftFootLocked || rightFootLocked || leftHandLocked || rightHandLocked) && B.LeftUpLeg && B.RightUpLeg && B.LeftArm && B.RightArm) {
      let adjHipY = this.sm.hipY;
      let adjPitch = this.sm.torsoPitch;
      let needsRefit = false;

      if (leftFootLocked || rightFootLocked) {
        const maxLeg = (this.legL1 + this.legL2) * 0.96;
        let dLeg = 0;
        if (leftFootLocked) { B.LeftUpLeg.getWorldPosition(_vA); dLeg = Math.max(dLeg, _vA.distanceTo(_skPedLW)); }
        if (rightFootLocked) { B.RightUpLeg.getWorldPosition(_vB); dLeg = Math.max(dLeg, _vB.distanceTo(_skPedRW)); }
        if (dLeg > maxLeg) {
          adjHipY -= (dLeg - maxLeg) * 1.15; // Smooth continuous proportional clamp (zero step pop!)
          needsRefit = true;
        }
      }
      if (leftHandLocked || rightHandLocked) {
        const maxArm = (this.armL1 + this.armL2) * 0.96;
        let dArm = 0;
        if (leftHandLocked) { B.LeftArm.getWorldPosition(_vA); dArm = Math.max(dArm, _vA.distanceTo(_skGripLW)); }
        if (rightHandLocked) { B.RightArm.getWorldPosition(_vB); dArm = Math.max(dArm, _vB.distanceTo(_skGripRW)); }
        if (dArm > maxArm) {
          adjPitch = Math.min(1.50, adjPitch + (dArm - maxArm) * 2.8);
          adjHipY = Math.max(0.60, adjHipY - (dArm - maxArm) * 0.35);
          needsRefit = true;
        }
      }
      if (needsRefit) {
        this._applyBmxSpinePose(phys, adjHipY, adjPitch, breath, isAir, isGrind, isManual, bailing, td, tdDir, lb, lbDir, dumped, whipHover, nh, oh, ohSide, tb, tbDir, pedalSprint, crankCos, xupDir, xupAmt, xupOver, mtbSuspDrop);
      }
    }

    // Geometry-scaled heights (works cleanly across 20" BMX, 24" Cruiser, 26" MTB & 700c Fixie with zero clipping!)
    const wheelTopY = S.wheelRadius * 2.0;
    const bbY = S.bbPos[1];
    const barTopY = S.htOrigin.y + (this.mode === 'BMX' ? 0.39 : (this.mode === 'MTB' ? 0.22 : 0.24));

    // 4. Leg Targets (geometry-scaled, Oppo Tailwhip front kick, compact Hop-Whip vs Big-Air Whip!)
    let whipAnkleOffsetL = 0;
    let whipAnkleOffsetR = 0;
    if (bailEnv > 0.01) {
      _skTmp1.set(0.32, bbY + 0.24, -0.18).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.32, bbY + 0.20, -0.22).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skPedLW.lerp(_skTmp1, bailEnv * 0.85);
      _skPedRW.lerp(_skTmp2, bailEnv * 0.85);
    } else if (footjamActive) {
      const dir = phys.whipDir || -1;
      const kickF = phys.whipKickForce || 0;
      const inEnv = THREE.MathUtils.clamp((phys.whipElapsed || 0) / 0.10, 0, 1);
      const remToCatch = Math.abs((dir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      const catchBlend = phys.whipCatching ? THREE.MathUtils.clamp(remToCatch / 0.85, 0, 1) : 1.0;
      const jamBlend = inEnv * catchBlend;
      _skTmp1.set(0.02, wheelTopY + 0.015, S.frontZ - 0.08).applyMatrix4(this.bmx.barSpace.matrixWorld);
      const kickPushX = -dir * 0.24 * kickF;
      _skTmp2.set(-0.18 + kickPushX, bbY + 0.28 + jamBlend * 0.12 - kickF * 0.10, -0.06 - kickF * 0.12).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skPedLW.lerp(_skTmp1, jamBlend);
      _skPedRW.lerp(_skTmp2, jamBlend);
    } else if (whipActive) {
      // 4-PHASE REFERENCE-MATCHED TAILWHIP & OPPO TAILWHIP LEG CHOREOGRAPHY:
      //   Computed in rock-solid upright rider space (B.Hips + charPivot world quat) so feet NEVER wobble
      //   with whipRoll and NEVER chase sideways spinning pedals 100 deg before catch!
      const dir = phys.whipDir || -1;
      const kickF = phys.whipKickForce || 0;
      const hSc = this.heightScale || 1.0;
      const inBlend = smoothStep(0.0, 0.055, phys.whipElapsed || 0);
      const remToCatch = Math.abs((dir * (phys.whipTargetRevs || 1) * Math.PI * 2) - (phys.bmxTailwhip || 0));
      // Strict clearance: BOTH feet stay 100% CLEAR ABOVE spinning frame until frame is within ~41 deg of catch!
      const catchLegOff = phys.whipCatching ? smoothStep(0.14, 0.72, remToCatch) : 1.0;
      const kickLegOff = phys.whipCatching ? smoothStep(0.02, 0.46, remToCatch) : 1.0;
      const catchBlend = inBlend * catchLegOff;
      const kickBlend = inBlend * kickLegOff;

      B.Hips.getWorldPosition(_skWhipOriginW);
      this.charPivot.getWorldQuaternion(_skStableQ);
      const frontIsLeft = (phys.getFootSign ? phys.getFootSign() : 1) > 0;

      if (isOppoWhip) {
        // OPPO TAILWHIP (front foot kicks straight forward & HIGH like ref 138cf00b; back foot tucks compact over top tube!):
        const kickSide = frontIsLeft ? 1 : -1;
        // Front kick foot: crisp straight ~90% forward-outward karate kick (thigh stays cleanly OUTSIDE & BELOW shirt hem -> ZERO shirt poke!), toes flexed up!
        _skTmp1.set(
          kickSide * (0.38 + kickF * 0.05) * hSc,
          (-0.21 + kickF * 0.03) * hSc,
          (0.64 + kickF * 0.05) * hSc
        ).applyQuaternion(_skStableQ).add(_skWhipOriginW);
        // Back catch foot: compact athletic tuck (~100 deg knee) right over seat/top-tube ready to stomp pedal!
        _skTmp2.set(
          -kickSide * 0.13 * hSc,
          -0.20 * hSc,
          -0.22 * hSc
        ).applyQuaternion(_skStableQ).add(_skWhipOriginW);
        if (frontIsLeft) {
          _skPedLW.lerp(_skTmp1, kickBlend);
          _skPedRW.lerp(_skTmp2, catchBlend);
          whipAnkleOffsetL = 0.34 * kickBlend;
        } else {
          _skPedRW.lerp(_skTmp1, kickBlend);
          _skPedLW.lerp(_skTmp2, catchBlend);
          whipAnkleOffsetR = 0.34 * kickBlend;
        }
      } else {
        // NORMAL TAILWHIP (back foot kicks!):
        //   - Hop-Whip (matched to user's Pose Studio 52 deg & 155 deg keyframes!):
        //     52 deg: front leg lifts cleanly to safe side (~65%), back leg kicks long across to safe side (~88%)!
        //     155 deg: BOTH legs extend long & closed together on the safe side (~91%), ready to step onto arriving pedals!
        //   - Big-Air Whip: clean sweeping scissor — kicking leg trails long & back, catch leg poised above frame!
        const catchSide = frontIsLeft ? 1 : -1;
        const kickSide = -catchSide;
        const sideSgn = -dir; // +1 LEFT when dir = -1 (CW), mirrored -1 RIGHT when dir = +1 (CCW)
        const bigAirFrac = smoothStep(0.24, 0.52, phys.airTime || 0);
        const phiDeg = ((Math.abs(phys.bmxTailwhip || 0) % (Math.PI * 2)) * 180) / Math.PI;
        const midFrac = smoothStep(48, 155, phiDeg);

        // Hop-Whip keyframes (52 deg -> 155 deg)
        const hopCatchX = sideSgn * THREE.MathUtils.lerp(0.24, 0.42, midFrac);
        const hopCatchY = THREE.MathUtils.lerp(-0.34, -0.62, midFrac);
        const hopCatchZ = THREE.MathUtils.lerp(-0.26, -0.02, midFrac);

        const hopKickX = sideSgn * THREE.MathUtils.lerp(0.36, 0.40, midFrac);
        const hopKickY = THREE.MathUtils.lerp(-0.56, -0.61, midFrac);
        const hopKickZ = THREE.MathUtils.lerp(0.14, 0.22, midFrac);

        // Big-Air Whip scissor targets
        const bigCatchX = catchSide * 0.13;
        const bigCatchY = -0.36;
        const bigCatchZ = -0.10;

        const bigKickX = kickSide * 0.24 + dir * 0.14 * kickF;
        const bigKickY = -0.24 - 0.04 * kickF;
        const bigKickZ = -0.64 - 0.14 * kickF;

        const catchX = THREE.MathUtils.lerp(hopCatchX, bigCatchX, bigAirFrac) * hSc;
        const catchY = THREE.MathUtils.lerp(hopCatchY, bigCatchY, bigAirFrac) * hSc;
        const catchZ = THREE.MathUtils.lerp(hopCatchZ, bigCatchZ, bigAirFrac) * hSc;
        _skTmp1.set(catchX, catchY, catchZ).applyQuaternion(_skStableQ).add(_skWhipOriginW);

        const kickX = THREE.MathUtils.lerp(hopKickX, bigKickX, bigAirFrac) * hSc;
        const kickY = THREE.MathUtils.lerp(hopKickY, bigKickY, bigAirFrac) * hSc;
        const kickZ = THREE.MathUtils.lerp(hopKickZ, bigKickZ, bigAirFrac) * hSc;
        _skTmp2.set(kickX, kickY, kickZ).applyQuaternion(_skStableQ).add(_skWhipOriginW);

        if (frontIsLeft) {
          _skPedLW.lerp(_skTmp1, catchBlend);
          _skPedRW.lerp(_skTmp2, kickBlend);
          whipAnkleOffsetR = -0.14 * kickBlend * bigAirFrac;
        } else {
          _skPedRW.lerp(_skTmp1, catchBlend);
          _skPedLW.lerp(_skTmp2, kickBlend);
          whipAnkleOffsetL = -0.14 * kickBlend * bigAirFrac;
        }
      }
    } else if (crankFlipActive) {
      const t = Math.min(1, phys.trickTimer / Math.max(0.25, phys.trickDuration));
      const lift = Math.sin(t * Math.PI);
      const kickBack = t < 0.24 ? Math.sin((t / 0.24) * Math.PI) * -0.11 : 0;
      _skTmp1.set(0.19, bbY + 0.20 + lift * 0.17, 0.04 + kickBack).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.19, bbY + 0.20 + lift * 0.17, -0.04 + kickBack).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      const blend = Math.min(1, lift * 1.85);
      _skPedLW.lerp(_skTmp1, blend);
      _skPedRW.lerp(_skTmp2, blend);
    }
    if (!bailing && sup > 0.02) {
      _skTmp1.set(0.15, bbY + 0.64, -1.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.15, bbY + 0.62, -1.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skPedLW.lerp(_skTmp1, sup);
      _skPedRW.lerp(_skTmp2, sup);
    } else if (!bailing && nf > 0.02) {
      _skTmp1.set(0.54, bbY + 0.18, 0.10).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.54, bbY + 0.18, -0.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skPedLW.lerp(_skTmp1, nf);
      _skPedRW.lerp(_skTmp2, nf);
    } else if (!bailing && of > 0.02) {
      const dx = phys.bmxOneFooterDirX || (ofSide * 0.7);
      const dy = phys.bmxOneFooterDirY || -0.35;
      if (ofSide < 0) {
        _skTmp1.set(0.54 + Math.max(0, -dx) * 0.14, bbY + 0.16 + Math.max(0, dy) * 0.22, dy * 0.38 - 0.06).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skPedLW.lerp(_skTmp1, of);
      } else {
        _skTmp2.set(-0.54 - Math.max(0, dx) * 0.14, bbY + 0.16 + Math.max(0, dy) * 0.22, dy * 0.38 - 0.08).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skPedRW.lerp(_skTmp2, of);
      }
    }

    // Dynamic Ankle Heel-Drop (heels drop on landings/manuals; aggressive toe-dip on Stage-2 bunnyhop scoop!)
    const hopScoopAnkle = (isAir && hopT > 0.16 && hopT < 0.76) ? -Math.sin(((hopT - 0.16) / 0.60) * Math.PI) * 0.44 : 0;
    const tuckAnkle = -tuck * 0.24;
    const landHeelDrop = Math.max(0, -this.sprHipY) * 0.68 + mtbSuspDrop * 1.2 + (isManual ? 0.18 : 0) + fakieLandEnv * 0.20;
    const bmxAnkleTgtL = THREE.MathUtils.clamp(landHeelDrop + hopScoopAnkle + tuckAnkle + whipAnkleOffsetL, -0.44, 0.36);
    const bmxAnkleTgtR = THREE.MathUtils.clamp(landHeelDrop + hopScoopAnkle + tuckAnkle + whipAnkleOffsetR, -0.44, 0.36);
    this.sm.anklePitchL = smoothScalar(this.sm.anklePitchL, bmxAnkleTgtL, 18.0, hdt);
    this.sm.anklePitchR = smoothScalar(this.sm.anklePitchR, bmxAnkleTgtR, 18.0, hdt);
    const bmxAnklePitchL = this.sm.anklePitchL;
    const bmxAnklePitchR = this.sm.anklePitchR;

    // Knees (continuously smoothed local knee poles -> ZERO 1-frame knee snaps & anatomical seat pinch without knee crossover!):
    const pinchSeat = barEnv * 0.52 + nh * 0.56;
    const invKneeShift = inv * 0.78 * invDir;
    const lbKneeShift = lb * 0.36 * lbDir;
    const legRefQ = whipActive ? _skStableQ : _skBikeQ;
    const baseKneeLX = invKneeShift + lbKneeShift + td * 0.22 * tdDir - pinchSeat * 0.44 + (1.0 - inv * 0.75) * 0.14;
    const baseKneeRX = invKneeShift + lbKneeShift + td * 0.22 * tdDir + pinchSeat * 0.44 - (1.0 - inv * 0.75) * 0.14;
    const baseKneeY = 0.22 + inv * 0.25;
    let tgtKneeLX = baseKneeLX, tgtKneeLY = baseKneeY, tgtKneeLZ = 1.0;
    let tgtKneeRX = baseKneeRX, tgtKneeRY = baseKneeY, tgtKneeRZ = 1.0;
    if (whipActive) {
      const frontIsLeft = (phys.getFootSign ? phys.getFootSign() : 1) > 0;
      const oppoL = isOppoWhip && frontIsLeft;
      const oppoR = isOppoWhip && !frontIsLeft;
      const hopKneeSgn = (!isOppoWhip && (phys.airTime || 0) < 0.38) ? -(phys.whipDir || -1) * 0.26 : 0;
      const wBlend = THREE.MathUtils.clamp(whipHover * 1.35, 0, 1);
      tgtKneeLX = THREE.MathUtils.lerp(baseKneeLX, oppoL ? 0.88 : (0.14 + hopKneeSgn), wBlend);
      tgtKneeLY = THREE.MathUtils.lerp(baseKneeY, oppoL ? -0.10 : 0.24, wBlend);
      tgtKneeLZ = THREE.MathUtils.lerp(1.0, oppoL ? 0.46 : 0.95, wBlend);
      tgtKneeRX = THREE.MathUtils.lerp(baseKneeRX, oppoR ? -0.88 : (-0.14 + hopKneeSgn), wBlend);
      tgtKneeRY = THREE.MathUtils.lerp(baseKneeY, oppoR ? -0.10 : 0.24, wBlend);
      tgtKneeRZ = THREE.MathUtils.lerp(1.0, oppoR ? 0.46 : 0.95, wBlend);
    }
    _skTmp1.set(tgtKneeLX, tgtKneeLY, tgtKneeLZ);
    _skTmp2.set(tgtKneeRX, tgtKneeRY, tgtKneeRZ);
    if (!wasInit) {
      this.sm.kneePoleL.copy(_skTmp1);
      this.sm.kneePoleR.copy(_skTmp2);
    } else {
      smoothVec3(this.sm.kneePoleL, _skTmp1, 12.0, hdt);
      smoothVec3(this.sm.kneePoleR, _skTmp2, 12.0, hdt);
    }
    _skKneePoleL.copy(this.sm.kneePoleL).applyQuaternion(legRefQ).normalize();
    _skKneePoleR.copy(this.sm.kneePoleR).applyQuaternion(legRefQ).normalize();

    this._solveLegIK('Left', _skPedLW, _skKneePoleL, 0, true, bmxAnklePitchL, legRefQ);
    this._solveLegIK('Right', _skPedRW, _skKneePoleR, 0, true, bmxAnklePitchR, legRefQ);

    // 5. Handlebar Grip IK Targets:
    //   - Exact 9-Frame Pro Hop Barspin (verified by 3D bar-sweep trigonometry & 10 reference photos!):
    //     CW (-Y): Right hand throws Right grip across belly (0 -> 125 deg), releases (125 -> 155 deg) to chest hover,
    //              Left hand releases immediately (0 -> 25 deg), hovers open above stem, CATCHES Left grip at belly (~240-270 deg),
    //              Right hand snaps back onto returning Right grip (310 -> 350 deg)! CCW is exact mirror!
    //   - Lap-tucked High-V Tuck No Hander (+28 deg above shoulders, wide spread open fingers!)
    //   - Toboggan grabbing seat NOSE with straight bar arm!
    let curlL = 1.0;
    let curlR = 1.0;
    let barFreeL = false;
    let barFreeR = false;
    let barHoverAmtL = 0;
    let barHoverAmtR = 0;
    let barWorkL = 0;
    let barWorkR = 0;

    if (bailEnv > 0.01) {
      _skTmp1.set(0.42, barTopY + 0.14, 0.12).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(-0.42, barTopY + 0.14, 0.12).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skGripLW.lerp(_skTmp1, bailEnv * 0.88);
      _skGripRW.lerp(_skTmp2, bailEnv * 0.88);
      curlL = THREE.MathUtils.lerp(1.0, 0.15, bailEnv);
      curlR = THREE.MathUtils.lerp(1.0, 0.15, bailEnv);
    } else if (barSpinActive) {
      // Live handlebar midpoint in tiltPivot local space (adapts 100% automatically to 7.5"-10.5" bars & all 4 bikes!)
      this.bmx.getWorldBarCenter(_skBarCW);
      _skMatInv.copy(this.bmx.tiltPivot.matrixWorld).invert();
      _skBarCLoc.copy(_skBarCW).applyMatrix4(_skMatInv);

      // Normalized single-rev barspin phase p in [0, 1) -> works for Single, Double & Triple Barspins!
      const absAng = Math.abs(phys.bmxBarSpin || 0);
      const p = ((absAng % (Math.PI * 2)) / (Math.PI * 2));
      const cw = (phys.bmxTargetBarSpin || phys.bmxBarSpin) < 0;

      // Throw hand pushes across belly 0..130 deg (p=0..0.36), releases 130..158 deg, hovers clear above sweep, re-grips AFTER catch hand (318..355 deg)!
      const throwOff = smoothStep(0.35, 0.44, p) * (1.0 - smoothStep(0.88, 0.985, p));
      // Catch (non-throwing) hand lifts up & opens FIRST (0..22 deg, p=0..0.06), hovers open & high ready to catch,
      // then CATCHES the bar FIRST right at 270 deg (p=0.69..0.76 -> locked on grip at 270 deg!)
      const catchOff = smoothStep(0.005, 0.06, p) * (1.0 - smoothStep(0.69, 0.76, p));
      const lOff = cw ? catchOff : throwOff;
      const rOff = cw ? throwOff : catchOff;
      barFreeL = lOff > 0.22;
      barFreeR = rOff > 0.22;
      barHoverAmtL = lOff;
      barHoverAmtR = rOff;
      // Track active belly-sweep hand so elbow stays cleanly elevated above ribs
      barWorkL = (1.0 - lOff) * (cw ? smoothStep(0.68, 0.80, p) * (1.0 - smoothStep(0.90, 0.99, p)) : Math.sin(THREE.MathUtils.clamp(p / 0.42, 0, 1) * Math.PI));
      barWorkR = (1.0 - rOff) * (cw ? Math.sin(THREE.MathUtils.clamp(p / 0.42, 0, 1) * Math.PI) : smoothStep(0.68, 0.80, p) * (1.0 - smoothStep(0.90, 0.99, p)));

      // Catch (non-throwing) hand visibly lifts UP & OPENS cleanly above bar plane before catching at 270 deg;
      // Throw hand hovers smoothly clear after release until re-gripping at ~330 deg!
      const lHoverX = cw ? 0.21 : 0.27;
      const lHoverY = _skBarCLoc.y + (cw ? 0.12 : 0.08);
      const lHoverZ = _skBarCLoc.z - (cw ? 0.10 : 0.14);
      const rHoverX = cw ? -0.27 : -0.21;
      const rHoverY = _skBarCLoc.y + (cw ? 0.08 : 0.12);
      const rHoverZ = _skBarCLoc.z - (cw ? 0.14 : 0.10);

      _skTmp1.set(lHoverX, lHoverY, lHoverZ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skTmp2.set(rHoverX, rHoverY, rHoverZ).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
      _skGripLW.lerp(_skTmp1, lOff);
      _skGripRW.lerp(_skTmp2, rOff);
      curlL = THREE.MathUtils.lerp(1.0, 0.04, lOff);
      curlR = THREE.MathUtils.lerp(1.0, 0.04, rOff);
    }
    if (!bailing && nh > 0.02 && B.LeftArm && B.RightArm) {
      // Pro Tuck No Hander (ref 19d4b565): shoulder-relative heroic High-V (~+25 deg above horizontal, exact 89% reach, spread open fingers!)
      const nhReach = (this.armL1 + this.armL2) * 0.89;
      B.LeftArm.getWorldPosition(_skShLW);
      B.RightArm.getWorldPosition(_skShRW);
      _skTmp1.set(0.86, 0.44, 0.20).normalize().applyQuaternion(this.slopeGroup.quaternion).multiplyScalar(nhReach).add(_skShLW);
      _skTmp2.set(-0.86, 0.44, 0.20).normalize().applyQuaternion(this.slopeGroup.quaternion).multiplyScalar(nhReach).add(_skShRW);
      _skGripLW.lerp(_skTmp1, nh);
      _skGripRW.lerp(_skTmp2, nh);
      curlL = THREE.MathUtils.lerp(curlL, 0.06, nh);
      curlR = THREE.MathUtils.lerp(curlR, 0.06, nh);
    } else if (!bailing && oh > 0.02) {
      if (ohSide < 0) {
        _skTmp1.set(0.56, barTopY + 0.24 + this.sprArmDrop * 0.30, -0.14 + this.sprArmSway * 0.35).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skGripLW.lerp(_skTmp1, oh);
        curlL = THREE.MathUtils.lerp(curlL, 0.12, oh);
      } else {
        _skTmp2.set(-0.56, barTopY + 0.24 + this.sprArmDrop * 0.30, -0.14 - this.sprArmSway * 0.35).applyMatrix4(this.bmx.tiltPivot.matrixWorld);
        _skGripRW.lerp(_skTmp2, oh);
        curlR = THREE.MathUtils.lerp(curlR, 0.12, oh);
      }
    } else if (!bailing && tb > 0.02) {
      // Toboggan (T-Bog): Grab hand cleanly grips SEAT NOSE in front of tucked knees while bar arm stays straight!
      this.bmx.seatHolder.getWorldPosition(_skTmp1);
      _skTmp2.set(0, 0.032, 0.085).applyQuaternion(_skBikeQ);
      _skTmp1.add(_skTmp2);
      if (tbDir > 0) {
        _skGripRW.lerp(_skTmp1, tb);
        curlR = THREE.MathUtils.lerp(curlR, 0.88, tb);
      } else {
        _skGripLW.lerp(_skTmp1, tb);
        curlL = THREE.MathUtils.lerp(curlL, 0.88, tb);
      }
    }

    const freeL = bailing || nh > 0.3 || (oh > 0.3 && ohSide < 0) || (tb > 0.3 && tbDir < 0);
    const freeR = bailing || nh > 0.3 || (oh > 0.3 && ohSide > 0) || (tb > 0.3 && tbDir > 0);
    // Smoothly blend wrist aim from grip-axis -> bar-center hover during Barspin (ZERO 1-frame wrist flip!)
    let gripDirL = null;
    if (!freeL) {
      _skGripDirL.subVectors(_skGripLCW, _skGripLW).normalize();
      if (barHoverAmtL > 0.01) {
        _skTmp1.subVectors(_skBarCW, _skGripLW).normalize();
        _skGripDirL.lerp(_skTmp1, smoothStep(0.05, 0.35, barHoverAmtL)).normalize();
      }
      gripDirL = _skGripDirL;
    }
    let gripDirR = null;
    if (!freeR) {
      _skGripDirR.subVectors(_skGripRCW, _skGripRW).normalize();
      if (barHoverAmtR > 0.01) {
        _skTmp2.subVectors(_skBarCW, _skGripRW).normalize();
        _skGripDirR.lerp(_skTmp2, smoothStep(0.05, 0.35, barHoverAmtR)).normalize();
      }
      gripDirR = _skGripDirR;
    }

    // Smoothly blended Elbow Poles (continuous barHoverAmtL/R + smooth Tuck No Hander blend -> ZERO 1-frame elbow snap!)
    const invElbX_L = inv * (invDir > 0 ? 0.38 : -0.22);
    const invElbX_R = inv * (invDir > 0 ? 0.22 : -0.38);
    const invElbY_L = inv * (invDir > 0 ? 0.42 : 0.30);
    const invElbY_R = inv * (invDir > 0 ? 0.30 : 0.42);
    const tdElbL_Y = td * (tdDir > 0 ? 0.72 : 0.90);
    const tdElbR_Y = td * (tdDir > 0 ? 0.90 : 0.72);
    const tdElbL_Z = td * (tdDir > 0 ? 0.54 : 0.30);
    const tdElbR_Z = td * (tdDir > 0 ? 0.30 : 0.54);
    const xCross = THREE.MathUtils.clamp(xupAmt + xupOver * 0.45, 0, 1.3);
    const lOver = xupDir < 0 ? 1 : -1;
    const elbowFlare = Math.max(0, -this.sprHipY) * 1.15 + Math.abs(this.sprArmDrop) * 0.45 + mtbSuspDrop * 1.4;
    const elbowBob = this.sprArmDrop * 0.55;
    const nhElbBlend = smoothStep(0.10, 0.72, nh);
    const rawElbLX = 0.88 + elbowFlare * 0.38 - xCross * 0.28 + invElbX_L + td * 0.22;
    const rawElbLY = -0.32 + elbowBob + invElbY_L + tdElbL_Y + barWorkL * 0.18 - barHoverAmtL * 0.22 + xCross * (lOver > 0 ? 0.48 : -0.44);
    const rawElbLZ = -0.44 + tdElbL_Z - inv * (invDir > 0 ? 0.10 : 0.32) - barHoverAmtL * 0.14 + xCross * (lOver > 0 ? 0.44 : -0.18);
    const rawElbRX = -0.88 - elbowFlare * 0.38 + xCross * 0.28 + invElbX_R - td * 0.22;
    const rawElbRY = -0.32 + elbowBob + invElbY_R + tdElbR_Y + barWorkR * 0.18 - barHoverAmtR * 0.22 + xCross * (lOver < 0 ? 0.48 : -0.44);
    const rawElbRZ = -0.44 + tdElbR_Z - inv * (invDir > 0 ? 0.32 : 0.10) - barHoverAmtR * 0.14 + xCross * (lOver < 0 ? 0.44 : -0.18);

    _skTmp1.set(
      THREE.MathUtils.lerp(rawElbLX, 0.18, nhElbBlend),
      THREE.MathUtils.lerp(rawElbLY, -0.88, nhElbBlend),
      THREE.MathUtils.lerp(rawElbLZ, -0.44, nhElbBlend)
    );
    _skTmp2.set(
      THREE.MathUtils.lerp(rawElbRX, -0.18, nhElbBlend),
      THREE.MathUtils.lerp(rawElbRY, -0.88, nhElbBlend),
      THREE.MathUtils.lerp(rawElbRZ, -0.44, nhElbBlend)
    );
    if (!wasInit) {
      this.sm.elbowPoleL.copy(_skTmp1);
      this.sm.elbowPoleR.copy(_skTmp2);
    } else {
      smoothVec3(this.sm.elbowPoleL, _skTmp1, 13.5, hdt);
      smoothVec3(this.sm.elbowPoleR, _skTmp2, 13.5, hdt);
    }
    const elbowRefQ = nhElbBlend > 0.65 ? this.slopeGroup.quaternion : _skBikeQ;
    _skElbowL.copy(this.sm.elbowPoleL).applyQuaternion(elbowRefQ).normalize();
    _skElbowR.copy(this.sm.elbowPoleR).applyQuaternion(elbowRefQ).normalize();

    this._solveArmIK('Left', _skGripLW, _skElbowL, gripDirL, curlL, true, _skBikeQ);
    this._solveArmIK('Right', _skGripRW, _skElbowR, gripDirR, curlR, true, _skBikeQ);
  }

  // ============================================================================
  // EXACT ZERO-TWIST, TRUE ZERO-GC 2-BONE LIMB SOLVERS (PRE-CACHED BONE TABLES!)
  // ============================================================================
  _solveLegIK(side, targetWorld, poleWorld, stanceYaw, isForwardFoot, anklePitch = 0, refQuat = null) {
    const L = this.limbBones[side];
    if (!L || !L.upLeg || !L.leg || !L.foot) return;

    L.upLeg.getWorldPosition(_skHipW);
    solveTwoBoneMid(_skHipW, targetWorld, this.legL1, this.legL2, poleWorld, _skMidW);

    _vDir1.subVectors(_skMidW, _skHipW).normalize();
    _vDir2.subVectors(_skMidW, targetWorld).normalize();
    _vBisect.addVectors(_vDir1, _vDir2);
    if (_vBisect.lengthSq() < 1e-4) _vBisect.copy(poleWorld);
    else _vBisect.normalize();

    aimBoneWithTwist(L.upLeg, L.leg, _vC.subVectors(_skMidW, _skHipW), L.upLegAxis, _vBisect, 1.0, L.foot);
    L.leg.getWorldPosition(_skMidW);
    aimBoneWithTwist(L.leg, L.foot, _vC.subVectors(targetWorld, _skMidW), L.legAxis, _vBisect, 1.0, L.toe);

    if (L.toe) {
      const qRef = refQuat || this.slopeGroup.quaternion;
      const flatSlopeY = (this.restFootSlopeY || -0.63) + anklePitch;
      if (isForwardFoot) _skFootDir.set(0, flatSlopeY, 1);
      else _skFootDir.set(Math.sin(stanceYaw), flatSlopeY, Math.cos(stanceYaw));
      _skFootDir.applyQuaternion(qRef).normalize();
      _skFootUp.set(0, 1, 0).applyQuaternion(qRef).normalize();
      aimBoneWithTwist(L.foot, L.toe, _skFootDir, L.footUpAxis, _skFootUp, 0.94);
    }
  }

  _solveArmIK(side, targetWorld, poleWorld, handAimWorld, fingerCurl = 0.4, isBmxGrip = false, refQuat = null) {
    const L = this.limbBones[side];
    if (!L || !L.arm || !L.foreArm || !L.hand) return;

    L.arm.getWorldPosition(_skHipW);
    solveTwoBoneMid(_skHipW, targetWorld, this.armL1, this.armL2, poleWorld, _skMidW);

    _vDir1.subVectors(_skMidW, _skHipW).normalize();
    _vDir2.subVectors(_skMidW, targetWorld).normalize();
    _vBisect.addVectors(_vDir1, _vDir2);
    if (_vBisect.lengthSq() < 1e-4) _vBisect.copy(poleWorld);
    else _vBisect.normalize();

    aimBoneWithTwist(L.arm, L.foreArm, _vC.subVectors(_skMidW, _skHipW), L.armAxis, _vBisect, 1.0, L.hand);
    L.foreArm.getWorldPosition(_skMidW);
    aimBoneWithTwist(L.foreArm, L.hand, _vC.subVectors(targetWorld, _skMidW), L.foreArmAxis, _vBisect, 1.0, L.mid1);

    if (handAimWorld && L.mid1) {
      const qRef = refQuat || this.slopeGroup.quaternion;
      _skPalmDown.set(0, -1, 0).applyQuaternion(qRef).normalize();
      aimBoneWithTwist(L.hand, L.mid1, handAimWorld, L.palmAxis, _skPalmDown, 0.96);
    }

    const curlAmt = isBmxGrip ? fingerCurl : fingerCurl * 0.45;
    const fingers = L.fingers;
    for (let i = 0; i < fingers.length; i++) {
      const f = fingers[i];
      _qRot.setFromAxisAngle(f.axis, curlAmt * f.mul);
      f.bone.quaternion.multiply(_qRot);
    }
    if (L.thumb1) {
      addLocalBoneEuler(L.thumb1, curlAmt * 0.45, 0, -L.sgn * curlAmt * 0.35);
    }
  }

  _updateSparks(dt, phys) {
    // True world-space inertial particle motion: subtract root delta each frame so sparks & dust trail behind naturally!
    if (this._hasPrevRootPos) {
      _deltaRoot.subVectors(phys.pos, this._prevRootPos);
      // Clear particles cleanly on session-marker / map teleports so sparks never streak across the park!
      if (_deltaRoot.lengthSq() > 25) {
        for (let i = 0; i < this.sparks.length; i++) { this.sparks[i].life = 0; this.sparks[i].mesh.visible = false; }
        for (let i = 0; i < this.dust.length; i++) { this.dust[i].life = 0; this.dust[i].mesh.visible = false; }
        _deltaRoot.set(0, 0, 0);
      }
    } else {
      _deltaRoot.set(0, 0, 0);
      this._hasPrevRootPos = true;
    }
    this._prevRootPos.copy(phys.pos);

    const g = phys.grind;
    const emitSpark = phys.state === 'GRIND' && g && g.spline && g.spline.isMetal && !g.isStall && (g.speed || 0) > 1.2;
    const contactX = emitSpark ? (-(g.rightX || 0) * (g.curLatOffset || 0)) : 0;
    const contactY = emitSpark ? Math.max(0.02, -(g.curYOffset || 0)) : 0.04;
    const contactZ = emitSpark ? (-(g.rightZ || 0) * (g.curLatOffset || 0)) : 0;

    for (let i = 0; i < this.sparks.length; i++) {
      const sp = this.sparks[i];
      if (sp.life > 0) {
        sp.life -= dt;
        sp.vel.y -= 13.5 * dt;
        sp.mesh.position.sub(_deltaRoot).addScaledVector(sp.vel, dt);
        const sFrac = Math.max(0.05, sp.life / sp.maxLife);
        sp.mesh.scale.set(sFrac, sFrac, 0.5 + sFrac * 0.9);
        // Orient elongated spark streak along its true 3D flight velocity!
        const vLen = sp.vel.length();
        if (vLen > 0.2) {
          _vFrom.copy(sp.vel).multiplyScalar(1 / vLen);
          sp.mesh.quaternion.setFromUnitVectors(_zAxis, _vFrom);
        }
        if (sp.life <= 0) sp.mesh.visible = false;
      } else if (emitSpark && Math.random() < 0.52) {
        sp.maxLife = 0.14 + Math.random() * 0.18;
        sp.life = sp.maxLife;
        sp.mesh.visible = true;
        sp.mesh.scale.set(1, 1, 1);
        sp.mesh.position.set(
          contactX + (Math.random() - 0.5) * 0.08,
          contactY + (Math.random() - 0.5) * 0.04,
          contactZ + (Math.random() - 0.5) * 0.18
        );
        sp.vel.set(
          -phys.vel.x * 0.25 + (Math.random() - 0.5) * 2.4,
          1.2 + Math.random() * 2.2,
          -phys.vel.z * 0.25 + (Math.random() - 0.5) * 2.4
        );
      }
    }

    // Tire skid / powerslide dust particles spawned at TRUE rear tire/truck contact patch & trailing in world space!
    const slipEmit = phys.state === 'GROUND' && (
      (phys.rearSlideAmt || 0) > 0.25 || (phys.fixieSkidAmt || 0) > 0.25 || phys.fakieSliderActive || Math.abs(phys.slipAngle || 0) > 0.35
    ) && phys.vel.length() > 2.2;
    const rearPatchZ = this.mode === 'SKATE' ? -0.23 : (this.bmx.activeSpec ? this.bmx.activeSpec.rearZ : -0.36);
    for (let i = 0; i < this.dust.length; i++) {
      const d = this.dust[i];
      if (d.life > 0) {
        d.life -= dt;
        d.vel.multiplyScalar(Math.exp(-3.2 * dt));
        d.vel.y += 0.42 * dt;
        d.mesh.position.sub(_deltaRoot).addScaledVector(d.vel, dt);
        const p = 1.0 - Math.max(0, d.life / d.maxLife);
        const sc = 0.65 + p * 1.9;
        d.mesh.scale.setScalar(sc * (1.0 - p * 0.65));
        if (d.life <= 0) d.mesh.visible = false;
      } else if (slipEmit && Math.random() < 0.42) {
        d.maxLife = 0.30 + Math.random() * 0.24;
        d.life = d.maxLife;
        d.mesh.visible = true;
        d.mesh.scale.setScalar(0.65);
        _skTmp1.set((Math.random() - 0.5) * 0.12, 0.05, rearPatchZ + (Math.random() - 0.5) * 0.10).applyQuaternion(this.slopeGroup.quaternion);
        d.mesh.position.copy(_skTmp1);
        d.vel.set((Math.random() - 0.5) * 0.9, 0.35 + Math.random() * 0.55, (Math.random() - 0.5) * 0.9);
      }
    }
  }
}
