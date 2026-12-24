import * as THREE from 'three';
import { loadHero } from './hero.js';
import { makeWorld, NOISE } from './world.js';
import { makeEnemy } from './enemy.js';
import { FX } from './fx.js';
import { makePost } from './post.js';
import { makeOverlay } from './overlay.js';
import { SHOTS } from './shots.js';

const GLYPHS = 'MUTECITYHALCYONWARD響VSPR電気街NOVA夜市音スタジオBEATカラオケ第七区レコード・ノイズSTATICVESPERヴェスパーTHEHUSH無音の王PERFECTEVADE見切り消音都市0123456789';

export async function createFilm({ canvas, width, height, onProgress }) {
  const tl = await (await fetch(new URL('./timeline.json', import.meta.url))).json(), { fps } = tl;
  await Promise.all([document.fonts.load('40px "Dela Gothic One"', GLYPHS), ...['500 40px', '600 40px', '700 40px'].map(f => document.fonts.load(f + ' "Barlow Condensed"'))]);
  let acc = 0; const list = tl.shots.map(([id, beats]) => { const s = { id, start: acc, frames: beats * tl.beat }; acc += s.frames; return s; });

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', preserveDrawingBuffer: true });
  renderer.setPixelRatio(1); renderer.setSize(width, height, false); renderer.shadowMap.enabled = true;
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(40, width / height, .1, 2000);
  const W = makeWorld(scene), hero = await loadHero(new URL('../assets/hero.vrm', import.meta.url).href, onProgress), enemy = makeEnemy(W.U), fx = new FX(scene);
  scene.add(hero.group, hero.clothGroup, enemy.group);
  const ov = makeOverlay(width, height), post = makePost(renderer, width, height, ov.canvas);

  // splash-card backdrop: flat graphic shapes behind the character
  const card = new THREE.Mesh(new THREE.PlaneGeometry(26, 14.6), new THREE.ShaderMaterial({ depthWrite: false, fog: false, uniforms: { t: { value: 0 }, tx: { value: null } }, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: `varying vec2 v;uniform float t;uniform sampler2D tx;${NOISE}void main(){vec2 p=(v-.5)*vec2(16.,9.);float in_=1.-pow(1.-min(t*2.6,1.),4.);vec3 lime=vec3(.78,1.0,.03),cy=vec3(.02,.72,1.0),ink=vec3(.006,.007,.016),pk=vec3(1.0,.05,.32);
      float s=p.x*.94+p.y*.34;vec3 c=lime;
      vec2 q=mat2(.8,.6,-.6,.8)*p*4.2;float dotr=length(fract(q)-.5);c=mix(c,lime*.62,step(dotr,.50*smoothstep(-5.,7.,-p.y-p.x*.35)));
      float band=step(s,mix(9.,4.6,in_))*step(mix(9.,.5,in_),s);c=mix(c,cy,band);float str=step(.5,fract((p.x-p.y)*1.1-t*.7));c=mix(c,cy*.55,band*str*step(3.4,s));
      c=mix(c,ink,step(mix(10.,4.85,in_),s));c=mix(c,pk,step(mix(10.,4.62,in_),s)*step(s,mix(10.,4.85,in_)));
      vec2 u=vec2(fract(v.x*2.4-t*.04+.1),v.y*6.2-3.62);float txt=texture2D(tx,u).r*step(0.,u.y)*step(u.y,1.);c=mix(c,mix(ink,lime,step(4.85,s)),txt);
      gl_FragColor=vec4(c*.92,1.);}` }));
  { const c = Object.assign(document.createElement('canvas'), { width: 2048, height: 512 }), g = c.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, 2048, 512); g.fillStyle = '#fff'; g.font = '400px "Dela Gothic One"'; g.textBaseline = 'middle'; g.fillText('VESPER', 20, 280, 1960); const x = new THREE.CanvasTexture(c); x.wrapS = THREE.RepeatWrapping; x.minFilter = THREE.LinearFilter; x.generateMipmaps = false; card.material.uniforms.tx.value = x; }
  card.position.set(0, 1.1, -4.5); card.visible = false; scene.add(card);

  const wind = new THREE.Vector3(), up = new THREE.Vector3(), tmp = new THREE.Vector3(), iris = hero.mats.filter(m => m.name.startsWith('EyeIris') && !m.isOutline), led = hero.phones.userData.led, led0 = led.color.clone(), edge = hero.sword.userData.edge, edge0 = edge.color.clone();
  let cur = null, subcut = -1, post_ = {}, snap = false;
  const ctx = {
    W, E: enemy, fx, ov, light: W.light,
    hero(P, { pos = [0, 0, 0], yaw = 0, pitch = 0, roll = 0, pivot = 0 }) {
      const g = hero.group; g.rotation.set(pitch, yaw, roll, 'YXZ'); g.position.set(...pos);
      if (pivot) g.position.add(tmp.set(0, pivot, 0)).sub(tmp.set(0, pivot, 0).applyQuaternion(g.quaternion));
      hero.pose(P);
    },
    face: hero.face, phones: hero.phonesAt, wind: (x, y, z) => wind.set(x, y, z),
    led: k => led.color.copy(led0).multiplyScalar(k), eye: k => iris.forEach(m => { m.emissiveIntensity = k; }),
    blade(len, k) { hero.sword.scale.set(1 + (len - 1) * .5, 1, len); edge.color.copy(edge0).multiplyScalar(k); },
    tip: k => hero.sword.localToWorld(new THREE.Vector3(0, 0, k)).toArray(),
    card: t => { card.material.uniforms.t.value = t; },
    sub(i) { if (i !== subcut) { subcut = i; snap = true; } },
    cam(p, l, fov, roll = 0) { cam.position.set(...p); cam.fov = fov; cam.near = .1; cam.up.copy(up.set(Math.sin(roll), Math.cos(roll), 0)); cam.lookAt(...l); cam.updateProjectionMatrix(); cam.updateMatrixWorld(); },
    fxp(o) { post_ = o; },
  };
  const settle = (t) => { hero.resetPhysics(); for (let i = 0; i < 26; i++) hero.update(1 / 24, wind, t - 1.1 + i / 24); };

  function enter(i) {
    cur = i; subcut = -1; const S = SHOTS[list[i].id]; fx.clear(); enemy.group.visible = false;
    W.U.uMute.value = S.mute || 0; W.U.uRift.value = S.rift || 0; W.group.visible = !S.card; card.visible = !!S.card; scene.background = null;
    ctx.led(1); ctx.eye(.55); ctx.blade(1, 1); hero.phonesAt(0); hero.look(0, 0); S.enter(ctx); snap = true;
  }
  function draw(frame, dt, show = true) {
    let i = list.findIndex(s => frame < s.start + s.frames); if (i < 0) i = list.length - 1;
    if (i !== cur) enter(i);
    const s = list[i], S = SHOTS[s.id], t = (frame - s.start) / fps;
    ov.begin(); enemy.group.visible = false; S.at(ctx, t, s.frames / fps);
    if (snap) { settle(t); snap = false; }
    hero.update(dt, wind, t); W.update(s.start / fps * .3 + t); fx.update(t, cam);
    post.set({ seed: Math.floor(frame / 2) % 97, ...post_ }); post.U.flashCol.value.set(post_.flashCol || '#ffffff');
    if (!show) return;
    if (ov.dirty()) post.overlay.needsUpdate = true;
    post.render(scene, cam);
  }
  return {
    fps, list, total: acc, renderer, draw,
    reset() { cur = null; },
    // Physics needs its history: start any single frame from the top of its shot.
    seek(frame) { const s = list.find(x => frame < x.start + x.frames); cur = null; for (let f = Math.max(s.start, frame - 14); f <= frame; f++) draw(f, 1 / fps, f === frame); },
  };
}
