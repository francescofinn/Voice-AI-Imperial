# Voice-AI-Imperial

Policy Desk is a student project exploring how to make Imperial College London’s academic policies easier to navigate by voice or text.

## Run the prototype

Use Node.js 22.13 or newer and npm. From the repository root:

```sh
cd frontend
npm ci
npm run dev -- --hostname 127.0.0.1
```

Open the local URL printed by Next.js. The frontend uses the Next.js App Router, React, Tailwind CSS and shadcn/ui. Its font and Imperial artwork are served locally. No environment variables or service accounts are needed.

## Try it

- Type a question or pick a category to fill the composer. Press Enter to send or Shift+Enter for a new line. Chats stay in memory for the current tab and can be reopened with **Search chats**.
- Use the microphone button in the composer to start and end the simulated **Voice demo**. The waveform animates and the elapsed-time counter runs with the microphone off.
- Open **Source library** to inspect four official Imperial references. The BEng Computing example links to page 11 and identifies the entry cohort.

Voice capture, model calls, document indexing and generated advice belong to later milestones. Draft questions use ephemeral component state. The demo has no application analytics or database connection.

## FastAPI starter

The [backend setup guide](backend/README.md) explains how to run the API and its tests without credentials or policy data. The [route inventory](docs/backend-routes.md) covers the three implemented routes and the planned student and operator APIs. The [coworker task](docs/source-routes-task.md) defines the next three source-reading endpoints.

## Project documents

| Document | Decisions and deliverables |
| --- | --- |
| [Project plan](docs/project-plan.md) | Five-person ownership, proposed six-week sequence, FastAPI contract, Supabase RAG pipeline, Realtime WebRTC, privacy review, deployment and QA gates |
| [Policy collection proposal](docs/policy-sources.md) | Official starting URLs, proposed pilot scope, edition and reuse review, citation checks and update workflow |
| [Imperial brand notes](docs/brand.md) | Verified colours, wordmark provenance and coursework-use assumptions |

The first backend milestone is a typed answer to one canonical question with a reviewer-verified citation. Build out the three policy topics and verify abstention before enabling speech. The deployment target is a Vercel frontend, a FastAPI service with persistent connection support, and Supabase Postgres with pgvector.

## Frontend checks

From `frontend/`, run `npm run typecheck` and `npm run build`. Serve the resulting production build with `npm start`. Commit the npm lockfile alongside dependency updates.

See the [frontend development notes](frontend/README.md) for the component map, API handoff and verification steps.

Imperial’s wordmark is subject to the university’s terms, recorded in the brand notes. The Button and Dialog sources come from the shadcn/ui New York registry, with local import paths and scoped Radix packages. Its licence is included in `frontend/shadcn-LICENSE.md`.
