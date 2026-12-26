import * as THREE from 'three';
import { YAW } from '../engine/world.js';

// Nightjar House, ninth floor. x east, z south. Flat 94's front door is at (0.6, 0) and looks north down the whole corridor.
export const DOOR94 = { x: 0.6, z: -0.08 };

/** Any clock in the building. They all say the same. */
export function clock(L, x, y, z, face, h = 3, m = 17) {
  const a = Math.PI * 2;
  L.decal('clock_face', x + Math.sin(YAW[face]) * 0.015, y, z + Math.cos(YAW[face]) * 0.015, face);
  return L.prop('clock', x, z, { y, face, solid: false, pose: ({ hour, minute }) => { if (hour) hour.rotation.z = -a * (h % 12 + m / 60) / 12; if (minute) minute.rotation.z = -a * m / 60; } });
}

/** A ceiling strip light and the lamp in it. */
export function strip(L, x, y, z, { along = 'z', kind = 'tube', i = 5.5, d = 8.5, color = 0xd6f0d8, on = true, buzz = true } = {}) {
  const p = L.prop('strip_light', x, z, { y, yaw: along === 'z' ? Math.PI / 2 : 0, solid: false });
  return L.light({ x, y: y - 0.16, z, color, i, d, kind, on, mesh: p.parts.tube, buzz });
}

/**
 * A phone that rings until you pick it up, and then it is Leah. tel: a live landline prop. say: her line. cp: the checkpoint you get for answering.
 * after: the scene that follows. Returns {state: quiet | ringing | talking | over, ring(), talk()}.
 */
export function landline(L, tel, { say, cp, after }) {
  const { g } = L, { audio: a, player: p } = g, at = tel.box.getCenter(new THREE.Vector3()), t = { state: 'quiet' }, ear = { bus: 'head', pan: 0.5 };
  t.ring = () => { t.state = 'ringing'; t.bell = a.play('ring_land', { at, loop: true, vol: 1, ref: 2.6 }); g.hear('a telephone'); };
  t.talk = function* (again) {
    t.state = 'talking';
    t.bell?.stop(0.02);
    p.frozen = true; tel.parts.handset.visible = false;
    a.play('pickup', { ...ear, vol: 0.5 });
    const line = a.play('line_noise', { ...ear, loop: true, vol: 0.07 });
    g.checkpoint(cp, again);
    yield 1;
    yield g.say(say, ear);
    g.flags.leah = true;
    yield 0.3;
    line.stop(0.02);
    a.play('line_click', { ...ear, vol: 0.5 });
    const tone = a.play('dial_tone', { ...ear, loop: true, vol: 0.12 });
    yield 1.5;
    tone.stop(0.02);
    a.play('hangup', { at, vol: 0.6 });
    p.frozen = false; tel.parts.handset.visible = true;
    t.state = 'over';
    yield* after();
  };
  L.use({ at, r: 0.2, label: 'Answer the phone', when: () => t.state === 'ringing', act: () => t.talk() });
  return t;
}

/** A wardrobe facing west with room in it for one. .swing(secs): its doors open and shut. .hide: as from L.hide. */
export function wardrobe(L, x, z, y = 0) {
  const { g } = L, w = L.prop('wardrobe', x, z, { y, face: 'w', live: true }), doors = ['door_l', 'door_r'].map(k => w.parts[k]);
  const set = k => doors.forEach((d, i) => { if (d) d.rotation.y = (i ? 1 : -1) * k * 1.7; });
  w.swing = secs => g.run(function* () { for (const t0 = g.time; g.time < t0 + secs;) { set(Math.min(1, Math.sin((g.time - t0) / secs * Math.PI) * 1.6)); yield; } set(0); }, L);
  w.hide = L.hide({
    at: [x - 0.33, y + 1.1, z + 0.25], eye: [x - 0.04, y + 1.42, z + 0.3], yaw: Math.PI / 2, range: 0.5, label: 'Hide in the wardrobe', sound: 'wardrobe_open', soundOut: 'wardrobe_open', out: [x - 0.78, z],
    enter: () => { w.swing(0.9); }, leave: () => { w.swing(1); },
  });
  return w;
}

/** The ninth-floor corridor, 1.9 m wide and 22 long. Returns its lights (nearest 94 first) and doors. */
export function corridor9(L, { live = true } = {}) {
  const x0 = -0.35, x1 = 1.55, z0 = -22;
  L.room({ x0, z0, x1, z1: -0.16, wall: 'corridor', floor: 'terrazzo', ceil: 'ceiling_tile', skirt: null });
  const lights = [-3.4, -8.8, -14.2, -19.6].map(z => strip(L, 0.6, 2.45, z));
  const doors = {};
  for (const [n, x, z] of [['93', x0, -3.6], ['92', x0, -9.4], ['91', x0, -15.2], ['95', x1, -5.6], ['96', x1, -11.4], ['97', x1, -17.2]]) {
    const face = x === x0 ? 'e' : 'w', out = x === x0 ? -0.08 : 0.08;
    doors[n] = L.door({ x: x + out, z, face, prop: 'front_door', w: 0.84, h: 2.03, num: n, locked: 'never', hinge: 'r' });
  }
  doors.stairs = L.door({ x: 0.6, z: z0 - 0.08, face: 's', prop: 'fire_door', w: 0.92, h: 2.05, locked: 'never' });
  L.decal('exit_sign', 0.6, 2.28, z0 + 0.01, 's', { w: 0.34, h: 0.14 });
  L.decal('notice_lift', x1 - 0.005, 1.5, -20.3, 'w');
  L.decal('stain_drip_1', x0 + 0.004, 1.7, -6.9, 'e'); L.decal('stain_damp', x1 - 0.004, 2, -13.2, 'w'); L.decal('crack_1', x0 + 0.004, 1.6, -12.4, 'e');
  L.decal('hand_prints', x1 - 0.004, 1.25, -8.2, 'w', { w: 0.9, h: 0.9 }); L.decal('grime_edge', x0 + 0.004, 0.25, -4.9, 'e');
  L.decal('puddle', 0.9, 0, -16.4, 'u', { w: 1.1, h: 1.3 }); L.decal('litter', 0.1, 0, -10.6, 'u');
  L.prop('bin_bag', 1.28, -6.6); L.prop('radiator', x0, -7.6, { face: 'e', y: 0.12 });
  L.prop('shoes', 1.33, -10.5, { yaw: 1.4, solid: false });
  if (live) for (const [n, x, z] of [['telly_1', -2.2, -9.4], ['telly_2', 3.4, -11.4], ['telly_3', -2.2, -15.2]]) L.g.audio.play(n, { at: { x, y: 1.2, z }, vol: 0.5, loop: true, ref: 2 });
  return { lights, doors };
}

/** Flat 94, one bedroom, as it was left. Returns everything a scene might want to touch. */
export function flat94(L, { swing = -1 } = {}) {
  const { g } = L, f = {};
  L.room({ x0: 0, z0: 0, x1: 1.2, z1: 5.4, wall: 'wallpaper' });
  L.room({ x0: -4.36, z0: 0, x1: -0.16, z1: 3.9, wall: 'wallpaper' });
  L.room({ x0: -3.2, z0: 4.06, x1: -0.16, z1: 6.6, wall: 'woodchip', floor: 'lino' });
  L.room({ x0: 1.36, z0: 0, x1: 3.1, z1: 2.1, wall: 'tile_white', floor: 'lino', skirt: null });
  L.room({ x0: 1.36, z0: 2.26, x1: 5.2, z1: 6, wall: 'woodchip' });
  f.front = L.door({ ...DOOR94, face: 'n', prop: 'front_door', w: 0.84, h: 2.03, num: '94', hinge: 'l', swing, label: 'front door' });
  f.living = L.door({ x: -0.08, z: 2.7, face: 'e', open: 0.85, hinge: 'r' });
  f.kitchen = L.door({ x: -0.08, z: 4.8, face: 'e', open: 1, hinge: 'r' });
  f.bath = L.door({ x: 1.28, z: 1.3, face: 'w', open: 0.12 });
  f.bedroom = L.door({ x: 1.28, z: 3.7, face: 'w', open: 1, hinge: 'r' });

  // hall
  f.table = L.prop('hall_table', 0.98, 4.95, { face: 'w' });
  f.landline = L.prop('landline', 0.98, 4.95, { y: f.table.box.max.y, face: 'w', solid: false, live: true });
  L.prop('shoes', 0.2, 0.5, { yaw: 1.7, solid: false }); L.prop('picture', 0, 1.55, { y: 1.45, face: 'e', solid: false });
  clock(L, 0.6, 1.95, 5.4, 'n');
  f.hall = L.prop('bare_bulb', 0.6, 2.6, { y: 2.45, solid: false });
  f.hallLight = L.light({ x: 0.6, y: 2.05, z: 2.6, color: 0xffc98a, i: 3.2, d: 7, on: false, mesh: f.hall.parts.bulb });
  L.decal('mould', 0.004, 2.05, 4.2, 'e', { w: 0.9, h: 0.9 });

  // living room
  L.prop('sofa', -2.4, 3.38, { face: 'n' }); L.prop('coffee_table', -2.4, 2.15); L.prop('armchair', -0.85, 0.75, { yaw: -0.75 }); L.prop('shelves', -4.16, 2.9, { face: 'e' });
  f.tv = L.prop('tv', -2.4, 0.38, { face: 's', live: true });
  L.prop('curtains', -4.36, 1.3, { y: 0.12, face: 'e', solid: false }); L.prop('radiator', -1.2, 3.9, { y: 0.12, face: 'n' });
  L.prop('lamp', -3.95, 3.6, { solid: false }); L.prop('picture', -1.5, 0, { y: 1.5, face: 's', solid: false });
  clock(L, -3.6, 1.9, 0, 's');
  L.decal('stain_damp', -4.355, 2.1, 0.4, 'e'); L.decal('litter', -3, 0, 2.6, 'u', { w: 0.8, h: 0.8 });

  // kitchen
  L.prop('kitchen_run', -1.98, 6.3, { face: 'n' }); f.fridge = L.prop('fridge', -0.48, 6.28, { face: 'n' }); L.prop('cooker', -2.9, 4.7, { face: 'e' });
  L.prop('kettle', -2.6, 6.35, { y: 0.92, solid: false }); L.prop('cat_bowl', -0.42, 5.55, { solid: false }); L.sign('BISCUIT', -0.42, 0.012, 5.72, 'u', { w: 0.16, h: 0.045 });
  L.prop('chair', -1.5, 4.36, { yaw: 0.3 }); L.prop('bin', -3, 5.5);
  L.decal('photo_cat', -0.5, 1.35, f.fridge.box.min.z - 0.004, 'n'); L.decal('calendar', -3.195, 1.5, 5.5, 'e');
  clock(L, -1.7, 1.95, 4.06, 's');
  f.fridgeHum = g.audio.play('fridge', { at: { x: -0.5, y: 0.5, z: 6.3 }, vol: 0.28, loop: true, ref: 0.9 });

  // bathroom
  L.prop('bath', 2.2, 0.42); L.prop('shower_curtain', 2.2, 0.8, { solid: false }); L.prop('toilet', 2.75, 1.65, { face: 'w' }); L.prop('basin', 1.9, 1.88, { face: 'n' }); L.prop('mirror_cabinet', 1.9, 2.1, { y: 1.45, face: 'n', solid: false });
  L.decal('mould', 1.364, 1.9, 0.5, 'e');

  // bedroom
  const w = wardrobe(L, 4.88, 3.7);
  f.hide = w.hide; f.swingWardrobe = w.swing;
  L.prop('bed', 2.4, 5.44, { face: 'e' }); L.prop('bedside', 1.6, 4.66, { face: 'e' }); L.prop('chest_drawers', 2.7, 2.52, { face: 's' }); L.prop('curtains', 4.05, 6, { y: 0.12, face: 'n', solid: false });
  L.prop('laundry_basket', 1.75, 2.6); L.prop('picture', 2.7, 2.26, { y: 1.5, face: 's', solid: false });
  clock(L, 5.2, 1.95, 5.3, 'w');
  L.decal('stain_drip_2', 3.6, 1.7, 5.995, 'n');

  for (const [key, at, label] of [['calendar', [-3.15, 1.5, 5.5], 'Look at the calendar'], ['catphoto', [-0.5, 1.35, 5.95], 'Look at the photograph'], ['post', [0.35, 0.1, 0.4], 'Look at the post']]) L.use({ at, r: 0.17, label, dist: 1.6, act: () => { g.ui.read(key); } });
  return f;
}

export { YAW };
