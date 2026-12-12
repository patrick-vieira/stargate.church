#!/usr/bin/env node
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import {
  chmod,
  mkdir,
  readFile,
  realpath,
  stat,
  writeFile,
} from "node:fs/promises";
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
export function normalizar(endereco, base, publico = true) {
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
      (publico && privado.test(caminho))
    )
      return null;
    return u.href;
  } catch {
    return null;
  }
}
export function permitirRequisicao(req, base, publico, robot) {
  const url = normalizar(req.url(), base, publico);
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
    (!query && robot.isAllowed(url, "StargateCaptura"))
  );
}
export function redirecionamento(resposta, final, original) {
  if (final === original) return null;
  const cadeia = resposta?.request().redirectChain() || [];
  if (!final || !cadeia.length) return null;
  const status = cadeia[0].response()?.status();
  return status >= 300 && status < 400 ? { destino: final, status } : null;
}
export function juntar(fila, vistos, links, base, publico, limite) {
  let truncado = false;
  for (const link of links) {
    const url = normalizar(link, base, publico);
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
function emRepositorio(dir) {
  try {
    execFileSync("git", ["-C", dir, "rev-parse", "--show-toplevel"], {
      stdio: "ignore",
    });
    return true;
  } catch {
    return false;
  }
}
async function protegido(arquivo) {
  try {
    const real = await realpath(arquivo),
      info = await stat(real);
    if (emRepositorio(path.dirname(real)) || info.mode & 0o077)
      throw new Error("permissão ou localização inválida");
    const estado = JSON.parse(await readFile(real, "utf8"));
    return {
      cookies: Array.isArray(estado.cookies) ? estado.cookies : [],
      origins: Array.isArray(estado.origins) ? estado.origins : [],
    };
  } catch {
    throw new Error(
      "Storage state inválido ou inacessível; use arquivo fora do Git com permissão 0600.",
    );
  }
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
export async function sitemaps(base, robot, publico) {
  const fila = [new URL("/sitemap.xml", base).href, ...robot.getSitemaps()];
  const vistos = new Set(),
    paginas = [];
  while (fila.length && vistos.size < 10) {
    const url = normalizar(fila.shift(), base, publico);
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
export function htmlIndice(catalogo) {
  const linhas = catalogo.paginas
    .map(
      (p) =>
        `<section><h2>${escapar(p.url)}</h2><p>HTTP ${p.http ?? "indisponível"} · ${escapar(p.horario)} · ${escapar(p.redireciona ? `redireciona para ${p.redireciona}` : p.falha || "OK")}</p>${p.capturas.map((c) => `<p>${escapar(c.viewport)}: ${c.imagem ? `<a href="${escapar(c.imagem)}"><img src="${escapar(c.imagem)}" alt="Captura ${escapar(c.viewport)}"></a>` : "imagem indisponível"} · ${c.video ? `<a href="${escapar(c.video)}">vídeo</a>` : "vídeo indisponível"}</p>`).join("")}</section>`,
    )
    .join("");
  return `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>Catálogo Stargate</title><style>body{font:16px sans-serif;max-width:70rem;margin:2rem auto;padding:0 1rem;overflow-wrap:anywhere}section{break-inside:avoid;border-top:1px solid #bbb;padding:1rem 0}img{display:block;max-width:100%;height:auto;border:1px solid #bbb}a{color:#164b43}</style><h1>Catálogo Stargate</h1><p>${escapar(catalogo.inicio)} · ${escapar(catalogo.versao || "SHA indisponível")} · ${escapar(catalogo.escopo)}</p><p>${escapar(catalogo.versao_fonte)} · ${catalogo.paginas.length} páginas · ${catalogo.limite_atingido ? "limite atingido; mapa possivelmente incompleto" : "limite não atingido"}</p><p>${(catalogo.lacunas || []).map(escapar).join(" ")}</p><p><a href="manifest.json">Manifesto e detalhes da rodada</a></p>${linhas}</html>`;
}
async function rodar(opts) {
  const base = new URL(opts.url).origin,
    publico = !opts.estado;
  const estado = opts.estado ? await protegido(opts.estado) : null;
  const saida = path.resolve(opts.saida);
  await mkdir(saida, { recursive: true, mode: 0o700 });
  const real = await realpath(saida);
  if (!publico && emRepositorio(real))
    throw new Error("Catálogo autenticado deve ficar fora do repositório.");
  if (!publico) await chmod(real, 0o700);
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
    escopo: publico ? "público" : "privado",
    lacunas: publico
      ? ["Conteúdo de membros não capturado: sem sessão autenticada."]
      : [],
    limite: opts.limite,
    limite_atingido: false,
    paginas: [],
  };
  const fila = [],
    vistos = new Set();
  catalogo.limite_atingido = juntar(
    fila,
    vistos,
    [opts.url, ...(await sitemaps(base, robot, publico))],
    base,
    publico,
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
      for (const [rotulo, width, height] of [
        ["computador", 1920, 1080],
        ["celular", 390, 844],
      ]) {
        const ctx = await browser.createBrowserContext(),
          page = await ctx.newPage();
        const captura = {
          viewport: `${rotulo} ${width}x${height}`,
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
          if (estado) {
            const cookies = estado.cookies.filter((c) => {
              const d = (c.domain || "").replace(/^\./, "");
              return d === new URL(base).hostname;
            });
            if (cookies.length) await ctx.setCookie(...cookies);
            await page.evaluateOnNewDocument((origins) => {
              const o = origins.find((x) => x.origin === location.origin);
              if (o)
                for (const v of o.localStorage || [])
                  localStorage.setItem(v.name, v.value);
            }, estado.origins);
          }
          page.setDefaultTimeout(opts.timeout);
          await page.setRequestInterception(true);
          page.on("requestfailed", (req) => {
            if (req.failure()?.errorText !== "net::ERR_BLOCKED_BY_CLIENT")
              captura.recursos_falhos++;
          });
          page.on("request", (req) => {
            const permitido = permitirRequisicao(req, base, publico, robot);
            if (permitido) req.continue().catch(() => {});
            else {
              captura.recursos_bloqueados++;
              req.abort("blockedbyclient").catch(() => {});
            }
          });
          const resposta = await page.goto(url, {
            waitUntil: "domcontentloaded",
            timeout: opts.timeout,
          });
          item.http ??= resposta?.status() ?? null;
          const final = normalizar(page.url(), base, publico);
          captura.url_final = final;
          captura.http_final = resposta?.status() ?? null;
          captura.redirecionamentos = (resposta?.request().redirectChain() || [])
            .map((req) => ({
              url: normalizar(req.url(), base, publico),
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
              publico,
              opts.limite,
            );
            catalogo.limite_atingido ||= excedeu;
            break;
          }
          if (final !== url)
            throw new Error("redirecionamento ou URL final diferente");
          if (!resposta || resposta.status() >= 400)
            throw new Error(`HTTP ${resposta?.status() ?? "indisponível"}`);
          if (rotulo === "computador") {
            const excedeu = juntar(
              fila,
              vistos,
              await page.$$eval("a[href]", (as) => as.map((a) => a.href)),
              base,
              publico,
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
          const prefixo = `${nome(url)}-${rotulo}`;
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
    `Catálogo ${publico ? `público: ${rodada}` : "privado guardado fora do Git"} · ${catalogo.paginas.length} páginas · ${catalogo.paginas.filter((p) => p.falha).length} falhas`,
  );
  return catalogo;
}
function argumentos(argv) {
  const o = {
    url: null,
    saida: null,
    limite: 100,
    timeout: 20000,
    duracao: 3,
    chromium: process.env.CHROMIUM_PATH || "/usr/bin/google-chrome",
    estado: null,
    sha: null,
  };
  const nomes = {
    "--url": "url",
    "--saida": "saida",
    "--limite": "limite",
    "--timeout": "timeout",
    "--duracao": "duracao",
    "--chromium": "chromium",
    "--storage-state": "estado",
    "--sha": "sha",
  };
  for (let i = 0; i < argv.length; i++) {
    if (!nomes[argv[i]] || !argv[i + 1])
      throw new Error("Argumento inválido ou sem valor.");
    o[nomes[argv[i]]] = argv[++i];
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
  if (
    !["http:", "https:"].includes(u.protocol) ||
    u.username ||
    u.password ||
    u.search ||
    u.hash
  )
    throw new Error("URL inicial inválida.");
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
