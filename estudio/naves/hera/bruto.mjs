// Formas simples: caixa, prato e placas, para acertar o tempo antes da matéria.
import { MalhaN } from "./materia-perto.mjs";
export function partes(mat) {
  const cx = (P,a,b,c,A,B,C,cor) => { const q=[[a,b,c],[A,b,c],[A,B,c],[a,B,c],[a,b,C],[A,b,C],[A,B,C],[a,B,C]]; for (const [f,k] of [[[0,3,2,1],1],[[4,5,6,7],1],[[0,1,5,4],.9],[[3,7,6,2],1],[[1,2,6,5],1],[[0,4,7,3],1]]) P.quad(...f.map(i=>q[i]),cor.map(x=>x*k)); };
  const m = f => { const P = new MalhaN(); f(P); return P.pronta(mat); }, C=[.75,.65,.48], A=[.05,.12,.25];
  return { corpo: m(P => { cx(P,-.8,-.85,-.8,.8,.85,.8,C); cx(P,-.3,-1.2,-.3,.3,-.85,.3,[.1,.08,.1]); }), antena: m(P => cx(P,-.55,-.55,0,.55,.55,.1,[.8,.8,.75])),
    braco: s => m(P => cx(P,s>0?0:-.55,-.04,-.04,s>0?.55:0,.04,.04,C)), painel: (s,k) => m(P => cx(P,s>0?.03:-1.5,-.8,-.02,s>0?1.5:-.03,.8,.02,A)) };
}
