"""STAR-8: o docker-compose.portainer.yml e o healthcheck do web em /saude/."""

import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, override_settings

COMPOSE = Path(settings.BASE_DIR) / "docker-compose.portainer.yml"
IMAGEM = "harbor.patrick.bet/ak-system/stargate:${TAG"
OBRIGATORIAS = ("DJANGO_ALLOWED_HOSTS", "DJANGO_SECRET_KEY", "POSTGRES_PASSWORD", "TAG")


def blocos_de_servico(texto):
    """{nome: texto do serviço}, lido por indentação (sem depender do PyYAML)."""
    servicos = texto.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0]
    partes = re.split(r"^  ([a-z]+):\n", servicos, flags=re.M)
    return dict(zip(partes[1::2], partes[2::2], strict=True))


class ComposePortainerTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.texto = COMPOSE.read_text(encoding="utf-8")
        cls.servicos = blocos_de_servico(cls.texto)

    def test_tres_servicos(self):
        self.assertEqual(set(self.servicos), {"db", "migrate", "web"})

    def test_build_sha_do_ambiente_partilhado_usa_tag(self):
        ambiente = self.texto.split("x-stargate-env: &stargate-env\n", 1)[1].split(
            "\nservices:\n", 1
        )[0]
        self.assertRegex(ambiente, r"(?m)^  BUILD_SHA: \$\{TAG\}$")

    def test_imagem_do_harbor_no_web_e_no_migrate(self):
        for nome in ("web", "migrate"):
            self.assertIn(f"image: {IMAGEM}:?", self.servicos[nome], nome)

    def test_db_postgres_17_com_healthcheck(self):
        db = self.servicos["db"]
        self.assertIn("image: postgres:17", db)
        self.assertIn("healthcheck:", db)
        self.assertIn("pg_isready", db)

    def test_web_tem_healthcheck_em_saude(self):
        web = self.servicos["web"]
        self.assertIn("healthcheck:", web)
        self.assertIn("http://127.0.0.1:8000/saude/", web)
        self.assertIn("'X-Forwarded-Proto': 'https'", web)
        self.assertIn("'Host': h", web)
        for linha in (
            "interval: 30s",
            "timeout: 5s",
            "retries: 3",
            "start_period: 20s",
        ):
            self.assertIn(linha, web)

    def test_web_espera_db_e_migrate(self):
        web = self.servicos["web"]
        self.assertIn("condition: service_healthy", web)
        self.assertIn("condition: service_completed_successfully", web)
        self.assertIn('"${STARGATE_PORT:-8420}:8000"', web)

    def test_migrate_corre_uma_vez(self):
        migrate = self.servicos["migrate"]
        self.assertIn('["python", "manage.py", "migrate", "--noinput"]', migrate)
        self.assertIn('restart: "no"', migrate)

    def test_obrigatorias_falham_alto(self):
        for nome in OBRIGATORIAS:
            self.assertRegex(self.texto, r"\$\{" + nome + r":\?", nome)

    def test_sem_build_nem_bind_mount_nem_lan(self):
        self.assertNotRegex(self.texto, r"^\s*build:", "build:")
        self.assertNotIn("192.168.", self.texto)
        self.assertNotRegex(self.texto, r"^\s*-\s*\.{1,2}/", "bind mount do código")

    def test_sem_valores_de_segredo(self):
        # Cada segredo só aparece como ${VAR:?…}, nunca com valor literal.
        for nome in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD"):
            for valor in re.findall(rf"^\s*{nome}:\s*(.+)$", self.texto, flags=re.M):
                self.assertTrue(valor.startswith("${" + nome + ":?"), valor)
        self.assertNotRegex(self.texto, r"postgres://[^$\s]+:[^$\s]+@")


@override_settings(
    ALLOWED_HOSTS=["exemplo.test"],
    SECURE_SSL_REDIRECT=True,
    SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
)
class HealthcheckSaudeTests(SimpleTestCase):
    """O pedido do healthcheck (Host certo + X-Forwarded-Proto) dá 200 como no prod."""

    def test_com_host_e_proto_da_200(self):
        r = self.client.get(
            "/saude/", HTTP_HOST="exemplo.test", HTTP_X_FORWARDED_PROTO="https"
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok", "feito_por": "Runner 3.0"})

    def test_host_127_e_recusado(self):
        r = self.client.get(
            "/saude/", HTTP_HOST="127.0.0.1:8000", HTTP_X_FORWARDED_PROTO="https"
        )
        self.assertEqual(r.status_code, 400)

    def test_sem_proto_redirecciona(self):
        r = self.client.get("/saude/", HTTP_HOST="exemplo.test")
        self.assertEqual(r.status_code, 301)
