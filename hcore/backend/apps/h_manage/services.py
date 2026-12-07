"""H-Manage business rules. Tenant comes from the caller, never from the client body."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.models import RolePermission, StoredFile, TenantMember
from apps.core.services.audit import record
from apps.core.services.notifications import notify
from apps.core.services.tenants import current_subscription
from apps.h_manage.models import (
    Activity,
    ActivityBeneficiary,
    Beneficiary,
    Budget,
    BudgetLine,
    Donor,
    Expense,
    Project,
    ProjectBeneficiary,
    Staff,
    Team,
    TeamMember,
)
from shared.errors import HcoreError

CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_./-]{1,39}$")
LINE_CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_./-]{0,29}$")
SECTORS = {
    "food_security", "health", "wash", "education", "protection", "shelter",
    "livelihoods", "nutrition", "multi_sector", "other", "",
}
PROJECT_STATUS = {"draft", "active", "on_hold", "completed", "archived"}
ACTIVITY_STATUS = {"planned", "in_progress", "completed", "delayed", "cancelled"}
DONOR_TYPES = {"institutional", "un_agency", "government", "foundation", "private", "community", "other"}
GENDERS = {"female", "male", "other", "undisclosed"}
DISPLACEMENT = {"", "host", "idp", "refugee", "returnee", "other"}
EMPLOYMENT = {"staff", "volunteer", "consultant", "incentive_worker"}
LINE_CATEGORIES = {"personnel", "supplies", "travel", "equipment", "services", "operations", "indirect", "other"}
TEAM_ROLES = {"lead", "member"}


def _text(value, field, min_len, max_len, required=True):
    text = (value or "").strip()
    if not text and not required:
        return ""
    if not min_len <= len(text) <= max_len:
        raise HcoreError("VALIDATION", "validation", 400, field=field)
    return text


def _date(value, field):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError as exc:
        raise HcoreError("VALIDATION", "validation", 400, field=field) from exc


def _money(value, field, positive=False):
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception as exc:
        raise HcoreError("VALIDATION", "validation", 400, field=field) from exc
    if positive and amount <= 0:
        raise HcoreError("VALIDATION", "validation", 400, field=field)
    if amount < 0:
        raise HcoreError("VALIDATION", "validation", 400, field=field)
    return amount


def _code(value, field, pattern=CODE_RE):
    code = (value or "").strip()
    if not pattern.match(code):
        raise HcoreError("VALIDATION", "validation", 400, field=field)
    return code


def _dates_ok(start, end, field):
    if start and end and end < start:
        raise HcoreError("VALIDATION", "validation", 400, field=field)


def _owned(model, tenant, object_id, field="id"):
    if not object_id:
        return None
    row = model.objects.unscoped().filter(tenant=tenant, id=object_id).first()
    if row is None:
        raise HcoreError("NOT_FOUND", "not_found", 404, field=field)
    return row


def _audit(tenant, actor_id, action, table, record_id, old=None, new=None):
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action=action,
        table_name=table,
        record_id=record_id,
        old=old,
        new=new,
    )


def create_donor(*, tenant, actor_id, payload):
    name = _text(payload.get("name"), "name", 2, 200)
    donor_type = payload.get("donor_type") or "institutional"
    if donor_type not in DONOR_TYPES:
        raise HcoreError("VALIDATION", "validation", 400, field="donor_type")
    if Donor.objects.unscoped().filter(tenant=tenant, name=name).exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="name")
    country = (payload.get("country_code") or "").upper()
    if country and (len(country) != 2 or not country.isalpha()):
        raise HcoreError("VALIDATION", "validation", 400, field="country_code")
    row = Donor.objects.create(
        tenant=tenant,
        name=name,
        donor_type=donor_type,
        country_code=country,
        contact_email=(payload.get("contact_email") or "").strip(),
        created_by_id=actor_id,
    )
    _audit(tenant, actor_id, "INSERT", "donors", row.id, new={"name": name})
    return row


def update_donor(*, tenant, actor_id, donor_id, payload):
    row = _owned(Donor, tenant, donor_id)
    before = {"name": row.name}
    if "name" in payload:
        row.name = _text(payload.get("name"), "name", 2, 200)
    if "donor_type" in payload:
        if payload["donor_type"] not in DONOR_TYPES:
            raise HcoreError("VALIDATION", "validation", 400, field="donor_type")
        row.donor_type = payload["donor_type"]
    if "contact_email" in payload:
        row.contact_email = (payload.get("contact_email") or "").strip()
    row.save()
    _audit(tenant, actor_id, "UPDATE", "donors", row.id, old=before, new={"name": row.name})
    return row


def _check_project_limit(tenant, excluding_id=None):
    subscription = current_subscription(tenant.id)
    if subscription is None:
        raise HcoreError("PLAN_LIMIT", "plan_projects", 409)
    maximum = subscription.plan.max_projects
    if maximum is None:
        return
    rows = Project.objects.unscoped().filter(tenant=tenant).exclude(status="archived")
    if excluding_id:
        rows = rows.exclude(id=excluding_id)
    if rows.count() >= maximum:
        raise HcoreError("PLAN_LIMIT", "plan_projects", 409)


def create_project(*, tenant, actor_id, payload):
    status = payload.get("status") or "draft"
    if status not in PROJECT_STATUS:
        raise HcoreError("VALIDATION", "validation", 400, field="status")
    if status != "archived":
        _check_project_limit(tenant)
    code = _code(payload.get("code"), "code")
    if Project.objects.unscoped().filter(tenant=tenant, code=code).exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="code")
    start = _date(payload.get("start_date"), "start_date")
    end = _date(payload.get("end_date"), "end_date")
    _dates_ok(start, end, "end_date")
    sector = payload.get("sector") or ""
    if sector not in SECTORS:
        raise HcoreError("VALIDATION", "validation", 400, field="sector")
    donor = _owned(Donor, tenant, payload.get("donor_id"), "donor_id") if payload.get("donor_id") else None
    manager = None
    if payload.get("manager_member_id"):
        manager = TenantMember.objects.unscoped().filter(tenant=tenant, id=payload["manager_member_id"]).first()
        if manager is None:
            raise HcoreError("NOT_FOUND", "not_found", 404, field="manager_member_id")
    row = Project.objects.create(
        tenant=tenant,
        code=code,
        name=_text(payload.get("name"), "name", 2, 250),
        description=(payload.get("description") or "")[:4000],
        donor=donor,
        manager=manager,
        sector=sector,
        status=status,
        start_date=start,
        end_date=end,
        location_name=_text(payload.get("location_name"), "location_name", 0, 200, required=False),
        created_by_id=actor_id,
        archived_at=timezone.now() if status == "archived" else None,
    )
    _audit(tenant, actor_id, "INSERT", "projects", row.id, new={"code": code, "name": row.name, "status": status})
    return row


def update_project(*, tenant, actor_id, project_id, payload):
    row = _owned(Project, tenant, project_id)
    before = {"name": row.name, "status": row.status}
    if "name" in payload:
        row.name = _text(payload.get("name"), "name", 2, 250)
    if "description" in payload:
        row.description = (payload.get("description") or "")[:4000]
    if "start_date" in payload:
        row.start_date = _date(payload.get("start_date"), "start_date")
    if "end_date" in payload:
        row.end_date = _date(payload.get("end_date"), "end_date")
    _dates_ok(row.start_date, row.end_date, "end_date")
    if "sector" in payload:
        if (payload.get("sector") or "") not in SECTORS:
            raise HcoreError("VALIDATION", "validation", 400, field="sector")
        row.sector = payload.get("sector") or ""
    if "location_name" in payload:
        row.location_name = _text(payload.get("location_name"), "location_name", 0, 200, required=False)
    if "donor_id" in payload:
        row.donor = _owned(Donor, tenant, payload.get("donor_id"), "donor_id") if payload.get("donor_id") else None
    if "status" in payload:
        status = payload["status"]
        if status not in PROJECT_STATUS:
            raise HcoreError("VALIDATION", "validation", 400, field="status")
        if row.status == "archived" and status != "archived":
            _check_project_limit(tenant, excluding_id=row.id)
        if status == "archived":
            row.archived_at = row.archived_at or timezone.now()
        else:
            row.archived_at = None
        row.status = status
    row.save()
    _audit(tenant, actor_id, "UPDATE", "projects", row.id, old=before, new={"name": row.name, "status": row.status})
    return row


def create_activity(*, tenant, actor_id, project_id, payload):
    project = _owned(Project, tenant, project_id, "project_id")
    code = _code(payload.get("code"), "code")
    if Activity.objects.unscoped().filter(tenant=tenant, project=project, code=code).exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="code")
    start = _date(payload.get("planned_start"), "planned_start")
    end = _date(payload.get("planned_end"), "planned_end")
    _dates_ok(start, end, "planned_end")
    status = payload.get("status") or "planned"
    if status not in ACTIVITY_STATUS:
        raise HcoreError("VALIDATION", "validation", 400, field="status")
    progress = int(payload.get("progress_pct") or 0)
    if progress < 0 or progress > 100:
        raise HcoreError("VALIDATION", "validation", 400, field="progress_pct")
    responsible = _owned(Staff, tenant, payload.get("responsible_staff_id"), "responsible_staff_id") if payload.get("responsible_staff_id") else None
    row = Activity.objects.create(
        tenant=tenant,
        project=project,
        code=code,
        title=_text(payload.get("title"), "title", 2, 250),
        description=(payload.get("description") or "")[:4000],
        status=status,
        planned_start=start,
        planned_end=end,
        responsible=responsible,
        indicator_unit=_text(payload.get("indicator_unit"), "indicator_unit", 0, 50, required=False),
        progress_pct=progress,
        created_by_id=actor_id,
    )
    _audit(tenant, actor_id, "INSERT", "activities", row.id, new={"code": code, "project": project.code})
    return row


def update_activity(*, tenant, actor_id, activity_id, payload):
    row = _owned(Activity, tenant, activity_id)
    if "title" in payload:
        row.title = _text(payload.get("title"), "title", 2, 250)
    if "status" in payload:
        if payload["status"] not in ACTIVITY_STATUS:
            raise HcoreError("VALIDATION", "validation", 400, field="status")
        row.status = payload["status"]
    if "progress_pct" in payload:
        progress = int(payload["progress_pct"])
        if progress < 0 or progress > 100:
            raise HcoreError("VALIDATION", "validation", 400, field="progress_pct")
        row.progress_pct = progress
    if "achieved_value" in payload:
        row.achieved_value = _money(payload.get("achieved_value") or 0, "achieved_value")
    if "planned_start" in payload:
        row.planned_start = _date(payload.get("planned_start"), "planned_start")
    if "planned_end" in payload:
        row.planned_end = _date(payload.get("planned_end"), "planned_end")
    _dates_ok(row.planned_start, row.planned_end, "planned_end")
    if "actual_start" in payload:
        row.actual_start = _date(payload.get("actual_start"), "actual_start")
    if "actual_end" in payload:
        row.actual_end = _date(payload.get("actual_end"), "actual_end")
    _dates_ok(row.actual_start, row.actual_end, "actual_end")
    # A planned activity whose end date has passed is marked delayed for the dashboard.
    if row.status in {"planned", "in_progress"} and row.planned_end and row.planned_end < timezone.localdate():
        row.status = "delayed"
    row.save()
    _audit(tenant, actor_id, "UPDATE", "activities", row.id, new={"status": row.status, "progress_pct": row.progress_pct})
    return row


def create_beneficiary(*, tenant, actor_id, payload):
    code = _code(payload.get("code"), "code")
    if Beneficiary.objects.unscoped().filter(tenant=tenant, code=code).exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="code")
    consent = bool(payload.get("consent_obtained"))
    consent_date = _date(payload.get("consent_date"), "consent_date")
    if consent and consent_date is None:
        raise HcoreError("VALIDATION", "consent", 400, field="consent_date")
    gender = payload.get("gender") or "undisclosed"
    if gender not in GENDERS:
        raise HcoreError("VALIDATION", "validation", 400, field="gender")
    displacement = payload.get("displacement_status") or ""
    if displacement not in DISPLACEMENT:
        raise HcoreError("VALIDATION", "validation", 400, field="displacement_status")
    birth_year = payload.get("birth_year") or None
    if birth_year not in (None, ""):
        try:
            birth_year = int(birth_year)
        except (TypeError, ValueError) as exc:
            raise HcoreError("VALIDATION", "validation", 400, field="birth_year") from exc
        if birth_year < 1900 or birth_year > 2100:
            raise HcoreError("VALIDATION", "validation", 400, field="birth_year")
    else:
        birth_year = None
    row = Beneficiary.objects.create(
        tenant=tenant,
        code=code,
        full_name=_text(payload.get("full_name"), "full_name", 2, 150),
        gender=gender,
        birth_year=birth_year,
        state_name=_text(payload.get("state_name"), "state_name", 0, 100, required=False),
        locality_name=_text(payload.get("locality_name"), "locality_name", 0, 100, required=False),
        displacement_status=displacement,
        consent_obtained=consent,
        consent_date=consent_date,
        created_by_id=actor_id,
    )
    _audit(tenant, actor_id, "INSERT", "beneficiaries", row.id, new={"code": code})
    return row


def enroll_beneficiary(*, tenant, actor_id, project_id, beneficiary_id):
    project = _owned(Project, tenant, project_id, "project_id")
    beneficiary = _owned(Beneficiary, tenant, beneficiary_id, "beneficiary_id")
    row, created = ProjectBeneficiary.objects.unscoped().get_or_create(
        tenant=tenant,
        project=project,
        beneficiary=beneficiary,
        defaults={"enrolled_on": timezone.localdate(), "status": "enrolled"},
    )
    if created:
        _audit(tenant, actor_id, "INSERT", "project_beneficiaries", row.id, new={"project": project.code, "beneficiary": beneficiary.code})
    return row


def record_service(*, tenant, actor_id, activity_id, payload):
    activity = _owned(Activity, tenant, activity_id, "activity_id")
    beneficiary = _owned(Beneficiary, tenant, payload.get("beneficiary_id"), "beneficiary_id")
    enrolled = ProjectBeneficiary.objects.unscoped().filter(
        tenant=tenant, project_id=activity.project_id, beneficiary=beneficiary, status="enrolled"
    ).exists()
    if not enrolled:
        raise HcoreError("VALIDATION", "enroll", 400, field="beneficiary_id")
    quantity = _money(payload.get("quantity") or 1, "quantity", positive=True)
    row = ActivityBeneficiary.objects.create(
        tenant=tenant,
        project_id=activity.project_id,
        activity=activity,
        beneficiary=beneficiary,
        served_on=_date(payload.get("served_on"), "served_on") or timezone.localdate(),
        quantity=quantity,
        notes=(payload.get("notes") or "")[:1000],
        created_by_id=actor_id,
    )
    _audit(tenant, actor_id, "INSERT", "activity_beneficiaries", row.id, new={"activity": activity.code, "beneficiary": beneficiary.code})
    return row


def create_staff(*, tenant, actor_id, payload):
    employment = payload.get("employment_type") or "staff"
    if employment not in EMPLOYMENT:
        raise HcoreError("VALIDATION", "validation", 400, field="employment_type")
    member = None
    if payload.get("member_id"):
        member = TenantMember.objects.unscoped().filter(tenant=tenant, id=payload["member_id"]).first()
        if member is None:
            raise HcoreError("NOT_FOUND", "not_found", 404, field="member_id")
        if Staff.objects.unscoped().filter(tenant=tenant, member=member).exists():
            raise HcoreError("CONFLICT", "conflict", 409, field="member_id")
    row = Staff.objects.create(
        tenant=tenant,
        member=member,
        full_name=_text(payload.get("full_name"), "full_name", 2, 150),
        position=_text(payload.get("position"), "position", 0, 120, required=False),
        phone=(payload.get("phone") or "")[:20],
        employment_type=employment,
    )
    _audit(tenant, actor_id, "INSERT", "staff", row.id, new={"full_name": row.full_name})
    return row


def create_team(*, tenant, actor_id, payload):
    name = _text(payload.get("name"), "name", 2, 120)
    if Team.objects.unscoped().filter(tenant=tenant, name=name).exists():
        raise HcoreError("CONFLICT", "conflict", 409, field="name")
    project = _owned(Project, tenant, payload.get("project_id"), "project_id") if payload.get("project_id") else None
    lead = _owned(Staff, tenant, payload.get("lead_staff_id"), "lead_staff_id") if payload.get("lead_staff_id") else None
    row = Team.objects.create(tenant=tenant, name=name, project=project, lead=lead)
    _audit(tenant, actor_id, "INSERT", "teams", row.id, new={"name": name})
    return row


def add_team_member(*, tenant, actor_id, team_id, staff_id, role_in_team="member"):
    team = _owned(Team, tenant, team_id)
    staff = _owned(Staff, tenant, staff_id, "staff_id")
    if role_in_team not in TEAM_ROLES:
        raise HcoreError("VALIDATION", "validation", 400, field="role_in_team")
    row, created = TeamMember.objects.unscoped().get_or_create(
        tenant=tenant, team=team, staff=staff, defaults={"role_in_team": role_in_team}
    )
    if created:
        _audit(tenant, actor_id, "INSERT", "team_members", row.id, new={"team": team.name, "staff": staff.full_name})
    return row


def create_budget(*, tenant, actor_id, payload):
    project = _owned(Project, tenant, payload.get("project_id"), "project_id")
    currency = (payload.get("currency") or "USD").upper()
    if len(currency) != 3 or not currency.isalpha():
        raise HcoreError("VALIDATION", "validation", 400, field="currency")
    row = Budget.objects.create(
        tenant=tenant,
        project=project,
        name=_text(payload.get("name"), "name", 2, 150),
        currency=currency,
        status="draft",
        created_by_id=actor_id,
    )
    _audit(tenant, actor_id, "INSERT", "budgets", row.id, new={"project": project.code, "name": row.name})
    return row


def add_budget_line(*, tenant, actor_id, budget_id, payload):
    budget = _owned(Budget, tenant, budget_id)
    if budget.status == "closed":
        raise HcoreError("CONFLICT", "closed", 409)
    category = payload.get("category") or ""
    if category not in LINE_CATEGORIES:
        raise HcoreError("VALIDATION", "validation", 400, field="category")
    code = _code(payload.get("code"), "code", LINE_CODE_RE)
    row = BudgetLine.objects.create(
        tenant=tenant,
        project_id=budget.project_id,
        budget=budget,
        code=code,
        category=category,
        description=_text(payload.get("description"), "description", 2, 300),
        amount=_money(payload.get("amount"), "amount"),
    )
    _audit(tenant, actor_id, "INSERT", "budget_lines", row.id, new={"code": code, "amount": str(row.amount)})
    return row


@transaction.atomic
def activate_budget(*, tenant, actor_id, budget_id):
    budget = _owned(Budget, tenant, budget_id)
    if budget.status == "closed":
        raise HcoreError("CONFLICT", "closed", 409)
    if budget.status == "active":
        return budget
    if Budget.objects.unscoped().filter(tenant=tenant, project_id=budget.project_id, status="active").exclude(id=budget.id).exists():
        raise HcoreError("CONFLICT", "conflict", 409)
    budget.status = "active"
    budget.approved_by_id = actor_id
    budget.approved_at = timezone.now()
    budget.save()
    _audit(tenant, actor_id, "APPROVE", "budgets", budget.id, new={"status": "active"})
    return budget


def _has_approve(tenant, actor_id):
    member = TenantMember.objects.unscoped().filter(tenant=tenant, user_id=actor_id, status="active").first()
    if member is None:
        return False
    return RolePermission.objects.unscoped().filter(
        tenant=tenant, role_id=member.role_id, permission_id="expenses.approve"
    ).exists()


def _notify_approvers(tenant, actor_id, title, body, entity_id):
    members = TenantMember.objects.unscoped().filter(tenant=tenant, status="active").exclude(user_id=actor_id)
    for member in members:
        if RolePermission.objects.unscoped().filter(
            tenant=tenant, role_id=member.role_id, permission_id="expenses.approve"
        ).exists():
            notify(
                tenant=tenant,
                recipient_id=member.user_id,
                type="expense_submitted",
                title=title,
                body=body,
                entity_table="expenses",
                entity_id=entity_id,
            )


def create_expense(*, tenant, actor_id, payload):
    project = _owned(Project, tenant, payload.get("project_id"), "project_id")
    line = _owned(BudgetLine, tenant, payload.get("budget_line_id"), "budget_line_id")
    if line.project_id != project.id:
        raise HcoreError("VALIDATION", "validation", 400, field="budget_line_id")
    activity = None
    if payload.get("activity_id"):
        activity = _owned(Activity, tenant, payload["activity_id"], "activity_id")
        if activity.project_id != project.id:
            raise HcoreError("VALIDATION", "validation", 400, field="activity_id")
    receipt = None
    if payload.get("receipt_file_id"):
        receipt = StoredFile.objects.unscoped().filter(tenant=tenant, id=payload["receipt_file_id"]).first()
        if receipt is None:
            raise HcoreError("NOT_FOUND", "not_found", 404, field="receipt_file_id")
    status = payload.get("status") or "draft"
    if status not in {"draft", "submitted"}:
        raise HcoreError("VALIDATION", "transition", 400, field="status")
    amount = _money(payload.get("amount"), "amount", positive=True)
    rate = _money(payload.get("exchange_rate") or 1, "exchange_rate", positive=True)
    row = Expense(
        tenant=tenant,
        project=project,
        budget_line=line,
        activity=activity,
        receipt=receipt,
        expense_date=_date(payload.get("expense_date"), "expense_date") or timezone.localdate(),
        description=_text(payload.get("description"), "description", 2, 300),
        vendor=_text(payload.get("vendor"), "vendor", 0, 200, required=False),
        amount=amount,
        currency=(payload.get("currency") or "USD").upper(),
        exchange_rate=rate,
        amount_budget_ccy=(amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        status=status,
        created_by_id=actor_id,
    )
    if status == "submitted":
        row.submitted_by_id = actor_id
        row.submitted_at = timezone.now()
    row.save()
    _audit(tenant, actor_id, "INSERT", "expenses", row.id, new={"amount": str(amount), "status": status})
    if status == "submitted":
        _notify_approvers(tenant, actor_id, "مصروف مقدَّم", row.description, row.id)
    return row


def _editable(expense):
    if expense.status == "approved":
        raise HcoreError("CONFLICT", "immutable", 409)
    if expense.status == "submitted":
        raise HcoreError("CONFLICT", "transition", 409)


def update_expense(*, tenant, actor_id, expense_id, payload):
    row = _owned(Expense, tenant, expense_id)
    _editable(row)
    if "description" in payload:
        row.description = _text(payload.get("description"), "description", 2, 300)
    if "amount" in payload:
        row.amount = _money(payload.get("amount"), "amount", positive=True)
    if "exchange_rate" in payload:
        row.exchange_rate = _money(payload.get("exchange_rate"), "exchange_rate", positive=True)
    row.amount_budget_ccy = (row.amount * row.exchange_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    row.approved_by_id = None
    row.approved_at = None
    row.save()
    _audit(tenant, actor_id, "UPDATE", "expenses", row.id, new={"amount": str(row.amount), "status": row.status})
    return row


def submit_expense(*, tenant, actor_id, expense_id):
    row = _owned(Expense, tenant, expense_id)
    if row.status == "approved":
        raise HcoreError("CONFLICT", "immutable", 409)
    if row.status not in {"draft", "rejected"}:
        raise HcoreError("CONFLICT", "transition", 409)
    row.status = "submitted"
    row.submitted_by_id = actor_id
    row.submitted_at = timezone.now()
    row.rejection_reason = ""
    row.approved_by_id = None
    row.approved_at = None
    row.save()
    _audit(tenant, actor_id, "UPDATE", "expenses", row.id, new={"status": "submitted"})
    _notify_approvers(tenant, actor_id, "مصروف مقدَّم", row.description, row.id)
    return row


def decide_expense(*, tenant, actor_id, expense_id, approve: bool, reason=""):
    row = _owned(Expense, tenant, expense_id)
    if row.status == "approved":
        raise HcoreError("CONFLICT", "immutable", 409)
    if row.status != "submitted":
        raise HcoreError("CONFLICT", "transition", 409)
    if not _has_approve(tenant, actor_id):
        raise HcoreError("PERMISSION_DENIED", "permission", 403)
    if row.submitted_by_id and str(row.submitted_by_id) == str(actor_id):
        raise HcoreError("PERMISSION_DENIED", "sod", 403)
    if approve:
        row.status = "approved"
        row.approved_by_id = actor_id
        row.approved_at = timezone.now()
        action = "APPROVE"
    else:
        if not (reason or "").strip():
            raise HcoreError("VALIDATION", "validation", 400, field="rejection_reason")
        row.status = "rejected"
        row.rejection_reason = reason.strip()[:1000]
        row.approved_by_id = None
        row.approved_at = None
        action = "REJECT"
    row.save()
    _audit(tenant, actor_id, action, "expenses", row.id, new={"status": row.status})
    if row.submitted_by_id:
        notify(
            tenant=tenant,
            recipient_id=row.submitted_by_id,
            type="expense_decided",
            title="تم البت في المصروف",
            body=row.description,
            entity_table="expenses",
            entity_id=row.id,
        )
    return row


def dashboard(*, tenant, permissions):
    projects = Project.objects.all()
    active = projects.filter(status="active").count()
    delayed = Activity.objects.filter(status="delayed").count() if "activities.read" in permissions else None
    beneficiaries = Beneficiary.objects.count() if "beneficiaries.read" in permissions else None
    spent = None
    budgeted = None
    if "budgets.read" in permissions or "expenses.read" in permissions:
        budgeted = BudgetLine.objects.filter(budget__status="active").aggregate(total=Sum("amount"))["total"] or Decimal("0")
        spent = Expense.objects.filter(status="approved").aggregate(total=Sum("amount_budget_ccy"))["total"] or Decimal("0")
    attention = []
    if "activities.read" in permissions:
        for row in Activity.objects.filter(status="delayed").select_related("project").order_by("planned_end")[:8]:
            attention.append({
                "id": str(row.id),
                "code": row.code,
                "title": row.title,
                "project_code": row.project.code,
                "planned_end": row.planned_end.isoformat() if row.planned_end else None,
            })
    pending = []
    if "expenses.approve" in permissions:
        for row in Expense.objects.filter(status="submitted").select_related("project")[:8]:
            pending.append({
                "id": str(row.id),
                "description": row.description,
                "amount": str(row.amount),
                "currency": row.currency,
                "project_code": row.project.code,
            })
    return {
        "active_projects": active,
        "delayed_activities": delayed,
        "beneficiaries": beneficiaries,
        "budgeted": str(budgeted) if budgeted is not None else None,
        "spent_approved": str(spent) if spent is not None else None,
        "activities_needing_attention": attention,
        "pending_expenses": pending,
    }


def _money_text(value):
    return format(Decimal(value or 0).quantize(Decimal("0.01")), "f")


def budget_summary(tenant, project_id):
    project = _owned(Project, tenant, project_id, "project_id")
    lines = []
    for line in BudgetLine.objects.unscoped().filter(tenant=tenant, project=project).select_related("budget"):
        approved = Expense.objects.unscoped().filter(
            tenant=tenant, budget_line=line, status="approved"
        ).aggregate(total=Sum("amount_budget_ccy"))["total"] or Decimal("0")
        pending = Expense.objects.unscoped().filter(
            tenant=tenant, budget_line=line, status="submitted"
        ).aggregate(total=Sum("amount_budget_ccy"))["total"] or Decimal("0")
        lines.append({
            "id": str(line.id),
            "budget_id": str(line.budget_id),
            "budget_status": line.budget.status,
            "code": line.code,
            "category": line.category,
            "description": line.description,
            "budgeted": _money_text(line.amount),
            "spent_approved": _money_text(approved),
            "pending": _money_text(pending),
            "remaining": _money_text(line.amount - approved),
        })
    return lines
