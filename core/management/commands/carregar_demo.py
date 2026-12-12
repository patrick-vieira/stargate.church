"""Carrega o conteúdo de demonstração: notícias e a série «A IA na ficção» (0–8).

Uso: manage.py carregar_demo [--settings=...]

Ordem provada no STAR-67: as notícias primeiro, depois os posts imersivos (os
episódios apontam para eles) e a série por último. Idempotente: todas as
fixtures trazem pk, por isso o `loaddata` atualiza em vez de duplicar.
Não apaga nada (nada de flush).
"""

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import Episodio, GrafoMuseu, PostImersivo, Serie
from noticias.models import Artigo

FIXTURES = [
    "stargate_demo",  # notícias
    "maquina_fria",
    "guerra_maquinas",
    "ser_humano",
    "escolhas",
    "leis_robos_livros",
    "quase_presente",
    "placar_post",
    "ia_afetiva",
    "imersivo_hub",
    "serie_ia_na_ficcao",
]


class Command(BaseCommand):
    help = "Carrega as fixtures de demonstração (notícias + série «A IA na ficção»)."

    @transaction.atomic
    def handle(self, *args, **options):
        for modelo in (Artigo, PostImersivo, Serie, Episodio, GrafoMuseu):
            if (
                modelo.objects.select_for_update()
                .filter(visibilidade="publico")
                .exists()
            ):
                raise CommandError(
                    "A carga de demonstração exige um banco sem peças públicas."
                )
        call_command("loaddata", *FIXTURES, verbosity=options["verbosity"])
        self.stdout.write(
            self.style.SUCCESS(
                f"demo: {Serie.objects.count()} série(s), "
                f"{Episodio.objects.count()} episódio(s), "
                f"{PostImersivo.objects.count()} post(s) imersivo(s), "
                f"{Artigo.objects.count()} artigo(s)"
            )
        )
