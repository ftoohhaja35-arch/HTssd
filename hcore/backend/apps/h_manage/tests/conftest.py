from types import SimpleNamespace

import pytest
from rest_framework.test import APIClient

from apps.core.models import PlatformAdmin
from apps.core.services.tenants import create_tenant_with_owner
from apps.core.tests.conftest import make_user


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def world(db):
    from apps.core.catalog import seed_catalog

    seed_catalog()
    hts = make_user("hts.admin@hcore.test", "مسؤول المنصة")
    PlatformAdmin.objects.create(user=hts, note="test")
    owner_a = make_user("owner.a@hcore.test", "مالك أ")
    owner_b = make_user("owner.b@hcore.test", "مالك ب")
    tenant_a = create_tenant_with_owner(
        actor_id=hts.id, slug="org-a", name="منظمة أ", name_en="Org A", owner_user_id=owner_a.id, plan_code="pilot"
    )
    tenant_b = create_tenant_with_owner(
        actor_id=hts.id, slug="org-b", name="منظمة ب", name_en="Org B", owner_user_id=owner_b.id, plan_code="lite"
    )
    return SimpleNamespace(hts=hts, owner_a=owner_a, owner_b=owner_b, tenant_a=tenant_a, tenant_b=tenant_b)
