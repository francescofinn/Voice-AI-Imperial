"""Collect a register of Imperial policy documents into data/sources.csv.

Starts from the index pages in seeds.txt, follows links on www.imperial.ac.uk only,
and records every PDF/Word document (and listed HTML guidance pages) it finds.

    python collect.py                 # build data/sources.csv from seeds.txt
    python collect.py --seeds my.txt  # use another seed list

Review the CSV by hand afterwards: set include=yes for documents to ingest.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from common import DATA_DIR, PoliteFetcher, absolute, guess_academic_year

DOC_EXT = (".pdf", ".docx", ".doc")
# Pages we are willing to crawl through (keeps the crawl small and on-topic).
CRAWL_PREFIXES = (
    "/about/governance/academic-governance/",
    "/student-records-and-data/for-current-students/",
    "/students/academic-support/",
    "/staff/tools-and-reference/quality-assurance-enhancement/programme-information/",
    # Fees, visas and wellbeing support (student-facing web pages, mostly HTML)
    "/students/fees-and-funding/tuition-fees/",
    "/students/international-students/visas-and-immigration/",
    "/student-support-zone/",
    "/students/student-support-zone/",   # where the Support Zone pages actually live
    "/students/counselling/",
    "/disability-advisory-service/",
    "/admin-services/disability-advisory-service/",
    "/counselling/",
)
SKIP_WORDS = ("research-degree", "research-misconduct", "phd", "thesis", "safety-net",
              "fair-assessment", "covid", "archive")
FIELDS = ["include", "title", "url", "kind", "academic_year", "category", "section",
          "parent_url", "notes"]

CATEGORY_RULES = [
    ("fees and funding", r"tuition|fees-and-funding|fee[-_ ]policy|bursar|scholarship"),
    ("visas and immigration", r"visa|immigration|international-students|confirmation-of-acceptance|atas"),
    ("wellbeing and support", r"student-support-zone|counselling|wellbeing|mental[-_ ]health"),
    ("mitigating circumstances", r"mitigat"),
    ("late submission", r"late[-_ ]submission"),
    ("resits and reassessment", r"re-?sit|reassess|supplementary"),
    ("academic misconduct", r"misconduct|integrity|plagiar"),
    ("board of examiners", r"board[-_ ]of[-_ ]examiners|boards|compensation|borderline"),
    ("regulations", r"regulation"),
    ("programme specification", r"programme[-_ ]specification|/programme-specifications/"),
    ("appeals and complaints", r"appeal|complaint"),
    ("conduct and discipline", r"conduct|disciplin"),
    ("reasonable adjustments", r"adjustment|disabilit|additional[-_ ]exam"),
    ("examinations", r"exam|invigilat|assessment"),
    ("academic calendar", r"calendar|term[-_ ]dates"),
]


def categorise(*texts: str) -> str:
    joined = " ".join(t.lower() for t in texts if t)
    for name, pattern in CATEGORY_RULES:
        if re.search(pattern, joined):
            return name
    return "other"


def nearest_heading(a_tag) -> str | None:
    h = a_tag.find_previous(["h2", "h3", "h4"])
    return h.get_text(" ", strip=True)[:120] if h else None


def read_seeds(path: Path) -> list[tuple[str, int]]:
    seeds = []
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        seeds.append((parts[0], int(parts[1]) if len(parts) > 1 else 1))
    return seeds


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=Path, default=Path(__file__).with_name("seeds.txt"))
    ap.add_argument("--out", type=Path, default=DATA_DIR / "sources.csv")
    ap.add_argument("--max-pages", type=int, default=400, help="safety cap on HTML pages fetched")
    args = ap.parse_args()

    fetcher = PoliteFetcher()
    found: dict[str, dict] = {}
    if args.out.exists():  # keep earlier manual decisions
        with args.out.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                found[row["url"]] = row

    queue = read_seeds(args.seeds)
    seen_pages: set[str] = set()
    fetched = 0
    while queue and fetched < args.max_pages:
        url, depth = queue.pop(0)
        if url in seen_pages:
            continue
        seen_pages.add(url)

        if url.lower().endswith(DOC_EXT):  # a seed that is already a document
            found.setdefault(url, new_row(url, title=Path(urlparse(url).path).stem, parent="seed", section=None))
            continue
        try:
            resp = fetcher.get(url)
        except Exception as exc:
            print(f"  skip {url}: {exc}", file=sys.stderr)
            continue
        fetched += 1
        if "html" not in resp.headers.get("content-type", ""):
            continue
        soup = BeautifulSoup(resp.text, "html.parser")
        page_title = soup.title.get_text(strip=True) if soup.title else url
        print(f"[{fetched}] {page_title[:70]}  ({url})")
        found.setdefault(url, new_row(url, title=page_title, parent="seed", section=None, kind="html"))

        for a in soup.find_all("a", href=True):
            link = absolute(resp.url, a["href"])
            if not fetcher.allowed(link):
                continue
            path = urlparse(link).path.lower()
            text = a.get_text(" ", strip=True)
            if any(w in path for w in SKIP_WORDS):
                continue
            if path.endswith(DOC_EXT):
                if link not in found:
                    found[link] = new_row(link, title=text or Path(path).stem,
                                          parent=resp.url, section=nearest_heading(a))
            elif depth > 0 and path.startswith(CRAWL_PREFIXES) and link not in seen_pages:
                queue.append((link, depth - 1))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(found.values(), key=lambda r: (r["category"], r["title"]))
    with args.out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    docs = sum(1 for r in rows if r["kind"] != "html")
    print(f"\nWrote {len(rows)} entries ({docs} documents) to {args.out}")
    print("Next: open the CSV, set include=yes on the rows to ingest, then run ingest.py")
    return 0


def new_row(url: str, title: str, parent: str, section: str | None, kind: str | None = None) -> dict:
    path = urlparse(url).path.lower()
    kind = kind or ("pdf" if path.endswith(".pdf") else "word")
    return {
        # PDFs are proposed for ingestion; Word files are usually forms; HTML pages need a look.
        "include": "yes" if kind == "pdf" else "review",
        "title": title,
        "url": url,
        "kind": kind,
        "academic_year": guess_academic_year(url, title) or "",
        "category": categorise(url, title, section or ""),
        "section": section or "",
        "parent_url": parent,
        "notes": "",
    }


if __name__ == "__main__":
    raise SystemExit(main())
