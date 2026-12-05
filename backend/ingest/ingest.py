"""Load approved policy documents into Supabase (sources -> source_versions -> chunks).

    python ingest.py run                    # load every include=yes row in data/sources.csv (text only)
    python ingest.py run --dry-run          # parse + chunk only, write data/chunks/*.jsonl, no database
    python ingest.py embed                  # LATER: add embeddings to chunks that don't have one yet
    python ingest.py list                   # show versions and their review status
    python ingest.py approve <version_id> --by "Shoaib"   # make a version searchable

Needs DATABASE_URL (Supabase -> Connect -> Session pooler connection string) unless --dry-run.
Re-running is safe: a document whose bytes have not changed is skipped.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

from common import CHUNKER_VERSION, DATA_DIR, PARSER_VERSION, PoliteFetcher, guess_academic_year, sha256_bytes
from parse import chunk, parse_html, parse_pdf


def load_env() -> None:
    env = Path(__file__).resolve().parents[1] / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def connect():
    import psycopg

    url = os.environ.get("DATABASE_URL") or os.environ.get("POLICY_DESK_DATABASE_URL")
    if not url:
        sys.exit("Set DATABASE_URL (Supabase -> Connect -> Session pooler) in backend/.env or your shell.")
    return psycopg.connect(url, autocommit=True)  # each document is its own explicit transaction


def vec(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def fetch_cached(fetcher: PoliteFetcher, url: str) -> tuple[bytes, str]:
    raw = DATA_DIR / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    key = re.sub(r"[^A-Za-z0-9._-]", "_", url.split("://", 1)[-1])[-150:]
    path = raw / key
    if path.exists():
        data = path.read_bytes()
    else:
        resp = fetcher.get(url)
        data = resp.content
        path.write_bytes(data)
    media = "application/pdf" if data[:4] == b"%PDF" else "text/html"
    return data, media


def cmd_run(args) -> int:
    rows = [r for r in csv.DictReader(args.csv.open(encoding="utf-8-sig")) if r["include"].strip().lower() == "yes"]
    rows = [r for r in rows if r["kind"] in ("pdf", "html")]
    if args.limit:
        rows = rows[: args.limit]
    if not rows:
        sys.exit(f"No include=yes rows in {args.csv}")

    fetcher = PoliteFetcher()
    conn = None if args.dry_run else connect()
    out_dir = DATA_DIR / "chunks"
    out_dir.mkdir(parents=True, exist_ok=True)
    totals = {"new": 0, "unchanged": 0, "failed": 0, "chunks": 0}

    for i, row in enumerate(rows, 1):
        url, title = row["url"], row["title"]
        print(f"[{i}/{len(rows)}] {title[:70]}")
        try:
            data, media = fetch_cached(fetcher, url)
            digest = sha256_bytes(data)
            if conn and version_exists(conn, url, digest):
                print("    unchanged, skipped")
                totals["unchanged"] += 1
                continue
            paras, warnings = parse_pdf(data) if media == "application/pdf" else parse_html(data.decode("utf-8", "replace"))
            chunks = chunk(paras)
            if not chunks:
                raise ValueError("no text extracted")
            for w in warnings[:5]:
                print(f"    warning: {w}")
            slug = re.sub(r"[^a-z0-9]+", "-", title.lower())[:60].strip("-")
            with (out_dir / f"{slug}.jsonl").open("w") as f:
                for c in chunks:
                    f.write(json.dumps({k: v for k, v in c.__dict__.items() if k != "embedding"}) + "\n")

            if conn:
                save(conn, row, digest, media, chunks, warnings)
            print(f"    {len(chunks)} chunks" + (" (dry run)" if args.dry_run else " staged"))
            totals["new"] += 1
            totals["chunks"] += len(chunks)
        except Exception as exc:
            totals["failed"] += 1
            print(f"    FAILED: {exc}")

    print(f"\nDone: {totals['new']} new, {totals['unchanged']} unchanged, {totals['failed']} failed, "
          f"{totals['chunks']} chunks. Chunk previews are in {out_dir}")
    if not args.dry_run and totals["new"]:
        print("New versions are 'staged'. Check them, then: python ingest.py list / approve <version_id>")
    return 0


def version_exists(conn, url: str, digest: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "select 1 from source_versions v join sources s on s.id = v.source_id "
            "where s.canonical_url = %s and v.content_sha256 = %s",
            (url, digest),
        )
        return cur.fetchone() is not None


def save(conn, row, digest, media, chunks, warnings) -> None:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            """insert into sources (title, canonical_url, parent_url, section, category)
               values (%s, %s, %s, %s, %s)
               on conflict (canonical_url) do update
                 set title = excluded.title, parent_url = excluded.parent_url,
                     section = excluded.section, category = excluded.category
               returning id""",
            (row["title"], row["url"], row.get("parent_url") or None, row.get("section") or None,
             row.get("category") or None),
        )
        source_id = cur.fetchone()[0]
        year = row.get("academic_year") or guess_academic_year(row["url"], row["title"])
        cur.execute(
            """insert into source_versions (source_id, academic_year, content_sha256, media_type,
                 parser_version, chunker_version, edition)
               values (%s, %s, %s, %s, %s, %s, %s) returning id""",
            (source_id, year, digest, media, PARSER_VERSION, CHUNKER_VERSION,
             "; ".join(warnings[:3]) or None),
        )
        version_id = cur.fetchone()[0]
        with cur.copy(
            "copy chunks (version_id, ordinal, heading, content, page_label, page_index, page_end, "
            "html_anchor, token_count) from stdin"
        ) as cp:
            for c in chunks:
                cp.write_row((version_id, c.ordinal, c.heading, c.content, c.page_label, c.page_index,
                              c.page_end, c.html_anchor, c.token_count))


def cmd_embed(args) -> int:
    """Fill in embeddings for chunks that don't have one (run once the team picks a model)."""
    from embed import Embedder

    emb = Embedder(fake=args.fake_embeddings)
    with connect() as conn:
        while True:
            with conn.cursor() as cur:
                cur.execute("select id, coalesce(heading, ''), content from chunks "
                            "where embedding is null order by id limit 200")
                rows = cur.fetchall()
            if not rows:
                break
            vectors = emb.passages([f"{h}\n{t}" for _, h, t in rows])
            with conn.transaction(), conn.cursor() as cur:
                for (cid, _, _), v in zip(rows, vectors):
                    cur.execute("update chunks set embedding = %s::extensions.vector where id = %s", (vec(v), cid))
                cur.execute(
                    "update source_versions set embedding_model = %s, embedding_dim = %s "
                    "where id in (select version_id from chunks where id = any(%s))",
                    (emb.model_name if not emb.fake else "fake-test", emb.dim, [r[0] for r in rows]),
                )
            print(f"embedded {len(rows)} chunks")
    print("All chunks have embeddings.")
    return 0


def cmd_list(args) -> int:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """select v.id, v.review_status, v.is_current, coalesce(v.academic_year, '?'),
                      count(c.id), s.title
               from source_versions v join sources s on s.id = v.source_id
               left join chunks c on c.version_id = v.id
               group by v.id, s.title order by s.title"""
        )
        for vid, status, current, year, n, title in cur.fetchall():
            print(f"{vid}  {status:<9} {'current' if current else '       '}  {year:<8} {n:>4} chunks  {title[:60]}")
    return 0


def _approve_one(cur, version_id, by: str) -> None:
    cur.execute("select source_id from source_versions where id = %s", (version_id,))
    row = cur.fetchone()
    if not row:
        sys.exit(f"No such version: {version_id}")
    cur.execute(
        "update source_versions set is_current = false, superseded_by = %s "
        "where source_id = %s and is_current and id <> %s",
        (version_id, row[0], version_id),
    )
    cur.execute(
        "update source_versions set review_status = 'approved', is_current = true, "
        "reviewed_by = %s, reviewed_at = now() where id = %s",
        (by, version_id),
    )


def cmd_approve(args) -> int:
    if not args.all_staged and not args.version_id:
        sys.exit("Give a version_id, or --all-staged to approve everything still staged.")
    with connect() as conn, conn.transaction(), conn.cursor() as cur:
        if args.all_staged:
            cur.execute("select id from source_versions where review_status = 'staged' order by created_at")
            ids = [r[0] for r in cur.fetchall()]
            for vid in ids:
                _approve_one(cur, vid, args.by)
            print(f"Approved {len(ids)} staged version(s). They are now searchable.")
        else:
            _approve_one(cur, args.version_id, args.by)
            print("Approved and made current. It is now searchable.")
    return 0


def main() -> int:
    load_env()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--csv", type=Path, default=DATA_DIR / "sources.csv")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--limit", type=int)
    e = sub.add_parser("embed")
    e.add_argument("--fake-embeddings", action="store_true", help="offline testing only")
    sub.add_parser("list")
    a = sub.add_parser("approve")
    a.add_argument("version_id", nargs="?")
    a.add_argument("--all-staged", action="store_true", help="approve every version still staged")
    a.add_argument("--by", required=True)
    args = ap.parse_args()
    return {"run": cmd_run, "embed": cmd_embed, "list": cmd_list, "approve": cmd_approve}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
