import * as THREE from 'three';
import { View, U } from './render.js';
import { Input } from './input.js';
import { Audio } from './audio.js';
import { UI, mmss } from './ui.js';
import { Phone } from './phone.js';
import { json } from './pack.js';
import { LINES, SPEAKERS, TASKS } from '../story/lines.js';

const KEY = 'stay-on-the-line', tmp = new THREE.Vector3();
const store = { get() { try { return JSON.parse(localStorage.getItem(KEY)) ?? {}; } catch { return {}; } }, set(v) { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch { /* private window: play without saving */ } } };
export const freshStats = () => ({ answer: 0, declined: 0, holds: 0, held: 0, deaths: 0, units: 0, asked: 0, obeyed: 0, turns: 0, turnsSomebody: 0, time: 0 });

export class Game {
  constructor(canvas, chapters) {
    const s = store.get();
    this.save = s.save ?? null;
    this.endings = s.endings ?? [];
    this.settings = { volume: 0.9, bright: 0, sens: 1, invert: false, captions: true, calm: false, bob: 1, lines: 360, ...s.settings };
    this.chapters = chapters;
    this.view = new View(canvas);
    this.input = new Input(canvas);
    this.audio = new Audio();
    this.ui = new UI(this);
    this.phone = new Phone(this);
    this.durations = json('voice/meta.json');
    Object.assign(this, { time: 0, dt: 0, tasks: [], lines: [], freeAt: 0, name: 'Caller', stats: freshStats(), flags: {}, level: null, player: null, paused: false, over: true, asking: null, fear: 0, scare: 0, quake: 0, lightHealth: 1, opTalking: false, beat: 0 });
    this.input.onunlock = () => { if (this.input.enabled && !this.over) this.pause(); };
    document.addEventListener('visibilitychange', () => {
      if (document.hidden && this.level && this.input.enabled && !this.over && !this.paused) { this.pause(); this.wentQuiet = true; }
      document.title = document.hidden && this.level ? '(1) She’s still waiting' : 'Stay on the line';
    });
    this.apply();
  }

  /** Settings → machine. */
  apply() {
    const { view, settings: s } = this;
    view.fx.bright = s.bright;
    if (view.lines !== s.lines) { view.lines = s.lines; view.resize(); }
    this.audio.setVolume(s.volume);
    this.persist();
  }
  persist() { store.set({ save: this.save, settings: this.settings, endings: this.endings }); }

  // ── Scenes. A scene is a generator: yield seconds, a condition, or another scene ────────────
  run(scene, owner = this.level) {
    const it = typeof scene === 'function' ? scene() : scene;
    if (!it?.next) return { stop() {}, done: true };
    const t = { it, wait: null, at: 0, done: false, stop: () => { t.done = true; } };
    this.tasks.push(t);
    owner?.tasks.push(t);
    this.advance(t);
    return t;
  }

  advance(t) {
    for (let guard = 0; !t.done && guard < 50; guard++) {
      const w = t.wait;
      if (typeof w === 'number' ? this.time < t.at + w : typeof w === 'function' ? !w() : w && !w.done) return;
      if (typeof w === 'number') t.at += w;
      const { value, done } = t.it.next();
      if (done) { t.done = true; return; }
      if (value === undefined) { t.wait = 1e-6; t.at = this.time; return; }
      t.wait = value?.next ? this.run(value) : value;
      if (typeof value === 'number') t.at = this.time;
    }
  }

  tween(o, k, to, secs, ease = x => x * x * (3 - 2 * x)) {
    const from = o[k], t0 = this.time;
    return this.run(function* () { for (;;) { const t = secs ? Math.min(1, (this.time - t0) / secs) : 1; o[k] = from + (to - from) * ease(t); if (t >= 1) return; yield; } }.bind(this));
  }
  fade(to, secs = 1, color = 0) { this.view.fadeColor.set(color); return this.tween(this.view.fx, 'fade', to, secs); }

  // ── The line ───────────────────────────────────────────────────────────────
  /**
   * Speak a line from lines.js. Without `at` it is on the phone, in turn. With `at` ({x,y,z}, live) somebody in the world says it.
   * Returns a condition: `yield g.say('op_1_good')` waits for the end; plain `g.say(...)` does not. cut: talk over whatever is being said. as: the name on the caption.
   */
  say(id, { at, vol = 1, cut = false, bus, pan, gap = 0.28, lp, caption = true, rate = 1, as } = {}) {
    const [who, text, o = {}] = LINES[id], dur = (this.durations[id] ?? 0.9 + text.length * 0.058) / rate;
    if (cut) this.hush();
    const head = ['close', 'true'].includes(o.tone), start = at ? this.time : Math.max(this.time, this.freeAt), l = { id, who, text, dur, at, vol, start, end: start + dur, bus: bus ?? (at ? 'voice' : head ? 'head' : 'phone'), pan, lp, rate, caption, as, phone: !at };
    if (!at) this.freeAt = l.end + gap;
    this.lines.push(l);
    const wait = () => this.time >= l.end;
    wait.line = l;
    return wait;
  }

  hush() {
    for (const l of this.lines) if (l.phone) { l.snd?.stop(0.04); l.end = Math.min(l.end, this.time); l.dropped = true; if (l.sub) l.sub.t = 0.3; }
    this.lines = this.lines.filter(l => !l.dropped);
    this.freeAt = this.time;
  }

  speech() {
    this.opTalking = false;
    for (const l of this.lines) {
      if (this.time < l.start) continue;
      if (!l.on) {
        l.on = true;
        if (l.phone && this.phone.dead && l.bus === 'phone') { l.mute = true; continue; }
        l.snd = this.audio.play(l.id, { at: l.at, vol: l.vol, bus: l.bus, pan: l.pan, rate: l.rate, ref: 1.8, lp: l.lp });
        if (l.caption) l.sub = this.ui.say(l.as ? l.as : l.who === 'le' && this.flags.leah ? 'LEAH' : l.who === 'op' && this.flags.slip ? this.name.toUpperCase() : l.id.startsWith('of_') ? (l.who === 'op' ? 'OPERATOR' : 'OFFICER') : SPEAKERS[l.who], l.text, l.dur + 0.5);
      }
      if (l.bus === 'phone' && !l.mute) { this.opTalking = true; this.lipsync = l.who === 'op'; }
    }
    this.lines = this.lines.filter(l => this.time < l.end);
  }

  /** What you say. One option: E. Returns the index, or -1 if `time` runs out. */
  *ask(options, { time = Infinity } = {}) {
    const a = this.asking = { options, picked: -1 }, t0 = this.time;
    this.ui.ask(options, i => { a.picked = i; });
    yield 0.12;
    yield () => a.picked >= 0 || (a.picked = this.input.reply(options.length)) >= 0 || this.time > t0 + time;
    this.ui.ask(null);
    this.asking = null;
    if (a.picked >= 0) this.audio.play('key_beep', { bus: 'phone', vol: 0.25 });
    return a.picked;
  }

  /** Wait for a condition, repeating the lines in ids every so often until it holds. */
  *wait(cond, ids = [], every = 13) {
    for (let i = 0, t = this.time; !cond(); ) {
      yield;
      if (ids.length && this.time > Math.max(t, this.freeAt) + every) { this.say(ids[i++ % ids.length]); t = this.time; }
    }
  }

  /** The sound of the place: amb_*, or null. Cross-fades. */
  bed(name, vol = 0.5, t = 3) { if (name) this.audio.fadeBus('amb', 0.9, t); this.amb?.stop(t); this.amb = name && this.audio.play(name, { bus: 'amb', loop: true, vol, fade: t }); }
  /** Small sounds from elsewhere in the building, for ever. */
  *stray(names, lo = 12, hi = 32, vol = 0.45) {
    for (;;) {
      yield lo + Math.random() * (hi - lo);
      const a = Math.random() * 6.28, r = 5 + Math.random() * 8, { pos: p } = this.player;
      this.audio.play(names[Math.floor(Math.random() * names.length)], { at: { x: p.x + Math.cos(a) * r, y: p.y + Math.random() * 3.4, z: p.z + Math.sin(a) * r }, vol, ref: 2.5 });
    }
  }

  /** A closed caption for a sound. Sometimes it is early. */
  hear(text, secs = 2.4) { this.ui.say(null, text, secs); }
  sting(name, vol = 0.8) { this.audio.play(name, { bus: 'head', vol }); }
  /** The current instruction, by key in TASKS, or null. */
  todo(key) { this.phone.task = key ? TASKS[key] ?? key : ''; if (key) { this.stats.asked++; this.ui.todo(this.phone.task); } }
  did() { this.stats.obeyed++; }

  // ── Chapters, checkpoints, ends ────────────────────────────────────────────
  async goto(n, cp = 'start') {
    if (!this.chapters[n]) return this.quit();      // not written yet
    this.over = true; this.dying = false;
    this.input.enabled = false;
    this.view.fx.fade = 1;
    this.audio.silence(0.4);
    this.hush();
    this.ui.clear();
    const old = this.level;
    this.level = null;
    old?.dispose();
    this.tasks.length = 0; this.lines.length = 0; this.freeAt = 0; this.asking = null;
    Object.assign(this.view.fx, { glitch: 0, hurt: 0, pulse: 0, expo: 1, sat: 0.72, air: 0.05, bloom: 0.5, ao: 1.5, fov: 62, grain: 0.13, lens: 0, haze: 0.003, veil: 0.015, wet: 0 });
    Object.assign(this, { shot: null, amb: null, noBreath: false, fear: 0, scare: 0, quake: 0, lightHealth: 1, noLight: false, noRun: false, falsePause: null, onHang: null });
    const { view: v } = this;
    v.tint.set(1, 1, 1); v.glow.set(0, 0, 0);
    v.heroes.forEach(h => { Object.assign(h, { intensity: 0, decay: 1.6, distance: 30 }); h.shadow.camera.near = 0.2; h.shadow.camera.updateProjectionMatrix(); });
    v.fl.distance = 26;
    v.scene.fog.color.set(0); v.scene.fog.density = 0.02; v.scene.background.set(0); v.sky.intensity = 0.05; v.sky.color.set(0x8090a0);
    Object.assign(this.phone, { dead: false, eta: null, unit: 'UNIT 31', signal: 4, task: '' });
    U.shift.value = U.drift.value = 0;
    this.audio.muffle(20000, 0.01);
    this.player.reset();
    this.player.hammer = !!this.flags.hammer;
    this.chapter = n;
    const ch = this.chapters[n];
    await ch.load?.(this);
    if (cp === 'start' && ch.card) await this.ui.card(ch.card, ch.clock);
    this.phone.clock = ch.clock;
    const L = this.level = ch.build(this, cp);
    L.build();
    this.warm();
    this.audio.walls = (x, y, z) => (this.level ? this.level.wallsBetween(this.view.cam.position, { x, y, z }) : 0);
    this.checkpoint(cp, true);
    this.over = false;
    this.input.enabled = true;
    this.input.end();
    this.paused = false;
    this.run(L.start(cp), L);
    const { again } = this;
    this.again = false;
    if (cp !== 'start' && again) { const id = 'op_d_' + Math.min(5, this.stats.deaths); if (LINES[id] && !L.quiet) this.say(id, {}); }
  }

  // Draw everything once, unseen, so that nothing compiles or uploads in the middle of a scare.
  warm() {
    const { view: v } = this, out = [];
    v.scene.traverse(o => { out.push([o, o.frustumCulled, o.visible]); o.frustumCulled = false; o.visible = true; });      // hidden parts of the level too
    v.render();
    for (const [o, f, s] of out) { o.frustumCulled = f; o.visible = s; }
  }

  /** Back to the title. */
  quit() {
    this.over = true; this.paused = false;
    this.input.enabled = false;
    this.input.unlock();
    this.audio.silence(0.3);
    this.audio.hold(false);
    this.tasks.length = 0;
    this.view.fx.fade = 1;
    this.level?.dispose();
    this.level = null;
    this.ui.clear();
    const go = fn => () => { this.audio.start(); this.audio.setVolume(this.settings.volume); fn(); };
    this.ui.menu({
      start: go(() => { Object.assign(this, { name: 'Caller', stats: freshStats(), flags: {} }); this.goto(1); }),
      resume: this.save && go(() => { this.input.lock(); this.resume(); }),
    });
  }

  checkpoint(cp, silent) {
    this.save = { chapter: this.chapter, cp, name: this.name, stats: { ...this.stats }, flags: { ...this.flags } };
    this.persist();
    if (!silent) this.ui.saved();
  }

  resume() {
    const s = this.save;
    Object.assign(this, { name: s.name, stats: { ...freshStats(), ...s.stats }, flags: { ...s.flags } });
    return this.goto(s.chapter, s.cp);
  }

  /** The end. id: 'unit31' | 'nfa' | 'stay' | 'caller'. by: who ended the call. */
  finish(id, by) {
    const s = this.stats, n = k => String(s[k]);
    if (!this.endings.includes(id)) this.endings.push(id);
    this.save = null;
    this.persist();
    this.over = true;
    this.input.enabled = false;
    this.input.unlock();
    this.view.fx.fade = 1;
    this.ui.clear();
    this.ui.review([
      ['Handler', this.name], ['Time to answer', `${s.answer.toFixed(1)} s`], ['Calls declined first', n('declined')], ['Call length', mmss(s.time)],
      ['Times placed on hold', s.holds ? `${s.holds}, for ${mmss(s.held)}` : '0'], ['Disconnections', n('deaths')], ['Units stood down', `${s.units} of 3`],
      ['Instructions followed', `${s.obeyed} of ${s.asked}`], ['Times you looked behind you', n('turns')], ['Times there was somebody there', n('turnsSomebody')], ['Call ended by', by],
    ], () => this.quit());
  }

  /** The line goes dead. scene: what is seen before it does. */
  die(scene) {
    if (this.over || this.dying) return;
    this.dying = true;
    this.tasks.forEach(t => t.stop());           // whatever was going on is over
    this.player.frozen = true;
    this.hush();
    this.ui.ask(null); this.asking = null;
    const me = this;
    this.run(function* () {
      if (scene) yield scene;
      me.view.fx.fade = 1;
      me.audio.silence(0.02);
      me.audio.play('beep_end', { bus: 'head', vol: 0.5 });
      me.over = true; me.dying = false;
      me.input.enabled = false;
      me.input.unlock();
      const s = me.save;            // what you did since the checkpoint is undone; that you died is not
      s.stats.deaths = ++me.stats.deaths; s.stats.turns = me.stats.turns; s.stats.turnsSomebody = me.stats.turnsSomebody; s.stats.time = me.stats.time;
      me.persist();
      yield 0.9;
      me.again = true;
      me.ui.dead();
    });
  }

  pause() {
    if (this.paused || this.over || this.dying) return;
    this.stats.holds++;
    if (this.falsePause) { const f = this.falsePause; this.falsePause = null; this.run(f); return; }
    this.paused = true;
    this.pausedAt = performance.now();
    this.input.enabled = false;
    this.input.unlock();
    this.audio.hold(true);
    this.ui.hold(true);
  }

  unpause() {
    if (!this.paused) return;
    this.paused = false;
    this.stats.held += (performance.now() - this.pausedAt) / 1000;
    this.audio.hold(false);
    this.ui.hold(false);
    this.input.enabled = true;
    this.input.end();
    this.input.lock();
    if (this.wentQuiet) { this.wentQuiet = false; if (this.time > this.freeAt && !this.phone.dead) this.say('op_p_there'); }
  }

  // ── Every frame ────────────────────────────────────────────────────────────
  tick(dt) {
    this.dt = dt;
    this.time += dt;
    this.stats.time += dt;
    U.time.value = this.time;
    if (this.player) { this.player.loudBefore = this.player.loud; this.player.loud = 0; }
    for (const t of [...this.tasks]) this.advance(t);
    this.tasks = this.tasks.filter(t => !t.done);
    this.speech();
    const { level: L, view, player: p, audio } = this;
    if (L) {
      if (this.input.enabled && this.input.hit('pause')) this.pause();
      this.input.box?.classList.toggle('canhang', !!this.onHang);
      if (this.onHang && this.input.held('hang')) { this.hanging = (this.hanging ?? 0) + dt; if (this.hanging > 1.2) { const f = this.onHang; this.onHang = null; this.hanging = 0; f(); } } else this.hanging = 0;
      L.tick?.(dt);
      p.update(dt);
      L.update(dt);
      this.lamps(dt);
      // fear: what the actors say it should be, slow to leave
      this.fear += (this.scare - this.fear) * (1 - Math.exp(-dt * (this.scare > this.fear ? 3 : 0.35)));
      this.scare = 0;
      const fx = view.fx;
      fx.glitch = Math.max(0, fx.glitch - dt * 1.6);
      fx.hurt += ((1 - p.health) * 0.9 - fx.hurt) * Math.min(1, dt * 3);
      this.heart(dt);
      this.breathing();
      audio.update(dt, view.cam, p.covered > 0.5);
    }
    this.phone.update(dt);
    this.ui.update(dt);
    this.input.end();
  }

  heart(dt) {
    const { player: p } = this, k = Math.max(this.fear, (1 - p.health) * 0.9, p.holding ? 1 - p.breath : 0);
    this.view.fx.pulse = Math.max(0, (this.view.fx.pulse ?? 0) - dt * 2.4);
    if (k < 0.18) return;
    if ((this.beat -= dt) > 0) return;
    this.beat = 1.05 - k * 0.55;
    this.view.fx.pulse = k * 0.9;
    this.audio.play('heart', { bus: 'head', vol: 0.15 + k * 0.65, wet: 0 });
  }

  // Your own breath: calm, scared, or not there at all.
  breathing() {
    const p = this.player, a = this.audio;
    this.bA ??= {};
    const want = this.dying || this.noBreath ? null : p.holding ? null : this.fear > 0.35 || p.stamina < 0.45 || p.health < 0.5 ? 'breath_scared' : 'breath_calm';
    if (this.bA.name !== want || this.bA.snd?.dead) {
      this.bA.snd?.stop(0.12);
      this.bA = { name: want, snd: want && a.play(want, { bus: 'head', loop: true, vol: want === 'breath_scared' ? 0.34 : 0.1, fade: 0.25, wet: 0, offset: Math.random() * 6 }) };
    }
  }

  // Level lamps compete for a fixed pool of real ones: nearest and brightest win, and they cross-fade.
  lamps(dt) {
    const { view, level: L } = this, eye = view.cam.position, calm = this.settings.calm;
    for (const l of L.lights) {
      l.k = L.flicker(l, this.time, calm);
      l.score = l.on || l.fade ? l.i * Math.min(1, l.d / Math.max(1, l.pos.distanceTo(eye))) / (1 + l.pos.distanceToSquared(eye) * 0.05) : 0;
      l.mesh?.forEach(m => { m.emissiveIntensity = l.k * l.glow; });
      if (l.buzz && !l.buzz.dead) l.buzz.set({ vol: l.on ? 0.05 + l.k * 0.09 : 0, t: 0.02 });
    }
    const best = new Set(L.lights.filter(l => l.score > 0.004).sort((a, b) => b.score - a.score).slice(0, view.points.length));
    for (const p of view.points) {
      const l = p.userData.l;
      if (l && (!L.lights.includes(l) || (!best.has(l) && (l.fade = Math.max(0, l.fade - dt * 4)) === 0))) p.userData.l = null;
    }
    for (const l of best) {
      let p = view.points.find(q => q.userData.l === l) ?? view.points.find(q => !q.userData.l);
      if (!p) continue;
      p.userData.l = l;
      l.fade = Math.min(1, l.fade + dt * 6);
    }
    for (const p of view.points) {
      const l = p.userData.l;
      p.intensity = l ? l.i * l.k * l.fade : 0;
      if (l) { p.position.copy(l.pos); p.color.copy(l.color); p.distance = l.d; }
    }
  }
}
