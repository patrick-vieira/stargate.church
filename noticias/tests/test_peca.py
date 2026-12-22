"""STAR-124: peça interativa embutida no artigo."""

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings

from noticias.models import Artigo

from .util import criar_artigo

ORIGEM = "https://games.easyon.shop"
PECA = f"{ORIGEM}/embed/ficticia/?legenda=1&tema=claro"
ORIGENS_RECUSADAS = (
    "https://games.easyon.shop.exemplo.org/embed/x/",
    "http://games.easyon.shop/embed/x/",
    "https://games.easyon.shop:8443/embed/x/",
    "https://sub.games.easyon.shop/embed/x/",
    "https://exemplo.org/?u=https://games.easyon.shop",
    "https://games.easyon.shop@exemplo.org/embed/x/",
    "https://exemplo.org\\@games.easyon.shop/embed/x/",
    "https://games.easyon.shop:porta/embed/x/",
    "javascript:alert(1)",
)


@override_settings(STARGATE_PECAS_ORIGENS=[ORIGEM])
class PecaTests(TestCase):
    def pagina(self, artigo):
        return self.client.get(artigo.get_absolute_url()).content.decode()

    def test_peca_valida_ocupa_o_lugar_da_arte(self):
        artigo = criar_artigo(peca_url=PECA, peca_titulo="Peça fictícia")
        html = self.pagina(artigo)
        figura = html[html.index('<figure class="sg-art-img"') :]
        figura = figura[: figura.index("</figure>")]
        antes_do_molde = figura[: figura.index("<template>")]
        self.assertInHTML(
            f'<iframe src="{PECA.replace("&", "&amp;")}" title="Peça fictícia" '
            'loading="lazy" allowfullscreen></iframe>',
            antes_do_molde,
        )
        self.assertNotIn('role="img"', antes_do_molde)
        self.assertIn('role="img"', figura)  # a arte exibida se a peça falhar
        self.assertIn("As vozes são geradas por IA.", figura)
        self.assertNotIn("Imagem fictícia para o protótipo", html)

    def test_sem_titulo_da_peca_usa_o_do_artigo(self):
        artigo = criar_artigo(titulo="Uma *voz* nova", peca_url=PECA)
        self.assertEqual(artigo.peca["titulo"], "Uma voz nova")

    def test_sem_peca_a_pagina_nao_muda(self):
        html = self.pagina(criar_artigo())
        self.assertNotIn("<iframe", html)
        self.assertNotIn("<template>", html)
        self.assertIn("Imagem fictícia para o protótipo", html)

    def test_origem_recusada_no_clean_e_na_leitura(self):
        artigo = criar_artigo()
        for url in ORIGENS_RECUSADAS:
            with self.subTest(url=url):
                artigo.peca_url = url
                with self.assertRaises(ValidationError) as erro:
                    artigo.clean()
                self.assertIn("peca_url", erro.exception.message_dict)
                Artigo.objects.filter(pk=artigo.pk).update(peca_url=url)
                self.assertNotIn("<iframe", self.pagina(artigo))

    def test_porta_padrao_e_maiusculas_no_host_sao_a_mesma_origem(self):
        artigo = criar_artigo()
        artigo.peca_url = "https://Games.EasyON.shop:443/embed/x/"
        artigo.clean()

    @override_settings(STARGATE_PECAS_ORIGENS=["https://pecas.exemplo.org"])
    def test_lista_configurada_substitui_o_padrao(self):
        self.assertIsNone(criar_artigo(peca_url=PECA).peca)
        outra = criar_artigo(peca_url="https://pecas.exemplo.org/embed/x/")
        self.assertIsNotNone(outra.peca)


@override_settings(STARGATE_PECAS_ORIGENS=[ORIGEM])
class MateriaDaVozTests(TestCase):
    fixtures = ["stargate_demo", "materia_voz_ia"]

    def test_fica_em_rascunho_com_a_peca_publica(self):
        artigo = Artigo.objects.get(pk=900001)
        self.assertEqual(artigo.estado, Artigo.Estado.RASCUNHO)
        self.assertEqual(
            artigo.peca_url, f"{ORIGEM}/embed/ia-aprende-voz-v1/?legenda=1&tema=claro"
        )
        artigo.full_clean()
        self.assertEqual(artigo.pendencias_verificado(), [])
        self.assertEqual(self.client.get(artigo.get_absolute_url()).status_code, 404)

    def test_fixture_carrega_de_novo_sem_duplicar(self):
        total = Artigo.objects.count()
        call_command("loaddata", "materia_voz_ia", verbosity=0)
        self.assertEqual(Artigo.objects.count(), total)
