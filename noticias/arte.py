"""Arte própria por notícia, ligada ao slug (STAR-139).

Uma regra só, nesta ordem: `imagem_url` do artigo; senão a arte própria do slug
(`static/img/noticias/<slug>.webp`, listada em ARTES); senão a ilustração do
tema, que o molde `_arte.html` desenha quando não recebe imagem.

Nada é gravado no artigo e não há consulta nova ao banco.
"""

from dataclasses import dataclass

from django.templatetags.static import static

PASTA_ARTES = "img/noticias"
LEGENDA_ARTE_IA = "Ilustração gerada por IA"


@dataclass(frozen=True)
class ArtePropria:
    slug: str
    alt: str
    origem: str

    @property
    def caminho(self):
        return f"{PASTA_ARTES}/{self.slug}.webp"


# Catálogo das artes próprias. Para acrescentar uma: ponha o arquivo em
# static/img/noticias/<slug>.webp e inclua aqui uma linha, por exemplo
#     ArtePropria(slug="o-slug", alt="Descrição", origem="Gerada por IA"),
ARTES = ()


def _por_slug():
    return {arte.slug: arte for arte in ARTES}


def arte_do_artigo(artigo):
    """Qual imagem vale para o artigo: dict com url, alt e propria.

    `url` vazia = sem imagem, vale a ilustração do tema. `alt` só vem preenchido
    na arte própria; `propria` é verdadeiro só nela.
    """
    if artigo is None:
        return {"url": "", "alt": "", "propria": False}
    if artigo.imagem_url:
        return {"url": artigo.imagem_url, "alt": "", "propria": False}
    arte = _por_slug().get(artigo.slug)
    if arte:
        return {"url": static(arte.caminho), "alt": arte.alt, "propria": True}
    return {"url": "", "alt": "", "propria": False}
