"""STAR-142: caixa da boa notícia legível, validação na moldura, subtítulo alinhado.

O Django não aplica CSS: os testes leem os tokens de cada estilo e provam o par
texto/fundo da caixa; o molde é lido pela resposta HTTP.
"""

import re

from django.test import TestCase

from core.tests.test_lancamento_fatos import (
    STARGATE_CSS,
    TOKENS_CSS,
    _bloco_de_tokens,
    _regra,
    _tokens,
    contraste,
)
from core.tests.test_star85_entrar import ESTILOS_CSS, _regras
from noticias.tests.util import criar_artigo

ESTILO_3 = 'html[data-envelope=base][data-estilo="3"]'


class CaixaDaBoaNoticiaTests(TestCase):
    def test_fundo_borda_e_tinta_vem_do_estilo_ativo(self):
        corpo = _regra(STARGATE_CSS.read_text(), ".sg-caixa--sol")
        self.assertRegex(corpo, r"background:\s*var\(--sg-caixa-sol-fundo,")
        self.assertRegex(corpo, r"border-color:\s*var\(--sg-caixa-sol-borda,")
        self.assertRegex(corpo, r"(?<![-\w])color:\s*var\(--sg-tinta\)")
        self.assertNotRegex(corpo, r"background:\s*(linear-gradient\()?#")

    def test_padrao_escuro_e_azul_noite_com_borda_dourada(self):
        tokens = _bloco_de_tokens("3")
        self.assertEqual(tokens["--sg-caixa-sol-fundo"], "#0F1840")
        self.assertEqual(tokens["--sg-caixa-sol-borda"], "#E8C170")

    def test_titulo_e_texto_passam_aa_em_cada_estilo(self):
        base = _tokens(TOKENS_CSS.read_text())
        casos = {"3": _bloco_de_tokens("3"), "5": _bloco_de_tokens("5")}
        for estilo, tokens in casos.items():
            fundos = [tokens["--sg-caixa-sol-fundo"]]
            for texto in ("--sg-tinta", "--sg-tinta-2"):
                for fundo in fundos:
                    with self.subTest(estilo=estilo, texto=texto):
                        razao = contraste(tokens[texto], fundo)
                        self.assertGreaterEqual(razao, 4.5, f"{razao:.2f}:1")
        # estilo base: os dois extremos do degradê de recurso
        for fundo in ("#FFF1D6", "#FDE3D8"):
            for texto in ("--sg-tinta", "--sg-tinta-2"):
                with self.subTest(estilo="base", texto=texto, fundo=fundo):
                    self.assertGreaterEqual(contraste(base[texto], fundo), 4.5)


class ValidacaoDeFatosTests(TestCase):
    def test_canto_e_o_das_outras_caixas(self):
        corpo = _regra(STARGATE_CSS.read_text(), ".sg-fatos")
        self.assertRegex(corpo, r"border-radius:\s*var\(--sg-r2\)")
        self.assertNotIn("--sg-r3", corpo)
        # no estilo 3, r2 é 18 px; r3 (cápsula) não pode voltar para a caixa
        bloco = next(
            c
            for s, c, m in _regras(ESTILOS_CSS.read_text())
            if s == ESTILO_3 and m is None and "--sg-r2" in c
        )
        self.assertIn("--sg-r2: 18px", bloco)

    def test_um_unico_verificado_com_a_data(self):
        artigo = criar_artigo(fontes=3)
        html = self.client.get(f"/artigo/{artigo.slug}/").content.decode()
        secao = html[html.index('class="sg-fatos"') :]
        secao = secao[: secao.index("</section>")]
        self.assertEqual(len(re.findall(r'class="sg-selo"', secao)), 1)
        self.assertNotIn(">verificado<", secao)
        self.assertNotIn("<th>Estado</th>", secao)
        self.assertRegex(secao, r"Verificado em <time datetime=\"\d{4}-\d{2}-\d{2}\">")
        self.assertEqual(secao.count("<tr>"), 1 + 3)  # cabeçalho + uma linha por fonte


class SubtituloTests(TestCase):
    def test_estilo_3_sem_italico_e_sem_centralizar_fora_da_manchete(self):
        regras = {s: c for s, c, m in _regras(ESTILOS_CSS.read_text()) if m is None}
        lede = regras[f"{ESTILO_3} .sg-lede"]
        self.assertNotIn("italic", lede)
        self.assertNotIn("margin-inline", lede)
        self.assertIn(
            "margin-inline: auto", regras[f"{ESTILO_3} .sg-manchete .sg-lede"]
        )

    def test_largura_do_subtitulo_do_artigo_vai_para_o_css(self):
        artigo = criar_artigo(fontes=1)
        html = self.client.get(f"/artigo/{artigo.slug}/").content.decode()
        self.assertNotRegex(html, r'class="sg-lede"[^>]*style=')
        self.assertIn(".sg-art-hero .sg-lede{max-width:40em}", STARGATE_CSS.read_text())
