// Copiado de estudio/naves/hera/luz.mjs.
import * as THREE from "three";
// Luz com sombra: a mesma direção nas duas câmeras. O céu em volta se centra no lado que elas veem.
export function luzes(cena, { de, ceu, tamanho = 1.5, mapa = 2048, LUZ, alvos }) {
  const faz = m => { const t = new THREE.WebGLRenderTarget(m, m, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); alvos.push(t); t.depthTexture = new THREE.DepthTexture(m, m, THREE.UnsignedIntType); t.depthTexture.minFilter = t.depthTexture.magFilter = THREE.NearestFilter; return { t, c: new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 60) }; };
  const k = faz(mapa), c = faz(mapa/2), base = v => { const d = new THREE.Vector3(...v).normalize(), u = new THREE.Vector3(0,1,0).cross(d).normalize(); return [d, u, d.clone().cross(u)]; }, K = base(de), C = base(ceu), A = new THREE.Vector3(), v = new THREE.Vector3(); LUZ.texel.value = 1/mapa;
  const tira = (r, l, mapaU, mat, dir) => { const R = f.raio; Object.assign(l.c, { left: -R, right: R, top: R, bottom: -R }); l.c.updateProjectionMatrix(); l.c.lookAt(A); l.c.updateMatrixWorld(); mat.value.multiplyMatrices(l.c.projectionMatrix, l.c.matrixWorldInverse); dir.value.copy(l.c.position).sub(A).normalize(); mapaU.value = null; r.setRenderTarget(l.t); r.clear(); r.render(cena, l.c); mapaU.value = l.t.depthTexture; };
  const f = (r, a, b) => { const g = a*6.2832, q = Math.sqrt(b)*tamanho, ms = [];
    cena.traverse(m => { if (m.isMesh) { ms.push(m); m.material = m.userData.prof ?? m.material; m.userData.vis = m.visible; if (m.userData.semSombra) m.visible = false; } });
    k.c.position.copy(A).addScaledVector(K[0], 25).addScaledVector(K[1], Math.cos(g)*q).addScaledVector(K[2], Math.sin(g)*q); tira(r, k, LUZ.kMapa, LUZ.kMat, LUZ.kDir);
    const z = Math.sqrt(1-b*.92), q2 = Math.sqrt(b*.92); v.set(0,0,0).addScaledVector(C[0], z).addScaledVector(C[1], Math.cos(g)*q2).addScaledVector(C[2], Math.sin(g)*q2+.2).normalize(); c.c.position.copy(A).addScaledVector(v, 25); tira(r, c, LUZ.cMapa, LUZ.cMat, LUZ.cDir);
    for (const m of ms) { m.material = m.userData.cor; m.visible = m.userData.vis; } };
  f.alvo = A; f.raio = 3; return f;
}
