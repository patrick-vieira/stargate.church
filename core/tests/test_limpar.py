"""manage.py limpar: apaga só o expirado/antigo, --dry-run não apaga, idempotente."""

from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import caches
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from leitores.models import UsoDiario

TABELA = "stargate_cache"
CACHE_BD = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": TABELA,
    }
}


def limpar(*args):
    saida = StringIO()
    call_command("limpar", *args, stdout=saida)
    return saida.getvalue()


def linha(saida, tipo):
    return next(x for x in saida.splitlines() if x.startswith(tipo))


class SessoesTests(TestCase):
    def setUp(self):
        agora = timezone.now()
        for chave, delta in [("velha1", -2), ("velha2", -1), ("nova", 1)]:
            Session.objects.create(
                session_key=chave,
                session_data="x",
                expire_date=agora + timedelta(days=delta),
            )

    def test_apaga_so_as_expiradas(self):
        saida = limpar()
        self.assertEqual(linha(saida, "sessões"), "sessões expiradas: 2 apagado(s)")
        self.assertEqual(list(Session.objects.values_list("pk", flat=True)), ["nova"])

    def test_dry_run_so_conta(self):
        saida = limpar("--dry-run")
        self.assertIn("sessões expiradas: 2 a apagar (dry-run", saida)
        self.assertEqual(Session.objects.count(), 3)

    def test_segunda_vez_da_zero(self):
        limpar()
        self.assertIn("sessões expiradas: 0 apagado(s)", limpar())
        self.assertEqual(Session.objects.count(), 1)


@override_settings(CACHES=CACHE_BD)
class CacheBDTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        call_command("createcachetable", verbosity=0)

    def setUp(self):
        cache = caches["default"]
        cache.clear()
        cache.set("viva", 1, timeout=3600)
        cache.set("eterna", 2, timeout=None)
        cache.set("velha", 3, timeout=3600)
        cache.set("velha2", 4, timeout=3600)
        passado = connection.ops.adapt_datetimefield_value(
            timezone.now() - timedelta(hours=1)
        )
        q = connection.ops.quote_name
        with connection.cursor() as cursor:
            cursor.execute(
                f"UPDATE {q(TABELA)} SET {q('expires')} = %s "
                f"WHERE {q('cache_key')} LIKE %s",
                [passado, "%velha%"],
            )

    def chaves(self):
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT cache_key FROM {TABELA}")
            return sorted(k.split(":")[-1] for (k,) in cursor.fetchall())

    def test_apaga_so_as_expiradas(self):
        saida = limpar()
        self.assertEqual(
            linha(saida, "cache"),
            f"cache expirado (default, tabela {TABELA}): 2 apagado(s)",
        )
        self.assertEqual(self.chaves(), ["eterna", "viva"])
        self.assertEqual(caches["default"].get("viva"), 1)

    def test_dry_run_so_conta(self):
        saida = limpar("--dry-run")
        self.assertIn("2 a apagar (dry-run", linha(saida, "cache"))
        self.assertEqual(len(self.chaves()), 4)

    def test_segunda_vez_da_zero(self):
        limpar()
        self.assertIn(": 0 apagado(s)", linha(limpar(), "cache"))
        self.assertEqual(self.chaves(), ["eterna", "viva"])


class CacheNaoBDTests(TestCase):
    def test_locmem_e_saltado(self):
        caches["default"].set("x", 1)
        saida = limpar()
        self.assertIn(
            "cache expirado (default): saltado: LocMemCache não é de base de dados",
            saida,
        )
        self.assertEqual(caches["default"].get("x"), 1)


class UsoDiarioTests(TestCase):
    def setUp(self):
        hoje = timezone.localdate()
        self.ana = get_user_model().objects.create_user("ana@x.com", password="x")
        for dias in [0, 29, 30, 31, 90]:
            UsoDiario.objects.create(
                utilizador=self.ana,
                dia=hoje - timedelta(days=dias),
                tipo=UsoDiario.VOTO,
                quantidade=1,
            )

    def idades(self):
        hoje = timezone.localdate()
        return sorted((hoje - u.dia).days for u in UsoDiario.objects.all())

    def test_padrao_30_dias_apaga_so_os_mais_antigos(self):
        saida = limpar()
        self.assertEqual(
            linha(saida, "uso diário"), "uso diário com mais de 30 dias: 2 apagado(s)"
        )
        self.assertEqual(self.idades(), [0, 29, 30])

    def test_opcao_dias_uso(self):
        self.assertIn("mais de 7 dias: 4 apagado(s)", limpar("--dias-uso", "7"))
        self.assertEqual(self.idades(), [0])

    def test_dias_uso_tem_de_ser_positivo(self):
        with self.assertRaises(CommandError):
            limpar("--dias-uso", "0")
        self.assertEqual(UsoDiario.objects.count(), 5)

    def test_dry_run_so_conta(self):
        self.assertIn("2 a apagar (dry-run", limpar("--dry-run"))
        self.assertEqual(UsoDiario.objects.count(), 5)

    def test_segunda_vez_da_zero(self):
        limpar()
        self.assertIn("uso diário com mais de 30 dias: 0 apagado(s)", limpar())
        self.assertEqual(UsoDiario.objects.count(), 3)

    def test_nao_apaga_a_conta(self):
        limpar("--dias-uso", "1")
        self.assertTrue(get_user_model().objects.filter(pk=self.ana.pk).exists())


class PrivacidadeTests(TestCase):
    def test_privacidade_diz_o_prazo_do_padrao(self):
        from django.template.loader import get_template

        from core.management.commands.limpar import DIAS_USO

        fonte = get_template("noticias/paginas/privacidade.html").template.source
        self.assertIn(f"apagamos essas contagens depois de {DIAS_USO} dias", fonte)


class SaidaTests(TestCase):
    def test_uma_linha_por_tipo(self):
        saida = limpar("--dry-run").splitlines()
        self.assertEqual(len(saida), 3)
        self.assertTrue(saida[0].startswith("sessões expiradas: "))
        self.assertTrue(saida[1].startswith("cache expirado ("))
        self.assertTrue(saida[2].startswith("uso diário com mais de 30 dias: "))
