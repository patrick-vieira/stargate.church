"""Registro de revisões: a linha «revisado em» do selo e o sigilo do motivo."""

import datetime

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from noticias.models import Revisao

from .util import criar_artigo

MOTIVO = "SEGREDO-INTERNO-DO-MOTIVO"
FRASE = "Frase-para-o-leitor-ainda-oculta"


class LinhaDoSeloTests(TestCase):
    def pagina(self, artigo):
        return self.client.get(reverse("noticias:artigo", args=[artigo.slug]))

    def revisar(self, artigo, *datas, **extra):
        for data in datas:
            Revisao.objects.create(artigo=artigo, data=data, **extra)

    def test_com_selo_e_revisao_mostra_as_duas_datas(self):
        artigo = criar_artigo(fontes=1)
        self.revisar(artigo, datetime.date(2026, 12, 23))
        self.assertContains(self.pagina(artigo), "Verificado em ")
        self.assertContains(self.pagina(artigo), ", revisado em ")
        self.assertContains(
            self.pagina(artigo),
            '<time datetime="2026-12-23">23 de dezembro de 2026</time>',
        )

    def test_usa_a_revisao_mais_recente(self):
        artigo = criar_artigo(fontes=1)
        self.revisar(artigo, datetime.date(2026, 12, 20), datetime.date(2026, 12, 23))
        corpo = self.pagina(artigo).content.decode()
        self.assertIn("23 de dezembro de 2026", corpo)
        self.assertNotIn("20 de dezembro de 2026", corpo)

    def test_com_selo_sem_revisao_fica_como_estava(self):
        artigo = criar_artigo(fontes=1)
        resposta = self.pagina(artigo)
        self.assertContains(resposta, "Verificado em ")
        self.assertNotContains(resposta, "evisado em")

    def test_sem_selo_e_com_revisao_so_diz_revisado(self):
        artigo = criar_artigo(fontes=0)
        self.revisar(artigo, datetime.date(2026, 12, 23))
        resposta = self.pagina(artigo)
        self.assertContains(resposta, "Revisado em ")
        self.assertContains(resposta, "23 de dezembro de 2026")
        self.assertNotContains(resposta, "Verificado em")
        self.assertNotContains(resposta, "Verificado ·")

    def test_ficcao_nao_mostra_nada(self):
        artigo = criar_artigo(fontes=0, ficcao=True)
        self.revisar(artigo, datetime.date(2026, 12, 23))
        resposta = self.pagina(artigo)
        self.assertNotContains(resposta, "evisado em")
        self.assertNotContains(resposta, "23 de dezembro")

    def test_motivo_e_frase_nao_saem_em_html_rss_nem_mapa(self):
        artigo = criar_artigo(fontes=1)
        self.revisar(artigo, datetime.date(2026, 12, 23), motivo=MOTIVO, frase=FRASE)
        for url in (
            reverse("noticias:artigo", args=[artigo.slug]),
            reverse("noticias:rss"),
            reverse("sitemap"),
        ):
            with self.subTest(url=url):
                corpo = self.client.get(url).content.decode()
                self.assertNotIn(MOTIVO, corpo)
                self.assertNotIn(FRASE, corpo)

    def test_pagina_consulta_as_revisoes_uma_vez(self):
        artigo = criar_artigo(fontes=1)
        self.revisar(artigo, datetime.date(2026, 12, 23))
        with CaptureQueriesContext(connection) as ctx:
            self.pagina(artigo)
        revisoes = [q for q in ctx.captured_queries if "noticias_revisao" in q["sql"]]
        self.assertEqual(len(revisoes), 1)


class MigracaoTests(TransactionTestCase):
    def test_para_a_frente_e_para_tras(self):
        executor = MigrationExecutor(connection)
        antes = [("noticias", "0011_artigo_peca")]
        depois = [("noticias", "0012_revisao")]
        tabelas = lambda: connection.introspection.table_names()  # noqa: E731
        executor.migrate(antes)
        self.assertNotIn("noticias_revisao", tabelas())
        executor = MigrationExecutor(connection)
        executor.migrate(depois)
        self.assertIn("noticias_revisao", tabelas())
        executor = MigrationExecutor(connection)
        executor.migrate(antes)
        self.assertNotIn("noticias_revisao", tabelas())
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
