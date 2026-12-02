from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from leitores import limite

User = get_user_model()

AVISO = (
    "Muitas tentativas seguidas. Respire fundo e tente de novo daqui a alguns minutos."
)
SENHA = "uma-senha-forte-91"


class Base(TestCase):
    def setUp(self):
        cache.clear()

    def entrar(self, email, senha, ip="10.0.0.1", **extra):
        return self.client.post(
            reverse("leitores:entrar"),
            {"username": email, "password": senha},
            REMOTE_ADDR=ip,
            **extra,
        )

    def criar(self, email, ip="10.0.0.1", **extra):
        return self.client.post(
            reverse("leitores:criar"),
            {"email": email, "senha": SENHA},
            REMOTE_ADDR=ip,
            **extra,
        )

    def assert_429(self, r):
        self.assertEqual(r.status_code, 429)
        self.assertTemplateUsed(r, "leitores/limite.html")
        self.assertTemplateUsed(r, "noticias/base.html")
        self.assertContains(r, AVISO, status_code=429)
        self.assertGreater(int(r["Retry-After"]), 0)


@override_settings(
    LEITORES_LIMITE_ENTRADA_IP=5,
    LEITORES_LIMITE_ENTRADA_IP_JANELA=600,
    LEITORES_LIMITE_ENTRADA_CONTA=50,
    LEITORES_LIMITE_ENTRADA_CONTA_JANELA=900,
)
class EntradaPorIpTests(Base):
    def test_sexto_post_do_mesmo_ip_da_429(self):
        for i in range(5):
            r = self.entrar(f"x{i}@b.com", "errada")
            self.assertEqual(r.status_code, 200)
        r = self.entrar("x9@b.com", "errada")
        self.assert_429(r)
        self.assertLessEqual(int(r["Retry-After"]), 600)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_429_nao_diz_se_a_senha_esta_certa(self):
        User.objects.create_user("a@b.com", "a@b.com", SENHA)
        for _ in range(5):
            self.entrar("a@b.com", "errada")
        with mock.patch("django.contrib.auth.forms.authenticate") as autenticar:
            certa = self.entrar("a@b.com", SENHA)
            errada = self.entrar("a@b.com", "errada")
        autenticar.assert_not_called()
        self.assert_429(certa)
        self.assert_429(errada)
        self.assertNotContains(certa, "E-mail ou senha incorretos", status_code=429)
        self.assertNotContains(certa, 'name="password"', status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_get_nao_conta(self):
        for _ in range(10):
            self.assertEqual(
                self.client.get(reverse("leitores:entrar")).status_code, 200
            )
        self.assertEqual(self.entrar("a@b.com", "errada").status_code, 200)

    def test_ips_diferentes_sao_independentes(self):
        for _ in range(5):
            self.entrar("a@b.com", "errada", ip="10.0.0.1")
        self.assert_429(self.entrar("a@b.com", "errada", ip="10.0.0.1"))
        self.assertEqual(
            self.entrar("c@d.com", "errada", ip="10.0.0.2").status_code, 200
        )

    def test_x_forwarded_for_ignorado_por_defeito(self):
        for i in range(5):
            self.entrar("a@b.com", "errada", HTTP_X_FORWARDED_FOR=f"203.0.113.{i}")
        r = self.entrar("a@b.com", "errada", HTTP_X_FORWARDED_FOR="203.0.113.99")
        self.assert_429(r)

    @override_settings(LEITORES_LIMITE_PROXIES_CONFIAVEIS=1)
    def test_x_forwarded_for_com_proxy_confiavel(self):
        for _ in range(5):
            self.entrar(
                "a@b.com", "errada", HTTP_X_FORWARDED_FOR="1.1.1.1, 203.0.113.7"
            )
        self.assert_429(
            self.entrar(
                "a@b.com", "errada", HTTP_X_FORWARDED_FOR="9.9.9.9, 203.0.113.7"
            )
        )
        # Mesmo proxy (REMOTE_ADDR), outro cliente: contador próprio.
        r = self.entrar("a@b.com", "errada", HTTP_X_FORWARDED_FOR="203.0.113.8")
        self.assertEqual(r.status_code, 200)

    def test_janela_passa_e_volta_a_deixar(self):
        for _ in range(5):
            self.entrar("a@b.com", "errada")
        self.assert_429(self.entrar("a@b.com", "errada"))
        depois = limite._agora() + 601
        with mock.patch.object(limite, "_agora", return_value=depois):
            self.assertEqual(self.entrar("a@b.com", "errada").status_code, 200)


@override_settings(
    LEITORES_LIMITE_ENTRADA_IP=100,
    LEITORES_LIMITE_ENTRADA_CONTA=5,
    LEITORES_LIMITE_ENTRADA_CONTA_JANELA=900,
)
class EntradaPorContaTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("a@b.com", "a@b.com", SENHA)

    def test_cinco_falhas_bloqueiam_a_conta_em_qualquer_ip(self):
        for i in range(5):
            self.assertEqual(
                self.entrar("a@b.com", "errada", ip=f"10.0.1.{i}").status_code, 200
            )
        r = self.entrar(" A@B.com ", SENHA, ip="10.0.2.1")
        self.assert_429(r)
        self.assertLessEqual(int(r["Retry-After"]), 900)
        self.assertNotIn("_auth_user_id", self.client.session)
        # Outra conta, mesmo IP: segue.
        self.assertEqual(
            self.entrar("c@d.com", "errada", ip="10.0.2.1").status_code, 200
        )

    def test_entrada_certa_limpa_as_falhas(self):
        for _ in range(4):
            self.entrar("a@b.com", "errada")
        r = self.entrar("a@b.com", SENHA)
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)
        self.client.logout()
        for _ in range(4):
            self.assertEqual(self.entrar("a@b.com", "errada").status_code, 200)
        r = self.entrar("a@b.com", SENHA)
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)

    def test_sem_limpeza_a_quinta_falha_bloqueia(self):
        for _ in range(5):
            self.entrar("a@b.com", "errada")
        self.assert_429(self.entrar("a@b.com", SENHA))


@override_settings(
    LEITORES_LIMITE_CADASTRO_IP=3, LEITORES_LIMITE_CADASTRO_IP_JANELA=3600
)
class CadastroPorIpTests(Base):
    def test_quarta_conta_do_mesmo_ip_da_429(self):
        for i in range(3):
            r = self.criar(f"n{i}@b.com")
            self.assertEqual(r.status_code, 302)
            self.client.logout()
        r = self.criar("n9@b.com")
        self.assert_429(r)
        self.assertLessEqual(int(r["Retry-After"]), 3600)
        self.assertFalse(User.objects.filter(email="n9@b.com").exists())
        self.assertEqual(User.objects.count(), 3)

    def test_get_nao_conta(self):
        for _ in range(10):
            self.assertEqual(
                self.client.get(reverse("leitores:criar")).status_code, 200
            )
        self.assertEqual(self.criar("n@b.com").status_code, 302)

    def test_post_invalido_nao_gasta_conta(self):
        for _ in range(5):
            r = self.client.post(
                reverse("leitores:criar"),
                {"email": "x", "senha": "1"},
                REMOTE_ADDR="10.0.0.1",
            )
            self.assertEqual(r.status_code, 200)
        self.assertEqual(self.criar("n@b.com").status_code, 302)

    def test_ips_diferentes_sao_independentes(self):
        for i in range(3):
            self.criar(f"n{i}@b.com", ip="10.0.0.1")
            self.client.logout()
        self.assert_429(self.criar("n8@b.com", ip="10.0.0.1"))
        self.assertEqual(self.criar("n9@b.com", ip="10.0.0.2").status_code, 302)

    def test_x_forwarded_for_ignorado_por_defeito(self):
        for i in range(3):
            self.criar(f"n{i}@b.com", HTTP_X_FORWARDED_FOR=f"203.0.113.{i}")
            self.client.logout()
        self.assert_429(self.criar("n9@b.com", HTTP_X_FORWARDED_FOR="203.0.113.99"))


@override_settings(
    LEITORES_LIMITE_CADASTRO_IP=3,
    LEITORES_LIMITE_CADASTRO_TENTATIVAS_IP=20,
    LEITORES_LIMITE_CADASTRO_TENTATIVAS_JANELA=3600,
)
class CadastroTentativasTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("existe@b.com", "existe@b.com", SENHA)

    def criar_existente(self, ip="10.0.0.1"):
        return self.client.post(
            reverse("leitores:criar"),
            {"email": "existe@b.com", "senha": SENHA},
            REMOTE_ADDR=ip,
        )

    def test_vigesimo_primeiro_post_invalido_da_429(self):
        for _ in range(20):
            r = self.criar_existente()
            self.assertContains(r, "Já existe uma conta")
        with mock.patch("leitores.views.CriarContaForm") as form:
            r = self.criar_existente()
        form.assert_not_called()  # decidido antes de validar o form
        self.assert_429(r)
        self.assertNotContains(r, "Já existe uma conta", status_code=429)
        self.assertLessEqual(int(r["Retry-After"]), 3600)
        # Nem um POST válido passa enquanto dura a janela.
        self.assert_429(self.criar("novo@b.com"))
        self.assertFalse(User.objects.filter(email="novo@b.com").exists())

    def test_ips_diferentes_sao_independentes(self):
        for _ in range(20):
            self.criar_existente(ip="10.0.0.1")
        self.assert_429(self.criar_existente(ip="10.0.0.1"))
        r = self.criar_existente(ip="10.0.0.2")
        self.assertContains(r, "Já existe uma conta")

    def test_get_nao_conta(self):
        for _ in range(25):
            self.client.get(reverse("leitores:criar"), REMOTE_ADDR="10.0.0.1")
        self.assertContains(self.criar_existente(), "Já existe uma conta")


class ServicoTests(Base):
    def setUp(self):
        super().setUp()
        self.rf = RequestFactory()

    def test_defaults_das_settings(self):
        self.assertEqual(limite.regra("entrada_ip"), limite.Regra("entrada_ip", 5, 600))
        self.assertEqual(
            limite.regra("entrada_conta"), limite.Regra("entrada_conta", 5, 900)
        )
        self.assertEqual(
            limite.regra("cadastro_ip"), limite.Regra("cadastro_ip", 3, 3600)
        )
        self.assertEqual(
            limite.regra("cadastro_tentativas_ip"),
            limite.Regra("cadastro_tentativas_ip", 20, 3600),
        )

    def test_regra_desconhecida(self):
        with self.assertRaises(ValueError):
            limite.regra("x")

    def test_ip_do_pedido(self):
        r = self.rf.post("/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="1.2.3.4")
        self.assertEqual(limite.ip_do_pedido(r), "10.0.0.1")
        with override_settings(LEITORES_LIMITE_PROXIES_CONFIAVEIS=2):
            r = self.rf.post(
                "/",
                REMOTE_ADDR="10.0.0.1",
                HTTP_X_FORWARDED_FOR="6.6.6.6, 1.2.3.4, 10.0.0.9",
            )
            self.assertEqual(limite.ip_do_pedido(r), "1.2.3.4")
            # Cadeia mais curta que os proxies declarados: não se confia nela.
            r = self.rf.post(
                "/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="1.2.3.4"
            )
            self.assertEqual(limite.ip_do_pedido(r), "10.0.0.1")

    def test_chave_nao_guarda_o_email_em_claro(self):
        r = limite.regra("entrada_conta")
        self.assertNotIn("a@b.com", limite._chave(r, "a@b.com"))

    def test_identificador_vazio_nao_conta(self):
        r = limite.Regra("t", 1, 60)
        limite.contar(r, "")
        self.assertEqual(limite.espera(r, ""), 0)
