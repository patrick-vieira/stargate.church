/* bl: um fio só entra na capa principal, sai dela e segue pelas outras, sempre pelas
   bordas laterais. Os pontos vêm em data-entra/data-sai («x y x2 y2», em 800×534);
   sem eles, o fio liga as bordas na altura padrão. Sem JS a página fica inteira. */
(function () {
  'use strict';
  var PADRAO = { entra: [0, 370, 25, 370], sai: [800, 370, 775, 370] };
  var NS = 'http://www.w3.org/2000/svg';
  var menos = matchMedia('(prefers-reduced-motion: reduce)');
  var CHAVE = 'bl-parado';

  function parado(raiz) { return menos.matches || !!raiz.closest('.parado'); }

  function pontos(capa, nome) {
    var v = (capa.getAttribute('data-' + nome) || '').split(' ').map(Number);
    return v.length === 4 && v.every(isFinite) ? v : PADRAO[nome];
  }

  /* lado largo: três colunas, o fio atravessa o vão entre uma capa e a seguinte */
  function largo(S, itens, base, fim) {
    var t = itens[0], d = [];
    if (!t) {
      return ['M' + S.x + ',' + S.y + ' C' + (S.x + 56) + ',' + (S.y + 56 * S.m) + ' ' + (S.x + 50) + ',' + (base + 40) + ' ' + fim + ',' + (base + 52)];
    }
    d.push('M' + S.x + ',' + S.y + ' C' + (S.x + 56) + ',' + (S.y + 56 * S.m) + ' ' + (S.x + 50) + ',' + (base + 36) + ' ' + (S.x - 130) + ',' + (base + 52) +
      ' C' + (S.x - 300) + ',' + (base + 68) + ' ' + (t.x + 220) + ',' + (base + 44) + ' ' + (t.x + 60) + ',' + (base + 52) +
      ' C' + (t.x - 44) + ',' + (base + 60) + ' ' + (t.x - 44) + ',' + t.e + ' ' + t.x + ',' + t.e);
    itens.forEach(function (i, k) {
      var u = itens[k - 1];
      var dentro = ' C' + (i.x + i.w * 0.4) + ',' + i.e + ' ' + (i.r - i.w * 0.4) + ',' + i.s + ' ' + i.r + ',' + i.s;
      if (!u) { d[0] += dentro; return; }
      var g = (i.x - u.r) * 0.6;
      d.push('M' + u.r + ',' + u.s + ' C' + (u.r + g) + ',' + u.s + ' ' + (i.x - g) + ',' + i.e + ' ' + i.x + ',' + i.e + dentro);
    });
    var z = itens[itens.length - 1];
    d.push('M' + z.r + ',' + z.s + ' C' + (z.r + 40) + ',' + z.s + ' ' + (fim - 20) + ',' + (z.s - 30) + ' ' + fim + ',' + (z.s - 16));
    return d;
  }

  /* lado estreito: capas empilhadas; o fio desce pela margem livre e cruza no vão */
  function estreito(S, itens, base, fim) {
    var x1 = S.x + 10, y1 = base, d = [];
    var saida = 'M' + S.x + ',' + S.y + ' C' + x1 + ',' + (S.y + 10 * S.m) + ' ' + x1 + ',' + S.y + ' ' + x1 + ',' + (S.y + 24) + ' L' + x1 + ',' + y1;
    itens.forEach(function (i) {
      var x2 = i.x - 14, g = i.y - y1;
      d.push(saida + ' C' + x1 + ',' + (y1 + g * 0.9) + ' ' + x2 + ',' + (y1 + g * 0.1) + ' ' + x2 + ',' + i.y +
        ' L' + x2 + ',' + (i.e - 14) + ' Q' + x2 + ',' + i.e + ' ' + i.x + ',' + i.e +
        ' C' + (i.x + i.w * 0.4) + ',' + i.e + ' ' + (i.r - i.w * 0.4) + ',' + i.s + ' ' + i.r + ',' + i.s);
      x1 = i.r + 14; y1 = i.fundo;
      saida = 'M' + i.r + ',' + i.s + ' Q' + x1 + ',' + i.s + ' ' + x1 + ',' + (i.s + 14) + ' L' + x1 + ',' + y1;
    });
    d.push(saida + ' C' + x1 + ',' + (y1 + 44) + ' ' + (fim - 60) + ',' + (y1 + 24) + ' ' + fim + ',' + (y1 + 44));
    return d;
  }

  /* na emenda o fio engrossa até a espessura da linha desenhada na capa */
  function emenda(d, naArte, fino, grosso) {
    var n = d.match(/-?[\d.]+/g).slice(0, 8).map(Number);
    var q = naArte ? [n[6], n[7], n[4], n[5], n[2], n[3], n[0], n[1]] : n;
    function B(t, i) { return Math.pow(1 - t, 3) * q[i] + 3 * Math.pow(1 - t, 2) * t * q[2 + i] + 3 * (1 - t) * t * t * q[4 + i] + t * t * t * q[6 + i]; }
    var L = 44, a = [], b = [], x = q[0], y = q[1], l = 0;
    for (var k = 0; k <= 200 && l <= L; k++) {
      var t = k / 200, nx = B(t, 0), ny = B(t, 1), tx = B(t + 0.001, 0) - nx, ty = B(t + 0.001, 1) - ny, m = Math.hypot(tx, ty) || 1;
      l += Math.hypot(nx - x, ny - y); x = nx; y = ny;
      var r = Math.max(0, 1 - l / L), w = (fino + (grosso - fino) * r * r * (3 - 2 * r)) / 2, ux = tx / m, uy = ty / m, av = k ? 0 : 1.5;
      a.push((x - ux * av - uy * w) + ',' + (y - uy * av + ux * w));
      b.unshift((x - ux * av + uy * w) + ',' + (y - uy * av - ux * w));
    }
    return 'M' + a.join(' L') + ' L' + b.join(' L') + 'Z';
  }

  function montar(raiz) {
    var corpo = raiz.querySelector('.bl-fio-corpo'), svg = corpo.querySelector('.bl-fio-traco');
    var principal = corpo.querySelector('.bl-fio-principal'), topo = corpo.querySelector('.bl-fio-topo');
    var capaP = principal.querySelector('.bl-fio-capa');
    var capas = Array.prototype.slice.call(corpo.querySelectorAll('.bl-fio-pend .bl-fio-capa'));
    var feito = '', largura = 0;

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
      var itens = capas.map(function (capa) {
        var r = rel(capa), k = r.w / 800;
        r.e = r.y + pontos(capa, 'entra')[1] * k;
        r.s = r.y + pontos(capa, 'sai')[1] * k;
        r.fundo = rel(capa.closest('li')).b;
        r.url = capa.closest('a').getAttribute('href');
        return r;
      });
      var e0 = fora.left - o.left, fim = fora.right - o.left + 20;
      var Ex = c.x + entra[0] * s, Ey = c.y + entra[1] * s, h = (Ex - e0) / 3;
      var y0 = c.y + Number(capaP.getAttribute('data-entrada') || entra[1]) * s;
      var t1 = 'M' + e0 + ',' + y0 + ' C' + (e0 + h) + ',' + y0 + ' ' + (Ex - h) + ',' + (Ey - inc(entra) * h) + ' ' + Ex + ',' + Ey;
      var trechos = (corpo.offsetWidth > 760 ? largo : estreito)(S, itens, rel(topo).b, fim);
      /* um caminho só: os trechos viram um «d» contínuo; o toque é por trecho */
      var t2 = trechos.map(function (d, k) { return k ? d.replace(/^M\S+ /, '') : d; }).join(' ');
      if (t1 + t2 === feito) return;
      feito = t1 + t2;
      svg.textContent = '';
      var grosso = Number(capaP.getAttribute('data-espessura')) * s;
      if (grosso) {
        var fino = parseFloat(getComputedStyle(raiz).getPropertyValue('--bl-espessura')) || 2.6;
        el('path', { 'class': 'bl-fio-emenda', d: emenda(t1, true, fino, grosso) });
        el('path', { 'class': 'bl-fio-emenda', d: emenda(trechos[0], false, fino, grosso) });
      }
      el('path', { 'class': 'bl-fio-linha bl-fio-t1', pathLength: 1, d: t1 });
      el('path', { 'class': 'bl-fio-linha bl-fio-t2', pathLength: 1, d: t2 });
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
      botao.setAttribute('aria-pressed', p);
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

    if (!parado(raiz)) raiz.classList.add('bl-fio-desenha');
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
