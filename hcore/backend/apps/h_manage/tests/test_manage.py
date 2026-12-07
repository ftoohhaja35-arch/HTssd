"""H-Manage acceptance: workflows plus cross-tenant denial for every entity."""

from django.core.files.uploadedfile import SimpleUploadedFile
import pytest

from apps.core.tests.conftest import PASSWORD, add_member, as_tenant, login

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def _auth(api, world, who="a"):
    user = world.owner_a if who == "a" else world.owner_b
    tenant = world.tenant_a if who == "a" else world.tenant_b
    login(api, user.email)
    as_tenant(api, tenant.id)
    return tenant


@pytest.mark.django_db
def test_cross_tenant_isolation_for_every_hmanage_entity(api, world):
    _auth(api, world, "a")
    donor = api.post("/api/v1/manage/donors/", {"name": "Donor A"}, format="json")
    assert donor.status_code == 201, donor.content
    project = api.post(
        "/api/v1/manage/projects/",
        {"code": "PA-001", "name": "Food Basket Nyala", "donor_id": donor.json()["id"], "status": "active", "start_date": "2026-01-01", "end_date": "2026-12-31"},
        format="json",
    )
    assert project.status_code == 201, project.content
    project_id = project.json()["id"]
    activity = api.post(f"/api/v1/manage/projects/{project_id}/activities/", {"code": "A1", "title": "Distribution round"}, format="json")
    assert activity.status_code == 201, activity.content
    beneficiary = api.post(
        "/api/v1/manage/beneficiaries/",
        {"code": "BEN-A-1", "full_name": "مستفيد أ", "consent_obtained": True, "consent_date": "2026-11-01"},
        format="json",
    )
    assert beneficiary.status_code == 201, beneficiary.content
    enrolled = api.post(
        f"/api/v1/manage/projects/{project_id}/enrollments/",
        {"beneficiary_id": beneficiary.json()["id"]},
        format="json",
    )
    assert enrolled.status_code == 201, enrolled.content
    service = api.post(
        f"/api/v1/manage/activities/{activity.json()['id']}/services/",
        {"beneficiary_id": beneficiary.json()["id"], "quantity": "1"},
        format="json",
    )
    assert service.status_code == 201, service.content
    staff = api.post("/api/v1/manage/staff/", {"full_name": "فاطمة ميدان", "employment_type": "staff"}, format="json")
    assert staff.status_code == 201, staff.content
    team = api.post("/api/v1/manage/teams/", {"name": "فريق نيالا", "project_id": project_id, "lead_staff_id": staff.json()["id"]}, format="json")
    assert team.status_code == 201, team.content
    budget = api.post("/api/v1/manage/budgets/", {"project_id": project_id, "name": "Budget 2026", "currency": "USD"}, format="json")
    assert budget.status_code == 201, budget.content
    line = api.post(
        f"/api/v1/manage/budgets/{budget.json()['id']}/lines/",
        {"code": "BL1", "category": "supplies", "description": "Food items", "amount": "10000"},
        format="json",
    )
    assert line.status_code == 201, line.content
    expense = api.post(
        "/api/v1/manage/expenses/",
        {
            "project_id": project_id,
            "budget_line_id": line.json()["id"],
            "description": "Flour sacks",
            "amount": "100",
            "expense_date": "2026-06-01",
        },
        format="json",
    )
    assert expense.status_code == 201, expense.content
    uploaded = api.post(
        f"/api/v1/manage/projects/{project_id}/documents/",
        {"file": SimpleUploadedFile("note.pdf", PDF, content_type="application/pdf"), "category": "report"},
        format="multipart",
    )
    assert uploaded.status_code == 201, uploaded.content

    owned = {
        "donors": donor.json()["id"],
        "projects": project_id,
        "staff": staff.json()["id"],
        "expenses": expense.json()["id"],
    }
    _auth(api, world, "b")
    assert api.get("/api/v1/manage/donors/").json()["results"] == []
    assert api.get("/api/v1/manage/projects/").json()["results"] == []
    assert api.get("/api/v1/manage/beneficiaries/").json()["results"] == []
    assert api.get("/api/v1/manage/staff/").json()["results"] == []
    assert api.get("/api/v1/manage/teams/").json()["results"] == []
    assert api.get("/api/v1/manage/budgets/").json()["results"] == []
    assert api.get("/api/v1/manage/expenses/").json()["results"] == []
    assert api.get(f"/api/v1/manage/projects/{project_id}/activities/").status_code == 404
    assert api.get(f"/api/v1/manage/projects/{project_id}/documents/").status_code == 404
    assert api.get(f"/api/v1/manage/projects/{project_id}/donor-report.pdf").status_code == 404
    for kind, object_id in owned.items():
        assert api.get(f"/api/v1/manage/{kind}/{object_id}/").status_code in {404, 405}
    token = api._credentials["HTTP_AUTHORIZATION"]
    api.credentials(HTTP_AUTHORIZATION=token, HTTP_X_TENANT_ID=str(world.tenant_a.id))
    stolen = api.post("/api/v1/manage/projects/", {"code": "HACK", "name": "Injected"}, format="json")
    assert stolen.status_code == 403
    # A client-supplied tenant id cannot move the new row.
    _auth(api, world, "b")
    created = api.post(
        "/api/v1/manage/projects/",
        {"code": "PB-001", "name": "Health Darfur", "tenant_id": str(world.tenant_a.id), "status": "active"},
        format="json",
    )
    assert created.status_code == 201, created.content
    _auth(api, world, "a")
    codes = [row["code"] for row in api.get("/api/v1/manage/projects/").json()["results"]]
    assert "PB-001" not in codes
    assert "PA-001" in codes


@pytest.mark.django_db
def test_project_rules_plan_limit_dates_and_links(api, world):
    _auth(api, world, "a")
    for index in range(3):
        created = api.post(
            "/api/v1/manage/projects/",
            {"code": f"P{index}", "name": f"Project {index}", "status": "active"},
            format="json",
        )
        assert created.status_code == 201, created.content
    blocked = api.post("/api/v1/manage/projects/", {"code": "P9", "name": "Fourth", "status": "active"}, format="json")
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "PLAN_LIMIT"
    bad_dates = api.post(
        "/api/v1/manage/projects/",
        {"code": "PD", "name": "Dates", "start_date": "2026-12-01", "end_date": "2026-01-01", "status": "archived"},
        format="json",
    )
    assert bad_dates.status_code == 400
    no_consent = api.post(
        "/api/v1/manage/beneficiaries/",
        {"code": "BEN-X", "full_name": "بدون موافقة", "consent_obtained": True},
        format="json",
    )
    assert no_consent.status_code == 400
    first = api.get("/api/v1/manage/projects/").json()["results"][0]["id"]
    other = api.post("/api/v1/manage/projects/", {"code": "PX", "name": "Archived extra", "status": "archived"}, format="json")
    assert other.status_code == 201
    activity = api.post(f"/api/v1/manage/projects/{first}/activities/", {"code": "A1", "title": "Visit"}, format="json")
    assert activity.status_code == 201
    # Service without enrollment is rejected.
    person = api.post(
        "/api/v1/manage/beneficiaries/",
        {"code": "BEN-Y", "full_name": "غير مسجل", "consent_obtained": False},
        format="json",
    )
    denied = api.post(
        f"/api/v1/manage/activities/{activity.json()['id']}/services/",
        {"beneficiary_id": person.json()["id"]},
        format="json",
    )
    assert denied.status_code == 400
    # Same code can exist in the other organization.
    _auth(api, world, "b")
    again = api.post("/api/v1/manage/projects/", {"code": "P0", "name": "Same code elsewhere", "status": "active"}, format="json")
    assert again.status_code == 201, again.content


@pytest.mark.django_db
def test_budget_expense_workflow_and_separation_of_duties(api, world):
    _auth(api, world, "a")
    project = api.post("/api/v1/manage/projects/", {"code": "PF", "name": "Finance", "status": "active"}, format="json").json()
    other = api.post("/api/v1/manage/projects/", {"code": "PG", "name": "Other", "status": "active"}, format="json").json()
    budget = api.post("/api/v1/manage/budgets/", {"project_id": project["id"], "name": "Main"}, format="json").json()
    other_budget = api.post("/api/v1/manage/budgets/", {"project_id": other["id"], "name": "Other budget"}, format="json").json()
    line = api.post(
        f"/api/v1/manage/budgets/{budget['id']}/lines/",
        {"code": "L1", "category": "supplies", "description": "Items", "amount": "500"},
        format="json",
    ).json()
    other_line = api.post(
        f"/api/v1/manage/budgets/{other_budget['id']}/lines/",
        {"code": "L2", "category": "supplies", "description": "Other items", "amount": "100"},
        format="json",
    ).json()
    crossed = api.post(
        "/api/v1/manage/expenses/",
        {"project_id": project["id"], "budget_line_id": other_line["id"], "description": "Wrong line", "amount": "10", "expense_date": "2026-06-01"},
        format="json",
    )
    assert crossed.status_code == 400
    activated = api.post(f"/api/v1/manage/budgets/{budget['id']}/activate/")
    assert activated.status_code == 200, activated.content
    second = api.post("/api/v1/manage/budgets/", {"project_id": project["id"], "name": "Second"}, format="json").json()
    conflict = api.post(f"/api/v1/manage/budgets/{second['id']}/activate/")
    assert conflict.status_code == 409
    field, _member = add_member(world.tenant_a, "field.m@hcore.test", "ميداني", "field_officer")
    finance, _fm = add_member(world.tenant_a, "finance.m@hcore.test", "مالي", "finance_officer")
    login(api, field.email, PASSWORD)
    as_tenant(api, world.tenant_a.id)
    expense = api.post(
        "/api/v1/manage/expenses/",
        {"project_id": project["id"], "budget_line_id": line["id"], "description": "Transport", "amount": "25", "expense_date": "2026-06-02", "status": "submitted"},
        format="json",
    )
    assert expense.status_code == 201, expense.content
    cannot = api.post(f"/api/v1/manage/expenses/{expense.json()['id']}/approve/")
    assert cannot.status_code == 403
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    own = api.post(
        "/api/v1/manage/expenses/",
        {"project_id": project["id"], "budget_line_id": line["id"], "description": "Owner spend", "amount": "15", "expense_date": "2026-06-03", "status": "submitted"},
        format="json",
    )
    assert own.status_code == 201
    sod = api.post(f"/api/v1/manage/expenses/{own.json()['id']}/approve/")
    assert sod.status_code == 403
    assert sod.json()["error"]["code"] == "PERMISSION_DENIED"
    login(api, finance.email)
    as_tenant(api, world.tenant_a.id)
    no_reason = api.post(f"/api/v1/manage/expenses/{expense.json()['id']}/reject/", {}, format="json")
    assert no_reason.status_code == 400
    approved = api.post(f"/api/v1/manage/expenses/{expense.json()['id']}/approve/")
    assert approved.status_code == 200, approved.content
    assert approved.json()["approved_by_id"]
    locked = api.patch(f"/api/v1/manage/expenses/{expense.json()['id']}/", {"amount": "1"}, format="json")
    assert locked.status_code == 409
    summary = api.get(f"/api/v1/manage/projects/{project['id']}/budget-summary/")
    assert summary.status_code == 200
    matched = [row for row in summary.json()["results"] if row["code"] == "L1"][0]
    assert matched["spent_approved"] == "25.00"


@pytest.mark.django_db
def test_rbac_hides_beneficiaries_and_exports_do_not_leak_names(api, world):
    _auth(api, world, "a")
    project = api.post("/api/v1/manage/projects/", {"code": "PR", "name": "Report", "status": "active"}, format="json").json()
    api.post("/api/v1/manage/projects/{}/activities/".format(project["id"]), {"code": "A1", "title": "Training"}, format="json")
    api.post(
        "/api/v1/manage/beneficiaries/",
        {"code": "BEN-S", "full_name": "اسم سري جدا", "consent_obtained": True, "consent_date": "2026-05-01"},
        format="json",
    )
    viewer, _ = add_member(world.tenant_a, "viewer.m@hcore.test", "مستعرض", "viewer")
    login(api, viewer.email)
    as_tenant(api, world.tenant_a.id)
    assert api.get("/api/v1/manage/beneficiaries/").status_code == 403
    assert api.get("/api/v1/manage/exports/beneficiaries.xlsx").status_code == 403
    assert api.get("/api/v1/manage/projects/").status_code == 200
    pdf = api.get(f"/api/v1/manage/projects/{project['id']}/donor-report.pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert b"Powered by HTS" in pdf.content
    assert "اسم سري جدا".encode() not in pdf.content
    sheet = api.get("/api/v1/manage/exports/activities.xlsx")
    assert sheet.status_code == 200
    assert sheet.content[:2] == b"PK"


@pytest.mark.django_db
def test_dashboard_uses_real_numbers(api, world):
    _auth(api, world, "a")
    api.post("/api/v1/manage/projects/", {"code": "PD1", "name": "One", "status": "active"}, format="json")
    body = api.get("/api/v1/manage/dashboard/")
    assert body.status_code == 200, body.content
    assert body.json()["active_projects"] == 1
    assert body.json()["beneficiaries"] == 0
