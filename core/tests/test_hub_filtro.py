from html.parser import HTMLParser
from pathlib import Path

from django.conf import settings
from django.test import TestCase

from core.management.commands.carregar_demo import FIXTURES

TEMAS = {"manda", "luta", "sente", "cuida", "ve"}
MAPEAMENTO = {
    "5": "manda",
    "1": "manda",
    "3": "sente",
    "2": "luta",
    "6": "luta sente",
    "7": "ve",
    "4": "sente cuida",
    "8": "manda luta sente cuida ve",
    "9": "cuida",
}


class ElementosHub(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elementos = []
        self.no_filtro = False
        self.radios = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elementos.append((tag, attrs))
        if tag == "fieldset" and attrs.get("class") == "hb-chips":
            self.no_filtro = True
        if self.no_filtro and tag == "input" and attrs.get("type") == "radio":
            self.radios.append(attrs)

    def handle_endtag(self, tag):
        if tag == "fieldset":
            self.no_filtro = False


class HubFiltroTests(TestCase):
    fixtures = FIXTURES

    def setUp(self):
        resposta = self.client.get("/series/ia-na-ficcao/")
        self.assertEqual(resposta.status_code, 200)
        self.hub = ElementosHub()
        self.hub.feed(resposta.content.decode())

    def test_fieldset_com_seis_radios_e_todas_marcado(self):
        self.assertIn(
            ("fieldset", {"class": "hb-chips", "aria-labelledby": "hb-t-filtro"}),
            self.hub.elementos,
        )
        self.assertEqual(len(self.hub.radios), 6)
        self.assertEqual({r["name"] for r in self.hub.radios}, {"hb-q"})
        self.assertEqual(
            {r["id"] for r in self.hub.radios},
            {f"hb-q-{tema}" for tema in TEMAS | {"todas"}},
        )
        self.assertEqual(
            [r["id"] for r in self.hub.radios if "checked" in r], ["hb-q-todas"]
        )

    def test_cartoes_com_mapeamento_e_todos_os_temas(self):
        cartoes = [
            attrs
            for tag, attrs in self.hub.elementos
            if tag == "article" and "hb-cartao" in attrs.get("class", "").split()
        ]
        estacoes = [c for c in cartoes if "data-post" in c]
        self.assertEqual(len(estacoes), 9)
        encontrados = set()
        for cartao in estacoes:
            with self.subTest(post=cartao["data-post"]):
                temas = set(cartao.get("data-temas", "").split())
                self.assertTrue(temas)
                self.assertLessEqual(temas, TEMAS)
                self.assertEqual(cartao["data-temas"], MAPEAMENTO[cartao["data-post"]])
                encontrados.update(temas)
        self.assertEqual(encontrados, TEMAS)
        for cartao in cartoes:
            if "data-post" not in cartao:
                self.assertNotIn("data-temas", cartao)

    def test_css_filtra_apenas_estacoes_para_cada_tema(self):
        css = (Path(settings.BASE_DIR) / "static/css/atmosfera-hub.css").read_text()
        for tema in TEMAS:
            with self.subTest(tema=tema):
                self.assertIn(
                    f".hb-raiz:has(#hb-q-{tema}:checked) "
                    f".hb-cartao[data-post]:not([data-temas~={tema}])",
                    css,
                )
