import * as THREE from 'three';
import { Level } from '../engine/world.js';
import { mat } from '../engine/materials.js';
import { U } from '../engine/render.js';
import { corridor9, DOOR94 } from './nightjar.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// The stairwell, north of the corridors. Storeys are numbered downwards from the ninth floor (0), H apart, and all built the same.
// Down from landing k: flight A along the west wall to a half landing, flight B back along the east wall to landing k + 1.
const H = 2.8, FIVE = 1, SEVEN = 2, TOP = -5, END = 8, NEAR = -23.66, FAR = -25.9;      // NEAR, FAR: where the flights meet the landings

export const stairs = {
  card: '“Stay where you are”', clock: '03:19', build,
};

function build(g, cp) {
  const L = new Level(g, { peels: true }), { audio: a, player: p, view: v, ui } = g;
  let phase = 0, laps = 0;                 // phase: 0 nine, eight, seven · 1 seven for ever · 2 the dark · 3 five
  L.space = 'corridor';

  // ── The ninth floor ──
  let nine, tellies = [];
  const ninth = L.part(() => {
    nine = corridor9(L, { live: false });
    L.door({ ...DOOR94, face: 'n', prop: 'front_door', w: 0.84, h: 2.03, num: '94', locked: 'never' });
    L.decal('knuckle_dents', DOOR94.x, 1.75, -0.17, 'n');
    L.prop('lift_doors', 1.55, -19.2, { face: 'w' });
    for (const [i, x, z] of [[1, -0.35, -3.6], [2, 1.55, -5.6], [3, -0.35, -9.4], [1, 1.55, -11.4], [2, -0.35, -15.2], [3, 1.55, -17.2]]) {
      const s = Math.sign(x - 0.6), glow = new THREE.Mesh(new THREE.PlaneGeometry(0.78, 0.022), new THREE.MeshStandardMaterial({ color: 0, emissive: 0xffffff }));
      glow.position.set(x - s * 0.012, 0.014, z); glow.rotation.y = -s * Math.PI / 2;
      L.into.add(glow);
      tellies.push({ z, up: 0, at: V(x + s * 1.6, 1.1, z), name: 'telly_' + i, rate: 0.95 + tellies.length * 0.02, light: L.light({ x: x - s * 0.14, y: 0.07, z, color: 0x9fb8ff, i: 0.22, d: 1.9, kind: 'tv', mesh: glow, glow: 1.4 }) });
    }
  });
  const pram = L.prop('pushchair', 0.95, -1.7, { live: true });
  pram.obj.rotation.y = 0.35;

  // ── The stairs ──
  const lamps = [], y = k => -k * H, metal = mat('metal_paint', { other: 'wall' });
  const bar = (p0, p1, w, h = w) => {
    const b = new THREE.BoxGeometry(w, h, p0.distanceTo(p1));
    b.setAttribute('color', new THREE.BufferAttribute(new Float32Array(72).fill(0.45), 3));
    b.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(V(0, 0, 1), p1.clone().sub(p0).normalize()));
    L.weld(metal, b.translate(...p0.clone().lerp(p1, 0.5).toArray()));
  };
  const rail = (p0, p1) => {
    const n = Math.ceil(Math.hypot(p1.x - p0.x, p1.z - p0.z) / 0.14);
    for (let i = 0; i <= n; i++) { const q = p0.clone().lerp(p1, i / n), end = i % n === 0; bar(q, q.clone().setY(q.y + 1), end ? 0.036 : 0.014); }
    bar(p0.clone().setY(p0.y + 1), p1.clone().setY(p1.y + 1), 0.05, 0.03);
  };
  const well = L.part(() => {
    for (let k = TOP; k <= END; k++) {
      const h = y(k), slab = (y1, z0, z1) => L.box({ side: 'concrete', top: 'terrazzo' }, -1.1, y1 - 0.2, z0, 2.3, y1, z1, { solid: false, floor: true, under: true, other: 'floor' });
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
    L.solid(0.07, y(END) - 9, FAR, 1.13, 99, NEAR, { clear: true });       // the well: rails all round it
  });

  // What tells one storey from the next. Every seven is the same seven.
  const marks = (k, fn) => L.part(() => fn(y(k)));
  const number = (n, h) => L.sign(n, 1.7, h + 1.62, -22.17, 'n', { w: 0.62, h: 0.74, fg: '#cfc7b2', px: 256 });
  const own = [marks(0, h => { number('9', h); }), marks(1, h => { number('8', h); })];
  const sevens = [-1, 0, 1, 2, 3, 4].map(k => marks(k, h => {
    number('7', h);
    L.decal('puddle', 0.75, h, -22.95, 'u', { w: 0.9, h: 1.1 }); L.decal('stain_damp', 0.75, h + 2.6 - 0.001, -22.9, 'd', { w: 1.3, h: 1.3 });
    L.decal('graffiti_tag', 0.7, h - 1.4 + 1.5, -27.39, 's');
  }));
  sevens[0].visible = sevens[1].visible = sevens[2].visible = false;

  /** Moves the player, and whatever they could see that is not the building, up n storeys. Nothing in the picture may change. */
  L.slip = n => {
    const dy = n * H, was = lamps.map(l => l.fade);
    p.pos.y += dy; U.drift.value += dy;
    lamps.forEach((l, i) => { l.fade = was[i + n] ?? 0; });
    v.points.forEach(q => { const i = lamps.indexOf(q.userData.l); if (i >= 0) q.userData.l = lamps[i - n] ?? null; });
    L.actors.forEach(b => { b.pos.y += dy; });
  };

  const area = () => (p.pos.z < -22.1 ? 'stairs' : 'corridor');
  L.tick = dt => {
    const at = area(), { x, z } = p.pos, h = p.pos.y;
    if (at !== L.space) { L.space = at; a.space(at); g.bed('amb_' + at, 0.45, 2); }
    v.scene.fog.density += ((at === 'stairs' ? 0.115 : 0.04) - v.scene.fog.density) * Math.min(1, dt * 1.5);
    const down = (NEAR - z) / (NEAR - FAR), k = Math.floor(-h / H + 0.02);
    if (phase < 2 && x < 0.1 && down > 0 && down < 1) {
      if (k === SEVEN && down > 0.6) {
        if (!phase) { phase = 1; own.forEach(o => { o.visible = false; }); sevens.forEach(o => { o.visible = true; }); ninth.visible = false; }
        L.slip(1); laps++;
      } else if (phase && k === FIVE && down < 0.4) { L.slip(-1); laps--; }
    }
  };

  function* ninthFloor() {
    p.put(0.6, 0, -1.05, 0, 0);
    p.light = true;
    nine.lights.forEach((l, i) => { l.on = !i; });
    nine.doors.stairs.locked = false;
    g.bed('amb_corridor', 0.45);
    for (const t of tellies) t.snd = a.play(t.name, { at: t.at, vol: 0.16, rate: t.rate, loop: true, ref: 2, lp: 1500, offset: t.z * -3 });
    g.run(function* () { for (;;) { yield; for (const t of tellies) if (!t.up && p.pos.z < t.z + 0.5) { t.up = 1; t.snd.set({ vol: 0.85, t: 0.5 }); t.light.i = 0.8; } } });
    yield g.fade(0, 2);
    yield 0.6;
    g.todo('stairs');
    g.say('op_2_stairs');
  }

  L.start = () => ninthFloor();
  return L;
}
