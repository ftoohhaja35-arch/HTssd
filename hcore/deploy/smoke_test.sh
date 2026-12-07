#!/bin/sh
# Post-deploy checks. Pass API_URL and FRONTEND_URL. No password is read or stored.
cd "$(dirname "$0")"
exec python3 ./smoke_test.py "$@"
