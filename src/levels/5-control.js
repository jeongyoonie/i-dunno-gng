import * as THREE from 'three';
import { Level } from '../engine/world.js';
import { sign } from '../engine/materials.js';
import { flat as gap } from '../actors/actor.js';
import { Officer } from '../actors/officer.js';
import { Held } from '../actors/held.js';
import { LINES } from '../story/lines.js';
import { strip, clock } from './nightjar.js';
import { office, lift, hero, down, hms, SEAT, INK } from './desk.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const HIS = { x: -2.9, z: -23.2 }, FAR = { x: 0.2, z: -31.6 }, STEP = 1.2, CORNER = 3.5;
// Fourteen of them: along the wall, round the corner, and up to the desk. The last one is number one.
const LINE = Array.from({ length: 14 }, (_, i) => (i * STEP < CORNER ? { x: -3.9 + i * STEP, z: -30.65, yaw: Math.PI / 2 } : { x: -0.4, z: -30.65 + CORNER - i * STEP, yaw: Math.PI }));

export const control = {
  card: '“Please hold”', clock: '03:14', build,
};

function build(g, cp) {
  const L = new Level(g), { audio: a, player: p, view: v, ui } = g, plain = { wall: 'plasterboard', floor: 'carpet_tile', ceil: 'ceiling_tile' };
  L.space = 'office';
  v.scene.fog.density = 0.03; v.fx.haze = 0.004;

  // ── The way in ──
  let staff, card, his;
  const front = L.part(() => {
    L.room({ x0: -0.95, z0: -11.84, x1: 0.95, z1: 0, ...plain });
    L.room({ x0: -6.6, z0: -17.84, x1: 1.4, z1: -12, ...plain });
    L.room({ x0: -5.95, z0: -29, x1: -4.05, z1: -18, ...plain });
    L.room({ x0: -3.89, z0: -25.4, x1: 1, z1: -21.2, ...plain });
    for (const [x, z] of [[0, -11.92], [-5, -17.92]]) L.hole({ x, z, y: 0, face: 'n', w: 1.2, h: 2.15 });
    L.door({ x: 0, z: 0.08, face: 'n', prop: 'fire_door', w: 0.92, h: 2.05, locked: 'never' });
    for (const [x, z, face, name] of [[-1.03, -3.6, 'e', 'STORES'], [1.03, -8.2, 'w', 'TRAINING'], [-6.03, -20.6, 'e', 'PANEL']]) { L.door({ x, z, face, locked: 'never' }); L.sign(name, x + (face === 'e' ? 0.1 : -0.1), 2.14, z, face, { w: 0.34, h: 0.08, bg: '#8f8c80', fg: '#1a1c1a' }); }
    for (const z of [-3, -9]) strip(L, 0, 2.45, z, { on: false, buzz: false });
    L.decal('poster_smile', 0.945, 1.6, -4.4, 'w'); L.decal('poster_seconds', -0.945, 1.6, -7.4, 'e'); L.decal('stain_damp', 0.2, 2.444, -6.5, 'd'); L.decal('notice_a', 0.945, 1.5, -5.6, 'w');
    // where they have their breaks
    staff = strip(L, -1.2, 2.45, -16, { along: 'x', on: false, buzz: false, i: 9, d: 9 });
    const lockers = L.prop('locker_bank', -0.75, -17.56, { face: 's' }); card = lockers.parts.door;
    for (const [i, t] of ['11', '12', '13', '14', '15', '16'].entries()) if (i !== 3) L.sign(t, -0.75 + (i - 2.5) * 0.3, 1.55, -17.305, 's', { w: 0.07, h: 0.045, fg: '#1a1c1a', px: 64 });
    const tag = sign(`14\n${g.name.toUpperCase()}`, { w: 0.15, h: 0.075, fg: '#1a1c1a', bg: '#b3af9e', px: 256 });
    tag.position.set(0.142, 1.55, 0.016); card.add(tag);
    L.prop('water_cooler', -2.05, -17.62); L.prop('noticeboard', -3.3, -17.84, { y: 1.55, face: 's', solid: false });
    L.sign(`AVERAGE HANDLING TIME: NIGHTS\n1   ${g.name.toUpperCase()}   2 m 48 s   ★ ★ ★\n2   P. OSEI   4 m 31 s\n3   D. KAUR   5 m 02 s\n4   M. FENN   6 m 20 s`, -3.3, 1.62, -17.795, 's', { w: 0.68, h: 0.44, fg: '#1c1d1a', bg: '#bdb9a6', px: 640, align: 'left' });
    L.prop('table', -1.9, -14.3); L.prop('chair', -1.3, -13.7, { yaw: 2.5 }); L.prop('chair', -2.75, -14.4, { yaw: 1.3 }); L.prop('chair', -0.4, -15.6, { yaw: -0.5 }); L.prop('bin', 1.05, -12.4); L.prop('radiator', -6.6, -15.4, { y: 0.6, face: 'e' }); L.prop('desk_call', -5.35, -12.78, { face: 'n' });
    clock(L, -6.6, 1.95, -13.6, 'e', 3, 14);
    L.decal('poster_seconds', 1.395, 1.55, -15, 'w'); L.decal('litter', -4.2, 0, -15.6, 'u');
    for (const [n, x, y, z, f, w, h] of [['stain_drip_1', -6.595, 1.5, -16.6, 'e', 1.4, 2.2], ['mould', -4.6, 2.05, -17.835, 's', 1.6, 0.8], ['stain_damp', -3, 2.444, -15, 'd', 2.6, 2.6], ['grime_edge', -6.595, 0.25, -15, 'e', 5.6, 0.5], ['grime_edge', 0.945, 0.25, -6, 'w', 11.6, 0.5], ['grime_edge', -0.945, 0.25, -6, 'e', 11.6, 0.5], ['stain_drip_2', -0.945, 1.5, -10.4, 'e', 1, 1.9], ['exit_sign', 0, 2.3, -0.02, 'n', 0.4, 0.16]]) L.decal(n, x, y, z, f, { w, h });
    L.prop('box', -6.15, -17.35, { yaw: 0.2, solid: false }); L.prop('bin_bag', -5.4, -17.4, { solid: false }); L.prop('box', 0.62, -6.4, { yaw: 1.4, solid: false });
    // his
    L.hole({ x: -3.97, z: -23.2, y: 0, face: 'w', w: 1.7, h: 2.2 });
    L.prop('chest_drawers', 0.72, -23.2, { face: 'w' }); L.prop('lamp', 0.72, -23.2, { y: 0.91, solid: false }); L.prop('desk_call', -1.2, -24.6, { face: 'n' }); L.prop('office_chair', -0.9, -22, { yaw: 1 });
    his = L.light({ x: 0.6, y: 1.35, z: -23.2, color: 0xffc98a, i: 2.4, d: 6, on: false });
  });
  const inn = L.door({ x: -5, z: -29.08, face: 's', prop: 'fire_door', w: 0.92, h: 2.05, label: 'door' });
  const under = L.hide({ at: [-5.35, 0.62, -13.2], eye: [-5.43, 0.5, -12.95], yaw: 0, range: 0.9, label: 'Hide under the desk', sound: 'cloth', knock: 'knock_desk', tight: false, out: [-5.35, -13.85] });
  L.use({ at: [-0.6, 1.35, -17.3], r: 0.3, label: 'Open locker 14', act: function* () { if (!card.rotation.y) { a.play('locker', { at: card.getWorldPosition(V()), vol: 0.7 }); p.noise(5); yield g.tween(card.rotation, 'y', -1.9, 0.7); } ui.read('locker'); } });
  L.use({ at: [-3.3, 1.6, -17.8], r: 0.4, label: 'Read the notice', act: () => ui.read('league') });

  // ── The room, and the lift on the far side of it ──
  let o, up;
  const back = L.part(() => {
    o = office(L);
    L.room({ x0: 8.16, z0: -43.95, x1: 14.9, z1: -42.05, ...plain });
    L.hole({ x: 8.08, z: -43, y: 0, face: 'w', w: 1.7, h: 2.3 });
    up = lift(L, 14.9, -43); up.cab.on = false;
    L.decal('notice_b', 11.6, 1.5, -43.944, 's');
  });

  // ── The line ──
  const line = LINE.map(s => { const h = new Held(L, { ...s, queue: true }); h.loops.forEach(l => l.stop(0)); h.c.meshes.forEach(m => { m.castShadow = false; }); h.body = L.solid(s.x - 0.2, 0, s.z - 0.2, s.x + 0.2, 1.7, s.z + 0.2, { body: true }); return h; });
  let waiting = false, stirred = 0, left = 0;                                     // left: how many of them he has replaced
  const tunes = () => line.forEach((h, i) => { if (i % 4 === 1) h.loops = [h.tune = h.sound('mus_hold', { loop: true, vol: 0.85, ref: 1.1, roll: 1.4, lp: 3400, offset: i * 3.3 })]; });
  const gone = (n = line.length) => { line.splice(0, n).forEach(h => { h.body.on = false; h.remove(); }); L.navs.clear(); };
  /** A round thing you hear with your spine: they have noticed. */
  const turn = near => line.filter(h => gap(h.pos, p.pos) < near).forEach(h => { h.queue = false; h.body.on = false; });

  // ── Him, saying it ──
  const him = new Officer(L, { ...HIS, face: 'e' });
  him.deaf = true; him.loops[0].set({ vol: 0 });
  let words = null;
  const talking = () => words && !words(), says = (id, at = him.headAt) => { words?.line.snd?.stop(0.03); return words = g.say(id, { at, vol: 0.95 }); };
  const heard = () => p.loudBefore * (talking() ? 0.5 : 1) * (L.wallsBetween(him.headAt, p.eye) ? 0.6 : 1) / Math.max(0.4, gap(him.pos, p.pos));
  him.onlost = () => him.think(luring());
  function* luring() {
    him.deaf = true;
    yield him.go(HIS, { speed: 0.85 });
    him.play('idle'); him.turn('e');
    for (let warned = -9, next = g.time + 12, n = 0; ;) {
      yield;
      if (gap(him.pos, p.pos) < 0.8 && !p.hidden) { him.take(); return; }
      if (heard() >= 1) {
        if (g.time > warned + 6) { warned = g.time; next = g.time + 4.6; words?.line.snd?.stop(0.02); words = null; him.turn(p.pos); }          // he has stopped talking
        else if (g.time > warned + 1.4) { him.deaf = false; him.heardAt = p.pos.clone(); him.heardT = g.time; him.think(him.alert()); return; }
      }
      // round two corners until you are in his corridor
      const near = p.pos.z < -17;
      if (p.pos.z < -12.2 && n < 2) { n = 2; next = Math.min(next, g.time + 0.6); }
      if (g.time > next) { him.turn('e'); says(p.pos.z > -12.2 ? ['of_5_caller', 'of_5_inhere'][n++ % 2] : ['of_5_thisway', 'of_5_caller', 'of_5_good'][(n++ - 2) % 3], near ? him.headAt : V(-5, 1.7, -19)); next = g.time + words.line.dur + (near ? 3.4 : 9); }
    }
  }

  L.tick = () => {
    front.visible = p.pos.z > -29.6 || inn.open > 0; back.visible = p.pos.z < -29 || inn.open > 0; him.obj.visible = him.pos.y > -9;
    for (const h of line) { h.obj.visible = back.visible; const d = gap(h.pos, p.pos); h.watch = waiting ? clamp((3.3 - d) / 1.4 + stirred, 0, 1) : 0; }
    if (waiting && left && gap(him.pos, p.pos) < 0.9) him.take();
    him.voice = talking() ? 0.15 + 0.7 * Math.abs(Math.sin(g.time * 11) * Math.sin(g.time * 4.3)) : 0;
  };
  /** Eyes getting used to it. */
  const eyes = (to, secs) => g.tween(v.sky, 'intensity', to, secs);
  const die = () => { g.phone.dead = g.noLight = g.noBreath = true; p.light = p.hasPhone = false; };

  // ── 1. The phone dies ──
  function* arriving() {
    p.put(0, 0, -0.9, 0); p.light = true;
    g.bed('amb_office', 0.5, 2);
    v.fx.fade = 1; g.fade(0, 2);
    const t0 = g.time;
    yield () => p.pos.z < -5.2 || g.time > t0 + 22;
    a.play('interference', { bus: 'phone', vol: 0.4 });
    for (const k of [0.3, 0.8, 0.1, 0.6, 0.05, 0.4, 0]) { g.lightHealth = k; yield 0.07 + Math.random() * 0.12; }
    a.silence(0.03);
    a.play('phone_die', { bus: 'head', vol: 0.4 });
    die(); g.lightHealth = 1; g.amb = null;
    yield 5.6;                                              // nothing. Listen to it
    g.say('of_5_inhere', { at: V(0, 1.7, -13), vol: 1 });
    yield 1.7;
    a.play('light_flick', { at: staff.pos, vol: 0.6 }); staff.on = true;
    eyes(0.17, 9);
    hero(g, 1, 46, 0xd6f0d8, [-1.2, 2.28, -16], [-0.9, 0, -13.6], 1.2, 0.9);      // the table and the chairs, and out through the doorway
    his.on = true; tunes(); him.think(luring()); him.loops[0].set({ vol: 0.5 });
    hero(g, 0, 60, 0xffc98a, [0.75, 1.5, -23.2], [-4, 1.6, -23.2], 0.4, 0.3);
    yield () => p.pos.z < -29.2;
    yield* queueing();
  }

  // ── 2. The queue ──
  const board = n => o.board.show([`CALLS WAITING|${n}`, 'UNITS AVAILABLE|0', 'LONGEST WAIT|01:31:07'], 3);
  function* queueing() {
    g.checkpoint('queue', cp === 'queue');
    waiting = true;
    board(14); o.screen.show(['POSITION 14', '', '', 'READY']);
    v.heroes[0].intensity = 0;
    const tube = L.light({ x: -3.4, y: 3.1, z: -30, color: 0xd6f0d8, i: 9, d: 9, kind: 'tube', buzz: true });
    // the light over the desk, down the length of the line
    hero(g, 1, 230, 0xcfe6d6, [0.3, 2.9, -46.4], [-0.1, 0.6, -36], 0.3);
    yield () => p.pos.z < -29.75;
    inn.set(0, { speed: 1.4 }); inn.locked = 'never'; inn.shut = true;
    // whoever was coming after you puts his ear to it
    him.deaf = true; him.awake = false; words?.line.snd?.stop(0.1); words = null;
    if (him.pos.z < -28.6) him.pos.set(-5, 0, -28.55);
    him.think(function* () { if (him.pos.y < -9) return; yield him.go({ x: -5, z: -28.55 }, { speed: 1.5 }); yield him.turn('n'); yield* him.listen(9); }());
    const away = () => { him.think(function* () {}()); him.pos.set(0, -60, 0); }, stay = L.unseen(V(-5, 1.6, -29), away, 4);
    g.todo('sit');
    const loud = (id, at = V(p.pos.x, 2.9, p.pos.z - 1.5)) => g.say(id, { at, vol: 1.5, lp: 4200 });
    yield 1;
    let told = 14, talk = loud('ho_q14'), ran = -9;
    const inView = (...them) => them.some(h => L.seen(h.headAt, 0.2) || L.seen(h.pos, 0.2));
    // Walk, touch nobody, and nothing can happen? He knocks, and joins the line. Look away, and it is shorter, and he is still the last of it.
    g.run(function* () {
      yield () => told <= 8 && talk();
      yield 0.6;
      const all = { k: 0 }, back = V(1.6, 1.6, -29);
      line.forEach(h => { h.tune.set({ vol: 0, t: 0.03 }); h.pose = () => h.gaze(stirred ? v.cam.position : back, stirred || all.k); });
      a.play('knock_hard', { at: V(-5, 1.4, -29), vol: 1, ref: 3 }); g.hear('three knocks');
      yield 1; g.tween(all, 'k', 1, 0.8);
      yield 2; a.play('door_open', { at: V(-5, 1, -29), vol: 0.9, ref: 3 });
      yield 1.2; stay(); away(); him.play('idle'); him.loops[0].set({ vol: 0.5 });
      for (const [n, i] of [[8, 3], [3, 7], [2, 9], [1, 11]]) {
        const to = LINE[i], at = V(to.x, 0, to.z);
        yield () => told <= n && gap(at, p.pos) > 1.6 && !L.seen(at, 0.2) && !L.seen(V(to.x, 1.7, to.z), 0.2) && !inView(him, ...line.slice(0, i + 1 - left));
        him.pos.copy(at); him.yaw = him.toYaw = to.yaw; gone(i + 1 - left); left = i + 1;
        if (n === 8) { yield 2; line.forEach(h => h.tune.set({ vol: 0.85, t: 2 })); }
      }
    }, L);
    while (p.pos.z > -42.1 || Math.abs(p.pos.x) > 1.2) {
      yield;
      const s = p.pos.z > -31.5 ? p.pos.x + 3.9 : CORNER - 30.65 - p.pos.z, n = clamp(Math.ceil(14 - s / STEP), 1, 14), at = [14, 11, 8, 5, 3, 2, 1].findLast(k => k >= n);
      if (at < told && talk()) { told = at; talk = loud('ho_q' + at); board(at); }
      const close = line.some(h => gap(h.pos, p.pos) < 2);
      if (close) g.scare = Math.max(g.scare, 0.25);
      if (line.some(h => !h.queue)) { turn(4.5); continue; }                       // you hit one
      if (p.loudBefore > 6.5 && line.some(h => gap(h.pos, p.pos) < 4)) {
        if (g.time > ran + 7) {                                                        // the music stops, and every head comes round
          ran = g.time; stirred = 1; line.forEach(h => h.tune.set({ vol: 0, t: 0.03 })); talk = loud('ho_busy');
          g.run(function* () { yield 3; stirred = 0; line.forEach(h => { if (h.queue) h.tune.set({ vol: 0.85, t: 1.5 }); }); }, L);
        } else if (g.time > ran + 1.6) turn(3);
      }
    }
    yield () => talk();
    if (told > 1) { told = 1; board(1); yield loud('ho_q1'); }
    yield loud('ho_thanks');
    // It is your turn. They are not there when you look round; and if you will not look away, the light does
    for (const t0 = g.time; g.time < t0 + 14 && inView(him, ...line);) yield;
    if (inView(him, ...line)) { a.play('light_flick', { at: tube.pos, vol: 0.6 }); tube.on = false; v.heroes[1].intensity = 0; yield 0.5; }
    away(); tube.on = true;
    yield* answering();
  }

  // ── 3. The desk ──
  let on = false, form = false;
  L.use({ at: [0.02, 0.8, -45], r: 0.3, first: 1, label: 'Put the headset on', when: () => rung && !on, act: () => { on = true; } });
  L.use({ at: [-0.5, 0.78, -45.12], r: 0.2, first: 1, label: 'Read the form', when: () => form, act: () => { form = 'read'; ui.read('retention'); } });
  let rung = false;
  const me = () => g.name.toUpperCase(), ear = (name, opt) => a.play(name, { bus: 'head', lp: 2000, ...opt }), hers = id => g.say(id, { bus: 'head', pan: 0.12 });

  /** What he said. You only have to press it. nag: what happens for as long as you do not. */
  function* mine(id, nag = () => hers('le_c_hello'), first = 20, then = 32) {
    const t = g.run(function* () { yield first; for (let i = 0; ; i++) { nag(i); yield then; } }, L);
    yield* g.ask([LINES[id][1]]);
    t.stop();
    yield g.say(id, { bus: 'head', as: me() });
  }

  function* answering() {
    gone(); waiting = false;
    g.checkpoint('desk', cp === 'desk');
    hero(g, 1, 60, 0xcfe6d6, [0.3, 2.9, -46.4], [-0.1, 0.6, -36], 0.3);
    board(1);
    yield 3.4;
    rung = true; g.todo('sit');
    o.board.show(['CALLS WAITING|1', 'UNITS AVAILABLE|0', '03:06'], 3);
    for (let i = 0; !on; i++) { o.screen.show(i % 2 ? ['', '', ' INCOMING CALL'] : ['', '', '! INCOMING CALL']); if (!(i % 2)) a.play('radio_blip', { at: o.glass, vol: 0.5 }); const t = g.time; yield () => on || g.time > t + 0.9; }
    g.did();
    o.headset.visible = false;
    a.play('cloth', { bus: 'head', vol: 0.5 });
    yield* o.sit();
    yield* call();
  }

  function* call() {
    let t = 11172, name = '', unit = '', rate = 1, held = null;                       // 03:06:12
    const draw = () => o.screen.show([`CALL|${hms(t)}`, name ? `CALLER|${name}` : 'CALLER|...', name ? 'FLAT 94 NIGHTJAR HOUSE' : '', '', 'UNITS AVAILABLE|0', unit, held === null ? '' : `!ON HOLD|${hms(g.time - held).slice(3)}`]);
    const clk = g.run(function* () { for (;;) { draw(); yield 1 / rate; t++; } }, L), later = s => { t = Math.max(t, s); draw(); };
    const noise = a.play('line_noise', { bus: 'head', loop: true, vol: 0.07 });
    const breathe = (vol, rate = 1.05) => a.play('breath_scared', { bus: 'head', loop: true, vol, rate, lp: 2600, pan: 0.12, fade: 0.6 });
    let breath = breathe(0.1);
    o.board.show(['CALLS WAITING|0', 'UNITS AVAILABLE|0', '03:06'], 3);
    yield 1.4;
    yield* mine('op_c_service'); yield 0.6; yield hers('le_c_police'); yield 0.3;
    yield* mine('op_c_name'); yield 0.5; yield hers('le_c_name'); name = 'L MARSH'; draw(); yield 0.6;
    yield* mine('op_c_alone'); yield 0.5; yield hers('le_c_doors'); yield 0.4;
    yield* mine('op_c_exactly'); yield 0.7; yield hers('le_c_yes'); yield 0.4;
    yield* mine('op_c_hide');
    yield 0.5; for (let i = 0; i < 5; i++) { a.any('step_carpet', 4, { bus: 'head', lp: 1600, vol: 0.2 }); yield 0.42; } ear('wardrobe_open', { vol: 0.25 }); yield 1.6; ear('wardrobe_close', { vol: 0.2 }); yield 1.2;
    yield hers('le_c_inside'); yield 0.5;
    later(11345);                                                                     // 03:09
    yield* mine('op_c_stay'); yield 0.7; yield hers('le_c_howlong'); unit = '!UNIT ASSIGNED|NONE'; draw(); yield 0.7;
    yield* mine('op_c_four', i => hers(i % 2 ? 'le_c_howlong' : 'le_c_hello'));
    yield 2.2;
    rate = 70; yield () => t > 11640; rate = 1;                                       // 03:14
    yield 1.4;
    yield hers('le_c_listening'); yield 1;
    yield* mine('op_c_hold', i => hers(i % 2 ? 'le_c_hello' : 'le_c_listening')); yield 0.3;
    yield hers('le_5_hold');
    a.play('line_click', { bus: 'head', vol: 0.5 }); breath.stop(0.02); noise.set({ vol: 0, t: 0.02 });
    held = g.time;
    const tune = a.play('mus_hold', { bus: 'head', loop: true, vol: 0.06, lp: 1500 });
    yield 7;
    yield* mine('op_c_thanks', () => {});
    held = null; tune.stop(0.02); a.play('line_click', { bus: 'head', vol: 0.5 }); noise.set({ vol: 0.07 }); breath = breathe(0.15, 1.18);
    yield 1.2; yield hers('le_c_loud'); yield 0.8;
    later(11716);
    yield* mine('op_c_knock');
    yield 1.6; ear('of_coat', { vol: 0.3 }); g.hear('somebody else, listening'); yield 4.2;
    later(11771);
    const knock = () => { g.hear('three knocks'); ear('knock_hard', { vol: 0.75, lp: 1700 }); };
    knock(); yield 2.8;
    yield g.say('of_police', { bus: 'head', vol: 0.6, lp: 1300 }); yield 1.4;
    breath.set({ vol: 0.06, t: 1 });
    yield hers('le_c_isthat');
    // it waits as long as you do
    yield* mine('op_c_thatllbe', i => (i % 2 ? hers('le_c_isthat') : knock()), 22, 26);
    clk.stop(); t = 11806; draw();                                                    // 03:16:46 → 03:17:09
    const count = g.run(function* () { for (; t < 11829; t++) { draw(); yield 1; } draw(); }, L);
    yield 1.4; ear('wardrobe_open', { vol: 0.3 });
    yield 1.3; for (let i = 0; i < 6; i++) { a.any('step_carpet', 4, { bus: 'head', lp: 1600, vol: 0.22 }); yield 0.5; }
    yield 0.5; g.hear('the chain'); ear('chain_on', { vol: 0.5, rate: 0.85 });
    yield 1.9; ear('door_unlock', { vol: 0.45 }); yield 1; g.hear('the front door'); ear('door_open', { vol: 0.5 });
    yield 3; yield hers('le_c_hello');
    yield 2.6; ear('of_step_1', { vol: 0.55 }); yield 0.95; ear('of_step_3', { vol: 0.65 }); breath.stop(0.05);
    yield 1.6; ear('door_close', { vol: 0.35 }); o.hers.visible = false;
    yield () => t >= 11829;
    count.stop();
    yield 1.4; ear('cloth', { vol: 0.4 }); ear('of_breath', { vol: 0.5, loop: true, fade: 1.2, lp: 2600 }); g.hear('breathing');
    yield 3;
    yield* g.ask(['HANG UP']);
    a.silence(0.01); a.play('hangup', { bus: 'head', vol: 0.6 });
    yield* logging();
  }

  // ── 4. The log ──
  function* logging() {
    g.checkpoint('log', cp === 'log');
    o.hers.visible = true;
    const sd = down(g), rows = ['INCIDENT|0317-94', `HANDLER|${me()}`, '03:06:12|CALL ANSWERED', '03:09:20|UNITS AVAILABLE: 0', '03:14:06|PLACED ON HOLD', '03:17:09|ENDED BY HANDLER', ...[[12, '03:19:40'], [7, '03:19:52'], [22, '03:20:15']].map(([n, t]) => `${t}|UNIT ${String(n).padStart(2, '0')} ${sd.includes(n) ? 'STOOD DOWN' : 'EN ROUTE'}`), '03:31:00|CALLER RANG BACK'];
    o.screen.show(['', '', ' CALL ENDED']); o.board.show(['CALLS WAITING|0', 'UNITS AVAILABLE|0', '03:17'], 3);
    yield cp === 'log' ? 1 : 3.4;
    g.tween(v.fx, 'fov', 45, 1.6); p.aim = { at: o.glass, speed: 3 };
    for (let i = 1; i <= rows.length; i++) { o.screen.show(rows.slice(0, i), 11); a.play('key_beep', { at: o.glass, vol: 0.16 }); yield i === 2 ? 2.6 : 0.95; }
    yield 1.2;
    o.screen.show([...rows, '!1 CALLER WAITING'], 11); o.board.show(['CALLS WAITING|1', 'UNITS AVAILABLE|0', '05:02'], 3);
    a.play('radio_blip', { at: o.glass, vol: 0.5 });
    yield 2;
    p.aim = null;
    const told = g.run(function* () { for (const id of ['op_5_meant', 'op_5_forty', 'op_5_book', 'op_5_voice', 'op_5_home']) { yield g.say(id); yield 1.5; } }, L);
    if (cp !== 'log') yield () => told.done;
    yield* g.ask(['Put the headset down.']);
    told.stop(); g.hush();
    g.tween(v.fx, 'fov', 62, 0.8);
    a.play('cloth', { bus: 'head', vol: 0.4 }); o.headset.visible = true;
    form = true;
    yield* o.stand();
    g.noBreath = false;
    const t0 = g.time;
    yield () => !ui.paper && (form === 'read' || gap(p.pos, SEAT) > 1.7 || g.time > t0 + 15);
    form = false;
    yield 1.6;
    yield* every();
  }

  // ── 5. Every phone in the room ──
  let inside = false, fake = false, after = false;
  const bells = { stop() {}, set() {} };
  function* every() {
    o.belts.forEach(q => { q.obj.visible = q.solid.on = false; }); L.navs.clear();
    Object.assign(bells, a.play('rings_many', { bus: 'sfx', loop: true, vol: 1.15, wet: 0.4 }));
    g.hear('every telephone in the room', 4);
    o.lit.show(['', '', '! 1 CALLER WAITING']); o.others.forEach(q => { q.s.visible = q.lamp.on = true; });
    v.fx.glitch = 0.5; over();
    him.think(function* () {}());
    him.pos.set(FAR.x, 0, FAR.z); him.yaw = him.toYaw = Math.PI; him.play('idle', { fade: 0 }); him.loops[0].set({ vol: 0.5 }); him.deaf = true;
    g.falsePause = () => behind();
    yield 1.8;
    up.cab.on = true; a.play('lift_ding', { at: V(14.6, 1.8, -43), vol: 1.6, ref: 5 }); g.run(up.move(1, 2.2), L);
    hero(g, 0, 260, 0xfff0d2, [16.4, 2.05, -43], [6, 0.2, -43], 0.3);              // across the carpet, as the doors open
    g.todo('lift');
    yield 2.4;
    him.awake = true; him.stare = false;
    him.sound('of_snap', { vol: 1, ref: 3 }); him.play('snap', { once: true, fade: 0.08 });
    yield 1.2;
    yield () => !fake;
    him.stare = after = true;
    him.think(chasing());
    yield () => inside;
    yield* riding();
  }
  const over = () => hero(g, 1, 110, 0xd6f0d8, [FAR.x + 0.4, 3.2, FAR.z - 1.5], [FAR.x, 0.9, FAR.z + 0.2], 0.5);      // where he stands
  function* chasing() {
    while (!inside) {
      him.go(p.pos, { speed: 3.55, near: 0.3, clip: 'stalk' });
      yield () => inside || !him.route || gap(him.pos, p.pos) < 0.95;
      if (!inside && gap(him.pos, p.pos) < 0.95) { him.take(); return; }
      yield 0.1;
    }
  }
  L.zone([15.05, -43.7, 16.5, -42.3], () => { if (up.open > 0.6) inside = true; }, { once: false });

  /** You have put them on hold. He comes to see. */
  function* behind() {
    const { x, z } = him.pos, { yaw, awake } = him, f = V(-Math.sin(p.yaw), 0, -Math.cos(p.yaw)), side = V(-f.z, 0, f.x), back = e => { fake &&= e.target.textContent !== 'Back to the call'; };
    const at = (d, s) => p.pos.clone().addScaledVector(f, d).addScaledVector(side, s).setY(0), open = q => L.ray(p.eye, q.clone().setY(1.7), s => s.wall) === Infinity;
    const from = [1, -1].find(s => open(at(2.4, s * 2.2))) ?? 1, d = [1, 0.8, 0.6].find(d => open(at(d, 0.35))) ?? 0.6;
    fake = p.frozen = true; p.look = g.input.enabled = false; g.input.unlock();
    bells.set({ vol: 0.1, lp: 500, t: 0.02 });                                         // on hold, the world stops. This has not
    const tune = a.play('mus_hold', { bus: 'head', loop: true, vol: 0.5, offset: 7 });
    ui.hold(true);
    ui.over.addEventListener('click', back);
    him.halt(); him.awake = false;
    him.pos.copy(at(2.4, from * 2.6));
    hero(g, 1, 40, INK, p.eye.clone().addScaledVector(side, -0.4), at(2, 0.3).setY(1.5), 0.7, 0.8);
    him.think(function* () { yield 1.5; yield him.go(at(d, 0.35), { speed: 0.7, straight: true, near: 0.05 }); him.play('idle'); yield him.turn(p.pos); yield 0.8; him.play('listen', { once: true, fade: 1 }); tune.stop(2.5); }());
    yield () => !fake || !ui.over.classList.contains('on');
    fake = false; over();
    ui.over.removeEventListener('click', back);
    ui.hold(false); tune.stop(0.02);
    him.halt(); him.pos.set(x, 0, z); him.yaw = him.toYaw = yaw; him.awake = awake; him.play('idle', { fade: 0 }); him.think(function* () {}());
    v.fx.glitch = 0.9;
    bells.set({ vol: 1.15, lp: 20000, t: 0.02 });
    p.frozen = false; p.look = g.input.enabled = true; g.input.end(); g.input.lock();
    if (after) { yield 1.2; if (!inside) him.think(chasing()); }
  }

  function* riding() {
    g.falsePause = null; g.did();
    p.frozen = true; p.aim = { at: V(14.4, 1.5, -43), speed: 6 };
    him.think(function* () { yield him.go({ x: 14.52, z: -43.32 }, { speed: 3.55, clip: 'stalk', near: 0.05 }); him.play('idle', { fade: 0.4 }); him.turn('e'); }());     // his ear comes to the glass
    g.run(up.move(0, 2), L); g.tween(v.heroes[0], 'intensity', 5, 1.4);
    yield 2.3;
    bells.set({ vol: 0.3, lp: 500, t: 0.4 });
    p.aim = null; p.frozen = false;
    yield 1.8;
    bells.stop(0.02);
    him.awake = false; him.think(function* () {}()); him.halt(); him.play('stand_listen', { once: true, fade: 0.5 });
    yield 3.4;
    g.hear('three knocks'); a.play('knock_metal', { at: V(14.8, 1.5, -43), vol: 0.8, ref: 3 });
    yield 3.2;
    const hum = a.play('lift_move', { bus: 'sfx', loop: true, vol: 0.7, fade: 1 });
    g.quake = 0.05; him.remove();
    yield 2.6;
    up.cab.kind = 'dying';
    yield 1.6;
    g.phone.dead = g.noLight = false; g.phone.clock = '03:16'; g.phone.signal = 1; g.phone.eta = null;
    a.play('interference', { bus: 'phone', vol: 0.25 });
    yield 2.4;
    hum.stop(1.6);
    yield g.fade(1, 1.6);
    g.goto(6);
  }

  L.start = at => {
    if (at === 'start') return arriving();
    v.fx.fade = 0; v.sky.intensity = 0.1;
    die();
    if (at === 'queue') { v.sky.intensity = 0.35; p.put(-5, 0, -29.8, -0.5); inn.open = inn.want = 0; him.pos.set(0, -60, 0); tunes(); return queueing(); }
    him.pos.set(0, -60, 0);
    if (at === 'desk') { p.put(0.35, 0, -43, 0.1); return answering(); }
    gone();
    p.put(SEAT.x, 0, SEAT.z, 0, -0.2);
    o.headset.visible = false;
    return function* () { yield* o.sit(0); yield* logging(); }();
  };
  o.day(0); v.sky.intensity = 0.05; v.fx.expo = 1.2;
  o.screen.show(['POSITION 14', '', '', 'READY']); board(14);
  return L;
}
