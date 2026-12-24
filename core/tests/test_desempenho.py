"""Orçamento de consultas e atributos de carregamento nas páginas públicas (STAR-79).

Cada vista tem um número exato de consultas com os dados de demonstração; o teste
«duplicado» cria outro tanto de itens e mostra que o número não sobe (sem N+1).
"""

import re

from django.test import TestCase
from django.urls import reverse

from core.models import Episodio, PostImersivo, Serie
from noticias.models import Artigo

FIXTURES = [
    "stargate_demo",
    "imersivo_hub",
    "maquina_fria",
    "guerra_maquinas",
    "ser_humano",
    "escolhas",
    "leis_robos_livros",
    "quase_presente",
    "placar_post",
    "ia_afetiva",
    "serie_ia_na_ficcao",
]

# Consultas por página com as fixtures acima (inclui o menu de temas do cabeçalho).
# +4: a abertura (STAR-184): manchete, temas dela, três seguintes e temas delas.
CONSULTAS_PORTAL = 8
# Sem notícia real, a busca da manchete volta vazia e nada mais da abertura é lido.
CONSULTAS_PORTAL_SEM_ABERTURA = 5
CONSULTAS_SERIE = 8  # Inclui destinos do hub (STAR-108) e o link do rodapé (STAR-140).
CONSULTAS_EPISODIO = 6  # +1: link do rodapé (STAR-140)


def _novo_post(rotulo):
    return PostImersivo.objects.create(
        slug=f"post-{rotulo}", titulo=f"Post {rotulo}", publicado=True
    )


def publicar_abertura():
    """Quatro demonstrações viram notícias reais; a primeira ganha arte própria."""
    noticias = Artigo.objects.filter(estado=Artigo.Estado.PUBLICADO)
    ids = list(noticias.order_by("-publicado_em").values_list("pk", flat=True)[:4])
    Artigo.objects.filter(pk__in=ids).update(demonstracao=False)
    Artigo.objects.filter(pk=ids[0]).update(imagem_url="https://example.org/capa.jpg")


def duplicar_series():
    """Outras tantas séries publicadas, cada uma com hub e episódios publicados."""
    for serie in list(Serie.objects.filter(publicado=True)):
        nova = Serie.objects.create(
            slug=f"{serie.slug}-copia",
            titulo=f"{serie.titulo} (cópia)",
            publicado=True,
            ordem=serie.ordem + 1,
            hub=_novo_post(f"{serie.slug}-hub-copia"),
        )
        for ep in serie.episodios.all():
            Episodio.objects.create(
                serie=nova,
                numero=ep.numero,
                slug=ep.slug,
                titulo=ep.titulo,
                post=_novo_post(f"{nova.slug}-{ep.numero}"),
                publicado=True,
            )


def duplicar_episodios(serie):
    """Mais tantos episódios publicados na mesma série."""
    episodios = list(serie.episodios.all())
    topo = max(e.numero for e in episodios)
    for i, ep in enumerate(episodios, start=1):
        Episodio.objects.create(
            serie=serie,
            numero=topo + i,
            slug=f"{ep.slug}-copia",
            titulo=f"{ep.titulo} (cópia)",
            post=_novo_post(f"{serie.slug}-copia-{i}"),
            publicado=True,
        )


class OrcamentoConsultasTests(TestCase):
    fixtures = FIXTURES

    def setUp(self):
        self.serie = Serie.objects.get(slug="ia-na-ficcao")
        self.episodio = self.serie.episodios.get(numero=1)
        publicar_abertura()

    def _consultas(self, url, esperado):
        with self.assertNumQueries(esperado):
            resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)
        return resposta

    def _portal_com_abertura(self):
        resposta = self._consultas(reverse("core:home"), CONSULTAS_PORTAL)
        # a manchete e as três seguintes
        self.assertEqual(len(resposta.context["abertura"]["seguintes"]), 3)
        self.assertContains(resposta, 'class="bl-fio"')

    def test_portal(self):
        self._portal_com_abertura()

    def test_portal_so_com_demonstracoes_nao_tem_abertura(self):
        Artigo.objects.update(demonstracao=True)
        resposta = self._consultas(reverse("core:home"), CONSULTAS_PORTAL_SEM_ABERTURA)
        self.assertNotContains(resposta, 'class="bl-fio')

    def test_portal_sem_n_mais_1(self):
        duplicar_series()
        self.assertEqual(Serie.objects.filter(publicado=True).count(), 2)
        self._portal_com_abertura()

    def test_hub_da_serie(self):
        self._consultas(self.serie.get_absolute_url(), CONSULTAS_SERIE)

    def test_hub_da_serie_sem_n_mais_1(self):
        duplicar_episodios(self.serie)
        self.assertEqual(self.serie.episodios.count(), 18)
        self._consultas(self.serie.get_absolute_url(), CONSULTAS_SERIE)

    def test_episodio(self):
        self._consultas(self.episodio.get_absolute_url(), CONSULTAS_EPISODIO)

    def test_episodio_sem_n_mais_1(self):
        duplicar_episodios(self.serie)
        self._consultas(self.episodio.get_absolute_url(), CONSULTAS_EPISODIO)


def _tags(html, nome):
    return re.findall(rf"<{nome}\b[^>]*>", html)


class AtributosCarregamentoTests(TestCase):
    fixtures = FIXTURES

    def test_capa_da_serie_lazy_e_async(self):
        Serie.objects.filter(slug="ia-na-ficcao").update(capa="img/capa.jpg")
        html = self.client.get(reverse("core:home")).content.decode()
        imagens = _tags(html, "img")
        self.assertTrue(imagens)
        for img in imagens:
            self.assertIn('loading="lazy"', img)
            self.assertIn('decoding="async"', img)

    def test_videos_do_episodio_sem_preload(self):
        Episodio.objects.filter(serie__slug="ia-na-ficcao", numero=1).update(
            video_url="https://exemplo.org/v.mp4",
            video_vertical="episodios/v.mp4",
        )
        ep = Episodio.objects.get(serie__slug="ia-na-ficcao", numero=1)
        html = self.client.get(ep.get_absolute_url()).content.decode()
        videos = _tags(html, "video")
        self.assertEqual(len(videos), 2)
        for video in videos:
            self.assertNotIn("autoplay", video)
            self.assertIn('preload="none"', video)
