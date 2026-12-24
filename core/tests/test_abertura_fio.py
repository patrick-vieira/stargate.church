"""A abertura «o fio abre o dia» no alto da página inicial (STAR-184)."""

import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from noticias.arte import ARTES
from noticias.models import Artigo, Autor, Tema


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
        manchete = self.noticia("manchete", 10, destaque=True)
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
        self.assertIn("<h1>As séries do Stargate</h1>", html)


class CapaESeloTests(_Base):
    def test_sem_capa_propria_entra_a_ilustracao_do_tema(self):
        self.noticia("sem-capa", 1)
        self.noticia("sem-capa-tambem", 2)

        html = self.abertura()

        self.assertNotIn("<img", html)
        self.assertEqual(html.count('aria-label="Ilustração abstrata do tema ia"'), 2)

    def test_selo_de_ficcao_e_de_demonstracao(self):
        self.noticia("conto", 1, ficcao=True)
        self.noticia("exemplo", 2, demonstracao=True)
        self.noticia("real", 3)

        html = self.abertura()

        self.assertEqual(
            re.findall(r'<span class="bl-fio-selo">([^<]+)</span>', html),
            ["FICÇÃO", "DEMONSTRAÇÃO"],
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
