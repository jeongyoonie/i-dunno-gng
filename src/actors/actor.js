import * as THREE from 'three';
import { char } from '../engine/models.js';
import { YAW } from '../engine/world.js';

export const rand = (a, b) => a + Math.random() * (b - a);
export const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
export const flat = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
const tmp = new THREE.Vector3();

/** Does the straight line p→q go through this doorway? */
function through(d, p, q) {
  const [a, b] = d.face === 'n' || d.face === 's' ? ['z', 'x'] : ['x', 'z'], s = p[a] - d[a], t = q[a] - d[a];
  return s * t < 0 && Math.abs(p[b] + (q[b] - p[b]) * s / (s - t) - d[b]) < d.w / 2 + 0.2;
}

/** Anybody who is not you. Put on the level with L; removed with it. */
export class Actor {
  /** fps: step the body like a tape with frames missing. */
  constructor(L, name, { x = 0, y = 0, z = 0, yaw = 0, face, fps = 0, clip = 'idle' } = {}) {
    const c = char(name);
    Object.assign(this, { L, g: L.g, name, c, obj: c.obj, pos: new THREE.Vector3(x, y, z), yaw: face ? YAW[face] : yaw, fps, route: null, acts: {}, dead: false, stride: 0.8, walked: 0, late: 0, turnRate: 4.5 });
    this.toYaw = this.yaw;
    this.mixer = new THREE.AnimationMixer(c.obj);
    this.head = c.bone('head');
    this.headAt = new THREE.Vector3(x, y + 1.6, z);
    L.group.add(c.obj);
    L.actors.push(this);
    this.play(clip, { fade: 0, at: Math.random() });
    this.show();
  }

  // ── Body ───────────────────────────────────────────────────────────────────
  /** Cross-fade to a clip. once: hold its last frame. Returns a condition: the clip has finished. */
  play(name, { once = false, fade = 0.25, rate = 1, at = 0 } = {}) {
    const clip = this.c.clips[name];
    if (this.clip === name && !once) { this.act?.setEffectiveTimeScale(rate); return () => true; }
    const was = this.act;
    this.clip = name;
    if (!clip) { const t = this.g.time + 1.2; return () => this.g.time > t; }
    const a = this.act = this.acts[name] ??= this.mixer.clipAction(clip);
    a.reset().setLoop(once ? THREE.LoopOnce : THREE.LoopRepeat, Infinity).setEffectiveWeight(1).setEffectiveTimeScale(rate);
    a.clampWhenFinished = true;
    a.time = at * clip.duration;
    a.play();
    if (was && was !== a) { if (fade) a.crossFadeFrom(was, fade, false); else was.stop(); }
    const end = this.g.time + (clip.duration * (1 - at)) / rate;
    return () => this.g.time >= end;
  }

  /** Turn on the spot. Returns a condition. */
  turn(to) { this.toYaw = typeof to === 'number' ? to : typeof to === 'string' ? YAW[to] : Math.atan2(to.x - this.pos.x, to.z - this.pos.z); return () => Math.abs(wrap(this.toYaw - this.yaw)) < 0.08; }

  /** Walk to {x, z}. target may move. Returns a condition: arrived, or no way there. */
  go(target, { speed = 1, near = 0.15, clip = 'walk', rate = 1, ok, straight = false } = {}) {
    const c = this.c.clips[clip], pace = c?.userData?.speed;          // how fast the clip itself walks: move() keeps to it, so the feet hold the floor
    const r = this.route = { target, speed, near, ok, straight, clip, pace, pts: null, at: -1, done: false };
    if (pace) this.stride = c.duration * pace / 2;
    if (clip) this.play(clip, { rate: pace ? speed / pace : rate });
    return () => r.done;
  }
  halt() { if (this.route) this.route.done = true; this.route = null; }

  /** The next thing it does, instead of the last. A generator method of this actor. */
  think(gen) { this.mind?.stop(); this.mind = this.g.run(gen, this.L); }

  sound(name, o = {}) { return this.g.audio.play(name, { at: this.mouth ?? this.headAt, ...o }); }
  says(id, o = {}) { return this.g.say(id, { at: this.headAt, ...o }); }

  move(dt) {
    const r = this.route;
    if (!r) return;
    const { pos: p } = this, t = r.target;
    if (flat(p, t) <= r.near) { r.done = true; this.route = null; return; }
    if (r.straight) r.pts = [t];
    else if (!r.pts || (this.g.time - r.at > 0.6 && (r.tx === undefined || Math.hypot(t.x - r.tx, t.z - r.tz) > 0.5))) {
      r.pts = this.L.path(p, t, r.ok ?? (this.L.doors.some(d => d.shut) ? (x, z) => !this.L.doors.some(d => d.shut && Math.hypot(d.x - x, d.z - z) < 0.5) : undefined));
      r.at = this.g.time; r.tx = t.x; r.tz = t.z;
      if (!r.pts) { r.done = r.lost = true; this.route = null; return; }
    }
    let [q] = r.pts;
    while (r.pts.length > 1 && flat(p, q) < 0.2) { r.pts.shift(); [q] = r.pts; }
    const dx = q.x - p.x, dz = q.z - p.z, l = Math.hypot(dx, dz);
    if (l < 0.05) { r.done = true; this.route = null; return; }
    for (const d of this.L.doors) if (d.solid.on && Math.abs(d.y - p.y) < 1 && Math.hypot(d.x - p.x, d.z - p.z) < 1 && through(d, p, q)) { this.door?.(d); if (d.want < 1) d.set(1); if (d.solid.on) return; }
    this.toYaw = Math.atan2(dx, dz);
    const off = Math.abs(wrap(this.toYaw - this.yaw)), k = Math.min(l, r.speed * dt * Math.max(0.12, 1 - off / 1.6));
    p.x += dx / l * k; p.z += dz / l * k;
    if (r.pace && this.clip === r.clip) this.act.setEffectiveTimeScale(k / dt / r.pace);
    const f = this.L.groundAt(p.x, p.z, p.y);
    if (f) p.y += (f.y - p.y) * Math.min(1, dt * 12);
    this.walked += k;
    if (this.walked > this.stride) { this.walked = 0; this.step?.(f?.surf); }
  }

  update(dt) {
    this.move(dt);
    const w = wrap(this.toYaw - this.yaw);
    this.yaw += Math.sign(w) * Math.min(Math.abs(w), this.turnRate * dt);
    if (this.fps) {                             // hold the pose, then jump
      if ((this.late += dt) < 1 / this.fps) return;
      dt = this.late; this.late = 0;
    }
    this.mixer.update(dt);
    this.pose?.(dt);
    this.show();
  }

  show() {
    this.obj.position.copy(this.pos);
    this.obj.rotation.y = this.yaw;
    if (this.head) { this.obj.updateMatrixWorld(true); this.head.getWorldPosition(this.headAt); } else this.headAt.copy(this.pos).setY(this.pos.y + 1.6);
  }

  /** Bend the head towards a point, after the clip has had its say. k 0..1 */
  gaze(at, k = 1, max = 1.2) {
    if (!this.head || k <= 0) return;
    const { base, bent } = this.neck ??= { base: new THREE.Quaternion(), bent: new THREE.Quaternion() };
    if (this.head.quaternion.equals(bent)) this.head.quaternion.copy(base);       // a clip that does not move the head leaves it as this did last frame: take that back, or it adds up
    base.copy(this.head.quaternion);
    const d = tmp.copy(at).sub(this.headAt), yaw = wrap(Math.atan2(d.x, d.z) - this.yaw), pitch = Math.atan2(d.y, Math.hypot(d.x, d.z));
    this.look = (this.look ?? 0) + (Math.max(-max, Math.min(max, yaw)) * k - (this.look ?? 0)) * 0.35;
    const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(-pitch * k * 0.6, this.look, 0, 'YXZ'));
    const pq = this.head.parent.getWorldQuaternion(new THREE.Quaternion()), body = this.obj.getWorldQuaternion(new THREE.Quaternion());
    // turn in the body's frame: head_world = body·q·body⁻¹ · head_world
    const w = body.clone().multiply(q).multiply(body.clone().invert()).multiply(this.head.getWorldQuaternion(new THREE.Quaternion()));
    bent.copy(this.head.quaternion.copy(pq.invert().multiply(w)));
  }

  /** How well this actor hears you right now: carried distance over real distance. ≥1 is heard. */
  hears(sharp = 1) {
    const { player: p } = this.g, d = this.pos.distanceTo(p.pos);
    if (!p.loud || Math.abs(p.pos.y - this.pos.y) > 2.2) return 0;
    const w = this.L.wallsBetween(this.headAt, p.eye);
    return p.loud * sharp * (w === 0 ? 1 : w === 1 ? 0.6 : 0.35) / Math.max(0.4, d);
  }

  remove() { this.mind?.stop(); this.dispose(); this.obj.removeFromParent(); const i = this.L.actors.indexOf(this); if (i >= 0) this.L.actors.splice(i, 1); if (this.solid) this.solid.on = false; }
  dispose() { this.mixer.stopAllAction(); this.loops?.forEach(s => s.stop(0.2)); }
}
