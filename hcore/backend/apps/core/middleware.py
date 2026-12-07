from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse

from apps.core.context import set_current_tenant_id


class TenantContextMiddleware:
    """Clear the tenant context at both ends of the request so a worker thread
    cannot leak one organization into the next request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        set_current_tenant_id(None)
        try:
            return self.get_response(request)
        finally:
            set_current_tenant_id(None)


class ApiRateLimitMiddleware:
    """Coarse limit for API calls. Login failures have a stricter lock of their own."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/") and request.path != "/api/v1/health/":
            ident = request.META.get("HTTP_AUTHORIZATION", "")[-32:] or request.META.get("REMOTE_ADDR", "local")
            key = f"hcore-rate:{ident}"
            count = cache.get(key, 0) + 1
            cache.set(key, count, timeout=60)
            if count > settings.API_RATE_LIMIT:
                return JsonResponse(
                    {"error": {"code": "RATE_LIMITED", "message": "Too many requests.", "field": None}},
                    status=429,
                )
        return self.get_response(request)
