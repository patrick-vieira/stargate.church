"""A cena «a letra trocada» (STAR-184): só numa notícia, pronta mesmo sem JS."""

import json
import re
from html import unescape

from django.test import TestCase
from django.urls import reverse

from noticias.artes_internas import inserir_artes
from noticias.models import Artigo

from .util import criar_artigo

SLUG = "alphagenome-2-le-o-dna-celula-a-celula"
FRASE = "a acessibilidade da cromatina e a metilação do DNA."
CORPO = (
    f"<p>O modelo prevê a expressão gênica, {FRASE}</p><h2>Os números</h2><p>Fim.</p>"
)
MARCA = '<figure class="bl-letra"'


def _figura(html):
    return re.search(r'<figure class="bl-letra".*?</figure>', html, re.S).group()


def _linhas(figura):
    """Rótulo e pares de cada linha, como quem lê sem JS."""
    return [
        (rotulo, re.findall(r"<span[^>]*>([^<]+)</span>", celulas))
        for rotulo, celulas in re.findall(
            r'<div class="bl-linha"[^>]*><b>([^<]+)</b>(.*?)</div>', figura
        )
    ]


class CenaNoCorpoTests(TestCase):
    def test_entra_uma_vez_depois_do_paragrafo_da_frase(self):
        saida = inserir_artes(CORPO, SLUG)
        self.assertEqual(saida.count(MARCA), 1)
        self.assertIn(f"{FRASE}</p>{MARCA}", saida)
        self.assertEqual(saida.replace(_figura(saida), ""), CORPO)

    def test_nao_entra_em_outra_noticia_nem_sem_a_frase(self):
        self.assertEqual(inserir_artes(CORPO, "outra-noticia"), CORPO)
        sem_frase = "<p>O modelo mudou de texto.</p>"
        self.assertEqual(inserir_artes(sem_frase, SLUG), sem_frase)

    def test_sem_js_traz_as_duas_linhas_alinhadas_a_legenda_e_a_nota(self):
        figura = _figura(inserir_artes(CORPO, SLUG))
        (original, antes), (alterada, depois) = _linhas(figura)
        self.assertEqual((original, alterada), ("Original", "Alterada"))
        self.assertEqual(len(antes), len(depois))
        diferentes = [
            i for i, (a, d) in enumerate(zip(antes, depois, strict=True)) if a != d
        ]
        self.assertEqual(len(diferentes), 1)
        # A posição que mudou está marcada nas duas linhas.
        marcadas = re.findall(r'<span class="bl-mudou">([^<]+)</span>', figura)
        self.assertEqual(marcadas, [antes[diferentes[0]], depois[diferentes[0]]])
        self.assertIn("Sequência ilustrativa", figura)
        self.assertRegex(
            figura, r"<figcaption>[^<]+variante genética[^<]+</figcaption>"
        )
        self.assertNotIn("<button", figura)

    def test_frases_dos_quadros_vao_inteiras_para_o_navegador(self):
        figura = _figura(inserir_artes(CORPO, SLUG))
        bruto = re.search(r'data-bl-letra="([^"]*)"', figura)[1]
        quadros = json.loads(unescape(bruto))["quadros"]
        self.assertEqual(len(quadros), 3)
        self.assertTrue(quadros[0].endswith(FRASE))


class CenaNaPaginaTests(TestCase):
    def _pagina(self, slug, corpo=CORPO):
        artigo = criar_artigo(titulo="Matéria de teste", corpo=corpo)
        artigo.slug = slug
        artigo.save(update_fields=["slug"])
        url = reverse("noticias:artigo", args=[slug])
        return self.client.get(url, secure=True).content.decode()

    def test_css_e_js_entram_com_a_cena(self):
        pagina = self._pagina(SLUG)
        self.assertEqual(pagina.count(MARCA), 1)
        self.assertIn(".bl-letra .bl-toque{", pagina)
        self.assertIn("function montar(figura)", pagina)

    def test_css_e_js_nao_entram_sem_a_cena(self):
        for slug, corpo in (("outra-noticia", CORPO), (SLUG, "<p>Outro texto.</p>")):
            with self.subTest(slug=slug):
                pagina = self._pagina(slug, corpo)
                self.assertNotIn("bl-letra", pagina)
                self.assertNotIn("function montar(figura)", pagina)
                Artigo.objects.all().delete()
