from django.urls import path

from apps.core.api import views

urlpatterns = [
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/refresh/", views.RefreshView.as_view(), name="refresh"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/invitations/preview/", views.AcceptInvitationView.as_view(), name="invitation-preview"),
    path("auth/invitations/accept/", views.AcceptInvitationView.as_view(), name="invitation-accept"),
    path("me/", views.MeView.as_view(), name="me"),
    path("me/tenants/", views.MyTenantsView.as_view(), name="me-tenants"),
    path("catalog/", views.CatalogView.as_view(), name="catalog"),
    path("platform/tenants/", views.PlatformTenantListView.as_view(), name="platform-tenants"),
    path("platform/tenants/<uuid:tenant_id>/", views.PlatformTenantDetailView.as_view(), name="platform-tenant"),
    path("core/organization/", views.OrganizationView.as_view(), name="organization"),
    path("core/dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("core/members/", views.MemberListView.as_view(), name="members"),
    path("core/members/<uuid:member_id>/", views.MemberDetailView.as_view(), name="member"),
    path("core/invitations/", views.InvitationListView.as_view(), name="invitations"),
    path("core/invitations/<uuid:invitation_id>/revoke/", views.InvitationRevokeView.as_view(), name="invitation-revoke"),
    path("core/roles/", views.RoleListView.as_view(), name="roles"),
    path("core/roles/<uuid:role_id>/", views.RoleDetailView.as_view(), name="role"),
    path("core/files/", views.FileListView.as_view(), name="files"),
    path("core/files/<uuid:file_id>/download/", views.FileDownloadView.as_view(), name="file-download"),
    path("core/files/<uuid:file_id>/", views.FileDeleteView.as_view(), name="file-delete"),
    path("core/notifications/", views.NotificationListView.as_view(), name="notifications"),
    path("core/notifications/<uuid:notification_id>/", views.NotificationReadView.as_view(), name="notification"),
    path("core/audit-logs/", views.AuditListView.as_view(), name="audit-logs"),
]
