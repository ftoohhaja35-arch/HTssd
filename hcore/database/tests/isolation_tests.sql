-- =============================================================================
-- HTS – HUMANITARIAN TECH SOLUTIONS | H-CORE
-- Document  : HTS-DOC-04 – H-CORE Database Design | File 3/3: 03_hcore_isolation_tests.sql
-- Version   : v1.0 | Date: 2026-12-02
-- Status    : DRAFT – Pending Founder Approval
-- Purpose   : Executable tests for tenant isolation (read / write / cross-link),
--             RBAC, constraints, workflow rules and append-only audit logs.
-- Where     : LOCAL laptop PostgreSQL (with file 00 shim) or a DEV Supabase project
--             (SQL Editor). NEVER on production.
-- Safety    : Everything runs inside ONE transaction that ends with ROLLBACK:
--             no test users, tenants or rows are left behind.
-- Result    : The final SELECT lists every test with PASS/FAIL. All rows must be PASS.
-- =============================================================================
begin;

-- ---------------------------------------------------------------------------
-- Test harness (temporary schema, rolled back at the end)
-- ---------------------------------------------------------------------------
create schema hcore_test;
create table hcore_test.results (
  id serial primary key, test text not null, passed boolean not null, detail text);
create table hcore_test.ids (k text primary key, v uuid not null);
grant usage on schema hcore_test to authenticated, service_role;
grant select, insert on hcore_test.results to authenticated, service_role;
grant select on hcore_test.ids to authenticated, service_role;
grant usage on sequence hcore_test.results_id_seq to authenticated, service_role;

create function hcore_test.id(p text) returns uuid language sql stable as $$ select v from hcore_test.ids where k = p $$;
create function hcore_test.ok(p_test text, p_cond boolean, p_detail text default null) returns void language sql as $$
  insert into hcore_test.results (test, passed, detail) values (p_test, coalesce(p_cond, false), p_detail) $$;
-- switch identity inside the transaction
create function hcore_test.as_user(p_key text) returns void language plpgsql as $$
begin
  perform set_config('role', 'authenticated', true);
  perform set_config('request.jwt.claims', json_build_object('sub', hcore_test.id(p_key), 'role', 'authenticated')::text, true);
end $$;
create function hcore_test.as_service() returns void language plpgsql as $$
begin
  perform set_config('role', 'service_role', true);
  perform set_config('request.jwt.claims', '', true);
end $$;
create function hcore_test.as_owner() returns void language plpgsql as $$
begin
  perform set_config('role', 'none', true);           -- back to the session (migration) user
  perform set_config('request.jwt.claims', '', true);
end $$;
grant execute on all functions in schema hcore_test to authenticated, service_role;

-- ---------------------------------------------------------------------------
-- SETUP: users, HTS admin, two tenants (A = pilot, B = lite)
-- ---------------------------------------------------------------------------
insert into hcore_test.ids (k, v) values
  ('a_owner', gen_random_uuid()), ('a_field', gen_random_uuid()), ('a_viewer', gen_random_uuid()),
  ('a_finance', gen_random_uuid()), ('b_owner', gen_random_uuid()), ('hts_admin', gen_random_uuid()),
  ('outsider', gen_random_uuid());
insert into auth.users (id, email)
select v, k || '.' || substr(v::text, 1, 8) || '@test.hcore.local' from hcore_test.ids;
insert into hcore.platform_admins (user_id) values (hcore_test.id('hts_admin'));

insert into hcore_test.ids values
  ('tenant_a', hcore.create_tenant_with_owner('test-org-a-' || substr(md5(random()::text),1,6), 'منظمة اختبار أ', hcore_test.id('a_owner'), 'pilot')),
  ('tenant_b', hcore.create_tenant_with_owner('test-org-b-' || substr(md5(random()::text),1,6), 'منظمة اختبار ب', hcore_test.id('b_owner'), 'lite'));

-- Tenant A data, created BY the tenant owner through RLS (positive path)
do $$
declare ta uuid := hcore_test.id('tenant_a'); v uuid; v_proj uuid; v_proj2 uuid; v_budget uuid; v_budget2 uuid;
begin
  perform hcore_test.as_user('a_owner');
  insert into hcore.tenant_members (tenant_id, user_id, role_id)
  select ta, hcore_test.id(x.k), r.id from (values ('a_field','field_officer'),('a_viewer','viewer'),('a_finance','finance_officer')) x(k, code)
  join hcore.roles r on r.tenant_id = ta and r.code = x.code;
  insert into hcore.donors (tenant_id, name) values (ta, 'Donor A') returning id into v;
  insert into hcore.projects (tenant_id, code, name, donor_id, status, start_date, end_date)
    values (ta, 'PA-001', 'Food Basket Nyala', v, 'active', '2026-01-01', '2026-12-31') returning id into v_proj;
  insert into hcore.projects (tenant_id, code, name, status) values (ta, 'PA-002', 'WASH Pilot', 'active') returning id into v_proj2;
  insert into hcore.activities (tenant_id, project_id, code, title) values (ta, v_proj, 'A1', 'Distribution round 1') returning id into v;
  perform hcore_test.as_owner();
  insert into hcore_test.ids values ('pa1', v_proj), ('pa2', v_proj2), ('pa1_act', v);
  perform hcore_test.as_user('a_owner');
  insert into hcore.budgets (tenant_id, project_id, name) values (ta, v_proj, 'Budget 2026') returning id into v_budget;
  insert into hcore.budget_lines (tenant_id, project_id, budget_id, code, category, description, amount)
    values (ta, v_proj, v_budget, 'BL1', 'supplies', 'Food items', 10000) returning id into v;
  perform hcore_test.as_owner(); insert into hcore_test.ids values ('pa1_bl', v); perform hcore_test.as_user('a_owner');
  update hcore.budgets set status = 'active' where id = v_budget;
  insert into hcore.budgets (tenant_id, project_id, name) values (ta, v_proj2, 'WASH budget') returning id into v_budget2;
  insert into hcore.budget_lines (tenant_id, project_id, budget_id, code, category, description, amount)
    values (ta, v_proj2, v_budget2, 'W1', 'supplies', 'Jerrycans', 2000) returning id into v;
  perform hcore_test.as_owner(); insert into hcore_test.ids values ('pa2_bl', v); perform hcore_test.as_user('a_owner');
  insert into hcore.beneficiaries (tenant_id, code, full_name, gender, consent_obtained, consent_date)
    values (ta, 'BEN-A-1', 'مستفيد أ ١', 'female', true, '2026-11-01') returning id into v;
  insert into hcore.project_beneficiaries (tenant_id, project_id, beneficiary_id) values (ta, v_proj, v);
  perform hcore_test.as_owner(); insert into hcore_test.ids values ('ben_a', v);
  perform hcore_test.as_user('a_owner');
  insert into hcore.beneficiaries (tenant_id, code, full_name) values (ta, 'BEN-A-2', 'مستفيد غير مسجل') returning id into v;
  perform hcore_test.as_owner(); insert into hcore_test.ids values ('ben_a_not_enrolled', v);
end $$;

-- Tenant B data
do $$
declare tb uuid := hcore_test.id('tenant_b'); v uuid; v_proj uuid; v_budget uuid;
begin
  perform hcore_test.as_user('b_owner');
  insert into hcore.projects (tenant_id, code, name, status) values (tb, 'PB-001', 'Health Darfur', 'active') returning id into v_proj;
  insert into hcore.budgets (tenant_id, project_id, name) values (tb, v_proj, 'B budget') returning id into v_budget;
  insert into hcore.budget_lines (tenant_id, project_id, budget_id, code, category, description, amount)
    values (tb, v_proj, v_budget, 'H1', 'supplies', 'Medicines', 5000) returning id into v;
  perform hcore_test.as_owner(); insert into hcore_test.ids values ('pb1', v_proj), ('pb1_bl', v);
  perform hcore_test.as_user('b_owner');
  insert into hcore.beneficiaries (tenant_id, code, full_name) values (tb, 'BEN-B-1', 'مستفيد ب') returning id into v;
  perform hcore_test.as_owner(); insert into hcore_test.ids values ('ben_b', v);
  perform hcore_test.as_user('b_owner');
  insert into hcore.files (tenant_id, storage_path, original_name, mime_type, size_bytes)
    values (tb, tb::text || '/reports/r1.pdf', 'r1.pdf', 'application/pdf', 1000) returning id into v;
  perform hcore_test.as_owner(); insert into hcore_test.ids values ('file_b', v);
end $$;

-- ---------------------------------------------------------------------------
-- TESTS
-- ---------------------------------------------------------------------------
-- T01-T02: structural guarantees
do $$ begin
  perform hcore_test.ok('T01 every hcore table has ENABLE + FORCE RLS',
    not exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace
                where n.nspname = 'hcore' and c.relkind = 'r' and not (c.relrowsecurity and c.relforcerowsecurity)));
  perform hcore_test.ok('T02 anon has no privileges on hcore tables',
    not exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace
                where n.nspname = 'hcore' and c.relkind = 'r'
                  and (has_table_privilege('anon', c.oid, 'select') or has_table_privilege('anon', c.oid, 'insert'))));
  perform hcore_test.ok('T02b every tenant-scoped FK is composite (no single-column FK between tenant tables)',
    not exists (
      select 1 from pg_constraint k
      join pg_class src on src.oid = k.conrelid join pg_namespace ns on ns.oid = src.relnamespace
      join pg_class dst on dst.oid = k.confrelid join pg_namespace nd on nd.oid = dst.relnamespace
      where k.contype = 'f' and ns.nspname = 'hcore' and nd.nspname = 'hcore'
        and dst.relname not in ('tenants','modules','permissions','plans')
        and array_length(k.conkey, 1) = 1), 'tenant-owned parents must be referenced via (tenant_id, id)');
end $$;

-- T03-T07: cross-tenant READ / WRITE / UPDATE / DELETE
do $$
declare n int; e text;
begin
  perform hcore_test.as_user('a_owner');
  select count(*) into n from hcore.projects where tenant_id = hcore_test.id('tenant_b');
  perform hcore_test.ok('T03 owner A cannot read tenant B projects', n = 0, n || ' rows visible');
  select count(*) into n from hcore.projects;
  perform hcore_test.ok('T03b owner A sees exactly his 2 projects', n = 2, n || ' rows');
  select count(*) into n from hcore.beneficiaries where id = hcore_test.id('ben_b');
  perform hcore_test.ok('T04 owner A cannot read tenant B beneficiaries', n = 0);
  select count(*) into n from hcore.files;
  perform hcore_test.ok('T04b owner A cannot read tenant B files metadata', n = 0);
  begin
    insert into hcore.projects (tenant_id, code, name) values (hcore_test.id('tenant_b'), 'HACK-1', 'injected');
    perform hcore_test.ok('T05 owner A cannot INSERT into tenant B', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T05 owner A cannot INSERT into tenant B', sqlstate = '42501', sqlstate || ' ' || sqlerrm); end;
  update hcore.projects set name = 'hacked' where id = hcore_test.id('pb1');
  get diagnostics n = row_count;
  perform hcore_test.ok('T06 owner A cannot UPDATE tenant B project', n = 0, n || ' rows updated');
  delete from hcore.projects where id = hcore_test.id('pb1');
  get diagnostics n = row_count;
  perform hcore_test.ok('T07 owner A cannot DELETE tenant B project', n = 0, n || ' rows deleted');
  perform hcore_test.as_owner();
  select count(*) into n from hcore.projects where id = hcore_test.id('pb1') and name = 'Health Darfur';
  perform hcore_test.ok('T07b tenant B project intact after attacks', n = 1);
end $$;

-- T08-T11: cross-tenant / cross-project LINKING blocked by composite FKs
do $$
declare ta uuid := hcore_test.id('tenant_a');
begin
  perform hcore_test.as_user('a_owner');
  begin
    insert into hcore.activities (tenant_id, project_id, code, title) values (ta, hcore_test.id('pb1'), 'X1', 'link to B project');
    perform hcore_test.ok('T08 activity cannot link to another tenant''s project', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T08 activity cannot link to another tenant''s project', sqlstate = '23503', sqlstate); end;
  begin
    insert into hcore.expenses (tenant_id, project_id, budget_line_id, expense_date, description, amount)
    values (ta, hcore_test.id('pa1'), hcore_test.id('pb1_bl'), current_date, 'link to B budget line', 10);
    perform hcore_test.ok('T09 expense cannot link to another tenant''s budget line', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T09 expense cannot link to another tenant''s budget line', sqlstate = '23503', sqlstate); end;
  begin
    insert into hcore.expenses (tenant_id, project_id, budget_line_id, expense_date, description, amount)
    values (ta, hcore_test.id('pa1'), hcore_test.id('pa2_bl'), current_date, 'line from other project', 10);
    perform hcore_test.ok('T10 expense cannot use a budget line of another project (same tenant)', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T10 expense cannot use a budget line of another project (same tenant)', sqlstate = '23503', sqlstate); end;
  begin
    insert into hcore.activity_beneficiaries (tenant_id, project_id, activity_id, beneficiary_id)
    values (ta, hcore_test.id('pa1'), hcore_test.id('pa1_act'), hcore_test.id('ben_a_not_enrolled'));
    perform hcore_test.ok('T11 service record requires beneficiary enrollment in the project', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T11 service record requires beneficiary enrollment in the project', sqlstate = '23503', sqlstate); end;
  begin
    insert into hcore.project_beneficiaries (tenant_id, project_id, beneficiary_id) values (ta, hcore_test.id('pa1'), hcore_test.id('ben_b'));
    perform hcore_test.ok('T11b cannot enroll another tenant''s beneficiary', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T11b cannot enroll another tenant''s beneficiary', sqlstate = '23503', sqlstate); end;
  begin
    update hcore.projects set tenant_id = hcore_test.id('tenant_b') where id = hcore_test.id('pa1');
    perform hcore_test.ok('T12 tenant_id cannot be moved to another tenant', false, 'update succeeded!');
  exception when others then perform hcore_test.ok('T12 tenant_id cannot be moved to another tenant', sqlstate in ('42501','23503'), sqlstate); end;
  insert into hcore.activity_beneficiaries (tenant_id, project_id, activity_id, beneficiary_id)
  values (ta, hcore_test.id('pa1'), hcore_test.id('pa1_act'), hcore_test.id('ben_a'));
  perform hcore_test.ok('T11c valid service record (enrolled beneficiary) is accepted', true);
end $$;

-- T13-T14: outsider and least-privilege roles
do $$
declare n int; e text;
begin
  perform hcore_test.as_user('outsider');
  select (select count(*) from hcore.tenants) + (select count(*) from hcore.projects) + (select count(*) from hcore.beneficiaries)
       + (select count(*) from hcore.tenant_members) into n;
  perform hcore_test.ok('T13 user without membership sees nothing', n = 0, n || ' rows');
  select count(*) into n from hcore.profiles where id = hcore_test.id('a_owner');
  perform hcore_test.ok('T13b outsider cannot read profiles of other users', n = 0);

  perform hcore_test.as_user('a_viewer');
  select count(*) into n from hcore.beneficiaries;
  perform hcore_test.ok('T14 viewer cannot read beneficiaries (personal data)', n = 0, n || ' rows');
  select count(*) into n from hcore.projects;
  perform hcore_test.ok('T14b viewer can read projects of his tenant', n = 2, n || ' rows');
  begin
    insert into hcore.projects (tenant_id, code, name) values (hcore_test.id('tenant_a'), 'V-1', 'viewer insert');
    perform hcore_test.ok('T14c viewer cannot create projects', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T14c viewer cannot create projects', sqlstate = '42501', sqlstate); end;

  perform hcore_test.as_user('a_field');
  update hcore.tenant_members set role_id = (select id from hcore.roles where tenant_id = hcore_test.id('tenant_a') and code = 'admin')
   where user_id = hcore_test.id('a_field');
  get diagnostics n = row_count;
  perform hcore_test.ok('T15 field officer cannot escalate his own role', n = 0, n || ' rows updated');
  select count(*) into n from hcore.audit_logs;
  perform hcore_test.ok('T15b field officer cannot read audit logs', n = 0);
end $$;

-- T16-T19: expense workflow, separation of duties, immutability
do $$
declare ta uuid := hcore_test.id('tenant_a'); v_exp uuid; v_exp2 uuid; n int;
begin
  perform hcore_test.as_user('a_field');
  insert into hcore.expenses (tenant_id, project_id, budget_line_id, expense_date, description, amount, status)
  values (ta, hcore_test.id('pa1'), hcore_test.id('pa1_bl'), current_date, 'Sacks of flour', 1200, 'submitted') returning id into v_exp;
  perform hcore_test.ok('T16 field officer can submit an expense', v_exp is not null);
  begin
    update hcore.expenses set status = 'approved' where id = v_exp;
    get diagnostics n = row_count;
    perform hcore_test.ok('T16b field officer cannot approve', n = 0, 'update affected ' || n);
  exception when others then perform hcore_test.ok('T16b field officer cannot approve', sqlstate = '42501', sqlstate); end;

  perform hcore_test.as_user('a_finance');
  update hcore.expenses set status = 'approved' where id = v_exp;
  select count(*) into n from hcore.expenses where id = v_exp and status = 'approved' and approved_by = hcore_test.id('a_finance');
  perform hcore_test.ok('T17 finance officer approves; approver stamped from auth.uid()', n = 1);
  begin
    update hcore.expenses set amount = 1 where id = v_exp;
    perform hcore_test.ok('T18 approved expense is immutable', false, 'update succeeded!');
  exception when others then perform hcore_test.ok('T18 approved expense is immutable', sqlstate = '42501', sqlstate); end;

  -- separation of duties: the submitter cannot approve his own expense
  insert into hcore.expenses (tenant_id, project_id, budget_line_id, expense_date, description, amount, status)
  values (ta, hcore_test.id('pa1'), hcore_test.id('pa1_bl'), current_date, 'Own expense', 50, 'submitted') returning id into v_exp2;
  begin
    update hcore.expenses set status = 'approved' where id = v_exp2;
    perform hcore_test.ok('T19 submitter cannot approve own expense (SoD)', false, 'update succeeded!');
  exception when others then perform hcore_test.ok('T19 submitter cannot approve own expense (SoD)', sqlstate = '23514', sqlstate); end;
end $$;

-- T20-T22: audit logs
do $$
declare n int;
begin
  perform hcore_test.as_user('a_owner');
  select count(*) into n from hcore.audit_logs where tenant_id = hcore_test.id('tenant_a');
  perform hcore_test.ok('T20 audit trail recorded for tenant A and readable by its owner', n > 0, n || ' rows');
  select count(*) into n from hcore.audit_logs where tenant_id is distinct from hcore_test.id('tenant_a');
  perform hcore_test.ok('T20b owner A cannot read audit logs of other tenants', n = 0, n || ' rows');
  perform hcore_test.as_service();
  begin
    update hcore.audit_logs set action = 'SYSTEM' where tenant_id = hcore_test.id('tenant_a');
    perform hcore_test.ok('T21 audit_logs UPDATE blocked even for service_role', false, 'update succeeded!');
  exception when others then perform hcore_test.ok('T21 audit_logs UPDATE blocked even for service_role', sqlstate = '42501', sqlstate); end;
  begin
    delete from hcore.audit_logs where tenant_id = hcore_test.id('tenant_a');
    perform hcore_test.ok('T22 audit_logs DELETE blocked even for service_role', false, 'delete succeeded!');
  exception when others then perform hcore_test.ok('T22 audit_logs DELETE blocked even for service_role', sqlstate = '42501', sqlstate); end;
  perform hcore_test.as_owner();
end $$;

-- T23-T24: notifications isolation, profiles
do $$
declare n int;
begin
  perform hcore_test.as_service();
  insert into hcore.notifications (tenant_id, recipient_user_id, type, title)
  values (hcore_test.id('tenant_a'), hcore_test.id('a_field'), 'expense_decided', 'تمت الموافقة على المصروف');
  perform hcore_test.as_user('a_viewer');
  select count(*) into n from hcore.notifications;
  perform hcore_test.ok('T23 users cannot read other users'' notifications', n = 0);
  perform hcore_test.as_user('a_field');
  update hcore.notifications set read_at = now();
  get diagnostics n = row_count;
  perform hcore_test.ok('T23b recipient can mark own notification as read', n = 1);
  begin
    update hcore.notifications set title = 'changed';
    perform hcore_test.ok('T23c recipient cannot change notification content', false, 'update succeeded!');
  exception when others then perform hcore_test.ok('T23c recipient cannot change notification content', sqlstate = '42501', sqlstate); end;
end $$;

-- T25-T27: plan limits, storage path, constraints, uniqueness
do $$
declare ta uuid := hcore_test.id('tenant_a'); tb uuid := hcore_test.id('tenant_b');
begin
  perform hcore_test.as_user('a_owner');
  insert into hcore.projects (tenant_id, code, name) values (ta, 'PA-003', 'Third project');
  begin
    insert into hcore.projects (tenant_id, code, name) values (ta, 'PA-004', 'Fourth project');
    perform hcore_test.ok('T25 pilot plan limit (3 projects) enforced', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T25 pilot plan limit (3 projects) enforced', sqlstate = 'P0001', sqlerrm); end;
  begin
    insert into hcore.files (tenant_id, storage_path, original_name, mime_type, size_bytes)
    values (ta, tb::text || '/stolen.pdf', 'x.pdf', 'application/pdf', 10);
    perform hcore_test.ok('T26 file path must live under own tenant folder', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T26 file path must live under own tenant folder', sqlstate = '23514', sqlstate); end;
  begin
    update hcore.projects set end_date = '2025-01-01' where id = hcore_test.id('pa1');
    perform hcore_test.ok('T27 CHECK end_date >= start_date', false, 'update succeeded!');
  exception when others then perform hcore_test.ok('T27 CHECK end_date >= start_date', sqlstate = '23514', sqlstate); end;
  begin
    insert into hcore.beneficiaries (tenant_id, code, full_name, consent_obtained) values (ta, 'BEN-X', 'بدون تاريخ موافقة', true);
    perform hcore_test.ok('T27b CHECK consent requires consent_date', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T27b CHECK consent requires consent_date', sqlstate = '23514', sqlstate); end;
  begin
    insert into hcore.donors (tenant_id, name) values (ta, 'Donor A');
    perform hcore_test.ok('T28 UNIQUE (tenant_id, name) on donors', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T28 UNIQUE (tenant_id, name) on donors', sqlstate = '23505', sqlstate); end;
  begin
    update hcore.tenants set status = 'active' where id = ta;
    perform hcore_test.ok('T29 tenant admin cannot change tenant status/plan columns', false, 'update succeeded!');
  exception when others then perform hcore_test.ok('T29 tenant admin cannot change tenant status/plan columns', sqlstate = '42501', sqlstate); end;
  update hcore.tenants set brand_accent_color = '#0F766E' where id = ta;
  perform hcore_test.ok('T29b tenant owner can set limited co-branding (accent color)', true);
  begin
    update hcore.tenants set brand_accent_color = 'red' where id = ta;
    perform hcore_test.ok('T29c accent color must be a hex code', false, 'update succeeded!');
  exception when others then perform hcore_test.ok('T29c accent color must be a hex code', sqlstate = '23514', sqlstate); end;
  perform hcore_test.as_user('b_owner');
  insert into hcore.donors (tenant_id, name) values (tb, 'Donor A');
  perform hcore_test.ok('T28b same donor name allowed in another tenant', true);
end $$;

-- T30-T32: ownership guard, suspended tenant, platform-admin privacy
do $$
declare ta uuid := hcore_test.id('tenant_a'); n int;
begin
  perform hcore_test.as_user('a_owner');
  begin
    delete from hcore.tenant_members where user_id = hcore_test.id('a_owner') and tenant_id = ta;
    perform hcore_test.ok('T30 last owner cannot be removed', false, 'delete succeeded!');
  exception when others then perform hcore_test.ok('T30 last owner cannot be removed', sqlstate = '42501', sqlstate); end;

  perform hcore_test.as_service();
  update hcore.tenants set status = 'suspended' where id = ta;
  perform hcore_test.as_user('a_owner');
  select count(*) into n from hcore.projects;
  perform hcore_test.ok('T31 suspended tenant keeps READ access (export)', n = 3, n || ' rows');
  begin
    insert into hcore.donors (tenant_id, name) values (ta, 'After suspension');
    perform hcore_test.ok('T31b suspended tenant loses WRITE access', false, 'insert succeeded!');
  exception when others then perform hcore_test.ok('T31b suspended tenant loses WRITE access', sqlstate = '42501', sqlstate); end;
  perform hcore_test.as_service();
  update hcore.tenants set status = 'pilot' where id = ta;

  perform hcore_test.as_user('hts_admin');
  select count(*) into n from hcore.tenants;
  perform hcore_test.ok('T32 HTS platform admin can list tenants', n >= 2, n || ' tenants');
  select (select count(*) from hcore.projects) + (select count(*) from hcore.beneficiaries) + (select count(*) from hcore.expenses) into n;
  perform hcore_test.ok('T32b HTS platform admin has NO access to tenant business data', n = 0, n || ' rows');
  perform hcore_test.as_user('a_owner');
  begin
    perform hcore.create_tenant_with_owner('rogue-tenant', 'Rogue', hcore_test.id('a_owner'));
    perform hcore_test.ok('T33 only platform admins can create tenants', false, 'call succeeded!');
  exception when others then perform hcore_test.ok('T33 only platform admins can create tenants', sqlstate = '42501', sqlstate); end;
  perform hcore_test.as_owner();
end $$;

-- ---------------------------------------------------------------------------
-- RESULTS (all rows must be PASS) – then everything is rolled back
-- ---------------------------------------------------------------------------
select id, case when passed then 'PASS' else 'FAIL' end as result, test, detail
from hcore_test.results order by id;

select count(*) as total_tests,
       count(*) filter (where passed) as passed,
       count(*) filter (where not passed) as failed
from hcore_test.results;

rollback;
