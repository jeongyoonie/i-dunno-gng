import * as THREE from 'three';
import { hands } from './models.js';
import { U } from './render.js';

const EYE = 1.62, LOW = 0.92, R = 0.25;
const SPEED = { crouch: 1.05, walk: 2.05, run: 3.95 }, STRIDE = { crouch: 0.62, walk: 0.74, run: 1.05 }, CARRY = { crouch: 1.5, walk: 5, run: 12 };
const lerp = (a, b, t) => a + (b - a) * t, ease = (r, dt) => 1 - Math.exp(-r * dt), clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a)), tmp = new THREE.Vector3(), Z = new THREE.Vector3(0, 0, 1);
const ELBOW = new THREE.Vector3(0.3, -0.44, -0.02), SWING = [[0, 0, 0, 0, 0, 0, 0], [0.3, 0.42, -0.1, -0.25, 0.02, 0.05, -0.12], [0.45, -0.34, 0.42, 0.1, -0.05, 0.16, -0.2], [0.58, -0.42, 0.46, 0.12, -0.05, 0.12, -0.18], [1, 0, 0, 0, 0, 0, 0]];

export class Player {
  constructor(g) {
    this.g = g;
    this.pos = new THREE.Vector3(); this.vel = new THREE.Vector3(); this.eye = new THREE.Vector3();
    this.hands = hands();
    this.rig = new THREE.Group();
    this.rig.add(this.hands.hand_phone, this.hands.hand_hammer, this.hands.hands_cord);
    g.view.cam.add(this.rig);
    this.glow = new THREE.PointLight(0xa8c4e0, 0.03, 1.4, 2);      // the screen, on your chin and on the walls when you are close
    this.glow.position.set(-0.15, -0.05, -0.15);
    g.view.cam.add(this.glow);
    this.reset();
  }

  reset() {
    Object.assign(this, {
      yaw: 0, pitch: 0, height: EYE, crouch: false, stamina: 1, health: 1, light: false, hasPhone: true, hammer: false, cord: false, swing: 0, frozen: false, look: true,
      hidden: null, breath: 1, holding: false, covered: 0, loud: 0, walked: 0, bob: 0, foot: 0, tired: 0, echo: 0, moving: false, still: 0, focus: null, speed: 1, strain: 0, pulling: false, kick: new THREE.Vector3(), lean: 0, shake: 0, aim: null, grip: null, stoop: null, turned: 0, lastYaw: 0,
    });
    this.vel.set(0, 0, 0);
  }

  put(x, y, z, yaw = 0, pitch = 0) { this.pos.set(x, y, z); this.yaw = this.lastYaw = yaw; this.pitch = pitch; this.vel.set(0, 0, 0); this.height = this.crouch ? LOW : EYE; }

  /** You made a sound that carries this many metres. Actors read loud every tick. */
  noise(m) { this.loud = Math.max(this.loud, m); }

  /** The way you face, flat. */
  dir(out = new THREE.Vector3()) { return out.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw)); }

  hurt(amount, from) {
    const { g } = this;
    if (g.over) return;
    this.health -= amount;
    this.shake = 1;
    g.view.fx.glitch = 0.8;
    g.audio.any('hurt', 2, { bus: 'head', vol: 0.8 });
    if (from) { const a = Math.atan2(from.x - this.pos.x, from.z - this.pos.z); this.lean = Math.sin(a - this.yaw) * 0.35; }
    if (this.health <= 0) g.die();
  }

  hideIn(h) {
    const { g } = this;
    h.used++;
    this.hidden = h; this.wasLight = this.light; this.light = false;
    this.hideFrom = { eye: this.eye.clone(), yaw: this.yaw, pitch: this.pitch, t: 0 };
    this.yaw = this.hideFrom.yaw = wrap(this.yaw - h.yaw) + h.yaw;
    g.audio.play(h.sound ?? 'cloth', { at: h.at, vol: 0.7 });
    if (h.tight !== false) { g.audio.space('wardrobe'); g.audio.muffle(5200); }
    this.noise(4);
    h.enter?.();
  }

  leaveHide() {
    const { g, hidden: h } = this;
    if (!h || h.stay?.()) return;
    this.hidden = null;
    const out = h.out ?? [h.at.x + Math.sin(h.yaw) * -0.55, h.at.z + Math.cos(h.yaw) * -0.55];
    this.pos.x = out[0]; this.pos.z = out[1];
    g.audio.play(h.soundOut ?? h.sound ?? 'cloth', { at: h.at, vol: 0.7 });
    if (h.tight !== false) { g.audio.space(g.level.space ?? 'flat'); g.audio.muffle(20000); }
    this.noise(4);
    h.leave?.();
  }

  update(dt) {
    const { g } = this, { input: I, level: L } = g, live = !this.frozen && !g.over;
    // ── looking ──
    if (this.look && !g.over) {
      const s = 0.0021 * g.settings.sens;
      this.yaw -= I.dx * s;
      this.pitch = clamp(this.pitch - I.dy * s * (g.settings.invert ? -1 : 1), -1.45, 1.4);
    }
    // "times you looked behind you"
    this.turned = this.turned * Math.exp(-1.6 * dt) + wrap(this.yaw - this.lastYaw);
    this.lastYaw = this.yaw;
    if (Math.abs(this.turned) > 2.3) { this.turned = 0; g.stats.turns++; if (L?.actors.some(a => a.obj?.visible && a.pos && !a.dead && a.pos.distanceTo(this.pos) < 7 && this.dir(tmp).dot(a.pos.clone().sub(this.pos).normalize()) > 0.6)) g.stats.turnsSomebody++; }

    // ── breath ──
    const can = live && I.held('breath') && this.breath > 0 && this.tired <= 0;
    if (can && !this.holding) { this.holding = true; g.audio.play('breath_in', { bus: 'head', vol: 0.5 }); }
    if (!can && this.holding) { this.holding = false; if (this.breath < 0.35) { this.noise(3.5); g.audio.play('breath_out', { bus: 'head', vol: 0.9 }); } else g.audio.play('breath_out', { bus: 'head', vol: 0.35 }); }
    this.breath = clamp(this.breath + (this.holding ? -dt / 13 : dt / 5), 0, 1);
    if (this.breath <= 0) this.tired = 2.5;
    this.tired = Math.max(0, this.tired - dt);

    // ── the hand over the phone ──
    const cover = live && this.hasPhone && I.held('cover');
    this.covered = lerp(this.covered, cover ? 1 : 0, ease(12, dt));
    if (live && this.hasPhone && I.hit('light') && !g.noLight) { this.light = !this.light; g.audio.play('light_click', { bus: 'head', vol: 0.5 }); g.stats.light = true; }

    const hid = this.hidden;            // the E that gets you out must not put you back in
    if (hid) this.inHiding(dt); else this.onFoot(dt, live);
    this.view(dt);
    this.torch(dt);
    if (live && !hid) this.reach(); else this.focus = null;
    if (live && !this.hidden) this.fight(dt);
    this.health = Math.min(this.health < 0.5 ? 0.5 : this.health, this.health + (this.health < 0.5 ? dt * 0.03 : 0));
    if (g.opTalking && this.covered < 0.5 && this.hasPhone) this.noise(7);
  }

  inHiding(dt) {
    const h = this.hidden, f = this.hideFrom;
    f.t = Math.min(1, f.t + dt * 1.8);
    const k = f.t * f.t * (3 - 2 * f.t);
    this.eye.lerpVectors(f.eye, h.eye, k);
    if (f.t < 1) { this.yaw = f.yaw + wrap(h.yaw - f.yaw) * k; this.pitch = lerp(f.pitch, h.pitch ?? 0, k); } else {
      this.yaw = h.yaw + clamp(wrap(this.yaw - h.yaw), -(h.range ?? 0.8), h.range ?? 0.8);
      this.pitch = clamp(this.pitch, -0.6, 0.5);
    }
    this.moving = false; this.still += dt;
    if (f.t >= 1 && !this.frozen && this.g.input.hit('use') && !this.g.asking) this.leaveHide();
  }

  onFoot(dt, live) {
    const { g, pos: p, vel: v } = this, { input: I, level: L } = g;
    const [ax, ay] = live ? I.axis() : [0, 0], want = Math.hypot(ax, ay) > 0.1;
    if (live) this.crouch = I.held('crouch') || (this.crouch && L.ray({ x: p.x, y: p.y + 0.9, z: p.z }, { x: p.x, y: p.y + 1.7, z: p.z }) < 1);
    const run = want && ay > 0.2 && !this.crouch && I.held('run') && this.stamina > 0.02 && !g.noRun, mode = this.crouch ? 'crouch' : run ? 'run' : 'walk';
    this.stamina = clamp(this.stamina + (run ? -dt / 7 : dt / (want ? 9 : 5)), 0, 1);
    const sp = SPEED[mode] * this.speed * (this.health < 0.5 ? 0.88 : 1) * (ay < 0 ? 0.75 : 1), s = Math.sin(this.yaw), c = Math.cos(this.yaw);
    const tx = (ax * c - ay * s) * sp, tz = (-ax * s - ay * c) * sp, k = ease(want ? 9 : 12, dt);
    v.x = lerp(v.x, tx, k); v.z = lerp(v.z, tz, k);
    const ox = p.x, oz = p.z;
    p.x += v.x * dt; p.z += v.z * dt;
    L.push(p, R, this.crouch ? 1 : 1.65);
    const fl = L.groundAt(p.x, p.z, p.y);
    if (fl) { p.y = fl.y > p.y ? lerp(p.y, fl.y, ease(18, dt)) : Math.max(fl.y, p.y - dt * 5); this.surf = fl.surf; } else { p.x = ox; p.z = oz; }
    const went = Math.hypot(p.x - ox, p.z - oz);
    const was = this.moving;
    this.moving = went > dt * 0.3;
    this.still = this.moving ? 0 : this.still + dt;
    if (this.moving) {
      this.walked += went; this.foot += went; this.bob += went / STRIDE[mode] * Math.PI;
      if (this.foot > STRIDE[mode]) { this.foot = 0; this.step(mode); }
      this.noise(CARRY[mode] * (this.surf === 'carpet' ? 0.6 : 1) * (this.holding ? 0.5 : 1));
    } else if (was && this.echo) this.after();
    this.mode = mode;
    this.eye.set(p.x, p.y + (this.height = lerp(this.height, this.stoop ?? (this.crouch ? LOW : EYE), ease(9, dt))), p.z);
  }

  step(mode, at, vol = 1) {
    const loud = { crouch: 0.12, walk: 0.3, run: 0.62 }[mode] * vol;
    this.g.audio.any('step_' + (this.surf ?? 'concrete'), 4, at ? { at, vol: loud * 2.6 } : { vol: loud, pan: (this.lr = -(this.lr ?? 1)) * 0.12, bus: 'sfx' });
    if (mode === 'run' && Math.random() < 0.4) this.g.audio.play('cloth', { vol: 0.12, bus: 'head' });
  }

  // You stop. The footsteps behind you take `echo` more.
  after() {
    const d = this.dir(), at = this.pos.clone().addScaledVector(d, -2.6).setY(this.pos.y + 0.1), n = this.echo, me = this;
    this.g.run(function* () { for (let i = 0; i < n; i++) { yield 0.34 + i * 0.12; if (me.moving) return; me.step('walk', at, 0.9 - i * 0.15); at.addScaledVector(d, 0.35); } });
  }

  view(dt) {
    const { g } = this, cam = g.view.cam, t = g.time, b = g.settings.bob, tired = 1 - this.stamina;
    this.lean = lerp(this.lean, 0, ease(4, dt)); this.shake = lerp(this.shake, 0, ease(5, dt));
    const amp = this.moving && !this.hidden ? { crouch: 0.012, walk: 0.02, run: 0.045 }[this.mode] * b : 0;
    this.amp = lerp(this.amp ?? 0, amp, ease(7, dt));
    const still = this.holding ? 0.15 : 1, br = Math.sin(t * (1.5 + tired * 2.4)) * (0.004 + tired * 0.012) * still;
    cam.position.copy(this.eye);
    cam.position.y += Math.abs(Math.sin(this.bob)) * this.amp * 1.4 - this.amp * 0.7 + br;
    const side = Math.cos(this.bob) * this.amp * 0.7;
    cam.position.x += Math.cos(this.yaw) * side; cam.position.z -= Math.sin(this.yaw) * side;
    const j = this.shake + g.quake, n = (f, o) => (Math.sin(t * f + o) + Math.sin(t * f * 1.7 + o * 2)) * 0.5;
    cam.rotation.set(this.pitch + br * 0.5 + n(31, 1) * j * 0.03 + n(0.7, 3) * 0.004 * still, this.yaw + n(27, 2) * j * 0.03 + n(0.6, 5) * 0.004 * still, this.lean + side * 0.35 + n(23, 4) * j * 0.02, 'YXZ');
    // the camera is somewhere else: {at, yaw, pitch, roll}
    const sh = g.shot;
    this.rig.visible = !sh;
    if (sh) { cam.position.copy(sh.at); cam.rotation.set((sh.pitch ?? 0) + n(0.7, 3) * 0.003, (sh.yaw ?? 0) + n(0.6, 5) * 0.003, sh.roll ?? 0, 'YXZ'); }
    // somebody has hold of your head
    if (this.aim) {
      const d = tmp.copy(this.aim.at).sub(cam.position), y = Math.atan2(-d.x, -d.z), x = Math.atan2(d.y, Math.hypot(d.x, d.z)), k = ease(this.aim.speed ?? 6, dt);
      this.yaw += wrap(y - this.yaw) * k; this.pitch += (x - this.pitch) * k;
    }
    cam.updateMatrixWorld();

    // hands
    const h = this.hands, sx = clamp(-g.input.dx * 0.0006, -0.03, 0.03), sy = clamp(g.input.dy * 0.0006, -0.03, 0.03);
    this.sway = this.sway ?? new THREE.Vector2();
    this.sway.lerp(tmp.set(sx, sy, 0), ease(8, dt));
    const bx = Math.cos(this.bob) * this.amp * 0.35 + this.sway.x, by = -Math.abs(Math.sin(this.bob)) * this.amp * 0.5 + this.sway.y - br * 0.6, C = this.covered, tremble = (1 - this.health) * 0.004 + g.fear * 0.0035;
    const tr = f => (Math.sin(t * f) + Math.sin(t * f * 1.37)) * tremble;
    h.hand_phone.visible = this.hasPhone && !this.cord; h.hand_hammer.visible = this.hammer && !this.cord && !this.hidden; h.hands_cord.visible = !!this.cord;
    h.hand_phone.position.set(bx + tr(17) + C * 0.1, by + tr(21) - C * 0.05, C * 0.13);
    h.hand_phone.rotation.set(-C * 1.25 + tr(13), C * 0.5, C * 0.25);
    h.hand_hammer.position.set(-bx, by + tr(19), 0);
    h.hand_hammer.rotation.set(0, 0, 0);
    if (this.swing > 0) this.strike(h.hand_hammer, 1 - this.swing);
    this.strain = lerp(this.strain, this.cord && (this.pulling || this.press > 0) ? 1 : 0, ease(8, dt));
    const pull = this.strain;
    h.hands_cord.position.set(bx + tr(29) + Math.sin(t * 47) * 0.0015 * pull, by + tr(31) + Math.sin(t * 61) * 0.0015 * pull, 0);
    h.hands_cord.traverse(m => { if (m.morphTargetInfluences) m.morphTargetInfluences[0] = pull; });
    this.glow.intensity = this.hasPhone && !g.phone.dead ? 0.035 * (1 - C * 0.8) : 0;
  }

  // From the elbow: up beside the ear, down through the middle of the picture, and back. q 0..1
  strike(o, q) {
    let i = 1;
    while (SWING[i][0] < q) i++;
    const a = SWING[i - 1], b = SWING[i], u = (q - a[0]) / (b[0] - a[0]), k = i === 2 ? u * u : u * u * (3 - 2 * u), v = j => lerp(a[j], b[j], k);
    o.rotation.set(v(1), v(2), v(3), 'YXZ');
    o.position.add(ELBOW).sub(tmp.copy(ELBOW).applyEuler(o.rotation)).add(tmp.set(v(4), v(5), v(6)));
  }

  torch(dt) {
    const { g } = this, cam = g.view.cam, fl = g.view.fl;
    // the light trails the eye a little, and hangs off the left hand so that everything throws a shadow you can see
    const off = tmp.set(-0.17, -0.13, -0.1).applyQuaternion(cam.quaternion);
    fl.position.copy(cam.position).add(off);
    this.beam ??= new THREE.Vector3(0, 0, -1);
    const want = cam.getWorldDirection(new THREE.Vector3());
    if (this.beam.dot(want) < 0) this.beam.copy(want);
    this.beam.lerp(want, ease(14, dt)).normalize();
    fl.target.position.copy(fl.position).addScaledVector(this.beam, 5).addScaledVector(off, 0.5);
    fl.target.updateMatrixWorld();
    const near = Math.min(6, g.level.ray(cam.position, tmp.copy(cam.position).addScaledVector(want, 6), s => !s.clear));
    this.near = lerp(this.near ?? 3, near, ease(6, dt));                 // an eye, or a cheap lens, stopping down
    const on = this.light && this.hasPhone && !g.phone.dead && !(g.shot && g.shot.dark), k = on ? (1 - this.covered) * g.lightHealth * clamp(0.06 + this.near * this.near * 0.1, 0.13, 1) : 0;
    fl.intensity = 52 * k;
    U.flPos.value.copy(fl.position); U.flDir.value.copy(this.beam); U.flCos.value = Math.cos(fl.angle); U.flOn.value = k;
  }

  /** Is the beam on this point? 0..1 */
  lit(p) {
    if (U.flOn.value < 0.1) return 0;
    const d = tmp.copy(p).sub(U.flPos.value), l = d.length();
    return l < 14 && d.dot(U.flDir.value) / l > U.flCos.value + 0.05 && this.g.level.sees(U.flPos.value, p) ? 1 - l / 20 : 0;
  }

  reach() {
    const { g } = this, cam = g.view.cam, dir = cam.getWorldDirection(new THREE.Vector3());
    let best = null, score = 0.0;
    if (!this.hidden && !g.asking) for (const u of g.level.usables) {
      if (!u.on || (u.when && !u.when())) continue;
      const d = tmp.copy(u.at).sub(cam.position), l = d.length();
      if (l > u.dist + 0.35 || Math.abs(u.at.y - this.pos.y) > 2.6) continue;
      const a = d.dot(dir) / l, need = Math.cos(Math.atan2(u.r, l) + 0.1);
      if (a < need) continue;
      const s = (u.first ?? 0) + a + (1 - l / 4) * 0.1;
      if (s > score && g.level.ray(cam.position, u.at, q => q.wall && !q.door) > l - 0.3) { score = s; best = u; }
    }
    if (best !== this.focus) { this.focus = best; this.press = 0; }
    if (!best) return;
    const on = how => g.input[how]('use') || (best.swing && g.input[how]('swing'));       // swing: the mouse button does it too
    if (best.hold) {
      this.press = on('held') ? this.press + g.dt : Math.max(0, this.press - g.dt * 2);
      if (this.press >= best.hold) { this.press = 0; this.fire(best); }
    } else if (on('hit')) this.fire(best);
  }

  fire(u) {
    if (u.sound) this.g.audio.play(u.sound, { at: u.at, vol: 0.7 });
    if (u.once) u.on = false;
    const r = u.act?.();
    if (r?.next) this.g.run(r);
  }

  fight(dt) {
    const { g } = this;
    if (this.cord || !this.hammer) return;
    if (this.swing > 0) {
      const was = this.swing;
      this.swing = Math.max(0, this.swing - dt / 0.62);
      if (was > 0.55 && this.swing <= 0.55) this.land();
    } else if (g.input.hit('swing') && this.stamina > 0.12 && !g.asking) {
      this.swing = 1;
      this.stamina -= 0.2;
      g.audio.any('swing', 2, { bus: 'head', vol: 0.5 });
    }
  }

  land() {
    const { g } = this, d = this.dir();
    let hit = null, best = 1.75;
    for (const a of g.level.actors) {
      if (!a.struck || a.dead) continue;
      const to = tmp.copy(a.pos).sub(this.pos).setY(0), l = to.length();
      if (l < best && (l < 0.5 || to.dot(d) / l > 0.6)) { best = l; hit = a; }
    }
    this.shake = 0.35;
    if (hit) { if (!hit.hard) g.audio.any('hit_flesh', 2, { at: hit.pos.clone().setY(this.pos.y + 1.2), vol: 1 }); this.noise(8); hit.struck(this); return; }
    const c = g.view.cam, w = g.level.ray(c.position, tmp.copy(c.position).addScaledVector(c.getWorldDirection(new THREE.Vector3()), 1.4));
    if (w < 1.4) { g.audio.play('hit_wall', { vol: 0.7 }); this.noise(10); }
  }
}
