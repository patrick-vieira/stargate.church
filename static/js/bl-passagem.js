/* bl: a passagem «a capa cresce». Marcação: a[data-bl-passagem] com [data-bl-passagem-capa]
   dentro, na página de saída; [data-bl-passagem="alto"] na capa do alto da página de chegada.
   Não intercepta cliques nem busca páginas: sem o recurso, o link abre como sempre.
   Com «parar movimento» (html.parado) ou movimento reduzido, a troca é direta. */
(function () {
  'use strict';
  var NOME = 'bl-passagem', PARADO = 'bl-parado', ORIGEM = 'bl-passagem-de:', TAMANHO = 'bl-passagem-tam:';
  var html = document.documentElement;
  var menos = matchMedia('(prefers-reduced-motion: reduce)');

  function memoria(area, chave, valor) {
    try {
      var s = window[area];
      if (valor === undefined) return s.getItem(chave);
      if (valor === null) s.removeItem(chave); else s.setItem(chave, valor);
    } catch (e) { /* armazenamento bloqueado: segue sem passagem */ }
    return null;
  }
  /* valor estranho no armazenamento vale como «sem passagem» */
  function lerJson(chave) {
    try { return JSON.parse(memoria('sessionStorage', chave) || 'null'); } catch (e) { return null; }
  }
  /* a página restaurada acompanha a escolha feita nas outras; com o armazenamento bloqueado, fica como está */
  function sincronizar() {
    var marca;
    try { marca = !!localStorage.getItem(PARADO); } catch (e) { return; }
    if (marca === html.classList.contains('parado')) return;
    html.classList.toggle('parado', marca);
    document.dispatchEvent(new CustomEvent('bl:movimento'));
  }
  function quieto() { return menos.matches || html.classList.contains('parado'); }

  function limpar() {
    html.classList.remove('bl-passagem-indo');
    document.querySelectorAll('[data-bl-passagem-capa],[data-bl-passagem="alto"]').forEach(function (e) {
      e.style.viewTransitionName = '';
    });
  }
  function naTela(e) {
    if (!e) return null;
    var r = e.getBoundingClientRect();
    return r.width && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth ? e : null;
  }
  function alto() { return document.querySelector('[data-bl-passagem="alto"]'); }
  function medir(e) { var r = e.getBoundingClientRect(); return [r.width, r.height]; }
  /* na volta, há motor que revela a página antes das colunas: o cartão fora da medida fica sem nome */
  function mesmoTamanho(e, antes) {
    return !!antes && medir(e).every(function (v, i) { return Math.abs(v - antes[i]) <= antes[i] / 10; });
  }
  /* a capa, na tela, do link que leva a este caminho */
  function capaDe(caminho) {
    var links = document.querySelectorAll('a[data-bl-passagem]');
    for (var i = 0; i < links.length; i++) {
      var u = new URL(links[i].href);
      if (u.origin !== location.origin || u.pathname !== caminho) continue;
      var capa = naTela(links[i].querySelector('[data-bl-passagem-capa]'));
      if (capa) return capa;
    }
    return null;
  }
  /* a capa fica no lugar das outras transições da página */
  function assumir(vt, capa) {
    html.classList.add('bl-passagem-indo');
    if (vt.types) { vt.types.clear(); vt.types.add(NOME); }
    if (capa) capa.style.viewTransitionName = NOME;
    vt.finished.then(limpar, limpar);
  }
  function dispensar(vt) {
    vt.ready.catch(function () { /* interrompida de propósito */ });
    vt.skipTransition();
  }

  sincronizar();

  addEventListener('pageswap', function (evento) {
    limpar();
    memoria('sessionStorage', NOME, null);
    var vt = evento.viewTransition, ida = evento.activation;
    if (!vt) return;
    if (quieto()) return dispensar(vt);
    if (!ida || !ida.entry) return;
    var destino = new URL(ida.entry.url);
    if (destino.origin !== location.origin || destino.pathname === location.pathname) return;
    var volta = ida.navigationType === 'traverse' && !!ida.from && ida.entry.index < ida.from.index &&
      memoria('sessionStorage', ORIGEM + location.pathname) === destino.pathname;
    var capa = volta ? naTela(alto()) : capaDe(destino.pathname);
    if (!capa) return;
    assumir(vt, capa);
    memoria('sessionStorage', NOME, JSON.stringify({ de: location.pathname, para: destino.pathname, volta: volta, tam: volta ? null : medir(capa) }));
  });

  addEventListener('pagereveal', function (evento) {
    limpar();
    sincronizar();
    var nota = lerJson(NOME);
    memoria('sessionStorage', NOME, null);
    var vt = evento.viewTransition;
    if (!vt) return;
    if (quieto()) return dispensar(vt);
    if (!nota || nota.para !== location.pathname) return;
    if (!nota.volta) {
      memoria('sessionStorage', ORIGEM + location.pathname, nota.de);
      memoria('sessionStorage', TAMANHO + location.pathname, JSON.stringify(nota.tam));
      return assumir(vt, alto());
    }
    var capa = capaDe(nota.de);
    if (capa && !mesmoTamanho(capa, lerJson(TAMANHO + nota.de))) return;
    assumir(vt, capa);
  });
  addEventListener('pageshow', sincronizar);
}());
