"""Cria a tabela do DatabaseCache (STAR-55) no migrate, sem passo manual no deploy.

O ``createcachetable`` lê o ``CACHES`` em vigor e só cria as tabelas que faltam
(idempotente). Com um cache que não é de base de dados (LocMem nos testes) não faz
nada. A volta é noop: a tabela é só cache e pode ficar.
"""

from django.core.management import call_command
from django.db import migrations


def criar_tabela_cache(apps, schema_editor):
    call_command(
        "createcachetable",
        database=schema_editor.connection.alias,
        verbosity=0,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("leitores", "0002_alter_usodiario_tipo"),
    ]

    operations = [
        migrations.RunPython(criar_tabela_cache, migrations.RunPython.noop),
    ]
