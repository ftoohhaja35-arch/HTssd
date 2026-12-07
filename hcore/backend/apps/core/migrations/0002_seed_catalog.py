from django.db import migrations


def forwards(apps, schema_editor):
    # Importing the live catalog is safe for this first release: the rows are
    # the approved HTS-DOC-04 seed and seed_catalog() is idempotent.
    from apps.core.catalog import seed_catalog

    seed_catalog()


def backwards(apps, schema_editor):
    Permission = apps.get_model("core", "Permission")
    Module = apps.get_model("core", "Module")
    Plan = apps.get_model("core", "Plan")
    Permission.objects.all().delete()
    Plan.objects.all().delete()
    Module.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(forwards, backwards)]
