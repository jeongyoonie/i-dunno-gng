import * as THREE from 'three';
import { clock, strip } from './nightjar.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), DARK = '#07100b';

export const SEAT = { x: -0.04, z: -44.56 }, INK = '#b4d2be';
export const hms = t => [t / 3600, t / 60 % 60, t % 60].map(n => String(Math.floor(n)).padStart(2, '0')).join(':');

/** Turns one of the two lamps that cast shadows on: candela, colour, from where, to where, how wide. */
export function hero(g, n, intensity, color, from, to, angle, penumbra = 0.6) {
  const h = g.view.heroes[n];
  Object.assign(h, { intensity, angle, penumbra });
  h.color.set(color); h.position.set(...from); h.target.position.set(...to); h.target.updateMatrixWorld();
  const far = h.position.distanceTo(h.target.position), eye = h.shadow.camera;
  eye.near = far > 15 ? far * 0.35 : 0.2; eye.updateProjectionMatrix();            // or the shadow of something 50 m from the sun falls 9 m behind it
}

/** A picture tube with writing on it. show(['left|right', '!black on light', …], how many lines it has room for) */
export function terminal(w, h) {
  const c = document.createElement('canvas'), x = c.getContext('2d'), W = c.width = 512, H = c.height = Math.round(512 * h / w), map = new THREE.CanvasTexture(c);
  map.colorSpace = THREE.SRGBColorSpace;
  const t = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map }));
  t.position.z = 0.004;
  t.show = (rows, room = 8) => {
    const s = H / (Math.max(room, rows.length) + 0.5);
    x.fillStyle = DARK; x.fillRect(0, 0, W, H);
    x.font = `500 ${Math.min(s * 0.78, W / 14.6)}px "Plex Mono"`;
    for (const [i, r] of rows.entries()) {
      const on = r[0] === '!', y = s * (i + 0.98);
      if (on) { x.fillStyle = INK; x.fillRect(W * 0.03, y - s * 0.74, W * 0.94, s * 0.98); }
      x.fillStyle = on ? DARK : INK;
      (on ? r.slice(1) : r).split('|').forEach((q, k) => { x.textAlign = k ? 'right' : 'left'; x.fillText(q, W * (k ? 0.95 : 0.05), y, W * 0.9); });
    }
    map.needsUpdate = true;
  };
  t.show([]);
  return t;
}

/** A lift in a wall that faces west, its doors at x. .open is 0..1, yield* .move(0..1, secs), .cab is its light. */
export function lift(L, x, z) {
  const { g } = L, q = { open: 0 }, set = k => { q.open = k; doors.l.position.x = -0.55 * k; doors.r.position.x = 0.55 * k; };
  L.hole({ x: x + 0.08, z, y: 0, face: 'w', w: 1.1, h: 2.1, jamb: 'metal_brushed' });
  const doors = L.prop('lift_doors', x, z, { face: 'w', live: true, solid: false }).parts;
  q.cab = L.light({ x: x + 0.8, y: 2, z, color: 0xfff0d2, i: 2.6, d: 9, mesh: L.prop('lift_car', x + 0.88, z, { face: 'w', solid: false }).parts.lamp });
  for (const [x0, z0, x1, z1] of [[1.54, -0.75, 1.7, 0.75], [0.1, -0.75, 1.7, -0.64], [0.1, 0.64, 1.7, 0.75]]) L.solid(x + x0, 0, z + z0, x + x1, 2.2, z + z1, { wall: true });
  L.floors.push({ x0: x, z0: z - 0.7, x1: x + 1.7, z1: z + 0.7, y: 0.015, surf: 'metal' });
  const shut = L.solid(x - 0.04, 0, z - 0.55, x + 0.06, 2.1, z + 0.55, { wall: true });
  q.move = function* (to, secs) {
    g.audio.play('lift_doors', { at: V(x, 1.2, z), vol: 0.9 });
    shut.on = true; shut.clear = to > 0;                // whoever stands there is seen from the first crack
    for (const t0 = g.time, from = q.open; q.open !== to;) { set(from + (to - from) * Math.min(1, (g.time - t0) / secs)); yield; }
    shut.on = to < 1;
  };
  return q;
}

/** Whom you stood down in the car park. */
export const down = g => { const d = (g.flags.down ?? []).map(u => u.n); return d.length === g.stats.units ? d : [12, 7, 22].slice(0, g.stats.units); };

/**
 * The control room: x −8…8, z −47…−29. One desk by the window has its lamp on, and it looks north, over the estate to Nightjar House.
 * Returns the desk (screen, lamp, chair, headset, form), the board, the other monitors, the belts, the view from the window, sit() and stand().
 */
export function office(L, hour = 3, minute = 14) {
  const { g } = L, { player: p, view: v } = g, o = { others: [], belts: [] };
  L.room({ x0: -8, z0: -47, x1: 8, z1: -29.16, h: 3.3, wall: 'plasterboard', floor: 'carpet_tile', ceil: 'ceiling_tile' });
  L.hole({ x: 0, z: -47.08, y: 0, face: 's', w: 13, h: 1.25, sill: 0.95, jamb: 'metal_paint' });
  for (let x = -6.5; x < 6.6; x += 1.625) L.box('metal_paint', x - 0.035, 0.95, -47.12, x + 0.035, 2.2, -47.04, { solid: false });
  L.box('metal_paint', -6.5, 1.78, -47.11, 6.5, 1.82, -47.05, { solid: false });
  for (const x of [-5.2, 4.9]) L.box('plasterboard', x - 0.22, 0, -38.2, x + 0.22, 3.3, -37.76, { wall: true });
  for (const [x, z] of [[-3.4, -30], [-4.2, -38.6], [0, -36.4], [5, -34], [4.4, -43.2], [-4.2, -44.4]]) strip(L, x, 3.3, z, { along: 'x', on: false, buzz: false });

  // the others' desks
  const lit = o.lit = terminal(0.373, 0.28);
  const call = (x, z, face) => {
    const q = L.prop('desk_call', x, z, { face }), s = new THREE.Mesh(lit.geometry, lit.material);
    s.position.z = 0.004; s.visible = false;
    q.parts.screen.add(s);
    const at = q.parts.screen.localToWorld(V(0, 0.05, 0.45));
    o.others.push({ s, lamp: L.light({ ...at, color: INK, i: 2.4, d: 4.5, on: false }) });
  };
  for (const [x, z, face] of [[-4.5, -32, 'n'], [-1.7, -35.9, 'w'], [1.7, -35.15, 'e'], [3.4, -46.15, 's'], [4.95, -46.15, 's'], [-3.6, -46.15, 's']]) call(x, z, face);
  for (const [x, z, turned] of [[-2.95, -31.3], [-1.75, -31.3], [-1, -32.8, 1], [-1, -37.4, 1], [-1, -40.95, 1], [-1, -42.45, 1], [-1, -43.6, 1], [1, -30, 1], [1, -31.5, 1], [1, -32.2, 1], [1, -36.7, 1], [1, -38.1, 1], [1, -41.1, 1]]) L.prop('partition', x, z, { yaw: turned ? Math.PI / 2 : 0 });
  for (const [x, z, yaw] of [[-4.45, -33.4, 2.6], [-3.2, -35.6, 0.6], [3.3, -35, -0.9], [3.7, -44.6, 2.9], [-5.6, -40.6, 1.2]]) L.prop('office_chair', x, z, { yaw });
  L.prop('printer', 6.9, -37.6, { y: 0.7, face: 's', solid: false }); L.box('wood_dark', 6.2, 0.66, -37.9, 7.6, 0.7, -37.2); L.prop('water_cooler', 7.7, -35.4, { face: 'w' }); L.prop('bin', 2.6, -45.9); L.prop('box', -5.6, -43.4, { yaw: 0.4 });
  L.decal('poster_smile', -7.995, 1.6, -40, 'e'); L.decal('poster_seconds', 7.995, 1.6, -39, 'w'); L.decal('stain_damp', -3, 3.294, -36, 'd'); L.decal('stain_damp', 2.4, 3.294, -41, 'd', { rot: 1 });
  // belts, for a queue: across the way to the lift, and round the end of the line
  for (const [x, z, yaw, long] of [[-6.2, -29.6, Math.PI / 2, 1.1], [-6.2, -31.25, 0, 0.75], [1, -42, Math.PI / 2, 1], [1, -43.5, Math.PI / 2, 0.55]]) { const q = L.prop('queue_post', x, z, { yaw, live: true }); q.parts.belt.scale.x = long; o.belts.push(q); }

  // ── Yours ──
  const d = o.desk = L.prop('desk_player', 0, -45, { solid: false });
  for (const [x0, z0, x1, z1, h] of [[-0.77, -45.71, 0.77, -44.97, 0.76], [-0.77, -45.71, 0.77, -45.64, 1.35], [-0.77, -45.71, -0.7, -44.28, 1.35], [0.7, -45.71, 0.77, -44.28, 1.35]]) L.solid(x0, 0, z0, x1, h, z1);
  o.screen = terminal(0.373, 0.28);
  d.parts.screen.add(o.screen);
  o.glass = d.parts.screen.getWorldPosition(V());
  o.headset = L.prop('headset', 0.02, -45.02, { y: 0.76, yaw: 0.25, live: true, solid: false }).obj;
  o.chair = L.prop('office_chair', 0.02, -44.05, { yaw: 2.9, live: true });
  o.lamp = L.light({ x: -0.36, y: 1.2, z: -45.32, color: 0xffd9a0, i: 2.2, d: 4.6, mesh: d.parts.lamp });
  // whatever is on standby: a point of light on every screen, telephone and smoke alarm
  const pts = o.others.map(({ s }) => [s.getWorldPosition(V()).add(V(0, -0.2, 0)), 0xffa040]);
  for (const [x, y, z, c] of [[6.9, 0.96, -37.42, 0x40ff70], [7.55, 1.12, -35.4, 0xff5030], [-3, 3.24, -34, 0xff3020], [3, 3.24, -40, 0xff3020], [-5, 3.24, -42.5, 0xff3020], [-7.9, 1.2, -36.8, 0x40ff70], [7.9, 1.4, -32.2, 0xff5030], [-7.9, 2.3, -44, 0xff3020]]) pts.push([V(x, y, z), c]);
  const led = new THREE.InstancedMesh(new THREE.BoxGeometry(0.034, 0.034, 0.034), new THREE.MeshBasicMaterial({ fog: false }), pts.length), m4 = new THREE.Matrix4(), col = new THREE.Color();
  pts.forEach(([at, c], i) => { led.setMatrixAt(i, m4.makeTranslation(at)); led.setColorAt(i, col.set(c).multiplyScalar(5)); });
  led.frustumCulled = false; L.into.add(led);
  L.decal('exit_sign', 7.99, 2.55, -43, 'w', { w: 0.6, h: 0.24 }); L.light({ x: 7.7, y: 2.45, z: -43, color: 0x9ff0b8, i: 1.1, d: 5 });
  const board = L.prop('status_board', 0, -46.98, { y: 2.74, face: 's', solid: false });
  o.board = terminal(2.3, 0.9);
  board.parts.screen.add(o.board);
  o.glow = L.light({ x: 0, y: 2.6, z: -46.2, color: INK, i: 1.6, d: 8, air: 0.4 });
  clock(L, 3.2, 2.72, -47, 's', hour, minute);

  // ── Out of the window ──
  const c = document.createElement('canvas'), x = c.getContext('2d');
  c.width = 1024; c.height = 512;
  const glow = x.createRadialGradient(512, 460, 0, 512, 460, 512);
  glow.addColorStop(0, '#d8cfc4'); glow.addColorStop(1, '#d8cfc400');
  x.fillStyle = glow; x.fillRect(0, 0, 1024, 512);
  x.fillStyle = '#4a4b4d'; x.fillRect(404, 60, 176, 452);                    // one tower, and low roofs
  x.fillStyle = '#303133'; for (let i = 0, a = 0; a < 1024; i++) { const w = 40 + i * 37 % 60; if (a + w < 400 || a > 590) x.fillRect(a, 396 - i * 29 % 40, w - 6, 200); a += w; }
  for (let r = 0; r < 15; r++) for (let q = 0; q < 8; q++) { x.fillStyle = (r * 7 + q * 3) % 5 ? '#2a2c2e' : '#3a3c3e'; x.fillRect(412 + q * 21, 74 + r * 22.4, 13, 12); }
  const map = new THREE.CanvasTexture(c), far = (w, h, x, y, z, opt) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ fog: false, transparent: true, depthWrite: false, ...opt })); m.position.set(x, y, z); L.into.add(m); return m; };
  map.colorSpace = THREE.SRGBColorSpace;
  o.town = far(128, 64, 1, 12, -137, { map });
  o.hers = far(1.6, 1.5, 5.06, 17.2, -136.5, { color: 0xffc070 });            // ninth floor
  const b = document.createElement('canvas'), y = b.getContext('2d'), beam = y.createRadialGradient(64, 64, 0, 64, 64, 64);
  b.width = b.height = 128; beam.addColorStop(0, '#fff'); beam.addColorStop(0.35, '#444'); beam.addColorStop(1, '#000');
  y.fillStyle = beam; y.fillRect(0, 0, 128, 128);
  o.blue = far(76, 76, -4, -2, -136, { color: 0x2a62ff, map: new THREE.CanvasTexture(b), blending: THREE.AdditiveBlending, opacity: 0 });
  /** 0 is night, 1 is morning. */
  o.day = k => {
    v.scene.background.setRGB(0.012 + k * 0.42, 0.0115 + k * 0.45, 0.013 + k * 0.47);
    o.town.material.color.setRGB(0.12 + k * 0.46, 0.112 + k * 0.49, 0.114 + k * 0.51);
    v.sky.intensity = 0.05 + k * 2.3; v.fx.expo = 1.15 + k * 0.1;
    v.fx.grain = 0.13 - k * 0.08;
    v.scene.fog.color.setRGB(k * 0.3, k * 0.31, k * 0.32);
    hero(g, 0, k * 420, 0xe6e9ea, [3.5, 8, -58], [-0.5, 0, -42], 0.62);
  };

  // ── Sitting at it ──
  o.sit = function* (secs = 1.1) {
    p.frozen = true; p.hasPhone = p.hammer = false; p.stoop = 1.18;
    o.chair.obj.visible = o.chair.solid.on = false;
    p.aim = { at: V(o.glass.x, 1.12, o.glass.z), speed: 5 };            // the top of the screen, and the window over it
    g.tween(p.pos, 'x', SEAT.x, secs); yield g.tween(p.pos, 'z', SEAT.z, secs);
    yield 0.3;
    p.aim = null;
  };
  o.stand = function* () {
    p.stoop = null;
    yield g.tween(p.pos, 'z', SEAT.z + 0.75, 0.9);
    p.frozen = false; p.hammer = !!g.flags.hammer;
  };
  return o;
}
