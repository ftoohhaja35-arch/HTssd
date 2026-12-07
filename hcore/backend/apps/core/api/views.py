"""HTTP API for the Core Platform. Routes live in urls.py."""

from __future__ import annotations

from django.http import FileResponse
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.catalog import RELEASE_MODULES
from apps.core.models import (
    AuditLog,
    IdempotencyRecord,
    Invitation,
    Module,
    Notification,
    Permission,
    Plan,
    PlatformAdmin,
    Role,
    RolePermission,
    StoredFile,
    Tenant,
    TenantMember,
    TenantModule,
)
from apps.core.permissions import IsPlatformAdmin, Requires, TenantAccess
from apps.core.services.audit import record
from apps.core.services.auth import login, logout, refresh, update_profile
from apps.core.services.files import delete_file, get_storage, store_upload
from apps.core.services.members import (
    accept_invitation,
    create_custom_role,
    delete_role,
    invite_member,
    issue_setup_invitation,
    preview_invitation,
    revoke_invitation,
    set_role_permissions,
    update_member,
)
from apps.core.services.notifications import mark_read
from apps.core.services.tenants import (
    change_plan,
    create_tenant_with_owner,
    current_subscription,
    ensure_owner_account,
    set_tenant_status,
    tenant_snapshot,
    update_organization,
)
from shared.errors import HcoreError
from shared.pagination import cursor_page

API_VERSION = "1.0.0"


def _idempotent(request, producer):
    key = (request.headers.get("Idempotency-Key") or "").strip()
    if not key:
        return producer()
    if len(key) > 200:
        raise HcoreError("VALIDATION", "validation", 400, field="Idempotency-Key")
    existing = IdempotencyRecord.objects.filter(user_id=request.user.id, key=key, path=request.path).first()
    if existing:
        return Response(existing.response_body, status=existing.status_code)
    response = producer()
    if 200 <= response.status_code < 300:
        IdempotencyRecord.objects.update_or_create(
            user_id=request.user.id,
            key=key,
            path=request.path,
            defaults={"status_code": response.status_code, "response_body": response.data},
        )
    return response


class HealthView(APIView):
    """Liveness probe. No authentication."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok", "service": "H-CORE API", "version": API_VERSION})


class LoginView(APIView):
    """Email and password. Unknown emails and wrong passwords share one message."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        payload = login(email=request.data.get("email", ""), password=request.data.get("password", ""))
        return Response(payload)


class RefreshView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        return Response(refresh(raw=request.data.get("refresh", "")))


class LogoutView(APIView):
    def post(self, request):
        logout(user_id=request.user.id, raw=request.data.get("refresh", ""))
        return Response({"status": "ok"})


class AcceptInvitationView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        invitation = preview_invitation(request.query_params.get("token", ""))
        return Response(
            {
                "email": invitation.email,
                "organization": invitation.tenant.name,
                "role": invitation.role.code,
                "role_name_ar": invitation.role.name_ar,
                "expires_at": invitation.expires_at.isoformat(),
            }
        )

    def post(self, request):
        account, _member = accept_invitation(
            raw_token=request.data.get("token", ""),
            full_name=request.data.get("full_name", ""),
            password=request.data.get("password"),
        )
        return Response({"status": "accepted", "email": account.email})


class MeView(APIView):
    def get(self, request):
        profile = getattr(request.user, "email", "")
        from apps.core.models import Profile, UserAccount

        account = UserAccount.objects.filter(id=request.user.id).first()
        prof = Profile.objects.filter(user_id=request.user.id).first() if account else None
        return Response(
            {
                "id": str(request.user.id),
                "email": account.email if account else profile,
                "full_name": prof.full_name if prof else "",
                "phone": prof.phone if prof else "",
                "locale": prof.locale if prof else "ar",
                "is_platform_admin": PlatformAdmin.objects.filter(user_id=request.user.id).exists(),
            }
        )

    def patch(self, request):
        profile = update_profile(
            user_id=request.user.id,
            full_name=request.data.get("full_name") if "full_name" in request.data else None,
            phone=request.data.get("phone") if "phone" in request.data else None,
            locale=request.data.get("locale") if "locale" in request.data else None,
        )
        return Response(
            {
                "id": str(profile.user_id),
                "full_name": profile.full_name,
                "phone": profile.phone,
                "locale": profile.locale,
            }
        )


class MyTenantsView(APIView):
    def get(self, request):
        rows = (
            TenantMember.objects.unscoped()
            .filter(user_id=request.user.id, status="active")
            .exclude(tenant__status="archived")
            .select_related("tenant", "role")
            .order_by("tenant__name")
        )
        return Response(
            {
                "results": [
                    {
                        "tenant_id": str(row.tenant_id),
                        "slug": row.tenant.slug,
                        "name": row.tenant.name,
                        "name_en": row.tenant.name_en,
                        "status": row.tenant.status,
                        "logo_path": row.tenant.logo_path,
                        "brand_accent_color": row.tenant.brand_accent_color,
                        "role": row.role.code,
                        "role_name": row.role.name,
                        "role_name_ar": row.role.name_ar,
                    }
                    for row in rows
                ]
            }
        )


class CatalogView(APIView):
    def get(self, request):
        return Response(
            {
                "modules": [
                    {
                        "code": row.code,
                        "name": row.name,
                        "name_ar": row.name_ar,
                        "status": row.status,
                        "available": row.code in RELEASE_MODULES,
                    }
                    for row in Module.objects.all()
                ],
                "permissions": [
                    {"code": row.code, "module": row.module_id, "description": row.description}
                    for row in Permission.objects.select_related("module").order_by("module__sort_order", "code")
                ],
                "plans": [
                    {
                        "code": row.code,
                        "name": row.name,
                        "max_projects": row.max_projects,
                        "storage_quota_mb": row.storage_quota_mb,
                        "duration_days": row.duration_days,
                        "indicative_price_usd_month": (
                            str(row.indicative_price_usd_month) if row.indicative_price_usd_month is not None else None
                        ),
                        "is_public": row.is_public,
                    }
                    for row in Plan.objects.all()
                ],
            }
        )


def _subscription_payload(tenant_id):
    subscription = current_subscription(tenant_id)
    if subscription is None:
        return None
    return {
        "plan_code": subscription.plan_id,
        "plan_name": subscription.plan.name,
        "status": subscription.status,
        "starts_on": subscription.starts_on.isoformat(),
        "ends_on": subscription.ends_on.isoformat() if subscription.ends_on else None,
        "max_projects": subscription.plan.max_projects,
        "storage_quota_mb": subscription.plan.storage_quota_mb,
    }


class PlatformTenantListView(APIView):
    """HTS staff create and list organizations. No client operational data."""

    def get_permissions(self):
        return [IsPlatformAdmin()]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        status = (request.query_params.get("status") or "").strip()
        rows = Tenant.objects.all().order_by("-created_at")
        if query:
            rows = rows.filter(name__icontains=query)
        if status:
            rows = rows.filter(status=status)
        results = []
        for tenant in rows:
            results.append(
                {
                    "id": str(tenant.id),
                    "slug": tenant.slug,
                    "name": tenant.name,
                    "name_en": tenant.name_en,
                    "status": tenant.status,
                    "country_code": tenant.country_code,
                    "subscription": _subscription_payload(tenant.id),
                    "created_at": tenant.created_at.isoformat(),
                }
            )
        return Response({"results": results})

    def post(self, request):
        def produce():
            account, _created = ensure_owner_account(
                email=request.data.get("owner_email", ""),
                full_name=request.data.get("owner_full_name", ""),
            )
            tenant = create_tenant_with_owner(
                actor_id=request.user.id,
                slug=request.data.get("slug", ""),
                name=request.data.get("name", ""),
                name_en=request.data.get("name_en"),
                owner_user_id=account.id,
                plan_code=request.data.get("plan_code") or "pilot",
                country_code=request.data.get("country_code") or "SD",
                org_type=request.data.get("org_type") or "local_ngo",
            )
            setup_token = None
            account.refresh_from_db()
            if not account.has_usable_password():
                role = Role.objects.unscoped().get(tenant=tenant, code="owner")
                setup_token = issue_setup_invitation(
                    tenant=tenant, email=account.email, role=role, invited_by_id=request.user.id
                )
            return Response(
                {
                    "id": str(tenant.id),
                    "slug": tenant.slug,
                    "name": tenant.name,
                    "status": tenant.status,
                    "owner_email": account.email,
                    "setup_token": setup_token,
                    "subscription": _subscription_payload(tenant.id),
                },
                status=201,
            )

        return _idempotent(request, produce)


class PlatformTenantDetailView(APIView):
    def get_permissions(self):
        return [IsPlatformAdmin()]

    def patch(self, request, tenant_id):
        tenant = Tenant.objects.filter(id=tenant_id).first()
        if tenant is None:
            raise HcoreError("NOT_FOUND", "not_found", 404)
        if "status" in request.data:
            set_tenant_status(
                actor_id=request.user.id,
                tenant=tenant,
                status=request.data.get("status"),
                confirm_slug=request.data.get("confirm_slug", ""),
            )
        if request.data.get("plan_code"):
            change_plan(actor_id=request.user.id, tenant=tenant, plan_code=request.data["plan_code"])
        tenant.refresh_from_db()
        return Response(
            {
                "id": str(tenant.id),
                "slug": tenant.slug,
                "name": tenant.name,
                "status": tenant.status,
                "subscription": _subscription_payload(tenant.id),
            }
        )


class OrganizationView(APIView):
    def get_permissions(self):
        if self.request.method == "PATCH":
            return [TenantAccess(), Requires("settings.manage")]
        return [TenantAccess()]

    def get(self, request):
        tenant = request.tenant
        return Response({**_public_tenant(tenant), "subscription": _subscription_payload(tenant.id)})

    def patch(self, request):
        tenant = update_organization(actor_id=request.user.id, tenant=request.tenant, payload=request.data)
        return Response(_public_tenant(tenant))


def _public_tenant(tenant: Tenant) -> dict:
    snap = tenant_snapshot(tenant)
    snap["id"] = str(tenant.id)
    snap["slug"] = tenant.slug
    return snap


class MemberListView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [TenantAccess(), Requires("members.manage")]
        return [TenantAccess(), Requires("members.read")]

    def get(self, request):
        rows = TenantMember.objects.select_related("user", "role", "user__profile").order_by("created_at")
        query = (request.query_params.get("q") or "").strip().lower()
        status = (request.query_params.get("status") or "").strip()
        if status:
            rows = rows.filter(status=status)
        payload = []
        for row in rows:
            email = row.user.email
            name = row.user.profile.full_name if hasattr(row.user, "profile") else ""
            if query and query not in email and query not in name.lower():
                continue
            payload.append(_member(row))
        return Response({"results": payload})

    def post(self, request):
        def produce():
            invitation, raw = invite_member(
                actor_id=request.user.id,
                tenant=request.tenant,
                email=request.data.get("email", ""),
                role_code=request.data.get("role_code", ""),
            )
            return Response(_invitation(invitation, raw), status=201)

        return _idempotent(request, produce)


def _member(row: TenantMember) -> dict:
    profile = getattr(row.user, "profile", None)
    return {
        "id": str(row.id),
        "user_id": str(row.user_id),
        "email": row.user.email,
        "full_name": profile.full_name if profile else "",
        "role": row.role.code,
        "role_name": row.role.name,
        "role_name_ar": row.role.name_ar,
        "status": row.status,
        "job_title": row.job_title,
    }


def _invitation(invitation: Invitation, token: str | None = None) -> dict:
    body = {
        "id": str(invitation.id),
        "email": invitation.email,
        "role": invitation.role.code,
        "expires_at": invitation.expires_at.isoformat(),
        "accepted_at": invitation.accepted_at.isoformat() if invitation.accepted_at else None,
        "revoked_at": invitation.revoked_at.isoformat() if invitation.revoked_at else None,
    }
    if token:
        body["token"] = token
    return body


class MemberDetailView(APIView):
    def get_permissions(self):
        return [TenantAccess(), Requires("members.manage")]

    def patch(self, request, member_id):
        member = update_member(
            actor_id=request.user.id,
            tenant=request.tenant,
            member_id=member_id,
            role_code=request.data.get("role_code"),
            status=request.data.get("status"),
            job_title=request.data.get("job_title") if "job_title" in request.data else None,
        )
        member = TenantMember.objects.select_related("user", "role", "user__profile").get(pk=member.pk)
        return Response(_member(member))


class InvitationListView(APIView):
    def get_permissions(self):
        return [TenantAccess(), Requires("members.read")]

    def get(self, request):
        rows = Invitation.objects.select_related("role").order_by("-created_at")
        return Response({"results": [_invitation(row) for row in rows]})


class InvitationRevokeView(APIView):
    def get_permissions(self):
        return [TenantAccess(), Requires("members.manage")]

    def post(self, request, invitation_id):
        invitation = revoke_invitation(
            actor_id=request.user.id, tenant=request.tenant, invitation_id=invitation_id
        )
        return Response(_invitation(invitation))


class RoleListView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [TenantAccess(), Requires("roles.manage")]
        return [TenantAccess(), Requires("members.read")]

    def get(self, request):
        roles = Role.objects.order_by("created_at")
        return Response({"results": [_role(role) for role in roles]})

    def post(self, request):
        role = create_custom_role(
            actor_id=request.user.id,
            tenant=request.tenant,
            code=request.data.get("code", ""),
            name=request.data.get("name", ""),
            name_ar=request.data.get("name_ar", ""),
            permission_codes=request.data.get("permission_codes") or [],
        )
        return Response(_role(role), status=201)


def _role(role: Role) -> dict:
    codes = list(
        RolePermission.objects.unscoped().filter(role=role).values_list("permission_id", flat=True)
    )
    return {
        "id": str(role.id),
        "code": role.code,
        "name": role.name,
        "name_ar": role.name_ar,
        "is_system": role.is_system,
        "permissions": sorted(codes),
    }


class RoleDetailView(APIView):
    def get_permissions(self):
        return [TenantAccess(), Requires("roles.manage")]

    def patch(self, request, role_id):
        role = set_role_permissions(
            actor_id=request.user.id,
            tenant=request.tenant,
            role_id=role_id,
            permission_codes=request.data.get("permission_codes") or [],
        )
        return Response(_role(role))

    def delete(self, request, role_id):
        delete_role(actor_id=request.user.id, tenant=request.tenant, role_id=role_id)
        return Response(status=204)


class FileListView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [TenantAccess(), Requires("files.write")]
        return [TenantAccess(), Requires("files.read")]

    def get(self, request):
        rows = StoredFile.objects.all()
        category = (request.query_params.get("category") or "").strip()
        if category:
            rows = rows.filter(category=category)
        page, cursor = cursor_page(rows, request)
        return Response({"results": [_file(row) for row in page], "next_cursor": cursor})

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            raise HcoreError("VALIDATION", "validation", 400, field="file")
        stored = store_upload(
            tenant=request.tenant,
            actor_id=request.user.id,
            upload=upload,
            category=request.data.get("category") or "general",
        )
        return Response(_file(stored), status=201)


def _file(row: StoredFile) -> dict:
    return {
        "id": str(row.id),
        "original_name": row.original_name,
        "mime_type": row.mime_type,
        "size_bytes": row.size_bytes,
        "sha256": row.sha256,
        "category": row.category,
        "storage_path": row.storage_path,
        "created_at": row.created_at.isoformat(),
    }


class FileDownloadView(APIView):
    def get_permissions(self):
        return [TenantAccess(), Requires("files.read")]

    def get(self, request, file_id):
        stored = StoredFile.objects.filter(id=file_id).first()
        if stored is None:
            raise HcoreError("NOT_FOUND", "not_found", 404)
        record(
            tenant_id=request.tenant.id,
            actor_user_id=request.user.id,
            action="EXPORT",
            table_name="files",
            record_id=stored.id,
            new={"name": stored.original_name},
        )
        handle = get_storage().open(stored.storage_path)
        return FileResponse(handle, as_attachment=True, filename=stored.original_name, content_type=stored.mime_type)


class FileDeleteView(APIView):
    def get_permissions(self):
        return [TenantAccess(), Requires("files.delete")]

    def delete(self, request, file_id):
        delete_file(tenant=request.tenant, actor_id=request.user.id, file_id=file_id)
        return Response(status=204)


class NotificationListView(APIView):
    def get_permissions(self):
        return [TenantAccess()]

    def get(self, request):
        rows = Notification.objects.filter(recipient_id=request.user.id)
        if request.query_params.get("unread") == "1":
            rows = rows.filter(read_at__isnull=True)
        page, cursor = cursor_page(rows, request)
        unread = Notification.objects.filter(recipient_id=request.user.id, read_at__isnull=True).count()
        return Response(
            {"results": [_notification(row) for row in page], "next_cursor": cursor, "unread": unread}
        )


def _notification(row: Notification) -> dict:
    return {
        "id": str(row.id),
        "type": row.type,
        "title": row.title,
        "body": row.body,
        "read_at": row.read_at.isoformat() if row.read_at else None,
        "created_at": row.created_at.isoformat(),
    }


class NotificationReadView(APIView):
    def get_permissions(self):
        return [TenantAccess()]

    def patch(self, request, notification_id):
        if set(request.data.keys()) - {"read"}:
            raise HcoreError("PERMISSION_DENIED", "permission", 403)
        if request.data.get("read") is not True:
            raise HcoreError("VALIDATION", "validation", 400, field="read")
        row = Notification.objects.filter(id=notification_id, recipient_id=request.user.id).first()
        if row is None:
            raise HcoreError("NOT_FOUND", "not_found", 404)
        mark_read(row)
        return Response(_notification(row))


class AuditListView(APIView):
    def get_permissions(self):
        return [TenantAccess(), Requires("audit.read")]

    def get(self, request):
        rows = AuditLog.objects.all()
        action = (request.query_params.get("action") or "").strip()
        table = (request.query_params.get("table") or "").strip()
        if action:
            rows = rows.filter(action=action)
        if table:
            rows = rows.filter(table_name=table)
        page, cursor = cursor_page(rows, request)
        return Response({"results": [_audit(row) for row in page], "next_cursor": cursor})


def _audit(row: AuditLog) -> dict:
    from apps.core.models import UserAccount

    email = ""
    if row.actor_user_id:
        email = UserAccount.objects.filter(id=row.actor_user_id).values_list("email", flat=True).first() or ""
    return {
        "id": row.id,
        "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
        "actor_email": email,
        "action": row.action,
        "table_name": row.table_name,
        "record_id": row.record_id,
        "changed_fields": row.changed_fields,
        "old_data": row.old_data,
        "new_data": row.new_data,
        "created_at": row.created_at.isoformat(),
    }


class DashboardView(APIView):
    """Core Platform home. H-Manage figures are not invented here."""

    def get_permissions(self):
        return [TenantAccess()]

    def get(self, request):
        tenant = request.tenant
        from django.db.models import Sum

        storage = StoredFile.objects.aggregate(total=Sum("size_bytes"))["total"] or 0
        modules = []
        enabled = set(TenantModule.objects.filter(enabled=True).values_list("module_id", flat=True))
        for module in Module.objects.all():
            modules.append(
                {
                    "code": module.code,
                    "name": module.name,
                    "name_ar": module.name_ar,
                    "catalog_status": module.status,
                    "enabled": module.code in enabled,
                    "available": module.code in RELEASE_MODULES,
                }
            )
        body = {
            "organization": _public_tenant(tenant),
            "subscription": _subscription_payload(tenant.id),
            "counts": {
                "members_active": TenantMember.objects.filter(status="active").count(),
                "invitations_open": Invitation.objects.filter(accepted_at__isnull=True, revoked_at__isnull=True).count(),
                "files": StoredFile.objects.count() if "files.read" in request.permissions else None,
                "unread_notifications": Notification.objects.filter(
                    recipient_id=request.user.id, read_at__isnull=True
                ).count(),
            },
            "storage_bytes": storage if "files.read" in request.permissions else None,
            "modules": modules,
            "role": request.membership.role.code,
            "permissions": sorted(request.permissions),
        }
        if "audit.read" in request.permissions:
            recent = AuditLog.objects.all().order_by("-created_at", "-id")[:8]
            body["recent_audit"] = [_audit(row) for row in recent]
        return Response(body)
