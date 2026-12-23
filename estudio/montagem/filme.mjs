// Onde estão as peças de um filme: o projeto e o planos.json no repositório; voz, vídeos e saídas na pasta de dados.
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";
import { config } from "../configuracao.mjs";

export function filme(args) {
  const nome = (args.find(a => a.startsWith("--filme=")) ?? "--filme=hera").slice(8);
  return {
    nome, pasta: fileURLToPath(new URL(`../filmes/${nome}/`, import.meta.url)),
    planos: fileURLToPath(new URL(`../filmes/${nome}/planos.json`, import.meta.url)),
    voz: config("voz", nome), videos: config("videos", nome), saidas: config("saidas", nome),
    fonte: arquivo => resolve(config("fontes"), arquivo),
  };
}
