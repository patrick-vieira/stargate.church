"""STAR-104: CSS crítico da home por aparência real, sem mudar os demais tipos."""

import gzip
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from core.estilos import ESTILOS
from core.models import Serie
from core.tests.css_comum import assert_contrato, assert_manifesto, lista_fontes
from core.tests.test_css_critico import leaves
from core.tests.test_series import tornar_fixtures_imersivas_publicas
from scripts import css_critico as css
from scripts.predeploy_star67 import FIXTURES


class HomeCriticoTests(TestCase):
    fixtures = FIXTURES

    @classmethod
    def setUpTestData(cls):
        tornar_fixtures_imersivas_publicas()

    def test_estilos_reais_fallback_e_folhas_sem_bloqueio(self):
        self.assertEqual(set(css.HOME_PAGES), {f"home-{style}" for style in ESTILOS})
        for requested in ("0", "1", "2", "3", "4", "5"):
            with self.subTest(estilo=requested):
                self.client.cookies.clear()
                style = requested if requested in ESTILOS else "3"
                response = self.client.get("/", {"estilo": requested})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["estilo_base"], style)
                html = response.content.decode()
                assert_contrato(self, html, f"home-{style}")
                self.assertIn('data-fase="tarde"', html)
                self.assertIn("A IA na ficção", html)
                self.assertIn("Começar por A máquina fria", html)
                self.assertIn("Ainda não enviamos e-mails", html)

    def test_sem_series_preserva_aviso_e_critico(self):
        Serie.objects.update(publicado=False)
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ainda não há séries publicadas")
        self.assertContains(response, css.HEADER.strip())
        self.assertNotContains(response, "Começar por")

    def test_listas_de_fontes_conservam_familias_por_aparencia(self):
        expected = {
            "0": {"Fraunces", "Instrument Sans"},
            "3": {"Cormorant Garamond", "Jost"},
            "5": {"Archivo Black", "Space Grotesk"},
        }
        for style, families in expected.items():
            self.assertEqual(
                {font["familia"] for font in lista_fontes(f"home-{style}")}, families
            )

    def test_manifesto_resolve_mesmos_hashes_no_preload_e_inline(self):
        for name in css.HOME_PAGES:
            assert_manifesto(self, name)


class HomeExtracaoTests(SimpleTestCase):
    def test_dom_real_inclui_convite_e_estado_vazio_sem_contaminar_estilo(self):
        for name in css.HOME_PAGES:
            rendered = css.rendered_pages()[name]
            style = name.removeprefix("home-")
            self.assertTrue(all(f'data-estilo="{style}"' in html for html in rendered))
            self.assertTrue(
                any("Ainda não há séries publicadas" in html for html in rendered)
            )
        self.assertTrue(
            any(
                "data-convite-estilo" in html for html in css.rendered_pages()["home-3"]
            )
        )

    def test_regras_derivadas_limite_e_estados_do_ceu_menu_e_viagem(self):
        for name in css.HOME_PAGES:
            with self.subTest(pagina=name):
                generated = css.generate(name)
                self.assertEqual(
                    generated, (css.ROOT / f"static/css/critico/{name}.css").read_text()
                )
                self.assertLessEqual(
                    len(gzip.compress(generated.encode(), compresslevel=9)), css.LIMIT
                )
                self.assertEqual(
                    css.preload_fonts(name, generated),
                    json.loads(
                        (
                            css.ROOT / f"static/css/critico/{name}.fontes.json"
                        ).read_text()
                    ),
                )
                originals = set()
                for source in css.sources(name):
                    path = css.ROOT / "static" / source
                    originals.update(leaves(css.rewrite_urls(path.read_text(), path)))
                saved = set(
                    leaves(
                        css.rewrite_urls(
                            generated, css.ROOT / f"static/css/critico/{name}.css"
                        )
                    )
                )

                def canonical(rows):
                    return {
                        (w, selector, body.rstrip(";")) for w, selector, body in rows
                    }

                self.assertTrue(canonical(saved) <= canonical(originals))
                self.assertIn(".sg-menu-aberto", generated)
                for phase in ("madrugada", "manha", "tarde", "crepusculo", "noite"):
                    self.assertTrue(
                        css.matching_targets(f".luz-ceu[data-fase={phase}]", name)
                    )
                    self.assertIn(f"data-fase={phase}", generated)
                if name == "home-5":
                    self.assertIn("@keyframes bru-corre", generated)
                if name == "home-3":
                    self.assertIn("@keyframes obs-deriva", generated)
                    self.assertIn("@keyframes obs-cintila", generated)
                    self.assertIn("@keyframes sg-salto", generated)
                    self.assertIn(".sg-viagem-estrelas", generated)
                    self.assertIn("prefers-reduced-motion:reduce", generated)

    def test_movimento_dos_efeitos_so_no_wrapper_sem_reducao(self):
        for name in ("home-3", "home-5"):
            text = (css.ROOT / f"static/css/critico/{name}.css").read_text()
            animated = [
                wrappers
                for wrappers, _, body in leaves(text)
                if any(
                    prop.strip() == "animation"
                    and any(
                        frame in value
                        for frame in ("obs-deriva", "obs-cintila", "bru-corre")
                    )
                    for prop, value in (
                        declaration.split(":", 1)
                        for declaration in css.declarations(body)
                    )
                )
            ]
            self.assertTrue(animated)
            self.assertTrue(
                all(
                    any(
                        "prefers-reduced-motion:no-preference" in wrapper
                        for wrapper in wrappers
                    )
                    for wrappers in animated
                )
            )
        rows = list(leaves((css.ROOT / "static/css/critico/home-3.css").read_text()))
        self.assertTrue(
            any(
                "prefers-reduced-motion:reduce" in "".join(wrappers)
                and selector == ".sg-viagem-estrelas"
                and "display:none" in body
                for wrappers, selector, body in rows
            )
        )

    def test_estados_possiveis_nao_mudam_o_dom_inicial(self):
        markup = (
            '<html><body><main><div class="luz-ceu" data-luz="ceu" data-fase="tarde">'
            '<i data-f="tarde"></i><i data-f="noite"></i>'
            "<section><h1>Título</h1></section></div></main></body></html>"
        )
        with patch.object(css, "rendered_pages", return_value={"home-0": [markup]}):
            targets = css.common_selection("home-0")
        original = {id(node): dict(node["attrs"]) for node in targets}
        with patch.object(css, "selection", return_value=targets):
            for selector in (
                "body.sg-menu-aberto h1",
                "body:not(.sg-menu-aberto) h1",
                ".luz-ceu[data-fase=noite] h1",
                ".luz-ceu[data-fase=tarde] h1",
            ):
                self.assertTrue(css.matching_targets(selector, "home-0"))
        for node in targets:
            self.assertEqual(node["attrs"], original[id(node)])

    def test_sem_id_ou_h1_selecao_usa_main_sem_inventar_marcacao(self):
        parser = css.HeroHTML()
        parser.feed("<html><body><main><p>Sem hero</p></main></body></html>")
        selected = parser.selection()
        self.assertTrue(any(n["tag"] == "main" for n in selected))
        self.assertFalse(any(n["attrs"].get("id") == "principal" for n in selected))
        with patch.object(css, "selection", return_value=selected):
            self.assertEqual(css.preload_fonts("home-0", "p{color:red}"), [])

    def test_checker_detecta_adulteracao_css_e_fontes_da_home(self):
        with (
            TemporaryDirectory() as directory,
            redirect_stdout(io.StringIO()),
            patch.object(css, "all_pages", return_value={"home-3": "/?estilo=3"}),
        ):
            target = Path(directory)
            self.assertEqual(css.run(output=target), 0)
            path = target / "home-3.css"
            original = path.read_text()
            path.write_text(original + "body{color:red}")
            self.assertEqual(css.run(verify=True, output=target), 1)
            path.write_text(original)
            (target / "home-3.fontes.json").write_text("[]")
            self.assertEqual(css.run(verify=True, output=target), 1)
