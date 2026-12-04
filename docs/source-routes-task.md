Implement the read-only source library in Voice-AI-Imperial. Use the contract in `docs/backend-routes.md` and register an APIRouter in `backend/app/main.py`.

1. `GET /v1/sources` lists current, reviewed, published versions visible to the pilot. Implement cursor pagination and return `{items, next_cursor}`.
2. `GET /v1/sources/{version_id}` returns the exact eligible edition, including a superseded edition cited in an earlier answer.
3. `GET /v1/sources/{version_id}/chunks/{chunk_id}` returns the approved passage and its PDF page or HTML heading. Check the version and chunk together.

Use explicit Pydantic response models and an injectable Supabase read adapter. Reuse the schema if one exists, otherwise add the smallest migration for these reads. Put configuration in `backend/app/config.py` and only placeholders in `.env.example`. Enforce pilot access and published-record visibility through least-privilege reads and row-level security. Keep storage paths, embeddings and reviewer notes private.

Test with fictional documents and no cloud credentials. Cover pagination, exact historical citations, both locator formats, 422 for bad inputs, 404 for hidden or mismatched records, 200 for a healthy empty library and 503 for an unavailable store. Include a reproducible local check for any database policies you add. Run the existing backend tests and document how to verify your three routes. Keep ingestion, answer generation, voice and frontend changes for later tasks.
