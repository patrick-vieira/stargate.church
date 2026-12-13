from django.test import TestCase


class BuscaDescobertaTests(TestCase):
    def test_busca_existe_e_orienta_sem_termo(self):
        resposta = self.client.get("/noticias/busca/")
        self.assertContains(resposta, "Digite uma palavra do título ou do resumo")

    def test_home_oferece_entrada_visivel_para_busca(self):
        self.assertContains(
            self.client.get("/noticias/"),
            '<a href="/noticias/busca/">Buscar notícias</a>',
            html=True,
        )


class BuscaContratoTests(TestCase):
    def artigo(self, titulo, resumo="Resumo neutro", **kwargs):
        from .util import criar_artigo_publico

        artigo = criar_artigo_publico(titulo=titulo, **kwargs)
        artigo.resumo = resumo
        artigo.save(update_fields=["resumo"])
        return artigo

    def buscar(self, q, **kwargs):
        return self.client.get("/noticias/busca/", {"q": q, **kwargs})

    def test_titulo_resumo_mas_nao_corpo(self):
        a = self.artigo("Energia solar")
        b = self.artigo("Outra descoberta", "SOLAR no resumo")
        self.artigo("Sem correspondência", corpo="<p>solar no corpo</p>")
        resposta = self.buscar("solar")
        self.assertEqual(set(resposta.context["resultados"]), {a, b})
        self.assertContains(resposta, a.get_absolute_url())
        self.assertContains(resposta, b.get_absolute_url())

    def test_elegibilidade_e_ordem_identicas_ao_indice(self):
        from datetime import timedelta

        from django.utils import timezone

        from noticias.models import Artigo
        from noticias.servicos import artigos_publicos

        self.artigo("Agua presente")
        futuro = self.artigo("Agua futura")
        nulo = self.artigo("Agua sem data")
        Artigo.objects.filter(pk=futuro.pk).update(
            publicado_em=timezone.now() + timedelta(days=30)
        )
        Artigo.objects.filter(pk=nulo.pk).update(publicado_em=None)
        for estado in Artigo.Estado.values:
            if estado != Artigo.Estado.PUBLICADO:
                self.artigo("Agua oculta", estado=estado)
        esperado = list(artigos_publicos().values_list("pk", flat=True))
        obtido = [a.pk for a in self.buscar("Agua").context["resultados"]]
        self.assertEqual(obtido, esperado)
        self.assertEqual(obtido[0], futuro.pk)
        self.assertEqual(obtido[-1], nulo.pk)

    def test_vazio_nao_consulta_catalogo_e_sem_resultado_orienta(self):
        from unittest.mock import patch

        self.artigo("Catálogo privado de consulta")
        for q in ("", "   "):
            with patch("noticias.busca.artigos_publicos") as catalogo:
                resposta = self.buscar(q)
                catalogo.assert_not_called()
            self.assertContains(resposta, "Digite uma palavra")
            self.assertIsNone(resposta.context["resultados"])
        self.assertContains(self.buscar("inexistente"), "Tente outra palavra")

    def test_limite_nao_trunca_e_erro_acessivel(self):
        from unittest.mock import patch

        self.assertFalse(self.buscar("a" * 200).context["form_busca"].errors)
        with patch("noticias.busca.artigos_publicos") as catalogo:
            resposta = self.buscar("a" * 201)
            catalogo.assert_not_called()
        self.assertContains(resposta, "Use até 200 caracteres")
        self.assertContains(resposta, 'value="' + "a" * 201 + '"')
        self.assertContains(resposta, 'aria-invalid="true"')
        self.assertContains(resposta, 'aria-describedby="busca-ajuda erro-q"')
        self.assertContains(
            resposta, '<label for="id_q">Buscar notícias</label>', html=True
        )

    def test_metacaracteres_literais_e_html_escapado(self):
        self.artigo("Título 100X")
        self.artigo("Título aXb")
        for termo in (
            "100%",
            "a_b",
            "barra\\fim",
            "' OR 1=1",
            '<img src=x onerror="alert(1)">',
        ):
            with self.subTest(termo=termo):
                artigo = self.artigo("Título " + termo)
                resposta = self.buscar(termo)
                self.assertEqual(list(resposta.context["resultados"]), [artigo])
                if termo.startswith("<"):
                    self.assertNotContains(resposta, termo)
                    self.assertContains(resposta, "&lt;img")

    def test_paginacao_preserva_termo_e_ordem_estavel(self):
        import re
        from html import unescape
        from urllib.parse import parse_qs, urlsplit

        artigos = [self.artigo("Lua & mar " + str(i)) for i in range(8)]
        resposta = self.buscar(" Lua & mar ")
        self.assertEqual(
            [a.pk for a in resposta.context["resultados"]],
            [a.pk for a in artigos[::-1][:6]],
        )
        href = re.search(r'href="([^"]+)" rel="next"', resposta.content.decode()).group(
            1
        )
        self.assertEqual(
            parse_qs(urlsplit(unescape(href)).query),
            {"q": ["Lua & mar"], "pagina": ["2"]},
        )
        segunda = self.buscar("Lua & mar", pagina=2)
        self.assertEqual(
            [a.pk for a in segunda.context["resultados"]],
            [a.pk for a in artigos[::-1][6:]],
        )

    def test_sem_n_mais_um_e_get_sem_escritas(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        from .util import criar_tema

        tema = criar_tema("Ciência")
        self.artigo("Busca primeira", temas=[tema])
        with CaptureQueriesContext(connection) as pequena:
            self.buscar("Busca")
        for i in range(5):
            self.artigo("Busca " + str(i), temas=[tema])
        with CaptureQueriesContext(connection) as grande:
            self.buscar("Busca")
        self.assertEqual(len(pequena), len(grande))
        for consulta in grande:
            self.assertFalse(
                consulta["sql"]
                .lstrip()
                .upper()
                .startswith(("INSERT", "UPDATE", "DELETE"))
            )
        self.assertEqual(
            self.client.post("/noticias/busca/", {"q": "Busca"}).status_code, 405
        )
