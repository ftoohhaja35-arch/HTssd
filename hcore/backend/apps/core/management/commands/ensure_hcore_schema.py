"""Make sure schema hcore exists without requiring a superuser."""

from django.core.management.base import BaseCommand

from apps.core.schema_guard import ensure_hcore_schema


class Command(BaseCommand):
    help = (
        "Create schema hcore when this login is allowed to. "
        "If the login cannot create schemas, succeed only when hcore already exists. "
        "Does not create, alter, or drop objects in public."
    )

    def handle(self, *args, **options):
        result = ensure_hcore_schema()
        self.stdout.write(f"ensure_hcore_schema: {result}")
