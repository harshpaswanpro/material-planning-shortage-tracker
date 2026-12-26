// Joins meshes that never move into one mesh for each material, so the page draws fast.
import * as T from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
export function merge(root, keep = () => false) {
  root.updateMatrixWorld(true); const inv = root.matrixWorld.clone().invert(), by = new Map(), old = []
  const walk = o => { if (o.userData.live || keep(o)) return; if (o.isMesh && !o.isInstancedMesh && !Array.isArray(o.material) && !o.material.transparent && o.visible) { const k = o.material.uuid + o.castShadow; if (!by.has(k)) by.set(k, []); by.get(k).push(o); old.push(o) } o.children.slice().forEach(walk) }; walk(root)
  for (const L of by.values()) { if (L.length < 2) continue; const G = L.map(o => { const g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone(); for (const a of Object.keys(g.attributes)) if (!['position', 'normal', 'uv'].includes(a)) g.deleteAttribute(a); g.applyMatrix4(o.matrixWorld.clone().premultiply(inv)); return g }), g = mergeGeometries(G); if (!g) continue; const m = new T.Mesh(g, L[0].material); m.castShadow = L[0].castShadow; m.receiveShadow = L[0].receiveShadow; m.frustumCulled = false; root.add(m); L.forEach(o => { if (o.children.length) { const e = new T.Group(); e.position.copy(o.position); e.quaternion.copy(o.quaternion); e.scale.copy(o.scale); o.parent.add(e); o.children.slice().forEach(c => e.add(c)) } o.parent.remove(o) }) }
}
