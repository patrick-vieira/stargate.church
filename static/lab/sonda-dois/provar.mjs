// Use o portão de gravação da equipe. Saída: fotos e prova.json no diretório informado.
// ESTUDIO_NAVEGADOR e ESTUDIO_PUPPETEER configuram o navegador instalado.
// ARRASTO=mouse mede os quadros arrastando com o mouse em todas as larguras.
// prova.json é gravado depois de cada item. PARTE=gestos|fps roda só essa parte; SO=nome,nome repete itens.
import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { setTimeout as esperar } from "node:timers/promises";
import { gzipSync } from "node:zlib";
import { abrir } from "../../../estudio/motor/navegador.mjs";

const pasta = process.argv[2];
if (!pasta) throw new Error("Informe a pasta de saída.");
const base = process.argv[3] ?? "http://localhost:8262";
const url = new URL("/lab/sonda-dois/?prova", base).href;
const config = {
  1440: { width: 1440, height: 900, deviceScaleFactor: 1 },
  820: { width: 820, height: 1180, deviceScaleFactor: 2, hasTouch: true, isMobile: true },
  390: { width: 390, height: 844, deviceScaleFactor: 3, hasTouch: true, isMobile: true },
};
const esperados = [
  ["antena", "Antena grande", "É a principal ligação com a Terra. O prato mede 1,13 metro. O sinal dela também ajuda a calcular a massa do asteroide."],
  ["instrumentos", "Câmeras e laser", "Os instrumentos ficam aqui em cima. Há câmeras, uma câmera de calor do Japão e um laser que mede a distância até o asteroide."],
  ["asas", "Asas solares", "São elas que alimentam a Hera. Cada asa tem 5 metros e três painéis. Juntas, somam mais de 1.600 células solares."],
];
const fonte = "https://www.esa.int/articles/hera-media-kit";
const seletor = id => `[data-ponto="${id}"]`;
const estado = pagina => pagina.evaluate(() => window.provaSonda());
const foto = (pagina, nome) => pagina.screenshot({ path: join(pasta, `sonda-dois-${nome}.png`), fullPage: true });
const relatorio = { aviso: "Chrome de bancada, com toque e CPU simulados. Nenhuma medição em celular real.", provas: {}, erros: [] };
const so = process.env.SO?.split(",");
const parte = process.env.PARTE;
const gravar = () => writeFile(join(pasta, "prova.json"), JSON.stringify(relatorio, null, 2) + "\n");
let atual = "";

function escutar(pagina) {
  pagina.on("pageerror", erro => relatorio.erros.push(`${atual}: ${erro.message}`));
  pagina.on("console", evento => {
    if (evento.type() === "error") relatorio.erros.push(`${atual}: ${evento.text()} ${evento.location()?.url ?? ""}`);
  });
}

async function carregar(pagina) {
  const resposta = await pagina.goto(url, { waitUntil: "networkidle0" });
  assert.equal(resposta.status(), 200);
}

async function cenaPronta(pagina) {
  await carregar(pagina);
  await pagina.waitForSelector("#palco[tabindex]");
  assert(await pagina.evaluate(() => document.documentElement.scrollWidth === innerWidth),
    "A página deve caber na largura da janela.");
}

async function comPagina(navegador, largura, executar) {
  const pagina = await navegador.newPage();
  try {
    escutar(pagina);
    await pagina.setViewport(config[largura]);
    return await executar(pagina);
  } finally {
    await pagina.close();
  }
}

async function tarefa(nome, executar) {
  if (so && !so.includes(nome)) return;
  if (parte && (parte === "fps") !== nome.startsWith("fps_")) return;
  atual = nome;
  relatorio.erros = relatorio.erros.filter(erro => !erro.startsWith(`${nome}: `));
  try {
    relatorio.provas[nome] = { passou: true, resultado: await executar() };
  } catch (erro) {
    relatorio.provas[nome] = { passou: false, erro: erro.message, resultado: erro.resultado };
  }
  await gravar();
  console.log(nome, JSON.stringify(relatorio.provas[nome]));
}

const ponto = (x, y) => ({ x: Math.round(x), y: Math.round(y) });
const toque = (cdp, type, touchPoints = []) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints });

async function caixa(pagina) {
  return (await pagina.$("#palco")).boundingBox();
}

async function rotacao(pagina) {
  const { x, y, width, height } = await caixa(pagina);
  const inicio = await estado(pagina);
  await pagina.mouse.move(x + width * .2, y + height * .66);
  await pagina.mouse.down();
  await pagina.mouse.move(x + width * .53, y + height * .66, { steps: 12 });
  const arrasto = await estado(pagina);
  await pagina.mouse.up();
  await esperar(210);
  const solta = await estado(pagina);
  await esperar(1500);
  const final = await estado(pagina);
  await esperar(240);
  const parada = await estado(pagina);
  await pagina.focus("#palco");
  await pagina.keyboard.press("ArrowRight");
  const seta = await estado(pagina);
  assert(Math.abs(arrasto.y - inicio.y) > .3);
  assert(Math.abs(solta.y - arrasto.y) > .025, "A sonda deve girar depois de soltar.");
  assert(Math.abs(parada.y - final.y) < .005);
  assert(Math.abs(seta.y - parada.y) > .15);
  const visiveis = await pagina.$$eval(".ponto", botoes => botoes.filter(b => !b.hidden).length);
  assert(visiveis < 3, "Pontos no verso devem ser ocultados.");
  return { inicial: inicio.y, arrasto: arrasto.y, soltou: solta.y, parada: parada.y, seta: seta.y, visiveis };
}

async function voltaCompleta(pagina, largura) {
  await pagina.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
  await cenaPronta(pagina);
  const caixaCena = await caixa(pagina);
  const inicio = await estado(pagina);
  const x = caixaCena.x + 2;
  const y = caixaCena.y + caixaCena.height * .88;
  const passos = [];
  for (let graus = 0; graus <= 360; graus += 15) {
    const passo = await pagina.evaluate(() => {
      const botoes = [...document.querySelectorAll(".ponto")].filter(botao => !botao.hidden);
      const pontos = botoes.filter(botao => {
        const { x, y, width, height } = botao.getBoundingClientRect();
        return getComputedStyle(botao).visibility === "visible" && width >= 44 && height >= 44 &&
          document.elementFromPoint(x + width / 2, y + height / 2)?.closest("button") === botao;
      }).map(botao => botao.dataset.ponto);
      const fio = document.querySelector(".fio path");
      const comprimento = fio.getTotalLength();
      const { corpo } = window.provaSonda();
      let cruzaCorpo = false;
      for (let d = 0; d < comprimento; d += 2) {
        const { x, y } = fio.getPointAtLength(d);
        if (x > corpo.esquerda && x < corpo.direita && y > corpo.topo && y < corpo.base) {
          cruzaCorpo = true;
          break;
        }
      }
      return { pontos, cruzaCorpo, ligado: (comprimento > 0) === (botoes.length > 1) };
    });
    assert(passo.pontos.length > 0, `A ${largura} px, faltou um ponto clicável aos ${graus}°.`);
    assert(!passo.cruzaCorpo && passo.ligado, `A ${largura} px, o fio cruzou o corpo ou ficou solto aos ${graus}°.`);
    passos.push({ graus, pontos: passo.pontos });
    if (largura === 1440 && (graus === 90 || graus === 180)) await foto(pagina, `girada-${graus}`);
    if (graus === 360) break;
    if (graus % 180 === 0) {
      if (graus) await pagina.mouse.up();
      await pagina.mouse.move(x, y);
      await pagina.mouse.down();
    }
    const dx = inicio.largura * (((graus % 180) + 15) / 180);
    await pagina.mouse.move(x + dx, y);
    const alvo = inicio.y + ((graus + 15) * Math.PI / 180);
    await pagina.waitForFunction(y => Math.abs(window.provaSonda().giroDesenhado - y) < .025, { timeout: 4000 }, alvo);
  }
  await pagina.mouse.up();
  return passos;
}

async function deslizar(cdp, de, ate, durante) {
  await toque(cdp, "touchStart", [de]);
  for (let i = 1; i <= 14; i++) {
    await toque(cdp, "touchMove", [ponto(de.x + (ate.x - de.x) * i / 14, de.y + (ate.y - de.y) * i / 14)]);
  }
  const arrasto = await durante?.();
  await toque(cdp, "touchEnd");
  return arrasto;
}

async function rolagem(pagina, cdp) {
  // No tablet alto a página pode caber de uma vez. Dê espaço para medir a rolagem.
  await pagina.evaluate(() => {
    if (document.documentElement.scrollHeight - innerHeight < 100) {
      document.body.style.minHeight = "calc(100vh + 360px)";
    }
  });
  const { x, y, width, height } = await caixa(pagina);
  const inicio = await estado(pagina);
  const antesDeSoltar = await deslizar(cdp, ponto(x + width * .22, y + height * .66),
    ponto(x + width * .6, y + height * .66), () => estado(pagina));
  await esperar(900);
  const arrasto = await estado(pagina);
  const scrollHorizontal = await pagina.evaluate(() => scrollY);
  await deslizar(cdp, ponto(x + width * .17, y + height * .8), ponto(x + width * .17, y + height * .32));
  await esperar(350);
  const scrollVertical = await pagina.evaluate(() => scrollY);
  assert(Math.abs(arrasto.y - inicio.y) > .35);
  assert.equal(inicio.x, arrasto.x);
  const inercia = Math.abs(arrasto.y - antesDeSoltar.y);
  assert(inercia > .025, "A sonda deve continuar girando ao soltar o toque.");
  assert.equal(scrollHorizontal, 0);
  assert(scrollVertical > 25, "Arrastar na vertical deve rolar a página.");
  assert(Math.abs((await estado(pagina)).y - arrasto.y) < .015);
  return { giro: arrasto.y - inicio.y, inercia, scrollHorizontal, scrollVertical };
}

function cabe(caixa, largura, altura) {
  assert(caixa.x >= 0 && caixa.y >= 0 &&
    caixa.x + caixa.width <= largura && caixa.y + caixa.height <= altura,
    `A caixa ${JSON.stringify(caixa)} deve caber na cena ${largura} × ${altura}.`);
}

async function repouso(pagina) {
  const { sonda, largura, altura } = await estado(pagina);
  cabe(sonda, largura, altura);
  assert(sonda.width > largura * .75, "A sonda deve ocupar a maior parte da largura.");
  assert(await pagina.$$eval(".rotulo", rotulos => rotulos.every(rotulo => {
    const { left, right, width } = rotulo.getBoundingClientRect();
    const palco = rotulo.closest("#palco").getBoundingClientRect();
    return width > 0 && left >= palco.left && right <= palco.right;
  })), "Os três rótulos devem caber na cena.");
  return { sonda, largura, altura };
}

async function semCruzarCartao(pagina, { peca, largura, altura }) {
  cabe(peca, largura, altura);
  const cartao = await pagina.evaluate(() => {
    const palco = document.querySelector("#palco");
    const cena = palco.getBoundingClientRect();
    const { x, y, width, height } = document.querySelector("#cartao").getBoundingClientRect();
    return { x: x - cena.x - palco.clientLeft, y: y - cena.y - palco.clientTop, width, height };
  });
  assert(peca.x + peca.width <= cartao.x || cartao.x + cartao.width <= peca.x ||
    peca.y + peca.height <= cartao.y || cartao.y + cartao.height <= peca.y,
    "A parte explicada deve ficar fora do cartão.");
  return { peca, cartao };
}

async function abrirPontos(pagina, modo, largura) {
  const caixas = {};
  for (const [id, titulo, texto] of esperados) {
    await cenaPronta(pagina);
    const antes = await estado(pagina);
    const botao = await pagina.waitForSelector(seletor(id), { visible: true, timeout: 4000 });
    const caixaBotao = await botao.boundingBox();
    assert(caixaBotao.width >= 44 && caixaBotao.height >= 44);
    if (modo === "teclado") {
      await pagina.focus("#palco");
      for (let i = 0; i <= esperados.findIndex(p => p[0] === id); i++) await pagina.keyboard.press("Tab");
      assert.equal(await pagina.evaluate(() => document.activeElement.dataset.ponto), id);
      await pagina.keyboard.press("Enter");
    } else if (modo === "toque") {
      await pagina.touchscreen.tap(caixaBotao.x + 22, caixaBotao.y + 22);
    } else {
      await botao.click();
    }
    await pagina.waitForSelector("#cartao", { visible: true });
    const conteudo = await pagina.$eval("#cartao", div => [
      div.querySelector("h2").textContent, div.querySelector("p").textContent, div.querySelector("a").href
    ]);
    assert.deepEqual(conteudo, [titulo, texto, fonte]);
    await esperar(750);
    const depois = await estado(pagina);
    assert(Math.hypot(antes.x - depois.x, antes.y - depois.y) > .1, `A vista de ${titulo} deve mudar.`);
    assert(depois.escala < antes.escala * .9, "A câmera deve se aproximar da peça.");
    caixas[id] = await semCruzarCartao(pagina, depois);
    if (id === "asas") {
      const { largura: repouso } = antes.asas.find(asa => asa.lado === depois.ladoAsa);
      assert(depois.peca.width > repouso, "A mesma asa inteira deve ficar maior na tela.");
      caixas[id].asaPx = { repouso, aproximada: depois.peca.width };
    }
    if (id === "instrumentos" && largura === 1440 && modo === "clique") await foto(pagina, "ponto-aberto");
    if (id === "antena" && largura === 390) await foto(pagina, "ponto-aberto-390");
    if (id === "asas" && largura === 820) await foto(pagina, "asas-820");
    await pagina.keyboard.press("Escape");
    assert(await pagina.$eval("#cartao", div => div.hidden));
    assert.equal(await botao.evaluate(b => b.getAttribute("aria-expanded")), "false");
    if (id === "antena" && modo === "clique") {
      await pagina.waitForFunction(y => Math.abs(window.provaSonda().y - y) < .005, {}, antes.y);
      await botao.click();
      await pagina.waitForSelector("#cartao", { visible: true });
      await pagina.waitForFunction(y => Math.abs(window.provaSonda().y - y) < .005, {}, depois.y);
      await botao.click();
      assert(await pagina.$eval("#cartao", div => div.hidden), "Clicar no ponto aberto deve fechar o cartão.");
      await pagina.waitForFunction(y => Math.abs(window.provaSonda().y - y) < .005, {}, antes.y);
      await botao.click();
      await pagina.waitForSelector("#cartao", { visible: true });
      await pagina.click("h1");
      assert(await pagina.$eval("#cartao", div => div.hidden), "Clicar fora deve fechar o cartão.");
    }
  }
  return caixas;
}

async function repelir(pagina) {
  const moldura = await caixa(pagina);
  const a = await estado(pagina);
  const x = a.largura * .20, y = a.altura * .30;
  const amostra = a.pedras.map((pedra, i) => ({ i, distancia: Math.hypot(pedra.baseX - x, pedra.baseY - y) }))
    .filter(pedra => pedra.distancia > 2 && pedra.distancia < 70);
  assert(amostra.length > 2);
  const media = dados => amostra.reduce((soma, { i }) => {
    const { baseX, baseY, dx, dy } = dados.pedras[i];
    return soma + Math.hypot(baseX + dx - x, baseY + dy - y);
  }, 0) / amostra.length;
  await pagina.mouse.move(moldura.x + x + 1, moldura.y + y + 1);
  await esperar(650);
  const perto = media(await estado(pagina));
  await pagina.mouse.move(1, 1);
  await esperar(1800);
  const volta = media(await estado(pagina));
  const inicio = media(a);
  assert(perto > inicio + 4);
  assert(Math.abs(volta - inicio) < 1);
  return { pedras: amostra.length, inicialPx: inicio, pertoPx: perto, voltaPx: volta };
}

async function reserva(pagina) {
  await carregar(pagina);
  const leitura = await pagina.evaluate(() => ({
    titulo: document.querySelector("h1").textContent,
    textos: [...document.querySelectorAll(".detalhes p")].map(p => p.textContent),
    imagem: document.querySelector(".reserva").naturalWidth,
    cena: document.querySelector(".interacao").hidden,
  }));
  assert.equal(leitura.titulo, "A sonda Hera, de perto");
  assert.deepEqual(leitura.textos, esperados.map(p => p[2]));
  assert(leitura.imagem > 0 && leitura.cena);
  return { titulo: leitura.titulo, textos: leitura.textos.length, larguraImagem: leitura.imagem };
}

async function reduzido(pagina) {
  await pagina.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
  await cenaPronta(pagina);
  const a = await estado(pagina);
  await esperar(300);
  assert.equal((await estado(pagina)).quadros, a.quadros);
  const { x, y, width, height } = await caixa(pagina);
  await pagina.mouse.move(x + width * .15, y + height * .6);
  await pagina.mouse.down();
  await pagina.mouse.move(x + width * .26, y + height * .6, { steps: 5 });
  const b = await estado(pagina);
  await pagina.mouse.up();
  await esperar(350);
  assert(Math.abs(a.y - b.y) > .25);
  assert.equal((await estado(pagina)).y, b.y);
  await pagina.reload({ waitUntil: "networkidle0" });
  await pagina.click(seletor("antena"));
  await pagina.waitForSelector("#cartao", { visible: true });
  await esperar(50);
  const c = await estado(pagina);
  await esperar(250);
  assert.equal((await estado(pagina)).quadros, c.quadros);
  return { giro: b.y - a.y, inercia: 0, cartao: "Antena grande" };
}

async function proximidade(pagina) {
  await pagina.evaluateOnNewDocument(() => {
    const observar = new MutationObserver(() => {
      const palco = document.querySelector("#palco");
      if (!palco) return;
      observar.disconnect();
      const espaco = document.createElement("div");
      espaco.style.height = "200vh";
      palco.before(espaco);
    });
    observar.observe(document, { childList: true, subtree: true });
  });
  await carregar(pagina);
  assert(await pagina.evaluate(() => !window.provaSonda &&
    !performance.getEntriesByType("resource").some(r => r.name.endsWith("/cena.mjs"))));
  await pagina.$eval("#palco", div => div.scrollIntoView({ block: "center" }));
  await pagina.waitForSelector("#palco[tabindex]");
  await pagina.evaluate(() => scrollTo(0, 0));
  await esperar(200);
  const contador = (await estado(pagina)).quadros;
  await pagina.keyboard.press("ArrowRight");
  await esperar(250);
  assert.equal((await estado(pagina)).quadros, contador);
  return "Módulo baixado perto da tela e renderização parada fora dela.";
}

async function peso(pagina) {
  const arquivos = await pagina.evaluate(async () => {
    await document.fonts.ready;
    return [...performance.getEntriesByType("navigation"), ...performance.getEntriesByType("resource")]
      .map(r => ({ url: r.name, arquivo: new URL(r.name).pathname, bytes: r.encodedBodySize,
        transferencia: r.transferSize, semCompressao: r.decodedBodySize }));
  });
  // O servidor de ensaio pode não comprimir: soma também o gzip de cada arquivo de texto.
  for (const a of arquivos) {
    const texto = a.arquivo.endsWith("/") || /\.(m?js|css|svg|json)$/.test(a.arquivo);
    a.comGzip = texto ? gzipSync(Buffer.from(await (await fetch(a.url)).arrayBuffer())).length : a.bytes;
  }
  const somar = campo => arquivos.reduce((soma, arquivo) => soma + arquivo[campo], 0);
  const bytes = somar("bytes"), transferencia = somar("transferencia");
  const poster = arquivos.find(a => a.arquivo.endsWith("hera.webp"));
  const dados = { bytes, transferencia, semCompressao: somar("semCompressao"),
    comGzip: somar("comGzip"), poster: poster?.bytes, arquivos };
  try {
    assert(transferencia < 3_000_000);
    assert(poster?.bytes > 0 && poster.bytes <= 60_000);
    const three = arquivos.find(a => a.arquivo.endsWith("module.js"));
    assert(three.bytes < three.semCompressao, "O servidor de prova deve entregar Three.js comprimido.");
  } catch (erro) {
    erro.resultado = dados;
    throw erro;
  }
  return dados;
}

async function quadrosPorSegundo(pagina, cdp, largura, cpu) {
  if (cpu !== 1) await cdp.send("Emulation.setCPUThrottlingRate", { rate: cpu });
  await cenaPronta(pagina);
  const { x, y, width, height } = await caixa(pagina);
  const centro = x + width * .40, amplitude = width * .18;
  const linha = y + height * .67;
  const usarToque = largura !== 1440 && process.env.ARRASTO !== "mouse";
  if (usarToque) await toque(cdp, "touchStart", [ponto(centro, linha)]);
  else {
    await pagina.mouse.move(centro, linha);
    await pagina.mouse.down();
  }
  const a = await estado(pagina);
  const inicio = performance.now();
  let ms = 0, proximo = inicio;
  while (ms < 10_000) {
    const px = centro + Math.sin(ms * .004) * amplitude;
    if (usarToque) await toque(cdp, "touchMove", [ponto(px, linha)]);
    else await pagina.mouse.move(px, linha);
    proximo = Math.max(proximo + 16.67, performance.now());
    await esperar(Math.max(0, proximo - performance.now()));
    ms = performance.now() - inicio;
  }
  const b = await estado(pagina);
  if (usarToque) await toque(cdp, "touchEnd");
  else await pagina.mouse.up();
  return { segundos: ms / 1000, quadros: b.quadros - a.quadros,
    fps: Number(((b.quadros - a.quadros) * 1000 / ms).toFixed(1)), dprInicial: a.dpr, dprFinal: b.dpr };
}

await mkdir(pasta, { recursive: true });
try {
  const anterior = JSON.parse(await readFile(join(pasta, "prova.json"), "utf8"));
  Object.assign(relatorio.provas, anterior.provas);
  relatorio.erros.push(...anterior.erros);
} catch (erro) {
  if (erro.code !== "ENOENT") throw erro;
}
const navegador = await abrir();
try {
  if (so?.includes("poster")) await tarefa("poster", () => comPagina(navegador, 1440, async pagina => {
    await cenaPronta(pagina);
    await pagina.addStyleTag({ content: `
      main { width: 1100px; }
      .palco { height: 494px; border: 0; }
      .fio, .ponto { visibility: hidden; }
    ` });
    await esperar(400);
    await (await pagina.$("#palco")).screenshot({ path: join(pasta, "poster.png") });
    return "1100 × 494";
  }));
  for (const largura of [1440, 820, 390]) {
    await tarefa(`foto_${largura}`, () => comPagina(navegador, largura, async pagina => {
      await cenaPronta(pagina);
      await foto(pagina, largura);
      return repouso(pagina);
    }));
  }
  for (const largura of [1440, 820, 390]) {
    await tarefa(`volta_${largura}`, () => comPagina(navegador, largura, pagina => voltaCompleta(pagina, largura)));
  }
  await tarefa("mouse_inercia_setas_verso", () => comPagina(navegador, 1440, async pagina => {
    await cenaPronta(pagina);
    return rotacao(pagina);
  }));
  for (const largura of [820, 390]) {
    await tarefa(`toque_rolagem_${largura}`, () => comPagina(navegador, largura, async pagina => {
      await cenaPronta(pagina);
      return rolagem(pagina, await pagina.createCDPSession());
    }));
  }
  for (const [modo, largura] of [["clique", 1440], ["toque", 390], ["toque", 820], ["teclado", 1440]]) {
    const nome = largura === 820 ? "pontos_toque_820" : `pontos_${modo}`;
    await tarefa(nome, () => comPagina(navegador, largura, pagina => abrirPontos(pagina, modo, largura)));
  }
  await tarefa("detritos", () => comPagina(navegador, 1440, async pagina => {
    await cenaPronta(pagina);
    return repelir(pagina);
  }));
  await tarefa("menos_movimento", () => comPagina(navegador, 1440, reduzido));
  await tarefa("sem_script", () => comPagina(navegador, 390, async pagina => {
    await pagina.setJavaScriptEnabled(false);
    return reserva(pagina);
  }));
  await tarefa("sem_webgl", () => comPagina(navegador, 390, async pagina => {
    await pagina.evaluateOnNewDocument(() => {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (tipo, ...args) {
        return tipo.startsWith("webgl") ? null : original.call(this, tipo, ...args);
      };
    });
    return reserva(pagina);
  }));
  await tarefa("proximidade", () => comPagina(navegador, 390, proximidade));
  await tarefa("peso", () => comPagina(navegador, 1440, async pagina => {
    await pagina.setCacheEnabled(false);
    await cenaPronta(pagina);
    return peso(pagina);
  }));
  await tarefa("placa", () => comPagina(navegador, 1440, async pagina => {
    await cenaPronta(pagina);
    return pagina.$eval("canvas", canvas => {
      const gl = canvas.getContext("webgl2") ?? canvas.getContext("webgl");
      const dados = gl.getExtension("WEBGL_debug_renderer_info");
      return gl.getParameter(dados?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
    });
  }));
  for (const [largura, cpu] of [[1440, 1], [820, 1], [390, 1], [390, 4]]) {
    await tarefa(`fps_${largura}_cpu${cpu}x${process.env.ARRASTO === "mouse" ? "_mouse" : ""}`, () => comPagina(navegador, largura, async pagina =>
      quadrosPorSegundo(pagina, await pagina.createCDPSession(), largura, cpu)));
  }
} finally {
  await navegador.close();
  relatorio.provas.console = { passou: relatorio.erros.length === 0, resultado: relatorio.erros.length };
  await gravar();
}
process.exitCode = Object.values(relatorio.provas).every(prova => prova.passou) ? 0 : 1;
