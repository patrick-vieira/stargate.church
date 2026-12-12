from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.test import TestCase

from leitores.forms import CriarContaForm

User = get_user_model()


class CriarContaFormTests(TestCase):
    def test_email_no_limite_do_username_e_aceito(self):
        campo = User._meta.get_field(User.USERNAME_FIELD)
        email = (
            "a" * 64 + "@" + "b" * 40 + "." + "c" * (campo.max_length - 110) + ".com"
        )
        validate_email(email)
        form = CriarContaForm(data={"email": email, "senha": "Uma-senha-forte-91"})
        self.assertTrue(form.is_valid())
        user = form.guardar()
        self.assertEqual(len(user.get_username()), campo.max_length)

    def test_email_acima_do_limite_do_username_e_rejeitado(self):
        campo = User._meta.get_field(User.USERNAME_FIELD)
        email = (
            "a" * 64 + "@" + "b" * 40 + "." + "c" * (campo.max_length - 109) + ".com"
        )
        validate_email(email)
        with self.assertRaises(ValidationError):
            campo.clean(email, User())
        form = CriarContaForm(data={"email": email, "senha": "Uma-senha-forte-91"})
        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.errors["email"],
            [f"Use um e-mail com no máximo {campo.max_length} caracteres."],
        )

    def test_limite_verifica_email_depois_da_normalizacao(self):
        campo = User._meta.get_field(User.USERNAME_FIELD)
        email = (
            "İ"
            + "a" * 63
            + "@"
            + "b" * 40
            + "."
            + "c" * (campo.max_length - 110)
            + ".com"
        )
        self.assertEqual(len(email), campo.max_length)
        self.assertEqual(len(email.lower()), campo.max_length + 1)
        validate_email(email)
        form = CriarContaForm(data={"email": email, "senha": "Uma-senha-forte-91"})
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_limite_verifica_expansao_nfkc_do_username(self):
        campo = User._meta.get_field(User.USERNAME_FIELD)
        email = (
            "a" * 64
            + "@"
            + "ﬃ"
            + "b" * 39
            + "."
            + "c" * (campo.max_length - 110)
            + ".com"
        )
        validate_email(email)
        self.assertEqual(len(email.lower()), campo.max_length)
        self.assertEqual(
            len(User.normalize_username(email.lower())), campo.max_length + 2
        )
        form = CriarContaForm(data={"email": email, "senha": "Uma-senha-forte-91"})
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_email_normalizado(self):
        form = CriarContaForm(
            data={"email": "  Leitor@Exemplo.com  ", "senha": "Uma-senha-forte-91"}
        )
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["email"], "leitor@exemplo.com")

    def test_email_duplicado_mesma_grafia_rejeitado(self):
        User.objects.create_user(
            username="leitor@exemplo.com",
            email="leitor@exemplo.com",
            password="uma-senha-forte-91",
        )
        form = CriarContaForm(
            data={"email": "leitor@exemplo.com", "senha": "outra-senha-forte"}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)
        self.assertEqual(form.errors["email"], ["Já existe uma conta com este e-mail."])

    def test_email_duplicado_outra_grafia_rejeitado(self):
        User.objects.create_user(
            username="leitor@exemplo.com",
            email="leitor@exemplo.com",
            password="uma-senha-forte-91",
        )
        form = CriarContaForm(
            data={"email": "  LEITOR@exemplo.com ", "senha": "outra-senha-forte"}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)
        self.assertEqual(form.errors["email"], ["Já existe uma conta com este e-mail."])

    def test_equivalente_nfkc_de_identidade_existente_rejeitado(self):
        User.objects.create_user("leitor@ffi.example", password="Uma-senha-forte-91")
        form = CriarContaForm(
            data={"email": "leitor@ﬃ.example", "senha": "Outra-senha-forte-92"}
        )
        self.assertEqual(
            form.fields["email"].clean("leitor@ﬃ.example"), "leitor@ﬃ.example"
        )
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["email"], ["Já existe uma conta com este e-mail."])

    def test_email_distinto_preserva_email_e_normaliza_so_identidade(self):
        User.objects.create_user("leitor@ffi.example", password="Uma-senha-forte-91")
        form = CriarContaForm(
            data={"email": "outra@ﬃ.example", "senha": "Outra-senha-forte-92"}
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["email"], "outra@ﬃ.example")
        user = form.guardar()
        self.assertEqual(user.username, "outra@ffi.example")
        self.assertEqual(user.email, "outra@ﬃ.example")
        self.assertTrue(user.check_password("Outra-senha-forte-92"))

    def test_identidade_nfkc_duplicada_mantem_comparacao_sem_caixa(self):
        User.objects.create_user("LEITOR@FFI.example", password="Uma-senha-forte-91")
        form = CriarContaForm(
            data={"email": "leitor@ﬃ.example", "senha": "Outra-senha-forte-92"}
        )
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["email"], ["Já existe uma conta com este e-mail."])

    def test_senha_curta_ou_fraca(self):
        form = CriarContaForm(data={"email": "leitor@exemplo.com", "senha": "123"})
        self.assertFalse(form.is_valid())
        self.assertIn("senha", form.errors)

    def test_senha_igual_ao_email(self):
        form = CriarContaForm(
            data={"email": "leitor@exemplo.com", "senha": "leitor@exemplo.com"}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("senha", form.errors)

    def test_guardar_cria_utilizador(self):
        form = CriarContaForm(
            data={"email": "leitor@exemplo.com", "senha": "Uma-senha-forte-91"}
        )
        self.assertTrue(form.is_valid())
        user = form.guardar()
        self.assertEqual(user.username, "leitor@exemplo.com")
        self.assertEqual(user.email, "leitor@exemplo.com")
        self.assertTrue(user.check_password("Uma-senha-forte-91"))

    def test_senha_preserva_espacos_escolhidos(self):
        senha = "  Uma-senha-forte-91  "
        form = CriarContaForm(data={"email": "leitor@exemplo.com", "senha": senha})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["senha"], senha)
        user = form.guardar()
        self.assertTrue(user.check_password(senha))
        self.assertFalse(user.check_password(senha.strip()))

    def test_senha_so_com_espacos_continua_invalida(self):
        for senha in ("", "   ", " " * 30):
            with self.subTest(senha=repr(senha)):
                form = CriarContaForm(
                    data={"email": "leitor@exemplo.com", "senha": senha}
                )
                self.assertFalse(form.is_valid())
                self.assertIn("senha", form.errors)
