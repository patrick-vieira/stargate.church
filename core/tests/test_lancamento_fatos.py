"""Passagem de lançamento (PR 1): caixa de fatos legível, favicon e meta description.

1. A caixa «Validação de fatos» deixou de ter fundo claro fixo: fundo, borda e
   linhas vêm do envelope ativo (`--sg-fatos-*` em `estilos.css`, com o verde
   claro do base como valor de recurso) e o texto usa a `--sg-tinta` do mesmo
   tema. O render do Django não aplica CSS: o teste lê os tokens de cada estilo
   e prova que cada par texto/fundo passa AA (≥ 4,5:1).
2. Favicon: `static/favicon.svg` + `favicon.ico`, `<link rel="icon">` nas três
   bases (noticias/base.html, museu.html, 404.html) e `/favicon.ico` deixa de
   dar 404.
3. Meta description no portal (e em /noticias/ e /tema/<slug>/, que não tinham).
"""

import re

from django.test import TestCase

from core.tests.test_star85_entrar import ESTILOS_CSS, RAIZ, _regras
from noticias.tests.util import criar_artigo, criar_tema

STARGATE_CSS = RAIZ / "static/css/stargate.css"
TOKENS_CSS = RAIZ / "static/css/tokens.css"
TEXTOS = ("--sg-tinta", "--sg-tinta-2", "--sg-tinta-3")


def _lum(hexa):
    hexa = hexa.lstrip("#")
    if len(hexa) == 3:
        hexa = "".join(c * 2 for c in hexa)
    canais = [int(hexa[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    canais = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais
    ]
    return 0.2126 * canais[0] + 0.7152 * canais[1] + 0.0722 * canais[2]


def contraste(a, b):
    claro, escuro = sorted((_lum(a), _lum(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def _tokens(corpo):
    return dict(re.findall(r"(--sg-[\w-]+)\s*:\s*(#[0-9A-Fa-f]{3,6})\b", corpo))


def _bloco_de_tokens(estilo):
    alvo = f'html[data-envelope=base][data-estilo="{estilo}"]'
    for sel, corpo, media in _regras(ESTILOS_CSS.read_text()):
        if sel == alvo and media is None and "--sg-tinta:" in corpo:
            return _tokens(corpo)
    raise AssertionError(f"sem bloco de tokens do estilo {estilo}")


def _regra(css, seletor):
    return next(c for s, c, m in _regras(css) if s == seletor and m is None)


class CaixaDeFatosTests(TestCase):
    def test_caixa_usa_tokens_e_nao_cor_fixa(self):
        corpo = _regra(STARGATE_CSS.read_text(), ".sg-fatos")
        self.assertRegex(corpo, r"background:\s*var\(--sg-fatos-fundo,#EEF8F2\)")
        self.assertRegex(corpo, r"border:[^;]*var\(--sg-fatos-borda\b")
        self.assertRegex(corpo, r"(?<![-\w])color:\s*var\(--sg-tinta\)")
        self.assertNotRegex(corpo, r"background:\s*#")
        css = STARGATE_CSS.read_text()
        self.assertNotIn("solid #C6E2D4", css)
        self.assertNotIn("solid #9FD3BC", css)

    def test_estilos_3_e_5_definem_o_fundo_da_caixa(self):
        for estilo in ("3", "5"):
            with self.subTest(estilo=estilo):
                tokens = _bloco_de_tokens(estilo)
                for nome in (
                    "--sg-fatos-fundo",
                    "--sg-fatos-borda",
                    "--sg-fatos-linha",
                ):
                    self.assertIn(nome, tokens)

    def test_texto_da_caixa_passa_aa_em_cada_estilo(self):
        base = _tokens(TOKENS_CSS.read_text())
        base["--sg-fatos-fundo"] = "#EEF8F2"  # valor de recurso em stargate.css
        casos = {"base": base, "3": _bloco_de_tokens("3"), "5": _bloco_de_tokens("5")}
        for estilo, tokens in casos.items():
            for texto in TEXTOS:
                with self.subTest(estilo=estilo, texto=texto):
                    razao = contraste(tokens[texto], tokens["--sg-fatos-fundo"])
                    self.assertGreaterEqual(razao, 4.5, f"{razao:.2f}:1")

    def test_artigo_com_fontes_mostra_a_caixa(self):
        artigo = criar_artigo(fontes=2)
        r = self.client.get(f"/artigo/{artigo.slug}/", {"estilo": "3"})
        self.assertContains(r, 'class="sg-fatos" id="validacao-de-fatos"')


class FaviconTests(TestCase):
    ICONES = (
        '<link rel="icon" href="/static/favicon.ico" sizes="32x32">',
        '<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">',
    )

    def test_ficheiros_existem(self):
        svg = (RAIZ / "static/favicon.svg").read_text()
        self.assertIn("<svg", svg)
        self.assertIn('fill="#EB5A3C"', svg)  # a estrela do logótipo
        ico = (RAIZ / "static/favicon.ico").read_bytes()
        self.assertEqual(ico[:4], b"\x00\x00\x01\x00")  # cabeçalho ICO

    def test_favicon_ico_na_raiz_nao_da_404(self):
        r = self.client.get("/favicon.ico")
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r["Location"], "/static/favicon.ico")

    def test_link_rel_icon_nas_bases(self):
        tema = criar_tema("Energia")
        artigo = criar_artigo(temas=[tema])
        for url in (
            "/",
            "/noticias/",
            f"/tema/{tema.slug}/",
            f"/artigo/{artigo.slug}/",
            "/museu/",
            "/nao-existe-xyz/",
        ):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                for link in self.ICONES:
                    self.assertIn(link, html)
                self.assertNotIn('href="data:,"', html)


class MetaDescriptionTests(TestCase):
    def _descricoes(self, url):
        html = self.client.get(url).content.decode()
        return re.findall(r'<meta name="description" content="([^"]+)">', html)

    def test_portal_tem_uma_descricao(self):
        descricoes = self._descricoes("/")
        self.assertEqual(len(descricoes), 1)
        self.assertIn("histórias em episódios", descricoes[0])

    def test_noticias_e_tema_tem_uma_descricao(self):
        tema = criar_tema("Clima")
        criar_artigo(temas=[tema])
        for url in ("/noticias/", f"/tema/{tema.slug}/"):
            with self.subTest(url=url):
                self.assertEqual(len(self._descricoes(url)), 1)
        self.assertIn("Clima no Stargate", self._descricoes(f"/tema/{tema.slug}/")[0])

    def test_artigo_continua_com_uma_so_descricao(self):
        artigo = criar_artigo()
        self.assertEqual(self._descricoes(f"/artigo/{artigo.slug}/"), [artigo.resumo])
