from django import template

from noticias.arte import LEGENDA_ARTE_IA, arte_do_artigo

register = template.Library()


@register.simple_tag
def arte_artigo(artigo):
    """A imagem que vale para o artigo (ver noticias.arte)."""
    return arte_do_artigo(artigo)


@register.simple_tag
def legenda_arte_ia():
    return LEGENDA_ARTE_IA
