import { Actor, rand, flat } from './actor.js';

/**
 * The held. Blind. They stand where they were left, and the tune plays inside them.
 * Three blows put one down; while it is down, one more finishes it. queue: it only sways and turns its head.
 */
export class Held extends Actor {
  constructor(L, o = {}) {
    super(L, 'held', { fps: 12, ...o });
    Object.assign(this, { hp: 3, state: 'idle', stride: 0.575, home: { x: this.pos.x, z: this.pos.z }, queue: !!o.queue, cool: 0, turnRate: 3, vol: o.vol ?? 0.75 });
    this.tune = this.sound('mus_hold', { loop: true, vol: this.vol, ref: 1.1, roll: 1.5, lp: 3400, rate: 1, offset: rand(0, 40) });
    this.loops = [this.tune, this.sound('held_idle', { loop: true, vol: 0.4, ref: 0.8, roll: 2, offset: rand(0, 5) })];
  }

  step(surf) { this.g.audio.any(surf === 'wet' ? 'step_wet' : 'step_carpet', 4, { at: this.pos, vol: 0.5, rate: 0.8 }); }

  update(dt) {
    super.update(dt);
    if (this.dead || this.queue || this.g.over) return;
    const { player: p } = this.g, d = flat(this.pos, p.pos), k = this.hears(0.9), here = Math.abs(p.pos.y - this.pos.y) < 1.4;
    this.cool -= dt;
    if (here && d < 9) this.g.scare = Math.max(this.g.scare, (this.state === 'hunt' ? 0.75 : 0.3) * (1 - d / 10));
    if (/down|hurt|fall/.test(this.state)) return;
    if (here && (k >= 1 || (d < 0.7 && !p.hidden))) {
      this.heardAt = { x: p.pos.x, z: p.pos.z }; this.heardT = this.g.time;
      if (this.state !== 'hunt') this.think(this.hunt());
    }
    if (this.state === 'hunt' && here && !p.hidden && d < 0.95 && this.cool <= 0) this.think(this.bite());
  }

  *hunt() {
    this.state = 'hunt';
    this.halt();
    this.tune.set({ rate: 1.22, vol: this.vol * 1.3, t: 1.5 });
    this.sound('held_alert', { vol: 0.9 });
    yield this.play('twitch', { once: true, fade: 0 });
    let t = this.heardT;
    while (this.g.time - this.heardT < 7) {
      const far = flat(this.pos, this.heardAt) > 3.2;
      this.stride = far ? 0.575 : 0.833;                     // half of what each clip covers
      const there = this.go(this.heardAt, { speed: far ? 1.15 : 2.5, near: 0.55, clip: far ? 'walk' : 'charge' });
      yield () => there() || this.heardT > t + 0.4;
      t = this.heardT;
      if (there()) { this.play('idle'); yield 0.5; }
    }
    this.state = 'idle';
    this.tune.set({ rate: 1, vol: this.vol, t: 3 });
    // it goes back to its place, and waits its turn
    this.stride = 0.575;
    yield this.go(this.home, { speed: 0.6, rate: 0.6 / 1.15 });
    this.play('idle');
  }

  *bite() {
    const { g } = this, { player: p } = g;
    this.cool = 2;
    this.halt();
    this.turn(p.pos);
    this.play('attack', { once: true, fade: 0.05 });
    this.sound('held_attack', { vol: 1 });
    yield 0.42;
    if (flat(this.pos, p.pos) < 1.35 && !p.hidden) p.hurt(0.34, this.pos);
    yield 0.7;
    this.heardAt = { x: p.pos.x, z: p.pos.z }; this.heardT = g.time;
    yield* this.hunt();
  }

  struck() {
    if (this.dead || this.state === 'fall') return;
    this.queue = false;
    this.g.audio.any('held_hurt', 2, { at: this.headAt, vol: 0.9 });
    if (this.state === 'down') { this.finish(); return; }
    this.think(--this.hp > 0 ? this.stagger() : this.drop());
  }

  *stagger() { this.state = 'hurt'; this.halt(); yield this.play('hit', { once: true, fade: 0 }); this.heardAt = { ...this.g.player.pos }; this.heardT = this.g.time; yield* this.hunt(); }

  *drop() {
    this.state = 'fall';
    this.halt();
    this.tune.set({ rate: 0.7, vol: 0.5, t: 2 });
    yield this.play('fall', { once: true, fade: 0.05 });
    this.g.audio.play('body_fall', { at: this.pos, vol: 0.8 });
    this.state = 'down';
    this.play('down');
    const crawl = this.sound('held_crawl', { loop: true, vol: 0.5 });
    yield rand(9, 14);
    crawl.stop(0.2);
    this.state = 'fall'; this.hp = 2;
    yield this.play('getup', { once: true });
    this.heardAt = { ...this.g.player.pos }; this.heardT = this.g.time;
    yield* this.hunt();
  }

  finish() {
    this.dead = true;
    this.mind?.stop();
    this.play('die', { once: true, fade: 0.1 });
    this.g.audio.play('stomp', { at: this.pos, vol: 0.9 });
    this.sound('held_die', { vol: 0.9 });
    this.tune.set({ rate: 0.35, vol: 0, t: 3.4 });
    this.g.run((function* () { yield 3.6; this.loops.forEach(s => s.stop(0.5)); }).bind(this), this.L);
  }

  pose() { if (this.watch) this.gaze(this.g.view.cam.position, this.watch); }
}
