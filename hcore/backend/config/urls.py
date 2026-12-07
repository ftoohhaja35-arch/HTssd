from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny

from apps.core.api.views import HealthView


class PublicSchemaView(SpectacularAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class PublicDocsView(SpectacularSwaggerView):
    authentication_classes = []
    permission_classes = [AllowAny]

admin.site.site_header = "H-CORE · HTS"
admin.site.site_title = "H-CORE"
admin.site.index_title = "H-CORE Core Platform"

urlpatterns = [
    path("hts-admin/", admin.site.urls),
    path("api/v1/health/", HealthView.as_view(), name="health"),
    path("api/v1/schema/", PublicSchemaView.as_view(), name="schema"),
    path("api/v1/docs/", PublicDocsView.as_view(url_name="schema"), name="docs"),
    path("api/v1/", include("apps.core.api.urls")),
    path("api/v1/manage/", include("apps.h_manage.api.urls")),
]
