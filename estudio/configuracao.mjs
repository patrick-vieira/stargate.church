// Um lugar só para o que muda de máquina para máquina. A variável de ambiente vale mais que o
// configuracao.local.json (fora do git). Também na linha de comando: node configuracao.mjs <chave> [nome]
import { existsSync, readFileSync, realpathSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const AQUI = fileURLToPath(new URL(".", import.meta.url));
const VARIAVEL = {
  navegador: "ESTUDIO_NAVEGADOR", puppeteer: "ESTUDIO_PUPPETEER", fontes: "ESTUDIO_FONTES",
  dados: "ESTUDIO_DADOS", malhas: "ESTUDIO_MALHAS", voz: "ESTUDIO_VOZ", videos: "ESTUDIO_VIDEOS",
  saidas: "ESTUDIO_SAIDAS", trava: "ESTUDIO_TRAVA",
};
// O que sai da pasta de dados quando não é dito: nome é o do mundo (malhas) ou o do filme.
const NOS_DADOS = {
  malhas: n => join("malhas", n), voz: n => join(n, "voz"), videos: n => join(n, "videos"),
  saidas: n => join(n, "saidas"), trava: () => "gravacao.lock",
};

function parar(frase) {
  console.error(frase);
  process.exit(2);
}

function informado(chave) {
  const variavel = process.env[VARIAVEL[chave]];
  if (variavel) return resolve(variavel);
  const arquivo = join(AQUI, "configuracao.local.json");
  if (!existsSync(arquivo)) return null;
  let local;
  try {
    local = JSON.parse(readFileSync(arquivo, "utf8"));
  } catch {
    parar("O estudio/configuracao.local.json não é um JSON válido: corrija o arquivo.");
  }
  return local[chave] ? resolve(AQUI, local[chave]) : null;
}

export function config(chave, nome = "hera") {
  if (!VARIAVEL[chave]) parar(`Não existe a chave de configuração «${chave}».`);
  const valor = informado(chave);
  if (valor) return valor;
  if (NOS_DADOS[chave]) return join(config("dados"), NOS_DADOS[chave](nome));
  return parar(`Falta «${chave}»: defina a variável ${VARIAVEL[chave]} ou a chave "${chave}" em estudio/configuracao.local.json (modelo em estudio/configuracao.exemplo.json).`);
}

if (process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url))) {
  console.log(config(...process.argv.slice(2)));
}
