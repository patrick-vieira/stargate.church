from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render

from . import limite
from .forms import CriarContaForm, EntrarForm


class Entrar(LoginView):
    template_name = "leitores/entrar.html"
    form_class = EntrarForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        if not limite.permitido(request, "entrar", request.POST.get("username", "")):
            # Form NÃO preenchido: ler os erros de um form ligado correria o
            # full_clean -> authenticate, e o 429 deixaria de ser opaco.
            form = self.form_class(
                request, initial={"username": request.POST.get("username", "")}
            )
            contexto = self.get_context_data(form=form)
            contexto["limite_aviso"] = limite.AVISO
            return self.render_to_response(contexto, status=429)
        return super().post(request, *args, **kwargs)


class Sair(LogoutView):
    """Só POST (o Django já recusa GET)."""


def criar(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    if request.method == "POST" and not limite.permitido(
        request, "criar", request.POST.get("email", "")
    ):
        return render(
            request,
            "leitores/criar.html",
            {"form": CriarContaForm(), "limite_aviso": limite.AVISO},
            status=429,
        )
    form = CriarContaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.guardar())
        return redirect("core:home")
    return render(request, "leitores/criar.html", {"form": form})
