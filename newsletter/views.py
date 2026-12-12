from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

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
    # ou a quem já a tem guardada na conta (dá-lo para um e-mail que já existia
    # deixaria qualquer um tirar outra pessoa).
    request.session.pop(SESSAO_TOKEN, None)
    if not form.e_robo():
        leitor = request.user if request.user.is_authenticated else None
        inscricao, criada = Inscricao.inscrever(
            form.cleaned_data["email"], form.cleaned_data["origem"], leitor=leitor
        )
        if criada or inscricao.e_do_leitor(request.user):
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
        if request.session.get(SESSAO_TOKEN) == str(token):
            request.session.pop(SESSAO_TOKEN)
        return _303(reverse("newsletter:saiu"))
    return render(request, "newsletter/sair.html", {"inscricao": inscricao})


@require_http_methods(["GET"])
def saiu(request):
    return render(request, "newsletter/saiu.html")


@require_POST
@login_required
def guardar_na_conta(request, token):
    """Quem tem o link de saída e sessão iniciada guarda-o na conta, para o
    reencontrar depois (ainda não enviamos e-mail com ele). Uma inscrição já
    guardada noutra conta não muda de dono."""
    inscricao = get_object_or_404(Inscricao, token=token)
    if inscricao.leitor_id is None:
        Inscricao.objects.filter(pk=inscricao.pk, leitor__isnull=True).update(
            leitor=request.user
        )
        inscricao = get_object_or_404(Inscricao, pk=inscricao.pk)
    if not inscricao.e_do_leitor(request.user):
        raise Http404
    messages.success(request, "O link de saída da newsletter ficou na sua conta.")
    return _303(f"{reverse('leitores:conta')}#newsletter")
