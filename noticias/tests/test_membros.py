from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase

from core.acesso import MEMBROS
from core.models import Episodio, PostImersivo, Serie
from noticias.models import Artigo, Autor


class AcessoMembrosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.membro = User.objects.create_user(
            username="membro-ficticio", password="senha-ficticia"
        )
        cls.outro = User.objects.create_user(
            username="outro-ficticio", password="senha-ficticia"
        )
        Group.objects.create(name=MEMBROS).user_set.add(cls.membro)
        autor = Autor.objects.create(nome="Autora fictícia", slug="autora-ficticia")
        cls.publico = Artigo.objects.create(
            titulo="Matéria pública fictícia",
            slug="publica",
            autor=autor,
            estado="publicado",
            visibilidade="publico",
        )
        cls.privado = Artigo.objects.create(
            titulo="Matéria privada fictícia",
            slug="privada",
            autor=autor,
            estado="publicado",
        )
        cls.rascunho = Artigo.objects.create(
            titulo="Rascunho secreto", slug="rascunho", autor=autor
        )
        cls.post = PostImersivo.objects.create(
            slug="post-privado", titulo="Post privado", publicado=True
        )
        cls.serie = Serie.objects.create(
            slug="serie-privada", titulo="Série privada", publicado=True, hub=cls.post
        )
        cls.episodio = Episodio.objects.create(
            serie=cls.serie, slug="episodio", numero=1, post=cls.post, publicado=True
        )

    def test_defaults_privados_e_cadastro_desativado(self):
        self.assertEqual(self.privado.visibilidade, "membros")
        self.assertEqual(self.post.visibilidade, "membros")
        self.assertEqual(self.serie.visibilidade, "membros")
        self.assertEqual(self.client.get("/conta/criar/").status_code, 404)
        self.assertEqual(self.client.post("/conta/criar/", {}).status_code, 404)

    def test_anonimo_e_outro_usuario_nao_veem_privados(self):
        for user in (None, self.outro):
            if user:
                self.client.force_login(user)
            with self.subTest(user=user):
                for url in (
                    "/artigo/privada/",
                    "/imersivo/post-privado/",
                    "/series/serie-privada/",
                    "/series/serie-privada/episodio/",
                ):
                    self.assertEqual(self.client.get(url).status_code, 404, url)
                for url in ("/noticias/", "/", "/museu/", "/sitemap.xml"):
                    resposta = self.client.get(url)
                    self.assertNotContains(resposta, "Matéria privada fictícia")
                    self.assertNotContains(resposta, "Série privada")
                    self.assertNotContains(resposta, "/artigo/privada/")
                self.assertEqual(self.client.get("/artigo/publica/").status_code, 200)
                self.assertEqual(self.client.get("/artigo/rascunho/").status_code, 404)
            self.client.logout()

    def test_membro_acessa_publicado_privado_sem_cache(self):
        self.client.force_login(self.membro)
        for url in ("/noticias/", "/artigo/privada/", "/series/serie-privada/"):
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 200, url)
            self.assertIn("no-store", resposta["Cache-Control"])
        self.assertContains(self.client.get("/noticias/"), "Matéria privada fictícia")
        self.assertEqual(self.client.get("/artigo/rascunho/").status_code, 404)
        self.assertNotContains(self.client.get("/sitemap.xml"), "/artigo/privada/")

    def test_admin_so_membro_pode_mudar_para_publico(self):
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory

        from noticias.admin import ArtigoAdmin

        admin = ArtigoAdmin(Artigo, AdminSite())
        request = RequestFactory().post("/admin/")
        request.user = self.outro
        Form = admin.get_form(request, self.privado)
        form = Form(instance=self.privado)
        form.cleaned_data = {"visibilidade": "publico"}
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            form.clean_visibilidade()
        request.user = self.membro
        Form = admin.get_form(request, self.privado)
        form = Form(instance=self.privado)
        form.cleaned_data = {"visibilidade": "publico"}
        self.assertEqual(form.clean_visibilidade(), "publico")

    def test_grafo_privado_nao_vaza_na_pagina_ou_endpoints(self):
        from core.models import GrafoMuseu
        from core.tests.test_museu import grafo

        self.serie.visibilidade = "publico"
        self.serie.save()
        dados = grafo()
        dados["blocos"][0]["titulo"] = "Grafo privado fictício"
        GrafoMuseu.objects.create(serie=self.serie, dados=dados)
        r = self.client.get("/museu/")
        self.assertNotContains(r, "Grafo privado fictício")
        self.assertEqual(
            self.client.get("/museu/serie-privada/video/1/").status_code, 404
        )
        self.assertEqual(
            self.client.get("/museu/serie-privada/audio/1/som/").status_code, 404
        )
        self.client.force_login(self.membro)
        self.assertContains(self.client.get("/museu/"), "Grafo privado fictício")

    def test_provisionamento_nao_concede_segundo_membro(self):
        from io import StringIO
        from unittest.mock import patch

        from django.core.management import call_command
        from django.core.management.base import CommandError

        with patch("sys.stdin", StringIO("senha-ficticia\n")):
            with self.assertRaises(CommandError):
                call_command("provisionar_membro", username="outro-ficticio")
        self.assertFalse(self.outro.groups.filter(name=MEMBROS).exists())

    def test_admin_bloqueia_edicao_publica_e_cria_copia_privada(self):
        from unittest.mock import patch

        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory

        from noticias.admin import ArtigoAdmin

        self.membro.is_staff = True
        self.membro.is_superuser = True
        self.membro.save()
        request = RequestFactory().post("/admin/")
        request.user = self.membro
        admin = ArtigoAdmin(Artigo, AdminSite())
        self.assertFalse(admin.has_change_permission(request, self.publico))
        self.assertFalse(admin.has_delete_permission(request, self.publico))
        self.assertNotIn("delete_selected", admin.get_actions(request))
        with patch.object(admin, "message_user"):
            admin.publicar_artigos(request, Artigo.objects.filter(pk=self.publico.pk))
        admin.copiar_para_membros(request, Artigo.objects.filter(pk=self.publico.pk))
        copia = Artigo.objects.exclude(
            pk__in=[self.publico.pk, self.privado.pk, self.rascunho.pk]
        ).get()
        self.assertEqual(copia.visibilidade, "membros")
        self.assertEqual(copia.estado, Artigo.Estado.RASCUNHO)
        self.assertEqual(copia.titulo, self.publico.titulo)
        self.publico.refresh_from_db()
        self.assertEqual(self.publico.visibilidade, "publico")
