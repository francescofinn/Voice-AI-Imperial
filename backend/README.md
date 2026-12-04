# Policy Desk API starter

The API runs locally while the team collects and reviews policy documents. This increment validates incoming questions and exposes the state of the answer service. Its three routes make no network calls. The Next.js prototype runs independently.

## Run locally

From the repository root, using Python 3.11 or later:

```sh
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open [interactive API docs](http://127.0.0.1:8000/docs) or [the OpenAPI schema](http://127.0.0.1:8000/openapi.json). They describe the **implemented** routes. See the [full route inventory](../docs/backend-routes.md) for proposed endpoints and the [source library task](../docs/source-routes-task.md) for the next contribution.

## Configuration

`app/config.py` defines the settings. To override the local defaults, copy `.env.example` to `.env` in this directory. Environment variables take precedence over that file. Restart the process after editing settings. Keep actual keys in the ignored local file or the deployment secret store. The example contains only placeholders.

The browser origins setting enables requests from the Next.js development server on port 3000. Add the exact origin of any other preview you use. The reserved Supabase URL and publishable key will be used by the planned reader under row-level security. The hosted AI key and model IDs are reserved for later integrations. Supplying any of these settings alone does not activate retrieval or voice.

## Try a request

```sh
curl -i http://127.0.0.1:8000/health/live
curl -i http://127.0.0.1:8000/health/ready
curl -i http://127.0.0.1:8000/v1/answers \
  -H 'Content-Type: application/json' \
  -d '{"turn_id":"dda6b68a-d3c2-42b1-bbe5-bf7d70c57fb3","question":"Which resit rules apply to my course?","scope":{"programme":"Computing","entry_cohort":"2026/27"}}'
```

Liveness returns 200. Readiness and valid answer requests return 503 with the code `corpus_unavailable`. Invalid requests return 422. The starter does not store questions. Use synthetic questions to test the local service.

## Test

From `backend/`, run `.venv/bin/python -m unittest discover -s tests -v`. Tests exercise both health checks, question and scope validation, and origin handling. They run without external accounts, documents or a database.
