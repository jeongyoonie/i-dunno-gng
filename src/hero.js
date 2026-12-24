// Vesper: pixiv's sample avatar, repainted in canvas, given gear, an IK rig, cloth and a sword.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { toon, outline } from './toon.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const CYAN = '#27e6ff', LIME = '#e6ff2e', INK = '#14151d';

// ---------------------------------------------------------------- textures
function repaint(mats, key, draw) {
  const list = mats.filter(m => m.name.startsWith(key));
  const img = list[0].map.image;
  const c = Object.assign(document.createElement('canvas'), { width: img.width, height: img.height });
  const g = c.getContext('2d');
  g.drawImage(img, 0, 0);
  draw(g, img.width, img.height);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; t.anisotropy = 8;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  for (const m of list) { m.map = t; if (m.shadeMultiplyTexture) m.shadeMultiplyTexture = t; }
}
// Remaps luminance through a gradient so the hand-painted shading in the source texture survives.
function duotone(g, w, h, lo, hi, min = 0, max = 255) {
  const d = g.getImageData(0, 0, w, h), p = d.data;
  const a = new THREE.Color(lo).convertLinearToSRGB(), b = new THREE.Color(hi).convertLinearToSRGB();
  for (let i = 0; i < p.length; i += 4) {
    const l = Math.min(1, Math.max(0, ((p[i] * .4 + p[i + 1] * .4 + p[i + 2] * .2) - min) / (max - min)));
    p[i] = 255 * (a.r + (b.r - a.r) * l); p[i + 1] = 255 * (a.g + (b.g - a.g) * l); p[i + 2] = 255 * (a.b + (b.b - a.b) * l);
  }
  g.putImageData(d, 0, 0);
}
function fill(g, col, pts, mode = 'source-over') {
  g.globalCompositeOperation = mode; g.fillStyle = col; g.beginPath();
  pts.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.fill(); g.globalCompositeOperation = 'source-over';
}
const box = (g, col, x, y, w, h, mode) => fill(g, col, [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], mode);

function paint(mats) {
  repaint(mats, 'Hair_00', (g, w, h) => {
    duotone(g, w, h, '#8f9ccf', '#ffffff', 60, 118);
    const tip = g.createLinearGradient(0, h * .5, 0, h);
    tip.addColorStop(0, '#ffffff00'); tip.addColorStop(.55, '#6be9ff'); tip.addColorStop(1, '#12a5e8');
    g.globalCompositeOperation = 'multiply'; g.fillStyle = tip; g.fillRect(0, 0, w, h);
  });
  repaint(mats, 'HairBack_00', (g, w, h) => duotone(g, w, h, '#6f7dba', '#cdd8f6', 60, 90));
  repaint(mats, 'FaceBrow_00', (g, w, h) => duotone(g, w, h, '#56608f', '#8f9ccf', 0, 90));
  repaint(mats, 'FaceEyeline_00', (g, w, h) => {
    // lids carry skin tones, which are much brighter than the lashes, so only darks are remapped
    const d = g.getImageData(0, 0, w, h), p = d.data;
    for (let i = 0; i < p.length; i += 4) if (p[i] < 170) { const l = p[i] / 170; p[i] = 22 + 70 * l; p[i + 1] = 20 + 60 * l; p[i + 2] = 44 + 110 * l; }
    g.putImageData(d, 0, 0);
  });
  repaint(mats, 'EyeIris_00', (g, w, h) => {
    const d = g.getImageData(0, 0, w, h), p = d.data;
    for (let i = 0; i < p.length; i += 4) {
      const l = p[i] / 255, y = (i / 4 / w | 0) / h;             // dark indigo top -> electric cyan -> lime at the base
      const k = THREE.MathUtils.smoothstep(y, .55, .74);
      p[i] = 255 * Math.min(1, l * (.12 + 1.0 * k) + l ** 4 * .5);
      p[i + 1] = 255 * Math.min(1, l * (1.0 + .45 * k) + .02);
      p[i + 2] = 255 * Math.min(1, l * (1.75 - .7 * k) + .10);
    }
    g.putImageData(d, 0, 0);
  });
  repaint(mats, 'Tops_01', (g, w, h) => {
    const X = w / 500, Y = h / 500;                             // authored on a 500x500 sheet
    g.save(); g.scale(X, Y);
    for (const o of [0, 251]) {                                  // front, then back
      box(g, INK, 0, o + 30, 500, 98, 'multiply');               // black yoke and sleeves
      box(g, '#dfe4f2', 100, o + 128, 300, 90, 'multiply');
      fill(g, CYAN, [[100, o + 126], [400, o + 126], [400, o + 130], [100, o + 130]]);
      fill(g, LIME, [[290, o + 130], [400, o + 130], [400, o + 215], [330, o + 215]], 'multiply');
      for (let i = 0; i < 5; i++) fill(g, INK, [[352 + i * 9, o + 130], [356 + i * 9, o + 130], [386 + i * 9, o + 215], [382 + i * 9, o + 215]]);
      box(g, LIME, 0, o + 90, 32, 4); box(g, LIME, 468, o + 90, 32, 4);
      box(g, INK, 100, o + 194, 300, 20);
      box(g, CYAN, 100, o + 191, 300, 1.6);
      for (const [a, b] of [[60, 1], [440, -1]]) fill(g, '#ffffff', [[a - 8 * b, o + 54], [a + 60 * b, o + 48], [a + 60 * b, o + 51], [a - 8 * b, o + 57]]);
    }
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.save(); g.scale(1, X / Y); const s = Y / X;                 // keep glyphs square on a non-square texture
    g.fillStyle = '#ffffff'; g.font = '34px "Dela Gothic One"'; g.fillText('MUTE', 250, 98 * s);
    g.fillStyle = INK; g.font = '44px "Dela Gothic One"'; g.fillText('02', 205, 158 * s);
    g.fillStyle = '#ffffff'; g.font = '30px "Dela Gothic One"'; g.fillText('響', 250, 345 * s);
    g.fillStyle = INK; g.font = '46px "Dela Gothic One"'; g.fillText('VSPR', 235, 412 * s);
    g.restore(); g.restore();
  });
  repaint(mats, 'Bottoms_01', (g, w) => {
    const s = w / 500; g.save(); g.scale(s, s);
    box(g, '#2a2d3d', 0, 0, 500, 170, 'lighter');
    box(g, LIME, 0, 150, 500, 3); box(g, '#0c0d13', 0, 26, 500, 14);
    for (let x = 0; x < 500; x += 14) box(g, '#8a92b0', x, 31, 5, 4);
    g.restore();
  });
  repaint(mats, 'Shoes_01', (g, w) => {
    const s = w / 500; g.save(); g.scale(s, s);
    fill(g, LIME, [[110, 296], [390, 296], [390, 350], [110, 350]], 'multiply');
    fill(g, CYAN, [[20, 205], [40, 195], [235, 480], [200, 495]], 'multiply'); fill(g, CYAN, [[480, 205], [460, 195], [265, 480], [300, 495]], 'multiply');
    g.restore();
  });
  repaint(mats, 'Body_00', (g, w) => {
    const s = w / 500; g.save(); g.scale(s, s);
    const suit = '#23252f';
    for (const x of [0, 380]) {
      box(g, suit, x, 78, 120, 170, 'multiply');                 // fitted sleeves
      box(g, suit, x, 256, 120, 244, 'multiply');                // full-length tech tights
      box(g, CYAN, x, 300, 120, 2); box(g, '#ffffff', x, 304, 120, 1);
      box(g, LIME, x, 396, 120, 3);
      box(g, CYAN, x + 58, 306, 2, 194); box(g, CYAN, x + 58, 110, 2, 130);
      box(g, LIME, x, 224, 120, 3);
      for (let i = 0; i < 4; i++) box(g, '#11121a', x, 408 + i * 9, 120, 4);
    }
    box(g, suit, 120, 0, 260, 330, 'multiply');
    g.restore();
  });
}

// ---------------------------------------------------------------- shader tweaks
function restyle(vrm) {
  const all = new Set();
  vrm.scene.traverse(o => {
    if (!o.isMesh) return;
    o.frustumCulled = false; o.castShadow = o.receiveShadow = true;
    for (const m of [o.material].flat()) all.add(m);
  });
  const mats = [...all].filter(m => m.isMToonMaterial);
  paint(mats);
  for (const m of mats) {
    const n = m.name, skin = /SKIN|Mouth/.test(n), hair = /HAIR/.test(n), eye = /EYE|Eyeline|Brow/.test(n), face = n.startsWith('Face');
    m.shadeColorFactor.set(skin ? '#eeb0b6' : hair ? '#8f96dd' : eye ? '#c9c4f0' : '#6a6cb4');
    m.shadingToonyFactor = .94; if (skin && !m.isOutline) m.color.set('#fbeee8'); m.shadingShiftFactor = face ? .22 : hair ? -.02 : -.08;
    if (eye) { m.shadingShiftFactor = 1; }
    if (n.startsWith('EyeIris') && !m.isOutline) { m.emissive.set('#ffffff'); m.emissiveMap = m.map; m.emissiveIntensity = .55; }
    if (!eye) { m.parametricRimColorFactor.set('#6f7cff'); m.parametricRimFresnelPowerFactor = 5; m.parametricRimLiftFactor = .02; }
    if (m.isOutline) { m.outlineWidthFactor = hair ? .0011 : .0014; m.outlineColorFactor.set(skin ? '#8a3a4a' : hair ? '#3a4486' : '#090a14'); m.outlineLightingMixFactor = .25; }
    // Saturated terminator: the thin warm band between light and shadow that sells anime skin.
    m.fragmentShader = m.fragmentShader.replace(/vec3 col = lightColor \* BRDF_Lambert\([^;]*;/, `$&
      col += lightColor * BRDF_Lambert( material.diffuseColor ) * ${skin ? 'vec3(.22,.0,-.02)' : 'vec3(.10,.03,.16)'} * smoothstep(0.,.5,shading) * smoothstep(1.,.5,shading);`);
    if (hair) m.fragmentShader = m.fragmentShader.replace('// -- MToon: lighting', `{
        // angel ring: view-space band that slides over the crown as the camera moves
        float b = normal.y * .9 + .12 * sin(uv.x * 90.) * .25;
        diffuseColor.rgb += vec3(.55,.75,.95) * smoothstep(.05,.0,abs(b-.52)) * step(uv.y,.45);
      }
      // -- MToon: lighting`);
    m.needsUpdate = true;
  }
  return mats;
}

// ---------------------------------------------------------------- props
function extrude(pts, depth, bevel = .004) {
  const s = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)));
  const g = new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 1 });
  g.translate(0, 0, -depth / 2);
  return g;
}
const glow = (c, i = 3) => { const m = new THREE.MeshBasicMaterial({ color: c }); m.color.multiplyScalar(i); m.fog = false; return m; };

// Local frame: +Z runs from grip to tip, X is blade width.
function makeSword() {
  const g = new THREE.Group(), blade = new THREE.Group(); g.add(blade);
  const add = (geo, mat, parent = blade) => { const m = new THREE.Mesh(geo, mat); m.rotation.x = Math.PI / 2; m.castShadow = true; parent.add(m); if (mat.isMeshToonMaterial) m.add(outline(geo, .004)); return m; };
  add(extrude([[-.045, .2], [.03, .2], [.036, .9], [.02, 1.22], [-.02, 1.42], [-.05, 1.05], [-.056, .5]], .012, .003), toon('#2a2e42'));
  const edge = glow(CYAN, 3.2);
  add(extrude([[-.056, .24], [-.046, .24], [-.054, .52], [-.046, 1.05], [-.018, 1.43], [-.066, 1.06], [-.072, .5]], .007, 0), edge);
  for (let i = 0; i < 4; i++) add(extrude([[-.02, .34 + i * .15], [.018, .37 + i * .15], [.018, .42 + i * .15], [-.02, .39 + i * .15]], .024, 0), edge);
  add(extrude([[-.09, .15], [-.03, .12], [.05, .12], [.1, .19], [.05, .175], [.034, .22], [-.05, .22], [-.055, .18]], .034), toon('#eef1fb'), g);
  add(extrude([[-.016, -.17], [.016, -.17], [.016, .13], [-.016, .13]], .026), toon('#1b1d29'), g);
  for (let i = 0; i < 6; i++) add(extrude([[-.019, -.14 + i * .045], [.019, -.125 + i * .045], [.019, -.115 + i * .045], [-.019, -.13 + i * .045]], .03, 0), toon(LIME), g);
  add(extrude([[-.024, -.21], [.024, -.21], [.018, -.17], [-.018, -.17]], .036), toon('#eef1fb'), g);
  g.userData = { blade, edge };
  return g;
}

function makeHeadphones() {
  const g = new THREE.Group(), white = toon('#f2f4ff'), dark = toon('#1b1d29'), led = glow(CYAN, 2.4);
  const add = (geo, mat, p, r = [0, 0, 0], o = .003) => { const m = new THREE.Mesh(geo, mat); m.position.set(...p); m.rotation.set(...r); g.add(m); m.castShadow = true; if (o && mat.isMeshToonMaterial) m.add(outline(geo, o)); return m; };
  add(new THREE.TorusGeometry(.118, .0095, 8, 40, Math.PI), white, [0, .005, 0]);
  add(new THREE.TorusGeometry(.107, .008, 8, 40, Math.PI), dark, [0, .005, 0], [0, 0, 0], 0);
  for (const s of [-1, 1]) {
    const cyl = (r, h, m, x) => add(new THREE.CylinderGeometry(r, r * .94, h, 28), m, [s * x, -.005, 0], [0, 0, -s * Math.PI / 2]);
    cyl(.041, .024, dark, .1); cyl(.044, .02, white, .118);
    add(new THREE.TorusGeometry(.031, .0045, 8, 32), led, [s * .131, -.005, 0], [0, Math.PI / 2, 0]);
    add(new THREE.CylinderGeometry(.013, .013, .006, 20), led, [s * .13, -.005, 0], [0, 0, Math.PI / 2]);
    // swept antenna fins
    const fin = extrude([[-.012, 0], [.02, 0], [.012, .05], [-.05, .125], [-.022, .05]], .007, .002);
    add(fin, white, [s * .122, .032, -.004], [0, Math.PI / 2 * 1, s * -.22]);
    add(extrude([[-.004, .022], [.006, .022], [.002, .05], [-.034, .098], [-.012, .048]], .015, 0), led, [s * .122, .032, -.004], [0, Math.PI / 2, s * -.22]);
  }
  g.userData.led = led;
  return g;
}

// A strip of cloth: a Verlet chain with a fixed width, pinned to a bone.
class Ribbon {
  constructor(anchor, offset, { len = 1, seg = 12, w0 = .05, w1 = .1, color = INK, trim = CYAN, drift = V(0, 0, -1), side = V(1, 0, 0) }) {
    Object.assign(this, { anchor, offset, seg, step: len / seg, w0, w1, drift, side });
    this.p = Array.from({ length: seg + 1 }, () => V()); this.q = this.p.map(p => p.clone());
    const geo = this.geo = new THREE.BufferGeometry(), n = (seg + 1) * 2;
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    const uv = [], idx = [];
    for (let i = 0; i <= seg; i++) { uv.push(0, i / seg, 1, i / seg); if (i < seg) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); } }
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); geo.setIndex(idx);
    const c = Object.assign(document.createElement('canvas'), { width: 64, height: 256 }), g = c.getContext('2d');
    g.fillStyle = color; g.fillRect(0, 0, 64, 256); g.fillStyle = trim; g.fillRect(3, 0, 4, 256); g.fillRect(57, 0, 4, 256);
    for (let i = 0; i < 3; i++) g.fillRect(3, 6 + i * 12, 58, 5);
    const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace;
    const mat = toon('#ffffff', { map, side: THREE.DoubleSide, emissive: '#ffffff', emissiveMap: map, emissiveIntensity: .12 });
    this.mesh = new THREE.Mesh(geo, mat); this.mesh.frustumCulled = false; this.mesh.castShadow = true;
  }
  reset() { const a = this.anchor.localToWorld(this.offset.clone()), d = this.dir(); this.p.forEach((p, i) => { p.copy(a).addScaledVector(d, i * this.step); this.q[i].copy(p); }); }
  dir() { return this.drift.clone().applyQuaternion(this.anchor.getWorldQuaternion(new THREE.Quaternion())).normalize(); }
  update(dt, wind, t) {
    const a = this.anchor.localToWorld(this.offset.clone()), d = V(), tmp = V();
    for (let i = 1; i <= this.seg; i++) {
      const p = this.p[i], q = this.q[i], k = i / this.seg;
      tmp.copy(p).sub(q).multiplyScalar(.93); q.copy(p); p.add(tmp);
      const gust = 1 + .5 * Math.sin(t * 5.1 + i * .55 + this.offset.x * 40);
      p.x += (wind.x * gust + Math.sin(t * 7 + i * .8 + this.offset.x * 30) * wind.length() * .25) * dt * dt;
      p.y += (wind.y - 5 + Math.sin(t * 8.3 - i * .9 + this.offset.x * 50) * wind.length() * .45 * k) * dt * dt;
      p.z += wind.z * gust * dt * dt;
    }
    for (let it = 0; it < 6; it++) {
      this.p[0].copy(a);
      this.p[1].lerp(tmp.copy(a).addScaledVector(this.dir(), this.step), .35);
      for (let i = 1; i <= this.seg; i++) {
        d.copy(this.p[i]).sub(this.p[i - 1]); const l = d.length() || 1e-6;
        d.multiplyScalar((l - this.step) / l); this.p[i].addScaledVector(d, i === 1 ? -1 : -.5); if (i > 1) this.p[i - 1].addScaledVector(d, .5);
        if (this.p[i].y < .03) this.p[i].y = .03;
      }
    }
    const pos = this.geo.attributes.position, s = this.side.clone().applyQuaternion(this.anchor.getWorldQuaternion(new THREE.Quaternion()));
    for (let i = 0; i <= this.seg; i++) {
      const w = THREE.MathUtils.lerp(this.w0, this.w1, i / this.seg) / 2, p = this.p[i];
      pos.setXYZ(i * 2, p.x - s.x * w, p.y - s.y * w, p.z - s.z * w); pos.setXYZ(i * 2 + 1, p.x + s.x * w, p.y + s.y * w, p.z + s.z * w);
    }
    pos.needsUpdate = true; this.geo.computeVertexNormals();
  }
}

// ---------------------------------------------------------------- IK
const basis = (x, n) => { const X = x.clone().normalize(), N = n.clone().addScaledVector(X, -n.dot(X)).normalize(); return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, N, V().crossVectors(X, N))); };
const inv = q => q.clone().invert();

export async function loadHero(url, onProgress) {
  const loader = new GLTFLoader(); loader.register(p => new VRMLoaderPlugin(p));
  const vrm = (await loader.loadAsync(url, onProgress)).userData.vrm;
  VRMUtils.combineSkeletons(vrm.scene);
  const mats = restyle(vrm), H = vrm.humanoid;
  const B = n => H.getNormalizedBoneNode(n);
  const group = new THREE.Group(); group.add(vrm.scene);
  const sword = makeSword(); group.add(sword);
  const phones = makeHeadphones(); B('head').add(phones);
  const lift = V(0, .075, .012);
  const collar = new THREE.Mesh(new THREE.TorusGeometry(.066, .02, 12, 48), toon(INK)); collar.rotation.x = Math.PI / 2 - .18; collar.scale.set(1.05, 1.0, 1.5); collar.position.set(0, .012, .004); B('neck').add(collar);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(.075, .0045, 6, 40), glow(CYAN, 2)); ring.rotation.copy(collar.rotation); ring.position.set(0, .024, .004); B('neck').add(ring);

  const cloth = [
    new Ribbon(B('neck'), V(-.045, .01, -.06), { len: 1.15, seg: 16, w0: .06, w1: .13, trim: CYAN, drift: V(-.25, .1, -1) }),
    new Ribbon(B('neck'), V(.045, .01, -.06), { len: .95, seg: 14, w0: .06, w1: .12, color: LIME, trim: INK, drift: V(.3, .05, -1) }),
    ...[-.12, 0, .12].map((x, i) => new Ribbon(B('hips'), V(x, .02, -.12 + Math.abs(x) * .35), { len: i === 1 ? .62 : .72, seg: 9, w0: .13, w1: .19, color: i === 1 ? '#e9edf9' : INK, trim: i === 1 ? INK : LIME, drift: V(x * 2.4, -1, -.55) })),
  ];

  // rest measurements in rig space
  group.updateMatrixWorld(true);
  const rest = {}; for (const n of ['hips', 'head', 'leftFoot', 'leftHand']) rest[n] = B(n).getWorldPosition(V());
  const seg = (a, b) => B(a).getWorldPosition(V()).distanceTo(B(b).getWorldPosition(V()));
  const LEN = { arm: [seg('leftUpperArm', 'leftLowerArm'), seg('leftLowerArm', 'leftHand')], leg: [seg('leftUpperLeg', 'leftLowerLeg'), seg('leftLowerLeg', 'leftFoot')] };

  const root = new THREE.Quaternion(), rootInv = new THREE.Matrix4();
  const wq = n => inv(root).multiply(B(n).getWorldQuaternion(new THREE.Quaternion()));
  const wp = n => B(n).getWorldPosition(V()).applyMatrix4(rootInv);
  const setW = (n, q) => { const b = B(n); b.quaternion.copy(inv(root).multiply(b.parent.getWorldQuaternion(new THREE.Quaternion())).invert().multiply(q)); b.updateMatrixWorld(true); };

  // Two-bone solve in rig space; returns lower-segment direction.
  function limb(side, kind, target, pole) {
    const arm = kind === 'arm', U = side + (arm ? 'UpperArm' : 'UpperLeg'), L = side + (arm ? 'LowerArm' : 'LowerLeg');
    const [a, b] = LEN[kind], S = wp(U), d = target.clone().sub(S), D = Math.min(a + b - .002, Math.max(.08, d.length())); d.normalize();
    const e = pole.clone().addScaledVector(d, -pole.dot(d)).normalize(), cos = (a * a + D * D - b * b) / (2 * a * D), sin = Math.sqrt(Math.max(0, 1 - cos * cos));
    const u = d.clone().multiplyScalar(cos).addScaledVector(e, sin), l = d.clone().multiplyScalar(D).addScaledVector(u, -a).normalize(), n = V().crossVectors(e, d);
    const d0 = arm ? V(side === 'left' ? 1 : -1, 0, 0) : V(0, -1, 0), n0 = V().crossVectors(d0, arm ? V(0, 0, 1) : V(0, 0, -1)), r = inv(basis(d0, n0));
    setW(U, basis(u, n).multiply(r)); setW(L, basis(l, n).multiply(r));
    return l;
  }
  const grips = { left: {}, right: {} };
  function fingers(side, k) {
    const s = side === 'left' ? -1 : 1;
    ['Index', 'Middle', 'Ring', 'Little'].forEach((f, i) => { const c = k * (1 + i * .06) + .08 + i * .04; B(side + f + 'Proximal').rotation.z = s * c * 1.25; B(side + f + 'Intermediate').rotation.z = s * c * 1.55; B(side + f + 'Distal').rotation.z = s * c * .9; });
    B(side + 'ThumbMetacarpal').rotation.y = -s * k * .35; B(side + 'ThumbProximal').rotation.y = -s * k * .55; B(side + 'ThumbDistal').rotation.y = -s * k * .7;
  }

  const e = new THREE.Euler();
  /* Pose fields, all in rig space (metres, facing +Z, character-left is +X):
     hips[3], hrot/spine/chest/neck/head[3 euler], rh/lh hand targets, re/le elbow poles, blade dir, two (0/1 both hands),
     lb: left hand thumb direction, rf/lf foot targets, rk/lk knee poles, rfr/lfr foot euler, rg/lg finger curl */
  function pose(P) {
    H.resetNormalizedPose();
    group.updateMatrixWorld(true); group.getWorldQuaternion(root); rootInv.copy(group.matrixWorld).invert();
    B('hips').position.set(...P.hips); B('hips').rotation.set(...P.hrot);
    const rot = (n, r, k = 1) => B(n).rotation.set(r[0] * k, r[1] * k, r[2] * k);
    rot('spine', P.spine); rot('chest', P.chest, .5); rot('upperChest', P.chest, .5); rot('neck', P.head, .4); rot('head', P.head, .6);
    rot('rightShoulder', P.rs); rot('leftShoulder', P.ls);
    B('hips').updateMatrixWorld(true);
    for (const [s, k] of [['right', 'r'], ['left', 'l']]) { limb(s, 'leg', V(...P[k + 'f']), V(...P[k + 'k'])); setW(s + 'Foot', new THREE.Quaternion().setFromEuler(e.set(...P[k + 'fr'], 'YXZ'))); B(s + 'Toes').rotation.x = -(P[k + 'toe'] || 0); }
    const bl = V(...P.blade).normalize(), rl = limb('right', 'arm', V(...P.rh), V(...P.re));
    const handQ = (side, l, thumb) => { const d0 = V(side === 'left' ? 1 : -1, 0, 0); setW(side + 'Hand', basis(thumb, l).multiply(inv(basis(V(0, 0, 1), d0)))); };
    handQ('right', rl, bl);
    const grip = wp('rightHand').add(V(-.075, -.032, .01).applyQuaternion(wq('rightHand')));
    if (P.two > .01) {
      const t2 = grip.clone().addScaledVector(bl, -.12), q = basis(bl, t2.clone().sub(wp('leftUpperArm'))).multiply(inv(basis(V(0, 0, 1), V(1, 0, 0))));
      const tl = t2.sub(V(.075, -.032, .01).applyQuaternion(q)), T = V(...P.lh).lerp(tl, P.two), l = limb('left', 'arm', T, V(...P.le));
      handQ('left', l, V(...P.lb).lerp(bl, P.two).normalize());
    } else handQ('left', limb('left', 'arm', V(...P.lh), V(...P.le)), V(...P.lb));
    fingers('right', P.rg); fingers('left', Math.max(P.lg, P.two));
    sword.position.copy(grip); sword.quaternion.copy(wq('rightHand'));
    sword.visible = P.sword > .01; sword.userData.blade.scale.set(1, 1, Math.max(.001, P.sword));
  }

  const joints = [...vrm.springBoneManager.joints].map(j => ({ s: j.settings, g: j.settings.gravityPower, st: j.settings.stiffness, d: j.settings.dragForce }));
  const windNow = V();
  return {
    vrm, group, sword, phones, mats, pose, rest, B,
    cloth, clothGroup: new THREE.Group().add(...cloth.map(c => c.mesh)),
    face(x) { const m = vrm.expressionManager; for (const n of ['blink', 'happy', 'angry', 'sad', 'relaxed', 'surprised', 'aa', 'ih', 'ou', 'ee', 'oh', 'lookUp', 'lookDown', 'lookLeft', 'lookRight']) m.setValue(n, x[n] || 0); },
    look(yaw, pitch) { vrm.lookAt.yaw = yaw; vrm.lookAt.pitch = pitch; },
    phonesAt(k) { phones.position.copy(lift).lerp(V(0, -.105, .045), k); phones.rotation.x = -k * 1.35; phones.scale.setScalar(1 + k * .02); },
    resetPhysics() { group.updateMatrixWorld(true); vrm.springBoneManager.reset(); cloth.forEach(c => c.reset()); },
    update(dt, wind, t) {
      windNow.copy(wind).multiplyScalar(.055 * (1 + .35 * Math.sin(t * 3.7) + .2 * Math.sin(t * 9.1))).add(V(0, -.05, 0));
      const p = windNow.length();
      for (const j of joints) { j.s.gravityPower = p; j.s.gravityDir.copy(windNow).normalize(); j.s.dragForce = .35; j.s.stiffness = j.st * .8; }
      vrm.update(dt); group.updateMatrixWorld(true);
      for (const c of cloth) c.update(dt, wind, t);
    },
  };
}
