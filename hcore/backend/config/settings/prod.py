import os

from django.core.exceptions import ImproperlyConfigured

from config.postgres import env_csv

from .base import *  # noqa: F403

DEBUG = False
_placeholders = {"", "change-me", "dev-only-hcore-not-for-production", "change-me-to-a-long-random-string"}
if SECRET_KEY in _placeholders or len(SECRET_KEY) < 32:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a long random value in production.")
if "postgresql" not in DATABASES["default"]["ENGINE"]:  # noqa: F405
    raise ImproperlyConfigured("Production requires a PostgreSQL DATABASE_URL.")

# The session pooler and the direct host both require TLS. Do not honor a disable override.
DATABASES["default"].setdefault("OPTIONS", {})["sslmode"] = "require"  # noqa: F405

_render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
if _render_host and _render_host not in ALLOWED_HOSTS:  # noqa: F405
    ALLOWED_HOSTS.append(_render_host)  # noqa: F405

_csrf = env_csv("CSRF_TRUSTED_ORIGINS", [])
if _render_host:
    _render_origin = f"https://{_render_host}"
    if _render_origin not in _csrf:
        _csrf.append(_render_origin)
for _origin in CORS_ALLOWED_ORIGINS:  # noqa: F405
    if _origin.startswith("https://") and _origin not in _csrf:
        _csrf.append(_origin)
CSRF_TRUSTED_ORIGINS = _csrf

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
# Render's health checker may call the container over HTTP. The probe returns no data.
SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

MIDDLEWARE = [  # noqa: F405
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],  # noqa: F405
]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"hcore": {"handlers": ["console"], "level": "INFO"}},
}
