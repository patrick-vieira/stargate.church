"""STAR-55: o limite conta no DatabaseCache, partilhado entre workers."""

from unittest import mock

from django.conf import settings
from django.core.cache import caches
from django.core.cache.backends.db import DatabaseCache
from django.core.cache.backends.locmem import LocMemCache
from django.core.management import call_command
from django.db import connection
from django.test import (
    Client,
    SimpleTestCase,
    TestCase,
    TransactionTestCase,
    override_settings,
)
from django.urls import reverse

from leitores import limite

TABELA = "stargate_cache"
CACHE_BD = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": TABELA,
    }
}


@override_settings(
    CACHES=CACHE_BD,
    LEITORES_LIMITE_ENTRADA_IP=5,
    LEITORES_LIMITE_ENTRADA_IP_JANELA=600,
    LEITORES_LIMITE_ENTRADA_CONTA=50,
    LEITORES_LIMITE_ENTRADA_CONTA_JANELA=900,
)
class CachePartilhadoTests(TestCase):
    """Dois «workers»: cada um com a sua instância do backend e o seu cliente."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        call_command("createcachetable", verbosity=0)

    def entrar(self, cliente, ip="10.0.0.1"):
        return cliente.post(
            reverse("leitores:entrar"),
            {"username": "x@b.com", "password": "errada"},
            REMOTE_ADDR=ip,
        )

    def alternar(self, worker_a, worker_b):
        """5 tentativas pelo worker A, a 6.ª pelo B (mesmo IP)."""
        with mock.patch.object(limite, "cache", worker_a):
            cliente_a = Client()
            for _ in range(5):
                self.assertEqual(self.entrar(cliente_a).status_code, 200)
        with mock.patch.object(limite, "cache", worker_b):
            return self.entrar(Client())

    def test_limite_de_ip_dispara_entre_workers_na_bd(self):
        worker_a = DatabaseCache(TABELA, {})
        worker_b = DatabaseCache(TABELA, {})
        self.assertIsNot(worker_a, worker_b)
        r = self.alternar(worker_a, worker_b)
        self.assertEqual(r.status_code, 429)
        self.assertGreater(int(r["Retry-After"]), 0)

    def test_controlo_locmem_nao_partilha(self):
        # O que havia antes: cada worker com o seu LocMem, o 6.º passa.
        worker_a = LocMemCache("worker-a", {})
        worker_b = LocMemCache("worker-b", {})
        self.assertEqual(self.alternar(worker_a, worker_b).status_code, 200)

    def test_limite_usa_o_cache_default_da_bd(self):
        self.assertIsInstance(caches["default"], DatabaseCache)
        r = None
        for _ in range(6):
            r = self.entrar(Client())
        self.assertEqual(r.status_code, 429)


class SettingsTests(SimpleTestCase):
    def test_base_usa_databasecache_e_test_usa_locmem(self):
        from config.settings import base

        self.assertEqual(
            base.CACHES["default"]["BACKEND"],
            "django.core.cache.backends.db.DatabaseCache",
        )
        self.assertEqual(base.CACHES["default"]["LOCATION"], TABELA)
        self.assertEqual(
            settings.CACHES["default"]["BACKEND"],
            "django.core.cache.backends.locmem.LocMemCache",
        )


@override_settings(CACHES=CACHE_BD)
class MigrationCriaTabelaTests(TransactionTestCase):
    def test_migrate_cria_a_tabela_do_cache(self):
        # Nos testes o cache é LocMem, por isso o migrate inicial não a criou;
        # e apaga-se por segurança, para ser a migration a criá-la aqui.
        with connection.cursor() as cursor:
            cursor.execute(f"DROP TABLE IF EXISTS {TABELA}")
        self.assertNotIn(TABELA, connection.introspection.table_names())
        call_command("migrate", "leitores", "0002", verbosity=0)
        call_command("migrate", "leitores", "0003", verbosity=0)
        self.assertIn(TABELA, connection.introspection.table_names())
        # Idempotente: correr de novo não falha.
        call_command("migrate", "leitores", "0002", verbosity=0)
        call_command("migrate", "leitores", verbosity=0)
        self.assertIn(TABELA, connection.introspection.table_names())
