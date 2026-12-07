import os

import pytest
from django.core.cache import cache

from apps.core.context import set_current_tenant_id


@pytest.fixture(autouse=True)
def _reset_runtime(settings, tmp_path):
    cache.clear()
    set_current_tenant_id(None)
    settings.MEDIA_ROOT = tmp_path
    yield
    cache.clear()
    set_current_tenant_id(None)


if os.environ.get("HCORE_TEST_DATABASE_URL"):
    # The disposable local role is not a superuser. Enforce the same guard as production.
    os.environ["HCORE_ENFORCE_NO_PUBLIC_CREATE"] = "1"

    @pytest.fixture(scope="session")
    def django_db_setup(
        request,
        django_test_environment,
        django_db_blocker,
        django_db_use_migrations,
        django_db_keepdb,
        django_db_createdb,
        django_db_modify_db_settings,
    ):
        """Migrate the local database in place. Do not CREATE DATABASE and do not drop it."""

        from urllib.parse import urlparse

        from django.core.management import call_command

        from apps.core.schema_guard import assert_hcore_layout

        url = os.environ["HCORE_TEST_DATABASE_URL"]
        host = (urlparse(url).hostname or "").lower()
        if host not in {"localhost", "127.0.0.1", "::1"}:
            raise RuntimeError("HCORE_TEST_DATABASE_URL must be local Postgres.")
        if not django_db_use_migrations:
            raise RuntimeError("Postgres schema tests run Django migrations.")
        allow = {item.strip() for item in os.environ.get("HCORE_TEST_PUBLIC_ALLOW", "").split(",") if item.strip()}
        with django_db_blocker.unblock():
            call_command("migrate", interactive=False, verbosity=request.config.option.verbose)
            assert_hcore_layout(public_allow=allow)
        yield
