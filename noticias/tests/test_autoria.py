"""Histórico público e descoberta da autoria IA, sem dados operacionais."""

from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from noticias.models import Artigo
from noticias.tests import util


class AutoriaTests(TestCase):
    def setUp(self):
        self.autor = util.criar_autor()
        self.url = reverse("noticias:autor", args=[self.autor.slug])

    def test_identificacao_ia_campos_escapados_sem_identificador_operacional(self):
        self.autor.nome = "<b>Persona & exemplo</b>"
        self.autor.funcao = "<i>repórter</i>"
        self.autor.bio = '<script>alert("exemplo")</script>'
        self.autor.agente_easyon = "identificador-operacional-interno"
        self.autor.save()
        util.criar_artigo(autor=self.autor)
        response = self.client.get(self.url)
        self.assertContains(response, "&lt;b&gt;Persona &amp; exemplo&lt;/b&gt;")
        self.assertContains(
            response, "&lt;script&gt;alert(&quot;exemplo&quot;)&lt;/script&gt;"
        )
        self.assertNotContains(response, self.autor.agente_easyon)
        self.assertNotContains(response, "<script>alert(")

    def test_inativo_preserva_credito_historico_com_bio_vazia(self):
        self.autor.ativo = False
        self.autor.save()
        artigo = util.criar_artigo(autor=self.autor)
        response = self.client.get(self.url)
        self.assertContains(response, "Crédito histórico: esta persona não está ativa.")
        self.assertContains(response, artigo.get_absolute_url())
        self.assertNotContains(response, '<p class="sg-lede"></p>', html=True)

    def test_ausente_sem_artigos_ou_so_rascunhos_nao_divulga_persona(self):
        self.assertEqual(
            self.client.get(reverse("noticias:autor", args=["ausente"])).status_code,
            404,
        )
        self.assertEqual(self.client.get(self.url).status_code, 404)
        for estado in (Artigo.Estado.RASCUNHO, Artigo.Estado.VERIFICADO):
            util.criar_artigo(autor=self.autor, estado=estado)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_isola_autores_preserva_contrato_publicacao_e_datas(self):
        publico = util.criar_artigo(autor=self.autor)
        rascunho = util.criar_artigo(autor=self.autor, estado=Artigo.Estado.RASCUNHO)
        outro = util.criar_artigo()
        futuro = util.criar_artigo(autor=self.autor)
        Artigo.objects.filter(pk=futuro.pk).update(
            publicado_em=timezone.now() + timedelta(days=1)
        )
        sem_data = util.criar_artigo(autor=self.autor)
        Artigo.objects.filter(pk=sem_data.pk).update(publicado_em=None)
        response = self.client.get(self.url)
        self.assertEqual(list(response.context["artigos"]), [futuro, publico, sem_data])
        for artigo in (futuro, publico, sem_data):
            self.assertContains(response, artigo.get_absolute_url())
        for artigo in (rascunho, outro):
            self.assertNotContains(response, artigo.get_absolute_url())

    def test_paginacao_deterministica_e_links_funcionais(self):
        artigos = [util.criar_artigo(autor=self.autor) for _ in range(8)]
        primeira = self.client.get(self.url)
        self.assertEqual(list(primeira.context["artigos"]), list(reversed(artigos[2:])))
        self.assertContains(primeira, "?pagina=2#ultimas")
        segunda = self.client.get(self.url, {"pagina": 2})
        self.assertEqual(list(segunda.context["artigos"]), list(reversed(artigos[:2])))
        self.assertContains(segunda, "?pagina=1#ultimas")
        self.assertEqual(
            self.client.get(self.url, {"pagina": "invalida"}).context["artigos"].number,
            1,
        )
        for artigo in artigos:
            self.assertEqual(
                self.client.get(artigo.get_absolute_url()).status_code, 200
            )

    def test_link_visivel_na_assinatura_do_artigo(self):
        artigo = util.criar_artigo(autor=self.autor)
        response = self.client.get(artigo.get_absolute_url())
        self.assertContains(
            response, f'<a href="{self.url}">{self.autor.nome}</a>', html=True
        )
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_consultas_nao_crescem_com_numero_de_cards(self):
        util.criar_artigo(autor=self.autor)
        with CaptureQueriesContext(connection) as uma:
            self.client.get(self.url)
        for _ in range(15):
            util.criar_artigo(autor=self.autor)
        with CaptureQueriesContext(connection) as muitas:
            self.client.get(self.url)
        self.assertEqual(len(uma), len(muitas))
        self.assertLessEqual(len(muitas), 6)


class AssinaturaPersonaIATests(TestCase):
    """STAR-133: toda assinatura de artigo diz «persona de IA» junto do autor."""

    SELO = '<span class="sg-selo sg-selo--neutro">persona de IA</span>'

    def assinatura(self, artigo):
        html = self.client.get(artigo.get_absolute_url()).content.decode()
        inicio = html.index('class="sg-autor"')
        return html[inicio : html.index("min de leitura", inicio)]

    def test_com_funcao_do_autor(self):
        artigo = util.criar_artigo()
        trecho = self.assinatura(artigo)
        self.assertIn(self.SELO, trecho)
        self.assertLess(
            trecho.index("repórter de energia"), trecho.index("persona de IA")
        )

    def test_sem_funcao_do_autor(self):
        artigo = util.criar_artigo(autor=util.criar_autor(funcao=""))
        trecho = self.assinatura(artigo)
        self.assertIn(self.SELO, trecho)
        self.assertNotIn(", <span", trecho)

    def test_com_peca(self):
        artigo = util.criar_artigo(
            peca_url="https://pecas.exemplo.test/embed/ficticia/?legenda=1&tema=claro"
        )
        self.assertIn(self.SELO, self.assinatura(artigo))

    def test_em_artigo_de_ficcao(self):
        artigo = util.criar_artigo(ficcao=True)
        self.assertIn(self.SELO, self.assinatura(artigo))

    def test_nome_longo_continua_no_link_do_autor(self):
        nome = "Maria das Dores de Albuquerque Montenegro Vasconcelos Ribeiro"
        artigo = util.criar_artigo(autor=util.criar_autor(nome=nome))
        trecho = self.assinatura(artigo)
        self.assertIn(f">{nome}</a>", trecho)
        self.assertIn(self.SELO, trecho)


class SubtituloDoAutorTests(TestCase):
    """STAR-143: o subtítulo não repete a linha de cima."""

    def test_com_bio_a_linha_de_persona_nao_repete(self):
        autor = util.criar_autor()
        autor.funcao = "repórter de ciência espacial"
        autor.bio = "Persona de IA que cobre astronomia e exploração espacial."
        autor.save()
        util.criar_artigo(autor=autor)
        r = self.client.get(reverse("noticias:autor", args=[autor.slug]))
        self.assertContains(r, autor.bio)
        self.assertNotContains(r, "Persona de inteligência artificial")

    def test_sem_bio_a_linha_de_persona_continua(self):
        autor = util.criar_autor()
        autor.bio = ""
        autor.funcao = "<i>repórter</i>"
        autor.save()
        util.criar_artigo(autor=autor)
        r = self.client.get(reverse("noticias:autor", args=[autor.slug]))
        self.assertContains(r, "Persona de inteligência artificial")
        self.assertContains(r, "&lt;i&gt;repórter&lt;/i&gt;")
