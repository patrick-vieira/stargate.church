"""Inclusão síncrona de JavaScript local nos templates."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.template import Context, Template
from django.test import SimpleTestCase, override_settings

from core.templatetags.core_estaticos import _js_em_cache


class JsInlineTests(SimpleTestCase):
    def setUp(self):
        self.addCleanup(_js_em_cache.cache_clear)
        _js_em_cache.cache_clear()
        self.pasta = TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.arquivo = Path(self.pasta.name) / "teste.js"
        self.arquivo.write_text("window.teste = 'ação';", encoding="utf-8")

    def renderizar(self, caminho="js/teste.js"):
        return Template(
            '{% load core_estaticos %}{% js_inline "' + caminho + '" %}'
        ).render(Context())

    def test_inline_correto(self):
        with patch(
            "core.templatetags.core_estaticos.finders.find",
            return_value=str(self.arquivo),
        ) as buscar:
            self.assertEqual(
                self.renderizar(), "<script>window.teste = 'ação';</script>"
            )
        buscar.assert_called_once_with("js/teste.js")

    def test_rejeita_caminhos_invalidos_antes_de_buscar(self):
        with patch("core.templatetags.core_estaticos.finders.find") as buscar:
            for caminho in (
                "../teste.js",
                "js/../teste.js",
                "/teste.js",
                "C:/teste.js",
                "js/teste.css",
            ):
                with self.subTest(caminho=caminho), self.assertRaises(ValueError):
                    self.renderizar(caminho)
        buscar.assert_not_called()

    def test_escapa_fechamento_script_sem_distinguir_maiusculas(self):
        self.arquivo.write_text('const texto = "</script></SCRIPT>";', encoding="utf-8")
        with patch(
            "core.templatetags.core_estaticos.finders.find",
            return_value=str(self.arquivo),
        ):
            self.assertEqual(
                self.renderizar(),
                '<script>const texto = "<\\/script><\\/SCRIPT>";</script>',
            )

    def test_cache_apenas_fora_de_debug(self):
        with patch(
            "core.templatetags.core_estaticos.finders.find",
            return_value=str(self.arquivo),
        ) as buscar:
            with override_settings(DEBUG=False):
                self.renderizar()
                self.arquivo.write_text("window.teste = 2;", encoding="utf-8")
                self.assertIn("'ação'", self.renderizar())
                self.assertEqual(buscar.call_count, 1)
            with override_settings(DEBUG=True):
                self.assertIn("= 2", self.renderizar())
                self.arquivo.write_text("window.teste = 3;", encoding="utf-8")
                self.assertIn("= 3", self.renderizar())
            self.assertEqual(buscar.call_count, 3)
