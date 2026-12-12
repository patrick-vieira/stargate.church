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

    def test_cadastro_recusa_email_maior_que_username_sem_criar_conta(self):
        limite = User._meta.get_field(User.USERNAME_FIELD).max_length
        email = "a" * 64 + "@" + "b" * 40 + "." + "c" * (limite - 109) + ".com"
        resposta = self.client.post(
            reverse("leitores:criar"),
            {"email": email, "senha": "Uma-senha-forte-91"},
        )
        self.assertContains(
            resposta, f"Use um e-mail com no máximo {limite} caracteres."
        )
        self.assertFalse(User.objects.exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_criar_conta_entra_logo(self):
        r = self.client.post(
            reverse("leitores:criar"),
            {"email": "Ana@Exemplo.com", "senha": "uma-senha-forte-91"},
        )
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)
        user = User.objects.get(email="ana@exemplo.com")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_cadastro_e_login_usam_a_mesma_senha_com_espacos(self):
        email, senha = "espacos@exemplo.com", "  Uma-senha-forte-91  "
        resposta = self.client.post(
            reverse("leitores:criar"), {"email": email, "senha": senha}
        )
        self.assertRedirects(
            resposta, reverse("core:home"), fetch_redirect_response=False
        )
        self.client.post(reverse("leitores:sair"))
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

    def test_criar_recusa_senha_fraca_e_email_repetido(self):
        r = self.client.post(
            reverse("leitores:criar"), {"email": "a@b.com", "senha": "12345678"}
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.exists())
        User.objects.create_user("a@b.com", "a@b.com", "uma-senha-forte-91")
        r = self.client.post(
            reverse("leitores:criar"),
            {"email": "A@b.com", "senha": "outra-senha-forte-7"},
        )
        self.assertContains(r, "Já existe uma conta")
        self.assertContains(r, 'for="id_email"')
        self.assertContains(r, 'aria-describedby="erro-email"')

    def test_cadastro_com_identidade_nfkc_repetida_exibe_erro_sem_500(self):
        User.objects.create_user("leitor@ffi.example", password="Uma-senha-forte-91")
        try:
            with transaction.atomic():
                resposta = self.client.post(
                    reverse("leitores:criar"),
                    {"email": "leitor@ﬃ.example", "senha": "Outra-senha-forte-92"},
                )
        except IntegrityError:
            self.fail("O cadastro tentou gravar uma identidade NFKC já existente.")
        self.assertContains(resposta, "Já existe uma conta com este e-mail.")
        self.assertContains(resposta, 'aria-describedby="erro-email"')
        self.assertEqual(User.objects.count(), 1)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_cadastro_unicode_distinto_continua_criando_conta(self):
        User.objects.create_user("leitor@ffi.example", password="Uma-senha-forte-91")
        resposta = self.client.post(
            reverse("leitores:criar"),
            {"email": "outra@ﬃ.example", "senha": "Outra-senha-forte-92"},
        )
        self.assertRedirects(resposta, reverse("core:home"))
        user = User.objects.get(username="outra@ffi.example")
        self.assertEqual(user.email, "outra@ﬃ.example")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertEqual(User.objects.count(), 2)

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

    def test_criar_conta_duplicada_email_nao_normalizado(self):
        # A criação recusa duplicados normalizando o e-mail
        # (testado em `test_criar_recusa_senha_fraca_e_email_repetido`),
        # mas certificamos que o input sujo e o guardado sujo
        # conflitam e não cria segunda conta.
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-91"
        )
        r = self.client.post(
            reverse("leitores:criar"),
            {"email": " LEITOR@example.COM ", "senha": "senha-forte-91"},
        )
        self.assertContains(r, "Já existe uma conta")
        self.assertEqual(User.objects.count(), 1)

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

    def test_criar_sendo_autenticado_redireciona(self):
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-123"
        )
        self.client.login(username="leitor@example.com", password="senha-forte-123")
        r = self.client.get(reverse("leitores:criar"))
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)

    def test_sair_por_get_nao_termina_sessao(self):
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-123"
        )
        self.client.login(username="leitor@example.com", password="senha-forte-123")
        r = self.client.get(reverse("leitores:sair"))
        self.assertEqual(r.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_autenticado_acede_login_e_criar(self):
        User.objects.create_user(
            "leitor@example.com", "leitor@example.com", "senha-forte-91"
        )
        self.client.login(username="leitor@example.com", password="senha-forte-91")
        r = self.client.get(reverse("leitores:entrar"))
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)
        r = self.client.get(reverse("leitores:criar"))
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)

    def test_csrf_no_login_e_criar(self):
        c = Client(enforce_csrf_checks=True)
        r = c.post(
            reverse("leitores:entrar"),
            {"username": "leitor@example.com", "password": "senha-forte-91"},
        )
        self.assertEqual(r.status_code, 403)
        r = c.post(
            reverse("leitores:criar"),
            {"email": "leitor@example.com", "senha": "senha-forte-91"},
        )
        self.assertEqual(r.status_code, 403)

    def test_criar_com_post_valido_autentica_e_vai_a_home(self):
        """Um POST válido deve criar a conta e redireccionar para core:home."""
        r = self.client.post(
            reverse("leitores:criar"),
            {"email": "novo.leitor@example.com", "senha": "Senha-forte-1234"},
        )
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)
        self.assertTrue(User.objects.filter(email="novo.leitor@example.com").exists())
        self.assertIn("_auth_user_id", self.client.session)

    def test_csrf_sem_token_no_post_de_criar(self):
        cliente_com_csrf = Client(enforce_csrf_checks=True)
        r = cliente_com_csrf.post(
            reverse("leitores:criar"),
            {"email": "leitor@example.com", "senha": "senha-forte-123"},
        )
        self.assertEqual(r.status_code, 403)
