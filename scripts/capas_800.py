"""Gera a versão de 800 px de cada capa do catálogo (STAR-152).

Uso, de dentro do repositório:

    python3 scripts/capas_800.py              # gera as que faltam ou estão defasadas
    python3 scripts/capas_800.py --forcar     # refaz todas
    python3 scripts/capas_800.py --verificar  # só confere; sai com 1 se faltar algo
    python3 scripts/capas_800.py --qualidade 82

A de 1600 px (`<slug>.webp`) não é alterada: o arquivo `<slug>-800.webp` sai dela,
com reamostragem Lanczos. O Pillow NÃO está nas dependências do site: este programa
roda só na máquina de quem prepara a capa (instale o Pillow lá), nunca no servidor.
"""

import argparse
import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LARGURA_GRANDE = 1600
LARGURA_PEQUENA = 800
QUALIDADE_PADRAO = 85


def _caminhos(capa):
    subpasta, slug = capa
    pasta = RAIZ / "static" / "img" / subpasta
    return pasta / f"{slug}.webp", pasta / f"{slug}-{LARGURA_PEQUENA}.webp"


def _slugs():
    """Slugs do catálogo, lidos de noticias/arte.py sem importar o Django."""
    arvore = ast.parse((RAIZ / "noticias" / "arte.py").read_text(encoding="utf-8"))
    pastas = {"ArtePropria": "noticias", "ArteSerie": "series"}
    slugs = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.Call) and getattr(no.func, "id", "") in pastas:
            for palavra in no.keywords:
                if palavra.arg == "slug":
                    slugs.append((pastas[no.func.id], ast.literal_eval(palavra.value)))
    return slugs


def _largura(caminho):
    from PIL import Image

    with Image.open(caminho) as imagem:
        return imagem.size[0]


def verificar(slugs):
    problemas = []
    for capa in slugs:
        slug = capa[1]
        grande, pequena = _caminhos(capa)
        if not grande.is_file():
            problemas.append(f"{slug}: falta a de {LARGURA_GRANDE} px")
        elif _largura(grande) != LARGURA_GRANDE:
            problemas.append(f"{slug}: a grande não tem {LARGURA_GRANDE} px de largura")
        if not pequena.is_file():
            problemas.append(f"{slug}: falta a de {LARGURA_PEQUENA} px")
        elif _largura(pequena) != LARGURA_PEQUENA:
            problemas.append(
                f"{slug}: a pequena não tem {LARGURA_PEQUENA} px de largura"
            )
    return problemas


def gerar(capa, qualidade, forcar):
    from PIL import Image

    slug = capa[1]
    grande, pequena = _caminhos(capa)
    if (
        pequena.is_file()
        and not forcar
        and pequena.stat().st_mtime >= grande.stat().st_mtime
    ):
        print(f"{slug}: já em dia")
        return
    with Image.open(grande) as origem:
        largura, altura = origem.size
        nova = (LARGURA_PEQUENA, round(altura * LARGURA_PEQUENA / largura))
        origem.convert("RGB").resize(nova, Image.LANCZOS).save(
            pequena, "WEBP", quality=qualidade, method=6
        )
    kb = pequena.stat().st_size / 1024
    print(f"{slug}: {nova[0]}x{nova[1]}, {kb:.1f} KB (qualidade {qualidade})")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--verificar", action="store_true", help="só confere, sem gravar"
    )
    parser.add_argument(
        "--forcar", action="store_true", help="refaz mesmo as que já existem"
    )
    parser.add_argument("--qualidade", type=int, default=QUALIDADE_PADRAO)
    args = parser.parse_args()

    slugs = _slugs()
    if not args.verificar:
        for slug in slugs:
            gerar(slug, args.qualidade, args.forcar)
    problemas = verificar(slugs)
    for problema in problemas:
        print(f"ERRO: {problema}", file=sys.stderr)
    if args.verificar and not problemas:
        print(f"{len(slugs)} capas com as duas versões, largura certa.")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
