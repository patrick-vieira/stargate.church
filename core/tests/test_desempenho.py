"""Orçamento de consultas e atributos de carregamento nas páginas públicas (STAR-79).

Cada vista tem um número exato de consultas com os dados de demonstração; o teste
«duplicado» cria outro tanto de itens e mostra que o número não sobe (sem N+1).
"""

import re

from django.test import TestCase
from django.urls import reverse

from core.models import Episodio, PostImersivo, Serie

from .test_series import tornar_fixtures_imersivas_publicas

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
CONSULTAS_PORTAL = 3
CONSULTAS_SERIE = 7  # Inclui a consulta de destinos do hub (STAR-108).
CONSULTAS_EPISODIO = 5


def _novo_post(rotulo):
    return PostImersivo.objects.create(
        slug=f"post-{rotulo}",
        titulo=f"Post {rotulo}",
        publicado=True,
        visibilidade="publico",
    )


def duplicar_series():
    """Outras tantas séries publicadas, cada uma com hub e episódios publicados."""
    for serie in list(Serie.objects.filter(publicado=True)):
        nova = Serie.objects.create(
            slug=f"{serie.slug}-copia",
            titulo=f"{serie.titulo} (cópia)",
            publicado=True,
            visibilidade="publico",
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
                visibilidade="publico",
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
            visibilidade="publico",
        )


class OrcamentoConsultasTests(TestCase):
    fixtures = FIXTURES

    @classmethod
    def setUpTestData(cls):
        tornar_fixtures_imersivas_publicas()

    def setUp(self):
        self.serie = Serie.objects.get(slug="ia-na-ficcao")
        self.episodio = self.serie.episodios.get(numero=1)

    def _consultas(self, url, esperado):
        with self.assertNumQueries(esperado):
            resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)

    def test_portal(self):
        self._consultas(reverse("core:home"), CONSULTAS_PORTAL)

    def test_portal_sem_n_mais_1(self):
        duplicar_series()
        self.assertEqual(Serie.objects.filter(publicado=True).count(), 2)
        self._consultas(reverse("core:home"), CONSULTAS_PORTAL)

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

    @classmethod
    def setUpTestData(cls):
        tornar_fixtures_imersivas_publicas()

    def test_capa_da_abertura_carrega_sem_espera_e_outras_capas_sao_lazy(self):
        duplicar_series()
        Serie.objects.filter(slug="ia-na-ficcao-copia").update(capa="img/capa.jpg")
        html = self.client.get(reverse("core:home")).content.decode()
        imagens = _tags(html, "img")
        principal = next(img for img in imagens if "maquina-fria/fundo-960" in img)
        secundaria = next(img for img in imagens if "img/capa.jpg" in img)
        self.assertNotIn('loading="lazy"', principal)
        self.assertIn('loading="lazy"', secundaria)
        self.assertIn('decoding="async"', principal)
        self.assertIn('decoding="async"', secundaria)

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
