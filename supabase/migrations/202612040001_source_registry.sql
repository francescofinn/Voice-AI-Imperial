-- Apply as the migration owner. Grant the registrar role to the separate
-- backend login. Keep this schema outside Supabase's exposed API schemas.
DO $role$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'policy_desk_registrar') THEN
        CREATE ROLE policy_desk_registrar NOLOGIN;
    END IF;
END
$role$;

CREATE SCHEMA policy_desk_private;
REVOKE ALL ON SCHEMA policy_desk_private FROM PUBLIC;

CREATE TABLE policy_desk_private.sources (
    source_id uuid PRIMARY KEY DEFAULT pg_catalog.gen_random_uuid(),
    registration_key uuid NOT NULL UNIQUE,
    registration_payload jsonb NOT NULL,
    canonical_url text NOT NULL UNIQUE,
    title text NOT NULL,
    publisher text NOT NULL,
    scope text NOT NULL,
    permitted_uses text NOT NULL,
    effective_from date,
    effective_until date,
    collection_enabled boolean NOT NULL DEFAULT true,
    CONSTRAINT source_effective_date_order CHECK (effective_from <= effective_until)
);

REVOKE ALL ON TABLE policy_desk_private.sources FROM PUBLIC;
GRANT USAGE ON SCHEMA policy_desk_private TO policy_desk_registrar;
GRANT SELECT (source_id, registration_key, registration_payload),
      INSERT (registration_key, registration_payload, canonical_url, title, publisher,
              scope, permitted_uses, effective_from, effective_until, collection_enabled),
      UPDATE (canonical_url, title, publisher, scope, permitted_uses, effective_from,
              effective_until, collection_enabled)
ON TABLE policy_desk_private.sources TO policy_desk_registrar;
