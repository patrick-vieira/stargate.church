"""RSS público: contrato XML observado pelo leitor/agregador."""

from datetime import timedelta
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from noticias.models import Artigo
from noticias.tests import util


class NoticiasFeedTests(TestCase):
    def feed(self, **kwargs):
        resposta = self.client.get(reverse("noticias:rss"), **kwargs)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(
            resposta.headers["Content-Type"], "application/rss+xml; charset=utf-8"
        )
        root = ElementTree.fromstring(resposta.content)
        self.assertEqual(root.tag, "rss")
        self.assertEqual(root.attrib["version"], "2.0")
        return root.find("channel")

    def test_vazio_e_metadados_publicos(self):
        channel = self.feed()
        self.assertEqual(channel.findtext("title"), "Notícias — Stargate")
        self.assertEqual(channel.findtext("link"), "http://testserver/noticias/")
        self.assertEqual(channel.findall("item"), [])

    def test_publicacao_atual_limite_e_ordem_estavel(self):
        artigos = [util.criar_artigo_publico() for _ in range(22)]
        for estado in (Artigo.Estado.RASCUNHO, Artigo.Estado.VERIFICADO):
            util.criar_artigo_publico(estado=estado)
        futuro = util.criar_artigo_publico()
        Artigo.objects.filter(pk=futuro.pk).update(
            publicado_em=timezone.now() + timedelta(days=1)
        )
        sem_data = util.criar_artigo_publico()
        Artigo.objects.filter(pk=sem_data.pk).update(publicado_em=None)
        items = self.feed().findall("item")
        self.assertEqual(len(items), 20)
        self.assertEqual(
            [item.findtext("title") for item in items],
            [artigo.titulo for artigo in reversed(artigos[2:])],
        )

    def test_data_mais_recente_precede_pk_maior(self):
        recente = util.criar_artigo_publico(dias_atras=1)
        antigo = util.criar_artigo_publico(dias_atras=3)
        self.assertGreater(antigo.pk, recente.pk)
        self.assertEqual(
            [item.findtext("title") for item in self.feed().findall("item")],
            [recente.titulo, antigo.titulo],
        )

    @override_settings(ALLOWED_HOSTS=["rss.exemplo.test"])
    def test_xml_texto_sem_html_canonical_host_e_datas_tz(self):
        artigo = util.criar_artigo_publico(titulo="*Luz* & <b>ciência</b> <avanço>")
        artigo.resumo = '<p>Um &amp; dois &lt;b&gt;três&lt;/b&gt; "quatro".</p>'
        artigo.corpo = "<p>CORPO COMPLETO NÃO DEVE SAIR</p>"
        artigo.autor.agente_easyon = "identificador-operacional-privado"
        artigo.autor.save()
        artigo.save()
        channel = self.feed(HTTP_HOST="rss.exemplo.test", secure=True)
        item = channel.find("item")
        self.assertEqual(item.findtext("title"), "Luz & ciência")
        self.assertEqual(item.findtext("description"), 'Um & dois três "quatro".')
        canonical = "https://rss.exemplo.test" + artigo.get_absolute_url()
        self.assertEqual(item.findtext("link"), canonical)
        self.assertEqual(item.findtext("guid"), canonical)
        data = parsedate_to_datetime(item.findtext("pubDate"))
        self.assertIsNotNone(data.utcoffset())
        self.assertEqual(data, artigo.publicado_em)
        xml = ElementTree.tostring(channel, encoding="unicode")
        self.assertNotIn("CORPO COMPLETO", xml)
        self.assertNotIn("identificador-operacional", xml)
        self.assertIsNone(item.find("author"))
        self.assertIsNone(item.find("description/b"))

    def test_consultas_estaveis_ao_crescer_catalogo(self):
        util.criar_artigo_publico()
        with CaptureQueriesContext(connection) as uma:
            self.feed()
        for _ in range(24):
            util.criar_artigo_publico()
        with CaptureQueriesContext(connection) as muitas:
            self.feed()
        self.assertEqual(len(uma), len(muitas))
        self.assertLessEqual(len(muitas), 2)

    def test_descoberta_visivel_e_alternate_na_pagina(self):
        resposta = self.client.get(reverse("noticias:home"))
        self.assertContains(
            resposta,
            '<link rel="alternate" type="application/rss+xml" '
            'title="Notícias do Stargate em RSS" href="/noticias/feed/rss/">',
            html=True,
        )
        self.assertContains(
            resposta, '<a href="/noticias/feed/rss/">Acompanhar por RSS</a>', html=True
        )
