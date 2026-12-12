"""Piloto do guia: presença, isolamento e estados de execução."""

import shutil
import subprocess
from pathlib import Path

from django.test import TestCase
from django.urls import reverse

from core.tests.test_desempenho import FIXTURES


class GuiaPercursoTests(TestCase):
    fixtures = FIXTURES

    def test_guia_so_no_hub_piloto_preserva_post_e_fallback(self):
        hub = self.client.get(reverse("core:serie", args=["ia-na-ficcao"]))
        self.assertContains(hub, "data-guia-rive", count=1)
        self.assertContains(hub, 'aria-hidden="true"')
        self.assertContains(hub, "rive/narrador.riv", count=1)
        self.assertNotContains(hub, 'data-efeito="rive:narrador"')
        self.assertContains(hub, "Mapa dos episódios")
        post = self.client.get(
            reverse("core:episodio", args=["ia-na-ficcao", "a-maquina-fria"])
        )
        self.assertNotContains(post, "data-guia-rive")
        self.assertContains(post, 'data-efeito="rive:narrador"', count=1)

    def test_estados_pausa_e_limpeza_no_javascript(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js indisponível")
        root = Path(__file__).resolve().parents[2]
        resultado = subprocess.run(
            [
                node,
                str(root / "core/tests/provar_guia.cjs"),
                str(root / "static/js/guia-percurso.js"),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
