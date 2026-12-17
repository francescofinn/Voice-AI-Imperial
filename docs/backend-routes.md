# Policy Desk API reference

This document specifies the HTTP contracts for service health, policy questions, source citations, voice sessions and corpus administration. Resource identifiers are UUIDs unless described as opaque.

## Health

| Method and path | Caller | Behaviour |
| --- | --- | --- |
| `GET /health/live` | Developer or process monitor | Returns `200 {"status":"ok"}` when FastAPI is running. |
| `GET /health/ready` | Developer or readiness monitor | Returns `200 {"status":"ready"}` if the restricted reader can load at least one verified section locator. Returns `503` when it cannot. |

## Answers

| Method and path | Caller | Behaviour |
| --- | --- | --- |
| `POST /v1/answers` | Text client | Accepts a UUID `turn_id`, a question (1–1,500 characters after trimming) and optional `scope`. Returns `200` with an answer, clarification or unsupported outcome. Invalid requests receive `422`. If the verified corpus cannot be read or is empty, returns `503`. |

### Example answer

Send the following JSON to `POST /v1/answers`. Alternatively supply the programme and entry year in the question itself. Other optional scope fields are `academic_year` and `study_level`.

```json
{
  "turn_id": "dda6b68a-d3c2-42b1-bbe5-bf7d70c57fb3",
  "question": "Where can I find the resit rules?",
  "scope": {"programme": "BEng Computing", "entry_cohort": "2026/27"}
}
```

Example response for the reviewed G400 edition.

```json
{
  "turn_id": "dda6b68a-d3c2-42b1-bbe5-bf7d70c57fb3",
  "status": "answered",
  "text": "See “Resits” on printed page 11 of BEng Computing (G400) programme specification (2026/27).",
  "citations": [{
    "topic": "resits",
    "programme": "BEng Computing",
    "entry_cohort": "2026/27",
    "source_id": "c1ca6e3c-5674-4521-96c3-caa2418c6809",
    "version_id": "a4eacf64-e271-4930-b338-3220b5caea1f",
    "chunk_id": "d315c13c-68e6-423a-b2e8-d6251f371523",
    "title": "BEng Computing (G400) programme specification",
    "academic_year": "2026/27",
    "section": "Resits",
    "page_label": "11",
    "viewer_page": 11,
    "canonical_url": "https://www.imperial.ac.uk/media/imperial-college/study/programme-specifications/computing/2627/G400-BEng-Computing-2026-27.pdf",
    "content_sha256": "e5eadf2d2532b688781713d0083dcfae507d248031c46938548e616837cbfc9b",
    "url": "https://www.imperial.ac.uk/media/imperial-college/study/programme-specifications/computing/2627/G400-BEng-Computing-2026-27.pdf#page=11"
  }],
  "claims": [{
    "text": "See “Resits” on printed page 11 of BEng Computing (G400) programme specification (2026/27).",
    "chunk_ids": ["d315c13c-68e6-423a-b2e8-d6251f371523"]
  }],
  "release_id": null
}
```

The default locator answers location questions for Resits and Progression in the G400 BEng Computing 2026/27 entry cohort. For a supported location question with an unspecified programme or entry cohort, `status` is `clarify` and `text` asks for the missing detail. Send the full question and scope on the next request. Personal eligibility questions, conflicting scopes and questions outside the reviewed coverage receive `unsupported`. Both outcomes return empty `claims` and `citations`. Each answered claim links to its retrieved chunk. The version and document hash identify the cited edition. `release_id` is null when the citation identifies an edition without a corpus release.

Readiness and answer requests share this service-unavailable response:

```json
{
  "code": "corpus_unavailable",
  "message": "The verified policy locations are currently unavailable."
}
```

Answer requests are read-only and stateless. Include the relevant scope with each turn.

### Optional generated answers

When local or hosted generation is enabled, the same request searches approved current PDF passages. Each answered claim links to a retrieved chunk. Topic, programme, cohort, academic year and section can be null on generated citations. No matches or rejected evidence returns `unsupported`. A missing or empty passage view returns `503 corpus_unavailable`. Model configuration, transport and malformed output failures return `503 generation_unavailable`. Readiness checks the passage view and configuration. Inference runs on answer requests.

## Sources and citations

A source ID identifies a policy across editions. A version ID identifies one edition, and a chunk ID identifies a passage within that edition.

| Method and path | Result |
| --- | --- |
| `GET /v1/sources` | Page through current, reviewed, published versions visible to the pilot. Return public metadata, including the version ID each detail link needs. |
| `GET /v1/sources/{version_id}` | Return metadata for the precise eligible version. Return an eligible historical version with `is_current: false` when an older citation is opened. |
| `GET /v1/sources/{version_id}/chunks/{chunk_id}` | Return the approved excerpt and section for that version and chunk. For PDFs include the printed page label and the one-based viewer page. For HTML include the heading and canonical URL, with a verified fragment when available. |

Each source endpoint requires the pilot Bearer token. Missing or invalid credentials return `401` when pilot access is configured. Missing pilot configuration or an unavailable store returns `503`.

Edition detail uses the same object shape as a list item. Passage detail returns `version_id`, `chunk_id`, `excerpt`, nullable `section` and a `locator`. PDF locators have `kind: "pdf"`, `page_label` and `viewer_page`. HTML locators have `kind: "html"`, `heading` and `url`.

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

## Voice sessions

| Method and path | Caller and behaviour |
| --- | --- |
| `POST /v1/voice/sessions` | A pilot user submits a browser SDP offer. FastAPI opens the upstream call with its server credential and returns an SDP answer and opaque app session ID. Bind the session to the caller. A retry using the same idempotency key and offer reuses the live session. |
| `GET /v1/voice/sessions/{session_id}/events` | The owning browser receives a server-sent event stream with turn IDs, status and validated answers with citations. Microphone audio travels on the WebRTC connection. An interrupted turn is cancelled before its response can play. |
| `DELETE /v1/voice/sessions/{session_id}` | End the owner's upstream call and expire transient context. Repeated teardown of the same owned session can return `204`. The browser also stops its microphone tracks. |

## Source registration

Both routes require a configured operator Bearer token and a private PostgreSQL register. Credentials and connection setup are described in the [backend guide](../backend/README.md).

| Method and path | Behaviour |
| --- | --- |
| `POST /v1/admin/sources` | Register a canonical HTTPS URL, title, publisher, scope and permitted uses, with optional effective dates and collection flag. Requires a UUID `Idempotency-Key`. Returns `201 {"source_id":"<uuid>"}`, including on a matching retry. A conflicting key or duplicate URL returns 409. |
| `PATCH /v1/admin/sources/{source_id}` | Correct supplied metadata fields or toggle collection. Returns 200 and the source ID. An unknown source returns 404. A malformed patch or reversed date range returns 422. |

The register treats the configured operator as one identity. Missing or incorrect credentials return 401 once the token is configured. Missing operator configuration or a database failure returns 503. These writes do not create a policy edition, approved excerpt, ingestion job or published release.

## Ingestion jobs

| Method and path | Operator action and result |
| --- | --- |
| `POST /v1/admin/sources/{source_id}/ingestions` | Queue acquisition of the registered URL or an authorised manual upload. Return `202` and a job ID. Record the source hash and pipeline version to reuse completed work on retries. |
| `GET /v1/admin/ingestions/{job_id}` | Return queued, running, succeeded or failed, with a safe diagnostic and the staged version ID on success. |

## Version review

| Method and path | Operator action and result |
| --- | --- |
| `GET /v1/admin/versions/{version_id}` | Inspect provenance, applicable cohort, extraction warnings and sampled locators before review. |
| `PUT /v1/admin/versions/{version_id}/review` | Record an approve, reject or withdraw decision and reviewer. Withdrawal immediately removes the version from student retrieval and citation reads. |

## Corpus releases

| Method and path | Operator action and result |
| --- | --- |
| `POST /v1/admin/releases` | Stage an immutable manifest of approved version IDs and record its QA evidence. Return `201` and a release ID. |
| `PUT /v1/admin/releases/active` | Atomically select a reviewed release for the pilot. The same operation rolls back to a previously eligible release. Check the expected active release and current eligibility in the transaction. A stale precondition or ineligible member returns `409`. |

## Authentication and retries

Voice sessions belong to the caller who opened them. Source registration requires an operator token. Curation and release promotion require the corresponding operator permissions. For protected resources, missing or invalid credentials yield `401`, insufficient permissions yield `403`, and a resource whose existence is private to another caller yields `404`.

Where an operation accepts an idempotency key, reuse the key with the same input to replay the original result. Reusing it with different input yields `409`.
