"""Append-only audit records. Updates and deletes are rejected by the model."""

from __future__ import annotations

import uuid

from apps.core.models import AuditLog


def _clean(value):
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def record(*, tenant_id, actor_user_id, action, table_name, record_id="", old=None, new=None):
    old_data = _clean(old) if old is not None else None
    new_data = _clean(new) if new is not None else None
    changed = None
    if old_data is not None or new_data is not None:
        keys = set(old_data or {}) | set(new_data or {})
        changed = sorted(key for key in keys if (old_data or {}).get(key) != (new_data or {}).get(key))
        if action == "UPDATE" and not changed:
            return None
    return AuditLog.objects.create(
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action=action,
        table_name=table_name,
        record_id="" if record_id is None else str(record_id),
        changed_fields=changed,
        old_data=old_data,
        new_data=new_data,
    )
