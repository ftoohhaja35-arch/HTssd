"""Laptop technical console. Operational client rows are not registered.

Files, memberships, invitations, notifications, and audit logs stay out of
this screen so opening Django admin does not browse a client's working data.
A person with the machine can still read the database file; production
isolation is the SQL RLS schema, not this console.
"""

from django.contrib import admin

from apps.core.models import Module, Permission, Plan, PlatformAdmin, Profile, Subscription, Tenant, UserAccount


@admin.register(UserAccount)
class UserAccountAdmin(admin.ModelAdmin):
    list_display = ("email", "is_active", "created_at")
    search_fields = ("email",)
    exclude = ("password",)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "locale", "user")


@admin.register(PlatformAdmin)
class PlatformAdminAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at")


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ("slug", "name", "status", "country_code", "created_at")
    search_fields = ("slug", "name")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("tenant", "plan", "status", "starts_on", "ends_on")

    def get_queryset(self, request):
        return Subscription.objects.unscoped()


admin.site.register(Module)
admin.site.register(Permission)
admin.site.register(Plan)
