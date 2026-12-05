"""Rodapé: páginas Sobre, Como verificamos e Privacidade; o link de Contato sai."""

import re

from django.test import TestCase
from django.urls import reverse

PAGINAS = {
    "noticias:sobre": ("/sobre/", "Sobre o Stargate"),
    "noticias:como_verificamos": ("/como-verificamos/", "Como verificamos"),
    "noticias:privacidade": ("/privacidade/", "Política de privacidade"),
}


def rodape(html):
    return re.search(r'<footer class="sg-rodape">.*?</footer>', html, re.S).group(0)


class PaginasTests(TestCase):
    def test_rotas_200_com_titulo_h1_e_description(self):
        for nome, (caminho, titulo) in PAGINAS.items():
            with self.subTest(nome=nome):
                self.assertEqual(reverse(nome), caminho)
                r = self.client.get(caminho)
                self.assertEqual(r.status_code, 200)
                self.assertContains(r, f"<title>{titulo} — Stargate</title>")
                self.assertContains(r, f"<h1>{titulo}</h1>", html=True)
                self.assertContains(r, '<meta name="description" content="')
                self.assertContains(
                    r, f'<link rel="canonical" href="http://testserver{caminho}">'
                )

    def test_como_verificamos_explica_publicacao_e_registro(self):
        response = self.client.get("/como-verificamos/")
        self.assertContains(
            response,
            "o sistema recusa a publicação se ela não tiver pelo menos uma fonte "
            "marcada como confiável.",
        )
        self.assertContains(
            response, "fica registrado quem fez a verificação e quando."
        )

    def test_descriptions_sao_proprias(self):
        descricoes = {
            re.search(
                r'<meta name="description" content="([^"]+)"',
                self.client.get(caminho).content.decode(),
            ).group(1)
            for caminho, _ in PAGINAS.values()
        }
        self.assertEqual(len(descricoes), 3)

    def test_rodape_com_os_tres_links_sem_contato_nem_cardinal(self):
        for caminho in ["/noticias/", "/sobre/", "/privacidade/"]:
            with self.subTest(caminho=caminho):
                html = rodape(self.client.get(caminho).content.decode())
                self.assertIn('<a href="/sobre/">Sobre</a>', html)
                self.assertIn('<a href="/como-verificamos/">Como verificamos</a>', html)
                self.assertIn('<a href="/privacidade/">Privacidade</a>', html)
                self.assertNotIn("Contato", html)
                self.assertNotIn('href="#"', html)

    def test_sitemap_lista_as_tres_paginas(self):
        xml = self.client.get("/sitemap.xml").content.decode()
        for caminho, _ in PAGINAS.values():
            with self.subTest(caminho=caminho):
                self.assertIn(f"<loc>http://testserver{caminho}</loc>", xml)

    def test_privacidade_avisa_que_ainda_nao_ha_canal_de_contato(self):
        r = self.client.get("/privacidade/")
        self.assertContains(
            r,
            "Ainda não temos um canal de contato público; "
            "esta página será atualizada quando houver.",
        )
        self.assertNotContains(r, "[CANAL DE CONTATO")
        self.assertNotContains(r, "a definir antes de publicar")

    def test_links_entre_paginas(self):
        r = self.client.get("/sobre/")
        corpo = r.content.decode().split('<div class="sg-corpo', 1)[1]
        self.assertIn('href="/como-verificamos/"', corpo)
        self.assertIn('href="/privacidade/"', corpo)
