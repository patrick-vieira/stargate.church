"""STAR-78: description, canonical e Open Graph na página do artigo."""

from django.test import TestCase

from noticias.models import Artigo

from .util import criar_artigo

BASE = "http://testserver"


class MetaArtigoTests(TestCase):
    def test_artigo_tem_title_description_canonical_e_og(self):
        artigo = criar_artigo(
            titulo="Baterias *melhores* chegam",
            imagem_url="https://exemplo.org/imagem.jpg",
        )
        Artigo.objects.filter(pk=artigo.pk).update(resumo="Um resumo fictício.")
        r = self.client.get(artigo.get_absolute_url())
        html = r.content.decode()
        self.assertEqual(html.count("<title>"), 1)
        url = f"{BASE}{artigo.get_absolute_url()}"
        self.assertContains(
            r, '<meta name="description" content="Um resumo fictício.">'
        )
        self.assertContains(r, f'<link rel="canonical" href="{url}">')
        self.assertContains(r, f'<meta property="og:url" content="{url}">')
        self.assertContains(r, '<meta property="og:type" content="article">')
        self.assertContains(
            r, '<meta property="og:title" content="Baterias melhores chegam">'
        )
        self.assertContains(
            r, '<meta property="og:description" content="Um resumo fictício.">'
        )
        self.assertContains(
            r, '<meta property="og:image" content="https://exemplo.org/imagem.jpg">'
        )

    def test_sem_resumo_a_description_vem_do_corpo_sem_html(self):
        artigo = criar_artigo(corpo="<p>Primeiro <b>parágrafo</b>.</p>")
        Artigo.objects.filter(pk=artigo.pk).update(resumo="")
        r = self.client.get(artigo.get_absolute_url())
        self.assertContains(
            r, '<meta name="description" content="Primeiro parágrafo.">'
        )
        self.assertNotContains(r, 'property="og:image"')
