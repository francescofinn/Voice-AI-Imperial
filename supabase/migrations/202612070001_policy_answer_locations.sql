-- Apply as the corpus migration owner in a single transaction. Keep this
-- schema outside the exposed API schemas. The runtime uses a separate login
-- with membership in the reader role. The view returns citation metadata only.
DO $role$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'policy_desk_answer_reader') THEN
        CREATE ROLE policy_desk_answer_reader NOLOGIN;
    ELSIF EXISTS (
        SELECT FROM pg_catalog.pg_roles r
        WHERE r.rolname = 'policy_desk_answer_reader'
          AND (r.rolcanlogin OR r.rolsuper OR r.rolcreaterole OR r.rolcreatedb
               OR r.rolreplication OR r.rolbypassrls OR EXISTS (
                   SELECT FROM pg_catalog.pg_auth_members m WHERE m.member = r.oid
               ))
    ) THEN
        RAISE EXCEPTION 'Existing policy_desk_answer_reader is not a dedicated unprivileged group role';
    END IF;
END
$role$;

CREATE SCHEMA IF NOT EXISTS policy_answer_api;
REVOKE ALL ON SCHEMA policy_answer_api FROM PUBLIC, policy_desk_answer_reader;

CREATE OR REPLACE VIEW policy_answer_api.verified_locations
WITH (security_barrier = true, security_invoker = false) AS
WITH sections(topic, section, keyword, anchor) AS (
    VALUES
        ('resits', 'Resits', 'resit', 'resits with the exception of computing practical'),
        ('progression', 'Progression', 'progression', 'progression in order to progress to the next level of study')
), current_editions AS (
    SELECT s.id AS source_id, s.canonical_url, v.id AS version_id,
           v.academic_year, v.content_sha256, count(*) OVER () AS edition_count
    FROM public.sources s
    JOIN public.source_versions v ON v.source_id = s.id
    WHERE s.canonical_url = 'https://www.imperial.ac.uk/media/imperial-college/study/programme-specifications/computing/2627/G400-BEng-Computing-2026-27.pdf'
      AND s.collect IS TRUE
      AND v.is_current IS TRUE
      AND v.review_status = 'approved'
      AND v.academic_year = '2026/27'
      AND v.media_type = 'application/pdf'
), matches AS (
    SELECT m.topic, m.section, e.source_id, e.version_id, c.id AS chunk_id,
           e.academic_year, c.page_label, c.page_index::integer AS viewer_page,
           e.canonical_url, e.content_sha256,
           count(*) OVER (PARTITION BY m.topic) AS match_count
    FROM current_editions e
    JOIN public.chunks c ON c.version_id = e.version_id
    JOIN sections m ON c.fts @@ pg_catalog.plainto_tsquery('pg_catalog.english', m.keyword)
    WHERE e.edition_count = 1
      AND e.content_sha256 = 'e5eadf2d2532b688781713d0083dcfae507d248031c46938548e616837cbfc9b'
      AND c.page_index = 11 AND c.page_end = 11 AND c.page_label = '11'
      AND pg_catalog.strpos(pg_catalog.regexp_replace(
              pg_catalog.lower(pg_catalog.replace(c.content, U&'\00A0', ' ')),
              '[[:space:]]+', ' ', 'g'), m.anchor) > 0
)
SELECT topic, 'BEng Computing'::text AS programme, '2026/27'::text AS entry_cohort,
       source_id, version_id, chunk_id, 'BEng Computing (G400) programme specification'::text AS title,
       academic_year, section, page_label, viewer_page, canonical_url, content_sha256
FROM matches
WHERE match_count = 1;

REVOKE ALL ON TABLE policy_answer_api.verified_locations FROM PUBLIC, policy_desk_answer_reader;
GRANT USAGE ON SCHEMA policy_answer_api TO policy_desk_answer_reader;
GRANT SELECT ON TABLE policy_answer_api.verified_locations TO policy_desk_answer_reader;
