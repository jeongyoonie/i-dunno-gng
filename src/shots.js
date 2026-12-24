// Every cut of the film. Time inside a shot is in seconds; 1 beat = 10 frames.
import * as THREE from 'three';
import { c01, outE } from './overlay.js';
import { rng } from './world.js';

const B = 10 / 24, ss = THREE.MathUtils.smoothstep, lerp = THREE.MathUtils.lerp;
const E = { io: x => x * x * (3 - 2 * x), out: x => 1 - (1 - x) ** 3, snap: x => 1 - (1 - x) ** 6, in: x => x ** 3, lin: x => x, back: x => 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2 };
const mix = (a, b, k) => Array.isArray(a) ? a.map((v, i) => v + (b[i] - v) * k) : a + (b - a) * k;
// keys: [time, value, ease-into-this-key]
export function kf(t, keys) { let i = 0; while (i < keys.length - 1 && t >= keys[i + 1][0]) i++; if (i === keys.length - 1 || t <= keys[0][0]) return keys[i][1]; const [a, x] = keys[i], [b, y, e = 'io'] = keys[i + 1]; return mix(x, y, E[e]((t - a) / (b - a))); }
export function kp(t, keys) { let i = 0; while (i < keys.length - 1 && t >= keys[i + 1][0]) i++; if (i === keys.length - 1 || t <= keys[0][0]) return keys[i][1]; const [a, x] = keys[i], [b, y, e = 'io'] = keys[i + 1], k = E[e]((t - a) / (b - a)), o = {}; for (const n in x) o[n] = mix(x[n], y[n], k); return o; }

// ---------------------------------------------------------------- poses
const BASE = { hips: [0, .9, 0], hrot: [0, 0, 0], spine: [0, 0, 0], chest: [0, 0, 0], head: [0, 0, 0], rs: [0, 0, 0], ls: [0, 0, 0], rh: [-.26, .84, .06], lh: [.26, .84, .06], re: [-.6, 0, -1], le: [.6, 0, -1], blade: [-.15, -.6, .75], two: 0, lb: [0, 0, 1], rf: [-.1, .1, 0], lf: [.1, .1, 0], rk: [-.15, 0, 1], lk: [.15, 0, 1], rfr: [0, -.15, 0], lfr: [0, .15, 0], rtoe: 0, ltoe: 0, rg: .35, lg: .3, sword: 0 };
const p = (b, o) => ({ ...b, ...o });
const STAND = p(BASE, { hips: [.03, .9, 0], hrot: [0, .12, -.04], spine: [.02, -.05, .05], chest: [-.05, -.05, .02], rf: [-.13, .1, .02], lf: [.1, .1, -.05], rfr: [0, -.3, 0] });
const READY = p(BASE, { hips: [0, .68, 0], hrot: [.12, -.65, 0], spine: [.12, .12, 0], chest: [.1, .22, 0], head: [-.12, .32, 0], rh: [-.32, .92, .12], two: 1, le: [.6, -1, .2], re: [-1, -.4, -.4], blade: [-.95, -.28, -.45], rf: [-.36, .1, -.42], lf: [.28, .1, .36], rfr: [0, -1.1, 0], lfr: [0, .15, 0], rk: [-.8, 0, .6], lk: [.3, 0, 1], rg: 1, sword: 1 });
const run = (ph) => { const s = Math.sin(ph), c = Math.cos(ph), foot = q => [Math.sin(q) * .46 + .02, Math.max(0, Math.cos(q)) * .34]; const [rz, ry] = foot(ph), [lz, ly] = foot(ph + Math.PI); return p(BASE, { hips: [0, .74 + .05 * Math.abs(c), 0], hrot: [.62, s * .22, 0], spine: [.18, -s * .15, 0], chest: [.12, -s * .25, 0], head: [-.75, 0, 0], rh: [-.42, .86, -.36], re: [-1, .5, 0], lh: [.34, 1.0 + s * .12, .05 + s * .34], le: [.8, -.2, -1], blade: [-.8, .16, -.8], rf: [-.08, .14 + ry, rz - .06], lf: [.08, .14 + ly, lz - .06], rfr: [ry * 2.2 + (rz < 0 ? .7 : -.2), 0, 0], lfr: [ly * 2.2 + (lz < 0 ? .7 : -.2), 0, 0], rg: 1, lg: .9, sword: 1 }); };
const TUCK = p(BASE, { hips: [0, .95, 0], hrot: [.35, -.3, .1], spine: [.25, .1, 0], chest: [.2, .3, 0], head: [-.35, .2, 0], rh: [-.5, 1.25, -.1], re: [-1, 0, -.6], blade: [-.8, .55, -.6], lh: [.42, 1.12, .32], le: [1, -.3, 0], rf: [-.16, .62, -.12], lf: [.12, .52, .3], rfr: [1.1, 0, 0], lfr: [.5, 0, 0], rk: [-.4, .2, 1], lk: [.3, .3, 1], rg: 1, lg: .15, sword: 1 });
const HIGH = p(BASE, { hips: [0, .95, 0], hrot: [-.25, -.25, 0], spine: [-.2, 0, 0], chest: [-.3, .1, 0], head: [.35, .2, 0], rh: [-.06, 1.75, -.02], two: 1, re: [-1, .3, .4], le: [1, .3, .4], blade: [-.15, .75, -.75], rf: [-.18, .36, -.36], lf: [.12, .52, .16], rfr: [1.2, 0, 0], lfr: [.6, 0, 0], rk: [-.3, 0, 1], lk: [.3, .2, 1], rg: 1, sword: 1 });
const CUT_END = p(BASE, { hips: [0, .66, .1], hrot: [.45, .55, 0], spine: [.25, .15, 0], chest: [.2, .3, 0], head: [-.3, -.55, 0], rh: [.26, .72, .42], two: 1, re: [-.8, -.6, .2], le: [1, -.3, -.4], blade: [.75, -.35, .35], rf: [-.24, .1, .46], lf: [.2, .1, -.42], rfr: [0, -.1, 0], lfr: [.35, .5, 0], rk: [-.2, 0, 1], lk: [.4, 0, 1], rg: 1, sword: 1 });
const RISE_END = p(CUT_END, { hips: [0, .8, .05], hrot: [-.1, .6, 0], spine: [-.1, .1, 0], chest: [-.2, .3, 0], head: [.05, -.6, 0], rh: [.24, 1.5, .3], blade: [.45, .85, -.1], two: .0, lh: [.42, 1.0, -.3], lg: .6 });
const WIND_L = p(CUT_END, { hips: [0, .72, 0], hrot: [.1, .8, 0], rh: [.24, 1.18, -.02], blade: [.4, .35, -.9], head: [-.1, -.7, 0] });
const CUT_R = p(CUT_END, { hips: [0, .7, .1], hrot: [.25, -.6, 0], spine: [.15, -.15, 0], chest: [.1, -.3, 0], head: [-.2, .6, 0], rh: [-.55, 1.12, .2], two: 0, lh: [.35, 1.05, -.28], lg: .7, blade: [-.85, .05, .1], re: [-1, -.5, -.3], rf: [-.26, .1, -.3], lf: [.22, .1, .4], rfr: [.3, -.8, 0], lfr: [0, .1, 0] });
const LAND = p(BASE, { hips: [0, .42, -.02], hrot: [.5, .25, 0], spine: [.2, 0, 0], chest: [.12, .1, 0], head: [-.42, -.1, 0], rh: [-.56, .78, -.2], re: [-1, .5, -.3], blade: [-.85, .32, -.5], lh: [.24, .07, .42], le: [1, .4, 0], lb: [-.6, 0, .6], rf: [-.32, .12, -.38], lf: [.2, .1, .24], rfr: [.75, -.5, 0], lfr: [0, .3, 0], rk: [-1, 0, .7], lk: [.6, .2, 1], rg: 1, lg: .05, rtoe: .5, sword: 1 });
const VICTORY = p(STAND, { hips: [.02, .89, 0], hrot: [0, .3, -.05], chest: [-.06, .1, .03], head: [.05, .1, .05], rh: [-.52, 1.02, .06], re: [-1, -.3, -.5], blade: [-.55, -.75, .1], lh: [.24, .86, .1], rf: [-.2, .1, .04], lf: [.12, .1, -.06], rg: 1, sword: 1 });
const HAND_EAR = p(STAND, { lh: [.215, 1.375, .035], le: [1, -1.6, .1], lb: [-.25, .1, -1], lg: .28, ls: [0, 0, .2], head: [.08, -.1, .1] });

const breathe = (P, t, k = 1) => p(P, { chest: [P.chest[0] + Math.sin(t * 2.2) * .025 * k, P.chest[1], P.chest[2]], hips: [P.hips[0], P.hips[1] + Math.sin(t * 2.2 - .6) * .004 * k, P.hips[2]] });
const jolt = (t, t0, a = .25, d = 7) => t < t0 ? [0, 0, 0] : [0, 1, 2].map(i => Math.sin((t - t0) * (61 + i * 17) + i * 2) * a * Math.exp(-(t - t0) * d));
const plus = (a, b) => a.map((v, i) => v + b[i]);
const blinkAt = (t, ...ts) => Math.max(0, ...ts.map(b => 1 - Math.abs(t - b) / .09));


export const SHOTS = {
  // ================= I. SILENCE
  city: {
    enter(c) { c.light([-.42, .7, 1], [0, 0, 0], 16); },
    at(c, t, d) {
      const k = E.io(c01(t / d) ** .8);
      c.hero(breathe(STAND, t), { pos: [0, 0, 6.6] }); c.wind(1.5, 0, -7); c.face({ blink: 1 });
      c.cam(kf(t, [[0, [34, 62, -66]], [2.7, [9, 17, -26], 'io'], [d, [3.0, 2.3, -.6], 'out']]), kf(t, [[0, [-20, 24, 90]], [2.7, [-3, 9, 40]], [d, [-1.2, 2.3, 16], 'out']]), lerp(56, 42, k), (1 - k) * -.12);
      c.fxp({ fade: 1 - c01(t * 1.4), ca: .0004, bars: .8 });
      const o = c.ov, a = Math.min(outE((t - 1.1) * 1.4), c01((d - t) * 5)); if (a > 0) { o.mark(); const x = 150 - (1 - a) * 90; o.quad('#e6ff2e', x, 742, 12, 150, 0, a); o.text('HALCYON WARD', x + 40, 806, 74, { font: o.DELA, a }); o.text('第七区', x + 40, 868, 46, { font: o.DELA, a, col: '#ffb3d4' }); o.text('6:42 PM', x + 206, 868, 48, { a, weight: 500 }); }
    },
  },
  back: {
    enter(c) { c.light([-.5, .55, .9], [0, 1, 5], 6, '#ffd9c0', 3.1); },
    at(c, t, d) {
      const k = E.io(c01(t / d));
      c.hero(breathe(p(STAND, { hrot: [0, .22, -.04], head: [-.04, kf(t, [[0, -.1], [d, .25]]), 0] }), t), { pos: [0, 0, 6.6] }); c.wind(4.5, 1.5, -5.5); c.face({ blink: 1 });
      c.cam(mix([1.45, .35, 3.9], [1.05, 1.42, 4.7], k), mix([-.35, 1.55, 9], [-.45, 1.60, 9], k), lerp(42, 36, k), .02);
      c.fxp({ focus: 2.6, aperture: .010 });
      c.ov.sub('Every dusk, for nine minutes…', t, .7, d - .15);
    },
  },
  face: {
    enter(c) { c.light([-.75, .55, .75], [0, 1.4, 6.6], 2, '#ffe6da', 3.0, 1.15); },
    at(c, t, d) {
      const k = E.io(c01(t / d)), op = ss(t, 1.7, 2.0);
      c.hero(breathe(p(STAND, { hrot: [0, 0, 0], head: [kf(t, [[0, .22], [1.6, .2], [2.5, -.1, 'out'], [d, -.13]]), kf(t, [[0, .12], [1.6, .10], [2.6, -.12, 'out']]), .04] }), t), { pos: [0, 0, 6.6] }); c.wind(6, .8, -3);
      c.face({ blink: Math.max(1 - op, blinkAt(t, 3.1)), sad: .10, ou: t > .5 && t < 1.5 ? .22 * Math.abs(Math.sin(t * 13)) : 0, lookUp: op * .4 });
      c.cam(mix([-.42, 1.42, 7.62], [-.30, 1.40, 7.42], k), mix([.05, 1.435, 6.6], [.05, 1.45, 6.6], k), lerp(25, 23, k));
      c.fxp({ focus: .95, aperture: .020, vig: .55 });
      c.ov.sub('…this city forgets how to make a sound.', t, .35, d - .9);
    },
  },
  silence: {
    enter(c) { c.light([-.4, .6, 1], [0, 0, 6], 12, '#ffd0c4', 2.8); },
    at(c, t, d) {
      const m = ss(t, .5, 2.4), r = kf(t, [[.7, 0], [1.05, .22, 'out'], [1.6, .20], [2.0, .62, 'snap'], [d, 1]]), k = E.io(c01(t / d));
      c.W.U.uMute.value = m; c.W.U.uRift.value = r; c.W.sun.intensity = lerp(2.8, 1.3, m); c.W.hemi.intensity = lerp(1.1, .9, m);
      c.W.sun.color.set('#ffd0c4').lerp(new THREE.Color('#ff6f8e'), m);
      c.hero(breathe(p(STAND, { head: [kf(t, [[1, 0], [1.6, -.3, 'out']]), 0, 0] }), t), { pos: [0, 0, 6.6] }); c.wind(1, 1, lerp(-6, 9, ss(t, 1.8, 2.4))); c.face({});
      const e = E.out(c01((t - 2.2) / 2.3)); if (t > 2.2) c.E.set({ pos: [lerp(3, 1.5, e), lerp(31, 11.5, e), lerp(74, 34, e)], scale: lerp(1.5, 3.4, e), pitch: -.1, power: e * .9, l: [2.7, -.6, 1], r: [-2.7, -.6, 1], lr: [-.7, .2, -.3], rr: [-.7, -.2, .3], lc: .3, rc: .3 }, t);
      c.cam(plus(mix([-1.5, .55, 1.0], [-1.1, .75, 1.9], k), jolt(t, 2.0, .16, 2.5)), mix([.4, 3.4, 16], [.7, 5.8, 20], E.io(c01((t - .6) / 2))), lerp(46, 58, k), -.03);
      c.fxp({ sat: lerp(1.08, .8, m), glitch: t > 2 && t < 2.35 ? .9 : t > .7 && t < .85 ? .5 : 0, flash: Math.max(0, .55 - Math.abs(t - 2.04) * 6), focus: 9, aperture: .0 });
    },
  },
  hush: {
    mute: 1, rift: 1,
    enter(c) {
      c.light([.5, .8, -.5], [0, 4, 14], 14, '#c9b8ff', 2.3, 1.0);
      c.fx.debris({ t: 1.02, pos: [3.7, .3, 10.8], n: 46, speed: 9, spread: .9, dir: [0, .9, -.5], size: .42 }); c.fx.puffs({ t: 1.02, pos: [3.7, .1, 10.6], n: 20, r: 3, size: .95, life: 1.7, color: '#8d84b8' }); c.fx.ring({ t: 1.02, pos: [3.7, .1, 10.6], r: 9, color: '#ff2350', life: .8 });
    },
    at(c, t, d) {
      const s = kf(t, [[0, 0], [.72, 0], [1.02, 1, 'in']]), k = c01(t / d), lean = kf(t, [[0, 0], [1.6, 0], [3, 1]]);
      c.W.sun.color.set('#c9b8ff'); c.wind(2, 2, -9);
      c.hero(p(BASE, {}), { pos: [0, -50, 0] });
      c.E.set({ pos: [0, lerp(8.8, 7.4, lean), lerp(22, 18.6, lean)], scale: 2.9, pitch: lerp(.02, .22, lean), roll: lerp(0, -.2, lean), power: kf(t, [[0, .5], [.9, .6], [1.05, 1.5, 'out'], [d, 1]]), l: mix([2.7, .5, 1.4], [-1.25, -2.85, 3.75], s), lr: mix([-1.1, 0, .2], [.12, 0, 0], s), lc: lerp(.05, .75, s), r: [-2.6, .5, 1.6], rr: [-.8, 0, -.4], rc: kf(t, [[1.6, .1], [2.6, .9]]) }, t);
      c.cam(plus(kf(t, [[0, [-2.4, .6, 2.6]], [d, [-1.7, .9, 3.6]]]), jolt(t, 1.02, .5, 4)), kf(t, [[0, [1.0, 4.0, 16]], [d, [.7, 4.9, 16]]]), lerp(52, 46, k), .08);
      c.fxp({ sat: .95, flash: Math.max(0, .5 - Math.abs(t - 1.04) * 8), glitch: t > 1.02 && t < 1.25 ? .6 : 0 });
      const a = Math.min(outE((t - 1.55) * 2.2), c01((d - t) * 7)); if (a > 0) { const o = c.ov; o.mark(); const x = 190 - (1 - a) * 160; o.quad('#0b0616', x - 40, 716, 760, 176, 44, a * .82); o.quad('#ff2350', x - 60, 716, 16, 176, 44, a); o.text('THE HUSH', x + 30, 806, 92, { font: o.DELA, a }); o.text('無音の王', x + 26, 868, 44, { font: o.DELA, a, col: '#ff4a70' }); o.text('It eats every sound it hears', x + 230, 866, 36, { a, weight: 500 }); }
    },
  },
  // ================= II. DROP
  play: {
    mute: 1, rift: 1,
    enter(c) { c.light([.25, .45, 1], [0, 1.4, 5], 2, '#ffd9e2', 2.5, 1.0); c.fx.flare({ t: 2.06, pos: [.16, 1.475, 5.03], size: .55, life: .35, power: 1.1 }); c.fx.ring({ t: 2.06, pos: [.14, 1.45, 5], rot: [0, 1.2, 0], r: 1.3, life: .6, power: 1.2, thick: .05 }); },
    at(c, t, d) {
      const on = ss(t, 2.06, 2.2), k = E.io(c01(t / d)); c.W.U.uMute.value = 1 - on * .9; c.W.U.uRift.value = 1;
      c.hero(breathe(kp(t, [[0, p(STAND, { lh: [.3, 1.05, .2], head: [.1, 0, 0] })], [.9, p(HAND_EAR, { lh: [.232, 1.37, .045] })], [1.85, p(HAND_EAR, { lh: [.232, 1.37, .045] })], [2.06, HAND_EAR, 'out'], [d, p(HAND_EAR, { head: [-.03, .10, .05] })]]), t), { pos: [0, 0, 5] }); c.wind(-2.5, 1, -4 - on * 9);
      c.face({ blink: Math.max(kf(t, [[.7, 0], [.9, 1], [2.1, 1], [2.25, 0]]), 0), relaxed: 0, happy: 0, angry: on * .22, ih: t > .55 && t < 1.7 ? .25 * Math.abs(Math.sin(t * 12)) : 0 }); c.led(1 + on * 1.6);
      c.cam(plus(mix([.72, 1.46, 6.02], [.60, 1.45, 5.86], k), jolt(t, 2.06, .012, 6)), mix([.04, 1.43, 5], [.035, 1.445, 5], k), lerp(27, 24, k), -.05);
      c.fxp({ focus: 1.05, aperture: .018, sat: lerp(.55, 1.12, on), blur: on * .06 * Math.exp(-(t - 2.06) * 6), bx: .6, by: .55 });
      c.ov.sub('Guess I’ll bring my own.', t, .4, 2.0);
    },
  },
  draw: {
    rift: 1, mute: .1,
    enter(c) {
      c.light([-.7, .7, .8], [0, 1, 4], 5, '#ffe2d8', 3.1, 1.15);
      c.fx.ring({ t: .42, pos: [0, .06, 4], r: 5, power: 1.4 }); c.fx.puffs({ t: .42, pos: [0, .05, 3.6], n: 14, r: 1.7, size: .26, life: .9 }); c.fx.sparks({ t: .30, pos: [-.5, 1.0, 4.1], n: 50, speed: 5, grav: 4, seed: 3, size: .010, power: 3 });
      c.fx.slash({ t: .28, pos: [0, .95, 4], rot: [.15, 0, -.25], r: 1.75, span: 4.4, width: .55, life: .5, squash: .45, power: 1.5 }); c.fx.bolts({ t: 0, from: [-.5, 1.6, 4.1], to: [-.3, .6, 4.3], n: 4, life: .4, amp: .3 });
    },
    at(c, t, d) {
      const K = [[0, p(STAND, { rh: [.1, 1.12, .3], blade: [.6, .6, .2], sword: 0, hrot: [0, .5, 0], head: [.05, -.35, 0], rg: 1 })], [.26, p(READY, { hips: [0, .8, 0], hrot: [.05, .5, 0], rh: [.12, 1.1, .3], blade: [.9, .1, .4], two: 0, head: [0, -.4, 0], lh: [.35, 1.0, -.1] }), 'io'], [.46, p(CUT_R, { head: [-.1, .55, 0] }), 'out'], [.85, p(CUT_R, { rh: [-.58, 1.06, .1], hips: [0, .69, .08], head: [-.1, .55, 0] })], [1.25, READY], [d, p(READY, { hips: [0, .64, 0] })]];
      c.hero(kp(t, K), { pos: [0, 0, 4], yaw: 0 }); c.wind(0, 4, -14); c.face({ angry: .35 }); c.led(2);
      c.cam(plus(kf(t, [[0, [1.5, .55, 7.4]], [.5, [1.35, .5, 7.0], 'out'], [d, [1.0, .42, 6.5], 'io']]), jolt(t, .4, .07, 8)), [-.12, .98, 4], kf(t, [[0, 34], [.5, 38, 'out'], [d, 36]]), .07);
      c.fxp({ lines: .55 * ss(t, 1.2, d), focus: 3.3, aperture: .008, flash: Math.max(0, .3 - Math.abs(t - .34) * 7) });
    },
  },
  dash: {
    rift: 1, mute: .1,
    enter(c) { c.light([-.8, .7, .5], [0, 1, 4], 9, '#ffe2d8', 3.1, 1.15); for (let i = 0; i < 7; i++) c.fx.puffs({ t: .1 + i * .2, pos: [0, 0, -6 + i * 2.3], n: 7, r: .6, size: .26, life: .6, seed: i + 2, dir: [0, .1, -.7] }); c.fx.sparks({ t: .0, pos: [-.7, .2, -6], n: 30, speed: 3, seed: 5 }); },
    at(c, t, d) {
      const z = -6.5 + t * 11.2, P = run(t * 15.5); c.hero(P, { pos: [0, 0, z] }); c.wind(0, 1.5, -20); c.face({ angry: .55 }); c.led(2);
      const k = c01(t / d); c.cam(plus([lerp(3.0, 1.5, k), lerp(.7, .45, k), z + lerp(.4, 2.9, E.io(k))], [Math.sin(t * 40) * .015, Math.sin(t * 53) * .02, 0]), [0, .92, z + .25], lerp(40, 44, k), lerp(-.06, .12, k));
      c.fxp({ lines: .5, blur: .05, by: .5, bx: lerp(.5, .5, k) });
    },
  },
  evade: {
    rift: 1, mute: .1,
    enter(c) {
      c.light([-.5, .8, .25], [0, 2, 6], 11, '#ffe2d8', 3.1, 1.15);
      c.fx.debris({ t: .5, pos: [.8, .1, 6.8], n: 60, speed: 6, spread: 1, dir: [.4, .9, 0], size: .3, life: 3, grav: 4.5 }); c.fx.puffs({ t: .5, pos: [1.4, 0, 6.8], n: 20, r: 2.2, size: .62, life: 1.8, color: '#b5a7dc' }); c.fx.ring({ t: .5, pos: [0, .1, 6.4], r: 8, color: '#ff2350', life: .9 });
    },
    at(c, t, d) {
      // slow motion between 0.62 s and 1.9 s
      const u = kf(t, [[0, 0], [.62, .62, 'lin'], [1.9, .98, 'lin'], [d, 1.6, 'lin']]), s = kf(u, [[.22, 0], [.5, 1, 'in']]), y = kf(u, [[.34, 0], [.85, 2.3, 'out'], [1.6, 3.5, 'in']]);
      const spin = kf(u, [[.36, 0], [1.25, 1]]) * Math.PI * 2;
      const P = kp(u, [[0, run(u * 15)], [.3, run(4.6)], [.42, TUCK, 'out'], [.85, p(TUCK, { rh: [-.56, 1.3, .1], blade: [-.9, .35, .2] })], [1.25, p(HIGH, {})], [1.6, HIGH]]);
      c.hero(P, { pos: [kf(u, [[.3, 0], [1.3, -.4]]), y, kf(u, [[0, 2.7], [.35, 5.0, 'lin'], [1.4, 7.4, 'lin']])], pitch: spin * .99, pivot: .95 }); c.wind(0, 3, -9); c.face({ angry: .4 }); c.led(2);
      c.E.set({ pos: [2.2, 7.6, 19.5], scale: 2.9, pitch: .25, power: 1.1, l: mix([.9, .8, 2.6], [.10, -2.45, 4.45], s), lr: mix([-1.3, 0, 0], [.1, 0, 0], s), lc: lerp(-.05, .6, s) }, u);
      const k = E.io(c01(t / d)); c.cam(plus(mix([-3.9, 1.0, 3.4], [-3.4, 1.5, 7.6], k), jolt(t, .5, .3, 6)), mix([.1, 1.9, 4.8], [0, 3.2, 6.8], k), 50, lerp(.05, -.1, k));
      const sl = ss(t, .6, .72) * (1 - ss(t, 1.8, 1.95)); c.fxp({ sat: 1.08 - sl * .45, ca: .0004 + sl * .0012, vig: .5 + sl * .3, blur: .012 * sl, izA: 6.4, izB: 24, impact: t > .5 && t < .56 ? 1 : t >= .56 && t < .62 ? 2 : 0 });
      const a = sl; if (a > 0) { const o = c.ov; o.mark(); o.text('PERFECT EVADE', 150, 850, 78, { font: o.DELA, col: '#e6ff2e', a, stroke: '#0b0616' }); o.text('見切り', 154, 918, 48, { font: o.DELA, a, stroke: '#0b0616' }); }
    },
  },
  flurry: {
    rift: 1, mute: .1,
    enter(c) {
      c.light([-.6, .7, -.4], [0, 3, 12], 9, '#ffe6da', 3.1, 1.2);
      const S = [[.22, [.3, 4.0, 11.4], [0, .2, .9]], [.22 + 1.5 * B, [-.2, 4.1, 11.4], [0, -.2, -.6]], [.22 + 3 * B, [0, 4.2, 11.6], [0, .1, 1.7]]];
      S.forEach(([t, pos, rot], i) => { c.fx.slash({ t, pos, rot, r: 2.6 + i * .5, width: .95, life: .42 }); c.fx.slash({ t: t + .05, pos: plus(pos, [0, .1, .6]), rot: plus(rot, [0, .2, .35]), r: 3.4 + i * .5, width: .5, life: .4, color: '#e6ff2e', power: 2.4 }); c.fx.sparks({ t: t + .02, pos: plus(pos, [0, 0, 1.6]), dir: [i === 1 ? -1 : 1, .4, -.4], n: 90, speed: 15, seed: i + 7, size: .025 }); c.fx.flare({ t: t + .02, pos: plus(pos, [0, 0, 1.4]), size: 5, life: .16, power: 1.6 }); c.fx.debris({ t: t + .02, pos: plus(pos, [0, 0, 2]), n: 18, speed: 9, dir: [0, .3, -.8], color: '#241a3a', size: .3, seed: i + 1, tick: -40 }); });
      const T = .1 + 4.5 * B; for (let i = 0; i < 9; i++) { const a = i * 2.4; c.fx.slash({ t: T + i * .055, pos: [Math.cos(a) * 1.2, 5 + Math.sin(a) * 1.4, 14 + (i % 3) * .3], rot: [Math.sin(i * 5) * .5, Math.cos(i * 3) * .5, i * 2.1], r: 3.2 + (i % 3) * .8, width: .7, life: .32, color: i % 3 ? '#27e6ff' : '#e6ff2e', power: 1.7 }); c.fx.flare({ t: T + i * .055, pos: [Math.cos(a) * 1.6, 5 + Math.sin(a) * 1.6, 14], size: 3, life: .12, power: 1.2 }); }
    },
    at(c, t, d) {
      const seg = t < 1.5 * B ? 0 : t < 3 * B ? 1 : t < 4.5 * B ? 2 : 3, s = t - [0, 1.5, 3, 4.5][seg] * B; c.sub(seg);
      const y = [2.9, 3.1, 3.2, 3.6][seg], z = [10.4, 10.5, 10.6, 9.4][seg];
      const K = [[[0, HIGH], [.16, HIGH], [.27, CUT_END, 'out'], [.7, CUT_END]], [[0, WIND_L], [.16, WIND_L], [.27, CUT_R, 'out'], [.7, CUT_R]], [[0, p(CUT_END, {})], [.16, CUT_END], [.27, RISE_END, 'out'], [.7, RISE_END]], [[0, READY], [.08, p(CUT_R, { sword: 1 }), 'out'], [1, CUT_R]]][seg];
      c.hero(kp(s, K), { pos: [0, y + s * .4, z + E.out(c01(s / .3)) * .5 - .5] }); c.wind(0, 2, -10); c.face({ angry: .7, oh: .3 }); c.led(2.4);
      const hit = .24, wob = jolt(s, hit, .35, 6);
      c.E.set({ pos: plus([.4, 6.6, 21], wob), scale: 2.9, pitch: -.15 + wob[0], roll: wob[1] * .8, power: 1.2, l: [1.6, -.4, 2.1], lr: [-1, 0, .6], r: [-1.6, -.4, 2.1], rr: [-1, 0, -.6], lc: .5, rc: .5 }, t);
      const C = [[[2.6, 2.6, 7.4], [-.1, 4.1, 11.5], 46, .16], [[-3.2, 5.6, 8.2], [.2, 4.0, 11.6], 44, -.2], [[1.4, 1.7, 8.2], [-.1, 4.7, 11.4], 52, -.1], [[-1.6, 3.2, 1.8], [0, 5.0, 14], 50, .06]][seg];
      c.cam(plus(plus(C[0], [0, 0, s * .8]), jolt(s, hit, .16, 9)), C[1], C[2] - s * 5, C[3]);
      const f = Math.floor((s - hit + .012) * 24); c.fxp({ lines: .5, izA: 6.5, izB: 30, impact: seg < 3 && f === 0 ? 1 : seg < 3 && f === 1 ? 2 : seg === 3 && Math.floor(s * 24) === 13 ? 3 : 0, blur: .06 * Math.exp(-Math.max(0, s - hit) * 9) + .01 });
    },
  },
  roar: {
    rift: 1, mute: .3,
    enter(c) { c.light([.5, .4, -1], [0, 7, 20], 9, '#ff9ab8', 2.6, .9); for (let i = 0; i < 3; i++) c.fx.ring({ t: .12 + i * .16, pos: [0, 7.3, 17], rot: [0, Math.PI, 0], r: 11, color: '#ff2350', life: .7, power: 3 }); },
    at(c, t, d) {
      c.hero(BASE, { pos: [0, -50, 0] }); c.E.set({ pos: plus([0, 7, 20], jolt(t, .1, .25, 2)), scale: 2.9, pitch: kf(t, [[0, .3], [.14, -.22, 'out'], [d, -.1]]), roll: .12, power: 2.2, spin: 6, l: [2.5, .9, 1], r: [-2.5, .9, 1], lr: [-1.6, 0, -.6], rr: [-1.6, 0, .6], lc: 0, rc: 0 }, t);
      c.cam(plus([1.4, 4.6, 11.2 - t * 1.6], jolt(t, .1, .22, 1.5)), [0, 7.2, 19], 50, -.13); c.fxp({ tone: .35, lines: .8, lineCol: 0, glitch: .45, blur: .09 * c01((t - .1) * 9), by: .55, ca: .0012 });
    },
  },
  eye: {
    rift: 1, mute: .3,
    enter(c) { c.light([.5, .35, 1], [0, 1.4, 0], 2, '#e2f4ff', 2.8, 1.0); },
    at(c, t, d) {
      const k = E.io(c01(t / d)); c.hero(p(STAND, { hrot: [0, 0, 0], spine: [0, 0, 0], chest: [0, 0, 0], head: [.06, 0, 0] }), { pos: [0, 0, 0] }); c.wind(8, 3, -4); c.face({ angry: .45, blink: 1 - ss(t, .12, .26) }); c.eye(.55 + 1.5 * ss(t, .22, .4)); c.led(2.5);
      c.cam([lerp(.05, .012, k), 1.430, .75], [lerp(.045, .02, k), 1.428, 0], lerp(13.5, 11, k), -.05); c.fxp({ bars: 2.5, blur: .03 * k, flash: .75 * c01((t - d + .16) * 6), flashCol: '#c9fbff', vig: .3, lines: .25 * k });
    },
  },
  // ================= III. ENCORE
  splash: {
    card: 1,
    enter(c) { c.light([-.7, .7, 1], [0, 1, 0], 3, '#fff6ee', 3.1, 1.3); c.fx.slash({ t: .05, pos: [0, 1, .3], rot: [.2, 0, -.5], r: 1.9, width: .6, life: .5 }); c.fx.sparks({ t: .1, pos: [-.4, 1, .5], n: 60, speed: 6, seed: 12, grav: 5 }); },
    at(c, t, d) {
      const POSE = p(BASE, { hips: [0, .80, 0], hrot: [.02, -.5, .08], spine: [.05, .1, -.06], chest: [-.05, .3, -.06], head: [.02, .34, .12], rh: [-.46, 1.32, .16], re: [-1, -.35, -.3], blade: [.38, .78, -.35], lh: [.30, .98, .34], le: [1, -.4, -.2], lb: [-.3, .8, .4], lg: .05, rg: 1, rf: [-.34, .1, -.2], lf: [.24, .1, .26], rfr: [0, -1, 0], lfr: [0, .25, 0], rk: [-.8, 0, .6], sword: 1 });
      const s = Math.min(t * 1.0, .35) + Math.max(0, t - .35) * .22;
      c.hero(breathe(kp(t, [[0, p(READY, { rh: [-.2, .9, .3], two: 0, lh: [.3, 1, .2] })], [.28, POSE, 'snap'], [d, p(POSE, { chest: [-.08, .34, -.06], rh: [-.47, 1.34, .15] })]]), t), { pos: [.62, 0, 0], yaw: kf(t, [[0, -.5], [.3, 0, 'snap'], [d, .10]]) }); c.wind(9, 5, -5); c.face({ happy: .0, relaxed: .28, blinkLeft: 0, blink: blinkAt(t, 1.9), angry: .12 }); c.eye(.8); c.led(2.2);
      c.cam(kf(t, [[0, [-.4, .8, 2.6]], [.35, [-.12, 1.04, 2.9], 'snap'], [d, [.10, 1.14, 2.5], 'lin']]), kf(t, [[0, [.4, 1.2, 0]], [.35, [.08, 1.10, 0], 'snap'], [d, [.14, 1.16, 0], 'lin']]), 36, -.05);
      c.card(t); c.fxp({ bars: 0, flash: Math.max(0, .9 - t * 5), flashCol: '#c9fbff', vig: .12, ca: .0003 });
      const o = c.ov, a = outE((t - .3) * 2.5) * c01((d - t) * 8); if (a > 0) { o.mark(); const x = 110 - (1 - a) * 300; o.quad('#0d0e16', x - 200, 700, 890, 172, 50, a); o.quad('#27e6ff', x - 200, 872, 830, 12, 4, a); o.text('VESPER', x, 828, 142, { font: o.DELA, a, col: '#ffffff' }); o.text('ヴェスパー', x + 4, 672, 50, { font: o.DELA, a, col: '#0d0e16' }); o.text('Signal Courier, Static Records', x + 4, 936, 46, { a, weight: 700, col: '#0d0e16' }); }
    },
  },
  charge: {
    rift: 1, mute: .1,
    enter(c) {
      c.light([-.5, .4, .9], [0, 15, 6], 6, '#d6f6ff', 3.0, 1.2); const tip = () => c.tip(1.2);
      for (let i = 0; i < 4; i++) c.fx.bolts({ t: .3 + i * .45, from: tip, to: () => plus(tip(), [Math.sin(i * 3) * 2.4, .6 + i * .2, -1 - i * .3]), n: 4, life: .7, amp: .45, seed: i + 2, w: .02 });
      for (let i = 0; i < 8; i++) c.fx.ring({ t: .25 + i * .28, pos: [0, 12.6, 6], rot: [-Math.PI / 2, 0, 0], r: 2.6 + i * .35, life: .7, power: .8, thick: .05 }); c.fx.debris({ t: 0, pos: [0, 10, 2.6], n: 46, speed: 2.8, spread: 1.5, dir: [0, 1.1, -.7], life: 3.2, grav: -.6, size: .22, tick: -50, seed: 4 });
    },
    at(c, t, d) {
      const k = c01(t / d), rel = 2.42;
      c.hero(kp(t, [[0, p(TUCK, { rh: [-.3, 1.2, .2], blade: [-.4, .6, .5] })], [.35, p(HIGH, { rh: [-.27, 1.66, -.02], blade: [-.12, 1, -.12], two: 0, lh: [.42, 1.12, .12], lg: .1 }), 'out'], [1.0, p(HIGH, { rh: [-.27, 1.70, -.02], blade: [-.10, 1, -.12], two: 0, lh: [.44, 1.14, .10], lg: .1 })], [1.4, p(HIGH, { rh: [-.10, 1.75, -.02], blade: [-.10, 1, -.12] })], [rel, p(HIGH, { rh: [-.06, 1.77, -.08], blade: [-.05, 1, -.28], chest: [-.38, .1, 0] })], [rel + .12, p(CUT_END, { rf: [-.2, .4, -.2], lf: [.15, .5, .1] }), 'out'], [d + .1, CUT_END]]), { pos: [0, 14 + E.out(k) * .5, 6], pitch: kf(t, [[rel, 0], [d, .5]]) }); c.wind(0, 11, -3); c.eye(1.3); c.led(3);
      c.face({ angry: .55, aa: t > .45 && t < 1.0 ? .45 * Math.abs(Math.sin(t * 11)) : t > rel ? .7 : 0 }); c.blade(1 + E.io(c01(t / 1.6)) * 1.1, 1 + 1.4 * c01(t / 1.5));
      if (t < 1.05) c.cam(mix([.62, 14.75, 8.1], [.45, 14.95, 7.75], E.io(t / 1.05)), mix([0, 15.45, 6], [0, 15.62, 6], t / 1.05), 38, .08);
      else c.cam(plus(kf(t, [[0, [1.7, 13.7, 11.4]], [1.8, [1.0, 13.9, 10.0]], [rel, [.9, 13.9, 9.8]], [d, [.7, 13.4, 11.2], 'out']]), t > .6 ? [Math.sin(t * 47) * .02 * k, Math.sin(t * 59) * .025 * k, 0] : [0, 0, 0]), kf(t, [[0, [0, 15.6, 6]], [1.6, [0, 16.0, 6]], [rel, [0, 16.0, 6]], [d, [0, 15.5, 6], 'out']]), kf(t, [[0, 42], [1.8, 45], [d, 50, 'out']]), kf(t, [[0, .12], [d, -.08]]));
      c.fxp({ lines: .35 * k + (t > rel ? .5 : 0), blur: t > rel ? .1 : .015, flash: c01((t - d + .14) * 7) * .9, flashCol: '#c9fbff' }); c.ov.sub('Turn it up.', t, .4, 1.9);
    },
  },
  sever: {
    rift: 1, mute: .2,
    enter(c) { c.light([-.6, .6, -.8], [0, 6, 14], 12, '#d6f6ff', 3, 1.1); c.fx.cut({ t: .30, pos: [0, 7.2, 13], rot: [0, 0, -.62], len: 90, w: .7, life: 2 }); c.fx.slash({ t: .2, pos: [0, 7.4, 14], rot: [.1, 0, -.6], r: 9, span: 3.9, width: 3.0, life: .6, power: 4, squash: .35 }); },
    at(c, t, d) {
      const s = E.snap(c01((t - .12) / .3)); c.hero(CUT_END, { pos: mix([-7.5, 12.6, 9], [7.4, 1.8, 12.5], s), yaw: 1.1, pitch: .5 }); c.wind(-9, 6, 0); c.face({ angry: .6 }); c.blade(2.1, 2.4);
      c.E.set({ pos: [0, 7, 21], scale: 2.9, pitch: -.05, roll: 0, power: 1.4, l: [2.1, .7, 2], r: [-2.1, .7, 2], lr: [-1.3, 0, .2], rr: [-1.3, 0, -.2], lc: .1, rc: .1, spin: 0 }, t > .36 ? .36 : t);
      c.cam(plus([0, 4.4, -2.2], jolt(t, .3, .3, 7)), [0, 6.7, 20], 50, 0);
      const f = Math.floor(t * 24); c.fxp({ izA: 15.6, izB: 40, impact: f >= 8 && f < 11 ? 2 : f >= 11 && f < 41 ? 1 : f >= 41 && f < 44 ? 3 : 0, split: f >= 11 ? .055 * E.out(c01((t - .46) / 1.3)) : 0, lines: t < .33 ? .7 : 0, flash: Math.max(0, .9 - t * 7), flashCol: '#c9fbff', blur: t < .33 ? .05 : 0 });
    },
  },
  encore: {
    rift: 1, mute: .1,
    enter(c) {
      c.light([.2, .75, -.7], [0, 1, 0], 8, '#fff0e6', 2.8, 1.25); const T = 2 * B, e = [0, 7.5, 21];
      for (let i = 0; i < 10; i++) c.fx.flare({ t: .25 + i * .06, pos: [Math.sin(i * 7) * 3, 7.5 + Math.cos(i * 5) * 3.4, 18], size: 5, life: .25 });
      c.fx.flare({ t: T, pos: e, size: 40, life: .9, power: 3 }); c.fx.ring({ t: T, pos: e, rot: [0, 0, 0], r: 34, life: 1.3, power: 4 }); c.fx.ring({ t: T + .12, pos: e, rot: [-1.2, .3, 0], r: 40, life: 1.6, color: '#ff2f8e', power: 3.5 }); c.fx.ring({ t: T + .25, pos: e, rot: [-1.7, -.4, 0], r: 46, life: 1.7, color: '#e6ff2e', power: 2.6 });
      c.fx.puffs({ t: T + .02, pos: [0, 6.5, 22], n: 46, r: 11, size: 3.4, life: 2.7, color: '#a86fd8', rise: 9 }); c.fx.puffs({ t: T, pos: [0, 7, 20], n: 30, r: 7, size: 2.6, life: 1.7, color: '#ffc9b0', rise: 7, seed: 5 });
      c.fx.debris({ t: T, pos: e, n: 90, speed: 17, spread: 1.4, dir: [0, .4, -.4], life: 3.4, color: '#f3ecff', size: .75, tick: -60, grav: 7 }); c.fx.debris({ t: T, pos: e, n: 70, speed: 14, spread: 1.6, dir: [0, .3, 0], life: 3.4, color: '#241a3a', size: 1.0, tick: -60, grav: 7, seed: 9 }); c.fx.sparks({ t: T, pos: e, n: 260, speed: 34, spread: 1, dir: [0, .4, 0], life: 2.6, size: .07, stretch: .06, seed: 2 }); c.fx.sparks({ t: T + .05, pos: e, n: 160, speed: 28, dir: [0, .2, -.6], life: 2.6, size: .07, color: '#ffb0e0', seed: 21, stretch: .06 });
    },
    at(c, t, d) {
      const T = 2 * B, b = t - T; c.W.U.uRift.value = 1 - ss(t, T + .1, T + 1.2); c.W.U.uMute.value = .1 * (1 - ss(t, T, T + .5));
      c.hero(kp(t, [[0, LAND], [2.3, p(LAND, { hips: [0, .44, -.02] })], [3.2, p(VICTORY, { rh: [-.3, 1.2, .3], blade: [.4, .9, .3], head: [.12, 0, 0] })], [3.42, p(VICTORY, { rh: [-.62, .92, .1], blade: [-.85, -.42, .15], head: [.1, .1, 0] }), 'snap'], [d, VICTORY]]), { pos: [.55, 0, 1], yaw: Math.PI + .25 }); c.wind(5 * ss(t, 1.8, 2.6), 3, b > .1 ? -22 * Math.exp(-(b - .1) * 1.5) + 2 * ss(t, 2, 3) : -2); c.led(2);
      c.face({ blink: kf(t, [[0, 1], [2.5, 1], [2.75, 0]]), relaxed: .2 * ss(t, 3, 4) });
      if (b < .06) c.E.set({ pos: plus([0, 7, 21], jolt(t, 0, .2, 0)), scale: 2.9, power: 2.5 * (1 - t), roll: .1, l: [2.1, .2, 2], r: [-2.1, .2, 2], lc: .1, rc: .1, fade: t * .6 }, t);
      c.cam(plus(kf(t, [[0, [-.3, .5, -2.6]], [2.4, [-.3, .5, -2.9]], [3.5, [-.3, 1.15, -1.7]], [d, [-.25, 1.2, -1.4]]]), jolt(t, T, .16, 2.2)), kf(t, [[0, [.1, 1.45, 5]], [2.4, [.1, 1.7, 5]], [3.5, [.2, 1.38, 5]], [d, [.2, 1.42, 5]]]), kf(t, [[0, 48], [d, 44]]), .03);
      c.fxp({ flash: b > .08 ? .9 * Math.exp(-(b - .08) * 9) : 0, izA: 8, izB: 60, impact: b >= -.05 && b < .03 ? 1 : b >= .03 && b < .08 ? 2 : 0, blur: b > 0 ? .10 * Math.exp(-b * 2.5) : 0, by: .62, focus: 3.6, aperture: b > 1.5 ? .006 * c01(b - 1.5) : 0 });
    },
  },
  quiet: {
    enter(c) { c.light([-.45, .5, 1], [0, 1.4, 6.4], 2.2, '#ffe6da', 3.05, 1.2); },
    at(c, t, d) {
      const k = E.io(c01(t / d)), dn = kf(t, [[.6, 0], [1.5, 1]]);
      const hold = p(STAND, { lh: [.215, 1.375, .035], rh: [-.215, 1.375, .035], le: [1, -1.6, .1], re: [-1, -1.6, .1], lb: [-.25, .1, -1], blade: [.25, .1, -1], rg: .28, lg: .28 }), down = p(hold, { lh: [.17, 1.22, .12], rh: [-.17, 1.22, .12], le: [1, -1, 0], re: [-1, -1, 0] });
      c.hero(breathe(kp(t, [[0, p(hold, { head: [.12, 0, 0] })], [.6, p(hold, { head: [.12, 0, 0] })], [1.5, p(down, { head: [.05, .05, 0] })], [2.3, p(STAND, { head: [-.02, .1, .02] })], [3.0, p(STAND, { head: [0, -.32, .10] })], [d, p(STAND, { head: [0, -.34, .13] })]]), t), { pos: [0, 0, 6.4], yaw: .15 }); c.wind(4.5, .8, -2.5); c.phones(dn); c.led(1.6);
      c.face({ blink: Math.max(kf(t, [[0, 1], [1.7, 1], [1.9, 0]]), blinkAt(t, 2.75), kf(t, [[3.9, 0], [4.1, .0]])), relaxed: ss(t, 2.8, 3.3) * .55, happy: ss(t, 3.7, 4.0) * .55, ih: t > 3.0 && t < 4.0 ? .25 * Math.abs(Math.sin(t * 12)) : 0 });
      c.cam(mix([-.62, 1.38, 7.85], [-.50, 1.41, 7.55], k), mix([.10, 1.42, 6.4], [.12, 1.475, 6.4], k), lerp(29, 26, k), .02);
      c.fxp({ focus: 1.35, aperture: .019, flash: Math.max(0, .5 - t * 1.5) }); c.ov.sub('Same time tomorrow?', t, 2.95, d - .1);
    },
  },
  title: {
    enter(c) { c.light([-.42, .55, 1], [0, 0, 0], 16); },
    at(c, t, d) {
      const k = E.io(c01(t / d)); c.hero(breathe(p(STAND, { sword: 0 }), t), { pos: [2.4, 0, 9.2], yaw: .2 }); c.phones(1); c.wind(5, 1, -5); c.face({});
      c.cam(mix([.9, 1.0, 3.6], [.2, 1.9, 1.6], k), mix([0, 3.1, 14], [0, 3.7, 14], k), 48); c.fxp({ focus: 7, aperture: .004, fade: c01((t - d + .7) * 1.6), vig: .6 });
      const o = c.ov, a = outE((t - .35) * 1.6) * c01((d - t) * 2.5); if (a > 0) { o.mark(); const y = 420, x = 150 - (1 - a) * 200; o.text('MUTE', x, y, 236, { font: o.DELA, a }); o.quad('#e6ff2e', x + 6, y + 34, 700 * a, 16, 0, a); o.text('CITY', x, y + 262, 236, { font: o.DELA, a, col: '#27e6ff' }); o.text('消音都市', x + 6, y + 352, 56, { font: o.DELA, a, col: '#ffb3d4' }); o.text('An original short', x + 262, y + 350, 48, { a, weight: 500 }); }
    },
  },
};
