// Zero-GC Mixamo Motion-Capture Clip Loader & Sampler for Luuke42 Play
// Skateboarding push motion credit: Mocai (https://mocai.ai/motions/skateboarding)
// Clips are exported from Mixamo FBX via tools/export_skate_push_mocap.py
// into character-neutral, height-normalized JSON trajectories so every rider
// (street 1.70m, female 1.60m, clone 1.78m) plays the exact same authentic motion.

let _skatePushData = null;
let _skatePushPromise = null;

function angleWrap(a) {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

function lerpAngle(a, b, t) {
  return a + angleWrap(b - a) * t;
}

function lerpVec3(out, a, b, t) {
  out[0] = a[0] + (b[0] - a[0]) * t;
  out[1] = a[1] + (b[1] - a[1]) * t;
  out[2] = a[2] + (b[2] - a[2]) * t;
}

export function loadSkatePushMocap() {
  if (_skatePushData) return Promise.resolve(_skatePushData);
  if (_skatePushPromise) return _skatePushPromise;
  const url = new URL('../assets/mocap_skate_push.json', import.meta.url).href;
  _skatePushPromise = fetch(url)
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (data && Array.isArray(data.frames) && data.frames.length >= 2) {
        _skatePushData = data;
      }
      return _skatePushData;
    })
    .catch(() => null);
  return _skatePushPromise;
}

export function hasSkatePushMocap() {
  return Boolean(_skatePushData && _skatePushData.frames && _skatePushData.frames.length >= 2);
}

export function createSkatePushSample() {
  return {
    hip: [0, 0, 0],
    hipYaw: 0,
    spineTwist: 0,
    torsoPitch: 0,
    torsoRoll: 0,
    headYawRel: 0,
    headPitchWorld: 0,
    plantFootYaw: 0,
    pushFoot: [0, 0, 0],
    pushFootYaw: 0,
    pushAnklePitch: 0,
    kneeL: [0, 0, 1],
    kneeR: [0, 0, 1],
    handL: [0, -0.8, 0],
    handR: [0, -0.8, 0],
    elbowL: [0, -0.5, -0.5],
    elbowR: [0, -0.5, -0.5],
  };
}

/**
 * Samples the Mixamo skateboarding push mocap at normalized phase u in [0, 1]
 * into pre-allocated `out` (zero allocations).
 */
export function sampleSkatePushMocap(u01, out) {
  const data = _skatePushData;
  if (!data || !data.frames || data.frames.length < 2) return false;
  const frames = data.frames;
  const n = frames.length;
  const u = Math.max(0, Math.min(1, u01));
  const fPos = u * (n - 1);
  const i0 = Math.min(n - 2, Math.floor(fPos));
  const i1 = i0 + 1;
  const t = fPos - i0;
  const a = frames[i0];
  const b = frames[i1];

  lerpVec3(out.hip, a.hip, b.hip, t);
  out.hipYaw = lerpAngle(a.hipYaw, b.hipYaw, t);
  out.spineTwist = lerpAngle(a.spineTwist, b.spineTwist, t);
  out.torsoPitch = a.torsoPitch + (b.torsoPitch - a.torsoPitch) * t;
  out.torsoRoll = a.torsoRoll + (b.torsoRoll - a.torsoRoll) * t;
  out.headYawRel = lerpAngle(a.headYawRel, b.headYawRel, t);
  out.headPitchWorld = a.headPitchWorld + (b.headPitchWorld - a.headPitchWorld) * t;
  out.plantFootYaw = lerpAngle(a.plantFootYaw, b.plantFootYaw, t);
  lerpVec3(out.pushFoot, a.pushFoot, b.pushFoot, t);
  out.pushFootYaw = lerpAngle(a.pushFootYaw, b.pushFootYaw, t);
  out.pushAnklePitch = a.pushAnklePitch + (b.pushAnklePitch - a.pushAnklePitch) * t;
  lerpVec3(out.kneeL, a.kneeL, b.kneeL, t);
  lerpVec3(out.kneeR, a.kneeR, b.kneeR, t);
  lerpVec3(out.handL, a.handL, b.handL, t);
  lerpVec3(out.handR, a.handR, b.handR, t);
  lerpVec3(out.elbowL, a.elbowL, b.elbowL, t);
  lerpVec3(out.elbowR, a.elbowR, b.elbowR, t);
  return true;
}
