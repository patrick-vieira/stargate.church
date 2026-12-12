"""STAR-108: cartões do hub só apontam a destinos disponíveis."""

import re

from django.test import TestCase

from core.management.commands.carregar_demo import FIXTURES
from core.models import Episodio, PostImersivo, Serie


class LinksHubTests(TestCase):
    fixtures = FIXTURES
    hub = "/series/ia-na-ficcao/"
    slug = "a-maquina-fria"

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
