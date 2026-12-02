"""Pseudonimização de identificadores pessoais (IP, e-mail) nas chaves do cache.

Um SHA-256 simples do IP é reversível por força bruta (há só 2^32 IPv4). Com
HMAC-SHA256 e uma chave derivada do ``SECRET_KEY`` (``salted_hmac``), quem lê o
cache não consegue refazer o cálculo sem a chave do servidor.

O ``contexto`` separa usos (ex.: o nome da regra do limite): o mesmo IP dá
resumos diferentes em contextos diferentes.
"""

from django.utils.crypto import salted_hmac

SAL = "stargate.ip"


def chave_ip(ip: str, contexto: str) -> str:
    """HMAC-SHA256 (hex, 64 caracteres) de ``contexto:ip`` com a chave do servidor."""
    return salted_hmac(SAL, f"{contexto}:{ip}", algorithm="sha256").hexdigest()
