"""Metadados de busca e partilha (STAR-78): description, canonical e Open Graph.

As URLs saem sempre absolutas a partir do pedido (`build_absolute_uri`): o domínio
nunca fica escrito no código.
"""

from dataclasses import dataclass

from django.templatetags.static import static
from django.utils.html import strip_tags
from django.utils.text import Truncator

LIMITE_DESCRICAO = 160
DESCRICAO_PADRAO = (
    "Notícias de tecnologia, ciência e futuro, com otimismo e fontes verificadas."
)


@dataclass(frozen=True)
class MetaPagina:
    titulo: str
    descricao: str
    url: str
    tipo: str = "website"
    imagem: str = ""


def descricao(*textos):
    """O primeiro texto não vazio, sem HTML e cortado para caber no snippet."""
    for texto in textos:
        limpo = " ".join(strip_tags(texto or "").split())
        if limpo:
            return Truncator(limpo).chars(LIMITE_DESCRICAO)
    return DESCRICAO_PADRAO


def meta(request, titulo, caminho, *textos, tipo="website", imagem=""):
    """Monta os metadados com URL canónica e imagem absolutas.

    `textos` são candidatos à description, por ordem de preferência.
    """
    return MetaPagina(
        titulo=titulo,
        descricao=descricao(*textos),
        url=request.build_absolute_uri(caminho),
        tipo=tipo,
        imagem=request.build_absolute_uri(imagem) if imagem else "",
    )


def _imagem_serie(serie):
    if serie.capa:
        return static(serie.capa)
    return serie.trailer_poster.url if serie.trailer_poster else ""


def da_serie(request, serie):
    return meta(
        request,
        serie.titulo,
        serie.get_absolute_url(),
        serie.resumo,
        tipo="video.tv_show",
        imagem=_imagem_serie(serie),
    )


def do_episodio(request, episodio):
    post = episodio.post
    primeiro_ato = post.atos.first() if post else None
    return meta(
        request,
        episodio.titulo or (post.titulo if post else episodio.slug),
        episodio.get_absolute_url(),
        primeiro_ato.texto if primeiro_ato else "",
        episodio.serie.resumo,
        tipo="video.episode",
        imagem=episodio.poster.url
        if episodio.poster
        else _imagem_serie(episodio.serie),
    )
