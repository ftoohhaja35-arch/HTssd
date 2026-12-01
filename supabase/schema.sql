-- شركة HTS — مخطط البوابة
-- نفّذ هذا الملف مرة واحدة من SQL Editor في مشروع Supabase.
-- الجداول في public لا تُعرض لواجهة البيانات إلا بصلاحيات GRANT الصريحة،
-- وRLS يقصر كل صف على صاحبه: (select auth.uid()) = owner_id.
-- لا تُستخدم auth.role() ولا user_metadata.

create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = pg_catalog.now();
  return new;
end;
$$;

revoke all on function public.set_updated_at() from public, anon;
grant execute on function public.set_updated_at() to authenticated, service_role;

create table if not exists public.support_tickets (
  id bigint generated always as identity primary key,
  owner_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  title text not null,
  system text not null,
  description text not null default '',
  status text not null default 'open',
  priority text not null default 'medium',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint support_tickets_title_check check (char_length(btrim(title)) between 1 and 200),
  constraint support_tickets_system_check check (system in ('linux', 'windows', 'odoo', 'network', 'other')),
  constraint support_tickets_description_check check (char_length(description) <= 4000),
  constraint support_tickets_status_check check (status in ('open', 'in_progress', 'waiting', 'resolved', 'closed')),
  constraint support_tickets_priority_check check (priority in ('low', 'medium', 'high', 'urgent'))
);

create table if not exists public.humanitarian_projects (
  id bigint generated always as identity primary key,
  owner_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  name text not null,
  organization text not null,
  status text not null default 'planning',
  progress smallint not null default 0,
  notes text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint humanitarian_projects_name_check check (char_length(btrim(name)) between 1 and 200),
  constraint humanitarian_projects_organization_check check (char_length(btrim(organization)) between 1 and 200),
  constraint humanitarian_projects_status_check check (status in ('planning', 'active', 'paused', 'completed')),
  constraint humanitarian_projects_progress_check check (progress between 0 and 100),
  constraint humanitarian_projects_notes_check check (char_length(notes) <= 4000)
);

create table if not exists public.documents_meta (
  id bigint generated always as identity primary key,
  owner_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  file_name text not null,
  storage_path text not null,
  content_type text not null default 'application/octet-stream',
  size_bytes bigint not null default 0,
  notes text not null default '',
  created_at timestamptz not null default now(),
  constraint documents_meta_file_name_check check (char_length(btrim(file_name)) between 1 and 240),
  constraint documents_meta_storage_path_check check (char_length(btrim(storage_path)) between 1 and 500),
  constraint documents_meta_size_check check (size_bytes >= 0 and size_bytes <= 52428800),
  constraint documents_meta_notes_check check (char_length(notes) <= 2000),
  constraint documents_meta_owner_path_key unique (owner_id, storage_path)
);

create index if not exists support_tickets_owner_status_priority_idx
  on public.support_tickets (owner_id, status, priority);

create index if not exists humanitarian_projects_owner_status_idx
  on public.humanitarian_projects (owner_id, status);

create index if not exists documents_meta_owner_created_idx
  on public.documents_meta (owner_id, created_at desc);

drop trigger if exists support_tickets_set_updated_at on public.support_tickets;
create trigger support_tickets_set_updated_at
  before update on public.support_tickets
  for each row execute function public.set_updated_at();

drop trigger if exists humanitarian_projects_set_updated_at on public.humanitarian_projects;
create trigger humanitarian_projects_set_updated_at
  before update on public.humanitarian_projects
  for each row execute function public.set_updated_at();

revoke all on table public.support_tickets from public, anon, authenticated;
revoke all on table public.humanitarian_projects from public, anon, authenticated;
revoke all on table public.documents_meta from public, anon, authenticated;

grant select, insert, update, delete on table public.support_tickets to authenticated, service_role;
grant select, insert, update, delete on table public.humanitarian_projects to authenticated, service_role;
grant select, insert, update, delete on table public.documents_meta to authenticated, service_role;

revoke all on sequence
  public.support_tickets_id_seq,
  public.humanitarian_projects_id_seq,
  public.documents_meta_id_seq
from public, anon;

grant usage, select on sequence
  public.support_tickets_id_seq,
  public.humanitarian_projects_id_seq,
  public.documents_meta_id_seq
to authenticated, service_role;

alter table public.support_tickets enable row level security;
alter table public.humanitarian_projects enable row level security;
alter table public.documents_meta enable row level security;

alter table public.support_tickets force row level security;
alter table public.humanitarian_projects force row level security;
alter table public.documents_meta force row level security;

drop policy if exists support_tickets_select on public.support_tickets;
create policy support_tickets_select
  on public.support_tickets
  for select
  to authenticated
  using ((select auth.uid()) = owner_id);

drop policy if exists support_tickets_insert on public.support_tickets;
create policy support_tickets_insert
  on public.support_tickets
  for insert
  to authenticated
  with check ((select auth.uid()) = owner_id);

drop policy if exists support_tickets_update on public.support_tickets;
create policy support_tickets_update
  on public.support_tickets
  for update
  to authenticated
  using ((select auth.uid()) = owner_id)
  with check ((select auth.uid()) = owner_id);

drop policy if exists support_tickets_delete on public.support_tickets;
create policy support_tickets_delete
  on public.support_tickets
  for delete
  to authenticated
  using ((select auth.uid()) = owner_id);

drop policy if exists humanitarian_projects_select on public.humanitarian_projects;
create policy humanitarian_projects_select
  on public.humanitarian_projects
  for select
  to authenticated
  using ((select auth.uid()) = owner_id);

drop policy if exists humanitarian_projects_insert on public.humanitarian_projects;
create policy humanitarian_projects_insert
  on public.humanitarian_projects
  for insert
  to authenticated
  with check ((select auth.uid()) = owner_id);

drop policy if exists humanitarian_projects_update on public.humanitarian_projects;
create policy humanitarian_projects_update
  on public.humanitarian_projects
  for update
  to authenticated
  using ((select auth.uid()) = owner_id)
  with check ((select auth.uid()) = owner_id);

drop policy if exists humanitarian_projects_delete on public.humanitarian_projects;
create policy humanitarian_projects_delete
  on public.humanitarian_projects
  for delete
  to authenticated
  using ((select auth.uid()) = owner_id);

drop policy if exists documents_meta_select on public.documents_meta;
create policy documents_meta_select
  on public.documents_meta
  for select
  to authenticated
  using ((select auth.uid()) = owner_id);

drop policy if exists documents_meta_insert on public.documents_meta;
create policy documents_meta_insert
  on public.documents_meta
  for insert
  to authenticated
  with check ((select auth.uid()) = owner_id);

drop policy if exists documents_meta_update on public.documents_meta;
create policy documents_meta_update
  on public.documents_meta
  for update
  to authenticated
  using ((select auth.uid()) = owner_id)
  with check ((select auth.uid()) = owner_id);

drop policy if exists documents_meta_delete on public.documents_meta;
create policy documents_meta_delete
  on public.documents_meta
  for delete
  to authenticated
  using ((select auth.uid()) = owner_id);

comment on table public.support_tickets is 'تذاكر الدعم التقني وأنظمة التشغيل لشركة HTS.';
comment on table public.humanitarian_projects is 'متابعة المشاريع الإنسانية والمنظمات الدولية.';
comment on table public.documents_meta is 'بيانات وصفية لملفات الحاوية hts-files. الملف نفسه في Storage.';

-- حاوية خاصة. إنشاء الصف هنا يجهّز حاوية فارغة؛ الرفع والحذف يتمّان عبر Storage API.
insert into storage.buckets (id, name, public, file_size_limit)
values ('hts-files', 'hts-files', false, 52428800)
on conflict (id) do nothing;

alter table storage.objects enable row level security;

drop policy if exists hts_files_select on storage.objects;
create policy hts_files_select
  on storage.objects
  for select
  to authenticated
  using (
    bucket_id = 'hts-files'
    and owner_id = (select auth.uid()::text)
  );

drop policy if exists hts_files_insert on storage.objects;
create policy hts_files_insert
  on storage.objects
  for insert
  to authenticated
  with check (
    bucket_id = 'hts-files'
    and (storage.foldername(name))[1] = (select auth.uid()::text)
  );

drop policy if exists hts_files_update on storage.objects;
create policy hts_files_update
  on storage.objects
  for update
  to authenticated
  using (
    bucket_id = 'hts-files'
    and owner_id = (select auth.uid()::text)
  )
  with check (
    bucket_id = 'hts-files'
    and (storage.foldername(name))[1] = (select auth.uid()::text)
  );

drop policy if exists hts_files_delete on storage.objects;
create policy hts_files_delete
  on storage.objects
  for delete
  to authenticated
  using (
    bucket_id = 'hts-files'
    and owner_id = (select auth.uid()::text)
  );

create index if not exists hts_objects_bucket_owner_idx
  on storage.objects (bucket_id, owner_id);
