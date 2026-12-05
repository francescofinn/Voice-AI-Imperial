-- Policy Desk: policy corpus (sources -> source_versions -> chunks) + hybrid search.
-- Run once in the Supabase SQL editor, or with `supabase db push`.
-- Embeddings are optional at first: chunks can be loaded as text only and embedded later.
-- Planned model: OpenAI text-embedding-3-small (1536 dimensions). If the team picks another
-- model, change every vector(1536) below before any embeddings are stored.

create extension if not exists vector with schema extensions;

-- One row per official document or page (stable across editions).
create table if not exists public.sources (
  id             uuid primary key default gen_random_uuid(),
  title          text not null,
  publisher      text not null default 'Imperial College London',
  canonical_url  text not null unique,
  parent_url     text,                       -- index page the link was found on
  section        text,                       -- heading it sat under on that page
  category       text,                       -- e.g. mitigating circumstances, resits, regulations
  scope          text,                       -- e.g. taught programmes, BEng Computing G400
  permitted_use  text not null default 'unverified'
                 check (permitted_use in ('unverified', 'link_only', 'approved')),
  collect        boolean not null default true,
  created_at     timestamptz not null default now()
);

-- One row per fetched edition. Immutable once approved; a changed file = a new row.
create table if not exists public.source_versions (
  id              uuid primary key default gen_random_uuid(),
  source_id       uuid not null references public.sources(id) on delete cascade,
  edition         text,
  academic_year   text,                      -- e.g. 2026/27
  applies_to      text,                      -- cohort / programme / regulations set
  content_sha256  text not null,
  media_type      text not null,             -- application/pdf, text/html
  fetched_at      timestamptz not null default now(),
  parser_version  text not null,
  chunker_version text not null,
  embedding_model text,                      -- null until the chunks are embedded
  embedding_dim   int,
  review_status   text not null default 'staged'
                  check (review_status in ('staged', 'approved', 'rejected', 'withdrawn')),
  reviewed_by     text,
  reviewed_at     timestamptz,
  is_current      boolean not null default false,
  superseded_by   uuid references public.source_versions(id),
  created_at      timestamptz not null default now(),
  unique (source_id, content_sha256)
);

-- Searchable passages. page_label = printed label, page_index = 1-based PDF viewer page.
create table if not exists public.chunks (
  id           uuid primary key default gen_random_uuid(),
  version_id   uuid not null references public.source_versions(id) on delete cascade,
  ordinal      int  not null,
  heading      text,                         -- "Section > Subsection"
  content      text not null,
  page_label   text,
  page_index   int,
  page_end     int,
  html_anchor  text,
  token_count  int,
  embedding    extensions.vector(1536),       -- null until embedded
  fts          tsvector generated always as
               (to_tsvector('english', coalesce(heading, '') || ' ' || content)) stored,
  created_at   timestamptz not null default now(),
  unique (version_id, ordinal)
);

create index if not exists chunks_fts_idx       on public.chunks using gin (fts);
create index if not exists chunks_embedding_idx on public.chunks using hnsw (embedding extensions.vector_ip_ops);
create index if not exists chunks_version_idx   on public.chunks (version_id);
create index if not exists versions_source_idx  on public.source_versions (source_id);

-- Only one current version per source.
create unique index if not exists one_current_version
  on public.source_versions (source_id) where is_current;

-- Students never read the database directly: FastAPI uses the server-side secret key.
-- RLS on with no policies = the public anon/authenticated keys can read nothing.
alter table public.sources         enable row level security;
alter table public.source_versions enable row level security;
alter table public.chunks          enable row level security;

-- Hybrid search: full-text + vector, fused with Reciprocal Rank Fusion.
-- Only approved, current versions are searched (optionally one academic year).
-- Pass query_embedding => null for keyword-only search before embeddings exist.
-- Programme specifications (239 of them) are left out unless the student's programme is given
-- (programme => 'Chemical Engineering' keeps the specs whose title contains it) or
-- include_all_programmes => true. This stops them crowding out the general policies.

-- The earlier version had fewer parameters; drop it so only one hybrid_search exists.
drop function if exists public.hybrid_search(text, extensions.vector, int, float, float, int, text);

create or replace function public.hybrid_search(
  query_text             text,
  query_embedding        extensions.vector(1536) default null,
  match_count            int     default 5,
  full_text_weight       float   default 1,
  semantic_weight        float   default 1,
  rrf_k                  int     default 50,
  filter_year            text    default null,
  programme              text    default null,
  include_all_programmes boolean default false
)
returns table (
  chunk_id      uuid,
  version_id    uuid,
  source_title  text,
  canonical_url text,
  academic_year text,
  heading       text,
  content       text,
  page_label    text,
  page_index    int,
  score         float
)
language sql stable
set search_path = public, extensions
as $$
with eligible as (
  select c.id
  from chunks c
  join source_versions v on v.id = c.version_id
  join sources s on s.id = v.source_id
  where v.review_status = 'approved'
    and v.is_current
    and (filter_year is null or v.academic_year = filter_year)
    and (
      not (coalesce(s.category, '') = 'programme specification'
           or s.canonical_url like '%/programme-specifications/%')
      or include_all_programmes
      or (nullif(trim(programme), '') is not null
          and s.title ilike '%' || trim(programme) || '%')
    )
),
-- Match ANY of the question's words (stop words like "what", "if" are ignored). Passages
-- containing more of the distinct words rank first; ties go to the denser match.
q as (
  select lex,
         to_tsquery('simple', coalesce(nullif(array_to_string(
           array(select quote_literal(l) from unnest(lex) l), ' | '), ''), 'xqzv')) as tsq
  from (select tsvector_to_array(to_tsvector('english', query_text)) as lex) t
),
full_text as (
  select c.id,
         row_number() over (
           order by (select count(*) from unnest(q.lex) l where c.fts @@ to_tsquery('simple', quote_literal(l))) desc,
                    ts_rank_cd(c.fts, q.tsq, 1) desc
         ) as rank_ix
  from chunks c
  join eligible e on e.id = c.id
  cross join q
  where c.fts @@ q.tsq
  order by rank_ix
  limit least(match_count, 30) * 2
),
semantic as (
  select c.id,
         row_number() over (order by c.embedding <#> query_embedding) as rank_ix
  from chunks c
  join eligible e on e.id = c.id
  where query_embedding is not null and c.embedding is not null
  order by rank_ix
  limit least(match_count, 30) * 2
)
select c.id, v.id, s.title, s.canonical_url, v.academic_year, c.heading, c.content,
       c.page_label, c.page_index,
       coalesce(1.0 / (rrf_k + ft.rank_ix), 0.0) * full_text_weight
     + coalesce(1.0 / (rrf_k + se.rank_ix), 0.0) * semantic_weight as score
from full_text ft
full outer join semantic se on ft.id = se.id
join chunks c on c.id = coalesce(ft.id, se.id)
join source_versions v on v.id = c.version_id
join sources s on s.id = v.source_id
order by score desc
limit least(match_count, 30);
$$;

revoke execute on function public.hybrid_search from public, anon, authenticated;
