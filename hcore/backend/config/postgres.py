"""PostgreSQL connection rules for schema hcore.

The live HTS portal owns every other schema in project hts-portal. This module
keeps Django on schema hcore for both the Supavisor session pooler and a local
Postgres. It does not create extensions and it does not grant privileges.
"""

from __future__ import annotations

import os
import re

from django.core.exceptions import ImproperlyConfigured

HCORE_SCHEMA = "hcore"
_SEARCH_PATH = re.compile(r"(?:^|\s)-c\s+search_path=\S+")


def load_schema_name() -> str:
    configured = os.environ.get("HCORE_DB_SCHEMA", HCORE_SCHEMA)
    if configured != HCORE_SCHEMA:
        raise ImproperlyConfigured(
            "HCORE_DB_SCHEMA must be hcore. Other schemas in this database belong to the HTS portal."
        )
    return HCORE_SCHEMA


def env_csv(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return list(default)
    values = []
    for part in raw.split(","):
        item = part.strip().rstrip("/")
        if item:
            values.append(item)
    return values


def configure_postgres(database: dict, *, sslmode: str | None = None) -> dict:
    """Apply pooler-safe options when the database is PostgreSQL. SQLite is unchanged."""

    engine = database.get("ENGINE") or ""
    if "postgresql" not in engine:
        return database
    load_schema_name()
    options = database.setdefault("OPTIONS", {})
    host = (database.get("HOST") or "").lower()
    chosen = sslmode if sslmode is not None else os.environ.get("DATABASE_SSLMODE")
    if not chosen:
        if "supabase.co" in host or host.endswith("pooler.supabase.com"):
            chosen = "require"
        else:
            chosen = "prefer"
    options["sslmode"] = chosen
    existing = options.get("options") or ""
    cleaned = _SEARCH_PATH.sub(" ", existing)
    cleaned = " ".join(cleaned.split())
    options["options"] = f"{cleaned} -c search_path={HCORE_SCHEMA}".strip()
    # Django 5.2 already defaults prepare_threshold to None. Keep it explicit:
    # Supavisor transaction mode (port 6543) rejects prepared statements, and
    # the approved session pooler (port 5432) still works with them disabled.
    options["prepare_threshold"] = None
    options.setdefault("connect_timeout", 10)
    try:
        age = int(os.environ.get("DATABASE_CONN_MAX_AGE", "0"))
    except ValueError as exc:
        raise ImproperlyConfigured("DATABASE_CONN_MAX_AGE must be a whole number of seconds.") from exc
    if age < 0:
        raise ImproperlyConfigured("DATABASE_CONN_MAX_AGE must be zero or greater.")
    database["CONN_MAX_AGE"] = age
    if age:
        database["CONN_HEALTH_CHECKS"] = True
    # Named server-side cursors do not survive Supavisor transaction mode.
    # Session mode does not need them for this API.
    database["DISABLE_SERVER_SIDE_CURSORS"] = True
    return database
