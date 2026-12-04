# FastAPI route inventory

The starter exposes three routes. The next implementation task is the three read-only source routes. Voice and curation follow once the team has a reviewed document and a working text retrieval path. Students use the same answer format for spoken and typed questions. The [project plan](project-plan.md) sets the milestones and [policy source proposal](policy-sources.md) defines which documents can enter the corpus.

## Implemented in the starter

| Method and path | Caller | Current behaviour |
| --- | --- | --- |
| `GET /health/live` | Developer or process monitor | Returns `200 {"status":"ok"}` when FastAPI is running. |
| `GET /health/ready` | Developer or readiness monitor | Reports readiness to answer policy questions. Returns `503` while the service has no published corpus and connected retriever. |
| `POST /v1/answers` | Text client | Validates a UUID `turn_id`, a question and optional `scope`. Invalid requests receive `422`. Every valid request currently receives `503` with the body below. |

```json
{
  "code": "corpus_unavailable",
  "message": "Policy answers require a published corpus and a connected retriever."
}
```

Once retrieval works, a valid question can return `200` with `turn_id`, `status` (`answered`, `clarify`, or `unsupported`), text, claim-to-citation links and the pinned corpus release. An unsupported question is a normal outcome of a successful search. A database or retrieval outage is a service error. Reuse the same validated answer object for the voice client. Deduplicate successful turns by caller session and turn ID. If that key is reused with different input, return `409`. A temporary failure remains retryable.

## Coworker implementation · source library and citation reads

These three proposed routes form one independent deliverable. The read layer can use synthetic fixtures while the team builds ingestion. The pilot access boundary applies to student-facing reads. All IDs below are UUIDs.

| Method and path | Result |
| --- | --- |
| `GET /v1/sources` | Page through current, reviewed, published versions visible to the pilot. Return public metadata, including the version ID each detail link needs. |
| `GET /v1/sources/{version_id}` | Return metadata for the precise eligible version. Return an eligible historical version with `is_current: false` when an older citation is opened. |
| `GET /v1/sources/{version_id}/chunks/{chunk_id}` | Return the approved excerpt and section for that version and chunk. For PDFs include the printed page label and the one-based viewer page. For HTML include the heading and canonical URL, with a verified fragment when available. |

**List contract.** Accept `limit` (1–100, default 20) and an optional opaque `cursor`. Order eligible records by `version_id ASC`. Decode the cursor and seek strictly past its last version ID. Fetch one extra eligible row to determine whether another page exists. Return `next_cursor: null` on the last page. This example uses fictional fixture metadata.

```json
{
  "items": [
    {
      "source_id": "7bd6908a-8539-4a73-b8ec-e335a8126512",
      "version_id": "6ef388f4-b867-45fa-a66c-70bba742e636",
      "title": "Example taught programme regulations",
      "canonical_url": "https://example.org/fixtures/regulations",
      "academic_year": "2026/27",
      "scope": "Taught programmes",
      "edition": "2026/27",
      "is_current": true
    }
  ],
  "next_cursor": null
}
```

A successful query with zero matching rows returns `200 {"items":[],"next_cursor":null}`. A missing datastore configuration or failed query returns `503`. Invalid UUIDs, malformed cursors or out-of-range limits return `422`. Unknown, unpublished, withdrawn or inaccessible records return the same `404` as a chunk paired with the wrong version ID. Expose only approved excerpts and locators. Keep storage paths, embeddings and review notes private.

## Planned voice routes

| Method and path | Caller and behaviour |
| --- | --- |
| `POST /v1/voice/sessions` | A pilot user submits a browser SDP offer. FastAPI opens the upstream call with its server credential and returns an SDP answer and opaque app session ID. Bind the session to the caller. A retry using the same idempotency key and offer reuses the live session. |
| `GET /v1/voice/sessions/{session_id}/events` | The owning browser receives a server-sent event stream with turn IDs, status and validated answers with citations. Microphone audio travels on the WebRTC connection. An interrupted turn is cancelled before its response can play. |
| `DELETE /v1/voice/sessions/{session_id}` | End the owner's upstream call and expire transient context. Repeated teardown of the same owned session can return `204`. The browser also stops its microphone tracks. |

## Planned curation, ingestion and release routes

These are operator functions. The team can run them from a protected CLI while the corpus is small and expose the following HTTP routes when an operator client needs them. Keep these capabilities out of the student client.

| Method and path | Operator action and result |
| --- | --- |
| `POST /v1/admin/sources` | Register the canonical URL, publisher, scope, dates and permitted uses. Return `201` and the source ID. |
| `PATCH /v1/admin/sources/{source_id}` | Correct registration metadata or disable future collection. A change to the underlying policy enters review as a new immutable version. |
| `POST /v1/admin/sources/{source_id}/ingestions` | Queue acquisition of the registered URL or an authorised manual upload. Return `202` and a job ID. Record the source hash and pipeline version to reuse completed work on retries. |
| `GET /v1/admin/ingestions/{job_id}` | Return queued, running, succeeded or failed, with a safe diagnostic and the staged version ID on success. |
| `GET /v1/admin/versions/{version_id}` | Inspect provenance, applicable cohort, extraction warnings and sampled locators before review. |
| `PUT /v1/admin/versions/{version_id}/review` | Record an approve, reject or withdraw decision and reviewer. Withdrawal immediately removes the version from student retrieval and citation reads. |
| `POST /v1/admin/releases` | Stage an immutable manifest of approved version IDs and record its QA evidence. Return `201` and a release ID. |
| `PUT /v1/admin/releases/active` | Atomically select a reviewed release for the pilot. The same operation rolls back to a previously eligible release. Check the expected active release and current eligibility in the transaction. A stale precondition or ineligible member returns `409`. |

## Access and operational boundaries

- Pilot-facing endpoints should enforce the deployment's chosen pilot identity. Check ownership on every voice operation. Restrict curation to authorised operators and promotion to the designated release owner. Future protected endpoints return `401` for missing or invalid credentials and `403` for a missing role. Return `404` where revealing the resource's existence would disclose another caller's data.
- For resource-creating commands with side effects, scope the idempotency key to the caller and operation. Replay the original job or result for matching input. Reject a conflicting payload with `409`. Keep corpus activation transactional, including withdrawal and rollback checks.
- Keep the hybrid-search SQL function, embeddings, parsing, worker retries, model calls, speech validation and Supabase credentials in backend code. Use operational tools for logs and deployment. Run canonical-question evaluations in CI or from a reviewer command. A public search or model-debug endpoint would expose work the answer service already performs.
