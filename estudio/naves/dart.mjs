// A DART em cartão, em metros, com a lente em +z. Devolve listas prontas para a pele do mundo comum (posição e cor).
import { sorteio } from "../motor/base.mjs";
export const M = 1/40.842870026259156;            // um metro na escala do mundo
export const FRENTE = 1.95*M;                     // distância do centro à boca da lente
const OURO = [.86,.50,.10], CREME = [.80,.74,.62], AZUL = [.030,.085,.20], ESCURO = [.012,.012,.018], PARDO = [.42,.30,.19], TIJOLO = [.40,.085,.045];
const vezes = (c, k) => c.map(x => Math.min(1,x*k));
// tubo: metros a mais no comprimento da lente (0 = a de sempre)
export function dart(tubo = 0) {
  const P = [], C = [], s = sorteio(26), tri = (a,b,c,cor) => { for (const v of [a,b,c]) { P.push(v[0]*M,v[1]*M,v[2]*M); C.push(...cor.map(x => Math.round(Math.sqrt(x)*255)),0); } }, quad = (a,b,c,d,cor) => { tri(a,b,c,cor); tri(a,c,d,cor); };
  const cx = (x0,x1,y0,y1,z0,z1,cor) => { const q = [[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]]; for (const f of [[0,3,2,1],[4,5,6,7],[0,1,5,4],[3,7,6,2],[1,2,6,5],[0,4,7,3]]) quad(...f.map(i => q[i]),cor); };
  // corpo: folha dourada amassada em planos, com cantoneiras de cartão
  const B = [.95,.95,1.1], n = 6; for (let e = 0; e < 3; e++) for (const l of [-1,1]) { const u = (e+1)%3, v = (e+2)%3, g = Array.from({ length: (n+1)**2 }, (_,i) => { const p = [0,0,0], a = i%(n+1), b = Math.floor(i/(n+1)), bo = a%n === 0 || b%n === 0; p[e] = l*(B[e]+(bo ? 0 : (s()-.35)*.10)); p[u] = (a/n*2-1+(bo ? 0 : (s()-.5)*.18))*B[u]; p[v] = (b/n*2-1+(bo ? 0 : (s()-.5)*.18))*B[v]; return p; });
    for (let b = 0; b < n; b++) for (let a = 0; a < n; a++) { const i = b*(n+1)+a; tri(g[i],g[i+1],g[i+n+2],vezes(OURO,.8+.3*s())); tri(g[i],g[i+n+2],g[i+n+1],vezes(OURO,.8+.3*s())); } }
  for (const x of [-1,1]) for (const y of [-1,1]) cx(x*.97-.07,x*.97+.07,y*.97-.07,y*.97+.07,-1.14,1.14,CREME); for (const z of [-1.1,1.1]) for (const y of [-1,1]) { cx(-1,1,y*.97-.07,y*.97+.07,z-.06,z+.06,CREME); cx(y*.97-.07,y*.97+.07,-1,1,z-.06,z+.06,CREME); }
  const anel = (x,y,r,z,R,Z,cor,q = 48) => { for (let i = 0; i < q; i++) { const a = i/q*6.28318, b = (i+1)/q*6.28318, p = (t,r,z) => [x+Math.cos(t)*r,y+Math.sin(t)*r,z]; quad(p(a,r,z),p(b,r,z),p(b,R,Z),p(a,R,Z),cor); } };
  // a lente: tubo comprido na frente, faixa de tijolo e boca escura. É ela que diz para onde a sonda olha.
  anel(0,0,.50,1.1,.44,1.85+tubo,CREME); anel(0,0,.455,1.45+tubo,.455,1.62+tubo,TIJOLO); anel(0,0,.52,1.80+tubo,.52,1.95+tubo,CREME); anel(0,0,.52,1.95+tubo,.40,1.95+tubo,vezes(CREME,1.1)); anel(0,0,.40,1.95+tubo,.34,1.45+tubo,vezes(ESCURO,2)); anel(0,0,.001,1.50+tubo,.34,1.50+tubo,[.03,.05,.09]);
  // atrás: o motor de íons, chapa clara com grade: nada escuro, para não parecer outra lente
anel(0,0,.60,-1.1,.60,-1.22,CREME); anel(0,0,.001,-1.23,.60,-1.22,PARDO); for (const k of [-.36,-.12,.12,.36]) { const w = Math.sqrt(.34-k*k); cx(-w,w,k-.025,k+.025,-1.27,-1.22,CREME); cx(k-.025,k+.025,-w,w,-1.27,-1.22,CREME); }
  // antena: disco chato em cima, virado para trás, com raios vincados
  cx(-.07,.07,.95,1.35,-.35,-.2,CREME); anel(0,1.72,.001,-.46,.62,-.36,vezes(CREME,.95)); anel(0,1.72,.62,-.36,.62,-.28,CREME); anel(0,1.72,.001,-.29,.62,-.28,PARDO); anel(0,1.72,.001,-.50,.12,-.47,TIJOLO,16);
  // asas: tapete de células que se desenrola entre duas varas. As células olham para o sol, que vem de trás.
  for (const l of [-1,1]) { const X = q => l*(1.45+q*8.4), z0 = q => -.10-.16*Math.sin(q*3.1416); cx(Math.min(l*.9,X(0)),Math.max(l*.9,X(0)),-.12,.12,-.12,.12,CREME); cx(Math.min(X(-.012),X(.012)),Math.max(X(-.012),X(.012)),-1.22,1.22,-.20,.05,CREME); cx(Math.min(X(.99),X(1.012)),Math.max(X(.99),X(1.012)),-1.22,1.22,-.20,.05,CREME);
    const nx = 14, ny = 4; for (let i = 0; i < nx; i++) { const a = i/nx, b = (i+1)/nx; quad([X(a),-1.1,z0(a)],[X(b),-1.1,z0(b)],[X(b),1.1,z0(b)],[X(a),1.1,z0(a)],vezes(CREME,.75)); quad([X(a),-1.1,z0(a)+.05],[X(b),-1.1,z0(b)+.05],[X(b),1.1,z0(b)+.05],[X(a),1.1,z0(a)+.05],vezes(PARDO,1.1)); for (const y of [-1.14,1.14]) for (const z of [-.05,.05]) quad([X(a),y-.06,z0(a)+z],[X(b),y-.06,z0(b)+z],[X(b),y+.06,z0(b)+z],[X(a),y+.06,z0(a)+z],CREME);
      for (let j = 0; j < ny; j++) { const y0 = -1.1+2.2*(j+.05)/ny, y1 = -1.1+2.2*(j+.95)/ny, p = a+.055/nx, q = b-.055/nx, o = (s()-.5)*.02-.03, cor = vezes(AZUL,.75+.6*s()); quad([X(p),y0,z0(p)+o],[X(q),y0,z0(q)+o],[X(q),y1,z0(q)+o],[X(p),y1,z0(p)+o],cor); } } }
  return { P: Float32Array.from(P), C: Uint8Array.from(C) };
}
