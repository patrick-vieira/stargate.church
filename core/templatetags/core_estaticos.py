"""Importmap dos módulos JS com os nomes do manifest (estáticos com hash).

Os módulos importam-se uns aos outros por caminho relativo ("../motor.js",
"./efeitos/x.js", "./cartao.js"), e o collectstatic não reescreve esses
caminhos. Sem isto a página carregaria motor.<hash>.js pelo {% static %} e os
efeitos importariam o motor.js sem hash: duas instâncias do motor, efeitos
registados na errada. O importmap aponta cada URL sem hash para a URL com hash,
e o browser resolve todos os imports (estáticos e dinâmicos) pela mesma.
"""

import functools
import json
import posixpath
import re
from pathlib import Path, PureWindowsPath
from urllib.parse import urlsplit, urlunsplit

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.utils.html import format_html_join
from django.utils.safestring import mark_safe

register = template.Library()


@functools.cache
def _modulos(pasta):
    """Os .js da pasta (relativos a static/). Memorizado: os estáticos não
    mudam em runtime; um teste que crie ficheiros chama _modulos.cache_clear()."""
    raiz = settings.BASE_DIR / "static"
    base = raiz / pasta
    if not base.is_dir():
        return ()
    return tuple(sorted(p.relative_to(raiz).as_posix() for p in base.rglob("*.js")))


def mapa(*pastas, **especificadores):
    """{"imports": …} com URL sem hash → URL do {% static %} (só se diferem) e
    os especificadores nus pedidos (ex.: three="lab/vendor/three-….js")."""
    imports = {nome: static(caminho) for nome, caminho in especificadores.items()}
    for pasta in pastas:
        for caminho in _modulos(pasta):
            final = static(caminho)
            simples = settings.STATIC_URL + caminho
            if final != simples:
                imports[simples] = final
    return {"imports": imports}


@register.simple_tag
def mapa_modulos(*pastas, **especificadores):
    texto = json.dumps(mapa(*pastas, **especificadores), ensure_ascii=False)
    texto = texto.replace("</", "<\\/")
    return mark_safe(f'<script type="importmap">{texto}</script>')


def _ler_js(caminho):
    arquivo = finders.find(caminho)
    if not arquivo:
        raise FileNotFoundError(f"JavaScript estático não encontrado: {caminho}")
    return re.sub(
        r"</script",
        lambda trecho: "<\\/" + trecho.group()[2:],
        Path(arquivo).read_text(encoding="utf-8"),
        flags=re.IGNORECASE,
    )


@functools.lru_cache(maxsize=128)
def _js_em_cache(caminho):
    return _ler_js(caminho)


@register.simple_tag
def js_inline(caminho):
    """Inclui um JS local síncrono; em produção, lê uma vez por processo."""
    if (
        ".." in caminho
        or Path(caminho).is_absolute()
        or PureWindowsPath(caminho).is_absolute()
        or not caminho.endswith(".js")
    ):
        raise ValueError("O caminho deve ser relativo, sem .. e terminar em .js.")
    conteudo = _ler_js(caminho) if settings.DEBUG else _js_em_cache(caminho)
    return mark_safe(f"<script>{conteudo}</script>")


def _ler_css(caminho):
    arquivo = finders.find(caminho)
    if not arquivo:
        raise FileNotFoundError(f"CSS estático não encontrado: {caminho}")
    conteudo = Path(arquivo).read_text(encoding="utf-8")

    def resolver_url(match):
        url = match[2]
        partes = urlsplit(url)
        if not partes.path or url.startswith("/") or partes.scheme or partes.netloc:
            return match[0]
        asset = posixpath.normpath(
            posixpath.join(posixpath.dirname(caminho), partes.path)
        )
        final = static(asset)
        sufixo = urlunsplit(("", "", "", partes.query, partes.fragment))
        return f'url("{final}{sufixo}")'

    conteudo = re.sub(
        r"url\(\s*(['\"]?)(.*?)\1\s*\)",
        resolver_url,
        conteudo,
        flags=re.IGNORECASE,
    )
    return re.sub(
        r"</style",
        lambda trecho: "<\\/" + trecho.group()[2:],
        conteudo,
        flags=re.IGNORECASE,
    )


@functools.lru_cache(maxsize=128)
def _css_em_cache(caminho):
    return _ler_css(caminho)


@register.simple_tag
def css_inline(caminho):
    """Inclui CSS local; resolve assets e memoriza fora de DEBUG."""
    if (
        ".." in caminho
        or Path(caminho).is_absolute()
        or PureWindowsPath(caminho).is_absolute()
        or not caminho.endswith(".css")
    ):
        raise ValueError("O caminho deve ser relativo, sem .. e terminar em .css.")
    conteudo = _ler_css(caminho) if settings.DEBUG else _css_em_cache(caminho)
    return mark_safe(f"<style>{conteudo}</style>")


@register.simple_tag
def fontes_preload(post):
    """Preloads gerados; static aplica os hashes do manifesto."""
    if not re.fullmatch(r"[a-z0-9-]+", post):
        raise ValueError("Identificador de post inválido.")
    arquivo = finders.find(f"css/critico/{post}.fontes.json")
    if not arquivo:
        raise FileNotFoundError(f"Lista de fontes não encontrada: {post}")
    fontes = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    return format_html_join(
        "\n",
        '<link rel="preload" as="font" type="font/woff2" crossorigin href="{}">',
        (
            (static(fonte["arquivo"]),)
            for fonte in {f["arquivo"]: f for f in fontes}.values()
        ),
    )


@register.simple_tag
def estado_inicial(prefixo, linear=False):
    """Aplica o estado determinístico antes de o navegador encontrar o hero."""
    if prefixo not in {"am", "ag", "sh", "aa", "lr", "em", "qp", "pl", "hb"}:
        raise ValueError("Prefixo de atmosfera inválido.")
    if linear and prefixo not in {"lr", "em"}:
        raise ValueError("Esta atmosfera não tem modo linear.")
    codigo = (
        "(()=>{const r=document.currentScript.parentElement,"
        "reduzido=matchMedia('(prefers-reduced-motion: reduce)').matches;"
        f"if(reduzido)r.classList.add('{prefixo}-estatico');"
    )
    if prefixo == "hb":
        codigo += "if(!reduzido&&innerWidth>=900)r.classList.add('hb-faixa-on');"
    if linear:
        codigo += f"if(reduzido||innerWidth<900)r.classList.add('{prefixo}-linear');"
    return mark_safe(f"<script>{codigo}}})();</script>")
