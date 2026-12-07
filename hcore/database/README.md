# H-CORE database files

**Do not run these files on Supabase project hts-portal.** The approved deploy puts Django's tables in schema `hcore` by running `manage.py migrate` as role `hcore_app`. These SQL files create a different shape in that same schema and would collide with it. The shim must never run on Supabase.

These four SQL files are the approved HTS-DOC-04 schema. They were copied unchanged.

| File | Role |
|---|---|
| `local/00_local_supabase_shim_TEST_ONLY.sql` | Fake `auth.users` and roles for a **local** PostgreSQL only. Never run this on Supabase. |
| `migrations/0001_hcore_schema.sql` | 27 tables (Core Platform + H-Manage). |
| `migrations/0002_hcore_rls.sql` | ENABLE + FORCE row level security. |
| `tests/isolation_tests.sql` | 52 isolation tests. The script rolls back; it does not keep test rows. |

Run them only against an **empty local** database:

```bash
createdb hcore_sql_test
DATABASE_URL="postgresql://localhost/hcore_sql_test" bash scripts/run_sql_isolation_tests.sh
```

The script refuses a `supabase.co` host.

The Django app in `backend/` does **not** apply these files. `manage.py migrate` creates Django's tables in schema `hcore`. That is the approved path for project hts-portal. Do not point these SQL files and Django at the same schema.
