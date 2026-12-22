"""STAR-125: a demonstração abre no site, mas fica fora dos buscadores."""

from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from noticias.models import Artigo
from noticias.tests.util import BASE, criar_artigo, criar_tema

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


def pedir_mapa(cliente):
    return cliente.get("/sitemap.xml").content.decode()


def url_do_tema(tema):
    return reverse("noticias:tema", args=[tema.slug])


class TemaForaDosBuscadoresTests(TestCase):
    def assertSemCabecalho(self, resposta):
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn("X-Robots-Tag", resposta.headers)

    def assertComCabecalho(self, resposta):
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.headers["X-Robots-Tag"], ROBOTS)

    def test_tema_so_com_demonstracao_fica_fora_inclusive_na_pagina_2(self):
        tema = criar_tema("Energia")
        for _ in range(14):
            criar_artigo(temas=[tema], demonstracao=True)
        self.assertNotIn(url_do_tema(tema), pedir_mapa(self.client))
        self.assertComCabecalho(self.client.get(url_do_tema(tema)))
        self.assertComCabecalho(self.client.get(url_do_tema(tema), {"pagina": 2}))

    def test_tema_sem_artigo_nenhum_fica_fora(self):
        tema = criar_tema("Vazio")
        self.assertNotIn(url_do_tema(tema), pedir_mapa(self.client))
        self.assertComCabecalho(self.client.get(url_do_tema(tema)))
        self.assertComCabecalho(self.client.get(url_do_tema(tema), {"pagina": 2}))

    def test_tema_misto_fica_no_mapa_e_sem_cabecalho(self):
        tema = criar_tema("Misto")
        criar_artigo(temas=[tema])
        criar_artigo(temas=[tema], demonstracao=True)
        self.assertIn(url_do_tema(tema), pedir_mapa(self.client))
        self.assertSemCabecalho(self.client.get(url_do_tema(tema)))

    def test_artigo_real_de_tema_misto_segue_nos_buscadores(self):
        tema = criar_tema("Misto")
        real = criar_artigo(temas=[tema])
        criar_artigo(temas=[tema], demonstracao=True)
        mapa = pedir_mapa(self.client)
        self.assertIn(real.get_absolute_url(), mapa)
        self.assertIn(url_do_tema(tema), mapa)
        self.assertIn(
            "http://testserver" + real.get_absolute_url(), self.links_do_rss()
        )
        self.assertSemCabecalho(self.client.get(real.get_absolute_url()))

    def test_artigo_real_com_varios_temas_um_so_de_demonstracao(self):
        com_real = criar_tema("Com real")
        so_demo = criar_tema("So demo")
        real = criar_artigo(temas=[com_real, so_demo])
        # Fora o artigo real, o segundo tema só teria demonstração.
        criar_artigo(temas=[so_demo], demonstracao=True)
        mapa = pedir_mapa(self.client)
        self.assertIn(real.get_absolute_url(), mapa)
        self.assertIn(
            "http://testserver" + real.get_absolute_url(), self.links_do_rss()
        )
        self.assertSemCabecalho(self.client.get(real.get_absolute_url()))
        # O tema com o artigo real publicado também segue indexável.
        self.assertIn(url_do_tema(com_real), mapa)
        self.assertIn(url_do_tema(so_demo), mapa)

    def test_tema_cujo_unico_artigo_real_e_rascunho_fica_fora(self):
        tema = criar_tema("Rascunho")
        criar_artigo(temas=[tema], estado=Artigo.Estado.RASCUNHO)
        self.assertNotIn(url_do_tema(tema), pedir_mapa(self.client))
        self.assertComCabecalho(self.client.get(url_do_tema(tema)))

    def test_publicar_o_artigo_traz_o_tema_de_volta(self):
        tema = criar_tema("Volta")
        artigo = criar_artigo(temas=[tema], estado=Artigo.Estado.RASCUNHO)
        self.assertNotIn(url_do_tema(tema), pedir_mapa(self.client))
        artigo.estado = Artigo.Estado.PUBLICADO
        artigo.publicado_em = BASE
        artigo.save()
        self.assertIn(url_do_tema(tema), pedir_mapa(self.client))
        self.assertSemCabecalho(self.client.get(url_do_tema(tema)))

    def test_tema_com_varios_artigos_reais_aparece_uma_vez(self):
        tema = criar_tema("Muitos")
        for _ in range(3):
            criar_artigo(temas=[tema])
        self.assertEqual(pedir_mapa(self.client).count(url_do_tema(tema) + "<"), 1)

    def test_consultas_do_mapa_nao_crescem_com_o_numero_de_temas(self):
        def consultas():
            with CaptureQueriesContext(connection) as capturadas:
                self.client.get("/sitemap.xml")
            return len(capturadas)

        criar_artigo(temas=[criar_tema("Primeiro")])
        poucos = consultas()
        for i in range(8):
            criar_artigo(temas=[criar_tema(f"Tema extra {i}")])
        self.assertEqual(consultas(), poucos)

    def links_do_rss(self):
        resposta = self.client.get(reverse("noticias:rss"))
        raiz = ElementTree.fromstring(resposta.content)
        return [item.findtext("link") for item in raiz.iter("item")]
