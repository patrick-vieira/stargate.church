from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from core.sitemaps import EpisodioSitemap, PortalSitemap, SerieSitemap
from noticias.sitemaps import ArtigoSitemap, PaginaSitemap, TemaSitemap

SITEMAPS = {
    "portal": PortalSitemap,
    "paginas": PaginaSitemap,
    "series": SerieSitemap,
    "episodios": EpisodioSitemap,
    "temas": TemaSitemap,
    "artigos": ArtigoSitemap,
}

urlpatterns = [
    path("admin/", admin.site.urls),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="sitemap"),
    path("", include("core.urls")),
    path("", include("leitores.urls")),
    path("", include("newsletter.urls")),
    path("", include("noticias.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
