from types import SimpleNamespace

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.core.catalog import seed_catalog
from apps.core.context import set_current_tenant_id
from apps.core.models import PlatformAdmin, Profile, TenantMember, UserAccount
from apps.core.services.tenants import create_tenant_with_owner

PASSWORD = "Password123"


@pytest.fixture(autouse=True)
def _isolation(tmp_path, settings):
    cache.clear()
    set_current_tenant_id(None)
    settings.MEDIA_ROOT = tmp_path
    yield
    set_current_tenant_id(None)
    cache.clear()


@pytest.fixture
def api():
    return APIClient()


def make_user(email, full_name, password=PASSWORD):
    account = UserAccount(email=email.lower(), is_active=True)
    account.set_password(password)
    account.save()
    Profile.objects.create(user=account, full_name=full_name, locale="ar")
    return account


def login(client, email, password=PASSWORD):
    response = client.post("/api/v1/auth/login/", {"email": email, "password": password}, format="json")
    assert response.status_code == 200, response.content
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    return response.data


def as_tenant(client, tenant_id):
    client.credentials(
        HTTP_AUTHORIZATION=client._credentials["HTTP_AUTHORIZATION"],
        HTTP_X_TENANT_ID=str(tenant_id),
    )


@pytest.fixture
def world(db):
    seed_catalog()
    hts = make_user("hts.admin@hcore.test", "مسؤول المنصة")
    PlatformAdmin.objects.create(user=hts, note="test")
    owner_a = make_user("owner.a@hcore.test", "مالك أ")
    owner_b = make_user("owner.b@hcore.test", "مالك ب")
    tenant_a = create_tenant_with_owner(
        actor_id=hts.id,
        slug="org-a",
        name="منظمة أ",
        name_en="Org A",
        owner_user_id=owner_a.id,
        plan_code="pilot",
    )
    tenant_b = create_tenant_with_owner(
        actor_id=hts.id,
        slug="org-b",
        name="منظمة ب",
        name_en="Org B",
        owner_user_id=owner_b.id,
        plan_code="lite",
    )
    return SimpleNamespace(
        hts=hts,
        owner_a=owner_a,
        owner_b=owner_b,
        tenant_a=tenant_a,
        tenant_b=tenant_b,
    )


def add_member(tenant, email, full_name, role_code, password=PASSWORD):
    from apps.core.models import Role

    account = make_user(email, full_name, password)
    role = Role.objects.unscoped().get(tenant=tenant, code=role_code)
    member = TenantMember.objects.unscoped().create(tenant=tenant, user=account, role=role, status="active")
    return account, member
