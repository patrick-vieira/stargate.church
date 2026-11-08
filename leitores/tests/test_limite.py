from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from leitores import limite

User = get_user_model()
SENHA = "uma-senha-forte-91"


@override_settings(
    STARGATE_LIMITE_POR_IP=3,
    STARGATE_LIMITE_POR_CONTA=2,
    STARGATE_LIMITE_JANELA=900,
    STARGATE_LIMITE_CONFIAR_XFF=False,
)
class LimiteTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _entrar(self, email="a@b.com", senha="errada", **extra):
        return self.client.post(
            reverse("leitores:entrar"), {"username": email, "password": senha}, **extra
        )

    def test_entrar_limite_por_conta_da_429_com_aviso(self):
        codigos = [self._entrar().status_code for _ in range(3)]
        self.assertEqual(codigos, [200, 200, 429])
        r = self._entrar()
        self.assertContains(r, "Muitas tentativas", status_code=429)
        self.assertContains(r, 'role="alert"', status_code=429)

    def test_entrar_limite_por_ip_com_contas_diferentes(self):
        codigos = [self._entrar(email=f"u{i}@b.com").status_code for i in range(4)]
        self.assertEqual(codigos, [200, 200, 200, 429])

    def test_criar_limite_e_429_sem_criar_conta(self):
        codigos = []
        for _ in range(3):
            r = self.client.post(
                reverse("leitores:criar"), {"email": "x@b.com", "senha": "12345678"}
            )
            codigos.append(r.status_code)
        self.assertEqual(codigos, [200, 200, 429])
        r = self.client.post(
            reverse("leitores:criar"), {"email": "x@b.com", "senha": SENHA}
        )
        self.assertContains(r, "Muitas tentativas", status_code=429)
        self.assertFalse(User.objects.exists())

    def test_reabre_depois_da_janela(self):
        for _ in range(3):
            self._entrar()
        self.assertEqual(self._entrar().status_code, 429)
        cache.clear()  # a janela expirou
        self.assertEqual(self._entrar().status_code, 200)

    def test_login_certo_dentro_do_limite_passa(self):
        User.objects.create_user("a@b.com", "a@b.com", SENHA)
        self._entrar(senha="errada")
        r = self._entrar(senha=SENHA)
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)

    def test_429_do_entrar_nao_autentica_e_nao_distingue_senha(self):
        User.objects.create_user("a@b.com", "a@b.com", SENHA)
        for _ in range(2):
            self._entrar(senha="errada")
        with mock.patch("django.contrib.auth.forms.authenticate") as auth:
            certa = self._entrar(senha=SENHA)
            errada = self._entrar(senha="errada")
        auth.assert_not_called()
        for r in (certa, errada):
            self.assertEqual(r.status_code, 429)
            self.assertNotContains(r, "erro-geral", status_code=429)
            self.assertContains(r, "Muitas tentativas", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_get_nao_gasta_limite(self):
        for _ in range(5):
            self.assertEqual(
                self.client.get(reverse("leitores:entrar")).status_code, 200
            )

    def test_xff_ignorado_por_defeito(self):
        for i in range(3):
            self._entrar(email=f"u{i}@b.com", HTTP_X_FORWARDED_FOR=f"9.9.9.{i}")
        r = self._entrar(email="z@b.com", HTTP_X_FORWARDED_FOR="9.9.9.99")
        self.assertEqual(r.status_code, 429)

    @override_settings(STARGATE_LIMITE_CONFIAR_XFF=True)
    def test_xff_conta_so_com_o_setting(self):
        for i in range(3):
            self._entrar(email=f"u{i}@b.com", HTTP_X_FORWARDED_FOR="9.9.9.1")
        self.assertEqual(
            self._entrar(email="z@b.com", HTTP_X_FORWARDED_FOR="9.9.9.1").status_code,
            429,
        )
        self.assertEqual(
            self._entrar(email="z@b.com", HTTP_X_FORWARDED_FOR="9.9.9.2").status_code,
            200,
        )

    def test_ip_do_pedido_usa_remote_addr(self):
        class R:
            META = {"REMOTE_ADDR": "1.2.3.4", "HTTP_X_FORWARDED_FOR": "8.8.8.8"}

        self.assertEqual(limite.ip_do_pedido(R()), "1.2.3.4")
