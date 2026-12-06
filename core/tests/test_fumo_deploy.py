"""Fumo do Runner, inteiramente sem rede."""

import importlib.util
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

CAMINHO = Path(__file__).resolve().parents[2] / "scripts" / "fumo_deploy.py"
SPEC = importlib.util.spec_from_file_location("fumo_deploy", CAMINHO)
fumo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fumo)
SHA = "a" * 40
HTML = '<link rel="stylesheet" href="/static/css/x.abc123.css">'


class FumoDeployTests(TestCase):
    def executar(self, versao=SHA, estatico_ok=True, saude_falhas=0, html=HTML):
        chamadas = []

        def resposta(pedido, timeout):
            rota = urlsplit(pedido.full_url).path
            chamadas.append(rota)
            self.assertEqual(pedido.get_header("User-agent"), "stargate-fumo/1.0")
            self.assertEqual(timeout, 10)
            if rota == "/saude/" and chamadas.count(rota) <= saude_falhas:
                raise URLError("iniciando")
            if rota.startswith("/static/") and not estatico_ok:
                raise HTTPError(pedido.full_url, 404, "ausente", {}, None)
            corpo = b""
            if rota == "/versao/":
                corpo = json.dumps({"build_sha": versao}).encode()
            elif rota == "/":
                corpo = html.encode()
            mock = MagicMock()
            mock.__enter__.return_value.status = 200
            mock.__enter__.return_value.read.return_value = corpo
            return mock

        with (
            patch.object(fumo, "urlopen", side_effect=resposta),
            patch.object(fumo.time, "sleep") as dormir,
            redirect_stdout(io.StringIO()) as saida,
        ):
            rc = fumo.main(["http://127.0.0.1", SHA])
        return rc, saida.getvalue(), chamadas, dormir.call_count

    def test_tudo_ok(self):
        rc, saida, chamadas, _ = self.executar()
        self.assertEqual(rc, 0)
        self.assertIn("fumo: 7/7 OK", saida)
        self.assertEqual(
            chamadas,
            [
                "/saude/",
                "/versao/",
                "/",
                "/noticias/",
                "/series/ia-na-ficcao/",
                "/sitemap.xml",
                "/static/css/x.abc123.css",
            ],
        )

    def test_sha_divergente_ou_desconhecido(self):
        for versao in ("b" * 40, "desconhecido"):
            with self.subTest(versao=versao):
                rc, saida, _, _ = self.executar(versao=versao)
                self.assertEqual(rc, 1)
                self.assertIn("FALHA /versao/ build_sha divergente", saida)
                self.assertIn(versao, saida)

    def test_estatico_404(self):
        self.assertEqual(self.executar(estatico_ok=False)[0], 1)

    def test_sem_estaticos(self):
        self.assertEqual(self.executar(html="")[0], 1)

    def test_tentativas_so_na_saude(self):
        rc, _, chamadas, pausas = self.executar(saude_falhas=2)
        self.assertEqual(rc, 0)
        self.assertEqual(chamadas.count("/saude/"), 3)
        self.assertEqual(pausas, 2)
        rc, saida, _, _ = self.executar(saude_falhas=3)
        self.assertEqual(rc, 1)
        self.assertIn("FALHA /saude/", saida)

    def test_argumentos_invalidos_sem_rede(self):
        for argumentos in (
            ["http://127.0.0.1", "xyz"],
            ["http://127.0.0.1", SHA, "--tentativas", "0"],
            ["http://127.0.0.1", SHA, "--timeout", "nan"],
            ["file:///tmp", SHA],
        ):
            with (
                self.subTest(argumentos=argumentos),
                patch.object(fumo, "urlopen") as abrir,
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(fumo.main(argumentos), 2)
                abrir.assert_not_called()

    def test_extrair_estaticos(self):
        html = (
            HTML
            + """
        <script src="/static/js/x.abc123.js"></script>
        <script src="https://outro.test/static/x.js"></script>
        <link rel="stylesheet" href="//outro.test/static/x.css">
        <link rel="icon" href="/static/favicon.ico">
        <img src="/static/foto.png">
        """
        )
        self.assertEqual(
            fumo.extrair_estaticos(html),
            ["/static/css/x.abc123.css", "/static/js/x.abc123.js"],
        )

    def test_versao_json_invalido(self):
        for corpo in (b"<html>", b"[]", b"null", b"{}", b"\xff"):
            self.assertFalse(fumo.verificar_versao(corpo, SHA)[0])

    def test_redirect_outro_host_bloqueado(self):
        handler = fumo.RedirectMesmoHost()
        with self.assertRaisesRegex(URLError, "outro host"):
            handler.redirect_request(
                Request("http://127.0.0.1/"),
                None,
                302,
                "Found",
                {},
                "https://outro.test/",
            )

    def test_redirect_mesmo_host_permitido(self):
        pedido = fumo.RedirectMesmoHost().redirect_request(
            Request("http://127.0.0.1/"),
            None,
            302,
            "Found",
            {},
            "http://127.0.0.1/destino/",
        )
        self.assertEqual(pedido.full_url, "http://127.0.0.1/destino/")
