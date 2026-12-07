"""Select settings from APP_ENV. Tests set DJANGO_SETTINGS_MODULE directly."""

import os

_env = os.environ.get("APP_ENV", "development")
if _env == "production":
    from .prod import *  # noqa: F403
elif _env == "test":
    from .test import *  # noqa: F403
else:
    from .dev import *  # noqa: F403
