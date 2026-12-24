"""STAR-124: peça interativa embutida no artigo."""

import re
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import transaction
from django.test import TestCase, override_settings

from noticias import arte, pecas
from noticias.arte import ArtePropria
from noticias.models import Artigo

from .util import criar_artigo

ORIGEM = "https://games.easyon.shop"
PECA = f"{ORIGEM}/embed/ficticia/?legenda=1&tema=claro"
ORIGENS_RECUSADAS = (
    "https://games.easyon.shop.exemplo.org/embed/x/",
    "http://games.easyon.shop/embed/x/",
    "https://games.easyon.shop:8443/embed/x/",
    "https://sub.games.easyon.shop/embed/x/",
    "https://exemplo.org/?u=https://games.easyon.shop",
    "https://games.easyon.shop@exemplo.org/embed/x/",
    "https://exemplo.org\\@games.easyon.shop/embed/x/",
    "https://games.easyon.shop:porta/embed/x/",
    "javascript:alert(1)",
)


@override_settings(STARGATE_PECAS_ORIGENS=[ORIGEM])
class PecaTests(TestCase):
    def pagina(self, artigo):
        return self.client.get(artigo.get_absolute_url()).content.decode()

    def test_peca_valida_ocupa_o_lugar_da_arte(self):
        artigo = criar_artigo(peca_url=PECA, peca_titulo="Peça fictícia")
        html = self.pagina(artigo)
        figura = html[html.index('<figure class="sg-art-img sg-art-img--peca"') :]
        figura = figura[: figura.index("</figure>")]
        antes_do_molde = figura[: figura.index("<template>")]
        self.assertInHTML(
            f'<iframe src="{PECA.replace("&", "&amp;")}" title="Peça fictícia" '
            'loading="lazy" sandbox="allow-scripts allow-same-origin" '
            "allowfullscreen></iframe>",
            antes_do_molde,
        )
        self.assertNotIn('role="img"', antes_do_molde)
        self.assertIn('role="img"', figura)  # a arte exibida se a peça falhar
        self.assertIn("As vozes são geradas por IA.", figura)
        self.assertNotIn("para o protótipo", html)

    def test_sem_titulo_da_peca_usa_o_do_artigo(self):
        artigo = criar_artigo(titulo="Uma *voz* nova", peca_url=PECA)
        self.assertEqual(artigo.peca["titulo"], "Uma voz nova")

    def test_sem_peca_a_pagina_nao_muda(self):
        html = self.pagina(criar_artigo())
        self.assertNotIn("<iframe", html)
        self.assertNotIn("<template>", html)
        self.assertIn("<figcaption", html)
        self.assertNotIn("para o protótipo", html)

    def test_origem_recusada_no_clean_e_na_leitura(self):
        artigo = criar_artigo()
        for url in ORIGENS_RECUSADAS:
            with self.subTest(url=url):
                artigo.peca_url = url
                with self.assertRaises(ValidationError) as erro:
                    artigo.clean()
                self.assertIn("peca_url", erro.exception.message_dict)
                Artigo.objects.filter(pk=artigo.pk).update(peca_url=url)
                self.assertNotIn("<iframe", self.pagina(artigo))

    def test_porta_padrao_e_maiusculas_no_host_sao_a_mesma_origem(self):
        artigo = criar_artigo()
        artigo.peca_url = "https://Games.EasyON.shop:443/embed/x/"
        artigo.clean()

    @override_settings(STARGATE_PECAS_ORIGENS=["https://pecas.exemplo.org"])
    def test_lista_configurada_substitui_o_padrao(self):
        self.assertIsNone(criar_artigo(peca_url=PECA).peca)
        outra = criar_artigo(peca_url="https://pecas.exemplo.org/embed/x/")
        self.assertIsNotNone(outra.peca)

    def test_figura_da_peca_usa_classe_e_sem_peca_nao_muda(self):
        com_peca = self.pagina(criar_artigo(peca_url=PECA))
        self.assertNotIn('style="margin-inline:0"', com_peca)
        sem_peca = self.pagina(criar_artigo())
        self.assertIn(
            '<figure class="sg-art-img" id="bl-arte-do-alto" style="margin-inline:0">',
            sem_peca,
        )
        self.assertNotIn('<figure class="sg-art-img sg-art-img--peca"', sem_peca)

    def test_sondagem_usa_cors_e_confere_a_resposta_antes_do_quadro(self):
        html = self.pagina(criar_artigo(peca_url=PECA))
        script = html[html.index("<script>(function(){var ESPERA_MS") :]
        script = script[: script.index("</script>")]
        self.assertIn('mode:"cors"', script)
        self.assertNotIn("no-cors", script)
        self.assertIn('credentials:"omit"', script)
        # o quadro só volta depois de conferir resposta.ok; o erro leva à arte
        self.assertLess(script.index("resposta.ok"), script.index("caixa.hidden=false"))
        self.assertRegex(
            script, r"\.then\(function\(resposta\)\{if\(!resposta\.ok\)return fora\(\)"
        )
        self.assertRegex(script, r"caixa\.hidden=false\},fora\)")


CSP = (
    "frame-src https://games.easyon.shop; connect-src 'self' https://games.easyon.shop"
)


@override_settings(STARGATE_PECAS_ORIGENS=[ORIGEM])
class PoliticaDeSegurancaTests(TestCase):
    def test_artigo_com_peca_leva_o_cabecalho(self):
        artigo = criar_artigo(peca_url=PECA)
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Content-Security-Policy"], CSP)

    def test_comentario_invalido_leva_o_cabecalho_no_400(self):
        from django.contrib.auth import get_user_model

        artigo = criar_artigo(peca_url=PECA)
        usuario = get_user_model().objects.create_user("leitora", password="x")
        self.client.force_login(usuario)
        resposta = self.client.post(
            artigo.get_absolute_url() + "comentar/", {"nome": "", "texto": ""}
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta["Content-Security-Policy"], CSP)

    def test_artigo_sem_peca_nao_leva_o_cabecalho(self):
        resposta = self.client.get(criar_artigo().get_absolute_url())
        self.assertNotIn("Content-Security-Policy", resposta)

    def test_peca_recusada_nao_leva_o_cabecalho(self):
        artigo = criar_artigo(peca_url="https://outro.exemplo.org/embed/x/")
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertNotIn("<iframe", resposta.content.decode())
        self.assertNotIn("Content-Security-Policy", resposta)

    @override_settings(STARGATE_PECAS_ORIGENS=[])
    def test_lista_vazia_nao_gera_politica_nem_cabecalho(self):
        self.assertIsNone(pecas.politica_seguranca())
        resposta = self.client.get(criar_artigo(peca_url=PECA).get_absolute_url())
        self.assertNotIn("Content-Security-Policy", resposta)

    @override_settings(
        STARGATE_PECAS_ORIGENS=[
            "",
            "javascript:alert(1)",
            "https://*.exemplo.org",
            "https://a.exemplo.org; script-src *",
            "https://b.exemplo.org;x",
            "https://Valida.Exemplo.org:443/caminho",
            "https://valida.exemplo.org",
            "http://localhost:8080",
        ]
    )
    def test_entradas_invalidas_e_repetidas_ficam_fora_da_politica(self):
        self.assertEqual(
            pecas.politica_seguranca(),
            "frame-src http://localhost:8080 https://valida.exemplo.org; "
            "connect-src 'self' http://localhost:8080 "
            "https://valida.exemplo.org",
        )

    def test_host_com_curinga_ou_ponto_e_virgula_nao_e_origem(self):
        for url in ("https://*.exemplo.org/x", "https://a.org;b/x", "https://a_b.org/"):
            with self.subTest(url=url):
                self.assertIsNone(pecas.origem(url))

    @override_settings(STARGATE_PECAS_ORIGENS=["https://exemplo.org:0"])
    def test_porta_zero_nao_vira_porta_padrao(self):
        self.assertEqual(
            pecas.origem("https://exemplo.org:0/x"), ("https", "exemplo.org", 0)
        )
        self.assertEqual(
            pecas.origem("https://exemplo.org/x"), ("https", "exemplo.org", 443)
        )
        self.assertTrue(pecas.origem_aceita("https://exemplo.org:0/x"))
        self.assertFalse(pecas.origem_aceita("https://exemplo.org/x"))
        self.assertIn("https://exemplo.org:0;", pecas.politica_seguranca())


class OrigemHttpsTests(TestCase):
    def origens(self, *valores):
        pecas._avisados.clear()
        with override_settings(STARGATE_PECAS_ORIGENS=list(valores)):
            return pecas.origens_validas()

    def test_https_externa_e_aceita(self):
        self.assertEqual(
            self.origens("https://pecas.exemplo.org"),
            [("https", "pecas.exemplo.org", 443)],
        )

    def test_http_externa_e_ignorada_com_aviso_e_a_peca_recusada(self):
        pecas._avisados.clear()
        with override_settings(STARGATE_PECAS_ORIGENS=["http://pecas.exemplo.org"]):
            with self.assertLogs("noticias.pecas", "WARNING") as log:
                self.assertEqual(pecas.origens_validas(), [])
            self.assertIn("http://pecas.exemplo.org", log.output[0])
            self.assertIsNone(pecas.politica_seguranca())
            self.assertFalse(pecas.origem_aceita("http://pecas.exemplo.org/x/"))
            self.assertIsNone(criar_artigo(peca_url="http://pecas.exemplo.org/x/").peca)
            # O mesmo valor não avisa de novo.
            with self.assertNoLogs("noticias.pecas", "WARNING"):
                pecas.origens_validas()

    def test_http_localhost_e_aceita(self):
        self.assertEqual(self.origens("http://localhost"), [("http", "localhost", 80)])

    def test_http_127_0_0_1_e_aceita(self):
        self.assertEqual(self.origens("http://127.0.0.1"), [("http", "127.0.0.1", 80)])

    def test_host_parecido_com_localhost_e_ignorado(self):
        with self.assertLogs("noticias.pecas", "WARNING"):
            self.assertEqual(self.origens("http://localhost.exemplo.org"), [])


class CenarioDoCssCriticoTests(TestCase):
    def variantes(self):
        from scripts.cenarios_css_noticias import renderizar_variantes
        from scripts.css_critico import NEWS_PAGES, route

        paginas = {nome: v for nome, v in NEWS_PAGES.items() if nome.endswith("-0")}
        return renderizar_variantes(self.client, paginas, route)

    def test_cenario_funciona_com_a_lista_vazia_e_gera_o_mesmo_html(self):
        resultados = []
        for origens in ([], [ORIGEM]):
            # O cenário cria os próprios dados: desfaz entre uma rodada e outra.
            with (
                transaction.atomic(),
                override_settings(STARGATE_PECAS_ORIGENS=origens),
            ):
                resultados.append(self.variantes())
                transaction.set_rollback(True)
        # O token CSRF muda a cada resposta; o resto tem de ser idêntico.
        vazia, configurada = (
            {
                nome: [
                    re.sub(r'(name="csrfmiddlewaretoken" value=")[^"]+"', r'\1-"', h)
                    for h in paginas
                ]
                for nome, paginas in resultado.items()
            }
            for resultado in resultados
        )
        self.assertEqual(vazia, configurada)
        self.assertTrue(any("sg-art-img--peca" in h for h in vazia["artigo-0"]))


@override_settings(STARGATE_PECAS_ORIGENS=[ORIGEM])
class MateriaDaVozTests(TestCase):
    fixtures = ["stargate_demo", "materia_voz_ia"]

    def test_fica_em_rascunho_com_a_peca_publica(self):
        artigo = Artigo.objects.get(pk=900001)
        self.assertEqual(artigo.estado, Artigo.Estado.RASCUNHO)
        self.assertEqual(
            artigo.peca_url, f"{ORIGEM}/embed/ia-aprende-voz-v1/?legenda=1&tema=claro"
        )
        artigo.full_clean()
        self.assertEqual(artigo.pendencias_verificado(), [])
        self.assertEqual(self.client.get(artigo.get_absolute_url()).status_code, 404)

    def test_fixture_carrega_de_novo_sem_duplicar(self):
        total = Artigo.objects.count()
        call_command("loaddata", "materia_voz_ia", verbosity=0)
        self.assertEqual(Artigo.objects.count(), total)


@override_settings(STARGATE_PECAS_ORIGENS=[ORIGEM])
class AvisoDaArtePropriaNaPecaTests(TestCase):
    """STAR-139: a frase da IA acompanha a arte própria enquanto ela está à vista."""

    def figura(self, artigo):
        html = self.client.get(artigo.get_absolute_url()).content.decode()
        figura = html[html.index('<figure class="sg-art-img sg-art-img--peca"') :]
        return figura[: figura.index("</figure>")]

    def test_arte_propria_leva_o_aviso_escondido_ate_a_arte_aparecer(self):
        artigo = criar_artigo(peca_url=PECA)
        item = ArtePropria(slug=artigo.slug, alt="Painéis", origem="teste")
        with mock.patch.object(arte, "ARTES", (item,)):
            figura = self.figura(artigo)
        aviso = re.search(r"<p[^>]*data-arte-ia[^>]*>(.*?)</p>", figura)
        self.assertIsNotNone(aviso)
        self.assertIn("hidden", aviso.group(0))
        self.assertEqual(aviso.group(1), "Ilustração gerada por IA")

    def test_sem_arte_propria_nao_ha_aviso(self):
        figura = self.figura(criar_artigo(peca_url=PECA))
        self.assertNotRegex(figura, r"<p[ >]")
        self.assertNotIn("Ilustração gerada por IA", figura)

    def test_imagem_url_externa_nao_e_arte_propria(self):
        figura = self.figura(
            criar_artigo(peca_url=PECA, imagem_url="https://imagens.exemplo.org/a.jpg")
        )
        self.assertNotIn("Ilustração gerada por IA", figura)
