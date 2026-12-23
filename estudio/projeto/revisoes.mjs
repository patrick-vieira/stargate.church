// Cada salvamento é um arquivo novo em filmes/<filme>/revisoes/, que nunca muda.
import { existsSync, linkSync, mkdirSync, readdirSync, readFileSync, unlinkSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const pastaDoFilme = nome => fileURLToPath(new URL(`../filmes/${nome}/`, import.meta.url));

export function revisoes(pasta) {
  const dir = join(pasta, "revisoes");
  if (!existsSync(dir)) return [];
  return readdirSync(dir).filter(n => /^\d+\.json$/.test(n)).map(n => parseInt(n, 10)).sort((a, b) => a - b);
}

const caminho = (pasta, n) => join(pasta, "revisoes", `${String(n).padStart(4, "0")}.json`);

// O projeto em vigor: o arquivo pedido, a revisão mais nova ou, sem revisões, o projeto.json.
export function ler(pasta, arquivo) {
  const ultima = revisoes(pasta).at(-1);
  const origem = arquivo ? resolve(arquivo) : ultima ? caminho(pasta, ultima) : join(pasta, "projeto.json");
  return JSON.parse(readFileSync(origem, "utf8"));
}

export function salvar(pasta, projeto, { de, autor, frase, data = new Date().toISOString() }) {
  if (!autor?.trim() || !frase?.trim()) throw new Error("Diga quem salva (--autor) e o que mudou, numa frase (--frase).");
  const atual = revisoes(pasta).at(-1) ?? 0;
  const recusa = `Nada foi salvo: você partiu da revisão ${de}, mas a mais nova é outra. Abra a mais nova, refaça a sua mudança nela e salve de novo.`;
  if (de !== atual) throw new Error(recusa);
  const nova = { ...projeto, revisao: atual + 1, autor, data, frase };
  mkdirSync(join(pasta, "revisoes"), { recursive: true });
  const provisorio = join(pasta, "revisoes", `.${process.pid}.tmp`);
  writeFileSync(provisorio, JSON.stringify(nova, null, 1) + "\n");
  try {
    linkSync(provisorio, caminho(pasta, nova.revisao)); // falha se outra pessoa criou o mesmo número agora
  } catch (e) {
    if (e.code === "EEXIST") throw new Error(recusa);
    throw e;
  } finally {
    unlinkSync(provisorio);
  }
  return nova.revisao;
}
