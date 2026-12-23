// Gera o projeto.json de um filme a partir do planos.json e do anotacoes.json.
// Uso: node projeto/converter.mjs [--filme=hera] [saida.json]
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { somador } from "./arquivos.mjs";
import { converter } from "./formato.mjs";
import { pastaDoFilme, revisoes } from "./revisoes.mjs";

const args = process.argv.slice(2);
const nome = (args.find(a => a.startsWith("--filme=")) ?? "--filme=hera").slice(8);
const pasta = pastaDoFilme(nome);
const ler = arquivo => JSON.parse(readFileSync(join(pasta, arquivo), "utf8"));
const anotacoes = existsSync(join(pasta, "anotacoes.json")) ? ler("anotacoes.json") : {};
let projeto;
try {
  projeto = converter(ler("planos.json"), anotacoes, somador(nome), nome);
} catch (e) {
  console.error(e.message);
  process.exit(1);
}
const saida = resolve(args.find(a => !a.startsWith("--")) ?? join(pasta, "projeto.json"));
writeFileSync(saida, JSON.stringify(projeto, null, 1) + "\n");
console.log("pronto:", saida);
for (const a of projeto.ativos) if (!a.sha256) console.log(`aviso: não achei ${a.pasta}/${a.arquivo}; ficou sem sha256.`);
if (revisoes(pasta).length) console.log("aviso: este filme já tem revisões salvas; a montagem usa a mais nova delas, não este arquivo.");
