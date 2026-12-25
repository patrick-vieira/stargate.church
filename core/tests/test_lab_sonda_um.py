from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class LabSondaUmTests(TestCase):
    def setUp(self):
        self.resposta = self.client.get(reverse("core:lab_sonda_um"))
        self.html = self.resposta.content.decode()

    def test_rota_responde(self):
        self.assertEqual(reverse("core:lab_sonda_um"), "/lab/sonda-um/")
        self.assertEqual(self.resposta.status_code, 200)

    def test_aceita_head_e_recusa_post(self):
        url = reverse("core:lab_sonda_um")
        self.assertEqual(self.client.head(url).status_code, 200)
        self.assertEqual(self.client.post(url).status_code, 405)

    def test_abre_sem_consultar_o_banco(self):
        with self.assertNumQueries(0):
            resposta = self.client.get(reverse("core:lab_sonda_um"))
        self.assertContains(resposta, "<h1>A sonda Hera, de perto</h1>")
        for titulo in ("Antena grande", "Câmeras e laser", "Asas solares"):
            self.assertContains(resposta, f"<h2>{titulo}</h2>")

    def test_textos_estao_no_html_antes_da_cena(self):
        for ponto in ("antena", "instrumentos", "asas"):
            self.assertContains(self.resposta, f'id="ponto-{ponto}"')
            self.assertContains(self.resposta, f'data-ponto="{ponto}"')
        self.assertEqual(
            self.html.count("https://www.esa.int/articles/hera-media-kit"), 3
        )
        self.assertLess(self.html.index("<h1>"), self.html.index("<canvas"))
        self.assertContains(
            self.resposta, "As pedras em volta são desenho, não registro."
        )

    def test_three_local_e_cena_so_por_import_dinamico(self):
        self.assertContains(self.resposta, "lab/vendor/three-0.160.0.module.js")
        self.assertNotContains(self.resposta, 'type="module"')
        self.assertContains(self.resposta, 'data-cena="/static/lab/sonda-um/cena.js"')

    def test_arquivos_da_pagina_existem(self):
        for nome in ("arranque.js", "cena.js", "sonda.css", "sonda.webp"):
            self.assertIsNotNone(finders.find(f"lab/sonda-um/{nome}"), nome)
