import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { mat, decal, sign } from './materials.js';
import { prop } from './models.js';

export const WALL = 0.16;                       // rooms sit this far apart; that gap is the wall
export const YAW = { s: 0, e: Math.PI / 2, n: Math.PI, w: -Math.PI / 2 };   // the way a thing faces
const DIR = { s: [0, 0, 1], n: [0, 0, -1], e: [1, 0, 0], w: [-1, 0, 0], u: [0, 1, 0], d: [0, -1, 0] };
const V = (x, y, z) => new THREE.Vector3(x, y, z), step = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const dark = (d, floor = 0.42, reach = 0.4) => floor + (1 - floor) * step(0, reach, d);
let seed = 1;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

// Grid lines: tight near the ends, where the corner shading changes.
const lines = (a, b, c = a, d = b) => [...new Set([a, b, ...[c + 0.12, c + 0.4, d - 0.4, d - 0.12].filter(x => x > a + 0.02 && x < b - 0.02), ...Array.from({ length: Math.floor((b - a) / 1.5) }, (_, i) => a + (i + 1) * 1.5).filter(x => x < b - 0.05)])].sort((p, q) => p - q);

export class Level {
  /** peels: the walls can come off. */
  constructor(g, { peels = false } = {}) {
    Object.assign(this, { g, peels, group: new THREE.Group(), into: null, geo: new Map(), solids: [], floors: [], holes: [], rooms: [], lights: [], usables: [], zones: [], doors: [], actors: [], tasks: [], navs: new Map(), hides: [] });
    this.into = this.group;
    g.view.scene.add(this.group);
  }

  /** Everything placed inside fn goes into one group. Set its .visible to false while nobody can see in: it costs nothing then. */
  part(fn) {
    const was = this.into, o = this.into = new THREE.Group();
    was.add(o);
    fn();
    this.into = was;
    return o;
  }

  // ── Surfaces ───────────────────────────────────────────────────────────────
  add(name, geo, opt) {
    this.weld(mat(name, opt), geo);
  }

  /** One mesh for each material, part and 30 m square. The squares meet at the front door of flat 94. */
  weld(m, geo) {
    geo.computeBoundingSphere();
    const { x, z } = geo.boundingSphere.center, key = [m.uuid, this.into.id, Math.floor((x + 15) / 30), Math.floor((z + 29) / 30)].join();
    if (!this.geo.has(key)) this.geo.set(key, { m, into: this.into, list: [] });
    this.geo.get(key).list.push(geo);
  }

  /** A shaded grid: o + u·a + v·b for a in us, b in vs. uv(a,b) in metres, ao(a,b) 0..1. */
  sheet(name, o, u, v, us, vs, ao, opt, uv = (a, b) => [a, b]) {
    const n = u.clone().cross(v).normalize(), P = [], N = [], T = [], C = [], I = [], w = us.length;
    for (const b of vs) for (const a of us) {
      const p = o.clone().addScaledVector(u, a).addScaledVector(v, b), k = ao(a, b);
      P.push(p.x, p.y, p.z); N.push(n.x, n.y, n.z); T.push(...uv(a, b)); C.push(k, k, k);
    }
    for (let j = 0; j < vs.length - 1; j++) for (let i = 0; i < w - 1; i++) { const q = j * w + i; I.push(q, q + 1, q + w + 1, q, q + w + 1, q + w); }
    const g = new THREE.BufferGeometry();
    for (const [k, a, s] of [['position', P, 3], ['normal', N, 3], ['uv', T, 2], ['color', C, 3]]) g.setAttribute(k, new THREE.Float32BufferAttribute(a, s));
    g.setIndex(I);
    this.add(name, g, opt);
    return g;
  }

  solid(x0, y0, z0, x1, y1, z1, o = {}) {
    const s = { x0: Math.min(x0, x1), y0, z0: Math.min(z0, z1), x1: Math.max(x0, x1), y1, z1: Math.max(z0, z1), on: true, ...o };
    this.solids.push(s);
    return s;
  }

  /** A hole through whatever walls stand at (x, z). face: a wall seen from 'n'/'s' spans x; from 'e'/'w' spans z. */
  hole({ x, z, y, face, w = 0.86, h = 2.05, sill = 0, jamb = 'wood_door' }) { this.holes.push({ x, z, y, x_: face === 'n' || face === 's', w, h, sill, jamb }); }

  /** A box you stand in. Put neighbouring rooms WALL apart; doors and holes cut both. sides: which walls to build. floor: null for a shaft. */
  room({ x0, z0, x1, z1, y = 0, h = 2.45, wall = 'woodchip', floor = 'carpet', ceil = 'ceiling', skirt = 'wood_door', sides = 'nsew', surf, skin }) {
    this.rooms.push({ x0, z0, x1, z1, y, h, wall, floor, ceil, skirt, sides, skin, into: this.into });
    if (floor) this.floors.push({ x0: x0 - WALL / 2, z0: z0 - WALL / 2, x1: x1 + WALL / 2, z1: z1 + WALL / 2, y, surf: surf ?? ({ carpet: 'carpet', carpet_tile: 'carpet', lino: 'lino', tile_white: 'lino', grass: 'grass', asphalt: 'wet', paving: 'wet' }[floor] ?? 'concrete') });
  }

  buildRoom({ x0, z0, x1, z1, y, h, wall, floor, ceil, skirt, sides, skin }) {
    const opt = k => (this.peels ? { other: k } : {});
    const edge = (a, b, c, d) => Math.min(a - c, d - a);
    // a room's own floor and ceiling have nothing behind them to shade
    if (floor) this.sheet(floor, V(0, y, 0), V(0, 0, 1), V(1, 0, 0), lines(z0, z1), lines(x0, x1), (a, b) => dark(edge(a, 0, z0, z1), 0.5) * dark(edge(b, 0, x0, x1), 0.5), opt('floor'), (a, b) => [b, -a]).noShade = true;
    if (ceil) this.sheet(ceil, V(0, y + h, 0), V(1, 0, 0), V(0, 0, 1), lines(x0, x1), lines(z0, z1), (a, b) => dark(edge(a, 0, x0, x1), 0.45) * dark(edge(b, 0, z0, z1), 0.45), opt('ceil')).noShade = true;
    for (const [side, o, u, a0, a1, at, out] of [
      ['n', V(0, y, z0), V(1, 0, 0), x0, x1, z0, -1], ['s', V(0, y, z1), V(-1, 0, 0), -x1, -x0, z1, 1],
      ['w', V(x0, y, 0), V(0, 0, -1), -z1, -z0, x0, -1], ['e', V(x1, y, 0), V(0, 0, 1), z0, z1, x1, 1],
    ]) {
      if (!sides.includes(side)) continue;
      const alongX = side === 'n' || side === 's', sg = u.x + u.z, hs = [];
      for (const k of this.holes) {
        if (k.x_ !== alongX || Math.abs((alongX ? k.z : k.x) - at) > WALL + 0.02) continue;
        const c = sg * (alongX ? k.x : k.z);
        if (c - k.w / 2 > a0 - 0.01 && c + k.w / 2 < a1 + 0.01 && (k.y ?? y) === y) hs.push({ a: c - k.w / 2, b: c + k.w / 2, s: k.sill, t: k.sill + (k.sill ? k.h : Math.min(k.h, h)), jm: k.jamb });
      }
      hs.sort((p, q) => p.a - q.a);
      const n = V(...DIR[{ n: 's', s: 'n', w: 'e', e: 'w' }[side]]);
      const ao = (a, b) => dark(edge(a, 0, a0, a1), 0.5) * dark(b, 0.45, 0.35) * dark(h - b, 0.55);
      const rect = (a, b, c, d) => { if (b - a > 0.004 && d - c > 0.004) this.sheet(wall, o, u, V(0, 1, 0), lines(a, b, a0, a1), lines(c, d, 0, h), ao, opt(skin ? 'skin' : 'wall')); };
      const block = (a, b, c, d) => {        // half the wall's thickness, outwards; the next room brings the other half
        const [p, q] = [a * sg, b * sg], w = at + out * WALL / 2;
        if (b - a > 0.004 && d - c > 0.004) alongX ? this.solid(p, y + c, at, q, y + d, w, { wall: true }) : this.solid(at, y + c, p, w, y + d, q, { wall: true });
      };
      const board = (a, b) => {
        if (!skirt || b - a < 0.05) return;
        const f = o.clone().addScaledVector(n, 0.014);
        this.sheet(skirt, f, u, V(0, 1, 0), [a, b], [0, 0.1], (_, t) => 0.55 + t * 3, opt('wall'));
        this.sheet(skirt, f.clone().setY(y + 0.1), u, n.clone().negate(), [a, b], [0, 0.014], () => 0.85, opt('wall'));
      };
      let a = a0;
      for (const k of hs) {
        rect(a, k.a, 0, h); block(a, k.a, 0, h); board(a, k.a);
        rect(k.a, k.b, k.t, h); block(k.a, k.b, k.t, h);
        if (k.s) { rect(k.a, k.b, 0, k.s); block(k.a, k.b, 0, k.s); board(k.a, k.b); }
        // the reveal: jambs, head, sill
        const back = n.clone().negate(), hw = [0, WALL / 2], j = this.peels ? opt('wall') : {}, { jm } = k, up = V(0, 1, 0), at_ = (p, q) => o.clone().addScaledVector(u, p).setY(y + q);
        this.sheet(jm, at_(k.a, 0), back, up, hw, [k.s, k.t], () => 0.6, j);
        this.sheet(jm, at_(k.b, 0).addScaledVector(back, WALL / 2), n, up, hw, [k.s, k.t], () => 0.6, j);
        this.sheet(jm, at_(0, k.t), u, back, [k.a, k.b], hw, () => 0.5, { ...j, side: THREE.DoubleSide });
        if (k.s) this.sheet(jm, at_(0, k.s), u, back, [k.a, k.b], hw, () => 0.8, j);
        else if (floor) this.sheet(floor, at_(0, 0), u, back, [k.a, k.b], hw, () => 0.55, opt('floor'));
        a = k.b;
      }
      rect(a, a1, 0, h); block(a, a1, 0, h); board(a, a1);
    }
  }

  /** A solid block: pillars, kerbs, steps, lintels. tex may be {side, top}. under: can its underside be seen? */
  box(tex, x0, y0, z0, x1, y1, z1, { solid = true, other, floor = false, wall = false, under = y0 > 0.3, ...opt } = {}) {
    const t = typeof tex === 'string' ? { side: tex, top: tex } : tex, o = this.peels ? { other: other ?? 'wall', ...opt } : opt;
    const ao = (_, b) => dark(b, 0.5, 0.3), up = V(0, 1, 0), ys = lines(0, y1 - y0), one = () => 1;
    this.sheet(t.side, V(0, y0, z1), V(1, 0, 0), up, lines(x0, x1), ys, ao, o);
    this.sheet(t.side, V(0, y0, z0), V(-1, 0, 0), up, lines(-x1, -x0), ys, ao, o);
    this.sheet(t.side, V(x1, y0, 0), V(0, 0, -1), up, lines(-z1, -z0), ys, ao, o);
    this.sheet(t.side, V(x0, y0, 0), V(0, 0, 1), up, lines(z0, z1), ys, ao, o);
    this.sheet(t.top, V(0, y1, 0), V(0, 0, 1), V(1, 0, 0), lines(z0, z1), lines(x0, x1), one, o, (a, b) => [b, -a]);
    if (under) this.sheet(t.top, V(0, y0, 0), V(1, 0, 0), V(0, 0, 1), lines(x0, x1), lines(z0, z1), () => 0.6, o);
    if (solid) this.solid(x0, y0, z0, x1, y1, z1, { wall });
    if (floor) this.floors.push({ x0, z0, x1, z1, y: y1, surf: 'concrete' });
  }

  /** Flat ground with no walls. */
  ground(tex, x0, z0, x1, z1, { y = 0, surf = 'concrete', ...opt } = {}) {
    this.sheet(tex, V(0, y, 0), V(0, 0, 1), V(1, 0, 0), lines(z0, z1), lines(x0, x1), () => 1, opt, (a, b) => [b, -a]);
    this.floors.push({ x0, z0, x1, z1, y, surf });
  }

  /** Steps along x or z from y0 (at the low coordinate) to y1, between two strings, on a sloping slab. You walk on the ramp; you see the steps. */
  stairs({ x0, z0, x1, z1, y0, y1, axis = 'z', tex = 'concrete_floor', side = 'concrete', surf = 'concrete' }) {
    const z = axis === 'z', len = z ? z1 - z0 : x1 - x0, W = z ? x1 - x0 : z1 - z0, rise = y1 - y0, n = Math.max(2, Math.round(Math.abs(rise) / 0.175)), h = Math.abs(rise) / n, up = V(0, 1, 0), o = this.peels ? { other: 'floor' } : {};
    const u = z ? V(0, 0, 1) : V(1, 0, 0), w = z ? V(1, 0, 0) : V(0, 0, -1), at = (l, k, y) => V(x0, y, z ? z0 : z1).addScaledVector(u, l).addScaledVector(w, k), minus = v => v.clone().negate();
    const slope = u.clone().multiplyScalar(len).setY(rise), S = [0, slope.length()], T = 0.05;
    slope.normalize();
    for (let i = 0; i < n; i++) {
      const a = i / n * len, b = (i + 1) / n * len, y = y0 + rise * (i + (rise > 0 ? 1 : 0)) / n, inner = rise > 0 ? b : a;
      this.sheet(tex, at(0, 0, y), u, w, [a, b], [0, 0.14, W - 0.14, W], (p, q) => (p === inner ? 0.5 : 1) * (q && q < W ? 1 : 0.6), o, (p, q) => [q, -p]);
      this.sheet(tex, rise > 0 ? at(a, W, y - h) : at(b, 0, y - h), rise > 0 ? minus(w) : w, up, [0, W], [0, h], (_, q) => (q ? 0.9 : 0.5), o);
    }
    for (const [k, out] of [[0, -1], [W, 1]]) {
      const face = (d, y, to, dir) => this.sheet(side, dir > 0 ? at(0, k + d, y0 + y) : at(len, k + d, y1 + y), dir > 0 ? slope : minus(slope), up, S, [0, to - y], (_, q) => (q ? 0.95 : 0.6), o);
      face(0, -0.3, 0.24, -out); face(-out * T, 0, 0.24, out);
      const k0 = out > 0 ? k - T : k;
      this.sheet(side, at(0, k0, y0 + 0.24), slope, w, S, [0, T], () => 1, o);
      this.sheet(side, at(0, k0 + T, y0 - 0.3), minus(w), up, [0, T], [0, 0.54], () => 0.8, o);
      this.sheet(side, at(len, k0, y1 - 0.3), w, up, [0, T], [0, 0.54], () => 0.8, o);
    }
    this.sheet(side, at(0, W, y0 - 0.3), slope, minus(w), S, [0, W], () => 0.6, o);
    this.floors.push({ x0, z0, x1, z1, ramp: axis, y: y0, y1, surf });
  }

  // ── Things ─────────────────────────────────────────────────────────────────
  /** Static props are welded into the level. live: keep it as an object you can move. Parts named x__y stay live, unless pose(parts) sets them for good. */
  prop(name, x, z, { y = 0, yaw = 0, face, solid = true, live = false, scale = 1, tilt = 0, pose } = {}) {
    const o = prop(name), parts = {};
    o.position.set(x, y, z);
    o.rotation.set(0, face ? YAW[face] : yaw, tilt, 'YXZ');
    o.scale.setScalar(scale);
    o.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(o);
    o.traverse(n => { const k = n.name.indexOf('__'); if (k > 0 && !n.isMesh) parts[n.name.slice(k + 2)] = n; });
    if (pose) { pose(parts); o.updateMatrixWorld(true); }
    const held = new Set(pose ? [] : Object.values(parts));
    if (!live) {
      const gone = [];
      o.traverse(m => {
        if (!m.isMesh || m.userData.own) return;
        for (let p = m; p; p = p.parent) if (held.has(p)) return;
        const g = m.geometry.clone().applyMatrix4(m.matrixWorld);
        for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv', 'color'].includes(k)) g.deleteAttribute(k);
        const c = g.attributes.color, a = new Float32Array(g.attributes.position.count * 3).fill(1);   // merging needs one format: plain rgb floats
        if (c) for (let i = 0; i < c.count; i++) { a[i * 3] = c.getX(i); a[i * 3 + 1] = c.getY(i); a[i * 3 + 2] = c.getZ(i); }
        g.setAttribute('color', new THREE.BufferAttribute(a, 3));
        if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
        this.weld(m.material, g);
        gone.push(m);
      });
      gone.forEach(m => m.removeFromParent());
    }
    this.into.add(o);
    const it = { name, obj: o, parts, box };
    if (solid) it.solid = this.solid(box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z);
    return it;
  }

  onWall(o, x, y, z, face, rot = 0) {
    const d = DIR[face];
    o.position.set(x + d[0] * 0.006, y + d[1] * 0.006, z + d[2] * 0.006);
    if (face === 'u') o.rotation.set(-Math.PI / 2, 0, rot); else if (face === 'd') o.rotation.set(Math.PI / 2, 0, rot); else o.rotation.set(0, YAW[face], rot, 'YXZ');
    this.into.add(o);
    return o;
  }
  /** face: the way it looks. 'u' lies on the floor. */
  decal(name, x, y, z, face, { w, h, rot = 0 } = {}) { return this.onWall(decal(name, w, h), x, y, z, face, rot); }
  sign(text, x, y, z, face, opt) { return this.onWall(sign(text, opt), x, y, z, face, opt?.rot); }

  /**
   * A door and the hole for it. face: the way its outside looks. hinge: 'l' or 'r' as seen from outside. swing: 1 opens towards face, -1 away.
   * locked: false, or what the player is told. on: {open, knock...} hooks.
   */
  door({ x, z, y = 0, face, prop: name = 'door_inner', w = 0.78, h = 2.0, hinge = 'l', swing = -1, open = 0, locked = false, label = 'door', hole = true, num, on = {}, metal = false, silent = false }) {
    if (hole) this.hole({ x, z, face, w: w + 0.02, h: h + 0.02, y });
    const piv = new THREE.Group(), leaf = prop(name), yaw = YAW[face], s = hinge === 'l' ? 1 : -1, ux = Math.cos(yaw), uz = -Math.sin(yaw);
    piv.position.set(x - ux * w / 2 * s, y, z - uz * w / 2 * s);
    piv.rotation.y = yaw;
    leaf.scale.x = s;                          // hinge on the right: the same leaf, mirrored, so the handle stays on the far side
    leaf.updateMatrixWorld(true);
    piv.add(leaf);
    this.into.add(piv);
    const parts = {};
    leaf.traverse(n => { const k = n.name.indexOf('__'); if (n.isMesh) n.castShadow &&= !!n.material.map; else if (k > 0) parts[n.name.slice(k + 2)] = n; });      // the letterbox and the hinges throw none
    if (parts.chain) parts.chain.visible = false;
    if (num) { const p = sign(num, { w: 0.1 * num.length, h: 0.09, fg: '#c9b988', px: 160 }); p.position.set(s * w / 2, 1.68, 0.03); piv.add(p); }
    const across = face === 'n' || face === 's', d = {
      x, y, z, face, w, piv, leaf, parts, locked, open, want: open, speed: 2.2, label, on, metal,
      solid: this.solid(across ? x - w / 2 : x - 0.05, y, across ? z - 0.05 : z - w / 2, across ? x + w / 2 : x + 0.05, y + h, across ? z + 0.05 : z + w / 2, { door: true, wall: true }),
      at: V(x, y + 1.05, z),
      /** to 0..1. who: null for the player. */
      set: (to, { speed = 2.2, quiet = silent } = {}) => {
        if (to === d.want) return;
        const was = d.want;
        d.want = to; d.speed = speed;
        if (!quiet) this.g.audio.play(d.metal ? (to > was ? 'door_metal_open' : 'door_metal_close') : speed > 5 ? 'door_slam' : speed < 0.6 ? 'door_creak' : to > was ? 'door_open' : 'door_close', { at: d.at, vol: speed > 5 ? 1.2 : 0.7 });
        if (to > was) d.on.open?.();
      },
      tick: dt => {
        if (d.open !== d.want) d.open += Math.sign(d.want - d.open) * Math.min(Math.abs(d.want - d.open), dt * d.speed * (0.25 + Math.sin(Math.min(1, Math.max(0, d.open)) * Math.PI) * 0.9));
        piv.rotation.y = yaw - swing * s * d.open * 1.75;
        d.solid.on = d.open < 0.35;
      },
    };
    d.use = this.use({
      at: d.at, r: 0.5, dist: 1.7, label: () => (d.want > 0.5 ? `Close the ${d.label}` : `Open the ${d.label}`), when: () => d.locked !== 'never',
      act: () => {
        if (d.locked) { this.g.audio.play('door_locked', { at: d.at, vol: 0.7 }); this.g.player.noise(5); if (d.locked !== true) this.g.ui.note1(d.locked); d.on.locked?.(); return; }
        d.set(d.want > 0.5 ? 0 : 1);
        this.g.player.noise(this.g.player.crouch ? 2 : 5);
      },
    });
    d.tick(0);
    this.doors.push(d);
    return d;
  }

  /** Something you can press E on. label: string or function. act may be a generator. hold: seconds. */
  use(u) {
    u.at = u.at.isVector3 ? u.at : V(...u.at);
    this.usables.push(Object.assign(u, { r: u.r ?? 0.25, dist: u.dist ?? 1.8, on: true }));
    return u;
  }

  /** Runs fn when the player walks in. */
  zone([x0, z0, x1, z1], fn, { once = true, y0 = -99, y1 = 99 } = {}) { const q = { x0, z0, x1, z1, y0, y1, fn, once, in: false, on: true }; this.zones.push(q); return q; }

  /** A place to hide. eye: where the camera goes; yaw: the way it looks out. */
  hide(h) {
    h.used = 0;
    h.at = V(...h.at); h.eye = V(...h.eye);
    this.hides.push(h);
    h.useable = this.use({ at: h.at, r: 0.55, dist: 1.8, label: h.label ?? 'Hide', when: () => !this.g.player.hidden && (h.when?.() ?? true), act: () => this.g.player.hideIn(h) });
    return h;
  }

  // ── Light ──────────────────────────────────────────────────────────────────
  /** i: candela. kind: steady | tube | dying | tv | beacon. mesh: a prop part that glows with it. */
  light({ x, y, z, color = 0xffd9a0, i = 6, d = 10, kind = 'steady', on = true, mesh, glow = 2.2, buzz = false, air = 1 }) {      // air: how much of it hangs in the air
    const l = { pos: V(x, y, z), color: new THREE.Color(color), i, d, kind, on, k: on ? 1 : 0, fade: 0, seed: rnd() * 100, mesh: mesh && [], glow, air };
    mesh?.traverse(m => { if (m.isMesh && m.material.emissive) { if (!m.userData.own) m.material = m.material.clone(); m.material.emissive.copy(l.color); l.mesh.push(m.material); } });
    if (buzz) l.buzz = this.g.audio.play('buzz_light', { at: l.pos, vol: 0.12, loop: true, ref: 0.8 });
    this.lights.push(l);
    return l;
  }

  flicker(l, t, calm) {
    if (!l.on) return 0;
    const n = (a, b) => { const x = Math.sin((Math.floor(t * a) + l.seed) * 127.1 + b) * 43758.5; return x - Math.floor(x); };
    if (calm && l.kind !== 'beacon') return l.kind === 'dying' ? 0.35 + 0.25 * Math.sin(t * 1.3 + l.seed) : 0.9 + 0.1 * Math.sin(t * 2 + l.seed);
    switch (l.kind) {
      case 'tube': return n(0.35, 1) > 0.72 && n(17, 2) > 0.55 ? 0.12 : 0.94 + 0.06 * n(24, 3);
      case 'dying': return n(0.5, 1) > 0.45 ? 0.03 : n(14, 2) > 0.5 ? 0.9 : 0.05;
      case 'tv': return 0.55 + 0.3 * n(3, 1) + 0.25 * n(11, 2);
      default: return 1;
    }
  }

  // ── Questions the rest of the game asks ─────────────────────────────────────
  groundAt(x, z, y) {
    let best = null;
    for (const f of this.floors) {
      if (x < f.x0 || x > f.x1 || z < f.z0 || z > f.z1) continue;
      const h = f.ramp ? f.y + (f.y1 - f.y) * (f.ramp === 'z' ? (z - f.z0) / (f.z1 - f.z0) : (x - f.x0) / (f.x1 - f.x0)) : f.y;
      if (h <= y + 0.5 && (!best || h > best.y)) best = { y: h, surf: f.surf };
    }
    return best;
  }

  /** Slides a circle out of everything solid between y+0.3 and y+tall. */
  push(p, r, tall = 1.6) {
    for (let k = 0; k < 3; k++) for (const s of this.solids) {
      if (!s.on || p.y + tall < s.y0 || p.y + 0.3 > s.y1 || p.x < s.x0 - r || p.x > s.x1 + r || p.z < s.z0 - r || p.z > s.z1 + r) continue;
      const cx = Math.min(s.x1, Math.max(s.x0, p.x)), cz = Math.min(s.z1, Math.max(s.z0, p.z)), dx = p.x - cx, dz = p.z - cz, d = Math.hypot(dx, dz);
      if (d >= r) continue;
      if (d > 1e-5) { p.x = cx + dx / d * r; p.z = cz + dz / d * r; continue; }
      const m = [[p.x - s.x0, -1, 0], [s.x1 - p.x, 1, 0], [p.z - s.z0, 0, -1], [s.z1 - p.z, 0, 1]].sort((a, b) => a[0] - b[0])[0];
      p.x += m[1] * (m[0] + r); p.z += m[2] * (m[0] + r);
    }
  }

  /** Distance along a→b to the first solid that passes the test, or Infinity. */
  ray(a, b, test = () => true) {
    const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
    let best = Infinity;
    for (const s of this.solids) if (s.on && test(s)) { const t = slab(s, a, dx, dy, dz); if (t < best) best = t; }
    return best * Math.hypot(dx, dy, dz);
  }
  /** Solids marked body (people) or clear (bars, rails) do not hide anything. */
  sees(a, b) { return this.ray(a, b, s => !s.body && !s.clear && (s.wall || s.y1 - s.y0 > 1.5)) === Infinity; }
  wallsBetween(a, b) {
    const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
    let n = 0;
    for (const s of this.solids) if (s.on && s.wall && slab(s, a, dx, dy, dz) < Infinity) n += s.door ? 2 : 1;
    return Math.ceil(n / 2);
  }

  /** Is this point on the player's screen, with nothing in the way? */
  seen(p, slack = 0.12) {
    const c = this.g.view.cam, d = V(p.x, p.y, p.z).sub(c.getWorldPosition(tmp)), l = d.length();
    if (l > 45) return false;
    const half = Math.atan(Math.tan(c.fov * Math.PI / 360) * c.aspect);
    return d.dot(c.getWorldDirection(tmp2)) / l > Math.cos(half + slack) && this.sees(c.getWorldPosition(tmp), p);
  }
  /** Do fn the first time p is out of sight (and at least `far` metres away). Returns a cancel function. */
  unseen(p, fn, far = 0) {
    const t = this.g.run((function* () { yield () => !this.seen(p, 0.3) && this.g.player.pos.distanceTo(p) > far; yield 0.15; fn(); }).bind(this));
    return () => t.stop();
  }

  // ── Paths ──────────────────────────────────────────────────────────────────
  nav(y = 0) {
    y = this.floors.reduce((h, f) => (!f.ramp && Math.abs(f.y - y) < Math.abs(h - y) ? f.y : h), Infinity);      // the storey nearest to y
    if (this.navs.has(y)) return this.navs.get(y);
    const C = 0.25, R = 0.27, fs = this.floors.filter(f => Math.abs(f.y - y) < 0.6 || (f.ramp && Math.min(f.y, f.y1) - 0.5 < y && Math.max(f.y, f.y1) + 0.5 > y));
    const x0 = Math.min(...fs.map(f => f.x0)), z0 = Math.min(...fs.map(f => f.z0)), W = Math.ceil((Math.max(...fs.map(f => f.x1)) - x0) / C), H = Math.ceil((Math.max(...fs.map(f => f.z1)) - z0) / C), free = new Uint8Array(W * H);
    for (const f of fs) for (let j = Math.max(0, Math.floor((f.z0 - z0) / C)); j < Math.min(H, (f.z1 - z0) / C); j++) for (let i = Math.max(0, Math.floor((f.x0 - x0) / C)); i < Math.min(W, (f.x1 - x0) / C); i++) free[j * W + i] = 1;
    for (const s of this.solids) {
      if (s.door || !s.on || s.y0 > y + 1.7 || s.y1 < y + 0.3) continue;
      for (let j = Math.max(0, Math.floor((s.z0 - R - z0) / C + 0.5)); j < Math.min(H, (s.z1 + R - z0) / C - 0.5); j++) for (let i = Math.max(0, Math.floor((s.x0 - R - x0) / C + 0.5)); i < Math.min(W, (s.x1 + R - x0) / C - 0.5); i++) free[j * W + i] = 0;
    }
    const n = { C, x0, z0, W, H, free, y };
    this.navs.set(y, n);
    return n;
  }

  /** A walkable route as [{x, z}…], or null. ok(x, z) can rule cells out. */
  path(a, b, ok) {
    const n = this.nav(a.y ?? 0), { C, W, H, free } = n, ci = x => Math.floor((x - n.x0) / C), cj = z => Math.floor((z - n.z0) / C);
    const near = (x, z) => {
      const i0 = ci(x), j0 = cj(z);
      for (let r = 0; r < 9; r++) { let best = -1, bd = 1e9; for (let j = j0 - r; j <= j0 + r; j++) for (let i = i0 - r; i <= i0 + r; i++) if (i >= 0 && j >= 0 && i < W && j < H && free[j * W + i]) { const d = (i - i0) ** 2 + (j - j0) ** 2; if (d < bd) { bd = d; best = j * W + i; } } if (best >= 0) return best; }
      return -1;
    };
    const s = near(a.x, a.z), t = near(b.x, b.z);
    if (s < 0 || t < 0) return null;
    const G = new Float32Array(W * H).fill(1e9), from = new Int32Array(W * H).fill(-1), done = new Uint8Array(W * H), heap = [[0, s]], tx = t % W, tz = (t / W) | 0;
    G[s] = 0;
    const up = () => { let i = heap.length - 1; while (i) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; i = p; } };
    const pop = () => { const top = heap[0], e = heap.pop(); if (heap.length) { heap[0] = e; for (let i = 0; ;) { const l = 2 * i + 1, r = l + 1; let m = i; if (l < heap.length && heap[l][0] < heap[m][0]) m = l; if (r < heap.length && heap[r][0] < heap[m][0]) m = r; if (m === i) break; [heap[m], heap[i]] = [heap[i], heap[m]]; i = m; } } return top; };
    while (heap.length) {
      const c = pop()[1];
      if (c === t) break;
      if (done[c]) continue;
      done[c] = 1;
      const x = c % W, z = (c / W) | 0;
      for (const [dx, dz, w] of NEI) {
        const i = x + dx, j = z + dz, k = j * W + i;
        if (i < 0 || j < 0 || i >= W || j >= H || !free[k] || done[k] || (dx && dz && (!free[z * W + i] || !free[j * W + x])) || (ok && !ok(n.x0 + (i + 0.5) * C, n.z0 + (j + 0.5) * C))) continue;
        const g = G[c] + w;
        if (g < G[k]) { G[k] = g; from[k] = c; heap.push([g + Math.hypot(i - tx, j - tz), k]); up(); }
      }
    }
    if (from[t] < 0 && s !== t) return null;
    const cells = [];
    for (let c = t; c >= 0; c = from[c]) cells.push(c);
    cells.reverse();
    const pt = c => ({ x: n.x0 + (c % W + 0.5) * C, z: n.z0 + (((c / W) | 0) + 0.5) * C }), out = [];
    const clear = (p, q) => { const m = Math.max(Math.abs(q % W - p % W), Math.abs(((q / W) | 0) - ((p / W) | 0))) * 2; for (let i = 1; i < m; i++) { const f = i / m, x = Math.round(p % W + (q % W - p % W) * f), z = Math.round(((p / W) | 0) + (((q / W) | 0) - ((p / W) | 0)) * f); if (!free[z * W + x] || (ok && !ok(n.x0 + (x + 0.5) * C, n.z0 + (z + 0.5) * C))) return false; } return true; };
    for (let i = 0; i < cells.length - 1;) { let j = cells.length - 1; while (j > i + 1 && !clear(cells[i], cells[j])) j--; out.push(pt(cells[j])); i = j; }
    if (!out.length) out.push(pt(t));
    return out;
  }

  // ── Life ───────────────────────────────────────────────────────────────────
  /** Call once, after everything static has been placed. */
  build() {
    this.rooms.forEach(r => { this.into = r.into; this.buildRoom(r); });
    for (const { m, into, list } of this.geo.values()) {
      const o = new THREE.Mesh(list.length > 1 ? mergeGeometries(list) : list[0], m);
      o.castShadow = !m.transparent && !list.every(q => q.noShade); o.receiveShadow = true;
      o.matrixAutoUpdate = false;
      into.add(o);
    }
    this.geo.clear();
    return this;
  }

  update(dt) {
    const p = this.g.player.pos;
    for (const d of this.doors) d.tick(dt);
    for (const a of this.actors) a.update(dt);
    for (const q of this.zones) {
      const now = q.on && p.x > q.x0 && p.x < q.x1 && p.z > q.z0 && p.z < q.z1 && p.y > q.y0 && p.y < q.y1;
      if (now && !q.in) { if (q.once) q.on = false; const r = q.fn(); if (r?.next) this.g.run(r); }
      q.in = now;
    }
  }

  dispose() {
    this.tasks.forEach(t => t.stop());
    this.actors.forEach(a => a.dispose?.());
    this.group.removeFromParent();
    this.group.traverse(o => { if (o.isMesh && o.matrixAutoUpdate === false) o.geometry.dispose(); });
  }
}

const NEI = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, 1.414], [1, -1, 1.414], [-1, 1, 1.414], [-1, -1, 1.414]], tmp = new THREE.Vector3(), tmp2 = new THREE.Vector3();

function slab(s, a, dx, dy, dz) {
  let t0 = 0, t1 = 1;
  for (const [o, d, lo, hi] of [[a.x, dx, s.x0, s.x1], [a.y, dy, s.y0, s.y1], [a.z, dz, s.z0, s.z1]]) {
    if (Math.abs(d) < 1e-9) { if (o < lo || o > hi) return Infinity; continue; }
    const p = (lo - o) / d, q = (hi - o) / d;
    t0 = Math.max(t0, Math.min(p, q)); t1 = Math.min(t1, Math.max(p, q));
    if (t0 > t1) return Infinity;
  }
  return t0;
}
