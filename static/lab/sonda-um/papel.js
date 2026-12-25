// Só o necessário de estudio/motor/papel.mjs e base.mjs: textura, luz, cor e sorteio.
import * as THREE from "three";
export function sorteio(semente) {
  let a = semente >>> 0;
  return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
export const lim = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a, b, k) => a + (b - a) * k;
export async function texturaPapel(semente = 7, n = 512, pausa = async () => {}) {
  const s = sorteio(semente), c = new OffscreenCanvas(n, n), g = c.getContext("2d");
  g.fillStyle = "#808080"; g.fillRect(0, 0, n, n);
  const volta = (x, y, m, f) => { for (const dx of [-n, 0, n]) for (const dy of [-n, 0, n]) if (x+dx > -m && x+dx < n+m && y+dy > -m && y+dy < n+m) { g.setTransform(1,0,0,1,x+dx,y+dy); f(); } };
  for (let i = 0; i < 420; i++) { const x = s()*n, y = s()*n, r = 30 + s()*120, k = s() > .5 ? 255 : 0, a = .035;
    volta(x, y, r, () => { const q = g.createRadialGradient(0,0,0,0,0,r); q.addColorStop(0, `rgba(${k},${k},${k},${a})`); q.addColorStop(1, `rgba(${k},${k},${k},0)`); g.fillStyle = q; g.fillRect(-r,-r,2*r,2*r); }); }
  await pausa();
  for (let i = 0; i < 9000; i++) { if (i % 3000 === 2999) await pausa(); const x = s()*n, y = s()*n, a = s()*6.28, l = 8 + s()*34, b = (s()-.5)*16, k = s() > .5 ? 255 : 0, o = .05 + s()*.13, w = .6 + s()*1.3;
    volta(x, y, 50, () => { g.rotate(a); g.strokeStyle = `rgba(${k},${k},${k},${o})`; g.lineWidth = w; g.beginPath(); g.moveTo(-l/2,0); g.quadraticCurveTo(0,b,l/2,0); g.stroke(); }); }
  await pausa();
  g.setTransform(1,0,0,1,0,0); const im = g.getImageData(0,0,n,n), d = im.data;
  for (let i = 0; i < d.length; i += 4) { const v = d[i] + (s()-.5)*26; d[i] = d[i+1] = d[i+2] = v; }
  g.putImageData(im,0,0);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.colorSpace = THREE.NoColorSpace; return t;
}

export const LUZ = { kDir: { value: new THREE.Vector3(0, 0, 1) }, cDir: { value: new THREE.Vector3(0, 0, 1) }, kMat: { value: new THREE.Matrix4() }, cMat: { value: new THREE.Matrix4() },
  kMapa: { value: null }, cMapa: { value: null }, kCor: { value: new THREE.Color(.98, .90, .78) }, cCor: { value: new THREE.Color(.27, .30, .36) }, aCor2: { value: new THREE.Color(.085, .08, .10) }, texel: { value: 1 / 2048 } };
export const GLSL_LUZ = `
uniform sampler2D kMapa,cMapa; uniform mat4 kMat,cMat; uniform vec3 kDir,cDir,kCor,cCor,aCor2; uniform float texel; varying vec3 vMundo;
float sombra(sampler2D m, mat4 M, vec3 p, float tx){ vec4 q=M*vec4(p,1.); vec3 c=q.xyz/q.w*.5+.5; if(c.x<0.||c.x>1.||c.y<0.||c.y>1.) return 1.; float s=0.;
  vec2 f=fract(c.xy/tx-.5), b=(floor(c.xy/tx-.5)+.5)*tx; float z=c.z-.0004;
  float s00=step(z,texture2D(m,b).r), s10=step(z,texture2D(m,b+vec2(tx,0.)).r), s01=step(z,texture2D(m,b+vec2(0.,tx)).r), s11=step(z,texture2D(m,b+vec2(tx)).r);
  return mix(mix(s00,s10,f.x),mix(s01,s11,f.x),f.y); }
vec3 iluminar(vec3 cor, vec3 n, vec3 ng, vec3 p, float transp){
  float k=dot(n,kDir), c=dot(n,cDir); vec3 o=p+ng*.034;
  float sk=sombra(kMapa,kMat,o+kDir*.01,texel), sc=sombra(cMapa,cMat,o+cDir*.01,texel*2.);
  vec3 l=kCor*max(k,0.)*sk+cCor*max(c,0.)*2.*sc+aCor2*(.75+.35*n.y);
  if(transp>0.) l+=kCor*vec3(1.,.72,.55)*max(-k,0.)*transp*sombra(kMapa,kMat,p+kDir*.05,texel);
  return cor*l; }
`;
const cor3 = h => { const c = new THREE.Color(h); return [c.r, c.g, c.b]; };   // hex em sRGB vira linear
export { cor3 };

// Pedra dobrada em papel: icosaedro torto, com poucas faces, achatado embaixo.
const F = (1 + Math.sqrt(5)) / 2, IV = [[-1,F,0],[1,F,0],[-1,-F,0],[1,-F,0],[0,-1,F],[0,1,F],[0,-1,-F],[0,1,-F],[F,0,-1],[F,0,1],[-F,0,-1],[-F,0,1]].map(v => v.map(x => x / 1.902));
const IT = [[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]];
export function pedra(P, s, centro, r, cor, d, verso) {
  const e = [.75 + s()*.5, .7 + s()*.5, .6 + s()*.45], g = s() * 6.28, cg = Math.cos(g), sg = Math.sin(g);
  const vs = IV.map(v => { const k = r * (.78 + s()*.44), x = v[0]*e[0]*k, y = v[1]*e[1]*k, z = v[2]*e[2]*k; return [centro[0]+x*cg-y*sg, centro[1]+x*sg+y*cg, centro[2]+z]; });
  for (const t of IT) { const m = .93 + s()*.14; P.tri(vs[t[0]], vs[t[1]], vs[t[2]], (verso && s() < .3 ? verso : cor).map(x => x*m), d); }
}
