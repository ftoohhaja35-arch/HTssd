"""Create one Pilot organization and print a one-time owner link when needed.

Reads no secrets from the repository. The caller must already be a platform
admin (see bootstrap_admin) and must pass the organization details as arguments.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.core.catalog import seed_catalog
from apps.core.models import PlatformAdmin, Role
from apps.core.services.members import issue_setup_invitation
from apps.core.services.tenants import create_tenant_with_owner, ensure_owner_account


class Command(BaseCommand):
    help = "Onboard one Pilot organization (HTS-DOC-12). Prints a setup link once if the owner has no password."

    def add_arguments(self, parser):
        parser.add_argument("--slug", required=True)
        parser.add_argument("--name", required=True)
        parser.add_argument("--owner-email", required=True)
        parser.add_argument("--owner-name", required=True)
        parser.add_argument("--name-en", default="")
        parser.add_argument("--country", default="SD")
        parser.add_argument("--plan", default="pilot")

    def handle(self, *args, **options):
        seed_catalog()
        admin = PlatformAdmin.objects.select_related("user").order_by("created_at").first()
        if admin is None:
            raise CommandError("No platform admin yet. Run bootstrap_admin first. Do not put the password in git.")
        account, _created = ensure_owner_account(email=options["owner_email"], full_name=options["owner_name"])
        tenant = create_tenant_with_owner(
            actor_id=admin.user_id,
            slug=options["slug"],
            name=options["name"],
            name_en=options["name_en"] or None,
            owner_user_id=account.id,
            plan_code=options["plan"],
            country_code=options["country"],
        )
        token = None
        account.refresh_from_db()
        if not account.has_usable_password():
            role = Role.objects.unscoped().get(tenant=tenant, code="owner")
            token = issue_setup_invitation(
                tenant=tenant, email=account.email, role=role, invited_by_id=admin.user_id
            )
        self.stdout.write(f"tenant_id={tenant.id}")
        self.stdout.write(f"slug={tenant.slug}")
        self.stdout.write(f"owner_email={account.email}")
        if token:
            self.stdout.write(f"setup_token={token}")
            self.stdout.write("Give this token to the owner once. It is not stored in clear text.")
        else:
            self.stdout.write("owner_has_password=yes")
        self.stdout.write(self.style.SUCCESS("Pilot organization is ready."))
