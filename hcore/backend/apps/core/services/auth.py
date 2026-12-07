"""Local password login. The message is the same when the email is unknown."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache

from apps.core.checks import norm_email, validate_password
from apps.core.models import Profile, TenantMember, UserAccount
from apps.core.services.audit import record
from apps.core.tokens import issue_access, issue_refresh, revoke_refresh, rotate_refresh
from shared.errors import HcoreError

_DUMMY = None


def _dummy_hash() -> str:
    global _DUMMY
    if _DUMMY is None:
        _DUMMY = make_password("hcore-dummy-password")
    return _DUMMY


def _fail_key(email: str) -> str:
    return f"hcore-login-fail:{email}"


def login(*, email: str, password: str) -> dict:
    if settings.AUTH_PROVIDER != "local":
        raise HcoreError("AUTH_PROVIDER", "auth_provider", 400)
    email = norm_email(email)
    if cache.get(_fail_key(email), 0) >= settings.LOGIN_MAX_FAILURES:
        raise HcoreError("AUTH_RATE_LIMITED", "auth_rate", 429)
    account = UserAccount.objects.filter(email=email).first()
    password_ok = account.check_password(password) if account else check_password(password, _dummy_hash())
    if account is None or not password_ok or not account.is_active:
        cache.set(_fail_key(email), cache.get(_fail_key(email), 0) + 1, timeout=settings.LOGIN_WINDOW_SECONDS)
        raise HcoreError("AUTH_INVALID", "auth_invalid", 401)
    cache.delete(_fail_key(email))
    memberships = TenantMember.objects.unscoped().filter(user=account, status="active").select_related("tenant")
    for membership in memberships:
        if membership.tenant.status == "archived":
            continue
        record(
            tenant_id=membership.tenant_id,
            actor_user_id=account.id,
            action="LOGIN",
            table_name="auth",
            record_id=account.id,
            new={"email": account.email},
        )
    if not memberships:
        record(
            tenant_id=None,
            actor_user_id=account.id,
            action="LOGIN",
            table_name="auth",
            record_id=account.id,
            new={"email": account.email},
        )
    return {
        "access": issue_access(account.id),
        "refresh": issue_refresh(account),
        "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
        "token_type": "Bearer",
    }


def refresh(*, raw: str) -> dict:
    if settings.AUTH_PROVIDER != "local":
        raise HcoreError("AUTH_PROVIDER", "auth_provider", 400)
    rotated = rotate_refresh(raw or "")
    if rotated is None:
        raise HcoreError("AUTH_INVALID", "auth_invalid", 401)
    _user, access, new_refresh = rotated
    return {
        "access": access,
        "refresh": new_refresh,
        "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
        "token_type": "Bearer",
    }


def logout(*, user_id, raw: str) -> None:
    if raw:
        revoke_refresh(raw, user_id)


def update_profile(*, user_id, full_name=None, phone=None, locale=None) -> Profile:
    from apps.core.checks import LOCALES, validate_phone

    profile = Profile.objects.select_related("user").get(user_id=user_id)
    if full_name is not None:
        full_name = full_name.strip()
        if not 2 <= len(full_name) <= 150:
            raise HcoreError("VALIDATION", "validation", 400, field="full_name")
        profile.full_name = full_name
    if phone is not None:
        profile.phone = validate_phone(phone)
    if locale is not None:
        if locale not in LOCALES:
            raise HcoreError("VALIDATION", "validation", 400, field="locale")
        profile.locale = locale
    profile.save()
    return profile


def set_password_for_tests(account: UserAccount, password: str) -> None:
    validate_password(password)
    account.set_password(password)
    account.save(update_fields=["password"])
