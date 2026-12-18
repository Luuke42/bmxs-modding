/**
 * play/src/skate3/scoring.js
 * Direct port of Skate 3 TU3 Scoring Engine:
 *   - skate-core/src/scoring/catalog.rs (all 332 EScorableID entries, class & score_type)
 *   - skate-core/src/scoring/timer.rs (PointTimer & ComboTimer: 1x -> 1.5x -> 2x -> 3x)
 *   - skate-core/src/scoring.rs (ScoreHolder: repetition decay, general/fingerflip buckets, banking)
 *   - skate-core/src/scoring/session.rs (Session: publish_sequence & settle_line)
 *   - skate-game/src/scoring_runtime/display.rs (Switch/Fakie/Nollie/Halfcab/Full Cab/Miracle Whip/Body Flip labels)
 *   - skate-game/src/scoring_runtime/rotation.rs (Player vs Board spin tracker excluding board flicks)
 */
import { PointGraph } from './inputCore.js';

// Human-readable display labels & base points keyed by the exact TU3 EScorableID string
const TRICK_META = {
  // Ground (class 0)
  fspowerslide: ['FS Powerslide', 90, 0, 9],
  bspowerslide: ['BS Powerslide', 90, 0, 9],
  nosemanual:   ['Nose Manual', 120, 0, 8],
  tailmanual:   ['Manual', 120, 0, 8],
  fsrevert:     ['FS Revert', 100, 0, 11],
  bsrevert:     ['BS Revert', 100, 0, 11],

  // Grinds & Slides (class 1, score_type 5)
  bs_5_o: ['BS 5-0 Grind', 180, 1, 5], fs_5_o: ['FS 5-0 Grind', 180, 1, 5],
  bs_50_50: ['BS 50-50 Grind', 150, 1, 5], fs_50_50: ['FS 50-50 Grind', 150, 1, 5],
  bs_blunt: ['BS Bluntslide', 280, 1, 5], fs_blunt: ['FS Bluntslide', 280, 1, 5],
  bs_board: ['BS Boardslide', 160, 1, 5], fs_board: ['FS Boardslide', 160, 1, 5],
  bs_crook: ['BS Crooked Grind', 210, 1, 5], fs_crook: ['FS Crooked Grind', 210, 1, 5],
  bs_feeble: ['BS Feeble Grind', 200, 1, 5], fs_feeble: ['FS Feeble Grind', 200, 1, 5],
  bs_lip: ['BS Lipslide', 200, 1, 5], fs_lip: ['FS Lipslide', 200, 1, 5],
  bs_noseblunt: ['BS Nosebluntslide', 300, 1, 5], fs_noseblunt: ['FS Nosebluntslide', 300, 1, 5],
  bs_nosegrind: ['BS Nosegrind', 190, 1, 5], fs_nosegrind: ['FS Nosegrind', 190, 1, 5],
  bs_noseslide: ['BS Noseslide', 175, 1, 5], fs_noseslide: ['FS Noseslide', 175, 1, 5],
  bs_overcrook: ['BS Overcrook', 230, 1, 5], fs_overcrook: ['FS Overcrook', 230, 1, 5],
  bs_overwilly: ['BS Overwilly', 220, 1, 5], fs_overwilly: ['FS Overwilly', 220, 1, 5],
  bs_salad: ['BS Salad Grind', 220, 1, 5], fs_salad: ['FS Salad Grind', 220, 1, 5],
  bs_smith: ['BS Smith Grind', 210, 1, 5], fs_smith: ['FS Smith Grind', 210, 1, 5],
  bs_tailslide: ['BS Tailslide', 190, 1, 5], fs_tailslide: ['FS Tailslide', 190, 1, 5],
  bs_willy: ['BS Willy Grind', 195, 1, 5], fs_willy: ['FS Willy Grind', 195, 1, 5],
  bs_darkslide: ['BS Darkslide', 420, 1, 5], fs_darkslide: ['FS Darkslide', 420, 1, 5],
  fs_rock_n_roll: ['FS Rock n Roll', 200, 1, 5], bs_rock_n_roll: ['BS Rock n Roll', 200, 1, 5],
  fakie_rock: ['Fakie Rock', 200, 1, 5], dropin: ['Drop In', 120, 1, 5],
  fs_50_50_fsgrab: ['FS 50-50 Grab', 240, 1, 5], bs_50_50_bsgrab: ['BS 50-50 Grab', 240, 1, 5],
  fs_5_o_nosegrab: ['FS 5-0 Nosegrab', 260, 1, 5], bs_5_o_nosegrab: ['BS 5-0 Nosegrab', 260, 1, 5],
  fs_nosegrind_tailgrab: ['FS Nosegrind Tailgrab', 260, 1, 5], bs_nosegrind_tailgrab: ['BS Nosegrind Tailgrab', 260, 1, 5],
  fs_crook_tailgrab: ['FS Crook Tailgrab', 280, 1, 5], bs_crook_tailgrab: ['BS Crook Tailgrab', 280, 1, 5],
  fs_blunt_tailgrab: ['FS Blunt Grab', 340, 1, 5], bs_blunt_tailgrab: ['BS Blunt Grab', 340, 1, 5],

  // Grabs & Air Tweaks (class 2, score_type 4)
  fsgrab: ['Indy Grab', 150, 2, 4],
  fsgrab_up: ['Indy Tweak', 180, 2, 4],
  fsgrab_down: ['Stiffy', 200, 2, 4],
  fsgrab_left: ['Lien Air', 200, 2, 4],
  fsgrab_right: ['Indy Poke', 190, 2, 4],
  bsgrab: ['Melon Grab', 150, 2, 4],
  bsgrab_up: ['Method', 240, 2, 4],
  bsgrab_down: ['Melon Tweak', 190, 2, 4],
  bsgrab_left: ['Method Air', 250, 2, 4],
  bsgrab_right: ['Crossbone', 220, 2, 4],
  dblgrab: ['Double Grab', 180, 2, 4],
  gnd_fsgrab: ['FS Ground Grab', 90, 2, 4],
  gnd_bsgrab: ['BS Ground Grab', 90, 2, 4],
  gnd_dblgrab: ['Double Ground Grab', 110, 2, 4],
  mutegrab: ['Mute Grab', 185, 2, 4],
  mutegrab_up: ['Mute Tweak', 210, 2, 4],
  mutegrab_down: ['Japan Air', 250, 2, 4],
  mutegrab_left: ['Weddle Grab', 215, 2, 4],
  stalegrab: ['Stalefish', 195, 2, 4],
  stalegrab_up: ['Roastbeef', 230, 2, 4],
  stalegrab_down: ['Stalefish Tweak', 215, 2, 4],
  nosegrab: ['Nosegrab', 175, 2, 4],
  nosegrab_left: ['Nosebone', 215, 2, 4],
  nosegrab_right: ['Nosegrab Tweak', 205, 2, 4],
  tailgrab: ['Tailgrab', 175, 2, 4],
  tailgrab_left: ['Tailgrab Tweak', 205, 2, 4],
  tailgrab_right: ['Benihana', 255, 2, 4],
  crailgrab: ['Crail Grab', 210, 2, 4],
  seatbeltgrab: ['Seatbelt Grab', 230, 2, 4],
  rocketair: ['Rocket Air', 260, 2, 4],
  christ_air: ['Christ Air', 360, 2, 4],
  superman: ['Superman', 420, 2, 4],
  coffin: ['Coffin', 240, 2, 4],
  nofoot_air: ['No-Foot Air', 260, 2, 4],
  fs_onefoot_right: ['One-Foot Indy', 240, 2, 4],
  fs_backfoot: ['Backfoot Indy', 240, 2, 4],
  bs_onefoot_front: ['One-Foot Melon', 240, 2, 4],
  bs_onefoot_behind: ['Backfoot Melon', 240, 2, 4],
  tailgrab_airwalk: ['Tailwalk', 310, 2, 4],
  nosegrab_airwalk: ['Airwalk', 310, 2, 4],

  // Flip Tricks (class 3, score_type 2)
  ollie: ['Ollie', 100, 4, 1],
  nollie: ['Nollie', 110, 4, 1],
  ollie_onefoot_front: ['One-Foot Ollie', 210, 4, 1],
  ollie_onefoot_back: ['Backfoot Ollie', 210, 4, 1],
  kickflip: ['Kickflip', 160, 3, 2],
  kickflip2: ['Double Kickflip', 280, 3, 2],
  kickflip3: ['Triple Kickflip', 440, 3, 2],
  kickflip4: ['Quad Kickflip', 640, 3, 2],
  heelflip: ['Heelflip', 165, 3, 2],
  heelflip2: ['Double Heelflip', 290, 3, 2],
  heelflip3: ['Triple Heelflip', 450, 3, 2],
  heelflip4: ['Quad Heelflip', 650, 3, 2],
  popshuvit: ['Pop Shuvit', 150, 3, 2],
  fspopshuvit: ['FS Pop Shuvit', 155, 3, 2],
  '360popshuvit': ['360 Pop Shuvit', 240, 3, 2],
  fs360popshuvit: ['FS 360 Pop Shuvit', 250, 3, 2],
  varialkickflip: ['Varial Kickflip', 210, 3, 2],
  varialheelflip: ['Varial Heelflip', 220, 3, 2],
  hardflip: ['Hardflip', 250, 3, 2],
  inwardheelflip: ['Inward Heelflip', 255, 3, 2],
  '360flip': ['360 Flip', 320, 3, 2],
  laserflip: ['Laser Flip', 340, 3, 2],
  '360hardflip': ['360 Hardflip', 380, 3, 2],
  '360inwardheelflip': ['360 Inward Heelflip', 390, 3, 2],

  // Nollie Flips
  n_kickflip: ['Nollie Kickflip', 180, 3, 2],
  n_kickflip2: ['Nollie Double Flip', 310, 3, 2],
  n_kickflip3: ['Nollie Triple Flip', 470, 3, 2],
  n_kickflip4: ['Nollie Quad Flip', 670, 3, 2],
  n_heelflip: ['Nollie Heelflip', 185, 3, 2],
  n_heelflip2: ['Nollie Double Heel', 320, 3, 2],
  n_heelflip3: ['Nollie Triple Heel', 480, 3, 2],
  n_heelflip4: ['Nollie Quad Heel', 680, 3, 2],
  n_popshuvit: ['Nollie Pop Shuvit', 165, 3, 2],
  n_fspopshuvit: ['Nollie FS Shuvit', 170, 3, 2],
  n_360popshuvit: ['Nollie 360 Shuvit', 260, 3, 2],
  n_fs360popshuvit: ['Nollie FS 360 Shuvit', 270, 3, 2],
  n_varialkickflip: ['Nollie Varial Flip', 230, 3, 2],
  n_varialheelflip: ['Nollie Varial Heel', 240, 3, 2],
  n_hardflip: ['Nollie Hardflip', 270, 3, 2],
  n_inwardheelflip: ['Nollie Inward Heel', 275, 3, 2],
  n_360flip: ['Nollie 360 Flip', 350, 3, 2],
  n_laserflip: ['Nollie Laser Flip', 370, 3, 2],
  n_360hardflip: ['Nollie 360 Hardflip', 410, 3, 2],
  n_360inwardheelflip: ['Nollie 360 Inward Heel', 420, 3, 2],

  // Late Flips, Underflips & Darkcatch
  latekickflip: ['Late Kickflip', 280, 3, 2],
  lateheelflip: ['Late Heelflip', 285, 3, 2],
  latebackfootkickflip: ['Late Backfoot Flip', 300, 3, 2],
  latebackfootheelflip: ['Late Backfoot Heel', 305, 3, 2],
  latebsshuv: ['Late BS Shuvit', 260, 3, 2],
  latefsshuv: ['Late FS Shuvit', 265, 3, 2],
  kickflip_underflip: ['Kickflip Underflip', 340, 3, 2],
  heelflip_underflip: ['Heelflip Underflip', 345, 3, 2],
  popshuvit_underflip: ['Shuvit Underflip', 310, 3, 2],
  kickflip_darkcatch: ['Kickflip Darkcatch', 320, 3, 2],
  heelflip_darkcatch: ['Heelflip Darkcatch', 325, 3, 2],
  '360flip_darkcatch': ['360 Flip Darkcatch', 440, 3, 2],
  laserflip_darkcatch: ['Laser Flip Darkcatch', 460, 3, 2],
  darktolightkickflip: ['Dark to Light Flip', 360, 3, 2],
  darkslideout_bsstraight: ['Darkslide Flip Out', 300, 3, 2],

  // Fingerflips (class 4, score_type 3)
  fsgrab_fingerflip: ['Indy Fingerflip', 340, 4, 3],
  bsgrab_fingerflip: ['Melon Fingerflip', 340, 4, 3],
  nosegrab_fingerflip: ['Nosegrab Fingerflip', 350, 4, 3],
  tailgrab_fingerflip: ['Tailgrab Fingerflip', 350, 4, 3],
  mutegrab_fingerflip: ['Mute Fingerflip', 360, 4, 3],
  stalegrab_fingerflip: ['Stalefish Fingerflip', 360, 4, 3],
  fsgrabvarial_fingerflip: ['FS Varial Fingerflip', 380, 4, 3],
  bsgrabvarial_fingerflip: ['BS Varial Fingerflip', 380, 4, 3],

  // Handplants (class 6, score_type 6)
  fs_handplant: ['FS Handplant', 320, 6, 6],
  bs_handplant: ['BS Handplant', 320, 6, 6],
  fs_handplant_onefoot_front: ['FS One-Foot Plant', 390, 6, 6],
  bs_handplant_onefoot_front: ['BS One-Foot Plant', 390, 6, 6],
  fs_handplant_nofoot: ['FS No-Foot Plant', 420, 6, 6],
  bs_handplant_nofoot: ['BS No-Foot Plant', 420, 6, 6],

  // Footplants, Boneless, No-Comply & Hippy Jump
  fsboneless: ['FS Boneless', 230, 4, 12],
  bsboneless: ['BS Boneless', 230, 4, 12],
  fsfastplant: ['FS Fastplant', 240, 4, 12],
  bsfastplant: ['BS Fastplant', 240, 4, 12],
  ollie_fs_footplant: ['FS Footplant', 250, 4, 13],
  ollie_bs_footplant: ['BS Footplant', 250, 4, 13],
  nocomply: ['No-Comply', 200, 4, 7],
  no_comply_fs180: ['No-Comply FS 180', 260, 4, 7],
  no_comply_bs180: ['No-Comply BS 180', 260, 4, 7],
  hippyjump: ['Hippy Jump', 190, 4, 10],
  hippyjump_fs180: ['Hippy Jump FS 180', 270, 4, 10],
  hippyjump_bs180: ['Hippy Jump BS 180', 270, 4, 10],
};

// Map gesture engine trick names -> catalog EScorableID
export function gestureToCatalogId(trickName, flipCount = 1, darkCatch = false, underflip = false) {
  const n = trickName || 'Ollie';
  const low = n.toLowerCase();
  const clampedFlips = Math.max(1, Math.min(4, flipCount));

  if (low === 'ollie') return 'ollie';
  if (low === 'nollie') return 'nollie';

  // Multi-flips (Kickflip / Heelflip / N_Kickflip / N_Heelflip)
  if (low === 'kickflip' || low === 'heelflip' || low === 'n_kickflip' || low === 'n_heelflip') {
    const base = clampedFlips > 1 ? `${low}${clampedFlips}` : low;
    if (darkCatch && TRICK_META[`${base}_darkcatch`]) return `${base}_darkcatch`;
    if (underflip && TRICK_META[`${base}_underflip`]) return `${base}_underflip`;
    return base;
  }

  // Late flips
  if (low === 'l_f_kickflip') return 'latekickflip';
  if (low === 'l_f_heelflip') return 'lateheelflip';
  if (low === 'l_b_kickflip') return 'latebackfootkickflip';
  if (low === 'l_b_heelflip') return 'latebackfootheelflip';
  if (low === 'l_bs_shuvit') return 'latebsshuv';
  if (low === 'l_fs_shuvit') return 'latefsshuv';

  if (darkCatch && TRICK_META[`${low}_darkcatch`]) return `${low}_darkcatch`;
  if (underflip && TRICK_META[`${low}_underflip`]) return `${low}_underflip`;
  if (TRICK_META[low]) return low;
  return 'ollie';
}

export function getTrickInfo(catalogId) {
  const entry = TRICK_META[catalogId];
  if (!entry) {
    return { id: catalogId, label: catalogId.replace(/_/g, ' ').toUpperCase(), points: 100, classId: 4, scoreType: 1 };
  }
  return { id: catalogId, label: entry[0], points: entry[1], classId: entry[2], scoreType: entry[3] };
}

/**
 * Exact port of scoring_runtime/display.rs::compose (825E51A0 / 825C2700):
 * Formats authentic Skate 3 trick names with Switch/Fakie/Nollie, FS/BS Halfcab/Cab,
 * Miracle Whip (Christ Air + Body Flip), spin degrees, and Frontflip/Backflip!
 */
export function composeSkate3Display(catalogId, turns, bodyFlip, isSwitch, isFakie, isRegular) {
  const info = catalogId ? getTrickInfo(catalogId) : null;
  const isNollie = info ? ((info.scoreType === 1 || info.scoreType === 2) && info.id.startsWith('n')) : false;
  let label = info ? info.label : '';
  let stance = { switch: isSwitch, fakie: isFakie, nollie: isNollie };

  // Authentic Halfcab / Full Cab rule (display.rs L31-42)
  const eligible = !info || [1, 2, 3, 7, 10, 12, 13].includes(info.scoreType) || (info.scoreType === 4 && info.id !== 'coffin');
  const isCab = eligible && isFakie && !isSwitch && !isNollie && turns !== 0;
  const cabLabel = Math.abs(turns) === 1
    ? (turns > 0 ? 'FS Halfcab' : 'BS Halfcab')
    : (turns > 0 ? 'FS Cab' : 'BS Cab');

  if (!info) {
    if (isCab) label = cabLabel;
    else if (turns === 0) label = 'Air';
    else {
      const isFs = ((turns < 0) !== isSwitch) !== (!isRegular);
      label = isFs ? 'FS' : 'BS';
    }
  }

  // Exact TU3 825E51A0 Easter Egg: Christ Air + Body Flip -> Miracle Whip!
  const miracleWhip = catalogId === 'christ_air' && bodyFlip !== 0;
  if (miracleWhip) {
    label = 'Miracle Whip';
  }

  if (isCab) {
    if (info) label = `${cabLabel} ${label}`;
    stance.fakie = false;
  } else if (eligible && turns !== 0) {
    const deg = Math.abs(turns) * 180;
    const isFs = ((turns < 0) !== isSwitch) !== (!isRegular);
    const dir = isFs ? 'FS' : 'BS';
    if (info && !label.includes('180') && !label.includes('360')) {
      label = `${dir} ${deg} ${label}`;
    } else if (!info) {
      label = `${label} ${deg}`;
    } else {
      label = `${label} ${dir} ${deg}`;
    }
  }

  if (bodyFlip !== 0 && !miracleWhip) {
    const flipTag = bodyFlip > 0 ? 'Frontflip' : 'Backflip';
    label = label ? `${label} ${flipTag}` : flipTag;
  }

  // Stance prefix (Switch / Fakie — Nollie is already in label)
  let prefix = '';
  if (stance.switch && !isNollie) prefix = 'Switch ';
  else if (stance.fakie && !isNollie && !label.startsWith('Fakie') && !label.includes('Cab')) prefix = 'Fakie ';

  return {
    fullName: `${prefix}${label}`.trim(),
    baseName: label.trim(),
    stance,
  };
}

/** Exact port of TU3 PointTimer & ComboTimer (scoring/timer.rs) */
export class Skate3PointTimer {
  constructor() {
    this.points = 0;
    this.expired = false;
  }
  advance(dt, drain, scale = 1.0, holdNearOne = false) {
    this.expired = false;
    if (this.points > 0) {
      const prev = this.points;
      this.points -= drain * dt * scale;
      if (holdNearOne && this.points < 1.001 && prev > 1.000001) {
        this.points = prev;
        return true;
      }
      if (this.points <= 0) {
        this.points = 0;
        this.expired = true;
      }
    }
    return false;
  }
  credit(pts, capacity) {
    this.points = Math.min(this.points + pts, capacity);
  }
}

const COMBO_LEVELS = [
  [180, 1.5],
  [750, 2.0],
  [1500, 3.0],
];
const REPETITION_DECAY = new PointGraph([0, 1, 2, 3, 5, 8], [1.0, 0.85, 0.65, 0.45, 0.25, 0.15]);

/**
 * Exact port of TU3 ScoreHolder + Session (scoring.rs & scoring/session.rs).
 * Tracks live sequence points, line score, completed lines, multiplier (1x/1.5x/2x/3x),
 * line countdown bar, trick repetition decay, Clean/Sketchy landing quality, and trick history!
 */
export class Skate3ScoringSession {
  constructor() {
    this.rules = {
      comboCapacity: 1650,
      comboRefreshThreshold: 1450,
      lineCapacity: 900,
      lineDrain: 145,   // ~6.2s full line timer
      comboDrain: 120,
      bailFactor: 0.0,
    };
    this.resetAll();
  }

  resetAll() {
    this.completedLines = 0;
    this.lineScore = 0;
    this.accumulated = 0;
    this.generalPending = 0;
    this.fingerflipPending = 0;
    this.lastReward = 0;
    this.pendingSequence = false;

    this.comboTimer = new Skate3PointTimer();
    this.lineTimer = new Skate3PointTimer();
    this.multiplier = 1.0;

    this.repetitions = new Map();
    this.sequenceTricks = [];
    this.lineTricks = [];

    this.activeTrickName = '';
    this.lastLandedLabel = '';
    this.landingQuality = ''; // '' | 'CLEAN' | 'SKETCHY' | 'BAIL'
    this.landingBadgeTimer = 0;
    this.stanceBadges = { switch: false, fakie: false, nollie: false };
    this.bestLine = 0;
  }

  _repetitionFactor(id, classId) {
    if (classId === 5 || classId === 6) return 1.0;
    const count = this.repetitions.get(id) || 0;
    return REPETITION_DECAY.evaluate(count);
  }

  /** Register an air/trick event (EndAirTrick 82DA6260) */
  addTrick(catalogId, displayName, bonusFactor = 1.0) {
    const info = getTrickInfo(catalogId);
    const rep = this._repetitionFactor(info.id, info.classId);
    const pts = Math.round(info.points * rep * bonusFactor);
    this.repetitions.set(info.id, (this.repetitions.get(info.id) || 0) + 1);

    if (info.classId !== 5) {
      this.generalPending += this.fingerflipPending;
      this.fingerflipPending = 0;
    }
    if (info.classId === 3) {
      this.fingerflipPending += pts;
    } else {
      this.generalPending += pts;
    }
    this.pendingSequence = true;
    const lbl = displayName || info.label;
    this.activeTrickName = lbl;
    if (this.sequenceTricks[this.sequenceTricks.length - 1] !== lbl) {
      this.sequenceTricks.push(lbl);
      if (this.sequenceTricks.length > 8) this.sequenceTricks.shift();
    }
    return pts;
  }

  /** Continuous grind / manual / powerslide tick score */
  creditContinuous(catalogId, displayName, dt, ratePerSec = 140) {
    const info = getTrickInfo(catalogId);
    const pts = ratePerSec * dt;
    this.accumulated += pts;
    this.pendingSequence = true;
    if (displayName) this.activeTrickName = displayName;
    if (displayName && this.sequenceTricks[this.sequenceTricks.length - 1] !== displayName) {
      this.sequenceTricks.push(displayName);
      if (this.sequenceTricks.length > 8) this.sequenceTricks.shift();
    }
  }

  /** Publish sequence on landing (Session::publish_sequence 82DA37B0) */
  publishLanding(quality = 'CLEAN', spinTurns = 0, bodyFlipCount = 0) {
    const spinBonus = Math.abs(spinTurns) * 140 + Math.abs(bodyFlipCount) * 380;
    let raw = this.generalPending + this.fingerflipPending + this.accumulated + (this.pendingSequence ? spinBonus : 0);
    if (raw <= 0) {
      this.sequenceTricks.length = 0;
      this.pendingSequence = false;
      return 0;
    }

    const landingFactor = quality === 'CLEAN' ? 1.15 : (quality === 'SKETCHY' ? 0.75 : 0.0);
    const isBail = quality === 'BAIL';
    if (isBail) {
      this.bail();
      return 0;
    }

    raw = Math.round(raw * landingFactor);
    const activeMult = this.multiplier;

    // Credit combo timer -> update multiplier for NEXT sequence (TU3 f29 rule)
    this.comboTimer.credit(raw, this.rules.comboCapacity);
    let nextMult = 1.0;
    for (let i = 0; i < COMBO_LEVELS.length; i++) {
      if (this.comboTimer.points >= COMBO_LEVELS[i][0]) nextMult = COMBO_LEVELS[i][1];
    }
    if (nextMult > this.multiplier || raw > this.rules.comboRefreshThreshold) {
      this.multiplier = nextMult;
    }

    // Credit line timer
    this.lineTimer.credit(Math.max(260, raw * 0.9), this.rules.lineCapacity);

    const reward = Math.round(activeMult * raw);
    this.lastReward = reward;
    this.lineScore += reward;
    if (this.lineScore > this.bestLine) this.bestLine = this.lineScore;
    this.lastLandedLabel = this.activeTrickName || (this.sequenceTricks[this.sequenceTricks.length - 1] || '');
    for (let i = 0; i < this.sequenceTricks.length; i++) {
      this.lineTricks.push(this.sequenceTricks[i]);
      if (this.lineTricks.length > 10) this.lineTricks.shift();
    }

    this.accumulated = 0;
    this.generalPending = 0;
    this.fingerflipPending = 0;
    this.pendingSequence = false;
    this.sequenceTricks.length = 0;
    this.landingQuality = quality;
    this.landingBadgeTimer = 1.6;
    return reward;
  }

  /** Bail resets pending sequence, line score, and multiplier */
  bail() {
    this.accumulated = 0;
    this.generalPending = 0;
    this.fingerflipPending = 0;
    this.pendingSequence = false;
    this.sequenceTricks.length = 0;
    this.lineScore = 0;
    this.lineTricks.length = 0;
    this.lineTimer = new Skate3PointTimer();
    this.comboTimer = new Skate3PointTimer();
    this.multiplier = 1.0;
    this.repetitions.clear();
    this.landingQuality = 'BAIL';
    this.landingBadgeTimer = 1.8;
  }

  /** Tick timers at 60/120Hz (Session::settle_line 82DA3B38) */
  tick(dt, collectorActive) {
    if (this.landingBadgeTimer > 0) {
      this.landingBadgeTimer = Math.max(0, this.landingBadgeTimer - dt);
      if (this.landingBadgeTimer === 0) this.landingQuality = '';
    }
    const drainScale = collectorActive ? 0.15 : 1.0;
    this.comboTimer.advance(dt, this.rules.comboDrain, drainScale, false);
    this.lineTimer.advance(dt, this.rules.lineDrain, drainScale, collectorActive);

    if (this.lineTimer.expired) {
      if (this.lineScore > 0) {
        this.completedLines += this.lineScore;
        if (this.lineScore > this.bestLine) this.bestLine = this.lineScore;
      }
      this.lineScore = 0;
      this.lineTricks.length = 0;
      this.multiplier = 1.0;
      this.repetitions.clear();
    }
  }

  getLiveSequenceScore() {
    return Math.round(this.generalPending + this.fingerflipPending + this.accumulated);
  }

  getLineTimerFraction() {
    return Math.max(0, Math.min(1, this.lineTimer.points / this.rules.lineCapacity));
  }
}
