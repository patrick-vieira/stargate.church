from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import Artigo, Autor, Comentario, Fonte, NumeroDestaque, Revisao, Tema


@admin.register(Comentario)
class ComentarioAdmin(admin.ModelAdmin):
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


@admin.register(Tema)
class TemaAdmin(admin.ModelAdmin):
    list_display = ("nome", "slug")
    search_fields = ("nome", "slug")
    prepopulated_fields = {"slug": ("nome",)}


@admin.register(Fonte)
class FonteAdmin(admin.ModelAdmin):
    list_display = ("nome", "url", "descricao", "data", "confiavel")
    list_editable = ("data",)
    list_filter = ("confiavel", ("data", admin.EmptyFieldListFilter))
    search_fields = ("nome", "url")


@admin.register(Autor)
class AutorAdmin(admin.ModelAdmin):
    list_display = ("nome", "slug", "funcao", "ativo")
    list_filter = ("ativo",)
    search_fields = ("nome", "slug")
    prepopulated_fields = {"slug": ("nome",)}


class RevisaoInline(admin.TabularInline):
    model = Revisao
    extra = 0


@admin.register(Artigo)
class ArtigoAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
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
    list_filter = ("estado", "destaque", "ficcao", "demonstracao", "temas")
    search_fields = ("titulo", "slug", "resumo")
    prepopulated_fields = {"slug": ("titulo",)}
    filter_horizontal = ("temas", "fontes")
    readonly_fields = ("verificado_por", "verificado_em")
    inlines = [RevisaoInline]
    actions = ["verificar_artigos", "publicar_artigos"]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("verificado_por")
            .prefetch_related("fontes", "revisoes")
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


@admin.register(NumeroDestaque)
class NumeroDestaqueAdmin(admin.ModelAdmin):
    list_display = ("valor", "texto", "tema", "ordem", "ativo")
    list_filter = ("ativo", "tema")
    list_editable = ("ordem", "ativo")
