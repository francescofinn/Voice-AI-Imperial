"""Try a question against the approved corpus (keyword search until embeddings are added).

    python query.py "Can I resit a failed module?"
    python query.py "How do I claim mitigating circumstances?" --year 2026/27 -k 5
    python query.py "What happens if I submit coursework late?" --open 1   # open result 1 in your browser
    python query.py "How is the course assessed?" --programme "Chemical Engineering"

Programme specifications are left out unless you give --programme (or --all-programmes).
"""
from __future__ import annotations

import argparse
import webbrowser

from embed import Embedder
from ingest import connect, load_env, vec


def main() -> int:
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--year")
    ap.add_argument("--semantic", action="store_true", help="also use embeddings (after `ingest.py embed`)")
    ap.add_argument("--fake-embeddings", action="store_true")
    ap.add_argument("--programme", help="also search this programme's specification, e.g. \"Chemical Engineering\"")
    ap.add_argument("--all-programmes", action="store_true", help="also search every programme specification")
    ap.add_argument("--open", type=int, metavar="N", help="open result N's document in your web browser")
    args = ap.parse_args()

    qvec = None
    if args.semantic:
        qvec = vec(Embedder(fake=args.fake_embeddings).query(args.question))
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            "select source_title, page_label, page_index, heading, content, canonical_url, score "
            "from hybrid_search(%s, %s::extensions.vector, %s, filter_year => %s, "
            "programme => %s, include_all_programmes => %s)",
            (args.question, qvec, args.k, args.year, args.programme, args.all_programmes),
        )
        rows = cur.fetchall()
    links = []
    if not rows:
        print("No matches. Try different words, or check versions are approved (python ingest.py list).")
    for n, (title, label, idx, heading, content, url, score) in enumerate(rows, 1):
        where = f"p. {label}" if label else "web page"
        link = f"{url}#page={idx}" if idx else url
        links.append(link)
        print(f"\n{n}. {title}  [{where}]  score {score:.4f}")
        if heading:
            print(f"   {heading}")
        print("   " + content[:300].replace("\n", " ") + ("..." if len(content) > 300 else ""))
        print(f"   {link}")
    if args.open:
        if not 1 <= args.open <= len(links):
            print(f"\nThere is no result {args.open}.")
        else:
            print(f"\nOpening result {args.open} in your browser...")
            webbrowser.open(links[args.open - 1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
