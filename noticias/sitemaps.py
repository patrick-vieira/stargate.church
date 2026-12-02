"""Sitemap dos artigos publicados (STAR-78) e das páginas de tema."""

from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from . import servicos


class ArtigoSitemap(Sitemap):
    def items(self):
        return servicos.artigos_publicados()

    def lastmod(self, artigo):
        return artigo.atualizado_em


class TemaSitemap(Sitemap):
    """Os temas do menu; cada um tem a sua página (/tema/<slug>/)."""

    def items(self):
        return servicos.temas_do_menu()

    def location(self, tema):
        return reverse("noticias:tema", args=[tema.slug])


class PaginaSitemap(Sitemap):
    """As páginas fixas do rodapé: Sobre, Como verificamos e Privacidade."""

    def items(self):
        return ["noticias:sobre", "noticias:como_verificamos", "noticias:privacidade"]

    def location(self, item):
        return reverse(item)
