from pathlib import Path
from uuid import uuid4

from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import models, transaction

from .acesso import PublicacaoDeliberadaAdmin, membro
from .midia_membros import PREFIXO, TIPOS
from .models import Ato, Episodio, GrafoMuseu, PostImersivo, Serie, VotoPlacar
from .servicos.museu import validar_grafo


class ImersivoAdmin(PublicacaoDeliberadaAdmin, admin.ModelAdmin):
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        rota = request.resolver_match
        if (
            request.method == "POST"
            and rota
            and rota.url_name.endswith(("_change", "_delete"))
        ):
            return queryset.select_for_update()
        return queryset

    def has_module_permission(self, request):
        return membro(request.user) and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return membro(request.user) and super().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return membro(request.user) and super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        return membro(request.user) and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return membro(request.user) and super().has_delete_permission(request, obj)

    def get_form(self, request, obj=None, **kwargs):
        base = super().get_form(request, obj, **kwargs)
        arquivos = [
            campo.name
            for campo in self.model._meta.fields
            if isinstance(campo, models.FileField)
        ]

        class Formulario(base):
            def clean(self):
                dados = super().clean()
                for campo in arquivos:
                    anexo = dados.get(campo)
                    if not anexo:
                        continue
                    if Path(anexo.name).suffix.lower() not in TIPOS:
                        self.add_error(campo, "Formato de mídia não aceito.")
                    if dados.get("visibilidade") == "publico" and (
                        campo in self.changed_data or anexo.name.startswith(PREFIXO)
                    ):
                        self.add_error(
                            campo, "Remova o arquivo privado antes de tornar público."
                        )
                return dados

        return Formulario


class AtoInline(admin.StackedInline):
    model = Ato
    extra = 1
    ordering = ("ordem",)


@admin.register(PostImersivo)
class PostImersivoAdmin(ImersivoAdmin):
    list_display = ("titulo", "slug", "publicado", "visibilidade")
    list_filter = ("publicado",)
    search_fields = ("titulo", "slug")
    prepopulated_fields = {"slug": ("titulo",)}
    inlines = [AtoInline]
    actions = ["copiar_para_membros"]

    @admin.action(description="Criar cópia privada com os atos")
    @transaction.atomic
    def copiar_para_membros(self, request, queryset):
        if not self.has_add_permission(request):
            return
        for origem in queryset.filter(visibilidade="publico").select_for_update():
            copia = PostImersivo.objects.create(
                slug=f"copia-{uuid4().hex}", titulo=origem.titulo, publicado=True
            )
            Ato.objects.bulk_create(
                [
                    Ato(
                        post=copia,
                        ordem=ato.ordem,
                        titulo=ato.titulo,
                        texto=ato.texto,
                        efeito=ato.efeito,
                        parametros=ato.parametros,
                        reduzido=ato.reduzido,
                    )
                    for ato in origem.atos.all()
                ]
            )
            self.message_user(request, f"Cópia para membros: /imersivo/{copia.slug}/")


@admin.register(Serie)
class SerieAdmin(ImersivoAdmin):
    list_display = ("titulo", "slug", "ordem", "publicado")
    list_filter = ("publicado",)
    search_fields = ("titulo", "slug")
    prepopulated_fields = {"slug": ("titulo",)}
    fields = (
        "slug",
        "titulo",
        "resumo",
        "capa",
        "ordem",
        "publicado",
        "visibilidade",
        "hub",
        "trailer",
        "trailer_poster",
        "trailer_legenda",
    )

    def has_delete_permission(self, request, obj=None):
        if obj and (
            obj.episodios.filter(visibilidade="publico").exists()
            or GrafoMuseu.objects.filter(serie=obj, visibilidade="publico").exists()
        ):
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Episodio)
class EpisodioAdmin(ImersivoAdmin):
    list_display = ("__str__", "serie", "numero", "publicado")
    list_filter = ("serie", "publicado")
    search_fields = ("titulo", "slug")
    exclude = ("video_url", "video_imagetools_uuid")


@admin.register(GrafoMuseu)
class GrafoMuseuAdmin(ImersivoAdmin):
    def get_form(self, request, obj=None, **kwargs):
        base = super().get_form(request, obj, **kwargs)

        class Formulario(base):
            def clean_dados(self):
                dados = self.cleaned_data["dados"]
                validar_grafo(dados)
                if any(bloco.get("video_imagetools_uuid") for bloco in dados["blocos"]):
                    raise ValidationError(
                        "Envio de mídia externa indisponível neste fluxo."
                    )
                return dados

        return Formulario


@admin.register(VotoPlacar)
class VotoPlacarAdmin(admin.ModelAdmin):
    list_display = ("obra", "utilizador", "proximidade", "preocupacao", "atualizado_em")
    list_filter = ("obra",)
    search_fields = ("obra",)
    raw_id_fields = ("utilizador",)
