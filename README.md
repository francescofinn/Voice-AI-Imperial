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
- The standalone preview simulates voice with the microphone off. With the [Cloudflare transcription setup](backend/README.md#recorded-questions-with-cloudflare-whisper), press the microphone to dictate, then stop and review the draft before sending.
- Open **Source library** to inspect four official Imperial references. The BEng Computing example links to page 11 and identifies the entry cohort.

Live conversational voice and spoken replies are separate from recorded dictation. Draft questions use ephemeral component state. The demo has no application analytics or database connection.

## FastAPI backend

The first typed answer locates the Resits or Progression section for a BEng Computing student who entered in 2026/27. It returns the document, section, printed page and a direct PDF link. FastAPI reads reviewed citation locations from the existing Supabase corpus. The frontend still runs independently.

The [backend setup guide](backend/README.md) includes a sample question, the read-only database setup and the separate operator source register. The [route inventory](docs/backend-routes.md) documents endpoints, request parameters, responses and errors.

The next retrieval milestone is to review more editions, verify reuse permissions for excerpts, and test substantive questions across the three policy topics before enabling speech. The deployment target is a Vercel frontend, a FastAPI service with persistent connection support, and Supabase Postgres with pgvector.

## Frontend checks

From `frontend/`, run `npm run typecheck` and `npm run build`. Serve the resulting production build with `npm start`. Commit the npm lockfile alongside dependency updates.

See the [frontend development notes](frontend/README.md) for the component map, API handoff and verification steps.

Imperial’s wordmark is subject to the university’s terms, recorded in the [brand notes](docs/brand.md). The Button and Dialog sources come from the shadcn/ui New York registry, with local import paths and scoped Radix packages. Its licence is included in `frontend/shadcn-LICENSE.md`.
