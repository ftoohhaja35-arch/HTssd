"""Donor PDF and Excel exports. Beneficiary names stay out of the donor PDF."""

from __future__ import annotations

import io
import re
from decimal import Decimal
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from django.db.models import Sum
from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from apps.core.services.audit import record
from apps.h_manage.models import Activity, BudgetLine, Beneficiary, Expense, Project, ProjectBeneficiary
from apps.h_manage.services import _owned

FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
pdfmetrics.registerFont(TTFont("NotoSans", str(FONT_DIR / "NotoSans-Regular.ttf")))
pdfmetrics.registerFont(TTFont("NotoSans-Bold", str(FONT_DIR / "NotoSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("NotoArabic", str(FONT_DIR / "NotoSansArabic-Regular.ttf")))
pdfmetrics.registerFont(TTFont("NotoArabic-Bold", str(FONT_DIR / "NotoSansArabic-Bold.ttf")))

# Noto Sans Arabic has no Latin letters. Noto Sans has no Arabic. Each run
# uses the face that actually contains its glyphs. Shaping stays on the
# Arabic run so RTL order is unchanged.
_ARABIC_CHAR = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_LATIN_WIDTHS = pdfmetrics.getFont("NotoSans").face.charWidths
_LATIN_SUBSTITUTES = {"\u2192": "->"}


def _is_arabic_char(ch: str) -> bool:
    return bool(_ARABIC_CHAR.match(ch))


def _latin_covers(ch: str) -> bool:
    return _LATIN_WIDTHS.get(ord(ch), 0) not in (None, 0)


def _prepare(text: str) -> str:
    """Visual order, with Arabic letters shaped and Latin left as Unicode."""
    text = text or ""
    if not any(_is_arabic_char(ch) for ch in text):
        return "".join(_LATIN_SUBSTITUTES.get(ch, ch) if not _latin_covers(ch) else ch for ch in text)
    safe = []
    for ch in text:
        if _is_arabic_char(ch) or _latin_covers(ch):
            safe.append(ch)
        else:
            safe.append(_LATIN_SUBSTITUTES.get(ch, ""))
    return get_display(arabic_reshaper.reshape("".join(safe)))


def _runs(text: str) -> list[tuple[str, bool]]:
    visual = _prepare(text)
    runs: list[tuple[str, bool]] = []
    buffer: list[str] = []
    arabic: bool | None = None
    for ch in visual:
        flag = _is_arabic_char(ch)
        if arabic is None or flag == arabic:
            buffer.append(ch)
            arabic = flag
            continue
        runs.append(("".join(buffer), bool(arabic)))
        buffer = [ch]
        arabic = flag
    if buffer:
        runs.append(("".join(buffer), bool(arabic)))
    return runs


def _face(bold: bool, arabic: bool) -> str:
    if arabic:
        return "NotoArabic-Bold" if bold else "NotoArabic"
    return "NotoSans-Bold" if bold else "NotoSans"


def draw_text(pdf, text: str, x: float, y: float, size: float, *, bold: bool = False, align: str = "left", right: float | None = None) -> None:
    """Draw one line, switching font per script so Latin, digits, and Arabic all show."""
    runs = _runs(text)
    if not runs:
        return
    widths = []
    total = 0.0
    for chunk, is_arabic in runs:
        width = pdf.stringWidth(chunk, _face(bold, is_arabic), size)
        widths.append(width)
        total += width
    cursor = (right - total) if align == "right" else x
    for (chunk, is_arabic), width in zip(runs, widths):
        pdf.setFont(_face(bold, is_arabic), size)
        pdf.drawString(cursor, y, chunk)
        cursor += width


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
    draw_text(pdf, "H-CORE", 40, height - 24, 14, bold=True)
    pdf.setFillColorRGB(0.043, 0.122, 0.227)
    y = height - 64
    draw_text(pdf, project.name, 40, y, 16, bold=True, align="right", right=width - 40)
    y -= 22
    draw_text(pdf, f"{project.code}  ·  {project.status}", 40, y, 11)
    y -= 18
    draw_text(pdf, f"{project.start_date or '—'} -> {project.end_date or '—'}", 40, y, 11)
    y -= 28
    draw_text(pdf, "الإنجاز والمستفيدون والصرف", 40, y, 12, bold=True)
    y -= 18
    done = sum(1 for row in activities if row.status == "completed")
    delayed = sum(1 for row in activities if row.status == "delayed")
    lines = [
        f"Activities: {len(activities)}   completed: {done}   delayed: {delayed}",
        f"Beneficiaries enrolled: {enrolled}",
        f"Budget (active lines): {budgeted}    Spent (approved): {spent}",
        f"Remaining: {budgeted - spent}",
    ]
    for line in lines:
        draw_text(pdf, line, 40, y, 11)
        y -= 16
    y -= 10
    draw_text(pdf, "Activities", 40, y, 12, bold=True)
    y -= 16
    for row in activities:
        if y < 72:
            pdf.showPage()
            y = height - 48
            pdf.setFillColorRGB(0.043, 0.122, 0.227)
        draw_text(pdf, f"{row.code}  {row.progress_pct}%  {row.status}", 40, y, 10)
        draw_text(pdf, (row.title or "")[:80], 40, y, 10, align="right", right=width - 40)
        y -= 14
    pdf.setFillColorRGB(0.39, 0.45, 0.55)
    draw_text(pdf, "Powered by HTS · H-CORE", 40, 32, 9)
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
    draw_text(pdf, "H-CORE", 40, height - 24, 14, bold=True)
    pdf.setFillColorRGB(0.043, 0.122, 0.227)
    y = height - 64
    draw_text(pdf, "Emergency snapshot — human review required", 40, y, 14, bold=True)
    y -= 18
    draw_text(pdf, "This file is not an automatic decision. No fixed delivery time is promised.", 40, y, 10)
    y -= 16
    draw_text(pdf, f"Generated: {timezone_now()}", 40, y, 10)
    y -= 22
    draw_text(
        pdf,
        f"Active projects: {len(projects)}    Delayed activities: {delayed}    Beneficiaries enrolled (count only): {enrolled}",
        40,
        y,
        11,
    )
    y -= 22
    draw_text(pdf, "Active projects", 40, y, 12, bold=True)
    y -= 16
    if not projects:
        draw_text(pdf, "None", 40, y, 10)
        y -= 14
    for project in projects:
        if y < 72:
            pdf.showPage()
            y = height - 48
            pdf.setFillColorRGB(0.043, 0.122, 0.227)
        late = open_late.filter(project=project, planned_end__lt=timezone_today()).count()
        draw_text(pdf, f"{project.code}  {project.status}  past-plan activities: {late}", 40, y, 10)
        draw_text(pdf, (project.name or "")[:70], 40, y, 10, align="right", right=width - 40)
        y -= 14
    pdf.setFillColorRGB(0.39, 0.45, 0.55)
    draw_text(pdf, "Powered by HTS · H-CORE", 40, 32, 9)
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
