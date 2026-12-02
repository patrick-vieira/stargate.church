"""Apagar de verdade: a conta, um comentário próprio e a inscrição na newsletter."""

import datetime

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core.models import VotoPlacar
from core.tests.test_acessibilidade import EstruturaAcessivelMixin
from leitores.models import UsoDiario
from newsletter.models import Inscricao
from newsletter.views import SESSAO_TOKEN
from noticias.models import Comentario
from noticias.tests.util import criar_artigo

User = get_user_model()
SENHA = "uma-senha-forte-91"
EMAIL = "leitor@exemplo.org"
OUTRO = "outro@exemplo.org"


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.artigo = criar_artigo()
        self.user = User.objects.create_user(EMAIL, EMAIL, SENHA)
        self.outro = User.objects.create_user(OUTRO, OUTRO, SENHA)
        self.client.login(username=EMAIL, password=SENHA)

    def comentario(self, autor=None, texto="Ótima matéria."):
        return Comentario.objects.create(
            artigo=self.artigo, autor=autor or self.user, nome="Maria", texto=texto
        )


class ApagarContaTests(Base):
    url = reverse("leitores:apagar")

    def dados_ligados(self, user):
        self.comentario(autor=user)
        VotoPlacar.objects.create(
            utilizador=user, obra="obra-1", proximidade=3, preocupacao=2
        )
        UsoDiario.objects.create(
            utilizador=user,
            dia=datetime.date(2026, 12, 2),
            tipo=UsoDiario.VOTO,
            quantidade=1,
        )
        Inscricao.objects.create(
            email=user.email, consentimento_em="2026-12-01T10:00:00Z", leitor=user
        )

    def test_anonimo_vai_para_login(self):
        self.client.logout()
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("leitores:entrar"), r["Location"])
        r = self.client.post(self.url, {"senha": SENHA})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_get_mostra_o_que_sai_e_pede_a_senha(self):
        self.dados_ligados(self.user)
        r = self.client.get(self.url)
        self.assertContains(r, "1 comentário;")
        self.assertContains(r, "1 voto no placar")
        self.assertContains(r, "1 inscrição na newsletter")
        self.assertContains(r, 'autocomplete="current-password"')
        self.assertContains(r, "csrfmiddlewaretoken")

    def test_senha_errada_nao_apaga(self):
        r = self.client.post(self.url, {"senha": "errada"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "A senha não confere.")
        self.assertContains(r, 'id="erro-senha"')
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        self.assertIn("_auth_user_id", self.client.session)

    def test_sem_senha_nao_apaga(self):
        r = self.client.post(self.url, {})
        self.assertContains(r, "Escreva a sua senha atual.")
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_post_apaga_em_cascata_e_termina_sessoes(self):
        self.dados_ligados(self.user)
        self.dados_ligados(self.outro)
        Inscricao.objects.create(
            email="solta@exemplo.org", consentimento_em="2026-12-01T10:00:00Z"
        )
        noutro_aparelho = Client()
        noutro_aparelho.login(username=EMAIL, password=SENHA)
        chave_outra = noutro_aparelho.session.session_key

        r = self.client.post(self.url, {"senha": SENHA})

        self.assertEqual(r.status_code, 303)
        self.assertEqual(r["Location"], reverse("leitores:conta_apagada"))
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(Comentario.objects.filter(autor_id=self.user.pk).exists())
        self.assertFalse(VotoPlacar.objects.filter(utilizador_id=self.user.pk).exists())
        self.assertFalse(UsoDiario.objects.filter(utilizador_id=self.user.pk).exists())
        self.assertFalse(Inscricao.objects.filter(email=EMAIL).exists())
        # Sessão terminada aqui e no outro aparelho.
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertFalse(Session.objects.filter(session_key=chave_outra).exists())
        r = noutro_aparelho.get(reverse("leitores:conta"))
        self.assertEqual(r.status_code, 302)
        # Os dados de outra conta e a inscrição solta ficam.
        self.assertEqual(Comentario.objects.filter(autor=self.outro).count(), 1)
        self.assertEqual(VotoPlacar.objects.filter(utilizador=self.outro).count(), 1)
        self.assertEqual(UsoDiario.objects.filter(utilizador=self.outro).count(), 1)
        self.assertEqual(Inscricao.objects.count(), 2)

    def test_pagina_conta_apagada(self):
        self.client.post(self.url, {"senha": SENHA})
        r = self.client.get(reverse("leitores:conta_apagada"))
        self.assertContains(r, "Conta apagada")
        self.assertContains(r, "Entrar")

    def test_csrf_obrigatorio(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.login(username=EMAIL, password=SENHA)
        r = cliente.post(self.url, {"senha": SENHA})
        self.assertEqual(r.status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_conta_da_equipa_nao_se_apaga_por_aqui(self):
        self.user.is_staff = True
        self.user.save()
        self.assertContains(self.client.get(self.url), "conta da equipe")
        r = self.client.post(self.url, {"senha": SENHA})
        self.assertEqual(r.status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    @override_settings(LEITORES_LIMITE_ENTRADA_CONTA=3)
    def test_senhas_erradas_somam_ao_limite_da_entrada(self):
        for _ in range(3):
            self.assertEqual(
                self.client.post(self.url, {"senha": "errada"}).status_code, 200
            )
        r = self.client.post(self.url, {"senha": SENHA})
        self.assertEqual(r.status_code, 429)
        self.assertGreater(int(r["Retry-After"]), 0)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        # O mesmo contador trava a entrada com esse e-mail.
        self.client.logout()
        r = self.client.post(
            reverse("leitores:entrar"), {"username": EMAIL, "password": SENHA}
        )
        self.assertEqual(r.status_code, 429)


class ApagarComentarioTests(Base):
    def setUp(self):
        super().setUp()
        self.meu = self.comentario()
        self.alheio = self.comentario(autor=self.outro, texto="De outra pessoa.")

    def url(self, comentario):
        return reverse("noticias:apagar_comentario", args=[comentario.pk])

    def test_conta_lista_os_meus_com_link_para_apagar(self):
        r = self.client.get(reverse("leitores:conta"))
        self.assertContains(r, self.url(self.meu))
        self.assertNotContains(r, self.url(self.alheio))
        self.assertNotContains(r, "De outra pessoa.")

    def test_get_confirma_sem_apagar(self):
        r = self.client.get(self.url(self.meu))
        self.assertContains(r, "Ótima matéria.")
        self.assertContains(r, 'method="post"')
        self.assertTrue(Comentario.objects.filter(pk=self.meu.pk).exists())

    def test_post_do_autor_apaga_a_linha(self):
        self.meu.estado = Comentario.Estado.PUBLICADO
        self.meu.save()
        r = self.client.post(self.url(self.meu))
        self.assertEqual(r.status_code, 303)
        self.assertTrue(r["Location"].startswith(reverse("leitores:conta")))
        self.assertFalse(Comentario.objects.filter(pk=self.meu.pk).exists())
        self.assertContains(self.client.get(r["Location"]), "Comentário apagado.")
        self.assertTrue(Comentario.objects.filter(pk=self.alheio.pk).exists())

    def test_outro_leitor_recebe_404_e_nada_sai(self):
        self.assertEqual(self.client.get(self.url(self.alheio)).status_code, 404)
        self.assertEqual(self.client.post(self.url(self.alheio)).status_code, 404)
        self.assertTrue(Comentario.objects.filter(pk=self.alheio.pk).exists())

    def test_anonimo_vai_para_login(self):
        self.client.logout()
        r = self.client.post(self.url(self.meu))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("leitores:entrar"), r["Location"])
        self.assertTrue(Comentario.objects.filter(pk=self.meu.pk).exists())

    def test_csrf_obrigatorio(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.login(username=EMAIL, password=SENHA)
        self.assertEqual(cliente.post(self.url(self.meu)).status_code, 403)
        self.assertTrue(Comentario.objects.filter(pk=self.meu.pk).exists())


class NewsletterNaContaTests(Base):
    def inscrever(self, cliente, email):
        return cliente.post(
            reverse("newsletter:inscrever"),
            {"email": email, "consentimento": "on", "origem": "/"},
        )

    def test_com_sessao_fica_na_conta_com_o_link(self):
        self.inscrever(self.client, EMAIL)
        inscricao = Inscricao.objects.get()
        self.assertEqual(inscricao.leitor, self.user)
        link = reverse("newsletter:sair", args=[inscricao.token])
        self.assertContains(self.client.get(reverse("newsletter:obrigado")), link)
        # Perdeu a página de obrigado: o link continua na conta.
        sessao = self.client.session
        sessao.pop(SESSAO_TOKEN, None)
        sessao.save()
        self.assertNotContains(self.client.get(reverse("newsletter:obrigado")), link)
        self.assertContains(self.client.get(reverse("leitores:conta")), link)
        # Repetir a inscrição mostra-lhe de novo o próprio link.
        self.inscrever(self.client, EMAIL)
        self.assertContains(self.client.get(reverse("newsletter:obrigado")), link)

    def test_email_de_outro_nao_passa_para_a_minha_conta(self):
        anonimo = Client()
        self.inscrever(anonimo, "vitima@exemplo.org")
        self.inscrever(self.client, "vitima@exemplo.org")
        inscricao = Inscricao.objects.get()
        self.assertIsNone(inscricao.leitor)
        self.assertNotIn(SESSAO_TOKEN, self.client.session)
        self.assertNotContains(
            self.client.get(reverse("leitores:conta")), str(inscricao.token)
        )

    def test_guardar_na_conta_com_o_link(self):
        inscricao = Inscricao.objects.create(
            email="sem@exemplo.org", consentimento_em="2026-12-01T10:00:00Z"
        )
        sair = reverse("newsletter:sair", args=[inscricao.token])
        self.assertContains(self.client.get(sair), "Guardar na minha conta")
        r = self.client.post(
            reverse("newsletter:guardar_na_conta", args=[inscricao.token])
        )
        self.assertEqual(r.status_code, 303)
        inscricao.refresh_from_db()
        self.assertEqual(inscricao.leitor, self.user)
        self.assertContains(self.client.get(reverse("leitores:conta")), sair)

    def test_guardar_nao_rouba_inscricao_de_outra_conta(self):
        inscricao = Inscricao.objects.create(
            email="dele@exemplo.org",
            consentimento_em="2026-12-01T10:00:00Z",
            leitor=self.outro,
        )
        r = self.client.post(
            reverse("newsletter:guardar_na_conta", args=[inscricao.token])
        )
        self.assertEqual(r.status_code, 404)
        inscricao.refresh_from_db()
        self.assertEqual(inscricao.leitor, self.outro)

    def test_sair_pela_conta_apaga_a_linha(self):
        self.inscrever(self.client, EMAIL)
        token = Inscricao.objects.get().token
        r = self.client.post(reverse("newsletter:sair", args=[token]))
        self.assertEqual(r.status_code, 303)
        self.assertFalse(Inscricao.objects.exists())
        self.assertContains(
            self.client.get(reverse("leitores:conta")), "Nenhuma inscrição guardada"
        )

    def test_obrigado_sem_sessao_explica_como_guardar_o_link(self):
        anonimo = Client()
        self.inscrever(anonimo, "novo@exemplo.org")
        r = anonimo.get(reverse("newsletter:obrigado"))
        self.assertContains(r, "Guardar na minha conta")
        self.assertContains(r, "ele só aparece aqui")


class PrivacidadeTests(TestCase):
    def test_aponta_para_as_tres_formas_e_mantem_o_aviso(self):
        r = self.client.get(reverse("noticias:privacidade"))
        self.assertContains(r, f'href="{reverse("leitores:apagar")}"')
        self.assertContains(r, f'href="{reverse("leitores:conta")}#comentarios"')
        self.assertContains(r, f'href="{reverse("leitores:conta")}#newsletter"')
        self.assertContains(r, 'id="aviso-contato"')
        self.assertNotContains(r, "Ainda não há um botão")
        self.assertNotContains(r, "fica inativa")


class AcessibilidadeApagarTests(EstruturaAcessivelMixin, TestCase):
    def setUp(self):
        self.user = User.objects.create_user(EMAIL, EMAIL, SENHA)
        self.client.login(username=EMAIL, password=SENHA)

    def test_conta(self):
        Comentario.objects.create(
            artigo=criar_artigo(), autor=self.user, nome="Maria", texto="Oi."
        )
        self.conferir(reverse("leitores:conta"))

    def test_apagar_conta(self):
        self.conferir(reverse("leitores:apagar"))

    def test_apagar_comentario(self):
        c = Comentario.objects.create(
            artigo=criar_artigo(), autor=self.user, nome="Maria", texto="Oi."
        )
        self.conferir(reverse("noticias:apagar_comentario", args=[c.pk]))

    def test_conta_apagada(self):
        self.client.logout()
        self.conferir(reverse("leitores:conta_apagada"))

    def test_saiu(self):
        self.conferir(reverse("newsletter:saiu"))
