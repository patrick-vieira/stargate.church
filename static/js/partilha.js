/* partilha.js — STAR-127: «Compartilhar» e «Copiar link» do artigo. Vanilla, sem rede.
   Marcação: .sg-partilha[hidden][data-url][data-titulo][data-copiado][data-manual] com
   botões [data-acao=compartilhar|copiar], o aviso [data-aviso] (role=status) e o campo .sg-partilha__url.
   O endereço vem do servidor (o mesmo da canônica). Sem JavaScript o bloco fica escondido. */
(function () {
  'use strict';
  var caixa = document.querySelector('.sg-partilha');
  if (!caixa) return;
  var url = caixa.getAttribute('data-url');
  var titulo = caixa.getAttribute('data-titulo') || '';
  var aviso = caixa.querySelector('[data-aviso]');
  var campo = caixa.querySelector('.sg-partilha__url');
  var tempo;
  var ESPERA_ANUNCIO_MS = 30;
  var AVISO_VISIVEL_MS = 6000;

  function dizer(texto) {
    aviso.textContent = '';
    clearTimeout(tempo);
    aviso.hidden = false;
    // Limpa e preenche em seguida: o leitor de tela anuncia também a repetição.
    setTimeout(function () { aviso.textContent = texto; }, ESPERA_ANUNCIO_MS);
  }

  function mostrarEndereco() {
    campo.hidden = false;
    campo.value = url;
    campo.focus();
    campo.select();
    dizer(caixa.getAttribute('data-manual'));
  }

  function copiarTexto() {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(url);
    }
    return Promise.reject(new Error('sem área de transferência'));
  }

  function copiar() {
    return copiarTexto().then(function () {
      campo.hidden = true;
      dizer(caixa.getAttribute('data-copiado'));
      tempo = setTimeout(function () { aviso.textContent = ''; aviso.hidden = true; }, AVISO_VISIVEL_MS);
    }, mostrarEndereco);
  }

  function compartilhar() {
    if (!navigator.share) return copiar();
    return navigator.share({ title: titulo, url: url }).catch(function (erro) {
      if (erro && erro.name === 'AbortError') return;
      return copiar();
    });
  }

  caixa.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-acao]');
    if (!b) return;
    if (b.getAttribute('data-acao') === 'compartilhar') compartilhar();
    else copiar();
  });
  caixa.hidden = false;
})();
