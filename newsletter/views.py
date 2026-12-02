from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from . import limite
from .forms import InscricaoForm
from .models import Inscricao

SESSAO_TOKEN = "newsletter_token"


def _303(url):
    resposta = HttpResponseRedirect(url)
    resposta.status_code = 303
    return resposta


@require_http_methods(["GET", "POST"])
def inscrever(request):
    if request.method == "GET":
        return render(request, "newsletter/inscrever.html")
    segundos = limite.espera(request)
    if segundos:
        return limite.resposta_429(request, segundos)
    form = InscricaoForm(request.POST)
    if not form.is_valid():
        return render(request, "newsletter/inscrever.html", {"form_newsletter": form})
    limite.contar(request)
    # Mesma resposta para e-mail novo, repetido ou robô: não se revela quem já
    # está inscrito. O link de saída só aparece a quem acabou de criar a inscrição
    # (dá-lo para um e-mail que já existia deixaria qualquer um tirar outra pessoa).
    request.session.pop(SESSAO_TOKEN, None)
    if not form.e_robo():
        inscricao, criada = Inscricao.inscrever(
            form.cleaned_data["email"], form.cleaned_data["origem"]
        )
        if criada:
            request.session[SESSAO_TOKEN] = str(inscricao.token)
    return _303(reverse("newsletter:obrigado"))


@require_http_methods(["GET"])
def obrigado(request):
    token = request.session.get(SESSAO_TOKEN)
    return render(request, "newsletter/obrigado.html", {"token": token})


@require_http_methods(["GET", "POST"])
def sair(request, token):
    inscricao = get_object_or_404(Inscricao, token=token)
    if request.method == "POST":
        inscricao.sair()
        return _303(request.path)
    return render(request, "newsletter/sair.html", {"inscricao": inscricao})
