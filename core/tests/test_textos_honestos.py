"""STAR-143: newsletter que ainda não envia e série com oito episódios."""

import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Serie
from noticias.tests import util

PROMESSAS = (
    "toda manhã",
    "cinco minutos de leitura",
    "três histórias",
    "antes do café",
    "quero receber",
)

FIXTURES = [
    "imersivo_hub_decadas",
    "maquina_fria",
    "guerra_maquinas",
    "ser_humano",
    "ia_afetiva",
    "escolhas",
    "quase_presente",
    "leis_robos_livros",
    "placar_post",
    "serie_ia_na_ficcao",
]


def _visivel(html: str) -> str:
    """Só o texto que o leitor vê (sem script, estilo e marcas)."""
    html = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


class NewsletterSemPromessaTests(TestCase):
    fixtures = FIXTURES

    def _urls(self):
        autor = util.criar_autor()
        artigo = util.criar_artigo(autor=autor)
        return [
            reverse("core:home"),
            reverse("noticias:home"),
            reverse("noticias:sobre"),
            reverse("noticias:privacidade"),
            reverse("noticias:como_verificamos"),
            reverse("noticias:autor", args=[autor.slug]),
            artigo.get_absolute_url(),
            reverse("newsletter:inscrever"),
            reverse("newsletter:obrigado"),
        ]

    def test_nenhuma_pagina_publica_promete_envio(self):
        for url in self._urls():
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 200)
                texto = _visivel(r.content.decode()).lower()
                for frase in PROMESSAS:
                    self.assertNotIn(frase, texto)

    def test_formulario_diz_antes_de_enviar_que_ainda_nao_ha_envio(self):
        r = self.client.get(reverse("noticias:home"))
        texto = _visivel(r.content.decode())
        self.assertIn("A primeira edição está a caminho.", texto)
        self.assertIn("Quer saber quando sair a primeira edição?", texto)
        self.assertIn("Ainda não enviamos e-mails", texto)

    def test_resposta_diz_depois_de_enviar_que_ainda_nao_ha_envio(self):
        r = self.client.post(
            reverse("newsletter:inscrever"),
            {"email": "leitor@exemplo.com", "consentimento": "on"},
            follow=True,
        )
        texto = _visivel(r.content.decode())
        self.assertIn("A newsletter ainda não começou", texto)
        self.assertIn("nem de confirmação", texto)

    def test_painel_do_leitor_nao_promete_envio(self):
        user = get_user_model().objects.create_user(
            "leitor", "l@exemplo.com", "x-12345678"
        )
        self.client.force_login(user)
        r = self.client.get(reverse("leitores:conta"))
        texto = _visivel(r.content.decode())
        self.assertIn("A newsletter ainda não começou", texto)
        for frase in PROMESSAS:
            self.assertNotIn(frase, texto.lower())


class ContagemDosEpisodiosTests(TestCase):
    fixtures = FIXTURES
    SLUGS = [
        "a-maquina-fria",
        "o-medo-da-guerra-das-maquinas",
        "o-que-e-ser-humano",
        "a-ia-afetiva",
        "leis-robos-e-livros",
        "escolhas-da-maquina",
        "o-quase-presente",
        "o-placar",
    ]

    def test_capa_conta_oito_episodios_sem_a_abertura(self):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "8 episódios<")
        self.assertNotContains(r, "9 episódios")
        self.assertEqual(serie.episodios.filter(numero__gt=0).count(), 8)

    def test_abertura_diz_episodios_e_nunca_post_nem_hub(self):
        r = self.client.get("/series/ia-na-ficcao/")
        texto = _visivel(r.content.decode())
        self.assertIn("Série · 8 episódios", texto)
        self.assertNotRegex(texto, r"\b[Pp]osts?\b")
        self.assertNotRegex(texto, r"\b[Hh]ub\b")

    def test_episodios_nao_dizem_post_nem_hub(self):
        for numero, slug in enumerate(self.SLUGS, start=1):
            with self.subTest(slug=slug):
                r = self.client.get(f"/series/ia-na-ficcao/{slug}/")
                self.assertEqual(r.status_code, 200)
                texto = _visivel(r.content.decode())
                self.assertIn(f"Episódio {numero}", texto)
                self.assertNotRegex(texto, r"\b[Pp]osts?\b")
                self.assertNotRegex(texto, r"\b[Hh]ub\b")


class MuseuContaOitoEpisodiosTests(TestCase):
    fixtures = FIXTURES

    def test_museu_lista_de_01_a_08_sem_a_abertura(self):
        r = self.client.get("/museu/")
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        secao = re.search(
            r'(?s)<article class="card" id="serie-ia-na-ficcao".*?</article>', html
        )
        self.assertIsNotNone(secao)
        numeros = re.findall(r"<small>(\d+)</small>", secao.group(0))
        self.assertEqual(numeros, [f"{n:02d}" for n in range(1, 9)])

    def test_dados_do_museu_trazem_oito_episodios_e_nenhum_post_visivel(self):
        r = self.client.get("/museu/")
        serie = next(
            s for s in r.context["dados"]["series"] if s["slug"] == "ia-na-ficcao"
        )
        self.assertEqual([e["numero"] for e in serie["episodios"]], list(range(1, 9)))
        self.assertNotRegex(_visivel(r.content.decode()), r"\b[Pp]osts?\b")
