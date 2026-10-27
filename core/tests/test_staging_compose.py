from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

COMPOSE = Path(settings.BASE_DIR) / "docker-compose.staging.yml"

# Estáticos que o /lab/spike/ carrega (collectstatic -> whitenoise no staging).
ESTATICOS_LAB = (
    "lab/vendor/rive-canvas-2.35.0.js",
    "lab/vendor/rive-2.35.0.wasm",
    "lab/vendor/three-0.160.0.module.js",
    "lab/rive/stargate-leitura.riv",
    "js/lab-spike.js",
)


class StagingComposeTests(SimpleTestCase):
    def setUp(self):
        self.texto = COMPOSE.read_text()

    def test_usa_imagem_de_producao_e_settings_de_staging(self):
        self.assertIn("dockerfile: Dockerfile.prod", self.texto)
        self.assertIn("config.settings.staging", self.texto)

    def test_segredos_so_por_variavel_de_ambiente(self):
        self.assertIn("${DJANGO_SECRET_KEY:?", self.texto)
        self.assertNotIn('SECRET_KEY: "', self.texto)

    def test_porta_so_em_loopback_e_sem_8170(self):
        self.assertIn('"127.0.0.1:${STAGING_PORT:?', self.texto)
        self.assertNotIn("8170", self.texto)

    def test_nao_toca_no_portainer(self):
        self.assertNotIn("portainer", self.texto.lower())

    def test_estaticos_do_lab_existem_para_o_collectstatic(self):
        for caminho in ESTATICOS_LAB:
            with self.subTest(caminho=caminho):
                self.assertTrue(finders.find(caminho), f"{caminho} em falta")
