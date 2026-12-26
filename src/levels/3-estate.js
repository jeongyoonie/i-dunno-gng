import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { Level } from '../engine/world.js';
import { mat } from '../engine/materials.js';
import { Actor, flat as gap } from '../actors/actor.js';
import { Held } from '../actors/held.js';
import { landline, strip } from './nightjar.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), clamp = (x, a, b) => Math.min(b, Math.max(a, x)), E = Math.PI / 2;
// Straight north from the tower's door at z 0: forecourt, street, playground, and the bank with the road on it. The garages are off to the east.
const SIDE = 12, STREET = -24, PLAY = -36, APRON = -56, BANK = -70, OUT = -110.6, BOX = V(3.3, 1.36, -33.2), RED = V(9, 64, -190);
const N_ROW = -64.5, S_ROW = -57.5, G0 = 13, GW = 2.6, G12 = V(27.7, 1, N_ROW), COURT = 29.6;
const TUBES = [0, 1, 2, 3, 4, 5, 6].map(i => BANK - 4.6 - i * 5);
const SODIUM = 0xffc182, FOG = new THREE.Color(0x27323c);
const GLOW = new THREE.Color(0.05, 0.032, 0.016);
const AIR = { out: [0.13, 0.36, 0.24, 0.85], corridor: [0.08, 0.2, 0.07, 0], tunnel: [0.04, 0.05, 0.035, 1] };      // by reverb: fog, how bright it is, skylight, how wet the ground. corridor: garage 12

export const estate = { card: '“Help is on its way”', clock: '03:10', build };

function build(g, cp) {
  const L = new Level(g), { audio: a, player: p, view: v, ui } = g, eye = v.cam.position, soft = blur(), hazes = [], posts = [];
  L.space = 'out';
  v.fx.air = 0.022; v.fx.haze = 0.0036; v.fx.veil = 0.12;
  v.fl.distance = 17;
  v.sky.color.set(0x7d90a4);

  // ── Light in fog ──
  /** What the fog makes of a lamp: seen further off than the lamp itself, and whoever stands in front of it is cut out of it. */
  const haze = (x, y, z, size, color, k, lamp) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: soft, color, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
    s.position.set(x, y, z); s.scale.setScalar(size); L.group.add(s);
    hazes.push({ s, c: s.material.color.clone().multiplyScalar(k), lamp });
    return s;
  };
  const post = (x, z, yaw, o = {}, thick = 0.17) => {
    const q = L.prop('lamp_post', x, z, { yaw, solid: false }), at = q.parts.lamp.getWorldPosition(V());
    L.solid(x - 0.1, 0, z - 0.1, x + 0.1, 3, z + 0.1, { clear: true });
    const l = L.light({ x: at.x, y: at.y - 0.3, z: at.z, color: SODIUM, i: 38, d: 16, mesh: q.parts.lamp, ...o });
    haze(at.x, at.y, at.z, 3.2, SODIUM, 1.1, l); haze(at.x, 3.2, at.z, 12, SODIUM, thick * 0.4, l);
    posts.push(l); l.full = l.i;
    return l;
  };

  // ── The ground, and what keeps you on it ──
  const lay = (tex, x0, z0, x1, z1) => L.ground(tex, x0, z0, x1, z1, { surf: tex === 'grass' ? 'grass' : 'wet' });
  const wall = (x0, z0, x1, z1, h = 2.1, tex = 'brick', y = 0) => L.box(tex, x0, y, z0, x1, h, z1, { wall: true });

  const trees = (...at) => at.forEach(([x, z, s]) => { L.prop('tree_bare', x, z, { yaw: x, scale: s, solid: false }); L.solid(x - 0.15, 0, z - 0.15, x + 0.15, 3, z + 0.15); });
  L.group.add(beyond());

  // ── The tower ──
  const parts = [], part = (x0, z0, x1, z1, fn) => { const o = L.part(fn); parts.push({ o, x0, z0, x1, z1 }); return o; };
  const steps = (a, b, d) => Array.from({ length: Math.round((b - a) / d) + 1 }, (_, i) => a + i * d);
  part(-15, STREET, 15, 5, () => {
    L.sheet('facade', V(0, 2.8, 0), V(-1, 0, 0), V(0, 1, 0), steps(-15, 15, 3), steps(0, 36.4, 2.8), () => 1);
    wall(-15, 0, -0.95, 0.4, 2.8, 'concrete'); wall(0.95, 0, 15, 0.4, 2.8, 'concrete'); wall(-0.95, 0, 0.95, 0.4, 2.8, 'concrete', 2.3);
    L.room({ x0: -2, z0: 0.4, x1: 2, z1: 4.4, h: 2.5, wall: 'corridor', floor: 'terrazzo', ceil: 'ceiling_tile', skirt: null, sides: 'esw' });
    L.box('concrete', -1.9, 2.72, -1.1, 1.9, 2.88, 0);
    L.prop('letterboxes', 2, 2.3, { y: 1.4, face: 'w', solid: false }); L.prop('bin_bag', -1.6, 3.9);
    L.decal('sign_nightjar', 2.2, 1.85, 0, 'n'); L.prop('intercom', 1.2, 0, { y: 1.4, face: 'n', solid: false });
    L.decal('stain_drip_1', -3.4, 1.6, 0, 'n'); L.decal('puddle', 0.5, 0, -2.3, 'u');
    lay('paving', -2.4, STREET, 2.4, 0.5); lay('grass', -SIDE, STREET, -2.4, 0); lay('grass', 2.4, STREET, SIDE, 0);
    for (let z = -1.2; z > STREET; z -= 2.4) { L.prop('fence_panel', -SIDE, z, { face: 'e' }); L.prop('fence_panel', SIDE, z, { face: 'w' }); }
    trees([-7.6, -9.5, 1], [8.2, -16, 0.9]);
    L.prop('bench', -3.2, -13.4, { face: 'e' }); L.prop('bin', -3.1, -15.2);
    // DID YOU SEE OR HEAR ANYTHING?
    L.box('metal_paint', 1.05, 0, -8.34, 1.11, 1.45, -8.26, { solid: false }); L.box('metal_paint', 1.83, 0, -8.34, 1.89, 1.45, -8.26, { solid: false });
    L.box('metal_paint', 1.03, 0.3, -8.27, 1.91, 1.48, -8.23);
    L.decal('board_appeal', 1.47, 0.9, -8.23, 's');
  });
  L.use({ at: [1.47, 0.95, -8.2], r: 0.4, dist: 2, label: 'Read the notice', act: () => { ui.read('appeal'); } });
  const door = L.prop('gate_grille', 0.8, 0.25, { live: true, solid: false }), shutIt = L.solid(-0.8, 0, 0.2, 0.8, 2.2, 0.3, { clear: true });
  const porch = L.light({ x: -1.4, y: 2.15, z: -0.6, color: 0xd6f0d8, i: 3.4, d: 7, kind: 'dying', mesh: L.prop('bulkhead_light', -1.4, 0, { y: 2.15, face: 'n', solid: false }).parts.lamp });
  L.light({ x: 0.4, y: 2.2, z: 2.8, color: 0xd6f0d8, i: 1.2, d: 5 });
  haze(-1.4, 2.1, -0.5, 4, 0xd6f0d8, 0.12, porch);
  const swing = k => { door.obj.rotation.y = Math.PI + k * 1.75; shutIt.on = k < 0.4; };

  // Somebody's washing
  for (const x of [-10.6, -5.4]) L.box('metal_paint', x - 0.03, 0, -5.63, x + 0.03, 2.1, -5.57);
  L.box('metal_paint', -10.6, 2.04, -5.605, -5.4, 2.05, -5.595, { solid: false });
  const wash = new THREE.Mesh(sheets([[-9.6, 1.5, 1.35], [-7.9, 1.6, 1.2], [-6.3, 1.1, 1.4]]), mat('fabric_sheet', { side: THREE.DoubleSide }));
  wash.position.set(0, 2.04, -5.6); wash.castShadow = wash.receiveShadow = true; L.group.add(wash);

  // Every window. 0 dark, 1 lit with somebody in each, 2 lit with nobody, 3 dark again
  const lit = windows();
  L.group.add(lit);
  let house = 0, looked = 0, away = 0;
  const show = n => { house = n; looked = away = 0; lit.visible = n === 1 || n === 2; lit.material.map.offset.y = n === 2 ? -0.5 : 0; yard.forEach(l => { l.on = !lit.visible; }); };

  // ── The street, and the telephone ──
  part(-SIDE, PLAY, SIDE, STREET, () => {
    lay('asphalt', -SIDE, -31, SIDE, STREET); lay('paving', -SIDE, PLAY, SIDE, -31);
    L.box('concrete', -SIDE, 0, -31.12, SIDE, 0.05, -30.95, { solid: false }); L.box('concrete', -SIDE, 0, STREET - 0.05, SIDE, 0.05, STREET + 0.12, { solid: false });
    for (let z = STREET - 1.2; z > PLAY; z -= 2.4) for (const s of [-1, 1]) L.prop('fence_panel', s * SIDE, z, { face: s < 0 ? 'e' : 'w' });
    for (let x = -10.5; x < 11; x += 4.2) L.box('flat_77746a', x, 0, -27.6, x + 1.9, 0.006, -27.48, { solid: false });
    L.prop('car_a', -6.2, -25.6, { yaw: E }); L.prop('car_b', 7.6, -29.3, { yaw: -E - 0.06 });
    L.decal('oil', -3.2, 0, -26, 'u'); L.decal('tyre', 1.8, 0, -27.6, 'u', { rot: 1.2 }); L.decal('puddle', -0.7, 0, -29.6, 'u'); L.decal('leaves', 5.1, 0, -32.4, 'u');
    L.prop('bollard', -1.6, -31.7); L.prop('bollard', 1.4, -31.7);
  });
  const kiosk = L.prop('phone_box', BOX.x, BOX.z);
  const inBox = L.light({ x: BOX.x, y: 1.95, z: BOX.z, color: 0xd2f0dc, i: 2.6, d: 5.5, mesh: kiosk.parts.lamp, buzz: true });
  haze(BOX.x, 1.7, BOX.z, 4.6, 0xd2f0dc, 0.34, inBox);
  const tel = landline(L, { parts: kiosk.parts, box: new THREE.Box3().setFromCenterAndSize(kiosk.parts.handset.getWorldPosition(V()), V(0.1, 0.1, 0.1)) }, { say: 'le_3_phone', cp: 'box', after });

  // ── The playground ──
  part(-SIDE, APRON, SIDE, PLAY, () => {
    lay('grass', -SIDE, APRON, -1.2, PLAY); lay('paving', -1.2, APRON, 1.2, PLAY); lay('asphalt', 1.2, APRON, SIDE, PLAY);
    wall(-SIDE - 0.3, APRON, -SIDE, PLAY); wall(SIDE, S_ROW, SIDE + 0.3, PLAY);
    L.decal('sign_noball', -SIDE, 1.5, -41, 'e'); L.decal('graffiti_tag', SIDE, 1.2, -47, 'w');
    trees([-9.4, -40.2, 1.05], [10.3, -38.6, 0.9], [9.7, -54, 1.1], [-9, -45.2, 0.8]);
    L.prop('climbing_frame', -5.2, -53.6); L.prop('bench', 9.6, -48.5, { face: 'w' }); L.prop('bin', -1.8, -38);
    L.decal('leaves', -3, 0, -41, 'u'); L.decal('puddle', 4.4, 0, -47.5, 'u', { w: 2.2, h: 1.9 }); L.decal('litter', 1.9, 0, -53, 'u');
  });
  const round = L.prop('roundabout', -6.4, -47.6, { live: true }), swings = L.prop('swing_set', 6.2, -42.6, { live: true, solid: false });
  for (const x of [4.6, 7.8]) L.solid(x - 0.15, 0, -43.5, x + 0.15, 2.2, -41.7, { clear: true });
  L.prop('pushchair', 8.6, -43.9, { yaw: 2.6 });

  // ── The bank, and the way under it ──
  part(-SIDE, BANK, SIDE, APRON, () => {
    lay('asphalt', -SIDE, BANK - 0.7, SIDE, APRON);
    wall(-SIDE - 0.3, BANK, -SIDE, APRON);
    wall(-SIDE - 0.3, BANK - 0.7, -1.6, BANK, 5.2, 'concrete'); wall(1.6, BANK - 0.7, COURT + 0.3, BANK, 5.2, 'concrete'); wall(-1.6, BANK - 0.7, 1.6, BANK, 5.2, 'concrete', 2.5);
    L.sign('SUBWAY', 0, 2.78, BANK, 's', { w: 1.5, h: 0.32, fg: '#c9c4b2', bg: '#26302c' });
    L.decal('graffiti_heard', -4.3, 1.5, BANK, 's', { w: 3, h: 1.2 }); L.decal('stain_drip_1', 3.1, 2.2, BANK, 's', { w: 1.6, h: 2.6 }); L.decal('puddle', 0.7, 0, -67.6, 'u', { w: 2.4, h: 2 });
    L.prop('trolley', -6.6, -68.6, { yaw: 0.7, tilt: 1.5 }); L.prop('bollard', -1.1, -66.4); L.prop('bollard', 1.1, -66.4);
  });
  const over = L.light({ x: 0, y: 2.95, z: BANK + 0.8, color: 0xffc58a, i: 6, d: 9, mesh: L.prop('bulkhead_light', 0, BANK, { y: 3.15, face: 's', solid: false }).parts.lamp });
  haze(0, 3.1, BANK + 0.35, 2.4, 0xffc58a, 0.8, over); haze(0, 2.2, BANK + 0.5, 8, 0xffc58a, 0.16, over);
  const leaves = [-1, 1].map(s => { const q = L.prop('gate_grille', s * 1.6, BANK - 0.3, { live: true, solid: false }).obj; q.scale.x = -s; return q; });
  const grille = L.solid(-1.6, 0, BANK - 0.36, 1.6, 2.4, BANK - 0.24, { clear: true }), chain = links(L, 0, 1.08, BANK - 0.22);
  const ajar = k => { leaves.forEach((q, i) => { q.rotation.y = (i ? -1 : 1) * k * 1.6; }); grille.on = k < 0.5; };
  ajar(0);
  L.ground('asphalt', -4, OUT - 5, 4, OUT); L.solid(-1.6, 0, OUT - 0.5, 1.6, 2.5, OUT - 0.3, { clear: true });
  for (const x of [-0.75, 0.75]) L.prop('bollard', x, OUT - 0.9);      // not in with the tunnel: whatever throws a shadow there makes its ceiling throw one
  part(-2, OUT, 2, BANK, () => {
    L.room({ x0: -1.6, z0: OUT, x1: 1.6, z1: BANK - 0.7, h: 2.5, wall: 'tile_white', floor: 'concrete', ceil: 'concrete', skirt: null, sides: 'ew', surf: 'wet' });
    L.decal('graffiti_rang', 1.6, 1.35, -83, 'w', { w: 2, h: 1 }); L.decal('grime_edge', -1.6, 0.25, -78, 'e', { w: 8 }); L.decal('grime_edge', 1.6, 0.25, -92, 'w', { w: 8 });
    L.decal('stain_drip_2', -1.6, 1.6, -88, 'e'); L.decal('hand_prints', -1.6, 1.3, -97, 'e');
    for (const [x, z] of [[0.5, -77], [-0.6, -87.4], [0.4, -95.8], [-0.3, -104]]) L.decal('puddle', x, 0, z, 'u', { w: 1.8, h: 1.5 });
  });

  // ── The garages ──
  const lids = [];
  part(SIDE, BANK, COURT, -52, () => {
    lay('asphalt', SIDE, N_ROW, COURT, S_ROW);
    for (const [first, z, s] of [[7, N_ROW, -1], [1, S_ROW, 1]]) {
      const back = z + s * 5.5, [lo, hi] = [Math.min(z, back), Math.max(z, back)];
      L.ground('concrete_floor', G0 - 1, lo, COURT, hi);
      for (let i = 0; i < 6; i++) L.box('brick', G0 + i * GW - 0.12, 0, lo, G0 + i * GW + 0.12, 2.12, hi, { wall: true });
      wall(COURT, lo, COURT + 0.25, hi, 2.12); wall(G0, back - 0.1, COURT, back + 0.1, 2.12);
      for (const [x0, x1] of [[26.12, 26.52], [28.88, COURT]]) wall(x0, z - 0.1, x1, z + 0.1, 2.12);
      L.box('concrete', SIDE + 0.6, 2.1, Math.min(z - s * 0.3, back), COURT + 0.4, 2.42, Math.max(z - s * 0.3, back));
      for (let i = 0; i < 6; i++) {
        const x = i < 5 ? G0 + (i + 0.5) * GW : G12.x, face = s < 0 ? 's' : 'n', q = L.prop('garage_door', x, z, { face });
        L.sign(String(first + i), x, 2.27, z - s * 0.3, face, { w: 0.34, h: 0.22, fg: '#d8d0ba', px: 128 });
        lids.push({ n: first + i, x, z, s, k: 0, panel: q.parts.panel, solid: Object.assign(q.solid, { wall: true }), at: V(x, 1, z) });
      }
    }
    wall(COURT, N_ROW, COURT + 0.25, S_ROW, 2.4);
    L.prop('wheelie_bin', 29.1, -60, { yaw: -1.4 }); L.prop('wheelie_bin', 29.15, -61, { yaw: -1.7 }); L.prop('bin_bag', 29.1, -59.1); L.prop('trolley', 14.4, -58.4, { yaw: 1.2 });
    L.decal('oil', 20.2, 0, -61.6, 'u'); L.decal('tyre', 23, 0, -61, 'u', { rot: E }); L.decal('puddle', 17, 0, -60.3, 'u', { w: 2.4, h: 2 }); L.decal('oil', 27.7, 0, -66.4, 'u');
    // in the others, for when you can see in
    L.prop('car_a', 21.4, -67.9, {}); L.prop('washing_machine', 15, -69.2, { face: 's' }); L.prop('shelves', 17.6, -52.4, { face: 'n' }); L.prop('bin_bag', 24.2, -53);
    // 12
    L.prop('shelves', 26.32, -67.3, { face: 'e' }); L.prop('box', 26.5, -66.2, { yaw: 0.3 }); L.prop('box', 29.15, -65.6, { yaw: 1.1 }); L.prop('washing_machine', 29.2, -67, { face: 'w' });
    L.box('wood_dark', 26.2, 0.78, -69.85, 27.7, 0.86, -69.25); for (const x of [26.24, 27.6]) L.box('wood_dark', x, 0, -69.35, x + 0.07, 0.78, -69.28);
    L.prop('toolbox', 26.5, -69.55, { y: 0.86, yaw: 0.2, solid: false });
  });
  // the hollow for the handle comes through the back of the model and throws a black star on it
  lids[0].panel.traverse(m => { const { position: at, color: c } = m.geometry?.attributes ?? {}; if (at?.count === 4) { for (let i = 0; i < 4; i++) { at.setZ(i, -0.1); c.setXYZ(i, 0.75, 0.75, 0.75); } at.needsUpdate = c.needsUpdate = true; } });
  const twelve = lids.find(q => q.n === 12);
  for (const q of lids) if (q !== twelve) q.panel.traverse(m => { if (m.geometry?.attributes.position.count < 60) m.castShadow = false; });      // only this one has to keep light out
  const over12 = L.light({ x: G12.x, y: 2, z: N_ROW + 0.75, color: 0xffc58a, i: 8, d: 10, air: 0.12, mesh: L.prop('bulkhead_light', G12.x + 0.7, N_ROW + 0.3, { y: 2.27, face: 's', solid: false }).parts.lamp });
  haze(G12.x + 0.7, 2.27, N_ROW + 0.45, 2.6, 0xffc58a, 1.1, over12); haze(G12.x + 0.3, 1.8, N_ROW + 0.7, 10, 0xffc58a, 0.24, over12);
  L.sign('GARAGES 1–12', SIDE - 0.02, 1.75, -57, 'w', { w: 1.3, h: 0.3, fg: '#c9c4b2', bg: '#26302c' });
  // from 12: the lamp outside shines in, for as long as the door lets it
  const shine = v.heroes[1];
  shine.position.set(G12.x + 0.4, 2, N_ROW + 2.4); shine.target.position.set(G12.x, 0.4, BANK); shine.target.updateMatrixWorld(); shine.color.set(0xffc58a); shine.angle = 0.6; shine.penumbra = 0.5;
  const tool = L.prop('cutters', 27.1, -69.5, { y: 0.87, yaw: 0.5, live: true, solid: false }), sheet = shroud(L, 28.85, -69.25);
  twelve.panel.attach(L.decal('notice_a', G12.x - 0.5, 1.2, N_ROW - 0.11, 'n', { w: 0.3, h: 0.42 }));      // on the inside of the door: you see it once you are shut in

  // ── The underpass, inside: a tube every five metres, and a blue light where it comes out ──
  let tubes;
  const rack = L.part(() => { tubes = TUBES.map(z => strip(L, 0, 2.5, z, { along: 'x', i: 0.7, d: 5, on: false })); });
  const prints = steps(0, 14, 1).map(() => { const q = L.decal('footprints_wet', 0, 0, -75, 'u', { w: 0.52, h: 2.4 }); q.visible = false; return q; }), soaked = prints[0].material.clone();
  soaked.color.setScalar(0); soaked.roughness = 0.32; prints.forEach(q => { q.material = soaked; });
  const blue = L.light({ x: 0, y: 1.6, z: OUT - 2.4, color: 0x3d6bff, i: 0, d: 14 }), help = haze(0, 1.6, OUT - 1, 6, 0x3d6bff, 1.6, { k: 0 });

  // Lamps. From each you can make out the next
  const yard = [post(-3, -7, E, { kind: 'dying' }), post(3, -19.5, -E)];
  post(-0.6, -29, Math.PI, { i: 30 }, 0.3); post(2.6, -43, -E, { i: 26, kind: 'tube' }); post(-10.9, -51, 1.9, { i: 26 }, 0.3); post(-3.4, -58.5, 0.9); post(11.2, -60.8, -E * 0.9);

  // ── Who is out here ──
  const wait3 = [0, 1, 2].map(i => new Held(L, { x: i * 2, z: 60, queue: true })), crowd = [
    new Held(L, { x: round.obj.position.x, z: round.obj.position.z, y: 0.24, vol: 1.7 }), new Held(L, { x: 5.4, z: -49.6, yaw: 2.6, vol: 1.7 }),
    new Held(L, { x: 0.3, z: -52.6, yaw: 0.2, vol: 1.7 }), new Held(L, { x: 20.4, z: -62, face: 'e', vol: 1.7 }),
  ], last = new Held(L, { x: 28.85, z: -69.25, queue: true, vol: 0 });
  last.loops[1].set({ vol: 0 }); last.mixer.timeScale = 0;
  const place = (h, x, z, yaw) => { h.pos.set(x, 0, z); h.yaw = h.toYaw = yaw; h.home = { x, z }; };
  const facing = (at, k) => { const dx = at.x - p.pos.x, dz = at.z - p.pos.z; return (-Math.sin(p.yaw) * dx - Math.cos(p.yaw) * dz) / Math.hypot(dx, dz) > k; };
  // What throws your shadow, and what throws the other one. Only the two big lamps know about either
  const you = new Actor(L, 'you', { clip: 'stand' }), him = new Actor(L, 'officer', { clip: 'idle' });
  for (const b of [you, him]) { b.obj.traverse(o => o.layers.set(1)); b.obj.visible = false; }

  // ── 1. Out ──
  function* out() {
    v.fx.fade = 1;
    p.put(0.1, 0, 1.75, 0, 0.05);
    swing(1);
    g.bed('amb_fog', 0.55, 5);
    const tellies = [['telly_1', -6, 5], ['telly_3', 5, 8], ['telly_2', 9, 4]].map(([n, x, y]) => a.play(n, { at: V(x, y, 1), loop: true, vol: 0.7, ref: 3.5 }));
    g.run(home(tellies), L);
    yield 0.8;
    g.fade(0, 3);
    yield 2.4;
    yield g.say('op_3_sorry');
    yield* g.ask(['You told me to open the door.', 'Who was that?'], { time: 9 });
    yield 1.1;
    g.todo('come');
    yield g.say('op_3_come');
    g.run(g.stray(['dog_far', 'bottle', 'drip_2', 'cat', 'pipe_2'], 15, 36, 0.4), L);
    yield* g.wait(() => p.pos.z < -20.5, ['op_3_come'], 20);
    yield* calling();
  }

  // The tower, when you are not looking at it. The gate shuts; then all the televisions stop, and there is light on the ground in front of you
  function* home(tellies = []) {
    const back = V(0, 6, 0);
    yield () => p.pos.z < -4.2 && !facing(back, 0.3);
    swing(0); a.play('door_metal_close', { at: V(0, 1.2, 0.3), vol: 0.7, ref: 2.5 });
    const t = g.time;
    yield () => p.pos.z < -12.5 && !facing(back, 0.2) && (g.time > g.freeAt || p.pos.z < -19) && g.time > t + 2;
    tellies.forEach(s => s.stop(0.03));
    g.amb?.set({ vol: 0.12, t: 0.2 });
    show(1);
    a.play('light_flick', { at: back, vol: 1, ref: 7, rate: 0.7 });
    for (const n of [2, 3]) {
      yield () => looked > 0.9 && away > 1.6;
      show(n);
      if (n === 2) g.amb?.set({ vol: 0.55, t: 5 });
    }
  }

  // ── 2. The telephone ──
  function* calling() {
    tel.ring();
    const t = g.time;
    yield () => tel.state !== 'ringing' || g.time > t + 3;
    if (tel.state === 'ringing') g.say('op_3_leave');
    yield () => tel.state !== 'ringing' || p.pos.z < -41;
    if (tel.state !== 'ringing') return;         // she has it from here
    tel.state = 'over'; tel.bell.stop(0.02);
    yield* after();
  }

  function* after() {
    g.todo('come');
    g.run(queueing(), L);
    g.run(function* () { yield () => p.pos.z < -49.5 && !facing(swings.obj.position, 0.1); hang(); }, L);
    yield* g.wait(() => p.pos.z < -66.4 || p.pos.x > SIDE + 0.4, ['op_3_come'], 20);
    yield* chained();
  }

  const hang = () => { if (swinging) creak.stop(0.02); swinging = swings.parts.swing_l.rotation.x = 0; };      // when you look back at it, it hangs quite still

  // Three people for one telephone
  function* queueing() {
    const at = V(0.7, 1.4, BOX.z);
    yield () => p.pos.z < -43 && !facing(at, 0.25);
    wait3.forEach((h, i) => place(h, 1.95 - i * 1.25, BOX.z, E));
    yield 1.2;
    const r = a.play('ring_land', { at: BOX, loop: true, vol: 1.2, ref: 4 }), t = g.time;
    g.hear('a telephone');
    let n = 0;
    yield () => (n += facing(at, 0.8) && L.seen(at) ? g.dt : 0) > 0.45 || g.time > t + 9 || p.pos.z < APRON;
    r.stop(0.02);
    if (n > 0.45) { yield 1.3; g.say('op_3_fog'); yield 1; }
    yield () => !facing(at, 0.4);
    yield 1;
    wait3.forEach(h => { if (h.queue) h.yaw = h.toYaw = Math.PI; });      // they were not facing you before
  }

  // ── 3. The chain ──
  function* chained() {
    g.checkpoint('garages', cp === 'garages');
    g.did();
    yield g.say('op_3_chain');
    g.todo('cutters');
    yield* g.wait(() => got, ['op_3_chain'], 20);
  }
  L.use({ at: [0, 1.1, BANK - 0.2], r: 0.5, dist: 2.1, label: 'Open the gate', when: () => !got, act: () => { a.play('door_locked', { at: chain.position, vol: 0.8 }); p.noise(5); ui.note1('It’s chained.'); } });
  L.use({ at: tool.box.getCenter(V()), r: 0.3, label: 'Take the bolt cutters', when: () => !got, act: () => { got = true; tool.obj.visible = false; a.play('door_unlock', { at: tool.obj.position, vol: 0.7, rate: 0.7 }); return shut(); } });
  L.use({ at: [G12.x - 0.5, 1.2, N_ROW - 0.14], r: 0.2, label: 'Read the notice', when: () => jammed, act: () => { ui.read('garage'); } });

  // ── 4. Garage 12 ──
  function* shut() {
    const t = g.time, at = V(G12.x, 1.2, N_ROW), deep = () => p.pos.z < N_ROW - 1.9;
    g.did(); g.hush(); hang();
    a.fadeBus('amb', 0, 0.7); for (const h of crowd) h.tune.set({ vol: 0, t: 0.6 });
    yield () => (g.time > t + 1.7 || p.pos.z > N_ROW - 2.7) && deep();
    // the loud one
    jammed = true;
    g.hear('the door comes down');
    a.play('door_slam', { at, vol: 1.7, ref: 5 }); a.play('shutter', { at, vol: 1.5, ref: 5, rate: 1.2 }); g.sting('sub_drop', 0.8);
    g.quake = 0.45; g.tween(g, 'quake', 0, 1.6); v.fx.glitch = 0.9; g.lightHealth = 0; g.fear = 1;
    yield 0.8;
    others();                                    // nobody can see out
    for (const h of crowd) if (!h.dead && (h === crowd[3] || h.pos.z < N_ROW)) { h.mind?.stop(); h.halt(); h.state = 'idle'; h.play('idle'); place(h, h === crowd[3] ? 19.4 : h.home.x, h === crowd[3] ? N_ROW - 2.6 : h.home.z, 0); }
    for (const k of [0.4, 0, 0.7, 0.2, 1]) { g.lightHealth = k; yield 0.11; }
    yield 0.9;
    for (const h of crowd) if (!h.dead) h.tune.set({ vol: h.vol, t: 6 });
    // somebody has been under that sheet all along, and it is their turn
    if (last.queue) {
      last.tune.set({ vol: 1.2, t: 1.5 });
      g.hear('music', 2);
      const t1 = g.time;
      yield () => !L.seen(sheet.at, 0.15) || g.time > t1 + 7;
      bare();
    }
    let ready = 0;                               // time to look at it, and to think of the door
    yield () => (ready += (L.seen(last.headAt) ? 1 : p.loudBefore > 9 ? 1.5 : 0.3) * g.dt) > 3.6;
    last.queue = false;
    yield () => !jammed;
    yield* back();
  }
  const others = () => {
    for (const q of lids) if (q !== twelve) q.k = 1;
    [[8, -1], [11, -1], [4, 1]].forEach(([n, d], i) => { const q = lids.find(o => o.n === n); if (wait3[i].queue) place(wait3[i], q.x + 0.3 * d, q.z - 1.5 * -q.s, q.s < 0 ? 0 : Math.PI); });
  };
  const bare = () => {
    a.play('cloth', { at: sheet.at, vol: 1.3, rate: 0.7 });
    for (const [k, to] of [['y', 0.05], ['x', 1.7], ['z', 1.7]]) g.tween(sheet.obj.scale, k, to, 0.45);
    sheet.solid.on = false;
    last.vol = 1.2; last.mixer.timeScale = 1; last.loops[1].set({ vol: 0.5 });
  };
  const lift = L.use({ at: [G12.x + 0.2, 0.75, N_ROW - 0.1], r: 0.55, dist: 2, hold: 4, label: 'Lift the door', when: () => jammed, act: () => { jammed = false; g.tween(twelve, 'k', 1, 0.6); a.play('shutter', { at: twelve.at, vol: 1.1, ref: 3 }); } });

  // ── The way back, between open doors, and the chain ──
  function* back() {
    g.checkpoint('cutters', cp === 'cutters');
    g.todo('underpass');
    g.bed('amb_fog', 0.55, 6);
    g.run(function* () {
      yield () => p.pos.x < 15;
      yield () => !facing(G12, 0.2);
      twelve.k = 0;
      yield 0.8;
      a.play('knock_metal', { at: twelve.at, vol: 1.3, ref: 5 }); g.hear('three knocks');
      L.decal('footprints_wet', G12.x - 0.2, 0, N_ROW + 1.1, 'u', { rot: 0.05 }); L.decal('footprints_wet', G12.x + 1, 0, N_ROW + 2.4, 'u', { rot: E });
    }, L);
    yield* g.wait(() => cut, ['op_3_come'], 20);
    a.play('chain_snap', { at: chain.position, vol: 1.2, ref: 3 }); p.noise(12);
    chain.visible = false;
    yield 0.5;
    a.play('door_creak', { at: chain.position, vol: 0.8 }); g.tween(gates, 'k', 1, 2.2);
    // that was heard
    for (const h of [...crowd, last]) if (!h.dead && !/down|fall|hurt/.test(h.state) && gap(h.pos, chain.position) < 30) { h.heardAt = { x: 0, z: BANK + 1 }; h.heardT = g.time + 4; if (h.state !== 'hunt') h.think(h.hunt()); }
    yield* g.wait(() => p.pos.z < BANK - 0.7, ['op_3_come'], 20);
    // they come as far as the mouth of it, and no further
    [last, ...crowd, ...wait3].filter(h => !h.dead && h.state === 'hunt').forEach((h, i) => { h.queue = true; h.think((function* () { yield h.go({ x: [-0.9, 0.9, 0.1][i % 3], z: BANK + 0.7 + (i > 2 ? 0.8 : 0) }, { speed: 1.15, near: 0.2 }); h.play('idle'); h.turn('n'); })()); });
    yield* g.wait(() => p.pos.z < BANK - 2.8, ['op_3_come'], 20);
    yield* under();
  }
  L.use({ at: [0, 1.1, BANK - 0.2], r: 0.5, dist: 2.1, hold: 1.8, label: 'Cut the chain', when: () => got && !cut && !jammed, act: () => { cut = true; } });

  // ── 5. Forty metres ──
  function* under() {
    g.checkpoint('underpass', cp === 'underpass');
    gates.k = 0; over.on = false;
    a.play('door_metal_close', { at: V(0, 1.2, BANK - 0.3), vol: 1.1, ref: 3 });
    g.did(); g.todo('walk');
    g.noRun = true; g.phone.signal = 1;
    g.tween(p, 'speed', 0.6, 2.5);
    g.bed('amb_tunnel', 0.4, 2);
    g.run(g.stray(['drip_1', 'drip_2'], 3, 8, 0.5), L);
    for (const k of [0.3, 0.9, 0.1, 0.6, 0.02]) { yield cp === 'underpass' ? 0.1 : 0.5; g.lightHealth = k; }      // the phone's own light goes
    for (const h of [...crowd, ...wait3, last]) h.remove();       // and the music, all of it, at once
    yield 1;
    yield g.say('op_3_dontturn');
    for (let k = 0; k < 6; k++) {
      yield* g.wait(() => p.pos.z < TUBES[k] - 2.4, ['op_3_dontturn'], 15);
      tubes[k].on = true; lamp = k;
      a.play('light_flick', { at: tubes[k].pos, vol: 1, ref: 3 }); a.play('buzzer', { at: tubes[k].pos, vol: 0.05 });
      if (k === 0) p.echo = 1;
      if (k === 1) { g.bed(null, 0, 2); g.run(standing(), L); }
      if (k === 3) near = 0.55;
      if (k === 4) g.run(function* () { yield 1; yield g.tween(him, 'off', 0, 3); }, L);
      if (k === 5) one = true;                   // the last lamp, and only one shadow. It is not the one you came in with
    }
    yield* g.wait(() => p.pos.z < OUT + 5, ['op_3_dontturn'], 15);
    if (!turned) { g.did(); g.say('op_3_welldone'); }
    yield () => p.pos.z < OUT + 2.4;
    yield g.fade(1, 2);
    g.goto(4);
  }

  // Somebody gets up, next to you
  function* standing() {
    yield 1.3;
    p.echo = 0;                                  // the one step too many is his now
    him.side = p.pos.x > 0.35 ? -1 : p.pos.x < -0.35 ? 1 : -1;
    a.play('of_coat', { at: him.headAt, vol: 0.9 });
    him.breath = a.play('of_breath', { at: him.headAt, loop: true, vol: 0.5, ref: 0.6, fade: 4 });
    g.hear('breathing', 3);
    yield g.tween(him, 'up', 1, 3.4);
    g.phone.eta = 0;
    yield 1.2;
    if (!turned) g.say('op_3_dontturn2');
  }
  Object.assign(him, { up: 0, off: 0.75, side: -1 });

  // Your shadow, and the other one. Look round and there is nobody; look on, and there is again
  const shade = dt => {
    const s = v.heroes[0], { x, z } = p.pos, north = Math.cos(p.yaw), k = him.up * clamp((north - 0.26) / 0.35, 0, 1);
    him.off += (Math.min(him.off, near) - him.off) * Math.min(1, dt);
    you.obj.visible = !one; him.obj.visible = k > 0.01;
    him.pos.set(clamp(x + him.side * him.off, -1.35, 1.35), 0, z + (one ? 0 : 0.2)); him.yaw = him.toYaw = Math.PI;
    him.obj.scale.set(him.side > 0 ? -1 : 1, Math.max(0.01, k), 1);
    // you stop, and he takes one step more; you stay, and he bends down to you
    const step = him.up > 0.9 && k && (p.moving ? p.foot < foot : p.still > 0.42 && p.still - dt <= 0.42), clip = p.moving || p.still < 0.45 ? 'walk' : p.still > 1.6 && !one ? 'stand_listen' : 'idle';
    foot = p.foot;
    if (step) a.any('of_step', 4, { at: him.pos, vol: 0.55, delay: 0.09 });
    if (him.clip !== clip) { him.play(clip, { once: clip === 'stand_listen', fade: 0.6, rate: 1.2 }); him.breath?.set({ vol: clip === 'stand_listen' ? 1.1 : 0.5, t: 1.5 }); }
    s.position.set(clamp((x + him.pos.x) / 2, -0.9, 0.9), 3.4, TUBES[lamp] + 0.4); s.target.position.set(s.position.x, 0, TUBES[lamp] - 13); s.target.updateMatrixWorld();
    s.color.set(0xd6f0d8); s.angle = 0.78; s.penumbra = 1; s.decay = 0.2; s.distance = 45; s.intensity = (11.5 + 3 * north) * tubes[lamp].k;
    // and the same lamp the other way, for when you look round
    shine.position.copy(s.position); shine.target.position.set(0, 0, TUBES[lamp] + 13); shine.target.updateMatrixWorld(); shine.color.copy(s.color); shine.angle = 0.78; shine.decay = 0.9; shine.distance = 45; shine.intensity = north < 0.6 ? 40 * tubes[lamp].k : 0;
    tubes[lamp].i = north < 0.6 ? 3 : 0.7;
    if (him.up) {
      g.scare = Math.max(g.scare, 0.55 + 0.35 * him.up);
      if (there && north < -0.17) {
        there = false; turned++; g.stats.turnsSomebody++;
        prints.forEach((q, i) => { q.position.set(x + Math.sin(i * 1.7) * 0.05, 0.006, z + 1.5 + i * 2.4); q.visible = q.position.z < BANK - 1; });
        him.breath?.set({ vol: 0, t: 0.05 }); g.hush();
        if (turned === 1) g.run(function* () { yield 1.4; g.say('op_3_asked'); }, L); else if (turned - 2 < lamp) { tubes[turned - 2].on = false; a.play('light_pop', { at: tubes[turned - 2].pos, vol: 1, ref: 4 }); }
      } else if (!there && north > 0.6) { there = true; near = Math.max(0.42, near - 0.1); him.breath?.set({ vol: 0.6, t: 1 }); }
    }
  };

  L.start = at => {
    p.light = true; show(0);
    rack.traverse(o => { o.castShadow = false; });      // each would throw the next one's shadow down the tunnel
    if (at === 'start') return out();
    v.fx.fade = 0;
    show(3); swing(0);
    g.bed('amb_fog', 0.55);
    if (at === 'box') { p.put(BOX.x, 0, BOX.z + 0.95, 0, -0.12); return tel.talk(true); }
    if (at === 'garages') { p.put(0, 0, BANK + 1.4, 0); return chained(); }
    if (at === 'cutters') { p.put(G12.x - 0.6, 0, N_ROW + 1.9, 1.3); got = true; tool.obj.visible = last.queue = false; others(); return back(); }
    p.put(0, 0, BANK - 3, 0);
    return under();
  };
  L.tick = dt => {
    const { x, z } = p.pos, at = z < BANK - 0.5 ? 'tunnel' : z < N_ROW - 0.2 && x > 26 ? 'corridor' : 'out', q = AIR[at], e = Math.min(1, dt * 1.6), f = v.scene.fog;
    if (at !== L.space) { L.space = at; a.space(at); }
    f.density += (q[0] - f.density) * e; bright += (q[1] - bright) * e; v.sky.intensity += (q[2] - v.sky.intensity) * e;
    f.color.copy(FOG).multiplyScalar(bright); v.scene.background.copy(f.color);
    v.fx.wet += (q[3] - v.fx.wet) * e; open += ((at === 'out') - open) * e; v.glow.copy(GLOW).multiplyScalar(open);
    for (const { o, x0, z0, x1, z1 } of parts) o.visible = Math.hypot(Math.max(x0 - x, 0, x - x1), Math.max(z0 - z, 0, z - z1)) < 15;
    for (const h of hazes) { const k = (h.lamp?.k ?? 1) * Math.min(1, eye.distanceTo(h.s.position) / 7) * Math.exp(-eye.distanceToSquared(h.s.position) / 480); h.s.visible = k > 0.04; h.s.material.color.copy(h.c).multiplyScalar(k); }
    // the red light, on a building nobody could see from here
    red.position.copy(RED).sub(eye).setLength(60).add(eye);
    red.material.color.setRGB(1, 0.05, 0.03).multiplyScalar((0.75 + 0.2 * Math.sin(g.time * 1.1) + a.opLevel * 0.9) * (at === 'out' ? 1 : 0));
    // the tower: how long you have looked at it, and how long you have not
    const watched = z < -7 && facing(HOME, 0.62) && p.pitch < 1.2;
    if (watched) { looked += dt; away = 0; } else away += dt;
    // its light behind you
    const s = v.heroes[0], on = lit.visible && z > -31;
    you.pos.set(x, 0, z); you.yaw = you.toYaw = p.yaw + Math.PI; you.obj.scale.y = p.height / 1.62;
    you.play(p.moving ? 'walk' : 'stand', { rate: p.moving ? Math.hypot(p.vel.x, p.vel.z) / 2 : 1 });
    if (lamp < 0) {
      you.obj.visible = on;
      if (on) { s.position.set(0, 5.4, -0.6); s.target.position.set(0, 0, -24); s.target.updateMatrixWorld(); s.color.set(0xffd9a0); s.angle = 0.75; s.penumbra = 0.6; }
      // or the street lamp you are nearest to: it is the one that throws shadows, yours too
      const best = posts.reduce((m, l) => (gap(l.pos, p.pos) < gap(m.pos, p.pos) ? l : m)), post = !on && at === 'out' && gap(best.pos, p.pos) < 13 ? best : null;
      if (!on && s.intensity < 1 && post) { near6 = post; s.position.copy(post.pos); s.target.position.set(post.pos.x + 0.01, 0, post.pos.z); s.target.updateMatrixWorld(); s.color.set(SODIUM); s.angle = 0.98; s.penumbra = 0.9; s.distance = 16; }
      if (on) { near6 = null; s.distance = 30; }
      s.intensity += ((on ? 420 : post && post === near6 ? 95 * post.k : 0) - s.intensity) * Math.min(1, dt * (on ? 14 : 5));
      for (const l of posts) l.i = l === near6 ? l.full * (1 - 0.7 * Math.min(1, s.intensity / 95)) : l.full;
      if (near6) you.obj.visible = true;
    } else shade(dt);
    // garage doors, the gate under the road
    if (jammed) {
      const k = p.focus === lift ? p.press / lift.hold : 0;
      if (!k && lifted > 0.15) a.play('shutter', { at: twelve.at, vol: 1.1, rate: 1.3 });      // you let go
      lifted = k;
      twelve.k += (k * 0.6 - twelve.k) * Math.min(1, dt * (k ? 8 : 30));
      if (k && g.input.held('use')) { p.noise(12); if ((groan -= dt) < 0) { groan = 1.2; a.play('shutter', { at: twelve.at, vol: 0.9, rate: 0.6 }); } }
    }
    for (const q of lids) {
      q.panel.rotation.x = q.k * 1.45;
      if (q.solid.on !== q.k < 0.75) { q.solid.on = q.k < 0.75; L.navs.clear(); for (const h of L.actors) if (h.route) h.route.pts = null; }      // whoever was on the way in or out has to think again
    }
    const by12 = gap(G12, p.pos) < 15 && z < S_ROW + 1;
    over12.on = twelve.k > 0.7; if (lamp < 0) shine.intensity = by12 && (jammed || twelve.k > 0) ? 34 : 0;
    ajar(gates.k);
    const beat = Math.max(0, Math.sin(g.time * 1.9)) ** 3;
    blue.i = at === 'tunnel' ? 9 * beat : 0; help.visible = at === 'tunnel'; help.material.color.copy(BLUE).multiplyScalar((0.12 + beat) * 1.1);
    // who can be made out
    for (const h of L.actors) if (h.tune) { const d = gap(h.pos, eye); h.obj.visible = d < (z > APRON ? 21 : 15) && (d < 3 || facing(h.pos, -0.1)); }
    if (!last.queue && sheet.solid.on) bare();   // you hit it
    if (wait3.some(h => !h.queue)) wait3.forEach(h => { h.queue = false; });
    for (const h of wait3) if (h.queue) { const d = gap(h.pos, p.pos); h.watch = clamp((6 - d) / 2, 0, 1); if (d < 1.4) h.queue = false; }
    wash.rotation.x = Math.sin(g.time * 0.7) * 0.07 + Math.sin(g.time * 1.9) * 0.025; wash.visible = z > -26;
    // a swing with nobody on it, and a roundabout with somebody
    turnAt += dt * 0.32; if (round.parts.top) round.parts.top.rotation.y = turnAt;
    const rider = crowd[0], { x: cx, z: cz } = round.obj.position;
    if (rider.state === 'idle' && !rider.left) { rider.yaw = rider.toYaw = turnAt; rider.pos.set(cx + Math.sin(turnAt) * 0.62, 0.24, cz + Math.cos(turnAt) * 0.62); } else rider.left = true;
    if (swinging > 0) swings.parts.swing_l.rotation.x = Math.sin(g.time * 2.1) * 0.5 * swinging;
    lit.material.color.setScalar(1.35 * Math.exp(-Math.max(4, -z) * 0.022));
  };
  let bright = 1, open = 0, near6 = null, turnAt = 0, swinging = 1, got = false, jammed = false, cut = false, groan = 0, lifted = 0, lamp = -1, one = false, there = true, turned = 0, near = 0.75, foot = 0;
  const gates = { k: 0 }, BLUE = new THREE.Color(0x3d6bff);
  twelve.k = 0.93;
  const HOME = V(0, 6, 0);
  const red = new THREE.Sprite(new THREE.SpriteMaterial({ map: soft, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
  red.scale.setScalar(7); L.group.add(red);
  const creak = a.play('swing_creak', { at: V(5.6, 1.6, -42.6), loop: true, vol: 0.9, ref: 2.2 });
  return L;
}

/** Washing on a line: [x, width, length] each, hung from y 0. */
function sheets(list) {
  return mergeGeometries(list.map(([x, w, h], k) => {
    const q = new THREE.PlaneGeometry(w, h, 14, 5).translate(x, -h / 2, 0), at = q.attributes.position, c = new Float32Array(at.count * 3);
    for (let i = 0; i < at.count; i++) { const d = -at.getY(i) / h, f = Math.sin(at.getX(i) * 9 + k) * 0.6 + Math.sin(at.getX(i) * 17 + k * 2) * 0.4; at.setZ(i, f * 0.05 * (0.4 + d)); at.setY(i, at.getY(i) - 0.05 * Math.sin((at.getX(i) - x) / w * Math.PI + E) * (1 - d)); c.fill(0.72 + f * 0.2, i * 3, i * 3 + 3); }
    q.setAttribute('color', new THREE.BufferAttribute(c, 3)); q.computeVertexNormals();
    return q;
  }));
}

/** Other towers, too far off to be seen: only the windows where somebody is up. */
function beyond() {
  const list = [];
  for (const [x, z, n] of [[-46, -26, 12], [-58, -74, 13], [50, -22, 11], [58, -88, 13], [-30, 46, 13], [36, 44, 12], [-22, -150, 9]]) for (let i = 0; i < 9; i++) for (let j = 2; j < n; j++) {
    const r = Math.abs(Math.sin(x * 12.99 + i * 78.2 + j * 37.7 + z) * 43758.5) % 1, turn = Math.atan2(-x, -50 - z);
    if (r > 0.2) continue;
    const q = new THREE.PlaneGeometry(1.7, 1.15).translate((i - 4) * 3, j * 2.8, 0).rotateY(turn).translate(x, 0, z), c = new THREE.Color(r < 0.05 ? 0xc4d4c0 : 0xffc58a).multiplyScalar(0.02 + r * 0.42);
    q.setAttribute('color', new THREE.Float32BufferAttribute([0, 1, 2, 3].flatMap(() => c.toArray()), 3));
    list.push(q);
  }
  const o = new THREE.Mesh(mergeGeometries(list), new THREE.MeshBasicMaterial({ vertexColors: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
  o.frustumCulled = false;
  return o;
}

/** A soft round glow. */
function blur() {
  const c = document.createElement('canvas'), x = c.getContext('2d'), n = c.width = c.height = 128, q = x.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
  for (const [o, l] of [[0, 1], [0.08, 0.72], [0.2, 0.42], [0.4, 0.17], [0.65, 0.05], [1, 0]]) q.addColorStop(o, `rgba(255,255,255,${l})`);
  x.fillStyle = '#000'; x.fillRect(0, 0, n, n); x.fillStyle = q; x.fillRect(0, 0, n, n);
  return new THREE.CanvasTexture(c);
}

/** A chain and padlock across the middle of a gate. */
function links(L, x, y, z) {
  const steel = mat('metal_rust'), o = new THREE.Group(), list = [];
  for (let i = -6; i <= 6; i++) list.push(new THREE.TorusGeometry(0.026, 0.008, 5, 9).scale(1.5, 1, 1).rotateX(i % 2 ? E : 0).translate(i * 0.055, 0.0014 * i * i - 0.03, 0));
  list.push(new THREE.BoxGeometry(0.07, 0.075, 0.03).toNonIndexed().translate(0, -0.11, 0.01));
  const all = mergeGeometries(list.map(q => { const n = q.index ? q.toNonIndexed() : q; n.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(n.attributes.position.count * 3).fill(0.8), 3)); return n; }));
  const m = new THREE.Mesh(all, steel);
  m.castShadow = m.receiveShadow = true;
  o.add(m); o.position.set(x, y, z);
  L.group.add(o);
  return o;
}

/** Something about your height, under a dust sheet. */
function shroud(L, x, z) {
  const q = new THREE.CylinderGeometry(1, 1, 1, 40, 26, true), { position: at, uv } = q.attributes, dark = new Float32Array(at.count * 3);
  for (let i = 0; i < at.count; i++) {
    const t = 0.5 - at.getY(i), th = Math.atan2(at.getZ(i), at.getX(i)), fold = (Math.sin(th * 7) * 0.6 + Math.sin(th * 11 + 2) * 0.4) * Math.max(0, t - 0.12);
    const r = (t < 0.09 ? 0.135 * Math.sqrt(1 - (1 - t / 0.09) ** 2) : t < 0.24 ? 0.135 + ((t - 0.09) / 0.15) ** 1.7 * 0.16 : 0.295 + (t - 0.24) * 0.1) + fold * 0.075 + 0.22 * Math.exp(-(((t - 0.13) / 0.065) ** 2) - ((th - E + 0.25) / 0.55) ** 2);      // and what it has in its mouth
    at.setXYZ(i, Math.cos(th) * r * 1.12, 0.09 + 1.74 * (1 - t), Math.sin(th) * r * 0.92);
    uv.setXY(i, uv.getX(i) * 2.2, uv.getY(i) * 1.8);
    dark.fill(0.62 + fold * 0.45, i * 3, i * 3 + 3);
  }
  q.setAttribute('color', new THREE.BufferAttribute(dark, 3));
  q.computeVertexNormals();
  const obj = new THREE.Mesh(q, mat('fabric_sheet', { side: THREE.DoubleSide }));
  obj.castShadow = obj.receiveShadow = true;
  obj.position.set(x, 0, z);
  L.group.add(obj);
  return { obj, at: V(x, 1.2, z), solid: L.solid(x - 0.3, 0, z - 0.3, x + 0.3, 1.7, z + 0.3, { body: true }) };
}

/** The front of the tower, thirteen storeys of ten windows, additive. In the upper half of the drawing somebody stands in each; in the lower half nobody does. */
function windows() {
  const c = document.createElement('canvas'), x = c.getContext('2d'), W = 192, H = 180, [l, t, w, h] = [41, 41, 111, 75];      // 64 pixels to the metre
  c.width = W * 4; c.height = H * 4;
  x.fillStyle = '#000'; x.fillRect(0, 0, c.width, c.height);
  for (let i = 0; i < 16; i++) {
    const n = i % 8, tone = ['255,198,120', '232,206,150', '246,180,104', '214,204,160'][(n * 3) % 4], base = t + h;
    x.save(); x.translate(i % 4 * W, (i >> 2) * H); x.beginPath(); x.rect(0, 0, W, H); x.clip();
    let q = x.createRadialGradient(96, 78, 20, 96, 78, 88);
    q.addColorStop(0, `rgba(${tone},.62)`); q.addColorStop(0.5, `rgba(${tone},.27)`); q.addColorStop(1, `rgba(${tone},0)`);
    x.fillStyle = q; x.fillRect(0, 0, W, H);
    q = x.createLinearGradient(0, t, 0, base); q.addColorStop(0, `rgb(${tone})`); q.addColorStop(1, `rgba(${tone},.7)`);
    x.globalAlpha = 0.62 + (n * 3 % 8) * 0.05; x.fillStyle = '#000'; x.fillRect(l, t, w, h); x.fillStyle = q; x.fillRect(l, t, w, h); x.globalAlpha = 1;
    x.fillStyle = 'rgba(40,24,10,.6)'; x.fillRect(l, t, 7 + n * 2.6, h); x.fillRect(l + w - 6 - (n * 5) % 17, t, 40, h);
    if (i < 8) {                                 // one with its arms down, one each with its hands over its ears, its eyes, its mouth
      const X = l + w * (0.32 + (n * 5 % 8) * 0.03), arm = (ex, ey, hx, hy) => [-1, 1].forEach(s => { x.beginPath(); x.moveTo(X + s * 14, base - 26); x.lineTo(X + s * ex, base - ey); x.lineTo(X + s * hx, base - hy); x.stroke(); });
      x.fillStyle = x.strokeStyle = '#070504'; x.lineWidth = 7; x.lineJoin = x.lineCap = 'round';
      x.beginPath(); x.moveTo(X - 17, base); x.lineTo(X - 17.5, base - 24); x.quadraticCurveTo(X - 15, base - 32, X - 5, base - 36); x.lineTo(X + 5, base - 36); x.quadraticCurveTo(X + 15, base - 32, X + 17.5, base - 24); x.lineTo(X + 17, base); x.fill();
      x.beginPath(); x.ellipse(X, base - 47, 7.6, 10.4, 0, 0, 7); x.fill();
      [() => {}, () => arm(27, 35, 8, 48), () => arm(18, 25, 2, 49), () => arm(20, 17, 2, 40)][n % 4]();
    }
    x.fillStyle = '#080604'; x.fillRect(l + 71, t, 4, h); x.fillRect(l + 71, t + 18, w - 71, 3);
    x.restore();
  }
  const list = [];
  for (let s = 0; s < 13; s++) for (let i = 0; i < 10; i++) {
    const q = new THREE.PlaneGeometry(3, 2.8).rotateY(Math.PI).translate(13.5 - i * 3, 4.2 + s * 2.8, -0.03), n = (i * 5 + s * 3 + (i * s) % 7) % 8, uv = q.attributes.uv;
    for (let k = 0; k < 4; k++) uv.setXY(k, (n % 4 + uv.getX(k)) / 4, 1 - ((n >> 2) + 1 - uv.getY(k)) / 4);
    q.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(12).fill(Math.max(0.12, 1 - s * 0.075)), 3));
    list.push(q);
  }
  const map = new THREE.CanvasTexture(c);
  map.colorSpace = THREE.SRGBColorSpace; map.wrapT = THREE.RepeatWrapping;
  return new THREE.Mesh(mergeGeometries(list), new THREE.MeshBasicMaterial({ map, vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, fog: false }));
}
