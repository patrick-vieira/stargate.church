"""Inscrições na newsletter. Só guardamos: ainda não há envio de e-mail."""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def normalizar_email(email: str) -> str:
    return (email or "").strip().lower()


class Inscricao(models.Model):
    email = models.EmailField("e-mail", unique=True)
    criada_em = models.DateTimeField("criada em", auto_now_add=True)
    consentimento_em = models.DateTimeField("consentimento em")
    token = models.UUIDField(
        "token de saída", default=uuid.uuid4, unique=True, editable=False
    )
    origem = models.CharField("origem", max_length=200, blank=True)
    # Conta que guarda o link de saída: quem se inscreveu com sessão iniciada, ou
    # quem abriu o link de saída com sessão e o guardou na conta. Não prova que o
    # e-mail é dessa pessoa; só que ela teve o link. Apagar a conta apaga-a.
    leitor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="inscricoes_newsletter",
        verbose_name="conta",
    )

    class Meta:
        verbose_name = "inscrição"
        verbose_name_plural = "inscrições"
        ordering = ["-criada_em"]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        self.email = normalizar_email(self.email)
        super().save(*args, **kwargs)

    @classmethod
    def inscrever(cls, email: str, origem: str = "", leitor=None):
        """Grava a inscrição. Devolve (inscricao, criada).

        Um e-mail já inscrito não se duplica nem muda de conta: ligá-lo à conta
        de quem o repete daria a terceiros o link de saída de outra pessoa.
        """
        return cls.objects.get_or_create(
            email=normalizar_email(email),
            defaults={
                "consentimento_em": timezone.now(),
                "origem": origem[:200],
                "leitor": leitor,
            },
        )

    def e_do_leitor(self, user) -> bool:
        return bool(user.is_authenticated and self.leitor_id == user.pk)

    def sair(self) -> None:
        """Sair é apagar: a linha (e-mail, datas, origem, token) deixa de existir."""
        self.delete()
