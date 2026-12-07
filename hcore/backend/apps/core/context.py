"""Request-scoped tenant id.

Operational querysets refuse to return rows unless this is set. That is the
application half of tenant isolation. The database half (FORCE RLS) lives in
the SQL migrations and is switched on only after P-03 is approved.
"""

from __future__ import annotations

from contextvars import ContextVar

_tenant_id: ContextVar[str | None] = ContextVar("hcore_tenant_id", default=None)


def set_current_tenant_id(tenant_id) -> None:
    _tenant_id.set(str(tenant_id) if tenant_id else None)


def get_current_tenant_id() -> str | None:
    return _tenant_id.get()
