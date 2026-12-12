"""Crédito público das personas de IA e seu histórico publicado."""

from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import Autor
from .servicos import POR_PAGINA_ULTIMAS, artigos_publicados


def pagina_do_autor(slug, pagina):
    autor = get_object_or_404(Autor, slug=slug)
    paginador = Paginator(artigos_publicados().filter(autor=autor), POR_PAGINA_ULTIMAS)
    if not paginador.count:
        raise Http404
    return autor, paginador.get_page(pagina)
