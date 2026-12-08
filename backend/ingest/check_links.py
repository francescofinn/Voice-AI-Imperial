"""Check that every document link in data/sources.csv (include=yes) still opens on Imperial's site.

    python check_links.py            # about 1.5 seconds per link, so ~7 minutes for 291 links

Prints a summary and writes data/link_check.csv (url, status, problem) so dead links can be fixed.
"""
from __future__ import annotations

import csv
import sys
import time

import requests

from common import DATA_DIR, PoliteFetcher


def check(fetcher: PoliteFetcher, url: str) -> tuple[str, str]:
    """Return (status, problem). problem is '' when the link opens the real document."""
    if not fetcher.allowed(url):
        return "-", "blocked by robots.txt or not on www.imperial.ac.uk"
    wait = fetcher.delay - (time.monotonic() - fetcher._last)
    if wait > 0:
        time.sleep(wait)
    try:
        with fetcher.session.get(url, timeout=30, allow_redirects=True, stream=True) as resp:
            fetcher._last = time.monotonic()
            status = str(resp.status_code)
            ctype = resp.headers.get("Content-Type", "").lower()
            if resp.status_code >= 400:
                return status, "not found" if resp.status_code == 404 else f"error {status}"
            if url.lower().endswith(".pdf") and "pdf" not in ctype:
                return status, f"opens a web page ({ctype or 'unknown type'}), not the PDF"
            if resp.url.rstrip("/") != url.rstrip("/"):
                return status, f"redirects to {resp.url}"
            return status, ""
    except requests.RequestException as exc:
        fetcher._last = time.monotonic()
        return "-", f"could not connect ({type(exc).__name__})"


def main() -> int:
    src = DATA_DIR / "sources.csv"
    rows = [r for r in csv.DictReader(src.open(encoding="utf-8-sig")) if r["include"].strip().lower() == "yes"]
    if not rows:
        sys.exit(f"No include=yes rows in {src}")
    fetcher = PoliteFetcher()
    results = []
    for i, r in enumerate(rows, 1):
        status, problem = check(fetcher, r["url"])
        results.append({"title": r["title"], "url": r["url"], "status": status, "problem": problem})
        mark = "ok " if not problem else "BAD"
        print(f"[{i:>3}/{len(rows)}] {mark} {status:>3}  {r['title'][:70]}" + (f"  <- {problem}" if problem else ""))

    out = DATA_DIR / "link_check.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["title", "url", "status", "problem"])
        w.writeheader()
        w.writerows(results)

    bad = [x for x in results if x["problem"]]
    print(f"\n{len(results) - len(bad)} links work, {len(bad)} have a problem. Details: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
