"""STAR-108: cartões do hub só apontam a destinos disponíveis."""

import re
from unittest.mock import patch

from django.test import TestCase

from core.imersivo import destinos_hub
from core.management.commands.carregar_demo import FIXTURES
from core.models import Ato, Episodio, PostImersivo, Serie


class LinksHubTests(TestCase):
    fixtures = FIXTURES
    hub = "/series/ia-na-ficcao/"
    slug = "a-maquina-fria"

    @classmethod
    def setUpTestData(cls):
        for modelo in (Serie, Episodio, PostImersivo):
            modelo.objects.filter(publicado=True).update(visibilidade="publico")

    def cartao(self, resposta, numero=1):
        self.assertEqual(resposta.status_code, 200)
        encontrado = re.search(
            rf'<article\b[^>]*data-post="{numero}"[^>]*>.*?</article>',
            resposta.content.decode(),
            re.S,
        )
        self.assertIsNotNone(encontrado)
        return encontrado.group()

    def test_episodios_publicados_tem_links_canonicos_validos(self):
        resposta = self.client.get(self.hub)
        for episodio in Episodio.objects.exclude(numero=0).select_related("serie"):
            with self.subTest(episodio=episodio.numero):
                url = episodio.get_absolute_url()
                self.assertIn(f'href="{url}"', self.cartao(resposta, episodio.numero))
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_episodio_rascunho_nao_oferece_link_para_404(self):
        Episodio.objects.filter(slug=self.slug).update(publicado=False)
        cartao = self.cartao(self.client.get(self.hub))
        self.assertNotIn('class="hb-ent"', cartao)
        self.assertIn("Em breve", cartao)
        self.assertEqual(self.client.get(self.hub + self.slug + "/").status_code, 404)

    def test_post_rascunho_nao_oferece_link(self):
        PostImersivo.objects.filter(slug=self.slug).update(publicado=False)
        cartao = self.cartao(self.client.get(self.hub))
        self.assertNotIn('class="hb-ent"', cartao)
        self.assertIn("Em breve", cartao)

    def test_post_sem_episodio_na_serie_nao_oferece_link(self):
        Episodio.objects.filter(slug=self.slug).delete()
        cartao = self.cartao(self.client.get(self.hub))
        self.assertNotIn('class="hb-ent"', cartao)
        self.assertIn("Em breve", cartao)

    def test_episodio_sem_post_nao_oferece_link(self):
        Episodio.objects.filter(slug=self.slug).update(post=None)
        cartao = self.cartao(self.client.get(self.hub))
        self.assertNotIn('class="hb-ent"', cartao)
        self.assertIn("Em breve", cartao)

    def test_slug_do_episodio_pode_diferir_do_post(self):
        Episodio.objects.filter(slug=self.slug).update(slug="capitulo-publicado")
        url = self.hub + "capitulo-publicado/"
        cartao = self.cartao(self.client.get(self.hub))
        self.assertIn(f'href="{url}"', cartao)
        self.assertNotIn(f'href="{self.hub + self.slug}/"', cartao)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_convite_ao_placar_usa_o_mesmo_destino_canonico(self):
        Episodio.objects.filter(slug="o-placar").update(slug="placar-publicado")
        resposta = self.client.get(self.hub)
        url = self.hub + "placar-publicado/"
        self.assertIn(f'href="{url}"', self.cartao(resposta, 8))
        self.assertContains(resposta, f'href="{url}">Abrir o placar →')
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_serie_rascunho_preserva_fallback_legado_publico(self):
        Serie.objects.update(publicado=False)
        self.assertEqual(self.client.get(self.hub).status_code, 404)
        resposta = self.client.get("/imersivo/ia-na-ficcao/")
        url = f"/imersivo/{self.slug}/"
        self.assertIn(f'href="{url}"', self.cartao(resposta))
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_servico_resolve_serie_em_uma_consulta(self):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        with self.assertNumQueries(1):
            destinos = destinos_hub(serie)
        self.assertEqual(destinos[self.slug], self.hub + self.slug + "/")

    def test_servico_nao_expoe_episodios_de_serie_rascunho(self):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        serie.publicado = False
        serie.save(update_fields=["publicado"])
        self.assertEqual(destinos_hub(serie), {})

    def test_servico_legado_exclui_post_rascunho(self):
        PostImersivo.objects.filter(slug=self.slug).update(publicado=False)
        with self.assertNumQueries(1):
            destinos = destinos_hub(None)
        self.assertNotIn(self.slug, destinos)
        self.assertEqual(destinos["o-placar"], "/imersivo/o-placar/")

    def test_destinos_nao_sao_calculados_para_episodio(self):
        with patch("core.views.destinos_hub") as resolver:
            self.assertEqual(
                self.client.get(self.hub + self.slug + "/").status_code, 200
            )
        resolver.assert_not_called()

    def test_destinos_sao_resolvidos_uma_vez_com_varios_atos(self):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        Ato.objects.create(
            post=serie.hub,
            ordem=2,
            titulo="Outra parte do hub",
            efeito=Ato.Efeito.ATMOSFERA_HUB,
        )
        with patch("core.views.destinos_hub", wraps=destinos_hub) as resolver:
            self.assertEqual(self.client.get(self.hub).status_code, 200)
        resolver.assert_called_once()
        self.assertEqual(resolver.call_args.args, (serie,))
        self.assertFalse(resolver.call_args.kwargs["user"].is_authenticated)
