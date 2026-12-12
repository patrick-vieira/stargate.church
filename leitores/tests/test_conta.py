from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

User = get_user_model()


class ContaTests(TestCase):
    def setUp(self):
        # O limite de tentativas (leitores/limite.py) guarda contadores no cache.
        cache.clear()

    def test_login_preserva_espacos_na_senha(self):
        email, senha = "espacos@exemplo.com", "  Uma-senha-forte-91  "
        User.objects.create_user(email, email, senha)
        resposta = self.client.post(
            reverse("leitores:entrar"), {"username": email, "password": senha}
        )
        self.assertRedirects(
            resposta, reverse("core:home"), fetch_redirect_response=False
        )
        self.assertIn("_auth_user_id", self.client.session)
        self.client.post(reverse("leitores:sair"))
        resposta = self.client.post(
            reverse("leitores:entrar"),
            {"username": email, "password": senha.strip()},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(resposta, "E-mail ou senha incorretos.")

    def test_entrar_e_sair(self):
        User.objects.create_user("a@b.com", "a@b.com", "uma-senha-forte-91")
        r = self.client.post(
            reverse("leitores:entrar"),
            {"username": "a@b.com", "password": "uma-senha-forte-91"},
        )
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get(reverse("leitores:sair")).status_code, 405)
        self.client.post(reverse("leitores:sair"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_entrar_com_senha_errada(self):
        User.objects.create_user("a@b.com", "a@b.com", "uma-senha-forte-91")
        r = self.client.post(
            reverse("leitores:entrar"), {"username": "a@b.com", "password": "errada"}
        )
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(r, 'for="id_username"')
        self.assertContains(r, 'autocomplete="username"')
        self.assertContains(r, "E-mail ou senha incorretos.")
        self.assertNotContains(r, "usuário")

    def test_entrar_traz_a_base_da_luz(self):
        r = self.client.get(reverse("leitores:entrar"))
        self.assertContains(r, "css/luz.css")
        self.assertContains(r, "js/luz.js")

    def test_cabecalho_muda_com_o_login(self):
        self.assertContains(self.client.get(reverse("core:home")), "Entrar")
        User.objects.create_user("a@b.com", "a@b.com", "uma-senha-forte-91")
        self.client.login(username="a@b.com", password="uma-senha-forte-91")
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "a@b.com")
        self.assertContains(r, "Sair")

    def test_next_valido_e_invalido(self):
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-91"
        )
        r = self.client.post(
            reverse("leitores:entrar") + "?next=/interno/",
            {"username": "leitor@example.com", "password": "senha-forte-91"},
        )
        self.assertRedirects(r, "/interno/", fetch_redirect_response=False)

        self.client.logout()
        r = self.client.post(
            reverse("leitores:entrar") + "?next=https://mal.example/",
            {"username": "leitor@example.com", "password": "senha-forte-91"},
        )
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)

    def test_sair_apenas_post_nao_termina_sessao(self):
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-91"
        )
        self.client.login(username="leitor@example.com", password="senha-forte-91")
        r = self.client.get(reverse("leitores:sair"))
        self.assertEqual(r.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_entrar_com_next_interno(self):
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-123"
        )
        r = self.client.post(
            f"{reverse('leitores:entrar')}?next=/saude/",
            {"username": "leitor@example.com", "password": "senha-forte-123"},
        )
        self.assertRedirects(r, "/saude/", fetch_redirect_response=False)

    def test_entrar_com_next_externo_ignorado(self):
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-123"
        )
        r = self.client.post(
            f"{reverse('leitores:entrar')}?next=http://malicioso.com",
            {"username": "leitor@example.com", "password": "senha-forte-123"},
        )
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)

    def test_entrar_sendo_autenticado_redireciona(self):
        """Autenticado deve ser redirecionado ao acessar /conta/entrar/."""
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-123"
        )
        self.client.login(username="leitor@example.com", password="senha-forte-123")
        r = self.client.get(reverse("leitores:entrar"))
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)

    def test_sair_por_get_nao_termina_sessao(self):
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-123"
        )
        self.client.login(username="leitor@example.com", password="senha-forte-123")
        r = self.client.get(reverse("leitores:sair"))
        self.assertEqual(r.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_csrf_no_login(self):
        c = Client(enforce_csrf_checks=True)
        r = c.post(
            reverse("leitores:entrar"),
            {"username": "leitor@example.com", "password": "senha-forte-91"},
        )
        self.assertEqual(r.status_code, 403)

    def test_cadastro_fechado_para_visitante_e_conta_existente(self):
        url = reverse("leitores:criar")
        conta = User.objects.create_user("leitor@example.com")
        for usuario in (None, conta):
            if usuario:
                self.client.force_login(usuario)
            with self.subTest(autenticado=bool(usuario)):
                self.assertEqual(self.client.get(url).status_code, 404)
                resposta = self.client.post(
                    url, {"email": "novo@example.com", "senha": "Senha-forte-1234"}
                )
                self.assertEqual(resposta.status_code, 404)
        self.assertFalse(User.objects.filter(username="novo@example.com").exists())
