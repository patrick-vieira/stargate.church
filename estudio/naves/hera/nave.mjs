// A sonda Hera, pronta para qualquer cena do filme. Metros; +y convés dos instrumentos, -y motores, +z antena, x asas.
//   const u = uniformesNave(), nave = criarNave({ u, tex }); cena.add(nave.grupo); nave.pose({ sol, asa, torce, ant });
//   u.uT = tempo; u.uLente = (abertura, foco, altura/2/tan(fov/2)); u.uBrilho = brilho das células (0 a 1).
// A luz é de naves/hera/luz.mjs (luzes(cena, { ..., LUZ: LUZP })). BOCAS: a saída dos seis motores, no eixo da nave; o jato vai para -y.
import * as THREE from "../../motor/three.module.js"; import { materialPerto } from "./materia-perto.mjs"; import * as fino from "./modelo.mjs"; import * as bruto from "./bruto.mjs";
export const BOCAS = fino.MOTORES.map(([x, y]) => [x, -1.09, y]), TRIO = [[0,2,4],[1,3,5]];
export const uniformesNave = () => ({ uT: { value: 0 }, uLente: { value: new THREE.Vector3(.05,10,2000) }, uBrilho: { value: 1 } });
const PREGA = [.05,-.11,.09]; // o papel nunca fica todo no mesmo plano: por isso cada painel pega a luz na sua vez
export function criarNave({ u, tex, simples = false }) {
  const M = (simples ? bruto : fino).partes(materialPerto(u, tex, { grao: 1.15 })), grupo = new THREE.Group(), prato = new THREE.Group(); grupo.add(M.corpo); prato.position.set(0, .02, .86); prato.add(M.antena); grupo.add(prato);
  const asas = [1,-1].map(s => { const eixo = new THREE.Group(), g = [0,1,2].map(k => { const x = new THREE.Group(); x.add(M.painel(s, k)); return x; }); eixo.position.set(s*.83, 0, 0); eixo.add(M.braco(s)); g[0].position.x = s*.55; g[1].position.x = g[2].position.x = s*1.56; eixo.add(g[0]); g[0].add(g[1]); g[1].add(g[2]); grupo.add(eixo); return { eixo, g, s }; });
  // sol: giro das asas (rad). asa e torce: seis dobras (três da asa -x, três da +x). ant: balanço do prato.
  const pose = ({ sol = 0, asa = Array(6).fill(0), torce = Array(6).fill(0), ant = [0,0] }) => { prato.rotation.set(ant[0], ant[1], 0); asas.forEach((A, i) => { const o = (i ? 0 : 1)*3; A.eixo.rotation.x = sol; A.g.forEach((g, k) => g.rotation.set(torce[o+k]+A.s*(k ? .087 : .044), asa[o+k]+PREGA[k]*A.s, 0)); }); };
  return { grupo, prato, asas, pose };
}
