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
