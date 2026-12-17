// Procedural WebAudio Skate 3 Sound Engine (zero external audio files needed)
export class SkateAudio {
  constructor() {
    this.ctx = null;
    this.noiseBuf = null;
    this.rollGain = null;
    this.rollFilter = null;
    this.grindGain = null;
    this.grindFilter = null;
    this.muted = false;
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

      // Continuous urethane wheel rolling hum
      const rollSrc = this.ctx.createBufferSource();
      rollSrc.buffer = this.noiseBuf;
      rollSrc.loop = true;
      this.rollFilter = this.ctx.createBiquadFilter();
      this.rollFilter.type = 'bandpass';
      this.rollFilter.frequency.value = 180;
      this.rollFilter.Q.value = 1.6;
      this.rollGain = this.ctx.createGain();
      this.rollGain.gain.value = 0;
      rollSrc.connect(this.rollFilter).connect(this.rollGain).connect(this.ctx.destination);
      rollSrc.start();

      // Continuous rail/ledge grind scrape
      const grindSrc = this.ctx.createBufferSource();
      grindSrc.buffer = this.noiseBuf;
      grindSrc.loop = true;
      this.grindFilter = this.ctx.createBiquadFilter();
      this.grindFilter.type = 'bandpass';
      this.grindFilter.frequency.value = 1850;
      this.grindFilter.Q.value = 3.8;
      this.grindGain = this.ctx.createGain();
      this.grindGain.gain.value = 0;
      grindSrc.connect(this.grindFilter).connect(this.grindGain).connect(this.ctx.destination);
      grindSrc.start();
    } catch {
      this.ctx = null;
    }
  }

  updateContinuous(speed, grounded, grinding, isMetalGrind, matType) {
    if (!this.ctx || this.muted) return;
    const now = this.ctx.currentTime;
    const rollVol = grounded && !grinding ? Math.min(0.16, (speed / 11.0) * 0.14) : 0.0;
    const rollFreq = matType === 1 ? 150 + speed * 14 : (matType === 2 ? 95 + speed * 8 : 210 + speed * 22);
    this.rollGain.gain.setTargetAtTime(rollVol, now, 0.04);
    this.rollFilter.frequency.setTargetAtTime(rollFreq, now, 0.05);

    const gVol = grinding ? Math.min(0.22, 0.07 + (speed / 12.0) * 0.15) : 0.0;
    const gFreq = isMetalGrind ? 2100 + speed * 75 : 780 + speed * 38;
    this.grindGain.gain.setTargetAtTime(gVol, now, 0.025);
    this.grindFilter.frequency.setTargetAtTime(gFreq, now, 0.03);
    this.grindFilter.Q.setTargetAtTime(isMetalGrind ? 4.5 : 1.4, now, 0.03);
  }

  playPop(strength = 1.0) {
    if (!this.ctx || !this.noiseBuf || this.muted) return;
    const now = this.ctx.currentTime;
    // Crisp maple deck tail snap
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const hp = this.ctx.createBiquadFilter();
    hp.type = 'bandpass';
    hp.frequency.setValueAtTime(1450, now);
    hp.Q.value = 1.4;
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(0.28 * strength, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + 0.075);
    src.connect(hp).connect(g).connect(this.ctx.destination);
    src.start(now, Math.random() * 1.2, 0.085);

    const osc = this.ctx.createOscillator();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(240, now);
    osc.frequency.exponentialRampToValueAtTime(95, now + 0.055);
    const og = this.ctx.createGain();
    og.gain.setValueAtTime(0.22 * strength, now);
    og.gain.exponentialRampToValueAtTime(0.001, now + 0.06);
    osc.connect(og).connect(this.ctx.destination);
    osc.start(now);
    osc.stop(now + 0.065);
  }

  playCatch() {
    if (!this.ctx || !this.noiseBuf || this.muted) return;
    const now = this.ctx.currentTime;
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const bp = this.ctx.createBiquadFilter();
    bp.type = 'lowpass';
    bp.frequency.value = 900;
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(0.14, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + 0.05);
    src.connect(bp).connect(g).connect(this.ctx.destination);
    src.start(now, Math.random() * 1.2, 0.06);
  }

  playLand(impact = 1.0) {
    if (!this.ctx || !this.noiseBuf || this.muted) return;
    const now = this.ctx.currentTime;
    const v = Math.min(1.3, Math.max(0.25, impact));
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const lp = this.ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 460;
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(0.26 * v, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + 0.11);
    src.connect(lp).connect(g).connect(this.ctx.destination);
    src.start(now, Math.random() * 1.2, 0.12);
  }

  playPush() {
    if (!this.ctx || !this.noiseBuf || this.muted) return;
    const now = this.ctx.currentTime;
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const bp = this.ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.value = 620;
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(0.10, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + 0.09);
    src.connect(bp).connect(g).connect(this.ctx.destination);
    src.start(now, Math.random() * 1.2, 0.10);
  }
}
