"""Política de visibilidade compartilhada por notícias e conteúdo imersivo."""

MEMBROS = "stargate-membros"


def membro(user):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    grupo = user.groups.filter(name=MEMBROS).first()
    # Falha fechada se o grupo for preenchido fora do comando de provisão.
    return bool(grupo and grupo.user_set.count() == 1)


def visiveis(queryset, user=None, prefixo=""):
    if membro(user):
        return queryset
    return queryset.filter(**{prefixo + "visibilidade": "publico"})


def resposta_privada(response):
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def privado_para_membro(view):
    from functools import wraps

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        response = view(request, *args, **kwargs)
        return resposta_privada(response) if membro(request.user) else response

    return wrapper


class PublicacaoDeliberadaAdmin:
    """Somente o membro pode mudar uma peça para público no admin."""

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.visibilidade == "publico":
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.visibilidade == "publico":
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        # A ação padrão apaga em lote sem consultar a permissão por objeto.
        actions.pop("delete_selected", None)
        return actions

    def get_form(self, request, obj=None, **kwargs):
        from django.core.exceptions import ValidationError

        base = super().get_form(request, obj, **kwargs)
        pode_publicar = membro(request.user)

        class Formulario(base):
            def clean_visibilidade(self):
                valor = self.cleaned_data["visibilidade"]
                anterior = getattr(self.instance, "visibilidade", "membros")
                if valor == "publico" and anterior != "publico" and not pode_publicar:
                    raise ValidationError(
                        "Somente o membro pode tornar conteúdo público."
                    )
                return valor

        return Formulario
