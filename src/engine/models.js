import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { has, bytes } from './pack.js';
import { mat, reflective, inHand } from './materials.js';

const loader = new GLTFLoader();
// <img> instead of fetch() for embedded textures: a page's security policy may refuse fetch on blob: URLs.
loader.register(p => { p.textureLoader = new THREE.TextureLoader(); return { name: 'img' }; });
const parse = path => loader.parseAsync(bytes(path).buffer, '');

const props = {}, chars = {};

export async function loadProps() {
  for (const f of ['props_home', 'props_city']) {
    if (!has(`${f}.glb`)) { console.warn('no', f); continue; }
    const g = await parse(`${f}.glb`);
    for (const n of [...g.scene.children]) {
      n.traverse(m => {
        if (!m.isMesh) return;
        const { name } = m.material, [, kind, hex] = /^(flat|gloss|metal)_([0-9a-f]{6})$/i.exec(name) ?? [];
        m.material = mat(kind ? kind + '_ffffff' : name);
        if (kind) paint(m, hex);
        // lamps and screens are switched one by one, so each prop instance needs its own
        m.userData.own = name.startsWith('emit_');
        m.receiveShadow = true; m.castShadow = !m.material.transparent;      // not glass
      });
      n.traverse(join);
      props[n.name] = n;
    }
  }
}

// Plain colours go into the vertices, so that everything plain is one material, and one draw.
function paint(m, hex) {
  const { position, normal, uv, color } = m.geometry.attributes, k = new THREE.Color('#' + hex), a = new Float32Array(position.count * 3);
  for (let i = 0; i < position.count; i++) { a[i * 3] = k.r * (color?.getX(i) ?? 1); a[i * 3 + 1] = k.g * (color?.getY(i) ?? 1); a[i * 3 + 2] = k.b * (color?.getZ(i) ?? 1); }
  const g = new THREE.BufferGeometry().setIndex(m.geometry.index);
  for (const [name, x] of Object.entries({ position, normal, uv: uv ?? new THREE.BufferAttribute(new Float32Array(position.count * 2), 2), color: new THREE.BufferAttribute(a, 3) })) g.setAttribute(name, x);
  m.geometry = g;
}

function join(o) {
  const plain = o.children.filter(m => m.isMesh && /^(flat|gloss|metal)_/.test(m.material.userData.name));
  for (const m of new Set(plain.map(q => q.material))) {
    const [first, ...rest] = plain.filter(q => q.material === m);
    if (!rest.length) continue;
    first.geometry = mergeGeometries([first, ...rest].map(q => q.geometry));
    rest.forEach(q => q.removeFromParent());
  }
}

/** A fresh copy of a prop, or a labelled crate if the artist has not delivered it. */
export function prop(name) {
  let o = props[name]?.clone(true);
  if (!o) {
    console.warn('no prop', name);
    o = new THREE.Group();
    const m = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.4, 0.4).translate(0, 0.2, 0), new THREE.MeshStandardMaterial({ color: 0x554433 }));
    o.add(m);
  }
  o.traverse(m => { if (m.userData.own) m.material = m.material.clone(); });
  return o;
}

export async function loadChars(names) {
  await Promise.all(names.filter(n => !chars[n] && has(`char/${n}.glb`)).map(async n => { chars[n] = await parse(`char/${n}.glb`); }));
}

const REACH = new THREE.Sphere(new THREE.Vector3(0, 0.9, 0), 1.9);       // as far as a body gets from where it stands, whatever it is doing: nobody is drawn for a light that cannot see them

/** {obj, clips, morph(name, v), bone(name)} */
export function char(name) {
  const src = chars[name];
  if (!src) {
    console.warn('no char', name);
    const obj = new THREE.Mesh(new THREE.CapsuleGeometry(0.25, 1.3, 4, 8).translate(0, 0.9, 0), new THREE.MeshStandardMaterial({ color: 0x667755 }));
    obj.castShadow = true;
    return { obj, clips: {}, morph() {}, bone: () => null };
  }
  const obj = clone(src.scene), meshes = [], bones = {};
  obj.traverse(m => {
    if (m.isBone) bones[m.name] = m;
    if (!m.isMesh) return;
    meshes.push(m);
    m.castShadow = m.receiveShadow = true;
    m.boundingSphere = REACH;
    if (m.material.name.startsWith('reflective') && !m.material.userData.done) { reflective(m.material); m.material.userData.done = true; }
  });
  return {
    obj, meshes, clips: Object.fromEntries(src.animations.map(a => [a.name, a])), bone: n => bones[n] ?? null,
    morph(n, value) { for (const m of meshes) { const i = m.morphTargetDictionary?.[n]; if (i !== undefined) m.morphTargetInfluences[i] = value; } },
  };
}

/** The three first-person arms, or empty groups. */
export function hands() {
  const src = chars.hands, out = {};
  for (const n of ['hand_phone', 'hand_hammer', 'hands_cord']) {
    const o = out[n] = src?.scene.getObjectByName(n) ?? new THREE.Group();
    o.traverse(m => {
      if (!m.isMesh) return;
      m.frustumCulled = false;
      m.receiveShadow = false;
      if (m.material.name === 'screen') out.screen = m; else inHand(m.material);
    });
  }
  return out;
}
