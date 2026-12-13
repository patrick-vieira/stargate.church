from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse

from core.acesso import MEMBROS
from core.models import Episodio, PostImersivo, Serie

FIXTURES = [
    "imersivo_hub_decadas",  # hub genérico; o hub «atmosfera:hub» tem testes próprios
    "maquina_fria",
    "guerra_maquinas",
    "ser_humano",
    "ia_afetiva",
    "escolhas",
    "quase_presente",
    "leis_robos_livros",
    "placar_post",
    "serie_ia_na_ficcao",
]


def tornar_fixtures_imersivas_publicas():
    for modelo in (Serie, Episodio, PostImersivo):
        modelo.objects.filter(publicado=True).update(visibilidade="publico")


class SerieFixtureTests(TestCase):
    fixtures = FIXTURES

    def test_episodios_0_a_8(self):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        self.assertEqual(
            list(serie.episodios.values_list("numero", flat=True)), list(range(9))
        )

    def test_episodio_zero_e_o_hub(self):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        self.assertEqual(serie.episodios.get(numero=0).post, serie.hub)


class RotasTests(TestCase):
    fixtures = FIXTURES

    @classmethod
    def setUpTestData(cls):
        tornar_fixtures_imersivas_publicas()

    def test_portal_destaca_episodio_publicado_e_preserva_destinos(self):
        html = self.client.get(reverse("core:home"))
        primeiro = reverse("core:episodio", args=["ia-na-ficcao", "a-maquina-fria"])
        self.assertContains(
            html, '<h1 id="landing-titulo">A IA na ficção</h1>', html=True
        )
        self.assertContains(html, f'href="{primeiro}">Começar por A máquina fria')
        self.assertContains(html, 'href="#series">Ver os episódios')
        self.assertContains(html, 'id="series"')
        self.assertContains(html, 'href="/noticias/">Notícias')
        texto = html.content.decode()
        self.assertLess(texto.index("</main>"), texto.index("data-convite-estilo"))
        self.assertIn('id="assinar"', texto)

    def test_portal_omite_capitulos_nao_publicados_e_nao_troca_o_inicio(self):
        Episodio.objects.filter(slug="a-maquina-fria").update(publicado=False)
        PostImersivo.objects.filter(slug="a-ia-afetiva").update(publicado=False)
        html = self.client.get(reverse("core:home"))
        self.assertNotContains(html, "Começar por")
        self.assertNotContains(html, "a-maquina-fria/")
        self.assertNotContains(html, "a-ia-afetiva/")
        self.assertContains(html, 'href="#series">Ver os episódios')
        self.assertContains(html, "Escolhas da máquina")

    def test_portal_nao_destaca_serie_quando_o_hub_e_rascunho(self):
        serie = Serie.objects.get(slug="ia-na-ficcao")
        PostImersivo.objects.filter(pk=serie.hub_id).update(publicado=False)
        html = self.client.get(reverse("core:home"))
        self.assertNotContains(html, "Começar por")
        self.assertNotContains(html, 'href="/series/ia-na-ficcao/')
        self.assertContains(html, "Séries publicadas")

    def test_portal_exibe_o_mesmo_acervo_publico_nos_tres_perfis(self):
        conta = get_user_model()
        leitor = conta.objects.create_user("leitor-ficticio")
        titular = conta.objects.create_user("titular-ficticio")
        Group.objects.create(name=MEMBROS).user_set.add(titular)

        serie = Serie.objects.get(slug="ia-na-ficcao")
        primeiro = serie.episodios.get(numero=1)
        Episodio.objects.filter(pk=primeiro.pk).update(visibilidade="membros")
        guia_privado = serie.episodios.get(slug="a-ia-afetiva")
        PostImersivo.objects.filter(pk=guia_privado.post_id).update(
            visibilidade="membros", titulo="Texto privado distinto"
        )
        outra = Serie.objects.create(
            slug="serie-reservada", titulo="Série reservada", publicado=True
        )
        post = PostImersivo.objects.create(
            slug="post-avulso",
            titulo="Post avulso",
            publicado=True,
            visibilidade="publico",
        )
        Episodio.objects.create(
            serie=outra,
            post=post,
            numero=1,
            slug="post-avulso",
            publicado=True,
            visibilidade="publico",
        )

        for perfil, usuario in (
            ("visitante", None),
            ("conta comum", leitor),
            ("membro", titular),
        ):
            with self.subTest(perfil=perfil):
                cliente = Client()
                if usuario:
                    cliente.force_login(usuario)
                html = cliente.get(reverse("core:home"))
                self.assertContains(html, "Guia de episódios")
                self.assertContains(html, "Escolhas da máquina")
                self.assertContains(html, 'aria-label="Episódios de A IA na ficção"')
                self.assertNotContains(html, "Começar por")
                self.assertNotContains(html, primeiro.get_absolute_url())
                self.assertNotContains(html, guia_privado.get_absolute_url())
                self.assertNotContains(html, guia_privado.titulo)
                self.assertNotContains(html, "Texto privado distinto")
                self.assertNotContains(html, outra.titulo)
                PostImersivo.objects.filter(pk=serie.hub_id).update(
                    visibilidade="membros"
                )
                sem_hub = cliente.get(reverse("core:home"))
                self.assertContains(sem_hub, "Séries publicadas")
                self.assertNotContains(sem_hub, serie.get_absolute_url())
                self.assertNotContains(
                    sem_hub, 'aria-label="Episódios de A IA na ficção"'
                )
                PostImersivo.objects.filter(pk=serie.hub_id).update(
                    visibilidade="publico"
                )

    def test_serie_200_renderiza_o_hub(self):
        r = self.client.get("/series/ia-na-ficcao/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'data-efeito="linha-tempo:decadas"')

    def test_hub_liga_aos_episodios_novos(self):
        r = self.client.get("/series/ia-na-ficcao/")
        self.assertContains(r, 'href="/series/ia-na-ficcao/a-maquina-fria/"')
        self.assertContains(r, 'href="/series/ia-na-ficcao/escolhas-da-maquina/"')
        self.assertContains(r, 'href="/series/ia-na-ficcao/o-quase-presente/"')
        self.assertNotContains(r, 'href="/imersivo/')
        self.assertContains(r, 'href="/series/ia-na-ficcao/o-placar/"')

    def test_hub_post_5_entrou_com_link(self):
        r = self.client.get("/series/ia-na-ficcao/")
        self.assertContains(r, 'href="/series/ia-na-ficcao/leis-robos-e-livros/"')

    def test_hub_estacoes_sem_destino_dizem_em_breve(self):
        r = self.client.get("/series/ia-na-ficcao/")
        # R.U.R., Asimov e Turing; o quase-presente e o placar já têm link.
        self.assertContains(r, 'class="im-breve">em breve</span>', count=2)

    def test_hub_svg_sem_virgula_decimal(self):
        import re

        from django.utils import translation

        with translation.override("pt-br"):
            html = self.client.get("/series/ia-na-ficcao/").content.decode()
        self.assertIsNone(re.search(r'\b(cx|cy|x)="\d+,\d', html))

    def test_hub_contagem_bate_com_a_grelha(self):
        import re

        html = self.client.get("/series/ia-na-ficcao/").content.decode()
        n = int(re.search(r"Série · (\d+) posts", html).group(1))
        grelha = html.split('class="im-grelha"')[1].split("</ol>")[0]
        self.assertEqual(n, grelha.count("<li "))

    def test_hub_cartao_do_post_1_leva_a_capa(self):
        html = self.client.get("/series/ia-na-ficcao/").content.decode()
        self.assertEqual(html.count("im-post--capa-1"), 1)
        r = self.client.get("/series/ia-na-ficcao/a-maquina-fria/")
        self.assertContains(r, "view-transition-name:capa-post-1", count=1)

    def test_hub_sobrolho_e_h1_da_serie(self):
        r = self.client.get("/series/ia-na-ficcao/")
        self.assertContains(r, "Série · 8 posts · 1920 → 2026")
        self.assertNotContains(r, "Post imersivo")
        self.assertContains(r, '<h1 class="im-titulo-hub">')

    def test_hub_arte_distinta_por_estacao(self):
        from core.models import Ato

        ato = Ato.objects.get(pk=401)
        formas = [(e["forma"], e["variante"]) for e in ato.estacoes]
        self.assertEqual(len(set(formas)), len(formas))

    def test_episodios_200(self):
        for slug, tpl in [
            ("a-maquina-fria", "core/imersivo_maquina_fria.html"),
            ("o-medo-da-guerra-das-maquinas", "core/imersivo_guerra_maquinas.html"),
            ("o-que-e-ser-humano", "core/imersivo_ser_humano.html"),
            ("a-ia-afetiva", "core/imersivo_ia_afetiva.html"),
            ("escolhas-da-maquina", "core/imersivo_escolhas.html"),
            ("o-placar", "core/imersivo_placar.html"),
            ("o-quase-presente", "core/imersivo_quase_presente.html"),
        ]:
            with self.subTest(slug=slug):
                r = self.client.get(f"/series/ia-na-ficcao/{slug}/")
                self.assertEqual(r.status_code, 200)
                self.assertTemplateUsed(r, tpl)

    def test_navegacao_entre_posts_usa_rota_nova(self):
        r = self.client.get("/series/ia-na-ficcao/o-medo-da-guerra-das-maquinas/")
        self.assertContains(r, 'href="/series/ia-na-ficcao/o-que-e-ser-humano/"')
        self.assertNotContains(r, "/imersivo/o-que-e-ser-humano/")

    def test_episodio_zero_redireciona_para_a_serie(self):
        r = self.client.get("/series/ia-na-ficcao/a-serie/")
        self.assertRedirects(
            r, "/series/ia-na-ficcao/", status_code=301, fetch_redirect_response=False
        )

    def test_301_do_imersivo_para_episodio(self):
        r = self.client.get("/imersivo/a-maquina-fria/")
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r["Location"], "/series/ia-na-ficcao/a-maquina-fria/")

    def test_301_do_hub_para_a_serie(self):
        r = self.client.get("/imersivo/ia-na-ficcao/")
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r["Location"], "/series/ia-na-ficcao/")

    def test_404_serie_inexistente(self):
        self.assertEqual(self.client.get("/series/nada/").status_code, 404)
        self.assertEqual(self.client.get("/series/nada/x/").status_code, 404)

    def test_404_episodio_inexistente(self):
        self.assertEqual(self.client.get("/series/ia-na-ficcao/x/").status_code, 404)

    def test_404_episodio_sem_post_ou_nao_publicado(self):
        Episodio.objects.filter(slug="o-placar").update(publicado=False)
        r = self.client.get("/series/ia-na-ficcao/o-placar/")
        self.assertEqual(r.status_code, 404)

    def test_404_episodio_com_post_rascunho(self):
        PostImersivo.objects.filter(slug="a-maquina-fria").update(publicado=False)
        r = self.client.get("/series/ia-na-ficcao/a-maquina-fria/")
        self.assertEqual(r.status_code, 404)

    def test_404_serie_nao_publicada(self):
        Serie.objects.update(publicado=False)
        self.assertEqual(self.client.get("/series/ia-na-ficcao/").status_code, 404)
        self.assertEqual(
            self.client.get("/series/ia-na-ficcao/a-maquina-fria/").status_code, 404
        )

    def test_imersivo_sem_serie_continua_a_servir(self):
        Serie.objects.update(publicado=False)
        r = self.client.get(reverse("core:imersivo", args=["a-maquina-fria"]))
        self.assertEqual(r.status_code, 200)

    def test_imersivo_inexistente_404(self):
        self.assertEqual(self.client.get("/imersivo/nada/").status_code, 404)

    def test_episodio_nao_publicado_nao_redireciona(self):
        Episodio.objects.filter(slug="a-maquina-fria").update(publicado=False)
        r = self.client.get("/imersivo/a-maquina-fria/")
        self.assertEqual(r.status_code, 200)
