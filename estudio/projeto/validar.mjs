// Recusa o que estragaria uma gravação, tudo numa passada.
// Uso: node projeto/validar.mjs [--filme=hera] [--final] [--projeto=arquivo.json]
import { realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { somador } from "./arquivos.mjs";
import { MOTORES, VERSAO } from "./formato.mjs";
import { ler, pastaDoFilme } from "./revisoes.mjs";

const lista = v => (Array.isArray(v) ? v : []);
const numero = v => typeof v === "number" && Number.isFinite(v);

export function validar(projeto, somar, { final = false } = {}) {
  const erros = [];
  const { fps } = projeto;
  if (projeto.versao !== VERSAO) erros.push(`Projeto: versão «${projeto.versao}» desconhecida. Converta de novo (a atual é ${VERSAO}).`);
  if (!(Number.isInteger(fps) && fps > 0)) erros.push("Projeto: falta o «fps» (quadros por segundo), um número inteiro. Preencha-o.");
  const f = lista(projeto.formatos)[0];
  if (!(f?.largura > 0 && f?.altura > 0)) erros.push("Projeto: falta o formato. Diga largura e altura em «formatos».");
  if (!lista(projeto.cenas).length) erros.push("Projeto: não há nenhuma cena. Acrescente as cenas em «cenas».");

  for (const x of lista(projeto.fatos)) {
    const falta = ["afirmacao", "fonte", "url", "data", "trecho"].filter(k => !x?.[k]);
    if (falta.length) erros.push(`Fato ${x?.id ?? "sem número"}: falta ${falta.join(", ")}. Preencha em «fatos».`);
  }
  const fatos = new Set(lista(projeto.fatos).map(x => x?.id));
  const ativos = new Map(lista(projeto.ativos).map(a => [a.id, a]));
  const usos = new Map([...ativos.keys()].map(id => [id, new Set()]));
  const quadros = s => Math.round(s * fps);
  const s = q => `${Number((q / fps).toFixed(3))} s`.replace(".", ",");

  const afirmacao = (onde, o, tipo) => {
    const nome = o.texto ? `«${o.texto.replace(/\n/g, " / ")}»` : "sem texto";
    if (!o.texto) erros.push(`${onde}: há ${tipo === "texto" ? "um texto vazio" : "uma fala sem o texto"}. Escreva o que aparece ou se ouve.`);
    if (o.nao_afirma === true) return;
    if (!lista(o.fatos).length) {
      erros.push(`${onde}: ${tipo === "texto" ? "o texto" : "a fala"} ${nome} não cita nenhum fato. Ligue a um fato («fatos») ou marque «nao_afirma» (pergunta, crédito).`);
    }
    for (const id of lista(o.fatos)) {
      if (!fatos.has(id)) erros.push(`${onde}: ${nome} cita o fato ${id}, que não está em «fatos». Acrescente o fato ou corrija o número.`);
    }
  };
  const usar = (onde, id) => {
    if (usos.has(id)) usos.get(id).add(onde.slice(5)); // sem o «Cena »
    else erros.push(`${onde}: usa o ativo «${id}», que não está em «ativos». Declare o ativo ou corrija o nome.`);
  };

  const total = Math.max(0, ...lista(projeto.cenas).map(c => quadros(c?.inicio) + quadros(c?.duracao)).filter(numero));

  let fim = 0; // em quadros
  const vistas = new Set();
  for (const c of lista(projeto.cenas)) {
    if (!c) {
      erros.push("Projeto: há uma cena vazia (null) em «cenas». Apague-a ou preencha-a.");
      continue;
    }
    const onde = `Cena ${c.id}`;
    if (vistas.has(c.id)) erros.push(`${onde}: há duas cenas com este nome. Dê um nome diferente a cada uma.`);
    vistas.add(c.id);
    for (const t of lista(c.textos)) {
      afirmacao(onde, t, "texto");
      if (!(numero(t.entrada) && numero(t.saida) && t.saida > t.entrada)) {
        erros.push(`${onde}: o texto «${t.texto}» precisa sair depois de entrar. Corrija «entrada» e «saida».`);
        continue;
      }
      if (t.entrada < 0) erros.push(`${onde}: o texto «${t.texto}» entra antes do zero. Use «entrada» de zero em diante.`);
      if (quadros(c.inicio + t.saida) > total) {
        erros.push(`${onde}: o texto «${t.texto}» sai depois do fim do filme (${s(total)}). Diminua «saida».`);
      }
    }
    for (const fala of lista(c.falas)) {
      afirmacao(onde, fala, "fala");
      usar(onde, fala.ativo);
    }
    if (!MOTORES.includes(c.motor)) erros.push(`${onde}: motor «${c.motor}» desconhecido. Use «arquivo» ou «cartao».`);
    else if (c.motor === "codigo3d") erros.push(`${onde}: o motor «codigo3d» ainda não desenha nada. Grave o MP4 e use «arquivo», ou use «cartao».`);
    if (c.motor === "arquivo") usar(onde, c.conteudo?.ativo);
    if (c.motor === "cartao" && !(c.conteudo?.frase && c.conteudo?.azul)) {
      erros.push(`${onde}: o cartão precisa de «frase» e «azul» (a cor). Preencha os dois.`);
    }
    if (final && c.motor === "cartao") {
      erros.push(`${onde}: ainda é um cartão de «falta filmar». Troque-o pelo vídeo da cena antes da gravação final.`);
    }
    if (!(numero(c.inicio) && numero(c.duracao) && quadros(c.duracao) > 0)) {
      erros.push(`${onde}: falta «inicio» ou «duracao» maior que zero, em segundos. Preencha os dois.`);
      continue;
    }
    const ini = quadros(c.inicio), n = quadros(c.duracao);
    if (ini > fim) erros.push(`${onde}: buraco de ${s(ini - fim)} antes dela. Comece a cena em ${s(fim)} ou alongue a anterior.`);
    if (ini < fim) erros.push(`${onde}: sobrepõe ${s(fim - ini)} da cena anterior. Comece a cena em ${s(fim)} ou encurte a anterior.`);
    fim = ini + n;
    if (c.motor === "arquivo") {
      const [a, b] = lista(c.conteudo?.trecho);
      if (!(numero(a) && numero(b))) erros.push(`${onde}: falta o «trecho» do vídeo: [começo, fim] em segundos.`);
      else if (a < 0) erros.push(`${onde}: o trecho começa antes do zero. Use tempos de zero em diante em «trecho».`);
      else if (quadros(b) - quadros(a) !== n) {
        const d = quadros(b) - quadros(a) - n;
        erros.push(`${onde}: o trecho ${d < 0 ? `deixa um buraco de ${s(-d)}` : `sobra ${s(d)} e invadiria a próxima cena`}. Ajuste «trecho» para durar ${s(n)}.`);
      }
      if (!numero(c.som?.ganho_db)) erros.push(`${onde}: falta o volume do vídeo. Diga «som.ganho_db».`);
    }
  }

  for (const [id, a] of ativos) {
    const cenas = [...usos.get(id)];
    const onde = cenas.length ? `${cenas.length > 1 ? "Cenas" : "Cena"} ${cenas.join(", ")}` : "Projeto";
    const atual = somar(a.pasta, a.arquivo);
    if (atual === null) erros.push(`${onde}: o arquivo ${a.pasta}/${a.arquivo} não existe. Ponha-o na pasta ou troque o ativo.`);
    else if (atual !== a.sha256) erros.push(`${onde}: o arquivo ${a.pasta}/${a.arquivo} mudou (o sha256 não confere). Recupere o original ou salve uma revisão com o novo.`);
    if (final) {
      const falta = [!a.origem && "origem", !a.licenca && "licença"].filter(Boolean);
      if (falta.length) erros.push(`${onde}: o ativo ${a.arquivo} está sem ${falta.join(" e sem ")}. Preencha antes da gravação final.`);
    }
  }
  return erros;
}

if (process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url))) {
  const args = process.argv.slice(2);
  const opcao = chave => args.find(a => a.startsWith(`--${chave}=`))?.slice(chave.length + 3);
  const nome = opcao("filme") ?? "hera";
  const erros = validar(ler(pastaDoFilme(nome), opcao("projeto")), somador(nome), { final: args.includes("--final") });
  if (erros.length) {
    console.error(`${erros.join("\n")}\n${erros.length} erro(s).`);
    process.exit(1);
  }
  console.log("Projeto aceito.");
}
