"""Database session hook for P-03 (pending founder approval).

When HCORE_DB_ROLE=authenticated AND the connection is PostgreSQL AND the
caller is inside a transaction, the request can run as the `authenticated`
role with the JWT subject in `request.jwt.claims`, so FORCE RLS stays a
second line of defense. The laptop default does not do this: SQLite has no
RLS, and applying SET LOCAL outside a transaction would not stick.
"""

from __future__ import annotations

import json

from django.conf import settings
from django.db import connection


def rls_role_enabled() -> bool:
    return (
        getattr(settings, "HCORE_DB_ROLE", "") == "authenticated"
        and connection.vendor == "postgresql"
    )


def apply_rls_context(user_id) -> dict:
    if getattr(settings, "HCORE_DB_ROLE", "") != "authenticated":
        return {"applied": False, "reason": "disabled"}
    if connection.vendor != "postgresql":
        return {"applied": False, "reason": "not_postgresql"}
    if not connection.in_atomic_block:
        return {"applied": False, "reason": "needs_transaction"}
    claims = json.dumps({"sub": str(user_id), "role": "authenticated"})
    with connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE authenticated")
        cursor.execute("SELECT set_config('request.jwt.claims', %s, true)", [claims])
    return {"applied": True, "reason": "ok"}
