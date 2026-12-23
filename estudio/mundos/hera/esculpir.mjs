// Esculpe o mundo uma vez e guarda na pasta de malhas. Tudo sai de sementes fixas. Use: bash mundos/hera/esculpir.sh  (e  bash mundos/hera/esculpir.sh faixa <nome>)
import { writeFileSync, readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { config } from "../../configuracao.mjs";
import { sorteio, mix, lim, suave } from "../../motor/base.mjs";
import { uni, cruz, soma, pe, terra, terraDidymos, pontoDe, normalDe, boca, noDisco, fbm, ruido, faceta, rumoCubo, CX, CY } from "./campo.mjs";
const lin = h => [1,3,5].map(i => parseInt(h.slice(i,i+2),16)/255).map(c => c <= .04045 ? c/12.92 : ((c+.055)/1.055)**2.4), entre = (a,b,k) => a.map((x,i) => mix(x,b[i],k)), vezes = (c,k) => c.map(x => x*k);
const CINZA = lin("#C9C6BE"), CREME = lin("#F1E4C8"), SOMBRA = lin("#3a3340"), MIOLO = entre(CINZA,CREME,.55), z0 = Date.now(), PASTA = pathToFileURL(config("malhas", "hera") + "/");
const [PARTE, NOME] = process.argv.slice(2), SAI = PARTE === "faixa" ? "faixa-"+NOME : PARTE, partes = [], ficha = {}; let pos = 0;
const guarda = (n, a) => { const b = Buffer.from(a.buffer, a.byteOffset, a.byteLength); ficha[n] = { ini: pos, n: a.length, tipo: a.constructor.name }; partes.push(b); pos += b.length; const f = (4-pos%4)%4; if (f) { partes.push(Buffer.alloc(f)); pos += f; } };
const le = n => { const f = JSON.parse(readFileSync(new URL(n+".json",PASTA))), b = readFileSync(new URL(n+".bin",PASTA)), T = { Float32Array, Uint8Array, Uint32Array }; return Object.fromEntries(Object.entries(f).map(([k,v]) => [k, new T[v.tipo](b.buffer.slice(b.byteOffset+v.ini, b.byteOffset+v.ini+v.n*T[v.tipo].BYTES_PER_ELEMENT))])); };
const c8 = c => c.map(x => Math.round(255*Math.sqrt(lim(x))));   // raiz quadrada: o desenho desfaz
const NC = 512, ND = 400;

// Medida: diâmetro da esfera de mesmo volume. É ela que vale 151 m e 730 m.
if (PARTE === "medidas") { const diam = f => { let v = 0; const n = 150000; for (let i = 0; i < n; i++) { const z = 1-2*(i+.5)/n, a = i*2.399963, r = Math.sqrt(1-z*z); v += f([r*Math.cos(a),r*Math.sin(a),z])**3; } return 2*Math.cbrt(v/n); };
  const antes = diam(d => terra(d,false,1)), depois = diam(d => terra(d,true,1)), did1 = diam(d => terraDidymos(d,1)), m = 151/antes;
  const o = { metrosPorUnidade: m, dimorphosAntes: antes, dimorphosDepois: depois, didymosEscala: 730/m/did1, didymosDiametro: 730/m, distancia: 1189/m, conta: `Dimorphos ${antes.toFixed(3)} un = 151 m; 1 un = ${m.toFixed(2)} m; Didymos ${(730/m).toFixed(3)} un = 730 m; razão ${(730/m/antes).toFixed(3)}; centros a ${(1189/m).toFixed(2)} un = 1189 m` };
  writeFileSync(new URL("medidas.json",PASTA), JSON.stringify(o,null,1)); console.log(o.conta, Date.now()-z0, "ms"); process.exit(0); }
const MED = JSON.parse(readFileSync(new URL("medidas.json",PASTA))), KD = MED.didymosEscala;
const Pd = (d, n = 1) => { const r = terraDidymos(d,n)*KD; return d.map(x => x*r); }, Pt = pontoDe(terra), Pa = d => Pt(d,false), Pp = d => Pt(d,true);
const tomPele = (p, k0, f) => { const m = .5+.5*fbm(p[0]*f,p[1]*f,p[2]*f+5,3); return [...c8(vezes(entre(CINZA,SOMBRA,.10*(1-k0)+.12*m),mix(.70,.78,k0)*(.86+.28*m))),0]; };

// 1. A pele: a mesma malha nos dois estados. Só muda a face.
if (PARTE === "pele") { const L = NC+1, T = 6*L*L, A = new Float32Array(T*3), B = new Float32Array(T*3), C = new Uint8Array(T*4), D = new Uint8Array(T*4); let n = 0;
  for (let f = 0; f < 6; f++) for (let j = 0; j <= NC; j++) for (let i = 0; i <= NC; i++, n++) { const d = rumoCubo(f,i,j,NC), a = Pa(d), b = d[2] > .25 ? Pp(d) : a; A.set(a,n*3); B.set(b,n*3); C.set(tomPele(a,0,2.2),n*4); D.set(tomPele(b,suave(1.02,.90,noDisco(b)),2.2),n*4); }
  guarda("antes_p",A); guarda("antes_c",C); guarda("depois_p",B); guarda("depois_c",D); console.log("pele", 12*NC*NC, "triângulos por estado"); }
if (PARTE === "didymos") { const L = ND+1, T = 6*L*L, A = new Float32Array(T*3), C = new Uint8Array(T*4); let n = 0; for (let f = 0; f < 6; f++) for (let j = 0; j <= ND; j++) for (let i = 0; i <= ND; i++, n++) { const p = Pd(rumoCubo(f,i,j,ND)); A.set(p,n*3); C.set(tomPele(p,.2,.5),n*4); }
  guarda("did_p",A); guarda("did_c",C); console.log("didymos", 12*ND*ND, "triângulos"); }

// 2. Retalhos: papel rasgado colado por cima, com o miolo claro à mostra na beira.
function retalhos() { const P = [], C = [], I = [], T = []; return { P, C, I, T, n: 0,
  poe(d, tam, s, Q, { esc = 1, zona = 1, S = Math.round(40+tam/esc*420), aneis = [0,.3,.6,.85], perto = false, beira0 = 1 } = {}) { const u0 = uni(cruz(d,[s()-.5,s()-.5,s()-.5])), v0 = cruz(d,u0), al = .65+.7*s(), f = [s()*9,s()*9,s()*9], sobe = (perto ? .0012+.0030*s() : .0025+.006*s())*esc, beira = tam*(.05+.13*s()*s())*beira0*(perto ? .8 : 1), dob = s()*6.28, c0 = Q(d), R = Math.hypot(...c0), nn = normalDe(Q,d,tam/R*.6), k = mix(.62,.88,s()), cor = vezes(entre(CINZA,SOMBRA,.02+.20*s()*s()),k), A = [...aneis,.95,1,.99], n = A.length, m = n-3, base = P.length/3, ini = I.length, g = perto ? .0011+.0016*s() : .004*esc;
    const jl = (i,h) => .5+.5*(ruido(i*.35,f[2],h)*.6+ruido(i*.11,f[1],h)*.6), fio = perto ? .0016+.0012*s() : .004*esc;
    for (let a = 0; a < n; a++) for (let i = 0; i < S; i++) { const an = i/S*6.2832, x = Math.cos(an), e = Math.sin(an), rr = tam*(1+.55*fbm(x*1.3+f[0],e*1.3,f[1],2)+.30*fbm(x*4+f[1],e*4,f[0],2)+.12*fbm(x*17+f[2],e*17,f[0],2)+(perto ? .07*fbm(x*48,e*48+f[1],f[2],2) : 0)), lb = Math.min(.25,(g+2.6*g*Math.max(0,jl(i,1.5)))/rr), q = a < m ? A[a]*(1-lb)/A[m-1] : a === m ? 1-lb*(.25+.4*jl(i,7.5)) : a === m+1 ? 1 : 1-lb*.2;
      const dd = uni(soma([c0,1],[u0,x*rr*q*al],[v0,e*rr*q/al])), p = Q(dd), vinca = perto ? .0035*faceta(p[0]*38+f[0]*9,p[1]*38,p[2]*38)+.0012*faceta(p[0]*110+f[1]*9,p[1]*110,p[2]*110) : 0, lev = q**4*beira*(.45+.55*Math.cos(an-dob)), z = a === n-1 ? -fio : a === n-2 ? -fio*.35 : 0;
      P.push(...soma([p,1],[nn,sobe+Math.abs(vinca)*.8+Math.max(lev,-.001*esc)+z])); C.push(...c8(a < m ? cor : vezes(MIOLO,.86+.12*jl(i,3))), a < m ? 0 : 255); }
    for (let a = 0; a < n-1; a++) for (let i = 0; i < S; i++) { const j = (i+1)%S, b = base+a*S; if (a) I.push(b+i,b+S+i,b+j); I.push(b+j,b+S+i,b+S+j); }
    T.push(...c0,tam,ini,I.length-ini); this.n++; },
  sai(n) { guarda(n+"_p",Float32Array.from(P)); guarda(n+"_c",Uint8Array.from(C)); guarda(n+"_i",Uint32Array.from(I)); guarda(n+"_t",Float32Array.from(T)); console.log("retalhos",n,this.n,I.length/3,"triângulos"); } }; }
const esfera = s => { let d; do d = [s()*2-1,s()*2-1,s()*2-1]; while (Math.hypot(...d) > 1 || Math.hypot(...d) < .1); return uni(d); }, bacia = (s, q) => { const a = s()*6.2832, r = boca(a)*q; return uni([CX+Math.cos(a)*r, CY+Math.sin(a)*r, .82+.27*q*q]); };
const mudou = (d, r) => { if (d[2] < 0) return false; for (let k = 0; k < 5; k++) { const e = k ? uni(soma([d,1],[[[r,0,0],[-r,0,0],[0,r,0],[0,-r,0]][k-1],.6])) : d; if (Math.abs(terra(e,false,0)-terra(e,true,0)) > .004) return true; } return false; };
if (PARTE === "retalhos") { const F = retalhos(), A = retalhos(), D = retalhos(), Y = retalhos(), s = sorteio(909);
  for (let n = 0; n < 1500; n++) { const d = esfera(s), tam = .04+.24*s()**2.2; mudou(d,tam) ? A.poe(d,tam,s,Pa) : F.poe(d,tam,s,Pp); }
  for (let n = 0; n < 620; n++) D.poe(bacia(s,Math.sqrt(s())*.96), .04+.24*s()**2.2, s, Pp, { beira0: .8 });
  for (let n = 0; n < 1300; n++) Y.poe(esfera(s), .20+1.15*s()**2.2, s, Pd, { esc: 5 });
  F.sai("fora"); A.sai("antes"); D.sai("depois"); Y.sai("did"); }

// 3. Pedras-molde: poliedros de cartão. Faces planas, aresta viva com um fio de miolo gasto. «fino» parte cada face e a amassa de leve, para a câmera rente.
function molde(sem, nf, { emenda = 0, fino = 0 } = {}) { const s = sorteio(sem), pl = Array.from({ length: nf }, (_, i) => { const z = 1-2*(i+.5)/nf, a = i*2.399963+s()*.9, r = Math.sqrt(1-z*z), d = uni([r*Math.cos(a)+(s()-.5)*.35, r*Math.sin(a)+(s()-.5)*.35, z+(s()-.5)*.35]); return { d, k: .74+.26*s() }; }), P = [], F = [];
  pl.forEach(({ d, k }, i) => { const u = uni(cruz(Math.abs(d[2]) < .9 ? [0,0,1] : [1,0,0],d)), v = cruz(d,u); let g = [[-3,-3],[3,-3],[3,3],[-3,3]].map(([a,b]) => soma([d,k],[u,a],[v,b]));
    pl.forEach((o, j) => { if (j === i) return; const n = []; g.forEach((A, m) => { const B = g[(m+1)%g.length], a = pe(A,o.d)-o.k, b = pe(B,o.d)-o.k; if (a <= 0) n.push(A); if ((a < 0) !== (b < 0)) n.push(soma([A,b/(b-a)],[B,-a/(b-a)])); }); g = n; }); if (g.length < 3) return;
    const c = soma(...g.map(p => [p,1/g.length])), tom = .86+.24*s(), put = (p, m) => { P.push(...p); F.push(tom, m); };
    if (!emenda) { g.forEach((A, m) => { put(c,0); put(A,0); put(g[(m+1)%g.length],0); }); return; }
    const dentro = g.map(p => { const l = Math.hypot(...soma([p,1],[c,-1])), q = Math.min(.3,emenda/l); return soma([p,1-q],[c,q]); }), fora = g.map(p => p.map(x => x*(1-emenda*.55)));
    g.forEach((_, m) => { const o = (m+1)%g.length, A = dentro[m], B = dentro[o], N = fino || 1, q = (a,b) => { const x = a/N, y = b/N, p = soma([c,1-x-y],[A,x],[B,y]), w = Math.min(1,(1-x-y)*4); return fino ? soma([p,1],[d,-w*(.030*Math.abs(faceta(p[0]*2.3+i*3,p[1]*2.3,p[2]*2.3))+.012*Math.abs(faceta(p[0]*7+i,p[1]*7,p[2]*7)))]) : p; };
      for (let a = 0; a < N; a++) for (let b = 0; b < N-a; b++) { put(q(a,b),0); put(q(a+1,b),0); put(q(a,b+1),0); if (a+b < N-1) { put(q(a+1,b),0); put(q(a+1,b+1),0); put(q(a,b+1),0); } }
      put(A,.5); put(fora[m],1); put(fora[o],1); put(A,.5); put(fora[o],1); put(B,.5); }); });
  return [Float32Array.from(P), Float32Array.from(F)]; }
// Placa do golpe: a casca que cobria a face, rasgada, curva, clara na beira e cor de tijolo por baixo.
function chapa(sem) { const s = sorteio(sem), P = [], F = [], S = 220, f = [s()*9,s()*9,s()*9], al = .75+.5*s(), cu = .10+.16*s(), e = .030, A = [0,.3,.6,.9,1], pt = (a, i, z) => { const an = i/S*6.2832, x = Math.cos(an), y = Math.sin(an), r = A[a]*(1+.5*fbm(x*1.2+f[0],y*1.2,f[1],2)+.22*fbm(x*5+f[1],y*5,f[0],2)+.10*fbm(x*19+f[2],y*19,f[0],2)), X = x*r*al, Y = y*r/al; return [X,Y,z+cu*(X*X*1.2-Y*Y*.4)+.07*faceta(X*3+f[0],Y*3,f[1])]; }, t = (a,b,c,m) => { for (const p of [a,b,c]) { P.push(...p); F.push(.95,m); } };
  for (const l of [0,1]) for (let a = 0; a < 3; a++) for (let i = 0; i < S; i++) { const z = l ? -e/2 : e/2, m = l ? 2 : 0, p = pt(a,i,z), q = pt(a+1,i,z), r = pt(a+1,i+1,z), o = pt(a,i+1,z); t(p,q,r,m); if (a) t(p,r,o,m); }
  for (let i = 0; i < S; i++) { const a = pt(3,i,e/2), b = pt(3,i+1,e/2), c = pt(4,i,0), d = pt(4,i+1,0), g = pt(3,i,-e/2), h = pt(3,i+1,-e/2); t(a,c,d,1); t(a,d,b,1); t(g,c,d,1); t(g,d,h,1); } return [Float32Array.from(P), Float32Array.from(F)]; }
const MG = 12, MM = 8, MP = 5, MN = 8;
// Onde cada pedra pousa. Listas por molde e por grupo; a chave é «molde_grupo».
function monte(cel, semente) { const s = sorteio(semente), L = {}, grade = new Map(), ch = (p,o=[0,0,0]) => p.map((x,i) => Math.floor(x/cel)+o[i]).join(); const vizinhos = function*(p) { for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) for (let c = -1; c < 2; c++) yield* grade.get(ch(p,[a,b,c])) ?? []; };
  return { s, L, vizinhos, anota(p, r, g) { const k = ch(p); if (!grade.has(k)) grade.set(k,[]); grade.get(k).push([...p,r,g]); },
    poe(d, r, grupo, Q, { claro = 0, esc = 1, contra = [], barra = null, fino = false } = {}) { const p = Q(d), grande = r > .02*esc; if (barra?.(p,r)) return false; if (grande) { for (const q of vizinhos(p)) if (!contra.includes(q[4]) && Math.hypot(p[0]-q[0],p[1]-q[1],p[2]-q[2]) < (r+q[3])*.80) return false; }
      const nn = grande ? normalDe(Q,d,.02) : d, a = [s()-.5,s()-.5,s()-.5,s()-.5], l = Math.hypot(...a), e = [.78+s()*.5,.72+s()*.45,.60+s()*.45], c = soma([p,1],[nn,r*(.10+.38*s())]), cor = vezes(entre(CINZA,SOMBRA,.03+s()*(.42-claro)),.72+s()*.28+claro*.3);
      if (grande) this.anota(c,r,grupo); const q = r/esc, t = fino && q > .016 ? ["n",MN] : q > .035 ? ["g",MG] : q > .011 ? ["m",MM] : ["p",MP], k = t[0]+Math.floor(s()*t[1])+"_"+grupo; (L[k] ??= []).push(...c, ...a.map(x => x/l), ...e.map(x => x*r), ...cor); return true; } }; }
const mancha = (d, f) => .5+.9*fbm(d[0]*f+4,d[1]*f,d[2]*f,3);
if (PARTE === "pedras") { for (let i = 0; i < MG; i++) { const [p,f] = molde(40+i,18+i%5*4,{ emenda: .022 }); guarda("g"+i+"_p",p); guarda("g"+i+"_f",f); } for (let i = 0; i < MM; i++) { const [p,f] = molde(80+i,13+i%4*2); guarda("m"+i+"_p",p); guarda("m"+i+"_f",f); } for (let i = 0; i < MP; i++) { const [p,f] = molde(120+i,7+i); guarda("p"+i+"_p",p); guarda("p"+i+"_f",f); }
  for (let i = 0; i < MN; i++) { const [p,f] = molde(160+i,15+i%4*4,{ emenda: .014, fino: 5 }); guarda("n"+i+"_p",p); guarda("n"+i+"_f",f); } for (let i = 0; i < 6; i++) { const [p,f] = chapa(300+i); guarda("c"+i+"_p",p); guarda("c"+i+"_f",f); }
  const M = monte(.4,2609), { s } = M, casco = (r, d = esfera(s)) => mudou(d,r) ? M.poe(d,r,"antes",Pa,{ contra: ["depois"] }) : M.poe(d,r,"fora",Pp);
  let n = 0; for (let t = 0; t < 900 && n < 42; t++) if (casco(.13+.15*s())) n++;
  for (let t = 0; t < 2100; t++) casco(.035+.12*s()**3.2);
  for (let t = 0; t < 13000; t++) { const d = esfera(s); if (s() < mancha(d,2.7)) casco(.011+.03*s()**4,d); }
  for (let t = 0; t < 42000; t++) { const d = esfera(s); if (s() < mancha(d,4)) casco(.004+.007*s()**3,d); }
  const D = (d, r, o = {}) => M.poe(d,r,"depois",Pp,{ contra: ["antes"], ...o });
  // a borda: um cordão falhado; dentro: pedras ao pé da parede e em línguas; o meio fica limpo
  for (let t = 0; t < 1500; t++) { const a = s()*6.2832, falha = .5+1.1*fbm(Math.cos(a)*2.4+3,Math.sin(a)*2.4,1,3); if (s() > falha) continue; D(bacia(s,.985+.05*(s()+s()-1)), .014+.085*s()**3); }
  for (let t = 0; t < 6000; t++) { const q = Math.sqrt(s()), d = bacia(s,q*.97), m = mancha(d,3.1); if (s() > m*m*(.35+.9*q)) continue; D(d,.011+.065*s()**7*(q > .4 ? 1 : .35),{ claro: .12 }); }
  for (let t = 0; t < 60000; t++) { const d = bacia(s,Math.sqrt(s())*.99); if (s() < mancha(d,4.7)**1.7) D(d,.0032+.0075*s()**3,{ claro: .12 }); }
  // Didymos: o mesmo entulho, no tamanho dele
  const Y = monte(2,77), y = Y.s; for (let t = 0; t < 46; t++) Y.poe(esfera(y),.45+.55*y(),"did",Pd,{ esc: 5 }); for (let t = 0; t < 2600; t++) Y.poe(esfera(y),.15+.40*y()**3.2,"did",Pd,{ esc: 5 }); for (let t = 0; t < 26000; t++) { const d = esfera(y); if (y() < mancha(d,3)) Y.poe(d,.045+.11*y()**3,"did",Pd,{ esc: 5 }); }
  for (const L of [M.L,Y.L]) for (const [k,a] of Object.entries(L)) guarda(k,Float32Array.from(a));
  const conta = {}; for (const L of [M.L,Y.L]) for (const [k,a] of Object.entries(L)) conta[k[0]+k.slice(k.indexOf("_"))] = (conta[k[0]+k.slice(k.indexOf("_"))] ?? 0)+a.length/13; console.log(conta);
  // 4. A borda da cratera: corda esticada por cima de tudo o que há nela
  const m = 2400, alt = [], ds = []; for (let i = 0; i < m; i++) { const a = i/m*6.2832, q = 1.0+.018*Math.sin(a*5+1)+.012*Math.sin(a*11), r = boca(a)*q, d = uni([CX+Math.cos(a)*r, CY+Math.sin(a)*r, 1.07]); ds.push(d); let h = terra(d); for (const p of M.vizinhos(Pp(d))) { if (p[4] === "antes") continue; const t = pe(p,d), l2 = pe(p,p)-t*t, R = p[3]*1.30; if (l2 < R*R) h = Math.max(h, t+Math.sqrt(R*R-l2)); } alt.push(h); }
  const id = i => ((i%m)+m)%m; let c = alt.slice(); for (let v = 0; v < 900; v++) { const o = c.slice(); for (let i = 0; i < m; i++) o[i] = Math.max(alt[i], (c[id(i-3)]+c[id(i-1)]+c[id(i+1)]+c[id(i+3)])/4); c = o; }
  let k = 9; for (let i = 0; i < m; i++) k = Math.min(k,c[i]-alt[i]); console.log("borda: menor folga sobre chão e pedra", (k+.012).toFixed(4)); guarda("borda",Float32Array.from({ length: m*3 }, (_, i) => ds[Math.floor(i/3)][i%3]*(c[Math.floor(i/3)]+.012))); }

// 5. A faixa sob a câmera: chão cinco vezes mais denso por linha, retalhos de rasgo fino, pedras partidas. faixas/<nome>.json = { rota: [[x,y,z],…], depois, folga }
if (PARTE === "faixa") { const { rota, depois = true, folga = .02, meia = .62, adiante = .45 } = JSON.parse(readFileSync(new URL(`./faixas/${NOME}.json`,import.meta.url))), H = .0011, Q = d => Pt(d,depois,1), G2 = d => Pt(d,depois,2), estado = depois ? "depois" : "antes", s = sorteio(4471);
  const perto = p => { let m = 9; for (const r of rota) m = Math.min(m, Math.hypot(p[0]-r[0],p[1]-r[1],p[2]-r[2])); return m; };
  let D = rota.map(uni); const est = (a, b, L) => { const t = uni(soma([b,1],[a,-pe(a,b)])), n = 12;  /* t: de b tira-se a parte sobre a; o que sobra aponta para fora da rota (antes o sinal estava trocado e a ponta dobrava para trás) */ return Array.from({ length: n }, (_, i) => { const x = (i+1)/n*L/1.8; return uni(soma([a,Math.cos(x)],[t,Math.sin(x)])); }); };
  D = [...est(D[0],soma([D[0],2],[D[1],-1]),adiante).reverse(), ...D, ...est(D.at(-1),soma([D.at(-1),2],[D.at(-2),-1]),adiante)];
  const cor = [0]; for (let i = 1; i < D.length; i++) cor.push(cor[i-1]+Math.hypot(...soma([D[i],1],[D[i-1],-1]))*1.8); const tot = cor.at(-1), nS = Math.round(tot/H), eixo = []; for (let i = 0, k = 0; i <= nS; i++) { const x = i/nS*tot; while (k < D.length-2 && cor[k+1] < x) k++; const q = (x-cor[k])/(cor[k+1]-cor[k]||1); eixo.push(uni(soma([D[k],1-q],[D[k+1],q]))); }
  for (let v = 0; v < 3; v++) { const w = 60, o = eixo.slice(); for (let i = 1; i < nS; i++) { const k = Math.min(w,i,nS-i); eixo[i] = uni(soma([o[i-k],1],[o[i],2],[o[i+k],1])); } }
  const lado = eixo.map((d,i) => uni(cruz(uni(soma([eixo[Math.min(nS,i+1)],1],[eixo[Math.max(0,i-1)],-1])),d))), xs = [0]; while (xs.at(-1) < meia) xs.push(xs.at(-1)+H*(1+xs.at(-1)/.22)); const X = [...xs.slice(1).reverse().map(x => -x), ...xs], nX = X.length, borda = .05, P = new Float32Array((nS+1)*nX*3), C = new Uint8Array((nS+1)*nX*4), I = new Uint32Array(nS*(nX-1)*6); let n = 0;
  for (let i = 0; i <= nS; i++) for (let j = 0; j < nX; j++, n++) { const a = X[j]/1.8, d = uni(soma([eixo[i],Math.cos(a)],[lado[i],Math.sin(a)])), e = Math.min(meia-Math.abs(X[j]), i/nS*tot, tot-i/nS*tot), w = lim(1-e/borda), r = mix(terra(d,depois,2),terra(d,depois,1),suave(0,1,w*2))-.012*w, p = d.map(x => x*r); P.set(p,n*3); C.set(tomPele(p,depois ? suave(1.02,.90,noDisco(p)) : 0,2.2),n*4); }
  n = 0; for (let i = 0; i < nS; i++) for (let j = 0; j < nX-1; j++) { const a = i*nX+j, b = a+1, c = a+nX, d = c+1; ruido(i*.7,j*.7,3) > 0 ? I.set([a,d,b,a,c,d],n) : I.set([a,c,b,b,c,d],n); n += 6; }
  guarda("chao_p",P); guarda("chao_c",C); guarda("chao_i",I);
  // onde a faixa cobre, a pele de longe sai
  const balizas = eixo.filter((_, i) => i%200 === 0), dentro = (d, sobra) => { if (!balizas.some(b => pe(d,b) > .92)) return false; let m = -2, k = 0; for (let i = 0; i <= nS; i += 24) { const q = pe(d,eixo[i]); if (q > m) { m = q; k = i; } } if (m < .9) return false; for (let i = Math.max(0,k-24); i <= Math.min(nS,k+24); i += 4) { const q = pe(d,eixo[i]); if (q > m) { m = q; k = i; } } const x = Math.asin(lim(pe(d,lado[k]),-1,1))*1.8; return Math.abs(x) < meia-sobra && k/nS*tot > sobra && tot-k/nS*tot > sobra; };
  const L = NC+1, fora = new Uint8Array(6*L*L); n = 0; for (let f = 0; f < 6; f++) for (let j = 0; j <= NC; j++) for (let i = 0; i <= NC; i++, n++) fora[n] = dentro(rumoCubo(f,i,j,NC),borda+.006) ? 1 : 0; guarda("fora",fora);
  const ret = le("retalhos"); for (const g of ["fora",estado]) { const t = ret[g+"_t"], q = new Uint8Array(t.length/6); for (let i = 0; i < q.length; i++) q[i] = dentro(uni([...t.subarray(i*6,i*6+3)]),.12) ? 1 : 0; guarda("semret_"+g,q); }
  const aqui = (f = .3) => { const i = Math.floor(s()*(nS+1)), x = (s()+s()-1)*meia*f/.5*.9; return uni(soma([eixo[i],Math.cos(x/1.8)],[lado[i],Math.sin(x/1.8)])); };
  const aneis = n => Array.from({ length: n }, (_, i) => i/n*.97), K = retalhos(); for (let t = 0; t < 900; t++) { const tam = .012+.085*s()**2.1; K.poe(aqui(t < 600 ? .28 : .5),tam,s,Q,{ perto: true, S: Math.round(tam*6.28*1.15/.0017), aneis: aneis(Math.max(4,Math.round(tam/.0055))) }); } K.sai("ret");
  // pedras: as que estavam na faixa voltam em molde fino; as que tocariam a câmera saem; entra o miúdo
  const ped = le("pedras"), M = monte(.4,991), bate = (p, r) => perto(p) < r*1.35+folga; let tirei = 0; for (const [k,a] of Object.entries(ped)) { const m = /^([gmp])\d+_(\w+)$/.exec(k); if (!m || !["fora",estado].includes(m[2])) continue; const fica = [];
    for (let i = 0; i < a.length; i += 13) { const q = [...a.subarray(i,i+13)], r = Math.max(q[7],q[8],q[9]), v = perto(q); if (v < r*1.15+folga) { tirei++; continue; } if (r > .02) M.anota(q.slice(0,3),r,"z"); if (r > .016 && v < .75) { const w = "n"+Math.floor(s()*MN)+"_faixa"; (M.L[w] ??= []).push(...q); } else fica.push(...q); } guarda(k,Float32Array.from(fica)); }
  const poe = (d, r) => M.poe(d,r,"faixa",Q,{ barra: bate, fino: true }); for (let t = 0; t < 260; t++) poe(aqui(.42),.018+.055*s()**2.2);
  for (let t = 0; t < 5000; t++) { const d = aqui(.4); if (s() < mancha(d,7)*1.2) poe(d,.005+.012*s()**2.5); } for (let t = 0; t < 70000; t++) { const d = aqui(.32); if (s() < mancha(d,9)**1.6*1.3) poe(d,.0009+.0042*s()**3); }
  for (const [k,a] of Object.entries(M.L)) guarda(k,Float32Array.from(a)); console.log("faixa",NOME,nS,"x",nX,"=",(I.length/3/1e6).toFixed(2)+" M triângulos; pedras tiradas da frente da câmera:",tirei); }
writeFileSync(new URL(SAI+".bin",PASTA), Buffer.concat(partes)); writeFileSync(new URL(SAI+".json",PASTA), JSON.stringify(ficha)); console.log(SAI, (pos/1e6).toFixed(0)+" MB", Date.now()-z0, "ms");
