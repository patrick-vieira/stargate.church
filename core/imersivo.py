"""Bibliotecas opcionais e destinos publicados do motor imersivo."""

import json

from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.urls import reverse

from .models import Episodio, PostImersivo

LIBS_OPCIONAIS = {
    "gsap": "lab/vendor/gsap-3.12.x/gsap.min.js",
    "lenis": "lab/vendor/lenis-1.x/lenis.mjs",
}


def libs_opcionais():
    """JSON nome -> url ou null; só aponta para o que existe, sem 404 na consola."""
    achadas = {
        nome: (static(caminho) if finders.find(caminho) else None)
        for nome, caminho in LIBS_OPCIONAIS.items()
    }
    return json.dumps(achadas)


def destinos_hub(serie):
    """Post → destino publicado; no legado, mantém a rota independente da série."""
    if serie is None:
        return {
            slug: reverse("core:imersivo", args=[slug])
            for slug in PostImersivo.publicados().values_list("slug", flat=True)
        }
    episodios = Episodio.objects.filter(
        serie=serie, serie__publicado=True, publicado=True, post__publicado=True
    ).select_related("serie", "post")
    return {episodio.post.slug: episodio.get_absolute_url() for episodio in episodios}
