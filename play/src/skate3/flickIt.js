/**
 * play/src/skate3/flickIt.js
 * Direct port of Skate 3 TU3 Flick-It Gesture Recognition & Mapping:
 *   - skate-core/src/input/gesture.rs (Pattern, Node, Recognizer, TU3 score & difficulty strength)
 *   - skate-game/src/input/gesture_input.rs (Y-negation, 0.1 deadzone, HoldPattern, permitted())
 *   - skate-game/src/input/gesture_catalog.rs & gesture_mapping.rs & gesture_mapping_data.rs
 *
 * Includes the complete Skate 3 PAT pattern bank (Regular stance authoring order,
 * automatically mirrored for Goofy & Switch via the exact TU3 gesture_mapping_data tables):
 *   - Ground / Nollie / Manual / Grind-exit (30 tricks: Ollie, Kickflip, Heelflip, PopShuvit,
 *     FSPopShuvit, VarialKickflip, VarialHeelflip, Hardflip, InwardHeelflip, 360PopShuvit,
 *     FS360PopShuvit, 360Flip, Laserflip, 360Hardflip, 360InwardHeelflip + all 15 Nollie variants)
 *   - Air Late Flips (L_F_Kickflip, L_F_Heelflip, L_B_Kickflip, L_B_Heelflip, L_BS_Shuvit, L_FS_Shuvit)
 *   - Air Fingerflips (FingerFlip, FS_Varial, BS_Varial)
 *   - Left-stick Body Flips (FrontFlip, BackFlip) & Reverts (SlideFs180, SlideBs180)
 */

// Exact TU3 Gesture Mapping Table (Regular -> Mirrored, DarkCatch category)
// Mirrors gesture_mapping_data.rs verbatim for Square, Nose, and Tail groups.
const SQUARE_MAP = new Map([
  ['Ollie',              ['Ollie',              'Ollie',              1]],
  ['PopShuvit',          ['PopShuvit',          'FSPopShuvit',        1]],
  ['FSPopShuvit',        ['FSPopShuvit',        'PopShuvit',          2]],
  ['VarialKickflip',     ['VarialKickflip',     'VarialHeelflip',     1]],
  ['VarialHeelflip',     ['VarialHeelflip',     'VarialKickflip',     2]],
  ['Hardflip',           ['Hardflip',           'InwardHeelflip',     1]],
  ['InwardHeelflip',     ['InwardHeelflip',     'Hardflip',           2]],
  ['360PopShuvit',       ['360PopShuvit',       'FS360PopShuvit',     1]],
  ['FS360PopShuvit',     ['FS360PopShuvit',     '360PopShuvit',       2]],
  ['360Flip',            ['360Flip',            'Laserflip',          0]],
  ['Laserflip',          ['Laserflip',          '360Flip',            0]],
  ['360Hardflip',        ['360Hardflip',        '360InwardHeelflip',  0]],
  ['360InwardHeelflip',  ['360InwardHeelflip',  '360Hardflip',        0]],
  ['Kickflip',           ['Kickflip',           'Heelflip',           0]],
  ['Heelflip',           ['Heelflip',           'Kickflip',           0]],
  ['Nollie',             ['Nollie',             'Nollie',             3]],
  ['N_PopShuvit',        ['N_PopShuvit',        'N_FSPopShuvit',      3]],
  ['N_FSPopShuvit',      ['N_FSPopShuvit',      'N_PopShuvit',        4]],
  ['N_VarialKickflip',   ['N_VarialKickflip',   'N_VarialHeelflip',   3]],
  ['N_VarialHeelflip',   ['N_VarialHeelflip',   'N_VarialKickflip',   4]],
  ['N_Hardflip',         ['N_Hardflip',         'N_InwardHeelflip',   3]],
  ['N_InwardHeelflip',   ['N_InwardHeelflip',   'N_Hardflip',         4]],
  ['N_360PopShuvit',     ['N_360PopShuvit',     'N_FS360PopShuvit',   3]],
  ['N_FS360PopShuvit',   ['N_FS360PopShuvit',   'N_360PopShuvit',     4]],
  ['N_360Flip',          ['N_360Flip',          'N_Laserflip',        0]],
  ['N_Laserflip',        ['N_Laserflip',        'N_360Flip',          0]],
  ['N_360Hardflip',      ['N_360Hardflip',      'N_360InwardHeelflip', 0]],
  ['N_360InwardHeelflip',['N_360InwardHeelflip','N_360Hardflip',      0]],
  ['N_Kickflip',         ['N_Kickflip',         'N_Heelflip',         0]],
  ['N_Heelflip',         ['N_Heelflip',         'N_Kickflip',         0]],
  // Air late flips & fingerflips
  ['L_F_Kickflip',       ['L_F_Kickflip',       'L_F_Heelflip',       0]],
  ['L_F_Heelflip',       ['L_F_Heelflip',       'L_F_Kickflip',       0]],
  ['L_B_Kickflip',       ['L_B_Kickflip',       'L_B_Heelflip',       0]],
  ['L_B_Heelflip',       ['L_B_Heelflip',       'L_B_Kickflip',       0]],
  ['L_BS_Shuvit',        ['L_BS_Shuvit',        'L_FS_Shuvit',        0]],
  ['L_FS_Shuvit',        ['L_FS_Shuvit',        'L_BS_Shuvit',        0]],
  ['FingerFlip',         ['FingerFlip',         'FingerFlip',         0]],
  ['FS_Varial',          ['FS_Varial',          'BS_Varial',          0]],
  ['BS_Varial',          ['BS_Varial',          'FS_Varial',          0]],
  ['FrontFlip',          ['FrontFlip',          'FrontFlip',          0]],
  ['BackFlip',           ['BackFlip',           'BackFlip',           0]],
  ['SlideFs180',         ['SlideFs180',         'SlideBs180',         0]],
  ['SlideBs180',         ['SlideBs180',         'SlideFs180',         0]],
]);

const HOLD_CAPABLE = new Set(['Kickflip', 'Heelflip', 'N_Kickflip', 'N_Heelflip']);

function distSq2(a, b) {
  const dx = a[0] - b[0];
  const dy = a[1] - b[1];
  return dx * dx + dy * dy;
}

/**
 * Exact port of TU3 Recognizer (skate-core/src/input/gesture.rs).
 * Samples arrive in PAT Y-down space ([x, -y] from standard Y-up stick).
 */
export class GestureRecognizer {
  /**
   * @param {Array<{name: string, points: Array<[number, number]>, tolerance: number}>} patterns
   */
  constructor(patterns) {
    this.patterns = patterns.map((p) => ({
      name: p.name,
      points: p.points,
      toleranceSquared: p.tolerance * p.tolerance,
    }));
    this.nodes = this.patterns.map(() => ({
      active: false,
      complete: false,
      next: 0,
      elapsed: 0,
      misses: 0,
      distance: 0,
    }));
    this.hasPreviousSample = false;
    this.refractory = false;
    this.heldIndex = -1;
  }

  reset() {
    for (let i = 0; i < this.nodes.length; i++) {
      const n = this.nodes[i];
      n.active = false;
      n.complete = false;
      n.next = 0;
      n.elapsed = 0;
      n.misses = 0;
      n.distance = 0;
    }
    this.hasPreviousSample = false;
    this.refractory = false;
    this.heldIndex = -1;
  }

  /** Held messages checked before recognition (826962D8). */
  held(sample) {
    if (this.heldIndex >= 0) {
      const p = this.patterns[this.heldIndex];
      const last = p.points[p.points.length - 1];
      if (distSq2(last, sample) > p.toleranceSquared) {
        this.heldIndex = -1;
      }
    }
    return this.heldIndex >= 0 ? this.patterns[this.heldIndex].name : null;
  }

  /** Exact TU3 826972B8 score function. */
  _nodeScore(node, count) {
    const mean = Math.min(Math.max(node.distance, 0.15) / count, 0.15);
    return (count * count * count * count) / (mean * Math.max(1, node.elapsed));
  }

  /**
   * Advance all pattern nodes by one 60Hz sample.
   * @param {[number, number]} sample Stick [x, y] in PAT Y-down coordinates
   * @param {number} maximumMisses Recognizer culling threshold (stock right_stick = 5..7)
   * @param {number} difficulty 0=Easy, 1=Normal, 2=Hardcore
   */
  sample(sample, maximumMisses = 6, difficulty = 1) {
    if (this.refractory) {
      for (let i = 0; i < this.nodes.length; i++) {
        const n = this.nodes[i];
        n.active = false;
        n.complete = false;
        n.next = 0;
        n.elapsed = 0;
        n.misses = 0;
        n.distance = 0;
      }
      this.refractory = false;
      return null;
    }
    if (!this.hasPreviousSample) {
      this.hasPreviousSample = true;
      return null;
    }

    let bestIdx = -1;
    let bestScore = -1;

    for (let i = 0; i < this.patterns.length; i++) {
      const p = this.patterns[i];
      const n = this.nodes[i];
      if (!n.active) {
        const d = distSq2(p.points[0], sample);
        if (d <= p.toleranceSquared) {
          n.active = true;
          n.complete = false;
          n.next = 1;
          n.elapsed = 1;
          n.misses = 0;
          n.distance = d;
        }
      } else if (!n.complete) {
        const d = distSq2(p.points[n.next], sample);
        if (d <= p.toleranceSquared) {
          n.distance += d;
          n.elapsed = (n.elapsed + 1) & 0x3ff;
          if (n.next + 1 === p.points.length) {
            n.complete = true;
          } else {
            n.next += 1;
            n.misses = 0;
          }
        } else {
          // Holding the first point (anticipation crouch!) does NOT age the gesture
          if (n.next !== 1 || distSq2(p.points[0], sample) > p.toleranceSquared) {
            n.elapsed = (n.elapsed + 1) & 0x3ff;
            n.misses = (n.misses + 1) & 0x3f;
          }
          if (n.misses > maximumMisses) {
            n.active = false;
            n.complete = false;
            n.next = 0;
            n.elapsed = 0;
            n.misses = 0;
            n.distance = 0;
          }
        }
      }

      if (n.complete) {
        const sc = this._nodeScore(n, p.points.length);
        if (bestIdx < 0 || sc > bestScore) {
          bestIdx = i;
          bestScore = sc;
        }
      }
    }

    if (bestIdx < 0) return null;

    const p = this.patterns[bestIdx];
    const n = this.nodes[bestIdx];
    const ratio = n.elapsed / p.points.length;
    // Exact TU3 822249B4 / 821E63E8 difficulty curve:
    // Hardcore (2) = (1.5, 3.0); Easy/Normal (0,1) = (1.75, 4.4)
    const low = difficulty === 2 ? 1.5 : 1.75;
    const high = difficulty === 2 ? 3.0 : 4.4;
    let strength;
    if (ratio <= low) strength = 1.0;
    else if (ratio >= high) strength = 0.0;
    else {
      const slope = 1.0 / (low - high);
      strength = slope * ratio - slope * high;
    }

    this.refractory = true;
    this.heldIndex = bestIdx;
    return {
      name: p.name,
      pattern: bestIdx,
      strength: Math.max(0, Math.min(1, strength)),
      distance: n.distance,
      elapsed: n.elapsed,
    };
  }
}

// Helper to mirror PAT patterns vertically (Tail -> Nose / Nollie)
function mirrorY(points) {
  return points.map(([x, y]) => [x, -y]);
}
// Helper to mirror PAT patterns horizontally (Kickflip <-> Heelflip, 360Flip <-> Laserflip)
function mirrorX(points) {
  return points.map(([x, y]) => [-x, y]);
}

/**
 * Authored Skate 3 PAT coordinates (PAT Y-down space: +y = stick DOWN, -y = stick UP).
 * Directly calibrated against the verbatim 360Flip pattern in gesture.rs and N_InwardHeelflip
 * in trick_turn.rs. Higher-point scoops naturally outscore 2-point flips via count^4 in _nodeScore!
 */
function buildGroundPatterns() {
  const tol2 = 0.44; // 2-point straight/diagonal flips
  const tol3 = 0.45; // 3-point scoops (shuvits, varials, hardflips, inwards)
  const tol4 = 0.44; // 4-point 360 scoops (exact 360Flip = 0.4..0.44)

  // Verbatim TU3 360Flip from gesture.rs L195-199!
  const treFlipPts = [
    [-0.965714, 0.268571],
    [-0.497143, 0.84],
    [0.211429, 0.988571],
    [0.908571, -0.405714],
  ];
  const laserFlipPts = mirrorX(treFlipPts);

  // 360 Hardflip (FS 360 scoop + Kickflip flick up-right) & 360 Inward Heel (BS 360 scoop + Heelflip flick up-left)
  const hard360Pts = [
    [0.965714, 0.268571],
    [0.497143, 0.84],
    [-0.211429, 0.988571],
    [0.86, -0.50],
  ];
  const inward360Pts = mirrorX(hard360Pts);

  // 360 Pop Shuvit (BS: left -> bottom -> right) & FS 360 Pop Shuvit (right -> bottom -> left)
  const shuv360Pts = [
    [-0.95, 0.12],
    [-0.45, 0.88],
    [0.45, 0.88],
    [0.95, 0.05],
  ];
  const fsShuv360Pts = mirrorX(shuv360Pts);

  // Varial Kickflip (bottom -> bottom-right -> up-right) & Varial Heelflip (mirror X)
  const varialKfPts = [
    [-0.30, 0.92],
    [0.45, 0.86],
    [0.86, -0.52],
  ];
  const varialHfPts = mirrorX(varialKfPts);

  // Hardflip (bottom-right -> bottom-left -> up-right) & Inward Heelflip (bottom-left -> bottom-right -> up-left)
  // Matches trick_turn.rs N_InwardHeelflip verbatim when Y-mirrored!
  const inwardHfPts = [
    [-0.62, 0.79],
    [0.31, 0.93],
    [-0.76, -0.65],
  ];
  const hardflipPts = mirrorX(inwardHfPts);

  // 180 Pop Shuvit (BS: down -> down-right -> right) & FS Pop Shuvit (down -> down-left -> left)
  const popShuvPts = [
    [0.0, 0.96],
    [0.62, 0.76],
    [0.94, 0.05],
  ];
  const fsPopShuvPts = mirrorX(popShuvPts);

  // Straight Ollie, Kickflip (down -> up-right), Heelflip (down -> up-left)
  const olliePts = [[0.0, 0.94], [0.0, -0.94]];
  const kickflipPts = [[0.0, 0.94], [0.78, -0.62]];
  const heelflipPts = mirrorX(kickflipPts);

  const base = [
    { name: 'Ollie',              points: olliePts,      tolerance: 0.42 },
    { name: 'Kickflip',           points: kickflipPts,   tolerance: tol2 },
    { name: 'Heelflip',           points: heelflipPts,   tolerance: tol2 },
    { name: 'PopShuvit',          points: popShuvPts,    tolerance: tol3 },
    { name: 'FSPopShuvit',        points: fsPopShuvPts,  tolerance: tol3 },
    { name: 'VarialKickflip',     points: varialKfPts,   tolerance: tol3 },
    { name: 'VarialHeelflip',     points: varialHfPts,   tolerance: tol3 },
    { name: 'Hardflip',           points: hardflipPts,   tolerance: tol3 },
    { name: 'InwardHeelflip',     points: inwardHfPts,   tolerance: tol3 },
    { name: '360PopShuvit',       points: shuv360Pts,    tolerance: tol4 },
    { name: 'FS360PopShuvit',     points: fsShuv360Pts,  tolerance: tol4 },
    { name: '360Flip',            points: treFlipPts,    tolerance: tol4 },
    { name: 'Laserflip',          points: laserFlipPts,  tolerance: tol4 },
    { name: '360Hardflip',        points: hard360Pts,    tolerance: tol4 },
    { name: '360InwardHeelflip',  points: inward360Pts,  tolerance: tol4 },
  ];

  // Add all 15 Nollie (top-of-stick) patterns as exact Y-reflections!
  const all = [...base];
  for (const b of base) {
    const nName = b.name === 'Ollie' ? 'Nollie' : `N_${b.name}`;
    all.push({
      name: nName,
      points: mirrorY(b.points),
      tolerance: b.tolerance,
    });
  }
  return all;
}

/** Air late-flips (skater_air.pat): quick center -> edge flicks while airborne */
function buildAirPatterns() {
  const tol = 0.46;
  return [
    { name: 'L_F_Kickflip', points: [[0.0, 0.0], [0.85, -0.45]], tolerance: tol },
    { name: 'L_F_Heelflip', points: [[0.0, 0.0], [-0.85, -0.45]], tolerance: tol },
    { name: 'L_B_Kickflip', points: [[0.0, 0.0], [0.85, 0.45]], tolerance: tol },
    { name: 'L_B_Heelflip', points: [[0.0, 0.0], [-0.85, 0.45]], tolerance: tol },
    { name: 'L_BS_Shuvit',  points: [[0.0, 0.65], [0.88, 0.15]], tolerance: tol },
    { name: 'L_FS_Shuvit',  points: [[0.0, 0.65], [-0.88, 0.15]], tolerance: tol },
  ];
}

/** Air fingerflips while holding a grab (skater_fingerflip.pat) */
function buildFingerFlipPatterns() {
  const tol = 0.48;
  return [
    { name: 'FingerFlip', points: [[0.0, 0.85], [0.0, -0.85]], tolerance: tol },
    { name: 'FingerFlip', points: [[0.0, -0.85], [0.0, 0.85]], tolerance: tol },
    { name: 'FS_Varial',  points: [[0.0, 0.85], [-0.85, 0.0]], tolerance: tol },
    { name: 'BS_Varial',  points: [[0.0, 0.85], [0.85, 0.0]], tolerance: tol },
  ];
}

/** Left-stick gestures (skaterls.pat): FrontFlip / BackFlip when grabbing in air, Reverts on ground */
function buildLeftStickPatterns() {
  const tol = 0.45;
  return [
    // Stick UP in PAT space is -y -> FrontFlip; Stick DOWN in PAT space is +y -> BackFlip
    { name: 'FrontFlip',  points: [[0.0, 0.0], [0.0, -0.88]], tolerance: tol },
    { name: 'BackFlip',   points: [[0.0, 0.0], [0.0, 0.88]], tolerance: tol },
    { name: 'SlideFs180', points: [[0.90, 0.0], [0.0, 0.85], [-0.90, 0.0]], tolerance: 0.48 },
    { name: 'SlideBs180', points: [[-0.90, 0.0], [0.0, 0.85], [0.90, 0.0]], tolerance: 0.48 },
  ];
}

/**
 * Resolve raw recognized pattern name through exact TU3 stance-mirror & DarkCatch table
 * (gesture_mapping.rs::select).
 * @param {string} rawName
 * @param {boolean} mirrored True when riding Goofy or Switch-Regular (footSign < 0)
 * @param {boolean} darkCatch True when RB / DarkCatch is held
 * @param {'Square'|'Nose'|'Tail'} group Manual/grind pop group (Nose forces Nollie, Tail forces Ollie)
 */
export function mapGestureToTrick(rawName, mirrored, darkCatch = false, group = 'Square') {
  const row = SQUARE_MAP.get(rawName);
  if (!row) return rawName;
  let normalName = row[0];
  let mirroredName = row[1];
  let darkCat = row[2];

  // Match Nose / Tail group overrides from gesture_mapping_data.rs
  if (group === 'Nose' && !rawName.startsWith('N_') && rawName !== 'Nollie') {
    if (rawName === 'PopShuvit' || rawName === '360PopShuvit') {
      normalName = 'N_PopShuvit'; mirroredName = 'N_FSPopShuvit'; darkCat = 3;
    } else if (rawName === 'FSPopShuvit' || rawName === 'FS360PopShuvit') {
      normalName = 'N_FSPopShuvit'; mirroredName = 'N_PopShuvit'; darkCat = 4;
    } else {
      normalName = 'Nollie'; mirroredName = 'Nollie'; darkCat = 3;
    }
  } else if (group === 'Tail' && (rawName.startsWith('N_') || rawName === 'Nollie')) {
    if (rawName === 'N_PopShuvit' || rawName === 'N_360PopShuvit') {
      normalName = 'PopShuvit'; mirroredName = 'FSPopShuvit'; darkCat = 1;
    } else if (rawName === 'N_FSPopShuvit' || rawName === 'N_FS360PopShuvit') {
      normalName = 'FSPopShuvit'; mirroredName = 'PopShuvit'; darkCat = 2;
    } else {
      normalName = 'Ollie'; mirroredName = 'Ollie'; darkCat = 1;
    }
  }

  if (darkCatch && darkCat !== 0) {
    if ((darkCat === 2 && !mirrored) || (darkCat === 1 && mirrored)) return 'Heelflip';
    if ((darkCat === 3 && mirrored) || (darkCat === 4 && !mirrored)) return 'N_Heelflip';
    if ((darkCat === 3 && !mirrored) || (darkCat === 4 && mirrored)) return 'N_Kickflip';
    return 'Kickflip';
  }
  return mirrored ? mirroredName : normalName;
}

/**
 * Skate 3 GestureInput runtime (exact port of skate-game/src/input/gesture_input.rs).
 * Runs at 60 Hz over both sticks with live trail history for the Skate 3 HUD visualizer!
 */
export class Skate3GestureInput {
  constructor() {
    this.groundRec = new GestureRecognizer(buildGroundPatterns());
    this.airRec = new GestureRecognizer(buildAirPatterns());
    this.fingerRec = new GestureRecognizer(buildFingerFlipPatterns());
    this.leftRec = new GestureRecognizer(buildLeftStickPatterns());
    this.heldPattern = null;
    this.maxMissesRight = 7;
    this.maxMissesLeft = 6;
    this.stickTrail = []; // Recent [x, y] Y-up samples for optional Flick-It HUD display
    this._accum = 0;
  }

  reset() {
    this.groundRec.reset();
    this.airRec.reset();
    this.fingerRec.reset();
    this.leftRec.reset();
    this.heldPattern = null;
    this.stickTrail.length = 0;
    this._accum = 0;
  }

  /**
   * Step at 60Hz (1/60s) matching TU3 GameInputManager::Update.
   * @returns {{ groundEvent, airEvent, fingerEvent, leftEvent, holdPattern: boolean }}
   */
  step(dt, lx, ly, rx, ry, difficulty = 1, state = 'GROUND', grabbing = false, pushing = false) {
    // Store trail for HUD visualizer
    if (Math.hypot(rx, ry) > 0.08) {
      this.stickTrail.push([rx, ry]);
      if (this.stickTrail.length > 16) this.stickTrail.shift();
    } else if (this.stickTrail.length > 0) {
      this.stickTrail.shift();
    }

    const out = {
      groundEvent: null,
      airEvent: null,
      fingerEvent: null,
      leftEvent: null,
      holdPattern: false,
    };

    // Quantize to 60 Hz ticks so elapsed counts match TU3 PAT timing independent of 60/120/144Hz FPS!
    this._accum += Math.min(dt, 0.05);
    const TICK = 1 / 60;
    while (this._accum >= TICK) {
      this._accum -= TICK;
      // Native manager negates Y & applies 0.1 per-axis deadzone (gesture_input.rs L61)
      const rs = [Math.abs(rx) < 0.1 ? 0 : rx, Math.abs(-ry) < 0.1 ? 0 : -ry];
      const ls = [Math.abs(lx) < 0.1 ? 0 : lx, Math.abs(-ly) < 0.1 ? 0 : -ly];

      const maxMissR = difficulty === 2 ? 5 : this.maxMissesRight;

      // Held check precedes new matches (826962D8)
      const heldGround = this.groundRec.held(rs);
      if (heldGround && this.heldPattern && heldGround.toLowerCase() === this.heldPattern.toLowerCase()) {
        out.holdPattern = true;
      }

      if (state === 'GROUND' || state === 'MANUAL' || state === 'GRIND') {
        const gRes = this.groundRec.sample(rs, maxMissR, difficulty);
        if (gRes) {
          if (HOLD_CAPABLE.has(gRes.name)) this.heldPattern = gRes.name;
          else this.heldPattern = null;
          out.groundEvent = gRes;
        }
        // Reset air recognizers while grounded
        this.airRec.reset();
        this.fingerRec.reset();
      } else if (state === 'AIR') {
        // Check fingerflips if grabbing, otherwise late flips
        if (grabbing) {
          const fRes = this.fingerRec.sample(rs, maxMissR, difficulty);
          if (fRes) out.fingerEvent = fRes;
        } else {
          const aRes = this.airRec.sample(rs, maxMissR, difficulty);
          if (aRes) out.airEvent = aRes;
        }
        // Keep ground recognizer ticking for hold-pattern multi-flip continuation
        if (!out.holdPattern) {
          const gHold = this.groundRec.held(rs);
          if (gHold && this.heldPattern && gHold.toLowerCase() === this.heldPattern.toLowerCase()) {
            out.holdPattern = true;
          }
        }
      }

      // Left stick (FrontFlip / BackFlip when grabbing & not pushing, or Revert on ground)
      const lRes = this.leftRec.sample(ls, this.maxMissesLeft, difficulty);
      if (lRes) {
        if ((lRes.name === 'FrontFlip' || lRes.name === 'BackFlip')) {
          if (grabbing && !pushing) out.leftEvent = lRes;
        } else if (state === 'GROUND') {
          out.leftEvent = lRes;
        }
      }
    }

    return out;
  }
}
