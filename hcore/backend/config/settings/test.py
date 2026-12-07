import os
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured

from config.postgres import configure_postgres

from .base import *  # noqa: F403

DEBUG = False
_pg = os.environ.get("HCORE_TEST_DATABASE_URL", "").strip()
if _pg:
    _host = (urlparse(_pg).hostname or "").lower()
    if _host not in {"localhost", "127.0.0.1", "::1"}:
        raise ImproperlyConfigured(
            "HCORE_TEST_DATABASE_URL must point at local Postgres. The test suite will not connect to Supabase."
        )
    DATABASES = {"default": configure_postgres(env.db_url_config(_pg), sslmode="disable")}  # noqa: F405
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "pytest.sqlite3",  # noqa: F405
        }
    }
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
AUTH_PROVIDER = "local"
STORAGE_PROVIDER = "local"
HCORE_DB_ROLE = ""
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "hcore-test",
    }
}
