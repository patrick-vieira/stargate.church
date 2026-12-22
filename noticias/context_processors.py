from django.utils.functional import SimpleLazyObject

from . import servicos


def portal(request):
    """Dados do cabeçalho e do rodapé, presentes em todas as páginas.

    `ha_numeros` é preguiçoso: só consulta o banco se o modelo o usar.
    """
    return {
        "hoje": servicos.hoje(),
        "temas_menu": servicos.temas_do_menu(),
        "ha_numeros": SimpleLazyObject(servicos.ha_numeros_destaque),
    }
