"""Passagem de lançamento: estáticos com hash (importmap dos módulos), sitemap
com museu e temas, /series/ → índice das séries no portal."""

import json
import re
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, TestCase

from core.templatetags import core_estaticos
from noticias.tests.util import criar_artigo, criar_tema

from .test_series import FIXTURES

PASTAS_TEMPLATES = [
    settings.BASE_DIR / app / "templates"
    for app in ("core", "noticias", "leitores", "newsletter")
]
LITERAL = re.compile(r"""["'(]/static/""")


def _com_hash(caminho):
    base, ext = caminho.rsplit(".", 1)
    return f"/static/{base}.abc123.{ext}"


class SemStaticLiteralTests(SimpleTestCase):
    """Com o manifest só o {% static %} dá o nome com hash."""

    def test_nenhum_template_com_static_literal(self):
        for pasta in PASTAS_TEMPLATES:
            for f in pasta.rglob("*.html"):
                with self.subTest(template=str(f.relative_to(settings.BASE_DIR))):
                    self.assertIsNone(LITERAL.search(f.read_text()))

    def test_nenhum_js_monta_caminho_static(self):
        raiz = settings.BASE_DIR / "static"
        for pasta in ("js", "museu"):
            for f in (raiz / pasta).rglob("*.js"):
                with self.subTest(js=str(f.relative_to(raiz))):
                    self.assertNotIn("/static/", f.read_text())

    def test_vendor_sem_source_map_inexistente(self):
        # O manifest estrito falha o collectstatic se o .map não existir.
        vendor = settings.BASE_DIR / "static/lab/vendor"
        for f in vendor.glob("*.js"):
            for m in re.finditer(r"(?m)^//# sourceMappingURL=(.*)$", f.read_text()):
                with self.subTest(js=f.name):
                    self.assertTrue((vendor / m.group(1).strip()).is_file())


class MapaModulosTests(SimpleTestCase):
    def test_sem_hash_so_os_especificadores(self):
        mapa = core_estaticos.mapa(
            "js/imersivo", three="lab/vendor/three-0.160.0.module.js"
        )
        self.assertEqual(
            mapa, {"imports": {"three": "/static/lab/vendor/three-0.160.0.module.js"}}
        )

    def test_com_hash_mapeia_motor_e_todos_os_efeitos(self):
        with mock.patch.object(core_estaticos, "static", _com_hash):
            imports = core_estaticos.mapa("js/imersivo")["imports"]
        self.assertEqual(
            imports["/static/js/imersivo/motor.js"],
            "/static/js/imersivo/motor.abc123.js",
        )
        efeitos = list((settings.BASE_DIR / "static/js/imersivo/efeitos").glob("*.js"))
        self.assertTrue(efeitos)
        for f in efeitos:
            chave = f"/static/js/imersivo/efeitos/{f.name}"
            self.assertEqual(imports[chave], _com_hash(f"js/imersivo/efeitos/{f.name}"))

    def test_com_hash_mapeia_os_modulos_do_museu(self):
        with mock.patch.object(core_estaticos, "static", _com_hash):
            imports = core_estaticos.mapa("museu")["imports"]
        for nome in ("app", "cartao", "museu", "modelo"):
            self.assertEqual(
                imports[f"/static/museu/{nome}.js"], f"/static/museu/{nome}.abc123.js"
            )

    def test_tag_emite_json_valido(self):
        html = core_estaticos.mapa_modulos("museu", three="x.js")
        corpo = re.fullmatch(r'<script type="importmap">(.*)</script>', html).group(1)
        self.assertEqual(json.loads(corpo)["imports"]["three"], "/static/x.js")


class ImportmapNasPaginasTests(TestCase):
    fixtures = FIXTURES

    def _antes_do_modulo(self, caminho, entrada):
        html = self.client.get(caminho).content.decode()
        self.assertEqual(html.count('type="importmap"'), 1)
        self.assertLess(html.index('type="importmap"'), html.index(entrada))

    def test_imersivos_tem_um_importmap_antes_do_motor(self):
        for caminho in (
            "/series/ia-na-ficcao/",
            "/series/ia-na-ficcao/a-maquina-fria/",
            "/series/ia-na-ficcao/o-placar/",
        ):
            with self.subTest(caminho=caminho):
                self._antes_do_modulo(caminho, "js/imersivo/motor.js")

    def test_museu_tem_importmap_antes_do_app(self):
        self._antes_do_modulo("/museu/", "museu/app.js")


class SitemapLancamentoTests(TestCase):
    fixtures = FIXTURES

    @classmethod
    def setUpTestData(cls):
        cls.tema = criar_tema("Energia limpa", slug="energia-limpa-lanc")
        # Tema só entra no mapa com artigo real publicado (não demonstração).
        criar_artigo(temas=[cls.tema])

    def _sitemap(self):
        with self.settings(ALLOWED_HOSTS=["stargate.church"]):
            r = self.client.get(
                "/sitemap.xml", HTTP_HOST="stargate.church", secure=True
            )
        self.assertEqual(r.status_code, 200)
        return r.content.decode()

    def test_museu_e_temas_no_sitemap_com_o_host_do_pedido(self):
        xml = self._sitemap()
        self.assertIn("<loc>https://stargate.church/museu/</loc>", xml)
        self.assertIn(
            "<loc>https://stargate.church/tema/energia-limpa-lanc/</loc>", xml
        )
        self.assertNotIn("localhost", xml)
        self.assertNotIn("example.com", xml)

    def test_temas_do_sitemap_respondem_200(self):
        xml = self._sitemap()
        urls = re.findall(r"<loc>https://stargate.church(/tema/[^<]+)</loc>", xml)
        self.assertTrue(urls)
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get("/museu/").status_code, 200)


class SeriesIndiceTests(TestCase):
    def test_series_301_para_a_lista_do_portal(self):
        r = self.client.get("/series/")
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r["Location"], "/#series")

    def test_portal_tem_a_secao_series(self):
        self.assertContains(self.client.get("/"), 'id="series"')
