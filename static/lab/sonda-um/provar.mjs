// Prova da página. Uso: ESTUDIO_NAVEGADOR=… ESTUDIO_PUPPETEER=… node provar.mjs <url> <pasta de saída>
// Com FOTO=<arquivo.webp>, grava também a imagem parada a partir da própria cena.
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

for (const [w, h, toque] of [[1440, 900, false], [820, 1180, true], [390, 844, true]]) {
  const p = await pagina(w, h, { toque });
  diz(`\n== ${w}px${toque ? " com toque" : ""} ==`);
  diz(`placa: ${await p.$eval("[data-palco]", (e) => e.sonda.placa())}`);
  if (w === 1440 && process.env.FOTO) {
    let q = .82, d;
    do { d = await p.$eval("[data-palco]", (e, q) => e.sonda.foto(q), q); q -= .08; } while (Buffer.from(d.split(",")[1], "base64").length > 60000 && q > .2);
    writeFileSync(process.env.FOTO, Buffer.from(d.split(",")[1], "base64"));
  }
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
  if (w === 390) { await p.emulateCPUThrottling(4); diz(`ritmo com CPU 4x mais lenta: ${await ritmo(p)}; pixelRatio final ${await p.$eval("[data-palco]", (e) => e.sonda.nivel())}`); }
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
