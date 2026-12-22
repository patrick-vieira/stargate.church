"""Fábricas de dados fictícios para os testes."""

import itertools
from datetime import UTC, date, datetime, timedelta

from django.utils.text import slugify

from noticias.models import Artigo, Autor, Fonte, Tema

_contador = itertools.count(1)
BASE = datetime(2026, 10, 18, 12, 0, tzinfo=UTC)


def criar_tema(nome, slug=None):
    return Tema.objects.create(nome=nome, slug=slug or slugify(nome))


def criar_autor(nome="Helena Aragão", funcao="repórter de energia"):
    n = next(_contador)
    return Autor.objects.create(nome=nome, slug=f"autor-{n}", funcao=funcao)


DATA_FONTE = date(2026, 11, 3)


def criar_fonte(nome=None, descricao="", confiavel=True, data=DATA_FONTE):
    """Por omissão, fonte datada e confiável (conta para o selo Verificado)."""
    n = next(_contador)
    return Fonte.objects.create(
        nome=nome or f"Fonte {n}",
        url=f"https://exemplo.org/fonte-{n}",
        confiavel=confiavel,
        descricao=descricao,
        data=data,
    )


def criar_artigo(
    titulo=None,
    temas=(),
    fontes=1,
    estado=Artigo.Estado.PUBLICADO,
    dias_atras=0,
    autor=None,
    **extra,
):
    """Cria um artigo; `dias_atras` controla a ordem de publicação.

    Por omissão o artigo é público, como nas provas de leitura. O padrão do
    modelo é restrito a membros: provas de acesso passam `visibilidade`.
    """
    n = next(_contador)
    extra.setdefault("visibilidade", "publico")
    artigo = Artigo.objects.create(
        titulo=titulo or f"Artigo {n}",
        slug=f"artigo-{n}",
        resumo=f"Resumo {n}.",
        corpo=extra.pop("corpo", "<p>Texto.</p>"),
        autor=autor or criar_autor(),
        estado=estado,
        publicado_em=(
            BASE - timedelta(days=dias_atras)
            if estado == Artigo.Estado.PUBLICADO
            else None
        ),
        **extra,
    )
    artigo.temas.set(temas)
    artigo.fontes.set(
        [criar_fonte(descricao=f"Afirmação {n}.{i}") for i in range(fontes)]
    )
    return artigo


def criar_artigo_publico(*args, **kwargs):
    """Cria um artigo marcado deliberadamente como público para provas de leitura."""
    kwargs["visibilidade"] = "publico"
    return criar_artigo(*args, **kwargs)


def html_sem_estilos(resposta):
    """Remove apenas elementos style para provas de conteúdo no HTML original."""
    from html.parser import HTMLParser

    html = resposta.content.decode()
    linhas = html.splitlines(keepends=True)
    offsets = [0]
    for linha in linhas:
        offsets.append(offsets[-1] + len(linha))

    class Estilos(HTMLParser):
        def __init__(self):
            super().__init__()
            self.inicio = None
            self.intervalos = []

        def posicao(self):
            linha, coluna = self.getpos()
            return offsets[linha - 1] + coluna

        def handle_starttag(self, tag, attrs):
            if tag == "style":
                self.inicio = self.posicao()

        def handle_endtag(self, tag):
            if tag == "style" and self.inicio is not None:
                self.intervalos.append(
                    (self.inicio, html.index(">", self.posicao()) + 1)
                )
                self.inicio = None

    parser = Estilos()
    parser.feed(html)
    for inicio, fim in reversed(parser.intervalos):
        html = html[:inicio] + html[fim:]
    return html
