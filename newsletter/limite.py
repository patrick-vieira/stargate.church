"""Limite de inscrições por IP: o mesmo mecanismo do STAR-55 (leitores/limite.py).

Contam os POST válidos (gravados, repetidos ou do honeypot); os inválidos não
gravam nada. Contador no cache ``default`` (o DatabaseCache em produção).
"""

from django.conf import settings

from leitores import limite

TEMPLATE_429 = "newsletter/limite.html"


def regra() -> limite.Regra:
    return limite.Regra(
        "newsletter_ip",
        settings.NEWSLETTER_LIMITE_IP,
        settings.NEWSLETTER_LIMITE_IP_JANELA,
    )


def espera(request) -> int:
    return limite.espera(regra(), limite.ip_do_pedido(request))


def contar(request) -> None:
    limite.contar(regra(), limite.ip_do_pedido(request))


def resposta_429(request, segundos: int):
    return limite.resposta_429(request, segundos, template=TEMPLATE_429)
