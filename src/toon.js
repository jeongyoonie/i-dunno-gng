import * as THREE from 'three';
const ramp = new THREE.DataTexture(new Uint8Array([105, 120, 185, 255]), 4, 1, THREE.RedFormat);
ramp.minFilter = ramp.magFilter = THREE.NearestFilter; ramp.needsUpdate = true;

export const toon = (color, o = {}) => new THREE.MeshToonMaterial({ color, gradientMap: ramp, ...o });

const inks = {};
// Inverted hull: same geometry pushed out along its normals, back faces only.
export function outline(geo, w = .01, color = '#07070f') {
  const k = w + color;
  const m = inks[k] ??= new THREE.MeshBasicMaterial({ color, side: THREE.BackSide });
  m.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <begin_vertex>', `vec3 transformed = position + normalize(normal) * ${w.toFixed(5)};`); };
  m.customProgramCacheKey = () => 'ink' + w;
  return new THREE.Mesh(geo, m);
}
