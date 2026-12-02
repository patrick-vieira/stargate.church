"""Preenche ``Fonte.data`` quando o nome já termina com a data, ex.: «… (3 nov. 2026)».

Só o formato exato do site (dia, mês abreviado em pt, ano, entre parênteses no fim
do nome) conta; a data sai do nome, que deixa de a repetir. Fontes sem esse sufixo
ficam sem data (e o artigo, sem o selo Verificado, até alguém a pôr no admin).
"""

import datetime
import re

from django.db import migrations

MESES = {
    "jan": 1,
    "fev": 2,
    "mar": 3,
    "abr": 4,
    "mai": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "set": 9,
    "out": 10,
    "nov": 11,
    "dez": 12,
}
SUFIXO = re.compile(
    r"\s*\((?P<dia>\d{1,2}) (?P<mes>[a-z]{3})\.? (?P<ano>\d{4})\)\s*$"
)


def data_no_nome(nome):
    """(nome sem a data, data) se o nome termina em «(d mmm. aaaa)»; senão (nome, None)."""
    achado = SUFIXO.search(nome)
    if not achado or achado["mes"] not in MESES:
        return nome, None
    try:
        data = datetime.date(
            int(achado["ano"]), MESES[achado["mes"]], int(achado["dia"])
        )
    except ValueError:
        return nome, None
    return nome[: achado.start()], data


def preencher(apps, schema_editor):
    Fonte = apps.get_model("noticias", "Fonte")
    for fonte in Fonte.objects.filter(data__isnull=True):
        nome, data = data_no_nome(fonte.nome)
        if data is not None:
            fonte.nome = nome
            fonte.data = data
            fonte.save(update_fields=["nome", "data"])


class Migration(migrations.Migration):
    dependencies = [
        ("noticias", "0007_fonte_data"),
    ]

    operations = [
        migrations.RunPython(preencher, migrations.RunPython.noop),
    ]
