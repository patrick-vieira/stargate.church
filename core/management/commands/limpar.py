"""Apaga o que só cresce: sessões, cache e contagens diárias antigas. Para o cron.

Uso: manage.py limpar [--dias-uso N] [--dry-run]

- sessões expiradas (o ``clearsessions`` do Django, por dentro);
- entradas expiradas do ``DatabaseCache`` (o Django só as apaga ao acaso, num
  ``set``); um cache que não é de base de dados é saltado e diz-se;
- ``UsoDiario`` com mais de N dias (padrão 30, o prazo da página de Privacidade).

Não apaga inscrições da newsletter, comentários, votos nem contas: a Privacidade
promete guardá-los até a pessoa pedir a remoção.

Idempotente: correr duas vezes seguidas dá zero na segunda. ``--dry-run`` só conta.
Saída: uma linha por tipo, com quantos apagou (ou apagaria).
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.sessions.models import Session
from django.core.cache import caches
from django.core.cache.backends.db import DatabaseCache
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, router, transaction
from django.utils import timezone

from leitores.models import UsoDiario

DIAS_USO = 30
SESSOES_BD = {
    "django.contrib.sessions.backends.db",
    "django.contrib.sessions.backends.cached_db",
}


class Command(BaseCommand):
    help = "Apaga sessões e cache expirados e contagens diárias antigas (para o cron)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dias-uso",
            type=int,
            default=DIAS_USO,
            help=f"apaga o UsoDiario com mais de N dias (padrão {DIAS_USO})",
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="só conta, não apaga nada"
        )

    def handle(self, *args, **options):
        dias = options["dias_uso"]
        if dias < 1:
            raise CommandError("--dias-uso tem de ser ≥ 1 (o dia de hoje conta).")
        self.seco = options["dry_run"]
        self.sessoes()
        self.cache()
        self.uso_diario(dias)

    def linha(self, tipo, texto):
        self.stdout.write(f"{tipo}: {texto}")

    def contagem(self, tipo, n):
        verbo = "a apagar (dry-run, nada apagado)" if self.seco else "apagado(s)"
        self.linha(tipo, f"{n} {verbo}")

    def sessoes(self):
        tipo = "sessões expiradas"
        if settings.SESSION_ENGINE not in SESSOES_BD:
            # Outro motor (ficheiro, cookie...): o clearsessions trata, sem contagem.
            if not self.seco:
                call_command("clearsessions")
            self.linha(tipo, f"motor {settings.SESSION_ENGINE}, sem contagem")
            return
        n = Session.objects.filter(expire_date__lt=timezone.now()).count()
        if not self.seco and n:
            call_command("clearsessions")
        self.contagem(tipo, n)

    def cache(self):
        for alias in settings.CACHES:
            backend = caches[alias]
            if not isinstance(backend, DatabaseCache):
                nome = type(backend).__name__
                self.linha(
                    f"cache expirado ({alias})",
                    f"saltado: {nome} não é de base de dados",
                )
                continue
            self.contagem(
                f"cache expirado ({alias}, tabela {backend._table})",
                self.cache_expirado(backend),
            )

    def cache_expirado(self, backend):
        db = router.db_for_write(backend.cache_model_class)
        conn = connections[db]
        q = conn.ops.quote_name
        agora = conn.ops.adapt_datetimefield_value(
            timezone.now().replace(microsecond=0)
        )
        onde = f"FROM {q(backend._table)} WHERE {q('expires')} < %s"
        with transaction.atomic(using=db), conn.cursor() as cursor:
            if self.seco:
                cursor.execute(f"SELECT COUNT(*) {onde}", [agora])
                return cursor.fetchone()[0]
            cursor.execute(f"DELETE {onde}", [agora])
            return cursor.rowcount

    def uso_diario(self, dias):
        limite = timezone.localdate() - timedelta(days=dias)
        antigos = UsoDiario.objects.filter(dia__lt=limite)
        if self.seco:
            n = antigos.count()
        else:
            with transaction.atomic():
                n, _ = antigos.delete()
        self.contagem(f"uso diário com mais de {dias} dias", n)
