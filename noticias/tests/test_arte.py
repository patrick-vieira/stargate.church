"""Arte própria por slug (STAR-139): ordem das fontes de imagem e catálogo."""

from unittest import mock

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from noticias import arte
from noticias.arte import ArtePropria

from .util import criar_artigo, criar_tema

ALT = "Painéis solares ao amanhecer"
LEGENDA = "Ilustração gerada por IA"
EXTERNA = "https://imagens.exemplo.org/capa.jpg"


class CatalogoTests(TestCase):
    def test_todo_item_tem_arquivo_alt_e_origem(self):
        for item in arte.ARTES:
            with self.subTest(slug=item.slug):
                self.assertTrue((settings.BASE_DIR / "static" / item.caminho).is_file())
                self.assertTrue(item.alt.strip())
                self.assertTrue(item.origem.strip())


class OrdemDasImagensTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.tema = criar_tema("Energia")
        cls.artigo = criar_artigo("Sol *novo*", temas=[cls.tema], destaque=True)
        cls.item = ArtePropria(slug=cls.artigo.slug, alt=ALT, origem="teste")
        cls.arquivo = f"/static/img/noticias/{cls.artigo.slug}.webp"

    def setUp(self):
        patcher = mock.patch.object(arte, "ARTES", (self.item,))
        patcher.start()
        self.addCleanup(patcher.stop)

    def paginas(self):
        return {
            "manchete": self.client.get(reverse("noticias:home")).content.decode(),
            "cartao": self.client.get(
                reverse("noticias:tema", args=[self.tema.slug])
            ).content.decode(),
            "artigo": self.client.get(self.artigo.get_absolute_url()).content.decode(),
        }

    def test_arte_propria_vale_quando_nao_ha_imagem_url(self):
        for nome, html in self.paginas().items():
            with self.subTest(pagina=nome):
                self.assertIn(self.arquivo, html)
                self.assertIn(f'alt="{ALT}"', html)

    def test_imagem_url_vence_a_arte_propria(self):
        self.artigo.imagem_url = EXTERNA
        self.artigo.save()
        for nome, html in self.paginas().items():
            with self.subTest(pagina=nome):
                self.assertIn(EXTERNA, html)
                self.assertNotIn(self.arquivo, html)

    def test_slug_sem_arte_continua_com_a_ilustracao_do_tema(self):
        with mock.patch.object(arte, "ARTES", ()):
            for nome, html in self.paginas().items():
                with self.subTest(pagina=nome):
                    self.assertNotIn(self.arquivo, html)
                    self.assertIn("Ilustração abstrata do tema energia", html)

    def test_linha_de_ia_so_no_artigo_e_so_com_arte_propria(self):
        paginas = self.paginas()
        self.assertIn(LEGENDA, paginas["artigo"])
        self.assertNotIn(LEGENDA, paginas["manchete"])
        self.assertNotIn(LEGENDA, paginas["cartao"])
        with mock.patch.object(arte, "ARTES", ()):
            self.assertNotIn(LEGENDA, self.paginas()["artigo"])
        self.artigo.imagem_url = EXTERNA
        self.artigo.save()
        self.assertNotIn(LEGENDA, self.paginas()["artigo"])

    def test_compartilhamento_leva_url_absoluta(self):
        html = self.paginas()["artigo"]
        self.assertIn(
            f'<meta property="og:image" content="http://testserver{self.arquivo}">',
            html,
        )

    def test_regra_sem_consulta_nova(self):
        with self.assertNumQueries(0):
            self.assertTrue(arte.arte_do_artigo(self.artigo)["propria"])
