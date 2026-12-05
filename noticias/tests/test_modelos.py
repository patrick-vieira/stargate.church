import datetime
import importlib

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from noticias.models import Artigo, Autor, Fonte, Tema


class ArtigoTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.autor = Autor.objects.create(nome="Ana IA", slug="ana-ia")
        cls.fonte = Fonte.objects.create(
            nome="Agência", url="https://exemplo.org/a", confiavel=True
        )

    def novo_artigo(self, slug="um-artigo", **kwargs):
        return Artigo.objects.create(
            titulo="Um artigo", slug=slug, autor=self.autor, **kwargs
        )


class TransicoesTests(ArtigoTestBase):
    def test_estado_inicial_e_rascunho(self):
        artigo = self.novo_artigo()
        self.assertEqual(artigo.estado, Artigo.Estado.RASCUNHO)
        self.assertIsNone(artigo.publicado_em)

    def test_verificar_e_publicar(self):
        artigo = self.novo_artigo()
        artigo.fontes.add(self.fonte)
        artigo.verificar()
        artigo.refresh_from_db()
        self.assertEqual(artigo.estado, Artigo.Estado.VERIFICADO)
        artigo.publicar()
        artigo.refresh_from_db()
        self.assertEqual(artigo.estado, Artigo.Estado.PUBLICADO)
        self.assertIsNotNone(artigo.publicado_em)

    def test_verificar_registra_utilizador_e_data(self):
        utilizador = get_user_model().objects.create_user(username="editor")
        artigo = self.novo_artigo()
        antes = timezone.now()
        artigo.verificar(utilizador)
        artigo.refresh_from_db()
        self.assertEqual(artigo.verificado_por, utilizador)
        self.assertGreaterEqual(artigo.verificado_em, antes)
        self.assertLessEqual(artigo.verificado_em, timezone.now())

    def test_publicar_exige_uma_fonte_confiavel(self):
        artigo = self.novo_artigo()
        fonte = Fonte.objects.create(nome="Pendente", url="https://exemplo.org/b")
        artigo.fontes.add(fonte)
        artigo.verificar()
        with self.assertRaisesMessage(
            ValidationError, "Publicar exige ao menos uma fonte confiável."
        ):
            artigo.publicar()
        artigo.refresh_from_db()
        self.assertEqual(artigo.estado, Artigo.Estado.VERIFICADO)
        self.assertIsNone(artigo.publicado_em)
        artigo.fontes.add(self.fonte)
        artigo.publicar()
        artigo.refresh_from_db()
        self.assertEqual(artigo.estado, Artigo.Estado.PUBLICADO)

    def test_ficcao_e_demonstracao_aceitam_fonte_nao_confiavel(self):
        fonte = Fonte.objects.create(nome="Pendente", url="https://exemplo.org/b")
        for campo in ("ficcao", "demonstracao"):
            with self.subTest(campo=campo):
                artigo = self.novo_artigo(slug=campo, **{campo: True})
                artigo.verificar()
                with self.assertRaisesMessage(
                    ValidationError, "Publicar exige ao menos uma fonte."
                ):
                    artigo.publicar()
                artigo.fontes.add(fonte)
                artigo.publicar()
                artigo.refresh_from_db()
                self.assertEqual(artigo.estado, Artigo.Estado.PUBLICADO)

    def test_publicar_rascunho_falha(self):
        artigo = self.novo_artigo()
        artigo.fontes.add(self.fonte)
        with self.assertRaises(ValidationError):
            artigo.publicar()
        artigo.refresh_from_db()
        self.assertEqual(artigo.estado, Artigo.Estado.RASCUNHO)

    def test_verificar_duas_vezes_falha(self):
        artigo = self.novo_artigo()
        artigo.verificar()
        with self.assertRaises(ValidationError):
            artigo.verificar()

    def test_verificar_publicado_falha(self):
        artigo = self.novo_artigo()
        artigo.fontes.add(self.fonte)
        artigo.verificar()
        artigo.publicar()
        with self.assertRaises(ValidationError):
            artigo.verificar()
        with self.assertRaises(ValidationError):
            artigo.publicar()

    def test_publicar_sem_fonte_falha(self):
        artigo = self.novo_artigo()
        artigo.verificar()
        with self.assertRaises(ValidationError):
            artigo.publicar()
        artigo.refresh_from_db()
        self.assertEqual(artigo.estado, Artigo.Estado.VERIFICADO)
        self.assertIsNone(artigo.publicado_em)


class UnicidadeTests(ArtigoTestBase):
    def test_slug_unico_artigo(self):
        self.novo_artigo(slug="repetido")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.novo_artigo(slug="repetido")

    def test_slug_unico_tema(self):
        Tema.objects.create(nome="Fé", slug="fe")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Tema.objects.create(nome="Fé 2", slug="fe")

    def test_url_unica_fonte(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Fonte.objects.create(nome="Outra", url=self.fonte.url)


class StrTests(ArtigoTestBase):
    def test_str(self):
        from django.contrib.auth import get_user_model

        from noticias.models import Comentario

        self.assertEqual(str(self.autor), "Ana IA")
        self.assertEqual(str(self.fonte), "Agência")
        self.assertEqual(str(Tema(nome="Fé", slug="fe")), "Fé")

        artigo = self.novo_artigo()
        self.assertEqual(str(artigo), "Um artigo")

        user = get_user_model().objects.create(username="a")
        c = Comentario.objects.create(
            artigo=artigo, autor=user, nome="Maria", texto="bom"
        )
        self.assertEqual(str(c), f"Maria em {artigo.pk} (pendente)")


class SeloVerificadoTests(ArtigoTestBase):
    """Regra única: ≥ 1 fonte e todas datadas e confiáveis; ficção nunca."""

    def nova_fonte(self, n, confiavel=True, data=datetime.date(2026, 11, 3)):
        return Fonte.objects.create(
            nome=f"F{n}",
            url=f"https://exemplo.org/f{n}",
            confiavel=confiavel,
            data=data,
        )

    def test_sem_fontes_sem_selo(self):
        artigo = self.novo_artigo()
        self.assertFalse(artigo.selo_verificado)
        self.assertEqual(artigo.pendencias_verificado(), ["Não tem fontes."])

    def test_todas_datadas_e_confiaveis(self):
        artigo = self.novo_artigo()
        artigo.fontes.add(self.nova_fonte(1), self.nova_fonte(2))
        self.assertTrue(artigo.selo_verificado)
        self.assertEqual(artigo.pendencias_verificado(), [])

    def test_uma_sem_data_tira_o_selo(self):
        artigo = self.novo_artigo()
        artigo.fontes.add(self.nova_fonte(1), self.nova_fonte(2, data=None))
        self.assertFalse(artigo.selo_verificado)
        self.assertEqual(artigo.pendencias_verificado(), ["Fontes sem data: F2."])

    def test_uma_nao_confiavel_tira_o_selo(self):
        artigo = self.novo_artigo()
        artigo.fontes.add(self.nova_fonte(1), self.nova_fonte(2, confiavel=False))
        self.assertFalse(artigo.selo_verificado)
        self.assertEqual(artigo.pendencias_verificado(), ["Fontes não confiáveis: F2."])

    def test_ficcao_nunca(self):
        artigo = self.novo_artigo(ficcao=True)
        artigo.fontes.add(self.nova_fonte(1))
        self.assertFalse(artigo.selo_verificado)

    def test_publicar_nao_exige_o_selo(self):
        artigo = self.novo_artigo()
        artigo.fontes.add(self.nova_fonte(1, data=None))
        artigo.verificar()
        artigo.publicar()
        self.assertEqual(artigo.estado, Artigo.Estado.PUBLICADO)
        self.assertFalse(artigo.selo_verificado)


class DataNoNomeTests(TestCase):
    """Migração 0008: a data só sai do nome quando o sufixo é exato."""

    def setUp(self):
        modulo = importlib.import_module("noticias.migrations.0008_fonte_data_do_nome")
        self.data_no_nome = modulo.data_no_nome

    def test_sufixo_do_site(self):
        self.assertEqual(
            self.data_no_nome("CERN, «LHCb finds evidence» (3 nov. 2026)"),
            ("CERN, «LHCb finds evidence»", datetime.date(2026, 11, 3)),
        )
        self.assertEqual(
            self.data_no_nome("NASA Science, blogue (1 dez. 2026)")[1],
            datetime.date(2026, 12, 1),
        )

    def test_sem_sufixo_ou_invalido_fica_sem_data(self):
        for nome in (
            "Observatório de Saúde Global, 2026",
            "Relatório Terra Viva 2026",
            "Fonte (31 fev. 2026)",
            "Fonte (3 xyz. 2026)",
            "Fonte (3 nov. 2026) e mais",
        ):
            with self.subTest(nome=nome):
                self.assertEqual(self.data_no_nome(nome), (nome, None))
