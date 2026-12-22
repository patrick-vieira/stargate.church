"""Peças interativas embutidas nos artigos: quais endereços entram na página."""

import logging
import re
from urllib.parse import urlsplit

from django.conf import settings

logger = logging.getLogger(__name__)

_PORTAS = {"http": 80, "https": 443}
# «http» só para as provas locais: na política de segurança do navegador uma regra
# «http» também vale para «https» no mesmo endereço, e a origem deixaria de ser exata.
_HOSTS_HTTP = frozenset({"localhost", "127.0.0.1"})
_avisados = set()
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


def _origem_de_configuracao(texto):
    alvo = origem(texto)
    if alvo is not None and alvo[0] == "http" and alvo[1] not in _HOSTS_HTTP:
        alvo = None
        motivo = "só https é aceita (http apenas para localhost e 127.0.0.1)"
    else:
        motivo = "origem inválida"
    if alvo is None and texto not in _avisados:
        _avisados.add(texto)
        logger.warning("STARGATE_PECAS_ORIGENS: %r ignorada: %s.", texto, motivo)
    return alvo


def origens_validas():
    """Origens normalizadas da configuração, sem repetição.

    Inválidas e ``http`` fora de localhost ficam de fora, com aviso no log (uma vez
    por valor).
    """
    normalizadas = (_origem_de_configuracao(t) for t in settings.STARGATE_PECAS_ORIGENS)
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
    ``connect-src`` faz o mesmo com a sondagem do script (``fetch`` em modo cors),
    que então falha e deixa a arte no lugar do quadro.
    """
    fontes = " ".join(_fonte_csp(alvo) for alvo in origens_validas())
    if not fontes:
        return None
    return f"frame-src {fontes}; connect-src 'self' {fontes}"
