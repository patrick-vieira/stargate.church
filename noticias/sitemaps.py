"""Sitemap dos artigos publicados (STAR-78)."""

from django.contrib.sitemaps import Sitemap

from . import servicos


class ArtigoSitemap(Sitemap):
    def items(self):
        return servicos.artigos_publicados()

    def lastmod(self, artigo):
        return artigo.atualizado_em
