import * as THREE from 'three';
import { Level } from '../engine/world.js';
import { Officer } from '../actors/officer.js';
import { Neighbour } from '../actors/neighbour.js';
import { corridor9, flat94 } from './nightjar.js';
import { hero, lift } from './desk.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), W = -0.1, E = 1.3;
// Who stands where on the ninth floor, and what they told the police.
const THEIRS = [
  ['a', W, -19.2, 'n1_telly'], ['c', E, -17.2, 'n4_floor'], ['b', W, -15.2, 'n2_rung'], ['a', E, -13.4, 'n3_involved'], ['c', W, -11.6, 'n5_up'],
  ['a', E, -9.8, 'n1_spyhole'], ['b', W, -8.6, 'n2_coat'], ['a', E, -5.2, 'n3_someone'], ['c', W, -3.4, 'n4_stopped'], ['c', E, -1.4, 'n5_seventeen'],
];

export const door = { card: '“Open the door”', clock: '03:16', build };

function build(g, cp) {
  if (cp === 'nfa') return morning(g);
  const L = new Level(g), { audio: a, player: p, view: v } = g;
  L.space = 'corridor';
  const nine = corridor9(L, { live: false }), up = lift(L, 1.55, -19.2), f = flat94(L);
  const tel = f.landline.box.getCenter(V()), outside = V(0.6, 1.35, -0.3);
  nine.lights.forEach(l => { l.on = false; });
  const people = cp === 'start' ? THEIRS.map(([kind, x, z, says]) => Object.assign(new Neighbour(L, kind, { x, z, face: x === W ? 'e' : 'w', clip: 'stand', scream: false }), { line: says })) : [];
  const him = new Officer(L, { x: 1.12, y: -60, z: -0.52, face: 's' });
  him.deaf = true; him.loops[0].set({ vol: 0 });

  // ── 1. The ninth floor ──
  function* landing() {
    p.put(2.6, 0.015, -19.2, Math.PI / 2);
    p.speed = 0.5; g.noRun = true;
    nine.lights[3].on = true;
    v.fx.fade = 1; g.fade(0, 1.5);
    g.bed('amb_corridor', 0.3);
    // on in every flat, until you are at the door of it
    for (const [n, x, z] of [['telly_3', -2.2, -15.2], ['telly_2', 3.4, -11.4], ['telly_1', -2.2, -9.4]]) { const t = a.play(n, { at: { x, y: 1.2, z }, vol: 0.6, loop: true, ref: 2.2 }); g.run(function* () { yield () => p.pos.z > z - 0.9; t.stop(0.01); }, L); }
    // the light goes ahead of you
    [[2, -17.2], [1, -11.8], [0, -6.4]].forEach(([i, z]) => g.run(function* () { yield () => p.pos.z > z; a.play('light_flick', { at: nine.lights[i].pos, vol: 0.5 }); nine.lights[i].on = true; nine.lights[i + 1].on = false; }, L));
    yield 1.6;
    a.play('lift_ding', { at: V(1.7, 2, -19.2), vol: 0.9 });
    yield 0.6;
    yield* up.move(1, 2.6);
    g.todo('open');
    const talk = [];
    for (const n of people) {
      const last = n.line === 'n5_seventeen';
      yield () => p.pos.x < 1.9 && p.pos.z > n.pos.z - 1.6;
      if (last) yield () => talk.every(t => t());                        // the others have done
      talk.push(g.say(n.line, { at: n.headAt, vol: 0.95 }));
      if (!last) g.run(function* () { yield () => p.pos.z > n.pos.z + 1.1; n.creep = 1.5; }, L);              // they come along behind, to see
    }
  }

  // ── 2. In the flat ──
  let chosen = null, waiting = false;
  L.use({ at: f.front.at, r: 0.5, label: 'Open the front door', when: () => waiting, act: () => { chosen = opening; } });
  L.use({ at: tel, r: 0.25, label: 'Answer the phone', when: () => waiting, act: () => { chosen = answering; } });

  function* inside() {
    if (cp === 'start') { yield () => p.pos.z > 1; f.front.locked = 'never'; people.forEach(n => { n.creep = 0.8; }); }
    f.front.set(0, { speed: 0.7 });
    f.hallLight.on = true; p.speed = 0.8;
    g.checkpoint('flat', cp === 'flat');
    yield 1.2;
    people.splice(0).forEach(n => { n.solid.on = false; n.remove(); }); nine.lights.forEach(l => { l.on = false; });
    g.bed('amb_flat', 0.35);
    yield 1;
    yield g.say('op_6_here');
    yield 5;
    const knock = () => { a.play('knock_hard', { at: outside, vol: 1, ref: 2.4 }); g.hear('three knocks'); };
    knock();
    yield 3.4;
    yield g.say('op_c_thatllbe');
    yield 1.2;
    const bell = a.play('ring_land', { at: tel, loop: true, vol: 1, ref: 2.6 });
    g.hear('a telephone');
    g.todo('open');
    waiting = true;
    g.onHang = () => { chosen = leaving; };
    const again = g.run(function* () { for (;;) { yield 27; knock(); } }, L);
    yield* g.wait(() => chosen, ['op_6_leave', 'op_6_over', 'op_6_hang', 'op_6_leave2'], 15);
    waiting = false; g.onHang = null;
    again.stop(); g.hush();
    p.frozen = true;
    yield* chosen(bell);
  }

  function* answering(bell) {
    p.aim = { at: tel, speed: 5 };
    bell.stop(0.02); a.play('pickup', { at: tel, vol: 0.8 });
    f.landline.parts.handset.visible = false;
    yield 0.9;
    a.play('light_flick', { at: f.hallLight.pos, vol: 0.4 }); f.hallLight.on = false; p.light = false;
    a.play('line_noise', { bus: 'head', loop: true, vol: 0.1, pan: 0.4, fade: 1 });
    yield 1.6;
    yield g.fade(1, 1.2);
    g.goto(6, 'lastcall');
  }

  function* leaving() {
    v.fx.fade = 1;
    a.silence(0.01); a.play('beep_end', { bus: 'head', vol: 0.5 });
    yield 2;
    g.goto(6, 'nfa');
  }

  // ── Unit 31 ──
  let worn = false;
  L.tick = () => {
    if (!worn) return;
    him.pos.set(p.pos.x + Math.sin(p.yaw) * 0.14, 0, p.pos.z + Math.cos(p.yaw) * 0.14); him.yaw = him.toYaw = p.yaw + Math.PI;
    if (worn === 'walking') him.play(p.moving ? 'walk' : 'idle', { fade: 0.4 });
    p.lean = 0.16;
  };
  function* opening(bell) {
    g.did();
    p.hasPhone = p.hammer = p.light = false;
    p.aim = { at: V(0.6, 1.5, -0.5), speed: 3 };
    g.tween(p.pos, 'x', 0.6, 1.2); g.tween(p.pos, 'z', 0.98, 1.2);
    him.pos.y = 0; him.loops[0].set({ vol: 0.5 });
    nine.lights[0].on = true;
    yield 1.5;
    bell.stop(0.02);
    yield 0.6;
    hero(g, 0, 26, 0xffc98a, [0.42, 2, 2.5], [0.68, 1.3, -0.5], 0.3, 0.5);
    f.front.set(1, { speed: 0.45 });
    yield 4.6;                                              // half of him: he is standing a little to one side
    him.play('stand_listen', { once: true, fade: 0.8, rate: 0.7 }); p.aim = { at: him.headAt, speed: 2 }; g.tween(p.pos, 'z', 0.55, 4);
    yield 3.6;
    him.awake = true;
    yield 2.4;
    v.fx.fade = 1; a.silence(0.01);
    yield* wearing();
  }
  function* wearing() {
    him.awake = false; him.eyes = 0; v.heroes[0].intensity = 0;
    f.front.want = f.front.open = 0; f.hallLight.on = true; nine.lights[0].on = true;
    yield 1.6;
    a.play('cloth', { bus: 'head', vol: 0.6, rate: 0.7 }); yield 1.1;
    a.play('of_coat', { bus: 'head', vol: 0.7 }); yield 1.4;
    a.play('of_breath', { bus: 'head', loop: true, vol: 0.4, fade: 2 });
    him.loops[0].set({ vol: 0 });
    him.c.meshes.forEach(m => { if (m.name === 'officer_face') m.visible = false; });
    worn = 'walking';
    p.aim = null; p.stoop = 1.96; p.speed = 0.42; g.noRun = g.noBreath = true;
    p.put(0.6, 0, -10.5, Math.PI);
    p.frozen = false;
    // she is in there
    const her = V(0.6, 1.2, 1.3), breath = a.play('breath_scared', { at: her, loop: true, vol: 0.7, ref: 2.2, lp: 1200 });
    g.bed('amb_corridor', 0.3);
    g.fade(0, 3);
    let foot = p.foot;
    yield () => { if (p.foot !== foot) { foot = p.foot; a.any('of_step', 4, { bus: 'head', vol: 0.5 }); } return p.pos.z > -1.05; };
    p.frozen = true;
    p.aim = { at: V(0.6, 1.5, 0), speed: 2.5 };
    g.tween(p.pos, 'x', 0.6, 0.8);
    p.grip = { label: 'Knock', k: 0 };
    yield 0.4;
    yield () => g.input.hit('use');
    p.grip = null; worn = 'knocking';
    him.play('knock', { once: true, fade: 0.3 });
    yield 0.75;
    breath.stop(0.02);
    a.play('knock_hard', { bus: 'head', vol: 0.8 }); g.hear('three knocks');
    yield 3.6;
    yield g.say('le_c_isthat', { at: her, vol: 1, lp: 1500 });
    yield 0.7;
    yield g.say('op_c_thatllbe', { at: her, vol: 0.7, lp: 1100, as: g.name.toUpperCase() });
    yield 1.4;
    a.play('chain_on', { at: outside, vol: 0.7, rate: 0.85 }); yield 1.7;
    a.play('door_unlock', { at: outside, vol: 0.7 }); yield 1;
    f.front.set(0.3, { speed: 0.4 });
    yield 1.5;
    v.fx.fade = 1; a.silence(0.01);
    yield 2;
    g.finish('unit31', 'Unit 31');
  }

  L.start = at => {
    f.front.locked = at === 'start' ? false : 'never';
    p.hammer = false;
    if (at === 'start') return function* () { g.run(landing(), L); yield* inside(); }();
    p.put(0.6, 0, 1.7, 0.1); p.light = true; g.fade(0, 1.5);
    return inside();
  };
  return L;
}

/** No further action. A normal street, a normal life; and then it is night again. */
function morning(g) {
  const L = new Level(g), { audio: a, player: p, view: v, ui } = g, steps = (x0, x1, d) => Array.from({ length: Math.round((x1 - x0) / d) + 1 }, (_, i) => x0 + i * d);
  L.space = 'out'; L.quiet = true;
  L.ground('paving', -14, -1.7, 22, 1.7); L.ground('asphalt', -30, -10, 40, -1.7); L.ground('grass', -30, 1.7, 40, 14); L.ground('grass', -30, -16, 40, -10);
  L.box('concrete', -30, 0, -1.82, 40, 0.06, -1.7, { solid: false }); L.box('concrete', -30, 0, -10.1, 40, 0.06, -9.98, { solid: false });
  L.solid(-14, 0, 1.55, 22, 3, 1.7, { clear: true }); L.solid(-14, 0, -1.7, 22, 3, -1.55, { clear: true }); L.solid(-11, 0, -2, -10.8, 3, 2, { clear: true }); L.solid(16, 0, -2, 16.2, 3, 2, { clear: true });
  L.sheet('facade', V(10, 0, 14), V(-1, 0, 0), V(0, 1, 0), steps(-15, 15, 3), steps(0, 42, 2.8), () => 1);
  L.sheet('facade', V(0, 0, -16), V(1, 0, 0), V(0, 1, 0), steps(-30, 42, 3), steps(0, 8.4, 2.8), () => 1);
  L.decal('sign_nightjar', 7.2, 1.85, 13.99, 'n');
  L.prop('car_a', -4.6, -8.6, { yaw: Math.PI / 2 }); L.prop('car_b', 9.5, -3.2, { yaw: -Math.PI / 2 }); L.prop('car_a', 19, -8.5, { yaw: Math.PI / 2 + 0.03 });
  for (const x of [-7, 5, 17]) L.prop('lamp_post', x, -1.45, { yaw: Math.PI, solid: false });
  for (const [x, z, s] of [[-5, 6.4, 1], [2.4, 8.8, 0.85], [15.5, 5.6, 1.1], [-12, -13, 1], [6, -13.4, 1.15]]) L.prop('tree_bare', x, z, { yaw: x, scale: s, solid: false });
  L.prop('bench', -1.6, 2.5, { face: 'n', solid: false }); L.prop('bin', -0.4, 2.4); L.prop('wheelie_bin', 11.6, 2.4, { yaw: 0.2 }); L.prop('wheelie_bin', 12.4, 2.5, { yaw: -0.1 });
  L.decal('leaves', 1.5, 0, 0.6, 'u'); L.decal('puddle', -3.4, 0, -3.4, 'u', { w: 2, h: 1.2 }); L.decal('leaves', 8, 0, -1.2, 'u');
  // DID YOU SEE OR HEAR ANYTHING?
  L.box('metal_paint', 4.18, 0, 2.08, 4.24, 1.45, 2.16, { solid: false }); L.box('metal_paint', 4.96, 0, 2.08, 5.02, 1.45, 2.16, { solid: false }); L.box('metal_paint', 4.16, 0.3, 2.06, 5.04, 1.48, 2.1);
  L.decal('board_appeal', 4.6, 0.9, 2.055, 'n');
  L.use({ at: [4.6, 0.95, 2], r: 0.4, dist: 2, label: 'Read the notice', act: () => { ui.read('appeal'); } });

  L.start = function* () {
    g.checkpoint('nfa', true);
    v.fx.fade = 1; p.hasPhone = p.hammer = false; g.noBreath = true;
    g.phone.dead = true;
    yield 1;
    yield g.say('op_1_good', { bus: 'head' });
    yield 2.5;
    Object.assign(v.fx, { sat: 1, grain: 0.05, air: 0, ao: 1, bloom: 0.25 });
    v.scene.background.setRGB(0.5, 0.55, 0.6); v.scene.fog.color.setRGB(0.5, 0.55, 0.6); v.scene.fog.density = 0.011;
    v.sky.color.set(0xd5dde6); v.sky.intensity = 2;
    v.heroes[0].distance = 0; hero(g, 0, 2600, 0xfff0dc, [-26, 22, -20], [2, 0, 0], 0.7, 0.3);
    p.put(-8.6, 0, 0.1, -Math.PI / 2);
    p.speed = 0.85; g.noRun = true;
    a.play('amb_dawn', { bus: 'amb', loop: true, vol: 0.8, fade: 3 });
    g.fade(0, 3.5);
    const t0 = g.time;
    yield 9;
    a.play('cat', { at: V(12, 0.6, 3.6), vol: 0.5, ref: 3 });
    yield () => !ui.paper && (p.pos.x > 8 || g.time > t0 + 50);
    a.fadeBus('amb', 0, 3.4);
    yield g.fade(1, 3.4);
    p.frozen = true;
    a.silence(0.1);
    // every night
    yield 2.4;
    let up = false;
    ui.card('03:06').then(() => { up = true; });
    yield () => up;
    yield 1.2;
    a.play('ring_mobile', { bus: 'head', loop: true, vol: 0.7 });
    g.input.enabled = false; g.input.unlock();
    let took = false;
    ui.ring(true, () => { took = true; });
    yield () => took;
    a.silence(0.01);
    g.finish('nfa', 'Handler');
  };
  return L;
}
