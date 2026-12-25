// Copiado de estudio/naves/hera/modelo.mjs; só mudam os imports.
// A maquete da Hera em cartão, em metros. Frente (+z): antena fixa. Cima (+y): convés dos instrumentos. Baixo (-y): seis motores em círculo, dentro do anel. Lados (x): asas.
// Fonte: ESA, Hera Media Kit (nov/2026), p. 6 do PDF. Medidas: corpo de 1,6 m, antena de 1,13 m, duas asas de 5 m com três painéis cada. Os detalhes miúdos são simplificados.
import { sorteio, mix } from "./papel.js";
import { cor3 } from "./papel.js";
import { MalhaN, folha, recorte, volta, mult, usado } from "./materia.js";
const CREME = mult(cor3("#F1E4C8"), .86), CLARO = mult(cor3("#FBF3E2"), .90), CINZA = cor3("#B9B6AF"), KRAFT = cor3("#B08C68"), MIOLO = cor3("#FFF6E0"), ESCURO = cor3("#2b2730"), AZUL = cor3("#2C4A6B"), AZUL2 = cor3("#3A5C7E"), LAPIS = cor3("#8d8272");
const FOLHA = cor3("#D9A441");
// Os seis motores de órbita, no plano da face de baixo. Disparam três por vez.
export const MOTORES = [0,1,2,3,4,5].map(i => { const a = (i*60+30)*Math.PI/180; return [Math.cos(a)*.325, Math.sin(a)*.325]; });
const tom = (c, s, k = .10) => mult(c, 1-k/2+k*s());
const cartao = (c, o = {}) => ({ frente: c, verso: KRAFT, miolo: MIOLO, ...o });
// caixa montada: cinco faces de cartão, cada uma um pouco solta da outra
function caixa(P, s, [w,h,d], c, { tampa = c, esp = .018 } = {}) { const f = (p, r, a, b, k) => P.em(p, r, () => folha(P, s, a, b, cartao(tom(k, s, .08), { esp, jit: .0025, nx: 2, ny: 2, curva: (x,y) => .004*Math.cos(x/a*3)*Math.cos(y/b*3) })));
  f([0,0,d/2],[0,0,0],w-.004,h-.004,tampa); f([0,h/2,0],[-90,0,0],w,d,c); f([0,-h/2,0],[90,0,0],w,d,c); f([w/2,0,0],[0,90,0],d,h,c); f([-w/2,0,0],[0,-90,0],d,h,c); }
const tubo = (P, r, h, c, { fundo = ESCURO, S = 36, esp = .012, prof = .5 } = {}) => volta(P, [[r,0,c],[r,h,MIOLO],[r-esp,h,mult(c,.55)],[r-esp,h*(1-prof),fundo],[.0001,h*(1-prof),fundo]], S, { emenda: .006 });
const tira = (P, s, A, B, l, c, esp = .012) => { const d = B.map((x, i) => x-A[i]), L = Math.hypot(...d), M = A.map((x, i) => (x+B[i])/2), ry = Math.atan2(d[0], d[2])*180/Math.PI, rx = -Math.asin(d[1]/L)*180/Math.PI; P.em(M, [rx, ry, 0], () => P.em([0,0,0], [90,0,0], () => folha(P, s, l, L, cartao(tom(c, s), { esp, jit: .0015, ny: 4 })))); };
const trapezio = (w, h, k) => [[-w/2,0],[w/2,0],[w/2-k,h],[-w/2+k,h]];
// linha de vinco: furos de lápis e agulha, em traços
const vinco = (P, s, L, z) => { for (let x = -L/2; x < L/2-.03; x += .062) P.quad([x,-.0022,z],[x+.036,-.0022,z],[x+.036,.0022,z],[x,.0022,z], LAPIS, { n: Array(4).fill([0,0,1]) }); };
// marca de estilete: o corte que passou um pouco do canto
const corte = (P, x, y, a, L, z) => P.em([x,y,z],[0,0,a], () => P.tri([0,-.0024,0],[L,0,0],[0,.0024,0], mult(KRAFT,.55), { n: Array(3).fill([0,0,1]) }));

function* corpo(P) { const s = sorteio(1602), H = .80, AL = .85, E = .032;
  // miolo escuro: o que se vê nas frestas
  for (const [p, r, w, h] of [[[0,0,H-.05],[0,0,0],1.5,1.6],[[0,0,-H+.05],[0,180,0],1.5,1.6],[[0,AL-.05,0],[-90,0,0],1.5,1.5],[[0,-AL+.05,0],[90,0,0],1.5,1.5],[[H-.05,0,0],[0,90,0],1.5,1.6],[[-H+.05,0,0],[0,-90,0],1.5,1.6]]) P.em(p, r, () => folha(P, s, w, h, { frente: mult(KRAFT,.35), jit: 0 }));
  const face = (p, r, w, h, c, f) => P.em(p, r, () => { const a = .010+.012*s(), b = s()*6; const u = usado(s, w-.022, h-.022); folha(P, s, w-.022, h-.022, cartao(c, { esp: E, nx: 30, ny: 30, jit: .008, pinta: u.pinta, curva: (x, y) => u.curva(x, y)+a*(Math.cos(x*1.7)*Math.cos(y*1.7)-.4)+.0035*Math.sin(x*5+b)*Math.sin(y*4) })); f?.(E/2+a*.75, w, h); });
  // aba dobrada da folha vizinha, colada por cima: trapézio, vinco na dobra, sombra por baixo
  const aba = (x, y, a, L, z, c, h = .15) => P.em([x,y,z+.004],[2.2,0,a], () => { recorte(P, trapezio(L, h, .05), { esp: .012, frente: c, verso: KRAFT, miolo: MIOLO }); P.em([0,.012,.0075],[0,0,0], () => vinco(P, s, L-.03, 0)); });
  yield;
  // frente: a antena mora aqui. Papel mais escuro que o prato, e o prato com beira dourada: sem isso, branco sobre branco, ela some no gesto final
  face([0,0,H],[0,0,0],1.6,1.7,mult(CREME, .60), z => { for (const [x,y,a,L] of [[-.79,.35,-90,.62],[-.79,-.42,-90,.66],[.79,.40,90,.55],[.79,-.36,90,.74],[-.36,.84,180,.66],[.42,.84,180,.58],[.0,-.84,0,1.2]]) aba(x, y, a, L, z, tom(CLARO, s, .06)); volta(P, [[.20,z-.01,CINZA],[.20,z+.035,MIOLO],[.0001,z+.035,CINZA]], 40); for (const [x,y,a] of [[-.7,.76,20],[.71,.75,-15],[.72,-.77,40]]) corte(P, x, y, a, .09, z+.004); });
  yield;
  // costas: papelão ondulado, o radiador
  face([0,0,-H],[0,180,0],1.6,1.7,CREME, z => { for (let k = 0; k < 2; k++) P.em([-.36+k*.74,.02,z+.03],[0,0,.8-k*1.4], () => folha(P, s, .62, 1.36, cartao(CINZA, { esp: .012, nx: 56, ny: 2, jit: .006, curva: x => .020*Math.cos(x*82) }))); for (const [x,a] of [[-.5,0],[.35,0]]) aba(x,-.84,a,.5,z,tom(CLARO,s,.06),.11); });
  yield;
  // lados: papel prata amassado em volta do tambor que gira a asa
  for (const l of [1,-1]) face([l*H,0,0],[0,l*90,0],1.6,1.7,CREME, z => { const q = s()*9, tri = x => Math.abs(x-Math.floor(x)-.5)*2; P.em([0,0,z+.012],[0,0,s()*4-2], () => folha(P, s, 1.22, 1.30, cartao(cor3("#CFCBC2"), { esp: .006, nx: 30, ny: 30, jit: .018, br: .30, curva: (x, y) => .020*(tri(x*2.3+y*1.1+q)+tri(-x*1.7+y*2.6+q*2)+.6*tri(x*4.7-y*3.1+q)+.4*tri(x*7.3+y*6.1))-.02 })));
      for (const [x,y,a,L] of [[-.79,.30,-90,.7],[.79,-.25,90,.8],[-.3,.84,180,.7],[.3,-.84,0,.72]]) aba(x, y, a, L, z, tom(CREME, s, .06), .13); P.em([0,0,z+.02],[0,0,0], () => tubo(P, .185, .085, CLARO, { fundo: mult(KRAFT,.5), prof: .35 })); });
  yield;
  // baixo: o anel de encaixe e, dentro dele, folha dourada amassada com os seis motores em círculo
  face([0,-AL,0],[90,0,0],1.6,1.6,mult(CREME,.95), z => { const tri = x => Math.abs(x-Math.floor(x)-.5)*2; volta(P, [[.545,z-.02,CLARO],[.535,z+.13,MIOLO],[.495,z+.13,mult(CLARO,.8)],[.495,z,mult(CLARO,.6)]], 72, { emenda: .012 });
      // fundo dourado: gomos de folha metálica
      { const N = 72, K = 12, zz = (x, y) => z+.012+.013*(tri(x*3.1+y*1.7)+tri(-x*2.3+y*3.9+.3)+.6*tri(x*6.7-y*5.1)), p = (i, k) => { const g = i/N*6.2832, r = Math.max(.001,k/K*.505), x = Math.cos(g)*r, y = Math.sin(g)*r; return [x,y,zz(x,y)]; }; for (let i = 0; i < N; i++) for (let k = 0; k < K; k++) P.quad(p(i,k),p(i,k+1),p(i+1,k+1),p(i+1,k), mult(FOLHA,.86+.28*((i*7+k*5)%9)/8), { br: .22 }); }
      for (let i = 0; i < 12; i++) P.em([0,0,z],[0,0,i*30+4], () => P.em([.59,0,.004],[0,0,-90], () => recorte(P, trapezio(.12,.08,.025).map(([a,b]) => [a,b-.04]), { esp: .010, frente: tom(CREME,s), miolo: MIOLO })));
      for (const [x,y] of MOTORES) P.em([x,y,z+.05],[(s()-.5)*3,(s()-.5)*3,Math.atan2(y,x)*57.3], () => { P.em([0,0,-.006],[0,0,0], () => folha(P, s, .15, .15, cartao(CLARO, { esp: .012, jit: .002 }))); volta(P, [[.036,0,CINZA],[.030,.045,CINZA],[.036,.06,mult(ESCURO,1.8)],[.066,.150,MIOLO],[.056,.150,mult(ESCURO,1.2)],[.022,.06,mult(ESCURO,.4)],[.0001,.06,mult(ESCURO,.3)]], 28, { emenda: .004 }); });
      for (const [x,y] of [[-.66,-.66],[.66,-.66],[.66,.66],[-.66,.66]]) for (const k of [-1,1]) P.em([x+k*.045,y-k*.045*Math.sign(x*y),z],[0,0,0], () => volta(P, [[.026,0,CINZA],[.022,.04,CINZA],[.040,.09,MIOLO],[.033,.09,ESCURO],[.0001,.05,ESCURO]], 18)); });
  yield;
  // cima: o convés dos instrumentos
  face([0,AL,0],[-90,0,0],1.6,1.6,CINZA, z => { P.em([0,0,z],[0,0,0], () => {
      P.em([0,.02,.02],[0,0,1.2], () => folha(P, s, 1.36, 1.30, cartao(mult(CINZA,1.12), { esp: .022, nx: 8, ny: 8, jit: .007, curva: (x,y) => .006*Math.cos(x*2.2)*Math.cos(y*2.6) })));
      const Z = .035; for (const l of [-1,1]) P.em([l*.47,-.02,Z+.17],[0,0,l*1.3], () => { caixa(P, s, [.30,.62,.34], CREME, { tampa: CLARO }); for (const y of [-.2,0,.2]) P.em([0,y,.182],[0,0,0], () => folha(P, s, .22, .022, cartao(CINZA, { esp: .008, jit: .001 }))); P.em([l*-.155,-.05,.02],[0,l*-90,0], () => recorte(P, trapezio(.4,.10,.03), { esp: .01, frente: CLARO, miolo: MIOLO })); }); // as duas caixas que levam as naves pequenas
      P.em([0,-.05,Z],[0,0,0], () => tubo(P, .115, .25, CINZA, { prof: .3 })); // altímetro
      P.em([-.12,.40,Z],[0,0,0], () => tubo(P, .062, .17, CLARO)); P.em([.20,.46,Z],[0,0,0], () => tubo(P, .062, .14, CLARO)); P.em([.04,.40,Z+.07],[0,0,4], () => caixa(P, s, [.13,.16,.14], CINZA, { esp: .012 })); // câmeras
      for (const l of [-1,1]) P.em([l*.40,.52,Z],[-28,l*24,0], () => volta(P, [[.055,0,CREME],[.055,.13,CREME],[.095,.25,MIOLO],[.084,.25,mult(CREME,.5)],[.03,.12,ESCURO],[.0001,.12,ESCURO]], 26, { emenda: .005 })); // olhos de estrela
      P.em([-.34,.36,Z+.06],[0,0,-3], () => caixa(P, s, [.18,.10,.12], mult(CREME,.8), { esp: .010 }));
      for (const l of [-1,1]) for (const k of [0,1]) P.em([l*(.62-k*.11),-.66,Z-.01],[0,0,0], () => volta(P, [[.03,0,CINZA],[.026,.06,CINZA],[.052,.13,MIOLO],[.042,.13,ESCURO],[.0001,.07,ESCURO]], 20)); // propulsores
      P.em([0,-.68,Z],[14,0,0], () => volta(P, [[.016,0,CLARO],[.016,.36,MIOLO],[.0001,.36,MIOLO]], 12)); // antena de reserva
      for (const [x,y,a,L] of [[-.3,-.79,0,.6],[.4,.79,180,.5]]) aba(x, y, a, L, .006, tom(CLARO,s,.06), .10); }); });
}

// Prato: 16 gomos de cartão vincados, com frestas finas, em três pernas. Balança na aba de papel que o prende.
function antena(P) { const s = sorteio(113), R = .565, G = 16, f = r => .10+.62*r*r*.62, N = 7;
  volta(P, [[.10,0,CINZA],[.075,.09,CINZA],[.10,.11,MIOLO],[.0001,.11,CINZA]], 28);
  for (let g = 0; g < G; g++) { const a0 = (g+.018)/G*6.2832, a1 = (g+.982)/G*6.2832, c = tom(CLARO, s, .13), dz = (s()-.5)*.010, p = (r, k, z) => { const a = mix(a0,a1,k), q = r*(1-.018*4*k*(1-k)); return [Math.cos(a)*q, Math.sin(a)*q, f(r)+dz*r/R+z-.010*4*k*(1-k)*r/R]; };
    for (let i = 0; i < N; i++) { const r0 = mix(.05,R,i/N), r1 = mix(.05,R,(i+1)/N); for (let k = 0; k < 2; k++) { const A = p(r0,k/2,.007), B = p(r1,k/2,.007), C = p(r1,k/2+.5,.007), D = p(r0,k/2+.5,.007), v = q => [q[0],q[1],q[2]-.014]; P.quad(A,B,C,D,i === N-1 ? mult(FOLHA, k ? .95 : .90) : mult(c, k ? 1 : .97),{ br: i === N-1 ? 0 : .12 }); P.quad(v(A),v(D),v(C),v(B),KRAFT); if (i === N-1) P.quad(B,v(B),v(C),C,MIOLO); if (k === 0) P.quad(A,v(A),v(B),B,MIOLO); else P.quad(D,C,v(C),v(D),MIOLO); } } }
  P.em([0,0,.112],[0,0,0], () => volta(P, [[.085,0,CINZA],[.05,.05,CINZA],[.0001,.05,ESCURO]], 24));
  for (let i = 0; i < 3; i++) { const a = i*2.0944+.5; tira(P, s, [Math.cos(a)*.40,Math.sin(a)*.40,f(.40)+.005], [Math.cos(a)*.05,Math.sin(a)*.05,.52], .026, CREME); }
  P.em([0,0,.50],[0,0,0], () => volta(P, [[.0001,.0,CINZA],[.085,.012,MIOLO],[.085,.026,CLARO],[.0001,.045,CLARO]], 24)); }

// Garfo: duas tiras em V, do tambor à primeira dobradiça
function braco(P, l) { const s = sorteio(40+l); P.em([0,0,0],[0,l*90,0], () => volta(P, [[.10,-.02,CINZA],[.10,.07,MIOLO],[.0001,.07,CINZA]], 24));
  tira(P, s, [l*.05,.03,0],[l*.55,.52,0], .055, CREME, .022); tira(P, s, [l*.05,-.03,0],[l*.55,-.52,0], .055, CREME, .022); tira(P, s, [l*.53,-.60,0],[l*.53,.60,0], .05, CLARO, .022); tira(P, s, [l*.30,-.27,.012],[l*.30,.27,.012], .035, CREME, .012); }

// Painel: base de papelão pardo, moldura creme, 24 células de papel acetinado coladas uma a uma
function painel(P, l, k) { const s = sorteio(700+k*13+l), w = 1.48, h = 1.54, c0 = l*(.045+w/2), E = .034, a = .014+.012*s(), sinal = s() < .5 ? -1 : 1, cv = (x, y) => sinal*a*(1-(y/h*2)**2)+.010*Math.sin(x*2+k)-.004*x*y;
  P.em([c0,0,0],[0,0,(s()-.5)*.5], () => {
    folha(P, s, w, h, cartao(CREME, { esp: E, nx: 12, ny: 12, jit: .006, curva: cv }));
    const X = 4, Y = 6, cw = (w-.11)/X, ch = (h-.11)/Y; for (let i = 0; i < X; i++) for (let j = 0; j < Y; j++) { const x = (i+.5)*cw-(w-.11)/2, y = (j+.5)*ch-(h-.11)/2, ix = (cv(x+.01,y)-cv(x-.01,y))/.02, iy = (cv(x,y+.01)-cv(x,y-.01))/.02, m = .82+.30*s(), c = s() < .16 ? AZUL2 : AZUL; // cada célula um pouco torta: a luz corre quebrada
      P.em([x+(s()-.5)*.002, y+(s()-.5)*.002, cv(x,y)+E/2+.0055],[Math.atan(iy)*57.3+(s()-.5)*2.6, -Math.atan(ix)*57.3+(s()-.5)*2.6, (s()-.5)*.35], () => { folha(P, s, cw-.020, ch-.018, { esp: .008, frente: mult(c, m), verso: KRAFT, miolo: mult(AZUL2,1.5), nx: 3, ny: 3, jit: .0022, br: 1, curva: (u,v) => .004*Math.cos(u/cw*3)*Math.cos(v/ch*3) });
        for (const q of [-.25,.25]) P.quad([-cw/2+.014,q*ch-.0018,.0095],[cw/2-.014,q*ch-.0018,.0095],[cw/2-.014,q*ch+.0018,.0095],[-cw/2+.014,q*ch+.0018,.0095], mult(CINZA,.62), { n: Array(4).fill([0,0,1]) }); }); }
    // verso: pardo, com travessas coladas e contas de lápis
    P.em([0,0,-E/2-.004],[0,180,0], () => { folha(P, s, w-.03, h-.03, { esp: .008, frente: KRAFT, verso: KRAFT, miolo: MIOLO, nx: 12, ny: 12, jit: .008, curva: (x,y) => -cv(-x,y) }); for (const y of [-.5,.5]) P.em([0,y,.03],[0,0,(s()-.5)*2], () => folha(P, s, w-.14, .075, cartao(CREME,{ esp: .016, nx: 6 }))); for (const g of [47,-47]) P.em([0,0,.028],[0,0,g], () => folha(P, s, 1.45, .05, cartao(mult(CREME,.9),{ esp: .012, nx: 6 }))); });
  });
  // dobradiças: três abas que entram em fendas, e a fita de papel que segura
  for (const y of [-.52,0,.52]) { P.em([l*.02,y,.022],[0,0,0], () => folha(P, s, .17, .15, cartao(tom(CLARO,s), { esp: .010, nx: 6, jit: .003, curva: x => .012*Math.cos(x*16) }))); P.em([l*.02,y,-.026],[0,0,0], () => folha(P, s, .15, .13, cartao(tom(CREME,s), { esp: .010, jit: .003 }))); P.quad([l*.125,y-.06,.028+cv(-l*w/2+l*.08,y)],[l*.131,y-.06,.028+cv(-l*w/2+l*.08,y)],[l*.131,y+.06,.028+cv(-l*w/2+l*.08,y)],[l*.125,y+.06,.028+cv(-l*w/2+l*.08,y)], mult(KRAFT,.4)); }
}
export function partes(mat) { const m = f => { const P = new MalhaN(); f(P); return P.pronta(mat); }; const inteiro = async pausa => { const P = new MalhaN(); for (const _ of corpo(P)) await pausa(); return P.pronta(mat); };
  return { corpo: inteiro, antena: () => m(antena), braco: l => m(P => braco(P, l)), painel: (l, k) => m(P => painel(P, l, k)) }; }
