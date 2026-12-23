// O terreno do filme como conta pura: Dimorphos antes e depois do golpe, e Didymos. Usado pelo escultor e pelas cenas.
// Eixos: X = E1, Y = E2 (eixo curto, perpendicular à órbita), Z = N (por onde a DART chegou; é a face da cratera).
import { mix, suave } from "../../motor/base.mjs";
export const pe = (a, b) => a[0]*b[0]+a[1]*b[1]+a[2]*b[2], uni = v => { const l = Math.hypot(...v); return v.map(x => x/l); }, cruz = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
export const soma = (...p) => p.reduce((r, [v, k]) => [r[0]+v[0]*k, r[1]+v[1]*k, r[2]+v[2]*k], [0,0,0]);
const N = uni([1,.07,.16]), E1 = uni(cruz([0,1,0],N)), E2 = cruz(N,E1), R = [2.05,1.56,1.95];
// «local» leva da cena da batida para cá; «daBatida» faz a volta.
export const local = v => [pe(v,E1), pe(v,E2), pe(v,N)], daBatida = p => soma([E1,p[0]],[E2,p[1]],[N,p[2]]);
export const SOL_FILME = uni(local([2.2,6.6,5]));
const h3 = (x, y, z) => { let h = Math.imul(x,374761393)^Math.imul(y,668265263)^Math.imul(z,1274126177); h = Math.imul(h^(h>>>13),1103515245); return ((h^(h>>>16))>>>0)/4294967296; };
const f5 = t => t*t*t*(t*(t*6-15)+10), li = (a,b,k) => a+(b-a)*k;
export function ruido(x, y, z) { const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z), u = f5(x-X), v = f5(y-Y), w = f5(z-Z);
  return li(li(li(h3(X,Y,Z),h3(X+1,Y,Z),u),li(h3(X,Y+1,Z),h3(X+1,Y+1,Z),u),v),li(li(h3(X,Y,Z+1),h3(X+1,Y,Z+1),u),li(h3(X,Y+1,Z+1),h3(X+1,Y+1,Z+1),u),v),w)*2-1; }
export const fbm = (x, y, z, o = 4) => { let s = 0, a = .5; for (let i = 0; i < o; i++) { s += a*ruido(x,y,z); x = x*2.03+7.1; y = y*2.03+3.7; z = z*2.03+1.3; a *= .5; } return s; };
const crista = (x, y, z) => 1-2*Math.abs(ruido(x,y,z));       // dobra larga: vinco vivo, lados lisos
// Papel amassado de verdade: planos retos que se encontram em vincos. É linear dentro de cada tetraedro da grade, torcida para não se repetir.
export function faceta(a, b, c) { let x = .74*a+.48*b-.47*c, y = -.28*a+.86*b+.43*c, z = .61*a-.19*b+.77*c; x += .42*Math.sin(y*1.13+z*.71); y += .42*Math.sin(z*1.27+x*.63); z += .42*Math.sin(x*.97+y*.83);
  const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z), u = x-X, v = y-Y, w = z-Z, A = h3(X,Y,Z), D = h3(X+1,Y+1,Z+1); let i, j, p, q, r;
  if (u >= v) { if (v >= w) { i = h3(X+1,Y,Z); j = h3(X+1,Y+1,Z); p = u; q = v; r = w; } else if (u >= w) { i = h3(X+1,Y,Z); j = h3(X+1,Y,Z+1); p = u; q = w; r = v; } else { i = h3(X,Y,Z+1); j = h3(X+1,Y,Z+1); p = w; q = u; r = v; } }
  else { if (u >= w) { i = h3(X,Y+1,Z); j = h3(X+1,Y+1,Z); p = v; q = u; r = w; } else if (v >= w) { i = h3(X,Y+1,Z); j = h3(X,Y+1,Z+1); p = v; q = w; r = u; } else { i = h3(X,Y,Z+1); j = h3(X,Y+1,Z+1); p = w; q = v; r = u; } }
  return (A+(i-A)*p+(j-i)*q+(D-j)*r)*2-1; }
const casca = (p, q) => (1+.075*fbm(p[0]*1.1+3,p[1]*1.1,p[2]*1.1,3)+.018*fbm(p[0]*4,p[1]*4,p[2]*4,2))/q;
export const normalCasco = p => uni([0,1,2].map(i => p[0]*[E1,E2,N][0][i]+p[1]*[E1,E2,N][1][i]+p[2]*[E1,E2,N][2][i]).map((x,i) => x/R[i]**2).reduce((r,x,i) => soma([r,1],[[E1[i],E2[i],N[i]],x]), [0,0,0]));
// A cratera: rasa, piso largo e amassado, parede baixa que se junta na borda. Nada de degraus.
export const CX = -.10, CY = .02;
const raioCasco = d => { const m = daBatida(d), q = Math.hypot(m[0]/R[0],m[1]/R[1],m[2]/R[2]); let r = 1/q; for (let i = 0; i < 3; i++) r = casca(d.map(x => x*r), q); return r; };
const BOCA = Array.from({ length: 721 }, (_, i) => { const a = i/720*6.283185, c = Math.cos(a), s = Math.sin(a); let r = .8; while (r < 2.4) { const p = [CX+c*r,CY+s*r,1.10], l = Math.hypot(...p); if (raioCasco(p.map(x => x/l)) < l) break; r += .004; } return r; });
export const boca = a => { const x = (((a/6.283185)%1+1)%1)*720, i = Math.floor(x); return mix(BOCA[i], BOCA[i+1], x-i); };
export const noDisco = p => p[2] < .4 ? 9 : Math.hypot(p[0]-CX,p[1]-CY)/boca(Math.atan2(p[1]-CY,p[0]-CX));
function chao(a, b) { const x = a-CX, y = b-CY, r = Math.hypot(x,y), an = Math.atan2(y,x), q = r/boca(an), raio = fbm(Math.cos(an)*3.1+5, Math.sin(an)*3.1, 2.7+q*.5, 3);
  return .86+.055*q*q+.10*suave(.45+.2*raio,1.05+.1*raio,q)*(1+.5*raio)+.10*q*fbm(a*1.5+9,b*1.5,4.4,2)+.055*suave(.1,.6,q)*raio; }
// Amassado: nível 1 é o que se vê de longe; o nível 2 soma os vincos finos da faixa sob a câmera.
export const amassado = (x, y, z, nivel = 1) => .018*crista(x*3.7+1,y*3.7,z*3.7)+.010*crista(x*9.1,y*9.1+4,z*9.1)+.012*faceta(x*11,y*11,z*11+3)+.0060*faceta(x*29+5,y*29,z*29)+(nivel > 1 ? .0026*faceta(x*77,y*77+9,z*77)+.00085*faceta(x*205,y*205,z*205+4) : 0);
// Distância do centro ao chão no rumo d. nivel 0 = só o relevo largo.
export function terra(d, depois = true, nivel = 1) { let r = raioCasco(d);
  if (depois && d[2] > .25) { let c = Math.min(1/d[2], 2.6); for (let i = 0; i < 7; i++) c = mix(c, Math.min(chao(d[0]*c,d[1]*c)/d[2], 3), .75); const k = .05, h = Math.max(k-Math.abs(r-c),0)/k; r = Math.min(r,c)-h*h*k*.25; }
  return nivel ? r+amassado(d[0]*r,d[1]*r,d[2]*r,nivel) : r; }
// Didymos: pião, com a cintura saliente e os lados quase retos. Raio médio 1; o escultor acerta o tamanho pelo volume.
export function terraDidymos(d, nivel = 1) { const P = 1.62, ro = Math.hypot(d[0],d[2]), y = Math.abs(d[1]); let r = 1.16/((ro**P+(Math.sqrt(y*y+.0025)/.80)**P)**(1/P)); r *= 1+.075*fbm(d[0]*1.7+2,d[1]*1.7,d[2]*1.7+6,3); if (!nivel) return r;
  const k = 8.9, x = d[0]*r*k, u = d[1]*r*k, z = d[2]*r*k; return r+(.15*crista(x*.42+2,u*.42,z*.42)+.080*crista(x*1.05,u*1.05+4,z*1.05)+.085*faceta(x*1.35,u*1.35,z*1.35+3)+.040*faceta(x*3.6,u*3.6,z*3.6))/k; }
export const pontoDe = f => (d, ...o) => { const r = f(d,...o); return [d[0]*r,d[1]*r,d[2]*r]; };
export const ponto = pontoDe(terra);
export function normalDe(P, d, e = .012) { const u = uni(cruz(Math.abs(d[2]) < .9 ? [0,0,1] : [1,0,0], d)), v = cruz(d,u), q = (a,b) => P(uni(soma([d,1],[u,a],[v,b]))); return uni(cruz(soma([q(e,0),1],[q(-e,0),-1]), soma([q(0,e),1],[q(0,-e),-1]))); }
// A malha: um cubo inflado, seis faces de (n+1)² pontos. O sentido das diagonais é sorteado, para o papel não ter trama.
export function rumoCubo(f, i, j, n) { const a = Math.tan((i/n*2-1)*Math.PI/4), b = Math.tan((j/n*2-1)*Math.PI/4), s = f%2 ? -1 : 1, e = f>>1; return uni(e === 0 ? [s,a*s,b] : e === 1 ? [b,s,a*s] : [a*s,b,s]); }
export function indices(n, passo = 1, fora = null) { const L = n+1, I = new Uint32Array(6*(n/passo)**2*6); let k = 0;
  for (let f = 0; f < 6; f++) for (let j = 0; j < n; j += passo) for (let i = 0; i < n; i += passo) { const a = f*L*L+j*L+i, b = a+passo, c = a+passo*L, d = c+passo; if (fora && fora[a] && fora[b] && fora[c] && fora[d]) continue; if (h3(i,j,f) > .5) { I[k++]=a; I[k++]=b; I[k++]=d; I[k++]=a; I[k++]=d; I[k++]=c; } else { I[k++]=a; I[k++]=b; I[k++]=c; I[k++]=b; I[k++]=d; I[k++]=c; } }
  return I.subarray(0,k); }
