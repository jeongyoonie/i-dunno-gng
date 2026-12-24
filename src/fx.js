// Effects are pure functions of age, so any frame can be rendered on its own.
import * as THREE from 'three';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { toon, outline } from './toon.js';
import { NOISE, rng } from './world.js';

const add3 = { transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false };
const hdr = (c, k) => new THREE.Color(c).multiplyScalar(k);

// lumpy sphere: the folds catch ink lines, which is what makes drawn smoke read as smoke
const puffGeo = (() => { const g = mergeVertices(new THREE.IcosahedronGeometry(1, 12).deleteAttribute('normal').deleteAttribute('uv')), p = g.attributes.position, v = new THREE.Vector3(), R = rng(5), c = Array.from({ length: 26 }, () => new THREE.Vector3(R() - .5, R() - .5, R() - .5).normalize()); for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const d = Math.max(...c.map(k => k.dot(v))); v.multiplyScalar(.78 + .36 * Math.sqrt(Math.max(0, (d - .72) / .28))); p.setXYZ(i, v.x, v.y, v.z); } g.computeVertexNormals(); return g; })();

export class FX {
  constructor(scene) { this.g = new THREE.Group(); scene.add(this.g); this.live = []; }
  clear() { for (const f of this.live) { this.g.remove(f.o); if (f.o.geometry !== puffGeo) f.o.geometry?.dispose(); f.o.material?.dispose?.(); } this.live = []; }
  // fn(age) runs while 0 <= age <= life
  put(o, t0, life, fn) { o.frustumCulled = false; o.visible = false; this.g.add(o); this.live.push({ o, t0, life, fn }); return o; }
  update(t, cam) { this.cam = cam; for (const f of this.live) { const a = t - f.t0; f.o.visible = a >= 0 && a <= f.life; if (f.o.visible) f.fn(a); } }

  slash({ t, pos, rot = [0, 0, 0], r = 1.5, span = 3.6, width = .5, life = .34, color = '#27e6ff', power = 3, squash = 1 }) {
    const n = 64, P = [], uv = [], idx = [];
    for (let i = 0; i <= n; i++) { const u = i / n, a = (u - .5) * span, w = width * Math.sin(Math.PI * Math.min(1, u * .96 + .02)) ** .6; for (const [k, v] of [[r - w, 0], [r, 1]]) { P.push(Math.cos(a) * k, Math.sin(a) * k * squash, 0); uv.push(u, v); } if (i < n) { const b = i * 2; idx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2); } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx);
    const m = new THREE.ShaderMaterial({ ...add3, uniforms: { p: { value: 0 }, c: { value: hdr(color, power) }, s: { value: t * 7 } }, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: `varying vec2 v;uniform float p,s;uniform vec3 c;${NOISE}void main(){float h=1.-pow(1.-min(p*2.1,1.),3.),tl=smoothstep(.22,1.,p)*1.05;float body=smoothstep(tl-.02,tl+.30,v.x)*smoothstep(h+.01,h-.03,v.x);
        float n=vn(vec2(v.x*7.+s,v.y*11.));float streak=smoothstep(.25,.75,n+v.y*.55-p*.5);float edge=smoothstep(.80,.97,v.y);float core=smoothstep(.55,1.,v.y);
        vec3 k=c*(.35*streak+.9*core)+vec3(4.)*edge*(1.-p*.8);gl_FragColor=vec4(k*body*(1.-p*p),1.);}` });
    const o = new THREE.Mesh(g, m); o.position.set(...pos); o.rotation.set(...rot, 'YXZ');
    return this.put(o, t, life, a => { m.uniforms.p.value = a / life; o.scale.setScalar(1 + a / life * .12); });
  }
  sparks({ t, pos, dir = [0, 1, 0], n = 60, speed = 9, spread = 1, life = .7, color = '#aef6ff', power = 4, grav = 12, size = .016, stretch = .022, seed = 1 }) {
    const R = rng(seed * 97 + n), o = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ color: hdr(color, power), fog: false }), n), D = new THREE.Vector3(...dir).normalize();
    const ps = Array.from({ length: n }, () => ({ v: D.clone().multiplyScalar(.5 + R()).add(new THREE.Vector3(R() - .5, R() - .5, R() - .5).multiplyScalar(2 * spread)).multiplyScalar(speed * (.3 + R())), l: life * (.4 + .6 * R()), s: size * (.5 + R()) }));
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), v = new THREE.Vector3(), s = new THREE.Vector3(), Y = new THREE.Vector3(0, 1, 0);
    return this.put(o, t, life, a => { ps.forEach((k, i) => { const dr = (1 - Math.exp(-a * 2.4)) / 2.4, e = Math.max(0, 1 - a / k.l); p.copy(k.v).multiplyScalar(dr); p.y -= grav * a * a * .5; p.x += pos[0]; p.y += pos[1]; p.z += pos[2]; v.copy(k.v).multiplyScalar(Math.exp(-a * 2.4)); v.y -= grav * a; const L = v.length(); q.setFromUnitVectors(Y, v.divideScalar(L || 1)); m.compose(p, q, s.set(k.s * e, k.s * e + L * stretch * e, k.s * e)); o.setMatrixAt(i, m); }); o.instanceMatrix.needsUpdate = true; });
  }
  // rounded, inked anime smoke
  puffs({ t, pos, n = 16, r = 1.6, size = .5, life = 1, color = '#d9cdf2', rise = .5, dir = [0, 0, 0], seed = 1, flat = 1 }) {
    const R = rng(seed * 31 + n), geo = puffGeo, g = new THREE.Group(), mat = toon(color), a = new THREE.InstancedMesh(geo, mat, n), ink = outline(geo, .05, '#3b2f5c'), b = new THREE.InstancedMesh(geo, ink.material, n); a.frustumCulled = b.frustumCulled = false; g.add(a, b);
    const ps = Array.from({ length: n }, (_, i) => { const an = i / n * 6.283 + R(), k = .4 + .6 * R(); return { x: Math.cos(an) * k, z: Math.sin(an) * k, y: R(), s: .45 + .75 * R(), d: R() * .15 }; }), m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3();
    return this.put(g, t, life, ag => { ps.forEach((k, i) => { const u = Math.min(1, Math.max(0, (ag - k.d) / (life - .15))), o = 1 - (1 - u) ** 3, sz = size * k.s * Math.sin(Math.PI * Math.min(1, u ** .45)) ; p.set(pos[0] + k.x * r * o + dir[0] * o, pos[1] + k.y * rise * o * (2 - flat) + dir[1] * o + sz * .3, pos[2] + k.z * r * o + dir[2] * o); m.compose(p, q, s.setScalar(Math.max(1e-4, sz))); a.setMatrixAt(i, m); b.setMatrixAt(i, m); }); a.instanceMatrix.needsUpdate = b.instanceMatrix.needsUpdate = true; });
  }
  ring({ t, pos, rot = [-Math.PI / 2, 0, 0], r = 5, life = .6, color = '#27e6ff', power = 3, thick = .12 }) {
    const m = new THREE.ShaderMaterial({ ...add3, uniforms: { p: { value: 0 }, c: { value: hdr(color, power) }, k: { value: thick } }, vertexShader: 'varying vec2 v;void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: `varying vec2 v;uniform float p,k;uniform vec3 c;${NOISE}void main(){float l=length(v),h=1.-pow(1.-p,3.);float w=k*(1.-p)+.004;float n=vn(vec2(atan(v.y,v.x)*9.,p*4.));float a=smoothstep(h-w*(1.+n*2.),h-.004,l)*smoothstep(h,h-.006,l);gl_FragColor=vec4(c*a*(1.-p),1.);}` });
    const o = new THREE.Mesh(new THREE.PlaneGeometry(r * 2, r * 2), m); o.position.set(...pos); o.rotation.set(...rot);
    return this.put(o, t, life, a => { m.uniforms.p.value = a / life; });
  }
  debris({ t, pos, n = 26, speed = 7, spread = 1, dir = [0, 1, 0], life = 1.4, color = '#8d86b4', size = .22, grav = 11, seed = 1, tick = 0 }) {
    const R = rng(seed * 53 + n), geo = new THREE.DodecahedronGeometry(1, 0), g = new THREE.Group(), a = new THREE.InstancedMesh(geo, toon(color), n), b = new THREE.InstancedMesh(geo, outline(geo, .06).material, n); a.castShadow = true; a.frustumCulled = b.frustumCulled = false; g.add(a, b);
    const ps = Array.from({ length: n }, () => ({ v: new THREE.Vector3(...dir).add(new THREE.Vector3((R() - .5) * 2, (R() - .3) * 1.4, (R() - .5) * 2).multiplyScalar(spread)).multiplyScalar(speed * (.3 + R())), s: size * (.25 + R() ** 2), sh: new THREE.Vector3(.6 + R(), .5 + R() * .6, .6 + R()), ax: new THREE.Vector3(R() - .5, R() - .5, R() - .5).normalize(), w: 4 + R() * 9 })), m = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), s = new THREE.Vector3();
    return this.put(g, t, life, ag => { ps.forEach((k, i) => { p.copy(k.v).multiplyScalar(ag); p.y -= grav * ag * ag / 2; p.x += pos[0]; p.y = Math.max(tick, p.y + pos[1]); p.z += pos[2]; q.setFromAxisAngle(k.ax, k.w * ag); m.compose(p, q, s.copy(k.sh).multiplyScalar(k.s * Math.min(1, (life - ag) * 5))); a.setMatrixAt(i, m); b.setMatrixAt(i, m); }); a.instanceMatrix.needsUpdate = b.instanceMatrix.needsUpdate = true; });
  }
  // camera-facing glow
  flare({ t, pos, size = 2, life = .3, color = '#27e6ff', power = 3, star = 1, fn }) {
    const m = new THREE.ShaderMaterial({ ...add3, uniforms: { p: { value: 0 }, c: { value: hdr(color, power) }, s: { value: star } }, vertexShader: 'varying vec2 v;void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec2 v;uniform float p,s;uniform vec3 c;void main(){float l=length(v);float g=pow(max(0.,1.-l),3.);float x=max(0.,1.-abs(v.x))*exp(-abs(v.y)*42.)+max(0.,1.-abs(v.y))*exp(-abs(v.x)*60.)*.6;gl_FragColor=vec4((c*g+(c+1.)*x*s*(1.-l*.6))*(1.-p),1.);}' });
    const o = new THREE.Mesh(new THREE.PlaneGeometry(size, size), m); o.position.set(...pos);
    return this.put(o, t, life, a => { const u = a / life; m.uniforms.p.value = u * u; o.scale.setScalar(.5 + .7 * (1 - (1 - u) ** 4)); if (this.cam) o.quaternion.copy(this.cam.quaternion); fn?.(o, a, m); });
  }
  bolts({ t, from, to, n = 3, life = .4, color = '#9ff4ff', power = 4, amp = .3, w = .012, seed = 1 }) {
    const seg = 12, g = new THREE.Group(), mat = new THREE.MeshBasicMaterial({ color: hdr(color, power), side: THREE.DoubleSide, fog: false }), ms = Array.from({ length: n }, () => { const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array((seg + 1) * 6), 3)); const ix = []; for (let i = 0; i < seg; i++) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); geo.setIndex(ix); const m = new THREE.Mesh(geo, mat); m.frustumCulled = false; g.add(m); return m; });
    const A = new THREE.Vector3(), B = new THREE.Vector3();
    return this.put(g, t, life, a => { const R = rng(seed * 7919 + Math.floor(a * 14) * 13); const f = typeof from === 'function' ? from(a) : from, to_ = typeof to === 'function' ? to(a) : to; A.set(...f); B.set(...to_); for (const m of ms) { const p = m.geometry.attributes.position; const on = R() > .3; for (let i = 0; i <= seg; i++) { const u = i / seg, e = Math.sin(u * Math.PI) * amp, x = A.x + (B.x - A.x) * u + (R() - .5) * 2 * e, y = A.y + (B.y - A.y) * u + (R() - .5) * 2 * e, z = A.z + (B.z - A.z) * u + (R() - .5) * 2 * e, k = on ? w * Math.sin(Math.PI * (u * .9 + .05)) : 0; p.setXYZ(i * 2, x - k, y - k, z); p.setXYZ(i * 2 + 1, x + k, y + k, z); } p.needsUpdate = true; } });
  }
  // a hair-thin cut hanging in the air
  cut({ t, pos, rot = [0, 0, 0], len = 60, w = .35, life = .8, color = '#c9fbff', power = 6 }) {
    const s = new THREE.Shape([[-len / 2, 0], [0, w / 2], [len / 2, 0], [0, -w / 2]].map(a => new THREE.Vector2(...a))), o = new THREE.Mesh(new THREE.ShapeGeometry(s), new THREE.MeshBasicMaterial({ color: hdr(color, power), side: THREE.DoubleSide, fog: false, depthTest: false })); o.position.set(...pos); o.rotation.set(...rot, 'YXZ'); o.renderOrder = 9;
    return this.put(o, t, life, a => { const u = a / life; o.scale.set(Math.min(1, u * 9), (1 - u) ** 2 + .02, 1); });
  }
}
