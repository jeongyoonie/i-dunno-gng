import * as THREE from 'three';
import { Actor, rand, flat } from './actor.js';

const GRACE = 2;     // seconds of light before the hands come down
const side = new THREE.Vector3(), tmp = new THREE.Vector3();

/**
 * The neighbours. kind: 'a' ears, 'b' eyes, 'c' mouth. They never move while you look.
 * creep: how near they will come while you are not looking (metres), or 0 to stay. says: line ids, murmured in the dark.
 */
export class Neighbour extends Actor {
  constructor(L, kind, { creep = 0, says = [], scream = true, ...o } = {}) {
    super(L, 'neighbour_' + kind, { clip: 'cover', ...o });
    Object.assign(this, { creep, says: [...says], scream, lit: 0, moved: 0, nextSay: rand(1, 4), chest: new THREE.Vector3() });
    this.solid = L.solid(0, 0, 0, 0, 0, 0, { body: true });
    this.loops = [this.sound('nb_breath', { loop: true, vol: 0.35, ref: 0.6, roll: 2.2, offset: rand(0, 4) })];
    this.mixer.timeScale = 0;
  }

  update(dt) {
    const { g, L } = this, { player: p } = g, d = this.pos.distanceTo(p.pos);
    this.chest.copy(this.pos).setY(this.pos.y + 1.25);
    super.update(dt);
    const s = this.solid, r = 0.17;
    Object.assign(s, { x0: this.pos.x - r, x1: this.pos.x + r, z0: this.pos.z - r, z1: this.pos.z + r, y0: this.pos.y, y1: this.pos.y + 1.7 });
    if (g.over || this.busy) return;
    // behind a wall they are not drawn. Half a metre to either side counts, or they would come round a corner in one piece
    const sx = (p.pos.z - this.pos.z) / d / 2, sz = (this.pos.x - p.pos.x) / d / 2, near = d < 1.5 || [0, 1, -1].some(k => L.sees(p.eye, side.copy(this.chest).add(tmp.set(sx * k, 0, sz * k))));
    for (const m of this.c.meshes ?? []) m.visible = near;
    const seen = d < 14 && (L.seen(this.headAt) || L.seen(this.chest));
    if (d < 6 && seen) g.scare = Math.max(g.scare, 0.35 * (1 - d / 7));
    // light on the face
    if (this.scream) {
      const on = d < 9 ? Math.max(p.lit(this.headAt), p.lit(this.chest) * 0.7) : 0;
      this.lit = Math.max(0, this.lit + (on > 0.2 ? dt * (0.6 + on) : -dt * 0.6));
      if (this.lit > GRACE) { this.think(this.tell()); return; }
    }
    // nearer
    if (this.creep && !seen && d < 16 && g.time > this.moved) {
      this.moved = g.time + rand(2.2, 5);
      const gap = d - this.creep;
      if (gap > 0.25) {
        const path = L.path(this.pos, p.pos), q = path?.[0];
        if (q) {
          const l = flat(this.pos, q), k = Math.min(l, gap, rand(0.5, 1.6)), to = new THREE.Vector3(this.pos.x + (q.x - this.pos.x) / l * k, this.pos.y, this.pos.z + (q.z - this.pos.z) / l * k);
          if (!L.seen(to.clone().setY(to.y + 1.3), 0.25) && !L.actors.some(a => a !== this && !a.dead && flat(a.pos, to) < 0.7)) { this.pos.copy(to); if (d < 5) this.sound('nb_shift', { vol: 0.35 }); }
        }
      }
      this.yaw = this.toYaw = Math.atan2(p.pos.x - this.pos.x, p.pos.z - this.pos.z);
    }
    // what they told the police
    if (this.says.length && d < 3.4 && !p.light && (this.nextSay -= dt) < 0) { const id = this.says.shift(); this.nextSay = rand(7, 11); this.g.say(id, { at: this.headAt, vol: 0.8, lp: 5200 }); }
  }

  /** You were shining it for too long. */
  *tell() {
    this.busy = true;
    this.mixer.timeScale = 1;
    this.play('reveal', { once: true, fade: 0.1 });
    yield 0.7;
    this.sound('nb_scream', { vol: 1.3, ref: 4 });
    this.g.view.fx.glitch = 1;
    const { L, g } = this;
    if (L.officer && !L.officer.deaf) { L.officer.heardAt = this.pos.clone(); L.officer.heardT = g.time; if (!L.officer.awake) L.officer.think(L.officer.alert()); } else L.screamed?.(this);
    g.phone.eta && typeof g.phone.eta === 'number' && (g.phone.eta = Math.max(0.05, g.phone.eta - 1.5));
    for (const t0 = g.time; g.time < t0 + 3;) { this.c.morph('scream', Math.min(1, (g.time - t0) * 5)); yield; }
    for (const t0 = g.time; g.time < t0 + 1.2;) { this.c.morph('scream', 1 - Math.min(1, (g.time - t0))); yield; }
    this.play('cover', { fade: 0.8 });
    yield 1;
    this.mixer.timeScale = 0;
    this.lit = -6;                               // it will put up with rather more now
    this.busy = false;
  }
}
