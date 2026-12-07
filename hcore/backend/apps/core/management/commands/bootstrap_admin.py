"""Create the first HTS platform admin from the environment. No default password."""

import os

from django.core.management.base import BaseCommand, CommandError

from apps.core.catalog import seed_catalog
from apps.core.checks import require_email, validate_password
from apps.core.models import PlatformAdmin, Profile, UserAccount


class Command(BaseCommand):
    help = "Create an HTS platform admin. Reads BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD."

    def handle(self, *args, **options):
        email = os.environ.get("BOOTSTRAP_ADMIN_EMAIL", "")
        password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "")
        name = os.environ.get("BOOTSTRAP_ADMIN_NAME", "HTS Platform Admin")
        if not email or not password:
            raise CommandError("Set BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD. They are not stored in git.")
        email = require_email(email)
        validate_password(password)
        seed_catalog()
        account = UserAccount.objects.filter(email=email).first()
        if account is None:
            account = UserAccount(email=email, is_active=True)
            account.set_password(password)
            account.save()
            Profile.objects.create(user=account, full_name=name[:150], locale="ar")
        else:
            account.set_password(password)
            account.save(update_fields=["password"])
        PlatformAdmin.objects.get_or_create(user=account)
        self.stdout.write(self.style.SUCCESS(f"Platform admin ready for {email}"))
        self.stdout.write("The password was read from the environment and was not written to disk.")
