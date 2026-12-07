"""Local JWT access tokens and hashed refresh tokens.

AUTH_PROVIDER=supabase (P-02, pending) verifies a Supabase JWT instead of
issuing one here. The rest of the API only sees the subject UUID.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from jwt import PyJWKClient

from apps.core.models import RefreshToken, UserAccount


class Principal:
    is_authenticated = True
    is_anonymous = False

    def __init__(self, user_id, email: str = ""):
        self.id = uuid.UUID(str(user_id))
        self.pk = self.id
        self.email = email

    def __str__(self) -> str:
        return self.email or str(self.id)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def issue_access(user_id) -> str:
    now = _now()
    payload = {
        "sub": str(user_id),
        "aud": settings.SUPABASE_JWT_AUDIENCE,
        "iss": "hcore-local",
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue_refresh(user: UserAccount) -> str:
    raw = secrets.token_urlsafe(48)
    RefreshToken.objects.create(
        user=user,
        token_hash=_hash(raw),
        expires_at=_now() + timedelta(days=settings.REFRESH_TOKEN_DAYS),
    )
    return raw


def rotate_refresh(raw: str) -> tuple[UserAccount, str, str] | None:
    row = (
        RefreshToken.objects.filter(token_hash=_hash(raw), revoked_at__isnull=True)
        .select_related("user")
        .first()
    )
    if row is None or row.expires_at <= _now() or not row.user.is_active:
        return None
    row.revoked_at = _now()
    row.save(update_fields=["revoked_at"])
    access = issue_access(row.user_id)
    refresh = issue_refresh(row.user)
    return row.user, access, refresh


def revoke_refresh(raw: str, user_id) -> None:
    RefreshToken.objects.filter(token_hash=_hash(raw), user_id=user_id, revoked_at__isnull=True).update(
        revoked_at=_now()
    )


def decode_local(token: str) -> dict:
    return jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=["HS256"],
        audience=settings.SUPABASE_JWT_AUDIENCE,
        issuer="hcore-local",
    )


def decode_supabase(token: str) -> dict:
    audience = settings.SUPABASE_JWT_AUDIENCE
    secret = getattr(settings, "SUPABASE_JWT_SECRET", "") or ""
    if secret:
        return jwt.decode(token, secret, algorithms=["HS256"], audience=audience)
    url = (settings.SUPABASE_URL or "").rstrip("/")
    if not url:
        raise jwt.InvalidTokenError("supabase is not configured")
    client = PyJWKClient(f"{url}/auth/v1/.well-known/jwks.json")
    key = client.get_signing_key_from_jwt(token).key
    return jwt.decode(token, key, algorithms=["RS256", "ES256"], audience=audience)


def decode_access(token: str) -> dict:
    if settings.AUTH_PROVIDER == "supabase":
        return decode_supabase(token)
    return decode_local(token)


def load_principal(subject) -> Principal | None:
    try:
        user_id = uuid.UUID(str(subject))
    except (TypeError, ValueError):
        return None
    if settings.AUTH_PROVIDER == "local":
        account = UserAccount.objects.filter(id=user_id, is_active=True).first()
        if account is None:
            return None
        return Principal(account.id, account.email)
    return Principal(user_id, "")
