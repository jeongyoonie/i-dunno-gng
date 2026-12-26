import * as THREE from 'three';
import { Level } from '../engine/world.js';
import { mat } from '../engine/materials.js';
import { char } from '../engine/models.js';
import { U } from '../engine/render.js';
import { Neighbour } from '../actors/neighbour.js';
import { corridor9, DOOR94 } from './nightjar.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// The stairwell, north of the corridors. Storeys are numbered downwards from the ninth floor (0), H apart, and all built the same.
// Down from landing k: flight A along the west wall to a half landing, flight B back along the east wall to landing k + 1.
const H = 2.8, FIVE = 1, SEVEN = 2, TOP = -5, END = 8, NEAR = -23.66, FAR = -25.9;      // NEAR, FAR: where the flights meet the landings
const y = k => -k * H;

export const stairs = {
  card: '“Stay where you are”', clock: '03:08', build,
};

function build(g, cp) {
  const L = new Level(g, { peels: true }), { audio: a, player: p, view: v, ui } = g;
  let phase = 0, laps = 0, net = 0, moved = false;      // phase: 0 nine, eight, seven · 1 seven for ever · 2 the dark · 3 five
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
  const well = L.part(() => {
    for (let k = TOP; k <= END; k++) {
      const h = y(k), slab = (top, z0, z1) => L.box({ side: 'concrete', top: 'terrazzo' }, -1.1, top - 0.2, z0, 2.3, top, z1, { solid: false, floor: true, under: true, other: 'floor' });
      L.room({ x0: -1.1, z0: -27.4, x1: 2.3, z1: -22.16, y: h, h: H, wall: 'concrete', floor: null, ceil: null, skirt: null });
      slab(h, NEAR, -22.16); slab(h - 1.4, -27.4, FAR);
      L.stairs({ x0: -1.1, x1: 0.1, z0: FAR, z1: NEAR, y0: h - 1.4, y1: h });
      L.stairs({ x0: 1.1, x1: 2.3, z0: FAR, z1: NEAR, y0: h - 1.4, y1: h - H });
      rail(V(0.075, h, NEAR), V(0.075, h - 1.4, FAR)); rail(V(1.125, h - H, NEAR), V(1.125, h - 1.4, FAR));
      rail(V(0.075, h, NEAR + 0.03), V(1.125, h, NEAR + 0.03)); rail(V(0.075, h - 1.4, FAR - 0.03), V(1.125, h - 1.4, FAR - 0.03));
      if (k) { L.hole({ x: 0.6, z: -22.08, y: h, face: 'n', w: 0.94, h: 2.07 }); L.prop('fire_door', 1.06, -22.08, { y: h, face: 'n', solid: false }); L.solid(0.1, h, -22.1, 1.1, h + 2.05, -22, { wall: true }); }
      const b = L.prop('bulkhead_light', 0.6, -22.16, { y: h + 2.34, face: 'n', solid: false });
      lamps.push(L.light({ x: 0.6, y: h + 2.3, z: -22.5, color: 0xffc98a, i: 3.4, d: 4.6, mesh: b.parts.lamp }));
    }
    L.solid(0.07, y(END) - 9, FAR, 1.13, 99, NEAR, { clear: true });       // the well, with rails all round it
  });
  const lamp = k => lamps[k - TOP];
  const roof = L.prop('gate_grille', 1.1, NEAR, { live: true });            // no way up from nine
  roof.obj.scale.x = 0.75;

  // What tells one storey from the next. Every seven is the same seven.
  const marks = (k, fn) => L.part(() => fn(y(k)));
  const number = (n, h) => L.sign(n, 1.7, h + 1.62, -22.17, 'n', { w: 0.62, h: 0.74, fg: '#cfc7b2', px: 256 });
  const own = [marks(0, h => { number('9', h); L.decal('notice_a', 0.02, h + 1.5, -22.165, 'n'); L.decal('leaves', -0.4, h, -22.7, 'u'); }), marks(1, h => { number('8', h); L.decal('stain_drip_2', 0.9, h - 1.4 + 1.6, -27.395, 's'); })];
  const five = marks(FIVE, h => { number('5', h); });
  const sevens = [-1, 0, 1, 2, 3, 4].map(k => marks(k, h => {
    number('7', h);
    L.decal('puddle', 0.75, h, -22.95, 'u', { w: 0.9, h: 1.1 }); L.decal('stain_damp', 0.75, h + H - 0.201, -22.9, 'd', { w: 1.3, h: 1.3 });
    L.decal('graffiti_tag', 0.7, h + 0.1, -27.395, 's');
  }));
  // Your own footprints, out of the puddle and on down: one more line of them on every landing. On the last landing somebody has gone up.
  const prints = [1, 2, 3].map(k => [0, 1, 2, 3, 4].map(j => L.decal('footprints_wet', -0.12 - j * 0.05, y(k), -22.86 - j * 0.13 % 0.31, 'u', { h: 1.5, rot: Math.PI / 2 + [0.1, 0.24, -0.04, 0.17, 0.3][j] })));
  const up = L.decal('footprints_wet', 1.62, y(SEVEN), -22.95, 'u', { h: 1.4, rot: -0.12 });
  const dress = () => {
    own.forEach(o => { o.visible = !phase; });
    sevens.forEach((o, i) => { o.visible = i > 2 || (phase === 1); });
    prints.forEach((row, i) => row.forEach((o, j) => { o.visible = j < net + i - 1; }));
    five.visible = phase > 1; up.visible = phase === 2;
  };

  // Somebody below: as far down as you are up, on the other side of the well.
  const you = char('you').obj, bulb = new THREE.Mesh(new THREE.SphereGeometry(0.03, 8, 6), new THREE.MeshBasicMaterial({ color: new THREE.Color(30, 34, 40) }));
  let below = 0, trod = 0;
  L.group.add(you, bulb);
  const mirror = dt => {
    const s = v.heroes[0], on = below > 0;
    you.visible = on; bulb.visible = on && p.light;
    if (!on) { if (phase < 2) s.intensity = 0; return; }
    you.position.set(1.2 - p.pos.x, p.pos.y - 3.5 * H, NEAR + FAR - p.pos.z); you.rotation.y = p.yaw;
    const f = V(Math.sin(p.yaw), 0, Math.cos(p.yaw));
    bulb.position.copy(you.position).addScaledVector(f, 0.34).setY(you.position.y + 1.34);
    s.position.copy(bulb.position).addScaledVector(f, 0.06); s.target.position.copy(s.position).add(f.setY(Math.tan(-p.pitch))); s.target.updateMatrixWorld();
    s.color.set(0xdfe8ff); s.angle = 0.6; s.penumbra = 0.7; s.intensity = p.light ? 60 : 0;
    if ((trod += p.moving ? Math.hypot(p.vel.x, p.vel.z) * dt : 0) > 0.74) { trod = 0; a.any('step_concrete', 4, { at: you.position.clone(), vol: 0.7, ref: 4, delay: 0.09 }); }
  };

  /** Moves the player, and all they could see that is not the building, n storeys up. Nothing in the picture may change. */
  L.slip = n => {
    const dy = n * H, was = lamps.map(l => l.fade);
    p.pos.y += dy; U.drift.value += dy;
    lamps.forEach((l, i) => { l.fade = was[i + n] ?? 0; });
    v.points.forEach(q => { const i = lamps.indexOf(q.userData.l); if (i >= 0) q.userData.l = lamps[i - n] ?? null; });
    L.actors.forEach(b => { b.pos.y += dy; });
    park(pram.obj.position.x, pram.obj.position.y + dy, pram.obj.position.z, pram.obj.rotation.y);
    net += n;
    dress();
  };

  // One thing wrong for each lap, put there while nobody can see it.
  const wrong = [null,
    () => L.unseen(V(-0.62, y(SEVEN) + 0.6, -22.75), () => park(-0.62, y(SEVEN), -22.75, 2.3)),
    () => { const n = new Neighbour(L, 'c', { x: 0.59, y: y(SEVEN), z: -21.8, yaw: Math.PI, scream: false, says: ['n4_floor'] }); n.busy = true; },
    () => { p.echo = 1; },
    () => { below = 1; },
  ];

  const area = () => (p.pos.z < -22.1 ? 'stairs' : 'corridor');
  L.tick = dt => {
    const at = area(), { x, z } = p.pos, h = p.pos.y;
    if (at !== L.space) { L.space = at; a.space(at); g.bed('amb_' + at, 0.45, 2); }
    v.scene.fog.density += ((at === 'stairs' ? 0.115 : 0.04) - v.scene.fog.density) * Math.min(1, dt * 1.5);
    const down = (NEAR - z) / (NEAR - FAR), k = Math.floor(-h / H + 0.02);
    if (phase < 2 && x < 0.1 && down > 0 && down < 1 && ((k === SEVEN && down > 0.6) || (phase && k === FIVE && down < 0.4))) {
      const n = k === SEVEN ? 1 : -1;
      if (!phase) { phase = 1; ninth.visible = roof.obj.visible = false; }
      if (!moved) { moved = true; wrong[laps + 1]?.(); }
      L.slip(n);
    }
    if (moved && z > NEAR && Math.abs(h - y(SEVEN)) < 0.2) { moved = false; laps++; }
    mirror(dt);
    const d = nine.doors.stairs;
    if (d.want && p.pos.distanceTo(d.at) > 1.9) d.set(0, { speed: 1 });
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
  }

  L.start = at => {
    p.light = true;
    dress();
    if (at === 'stairs') { p.put(0.6, 0, -22.95, 0, -0.1); v.fx.fade = 0; return descent(); }
    return ninthFloor();
  };
  nine.doors.stairs.locked = false;
  return L;
}
