"""Limite de tentativas no cadastro e na entrada do leitor (STAR-55).

Três regras, com contadores no cache do Django (``django.core.cache``):

- ``entrada_ip``: tentativas de entrada (POST) por IP;
- ``entrada_conta``: entradas falhadas por e-mail; a entrada certa limpa-as;
- ``cadastro_ip``: contas criadas por IP;
- ``cadastro_tentativas_ip``: POST do cadastro por IP, válidos ou não (regra
  larga contra a enumeração de e-mails pelo «Já existe uma conta»).

A janela abre-se no primeiro registo e dura ``*_JANELA`` segundos. Os GET não
contam. O pedido bloqueado devolve 429 com ``Retry-After`` e uma página própria,
sem formulário: o bloqueio é decidido antes de qualquer ``authenticate``, por isso
o 429 não diz se a senha estava certa.

IP do cliente: ``REMOTE_ADDR``. O ``X-Forwarded-For`` só é lido se
``LEITORES_LIMITE_PROXIES_CONFIAVEIS`` for maior que zero (número de proxies
nossos à frente do Django; por defeito 0, não se confia no cabeçalho). Com N
proxies usa-se o N-ésimo endereço a contar da direita, o que o primeiro proxy
nosso viu; o que vem mais à esquerda é escrito pelo cliente e não serve.

Os contadores ficam no cache ``default``, que é o ``DatabaseCache`` (tabela
``stargate_cache``, ver ``CACHES`` em ``config/settings/base.py``): todos os
workers do gunicorn veem o mesmo contador. Nos testes é o LocMem (``test.py``).
"""

import math
import time
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import render

from core.servicos.privacidade import chave_ip

TEMPLATE_429 = "leitores/limite.html"


@dataclass(frozen=True)
class Regra:
    nome: str
    maximo: int
    janela: int  # segundos


def regra(nome: str) -> Regra:
    if nome == "entrada_ip":
        return Regra(
            nome,
            settings.LEITORES_LIMITE_ENTRADA_IP,
            settings.LEITORES_LIMITE_ENTRADA_IP_JANELA,
        )
    if nome == "entrada_conta":
        return Regra(
            nome,
            settings.LEITORES_LIMITE_ENTRADA_CONTA,
            settings.LEITORES_LIMITE_ENTRADA_CONTA_JANELA,
        )
    if nome == "cadastro_tentativas_ip":
        return Regra(
            nome,
            settings.LEITORES_LIMITE_CADASTRO_TENTATIVAS_IP,
            settings.LEITORES_LIMITE_CADASTRO_TENTATIVAS_JANELA,
        )
    if nome == "cadastro_ip":
        return Regra(
            nome,
            settings.LEITORES_LIMITE_CADASTRO_IP,
            settings.LEITORES_LIMITE_CADASTRO_IP_JANELA,
        )
    raise ValueError(f"regra desconhecida: {nome}")


def _agora() -> float:
    return time.time()


def _chave(r: Regra, ident: str) -> str:
    # HMAC com a chave do servidor: o IP/e-mail não fica legível no cache nem se
    # recupera por força bruta; a chave serve a qualquer backend.
    resumo = chave_ip(ident, r.nome)[:40]
    return f"leitores:limite:{r.nome}:{resumo}"


def ip_do_pedido(request) -> str:
    remoto = request.META.get("REMOTE_ADDR", "") or ""
    proxies = settings.LEITORES_LIMITE_PROXIES_CONFIAVEIS
    if proxies <= 0:
        return remoto
    cadeia = [
        p.strip()
        for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")
        if p.strip()
    ]
    if len(cadeia) < proxies:
        return remoto
    return cadeia[-proxies]


def _ler(r: Regra, ident: str):
    """(quantidade, fim da janela) ou (0, None) se não há janela aberta."""
    valor = cache.get(_chave(r, ident))
    if not valor:
        return 0, None
    quantidade, fim = valor
    if fim <= _agora():
        return 0, None
    return quantidade, fim


def espera(r: Regra, ident: str) -> int:
    """Segundos até poder tentar de novo; 0 se ainda não atingiu o limite."""
    if not ident:
        return 0
    quantidade, fim = _ler(r, ident)
    if fim is None or quantidade < r.maximo:
        return 0
    return max(1, math.ceil(fim - _agora()))


def contar(r: Regra, ident: str) -> None:
    if not ident:
        return
    quantidade, fim = _ler(r, ident)
    if fim is None:
        fim = _agora() + r.janela
    restante = max(1, math.ceil(fim - _agora()))
    cache.set(_chave(r, ident), (quantidade + 1, fim), restante)


def limpar(r: Regra, ident: str) -> None:
    if ident:
        cache.delete(_chave(r, ident))


def _conta(request) -> str:
    return (request.POST.get("username") or "").strip().lower()


# --- Entrada ---------------------------------------------------------------


def antes_de_entrar(request) -> int:
    """Chamar no POST, antes de autenticar. Devolve a espera (0 = pode seguir).

    Se pode seguir, a tentativa já fica contada no IP.
    """
    ip = ip_do_pedido(request)
    segundos = max(
        espera(regra("entrada_ip"), ip),
        espera(regra("entrada_conta"), _conta(request)),
    )
    if segundos:
        return segundos
    contar(regra("entrada_ip"), ip)
    return 0


def entrada_falhou(request) -> None:
    contar(regra("entrada_conta"), _conta(request))


def entrada_certa(request) -> None:
    limpar(regra("entrada_conta"), _conta(request))


# --- Cadastro --------------------------------------------------------------


def antes_de_criar(request) -> int:
    """Chamar no POST, antes de validar o form. Devolve a espera (0 = pode seguir).

    Se pode seguir, a tentativa já fica contada no IP (válida ou não): é o que
    trava quem usa o «Já existe uma conta» para confirmar e-mails.
    """
    ip = ip_do_pedido(request)
    segundos = max(
        espera(regra("cadastro_tentativas_ip"), ip),
        espera(regra("cadastro_ip"), ip),
    )
    if segundos:
        return segundos
    contar(regra("cadastro_tentativas_ip"), ip)
    return 0


def conta_criada(request) -> None:
    contar(regra("cadastro_ip"), ip_do_pedido(request))


# --- Apagar a conta --------------------------------------------------------
# Apagar pede a senha atual. Usa as regras da entrada (IP e e-mail da conta):
# uma sessão esquecida aberta não serve para adivinhar a senha, e as senhas
# erradas aqui somam às da entrada.


def _conta_da_sessao(request) -> str:
    return (request.user.get_username() or "").strip().lower()


def antes_de_apagar(request) -> int:
    ip = ip_do_pedido(request)
    segundos = max(
        espera(regra("entrada_ip"), ip),
        espera(regra("entrada_conta"), _conta_da_sessao(request)),
    )
    if segundos:
        return segundos
    contar(regra("entrada_ip"), ip)
    return 0


def apagar_senha_errada(request) -> None:
    contar(regra("entrada_conta"), _conta_da_sessao(request))


def apagar_senha_certa(request) -> None:
    limpar(regra("entrada_conta"), _conta_da_sessao(request))


# --- Resposta --------------------------------------------------------------


def resposta_429(request, segundos: int, template: str = TEMPLATE_429):
    resposta = render(request, template, status=429)
    resposta["Retry-After"] = str(segundos)
    return resposta
