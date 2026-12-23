from datetime import date

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from noticias.models import Artigo, NumeroDestaque

from .util import criar_artigo, criar_fonte, criar_tema, html_sem_estilos


class HomeTests(TestCase):
    def setUp(self):
        self.futuro = criar_tema("Futuro")
        self.energia = criar_tema("Energia")

    def get(self, **params):
        return self.client.get(reverse("noticias:home"), params)

    def test_home_200_em_pt_br_com_data_em_minuscula(self):
        resposta = self.get()
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'lang="pt-BR"')
        texto = resposta.content.decode()
        self.assertRegex(
            texto,
            r"<span>[a-záâãàéêíóôõúç\-]+, \d{1,2} de "
            r"[a-záâãàéêíóôõúç]+ de \d{4}</span>",
        )
        self.assertNotRegex(texto, r"<span>[A-Z][a-z\-]+, \d")

    def test_so_publicados_aparecem(self):
        criar_artigo(titulo="Visível")
        criar_artigo(titulo="Oculto rascunho", estado=Artigo.Estado.RASCUNHO)
        criar_artigo(titulo="Oculto verificado", estado=Artigo.Estado.VERIFICADO)
        resposta = self.get()
        self.assertContains(resposta, "Visível")
        self.assertNotContains(resposta, "Oculto")

    def test_manchete_e_o_artigo_em_destaque(self):
        criar_artigo(titulo="Notícia comum")
        criar_artigo(titulo="Grande destaque", destaque=True, dias_atras=3)
        resposta = self.get()
        self.assertEqual(resposta.context["manchete"].titulo, "Grande destaque")
        self.assertContains(resposta, "<h1>Grande destaque</h1>", html=True)

    def test_limites_e_paginacao(self):
        criar_artigo(titulo="Manchete", destaque=True)
        for d in range(1, 14):
            criar_artigo(dias_atras=d)
        resposta = self.get()
        self.assertEqual(len(resposta.context["futuro_hoje"]), 4)
        self.assertEqual(len(resposta.context["ultimas"]), 6)
        self.assertContains(resposta, "?pagina=2#ultimas")
        # Sem repetir os já exibidos acima.
        mostrados = {a.pk for a in resposta.context["futuro_hoje"]}
        self.assertFalse(mostrados & {a.pk for a in resposta.context["ultimas"]})
        pagina2 = self.get(pagina=2)
        self.assertEqual(pagina2.status_code, 200)
        self.assertEqual(pagina2.context["ultimas"].number, 2)

    def test_numeros_em_destaque_ativos(self):
        NumeroDestaque.objects.create(
            valor="89%",
            texto="de queda",
            fonte_texto="Painel fictício",
            tema=self.energia,
        )
        NumeroDestaque.objects.create(
            valor="0%", texto="inativo", fonte_texto="X", ativo=False
        )
        resposta = self.get()
        self.assertContains(resposta, "Boas notícias em números")
        self.assertContains(resposta, "<strong>89%</strong>", html=True)
        self.assertNotContains(resposta, "inativo")

    def test_newsletter_guarda_inscricao_sem_envio(self):
        resposta = self.get()
        texto = html_sem_estilos(resposta)
        self.assertContains(resposta, 'class="sg-news"')
        self.assertIn(
            '<form class="sg-form sg-form--news" method="post" '
            f'action="{reverse("newsletter:inscrever")}" novalidate>',
            texto,
        )
        self.assertIn("csrfmiddlewaretoken", texto)
        self.assertNotIn("onsubmit", texto)
        self.assertIn("Ainda não enviamos e-mails", texto)
        self.assertNotIn("disabled", texto)

    def test_base_da_luz_ligada_na_home(self):
        texto = self.get().content.decode()
        self.assertIn("css/luz.css", texto)
        self.assertIn("js/luz.js", texto)
        # o luz.css vem depois do stargate.css
        self.assertLess(texto.index("css/stargate.css"), texto.index("css/luz.css"))

    def test_botoes_e_cartoes_com_data_luz_e_desativado_sem(self):
        criar_artigo(titulo="Manchete")
        criar_artigo(titulo="Cartão com luz")
        texto = self.get().content.decode()
        # cabeçalho uniforme: Ser avisado e Entrar levam data-luz="botao"
        self.assertIn('class="sg-btn sg-btn--coral" data-luz="botao" href', texto)
        self.assertIn('data-luz="botao" href', texto)
        self.assertIn('data-luz="cartao"', texto)
        # o botão da newsletter, agora ativo, leva a luz como os outros
        self.assertIn(
            '<button class="sg-btn sg-btn--coral" type="submit" data-luz="botao">'
            "Quero ser avisado",
            texto,
        )

    def test_rodape_cita_fontes_datadas_e_ficcao_marcada(self):
        resposta = self.get()
        self.assertContains(
            resposta,
            "As notícias citam fontes abertas e datadas. "
            "Séries e histórias marcadas como ficção são ficção.",
        )
        self.assertNotContains(resposta, "Todo o conteúdo deste protótipo é fictício")

    def test_fallback_svg_sem_imagem_e_img_com_imagem(self):
        criar_artigo(temas=[self.futuro], destaque=True)
        self.assertContains(self.get(), "<svg", status_code=200)
        Artigo.objects.update(imagem_url="https://exemplo.org/foto.jpg")
        resposta = self.get()
        self.assertContains(resposta, 'src="https://exemplo.org/foto.jpg"')

    def test_home_vazia_nao_quebra(self):
        resposta = self.get()
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn("sg-manchete", html_sem_estilos(resposta))
        self.assertNotIn("luz-ceu", html_sem_estilos(resposta))

    def test_home_com_manchete_tem_a_atmosfera(self):
        criar_artigo(titulo="Manchete com céu")
        texto = html_sem_estilos(self.get())
        self.assertIn('<div class="luz-ceu" data-luz="ceu" data-fase="tarde">', texto)
        self.assertEqual(texto.count("<i data-f="), 5)
        for fase in ("madrugada", "manha", "tarde", "crepusculo", "noite"):
            self.assertIn(f'<i data-f="{fase}">', texto)
        # o céu embrulha a manchete e fecha depois dela
        self.assertLess(texto.index("luz-ceu"), texto.index("sg-manchete"))
        self.assertLess(texto.index("sg-manchete"), texto.index("</section></div>"))

    def test_fase_posta_antes_da_pintura_por_script_sem_defer(self):
        criar_artigo(titulo="Manchete com céu")
        texto = html_sem_estilos(self.get())
        inicio = texto.index("document.currentScript.parentNode.setAttribute")
        abertura = texto.rindex("<script", 0, inicio)
        # sem src nem defer
        self.assertEqual(texto[abertura : abertura + 8], "<script>")
        self.assertLess(inicio, texto.index("sg-manchete"))

    def test_nav_de_temas_com_links(self):
        resposta = self.get()
        self.assertContains(resposta, reverse("noticias:tema", args=["futuro"]))
        self.assertContains(resposta, reverse("noticias:tema", args=["energia"]))

    def test_home_vazia(self):
        resposta = self.client.get(reverse("noticias:home"))
        self.assertContains(resposta, "Ainda não há outras notícias publicadas.")


class TemaTests(TestCase):
    def test_lista_so_publicados_do_tema_com_aria_current(self):
        clima, ia = criar_tema("Clima"), criar_tema("IA")
        criar_artigo(titulo="Do clima", temas=[clima])
        criar_artigo(titulo="Da IA", temas=[ia])
        criar_artigo(
            titulo="Clima oculto", temas=[clima], estado=Artigo.Estado.RASCUNHO
        )
        resposta = self.client.get(reverse("noticias:tema", args=["clima"]))
        self.assertContains(resposta, "Do clima")
        self.assertNotContains(resposta, "Da IA")
        self.assertNotContains(resposta, "Clima oculto")
        self.assertContains(resposta, 'aria-current="page">Clima</a>')

    def test_tema_inexistente_404(self):
        resposta = self.client.get(reverse("noticias:tema", args=["nada"]))
        self.assertEqual(resposta.status_code, 404)

    def test_artigo_inexistente_404(self):
        resposta = self.client.get(reverse("noticias:artigo", args=["nada-aqui"]))
        self.assertEqual(resposta.status_code, 404)

    def test_tema_vazio(self):
        criar_tema("Vazio")
        resposta = self.client.get(reverse("noticias:tema", args=["vazio"]))
        self.assertContains(resposta, "Ainda não há notícias publicadas neste tema.")

    def test_paginacao_tema(self):
        tema = criar_tema("Paginado")
        for d in range(1, 14):
            criar_artigo(temas=[tema], dias_atras=d)
        resposta = self.client.get(reverse("noticias:tema", args=["paginado"]))
        self.assertContains(resposta, "?pagina=2")


class ArtigoTests(TestCase):
    def setUp(self):
        self.energia = criar_tema("Energia")
        self.saude = criar_tema("Saúde")
        self.artigo = criar_artigo(
            titulo="Rede do amanhã",
            temas=[self.energia],
            fontes=3,
            corpo=(
                "<p>Abertura.</p><h2>Primeira parte</h2><p>a</p>"
                "<h2>Segunda parte</h2><p>b</p>"
            ),
            porque_boa_noticia="<p>Porque sim.</p>",
        )

    def get(self, artigo=None):
        return self.client.get((artigo or self.artigo).get_absolute_url())

    def test_indice_destina_cada_secao_a_uma_ancora_unica(self):
        self.artigo.corpo = (
            '<p id="etapa-2">Referência editorial</p>'
            '<h2>Etapa</h2><h2 id="etapa">Outra seção</h2>'
        )
        self.artigo.save(update_fields=["corpo"])
        resposta = self.get()
        self.assertContains(resposta, '<h2 id="etapa-3">Etapa</h2>', html=True)
        self.assertContains(resposta, '<h2 id="etapa">Outra seção</h2>', html=True)
        self.assertContains(
            resposta, '<a class="on" href="#etapa-3">Etapa</a>', html=True
        )
        self.assertContains(resposta, '<a href="#etapa">Outra seção</a>', html=True)
        self.assertEqual(resposta.content.decode().count('id="etapa"'), 1)

    def test_artigo_200_com_autor_e_funcao(self):
        resposta = self.get()
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "<h1>Rede do amanhã</h1>", html=True)
        self.assertContains(resposta, "Helena Aragão")
        self.assertContains(resposta, ", repórter de energia")
        self.assertContains(resposta, "5 min de leitura")

    def test_nao_publicado_da_404(self):
        for estado in (Artigo.Estado.RASCUNHO, Artigo.Estado.VERIFICADO):
            outro = criar_artigo(estado=estado)
            self.assertEqual(self.get(outro).status_code, 404)
        resposta = self.client.get(reverse("noticias:artigo", args=["inexistente"]))
        self.assertEqual(resposta.status_code, 404)

    def test_selo_com_contagem_e_ancora_para_validacao(self):
        resposta = self.get()
        self.assertContains(resposta, 'href="#validacao-de-fatos"')
        self.assertContains(resposta, "Verificado · 3 fontes")
        self.assertContains(resposta, 'id="validacao-de-fatos"')

    def test_selo_no_singular_e_abaixo_da_linha_do_autor(self):
        unico = criar_artigo(fontes=1)
        texto = html_sem_estilos(self.get(unico))
        self.assertIn("Verificado · 1 fonte<", texto)
        self.assertLess(texto.index('class="sg-autor"'), texto.index("sg-selo-link"))

    def test_indice_gerado_dos_h2(self):
        resposta = self.get()
        self.assertContains(
            resposta, '<h2 id="primeira-parte">Primeira parte</h2>', html=True
        )
        self.assertContains(resposta, 'href="#segunda-parte"')
        self.assertEqual(
            resposta.context["indice"],
            [("primeira-parte", "Primeira parte"), ("segunda-parte", "Segunda parte")],
        )

    def test_fontes_e_validacao_de_fatos(self):
        resposta = self.get()
        for fonte in self.artigo.fontes.all():
            self.assertContains(resposta, f'href="{fonte.url}"', count=2)
            self.assertContains(resposta, fonte.descricao)
        self.assertContains(resposta, "Fontes verificadas")
        self.assertContains(resposta, "Validação de fatos")
        self.assertNotContains(
            resposta, "verificado</span>"
        )  # só o selo único, com a data
        self.assertContains(resposta, "Verificado em <time", count=1)

    def test_fonte_nao_confiavel_tira_o_selo_e_nao_aparece(self):
        misto = criar_artigo(fontes=2)
        intrusa = criar_fonte(
            nome="Fonte duvidosa", descricao="Sem lastro.", confiavel=False
        )
        misto.fontes.add(intrusa)
        resposta = self.get(misto)
        self.assertNotContains(resposta, "Verificado")
        self.assertNotContains(resposta, "Validação de fatos")
        self.assertNotContains(resposta, "Fonte duvidosa")
        self.assertNotContains(resposta, intrusa.url)
        # As confiáveis continuam listadas, mas sem o título «verificadas».
        self.assertContains(resposta, "<h2>Fontes</h2>", html=True)
        for fonte in misto.fontes.filter(confiavel=True):
            self.assertContains(resposta, f'href="{fonte.url}"', count=1)

    def test_fonte_sem_data_tira_o_selo(self):
        artigo = criar_artigo(fontes=2)
        sem_data = criar_fonte(nome="Fonte sem data", data=None)
        artigo.fontes.add(sem_data)
        resposta = self.get(artigo)
        self.assertNotContains(resposta, "Verificado")
        self.assertNotContains(resposta, "Validação de fatos")
        self.assertNotContains(resposta, 'href="#validacao-de-fatos"')
        self.assertContains(resposta, "Fonte sem data")
        self.assertFalse(resposta.context["verificado"])

    def test_todas_datadas_e_confiaveis_mostram_a_data(self):
        artigo = criar_artigo(fontes=0)
        artigo.fontes.add(criar_fonte(data=date(2026, 11, 3)))
        artigo.fontes.add(criar_fonte(data=date(2026, 5, 21)))
        resposta = self.get(artigo)
        self.assertTrue(resposta.context["verificado"])
        self.assertContains(resposta, "Verificado · 2 fontes")
        # Na lista «Fontes verificadas» e na tabela de validação.
        self.assertContains(
            resposta, '<time datetime="2026-11-03">3 nov. 2026</time>', count=2
        )
        self.assertContains(
            resposta, '<time datetime="2026-05-21">21 mai. 2026</time>', count=2
        )

    def test_sem_fonte_confiavel_sem_selo_nem_quadro(self):
        so_duvidosa = criar_artigo(fontes=0)
        so_duvidosa.fontes.add(criar_fonte(confiavel=False))
        resposta = self.get(so_duvidosa)
        self.assertNotContains(resposta, "Verificado")
        self.assertNotContains(resposta, "Fontes verificadas")
        self.assertNotContains(resposta, "Validação de fatos")

    def test_porque_boa_noticia_so_com_texto(self):
        self.assertContains(self.get(), "Porque sim.")
        sem = criar_artigo(fontes=1)
        self.assertNotContains(self.get(sem), "Por que isto é uma boa notícia")

    def test_continue_lendo_so_do_mesmo_tema_e_sem_o_proprio(self):
        mesmo = criar_artigo(titulo="Mesmo tema", temas=[self.energia], dias_atras=1)
        criar_artigo(titulo="Outro tema", temas=[self.saude], dias_atras=1)
        resposta = self.get()
        self.assertContains(resposta, "Continue lendo")
        self.assertEqual(resposta.context["relacionados"], [mesmo])
        self.assertNotContains(resposta, "Outro tema")
        self.assertContains(resposta, reverse("noticias:artigo", args=[mesmo.slug]))

    def test_data_em_minuscula_e_por_extenso(self):
        texto = self.get().content.decode()
        self.assertIn("domingo, 18 de outubro de 2026", texto)

    def test_aria_current_no_tema_do_artigo(self):
        self.assertContains(self.get(), 'aria-current="page">Energia</a>')

    def test_fallback_svg_sem_imagem(self):
        resposta = self.get()
        self.assertContains(resposta, '<svg viewBox="0 0 1000 600"')
        self.assertContains(resposta, "Ilustração abstrata do tema energia")

    def test_imagem_url_substitui_o_svg(self):
        Artigo.objects.filter(pk=self.artigo.pk).update(
            imagem_url="https://exemplo.org/a.jpg"
        )
        resposta = self.get()
        self.assertContains(resposta, 'src="https://exemplo.org/a.jpg"')
        self.assertNotContains(resposta, "Ilustração abstrata do tema energia")

    def test_artigo_sem_newsletter_e_com_script_do_indice(self):
        resposta = self.get()
        self.assertNotContains(resposta, 'class="sg-news"')
        self.assertContains(resposta, "sg-indice details")


class FixtureDemoTests(TestCase):
    def setUp(self):
        call_command("loaddata", "stargate_demo", verbosity=0)

    def test_fixture_carrega_com_rascunho_e_numeros(self):
        self.assertGreaterEqual(Artigo.objects.filter(estado="publicado").count(), 9)
        self.assertTrue(Artigo.objects.filter(estado="rascunho").exists())
        self.assertEqual(NumeroDestaque.objects.count(), 4)

    def test_home_com_a_fixture(self):
        resposta = self.client.get(reverse("noticias:home"))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(
            resposta.context["manchete"].titulo,
            "A rede elétrica do amanhã já está *acendendo*",
        )
        self.assertContains(resposta, '<em class="sg-realce">acendendo</em>')
        self.assertEqual(len(resposta.context["futuro_hoje"]), 4)
        self.assertEqual(len(resposta.context["ultimas"]), 6)
        self.assertNotContains(resposta, "ainda não foi verificada")

    def test_artigo_destaque_renderiza(self):
        destaque = Artigo.objects.get(destaque=True, estado="publicado")
        resposta = self.client.get(destaque.get_absolute_url())
        self.assertEqual(resposta.status_code, 200)
        # As fontes fictícias da demo não são confiáveis: sem selo nem listagem.
        self.assertNotContains(resposta, "Verificado · 3 fontes")
        self.assertNotContains(resposta, "<h2>Fontes</h2>", html=True)
        self.assertContains(resposta, '<h2 id="a1">O que mudou</h2>', html=True)
        self.assertContains(resposta, "<blockquote>")
        self.assertEqual(len(resposta.context["indice"]), 4)

    def test_rascunho_da_fixture_da_404(self):
        rascunho = Artigo.objects.get(estado="rascunho")
        self.assertEqual(self.client.get(rascunho.get_absolute_url()).status_code, 404)


RODAPE_NOVO = (
    "As notícias citam fontes abertas e datadas. "
    "Séries e histórias marcadas como ficção são ficção."
)
RODAPE_ANTIGO = "Todo o conteúdo deste protótipo é fictício"
SELO_FICCAO = '<span class="sg-selo sg-selo--ficcao">FICÇÃO</span>'


class RodapeTests(TestCase):
    def test_rodape_novo_nas_paginas_base(self):
        tema = criar_tema("Clima")
        artigo = criar_artigo(temas=[tema])
        urls = [
            reverse("core:home"),
            reverse("noticias:home"),
            reverse("noticias:tema", args=["clima"]),
            artigo.get_absolute_url(),
            reverse("leitores:entrar"),
            reverse("leitores:criar"),
        ]
        for url in urls:
            with self.subTest(url=url):
                resposta = self.client.get(url)
                self.assertEqual(resposta.status_code, 200)
                self.assertContains(resposta, RODAPE_NOVO)
                self.assertNotContains(resposta, RODAPE_ANTIGO)


class LinkNumerosRodapeTests(TestCase):
    LINK = 'href="/noticias/#numeros"'
    URLS = ["/noticias/", "/"]

    def _confere(self, com_link):
        for url in self.URLS:
            with self.subTest(url=url):
                resposta = self.client.get(url)
                self.assertEqual(resposta.status_code, 200)
                if com_link:
                    self.assertContains(resposta, self.LINK)
                else:
                    self.assertNotContains(resposta, self.LINK)
                    self.assertNotContains(resposta, "Boas notícias em números")

    def test_link_aparece_com_numero_ativo(self):
        NumeroDestaque.objects.create(valor="89%", texto="queda", fonte_texto="Painel")
        self._confere(True)
        self.assertContains(self.client.get("/noticias/"), 'id="numeros"')

    def test_link_some_so_com_numeros_inativos(self):
        NumeroDestaque.objects.create(
            valor="0%", texto="x", fonte_texto="X", ativo=False
        )
        self._confere(False)

    def test_link_some_sem_numeros(self):
        self._confere(False)


class SeloFiccaoTests(TestCase):
    def setUp(self):
        self.tema = criar_tema("Futuro")

    def test_artigo_de_ficcao_mostra_selo_na_pagina(self):
        artigo = criar_artigo(titulo="O que é a Igreja Stargate", ficcao=True)
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertContains(resposta, SELO_FICCAO, count=1)
        self.assertContains(resposta, "Esta história é ficção, não uma notícia.")

    def test_artigo_de_ficcao_mostra_selo_nas_listas(self):
        criar_artigo(titulo="Ficção na lista", temas=[self.tema], ficcao=True)
        criar_artigo(titulo="Manchete comum", destaque=True, dias_atras=1)
        for url in (
            reverse("noticias:home"),
            reverse("noticias:tema", args=["futuro"]),
        ):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), SELO_FICCAO, count=1)

    def test_manchete_de_ficcao_mostra_selo(self):
        criar_artigo(titulo="Manchete ficção", destaque=True, ficcao=True)
        resposta = self.client.get(reverse("noticias:home"))
        self.assertEqual(resposta.context["manchete"].titulo, "Manchete ficção")
        self.assertContains(resposta, SELO_FICCAO, count=1)

    def test_artigo_de_ficcao_nao_mostra_quadro_de_verificacao(self):
        artigo = criar_artigo(titulo="História", fontes=2, ficcao=True)
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertContains(resposta, "Ficção: não há afirmações a verificar.")
        self.assertNotContains(resposta, "Verificado · 2 fontes")
        self.assertNotContains(resposta, "Fontes verificadas")
        self.assertNotContains(resposta, '<span class="sg-selo">verificado</span>')
        self.assertNotContains(resposta, "Verificado antes da publicação")

    def test_quadro_de_fatos_cita_fontes_datadas(self):
        artigo = criar_artigo(fontes=2)
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertContains(resposta, "Cada afirmação liga à fonte aberta e datada.")
        self.assertNotContains(resposta, "Todos os dados deste protótipo são fictícios")
        self.assertNotContains(resposta, "não há afirmações a verificar")

    def test_artigo_normal_nao_mostra_selo(self):
        artigo = criar_artigo(temas=[self.tema])
        criar_artigo(temas=[self.tema], destaque=True)
        for url in (
            artigo.get_absolute_url(),
            reverse("noticias:home"),
            reverse("noticias:tema", args=["futuro"]),
        ):
            with self.subTest(url=url):
                resposta = self.client.get(url)
                self.assertNotIn("sg-selo--ficcao", html_sem_estilos(resposta))
                self.assertNotContains(resposta, "FICÇÃO")

    def test_indice_e_comentarios_de_ficcao_dizem_historia(self):
        corpo = "<p>Abertura.</p><h2>Parte um</h2><p>Texto.</p>"
        artigo = criar_artigo(corpo=corpo, ficcao=True)
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertContains(resposta, "<summary>Nesta história</summary>")
        self.assertContains(resposta, 'aria-label="Índice da história"')
        self.assertContains(resposta, "Comente esta história")
        self.assertNotContains(resposta, "Nesta notícia")
        self.assertNotContains(resposta, "Comente esta reportagem")

    def test_indice_e_comentarios_de_artigo_normal_dizem_noticia(self):
        corpo = "<p>Abertura.</p><h2>Parte um</h2><p>Texto.</p>"
        artigo = criar_artigo(corpo=corpo)
        resposta = self.client.get(artigo.get_absolute_url())
        self.assertContains(resposta, "<summary>Nesta notícia</summary>")
        self.assertContains(resposta, 'aria-label="Índice da notícia"')
        self.assertContains(resposta, "Comente esta reportagem")
        self.assertNotContains(resposta, "Nesta história")


class CapitularTests(TestCase):
    SEM = 'class="sg-corpo sg-corpo--sem-capitular"'

    def test_corpo_que_abre_em_negrito_fica_sem_capitular(self):
        for corpo in (
            "<p><strong>FICÇÃO.</strong> Este texto é inventado.</p>",
            '<p class="x"> <b>Nota.</b> Texto.</p>',
            "<h2>Antes</h2><p><STRONG>Aviso.</STRONG> Texto.</p>",
        ):
            with self.subTest(corpo=corpo):
                artigo = criar_artigo(corpo=corpo, ficcao=True)
                resposta = self.client.get(artigo.get_absolute_url())
                self.assertContains(resposta, self.SEM)

    def test_corpo_que_abre_em_texto_mantem_capitular(self):
        for corpo, ficcao in (
            ("<p>Texto <strong>forte</strong> depois.</p>", False),
            ("<p>Era uma vez.</p>", True),
            ("<p><em>Itálico</em> não parte nada.</p>", False),
            ("", False),
        ):
            with self.subTest(corpo=corpo):
                artigo = criar_artigo(corpo=corpo, ficcao=ficcao)
                resposta = self.client.get(artigo.get_absolute_url())
                self.assertContains(resposta, 'class="sg-corpo"')
                self.assertNotIn("sg-corpo--sem-capitular", html_sem_estilos(resposta))
