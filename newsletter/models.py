"""Inscrições na newsletter. Só guardamos: ainda não há envio de e-mail."""

import uuid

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
    ativa = models.BooleanField("ativa", default=True)
    origem = models.CharField("origem", max_length=200, blank=True)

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
    def inscrever(cls, email: str, origem: str = ""):
        """Grava (ou reativa) a inscrição. Devolve (inscricao, criada).

        Um e-mail já inscrito não se duplica; se tinha saído, volta a ficar
        ativo com o novo consentimento.
        """
        agora = timezone.now()
        inscricao, criada = cls.objects.get_or_create(
            email=normalizar_email(email),
            defaults={"consentimento_em": agora, "origem": origem[:200]},
        )
        if not criada and not inscricao.ativa:
            inscricao.ativa = True
            inscricao.consentimento_em = agora
            inscricao.save(update_fields=["ativa", "consentimento_em"])
        return inscricao, criada

    def sair(self) -> None:
        if self.ativa:
            self.ativa = False
            self.save(update_fields=["ativa"])
