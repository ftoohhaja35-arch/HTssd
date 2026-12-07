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
