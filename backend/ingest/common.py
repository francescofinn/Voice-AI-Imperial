"""Shared helpers for the Policy Desk collector and ingester."""
from __future__ import annotations

import hashlib
import os
import re
import time
import urllib.robotparser
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

DATA_DIR = Path(__file__).resolve().parent / "data"
USER_AGENT = os.environ.get(
    "POLICY_DESK_USER_AGENT",
    "PolicyDeskStudentProject/0.1 (Imperial MSc group project; contact via quality@imperial.ac.uk)",
)
ALLOWED_HOST = "www.imperial.ac.uk"
REQUEST_DELAY_S = float(os.environ.get("POLICY_DESK_REQUEST_DELAY", "1.5"))

PARSER_VERSION = "pymupdf-bs4-3"
CHUNKER_VERSION = "heading-paragraph-350-1"
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIM = 1536  # must match vector(1536) in the migration


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def guess_academic_year(*texts: str) -> str | None:
    """Find '2026-27', '2026/27', '2026_27' or '2627' style years in a URL or title."""
    for t in texts:
        if not t:
            continue
        m = re.search(r"(20\d\d)\s*[-/_–.]\s*(?:20)?(\d\d)(?!\d)", t)
        if m:
            return f"{m.group(1)}/{m.group(2)}"
        m = re.search(r"/(\d\d)(\d\d)/", t)  # e.g. /2627/ in programme-spec paths
        if m and int(m.group(2)) == int(m.group(1)) + 1:
            return f"20{m.group(1)}/{m.group(2)}"
    return None


def estimate_tokens(text: str) -> int:
    return int(len(text.split()) * 1.33) + 1


class PoliteFetcher:
    """Serial, rate-limited fetching that honours robots.txt and stays on www.imperial.ac.uk."""

    def __init__(self, delay: float = REQUEST_DELAY_S):
        self.delay = delay
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._last = 0.0
        self._robots = urllib.robotparser.RobotFileParser()
        self._robots.set_url(f"https://{ALLOWED_HOST}/robots.txt")
        self._robots_ok = False

    def _ensure_robots(self) -> None:
        if not self._robots_ok:
            try:
                self._robots.read()
                self._robots_ok = True
            except Exception as exc:
                raise ConnectionError(f"Could not read https://{ALLOWED_HOST}/robots.txt ({exc}). "
                                      "Check your internet connection and try again.") from exc

    def allowed(self, url: str) -> bool:
        p = urlparse(url)
        if p.scheme != "https" or p.netloc != ALLOWED_HOST:
            return False
        self._ensure_robots()
        return self._robots.can_fetch(USER_AGENT, url)

    def get(self, url: str) -> requests.Response:
        if not self.allowed(url):
            raise PermissionError(f"Not allowed to fetch {url}")
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        resp = self.session.get(url, timeout=30, allow_redirects=True)
        self._last = time.monotonic()
        if not self.allowed(resp.url):
            raise PermissionError(f"Redirected off the allowlist: {url} -> {resp.url}")
        if resp.status_code in (401, 403):
            raise PermissionError(f"Access denied ({resp.status_code}) for {url}")
        resp.raise_for_status()
        return resp


def absolute(base: str, href: str) -> str:
    return urljoin(base, href.split("#")[0]).strip()


@dataclass
class Chunk:
    ordinal: int
    heading: str | None
    content: str
    page_label: str | None = None
    page_index: int | None = None
    page_end: int | None = None
    html_anchor: str | None = None
    token_count: int = 0
    embedding: list[float] = field(default_factory=list)
