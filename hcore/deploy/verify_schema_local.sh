#!/bin/sh
# Prove Django migrations land only in schema hcore on a disposable Postgres 17 container.
# This never connects to Supabase. The role mimics hcore_app: no superuser, no CREATE on public.
set -eu
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
BACKEND="$ROOT/backend"
PORT="${HCORE_PG_PORT:-54329}"
NAME="${HCORE_PG_CONTAINER:-hcore-pg17-verify}"
PY="${HCORE_PYTHON:-python3}"
DB_URL="postgresql://hcore_app:hcore_local_test@127.0.0.1:${PORT}/hcore_verify"
MISSING_URL="postgresql://hcore_app:hcore_local_test@127.0.0.1:${PORT}/hcore_missing"

if docker info >/dev/null 2>&1; then
  DOCKER=docker
elif sudo docker info >/dev/null 2>&1; then
  DOCKER="sudo docker"
else
  echo "Docker is required to run the local Postgres 17 schema check." >&2
  exit 1
fi

cleanup() {
  $DOCKER rm -f "$NAME" >/dev/null 2>&1 || true
}
trap cleanup EXIT
$DOCKER rm -f "$NAME" >/dev/null 2>&1 || true
$DOCKER run -d --name "$NAME" \
  -e POSTGRES_PASSWORD=postgres \
  -p "${PORT}:5432" \
  postgres:17 >/dev/null

ready=0
i=0
while [ "$i" -lt 40 ]; do
  if $DOCKER exec "$NAME" pg_isready -U postgres >/dev/null 2>&1; then
    ready=1
    break
  fi
  i=$((i + 1))
  sleep 1
done
if [ "$ready" -ne 1 ]; then
  echo "Postgres 17 did not become ready." >&2
  exit 1
fi

version="$($DOCKER exec "$NAME" postgres --version)"
echo "$version"
echo "$version" | grep -q " 17."

$DOCKER exec -i "$NAME" psql -U postgres -v ON_ERROR_STOP=1 <<'SQL'
CREATE DATABASE hcore_verify;
CREATE DATABASE hcore_missing;
CREATE ROLE hcore_app LOGIN PASSWORD 'hcore_local_test' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
ALTER ROLE hcore_app SET search_path TO hcore;
SQL

$DOCKER exec -i "$NAME" psql -U postgres -d hcore_verify -v ON_ERROR_STOP=1 <<'SQL'
CREATE SCHEMA hcore AUTHORIZATION postgres;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE hcore_verify TO hcore_app;
GRANT USAGE, CREATE ON SCHEMA hcore TO hcore_app;
CREATE TABLE public.canary_do_not_touch (id integer primary key);
INSERT INTO public.canary_do_not_touch (id) VALUES (1);
SQL

$DOCKER exec -i "$NAME" psql -U postgres -d hcore_missing -v ON_ERROR_STOP=1 <<'SQL'
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE hcore_missing TO hcore_app;
SQL

echo "--- ensure_hcore_schema must fail when the schema is absent ---"
set +e
missing_out="$(
  cd "$BACKEND" &&
  DATABASE_URL="$MISSING_URL" DATABASE_SSLMODE=disable \
  "$PY" manage.py ensure_hcore_schema 2>&1
)"
missing_code=$?
set -e
printf '%s\n' "$missing_out"
if [ "$missing_code" -eq 0 ]; then
  echo "expected ensure_hcore_schema to fail without schema hcore" >&2
  exit 1
fi
printf '%s\n' "$missing_out" | grep -q "cannot create schemas"

echo "--- pytest against schema hcore as hcore_app ---"
cd "$BACKEND"
HCORE_TEST_DATABASE_URL="$DB_URL" \
HCORE_TEST_PUBLIC_ALLOW=canary_do_not_touch \
DATABASE_SSLMODE=disable \
"$PY" -m pytest -q --tb=short

echo "--- public stays the canary; hcore holds the tables; no extension was added ---"
$DOCKER exec -i "$NAME" psql -U postgres -d hcore_verify -v ON_ERROR_STOP=1 <<'SQL'
SELECT version();
SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolinherit
FROM pg_roles WHERE rolname = 'hcore_app';
DO $$
DECLARE
  bad text;
BEGIN
  SELECT string_agg(table_schema || '.' || table_name, ', ' ORDER BY table_schema, table_name)
    INTO bad
  FROM information_schema.tables
  WHERE table_type = 'BASE TABLE'
    AND table_schema NOT IN ('pg_catalog', 'information_schema')
    AND NOT (
      table_schema = 'hcore'
      OR (table_schema = 'public' AND table_name = 'canary_do_not_touch')
    );
  IF bad IS NOT NULL THEN
    RAISE EXCEPTION 'unexpected tables: %', bad;
  END IF;
  IF (SELECT count(*) FROM information_schema.tables WHERE table_schema = 'hcore' AND table_type = 'BASE TABLE') < 1 THEN
    RAISE EXCEPTION 'schema hcore has no tables';
  END IF;
  IF (SELECT id FROM public.canary_do_not_touch) <> 1 THEN
    RAISE EXCEPTION 'canary row was modified';
  END IF;
  IF EXISTS (
    SELECT 1 FROM pg_extension WHERE extname <> 'plpgsql'
  ) THEN
    RAISE EXCEPTION 'a migration created an extension';
  END IF;
END $$;
SQL

echo "--- hcore_app cannot create in public ---"
set +e
denied="$($DOCKER exec "$NAME" \
  psql "postgresql://hcore_app:hcore_local_test@127.0.0.1/hcore_verify" \
  -c 'CREATE TABLE public.should_fail (id integer);' 2>&1)"
denied_code=$?
set -e
printf '%s\n' "$denied"
if [ "$denied_code" -eq 0 ]; then
  echo "hcore_app was able to create a table in public" >&2
  exit 1
fi
printf '%s\n' "$denied" | grep -qi "permission denied"

echo "local Postgres 17 schema check passed"
