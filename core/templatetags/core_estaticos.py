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

from django import template
from django.conf import settings
from django.templatetags.static import static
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
