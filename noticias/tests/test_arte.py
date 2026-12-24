"""Arte própria por slug (STAR-139): ordem das fontes de imagem e catálogo."""

import struct
from unittest import mock

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from core.models import Serie
from noticias import arte
from noticias.arte import ArtePropria

from .util import criar_artigo, criar_tema

ALT = "Painéis solares ao amanhecer"
LEGENDA = "Ilustração gerada por IA"
EXTERNA = "https://imagens.exemplo.org/capa.jpg"


def largura_webp(caminho):
    """Largura em px de um WebP (lê só o cabeçalho; o Pillow não é do site)."""
    with open(caminho, "rb") as arquivo:
        cabeca = arquivo.read(30)
    tipo = cabeca[12:16]
    if tipo == b"VP8 ":
        return struct.unpack("<H", cabeca[26:28])[0] & 0x3FFF
    if tipo == b"VP8L":
        return (struct.unpack("<I", cabeca[21:25])[0] & 0x3FFF) + 1
    if tipo == b"VP8X":
        return int.from_bytes(cabeca[24:27], "little") + 1
    raise AssertionError(f"WebP desconhecido: {caminho}")


class CatalogoTests(TestCase):
    def test_toda_capa_tem_as_duas_versoes_com_a_largura_certa(self):
        pasta = settings.BASE_DIR / "static"
        for item in arte.ARTES + arte.ARTES_SERIES:
            with self.subTest(slug=item.slug):
                self.assertEqual(largura_webp(pasta / item.caminho), arte.LARGURA_ARTE)
                self.assertEqual(
                    largura_webp(pasta / item.caminho_pequeno),
                    arte.LARGURA_ARTE_PEQUENA,
                )

    def test_todo_item_tem_arquivo_alt_e_origem(self):
        for item in arte.ARTES + arte.ARTES_SERIES:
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

    def test_arte_propria_oferece_as_duas_larguras_e_url_segue_a_grande(self):
        dado = arte.arte_do_artigo(self.artigo)
        pequena = self.arquivo.replace(".webp", "-800.webp")
        self.assertEqual(dado["url"], self.arquivo)
        self.assertEqual(dado["srcset"], f"{pequena} 800w, {self.arquivo} 1600w")
        for nome in ("manchete", "cartao", "artigo"):
            with self.subTest(pagina=nome):
                html = self.paginas()[nome]
                self.assertIn(f'srcset="{pequena} 800w, {self.arquivo} 1600w"', html)
                self.assertIn(f'src="{self.arquivo}"', html)
                self.assertRegex(html, r'srcset="[^"]*" sizes="[^"]+" alt=')

    def test_imagem_url_e_ilustracao_do_tema_saem_sem_srcset(self):
        self.artigo.imagem_url = EXTERNA
        self.artigo.save()
        self.assertEqual(arte.arte_do_artigo(self.artigo)["srcset"], "")
        for nome, html in self.paginas().items():
            with self.subTest(pagina=nome):
                self.assertNotIn("srcset=", html)
                self.assertNotRegex(html, r"<img[^>]* sizes=")
        with mock.patch.object(arte, "ARTES", ()):
            self.assertEqual(arte.arte_do_artigo(self.artigo)["srcset"], "")
            self.assertEqual(arte.arte_do_artigo(None)["srcset"], "")

    def test_regra_sem_consulta_nova(self):
        with self.assertNumQueries(0):
            self.assertTrue(arte.arte_do_artigo(self.artigo)["propria"])


class SizesCartaoTests(TestCase):
    """STAR-152: o `sizes` da capa acompanha a largura que o cartão pinta."""

    def laco(self, indice, total):
        return {"counter0": indice, "revcounter0": total - 1 - indice}

    def test_cartao_comum_usa_a_largura_pequena(self):
        from noticias.templatetags.arte import SIZES_CARTAO, sizes_cartao

        self.assertEqual(sizes_cartao(self.laco(0, 9)), SIZES_CARTAO)
        self.assertEqual(sizes_cartao(self.laco(7, 9)), SIZES_CARTAO)

    def test_ultimo_cartao_sozinho_ou_em_metade_da_linha_e_largo(self):
        from noticias.templatetags.arte import SIZES_CARTAO_LARGO, sizes_cartao

        self.assertEqual(sizes_cartao(self.laco(9, 10)), SIZES_CARTAO_LARGO)
        self.assertEqual(sizes_cartao(self.laco(10, 11)), SIZES_CARTAO_LARGO)
        self.assertEqual(sizes_cartao(self.laco(9, 11)), SIZES_CARTAO_LARGO)

    def test_destaque_e_fora_de_laco_ficam_no_comum(self):
        from noticias.templatetags.arte import SIZES_CARTAO, sizes_cartao

        self.assertEqual(sizes_cartao(self.laco(3, 4), destaque=True), SIZES_CARTAO)
        self.assertEqual(sizes_cartao(""), SIZES_CARTAO)

    def test_celular_nunca_pede_a_capa_de_1600(self):
        from noticias.templatetags.arte import SIZES_CARTAO, SIZES_CARTAO_LARGO

        for sizes in (SIZES_CARTAO, SIZES_CARTAO_LARGO):
            self.assertTrue(sizes.startswith("(max-width: 640px) 260px"))


class ArteDaSerieTests(TestCase):
    def test_arte_do_slug_vale_so_sem_capa_no_banco(self):
        serie = Serie(slug=arte.ARTES_SERIES[0].slug, capa="")
        self.assertIn(f"/series/{serie.slug}", arte.arte_da_serie(serie)["url"])
        self.assertTrue(arte.arte_da_serie(serie)["alt"])
        serie.capa = "img/outra.webp"
        self.assertEqual(arte.arte_da_serie(serie)["url"], "")

    def test_serie_sem_arte_no_catalogo_fica_como_estava(self):
        serie = Serie(slug="sem-arte", capa="")
        self.assertEqual(arte.arte_da_serie(serie)["url"], "")
