const SOUND = (() => {
  // Everything is in F major so picks, sfx and music never clash.
  const SCALE = [0, 2, 4, 5, 7, 9, 11];
  const midiOf = d => 65 + 12 * Math.floor(d / 7) + SCALE[((d % 7) + 7) % 7];
  const hz = m => 440 * 2 ** ((m - 69) / 12);
  const hash = s => [...s].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
  const rnd = (s, i = 0) => hash(s + ':' + i) / 4294967296; // deterministic "humanising"
  const nearest = (from, ok, lo, hi) => {
    let best = lo;
    for (let x = lo; x <= hi; x++) if (ok(x) && (!ok(best) || Math.abs(x - from) < Math.abs(best - from))) best = x;
    return best;
  };

  // ---------- composition (pure, no audio) ----------
  const CHORDS = { I: 0, ii: 1, iii: 2, IV: 3, V: 4, vi: 5 };
  const OPEN = ['I', 'vi', 'IV', 'V', 'I', 'iii', 'IV', 'ii'], LIFT = ['IV', 'V', 'iii', 'vi'];
  const RHYTHMS = { // beats, each sums to 4; longer words get busier phrases
    3: [[1, 1, 2], [1.5, .5, 2]],
    4: [[1, .5, .5, 2], [1.5, .5, 1, 1]],
    5: [[.5, .5, 1, .5, 1.5], [1, .5, .5, 1, 1]],
    6: [[.5, .5, 1, .5, .5, 1], [1, .5, .5, .5, .5, 1]],
    7: [[.5, .5, .5, .5, .5, .5, 1], [.5, .5, .5, .5, 1, .5, .5]],
  };

  function compose(picks, ensemble = ['monika']) {
    const words = (picks || []).slice(0, 16).map(p => String(p?.w ?? '').toLowerCase().replace(/[^a-z]/g, '') || 'a');
    const n = words.length, notes = [], starts = [], chords = [];
    if (!n) return { notes, starts, chords, end: 0 };
    const lift = Math.floor(n * 2 / 3);
    const girls = ['sayori', 'natsuki', 'yuri'].filter(g => ensemble?.includes(g));
    const enters = Object.fromEntries(girls.map((g, k) => [g, Math.floor(n * (k + 1) / 5)]));
    const add = (inst, t, d, midi, vel, phrase) => notes.push({ inst, t, d, midi, vel, phrase });
    let t = 0, prev = 2, bass = 41, mid = [57, 60], cello = 57;

    words.forEach((w, i) => {
      const name = i === n - 1 ? 'V' : i === n - 2 && n > 2 ? 'ii' : i < lift ? OPEN[i % 8] : LIFT[(i - lift) % 4];
      const root = CHORDS[name], tones = [0, 2, 4, 6].map(x => (root + x) % 7);
      const isTone = d => tones.includes(((d % 7) + 7) % 7);
      const lifted = i >= lift && i < n - 1;
      const slow = i === n - 1 ? 1.15 : 1;
      const dur = Math.min(1.8, (1.2 + Math.min(w.length, 10) * .045) * slow), beat = dur / 4;
      const rhythm = RHYTHMS[Math.max(3, Math.min(7, w.length))][hash(w) & 1];
      starts.push(t); chords.push(name);

      // A phrase arcs from near the last note to a chord tone picked by its letters. The target register
      // rises and falls over four bars and climbs for the lift, so the whole poem has one long shape.
      const centre = i === n - 1 ? 2 : [2, 4, 6, 3][i % 4] + (lifted ? 4 : 0);
      const start = nearest(prev + Math.max(-2, Math.min(2, centre - prev)), isTone, prev - 3, prev + 3);
      let goal = nearest(centre + hash(w) % 5 - 2, d => isTone(d) && d !== start, start - 4, start + 4);
      if (i === n - 1) goal = nearest(start, d => [1, 6].includes(((d % 7) + 7) % 7), start - 4, start + 4); // lean on the tonic
      const bulge = [2, -1, 1.5, -2][w.charCodeAt(w.length - 1) % 4];
      let at = 0;
      rhythm.forEach((len, k) => {
        const last = rhythm.length - 1;
        let d = Math.round(start + (goal - start) * k / last + bulge * Math.sin(Math.PI * k / last));
        if (k > 0 && k < last) {
          if (at % 2 === 0) d = nearest(d, isTone, d - 1, d + 1);
          if (d === prev) d += bulge > 0 ? 1 : -1;
          d = Math.max(prev - 3, Math.min(prev + 3, d));
        }
        if (k === last) d = goal;
        d = Math.max(-2, Math.min(12, d));
        prev = d;
        const jitter = k ? (rnd(w, k) - .5) * .018 : 0;
        const vel = (lifted ? .9 : .75) + (at === 0 ? .1 : 0) + (rnd(w, k + 20) - .5) * .12 - (i === n - 1 ? .12 : 0);
        add('piano', t + at * beat + jitter, len * beat * 1.15, midiOf(d), vel, i);
        if (enters.sayori <= i && (k === 0 || k === last)) add('bell', t + at * beat + .02, .9, midiOf(d) + 12, .5, i);
        at += len;
      });

      // Left hand: nearest inversion each time, so inner voices barely move.
      const pc = x => (65 + SCALE[x]) % 12;
      bass = nearest(bass, m => m % 12 === pc(root), 36, 50);
      mid = [2, name === 'V' ? 6 : 4].map((x, k) => nearest(mid[k], m => m % 12 === pc((root + x) % 7), 52, 64));
      add('piano', t, dur, bass, .65, i);
      add('piano', t + beat, beat * 2, mid[0], .42, i);
      add('piano', t + beat * 2, beat * 2, mid[1], .46, i);
      add('piano', t + beat * 3, beat, mid[0], .36, i);
      if (lifted) add('piano', t, dur, bass + 12, .4, i);

      if (enters.natsuki <= i) [.5, 1.5, 2.5, 3.5].forEach((b, k) => add('pizz', t + b * beat, .25, mid[k % 2] + 12, .8, i));
      if (enters.yuri <= i) {
        const pcs = [0, 2, 4].map(x => pc((root + x) % 7));
        for (const half of [0, 2]) {
          const was = cello;
          cello = nearest(was + (goal > start ? -2 : 2), m => pcs.includes(m % 12) && m !== was, 48, 64);
          add('cello', t + half * beat, beat * 2.05, cello, .8, i);
        }
      }
      t += dur;
    });

    // Coda: V has just sounded, so land and hold the tonic.
    chords.push('I');
    const top = midiOf(nearest(prev, d => ((d % 7) + 7) % 7 === 0, -7, 14));
    t += .25;
    [41, 48, 57, 60].forEach((m, k) => add('piano', t + k * .07, 3.2, m, .5, -1));
    add('piano', t + .32, 3, top, .75, -1);
    if (girls.includes('sayori')) [12, 16, 19, 24].forEach((x, k) => add('bell', t + .5 + k * .18, 1.5, 65 + x, .5, -1));
    if (girls.includes('natsuki')) [69, 72, 77].forEach((m, k) => add('pizz', t + k * .22, .3, m, .8, -1));
    if (girls.includes('yuri')) add('cello', t, 3, 57, .9, -1);
    notes.sort((a, b) => a.t - b.t);
    return { notes, starts, chords, end: t + 4.2 };
  }

  // ---------- audio plumbing ----------
  let ctx = null, master, impulse, noise, sfx, muted = false, mood = null, bgm = null, piece = null;

  function build() {
    const squash = ctx.createDynamicsCompressor();
    squash.threshold.value = -14; squash.ratio.value = 8; squash.attack.value = .004;
    // The compressor lets transients through (and adds makeup gain); this curve is the hard ceiling.
    const clip = ctx.createWaveShaper();
    clip.curve = Float32Array.from({ length: 2049 }, (_, i) => {
      const x = i / 1024 - 1, a = Math.abs(x);
      return a < .6 ? x : Math.sign(x) * (.6 + .3 * Math.tanh((a - .6) / .3));
    });
    master = ctx.createGain();
    master.gain.value = muted ? 0 : 1;
    squash.connect(clip).connect(master).connect(ctx.destination);
    master.input = squash;

    const rate = ctx.sampleRate;
    let seed = 1;
    const white = () => (seed = (Math.imul(seed, 48271) >>> 0) % 2147483647) / 1073741823 - 1;
    impulse = ctx.createBuffer(2, rate * 1.8, rate);
    for (let c = 0; c < 2; c++) impulse.getChannelData(c).forEach((_, i, a) => a[i] = white() * (1 - i / a.length) ** 3);
    noise = ctx.createBuffer(1, rate, rate);
    noise.getChannelData(0).forEach((_, i, a) => a[i] = white());
    sfx = makeBus(.12, 1);
  }

  // A bus owns its reverb, so fading it silences the tail too.
  function makeBus(wet, level) {
    const input = ctx.createGain(), out = ctx.createGain(), verb = ctx.createConvolver(), send = ctx.createGain();
    verb.buffer = impulse; send.gain.value = wet; out.gain.value = level;
    input.connect(out); input.connect(verb).connect(send).connect(out); out.connect(master.input);
    return { input, out, nodes: [input, verb, send, out], live: new Set() };
  }

  function killBus(bus, fade) {
    const now = ctx.currentTime, g = bus.out.gain;
    g.cancelScheduledValues(now); g.setValueAtTime(g.value, now); g.linearRampToValueAtTime(0, now + fade);
    for (const s of bus.live) s.stop(now + fade);
    setTimeout(() => bus.nodes.forEach(x => x.disconnect()), fade * 1000 + 200);
  }

  function run(bus, src, chain, t, stop) {
    chain.reduce((a, b) => (a.connect(b), b), src).connect(bus.input);
    bus.live.add(src);
    src.onended = () => { bus.live.delete(src); [src, ...chain].forEach(x => x.disconnect()); };
    src.start(t); src.stop(stop);
  }

  // attack to peak, then exponential decay with time constant tau; damped at t+hold.
  function tone(bus, t, f, { type = 'sine', peak, attack = .005, tau, hold, release = .08, detune = 0, cut, vib }) {
    const o = ctx.createOscillator(), g = ctx.createGain(), chain = [g];
    o.type = type; o.frequency.value = f; o.detune.value = detune;
    g.gain.value = 0;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(peak, t + attack);
    if (tau) g.gain.setTargetAtTime(0, t + attack, tau);
    g.gain.setTargetAtTime(0, t + Math.max(hold, attack), release);
    const stop = t + Math.max(hold, attack) + release * 6;
    if (cut) { const lp = ctx.createBiquadFilter(); lp.frequency.value = cut; chain.unshift(lp); }
    if (vib) {
      const lfo = ctx.createOscillator(), depth = ctx.createGain();
      lfo.frequency.value = 5.2; depth.gain.value = 9;
      lfo.connect(depth).connect(o.detune);
      lfo.start(t); lfo.stop(stop); lfo.onended = () => { lfo.disconnect(); depth.disconnect(); };
    }
    run(bus, o, chain, t, stop);
  }

  function hiss(bus, t, freq, peak, len, type = 'bandpass') {
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    s.buffer = noise; f.type = type; f.frequency.value = freq;
    g.gain.value = 0;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(peak, t + .002);
    g.gain.exponentialRampToValueAtTime(.0001, t + len);
    run(bus, s, [f, g], t, t + len + .01);
  }

  const INST = {
    piano(bus, t, m, d, v, detune = 0) {
      const f = hz(m), ring = 1.3 * 2 ** ((60 - m) / 36);
      [1, .42, .2, .11, .06, .035].forEach((a, i) => {
        const k = i + 1, fk = f * k * Math.sqrt(1 + .0004 * k * k); // stiff strings are slightly sharp
        if (fk < 9000) tone(bus, t, fk, { peak: a * v * .13, tau: ring / k ** .8, hold: d, release: .12, detune });
      });
      hiss(bus, t, Math.min(f * 5, 5000), v * .035, .025);
    },
    bell(bus, t, m, d, v) {
      [[1, 1, .5], [2.76, .35, .14], [5.4, .12, .05]].forEach(([k, a, tau]) =>
        tone(bus, t, hz(m) * k, { peak: a * v * .09, tau, hold: d }));
    },
    pizz(bus, t, m, d, v) {
      tone(bus, t, hz(m), { type: 'triangle', peak: v * .12, tau: .07, hold: d, cut: 2600 });
      tone(bus, t, hz(m) * 2, { peak: v * .03, tau: .03, hold: d });
    },
    cello(bus, t, m, d, v) {
      for (const detune of [-6, 6])
        tone(bus, t, hz(m), { type: 'sawtooth', peak: v * .045, attack: .16, hold: d, release: .14, detune, cut: 950, vib: true });
    },
    pluck(bus, t, m, d, v, detune = 0) {
      tone(bus, t, hz(m), { type: 'triangle', peak: v * .17, tau: .2, hold: d, detune });
      tone(bus, t, hz(m), { type: 'square', peak: v * .03, tau: .06, hold: d, detune, cut: 2200 });
    },
    bass(bus, t, m, d, v, detune = 0) {
      tone(bus, t, hz(m), { type: 'triangle', peak: v * .17, attack: .015, tau: .3, hold: d, detune, cut: 500 });
    },
    pad(bus, t, m, d, v) {
      for (const detune of [-7, 7])
        tone(bus, t, hz(m), { type: 'triangle', peak: v * .045, attack: 2.2, hold: d, release: 1.1, detune, cut: 1100 });
    },
  };

  // ---------- background music ----------
  // 8 bars of eighth notes: Fmaj7 Dm7 Gm7 C7 | Am7 Dm7 Bbmaj7 C7
  const TUNE = [
    72, 0, 69, 72, 76, 0, 74, 0,  77, 0, 74, 0, 72, 69, 0, 0,  70, 0, 74, 77, 0, 74, 72, 0,  76, 0, 0, 72, 74, 0, 67, 0,
    72, 0, 76, 79, 0, 76, 74, 0,  77, 0, 76, 74, 0, 72, 69, 0,  70, 72, 74, 0, 77, 0, 74, 0,  72, 0, 70, 69, 67, 0, 0, 0,
  ];
  const BARS = [[41, 57, 64], [38, 53, 60], [43, 58, 65], [36, 58, 64], [45, 55, 60], [38, 53, 60], [46, 57, 62], [36, 58, 64]];
  const PADS = [[53, 57, 64], [50, 57, 60], [46, 57, 62], [48, 55, 62]];

  const MOODS = {
    club: { step: 60 / 106 / 2, wet: .15, level: .42, play: (bus, i, t) => groove(bus, i, t, false) },
    uneasy: { step: 60 / 82 / 2, wet: .3, level: .4, play: (bus, i, t) => groove(bus, i, t, true) },
    alone: {
      step: 1, wet: .7, level: .5, play(bus, i, t) {
        const chord = PADS[Math.floor(i / 8) % 4];
        if (i % 8 === 0) chord.forEach(m => INST.pad(bus, t, m, 7.5, .8));
        if (i % 8 === 3 || (i % 8 === 6 && rnd('alone', i) < .5))
          INST.piano(bus, t, chord[Math.floor(rnd('note', i) * 3)] + 12, 2.5, .45);
      },
    },
  };

  function groove(bus, i, t, off) {
    const s = i % 8, [root, a, b] = BARS[Math.floor(i / 8) % 8], m = TUNE[i % 64];
    const gone = k => off && rnd(k, i) < .28;
    const bend = k => off ? (rnd(k, i + 999) - .65) * 34 : 0;
    if (m && !gone('m')) INST.pluck(bus, t, m, .4, .8, bend('m'));
    if ((s === 0 || s === 4) && !gone('b')) INST.bass(bus, t, root + (s ? 7 : 0), .35, .8, bend('b'));
    if ((s === 2 || s === 6) && !gone('c')) for (const x of [a, b]) INST.pluck(bus, t, x, .25, .25, bend('c'));
    if (!off && s % 2) hiss(bus, t, 7000, s === 7 ? .03 : .018, .04, 'highpass');
    if (!off && s === 0) tone(bus, t, 90, { peak: .09, tau: .04, hold: .1 });
  }

  function music(next) {
    next = MOODS[next] ? next : null;
    if (!ctx || next === mood) return;
    mood = next;
    if (bgm) { clearInterval(bgm.timer); killBus(bgm.bus, 1); bgm = null; }
    if (!next) return;
    const M = MOODS[next], bus = makeBus(M.wet, 0);
    bus.out.gain.setValueAtTime(0, ctx.currentTime);
    bus.out.gain.linearRampToValueAtTime(M.level, ctx.currentTime + 1);
    let i = 0, at = ctx.currentTime + .05;
    const tick = () => {
      if (at < ctx.currentTime) at = ctx.currentTime + .05; // throttled tab: resume, don't burst
      for (; at < ctx.currentTime + 1.3; at += M.step) M.play(bus, i++, at);
    };
    bgm = { bus, timer: setInterval(tick, 100) };
    tick();
  }

  // ---------- the song ----------
  const call = (fn, x) => { try { fn?.(x); } catch (e) { console.error(e); } };

  function stopSong() {
    if (!piece) return;
    clearInterval(piece.timer); clearTimeout(piece.timer);
    if (piece.bus) killBus(piece.bus, .08);
    piece = null;
  }

  function song(picks, { ensemble = ['monika'], onNote, onEnd } = {}) {
    stopSong();
    const score = compose(picks, ensemble);
    const me = piece = {};
    // Nothing to play (or no audio): still finish, so the story never stalls.
    if (!ctx || !score.notes.length) {
      me.timer = setTimeout(() => { piece = null; call(onEnd); }, 0);
      return;
    }
    music(null);
    me.bus = makeBus(.28, .85);
    let t0 = ctx.currentTime + .25, next = 0, said = 0;
    const tick = () => {
      const now = ctx.currentTime, due = score.notes[next];
      if (due && t0 + due.t < now - .05) t0 = now + .05 - due.t; // fell behind: shift the piece rather than cram it
      for (let x; (x = score.notes[next]) && t0 + x.t < now + 2.5; next++) INST[x.inst](me.bus, t0 + x.t, x.midi, x.d, x.vel);
      // one callback per tick, so a late timer catches up gently
      if (said < score.starts.length) { if (now >= t0 + score.starts[said]) call(onNote, said++); }
      else if (now >= t0 + score.end) { stopSong(); call(onEnd); }
    };
    me.timer = setInterval(tick, 40);
    tick();
  }

  // ---------- small sounds ----------
  const PICKS = { sayori: ['bell', 81], natsuki: ['pizz', 72], yuri: ['cello', 57], monika: ['piano', 65] };

  const api = {
    unlock() {
      try {
        if (!ctx) { ctx = new (window.AudioContext || window.webkitAudioContext)(); build(); }
        return Promise.resolve(ctx.resume()).catch(() => {});
      } catch { ctx = null; return Promise.resolve(); }
    },
    music,
    pick(who) {
      if (!ctx) return;
      const [inst, m] = PICKS[who] || PICKS.monika;
      INST[inst](sfx, ctx.currentTime + .01, m, .3, .9);
    },
    click() { if (ctx) hiss(sfx, ctx.currentTime + .005, 2600, .12, .025); },
    glitch() {
      if (!ctx) return;
      const t = ctx.currentTime + .01;
      [196, 0, 196, 1244, 196, 0, 92, 92].forEach((f, i) => {
        if (f) tone(sfx, t + i * .028, f, { type: 'square', peak: .07, attack: .002, hold: .02, release: .003, cut: 2400 });
      });
    },
    song,
    stopSong,
    mute(on) {
      muted = !!on;
      if (ctx) master.gain.setTargetAtTime(muted ? 0 : 1, ctx.currentTime, .03);
    },
  };
  for (const k in api) if (k !== 'unlock') { const f = api[k]; api[k] = (...a) => { try { return f(...a); } catch (e) { console.error(e); } }; }
  return { ...api, compose };
})();
