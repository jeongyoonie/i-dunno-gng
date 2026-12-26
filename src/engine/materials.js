import * as THREE from 'three';
import { has, json, image } from './pack.js';
import { U, NOISE } from './render.js';

const meta = {}, decals = {}, sets = {}, cache = {};
const hash = s => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);

async function tex(path, srgb, repeat = true) {
  const t = new THREE.Texture(await image(path));
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 8;
  t.needsUpdate = true;
  return t;
}

export async function loadMaterials(names, decalNames, progress) {
  Object.assign(meta, json('tex/meta.json'));
  Object.assign(decals, json('decal/meta.json'));
  let n = 0;
  const all = [...names.map(async k => {
    const s = sets[k] = { map: await tex(`tex/${k}.webp`, true), nrm: await tex(`tex/${k}_n.webp`), rgh: await tex(`tex/${k}_r.webp`) };
    const size = meta[k]?.size ?? [1, 1];
    s.size = size;
    for (const t of [s.map, s.nrm, s.rgh]) t.repeat.set(1 / size[0], 1 / size[1]);
  }), ...decalNames.map(async k => { decals[k].tex = await tex(`decal/${k}.webp`, true, false); })];
  await Promise.all(all.map(p => p.then(() => progress(++n / all.length))));
}

const OTHER = { wall: 'other_cable', skin: 'other_skin', floor: 'other_floor', ceil: 'other_ceiling' };

/** A world material by texture name. other: 'wall' | 'skin' | 'floor' | 'ceil' makes it peel when U.shift rises. */
export function mat(name, { other, color, rough = 1, side, alpha } = {}) {
  const key = [name, other, color, rough, side, alpha].join();
  if (cache[key]) return cache[key];
  const s = sets[name];
  if (!s) return cache[key] = plain(name);
  const m = new THREE.MeshStandardMaterial({
    map: s.map, normalMap: s.nrm, roughnessMap: s.rgh, roughness: rough, metalness: meta[name]?.metal ?? 0, vertexColors: true, color: color ?? 0xffffff,
    side: side ?? THREE.FrontSide,
  });
  if (name === 'chainlink') Object.assign(m, { alphaTest: 0.5, side: THREE.DoubleSide });
  if (name === 'wired_glass' || alpha) Object.assign(m, { transparent: true, side: THREE.DoubleSide, depthWrite: false });
  if (other && sets[OTHER[other]]) peel(m, s, sets[OTHER[other]]);
  else if (!m.transparent) shine(m, /lino|carpet|terrazzo|wood|fabric|plastic|ceiling|wallpaper|woodchip/.test(name));
  return cache[key] = m;
}

// What faces up and is smooth says so in alpha, which nothing solid needs: the grade pass puts the room's reflection there. U.wet: rain, standing in puddles.
const SHINE = [['#include <common>', `#include <common>\n${NOISE}varying vec3 vWP;uniform float uWet;float wetA;`],
  ['#include <normal_fragment_maps>', `#include <normal_fragment_maps>
    float upw=smoothstep(.75,.98,inverseTransformDirection(nonPerturbedNormal,viewMatrix).y);
    float pud=uWet*upw*smoothstep(.44,.6,vn(vec3(vWP.xz*.45,3.))*.65+vn(vec3(vWP.xz*1.6,7.))*.35);
    diffuseColor.rgb*=1.-.55*max(pud,uWet*upw*.6);roughnessFactor=mix(roughnessFactor*(1.-.35*uWet*upw),.06,pud);
    normal=normalize(mix(normal,nonPerturbedNormal,pud*.85));
    wetA=upw*max(pud,smoothstep(.62,.2,roughnessFactor)*.75);`],
  ['#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.directSpecular=min(reflectedLight.directSpecular,vec3(.7));'],      // a lamp in a shiny wall, not a hole burnt in the picture
  ['#include <opaque_fragment>', '#include <opaque_fragment>\ngl_FragColor.a=1.-wetA;']];
function shine(m, dry) {      // dry: only found indoors
  m.customProgramCacheKey = () => 'shine';
  m.onBeforeCompile = s => {
    s.uniforms.uWet = dry ? { value: 0 } : U.wet;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvWP=(modelMatrix*vec4(transformed,1.)).xyz;');
    for (const [a, b] of SHINE) s.fragmentShader = s.fragmentShader.replace(a, b);
  };
  return m;
}

// The wall tears outward from U.shiftAt. Paper lifts and darkens just ahead of the front.
function peel(m, a, b) {
  m.customProgramCacheKey = () => 'peel';
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, { uShift: U.shift, uShiftAt: U.shiftAt, uT: U.time, oMap: { value: b.map }, oNrm: { value: b.nrm }, oUv: { value: new THREE.Vector2(a.size[0] / b.size[0], a.size[1] / b.size[1]) } });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvWP=(modelMatrix*vec4(transformed,1.)).xyz;');
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>\n${NOISE}varying vec3 vWP;uniform float uShift,uT;uniform vec3 uShiftAt;uniform sampler2D oMap,oNrm;uniform vec2 oUv;float pw,pk;`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        pk=uShift*46.-distance(vWP,uShiftAt)-(vn(vWP*1.7)*.6+vn(vWP*5.)*.3+vn(vWP*14.)*.1)*6.;
        pw=smoothstep(0.,.12,pk);
        diffuseColor.rgb=mix(diffuseColor.rgb*(1.-.75*smoothstep(-.8,0.,pk)*step(.001,uShift)),texture2D(oMap,vMapUv*oUv).rgb,pw);`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.22+.3*vn(vWP*4.),pw);')
      .replace('#include <normal_fragment_maps>', `vec3 mapN=mix(texture2D(normalMap,vNormalMapUv).xyz,texture2D(oNrm,vMapUv*oUv).xyz,pw)*2.-1.;
        mapN.xy*=normalScale*(1.+pw*.6);mapN.xy+=(1.-smoothstep(0.,.5,abs(pk+.1)))*(vec2(vn(vWP*9.),vn(vWP*9.+5.))-.5)*3.*step(.001,uShift);normal=normalize(tbn*mapN);`);
  };
}

/** flat_/gloss_/metal_/emit_RRGGBB, and a stand-in for any texture that is missing. */
function plain(name) {
  const [, kind, hex] = /^(flat|gloss|metal|emit)_([0-9a-f]{6})$/i.exec(name) ?? [];
  if (!kind) {
    console.warn('no material', name);
    return new THREE.MeshStandardMaterial({ color: new THREE.Color().setHSL(hash(name) % 360 / 360, 0.12, 0.3), roughness: 0.8, vertexColors: true });
  }
  const color = parseInt(hex, 16);
  if (kind === 'emit') return new THREE.MeshStandardMaterial({ color: 0x222222, emissive: color, emissiveIntensity: 0, roughness: 0.6, vertexColors: true });
  return shine(new THREE.MeshStandardMaterial({ color, roughness: { flat: 0.75, gloss: 0.22, metal: 0.42 }[kind], metalness: kind === 'metal' ? 0.85 : 0, vertexColors: true, userData: { name } }));
}

// Hi-vis tape sends light back where it came from, and the phone is where you are: so it glows at any distance.
export function reflective(m) {
  m.customProgramCacheKey = () => 'retro';
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, { flPos: U.flPos, flDir: U.flDir, flCos: U.flCos, flOn: U.flOn });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvWP=(modelMatrix*vec4(transformed,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;uniform vec3 flPos,flDir;uniform float flCos,flOn;')
      .replace('#include <emissivemap_fragment>', `vec3 rd=vWP-flPos;float rl=length(rd);
        totalEmissiveRadiance+=vec3(.82,.88,.95)*smoothstep(flCos-.06,flCos+.1,dot(rd/rl,flDir))*step(.05,flOn)*(.15+.85*flOn)*3.4/(1.+rl*rl*.012)*(.55+.45*abs(dot(normalize(vNormal),normalize(vViewPosition))));`);
  };
  return m;
}

// First-person hands sit in a sliver of the depth range, so they never poke through a wall.
export function inHand(m) {
  m.customProgramCacheKey = () => 'hand';
  m.onBeforeCompile = s => {
    s.uniforms.flOn = U.flOn;
    s.vertexShader = s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\ngl_Position.z=(gl_Position.z+gl_Position.w)*.04-gl_Position.w;');
    // Your own light is on the far side of the phone: none of it falls on that hand, and it does not blind you off the other. What comes back from the room lights the edges.
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float flOn;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance+=diffuseColor.rgb*flOn*.14*(1.-normal.z);')
      .replace('#include <lights_fragment_begin>', THREE.ShaderChunk.lights_fragment_begin.replace('getSpotLightInfo( spotLight, geometryPosition, directLight );', `$&
        #if UNROLLED_LOOP_INDEX == 0
          directLight.color=min(directLight.color,vec3(1.6))*smoothstep(.18,.34,distance(spotLight.position,geometryPosition));
        #endif`));
  };
  return m;
}

const quad = new THREE.PlaneGeometry(1, 1);

/** A decal quad, 1:1 in metres. */
export function decal(name, w, h) {
  const d = decals[name];
  if (!d?.tex) { console.warn('no decal', name); return new THREE.Mesh(quad, new THREE.MeshBasicMaterial({ visible: false })); }
  const wet = /puddle|blood|footprints|knuckle|oil/.test(name), glow = name === 'exit_sign';
  const m = cache['d:' + name] ??= new THREE.MeshStandardMaterial({
    map: d.tex, transparent: true, depthWrite: false, roughness: name === 'puddle' ? 0.03 : wet ? 0.18 : 0.85, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
    ...(glow && { emissive: 0xffffff, emissiveMap: d.tex, emissiveIntensity: 0.35 }),
    ...(wet && { blending: THREE.CustomBlending, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor }),        // it makes the floor shine (see shine)
  });
  const o = new THREE.Mesh(quad, m);
  o.scale.set(w ?? d.size?.[0] ?? 1, h ?? d.size?.[1] ?? 1, 1);
  o.receiveShadow = true;
  o.renderOrder = 1;
  return o;
}

/** Text painted on something: flat numbers, floor signs, a name on a locker. */
export function sign(text, { w = 0.3, h = 0.15, fg = '#e8e4d8', bg = null, font = '600 100px Barlow', px = 400, rough = 0.6, align = 'center', emissive = 0 } = {}) {
  const c = document.createElement('canvas'), x = c.getContext('2d');
  c.width = px; c.height = Math.round(px * h / w);
  if (bg) { x.fillStyle = bg; x.fillRect(0, 0, c.width, c.height); }
  const lines = text.split('\n'), lh = c.height / (lines.length + 0.5);
  let size = lh * 0.92;
  x.font = font.replace(/\d+px/, size + 'px');
  const widest = Math.max(...lines.map(l => x.measureText(l).width));
  if (widest > c.width * 0.9) x.font = font.replace(/\d+px/, (size *= c.width * 0.9 / widest) + 'px');
  x.fillStyle = fg; x.textAlign = align; x.textBaseline = 'middle';
  lines.forEach((l, i) => x.fillText(l, align === 'center' ? c.width / 2 : c.width * 0.06, lh * (i + 0.78)));
  // wear: nibble the paint so it does not look typed
  x.globalCompositeOperation = bg ? 'source-atop' : 'destination-out';
  for (let i = 0; i < 90; i++) {
    const a = hash(text + i), r = 1 + a % 7;
    x.fillStyle = bg ? `rgba(20,16,10,${0.05 + a % 9 / 60})` : `rgba(0,0,0,${0.2 + a % 6 / 10})`;
    x.fillRect(a % c.width, (a >> 9) % c.height, r * 3, r);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  const o = new THREE.Mesh(quad, new THREE.MeshStandardMaterial({
    map: t, transparent: !bg, depthWrite: !!bg, roughness: rough, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3,
    ...(emissive && { emissive: 0xffffff, emissiveMap: t, emissiveIntensity: emissive }),
  }));
  o.scale.set(w, h, 1);
  o.renderOrder = 2;
  return o;
}
