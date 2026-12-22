"""STAR-127: botões de compartilhar e copiar link, e a legenda sem «protótipo»."""

import re

from django.test import TestCase

from .util import criar_artigo, criar_tema


class PartilhaDoArtigoTests(TestCase):
    def html(self, artigo, consulta=""):
        resposta = self.client.get(artigo.get_absolute_url() + consulta)
        self.assertEqual(resposta.status_code, 200)
        return resposta.content.decode()

    def bloco(self, html):
        achado = re.search(r'<div class="sg-partilha".*?</div>', html, re.S)
        self.assertIsNotNone(achado)
        return achado.group(0)

    def test_dois_botoes_e_salvar_ausente(self):
        bloco = self.bloco(self.html(criar_artigo()))
        self.assertEqual(len(re.findall(r'<button type="button"', bloco)), 2)
        self.assertIn(">Compartilhar</button>", bloco)
        self.assertIn(">Copiar link</button>", bloco)
        self.assertNotIn("Salvar", bloco)
        self.assertNotIn("<a ", bloco)
        self.assertNotIn('href="#"', bloco)

    def test_sem_javascript_o_bloco_chega_escondido(self):
        bloco = self.bloco(self.html(criar_artigo()))
        self.assertRegex(bloco, r'^<div class="sg-partilha" hidden ')

    def test_endereco_vem_do_servidor_sem_parametros(self):
        artigo = criar_artigo()
        html = self.html(artigo, "?x=1#ancora")
        bloco = self.bloco(html)
        esperado = f"http://testserver{artigo.get_absolute_url()}"
        self.assertIn(f'data-url="{esperado}"', bloco)
        self.assertNotIn("x=1", bloco)
        self.assertIn(f'<link rel="canonical" href="{esperado}">', html)

    def test_script_so_na_pagina_do_artigo(self):
        self.assertIn("js/partilha.js", self.html(criar_artigo()))
        self.assertNotIn(
            "js/partilha.js", self.client.get("/noticias/").content.decode()
        )

    def test_legenda_com_tema(self):
        tema = criar_tema("Energia")
        html = self.html(criar_artigo(temas=[tema]))
        self.assertIn(">Ilustração abstrata do tema Energia.</figcaption>", html)
        self.assertNotIn("protótipo", html)

    def test_legenda_sem_tema(self):
        html = self.html(criar_artigo())
        self.assertIn(">Ilustração abstrata.</figcaption>", html)
        self.assertNotIn("protótipo", html)
