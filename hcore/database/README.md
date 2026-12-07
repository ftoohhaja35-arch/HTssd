# H-CORE database files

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

The Django app in `backend/` does **not** apply these files. Its own migrations create the Core Platform tables for a laptop (SQLite or plain PostgreSQL) without RLS. Connecting Django to this SQL schema is pending decisions P-01 and P-03. Do not point both at the same database.
