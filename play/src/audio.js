// Procedural WebAudio Action-Sports Sound Engine (BMX / MTB / Fixie / Skateboard)
// Zero external audio files; vehicle-specific tires, high-engagement cassette freehub buzz vs freecoaster,
// tire/urethane skid screech, MTB hydraulic fork hiss & bottom-out, metal vs concrete grinds & rail lock-in,
// maple deck snap & chain slap landings — driven live by GameSettings audio mixer.
export class SkateAudio {
  constructor() {
    this.ctx = null;
    this.noiseBuf = null;
    this.masterGain = null;
    this.rollGain = null;
    this.rollFilter = null;
    this.grindGain = null;
    this.grindFilter = null;
    this.hubGain = null;
    this.hubFilter = null;
    this.hubRingFilter = null;
    this.hubOsc = null;
    this.skidGain = null;
    this.skidFilter = null;
    this.suspGain = null;
    this.suspFilter = null;
    this.muted = false;
    this.lastBottomOutTime = 0;
    this.settings = {
      masterVol: 0.85,
      rollVol: 0.80,
      grindVol: 0.90,
      trickVol: 0.90,
      hubVol: 0.85,
    };
  }

  _safeNum(v, fallback = 0) {
    return Number.isFinite(v) ? v : fallback;
  }

  _safeVol(v, fallback = 0.85) {
    const n = Number.isFinite(v) ? v : fallback;
    return n < 0 ? 0 : (n > 1.5 ? 1.5 : n);
  }

  _safeFreq(f) {
    const sr = this.ctx ? this.ctx.sampleRate : 48000;
    const maxF = Math.min(14000, sr * 0.45);
    const n = Number.isFinite(f) ? f : 440;
    return n < 28 ? 28 : (n > maxF ? maxF : n);
  }

  _canPlayOneShot(volScale = 1.0) {
    if (!this.ctx || !this.noiseBuf || !this.masterGain || this.muted) return false;
    if (this.ctx.state !== 'running') return false;
    const mVol = this._safeVol(this.settings.masterVol, 0.85);
    const tVol = this._safeVol(this.settings.trickVol, 0.90);
    return mVol > 0.001 && (tVol * volScale) > 0.001;
  }

  setSettings(settingsObj) {
    if (!settingsObj) return;
    this.settings = settingsObj;
    if (this.ctx && this.masterGain) {
      const target = this.muted ? 0 : this._safeVol(settingsObj.masterVol, 0.85);
      this.masterGain.gain.setTargetAtTime(target, this.ctx.currentTime, 0.03);
    }
  }

  setMuted(muted) {
    this.muted = Boolean(muted);
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    if (this.masterGain) {
      const target = this.muted ? 0 : this._safeVol(this.settings.masterVol, 0.85);
      this.masterGain.gain.setTargetAtTime(target, now, 0.02);
    }
    if (this.muted) {
      if (this.rollGain) this.rollGain.gain.setTargetAtTime(0, now, 0.02);
      if (this.grindGain) this.grindGain.gain.setTargetAtTime(0, now, 0.02);
      if (this.hubGain) this.hubGain.gain.setTargetAtTime(0, now, 0.02);
      if (this.skidGain) this.skidGain.gain.setTargetAtTime(0, now, 0.02);
      if (this.suspGain) this.suspGain.gain.setTargetAtTime(0, now, 0.02);
    }
  }

  unlock() {
    if (this.ctx) {
      if (this.ctx.state === 'suspended') this.ctx.resume().catch(() => {});
      return;
    }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    try {
      this.ctx = new AC();
      const sr = this.ctx.sampleRate;
      const len = sr * 2;
      this.noiseBuf = this.ctx.createBuffer(1, len, sr);
      const data = this.noiseBuf.getChannelData(0);
      let last = 0;
      for (let i = 0; i < len; i++) {
        const w = Math.random() * 2 - 1;
        last = last * 0.65 + w * 0.35;
        data[i] = last;
      }
      // Seamless 128-sample crossfade at buffer wrap boundary (eliminates 2.0s loop seam click!)
      const xf = 128;
      for (let i = 0; i < xf; i++) {
        const t = i / xf;
        data[len - xf + i] = data[len - xf + i] * (1 - t) + data[i] * t;
      }

      // Master bus (controls mute + masterVol cleanly)
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.value = this.muted ? 0 : this._safeVol(this.settings.masterVol, 0.85);
      this.masterGain.connect(this.ctx.destination);

      // 1) Continuous wheel / tire rolling channel (staggered offset 0.0s)
      const rollSrc = this.ctx.createBufferSource();
      rollSrc.buffer = this.noiseBuf;
      rollSrc.loop = true;
      this.rollFilter = this.ctx.createBiquadFilter();
      this.rollFilter.type = 'bandpass';
      this.rollFilter.frequency.value = 180;
      this.rollFilter.Q.value = 1.4;
      this.rollGain = this.ctx.createGain();
      this.rollGain.gain.value = 0;
      rollSrc.connect(this.rollFilter).connect(this.rollGain).connect(this.masterGain);
      rollSrc.start(0, 0.0);

      // 2) Continuous rail / ledge grind scrape channel (staggered offset 0.41s)
      const grindSrc = this.ctx.createBufferSource();
      grindSrc.buffer = this.noiseBuf;
      grindSrc.loop = true;
      this.grindFilter = this.ctx.createBiquadFilter();
      this.grindFilter.type = 'bandpass';
      this.grindFilter.frequency.value = 1850;
      this.grindFilter.Q.value = 3.8;
      this.grindGain = this.ctx.createGain();
      this.grindGain.gain.value = 0;
      grindSrc.connect(this.grindFilter).connect(this.grindGain).connect(this.masterGain);
      grindSrc.start(0, 0.41);

      // 3) High-engagement BMX / MTB Cassette Freehub (Profile / Industry Nine pawl click resonance!)
      this.hubOsc = this.ctx.createOscillator();
      this.hubOsc.type = 'sawtooth';
      this.hubOsc.frequency.value = 88;
      this.hubFilter = this.ctx.createBiquadFilter();
      this.hubFilter.type = 'bandpass';
      this.hubFilter.frequency.value = 2650;
      this.hubFilter.Q.value = 5.2;
      this.hubRingFilter = this.ctx.createBiquadFilter();
      this.hubRingFilter.type = 'peaking';
      this.hubRingFilter.frequency.value = 4600;
      this.hubRingFilter.Q.value = 4.0;
      this.hubRingFilter.gain.value = 7.5;
      this.hubGain = this.ctx.createGain();
      this.hubGain.gain.value = 0;
      this.hubOsc.connect(this.hubFilter).connect(this.hubRingFilter).connect(this.hubGain).connect(this.masterGain);
      this.hubOsc.start();

      // 4) Rubber tire screech / urethane powerslide skid channel (staggered offset 0.97s)
      const skidSrc = this.ctx.createBufferSource();
      skidSrc.buffer = this.noiseBuf;
      skidSrc.loop = true;
      this.skidFilter = this.ctx.createBiquadFilter();
      this.skidFilter.type = 'bandpass';
      this.skidFilter.frequency.value = 1280;
      this.skidFilter.Q.value = 4.2;
      this.skidGain = this.ctx.createGain();
      this.skidGain.gain.value = 0;
      skidSrc.connect(this.skidFilter).connect(this.skidGain).connect(this.masterGain);
      skidSrc.start(0, 0.97);

      // 5) MTB Hydraulic Suspension damping air/oil hiss channel (staggered offset 1.53s)
      const suspSrc = this.ctx.createBufferSource();
      suspSrc.buffer = this.noiseBuf;
      suspSrc.loop = true;
      this.suspFilter = this.ctx.createBiquadFilter();
      this.suspFilter.type = 'highpass';
      this.suspFilter.frequency.value = 2200;
      this.suspGain = this.ctx.createGain();
      this.suspGain.gain.value = 0;
      suspSrc.connect(this.suspFilter).connect(this.suspGain).connect(this.masterGain);
      suspSrc.start(0, 1.53);
    } catch {
      this.ctx = null;
    }
  }

  updateContinuous(speed, grounded, grinding, isMetalGrind, matType, mode = 'BMX', opts = null) {
    if (!this.ctx || this.ctx.state !== 'running') return;
    const now = this.ctx.currentTime;
    if (this.muted || this._safeVol(this.settings.masterVol, 0.85) <= 0.001) {
      this.rollGain.gain.setTargetAtTime(0, now, 0.02);
      this.grindGain.gain.setTargetAtTime(0, now, 0.02);
      this.hubGain.gain.setTargetAtTime(0, now, 0.02);
      this.skidGain.gain.setTargetAtTime(0, now, 0.02);
      this.suspGain.gain.setTargetAtTime(0, now, 0.02);
      return;
    }

    const spd = Math.max(0, this._safeNum(speed, 0));
    const s = this.settings;
    const rollMul = this._safeVol(s.rollVol, 0.80);
    const grindMul = this._safeVol(s.grindVol, 0.90);
    const hubMul = this._safeVol(s.hubVol, 0.85);
    const trickMul = this._safeVol(s.trickVol, 0.90);
    const isSkate = mode === 'SKATE';
    const isMtb = mode === 'MTB';
    const isFixie = mode === 'FIXIE';

    // 1) Vehicle-specific rolling tire / urethane hum
    let rollVol = 0;
    let rollFreq = 180;
    let rollQ = 1.4;
    if (grounded && !grinding && spd > 0.15) {
      if (isSkate) {
        rollVol = Math.min(0.18, (spd / 10.5) * 0.16) * rollMul;
        rollFreq = matType === 1 ? 190 + spd * 18 : (matType === 2 ? 120 + spd * 10 : 260 + spd * 28);
        rollQ = 1.8;
      } else if (isMtb) {
        rollVol = Math.min(0.15, (spd / 12.0) * 0.13) * rollMul;
        rollFreq = matType === 2 ? 95 + spd * 9 : 135 + spd * 14;
        rollQ = 1.1;
      } else {
        rollVol = Math.min(0.13, (spd / 12.0) * 0.11) * rollMul;
        rollFreq = matType === 1 ? 130 + spd * 12 : (matType === 2 ? 90 + spd * 8 : 165 + spd * 16);
        rollQ = 1.0;
      }
    }
    this.rollGain.gain.setTargetAtTime(rollVol, now, 0.04);
    this.rollFilter.frequency.setTargetAtTime(this._safeFreq(rollFreq), now, 0.05);
    this.rollFilter.Q.setTargetAtTime(rollQ, now, 0.06);

    // 2) Metal vs concrete grind scrape
    const gVol = grinding ? Math.min(0.24, (0.06 + (spd / 12.0) * 0.16) * grindMul) : 0.0;
    const gFreq = isMetalGrind
      ? (isSkate ? 2350 + spd * 80 : 1950 + spd * 72)
      : (740 + spd * 36);
    this.grindGain.gain.setTargetAtTime(gVol, now, 0.025);
    this.grindFilter.frequency.setTargetAtTime(this._safeFreq(gFreq), now, 0.03);
    this.grindFilter.Q.setTargetAtTime(isMetalGrind ? 4.8 : 1.35, now, 0.03);

    // 3) BMX / MTB Cassette Freehub pawl buzz (MTB always uses cassette; BMX respects Cassette vs Freecoaster!)
    const isCassette = !isSkate && !isFixie && (isMtb || !opts || opts.hubType !== 'freecoaster');
    const coasting = grounded && !grinding && spd > 0.7 && (!opts || (!opts.isPedaling && !opts.isFakie));
    const hVol = (isCassette && coasting)
      ? Math.min(0.085, (0.018 + Math.min(1, spd / 11.0) * 0.058) * hubMul)
      : 0.0;
    const clickHz = (isMtb ? 38 : 32) + Math.min(145, spd * (isMtb ? 12.8 : 11.5));
    this.hubOsc.frequency.setTargetAtTime(this._safeFreq(clickHz), now, 0.03);
    this.hubFilter.frequency.setTargetAtTime(this._safeFreq((isMtb ? 2450 : 2200) + spd * 95), now, 0.04);
    this.hubGain.gain.setTargetAtTime(hVol, now, 0.035);

    // 4) Tire skid / urethane powerslide screech
    const slipAmt = opts ? Math.max(0, this._safeNum(opts.slipAmt, 0)) : 0;
    const skVol = (grounded && !grinding && spd > 1.6 && slipAmt > 0.22)
      ? Math.min(0.18, (slipAmt - 0.18) * 0.22 * Math.min(1, spd / 6.0) * rollMul)
      : 0.0;
    const skFreq = isSkate ? (880 + spd * 42) : (1320 + spd * 48);
    this.skidGain.gain.setTargetAtTime(skVol, now, 0.03);
    this.skidFilter.frequency.setTargetAtTime(this._safeFreq(skFreq), now, 0.04);
    this.skidFilter.Q.setTargetAtTime(isSkate ? 2.2 : 5.4, now, 0.04);

    // 5) MTB Hydraulic Fork damping hiss & bottom-out thump
    const forkVel = (isMtb && opts) ? Math.abs(this._safeNum(opts.mtbForkVel, 0)) : 0;
    const sVol = forkVel > 0.18 ? Math.min(0.11, forkVel * 0.045 * trickMul) : 0.0;
    this.suspGain.gain.setTargetAtTime(sVol, now, 0.02);
    const botOut = (isMtb && opts) ? this._safeNum(opts.mtbBottomOut, 0) : 0;
    if (botOut > 0.35 && (now - this.lastBottomOutTime) > 0.22) {
      this.lastBottomOutTime = now;
      this._playBottomOut(botOut);
    }
  }

  _playBottomOut(intensity = 0.7) {
    if (!this._canPlayOneShot(1.0)) return;
    const now = this.ctx.currentTime;
    const inten = Math.min(1, Math.max(0.1, this._safeNum(intensity, 0.7)));
    const vol = Math.max(0.0008, inten * 0.28 * this._safeVol(this.settings.trickVol, 0.90));
    const osc = this.ctx.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(115, now);
    osc.frequency.exponentialRampToValueAtTime(38, now + 0.09);
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(vol, now);
    g.gain.exponentialRampToValueAtTime(0.0005, now + 0.11);
    osc.connect(g).connect(this.masterGain);
    osc.onended = () => { osc.disconnect(); g.disconnect(); };
    osc.start(now);
    osc.stop(now + 0.12);
  }

  playPop(strength = 1.0, mode = 'BMX') {
    if (!this._canPlayOneShot(1.0)) return;
    const now = this.ctx.currentTime;
    const sVal = Math.min(1.3, Math.max(0.3, this._safeNum(strength, 1.0)));
    const tVol = this._safeVol(this.settings.trickVol, 0.90) * sVal;
    const isSkate = mode === 'SKATE';

    if (isSkate) {
      // Crisp 7-ply maple tail snap
      const src = this.ctx.createBufferSource();
      src.buffer = this.noiseBuf;
      const hp = this.ctx.createBiquadFilter();
      hp.type = 'bandpass';
      hp.frequency.setValueAtTime(1650, now);
      hp.Q.value = 1.6;
      const g = this.ctx.createGain();
      g.gain.setValueAtTime(Math.max(0.0008, 0.30 * tVol), now);
      g.gain.exponentialRampToValueAtTime(0.0005, now + 0.07);
      src.connect(hp).connect(g).connect(this.masterGain);
      src.onended = () => { src.disconnect(); hp.disconnect(); g.disconnect(); };
      src.start(now, Math.random() * 1.2, 0.08);

      const osc = this.ctx.createOscillator();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(280, now);
      osc.frequency.exponentialRampToValueAtTime(105, now + 0.05);
      const og = this.ctx.createGain();
      og.gain.setValueAtTime(Math.max(0.0008, 0.24 * tVol), now);
      og.gain.exponentialRampToValueAtTime(0.0005, now + 0.055);
      osc.connect(og).connect(this.masterGain);
      osc.onended = () => { osc.disconnect(); og.disconnect(); };
      osc.start(now);
      osc.stop(now + 0.06);
    } else {
      // BMX / MTB pneumatic tire spring pop & subtle drivetrain/fork rebound
      const osc = this.ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(mode === 'MTB' ? 132 : 165, now);
      osc.frequency.exponentialRampToValueAtTime(mode === 'MTB' ? 54 : 62, now + 0.075);
      const og = this.ctx.createGain();
      og.gain.setValueAtTime(Math.max(0.0008, 0.18 * tVol), now);
      og.gain.exponentialRampToValueAtTime(0.0005, now + 0.08);
      osc.connect(og).connect(this.masterGain);
      osc.onended = () => { osc.disconnect(); og.disconnect(); };
      osc.start(now);
      osc.stop(now + 0.085);

      const src = this.ctx.createBufferSource();
      src.buffer = this.noiseBuf;
      const bp = this.ctx.createBiquadFilter();
      bp.type = 'bandpass';
      bp.frequency.setValueAtTime(mode === 'MTB' ? 2100 : 880, now);
      bp.Q.value = mode === 'MTB' ? 1.6 : 1.2;
      const g = this.ctx.createGain();
      g.gain.setValueAtTime(Math.max(0.0008, (mode === 'MTB' ? 0.14 : 0.11) * tVol), now);
      g.gain.exponentialRampToValueAtTime(0.0005, now + 0.065);
      src.connect(bp).connect(g).connect(this.masterGain);
      src.onended = () => { src.disconnect(); bp.disconnect(); g.disconnect(); };
      src.start(now, Math.random() * 1.2, 0.075);
    }
  }

  playGrindLock(isMetal = true, mode = 'BMX') {
    if (!this.ctx || !this.noiseBuf || !this.masterGain || this.muted || this.ctx.state !== 'running') return;
    if (this._safeVol(this.settings.masterVol, 0.85) <= 0.001) return;
    const now = this.ctx.currentTime;
    const gMul = Math.max(this._safeVol(this.settings.grindVol, 0.90), this._safeVol(this.settings.trickVol, 0.90) * 0.7);
    if (gMul <= 0.001) return;
    const isSkate = mode === 'SKATE';

    if (isMetal) {
      // Crisp peg / steel-truck-on-rail lock-in metallic clink!
      const osc = this.ctx.createOscillator();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(isSkate ? 2450 : 1820, now);
      osc.frequency.exponentialRampToValueAtTime(isSkate ? 1320 : 940, now + 0.065);
      const g = this.ctx.createGain();
      g.gain.setValueAtTime(Math.max(0.0008, 0.18 * gMul), now);
      g.gain.exponentialRampToValueAtTime(0.0005, now + 0.075);
      osc.connect(g).connect(this.masterGain);
      osc.onended = () => { osc.disconnect(); g.disconnect(); };
      osc.start(now);
      osc.stop(now + 0.08);
    }

    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const bp = this.ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.value = isMetal ? (isSkate ? 2600 : 2100) : 780;
    bp.Q.value = isMetal ? 4.2 : 1.5;
    const ng = this.ctx.createGain();
    ng.gain.setValueAtTime(Math.max(0.0008, 0.22 * gMul), now);
    ng.gain.exponentialRampToValueAtTime(0.0005, now + 0.085);
    src.connect(bp).connect(ng).connect(this.masterGain);
    src.onended = () => { src.disconnect(); bp.disconnect(); ng.disconnect(); };
    src.start(now, Math.random() * 1.2, 0.095);
  }

  playCatch(mode = 'BMX') {
    if (!this._canPlayOneShot(1.0)) return;
    const now = this.ctx.currentTime;
    const tVol = this._safeVol(this.settings.trickVol, 0.90);
    const isSkate = mode === 'SKATE';

    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const bp = this.ctx.createBiquadFilter();
    bp.type = isSkate ? 'bandpass' : 'lowpass';
    bp.frequency.value = isSkate ? 1150 : 720;
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(Math.max(0.0008, (isSkate ? 0.18 : 0.14) * tVol), now);
    g.gain.exponentialRampToValueAtTime(0.0005, now + 0.055);
    src.connect(bp).connect(g).connect(this.masterGain);
    src.onended = () => { src.disconnect(); bp.disconnect(); g.disconnect(); };
    src.start(now, Math.random() * 1.2, 0.065);
  }

  playLand(impact = 1.0, mode = 'BMX') {
    if (!this._canPlayOneShot(1.0)) return;
    const now = this.ctx.currentTime;
    const imp = Math.min(1.4, Math.max(0.20, this._safeNum(impact, 1.0)));
    const tVol = this._safeVol(this.settings.trickVol, 0.90);
    const v = imp * tVol;
    const isSkate = mode === 'SKATE';

    // Core impact thud / urethane clack
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const lp = this.ctx.createBiquadFilter();
    lp.type = isSkate ? 'bandpass' : 'lowpass';
    lp.frequency.value = isSkate ? 760 : 340;
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(Math.max(0.0008, 0.28 * v), now);
    g.gain.exponentialRampToValueAtTime(0.0005, now + (isSkate ? 0.09 : 0.12));
    src.connect(lp).connect(g).connect(this.masterGain);
    src.onended = () => { src.disconnect(); lp.disconnect(); g.disconnect(); };
    src.start(now, Math.random() * 1.2, 0.13);

    if (!isSkate) {
      // Deep rubber tire compression thump
      const osc = this.ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(mode === 'MTB' ? 92 : 112, now);
      osc.frequency.exponentialRampToValueAtTime(38, now + 0.10);
      const og = this.ctx.createGain();
      og.gain.setValueAtTime(Math.max(0.0008, 0.24 * v), now);
      og.gain.exponentialRampToValueAtTime(0.0005, now + 0.11);
      osc.connect(og).connect(this.masterGain);
      osc.onended = () => { osc.disconnect(); og.disconnect(); };
      osc.start(now);
      osc.stop(now + 0.12);

      // Authentic metallic chain slap rattle on heavier bike landings!
      if (imp > 0.52) {
        const cSrc = this.ctx.createBufferSource();
        cSrc.buffer = this.noiseBuf;
        const hp = this.ctx.createBiquadFilter();
        hp.type = 'bandpass';
        hp.frequency.value = 3400;
        hp.Q.value = 5.5;
        const cg = this.ctx.createGain();
        cg.gain.setValueAtTime(Math.max(0.0008, 0.11 * Math.min(1.2, imp - 0.35) * tVol), now + 0.015);
        cg.gain.exponentialRampToValueAtTime(0.0005, now + 0.095);
        cSrc.connect(hp).connect(cg).connect(this.masterGain);
        cSrc.onended = () => { cSrc.disconnect(); hp.disconnect(); cg.disconnect(); };
        cSrc.start(now + 0.015, Math.random() * 1.2, 0.09);
      }
    }
  }

  playPush(mode = 'BMX') {
    if (!this._canPlayOneShot(1.0)) return;
    const now = this.ctx.currentTime;
    const tVol = this._safeVol(this.settings.trickVol, 0.90);
    const isSkate = mode === 'SKATE';
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const bp = this.ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.value = isSkate ? 620 : 1250;
    bp.Q.value = isSkate ? 1.2 : 2.8;
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(Math.max(0.0008, (isSkate ? 0.11 : 0.065) * tVol), now);
    g.gain.exponentialRampToValueAtTime(0.0005, now + (isSkate ? 0.09 : 0.045));
    src.connect(bp).connect(g).connect(this.masterGain);
    src.onended = () => { src.disconnect(); bp.disconnect(); g.disconnect(); };
    src.start(now, Math.random() * 1.2, 0.10);
  }
}
