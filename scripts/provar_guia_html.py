"""Gera a fixture da prova Rive usando só SQLite em memória e ativos locais.

Executar da raiz: python scripts/provar_guia_html.py
"""

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"

import django  # noqa: E402

django.setup()

from django.core.management import call_command  # noqa: E402
from django.test import Client  # noqa: E402

from core.tests.test_desempenho import FIXTURES  # noqa: E402


def main():
    call_command("migrate", verbosity=0)
    call_command("loaddata", *FIXTURES, verbosity=0)
    resposta = Client().get("/series/ia-na-ficcao/")
    if resposta.status_code != 200:
        raise RuntimeError(f"Hub respondeu {resposta.status_code}")
    destino = RAIZ / "_provas/STAR-117/hub.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(resposta.content)
    print("HTML atual de Django Client, fixtures e SQLite em memória: 200")


if __name__ == "__main__":
    main()
