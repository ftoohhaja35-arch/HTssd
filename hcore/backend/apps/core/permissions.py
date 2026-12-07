"""DRF permissions. Real enforcement is here, not in the React UI."""

from __future__ import annotations

import uuid

from rest_framework.permissions import BasePermission

from apps.core.context import set_current_tenant_id
from apps.core.db_session import apply_rls_context
from apps.core.models import PlatformAdmin, RolePermission, TenantMember
from shared.errors import HcoreError


class IsAuthenticatedHcore(BasePermission):
    def has_permission(self, request, view):
        if not getattr(request.user, "is_authenticated", False):
            raise HcoreError("AUTH_REQUIRED", "auth_required", 401)
        return True


class IsPlatformAdmin(BasePermission):
    """HTS staff. Does not grant access to a client's operational rows."""

    def has_permission(self, request, view):
        if not getattr(request.user, "is_authenticated", False):
            raise HcoreError("AUTH_REQUIRED", "auth_required", 401)
        if not PlatformAdmin.objects.filter(user_id=request.user.id).exists():
            raise HcoreError("PERMISSION_DENIED", "platform_only", 403)
        request.is_platform_admin = True
        return True


class TenantAccess(BasePermission):
    """Require an active membership in X-Tenant-ID. Suspended tenants stay readable."""

    def has_permission(self, request, view):
        if not getattr(request.user, "is_authenticated", False):
            raise HcoreError("AUTH_REQUIRED", "auth_required", 401)
        raw = request.headers.get("X-Tenant-ID", "").strip()
        if not raw:
            raise HcoreError("TENANT_REQUIRED", "tenant_required", 400)
        try:
            tenant_id = uuid.UUID(raw)
        except ValueError as exc:
            raise HcoreError("TENANT_FORBIDDEN", "tenant_forbidden", 403) from exc
        member = (
            TenantMember.objects.unscoped()
            .filter(tenant_id=tenant_id, user_id=request.user.id, status="active")
            .select_related("tenant", "role")
            .first()
        )
        if member is None or member.tenant.status == "archived":
            raise HcoreError("TENANT_FORBIDDEN", "tenant_forbidden", 403)
        if (
            request.method not in ("GET", "HEAD", "OPTIONS")
            and member.tenant.status == "suspended"
            and not getattr(view, "allow_suspended_write", False)
        ):
            raise HcoreError("TENANT_SUSPENDED", "tenant_suspended_write", 403)
        request.tenant = member.tenant
        request.membership = member
        request.permissions = set(
            RolePermission.objects.unscoped()
            .filter(tenant_id=member.tenant_id, role_id=member.role_id)
            .values_list("permission_id", flat=True)
        )
        set_current_tenant_id(member.tenant_id)
        # No-op until P-03 is explicitly enabled. See db_session.py.
        request.rls = apply_rls_context(request.user.id)
        return True


class Requires:
    def __init__(self, code: str):
        self.code = code

    def has_permission(self, request, view):
        if self.code not in getattr(request, "permissions", set()):
            raise HcoreError("PERMISSION_DENIED", "permission", 403)
        return True


def IsAuthenticated():  # noqa: N802 - used like a DRF permission factory
    return IsAuthenticatedHcore()
