from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core import seo
from core.acesso import membro, resposta_privada
from leitores import tecto
from leitores.models import UsoDiario

from . import autoria, servicos
from . import busca as busca_servico
from .forms import BuscaForm, ComentarioForm
from .models import Comentario, Tema


def home(request):
    destaque = servicos.manchete(request.user)
    recentes = servicos.futuro_hoje(destaque, user=request.user)
    contexto = {
        "manchete": destaque,
        "futuro_hoje": recentes,
        "ultimas": servicos.ultimas(
            [destaque, *recentes], request.GET.get("pagina"), user=request.user
        ),
        "numeros": servicos.numeros_destaque(),
    }
    resposta = render(request, "noticias/home.html", contexto)
    return resposta_privada(resposta) if membro(request.user) else resposta


@require_GET
def busca(request):
    form = BuscaForm(request.GET)
    consulta = ""
    resultados = None
    if form.is_valid():
        consulta = form.cleaned_data["q"]
        resultados = busca_servico.procurar(consulta, request.GET.get("pagina"))
    return render(
        request,
        "noticias/busca.html",
        {
            "form_busca": form,
            "consulta": consulta,
            "resultados": resultados,
        },
    )


def autor(request, slug):
    persona, artigos = autoria.pagina_do_autor(slug, request.GET.get("pagina"))
    return render(
        request, "noticias/autor.html", {"autor": persona, "artigos": artigos}
    )


def tema(request, slug):
    tema_atual = get_object_or_404(Tema, slug=slug)
    contexto = {
        "tema": tema_atual,
        "tema_atual": tema_atual,
        "artigos": servicos.artigos_do_tema(
            tema_atual, request.GET.get("pagina"), user=request.user
        ),
    }
    resposta = render(request, "noticias/tema.html", contexto)
    return resposta_privada(resposta) if membro(request.user) else resposta


def _render_artigo(request, publicado, form, status=200):
    corpo, indice = servicos.processar_corpo(publicado.corpo)
    # As fontes vêm pré-carregadas (_publicado): a regra do selo e a lista
    # partilham a mesma consulta.
    fontes = [fonte for fonte in publicado.fontes.all() if fonte.confiavel]
    teto = tecto.limite(UsoDiario.COMENTARIO)
    contexto = {
        "artigo": publicado,
        "verificado": publicado.selo_verificado,
        "tema_atual": publicado.tema_principal,
        "corpo": corpo,
        "indice": indice,
        "capitular": servicos.capitular_cabe(publicado.corpo),
        "fontes": fontes,
        "relacionados": servicos.relacionados(publicado),
        "comentarios_publicados": Comentario.objects.filter(
            artigo=publicado, estado=Comentario.Estado.PUBLICADO
        ).order_by("criado_em"),
        "form_comentario": form,
        "comentarios_teto": teto,
        "comentarios_restantes": tecto.restante(request.user, UsoDiario.COMENTARIO),
        "seo": servicos.meta_do_artigo(request, publicado),
    }
    resposta = render(request, "noticias/artigo.html", contexto, status=status)
    return (
        resposta_privada(resposta) if publicado.visibilidade == "membros" else resposta
    )


def _publicado(slug, user=None):
    return get_object_or_404(
        servicos.artigos_publicados(user).prefetch_related("fontes"), slug=slug
    )


def artigo(request, slug):
    publicado = _publicado(slug, request.user)
    return _render_artigo(request, publicado, ComentarioForm())


@require_POST
@login_required
def comentar(request, slug):
    publicado = _publicado(slug, request.user)
    form = ComentarioForm(request.POST)
    if not form.is_valid():
        # Re-renderiza o artigo com o form e os erros: sem redirect, sem perder o texto.
        return _render_artigo(request, publicado, form, status=400)
    # O tecto só gasta depois de o form validar.
    if not tecto.consumir(request.user, UsoDiario.COMENTARIO):
        messages.error(request, "Limite diário de comentários atingido. Volte amanhã.")
        return _render_artigo(request, publicado, form, status=429)
    Comentario.objects.create(
        artigo=publicado,
        autor=request.user,
        nome=form.cleaned_data["nome"],
        texto=form.cleaned_data["texto"],
    )
    messages.success(request, "Recebemos o seu comentário. Ele aparece após a revisão.")
    return redirect(f"{publicado.get_absolute_url()}#comentarios")


@require_http_methods(["GET", "POST"])
@login_required
def apagar_comentario(request, pk):
    """GET confirma, POST apaga a linha. Só o autor: os outros recebem 404 (não
    se revela se o comentário existe). O tecto diário não devolve o comentário
    apagado, senão apagar e voltar a escrever contornava o limite."""
    comentario = get_object_or_404(
        Comentario.objects.select_related("artigo"), pk=pk, autor=request.user
    )
    if comentario.artigo.visibilidade != "publico" and not membro(request.user):
        from django.http import Http404

        raise Http404
    if request.method == "POST":
        comentario.delete()
        messages.success(request, "Comentário apagado.")
        resposta = redirect(f"{reverse('leitores:conta')}#comentarios")
        resposta.status_code = 303
        return resposta
    return render(
        request, "noticias/apagar_comentario.html", {"comentario": comentario}
    )


# Páginas fixas do rodapé: nome da URL → (título, description, template).
PAGINAS = {
    "sobre": (
        "Sobre o Stargate",
        "O Stargate é um portal de notícias de tecnologia, ciência e futuro, "
        "com otimismo e fontes. Quem faz, o que você encontra e como participar.",
        "noticias/paginas/sobre.html",
    ),
    "como_verificamos": (
        "Como verificamos",
        "O caminho de uma notícia no Stargate: rascunho, verificação e publicação, "
        "as fontes confiáveis e o que querem dizer os selos Verificado e FICÇÃO.",
        "noticias/paginas/como_verificamos.html",
    ),
    "privacidade": (
        "Política de privacidade",
        "Que dados o Stargate guarda, para quê e por quanto tempo: conta, "
        "comentários, votos, newsletter e cookies.",
        "noticias/paginas/privacidade.html",
    ),
}


def pagina(request, nome):
    titulo, descricao, template = PAGINAS[nome]
    contexto = {
        "titulo_pagina": titulo,
        "seo": seo.meta(request, titulo, reverse(f"noticias:{nome}"), descricao),
    }
    return render(request, template, contexto)
