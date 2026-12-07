"""File metadata plus a storage adapter.

Local disk is the laptop default. Supabase Storage is selected with
STORAGE_PROVIDER=supabase and is refused until that project exists (P-01).
Every object key starts with ``<tenant_id>/``.
"""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Sum

from apps.core.checks import FILE_CATEGORIES, FILE_MIMES, MAX_FILE_BYTES
from apps.core.models import StoredFile
from apps.core.services.audit import record
from apps.core.services.tenants import current_subscription
from shared.errors import HcoreError

MIME_EXT = {
    "application/pdf": "pdf",
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "text/csv": "csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
}


def _signature_ok(mime: str, content: bytes) -> bool:
    if mime == "application/pdf":
        return content.startswith(b"%PDF")
    if mime == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if mime == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if mime == "image/webp":
        return content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    if mime == "text/csv":
        return b"\x00" not in content[:200]
    if mime in (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ):
        return content.startswith(b"PK\x03\x04")
    return False


class LocalStorage:
    def save(self, relative: str, content: bytes) -> None:
        path = self.path_for(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def open(self, relative: str):
        return self.path_for(relative).open("rb")

    def delete(self, relative: str) -> None:
        path = self.path_for(relative)
        if path.exists():
            path.unlink()

    def path_for(self, relative: str) -> Path:
        root = Path(settings.MEDIA_ROOT).resolve()
        target = (root / relative).resolve()
        if root != target and root not in target.parents:
            raise HcoreError("VALIDATION", "validation", 400, field="storage_path")
        return target


class SupabaseStorage:
    def save(self, relative: str, content: bytes) -> None:
        raise HcoreError("VALIDATION", "validation", 400, field="storage")

    def open(self, relative: str):
        raise HcoreError("VALIDATION", "validation", 400, field="storage")

    def delete(self, relative: str) -> None:
        raise HcoreError("VALIDATION", "validation", 400, field="storage")


def get_storage():
    if getattr(settings, "STORAGE_PROVIDER", "local") == "supabase":
        return SupabaseStorage()
    return LocalStorage()


def _safe_name(original: str) -> str:
    name = Path(original or "file").name.replace("\x00", "")
    name = name.strip() or "file"
    return name[:255]


@transaction.atomic
def store_upload(*, tenant, actor_id, upload, category: str = "general") -> StoredFile:
    if category not in FILE_CATEGORIES:
        raise HcoreError("VALIDATION", "validation", 400, field="category")
    mime = getattr(upload, "content_type", "") or ""
    if mime not in FILE_MIMES:
        raise HcoreError("VALIDATION", "file_type", 400, field="file")
    if category == "logo" and not mime.startswith("image/"):
        raise HcoreError("VALIDATION", "file_type", 400, field="file")
    content = upload.read()
    size = len(content)
    if size <= 0 or size > MAX_FILE_BYTES:
        raise HcoreError("VALIDATION", "file_size", 400, field="file")
    if not _signature_ok(mime, content):
        raise HcoreError("VALIDATION", "file_signature", 400, field="file")
    subscription = current_subscription(tenant.id)
    quota_mb = subscription.plan.storage_quota_mb if subscription else None
    if quota_mb is not None:
        used = StoredFile.objects.unscoped().filter(tenant=tenant).aggregate(total=Sum("size_bytes"))["total"] or 0
        if used + size > quota_mb * 1024 * 1024:
            raise HcoreError("PLAN_LIMIT", "quota", 409, field="file")
    file_id = uuid.uuid4()
    relative = f"{tenant.id}/{category}/{file_id}.{MIME_EXT[mime]}"
    digest = hashlib.sha256(content).hexdigest()
    get_storage().save(relative, content)
    stored = StoredFile.objects.unscoped().create(
        id=file_id,
        tenant=tenant,
        bucket="hcore-files",
        storage_path=relative,
        original_name=_safe_name(getattr(upload, "name", "file")),
        mime_type=mime,
        size_bytes=size,
        sha256=digest,
        category=category,
        uploaded_by_id=actor_id,
    )
    if category == "logo":
        tenant.logo_path = relative
        tenant.save(update_fields=["logo_path", "updated_at"])
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="INSERT",
        table_name="files",
        record_id=stored.id,
        new={"path": relative, "mime": mime, "size": size, "category": category, "sha256": digest},
    )
    return stored


@transaction.atomic
def delete_file(*, tenant, actor_id, file_id) -> None:
    stored = StoredFile.objects.unscoped().filter(tenant=tenant, id=file_id).first()
    if stored is None:
        raise HcoreError("NOT_FOUND", "not_found", 404)
    get_storage().delete(stored.storage_path)
    if tenant.logo_path == stored.storage_path:
        tenant.logo_path = None
        tenant.save(update_fields=["logo_path", "updated_at"])
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="DELETE",
        table_name="files",
        record_id=stored.id,
        old={"path": stored.storage_path, "name": stored.original_name},
    )
    stored.delete()
