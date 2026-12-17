import os
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from core.models import Episodio, GrafoMuseu, PostImersivo, Serie


def _post(slug, publicado=True):
    return PostImersivo.objects.create(slug=slug, titulo=slug, publicado=publicado)


class HomeTests(TestCase):
    def test_home_responde_200_em_portugues(self):
        resposta = self.client.get(reverse("core:home"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'lang="pt-BR"')

    def test_home_usa_o_template_do_portal(self):
        resposta = self.client.get(reverse("core:home"))
        self.assertTemplateUsed(resposta, "core/portal.html")
        self.assertNotIn("manchete", resposta.context)

    def test_lista_serie_publicada_com_link(self):
        serie = Serie.objects.create(
            slug="serie-a", titulo="Serie Alfa", publicado=True, hub=_post("hub-a")
        )
        Episodio.objects.create(
            serie=serie, slug="e1", numero=1, post=_post("post-a"), publicado=True
        )
        resposta = self.client.get(reverse("core:home"))
        self.assertContains(resposta, "Serie Alfa")
        self.assertContains(resposta, f'href="{serie.get_absolute_url()}"')

    def test_nao_lista_serie_nao_publicada(self):
        Serie.objects.create(slug="serie-b", titulo="Serie Beta", hub=_post("hub-b"))
        resposta = self.client.get(reverse("core:home"))
        self.assertNotContains(resposta, "Serie Beta")

    def test_serie_sem_hub_aparece_sem_link(self):
        serie = Serie.objects.create(
            slug="serie-c", titulo="Serie Gama", publicado=True
        )
        Episodio.objects.create(
            serie=serie, slug="e1", numero=1, post=_post("post-c"), publicado=True
        )
        resposta = self.client.get(reverse("core:home"))
        self.assertContains(resposta, "Serie Gama")
        self.assertNotContains(resposta, "/series/serie-c/")

    def test_nao_lista_serie_publicada_sem_episodios(self):
        Serie.objects.create(slug="serie-vazia", titulo="Série Vazia", publicado=True)
        resposta = self.client.get(reverse("core:home"))
        self.assertNotContains(resposta, "Série Vazia")

    def test_nao_lista_serie_com_post_nao_publicado(self):
        serie = Serie.objects.create(
            slug="serie-rascunho", titulo="Série Rascunho", publicado=True
        )
        Episodio.objects.create(
            serie=serie,
            slug="e1",
            numero=1,
            post=_post("rascunho", publicado=False),
            publicado=True,
        )
        resposta = self.client.get(reverse("core:home"))
        self.assertNotContains(resposta, "Série Rascunho")

    def test_nao_lista_serie_com_episodio_nao_publicado(self):
        serie = Serie.objects.create(
            slug="serie-em-breve", titulo="Série Em Breve", publicado=True
        )
        Episodio.objects.create(
            serie=serie, slug="e1", numero=1, post=_post("em-breve"), publicado=False
        )
        resposta = self.client.get(reverse("core:home"))
        self.assertNotContains(resposta, "Série Em Breve")

    def test_museu_lista_serie_sem_episodios_com_grafo(self):
        serie = Serie.objects.create(
            slug="sala-vazia", titulo="Sala Vazia", publicado=True
        )
        GrafoMuseu.objects.create(
            serie=serie,
            dados={
                "serie": serie.slug,
                "blocos": [
                    {
                        "id": 1,
                        "numero": 1,
                        "tipo": "texto",
                        "polo": "neutro",
                        "profundidade": 0,
                        "titulo": "Peça fictícia",
                        "texto": "Texto fictício.",
                        "escolhas": [
                            {"tipo": "seguir", "rotulo": "Continuar", "destino": 1}
                        ],
                    }
                ],
            },
        )
        resposta = self.client.get(reverse("core:museu"))
        self.assertEqual(resposta.status_code, 200)
        self.assertIn(serie, resposta.context["series"])
        self.assertEqual(resposta.context["dados"]["series"][0]["slug"], serie.slug)

    def test_conta_apenas_episodios_publicados(self):
        hub = _post("hub-d")
        serie = Serie.objects.create(
            slug="serie-d", titulo="Serie Delta", publicado=True, hub=hub
        )
        Episodio.objects.create(
            serie=serie, slug="e1", numero=1, post=hub, publicado=True
        )
        Episodio.objects.create(
            serie=serie, slug="e2", numero=2, post=_post("p2"), publicado=False
        )
        resposta = self.client.get(reverse("core:home"))
        self.assertContains(resposta, "1 episódio<")

    def test_vazio_responde_200_com_mensagem(self):
        resposta = self.client.get(reverse("core:home"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Ainda não há séries publicadas")

    def test_liga_para_as_noticias(self):
        resposta = self.client.get(reverse("core:home"))
        self.assertContains(resposta, f'href="{reverse("noticias:home")}"')


class NoticiasHomeTests(TestCase):
    def test_noticias_home_em_slash_noticias(self):
        self.assertEqual(reverse("noticias:home"), "/noticias/")
        resposta = self.client.get("/noticias/")
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, "noticias/home.html")
        for chave in ("manchete", "futuro_hoje", "ultimas", "numeros"):
            self.assertIn(chave, resposta.context)


class SaudeTests(TestCase):
    def test_saude_responde_200_com_status_ok(self):
        # A test runner já cria um banco vazio.
        # Verifica-se se a API de saúde funciona sem banco
        resposta = self.client.get("/saude/")
        self.assertEqual(resposta.status_code, 200)
        corpo = resposta.json()
        self.assertEqual(corpo["status"], "ok")
        self.assertEqual(corpo["feito_por"], "Runner 3.0")


class VersaoTests(TestCase):
    @mock.patch.dict(os.environ, {"BUILD_SHA": "abc123"}, clear=True)
    def test_versao_responde_200_com_build_sha_sem_login(self):
        resposta = self.client.get(reverse("core:versao"))
        self.assertFalse(resposta.wsgi_request.user.is_authenticated)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {"build_sha": "abc123"})

    @mock.patch.dict(os.environ, {}, clear=True)
    def test_sem_variavel_responde_desconhecido(self):
        resposta = self.client.get(reverse("core:versao"))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {"build_sha": "desconhecido"})

    @mock.patch.dict(
        os.environ,
        {"EON_BUILD_SHA": " " + "a" * 40 + " \n", "BUILD_SHA": "abc123"},
        clear=True,
    )
    def test_sha_completo_da_imagem_tem_prioridade(self):
        resposta = self.client.get(reverse("core:versao"))
        self.assertEqual(resposta.json(), {"build_sha": "a" * 40})

    def test_sha_da_imagem_vazio_usa_fallback(self):
        for valor in ("", " \n"):
            with (
                self.subTest(valor=valor),
                mock.patch.dict(
                    os.environ,
                    {"EON_BUILD_SHA": valor, "BUILD_SHA": " abc123 \n"},
                    clear=True,
                ),
            ):
                resposta = self.client.get(reverse("core:versao"))
                self.assertEqual(resposta.json(), {"build_sha": "abc123"})

    def test_remove_espacos_e_trata_valores_vazios(self):
        for valor, esperado in (
            (" abc123 \n", "abc123"),
            ("", "desconhecido"),
            (" \n", "desconhecido"),
        ):
            with (
                self.subTest(valor=valor),
                mock.patch.dict(os.environ, {"BUILD_SHA": valor}, clear=True),
            ):
                resposta = self.client.get(reverse("core:versao"))
                self.assertEqual(resposta.json(), {"build_sha": esperado})

    @mock.patch.dict(os.environ, {"BUILD_SHA": "abc123"}, clear=True)
    def test_post_responde_405(self):
        resposta = self.client.post(reverse("core:versao"))
        self.assertEqual(resposta.status_code, 405)
