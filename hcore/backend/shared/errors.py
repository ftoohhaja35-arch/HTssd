"""Uniform API errors: {"error": {"code", "message", "field"}}."""

from __future__ import annotations

from rest_framework.exceptions import APIException
from rest_framework.response import Response

MESSAGES = {
    "ar": {
        "auth_invalid": "البريد أو كلمة المرور غير صحيحة",
        "auth_required": "يلزم تسجيل الدخول",
        "auth_rate": "محاولات كثيرة. انتظر قليلاً ثم أعد المحاولة.",
        "auth_provider": "تسجيل الدخول المحلي غير مفعّل في هذا الإعداد.",
        "tenant_required": "اختر المؤسسة بإرسال الترويسة X-Tenant-ID.",
        "tenant_forbidden": "ليست لديك صلاحية على هذه المؤسسة.",
        "tenant_suspended_write": "المؤسسة معلقة: القراءة متاحة والكتابة متوقفة.",
        "permission": "ليست لديك الصلاحية لهذا الإجراء.",
        "not_found": "العنصر غير موجود.",
        "last_owner": "لا يمكن إزالة آخر مالك نشط.",
        "owner_only": "فقط مالك المؤسسة يمكنه تغيير تعيين المالك.",
        "system_role": "لا يمكن حذف دور نظامي أو تغيير رمزه.",
        "invitation_invalid": "الدعوة غير صالحة أو منتهية.",
        "conflict": "تعارض مع بيانات موجودة.",
        "plan_limit": "تم بلوغ حد الباقة.",
        "validation": "البيانات غير صالحة.",
        "password_policy": "كلمة المرور 10 أحرف على الأقل وتتضمن حرفاً ورقماً.",
        "accent_format": "اللون المميز يجب أن يكون بصيغة #RRGGBB.",
        "accent_contrast": "لون التمييز فاتح جداً ولا يحقق تبايناً كافياً.",
        "append_only": "سجل التدقيق غير قابل للتعديل.",
        "confirm_slug": "اكتب معرّف المؤسسة للتأكيد.",
        "platform_only": "هذا الإجراء لمسؤولي منصة HTS فقط.",
        "file_type": "نوع الملف غير مسموح.",
        "file_size": "حجم الملف يجب أن يكون بين 1 بايت و 10 ميغابايت.",
        "file_signature": "محتوى الملف لا يطابق نوعه.",
        "quota": "تم بلوغ حصة التخزين للباقة.",
        "plan_projects": "تم بلوغ حد باقتك من المشاريع.",
        "consent": "لا تُحفظ الموافقة دون تاريخها.",
        "enroll": "لا تُسجل خدمة لمستفيد غير مسجل في المشروع.",
        "closed": "الموازنة المغلقة لا تُعدَّل.",
        "transition": "انتقال الحالة غير مسموح.",
        "immutable": "المصروف المعتمد غير قابل للتعديل.",
        "sod": "من قدّم المصروف لا يمكنه اعتماده.",
    },
    "en": {
        "auth_invalid": "The email or password is incorrect.",
        "auth_required": "Sign in is required.",
        "auth_rate": "Too many attempts. Wait a moment and try again.",
        "auth_provider": "Local sign-in is not enabled in this configuration.",
        "tenant_required": "Choose an organization by sending the X-Tenant-ID header.",
        "tenant_forbidden": "You do not have access to this organization.",
        "tenant_suspended_write": "This organization is suspended: read-only access.",
        "permission": "You do not have permission for this action.",
        "not_found": "The item was not found.",
        "last_owner": "The last active owner cannot be removed.",
        "owner_only": "Only an organization owner can change owner assignments.",
        "system_role": "A system role cannot be deleted or renamed.",
        "invitation_invalid": "This invitation is invalid or expired.",
        "conflict": "This conflicts with existing data.",
        "plan_limit": "The plan limit has been reached.",
        "validation": "The submitted data is not valid.",
        "password_policy": "Use at least 10 characters with a letter and a digit.",
        "accent_format": "The accent color must be #RRGGBB.",
        "accent_contrast": "That accent color is too light to read on the page.",
        "append_only": "The audit log cannot be changed.",
        "confirm_slug": "Type the organization slug to confirm.",
        "platform_only": "This action is limited to HTS platform admins.",
        "file_type": "This file type is not allowed.",
        "file_size": "Files must be between 1 byte and 10 MB.",
        "file_signature": "The file contents do not match its type.",
        "quota": "The plan storage quota has been reached.",
        "plan_projects": "The plan limit for projects has been reached.",
        "consent": "Consent cannot be saved without its date.",
        "enroll": "A service can be recorded only for a beneficiary enrolled in the project.",
        "closed": "A closed budget cannot be changed.",
        "transition": "That status change is not allowed.",
        "immutable": "An approved expense cannot be changed.",
        "sod": "The person who submitted an expense cannot approve it.",
    },
}


class HcoreError(APIException):
    def __init__(self, code: str, message_key: str, status: int = 400, field: str | None = None):
        self.code = code
        self.message_key = message_key
        self.field = field
        self.status_code = status
        super().__init__(detail=message_key)


def language_from_request(request) -> str:
    header = ""
    if request is not None:
        header = request.headers.get("Accept-Language", "") or ""
    if header.lower().startswith("en"):
        return "en"
    return "ar"


def translate(key: str, lang: str) -> str:
    table = MESSAGES.get(lang) or MESSAGES["ar"]
    return table.get(key) or MESSAGES["ar"].get(key, key)


def _flatten(data, prefix=None):
    if isinstance(data, dict):
        for key, value in data.items():
            field = key if prefix is None else f"{prefix}.{key}"
            found = _flatten(value, field)
            if found:
                return found
        return None
    if isinstance(data, list) and data:
        return prefix, str(data[0])
    if data is not None and prefix is not None:
        return prefix, str(data)
    return None


def exception_handler(exc, context):
    from rest_framework.views import exception_handler as drf_exception_handler

    request = context.get("request") if context else None
    lang = language_from_request(request)
    if isinstance(exc, HcoreError):
        return Response(
            {
                "error": {
                    "code": exc.code,
                    "message": translate(exc.message_key, lang),
                    "field": exc.field,
                }
            },
            status=exc.status_code,
        )
    response = drf_exception_handler(exc, context)
    if response is None:
        return None
    status = response.status_code
    if status == 401:
        code, key = "AUTH_REQUIRED", "auth_required"
    elif status == 403:
        code, key = "PERMISSION_DENIED", "permission"
    elif status == 404:
        code, key = "NOT_FOUND", "not_found"
    elif status == 429:
        code, key = "AUTH_RATE_LIMITED", "auth_rate"
    else:
        code, key = "VALIDATION", "validation"
    field = None
    flat = _flatten(response.data)
    if flat and code == "VALIDATION":
        field, detail = flat
        if field == "detail":
            field = None
        message = translate(key, lang)
        if detail and field:
            message = translate(key, lang)
    else:
        message = translate(key, lang)
    response.data = {"error": {"code": code, "message": message, "field": field}}
    return response
