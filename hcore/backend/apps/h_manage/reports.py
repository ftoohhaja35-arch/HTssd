"""Donor PDF and Excel exports. Beneficiary names stay out of the donor PDF."""

from __future__ import annotations

import io
from decimal import Decimal

import arabic_reshaper
from bidi.algorithm import get_display
from django.db.models import Sum
from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from apps.core.services.audit import record
from apps.h_manage.models import Activity, BudgetLine, Expense, Project, ProjectBeneficiary
from apps.h_manage.services import _owned
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
pdfmetrics.registerFont(TTFont("NotoArabic", str(FONT_DIR / "NotoSansArabic-Regular.ttf")))
pdfmetrics.registerFont(TTFont("NotoArabic-Bold", str(FONT_DIR / "NotoSansArabic-Bold.ttf")))


def _shape(text: str) -> str:
    text = text or ""
    if any("\u0600" <= ch <= "\u06FF" for ch in text):
        return get_display(arabic_reshaper.reshape(text))
    return text


def donor_report_pdf(*, tenant, actor_id, project_id) -> bytes:
    project = _owned(Project, tenant, project_id, "project_id")
    activities = list(Activity.objects.unscoped().filter(tenant=tenant, project=project).order_by("code"))
    enrolled = ProjectBeneficiary.objects.unscoped().filter(tenant=tenant, project=project, status="enrolled").count()
    budgeted = BudgetLine.objects.unscoped().filter(tenant=tenant, project=project, budget__status="active").aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0")
    spent = Expense.objects.unscoped().filter(tenant=tenant, project=project, status="approved").aggregate(
        total=Sum("amount_budget_ccy")
    )["total"] or Decimal("0")

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4, pageCompression=0)
    pdf.setTitle("Powered by HTS")
    pdf.setAuthor("H-CORE")
    width, height = A4
    y = height - 48
    pdf.setFillColorRGB(0.043, 0.122, 0.227)
    pdf.rect(0, height - 36, width, 36, fill=1, stroke=0)
    pdf.setFillColorRGB(1, 1, 1)
    pdf.setFont("NotoArabic-Bold", 14)
    pdf.drawString(40, height - 24, "H-CORE")
    pdf.setFillColorRGB(0.043, 0.122, 0.227)
    y = height - 64
    pdf.setFont("NotoArabic-Bold", 16)
    pdf.drawRightString(width - 40, y, _shape(project.name))
    y -= 22
    pdf.setFont("NotoArabic", 11)
    pdf.drawString(40, y, f"{project.code}  ·  {project.status}")
    y -= 18
    pdf.drawString(40, y, f"{project.start_date or '—'} → {project.end_date or '—'}")
    y -= 28
    pdf.setFont("NotoArabic-Bold", 12)
    pdf.drawString(40, y, _shape("الإنجاز والمستفيدون والصرف"))
    y -= 18
    pdf.setFont("NotoArabic", 11)
    done = sum(1 for row in activities if row.status == "completed")
    delayed = sum(1 for row in activities if row.status == "delayed")
    lines = [
        f"Activities: {len(activities)}   completed: {done}   delayed: {delayed}",
        f"Beneficiaries enrolled: {enrolled}",
        f"Budget (active lines): {budgeted}    Spent (approved): {spent}",
        f"Remaining: {budgeted - spent}",
    ]
    for line in lines:
        pdf.drawString(40, y, line)
        y -= 16
    y -= 10
    pdf.setFont("NotoArabic-Bold", 12)
    pdf.drawString(40, y, "Activities")
    y -= 16
    pdf.setFont("NotoArabic", 10)
    for row in activities:
        if y < 72:
            pdf.showPage()
            y = height - 48
            pdf.setFont("NotoArabic", 10)
        pdf.drawString(40, y, f"{row.code}  {row.progress_pct}%  {row.status}")
        pdf.drawRightString(width - 40, y, _shape(row.title)[:80])
        y -= 14
    pdf.setFillColorRGB(0.39, 0.45, 0.55)
    pdf.setFont("NotoArabic", 9)
    pdf.drawString(40, 32, "Powered by HTS · H-CORE")
    pdf.save()
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="EXPORT",
        table_name="projects",
        record_id=project.id,
        new={"format": "pdf", "code": project.code},
    )
    return buffer.getvalue()


def emergency_report_pdf(*, tenant, actor_id) -> bytes:
    """Operational snapshot. Not a decision, and not a timed guarantee."""
    projects = list(Project.objects.unscoped().filter(tenant=tenant, status="active").order_by("code"))
    delayed = Activity.objects.unscoped().filter(tenant=tenant, status="delayed").count()
    open_late = Activity.objects.unscoped().filter(tenant=tenant).exclude(status__in=["completed", "cancelled"])
    enrolled = ProjectBeneficiary.objects.unscoped().filter(tenant=tenant, status="enrolled").count()
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4, pageCompression=0)
    pdf.setTitle("Powered by HTS")
    pdf.setSubject("human review required")
    pdf.setAuthor("H-CORE")
    width, height = A4
    pdf.setFillColorRGB(0.043, 0.122, 0.227)
    pdf.rect(0, height - 36, width, 36, fill=1, stroke=0)
    pdf.setFillColorRGB(1, 1, 1)
    pdf.setFont("NotoArabic-Bold", 14)
    pdf.drawString(40, height - 24, "H-CORE")
    pdf.setFillColorRGB(0.043, 0.122, 0.227)
    y = height - 64
    pdf.setFont("NotoArabic-Bold", 14)
    pdf.drawString(40, y, "Emergency snapshot — human review required")
    y -= 18
    pdf.setFont("NotoArabic", 10)
    pdf.drawString(40, y, "This file is not an automatic decision. No fixed delivery time is promised.")
    y -= 16
    pdf.drawString(40, y, f"Generated: {timezone_now()}")
    y -= 22
    pdf.setFont("NotoArabic", 11)
    pdf.drawString(40, y, f"Active projects: {len(projects)}    Delayed activities: {delayed}    Beneficiaries enrolled (count only): {enrolled}")
    y -= 22
    pdf.setFont("NotoArabic-Bold", 12)
    pdf.drawString(40, y, "Active projects")
    y -= 16
    pdf.setFont("NotoArabic", 10)
    if not projects:
        pdf.drawString(40, y, "None")
        y -= 14
    for project in projects:
        if y < 72:
            pdf.showPage()
            y = height - 48
            pdf.setFont("NotoArabic", 10)
        late = open_late.filter(project=project, planned_end__lt=timezone_today()).count()
        pdf.drawString(40, y, f"{project.code}  {project.status}  past-plan activities: {late}")
        pdf.drawRightString(width - 40, y, _shape(project.name)[:70])
        y -= 14
    pdf.setFont("NotoArabic", 9)
    pdf.setFillColorRGB(0.39, 0.45, 0.55)
    pdf.drawString(40, 32, "Powered by HTS · H-CORE")
    pdf.save()
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="EXPORT",
        table_name="emergency_reports",
        record_id=str(tenant.id),
        new={"format": "pdf", "active_projects": len(projects)},
    )
    return buffer.getvalue()


def timezone_today():
    from django.utils import timezone
    return timezone.localdate()


def timezone_now():
    from django.utils import timezone
    return timezone.now().isoformat(timespec="seconds")


def _workbook(headers, rows) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def activities_xlsx(*, tenant, actor_id) -> bytes:
    rows = []
    for row in Activity.objects.select_related("project").order_by("project__code", "code"):
        rows.append([row.project.code, row.code, row.title, row.status, row.progress_pct, str(row.planned_end or "")])
    payload = _workbook(["Project", "Code", "Title", "Status", "Progress", "Planned end"], rows)
    record(tenant_id=tenant.id, actor_user_id=actor_id, action="EXPORT", table_name="activities", record_id="xlsx", new={"rows": len(rows)})
    return payload


def expenses_xlsx(*, tenant, actor_id) -> bytes:
    rows = []
    for row in Expense.objects.select_related("project").order_by("-expense_date"):
        rows.append([row.project.code, str(row.expense_date), row.description, str(row.amount), row.currency, row.status])
    payload = _workbook(["Project", "Date", "Description", "Amount", "Currency", "Status"], rows)
    record(tenant_id=tenant.id, actor_user_id=actor_id, action="EXPORT", table_name="expenses", record_id="xlsx", new={"rows": len(rows)})
    return payload


def beneficiaries_xlsx(*, tenant, actor_id) -> bytes:
    rows = []
    for row in Beneficiary.objects.order_by("code"):
        rows.append([row.code, row.full_name, row.gender, row.locality_name, row.consent_obtained, str(row.consent_date or "")])
    payload = _workbook(["Code", "Name", "Gender", "Locality", "Consent", "Consent date"], rows)
    record(
        tenant_id=tenant.id,
        actor_user_id=actor_id,
        action="EXPORT",
        table_name="beneficiaries",
        record_id="xlsx",
        new={"rows": len(rows)},
    )
    return payload
