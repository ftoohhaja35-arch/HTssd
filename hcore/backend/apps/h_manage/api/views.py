"""H-Manage HTTP API. Every operational lookup goes through the tenant-scoped manager."""

from __future__ import annotations

from django.http import HttpResponse
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api.views import _idempotent
from apps.core.models import StoredFile
from apps.core.permissions import Requires, TenantAccess
from apps.core.services.files import store_upload
from apps.h_manage import alerts, reports, services
from apps.h_manage.models import Activity, Beneficiary, Budget, Donor, Expense, Project, ProjectBeneficiary, Staff, Team
from shared.errors import HcoreError
from shared.pagination import cursor_page


def _missing():
    raise HcoreError("NOT_FOUND", "not_found", 404)


class ManageView(APIView):
    read_permission = None
    write_permission = None

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            code = self.read_permission
        else:
            code = self.write_permission or self.read_permission
        perms = [TenantAccess()]
        if code:
            perms.append(Requires(code))
        return perms


def _donor(row):
    return {
        "id": str(row.id),
        "name": row.name,
        "donor_type": row.donor_type,
        "country_code": row.country_code,
        "contact_email": row.contact_email,
    }


def _project(row):
    return {
        "id": str(row.id),
        "code": row.code,
        "name": row.name,
        "description": row.description,
        "donor_id": str(row.donor_id) if row.donor_id else None,
        "sector": row.sector,
        "status": row.status,
        "start_date": row.start_date.isoformat() if row.start_date else None,
        "end_date": row.end_date.isoformat() if row.end_date else None,
        "location_name": row.location_name,
    }


def _activity(row):
    return {
        "id": str(row.id),
        "project_id": str(row.project_id),
        "code": row.code,
        "title": row.title,
        "status": row.status,
        "progress_pct": row.progress_pct,
        "planned_start": row.planned_start.isoformat() if row.planned_start else None,
        "planned_end": row.planned_end.isoformat() if row.planned_end else None,
        "achieved_value": str(row.achieved_value),
    }


def _beneficiary(row):
    return {
        "id": str(row.id),
        "code": row.code,
        "full_name": row.full_name,
        "gender": row.gender,
        "locality_name": row.locality_name,
        "state_name": row.state_name,
        "consent_obtained": row.consent_obtained,
        "consent_date": row.consent_date.isoformat() if row.consent_date else None,
    }


def _expense(row):
    return {
        "id": str(row.id),
        "project_id": str(row.project_id),
        "budget_line_id": str(row.budget_line_id),
        "description": row.description,
        "amount": str(row.amount),
        "currency": row.currency,
        "amount_budget_ccy": str(row.amount_budget_ccy),
        "status": row.status,
        "expense_date": row.expense_date.isoformat(),
        "rejection_reason": row.rejection_reason,
        "submitted_by_id": str(row.submitted_by_id) if row.submitted_by_id else None,
        "approved_by_id": str(row.approved_by_id) if row.approved_by_id else None,
    }


class AlertListView(ManageView):
    """Read-only. Every alert asks for a person to review. Nothing is changed."""

    read_permission = "reports.read"

    def get(self, request):
        rows = alerts.collect_alerts(tenant=request.tenant, permissions=request.permissions)
        return Response({"results": rows, "requires_human_review": True, "auto_action": "none"})


class EmergencyReportView(ManageView):
    read_permission = "reports.read"

    def get(self, request):
        payload = reports.emergency_report_pdf(tenant=request.tenant, actor_id=request.user.id)
        response = HttpResponse(payload, content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="hcore-emergency-snapshot.pdf"'
        return response


class DashboardView(ManageView):
    """Any member. Sections that need a permission are omitted."""

    def get(self, request):
        return Response(services.dashboard(tenant=request.tenant, permissions=request.permissions))


class DonorListView(ManageView):
    read_permission = "donors.read"
    write_permission = "donors.write"

    def get(self, request):
        rows = Donor.objects.all().order_by("name")
        query = (request.query_params.get("q") or "").strip()
        if query:
            rows = rows.filter(name__icontains=query)
        return Response({"results": [_donor(row) for row in rows[:50]]})

    def post(self, request):
        row = services.create_donor(tenant=request.tenant, actor_id=request.user.id, payload=request.data)
        return Response(_donor(row), status=201)


class DonorDetailView(ManageView):
    read_permission = "donors.read"
    write_permission = "donors.write"

    def patch(self, request, donor_id):
        row = services.update_donor(tenant=request.tenant, actor_id=request.user.id, donor_id=donor_id, payload=request.data)
        return Response(_donor(row))


class ProjectListView(ManageView):
    read_permission = "projects.read"
    write_permission = "projects.write"

    def get(self, request):
        rows = Project.objects.all()
        status = (request.query_params.get("status") or "").strip()
        query = (request.query_params.get("q") or "").strip()
        if status:
            rows = rows.filter(status=status)
        if query:
            rows = rows.filter(name__icontains=query)
        page, cursor = cursor_page(rows, request)
        return Response({"results": [_project(row) for row in page], "next_cursor": cursor})

    def post(self, request):
        def produce():
            row = services.create_project(tenant=request.tenant, actor_id=request.user.id, payload=request.data)
            return Response(_project(row), status=201)

        return _idempotent(request, produce)


class ProjectDetailView(ManageView):
    read_permission = "projects.read"
    write_permission = "projects.write"

    def get(self, request, project_id):
        row = Project.objects.filter(id=project_id).first() or _missing()
        return Response(_project(row))

    def patch(self, request, project_id):
        row = services.update_project(tenant=request.tenant, actor_id=request.user.id, project_id=project_id, payload=request.data)
        return Response(_project(row))


class ActivityListView(ManageView):
    read_permission = "activities.read"
    write_permission = "activities.write"

    def get(self, request, project_id):
        if not Project.objects.filter(id=project_id).exists():
            _missing()
        rows = Activity.objects.filter(project_id=project_id).order_by("code")
        return Response({"results": [_activity(row) for row in rows]})

    def post(self, request, project_id):
        row = services.create_activity(tenant=request.tenant, actor_id=request.user.id, project_id=project_id, payload=request.data)
        return Response(_activity(row), status=201)


class ActivityDetailView(ManageView):
    read_permission = "activities.read"
    write_permission = "activities.write"

    def patch(self, request, activity_id):
        row = services.update_activity(tenant=request.tenant, actor_id=request.user.id, activity_id=activity_id, payload=request.data)
        return Response(_activity(row))


class BeneficiaryListView(ManageView):
    read_permission = "beneficiaries.read"
    write_permission = "beneficiaries.write"

    def get(self, request):
        rows = Beneficiary.objects.all()
        query = (request.query_params.get("q") or "").strip()
        if query:
            rows = rows.filter(full_name__icontains=query) | rows.filter(code__icontains=query)
        page, cursor = cursor_page(rows, request)
        return Response({"results": [_beneficiary(row) for row in page], "next_cursor": cursor})

    def post(self, request):
        row = services.create_beneficiary(tenant=request.tenant, actor_id=request.user.id, payload=request.data)
        return Response(_beneficiary(row), status=201)


class EnrollmentView(ManageView):
    read_permission = "beneficiaries.read"
    write_permission = "beneficiaries.write"

    def get(self, request, project_id):
        if not Project.objects.filter(id=project_id).exists():
            _missing()
        rows = ProjectBeneficiary.objects.filter(project_id=project_id).select_related("beneficiary")
        return Response({"results": [_beneficiary(row.beneficiary) for row in rows]})

    def post(self, request, project_id):
        row = services.enroll_beneficiary(
            tenant=request.tenant,
            actor_id=request.user.id,
            project_id=project_id,
            beneficiary_id=request.data.get("beneficiary_id"),
        )
        return Response({"id": row.id, "project_id": str(project_id), "beneficiary_id": str(row.beneficiary_id)}, status=201)


class ServiceView(ManageView):
    write_permission = "beneficiaries.write"
    read_permission = "beneficiaries.read"

    def post(self, request, activity_id):
        row = services.record_service(tenant=request.tenant, actor_id=request.user.id, activity_id=activity_id, payload=request.data)
        return Response({"id": str(row.id), "activity_id": str(row.activity_id), "beneficiary_id": str(row.beneficiary_id)}, status=201)


class StaffListView(ManageView):
    read_permission = "staff.read"
    write_permission = "staff.write"

    def get(self, request):
        rows = Staff.objects.all().order_by("full_name")
        return Response({
            "results": [
                {
                    "id": str(row.id),
                    "full_name": row.full_name,
                    "position": row.position,
                    "employment_type": row.employment_type,
                    "status": row.status,
                }
                for row in rows[:50]
            ]
        })

    def post(self, request):
        row = services.create_staff(tenant=request.tenant, actor_id=request.user.id, payload=request.data)
        return Response({"id": str(row.id), "full_name": row.full_name, "employment_type": row.employment_type}, status=201)


class TeamListView(ManageView):
    read_permission = "teams.read"
    write_permission = "teams.write"

    def get(self, request):
        rows = Team.objects.all().order_by("name")
        return Response({"results": [{"id": str(row.id), "name": row.name, "project_id": str(row.project_id) if row.project_id else None} for row in rows]})

    def post(self, request):
        row = services.create_team(tenant=request.tenant, actor_id=request.user.id, payload=request.data)
        return Response({"id": str(row.id), "name": row.name}, status=201)


class TeamMemberView(ManageView):
    write_permission = "teams.write"
    read_permission = "teams.read"

    def post(self, request, team_id):
        row = services.add_team_member(
            tenant=request.tenant,
            actor_id=request.user.id,
            team_id=team_id,
            staff_id=request.data.get("staff_id"),
            role_in_team=request.data.get("role_in_team") or "member",
        )
        return Response({"id": row.id, "team_id": str(team_id)}, status=201)


class BudgetListView(ManageView):
    read_permission = "budgets.read"
    write_permission = "budgets.write"

    def get(self, request):
        rows = Budget.objects.select_related("project").all().order_by("-created_at")
        return Response({
            "results": [
                {
                    "id": str(row.id),
                    "project_id": str(row.project_id),
                    "project_code": row.project.code,
                    "name": row.name,
                    "currency": row.currency,
                    "status": row.status,
                }
                for row in rows[:50]
            ]
        })

    def post(self, request):
        row = services.create_budget(tenant=request.tenant, actor_id=request.user.id, payload=request.data)
        return Response({"id": str(row.id), "status": row.status, "name": row.name}, status=201)


class BudgetLineView(ManageView):
    write_permission = "budgets.write"
    read_permission = "budgets.read"

    def post(self, request, budget_id):
        row = services.add_budget_line(tenant=request.tenant, actor_id=request.user.id, budget_id=budget_id, payload=request.data)
        return Response({"id": str(row.id), "code": row.code, "amount": str(row.amount)}, status=201)


class BudgetActivateView(ManageView):
    read_permission = "budgets.approve"
    write_permission = "budgets.approve"

    def post(self, request, budget_id):
        row = services.activate_budget(tenant=request.tenant, actor_id=request.user.id, budget_id=budget_id)
        return Response({"id": str(row.id), "status": row.status})


class BudgetSummaryView(ManageView):
    read_permission = "budgets.read"

    def get(self, request, project_id):
        return Response({"results": services.budget_summary(request.tenant, project_id)})


class ExpenseListView(ManageView):
    read_permission = "expenses.read"
    write_permission = "expenses.write"

    def get(self, request):
        rows = Expense.objects.all()
        status = (request.query_params.get("status") or "").strip()
        if status:
            rows = rows.filter(status=status)
        page, cursor = cursor_page(rows, request)
        return Response({"results": [_expense(row) for row in page], "next_cursor": cursor})

    def post(self, request):
        row = services.create_expense(tenant=request.tenant, actor_id=request.user.id, payload=request.data)
        return Response(_expense(row), status=201)


class ExpenseDetailView(ManageView):
    read_permission = "expenses.read"
    write_permission = "expenses.write"

    def patch(self, request, expense_id):
        row = services.update_expense(tenant=request.tenant, actor_id=request.user.id, expense_id=expense_id, payload=request.data)
        return Response(_expense(row))


class ExpenseSubmitView(ManageView):
    write_permission = "expenses.write"
    read_permission = "expenses.write"

    def post(self, request, expense_id):
        row = services.submit_expense(tenant=request.tenant, actor_id=request.user.id, expense_id=expense_id)
        return Response(_expense(row))


class ExpenseApproveView(ManageView):
    write_permission = "expenses.approve"
    read_permission = "expenses.approve"

    def post(self, request, expense_id):
        row = services.decide_expense(tenant=request.tenant, actor_id=request.user.id, expense_id=expense_id, approve=True)
        return Response(_expense(row))


class ExpenseRejectView(ManageView):
    write_permission = "expenses.approve"
    read_permission = "expenses.approve"

    def post(self, request, expense_id):
        row = services.decide_expense(
            tenant=request.tenant,
            actor_id=request.user.id,
            expense_id=expense_id,
            approve=False,
            reason=request.data.get("rejection_reason", ""),
        )
        return Response(_expense(row))


class DocumentView(ManageView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    read_permission = "files.read"
    write_permission = "files.write"

    def get(self, request, project_id):
        if not Project.objects.filter(id=project_id).exists():
            _missing()
        rows = StoredFile.objects.filter(project_id=project_id)
        return Response({
            "results": [
                {"id": str(row.id), "original_name": row.original_name, "size_bytes": row.size_bytes, "category": row.category}
                for row in rows
            ]
        })

    def post(self, request, project_id):
        if not Project.objects.filter(id=project_id).exists():
            _missing()
        upload = request.FILES.get("file")
        if upload is None:
            raise HcoreError("VALIDATION", "validation", 400, field="file")
        stored = store_upload(
            tenant=request.tenant,
            actor_id=request.user.id,
            upload=upload,
            category=request.data.get("category") or "report",
        )
        stored.project_id = project_id
        stored.save(update_fields=["project_id"])
        return Response({"id": str(stored.id), "original_name": stored.original_name, "project_id": str(project_id)}, status=201)


class DonorReportView(ManageView):
    read_permission = "reports.read"

    def get(self, request, project_id):
        payload = reports.donor_report_pdf(tenant=request.tenant, actor_id=request.user.id, project_id=project_id)
        response = HttpResponse(payload, content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="hcore-donor-report.pdf"'
        return response


class ActivitiesExportView(ManageView):
    read_permission = "reports.read"

    def get(self, request):
        payload = reports.activities_xlsx(tenant=request.tenant, actor_id=request.user.id)
        response = HttpResponse(
            payload,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="activities.xlsx"'
        return response


class ExpensesExportView(ManageView):
    read_permission = "reports.read"

    def get(self, request):
        payload = reports.expenses_xlsx(tenant=request.tenant, actor_id=request.user.id)
        response = HttpResponse(
            payload,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="expenses.xlsx"'
        return response


class BeneficiariesExportView(ManageView):
    read_permission = "beneficiaries.export"

    def get(self, request):
        payload = reports.beneficiaries_xlsx(tenant=request.tenant, actor_id=request.user.id)
        response = HttpResponse(
            payload,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="beneficiaries.xlsx"'
        return response
