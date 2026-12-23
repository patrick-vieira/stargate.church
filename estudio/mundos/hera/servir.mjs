// O servidor do mundo da Hera: a pasta do Estúdio, com as malhas vindas da pasta de dados.
import { fileURLToPath } from "node:url";
import { config } from "../../configuracao.mjs";
import { servir } from "../../motor/servidor.mjs";

export const RAIZ = fileURLToPath(new URL("../..", import.meta.url)).replace(/\/$/, "");
export const servirHera = aoQuadro => servir(RAIZ, aoQuadro, { "/mundos/hera/modelo/": config("malhas", "hera") });
