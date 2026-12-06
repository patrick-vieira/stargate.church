"""Impede ids de modelo de IA no código (STAR-92)."""

import os
import re
import subprocess
from pathlib import Path

from django.test import SimpleTestCase

RAIZ = Path(__file__).resolve().parents[2]
EXTENSOES = {
    ".py",
    ".js",
    ".mjs",
    ".html",
    ".yml",
    ".yaml",
    ".toml",
    ".cfg",
    ".txt",
    ".md",
    ".sh",
}
PADRAO_MODELO = re.compile(
    r"\b(?:gpt-\d|chatgpt-|o[1-9]-(?:mini|pro|preview)|claude-|gemini-\d|"
    r"eleven"
    r"_[a-z0-9_]+_v\d|eleven"
    r"_v\d|"
    r"eleven"
    "_(?:flash|turbo|monolingual|multilingual)|"
    r"text-embedding-|whisper-\d|tts-1|dall-e-|gpt-image-|"
    r"llama-?\d|mistral-(?:large|small|medium))[a-z0-9_.-]*"
)


def arquivos_versionados():
    try:
        resultado = subprocess.run(
            ["git", "ls-files", "-z"], cwd=RAIZ, check=True, capture_output=True
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        ignorar = {".git", ".venv", "venv", "node_modules", "staticfiles"}
        for pasta, subpastas, nomes in os.walk(RAIZ):
            subpastas[:] = [p for p in subpastas if p not in ignorar]
            for nome in nomes:
                yield (Path(pasta) / nome).relative_to(RAIZ)
    else:
        for nome in os.fsdecode(resultado.stdout).split("\0"):
            if nome:
                yield Path(nome)


def deve_varrer(caminho):
    """Código vivo; fora ficam migrações, conteúdo editorial e arquivos históricos."""
    return (
        caminho.suffix in EXTENSOES
        and caminho.as_posix() != "core/tests/test_modelos_ia.py"
        and "migrations" not in caminho.parts
        and "fixtures" not in caminho.parts
        and not caminho.is_relative_to("core/dados")
        and not caminho.is_relative_to("static/lab/vendor")
        and not caminho.name.endswith(".min.js")
        and not caminho.match("RELATORIO-*.md")
        and not caminho.is_relative_to("docs")
    )


class ModelosIATests(SimpleTestCase):
    def test_nenhum_id_no_codigo(self):
        ocorrencias = []
        for caminho in arquivos_versionados():
            if not deve_varrer(caminho):
                continue
            for numero, linha in enumerate(
                (RAIZ / caminho).read_text(encoding="utf-8").splitlines(), start=1
            ):
                for correspondencia in PADRAO_MODELO.finditer(linha):
                    ocorrencias.append(f"{caminho}:{numero}: {correspondencia.group()}")
        self.assertFalse(
            ocorrencias,
            "nenhum id de modelo de IA no código: "
            "o modelo escolhe-se no provedor do EasyON (STAR-92)\n"
            + "\n".join(ocorrencias),
        )

    def test_padrao_reconhece_ids_em_minusculas(self):
        for exemplo in (
            "gpt-4.1",
            "gpt-4o-mini",
            "claude-3-5-sonnet",
            "claude-sonnet-4-5",
            "gemini-1.5-pro",
            "eleven_multilingual_v2",
            "tts-1",
        ):
            with self.subTest(exemplo=exemplo):
                self.assertIsNotNone(PADRAO_MODELO.fullmatch(exemplo))
        for exemplo in ("modelo", "Título GPT-4 Powered", "eleventy"):
            with self.subTest(exemplo=exemplo):
                self.assertIsNone(PADRAO_MODELO.search(exemplo))
