import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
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
        const name = m.material.name;
        m.material = mat(name);
        // lamps and screens are switched one by one, so each prop instance needs its own
        m.userData.own = name.startsWith('emit_');
        m.castShadow = m.receiveShadow = true;
      });
      props[n.name] = n;
    }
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

/** {obj, clips, morph(name, v), bone(name)} */
export function char(name) {
  const src = chars[name];
  if (!src) {
    console.warn('no char', name);
    const obj = new THREE.Mesh(new THREE.CapsuleGeometry(0.25, 1.3, 4, 8).translate(0, 0.9, 0), new THREE.MeshStandardMaterial({ color: 0x667755 }));
    return { obj, clips: {}, morph() {}, bone: () => null };
  }
  const obj = clone(src.scene), meshes = [], bones = {};
  obj.traverse(m => {
    if (m.isBone) bones[m.name] = m;
    if (!m.isMesh) return;
    meshes.push(m);
    m.castShadow = m.receiveShadow = true;
    m.frustumCulled = false;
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
