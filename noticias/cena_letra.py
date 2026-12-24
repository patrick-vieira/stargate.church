# ruff: noqa: E501
# (frases e legenda são texto editorial, em uma linha cada)
"""A cena «a letra trocada» (STAR-184), que entra no corpo como uma arte interna.

O servidor já entrega a figura parada: as duas linhas alinhadas, com a posição
marcada, a nota e a legenda. O `bl-letra.js` troca esse miolo pelo desenho, a
partir dos dados em `data-bl-letra`. A cena não mostra resultado: só as duas
versões, uma troca por vez.
"""

import json
from dataclasses import dataclass, field

from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

# Dados e textos da cena. `exemplo` é a troca mostrada parada (posição a partir de 1).
DADOS = {
    "sequencia": "GATCA",
    "pares": {"A": "T", "T": "A", "C": "G", "G": "C"},
    "ordem": "ACGT",
    "exemplo": {"posicao": 3, "letra": "A"},
    "rotulos": {
        "original": "Original",
        "alterada": "Alterada",
        "voltar": "Voltar ao original",
        "convite": "Toque numa letra.",
        "nota": "Sequência ilustrativa",
        "legenda": "O novo modelo da Google DeepMind prevê como uma variante genética muda o comportamento de um tipo de célula concreto.",
        "cima": "cima",
        "baixo": "baixo",
        "toque": "Posição {pos}, fita de {fita}: letra {letra}. Trocar",
        "aviso": "Posição {pos} alterada: {cima} e {baixo}.",
        "anterior": "Anterior",
        "proximo": "Próximo",
        "contagem": "{i} de {n}",
    },
    # Os três quadros parados: cada frase é uma frase exata da notícia.
    "quadros": [
        "Dada uma sequência de um milhão de letras de DNA e uma condição biológica — um tecido, um tipo de célula ou um estado celular —, o modelo prevê a expressão gênica, modificações das histonas, a acessibilidade da cromatina e a metilação do DNA.",
        "O novo modelo da Google DeepMind prevê como uma variante genética muda o comportamento de um tipo de célula concreto.",
        "A DeepMind afirma que o AlphaGenome e o AlphaGenome 2 são só para pesquisa e não foram validados nem aprovados para uso clínico ou diagnóstico.",
    ],
}


@dataclass(frozen=True)
class CenaLetra:
    """Mesmo contrato de `ArteInterna` para o catálogo de `artes_internas`."""

    slug: str
    n: int
    ancoras: tuple
    dados: dict = field(default_factory=lambda: DADOS)

    @property
    def chave(self):
        return f"{self.slug}-{self.n}"

    @property
    def legenda(self):
        return self.dados["rotulos"]["legenda"]

    alt = legenda

    def caminhos(self):
        return ["css/bl-letra.css", "js/bl-letra.js"]

    def _linha(self, k, rotulo):
        pares, exemplo = self.dados["pares"], self.dados["exemplo"]
        celulas = []
        for posicao, base in enumerate(self.dados["sequencia"], start=1):
            mudou = posicao == exemplo["posicao"]
            cima = exemplo["letra"] if mudou and k else base
            marca = mark_safe(' class="bl-mudou"') if mudou else ""
            celulas.append((marca, f"{cima}·{pares[cima]}"))
        return format_html(
            '<div class="bl-linha" data-bl-k="{}"><b>{}</b>{}</div>',
            k,
            rotulo,
            format_html_join("", "<span{}>{}</span>", celulas),
        )

    def html(self):
        rotulos = self.dados["rotulos"]
        return format_html(
            '<figure class="bl-letra" data-interna="{}" data-bl-letra="{}">'
            '<div class="bl-linhas">{}{}</div>'
            '<p class="bl-pe"><span>{}</span></p>'
            "<figcaption>{}</figcaption></figure>",
            self.chave,
            json.dumps(self.dados, ensure_ascii=False),
            self._linha(0, rotulos["original"]),
            self._linha(1, rotulos["alterada"]),
            rotulos["nota"],
            self.legenda,
        )
