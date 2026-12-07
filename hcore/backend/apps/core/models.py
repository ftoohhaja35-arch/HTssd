"""Core Platform models.

These tables are the laptop application schema (Django-managed, SQLite or
PostgreSQL). The approved Supabase schema — composite foreign keys, FORCE RLS,
append-only audit triggers — is the SQL in ``hcore/database/`` and remains the
source of truth when P-01/P-03 are executed. Field names and rules follow that
design. H-Manage tables are intentionally not modeled here.
"""

from __future__ import annotations

import uuid

from django.contrib.auth.hashers import check_password, is_password_usable, make_password
from django.db import models

from apps.core.context import get_current_tenant_id


class TenantQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if "tenant_id" in kwargs or "tenant" in kwargs:
            raise PermissionError("tenant_id is immutable")
        return super().update(**kwargs)


class TenantManager(models.Manager):
    """Fail closed: no current tenant means no rows."""

    def get_queryset(self):
        queryset = TenantQuerySet(self.model, using=self._db)
        tenant_id = get_current_tenant_id()
        if not tenant_id:
            return queryset.none()
        return queryset.filter(tenant_id=tenant_id)

    def unscoped(self):
        return TenantQuerySet(self.model, using=self._db)


class AppendOnlyQuerySet(TenantQuerySet):
    def update(self, **kwargs):
        raise PermissionError("audit_logs are append-only")

    def delete(self):
        raise PermissionError("audit_logs are append-only")


class AppendOnlyManager(TenantManager):
    def get_queryset(self):
        queryset = AppendOnlyQuerySet(self.model, using=self._db)
        tenant_id = get_current_tenant_id()
        if not tenant_id:
            return queryset.none()
        return queryset.filter(tenant_id=tenant_id)

    def unscoped(self):
        return AppendOnlyQuerySet(self.model, using=self._db)


class UserAccount(models.Model):
    """Local stand-in for auth.users. Supabase Auth (P-02) would replace sign-in
    but keep this UUID as the subject identifier."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "user_accounts"

    def set_password(self, raw: str) -> None:
        self.password = make_password(raw)

    def set_unusable_password(self) -> None:
        self.password = make_password(None)

    def has_usable_password(self) -> bool:
        return is_password_usable(self.password)

    def check_password(self, raw: str) -> bool:
        if not self.has_usable_password():
            return False
        return check_password(raw, self.password)

    def __str__(self) -> str:
        return self.email


class Module(models.Model):
    code = models.CharField(primary_key=True, max_length=32)
    name = models.CharField(max_length=120)
    name_ar = models.CharField(max_length=120)
    status = models.CharField(max_length=16, default="planned")
    sort_order = models.SmallIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "modules"
        ordering = ["sort_order", "code"]

    def __str__(self) -> str:
        return self.code


class Permission(models.Model):
    code = models.CharField(primary_key=True, max_length=64)
    module = models.ForeignKey(Module, on_delete=models.PROTECT, db_column="module_code", related_name="permissions")
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "permissions"

    def __str__(self) -> str:
        return self.code


class Plan(models.Model):
    code = models.CharField(primary_key=True, max_length=32)
    name = models.CharField(max_length=120)
    max_projects = models.IntegerField(null=True, blank=True)
    storage_quota_mb = models.IntegerField(null=True, blank=True)
    duration_days = models.IntegerField(null=True, blank=True)
    indicative_price_usd_month = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_public = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "plans"

    def __str__(self) -> str:
        return self.code


class Profile(models.Model):
    user = models.OneToOneField(UserAccount, on_delete=models.CASCADE, primary_key=True, related_name="profile")
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True, default="")
    locale = models.CharField(max_length=2, default="ar")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "profiles"

    def __str__(self) -> str:
        return self.full_name


class PlatformAdmin(models.Model):
    user = models.OneToOneField(
        UserAccount, on_delete=models.CASCADE, primary_key=True, related_name="platform_admin"
    )
    note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "platform_admins"

    def __str__(self) -> str:
        return self.user.email


class Tenant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200, null=True, blank=True)
    org_type = models.CharField(max_length=20, default="local_ngo")
    country_code = models.CharField(max_length=2, default="SD")
    status = models.CharField(max_length=16, default="pilot")
    default_locale = models.CharField(max_length=2, default="ar")
    timezone = models.CharField(max_length=64, default="Africa/Khartoum")
    base_currency = models.CharField(max_length=3, default="USD")
    logo_path = models.CharField(max_length=300, null=True, blank=True)
    brand_accent_color = models.CharField(max_length=7, null=True, blank=True)
    created_by = models.ForeignKey(
        UserAccount, null=True, blank=True, on_delete=models.SET_NULL, related_name="tenants_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tenants"

    def __str__(self) -> str:
        return self.slug


class TenantModule(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="modules")
    module = models.ForeignKey(Module, on_delete=models.PROTECT, db_column="module_code")
    enabled = models.BooleanField(default=True)
    enabled_at = models.DateTimeField(auto_now_add=True)

    objects = TenantManager()

    class Meta:
        db_table = "tenant_modules"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "module"], name="tenant_modules_pk"),
        ]


class Subscription(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, db_column="plan_code")
    status = models.CharField(max_length=16, default="trialing")
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    billing_cycle = models.CharField(max_length=16, default="monthly")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TenantManager()

    class Meta:
        db_table = "subscriptions"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant"],
                condition=models.Q(status__in=["trialing", "active", "past_due"]),
                name="subscriptions_one_current_per_tenant",
            ),
        ]


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="roles")
    code = models.CharField(max_length=42)
    name = models.CharField(max_length=80)
    name_ar = models.CharField(max_length=80)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TenantManager()

    class Meta:
        db_table = "roles"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "code"], name="roles_tenant_code_key"),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            previous = Role.objects.unscoped().filter(pk=self.pk).first()
            if previous and previous.is_system and (previous.code != self.code or previous.is_system != self.is_system):
                raise PermissionError("system role cannot be renamed")
            if previous and previous.tenant_id != self.tenant_id:
                raise PermissionError("tenant_id is immutable")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.is_system:
            raise PermissionError("system role cannot be deleted")
        return super().delete(*args, **kwargs)


class RolePermission(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="grants")
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, db_column="permission_code")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = TenantManager()

    class Meta:
        db_table = "role_permissions"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "role", "permission"], name="role_permissions_pk"
            ),
        ]


class TenantMember(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(UserAccount, on_delete=models.CASCADE, related_name="memberships")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="members")
    status = models.CharField(max_length=16, default="active")
    job_title = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TenantManager()

    class Meta:
        db_table = "tenant_members"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "user"], name="tenant_members_tenant_user_key"),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            previous = TenantMember.objects.unscoped().filter(pk=self.pk).values_list("tenant_id", flat=True).first()
            if previous and str(previous) != str(self.tenant_id):
                raise PermissionError("tenant_id is immutable")
        super().save(*args, **kwargs)


class Invitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="invitations")
    email = models.EmailField()
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="invitations")
    token_hash = models.CharField(max_length=64, unique=True)
    invited_by = models.ForeignKey(
        UserAccount, null=True, blank=True, on_delete=models.SET_NULL, related_name="invitations_sent"
    )
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = TenantManager()

    class Meta:
        db_table = "invitations"

    @property
    def is_open(self) -> bool:
        return self.accepted_at is None and self.revoked_at is None


class StoredFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="files")
    project_id = models.UUIDField(null=True, blank=True)
    bucket = models.CharField(max_length=32, default="hcore-files")
    storage_path = models.CharField(max_length=500)
    original_name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=120)
    size_bytes = models.BigIntegerField()
    sha256 = models.CharField(max_length=64, blank=True, default="")
    category = models.CharField(max_length=16, default="general")
    uploaded_by = models.ForeignKey(
        UserAccount, null=True, blank=True, on_delete=models.SET_NULL, related_name="files_uploaded"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = TenantManager()

    class Meta:
        db_table = "files"
        constraints = [
            models.UniqueConstraint(fields=["bucket", "storage_path"], name="files_bucket_path_key"),
        ]

    def save(self, *args, **kwargs):
        if self.storage_path and not str(self.storage_path).startswith(f"{self.tenant_id}/"):
            raise PermissionError("file path must start with the tenant id")
        if self.pk:
            previous = StoredFile.objects.unscoped().filter(pk=self.pk).values_list("tenant_id", flat=True).first()
            if previous and str(previous) != str(self.tenant_id):
                raise PermissionError("tenant_id is immutable")
        super().save(*args, **kwargs)


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="notifications")
    recipient = models.ForeignKey(UserAccount, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=32)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True, default="")
    entity_table = models.CharField(max_length=40, blank=True, default="")
    entity_id = models.UUIDField(null=True, blank=True)
    channel = models.CharField(max_length=16, default="in_app")
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = TenantManager()

    class Meta:
        db_table = "notifications"


class AuditLog(models.Model):
    tenant = models.ForeignKey(Tenant, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_logs")
    actor_user_id = models.UUIDField(null=True, blank=True)
    action = models.CharField(max_length=16)
    table_name = models.CharField(max_length=64)
    record_id = models.CharField(max_length=64, blank=True, default="")
    changed_fields = models.JSONField(null=True, blank=True)
    old_data = models.JSONField(null=True, blank=True)
    new_data = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = AppendOnlyManager()

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at", "-id"]

    def save(self, *args, **kwargs):
        if self.pk and AuditLog.objects.unscoped().filter(pk=self.pk).exists():
            raise PermissionError("audit_logs are append-only")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("audit_logs are append-only")


class RefreshToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(UserAccount, on_delete=models.CASCADE, related_name="refresh_tokens")
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "refresh_tokens"


class IdempotencyRecord(models.Model):
    user = models.ForeignKey(UserAccount, on_delete=models.CASCADE, related_name="idempotency_records")
    key = models.CharField(max_length=200)
    path = models.CharField(max_length=300)
    status_code = models.PositiveSmallIntegerField()
    response_body = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "idempotency_records"
        constraints = [
            models.UniqueConstraint(fields=["user", "key", "path"], name="idempotency_user_key_path"),
        ]
