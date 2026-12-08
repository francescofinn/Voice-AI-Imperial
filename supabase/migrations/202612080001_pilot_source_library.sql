-- Apply as corpus owner. Publication is opt-in for each reviewed edition.
create role policy_desk_library_reader nologin;
alter table public.source_versions
  add column pilot_published boolean not null default false;
alter table public.chunks
  add column pilot_excerpt_approved boolean not null default false;

grant usage on schema public to policy_desk_library_reader;
grant select (id, title, canonical_url, scope, permitted_use)
  on public.sources to policy_desk_library_reader;
grant select (id, source_id, academic_year, edition, is_current, media_type)
  on public.source_versions to policy_desk_library_reader;
grant select (id, version_id, content, heading, page_label, page_index, html_anchor)
  on public.chunks to policy_desk_library_reader;

-- Keep metadata visible for link-only sources. Excerpts require approved reuse.
create policy pilot_library_sources on public.sources
  for select to policy_desk_library_reader
  using (permitted_use in ('link_only', 'approved'));

create policy pilot_library_versions on public.source_versions
  for select to policy_desk_library_reader
  using (
    pilot_published and review_status = 'approved'
    and exists (select 1 from public.sources s where s.id = source_versions.source_id)
  );

create policy pilot_library_chunks on public.chunks
  for select to policy_desk_library_reader
  using (
    pilot_excerpt_approved and exists (
      select 1 from public.source_versions v
      join public.sources s on s.id = v.source_id
      where v.id = chunks.version_id and s.permitted_use = 'approved'
    )
  );
