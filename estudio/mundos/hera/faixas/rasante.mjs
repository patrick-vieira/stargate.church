// A rota do voo rasante (a mesma direção da cena da cratera), com altura à escolha. Gravar: node mundos/hera/faixas/gravar-rasante.mjs
import { terra } from "../campo.mjs";
const G = Math.PI/180, FI = 207*G, dir = a => [Math.sin(a*G)*Math.cos(FI),Math.sin(a*G)*Math.sin(FI),Math.cos(a*G)], I0 = 44, cru = Array.from({ length: 70 }, (_, i) => terra(dir(I0+i),true,1)), alto = cru.map((_, i) => Math.max(...cru.slice(Math.max(0,i-2),i+3))), liso = alto.map((_, i) => { let s = 0, w = 0; for (let k = -9; k <= 9; k++) { const g = Math.exp(-k*k/22); s += alto[Math.min(69,Math.max(0,i+k))]*g; w += g; } return s/w; });
// ângulo em graus a partir do meio da cratera; altura em unidades acima do chão alisado
export const rasante = (ang, altura) => { const x = Math.min(68.999,Math.max(0,ang-I0)), i = Math.floor(x), r = liso[i]+(liso[i+1]-liso[i])*(x-i)+altura; return dir(ang).map(v => v*r); };
