from django.core.management.base import BaseCommand

from apps.core.catalog import seed_catalog


class Command(BaseCommand):
    help = "Insert modules, permissions, and plans from the approved catalog."

    def handle(self, *args, **options):
        seed_catalog()
        self.stdout.write(self.style.SUCCESS("H-CORE catalog seeded."))
