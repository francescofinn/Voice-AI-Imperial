# Policy Desk API

FastAPI can locate two sections of the BEng Computing 2026/27 entry programme specification using the team's existing Supabase corpus. Student requests use a read-only database login. Operator routes use a separate source register and credentials. The Next.js prototype runs independently.

## Run locally

From the repository root, using Python 3.11 or later:

```sh
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open [interactive API docs](http://127.0.0.1:8000/docs) or [the OpenAPI schema](http://127.0.0.1:8000/openapi.json). Use the [API reference](../docs/backend-routes.md) for endpoint contracts and request and response examples.

## Configuration

`app/config.py` defines the settings. To override the local defaults, copy `.env.example` to `.env` in this directory. Environment variables take precedence over that file. Restart the process after editing settings. Keep actual keys in the ignored local file or the deployment secret store. The example contains only placeholders.

The browser origins setting enables requests from the Next.js development server on port 3000. Add the exact origin of any other preview you use. The reserved Supabase URL and publishable key will be used by the planned reader under row-level security. The default locator uses the verified locations view. See the model setup below to enable generated answers.

## Connect the answer reader

1. Use a PostgreSQL 15+ database containing the team's existing `public.sources`, `public.source_versions` and `public.chunks` tables. As the corpus owner, run the following from the repository root. The migration creates a private citation view and a reader group. It reads the existing documents in place.

   ```sh
   psql "$MIGRATION_DATABASE_URL" -1 -v ON_ERROR_STOP=1 -f supabase/migrations/202612070001_policy_answer_locations.sql
   ```

2. In the owner's psql session, create a dedicated login, set its password interactively, and grant it access to the view:

   ```sql
   CREATE ROLE policy_desk_g400_reader LOGIN INHERIT;
   \password policy_desk_g400_reader
   GRANT policy_desk_answer_reader TO policy_desk_g400_reader;
   ALTER ROLE policy_desk_g400_reader SET default_transaction_read_only = on;
   ```

3. Set `POLICY_DESK_ANSWER_DATABASE_URL` in `backend/.env` or your deployment secret store to the reader's PostgreSQL connection string. For the Supabase session pooler, use the username `policy_desk_g400_reader.YOUR_PROJECT_REF` and the host shown in your project's Connect panel. Use `sslmode=verify-full` and point `sslrootcert` to the project's CA certificate as in `.env.example`. Restart FastAPI. A working reader can select the two section locators from `policy_answer_api.verified_locations`.

The migration pins the verified PDF fingerprint, section markers and page numbers. Changing the document or withdrawing its approval removes the affected citations from the next read. This edition's reuse permission is recorded as unverified, so this pilot supplies navigation metadata. It makes no model calls and needs no embeddings.

## Register and correct candidate sources

These routes are for a trusted operator tool. Registration stores metadata only. Fetching, indexing, rights review and publication are separate steps. A registered source ID identifies the policy across editions. Future citation links use the immutable version ID and chunk ID.

1. Apply `supabase/migrations/202612040001_source_registry.sql` from the repository root with the project migration owner. For example, run `psql "$MIGRATION_DATABASE_URL" -1 -v ON_ERROR_STOP=1 -f supabase/migrations/202612040001_source_registry.sql`. The migration creates the private register and its restricted group role.
2. Create a dedicated database login for the backend and grant it membership in `policy_desk_registrar`. In an owner psql session, for example, use `CREATE ROLE policy_desk_operator LOGIN INHERIT;`, set its password with `\password policy_desk_operator`, and run `GRANT policy_desk_registrar TO policy_desk_operator;`. The application uses this login. Store its direct or session-pooler DSN in `POLICY_DESK_REGISTRY_DATABASE_URL`. Use TLS for hosted connections. [Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres)
3. Set `POLICY_DESK_OPERATOR_TOKEN` to a generated random token (at least 32 characters). The initial operator client represents one identity. Store the token on the operator side and the API server. Use HTTPS if exposing this service beyond loopback. Restart the API after configuration changes.

With the same operator token available to your shell, try the calls below against a **development database**. Set `REGISTRATION_KEY` once for each new source. Reuse it for retries with the original body.

```sh
REGISTRATION_KEY=$(python3 -c 'import uuid; print(uuid.uuid4())')
curl -i http://127.0.0.1:8000/v1/admin/sources \
  -H "Authorization: Bearer $POLICY_DESK_OPERATOR_TOKEN" \
  -H "Idempotency-Key: $REGISTRATION_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"canonical_url":"https://example.org/demo-policy","title":"Fictional demo policy","publisher":"Example university","scope":"Example cohort","permitted_uses":"Metadata only","collection_enabled":false}'
```

The response contains `source_id`. Set `SOURCE_ID` to that UUID to correct the registration:

```sh
curl -i -X PATCH "http://127.0.0.1:8000/v1/admin/sources/$SOURCE_ID" \
  -H "Authorization: Bearer $POLICY_DESK_OPERATOR_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"scope":"2026/27 entry cohort"}'
```

A patch changes only supplied fields. Set an effective date to null to clear it. Collection can be disabled independently of the metadata retained in the register. The worker will need to verify permitted uses before fetching any candidate. The current API performs no downloads.

## Try a student request

```sh
curl -i http://127.0.0.1:8000/health/live
curl -i http://127.0.0.1:8000/health/ready
curl -i http://127.0.0.1:8000/v1/answers \
  -H 'Content-Type: application/json' \
  -d '{"turn_id":"dda6b68a-d3c2-42b1-bbe5-bf7d70c57fb3","question":"Where are the resit rules for BEng Computing students who entered in 2026/27?"}'
```

With the reader connected, readiness returns `200 {"status":"ready"}`. The sample answer links to **Resits**, printed page 11 and PDF viewer page 11. You can also ask “Where can I find the resit rules?” and send `"scope":{"programme":"BEng Computing","entry_cohort":"2026/27"}` in the same JSON object. An academic year alone does not establish when a student entered. Missing context prompts a clarification. Personal eligibility questions and other programmes receive an unsupported response. Both outcomes use HTTP 200.

Liveness works without credentials. A missing connection, unreadable view or empty verified corpus returns `503 corpus_unavailable` from readiness and answers. Malformed requests return 422. The API does not persist student questions. See the [answer contract](../docs/backend-routes.md) for the full success payload.

## Test

From `backend/`, run `.venv/bin/python -m unittest discover -s tests -v`. The HTTP contract tests run without external accounts or policy documents. For the database tests, use disposable PostgreSQL 15+ databases with these settings:

| Setting | Test database access |
| --- | --- |
| `POLICY_DESK_TEST_EMPTY_CORPUS_DSN` | Owner of an empty database with permission to create tables, roles and test databases. The suite creates a synthetic corpus, applies the migration and checks access and withdrawal. |
| `POLICY_DESK_TEST_ANSWER_READER_DSN` | Restricted login on the same disposable cluster that inherits the `policy_desk_answer_reader` role. Together with the owner setting this runs an HTTP request through the real database reader, then checks that withdrawing the source takes effect. |
| `POLICY_DESK_TEST_ADMIN_DSN` | Owner of the disposable registry database with the source-register migration applied. |
| `POLICY_DESK_TEST_REGISTRY_DSN` | Dedicated registry writer login on that registry database. |

## Read the pilot source library

Apply `supabase/migrations/202612080001_pilot_source_library.sql` after the corpus migration, as the corpus owner, in one transaction. The migration creates a dedicated reader role and leaves existing editions and excerpts unpublished. As the database administrator, create a dedicated login and grant it only the library reader role:

```sql
CREATE ROLE policy_desk_library_login LOGIN INHERIT;
\password policy_desk_library_login
GRANT policy_desk_library_reader TO policy_desk_library_login;
ALTER ROLE policy_desk_library_login SET default_transaction_read_only = on;
```

Set `POLICY_DESK_SOURCE_LIBRARY_DATABASE_URL` to that login's direct or session-pooler DSN with TLS for Supabase. Set `POLICY_DESK_PILOT_LIBRARY_TOKEN` to a random secret of 32 characters or more. The backend uses a shared Bearer token for the pilot operator/client group. Keep it out of browser bundles and use HTTPS outside loopback.

A corpus owner sets `source_versions.pilot_published` for each reviewed edition cleared for the pilot. Leave an eligible superseded edition published to preserve its old citations. Withdrawal hides it immediately. Source reuse must be `link_only` or `approved` for metadata. For excerpts, reuse must be `approved` and the owner must set `chunks.pilot_excerpt_approved` after checking the excerpt and locator, including any HTML anchor. The dedicated login uses column grants and row-level security.

With FastAPI running and the same pilot token available in the shell, try:

```sh
curl -i -H "Authorization: Bearer $POLICY_DESK_PILOT_LIBRARY_TOKEN" \
  'http://127.0.0.1:8000/v1/sources?limit=1'
curl -i -G -H "Authorization: Bearer $POLICY_DESK_PILOT_LIBRARY_TOKEN" \
  --data-urlencode "limit=1" --data-urlencode "cursor=$NEXT_CURSOR" \
  http://127.0.0.1:8000/v1/sources
curl -i -H "Authorization: Bearer $POLICY_DESK_PILOT_LIBRARY_TOKEN" \
  "http://127.0.0.1:8000/v1/sources/$VERSION_ID"
curl -i -H "Authorization: Bearer $POLICY_DESK_PILOT_LIBRARY_TOKEN" \
  "http://127.0.0.1:8000/v1/sources/$VERSION_ID/chunks/$CHUNK_ID"
```

Use the returned `next_cursor` for the second request when present. Use the exact edition and passage UUIDs from reviewed fixtures for the detail requests, including a superseded edition and a mismatched pair. A fresh, healthy library returns an empty list. The HTTP tests use an injected fictional reader and require no cloud credentials.

To exercise the actual migration policies without Supabase or pgvector, run from the repository root against an **empty disposable local PostgreSQL database** as a local administrator. The fixture and role are rolled back.

```sh
psql "$LOCAL_TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f backend/tests/check_source_library_rls.sql
```

## Try a local model with a fictional policy

From the repository root, activate the backend environment and install the server on a Mac with Homebrew. The first launch downloads the Qwen2.5 0.5B Instruct Q4_K_M weights (about 491 MB). The model runs on the Mac. The alias identifies the loaded model to FastAPI.

```sh
conda activate policy-desk
python -m pip install -r backend/requirements-dev.txt
brew install llama.cpp
llama-server -hf Qwen/Qwen2.5-0.5B-Instruct-GGUF:Q4_K_M --alias policy-local --host 127.0.0.1 --port 8080 -c 32768 -np 1
```

Keep the server running. From a second terminal in the repository root, run the live test.

```sh
conda activate policy-desk
cd backend
RUN_LOCAL_MODEL=1 python -m unittest discover -s tests -p test_local_model.py -v
```

The live case posts a question through FastAPI to the real local model. It replaces the database search with one fictional handbook passage, prints the response and checks for 15 March and the correct passage ID. It needs no database credentials. The ordinary test suite skips this live case.

## Use generated answers with the policy database

Apply `supabase/migrations/202612080002_answer_passages.sql` as the owner after the corpus, answer reader and pilot library migrations. Configure `POLICY_DESK_ANSWER_DATABASE_URL` with the restricted answer reader described above. At least one current, reviewed, pilot-published PDF must have approved reuse and an approved passage with a page locator. The query searches up to six passages by keyword and filters by academic year when provided. Programme and entry cohort contribute search terms. They are not strict filters.

For local generation add `POLICY_DESK_ANSWER_PROVIDER=local` to `backend/.env` and run the server above. For hosted generation select `openai` and set `POLICY_DESK_ANSWER_MODEL` and `POLICY_DESK_OPENAI_API_KEY`. Hosted mode sends the question, scope and passage text to OpenAI. Use only data cleared for that provider. With the default provider and no answer model configured, the original section locator runs.

Restart FastAPI from `backend/` with `python -m uvicorn app.main:app --reload`. Use POST /v1/answers in http://127.0.0.1:8000/docs with a question about an approved passage. Readiness checks database availability and configuration. A real answer request tests inference. No matching evidence returns unsupported. Provider failures return 503 generation_unavailable. Each generated claim references a retrieved passage and must supply a matching quote. Review the interpretation separately, especially for exceptions and cohort-specific rules.
