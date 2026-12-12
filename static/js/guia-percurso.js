// STAR-117: o asset existente só decora a navegação; o HTML leva a informação.
const guia = document.querySelector('[data-guia-rive]');
if (guia) iniciarGuia(guia);

function iniciarGuia(el) {
  const canvas = el.querySelector('canvas');
  const nav = el.closest('nav');
  const pausa = document.querySelector('#hb-pausa');
  const reduzido = matchMedia('(prefers-reduced-motion: reduce)');
  let instancia = null, humor = null, cor = null, visivel = false, interagiu = false;
  let carregando = false, falhou = false, encerrado = false, suspenso = false, estado = 0;
  let script = null;

  const ativo = () => visivel && !suspenso && !document.hidden && !reduzido.matches &&
    pausa?.getAttribute('aria-pressed') !== 'true';
  function sincronizar() {
    if (!instancia) return;
    if (ativo()) instancia.play(); else instancia.pause();
  }
  function mudar(valor) {
    estado = valor;
    el.dataset.estado = ['repouso', 'foco', 'ativacao'][valor];
    if (humor) humor.value = valor;
    const rgb = getComputedStyle(el).color.match(/\d+/g);
    if (cor && rgb && rgb.length >= 3) cor.value = (0xFF000000 | (+rgb[0] << 16) | (+rgb[1] << 8) | +rgb[2]) >>> 0;
  }
  function foco(evento) {
    if (evento.target.closest('a, summary')) mudar(1);
  }
  function saiu(evento) {
    if (!nav.contains(evento.relatedTarget) && !nav.contains(document.activeElement)) mudar(0);
  }
  function ativar(evento) {
    if (evento.target.closest('a')) mudar(2);
  }
  function interacao() {
    interagiu = true;
    tentar();
  }
  function carregarRuntime() {
    if (window.rive) return Promise.resolve();
    return new Promise((resolve, reject) => {
      script = document.createElement('script');
      script.src = canvas.dataset.rivJs;
      script.onload = resolve;
      script.onerror = () => reject(new Error('runtime Rive indisponível'));
      document.head.appendChild(script);
    });
  }
  async function tentar() {
    if (encerrado || falhou || carregando || instancia || !interagiu || !ativo() || document.readyState !== 'complete') return;
    carregando = true;
    try {
      await carregarRuntime();
      if (encerrado || reduzido.matches) return;
      window.rive.RuntimeLoader.setWasmUrl(canvas.dataset.rivWasm);
      await new Promise((resolve, reject) => {
        let r;
        r = new window.rive.Rive({
          src: canvas.dataset.rivSrc, canvas, autoplay: false, autoBind: true,
          stateMachines: 'State Machine 1',
          onLoad() {
            try {
              if (encerrado || reduzido.matches) { r.cleanup(); resolve(); return; }
              r.resizeDrawingSurfaceToCanvas();
              const vm = r.viewModelInstance;
              humor = vm.number('humor');
              if (!humor) throw new Error('input humor ausente');
              vm.number('era').value = 0;
              vm.number('progresso').value = 0;
              cor = vm.color('cor');
              if (!cor) throw new Error('input cor ausente');
              instancia = r;
              mudar(estado);
              el.dataset.vivo = '';
              sincronizar();
              resolve();
            } catch (erro) { r.cleanup(); reject(erro); }
          },
          onLoadError(evento) { r?.cleanup(); reject(new Error(String(evento?.data || 'asset Rive indisponível'))); },
        });
      });
    } catch (erro) {
      falhou = true;
      delete el.dataset.vivo;
      console.warn('Guia do percurso:', erro.message);
    } finally { carregando = false; }
  }
  function atualizar() { sincronizar(); tentar(); }
  const observador = new IntersectionObserver(entradas => {
    visivel = entradas.some(entrada => entrada.isIntersecting);
    atualizar();
  });
  observador.observe(el);
  const mutacao = new MutationObserver(atualizar);
  if (pausa) mutacao.observe(pausa, {attributes:true, attributeFilter:['aria-pressed']});
  nav.addEventListener('focusin', foco);
  nav.addEventListener('focusout', saiu);
  nav.addEventListener('pointerover', foco);
  nav.addEventListener('pointerout', saiu);
  nav.addEventListener('pointerdown', ativar);
  nav.addEventListener('click', ativar);
  document.addEventListener('visibilitychange', atualizar);
  reduzido.addEventListener('change', atualizar);
  window.addEventListener('load', atualizar);
  for (const evento of ['pointerdown', 'keydown', 'scroll']) window.addEventListener(evento, interacao, {passive:true});
  function aoMostrar(evento) {
    if (evento.persisted) { suspenso = false; atualizar(); }
  }
  function aoOcultar(evento) {
    if (evento.persisted) { suspenso = true; sincronizar(); return; }
    encerrado = true;
    observador.disconnect(); mutacao.disconnect();
    instancia?.cleanup(); delete el.dataset.vivo;
    nav.removeEventListener('focusin', foco); nav.removeEventListener('focusout', saiu);
    nav.removeEventListener('pointerover', foco); nav.removeEventListener('pointerout', saiu);
    nav.removeEventListener('pointerdown', ativar); nav.removeEventListener('click', ativar);
    document.removeEventListener('visibilitychange', atualizar);
    reduzido.removeEventListener('change', atualizar); window.removeEventListener('load', atualizar);
    window.removeEventListener('pagehide', aoOcultar); window.removeEventListener('pageshow', aoMostrar);
    for (const evento of ['pointerdown', 'keydown', 'scroll']) window.removeEventListener(evento, interacao);
  }
  window.addEventListener('pagehide', aoOcultar);
  window.addEventListener('pageshow', aoMostrar);
}
