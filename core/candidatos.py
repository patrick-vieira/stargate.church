"""Três conteúdos editoriais versionados, sem rota de preview ou publicação."""

import json
from functools import cache
from pathlib import Path

# Somente estes slugs/arquivos/cenas podem ser carregados. Nunca recebe caminho
# do request, do banco ou do próprio JSON como template arbitrário.
CANDIDATOS = {
    "maquinas-e-a-vida": ("maquinas-e-a-vida.json", "core/cenas/vida.svg"),
    "uma-pergunta-antes-da-ordem": (
        "uma-pergunta-antes-da-ordem.json",
        "core/cenas/pergunta.svg",
    ),
    "aprender-a-viver-junto": ("aprender-a-viver-junto.json", "core/cenas/ilha.svg"),
}


@cache
def obter(slug):
    especificacao = CANDIDATOS.get(slug)
    if especificacao is None:
        return None
    arquivo, cena = especificacao
    dados = json.loads((Path(__file__).parent / "conteudos" / arquivo).read_text())
    dados["cena"]["template"] = cena
    return dados
