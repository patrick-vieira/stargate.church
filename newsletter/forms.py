from django import forms

from leitores.forms import BaseA11yFormMixin

from .models import normalizar_email

CONSENTIMENTO = (
    "Aceito que guardem o meu e-mail para me avisar quando a primeira edição sair; "
    "posso sair a qualquer momento."
)


class InscricaoForm(BaseA11yFormMixin, forms.Form):
    email = forms.EmailField(
        label="E-mail",
        max_length=254,
        error_messages={
            "required": "Informe o seu e-mail.",
            "invalid": "Informe um e-mail válido.",
        },
        widget=forms.EmailInput(
            attrs={
                "placeholder": "seu@email.com",
                "autocomplete": "email",
                "aria-label": "E-mail",
            }
        ),
    )
    consentimento = forms.BooleanField(
        label=CONSENTIMENTO,
        error_messages={
            "required": "Marque a caixa para aceitar que guardemos o seu e-mail."
        },
    )
    # Honeypot: escondido de pessoas (CSS, aria-hidden e fora do Tab); um robô
    # que o preenche recebe a mesma resposta, mas nada é gravado.
    site = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}),
    )
    origem = forms.CharField(required=False, max_length=200, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "news-%s")
        super().__init__(*args, **kwargs)

    def full_clean(self):
        super().full_clean()
        for nome in self.errors:
            if nome in self.fields:
                self.fields[nome].widget.attrs["aria-invalid"] = "true"

    def clean_email(self):
        return normalizar_email(self.cleaned_data["email"])

    def clean_origem(self):
        origem = self.cleaned_data["origem"].strip()
        # Só um caminho do próprio site (nada de URLs de fora).
        if origem.startswith("/") and not origem.startswith("//"):
            return origem
        return ""

    def e_robo(self) -> bool:
        return bool(self.cleaned_data.get("site"))
