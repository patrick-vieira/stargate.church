#!/usr/bin/env node
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { readFile, realpath } from "node:fs/promises";
import path from "node:path";

try {
  const manifesto = process.argv[2];
  if (!manifesto)
    throw new Error("Uso: node verificar.mjs rodada/manifest.json");
  const base = await realpath(path.dirname(manifesto)),
    dados = JSON.parse(await readFile(manifesto, "utf8"));
  let arquivos = 0,
    videos = 0,
    falhas = 0;
  for (const pagina of dados.paginas) {
    if (pagina.falha && !pagina.capturas.some((c) => c.falha)) falhas++;
    for (const captura of pagina.capturas) {
      if (captura.falha) falhas++;
      for (const tipo of dados.sem_video ? ["imagem"] : ["imagem", "video"]) {
        const nome = captura[tipo];
        if (!nome) {
          if (!captura.falha) falhas++;
          continue;
        }
        try {
          if (path.basename(nome) !== nome) throw new Error("nome inválido");
          const arquivo = await realpath(path.join(base, nome));
          if (path.dirname(arquivo) !== base) throw new Error("fora da rodada");
          const bytes = await readFile(arquivo),
            hash = createHash("sha256").update(bytes).digest("hex");
          if (
            hash !== captura[`${tipo}_sha256`] ||
            bytes.length !== captura[`${tipo}_bytes`]
          )
            throw new Error("hash ou tamanho incorreto");
          if (tipo === "video") {
            const quadros = Number(
              execFileSync(
                "ffprobe",
                [
                  "-v",
                  "error",
                  "-select_streams",
                  "v:0",
                  "-count_frames",
                  "-show_entries",
                  "stream=nb_read_frames",
                  "-of",
                  "default=nw=1:nk=1",
                  arquivo,
                ],
                { encoding: "utf8" },
              ).trim(),
            );
            if (!Number.isInteger(quadros) || quadros < 1)
              throw new Error("vídeo sem quadros");
            videos++;
          }
          arquivos++;
        } catch {
          falhas++;
        }
      }
    }
  }
  console.log(
    `Verificados ${arquivos} arquivos, ${videos} vídeos; ${falhas} falhas.`,
  );
  if (falhas) process.exitCode = 1;
} catch (e) {
  console.error(`Verificação interrompida: ${e.message}`);
  process.exitCode = 1;
}
