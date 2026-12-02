"""STAR-78: sitemap.xml, robots.txt e metadados das páginas de série e episódio."""

from django.test import TestCase

from core.models import Episodio, PostImersivo, Serie
from noticias.models import Artigo
from noticias.tests.util import criar_artigo

from .test_series import FIXTURES

BASE = "http://testserver"


class SitemapTests(TestCase):
    fixtures = FIXTURES

    @classmethod
    def setUpTestData(cls):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        post_rascunho = PostImersivo.objects.create(
            slug="post-rascunho", titulo="Post rascunho", publicado=False
        )
        Episodio.objects.create(
            serie=serie, numero=90, slug="episodio-oculto", publicado=False
        )
        Episodio.objects.create(
            serie=serie,
            numero=91,
            slug="episodio-sem-post-publicado",
            post=post_rascunho,
            publicado=True,
        )
        Serie.objects.create(slug="serie-oculta", titulo="Oculta", publicado=False)
        cls.publicado = criar_artigo(titulo="Artigo público")
        cls.rascunho = criar_artigo(
            titulo="Artigo rascunho", estado=Artigo.Estado.RASCUNHO
        )

    def setUp(self):
        self.r = self.client.get("/sitemap.xml")
        self.xml = self.r.content.decode()

    def test_200_em_xml(self):
        self.assertEqual(self.r.status_code, 200)
        self.assertIn("xml", self.r["Content-Type"])

    def test_portal_serie_e_episodios_publicados_com_url_absoluta(self):
        for caminho in (
            "/",
            "/noticias/",
            "/series/ia-na-ficcao/",
            "/series/ia-na-ficcao/a-maquina-fria/",
            "/series/ia-na-ficcao/o-placar/",
        ):
            self.assertIn(f"<loc>{BASE}{caminho}</loc>", self.xml)

    def test_artigo_publicado_entra_e_rascunho_nao(self):
        self.assertIn(f"<loc>{BASE}{self.publicado.get_absolute_url()}</loc>", self.xml)
        self.assertNotIn(self.rascunho.get_absolute_url(), self.xml)

    def test_nao_publicados_e_o_hub_ficam_de_fora(self):
        self.assertNotIn("episodio-oculto", self.xml)
        self.assertNotIn("episodio-sem-post-publicado", self.xml)
        self.assertNotIn("serie-oculta", self.xml)
        # O episódio 0 é o hub: redireciona para a série, não entra.
        self.assertNotIn("/series/ia-na-ficcao/a-serie/", self.xml)

    def test_todas_as_urls_do_sitemap_respondem_200(self):
        import re

        for url in re.findall(r"<loc>([^<]+)</loc>", self.xml):
            with self.subTest(url=url):
                caminho = url.removeprefix(BASE)
                self.assertEqual(self.client.get(caminho).status_code, 200)


class RobotsTests(TestCase):
    def test_robots_200_aponta_para_o_sitemap_absoluto(self):
        r = self.client.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("text/plain"))
        texto = r.content.decode()
        self.assertIn("User-agent: *", texto)
        self.assertIn(f"Sitemap: {BASE}/sitemap.xml", texto)

    def test_robots_usa_o_host_do_pedido(self):
        with self.settings(ALLOWED_HOSTS=["exemplo.test"]):
            r = self.client.get("/robots.txt", HTTP_HOST="exemplo.test", secure=True)
        self.assertIn("Sitemap: https://exemplo.test/sitemap.xml", r.content.decode())


class MetaSerieEpisodioTests(TestCase):
    fixtures = FIXTURES

    def test_serie_tem_title_description_canonical_e_og(self):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        serie.resumo = "Resumo <b>da</b> série."
        serie.capa = "img/capa-ficticia.jpg"
        serie.save()
        r = self.client.get("/series/ia-na-ficcao/")
        html = r.content.decode()
        self.assertEqual(html.count("<title>"), 1)
        self.assertContains(r, '<meta name="description" content="Resumo da série.">')
        url = f"{BASE}/series/ia-na-ficcao/"
        self.assertContains(r, f'<link rel="canonical" href="{url}">')
        self.assertContains(r, f'<meta property="og:url" content="{url}">')
        self.assertContains(r, f'<meta property="og:title" content="{serie.titulo}">')
        self.assertContains(r, '<meta property="og:type" content="video.tv_show">')
        self.assertContains(r, 'property="og:description" content="Resumo da série."')
        self.assertContains(
            r,
            f'<meta property="og:image" content="{BASE}/static/img/capa-ficticia.jpg">',
        )

    def test_episodio_tem_title_description_canonical_e_og(self):
        ep = Episodio.objects.get(slug="a-maquina-fria")
        ep.poster = "episodios/poster-ficticio.jpg"
        ep.save()
        r = self.client.get(ep.get_absolute_url())
        html = r.content.decode()
        self.assertEqual(html.count("<title>"), 1)
        url = f"{BASE}/series/ia-na-ficcao/a-maquina-fria/"
        self.assertContains(r, f'<link rel="canonical" href="{url}">')
        self.assertContains(r, f'<meta property="og:url" content="{url}">')
        self.assertContains(r, '<meta property="og:type" content="video.episode">')
        self.assertContains(r, 'property="og:title" content="')
        self.assertContains(r, '<meta name="description" content="')
        self.assertContains(r, '<meta property="og:description" content="')
        imagem = f"{BASE}/midia/episodios/poster-ficticio.jpg"
        self.assertContains(r, f'<meta property="og:image" content="{imagem}">')

    def test_episodio_sem_imagem_nao_tem_og_image(self):
        r = self.client.get("/series/ia-na-ficcao/o-placar/")
        self.assertContains(r, 'rel="canonical"')
        self.assertNotContains(r, 'property="og:image"')

    def test_canonical_segue_o_host_do_pedido(self):
        with self.settings(ALLOWED_HOSTS=["exemplo.test"]):
            r = self.client.get(
                "/series/ia-na-ficcao/", HTTP_HOST="exemplo.test", secure=True
            )
        self.assertContains(
            r, '<link rel="canonical" href="https://exemplo.test/series/ia-na-ficcao/">'
        )
