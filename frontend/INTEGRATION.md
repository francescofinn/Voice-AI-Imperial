# Policy Desk integration

## Text setup

Set `NEXT_PUBLIC_POLICY_DESK_API_URL=http://127.0.0.1:8000` in `frontend/.env.local` when running FastAPI on the same computer as the browser. Restart Next.js after editing it. For deployment, set this variable to the public HTTPS base address of your FastAPI service before building the frontend. The browser appends `/v1/answers`. An unset variable enables local preview mode.

FastAPI uses a configured hosted model to answer from retrieved policy passages. Without model settings it offers a limited rule-based section locator. Both modes use the same public FastAPI URL. Set `POLICY_DESK_ANSWER_DATABASE_URL` on the backend and allow the frontend origin in `POLICY_DESK_ALLOWED_ORIGINS`. Keep credentials server-side. [Backend setup](../backend/README.md)

A successful answer includes text and citation metadata. The chat displays the printed page and opens the source at the PDF viewer page. Clarifications and unsupported questions can have empty citation lists. An unavailable corpus returns HTTP 503. [Route contracts](../docs/backend-routes.md)

## Voice adapter

The documented routes are `POST /v1/voice/sessions` (SDP offer → SDP answer and opaque app session ID), `GET /v1/voice/sessions/{session_id}/events` (SSE), and `DELETE /v1/voice/sessions/{session_id}` (teardown). These are planned. Browser code makes no calls to these routes until a concrete adapter is supplied.

`src/lib/voice-client.ts` defines an internal `VoiceAdapter` with typed negotiation, subscriptions, teardown and an optional remote audio verifier. Its event names are frontend types only. Implement the wire mapping in a client module and pass a stable adapter to `AssistantWorkspace` from a client wrapper. The workspace exposes **Start live voice** only with an adapter. Clicking it requests microphone access. It disables the outgoing track while negotiating, waits for ICE gathering and activates the microphone when the peer connects. Stopping or navigating away closes the peer, releases tracks and attempts server teardown. A permission grant or negotiation result that arrives after cancellation is cleaned up. The control shows permissions, connection, listening, processing, speaking and failure states. Listening and processing come from mapped service events, and speaking comes from actual playback. The simulator remains separately labelled.

Before wiring the adapter, agree on:

1. The exact SDP body, content type, answer and session ID fields, idempotency header and retry semantics. The browser module currently sends one complete offer after ICE gathering. Confirm non-trickle ICE support and ICE/STUN/TURN provisioning. Keep long-lived provider credentials on the server.
2. Pilot session ownership and authentication for startup, SSE, approved audio and teardown. Confirm cookie versus bearer transport, CORS methods/headers (including `DELETE`), reconnect/replay semantics and server expiry for abandoned sessions. If startup is canceled before the browser receives a session ID, server expiry/idempotency must cover any upstream call already created.
3. Event names, JSON schemas, ordered turn and response IDs, stream failures, transcript correction, interrupts and the normalized validated answer. Translate errors and closed streams into a terminal event, or recover within the adapter while respecting turn order. Only emit a completed voice turn once.
4. Verified audio delivery. For WebRTC output, use the documented buffering/verification approach and correlate media completion with turn and response IDs. If the team chooses server-generated clips, fetch the owner-authorized, short-lived clip and validate it before emission. The browser plays only a `verified-audio` blob matching the latest accepted answer turn, and invalidates it on interruption or session end. It does not autoplay an unverified remote track. The adapter must discard stale and mismatched output before emission. Agree the supported codecs and test autoplay blocking; the control offers manual playback when browser playback is blocked.

## After merge

1. Run the frontend against the merged API with the public base URL and matching allowed origin. Check the OpenAPI request and successful response against the decoder, exercise all three success states and verify links against reviewed documents. Confirm access-denied, unavailable and retry behavior, plus follow-ups with the same session identity.
2. Publish the final citation/voice contracts, then add the wire adapters on the frontend. Use HTTPS outside loopback. Test permission denial and late approval, startup cancellation, session teardown, ICE failure, SSE loss, duplicate events, interruption, delayed audio, playback blocked by browser policy and API timeouts. Verify that no unverified audio plays and microphone indicators match device activity on desktop and mobile.
3. Run `npm run typecheck` and `npm run build`. The package has no separate test or lint script.

For this change, both npm checks passed. Focused Node fixtures exercised preview isolation, request serialization, decoder states, rejection and retry handling, cancellation, and citation mapping. Stubbed browser media and peer connections exercised permission denial, late permission or negotiation after cancellation, connection state and microphone/session cleanup. No live API, physical microphone, WebRTC media path or audio playback was tested.

## AI-assisted work record

Codex compared advertised branch refs and inspected FastAPI, corpus SQL/CLI and project plans. Codex added `.env.example`, `src/lib/api-client.ts`, `src/lib/voice-client.ts` and `src/components/live-voice-control.tsx`. It updated `src/lib/conversation.ts`, `assistant-workspace.tsx`, `conversation-turn.tsx`, `message-composer.tsx` and `shell-header.tsx` for request state, user feedback and optional voice transport. It updated frontend documentation and ran build and integration-boundary checks. The voice adapter still requires a backend implementation and contract review.

