"""A abertura «o fio abre o dia» no alto da página inicial (STAR-184)."""

import re
from datetime import timedelta

from django.templatetags.static import static
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from core.models import Episodio, PostImersivo, Serie
from noticias.arte import ARTES, ARTES_SERIES, LEGENDA_ARTE_IA
from noticias.models import Artigo, Autor, Tema

CAPA = "https://example.org/capa.jpg"


class _Base(TestCase):
    def setUp(self):
        self.autor = Autor.objects.create(nome="Redação", slug="redacao")
        self.tema = Tema.objects.create(nome="IA", slug="ia")

    def noticia(self, slug, horas, **campos):
        """Notícia publicada há `horas` horas, com o tema de teste."""
        artigo = Artigo.objects.create(
            slug=slug,
            titulo=campos.pop("titulo", f"Título {slug}"),
            autor=self.autor,
            estado=Artigo.Estado.PUBLICADO,
            publicado_em=timezone.now() - timedelta(hours=horas),
            **campos,
        )
        artigo.temas.add(self.tema)
        return artigo

    def pagina(self):
        """HTML de `/` sem script nem CSS: o que vale mesmo sem JavaScript."""
        resposta = self.client.get(reverse("core:home"))
        self.assertEqual(resposta.status_code, 200)
        return re.sub(
            r"<(script|style)\b.*?</\1>", "", resposta.content.decode(), flags=re.S
        )

    def abertura(self):
        secao = re.search(r'<section class="bl-fio".*?</section>', self.pagina(), re.S)
        self.assertIsNotNone(secao, "a abertura não apareceu")
        return secao.group(0)


def _titulos(html):
    """(nível, endereço, título) na ordem em que aparecem na abertura."""
    principal = re.findall(r'<(h1)><a href="([^"]+)">([^<]+)</a></h1>', html)
    seguintes = re.findall(
        r'<li><a [^>]*href="([^"]+)"[^>]*>(?:(?!</li>).)*?<h2>([^<]+)</h2>', html, re.S
    )
    return principal + [("h2", url, titulo) for url, titulo in seguintes]


class QuantidadeTests(_Base):
    def test_manchete_primeiro_e_tres_seguintes_na_ordem_do_site(self):
        manchete = self.noticia("manchete", 10, destaque=True, imagem_url=CAPA)
        antiga = self.noticia("terceira", 3)
        nova = self.noticia("primeira", 1)
        meio = self.noticia("segunda", 2)
        sobra = self.noticia("sobra", 20)

        html = self.abertura()

        self.assertEqual(
            _titulos(html),
            [
                (nivel, a.get_absolute_url(), a.titulo)
                for nivel, a in (
                    ("h1", manchete),
                    ("h2", nova),
                    ("h2", meio),
                    ("h2", antiga),
                )
            ],
        )
        self.assertNotIn(sobra.get_absolute_url(), html)

    def test_uma_duas_e_tres_noticias_sem_item_vazio(self):
        for total in (1, 2, 3):
            with self.subTest(total=total):
                self.noticia(f"n{total}", total)
                html = self.abertura()
                self.assertEqual(len(_titulos(html)), total)
                self.assertEqual(html.count("<li>"), total - 1)
                # sem seguintes, nem a lista vazia aparece
                self.assertEqual(html.count("<ul"), int(total > 1))

    def test_sem_noticia_a_abertura_nao_aparece_e_a_pagina_abre(self):
        self.noticia("rascunho", 1)
        Artigo.objects.update(estado=Artigo.Estado.RASCUNHO)

        html = self.pagina()

        self.assertNotIn('class="bl-fio', html)
        self.assertIn('<h1 id="series-titulo">As séries do Stargate</h1>', html)


class TitulosDasSeriesTests(_Base):
    def test_sem_abertura_a_serie_e_nivel_2_e_com_ela_nivel_3(self):
        serie = Serie.objects.create(slug="nova", titulo="Série nova", publicado=True)
        post = PostImersivo.objects.create(slug="um", titulo="Um", publicado=True)
        Episodio.objects.create(
            serie=serie, numero=1, slug="um", post=post, publicado=True
        )
        titulo = serie.titulo

        self.assertIn(f"<h2>{titulo}</h2>", self.pagina())

        self.noticia("uma", 1)
        self.assertIn(f"<h3>{titulo}</h3>", self.pagina())


class CapaESeloTests(_Base):
    def test_sem_capa_propria_entra_a_ilustracao_do_tema(self):
        self.noticia("sem-capa", 1)
        self.noticia("sem-capa-tambem", 2)

        html = self.abertura()

        self.assertNotIn("<img", html)
        self.assertEqual(html.count('aria-label="Ilustração abstrata do tema ia"'), 2)

    def test_ficcao_entra_entre_as_tres_com_selo_e_demonstracao_nao(self):
        conto = self.noticia("conto", 1, ficcao=True, destaque=True, imagem_url=CAPA)
        exemplo = self.noticia("exemplo", 2, demonstracao=True)
        real = self.noticia("real", 3)

        html = self.abertura()

        self.assertEqual(
            [url for _, url, _ in _titulos(html)],
            [real.get_absolute_url(), conto.get_absolute_url()],
        )
        self.assertNotIn(exemplo.get_absolute_url(), html)
        self.assertEqual(
            re.findall(r'<span class="bl-fio-selo">([^<]+)</span>', html), ["FICÇÃO"]
        )


class ManchetesTests(_Base):
    def manchete(self):
        return _titulos(self.abertura())[0][1]

    def test_demonstracao_em_destaque_nao_abre_a_pagina(self):
        self.noticia("exemplo", 1, demonstracao=True, destaque=True, imagem_url=CAPA)
        real = self.noticia("real", 5, imagem_url=CAPA)

        self.assertEqual(self.manchete(), real.get_absolute_url())

    def test_real_com_arte_vence_a_mais_recente_e_o_destaque_sem_arte(self):
        self.noticia("sem-arte", 1, destaque=True)
        com_arte = self.noticia(ARTES[0].slug, 30)

        self.assertEqual(self.manchete(), com_arte.get_absolute_url())

    def test_entre_as_com_arte_vem_o_destaque_e_depois_a_data(self):
        self.noticia("nova", 1, imagem_url=CAPA)
        destaque = self.noticia("destacada", 9, destaque=True, imagem_url=CAPA)

        self.assertEqual(self.manchete(), destaque.get_absolute_url())

        destaque.destaque = False
        destaque.save()
        self.assertTrue(self.manchete().endswith("/nova/"))

    def test_sem_arte_vale_a_real_mais_recente_mesmo_sem_destaque(self):
        self.noticia("antiga", 9, destaque=True)
        nova = self.noticia("nova", 1)

        self.assertEqual(self.manchete(), nova.get_absolute_url())

    def test_so_demonstracao_nao_mostra_abertura(self):
        self.noticia("exemplo", 1, demonstracao=True, imagem_url=CAPA)

        self.assertNotIn('class="bl-fio', self.pagina())


class TituloDaAbaTests(_Base):
    def test_aba_leva_o_nome_do_stargate(self):
        self.assertIn(
            "<title>Stargate — Notícias de tecnologia, ciência e futuro, "
            "com otimismo e fontes</title>",
            self.pagina(),
        )

    def test_capa_sem_fio_abre_e_fica_na_borda_lateral_padrao(self):
        slug = next(arte.slug for arte in ARTES if arte.fio is None)
        self.noticia(slug, 1)
        self.noticia("sem-capa", 2)

        html = self.abertura()

        self.assertIn("<img", html)
        # sem estes atributos, o script usa os pontos padrão das bordas
        for atributo in ("data-entra", "data-sai", "data-espessura"):
            self.assertNotIn(atributo, html)

    def test_capa_com_fio_leva_os_pontos(self):
        arte = next(arte for arte in ARTES if arte.fio)
        self.noticia(arte.slug, 1)

        html = self.abertura()

        self.assertIn(f'data-entra="{arte.fio.entra}"', html)
        self.assertIn(f'data-sai="{arte.fio.sai}"', html)


class PaginaInteiraTests(_Base):
    fixtures = [
        "imersivo_hub",
        "maquina_fria",
        "guerra_maquinas",
        "ser_humano",
        "escolhas",
        "leis_robos_livros",
        "quase_presente",
        "placar_post",
        "ia_afetiva",
        "serie_ia_na_ficcao",
    ]

    def test_series_percurso_e_museu_continuam_abaixo_da_abertura(self):
        self.noticia("uma", 1)

        html = self.pagina()

        inicio = html.index('<section class="bl-fio"')
        for trecho in (
            'id="series"',
            '<ol class="percurso-portal"',
            f'href="{reverse("core:museu")}"',
        ):
            self.assertGreater(html.index(trecho), inicio, trecho)
        self.assertEqual(html.count("<h1"), 1)

    def test_faixa_de_aparencia_mora_no_rodape(self):
        html = self.pagina()

        rodape = re.search(r'<footer class="sg-rodape">.*?</footer>', html, re.S)
        self.assertIn('class="sg-estilos', rodape.group(0))
        self.assertEqual(html.count('class="sg-estilos '), 1)

    def test_serie_de_ficcao_mostra_arte_alt_e_legenda_de_ia(self):
        arte = next(a for a in ARTES_SERIES if a.slug == "ia-na-ficcao")

        serie = next(
            a
            for a in re.findall(r"<article\b.*?</article>", self.pagina(), re.S)
            if "A IA na ficção" in a
        )

        self.assertIn(f'src="{static(arte.caminho)}"', serie)
        self.assertIn(f'alt="{escape(arte.alt)}"', serie)
        self.assertIn(LEGENDA_ARTE_IA, serie)

    def test_botao_parar_e_links_nao_dependem_de_script(self):
        artigo = self.noticia("uma", 1)
        outra = self.noticia("outra", 2)

        html = self.abertura()

        self.assertRegex(
            html, r'<button class="bl-fio-parar"[^>]*>Parar movimento</button>'
        )
        for a in (artigo, outra):
            self.assertIn(f'href="{a.get_absolute_url()}"', html)
            self.assertIn(a.titulo, html)

    def test_botao_parar_vem_depois_de_todas_as_historias(self):
        self.noticia("uma", 1)
        self.noticia("outra", 2)

        html = self.abertura()

        self.assertGreater(html.index('class="bl-fio-parar"'), html.rindex("<a "))

    def _botoes_das_series(self):
        acoes = re.search(r'<p class="pg-cab__acoes">.*?</p>', self.pagina(), re.S)
        return re.findall(r'href="([^"]+)">([^<]+)</a>', acoes.group(0))

    def test_os_dois_botoes_levam_as_series(self):
        hub = Serie.objects.get(slug="ia-na-ficcao")

        self.assertEqual(
            self._botoes_das_series(),
            [
                ("#series", "Ver as séries →"),
                (hub.get_absolute_url(), f"Entrar em “{hub.titulo}” →"),
            ],
        )
        self.assertIn('id="series" aria-labelledby="series-titulo"', self.pagina())

    def test_sem_serie_com_pagina_publicada_fica_so_o_primeiro_botao(self):
        Serie.objects.update(hub=None)

        self.assertEqual(self._botoes_das_series(), [("#series", "Ver as séries →")])
