"""Conteúdo editorial selecionado e versionado, sem rota de preview ou publicação."""

import json
from functools import cache
from pathlib import Path

# Somente estes slugs/arquivos/cenas podem ser carregados. Nunca recebe caminho
# do request, do banco ou do próprio JSON como template arbitrário.
CANDIDATOS = {
    "maquinas-e-a-vida": ("maquinas-e-a-vida.json", "core/cenas/vida.svg"),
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
