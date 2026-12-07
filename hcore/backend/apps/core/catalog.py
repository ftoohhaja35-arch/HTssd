"""Global catalogs and the seven system roles. Values match 0001_hcore_schema.sql."""

from __future__ import annotations

MODULES = [
    {"code": "core", "name": "H-CORE Platform", "name_ar": "منصة H-CORE الأساسية", "status": "active", "sort_order": 0},
    {"code": "h_manage", "name": "H-Manage", "name_ar": "إدارة المشاريع H-Manage", "status": "active", "sort_order": 10},
    {"code": "h_field", "name": "H-Field", "name_ar": "العمل الميداني H-Field", "status": "planned", "sort_order": 20},
    {"code": "h_sign", "name": "H-SIGN", "name_ar": "التوثيق والتحقق H-SIGN", "status": "planned", "sort_order": 30},
    {"code": "h_stock", "name": "H-Stock", "name_ar": "المخزون H-Stock", "status": "planned", "sort_order": 40},
    {"code": "h_voice", "name": "H-Voice", "name_ar": "الشكاوى والملاحظات H-Voice", "status": "planned", "sort_order": 50},
    {"code": "h_web", "name": "H-Web", "name_ar": "المواقع H-Web", "status": "planned", "sort_order": 60},
    {"code": "h_academy", "name": "H-Academy", "name_ar": "الأكاديمية H-Academy", "status": "planned", "sort_order": 70},
    {"code": "emergency", "name": "Emergency", "name_ar": "وضع الطوارئ Emergency", "status": "planned", "sort_order": 80},
    {"code": "h_ai", "name": "H-AI & Analytics", "name_ar": "الذكاء والتحليلات H-AI", "status": "planned", "sort_order": 90},
]

PERMISSIONS = [
    ("settings.manage", "core", "Edit organization settings & co-branding"),
    ("members.read", "core", "View organization members"),
    ("members.manage", "core", "Invite, suspend members and assign roles"),
    ("roles.manage", "core", "Create/edit custom roles and permissions"),
    ("audit.read", "core", "View audit logs"),
    ("subscription.read", "core", "View subscription and plan"),
    ("files.read", "core", "View/download files"),
    ("files.write", "core", "Upload files"),
    ("files.delete", "core", "Delete files"),
    ("donors.read", "h_manage", "View donors"),
    ("donors.write", "h_manage", "Create/edit donors"),
    ("donors.delete", "h_manage", "Delete donors"),
    ("projects.read", "h_manage", "View projects"),
    ("projects.write", "h_manage", "Create/edit projects"),
    ("projects.delete", "h_manage", "Delete projects"),
    ("activities.read", "h_manage", "View activities"),
    ("activities.write", "h_manage", "Create/edit activities and progress"),
    ("activities.delete", "h_manage", "Delete activities"),
    ("beneficiaries.read", "h_manage", "View beneficiaries (personal data)"),
    ("beneficiaries.write", "h_manage", "Register/edit beneficiaries and enrollments"),
    ("beneficiaries.delete", "h_manage", "Delete beneficiaries"),
    ("beneficiaries.export", "h_manage", "Export beneficiary lists"),
    ("staff.read", "h_manage", "View staff"),
    ("staff.write", "h_manage", "Create/edit staff"),
    ("staff.delete", "h_manage", "Delete staff"),
    ("teams.read", "h_manage", "View teams"),
    ("teams.write", "h_manage", "Create/edit teams and membership"),
    ("teams.delete", "h_manage", "Delete teams"),
    ("budgets.read", "h_manage", "View budgets"),
    ("budgets.write", "h_manage", "Create/edit budgets and lines"),
    ("budgets.approve", "h_manage", "Activate (approve) budgets"),
    ("budgets.delete", "h_manage", "Delete draft budgets"),
    ("expenses.read", "h_manage", "View expenses"),
    ("expenses.write", "h_manage", "Create/edit/submit expenses"),
    ("expenses.approve", "h_manage", "Approve/reject expenses"),
    ("expenses.delete", "h_manage", "Delete draft expenses"),
    ("reports.read", "h_manage", "View dashboards and reports"),
]

PLANS = [
    {"code": "pilot", "name": "Pilot Free (3 months)", "max_projects": 3, "storage_quota_mb": 1024, "duration_days": 90, "indicative_price_usd_month": 0, "is_public": True},
    {"code": "lite", "name": "Lite", "max_projects": 3, "storage_quota_mb": 5120, "duration_days": None, "indicative_price_usd_month": "150.00", "is_public": True},
    {"code": "pro", "name": "Pro", "max_projects": 10, "storage_quota_mb": 20480, "duration_days": None, "indicative_price_usd_month": "450.00", "is_public": True},
    {"code": "enterprise", "name": "Enterprise (custom)", "max_projects": None, "storage_quota_mb": None, "duration_days": None, "indicative_price_usd_month": None, "is_public": False},
]

SYSTEM_ROLES = [
    ("owner", "Organization Owner", "مالك المؤسسة"),
    ("admin", "Administrator", "مدير النظام"),
    ("project_manager", "Project Manager", "مدير مشروع"),
    ("finance_officer", "Finance Officer", "موظف مالي"),
    ("me_officer", "M&E Officer", "موظف متابعة وتقييم"),
    ("field_officer", "Field Officer", "موظف ميداني"),
    ("viewer", "Viewer", "مستعرض"),
]

# "*" expands to every permission. Same matrix as hcore_private.seed_tenant_defaults.
ROLE_PERMISSIONS = {
    "owner": ["*"],
    "admin": ["*"],
    "project_manager": [
        "projects.read", "projects.write", "activities.read", "activities.write", "activities.delete",
        "beneficiaries.read", "beneficiaries.write", "staff.read", "staff.write", "teams.read", "teams.write",
        "donors.read", "budgets.read", "expenses.read", "expenses.write", "expenses.approve",
        "files.read", "files.write", "reports.read", "members.read",
    ],
    "finance_officer": [
        "projects.read", "activities.read", "donors.read", "donors.write", "budgets.read", "budgets.write",
        "budgets.approve", "expenses.read", "expenses.write", "expenses.approve", "files.read", "files.write",
        "reports.read", "members.read",
    ],
    "me_officer": [
        "projects.read", "activities.read", "activities.write", "beneficiaries.read", "beneficiaries.write",
        "beneficiaries.export", "staff.read", "teams.read", "files.read", "files.write", "reports.read",
        "members.read",
    ],
    "field_officer": [
        "projects.read", "activities.read", "activities.write", "beneficiaries.read", "beneficiaries.write",
        "expenses.read", "expenses.write", "files.read", "files.write", "staff.read", "teams.read",
    ],
    "viewer": ["projects.read", "activities.read", "budgets.read", "reports.read"],
}

# Screens that exist in this Core Platform release. H-Manage is catalogued but not built.
RELEASE_MODULES = {"core", "h_manage"}


def seed_catalog() -> None:
    from decimal import Decimal

    from apps.core.models import Module, Permission, Plan

    for row in MODULES:
        Module.objects.update_or_create(code=row["code"], defaults=row)
    for code, module_code, description in PERMISSIONS:
        Permission.objects.update_or_create(
            code=code,
            defaults={"module_id": module_code, "description": description},
        )
    for row in PLANS:
        payload = dict(row)
        price = payload["indicative_price_usd_month"]
        if price is not None:
            payload["indicative_price_usd_month"] = Decimal(str(price))
        Plan.objects.update_or_create(code=payload["code"], defaults=payload)


def expand_permissions(codes: list[str]) -> list[str]:
    if "*" in codes:
        return [item[0] for item in PERMISSIONS]
    known = {item[0] for item in PERMISSIONS}
    unknown = [code for code in codes if code not in known]
    if unknown:
        raise ValueError(unknown[0])
    return list(dict.fromkeys(codes))
