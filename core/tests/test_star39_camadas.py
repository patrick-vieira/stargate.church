"""STAR-39: camadas IA (fundo/meio/frente) nos imersivos da série «A IA na ficção».

O render do Django não aplica CSS; os testes provam o contrato no HTML, no CSS e no JS:
1. cada imersivo (menos o placar, sem imagens por régua de design) inclui as
   camadas, decorativas;
2. todas as imagens referenciadas existem em static/, em AVIF e WebP, 960 e 1920;
3. o meio dos posts carrega com a página; a frente e os objetos do meio do hub
   só são pedidos depois do 1.º quadro (html.ci-on);
4. com prefers-reduced-motion, pausa ou modo estático os transforms das camadas
   são anulados;
5. a 390 px a frente tem display:none;
6. o peso das camadas por página fica muito abaixo de 1,5 MB.
"""

import re
from pathlib import Path

from django.test import TestCase
from django.urls import reverse

from core.tests.test_star85_entrar import _regras

RAIZ = Path(__file__).resolve().parents[2]
CSS = RAIZ / "static/css/camadas-ia.css"
JS = RAIZ / "static/js/camadas-ia.js"
LIMITE = 1.5 * 1024 * 1024

# slug do post -> (template, pasta em static/img)
POSTS = {
    "ia-na-ficcao": ("hub", "hub"),
    "a-maquina-fria": ("maquina_fria", "maquina-fria"),
    "o-medo-da-guerra-das-maquinas": ("guerra_maquinas", "guerra-maquinas"),
    "o-que-e-ser-humano": ("ser_humano", "ser-humano"),
    "a-ia-afetiva": ("ia_afetiva", "ia-afetiva"),
    "leis-robos-e-livros": ("leis_robos_livros", "leis-robos-livros"),
    "escolhas-da-maquina": ("escolhas", "escolhas"),
    "o-quase-presente": ("quase_presente", "quase-presente"),
}
CSS_COM_FUNDO = [
    "atmosfera-guerra-maquinas.css",
    "atmosfera-ser-humano.css",
    "atmosfera-escolhas.css",
]
BLOCO = re.compile(r'<div class="ci" data-ci="([a-z-]+)" aria-hidden="true">')


def _urls(css):
    return set(re.findall(r"url\('(\.\./img/[^']+)'\)", css))


class CamadasNoHtmlTests(TestCase):
    fixtures = [
        "maquina_fria",
        "guerra_maquinas",
        "ser_humano",
        "ia_afetiva",
        "escolhas",
        "quase_presente",
        "leis_robos_livros",
        "placar_post",
        "imersivo_hub",
    ]

    def test_cada_imersivo_tem_as_camadas_decorativas(self):
        for slug, (tpl, pasta) in POSTS.items():
            with self.subTest(slug=slug):
                r = self.client.get(reverse("core:imersivo", args=[slug]))
                self.assertEqual(r.status_code, 200)
                self.assertTemplateUsed(r, f"core/imersivo_{tpl}.html")
                html = r.content.decode()
                self.assertIn("css/camadas-ia.css", html)
                self.assertIn("js/camadas-ia.js", html)
                blocos = BLOCO.findall(html)
                self.assertTrue(blocos)
                self.assertEqual(set(blocos), {pasta})

    def test_hub_tem_um_objeto_por_era_no_meio(self):
        url = reverse("core:imersivo", args=["ia-na-ficcao"])
        html = self.client.get(url).content.decode()
        self.assertEqual(html.count('<div class="ci-hub-e"></div>'), 5)
        js = (RAIZ / "static/js/imersivo/efeitos/atmosfera-hub.js").read_text()
        self.assertNotIn("c.innerHTML=", js)  # o SVG da era não apaga o objeto

    def test_placar_sem_imagens(self):
        r = self.client.get(reverse("core:imersivo", args=["o-placar"]))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "camadas-ia")
        self.assertNotContains(r, 'class="ci"')
        self.assertFalse((RAIZ / "static/img/placar").exists())


class CamadasCssTests(TestCase):
    def setUp(self):
        self.css = CSS.read_text()
        self.regras = _regras(self.css)

    def test_imagens_referenciadas_existem(self):
        urls = _urls(self.css)
        for nome in CSS_COM_FUNDO:
            urls |= _urls((RAIZ / "static/css" / nome).read_text())
        self.assertGreater(len(urls), 60)
        for u in sorted(urls):
            with self.subTest(u=u):
                self.assertTrue((RAIZ / "static/css" / u).resolve().is_file())

    def test_avif_antes_do_webp_e_960_abaixo_de_900(self):
        for nome, css in [("camadas-ia.css", self.css)] + [
            (n, (RAIZ / "static/css" / n).read_text()) for n in CSS_COM_FUNDO
        ]:
            with self.subTest(css=nome):
                sets = re.findall(r"image-set\(([^;]*)\)", css)
                self.assertTrue(sets)
                for s in sets:
                    self.assertLess(s.index(".avif"), s.index(".webp"))
                for _sel, corpo, media in _regras(css):
                    if "-960." in corpo:
                        self.assertEqual(media, "@media (max-width:899px)")
                self.assertNotIn("fundo-780", css)

    def test_meio_dos_posts_sem_portao_e_frente_e_hub_apos_primeiro_quadro(self):
        for sel, corpo, _ in self.regras:
            if re.search(r"/(frente-\d+|meio-e\d+-\d+)\.", corpo):
                with self.subTest(sel=sel):
                    self.assertTrue(sel.startswith(".ci-on "))
            elif re.search(r"/meio-\d+\.", corpo):
                with self.subTest(sel=sel):
                    self.assertFalse(sel.startswith(".ci-on "))
        self.assertIn('classList.add("ci-on")', JS.read_text())

    def test_movimento_reduzido_anula_os_transforms(self):
        corpos = [
            (sel, c)
            for sel, c, m in self.regras
            if m and "prefers-reduced-motion:reduce" in m.replace(" ", "")
        ]
        self.assertTrue(
            any(
                ".ci-meio" in s
                and ".ci-frente" in s
                and re.search(r"transform:\s*none\s*!important", c)
                for s, c in corpos
            )
        )

    def test_pausa_e_modo_estatico_anulam_os_transforms(self):
        for estado in ("-pausado", "-estatico"):
            with self.subTest(estado=estado):
                self.assertTrue(
                    any(
                        f'[class*="{estado}"] .ci-frente' in s
                        and f'[class*="{estado}"] .ci-meio' in s
                        and re.search(r"transform:\s*none\s*!important", c)
                        for s, c, m in self.regras
                        if m is None
                    )
                )
        js = JS.read_text()
        self.assertIn("prefers-reduced-motion: reduce", js)
        self.assertIn('[class*="-pausado"]', js)

    def test_frente_escondida_a_390(self):
        regras = [
            c
            for s, c, m in self.regras
            if s == ".ci-frente"
            and m
            and re.search(r"max-width:\s*(\d+)px", m)
            and 390 <= int(re.search(r"max-width:\s*(\d+)px", m).group(1)) < 900
        ]
        self.assertTrue(any(re.search(r"display:\s*none", c) for c in regras))

    def test_camadas_decorativas_sem_eventos(self):
        corpo = next(c for s, c, m in self.regras if s == ".ci" and m is None)
        self.assertIn("pointer-events:none", corpo)
        self.assertIn("overflow:hidden", corpo)


class SemPrediosAntigosPorCimaTests(TestCase):
    """Posts 4 e 7: os prédios desenhados antigos não se desenham sobre a cena."""

    fixtures = ["ia_afetiva", "quase_presente"]

    def setUp(self):
        self.regras = _regras(CSS.read_text())

    def _corpo(self, seletor, media=None):
        return " ".join(
            c
            for s, c, m in self.regras
            if seletor in s.split(",") and (media in (m or "") if media else m is None)
        )

    def test_contentores_marcados(self):
        for slug, classe in (
            ("a-ia-afetiva", "aa-cidade"),
            ("o-quase-presente", "qp-cidade"),
        ):
            with self.subTest(slug=slug):
                r = self.client.get(reverse("core:imersivo", args=[slug]))
                self.assertContains(r, f'class="{classe} ci-com-camadas"')

    def test_predios_antigos_escondidos(self):
        for sel in (".ci-com-camadas .aa-cam", ".ci-com-camadas .qp-cam"):
            with self.subTest(sel=sel):
                self.assertRegex(self._corpo(sel), r"display:\s*none")
        # a janela antiga some, mas continua no layout (fonte da luz nos cartões)
        self.assertRegex(
            self._corpo(".ci-com-camadas .aa-janela"), r"visibility:\s*hidden"
        )

    def test_a_janela_acende_passa_ao_fundo(self):
        sel = '.ci-com-camadas .ci[data-ci="ia-afetiva"] .ci-fundo'
        self.assertIn("var(--ci-p", self._corpo(sel))
        parado = self._corpo(sel, "prefers-reduced-motion:reduce")
        self.assertRegex(parado, r"opacity:\s*\.6")
        self.assertRegex(self._corpo(".aa-estatico " + sel), r"opacity:\s*\.6")


class CamadasPesoTests(TestCase):
    def test_peso_das_camadas_por_pagina(self):
        for slug, (_, pasta) in POSTS.items():
            d = RAIZ / "static/img" / pasta
            for w in (960, 1920):
                for fmt in ("avif", "webp"):
                    with self.subTest(slug=slug, w=w, fmt=fmt):
                        soma = sum(f.stat().st_size for f in d.glob(f"*-{w}.{fmt}"))
                        self.assertGreater(soma, 0)
                        # margem larga para o resto da página
                        self.assertLess(soma, LIMITE / 3)
