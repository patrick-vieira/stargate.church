"""STAR-85: no desktop dos estilos 3 e 5 só aparece um «Entrar» no cabeçalho.

O HTML tem dois «Entrar» de propósito: o da `.sg-acoes` (desktop) e o
`sg-conta--menu` dentro da `.sg-nav` (menu ☰ no telemóvel). Quem esconde o
segundo é o CSS; o render do Django não aplica CSS, por isso o teste prova o
contrato possível: o HTML tem um de cada e o `estilos.css` tem a regra que
esconde o do menu nos estilos 3 e 5, com a exceção do ☰ aberto.
"""

import re
from html.parser import HTMLParser
from pathlib import Path

from django.test import TestCase

RAIZ = Path(__file__).resolve().parents[2]
ESTILOS_CSS = RAIZ / "static/css/estilos.css"
ENTRAR = re.compile(r"<a\b[^>]*>\s*Entrar\s*</a>")


def _bloco(html, abre, fecha):
    inicio = html.index(abre)
    return html[inicio : html.index(fecha, inicio)]


def _regras(css):
    """Devolve (seletor, corpo, media) de cada regra, sem aninhamento além de @media."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    regras, pilha = [], []
    for m in re.finditer(r"([^{}]*)\{([^{}]*)\}|([^{}]*)\{|\}", css):
        if m.group(1) is not None:
            media = next((c for c in reversed(pilha) if c.startswith("@media")), None)
            regras.append((" ".join(m.group(1).split()), m.group(2), media))
        elif m.group(3) is not None:
            pilha.append(" ".join(m.group(3).split()))
        elif pilha:
            pilha.pop()
    return regras


class ContasNoHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.no_menu = 0

    def handle_starttag(self, tag, attrs):
        if "sg-conta--menu" in dict(attrs).get("class", "").split():
            self.no_menu += 1


class EntrarUmaVezTests(TestCase):
    def test_html_tem_um_entrar_em_cada_sitio(self):
        for estilo in ("3", "5"):
            with self.subTest(estilo=estilo):
                html = self.client.get("/", {"estilo": estilo}).content.decode()
                nav = _bloco(html, '<nav class="sg-nav"', "</nav>")
                acoes = _bloco(html, '<div class="sg-acoes">', "</div>")
                no_menu = ENTRAR.findall(nav)
                nas_acoes = ENTRAR.findall(acoes)
                self.assertEqual(len(no_menu), 1)
                self.assertIn("sg-conta--menu", no_menu[0])
                self.assertEqual(len(nas_acoes), 1)
                self.assertNotIn("sg-conta--menu", nas_acoes[0])
                parser = ContasNoHTML()
                parser.feed(html)
                self.assertEqual(parser.no_menu, 1)

    def test_css_esconde_o_entrar_do_menu_nos_estilos_3_e_5(self):
        regras = _regras(ESTILOS_CSS.read_text())
        escondem = [
            sel
            for sel, corpo, media in regras
            if media is None
            and ".sg-nav .sg-conta--menu" in sel
            and ".sg-menu-aberto" not in sel
            and re.search(r"display:\s*none", corpo)
        ]
        self.assertTrue(escondem, "falta a regra que esconde .sg-nav .sg-conta--menu")
        for estilo in ("3", "5"):
            with self.subTest(estilo=estilo):
                self.assertTrue(any(f'[data-estilo="{estilo}"]' in s for s in escondem))

        mostram = [
            sel
            for sel, corpo, media in regras
            if media
            and "max-width: 1024px" in media
            and ".sg-menu-aberto .sg-nav" in sel
            and "sg-conta--menu" in sel
            and re.search(r"display:\s*(inline-)?flex", corpo)
        ]
        for estilo in ("3", "5"):
            with self.subTest(estilo=estilo, caso="☰ aberto"):
                self.assertTrue(any(f'[data-estilo="{estilo}"]' in s for s in mostram))

    def test_cabecalho_fica_por_cima_com_o_menu_aberto(self):
        regras = _regras(ESTILOS_CSS.read_text())
        self.assertTrue(
            any(
                ".sg-menu-aberto .sg-cab" in sel and re.search(r"z-index:\s*20", corpo)
                for sel, corpo, media in regras
            )
        )
