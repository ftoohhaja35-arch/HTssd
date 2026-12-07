-- =============================================================================
-- HTS – HUMANITARIAN TECH SOLUTIONS | H-CORE
-- Document  : HTS-DOC-04 – H-CORE Database Design | File 2/3: 02_hcore_rls_policies.sql
-- Version   : v1.0 | Date: 2026-12-02
-- Status    : DRAFT – Pending Founder Approval (DO NOT RUN ON PRODUCTION)
-- Requires  : 01_hcore_schema.sql
-- Model     : Deny-by-default. ENABLE + FORCE ROW LEVEL SECURITY on every table.
--             Policies call auth.uid() via (select ...) inside SECURITY DEFINER helpers,
--             and use the  tenant_id IN (SELECT helper(...))  pattern so the helper is
--             evaluated ONCE per statement (initPlan), not once per row.
-- Roles     : anon            -> no access at all
--             authenticated   -> access only through policies below
--             service_role    -> BYPASSRLS (Django admin / background jobs only, never in browser)
--             <migration owner> (postgres on Supabase) -> narrow internal policies so
--               SECURITY DEFINER helpers keep working even under FORCE RLS.
-- =============================================================================
begin;
set local search_path = '';

-- -----------------------------------------------------------------------------
-- 1. PRIVILEGES (defense in depth: grants + RLS)
-- -----------------------------------------------------------------------------
revoke all on schema hcore, hcore_private from public;
revoke all on all tables in schema hcore from public, anon;
revoke all on all functions in schema hcore_private from public, anon;
revoke all on all functions in schema hcore from public, anon;

grant usage on schema hcore to authenticated, service_role;
grant usage on schema hcore_private to authenticated, service_role;

grant select, insert, update, delete on all tables in schema hcore to authenticated;
grant all on all tables in schema hcore to service_role;
grant usage, select on all sequences in schema hcore to service_role;

-- catalogs & audit are read-only for end users
revoke insert, update, delete on hcore.modules, hcore.permissions, hcore.plans, hcore.audit_logs from authenticated;
-- tenants: only safe columns are updatable by tenant admins (slug/status/created_by are HTS-controlled)
revoke update on hcore.tenants from authenticated;
grant update (name, name_en, org_type, country_code, default_locale, timezone, base_currency, logo_path, brand_accent_color)
  on hcore.tenants to authenticated;
-- notifications: recipient may only mark as read
revoke insert, update on hcore.notifications from authenticated;
grant update (read_at) on hcore.notifications to authenticated;

grant execute on function hcore_private.is_platform_admin()            to authenticated, service_role;
grant execute on function hcore_private.user_tenant_ids()              to authenticated, service_role;
grant execute on function hcore_private.tenants_with_permission(text)  to authenticated, service_role;
grant execute on function hcore_private.has_permission(uuid, text)     to authenticated, service_role;
grant execute on function hcore_private.shares_tenant_with(uuid)       to authenticated, service_role;
grant execute on function hcore_private.purge_audit_logs(interval)     to service_role;
grant execute on function hcore.create_tenant_with_owner(text, text, uuid, text, text) to authenticated, service_role;

-- -----------------------------------------------------------------------------
-- 2. ENABLE + FORCE RLS ON EVERY TABLE IN SCHEMA hcore
-- -----------------------------------------------------------------------------
do $$
declare r record;
begin
  for r in select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
           where n.nspname = 'hcore' and c.relkind in ('r','p') loop
    execute format('alter table hcore.%I enable row level security', r.relname);
    execute format('alter table hcore.%I force row level security', r.relname);
  end loop;
end $$;

-- -----------------------------------------------------------------------------
-- 3. GLOBAL CATALOGS (read-only for signed-in users)
-- -----------------------------------------------------------------------------
create policy modules_select_authenticated on hcore.modules for select to authenticated using (true);
create policy permissions_select_authenticated on hcore.permissions for select to authenticated using (true);
create policy plans_select_authenticated on hcore.plans for select to authenticated using (true);

-- -----------------------------------------------------------------------------
-- 4. CORE PLATFORM
-- -----------------------------------------------------------------------------
-- tenants
create policy tenants_select on hcore.tenants for select to authenticated
  using (id in (select hcore_private.user_tenant_ids()) or (select hcore_private.is_platform_admin()));
create policy tenants_insert_platform_admin on hcore.tenants for insert to authenticated
  with check ((select hcore_private.is_platform_admin()));
create policy tenants_update on hcore.tenants for update to authenticated
  using (id in (select hcore_private.tenants_with_permission('settings.manage')) or (select hcore_private.is_platform_admin()))
  with check (id in (select hcore_private.tenants_with_permission('settings.manage')) or (select hcore_private.is_platform_admin()));
-- (no DELETE policy: tenant deletion = HTS procedure via service_role after export + retention check)

-- profiles
create policy profiles_select on hcore.profiles for select to authenticated
  using (id = (select auth.uid()) or hcore_private.shares_tenant_with(id));
create policy profiles_insert_self on hcore.profiles for insert to authenticated
  with check (id = (select auth.uid()));
create policy profiles_update_self on hcore.profiles for update to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));

-- platform_admins (a user can only see whether HE is an admin)
create policy platform_admins_select_self on hcore.platform_admins for select to authenticated
  using (user_id = (select auth.uid()));

-- tenant_modules
create policy tenant_modules_select on hcore.tenant_modules for select to authenticated
  using (tenant_id in (select hcore_private.user_tenant_ids()) or (select hcore_private.is_platform_admin()));
create policy tenant_modules_write_platform_admin on hcore.tenant_modules for all to authenticated
  using ((select hcore_private.is_platform_admin())) with check ((select hcore_private.is_platform_admin()));

-- subscriptions
create policy subscriptions_select on hcore.subscriptions for select to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('subscription.read')) or (select hcore_private.is_platform_admin()));
create policy subscriptions_insert_platform_admin on hcore.subscriptions for insert to authenticated
  with check ((select hcore_private.is_platform_admin()));
create policy subscriptions_update_platform_admin on hcore.subscriptions for update to authenticated
  using ((select hcore_private.is_platform_admin())) with check ((select hcore_private.is_platform_admin()));

-- roles
create policy roles_select on hcore.roles for select to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('members.read')) or tenant_id in (select hcore_private.tenants_with_permission('roles.manage')));
create policy roles_insert on hcore.roles for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('roles.manage')));
create policy roles_update on hcore.roles for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('roles.manage'))) with check (tenant_id in (select hcore_private.tenants_with_permission('roles.manage')));
create policy roles_delete on hcore.roles for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('roles.manage')));

-- role_permissions
create policy role_permissions_select on hcore.role_permissions for select to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('members.read')) or tenant_id in (select hcore_private.tenants_with_permission('roles.manage')));
create policy role_permissions_insert on hcore.role_permissions for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('roles.manage')));
create policy role_permissions_delete on hcore.role_permissions for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('roles.manage')));

-- tenant_members (a user always sees his OWN memberships => tenant switcher)
create policy tenant_members_select on hcore.tenant_members for select to authenticated
  using (user_id = (select auth.uid()) or tenant_id in (select hcore_private.tenants_with_permission('members.read')));
create policy tenant_members_insert on hcore.tenant_members for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('members.manage')));
create policy tenant_members_update on hcore.tenant_members for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('members.manage'))) with check (tenant_id in (select hcore_private.tenants_with_permission('members.manage')));
create policy tenant_members_delete on hcore.tenant_members for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('members.manage')));

-- invitations
create policy invitations_select on hcore.invitations for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('members.manage')));
create policy invitations_insert on hcore.invitations for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('members.manage')));
create policy invitations_update on hcore.invitations for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('members.manage'))) with check (tenant_id in (select hcore_private.tenants_with_permission('members.manage')));
create policy invitations_delete on hcore.invitations for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('members.manage')));

-- notifications (recipient only; created by backend/service_role)
create policy notifications_select_own on hcore.notifications for select to authenticated
  using (recipient_user_id = (select auth.uid()) and tenant_id in (select hcore_private.user_tenant_ids()));
create policy notifications_update_own on hcore.notifications for update to authenticated
  using (recipient_user_id = (select auth.uid()) and tenant_id in (select hcore_private.user_tenant_ids()))
  with check (recipient_user_id = (select auth.uid()));
create policy notifications_delete_own on hcore.notifications for delete to authenticated
  using (recipient_user_id = (select auth.uid()));

-- audit_logs (read-only for auditors of that tenant; writes only by audit trigger)
create policy audit_logs_select on hcore.audit_logs for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('audit.read')));

-- -----------------------------------------------------------------------------
-- 5. H-MANAGE (uniform pattern: read / write / delete permission per resource)
-- -----------------------------------------------------------------------------
-- donors
create policy donors_select on hcore.donors for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('donors.read')));
create policy donors_insert on hcore.donors for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('donors.write')));
create policy donors_update on hcore.donors for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('donors.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('donors.write')));
create policy donors_delete on hcore.donors for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('donors.delete')));

-- projects
create policy projects_select on hcore.projects for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('projects.read')));
create policy projects_insert on hcore.projects for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('projects.write')));
create policy projects_update on hcore.projects for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('projects.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('projects.write')));
create policy projects_delete on hcore.projects for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('projects.delete')));

-- staff
create policy staff_select on hcore.staff for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('staff.read')));
create policy staff_insert on hcore.staff for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('staff.write')));
create policy staff_update on hcore.staff for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('staff.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('staff.write')));
create policy staff_delete on hcore.staff for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('staff.delete')));

-- teams
create policy teams_select on hcore.teams for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('teams.read')));
create policy teams_insert on hcore.teams for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('teams.write')));
create policy teams_update on hcore.teams for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('teams.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('teams.write')));
create policy teams_delete on hcore.teams for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('teams.delete')));

-- team_members
create policy team_members_select on hcore.team_members for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('teams.read')));
create policy team_members_insert on hcore.team_members for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('teams.write')));
create policy team_members_update on hcore.team_members for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('teams.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('teams.write')));
create policy team_members_delete on hcore.team_members for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('teams.write')));

-- activities
create policy activities_select on hcore.activities for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('activities.read')));
create policy activities_insert on hcore.activities for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('activities.write')));
create policy activities_update on hcore.activities for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('activities.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('activities.write')));
create policy activities_delete on hcore.activities for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('activities.delete')));

-- beneficiaries
create policy beneficiaries_select on hcore.beneficiaries for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.read')));
create policy beneficiaries_insert on hcore.beneficiaries for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write')));
create policy beneficiaries_update on hcore.beneficiaries for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write')));
create policy beneficiaries_delete on hcore.beneficiaries for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.delete')));

-- project_beneficiaries
create policy project_beneficiaries_select on hcore.project_beneficiaries for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.read')));
create policy project_beneficiaries_insert on hcore.project_beneficiaries for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write')));
create policy project_beneficiaries_update on hcore.project_beneficiaries for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write')));
create policy project_beneficiaries_delete on hcore.project_beneficiaries for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write')));

-- activity_beneficiaries
create policy activity_beneficiaries_select on hcore.activity_beneficiaries for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.read')));
create policy activity_beneficiaries_insert on hcore.activity_beneficiaries for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write')));
create policy activity_beneficiaries_update on hcore.activity_beneficiaries for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write')));
create policy activity_beneficiaries_delete on hcore.activity_beneficiaries for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('beneficiaries.write')));

-- budgets
create policy budgets_select on hcore.budgets for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('budgets.read')));
create policy budgets_insert on hcore.budgets for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('budgets.write')));
create policy budgets_update on hcore.budgets for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('budgets.write')) or tenant_id in (select hcore_private.tenants_with_permission('budgets.approve')))
  with check (tenant_id in (select hcore_private.tenants_with_permission('budgets.write')) or tenant_id in (select hcore_private.tenants_with_permission('budgets.approve')));
create policy budgets_delete on hcore.budgets for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('budgets.delete')) and status = 'draft');

-- budget_lines
create policy budget_lines_select on hcore.budget_lines for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('budgets.read')));
create policy budget_lines_insert on hcore.budget_lines for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('budgets.write')));
create policy budget_lines_update on hcore.budget_lines for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('budgets.write'))) with check (tenant_id in (select hcore_private.tenants_with_permission('budgets.write')));
create policy budget_lines_delete on hcore.budget_lines for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('budgets.write')));

-- expenses
create policy expenses_select on hcore.expenses for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('expenses.read')));
create policy expenses_insert on hcore.expenses for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('expenses.write')));
create policy expenses_update on hcore.expenses for update to authenticated
  using (tenant_id in (select hcore_private.tenants_with_permission('expenses.write')) or tenant_id in (select hcore_private.tenants_with_permission('expenses.approve')))
  with check (tenant_id in (select hcore_private.tenants_with_permission('expenses.write')) or tenant_id in (select hcore_private.tenants_with_permission('expenses.approve')));
create policy expenses_delete on hcore.expenses for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('expenses.delete')) and status in ('draft','rejected'));

-- files
create policy files_select on hcore.files for select to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('files.read')));
create policy files_insert on hcore.files for insert to authenticated with check (tenant_id in (select hcore_private.tenants_with_permission('files.write')));
create policy files_delete on hcore.files for delete to authenticated using (tenant_id in (select hcore_private.tenants_with_permission('files.delete')));

-- -----------------------------------------------------------------------------
-- 6. INTERNAL POLICIES FOR THE MIGRATION OWNER (role running this file)
--    Needed only if the owner lacks BYPASSRLS (FORCE RLS applies to owners).
--    They let SECURITY DEFINER helpers/triggers read membership data, seed
--    roles, stamp audit rows, enforce plan limits. No end-user role gets them.
-- -----------------------------------------------------------------------------
do $$
declare
  me text := current_user;
  t text;
begin
  foreach t in array array['tenants','tenant_members','roles','role_permissions','permissions','modules','plans',
                           'subscriptions','platform_admins','projects','budgets'] loop
    execute format('create policy %I on hcore.%I for select to %I using (true)', 'zz_owner_internal_select', t, me);
  end loop;
  foreach t in array array['tenants','roles','role_permissions','tenant_modules','subscriptions','tenant_members','audit_logs',
                           'platform_admins'] loop  -- platform_admins: bootstrap of the first HTS admin
    execute format('create policy %I on hcore.%I for insert to %I with check (true)', 'zz_owner_internal_insert', t, me);
  end loop;
  -- retention purge (still guarded by block_audit_mutation + hcore.audit_purge flag)
  execute format('create policy %I on hcore.audit_logs for delete to %I using (true)', 'zz_owner_internal_purge', me);
end $$;

-- -----------------------------------------------------------------------------
-- 7. SUPABASE STORAGE (only if the storage schema exists, i.e. on Supabase)
--    Private bucket 'hcore-files'; object key = <tenant_id>/<area>/<uuid>.<ext>
-- -----------------------------------------------------------------------------
do $$
begin
  if exists (select 1 from pg_namespace where nspname = 'storage') then
    insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
    values ('hcore-files', 'hcore-files', false, 10485760,
            array['application/pdf','image/jpeg','image/png','image/webp','text/csv',
                  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                  'application/vnd.openxmlformats-officedocument.wordprocessingml.document'])
    on conflict (id) do nothing;

    execute $p$create policy hcore_files_read on storage.objects for select to authenticated
      using (bucket_id = 'hcore-files' and (storage.foldername(name))[1] in
             (select t::text from hcore_private.tenants_with_permission('files.read') t))$p$;
    execute $p$create policy hcore_files_insert on storage.objects for insert to authenticated
      with check (bucket_id = 'hcore-files' and (storage.foldername(name))[1] in
             (select t::text from hcore_private.tenants_with_permission('files.write') t))$p$;
    execute $p$create policy hcore_files_delete on storage.objects for delete to authenticated
      using (bucket_id = 'hcore-files' and (storage.foldername(name))[1] in
             (select t::text from hcore_private.tenants_with_permission('files.delete') t))$p$;
  else
    raise notice 'storage schema not found (plain PostgreSQL) - storage policies skipped';
  end if;
end $$;

-- -----------------------------------------------------------------------------
-- 8. SELF-CHECK: fail the migration if any hcore table is missing ENABLE/FORCE RLS
-- -----------------------------------------------------------------------------
do $$
declare v_bad text;
begin
  select string_agg(c.relname, ', ') into v_bad
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname = 'hcore' and c.relkind = 'r' and not (c.relrowsecurity and c.relforcerowsecurity);
  if v_bad is not null then
    raise exception 'RLS not enabled+forced on: %', v_bad;
  end if;
end $$;

commit;
