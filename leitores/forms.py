from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


class BaseA11yFormMixin:
    def full_clean(self):
        super().full_clean()
        for field_name in self.errors:
            if field_name in self.fields:
                self.fields[field_name].widget.attrs["aria-describedby"] = (
                    f"erro-{field_name}"
                )
        # Erro non-field (ex.: «e-mail ou senha incorretos»): não aponta para um campo,
        # por isso todos os campos ficam inválidos e ligados ao aviso geral. Sem JS.
        if self.non_field_errors():
            for campo in self.fields.values():
                campo.widget.attrs["aria-invalid"] = "true"
                campo.widget.attrs["aria-describedby"] = "erro-geral"


class EntrarForm(BaseA11yFormMixin, AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "E-mail ou senha incorretos.",
        "inactive": "Esta conta está inativa.",
    }


class CriarContaForm(BaseA11yFormMixin, forms.Form):
    email = forms.EmailField(
        label="E-mail",
        error_messages={"invalid": "Informe um e-mail válido."},
    )
    senha = forms.CharField(label="Senha", strip=False, widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        modelo = get_user_model()
        limite = modelo._meta.get_field(modelo.USERNAME_FIELD).max_length
        username = modelo.normalize_username(email)
        if limite is not None and len(username) > limite:
            raise ValidationError(
                "Use um e-mail com no máximo %(limite)s caracteres.",
                code="max_length",
                params={"limite": limite},
            )
        if modelo.objects.filter(username__iexact=username).exists():
            raise ValidationError("Já existe uma conta com este e-mail.")
        return email

    def clean_senha(self):
        senha = self.cleaned_data["senha"]
        if not senha.strip():
            raise ValidationError(
                self.fields["senha"].error_messages["required"], code="required"
            )
        return senha

    def clean(self):
        dados = super().clean()
        senha, email = dados.get("senha"), dados.get("email")
        if senha:
            user = get_user_model()(username=email or "", email=email or "")
            try:
                validate_password(senha, user)
            except ValidationError as erro:
                self.add_error("senha", erro)
        return dados

    def guardar(self):
        email = self.cleaned_data["email"]
        return get_user_model().objects.create_user(
            username=email, email=email, password=self.cleaned_data["senha"]
        )


class ApagarContaForm(BaseA11yFormMixin, forms.Form):
    """Confirma com a senha atual (não com uma palavra): quem só tem a sessão
    aberta, num computador partilhado, não consegue apagar a conta de outro."""

    senha = forms.CharField(
        label="Senha atual",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        error_messages={"required": "Escreva a sua senha atual."},
    )

    def __init__(self, utilizador, *args, **kwargs):
        self.utilizador = utilizador
        super().__init__(*args, **kwargs)

    def clean_senha(self):
        senha = self.cleaned_data["senha"]
        if not self.utilizador.check_password(senha):
            raise ValidationError("A senha não confere.")
        return senha
