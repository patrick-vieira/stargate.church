"""STAR-98: conteúdo, navegação e filtro sem dependência de JS ou mídia externa."""

import json
import posixpath
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import TestCase

from core.management.commands.carregar_demo import FIXTURES
from core.models import Ato, Episodio, PostImersivo, Serie

SLUG = "maquinas-e-a-vida"
URL = f"/series/ia-na-ficcao/{SLUG}/"
FONTES = {
    "https://movies.disney.com/wall-e",
    "https://us.macmillan.com/books/9781250236210/apsalmforthewildbuilt/",
    "https://www.universalpicturesathome.com/press-release/the-wild-robot-press-release",
    "https://us.macmillan.com/series/monkrobot",
}


class Elementos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elementos = []

    def handle_starttag(self, tag, attrs):
        self.elementos.append((tag, dict(attrs)))

    handle_startendtag = handle_starttag


def inventario(html):
    """Teto estático conservador: HTML, CSS/JS diretos e todos os fonts do CSS.

    Não é medição de rede. Os dois efeitos visíveis do motor também entram;
    Rive/wasm após interação ficam fora deste orçamento inicial, como no motor.
    """
    parser = Elementos()
    parser.feed(html)
    pendentes = set()
    for tag, attrs in parser.elementos:
        if tag == "link" or (tag == "script" and "src" in attrs):
            url = attrs.get("href", attrs.get("src", ""))
            if url.startswith(settings.STATIC_URL):
                pendentes.add(unquote(urlsplit(url).path[len(settings.STATIC_URL) :]))
    pendentes.update(
        {
            "js/imersivo/efeitos/atmosfera-vida.js",
            "js/imersivo/efeitos/rive-narrador.js",
        }
    )
    tamanhos = {}
    raiz = Path(settings.BASE_DIR) / "static"
    while pendentes:
        nome = pendentes.pop()
        if nome in tamanhos:
            continue
        arquivo = raiz / nome
        tamanhos[nome] = arquivo.stat().st_size
        if arquivo.suffix == ".css":
            for url in re.findall(r"url\(['\"]?([^)'\"]+)", arquivo.read_text()):
                if not urlsplit(url).scheme and not url.startswith("data:"):
                    pendentes.add(
                        posixpath.normpath(posixpath.join(posixpath.dirname(nome), url))
                    )
    return {
        "html": len(html.encode()),
        "arquivos": tamanhos,
        "total": len(html.encode()) + sum(tamanhos.values()),
    }


class VidaTests(TestCase):
    fixtures = FIXTURES

    def setUp(self):
        self.resposta = self.client.get(URL)
        self.html = self.resposta.content.decode()
        self.parser = Elementos()
        self.parser.feed(self.html)

    def test_episodio_nove_e_rota_do_motor(self):
        self.assertEqual(self.resposta.status_code, 200)
        self.assertTemplateUsed(self.resposta, "core/imersivo_vida.html")
        episodio = Episodio.objects.get(slug=SLUG)
        self.assertEqual(episodio.numero, 9)
        self.assertEqual(episodio.post.slug, SLUG)
        self.assertContains(self.resposta, 'data-efeito="atmosfera:vida"')
        self.assertRedirects(
            self.client.get(f"/imersivo/{SLUG}/"), URL, status_code=301
        )

    def test_publicacao_de_post_episodio_e_serie_e_respeitada(self):
        for modelo, filtro in (
            (PostImersivo, {"slug": SLUG}),
            (Episodio, {"slug": SLUG}),
            (Serie, {"slug": "ia-na-ficcao"}),
        ):
            with self.subTest(modelo=modelo):
                modelo.objects.filter(**filtro).update(publicado=False)
                self.assertEqual(self.client.get(URL).status_code, 404)
                if modelo is Serie:
                    hub = self.client.get("/series/ia-na-ficcao/")
                    self.assertEqual(hub.status_code, 404)
                    self.assertNotContains(hub, f'href="{URL}"', status_code=404)
                modelo.objects.filter(**filtro).update(publicado=True)

    def test_tres_atos_e_fontes_completos_no_html(self):
        for texto in (
            "O que vale a pena fazer crescer?",
            "Reparar",
            "Cooperar",
            "Escutar",
            "WALL·E",
            "Andrew Stanton",
            "2008",
            "The Wild Robot",
            "Chris Sanders",
            "2024",
            "A Psalm for the Wild-Built",
            "Becky Chambers",
            "2021",
            "Não é uma descrição das capacidades atuais da IA.",
            "A ajuda deve deixar espaço",
            "Princípio editorial proposto",
            "Voltar ao índice da série",
            "Revisitar O placar",
        ):
            self.assertContains(self.resposta, texto)
        links = {a.get("href") for tag, a in self.parser.elementos if tag == "a"}
        self.assertLessEqual(FONTES, links)
        self.assertIn("/series/ia-na-ficcao/", links)
        self.assertIn("/series/ia-na-ficcao/o-placar/", links)
        self.assertEqual(self.html.count('class="vd-ato"'), 3)

    def test_chips_nativos_e_cartoes_com_destinos_unicos(self):
        radios = [
            a
            for tag, a in self.parser.elementos
            if tag == "input" and a.get("type") == "radio"
        ]
        self.assertEqual(len(radios), 4)
        self.assertEqual({a["name"] for a in radios}, {"vd-caminho"})
        self.assertEqual([a["id"] for a in radios if "checked" in a], ["vd-todos"])
        labels = {
            a["for"]
            for tag, a in self.parser.elementos
            if tag == "label" and "for" in a
        }
        self.assertLessEqual({a["id"] for a in radios}, labels)
        ids = [a["id"] for _, a in self.parser.elementos if "id" in a]
        self.assertEqual(len(ids), len(set(ids)))
        cartoes = [
            a
            for tag, a in self.parser.elementos
            if tag == "article" and "data-caminho" in a
        ]
        self.assertEqual(
            Counter(a["data-caminho"] for a in cartoes),
            Counter(["reparar", "cooperar", "escutar"]),
        )
        for tag, attrs in self.parser.elementos:
            if tag == "a" and attrs.get("href", "").startswith("#"):
                self.assertIn(attrs["href"][1:], ids)
        self.assertNotIn("aria-live=", self.html)

    def test_filtro_css_tem_fallback_e_so_esconde_cartoes(self):
        css = (Path(settings.BASE_DIR) / "static/css/atmosfera-vida.css").read_text()
        self.assertIn(".vd-chips{display:none", css)
        self.assertIn("@supports selector(:has(*))", css)
        for caminho in ("reparar", "cooperar", "escutar"):
            self.assertIn(
                f".vd-mapa:has(#vd-{caminho}:checked) "
                f".vd-cartao:not([data-caminho={caminho}])",
                css,
            )
        ocultos = re.findall(r"([^{}]+)\{[^{}]*display:none[^{}]*\}", css)
        self.assertEqual(len(ocultos), 2)  # controles sem suporte e cartões filtrados
        self.assertTrue(
            all(
                "vd-ato" not in seletor and "vd-fonte" not in seletor
                for seletor in ocultos
            )
        )

    def test_cena_estatica_reduced_motion_e_sem_download_externo(self):
        self.assertContains(self.resposta, "Cena original do Stargate.")
        self.assertContains(self.resposta, 'data-reduzido="estatico"')
        css = (Path(settings.BASE_DIR) / "static/css/atmosfera-vida.css").read_text()
        self.assertIn("@media(prefers-reduced-motion:reduce)", css)
        self.assertNotIn("@keyframes", css)
        self.assertNotIn("position:sticky", css)
        for tag, attrs in self.parser.elementos:
            if tag in {"script", "img", "audio", "video", "iframe"}:
                self.assertFalse(urlsplit(attrs.get("src", "")).scheme)
        self.assertNotIn("autoplay", self.html)
        modulo = (
            Path(settings.BASE_DIR) / "static/js/imersivo/efeitos/atmosfera-vida.js"
        ).read_text()
        self.assertIn('registar("atmosfera:vida"', modulo)
        self.assertIn("if (reduzido) return", modulo)
        self.assertNotIn("requestAnimationFrame", modulo)

    def test_parametros_desconhecidos_reprovam(self):
        ato = Ato.objects.get(post__slug=SLUG)
        ato.full_clean()
        ato.parametros = {"fixar": True}
        with self.assertRaises(ValidationError):
            ato.full_clean()

    def test_hub_cuida_e_link_somente_para_publicado(self):
        resposta = self.client.get("/series/ia-na-ficcao/")
        self.assertContains(resposta, 'data-post="9" data-temas="cuida"')
        self.assertContains(resposta, f'href="{URL}"')
        for modelo in (PostImersivo, Episodio):
            with self.subTest(modelo=modelo):
                modelo.objects.filter(slug=SLUG).update(publicado=False)
                self.assertNotContains(
                    self.client.get("/series/ia-na-ficcao/"), f'href="{URL}"'
                )
                modelo.objects.filter(slug=SLUG).update(publicado=True)

    def test_orcamento_estatico_conservador_abaixo_1_5_mb(self):
        recursos = inventario(self.html)
        self.assertLessEqual(recursos["total"], 1_500_000)
        self.assertIn("css/atmosfera-vida.css", recursos["arquivos"])
        self.assertNotIn("lab/vendor/rive-2.35.0.wasm", recursos["arquivos"])
        print(
            "STAR-98 inventário estático (não é rede): "
            + json.dumps(recursos, ensure_ascii=False)
        )
