from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from newsletter.models import Inscricao

from . import apagar, limite
from .forms import ApagarContaForm, CriarContaForm, EntrarForm


class Entrar(LoginView):
    template_name = "leitores/entrar.html"
    authentication_form = EntrarForm
    form_class = EntrarForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        # O limite decide-se antes do authenticate (ver leitores/limite.py).
        segundos = limite.antes_de_entrar(request)
        if segundos:
            return limite.resposta_429(request, segundos)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        limite.entrada_certa(self.request)
        return super().form_valid(form)

    def form_invalid(self, form):
        limite.entrada_falhou(self.request)
        return super().form_invalid(form)


class Sair(LogoutView):
    """Só POST (o Django já recusa GET)."""


def criar(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    if request.method == "POST":
        segundos = limite.antes_de_criar(request)
        if segundos:
            return limite.resposta_429(request, segundos)
    form = CriarContaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        utilizador = form.guardar()
        limite.conta_criada(request)
        login(request, utilizador)
        return redirect("core:home")
    return render(request, "leitores/criar.html", {"form": form})


def _303(url):
    resposta = HttpResponseRedirect(url)
    resposta.status_code = 303
    return resposta


@require_GET
@login_required
def conta(request):
    """A área do leitor: comentários, newsletter e o caminho para apagar a conta."""
    contexto = {
        "comentarios": request.user.comentarios.select_related("artigo"),
        "inscricoes": Inscricao.objects.filter(leitor=request.user),
    }
    return render(request, "leitores/conta.html", contexto)


@require_http_methods(["GET", "POST"])
@login_required
def apagar_conta(request):
    utilizador = request.user
    # Contas da equipa (admin) não se apagam por aqui: um clique a mais tiraria
    # o acesso ao admin. Apagam-se no próprio admin.
    equipa = utilizador.is_staff or utilizador.is_superuser
    contexto = {"equipa": equipa, "resumo": apagar.resumo(utilizador)}
    if equipa:
        return render(
            request,
            "leitores/apagar_conta.html",
            contexto,
            status=403 if request.method == "POST" else 200,
        )
    if request.method == "POST":
        segundos = limite.antes_de_apagar(request)
        if segundos:
            return limite.resposta_429(request, segundos)
        form = ApagarContaForm(utilizador, request.POST)
        if form.is_valid():
            limite.apagar_senha_certa(request)
            apagar.apagar_conta(utilizador)
            logout(request)
            return _303(reverse("leitores:conta_apagada"))
        limite.apagar_senha_errada(request)
    else:
        form = ApagarContaForm(utilizador)
    contexto["form"] = form
    return render(request, "leitores/apagar_conta.html", contexto)


@require_GET
def conta_apagada(request):
    return render(request, "leitores/conta_apagada.html")
