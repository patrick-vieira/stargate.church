from .base import *  # noqa: F403

SECRET_KEY = "chave-fictícia-de-teste"
DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]

# Os testes correm sempre em SQLite, em memória.
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

# Cache em memória, de propósito: testes rápidos e isolados, sem a tabela do
# DatabaseCache. Os testes do cache partilhado trocam-no com override_settings.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "stargate-testes",
    }
}

TEST_RUNNER = "config.test_runner.RaizDiscoverRunner"

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
