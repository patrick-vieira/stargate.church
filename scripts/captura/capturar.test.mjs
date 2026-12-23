import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtemp, readdir, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { normalizar, juntar } from "./capturar.mjs";

const origem = "https://exemplo.test/";
test("CLI recusa estado de sessão antes de preparar a rodada", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "captura-publica-"));
  try {
    const estado = path.join(dir, "sessao-ficticia.json");
    await writeFile(estado, '{"cookies":[{"name":"fixture","value":"ficticio"}]}', {
      mode: 0o600,
    });
    const comando = new URL("./capturar.mjs", import.meta.url).pathname;
    const args = [comando, "--url", origem, "--saida", path.join(dir, "saida")];
    for (const opcao of [
      ["--storage-state", estado],
      [`--storage-state=${estado}`],
    ]) {
      assert.throws(
        () => execFileSync(process.execPath, [...args, ...opcao], { stdio: "pipe" }),
        (erro) =>
          erro.status === 1 &&
          erro.stderr.toString().trim() ===
            "Captura interrompida: Captura autenticada de Membros indisponível.",
      );
    }
    assert.deepEqual(await readdir(dir), ["sessao-ficticia.json"]);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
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
});
test("ciclos, fragmentos e repetição não excedem limite", () => {
  const fila = [],
    vistos = new Set();
  assert.equal(
    juntar(fila, vistos, ["/a#x", "/a#y", "/b", "/c"], origem, 2),
    true,
  );
  juntar(fila, vistos, ["/a", "/b"], origem, 2);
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
      urls = await sitemaps(origem, robot),
      fila = [],
      vistos = new Set();
    juntar(fila, vistos, urls, origem, 10);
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
  assert.equal(permitirRequisicao(req(origem), origem, robot), true);
  assert.equal(
    permitirRequisicao(req(origem, "POST"), origem, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req(origem, "GET", "fetch", false), origem, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req(origem + "?acao=logout"), origem, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req("https://outro.test/"), origem, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req(origem + "negado/"), origem, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(req(origem + "membros/"), origem, robot),
    false,
  );
  assert.equal(
    permitirRequisicao(
      req(origem + "imagem.webp?v=1", "GET", "image", false),
      origem,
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

test("larguras: padrão, alturas previsíveis e valores inválidos", async () => {
  const { argumentos, telaDe } = await import("./capturar.mjs");
  const base = ["--url", origem, "--saida", "/tmp/x"];
  const o = argumentos(base);
  assert.deepEqual(o.larguras, [1920, 390]);
  assert.equal(o.horas, null);
  assert.equal(o.paginas, null);
  assert.equal(o.semVideo, false);
  assert.deepEqual(argumentos([...base, "--larguras", "1440,1920,390"]).larguras, [1440, 1920, 390]);
  assert.equal(telaDe(1440).viewport, "computador 1440x900");
  assert.equal(telaDe(1920).viewport, "computador 1920x1080");
  assert.equal(telaDe(390).viewport, "celular 390x844");
  for (const ruim of ["abc", "1440,", "1440,1440", "100", "9999", "-5", "1e3", "1440;390", "1,2,3,4,5,6,7,8,9"])
    assert.throws(() => argumentos([...base, "--larguras", ruim]), /--larguras inválido/);
});

test("horas: só inteiros de 0 a 23", async () => {
  const { argumentos } = await import("./capturar.mjs");
  const base = ["--url", origem, "--saida", "/tmp/x"];
  assert.deepEqual(argumentos([...base, "--horas", "12,22"]).horas, [12, 22]);
  assert.deepEqual(argumentos([...base, "--horas", "0,23"]).horas, [0, 23]);
  for (const ruim of ["24", "-1", "12.5", "x", "12,12", "12,", "12 ,22", "1e1"])
    assert.throws(() => argumentos([...base, "--horas", ruim]), /--horas inválido/);
});

test("páginas: só caminhos da mesma origem e sem recusas de segurança", async () => {
  const { argumentos } = await import("./capturar.mjs");
  const base = ["--url", origem, "--saida", "/tmp/x"];
  assert.deepEqual(argumentos([...base, "--paginas", "/noticias/,/,/"]).paginas, [
    "https://exemplo.test/noticias/",
    "https://exemplo.test/",
  ]);
  for (const ruim of [
    "noticias/",
    "//outro.test/",
    "https://outro.test/",
    "/a/?x=1",
    "/a/#b",
    "/admin/",
    "/membros/",
    "/conta/logout/",
    "/a b/",
    "/\\outro.test",
  ])
    assert.throws(() => argumentos([...base, "--paginas", ruim]), /--paginas inválido/, ruim);
  for (const op of ["--larguras", "--horas", "--paginas"])
    assert.throws(() => argumentos([...base, op, ""]), /inválido/);
  assert.throws(() => argumentos([...base, "--paginas", "/a/,/b/", "--limite", "1"]), /excede/);
});

test("--sem-video é opção sem valor; --storage-state continua recusado", async () => {
  const { argumentos } = await import("./capturar.mjs");
  const base = ["--url", origem, "--saida", "/tmp/x"];
  assert.equal(argumentos([...base, "--sem-video"]).semVideo, true);
  assert.equal(argumentos(["--sem-video", ...base]).semVideo, true);
  assert.throws(() => argumentos([...base, "--sem-video", "--storage-state", "x"]), /Membros/);
});

test("navegação aceita só ?hora=N escolhido pela ferramenta", async () => {
  const { permitirRequisicao, enderecoHora } = await import("./capturar.mjs");
  const robot = { isAllowed: () => true };
  const req = (url) => ({
    url: () => url,
    method: () => "GET",
    resourceType: () => "document",
    isNavigationRequest: () => true,
  });
  assert.equal(enderecoHora(origem + "a/", 22), origem + "a/?hora=22");
  assert.equal(enderecoHora(origem + "a/", null), origem + "a/");
  assert.equal(permitirRequisicao(req(origem + "?hora=22"), origem, robot, 22), true);
  assert.equal(permitirRequisicao(req(origem + "?hora=22"), origem, robot, null), false);
  assert.equal(permitirRequisicao(req(origem + "?hora=12"), origem, robot, 22), false);
  assert.equal(permitirRequisicao(req(origem + "?hora=22&x=1"), origem, robot, 22), false);
  assert.equal(permitirRequisicao(req(origem), origem, robot, 22), true);
});

test("índice, verificador e comparador entendem hora e rodada sem vídeo", async () => {
  const { htmlIndice } = await import("./capturar.mjs");
  const { comparar } = await import("./comparar.mjs");
  const cap = (hora, hash) => ({
    viewport: "computador 1440x900",
    hora,
    imagem: `a-${hora}.webp`,
    imagem_sha256: hash,
  });
  const html = htmlIndice({
    inicio: "i", escopo: "público", versao_fonte: "v", limite_atingido: false, sem_video: true,
    paginas: [{ url: "https://exemplo.test/", horario: "h", http: 200, capturas: [cap(12, "a")] }],
  });
  assert.match(html, /1440x900 · 12h/);
  assert.doesNotMatch(html, /vídeo/);
  const r = comparar(
    { paginas: [{ url: "u", capturas: [cap(12, "a"), cap(22, "b")] }] },
    { paginas: [{ url: "u", capturas: [cap(12, "a"), cap(22, "c")] }] },
  );
  assert.deepEqual(r[0].telas.map((t) => [t.hora, t.mudou]), [[12, false], [22, true]]);
  // manifesto antigo (sem hora) continua legível
  const antigo = { paginas: [{ url: "u", capturas: [{ viewport: "celular 390x844", imagem: "x", imagem_sha256: "a" }] }] };
  const r2 = comparar(antigo, antigo);
  assert.deepEqual([r2[0].telas[0].hora, r2[0].telas[0].mudou], [null, false]);
  const dir = await mkdtemp(path.join(os.tmpdir(), "captura-teste-"));
  try {
    const manifesto = path.join(dir, "manifest.json");
    const bytes = Buffer.from("imagem");
    const { createHash } = await import("node:crypto");
    await writeFile(path.join(dir, "a.webp"), bytes);
    const c = { viewport: "celular 390x844", imagem: "a.webp", video: null, imagem_sha256: createHash("sha256").update(bytes).digest("hex"), imagem_bytes: bytes.length };
    const verificar = new URL("./verificar.mjs", import.meta.url).pathname;
    await writeFile(manifesto, JSON.stringify({ sem_video: true, paginas: [{ capturas: [c] }] }));
    assert.match(execFileSync(process.execPath, [verificar, manifesto]).toString(), /1 arquivos, 0 vídeos; 0 falhas/);
    await writeFile(manifesto, JSON.stringify({ paginas: [{ capturas: [c] }] }));
    assert.throws(() => execFileSync(process.execPath, [verificar, manifesto], { stdio: "pipe" }), { status: 1 });
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("--modos: tabela fixa, valor inválido e uso junto de --horas", async () => {
  const { argumentos, MODOS, consultaDe, enderecoHora } = await import("./capturar.mjs");
  const base = ["--url", origem, "--saida", "/tmp/x"];
  assert.equal(argumentos(base).modos, null);
  assert.deepEqual(argumentos([...base, "--modos", "claro,escuro"]).modos, ["claro", "escuro"]);
  assert.deepEqual(argumentos([...base, "--modos", "escuro"]).modos, ["escuro"]);
  for (const ruim of ["sepia", "claro,claro", "claro,", "0", "claro,escuro,claro", "CLARO", "constructor"])
    assert.throws(() => argumentos([...base, "--modos", ruim]), /--modos inválido/, ruim);
  assert.throws(() => argumentos([...base, "--modos", "claro", "--horas", "12"]), /não podem ser usados juntos/);
  assert.throws(() => argumentos([...base, "--horas", "12", "--modos", "claro"]), /não podem ser usados juntos/);
  assert.equal(consultaDe(null, "claro"), "?estilo=0&hora=12");
  assert.equal(consultaDe(null, "escuro"), "?estilo=3&hora=22");
  assert.equal(enderecoHora(origem + "a/", 12, "escuro"), origem + "a/?estilo=3&hora=22");
  assert.throws(() => consultaDe(null, "sepia"), /--modos inválido/);
  assert.equal(Object.isFrozen(MODOS), true);
});

test("navegação em modo aceita só a consulta fixa do modo", async () => {
  const { permitirRequisicao } = await import("./capturar.mjs");
  const robot = { isAllowed: () => true };
  const req = (url) => ({ url: () => url, method: () => "GET", resourceType: () => "document", isNavigationRequest: () => true });
  assert.equal(permitirRequisicao(req(origem + "?estilo=0&hora=12"), origem, robot, 12, "claro"), true);
  assert.equal(permitirRequisicao(req(origem + "?estilo=3&hora=22"), origem, robot, 22, "escuro"), true);
  assert.equal(permitirRequisicao(req(origem + "?estilo=3&hora=22"), origem, robot, 12, "claro"), false);
  assert.equal(permitirRequisicao(req(origem + "?estilo=1&hora=22"), origem, robot, 22, "escuro"), false);
  assert.equal(permitirRequisicao(req(origem + "?estilo=3"), origem, robot, 22, "escuro"), false);
  assert.equal(permitirRequisicao(req(origem + "?estilo=0&hora=12"), origem, robot, null, null), false);
});

test("índice e comparador distinguem o modo; manifesto antigo segue legível", async () => {
  const { htmlIndice } = await import("./capturar.mjs");
  const { comparar } = await import("./comparar.mjs");
  const cap = (modo, hash) => ({
    viewport: "computador 1440x900",
    hora: modo === "claro" ? 12 : 22,
    modo,
    estilo: modo === "claro" ? 0 : 3,
    imagem: `a-${modo}.webp`,
    imagem_sha256: hash,
  });
  const html = htmlIndice({
    inicio: "i", escopo: "público", versao_fonte: "v", limite_atingido: false, sem_video: true,
    paginas: [{ url: "https://exemplo.test/", horario: "h", http: 200, capturas: [cap("claro", "a"), cap("escuro", "b")] }],
  });
  assert.match(html, /1440x900 · claro/);
  assert.match(html, /1440x900 · escuro/);
  const r = comparar(
    { paginas: [{ url: "u", capturas: [cap("claro", "a"), cap("escuro", "b")] }] },
    { paginas: [{ url: "u", capturas: [cap("claro", "a"), cap("escuro", "c")] }] },
  );
  assert.deepEqual(r[0].telas.map((t) => [t.modo, t.mudou]), [["claro", false], ["escuro", true]]);
  // rodada antiga (só hora) contra rodada nova com modo: não casam por engano
  const antiga = { paginas: [{ url: "u", capturas: [{ viewport: "computador 1440x900", hora: 12, imagem: "x", imagem_sha256: "a" }] }] };
  const mista = comparar(antiga, { paginas: [{ url: "u", capturas: [cap("claro", "a")] }] });
  assert.equal(mista[0].telas.length, 2);
  assert.deepEqual(mista[0].telas.map((t) => t.mudou), [null, null]);
});
