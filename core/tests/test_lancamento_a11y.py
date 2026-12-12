"""Passagem de lançamento (PR 1, 2.º commit): a11y média/baixa.

1. /museu/: o botão do mini-mapa (#mapa-bt) tem como nome o próprio texto
   visível (a sala atual) seguido da dica só para leitores (WCAG 2.5.3); o
   `.cartao-texto` rolável tem `role="region"` (aria-label permitido).
2. /museu/ sem salas (grafos) publicadas: o sóbrio mostra o mesmo corredor das
   séries que a cena; «O museu está sendo preparado» só quando não há nada.
3. Convite de aparência: o aria-label do «Agora não» começa pelo texto visível.
4. Ordem dos títulos: os rótulos do rodapé e do aside do artigo são h2 (antes h4
   sem h3), com o mesmo estilo de rótulo pequeno.
"""

import re
import shutil
import subprocess
from html.parser import HTMLParser

from django.conf import settings
from django.test import TestCase

from core.models import Serie
from core.tests.test_star85_entrar import ESTILOS_CSS, _regras
from noticias.tests.util import criar_artigo, criar_fonte, criar_tema

MUSEU = settings.BASE_DIR / "static/museu"
STARGATE_CSS = settings.BASE_DIR / "static/css/stargate.css"


def _niveis(html):
    return [int(n) for n in re.findall(r"<h([1-6])\b", html)]


class MuseuA11yTests(TestCase):
    def test_mapa_bt_preserva_rotulo_visivel_slot_e_dica(self):
        class BotaoMapa(HTMLParser):
            def __init__(self):
                super().__init__()
                self.atributos = {}
                self.partes = []
                self.slot = None
                self.atual = None

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "button":
                    self.atributos = attrs
                if tag == "span":
                    self.atual = attrs.get("id") or attrs.get("class")
                    if self.atual == "pos":
                        self.slot = attrs
                        self.partes.append(("pos", ""))

            def handle_endtag(self, tag):
                if tag == "span":
                    self.atual = None

            def handle_data(self, data):
                if self.atual:
                    self.partes.append((self.atual, data))

        app = (MUSEU / "app.js").read_text()
        trecho = re.search(r'<button[^>]*id="mapa-bt"[^>]*>.*?</button>', app)
        self.assertIsNotNone(trecho)
        botao = BotaoMapa()
        botao.feed(trecho.group(0))
        self.assertNotIn("aria-label", botao.atributos)
        self.assertNotIn("aria-labelledby", botao.atributos)
        self.assertEqual(
            botao.partes,
            [
                ("mapa-acao", "Abrir mapa"),
                ("pos", ""),
                ("so-leitor", " (tecla M)"),
            ],
        )
        nome = " ".join(texto.strip() for _, texto in botao.partes)
        self.assertTrue(nome.startswith("Abrir mapa"))
        self.assertIsNotNone(botao.slot)
        self.assertNotIn("hidden", botao.slot)
        self.assertNotEqual(botao.slot.get("aria-hidden"), "true")
        self.assertNotIn("so-leitor", botao.slot.get("class", "").split())
        self.assertIn("tecla M", nome)

    def test_cartao_texto_rolavel_e_uma_regiao(self):
        app = (MUSEU / "app.js").read_text()
        linha = next(x for x in app.splitlines() if "'cartao-texto'" in x)
        self.assertIn("role: 'region'", linha)
        self.assertIn("'aria-label': 'Conteúdo do bloco (rolável)'", linha)

    def test_sobrio_sem_salas_mostra_as_series_e_nao_o_aviso(self):
        Serie.objects.create(
            slug="ia-na-ficcao",
            titulo="A IA na ficção",
            resumo="Resumo fictício.",
            publicado=True,
        )
        html = self.client.get("/museu/").content.decode()
        principal = html[html.index('<main id="principal"') : html.index("</main>")]
        self.assertNotIn("sendo preparado", principal)
        self.assertIn('<h2 id="h-series">As séries do Stargate</h2>', principal)
        self.assertIn('<h3 id="t-ia-na-ficcao">A IA na ficção</h3>', principal)

    def test_museu_vazio_mantem_o_aviso(self):
        html = self.client.get("/museu/").content.decode()
        self.assertIn("O museu está sendo preparado. Volte em breve.", html)

    def test_sobrio_js_segue_a_mesma_regra(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node necessário para executar os módulos ES puros.")
        script = (
            "const {readFileSync}=await import('node:fs');"
            "const src=readFileSync(process.argv[1]+'/sobrio.js','utf8');"
            "const m=await import('data:text/javascript;base64,'"
            "+Buffer.from(src).toString('base64'));"
            "const vazio=m.htmlSobrio({series:[],noticias:[],grafo:null});"
            "const comSerie=m.htmlSobrio({series:[{slug:'s',titulo:'S',"
            "episodios:[]}],noticias:[],grafo:null});"
            "console.log(JSON.stringify([vazio.includes('sendo preparado'),"
            "comSerie.includes('sendo preparado')]));"
        )
        r = subprocess.run(
            [node, "--input-type=module", "-e", script, str(MUSEU)],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "[true,false]")


class ConviteEstiloTests(TestCase):
    def test_aria_label_do_agora_nao_comeca_pelo_texto_visivel(self):
        modelo = (
            settings.BASE_DIR / "noticias/templates/noticias/_estilos.html"
        ).read_text()
        botao = re.search(
            r"<button[^>]*data-fechar-convite[^>]*>([^<]*)</button>", modelo
        )
        visivel = botao.group(1).strip()
        rotulo = re.search(r'aria-label="([^"]*)"', botao.group(0)).group(1)
        self.assertEqual(visivel, "Agora não")
        self.assertTrue(rotulo.startswith(visivel), rotulo)


class OrdemDosTitulosTests(TestCase):
    def test_sem_h4_no_rodape_e_no_aside_e_sem_saltos(self):
        tema = criar_tema("Energia")
        artigo = criar_artigo(
            temas=[tema],
            corpo="<h2>Primeira parte</h2><p>Texto.</p>",
            porque_boa_noticia="<p>Porque sim.</p>",
        )
        artigo.fontes.add(criar_fonte(descricao="Outra afirmação."))
        for url in ("/", "/noticias/", f"/artigo/{artigo.slug}/"):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertNotIn("<h4", html)
                niveis = _niveis(html)
                saltos = [
                    (a, b)
                    for a, b in zip(niveis, niveis[1:], strict=False)
                    if b > a + 1
                ]
                self.assertEqual(saltos, [], niveis)
        html = self.client.get(f"/artigo/{artigo.slug}/").content.decode()
        for rotulo in (
            "Nesta notícia",
            "Fontes verificadas",
            "Por que isto é uma boa notícia",
        ):
            self.assertIn(f"<h2>{rotulo}</h2>", html)

    def test_css_mantem_o_estilo_de_rotulo_nos_h2(self):
        css = STARGATE_CSS.read_text()
        self.assertNotRegex(css, r"\.sg-(rodape|indice|caixa) h4")
        regras = {sel: corpo for sel, corpo, media in _regras(css) if media is None}
        for sel in (".sg-rodape h2", ".sg-indice h2,.sg-caixa h2"):
            with self.subTest(sel=sel):
                self.assertRegex(regras[sel], r"font:700 \.8125rem var\(--sg-sans\)")
                self.assertIn("text-transform:uppercase", regras[sel])
        estilos = ESTILOS_CSS.read_text()
        self.assertNotIn(".sg-rodape h4", estilos)
        self.assertEqual(estilos.count(".sg-rodape h2 {"), 2)
