"""Sitemap das páginas públicas do portal e das séries (STAR-78)."""

from django.contrib.sitemaps import Sitemap
from django.db.models import F
from django.urls import reverse

from .models import Episodio, Serie


class PortalSitemap(Sitemap):
    """Páginas fixas: o portal das séries, a home das notícias e o museu."""

    def items(self):
        return ["core:home", "noticias:home", "core:museu"]

    def location(self, item):
        return reverse(item)


class SerieSitemap(Sitemap):
    """Séries publicadas com página (hub publicado); as outras dão 404."""

    def items(self):
        return Serie.objects.filter(
            publicado=True,
            visibilidade="publico",
            hub__publicado=True,
            hub__visibilidade="publico",
        )


class EpisodioSitemap(Sitemap):
    """Episódios que respondem 200: publicados, com conteúdo publicado e fora do hub.

    O episódio que é o próprio hub redireciona para a série, por isso fica de fora.
    """

    def items(self):
        return (
            Episodio.objects.filter(
                publicado=True,
                visibilidade="publico",
                serie__publicado=True,
                serie__visibilidade="publico",
                post__publicado=True,
                post__visibilidade="publico",
            )
            .exclude(post=F("serie__hub"))
            .select_related("serie")
        )
