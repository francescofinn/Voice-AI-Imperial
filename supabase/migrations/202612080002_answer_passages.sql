-- Metadata-only editions remain available through the separate navigation view.
CREATE OR REPLACE VIEW policy_answer_api.answer_passages WITH (security_barrier=true) AS
SELECT s.id AS source_id, v.id AS version_id, c.id AS chunk_id, s.title,
       s.canonical_url, v.academic_year, v.applies_to, s.scope, v.content_sha256,
       c.heading, c.page_label, c.page_index AS viewer_page, c.content, c.fts
FROM public.sources s
JOIN public.source_versions v ON v.source_id = s.id
JOIN public.chunks c ON c.version_id = v.id
WHERE s.collect AND s.permitted_use = 'approved' AND v.is_current
  AND v.pilot_published AND c.pilot_excerpt_approved
  AND v.review_status = 'approved' AND v.media_type = 'application/pdf'
  AND c.page_index > 0 AND c.page_label IS NOT NULL AND trim(c.content) <> ''
  AND s.canonical_url ~* '^https://([a-z0-9-]+[.])*imperial[.]ac[.]uk/';
REVOKE ALL ON policy_answer_api.answer_passages FROM PUBLIC;
GRANT SELECT ON policy_answer_api.answer_passages TO policy_desk_answer_reader;
