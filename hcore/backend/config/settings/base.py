"""Shared settings. Secrets come from the environment, never from this file."""

from pathlib import Path

import environ

from config.postgres import configure_postgres, env_csv, load_schema_name

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(DEBUG=(bool, False))
env_file = BASE_DIR / ".env"
if env_file.exists():
    env.read_env(env_file)

SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-hcore-not-for-production")
DEBUG = False
ALLOWED_HOSTS = env_csv("ALLOWED_HOSTS", ["localhost", "127.0.0.1"])
HCORE_DB_SCHEMA = load_schema_name()

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "apps.core.apps.CoreConfig",
    "apps.h_manage.apps.HManageConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.TenantContextMiddleware",
    "apps.core.middleware.ApiRateLimitMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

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
            ],
        },
    }
]

DATABASES = {
    "default": configure_postgres(
        env.db(
            "DATABASE_URL",
            default="sqlite:///" + str(BASE_DIR / "db.sqlite3"),
        )
    )
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "ar"
TIME_ZONE = "Africa/Khartoum"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = env_csv(
    "CORS_ALLOWED_ORIGINS",
    ["http://localhost:3000", "http://127.0.0.1:3000"],
)
from corsheaders.defaults import default_headers

CORS_ALLOW_HEADERS = list(default_headers) + ["x-tenant-id", "idempotency-key"]

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.core.authentication.HcoreJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "EXCEPTION_HANDLER": "shared.errors.exception_handler",
    "UNAUTHENTICATED_USER": None,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "H-CORE API",
    "DESCRIPTION": "H-CORE Core Platform by HTS – Humanitarian Tech Solutions. Version /api/v1.",
    "VERSION": "1.0.0",
}

# local (laptop, default) or supabase (P-02, pending).
AUTH_PROVIDER = env("AUTH_PROVIDER", default="local")
SUPABASE_URL = env("SUPABASE_URL", default="")
SUPABASE_JWT_AUDIENCE = env("SUPABASE_JWT_AUDIENCE", default="authenticated")
SUPABASE_JWT_SECRET = env("SUPABASE_JWT_SECRET", default="")
STORAGE_PROVIDER = env("STORAGE_PROVIDER", default="local")
# S3-compatible Supabase Storage. Empty unless STORAGE_PROVIDER=supabase.
# The access key can read every bucket in the project; the app only uses this bucket.
SUPABASE_S3_ENDPOINT = env("SUPABASE_S3_ENDPOINT", default="")
SUPABASE_S3_REGION = env("SUPABASE_S3_REGION", default="")
SUPABASE_S3_ACCESS_KEY_ID = env("SUPABASE_S3_ACCESS_KEY_ID", default="")
SUPABASE_S3_SECRET_ACCESS_KEY = env("SUPABASE_S3_SECRET_ACCESS_KEY", default="")
SUPABASE_S3_BUCKET = env("SUPABASE_S3_BUCKET", default="hcore-files")
# Must stay empty on hts-portal. anon/authenticated have no access to schema hcore,
# and the Django tables are not the RLS schema in hcore/database/.
HCORE_DB_ROLE = env("HCORE_DB_ROLE", default="")

ACCESS_TOKEN_MINUTES = 60
REFRESH_TOKEN_DAYS = 7
LOGIN_MAX_FAILURES = 5
LOGIN_WINDOW_SECONDS = 900
API_RATE_LIMIT = 120

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "hcore",
    }
}
