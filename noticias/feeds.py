"""Notícias públicas para leitores de RSS, sem envio ou dados de contas."""

from html import unescape

from django.contrib.syndication.views import Feed
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.html import strip_tags

from .servicos import artigos_indexaveis
from .templatetags.realce import sem_realce


def texto_simples(texto):
    return " ".join(strip_tags(unescape(texto)).split())


class NoticiasFeed(Feed):
    title = "Notícias — Stargate"
    link = reverse_lazy("noticias:home")
    description = "Tecnologia, ciência e futuro, com otimismo e fontes."

    def items(self):
        # O RSS anuncia notícias atuais; não inventa datas para publicações sem data.
        # A ficção fica de fora (continua no mapa do site); o corte vem depois.
        return (
            artigos_indexaveis()
            .exclude(ficcao=True)
            .filter(publicado_em__lte=timezone.now())[:20]
        )

    def item_title(self, item):
        return texto_simples(sem_realce(item.titulo))

    def item_description(self, item):
        return texto_simples(item.resumo)

    def item_pubdate(self, item):
        return item.publicado_em
