/* bl: um fio só entra na capa principal, sai dela e segue pelas outras, sempre pelas
   bordas laterais. Os pontos vêm em data-entra/data-sai («x y x2 y2», em 800×534);
   sem eles, o fio liga as bordas na altura padrão. Sem JS a página fica inteira. */
(function () {
  'use strict';
  var PADRAO = { entra: [0, 370, 25, 370], sai: [800, 370, 775, 370] };
  var COMPRIMENTO_EMENDA = 80;
  var ALTURA_PENDURADA = 100; /* perto do alto: a capa fica pendurada */
  var ARCO = 30; /* quanto o fio sobe entre uma capa e a seguinte */
  var ALTURA_MINIATURA = 267; /* meio da capa, em 534 */
  var NS = 'http://www.w3.org/2000/svg';
  var menos = matchMedia('(prefers-reduced-motion: reduce)');
  var CHAVE = 'bl-parado';

  var copias = 0;

  function parado(raiz) { return menos.matches || !!raiz.closest('.parado'); }

  /* «altura» troca a altura padrão nas capas sem linha desenhada */
  function pontos(capa, nome, altura) {
    var v = (capa.getAttribute('data-' + nome) || '').split(' ').map(Number), p = PADRAO[nome];
    if (v.length === 4 && v.every(isFinite)) return v;
    return altura ? [p[0], altura, p[2], altura] : p;
  }

  /* lado largo: três colunas, o fio atravessa o vão entre uma capa e a seguinte */
  function largo(S, itens, base, fim) {
    var t = itens[0], d = [];
    if (!t) {
      return ['M' + S.x + ',' + S.y + ' C' + (S.x + 56) + ',' + (S.y + 56 * S.m) + ' ' + (S.x + 50) + ',' + (base + 40) + ' ' + fim + ',' + (base + 52)];
    }
    /* desce por fora da borda direita até passar da base da capa e só então varre para a
       esquerda, por cima das capas, e se enrola para entrar na primeira pela borda esquerda */
    var y = base + 40;
    d.push('M' + S.x + ',' + S.y + ' C' + (S.x + 40) + ',' + (S.y + 40 * S.m) + ' ' + (S.x + 40) + ',' + ((S.y + base) / 2) + ' ' + (S.x + 38) + ',' + (base + 8) +
      ' C' + (S.x + 36) + ',' + (base + 30) + ' ' + (S.x - 30) + ',' + y + ' ' + (S.x - 110) + ',' + y +
      ' C' + (S.x - 230) + ',' + y + ' ' + (t.x + 110) + ',' + y + ' ' + (t.x + 40) + ',' + (y + 4) +
      ' C' + (t.x - 50) + ',' + (y + 8) + ' ' + (t.x - 50) + ',' + t.e + ' ' + t.x + ',' + t.e);
    itens.forEach(function (i, k) {
      var u = itens[k - 1];
      var dentro = ' C' + (i.x + i.w * 0.4) + ',' + i.e + ' ' + (i.r - i.w * 0.4) + ',' + i.s + ' ' + i.r + ',' + i.s;
      if (!u) { d[0] += dentro; return; }
      var g = (i.x - u.r) * 0.6;
      d.push('M' + u.r + ',' + u.s + ' C' + (u.r + g) + ',' + (u.s - ARCO) + ' ' + (i.x - g) + ',' + (i.e - ARCO) + ' ' + i.x + ',' + i.e + dentro);
    });
    var z = itens[itens.length - 1];
    d.push('M' + z.r + ',' + z.s + ' C' + (z.r + 34) + ',' + (z.s - ARCO) + ' ' + (fim - 30) + ',' + (z.s + 6) + ' ' + fim + ',' + (z.s - 22));
    return d;
  }

  /* lado estreito: miniaturas alternadas. Nas pares (capa à esquerda) o fio entra pela margem
     e sai pelo vão do texto; nas ímpares, entra pelo vão e sai pela margem. Entre uma notícia
     e a seguinte ele desce ao lado da de cima e só atravessa na faixa livre. */
  function estreito(S, itens, base, fim) {
    var borda = fim - 20, limite = borda - 10, d = [], u = { r: S.x, s: S.y, fundo: base };
    function P(x, y) { return x + ',' + y; }
    itens.forEach(function (i, k) {
      var par = k % 2 === 0;
      var desce = Math.min(limite, u.r + 24); /* margem direita */
      var sobe = i.x - 22; /* margem esquerda */
      var de = u.fundo + 4, ate = i.topo - 4, faixa = ate - de;
      var c = ' C' + P(desce, u.s + (k ? 0 : (desce - u.r) * S.m)) + ' ' + P(desce, (u.s + de) / 2) + ' ' + P(desce, de) +
        ' C' + P(desce, de + faixa * 0.9) + ' ' + P(sobe, de + faixa * 0.1) + ' ' + P(sobe, ate) +
        ' C' + P(sobe, (ate + i.e) / 2) + ' ' + P(sobe, i.e) + ' ' + P(i.x, i.e);
      /* da capa à esquerda para a da direita, uma curva só pela faixa livre entre os textos */
      if (!par) {
        var meio = (de + ate) / 2 + 2, xm = (u.r + i.x) / 2;
        c = ' C' + P(u.r + 24, u.s) + ' ' + P(u.r + 8, meio - 36) + ' ' + P(xm, meio) +
          ' C' + P(2 * xm - u.r - 8, meio + 36) + ' ' + P(i.x - 26, i.e) + ' ' + P(i.x, i.e);
      }
      d.push('M' + P(u.r, u.s) + c + ' C' + P(i.x + i.w * 0.4, i.e) + ' ' + P(i.r - i.w * 0.4, i.s) + ' ' + P(i.r, i.s));
      u = i;
    });
    var saida;
    if (!itens.length) saida = ' C' + P(limite, S.y + (limite - S.x) * S.m) + ' ' + P(limite, base + 44) + ' ' + P(fim, base + 44);
    else if (itens.length % 2) {
      /* capa à esquerda: desce pelo vão e abre para a lateral já abaixo do texto */
      var yf = u.fundo + 20;
      saida = ' C' + P(u.r + 24, u.s) + ' ' + P(u.r + 10, yf - 24) + ' ' + P(u.r + 36, yf) +
        ' C' + P(u.r + 70, yf + 24) + ' ' + P((u.r + fim) / 2, yf + 2) + ' ' + P(fim, yf + 14);
    } else {
      var x = Math.min(limite, u.r + 24);
      saida = ' C' + P(x, u.s) + ' ' + P(x, (u.s + u.fundo) / 2) + ' ' + P(x, u.fundo + 4) +
        ' C' + P(x, u.fundo + 44) + ' ' + P((x + fim) / 2, u.fundo + 16) + ' ' + P(fim, u.fundo + 34);
    }
    d.push('M' + P(u.r, u.s) + saida);
    return d;
  }

  /* na emenda o fio passa, aos poucos, da espessura e da cor da linha desenhada na capa
     às do fio da página. Devolve o contorno e o eixo do degradê (da capa para fora). */
  function emenda(d, naArte, fino, grosso) {
    var n = d.match(/-?[\d.]+/g).slice(0, 8).map(Number);
    var q = naArte ? [n[6], n[7], n[4], n[5], n[2], n[3], n[0], n[1]] : n;
    function B(t, i) { return Math.pow(1 - t, 3) * q[i] + 3 * Math.pow(1 - t, 2) * t * q[2 + i] + 3 * (1 - t) * t * t * q[4 + i] + t * t * t * q[6 + i]; }
    var L = COMPRIMENTO_EMENDA, a = [], b = [], x = q[0], y = q[1], l = 0;
    for (var k = 0; k <= 200 && l <= L; k++) {
      var t = k / 200, nx = B(t, 0), ny = B(t, 1), tx = B(t + 0.001, 0) - nx, ty = B(t + 0.001, 1) - ny, m = Math.hypot(tx, ty) || 1;
      l += Math.hypot(nx - x, ny - y); x = nx; y = ny;
      var r = Math.max(0, 1 - l / L), w = (fino + (grosso - fino) * r * r * (3 - 2 * r)) / 2, ux = tx / m, uy = ty / m, av = k ? 0 : 1.5;
      a.push((x - ux * av - uy * w) + ',' + (y - uy * av + ux * w));
      b.unshift((x - ux * av + uy * w) + ',' + (y - uy * av - ux * w));
    }
    return { d: 'M' + a.join(' L') + ' L' + b.join(' L') + 'Z', eixo: { x1: q[0], y1: q[1], x2: x, y2: y } };
  }

  function montar(raiz) {
    var corpo = raiz.querySelector('.bl-fio-corpo'), svg = corpo.querySelector('.bl-fio-traco');
    var principal = corpo.querySelector('.bl-fio-principal'), topo = corpo.querySelector('.bl-fio-topo');
    var capaP = principal.querySelector('.bl-fio-capa');
    var capas = Array.prototype.slice.call(corpo.querySelectorAll('.bl-fio-pend .bl-fio-capa'));
    var feito = '', largura = 0, copia = ++copias;

    function el(nome, atributos, pai) {
      var e = document.createElementNS(NS, nome);
      Object.keys(atributos).forEach(function (k) { e.setAttribute(k, atributos[k]); });
      return (pai || svg).appendChild(e);
    }

    function fio() {
      if (!corpo.offsetWidth) return;
      var o = corpo.getBoundingClientRect(), fora = raiz.getBoundingClientRect();
      function rel(e) {
        var r = e.getBoundingClientRect();
        return { x: r.left - o.left, y: r.top - o.top, w: r.width, h: r.height, r: r.right - o.left, b: r.bottom - o.top };
      }
      var c = rel(capaP), s = c.w / 800, entra = pontos(capaP, 'entra'), sai = pontos(capaP, 'sai');
      function inc(p) { return (p[3] - p[1]) / (p[2] - p[0]); }
      var S = { x: c.x + sai[0] * s, y: c.y + sai[1] * s, m: inc(sai) };
      var larga = corpo.offsetWidth > 760, altura = larga ? ALTURA_PENDURADA : ALTURA_MINIATURA;
      var itens = capas.map(function (capa) {
        var r = rel(capa), k = r.w / 800;
        r.e = r.y + pontos(capa, 'entra', altura)[1] * k;
        r.s = r.y + pontos(capa, 'sai', altura)[1] * k;
        var li = rel(capa.closest('li'));
        r.topo = li.y;
        r.fundo = li.b;
        r.url = capa.closest('a').getAttribute('href');
        return r;
      });
      var e0 = fora.left - o.left, fim = fora.right - o.left + 20;
      var Ex = c.x + entra[0] * s, Ey = c.y + entra[1] * s, h = (Ex - e0) / 3;
      var y0 = c.y + Number(capaP.getAttribute('data-entrada') || entra[1]) * s;
      var t1 = 'M' + e0 + ',' + y0 + ' C' + (e0 + h) + ',' + y0 + ' ' + (Ex - h) + ',' + (Ey - inc(entra) * h) + ' ' + Ex + ',' + Ey;
      var trechos = (larga ? largo : estreito)(S, itens, rel(topo).b, fim);
      /* um caminho só: os trechos viram um «d» contínuo; o toque é por trecho */
      var t2 = trechos.map(function (d, k) { return k ? d.replace(/^M\S+ /, '') : d; }).join(' ');
      if (t1 + t2 === feito) return;
      feito = t1 + t2;
      svg.textContent = '';
      el('path', { 'class': 'bl-fio-linha bl-fio-t1', pathLength: 1, d: t1 });
      el('path', { 'class': 'bl-fio-linha bl-fio-t2', pathLength: 1, d: t2 });
      var grosso = Number(capaP.getAttribute('data-espessura')) * s;
      if (grosso) {
        /* por cima das linhas, para o degradê não ter a cor cheia do fio por baixo */
        var fino = parseFloat(getComputedStyle(raiz).getPropertyValue('--bl-espessura')) || 2.6;
        [emenda(t1, true, fino, grosso), emenda(trechos[0], false, fino, grosso)].forEach(function (e, n) {
          var id = 'bl-fio-grad-' + copia + '-' + n;
          var g = el('linearGradient', Object.assign({ id: id, gradientUnits: 'userSpaceOnUse' }, e.eixo));
          el('stop', { 'class': 'bl-fio-cor-arte', offset: 0.12 }, g);
          el('stop', { 'class': 'bl-fio-cor-fio', offset: 1 }, g);
          el('path', { 'class': 'bl-fio-emenda', d: e.d, fill: 'url(#' + id + ')' });
        });
      }
      var urls = [principal.getAttribute('href')].concat(itens.map(function (i) { return i.url; }));
      [t1].concat(trechos.slice(0, itens.length)).forEach(function (d, k) {
        var a = el('a', { href: urls[k], tabindex: -1 });
        el('path', { 'class': 'bl-fio-toque', d: d }, a);
      });
    }

    var botao = corpo.querySelector('.bl-fio-parar');
    function rotulo() {
      var p = document.documentElement.classList.contains('parado');
      botao.textContent = botao.getAttribute(p ? 'data-retomar' : 'data-parar');
    }
    botao.addEventListener('click', function () {
      var p = document.documentElement.classList.toggle('parado');
      raiz.classList.remove('bl-fio-desenha');
      try { localStorage.setItem(CHAVE, p ? '1' : ''); } catch (e) { /* sem armazenamento, vale só nesta visita */ }
      document.dispatchEvent(new CustomEvent('bl:movimento'));
    });
    document.addEventListener('bl:movimento', rotulo);
    botao.hidden = false;
    rotulo();

    /* na volta o fio já está desenhado: redesenhar disputaria com a capa que encolhe */
    var chegada = performance.getEntriesByType('navigation')[0];
    if (!parado(raiz) && !(chegada && chegada.type === 'back_forward')) raiz.classList.add('bl-fio-desenha');
    new ResizeObserver(function () {
      if (largura && largura !== corpo.offsetWidth) raiz.classList.remove('bl-fio-desenha');
      largura = corpo.offsetWidth;
      fio();
    }).observe(corpo);
    fio();
    if (document.fonts) document.fonts.ready.then(fio);
    addEventListener('load', fio);
    addEventListener('resize', fio);
  }

  try { if (localStorage.getItem(CHAVE)) document.documentElement.classList.add('parado'); } catch (e) { /* armazenamento bloqueado */ }
  document.querySelectorAll('[data-bl-fio]:not([data-bl-pronto])').forEach(function (raiz) {
    raiz.setAttribute('data-bl-pronto', '');
    montar(raiz);
  });
}());
