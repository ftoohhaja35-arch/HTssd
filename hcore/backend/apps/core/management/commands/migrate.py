"""Run Django migrations only after schema hcore is available."""

from django.core.management.commands.migrate import Command as DjangoMigrateCommand

from apps.core.schema_guard import ensure_hcore_schema, refuse_unmanaged_hcore_tables


class Command(DjangoMigrateCommand):
    def handle(self, *args, **options):
        alias = options.get("database") or "default"
        ensure_hcore_schema(using=alias)
        refuse_unmanaged_hcore_tables(using=alias)
        return super().handle(*args, **options)
