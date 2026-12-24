import * as THREE from "three";
import { mix } from "./base.mjs";

const sub = (a, b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]], cz = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]], un = v => { const l = Math.hypot(...v) || 1; return v.map(x => x/l); };
export const mult = (c, k) => c.map(x => x*k);
export class MalhaN {
  constructor() { this.a = { position: [], normal: [], color: [] }; this.M = new THREE.Matrix4(); this.R = new THREE.Matrix3(); this.v = new THREE.Vector3(); }
  // desenha dentro de outro lugar: posição, giro (graus) e o que fazer lá
  em([x, y, z], [rx, ry, rz], f) { const M = this.M, R = this.R, g = Math.PI/180; this.M = M.clone().multiply(new THREE.Matrix4().compose(new THREE.Vector3(x,y,z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx*g, ry*g, rz*g, "YXZ")), new THREE.Vector3(1,1,1))); this.R = new THREE.Matrix3().setFromMatrix4(this.M); f(this); this.M = M; this.R = R; }
  tri(A, B, C, cor, { n, cs } = {}) { const a = this.a, f = n ?? Array(3).fill(un(cz(sub(B,A), sub(C,A)))); [A,B,C].forEach((p, i) => { this.v.set(...p).applyMatrix4(this.M); a.position.push(this.v.x,this.v.y,this.v.z); this.v.set(...f[i]).applyMatrix3(this.R); a.normal.push(this.v.x,this.v.y,this.v.z); a.color.push(...(cs ? cs[i] : cor)); }); }
  quad(A, B, C, D, cor, o = {}) { const { n, cs } = o, q = (i, j, k) => ({ ...o, n: n && [n[i],n[j],n[k]], cs: cs && [cs[i],cs[j],cs[k]] }); this.tri(A,B,C,cor,q(0,1,2)); this.tri(A,C,D,cor,q(0,2,3)); }
  pronta(mat) { const g = new THREE.BufferGeometry(); for (const [k, v] of Object.entries(this.a)) g.setAttribute(k, new THREE.Float32BufferAttribute(v, 3)); this.a = null; return new THREE.Mesh(g, mat); }
}

// Folha retangular de cartão, de frente para +z: borda cortada à mão, miolo claro à mostra, curva própria.
export function folha(P, s, w, h, { esp = .03, frente, verso, miolo, nx = 1, ny = 1, curva = null, br = 0, jit = .005, pinta = null }) {
  const f = [s(),s(),s(),s()].map(x => x*6.28), on = (k, i) => jit*(Math.sin(k*3.1+f[i])+.6*Math.sin(k*8.3+f[(i+1)%4])+.35*Math.sin(k*23+f[(i+2)%4]));
  const cv = curva ?? (() => 0), pt = (i, j, z) => { const u = i/nx*2-1, v = j/ny*2-1; let x = u*w/2, y = v*h/2; const X = x, Y = y; x += (i === 0 ? on(Y, 0) : i === nx ? on(Y, 1) : 0); y += (j === 0 ? on(X, 2) : j === ny ? on(X, 3) : 0); return [x, y, z+cv(X, Y)]; };
  const nn = (i, j, d) => { const x = (i/nx-.5)*w, y = (j/ny-.5)*h, e = .004; return un([-(cv(x+e,y)-cv(x-e,y))/(2*e)*d, -(cv(x,y+e)-cv(x,y-e))/(2*e)*d, d]); };
  const cp = (i, j, c) => pinta((i/nx-.5)*w, (j/ny-.5)*h, c);
  for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) for (const [z, c, d, b] of [[esp/2, frente, 1, br], [-esp/2, verso ?? frente, -1, 0]]) P.quad(pt(i,j,z),pt(i+1,j,z),pt(i+1,j+1,z),pt(i,j+1,z),c,{ br: b, n: [nn(i,j,d),nn(i+1,j,d),nn(i+1,j+1,d),nn(i,j+1,d)], cs: pinta && d > 0 ? [cp(i,j,c),cp(i+1,j,c),cp(i+1,j+1,c),cp(i,j+1,c)] : undefined });
  const bor = (a, b) => P.quad(pt(...a,esp/2), pt(...b,esp/2), pt(...b,-esp/2), pt(...a,-esp/2), miolo ?? mult(frente, 1.1));
  for (let i = 0; i < nx; i++) { bor([i,0],[i+1,0]); bor([i,ny],[i+1,ny]); } for (let j = 0; j < ny; j++) { bor([0,j],[0,j+1]); bor([nx,j],[nx,j+1]); }
}
// Recorte de contorno livre (lista de [x, y]), chapado, com espessura.
export function recorte(P, pts, { esp = .012, frente, verso, miolo, br = 0 }) {
  const t = THREE.ShapeUtils.triangulateShape(pts.map(p => new THREE.Vector2(...p)), []); for (const [a,b,c] of t) { P.tri([...pts[a],esp/2],[...pts[b],esp/2],[...pts[c],esp/2],frente,{ br, n: Array(3).fill([0,0,1]) }); P.tri([...pts[a],-esp/2],[...pts[c],-esp/2],[...pts[b],-esp/2],verso ?? frente,{ n: Array(3).fill([0,0,-1]) }); }
  for (let i = 0; i < pts.length; i++) { const a = pts[i], b = pts[(i+1)%pts.length]; P.quad([...a,esp/2],[...b,esp/2],[...b,-esp/2],[...a,-esp/2],miolo ?? mult(frente,1.1)); }
}
// Tira enrolada em volta de z: perfil [[raio, z, cor], ...]. Com emenda, a volta termina um pouco por cima do começo.
export function volta(P, perfil, S, { emenda = 0, br = 0, facetas = false } = {}) {
  const p = (i, k) => { const a = i/S*6.2832, r = perfil[k][0]+emenda*i/S; return [Math.cos(a)*r, Math.sin(a)*r, perfil[k][1]]; };
  for (let k = 0; k < perfil.length-1; k++) { const dr = perfil[k+1][0]-perfil[k][0], dz = perfil[k+1][1]-perfil[k][1], l = Math.hypot(dr,dz) || 1, no = i => { const a = i/S*6.2832; return [Math.cos(a)*dz/l, Math.sin(a)*dz/l, -dr/l]; };
    for (let i = 0; i < S; i++) { const o = { br }; if (!facetas) o.n = [no(i),no(i+1),no(i+1),no(i)]; P.quad(p(i,k),p(i+1,k),p(i+1,k+1),p(i,k+1), mult(perfil[k][2], facetas ? .95+.1*((i*7)%5)/4 : 1), o); } }
}

// Papelão manuseado: vincos de dobra, amassados rasos, canto que bateu e perdeu a cor. Devolve a curva da folha e a pintura.
export function usado(s, w, h, { vincos = 6, forca = 1, gasto = [.93,.80,.58] } = {}) {
  const L = Array.from({ length: vincos }, () => { const a = s()*3.1416, x = (s()-.5)*w*.8, y = (s()-.5)*h*.8; return { n: [Math.cos(a),Math.sin(a)], x, y, c: .22+.4*s(), k: (s() < .65 ? -1 : 1)*(.0035+.0055*s())*forca, l: .016+.018*s() }; });
  const M = Array.from({ length: 5 }, () => ({ x: (s()-.5)*w*.9, y: (s()-.5)*h*.9, r: .10+.16*s(), k: -(.006+.010*s())*forca })), Q = [[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b]) => ({ x: a*w/2, y: b*h/2, r: .10+.13*s(), k: (.010+.026*s())*forca })), f = s()*9;
  const canto = (x, y) => Q.map(q => (Math.abs(x-q.x)+Math.abs(y-q.y))/q.r), rug = (x, y) => .5+.25*Math.sin(x*41+f)+.25*Math.sin(y*53+x*17+f*2);
  const curva = (x, y) => { let z = 0; for (const v of L) { const dx = x-v.x, dy = y-v.y, d = Math.abs(dx*v.n[0]+dy*v.n[1]+.012*Math.sin((dx*v.n[1]-dy*v.n[0])*13)), t = Math.abs(-dx*v.n[1]+dy*v.n[0])/v.c; if (t < 1) z += v.k*Math.exp(-d/v.l)*(1-t*t); }
    for (const m of M) z += m.k*Math.exp(-((x-m.x)**2+(y-m.y)**2)/m.r**2*2); canto(x, y).forEach((c, i) => { if (c < 1) z -= Q[i].k*(1-c); }); return z; };
  const pinta = (x, y, c) => { const b = Math.min(w/2-Math.abs(x), h/2-Math.abs(y)), q = Math.min(...canto(x, y)); let k = Math.max(0, 1-b/(.012+.03*rug(x, y)))*.55; k = Math.max(k, Math.max(0, 1.05-q*(1.1+.9*rug(x, y)))); let e = 0; for (const v of L) { const dx = x-v.x, dy = y-v.y, d = Math.abs(dx*v.n[0]+dy*v.n[1]+.012*Math.sin((dx*v.n[1]-dy*v.n[0])*13)), t = Math.abs(-dx*v.n[1]+dy*v.n[0])/v.c; if (t < 1) e = Math.max(e, Math.exp(-d/.012)*(1-t)); }
    k = Math.min(1, k)*.8; return c.map((v, i) => mix(v*(1-.16*e), gasto[i]*.62, k)); };
  return { curva, pinta };
}
