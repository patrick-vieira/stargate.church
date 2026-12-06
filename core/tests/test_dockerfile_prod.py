from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class DockerfileProdTests(SimpleTestCase):
    def test_estagio_final_expoe_sha_completo_da_imagem(self):
        dockerfile = (Path(settings.BASE_DIR) / "Dockerfile.prod").read_text(
            encoding="utf-8"
        )
        estagio_final = dockerfile.rsplit("FROM", 1)[1]
        for instrucao in (
            "ARG EON_BUILD_SHA",
            "ENV EON_BUILD_SHA=$EON_BUILD_SHA",
            "LABEL org.opencontainers.image.revision=$EON_BUILD_SHA",
        ):
            with self.subTest(instrucao=instrucao):
                self.assertIn(instrucao, estagio_final)
