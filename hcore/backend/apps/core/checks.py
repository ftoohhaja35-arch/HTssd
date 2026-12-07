"""Field and password checks shared by services. Arabic-first error keys."""

from __future__ import annotations

import re

from shared.errors import HcoreError

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,48}[a-z0-9])$")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
PHONE_RE = re.compile(r"^\+?[0-9 ]{7,20}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

ORG_TYPES = (
    "local_ngo",
    "ingo",
    "un_agency",
    "government",
    "private",
    "network",
    "other",
)
TENANT_STATUSES = ("pilot", "active", "suspended", "archived")
LOCALES = ("ar", "en")
MEMBER_STATUSES = ("invited", "active", "suspended")
SUBSCRIPTION_STATUSES = ("trialing", "active", "past_due", "cancelled", "expired")
CURRENT_SUBSCRIPTION = ("trialing", "active", "past_due")
FILE_MIMES = (
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "text/csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
)
FILE_CATEGORIES = ("general", "receipt", "report", "photo", "contract", "logo")
MAX_FILE_BYTES = 10 * 1024 * 1024
NOTIFICATION_TYPES = (
    "expense_submitted",
    "expense_decided",
    "activity_delayed",
    "budget_threshold",
    "member_invited",
    "system",
)
AUDIT_ACTIONS = (
    "INSERT",
    "UPDATE",
    "DELETE",
    "LOGIN",
    "EXPORT",
    "APPROVE",
    "REJECT",
    "SYSTEM",
)


def norm_email(value: str) -> str:
    return (value or "").strip().lower()


def require_email(value: str, field: str = "email") -> str:
    email = norm_email(value)
    if not EMAIL_RE.match(email) or len(email) > 200:
        raise HcoreError("VALIDATION", "validation", 400, field=field)
    return email


def validate_password(password: str) -> None:
    if (
        not isinstance(password, str)
        or len(password) < 10
        or len(password) > 128
        or not re.search(r"[A-Za-z]", password)
        or not re.search(r"\d", password)
    ):
        raise HcoreError("VALIDATION", "password_policy", 400, field="password")


def validate_slug(slug: str) -> str:
    slug = (slug or "").strip().lower()
    if not SLUG_RE.match(slug):
        raise HcoreError("VALIDATION", "validation", 400, field="slug")
    return slug


def _linear(channel: float) -> float:
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def accent_luminance(color: str) -> float:
    red = int(color[1:3], 16) / 255
    green = int(color[3:5], 16) / 255
    blue = int(color[5:7], 16) / 255
    return 0.2126 * _linear(red) + 0.7152 * _linear(green) + 0.0722 * _linear(blue)


def validate_accent(color: str | None) -> str | None:
    if color is None or color == "":
        return None
    if not COLOR_RE.match(color):
        raise HcoreError("VALIDATION", "accent_format", 400, field="brand_accent_color")
    # The accent is a thin strip on the near-white app background. Very light
    # colors fail the contrast rule in HTS-DOC-05.
    if accent_luminance(color) > 0.75:
        raise HcoreError("VALIDATION", "accent_contrast", 400, field="brand_accent_color")
    return color.upper()


def validate_phone(phone: str | None) -> str:
    if phone is None or phone == "":
        return ""
    if not PHONE_RE.match(phone):
        raise HcoreError("VALIDATION", "validation", 400, field="phone")
    return phone
