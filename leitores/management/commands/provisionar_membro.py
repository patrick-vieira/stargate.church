"""Concede acesso ao único membro mediante identidade e segredo explícitos."""

import sys

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.acesso import MEMBROS


class Command(BaseCommand):
    help = "Provisiona um único membro; senha é recebida pela entrada padrão."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)

    def handle(self, *args, **options):
        senha = sys.stdin.readline().rstrip("\r\n")
        if not senha:
            raise CommandError("Senha ausente na entrada padrão.")
        User = get_user_model()
        with transaction.atomic():
            grupo, _ = Group.objects.get_or_create(name=MEMBROS)
            grupo = Group.objects.select_for_update().get(pk=grupo.pk)
            username = options["username"]
            existente = User.objects.filter(username=username).first()
            if grupo.user_set.exclude(username=username).exists():
                raise CommandError("Já existe outro membro; nenhuma alteração feita.")
            if existente:
                if not existente.is_active or not existente.check_password(senha):
                    raise CommandError("Conta inativa ou credencial inválida.")
                usuario = existente
            else:
                usuario = User(username=username)
                try:
                    validate_password(senha, usuario)
                except ValidationError as exc:
                    raise CommandError(
                        "Senha não atende à política configurada."
                    ) from exc
                usuario.set_password(senha)
                usuario.full_clean()
                usuario.save()
            grupo.user_set.add(usuario)
        self.stdout.write("Membro provisionado.")
