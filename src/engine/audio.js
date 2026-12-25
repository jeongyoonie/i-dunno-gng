import { has, bytes, list } from './pack.js';

// Rooms, as reverbs: [seconds, wet, high-frequency damping 0..1, pre-delay s, early reflections]
const SPACES = {
  flat: [0.4, 0.16, 0.6, 0.003, 9], wardrobe: [0.09, 0.1, 0.85, 0.001, 4], corridor: [1.5, 0.3, 0.45, 0.012, 12], stairs: [3.6, 0.5, 0.4, 0.02, 14],
  tunnel: [3, 0.5, 0.35, 0.015, 20], carpark: [4.2, 0.42, 0.5, 0.035, 10], office: [0.55, 0.13, 0.7, 0.006, 10], out: [1.6, 0.07, 0.75, 0.08, 4], other: [5.5, 0.55, 0.3, 0.01, 30],
};
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

export class Audio {
  constructor() {
    this.bufs = new Map();
    this.live = new Set();
    this.walls = () => 0;      // the level says how many walls stand between two points
    this.volume = 0.9;
    this.opLevel = 0;          // how loud the operator is speaking right now: the officer's lips use it
    this.covered = 0;
  }

  /** Must run inside a click. */
  start() {
    if (this.ctx) return;
    const C = window.AudioContext ?? window.webkitAudioContext;
    const c = this.ctx = new C(), g = n => { const x = c.createGain(); x.gain.value = n; return x; };
    this.menuCtx = new C();
    this.master = g(this.volume);
    const lim = c.createDynamicsCompressor();
    lim.threshold.value = -9; lim.ratio.value = 12; lim.attack.value = 0.002; lim.release.value = 0.12;
    this.dull = c.createBiquadFilter(); this.dull.type = 'lowpass'; this.dull.frequency.value = 20000; this.dull.Q.value = 0.3;
    this.master.connect(this.dull).connect(lim).connect(c.destination);
    this.bus = { sfx: g(1), amb: g(0.9), mus: g(0.8), voice: g(1.15), phone: g(1), head: g(1) };
    for (const k of ['sfx', 'amb', 'mus', 'voice', 'head']) this.bus[k].connect(this.master);
    // the phone: a small speaker in the left hand. A palm over it takes the top off and most of the level.
    this.palm = c.createBiquadFilter(); this.palm.type = 'lowpass'; this.palm.frequency.value = 9000;
    this.palmGain = g(1);
    const pan = c.createStereoPanner(); pan.pan.value = -0.18;
    this.ear = c.createAnalyser(); this.ear.fftSize = 512; this.earData = new Float32Array(512);
    this.bus.phone.connect(this.palm).connect(this.palmGain).connect(pan).connect(this.master);
    this.send = g(1);
    this.rooms = [0, 1].map(() => { const n = c.createConvolver(), w = g(0); this.send.connect(n).connect(w).connect(this.master); return { n, w }; });
    this.space('flat');
    // short sounds are decoded up front so that nothing sudden is ever late
    for (const p of list('audio/')) if (!/amb_|mus_|siren|telly|peel|_loop/.test(p)) this.buffer(p.slice(6, -4)).catch(() => {});
  }

  buffer(name, loop) {
    const key = name + (loop ? '~' : '');
    if (!this.bufs.has(key)) {
      const path = has(`audio/${name}.mp3`) ? `audio/${name}.mp3` : `voice/${name}.mp3`;
      if (!has(path)) { console.warn('no sound', name); return Promise.reject(new Error(name)); }
      this.bufs.set(key, this.ctx.decodeAudioData(bytes(path).buffer).then(b => (loop ? this.seamless(b, /^(amb|mus)_/.test(name) ? 1.5 : 0.25) : b)));
    }
    return this.bufs.get(key);
  }

  // Folds the tail over the head so the buffer loops without a seam at any playback rate.
  seamless(b, xf) {
    const n = Math.min(Math.floor(xf * b.sampleRate), b.length >> 2), out = this.ctx.createBuffer(b.numberOfChannels, b.length - n, b.sampleRate);
    for (let ch = 0; ch < b.numberOfChannels; ch++) {
      const s = b.getChannelData(ch), d = out.getChannelData(ch);
      d.set(s.subarray(0, d.length));
      for (let i = 0; i < n; i++) { const k = i / n * Math.PI / 2; d[i] = s[i] * Math.sin(k) + s[d.length + i] * Math.cos(k); }
    }
    return out;
  }

  space(name, t = 0.6) {
    if (!this.ctx || this.where === name) return;
    this.where = name;
    const { ctx: c } = this, [dur, wet, damp, pre, early] = SPACES[name], [cur, next] = this.rooms, sr = c.sampleRate, n = Math.ceil(sr * (dur + pre));
    const ir = c.createBuffer(2, n, sr);
    for (let ch = 0; ch < 2; ch++) {
      const d = ir.getChannelData(ch), p0 = Math.floor(pre * sr);
      let lp = 0;
      for (let i = p0; i < n; i++) {
        const t01 = (i - p0) / (n - p0), k = 1 - damp * (0.35 + 0.65 * t01);
        lp += k * ((Math.random() * 2 - 1) - lp);
        d[i] = lp * Math.exp(-6.2 * t01) * 0.5;
      }
      for (let e = 0; e < early; e++) d[Math.min(n - 1, Math.floor(p0 + (0.004 + Math.random() ** 1.6 * dur * 0.16) * sr))] += (Math.random() < 0.5 ? -1 : 1) * (0.9 - e / early * 0.6);
    }
    next.n.buffer = ir;
    next.w.gain.setTargetAtTime(wet, c.currentTime, t / 3);
    cur.w.gain.setTargetAtTime(0, c.currentTime, t / 3);
    this.rooms.reverse();
  }

  /** at: anything with live x,y,z → heard from there, through walls. Without it: in the head, pan -1..1. */
  play(name, { at, vol = 1, rate = 1, loop = false, pan = 0, bus = 'sfx', ref = 1.6, roll = 1.3, wet = 1, lp = 20000, delay = 0, offset = 0, fade = 0 } = {}) {
    const s = { name, at, vol, loop, rate, dead: false, stop: (t = 0.06) => this.stop(s, t), set: o => this.set(s, o) }, { ctx: c } = this;
    if (!c) return Object.assign(s, { dead: true, stop() {}, set() {} });
    s.g = c.createGain();
    s.g.gain.value = fade ? 0 : vol;
    if (fade) s.g.gain.linearRampToValueAtTime(vol, c.currentTime + fade);
    s.f = c.createBiquadFilter(); s.f.type = 'lowpass'; s.f.Q.value = 0.4; s.f.frequency.value = s.lp = lp;
    let out = s.g.connect(s.f);
    if (at) {
      s.o = c.createGain();
      s.p = new PannerNode(c, { panningModel: 'HRTF', distanceModel: 'inverse', refDistance: ref, rolloffFactor: roll, maxDistance: 200 });
      out = out.connect(s.o).connect(s.p);
      this.place(s, true);
    } else if (pan) { s.p = c.createStereoPanner(); s.p.pan.value = pan; out = out.connect(s.p); }
    out.connect(this.bus[bus]);
    if (wet && (bus === 'sfx' || bus === 'voice')) { const w = c.createGain(); w.gain.value = wet; out.connect(w).connect(this.send); }
    this.live.add(s);
    this.buffer(name, loop).then(b => {
      if (s.dead) return;
      const src = s.src = c.createBufferSource();
      src.buffer = b; src.loop = loop; src.playbackRate.value = s.rate;
      src.connect(s.g);
      src.onended = () => this.kill(s);
      src.start(c.currentTime + delay, offset % b.duration);
    }, () => this.kill(s));
    return s;
  }

  set(s, { vol, rate, lp, t = 0.1 }) {
    if (s.dead) return;
    const now = this.ctx.currentTime;
    if (vol !== undefined) { s.vol = vol; s.g.gain.cancelScheduledValues(now); s.g.gain.setTargetAtTime(vol, now, t / 3); }
    if (rate !== undefined) { s.rate = rate; s.src?.playbackRate.setTargetAtTime(rate, now, t / 3); }
    if (lp !== undefined) { s.lp = lp; if (!s.at) s.f.frequency.setTargetAtTime(lp, now, t / 3); }
  }

  stop(s, t) {
    if (s.dead) return;
    const now = this.ctx.currentTime;
    s.g.gain.cancelScheduledValues(now);
    s.g.gain.setTargetAtTime(0, now, t / 4);
    if (s.src) s.src.stop(now + t * 1.5); else this.kill(s);
  }

  kill(s) { s.dead = true; this.live.delete(s); s.src?.disconnect(); s.g.disconnect(); s.f.disconnect(); s.p?.disconnect(); }

  /** Everything off: a cut, a death, a new chapter. */
  silence(t = 0.05, keep = () => false) { for (const s of [...this.live]) if (!keep(s)) this.stop(s, t); }

  /** 1 of n variants, never quite the same twice. */
  any(name, n, o = {}) { return this.play(`${name}_${1 + Math.floor(Math.random() * n)}`, { ...o, rate: (o.rate ?? 1) * (0.94 + Math.random() * 0.12) }); }

  place(s, now) {
    const { x, y, z } = s.at, p = s.p, t = this.ctx.currentTime;
    if (now) { p.positionX.value = x; p.positionY.value = y; p.positionZ.value = z; } else {
      p.positionX.setTargetAtTime(x, t, 0.03); p.positionY.setTargetAtTime(y, t, 0.03); p.positionZ.setTargetAtTime(z, t, 0.03);
    }
    const w = this.walls(x, y, z), f = Math.min(s.lp, w === 0 ? 20000 : w === 1 ? 1100 : 480), g = w === 0 ? 1 : w === 1 ? 0.62 : 0.4;
    if (now) { s.f.frequency.value = f; s.o.gain.value = g; } else { s.f.frequency.setTargetAtTime(f, t, 0.08); s.o.gain.setTargetAtTime(g, t, 0.08); }
  }

  update(dt, cam, covered) {
    const { ctx: c } = this;
    if (!c) return;
    const e = cam.matrixWorld.elements, L = c.listener, t = c.currentTime;
    if (L.positionX) {
      for (const [k, x] of [['positionX', e[12]], ['positionY', e[13]], ['positionZ', e[14]], ['forwardX', -e[8]], ['forwardY', -e[9]], ['forwardZ', -e[10]], ['upX', e[4]], ['upY', e[5]], ['upZ', e[6]]]) L[k].setTargetAtTime(x, t, 0.015);
    } else { L.setPosition(e[12], e[13], e[14]); L.setOrientation(-e[8], -e[9], -e[10], e[4], e[5], e[6]); }
    if ((this.tick = (this.tick ?? 0) + dt) > 0.07) { this.tick = 0; for (const s of this.live) if (s.at) this.place(s); }
    if (covered !== this.covered) {
      this.covered = covered;
      this.palm.frequency.setTargetAtTime(covered ? 420 : 9000, t, 0.05);
      this.palmGain.gain.setTargetAtTime(covered ? 0.22 : 1, t, 0.05);
    }
    this.ear.getFloatTimeDomainData(this.earData);
    let sum = 0;
    for (const x of this.earData) sum += x * x;
    this.opLevel += (clamp(Math.sqrt(sum / 512) * 7, 0, 1) - this.opLevel) * Math.min(1, dt * 22);
  }

  /** The world heard from inside a cupboard, or with blood in your ears. */
  muffle(hz, t = 0.3) { this.dull?.frequency.setTargetAtTime(hz, this.ctx.currentTime, t / 3); }
  setVolume(v) { this.volume = v; if (this.ctx) this.master.gain.setTargetAtTime(v, this.ctx.currentTime, 0.05); }
  fadeBus(bus, v, t = 1) { this.bus?.[bus].gain.setTargetAtTime(v, this.ctx.currentTime, t / 3); }

  // On hold. The world stops dead and the tune plays.
  hold(on) {
    if (!this.ctx) return;
    if (!on) { this.tune?.stop(); this.tune = null; this.ctx.resume(); return; }
    this.ctx.suspend();
    this.buffer('mus_hold', true).then(b => {
      if (this.tune || this.ctx.state === 'running') return;
      const m = this.menuCtx, s = this.tune = m.createBufferSource(), g = m.createGain();
      m.resume();
      s.buffer = b; s.loop = true; g.gain.value = 0.5 * this.volume;
      s.connect(g).connect(m.destination); s.start(0, (this.tuneAt = ((this.tuneAt ?? 0) + 7) % b.duration));
    }, () => {});
  }
}
