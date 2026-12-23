#!/usr/bin/env node
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { mkdir, readFile, realpath, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import robotsParser from "robots-parser";
import puppeteer from "puppeteer-core";

const raiz = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../..",
);
const perigoso =
  /(?:^|\/)(?:admin|logout|sair|delete|deletar|remover|excluir|apagar|editar|publicar|publish|ativar|activate|confirmar|comprar|checkout|pagamento|payment|unsubscribe|descadastrar|reset|redefinir|password|senha|login|entrar|conta|account|auth|api)(?:\/|$)/i;
const privado = /(?:^|\/)(?:membros|membro|members|member)(?:\/|$)/i;
export function normalizar(endereco, base) {
  try {
    const u = new URL(endereco, base),
      origem = new URL(base);
    if (
      !["http:", "https:"].includes(u.protocol) ||
      u.origin !== origem.origin ||
      u.username ||
      u.password
    )
      return null;
    u.search = "";
    u.hash = "";
    const caminho = decodeURIComponent(u.pathname);
    if (
      caminho.includes("@") ||
      /[a-zA-Z0-9_]{40,}/.test(caminho) ||
      perigoso.test(caminho) ||
      privado.test(caminho)
    )
      return null;
    return u.href;
  } catch {
    return null;
  }
}
export const LARGURAS_PADRAO = [1920, 390];
const LIMITE_LARGURAS = 8;
export function alturaDe(largura) {
  if (largura === 1920) return 1080;
  if (largura === 1440) return 900;
  if (largura === 390) return 844;
  return largura < 768 ? 844 : Math.round((largura * 9) / 16);
}
export function telaDe(largura) {
  const rotulo = largura < 768 ? "celular" : "computador",
    altura = alturaDe(largura);
  return { rotulo, largura, altura, viewport: `${rotulo} ${largura}x${altura}` };
}
export function listaInteiros(texto, nomeOpcao, minimo, maximo, maxItens) {
  const partes = String(texto).split(",");
  if (
    partes.length > maxItens ||
    !partes.every((p) => /^\d{1,5}$/.test(p)) ||
    new Set(partes).size !== partes.length
  )
    throw new Error(`${nomeOpcao} inválido.`);
  const nums = partes.map(Number);
  if (nums.some((n) => n < minimo || n > maximo))
    throw new Error(`${nomeOpcao} inválido.`);
  return nums;
}
export function listaPaginas(texto, base) {
  const partes = String(texto).split(",");
  const urls = partes.map((p) => {
    if (!p.startsWith("/") || p.startsWith("//") || /[?#\\\s]/.test(p))
      throw new Error("--paginas inválido.");
    const url = normalizar(p, base);
    if (!url) throw new Error("--paginas inválido.");
    return url;
  });
  return [...new Set(urls)];
}
export const MODOS = Object.freeze({
  claro: Object.freeze({ estilo: 0, hora: 12 }),
  escuro: Object.freeze({ estilo: 3, hora: 22 }),
});
export function listaModos(texto) {
  const partes = String(texto).split(",");
  if (
    partes.length > Object.keys(MODOS).length ||
    !partes.every((p) => Object.hasOwn(MODOS, p)) ||
    new Set(partes).size !== partes.length
  )
    throw new Error("--modos inválido.");
  return partes;
}
export function consultaDe(hora, modo = null) {
  if (modo != null) {
    if (!Object.hasOwn(MODOS, modo)) throw new Error("--modos inválido.");
    return `?estilo=${MODOS[modo].estilo}&hora=${MODOS[modo].hora}`;
  }
  return hora == null ? "" : `?hora=${hora}`;
}
export function enderecoHora(url, hora, modo = null) {
  return url + consultaDe(hora, modo);
}
export function permitirRequisicao(req, base, robot, hora = null, modo = null) {
  const url = normalizar(req.url(), base);
  if (
    !url ||
    !["GET", "HEAD"].includes(req.method()) ||
    ["xhr", "fetch", "eventsource", "websocket"].includes(req.resourceType())
  )
    return false;
  const query = new URL(req.url()).search;
  if (
    /(?:logout|delete|remove|excluir|apagar|unsubscribe|descadastrar)/i.test(
      query,
    )
  )
    return false;
  return (
    !req.isNavigationRequest() ||
    ((!query || (consultaDe(hora, modo) !== "" && query === consultaDe(hora, modo))) &&
      robot.isAllowed(url, "StargateCaptura"))
  );
}
export function redirecionamento(resposta, final, original) {
  if (final === original) return null;
  const cadeia = resposta?.request().redirectChain() || [];
  if (!final || !cadeia.length) return null;
  const status = cadeia[0].response()?.status();
  return status >= 300 && status < 400 ? { destino: final, status } : null;
}
export function juntar(fila, vistos, links, base, limite) {
  let truncado = false;
  for (const link of links) {
    const url = normalizar(link, base);
    if (url && !vistos.has(url)) {
      if (vistos.size < limite) {
        vistos.add(url);
        fila.push(url);
      } else truncado = true;
    }
  }
  return truncado;
}
function hash(dados) {
  return createHash("sha256").update(dados).digest("hex");
}
function nome(url) {
  return hash(url).slice(0, 16);
}
function escapar(s) {
  return String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
}
async function obter(url, limite = 2000000) {
  const resposta = await fetch(url, {
    redirect: "manual",
    signal: AbortSignal.timeout(12000),
    headers: { "user-agent": "StargateCaptura/1.0" },
  });
  if (resposta.status >= 300 && resposta.status < 400)
    throw new Error("redirecionamento não seguido");
  const texto = await resposta.text();
  if (Buffer.byteLength(texto) > limite)
    throw new Error("resposta excede limite");
  return { status: resposta.status, texto };
}
export async function regras(base) {
  const url = new URL("/robots.txt", base).href;
  const resposta = await obter(url);
  if (resposta.status === 404 || resposta.status === 410)
    return robotsParser(url, "");
  if (resposta.status !== 200)
    throw new Error(`robots.txt indisponível (HTTP ${resposta.status})`);
  return robotsParser(url, resposta.texto);
}
export async function sitemaps(base, robot) {
  const fila = [new URL("/sitemap.xml", base).href, ...robot.getSitemaps()];
  const vistos = new Set(),
    paginas = [];
  while (fila.length && vistos.size < 10) {
    const url = normalizar(fila.shift(), base);
    if (!url || vistos.has(url) || !robot.isAllowed(url, "StargateCaptura"))
      continue;
    vistos.add(url);
    try {
      const r = await obter(url);
      if (r.status !== 200) continue;
      const locs = [
        ...r.texto.matchAll(/<loc\b[^>]*>\s*([^<]+?)\s*<\/loc>/gi),
      ].map((m) => m[1].replaceAll("&amp;", "&"));
      if (/<sitemapindex\b/i.test(r.texto)) fila.push(...locs);
      else paginas.push(...locs);
    } catch {
      /* ausência do sitemap não impede descoberta por links */
    }
  }
  return paginas;
}
export function rotuloTela(c) {
  if (c.modo) return `${c.viewport} · ${c.modo}`;
  return Number.isInteger(c.hora) ? `${c.viewport} · ${c.hora}h` : c.viewport;
}
export function htmlIndice(catalogo) {
  const linhas = catalogo.paginas
    .map(
      (p) =>
        `<section><h2>${escapar(p.url)}</h2><p>HTTP ${p.http ?? "indisponível"} · ${escapar(p.horario)} · ${escapar(p.redireciona ? `redireciona para ${p.redireciona}` : p.falha || "OK")}</p>${p.capturas.map((c) => `<p>${escapar(rotuloTela(c))}: ${c.imagem ? `<a href="${escapar(c.imagem)}"><img src="${escapar(c.imagem)}" alt="Captura ${escapar(rotuloTela(c))}"></a>` : "imagem indisponível"}${catalogo.sem_video ? "" : ` · ${c.video ? `<a href="${escapar(c.video)}">vídeo</a>` : "vídeo indisponível"}`}</p>`).join("")}</section>`,
    )
    .join("");
  return `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>Catálogo Stargate</title><style>body{font:16px sans-serif;max-width:70rem;margin:2rem auto;padding:0 1rem;overflow-wrap:anywhere}section{break-inside:avoid;border-top:1px solid #bbb;padding:1rem 0}img{display:block;max-width:100%;height:auto;border:1px solid #bbb}a{color:#164b43}</style><h1>Catálogo Stargate</h1><p>${escapar(catalogo.inicio)} · ${escapar(catalogo.versao || "SHA indisponível")} · ${escapar(catalogo.escopo)}</p><p>${escapar(catalogo.versao_fonte)} · ${catalogo.paginas.length} páginas · ${catalogo.limite_atingido ? "limite atingido; mapa possivelmente incompleto" : "limite não atingido"}</p><p>${(catalogo.lacunas || []).map(escapar).join(" ")}</p><p><a href="manifest.json">Manifesto e detalhes da rodada</a></p>${linhas}</html>`;
}
async function rodar(opts) {
  const base = new URL(opts.url).origin;
  const saida = path.resolve(opts.saida);
  await mkdir(saida, { recursive: true, mode: 0o700 });
  const real = await realpath(saida);
  const inicio = new Date().toISOString();
  const rodada = path.join(
    real,
    inicio.replaceAll(":", "-") + "-" + hash(inicio).slice(0, 6),
  );
  await mkdir(rodada, { mode: 0o700 });
  const robot = await regras(base);
  let versao = opts.sha || null;
  if (!versao) {
    try {
      versao = execFileSync("git", ["rev-parse", "HEAD"], {
        cwd: raiz,
        encoding: "utf8",
      }).trim();
    } catch {}
  }
  const catalogo = {
    formato: 1,
    inicio,
    origem: base,
    capturador_sha256: hash(await readFile(fileURLToPath(import.meta.url))),
    versao,
    versao_fonte: opts.sha
      ? "informada"
      : "checkout local; não comprova versão do servidor",
    versao_implantada: opts.sha || null,
    versao_implantada_evidencia: opts.sha
      ? "informada pelo operador; não verificada pelo capturador"
      : "desconhecida; nenhuma evidência de versão implantada fornecida",
    escopo: "público",
    lacunas: ["A captura autenticada de Membros está indisponível."],
    limite: opts.limite,
    larguras: opts.larguras,
    horas: opts.horas,
    modos: opts.modos,
    paginas_escolhidas: opts.paginas
      ? opts.paginas.map((u) => new URL(u).pathname)
      : null,
    sem_video: opts.semVideo,
    limite_atingido: false,
    paginas: [],
  };
  const fila = [],
    vistos = new Set();
  catalogo.limite_atingido = juntar(
    fila,
    vistos,
    opts.paginas || [opts.url, ...(await sitemaps(base, robot))],
    base,
    opts.limite,
  );
  const browser = await puppeteer.launch({
    executablePath: opts.chromium,
    headless: true,
    pipe: true,
    args: ["--no-sandbox"],
  });
  try {
    while (fila.length) {
      const url = fila.shift();
      if (!robot.isAllowed(url, "StargateCaptura")) {
        catalogo.paginas.push({
          url,
          horario: new Date().toISOString(),
          http: null,
          falha: "bloqueado por robots.txt",
          capturas: [],
        });
        continue;
      }
      const item = {
        url,
        horario: new Date().toISOString(),
        http: null,
        falha: null,
        capturas: [],
      };
      catalogo.paginas.push(item);
      let descobriu = Boolean(opts.paginas);
      const combinacoes = [];
      for (const largura of opts.larguras)
        for (const variante of opts.modos ||
          opts.horas || [null])
          combinacoes.push([telaDe(largura), variante]);
      for (const [tela, variante] of combinacoes) {
        const modo = opts.modos ? variante : null;
        const hora = modo ? MODOS[modo].hora : variante;
        const { rotulo, largura: width, altura: height } = tela;
        const ctx = await browser.createBrowserContext(),
          page = await ctx.newPage();
        const captura = {
          viewport: tela.viewport,
          largura: width,
          altura: height,
          hora,
          ...(modo ? { modo, estilo: MODOS[modo].estilo } : {}),
          imagem: null,
          video: null,
          falha: null,
          recursos_bloqueados: 0,
          recursos_falhos: 0,
        };
        item.capturas.push(captura);
        try {
          await page.setViewport({ width, height, deviceScaleFactor: 1 });
          await page.setBypassServiceWorker(true);
          await page.evaluateOnNewDocument(() => {
            Object.defineProperty(navigator, "sendBeacon", {
              value: () => false,
            });
            Object.defineProperty(window, "open", { value: () => null });
            for (const nome of ["Worker", "SharedWorker", "RTCPeerConnection"])
              Object.defineProperty(window, nome, {
                value: class {
                  constructor() {
                    throw new Error("Canal desabilitado na captura");
                  }
                },
              });
            if (navigator.serviceWorker)
              Object.defineProperty(navigator.serviceWorker, "register", {
                value: () =>
                  Promise.reject(
                    new Error("Service worker desabilitado na captura"),
                  ),
              });
            Object.defineProperty(window, "WebSocket", {
              value: class {
                constructor() {
                  throw new Error("WebSocket desabilitado na captura");
                }
              },
            });
            Object.defineProperty(window, "EventSource", {
              value: class {
                constructor() {
                  throw new Error("EventSource desabilitado na captura");
                }
              },
            });
          });
          page.setDefaultTimeout(opts.timeout);
          await page.setRequestInterception(true);
          page.on("requestfailed", (req) => {
            if (req.failure()?.errorText !== "net::ERR_BLOCKED_BY_CLIENT")
              captura.recursos_falhos++;
          });
          page.on("request", (req) => {
            const permitido = permitirRequisicao(req, base, robot, hora, modo);
            if (permitido) req.continue().catch(() => {});
            else {
              captura.recursos_bloqueados++;
              req.abort("blockedbyclient").catch(() => {});
            }
          });
          const resposta = await page.goto(enderecoHora(url, hora, modo), {
            waitUntil: "domcontentloaded",
            timeout: opts.timeout,
          });
          item.http ??= resposta?.status() ?? null;
          const final = normalizar(page.url(), base);
          captura.url_final = final;
          captura.http_final = resposta?.status() ?? null;
          captura.redirecionamentos = (resposta?.request().redirectChain() || [])
            .map((req) => ({
              url: normalizar(req.url(), base),
              http: req.response()?.status() ?? null,
            }))
            .filter((passo) => passo.url);
          const alias = redirecionamento(resposta, final, url);
          if (alias) {
            item.http = alias.status;
            item.redireciona = alias.destino;
            item.redirecionamentos = captura.redirecionamentos;
            item.http_final = captura.http_final;
            item.capturas.pop();
            const excedeu = juntar(
              fila,
              vistos,
              [alias.destino],
              base,
              opts.limite,
            );
            catalogo.limite_atingido ||= excedeu;
            break;
          }
          if (final !== url)
            throw new Error("redirecionamento ou URL final diferente");
          if (!resposta || resposta.status() >= 400)
            throw new Error(`HTTP ${resposta?.status() ?? "indisponível"}`);
          if (!descobriu) {
            descobriu = true;
            const excedeu = juntar(
              fila,
              vistos,
              await page.$$eval("a[href]", (as) => as.map((a) => a.href)),
              base,
              opts.limite,
            );
            catalogo.limite_atingido ||= excedeu;
          }
          await page.evaluate(async () => {
            const email =
              /[a-z0-9.!#$%&'*+\/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+/gi;
            const walker = document.createTreeWalker(
              document.body,
              NodeFilter.SHOW_TEXT,
            );
            while (walker.nextNode())
              walker.currentNode.nodeValue =
                walker.currentNode.nodeValue.replace(email, "[e-mail oculto]");
            for (const el of document.querySelectorAll("input,textarea")) {
              if (el.type === "email") el.value = "";
              else if (el.value)
                el.value = el.value.replace(email, "[e-mail oculto]");
            }
            for (const el of document.querySelectorAll(
              "[placeholder],[title],[alt]",
            ))
              for (const attr of ["placeholder", "title", "alt"])
                if (el.hasAttribute(attr))
                  el.setAttribute(
                    attr,
                    el.getAttribute(attr).replace(email, "[e-mail oculto]"),
                  );
            await Promise.race([
              document.fonts.ready,
              new Promise((r) => setTimeout(r, 3000)),
            ]);
            window.scrollTo(0, document.body.scrollHeight);
          });
          await new Promise((r) => setTimeout(r, 500));
          await page.evaluate(() => window.scrollTo(0, 0));
          await new Promise((r) => setTimeout(r, 500));
          const prefixo =
            `${nome(url)}-${opts.larguraPersonalizada ? `${rotulo}-${width}` : rotulo}` +
            (modo ? `-${modo}` : hora == null ? "" : `-h${hora}`);
          const imagem = `${prefixo}.webp`;
          await page.screenshot({
            path: path.join(rodada, imagem),
            type: "webp",
            quality: 80,
            fullPage: true,
          });
          captura.imagem = imagem;
          const bytesImagem = await readFile(path.join(rodada, imagem));
          captura.imagem_sha256 = hash(bytesImagem);
          captura.imagem_bytes = bytesImagem.length;
          if (!opts.semVideo) {
            await page.evaluate(() => {
              const ponto = document.createElement("div");
              ponto.style.cssText =
                "position:fixed;left:0;top:0;width:1px;height:1px;z-index:2147483647;pointer-events:none";
              document.documentElement.append(ponto);
              let i = 0;
              function quadro() {
                ponto.style.background =
                  i++ % 2 ? "rgba(0,0,0,.01)" : "rgba(0,0,0,.02)";
                requestAnimationFrame(quadro);
              }
              requestAnimationFrame(quadro);
            });
            const video = `${prefixo}.webm`;
            const gravador = await page.screencast({
              path: path.join(rodada, video),
              fps: 15,
              quality: 50,
            });
            await page.evaluate((ms) => {
              const inicio = performance.now();
              function rolar(t) {
                const p = Math.min((t - inicio) / ms, 1);
                window.scrollTo(
                  0,
                  (document.documentElement.scrollHeight - innerHeight) * p,
                );
                if (p < 1) requestAnimationFrame(rolar);
              }
              requestAnimationFrame(rolar);
            }, opts.duracao * 1000);
            await new Promise((r) => setTimeout(r, opts.duracao * 1000));
            await gravador.stop();
            const bytesVideo = await readFile(path.join(rodada, video));
            if (bytesVideo.length < 1024) throw new Error("vídeo vazio");
            captura.video = video;
            captura.video_sha256 = hash(bytesVideo);
            captura.video_bytes = bytesVideo.length;
          }
        } catch (e) {
          captura.falha =
            e.message.startsWith("HTTP ") || e.message === "vídeo vazio"
              ? e.message
              : "captura indisponível ou timeout";
          item.falha ||= captura.falha;
        } finally {
          await ctx.close();
        }
      }
    }
  } finally {
    await browser.close();
  }
  catalogo.fim = new Date().toISOString();
  await writeFile(
    path.join(rodada, "manifest.json"),
    JSON.stringify(catalogo, null, 2) + "\n",
    { mode: 0o600 },
  );
  await writeFile(path.join(rodada, "index.html"), htmlIndice(catalogo), {
    mode: 0o600,
  });
  console.log(
    `Catálogo público: ${rodada} · ${catalogo.paginas.length} páginas · ${catalogo.paginas.filter((p) => p.falha).length} falhas`,
  );
  return catalogo;
}
export function argumentos(argv) {
  const o = {
    url: null,
    saida: null,
    limite: 100,
    timeout: 20000,
    duracao: 3,
    chromium: process.env.CHROMIUM_PATH || "/usr/bin/google-chrome",
    sha: null,
    larguras: null,
    horas: null,
    modos: null,
    paginas: null,
    semVideo: false,
  };
  const nomes = {
    "--url": "url",
    "--saida": "saida",
    "--limite": "limite",
    "--timeout": "timeout",
    "--duracao": "duracao",
    "--chromium": "chromium",
    "--sha": "sha",
    "--larguras": "larguras",
    "--horas": "horas",
    "--modos": "modos",
    "--paginas": "paginas",
  };
  for (let i = 0; i < argv.length; i++) {
    const argumento = argv[i];
    if (
      argumento === "--storage-state" ||
      argumento.startsWith("--storage-state=")
    )
      throw new Error("Captura autenticada de Membros indisponível.");
    if (argumento === "--sem-video") {
      o.semVideo = true;
      continue;
    }
    if (!Object.hasOwn(nomes, argumento) || !argv[i + 1])
      throw new Error("Argumento inválido ou sem valor.");
    o[nomes[argumento]] = argv[++i];
  }
  for (const n of ["limite", "timeout", "duracao"]) o[n] = Number(o[n]);
  if (
    !o.url ||
    !o.saida ||
    !Number.isInteger(o.limite) ||
    o.limite < 1 ||
    o.limite > 1000 ||
    !Number.isInteger(o.timeout) ||
    o.timeout < 1000 ||
    o.timeout > 120000 ||
    !Number.isInteger(o.duracao) ||
    o.duracao < 1 ||
    o.duracao > 30
  )
    throw new Error("Informe --url, --saida e limites válidos.");
  const u = new URL(o.url);
  if (!normalizar(u.href, u.origin) || u.search || u.hash)
    throw new Error("URL inicial inválida.");
  o.larguraPersonalizada = o.larguras !== null;
  o.larguras =
    o.larguras === null
      ? LARGURAS_PADRAO
      : listaInteiros(o.larguras, "--larguras", 200, 4000, LIMITE_LARGURAS);
  if (o.horas !== null) o.horas = listaInteiros(o.horas, "--horas", 0, 23, 24);
  if (o.modos !== null) {
    if (o.horas !== null)
      throw new Error("--modos e --horas não podem ser usados juntos.");
    o.modos = listaModos(o.modos);
  }
  if (o.paginas !== null) {
    o.paginas = listaPaginas(o.paginas, u.origin);
    if (o.paginas.length > o.limite)
      throw new Error("--paginas excede --limite.");
  }
  if (o.sha && !/^[a-f0-9]{7,64}$/i.test(o.sha))
    throw new Error("SHA informado inválido.");
  return o;
}
if (
  process.argv[1] &&
  path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  try {
    await rodar(argumentos(process.argv.slice(2)));
  } catch (e) {
    const motivo = String(e.message)
      .replace(
        /[a-z0-9.!#$%&'*+\/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+/gi,
        "[e-mail oculto]",
      )
      .replace(/\?[^\s]+/g, "?[oculto]");
    console.error(`Captura interrompida: ${motivo}`);
    process.exitCode = 1;
  }
}
