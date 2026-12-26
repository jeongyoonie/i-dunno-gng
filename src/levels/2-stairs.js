import * as THREE from 'three';
import { Level } from '../engine/world.js';
import { mat } from '../engine/materials.js';
import { char, prop } from '../engine/models.js';
import { U } from '../engine/render.js';
import { flat as gap } from '../actors/actor.js';
import { Held } from '../actors/held.js';
import { Neighbour } from '../actors/neighbour.js';
import { Officer, eta } from '../actors/officer.js';
import { clock, corridor9, DOOR94, landline, strip, wardrobe } from './nightjar.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), within = (r, q) => q.x > r.x0 && q.x < r.x1 && q.z > r.z0 && q.z < r.z1;

// The stairwell, north of the corridors. Storeys are numbered downwards from the ninth floor (0), H apart, and all built the same.
// Down from landing k: flight A along the west wall to a half landing, flight B back along the east wall to landing k + 1.
const H = 2.8, FIVE = 1, SEVEN = 2, TOP = -5, END = 8, NEAR = -23.66, FAR = -25.9;      // NEAR, FAR: where the flights meet the landings
const y = k => -k * H, F = y(FIVE);      // F: the floor of the fifth

export const stairs = {
  card: '“Stay where you are”', clock: '03:08', build,
};

function build(g, cp) {
  const L = new Level(g, { peels: true }), { audio: a, player: p, view: v, ui } = g;
  let phase = 0, laps = 0, net = 0, moved = false;      // phase: 0 nine, eight, seven · 1 seven for ever · 2 the dark · 3 five · 4 the peel
  L.space = 'corridor';

  // ── The ninth floor ──
  const tellies = [];
  let nine;
  const ninth = L.part(() => {
    nine = corridor9(L, { live: false });
    const home = L.door({ ...DOOR94, face: 'n', prop: 'front_door', w: 0.84, h: 2.03, num: '94', locked: 'never' });
    L.decal('knuckle_dents', DOOR94.x, 1.75, -0.17, 'n');
    let tried = 0;
    L.use({ at: home.at, r: 0.4, label: 'Go back in', act: () => { a.play('door_locked', { at: home.at, vol: 0.7 }); if (!tried++) g.run(function* () { yield 1.7; a.play('knock_soft', { at: V(0.6, 1.4, 0.1), vol: 1 }); g.hear('knocking, from inside'); }); } });
    L.prop('lift_doors', 1.55, -19.2, { face: 'w' });
    L.use({ at: [1.5, 1.5, -20.3], r: 0.16, label: 'Read the notice', act: () => ui.read('liftnotice') });
    for (const [i, x, z] of [[1, -0.35, -3.6], [2, 1.55, -5.6], [3, -0.35, -9.4], [1, 1.55, -11.4], [2, -0.35, -15.2], [3, 1.55, -17.2]]) {
      const s = Math.sign(x - 0.6), glow = new THREE.Mesh(new THREE.PlaneGeometry(0.78, 0.022), new THREE.MeshStandardMaterial({ color: 0, emissive: 0xffffff }));
      glow.position.set(x - s * 0.012, 0.014, z); glow.rotation.y = -s * Math.PI / 2;
      L.into.add(glow);
      tellies.push({ z, at: V(x + s * 1.6, 1.1, z), name: 'telly_' + i, rate: 0.95 + tellies.length * 0.02, light: L.light({ x: x - s * 0.14, y: 0.07, z, color: 0x9fb8ff, i: 0.22, d: 1.9, kind: 'tv', on: false, mesh: glow, glow: 1.4 }) });
    }
  });
  const pram = L.prop('pushchair', 0.95, -1.7, { live: true });
  /** Stand the pushchair somewhere. */
  const park = (x, h, z, yaw) => { pram.obj.position.set(x, h, z); pram.obj.rotation.y = yaw; Object.assign(pram.solid, { x0: x - 0.3, x1: x + 0.3, z0: z - 0.4, z1: z + 0.4, y0: h, y1: h + 1 }); };
  park(0.95, 0, -1.7, 0.35);

  // ── The stairs ──
  const lamps = [], metal = mat('metal_paint', { other: 'wall' });
  const bar = (p0, p1, w, h = w) => {
    const b = new THREE.BoxGeometry(w, h, p0.distanceTo(p1));
    b.setAttribute('color', new THREE.BufferAttribute(new Float32Array(72).fill(0.45), 3));
    b.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(V(0, 0, 1), p1.clone().sub(p0).normalize()));
    L.weld(metal, b.translate(...p0.clone().lerp(p1, 0.5).toArray()));
  };
  const rail = (p0, p1) => {
    const n = Math.ceil(Math.hypot(p1.x - p0.x, p1.z - p0.z) / 0.14);
    for (let i = 0; i <= n; i++) { const q = p0.clone().lerp(p1, i / n); bar(q, q.clone().setY(q.y + 1), i % n ? 0.014 : 0.036); }
    bar(p0.clone().setY(p0.y + 1), p1.clone().setY(p1.y + 1), 0.05, 0.03);
  };
  // Gloss paint to the height of a shoulder, all the way down, and the pipes in the corners
  const paint = (x, h, z, u, len, up = 0) => L.sheet('corridor', V(x, h + up, z), u, V(0, 1, 0), [0, len / 2, len], [0, 0.5, 1.27 - up], (_, b) => (b ? 0.95 : 0.6), { other: 'wall' }, (p, q) => [p, q + up]);
  const well = L.part(() => {
    for (let k = TOP; k <= END; k++) {
      const h = y(k), slab = (top, z0, z1) => L.box({ side: 'concrete', top: 'terrazzo' }, -1.1, top - 0.2, z0, 2.3, top, z1, { solid: false, floor: true, under: true, other: 'floor' });
      L.room({ x0: -1.1, z0: -27.4, x1: 2.3, z1: -22.16, y: h, h: H, wall: 'concrete', floor: null, ceil: null, skirt: null });
      slab(h, NEAR, -22.08); slab(h - 1.4, -27.4, FAR);
      L.stairs({ x0: -1.1, x1: 0.1, z0: FAR, z1: NEAR, y0: h - 1.4, y1: h });
      L.stairs({ x0: 1.1, x1: 2.3, z0: FAR, z1: NEAR, y0: h - 1.4, y1: h - H });
      rail(V(0.075, h, NEAR), V(0.075, h - 1.4, FAR)); rail(V(1.125, h - H, NEAR), V(1.125, h - 1.4, FAR));
      rail(V(0.075, h, NEAR + 0.03), V(1.125, h, NEAR + 0.03)); rail(V(0.075, h - 1.4, FAR - 0.03), V(1.125, h - 1.4, FAR - 0.03));
      if (k && k !== FIVE) { L.hole({ x: 0.6, z: -22.08, y: h, face: 'n', w: 0.94, h: 2.07 }); L.prop('fire_door', 1.06, -22.08, { y: h, face: 'n', solid: false }); L.solid(0.1, h, -22.1, 1.1, h + 2.05, -22, { wall: true }); }
      const land = NEAR + 22.16, half = FAR + 27.4, run = NEAR - FAR, W = V(0, 0, -1), Q = V(0, 0, 1), fall = -1.4 / run;
      paint(-1.096, h, -22.16, W, -land); paint(2.296, h, NEAR, Q, -land); paint(-1.096, h - 1.4, FAR, W, half); paint(2.296, h - 1.4, -27.4, Q, half); paint(-1.1, h - 1.4, -27.396, V(1, 0, 0), 3.4);
      paint(-1.096, h, NEAR, V(0, fall, -1), run, 0.2); paint(2.296, h - 1.4, FAR, V(0, fall, 1), run, 0.2);
      paint(2.3, h, -22.164, V(-1, 0, 0), 1.18); paint(0.08, h, -22.164, V(-1, 0, 0), 1.18);
      for (const [x, z, w] of [[2.23, -22.26, 0.1], [2.1, -22.22, 0.035], [-1.03, -27.3, 0.12]]) { bar(V(x, h, z), V(x, h + H, z), w); bar(V(x, h + 0.7, z), V(x, h + 0.76, z), w + 0.03); }
      const b = L.prop('bulkhead_light', 0.6, -22.16, { y: h + 2.34, face: 'n', solid: false });
      lamps.push(L.light({ x: 0.6, y: h + 2.3, z: -22.5, color: 0xffc98a, i: 3.4, d: 4.6, mesh: b.parts.lamp }));
    }
    L.solid(0.07, y(END) - 9, FAR, 1.13, 99, NEAR, { clear: true });       // the well, with rails all round it
  });
  const lamp = k => lamps[k - TOP];
  const roof = L.prop('gate_grille', 1.1, NEAR, { live: true });            // no way up from nine, nor later from five
  roof.obj.scale.x = 0.75;
  const gate = L.prop('gate_grille', -1.1, NEAR, { y: F, live: true, solid: false });      // no way down from five
  gate.obj.scale.x = 0.75;
  gate.solid = L.solid(-1.1, F, NEAR - 0.05, 0.1, F + 2.2, NEAR + 0.05, { clear: true, door: true });
  gate.solid.on = false;      // until there is a gate to see, this is the way down from eight
  /** 1 open, back against the wall. */
  const swingGate = (k, secs = 0) => { gate.solid.on = !k; g.tween(gate.obj.rotation, 'y', -k * Math.PI / 2, secs); };

  // What tells one storey from the next. Every seven is the same seven.
  const marks = (k, fn) => L.part(() => fn(y(k)));
  const number = (n, h) => L.sign(n, 1.7, h + 1.62, -22.17, 'n', { w: 0.62, h: 0.74, fg: '#cfc7b2', px: 256 });
  const own = [marks(0, h => { number('9', h); L.decal('notice_a', 0.02, h + 1.5, -22.165, 'n'); L.decal('leaves', -0.4, h, -22.7, 'u'); }), marks(1, h => { number('8', h); L.decal('stain_drip_2', 0.9, h - 1.4 + 1.6, -27.395, 's'); })];
  const five = marks(FIVE, h => { number('5', h); });
  const sevens = [-1, 0, 1, 2, 3, 4].map(k => marks(k, h => {
    number('7', h);
    L.decal('puddle', 0.75, h, -22.95, 'u', { w: 0.9, h: 1.1 }); L.decal('stain_damp', 0.75, h + H - 0.201, -22.9, 'd', { w: 1.3, h: 1.3 });
    L.decal('graffiti_tag', 0.7, h + 0.1, -27.395, 's');
    L.decal('stain_drip_1', 2.295, h - 0.1, -26.5, 'w', { w: 1.2, h: 2.2 }); L.decal('litter', 1.5, h - 1.4, -26.9, 'u'); L.decal('mould', -1.095, h + 2, -22.9, 'e', { w: 1.2, h: 1 });
  }));
  // Your own footprints, out of the puddle and on down: one more line of them on every landing. On the last landing somebody has gone up.
  const prints = [1, 2, 3].map(k => [0, 1, 2, 3, 4].map(j => L.decal('footprints_wet', -0.12 - j * 0.05, y(k), -22.86 - j * 0.13 % 0.31, 'u', { h: 1.5, rot: Math.PI / 2 + [0.1, 0.24, -0.04, 0.17, 0.3][j] })));
  const up = L.decal('footprints_wet', 1.62, y(SEVEN), -22.95, 'u', { h: 1.4, rot: -0.12 });
  const dress = () => {
    ninth.visible = !phase; pram.obj.visible = phase < 3; fifth.visible = gate.obj.visible = five.visible = phase > 1; up.visible = phase === 2;
    roof.obj.visible = phase !== 1; roof.obj.position.y = roof.solid.y0 = phase > 1 ? F : 0; roof.solid.y1 = roof.solid.y0 + 2.2;
    strips.forEach(([l, on]) => { l.on = on && phase > 1 && phase < 4; });
    own.forEach(o => { o.visible = !phase; });
    sevens.forEach((o, i) => { o.visible = i > 2 || (phase === 1); });
    prints.forEach((row, i) => row.forEach((o, j) => { o.visible = j < net + i - 1; }));
  };

  // ── The fifth floor ──
  const UP = F + 2.45, CURTAIN = -9.75, strips = [], places = [], E = Math.PI / 2;
  /** Somewhere off the corridor, drawn only while you can see into it. d: its front door. at: where he stands to knock. enter: where he goes when he lets himself in. */
  const place = (d, [x0, z0, x1, z1], at, enter, fn) => {
    const n = L.lights.length, r = { d, x0, z0, x1, z1, ...at, enter, part: L.part(fn) };
    r.lights = L.lights.slice(n).map(l => [l, l.on]);
    places.push(r);
    return r;
  };
  const paper = (key, x, h, z, face, label, look = 'notice_b') => { L.decal(look, x, h, z, face, { rot: face === 'u' ? 0.4 : 0.02 }); L.use({ at: [x, h, z], r: 0.15, label, act: () => { ui.read(key); } }); };
  const d5 = L.door({ x: 0.6, z: -22.08, y: F, face: 'n', prop: 'fire_door', w: 0.92, h: 2.05, locked: 'never' }), blue = L.light({ x: 0.6, y: F + 2.2, z: -20.5, color: 0x4a6cff, i: 0, d: 16, on: false });
  const lock = new THREE.Group(), steel = new THREE.MeshStandardMaterial({ color: 0x9a968a, metalness: 0.25, roughness: 0.45 }), hung = [];
  let d51, d53, his, f54, f52, dc, cupboard, cur, tel, ham, skin, safe, keys;
  const fifth = L.part(() => {
    const door = (num, x, z, o) => L.door({ x, z, y: F, face: x < 0 ? 'e' : 'w', prop: 'front_door', w: 0.84, h: 2.03, num, hinge: 'r', ...o }), W = -0.43, X = 1.63;
    L.room({ x0: -0.35, z0: -22, x1: 1.55, z1: -0.16, y: F, wall: 'corridor', floor: 'terrazzo', ceil: 'ceiling_tile', skirt: null });
    for (const [z, on, kind] of [[-3.2, true, 'tube'], [-8.8, false, 'tube'], [-14.2, true, 'dying'], [-19.6, false, 'tube']]) strips.push([strip(L, 0.6, UP, z, { kind, on: false, buzz: on }), on]);
    skin = L.part(() => {                        // what is on the walls comes off with them
      L.decal('exit_sign', 0.6, F + 2.28, -21.99, 's', { w: 0.34, h: 0.14 }); L.decal('notice_a', 1.545, F + 1.5, -20.9, 'w'); L.decal('stain_drip_2', -0.346, F + 1.7, -12.3, 'e');
      L.decal('stain_damp', 1.546, F + 1.9, -8.9, 'w'); L.decal('crack_2', 1.546, F + 1.5, -15.4, 'w'); L.decal('grime_edge', -0.346, F + 0.25, -6.4, 'e'); L.decal('hand_prints', -0.346, F + 1.2, -14.0 + 1.0, 'e', { w: 0.8, h: 0.8 });
      L.decal('litter', 1.1, F, -9.9, 'u'); L.decal('puddle', 0.2, F, -5.6, 'u', { w: 1, h: 1.2 }); L.decal('stain_damp', 0.6, UP - 0.001, -6.2, 'd');
      for (const [i, z] of [-21.2, -19.3, -17.4, -15.6].entries()) L.decal('footprints_wet', 0.5 - i * 0.12, F, z, 'u', { h: 1.7, rot: Math.PI + [0.05, 0.1, 0.04, 0.6][i] });      // somebody has come up, and gone in at 55
      L.sign('LAUNDRY', -0.346, F + 2.2, -18.5, 'e', { w: 0.6, h: 0.13 }); L.sign('CARETAKER', 0.6, F + 2.2, -0.164, 'n', { w: 0.7, h: 0.13 });
    });
    L.prop('bin_bag', 1.28, -16.2, { y: F }); L.prop('shoes', -0.12, -8.2, { y: F, yaw: 1.7, solid: false }); L.prop('radiator', 1.55, -7.4, { face: 'w', y: F + 0.5 }); L.prop('chair', 1.28, -1.6, { y: F, yaw: -0.6 });

    // two neighbours in their doorways, and his
    for (const z of [-3.6, -9.4]) L.room({ x0: -1.9, z0: z - 0.7, x1: -0.51, z1: z + 0.7, y: F, wall: 'wallpaper' });
    d51 = door('51', W, -3.6, { open: 1, locked: 'never' }); d53 = door('53', W, -9.4, { open: 1, locked: 'never' });
    his = place(door('55', W, -14.6, { locked: 'never' }), [-2.6, -15.6, -0.51, -13.6], { x: -0.95, z: -14.6, yaw: E }, null, () => { L.room({ x0: -2.6, z0: -15.6, x1: -0.51, z1: -13.6, y: F, wall: 'woodchip' }); });

    // 54: the music. Its bathroom has a hole in it
    L.hole({ x: 3.6, z: -8.64, y: F, face: 'n', w: 0.8, h: 1.15, jamb: 'brick' });
    f54 = place(door('54', X, -12, { open: 1 }), [1.71, -13.3, 4.1, -8.64], { x: 1, z: -12, yaw: E }, { x: 2.7, z: -12.1 }, () => {
      L.room({ x0: 1.71, z0: -13.3, x1: 3.6, z1: -11, y: F, wall: 'wallpaper' });
      L.room({ x0: 1.71, z0: -10.84, x1: 4.1, z1: -8.72, y: F, wall: 'tile_white', floor: 'lino', skirt: null });
      L.door({ x: 3, z: -10.92, y: F, face: 'n', open: 0.3 });
      const t = L.prop('hall_table', 3.42, -12.3, { y: F, face: 'w' }), b = L.prop('bulkhead_light', 2.55, -8.72, { y: F + 2.05, face: 'n', solid: false });
      paper('statement54', 3.4, t.box.max.y, -12.2, 'u', 'Read the letter');
      L.light({ x: 2.55, y: F + 2, z: -8.95, color: 0xd8e6c4, i: 4, d: 4.5, kind: 'tube', mesh: b.parts.lamp });
      L.prop('toilet', 2.08, -10.35, { y: F, face: 'e' }); L.prop('basin', 3.86, -10.3, { y: F, face: 'w' }); L.prop('mirror_cabinet', 4.1, -10.3, { y: F + 1.45, face: 'w', solid: false }); L.prop('shoes', 2.1, -11.3, { y: F, yaw: 0.5, solid: false });
      cur = L.prop('shower_curtain', 2.905, CURTAIN, { y: F, solid: false, live: true });
      cur.obj.scale.x = 1.49;
      L.decal('mould', 1.714, F + 1.9, -9.2, 'e'); L.decal('crack_1', 3.5, F + 1.7, -8.724, 'n'); L.decal('litter', 3.4, F, -9.1, 'u', { w: 0.9, h: 0.7 }); L.decal('stain_drip_1', 1.714, F + 1.6, -12.9, 'e');
      for (const [x, z] of [[3.25, -8.95], [3.8, -9.05], [3.95, -8.9]]) L.box('brick', x, F, z, x + 0.2, F + 0.07, z + 0.1, { solid: false });
      clock(L, 2.6, F + 1.95, -13.3, 's'); clock(L, 1.71, F + 1.9, -10.35, 'e');
    });

    // 52: a lamp in the hall, a hammer, a telephone
    f52 = place(door('52', X, -5.3, { locked: 'It’s locked.' }), [1.71, -8.64, 7.2, -2.2], { x: 1, z: -5.3, yaw: E }, { x: 4.2, z: -5.3 }, () => {
      L.room({ x0: 1.71, z0: -8.56, x1: 4.1, z1: -6.6, y: F, wall: 'tile_white', floor: 'lino', skirt: null });
      L.room({ x0: 1.71, z0: -6.44, x1: 3.2, z1: -4.2, y: F, wall: 'wallpaper' });
      L.room({ x0: 3.36, z0: -6.44, x1: 7.2, z1: -2.2, y: F, wall: 'wallpaper' });
      L.door({ x: 2.75, z: -6.52, y: F, face: 's', hinge: 'r' }); L.door({ x: 3.28, z: -5.3, y: F, face: 'w', open: 1 });
      const b = L.prop('bare_bulb', 3, -7.6, { y: UP, solid: false }), t = L.prop('hall_table', 1.9, -6.04, { y: F, face: 'e' }), lamp = L.prop('lamp', 1.93, -6.04, { y: t.box.max.y, solid: false });
      L.light({ x: 3, y: UP - 0.4, z: -7.6, color: 0xffd9a0, i: 1.6, d: 4.5, mesh: b.parts.bulb }); L.light({ x: 2.05, y: lamp.box.max.y + 0.05, z: -6, color: 0xffc98a, i: 0.8, d: 3.4 }); L.light({ x: 6.7, y: F + 1.9, z: -5.6, color: 0xffa050, i: 0.4, d: 4 });
      L.prop('bath', 2.1, -7.7, { y: F, yaw: E }); L.prop('toilet', 3.76, -7.2, { y: F, face: 'w' });
      const low = L.prop('coffee_table', 5.2, -4.7, { y: F }), side = L.prop('hall_table', 7.02, -3.7, { y: F, face: 'w' });
      L.prop('tv', 5, -6.1, { y: F, face: 's' }); L.prop('sofa', 5, -3.3, { y: F, face: 'n' }); L.prop('armchair', 6.5, -5.75, { y: F, yaw: -0.7 }); L.prop('shelves', 3.51, -2.8, { y: F, face: 'e' });
      L.prop('curtains', 7.2, -5.6, { y: F + 0.12, face: 'w', solid: false }); L.prop('picture', 4.4, -2.2, { y: F + 1.5, face: 'n', solid: false });
      ham = L.prop('hammer', 5.42, -4.68, { y: low.box.max.y, yaw: 0.5, live: true, solid: false });
      tel = landline(L, L.prop('landline', 7.02, -3.7, { y: side.box.max.y, face: 'w', live: true, solid: false }), { say: 'le_2_phone', cp: 'hammer', after: crossed });
      paper('statement52', 4.95, low.box.max.y, -4.68, 'u', 'Read the statement');
      L.hide({ at: [6.15, F + 0.7, -2.6], eye: [6.2, F + 0.72, -2.5], yaw: 0.4, range: 0.9, label: 'Hide behind the sofa', sound: 'cloth', tight: false, out: [6.4, -3] });
      L.decal('stain_damp', 5.5, F + 2, -6.435, 's'); L.decal('mould', 1.714, F + 2, -7.4, 'e'); L.decal('litter', 3.6, F, -8.1, 'u', { w: 0.9, h: 0.8 }); L.box('brick', 3.4, F, -8.3, 3.6, F + 0.07, -8.2, { solid: false });
      clock(L, 3.5, F + 1.95, -6.6, 'n'); clock(L, 3.2, F + 1.95, -4.7, 'w'); clock(L, 6.3, F + 1.95, -2.2, 'n');
    });
    f54.next = f52; f52.next = f54; f52.d.shut = true;

    // 56: a bedroom. The laundry
    place(door('56', X, -18.6, { open: 0.3 }), [1.71, -20.6, 5.4, -16.4], { x: 1, z: -18.6, yaw: E }, { x: 3.4, z: -18.4 }, () => {
      L.room({ x0: 1.71, z0: -20.6, x1: 5.4, z1: -16.4, y: F });
      L.prop('bed', 3.6, -20.05, { y: F, face: 'e' }); wardrobe(L, 5.08, -18, F); L.prop('chest_drawers', 2.6, -16.7, { y: F, face: 'n' }); L.prop('curtains', 4.2, -16.4, { y: F + 0.12, face: 'n', solid: false }); L.prop('laundry_basket', 2.05, -17, { y: F });
      const b = L.prop('bedside', 2.2, -20.35, { y: F }), pills = L.prop('pills', 2.2, -20.35, { y: b.box.max.y, live: true, solid: false });
      L.use({ at: pills.box.getCenter(V()), r: 0.18, label: 'Take the painkillers', when: () => pills.obj.visible && p.health < 0.99, act: () => { pills.obj.visible = false; p.health = 1; a.play('drawer', { at: pills.obj.position, vol: 0.5 }); } });
      L.light({ x: 4.2, y: F + 1.9, z: -16.9, color: 0xffa050, i: 0.7, d: 5, air: 0 });
      L.decal('stain_drip_1', 5.395, F + 1.7, -19.6, 'w'); L.decal('drawing', 1.714, F + 1.4, -17.4, 'e'); clock(L, 3.6, F + 1.9, -20.6, 's');
    });
    place(L.door({ x: W, z: -18.5, y: F, face: 'e', prop: 'fire_door', w: 0.92, h: 2.05 }), [-3.7, -20.3, -0.51, -16.9], { x: 0.15, z: -18.5, yaw: -E }, { x: -1.7, z: -18.3 }, () => {
      L.room({ x0: -3.7, z0: -20.3, x1: -0.51, z1: -16.9, y: F, wall: 'plasterboard', floor: 'lino', ceil: 'ceiling_tile', skirt: null });
      for (const z of [-17.35, -18, -18.65]) L.prop('washing_machine', -3.38, z, { y: F, face: 'e' });
      strip(L, -2.1, UP, -18.2, { along: 'x', kind: 'dying', i: 4, d: 6 });
      for (const [x, n] of [[-3.35, 0.86], [-2.34, 0.95]]) L.sheet('fabric_sheet', V(x, F + 0.25, -19.45), V(1, 0, 0), V(0, 1, 0), [0, n / 2, n], [0, 0.8, 1.66], () => 0.85, { side: THREE.DoubleSide });
      bar(V(-3.7, F + 1.92, -19.45), V(-0.51, F + 1.92, -19.45), 0.012);
      L.hide({ at: [-2.42, F + 1.1, -19.65], eye: [-2.42, F + 1.5, -19.85], yaw: Math.PI, range: 0.6, label: 'Hide behind the sheets', sound: 'cloth', tight: false });
      L.prop('laundry_basket', -1.1, -17.2, { y: F }); L.prop('ironing_board', -1.9, -17.15, { y: F });
      L.decal('puddle', -2.7, F, -18, 'u'); L.decal('mould', -3.694, F + 2, -19.8, 'e'); clock(L, -2, F + 1.95, -16.9, 'n');
    });

    // the caretaker's cupboard
    dc = L.door({ x: 0.6, z: -0.08, y: F, face: 'n', locked: 'It’s padlocked. The hasp is half rusted through.' });
    cupboard = place(dc, [-0.9, 0, 2.3, 2.2], { x: 0.6, z: -0.8, yaw: 0 }, { x: 0.6, z: 1 }, () => {
      L.room({ x0: -0.9, z0: 0, x1: 2.3, z1: 2.2, y: F, wall: 'plasterboard', floor: 'concrete_floor', skirt: null });
      const b = L.prop('bare_bulb', 0.9, 1.1, { y: UP, solid: false });
      L.light({ x: 0.9, y: UP - 0.4, z: 1.1, color: 0xffd9a0, i: 1.8, d: 5, mesh: b.parts.bulb });
      L.prop('shelves', -0.72, 1.2, { y: F, face: 'e' }); L.prop('toolbox', -0.1, 1.95, { y: F, yaw: 0.2 }); L.prop('trolley', 1.95, 0.6, { y: F }); L.prop('chair', 1.95, 1.75, { y: F, yaw: 2.4 }); L.prop('box', -0.5, 0.35, { y: F });
      safe = L.prop('key_safe', 0.9, 2.2, { y: F + 1.45, face: 'n', live: true, solid: false }); keys = L.prop('keys', 0.9, 2.13, { y: F + 1.36, live: true, solid: false });
      paper('complaints', 0.42, F + 1.45, 2.195, 'n', 'Read the caretaker’s book'); paper('safe', 0.9, F + 1.12, 2.195, 'n', 'Read what is scratched there', 'scratch_quiet');
      L.decal('notice_a', 1.5, F + 1.5, 2.195, 'n'); L.decal('calendar', -0.894, F + 1.5, 0.45, 'e'); clock(L, 1.35, F + 1.95, 2.2, 'n');
    });
    lock.position.set(0.3, F + 1.24, -0.125);
    for (const [m, x, h, z] of [[new THREE.BoxGeometry(0.13, 0.03, 0.008), 0, 0.045, 0.012], [new THREE.TorusGeometry(0.018, 0.005, 6, 12), 0, 0.028, -0.01], [new THREE.BoxGeometry(0.052, 0.048, 0.022), 0, 0, -0.01]]) { const o = new THREE.Mesh(m.translate(x, h, z), steel); o.castShadow = true; lock.add(o); }
    L.into.add(lock);

    // every receiver in the building, off its hook
    for (let i = 0; i < 12; i++) {
      const o = new THREE.Group(), n = 0.75 + i * 0.37 % 0.55, h = prop('landline').getObjectByName('landline__handset'), box = new THREE.Box3().setFromObject(h).getCenter(V());
      h.position.sub(box);
      const hook = new THREE.Group(); hook.position.y = -n - 0.1; hook.rotation.z = E; hook.add(h);
      o.add(hook, new THREE.Mesh(new THREE.CylinderGeometry(0.0035, 0.0035, n, 4).translate(0, -n / 2, 0), new THREE.MeshStandardMaterial({ color: 0x15120f, roughness: 0.5 })));
      o.position.set([0.05, 1.2, 0.5, 1.4, -0.15, 0.85][i % 6], UP, -1.4 - i * 1.72); o.visible = false;
      L.into.add(o); hung.push(o);
    }
  });

  // ── What there is to do there ──
  const pull = L.use({ at: [3.55, F + 1.2, CURTAIN], r: 0.4, hold: 1.1, label: 'Draw the curtain', when: () => !drawn, act: () => { draw(); } });
  const cloth = cur.parts.curtain, rail5 = L.solid(1.71, F, CURTAIN - 0.04, 4.1, F + 1.95, CURTAIN + 0.04, { clear: true, door: true });
  cloth.traverse(m => { if (m.isMesh) { m.material = Object.assign(m.material.clone(), { transparent: true, opacity: 0.6, side: THREE.DoubleSide }); m.castShadow = false; } });
  const draw = () => { drawn = true; rail5.on = false; a.play('cloth', { at: pull.at, vol: 0.7, rate: 0.7 }); g.tween(cloth.scale, 'x', 0.2, 0.5); };

  const arm = () => { ham.obj.visible = !p.hammer; };
  L.use({ at: ham.box.getCenter(V()), r: 0.2, label: 'Take the hammer', when: () => !p.hammer, act: () => { p.hammer = g.flags.hammer = true; arm(); a.play('pickup', { vol: 0.5 }); ui.note1(g.input.touch ? 'Hit swings it' : 'Click, or R, swings it'); } });
  L.use({ at: [1.72, F + 1.15, -5.3], r: 0.4, first: 1, label: 'Unlock the door', when: () => f52.d.locked && p.pos.x > 1.71, act: () => { f52.d.shut = f52.d.locked = false; a.play('door_unlock', { at: f52.d.at, vol: 0.7 }); } });
  // the padlock takes blows like anybody else
  const hasp = { pos: V(0.4, F, -0.3), hard: true, hp: 2, update() {}, struck() { a.play('locker', { at: dc.at, vol: 0.9, rate: 1.3 }); if (!--hasp.hp) broken(); } };
  const broken = () => { hasp.dead = true; lock.visible = false; dc.locked = false; a.play('chain_snap', { at: dc.at, vol: 0.8 }); L.officer?.spots.push(cupboard); };
  L.use({ at: [0.3, F + 1.24, -0.12], r: 0.2, first: 1, label: 'Hit the padlock', when: () => p.hammer && !hasp.dead, act: () => { g.input.edge.add('Mouse0'); } });

  const turns = [0, 0, 0], wheels = ['w1', 'w2', 'w3'].map(k => safe.parts[k]);
  let solved = false;
  // the case behind the wheels, cut down until they show: whole, it is a box that hangs in the way of the keys
  safe.parts.door.traverse(m => { const q = m.geometry?.attributes.position; for (let i = 0; i < q?.count; i++) if (Math.abs(q.getY(i)) > 0.05) q.setY(i, Math.sign(q.getY(i)) * 0.03); });
  wheels.forEach((w, i) => {
    const at = w.getWorldPosition(V());
    safe.parts.door.attach(w);
    L.use({ at, r: 0.012, dist: 1.1, label: () => `${['First', 'Second', 'Third'][i]} wheel: ${turns[i] % 10}`, when: () => !solved, act: () => {
      a.play('light_click', { at, vol: 0.6, rate: 1.4 });
      g.tween(w.rotation, 'x', -++turns[i] * Math.PI / 5, 0.12);
      if (turns.map(n => n % 10).join('') === '317') g.run(function* () { yield 0.35; solved = true; a.play('door_unlock', { at, vol: 0.8 }); g.tween(safe.parts.door.rotation, 'y', -1.9, 0.7); });
    } });
  });
  L.use({ at: [0.9, F + 1.4, 2.12], r: 0.14, dist: 1.2, label: 'Take the keys', when: () => solved && phase === 3, act: () => { L.tasks.forEach(t => t.stop()); g.did(); g.run(peel(), L); } });

  place(d5, [-1.1, -27.4, 2.3, -22.16], { x: 0.6, z: -21.4, yaw: Math.PI }, { x: 0.6, z: -22.9 }, () => {});      // the landing
  /** The place you have shut yourself into, if you have. */
  const shutIn = () => places.find(r => r !== his && r.d.want < 0.5 && within(r, p.pos));
  const show = () => {
    for (const r of places) {
      const on = phase > 2 && ((r.d.open > 0.01 && (r === cupboard || Math.abs(p.pos.z - r.d.z) < 4.5)) || within(r, p.pos) || (!!r.next && within(r.next, p.pos)));      // past that a doorway shows you its own jamb
      r.part.visible = on;
      for (const [l, lit] of r.lights) l.on = on && lit && phase === 3;
    }
    for (const b of L.actors) if (b.obj) b.obj.visible = !places.some(r => !r.part.visible && within(r, b.pos));
    if (phase === 3) v.heroes[0].intensity = f52.part.visible ? 30 : 0;
  };

  // Somebody below, on the other side of the well. Two and a half storeys: any further down and the landings hide the head.
  const twin = char('you'), you = twin.obj, body = new THREE.AnimationMixer(you), [stand, walk] = ['stand', 'walk'].map(n => body.clipAction(twin.clips[n]).play());
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.05, 8, 6), new THREE.MeshBasicMaterial({ color: new THREE.Color(30, 34, 40), fog: false }));
  const glare = new THREE.Sprite(new THREE.SpriteMaterial({ map: v.fl.map, color: new THREE.Color(1.3, 1.5, 1.8), blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
  glare.scale.setScalar(1.3); bulb.add(glare);
  let below = 0, trod = 0, pace = 0;
  L.group.add(you, bulb);
  const mirror = dt => {
    const s = v.heroes[0], on = below > 0;
    you.visible = on; bulb.visible = on && p.light;
    if (!on) { if (phase < 3) s.intensity = 0; return; }
    you.position.set(1.2 - p.pos.x, p.pos.y - 2.5 * H, NEAR + FAR - p.pos.z); you.rotation.y = p.yaw;
    pace += ((p.moving ? Math.hypot(p.vel.x, p.vel.z) : 0) - pace) * Math.min(1, dt * 8);
    const w = Math.min(1, pace), f = V(Math.sin(p.yaw), 0, Math.cos(p.yaw));
    stand.setEffectiveWeight(1 - w); walk.setEffectiveWeight(w).setEffectiveTimeScale(pace / twin.clips.walk.userData.speed); body.update(dt);
    bulb.position.copy(you.position).addScaledVector(f, 0.34).setY(you.position.y + 1.34);
    s.position.copy(bulb.position).addScaledVector(f, 0.06); s.target.position.copy(s.position).add(f.setY(Math.tan(-p.pitch))); s.target.updateMatrixWorld();
    s.color.set(0xdfe8ff); s.angle = 0.6; s.penumbra = 0.7; s.intensity = p.light ? 60 : 0;
    if ((trod += p.moving ? Math.hypot(p.vel.x, p.vel.z) * dt : 0) > 0.74) { trod = 0; a.any('step_concrete', 4, { at: you.position.clone(), vol: 0.7, ref: 4, delay: 0.09 }); }
  };

  // The lamp you are nearest to is the one that throws the shadows of the rails
  const key = Object.assign(v.heroes[1], { angle: 1.12, penumbra: 0.9, distance: 14 });
  let keyY = 99;
  key.color.set(0xffc98a);
  const rails = (dt, on) => {
    const n = Math.min(END, Math.max(TOP, Math.round(-p.pos.y / H))), want = y(n) + 2.24, here = Math.abs(want - keyY) < 0.1;
    if (!here && key.intensity < 0.5) { keyY = want; key.position.set(0.6, want, -22.56); key.target.position.set(0.6, want - 1.9, -25.6); key.target.updateMatrixWorld(); }
    key.intensity += ((on && here ? 15 * lamp(n).k : 0) - key.intensity) * Math.min(1, dt * 7);
    for (const l of lamps) l.i = Math.abs(l.pos.y - keyY) < 0.2 ? 3.4 - 2 * Math.min(1, key.intensity / 15) : 3.4;
  };

  /** Moves the player, and all they could see that is not the building, n storeys up. Nothing in the picture may change. */
  L.slip = n => {
    const dy = n * H, was = lamps.map(l => l.fade);
    p.pos.y += dy; U.drift.value += dy; keyY += dy; key.position.y += dy; key.target.position.y += dy; key.target.updateMatrixWorld();
    lamps.forEach((l, i) => { l.fade = was[i + n] ?? 0; });
    v.points.forEach(q => { const i = lamps.indexOf(q.userData.l); if (i >= 0) q.userData.l = lamps[i - n] ?? null; });
    L.actors.forEach(b => { b.pos.y += dy; });
    park(pram.obj.position.x, pram.obj.position.y + dy, pram.obj.position.z, pram.obj.rotation.y);
    net += n;
    dress();
  };

  // One thing wrong for each lap, put there while nobody can see it.
  let glass;
  const wrong = [null,
    () => L.unseen(V(-0.62, y(SEVEN) + 0.6, -22.75), () => park(-0.62, y(SEVEN), -22.75, 2.3)),
    () => { const n = glass = new Neighbour(L, 'c', { x: 0.59, y: y(SEVEN), z: -21.62, yaw: Math.PI, scream: false, says: ['n4_floor'] }); n.busy = true; },
    () => { p.echo = 1; },
    () => { below = 1; },
  ];

  const area = () => (p.pos.z < -22.1 ? 'stairs' : phase > 2 && places.some(r => within(r, p.pos)) ? 'flat' : 'corridor');
  L.tick = dt => {
    const at = area(), { x, z } = p.pos, h = p.pos.y;
    if (at !== L.space && phase < 4) { L.space = at; a.space(at); g.bed('amb_' + at, 0.45, 2); }
    v.scene.fog.density += ((at === 'stairs' ? 0.095 : 0.04) - v.scene.fog.density) * Math.min(1, dt * 1.5);
    const down = (NEAR - z) / (NEAR - FAR), k = Math.floor(-h / H + 0.02);
    if (phase < 2 && x < 0.1 && down > 0 && down < 1 && ((k === SEVEN && down > 0.6) || (phase && k === FIVE && down < 0.4))) {
      const n = k === SEVEN ? 1 : -1;
      phase = 1;
      L.slip(n);
      if (!moved) { moved = true; wrong[laps + 1]?.(); }      // after the slip, or it goes up with everything else
    }
    if (moved && z > NEAR && Math.abs(h - y(SEVEN)) < 0.2) { moved = false; laps++; }
    mirror(dt); rails(dt, at === 'stairs' && phase < 3);
    for (const d of [nine.doors.stairs, d5]) if (d.want && phase < 4 && p.pos.distanceTo(d.at) > 2.5 && !L.actors.some(b => b.pos.distanceTo(d.at) < 2)) d.set(0, { speed: 1 });       // further than an arm can open it from
    if (held && !met) held.queue = held.state === 'idle' && !(within(f54, p.pos) && p.pos.z > -10.9);      // it hears nobody through the wall until you have been in there
    if (held && !drawn && held.pos.z < CURTAIN && within(f54, held.pos)) draw(1);
    show();
  };

  function* ninthFloor() {
    p.put(0.6, 0, -1.05, 0, 0);
    nine.lights.forEach((l, i) => { l.on = !i; });
    g.bed('amb_corridor', 0.45);
    for (const t of tellies) { t.light.on = true; t.snd = a.play(t.name, { at: t.at, vol: 0.16, rate: t.rate, loop: true, ref: 2, lp: 1500, offset: t.z * -3 }); }
    const turned = g.run(function* () { for (;;) { yield; for (const t of tellies) if (!t.up && p.pos.z < t.z + 0.5) { t.up = true; t.snd.set({ vol: 0.85, t: 0.5 }); t.light.i = 0.8; } } });
    yield g.fade(0, 2);
    yield 0.6;
    g.todo('stairs');
    g.say('op_2_stairs');
    yield* g.wait(() => p.pos.z < -22.3, ['op_2_stairs'], 17);
    g.did();
    yield () => !nine.doors.stairs.want;
    turned.stop();
    for (const t of tellies) { t.snd.stop(0.03); t.light.on = false; }       // all of them, at once
    nine.lights[0].on = false;
    yield* descent();
  }

  function* descent() {
    g.checkpoint('stairs', cp === 'stairs');
    yield 1.2;
    g.todo('down');
    yield g.say('op_2_down');
    const until = n => g.wait(() => laps >= n, ['op_2_down', 'op_2_nearly'], 18);
    yield* until(1);
    yield 0.8;
    g.say('op_2_nearly');
    yield* until(3);
    yield 0.5;
    yield g.say('op_2_floor');
    yield* g.ask(['Seven.', "Seven. It's been seven for a while."], { time: 25 });
    yield 2.2;
    g.say('op_2_nearly');
    yield* until(5);
    yield* theDark();
  }

  // The dark comes up the stairs with music in it. She says down; up is the way out.
  function* theDark() {
    g.checkpoint('dark', true);
    phase = 2; below = p.echo = 0;
    dress(); swingGate(1);
    const at = V(0.6, y(END), -24.8), rise = (y(SEVEN) - y(END)) / 25, tune = a.play('mus_hold', { at, loop: true, vol: 1.3, ref: 3, roll: 1 });
    const talk = g.run(function* () { yield 3; g.say('op_2_nearly'); yield 9; g.say('op_2_down'); }, L);
    for (let climbing = false; p.pos.y < F - 0.15 || p.pos.z < NEAR + 0.6;) {
      yield;
      at.y += rise * g.dt;
      const left = p.pos.y - at.y, out = lamps.find(l => l.on && l.pos.y < at.y + 3.5);
      if (out) { out.on = false; a.play('light_pop', { at: out.pos, vol: 1, ref: 4 }); }
      g.lightHealth = Math.min(1, Math.max(0.12, left / 3.5));
      g.scare = Math.max(g.scare, 1 - left / 10);
      if (!climbing && p.pos.y > y(SEVEN) + 0.5) { climbing = true; talk.stop(); g.say('op_2_nearly2', { cut: true }); }
      if (left < 0.3) { g.die(function* () { p.light = false; a.play('held_attack', { bus: 'head', vol: 0.9 }); yield 0.6; }()); return; }
    }
    g.lightHealth = 1;
    settle(0.3);
    a.play('door_metal_close', { at: V(-0.5, F + 1, NEAR), vol: 1.1 });
    tune.stop(5);
    yield 1.4;
    yield* fifthFloor();
  }

  // ── The fifth floor ──
  const rows = [];
  let held, met = false, drawn = false;
  /** As you find it. */
  const settle = (secs = 0) => {
    phase = 3;
    dress(); swingGate(0, secs); arm();
    for (let k = SEVEN; k <= END; k++) lamp(k).on = false;
    glass?.remove();
    d5.locked = false;
    L.actors.push(hasp);
    held = new Held(L, { x: 2.35, y: F, z: -9.2, face: 'n' });
    for (const [kind, z, says] of [['a', -3.6, ['n1_telly', 'n3_involved']], ['b', -9.4, ['n5_up', 'n2_rung']]]) rows.push(new Neighbour(L, kind, { x: -0.72, y: F, z, face: 'e', says }));
    L.screamed = n => { if (held.dead || held.state !== 'idle') return; held.heardAt = { x: n.pos.x, z: n.pos.z }; held.heardT = g.time; held.think(held.hunt()); };
    L.snore = a.play('of_breath', { at: V(-0.9, F + 1.6, -14.6), loop: true, vol: 0.9, ref: 0.9 });
    a.play('washer', { at: V(-3.4, F + 0.5, -18), loop: true, vol: 0.4, ref: 1 });
    const s = v.heroes[0];                       // the lamp in the hall of 52, for the shadow it throws
    s.color.set(0xffc98a); s.angle = 0.5; s.penumbra = 0.3; s.position.set(1.93, F + 1.3, -6.04); s.target.position.set(7.2, F + 1.35, -3.6); s.target.updateMatrixWorld();
    // whoever is first in the queue hears that it is somebody's turn
    g.run(function* () {
      yield () => tel.state === 'talking';
      met = held.queue = true;
      yield 2.5;
      yield () => held.state === 'idle';
      held.think(function* () {
        for (const [x, z] of [[3.6, -9.1], [3.6, -7.9], [2.75, -7], [2.75, -6], [3.42, -5.35]]) yield held.go({ x, z }, { speed: 1.15, straight: true });
        held.play('idle'); held.turn('e');
      });
    }, L);
  };

  function* fifthFloor() {
    g.checkpoint('five', cp === 'five');
    yield 0.8;
    g.todo('keys');
    g.say('op_2_five');
    g.run(function* () { yield () => rows.some(n => n.pos.distanceTo(p.pos) < 7 && L.seen(n.headAt)); g.say('op_2_lightat'); }, L);
    g.run(function* () { yield () => p.pos.z > -16 && p.pos.x < 1.6 && g.time > g.freeAt; g.say('op_2_music'); }, L);
    g.run(function* () { for (let t = g.time; tel.state === 'quiet';) { yield; if (p.pos.x < 1.6 && g.time > Math.max(t, g.freeAt) + 22) { g.say('op_2_five'); t = g.time; } } }, L);
    let t = 0;
    yield () => p.hammer || (t += p.pos.x > 3.4 && within(f52, p.pos) ? g.dt : 0) > 20;
    yield 1.6;
    tel.ring();
  }

  // Afterwards. It wants the phone, and she will not stop talking
  function* crossed() {
    held.queue = false; held.home = { x: 6.45, z: -3.7 };
    held.think(function* () { yield held.go(held.home, { speed: 0.6 }); held.play('idle'); });
    L.unseen(V(-0.12, F + 1.3, -5.3), () => { rows[1].pos.set(-0.12, F, -5.3); });       // outside your door
    yield 0.4;
    yield g.say('op_2_crossed');
    const t = g.time;
    yield () => held.dead || (held.state === 'idle' && g.time > t + 4) || g.time > t + 45;
    yield 1.4;
    yield g.say('op_2_unit');
    yield 0.4;
    g.todo('stay');
    yield g.say('op_c_stay');
    yield* g.ask(['How long?'], { time: 9 });
    yield 0.3;
    yield g.say('op_c_four');
    eta(g, 4, () => g.run(visit(), L));
    yield () => g.phone.eta < 1.4;
    g.say('op_c_knock');
  }

  // Zero. He knocks at the door you are behind. If you are behind none, he knocks at his own, from the inside.
  function* visit() {
    const at = shutIn() ?? his, o = new Officer(L, { x: his.x, y: F, z: his.z, yaw: E }), still = () => at === his || shutIn() === at;
    o.deaf = true;
    L.snore.stop(1);
    o.think(function* () {
      if (at !== his) {
        his.d.set(1, { speed: 0.5 });
        yield 1.5;
        const there = o.go(at, { speed: 0.85 });
        yield () => there() || !still();
        o.halt(); o.play('idle');
      }
      if (still()) {
        let over = false;
        yield o.turn(at.yaw);
        at.d.on.open = () => { if (p.focus === at.d.use) o.take(); };
        if (at === his) his.d.locked = false;
        yield* o.knock();
        yield 0.8;
        yield g.say('of_police', { at: at.d.at, lp: 1500 });
        g.run(function* () {
          yield* g.ask(['Is that them?'], { time: 6 });
          if (!over) yield g.say('op_c_thatllbe');
          if (!over) g.todo('door');
          yield* g.wait(() => over, ['op_2_officer', 'op_2_open'], 7);
        }, L);
        const t = g.time;
        yield () => !still() || g.time > t + 25;
        over = true; at.d.on.open = null;
      }
      // nobody has opened. He lets himself in
      f52.d.shut = f52.d.locked = false;
      o.deaf = false;
      g.todo('keys');
      if (still()) { at.d.set(1, { speed: 0.5 }); yield 2; }
      const all = places.filter(r => r.enter && !(r === cupboard && dc.locked));
      o.at = Math.max(0, all.indexOf(at));
      o.rounds(all);
    });
  }

  // ── The peel. Keys in hand ──
  function* peel() {
    g.checkpoint('keys', cp === 'keys');
    phase = 4;
    g.hush(); a.silence(0.04);
    a.play('power_down', { bus: 'head', vol: 0.7 });
    g.lightHealth = 0; g.phone.eta = null; v.heroes[0].intensity = 0;
    [...L.actors].forEach(b => b.remove?.());
    dress(); swingGate(0);
    hasp.dead = solved = true; lock.visible = keys.obj.visible = skin.visible = false; safe.parts.door.rotation.y = -1.9;
    for (const d of L.doors) if (d.y === F) Object.assign(d, { open: +(d === d5 || d === dc), want: +(d === d5 || d === dc), locked: 'never', on: {} });
    for (let k = SEVEN; k <= END; k++) lamp(k).on = false;
    const o = new Officer(L, { x: -1.3, y: F, z: his.z, face: 'e' }), front = V(0.6, F + 1.2, -22);
    o.deaf = true;
    p.stamina = 1;
    yield 1.5;
    g.tween(g, 'lightHealth', 1, 0.5);
    const t0 = g.time, siren = a.play('siren_melt', { bus: 'amb', vol: 0.9, lp: 2400 }), murmur = a.play('whispers', { at: V(0.6, F + 1.5, -9), loop: true, vol: 0.5, ref: 2, fade: 3 });
    a.play('peel', { at: V(0.6, F + 1.3, -14), vol: 1.1, ref: 5 });
    g.bed('amb_other', 0.6, 4);
    U.shiftAt.value.copy(front);
    blue.on = true;
    g.run(function* () {
      for (let t = 0, wave = 0; ; t = g.time - t0) {
        U.shift.value = Math.min(1, t / 9);
        blue.i = 18 * Math.max(0, Math.sin(wave += g.dt * Math.max(1.5, 8 - t * 0.6))) ** 3;      // the siren's light, running down
        hung.forEach((h, i) => { h.visible = U.shift.value * 46 > h.position.distanceTo(front) + 2; h.rotation.set(Math.sin(t * 1.7 + i) * 0.05, i, Math.sin(t * 2.1 + i * 2) * 0.07); });
        yield;
      }
    }, L);
    yield 0.8;
    g.todo('run');
    yield () => p.pos.z < -8.5 || g.time > t0 + 13;
    siren.stop(0.3); murmur.stop(0.1); g.bed(null);
    yield () => p.pos.z < -11.2 || g.time > t0 + 16;
    // he did not knock
    const s = v.heroes[0];
    s.color.set(0xdfe8ff); s.angle = 0.7; s.penumbra = 0.4; s.position.set(-2.4, F + 2, -14.8); s.target.position.set(1.5, F + 0.9, -14.5); s.target.updateMatrixWorld(); s.intensity = 40;
    o.awake = true; o.eyes = 1;
    his.d.set(1, { speed: 9 });
    g.sting('sting_scrape', 0.9); g.quake = 0.3; g.tween(g, 'quake', 0, 1.2); v.fx.glitch = 0.7;
    a.play('mus_chase', { bus: 'mus', loop: true, vol: 0.6 }); g.bed('amb_other', 0.5, 0.5);
    g.say('op_2_run', { cut: true });
    let away = false, loose = false;
    g.run(function* () { yield () => loose && !away && gap(o.pos, p.pos) < 0.95 && L.sees(o.headAt, p.eye); o.take(); }, L);
    g.run(function* () {
      yield o.go({ x: -0.42, z: his.z }, { speed: 4, near: 0.05, straight: true, clip: 'stalk' });      // out into the doorway, in plain view
      o.sound('of_snap', { vol: 1, ref: 2.5 });
      o.play('snap', { once: true, fade: 0.08 });
      const t = g.time;
      yield () => p.pos.z < his.z - 1.2 || g.time > t + 2;      // whoever runs gets past him, even after a second's fright
      loose = true;
      o.go(p.pos, { speed: 3.4, near: 0.4, clip: 'stalk' });
      yield () => p.pos.z < -22.55;
      d5.set(0, { speed: 7 });
      yield o.go({ x: 0.6, z: -21.6 }, { speed: 3.4, clip: 'stalk' });
      o.play('idle'); o.turn('n');
      yield 4.6;                                 // only this door stops him, and not for long
      d5.set(1, { speed: 0.9 });
      yield 0.8;
      o.go(p.pos, { speed: 0.9, near: 0.4 });
    }, L);
    yield () => p.pos.z < -22.4;
    g.did(); g.todo('gate');
    let open = false;
    const use = L.use({ at: [-0.45, F + 1.05, NEAR], r: 0.4, dist: 1.7, hold: 3, label: 'Unlock the gate', when: () => !open, act: () => { open = true; } });
    for (const slip of [1, 1.6]) {               // your hands are shaking
      yield () => open || (p.focus === use && p.press > slip);
      if (!open) { p.press -= 0.7; a.play('door_locked', { at: use.at, vol: 0.5, rate: 1.4 }); }
    }
    yield () => open;
    g.did(); g.todo('down');
    a.play('door_unlock', { at: use.at, vol: 0.9 }); a.play('door_metal_open', { at: use.at, vol: 0.8 });
    swingGate(1, 0.35);
    yield () => p.pos.z < NEAR - 0.4 && p.pos.y < F - 0.1;
    away = true;
    swingGate(0, 0.25);
    a.play('door_metal_close', { at: use.at, vol: 1.2 });
    yield () => p.pos.y < F - 1.2;
    yield g.fade(1, 1.2);
    g.goto(3);
  }

  L.start = at => {
    p.light = true;
    if (at !== 'start') { v.fx.fade = 0; nine.lights.forEach(l => { l.on = false; }); }
    L.quiet = at === 'keys';
    if (at === 'dark') { phase = 1; laps = 5; p.put(0.6, y(SEVEN), -22.95, 0, -0.1); return theDark(); }
    if (at === 'five') { settle(); p.put(0.6, F, -22.75, Math.PI); return fifthFloor(); }
    if (at === 'hammer') { settle(); draw(); p.put(6.4, F, -3.72, -E, -0.3); return tel.talk(true); }
    if (at === 'keys') { p.put(0.9, F, 1.3, Math.PI); return peel(); }
    dress();
    if (at === 'stairs') { p.put(0.6, 0, -22.95, 0, -0.1); return descent(); }
    return ninthFloor();
  };
  nine.doors.stairs.locked = false;
  return L;
}
