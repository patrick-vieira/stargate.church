"""Sitemap dos artigos publicados (STAR-78) e das páginas de tema."""

from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from . import servicos


class ArtigoSitemap(Sitemap):
    def items(self):
        return servicos.artigos_indexaveis()

    def lastmod(self, artigo):
        return artigo.atualizado_em


class TemaSitemap(Sitemap):
    """Temas com artigo real publicado (/tema/<slug>/); só demonstração fica fora."""

    def items(self):
        return servicos.temas_indexaveis()

    def location(self, tema):
        return reverse("noticias:tema", args=[tema.slug])


class PaginaSitemap(Sitemap):
    """As páginas fixas do rodapé: Sobre, Como verificamos e Privacidade."""

    def items(self):
        return ["noticias:sobre", "noticias:como_verificamos", "noticias:privacidade"]

    def location(self, item):
        return reverse(item)
