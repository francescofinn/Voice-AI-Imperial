# Policy Desk frontend

Run from `frontend/` with `npm ci` and `npm run dev -- --hostname 127.0.0.1`. The prototype works without service credentials. Run `npm run typecheck` and `npm run build` before review. `npm start` serves the production build.

## Opening policy documents

The Source library and answer citations use `PolicyDocumentLink`. Use the same component for document results when source search is added. Official Imperial PDF URLs open in a native preview dialog, so closing it restores the original list or conversation and focus. The overlay uses the supplied `public/Imperial_logo2.png` at its original aspect ratio. It transitions on the frame's load signal and stops waiting after 12 seconds. Retry and **Open official source** remain available throughout. Reduced motion removes the pulse and reveal animations.

The browser's frame load signal does not confirm that a cross-origin PDF rendered successfully. Some links, browser PDF settings, or site policies prevent inline viewing. The official link remains available in every preview state. Other HTTPS links open normally in a new tab, with a brief branded handoff in the app and no attempt to observe the external tab's load state. No document proxy or backend route is used.

Official URL fragments are preserved. The citation mapper can also supply a one-based `viewerPage` for a PDF URL without a fragment. Keep that value separate from the printed `pageLabel`, which is displayed to the student.

Edge checks used a controlled PDF response to exercise the library and citation links, including page 11, loading and reveal, a stalled response, retry, reduced motion, disabled PDF viewing, the official new-tab handoff, and return focus. The test does not establish inline availability for any live publisher URL.

## Aurora layout and local chats

The welcome artwork is anchored to the full-width app shell, with layered gradients and a static, low-contrast SVG ribbon behind the constrained workspace. The decorative layer is hidden from assistive technology and does not receive pointer events. It is removed when the conversation starts.

**Search chats** opens a grouped history from the sidebar. Groups use the last submitted turn or voice reply, with newer activity first. The cutoffs are seven and thirty elapsed days. Older entries are labelled by month and year. Reopening a chat leaves its date intact. Search filters the same titles and message content within each group. This refinement reuses tab memory, so older groups appear only if this tab's history spans those dates. Account history and cross-device persistence depend on a future backend contract.

- `src/app/layout.tsx` mounts `PolicyShell` across the assistant and source library. `shell-header.tsx` renders the collapsible rail and compact mobile menu. The logo toggle uses the supplied `public/imperial-I.jpeg` at 36 pixels with its original proportions and colours.
- `policy-shell.tsx` owns active and recent chats in memory. New chat archives the current conversation after it has a submitted turn. Search matches question and answer text, and selecting a result reopens its conversation. A draft attached to an archived conversation is restored with it. A draft with no submitted turns is cleared by New chat. Refreshing or closing the tab clears local history. The shell adds no browser storage or backend history API.
- `assistant-workspace.tsx`, `rotating-heading.tsx`, `message-composer.tsx` and `globals.css` provide the welcome aurora, stable seven-second crossfade, glass input and category chips. The heading pauses with input focus or draft text and respects reduced motion. The screen reader heading stays fixed. The conversation view keeps the sticky composer without the aurora.
- The answer client and voice adapter are shared with the previous design. Navigating to the library stops any in-flight assistant request or voice session. An interrupted text request can be retried after returning. Connected replies remain in the tab’s history.

Codex implemented the layout, chat-state changes and styles described here. Edge checks covered 320, 390, 768, 1280 and 1440 CSS pixels, including sidebar navigation, search and reopening chats, heading rotation and reduced motion, composer growth, long-thread scrolling, and simulated voice. Text API and voice lifecycle fixtures also passed. The earlier redesign stages below document the preceding implementation.

## Review stages and AI-assisted changes

Codex inspected the frontend and API documentation, implemented the changes below, and ran the checks described here. These are review groupings with suggested commit messages for the student maintainer.

| Stage | Files and decisions | Suggested commit message |
| --- | --- | --- |
| Layout and conversation | `src/app/page.tsx`, `src/app/globals.css`, `src/components/shell-header.tsx`, `assistant-workspace.tsx`, `message-composer.tsx` and `src/lib/conversation.ts`. The App Router page renders the interactive workspace. React state holds drafts and turns, while refs handle focus and prevent overlapping sends. A TypeScript union keeps each turn in a pending, error or completed state. A compact header and topic cards save space compared with a sidebar for the two existing routes. | `feat(frontend): redesign Policy Desk around text conversations` |
| Voice preview | `src/components/voice-session.tsx`, `message-composer.tsx` and `src/app/globals.css`. The voice control opens a compact session with the existing waveform. The timer effect cleans up when the session ends. A small panel keeps the text composer available throughout the simulation. | `feat(frontend): add compact simulated voice controls` |
| Sources and citations | `src/components/conversation-turn.tsx`, `src/lib/conversation.ts`, `src/app/sources/page.tsx` and `src/app/globals.css`. The static library still uses `src/lib/sources.ts`. Native disclosure keeps citation details in the thread. Citation links open separately and React renders supplied text as text. With four library entries, a searchable index would add controls without much benefit. | `feat(frontend): improve source discovery and citation display` |
| Verification and handoff | Root `README.md` and this file. Codex ran the existing npm checks, exercised the built app in Edge, inspected the changed files through PyCharm, and checked future message states using fictional render fixtures. | `docs(frontend): record preview behavior and API handoff` |

## API handoff

- See the [integration handoff](INTEGRATION.md) for the inspected backend branches, optional FastAPI connection, voice adapters, remaining contracts and coursework record. With no API URL configured, the preview makes no request.
- Map validated answer states to user-facing blocks. Map citation IDs, titles, exact versions, locators, URLs and excerpts from the approved response. Add claim-level citation links when the backend defines that mapping. Citation URLs require HTTPS and exclude embedded credentials. The UI shows missing-link and missing-source states.
- The browser holds follow-ups in memory. The preview does not pass prior turns to any API. Agree how the backend associates follow-up requests and handles pilot identity before enabling live answers.
- `VoiceSession` is presentation for a local simulation. The future transport will need explicit microphone permission, session lifecycle and error handling, and a way to deliver the same validated answer data as text. The planned endpoints are in the [backend route inventory](../docs/backend-routes.md).

## Review checklist

The redesign passed `npm run typecheck` and `npm run build`. Edge smoke checks passed at 1440, 768, 375 and 320 CSS pixels. They covered keyboard and dialog focus, suggestions, whitespace rejection, multiline input, follow-ups, voice timing, reset, long-thread scrolling, source navigation and local-only requests. Synthetic rendering checks covered pending and retry states, formatting, source metadata, missing sources and unsafe URLs.

- Use keyboard navigation to reach the sidebar, composer, category chips, voice controls and library. Try Enter, Shift+Enter, whitespace-only input and consecutive follow-ups. Start a new chat, search for a word in the previous chat and reopen it.
- Start and end the voice demo. The timer and waveform stop when the session ends. Check the visible microphone state and try reduced motion in the browser.
- At mobile and desktop widths, check that the composer stays accessible in a long thread and that reading older messages does not force a jump. Check the four sources, including the existing programme PDF link to page 11.
- With fictional data, exercise pending and error turns, multiline response blocks, with and without citations, and a malformed source URL. The public preview only supplies its local completion state. Live service failures, real citations and clipboard behavior for generated answers require further integration testing.
- No frontend lint or test scripts are defined in `package.json`. PyCharm reports the existing Tailwind `@theme` directive as an unknown CSS rule. The production compiler accepts it. The browser checks are smoke tests and do not establish formal WCAG conformance.

## Voice privacy copy for the completed application

The current app runs a simulation with no microphone capture. The separate WebRTC client requires a secure browser context, requests microphone permission when a live session starts and stops local microphone tracks on teardown. The homepage supplies no live voice adapter. The repository includes an intended voice route contract and optional provider settings, but no wired provider session or deployment configuration that establishes end-to-end data handling.

Draft for team review before publication:

> Policy Desk accesses your microphone only after you grant permission and initiate a voice session. Your audio is processed in real time through a secure connection to generate responses, rather than being permanently stored as a voice recording. Microphone access ends when you terminate the voice session, and access to any temporarily processed data is restricted to authorised services and personnel responsible for operating the system.

Confirm these details against the deployed application and the provider account configuration before publishing that wording.

- Which provider and services process audio or transcripts, and in which regions processing and storage occur, including any media relays.
- Whether the application, hosting infrastructure or provider stores raw audio, transcripts or derived data in buffers, logs, monitoring systems or backups.
- Retention periods and deletion behavior for each data type, including provider defaults and account settings, and what happens when a session ends or disconnects.
- Which service identities and staff can access each data type, including provider personnel, and how those permissions are enforced.
- How browser, backend and provider traffic is secured in the deployed system and how remote sessions and transient context are closed or expired.
## Account and IAM integration

The root layout currently uses the signed-out default. Once the team’s IAM flow is available, wrap `PolicyShell` in a client integration boundary and pass it the current `AccountSession` from `src/lib/account-session.ts`. The type describes frontend state only. It does not specify routes, credentials or a provider. Keep test sessions in the test harness.

- Map resolved IAM sessions to authenticated UI state using a stable, non-secret subject identifier. Report loading when the identity is unresolved, expired when IAM expires it, and error when session verification fails. Keep the same authenticated subject during background refresh only while that session is still valid.
- Wire actions to the agreed sign-in and sign-out flow. On sign-out or account switch, publish the invalidated or unresolved session promptly, before completing any redirect or asynchronous cleanup. If the invalidated session cannot be revoked, follow the IAM team’s error handling without restoring stale chat state. The keyed workspace discards drafts, active and recent chats, and open account UI on identity changes. Unmounting also invokes the existing request and voice cleanup.
- Supply `signIn` for signed-out and expired sessions, `signOut` for authenticated sessions and optional `retry` for verification errors. These callbacks return `Promise<void>`. Publish the updated session through the prop and reject failed actions so the menu can show a generic error. Without `signIn`, the sign-in item remains disabled.
- Pass a read-only `profile` object (empty is valid). All fields are optional. Use `fullName` for display and initials, `email` for the address, `programme` for the degree title and `studyLevel` for the confirmed value `undergraduate` or `postgraduate`. Supply `entryCohort` only for the academic intake the student entered in, such as `2024/25`. Never substitute the current academic year or infer fields from other values. Omit unknown or unapproved values.
- Keep profile and chat data in memory. Existing answer requests omit profile fields. Agree canonical values and permission to send them before mapping to `scope.programme`, `scope.study_level` or `scope.entry_cohort` in `POST /v1/answers`.

Confirm with the IAM owner the session source and stable subject, login and logout actions, session refresh, expiry and cross-tab invalidation behavior, profile fields and their edit permissions, approved session transport, and which backend routes require authorisation. Backend services must enforce authorisation independently of the sidebar.
