"""Explainable rule alerts. They never change records.

A person must review any sensitive follow-up. There is no model and no external AI API.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from apps.h_manage.models import Activity, Beneficiary, BudgetLine, Expense, Project


def _money(value) -> str:
    return format(Decimal(value or 0).quantize(Decimal("0.01")), "f")


def _alert(rule_id, severity, explanation_ar, explanation_en, evidence):
    return {
        "rule_id": rule_id,
        "severity": severity,
        "explanation_ar": explanation_ar,
        "explanation_en": explanation_en,
        "evidence": evidence,
        "requires_human_review": True,
        "auto_action": "none",
    }


def collect_alerts(*, tenant, permissions, today: date | None = None):
    today = today or timezone.localdate()
    found = []
    if "budgets.read" in permissions or "expenses.read" in permissions:
        found.extend(_budget_alerts(tenant))
    if "activities.read" in permissions or "projects.read" in permissions:
        found.extend(_delay_alerts(tenant, today))
    found.extend(_quality_alerts(tenant, permissions))
    return found


def _budget_alerts(tenant):
    rows = []
    lines = BudgetLine.objects.unscoped().filter(tenant=tenant, budget__status="active").select_related("project")
    for line in lines:
        spent = Expense.objects.unscoped().filter(
            tenant=tenant, budget_line=line, status="approved"
        ).aggregate(total=Sum("amount_budget_ccy"))["total"] or Decimal("0")
        evidence = {
            "project_code": line.project.code,
            "line_code": line.code,
            "budgeted": _money(line.amount),
            "spent_approved": _money(spent),
        }
        if line.amount > 0 and spent > line.amount:
            rows.append(_alert(
                "BUDGET_OVERRUN",
                "critical",
                f"البند {line.code} في {line.project.code}: المصروف المعتمد {_money(spent)} تجاوز الموازنة {_money(line.amount)}. لا يُغلق البند تلقائياً.",
                f"Line {line.code} on {line.project.code}: approved spend {_money(spent)} is above budget {_money(line.amount)}. The line is not closed automatically.",
                evidence,
            ))
        elif line.amount > 0 and spent >= (line.amount * Decimal("0.8")):
            rows.append(_alert(
                "BUDGET_THRESHOLD",
                "warning",
                f"البند {line.code} في {line.project.code}: المصروف المعتمد بلغ 80% أو أكثر من الموازنة ({_money(spent)} من {_money(line.amount)}).",
                f"Line {line.code} on {line.project.code}: approved spend is at least 80% of budget ({_money(spent)} of {_money(line.amount)}).",
                evidence,
            ))
    return rows


def _delay_alerts(tenant, today: date):
    rows = []
    activities = Activity.objects.unscoped().filter(tenant=tenant, planned_end__lt=today).exclude(
        status__in=["completed", "cancelled"]
    ).select_related("project")
    for activity in activities:
        rows.append(_alert(
            "PROJECT_DELAY",
            "warning",
            f"النشاط {activity.code} في {activity.project.code} تجاوز تاريخه المخطط {activity.planned_end} وما زال {activity.status}. الحالة لا تُغيَّر تلقائياً.",
            f"Activity {activity.code} on {activity.project.code} is past planned end {activity.planned_end} and is still {activity.status}. Status is not changed automatically.",
            {
                "project_code": activity.project.code,
                "activity_code": activity.code,
                "planned_end": activity.planned_end.isoformat(),
                "status": activity.status,
            },
        ))
    projects = Project.objects.unscoped().filter(tenant=tenant, status="active", end_date__lt=today)
    for project in projects:
        rows.append(_alert(
            "PROJECT_DELAY",
            "warning",
            f"المشروع {project.code} ما زال نشطاً بعد تاريخ نهايته {project.end_date}. لا يُؤرشف تلقائياً.",
            f"Project {project.code} is still active after its end date {project.end_date}. It is not archived automatically.",
            {"project_code": project.code, "end_date": project.end_date.isoformat(), "status": project.status},
        ))
    return rows


def _quality_alerts(tenant, permissions):
    rows = []
    if "projects.read" in permissions:
        for project in Project.objects.unscoped().filter(tenant=tenant, status="active"):
            missing = []
            if project.start_date is None:
                missing.append("start_date")
            if project.end_date is None:
                missing.append("end_date")
            if missing:
                rows.append(_alert(
                    "DATA_QUALITY",
                    "warning",
                    f"المشروع النشط {project.code} ينقصه: {', '.join(missing)}.",
                    f"Active project {project.code} is missing: {', '.join(missing)}.",
                    {"project_code": project.code, "missing": missing},
                ))
    if "beneficiaries.read" in permissions:
        incomplete = Beneficiary.objects.unscoped().filter(tenant=tenant, locality_name="")
        for person in incomplete:
            rows.append(_alert(
                "DATA_QUALITY",
                "info",
                f"المستفيد بالرمز {person.code} بلا اسم محلية. الاسم الشخصي لا يُعرض في هذا التنبيه.",
                f"Beneficiary code {person.code} has no locality. The personal name is not included in this alert.",
                {"beneficiary_code": person.code, "missing": ["locality_name"]},
            ))
    return rows
