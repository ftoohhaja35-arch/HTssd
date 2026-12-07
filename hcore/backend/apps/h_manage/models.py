"""H-Manage tables for the laptop application database.

Rules that PostgreSQL enforces with composite keys and triggers are enforced
here in services, and again by the API tests. The SQL files remain the source
of truth for the Supabase schema.
"""

from __future__ import annotations

import uuid

from django.db import models

from apps.core.models import TenantManager


class TenantOwned(models.Model):
    tenant = models.ForeignKey("core.Tenant", on_delete=models.CASCADE)
    objects = TenantManager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk:
            previous = type(self).objects.unscoped().filter(pk=self.pk).values_list("tenant_id", flat=True).first()
            if previous and str(previous) != str(self.tenant_id):
                raise PermissionError("tenant_id is immutable")
        super().save(*args, **kwargs)


class Donor(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    donor_type = models.CharField(max_length=20, default="institutional")
    country_code = models.CharField(max_length=2, blank=True, default="")
    contact_email = models.EmailField(blank=True, default="")
    created_by = models.ForeignKey("core.UserAccount", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "donors"
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="donors_tenant_name_key")]


class Project(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=250)
    description = models.TextField(blank=True, default="")
    donor = models.ForeignKey(Donor, null=True, blank=True, on_delete=models.SET_NULL, related_name="projects")
    manager = models.ForeignKey(
        "core.TenantMember", null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_projects"
    )
    sector = models.CharField(max_length=32, blank=True, default="")
    status = models.CharField(max_length=16, default="draft")
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    location_name = models.CharField(max_length=200, blank=True, default="")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_by = models.ForeignKey(
        "core.UserAccount", null=True, blank=True, on_delete=models.SET_NULL, related_name="projects_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "projects"
        constraints = [models.UniqueConstraint(fields=["tenant", "code"], name="projects_tenant_code_key")]


class Staff(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    member = models.ForeignKey("core.TenantMember", null=True, blank=True, on_delete=models.SET_NULL, related_name="staff_profile")
    full_name = models.CharField(max_length=150)
    position = models.CharField(max_length=120, blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    employment_type = models.CharField(max_length=20, default="staff")
    status = models.CharField(max_length=16, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "staff"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "member"],
                condition=models.Q(member__isnull=False),
                name="staff_one_per_member",
            )
        ]


class Activity(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="activities")
    code = models.CharField(max_length=40)
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, default="planned")
    planned_start = models.DateField(null=True, blank=True)
    planned_end = models.DateField(null=True, blank=True)
    actual_start = models.DateField(null=True, blank=True)
    actual_end = models.DateField(null=True, blank=True)
    responsible = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.SET_NULL, related_name="activities")
    indicator_unit = models.CharField(max_length=50, blank=True, default="")
    target_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    achieved_value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    progress_pct = models.PositiveSmallIntegerField(default=0)
    location_name = models.CharField(max_length=200, blank=True, default="")
    created_by = models.ForeignKey("core.UserAccount", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "activities"
        constraints = [models.UniqueConstraint(fields=["tenant", "project", "code"], name="activities_project_code_key")]


class Beneficiary(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=40)
    full_name = models.CharField(max_length=150)
    gender = models.CharField(max_length=16, default="undisclosed")
    birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
    household_size = models.PositiveSmallIntegerField(null=True, blank=True)
    phone = models.CharField(max_length=20, blank=True, default="")
    state_name = models.CharField(max_length=100, blank=True, default="")
    locality_name = models.CharField(max_length=100, blank=True, default="")
    community_name = models.CharField(max_length=150, blank=True, default="")
    displacement_status = models.CharField(max_length=16, blank=True, default="")
    consent_obtained = models.BooleanField(default=False)
    consent_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey("core.UserAccount", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "beneficiaries"
        constraints = [models.UniqueConstraint(fields=["tenant", "code"], name="beneficiaries_tenant_code_key")]


class ProjectBeneficiary(TenantOwned):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="enrollments")
    beneficiary = models.ForeignKey(Beneficiary, on_delete=models.CASCADE, related_name="enrollments")
    enrolled_on = models.DateField()
    status = models.CharField(max_length=16, default="enrolled")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "project_beneficiaries"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "project", "beneficiary"], name="project_beneficiaries_pk")
        ]


class ActivityBeneficiary(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    activity = models.ForeignKey(Activity, on_delete=models.CASCADE, related_name="services")
    beneficiary = models.ForeignKey(Beneficiary, on_delete=models.CASCADE, related_name="services")
    served_on = models.DateField()
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=1)
    notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey("core.UserAccount", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "activity_beneficiaries"


class Team(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.CASCADE, related_name="teams")
    name = models.CharField(max_length=120)
    lead = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.SET_NULL, related_name="led_teams")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "teams"
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="teams_tenant_name_key")]


class TeamMember(TenantOwned):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    staff = models.ForeignKey(Staff, on_delete=models.CASCADE, related_name="teams")
    role_in_team = models.CharField(max_length=16, default="member")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "team_members"
        constraints = [models.UniqueConstraint(fields=["tenant", "team", "staff"], name="team_members_pk")]


class Budget(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="budgets")
    name = models.CharField(max_length=150)
    currency = models.CharField(max_length=3, default="USD")
    status = models.CharField(max_length=16, default="draft")
    approved_by_id = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey("core.UserAccount", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "budgets"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "project"],
                condition=models.Q(status="active"),
                name="budgets_one_active_per_project",
            )
        ]


class BudgetLine(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="budget_lines")
    budget = models.ForeignKey(Budget, on_delete=models.CASCADE, related_name="lines")
    code = models.CharField(max_length=30)
    category = models.CharField(max_length=20)
    description = models.CharField(max_length=300)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "budget_lines"
        constraints = [models.UniqueConstraint(fields=["tenant", "budget", "code"], name="budget_lines_code_key")]


class Expense(TenantOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="expenses")
    budget_line = models.ForeignKey(BudgetLine, on_delete=models.PROTECT, related_name="expenses")
    activity = models.ForeignKey(Activity, null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses")
    receipt = models.ForeignKey("core.StoredFile", null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses")
    expense_date = models.DateField()
    description = models.CharField(max_length=300)
    vendor = models.CharField(max_length=200, blank=True, default="")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=6, default=1)
    amount_budget_ccy = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    status = models.CharField(max_length=16, default="draft")
    submitted_by_id = models.UUIDField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_by_id = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    created_by = models.ForeignKey("core.UserAccount", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "expenses"
