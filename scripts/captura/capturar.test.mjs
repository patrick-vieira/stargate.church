import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { normalizar, juntar } from "./capturar.mjs";

const origem = "https://exemplo.test/";
test("verificador acusa falha de página sem capturas", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "captura-teste-"));
  try {
    const manifesto = path.join(dir, "manifest.json");
    await writeFile(manifesto, JSON.stringify({ paginas: [{ falha: "robots", capturas: [] }] }));
    assert.throws(() => execFileSync(process.execPath, [new URL("./verificar.mjs", import.meta.url).pathname, manifesto], { stdio: "pipe" }), { status: 1 });
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
test("normaliza e rejeita rotas inseguras, origem externa e credenciais", () => {
  assert.equal(
    normalizar("/pagina/?token=segredo#ato", origem),
    "https://exemplo.test/pagina/",
  );
  for (const u of [
    "https://outro.test/",
    "https://pessoa@exemplo.test/",
    "/admin/",
    "/conta/logout/",
    "/redefinir/abc",
    "/membros/",
  ])
    assert.equal(normalizar(u, origem), null);
  assert.equal(
    normalizar(
      "/noticias/uma-materia-com-um-titulo-editorial-bastante-longo/",
      origem,
    ),
    "https://exemplo.test/noticias/uma-materia-com-um-titulo-editorial-bastante-longo/",
  );
  assert.equal(
    normalizar("/membros/", origem, false),
    "https://exemplo.test/membros/",
  );
});
test("ciclos, fragmentos e repetição não excedem limite", () => {
  const fila = [],
    vistos = new Set();
  assert.equal(
    juntar(fila, vistos, ["/a#x", "/a#y", "/b", "/c"], origem, true, 2),
    true,
  );
  juntar(fila, vistos, ["/a", "/b"], origem, true, 2);
  assert.deepEqual(fila, ["https://exemplo.test/a", "https://exemplo.test/b"]);
  assert.equal(vistos.size, 2);
});

test("comparação distingue alteração, ausência e falhas", async () => {
  const { comparar } = await import("./comparar.mjs");
  const captura = (hash) => ({
    viewport: "celular 390x844",
    imagem: "celular.webp",
    imagem_sha256: hash,
  });
  const antes = {
    paginas: [
      { url: "https://exemplo.test/a", http: 200, capturas: [captura("a")] },
      { url: "https://exemplo.test/b", http: 200, capturas: [] },
    ],
  };
  const depois = {
    paginas: [
      { url: "https://exemplo.test/a", http: 200, capturas: [captura("b")] },
      {
        url: "https://exemplo.test/c",
        http: 500,
        falha: "HTTP 500",
        capturas: [],
      },
    ],
  };
  const r = comparar(antes, depois);
  assert.equal(r[0].telas[0].mudou, true);
  assert.equal(r[1].depois_http, null);
  assert.equal(r[2].depois_falha, "HTTP 500");
});

test("robots indisponível fecha captura; sitemap filtra origem e tolera erro", async () => {
  const { regras, sitemaps } = await import("./capturar.mjs");
  const real = globalThis.fetch;
  try {
    globalThis.fetch = async () =>
      new Response("indisponível", { status: 503 });
    await assert.rejects(regras(origem), /robots.txt indisponível/);
    globalThis.fetch = async (url) =>
      new Response(
        url.endsWith("/robots.txt")
          ? "User-agent: *\nDisallow: /segredo/"
          : "<urlset><url><loc>https://exemplo.test/ok</loc></url><url><loc>https://outra.test/fora</loc></url></urlset>",
        { status: 200 },
      );
    const robot = await regras(origem),
      urls = await sitemaps(origem, robot, true),
      fila = [],
      vistos = new Set();
    juntar(fila, vistos, urls, origem, true, 10);
    assert.deepEqual(fila, ["https://exemplo.test/ok"]);
    assert.equal(
      robot.isAllowed("https://exemplo.test/segredo/", "StargateCaptura"),
      false,
    );
  } finally {
    globalThis.fetch = real;
  }
});

test("interceptação impede métodos, efeitos, navegação por query e origem externa", async () => {
  const { permitirRequisicao } = await import("./capturar.mjs");
  const robot = { isAllowed: (url) => !url.endsWith("/negado/") };
  const req = (url, method = "GET", tipo = "document", nav = true) => ({
    url: () => url,
    method: () => method,
    resourceType: () => tipo,
    isNavigationRequest: () => nav,
  });
  assert.equal(permitirRequisicao(req(origem), origem, true, robot), true);
  assert.equal(
    permitirRequisicao(req(origem, "POST"), origem, true, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req(origem, "GET", "fetch", false), origem, true, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req(origem + "?acao=logout"), origem, true, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req("https://outro.test/"), origem, true, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req(origem + "negado/"), origem, true, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(
      req(origem + "imagem.webp?v=1", "GET", "image", false),
      origem,
      true,
      robot,
    ),
    true,
  );
});

test("registrar alias só para redirecionamento HTTP real", async () => {
  const { redirecionamento } = await import("./capturar.mjs");
  const resposta = {
    request: () => ({
      redirectChain: () => [{ response: () => ({ status: () => 301 }) }],
    }),
  };
  assert.deepEqual(
    redirecionamento(resposta, origem + "final/", origem + "alias/"),
    { destino: origem + "final/", status: 301 },
  );
  assert.equal(
    redirecionamento(resposta, origem + "alias/", origem + "alias/"),
    null,
  );
  assert.equal(
    redirecionamento(null, origem + "final/", origem + "alias/"),
    null,
  );
});
