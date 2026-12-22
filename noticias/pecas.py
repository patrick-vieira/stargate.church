"""Peças interativas embutidas nos artigos: quais endereços entram na página."""

import re
from urllib.parse import urlsplit

from django.conf import settings

_PORTAS = {"http": 80, "https": 443}
# Host só com letras, números, ponto e hífen: «*» ou «;» mudariam o sentido da
# política de segurança montada a partir dele.
_HOST = re.compile(r"[a-z0-9.-]+")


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
    if not _HOST.fullmatch(partes.hostname):
        return None
    if porta is None:
        porta = _PORTAS[partes.scheme]
    return partes.scheme, partes.hostname, porta


def origens_validas():
    """Origens normalizadas da configuração, sem repetição; inválidas ficam fora."""
    normalizadas = (origem(texto) for texto in settings.STARGATE_PECAS_ORIGENS)
    return sorted({alvo for alvo in normalizadas if alvo is not None})


def origem_aceita(url):
    alvo = origem(url)
    return alvo is not None and alvo in origens_validas()


def _fonte_csp(alvo):
    esquema, host, porta = alvo
    sufixo = "" if porta == _PORTAS[esquema] else f":{porta}"
    return f"{esquema}://{host}{sufixo}"


def politica_seguranca():
    """Cabeçalho Content-Security-Policy da página com peça, ou None sem origens.

    ``frame-src`` impede o quadro de seguir um redirecionamento para fora da lista;
    ``connect-src`` faz o mesmo com a sondagem do script, que então falha e deixa
    a arte no lugar do quadro.
    """
    fontes = " ".join(_fonte_csp(alvo) for alvo in origens_validas())
    if not fontes:
        return None
    return f"frame-src {fontes}; connect-src 'self' {fontes}"
