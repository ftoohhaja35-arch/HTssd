-- =============================================================================
-- HTS – HUMANITARIAN TECH SOLUTIONS | H-CORE
-- Document  : HTS-DOC-04 – H-CORE Database Design | File 1/3: 01_hcore_schema.sql
-- Version   : v1.0 | Date: 2026-12-02
-- Status    : DRAFT – Pending Founder Approval (DO NOT RUN ON PRODUCTION)
-- Scope     : Core Platform + H-Manage only (no tables for future modules)
-- Target    : Supabase Postgres 15+/17 (also plain PostgreSQL 15+ with file 00 shim)
-- Order     : 01_hcore_schema.sql -> 02_hcore_rls_policies.sql -> 03_hcore_isolation_tests.sql
-- Principles:
--   * Every tenant-owned table has tenant_id NOT NULL + UNIQUE (tenant_id, id).
--   * Every reference between tenant tables is a COMPOSITE FK (tenant_id, x_id)
--     so a row can never point to a row that belongs to another tenant.
--   * Every FK is indexed with tenant_id as the leading column.
--   * updated_at maintained by trigger; tenant_id is immutable after insert.
--   * audit_logs is append-only (UPDATE/DELETE blocked by trigger).
--   * Internal helper functions live in schema hcore_private (not exposed).
-- Idempotency: the script is wrapped in one transaction; run it once on an
-- empty dev database. Later changes must be NEW numbered migration files.
-- =============================================================================
begin;

set local search_path = '';

create schema if not exists hcore;
create schema if not exists hcore_private;

comment on schema hcore is 'H-CORE business data (Core Platform + H-Manage). Accessed by Django backend; RLS enforced.';
comment on schema hcore_private is 'H-CORE internal helper functions (security definer). Never expose through the Data API.';

-- -----------------------------------------------------------------------------
-- 0. Generic helper functions
-- -----------------------------------------------------------------------------
create or replace function hcore_private.set_updated_at()
returns trigger language plpgsql set search_path = '' as $$
begin
  new.updated_at := now();
  return new;
end $$;

create or replace function hcore_private.prevent_tenant_change()
returns trigger language plpgsql set search_path = '' as $$
begin
  if new.tenant_id is distinct from old.tenant_id then
    raise exception 'tenant_id is immutable (table %)', tg_table_name using errcode = '42501';
  end if;
  return new;
end $$;

-- =============================================================================
-- 1. GLOBAL CATALOGS (no tenant_id; read-only for users; managed by migrations)
-- =============================================================================
create table hcore.modules (
  code        text primary key check (code ~ '^[a-z][a-z0-9_]{1,30}$'),
  name        text not null,
  name_ar     text not null,
  status      text not null default 'planned' check (status in ('active','planned','retired')),
  sort_order  smallint not null default 100,
  created_at  timestamptz not null default now()
);
comment on table hcore.modules is 'Catalog of H-CORE modules. Future modules exist ONLY as catalog rows (status=planned), no tables.';

create table hcore.permissions (
  code        text primary key check (code ~ '^[a-z_]+\.[a-z_]+$'),
  module_code text not null references hcore.modules(code) on update cascade on delete restrict,
  description text not null,
  created_at  timestamptz not null default now()
);
create index permissions_module_code_idx on hcore.permissions (module_code);

create table hcore.plans (
  code                text primary key check (code ~ '^[a-z][a-z0-9_]{1,30}$'),
  name                text not null,
  max_projects        integer check (max_projects is null or max_projects > 0),   -- null = custom/unlimited
  storage_quota_mb    integer check (storage_quota_mb is null or storage_quota_mb > 0),
  duration_days       integer check (duration_days is null or duration_days > 0), -- e.g. pilot = 90
  indicative_price_usd_month numeric(10,2) check (indicative_price_usd_month is null or indicative_price_usd_month >= 0),
  is_public           boolean not null default true,
  created_at          timestamptz not null default now()
);
comment on column hcore.plans.indicative_price_usd_month is 'Indicative only (HTS-DOC-15). Final prices require founder approval after cost validation.';

-- =============================================================================
-- 2. CORE PLATFORM
-- =============================================================================
create table hcore.tenants (
  id                 uuid primary key default gen_random_uuid(),
  slug               text not null unique check (slug ~ '^[a-z0-9](?:[a-z0-9-]{1,48}[a-z0-9])$'),
  name               text not null check (char_length(name) between 2 and 200),
  name_en            text check (name_en is null or char_length(name_en) between 2 and 200),
  org_type           text not null default 'local_ngo'
                       check (org_type in ('local_ngo','ingo','un_agency','government','private','network','other')),
  country_code       char(2) not null default 'SD' check (country_code ~ '^[A-Z]{2}$'),
  status             text not null default 'pilot' check (status in ('pilot','active','suspended','archived')),
  default_locale     text not null default 'ar' check (default_locale in ('ar','en')),
  timezone           text not null default 'Africa/Khartoum',
  base_currency      char(3) not null default 'USD' check (base_currency ~ '^[A-Z]{3}$'),
  -- Limited co-branding ONLY (HTS + H-CORE identity always remains visible):
  logo_path          text check (logo_path is null or char_length(logo_path) <= 300),
  brand_accent_color text check (brand_accent_color is null or brand_accent_color ~ '^#[0-9A-Fa-f]{6}$'),
  created_by         uuid references auth.users(id) on delete set null,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now(),
  constraint tenants_logo_path_scoped check (logo_path is null or logo_path like (id::text || '/%'))
);
comment on table hcore.tenants is 'Customer organizations (tenants). Co-branding limited to logo + one accent color.';

create table hcore.profiles (
  id          uuid primary key references auth.users(id) on delete cascade,
  full_name   text not null check (char_length(full_name) between 2 and 150),
  phone       text check (phone is null or phone ~ '^\+?[0-9 ]{7,20}$'),
  locale      text not null default 'ar' check (locale in ('ar','en')),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create table hcore.platform_admins (
  user_id     uuid primary key references auth.users(id) on delete cascade,
  note        text,
  created_at  timestamptz not null default now()
);
comment on table hcore.platform_admins is 'HTS staff. Manage tenants/plans/subscriptions only. NO blanket access to tenant business data.';

create table hcore.tenant_modules (
  tenant_id   uuid not null references hcore.tenants(id) on delete cascade,
  module_code text not null references hcore.modules(code) on update cascade on delete restrict,
  enabled     boolean not null default true,
  enabled_at  timestamptz not null default now(),
  primary key (tenant_id, module_code)
);
create index tenant_modules_module_code_idx on hcore.tenant_modules (module_code);

create table hcore.subscriptions (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references hcore.tenants(id) on delete cascade,
  plan_code   text not null references hcore.plans(code) on update cascade on delete restrict,
  status      text not null default 'trialing' check (status in ('trialing','active','past_due','cancelled','expired')),
  starts_on   date not null default current_date,
  ends_on     date,
  billing_cycle text not null default 'monthly' check (billing_cycle in ('monthly','quarterly','yearly','custom','none')),
  notes       text,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  constraint subscriptions_tenant_id_id_key unique (tenant_id, id),
  constraint subscriptions_dates_chk check (ends_on is null or ends_on >= starts_on)
);
create index subscriptions_plan_code_idx on hcore.subscriptions (plan_code);
-- At most one current subscription per tenant:
create unique index subscriptions_one_current_per_tenant
  on hcore.subscriptions (tenant_id) where status in ('trialing','active','past_due');

create table hcore.roles (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references hcore.tenants(id) on delete cascade,
  code        text not null check (code ~ '^[a-z][a-z0-9_]{1,40}$'),
  name        text not null,
  name_ar     text not null,
  is_system   boolean not null default false,  -- seeded templates cannot be deleted
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  constraint roles_tenant_id_id_key unique (tenant_id, id),
  constraint roles_tenant_code_key unique (tenant_id, code)
);

create table hcore.role_permissions (
  tenant_id       uuid not null,
  role_id         uuid not null,
  permission_code text not null references hcore.permissions(code) on update cascade on delete cascade,
  created_at      timestamptz not null default now(),
  primary key (tenant_id, role_id, permission_code),
  constraint role_permissions_role_fk foreign key (tenant_id, role_id)
    references hcore.roles(tenant_id, id) on delete cascade
);
create index role_permissions_permission_idx on hcore.role_permissions (permission_code);
-- Fast lookup used by RLS helper: (tenant_id, role_id, permission_code) already = PK.

create table hcore.tenant_members (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references hcore.tenants(id) on delete cascade,
  user_id     uuid not null references auth.users(id) on delete cascade,
  role_id     uuid not null,
  status      text not null default 'active' check (status in ('invited','active','suspended')),
  job_title   text check (job_title is null or char_length(job_title) <= 120),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  constraint tenant_members_tenant_id_id_key unique (tenant_id, id),
  constraint tenant_members_tenant_user_key unique (tenant_id, user_id),
  constraint tenant_members_role_fk foreign key (tenant_id, role_id)
    references hcore.roles(tenant_id, id) on delete restrict
);
-- RLS hot path: lookups by the current user
create index tenant_members_user_active_idx on hcore.tenant_members (user_id, tenant_id, role_id) where status = 'active';
create index tenant_members_tenant_role_idx on hcore.tenant_members (tenant_id, role_id);

create table hcore.invitations (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references hcore.tenants(id) on delete cascade,
  email       text not null check (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  role_id     uuid not null,
  token_hash  text not null unique check (char_length(token_hash) >= 32), -- store SHA-256 hash only, never the raw token
  invited_by  uuid references auth.users(id) on delete set null,
  expires_at  timestamptz not null default (now() + interval '7 days'),
  accepted_at timestamptz,
  revoked_at  timestamptz,
  created_at  timestamptz not null default now(),
  constraint invitations_tenant_id_id_key unique (tenant_id, id),
  constraint invitations_role_fk foreign key (tenant_id, role_id) references hcore.roles(tenant_id, id) on delete cascade
);
create unique index invitations_one_open_per_email
  on hcore.invitations (tenant_id, lower(email)) where accepted_at is null and revoked_at is null;
create index invitations_tenant_role_idx on hcore.invitations (tenant_id, role_id);

-- =============================================================================
-- 3. H-MANAGE
-- =============================================================================
create table hcore.donors (
  id            uuid primary key default gen_random_uuid(),
  tenant_id     uuid not null references hcore.tenants(id) on delete cascade,
  name          text not null check (char_length(name) between 2 and 200),
  donor_type    text not null default 'institutional'
                  check (donor_type in ('institutional','un_agency','government','foundation','private','community','other')),
  country_code  char(2) check (country_code is null or country_code ~ '^[A-Z]{2}$'),
  contact_email text check (contact_email is null or contact_email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  created_by    uuid references auth.users(id) on delete set null,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  constraint donors_tenant_id_id_key unique (tenant_id, id),
  constraint donors_tenant_name_key unique (tenant_id, name)
);

create table hcore.projects (
  id                uuid primary key default gen_random_uuid(),
  tenant_id         uuid not null references hcore.tenants(id) on delete cascade,
  code              text not null check (code ~ '^[A-Za-z0-9][A-Za-z0-9_./-]{1,39}$'),
  name              text not null check (char_length(name) between 2 and 250),
  description       text,
  donor_id          uuid,
  manager_member_id uuid,
  sector            text check (sector is null or sector in ('food_security','health','wash','education','protection','shelter','livelihoods','nutrition','multi_sector','other')),
  status            text not null default 'draft' check (status in ('draft','active','on_hold','completed','archived')),
  start_date        date,
  end_date          date,
  location_name     text check (location_name is null or char_length(location_name) <= 200),
  latitude          numeric(9,6) check (latitude is null or latitude between -90 and 90),
  longitude         numeric(9,6) check (longitude is null or longitude between -180 and 180),
  created_by        uuid references auth.users(id) on delete set null,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  archived_at       timestamptz,
  constraint projects_tenant_id_id_key unique (tenant_id, id),
  constraint projects_tenant_code_key unique (tenant_id, code),
  constraint projects_dates_chk check (end_date is null or start_date is null or end_date >= start_date),
  constraint projects_archived_chk check ((status = 'archived') = (archived_at is not null)),
  constraint projects_donor_fk foreign key (tenant_id, donor_id)
    references hcore.donors(tenant_id, id) on delete set null (donor_id),
  constraint projects_manager_fk foreign key (tenant_id, manager_member_id)
    references hcore.tenant_members(tenant_id, id) on delete set null (manager_member_id)
);
create index projects_tenant_status_idx on hcore.projects (tenant_id, status);
create index projects_tenant_donor_idx on hcore.projects (tenant_id, donor_id) where donor_id is not null;
create index projects_tenant_manager_idx on hcore.projects (tenant_id, manager_member_id) where manager_member_id is not null;

create table hcore.staff (
  id              uuid primary key default gen_random_uuid(),
  tenant_id       uuid not null references hcore.tenants(id) on delete cascade,
  member_id       uuid,                       -- optional: staff who also log in
  full_name       text not null check (char_length(full_name) between 2 and 150),
  position        text check (position is null or char_length(position) <= 120),
  phone           text check (phone is null or phone ~ '^\+?[0-9 ]{7,20}$'),
  employment_type text not null default 'staff' check (employment_type in ('staff','volunteer','consultant','incentive_worker')),
  status          text not null default 'active' check (status in ('active','inactive')),
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  constraint staff_tenant_id_id_key unique (tenant_id, id),
  constraint staff_member_fk foreign key (tenant_id, member_id)
    references hcore.tenant_members(tenant_id, id) on delete set null (member_id)
);
create unique index staff_one_per_member on hcore.staff (tenant_id, member_id) where member_id is not null;
create index staff_tenant_status_idx on hcore.staff (tenant_id, status);

create table hcore.teams (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references hcore.tenants(id) on delete cascade,
  project_id  uuid,                           -- null = organization-wide team
  name        text not null check (char_length(name) between 2 and 120),
  lead_staff_id uuid,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  constraint teams_tenant_id_id_key unique (tenant_id, id),
  constraint teams_tenant_name_key unique (tenant_id, name),
  constraint teams_project_fk foreign key (tenant_id, project_id)
    references hcore.projects(tenant_id, id) on delete cascade,
  constraint teams_lead_fk foreign key (tenant_id, lead_staff_id)
    references hcore.staff(tenant_id, id) on delete set null (lead_staff_id)
);
create index teams_tenant_project_idx on hcore.teams (tenant_id, project_id) where project_id is not null;
create index teams_tenant_lead_idx on hcore.teams (tenant_id, lead_staff_id) where lead_staff_id is not null;

create table hcore.team_members (
  tenant_id   uuid not null,
  team_id     uuid not null,
  staff_id    uuid not null,
  role_in_team text not null default 'member' check (role_in_team in ('lead','member')),
  created_at  timestamptz not null default now(),
  primary key (tenant_id, team_id, staff_id),
  constraint team_members_team_fk foreign key (tenant_id, team_id) references hcore.teams(tenant_id, id) on delete cascade,
  constraint team_members_staff_fk foreign key (tenant_id, staff_id) references hcore.staff(tenant_id, id) on delete cascade
);
create index team_members_tenant_staff_idx on hcore.team_members (tenant_id, staff_id);

create table hcore.activities (
  id                   uuid primary key default gen_random_uuid(),
  tenant_id            uuid not null,
  project_id           uuid not null,
  code                 text not null check (code ~ '^[A-Za-z0-9][A-Za-z0-9_./-]{0,39}$'),
  title                text not null check (char_length(title) between 2 and 250),
  description          text,
  status               text not null default 'planned' check (status in ('planned','in_progress','completed','delayed','cancelled')),
  planned_start        date,
  planned_end          date,
  actual_start         date,
  actual_end           date,
  responsible_staff_id uuid,
  indicator_unit       text check (indicator_unit is null or char_length(indicator_unit) <= 50),
  target_value         numeric(14,2) check (target_value is null or target_value >= 0),
  achieved_value       numeric(14,2) not null default 0 check (achieved_value >= 0),
  progress_pct         smallint not null default 0 check (progress_pct between 0 and 100),
  location_name        text check (location_name is null or char_length(location_name) <= 200),
  created_by           uuid references auth.users(id) on delete set null,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now(),
  constraint activities_tenant_id_id_key unique (tenant_id, id),
  -- (tenant_id, project_id, id) lets children prove the activity belongs to the same project
  constraint activities_tenant_project_id_key unique (tenant_id, project_id, id),
  constraint activities_tenant_project_code_key unique (tenant_id, project_id, code),
  constraint activities_planned_dates_chk check (planned_end is null or planned_start is null or planned_end >= planned_start),
  constraint activities_actual_dates_chk check (actual_end is null or actual_start is null or actual_end >= actual_start),
  constraint activities_project_fk foreign key (tenant_id, project_id) references hcore.projects(tenant_id, id) on delete cascade,
  constraint activities_responsible_fk foreign key (tenant_id, responsible_staff_id)
    references hcore.staff(tenant_id, id) on delete set null (responsible_staff_id)
);
create index activities_tenant_project_status_idx on hcore.activities (tenant_id, project_id, status);
create index activities_tenant_responsible_idx on hcore.activities (tenant_id, responsible_staff_id) where responsible_staff_id is not null;
create index activities_tenant_planned_end_idx on hcore.activities (tenant_id, planned_end) where status in ('planned','in_progress','delayed');

create table hcore.beneficiaries (
  id              uuid primary key default gen_random_uuid(),
  tenant_id       uuid not null references hcore.tenants(id) on delete cascade,
  code            text not null check (code ~ '^[A-Za-z0-9][A-Za-z0-9_./-]{1,39}$'),
  full_name       text not null check (char_length(full_name) between 2 and 150),
  gender          text not null default 'undisclosed' check (gender in ('female','male','other','undisclosed')),
  birth_year      smallint check (birth_year is null or birth_year between 1900 and 2100),
  household_size  smallint check (household_size is null or household_size between 1 and 50),
  phone           text check (phone is null or phone ~ '^\+?[0-9 ]{7,20}$'),
  state_name      text check (state_name is null or char_length(state_name) <= 100),
  locality_name   text check (locality_name is null or char_length(locality_name) <= 100),
  community_name  text check (community_name is null or char_length(community_name) <= 150),
  displacement_status text check (displacement_status is null or displacement_status in ('host','idp','refugee','returnee','other')),
  vulnerability_tags text[] not null default '{}',
  consent_obtained boolean not null default false,
  consent_date    date,
  created_by      uuid references auth.users(id) on delete set null,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  constraint beneficiaries_tenant_id_id_key unique (tenant_id, id),
  constraint beneficiaries_tenant_code_key unique (tenant_id, code),
  constraint beneficiaries_consent_chk check (not consent_obtained or consent_date is not null)
);
comment on table hcore.beneficiaries is 'Sensitive personal data. Data minimization: no national ID numbers, no biometrics in MVP.';
create index beneficiaries_tenant_locality_idx on hcore.beneficiaries (tenant_id, state_name, locality_name);

create table hcore.project_beneficiaries (
  tenant_id      uuid not null,
  project_id     uuid not null,
  beneficiary_id uuid not null,
  enrolled_on    date not null default current_date,
  status         text not null default 'enrolled' check (status in ('enrolled','exited')),
  created_at     timestamptz not null default now(),
  primary key (tenant_id, project_id, beneficiary_id),
  constraint project_beneficiaries_project_fk foreign key (tenant_id, project_id) references hcore.projects(tenant_id, id) on delete cascade,
  constraint project_beneficiaries_beneficiary_fk foreign key (tenant_id, beneficiary_id) references hcore.beneficiaries(tenant_id, id) on delete cascade
);
create index project_beneficiaries_tenant_beneficiary_idx on hcore.project_beneficiaries (tenant_id, beneficiary_id);

create table hcore.activity_beneficiaries (
  id             uuid primary key default gen_random_uuid(),
  tenant_id      uuid not null,
  project_id     uuid not null,
  activity_id    uuid not null,
  beneficiary_id uuid not null,
  served_on      date not null default current_date,
  quantity       numeric(12,2) not null default 1 check (quantity > 0),
  notes          text,
  created_by     uuid references auth.users(id) on delete set null,
  created_at     timestamptz not null default now(),
  constraint activity_beneficiaries_tenant_id_id_key unique (tenant_id, id),
  -- activity must belong to the same project
  constraint activity_beneficiaries_activity_fk foreign key (tenant_id, project_id, activity_id)
    references hcore.activities(tenant_id, project_id, id) on delete cascade,
  -- beneficiary must be enrolled in that project
  constraint activity_beneficiaries_enrollment_fk foreign key (tenant_id, project_id, beneficiary_id)
    references hcore.project_beneficiaries(tenant_id, project_id, beneficiary_id) on delete cascade
);
create index activity_beneficiaries_activity_idx on hcore.activity_beneficiaries (tenant_id, project_id, activity_id);
create index activity_beneficiaries_beneficiary_idx on hcore.activity_beneficiaries (tenant_id, project_id, beneficiary_id);

create table hcore.budgets (
  id           uuid primary key default gen_random_uuid(),
  tenant_id    uuid not null,
  project_id   uuid not null,
  name         text not null check (char_length(name) between 2 and 150),
  currency     char(3) not null default 'USD' check (currency ~ '^[A-Z]{3}$'),
  status       text not null default 'draft' check (status in ('draft','active','closed')),
  approved_by  uuid references auth.users(id) on delete set null,
  approved_at  timestamptz,
  created_by   uuid references auth.users(id) on delete set null,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  constraint budgets_tenant_id_id_key unique (tenant_id, id),
  constraint budgets_tenant_project_id_key unique (tenant_id, project_id, id),
  constraint budgets_project_fk foreign key (tenant_id, project_id) references hcore.projects(tenant_id, id) on delete restrict
);
create unique index budgets_one_active_per_project on hcore.budgets (tenant_id, project_id) where status = 'active';

create table hcore.budget_lines (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null,
  project_id  uuid not null,
  budget_id   uuid not null,
  code        text not null check (code ~ '^[A-Za-z0-9][A-Za-z0-9_./-]{0,29}$'),
  category    text not null check (category in ('personnel','supplies','travel','equipment','services','operations','indirect','other')),
  description text not null check (char_length(description) between 2 and 300),
  amount      numeric(14,2) not null check (amount >= 0),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  constraint budget_lines_tenant_id_id_key unique (tenant_id, id),
  constraint budget_lines_tenant_project_id_key unique (tenant_id, project_id, id),
  constraint budget_lines_tenant_budget_code_key unique (tenant_id, budget_id, code),
  -- budget line's project must equal its budget's project
  constraint budget_lines_budget_fk foreign key (tenant_id, project_id, budget_id)
    references hcore.budgets(tenant_id, project_id, id) on delete cascade
);
create index budget_lines_budget_idx on hcore.budget_lines (tenant_id, project_id, budget_id);

create table hcore.files (
  id            uuid primary key default gen_random_uuid(),
  tenant_id     uuid not null references hcore.tenants(id) on delete cascade,
  project_id    uuid,
  bucket        text not null default 'hcore-files' check (bucket in ('hcore-files')),
  storage_path  text not null check (char_length(storage_path) <= 500),
  original_name text not null check (char_length(original_name) between 1 and 255),
  mime_type     text not null check (mime_type in ('application/pdf','image/jpeg','image/png','image/webp',
                    'text/csv','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    'application/vnd.openxmlformats-officedocument.wordprocessingml.document')),
  size_bytes    bigint not null check (size_bytes > 0 and size_bytes <= 10485760),  -- 10 MB cap (proposal)
  sha256        text check (sha256 is null or sha256 ~ '^[0-9a-f]{64}$'),
  category      text not null default 'general' check (category in ('general','receipt','report','photo','contract','logo')),
  uploaded_by   uuid references auth.users(id) on delete set null,
  created_at    timestamptz not null default now(),
  constraint files_tenant_id_id_key unique (tenant_id, id),
  constraint files_bucket_path_key unique (bucket, storage_path),
  -- object key MUST start with "<tenant_id>/" => storage isolation by folder
  constraint files_path_scoped_chk check (storage_path like (tenant_id::text || '/%')),
  constraint files_project_fk foreign key (tenant_id, project_id) references hcore.projects(tenant_id, id) on delete set null (project_id)
);
create index files_tenant_project_idx on hcore.files (tenant_id, project_id) where project_id is not null;
create index files_tenant_created_idx on hcore.files (tenant_id, created_at desc);

create table hcore.expenses (
  id                 uuid primary key default gen_random_uuid(),
  tenant_id          uuid not null,
  project_id         uuid not null,
  budget_line_id     uuid not null,
  activity_id        uuid,
  receipt_file_id    uuid,
  expense_date       date not null,
  description        text not null check (char_length(description) between 2 and 300),
  vendor             text check (vendor is null or char_length(vendor) <= 200),
  amount             numeric(14,2) not null check (amount > 0),
  currency           char(3) not null default 'USD' check (currency ~ '^[A-Z]{3}$'),
  exchange_rate      numeric(18,6) not null default 1 check (exchange_rate > 0), -- to budget currency
  amount_budget_ccy  numeric(16,2) generated always as (round(amount * exchange_rate, 2)) stored,
  status             text not null default 'draft' check (status in ('draft','submitted','approved','rejected')),
  submitted_by       uuid references auth.users(id) on delete set null,
  submitted_at       timestamptz,
  approved_by        uuid references auth.users(id) on delete set null,
  approved_at        timestamptz,
  rejection_reason   text,
  created_by         uuid references auth.users(id) on delete set null,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now(),
  constraint expenses_tenant_id_id_key unique (tenant_id, id),
  -- budget line must belong to the same project
  constraint expenses_budget_line_fk foreign key (tenant_id, project_id, budget_line_id)
    references hcore.budget_lines(tenant_id, project_id, id) on delete restrict,
  -- optional activity must belong to the same project
  constraint expenses_activity_fk foreign key (tenant_id, project_id, activity_id)
    references hcore.activities(tenant_id, project_id, id) on delete set null (activity_id),
  constraint expenses_receipt_fk foreign key (tenant_id, receipt_file_id)
    references hcore.files(tenant_id, id) on delete set null (receipt_file_id),
  -- separation of duties: approver cannot be the submitter
  constraint expenses_sod_chk check (approved_by is null or submitted_by is null or approved_by <> submitted_by),
  constraint expenses_approval_chk check ((status = 'approved') = (approved_at is not null)),
  constraint expenses_rejection_chk check (status <> 'rejected' or rejection_reason is not null)
);
create index expenses_tenant_project_status_idx on hcore.expenses (tenant_id, project_id, status);
create index expenses_budget_line_idx on hcore.expenses (tenant_id, project_id, budget_line_id);
create index expenses_activity_idx on hcore.expenses (tenant_id, project_id, activity_id) where activity_id is not null;
create index expenses_receipt_idx on hcore.expenses (tenant_id, receipt_file_id) where receipt_file_id is not null;
create index expenses_tenant_date_idx on hcore.expenses (tenant_id, expense_date desc);

create table hcore.notifications (
  id                uuid primary key default gen_random_uuid(),
  tenant_id         uuid not null references hcore.tenants(id) on delete cascade,
  recipient_user_id uuid not null references auth.users(id) on delete cascade,
  type              text not null check (type in ('expense_submitted','expense_decided','activity_delayed',
                        'budget_threshold','member_invited','system')),
  title             text not null check (char_length(title) between 1 and 200),
  body              text check (body is null or char_length(body) <= 2000),
  entity_table      text check (entity_table is null or entity_table ~ '^[a-z_]{2,40}$'),
  entity_id         uuid,
  channel           text not null default 'in_app' check (channel in ('in_app','email')),
  read_at           timestamptz,
  created_at        timestamptz not null default now(),
  constraint notifications_tenant_id_id_key unique (tenant_id, id)
);
create index notifications_recipient_unread_idx on hcore.notifications (recipient_user_id, tenant_id, created_at desc) where read_at is null;
create index notifications_tenant_created_idx on hcore.notifications (tenant_id, created_at);

create table hcore.audit_logs (
  id             bigint generated always as identity primary key,
  tenant_id      uuid references hcore.tenants(id) on delete set null,  -- kept after tenant deletion for legal retention
  actor_user_id  uuid,          -- no FK: logs must survive user deletion
  action         text not null check (action in ('INSERT','UPDATE','DELETE','LOGIN','EXPORT','APPROVE','REJECT','SYSTEM')),
  table_name     text not null,
  record_id      text,
  changed_fields text[],
  old_data       jsonb,
  new_data       jsonb,
  created_at     timestamptz not null default now()
);
comment on table hcore.audit_logs is 'Append-only audit trail. UPDATE/DELETE blocked by trigger; purge only via hcore_private.purge_audit_logs().';
create index audit_logs_tenant_created_idx on hcore.audit_logs (tenant_id, created_at desc);
create index audit_logs_tenant_table_record_idx on hcore.audit_logs (tenant_id, table_name, record_id);

-- =============================================================================
-- 4. REPORTING VIEWS (security_invoker => caller's RLS applies)
-- =============================================================================
create view hcore.v_budget_line_summary with (security_invoker = true) as
select bl.tenant_id, bl.project_id, bl.budget_id, bl.id as budget_line_id, bl.code, bl.category,
       bl.amount as budgeted,
       coalesce(sum(e.amount_budget_ccy) filter (where e.status = 'approved'), 0) as spent_approved,
       coalesce(sum(e.amount_budget_ccy) filter (where e.status = 'submitted'), 0) as pending,
       bl.amount - coalesce(sum(e.amount_budget_ccy) filter (where e.status = 'approved'), 0) as remaining
from hcore.budget_lines bl
left join hcore.expenses e
  on e.tenant_id = bl.tenant_id and e.project_id = bl.project_id and e.budget_line_id = bl.id
group by bl.tenant_id, bl.project_id, bl.budget_id, bl.id, bl.code, bl.category, bl.amount;

create view hcore.v_project_summary with (security_invoker = true) as
select p.tenant_id, p.id as project_id, p.code, p.name, p.status, p.start_date, p.end_date,
       (select count(*) from hcore.activities a where a.tenant_id = p.tenant_id and a.project_id = p.id) as activities_total,
       (select count(*) from hcore.activities a where a.tenant_id = p.tenant_id and a.project_id = p.id and a.status = 'completed') as activities_completed,
       (select count(*) from hcore.activities a where a.tenant_id = p.tenant_id and a.project_id = p.id and a.status = 'delayed') as activities_delayed,
       (select count(*) from hcore.project_beneficiaries pb where pb.tenant_id = p.tenant_id and pb.project_id = p.id) as beneficiaries_enrolled
from hcore.projects p;

-- =============================================================================
-- 5. SECURITY-DEFINER HELPERS (used by RLS + business triggers)
--    Owner-only; EXECUTE granted to authenticated in file 02.
-- =============================================================================
create or replace function hcore_private.is_platform_admin()
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from hcore.platform_admins pa where pa.user_id = (select auth.uid()));
$$;

-- Tenants where the current user is an ACTIVE member (any role)
create or replace function hcore_private.user_tenant_ids()
returns setof uuid language sql stable security definer set search_path = '' as $$
  select tm.tenant_id
  from hcore.tenant_members tm
  join hcore.tenants t on t.id = tm.tenant_id
  where tm.user_id = (select auth.uid())
    and tm.status = 'active'
    and t.status <> 'archived';
$$;

-- Tenants where the current user holds permission p.
-- Suspended tenants keep READ access (export) but lose WRITE access.
create or replace function hcore_private.tenants_with_permission(p text)
returns setof uuid language sql stable security definer set search_path = '' as $$
  select tm.tenant_id
  from hcore.tenant_members tm
  join hcore.tenants t on t.id = tm.tenant_id
  join hcore.role_permissions rp on rp.tenant_id = tm.tenant_id and rp.role_id = tm.role_id
  where tm.user_id = (select auth.uid())
    and tm.status = 'active'
    and rp.permission_code = p
    and (t.status in ('pilot','active') or (t.status = 'suspended' and p like '%.read'));
$$;

create or replace function hcore_private.has_permission(p_tenant uuid, p text)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from hcore_private.tenants_with_permission(p) x where x = p_tenant);
$$;

-- Users who share at least one active tenant with the caller (for profile visibility)
create or replace function hcore_private.shares_tenant_with(p_user uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from hcore.tenant_members me
    join hcore.tenant_members other on other.tenant_id = me.tenant_id
    where me.user_id = (select auth.uid()) and me.status = 'active'
      and other.user_id = p_user and other.status in ('active','invited'));
$$;

-- =============================================================================
-- 6. AUDIT TRIGGER (security definer, append-only)
-- =============================================================================
create or replace function hcore_private.audit_row_change()
returns trigger language plpgsql security definer set search_path = '' as $$
declare
  v_old jsonb := case when tg_op in ('UPDATE','DELETE') then to_jsonb(old) end;
  v_new jsonb := case when tg_op in ('INSERT','UPDATE') then to_jsonb(new) end;
  v_row jsonb := coalesce(v_new, v_old);
  v_tenant uuid;
  v_changed text[];
begin
  v_tenant := case when tg_table_name = 'tenants' then (v_row->>'id')::uuid
                   else (v_row->>'tenant_id')::uuid end;
  if tg_op = 'UPDATE' then
    select array_agg(k order by k) into v_changed
    from jsonb_object_keys(v_new) k
    where k <> 'updated_at' and v_new->k is distinct from v_old->k;
    if v_changed is null then return null; end if;  -- no-op update: nothing to log
  end if;
  insert into hcore.audit_logs (tenant_id, actor_user_id, action, table_name, record_id, changed_fields, old_data, new_data)
  values (case when tg_op = 'DELETE' and tg_table_name = 'tenants' then null else v_tenant end,
          (select auth.uid()), tg_op, tg_table_name, v_row->>'id', v_changed, v_old, v_new);
  return null;
end $$;

create or replace function hcore_private.block_audit_mutation()
returns trigger language plpgsql set search_path = '' as $$
begin
  -- Only the retention routine may delete, and only rows older than the retention window.
  if tg_op = 'DELETE' and current_setting('hcore.audit_purge', true) = 'on' then
    return old;
  end if;
  raise exception 'audit_logs is append-only (% blocked)', tg_op using errcode = '42501';
end $$;

create trigger audit_logs_block_update before update on hcore.audit_logs
  for each row execute function hcore_private.block_audit_mutation();
create trigger audit_logs_block_delete before delete on hcore.audit_logs
  for each row execute function hcore_private.block_audit_mutation();
create trigger audit_logs_block_truncate before truncate on hcore.audit_logs
  for each statement execute function hcore_private.block_audit_mutation();

-- Retention purge (default 7 years – proposal pending legal verification). Callable by service_role only.
create or replace function hcore_private.purge_audit_logs(p_older_than interval default interval '7 years')
returns bigint language plpgsql security definer set search_path = '' as $$
declare v_count bigint;
begin
  if p_older_than < interval '1 year' then
    raise exception 'retention window must be >= 1 year';
  end if;
  perform set_config('hcore.audit_purge', 'on', true);
  delete from hcore.audit_logs where created_at < now() - p_older_than;
  get diagnostics v_count = row_count;
  perform set_config('hcore.audit_purge', 'off', true);
  return v_count;
end $$;

-- =============================================================================
-- 7. BUSINESS-RULE TRIGGERS
-- =============================================================================
-- 7.1 Seed system roles + permissions for every new tenant
create or replace function hcore_private.seed_tenant_defaults()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  insert into hcore.roles (tenant_id, code, name, name_ar, is_system) values
    (new.id, 'owner',           'Organization Owner', 'مالك المؤسسة', true),
    (new.id, 'admin',           'Administrator',      'مدير النظام', true),
    (new.id, 'project_manager', 'Project Manager',    'مدير مشروع', true),
    (new.id, 'finance_officer', 'Finance Officer',    'موظف مالي', true),
    (new.id, 'me_officer',      'M&E Officer',        'موظف متابعة وتقييم', true),
    (new.id, 'field_officer',   'Field Officer',      'موظف ميداني', true),
    (new.id, 'viewer',          'Viewer',             'مستعرض', true);

  insert into hcore.role_permissions (tenant_id, role_id, permission_code)
  select new.id, r.id, m.permission_code
  from hcore.roles r
  join (values
    -- owner: everything
    ('owner', '*'),
    -- admin: everything except subscription.read is still allowed; no ownership transfer (app rule)
    ('admin', '*'),
    ('project_manager','projects.read'),('project_manager','projects.write'),('project_manager','activities.read'),
    ('project_manager','activities.write'),('project_manager','activities.delete'),('project_manager','beneficiaries.read'),
    ('project_manager','beneficiaries.write'),('project_manager','staff.read'),('project_manager','staff.write'),
    ('project_manager','teams.read'),('project_manager','teams.write'),('project_manager','donors.read'),
    ('project_manager','budgets.read'),('project_manager','expenses.read'),('project_manager','expenses.write'),
    ('project_manager','expenses.approve'),('project_manager','files.read'),('project_manager','files.write'),
    ('project_manager','reports.read'),('project_manager','members.read'),
    ('finance_officer','projects.read'),('finance_officer','activities.read'),('finance_officer','donors.read'),
    ('finance_officer','donors.write'),('finance_officer','budgets.read'),('finance_officer','budgets.write'),
    ('finance_officer','budgets.approve'),('finance_officer','expenses.read'),('finance_officer','expenses.write'),
    ('finance_officer','expenses.approve'),('finance_officer','files.read'),('finance_officer','files.write'),
    ('finance_officer','reports.read'),('finance_officer','members.read'),
    ('me_officer','projects.read'),('me_officer','activities.read'),('me_officer','activities.write'),
    ('me_officer','beneficiaries.read'),('me_officer','beneficiaries.write'),('me_officer','beneficiaries.export'),
    ('me_officer','staff.read'),('me_officer','teams.read'),('me_officer','files.read'),('me_officer','files.write'),
    ('me_officer','reports.read'),('me_officer','members.read'),
    ('field_officer','projects.read'),('field_officer','activities.read'),('field_officer','activities.write'),
    ('field_officer','beneficiaries.read'),('field_officer','beneficiaries.write'),('field_officer','expenses.read'),
    ('field_officer','expenses.write'),('field_officer','files.read'),('field_officer','files.write'),
    ('field_officer','staff.read'),('field_officer','teams.read'),
    ('viewer','projects.read'),('viewer','activities.read'),('viewer','budgets.read'),('viewer','reports.read')
  ) as m0(role_code, perm) on m0.role_code = r.code
  cross join lateral (
    select p.code as permission_code from hcore.permissions p
    where m0.perm = '*' or p.code = m0.perm
  ) m
  where r.tenant_id = new.id;

  -- H-Manage is the only active module in MVP
  insert into hcore.tenant_modules (tenant_id, module_code)
  select new.id, code from hcore.modules where status = 'active';
  return null;
end $$;

-- 7.2 Plan limit: max non-archived projects per current subscription (security definer: counts ALL tenant projects)
create or replace function hcore_private.enforce_project_limit()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_max integer; v_count integer;
begin
  select pl.max_projects into v_max
  from hcore.subscriptions s join hcore.plans pl on pl.code = s.plan_code
  where s.tenant_id = new.tenant_id and s.status in ('trialing','active','past_due');
  if not found then
    raise exception 'tenant % has no current subscription', new.tenant_id using errcode = 'P0001';
  end if;
  if v_max is null then return new; end if;
  select count(*) into v_count from hcore.projects
  where tenant_id = new.tenant_id and status <> 'archived' and id <> new.id;
  if v_count >= v_max then
    raise exception 'plan limit reached: max % active projects', v_max using errcode = 'P0001';
  end if;
  return new;
end $$;

-- 7.3 Expense workflow: status transitions + who-did-what stamped from auth.uid()
create or replace function hcore_private.expense_workflow()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid());
begin
  if tg_op = 'INSERT' then
    if new.status not in ('draft','submitted') then
      raise exception 'new expense must be draft or submitted' using errcode = '42501';
    end if;
    new.created_by := coalesce(v_uid, new.created_by);
    new.approved_by := null; new.approved_at := null;
    if new.status = 'submitted' then new.submitted_by := coalesce(v_uid, new.submitted_by); new.submitted_at := now(); end if;
    return new;
  end if;

  -- UPDATE
  if old.status = 'approved' then
    raise exception 'approved expenses are immutable' using errcode = '42501';
  end if;
  if new.status is distinct from old.status then
    if new.status = 'submitted' and old.status in ('draft','rejected') then
      new.submitted_by := coalesce(v_uid, new.submitted_by); new.submitted_at := now();
      new.rejection_reason := null;
    elsif new.status in ('approved','rejected') and old.status = 'submitted' then
      if v_uid is not null and not hcore_private.has_permission(new.tenant_id, 'expenses.approve') then
        raise exception 'expenses.approve permission required' using errcode = '42501';
      end if;
      if new.status = 'approved' then
        new.approved_by := coalesce(v_uid, new.approved_by); new.approved_at := now();
      end if;
    elsif new.status = 'draft' and old.status = 'rejected' then
      null;
    else
      raise exception 'invalid expense transition % -> %', old.status, new.status using errcode = '42501';
    end if;
  else
    -- no status change: only draft/rejected can be edited; approval stamps cannot be forged
    if old.status = 'submitted' then
      raise exception 'submitted expenses cannot be edited; reject first' using errcode = '42501';
    end if;
    new.approved_by := old.approved_by; new.approved_at := old.approved_at;
    new.submitted_by := old.submitted_by; new.submitted_at := old.submitted_at;
  end if;
  return new;
end $$;

-- 7.4 Budget approval stamp + prevent edits of lines in closed budgets
create or replace function hcore_private.budget_workflow()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid());
begin
  if tg_op = 'UPDATE' and new.status is distinct from old.status then
    if new.status = 'active' then
      if v_uid is not null and not hcore_private.has_permission(new.tenant_id, 'budgets.approve') then
        raise exception 'budgets.approve permission required' using errcode = '42501';
      end if;
      new.approved_by := coalesce(v_uid, new.approved_by); new.approved_at := now();
    elsif old.status = 'closed' then
      raise exception 'closed budgets cannot be reopened' using errcode = '42501';
    end if;
  elsif tg_op = 'INSERT' then
    if new.status <> 'draft' and v_uid is not null then
      raise exception 'new budgets must start as draft' using errcode = '42501';
    end if;
    new.created_by := coalesce(v_uid, new.created_by);
  end if;
  return new;
end $$;

create or replace function hcore_private.budget_line_guard()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_status text; v_row record;
begin
  v_row := coalesce(new, old);
  select status into v_status from hcore.budgets where tenant_id = v_row.tenant_id and id = v_row.budget_id;
  if v_status = 'closed' then
    raise exception 'budget is closed' using errcode = '42501';
  end if;
  return coalesce(new, old);
end $$;

-- 7.5 Stamp created_by / uploaded_by from auth.uid() (cannot be spoofed by clients)
create or replace function hcore_private.stamp_created_by()
returns trigger language plpgsql set search_path = '' as $$
begin
  if (select auth.uid()) is not null then
    new.created_by := (select auth.uid());
  end if;
  return new;
end $$;

create or replace function hcore_private.stamp_uploaded_by()
returns trigger language plpgsql set search_path = '' as $$
begin
  if (select auth.uid()) is not null then new.uploaded_by := (select auth.uid()); end if;
  return new;
end $$;

-- 7.6 System roles cannot be deleted / renamed
create or replace function hcore_private.protect_system_roles()
returns trigger language plpgsql set search_path = '' as $$
begin
  if tg_op = 'DELETE' and old.is_system then
    raise exception 'system role % cannot be deleted', old.code using errcode = '42501';
  end if;
  if tg_op = 'UPDATE' and old.is_system and (new.code <> old.code or new.is_system <> old.is_system) then
    raise exception 'system role % cannot be renamed', old.code using errcode = '42501';
  end if;
  return coalesce(new, old);
end $$;


-- 7.7 Ownership guard: only an owner can grant/revoke the owner role; the last owner cannot be removed
create or replace function hcore_private.guard_owner_role()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_owner_role uuid; v_row record; v_owners integer;
begin
  v_row := coalesce(new, old);
  select id into v_owner_role from hcore.roles where tenant_id = v_row.tenant_id and code = 'owner';
  if (select auth.uid()) is not null
     and ((tg_op in ('INSERT','UPDATE') and new.role_id = v_owner_role)
          or (tg_op in ('UPDATE','DELETE') and old.role_id = v_owner_role))
     and not exists (select 1 from hcore.tenant_members m
                     where m.tenant_id = v_row.tenant_id and m.user_id = (select auth.uid())
                       and m.role_id = v_owner_role and m.status = 'active') then
    raise exception 'only an organization owner can change owner assignments' using errcode = '42501';
  end if;
  if tg_op in ('UPDATE','DELETE') and old.role_id = v_owner_role
     and (tg_op = 'DELETE' or new.role_id <> v_owner_role or new.status <> 'active') then
    select count(*) into v_owners from hcore.tenant_members
     where tenant_id = old.tenant_id and role_id = v_owner_role and status = 'active' and id <> old.id;
    if v_owners = 0 and exists (select 1 from hcore.tenants where id = old.tenant_id) then
      raise exception 'cannot remove the last active owner' using errcode = '42501';
    end if;
  end if;
  return coalesce(new, old);
end $$;

-- =============================================================================
-- 8. TRIGGER WIRING
-- =============================================================================
do $$
declare t text;
begin
  -- updated_at
  foreach t in array array['tenants','profiles','subscriptions','roles','tenant_members','donors','projects',
                           'staff','teams','activities','beneficiaries','budgets','budget_lines','expenses'] loop
    execute format('create trigger %I before update on hcore.%I for each row execute function hcore_private.set_updated_at()',
                   t || '_set_updated_at', t);
  end loop;
  -- tenant_id immutable
  foreach t in array array['tenant_modules','subscriptions','roles','role_permissions','tenant_members','invitations',
                           'donors','projects','staff','teams','team_members','activities','beneficiaries',
                           'project_beneficiaries','activity_beneficiaries','budgets','budget_lines','files',
                           'expenses','notifications'] loop
    execute format('create trigger %I before update of tenant_id on hcore.%I for each row execute function hcore_private.prevent_tenant_change()',
                   t || '_tenant_immutable', t);
  end loop;
  -- audit
  foreach t in array array['tenants','tenant_modules','subscriptions','roles','role_permissions','tenant_members',
                           'invitations','donors','projects','staff','teams','team_members','activities','beneficiaries',
                           'project_beneficiaries','activity_beneficiaries','budgets','budget_lines','files','expenses',
                           'platform_admins'] loop
    execute format('create trigger %I after insert or update or delete on hcore.%I for each row execute function hcore_private.audit_row_change()',
                   t || '_audit', t);
  end loop;
  -- created_by stamping
  foreach t in array array['donors','projects','activities','beneficiaries','activity_beneficiaries'] loop
    execute format('create trigger %I before insert on hcore.%I for each row execute function hcore_private.stamp_created_by()',
                   t || '_stamp_created_by', t);
  end loop;
end $$;

create trigger tenants_seed_defaults after insert on hcore.tenants
  for each row execute function hcore_private.seed_tenant_defaults();
create trigger projects_plan_limit before insert or update of status on hcore.projects
  for each row when (new.status <> 'archived') execute function hcore_private.enforce_project_limit();
create trigger expenses_workflow before insert or update on hcore.expenses
  for each row execute function hcore_private.expense_workflow();
create trigger budgets_workflow before insert or update on hcore.budgets
  for each row execute function hcore_private.budget_workflow();
create trigger budget_lines_guard before insert or update or delete on hcore.budget_lines
  for each row execute function hcore_private.budget_line_guard();
create trigger files_stamp_uploaded_by before insert on hcore.files
  for each row execute function hcore_private.stamp_uploaded_by();
create trigger roles_protect_system before update or delete on hcore.roles
  for each row execute function hcore_private.protect_system_roles();
create trigger tenant_members_guard_owner before insert or update or delete on hcore.tenant_members
  for each row execute function hcore_private.guard_owner_role();

-- =============================================================================
-- 9. ONBOARDING RPC (platform admin only): tenant + owner + subscription
-- =============================================================================
create or replace function hcore.create_tenant_with_owner(
  p_slug text, p_name text, p_owner_user uuid, p_plan_code text default 'pilot', p_name_en text default null)
returns uuid language plpgsql security definer set search_path = '' as $$
declare v_tenant uuid; v_role uuid; v_days integer;
begin
  if (select auth.uid()) is not null and not hcore_private.is_platform_admin() then
    raise exception 'only HTS platform admins can create tenants' using errcode = '42501';
  end if;
  insert into hcore.tenants (slug, name, name_en, status, created_by)
  values (p_slug, p_name, p_name_en, case when p_plan_code = 'pilot' then 'pilot' else 'active' end, (select auth.uid()))
  returning id into v_tenant;
  select duration_days into v_days from hcore.plans where code = p_plan_code;
  insert into hcore.subscriptions (tenant_id, plan_code, status, starts_on, ends_on, billing_cycle)
  values (v_tenant, p_plan_code, case when p_plan_code = 'pilot' then 'trialing' else 'active' end,
          current_date, case when v_days is not null then current_date + v_days end,
          case when p_plan_code = 'pilot' then 'none' else 'monthly' end);
  select id into v_role from hcore.roles where tenant_id = v_tenant and code = 'owner';
  insert into hcore.tenant_members (tenant_id, user_id, role_id, status) values (v_tenant, p_owner_user, v_role, 'active');
  return v_tenant;
end $$;

-- =============================================================================
-- 10. SEED DATA (global catalogs)
-- =============================================================================
insert into hcore.modules (code, name, name_ar, status, sort_order) values
  ('core',       'H-CORE Platform',       'منصة H-CORE الأساسية', 'active', 0),
  ('h_manage',   'H-Manage',              'إدارة المشاريع H-Manage', 'active', 10),
  ('h_field',    'H-Field',               'العمل الميداني H-Field', 'planned', 20),
  ('h_sign',     'H-SIGN',                'التوثيق والتحقق H-SIGN', 'planned', 30),
  ('h_stock',    'H-Stock',               'المخزون H-Stock', 'planned', 40),
  ('h_voice',    'H-Voice',               'الشكاوى والملاحظات H-Voice', 'planned', 50),
  ('h_web',      'H-Web',                 'المواقع H-Web', 'planned', 60),
  ('h_academy',  'H-Academy',             'الأكاديمية H-Academy', 'planned', 70),
  ('emergency',  'Emergency',             'وضع الطوارئ Emergency', 'planned', 80),
  ('h_ai',       'H-AI & Analytics',      'الذكاء والتحليلات H-AI', 'planned', 90);

insert into hcore.permissions (code, module_code, description) values
  ('settings.manage',      'core',     'Edit organization settings & co-branding'),
  ('members.read',         'core',     'View organization members'),
  ('members.manage',       'core',     'Invite, suspend members and assign roles'),
  ('roles.manage',         'core',     'Create/edit custom roles and permissions'),
  ('audit.read',           'core',     'View audit logs'),
  ('subscription.read',    'core',     'View subscription and plan'),
  ('files.read',           'core',     'View/download files'),
  ('files.write',          'core',     'Upload files'),
  ('files.delete',         'core',     'Delete files'),
  ('donors.read',          'h_manage', 'View donors'),
  ('donors.write',         'h_manage', 'Create/edit donors'),
  ('donors.delete',        'h_manage', 'Delete donors'),
  ('projects.read',        'h_manage', 'View projects'),
  ('projects.write',       'h_manage', 'Create/edit projects'),
  ('projects.delete',      'h_manage', 'Delete projects'),
  ('activities.read',      'h_manage', 'View activities'),
  ('activities.write',     'h_manage', 'Create/edit activities and progress'),
  ('activities.delete',    'h_manage', 'Delete activities'),
  ('beneficiaries.read',   'h_manage', 'View beneficiaries (personal data)'),
  ('beneficiaries.write',  'h_manage', 'Register/edit beneficiaries and enrollments'),
  ('beneficiaries.delete', 'h_manage', 'Delete beneficiaries'),
  ('beneficiaries.export', 'h_manage', 'Export beneficiary lists'),
  ('staff.read',           'h_manage', 'View staff'),
  ('staff.write',          'h_manage', 'Create/edit staff'),
  ('staff.delete',         'h_manage', 'Delete staff'),
  ('teams.read',           'h_manage', 'View teams'),
  ('teams.write',          'h_manage', 'Create/edit teams and membership'),
  ('teams.delete',         'h_manage', 'Delete teams'),
  ('budgets.read',         'h_manage', 'View budgets'),
  ('budgets.write',        'h_manage', 'Create/edit budgets and lines'),
  ('budgets.approve',      'h_manage', 'Activate (approve) budgets'),
  ('budgets.delete',       'h_manage', 'Delete draft budgets'),
  ('expenses.read',        'h_manage', 'View expenses'),
  ('expenses.write',       'h_manage', 'Create/edit/submit expenses'),
  ('expenses.approve',     'h_manage', 'Approve/reject expenses'),
  ('expenses.delete',      'h_manage', 'Delete draft expenses'),
  ('reports.read',         'h_manage', 'View dashboards and reports');

insert into hcore.plans (code, name, max_projects, storage_quota_mb, duration_days, indicative_price_usd_month, is_public) values
  ('pilot',      'Pilot Free (3 months)', 3,    1024, 90,   0,      true),
  ('lite',       'Lite',                  3,    5120, null, 150.00, true),
  ('pro',        'Pro',                   10,  20480, null, 450.00, true),
  ('enterprise', 'Enterprise (custom)',   null, null, null, null,   false);

commit;
