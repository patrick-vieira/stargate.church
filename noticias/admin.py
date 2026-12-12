from uuid import uuid4

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction

from core.acesso import PublicacaoDeliberadaAdmin, membro

from .models import Artigo, Autor, Comentario, Fonte, NumeroDestaque, Tema


class AdminDeMembros:
    def has_module_permission(self, request):
        return membro(request.user) and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return membro(request.user) and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return membro(request.user) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return membro(request.user) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return membro(request.user) and super().has_delete_permission(request, obj)


@admin.register(Comentario)
class ComentarioAdmin(AdminDeMembros, admin.ModelAdmin):
    list_display = ("nome", "artigo", "estado", "criado_em")
    list_filter = ("estado",)
    search_fields = ("nome", "texto")
    actions = ["publicar", "ocultar"]

    @admin.action(description="Publicar comentários selecionados")
    def publicar(self, request, queryset):
        n = queryset.update(estado=Comentario.Estado.PUBLICADO)
        self.message_user(request, f"{n} comentário(s) publicado(s).")

    @admin.action(description="Ocultar comentários selecionados")
    def ocultar(self, request, queryset):
        n = queryset.update(estado=Comentario.Estado.OCULTO)
        self.message_user(request, f"{n} comentário(s) ocultado(s).")


class RelacaoPublicaProtegidaAdmin:
    """Entidades compartilhadas por matérias públicas são somente leitura."""

    def has_change_permission(self, request, obj=None):
        if obj and obj.artigos.filter(visibilidade="publico").exists():
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.artigos.filter(visibilidade="publico").exists():
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions


@admin.register(Tema)
class TemaAdmin(AdminDeMembros, RelacaoPublicaProtegidaAdmin, admin.ModelAdmin):
    list_display = ("nome", "slug")
    search_fields = ("nome", "slug")
    prepopulated_fields = {"slug": ("nome",)}


@admin.register(Fonte)
class FonteAdmin(AdminDeMembros, RelacaoPublicaProtegidaAdmin, admin.ModelAdmin):
    list_display = ("nome", "url", "descricao", "data", "confiavel")
    list_filter = ("confiavel", ("data", admin.EmptyFieldListFilter))
    search_fields = ("nome", "url")


@admin.register(Autor)
class AutorAdmin(AdminDeMembros, RelacaoPublicaProtegidaAdmin, admin.ModelAdmin):
    list_display = ("nome", "slug", "funcao", "ativo")
    list_filter = ("ativo",)
    search_fields = ("nome", "slug")
    prepopulated_fields = {"slug": ("nome",)}


@admin.register(Artigo)
class ArtigoAdmin(AdminDeMembros, PublicacaoDeliberadaAdmin, admin.ModelAdmin):
    list_display = (
        "titulo",
        "visibilidade",
        "autor",
        "estado",
        "destaque",
        "ficcao",
        "selo",
        "criado_em",
        "publicado_em",
        "verificado_por",
        "verificado_em",
    )
    list_filter = (
        "estado",
        "visibilidade",
        "destaque",
        "ficcao",
        "demonstracao",
        "temas",
    )
    search_fields = ("titulo", "slug", "resumo")
    prepopulated_fields = {"slug": ("titulo",)}
    filter_horizontal = ("temas", "fontes")
    readonly_fields = ("verificado_por", "verificado_em")
    actions = ["verificar_artigos", "publicar_artigos", "copiar_para_membros"]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("verificado_por")
            .prefetch_related("fontes")
        )

    @admin.display(boolean=True, description="selo Verificado")
    def selo(self, artigo):
        return artigo.selo_verificado

    def _avisar_sem_selo(self, request, artigo):
        """Publicar não exige o selo; mas o admin avisa se o publicado sai sem ele."""
        if artigo.estado != Artigo.Estado.PUBLICADO or artigo.ficcao:
            return
        pendencias = artigo.pendencias_verificado()
        if pendencias:
            self.message_user(
                request,
                f"{artigo}: publicado sem o selo Verificado (todas as fontes "
                f"precisam ser datadas e confiáveis). {' '.join(pendencias)}",
                level=messages.WARNING,
            )

    def change_view(self, request, object_id, form_url="", extra_context=None):
        if request.method == "GET":
            artigo = self.get_object(request, object_id)
            if artigo is not None:
                self._avisar_sem_selo(request, artigo)
        return super().change_view(request, object_id, form_url, extra_context)

    def _aplicar(self, request, queryset, metodo, rotulo):
        feitos = 0
        for artigo in queryset:
            if artigo.visibilidade == "publico":
                self.message_user(
                    request,
                    f"{artigo}: edição pública bloqueada.",
                    level=messages.ERROR,
                )
                continue
            try:
                if metodo == "verificar":
                    artigo.verificar(request.user)
                else:
                    getattr(artigo, metodo)()
            except ValidationError as exc:
                self.message_user(
                    request,
                    f"{artigo}: {' '.join(exc.messages)}",
                    level=messages.ERROR,
                )
            else:
                feitos += 1
                self._avisar_sem_selo(request, artigo)
        if feitos:
            self.message_user(request, f"{feitos} artigo(s) {rotulo}.")

    @admin.action(description="Verificar artigos selecionados")
    def verificar_artigos(self, request, queryset):
        self._aplicar(request, queryset, "verificar", "verificado(s)")

    @admin.action(description="Publicar artigos selecionados")
    def publicar_artigos(self, request, queryset):
        self._aplicar(request, queryset, "publicar", "publicado(s)")

    @admin.action(description="Copiar artigos para rascunhos de membros")
    def copiar_para_membros(self, request, queryset):
        if not membro(request.user):
            self.message_user(
                request, "Apenas o membro pode criar cópias.", level=messages.ERROR
            )
            return
        with transaction.atomic():
            for artigo in queryset:
                temas, fontes = list(artigo.temas.all()), list(artigo.fontes.all())
                artigo.pk = None
                artigo.slug = f"copia-{uuid4().hex}"
                artigo.visibilidade = "membros"
                artigo.estado = Artigo.Estado.RASCUNHO
                artigo.publicado_em = None
                artigo.verificado_por = None
                artigo.verificado_em = None
                artigo.save(force_insert=True)
                artigo.temas.set(temas)
                artigo.fontes.set(fontes)


@admin.register(NumeroDestaque)
class NumeroDestaqueAdmin(admin.ModelAdmin):
    list_display = ("valor", "texto", "tema", "ordem", "ativo")
    list_filter = ("ativo", "tema")
    list_editable = ("ordem", "ativo")
