// O formato do projeto.json e a conversão do planos.json para ele. Tempos em segundos:
// `inicio` é o lugar da cena no filme; o resto é relativo à própria cena.
export const VERSAO = 1;
// codigo3d é só o nome reservado: ainda não há quem o desenhe.
export const MOTORES = ["arquivo", "cartao", "codigo3d"];

// Seis casas bastam para um quadro voltar exato depois de somar e subtrair.
export const seg = s => Math.round(s * 1e6) / 1e6;

const marcas = a => (a?.nao_afirma ? { nao_afirma: true } : { fatos: a?.fatos ?? [] });

// `anotacoes` traz o que o planos.json não sabe (fatos, falas, procedência); `somar(pasta, arquivo)`
// devolve o sha256 do arquivo, ou null quando ele não existe.
export function converter(planos, anotacoes, somar, id) {
  const { fps } = planos;
  const ativos = new Map();
  const ativo = (pasta, arquivo) => {
    const chave = `${pasta}:${arquivo}`;
    if (!ativos.has(chave)) {
      const a = anotacoes.ativos?.[chave] ?? {};
      ativos.set(chave, {
        id: chave, pasta, arquivo, sha256: somar(pasta, arquivo),
        origem: a.origem ?? "", licenca: a.licenca ?? "", autor: a.autor ?? "",
      });
    }
    return chave;
  };
  const cenas = planos.planos.map(p => {
    const inicio = seg(p.ini / fps);
    const cena = { id: p.plano, titulo: `Plano ${p.plano}`, inicio, duracao: seg((p.fim - p.ini) / fps) };
    if (p.cartao) {
      cena.motor = "cartao";
      cena.conteudo = { ...p.cartao };
    } else {
      cena.motor = "arquivo";
      cena.conteudo = { ativo: ativo("videos", p.arquivo), trecho: p.trecho.map(q => seg(q / fps)) };
      if (p.cor) cena.conteudo.cor = planos.cores[p.cor];
      cena.som = { ganho_db: p.ganho_db };
    }
    cena.textos = (p.letras ?? []).map(l => ({
      texto: l.texto, entrada: seg(l.entrada - p.ini / fps), saida: seg(l.saida - p.ini / fps),
      ancora: l.ancora, ...marcas(anotacoes.textos?.[l.texto]),
    }));
    cena.falas = [];
    return cena;
  });
  const soltas = []; // fala sem lugar certo mudaria a ordem da narração
  for (const arquivo of planos.voz.arquivos) {
    const a = anotacoes.falas?.[arquivo];
    const cena = cenas.find(c => c.id === a?.cena);
    if (cena) cena.falas.push({ ativo: ativo("voz", arquivo), texto: a.texto ?? "", ...marcas(a) });
    else if (a?.cena) soltas.push(`Fala ${arquivo}: a cena «${a.cena}» não existe. Corrija «cena» no anotacoes.json com um nome de plano do planos.json.`);
    else soltas.push(`Fala ${arquivo}: não diz em que cena entra. Ponha «cena» nela, em «falas» no anotacoes.json.`);
  }
  if (soltas.length) throw new Error(soltas.join("\n"));
  return {
    versao: VERSAO, revisao: 0, id,
    titulo: anotacoes.titulo ?? id,
    marca: { nome: anotacoes.marca ?? "", letras: planos.letras, voz_lufs: planos.voz.lufs },
    fps,
    formatos: [{ largura: planos.largura, altura: planos.altura }],
    fatos: anotacoes.fatos ?? [],
    ativos: [...ativos.values()],
    cenas,
  };
}
