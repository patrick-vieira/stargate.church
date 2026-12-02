from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render

from . import limite
from .forms import CriarContaForm, EntrarForm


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
