# Policy corpus: collect, ingest, search

This loads Imperial's policy documents into Supabase as searchable text, keeping each passage's
heading and page number. No API key is needed. Embeddings (for search by meaning) are a separate,
later step once the team confirms the model.

## 1. Set up Supabase (10 minutes, once)

1. Create a free project at [supabase.com](https://supabase.com) (region: London).
2. **SQL Editor → New query**, paste `supabase/migrations/20261205000000_policy_corpus.sql`, **Run**.
   This creates `sources`, `source_versions`, `chunks` and the `hybrid_search` function.
3. **Connect → Session pooler**, copy the connection string, put your database password in it,
   and add it to `backend/.env`:

   ```
   DATABASE_URL=postgresql://postgres.<project-ref>:<password>@aws-0-eu-west-2.pooler.supabase.com:5432/postgres
   ```

   Never commit `.env`. Share the password with the team privately.

## 2. Install (once)

```bash
cd backend/ingest
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Collect the policy register

```bash
python collect.py
```

This visits the index pages in `seeds.txt` (about 1.5 seconds between requests, honouring
robots.txt, www.imperial.ac.uk only) and writes every policy PDF/Word file it finds to
`data/sources.csv`, with a guessed category, academic year and the heading it was listed under.

Open `data/sources.csv` in Excel and decide what goes in:

- `include=yes`: ingest it (PDFs default to yes).
- `include=review` / `no`: skip it (forms, templates, old pandemic policies).
- Fix `academic_year` where the guess is blank or wrong (e.g. `2026/27`).

To collect more, add index pages to `seeds.txt` (for example, uncomment the programme
specifications line) and run `collect.py` again. Your earlier `include` choices are kept.

## 4. Load into Supabase

```bash
python ingest.py run --dry-run --limit 3   # check parsing first: see data/chunks/*.jsonl
python ingest.py run                       # parse, chunk and upload everything marked yes
```

Each document becomes one `source_versions` row (status `staged`) and many `chunks`, each keeping
its heading path, printed page label and PDF page number. Re-running skips documents whose
bytes have not changed, and a changed file becomes a new version.

## 5. Approve, then search

Only approved, current versions are searchable.

```bash
python ingest.py list
python ingest.py approve <version_id> --by "Your name"
python query.py "Can I resit a failed module?"
python query.py "How do I claim mitigating circumstances?" --year 2026/27
```

This is keyword search for now. Check the top results open on the right page. That is your first
end-to-end citation test.

## 6. Later: embeddings

When the team confirms the model (planned: OpenAI `text-embedding-3-small`, 1536 dimensions),
add `POLICY_DESK_OPENAI_API_KEY` to `backend/.env`, `pip install openai`, then:

```bash
python ingest.py embed                         # fills in every chunk without an embedding
python query.py "Can I resit a failed module?" --semantic
```

## Notes for the API team

- Call `hybrid_search(query_text, query_embedding, match_count, filter_year => ...)`. Pass
  `query_embedding => null` for keyword-only search. Once chunks are embedded, embed the question with
  the same model (`Embedder().query(text)` in `embed.py`).
- RLS is on with no public policies: only the server (database URL / secret key) can read the tables.
- Permission: `docs/policy-sources.md` notes Imperial's site does not state a licence for copying
  policies into an external service. Raw files stay in `data/raw/` on your machine (git-ignored).
  Ask the supervisor or quality@imperial.ac.uk before making excerpts public.
