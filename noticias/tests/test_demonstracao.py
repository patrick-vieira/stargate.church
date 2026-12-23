"""O conteúdo fictício do demo nunca recebe o selo Verificado."""

from django.test import TestCase

from noticias.models import Artigo, Fonte
from noticias.tests.util import criar_artigo


class FixtureDemonstracaoTests(TestCase):
    fixtures = ["stargate_demo"]

    def test_fontes_ficticias_nao_sao_confiaveis(self):
        fontes = Fonte.objects.filter(url__contains="exemplo.org")
        self.assertEqual(fontes.count(), 19)
        self.assertFalse(fontes.filter(confiavel=True).exists())

    def test_artigos_com_fontes_ficticias_sao_demonstracao(self):
        artigos = Artigo.objects.filter(fontes__url__contains="exemplo.org").distinct()
        self.assertEqual(artigos.count(), 14)
        self.assertFalse(artigos.filter(demonstracao=False).exists())


class SeloDemonstracaoTests(TestCase):
    def test_demonstracao_com_fonte_confiavel_nao_recebe_selo(self):
        artigo = criar_artigo(demonstracao=True)
        self.assertFalse(artigo.selo_verificado)
        self.assertEqual(
            artigo.pendencias_verificado(),
            ["É conteúdo de demonstração: não leva o selo Verificado."],
        )
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertContains(
            resposta,
            "Conteúdo de demonstração: o texto, os dados e as fontes são fictícios.",
        )
        self.assertNotContains(resposta, "Verificado ·")
        self.assertNotContains(resposta, "Verificado em <time")

    def test_artigo_real_com_fonte_confiavel_recebe_selo(self):
        artigo = criar_artigo(demonstracao=False)
        self.assertTrue(artigo.selo_verificado)
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertContains(resposta, "Verificado · 1 fonte<")
        self.assertContains(resposta, "Verificado em <time", count=1)
        self.assertNotContains(resposta, "Conteúdo de demonstração")
