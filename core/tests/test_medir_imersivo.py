import re

from django.conf import settings
from django.test import SimpleTestCase


class MedirImersivoTests(SimpleTestCase):
    def test_classificacao_de_recursos_pesados(self):
        codigo = (settings.BASE_DIR / "scripts/spike/medir-imersivo.js").read_text()
        self.assertNotIn(r"/three|rive|\.wasm/", codigo)
        definicao = re.search(r"const PESADOS = /(.+?)/;", codigo)
        self.assertIsNotNone(definicao)
        pesados = re.compile(definicao.group(1).replace(r"\/", "/"))

        for url in (
            "/static/lab/vendor/rive-canvas-2.35.0.9d3eb2459ed8.js",
            "/static/lab/vendor/three-0.160.0.module.a762b8588c6a.js",
            "/static/lab/vendor/rive-2.35.0.2e720b85f097.wasm",
            "/static/rive/narrador.abc123.riv",
        ):
            with self.subTest(url=url):
                self.assertIsNotNone(pesados.search(url))

        for url in (
            "/static/js/imersivo/efeitos/rive-narrador.c57981249129.js",
            "/static/js/imersivo/efeitos/three-gira.js",
        ):
            with self.subTest(url=url):
                self.assertIsNone(pesados.search(url))
