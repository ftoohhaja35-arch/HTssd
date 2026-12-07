"""Keep every Django table inside schema hcore.

hcore_app is not a superuser and cannot create schemas. CREATE SCHEMA is
attempted only as a safety net and a permission error is ignored when schema
hcore is already there. Nothing in this module writes to public.
"""

from __future__ import annotations

import os

from django.apps import apps
from django.core.checks import Error, Tags, register
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import CommandError
from django.db import connections

from config.postgres import HCORE_SCHEMA

DJANGO_TABLES = (
    "django_migrations",
    "django_content_type",
    "django_session",
    "django_admin_log",
    "auth_group",
    "auth_group_permissions",
    "auth_permission",
    "auth_user",
    "auth_user_groups",
    "auth_user_user_permissions",
)


def expected_tables() -> set[str]:
    names = set(DJANGO_TABLES)
    for model in apps.get_models(include_auto_created=True):
        table = model._meta.db_table
        if model._meta.managed and table and "." not in table:
            names.add(table)
    return names


def _privilege_denied(exc: BaseException) -> bool:
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        code = getattr(current, "pgcode", None) or getattr(current, "sqlstate", None)
        if code == "42501":
            return True
        text = str(current).lower()
        if "permission denied" in text or "must be owner of" in text:
            return True
        current = current.__cause__ or current.__context__
    return False


def _schema_exists(connection) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM information_schema.schemata WHERE schema_name = %s",
            [HCORE_SCHEMA],
        )
        return cursor.fetchone() is not None


def ensure_hcore_schema(using: str = "default") -> str:
    connection = connections[using]
    if connection.vendor != "postgresql":
        return "skipped"
    try:
        with connection.cursor() as cursor:
            cursor.execute("CREATE SCHEMA IF NOT EXISTS hcore")
    except Exception as exc:
        if getattr(connection, "needs_rollback", False):
            connection.rollback()
        if not _privilege_denied(exc):
            raise
        if not _schema_exists(connection):
            raise CommandError(
                "Schema hcore does not exist, and this login cannot create schemas. "
                "On project hts-portal the postgres owner already created schema hcore. "
                "Do not grant hcore_app CREATEDB, CREATEROLE, or CREATE on schema public."
            ) from exc
        return "exists-no-create-privilege"
    if not _schema_exists(connection):
        raise CommandError("Schema hcore is still missing after CREATE SCHEMA IF NOT EXISTS hcore.")
    return "ok"


def refuse_unmanaged_hcore_tables(using: str = "default") -> None:
    """Stop if schema hcore holds tables Django did not create.

    The SQL in hcore/database/ uses the same schema and some of the same names.
    Applying it and then running Django migrate would collide with the portal's hcore schema.
    """

    connection = connections[using]
    if connection.vendor != "postgresql" or not _schema_exists(connection):
        return
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'hcore' AND table_type = 'BASE TABLE'
            """
        )
        names = {row[0] for row in cursor.fetchall()}
    if names and "django_migrations" not in names:
        raise CommandError(
            "Schema hcore already contains tables but not django_migrations. "
            "Django migrate will not change them. Do not apply hcore/database/*.sql "
            "on project hts-portal, and do not run Django migrate on top of those tables."
        )


def on_connection_created(sender, connection, **kwargs):
    if connection.vendor != "postgresql":
        return
    enforce = os.environ.get("APP_ENV") == "production" or os.environ.get("HCORE_ENFORCE_NO_PUBLIC_CREATE") == "1"
    with connection.cursor() as cursor:
        cursor.execute("SET search_path TO hcore")
        cursor.execute("SELECT current_schema()")
        current = cursor.fetchone()[0]
        if current != HCORE_SCHEMA:
            # NULL means the schema is not created yet. ensure_hcore_schema handles that.
            if current in (None, ""):
                return
            raise ImproperlyConfigured(
                f"Refusing PostgreSQL connection because current_schema is {current!r}, not hcore."
            )
        if not enforce:
            return
        cursor.execute("SHOW search_path")
        shown = cursor.fetchone()[0]
        parts = [part.strip().strip('"') for part in shown.split(",") if part.strip()]
        if parts != [HCORE_SCHEMA]:
            raise ImproperlyConfigured(
                f"Refusing PostgreSQL connection because search_path is {shown!r}. It must be exactly hcore."
            )
        cursor.execute("SELECT has_schema_privilege(current_user, 'public', 'CREATE')")
        if cursor.fetchone()[0]:
            raise ImproperlyConfigured(
                "Refusing PostgreSQL connection because this login can CREATE in schema public. "
                "Use role hcore_app, which has CREATE only on schema hcore."
            )


def assert_hcore_layout(*, public_allow: set[str] | None = None) -> dict:
    """Fail if Django's tables are anywhere except schema hcore.

    public_allow is None on the live portal: public already holds the HTS portal
    and must not be required to be empty. Pass a set from the local Postgres
    check to reject every public table that is not on that list.
    """

    connection = connections["default"]
    if connection.vendor != "postgresql":
        raise CommandError("check_hcore_schema requires PostgreSQL.")
    expected = expected_tables()
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user, current_schema()")
        db_user, current = cursor.fetchone()
        names = list(expected)
        placeholders = ", ".join(["%s"] * len(names))
        cursor.execute(
            f"""
            SELECT table_schema, table_name
            FROM information_schema.tables
            WHERE table_type = 'BASE TABLE' AND table_name IN ({placeholders})
            """,
            names,
        )
        placed = cursor.fetchall()
        cursor.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            ORDER BY table_name
            """
        )
        public_tables = [row[0] for row in cursor.fetchall()]
    by_name: dict[str, set[str]] = {}
    for schema, name in placed:
        by_name.setdefault(name, set()).add(schema)
    missing = sorted(name for name in expected if HCORE_SCHEMA not in by_name.get(name, set()))
    leaked = sorted(
        f"{schema}.{name}"
        for name, schemas in by_name.items()
        for schema in schemas
        if schema != HCORE_SCHEMA
    )
    problems = []
    if current != HCORE_SCHEMA:
        problems.append(f"current_schema is {current!r}")
    if missing:
        problems.append("missing from hcore: " + ", ".join(missing))
    if leaked:
        problems.append("found outside hcore: " + ", ".join(leaked))
    if public_allow is not None:
        extra = sorted(set(public_tables) - set(public_allow))
        if extra:
            problems.append("unexpected public tables: " + ", ".join(extra))
    if problems:
        raise CommandError("H-CORE schema check failed. " + "; ".join(problems))
    return {
        "user": db_user,
        "schema": current,
        "tables": len(expected),
        "public_tables": public_tables,
    }


@register(Tags.security)
def check_storage_config(app_configs, **kwargs):
    from django.conf import settings

    if getattr(settings, "STORAGE_PROVIDER", "local") != "supabase":
        return []
    required = {
        "SUPABASE_S3_ENDPOINT": getattr(settings, "SUPABASE_S3_ENDPOINT", ""),
        "SUPABASE_S3_REGION": getattr(settings, "SUPABASE_S3_REGION", ""),
        "SUPABASE_S3_ACCESS_KEY_ID": getattr(settings, "SUPABASE_S3_ACCESS_KEY_ID", ""),
        "SUPABASE_S3_SECRET_ACCESS_KEY": getattr(settings, "SUPABASE_S3_SECRET_ACCESS_KEY", ""),
        "SUPABASE_S3_BUCKET": getattr(settings, "SUPABASE_S3_BUCKET", ""),
    }
    missing = [name for name, value in required.items() if not value]
    if not missing:
        return []
    return [
        Error(
            "STORAGE_PROVIDER=supabase requires " + ", ".join(missing) + ".",
            id="hcore.E001",
            hint="Create a private Storage bucket and an S3 access key in the Supabase dashboard. Do not put the secret in git.",
        )
    ]
