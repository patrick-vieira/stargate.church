"""Apagar a conta de um leitor, de verdade.

Tudo o que aponta para o utilizador tem ``on_delete=CASCADE`` e sai com ele:
comentários (noticias.Comentario), votos no placar (core.VotoPlacar),
contagens diárias (leitores.UsoDiario), inscrições na newsletter guardadas na
conta (newsletter.Inscricao.leitor) e, do Django, grupos/permissões e o
histórico do admin. Nada fica órfão nem anonimizado. As sessões do utilizador
noutros aparelhos também se apagam (guardam o id da conta).
"""

from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session
from django.db import transaction


def resumo(utilizador) -> dict:
    """O que vai sair com a conta, para mostrar antes de confirmar."""
    return {
        "comentarios": utilizador.comentarios.count(),
        "votos": utilizador.votos_placar.count(),
        "usos": utilizador.usos_diarios.count(),
        "inscricoes": utilizador.inscricoes_newsletter.count(),
    }


def _sessoes_de(utilizador):
    pk = str(utilizador.pk)
    for sessao in Session.objects.iterator():
        if str(sessao.get_decoded().get(SESSION_KEY)) == pk:
            yield sessao.pk


@transaction.atomic
def apagar_conta(utilizador) -> None:
    Session.objects.filter(pk__in=list(_sessoes_de(utilizador))).delete()
    utilizador.delete()
