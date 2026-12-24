"""STAR-81: estilo 5 (Bloco) a 390 px.

1. O cabeçalho não tem vão branco: sem a nav (≤ 1024 px), a marca preta
   estica até ao ☰, que encosta à direita sem margem.
2. «TODAS AS NOTÍCIAS →» fica numa linha: o rótulo e a seta estão no mesmo <a> e o
   CSS do estilo 5 proíbe a quebra dentro dele (o cabeçalho da secção
   embrulha e o rótulo desce inteiro quando não cabe ao lado do título).

O render do Django não aplica CSS; o teste prova o contrato possível no HTML
e no `estilos.css`, e que o estilo 3 não ganhou estas regras.
"""

import re

from django.test import TestCase

from core.tests.test_star85_entrar import ESTILOS_CSS, _regras

E5 = '[data-estilo="5"]'
E3 = '[data-estilo="3"]'


def _corpos(regras, alvo, media=None):
    return [
        corpo
        for sel, corpo, med in regras
        if sel.endswith(alvo)
        and E5 in sel
        and (media is None or (med and media in med))
    ]


class BlocoA390Tests(TestCase):
    def setUp(self):
        self.regras = _regras(ESTILOS_CSS.read_text())

    def test_rotulo_e_seta_no_mesmo_link(self):
        html = self.client.get("/noticias/", {"estilo": "5"}).content.decode()
        self.assertRegex(
            html, r'class="sg-sec__cab"><h2>[^<]*</h2><a [^>]*>Todas as notícias →</a>'
        )

    def test_css_nao_quebra_o_rotulo_da_secao_no_estilo_5(self):
        self.assertTrue(
            any(
                re.search(r"white-space:\s*nowrap", c)
                for c in _corpos(self.regras, ".sg-sec__cab a")
            )
        )
        self.assertTrue(
            any(
                re.search(r"flex-wrap:\s*wrap", c)
                for c in _corpos(self.regras, ".sg-sec__cab")
            )
        )

    def test_cabecalho_sem_vao_no_estilo_5_ate_1024(self):
        marca = _corpos(self.regras, ".sg-cab .sg-marca", "max-width: 1024px")
        self.assertTrue(any(re.search(r"flex:\s*1\b", c) for c in marca))
        burger = _corpos(self.regras, ".sg-burger", "max-width: 1024px")
        self.assertTrue(any(re.search(r"margin:\s*0\b", c) for c in burger))

    def test_estilo_3_sem_as_regras_novas(self):
        for sel, corpo, _ in self.regras:
            if E3 in sel and E5 not in sel and ".sg-sec__cab" in sel:
                with self.subTest(sel=sel):
                    self.assertNotRegex(
                        corpo, r"white-space:\s*nowrap|flex-wrap:\s*wrap"
                    )
