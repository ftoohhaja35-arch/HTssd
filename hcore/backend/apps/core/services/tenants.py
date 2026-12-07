"""Organizations, system roles, and subscriptions.

Mirrors hcore.create_tenant_with_owner and hcore_private.seed_tenant_defaults.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from apps.core.catalog import MODULES, ROLE_PERMISSIONS, SYSTEM_ROLES, expand_permissions
from apps.core.checks import (
    CURRENT_SUBSCRIPTION,
    LOCALES,
    ORG_TYPES,
    TENANT_STATUSES,
    require_email,
    validate_accent,
    validate_slug,
)
from apps.core.models import (
    Plan,
    PlatformAdmin,
    Role,
    RolePermission,
    Subscription,
    Tenant,
    TenantMember,
    TenantModule,
    UserAccount,
)
from apps.core.services.audit import record
from shared.errors import HcoreError

SAFE_TENANT_FIELDS = (
    "name",
    "name_en",
    "org_type",
    "country_code",
    "default_locale",
    "timezone",
    "base_currency",
    "brand_accent_color",
)


def _require_platform_admin(actor_id):
    if not PlatformAdmin.objects.filter(user_id=actor_id).exists():
        raise HcoreError("PERMISSION_DENIED", "platform_only", 403)


def seed_tenant_defaults(tenant: Tenant) -> None:
    """Seven system roles, their permissions, and every active catalog module."""
    roles = {}
    for code, name, name_ar in SYSTEM_ROLES:
        roles[code] = Role.objects.unscoped().create(
            tenant=tenant, code=code, name=name, name_ar=name_ar, is_system=True
        )
    for code, grants in ROLE_PERMISSIONS.items():
        for permission_code in expand_permissions(grants):
            RolePermission.objects.unscoped().create(
                tenant=tenant, role=roles[code], permission_id=permission_code
            )
    for module in MODULES:
        if module["status"] == "active":
            TenantModule.objects.unscoped().create(tenant=tenant, module_id=module["code"], enabled=True)


@transaction.atomic
def create_tenant_with_owner(
    *,
    actor_id,
    slug: str,
    name: str,
    owner_user_id,
    plan_code: str = "pilot",
    name_en: str | None = None,
    country_code: str = "SD",
    org_type: str = "local_ngo",
) -> Tenant:
    _require_platform_admin(actor_id)
    slug = validate_slug(slug)
    name = (name or "").strip()
    if not 2 <= len(name) <= 200:
        raise HcoreError("VALIDATION", "validation", 400, field="name")
    if name_en:
        name_en = name_en.strip()
        if not 2 <= len(name_en) <= 200:
            raise HcoreError("VALIDATION", "validation", 400, field="name_en")
    else:
        name_en = None
    country_code = (country_code or "SD").upper()
    if len(country_code) != 2 or not country_code.isalpha():
        raise HcoreError("VALIDATION", "validation", 400, field="country_code")
    if org_type not in ORG_TYPES:
        raise HcoreError("VALIDATION", "validation", 400, field="org_type")
    if Tenant.objects.filter(slug=slug).exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="slug")
    try:
        plan = Plan.objects.get(code=plan_code)
    except Plan.DoesNotExist as exc:
        raise HcoreError("VALIDATION", "validation", 400, field="plan_code") from exc
    try:
        owner = UserAccount.objects.get(id=owner_user_id, is_active=True)
    except UserAccount.DoesNotExist as exc:
        raise HcoreError("VALIDATION", "validation", 400, field="owner_user_id") from exc

    tenant = Tenant.objects.create(
        slug=slug,
        name=name,
        name_en=name_en,
        org_type=org_type,
        country_code=country_code,
        status="pilot" if plan_code == "pilot" else "active",
        created_by_id=actor_id,
    )
    seed_tenant_defaults(tenant)
    today = timezone.localdate()
    ends = today + timedelta(days=plan.duration_days) if plan.duration_days else None
    Subscription.objects.unscoped().create(
        tenant=tenant,
        plan=plan,
        status="trialing" if plan_code == "pilot" else "active",
        starts_on=today,
        ends_on=ends,
        billing_cycle="none" if plan_code == "pilot" else "monthly",
    )
    owner_role = Role.objects.unscoped().get(tenant=tenant, code="owner")
    TenantMember.objects.unscoped().create(tenant=tenant, user=owner, role=owner_role, status="active")
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="INSERT",
        table_name="tenants",
        record_id=tenant.id,
        new={"slug": tenant.slug, "name": tenant.name, "status": tenant.status, "plan": plan_code},
    )
    return tenant


def ensure_owner_account(*, email: str, full_name: str) -> tuple[UserAccount, bool]:
    """Return the user for an owner email, creating an account with no password if needed."""
    from apps.core.models import Profile

    email = require_email(email)
    full_name = (full_name or "").strip()
    if not 2 <= len(full_name) <= 150:
        raise HcoreError("VALIDATION", "validation", 400, field="owner_full_name")
    account = UserAccount.objects.filter(email=email).first()
    created = False
    if account is None:
        account = UserAccount(email=email, is_active=True)
        account.set_unusable_password()
        account.save()
        Profile.objects.create(user=account, full_name=full_name, locale="ar")
        created = True
    elif not hasattr(account, "profile"):
        Profile.objects.create(user=account, full_name=full_name, locale="ar")
    return account, created


def update_organization(*, actor_id, tenant: Tenant, payload: dict) -> Tenant:
    if "slug" in payload or "status" in payload or "plan_code" in payload:
        raise HcoreError("PERMISSION_DENIED", "permission", 403, field="status")
    before = tenant_snapshot(tenant)
    if "name" in payload:
        name = (payload["name"] or "").strip()
        if not 2 <= len(name) <= 200:
            raise HcoreError("VALIDATION", "validation", 400, field="name")
        tenant.name = name
    if "name_en" in payload:
        name_en = payload["name_en"]
        if name_en:
            name_en = name_en.strip()
            if not 2 <= len(name_en) <= 200:
                raise HcoreError("VALIDATION", "validation", 400, field="name_en")
        else:
            name_en = None
        tenant.name_en = name_en
    if "org_type" in payload:
        if payload["org_type"] not in ORG_TYPES:
            raise HcoreError("VALIDATION", "validation", 400, field="org_type")
        tenant.org_type = payload["org_type"]
    if "country_code" in payload:
        code = (payload["country_code"] or "").upper()
        if len(code) != 2 or not code.isalpha():
            raise HcoreError("VALIDATION", "validation", 400, field="country_code")
        tenant.country_code = code
    if "default_locale" in payload:
        if payload["default_locale"] not in LOCALES:
            raise HcoreError("VALIDATION", "validation", 400, field="default_locale")
        tenant.default_locale = payload["default_locale"]
    if "timezone" in payload:
        tz = (payload["timezone"] or "").strip()
        if not tz or len(tz) > 64:
            raise HcoreError("VALIDATION", "validation", 400, field="timezone")
        tenant.timezone = tz
    if "base_currency" in payload:
        currency = (payload["base_currency"] or "").upper()
        if len(currency) != 3 or not currency.isalpha():
            raise HcoreError("VALIDATION", "validation", 400, field="base_currency")
        tenant.base_currency = currency
    if "brand_accent_color" in payload:
        tenant.brand_accent_color = validate_accent(payload["brand_accent_color"])
    tenant.save()
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="UPDATE",
        table_name="tenants",
        record_id=tenant.id,
        old=before,
        new=tenant_snapshot(tenant),
    )
    return tenant


def tenant_snapshot(tenant: Tenant) -> dict:
    return {
        "name": tenant.name,
        "name_en": tenant.name_en,
        "org_type": tenant.org_type,
        "country_code": tenant.country_code,
        "status": tenant.status,
        "default_locale": tenant.default_locale,
        "timezone": tenant.timezone,
        "base_currency": tenant.base_currency,
        "brand_accent_color": tenant.brand_accent_color,
        "logo_path": tenant.logo_path,
    }


@transaction.atomic
def set_tenant_status(*, actor_id, tenant: Tenant, status: str, confirm_slug: str) -> Tenant:
    _require_platform_admin(actor_id)
    if status not in TENANT_STATUSES:
        raise HcoreError("VALIDATION", "validation", 400, field="status")
    if status in ("suspended", "archived") and (confirm_slug or "").strip() != tenant.slug:
        raise HcoreError("VALIDATION", "confirm_slug", 400, field="confirm_slug")
    before = tenant.status
    tenant.status = status
    tenant.save(update_fields=["status", "updated_at"])
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="UPDATE",
        table_name="tenants",
        record_id=tenant.id,
        old={"status": before},
        new={"status": status},
    )
    return tenant


@transaction.atomic
def change_plan(*, actor_id, tenant: Tenant, plan_code: str) -> Subscription:
    _require_platform_admin(actor_id)
    try:
        plan = Plan.objects.get(code=plan_code)
    except Plan.DoesNotExist as exc:
        raise HcoreError("VALIDATION", "validation", 400, field="plan_code") from exc
    today = timezone.localdate()
    (
        Subscription.objects.unscoped()
        .filter(tenant=tenant, status__in=CURRENT_SUBSCRIPTION)
        .update(status="cancelled", updated_at=timezone.now())
    )
    ends = today + timedelta(days=plan.duration_days) if plan.duration_days else None
    subscription = Subscription.objects.unscoped().create(
        tenant=tenant,
        plan=plan,
        status="trialing" if plan_code == "pilot" else "active",
        starts_on=today,
        ends_on=ends,
        billing_cycle="none" if plan_code == "pilot" else "monthly",
    )
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="UPDATE",
        table_name="subscriptions",
        record_id=subscription.id,
        new={"plan": plan_code, "status": subscription.status, "ends_on": ends.isoformat() if ends else None},
    )
    return subscription


def current_subscription(tenant_id):
    return (
        Subscription.objects.unscoped()
        .select_related("plan")
        .filter(tenant_id=tenant_id, status__in=CURRENT_SUBSCRIPTION)
        .order_by("-created_at")
        .first()
    )


def public_plan_date(value: date | None):
    return value.isoformat() if value else None
