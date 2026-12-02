"""Configuração comum a todos os ambientes. Segredos só por variável de ambiente."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY", default="inseguro-so-para-desenvolvimento")
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "core",
    "noticias",
    "leitores",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "core.estilos.PreferenciaEstiloMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "noticias.context_processors.portal",
                "core.estilos.envelope",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}

_PWD = "django.contrib.auth.password_validation"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"{_PWD}.UserAttributeSimilarityValidator"},
    {"NAME": f"{_PWD}.MinimumLengthValidator"},
    {"NAME": f"{_PWD}.CommonPasswordValidator"},
    {"NAME": f"{_PWD}.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = Path(env("STATIC_ROOT", default=str(BASE_DIR / "staticfiles")))
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").is_dir() else []

# Mídia (vídeos e narrações): fora do src e fora do git; servida só em DEBUG.
MEDIA_URL = "midia/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", default=str(BASE_DIR.parent / "stargate-media")))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "leitores:entrar"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "core:home"

# Tecto diário por utilizador (F3: conversa e comentários).
STARGATE_TECTO_CONVERSA = env.int("STARGATE_TECTO_CONVERSA", default=20)
STARGATE_TECTO_COMENTARIO = env.int("STARGATE_TECTO_COMENTARIO", default=10)
STARGATE_TECTO_VOTO = env.int("STARGATE_TECTO_VOTO", default=30)

# Limite de tentativas no cadastro e na entrada do leitor (ver leitores/limite.py).
# Contadores no cache do Django; sem CACHES definido é o LocMem, de cada processo:
# com vários workers do gunicorn o limite é por worker.
LEITORES_LIMITE_ENTRADA_IP = env.int("LEITORES_LIMITE_ENTRADA_IP", default=5)
LEITORES_LIMITE_ENTRADA_IP_JANELA = env.int(
    "LEITORES_LIMITE_ENTRADA_IP_JANELA", default=10 * 60
)
LEITORES_LIMITE_ENTRADA_CONTA = env.int("LEITORES_LIMITE_ENTRADA_CONTA", default=5)
LEITORES_LIMITE_ENTRADA_CONTA_JANELA = env.int(
    "LEITORES_LIMITE_ENTRADA_CONTA_JANELA", default=15 * 60
)
LEITORES_LIMITE_CADASTRO_IP = env.int("LEITORES_LIMITE_CADASTRO_IP", default=3)
LEITORES_LIMITE_CADASTRO_IP_JANELA = env.int(
    "LEITORES_LIMITE_CADASTRO_IP_JANELA", default=60 * 60
)
# Regra larga: todos os POST do cadastro por IP, válidos ou não (enumeração).
LEITORES_LIMITE_CADASTRO_TENTATIVAS_IP = env.int(
    "LEITORES_LIMITE_CADASTRO_TENTATIVAS_IP", default=20
)
LEITORES_LIMITE_CADASTRO_TENTATIVAS_JANELA = env.int(
    "LEITORES_LIMITE_CADASTRO_TENTATIVAS_JANELA", default=60 * 60
)
# Quantos proxies nossos estão à frente do Django. 0 (defeito): o X-Forwarded-For
# é ignorado e conta só o REMOTE_ADDR. Com N > 0 usa-se o N-ésimo endereço do
# X-Forwarded-For a contar da direita. Só subir se o proxy reescrever o cabeçalho.
LEITORES_LIMITE_PROXIES_CONFIAVEIS = env.int(
    "LEITORES_LIMITE_PROXIES_CONFIAVEIS", default=0
)

# EasyON (agentes alugados): ver noticias/easyon.py.
# A chave vem de um ficheiro em modo 600.
EASYON_API_URL = env("EASYON_API_URL", default="")
EASYON_API_KEY_FILE = env("EASYON_API_KEY_FILE", default="")
