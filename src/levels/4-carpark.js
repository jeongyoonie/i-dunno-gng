import * as THREE from 'three';
import { Level } from '../engine/world.js';
import { mat } from '../engine/materials.js';
import { Actor, flat as gap } from '../actors/actor.js';
import { Officer } from '../actors/officer.js';
import { Unit } from '../actors/unit.js';
import { landline, clock } from './nightjar.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), BLUE = 0x2a62ff, UP = 2.75, CODE = '1711';

// Three people. route: where they look for her. pt: where they stand with their backs to you long enough.
const CREW = {
  12: { body: 'unit_para', radio: 'ctl_12', done: 'op_4_sd12', sheet: 'jobsheet12', lies: [-4.5, -2.2, Math.PI], route: [
    { x: 1.2, z: -2.7, look: 'w', wait: 2 }, { x: -4.6, z: -1.3, look: 's', say: 'u12_hello', wait: 20 }, { x: -12, z: -3, look: 'w', say: 'u12_radio', wait: 4 }, { x: -5.3, z: -7.6, look: 'w', say: 'u12_call', wait: 9 }, { x: 9.6, z: -2.7, look: 'e', wait: 7 }] },
  7: { body: 'unit_pc', radio: 'ctl_07', done: 'op_4_sd07', sheet: 'jobsheet07', lies: [3.4, -13.1, 0], route: [
    { x: 11.6, z: -13, look: 'e', say: 'u07_safe', wait: 5 }, { x: 9.3, z: -23.4, look: 'n', wait: 9 }, { x: 3.4, z: -23.4, look: 's', wait: 4 }, { x: 3.4, z: -13.1, look: 'e', say: 'u07_ring', wait: 10 }] },
  22: { body: 'unit_pc', radio: 'ctl_22', done: 'op_4_sd22', sheet: 'jobsheet22', lies: [-10.8, -23.8, 0], route: [
    { x: -10.8, z: -23.8, look: 's', say: 'u22_cold', wait: 16 }, { x: -4.8, z: -23.4, look: 'e', say: 'u22_wardrobe', wait: 9 }, { x: -5.6, z: -13, look: 'w', say: 'u22_leah', wait: 10 }, { x: -12, z: -13.2, look: 'w', wait: 5 }] },
};

// The security cameras: what is written on the picture, where each hangs, what it looks at.
const CAMS = [
  ['1 ENTRANCE', [2.6, 3.1, 0.6], [-4.4, 0.7, 9]], ['2 WEST', [-13.7, 2.45, -0.4], [-4, 0.3, -8]], ['3 EAST', [13.7, 2.45, -10.9], [3, 0.3, -16]],
  ['4 STAIRS', [-4.2, 2.45, -21.6], [-12, 0.6, -25.4]], ['5 BOOTH', [7.25, 2.25, 3.55], [5, 0.95, 1.1]], ['6 PLANT', [10.4, 1.9, 2.6], [9.72, 1.45, 0.2]],
].map(([name, at, to], i) => {
  const cam = new THREE.PerspectiveCamera(i === 4 ? 70 : 60, 4 / 3, 0.1, 45);
  cam.position.set(...at); cam.lookAt(...to); cam.updateMatrixWorld();
  return { name, cam, pic: new THREE.WebGLRenderTarget(160, 120, { type: THREE.HalfFloatType }) };
});
const SCREEN = {
  vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `uniform sampler2D pic,text;uniform float time,snow;varying vec2 u;
    float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+floor(time*14.)*3.7)*43758.5453);}
    void main(){vec2 q=u;q.x+=(h(vec2(floor(u.y*120.),1.))-.5)*(.006+snow*.5);
      vec3 c=texture2D(pic,q).rgb;float y=dot(c,vec3(.3,.59,.11));vec3 k=1.-exp(-mix(vec3(y),c,.55)*9.);      // it opens up in the dark, like any cheap camera
      k+=(h(floor(q*vec2(160.,120.)))-.5)*.07;k=mix(k,vec3(h(floor(q*vec2(90.,120.)))),snow);
      k*=(.92+.08*sin(u.y*754.))*(1.-.9*dot(u-.5,u-.5));k=max(k,vec3(texture2D(text,u).r));
      gl_FragColor=vec4(max(k,0.)*vec3(.74,.95,.86)*.95,1.);}`,
};

export const carpark = {
  card: '“Keep pressure on”', clock: '03:12', build,
};

function build(g, cp) {
  const L = new Level(g), { audio: a, player: p, view: v, ui, flags: f, input: I } = g;
  let down = [], units = [], busy = false, open = false, cord = false, typed = '', got = false;       // got: one of them has you
  L.space = 'carpark';
  v.scene.fog.color.set(0x080b11); v.scene.fog.density = 0.028; v.scene.background.set(0x020305); v.sky.intensity = 0.2; v.fx.air = 0.03; v.fx.haze = 0.0055; v.fx.veil = 0.05; v.fx.wet = 0.75; v.fx.expo = 1.25;

  // ── Where the vehicles stand ──
  L.room({ x0: -2.6, z0: 14.16, x1: 0.6, z1: 21, h: 2.5, wall: 'concrete', floor: 'concrete_floor', ceil: 'concrete', skirt: null });       // the underpass comes out here
  L.hole({ x: -1, z: 14.08, face: 'n', w: 3, h: 2.4, jamb: 'concrete' });
  L.room({ x0: -9, z0: 0.16, x1: 2.84, z1: 14, h: 3.4, wall: 'concrete', floor: 'asphalt', ceil: 'concrete', skirt: null });
  L.box('metal_corrugated', -8.99, 0, 5.4, -8.9, 3, 10.4, { solid: false });
  L.sign('AMBULANCES\nONLY', -5.6, 0.004, 12.7, 'u', { w: 2.4, h: 1.1, fg: '#8d897a' }); L.sign('PAY HERE', 2.83, 2.15, 4.4, 'w', { w: 0.9, h: 0.24, fg: '#c9c4b2', bg: '#26302c' });
  for (const [x, z] of [[-8.94, 3.2], [-8.94, 11.2], [2.74, 9.4]]) L.box('metal_paint', x, 0, z, x + 0.1, 3.4, z + 0.1, { solid: false });      // down from the roof, and leaking
  const yard = L.part(() => { for (const [n, x, y, z, f, w, h] of [['stain_drip_1', -8.99, 1.8, 2.4, 'e', 1.8, 2.8], ['stain_drip_2', 2.835, 1.9, 8.2, 'w', 1.8, 2.6], ['grime_edge', 2.835, 0.25, 8, 'w', 11, 0.5], ['stain_drip_1', -5.4, 2, 13.995, 'n', 2, 2.4], ['graffiti_tag', -7.4, 1.3, 13.995, 'n', 1.3, 1.3]]) L.decal(n, x, y, z, f, { w, h }); });
  const amb = L.prop('ambulance', -5.6, 7.6, { yaw: Math.PI, solid: false }), car = L.prop('patrol_car', 0.3, 5.7, { yaw: Math.PI + 0.42, solid: false });
  for (const [x0, z0, x1, z1, h, wall] of [[-6.7, 6.6, -4.5, 11.4, 2.4, true], [-6.7, 4.5, -4.5, 6.6, 2.4], [-4.5, 5.6, -3.75, 6.4, 2], [-7.1, 5.6, -6.7, 6.4, 2], [-0.85, 3.7, 1.35, 7.8, 1.4, true]]) L.solid(x0, 0, z0, x1, h, z1, { wall });      // you can reach into the cab

  // ── The booth ──
  L.room({ x0: 3, z0: 0.16, x1: 7.4, z1: 3.7, h: 2.4, wall: 'corridor', floor: 'lino', ceil: 'ceiling_tile' });
  L.door({ x: 2.92, z: 2.4, face: 'w', hinge: 'r', open: 0.6 });
  const gate = L.door({ x: 3.95, z: 0.08, face: 'n', prop: 'fire_door', w: 0.92, h: 2.05, hinge: 'r', swing: 1, locked: 'never', metal: true });
  L.hole({ x: 6.2, z: 0.08, face: 'n', w: 2.1, h: 0.66, sill: 1.6, jamb: 'metal_paint' });
  L.sheet('wired_glass', V(5.15, 1.6, 0.08), V(1, 0, 0), V(0, 1, 0), [0, 2.1], [0, 0.66], () => 1);
  L.solid(5.15, 1.6, 0.04, 7.25, 2.26, 0.12, { wall: true });
  const desk = L.prop('booth_desk', 6.42, 0.62);
  L.prop('office_chair', 6.95, 2.5, { yaw: 2.2 }); L.prop('noticeboard', 6.7, 3.7, { y: 1.45, face: 'n', solid: false }); L.prop('radiator', 4.35, 3.7, { y: 0.45, face: 'n', solid: false }); L.prop('bin_bag', 3.35, 3.35, { solid: false }); L.decal('mould', 3.005, 2, 1.1, 'e', { w: 1.2, h: 0.8 }); L.decal('stain_drip_2', 5.2, 1.5, 3.695, 'n', { w: 1, h: 1.7 });
  L.light({ x: 6.4, y: 1.25, z: 1.2, color: 0xa8cfc4, i: 0.8, d: 4, air: 0.25, kind: 'tv' });
  const strip = L.light({ x: 6.3, y: 2.2, z: 2.8, color: 0xd8e6dc, i: 5, d: 7, kind: 'tube', on: false });

  // ── The bays ──
  L.room({ x0: -14, z0: -26, x1: 14, z1: 0, h: UP, wall: 'concrete', floor: 'concrete_floor', ceil: 'concrete', skirt: null });
  L.hole({ x: -3.08, z: 0.08, face: 'n', w: 11.5, h: 2.6, jamb: 'concrete' });
  L.sheet('chainlink', V(-8.83, 0, 0.08), V(1, 0, 0), V(0, 1, 0), [0, 11.5], [0, 2.6], () => 1);
  L.solid(-8.9, 0, 0.04, 2.7, 2.6, 0.12, { clear: true });
  for (const z of [-5.2, -10.6, -15.6, -21]) {
    L.box('concrete', -14, 2.5, z - 0.16, 14, UP, z + 0.16, { solid: false });
    for (const x of [-10.5, -3.5, 3.5, 10.5]) L.prop('pillar', x, z, { yaw: Math.PI / 2 * (Math.round(x * 2 + z) & 3) }).solid.wall = true;
  }
  // pipes along the ceiling, tubes that nobody has changed, a number to remember where you left it, and what runs down the walls
  for (const [x0, y0, z0, x1, y1, z1] of [[-14, 2.3, -2.1, 14, 2.42, -1.98], [-14, 2.36, -1.8, 14, 2.42, -1.74], [-14, 2.3, -13.3, 14, 2.42, -13.18], [6.9, 2.18, -26, 7.02, 2.3, 0], [-7.6, 2.18, -26, -7.2, 2.26, 0]]) L.box('metal_paint', x0, y0, z0, x1, y1, z1, { solid: false });
  for (const [x, z] of [[-7.4, -3.4], [0, -3.4], [7.6, -3.4], [-7.4, -8], [0, -8], [-7.4, -13.4], [0, -18.4], [-7.4, -23.6], [0, -23.6]]) L.prop('strip_light', x, z, { y: UP, yaw: Math.PI / 2, solid: false });
  L.sign('B1', 13.99, 1.6, -13.2, 'w', { w: 1.7, h: 1.5, fg: '#7d7a6c' }); L.sign('B1', -2.2, 1.6, -25.99, 's', { w: 1.7, h: 1.5, fg: '#7d7a6c' });
  const marks = L.part(() => { for (const [n, x, y, z, f, w, h] of [['grime_edge', 0, 0.3, -25.993, 's', 28, 0.6], ['grime_edge', 13.993, 0.3, -13, 'w', 26, 0.6], ['grime_edge', -13.993, 0.3, -13, 'e', 26, 0.6], ['stain_drip_1', 13.992, 1.5, -21, 'w', 1.8, 2.5], ['stain_drip_2', -13.992, 1.5, -5.4, 'e', 1.8, 2.5], ['stain_drip_1', 5.6, 1.5, -25.992, 's', 1.8, 2.5], ['stain_damp', -4.6, UP - 0.004, -3.2, 'd', 2.6, 2.6], ['crack_1', -13.99, 1.4, -19.8, 'e', 1.5, 1.5]]) L.decal(n, x, y, z, f, { w, h }); });
  // four lots, so that a torch only has to light the one it points at
  for (const lot of [[['b', -12.3, -8, 0], ['a', -7.6, -7.7, Math.PI]], [['a', -0.9, -7.8, 0.03], ['b', 1.7, -8, Math.PI], ['a', 6.7, -7.7, 0.02], ['a', 12.5, -7.9, Math.PI]],
    [['a', -8.4, -18.2, 0], ['b', -1.2, -18.4, Math.PI]], [['b', 6.2, -18.3, -0.04], ['a', 12.3, -18.2, Math.PI]]]) L.part(() => { for (const [n, x, z, yaw] of lot) L.prop('car_' + n, x, z, { yaw }).solid.wall = true; });

  // white lines, and what people leave
  for (const [z0, xs] of [[-10.4, [-13.6, -11, -8.9, -6.3, -4.1, -2.2, 0.4, 3, 5.4, 8, 11.2, 13.7]], [-20.7, [-12.3, -9.7, -7.1, -4.8, -2.5, 0.1, 2.5, 4.9, 7.5, 11, 13.6]]]) for (const x of xs) L.box('flat_b9b5a6', x - 0.05, 0, z0, x + 0.05, 0.003, z0 + 4.8, { solid: false });
  L.prop('pushchair', 13.2, -12.7, { yaw: -1.9 }); L.prop('wheelie_bin', 13.2, -25.3, { yaw: 0.1 }); L.prop('wheelie_bin', 12.4, -25.4, { yaw: -0.2 });
  L.prop('cone', -2.4, 12.6); L.prop('cone', 0.5, 12.9); L.prop('ticket_machine', 2.6, 4.4, { face: 'w' });
  for (const [n, x, z, w, h, rot = 0] of [['oil', 9.3, -18.3, 1.3, 1.3], ['oil', -4.2, -8.2, 1.1, 1.1, 2], ['tyre', 0.2, -13.3, 0.5, 4, 1.5], ['puddle', -2.6, -3.6, 1.8, 1.5], ['puddle', 5.2, -13.6, 1.4, 1.9, 1], ['litter', -12.9, -24.9, 1, 1], ['puddle', -1.7, 10.6, 2, 2.4], ['leaves', -0.4, 14.6, 1.4, 1.4]]) L.decal(n, x, 0.003, z, 'u', { w, h, rot });
  L.decal('graffiti_rang', 9.3, 1.5, -25.995, 's', { w: 1.9, h: 0.95 }); L.decal('graffiti_heard', -13.995, 1.5, -13.2, 'e', { w: 2.6, h: 1.04 });       // where 7 stands with a torch, and where 22 does
  L.decal('stain_damp', 6, UP - 0.004, -13, 'd', { w: 2, h: 2 }); L.decal('stain_drip_2', 13.995, 1.7, -8.8, 'w'); L.decal('stain_drip_1', -9.4, 1.75, -25.995, 's');
  L.decal('calendar', 7.395, 1.5, 2.5, 'w'); L.decal('notice_b', 4.1, 1.5, 3.695, 'n'); clock(L, 5.6, 1.95, 3.7, 'n');

  // ── The way out, and the stairs behind it ──
  const exit = L.door({ x: -11.6, z: -26.08, face: 's', prop: 'fire_door', w: 0.92, h: 2.05, swing: -1, locked: 'never', metal: true });
  L.decal('exit_sign', -11.6, 2.3, -25.995, 's', { w: 0.5, h: 0.2 });
  let tel;
  const well = L.part(() => {
    L.room({ x0: -13.2, z0: -31.5, x1: -10, z1: -26.16, h: 4.8, wall: 'corridor', floor: 'terrazzo', ceil: 'concrete', skirt: null });
    L.stairs({ x0: -13.2, z0: -30.4, x1: -12, z1: -27, y0: 2.4, y1: 0 });
    L.box('concrete', -13.2, 2.2, -31.5, -10, 2.4, -30.4, { floor: true });
    L.solid(-12.05, 0, -30.4, -11.95, 3.3, -27.9, { clear: true });
    L.hole({ x: -10.8, z: -31.58, y: 0, face: 's', w: 0.94, h: 2.07, sill: 2.4, jamb: 'metal_paint' });       // in the wall of the stairwell, which begins a storey lower
    L.door({ x: -10.8, z: -31.58, y: 2.4, face: 's', prop: 'fire_door', w: 0.92, h: 2.05, label: 'door', metal: true });
    const shelf = L.prop('hall_table', -10.3, -28.6, { face: 'w' }), lamp = L.prop('bulkhead_light', -10, -27.4, { y: 2.3, face: 'w', solid: false });
    tel = landline(L, L.prop('landline', -10.32, -28.6, { y: shelf.box.max.y, face: 'w', live: true, solid: false }), { say: 'le_4_phone', cp: 'exit', after: function* () {} });
    L.light({ x: -10.3, y: 2.3, z: -27.4, color: 0xffd9a0, i: 5, d: 9, mesh: lamp.parts.lamp });
    for (const [n, x, y, z, f, w, h] of [['stain_drip_1', -13.19, 1.6, -26.9, 'e', 1.2, 2.2], ['mould', -10.01, 1.9, -30.3, 'w', 1.4, 1.2], ['puddle', -11, 0.003, -29.6, 'u', 1.5, 1.8], ['litter', -10.6, 0.003, -27.2, 'u', 1, 1], ['graffiti_tag', -13.19, 3.5, -29.2, 'e', 1, 1], ['notice_a', -10.01, 1.5, -29.4, 'w', 0.3, 0.42]]) L.decal(n, x, y, z, f, { w, h });
    L.box('metal_paint', -13.16, 0, -26.32, -13.04, 4.8, -26.2, { solid: false });
    L.decal('exit_sign', -10.8, 4.62, -31.49, 's', { w: 0.4, h: 0.16 }); L.light({ x: -10.9, y: 4.4, z: -31, color: 0x9ff0b8, i: 1.3, d: 5 });
    L.room({ x0: -12, z0: -34, x1: -9.6, z1: -31.66, y: 2.4, h: 2.4, wall: 'plasterboard', floor: 'carpet_tile', ceil: 'ceiling_tile' });
  });

  // ── A room nobody can get into, only a camera ──
  const plant = L.part(() => {
    L.room({ x0: 8.4, z0: 0.16, x1: 11.4, z1: 3.2, h: 2.4, wall: 'concrete', floor: 'concrete_floor', ceil: 'concrete', skirt: null });
    L.sign('BOOTH DOOR', 9.75, 1.85, 0.165, 's', { w: 1.7, h: 0.34, fg: '#cfccc0' }); L.sign(CODE, 9.75, 1.25, 0.165, 's', { w: 1.7, h: 0.95, fg: '#cfccc0' });
    L.light({ x: 10.6, y: 2, z: 1.8, color: 0xffd9a0, i: 1.2, d: 4 });
  });

  // ── Lamps ──
  const beacons = [[amb, V(-5.6, 2.3, 6.32), 0], [car, V(0.3, 1.66, 5.7), 2.2]].map(([o, at, off]) => ({ at, off, on: true, lamp: L.light({ x: at.x, y: at.y + 0.25, z: at.z, color: BLUE, i: 2, d: 7, mesh: o.parts.beacon, glow: 5 }) }));
  L.light({ x: -5.6, y: 1.7, z: 11.5, color: 0xffe2b8, i: 7, d: 8, mesh: amb.parts.lamp });      // it stands with its back doors open, and the light on
  L.light({ x: -11.6, y: 2.2, z: -25.6, color: 0x9ff0b8, i: 1.8, d: 6 });
  L.light({ x: 7.6, y: UP - 0.25, z: -13.4, color: 0xd6ead8, i: 4.5, d: 10, kind: 'dying', mesh: L.prop('strip_light', 7.6, -13.4, { y: UP, yaw: Math.PI / 2, solid: false }).parts.tube });

  L.light({ x: -7.4, y: UP - 0.25, z: -18.4, color: 0xcfe6d4, i: 2.4, d: 9, kind: 'tube', mesh: L.prop('strip_light', -7.4, -18.4, { y: UP, yaw: Math.PI / 2, solid: false }).parts.tube });
  const spill = L.light({ x: -3.4, y: 1.9, z: -0.8, color: BLUE, i: 0, d: 14, air: 0.25 });      // what comes through the fence

  /** The two shadowed lamps are for the two torches that matter. What they do not need is the blue light, going round. */
  const free = [0, 0];
  const lamps = () => {
    const near = units.filter(u => !u.down).sort((q, r) => gap(q.pos, p.pos) - gap(r.pos, p.pos) - (q.hero >= 0) + (r.hero >= 0)), lit = near.filter((u, i) => !i || (i === 1 && gap(u.pos, p.pos) < (u.hero < 0 ? 10 : 12)));
    for (const u of units) if (!lit.includes(u)) u.hero = -1; else u.dim = Math.min(1, u.dim + g.dt * 3);
    for (const u of lit) if (u.hero < 0) { u.hero = [0, 1].find(i => !units.some(q => q.hero === i)); u.dim = 0; }
    const on = beacons.filter(b => b.on);
    [0, 1].forEach(i => {
      if (units.some(u => u.hero === i)) { free[i] = 0; return; }
      const h = v.heroes[i], b = on.shift(), t = g.time * 2.6 + (b?.off ?? 0);
      h.intensity = b ? 520 * (free[i] = Math.min(1, free[i] + g.dt * 2)) : 0;
      if (!b) return;
      h.color.set(BLUE); h.angle = 0.5; h.penumbra = 0.9;
      h.position.copy(b.at); h.target.position.set(b.at.x + Math.sin(t), b.at.y - 0.1, b.at.z + Math.cos(t)); h.target.updateMatrixWorld();
    });
    spill.i = 6 * Math.max(...beacons.map(b => (b.on ? Math.max(0, -Math.cos(g.time * 2.6 + b.off)) ** 3 : 0)));
    for (const b of beacons) { b.lamp.on = b.on; b.lamp.i = 1 + 2.4 * Math.max(0, Math.cos(g.time * 2.6 + b.off - Math.atan2(p.pos.x - b.at.x, p.pos.z - b.at.z))) ** 3; }
  };

  // ── The cameras ──
  const you = new Actor(L, 'you', { clip: 'stand' }), him = new Officer(L, { x: 0, y: -60, z: 0 });
  him.deaf = true; him.stare = false;
  you.obj.visible = him.obj.visible = false;
  const tv = CAMS.map(({ name, cam, pic }, i) => {
    const c = document.createElement('canvas'), x = c.getContext('2d');
    c.width = 160; c.height = 120;
    x.fillStyle = '#fff'; x.font = '600 14px Barlow'; x.fillText(name, 9, 18); x.fillText('03:12', 113, 113);
    const face = new THREE.Mesh(new THREE.PlaneGeometry(0.322, 0.242), new THREE.ShaderMaterial({ ...SCREEN, uniforms: { pic: { value: pic.texture }, text: { value: new THREE.CanvasTexture(c) }, time: { value: 0 }, snow: { value: 0 } } }));
    face.position.z = 0.004;
    desk.parts['screen' + (i + 1)].add(face);
    return { cam, pic, face, look: face.material.uniforms, at: face.getWorldPosition(V()) };
  });
  const inBooth = () => p.pos.x > 2.6 && p.pos.x < 7.5 && p.pos.z > -0.3 && p.pos.z < 3.8;
  /** How far the middle of the picture is from this point, as an angle. */
  const off = at => { const c = v.cam, d = at.clone().sub(c.position); return d.length() > 2.6 ? 9 : d.angleTo(c.getWorldDirection(V())); };
  // Lean in to one of them. Left and right go to the next.
  let close = null;
  function* lean(i) {
    close = tv[i];
    p.frozen = true; p.look = false;
    p.grip = { label: 'Step back', k: 0 };
    g.tween(v.fx, 'fov', 28, 0.4);
    yield 0.1;
    for (const t0 = g.time; !I.hit('use') && !I.held('back') && !I.held('fwd'); ) {
      if (g.time > t0 + 1.8) p.grip = null;
      i = (i + 6 + I.hit('right') - I.hit('left')) % 6;
      close = tv[i]; p.aim = { at: close.at, speed: 9 }; p.stoop = close.at.y + 0.16;
      yield;
    }
    close = p.grip = p.aim = p.stoop = null;
    p.frozen = false; p.look = true;
    I.end();                              // the E that ends it must not begin it again
    g.tween(v.fx, 'fov', 62, 0.3);
  }
  tv.forEach((t, i) => L.use({ at: t.at, r: 0.14, dist: 1.5, label: `Look closer at ${i + 1}`, act: () => lean(i) }));
  // Twenty pictures a second between the six of them, every other one for the screen you are looking at.
  let turn = 0, due = 0;
  const cctv = () => {
    for (const { look } of tv) { look.time.value = g.time; look.snow.value = Math.max(0, look.snow.value - g.dt * 4); }
    if (!inBooth() || g.time < due) return;
    due = g.time + 0.049;
    const { cam, pic } = ++turn % 2 ? tv[(turn >> 1) % 6] : close ?? tv[4];
    you.pos.copy(p.pos); you.yaw = you.toYaw = p.yaw + Math.PI;
    you.show(); him.show();
    for (const t of tv) t.face.visible = false;          // a camera that sees its own picture
    you.obj.visible = him.obj.visible = plant.visible = true;
    v.feed(cam, pic);
    you.obj.visible = him.obj.visible = plant.visible = false;
    for (const t of tv) t.face.visible = true;
  };

  /** With the light off, eyes get used to the dark. */
  const eyes = () => { const to = p.light || p.pos.z > 0.1 ? 0.2 : 2.3; v.sky.intensity += (to - v.sky.intensity) * Math.min(1, g.dt * (to > v.sky.intensity ? 0.7 : 5)); };

  L.tick = () => { lamps(); cctv(); eyes(); well.visible = exit.open > 0 || p.pos.z < -26; marks.visible = p.pos.z < 1; yard.visible = p.pos.z > -4; };

  // ── The door out of the booth: a code, and a telephone cord wound round the handle ──
  L.box('metal_paint', 4.47, 0, 0.16, 4.52, 2.4, 0.21, { solid: false });
  const wound = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(Array.from({ length: 320 }, (_, i) => {
    const t = Math.min(1, i / 150), w = t * 10.5 * Math.PI, c = Math.max(0, (i - 150) / 169), k = c * 95, r = Math.min(1, c * 8) * 0.011;      // five turns round the handle and the pipe, and a tail that has kept its curl
    return V(4.41 + Math.cos(w) * 0.105 + c * 0.03 + Math.sin(c * 5) * 0.03 + Math.cos(k) * r, 0.985 + t * 0.115 + Math.sin(w * 0.37 + 1) * 0.012 - c * 0.55, 0.215 + Math.sin(w) * 0.04 + Math.sin(k) * r);
  })), 1100, 0.0062, 5), new THREE.MeshStandardMaterial({ color: 0x8d8872, roughness: 0.5 }));
  wound.castShadow = true;
  L.group.add(wound);
  const pad = V(4.74, 1.36, 0.19);
  L.box('metal_33322f', 4.62, 1.2, 0.16, 4.86, 1.52, 0.185, { solid: false });
  L.sign('1 2 3\n4 5 6\n7 8 9\n0', pad.x, pad.y, 0.186, 's', { w: 0.2, h: 0.27, fg: '#e8e4d2', font: '400 100px "Plex Mono"', px: 200, emissive: 0.25 });
  const press = k => {
    typed += k;
    a.play('keypad', { at: pad, vol: 0.6 }); ui.note1(typed.padEnd(4, '–').split('').join(' '));
    if (typed.length < 4) return;
    if (typed === CODE) { open = true; a.play('keypad_ok', { at: pad, vol: 0.8 }); } else a.play('keypad_no', { at: pad, vol: 0.8 });
    typed = '';
  };
  for (const [r, row] of ['123', '456', '789', ' 0'].entries()) for (const [c, k] of [...row].entries()) if (k > ' ') L.use({ at: [pad.x + (c - 1) * 0.066, pad.y + 0.088 - r * 0.06, pad.z], r: 0.02, dist: 1.1, label: `Press ${k}`, when: () => !open, act: () => press(k) });
  L.use({ at: gate.at, r: 0.45, dist: 1.6, label: 'Open the door', when: () => !open && !cord, act: () => { a.play('door_locked', { at: gate.at, vol: 0.7 }); ui.note1('Locked, and tied shut from this side.'); } });
  L.use({ at: [4.4, 1.05, 0.2], r: 0.45, dist: 1.6, first: 1, hold: 2.4, label: 'Unwind the cord', when: () => open && !cord, act: () => { take(); } });
  const take = () => { cord = true; p.hammer = false; wound.visible = false; gate.locked = false; };

  // ── The cab ──
  const pass = L.prop('pass', -4.98, 5.69, { y: 1.446, live: true, solid: false });
  L.light({ x: -5.5, y: 1.5, z: 5.6, color: 0x9fd0e8, i: 2, d: 3, mesh: amb.parts.screen });
  L.use({ at: [-5.55, 1.5, 5.8], r: 0.12, dist: 2.3, label: 'Read the screen', act: () => ui.read('ambulance') });
  const keep = () => { f.pass = g.save.flags.pass = true; pass.obj.visible = false; a.play('pickup', { vol: 0.5 }); ui.note1('A staff pass.'); };
  L.use({ at: pass.box.getCenter(V()), r: 0.12, dist: 2.1, label: 'Take the pass', when: () => !f.pass, act: keep });

  // ── The three ──
  const FIRST = { 12: 1, 7: 1, 22: 0 };       // 22 begins by standing in front of the way out
  const recruit = (n, route) => {
    const u = new Unit(L, CREW[n].body, { as: 'UNIT ' + String(n).padStart(2, 0), at: FIRST[n], route: route.map(q => ({ ...q })) });
    u.n = n; u.held = true;
    units.push(u);
    L.use({ at: u.headAt, r: 0.55, dist: 1.5, first: 1, swing: true, hold: 0.5, label: 'Use the cord', when: () => cord && !busy && u.open() && !units.some(q => q.busy), act: () => strangle(u) });
    L.use({ at: u.pos, r: 0.8, dist: 1.9, label: 'Go through the pockets', when: () => u.down && !busy, act: function* () { yield ui.read(CREW[n].sheet); if (!f.pass) keep(); } });
    return u;
  };
  const farthest = route => route.reduce((b, s, i) => (gap(s, p.pos) > gap(route[b], p.pos) ? i : b), 0);
  /** Put them on their rounds, those that are left beginning as far from you as their rounds go. The others lie where they fell. */
  const muster = () => {
    for (const { n, x, z, yaw } of down) { const u = recruit(n, [{ x, z }]); u.yaw = u.toYaw = yaw; u.lie(true); }
    for (const n of [12, 7, 22]) if (!down.some(d => d.n === n)) {
      const { route } = CREW[n], far = down.length ? farthest(route) : 0;
      recruit(n, [...route.slice(far), ...route.slice(0, far)]);
    }
    if (down.some(d => d.n === 12)) beacons[0].on = false;
    if (down.filter(d => d.n !== 12).length === 2) beacons[1].on = false;
  };
  const alive = () => units.filter(u => !u.down);

  // Caught. It is a hand on your arm.
  L.caught = u => {
    if (got || g.over) return;
    got = true;
    g.tasks.forEach(t => t.stop());
    units.forEach(q => { q.held = true; q.halt(); });
    Object.assign(p, { frozen: true, hasPhone: true, cord: false, pulling: false, grip: null, stoop: null, aim: { at: u.headAt, speed: 3.5 } });
    f.slip = false;
    g.hush(); g.bed(null, 0, 2);
    a.play('cloth', { bus: 'head', vol: 0.6 }); p.shake = 0.3;
    u.near = true; u.stare = V(p.pos.x, 0.2, p.pos.z);                 // the light comes down, out of your eyes
    u.turn(p.pos); u.play('radio');
    g.run(function* () {
      yield 0.8;
      yield u.says('u_caught');
      yield 0.7;
      yield g.say('op_4_caught');
      v.fx.glitch = 1.5; a.play('interference', { bus: 'head', vol: 0.4 });
      yield 0.35;
      for (const k of ['turns', 'turnsSomebody', 'time']) g.save.stats[k] = g.stats[k];       // the rest never happened
      g.resume();
    }, L);
  };

  /** He comes to listen, and stands where the torch is going to find him. Nobody says a word about it. */
  const attend = (u, near, clip) => {
    const { d, x, z } = [0.36, -0.36].map(s => {
      const a = V(u.pos.x, 1, u.pos.z), to = V(Math.sin(u.yaw + s), 0, Math.cos(u.yaw + s)), d = Math.min(near, L.ray(a, a.clone().addScaledVector(to, 6)) - 0.45);
      return { d, x: a.x + to.x * d, z: a.z + to.z * d };
    }).sort((q, r) => r.d - q.d)[0];
    if (d < 1) return;
    him.pos.set(x, 0, z); him.yaw = him.toYaw = Math.atan2(u.pos.x - x, u.pos.z - z);
    him.play(clip, { fade: 0 }); him.obj.visible = true;
    return him.pos;
  };
  const gone = () => { him.pos.y = -60; him.obj.visible = false; };

  // Ten seconds, with your own hands. Open them before that, and they live.
  const holding = () => I.held('use') || I.held('swing');
  function* strangle(u) {
    const n = down.length, from = p.pos.clone(), to = V(u.pos.x - Math.sin(u.yaw) * 0.46, 0, u.pos.z - Math.cos(u.yaw) * 0.46), nape = V(), lines = n ? [[1.2, 'op_4_doingwell'], [3.4, 'op_4_count']] : [[0.6, 'op_4_pressure'], [4.4, 'op_4_count']];
    busy = u.held = true;
    u.mind.stop(); u.halt(); u.stare = null; u.toYaw = u.yaw;
    for (const q of alive()) if (q !== u) { q.held = true; q.at = farthest(q.path); q.think(q.patrol()); }       // nobody comes this way
    Object.assign(p, { frozen: true, crouch: false, light: false, hasPhone: false, cord: true, pulling: true, stoop: 1.6, aim: { at: nape, speed: 9 }, grip: { label: 'Keep hold', k: 0 } });
    g.noBreath = true;
    g.hush(); g.bed(null, 0, 0.2);
    a.play('cord_tight', { bus: 'head', vol: 0.8 });
    u.play('choke', { once: true, fade: 0.12, rate: (u.c.clips.choke?.duration ?? 10) / 10 });
    u.drop(n === 1 ? attend(u, 3.8, 'idle') : n === 2 ? attend(u, 1.5, 'stand_listen') : null);
    const throat = u.sound('choke', { loop: true, vol: 0.9 });
    let t = 0, loose = 0;
    while (t < 10 && loose < 0.3) {
      yield;
      t += g.dt; loose = holding() ? 0 : loose + g.dt;
      p.grip.k = t / 10;
      p.pos.lerpVectors(from, to, Math.min(1, t / 0.35));
      nape.copy(u.headAt).y -= 0.1;
      p.stoop = 1.6 - 0.5 * THREE.MathUtils.smoothstep(t, 5.4, 7.6);
      p.shake = Math.max(p.shake, 0.1 + 0.12 * Math.abs(Math.sin(t * 2.3)) * (1 - t / 12));
      g.scare = 0.7;
      f.slip = !n && t > 4.3 && t < 5.4;                // one line of the count is not his
      if (t > lines[0]?.[0]) g.say(lines.shift()[1]);
    }
    throat.stop(0.08);
    f.slip = g.noBreath = false;
    p.grip = null; p.pulling = false;
    gone();
    yield* (t < 10 ? letGo(u) : stoodDown(u, n));
  }

  function* letGo(u) {
    Object.assign(p, { cord: false, hasPhone: true, frozen: false, aim: null, stoop: null });
    g.hush(); g.bed('amb_carpark', 0.4, 4);
    u.sound('hurt_2', { vol: 0.9 }); u.play('startle', { once: true });
    busy = false; u.hurt = true;
    yield 1.1;
    g.say('op_4_harder');
    yield 2.6;
    u.fallen.o.removeFromParent(); u.fallen = null;
    alive().forEach(q => { q.held = false; });
    u.busy = u.sure = false; u.notice = 2;                // they have seen you
  }

  function* stoodDown(u, n) {
    u.lie();
    p.aim = { at: V(u.pos.x + Math.sin(u.yaw) * 0.6, 0.15, u.pos.z + Math.cos(u.yaw) * 0.6), speed: 3 };
    a.play('body_fall', { at: u.pos, vol: 0.9 });
    down = f.down = [...down, { n: u.n, x: u.pos.x, z: u.pos.z, yaw: u.yaw }];
    g.stats.units = down.length;
    g.fear = 0;
    yield 1.5;
    if (!n) g.say('op_4_letgo');
    const t0 = g.time;
    yield () => !holding() || g.time > t0 + 9;
    a.play('cloth', { bus: 'head', vol: 0.5 });
    Object.assign(p, { cord: false, hasPhone: true, stoop: null });
    yield 0.8;
    p.aim = null; p.frozen = busy = false;
    alive().forEach(q => { q.held = false; });
    yield 1.6;
    a.play('radio_blip', { at: u.pos, vol: 0.7 });
    yield 0.3;
    yield g.say(CREW[u.n].radio, { at: u.headAt, lp: 3000 });
    yield 1.2;
    Object.assign(g.phone, { unit: u.as, eta: 'STOOD DOWN' }); a.play('radio_blip', { bus: 'phone', vol: 0.5 });
    if (u.n === 12) beacons[0].on = false; else if (!alive().some(q => q.n !== 12)) beacons[1].on = false;       // that was their light
    yield g.say(CREW[u.n].done);
    if (down.length === 1) g.checkpoint('one');
    if (down.length === 2) g.checkpoint('two');
    yield 0.7;
    yield g.say(['op_4_twomore', 'op_4_onemore', 'op_4_done'][n]);
    if (n < 2) { g.bed('amb_carpark', 0.3 - n * 0.12, 8); return; }
    g.did(); g.todo('exit');
    a.play('buzzer', { at: exit.at, vol: 0.9, ref: 4 });
    exit.locked = false; exit.set(1, { speed: 1.2 });
  }

  // ── 1. No sound at all ──
  function* arriving() {
    p.put(-1, 0, 20, 0);
    v.fx.fade = 1; g.fade(0, 3);
    yield 4;
    yield g.say('op_4_three'); yield 0.7;
    yield g.say('op_4_notfor'); yield 1.4;
    yield g.say('op_4_stand'); yield 0.6;
    g.todo('booth');
    yield g.say('op_4_booth');
    yield* g.wait(() => inBooth(), ['op_4_booth'], 19);
    yield* watching();
  }

  // ── 2. The booth ──
  function* watching() {
    g.checkpoint('booth', cp === 'booth');
    muster();
    g.bed('amb_carpark', 0.4, 6);
    g.run(company(), L);
    let t = 0;
    yield* g.wait(() => (t += tv.some(q => off(q.at) < 0.5) ? g.dt : 0) > 3, ['op_4_booth'], 19);
    g.did(); g.todo('stand');
    // the sixth picture tears, now and then: there is something on it
    for (let next = g.time + 7; !open; ) { yield; if (g.time > next) { next = g.time + 9; tv[5].look.snow.value = 1.5; a.play('interference', { at: tv[5].at, vol: 0.3, ref: 0.8 }); } }
    a.play('buzzer', { at: gate.at, vol: 0.5 });
    yield () => cord;
    for (const u of units) { u.pos.set(u.path[0].x, 0, u.path[0].z); u.at = FIRST[u.n]; u.think(u.patrol()); }       // behind your back: the first of them is always there to be seen
    yield* bays();
  }

  // On camera 5 there is you, from behind. Then there is somebody behind you. He is only ever on the screen.
  function* company() {
    const five = tv[4];
    let n = 0, looked = false, away = 0, told = false, since = 0, turns = g.stats.turns;
    const place = (x, z, clip = 'idle') => { him.pos.set(x, 0, z); him.yaw = him.toYaw = Math.atan2(p.pos.x - x, p.pos.z - z); him.play(clip, { once: clip !== 'idle', fade: 0, at: clip === 'idle' ? 0 : 1 }); };
    place(-3, 10.2);
    for (;;) {
      yield;
      const o = inBooth() ? off(five.at) : 9;
      if (g.stats.turns > turns) { turns = g.stats.turns; if (n) g.stats.turnsSomebody++; }
      if (o < (looked ? 0.6 : 0.42)) {
        away = 0;
        if (!looked) {
          looked = true; since = g.time;
          if (n) five.look.snow.value = 1.3;
          if (n === 1) place(3.45, 2.45);
          if (n === 2) place(4.5, 2.5);
          if (n > 2) { const d = p.dir(V()); place(Math.min(7, Math.max(3.4, p.pos.x - d.x * 0.7)), Math.min(3.3, Math.max(0.6, p.pos.z - d.z * 0.7)), 'stand_listen'); }
        }
        if (n && !told && g.time > since + 1.2) { told = true; g.say('op_4_mind'); }
      } else if (looked && (away += g.dt) > 0.5) { looked = false; n++; gone(); }
    }
  }

  // Until you are out of there. Then the light is on in the booth, and he is at its window, for whoever looks back, until they look away or come nearer.
  function* behind() {
    const pane = V(6.3, 1.95, -0.1);
    yield () => p.pos.z < -3 && !L.seen(pane, 0.3);
    if (down.length || busy) return;
    him.pos.set(6.3, 0, 1.3); him.yaw = him.toYaw = Math.PI; him.play('idle', { fade: 0 }); him.obj.visible = strip.on = true;
    let t = 0;
    yield () => (t += L.seen(pane) ? g.dt : 0) > 0.7 || busy || p.pos.z > -3;
    yield () => !L.seen(pane, 0.2) || busy || p.pos.z > -3;
    strip.on = false;
    if (!busy) gone();
  }

  // ── 3. The bays ──
  function* bays() {
    if (!down.length) g.checkpoint('arena', cp === 'arena');
    units.forEach(u => { u.held = u.down; u.path.forEach(s => { s.said = false; }); });
    if (p.light) ui.note1(g.input.touch ? 'Light turns the light off' : 'F turns the light off');
    g.run(radios(), L);
    if (!down.length) g.run(behind(), L);
    let told = down.length > 0, quiet = 0, k = 0;
    for (;;) {
      yield;
      const left = alive(), near = left.some(u => gap(u.pos, p.pos) < 5);
      if (!left.length) return;
      if (near && g.opTalking && !busy) g.hush();          // he knows when to be quiet
      if (busy || near || g.time < g.freeAt) { quiet = 0; continue; }
      quiet += g.dt;
      if (!told && !inBooth() && left.some(u => L.seen(u.headAt))) { told = true; g.say('op_4_alone'); g.say('op_4_cord', { gap: 1 }); }
      if (quiet > 21) { quiet = 0; g.say([['op_4_alone', 'op_4_stand'], ['op_4_twomore', 'op_4_alone'], ['op_4_onemore', 'op_4_alone']][down.length][k++ % 2]); }
    }
  }
  /** Somebody goes on asking. */
  function* radios() {
    for (;;) {
      yield 16 + Math.random() * 14;
      const [u] = units.filter(q => q.down && gap(q.pos, p.pos) < 13).sort(() => Math.random() - 0.5);
      if (!u || busy) continue;
      a.play('radio_blip', { at: u.pos, vol: 0.6 });
      yield 0.3;
      yield g.say(u.n === 12 ? 'ctl_12b' : CREW[u.n].radio, { at: u.headAt, lp: 3000, vol: 0.8 });
    }
  }

  // ── The way out. Any pass opens it, whatever he says ──
  L.box('metal_33322f', -10.92, 1.1, -26, -10.8, 1.3, -25.97, { solid: false });
  L.sign('STAFF PASS', -10.86, 1.38, -25.995, 's', { w: 0.3, h: 0.07 });
  L.use({ at: [-10.95, 1.2, -25.95], r: 0.55, dist: 1.6, label: () => (f.pass ? 'Use the pass' : 'Try the door'), when: () => exit.want < 0.5 && exit.locked, act: () => {
    if (!f.pass) { a.play('door_locked', { at: exit.at, vol: 0.7 }); p.noise(5); ui.note1('It wants a staff pass.'); return; }
    a.play('keypad_ok', { at: exit.at, vol: 0.5 }); p.noise(3);
    exit.set(1);
  } });
  L.zone([-13.2, -31.4, -10, -26.7], () => g.run(stairwell(), L));

  // ── 4. The stairs ──
  function* stairwell() {
    exit.set(0, { speed: 3 }); exit.locked = 'never';
    units.forEach(u => u.remove()); units = [];
    beacons.forEach(b => { b.on = false; });
    g.checkpoint('exit', cp === 'exit');
    a.space('stairs'); g.bed('amb_stairs', 0.3, 3);
    g.phone.eta = null;
    g.todo('exit');
    yield 1.6;
    if (down.length < 3) yield g.say('op_4_notway');
    yield 1.4;
    tel.ring();
  }
  L.zone([-12, -33.5, -9.6, -31.7], () => g.run(function* () { yield g.fade(1, 1.2); g.goto(5); }), { y0: 2 });

  L.start = at => {
    if (at !== 'start') v.fx.fade = 0;
    if (['start', 'booth', 'arena'].includes(at)) f.down = [];
    if (at === 'start') f.pass = false;
    down = f.down ??= (at === 'one' ? [12] : at === 'two' ? [12, 7] : []).map(n => { const [x, z, yaw] = CREW[n].lies; return { n, x, z, yaw }; });
    g.stats.units = down.length;
    pass.obj.visible = !f.pass;
    p.light = at === 'start' || at === 'booth';
    if (at === 'start') return arriving();
    if (at === 'booth') { p.put(4.4, 0, 2.3, -0.7); return watching(); }
    open = true; take();
    if (at === 'exit') { p.put(-11.3, 0, -27.4, 0); return stairwell(); }
    v.sky.intensity = 2.3;
    if (at === 'arena') { p.put(3.95, 0, 0.9, 0); muster(); return bays(); }
    const { x, z, yaw } = down.at(-1);
    p.put(x - Math.sin(yaw) * 1.1, 0, z - Math.cos(yaw) * 1.1, yaw + Math.PI, -0.5);
    muster();
    return bays();
  };
  return L;
}
