from datetime import timedelta

from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from leitores.models import UsoDiario
from noticias.forms import ComentarioForm
from noticias.models import Artigo, Comentario
from noticias.tests.util import criar_artigo

User = get_user_model()
SENHA = "uma-senha-forte-91"
EMAIL = "leitor@exemplo.org"


@override_settings(STARGATE_TECTO_COMENTARIO=2)
class ComentarViewTests(TestCase):
    def setUp(self):
        self.artigo = criar_artigo()
        self.url = reverse("noticias:comentar", args=[self.artigo.slug])
        self.user = User.objects.create_user(EMAIL, EMAIL, SENHA)
        self.dados = {"nome": "Maria", "texto": "Ótima matéria."}

    def test_anonimo_vai_para_login(self):
        res = self.client.post(self.url, self.dados)
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse("leitores:entrar"), res.url)
        self.assertEqual(Comentario.objects.count(), 0)

    def test_get_nao_permitido(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_csrf_exigido(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.user)
        self.assertEqual(cliente.post(self.url, self.dados).status_code, 403)

    def test_cria_pendente_com_nome_sem_email(self):
        self.client.force_login(self.user)
        res = self.client.post(self.url, self.dados)
        self.assertRedirects(
            res,
            self.artigo.get_absolute_url() + "#comentarios",
            fetch_redirect_response=False,
        )
        c = Comentario.objects.get()
        self.assertEqual(c.estado, Comentario.Estado.PENDENTE)
        self.assertEqual(c.nome, "Maria")
        self.assertEqual(c.autor, self.user)
        self.assertNotIn(EMAIL, c.nome + c.texto)

    def test_xss_escapado_na_saida(self):
        self.client.force_login(self.user)
        self.client.post(self.url, {"nome": "x", "texto": "<script>alert(1)</script>"})
        c = Comentario.objects.get()
        html = Template("{{ c.texto }}").render(Context({"c": c}))
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_form_invalido_nao_gasta_tecto(self):
        self.client.force_login(self.user)
        self.client.post(self.url, {"nome": "  ", "texto": ""})
        self.assertEqual(Comentario.objects.count(), 0)
        self.assertEqual(UsoDiario.objects.count(), 0)

    def test_tecto_devolve_429(self):
        self.client.force_login(self.user)
        codigos = [self.client.post(self.url, self.dados).status_code for _ in range(3)]
        self.assertEqual(codigos, [302, 302, 429])
        self.assertEqual(Comentario.objects.count(), 2)

    def test_artigo_nao_publicado_404(self):
        rascunho = criar_artigo(estado=Artigo.Estado.RASCUNHO)
        self.client.force_login(self.user)
        url = reverse("noticias:comentar", args=[rascunho.slug])
        self.assertEqual(self.client.post(url, self.dados).status_code, 404)

    def test_form_invalido_rerenderiza_com_400_e_sem_perder_texto(self):
        self.client.force_login(self.user)
        res = self.client.post(self.url, {"nome": "  ", "texto": "Meu texto longo"})
        self.assertEqual(res.status_code, 400)
        self.assertTemplateUsed(res, "noticias/artigo.html")
        self.assertContains(res, "Meu texto longo", status_code=400)
        self.assertContains(res, 'id="erro-nome"', status_code=400)
        self.assertContains(res, 'aria-invalid="true"', status_code=400)
        self.assertContains(res, self.artigo.titulo[:20], status_code=400)

    def test_tecto_rerenderiza_artigo_com_aviso(self):
        self.client.force_login(self.user)
        for _ in range(2):
            self.client.post(self.url, self.dados)
        res = self.client.post(self.url, self.dados)
        self.assertEqual(res.status_code, 429)
        self.assertContains(res, "Limite diário", status_code=429)


@override_settings(STARGATE_TECTO_COMENTARIO=5)
class ArtigoFormComentarioTests(TestCase):
    def setUp(self):
        self.artigo = criar_artigo()
        self.url = self.artigo.get_absolute_url()
        self.user = User.objects.create_user(EMAIL, EMAIL, SENHA)

    def test_anonimo_ve_convite_com_next_de_volta(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, 'id="form-comentario"')
        self.assertContains(res, "Entrar para comentar")
        self.assertContains(res, "next=" + self.url + "%23comentarios")

    def test_leitor_ve_form_com_contador_e_data_luz(self):
        self.client.force_login(self.user)
        res = self.client.get(self.url)
        self.assertContains(res, 'id="form-comentario"')
        self.assertContains(res, 'data-luz="campo"')
        self.assertContains(res, "<span data-uso>5</span> de 5 restantes hoje")
        self.assertContains(res, "luz.js")

    def test_contador_desce_e_mensagem_de_sucesso_aparece(self):
        self.client.force_login(self.user)
        res = self.client.post(
            reverse("noticias:comentar", args=[self.artigo.slug]),
            {"nome": "Maria", "texto": "Ótima matéria."},
            follow=True,
        )
        self.assertContains(res, "Recebemos o seu comentário")
        self.assertContains(res, "<span data-uso>4</span> de 5 restantes hoje")


class ComentarioFormTests(TestCase):
    def test_limites_e_espacos(self):
        self.assertFalse(ComentarioForm({"nome": "a", "texto": "x" * 1001}).is_valid())
        form_vazio = ComentarioForm({"nome": "   ", "texto": "  "})
        self.assertFalse(form_vazio.is_valid())
        self.assertEqual(form_vazio.errors["nome"], ["Informe um nome."])
        self.assertEqual(form_vazio.errors["texto"], ["Escreva o comentário."])
        f = ComentarioForm({"nome": " Ana ", "texto": " oi "})
        self.assertTrue(f.is_valid())
        self.assertEqual(f.cleaned_data, {"nome": "Ana", "texto": "oi"})


class ComentarioAdminTests(TestCase):
    def test_acoes_publicar_e_ocultar(self):
        artigo = criar_artigo()
        user = User.objects.create_user("l@exemplo.org", "l@exemplo.org", SENHA)
        c = Comentario.objects.create(artigo=artigo, autor=user, nome="N", texto="t")
        self.assertEqual(c.estado, Comentario.Estado.PENDENTE)
        adm = User.objects.create_superuser("adm", "adm@exemplo.org", SENHA)
        self.client.force_login(adm)
        url = reverse("admin:noticias_comentario_changelist")
        self.client.post(url, {"action": "publicar", "_selected_action": [c.pk]})
        c.refresh_from_db()
        self.assertEqual(c.estado, Comentario.Estado.PUBLICADO)
        self.client.post(url, {"action": "ocultar", "_selected_action": [c.pk]})
        c.refresh_from_db()
        self.assertEqual(c.estado, Comentario.Estado.OCULTO)


class ComentariosPublicadosTests(TestCase):
    def setUp(self):
        self.artigo = criar_artigo()
        self.user = User.objects.create_user(EMAIL, EMAIL, SENHA)

    def criar_comentario(self, texto, estado, artigo=None):
        return Comentario.objects.create(
            artigo=artigo or self.artigo,
            autor=self.user,
            nome="Leitora fictícia",
            texto=texto,
            estado=estado,
        )

    def test_so_publicados_do_artigo_visiveis_inclusive_ao_autor(self):
        for texto, estado in [
            ("Primeiro publicado", Comentario.Estado.PUBLICADO),
            ("Segundo publicado", Comentario.Estado.PUBLICADO),
            ("Texto pendente privado", Comentario.Estado.PENDENTE),
            ("Texto oculto privado", Comentario.Estado.OCULTO),
        ]:
            self.criar_comentario(texto, estado)
        self.criar_comentario(
            "Comentário de outro artigo",
            Comentario.Estado.PUBLICADO,
            criar_artigo(),
        )
        for autenticado in [False, True]:
            with self.subTest(autenticado=autenticado):
                if autenticado:
                    self.client.force_login(self.user)
                res = self.client.get(self.artigo.get_absolute_url())
                self.assertContains(res, "Primeiro publicado")
                self.assertContains(res, "Segundo publicado")
                self.assertNotContains(res, "Texto pendente privado")
                self.assertNotContains(res, "Texto oculto privado")
                self.assertNotContains(res, "Comentário de outro artigo")

    def test_ordem_crescente_por_data(self):
        recente = self.criar_comentario("Mais recente", Comentario.Estado.PUBLICADO)
        antigo = self.criar_comentario("Mais antigo", Comentario.Estado.PUBLICADO)
        Comentario.objects.filter(pk=antigo.pk).update(
            criado_em=recente.criado_em - timedelta(days=1)
        )
        res = self.client.get(self.artigo.get_absolute_url())
        self.assertEqual(list(res.context["comentarios_publicados"]), [antigo, recente])
        html = res.content.decode()
        self.assertLess(html.index("Mais antigo"), html.index("Mais recente"))
        data = timezone.localtime(recente.criado_em).strftime("%Y-%m-%d")
        self.assertContains(res, f'<time datetime="{data}">')

    def test_texto_e_nome_escapados_e_quebras_preservadas(self):
        comentario = self.criar_comentario(
            "<script>alert(1)</script>\nOutra linha", Comentario.Estado.PUBLICADO
        )
        comentario.nome = "<b>Nome</b>"
        comentario.save(update_fields=["nome"])
        res = self.client.get(self.artigo.get_absolute_url())
        self.assertContains(res, "&lt;script&gt;alert(1)&lt;/script&gt;<br>Outra linha")
        self.assertContains(res, "&lt;b&gt;Nome&lt;/b&gt;")
        self.assertNotContains(res, "<script>alert(1)</script>")

    def test_sem_publicados(self):
        self.criar_comentario("Ainda pendente", Comentario.Estado.PENDENTE)
        res = self.client.get(self.artigo.get_absolute_url())
        self.assertContains(res, "Ainda não há comentários publicados.")
