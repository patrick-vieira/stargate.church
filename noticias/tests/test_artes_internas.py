"""Artes internas das matérias (STAR-146): ponto certo e página sempre inteira."""

import json
import re
from html import unescape
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from noticias import artes_internas
from noticias.artes_internas import ARTES_INTERNAS, ArteInterna, Medida, inserir_artes
from noticias.servicos import processar_corpo

from .util import criar_artigo

SLUG = "materia-de-teste"
PRIMEIRA = "A primeira frase é única."
SEGUNDA = "A segunda frase também é única."


def _arte(
    n=1, ancoras=(PRIMEIRA,), legenda="Legenda da figura.", alt="Descrição da figura."
):
    return ArteInterna(
        slug=SLUG,
        n=n,
        ancoras=ancoras,
        legenda=legenda,
        alt=alt,
        largo=Medida(960, 520),
        estreito=Medida(360, 600),
    )


CORPO = (
    f"<p>Abertura. {PRIMEIRA} Continua o mesmo parágrafo.</p>"
    "<h2>Meio</h2>"
    f"<ul><li>Item um</li><li>{SEGUNDA}</li></ul>"
    "<p>Fim.</p>"
)


def _sem_figuras(html):
    return re.sub(r'<figure class="sg-interna".*?</figure>', "", html, flags=re.S)


def _texto(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


class PontoDeEntradaTests(TestCase):
    def _com(self, *artes):
        return self.enterContext(
            mock.patch.object(artes_internas, "ARTES_INTERNAS", artes)
        )

    def test_figura_entra_depois_do_bloco_inteiro_da_frase(self):
        self._com(_arte())
        saida = inserir_artes(CORPO, SLUG)
        fim_paragrafo = saida.index("mesmo parágrafo.</p>") + len(
            "mesmo parágrafo.</p>"
        )
        self.assertTrue(saida[fim_paragrafo:].startswith('<figure class="sg-interna"'))
        self.assertEqual(saida.count("<figure"), 1)

    def test_frase_em_lista_entra_depois_da_lista(self):
        self._com(_arte(ancoras=(SEGUNDA,)))
        saida = inserir_artes(CORPO, SLUG)
        self.assertIn("</ul><figure", saida)
        self.assertNotIn("</li><figure", saida)

    def test_duas_ancoras_na_mesma_materia(self):
        self._com(_arte(1, (PRIMEIRA,)), _arte(2, (SEGUNDA,)))
        saida = inserir_artes(CORPO, SLUG)
        self.assertEqual(saida.count('<figure class="sg-interna"'), 2)
        self.assertLess(saida.index(f'data-interna="{SLUG}-1"'), saida.index("<h2>"))
        self.assertGreater(saida.index(f'data-interna="{SLUG}-2"'), saida.index("<h2>"))

    def test_frase_ausente_nao_mostra_nem_quebra(self):
        self._com(_arte(ancoras=("Frase que não existe.",)))
        self.assertEqual(inserir_artes(CORPO, SLUG), CORPO)

    def test_frase_repetida_nao_mostra(self):
        corpo = f"<p>{PRIMEIRA}</p><p>{PRIMEIRA}</p>"
        self._com(_arte())
        self.assertEqual(inserir_artes(corpo, SLUG), corpo)

    def test_segunda_ancora_vale_quando_a_primeira_falha(self):
        self._com(_arte(ancoras=("Não existe.", SEGUNDA)))
        self.assertIn("</ul><figure", inserir_artes(CORPO, SLUG))

    def test_frase_com_realce_e_entidade_ainda_casa(self):
        corpo = "<p>Custa <strong>3%</strong> a&nbsp;mais &amp; sobe.</p><p>Fim.</p>"
        self._com(_arte(ancoras=("Custa 3% a mais & sobe.",)))
        self.assertIn("</p><figure", inserir_artes(corpo, SLUG))

    def test_corpo_vazio_e_slug_sem_arte(self):
        self._com(_arte())
        self.assertEqual(inserir_artes("", SLUG), "")
        self.assertEqual(inserir_artes(None, SLUG), None)
        self.assertEqual(inserir_artes(CORPO, "outra-materia"), CORPO)

    def test_sem_figura_dentro_de_figura(self):
        corpo = (
            "<figure><img src='x.png' alt='x'>"
            f"<figcaption>{PRIMEIRA}</figcaption></figure><p>Fim.</p>"
        )
        self._com(_arte())
        saida = inserir_artes(corpo, SLUG)
        interna = re.search(
            r'<figure class="sg-interna".*?</figure>', saida, re.S
        ).group()
        self.assertEqual(interna.count("<figure"), 1)
        self.assertEqual(_sem_figuras(saida), corpo)

    def test_legenda_e_alt_presentes(self):
        self._com(_arte())
        saida = inserir_artes(CORPO, SLUG)
        self.assertIn(
            '<figcaption class="sg-legenda">Legenda da figura.</figcaption>', saida
        )
        self.assertIn('alt="Descrição da figura."', saida)

    def test_tirando_as_figuras_o_texto_e_o_mesmo(self):
        self._com(_arte(1, (PRIMEIRA,)), _arte(2, (SEGUNDA,)))
        saida = inserir_artes(CORPO, SLUG)
        self.assertEqual(_sem_figuras(saida), CORPO)
        self.assertEqual(_texto(_sem_figuras(saida)), _texto(CORPO))

    def test_gerada_ganha_aviso_de_ia(self):
        gerada = ArteInterna(
            slug=SLUG,
            n=1,
            ancoras=(PRIMEIRA,),
            legenda="Legenda.",
            alt="Alt.",
            gerada=Medida(1200, 800),
        )
        self._com(gerada)
        saida = inserir_artes(CORPO, SLUG)
        self.assertIn(f"{SLUG}-1.webp", saida)
        self.assertIn("gerada por IA", saida)


class CatalogoTests(TestCase):
    def test_nenhum_arquivo_falta(self):
        for arte in ARTES_INTERNAS:
            for caminho in arte.caminhos():
                with self.subTest(arte=arte.chave, caminho=caminho):
                    self.assertTrue((settings.BASE_DIR / "static" / caminho).is_file())

    def test_toda_arte_tem_legenda_alt_e_ancora(self):
        for arte in ARTES_INTERNAS:
            with self.subTest(arte=arte.chave):
                self.assertTrue(
                    arte.legenda.strip() and arte.alt.strip() and arte.ancoras
                )

    def test_chaves_nao_se_repetem(self):
        chaves = [arte.chave for arte in ARTES_INTERNAS]
        self.assertEqual(len(chaves), len(set(chaves)))


class NaPaginaTests(TestCase):
    def setUp(self):
        self.enterContext(
            mock.patch.object(artes_internas, "ARTES_INTERNAS", (_arte(),))
        )
        self.artigo = criar_artigo(titulo="Matéria de teste", corpo=CORPO)
        self.artigo.slug = SLUG
        self.artigo.save(update_fields=["slug"])

    def test_figura_aparece_na_pagina_e_o_corpo_gravado_nao_muda(self):
        resposta = self.client.get(reverse("noticias:artigo", args=[SLUG]), secure=True)
        self.assertContains(resposta, f'data-interna="{SLUG}-1"')
        self.artigo.refresh_from_db()
        self.assertEqual(self.artigo.corpo, CORPO)

    def test_processar_corpo_sem_slug_nao_insere(self):
        html, _ = processar_corpo(CORPO)
        self.assertNotIn("sg-interna", html)
        html, _ = processar_corpo(CORPO, SLUG)
        self.assertIn("sg-interna", html)

    def test_numero_de_consultas_nao_muda(self):
        url = reverse("noticias:artigo", args=[SLUG])
        self.client.get(url, secure=True)
        with CaptureQueriesContext(connection) as com:
            self.client.get(url, secure=True)
        with mock.patch.object(artes_internas, "ARTES_INTERNAS", ()):
            with CaptureQueriesContext(connection) as sem:
                self.client.get(url, secure=True)
        self.assertEqual(len(com), len(sem))


FOLHAS = Path("/data/Shopify/Times/Stargate/editorial/STAR-149/textos")
ALPHA = "alphagenome-2-le-o-dna-celula-a-celula"
CORPO_ALPHA = (
    "<p>O modelo foi testado em dados de células reais.</p>"
    "<p>Na comparação, o modelo anterior ajustado ficou atrás do novo. "
    "{frase}</p><p>Fim da matéria.</p>"
)
FRASE_NO_AR = "Os dados vêm do teste, mas os números são da própria empresa."
FRASE_NOVA = (
    "O artigo técnico da empresa, ainda em pré-publicação, informa o total: "
    "6.346 associações entre variante e gene consideradas causais."
)


class AlphaGenomeTests(TestCase):
    def test_texto_no_ar_mostra_so_o_primeiro_desenho_e_fica_inteiro(self):
        corpo = CORPO_ALPHA.format(frase=FRASE_NO_AR)
        saida = inserir_artes(corpo, ALPHA)
        self.assertIn(f'data-interna="{ALPHA}-1"', saida)
        self.assertNotIn(f'data-interna="{ALPHA}-2"', saida)
        self.assertEqual(_texto(_sem_figuras(saida)), _texto(corpo))

    def test_frase_nova_mostra_os_dois_o_segundo_depois_do_paragrafo(self):
        corpo = CORPO_ALPHA.format(frase=FRASE_NOVA)
        saida = inserir_artes(corpo, ALPHA)
        self.assertIn(f'data-interna="{ALPHA}-1"', saida)
        pos = saida.index(f'data-interna="{ALPHA}-2"')
        self.assertGreater(pos, saida.index(FRASE_NOVA))
        self.assertLess(pos, saida.index("Fim da matéria."))
        self.assertEqual(_texto(_sem_figuras(saida)), _texto(corpo))


class OutrosDesenhosTests(TestCase):
    def test_desenhos_no_lugar_com_texto_no_ar_e_com_o_da_folha_nova(self):
        folhas = sorted(FOLHAS.glob("*.json")) if FOLHAS.is_dir() else []
        if not folhas:
            self.skipTest("folhas de texto indisponíveis")
        for folha in folhas:
            dados = json.loads(folha.read_text())
            slug = dados["slug"]
            esperados = {a.chave for a in ARTES_INTERNAS if a.slug == slug}
            for versao in ("antes", "depois"):
                corpo = dados["campos"]["corpo"][versao]
                with self.subTest(slug=slug, versao=versao):
                    saida = inserir_artes(corpo, slug)
                    achados = set(re.findall(r'data-interna="([^"]+)"', saida))
                    self.assertEqual(achados, esperados)
                    self.assertEqual(_texto(_sem_figuras(saida)), _texto(corpo))
