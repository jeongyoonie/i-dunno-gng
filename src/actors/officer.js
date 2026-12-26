import * as THREE from 'three';
import { Actor, rand, flat, wrap } from './actor.js';

const WALK = 0.85, STALK = 3.65;

/**
 * Unit 31. Eyes shut, he only hears; once the head comes up he sees as well.
 * rounds([{x, z, yaw, enter}]) sets him going from door to door. Everything else he decides for himself.
 */
export class Officer extends Actor {
  constructor(L, o = {}) {
    super(L, 'officer', { clip: 'idle', ...o });
    Object.assign(this, { eyes: 0, awake: false, stride: 0.72, sharp: 1, deaf: false, spots: [], turnRate: 2.6 });
    L.officer = this;
    this.loops = [this.sound('of_breath', { loop: true, vol: 0.5, ref: 0.9, roll: 1.8 })];
  }

  step() {
    this.g.audio.any('of_step', 4, { at: this.pos, vol: this.awake ? 1 : 0.75, ref: 2.2 });
    if (Math.random() < 0.6) this.sound('of_coat', { vol: 0.35 });
  }

  // Before he goes through a door he knocks. Always. Unless he is awake.
  door(d) { if (!d.want && this.awake) d.set(1, { speed: 7 }); }

  update(dt) {
    super.update(dt);
    const { player: p } = this.g, d = this.pos.distanceTo(p.pos), k = this.hears(this.sharp);
    if (d < 14 && Math.abs(p.pos.y - this.pos.y) < 2.2 && !this.calm) this.g.scare = Math.max(this.g.scare, this.awake ? 1 : 0.2 + 0.5 * (1 - d / 14));
    if (this.deaf || this.g.over || this.killing) return;
    if (k >= 1) { this.heardAt = p.pos.clone(); this.heardT = this.g.time; if (!this.awake) this.think(this.alert()); }
    if (this.awake && this.sees()) { this.heardAt = p.pos.clone(); this.heardT = this.g.time; this.saw = this.g.time; }
    if (!p.hidden && d < (this.awake ? 0.95 : 0.62) && Math.abs(p.pos.y - this.pos.y) < 1.5) this.take();
  }

  pose(dt) {
    const { g, c } = this;
    this.eyes += ((this.awake || this.killing ? 1 : 0) - this.eyes) * Math.min(1, dt * 14);
    c.morph('eyes_open', this.eyes);
    c.morph('mouth', g.opTalking && g.lipsync ? g.audio.opLevel : this.voice ? this.voice : 0);
    if (this.awake && this.stare !== false) this.gaze(g.view.cam.position, 0.8);
  }

  sees() {
    const { player: p } = this.g, d = this.pos.distanceTo(p.pos);
    if (p.hidden || d > 13 || Math.abs(p.pos.y - this.pos.y) > 2) return false;
    if (Math.abs(wrap(Math.atan2(p.pos.x - this.pos.x, p.pos.z - this.pos.z) - this.yaw)) > 1.1 && d > 2) return false;
    return (d < 6 || p.light) && this.L.sees(this.headAt, p.eye);
  }

  // ── What he does ───────────────────────────────────────────────────────────
  rounds(spots = this.spots) { this.spots = spots; this.awake = false; this.think(this.doors_()); }

  *doors_() {
    const n = this.spots.length;
    this.at ??= 0;
    for (; ; this.at = (this.at + 1) % n) {
      const s = this.spots[this.at];
      yield this.go(s, { speed: WALK });
      this.play('idle');
      yield this.turn(s.yaw ?? s.face);
      if (s.d?.want) { yield* this.enter(s); continue; }
      yield* this.listen(rand(3, 5.5));
      yield* this.knock(s);
      yield rand(1.4, 2.4);
      if (s.enter) yield* this.enter(s);
    }
  }

  *listen(secs) { this.play('listen', { once: true, fade: 0.6 }); yield secs; }

  /** Three knocks, in time with the hand. */
  *knock({ sound = 'knock_hard', vol = 1 } = {}) {
    const done = this.play('knock', { once: true, fade: 0.3 });
    yield 0.45;
    this.sound(sound, { vol, ref: 3 });
    this.g.hear('three knocks');
    yield done;
  }

  *enter(s) {
    if (s.d) { s.d.set(1, { speed: 1 }); yield 1; }
    yield this.go(s.enter, { speed: WALK });
    this.play('idle');
    const hs = this.L.hides.filter(h => flat(h.at, this.pos) < 5 && Math.abs(h.at.y - this.pos.y) < 1.8).sort((a, b) => b.used - a.used);
    for (const h of hs) if (Math.random() < 0.25 + h.used * 0.22) { yield* this.check(h); break; }
    yield rand(1, 2);
    yield this.go(s, { speed: WALK });
  }

  // The tell: the head comes up, and the eyes open.
  *alert() {
    this.awake = true;
    this.halt();
    this.stare = false;
    this.sound('of_snap', { vol: 1, ref: 2.5 });
    this.play('snap', { once: true, fade: 0.08 });
    this.g.sting('sting_near', 0.5);
    yield 0.95;
    this.stare = true;
    yield* this.hunt();
  }

  *hunt() {
    for (let calm = 0; calm < 2;) {
      const to = this.heardAt.clone(), t = this.heardT;
      this.play('stalk');
      const there = this.go(to, { speed: STALK, near: 0.5, clip: 'stalk' });
      yield () => there() || this.heardT > t + 0.25;
      if (this.heardT > t + 0.25) continue;
      this.play('idle', { fade: 0.4 });
      yield* this.wait(rand(1.6, 2.6), t);
      if (this.heardT > t + 0.25) continue;
      const { player: p } = this.g, sure = p.hidden && this.saw > this.g.time - 5;
      const hs = this.L.hides.filter(h => flat(h.at, this.pos) < 6.5 && Math.abs(h.at.y - this.pos.y) < 1.8).sort((a, b) => flat(a.at, this.pos) - flat(b.at, this.pos));
      const h = sure ? p.hidden : hs.find(x => Math.random() < 0.3 + x.used * 0.2);
      if (h) { yield* this.check(h, sure); if (this.heardT > t + 0.25) continue; }
      calm++;
    }
    this.awake = false;
    this.play('idle', { fade: 1.2 });
    yield 1.5;
    this.onlost?.();
    if (this.spots.length) yield* this.doors_();
  }
  *wait(secs, since) { const e = this.g.time + secs; yield () => this.g.time > e || this.heardT > since + 0.25; }

  /** He knocks on your hiding place, politely, and puts his ear to it. Do not breathe. */
  *check(h, sure = false) {
    const { g } = this, { player: p } = g, d = 0.72;
    this.awake = false;
    yield this.go({ x: h.at.x + Math.sin(h.yaw + Math.PI) * d, z: h.at.z + Math.cos(h.yaw + Math.PI) * d }, { speed: WALK * 1.3, near: 0.3 });
    this.play('idle');
    yield this.turn(h.at);
    yield* this.knock({ sound: h.knock ?? 'knock_wood_close', vol: 0.9 });
    this.play('stand_listen', { once: true, fade: 0.5 });
    // the bend takes his head half a metre to his right; he shuffles over, so that the ear ends up against it
    const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw), to = [h.at.x - fx * 0.36 + fz * 0.5, h.at.z - fz * 0.36 - fx * 0.5];
    g.tween(this.pos, 'x', to[0], 1.1); g.tween(this.pos, 'z', to[1], 1.1);
    if (sure) { yield 1.6; if (p.hidden === h) { this.take(); return; } }
    yield 0.9;
    this.close = h;
    for (let heard = 0, t0 = g.time; g.time < t0 + rand(4.5, 6.5); ) {
      yield;
      if (p.hidden !== h) break;
      heard += (p.holding ? 0 : 1) * g.dt + (p.light || p.loudBefore > 3 ? g.dt * 3 : 0);
      if (heard > 0.8) { this.close = null; this.take(); return; }
    }
    this.close = null;
    this.play('idle', { fade: 0.6 });
    yield 0.8;
  }

  /** He has you. */
  take() {
    const { g } = this;
    if (this.killing || g.over || g.dying) return;
    this.killing = true;
    this.halt();
    this.mind?.stop();
    const { player: p } = g, me = this, eye = g.view.cam.position.clone();
    this.yaw = this.toYaw = Math.atan2(eye.x - this.pos.x, eye.z - this.pos.z);
    g.die((function* () {
      p.hidden = null; p.light = false;
      const f = p.dir(new THREE.Vector3());
      // he is simply there, bending
      me.pos.set(eye.x + f.x * 0.62, me.pos.y, eye.z + f.z * 0.62);
      me.yaw = me.toYaw = Math.atan2(-f.x, -f.z);
      me.play('grab', { once: true, fade: 0.05 });
      p.aim = { at: me.headAt, speed: 16 };
      me.sound('of_snap', { vol: 1.2 });
      g.view.fx.glitch = 1.2;
      g.view.heroes[1].position.copy(eye).add(new THREE.Vector3(0, -0.35, 0)); g.view.heroes[1].target.position.copy(me.headAt).setY(eye.y + 0.25); g.view.heroes[1].target.updateMatrixWorld();
      g.view.heroes[1].color.set(0xbcd0ff); g.view.heroes[1].intensity = 3; g.view.heroes[1].angle = 0.7;
      yield 0.5;
      g.audio.play('of_shriek', { bus: 'head', vol: 0.5 });
      yield 0.85;
    })());
  }
}

/**
 * UNIT 31 — n MIN. Counts down on the phone while you are quiet, faster while you are not; at zero he is on your floor.
 * arrive: called at zero. Returns {stop, add}.
 */
export function eta(g, minutes, arrive, { secs = 60 } = {}) {
  g.phone.eta = minutes;
  const t = g.run(function* () {
    let was = Math.ceil(minutes);
    while (g.phone.eta > 0) {
      yield;
      const p = g.player;
      g.phone.eta -= g.dt / secs * (1 + (p.loud > 9 ? 2.2 : p.loud > 5.5 ? 0.7 : 0));
      if (Math.ceil(g.phone.eta) < was) { was = Math.ceil(g.phone.eta); if (was > 0) g.audio.play('radio_blip', { bus: 'phone', vol: 0.4 }); }
    }
    g.phone.eta = 0;
    arrive();
  });
  return { stop: () => t.stop(), add: m => { g.phone.eta = Math.max(0.05, g.phone.eta + m); } };
}
