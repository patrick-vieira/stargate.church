from .base import *  # noqa: F403
from .base import env

# Em produção a chave e os hosts são obrigatórios (sem valor por defeito).
SECRET_KEY = env("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
DEBUG = False

# Estáticos: o collectstatic (Dockerfile.prod) gera .gz e, com o Brotli
# instalado, .br ao lado de cada ficheiro; o WhiteNoise serve a variante
# comprimida conforme o Accept-Encoding. Com manifest: o {% static %} dá nomes
# com hash e o WhiteNoise serve-os com cache de um ano (immutable); os url()
# dos CSS são reescritos no collectstatic. Os módulos JS importados por
# caminho relativo passam pelo importmap de {% mapa_modulos %} (core_estaticos).
# Ficheiros de utilizador ficam no default.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
# Um caminho que não esteja no manifest (ex.: a capa de série escrita no admin)
# dá a URL sem hash (404 no pior caso) em vez de um 500 na página. O
# collectstatic continua estrito com os url() dos CSS.
WHITENOISE_MANIFEST_STRICT = False

# Seguro por defeito; o staging desliga estes três por variável (ver staging.py).
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = env.bool("DJANGO_SESSION_COOKIE_SECURE", default=True)
CSRF_COOKIE_SECURE = env.bool("DJANGO_CSRF_COOKIE_SECURE", default=True)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# HSTS: um dia por defeito até decisão do Patrick; subdomínios e preload só
# por opção explícita (o preload é difícil de desfazer).
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=86400)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool(
    "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False
)
SECURE_HSTS_PRELOAD = env.bool("DJANGO_SECURE_HSTS_PRELOAD", default=False)
