"""Limite de POSTs por IP e por conta no cadastro e na entrada (cache do Django).

Janela fixa: o primeiro POST abre a janela; passado o limite, 429 até ela fechar.
Sem serviço externo, sem captcha. Isolado aqui para poder ser trocado (ver P2).
"""

import hashlib

from django.conf import settings
from django.core.cache import cache

AVISO = (
    "Muitas tentativas em pouco tempo. Respire um instante e tente de novo "
    "daqui a alguns minutos."
)


def ip_do_pedido(request) -> str:
    """REMOTE_ADDR; o X-Forwarded-For só conta com STARGATE_LIMITE_CONFIAR_XFF=True
    (usa o último valor, o que o proxy de confiança acrescentou)."""
    if settings.STARGATE_LIMITE_CONFIAR_XFF:
        xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
        ultimo = xff.split(",")[-1].strip()
        if ultimo:
            return ultimo
    return request.META.get("REMOTE_ADDR") or "desconhecido"


def _chave(escopo: str, tipo: str, valor: str) -> str:
    h = hashlib.sha256(valor.encode()).hexdigest()[:32]
    return f"stargate:limite:{escopo}:{tipo}:{h}"


def _bater(chave: str, maximo: int, janela: int) -> bool:
    """Conta 1 POST. Verdadeiro se ainda está dentro do limite."""
    cache.add(chave, 0, janela)
    try:
        n = cache.incr(chave)
    except ValueError:  # expirou entre o add e o incr
        cache.set(chave, 1, janela)
        n = 1
    return n <= maximo


def permitido(request, escopo: str, conta: str = "") -> bool:
    """Gasta 1 do limite do IP e, se houver, da conta. Falso quando passou."""
    janela = settings.STARGATE_LIMITE_JANELA
    ok_ip = _bater(
        _chave(escopo, "ip", ip_do_pedido(request)),
        settings.STARGATE_LIMITE_POR_IP,
        janela,
    )
    conta = conta.strip().lower()
    ok_conta = True
    if conta:
        ok_conta = _bater(
            _chave(escopo, "conta", conta), settings.STARGATE_LIMITE_POR_CONTA, janela
        )
    return ok_ip and ok_conta
