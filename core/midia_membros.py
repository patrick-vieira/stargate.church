"""Armazenamento dos imersivos: mantém URLs legadas e isola novos arquivos."""

from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.urls import reverse
from django.utils.deconstruct import deconstructible

PREFIXO = "membros/"
TIPOS = {
    ".mp4": "video/mp4",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".vtt": "text/vtt",
}


def nome_privado(instancia, nome):
    return f"{PREFIXO}{uuid4().hex}{Path(nome).suffix.lower()}"


@deconstructible
class ArmazenamentoImersivo(FileSystemStorage):
    def _privado(self):
        publica = Path(settings.MEDIA_ROOT).resolve()
        return FileSystemStorage(
            location=publica.with_name(f"{publica.name}-membros"),
            file_permissions_mode=0o600,
            directory_permissions_mode=0o700,
        )

    def path(self, name):
        if name.startswith(PREFIXO):
            return self._privado().path(name.removeprefix(PREFIXO))
        return super().path(name)

    def _save(self, name, content):
        if name.startswith(PREFIXO):
            return PREFIXO + self._privado().save(name.removeprefix(PREFIXO), content)
        return super()._save(name, content)

    def url(self, name):
        if name.startswith(PREFIXO):
            return reverse("core:midia_membros", args=[name.removeprefix(PREFIXO)])
        return super().url(name)


armazenamento = ArmazenamentoImersivo()
