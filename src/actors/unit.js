import * as THREE from 'three';
import { Actor, rand, flat, wrap } from './actor.js';

const HALF = 0.36, REACH = 13;       // the torch: half its angle, and how far it is any use
const CONE = new THREE.ConeGeometry(Math.tan(HALF) * 0.92, 1, 28, 1, true).translate(0, -0.5, 0).rotateX(-Math.PI / 2), LENS = new THREE.SphereGeometry(0.035, 8, 6);
const tmp = new THREE.Vector3(), Z = new THREE.Vector3(0, 0, 1);

/** The beam hanging in the damp, so that anybody can see from anywhere where it points. It thins out along its length, and towards its edge. */
const beam = () => new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { k: { value: 1 } },
  vertexShader: `varying float d;varying vec3 n,e;void main(){vec4 w=modelViewMatrix*vec4(position,1.);d=length(w.xyz-(modelViewMatrix*vec4(0.,0.,0.,1.)).xyz);
    n=normalMatrix*normal;e=-w.xyz;gl_Position=projectionMatrix*w;}`,
  fragmentShader: `uniform float k;varying float d;varying vec3 n,e;void main(){float a=pow(abs(dot(normalize(n),normalize(e))),2.2)*k/(.5+d*.55)*smoothstep(${REACH}.,2.,d);gl_FragColor=vec4(vec3(1.,.94,.82)*a*.16,1.);}`,
});

/**
 * Units 12, 07 and 22: people with torches, looking for a woman who rang for help.
 * route: [{x, z, look, say, wait}], round and round. They stand at its first point and begin with point `at`. hero: which of the two shadowed lamps is the torch, or -1. as: what the captions call them.
 * They see what is lit and what is close. First they stop, and the torch comes round and stays on you; then they are sure.
 */
export class Unit extends Actor {
  constructor(L, body, { route, at = 1, hero = -1, as, ...o }) {
    super(L, body, { x: route[0].x, z: route[0].z, clip: 'walk', ...o });
    Object.assign(this, { path: route, at: at % route.length, hero, as, notice: 0, stride: 0.72, down: false, beam: new THREE.Vector3(0, -0.12, 1), sweep: rand(0, 9), turnRate: 2.4, reach: REACH, dim: 1 });
    this.cone = new THREE.Mesh(CONE, beam());
    this.lens = new THREE.Mesh(LENS, new THREE.MeshBasicMaterial());
    L.group.add(this.cone, this.lens);
    this.pool = L.light({ x: 0, y: 1, z: 0, color: 0xfff0d8, i: 1.6, d: 5, air: 0 });       // where it lands, for a torch that has no shadowed lamp
    this.think(this.patrol());
  }

  says(id, o = {}) { return super.says(id, { as: this.as, ...o }); }
  step() { this.g.audio.any('step_concrete', 4, { at: this.pos, vol: 0.55 }); }

  *patrol() {
    for (;; this.at = (this.at + 1) % this.path.length) {
      const s = this.path[this.at];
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
    if (this.down || g.over || this.held || g.ui.paper) return;
    const d = this.pos.distanceTo(p.pos), a = Math.abs(wrap(Math.atan2(p.pos.x - this.pos.x, p.pos.z - this.pos.z) - this.yaw));
    const lit = p.light || this.onBeam(p.eye), eye = (a < 0.75 && d < (lit ? 14 : p.crouch ? 2.8 : 4.5)) || (a < 1.4 && d < 1.6), see = eye && !p.hidden && this.L.sees(this.headAt, p.eye), hear = !see && this.hears(0.6) >= 1;
    this.notice = Math.max(0, this.notice + dt * (see ? 1 / (1.2 + d * (lit ? 0.25 : 0.5)) : hear ? 0.4 : -0.3));
    if (!this.busy && (hear || this.notice > 0.4)) this.think(this.wonder(p.pos.clone()));
    if (this.notice > 1 && !this.sure) this.think(this.found());
    if (d < 9) g.scare = Math.max(g.scare, 0.25 + this.notice * 0.4);
  }

  onBeam(at) { const d = tmp.copy(at).sub(this.headAt), l = d.length(); return l < REACH && d.dot(this.beam) / l > 0.93; }

  torch(dt) {
    const { g, beam: b, cone, lens, pool } = this, h = g.view.heroes[this.hero];
    pool.on = !h || !!this.near;             // near: it comes back up off the floor, on to their face
    this.sweep += dt;
    let y = this.yaw + (this.route ? 0.22 : 0.6) * Math.sin(this.sweep * 0.9) + 0.1 * Math.sin(this.sweep * 2.3), x = -0.16 + 0.06 * Math.sin(this.sweep * 1.3);
    const from = this.c.bone('hand_r')?.getWorldPosition(new THREE.Vector3()) ?? this.headAt.clone();
    if (this.fallen) { from.copy(this.fallen.at); y = this.fallen.yaw; x = this.fallen.up; } else if (this.stare) { tmp.copy(this.stare).sub(from); y = Math.atan2(tmp.x, tmp.z); x = tmp.y / Math.max(0.6, Math.hypot(tmp.x, tmp.z)); }
    b.lerp(tmp.set(Math.sin(y), x, Math.cos(y)), 1 - Math.exp(-7 * dt)).normalize();
    from.addScaledVector(b, 0.16);
    // as far as whatever it lands on
    const to = Math.min(REACH, this.L.ray(from, tmp.copy(from).addScaledVector(b, REACH), s => !s.clear && !s.body), b.y < 0 ? from.y / -b.y : REACH);
    this.reach += (to - this.reach) * Math.min(1, dt * 12);
    cone.position.copy(from); cone.quaternion.setFromUnitVectors(Z, b); cone.scale.setScalar(this.reach);
    lens.position.copy(from);
    const glare = Math.max(0, b.dot(tmp.copy(g.view.cam.position).sub(from).normalize()));
    lens.material.color.setRGB(1, 0.94, 0.82).multiplyScalar(0.6 + 30 * glare ** 24);
    pool.pos.copy(from).addScaledVector(b, Math.max(0.3, this.reach - 0.7));
    if (!h) return;
    h.position.copy(from);
    h.target.position.copy(from).add(b); h.target.updateMatrixWorld();
    h.angle = HALF; h.penumbra = 0.6; h.color.set(0xfff0d8); h.intensity = 60 * this.dim;
  }

  /** Something, over there. The torch goes to it, and then they do. */
  *wonder(at) {
    this.busy = true;
    this.halt();
    this.stare = at.setY(this.pos.y + 1);
    this.turn(at);
    this.play('startle', { once: true });
    if (!this.asked) { this.asked = true; if (this.as === 'UNIT 07') this.says('u07_hear'); }
    yield 1.4;
    yield this.go(at, { speed: 1.2, near: 1.2 });
    this.stare = null;
    this.play('look');
    yield 3.2;
    this.busy = false;
    yield* this.patrol();
  }

  /** Kindly. That is the worst of it. They go to where they last saw or heard you: get behind something, and be quiet. */
  *found() {
    this.sure = this.busy = true;
    const { g } = this, { player: p } = g, last = p.pos.clone(), eye = this.stare = p.eye.clone(), chase = () => this.go(last, { speed: 3.1, near: 0.3, clip: 'run' });
    this.halt(); this.turn(last);
    this.says('u_there');
    yield 0.9;
    for (let lost = 0, there = chase(); lost < 3;) {
      yield;
      if (flat(this.pos, p.pos) < 1.05) { g.level.caught?.(this); return; }
      if ((this.L.sees(this.headAt, p.eye) && !p.hidden) || this.hears(0.6) >= 1) { lost = 0; last.copy(p.pos); eye.copy(p.eye); if (there()) there = chase(); }
      else if ((lost += g.dt) && there() && this.clip === 'run') this.play('look');
    }
    this.halt();
    this.stare = null;
    this.play('look');
    yield 1.5;
    if (!this.hurt) this.says('u_lost');
    yield 2.5;
    this.notice = 0;
    this.sure = this.busy = false;
    yield* this.patrol();
  }

  /** The torch goes its own way over the floor, and ends up shining back at the two of you, or at a point. */
  drop(to) {
    const { yaw: y, L, g } = this, at = new THREE.Vector3(this.pos.x + Math.sin(y - 0.5) * 0.8, 0.05, this.pos.z + Math.cos(y - 0.5) * 0.8), end = to ? y - 0.4 + wrap(Math.atan2(to.x - at.x, to.z - at.z) - y + 0.4) : y - 2.5;
    const f = this.fallen = { at, yaw: y - 0.4, up: to ? 0.24 : 0.05, o: L.prop('torch', at.x, at.z, { live: true, solid: false }).obj };
    g.audio.play('torch_drop', { at, vol: 0.9 });
    g.run(function* () { for (let t = 0; t < 1; t = Math.min(1, t + g.dt / 2.6)) { f.yaw = y - 0.4 + (end - y + 0.4) * (1 - (1 - t) ** 3); f.o.rotation.y = f.yaw; yield; } }, L);
  }
  /** They will not get up. still: they have been lying there for a while. */
  lie(still) {
    this.down = this.dead = true; this.notice = 0;
    this.mind?.stop(); this.halt();
    this.play('dead', { once: true, at: still ? 1 : 0, fade: still ? 0 : 0.3 });
    if (!this.fallen) this.drop();
  }

  /** Whatever you hit them with, they have seen you. */
  struck() { if (!this.down) { this.play('startle', { once: true }); this.notice = 2; } }

  /** Is the player close behind, unseen? */
  open() {
    const { player: p } = this.g, d = flat(this.pos, p.pos);
    return !this.down && !this.held && d < 1.45 && this.notice < 0.8 && Math.abs(wrap(Math.atan2(p.pos.x - this.pos.x, p.pos.z - this.pos.z) - this.yaw)) > 1.9;
  }

  dispose() { super.dispose(); this.cone.removeFromParent(); this.lens.removeFromParent(); this.pool.on = false; }
}
