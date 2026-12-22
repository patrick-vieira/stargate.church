"""STAR-125: a demonstração abre no site, mas fica fora dos buscadores."""

from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from noticias.models import Artigo
from noticias.tests.util import criar_artigo

ROBOTS = "noindex, nofollow"


class ListagensTests(TestCase):
    def links_do_rss(self):
        resposta = self.client.get(reverse("noticias:rss"))
        raiz = ElementTree.fromstring(resposta.content)
        return [item.findtext("link") for item in raiz.iter("item")]

    def test_sitemap_so_lista_o_artigo_real(self):
        real = criar_artigo()
        demo = criar_artigo(demonstracao=True)
        resposta = self.client.get("/sitemap.xml")
        self.assertContains(resposta, real.get_absolute_url())
        self.assertNotContains(resposta, demo.get_absolute_url())

    def test_rss_filtra_antes_de_cortar_em_vinte(self):
        real = criar_artigo(dias_atras=30)
        for dias in range(20):
            criar_artigo(dias_atras=dias, demonstracao=True)
        self.assertEqual(
            self.links_do_rss(), ["http://testserver" + real.get_absolute_url()]
        )


class FixtureForaDosBuscadoresTests(TestCase):
    fixtures = ["stargate_demo"]

    def test_nenhum_artigo_da_demonstracao_no_sitemap_nem_no_rss(self):
        demos = list(Artigo.objects.filter(demonstracao=True))
        self.assertTrue(demos)
        sitemap = self.client.get("/sitemap.xml").content.decode()
        rss = self.client.get(reverse("noticias:rss")).content.decode()
        for artigo in demos:
            self.assertNotIn(artigo.get_absolute_url(), sitemap)
            self.assertNotIn(artigo.get_absolute_url(), rss)


class CabecalhoTests(TestCase):
    def test_demonstracao_abre_com_noindex(self):
        demo = criar_artigo(demonstracao=True)
        resposta = self.client.get(demo.get_absolute_url())
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.headers["X-Robots-Tag"], ROBOTS)

    def test_artigo_real_nao_leva_o_cabecalho(self):
        real = criar_artigo()
        resposta = self.client.get(real.get_absolute_url())
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn("X-Robots-Tag", resposta.headers)

    def test_comentario_invalido_em_demonstracao_leva_o_cabecalho(self):
        demo = criar_artigo(demonstracao=True)
        self.client.force_login(get_user_model().objects.create_user("leitora"))
        resposta = self.client.post(reverse("noticias:comentar", args=[demo.slug]), {})
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.headers["X-Robots-Tag"], ROBOTS)
