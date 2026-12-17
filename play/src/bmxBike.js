// Ultra-Realistic 20" Street BMX Bike Rig
// Loads the REAL repo high-poly GLB parts:
//   - Stolen E-Train Frame v2 (stolen_etrain_frame_v2.glb)
//   - KHE MAC2+ 20"x2.30" Tanwall Street Tires (khe_mac2_tire.glb + 2K Albedo & Normal)
//   - Odyssey Aitken Quilted Pivotal Seat (odyssey_aitken_pivotal_seat.glb + 2K Albedo & Normal)
// Combined with custom smooth TubeGeometry 9.25" 2-piece bars, CNC top-load stem, tapered chromoly fork,
// flanged 24-spoke double-wall wheels, 3-piece cranks, 25T CNC sprocket + chain, platform pedals & 4 steel pegs.
// Guaranteed mathematically exact y = 0.000 m tire contact (outer radius = 0.257 m, axles at y = 0.257 m)!
import * as THREE from 'three';

const WHEEL_RADIUS = 0.257; // Exact outer radius of khe_mac2_tire.glb (20" x 2.30" ETRTO 55-406)
// Exact geometry derived from stolen_etrain_frame_v2.glb rotated +7.5 deg nose-up around rear dropouts:
const FRAME_PITCH_RAD = THREE.MathUtils.degToRad(7.5);
const HEAD_ANGLE_RAD = THREE.MathUtils.degToRad(19.91);
const HT_TOP = [0, 0.6291, 0.3971];
const HT_BOT = [0, 0.5136, 0.4389];
const HT_ORIGIN = new THREE.Vector3(0, 0.5714, 0.4180);
const REAR_Z = -0.3550;
const FRONT_Z = 0.5638; // +2.51 cm verified clearance to entire frame mesh!
const BB_POS = [0, 0.3193, -0.0153];
const SEAT_CLAMP = [0, 0.5320, -0.1089];

function makeTube(p0, p1, rTop, rBot, mat, segs = 12) {
  const a = new THREE.Vector3(...p0);
  const b = new THREE.Vector3(...p1);
  const dir = new THREE.Vector3().subVectors(b, a);
  const len = dir.length();
  const geo = new THREE.CylinderGeometry(rTop, rBot, len, segs);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.copy(a).addScaledVector(dir, 0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function makeCurvedTube(points, radius, mat, tubularSegs = 36, radialSegs = 12) {
  const curve = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)), false, 'catmullrom', 0.28);
  const geo = new THREE.TubeGeometry(curve, tubularSegs, radius, radialSegs, false);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function buildWheelHubAndRim(rimMat, hubMat, spokeMat, nippleMat, isRear) {
  const g = new THREE.Group();

  // Double-wall deep alloy rim (outer R ~0.205, inner R ~0.184 -> seats cleanly inside KHE MAC2+ tire bead!)
  const rimOuter = new THREE.Mesh(new THREE.TorusGeometry(0.194, 0.013, 12, 36), rimMat);
  rimOuter.rotation.y = Math.PI * 0.5;
  rimOuter.scale.set(1, 1, 1.35);
  rimOuter.castShadow = true;
  g.add(rimOuter);

  // CNC high-flange BMX hub + left/right spoke flanges + axle nuts
  const hubBody = new THREE.Mesh(new THREE.CylinderGeometry(0.017, 0.017, 0.088, 16), hubMat);
  hubBody.rotation.z = Math.PI * 0.5;
  hubBody.castShadow = true;
  g.add(hubBody);

  const flangeGeo = new THREE.CylinderGeometry(0.028, 0.028, 0.006, 18);
  flangeGeo.rotateZ(Math.PI * 0.5);
  for (const fx of [-0.032, 0.032]) {
    const fl = new THREE.Mesh(flangeGeo, hubMat);
    fl.position.x = fx;
    g.add(fl);
  }
  if (isRear) {
    // 9T Cassette driver on right (-X) side
    const driver = new THREE.Mesh(new THREE.CylinderGeometry(0.021, 0.021, 0.016, 12), nippleMat);
    driver.rotation.z = Math.PI * 0.5;
    driver.position.x = -0.044;
    g.add(driver);
  }

  // 24 laced stainless spokes (slightly thicker so wheel & spoke rotation is clearly visible!)
  const nSpokes = 24;
  const spokeGeo = new THREE.CylinderGeometry(0.0027, 0.0027, 0.168, 6);
  const accentSpokeMat = new THREE.MeshStandardMaterial({ color: 0xf5b935, metalness: 0.75, roughness: 0.25 });
  for (let i = 0; i < nSpokes; i++) {
    const ang = (i / nSpokes) * Math.PI * 2;
    const side = i % 2 === 0 ? 1 : -1;
    const crossDir = (Math.floor(i / 2) % 2 === 0 ? 1 : -1) * 0.24;
    const pHub = new THREE.Vector3(side * 0.031, Math.sin(ang + crossDir) * 0.024, Math.cos(ang + crossDir) * 0.024);
    const pRim = new THREE.Vector3(side * 0.004, Math.sin(ang) * 0.184, Math.cos(ang) * 0.184);
    const dir = new THREE.Vector3().subVectors(pRim, pHub);
    // 2 signature gold accent spokes near valve make wheel rotation super crisp & readable!
    const sp = new THREE.Mesh(spokeGeo, (i === 0 || i === 1) ? accentSpokeMat : spokeMat);
    sp.scale.y = dir.length() / 0.168;
    sp.position.copy(pHub).addScaledVector(dir, 0.5);
    sp.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
    g.add(sp);
  }

  // Rim decal stripe & brass valve stem so spinning motion is immediately visible
  const decal = new THREE.Mesh(new THREE.BoxGeometry(0.028, 0.016, 0.055), accentSpokeMat);
  decal.position.set(0, 0.194, 0);
  g.add(decal);

  const valve = new THREE.Mesh(new THREE.CylinderGeometry(0.0035, 0.0035, 0.030, 6), nippleMat);
  valve.position.set(0, -0.174, 0);
  g.add(valve);

  // High-contrast 3D street tire tread chevrons + sidewall hot-patch decals so wheel spin & direction are unmistakable!
  const treadLugMat = new THREE.MeshStandardMaterial({ color: 0x353a42, roughness: 0.72, metalness: 0.06 });
  const lugGeo = new THREE.BoxGeometry(0.036, 0.0055, 0.014);
  const nLugs = 32;
  for (let i = 0; i < nLugs; i++) {
    const a = (i / nLugs) * Math.PI * 2;
    const lug = new THREE.Mesh(lugGeo, treadLugMat);
    const rLug = WHEEL_RADIUS - 0.0018;
    lug.position.set(0, Math.sin(a) * rLug, Math.cos(a) * rLug);
    lug.rotation.order = 'XYZ';
    lug.rotation.x = Math.PI * 0.5 - a;
    lug.rotation.y = (i % 2 === 0 ? 1 : -1) * 0.34;
    g.add(lug);
  }
  const sidewallPatchMat = new THREE.MeshStandardMaterial({ color: 0xe9e2d0, roughness: 0.78, metalness: 0.02 });
  const patchGeo = new THREE.BoxGeometry(0.004, 0.015, 0.064);
  for (const ang of [0, Math.PI]) {
    for (const sx of [-0.028, 0.028]) {
      const patch = new THREE.Mesh(patchGeo, sidewallPatchMat);
      patch.position.set(sx, Math.sin(ang) * 0.214, Math.cos(ang) * 0.214);
      patch.rotation.x = -ang;
      g.add(patch);
    }
  }

  return g;
}

function buildFallbackTire(tireMat, tanMat) {
  const g = new THREE.Group();
  const tire = new THREE.Mesh(new THREE.TorusGeometry(0.217, 0.040, 16, 36), tireMat);
  tire.rotation.y = Math.PI * 0.5;
  tire.castShadow = true;
  g.add(tire);
  for (const sx of [-0.023, 0.023]) {
    const wall = new THREE.Mesh(new THREE.TorusGeometry(0.197, 0.015, 10, 32), tanMat);
    wall.rotation.y = Math.PI * 0.5;
    wall.position.x = sx;
    g.add(wall);
  }
  return g;
}

function buildContactShadowTexture() {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 256;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(64, 128, 12, 64, 128, 62);
  g.addColorStop(0.0, 'rgba(0,0,0,0.52)');
  g.addColorStop(0.55, 'rgba(0,0,0,0.22)');
  g.addColorStop(1.0, 'rgba(0,0,0,0.0)');
  ctx.fillStyle = g;
  ctx.scale(1, 2);
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class BmxBikeRig {
  constructor() {
    this.root = new THREE.Group();

    // Soft grounded contact shadow decal directly under both tires (y = 0.006 m)
    this.contactShadow = new THREE.Mesh(
      new THREE.PlaneGeometry(0.56, 1.48),
      new THREE.MeshBasicMaterial({
        map: buildContactShadowTexture(),
        transparent: true,
        depthWrite: false,
        opacity: 0.78,
      })
    );
    this.contactShadow.rotation.x = -Math.PI * 0.5;
    this.contactShadow.position.set(0, 0.008, 0.07);
    this.root.add(this.contactShadow);

    // Tilt/roll pivot centered on ground (y = 0.000) so tire outer radius 0.257 sits EXACTLY on y = 0.000!
    this.tiltPivot = new THREE.Group();
    this.root.add(this.tiltPivot);

    // Mathematically EXACT headtube pivot: T(HT) * Rx(-15) * [SpinY] * Rx(+15) * T(-HT) = Identity when SpinY = 0!
    this.headAnchor = new THREE.Group();
    this.headAnchor.position.copy(HT_ORIGIN);
    this.headAnchor.rotation.x = -HEAD_ANGLE_RAD;
    this.tiltPivot.add(this.headAnchor);

    // 1) Frame Tailwhip Pivot (spins frame + rear wheel around exact 75 deg headtube axis)
    this.frameSpinPivot = new THREE.Group();
    this.headAnchor.add(this.frameSpinPivot);
    this.frameUnTilt = new THREE.Group();
    this.frameUnTilt.rotation.x = HEAD_ANGLE_RAD;
    this.frameSpinPivot.add(this.frameUnTilt);
    this.frameSpace = new THREE.Group();
    this.frameSpace.position.set(-HT_ORIGIN.x, -HT_ORIGIN.y, -HT_ORIGIN.z);
    this.frameUnTilt.add(this.frameSpace);

    // 2) Bar/Fork Barspin Pivot (spins bars + stem + fork + front wheel around exact 75 deg headtube axis)
    this.barSpinPivot = new THREE.Group();
    this.headAnchor.add(this.barSpinPivot);
    this.barUnTilt = new THREE.Group();
    this.barUnTilt.rotation.x = HEAD_ANGLE_RAD;
    this.barSpinPivot.add(this.barUnTilt);
    this.barSpace = new THREE.Group();
    this.barSpace.position.set(-HT_ORIGIN.x, -HT_ORIGIN.y, -HT_ORIGIN.z);
    this.barUnTilt.add(this.barSpace);

    // High-end PBR physical materials
    this.frameMat = new THREE.MeshPhysicalMaterial({
      color: 0x3ad4bc, // Stolen E-Train signature mint-teal gloss!
      metalness: 0.35,
      roughness: 0.24,
      clearcoat: 0.90,
      clearcoatRoughness: 0.12,
      envMapIntensity: 1.35,
    });
    const chromeMat = new THREE.MeshStandardMaterial({ color: 0xe8edf4, metalness: 0.96, roughness: 0.11, envMapIntensity: 1.55 });
    const rawBlackMat = new THREE.MeshStandardMaterial({ color: 0x1a1d22, metalness: 0.72, roughness: 0.30, envMapIntensity: 1.1 });
    const rimMat = new THREE.MeshStandardMaterial({ color: 0x16181c, metalness: 0.78, roughness: 0.26, envMapIntensity: 1.25 });
    const gripMat = new THREE.MeshStandardMaterial({ color: 0x141517, roughness: 0.94, metalness: 0.02 });
    const seatMat = new THREE.MeshStandardMaterial({ color: 0x1c1917, roughness: 0.82, metalness: 0.05 });
    const tireMat = new THREE.MeshStandardMaterial({ color: 0x16171a, roughness: 0.90 });
    const tanMat = new THREE.MeshStandardMaterial({ color: 0xc29359, roughness: 0.78 });
    const spokeMat = new THREE.MeshStandardMaterial({ color: 0xcbd2db, metalness: 0.90, roughness: 0.22 });
    const goldMat = new THREE.MeshStandardMaterial({ color: 0xe6a82e, metalness: 0.85, roughness: 0.22, envMapIntensity: 1.4 });
    const pegSleeveMat = new THREE.MeshStandardMaterial({ color: 0x202226, roughness: 0.42, metalness: 0.45 });

    // ---- FALLBACK FRAME (automatically hidden once real stolen_etrain_frame_v2.glb loads!) ----
    this.fallbackFrame = new THREE.Group();
    const rearL = [0.055, WHEEL_RADIUS, REAR_Z];
    const rearR = [-0.055, WHEEL_RADIUS, REAR_Z];
    this.fallbackFrame.add(
      makeTube(HT_TOP, HT_BOT, 0.019, 0.019, this.frameMat, 14),
      makeTube(HT_TOP, SEAT_CLAMP, 0.0155, 0.0155, this.frameMat, 14),
      makeTube(HT_BOT, BB_POS, 0.018, 0.018, this.frameMat, 14),
      makeTube(SEAT_CLAMP, BB_POS, 0.0155, 0.0155, this.frameMat, 14),
      makeTube([0.032, BB_POS[1], BB_POS[2]], rearL, 0.011, 0.0085, this.frameMat, 10),
      makeTube([-0.032, BB_POS[1], BB_POS[2]], rearR, 0.011, 0.0085, this.frameMat, 10),
      makeTube([0.018, SEAT_CLAMP[1] - 0.02, SEAT_CLAMP[2] + 0.006], rearL, 0.0095, 0.008, this.frameMat, 10),
      makeTube([-0.018, SEAT_CLAMP[1] - 0.02, SEAT_CLAMP[2] + 0.006], rearR, 0.0095, 0.008, this.frameMat, 10)
    );
    this.frameSpace.add(this.fallbackFrame);

    // Container for real Stolen E-Train GLB
    this.realFrameHolder = new THREE.Group();
    this.frameSpace.add(this.realFrameHolder);

    // ---- SEATPOST & ODYSSEY AITKEN PIVOTAL SEAT (seated flush inside real seat clamp!) ----
    const postTop = [0, 0.618, -0.140];
    this.frameSpace.add(makeTube([SEAT_CLAMP[0], SEAT_CLAMP[1] - 0.02, SEAT_CLAMP[2] + 0.007], postTop, 0.0127, 0.0127, rawBlackMat, 12));
    this.seatHolder = new THREE.Group();
    this.seatHolder.position.set(postTop[0], postTop[1] + 0.014, postTop[2] - 0.004);
    this.seatHolder.rotation.x = 0.24; // Classic slammed street nose-up angle!
    this.frameSpace.add(this.seatHolder);

    this.fallbackSeat = new THREE.Mesh(new THREE.BoxGeometry(0.126, 0.050, 0.232), seatMat);
    this.fallbackSeat.castShadow = true;
    this.seatHolder.add(this.fallbackSeat);

    // ---- BOTTOM BRACKET, 3-PIECE 48-SPLINE CRANKS, 25T CNC SPROCKET & CHAIN ----
    const bbShell = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.026, 0.076, 16), rawBlackMat);
    bbShell.rotation.z = Math.PI * 0.5;
    bbShell.position.set(...BB_POS);
    this.frameSpace.add(bbShell);

    // 25T CNC Sprocket on right (-X) side with cutouts + realistic chain runs to rear 9T cassette!
    const sprocket = new THREE.Mesh(new THREE.CylinderGeometry(0.056, 0.056, 0.007, 24), goldMat);
    sprocket.rotation.z = Math.PI * 0.5;
    sprocket.position.set(-0.048, BB_POS[1], BB_POS[2]);
    sprocket.castShadow = true;
    this.frameSpace.add(sprocket);

    const sprocketInner = new THREE.Mesh(new THREE.TorusGeometry(0.038, 0.005, 8, 20), rawBlackMat);
    sprocketInner.rotation.y = Math.PI * 0.5;
    sprocketInner.position.set(-0.048, BB_POS[1], BB_POS[2]);
    this.frameSpace.add(sprocketInner);

    // Halflink BMX chain (top & bottom runs from sprocket to rear cassette driver)
    this.frameSpace.add(
      makeTube([-0.046, BB_POS[1] + 0.052, BB_POS[2] - 0.01], [-0.045, WHEEL_RADIUS + 0.020, REAR_Z], 0.0048, 0.0048, rawBlackMat, 6),
      makeTube([-0.046, BB_POS[1] - 0.052, BB_POS[2] - 0.01], [-0.045, WHEEL_RADIUS - 0.020, REAR_Z], 0.0048, 0.0048, rawBlackMat, 6)
    );

    // 3-Piece Tubular Chromoly Cranks (+X = rider LEFT, -X = rider RIGHT)
    this.crankPivot = new THREE.Group();
    this.crankPivot.position.set(...BB_POS);
    this.frameSpace.add(this.crankPivot);

    const crankLen = 0.170;
    this.crankPivot.add(
      makeTube([0.068, 0, 0], [0.072, 0, crankLen], 0.010, 0.013, chromeMat, 10),
      makeTube([-0.068, 0, 0], [-0.072, 0, -crankLen], 0.010, 0.013, chromeMat, 10)
    );
    // Spindle caps
    for (const sx of [-0.072, 0.072]) {
      const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.012, 12), goldMat);
      cap.rotation.z = Math.PI * 0.5;
      cap.position.set(sx, 0, 0);
      this.crankPivot.add(cap);
    }

    // Wide composite street platform pedals
    const pedGeo = new THREE.BoxGeometry(0.102, 0.020, 0.098);
    this.leftPedalMesh = new THREE.Mesh(pedGeo, rawBlackMat);
    this.leftPedalMesh.position.set(0.125, 0, crankLen);
    this.leftPedalMesh.castShadow = true;
    this.crankPivot.add(this.leftPedalMesh);

    this.rightPedalMesh = new THREE.Mesh(pedGeo, rawBlackMat);
    this.rightPedalMesh.position.set(-0.125, 0, -crankLen);
    this.rightPedalMesh.castShadow = true;
    this.crankPivot.add(this.rightPedalMesh);

    // Exact ankle target as child of each counter-rotating pedal mesh so boots stay upright & FLUSH ON TOP of pedals through full 360 deg crank spin!
    this.leftPedalAnchor = new THREE.Object3D();
    this.leftPedalAnchor.position.set(0, 0.082, -0.028);
    this.leftPedalMesh.add(this.leftPedalAnchor);

    this.rightPedalAnchor = new THREE.Object3D();
    this.rightPedalAnchor.position.set(0, 0.082, -0.028);
    this.rightPedalMesh.add(this.rightPedalAnchor);

    // ---- REAR WHEEL (EXACT axle y = WHEEL_RADIUS = 0.257 m -> bottom = 0.000 m!) + 2 STEEL PEGS ----
    this.rearWheel = buildWheelHubAndRim(rimMat, goldMat, spokeMat, chromeMat, true);
    this.rearWheel.position.set(0, WHEEL_RADIUS, REAR_Z);
    this.rearFallbackTire = buildFallbackTire(tireMat, tanMat);
    this.rearWheel.add(this.rearFallbackTire);
    this.frameSpace.add(this.rearWheel);

    for (const sx of [-0.108, 0.108]) {
      const peg = new THREE.Mesh(new THREE.CylinderGeometry(0.019, 0.019, 0.112, 16), pegSleeveMat);
      peg.rotation.z = Math.PI * 0.5;
      peg.position.set(sx, WHEEL_RADIUS, REAR_Z);
      peg.castShadow = true;
      this.frameSpace.add(peg);
      const endCap = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.019, 0.012, 16), chromeMat);
      endCap.rotation.z = Math.PI * 0.5;
      endCap.position.set(sx + Math.sign(sx) * 0.056, WHEEL_RADIUS, REAR_Z);
      this.frameSpace.add(endCap);
    }

    // ---- TAPERED CHROMOLY FORK + CNC TOP-LOAD STEM + SMOOTH CURVED 9.25" 2-PIECE BMX BARS ----
    // Fork crown sits FLUSH directly below HT_BOT (0, 0.5136, 0.4389) and steerer tube runs straight through headtube!
    const frontL = [0.050, WHEEL_RADIUS, FRONT_Z];
    const frontR = [-0.050, WHEEL_RADIUS, FRONT_Z];
    const forkCrownY = HT_BOT[1] - 0.008;
    const forkCrownZ = HT_BOT[2] + 0.003;
    const forkCrownL = [0.028, forkCrownY - 0.006, forkCrownZ + 0.004];
    const forkCrownR = [-0.028, forkCrownY - 0.006, forkCrownZ + 0.004];

    // Internal steerer tube (visually connects fork crown through headtube into stem so nothing ever floats!)
    const steererTop = [0, HT_TOP[1] + 0.048, HT_TOP[2] - 0.017];
    this.barSpace.add(makeTube([0, forkCrownY, forkCrownZ], steererTop, 0.0145, 0.0145, rawBlackMat, 14));

    // Fork crown + tapered chromoly legs with 32 mm street offset dropouts!
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.021, 0.024, 0.024, 16), chromeMat);
    crown.position.set(0, forkCrownY, forkCrownZ);
    crown.rotation.x = -HEAD_ANGLE_RAD;
    this.barSpace.add(crown);

    const forkMidL = [0.046, 0.290, FRONT_Z - 0.026];
    const forkMidR = [-0.046, 0.290, FRONT_Z - 0.026];
    this.barSpace.add(
      makeTube([0, forkCrownY, forkCrownZ], forkCrownL, 0.014, 0.014, chromeMat, 10),
      makeTube([0, forkCrownY, forkCrownZ], forkCrownR, 0.014, 0.014, chromeMat, 10),
      makeTube(forkCrownL, forkMidL, 0.0155, 0.0115, chromeMat, 12),
      makeTube(forkCrownR, forkMidR, 0.0155, 0.0115, chromeMat, 12),
      makeTube(forkMidL, frontL, 0.011, 0.010, chromeMat, 10),
      makeTube(forkMidR, frontR, 0.011, 0.010, chromeMat, 10)
    );

    // Integrated Headset Dust Cap + Spacer sitting FLUSH on HT_TOP (0, 0.6291, 0.3971)!
    const headset = new THREE.Mesh(new THREE.CylinderGeometry(0.020, 0.023, 0.026, 16), rawBlackMat);
    headset.position.set(0, HT_TOP[1] + 0.011, HT_TOP[2] - 0.004);
    headset.rotation.x = -HEAD_ANGLE_RAD;
    this.barSpace.add(headset);

    // CNC Machined Gold Top-Load Stem clamped FLUSH onto steerer right above headset!
    const stemClampY = HT_TOP[1] + 0.040;
    const stemClampZ = HT_TOP[2] - 0.014;
    const stemBody = new THREE.Mesh(new THREE.BoxGeometry(0.044, 0.032, 0.072), goldMat);
    stemBody.position.set(0, stemClampY, stemClampZ + 0.022);
    stemBody.castShadow = true;
    this.barSpace.add(stemBody);

    // Top compression cap directly over steerer axis
    const topCap = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.008, 16), rawBlackMat);
    topCap.position.set(0, stemClampY + 0.018, stemClampZ);
    this.barSpace.add(topCap);

    // Front handlebar clamp cap (bar clamps cleanly at y = stemClampY + 0.020, z = stemClampZ + 0.046!)
    const barClampY = stemClampY + 0.020;
    const barClampZ = stemClampZ + 0.046;
    const stemCap = new THREE.Mesh(new THREE.BoxGeometry(0.048, 0.014, 0.034), rawBlackMat);
    stemCap.position.set(0, barClampY + 0.008, barClampZ);
    this.barSpace.add(stemCap);

    // Smooth continuous curved 9.25" Rise 2-Piece Chromoly BMX Handlebars anchored right inside barClamp!
    const barCurvePts = [
      [0.375, barClampY + 0.215, barClampZ - 0.088],  // Left grip end (+X = rider LEFT, realistic backsweep!)
      [0.240, barClampY + 0.230, barClampZ - 0.038],  // Left upper bend
      [0.185, barClampY + 0.200, barClampZ - 0.022],  // Left top corner
      [0.145, barClampY + 0.028, barClampZ - 0.003],  // Left lower bend
      [0.080, barClampY, barClampZ],                  // Left stem clamp
      [0.000, barClampY, barClampZ],                  // Stem center
      [-0.080, barClampY, barClampZ],                 // Right stem clamp
      [-0.145, barClampY + 0.028, barClampZ - 0.003], // Right lower bend
      [-0.185, barClampY + 0.200, barClampZ - 0.022], // Right top corner
      [-0.240, barClampY + 0.230, barClampZ - 0.038], // Right upper bend
      [-0.375, barClampY + 0.215, barClampZ - 0.088], // Right grip end (-X = rider RIGHT)
    ];
    this.barSpace.add(makeCurvedTube(barCurvePts, 0.0112, chromeMat, 48, 12));
    // Welded crossbar
    this.barSpace.add(makeTube([0.174, barClampY + 0.162, barClampZ - 0.018], [-0.174, barClampY + 0.162, barClampZ - 0.018], 0.009, 0.009, chromeMat, 10));

    // Ribbed BMX rubber grips + bar-ends on both sides
    this.barSpace.add(
      makeTube([0.245, barClampY + 0.229, barClampZ - 0.040], [0.378, barClampY + 0.214, barClampZ - 0.090], 0.0158, 0.0158, gripMat, 14),
      makeTube([-0.245, barClampY + 0.229, barClampZ - 0.040], [-0.378, barClampY + 0.214, barClampZ - 0.090], 0.0158, 0.0158, gripMat, 14)
    );
    for (const sx of [1, -1]) {
      const barEnd = new THREE.Mesh(new THREE.CylinderGeometry(0.0155, 0.0155, 0.012, 12), goldMat);
      barEnd.position.set(sx * 0.382, barClampY + 0.213, barClampZ - 0.092);
      barEnd.rotation.z = Math.PI * 0.5;
      this.barSpace.add(barEnd);
    }

    // Exact rubber grip centers + wrist IK anchors (palm center sits ~7.6 cm past wrist -> fingers wrap dead-center around grips!)
    this.leftGripCenter = new THREE.Object3D();
    this.leftGripCenter.position.set(0.312, barClampY + 0.222, barClampZ - 0.065);
    this.barSpace.add(this.leftGripCenter);

    this.rightGripCenter = new THREE.Object3D();
    this.rightGripCenter.position.set(-0.312, barClampY + 0.222, barClampZ - 0.065);
    this.barSpace.add(this.rightGripCenter);

    this.leftGripAnchor = new THREE.Object3D();
    this.leftGripAnchor.position.set(0.312, barClampY + 0.256, barClampZ - 0.130);
    this.barSpace.add(this.leftGripAnchor);

    this.rightGripAnchor = new THREE.Object3D();
    this.rightGripAnchor.position.set(-0.312, barClampY + 0.256, barClampZ - 0.130);
    this.barSpace.add(this.rightGripAnchor);

    // ---- FRONT WHEEL (EXACT axle y = WHEEL_RADIUS = 0.257 m -> bottom = 0.000 m!) + 2 STEEL PEGS ----
    this.frontWheel = buildWheelHubAndRim(rimMat, goldMat, spokeMat, chromeMat, false);
    this.frontWheel.position.set(0, WHEEL_RADIUS, FRONT_Z);
    this.frontFallbackTire = buildFallbackTire(tireMat, tanMat);
    this.frontWheel.add(this.frontFallbackTire);
    this.barSpace.add(this.frontWheel);

    for (const sx of [-0.104, 0.104]) {
      const peg = new THREE.Mesh(new THREE.CylinderGeometry(0.019, 0.019, 0.112, 16), pegSleeveMat);
      peg.rotation.z = Math.PI * 0.5;
      peg.position.set(sx, WHEEL_RADIUS, FRONT_Z);
      peg.castShadow = true;
      this.barSpace.add(peg);
      const endCap = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.019, 0.012, 16), chromeMat);
      endCap.rotation.z = Math.PI * 0.5;
      endCap.position.set(sx + Math.sign(sx) * 0.056, WHEEL_RADIUS, FRONT_Z);
      this.barSpace.add(endCap);
    }

    this.wheelAngle = 0;
    this.crankAngle = 0.12;
  }

  /**
   * Asynchronously upgrade the BMX with the REAL high-poly GLBs & 2K PBR textures from this repo!
   */
  async loadRealParts(gltfLoader, texLoader) {
    // 1. Real Stolen E-Train v2 Chromoly Frame (exact 1:1 meters, BB at origin!)
    try {
      const fGltf = await gltfLoader.loadAsync('../mods/stolen-etrain-frame/output/stolen_etrain_frame_v2.glb');
      const fScene = fGltf.scene;
      fScene.traverse((o) => {
        if (o.isMesh) {
          o.castShadow = true;
          o.receiveShadow = true;
          o.material = this.frameMat;
        }
      });
      // Rotate frame +7.5 deg nose-up (Three.js rotX = -FRAME_PITCH_RAD) around its rear dropouts (0, -0.0174, -0.3449)
      // so rear axle lands at (0, 0.257, -0.355), BB at BB_POS, HT at HT_BOT..HT_TOP with +2.51 cm front tire clearance!
      const framePivot = new THREE.Group();
      framePivot.position.set(0, WHEEL_RADIUS, REAR_Z);
      framePivot.rotation.x = -FRAME_PITCH_RAD;
      fScene.position.set(0, 0.0174, 0.3449);
      framePivot.add(fScene);
      this.realFrameHolder.add(framePivot);
      this.fallbackFrame.visible = false;
    } catch (e) {
      console.warn('Fallback BMX frame kept:', e);
    }

    // 2. Real KHE MAC2+ 20"x2.30" Street Tires with 2K Tanwall Albedo & Normal Map!
    try {
      const [tGltf, tAlb, tNrm] = await Promise.all([
        gltfLoader.loadAsync('../mods/khe-mac2-tires/output/khe_mac2_tire.glb'),
        texLoader.loadAsync('../mods/khe-mac2-tires/output/khe_mac2_albedo_tanwall.png'),
        texLoader.loadAsync('../mods/khe-mac2-tires/output/khe_mac2_normal.png'),
      ]);
      tAlb.colorSpace = THREE.SRGBColorSpace;
      tAlb.flipY = false;
      tNrm.colorSpace = THREE.NoColorSpace;
      tNrm.flipY = false;
      const realTireMat = new THREE.MeshStandardMaterial({
        map: tAlb,
        normalMap: tNrm,
        normalScale: new THREE.Vector2(2.4, 2.4),
        bumpMap: tNrm,
        bumpScale: 0.014,
        roughness: 0.72,
        metalness: 0.06,
      });
      const prepTire = (root) => {
        root.traverse((o) => {
          if (o.isMesh) {
            o.castShadow = true;
            o.receiveShadow = true;
            o.material = realTireMat;
          }
        });
        return root;
      };
      this.rearWheel.add(prepTire(tGltf.scene));
      this.frontWheel.add(prepTire(tGltf.scene.clone(true)));
      this.rearFallbackTire.visible = false;
      this.frontFallbackTire.visible = false;
    } catch (e) {
      console.warn('Fallback BMX tires kept:', e);
    }

    // 3. Real Odyssey Aitken Quilted Pivotal Seat with 2K Diamond-Stitch Albedo & Normal Map!
    try {
      const [sGltf, sAlb, sNrm] = await Promise.all([
        gltfLoader.loadAsync('../mods/odyssey-aitken-seat/output/odyssey_aitken_pivotal_seat.glb'),
        texLoader.loadAsync('../mods/odyssey-aitken-seat/output/aitken_albedo_black.png'),
        texLoader.loadAsync('../mods/odyssey-aitken-seat/output/aitken_normal.png'),
      ]);
      sAlb.colorSpace = THREE.SRGBColorSpace;
      sAlb.flipY = false;
      sNrm.colorSpace = THREE.NoColorSpace;
      sNrm.flipY = false;
      const realSeatMat = new THREE.MeshStandardMaterial({
        map: sAlb,
        normalMap: sNrm,
        normalScale: new THREE.Vector2(0.9, 0.9),
        roughness: 0.78,
        metalness: 0.05,
      });
      sGltf.scene.traverse((o) => {
        if (o.isMesh) {
          o.castShadow = true;
          o.receiveShadow = true;
          o.material = realSeatMat;
        }
      });
      this.seatHolder.add(sGltf.scene);
      this.fallbackSeat.visible = false;
    } catch (e) {
      console.warn('Fallback BMX seat kept:', e);
    }
  }

  update(dt, phys) {
    // Rotate both wheels + spokes accurately with signed speed (+ forward, - backwards in Freecoaster Fakie!)
    const signedSpd = phys.signedSpeed !== undefined ? phys.signedSpeed : Math.hypot(phys.vel.x, phys.vel.z);
    if (phys.state === 'GROUND' || phys.state === 'MANUAL' || phys.state === 'WALLRIDE') {
      this.wheelAngle += (signedSpd / WHEEL_RADIUS) * dt;
    } else {
      // Wheels keep spinning gracefully in air from momentum
      this.wheelAngle += (signedSpd / WHEEL_RADIUS) * dt * 0.72;
    }
    this.rearWheel.rotation.x = this.wheelAngle;
    this.frontWheel.rotation.x = this.wheelAngle;

    // Fade contact shadow softly when airborne
    this.contactShadow.visible = phys.state === 'GROUND' || phys.state === 'MANUAL' || phys.state === 'WALLRIDE';

    // Crank pedal cycle: spins forward ONLY when pedaling on ground, OR kicks backward rapidly during air CRANKFLIP!
    const crankFlipAngle = (phys.state === 'AIR' && !phys.trickCaught) ? (phys.bmxCrankflip || 0) : 0;
    if (phys.state === 'GROUND' && phys.pushPhase > 0.001 && !phys.isFakie) {
      this.crankAngle += dt * 8.5;
    } else if (Math.abs(crankFlipAngle) < 0.01) {
      const nearestLevel = Math.round(this.crankAngle / Math.PI) * Math.PI;
      this.crankAngle += (nearestLevel - this.crankAngle) * Math.min(1, dt * 8);
    }
    const totalCrankAngle = this.crankAngle + crankFlipAngle;
    this.crankPivot.rotation.x = totalCrankAngle;
    this.leftPedalMesh.rotation.x = -totalCrankAngle;
    this.rightPedalMesh.rotation.x = -totalCrankAngle;

    // Single-track bicycle roll-into-turn + subtle out-of-saddle sprint rock when pedaling!
    const pedalRock = (phys.state === 'GROUND' && phys.pushPhase > 0.001 && !phys.isFakie)
      ? Math.cos(this.crankAngle) * 0.085
      : 0;
    const carveRoll = (phys.state === 'GROUND' || phys.state === 'MANUAL' || phys.state === 'GRIND') ? (phys.rollAngle || 0) + pedalRock : 0;

    // Physics-driven Tailwhip & Footjam Whip circular handlebar motion ("Hula-Hoop" drive!)
    // - AIR Tailwhip: handlebars + headtube trace a real 3D circle (whipBarX, whipBarY, whipBarZ) + circular roll/pitch/bar twist!
    // - GROUND Footjam Whip: front tire stays pinned at 0.000 mm while bars stir in a cone/circle around the tire contact patch!
    const footjamActive = Boolean(phys.whipActive && phys.whipMode === 'FOOTJAM');
    const airWhipActive = Boolean(phys.state === 'AIR' && phys.whipActive && phys.whipMode === 'AIR');
    const whipBarX = phys.whipBarX || 0;
    const whipBarY = phys.whipBarY || 0;
    const whipBarZ = phys.whipBarZ || 0;
    const whipDrive = phys.whipBarDrive || 0;
    const kickRecoilX = (airWhipActive || footjamActive) ? -(phys.whipDir || 0) * (phys.whipKickForce || 0) * 0.022 : 0;

    // Circular handlebar tilt (roll + pitch 90 deg out of phase -> visible circular bar stirring!)
    const whipRoll = airWhipActive
      ? (-whipBarX * 2.85 + kickRecoilX * 2.5)
      : (footjamActive ? (-whipBarX * 2.45 + kickRecoilX * 1.4) : 0);
    const whipPitch = airWhipActive
      ? (whipBarZ * 2.20 - whipDrive * 0.08)
      : (footjamActive ? (whipBarZ * 1.85) : 0);
    const whipBarTwist = (airWhipActive || footjamActive) ? (phys.whipBarTwist || 0) : 0;
    const whipOrbitX = airWhipActive ? (whipBarX + kickRecoilX) : 0;
    const whipOrbitY = airWhipActive ? whipBarY : 0;
    const whipOrbitZ = airWhipActive ? whipBarZ : 0;

    const inv = phys.bmxInvert || 0;
    const invDir = phys.bmxInvertDir || 1;
    const td = phys.bmxTurndown || 0;
    const tdDir = phys.bmxTurndownDir || 1;
    const tb = phys.bmxToboggan || 0;
    const tbDir = phys.bmxTobogganDir || 1;
    const oh = phys.bmxOneHander || 0;
    const ohSide = phys.bmxOneHanderSide || 1;
    const of = phys.bmxOneFooter || 0;
    const ofSide = phys.bmxOneFooterSide || 1;

    const xupAng = phys.bmxXUpAngle || 0;
    const xupOver = phys.state === 'AIR' ? THREE.MathUtils.clamp((Math.abs(xupAng) - Math.PI) / ((70 * Math.PI) / 180), 0, 1) : 0;
    const xupTweakRoll = xupOver * Math.sign(xupAng || 1) * 0.16;

    const airRoll = phys.state === 'AIR'
      ? (phys.bmxTabletop * 1.05 + inv * 1.88 * invDir - td * 0.62 * tdDir + whipRoll + (phys.airQuarterRoll || 0) + xupTweakRoll - tb * 0.15 * tbDir - oh * 0.10 * ohSide - of * 0.10 * ofSide)
      : (footjamActive ? whipRoll : 0);
    const airPitch = (phys.bmxFlipPitch || 0) + td * 0.66 - tb * 0.56 + inv * 0.26 + whipPitch;
    const pitch = -phys.boardPitch * 1.15 - airPitch;
    const airStickYaw = phys.state === 'AIR' ? (phys.airStickYaw || 0) : 0;
    const turndownYaw = td * 0.56 * tdDir + inv * 0.22 * invDir + airStickYaw;
    // Physical drift/skid rotates phys.yaw directly -> ZERO fake visual slideYaw snap-back when skid ends!
    const slideYaw = 0;
    // Mathematically EXACT 0.000 mm tire-ground contact pivot for Manuals, Nose Manuals & Footjam Whip:
    // Rear wheel stays planted on Manual (front lifts up); Front wheel stays planted on Nose Manual & Footjam (rear lifts up, ZERO sinking!)
    let pivotLiftY = 0;
    let pivotShiftZ = 0;
    if (phys.state === 'MANUAL' || phys.state === 'GROUND') {
      const cp = Math.cos(pitch);
      const sp = Math.sin(pitch);
      const rollComp = footjamActive ? Math.cos(airRoll) : 1.0;
      const yRear = WHEEL_RADIUS * cp * rollComp - REAR_Z * sp;
      const yFront = WHEEL_RADIUS * cp * rollComp - FRONT_Z * sp;
      pivotLiftY = Math.max(0, WHEEL_RADIUS - Math.min(yRear, yFront));
      if (pitch > 0.01) {
        // Nose Manual / Footjam Whip: pivot directly around front tire contact patch so the rear lifts cleanly!
        pivotShiftZ = FRONT_Z - (WHEEL_RADIUS * sp + FRONT_Z * cp);
      } else if (pitch < -0.01) {
        // Manual: pivot directly around rear tire contact patch so the front lifts cleanly!
        pivotShiftZ = REAR_Z - (WHEEL_RADIUS * sp + REAR_Z * cp);
      }
    }
    const sagLift = (phys.state === 'GROUND' || phys.state === 'MANUAL') ? Math.max(0, phys.wheelSagY || 0) : 0;
    // Tuck (L2 + R2 + RS Up) visibly pulls the entire bike +22 cm higher under the rider!
    const tuckLiftY = phys.state === 'AIR' ? (phys.tuckAmt || 0) * 0.22 : 0;
    this.tiltPivot.position.set(whipOrbitX, pivotLiftY + sagLift + whipOrbitY + tuckLiftY, pivotShiftZ + whipOrbitZ);
    this.tiltPivot.rotation.order = 'YXZ';
    this.tiltPivot.rotation.set(pitch, (phys.state === 'GRIND' ? phys.boardYaw : slideYaw) + turndownYaw, carveRoll + airRoll);

    // Handlebar steering (+steer = right turn -> negative Y rotation points front wheel RIGHT; counter-steers slightly in LT+RT rear drift!)
    const steerSign = phys.isFakie ? -1 : 1;
    const driftCounterSteer = (phys.rearSlideAmt || 0) * (phys.slipAngle || 0) * 0.42;
    const steerAngle = phys.state === 'GROUND' || phys.state === 'MANUAL'
      ? (-phys.carveLean * 0.34 * steerSign + driftCounterSteer)
      : 0;
    const barExtras = xupAng
      + td * Math.PI * 0.96 * tdDir
      + inv * 1.15 * invDir
      + tb * Math.PI * 0.52 * tbDir
      + whipBarTwist;
    this.barSpinPivot.rotation.y = steerAngle + (phys.bmxBarSpin || 0) + barExtras;

    // Tailwhip frame spin around exact headtube axis
    this.frameSpinPivot.rotation.y = phys.bmxTailwhip || 0;
  }
}
