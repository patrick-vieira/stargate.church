"""STAR-101: extração reproduzível e contrato de carregamento dos imersivos."""

import gzip
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase, override_settings

from core.templatetags.core_estaticos import _css_em_cache, css_inline
from scripts import css_critico as css


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.noscript = False
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "noscript":
            self.noscript = True
        if tag == "link" and dict(attrs).get("rel") == "stylesheet":
            self.links.append((dict(attrs), self.noscript))

    def handle_endtag(self, tag):
        if tag == "noscript":
            self.noscript = False


class CamadasAntesConteudo(HTMLParser):
    VOID = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }

    def __init__(self):
        super().__init__()
        self.stack = []
        self.root_depth = None
        self.prefix = None
        self.classes = set()
        self.found_content = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if attrs.get("id") == "principal":
            roots = [c for c in classes if c.endswith("-raiz")]
            if roots:
                self.prefix = roots[0].removesuffix("raiz")
                self.root_depth = len(self.stack)
        elif (
            self.root_depth is not None
            and len(self.stack) == self.root_depth + 1
            and not self.found_content
        ):
            if self.prefix + "conteudo" in classes:
                self.found_content = True
            else:
                self.classes.update(c for c in classes if c.startswith(self.prefix))
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            index = len(self.stack) - 1 - self.stack[::-1].index(tag)
            self.stack = self.stack[:index]


def leaves(text, wrappers=()):
    for selector, body in css.rules(text):
        if body is None:
            continue
        if selector.startswith(("@media", "@supports", "@layer", "@container")):
            yield from leaves(body, (*wrappers, selector))
        else:
            yield wrappers, selector, css.compact(body)


class ExtracaoTests(SimpleTestCase):
    def test_bloco_seguinte_e_pausa_preservam_regras_por_post(self):
        expected = {
            "maquina-fria": "#am-ato1",
            "guerra-maquinas": "#ag-ato1",
            "ser-humano": "#sh-ato1",
            "ia-afetiva": "#aa-ato1",
            "leis-robos-livros": "#lr-pista",
            "escolhas": "#em-ato1",
            "quase-presente": "#qp-pista1",
            "placar": ".pl-noite",
        }
        for name, selector in expected.items():
            with self.subTest(post=name):
                parser = css.HeroHTML()
                parser.feed(css.rendered_pages()[name])
                hero = next(n for n in parser.nodes if n["tag"] == "h1")
                while hero["tag"] != "section":
                    hero = hero["parent"]
                blocks = css.following_blocks(hero)
                self.assertTrue(css.matches(selector, blocks[0]))
                targets = [n for b in blocks for n in css.descendants(b, True)]
                if name == "placar":
                    for required in (".pl-alvorada", ".pl-corpo", "#pl-b1"):
                        self.assertTrue(any(css.matches(required, n) for n in targets))
                pause = next(
                    n
                    for n in parser.nodes
                    if n["tag"] == "button"
                    and n["attrs"].get("id", "").endswith("-pausa")
                )
                pause["attrs"]["disabled"] = ""
                targets.append(pause)
                critical_path = css.ROOT / f"static/css/critico/{name}.css"
                critical = set(
                    leaves(css.rewrite_urls(css.generate(name), critical_path))
                )
                opacity = False
                for source in css.sources(name):
                    path = css.ROOT / "static" / source
                    for rule in leaves(css.rewrite_urls(path.read_text(), path)):
                        _, rule_selector, body = rule
                        if rule_selector.startswith("@"):
                            continue
                        try:
                            matched = any(
                                css.matches(rule_selector, n) for n in targets
                            )
                            if (
                                css.matches(rule_selector, pause)
                                and "opacity:.75" in body
                            ):
                                opacity = True
                        except css.UnsupportedSelector:
                            matched = True
                        if matched:
                            self.assertTrue(
                                any(
                                    w == rule[0]
                                    and s == rule_selector
                                    and set(css.declarations(b))
                                    == set(css.declarations(body))
                                    for w, s, b in critical
                                ),
                                (name, source, rule_selector),
                            )
                # Quase presente oculta a pausa no modo reduzido; a origem
                # não define opacidade para esse botão.
                self.assertEqual(opacity, name != "quase-presente")

    def test_larguras_dos_titulos_hero_nao_dependem_do_ch_da_fonte(self):
        for name in css.PAGES:
            h1 = next(n for n in css.selection(name) if n["tag"] == "h1")
            for source in css.sources(name):
                path = css.ROOT / "static" / source
                for _, selector, body in leaves(path.read_text()):
                    if selector.startswith("@"):
                        continue
                    if not re.search(r"\bh1\b", selector):
                        continue
                    if not css.matches(selector, h1):
                        continue
                    for declaration in css.declarations(body):
                        prop, value = declaration.split(":", 1)
                        if prop.strip() in {
                            "width",
                            "max-width",
                            "min-width",
                            "inline-size",
                            "max-inline-size",
                            "min-inline-size",
                        }:
                            with self.subTest(
                                post=name, source=source, selector=selector
                            ):
                                self.assertNotRegex(value, r"(?i)[\d.]ch\b")

    def test_regras_dos_ancestrais_do_hero_preservadas(self):
        for name in css.PAGES:
            with self.subTest(post=name):
                critical = set(leaves(css.generate(name)))
                h1 = next(n for n in css.selection(name) if n["tag"] == "h1")
                hero = h1
                while hero["tag"] != "section":
                    hero = hero["parent"]
                ancestors = []
                node = hero["parent"]
                while node is not None:
                    ancestors.append(node)
                    node = node["parent"]
                content = next(
                    n
                    for n in ancestors
                    if any(
                        c.endswith("-conteudo")
                        for c in n["attrs"].get("class", "").split()
                    )
                )
                for source in css.sources(name):
                    path = css.ROOT / "static" / source
                    for rule in leaves(path.read_text()):
                        wrappers, selector, body = rule
                        if selector.startswith("@"):
                            continue
                        try:
                            ancestor_match = any(
                                css.matches(selector, n) for n in ancestors
                            )
                            content_match = css.matches(selector, content)
                        except css.UnsupportedSelector:
                            # O extrator preserva seletores desconhecidos por inteiro.
                            ancestor_match = True
                            content_match = False
                        if ancestor_match:
                            expected = set(
                                css.declarations(css.rewrite_urls(body, path))
                            )
                            self.assertTrue(
                                any(
                                    w == wrappers
                                    and s == selector
                                    and expected
                                    == set(
                                        css.declarations(
                                            css.rewrite_urls(
                                                b,
                                                css.ROOT
                                                / f"static/css/critico/{name}.css",
                                            )
                                        )
                                    )
                                    for w, s, b in critical
                                ),
                                (name, source, selector),
                            )
                        props = {
                            d.split(":", 1)[0].strip() for d in css.declarations(body)
                        }
                        if props & {"position", "z-index"} and content_match:
                            self.assertTrue(
                                any(
                                    w == wrappers
                                    and s == selector
                                    and set(css.declarations(body))
                                    == set(css.declarations(b))
                                    for w, s, b in critical
                                ),
                                (name, source, selector),
                            )

    def test_verificar_e_adulteracao(self):
        command = [
            sys.executable,
            str(css.ROOT / "scripts/css_critico.py"),
            "--verificar",
        ]
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
        with TemporaryDirectory() as directory:
            target = Path(directory)
            self.assertEqual(css.run(output=target), 0)
            path = target / "placar.css"
            path.write_text(path.read_text() + "body{color:red}")
            result = subprocess.run(
                [*command, "--destino", directory], capture_output=True
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn(b"placar.css", result.stdout)

    def test_lista_de_fontes_divergente_reprova_verificacao(self):
        with TemporaryDirectory() as directory:
            target = Path(directory)
            self.assertEqual(css.run(output=target), 0)
            (target / "placar.fontes.json").write_text("[]")
            self.assertEqual(css.run(verify=True, output=target), 1)

    def test_fontes_derivadas_da_cascata_heranca_e_shorthand(self):
        parser = css.HeroHTML()
        parser.feed(
            '<html><body><section><p class="x-sobrolho"></p>'
            '<h1><em></em></h1><p class="x-lead"></p></section></body></html>'
        )
        critical = (
            ":root{--titulo:'Fraunces',serif}"
            "body{font:400 18px/1.6 'Instrument Sans',sans-serif}"
            "h1{font-family:var(--titulo);font-weight:600}"
            "h1 em{font-family:'Cormorant Garamond';font-weight:500}"
            ".x-lead{font:700 20px/1.4 'Jost',sans-serif}"
        )
        with patch.object(css, "selection", return_value=parser.nodes):
            fonts = css.preload_fonts(
                "placar", (css.ROOT / "static/css/fontes.css").read_text() + critical
            )
        self.assertEqual(
            {(f["familia"], f["peso"], f["estilo"]) for f in fonts},
            {
                ("Fraunces", "600", "normal"),
                ("Instrument Sans", "400", "normal"),
                ("Cormorant Garamond", "500", "italic"),
                ("Jost", "700", "normal"),
            },
        )
        self.assertTrue(all("latin-ext" not in f["arquivo"] for f in fonts))

    def test_ultima_face_latin_do_critico_ganha_inclusive_intervalo(self):
        parser = css.HeroHTML()
        parser.feed('<section><h1></h1><p class="x-tese"></p></section>')
        face = (
            "@font-face{font-family:'Teste';font-weight:%s;font-style:normal;"
            "src:url('../../fonts/%s.woff2');unicode-range:U+0000-00FF}"
        )
        critical = (
            face % ("600", "primeira")
            + face % ("100 900", "segunda")
            + "h1{font-family:'Teste';font-weight:600}"
            + ".x-tese{font-family:'Teste';font-weight:500}"
        )
        with patch.object(css, "selection", return_value=parser.nodes):
            fonts = css.preload_fonts("placar", critical)
        self.assertEqual(len(fonts), 1)
        self.assertEqual(fonts[0]["arquivo"], "fonts/segunda.woff2")

    def test_preloads_correspondem_a_ultima_face_latin_no_critico(self):
        for name in css.PAGES:
            critical = css.generate(name)
            path = css.ROOT / f"static/css/critico/{name}.css"
            for font in css.preload_fonts(name, critical):
                candidates = []
                for _, selector, body in leaves(critical):
                    if selector != "@font-face":
                        continue
                    props = dict(d.split(":", 1) for d in css.declarations(body))
                    if (
                        props["font-family"].strip("\"'") == font["familia"]
                        and props.get("font-style", "normal") == font["estilo"]
                        and css.font_weight_matches(
                            props.get("font-weight", "400"), font["peso"]
                        )
                        and props.get("unicode-range", "U+0000-00FF").startswith(
                            "U+0000-00FF"
                        )
                    ):
                        candidates.append(css.rewrite_urls(props["src"], path))
                self.assertTrue(candidates)
                self.assertIn("/static/" + font["arquivo"], candidates[-1])

    def test_regras_originais_wrappers_e_limite(self):
        for name in css.PAGES:
            with self.subTest(post=name):
                saved = (css.ROOT / "static/css/critico" / (name + ".css")).read_text()
                self.assertEqual(saved, css.generate(name))
                originals = set()
                for source in css.sources(name):
                    source_path = css.ROOT / "static" / source
                    originals.update(
                        leaves(css.rewrite_urls(source_path.read_text(), source_path))
                    )
                normalized = css.rewrite_urls(
                    saved, css.ROOT / "static/css/critico" / (name + ".css")
                )
                for wrappers, selector, body in leaves(normalized):
                    self.assertTrue(
                        any(
                            wrappers == original_wrappers
                            and selector == original_selector
                            and set(css.declarations(body))
                            <= set(css.declarations(original_body))
                            for (
                                original_wrappers,
                                original_selector,
                                original_body,
                            ) in originals
                        ),
                        (wrappers, selector, body),
                    )
                self.assertLessEqual(
                    len(gzip.compress(saved.encode(), compresslevel=9)), css.LIMIT
                )
                inline = str(css_inline(f"css/critico/{name}.css"))
                self.assertLessEqual(
                    len(gzip.compress(inline[7:-8].encode(), compresslevel=9)),
                    css.LIMIT,
                )
                self.assertIn("@view-transition{navigation:auto}", inline)
                transitions = set(
                    leaves((css.ROOT / "static/css/transicao.css").read_text())
                )
                self.assertTrue(transitions <= set(leaves(saved)))
                self.assertNotIn("url('../", inline)

    def test_urls_reescritos_pela_origem_e_absolutos_preservados(self):
        source = css.ROOT / "static/css/origem.css"
        destination = css.ROOT / "static/css/critico/post.css"
        text = (
            "a{src:url('../fonts/a.woff2?v=1#fonte');"
            "background:url(./img/a.png),url(/img/a.png),"
            "url(data:image/png;base64,abc),url(https://example.test/a.png)}"
        )
        rewritten = css.rewrite_urls(text, source, destination)
        self.assertEqual(
            rewritten,
            text.replace("../fonts/", "../../fonts/").replace("./img/", "../img/"),
        )
        self.assertEqual(
            css.rewrite_urls(text, source),
            css.rewrite_urls(rewritten, destination),
        )

    @override_settings(DEBUG=True)
    def test_inline_resolve_urls_em_qualquer_profundidade_com_hash(self):
        for name in ("teste.css", "css/teste.css", "css/critico/fundo/teste.css"):
            with self.subTest(css=name), TemporaryDirectory() as directory:
                path = Path(directory) / "teste.css"
                path.write_text(
                    "a{src:url(./fonte.woff2?v=1#f);background:url(/fixo.png)}"
                )
                with (
                    patch(
                        "core.templatetags.core_estaticos.finders.find",
                        return_value=str(path),
                    ),
                    patch(
                        "core.templatetags.core_estaticos.static",
                        return_value="/static/fonte.abc.woff2",
                    ) as hashed,
                ):
                    inline = str(css_inline(name))
                hashed.assert_called_once_with(str(Path(name).parent / "fonte.woff2"))
                self.assertIn('url("/static/fonte.abc.woff2?v=1#f")', inline)
                self.assertIn("url(/fixo.png)", inline)

    def test_parser_strings_comentarios_e_wrappers(self):
        text = (
            "@supports(display:grid){@media(max-width:390px){"
            'body{content:"}; /* x */";color:red}}}'
        )
        self.assertEqual(
            list(leaves(text)),
            [
                (
                    ("@supports(display:grid)", "@media(max-width:390px)"),
                    "body",
                    'content:"}; /* x */";color:red',
                )
            ],
        )
        self.assertEqual(
            css.compact('a/* x */ { content: "a  b"; }'), 'a{content:"a  b"}'
        )

    @override_settings(DEBUG=True)
    def test_tag_valida_caminhos_e_escapa_fecho(self):
        for path in ("../a.css", "/a.css", "C:\\a.css", "a.js"):
            with self.assertRaises(ValueError):
                css_inline(path)
        with patch("core.templatetags.core_estaticos.finders.find", return_value=None):
            with self.assertRaises(FileNotFoundError):
                css_inline("ausente.css")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "teste.css"
            path.write_text('a{content:"</StYle>"}')
            with patch(
                "core.templatetags.core_estaticos.finders.find", return_value=str(path)
            ):
                self.assertIn("<\\/StYle>", str(css_inline("teste.css")))
                with override_settings(DEBUG=False):
                    _css_em_cache.cache_clear()
                    css_inline("teste.css")
                    path.write_text("alterado")
                    self.assertNotIn("alterado", str(css_inline("teste.css")))
                    _css_em_cache.cache_clear()


class PaginasTests(TestCase):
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
        "serie_ia_na_ficcao",
    ]

    slugs = {
        "maquina-fria": "a-maquina-fria",
        "guerra-maquinas": "o-medo-da-guerra-das-maquinas",
        "ser-humano": "o-que-e-ser-humano",
        "ia-afetiva": "a-ia-afetiva",
        "escolhas": "escolhas-da-maquina",
        "leis-robos-livros": "leis-robos-e-livros",
        "quase-presente": "o-quase-presente",
        "placar": "o-placar",
        "hub": None,
    }

    @staticmethod
    def route(slug):
        return f"/series/ia-na-ficcao/{slug}/" if slug else "/series/ia-na-ficcao/"

    def test_preloads_latin_swap_e_antes_do_critico(self):
        for name, slug in self.slugs.items():
            with self.subTest(post=name):
                html = self.client.get(self.route(slug)).content.decode()
                parser = css.HeroHTML()
                parser.feed(html)
                links = [
                    n["attrs"]
                    for n in parser.nodes
                    if n["tag"] == "link" and n["attrs"].get("as") == "font"
                ]
                fonts = json.loads(
                    (css.ROOT / f"static/css/critico/{name}.fontes.json").read_text()
                )
                self.assertEqual(fonts, css.preload_fonts(name, css.generate(name)))
                self.assertTrue(links)
                self.assertLessEqual(len(links), 4)
                self.assertEqual(
                    [n["href"] for n in links],
                    list(dict.fromkeys("/static/" + f["arquivo"] for f in fonts)),
                )
                for link in links:
                    self.assertEqual(link["rel"], "preload")
                    self.assertEqual(link["type"], "font/woff2")
                    self.assertIn("crossorigin", link)
                    self.assertTrue(finders.find(link["href"].removeprefix("/static/")))
                    self.assertLess(
                        html.index(link["href"]),
                        html.index("<style>" + css.HEADER.strip()),
                    )
                for font in fonts:
                    found = False
                    for source in css.sources(name):
                        path = css.ROOT / "static" / source
                        for selector, body in css.rules(path.read_text()):
                            if selector != "@font-face":
                                continue
                            props = dict(
                                d.split(":", 1)
                                for d in css.declarations(css.compact(body))
                            )
                            if (
                                props.get("font-family", "").strip("'\"")
                                == font["familia"]
                                and props.get("font-weight", "400") == font["peso"]
                                and props.get("font-style", "normal") == font["estilo"]
                                and props.get(
                                    "unicode-range", "U+0000-00FF"
                                ).startswith("U+0000-00FF")
                            ):
                                self.assertEqual(props["font-display"], "swap")
                                found = True
                    self.assertTrue(found)

    def test_estados_e_anel_do_hero_preservados(self):
        leis = list(leaves(css.generate("leis-robos-livros")))
        self.assertTrue(
            any(
                selector == ".lr-raiz.lr-linear .lr-capa-cena"
                and "display:none" in body.replace(" ", "")
                for _, selector, body in leis
            )
        )
        guerra = list(leaves(css.generate("guerra-maquinas")))
        self.assertTrue(
            any(
                not wrappers
                and selector == ".ag-anel-hero"
                and "width:min(100%,420px)" in body.replace(" ", "")
                for wrappers, selector, body in guerra
            )
        )
        self.assertTrue(
            any(
                "@media (max-width:899px)" in wrappers
                and selector == ".ag-anel-hero"
                and "width:150px" in body.replace(" ", "")
                and "order:-1" in body.replace(" ", "")
                for wrappers, selector, body in guerra
            )
        )

    def test_todas_regras_que_casam_estao_no_critico(self):
        for name in css.PAGES:
            with self.subTest(post=name):
                critical = css.generate(name)
                saved = list(
                    leaves(
                        css.rewrite_urls(
                            critical, css.ROOT / "static/css/critico" / (name + ".css")
                        )
                    )
                )
                cuts = css.REPORTS[name]["cortes"]
                h1 = next(n for n in css.selection(name) if n["tag"] == "h1")
                typography = set()
                for source in css.sources(name):
                    path = css.ROOT / "static" / source
                    for wrappers, selector, body in leaves(
                        css.rewrite_urls(path.read_text(), path)
                    ):
                        if selector.startswith("@"):
                            continue
                        if css.selected(selector, None, name):
                            expected = set(css.declarations(body))
                            expected -= {
                                css.compact(css.rewrite_urls(cut["declaracao"], path))
                                for cut in cuts
                                if cut["seletor"] == selector
                            }
                            self.assertTrue(
                                not expected
                                or any(
                                    w == wrappers
                                    and s == selector
                                    and expected <= set(css.declarations(b))
                                    for w, s, b in saved
                                ),
                                (name, wrappers, selector),
                            )
                        try:
                            hero_match = css.matches(selector, h1)
                        except css.UnsupportedSelector:
                            hero_match = False
                        if hero_match:
                            for declaration in css.declarations(body):
                                prop = declaration.split(":", 1)[0].strip()
                                if prop in {"font-family", "font-size"}:
                                    typography.add(prop)
                                    self.assertTrue(
                                        any(
                                            w == wrappers
                                            and s == selector
                                            and declaration in set(css.declarations(b))
                                            for w, s, b in saved
                                        ),
                                        (name, selector, declaration),
                                    )
                self.assertEqual(typography, {"font-family", "font-size"})

    def test_camadas_anteriores_ao_conteudo_tem_layout_critico(self):
        for name, slug in self.slugs.items():
            with self.subTest(post=name):
                template = (
                    css.ROOT
                    / "core/templates/core"
                    / ("imersivo_" + name.replace("-", "_") + ".html")
                )
                self.assertIn('id="principal"', template.read_text())
                response = self.client.get(self.route(slug))
                self.assertEqual(response.status_code, 200)
                parser = CamadasAntesConteudo()
                parser.feed(response.content.decode())
                self.assertTrue(parser.found_content)
                self.assertTrue(parser.classes)
                critical = css.generate(name)
                for class_name in parser.classes:
                    self.assertTrue(
                        any(
                            re.search(
                                r"\." + re.escape(class_name) + r"(?![\w-])", selector
                            )
                            and any(
                                d.split(":", 1)[0].strip() in {"position", "display"}
                                for d in css.declarations(body)
                            )
                            for _, selector, body in leaves(critical)
                        ),
                        class_name,
                    )

    def test_estado_inicial_e_sincrono_antes_do_hero(self):
        from core.templatetags.core_estaticos import estado_inicial

        prefixes = dict(
            zip(
                css.PAGES,
                ("am", "ag", "sh", "aa", "lr", "em", "qp", "pl", "hb"),
                strict=True,
            )
        )
        for name, slug in self.slugs.items():
            with self.subTest(post=name):
                html = self.client.get(self.route(slug)).content.decode()
                prefix = prefixes[name]
                script = str(estado_inicial(prefix, linear=prefix in {"lr", "em"}))
                self.assertRegex(
                    html,
                    rf'<div class="{prefix}-raiz" id="principal"[^>]*>\s*'
                    + re.escape(script),
                )
                self.assertLess(html.index(script), html.index("<h1"))
                self.assertIn("document.currentScript.parentElement", script)
                self.assertIn(f"'{prefix}-estatico'", script)
                self.assertEqual("innerWidth<900" in script, prefix in {"lr", "em"})

    def test_critico_preserva_estados_lineares(self):
        self.assertIn(
            ".lr-raiz.lr-linear .lr-capa-cena{display:none}",
            css.generate("leis-robos-livros"),
        )
        critical = css.generate("escolhas")
        # As regras .em-linear atuais começam no ato 2; nenhuma casa
        # com o hero ou o ato 1. As regras destes alvos ficam nos dois modos.
        self.assertIn(".em-hero{min-height:100vh", critical)
        self.assertIn(".em-ato{padding:90px 0}", critical)
        for _, selector, body in leaves(
            (css.ROOT / "static/css/atmosfera-escolhas.css").read_text()
        ):
            if ".em-linear" in selector and css.matching_targets(selector, "escolhas"):
                self.assertIn(selector + "{" + css.compact(body) + "}", critical)

    def test_posts_sem_folhas_bloqueantes_e_com_fallback(self):
        for name, slug in self.slugs.items():
            with self.subTest(post=name):
                response = self.client.get(self.route(slug))
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                self.assertIn(css.HEADER.strip(), html.split("</head>")[0])
                parser = Links()
                parser.feed(html)
                normal = [attrs for attrs, fallback in parser.links if not fallback]
                fallback = [attrs for attrs, fallback in parser.links if fallback]
                self.assertTrue(normal)
                self.assertTrue(
                    all(
                        a.get("media") == "print"
                        and a.get("onload") == "this.media='all'"
                        for a in normal
                    )
                )
                self.assertEqual(
                    [a["href"] for a in normal], [a["href"] for a in fallback]
                )
                expected = [
                    f"/static/{source}"
                    for source in css.sources(name)
                    if source not in ("css/tokens.css", "css/midia.css")
                ]
                self.assertEqual([a["href"] for a in normal], expected)
                self.assertIn("pageswap", html.split("</head>")[0])

    def test_paginas_comuns_conservam_links_bloqueantes(self):
        for url in ("/", "/noticias/"):
            response = self.client.get(url)
            parser = Links()
            parser.feed(response.content.decode().split("</head>")[0])
            links = [a for a, _ in parser.links]
            self.assertEqual(
                [a["href"] for a in links[:5]],
                [
                    f"/static/css/{name}.css"
                    for name in ("fontes", "stargate", "luz", "transicao", "estilos")
                ],
            )
            self.assertTrue(all("media" not in a for a in links[:5]))


class MatcherTests(SimpleTestCase):
    def test_selecao_inclui_ancestrais_sem_subarvores(self):
        parser = css.HeroHTML()
        parser.feed(
            '<html><body><main id="principal"><div class="xx-conteudo">'
            '<aside id="fora"></aside><div class="envelope">'
            '<section><h1>Título</h1></section><p id="depois"></p>'
            "</div></div></main></body></html>"
        )
        selected = {id(n) for n in parser.selection()}
        for node in parser.nodes:
            self.assertEqual(
                id(node) in selected,
                node["attrs"].get("id") not in {"fora"},
            )

    def test_bloco_seguinte_sobe_envelopes_e_salta_elementos_sem_caixa(self):
        parser = css.HeroHTML()
        parser.feed(
            '<main id="principal"><div class="xx-conteudo"><div>'
            "<section><h1>Título</h1></section><script>void 0</script>"
            "<template><p>Oculto</p></template><noscript>Oculto</noscript></div>"
            '<section id="seguinte"><div><p id="neto"></p></div></section>'
            '<section id="fora"></section></div></main>'
        )
        selected = {n["attrs"].get("id") for n in parser.selection()}
        self.assertTrue({"seguinte", "neto"} <= selected)
        self.assertNotIn("fora", selected)

    def setUp(self):
        parser = css.HeroHTML()
        parser.feed(
            '<html><body><main class="raiz"><section>'
            '<h1 id="titulo" data-x="um dois" lang="pt-br"><em></em></h1>'
            '<p></p><p class="fim"></p></section></main></body></html>'
        )
        self.nodes = parser.nodes
        self.h1 = next(n for n in self.nodes if n["tag"] == "h1")

    def test_descendente_filho_irmaos_e_lista(self):
        for selector in (
            "main h1",
            "section > h1",
            "h2, main > section > h1",
            "h1:first-child",
            "h1:nth-child(1)",
            ":root body h1",
            "section:has(em) h1",
        ):
            self.assertTrue(css.matches(selector, self.h1), selector)
        self.assertFalse(css.matches("main > h1", self.h1))
        last = self.nodes[-1]
        self.assertTrue(css.matches("h1 ~ p:last-child", last))
        self.assertTrue(css.matches("p + .fim", last))
        self.assertFalse(css.matches("h1 + .fim", last))

    def test_funcoes_atributos_e_pseudo_elementos(self):
        for selector in (
            ":is(h1,h2)",
            ":where(h1, p)",
            "h1:not(.ausente)",
            "[data-x]",
            '[data-x="um dois"]',
            '[data-x~="dois"]',
            '[lang^="pt"]',
            '[lang*="t-b"]',
            '[lang$="br"]',
            "h1::before",
            "h1:hover:focus-visible::after",
            "h1:checked",
            "h1::view-transition-old(post)",
        ):
            self.assertTrue(css.matches(selector, self.h1), selector)
        for selector in ("h1:not(#titulo)", '[lang="en"]', ":is(h2,p)"):
            self.assertFalse(css.matches(selector, self.h1), selector)

    def test_estados_possiveis_preservam_presenca_e_ausencia(self):
        root = self.h1["parent"]["parent"]
        root["attrs"].update(id="principal", **{"class": "raiz xx-linear xx-estatico"})
        root["possible_states"] = {"xx-linear", "xx-estatico"}
        original = root["attrs"]["class"]
        for selector in (
            ".raiz.xx-linear h1",
            ".raiz:not(.xx-linear) h1",
            ".raiz.xx-linear:not(.xx-estatico) h1",
        ):
            self.assertTrue(css.matches_possible(css.parse_selector(selector), self.h1))
            self.assertEqual(root["attrs"]["class"], original)

    def test_desconhecido_conservador_e_documentado(self):
        with self.assertRaises(css.UnsupportedSelector):
            css.matches("h1:desconhecido", self.h1)
        report = {"regras": [], "nao_avaliados": [], "cortes": []}
        self.assertIn(
            "h1:desconhecido",
            css.extract("h1:desconhecido{color:red}", None, "placar", report=report),
        )
        self.assertEqual(report["nao_avaliados"], ["h1:desconhecido"])


class ReservasFrauncesTests(SimpleTestCase):
    def test_faces_locais_com_medidas_exatas(self):
        text = (css.ROOT / "static/css/fontes.css").read_text()
        faces = {}
        for selector, body in css.rules(text):
            if selector != "@font-face":
                continue
            props = dict(d.split(":", 1) for d in css.declarations(css.compact(body)))
            if "Reserva" in props["font-family"]:
                faces[(props["font-family"].strip("'"), props["font-weight"])] = props
        expected = [
            (
                "Fraunces Reserva",
                "400",
                [
                    "Times New Roman",
                    "TimesNewRomanPSMT",
                    "Liberation Serif",
                    "LiberationSerif",
                ],
                "94.02%",
                "104.23%",
                "27.65%",
            ),
            (
                "Fraunces Reserva",
                "600 700",
                [
                    "Times New Roman Bold",
                    "TimesNewRomanPS-BoldMT",
                    "Liberation Serif Bold",
                    "LiberationSerif-Bold",
                ],
                "111.42%",
                "87.96%",
                "23.34%",
            ),
            (
                "Fraunces Reserva Noto",
                "400",
                ["Noto Serif", "NotoSerif-Regular"],
                "79.52%",
                "123.24%",
                "32.70%",
            ),
            (
                "Fraunces Reserva Noto",
                "600 700",
                ["Noto Serif Bold", "NotoSerif-Bold"],
                "94.84%",
                "103.33%",
                "27.41%",
            ),
        ]
        self.assertEqual(len(faces), 4)
        for family, weight, sources, size, ascent, descent in expected:
            with self.subTest(family=family, weight=weight):
                self.assertEqual(
                    faces[(family, weight)],
                    {
                        "font-family": f"'{family}'",
                        "font-weight": weight,
                        "font-style": "normal",
                        "src": ",".join(f"local('{source}')" for source in sources),
                        "size-adjust": size,
                        "ascent-override": ascent,
                        "descent-override": descent,
                        "line-gap-override": "0%",
                    },
                )
        self.assertLess(text.index("'Fraunces Reserva'"), text.index("'Fraunces'"))

    def test_todas_as_pilhas_incluem_reservas_na_ordem(self):
        stacks = 0
        for path in (css.ROOT / "static/css").rglob("*.css"):
            if "vendor" in path.parts:
                continue
            text = re.sub(r"@font-face\s*\{[^{}]*\}", "", path.read_text())
            text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            for match in re.finditer(r"""(['"])Fraunces\1""", text):
                with self.subTest(path=path, offset=match.start()):
                    self.assertRegex(
                        text[match.end() :],
                        r"""^\s*,\s*(['"])Fraunces Reserva\1"""
                        r"""\s*,\s*(['"])Fraunces Reserva Noto\2""",
                    )
                stacks += 1
        self.assertGreater(stacks, 0)

    def test_cada_critico_inclui_as_quatro_faces_de_reserva(self):
        for name in css.PAGES:
            with self.subTest(post=name):
                text = (css.ROOT / f"static/css/critico/{name}.css").read_text()
                faces = [
                    body
                    for selector, body in css.rules(text)
                    if selector == "@font-face" and "Fraunces Reserva" in body
                ]
                self.assertEqual(len(faces), 4)
                self.assertTrue(all("font-display" not in body for body in faces))
                self.assertTrue(all("unicode-range" not in body for body in faces))


class HubCriticoTests(TestCase):
    from core.management.commands.carregar_demo import FIXTURES

    fixtures = FIXTURES

    def test_hub_inline_fallback_fontes_e_estado_inicial(self):
        from core.templatetags.core_estaticos import estado_inicial

        response = self.client.get("/series/ia-na-ficcao/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        head = html.split("</head>")[0]
        self.assertIn("/* gerado por scripts/css_critico.py;", head)
        self.assertIn(".hb-hero", head)
        self.assertIn(".hb-fundo-fixo", head)
        self.assertIn(".hb-btn-pausa", head)
        self.assertIn(".nr-narrador", head)
        self.assertIn(".hb-ato", head)
        self.assertLess(head.index('rel="preload" as="font"'), head.index("/* gerado"))
        parser = Links()
        parser.feed(html)
        normal = [link for link, fallback in parser.links if not fallback]
        fallback = [link["href"] for link, is_fallback in parser.links if is_fallback]
        self.assertEqual([link["href"] for link in normal], fallback)
        self.assertEqual(len({link["href"] for link in normal}), len(normal))
        for link in normal:
            self.assertEqual(link.get("media"), "print")
            self.assertEqual(link.get("onload"), "this.media='all'")
            self.assertTrue(finders.find(link["href"].removeprefix("/static/")))
        script = str(estado_inicial("hb"))
        self.assertRegex(
            html, r'<div class="hb-raiz" id="principal"[^>]*>\s*' + re.escape(script)
        )
        self.assertLess(html.index(script), html.index("<h1"))
        self.assertIn("if(!reduzido&&innerWidth>=900)", script)
        self.assertIn("'hb-faixa-on'", script)
        self.assertNotIn("hb-linear", script)
        fonts = json.loads(
            (css.ROOT / "static/css/critico/hub.fontes.json").read_text()
        )
        self.assertLessEqual(len({font["arquivo"] for font in fonts}), 4)
        self.assertTrue(
            any(
                font["familia"] == "Fraunces" and font["peso"] == "600"
                for font in fonts
            )
        )

    def test_hub_extracao_preserva_estados_e_bloco_seguinte(self):
        critical = css.generate("hub")
        for selector in (".hb-raiz.hb-faixa-on .hb-atmos", ".hb-estatico .hb-nevoa"):
            self.assertIn(selector, critical)
        self.assertIn("hub", css.PAGES)
