"""Estrutura acessível das páginas públicas (STAR-77).

Lê o HTML renderizado com o html.parser da stdlib e confere: um único <h1>,
alt nas imagens, nome acessível em botões e links, lang pt-BR e landmarks.
Contraste e alvos de 24 px ficam fora (precisam de navegador).
"""

from html.parser import HTMLParser

from django.test import TestCase
from django.urls import reverse

from core.models import Serie
from core.tests.test_fumo_rotas import FIXTURES
from noticias.models import Artigo

VAZIOS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}


class _No:
    def __init__(self, tag, attrs, pai):
        self.tag = tag
        self.attrs = dict(attrs)
        self.pai = pai
        self.texto = []
        self.filhos = []

    def oculto(self):
        no = self
        while no is not None:
            if no.attrs.get("aria-hidden") == "true" or "hidden" in no.attrs:
                return True
            no = no.pai
        return False

    def nome_acessivel(self):
        """Texto visível, alt de imagens, aria-label ou title."""
        if (self.attrs.get("aria-label") or "").strip():
            return True
        if (self.attrs.get("aria-labelledby") or "").strip():
            return True
        if (self.attrs.get("title") or "").strip():
            return True
        return self._conteudo()

    def _conteudo(self):
        if self.attrs.get("aria-hidden") == "true":
            return False
        if "".join(self.texto).strip():
            return True
        if (self.tag == "img" or self.attrs.get("role") == "img") and (
            (self.attrs.get("alt") or "").strip()
            or (self.attrs.get("aria-label") or "").strip()
        ):
            return True
        return any(filho._conteudo() for filho in self.filhos)


class _Arvore(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raiz = _No("#doc", [], None)
        self.atual = self.raiz
        self.nos = []

    def handle_starttag(self, tag, attrs):
        no = _No(tag, attrs, self.atual)
        self.atual.filhos.append(no)
        self.nos.append(no)
        if tag not in VAZIOS:
            self.atual = no

    def handle_startendtag(self, tag, attrs):
        no = _No(tag, attrs, self.atual)
        self.atual.filhos.append(no)
        self.nos.append(no)

    def handle_endtag(self, tag):
        no = self.atual
        while no is not self.raiz and no.tag != tag:
            no = no.pai
        if no is not self.raiz:
            self.atual = no.pai

    def handle_data(self, data):
        self.atual.texto.append(data)

    def todos(self, tag):
        return [no for no in self.nos if no.tag == tag]


def _decorativa(img):
    return img.attrs.get("aria-hidden") == "true" or img.attrs.get("role") in (
        "presentation",
        "none",
    )


class EstruturaAcessivelMixin:
    """Asserções comuns; cada subclasse define as rotas a conferir."""

    def _arvore(self, url):
        resposta = self.client.get(url, follow=True)
        self.assertEqual(resposta.status_code, 200, url)
        arvore = _Arvore()
        arvore.feed(resposta.content.decode())
        return arvore

    def conferir(self, url):
        arvore = self._arvore(url)
        with self.subTest(url=url, regra="lang"):
            html = arvore.todos("html")
            self.assertTrue(html, url)
            self.assertEqual(html[0].attrs.get("lang"), "pt-BR", url)
        with self.subTest(url=url, regra="h1 único"):
            self.assertEqual(len(arvore.todos("h1")), 1, url)
        with self.subTest(url=url, regra="alt nas imagens"):
            for img in arvore.todos("img"):
                alt = img.attrs.get("alt")
                self.assertIsNotNone(alt, f"{url}: <img src={img.attrs.get('src')}>")
                if not alt.strip():
                    self.assertTrue(
                        _decorativa(img) or img.oculto(),
                        f"{url}: alt vazio sem aria-hidden/role=presentation "
                        f"em {img.attrs.get('src')}",
                    )
        with self.subTest(url=url, regra="nome acessível"):
            for no in arvore.todos("button") + arvore.todos("a"):
                if no.oculto():
                    continue
                self.assertTrue(
                    no.nome_acessivel(),
                    f"{url}: <{no.tag} {no.attrs}> sem nome acessível",
                )
        with self.subTest(url=url, regra="landmarks"):
            self.assertGreaterEqual(len(arvore.todos("header")), 1, url)
            self.assertEqual(len(arvore.todos("main")), 1, url)
            self.assertGreaterEqual(len(arvore.todos("footer")), 1, url)
            navs = arvore.todos("nav")
            if len(navs) > 1:
                for nav in navs:
                    self.assertTrue(
                        (nav.attrs.get("aria-label") or "").strip()
                        or (nav.attrs.get("aria-labelledby") or "").strip(),
                        f"{url}: <nav> sem aria-label entre {len(navs)} navs",
                    )


class AcessibilidadeCoreTests(EstruturaAcessivelMixin, TestCase):
    fixtures = FIXTURES

    def test_portal(self):
        self.conferir(reverse("core:home"))

    def test_portal_com_capa_da_serie(self):
        Serie.objects.filter(slug="ia-na-ficcao").update(capa="img/capa-ficticia.jpg")
        self.conferir(reverse("core:home"))

    def test_hub_da_serie(self):
        self.conferir(reverse("core:serie", args=["ia-na-ficcao"]))

    def test_episodio(self):
        self.conferir(reverse("core:episodio", args=["ia-na-ficcao", "a-maquina-fria"]))


class AcessibilidadeNoticiasTests(EstruturaAcessivelMixin, TestCase):
    fixtures = ["stargate_demo"]

    def test_noticias(self):
        self.conferir(reverse("noticias:home"))

    def test_noticias_com_imagem(self):
        Artigo.objects.update(imagem_url="https://exemplo.test/foto.jpg")
        self.conferir(reverse("noticias:home"))

    def test_artigo_com_imagem(self):
        Artigo.objects.update(imagem_url="https://exemplo.test/foto.jpg")
        self.conferir(
            reverse(
                "noticias:artigo", args=["a-rede-eletrica-do-amanha-ja-esta-acendendo"]
            )
        )

    def test_artigo(self):
        self.conferir(
            reverse(
                "noticias:artigo", args=["a-rede-eletrica-do-amanha-ja-esta-acendendo"]
            )
        )


class AcessibilidadeLeitoresTests(EstruturaAcessivelMixin, TestCase):
    def test_entrar(self):
        self.conferir(reverse("leitores:entrar"))

    def test_criar_conta(self):
        self.conferir(reverse("leitores:criar"))
