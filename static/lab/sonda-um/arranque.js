// Carrega a cena só quando o palco está perto da tela. Sem WebGL, fica a imagem parada.
(() => {
  const palco = document.querySelector("[data-palco]");
  if (!palco || !("IntersectionObserver" in window)) return;
  const semCena = () => { palco.dataset.estado = "parada"; };
  const olheiro = new IntersectionObserver((entradas) => {
    if (!entradas.some((e) => e.isIntersecting)) return;
    olheiro.disconnect();
    const tela = document.createElement("canvas");
    if (!tela.getContext("webgl2")) return semCena();
    import(palco.dataset.cena).then((m) => m.iniciar(palco)).catch((erro) => { console.warn(erro); semCena(); });
  }, { rootMargin: "300px" });
  olheiro.observe(palco);
})();
