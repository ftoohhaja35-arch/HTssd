"""Invitations, memberships, and the owner-protection rules."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.core.catalog import SYSTEM_ROLES, expand_permissions
from apps.core.checks import MEMBER_STATUSES, require_email, validate_password
from apps.core.models import Invitation, Profile, Role, RolePermission, TenantMember, UserAccount
from apps.core.services.audit import record
from apps.core.services.notifications import notify
from shared.errors import HcoreError

INVITE_DAYS = 7
SYSTEM_CODES = {code for code, _name, _name_ar in SYSTEM_ROLES}


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _actor_member(tenant_id, user_id) -> TenantMember:
    member = (
        TenantMember.objects.unscoped()
        .select_related("role")
        .filter(tenant_id=tenant_id, user_id=user_id, status="active")
        .first()
    )
    if member is None:
        raise HcoreError("TENANT_FORBIDDEN", "tenant_forbidden", 403)
    return member


def _owner_role(tenant_id) -> Role:
    return Role.objects.unscoped().get(tenant_id=tenant_id, code="owner")


def _is_owner(member: TenantMember) -> bool:
    return member.role.code == "owner" and member.status == "active"


def _guard_owner_change(*, actor: TenantMember, member: TenantMember, new_role: Role | None, new_status: str | None):
    owner = _owner_role(member.tenant_id)
    actor_is_owner = actor.role_id == owner.id
    touches_owner = member.role_id == owner.id or (new_role is not None and new_role.id == owner.id)
    if touches_owner and not actor_is_owner:
        raise HcoreError("PERMISSION_DENIED", "owner_only", 403)
    removing_owner = member.role_id == owner.id and (
        new_role is not None and new_role.id != owner.id or (new_status is not None and new_status != "active")
    )
    if removing_owner:
        others = (
            TenantMember.objects.unscoped()
            .filter(tenant_id=member.tenant_id, role=owner, status="active")
            .exclude(pk=member.pk)
            .count()
        )
        if others == 0:
            raise HcoreError("CONFLICT", "last_owner", 409)


@transaction.atomic
def invite_member(*, actor_id, tenant, email: str, role_code: str) -> tuple[Invitation, str]:
    actor = _actor_member(tenant.id, actor_id)
    email = require_email(email)
    try:
        role = Role.objects.unscoped().get(tenant=tenant, code=role_code)
    except Role.DoesNotExist as exc:
        raise HcoreError("VALIDATION", "validation", 400, field="role_code") from exc
    if role.code == "owner" and not _is_owner(actor):
        raise HcoreError("PERMISSION_DENIED", "owner_only", 403)
    if TenantMember.objects.unscoped().filter(tenant=tenant, user__email=email).exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="email")
    open_invite = Invitation.objects.unscoped().filter(
        tenant=tenant, email__iexact=email, accepted_at__isnull=True, revoked_at__isnull=True
    )
    if open_invite.exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="email")
    raw = secrets.token_urlsafe(32)
    invitation = Invitation.objects.unscoped().create(
        tenant=tenant,
        email=email,
        role=role,
        token_hash=_hash(raw),
        invited_by_id=actor_id,
        expires_at=timezone.now() + timedelta(days=INVITE_DAYS),
    )
    existing = UserAccount.objects.filter(email=email).first()
    if existing:
        notify(
            tenant=tenant,
            recipient_id=existing.id,
            type="member_invited",
            title="دعوة للانضمام",
            body=tenant.name,
            entity_table="invitations",
            entity_id=invitation.id,
        )
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="INSERT",
        table_name="invitations",
        record_id=invitation.id,
        new={"email": email, "role": role.code},
    )
    return invitation, raw


def issue_setup_invitation(*, tenant, email: str, role, invited_by_id) -> str:
    """One-time link so a new owner can choose a password. The raw token is returned once."""
    email = require_email(email)
    Invitation.objects.unscoped().filter(
        tenant=tenant, email__iexact=email, accepted_at__isnull=True, revoked_at__isnull=True
    ).update(revoked_at=timezone.now())
    raw = secrets.token_urlsafe(32)
    Invitation.objects.unscoped().create(
        tenant=tenant,
        email=email,
        role=role,
        token_hash=_hash(raw),
        invited_by_id=invited_by_id,
        expires_at=timezone.now() + timedelta(days=INVITE_DAYS),
    )
    return raw


def preview_invitation(raw_token: str) -> Invitation:
    invitation = (
        Invitation.objects.unscoped()
        .select_related("tenant", "role")
        .filter(token_hash=_hash(raw_token or ""))
        .first()
    )
    if invitation is None or not invitation.is_open or invitation.expires_at <= timezone.now():
        raise HcoreError("INVITATION_INVALID", "invitation_invalid", 400)
    return invitation


@transaction.atomic
def accept_invitation(*, raw_token: str, full_name: str, password: str | None):
    invitation = preview_invitation(raw_token)
    full_name = (full_name or "").strip()
    account = UserAccount.objects.filter(email=invitation.email).first()
    if account is None:
        validate_password(password or "")
        if not 2 <= len(full_name) <= 150:
            raise HcoreError("VALIDATION", "validation", 400, field="full_name")
        account = UserAccount(email=invitation.email, is_active=True)
        account.set_password(password)
        account.save()
        Profile.objects.create(user=account, full_name=full_name, locale="ar")
    else:
        if not account.has_usable_password():
            validate_password(password or "")
            account.set_password(password)
            account.save(update_fields=["password"])
        elif password:
            validate_password(password)
            account.set_password(password)
            account.save(update_fields=["password"])
        if full_name:
            if not 2 <= len(full_name) <= 150:
                raise HcoreError("VALIDATION", "validation", 400, field="full_name")
            profile, _created = Profile.objects.get_or_create(
                user=account, defaults={"full_name": full_name, "locale": "ar"}
            )
            if profile.full_name != full_name:
                profile.full_name = full_name
                profile.save(update_fields=["full_name", "updated_at"])
    member = TenantMember.objects.unscoped().filter(tenant=invitation.tenant, user=account).first()
    if member is None:
        member = TenantMember.objects.unscoped().create(
            tenant=invitation.tenant, user=account, role=invitation.role, status="active"
        )
    else:
        member.role = invitation.role
        member.status = "active"
        member.save(update_fields=["role", "status", "updated_at"])
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["accepted_at"])
    record(
        tenant_id=invitation.tenant_id,
        actor_user_id=account.id,
        action="UPDATE",
        table_name="tenant_members",
        record_id=member.id,
        new={"email": account.email, "role": invitation.role.code, "status": "active"},
    )
    return account, member


@transaction.atomic
def revoke_invitation(*, actor_id, tenant, invitation_id):
    invitation = Invitation.objects.unscoped().filter(tenant=tenant, id=invitation_id).first()
    if invitation is None:
        raise HcoreError("NOT_FOUND", "not_found", 404)
    if invitation.revoked_at or invitation.accepted_at:
        raise HcoreError("CONFLICT", "conflict", 409)
    invitation.revoked_at = timezone.now()
    invitation.save(update_fields=["revoked_at"])
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="UPDATE",
        table_name="invitations",
        record_id=invitation.id,
        new={"revoked": True, "email": invitation.email},
    )
    return invitation


@transaction.atomic
def update_member(*, actor_id, tenant, member_id, role_code: str | None, status: str | None, job_title: str | None):
    actor = _actor_member(tenant.id, actor_id)
    member = (
        TenantMember.objects.unscoped().select_related("role", "user").filter(tenant=tenant, id=member_id).first()
    )
    if member is None:
        raise HcoreError("NOT_FOUND", "not_found", 404)
    new_role = None
    if role_code:
        try:
            new_role = Role.objects.unscoped().get(tenant=tenant, code=role_code)
        except Role.DoesNotExist as exc:
            raise HcoreError("VALIDATION", "validation", 400, field="role_code") from exc
    if status is not None and status not in MEMBER_STATUSES:
        raise HcoreError("VALIDATION", "validation", 400, field="status")
    _guard_owner_change(actor=actor, member=member, new_role=new_role, new_status=status)
    before = {"role": member.role.code, "status": member.status, "job_title": member.job_title}
    if new_role is not None:
        member.role = new_role
    if status is not None:
        member.status = status
    if job_title is not None:
        if len(job_title) > 120:
            raise HcoreError("VALIDATION", "validation", 400, field="job_title")
        member.job_title = job_title
    member.save()
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="UPDATE",
        table_name="tenant_members",
        record_id=member.id,
        old=before,
        new={"role": member.role.code, "status": member.status, "job_title": member.job_title},
    )
    return member


@transaction.atomic
def create_custom_role(*, actor_id, tenant, code: str, name: str, name_ar: str, permission_codes: list[str]) -> Role:
    code = (code or "").strip().lower()
    if code in SYSTEM_CODES or not __import__("re").fullmatch(r"[a-z][a-z0-9_]{1,40}", code):
        raise HcoreError("VALIDATION", "validation", 400, field="code")
    if Role.objects.unscoped().filter(tenant=tenant, code=code).exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="code")
    name = (name or "").strip()
    name_ar = (name_ar or "").strip()
    if not name or not name_ar:
        raise HcoreError("VALIDATION", "validation", 400, field="name")
    try:
        codes = expand_permissions(list(permission_codes or []))
    except ValueError as exc:
        raise HcoreError("VALIDATION", "validation", 400, field="permission_codes") from exc
    if "*" in (permission_codes or []):
        raise HcoreError("VALIDATION", "validation", 400, field="permission_codes")
    role = Role.objects.unscoped().create(
        tenant=tenant, code=code, name=name, name_ar=name_ar, is_system=False
    )
    for permission_code in codes:
        RolePermission.objects.unscoped().create(tenant=tenant, role=role, permission_id=permission_code)
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="INSERT",
        table_name="roles",
        record_id=role.id,
        new={"code": code, "permissions": codes},
    )
    return role


@transaction.atomic
def set_role_permissions(*, actor_id, tenant, role_id, permission_codes: list[str]) -> Role:
    role = Role.objects.unscoped().filter(tenant=tenant, id=role_id).first()
    if role is None:
        raise HcoreError("NOT_FOUND", "not_found", 404)
    if role.is_system:
        raise HcoreError("PERMISSION_DENIED", "system_role", 403)
    try:
        codes = expand_permissions(list(permission_codes or []))
    except ValueError as exc:
        raise HcoreError("VALIDATION", "validation", 400, field="permission_codes") from exc
    RolePermission.objects.unscoped().filter(role=role).delete()
    for permission_code in codes:
        RolePermission.objects.unscoped().create(tenant=tenant, role=role, permission_id=permission_code)
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="UPDATE",
        table_name="roles",
        record_id=role.id,
        new={"permissions": codes},
    )
    return role


@transaction.atomic
def delete_role(*, actor_id, tenant, role_id) -> None:
    role = Role.objects.unscoped().filter(tenant=tenant, id=role_id).first()
    if role is None:
        raise HcoreError("NOT_FOUND", "not_found", 404)
    if role.is_system:
        raise HcoreError("PERMISSION_DENIED", "system_role", 403)
    if TenantMember.objects.unscoped().filter(role=role).exists():
        raise HcoreError("CONFLICT", "conflict", 409)
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="DELETE",
        table_name="roles",
        record_id=role.id,
        old={"code": role.code},
    )
    role.delete()
