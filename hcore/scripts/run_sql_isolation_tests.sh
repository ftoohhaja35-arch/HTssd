#!/usr/bin/env bash
# Apply the approved H-CORE schema and run the 52 isolation tests.
# LOCAL PostgreSQL only. Refuses any Supabase host. The shim must never run there.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -z "${DATABASE_URL:-}" ]]; then
  echo "Set DATABASE_URL to an EMPTY local PostgreSQL database."
  echo "Example: createdb hcore_sql_test && DATABASE_URL=postgresql://localhost/hcore_sql_test $0"
  exit 1
fi
case "$DATABASE_URL" in
  *supabase.co*|*supabase.com*)
    echo "Refusing to run. The local shim and these tests must not touch a Supabase project."
    exit 1
    ;;
esac
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/local/00_local_supabase_shim_TEST_ONLY.sql"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/migrations/0001_hcore_schema.sql"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$ROOT/database/migrations/0002_hcore_rls.sql"
psql "$DATABASE_URL" -f "$ROOT/database/tests/isolation_tests.sql"
