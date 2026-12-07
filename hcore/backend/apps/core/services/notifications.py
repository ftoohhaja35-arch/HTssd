from __future__ import annotations

from django.utils import timezone

from apps.core.checks import NOTIFICATION_TYPES
from apps.core.models import Notification
from shared.errors import HcoreError


def notify(*, tenant, recipient_id, type, title, body="", entity_table="", entity_id=None):
    if type not in NOTIFICATION_TYPES:
        raise HcoreError("VALIDATION", "validation", 400, field="type")
    title = (title or "").strip()
    if not title or len(title) > 200:
        raise HcoreError("VALIDATION", "validation", 400, field="title")
    return Notification.objects.unscoped().create(
        tenant=tenant,
        recipient_id=recipient_id,
        type=type,
        title=title,
        body=(body or "")[:2000],
        entity_table=entity_table or "",
        entity_id=entity_id,
        channel="in_app",
    )


def mark_read(notification):
    """Recipients may change read_at and nothing else."""
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return notification
