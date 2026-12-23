// node --test projeto/*.test.mjs   (sem navegador, sem ffmpeg e sem os arquivos pesados)
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { converter } from "./formato.mjs";
import { ler, pastaDoFilme, revisoes, salvar } from "./revisoes.mjs";
import { validar } from "./validar.mjs";

const hera = arquivo => JSON.parse(readFileSync(join(pastaDoFilme("hera"), arquivo), "utf8"));
const somar = (pasta, arquivo) => `soma de ${pasta}/${arquivo}`; // todo arquivo «existe»
const projeto = () => converter(hera("planos.json"), hera("anotacoes.json"), somar, "hera");
const cena = (p, id) => p.cenas.find(c => c.id === id);

function recusa(estrago, frase, opcoes, soma = somar) {
  const p = projeto();
  estrago(p);
  const erros = validar(p, soma, opcoes);
  assert.ok(erros.some(e => frase.test(e)), erros.join("\n") || "nenhum erro");
  for (const e of erros) console.log(`    ${e}`);
}

test("aceita a Hera convertida", () => assert.deepEqual(validar(projeto(), somar), []));

test("o projeto.json do repositório é o que o conversor gera (fora as somas)", () => {
  const guardadas = new Map(hera("projeto.json").ativos.map(a => [a.id, a.sha256]));
  const novo = converter(hera("planos.json"), hera("anotacoes.json"), (p, a) => guardadas.get(`${p}:${a}`), "hera");
  assert.deepEqual(hera("projeto.json"), novo);
});

test("recusa buraco entre cenas", () => recusa(p => { cena(p, "2").inicio += 0.5; }, /^Cena 2: buraco de 0,5 s/));
test("recusa sobreposição", () => recusa(p => { cena(p, "2").inicio -= 0.5; }, /^Cena 2: sobrepõe 0,5 s/));
test("recusa trecho de vídeo mais curto que a cena", () =>
  recusa(p => { cena(p, "3B").conteudo.trecho[1] -= 1; }, /^Cena 3B: o trecho deixa um buraco de 1 s/));
test("recusa arquivo que falta", () =>
  recusa(() => {}, /^Cenas 5B, 5C: o arquivo videos\/sonda.*não existe/, {}, (p, a) => (a.startsWith("sonda") ? null : somar(p, a))));
test("recusa arquivo que mudou", () =>
  recusa(() => {}, /^Cena 2: o arquivo voz\/cena-2\.wav mudou/, {}, (p, a) => (a === "cena-2.wav" ? "outra" : somar(p, a))));
test("recusa texto sem fato", () => recusa(p => { delete cena(p, "1A").textos[0].fatos; }, /^Cena 1A: o texto «2022» não cita/));
test("recusa fala sem fato", () => recusa(p => { cena(p, "2").falas[0].fatos = []; }, /^Cena 2: a fala .*não cita nenhum fato/));
test("recusa fato que não existe", () => recusa(p => { cena(p, "1A").textos[0].fatos = [99]; }, /^Cena 1A: «2022» cita o fato 99/));
test("recusa o motor reservado", () => recusa(p => { cena(p, "1A").motor = "codigo3d"; }, /^Cena 1A: o motor «codigo3d»/));

test("o conversor recusa fala sem cena ou com cena que não existe", () => {
  const anotacoes = hera("anotacoes.json");
  delete anotacoes.falas["cena-5.wav"].cena;
  anotacoes.falas["cena-6.wav"].cena = "9Z";
  assert.throws(() => converter(hera("planos.json"), anotacoes, somar, "hera"), e =>
    /^Fala cena-5\.wav: não diz em que cena entra\. Ponha «cena»/m.test(e.message) &&
    /^Fala cena-6\.wav: a cena «9Z» não existe\. Corrija «cena»/m.test(e.message));
});

test("recusa trecho que começa antes do zero", () =>
  recusa(p => { const t = cena(p, "3B").conteudo.trecho; [t[0], t[1]] = [-1, -1 + t[1] - t[0]]; }, /^Cena 3B: o trecho começa antes do zero/));
test("recusa texto que entra antes do zero", () =>
  recusa(p => { cena(p, "1A").textos[0].entrada = -50; }, /^Cena 1A: o texto «2022» entra antes do zero/));
test("recusa texto que sai depois do fim do filme", () =>
  recusa(p => { cena(p, "1A").textos[0].saida = 999; }, /^Cena 1A: o texto «2022» sai depois do fim do filme/));

test("cartão passa no ensaio e é recusado na gravação final", () => {
  const cartao = p => Object.assign(cena(p, "1A"), { motor: "cartao", conteudo: { frase: "falta", azul: "#000000" } });
  const p = projeto();
  cartao(p);
  assert.deepEqual(validar(p, somar), []);
  recusa(cartao, /^Cena 1A: ainda é um cartão de «falta filmar»/, { final: true });
});

test("recusa fato só com o número", () =>
  recusa(p => { p.fatos.push({ id: 99 }); }, /^Fato 99: falta afirmacao, fonte, url, data, trecho\./));
test("recusa cena vazia com frase, sem estourar", () =>
  recusa(p => { p.cenas.push(null); }, /^Projeto: há uma cena vazia/));

test("origem e licença só pesam na gravação final", () => {
  const p = projeto();
  p.ativos[0].origem = "";
  assert.deepEqual(validar(p, somar), []);
  recusa(q => { q.ativos[0].origem = q.ativos[0].licenca = ""; }, /^Cenas 3B, 3C: .*sem origem e sem licença/, { final: true });
});

test("diz todos os erros de uma vez", () => {
  const p = projeto();
  cena(p, "1A").textos[0].fatos = [];
  cena(p, "2").inicio += 1;
  assert.ok(validar(p, () => null).length > 3);
});

test("duas gravações da mesma revisão: a segunda é recusada e a primeira fica inteira", () => {
  const pasta = mkdtempSync(join(tmpdir(), "revisoes-"));
  writeFileSync(join(pasta, "projeto.json"), JSON.stringify(projeto()));
  const base = ler(pasta);
  assert.equal(salvar(pasta, { ...base, titulo: "um" }, { de: 0, autor: "agente A", frase: "mudei o título" }), 1);
  const primeira = readFileSync(join(pasta, "revisoes", "0001.json"), "utf8");
  assert.throws(() => salvar(pasta, { ...base, titulo: "dois" }, { de: 0, autor: "agente B", frase: "outro título" }),
    /Nada foi salvo: você partiu da revisão 0/);
  assert.deepEqual(revisoes(pasta), [1]);
  assert.equal(readFileSync(join(pasta, "revisoes", "0001.json"), "utf8"), primeira);
  const { titulo, autor, frase, data, revisao } = ler(pasta);
  assert.deepEqual([titulo, autor, frase, revisao], ["um", "agente A", "mudei o título", 1]);
  assert.ok(!Number.isNaN(Date.parse(data)));
});

test("salvar.mjs exige autor, frase e a revisão de partida", () => {
  const r = spawnSync(process.execPath, [join(import.meta.dirname, "salvar.mjs")], { encoding: "utf8" });
  assert.equal(r.status, 1);
  assert.match(r.stderr, /--de=N/);
});
