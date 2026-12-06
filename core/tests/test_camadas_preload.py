"""STAR-99: antecipa o download da camada que contém o LCP dos imersivos."""

import re
from html.parser import HTMLParser

from django.conf import settings
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase

from core.tests.test_series import FIXTURES


class Preloads(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "preload":
            self.links.append(attrs)


class ContratoPreload:
    def conferir_preloads(self, html):
        links = [link for link in Preloads(html).links if link.get("as") == "image"]
        self.assertEqual(len(links), 2)
        for link, media, largura in zip(
            links,
            ["(max-width: 899px)", "(min-width: 900px)"],
            [960, 1920],
            strict=True,
        ):
            with self.subTest(media=media):
                self.assertEqual(link["as"], "image")
                self.assertEqual(link["type"], "image/avif")
                self.assertEqual(link["fetchpriority"], "high")
                self.assertEqual(link["media"], media)
                self.assertTrue(
                    link["href"].endswith(f"/img/maquina-fria/meio-{largura}.avif")
                )
                self.assertNotIn("imagesrcset", link)
                self.assertLess(html.index(link["href"]), html.index('<div class="ci"'))


class CamadasPreloadTests(ContratoPreload, SimpleTestCase):
    def test_meio_tem_dois_preloads_avif_responsivos(self):
        html = render_to_string(
            "core/_camadas_ia.html", {"ci": "maquina-fria", "meio": 1}
        )
        self.conferir_preloads(html)

    def test_so_fundo_nao_tem_preload(self):
        html = render_to_string(
            "core/_camadas_ia.html", {"ci": "maquina-fria", "fundo": 1}
        )
        self.assertEqual(Preloads(html).links, [])

    def test_imagens_dos_includes_com_meio_existem(self):
        includes = []
        for template in (settings.BASE_DIR / "core/templates/core").glob(
            "imersivo_*.html"
        ):
            for include in re.findall(
                r'{%\s*include\s+"core/_camadas_ia.html"\s+([^%]+)%}',
                template.read_text(),
            ):
                if re.search(r"\bmeio=1\b", include):
                    includes.append(
                        (template, re.search(r'\bci="([^"]+)"', include)[1])
                    )
        self.assertTrue(includes)
        for template, ci in includes:
            for largura in (960, 1920):
                with self.subTest(template=template.name, ci=ci, largura=largura):
                    imagem = settings.BASE_DIR / f"static/img/{ci}/meio-{largura}.avif"
                    self.assertTrue(imagem.is_file(), str(imagem))


class PostPreloadTests(ContratoPreload, TestCase):
    fixtures = FIXTURES

    def test_post_um_tem_dois_preloads(self):
        resposta = self.client.get("/series/ia-na-ficcao/a-maquina-fria/")
        self.assertEqual(resposta.status_code, 200)
        self.conferir_preloads(resposta.content.decode())
