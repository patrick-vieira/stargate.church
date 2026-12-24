"""A passagem «a capa cresce» (STAR-184): a marcação que o bl-passagem.js usa."""

from html.parser import HTMLParser

from django.test import TestCase
from django.urls import reverse

from .util import criar_artigo, criar_tema

VAZIOS = {"img", "br", "meta", "link", "input", "source", "hr"}


class _Marcacao(HTMLParser):
    """Links de passagem (com as capas de dentro) e capas do alto da página."""

    def __init__(self, html):
        super().__init__()
        self.links, self.altos, self.capas_soltas, self._abertos = [], 0, 0, []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        link = next((a for a in reversed(self._abertos) if a is not None), None)
        novo = None
        if tag == "a" and "data-bl-passagem" in attrs:
            novo = {"href": attrs.get("href"), "capas": 0}
            self.links.append(novo)
        elif attrs.get("data-bl-passagem") == "alto":
            self.altos += 1
        if "data-bl-passagem-capa" in attrs:
            if link:
                link["capas"] += 1
            else:
                self.capas_soltas += 1
        if tag not in VAZIOS:
            self._abertos.append(novo)

    def handle_endtag(self, tag):
        if tag not in VAZIOS and self._abertos:
            self._abertos.pop()


class PassagemTests(TestCase):
    def setUp(self):
        self.tema = criar_tema("Espaço")

    def noticia(self, nome):
        artigo = criar_artigo(titulo=f"Título {nome}")
        artigo.temas.set([self.tema])
        return artigo

    def marcacao(self, url):
        resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)
        return _Marcacao(resposta.content.decode())

    def assertLinksComCapa(self, pagina, artigos):
        """Um link comum (com href) e uma capa dentro, para cada notícia."""
        self.assertCountEqual(
            [link["href"] for link in pagina.links],
            [a.get_absolute_url() for a in artigos],
        )
        self.assertEqual([link["capas"] for link in pagina.links], [1] * len(artigos))
        self.assertEqual(pagina.capas_soltas, 0)

    def test_noticia_marca_a_capa_do_alto_e_os_cartoes_do_continue_lendo(self):
        atual, *outras = [self.noticia(s) for s in ("a", "b", "c", "d")]

        pagina = self.marcacao(atual.get_absolute_url())

        self.assertEqual(pagina.altos, 1)
        self.assertLinksComCapa(pagina, outras)

    def test_abertura_marca_as_quatro_capas(self):
        artigos = [self.noticia(s) for s in ("a", "b", "c", "d")]

        pagina = self.marcacao(reverse("core:home"))

        self.assertEqual(pagina.altos, 0)
        self.assertLinksComCapa(pagina, artigos)

    def test_noticia_sem_continue_lendo_e_sem_capa_propria_abre(self):
        sozinha = self.noticia("sozinha")
        self.assertEqual(sozinha.imagem_url, "")

        pagina = self.marcacao(sozinha.get_absolute_url())

        # sem capa própria, a ilustração do tema é a capa do alto
        self.assertEqual(pagina.altos, 1)
        self.assertEqual(pagina.links, [])

    def test_lista_de_noticias_nao_entra_na_passagem(self):
        self.noticia("a")

        pagina = self.marcacao(reverse("noticias:home"))

        self.assertEqual((pagina.links, pagina.altos, pagina.capas_soltas), ([], 0, 0))
