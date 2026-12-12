"""Exporta o rascunho selecionado em Markdown; não usa banco nem publica."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.candidatos import CANDIDATOS, obter  # noqa: E402


def fontes_md(fontes):
    return [
        f"- [{fonte['titulo']}]({fonte['url']}) — {fonte['data']}. {fonte['nota']}"
        for fonte in fontes
    ]


def markdown(dados):
    linhas = [
        f"# Proposta {dados['numero']} — {dados['titulo']}",
        "",
        "**DRAFT — rascunho selecionado para revisão. Não publicado.**",
        "Sem endereço público de episódio ou preview habilitado.",
        "",
        f"Slug reservado: `{dados['slug']}`. Obras/período: {dados['periodo']}.",
        "",
        f"## {dados['hero_titulo']}",
        "",
        dados["lead"],
        "",
        *[paragrafo + "\n" for paragrafo in dados["hero"]],
        dados["nota"],
        "",
        *fontes_md(dados.get("fontes_hero", [])),
        "",
        "## Cena original da página",
        "",
        dados["cena"]["descricao"],
        "",
        dados["cena"]["legenda"],
        "Cena estática, sem animação prometida. SVG local original, sem "
        "imagens das obras.",
        "",
        "## Caminhos de leitura",
        "",
        "Chips: **Todos** (padrão), "
        + ", ".join(f"**{c['rotulo']}**" for c in dados["cartoes"])
        + ". Filtram somente os três cartões; o ensaio e as fontes ficam completos.",
        "",
    ]
    for i, cartao in enumerate(dados["cartoes"], 1):
        linhas.extend(
            [
                f"- Cartão {i}: **{cartao['titulo']}** — {cartao['obra']} "
                f"({cartao['ano']}); caminho {cartao['rotulo']}; leva ao ato {i}.",
            ]
        )
    for i, ato in enumerate(dados["atos"], 1):
        linhas.extend(
            [
                "",
                f"## Ato {i} — {ato['titulo']}",
                "",
                *[p + "\n" for p in ato["paragrafos"]],
                f"**Pergunta ao leitor:** {ato['pergunta']}",
                "",
                f"**Princípio editorial proposto:** {ato['principio']}",
                "",
                *fontes_md(ato["fontes"]),
            ]
        )
    linhas.extend(
        [
            "",
            f"## {dados['fecho_titulo']}",
            "",
            *[p + "\n" for p in dados["fecho"]],
            "As perguntas e as cenas são originais do Stargate. As obras "
            "citadas são ficção.",
            "",
            "## Recursos e estado",
            "",
            "Texto integral no HTML, sem JS para ler ou filtrar. Radios "
            "nativos com labels, "
            "foco visível e quatro escolhas. Sem suporte a :has(), controles "
            "ocultos e todos "
            "os cartões visíveis. Nenhuma informação depende da cena ou de movimento.",
            "",
            "Dados e fixture de candidato ficam separados da carga pública padrão. "
            "Não há episódio associado, descoberta no hub/sitemap/feed ou "
            "publicação automática. "
            "A futura ativação exige autorização explícita e vínculo editorial "
            "pelo fluxo normal.",
            "",
            "Proposta pronta como conteúdo e página. Revisão visual e peso "
            "real de rede "
            "ainda não foram medidos nesta rodada só de testes.",
            "",
        ]
    )
    return "\n".join(linhas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", type=Path)
    args = parser.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)
    for slug in CANDIDATOS:
        dados = obter(slug)
        destino = args.saida / f"proposta-{dados['numero']}.md"
        destino.write_text(markdown(dados))
        print(destino)


if __name__ == "__main__":
    main()
