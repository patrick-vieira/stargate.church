"""Contrato compartilhado dos documentos com CSS crítico comum."""

import json
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.test import override_settings

from core.templatetags.core_estaticos import css_inline, fontes_preload
from core.tests.test_css_critico import Links
from scripts import css_critico as css


def lista_fontes(name):
    return json.loads((css.ROOT / f"static/css/critico/{name}.fontes.json").read_text())


def assert_contrato(test, html, name):
    head = html.split("</head>")[0]
    test.assertIn(str(css_inline(f"css/critico/{name}.css")), head)
    parser = Links()
    parser.feed(html)
    links = [link for link, fallback in parser.links if not fallback]
    fallback = [link["href"] for link, fallback in parser.links if fallback]
    expected = [
        "/static/" + source
        for source in css.sources(name)
        if source != "css/tokens.css"
    ]
    test.assertEqual([link["href"] for link in links], expected)
    test.assertEqual(fallback, expected)
    for link in links:
        test.assertEqual(link.get("media"), "print")
        test.assertEqual(link.get("onload"), "this.media='all'")
        test.assertTrue(finders.find(link["href"].removeprefix("/static/")))
    parser = css.HeroHTML()
    parser.feed(html)
    preloads = [
        n["attrs"]
        for n in parser.nodes
        if n["tag"] == "link" and n["attrs"].get("as") == "font"
    ]
    fonts = lista_fontes(name)
    test.assertTrue(preloads)
    test.assertLessEqual(len(preloads), 4)
    test.assertEqual(
        [link["href"] for link in preloads],
        list(dict.fromkeys("/static/" + font["arquivo"] for font in fonts)),
    )
    for link in preloads:
        test.assertIn("crossorigin", link)
        test.assertTrue(finders.find(link["href"].removeprefix("/static/")))
        test.assertLess(html.index(link["href"]), html.index(css.HEADER.strip()))
    test.assertEqual("css/viagem-estrelas.css" in html, name.endswith("-3"))
    return fonts


def assert_manifesto(test, name):
    def hashed(path):
        return "/static/" + path.replace(".woff2", ".teste123.woff2")

    with (
        override_settings(DEBUG=True),
        patch("core.templatetags.core_estaticos.static", side_effect=hashed),
    ):
        inline = str(css_inline(f"css/critico/{name}.css"))
        preload = str(fontes_preload(name))
    for font in lista_fontes(name):
        test.assertIn(hashed(font["arquivo"]), inline)
        test.assertIn(hashed(font["arquivo"]), preload)
