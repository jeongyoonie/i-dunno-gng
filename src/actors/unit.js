import * as THREE from 'three';
import { Actor, rand, flat, wrap } from './actor.js';

/**
 * Units 12, 07 and 22: people with torches, looking for a woman who rang for help.
 * route: [{x, z, look, say, wait}]. hero: which of the two shadowed lamps is the torch, or -1.
 */
export class Unit extends Actor {
  constructor(L, body, { route, hero = -1, voice, ...o }) {
    super(L, body, { x: route[0].x, z: route[0].z, clip: 'walk', ...o });
    Object.assign(this, { path: route, hero, voice, notice: 0, stride: 0.72, down: false, beam: new THREE.Vector3(0, -0.12, 1), sweep: rand(0, 9), turnRate: 2.4 });
    this.think(this.patrol());
  }

  step() { this.g.audio.any('step_concrete', 4, { at: this.pos, vol: 0.55 }); }

  *patrol() {
    for (let i = 1; ; i = (i + 1) % this.path.length) {
      const s = this.path[i];
      yield this.go(s, { speed: 1.05 });
      this.play('look');
      if (s.look) yield this.turn(s.look);
      if (s.say && !s.said) { s.said = true; yield this.says(s.say); }
      yield s.wait ?? rand(1.5, 3);
    }
  }

  update(dt) {
    super.update(dt);
    this.torch(dt);
    const { g } = this, { player: p } = g;
    if (this.down || g.over || this.held) return;
    const d = this.pos.distanceTo(p.pos), a = Math.abs(wrap(Math.atan2(p.pos.x - this.pos.x, p.pos.z - this.pos.z) - this.yaw));
    const lit = p.light || this.onBeam(p.eye), eye = (a < 0.75 && d < (lit ? 14 : 4.5)) || (a < 1.4 && d < 1.6), see = eye && !p.hidden && this.L.sees(this.headAt, p.eye), hear = this.hears(0.6) >= 1;
    this.notice = Math.max(0, this.notice + dt * (see ? (lit ? 1.5 : 0.8) * (1.6 - d / 14) : hear ? 0.5 : -0.35));
    if (hear && !this.busy && !see) this.think(this.wonder(p.pos.clone()));
    if (this.notice > 1 && !this.busy2) this.think(this.found());
    if (d < 9) g.scare = Math.max(g.scare, 0.25 + this.notice * 0.4);
  }

  onBeam(at) {
    if (this.hero < 0) return false;
    const d = at.clone().sub(this.headAt), l = d.length();
    return l < 13 && d.dot(this.beam) / l > 0.93;
  }

  torch(dt) {
    const h = this.g.view.heroes[this.hero];
    if (!h) return;
    this.sweep += dt;
    const y = this.yaw + (this.route ? 0.22 : 0.6) * Math.sin(this.sweep * 0.9) + 0.1 * Math.sin(this.sweep * 2.3), from = this.c.bone('hand_r')?.getWorldPosition(new THREE.Vector3()) ?? this.headAt;
    this.beam.set(Math.sin(y), -0.16 + 0.06 * Math.sin(this.sweep * 1.3), Math.cos(y)).normalize();
    h.position.copy(from).addScaledVector(this.beam, 0.25);
    h.target.position.copy(h.position).add(this.beam); h.target.updateMatrixWorld();
    h.angle = 0.36; h.penumbra = 0.6; h.color.set(0xfff0d8); h.intensity = this.down ? 0 : 60;
  }

  *wonder(at) {
    this.busy = true;
    this.halt();
    this.play('startle', { once: true });
    if (!this.asked) { this.asked = true; this.says('u07_hear'); }
    yield 1.1;
    yield this.go(at, { speed: 1.2, near: 1.2 });
    this.play('look');
    yield 3.2;
    this.busy = false;
    yield* this.patrol();
  }

  /** Kindly. That is the worst of it. */
  *found() {
    this.busy2 = this.busy = true;
    const { g } = this, { player: p } = g;
    this.says('u_there');
    let lost = 0;
    const got = this.go(p.pos, { speed: 3.1, near: 0.95, clip: 'run' });
    for (;;) {
      yield;
      lost = this.L.sees(this.headAt, p.eye) && !p.hidden ? 0 : lost + g.dt;
      if (got() || flat(this.pos, p.pos) < 1.05) { g.level.caught?.(this); return; }
      if (lost > 4.5) break;
    }
    this.halt();
    this.play('look');
    yield 1.5;
    this.says('u_lost');
    yield 2.5;
    this.notice = 0;
    this.busy2 = this.busy = false;
    yield* this.patrol();
  }

  /** Is the player close behind, unseen? */
  open() {
    const { player: p } = this.g, d = flat(this.pos, p.pos);
    return !this.down && !this.held && d < 1.15 && this.notice < 0.8 && Math.abs(wrap(Math.atan2(p.pos.x - this.pos.x, p.pos.z - this.pos.z) - this.yaw)) > 1.9;
  }
}
