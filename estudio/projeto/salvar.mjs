// Salva uma revisão nova do filme.
// Uso: node projeto/salvar.mjs [--filme=hera] --de=N --autor=quem --frase="o que mudou" editado.json
import { readFileSync } from "node:fs";
import { pastaDoFilme, salvar } from "./revisoes.mjs";

const args = process.argv.slice(2);
const opcao = chave => args.find(a => a.startsWith(`--${chave}=`))?.slice(chave.length + 3);
const arquivo = args.find(a => !a.startsWith("--"));
try {
  if (!arquivo || !/^\d+$/.test(opcao("de") ?? "")) throw new Error("Diga o arquivo editado e a revisão de que você partiu (--de=N).");
  const n = salvar(pastaDoFilme(opcao("filme") ?? "hera"), JSON.parse(readFileSync(arquivo, "utf8")),
    { de: Number(opcao("de")), autor: opcao("autor"), frase: opcao("frase") });
  console.log(`Salvo: revisão ${n}.`);
} catch (e) {
  console.error(e.message);
  process.exit(1);
}
