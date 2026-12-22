"""Peças interativas embutidas nos artigos: quais endereços entram na página."""

from urllib.parse import urlsplit

from django.conf import settings

_PORTAS = {"http": 80, "https": 443}


def origem(url):
    """(esquema, host, porta) de um endereço http(s); None se não der para confiar.

    Barra invertida, espaço, controle e «usuário@» são recusados: o navegador e o
    ``urlsplit`` podem discordar sobre qual é o host.
    """
    if "\\" in url or any(c <= " " or c == "\x7f" for c in url):
        return None
    try:
        partes = urlsplit(url)
        porta = partes.port
    except ValueError:
        return None
    if partes.scheme not in _PORTAS or not partes.hostname or "@" in partes.netloc:
        return None
    return partes.scheme, partes.hostname, porta or _PORTAS[partes.scheme]


def origem_aceita(url):
    alvo = origem(url)
    return alvo is not None and alvo in {
        origem(aceita) for aceita in settings.STARGATE_PECAS_ORIGENS
    }
