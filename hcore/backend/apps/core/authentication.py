from rest_framework.authentication import BaseAuthentication

from apps.core.tokens import decode_access, load_principal
from shared.errors import HcoreError


class HcoreJWTAuthentication(BaseAuthentication):
    """Bearer JWT. Local tokens are HS256. Supabase tokens are verified when
    AUTH_PROVIDER=supabase (P-02)."""

    def authenticate(self, request):
        header = request.META.get("HTTP_AUTHORIZATION", "")
        if not header:
            return None
        if not header.startswith("Bearer "):
            raise HcoreError("AUTH_INVALID", "auth_invalid", 401)
        token = header[7:].strip()
        if not token:
            raise HcoreError("AUTH_INVALID", "auth_invalid", 401)
        try:
            payload = decode_access(token)
        except Exception as exc:
            raise HcoreError("AUTH_INVALID", "auth_invalid", 401) from exc
        principal = load_principal(payload.get("sub"))
        if principal is None:
            raise HcoreError("AUTH_INVALID", "auth_invalid", 401)
        return principal, payload
