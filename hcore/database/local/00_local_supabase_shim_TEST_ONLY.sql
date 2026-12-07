-- =============================================================================
-- HTS-DOC-04 | H-CORE | 00_local_supabase_shim_TEST_ONLY.sql
-- Version v1.0 | 2026-12-02 | Status: Pending Founder Approval
-- PURPOSE : Emulates the minimum Supabase objects (auth.users, auth.uid(),
--           roles anon/authenticated/service_role) so files 01-03 can be tested
--           on a plain local PostgreSQL 15+ (laptop).
-- WARNING : NEVER run this file on Supabase. Supabase already provides these.
-- Run as a superuser on an EMPTY local database.
-- =============================================================================
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then create role anon nologin noinherit; end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then create role authenticated nologin noinherit; end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then create role service_role nologin noinherit bypassrls; end if;
  -- Worst-case emulation of the migration owner: NOT superuser, NO bypassrls.
  if not exists (select 1 from pg_roles where rolname = 'hcore_owner') then create role hcore_owner login nosuperuser nobypassrls; end if;
end $$;

alter role hcore_owner login nosuperuser nobypassrls;
grant anon, authenticated, service_role to hcore_owner;

create schema if not exists auth;
create table if not exists auth.users (
  id uuid primary key default gen_random_uuid(),
  email text unique,
  created_at timestamptz not null default now()
);

create or replace function auth.uid() returns uuid
language sql stable as $$
  select coalesce(
    nullif(current_setting('request.jwt.claim.sub', true), ''),
    (nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub')
  )::uuid
$$;

grant usage on schema auth to anon, authenticated, service_role, hcore_owner;
grant select on auth.users to authenticated, service_role, hcore_owner;
grant insert, delete on auth.users to hcore_owner;
grant references on auth.users to hcore_owner;
grant execute on function auth.uid() to public;
do $$ begin execute format('grant create on database %I to hcore_owner', current_database()); end $$;
