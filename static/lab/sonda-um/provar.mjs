// Prova da página. Uso: ESTUDIO_NAVEGADOR=… ESTUDIO_PUPPETEER=… node provar.mjs <url> <pasta de saída>
// Com FOTO=<arquivo.webp>, só grava as imagens paradas (a larga, <arquivo>-media.webp e <arquivo>-estreita.webp) a partir da própria cena.
import { writeFileSync } from "node:fs";
import { abrir } from "../../../estudio/motor/navegador.mjs";
const [url, pasta] = process.argv.slice(2), saida = [], erros = [];
const diz = (t) => { saida.push(t); console.log(t); };
let falhas = 0;
const confere = (nome, ok, dado) => { if (!ok) { falhas++; process.exitCode = 1; } diz(`${ok ? "OK" : "FALHOU"} · ${nome} · ${dado}`); };
const mede = (p, id) => p.$eval("[data-palco]", (e, id) => {
  const r = e.getBoundingClientRect(), k = document.querySelector("[data-cartao]");
  const c = k.hidden ? null : k.getBoundingClientRect(), b = e.sonda.caixa(id);
  const cabe = b.x0 >= r.left && b.x1 <= r.right && b.y0 >= r.top && b.y1 <= r.bottom;
  const cruza = !!c && b.x0 < c.right && b.x1 > c.left && b.y0 < c.bottom && b.y1 > c.top;
  return { cabe, cruza, dado: `caixa ${[b.x0 - r.left, b.y0 - r.top, b.x1 - r.left, b.y1 - r.top].map(Math.round).join(",")} na cena ${Math.round(r.width)}x${Math.round(r.height)}` };
}, id);
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const nav = await abrir();
async function pagina(w, h, { toque = false, calmo = false, js = true, semGl = false } = {}) {
  const p = await nav.newPage();
  p.on("console", (m) => { if (m.type() === "error" || m.type() === "warn") erros.push(`${w}: ${m.text()}`); });
  p.on("pageerror", (e) => erros.push(`${w}: ${e.message}`));
  await p.setViewport({ width: w, height: h, hasTouch: toque, isMobile: toque && w < 500, deviceScaleFactor: toque ? 2 : 1 });
  await p.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: calmo ? "reduce" : "no-preference" }]);
  await p.setJavaScriptEnabled(js);
  if (semGl) await p.evaluateOnNewDocument(() => { HTMLCanvasElement.prototype.getContext = () => null; });
  await p.goto(url, { waitUntil: "networkidle0" });
  if (js && !semGl) { await p.waitForSelector("[data-estado=viva]", { timeout: 60000 }); await espera(900); }
  return p;
}
const ang = (p) => p.$eval("[data-palco]", (e) => e.sonda.angulo());
const fmt = (a) => `giro ${a.giro.toFixed(2)} tombo ${a.tomba.toFixed(2)}`;
const caixa = (p) => p.$eval("[data-palco]", (e) => { e.scrollIntoView({ block: "center" }); const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; });
async function dedo(p, x, y, dx, dy) {
  const t = await p.touchscreen.touchStart(x, y);
  for (let i = 1; i <= 12; i++) { await t.move(x + dx * i / 12, y + dy * i / 12); await espera(16); }
  await t.end(); await espera(500);
}
async function ritmo(p) {
  const c = await caixa(p), x = c.x + c.w / 2, y = c.y + c.h * .6;
  await p.mouse.move(x, y); await p.mouse.down();
  await p.evaluate(() => { window.q = []; let a = performance.now(); window.f = true; const l = (t) => { window.q.push(t - a); a = t; if (window.f) requestAnimationFrame(l); }; requestAnimationFrame(l); });
  const fim = Date.now() + 10000;
  for (let i = 0; Date.now() < fim; i++) { await p.mouse.move(x + Math.sin(i / 12) * c.w * .35, y + Math.sin(i / 30) * 40); await espera(16); }
  await p.mouse.up();
  return p.evaluate(() => { window.f = false; const q = window.q.slice(1).sort((a, b) => a - b); return `${(1000 * q.length / q.reduce((s, v) => s + v, 0)).toFixed(1)} q/s (quadro p95 ${q[Math.floor(q.length * .95)].toFixed(1)} ms)`; });
}

const rotuloLivre = (p) => p.$eval("[data-palco]", (e) => {
  const botao = e.querySelector("[data-ponto=antena]"), r = botao.querySelector(".rotulo").getBoundingClientRect(), b = e.sonda.caixa("antena"), c = e.getBoundingClientRect();
  const visto = !botao.classList.contains("atras") && r.width > 0, dentro = r.left >= c.left && r.right <= c.right && r.top >= c.top && r.bottom <= c.bottom;
  const cruza = r.left < b.x1 && r.right > b.x0 && r.top < b.y1 && r.bottom > b.y0;
  return { ok: visto && dentro && !cruza, dado: `visto ${visto}, dentro ${dentro}, cruza ${cruza}, lado ${botao.classList.contains("esq") ? "esquerda" : botao.classList.contains("baixo") ? "abaixo" : "direita"}` };
});
// Caixa da sonda na imagem parada: a maior mancha opaca do arquivo, levada para onde o CSS a desenha.
const caixaParada = (p) => p.$eval("[data-palco]", async (e) => {
  const img = e.querySelector("img"); await img.decode();
  const W = img.naturalWidth, H = img.naturalHeight, c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d"); g.drawImage(img, 0, 0, W, H);
  const px = g.getImageData(0, 0, W, H).data, visto = new Uint8Array(W * H);
  let maior = { n: 0 };
  for (let i = 0; i < W * H; i++) {
    if (visto[i] || px[i * 4 + 3] < 128) continue;
    const m = { n: 0, x0: W, y0: H, x1: 0, y1: 0 }, fila = [i]; visto[i] = 1;
    while (fila.length) {
      const k = fila.pop(), x = k % W, y = (k - x) / W; m.n++;
      m.x0 = Math.min(m.x0, x); m.y0 = Math.min(m.y0, y); m.x1 = Math.max(m.x1, x + 1); m.y1 = Math.max(m.y1, y + 1);
      for (const v of [x > 0 ? k - 1 : -1, x < W - 1 ? k + 1 : -1, k - W, k + W]) if (v >= 0 && v < W * H && !visto[v] && px[v * 4 + 3] >= 128) { visto[v] = 1; fila.push(v); }
    }
    if (m.n > maior.n) maior = m;
  }
  const r = img.getBoundingClientRect(), k = Math.min(r.width / W, r.height / H), x = r.x + (r.width - W * k) / 2, y = r.y + (r.height - H * k) / 2;
  return { x0: x + maior.x0 * k, y0: y + maior.y0 * k, x1: x + maior.x1 * k, y1: y + maior.y1 * k };
});
// Perda do WebGL, erro na montagem e aba oculta, a 1440 e a 390.
async function quedas() {
  // Conta os desenhos do WebGL2 (palco.sonda some ao encerrar) e dispara «quando» no primeiro uso de «metodo».
  async function contada(w, h, toque, { metodo = null, quando = null } = {}) {
    const ctx = await nav.createBrowserContext(), p = await ctx.newPage(), erros = [];
    p.on("console", (m) => { if (["error", "warn"].includes(m.type()) || /Context Lost/.test(m.text())) erros.push(m.text()); });
    p.on("pageerror", (e) => erros.push(e.message));
    await p.setViewport({ width: w, height: h, hasTouch: toque, isMobile: toque, deviceScaleFactor: toque ? 2 : 1 });
    await p.evaluateOnNewDocument((metodo, quando) => {
      window.desenhos = 0; window.oculta = false; window.disparou = false;
      Object.defineProperty(document, "hidden", { get: () => window.oculta });
      Object.defineProperty(document, "visibilityState", { get: () => (window.oculta ? "hidden" : "visible") });
      window.ocultar = (v) => { window.oculta = v; document.dispatchEvent(new Event("visibilitychange")); };
      window.perder = () => document.querySelector("[data-palco] canvas").getContext("webgl2").getExtension("WEBGL_lose_context").loseContext();
      const g = WebGL2RenderingContext.prototype;
      for (const n of ["drawElements", "drawArrays", "drawElementsInstanced", "drawArraysInstanced"]) {
        const f = g[n]; g[n] = function (...a) { window.desenhos++; return f.apply(this, a); };
      }
      window.criados = []; window.apagados = new Set();
      const cria = g.createFramebuffer, apaga = g.deleteFramebuffer;
      g.createFramebuffer = function () { const b = cria.call(this); window.criados.push(b); return b; };
      g.deleteFramebuffer = function (b) { window.apagados.add(b); return apaga.call(this, b); };
      // o primeiro programa ligado depois de criado o alvo de desenho dá erro
      if (quando === "erro no alvo") {
        const liga = g.linkProgram;
        g.linkProgram = function (p) {
          if (!window.disparou && window.criados.length) { window.disparou = true; throw new Error("erro de prova na montagem"); }
          return liga.call(this, p);
        };
      }
      // finge a compilação paralela, para a consulta ao programa rejeitar a promessa de compileAsync
      if (quando === "rejeitar") {
        const extensao = g.getExtension, consulta = g.getProgramParameter;
        g.getExtension = function (n) { return n === "KHR_parallel_shader_compile" ? {} : extensao.call(this, n); };
        g.getProgramParameter = function (p, n) {
          if (n !== 0x91b1) return consulta.call(this, p, n);
          if (!window.disparou && window.criados.length) { window.disparou = true; throw new Error("erro de prova na compilação"); }
          return true;
        };
      }
      // erro no primeiro desenho depois de criados os três alvos: as sombras já existem
      if (quando === "erro nas sombras") {
        for (const n of ["drawElements", "drawArrays", "drawElementsInstanced", "drawArraysInstanced"]) {
          const f = g[n]; g[n] = function (...a) {
            if (!window.disparou && window.criados.length >= 3) { window.disparou = true; throw new Error("erro de prova na montagem"); }
            return f.apply(this, a);
          };
        }
      }
      // cada alvo de desenho que recebe dispose; o mapa de importação só existe com a página lida
      window.soltos = new Set();
      addEventListener("DOMContentLoaded", async () => {
        const alvo = (await import("three")).WebGLRenderTarget.prototype, solta = alvo.dispose;
        alvo.dispose = function () { window.soltos.add(this); return solta.call(this); };
      });
      if (!metodo) return;
      const f = g[metodo];
      g[metodo] = function (...a) {
        const r = f.apply(this, a);
        if (!window.disparou) {
          window.disparou = true;
          if (quando === "perder") window.perder();
          if (quando === "ocultar") window.ocultar(true);
          if (quando === "erro") throw new Error("erro de prova na montagem");
        }
        return r;
      };
    }, metodo, quando);
    await p.goto(url, { waitUntil: "networkidle0" });
    return { p, erros, fechar: () => ctx.close() };
  }
  const ficaViva = (p) => p.waitForSelector("[data-estado=viva]", { timeout: 60000 });
  const conta = (p) => p.evaluate(() => window.desenhos);
  const estado = (p) => p.evaluate(() => {
    const visto = (e) => e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && e.getBoundingClientRect().width > 0;
    return {
      estado: document.querySelector("[data-palco]").dataset.estado ?? "nenhum",
      cartao: visto(document.querySelector("[data-cartao]")),
      imagem: visto(document.querySelector(".palco img")),
      textos: [...document.querySelectorAll("main li p:not(.fonte)")].filter(visto).length,
      controles: [...document.querySelectorAll(".ponto, [data-ver], [data-cartao] button")].filter(visto).length,
      abertos: document.querySelectorAll("[aria-expanded=true]").length,
    };
  });
  const parada = (s) => s.estado === "parada" && !s.cartao && s.imagem && s.textos === 3 && s.controles === 0 && s.abertos === 0;
  // Rola para fora e volta, e troca a visibilidade: nada pode voltar a desenhar.
  async function semLaco(p) {
    await espera(500);
    const antes = await conta(p);
    await p.evaluate(() => scrollTo(0, document.body.scrollHeight)); await espera(700);
    await p.evaluate(() => scrollTo(0, 0)); await espera(700);
    await p.evaluate(() => window.ocultar(true)); await espera(500);
    await p.evaluate(() => window.ocultar(false)); await espera(1000);
    const depois = await conta(p);
    return { ok: depois === antes, dado: `desenhos ${antes} -> ${depois}` };
  }
  // Aceitos: o aviso do Three.js de contexto perdido e o da extensão que falta nesta placa, que sai em toda carga.
  const sobra = (erros) => erros.filter((t) => t !== "THREE.WebGLRenderer: Context Lost." && !t.includes("KHR_parallel_shader_compile"));

  // Os alvos soltos e os mapas que LUZP ainda segura.
  const sombras = (p) => p.evaluate(async () => {
    const cena = new URL(document.querySelector("[data-palco]").dataset.cena, location.href);
    const { LUZP } = await import(new URL("materia.js", cena).href);
    return { alvos: window.soltos.size, k: LUZP.kMapa.value === null, c: LUZP.cMapa.value === null };
  });
  const semSombra = (s) => s.alvos === 3 && s.k && s.c;

  for (const [w, h, toque] of [[1440, 900, false], [390, 844, true]]) {
    diz(`\n== ${w}px ==`);
    const toca = (p, s) => (toque ? p.tap(s) : p.click(s));
    {
      const { p, erros, fechar } = await contada(w, h, toque);
      await ficaViva(p); await espera(900);
      await toca(p, "[data-ver=asas]"); await espera(1500);
      const aberto = await estado(p), n = await conta(p);
      await p.evaluate(() => window.perder()); await espera(800);
      const s = await estado(p), l = await semLaco(p);
      confere("perda com o cartão aberto: ficam a imagem parada e os três textos", aberto.cartao && n > 0 && parada(s), `antes: cartão ${aberto.cartao}, desenhos ${n}; depois ${JSON.stringify(s)}`);
      confere("perda com o cartão aberto: nada volta a desenhar", l.ok, l.dado);
      confere("perda com o cartão aberto: console limpo", sobra(erros).length === 0, sobra(erros).join(" / ") || "limpo");
      await fechar();
    }
    for (const [nome, quando] of [["perda com a cena pronta", null], ["erro depois de criadas as sombras", "erro nas sombras"]]) {
      const { p, erros, fechar } = await contada(w, h, toque, { quando });
      let antes = "";
      if (quando) await p.waitForFunction(() => window.disparou, { timeout: 60000 });
      else {
        await ficaViva(p); await espera(900);
        const v = await sombras(p); antes = `antes: alvos soltos ${v.alvos}, mapas nulos ${v.k}/${v.c}; `;
        confere(`${nome}: os dois mapas de sombra estão em uso antes`, !v.k && !v.c, antes);
        await p.evaluate(() => window.perder());
      }
      await espera(4000);
      const m = await sombras(p), s = await estado(p), l = await semLaco(p), resto = sobra(erros).filter((t) => !(quando && /erro de prova/.test(t)));
      confere(`${nome}: os três alvos recebem dispose e LUZP solta os mapas`, semSombra(m), `${antes}alvos soltos ${m.alvos}, mapas nulos ${m.k}/${m.c}`);
      confere(`${nome}: ficam a imagem parada e os três textos`, parada(s), JSON.stringify(s));
      confere(`${nome}: nada volta a desenhar`, l.ok, l.dado);
      confere(`${nome}: console limpo`, resto.length === 0, resto.join(" / ") || "limpo");
      await fechar();
    }
    for (const [nome, metodo, quando] of [["perda antes da compilação", "texStorage2D", "perder"], ["perda durante a compilação", "linkProgram", "perder"], ["erro no meio da montagem", "linkProgram", "erro"]]) {
      const { p, erros, fechar } = await contada(w, h, toque, { metodo, quando });
      await p.waitForFunction(() => window.disparou, { timeout: 60000 }); await espera(4000);
      const s = await estado(p), l = await semLaco(p), resto = sobra(erros).filter((t) => !(quando === "erro" && /erro de prova/.test(t)));
      confere(`${nome}: ficam a imagem parada e os três textos`, parada(s), JSON.stringify(s));
      confere(`${nome}: nada volta a desenhar`, l.ok, l.dado);
      confere(`${nome}: console limpo`, resto.length === 0, resto.join(" / ") || "limpo");
      await fechar();
    }
    for (const [nome, quando] of [["erro depois de criado o alvo", "erro no alvo"], ["compilação rejeitada", "rejeitar"]]) {
      const { p, erros, fechar } = await contada(w, h, toque, { quando });
      await p.waitForFunction(() => window.disparou, { timeout: 60000 }); await espera(4000);
      const s = await estado(p), l = await semLaco(p), resto = sobra(erros).filter((t) => !/erro de prova/.test(t));
      const b = await p.evaluate(() => ({ criados: window.criados.length, apagados: window.criados.filter((f) => window.apagados.has(f)).length }));
      confere(`${nome}: todo framebuffer criado é apagado`, b.criados > 0 && b.apagados === b.criados, `criados ${b.criados}, apagados ${b.apagados}`);
      confere(`${nome}: ficam a imagem parada e os três textos`, parada(s), JSON.stringify(s));
      confere(`${nome}: nada volta a desenhar`, l.ok, l.dado);
      confere(`${nome}: console limpo`, resto.length === 0, resto.join(" / ") || "limpo");
      await fechar();
    }
    for (const [nome, metodo] of [["aba oculta antes da compilação", "texStorage2D"], ["aba oculta durante a compilação", "linkProgram"]]) {
      const { p, erros, fechar } = await contada(w, h, toque, { metodo, quando: "ocultar" });
      await p.waitForFunction(() => window.disparou, { timeout: 60000 }); await espera(500);
      const a = await conta(p); await espera(4000); const b = await conta(p), s = await estado(p);
      confere(`${nome}: nenhum quadro enquanto oculta`, a === b && a === 0 && s.estado !== "viva" && s.estado !== "parada", `desenhos ${a} -> ${b}, estado ${s.estado}`);
      await p.evaluate(() => window.ocultar(false));
      try {
        await ficaViva(p); await espera(900);
        await toca(p, "[data-ver=asas]"); await espera(1500);
        const aberto = (await estado(p)).cartao, n = await conta(p);
        await toca(p, "[data-fechar]"); await espera(800);
        const fechado = !(await estado(p)).cartao;
        confere(`${nome}: ao voltar, a cena vive e um ponto abre e fecha`, aberto && fechado && n > 0, `aberto ${aberto}, fechado ${fechado}, desenhos ${n}`);
      } catch (e) { confere(`${nome}: ao voltar, a cena vive e um ponto abre e fecha`, false, e.message); }
      confere(`${nome}: console limpo`, sobra(erros).length === 0, sobra(erros).join(" / ") || "limpo");
      await fechar();
    }
  }
}
// Gestos e foco: um ponteiro por vez, captura perdida, arrasto a partir de um ponto e a volta do foco ao fechar.
async function gestos() {
  const PONTOS = ["antena", "instrumentos", "asas"];
  const aberto = (p) => p.$eval("[data-cartao]", (e) => !e.hidden);
  const centro = (p, s) => p.$eval(s, (e) => { const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
  async function nova(w, h, toque) { const p = await pagina(w, h, { toque }); await caixa(p); await espera(300); return p; }
  async function arrastar(p, toque, de, dx, passos = 8) {
    if (toque) {
      const t = await p.touchscreen.touchStart(de.x, de.y);
      for (let i = 1; i <= passos; i++) { await t.move(de.x + dx * i / passos, de.y); await espera(16); }
      await espera(120); await t.end();
    } else {
      await p.mouse.move(de.x, de.y); await p.mouse.down();
      for (let i = 1; i <= passos; i++) { await p.mouse.move(de.x + dx * i / passos, de.y); await espera(16); }
      await espera(120); await p.mouse.up();
    }
  }
  diz("\n== gestos: dois dedos a 390 ==");
  {
    const p = await nova(390, 844, true), c = await caixa(p), y = c.y + c.h * .8;
    await p.evaluate(() => { window.ids = new Set(); addEventListener("pointerdown", (e) => window.ids.add(e.pointerId), true); });
    const um = await p.touchscreen.touchStart(c.x + 40, y);
    for (let i = 1; i <= 6; i++) { await um.move(c.x + 40 + i * 10, y); await espera(16); }
    const dois = await p.touchscreen.touchStart(c.x + c.w - 40, c.y + 40); await espera(60); await dois.end(); await espera(60);
    const a = (await ang(p)).giro;
    for (let i = 1; i <= 12; i++) { await um.move(c.x + 100 + i * 10, y); await espera(16); }
    await espera(120); const b = (await ang(p)).giro; await um.end();
    const n = await p.evaluate(() => window.ids.size), esperado = 120 * Math.PI / c.w;
    confere("o segundo dedo encosta e levanta, e o primeiro continua girando", n === 2 && Math.abs(b - a - esperado) < .08, `ponteiros ${n}; giro depois do segundo ${(b - a).toFixed(2)} rad (esperado ${esperado.toFixed(2)})`);
    await p.close();
  }
  diz("\n== gestos: captura perdida a 1440 ==");
  {
    const p = await nova(1440, 900, false), c = await caixa(p), x = c.x + c.w * .3, y = c.y + c.h * .8;
    await p.$eval("[data-palco]", (e) => e.addEventListener("pointerdown", (ev) => { window.id = ev.pointerId; }));
    const g0 = (await ang(p)).giro;
    await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x + 150, y, { steps: 8 });
    const a = (await ang(p)).giro;
    await p.$eval("[data-palco]", (e) => e.releasePointerCapture(window.id));
    await p.mouse.move(x + 350, y, { steps: 8 }); await espera(600);
    const b = (await ang(p)).giro; await p.mouse.up();
    confere("captura perdida sem soltar: o movimento seguinte não gira", a - g0 > .2 && Math.abs(b - a) < .01, `antes da perda ${(a - g0).toFixed(2)} rad, depois ${(b - a).toFixed(3)} rad`);
    await p.close();
  }
  for (const [w, h, toque] of [[1440, 900, false], [390, 844, true]]) {
    diz(`\n== gestos a partir do ponto, ${w}px ==`);
    for (const id of PONTOS) {
      for (const dx of [3, 8, 30]) {
        const p = await nova(w, h, toque), g0 = (await ang(p)).giro;
        await arrastar(p, toque, await centro(p, `.ponto[data-ponto=${id}]`), dx);
        const logo = (await ang(p)).giro, abriu = await aberto(p);
        if (dx === 3) confere(`${id}: gesto de 3 px no ponto abre`, abriu, `aberto ${abriu}`);
        else confere(`${id}: gesto de ${dx} px no ponto gira e não abre`, !abriu && logo - g0 > .5 * dx * Math.PI / w, `aberto ${abriu}, giro ${(logo - g0).toFixed(3)} rad`);
        await p.close();
      }
      for (const tecla of ["Enter", "Space"]) {
        const p = await nova(w, h, toque);
        // depois de um arrasto, o teclado continua abrindo
        await arrastar(p, toque, await centro(p, `.ponto[data-ponto=${id}]`), 8); await espera(1500);
        await p.focus(`[data-ver=${id}]`); await p.focus(`.ponto[data-ponto=${id}]`);
        const havia = await p.evaluate((id) => document.activeElement.dataset.ponto === id, id);
        await p.keyboard.press(tecla); await espera(300);
        const abriu = await aberto(p);
        confere(`${id}: ${tecla} abre`, havia && abriu, `foco no ponto ${havia}, aberto ${abriu}`);
        await p.close();
      }
    }
    diz(`\n== foco ao fechar, ${w}px ==`);
    for (const id of PONTOS) for (const graus of [0, 180]) for (const como of ["Esc", "botão"]) {
      const p = await nova(w, h, toque);
      await p.focus(`.ponto[data-ponto=${id}]`); await p.keyboard.press("Enter"); await espera(1500);
      if (graus) {
        const c = await caixa(p);
        await arrastar(p, toque, { x: c.x + 2, y: c.y + c.h * .12 }, c.w - 4, 24); await espera(400);
      }
      if (como === "Esc") await p.keyboard.press("Escape");
      else { await p.focus("[data-fechar]"); await p.keyboard.press("Enter"); }
      await espera(2500);
      const r = await p.evaluate(() => {
        const a = document.activeElement, c = a.getBoundingClientRect();
        return { quem: a.dataset.ponto ? `ponto ${a.dataset.ponto}` : a.dataset.ver ? `lista ${a.dataset.ver}` : a.tagName, id: a.dataset.ponto ?? a.dataset.ver,
          visto: a !== document.body && a.checkVisibility({ visibilityProperty: true }) && c.width > 0 && c.top >= -1 && c.bottom <= innerHeight + 1, anel: a.matches(":focus-visible") };
      });
      const fechou = !(await aberto(p));
      confere(`${id}, ${graus} graus, fechar por ${como}: foco num controle visível`, fechou && r.id === id && r.visto && r.anel, `fechou ${fechou}, foco em ${r.quem}, na tela ${r.visto}, contorno ${r.anel}`);
      await p.close();
    }
    const p = await nova(w, h, toque);
    for (let i = 0; i < 12 && !(await p.evaluate(() => document.activeElement.matches("[data-palco]"))); i++) await p.keyboard.press("Tab");
    await caixa(p); await espera(400);
    const f = await p.$eval("[data-palco]", (e) => ({ anel: e.matches(":focus-visible"), recuo: getComputedStyle(e).outlineOffset }));
    confere("contorno de foco do palco por dentro", f.anel && f.recuo === "-3px", `focus-visible ${f.anel}, outline-offset ${f.recuo}`);
    await p.screenshot({ path: `${pasta}/foco-palco-${w}.png` });
    await p.close();
  }
}
// Ao fechar, o controle com foco fica dentro da janela (1 px de folga: a rolagem para em fração de pixel); se já estava visível, a página não rola.
async function focoNaJanela() {
  const onde = (p) => p.evaluate(() => {
    const a = document.activeElement, r = a.getBoundingClientRect();
    return { id: a.dataset.ver ?? a.dataset.ponto, dentro: a !== document.body && r.height > 0 && r.top >= -1 && r.bottom <= innerHeight + 1, topo: Math.round(r.top), janela: innerHeight, rolagem: Math.round(scrollY) };
  });
  diz("\n== foco dentro da janela, 390px ==");
  for (const calmo of [false, true]) for (const id of ["antena", "instrumentos", "asas"]) for (const como of ["Esc", "botão"]) {
    const p = await pagina(390, 844, { toque: true, calmo });
    await p.tap(`[data-ver=${id}]`); await espera(1500);
    if (como === "Esc") await p.keyboard.press("Escape"); else await p.tap("[data-fechar]");
    await espera(calmo ? 100 : 1500);
    const r = await onde(p);
    confere(`${id}, «Ver na sonda», fechar por ${como}${calmo ? ", menos movimento" : ""}: foco dentro da janela`, r.id === id && r.dentro, `foco em ${r.id}, topo ${r.topo} de ${r.janela}`);
    await p.close();
  }
  diz("\n== página parada com a origem visível, 1440px ==");
  for (const id of ["antena", "instrumentos", "asas"]) for (const como of ["Esc", "botão"]) {
    const p = await pagina(1440, 900);
    await caixa(p); await espera(300);
    await p.focus(`.ponto[data-ponto=${id}]`); await p.keyboard.press("Enter"); await espera(1500);
    const antes = await p.evaluate(() => Math.round(scrollY));
    if (como === "Esc") await p.keyboard.press("Escape"); else { await p.focus("[data-fechar]"); await p.keyboard.press("Enter"); }
    await espera(1500);
    const r = await onde(p);
    confere(`${id}, ponto visível, fechar por ${como}: a página não rola`, r.id === id && r.dentro && r.rolagem === antes, `foco em ${r.id}, rolagem ${antes} -> ${r.rolagem}`);
    await p.close();
  }
}
// NOVAS=1 roda só estas provas: rótulo, volta ao repouso, fechar após arrasto, legenda, largura, perda do WebGL e aba oculta.
async function novas() {
  for (const [w, h, toque] of [[1440, 900, false], [820, 1180, true], [390, 844, true]]) {
    const p = await pagina(w, h, { toque });
    diz(`\n== ${w}px ==`);
    await p.screenshot({ path: `${pasta}/nova-${w}.png` });
    const parada = await caixaParada(p), viva = await p.$eval("[data-palco]", (e) => e.sonda.caixa());
    const difs = ["x0", "y0", "x1", "y1"].map((k) => parada[k] - viva[k]);
    confere("a imagem parada e a cena põem a sonda no mesmo lugar (até 4 px)", Math.max(...difs.map(Math.abs)) <= 4, `diferença x0,y0,x1,y1 = ${difs.map((v) => v.toFixed(1)).join(" ")} px`);
    if (w === 390) {
      const fundo = await p.$eval("figcaption", (e) => e.getBoundingClientRect().bottom + scrollY);
      confere("a legenda cabe na primeira tela", fundo <= h, `fundo ${fundo.toFixed(0)} de ${h}`);
    } else {
      const r = await rotuloLivre(p); confere("rótulo da antena não cruza o prato", r.ok, r.dado);
    }
    if (w === 1440) {
      const m = await p.$eval("[data-palco]", (e) => ({ cena: e.getBoundingClientRect().width, janela: document.documentElement.clientWidth, rola: document.documentElement.scrollWidth > innerWidth }));
      confere("a cena tem a largura da janela, sem rolagem lateral", Math.abs(m.cena - m.janela) < 1 && !m.rola, `cena ${m.cena}, janela ${m.janela}, rolagem ${m.rola}`);
    }
    for (const id of ["antena", "instrumentos", "asas"]) {
      await caixa(p);
      const visto = await p.$eval(`.ponto[data-ponto=${id}]`, (e) => !e.classList.contains("atras")), sel = visto ? `.ponto[data-ponto=${id}]` : `[data-ver=${id}]`;
      if (toque) await p.tap(sel); else await p.click(sel);
      await espera(1500);
      if (w === 1440 && id === "antena") await p.screenshot({ path: `${pasta}/nova-1440-antena.png` });
      await p.keyboard.press("Escape"); await caixa(p); await espera(2500);
      const a = await ang(p), volta = Math.atan2(Math.sin(a.giro + .62), Math.cos(a.giro + .62));
      const pontos = await p.$$eval(".ponto", (es) => es.filter((e) => getComputedStyle(e).visibility === "visible").length);
      confere(`${id}: fechar volta ao repouso com os três pontos`, Math.abs(volta) < .03 && Math.abs(a.tomba - .34) < .03 && pontos === 3, `${fmt(a)}, pontos ${pontos}`);
    }
    await caixa(p);
    if (toque) await p.tap(".ponto[data-ponto=asas]"); else await p.click(".ponto[data-ponto=asas]");
    await espera(1500);
    const c = await caixa(p), x = c.x + c.w * .2, y = c.y + c.h * .15;
    if (toque) await dedo(p, x, y, 90, 0);
    else { await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x + 90, y, { steps: 8 }); await p.mouse.up(); }
    const aberto = await p.$eval("[data-cartao]", (e) => !e.hidden);
    if (toque) await p.tap("h1"); else await p.click("h1");
    await espera(300);
    const fechado = await p.$eval("[data-cartao]", (e) => e.hidden);
    confere("depois de um arrasto, tocar fora fecha", aberto && fechado, `aberto após o arrasto ${aberto}, fechado após tocar fora ${fechado}`);
    await p.close();
  }
  await quedas();
  await gestos();
  await focoNaJanela();
  diz(`\nverificações que falharam: ${falhas}; console: ${erros.join(" / ") || "limpo"}`);
  writeFileSync(`${pasta}/saida-novas.txt`, saida.join("\n") + "\n");
}
// A larga sai de uma janela de 1200: a cena fica perto de 1,85 de proporção, onde largura e altura dão o mesmo afastamento da câmera.
if (process.env.FOTO) {
  for (const [w, h, toque, destino, fx] of [[1200, 900, false, process.env.FOTO, .906], [820, 1180, true, process.env.FOTO.replace(/\.webp$/, "-media.webp"), .906], [390, 844, true, process.env.FOTO.replace(/\.webp$/, "-estreita.webp"), .94]]) {
    const p = await pagina(w, h, { toque });
    let q = .9, dados;
    do { dados = Buffer.from((await p.$eval("[data-palco]", (e, q, fx) => e.sonda.foto(q, fx, .94), q, fx)).split(",")[1], "base64"); q -= .06; } while (dados.length > 60000 && q > .2);
    writeFileSync(destino, dados); diz(`${destino.split("/").pop()}: ${dados.length} bytes`);
    await p.close();
  }
  await nav.close(); process.exit();
}
if (process.env.NOVAS) { await novas(); await nav.close(); process.exit(); }

for (const [w, h, toque] of [[1440, 900, false], [820, 1180, true], [390, 844, true]]) {
  const p = await pagina(w, h, { toque });
  diz(`\n== ${w}px${toque ? " com toque" : ""} ==`);
  diz(`placa: ${await p.$eval("[data-palco]", (e) => e.sonda.placa())}`);
  await p.screenshot({ path: `${pasta}/sonda-um-${w}.png` });
  diz(`rolagem lateral: ${await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)}`);
  const repouso = await mede(p);
  confere("em repouso a sonda cabe", repouso.cabe, repouso.dado);
  let c = await caixa(p);
  // arrasto da largura toda, parando antes de soltar para não somar a inércia
  const g0 = (await ang(p)).giro, yg = c.y + c.h * .75;
  if (toque) {
    const t = await p.touchscreen.touchStart(c.x + 1, yg);
    for (let i = 1; i <= 24; i++) { await t.move(c.x + 1 + (c.w - 2) * i / 24, yg); await espera(16); }
    await espera(200); await t.end();
  } else {
    await p.mouse.move(c.x + 1, yg); await p.mouse.down();
    for (let i = 1; i <= 24; i++) { await p.mouse.move(c.x + 1 + (c.w - 2) * i / 24, yg); await espera(16); }
    await espera(200); await p.mouse.up();
  }
  await espera(300);
  const voltou = (await ang(p)).giro - g0;
  confere("largura toda dá meia-volta", voltou > 2.8 && voltou < 3.3, `${voltou.toFixed(2)} rad`);
  await p.reload({ waitUntil: "networkidle0" }); await p.waitForSelector("[data-estado=viva]"); await espera(900);
  c = await caixa(p);
  const x = c.x + c.w / 2, y = c.y + c.h * .75;
  if (toque) {
    let a = await ang(p); await dedo(p, x, y, 120, 0); let b = await ang(p);
    diz(`dedo na horizontal: ${fmt(a)} -> ${fmt(b)}`);
    const s = await p.evaluate(() => scrollY); a = b; await dedo(p, x, y, 0, -200); b = await ang(p);
    diz(`dedo na vertical: rolagem ${s} -> ${await p.evaluate(() => scrollY)}; ${fmt(a)} -> ${fmt(b)}`);
  } else {
    const a = await ang(p);
    await p.mouse.move(x, y); await p.mouse.down(); for (let i = 1; i <= 10; i++) { await p.mouse.move(x + i * 14, y); await espera(16); } await p.mouse.up();
    const s = [await ang(p)]; for (let i = 0; i < 3; i++) { await espera(600); s.push(await ang(p)); }
    diz(`arrasto: antes ${fmt(a)}; depois de soltar, a cada 0,6 s: ${s.map((v) => v.giro.toFixed(3)).join(" ")}`);
    await p.focus("[data-palco]"); const i = await ang(p); await p.keyboard.press("ArrowRight"); await p.keyboard.press("ArrowDown"); await espera(1200);
    diz(`setas: ${fmt(i)} -> ${fmt(await ang(p))}`);
    c = await caixa(p);
    const dx = c.x + c.w * .15, dy = c.y + c.h * .25, dist = () => p.$eval("[data-palco]", (e, x, y) => e.sonda.distancia(x, y), dx, dy);
    await p.mouse.move(c.x - 5, c.y - 5); await espera(3000); const antes = await dist();
    await p.mouse.move(dx, dy); await espera(800); const com = await dist();
    await p.mouse.move(c.x - 5, c.y - 5); await espera(4000); const depois = await dist();
    diz(`detritos (${antes.n}) distância média ao cursor: antes ${antes.media.toFixed(2)}, com ${com.media.toFixed(2)}, depois ${depois.media.toFixed(2)}`);
  }
  for (const id of ["antena", "instrumentos", "asas"]) {
    const como = [];
    for (const modo of [toque ? "toque" : "clique", "teclado"]) {
      await p.reload({ waitUntil: "networkidle0" }); await p.waitForSelector("[data-estado=viva]"); await caixa(p); await espera(600);
      const alvo = `.ponto[data-ponto=${id}]`, visto = await p.$eval(alvo, (e) => !e.classList.contains("atras"));
      const sel = visto ? alvo : `[data-ver=${id}]`;
      try {
        if (modo === "teclado") { await p.focus(sel); await p.keyboard.press("Enter"); }
        else if (toque) await p.tap(sel); else await p.click(sel);
        await espera(1500);
        const m = await mede(p, id);
        confere(`${id} aberto (${modo}): parte cabe e não cruza o cartão`, m.cabe && !m.cruza, `${m.dado}${m.cruza ? ", cruza o cartão" : ""}`);
        const t = await p.$eval("[data-cartao]", (e) => (e.hidden ? "FECHADO" : e.querySelector("h2").textContent));
        if (id === "asas" && modo !== "teclado") await p.screenshot({ path: `${pasta}/sonda-um-${w === 820 ? "asas-820" : `ponto-aberto${w === 390 ? "-390" : ""}`}.png` });
        await p.keyboard.press("Escape");
        como.push(`${modo}${visto ? "" : " (pela lista)"}: «${t}», Esc fecha: ${await p.$eval("[data-cartao]", (e) => e.hidden)}`);
      } catch (e) { como.push(`${modo}: FALHOU ${e.message}`); }
    }
    diz(`${id} · ${como.join(" · ")}`);
  }
  await p.reload({ waitUntil: "networkidle0" }); await p.waitForSelector("[data-estado=viva]"); await espera(600);
  if (process.env.SO) { await p.close(); continue; }
  diz(`ritmo em 10 s de arrasto: ${await ritmo(p)}; pixelRatio final ${await p.$eval("[data-palco]", (e) => e.sonda.nivel())}`);
  if (w !== 820) { await p.emulateCPUThrottling(4); diz(`ritmo com CPU 4x mais lenta: ${await ritmo(p)}; pixelRatio final ${await p.$eval("[data-palco]", (e) => e.sonda.nivel())}`); }
  await p.close();
}
if (process.env.SO) { diz(`falhas: ${falhas}; console: ${erros.join(" / ") || "limpo"}`); await nav.close(); process.exit(); }
for (const [nome, o] of [["sem WebGL", { semGl: true }], ["sem script", { js: false }], ["menos movimento", { calmo: true }]]) {
  const p = await pagina(390, 844, o);
  const r = await p.evaluate(() => ({ titulos: [...document.querySelectorAll("h1, li h2")].map((e) => e.textContent).join(" | "), imagem: getComputedStyle(document.querySelector(".palco img")).visibility, pontos: [...document.querySelectorAll(".ponto")].filter((e) => e.offsetWidth).length }));
  diz(`\n${nome}: lê «${r.titulos}»; imagem parada ${r.imagem}; pontos na sonda ${r.pontos}`);
  if (nome === "menos movimento") { const a = await p.screenshot(); await espera(1500); diz(`parada sozinha: ${Buffer.compare(Buffer.from(a), Buffer.from(await p.screenshot())) === 0}`); }
  await p.close();
}
await gestos();
const p = await nav.newPage(), cdp = await p.createCDPSession(), pesos = new Map(), nomes = new Map();
await cdp.send("Network.enable"); await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
cdp.on("Network.responseReceived", (e) => nomes.set(e.requestId, new URL(e.response.url).pathname));
cdp.on("Network.loadingFinished", (e) => pesos.set(nomes.get(e.requestId), e.encodedDataLength));
await p.goto(url, { waitUntil: "networkidle0" }); await espera(1500);
diz("\n== peso baixado (bytes na rede) =="); for (const [n, b] of pesos) diz(`${b}\t${n}`);
diz(`total: ${([...pesos.values()].reduce((a, b) => a + b, 0) / 1024).toFixed(0)} KB`);
diz(`\nverificações que falharam: ${falhas}`);
diz(`\nerros e avisos no console: ${erros.length ? "\n" + erros.join("\n") : "nenhum"}`);
writeFileSync(`${pasta}/saida-provar.txt`, saida.join("\n") + "\n");
await nav.close();
