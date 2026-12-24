// The Hush: a porcelain mask that swallows sound, with a halo of dead equaliser bars and two claws.
import * as THREE from 'three';
import { toon, outline } from './toon.js';
import { NOISE, rng } from './world.js';

const BLACK = '#1d1430', BONE = '#f3ecff', RED = '#ff2350';
const hot = (k = 3) => { const m = new THREE.MeshBasicMaterial({ color: RED, fog: false }); m.color.multiplyScalar(k); return m; };

function maskGeometry() {
  const g = new THREE.SphereGeometry(1, 72, 54), p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) {
    let x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const chin = THREE.MathUtils.smoothstep(-y, -.05, 1), brow = THREE.MathUtils.smoothstep(y, .1, .5), y0 = y;
    // heater-shield silhouette: flared cheekbones, long chin, notched crown
    x *= (.96 + .16 * Math.exp(-((y0 - .12) ** 2) * 22)) * (1 - .90 * chin ** 1.1) * (1 - .34 * THREE.MathUtils.smoothstep(y0, .35, 1)); y = y * 1.5 - .95 * chin ** 1.6 + .28 * THREE.MathUtils.smoothstep(y0, .4, 1) * Math.min(1, Math.abs(x) * 3);
    z = z > 0 ? z * .55 * (1 - .25 * chin) + .10 * Math.exp(-x * x * 26) * (1 - brow) : z * .25;
    if (z > 0) { const ex = Math.abs(x) - .4, ey = y - .16 - Math.abs(x) * .35; z -= .15 * Math.exp(-(ex * ex * 11 + ey * ey * 32)); }
    p.setXYZ(i, x, y, z); uv.setXY(i, x * .45 + .5, y * .3 + .52);
  }
  g.computeVertexNormals(); return g;
}
const maskTex = glow => {
  const c = Object.assign(document.createElement('canvas'), { width: 1024, height: 1024 }), x = c.getContext('2d'), R = rng(11);
  x.fillStyle = glow ? '#000' : BONE; x.fillRect(0, 0, 1024, 1024);
  const line = (pts, w, col) => { x.strokeStyle = col; x.lineWidth = w; x.lineJoin = 'round'; x.beginPath(); pts.forEach(([a, b], i) => i ? x.lineTo(a, b) : x.moveTo(a, b)); x.stroke(); };
  for (const s of [-1, 1]) {
    const X = v => 512 + s * v, eye = [[70, 486], [140, 430], [318, 300], [300, 408], [196, 482], [100, 512]].map(([a, b]) => [X(a), b]);
    x.fillStyle = glow ? '#fff' : '#120a1c'; x.beginPath(); eye.forEach(([a, b], i) => i ? x.lineTo(a, b) : x.moveTo(a, b)); x.fill();
    if (!glow) { x.fillStyle = '#ff2350'; x.beginPath(); [[120, 520], [172, 505], [150, 730], [138, 760]].forEach(([a, b], i) => i ? x.lineTo(X(a), b) : x.moveTo(X(a), b)); x.fill(); x.beginPath(); [[196, 500], [222, 488], [204, 620]].forEach(([a, b], i) => i ? x.lineTo(X(a), b) : x.moveTo(X(a), b)); x.fill(); }
  }
  for (let k = 0; k < 9; k++) { let a = 300 + R() * 424, b = 60 + R() * 200, pts = [[a, b]]; for (let i = 0; i < 9; i++) pts.push([a += (R() - .5) * 90, b += 14 + R() * 34]); line(pts, glow ? 4 : 7, glow ? '#b03' : '#4a3a66'); }
  // sewn mouth
  line([[424, 790], [512, 806], [600, 790]], glow ? 6 : 12, glow ? '#f35' : '#120a1c');
  for (let i = -5; i <= 5; i++) line([[512 + i * 16 - 7, 778 + 8 - Math.abs(i) * 2], [512 + i * 16 + 7, 838 - Math.abs(i) * 2]], glow ? 3 : 8, glow ? '#f35' : '#120a1c');
  if (!glow) { x.fillStyle = '#120a1c'; x.beginPath(); x.moveTo(512, 120); x.lineTo(552, 230); x.lineTo(512, 380); x.lineTo(472, 230); x.fill(); x.fillStyle = '#ff2350'; x.beginPath(); x.moveTo(512, 170); x.lineTo(530, 230); x.lineTo(512, 310); x.lineTo(494, 230); x.fill(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
};

function horn(len, bend, r) {
  const curve = new THREE.CatmullRomCurve3([[0, 0, 0], [.35 * bend, len * .35, -.1], [.45 * bend, len * .7, -.05], [.1 * bend, len, .25]].map(a => new THREE.Vector3(...a)));
  const g = new THREE.TubeGeometry(curve, 28, r, 9, false), p = g.attributes.position, c = new THREE.Vector3(), v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) { const u = Math.floor(i / 10) / 28; curve.getPointAt(u, c); v.fromBufferAttribute(p, i).sub(c).multiplyScalar(Math.max(.02, (1 - u) ** .8 * (1 + .13 * Math.sin(u * 60)))).add(c); p.setXYZ(i, v.x, v.y, v.z); }
  g.computeVertexNormals(); return g;
}

export function makeEnemy(U) {
  const g = new THREE.Group(), head = new THREE.Group(), dark = toon(BLACK), bone = toon(BONE), glow = hot(3);
  g.add(head);
  const add = (geo, mat, parent, ink = .02) => { const m = new THREE.Mesh(geo, mat); m.castShadow = true; m.frustumCulled = false; if (ink) m.add(outline(geo, ink)); parent.add(m); return m; };
  const maskMat = toon('#ffffff', { map: maskTex(false), emissive: RED, emissiveMap: maskTex(true) });
  add(maskGeometry(), maskMat, head, .022);
  for (const s of [-1, 1]) for (const [l, x, y, rz, r] of [[1.7, .55, 1.0, -.45, .17], [1.05, .85, .55, -1.0, .12], [.7, .9, .1, -1.5, .09]]) { const h = add(horn(l, s, r), dark, head, .018); h.position.set(s * x, y, -.1); h.rotation.z = s * rz; }
  const bars = new THREE.InstancedMesh(new THREE.BoxGeometry(.055, 1, .05), glow, 72); bars.frustumCulled = false; head.add(bars);
  const halo = [[2.05, .035], [2.75, .02]].map(([r, w]) => { const m = add(new THREE.TorusGeometry(r, w, 6, 90, Math.PI * 1.72), dark, head, .012); m.position.z = -.35; return m; });

  // cloak: torn cone, displaced and discarded in the shader
  const cloakMat = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { uT: U.uT, uFade: { value: 0 } },
    vertexShader: `uniform float uT;varying vec2 v;varying vec3 n;${NOISE}void main(){v=uv;vec3 p=position;float k=1.-uv.y;float a=uv.x*6.2832;
      float w=vn(vec2(cos(a)*3.+uT*.5,sin(a)*3.+k*3.-uT*1.4))-.5;p.xz*=1.+w*k*1.1;p.x+=sin(uT*1.3+k*4.)*k*.5;p.z-=k*k*1.6;n=normalize(vec3(cos(a),.3+w,sin(a)));gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,
    fragmentShader: `varying vec2 v;varying vec3 n;uniform float uT,uFade;${NOISE}void main(){float k=1.-v.y;float s=vn(vec2(v.x*46.,k*2.2-uT*.35));float t=vn(vec2(v.x*22.,k*3.-uT*.6));float e=1.0-k-.80*s*k-.22*t;
      if(e<uFade)discard;vec3 c=mix(vec3(.012,.006,.030),vec3(.055,.024,.115),step(.62,vn(vec2(v.x*38.,k*1.2-uT*.2))));c+=vec3(.16,.02,.16)*step(.55,n.x*.7+n.y*.4-k*.4)*.5;c=mix(c,vec3(2.6,.12,.4),smoothstep(.05,.0,e-uFade));gl_FragColor=vec4(c,1.);}` });
  const cloak = new THREE.Mesh(new THREE.CylinderGeometry(.5, 2.1, 5.2, 96, 40, true), cloakMat); cloak.position.set(0, -3.3, -.75); cloak.frustumCulled = false; g.add(cloak);
  const collar = add(new THREE.TorusGeometry(.75, .22, 10, 40), dark, g); collar.position.set(0, -1.15, -.6); collar.rotation.x = Math.PI / 2.3;

  function claw(s) {
    const h = new THREE.Group(), joints = []; g.add(h);
    add(new THREE.DodecahedronGeometry(.5, 0).scale(1.05, .42, 1), dark, h); add(new THREE.DodecahedronGeometry(.42, 0).scale(1, .3, .9), bone, h).position.y = .12;
    const core = add(new THREE.OctahedronGeometry(.16), glow, h, 0); core.position.y = .27;
    for (let f = 0; f < 5; f++) {
      const th = f === 4, base = new THREE.Group(); base.position.set(th ? -s * .42 : (f - 1.5) * .28, 0, th ? 0 : .42 - Math.abs(f - 1.5) * .08); base.rotation.y = th ? -s * 1.05 : (f - 1.5) * .13; h.add(base);
      let par = base; const L = th ? [.42, .5] : [.52, .42, .72 + (f === 1 || f === 2 ? .14 : 0)];
      L.forEach((l, i) => {
        const j = new THREE.Group(); par.add(j); joints.push([j, i, th]);
        const last = i === L.length - 1, geo = last ? new THREE.ConeGeometry(.1, l, 6) : new THREE.CylinderGeometry(.075, .1, l, 7); geo.rotateX(Math.PI / 2); geo.translate(0, 0, l / 2);
        add(geo, last ? bone : dark, j, .014); if (!last) add(new THREE.SphereGeometry(.085, 8, 6), glow, j, 0).position.z = l;
        const n = new THREE.Group(); n.position.z = l; j.add(n); par = n;
      });
    }
    return { g: h, curl(k) { for (const [j, i, th] of joints) j.rotation.x = th ? k * .5 : (i === 0 ? -.25 : .1) + k * (i === 0 ? .55 : .85); } };
  }
  const L = claw(1), Rr = claw(-1), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), Z = new THREE.Vector3(0, 0, 1), v = new THREE.Vector3(), sc = new THREE.Vector3(1, 1, 1);
  const base = { pos: [0, 0, 0], yaw: Math.PI, pitch: 0, roll: 0, scale: 3.2, l: [2.6, -1.2, 1.2], lr: [.3, 0, 0], lc: .2, r: [-2.6, -1.2, 1.2], rr: [.3, 0, 0], rc: .2, power: 1, fade: 0, spin: 1 };
  g.visible = false;
  return {
    group: g, head,
    set(o, t) {
      const e = { ...base, ...o }; g.visible = true;
      g.position.set(e.pos[0], e.pos[1] + Math.sin(t * 1.1) * .12 * e.scale / 3, e.pos[2]); g.rotation.set(0, e.yaw, 0); g.scale.setScalar(e.scale); head.rotation.set(e.pitch, Math.sin(t * .7) * .05, e.roll + Math.sin(t * .9) * .03);
      L.g.position.set(...e.l); L.g.rotation.set(...e.lr); L.curl(e.lc + Math.sin(t * 2.1) * .05); Rr.g.position.set(...e.r); Rr.g.rotation.set(...e.rr); Rr.curl(e.rc + Math.sin(t * 1.8 + 1) * .05);
      glow.color.set(RED).multiplyScalar(.4 + 1.7 * e.power); maskMat.emissiveIntensity = 2.6 * e.power; cloakMat.uniforms.uFade.value = e.fade;
      halo.forEach((m, i) => { m.rotation.z = t * (i ? -.35 : .22) * e.spin; });
      for (let i = 0; i < 72; i++) { const a = i / 72 * Math.PI * 2 + t * .1, h = .10 + .42 * e.power * Math.abs(Math.sin(i * 1.7 + Math.floor(t * 12) * 1.3) * Math.sin(i * .37 + t * 2)); q.setFromAxisAngle(Z, a - Math.PI / 2); m4.compose(v.set(Math.cos(a) * (2.2 + h / 2), Math.sin(a) * (2.2 + h / 2), -.38), q, sc.set(1, h, 1)); bars.setMatrixAt(i, m4); }
      bars.instanceMatrix.needsUpdate = true;
    },
  };
}
