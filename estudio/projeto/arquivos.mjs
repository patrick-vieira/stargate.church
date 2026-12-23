import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { config } from "../configuracao.mjs";

// sha256 de um ativo, ou null se o arquivo não existe.
export function somador(filme) {
  const pastas = {};
  return (pasta, arquivo) => {
    pastas[pasta] ??= config(pasta, filme);
    try {
      return createHash("sha256").update(readFileSync(resolve(pastas[pasta], arquivo))).digest("hex");
    } catch (e) {
      if (e.code === "ENOENT") return null;
      throw e;
    }
  };
}
