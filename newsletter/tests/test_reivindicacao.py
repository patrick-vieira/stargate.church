"""STAR-110: a primeira conta a guardar a inscrição mantém o vínculo."""

import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.shortcuts import get_object_or_404
from django.test import Client, TestCase
from django.urls import reverse

from newsletter.models import Inscricao


class ReivindicacaoTests(TestCase):
    def setUp(self):
        user = get_user_model()
        self.primeira = user.objects.create_user(username="primeira@exemplo.test")
        self.segunda = user.objects.create_user(username="segunda@exemplo.test")
        self.inscricao, _ = Inscricao.inscrever("inscricao@exemplo.test")
        self.url = reverse("newsletter:guardar_na_conta", args=[self.inscricao.token])
        self.client.force_login(self.primeira)

    def test_associacao_normal_preserva_resposta_e_mensagem(self):
        resposta = self.client.post(self.url)
        self.assertEqual(resposta.status_code, 303)
        self.assertEqual(
            resposta["Location"], reverse("leitores:conta") + "#newsletter"
        )
        self.inscricao.refresh_from_db()
        self.assertEqual(self.inscricao.leitor_id, self.primeira.pk)
        self.assertEqual(
            [str(mensagem) for mensagem in get_messages(resposta.wsgi_request)],
            ["O link de saída da newsletter ficou na sua conta."],
        )

    def test_duas_leituras_sem_dono_nao_permitem_sobrescrever_o_primeiro(self):
        # As duas leituras precedem qualquer gravação: interleaving determinístico.
        leituras = [Inscricao.objects.get(pk=self.inscricao.pk) for _ in range(2)]
        outra_sessao = Client()
        outra_sessao.force_login(self.segunda)

        def ler(modelo, **criterios):
            if "token" in criterios:
                return leituras.pop(0)
            return get_object_or_404(modelo, **criterios)

        with patch("newsletter.views.get_object_or_404", side_effect=ler):
            primeira = self.client.post(self.url)
            segunda = outra_sessao.post(self.url)
        self.inscricao.refresh_from_db()
        self.assertEqual(self.inscricao.leitor_id, self.primeira.pk)
        self.assertEqual(primeira.status_code, 303)
        self.assertEqual(segunda.status_code, 404)

    def test_mesmo_dono_pode_repetir(self):
        self.inscricao.leitor = self.primeira
        self.inscricao.save(update_fields=["leitor"])
        for _ in range(2):
            self.assertEqual(self.client.post(self.url).status_code, 303)
        self.inscricao.refresh_from_db()
        self.assertEqual(self.inscricao.leitor_id, self.primeira.pk)

    def test_inscricao_de_outra_conta_nao_muda_de_dono(self):
        self.inscricao.leitor = self.segunda
        self.inscricao.save(update_fields=["leitor"])
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.inscricao.refresh_from_db()
        self.assertEqual(self.inscricao.leitor_id, self.segunda.pk)

    def test_token_invalido_da_404(self):
        url = reverse("newsletter:guardar_na_conta", args=[uuid.uuid4()])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_exige_login_e_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        anonimo = Client()
        resposta = anonimo.post(self.url)
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta["Location"].startswith(reverse("leitores:entrar")))
        self.inscricao.refresh_from_db()
        self.assertIsNone(self.inscricao.leitor_id)
