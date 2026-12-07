"""File metadata plus a storage adapter.

Local disk is the laptop default. Render's free disk is ephemeral, so production
uploads should use STORAGE_PROVIDER=supabase (S3-compatible Supabase Storage).
Every object key starts with ``<tenant_id>/``.
"""

from __future__ import annotations

import hashlib
import io
import logging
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

logger = logging.getLogger("hcore.storage")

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


def validate_storage_key(relative: str) -> str:
    if not isinstance(relative, str) or not relative or relative.startswith(("/", "\\")) or "\\" in relative:
        raise HcoreError("VALIDATION", "validation", 400, field="storage_path")
    parts = Path(relative).parts
    if not parts or any(part in {"", ".", ".."} or "/" in part or "\\" in part for part in parts):
        raise HcoreError("VALIDATION", "validation", 400, field="storage_path")
    return relative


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
        relative = validate_storage_key(relative)
        root = Path(settings.MEDIA_ROOT).resolve()
        target = (root / relative).resolve()
        if root != target and root not in target.parents:
            raise HcoreError("VALIDATION", "validation", 400, field="storage_path")
        return target


class SupabaseStorage:
    """S3-compatible Supabase Storage. Credentials stay on the server.

    A Supabase S3 access key can reach every bucket in the project. This class
    only reads and writes the configured bucket, and only keys that pass
    validate_storage_key. It does not create buckets and it does not list other buckets.
    """

    def __init__(self):
        missing = [
            name
            for name, value in (
                ("SUPABASE_S3_ENDPOINT", settings.SUPABASE_S3_ENDPOINT),
                ("SUPABASE_S3_REGION", settings.SUPABASE_S3_REGION),
                ("SUPABASE_S3_ACCESS_KEY_ID", settings.SUPABASE_S3_ACCESS_KEY_ID),
                ("SUPABASE_S3_SECRET_ACCESS_KEY", settings.SUPABASE_S3_SECRET_ACCESS_KEY),
                ("SUPABASE_S3_BUCKET", settings.SUPABASE_S3_BUCKET),
            )
            if not value
        ]
        if missing:
            raise HcoreError("VALIDATION", "validation", 400, field="storage")
        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            logger.error("boto3 is not installed; Supabase Storage is unavailable")
            raise HcoreError("VALIDATION", "validation", 400, field="storage") from exc
        self.bucket = settings.SUPABASE_S3_BUCKET
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.SUPABASE_S3_ENDPOINT,
            region_name=settings.SUPABASE_S3_REGION,
            aws_access_key_id=settings.SUPABASE_S3_ACCESS_KEY_ID,
            aws_secret_access_key=settings.SUPABASE_S3_SECRET_ACCESS_KEY,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def save(self, relative: str, content: bytes) -> None:
        key = validate_storage_key(relative)
        try:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=content)
        except Exception as exc:
            logger.exception("Supabase Storage save failed")
            raise HcoreError("VALIDATION", "validation", 400, field="storage") from exc

    def open(self, relative: str):
        key = validate_storage_key(relative)
        try:
            obj = self.client.get_object(Bucket=self.bucket, Key=key)
            return io.BytesIO(obj["Body"].read())
        except Exception as exc:
            logger.exception("Supabase Storage read failed")
            raise HcoreError("VALIDATION", "validation", 400, field="storage") from exc

    def delete(self, relative: str) -> None:
        key = validate_storage_key(relative)
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            logger.exception("Supabase Storage delete failed")
            raise HcoreError("VALIDATION", "validation", 400, field="storage") from exc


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
    storage = get_storage()
    storage.save(relative, content)
    bucket = settings.SUPABASE_S3_BUCKET if getattr(settings, "STORAGE_PROVIDER", "local") == "supabase" else "hcore-files"
    stored = StoredFile.objects.unscoped().create(
        id=file_id,
        tenant=tenant,
        bucket=bucket,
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
