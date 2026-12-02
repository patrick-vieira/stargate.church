from .forms import InscricaoForm


def formulario(request):
    """O formulário vazio do bloco #assinar (noticias/base.html).

    A view de inscrição, quando há erros, passa o seu próprio ``form_newsletter``,
    que tem precedência sobre este.
    """
    return {"form_newsletter": InscricaoForm(initial={"origem": request.path})}
