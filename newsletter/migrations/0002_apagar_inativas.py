"""Quem saiu antes desta versão ficou como «inativa», com o e-mail guardado.

Sair passa a apagar a inscrição; as que já estavam inativas apagam-se aqui.
"""

from django.db import migrations


def apagar_inativas(apps, schema_editor):
    Inscricao = apps.get_model("newsletter", "Inscricao")
    Inscricao.objects.filter(ativa=False).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("newsletter", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apagar_inativas, migrations.RunPython.noop),
    ]
