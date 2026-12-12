"""Busca literal com a mesma elegibilidade do índice publicado."""

from django.core.paginator import Paginator
from django.db.models import Q

from .servicos import POR_PAGINA_ULTIMAS, artigos_publicados


def procurar(consulta, pagina=None):
    if not consulta:
        return None
    artigos = artigos_publicados().filter(
        Q(titulo__icontains=consulta) | Q(resumo__icontains=consulta)
    )
    return Paginator(artigos, POR_PAGINA_ULTIMAS).get_page(pagina)
