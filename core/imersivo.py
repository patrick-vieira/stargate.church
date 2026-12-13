"""Bibliotecas opcionais e destinos publicados do motor imersivo."""

import json

from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.urls import reverse

from .acesso import membro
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


def destinos_hub(serie, user=None):
    """Post → destino publicado e autorizado, com a URL canônica do episódio."""
    acesso_membros = membro(user)
    if serie is None:
        posts = PostImersivo.publicados()
        if not acesso_membros:
            posts = posts.filter(visibilidade="publico")
        return {
            slug: reverse("core:imersivo", args=[slug])
            for slug in posts.values_list("slug", flat=True)
        }
    episodios = Episodio.objects.filter(
        serie=serie, serie__publicado=True, publicado=True, post__publicado=True
    ).select_related("serie", "post")
    if not acesso_membros:
        episodios = episodios.filter(
            visibilidade="publico",
            serie__visibilidade="publico",
            post__visibilidade="publico",
        )
    return {episodio.post.slug: episodio.get_absolute_url() for episodio in episodios}
