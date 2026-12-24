/* STAR-76: os eventos nativos preservam links, histórico e navegação sem JS. */
(function () {
  'use strict';
  // Uma navegação interrompida pode rejeitar qualquer uma das três promessas.
  function tratarTransicao(vt) {
    if (!vt) return;
    function rejeicao(erro) {
      if (erro && (erro.name === 'AbortError' || erro.name === 'InvalidStateError' ||
          /skipped/i.test(erro.message || String(erro)))) return;
      console.error('Falha na transição de página:', erro);
    }
    vt.ready.catch(rejeicao);
    vt.updateCallbackDone.catch(rejeicao);
    vt.finished.catch(rejeicao);
  }
  var html = document.documentElement;
  var movimento = window.matchMedia('(prefers-reduced-motion: reduce)');
  function ativa() {
    return html.dataset.envelope === 'base' && html.dataset.estilo === '3' &&
      !movimento.matches && !html.classList.contains('sem-vt');
  }
  if (!('PageSwapEvent' in window) || !('PageRevealEvent' in window)) return;

  function preparar() {
    if (!ativa() || document.querySelector('.sg-viagem-estrelas')) return;
    var estrelas = document.createElement('div');
    estrelas.className = 'sg-viagem-estrelas';
    estrelas.setAttribute('aria-hidden', 'true');
    estrelas.setAttribute('data-bl-passagem-cede', '');
    // Distribuição determinística: as duas páginas fotografam o mesmo céu.
    for (var i = 0; i < 48; i++) {
      var estrela = document.createElement('i');
      var angulo = i * 137.508;
      var raio = 12 + (i * 17 % 60);
      estrela.style.setProperty('--angulo', angulo + 'deg');
      estrela.style.setProperty('--raio', raio + 'vmax');
      estrelas.appendChild(estrela);
    }
    document.body.appendChild(estrelas);
  }
  document.addEventListener('DOMContentLoaded', preparar);
  window.addEventListener('pageswap', function (evento) {
    tratarTransicao(evento.viewTransition);
    if (!ativa() || !evento.viewTransition) return;
    // Sem types, fica a transição padrão já existente.
    if (evento.viewTransition.types) evento.viewTransition.types.add('viagem-estrelas');
  });
  window.addEventListener('pagereveal', function (evento) {
    tratarTransicao(evento.viewTransition);
    if (!ativa() || !evento.viewTransition) return;
    preparar();
    if (evento.viewTransition.types) evento.viewTransition.types.add('viagem-estrelas');
  });
}());
