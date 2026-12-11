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

The voice demo does not request microphone access or collect, send or store microphone audio. The standalone frontend keeps chats in tab memory and can be run without an answer service.

## Why not a general chatbot?

Unlike a general-purpose chatbot, Policy Desk is specifically designed to navigate Imperial's academic policies using a controlled collection of reviewed university documents. It considers the student's degree programme and entry cohort, providing traceable references to the relevant document, section and page rather than relying solely on an AI-generated response. Where sufficient verified information is unavailable, Policy Desk requests clarification or identifies the question as outside its supported scope rather than providing potentially misleading guidance.

**Worked example.** “Where are the resit rules for BEng Computing students who entered in 2026/27?” The answer service identifies BEng Computing as the programme, 2026/27 as the entry cohort and resits as the topic. It matches those details to a reviewed source record for the Resits section on printed page 11 of the 2026/27 programme specification. The same example is available in the sidebar Help dialog. [Official BEng Computing (G400) programme specification, page 11](https://www.imperial.ac.uk/media/imperial-college/study/programme-specifications/computing/2627/G400-BEng-Computing-2026-27.pdf#page=11)

The pilot answer service covers location questions about Resits and Progression for BEng Computing (G400) students who entered in 2026/27. Personal eligibility questions and other programmes, entry cohorts and topics are outside its coverage. For academic decisions, check the applicable regulations or ask university staff.

## FastAPI backend

The first typed answer locates the Resits or Progression section for a BEng Computing student who entered in 2026/27. It returns the document, section, printed page and a direct PDF link. FastAPI reads reviewed citation locations from the existing Supabase corpus. The frontend still runs independently.

The [backend setup guide](backend/README.md) includes a sample question, the read-only database setup and the separate operator source register. The [route inventory](docs/backend-routes.md) documents endpoints, request parameters, responses and errors.

The next retrieval milestone is to review more editions, verify reuse permissions for excerpts, and test substantive questions across the three policy topics before enabling speech. The deployment target is a Vercel frontend, a FastAPI service with persistent connection support, and Supabase Postgres with pgvector.

## Frontend checks

From `frontend/`, run `npm run typecheck` and `npm run build`. Serve the resulting production build with `npm start`. Commit the npm lockfile alongside dependency updates.

See the [frontend development notes](frontend/README.md) for the component map, API handoff and verification steps.

Imperial’s wordmark is subject to the university’s terms, recorded in the [brand notes](docs/brand.md). The Button and Dialog sources come from the shadcn/ui New York registry, with local import paths and scoped Radix packages. Its licence is included in `frontend/shadcn-LICENSE.md`.
