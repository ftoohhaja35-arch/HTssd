from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    label = "core"
    verbose_name = "H-CORE"

    def ready(self):
        from django.db.backends.signals import connection_created

        from apps.core.schema_guard import on_connection_created

        connection_created.connect(on_connection_created, dispatch_uid="hcore.search_path")
