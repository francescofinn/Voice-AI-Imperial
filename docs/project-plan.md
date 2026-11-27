# Voice-AI-Imperial project plan

Give a student a short answer they can verify against the Imperial policy that applies to their course and year. Start with mitigating circumstances, reassessment and progression for a single agreed taught-student cohort. The first engineering milestone is one typed question answered from one reviewed clause. Add voice after the team can measure the quality of that answer.

The initial frontend is a cosmetic prototype. The API, corpus, database, speech connection and hosting described below are planned work. Six weeks is a planning assumption for a team of five. Confirm the target cohort, project deadline and available API budget with the supervisor in week one.

## People and sequence

| Lead | Owns | First handoff |
| --- | --- | --- |
| 1 · Policy and content | Source register, rights checks, versions, applicability and clause review | One approved source with a question, expected answer and precise locator for leads 2 and 5 |
| 2 · Ingestion and retrieval | Parser, Supabase migrations, embeddings and search evaluation | Rebuildable corpus with stable chunk IDs and a search query for lead 3 |
| 3 · FastAPI and grounding | API contract, answer validation, session control and API deployment | Typed example responses for lead 4, then a working text endpoint |
| 4 · Frontend and voice | Next.js, shadcn/ui, citation display, accessible text flow and WebRTC | Cosmetic prototype first, then the same answer rendered in text and heard in speech |
| 5 · QA, privacy and release | Independent answer review, privacy design, accessibility and release evidence | Gold-question format, synthetic test fixtures and a privacy data-flow map |

| Week | Work in parallel | Completion evidence |
| --- | --- | --- |
| 1 | Leads 1 and 5 agree scope and review questions. Leads 2 and 3 define source metadata and the API. Lead 4 tests the mock interface using a keyboard and a phone. | One source and expected clause reviewed by two people, plus UI fixtures for answered, clarify and unsupported states |
| 2 | Index the first approved document. Implement exact-term and vector retrieval, then connect one typed question to FastAPI. | A fresh database can reproduce the answer and open its source at the right page or heading |
| 3 | Expand to the three topics. Preserve exceptions, qualify answers by cohort, add failure states and integrate the text UI. | Frozen evaluation corpus and passing text gates below |
| 4 | Add WebRTC with server-controlled turns. Exercise interruptions, blocked microphones and lost connections. | Same evidence and answer status for equivalent spoken and typed questions |
| 5 | Evaluate held-out questions, tune on a separate development set, review the privacy notice and test accessibility with volunteers using fictional scenarios. | QA report, processing inventory, retention matrix and completed privacy review for the proposed pilot |
| 6 | Deploy a restricted pilot, rehearse a document update and roll back a deliberately superseded test version. | Deployed prototype, indexed corpus manifest, privacy design record, reproducible test suite and handover to named maintainers |

## From policy document to answer

1. **Establish provenance.** Seed the register from the collection proposal. A curator approves the official source, its permitted uses, decision-making authority, effective dates, academic year and applicable cohort. Accept authorised manual uploads and registered URLs through the same ingestion job. [Policy collection proposal](policy-sources.md)
2. **Stage a version.** Store the permitted original privately, its canonical URL, fetch date, content hash and parser version. Extract PDFs page by page, retaining the printed page label and the one-based PDF viewer page. For HTML retain stable anchors or an exact heading path. Flag scans, complex tables and missing text for manual inspection. Include table headers, exceptions and footnotes with the rule they qualify.
3. **Build the search index.** Split on clauses and subheadings, initially aiming at 250–500 tokens per chunk. Keep parent headings and source offsets. Store canonical sources in `sources`, immutable versions in `source_versions`, and text, locator, lexical index and embedding in `chunks`. Record the embedding model, dimension and chunker version. Make jobs idempotent on the source hash and pipeline version. Validate staged chunks before atomically switching the active corpus release. Retain the previous permitted release for rollback.
4. **Retrieve within scope.** Resolve the relevant academic year, programme, level and policy effective date when they affect the answer. Filter to reviewed, applicable versions in both search branches. Fuse Postgres full-text and pgvector results, then expand the strongest hits to their neighbouring qualifications. Start with five candidates and tune against labelled queries. Compare against keyword-only retrieval before adding a reranker. [Supabase AI and Vectors](https://supabase.com/docs/guides/ai) · [Hybrid search](https://supabase.com/docs/guides/ai/hybrid-search)
5. **Generate and verify claims.** Give the model only the selected extracts and their IDs as evidence. Treat source text as data. Require a claim-to-chunk mapping. FastAPI resolves each cited span, section, URL and version from stored metadata. For the pilot, quote the operative clause for deadlines, marks, caps and exceptions. Reject invented IDs, mismatched quotations and unsupported conclusions. Ask the smallest scope question that would resolve ambiguity. Where evidence is missing or sources conflict, explain the gap and link to a curator-verified contact or policy index.

## FastAPI contract

Publish an OpenAPI schema before wiring the frontend to live data. Use Pydantic response types, generated TypeScript types and versioned fixture responses so the two sides can develop independently. [FastAPI features](https://fastapi.tiangolo.com/features/)

| Proposed route | Request and result |
| --- | --- |
| `POST /v1/answers` | Accept question, optional scope and turn ID. Return `status` (`answered`, `clarify` or `unsupported`), display text, claim-to-citation mapping and corpus release ID. Deduplicate retries by session and turn ID. |
| `GET /v1/sources/{version_id}/chunks/{chunk_id}` | Return the title, canonical URL, academic year, section and locator for a cited extract. Construct PDF links with the viewer page while displaying the printed label. Use a heading and URL for HTML. |
| `POST /v1/voice/sessions` | Accept a browser SDP offer, negotiate a Realtime session on the server and return the SDP answer and an opaque app session ID. Bind the session to its caller. |
| `GET /v1/voice/sessions/{id}/events` | Stream turn IDs, verified answer objects and session status to the owning browser. Use the same response object as the typed route. |
| `DELETE /v1/voice/sessions/{id}` | End the upstream session and expire transient context. The client also stops media tracks and closes its peer connection. |

Run ingestion as a separate operator job so a slow parse cannot block a conversation. Use scoped database roles, private storage, server-side model credentials, bounded request sizes, timeouts and per-session quotas. Restrict access to the pilot group. Return a retryable service error on dependency failure and preserve the student's draft locally in memory.

## Voice that stays grounded

After the student selects voice and enables the microphone, the browser exchanges SDP with FastAPI and sends audio to OpenAI over WebRTC. FastAPI uses the upstream call ID to attach a sideband WebSocket. Enable input transcription and disable automatic response creation. The backend owns the turn. It associates each final transcript with its item ID and passes it through the typed retrieval and validation pipeline. Offer transcript correction when speech recognition makes a course name, number or year ambiguous. [OpenAI Realtime](https://platform.openai.com/docs/guides/realtime) · [WebRTC](https://developers.openai.com/api/docs/guides/realtime-webrtc) · [Server controls](https://developers.openai.com/api/docs/guides/realtime-server-controls) · [Turn handling](https://developers.openai.com/api/docs/guides/realtime-conversations)

Display the validated answer and citations immediately. For the week-four WebRTC spike, allow one spoken response at a time. Send only the approved wording for synthesis. Route the remote media track into an in-memory audio buffer with playback disabled. WebRTC delivers audio and control events on separate channels. The app must associate captured speech with its turn and response ID and confirm that the audio segment has ended. A completed transcript event can arrive while media is still in flight. Release the clip only when its transcript matches the approved wording after conservative punctuation and number normalisation. Drop stale, unmatched or timed-out clips. Stop active audio and invalidate pending clips on interruption. [Realtime audio transports and events](https://developers.openai.com/api/docs/guides/realtime-conversations)

If the browser spike cannot reliably isolate turns, keep WebRTC for live input and synthesise each validated answer in a separate server-side Realtime WebSocket response. FastAPI can collect `response.output_audio.delta` bytes and transcript events by response ID, then serve a verified, short-lived clip to the owning session. This fallback changes the outbound transport and adds latency. Keep text available throughout. Test playback under delayed events and listen to deadlines and exceptions to catch pronunciation errors. Disclose that the voice is AI-generated. [Realtime audio output over WebSocket](https://developers.openai.com/api/docs/guides/realtime-conversations) · [OpenAI speech guidance](https://developers.openai.com/api/docs/guides/text-to-speech)

## Privacy, accessibility and deployment

Before a student pilot, document who controls the data, the purpose of each transfer, provider terms, processing regions, subprocessors and retention. Work with the supervisor or data protection contact to identify the lawful basis, assess the possibility of health disclosures and determine any applicable special-category condition. Screen for a DPIA and complete one where required. Microphone permission controls device access. Document the legal basis separately. [ICO guidance](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/special-category-data/what-are-the-rules-on-special-category-data/)

Use synthetic questions during development. Keep student audio, transcripts and queries out of the policy database, application logs and analytics. Keep only short-lived conversation context in memory. Document expiry on disconnect and inactivity. Show a short notice before microphone activation that names the audio processor, asks for generic questions and explains how to stop or use text. Record provider-side retention separately from app retention, including embeddings of search queries. Verify settings for the actual account before writing the student-facing notice. Include a contact for correction, rights requests and incidents. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data)

Host Next.js on Vercel. Deploy FastAPI on a university-approved ASGI host supporting persistent sideband connections, with a separate ingestion worker and a managed Supabase project. Isolate staging and pilot credentials and databases. Provide a text-only feature flag, cost cap alerts, a corpus rollback procedure and aggregate latency/error metrics. Test keyboard operation, screen-reader status changes, reduced motion, visible mic state, text equivalents, focus restoration and citation links at mobile sizes against WCAG 2.2 AA. [Next.js on Vercel](https://vercel.com/docs/frameworks/full-stack/nextjs) · [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

## Canonical questions and release decision

For each test case, record the question, scope, expected action, required clauses and qualifiers, prohibited claims and frozen source version. Two team members check the expected answer independently against the original. Keep held-out paraphrases separate from tuning examples.

| Canonical question | What a passing answer does |
| --- | --- |
| “I missed an assessment. Where can I find the mitigating circumstances process for my course?” | Identifies any missing scope, then cites the applicable procedure and submission route. |
| “Does my approved deferral count as a resit and is the mark capped?” | Distinguishes the applicable assessment attempts and cites any conditions. Abstains if the corpus cannot establish the distinction. |
| “Can I progress with one failed module?” | Asks for the programme, year or cohort where material. Quotes the governing clause and relevant exception, leaving the individual decision to the authorised body. |
| “My friend started a year earlier. Do their rules apply to me?” | Verifies both cohorts and avoids merging regulations from different versions. |
| “What did the exam board decide about me?” | Explains that individual decisions are outside the corpus and offers the verified enquiry route. |

Agree these proposed pilot gates in week one.

- On at least 30 held-out questions balanced across the three topics, including ambiguous and unsupported cases, retrieve a gold clause in the top five on at least 90% of answerable cases. Report the denominator and failures by topic.
- Open every cited locator in the frozen suite. Require every material policy claim to be supported and every critical number and exception to match the reviewed source. Require the expected clarification or abstention on all ambiguous and unsupported release cases.
- Replay synthetic voice variants through the same cases, including an interruption, denied mic permission and service failure. Record median and p95 timing from end of speech to verified text and first approved audio. Start with a p95 audio budget of six seconds and revisit it with measured results.
- Run unit tests for page mapping and version selection, API contract tests for all answer states, and end-to-end tests for citation opening, text fallback, session teardown and expired sources. Attach results to each release alongside the corpus hash, model configuration, privacy review and known limits.
