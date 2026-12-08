-- Run in an empty disposable database as a local PostgreSQL administrator.
-- Minimal corpus fixture avoids needing pgvector or a Supabase account.
\set ON_ERROR_STOP on
begin;
create table public.sources (
  id uuid primary key, title text, canonical_url text, scope text, permitted_use text
);
create table public.source_versions (
  id uuid primary key, source_id uuid references public.sources, academic_year text,
  edition text, is_current boolean, media_type text, review_status text, reviewed_by text
);
create table public.chunks (
  id uuid primary key, version_id uuid references public.source_versions, content text,
  heading text, page_label text, page_index int, html_anchor text, embedding text
);
alter table public.sources enable row level security;
alter table public.source_versions enable row level security;
alter table public.chunks enable row level security;
\ir ../../supabase/migrations/202612080001_pilot_source_library.sql

insert into public.sources (id, title, permitted_use) values
  ('00000000-0000-0000-0000-000000000001', 'Fiction PDF', 'approved'),
  ('00000000-0000-0000-0000-000000000002', 'Fiction link', 'link_only'),
  ('00000000-0000-0000-0000-000000000003', 'Fiction unverified', 'unverified');

insert into public.source_versions
  (id, source_id, edition, is_current, review_status, pilot_published)
select lpad(version::text, 32, '0')::uuid, lpad(source::text, 32, '0')::uuid,
       label, current_edition, review, published
from (values
  (11, 1, 'historical', false, 'approved', true),
  (12, 1, 'current', true, 'approved', true),
  (13, 1, 'unpublished', false, 'approved', false),
  (14, 1, 'withdrawn', false, 'withdrawn', true),
  (15, 2, 'link only', true, 'approved', true),
  (16, 3, 'unverified', true, 'approved', true),
  (17, 1, 'staged', false, 'staged', true)
) as fixture(version, source, label, current_edition, review, published);

insert into public.chunks (id, version_id, content, pilot_excerpt_approved)
select id, id, edition, true from public.source_versions;
insert into public.chunks (id, version_id, content)
values ('00000000-0000-0000-0000-000000000099',
        '00000000-0000-0000-0000-000000000011', 'unapproved excerpt');

set local role policy_desk_library_reader;
do $check$
begin
  if (select array_agg(edition order by edition) from public.source_versions)
      is distinct from array['current', 'historical', 'link only'] then
    raise exception 'Unexpected edition visibility';
  end if;
  if (select array_agg(content order by content) from public.chunks)
      is distinct from array['current', 'historical'] then
    raise exception 'Unexpected excerpt visibility';
  end if;
  if has_column_privilege(current_user, 'public.chunks', 'embedding', 'SELECT')
     or has_column_privilege(current_user, 'public.source_versions', 'reviewed_by', 'SELECT')
     or has_column_privilege(current_user, 'public.source_versions', 'pilot_published', 'UPDATE') then
    raise exception 'Reader has excessive privileges';
  end if;
end
$check$;
reset role;

update public.source_versions set review_status = 'withdrawn' where edition = 'historical';
set local role policy_desk_library_reader;
do $check$
begin
  if exists (select 1 from public.source_versions where edition = 'historical')
     or exists (select 1 from public.chunks where content = 'historical') then
    raise exception 'Withdrawal failed to hide an earlier edition or its passage';
  end if;
end
$check$;
rollback;
