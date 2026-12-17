// Detailed 20" Street BMX Bike Hierarchy (Stolen Etrain + KHE MAC2 Tanwall + Odyssey Aitken Pivotal + 4 Pegs)
// Provides exact world-space IK anchor points for hands (grips) & feet (pedals) plus independent Barspin & Tailwhip pivots!
import * as THREE from 'three';

function makeTube(p0, p1, radius, mat, segs = 10) {
  const a = new THREE.Vector3(...p0);
  const b = new THREE.Vector3(...p1);
  const dir = new THREE.Vector3().subVectors(b, a);
  const len = dir.length();
  const geo = new THREE.CylinderGeometry(radius, radius, len, segs);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.copy(a).addScaledVector(dir, 0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function makeBmxWheel(tireMat, tanMat, rimMat, hubMat, spokeMat) {
  const g = new THREE.Group();
  // Fat 20" x 2.3" street tire (outer radius ~0.255 m)
  const tire = new THREE.Mesh(new THREE.TorusGeometry(0.215, 0.040, 12, 26), tireMat);
  tire.rotation.y = Math.PI * 0.5;
  tire.castShadow = true;
  g.add(tire);

  // Subtle tanwall sidewall accent rings (KHE MAC2 signature look)
  for (const sx of [-0.022, 0.022]) {
    const wall = new THREE.Mesh(new THREE.TorusGeometry(0.195, 0.015, 8, 24), tanMat);
    wall.rotation.y = Math.PI * 0.5;
    wall.position.x = sx;
    g.add(wall);
  }

  // Alloy rim & hub
  const rim = new THREE.Mesh(new THREE.TorusGeometry(0.178, 0.013, 8, 24), rimMat);
  rim.rotation.y = Math.PI * 0.5;
  g.add(rim);

  const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.11, 12), hubMat);
  hub.rotation.z = Math.PI * 0.5;
  g.add(hub);

  // Crossed spokes (lightweight 10 spokes)
  const spokeGeo = new THREE.CylinderGeometry(0.0028, 0.0028, 0.34, 5);
  for (let i = 0; i < 10; i++) {
    const sp = new THREE.Mesh(spokeGeo, spokeMat);
    sp.rotation.x = (i / 10) * Math.PI;
    g.add(sp);
  }
  return g;
}

export class BmxBikeRig {
  constructor() {
    this.root = new THREE.Group();
    // Tilt/roll pivot centered around BB / mid-wheelbase for Tabletops, Inverts, Manuals & Flips
    this.tiltPivot = new THREE.Group();
    this.root.add(this.tiltPivot);

    // Head-tube origin in local bike coords (+Z = forward, +Y = up):
    // Wheel radius = 0.255 m -> Rear axle (0, 0.255, -0.38), BB (0, 0.295, -0.02), Front axle (0, 0.255, +0.54)
    // Head tube top-mid at (0, 0.59, 0.44), 75 deg head angle (tilts back 15 deg around X)
    this.headAnchor = new THREE.Group();
    this.headAnchor.position.set(0, 0.59, 0.44);
    this.headAnchor.rotation.x = -THREE.MathUtils.degToRad(15);
    this.tiltPivot.add(this.headAnchor);

    // Tailwhip pivot (frame + rear triangle + cranks + rear wheel rotate around head tube axis!)
    this.frameSpinPivot = new THREE.Group();
    this.headAnchor.add(this.frameSpinPivot);
    // Counter-rotate back into horizontal bike space so frame coordinates are super clean
    this.frameSpace = new THREE.Group();
    this.frameSpace.rotation.x = THREE.MathUtils.degToRad(15);
    this.frameSpace.position.set(0, -0.59, -0.44);
    this.frameSpinPivot.add(this.frameSpace);

    // Barspin / Steering pivot (bars + stem + fork + front wheel rotate around head tube axis!)
    this.barSpinPivot = new THREE.Group();
    this.headAnchor.add(this.barSpinPivot);
    this.barSpace = new THREE.Group();
    this.barSpace.rotation.x = THREE.MathUtils.degToRad(15);
    this.barSpace.position.set(0, -0.59, -0.44);
    this.barSpinPivot.add(this.barSpace);

    // Materials (inspired by Stolen Etrain raw/dark frame, KHE MAC2 tanwall tires, Odyssey Aitken seat, steel pegs)
    const frameMat = new THREE.MeshStandardMaterial({ color: 0x1d232c, metalness: 0.65, roughness: 0.30 });
    const chromeMat = new THREE.MeshStandardMaterial({ color: 0xd0d6de, metalness: 0.88, roughness: 0.18 });
    const darkMetalMat = new THREE.MeshStandardMaterial({ color: 0x22252a, metalness: 0.72, roughness: 0.36 });
    const gripMat = new THREE.MeshStandardMaterial({ color: 0x151618, roughness: 0.92 });
    const seatMat = new THREE.MeshStandardMaterial({ color: 0x26211e, roughness: 0.85 });
    const tireMat = new THREE.MeshStandardMaterial({ color: 0x17181b, roughness: 0.88 });
    const tanMat = new THREE.MeshStandardMaterial({ color: 0xb78b57, roughness: 0.78 });
    const spokeMat = new THREE.MeshStandardMaterial({ color: 0x8e96a0, metalness: 0.8, roughness: 0.3 });
    const accentMat = new THREE.MeshStandardMaterial({ color: 0xffb830, metalness: 0.55, roughness: 0.32 });

    // ---- 1. FRAME TRIANGLE (attached to frameSpace -> spins on Tailwhip!) ----
    const htTop = [0, 0.66, 0.42];
    const htBot = [0, 0.53, 0.455];
    const stTop = [0, 0.57, -0.14];
    const bb = [0, 0.295, -0.02];
    const rearL = [-0.055, 0.255, -0.38];
    const rearR = [0.055, 0.255, -0.38];

    this.frameSpace.add(makeTube(htTop, htBot, 0.020, frameMat));
    this.frameSpace.add(makeTube(htTop, stTop, 0.016, frameMat)); // Top tube
    this.frameSpace.add(makeTube(htBot, bb, 0.019, frameMat));    // Down tube
    this.frameSpace.add(makeTube(stTop, bb, 0.016, frameMat));    // Seat tube
    // Chainstays & Seatstays
    this.frameSpace.add(makeTube([-0.032, 0.295, -0.02], rearL, 0.011, frameMat));
    this.frameSpace.add(makeTube([0.032, 0.295, -0.02], rearR, 0.011, frameMat));
    this.frameSpace.add(makeTube([-0.018, 0.55, -0.14], rearL, 0.010, frameMat));
    this.frameSpace.add(makeTube([0.018, 0.55, -0.14], rearR, 0.010, frameMat));

    // Seatpost + Pivotal Seat (Odyssey Aitken style, slammed low for street!)
    this.frameSpace.add(makeTube(stTop, [0, 0.65, -0.17], 0.013, darkMetalMat));
    const seat = new THREE.Mesh(new THREE.BoxGeometry(0.125, 0.052, 0.22), seatMat);
    seat.position.set(0, 0.675, -0.17);
    seat.rotation.x = 0.22;
    seat.castShadow = true;
    this.frameSpace.add(seat);

    // Bottom bracket + Sprocket
    const bbShell = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.085, 12), darkMetalMat);
    bbShell.rotation.z = Math.PI * 0.5;
    bbShell.position.set(...bb);
    this.frameSpace.add(bbShell);

    const sprocket = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.008, 16), accentMat);
    sprocket.rotation.z = Math.PI * 0.5;
    sprocket.position.set(0.052, bb[1], bb[2]);
    this.frameSpace.add(sprocket);

    // Cranks & Pedals (with live world IK target markers for boots!)
    this.crankPivot = new THREE.Group();
    this.crankPivot.position.set(...bb);
    this.frameSpace.add(this.crankPivot);

    const crankLen = 0.170;
    this.crankPivot.add(makeTube([-0.068, 0, 0], [-0.068, 0, crankLen], 0.011, chromeMat, 8));
    this.crankPivot.add(makeTube([0.068, 0, 0], [0.068, 0, -crankLen], 0.011, chromeMat, 8));

    const pedGeo = new THREE.BoxGeometry(0.10, 0.022, 0.095);
    this.leftPedalMesh = new THREE.Mesh(pedGeo, darkMetalMat);
    this.leftPedalMesh.position.set(-0.125, 0, crankLen);
    this.crankPivot.add(this.leftPedalMesh);

    this.rightPedalMesh = new THREE.Mesh(pedGeo, darkMetalMat);
    this.rightPedalMesh.position.set(0.125, 0, -crankLen);
    this.crankPivot.add(this.rightPedalMesh);

    // Exact pedal top IK anchors
    this.leftPedalAnchor = new THREE.Object3D();
    this.leftPedalAnchor.position.set(-0.125, 0.028, crankLen);
    this.crankPivot.add(this.leftPedalAnchor);

    this.rightPedalAnchor = new THREE.Object3D();
    this.rightPedalAnchor.position.set(0.125, 0.028, -crankLen);
    this.crankPivot.add(this.rightPedalAnchor);

    // Rear Wheel + 2 Rear Steel Grind Pegs
    this.rearWheel = makeBmxWheel(tireMat, tanMat, darkMetalMat, chromeMat, spokeMat);
    this.rearWheel.position.set(0, 0.255, -0.38);
    this.frameSpace.add(this.rearWheel);

    const pegGeo = new THREE.CylinderGeometry(0.019, 0.019, 0.11, 10);
    pegGeo.rotateZ(Math.PI * 0.5);
    for (const sx of [-0.115, 0.115]) {
      const peg = new THREE.Mesh(pegGeo, chromeMat);
      peg.position.set(sx, 0.255, -0.38);
      peg.castShadow = true;
      this.frameSpace.add(peg);
    }

    // ---- 2. FORK + STEM + 9" RISE BMX BARS + FRONT WHEEL (attached to barSpace -> spins on Barspin!) ----
    const frontL = [-0.052, 0.255, 0.54];
    const frontR = [0.052, 0.255, 0.54];
    this.barSpace.add(makeTube([-0.022, 0.53, 0.455], frontL, 0.013, chromeMat));
    this.barSpace.add(makeTube([0.022, 0.53, 0.455], frontR, 0.013, chromeMat));

    // Top-load stem
    this.barSpace.add(makeTube(htTop, [0, 0.72, 0.45], 0.018, accentMat));
    const barBase = [0, 0.73, 0.45];

    // Classic 2-piece BMX handlebars (0.72 m wide, 0.23 m rise, crossbar!)
    const barLBot = [-0.13, 0.73, 0.45];
    const barRBot = [0.13, 0.73, 0.45];
    const barLTop = [-0.21, 0.94, 0.42];
    const barRTop = [0.21, 0.94, 0.42];
    const gripLEnd = [-0.36, 0.92, 0.37];
    const gripREnd = [0.36, 0.92, 0.37];

    this.barSpace.add(makeTube(barLBot, barRBot, 0.012, chromeMat));
    this.barSpace.add(makeTube(barLBot, barLTop, 0.012, chromeMat));
    this.barSpace.add(makeTube(barRBot, barRTop, 0.012, chromeMat));
    this.barSpace.add(makeTube([-0.19, 0.88, 0.43], [0.19, 0.88, 0.43], 0.009, chromeMat)); // Crossbar
    this.barSpace.add(makeTube(barLTop, gripLEnd, 0.0155, gripMat));
    this.barSpace.add(makeTube(barRTop, gripREnd, 0.0155, gripMat));

    // Exact Hand IK anchors at center of left & right BMX grips!
    this.leftGripAnchor = new THREE.Object3D();
    this.leftGripAnchor.position.set(-0.295, 0.935, 0.39);
    this.barSpace.add(this.leftGripAnchor);

    this.rightGripAnchor = new THREE.Object3D();
    this.rightGripAnchor.position.set(0.295, 0.935, 0.39);
    this.barSpace.add(this.rightGripAnchor);

    // Front Wheel + 2 Front Steel Grind Pegs
    this.frontWheel = makeBmxWheel(tireMat, tanMat, darkMetalMat, chromeMat, spokeMat);
    this.frontWheel.position.set(0, 0.255, 0.54);
    this.barSpace.add(this.frontWheel);

    for (const sx of [-0.11, 0.11]) {
      const peg = new THREE.Mesh(pegGeo, chromeMat);
      peg.position.set(sx, 0.255, 0.54);
      peg.castShadow = true;
      this.barSpace.add(peg);
    }

    this.wheelAngle = 0;
    this.crankAngle = 0.15; // Level street stance (left foot forward, right foot back)
  }

  update(dt, phys) {
    const hSpeed = Math.hypot(phys.vel.x, phys.vel.z);
    // Spin wheels proportionally to ground speed
    if (phys.state === 'GROUND' || phys.state === 'MANUAL') {
      this.wheelAngle += (hSpeed / 0.255) * dt;
    } else {
      this.wheelAngle += (hSpeed / 0.255) * dt * 0.45;
    }
    this.rearWheel.rotation.x = this.wheelAngle;
    this.frontWheel.rotation.x = this.wheelAngle;

    // Crank animation: smooth pedal stroke when pushing/pedaling, returns smoothly to level attack stance!
    if (phys.pushPhase > 0.001) {
      this.crankAngle += dt * 10.5;
    } else {
      // Gently return toward level street stance (0 or PI)
      const nearestLevel = Math.round(this.crankAngle / Math.PI) * Math.PI;
      this.crankAngle += (nearestLevel - this.crankAngle) * Math.min(1, dt * 6);
    }
    this.crankPivot.rotation.x = this.crankAngle;

    // Keep pedals horizontal visually
    this.leftPedalMesh.rotation.x = -this.crankAngle;
    this.rightPedalMesh.rotation.x = -this.crankAngle;

    // Bike tilt/pitch/roll: manuals, bunnyhop nose-pull, tabletop/invert lean, backflips/frontflips!
    const carveRoll = phys.state === 'GROUND' ? -phys.carveLean * 0.28 : 0;
    const airRoll = phys.state === 'AIR' ? phys.bmxTabletop * 0.92 : 0;
    const airPitch = phys.bmxFlipPitch || 0;
    const pitch = -phys.boardPitch * 1.45 - airPitch;
    this.tiltPivot.rotation.order = 'YXZ';
    this.tiltPivot.rotation.set(pitch, phys.state === 'GRIND' ? phys.boardYaw : 0, carveRoll + airRoll);

    // Barspin / Steering / X-Up rotation around head-tube axis
    const steerAngle = phys.state === 'GROUND' || phys.state === 'MANUAL' ? -phys.carveLean * 0.36 : 0;
    this.barSpinPivot.rotation.y = steerAngle + (phys.bmxBarSpin || 0) + (phys.bmxXUp || 0) * Math.PI * 0.92;

    // Tailwhip frame rotation around head-tube axis
    this.frameSpinPivot.rotation.y = phys.bmxTailwhip || 0;
  }
}
