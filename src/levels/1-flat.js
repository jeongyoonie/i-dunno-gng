import * as THREE from 'three';
import { Level } from '../engine/world.js';
import { Officer } from '../actors/officer.js';
import { Neighbour } from '../actors/neighbour.js';
import { char } from '../engine/models.js';
import { corridor9, flat94, DOOR94 } from './nightjar.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

export const flat = {
  card: '“Which service?”', clock: '03:06', build,
};

function build(g, cp) {
  const L = new Level(g), { audio: a, player: p, view: v, ui } = g;
  const nine = corridor9(L), f = flat94(L), beyond = V(DOOR94.x, 1.5, -0.55);       // beyond: just the other side of the front door
  let chained = false, looks = 0, want = 0;
  L.space = 'flat';
  v.scene.fog.density = 0.03;
  f.front.locked = 'never';
  const pram = L.prop('pushchair', 1.05, -19.2, { face: 's', live: true });
  const moon = L.light({ x: 4.05, y: 2.2, z: 5.75, color: 0xffa050, i: 0.6, d: 5, air: 0 });       // the street, over the top of the curtains
  L.light({ x: -4.1, y: 2.2, z: 1.3, color: 0xffa050, i: 0.55, d: 5, air: 0 });

  // ── Things to do ──
  const chain = L.use({ at: [1, 1.15, 0.08], r: 0.24, label: 'Put the chain on', hold: 1.3, when: () => want >= 1 && !chained, act: () => { chained = true; a.play('chain_on', { at: V(0.95, 1.2, 0), vol: 0.8 }); hang(true); g.did(); } });
  const hang = on => { if (f.front.parts.chain) f.front.parts.chain.visible = on; };
  hang(false);
  const hole = L.use({ at: [DOOR94.x, 1.5, 0.02], r: 0.17, first: 1, label: 'Look through the spyhole', when: () => want >= 2 && looks < want - 1, act: () => look(looks++) });

  // The ear. It is there before you know what it is.
  const ear = char('ear').obj;
  ear.position.set(DOOR94.x, 1.5, -0.34);
  ear.visible = false;
  L.group.add(ear);

  function* look(n) {
    p.frozen = true; p.look = false;
    a.play('cloth', { bus: 'head', vol: 0.3 });
    yield g.tween(v.fx, 'fade', 1, 0.16);
    g.shot = { at: V(DOOR94.x, 1.5, -0.17), yaw: 0, dark: true };
    v.fx.fov = 124; v.fx.lens = 1; v.fx.expo = 1.5;
    a.muffle(2600);
    if (n === 2) { ear.visible = true; nine.lights[0].on = true; nine.lights[0].kind = 'dying'; a.fadeBus('amb', 0, 0.6); }
    yield g.tween(v.fx, 'fade', 0, 0.2);
    if (n === 0) { yield 2.6; yield* g.ask(['Nothing. Just the corridor.', "There's a pushchair, right down the end."]); }
    if (n === 1) { yield 2.2; yield* g.ask(["The light's gone, down the end.", "It's closer. The pushchair. It's closer."]); }
    if (n === 2) {
      yield 2.6;
      a.play('of_coat', { at: beyond, vol: 0.4 });
      const y = ear.position.y;
      yield () => { ear.position.y += (y + 0.012 - ear.position.y) * 0.05; ear.position.z += (-0.292 - ear.position.z) * 0.05; ear.rotation.z += (0.09 - ear.rotation.z) * 0.05; return ear.rotation.z > 0.08; };
      yield 1.7;
    }
    yield g.tween(v.fx, 'fade', 1, n === 2 ? 0.08 : 0.2);
    g.shot = null;
    v.fx.fov = 62; v.fx.lens = 0; v.fx.expo = 1;
    ear.visible = false;
    a.muffle(20000);
    p.put(DOOR94.x, 0, 0.5, 0, 0);
    yield g.tween(v.fx, 'fade', 0, 0.25);
    p.frozen = false; p.look = true;
    if (n === 0) { nine.lights[3].on = nine.lights[2].on = false; pram.obj.position.set(0.95, 0, -10.4); pram.obj.rotation.y = 0.25; }
    if (n === 1) { pram.obj.position.set(1.12, 0, -3.1); pram.obj.rotation.y = 0.5; }
    looked = n + 1;
  }
  let looked = 0;

  // ── 1. It rings ──
  function* ringing() {
    v.fx.fade = 1; p.frozen = true; g.noBreath = true; g.input.enabled = false;
    p.put(0.6, 0, 4.4, 0.1, -0.2);
    yield 1.4;
    const t0 = g.time;
    for (let n = 0, said; said !== 'answer'; n++) {
      if (n) { g.stats.declined++; yield 3.2; }
      const r = a.play('ring_mobile', { bus: 'head', loop: true, vol: 0.55 });
      said = null;
      ui.ring(n < 2, s => { said = s; });
      yield () => said;
      r.stop(0.02); ui.screen(null);
      a.play('key_beep', { bus: 'head', vol: 0.3 });
    }
    g.stats.answer = g.time - t0;
    a.play('pickup', { bus: 'phone', vol: 0.6 });
    a.play('line_noise', { bus: 'phone', loop: true, vol: 0.05 });
    yield 1.1;
    yield g.say('op_c_service');
    const which = yield* g.ask(["Police. Please. There's someone in the building.", "I didn't ring anyone. You rang me."]);
    yield 0.5;
    yield g.say(which ? 'op_1_notcalled' : 'op_1_police');
    yield 0.6;
    yield g.say('op_c_name');
    let done = false;
    ui.who(n => { g.name = n; done = true; g.input.lock(); });
    yield () => done;
    g.input.enabled = true;
    yield 0.4;
    yield g.say('op_c_alone');
    if ((yield* g.ask(['Yes.', 'Who is this?'])) === 1) { yield g.say('op_1_who'); yield 0.3; }
    yield g.say('op_1_address');
    yield g.say('op_1_someone');
    yield 0.3;
    yield g.say('op_c_exactly');
    yield* g.ask(['Yes.']);
    yield g.say('op_1_good');
    yield* waking();
  }

  // ── 2. The hall floor ──
  function* waking() {
    g.checkpoint('hall', cp === 'hall');
    g.noBreath = false;
    p.put(0.6, 0, 4.4, 0.1, -0.2);
    p.frozen = true;
    g.shot = { at: V(0.42, 0.13, 4.45), yaw: 0.35, pitch: 0.12, roll: -1.15, dark: true };
    g.bed('amb_flat', 0.55, 4);
    g.fade(0, 3.5);
    yield 2.8;
    a.play('cloth', { bus: 'head', vol: 0.5 });
    const s = g.shot, from = { ...s, at: s.at.clone() }, to = V(0.6, 1.62, 4.4);
    for (let t = 0; t < 1; t += g.dt / 2.4) { const k = t * t * (3 - 2 * t); s.at.lerpVectors(from.at, to, k); s.roll = from.roll * (1 - k); s.yaw = from.yaw + (0.1 - from.yaw) * k; s.pitch = from.pitch * (1 - k) - 0.3 * Math.sin(k * Math.PI); yield; }
    g.shot = null;
    p.put(0.6, 0, 4.4, 0.1, 0);
    p.frozen = false;
    g.run(g.stray(['pipe_1', 'pipe_2', 'above_steps', 'dog_far'], 16, 36));
    if (!p.light) { g.todo('light'); ui.note1(g.input.touch ? 'Light turns the light on' : 'F turns the light on'); yield g.say('op_1_light'); }
    yield* g.wait(() => p.light, ['op_1_light'], 9);
    g.did();
    yield 1;
    g.todo('chain'); want = 1;
    yield g.say('op_1_front');
    yield* g.wait(() => chained, ['op_1_front'], 22);
    yield 0.8;
    yield g.say('op_1_good');
    yield* spying();
  }

  // ── 3. The spyhole ──
  function* spying() {
    g.checkpoint('spyhole', cp === 'spyhole');
    want = 2; g.todo('spyhole');
    yield g.say('op_1_spyhole');
    yield* g.wait(() => looked === 1, ['op_1_spyhole'], 18);
    yield 0.7;
    yield g.say('op_1_again'); want = 3;
    a.play('light_pop', { at: V(0.6, 2.3, -19), vol: 0.8, ref: 4 });
    yield* g.wait(() => looked === 2, ['op_1_again'], 14);
    yield 0.9;
    // somebody walks the length of the corridor, and stops
    g.run(function* () {
      for (let z = -13; z < -0.8; z += 0.86) { a.any('of_step', 4, { at: V(0.6, 0, z), vol: 1, ref: 2.4 }); if (z > -4) nine.lights[1].on = false; yield 0.78; }
      a.play('of_coat', { at: beyond, vol: 0.7 });
      g.bed('amb_flat', 0.12, 2);
    }, L);
    yield 3.6;
    yield g.say('op_1_oncemore');
    yield 8.6;
    want = 4;
    yield* g.wait(() => looked === 3, ['op_1_oncemore'], 12);
    g.did();
    yield* onHold();
  }

  // ── 4. On hold ──
  function* onHold() {
    f.front.locked = 'never'; want = 9;
    g.fear = 0.6;
    yield 0.6;
    yield* g.ask(["He's just stood there. I think he's listening."]);
    yield 0.9;
    yield g.say('op_c_hold');
    const tune = a.play('mus_hold', { bus: 'phone', loop: true, vol: 1.15 });
    let under = 0;
    const loud = g.run(function* () { for (;;) { yield; p.noise(p.covered > 0.5 ? 0 : 12); under = p.covered > 0.5 ? under + g.dt : 0; } }, L);
    yield 1.4;
    ui.note1(g.input.touch ? 'Hold Cover to muffle the phone' : 'Hold Q to cover the phone');
    const h = f.front.parts.handle, t0 = g.time;
    a.play('handle_slow', { at: beyond, vol: 1 });
    g.run(function* () { for (let t = 0; t < 1; t += g.dt / 3.2) { if (h) h.rotation.z = -Math.sin(t * Math.PI) * 0.7; yield; } }, L);
    yield* g.wait(() => under > 2.4 || g.time > t0 + 10);
    tune.stop(0.05); loud.stop();
    yield 0.35;
    yield g.say('op_c_thanks');
    yield 1.6;
    g.hear('three knocks', 2);                     // a little before
    yield 0.7;
    a.play('knock_hard', { at: beyond, vol: 1.1, ref: 3 });
    yield 2.4;
    yield g.say('of_police', { at: beyond, vol: 1.1, lp: 1500 });
    yield 2;
    yield g.say('op_1_notours');
    yield 0.3;
    yield* hiding();
  }

  // ── 5. The wardrobe ──
  function* hiding() {
    g.checkpoint('hiding', cp === 'hiding');
    let inside = false;
    f.hide.enter = () => { f.swingWardrobe(0.9); inside = true; f.hide.stay = () => true; };
    g.todo('hide');
    g.say('op_c_hide');
    const t0 = g.time, bang = (vol = 1) => { a.play('knock_hard', { at: beyond, vol, ref: 3 }); g.quake = 0.12; g.tween(g, 'quake', 0, 0.4); };
    for (const [at, fn] of [[7, () => { a.play('handle_slow', { at: beyond, vol: 1, rate: 1.5 }); }], [11, () => bang()], [12.5, () => g.say('op_1_quick')], [16, () => { f.front.set(0.09, { speed: 6 }); a.play('chain_on', { at: beyond, vol: 1, rate: 0.7 }); }], [18, () => { f.front.set(0, { speed: 4 }); }], [20, () => { f.front.set(0.09, { speed: 9 }); bang(1.3); }]]) {
      yield () => inside || g.time > t0 + at;
      if (inside) break;
      fn();
    }
    if (inside) yield 2.6; else yield 2;
    a.play('chain_snap', { at: beyond, vol: 1.2, ref: 3 });
    f.front.set(1, { speed: 8 });
    hang(false);
    g.did();
    const o = new Officer(L, { x: 0.6, z: -0.75, face: 's' });
    f.hallLight.on = true; f.hallLight.kind = 'tube';
    // a second lamp, only for his shadow: it comes into the bedroom before he does
    Object.assign(v.heroes[0], { intensity: 26, angle: 0.62, penumbra: 0.35 });
    v.heroes[0].color.set(0xffc98a); v.heroes[0].position.set(0.06, 2.2, 3.5); v.heroes[0].target.position.set(4.6, 0.3, 3.75); v.heroes[0].target.updateMatrixWorld();
    // and the street, past the edge of the curtain, for the side of his face
    Object.assign(v.heroes[1], { intensity: 24, angle: 0.75, penumbra: 0.7 });
    v.heroes[1].color.set(0xffa050); v.heroes[1].position.set(4.9, 1.95, 5.85); v.heroes[1].target.position.set(3.9, 1.3, 3.9); v.heroes[1].target.updateMatrixWorld();
    if (!inside) {
      while (!p.hidden) { o.heardAt = p.pos.clone(); o.saw = o.heardT = g.time; if (!o.awake) o.think(o.alert()); yield 0.4; }
      o.deaf = true; o.think(o.check(f.hide, true));      // too late: he saw you get in
      return;
    }
    o.deaf = true;
    a.space('wardrobe');
    yield 1.4;
    yield o.go({ x: 0.6, z: 1.7 }, { speed: 0.72 });
    yield* o.listen(3.2);
    yield o.go({ x: 0.55, z: 3.72 }, { speed: 0.72 });
    o.play('idle'); yield o.turn('e');
    yield 1.6;
    yield o.go({ x: 2.6, z: 3.7 }, { speed: 0.6 });
    o.turn({ x: 2.3, z: 5 });
    yield* o.listen(2.6);
    g.say('op_1_breath');
    yield 1;
    yield* o.check(f.hide);                        // he takes you here if you breathe
    if (g.dying) return;
    yield o.go({ x: 0.6, z: 3.7 }, { speed: 0.7 });
    yield o.go({ x: 0.6, z: -0.9 }, { speed: 0.8 });
    f.front.set(0, { speed: 0.5 });
    yield 2.4;
    o.remove();
    yield* breathing();
  }

  // ── 6. The other one ──
  function* breathing() {
    g.checkpoint('breathing', cp === 'breathing');
    f.hallLight.on = false; v.heroes[0].intensity = v.heroes[1].intensity = 0;
    const n = new Neighbour(L, 'a', { x: 4.9, z: 3.5, yaw: -0.15, scream: false });       // where the coats are
    n.busy = true; n.solid.on = false;
    f.hide.range = 2.6; f.hide.stay = () => true;
    yield 0.8;
    yield g.say('op_1_gone');
    yield 0.5;
    yield g.say('op_1_slow');
    yield 2.2;
    g.bed(null);
    const other = a.play('breath_other', { at: n.headAt, loop: true, vol: 0.5, ref: 0.5, fade: 3 });
    yield g.say('op_1_holdagain');
    let t = 0;
    yield* g.wait(() => (t = p.holding ? t + g.dt : 0) > 2.8, ['op_1_holdagain'], 9);
    g.hear('breathing', 3);
    yield 1.2;
    yield g.say('op_1_notyou');
    yield 0.9;
    g.say('op_1_getout');
    f.hide.stay = null;
    f.front.want = f.front.open = 1;
    yield () => !p.hidden;
    other.stop(0.4);
    yield 1.1;
    n.remove();
    yield* leaving();
  }

  // ── 7. Out ──
  function* leaving() {
    g.checkpoint('leaving', cp === 'leaving');
    f.hide.useable.on = false;
    f.front.want = f.front.open = 1; f.front.use.on = false; hang(false);
    L.decal('knuckle_dents', DOOR94.x, 1.75, -0.17, 'n');
    pram.obj.position.set(0.95, 0, -1.7); pram.obj.rotation.y = 0.35;
    nine.lights[0].on = nine.lights[1].on = true; nine.lights[0].kind = 'tube';
    g.bed('amb_corridor', 0.4, 5);
    g.todo('leave');
    let gone = false;
    L.zone([-0.4, -9, 1.6, -0.5], () => { gone = true; });
    yield 1.5;
    g.say('op_1_leave');
    yield* g.wait(() => gone, ['op_1_leave'], 24);
    yield g.fade(1, 1.4);
    g.goto(2);
  }

  L.start = at => {
    v.fx.fade = 0;
    p.light = at !== 'start' && at !== 'hall';
    if (at === 'spyhole' || at === 'hiding') { chained = true; hang(true); looks = at === 'hiding' ? 3 : 0; }
    if (at === 'spyhole') { p.put(0.6, 0, 1.6, 0); g.bed('amb_flat', 0.55); g.run(g.stray(['pipe_1', 'pipe_2', 'above_steps', 'dog_far'], 16, 36)); return spying(); }
    if (at === 'hiding') { p.put(0.6, 0, 1, 0); g.bed('amb_flat', 0.2); return hiding(); }
    if (at === 'breathing') { p.put(4.1, 0, 3.7, Math.PI / 2); p.hideIn(f.hide); p.light = false; return breathing(); }
    if (at === 'leaving') { p.put(3.6, 0, 3.7, Math.PI / 2); return leaving(); }
    return at === 'hall' ? (v.fx.fade = 1, waking()) : ringing();
  };
  return L;
}
