#!/usr/bin/env node
import { readFile, realpath, writeFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import path from "node:path";

export function comparar(a, b) {
  const antes = new Map(a.paginas.map((p) => [p.url, p])),
    depois = new Map(b.paginas.map((p) => [p.url, p]));
  return [...new Set([...antes.keys(), ...depois.keys()])].sort().map((url) => {
    const x = antes.get(url),
      y = depois.get(url);
    const chave = (c) => `${c.viewport}|${c.modo ?? ""}|${c.hora ?? ""}`;
    const telas = [
      ...new Set([
        ...(x?.capturas || []).map(chave),
        ...(y?.capturas || []).map(chave),
      ]),
    ].map((k) => {
      const p = x?.capturas.find((c) => chave(c) === k),
        q = y?.capturas.find((c) => chave(c) === k);
      return {
        viewport: (p || q).viewport,
        hora: (p || q).hora ?? null,
        modo: (p || q).modo ?? null,
        antes: p?.imagem || null,
        depois: q?.imagem || null,
        mudou:
          p?.imagem_sha256 && q?.imagem_sha256
            ? p.imagem_sha256 !== q.imagem_sha256
            : null,
      };
    });
    return {
      url,
      antes_http: x?.http ?? null,
      depois_http: y?.http ?? null,
      antes_falha: x?.falha ?? null,
      depois_falha: y?.falha ?? null,
      telas,
    };
  });
}
if (
  process.argv[1] &&
  path.resolve(process.argv[1]) === new URL(import.meta.url).pathname
) {
  try {
    const [antes, depois, saida] = process.argv.slice(2);
    if (!antes || !depois || !saida)
      throw new Error(
        "Uso: node comparar.mjs antes/manifest.json depois/manifest.json comparacao.json",
      );
    const a = JSON.parse(await readFile(antes, "utf8")),
      b = JSON.parse(await readFile(depois, "utf8"));
    if (a.escopo !== b.escopo || a.origem !== b.origem)
      throw new Error(
        "Catálogos de origens ou escopos diferentes não podem ser comparados.",
      );
    if (a.escopo === "privado") {
      const diretorio = await realpath(path.dirname(path.resolve(saida)));
      let emGit = false;
      try {
        execFileSync("git", ["-C", diretorio, "rev-parse", "--show-toplevel"], {
          stdio: "ignore",
        });
        emGit = true;
      } catch {}
      if (emGit)
        throw new Error(
          "Comparação privada deve ficar fora de qualquer repositório Git.",
        );
    }
    const resultado = {
      formato: 1,
      origem: a.origem,
      escopo: a.escopo,
      antes: {
        inicio: a.inicio,
        versao: a.versao,
        manifest: path.relative(
          path.dirname(path.resolve(saida)),
          path.resolve(antes),
        ),
      },
      depois: {
        inicio: b.inicio,
        versao: b.versao,
        manifest: path.relative(
          path.dirname(path.resolve(saida)),
          path.resolve(depois),
        ),
      },
      paginas: comparar(a, b),
    };
    await writeFile(saida, JSON.stringify(resultado, null, 2) + "\n", {
      mode: 0o600,
      flag: "wx",
    });
    console.log(`Comparação salva: ${resultado.paginas.length} URLs.`);
  } catch (e) {
    console.error(e.message);
    process.exitCode = 1;
  }
}
