"""Acceptance tests for auth, RBAC, tenant isolation, and audit logs.

H-Manage behaviour (projects, expenses, beneficiaries) is covered by the SQL
suite in hcore/database/tests, not here.
"""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.catalog import PERMISSIONS, ROLE_PERMISSIONS, expand_permissions
from apps.core.context import set_current_tenant_id
from apps.core.db_session import apply_rls_context
from apps.core.models import AuditLog, Invitation, Role, RolePermission, StoredFile
from apps.core.services.notifications import notify
from apps.core.tests.conftest import PASSWORD, add_member, as_tenant, login

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def _pdf(name="note.pdf"):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile(name, PDF, content_type="application/pdf")


@pytest.mark.django_db
def test_health_and_catalog(api):
    health = api.get("/api/v1/health/")
    assert health.status_code == 200
    assert health.json()["service"] == "H-CORE API"
    assert health.json()["status"] == "ok"
    schema = api.get("/api/v1/schema/")
    assert schema.status_code == 200
    assert b"/api/v1/core/audit-logs/" in schema.content


@pytest.mark.django_db
def test_login_hides_whether_the_account_exists(api, world):
    unknown = api.post("/api/v1/auth/login/", {"email": "nobody@hcore.test", "password": PASSWORD}, format="json")
    wrong = api.post(
        "/api/v1/auth/login/",
        {"email": world.owner_a.email, "password": "WrongPassword1"},
        format="json",
    )
    assert unknown.status_code == 401
    assert wrong.status_code == 401
    assert unknown.json()["error"]["message"] == wrong.json()["error"]["message"]
    assert "غير صحيحة" in unknown.json()["error"]["message"]
    english = api.post(
        "/api/v1/auth/login/",
        {"email": "nobody@hcore.test", "password": PASSWORD},
        format="json",
        HTTP_ACCEPT_LANGUAGE="en",
    )
    assert english.json()["error"]["message"] == "The email or password is incorrect."


@pytest.mark.django_db
def test_login_locks_after_five_failures(api, world):
    for _ in range(5):
        response = api.post(
            "/api/v1/auth/login/",
            {"email": world.owner_a.email, "password": "WrongPassword1"},
            format="json",
        )
        assert response.status_code == 401
    blocked = api.post(
        "/api/v1/auth/login/",
        {"email": world.owner_a.email, "password": PASSWORD},
        format="json",
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "AUTH_RATE_LIMITED"


@pytest.mark.django_db
def test_refresh_rotates_and_logout_revokes(api, world):
    first = login(api, world.owner_a.email)
    refreshed = api.post("/api/v1/auth/refresh/", {"refresh": first["refresh"]}, format="json")
    assert refreshed.status_code == 200
    old = api.post("/api/v1/auth/refresh/", {"refresh": first["refresh"]}, format="json")
    assert old.status_code == 401
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.data['access']}")
    gone = api.post("/api/v1/auth/logout/", {"refresh": refreshed.data["refresh"]}, format="json")
    assert gone.status_code == 200
    again = api.post("/api/v1/auth/refresh/", {"refresh": refreshed.data["refresh"]}, format="json")
    assert again.status_code == 401


@pytest.mark.django_db
def test_me_and_only_own_tenants(api, world):
    login(api, world.owner_a.email)
    me = api.get("/api/v1/me/")
    assert me.status_code == 200
    assert me.json()["email"] == world.owner_a.email
    assert me.json()["is_platform_admin"] is False
    tenants = api.get("/api/v1/me/tenants/")
    ids = {row["tenant_id"] for row in tenants.json()["results"]}
    assert ids == {str(world.tenant_a.id)}
    assert tenants.json()["results"][0]["role"] == "owner"


@pytest.mark.django_db
def test_platform_admin_creates_tenant_with_seven_roles_and_pilot(api, world):
    login(api, world.hts.email)
    created = api.post(
        "/api/v1/platform/tenants/",
        {
            "slug": "new-relief",
            "name": "إغاثة جديدة",
            "owner_email": "new.owner@hcore.test",
            "owner_full_name": "مالك جديد",
            "plan_code": "pilot",
        },
        format="json",
    )
    assert created.status_code == 201, created.content
    body = created.json()
    assert body["status"] == "pilot"
    assert body["subscription"]["plan_code"] == "pilot"
    assert body["setup_token"]
    ends = timezone.datetime.fromisoformat(body["subscription"]["ends_on"]).date()
    assert ends == timezone.localdate() + timedelta(days=90)
    from apps.core.models import Tenant

    tenant = Tenant.objects.get(slug="new-relief")
    roles = set(Role.objects.unscoped().filter(tenant=tenant).values_list("code", flat=True))
    assert roles == set(ROLE_PERMISSIONS)
    assert Role.objects.unscoped().filter(tenant=tenant, is_system=True).count() == 7
    for code, grants in ROLE_PERMISSIONS.items():
        expected = len(expand_permissions(grants))
        role = Role.objects.unscoped().get(tenant=tenant, code=code)
        assert RolePermission.objects.unscoped().filter(role=role).count() == expected
    assert len(PERMISSIONS) == 37
    # The new owner sets a password from the one-time link, then can sign in.
    accepted = api.post(
        "/api/v1/auth/invitations/accept/",
        {"token": body["setup_token"], "full_name": "مالك جديد", "password": PASSWORD},
        format="json",
    )
    assert accepted.status_code == 200, accepted.content
    fresh = APIClient()
    logged = fresh.post(
        "/api/v1/auth/login/",
        {"email": "new.owner@hcore.test", "password": PASSWORD},
        format="json",
    )
    assert logged.status_code == 200


@pytest.mark.django_db
def test_non_admin_cannot_create_tenant_and_admin_sees_no_files(api, world):
    login(api, world.owner_a.email)
    denied = api.post(
        "/api/v1/platform/tenants/",
        {"slug": "nope-org", "name": "لا", "owner_email": "x@hcore.test", "owner_full_name": "شخص ما"},
        format="json",
    )
    assert denied.status_code == 403
    login(api, world.hts.email)
    listing = api.get("/api/v1/platform/tenants/")
    assert listing.status_code == 200
    assert {row["slug"] for row in listing.json()["results"]} >= {"org-a", "org-b"}
    assert "storage_path" not in listing.content.decode()
    as_tenant(api, world.tenant_a.id)
    files = api.get("/api/v1/core/files/")
    assert files.status_code == 403
    audit = api.get("/api/v1/core/audit-logs/")
    assert audit.status_code == 403


@pytest.mark.django_db
def test_rbac_viewer_field_admin_and_last_owner(api, world):
    viewer, _ = add_member(world.tenant_a, "viewer.a@hcore.test", "مستعرض", "viewer")
    field, field_member = add_member(world.tenant_a, "field.a@hcore.test", "ميداني", "field_officer")
    admin, _ = add_member(world.tenant_a, "admin.a@hcore.test", "مدير", "admin")

    login(api, viewer.email)
    as_tenant(api, world.tenant_a.id)
    assert api.get("/api/v1/core/members/").status_code == 403
    assert api.get("/api/v1/core/audit-logs/").status_code == 403
    assert api.get("/api/v1/core/dashboard/").status_code == 200

    login(api, field.email)
    as_tenant(api, world.tenant_a.id)
    escalate = api.patch(
        f"/api/v1/core/members/{field_member.id}/",
        {"role_code": "admin"},
        format="json",
    )
    assert escalate.status_code == 403

    login(api, admin.email)
    as_tenant(api, world.tenant_a.id)
    grant_owner = api.patch(
        f"/api/v1/core/members/{field_member.id}/",
        {"role_code": "owner"},
        format="json",
    )
    assert grant_owner.status_code == 403
    assert grant_owner.json()["error"]["code"] == "PERMISSION_DENIED"

    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    from apps.core.models import TenantMember

    owner_member = TenantMember.objects.unscoped().get(tenant=world.tenant_a, user=world.owner_a)
    demote = api.patch(
        f"/api/v1/core/members/{owner_member.id}/",
        {"status": "suspended"},
        format="json",
    )
    assert demote.status_code == 409
    assert demote.json()["error"]["code"] == "CONFLICT"

    owner_role = Role.objects.unscoped().get(tenant=world.tenant_a, code="owner")
    remove = api.delete(f"/api/v1/core/roles/{owner_role.id}/")
    assert remove.status_code == 403


@pytest.mark.django_db
def test_invitation_stores_hash_only_and_rejects_a_second_open_invite(api, world):
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    created = api.post(
        "/api/v1/core/members/",
        {"email": "fatima@hcore.test", "role_code": "field_officer"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="invite-fatima-1",
    )
    assert created.status_code == 201, created.content
    token = created.json()["token"]
    saved = Invitation.objects.unscoped().get(id=created.json()["id"])
    assert saved.token_hash != token
    assert token not in saved.token_hash
    assert len(saved.token_hash) == 64
    replay = api.post(
        "/api/v1/core/members/",
        {"email": "fatima@hcore.test", "role_code": "field_officer"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="invite-fatima-1",
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == created.json()["id"]
    assert Invitation.objects.unscoped().filter(tenant=world.tenant_a, email="fatima@hcore.test").count() == 1
    duplicate = api.post(
        "/api/v1/core/members/",
        {"email": "fatima@hcore.test", "role_code": "viewer"},
        format="json",
    )
    assert duplicate.status_code == 409
    accepted = api.post(
        "/api/v1/auth/invitations/accept/",
        {"token": token, "full_name": "فاطمة أحمد", "password": PASSWORD},
        format="json",
    )
    assert accepted.status_code == 200
    expired = saved
    expired.refresh_from_db()
    assert expired.accepted_at is not None


@pytest.mark.django_db
def test_tenant_a_cannot_read_or_write_tenant_b(api, world):
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    uploaded = api.post("/api/v1/core/files/", {"file": _pdf("a.pdf"), "category": "report"}, format="multipart")
    assert uploaded.status_code == 201, uploaded.content
    file_a = uploaded.json()["id"]
    assert uploaded.json()["storage_path"].startswith(f"{world.tenant_a.id}/")

    login(api, world.owner_b.email)
    as_tenant(api, world.tenant_b.id)
    uploaded_b = api.post("/api/v1/core/files/", {"file": _pdf("b.pdf"), "category": "report"}, format="multipart")
    assert uploaded_b.status_code == 201
    file_b = uploaded_b.json()["id"]
    notify(
        tenant=world.tenant_b,
        recipient_id=world.owner_b.id,
        type="system",
        title="تنبيه ب",
        body="خاص بالمؤسسة ب",
    )

    login(api, world.owner_a.email)
    stolen_header = api.get("/api/v1/core/members/", HTTP_X_TENANT_ID=str(world.tenant_b.id))
    assert stolen_header.status_code == 403
    stolen_files = api.get("/api/v1/core/files/", HTTP_X_TENANT_ID=str(world.tenant_b.id))
    assert stolen_files.status_code == 403
    stolen_notes = api.get("/api/v1/core/notifications/", HTTP_X_TENANT_ID=str(world.tenant_b.id))
    assert stolen_notes.status_code == 403
    stolen_audit = api.get("/api/v1/core/audit-logs/", HTTP_X_TENANT_ID=str(world.tenant_b.id))
    assert stolen_audit.status_code == 403
    stolen_write = api.post(
        "/api/v1/core/members/",
        {"email": "intruder@hcore.test", "role_code": "viewer"},
        format="json",
        HTTP_X_TENANT_ID=str(world.tenant_b.id),
    )
    assert stolen_write.status_code == 403

    as_tenant(api, world.tenant_a.id)
    own_files = api.get("/api/v1/core/files/")
    assert own_files.status_code == 200
    assert [row["id"] for row in own_files.json()["results"]] == [file_a]
    download_b = api.get(f"/api/v1/core/files/{file_b}/download/")
    assert download_b.status_code == 404
    delete_b = api.delete(f"/api/v1/core/files/{file_b}/")
    assert delete_b.status_code == 404
    # A client-supplied tenant id cannot redirect the write.
    invited = api.post(
        "/api/v1/core/members/",
        {"email": "stay.here@hcore.test", "role_code": "viewer", "tenant_id": str(world.tenant_b.id)},
        format="json",
    )
    assert invited.status_code == 201
    assert Invitation.objects.unscoped().get(email="stay.here@hcore.test").tenant_id == world.tenant_a.id

    set_current_tenant_id(world.tenant_a.id)
    assert StoredFile.objects.filter(id=file_b).count() == 0
    assert StoredFile.objects.count() == 1
    set_current_tenant_id(None)
    assert StoredFile.objects.count() == 0
    assert StoredFile.objects.unscoped().count() == 2


@pytest.mark.django_db
def test_notifications_are_private_and_content_is_fixed(api, world):
    notify(
        tenant=world.tenant_a,
        recipient_id=world.owner_a.id,
        type="member_invited",
        title="دعوة",
        body="نص ثابت",
    )
    other, _ = add_member(world.tenant_a, "other.a@hcore.test", "عضو آخر", "admin")
    notify(
        tenant=world.tenant_a,
        recipient_id=other.id,
        type="system",
        title="للعضو الآخر",
        body="سري",
    )
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    listing = api.get("/api/v1/core/notifications/")
    titles = [row["title"] for row in listing.json()["results"]]
    assert titles == ["دعوة"]
    note_id = listing.json()["results"][0]["id"]
    changed = api.patch(
        f"/api/v1/core/notifications/{note_id}/",
        {"read": True, "title": "مخترق"},
        format="json",
    )
    assert changed.status_code == 403
    marked = api.patch(f"/api/v1/core/notifications/{note_id}/", {"read": True}, format="json")
    assert marked.status_code == 200
    assert marked.json()["read_at"]
    assert marked.json()["title"] == "دعوة"


@pytest.mark.django_db
def test_audit_log_is_append_only_and_records_login(api, world):
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    listing = api.get("/api/v1/core/audit-logs/")
    assert listing.status_code == 200
    actions = {row["action"] for row in listing.json()["results"]}
    assert "LOGIN" in actions
    assert "INSERT" in actions
    missing = api.post("/api/v1/core/audit-logs/", {"action": "DELETE"}, format="json")
    assert missing.status_code == 405
    row = AuditLog.objects.unscoped().filter(tenant=world.tenant_a).first()
    with pytest.raises(PermissionError):
        row.action = "DELETE"
        row.save()
    with pytest.raises(PermissionError):
        AuditLog.objects.unscoped().filter(tenant=world.tenant_a).update(action="DELETE")
    with pytest.raises(PermissionError):
        AuditLog.objects.unscoped().filter(tenant=world.tenant_a).delete()
    # Owner A does not see tenant B's audit rows.
    foreign = AuditLog.objects.unscoped().filter(tenant=world.tenant_b).count()
    assert foreign >= 1
    visible = [item["id"] for item in listing.json()["results"]]
    foreign_ids = set(AuditLog.objects.unscoped().filter(tenant=world.tenant_b).values_list("id", flat=True))
    assert foreign_ids.isdisjoint(visible)


@pytest.mark.django_db
def test_suspended_tenant_can_read_but_not_write(api, world):
    from apps.core.services.tenants import set_tenant_status

    set_tenant_status(actor_id=world.hts.id, tenant=world.tenant_a, status="suspended", confirm_slug="org-a")
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    assert api.get("/api/v1/core/dashboard/").status_code == 200
    assert api.get("/api/v1/core/members/").status_code == 200
    blocked = api.post(
        "/api/v1/core/members/",
        {"email": "late@hcore.test", "role_code": "viewer"},
        format="json",
    )
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "TENANT_SUSPENDED"


@pytest.mark.django_db
def test_settings_keep_hts_identity_and_reject_a_pale_accent(api, world):
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    status_change = api.patch("/api/v1/core/organization/", {"status": "archived", "name": "اسم جديد"}, format="json")
    assert status_change.status_code == 403
    pale = api.patch("/api/v1/core/organization/", {"brand_accent_color": "#FFFFFF"}, format="json")
    assert pale.status_code == 400
    bad = api.patch("/api/v1/core/organization/", {"brand_accent_color": "teal"}, format="json")
    assert bad.status_code == 400
    ok = api.patch(
        "/api/v1/core/organization/",
        {"name": "منظمة الأمل", "brand_accent_color": "#0F766E"},
        format="json",
    )
    assert ok.status_code == 200, ok.content
    assert ok.json()["name"] == "منظمة الأمل"
    assert ok.json()["brand_accent_color"] == "#0F766E"
    assert ok.json()["status"] == "pilot"
    assert ok.json()["slug"] == "org-a"


@pytest.mark.django_db
def test_files_reject_bad_types_and_keep_the_tenant_prefix(api, world):
    from django.core.files.uploadedfile import SimpleUploadedFile

    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    exe = SimpleUploadedFile("run.exe", b"MZ-not-really", content_type="application/x-msdownload")
    rejected = api.post("/api/v1/core/files/", {"file": exe}, format="multipart")
    assert rejected.status_code == 400
    empty = SimpleUploadedFile("empty.pdf", b"", content_type="application/pdf")
    assert api.post("/api/v1/core/files/", {"file": empty}, format="multipart").status_code == 400
    lied = SimpleUploadedFile("lie.pdf", b"this is not a pdf", content_type="application/pdf")
    assert api.post("/api/v1/core/files/", {"file": lied}, format="multipart").status_code == 400
    stored = api.post("/api/v1/core/files/", {"file": _pdf(), "category": "report"}, format="multipart")
    assert stored.status_code == 201
    assert stored.json()["storage_path"].startswith(str(world.tenant_a.id) + "/")
    assert len(stored.json()["sha256"]) == 64
    downloaded = api.get(f"/api/v1/core/files/{stored.json()['id']}/download/")
    assert downloaded.status_code == 200
    body = b"".join(downloaded.streaming_content)
    assert body.startswith(b"%PDF")


@pytest.mark.django_db
def test_custom_role_and_rls_hook_stays_off(api, world):
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    created = api.post(
        "/api/v1/core/roles/",
        {
            "code": "data_clerk",
            "name": "Data clerk",
            "name_ar": "مدخل بيانات",
            "permission_codes": ["files.read", "members.read"],
        },
        format="json",
    )
    assert created.status_code == 201, created.content
    assert created.json()["is_system"] is False
    assert apply_rls_context(world.owner_a.id) == {"applied": False, "reason": "disabled"}


@pytest.mark.django_db
def test_dashboard_lists_core_as_available_and_h_manage_as_not_built(api, world):
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    dashboard = api.get("/api/v1/core/dashboard/")
    assert dashboard.status_code == 200
    modules = {row["code"]: row for row in dashboard.json()["modules"]}
    assert modules["core"]["available"] is True
    assert modules["h_manage"]["available"] is False
    assert modules["h_manage"]["catalog_status"] == "active"
    assert dashboard.json()["counts"]["members_active"] == 1
    assert "recent_audit" in dashboard.json()
