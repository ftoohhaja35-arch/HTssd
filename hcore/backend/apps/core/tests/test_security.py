"""Access-control checks. Passing these does not mean the system is fully secure."""

import jwt
import pytest
from django.conf import settings

from apps.core.models import UserAccount
from apps.core.services.files import LocalStorage, validate_storage_key
from apps.core.tests.conftest import PASSWORD, add_member, as_tenant, login
from shared.errors import HcoreError


@pytest.mark.django_db
def test_anonymous_and_forged_tokens_are_rejected(api, world):
    assert api.get("/api/v1/manage/projects/").status_code == 401
    assert api.get("/api/v1/core/members/").status_code == 401
    forged = jwt.encode(
        {"sub": str(world.owner_a.id), "aud": "authenticated"},
        "wrong-secret-not-the-server-key-at-all",
        algorithm="HS256",
    )
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {forged}")
    assert api.get("/api/v1/me/").status_code == 401
    none_alg = jwt.encode({"sub": str(world.owner_a.id), "aud": "authenticated"}, "", algorithm="none")
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {none_alg}")
    assert api.get("/api/v1/me/").status_code == 401


@pytest.mark.django_db
def test_viewer_cannot_write_or_read_personal_data(api, world):
    viewer, _member = add_member(world.tenant_a, "view.sec@hcore.test", "مستعرض", "viewer")
    login(api, viewer.email)
    as_tenant(api, world.tenant_a.id)
    assert api.get("/api/v1/manage/beneficiaries/").status_code == 403
    assert api.get("/api/v1/manage/exports/beneficiaries.xlsx").status_code == 403
    created = api.post("/api/v1/manage/projects/", {"code": "NOPE", "name": "Nope"}, format="json")
    assert created.status_code == 403
    assert api.get("/api/v1/core/audit-logs/").status_code == 403
    assert api.get("/api/v1/manage/projects/").status_code == 200


@pytest.mark.django_db
def test_platform_admin_cannot_read_client_operations(api, world):
    login(api, world.hts.email)
    api.credentials(
        HTTP_AUTHORIZATION=api._credentials["HTTP_AUTHORIZATION"],
        HTTP_X_TENANT_ID=str(world.tenant_a.id),
    )
    assert api.get("/api/v1/manage/projects/").status_code == 403
    assert api.get("/api/v1/core/files/").status_code == 403
    assert api.get("/api/v1/core/audit-logs/").status_code == 403
    assert api.get("/api/v1/platform/tenants/").status_code == 200


@pytest.mark.django_db
def test_cross_tenant_expense_and_project_ids_do_not_leak(api, world):
    login(api, world.owner_a.email)
    as_tenant(api, world.tenant_a.id)
    project = api.post("/api/v1/manage/projects/", {"code": "SEC", "name": "Secret", "status": "active"}, format="json")
    assert project.status_code == 201, project.content
    login(api, world.owner_b.email)
    as_tenant(api, world.tenant_b.id)
    assert api.get(f"/api/v1/manage/projects/{project.json()['id']}/").status_code == 404
    assert api.patch(f"/api/v1/manage/projects/{project.json()['id']}/", {"name": "hacked"}, format="json").status_code == 404


@pytest.mark.django_db
def test_passwords_are_hashed_and_not_returned(api, world):
    login(api, world.owner_a.email)
    body = api.get("/api/v1/me/").json()
    assert "password" not in body
    stored = UserAccount.objects.get(email=world.owner_a.email)
    assert stored.password != PASSWORD
    assert stored.password.startswith("md5$") or stored.password.startswith("pbkdf2_")


@pytest.mark.django_db
def test_file_storage_rejects_path_escape(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    storage = LocalStorage()
    with pytest.raises(HcoreError):
        storage.path_for("../../etc/passwd")
    for key in ("../../etc/passwd", "/etc/passwd", "a/../../b", "..", "a\\b"):
        with pytest.raises(HcoreError):
            validate_storage_key(key)
    assert validate_storage_key("tenant/general/file.pdf") == "tenant/general/file.pdf"


@pytest.mark.django_db
def test_api_rate_limit(api, world, settings):
    settings.API_RATE_LIMIT = 2
    login(api, world.owner_a.email)
    assert api.get("/api/v1/me/").status_code == 200
    assert api.get("/api/v1/me/").status_code == 200
    blocked = api.get("/api/v1/me/")
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"


def test_settings_module_imports():
    assert settings.SECURE_CONTENT_TYPE_NOSNIFF is True
