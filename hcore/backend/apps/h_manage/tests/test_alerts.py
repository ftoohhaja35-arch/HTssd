"""Rule alerts and the emergency snapshot. No model, no automatic decision."""

from datetime import timedelta

from django.utils import timezone
import pytest

from apps.core.tests.conftest import add_member, as_tenant, login
from apps.h_manage.models import Expense
from apps.h_manage.reports import _prepare


def _owner(api, world):
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)


@pytest.mark.django_db
def test_rules_explain_overrun_delay_and_missing_dates_without_changing_data(api, world):
    _owner(api, world)
    project = api.post(
        "/api/v1/manage/projects/",
        {"code": "AL-1", "name": "تنبيه", "status": "active"},
        format="json",
    ).json()
    budget = api.post("/api/v1/manage/budgets/", {"project_id": project["id"], "name": "Main"}, format="json")
    assert budget.status_code == 201, budget.content
    budget = budget.json()
    line = api.post(
        f"/api/v1/manage/budgets/{budget['id']}/lines/",
        {"code": "L1", "category": "supplies", "description": "Items", "amount": "100"},
        format="json",
    ).json()
    api.post(f"/api/v1/manage/budgets/{budget['id']}/activate/")
    yesterday = (timezone.localdate() - timedelta(days=2)).isoformat()
    activity = api.post(
        f"/api/v1/manage/projects/{project['id']}/activities/",
        {"code": "LATE", "title": "Late round", "planned_end": yesterday, "status": "planned"},
        format="json",
    )
    assert activity.status_code == 201, activity.content
    finance, _member = add_member(world.tenant_a, "fin.alert@hcore.test", "مالي", "finance_officer")
    field, _field = add_member(world.tenant_a, "field.alert@hcore.test", "ميداني", "field_officer")
    login(api, field.email)
    as_tenant(api, world.tenant_a.id)
    expense = api.post(
        "/api/v1/manage/expenses/",
        {
            "project_id": project["id"],
            "budget_line_id": line["id"],
            "description": "Over",
            "amount": "150",
            "expense_date": timezone.localdate().isoformat(),
            "status": "submitted",
        },
        format="json",
    )
    assert expense.status_code == 201, expense.content
    login(api, finance.email)
    as_tenant(api, world.tenant_a.id)
    approved = api.post(f"/api/v1/manage/expenses/{expense.json()['id']}/approve/")
    assert approved.status_code == 200, approved.content
    before = Expense.objects.unscoped().get(id=expense.json()["id"]).status

    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    payload = api.get("/api/v1/manage/alerts/")
    assert payload.status_code == 200, payload.content
    rules = {row["rule_id"] for row in payload.json()["results"]}
    assert "BUDGET_OVERRUN" in rules
    assert "PROJECT_DELAY" in rules
    assert "DATA_QUALITY" in rules
    overrun = next(row for row in payload.json()["results"] if row["rule_id"] == "BUDGET_OVERRUN")
    assert overrun["requires_human_review"] is True
    assert overrun["auto_action"] == "none"
    assert overrun["evidence"]["spent_approved"] == "150.00"
    assert overrun["explanation_en"]
    assert Expense.objects.unscoped().get(id=expense.json()["id"]).status == before == "approved"

    login(api, world.owner_b.email)
    as_tenant(api, world.tenant_b.id)
    other = api.get("/api/v1/manage/alerts/")
    assert other.status_code == 200
    blob = other.content.decode()
    assert "AL-1" not in blob
    assert "LATE" not in blob


@pytest.mark.django_db
def test_beneficiary_alert_hides_the_name_and_pdf_is_a_review_copy(api, world):
    _owner(api, world)
    created = api.post(
        "/api/v1/manage/beneficiaries/",
        {"code": "BEN-Q", "full_name": "اسم سري للتنبيه", "consent_obtained": True, "consent_date": "2026-05-01"},
        format="json",
    )
    assert created.status_code == 201, created.content
    viewer, _member = add_member(world.tenant_a, "view.alert@hcore.test", "مستعرض", "viewer")
    login(api, viewer.email)
    as_tenant(api, world.tenant_a.id)
    listing = api.get("/api/v1/manage/alerts/")
    assert listing.status_code == 200
    assert "اسم سري للتنبيه" not in listing.content.decode()
    pdf = api.get("/api/v1/manage/emergency-report.pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert b"Powered by HTS" in pdf.content
    assert b"human review required" in pdf.content
    assert "اسم سري للتنبيه".encode() not in pdf.content


@pytest.mark.django_db
def test_emergency_pdf_draws_latin_digits_and_arabic(api, world):
    """Latin used to vanish because the whole page was Noto Sans Arabic, which has no Latin letters."""
    _owner(api, world)
    created = api.post(
        "/api/v1/manage/projects/",
        {"code": "WASH-01", "name": "المياه في القضارف", "status": "active"},
        format="json",
    )
    assert created.status_code == 201, created.content
    pdf = api.get("/api/v1/manage/emergency-report.pdf")
    assert pdf.status_code == 200
    assert b"NotoSans-Bold" in pdf.content
    assert b"NotoSansArabic" in pdf.content
    # These strings are in the page content, not only in metadata. Missing glyphs were stored as nulls.
    assert b"(Emergency snapshot" in pdf.content
    assert b"human review required)" in pdf.content
    assert b"(Active projects: 1" in pdf.content
    assert b"(WASH-01" in pdf.content
    assert b"(H-CORE)" in pdf.content
    assert b"(Powered by HTS" in pdf.content
    shaped = _prepare("المياه في القضارف")
    assert any("\u0600" <= ch <= "\u06FF" or "\uFE70" <= ch <= "\uFEFF" for ch in shaped)
    for ch in shaped:
        if ord(ch) > 255:
            assert f"<{ord(ch):04X}>".encode() in pdf.content
