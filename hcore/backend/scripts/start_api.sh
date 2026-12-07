#!/bin/sh
# Render free web services cannot use preDeployCommand (paid plans only).
# Migrations run here, before gunicorn binds, so a failed migration never serves traffic.
set -eu
cd "$(dirname "$0")/.."
export APP_ENV="${APP_ENV:-production}"
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.prod}"
python manage.py collectstatic --noinput
python manage.py ensure_hcore_schema
python manage.py migrate --noinput
python manage.py check_hcore_schema
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers 1 \
  --threads 2 \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
