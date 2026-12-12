"""STAR-105: contrato de CSS crítico das páginas editoriais."""

import gzip
import io
from contextlib import redirect_stdout
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.tests.css_comum import assert_contrato, assert_manifesto, lista_fontes
from noticias.models import Artigo
from scripts import css_critico as css
from scripts.cenarios_css_noticias import AUDIO, IMAGEM, criar_cenario


class NoticiasCriticoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cenario = criar_cenario()

    def urls(self):
        return {
            "noticias": reverse("noticias:home"),
            "tema": reverse("noticias:tema", args=["energia"]),
            "artigo": reverse("noticias:artigo", args=[self.cenario["artigo"].slug]),
        }

    def test_carregamento_e_manifesto_em_cada_variante(self):
        for kind, url in self.urls().items():
            for requested in ("0", "1", "2", "3", "4", "5", "invalido"):
                with self.subTest(pagina=kind, estilo=requested):
                    self.client.cookies.clear()
                    response = self.client.get(url, {"estilo": requested})
                    self.assertEqual(response.status_code, 200)
                    style = response.context["estilo_base"]
                    assert_contrato(self, response.content.decode(), f"{kind}-{style}")
            for style in css.STYLES:
                assert_manifesto(self, f"{kind}-{style}")

    def test_vazios_paginacao_e_404(self):
        self.assertEqual(
            self.client.get(self.urls()["noticias"], {"pagina": 2}).status_code, 200
        )
        self.assertEqual(
            self.client.get(self.urls()["tema"], {"pagina": 2}).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("noticias:tema", args=["inexistente"])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("noticias:artigo", args=[self.cenario["rascunho"].slug])
            ).status_code,
            404,
        )
        Artigo.objects.update(estado=Artigo.Estado.RASCUNHO)
        for kind in ("noticias", "tema"):
            response = self.client.get(self.urls()[kind], {"estilo": "0"})
            self.assertEqual(response.status_code, 200)
            assert_contrato(self, response.content.decode(), f"{kind}-0")

    def test_variantes_editoriais_e_script_do_ceu(self):
        artigo = self.cenario["artigo"]
        response = self.client.get(self.urls()["noticias"], {"hora": "3"})
        html = response.content.decode()
        self.assertLess(
            html.index("document.currentScript.parentNode.setAttribute"),
            html.index('<section class="sg-wrap sg-manchete"'),
        )
        response = self.client.get(self.urls()["artigo"])
        self.assertContains(response, "sg-art-hero")
        self.assertNotContains(response, "<audio", html=False)
        for fields, expected in (
            ({"ficcao": True}, "FICÇÃO"),
            ({"demonstracao": True}, "DEMONSTRAÇÃO"),
            ({"imagem_url": IMAGEM, "audio_url": AUDIO, "resumo": ""}, AUDIO),
        ):
            with self.subTest(fields=fields):
                Artigo.objects.filter(pk=artigo.pk).update(**fields)
                response = self.client.get(self.urls()["artigo"])
                self.assertContains(response, expected)
                if "imagem_url" in fields:
                    self.assertContains(response, IMAGEM)
                Artigo.objects.filter(pk=artigo.pk).update(
                    ficcao=False,
                    demonstracao=False,
                    imagem_url="",
                    audio_url="",
                    resumo="Resumo fictício",
                )


class NoticiasExtracaoTests(SimpleTestCase):
    def test_artefatos_limites_fontes_e_selecao(self):
        for name in css.NEWS_PAGES:
            with self.subTest(pagina=name):
                generated = css.generate(name)
                self.assertEqual(
                    generated, (css.ROOT / f"static/css/critico/{name}.css").read_text()
                )
                self.assertLessEqual(
                    len(gzip.compress(generated.encode(), compresslevel=9)), css.LIMIT
                )
                self.assertEqual(css.preload_fonts(name, generated), lista_fontes(name))
                self.assertLessEqual(len(lista_fontes(name)), 4)
                targets = css.selection(name)
                if name.startswith("tema-"):
                    self.assertTrue(any(n["tag"] == "h2" for n in targets))
                if name.startswith("artigo-"):
                    self.assertTrue(
                        any(
                            "sg-art-hero" in n["attrs"].get("class", "").split()
                            for n in targets
                        )
                    )
                    self.assertFalse(
                        any(
                            n["attrs"].get("id") == "cartao-comentario" for n in targets
                        )
                    )

    def test_checker_reprova_adulteracao_de_cada_variante(self):
        with (
            TemporaryDirectory() as directory,
            redirect_stdout(io.StringIO()),
            patch.object(css, "all_pages", return_value=css.NEWS_PAGES),
            patch.object(css, "generate", cache(css.generate)),
            patch.object(css, "preload_fonts", cache(css.preload_fonts)),
        ):
            target = Path(directory)
            self.assertEqual(css.run(output=target), 0)
            self.assertEqual(css.run(verify=True, output=target), 0)
            for name in css.NEWS_PAGES:
                with patch.object(
                    css, "all_pages", return_value={name: css.NEWS_PAGES[name]}
                ):
                    self._provar_adulteracoes(target, name)

    def _provar_adulteracoes(self, target, name):
        for suffix in (".css", ".fontes.json"):
            path = target / (name + suffix)
            original = path.read_text()
            path.write_text(original + "alterado")
            self.assertEqual(css.run(verify=True, output=target), 1)
            path.write_text(original)
