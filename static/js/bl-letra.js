/* bl-letra: «a letra trocada», uma fita dupla em que se toca numa letra. Marcação: figure[data-bl-letra]
   com os dados em JSON {sequencia, pares, ordem, exemplo:{posicao, letra}, rotulos, quadros:[frase]};
   sem JS fica o miolo que veio do servidor. Uma posição alterada por vez. Com menos movimento ou
   «Parar movimento» (html.parado), três quadros parados. Só precisa de bl-letra.css. */
(function () {
  'use strict';
  var menos = matchMedia('(prefers-reduced-motion: reduce)');
  var copias = 0;

  function montar(figura) {
    var dados = JSON.parse(figura.getAttribute('data-bl-letra'));
    var id = 'bl-l' + (++copias), pares = dados.pares, ordem = dados.ordem, r = dados.rotulos;
    var base = dados.sequencia.split(''), n = base.length;
    var passo = n > 1 ? 240 / (n - 1) : 0;
    var XS = base.map(function (_, i) { return n > 1 ? 80 + i * passo : 200; });
    var exemplo = { i: dados.exemplo.posicao - 1, f: 0, letra: dados.exemplo.letra };
    var troca = null; /* {i, f: 0|1, letra} */
    var quadro = 0, parada = null;

    function quieto() { return menos.matches || !!figura.closest('.parado'); }
    function meia(x) { var u = Math.min(1, Math.abs(x - 200) / 170); return 120 * Math.pow(1 - Math.pow(u, 2.6), .75); }
    function fita(lado) {
      var p = [];
      for (var x = -12; x <= 412; x += 4) {
        var fora = x < 30 ? 30 - x : x > 370 ? x - 370 : 0;
        p.push(x + ',' + (fora ? 150 + lado * 30 * Math.sin(Math.PI * fora / 48) : 150 - lado * meia(x)).toFixed(1));
      }
      return 'M' + p.join(' L');
    }
    function lente() {
      var a = [], b = [];
      for (var x = 30; x <= 370; x += 5) { a.push(x + ',' + (150 - meia(x)).toFixed(1)); b.unshift(x + ',' + (150 + meia(x)).toFixed(1)); }
      return 'M' + a.concat(b).join(' L') + 'Z';
    }
    function letra(i, f) {
      if (troca && troca.i === i) return troca.f === f ? troca.letra : pares[troca.letra];
      return f ? pares[base[i]] : base[i];
    }
    function tom(i, f) { return (i + f) % 2 ? 'bl-a' : 'bl-b'; }
    function cada(fn) {
      return XS.map(function (x, i) { return fn(x, i, 0) + fn(x, i, 1); }).join('');
    }
    function marca(i, f) { return 'data-bl-i="' + i + '" data-bl-f="' + f + '"'; }

    function desenho() {
      var largura = Math.min(46, (passo || 60) * .78);
      return '<svg viewBox="0 0 400 300" aria-hidden="true"><defs><filter id="' + id + '-g" x="-5%" y="-5%" width="110%" height="110%">' +
        '<feTurbulence type="fractalNoise" baseFrequency=".09" numOctaves="2" seed="7"/><feDisplacementMap in="SourceGraphic" scale="3.2" xChannelSelector="R" yChannelSelector="G"/></filter>' +
        '<clipPath id="' + id + '-c"><path d="' + lente() + '"/></clipPath></defs><g filter="url(#' + id + '-g)">' +
        '<path class="bl-degrau" d="M2,126V174 M15,121V179 M385,121V179 M398,126V174"/><g clip-path="url(#' + id + '-c)">' +
        cada(function (x, i, f) { return '<rect class="bl-barra ' + tom(i, f) + '" ' + marca(i, f) + ' x="' + (x - largura / 2) + '" y="' + (f ? 150 : 0) + '" width="' + largura + '" height="150"/>'; }) +
        '<path class="bl-meio" d="M30,150H370"/></g>' +
        [-1, 1].map(function (lado) { return '<path class="bl-fita bl-sombra" d="' + fita(lado) + '" transform="translate(0,4)"/><path class="bl-fita" d="' + fita(lado) + '"/>'; }).join('') +
        '</g>' +
        cada(function (x, i, f) { return '<text class="bl-sinal ' + tom(i, f) + '" ' + marca(i, f) + ' x="' + x + '" y="' + (150 + (f ? 1 : -1) * meia(x) * .47 + 11) + '"></text>'; }) +
        '</svg>';
    }
    function toques() {
      return cada(function (x, i, f) {
        var h = meia(x) - 8, l = (passo || 60) - 2;
        return '<button type="button" class="bl-toque" ' + marca(i, f) + ' style="left:' + (x - l / 2) / 4 + '%;width:' + l / 4 +
          '%;top:' + (f ? 150 : 150 - h) / 3 + '%;height:' + h / 3 + '%"></button>';
      });
    }
    function linhas() {
      return '<div class="bl-linhas">' + [r.original, r.alterada].map(function (t, k) {
        return '<div class="bl-linha" data-bl-k="' + k + '"><b>' + t + '</b>' + base.map(function () { return '<span></span>'; }).join('') + '</div>';
      }).join('') + '</div>';
    }
    /* escreve as letras e marca a posição trocada no desenho e nas linhas */
    function pintar() {
      figura.querySelectorAll('.bl-barra,.bl-sinal').forEach(function (e) {
        var i = +e.getAttribute('data-bl-i'), f = +e.getAttribute('data-bl-f');
        e.classList.toggle('bl-trocada', !!troca && troca.i === i && troca.f === f);
        if (e.tagName === 'text') e.textContent = letra(i, f);
      });
      figura.querySelectorAll('.bl-linha').forEach(function (l) {
        var k = +l.getAttribute('data-bl-k');
        l.querySelectorAll('span').forEach(function (s, i) {
          s.textContent = k ? letra(i, 0) + '·' + letra(i, 1) : base[i] + '·' + pares[base[i]];
          s.classList.toggle('bl-mudou', !!troca && troca.i === i);
        });
      });
    }

    function nomear() {
      figura.querySelectorAll('.bl-toque').forEach(function (b) {
        var i = +b.getAttribute('data-bl-i'), f = +b.getAttribute('data-bl-f');
        b.setAttribute('aria-label', r.toque.replace('{pos}', i + 1).replace('{fita}', f ? r.baixo : r.cima).replace('{letra}', letra(i, f)));
      });
      figura.querySelector('.bl-voltar').setAttribute('aria-disabled', String(!troca));
    }
    function mudou(pos) {
      pintar();
      nomear();
      figura.querySelector('[role=status]').textContent = troca
        ? r.aviso.replace('{pos}', pos + 1).replace('{cima}', letra(pos, 0)).replace('{baixo}', letra(pos, 1))
        : r.original;
      var ms = parseFloat(getComputedStyle(figura).getPropertyValue('--bl-tempo')) || 350;
      figura.querySelectorAll('[data-bl-i="' + pos + '"]').forEach(function (t) {
        if (t.tagName === 'text') t.animate([{ opacity: 0, transform: 'translateY(-8px)' }, { opacity: 1, transform: 'none' }], { duration: ms, easing: 'ease-out' });
        else if (t.tagName === 'rect') t.animate([{ opacity: .25 }, { opacity: 1 }], { duration: ms, easing: 'ease-out' });
      });
    }
    function inteira() {
      troca = null;
      figura.innerHTML = '<div class="bl-quadro">' + desenho() + toques() + '</div><p class="bl-convite">' + r.convite + '</p>' + linhas() +
        '<p class="bl-pe"><span>' + r.nota + '</span><button type="button" class="bl-voltar">' + r.voltar + '</button></p>' +
        '<figcaption>' + r.legenda + '</figcaption><p class="bl-vivo" role="status"></p>';
      pintar();
      nomear();
    }

    /* quadro 0: o original; 1: uma letra trocada; 2: as duas linhas alinhadas */
    function mostrar() {
      troca = quadro ? exemplo : null;
      pintar();
      figura.querySelectorAll('.bl-linha').forEach(function (l, k) { l.hidden = quadro < 2 && k !== quadro; });
      figura.querySelector('figcaption').textContent = dados.quadros[quadro];
      figura.querySelector('.bl-passos span').textContent = r.contagem.replace('{i}', quadro + 1).replace('{n}', dados.quadros.length);
    }
    function parados() {
      quadro = 0;
      figura.innerHTML = '<div class="bl-quadro">' + desenho() + '</div>' + linhas() + '<p class="bl-pe"><span>' + r.nota + '</span></p>' +
        '<figcaption aria-live="polite"></figcaption><div class="bl-passos"><button type="button" data-bl-d="-1">' + r.anterior +
        '</button><span></span><button type="button" data-bl-d="1">' + r.proximo + '</button></div>';
      mostrar();
    }

    function escolher() {
      if (parada === quieto()) return;
      parada = quieto();
      if (parada) parados(); else inteira();
    }

    figura.addEventListener('click', function (e) {
      var b = e.target.closest('button');
      if (!b) return;
      if (b.hasAttribute('data-bl-d')) {
        var total = dados.quadros.length;
        quadro = (quadro + Number(b.getAttribute('data-bl-d')) + total) % total;
        mostrar();
      } else if (b.classList.contains('bl-toque')) {
        var i = +b.getAttribute('data-bl-i'), f = +b.getAttribute('data-bl-f');
        var nova = ordem[(ordem.indexOf(letra(i, f)) + 1) % ordem.length];
        troca = nova === (f ? pares[base[i]] : base[i]) ? null : { i: i, f: f, letra: nova };
        mudou(i);
      } else if (troca) {
        var pos = troca.i;
        troca = null;
        mudou(pos);
      }
    });
    menos.addEventListener('change', escolher);
    new MutationObserver(escolher).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    escolher();
  }

  document.querySelectorAll('figure[data-bl-letra]').forEach(montar);
}());
