// Liga uma cena à página: ao vivo (toca em laço, poucas amostras) ou parada, à espera de desenhar(t).
import { criarMotor } from "./motor.mjs";
// padrao: valores que a cena quer quando a página não pede outro, ex.: { mapa: 2048 }. A página pede com ?mapa=, ?simples e ?n= (fotos por quadro).
export async function pagina(criarCena, padrao = {}) {
  const q = new URLSearchParams(location.search), l = +(q.get("l") ?? 960), a = Math.round(l * 9 / 16);
  const canvas = document.querySelector("canvas"); const m = criarMotor({ canvas, largura: l, altura: a, amostras: +(q.get("n") ?? 6) });
  const cena = window.cena = await criarCena({ largura: l, altura: a, simples: q.has("simples"), mapa: +(q.get("mapa") ?? padrao.mapa ?? 3072) });
  window.motor = m; window.desenhar = t => m.desenhar(cena, t); const duracao = window.duracao = cena.duracao; window.info = () => m.renderer.info.render.triangles;
  window.pixels = () => { const g = m.renderer.getContext(), b = new Uint8Array(l * a * 4); g.readPixels(0, 0, l, a, g.RGBA, g.UNSIGNED_BYTE, b); return b; };
  if (!q.has("parado")) { const z = performance.now(); const passo = () => { window.desenhar(((performance.now() - z) / 1000) % duracao); requestAnimationFrame(passo); }; passo(); }
  window.pronto = true;
}
