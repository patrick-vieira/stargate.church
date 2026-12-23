import re
import subprocess
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

RAIZ = Path(settings.BASE_DIR)
CAMINHO_DE_MAQUINA = re.compile(
    r"(/(home|Users|root|data|usr|opt|tmp|mnt)/|\b[A-Z]:\\\\)"
)
PESADOS = "bin mp4 mov mkv webm wav mp3 m4a ogg png jpg jpeg webp gif riv".split()
TETO = 200_000  # bytes; a única exceção é a biblioteca 3D
BIBLIOTECA = "estudio/motor/three.module.js"


def git(*args):
    return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True)


class EstudioTests(SimpleTestCase):
    def arquivos(self):
        # O que está ou vai para o git: o que é ignorado fica de fora.
        saida = git("ls-files", "-z", "-co", "--exclude-standard", "estudio").stdout
        nomes = [n for n in saida.split("\0") if n]
        self.assertIn(BIBLIOTECA, nomes)
        return nomes

    def test_imagem_do_site_nao_leva_o_estudio(self):
        texto = (RAIZ / ".dockerignore").read_text()
        linhas = [linha.strip() for linha in texto.splitlines()]
        regras = [linha for linha in linhas if not linha.startswith("#")]
        self.assertIn("estudio/", regras)

    def test_sem_caminho_de_maquina(self):
        achados = [
            f"{nome}: {linha.strip()[:80]}"
            for nome in self.arquivos()
            if nome != BIBLIOTECA
            for linha in (RAIZ / nome).read_text().splitlines()
            if CAMINHO_DE_MAQUINA.search(linha)
        ]
        self.assertEqual(achados, [])

    def test_sem_arquivo_pesado(self):
        for nome in self.arquivos():
            with self.subTest(nome):
                self.assertNotIn(Path(nome).suffix.lstrip(".").lower(), PESADOS)
                if nome != BIBLIOTECA:
                    self.assertLess((RAIZ / nome).stat().st_size, TETO)

    def test_gitignore_recusa_dados_no_estudio(self):
        recusados = [f"estudio/filmes/x/cena.{ext}" for ext in PESADOS]
        recusados += [
            "estudio/configuracao.local.json",
            "estudio/filmes/x/trabalho/filtro.txt",
        ]
        for caminho in recusados:
            with self.subTest(caminho):
                r = git("check-ignore", "--no-index", "-q", caminho)
                self.assertEqual(r.returncode, 0)
