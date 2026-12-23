import csv
import io
import uuid

from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from newsletter.admin import InscricaoAdmin
from newsletter.forms import CONSENTIMENTO
from newsletter.models import Inscricao
from newsletter.views import SESSAO_TOKEN

OBRIGADO = (
    "Inscrição guardada. A newsletter ainda não começou: ainda não enviamos "
    "e-mails, nem de confirmação; avisamos quando a primeira edição sair."
)


class Base(TestCase):
    def setUp(self):
        cache.clear()

    def inscrever(self, email="Ana@Exemplo.test ", ip="10.0.0.1", **dados):
        dados = {"email": email, "consentimento": "on", "origem": "/", **dados}
        return self.client.post(reverse("newsletter:inscrever"), dados, REMOTE_ADDR=ip)


class InscreverTests(Base):
    def test_inscricao_valida_grava_e_redireciona_303(self):
        r = self.inscrever()
        self.assertEqual(r.status_code, 303)
        self.assertEqual(r["Location"], reverse("newsletter:obrigado"))
        inscricao = Inscricao.objects.get()
        self.assertEqual(inscricao.email, "ana@exemplo.test")
        self.assertIsNone(inscricao.leitor)
        self.assertIsNotNone(inscricao.consentimento_em)
        self.assertEqual(inscricao.origem, "/")
        self.assertEqual(len(mail.outbox), 0)

    def test_obrigado_mostra_confirmacao_e_link_de_saida(self):
        self.inscrever()
        token = Inscricao.objects.get().token
        r = self.client.get(reverse("newsletter:obrigado"))
        self.assertContains(r, OBRIGADO)
        self.assertContains(r, reverse("newsletter:sair", args=[token]))

    def test_obrigado_sem_sessao_nao_mostra_link(self):
        r = self.client.get(reverse("newsletter:obrigado"))
        self.assertContains(r, OBRIGADO)
        self.assertNotContains(r, "/newsletter/sair/")

    def test_sem_consentimento_falha_com_alerta(self):
        r = self.inscrever(consentimento="")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Inscricao.objects.exists())
        self.assertContains(r, 'role="alert" id="erro-consentimento"')
        self.assertContains(
            r, "Marque a caixa para aceitar que guardemos o seu e-mail."
        )
        self.assertContains(r, 'aria-invalid="true"')

    def test_email_invalido_falha(self):
        r = self.inscrever(email="nao-e-email")
        self.assertContains(r, 'role="alert" id="erro-email"')
        self.assertFalse(Inscricao.objects.exists())

    def test_email_repetido_nao_duplica_e_da_a_mesma_resposta(self):
        primeira = self.inscrever(email="bia@exemplo.test")
        outro = Client()
        segunda = outro.post(
            reverse("newsletter:inscrever"),
            {"email": " BIA@exemplo.test", "consentimento": "on"},
        )
        self.assertEqual(Inscricao.objects.count(), 1)
        self.assertEqual(segunda.status_code, primeira.status_code)
        self.assertEqual(segunda["Location"], primeira["Location"])
        # O segundo pedido não recebe o link de saída de outra pessoa.
        self.assertNotIn(SESSAO_TOKEN, outro.session)
        pagina = outro.get(reverse("newsletter:obrigado"))
        self.assertContains(pagina, OBRIGADO)
        self.assertNotContains(pagina, "/newsletter/sair/")

    def test_quem_saiu_e_volta_tem_inscricao_nova_e_link_novo(self):
        self.inscrever(email="cai@exemplo.test")
        antigo = Inscricao.objects.get().token
        self.client.post(reverse("newsletter:sair", args=[antigo]))
        self.assertFalse(Inscricao.objects.exists())
        self.inscrever(email="cai@exemplo.test")
        novo = Inscricao.objects.get().token
        self.assertNotEqual(novo, antigo)
        self.assertEqual(self.client.session[SESSAO_TOKEN], str(novo))

    def test_honeypot_preenchido_nao_grava_mas_responde_igual(self):
        r = self.inscrever(site="http://spam.test")
        self.assertEqual(r.status_code, 303)
        self.assertEqual(r["Location"], reverse("newsletter:obrigado"))
        self.assertFalse(Inscricao.objects.exists())

    def test_origem_de_fora_e_ignorada(self):
        self.inscrever(origem="https://fora.test/")
        self.assertEqual(Inscricao.objects.get().origem, "")

    def test_csrf_ativo(self):
        cliente = Client(enforce_csrf_checks=True)
        r = cliente.post(
            reverse("newsletter:inscrever"),
            {"email": "d@exemplo.test", "consentimento": "on"},
        )
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Inscricao.objects.exists())

    def test_formulario_na_home_com_csrf_honeypot_e_consentimento(self):
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, 'id="assinar"')
        self.assertContains(r, "csrfmiddlewaretoken")
        self.assertContains(r, 'class="sg-mel" aria-hidden="true"')
        self.assertContains(
            r,
            CONSENTIMENTO,
        )
        self.assertContains(r, 'name="origem" value="/"')


class SairTests(Base):
    def setUp(self):
        super().setUp()
        self.inscricao = Inscricao.objects.create(
            email="eva@exemplo.test", consentimento_em="2026-12-01T10:00:00Z"
        )
        self.url = reverse("newsletter:sair", args=[self.inscricao.token])

    def test_get_mostra_confirmacao_sem_apagar(self):
        r = self.client.get(self.url)
        self.assertContains(r, "Sair da newsletter")
        self.assertContains(r, 'method="post"')
        self.assertTrue(Inscricao.objects.filter(pk=self.inscricao.pk).exists())

    def test_post_apaga_a_linha_e_o_link_deixa_de_servir(self):
        r = self.client.post(self.url)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(r["Location"], reverse("newsletter:saiu"))
        self.assertFalse(Inscricao.objects.filter(email="eva@exemplo.test").exists())
        self.assertContains(self.client.get(r["Location"]), "Você saiu da newsletter.")
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_sair_limpa_o_token_da_sessao(self):
        sessao = self.client.session
        sessao[SESSAO_TOKEN] = str(self.inscricao.token)
        sessao.save()
        self.client.post(self.url)
        self.assertNotIn(SESSAO_TOKEN, self.client.session)

    def test_token_invalido_404(self):
        url = reverse("newsletter:sair", args=[uuid.uuid4()])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(
            self.client.get("/newsletter/sair/nao-e-uuid/").status_code, 404
        )


@override_settings(NEWSLETTER_LIMITE_IP=5, NEWSLETTER_LIMITE_IP_JANELA=3600)
class LimiteTests(Base):
    def test_sexta_inscricao_do_mesmo_ip_da_429(self):
        for i in range(5):
            self.assertEqual(
                self.inscrever(email=f"p{i}@exemplo.test").status_code, 303
            )
        r = self.inscrever(email="p9@exemplo.test")
        self.assertEqual(r.status_code, 429)
        self.assertTemplateUsed(r, "newsletter/limite.html")
        self.assertGreater(int(r["Retry-After"]), 0)
        self.assertLessEqual(int(r["Retry-After"]), 3600)
        self.assertEqual(Inscricao.objects.count(), 5)
        # Outro IP segue livre.
        self.assertEqual(
            self.inscrever(email="q@exemplo.test", ip="10.0.0.2").status_code, 303
        )


class AdminTests(Base):
    def setUp(self):
        super().setUp()
        admin = get_user_model().objects.create_superuser(
            "admin", "admin@exemplo.test", "senha-ficticia-1"
        )
        self.client.force_login(admin)
        Inscricao.objects.create(
            email="f@exemplo.test", consentimento_em="2026-12-01T10:00:00Z"
        )
        Inscricao.objects.create(
            email="=g@exemplo.test",
            consentimento_em="2026-12-01T11:00:00Z",
        )

    def test_admin_registado_com_pesquisa(self):
        modelo_admin = site._registry[Inscricao]
        self.assertIsInstance(modelo_admin, InscricaoAdmin)
        url = reverse("admin:newsletter_inscricao_changelist")
        r = self.client.get(url, {"q": "f@exemplo"})
        self.assertContains(r, "f@exemplo.test")
        self.assertNotContains(r, "=g@exemplo.test")

    def test_exportar_csv_so_email_e_datas(self):
        r = self.client.post(
            reverse("admin:newsletter_inscricao_changelist"),
            {
                "action": "exportar_csv",
                "_selected_action": list(
                    Inscricao.objects.values_list("pk", flat=True)
                ),
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("text/csv"))
        self.assertIn("attachment;", r["Content-Disposition"])
        linhas = list(csv.reader(io.StringIO(r.content.decode())))
        self.assertEqual(linhas[0], ["email", "criada_em", "consentimento_em"])
        self.assertEqual(len(linhas), 3)
        self.assertEqual({len(linha) for linha in linhas}, {3})
        emails = {linha[0] for linha in linhas[1:]}
        self.assertEqual(emails, {"f@exemplo.test", "'=g@exemplo.test"})
        self.assertNotIn(str(Inscricao.objects.first().token), r.content.decode())
