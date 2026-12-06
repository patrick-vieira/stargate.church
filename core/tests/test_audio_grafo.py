import hashlib
import json
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

import httpx
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from core.management.commands.gerar_audio_grafo import Command, duracao_mp3
from noticias.easyon import EasyONIndisponivel

MODULO = "core.management.commands.gerar_audio_grafo"
MP3 = (bytes.fromhex("fffb9000") + bytes(413)) * 10


class AudioGrafoTests(SimpleTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)
        self.grafo = self.pasta / "grafo.json"
        self.saida = self.pasta / "manifesto.json"
        self.blocos = [
            {"id": n, "narracao": f"Fala {n}", "som": f"Som {n}"} for n in (1, 2)
        ]
        self.classe = self.patch("ClienteEasyON")
        self.cliente = self.classe.return_value
        self.cliente.url = "https://easyon.invalid/api"
        self.cliente.gerar_audio.return_value = {"url": "/media/x.mp3"}
        self.get = self.patch("httpx.get")
        self.get.return_value = mock.Mock(content=MP3)
        self.upload = self.patch("imagetools.enviar_audio")
        self.upload.return_value = "uuid-ficticio"
        self.patch("imagetools.configuracao")

    def patch(self, nome):
        patch = mock.patch(f"{MODULO}.{nome}")
        self.addCleanup(patch.stop)
        return patch.start()

    def executar(self, **kwargs):
        self.grafo.write_text(
            json.dumps({"serie": "serie-teste", "blocos": self.blocos})
        )
        self.out, self.err = StringIO(), StringIO()
        call_command(
            "gerar_audio_grafo",
            grafo=self.grafo,
            saida=self.saida,
            agente=kwargs.pop("agente", "agente-teste"),
            max_narracoes=kwargs.pop("max_narracoes", 10),
            max_sons=kwargs.pop("max_sons", 10),
            max_caracteres=kwargs.pop("max_caracteres", 10000),
            stdout=self.out,
            stderr=self.err,
            **kwargs,
        )
        return json.loads(self.saida.read_text()) if self.saida.exists() else None

    def test_narracao_manifesto_duracao_e_cache(self):
        self.blocos[1].update(narracao="Fala 1", som="Som 1")
        dados = self.executar()
        self.classe.assert_called_once_with()
        self.cliente.gerar_audio.assert_called_once_with("agente-teste", "Fala 1")
        self.get.assert_called_once_with(
            "https://easyon.invalid/media/x.mp3", timeout=120
        )
        self.get.return_value.raise_for_status.assert_called_once_with()
        arquivo, destino = self.upload.call_args.args
        self.assertEqual(arquivo.read_bytes(), MP3)
        self.assertEqual(destino, "stargate/audio/serie-teste/")
        self.assertEqual(dados["1"], dados["2"])
        self.assertEqual(dados["1"]["narracao_uuid"], "uuid-ficticio")
        self.assertEqual(
            dados["1"]["narracao_sha"], hashlib.sha256(b"Fala 1").hexdigest()
        )
        self.assertEqual(dados["1"]["duracao"], 0.261)
        cache = json.loads(
            self.saida.with_name(self.saida.name + ".cache.json").read_text()
        )
        self.assertIn("serie-teste:narracao:agente-teste", cache)
        self.executar()
        self.assertEqual(self.cliente.gerar_audio.call_count, 1)
        self.assertEqual(self.get.call_count, 1)
        self.assertEqual(self.upload.call_count, 1)

    def test_som_sem_cache_saltado_mesmo_com_limite_zero(self):
        dados = self.executar(max_narracoes=0, max_sons=0)
        self.assertIsNone(dados["1"]["som_uuid"])
        self.assertIn("2 sons_saltados", self.out.getvalue())
        self.cliente.gerar_audio.assert_not_called()
        self.get.assert_not_called()
        self.upload.assert_not_called()

    def test_som_com_cache_reaproveitado(self):
        sha = hashlib.sha256(b"Som 1").hexdigest()
        self.saida.with_name(self.saida.name + ".cache.json").write_text(
            json.dumps(
                {"serie-teste:som:4s": {sha: {"uuid": "som-salvo", "duracao": 4}}}
            )
        )
        dados = self.executar(max_narracoes=0, max_sons=0)
        self.assertEqual(dados["1"]["som_uuid"], "som-salvo")
        self.assertIn("1 em cache", self.out.getvalue())
        self.assertIn("1 sons_saltados", self.out.getvalue())
        self.get.assert_not_called()

    def test_url_absoluto(self):
        self.cliente.gerar_audio.return_value = {"url": "https://midia.invalid/x.mp3"}
        self.executar(max_narracoes=1)
        self.get.assert_called_once_with("https://midia.invalid/x.mp3", timeout=120)

    def test_erros_sem_vazar_url_chave_ou_resposta(self):
        self.cliente.gerar_audio.side_effect = [
            EasyONIndisponivel("https://privado.invalid segredo-ficticio resposta"),
            {"url": "/media/x.mp3"},
        ]
        dados = self.executar()
        self.assertIsNone(dados["1"]["narracao_uuid"])
        self.assertEqual(dados["2"]["narracao_uuid"], "uuid-ficticio")
        self.assertIn("1 erros", self.out.getvalue())
        self.assertIn("EasyONIndisponivel", self.err.getvalue())
        for segredo in ("https://", "privado.invalid", "segredo-ficticio", "resposta"):
            self.assertNotIn(segredo, self.err.getvalue())

    def test_download_invalido_nao_publicado(self):
        for falha in (
            httpx.ConnectError("segredo"),
            httpx.HTTPStatusError("segredo", request=mock.Mock(), response=mock.Mock()),
            None,
        ):
            with self.subTest(falha=falha):
                self.get.side_effect = (
                    falha if isinstance(falha, httpx.ConnectError) else None
                )
                self.get.return_value.raise_for_status.side_effect = (
                    falha if isinstance(falha, httpx.HTTPStatusError) else None
                )
                self.get.return_value.content = b""
                self.executar(max_narracoes=1)
                self.assertIn("1 erros", self.out.getvalue())
                self.assertNotIn("segredo", self.err.getvalue())
        self.upload.assert_not_called()

    def test_retomada_upload_sem_regerar(self):
        self.upload.side_effect = httpx.ConnectError("falha")
        self.executar(max_narracoes=1)
        self.upload.side_effect = None
        dados = self.executar(max_narracoes=1)
        self.cliente.gerar_audio.assert_called_once()
        self.get.assert_called_once()
        self.assertEqual(dados["1"]["narracao_uuid"], "uuid-ficticio")

    def test_tetos(self):
        dados = self.executar(max_narracoes=1)
        self.assertIsNone(dados["2"]["narracao_uuid"])
        self.cliente.gerar_audio.assert_called_once()

    def test_teto_caracteres(self):
        dados = self.executar(max_caracteres=6)
        self.assertEqual(dados["1"]["duracao"], 0.261)
        self.assertIsNone(dados["2"]["duracao"])
        self.executar(max_caracteres=0)
        self.cliente.gerar_audio.assert_called_once()

    def test_falta_agente(self):
        with self.assertRaises(CommandError):
            self.executar(agente=None)
        with self.assertRaisesRegex(ValueError, "Informe --agente."):
            Command().executar(
                {
                    "grafo": self.grafo,
                    "saida": self.saida,
                    "agente": None,
                    "seco": False,
                    "max_narracoes": 1,
                    "max_sons": 1,
                    "max_caracteres": 10,
                }
            )
        self.classe.assert_not_called()

    def test_seco_sem_agente_rede_nem_arquivos(self):
        self.executar(seco=True, agente=None)
        self.classe.assert_not_called()
        self.get.assert_not_called()
        self.upload.assert_not_called()
        self.assertFalse(self.saida.exists())
        self.assertEqual(list(self.pasta.iterdir()), [self.grafo])
        self.assertIn("2 planejados", self.out.getvalue())

    def test_validacao_grafo_e_limites(self):
        for blocos in (
            None,
            [None],
            [{"id": 1}, {"id": "1"}],
            [{"id": 1, "som": 7}],
            [{"narracao": "fala"}],
        ):
            with self.subTest(blocos=blocos), self.assertRaises(CommandError):
                self.blocos = blocos
                self.executar()
        self.blocos = []
        with self.assertRaises(CommandError):
            self.executar(max_sons=-1)
        self.classe.assert_not_called()

    def test_duracao_mp3(self):
        arquivo = self.pasta / "teste.mp3"
        arquivo.write_bytes(MP3)
        self.assertEqual(duracao_mp3(arquivo), 0.261)
        arquivo.write_bytes(b"ID3\x04\x00\x00\x00\x00\x00\x00" + MP3)
        self.assertEqual(duracao_mp3(arquivo), 0.261)
        arquivo.write_bytes(b"invalido")
        with self.assertRaises(ValueError):
            duracao_mp3(arquivo)
