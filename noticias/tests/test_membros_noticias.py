from io import StringIO
from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from core.acesso import MEMBROS, membro
from noticias.admin import ArtigoAdmin, AutorAdmin, FonteAdmin, TemaAdmin
from noticias.models import Artigo, Autor, Comentario, Fonte, Tema


class NoticiasMembrosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(
            "membro-teste", password="senha"
        )
        Group.objects.create(name=MEMBROS).user_set.add(cls.user)
        cls.autor = Autor.objects.create(
            nome="Autora", slug="autora", agente_easyon="teste"
        )
        cls.tema = Tema.objects.create(nome="Tema", slug="tema")
        cls.fonte = Fonte.objects.create(nome="Fonte", url="https://example.test/fonte")
        cls.artigo = Artigo.objects.create(
            titulo="Original",
            slug="original",
            corpo="Texto público",
            autor=cls.autor,
            estado="publicado",
            visibilidade="publico",
        )
        cls.artigo.temas.add(cls.tema)
        cls.artigo.fontes.add(cls.fonte)

    def test_copia_tem_campos_e_relacoes_independentes(self):
        request = RequestFactory().post("/admin/")
        request.user = self.user
        admin = ArtigoAdmin(Artigo, AdminSite())
        admin.copiar_para_membros(request, Artigo.objects.filter(pk=self.artigo.pk))
        copia = Artigo.objects.exclude(pk=self.artigo.pk).get()
        self.assertEqual((copia.visibilidade, copia.estado), ("membros", "rascunho"))
        self.assertEqual(list(copia.fontes.all()), [self.fonte])
        copia.titulo = "Mudança privada"
        copia.corpo = "Texto privado"
        copia.save()
        copia.fontes.clear()
        copia.temas.clear()
        self.artigo.refresh_from_db()
        self.assertEqual(
            (self.artigo.titulo, self.artigo.corpo), ("Original", "Texto público")
        )
        self.assertEqual(list(self.artigo.fontes.all()), [self.fonte])
        self.assertEqual(list(self.artigo.temas.all()), [self.tema])
        self.client.force_login(self.user)
        self.assertTrue(admin.has_change_permission(request, copia))
        self.assertFalse(admin.has_change_permission(request, self.artigo))
        for model, admin_cls, obj in (
            (Fonte, FonteAdmin, self.fonte),
            (Tema, TemaAdmin, self.tema),
            (Autor, AutorAdmin, self.autor),
        ):
            registro = admin_cls(model, AdminSite())
            self.assertFalse(registro.has_change_permission(request, obj))
            self.assertFalse(registro.has_delete_permission(request, obj))
            self.assertNotIn("delete_selected", registro.get_actions(request))

    def test_acesso_e_cadastro(self):
        privado = Artigo.objects.create(
            titulo="Privado", slug="privado", autor=self.autor, estado="publicado"
        )
        self.assertEqual(self.client.get(privado.get_absolute_url()).status_code, 404)

        self.assertEqual(
            self.client.get(self.artigo.get_absolute_url()).status_code, 200
        )
        self.assertEqual(self.client.get("/conta/criar/").status_code, 404)
        self.client.force_login(self.user)
        resposta = self.client.get(privado.get_absolute_url())
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("no-store", resposta["Cache-Control"])
        outro = get_user_model().objects.create_user("outro")
        outro.groups.add(Group.objects.get(name=MEMBROS))
        self.assertFalse(membro(self.user))
        self.assertFalse(membro(outro))
        self.assertEqual(self.client.get(privado.get_absolute_url()).status_code, 404)

    def test_admin_de_noticias_nega_staff_nao_membro(self):
        outro = get_user_model().objects.create_superuser(
            "staff-sem-grupo", password="senha"
        )
        self.client.force_login(outro)
        for nome in ("artigo", "comentario", "fonte", "tema", "autor"):
            self.assertEqual(
                self.client.get(
                    reverse(f"admin:noticias_{nome}_changelist")
                ).status_code,
                403,
            )

    def test_materia_privada_so_sai_em_superficies_publicas_por_escolha_do_titular(
        self,
    ):
        privado = Artigo.objects.create(
            titulo="Versão para membros",
            slug="versao-membros",
            autor=self.autor,
            estado=Artigo.Estado.PUBLICADO,
        )
        privado.temas.add(self.tema)
        url = privado.get_absolute_url()
        editar = reverse("admin:noticias_artigo_change", args=[privado.pk])
        dados = {
            "titulo": privado.titulo,
            "slug": privado.slug,
            "autor": self.autor.pk,
            "estado": privado.estado,
            "tempo_leitura": privado.tempo_leitura,
            "temas": [self.tema.pk],
            "visibilidade": "publico",
            "_save": "Salvar",
        }
        listas = (
            reverse("noticias:home"),
            reverse("noticias:tema", args=[self.tema.slug]),
        )
        outro = get_user_model().objects.create_superuser("conta-comum")
        for usuario in (None, outro):
            if usuario:
                self.client.force_login(usuario)
                self.assertEqual(self.client.post(editar, dados).status_code, 403)
            self.assertEqual(self.client.get(url).status_code, 404)
            for lista in (*listas, "/sitemap.xml", self.artigo.get_absolute_url()):
                self.assertNotContains(self.client.get(lista), url)

        self.client.force_login(self.user)
        self.assertContains(self.client.get(url), privado.titulo)
        for lista in listas:
            self.assertContains(self.client.get(lista), url)
        self.assertNotContains(self.client.get("/sitemap.xml"), url)
        self.assertEqual(self.client.post(editar, dados).status_code, 302)

        self.client.logout()
        self.assertContains(self.client.get(url), privado.titulo)
        for lista in (*listas, "/sitemap.xml"):
            self.assertContains(self.client.get(lista), url)

    def test_comentario_privado_nao_aparece_apos_revogacao(self):
        privado = Artigo.objects.create(
            titulo="Privado", slug="privado", autor=self.autor
        )
        comentario = Comentario.objects.create(
            artigo=privado, autor=self.user, nome="Teste", texto="Privado"
        )
        self.user.groups.clear()
        self.client.force_login(self.user)
        url = reverse("noticias:apagar_comentario", args=[comentario.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_rss_busca_e_autoria_expoem_so_catalogo_publico_para_qualquer_sessao(self):
        self.artigo.publicado_em = timezone.now()
        self.artigo.save(update_fields=["publicado_em"])
        privado = Artigo.objects.create(
            titulo="Original reservada",
            slug="original-reservada",
            autor=self.autor,
            estado=Artigo.Estado.PUBLICADO,
            publicado_em=self.artigo.publicado_em,
        )
        outro = get_user_model().objects.create_user("leitor-comum")
        publicos = (
            reverse("noticias:rss"),
            reverse("noticias:busca") + "?q=Original",
            reverse("noticias:autor", args=[self.autor.slug]),
            reverse("sitemap"),
        )
        for usuario in (None, outro, self.user):
            if usuario:
                self.client.force_login(usuario)
            for caminho in publicos:
                with self.subTest(caminho=caminho, usuario=usuario):
                    resposta = self.client.get(caminho)
                    self.assertContains(resposta, self.artigo.get_absolute_url())
                    self.assertNotContains(resposta, privado.get_absolute_url())
            detalhe = self.client.get(privado.get_absolute_url())
            if usuario == self.user:
                self.assertContains(detalhe, privado.titulo)
                self.assertIn("no-store", detalhe["Cache-Control"])
            else:
                self.assertEqual(detalhe.status_code, 404)

    def test_geracao_audio_nao_altera_artigo_publico(self):
        cliente = patch("noticias.management.commands.gerar_audio.ClienteEasyON")
        with cliente as fabrica:
            call_command("gerar_audio", stdout=StringIO())
        fabrica.return_value.gerar_audio.assert_not_called()
        self.artigo.refresh_from_db()
        self.assertEqual(self.artigo.audio_url, "")

    def test_provisionamento_recusa_outra_conta(self):
        from django.core.management.base import CommandError

        with patch("sys.stdin", StringIO("senha-ficticia\n")):
            with self.assertRaises(CommandError):
                call_command("provisionar_membro", username="outra-conta")
        self.assertFalse(
            get_user_model().objects.filter(username="outra-conta").exists()
        )
