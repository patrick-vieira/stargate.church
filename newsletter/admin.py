import csv

from django.contrib import admin
from django.http import HttpResponse
from django.utils import timezone

from .models import Inscricao


def _celula(texto: str) -> str:
    # Um e-mail pode começar por «=», «+», «-» ou «@»: neutraliza fórmulas na
    # folha de cálculo (injeção de CSV).
    return f"'{texto}" if texto[:1] in "=+-@" else texto


@admin.action(description="Exportar CSV (e-mail e datas)")
def exportar_csv(modeladmin, request, queryset):
    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    hoje = timezone.localdate().isoformat()
    resposta["Content-Disposition"] = (
        f'attachment; filename="newsletter-inscricoes-{hoje}.csv"'
    )
    escritor = csv.writer(resposta)
    escritor.writerow(["email", "criada_em", "consentimento_em"])
    for inscricao in queryset.order_by("criada_em"):
        escritor.writerow(
            [
                _celula(inscricao.email),
                timezone.localtime(inscricao.criada_em).isoformat(),
                timezone.localtime(inscricao.consentimento_em).isoformat(),
            ]
        )
    return resposta


@admin.register(Inscricao)
class InscricaoAdmin(admin.ModelAdmin):
    list_display = ("email", "ativa", "criada_em", "consentimento_em", "origem")
    list_filter = ("ativa",)
    search_fields = ("email",)
    readonly_fields = ("criada_em", "token")
    actions = [exportar_csv]
