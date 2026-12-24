"""Dados da abertura da página inicial (STAR-184), para o bloco `bl-abertura-fio`."""

from django.template.loader import render_to_string

from noticias.arte import arte_do_artigo, fio_do_artigo
from noticias.servicos import abertura_do_dia
from noticias.templatetags.realce import sem_realce

ROTULOS = {
    "secao": "Notícias do dia",
    "parar": "Parar movimento",
    "retomar": "Retomar movimento",
}


def _selo(artigo):
    if artigo.ficcao:
        return "FICÇÃO"
    return "DEMONSTRAÇÃO" if artigo.demonstracao else ""


def _item(artigo):
    tema = artigo.tema_principal
    arte = arte_do_artigo(artigo)
    item = {
        "titulo": sem_realce(artigo.titulo),
        "resumo": artigo.resumo,
        "url": artigo.get_absolute_url(),
        "tema": tema.nome if tema else "",
        "selo": _selo(artigo),
        "fio": fio_do_artigo(artigo),
        "img": None,
        "reserva": "",
    }
    if arte["url"]:
        item["img"] = {"src": arte["url"], "srcset": arte["srcset"], "alt": arte["alt"]}
    else:
        # sem capa, a ilustração do tema ocupa o mesmo lugar
        item["reserva"] = render_to_string(
            "noticias/_arte.html", {"tema": tema, "prefixo": "bl", "uid": artigo.pk}
        )
    return item


def montar_abertura():
    """None sem notícia publicada: o portal fica como era."""
    artigos = abertura_do_dia()
    if not artigos:
        return None
    principal, *seguintes = [_item(artigo) for artigo in artigos]
    return {"principal": principal, "seguintes": seguintes, "rotulos": ROTULOS}
