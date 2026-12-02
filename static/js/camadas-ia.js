// STAR-39: camadas IA (fundo/meio/frente) dos imersivos da série. Ver static/css/camadas-ia.css.
// 1) Depois do 1.º quadro põe html.ci-on: só então o CSS pede as imagens do meio e da frente.
// 2) Ao rolar escreve --ci-p (0..1, progresso da página) em cada .ci; o CSS traduz em deslocamento vertical.
//    Com prefers-reduced-motion, ou com a atmosfera pausada (.xx-pausado) ou estática (.xx-estatico), não escreve nada
//    (e o CSS anula os transforms).
(() => {
  const html = document.documentElement;
  requestAnimationFrame(() => requestAnimationFrame(() => html.classList.add("ci-on")));
  const camadas = [...document.querySelectorAll(".ci")];
  if (!camadas.length) return;
  const reduzido = matchMedia("(prefers-reduced-motion: reduce)");
  const parado = () => reduzido.matches || !!document.querySelector('[class*="-pausado"],[class*="-estatico"]');
  let pendente = false;
  function atualiza() {
    pendente = false;
    if (parado()) return;
    const max = html.scrollHeight - innerHeight;
    const p = max > 0 ? Math.min(1, Math.max(0, scrollY / max)) : 0;
    for (const c of camadas) c.style.setProperty("--ci-p", p.toFixed(4));
  }
  addEventListener("scroll", () => {
    if (!pendente) { pendente = true; requestAnimationFrame(atualiza); }
  }, { passive: true });
  atualiza();
})();
