from django.test import SimpleTestCase
from django.urls import reverse


class LabSondaDoisTests(SimpleTestCase):
    def test_rota_entrega_leitura_e_reserva_sem_javascript(self):
        rota = reverse("core:lab_sonda_dois")
        self.assertEqual(rota, "/lab/sonda-dois/")
        resposta = self.client.get(rota)
        self.assertTemplateUsed(resposta, "core/lab_sonda_dois.html")
        for trecho in (
            "A sonda Hera,",
            "O prato mede 1,13 metro.",
            "um laser que mede a distância até o asteroide.",
            "Juntas, somam mais de 1.600 células solares.",
            "Maquete ilustrativa. As pedras em volta são desenho, não registro.",
            "lab/sonda-dois/hera.webp",
        ):
            self.assertContains(resposta, trecho)
        self.assertContains(
            resposta, "https://www.esa.int/articles/hera-media-kit", count=3
        )
