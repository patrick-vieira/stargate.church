from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from core.acesso import MEMBROS
from core.models import Ato, Episodio, GrafoMuseu, PostImersivo, Serie

from .test_museu import grafo


class ImersivosMembrosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        usuarios = get_user_model().objects
        cls.titular = usuarios.create_superuser(
            "titular-ficticio", password="senha-teste"
        )
        cls.outro = usuarios.create_superuser("staff-ficticio", password="senha-teste")
        Group.objects.create(name=MEMBROS).user_set.add(cls.titular)
        cls.post = PostImersivo.objects.create(
            slug="hub-membros", titulo="Hub de membros", publicado=True
        )
        cls.serie = Serie.objects.create(
            slug="serie-membros",
            titulo="Série de membros",
            publicado=True,
            hub=cls.post,
        )
        cls.publico = PostImersivo.objects.create(
            slug="legado", titulo="Legado", publicado=True, visibilidade="publico"
        )
        Ato.objects.create(
            post=cls.publico,
            titulo="Ato legado",
            texto="Texto original",
            efeito=Ato.Efeito.SCROLL,
        )

    def test_login_real_recebe_conteudo_so_para_titular_e_logout_revoga(self):
        url = self.serie.get_absolute_url()
        dados = {"password": "senha-teste", "next": url}
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertContains(self.client.get("/imersivo/legado/"), "Texto original")
        self.assertNotContains(self.client.get("/"), self.serie.titulo)
        self.client.post(
            reverse("leitores:entrar"), {**dados, "username": self.outro.username}
        )
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.post(reverse("leitores:sair"))
        resposta = self.client.post(
            reverse("leitores:entrar"), {**dados, "username": self.titular.username}
        )
        self.assertRedirects(resposta, url, fetch_redirect_response=False)
        resposta = self.client.get(url)
        self.assertContains(resposta, self.post.titulo)
        self.assertIn("no-store", resposta["Cache-Control"])
        self.assertNotContains(self.client.get("/sitemap.xml"), url)
        self.client.post(reverse("leitores:sair"))
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_hub_respeita_visibilidade_do_episodio_alem_do_post(self):
        hub = PostImersivo.objects.create(
            slug="hub-publico",
            titulo="Hub público",
            publicado=True,
            visibilidade="publico",
        )
        Ato.objects.create(
            post=hub,
            titulo="Ato do hub",
            texto="Abertura",
            efeito=Ato.Efeito.ATMOSFERA_HUB,
        )
        serie = Serie.objects.create(
            slug="serie-publica",
            titulo="Série pública",
            publicado=True,
            visibilidade="publico",
            hub=hub,
        )
        ep = Episodio.objects.create(
            serie=serie,
            slug="o-placar",
            numero=1,
            post=self.publico,
            publicado=True,
            titulo="Título reservado do episódio",
        )
        url = ep.get_absolute_url()
        for usuario in (None, self.outro):
            if usuario:
                self.client.force_login(usuario)
            self.assertNotContains(self.client.get(serie.get_absolute_url()), url)
            self.assertNotContains(self.client.get("/museu/"), ep.titulo)
            self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.titular)
        self.assertContains(self.client.get(serie.get_absolute_url()), url)
        self.assertContains(self.client.get("/museu/"), ep.titulo)
        self.assertNotContains(self.client.get("/sitemap.xml"), url)

    def test_admin_copia_atos_e_bloqueia_mutacao_publica(self):
        lista = reverse("admin:core_postimersivo_changelist")
        editar = reverse("admin:core_postimersivo_change", args=[self.publico.pk])
        self.client.force_login(self.outro)
        self.assertEqual(self.client.get(lista).status_code, 403)
        self.client.force_login(self.titular)
        self.assertEqual(self.client.post(editar).status_code, 403)
        resposta = self.client.post(
            lista,
            {
                "action": "copiar_para_membros",
                "_selected_action": self.publico.pk,
                "index": "0",
            },
        )
        self.assertEqual(resposta.status_code, 302)
        copia = PostImersivo.objects.get(slug__startswith="copia-")
        self.assertEqual(copia.visibilidade, "membros")
        ato = copia.atos.get()
        self.assertEqual(ato.texto, "Texto original")
        ato.texto = "Texto privado"
        ato.save()
        self.assertContains(
            self.client.get(f"/imersivo/{copia.slug}/"), "Texto privado"
        )
        self.client.logout()
        self.assertEqual(self.client.get(f"/imersivo/{copia.slug}/").status_code, 404)
        self.assertContains(self.client.get("/imersivo/legado/"), "Texto original")

    def test_arquivo_privado_fora_da_raiz_publica(self):
        ep = Episodio.objects.create(serie=self.serie, slug="ep", numero=1)
        with (
            TemporaryDirectory() as raiz,
            override_settings(MEDIA_ROOT=Path(raiz) / "publica"),
        ):
            ep.audio.save("narracao.mp3", ContentFile(b"audio ficticio"))
            url = ep.audio.url
            self.assertFalse(Path(ep.audio.path).is_relative_to(Path(raiz) / "publica"))
            self.assertEqual(self.client.get(url).status_code, 404)
            self.client.force_login(self.outro)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.client.force_login(self.titular)
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(b"".join(resposta.streaming_content), b"audio ficticio")
            self.assertEqual(resposta["Content-Type"], "audio/mpeg")
            self.assertIn("no-store", resposta["Cache-Control"])

    def test_importadores_recusam_mudar_publico(self):
        dados = grafo()
        dados["serie"] = self.serie.slug
        self.serie.visibilidade = "publico"
        self.serie.save()
        with TemporaryDirectory() as raiz:
            import json

            caminho = Path(raiz) / "grafo.json"
            caminho.write_text(json.dumps(dados), encoding="utf-8")
            with self.assertRaisesMessage(CommandError, "Série ou grafo público"):
                call_command("importar_grafo", str(caminho), stdout=StringIO())
            with self.assertRaisesMessage(CommandError, "Série ou episódio público"):
                call_command("importar_midia", origem=raiz, serie=self.serie.slug)
        self.assertFalse(GrafoMuseu.objects.filter(serie=self.serie).exists())

    def test_grafo_privado_nao_resolve_midia_externa(self):
        dados = grafo()
        dados["blocos"][0]["video_imagetools_uuid"] = "identificador-ficticio"
        dado = GrafoMuseu.objects.create(serie=self.serie, dados=dados)
        self.assertEqual(dado.visibilidade, "membros")
        self.client.force_login(self.titular)
        with patch("core.servicos.imagetools.consultar_video") as consultar:
            resposta = self.client.get(
                reverse("core:museu_video", args=[self.serie.slug, 1])
            )
            self.assertEqual(resposta.status_code, 404)
            consultar.assert_not_called()


class MigracaoImersivosMembrosTests(TransactionTestCase):
    def test_preserva_urls_e_visibilidade_do_acervo(self):
        anterior = [("core", "0017_grafomuseu")]
        atual = [("core", "0019_armazenamento_imersivo")]
        executor = MigrationExecutor(connection)
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(atual))
        executor.migrate(anterior)
        apps = executor.loader.project_state(anterior).apps
        serie = apps.get_model("core", "Serie").objects.create(
            slug="legado", titulo="Série legada", publicado=True
        )
        apps.get_model("core", "Episodio").objects.create(
            serie=serie,
            numero=1,
            slug="ep",
            publicado=True,
            audio="episodios/legado.mp3",
        )
        apps.get_model("core", "GrafoMuseu").objects.create(serie=serie, dados=grafo())
        apps.get_model("core", "PostImersivo").objects.create(
            slug="rascunho", titulo="Rascunho antigo"
        )
        executor = MigrationExecutor(connection)
        executor.migrate(atual)
        self.assertEqual(Serie.objects.get().visibilidade, "publico")
        self.assertEqual(GrafoMuseu.objects.get().visibilidade, "publico")
        self.assertEqual(PostImersivo.objects.get().visibilidade, "membros")
        ep = Episodio.objects.get()
        self.assertEqual(ep.visibilidade, "publico")
        self.assertTrue(ep.audio.url.endswith("/midia/episodios/legado.mp3"))
