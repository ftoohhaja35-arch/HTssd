import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core.models import PlatformAdmin, Profile, Role, Subscription, Tenant, TenantMember, UserAccount
from apps.core.tests.conftest import make_user


@pytest.mark.django_db
def test_onboard_pilot_creates_org_roles_and_a_one_time_token(capsys):
    admin = make_user("hts.pilot@hcore.test", "مسؤول المنصة")
    PlatformAdmin.objects.create(user=admin)
    call_command(
        "onboard_pilot",
        slug="pilot-nyala",
        name="منظمة تجربة نيالا",
        owner_email="owner.pilot@hcore.test",
        owner_name="مالك التجربة",
        name_en="Nyala Pilot",
    )
    out = capsys.readouterr().out
    tenant = Tenant.objects.get(slug="pilot-nyala")
    assert tenant.status == "pilot"
    assert tenant.name_en == "Nyala Pilot"
    assert Role.objects.unscoped().filter(tenant=tenant, is_system=True).count() == 7
    owner = UserAccount.objects.get(email="owner.pilot@hcore.test")
    assert not owner.has_usable_password()
    assert TenantMember.objects.unscoped().filter(tenant=tenant, user=owner, role__code="owner").exists()
    assert "setup_token=" in out
    assert Profile.objects.filter(user=owner, full_name="مالك التجربة").exists()
    subscription = Subscription.objects.unscoped().filter(tenant=tenant).first()
    assert subscription is not None
    assert subscription.plan_id == "pilot"


@pytest.mark.django_db
def test_onboard_pilot_refuses_without_a_platform_admin():
    with pytest.raises(CommandError):
        call_command(
            "onboard_pilot",
            slug="no-admin",
            name="بدون مسؤول",
            owner_email="x@hcore.test",
            owner_name="شخص",
        )
