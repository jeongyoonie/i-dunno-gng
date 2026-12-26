import * as THREE from 'three';
import { Level } from '../engine/world.js';
import { Actor } from '../actors/actor.js';
import { Officer } from '../actors/officer.js';
import { Held } from '../actors/held.js';
import { Neighbour } from '../actors/neighbour.js';
import { LINES } from '../story/lines.js';
import { office, hero, down, hms, SEAT, INK } from './desk.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), HER = V(5.06, 17.2, -136.5);
// Where they stand in the end, and where they are first noticed. The first five are what is left of the queue.
const HELD = [[0.95, -43.3, 0.5, -40.2], [0.1, -42.75, -0.1, -39], [-0.6, -43.15, 0.3, -37.8], [1.5, -44.35, 2.4, -42.3], [-1.42, -44.9, -2.3, -43.4]];
const DARK = [[-1.2, -46.35], [-0.62, -46.6], [0.9, -46.55], [1.5, -46.3]];                                   // between the desk and the window, either side of hers
const EAR = [0.67, -0.13, -44.5];                                                                                // where he has to stand for his head to hang beside yours
const NEXT = [['a', 1.95, -45.2], ['b', -1.95, -45.4], ['c', 2.1, -43.6]], UNIT = { 12: 'unit_para', 7: 'unit_pc', 22: 'unit_pc' }, POST = { 12: [-0.28, -46.75], 7: [0.42, -46.8], 22: [2.15, -46.3] };

/** The last call. Position 1, 01:31:07. Nobody here can hurt you, and you can hang up whenever you like. */
export function last(g) {
  const L = new Level(g), { audio: a, player: p, view: v } = g, o = office(L, 5, 2), stood = down(g), alone = stood.length > 1;       // alone: there is nobody left to send
  const me = () => g.name.toUpperCase(), sun = { k: 0 }, to = (x, z) => Math.atan2(SEAT.x - x, SEAT.z - z);
  L.space = 'office';
  v.scene.fog.density = 0.03;
  o.belts.forEach(q => { q.obj.visible = q.solid.on = false; });
  o.headset.visible = false;

  // ── Everybody ──
  const all = [], quiet = q => { q.loops?.forEach(l => l.stop(0)); q.c.meshes.forEach(m => { m.castShadow = false; }); all.push(q); return q; };        // not there yet: .here
  const held = HELD.map(([x, z, x0, z0]) => Object.assign(quiet(new Held(L, { x: x0, z: z0, yaw: to(x0, z0), queue: true })), { x, z }));
  const dark = DARK.map(([x, z]) => quiet(new Held(L, { x, z, yaw: to(x, z), queue: true })));
  const next = NEXT.map(([kind, x, z]) => Object.assign(quiet(new Neighbour(L, kind, { x, z, yaw: to(x, z) })), { busy: true }));
  const units = stood.map(n => quiet(new Actor(L, UNIT[n], { x: POST[n][0], z: POST[n][1], yaw: to(...POST[n]), clip: 'radio' })));
  const him = new Officer(L, { x: 0.45, z: -39.6, face: 'n' });
  all.push(him);
  him.deaf = him.calm = true; him.loops[0].set({ vol: 0 });
  const coat = L.prop('coat_empty', 0.62, -44.1, { yaw: 0.6, live: true, solid: false }).obj;
  coat.visible = false;
  const blue = L.light({ x: -1, y: 2.4, z: -47.6, color: 0x2a62ff, i: 0, d: 14 });
  const tunes = [];
  const sing = (h, vol, t = 2) => { const s = h.sound('mus_hold', { loop: true, vol: 0, ref: 1.1, roll: 1.4, lp: 3400, offset: 0 }); s.set({ vol, t }); tunes.push(s); };
  /** Nobody moves while you look. */
  function* unseen(h, x, z) { yield () => !L.seen(h.headAt, 0.2) && !L.seen(V(x, 1.5, z), 0.2); h.pos.set(x, 0, z); h.yaw = h.toYaw = to(x, z); h.here = true; }
  const come = (h, x = h.pos.x, z = h.pos.z) => g.run(unseen(h, x, z), L);

  // ── The line ──
  let t = 5463, waiting = 1, there = alone ? 'NEEDS BACKUP' : 'EN ROUTE', fast = false, words = null, was;
  const board = () => { const now = `${waiting} ${hms(t + 12660).slice(0, 5)}`; if (now !== was) { was = now; o.board.show([`CALLS WAITING|${waiting}`, 'UNITS AVAILABLE|0', now.split(' ')[1]], 3); } };       // she rang back at 03:31
  const draw = () => { board(); o.screen.show([`POSITION 1|${hms(t)}`, 'L MARSH|FLAT 94', ...[12, 7, 22].map(n => `UNIT ${String(n).padStart(2, '0')}|${stood.includes(n) ? 'STOOD DOWN' : there}`)], 8); };
  const hers = (id, opt) => g.say(id, { bus: 'head', pan: 0.12, ...opt }), his = (id, opt) => (words = g.say(id, { bus: 'head', ...opt })), ear = (name, opt) => a.play(name, { bus: 'head', lp: 2000, ...opt });
  /** What you say to her. She waits, and now and then she asks. */
  function* tell(options, nag = () => hers('le_f_still')) {
    const n = g.run(function* () { for (let i = 0; ; i++) { yield 24; yield nag(i); } }, L), k = yield* g.ask(options);
    n.stop();
    return k;
  }
  const dir = V(), d = V();
  L.tick = () => {
    o.day(sun.k);
    v.cam.getWorldDirection(dir);
    for (const h of all) h.obj.visible = !!h.here && d.copy(h.headAt).sub(v.cam.position).dot(dir) > 0.3 * d.length();       // nobody is drawn behind your back
    him.voice = words && !words() ? 0.15 + 0.7 * Math.abs(Math.sin(g.time * 11) * Math.sin(g.time * 4.3)) : 0;
  };

  let breath, noise, over = false;
  function* calling() {
    v.fx.fade = 1;
    draw();
    yield* o.sit(0);
    p.pitch = -0.12;
    yield 1.6;
    a.play('line_click', { bus: 'head', vol: 0.5 });
    noise = a.play('line_noise', { bus: 'head', loop: true, vol: 0.07 });
    g.fade(0, 3);
    const clk = g.run(function* () { for (; t < 5467; t++) { draw(); yield 1; } draw(); }, L);       // 01:31:07, and there it stops
    yield () => clk.done;
    yield 1.6;
    // ── You and her ──
    yield hers('le_f_hello');
    yield* tell(["I'm here."], () => hers('le_f_hello'));
    g.run(function* () { for (;;) { yield fast ? 0.12 : 1; t += fast ? 13 : 1; over ? board() : draw(); } }, L);
    breath = a.play('breath_calm', { bus: 'head', loop: true, vol: 0.09, lp: 2600, pan: 0.12, fade: 2 });
    yield 1.6; yield hers('le_f_real');
    held.forEach(h => come(h));
    hero(g, 1, 130, 0xcfe6d6, [0.3, 2.9, -46.4], [0, 0.9, -38.5], 0.3);                // over your head, as far as the queue
    yield 1.2; yield hers('le_f_number');
    sing(held[0], 0.7, 5);
    yield 2.4; yield hers('le_f_gone');
    yield* tell(["He's gone.", "I don't know."]);
    yield 1.4; yield hers('le_f_coming');
    const said = yield* tell([alone ? 'No. I sent them away.' : "They weren't. They are now.", 'Four minutes.', "I don't know. I'm sorry."]);
    yield 1.6; yield hers(['le_f_truth', 'le_f_lie', 'le_f_wait'][said]);
    yield 1.8; yield hers('le_f_stay');
    yield* tell(["I'll stay on."]);
    // ── They come, and he tells you ──
    held.forEach((h, i) => come(h, h.x, h.z + (i < 3 ? -0.9 : 0)));
    o.lit.show(['', '', '! 1 CALL WAITING']);
    yield 2;
    for (const q of o.others) { q.s.visible = q.lamp.on = true; a.play('radio_blip', { at: q.lamp.pos, vol: 0.5 }); yield 0.5; }
    waiting = 14;
    yield 0.8; yield his('op_f_waiting');
    next.forEach(h => come(h));
    yield 4.5;
    yield his('op_f_recording');
    yield 4;
    yield hers('le_f_name');
    yield* tell([`It's ${g.name}.`]);
    yield 1.2; yield hers('le_f_nice');
    held.forEach(h => come(h, h.x, h.z));
    yield 2;
    // ── He orders ──
    tunes.splice(0).forEach(s => s.stop(0.05));
    o.others.forEach(q => { q.s.visible = q.lamp.on = false; });
    yield 2.4;
    a.play('light_flick', { at: o.lamp.pos, vol: 0.5 }); o.lamp.on = false; v.heroes[1].intensity = 0;
    yield 0.5;
    him.here = true; him.calm = false; him.loops[0].set({ vol: 0.6 });
    o.lamp.on = true; v.heroes[1].intensity = 130;
    yield 1.4;
    yield his('op_f_behind');
    yield him.go({ x: 0.6, z: -44.16 }, { speed: 0.85, straight: true, near: 0.04 });
    hero(g, 1, 9, INK, [-0.7, 1.5, -45.6], [0.4, 1.25, -44.5], 0.6, 0.8);
    him.play('idle'); yield him.turn('w');
    yield 0.8;
    a.play('of_coat', { at: him.headAt, vol: 0.7 });
    him.play('stand_listen', { once: true, fade: 0.9 });
    for (const [k, to] of [['x', EAR[0]], ['y', EAR[1]], ['z', EAR[2]]]) g.tween(him.pos, k, to, 1.6);          // he shuffles over, until his ear is beside yours
    yield 4;
    yield his('op_f_hang', { pan: 0.7 });
    yield 1.2; yield hers('le_f_dont');
    yield* tell(["I won't."]);
    yield 2;
    // everything at once; and then nothing
    o.lamp.kind = o.glow.kind = 'dying'; v.fx.glitch = 0.8;
    held.forEach(h => sing(h, 1.1, 0.6));
    const bells = a.play('rings_many', { bus: 'sfx', loop: true, vol: 0.5, wet: 0.4, fade: 0.4 });
    yield his('op_f_hang3', { pan: 0.7 });
    yield 0.5;
    bells.stop(0.01); tunes.splice(0).forEach(s => s.stop(0.01));
    a.play('light_pop', { at: o.lamp.pos, vol: 0.8 });
    o.lamp.on = o.glow.on = o.screen.visible = o.board.visible = false; v.heroes[1].intensity = 0;
    breath.set({ vol: 0, t: 0.02 });
    [...dark, ...units].forEach(h => { h.here = true; });
    [...held, ...dark].forEach(h => { h.watch = 1; });
    yield 3.4;
    breath.set({ vol: 0.09, t: 1.5 });
    yield hers('le_f_still');
    yield* tell(["I'm still here."]);
    yield 1.2;
    a.play('light_flick', { at: o.lamp.pos, vol: 0.6 });
    o.screen.visible = o.board.visible = true; yield 0.5;
    o.lamp.kind = o.glow.kind = 'steady'; o.lamp.on = o.glow.on = true; v.heroes[1].intensity = 9;
    yield 4;
    // ── He begs ──
    yield his('op_f_please', { pan: 0.7, as: me() });
    him.calm = true;
    yield 5;
    // ── They listen ──
    yield hers('le_f_cat');
    yield* tell(['Is he there with you?', 'Somebody will feed him.']);
    yield 1.4; ear('cat', { vol: 0.3, pan: 0.3 }); g.hear('a cat');
    next.forEach(h => g.run(function* () { yield () => !L.seen(h.headAt, 0.2); h.mixer.timeScale = 1; h.play('stand', { fade: 0 }); }, L));
    yield 3.4; yield hers('le_f_song');
    [held[1], dark[1], dark[2]].forEach(h => sing(h, 0.5, 3));
    yield* tell(["It isn't."]);
    yield 9;
    tunes.splice(0).forEach(s => s.stop(5));
    yield 6;
    if (alone) { g.bed('amb_dawn', 0.3, 14); g.tween(sun, 'k', 0.2, 16); } else g.run(flash(), L);
    yield 5; yield hers('le_f_light');
    p.aim = { at: HER, speed: 1.6 }; yield 1.8; p.aim = null;
    yield* tell(['I can see it.']);
    yield* (alone ? staying() : ended());
  }

  /** They go, one behind the other, as they came. */
  function* leave(every) {
    for (const h of [...held, ...dark, ...units]) { waiting = Math.max(0, waiting - 2); board(); h.watch = 0; h.go({ x: -5, z: -32 }, { speed: 0.6 }); g.run(function* () { yield () => !h.route && !L.seen(h.headAt, 0.2); h.remove(); }, L); yield every; }
  }
  /** He has heard enough. What he leaves. */
  function* fall() {
    if (!him.awake) { him.play('idle', { fade: 3 }); yield 4; }
    yield () => !L.seen(him.headAt, 0.15) && !L.seen(V(0.62, 0.3, -44.1), 0.15);
    a.play('of_coat', { at: V(0.62, 0.4, -44.1), vol: 0.8 }); him.remove(); coat.visible = true;
    hero(g, 1, 0, 0xe6e9ea, [-0.2, 2.9, -44.9], [0.62, 0, -44.1], 0.55); g.tween(v.heroes[1], 'intensity', 26, 20);
  }

  // ── Stay on the line ──
  function* staying() {
    yield 3.4; yield hers('le_f_holding', { vol: 0.8 });
    a.play('mus_end', { bus: 'mus', vol: 0.5 });
    breath.set({ vol: 0, t: 34 });
    fast = true;
    g.tween(sun, 'k', 1, 75);
    g.run(leave(3.2), L);
    next.forEach(h => L.unseen(h.headAt, () => h.remove()));
    yield 13; yield* g.ask(["I'm still here."]);
    g.run(fall(), L);
    yield 21; yield* g.ask(["I'm still here."]);
    yield 32; yield* g.ask(["I'm still here."]);
    yield 9;
    g.onHang = null;
    yield g.fade(1, 7);
    g.finish('stay', 'NOT ENDED');
  }

  // ── Ended by caller ──
  /** Blue, at the foot of the tower. */
  function* flash() {
    for (const t0 = g.time; ; yield) {
      const s = (g.time - t0) % 1.3, k = Math.min(1, (g.time - t0) / 5) * (1 - 0.8 * sun.k) * (g.settings.calm ? 0.5 : s < 0.5 ? Math.sin(s * 12.57) ** 2 : 0);
      o.blue.material.opacity = k; blue.i = 9 * k;
    }
  }
  function* ended() {
    yield 2.4;
    there = 'ON SCENE'; draw();
    a.play('radio_blip', { bus: 'head', vol: 0.3 });
    yield 3;
    for (const h of [...dark, ...units, ...held]) { h.watch = 0; h.turnRate = 0.45; h.turn('n'); yield 0.2; }
    yield 4.5;
    const knock = () => { ear('knock_soft', { vol: 0.8 }); g.hear('three knocks'); };
    knock();
    yield 1.7;
    him.awake = true; him.stare = him.calm = false; him.sound('of_snap', { vol: 1, ref: 3 }); him.play('snap', { once: true, fade: 0.08 }); him.turnRate = 1; him.turn('n');
    yield 2.4; yield hers('le_f_isit');
    yield* tell([LINES.op_f_thatsthem[1]], i => (i % 2 ? hers('le_f_isit') : knock()));
    yield g.say('op_f_thatsthem', { bus: 'head', as: me() });
    yield 1.6; ear('wardrobe_open', { vol: 0.3 });
    yield 1.3; for (let i = 0; i < 6; i++) { a.any('step_carpet', 4, { bus: 'head', lp: 1600, vol: 0.22 }); yield 0.55; }
    yield 0.6; g.hear('the chain'); ear('chain_on', { vol: 0.45, rate: 0.85 });
    yield 1.8; ear('door_unlock', { vol: 0.4 }); yield 1.2; g.hear('the front door'); ear('door_open', { vol: 0.45 });
    yield 2.4;
    g.run(fall(), L);
    const pc = id => g.say(id, { bus: 'head', vol: 0.9, lp: 3000, as: stood.includes(22) ? 'POLICE' : undefined });
    yield pc('u_f_police'); yield 2.6; yield pc('u_f_breathing');
    yield 1.8;
    // she has rung off
    g.onHang = null; over = true;
    breath.stop(0.02); noise.stop(0.02); a.play('line_click', { bus: 'head', vol: 0.6 });
    o.screen.show(['', '', ' ENDED BY CALLER', '', ` ${hms(t)}`], 8);
    yield 4;
    a.play('mus_end', { bus: 'mus', vol: 0.5 });
    fast = true; g.bed('amb_dawn', 0.3, 14); g.tween(sun, 'k', 1, 75);
    g.run(leave(1.6), L);
    next.forEach(h => L.unseen(h.headAt, () => h.remove()));
    yield 24;
    yield* g.ask(['Put the headset down.']);
    a.play('cloth', { bus: 'head', vol: 0.4 }); o.headset.visible = true;
    yield 2;
    yield g.fade(1, 6);
    g.finish('caller', 'CALLER');
  }

  L.start = function* () {
    g.phone.dead = g.noLight = g.noBreath = true; p.light = p.hasPhone = false;
    p.put(SEAT.x, 0, SEAT.z, 0);
    const call = g.run(calling(), L);
    g.onHang = () => {
      call.stop(); g.hush(); g.ui.ask(null); g.asking = null;
      v.fx.fade = 1; a.silence(0.01); a.play('hangup', { bus: 'head', vol: 0.6 });
      g.run(function* () { yield 2; g.goto(6, 'nfa'); });
    };
  };
  return L;
}
