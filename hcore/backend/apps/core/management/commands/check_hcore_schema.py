"""Fail if Django's tables are not exclusively in schema hcore."""

from django.core.management.base import BaseCommand

from apps.core.schema_guard import assert_hcore_layout


class Command(BaseCommand):
    help = "Check that H-CORE tables live in schema hcore and this login cannot create objects in public."

    def add_arguments(self, parser):
        parser.add_argument(
            "--public-allow",
            action="append",
            default=None,
            help=(
                "Local checks only. When set, schema public may contain only these tables. "
                "Omit this on hts-portal: public belongs to the live HTS portal."
            ),
        )

    def handle(self, *args, **options):
        allowed = options["public_allow"]
        summary = assert_hcore_layout(public_allow=None if allowed is None else set(allowed))
        public = ",".join(summary["public_tables"]) or "-"
        self.stdout.write(
            f"check_hcore_schema: user={summary['user']} schema={summary['schema']} "
            f"tables={summary['tables']} public={public}"
        )
