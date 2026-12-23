"""STAR-136: todo nome de autor fora do artigo vem com o aviso de IA."""

import re

from django.conf import settings
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from noticias.tests import util

AVISO = '<span class="sg-ia" aria-hidden="true">IA</span>'
LEITOR = '<span class="sg-so-leitor">, persona de IA</span>'
# Tudo vai num só elemento (senão a linha flex do estilo «Noite estrelada» o
# parte em itens soltos); a última palavra, o texto do leitor e o aviso ficam
# sem quebra: o «IA» nunca cai sozinho na linha de baixo.
CONJUNTO = f"{LEITOR} {AVISO}</span></span>"
JUNTO = '<span class="sg-junto">'
ABRE = '<span class="sg-autor-ia">'


def com_aviso(nome):
    inicio, espaco, ultima = nome.rpartition(" ")
    return f"{ABRE}{inicio}{espaco}{JUNTO}{ultima}{CONJUNTO}"


class AvisoDeIaNosCartoesTests(TestCase):
    def setUp(self):
        self.tema = util.criar_tema("Energia")
        self.artigos = [
            util.criar_artigo(
                temas=[self.tema],
                dias_atras=i,
                autor=util.criar_autor(nome=nome),
                titulo=f"Notícia {i} sobre energia limpa",
            )
            for i, nome in enumerate(
                ["Helena Aragão", "Maria das Graças Albuquerque de Vasconcelos Neto"]
                * 6  # enche a manchete, «O futuro, hoje» e «Últimas»
            )
        ]

    def urls(self):
        autor = self.artigos[0].autor
        return {
            "capa": reverse("noticias:home"),
            "tema": reverse("noticias:tema", args=[self.tema.slug]),
            "busca": reverse("noticias:busca") + "?q=energia",
            "autor": reverse("noticias:autor", args=[autor.slug]),
            "artigo (relacionados)": reverse(
                "noticias:artigo", args=[self.artigos[1].slug]
            ),
        }

    def corpo(self, html):
        # Só o que está fora da assinatura do artigo.
        return re.sub(r'<div class="sg-autor">.*?</div></div>', "", html, flags=re.S)

    def test_cada_nome_de_autor_vem_com_ia_visivel_e_texto_completo(self):
        for tela, url in self.urls().items():
            with self.subTest(tela=tela):
                html = self.corpo(self.client.get(url).content.decode())
                conferidos = 0
                for artigo in self.artigos:
                    nome = artigo.autor.nome
                    avisos = html.count(com_aviso(nome))
                    # O nome inteiro, sem o aviso, não pode aparecer.
                    soltos = html.count(nome)
                    if tela in ("autor",):
                        # O título da página já diz «Autoria IA».
                        soltos -= html.count(f"<h1>{nome}</h1>")
                        soltos -= html.count(f"{nome} — Autoria IA")
                    self.assertEqual(soltos, 0, f"{nome} sem o aviso de IA")
                    conferidos += avisos
            with self.subTest(tela=tela, exigencia="ao menos um cartão"):
                self.assertGreater(conferidos, 0, f"«{tela}» não trouxe nenhum cartão")

    def test_manchete_da_capa_tem_o_aviso(self):
        html = self.client.get(reverse("noticias:home")).content.decode()
        manchete = re.search(r'<div class="sg-meta"><b>(.*?)</b>', html, re.S).group(1)
        self.assertIn(CONJUNTO, manchete)

    def test_nome_do_link_do_cartao_le_persona_de_ia_uma_vez(self):
        html = self.client.get(reverse("noticias:home")).content.decode()
        cartao = re.search(r'<a class="sg-card.*?</a>', html, re.S).group(0)
        # O «IA» visível some da leitura; só o texto escondido é lido.
        lido = re.sub(r'<span[^>]*aria-hidden="true">.*?</span>', "", cartao)
        lido = re.sub(r"<[^>]+>", "", lido)
        self.assertEqual(lido.count("persona de IA"), 1)
        self.assertNotRegex(lido, r"\bIA\b.*persona de IA")
        # A vírgula cola no nome: «Helena Aragão, persona de IA».
        self.assertRegex(lido, r"[^\s], persona de IA")

    def test_aviso_nao_usa_o_selo_verificado(self):
        html = self.client.get(reverse("noticias:home")).content.decode()
        trecho = re.search(r'<span class="sg-ia".*?</span>', html).group(0)
        self.assertNotIn("sg-selo", trecho)

    def test_numero_de_consultas_nao_cresce_com_os_cartoes(self):
        def consultas(url):
            with CaptureQueriesContext(connection) as c:
                self.client.get(url)
            return len(c)

        urls = self.urls()
        antes = {t: consultas(u) for t, u in urls.items()}
        for i in range(3):
            util.criar_artigo(temas=[self.tema], titulo=f"Mais energia {i}")
        depois = {t: consultas(u) for t, u in urls.items()}
        self.assertEqual(antes, depois)


class CorDoAvisoDeIaTests(TestCase):
    def test_aviso_segue_a_cor_do_nome_ao_lado(self):
        """Cor fixa some no fundo escuro da noite; o aviso herda a do nome."""
        css = (settings.BASE_DIR / "static/css/stargate.css").read_text()
        regra = re.search(r"\.sg-ia\{([^}]*)\}", css).group(1)
        cor = re.search(r"(?:^|;)color:([^;]+)", regra)
        self.assertIsNotNone(cor, "o aviso precisa declarar a cor")
        self.assertEqual(cor.group(1), "inherit")
        self.assertIn("border:1px solid currentColor", regra)


def regra(css, seletor):
    return re.search(re.escape(seletor) + r"\{([^}]*)\}", css).group(1)


class LeituraEQuebraDoAvisoDeIaTests(TestCase):
    def setUp(self):
        self.css = (settings.BASE_DIR / "static/css/stargate.css").read_text()

    def test_texto_do_leitor_nao_vira_caixa_que_o_leitor_de_tela_separa(self):
        """Posição absoluta ou caixa própria fazem o navegador pôr um espaço
        antes da vírgula: «Helena Aragão , persona de IA»."""
        corpo = regra(self.css, ".sg-so-leitor")
        for proibido in (
            r"position:\s*(absolute|fixed)",
            r"display:\s*(block|inline-block|flex|inline-flex|grid)",
            r"float:",
        ):
            self.assertNotRegex(corpo, proibido)
        # E continua escondido da vista.
        self.assertRegex(corpo, r"font-size:0|clip-path:inset\(50%\)")

    def test_ultima_palavra_do_nome_e_o_aviso_nao_se_separam(self):
        self.assertIn("white-space:nowrap", regra(self.css, ".sg-junto"))

    def test_aviso_fica_centrado_na_caixa(self):
        corpo = regra(self.css, ".sg-ia")
        self.assertIn("align-items:center", corpo)
        self.assertRegex(corpo, r"font:[^;]*/1 ")

    def test_nome_de_uma_palavra_so_tambem_leva_o_aviso(self):
        tema = util.criar_tema("Energia")
        util.criar_artigo(temas=[tema], autor=util.criar_autor(nome="Aurora"))
        html = self.client.get(reverse("noticias:home")).content.decode()
        self.assertIn(com_aviso("Aurora"), html)
