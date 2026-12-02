"""STAR-73: formato do conteúdo real das seis salas do museu."""

import copy
import json
import unittest
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

from core.management.commands.importar_grafo import (
    SERIES_COM_AUDIO,
    serie_do_grafo,
)
from core.models import GrafoMuseu, Serie
from core.servicos.museu import (
    SALAS_MUSEU,
    TIPOS_BLOCO,
    slug_base,
    validar_conteudo_real,
    validar_para_importar,
)

PASTA_GRAFOS = Path(__file__).resolve().parents[1] / "dados" / "grafos"
FONTE = {
    "titulo": "Fonte fictícia de teste",
    "url": "https://exemplo.invalid/estudo",
    "data": "2024-01-15",
    "verificada": "2026-11-10",
}


def grafo_real():
    """Grafo mínimo no formato exigido (textos de teste, não editoriais)."""
    return {
        "serie": "planeta-b",
        "tom": "misto",
        "blocos": [
            {
                "id": 1,
                "numero": 1,
                "tipo": "texto",
                "polo": "neutro",
                "profundidade": 0,
                "titulo": "Bloco de teste",
                "texto": "Texto de teste.",
                "fontes": [dict(FONTE)],
                "escolhas": [
                    {"tipo": "seguir", "rotulo": "Continuar", "destino": 2},
                    {"tipo": "aprofundar", "rotulo": "Aprofundar", "destino": 2},
                ],
            },
            {
                "id": 2,
                "numero": 2,
                "tipo": "texto que se expande",
                "polo": "neutro",
                "profundidade": 1,
                "titulo": "Outro bloco de teste",
                "texto": "Mais texto de teste.",
                "fontes": [],
                "escolhas": [{"tipo": "subir", "rotulo": "Voltar", "destino": 1}],
            },
        ],
    }


class ValidadorConteudoRealTests(SimpleTestCase):
    def assertInvalido(self, dados):
        with self.assertRaises(ValidationError):
            validar_conteudo_real(dados)

    def test_grafo_minimo_valido(self):
        self.assertEqual(validar_conteudo_real(grafo_real())["serie"], "planeta-b")

    def test_tipos_de_bloco_aceites(self):
        self.assertEqual(
            TIPOS_BLOCO,
            (
                "texto",
                "video",
                "personagem",
                "texto que se expande",
                "camadas",
                "dialogo",
            ),
        )
        dados = grafo_real()
        dados["blocos"][0]["tipo"] = "podcast"
        self.assertInvalido(dados)

    def test_chaves_de_topo_obrigatorias(self):
        for chave in ("serie", "tom", "blocos"):
            with self.subTest(chave=chave):
                dados = grafo_real()
                del dados[chave]
                self.assertInvalido(dados)
        dados = grafo_real()
        dados["tom"] = "  "
        self.assertInvalido(dados)

    def test_campos_de_bloco_obrigatorios(self):
        for campo in (
            "id",
            "numero",
            "tipo",
            "polo",
            "profundidade",
            "titulo",
            "texto",
            "fontes",
            "escolhas",
        ):
            with self.subTest(campo=campo):
                dados = grafo_real()
                del dados["blocos"][0][campo]
                self.assertInvalido(dados)

    def test_fontes_exigem_url_http_e_data(self):
        casos = {
            "sem url": {k: v for k, v in FONTE.items() if k != "url"},
            "ftp": dict(FONTE, url="ftp://exemplo.invalid/x"),
            "sem dominio": dict(FONTE, url="https:///x"),
            "sem data": {k: v for k, v in FONTE.items() if k != "data"},
            "data livre": dict(FONTE, data="janeiro de 2024"),
            "data impossivel": dict(FONTE, data="2024-02-30"),
            "verificada estranha": dict(FONTE, verificada="ontem"),
            "sem titulo": dict(FONTE, titulo=" "),
        }
        for nome, fonte in casos.items():
            with self.subTest(caso=nome):
                dados = grafo_real()
                dados["blocos"][0]["fontes"] = [fonte]
                self.assertInvalido(dados)
        dados = grafo_real()
        dados["blocos"][0]["fontes"] = [dict(FONTE, verificada=True)]
        validar_conteudo_real(dados)

    def test_sala_sem_nenhuma_fonte_e_invalida(self):
        dados = grafo_real()
        dados["blocos"][0]["fontes"] = []
        self.assertInvalido(dados)

    def test_escolhas_apontam_para_ids_existentes(self):
        dados = grafo_real()
        dados["blocos"][1]["escolhas"][0]["destino"] = 99
        self.assertInvalido(dados)

    def test_nenhum_texto_contem_mock(self):
        caminhos = [
            ("titulo",),
            ("texto",),
            ("escolhas", 0, "rotulo"),
            ("fontes", 0, "titulo"),
        ]
        for caminho in caminhos:
            with self.subTest(caminho=caminho):
                dados = grafo_real()
                alvo = dados["blocos"][0]
                for passo in caminho[:-1]:
                    alvo = alvo[passo]
                alvo[caminho[-1]] = "[MOCK] " + alvo[caminho[-1]]
                self.assertInvalido(dados)
        dados = grafo_real()
        dados["tom"] = "MOCK"
        self.assertInvalido(dados)

    def test_slug_com_prefixo_mock_e_rascunho(self):
        dados = grafo_real()
        dados["serie"] = "mock-planeta-b"
        self.assertInvalido(dados)
        self.assertEqual(slug_base("mock-planeta-b"), "planeta-b")
        self.assertEqual(slug_base("planeta-b"), "planeta-b")

    def test_importacao_so_exige_conteudo_real_nas_seis_salas(self):
        rascunho = copy.deepcopy(grafo_real())
        rascunho["serie"] = "mock-planeta-b"
        rascunho["blocos"][0]["titulo"] = "[MOCK] Rascunho"
        validar_para_importar(rascunho)
        real_com_mock = copy.deepcopy(rascunho)
        real_com_mock["serie"] = "planeta-b"
        with self.assertRaises(ValidationError):
            validar_para_importar(real_com_mock)

    def test_audio_aceita_slugs_com_e_sem_prefixo(self):
        for slug in SALAS_MUSEU:
            self.assertIn(slug_base(slug), SERIES_COM_AUDIO)
            self.assertIn(slug_base("mock-" + slug), SERIES_COM_AUDIO)


class SeisSalasReaisTests(SimpleTestCase):
    @unittest.expectedFailure  # STAR-73: retirar quando chegarem as salas da Konan.
    def test_seis_salas_no_formato_real_e_sem_mock(self):
        ficheiros = sorted(PASTA_GRAFOS.glob("*.grafo.json"))
        self.assertEqual(len(ficheiros), 6)
        slugs = set()
        for ficheiro in ficheiros:
            dados = json.loads(ficheiro.read_text(encoding="utf-8"))
            validar_conteudo_real(dados)
            self.assertEqual(f"{dados['serie']}.grafo.json", ficheiro.name)
            slugs.add(dados["serie"])
        self.assertEqual(slugs, SALAS_MUSEU)


class MigracaoSlugTests(TestCase):
    def test_serie_mock_e_renomeada_no_lugar(self):
        antiga = Serie.objects.create(
            slug="mock-planeta-b", titulo="[MOCK] Antigo", publicado=True, ordem=4
        )
        GrafoMuseu.objects.create(serie=antiga, dados={"blocos": []})
        serie = serie_do_grafo(grafo_real())
        self.assertEqual(serie.pk, antiga.pk)
        serie.refresh_from_db()
        self.assertEqual(serie.slug, "planeta-b")
        self.assertEqual(serie.titulo, "Bloco de teste")
        self.assertTrue(serie.publicado)
        self.assertEqual(serie.ordem, 4)
        self.assertFalse(Serie.objects.filter(slug="mock-planeta-b").exists())
        self.assertEqual(GrafoMuseu.objects.get().serie_id, antiga.pk)

    def test_titulo_real_existente_e_preservado(self):
        Serie.objects.create(slug="planeta-b", titulo="Planeta B")
        self.assertEqual(serie_do_grafo(grafo_real()).titulo, "Planeta B")

    def test_serie_nova_quando_nao_ha_rascunho(self):
        serie = serie_do_grafo(grafo_real())
        self.assertEqual(serie.slug, "planeta-b")
        self.assertFalse(serie.publicado)
