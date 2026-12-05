"""Turn a policy PDF or HTML page into heading-aware chunks with page locators."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from common import Chunk, estimate_tokens

TARGET_TOKENS = 350
MAX_TOKENS = 500


@dataclass
class Para:
    heading: str | None
    text: str
    page_label: str | None = None
    page_index: int | None = None
    anchor: str | None = None


# ---------------------------------------------------------------- PDF

def parse_pdf(data: bytes) -> tuple[list[Para], list[str]]:
    """Return paragraphs (with heading path and page) and extraction warnings."""
    import pymupdf

    doc = pymupdf.open(stream=data, filetype="pdf")
    warnings: list[str] = []
    blocks = []  # (page_no, label, text, max_size, bold, y0, y1, page_height)
    sizes: Counter = Counter()

    for pno, page in enumerate(doc):
        label = page.get_label() or str(pno + 1)
        d = page.get_text("dict")
        page_chars = 0
        for b in d["blocks"]:
            if b.get("type") != 0:
                continue
            lines, max_size, bold_chars, chars = [], 0.0, 0, 0
            for line in b["lines"]:
                t = "".join(s["text"] for s in line["spans"]).strip()
                if t:
                    lines.append(t)
                for s in line["spans"]:
                    n = len(s["text"].strip())
                    chars += n
                    sizes[round(s["size"], 1)] += n
                    max_size = max(max_size, s["size"])
                    if s["flags"] & 16 or "bold" in s["font"].lower():
                        bold_chars += n
            text = " ".join(lines).strip()
            if not text:
                continue
            page_chars += chars
            blocks.append((pno + 1, label, text, max_size, bold_chars >= 0.6 * max(chars, 1),
                           b["bbox"][1], b["bbox"][3], page.rect.height))
        if page_chars < 40:
            warnings.append(f"page {pno + 1}: little or no text (scanned image?) - check by hand")

    if not sizes:
        return [], warnings + ["no extractable text"]
    body = sizes.most_common(1)[0][0]

    # Running headers/footers repeat on most pages ("Imperial College London Page 3 of 17").
    # Count each block's text with digits masked; anything on 40%+ of pages is dropped.
    def norm(t: str) -> str:
        return re.sub(r"\d+", "#", t.lower()).strip()
    pages_with: dict[str, set] = {}
    for pno, _, text, _, _, y0, y1, h in blocks:
        if y1 < h * 0.15 or y0 > h * 0.85:  # only blocks in the header/footer zones
            pages_with.setdefault(norm(text), set()).add(pno)
    n_pages = max(len(doc), 1)
    repeated = {t for t, ps in pages_with.items() if len(ps) >= max(3, 0.4 * n_pages) and len(t) < 150}

    paras: list[Para] = []
    stack: list[tuple[float, str]] = []  # (font size, heading text)
    for pno, label, text, size, bold, y0, y1, h in blocks:
        # drop running headers/footers and bare page numbers
        if (y1 < h * 0.07 or y0 > h * 0.93) and len(text) < 90:
            continue
        in_edge = y1 < h * 0.15 or y0 > h * 0.85
        if re.fullmatch(r"(page\s*)?\d+(\s*of\s*\d+)?", text.lower()) or (in_edge and norm(text) in repeated):
            continue
        is_heading = (
            len(text) <= 120
            and not text.endswith((".", ";", ","))
            and (size >= body * 1.15 or (bold and size >= body * 0.95))
        )
        if is_heading:
            while stack and stack[-1][0] <= size + 0.1:
                stack.pop()
            stack.append((size, text))
            continue
        heading = " > ".join(t for _, t in stack[-3:]) or None
        paras.append(Para(heading, text, label, pno))
    return paras, warnings


# ---------------------------------------------------------------- HTML

def parse_html(html: str) -> tuple[list[Para], list[str]]:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "form", "noscript", "aside"]):
        tag.decompose()
    for tag in soup.find_all(attrs={"class": re.compile(r"breadcrumb|section-nav|skip-link", re.I)}):
        tag.decompose()
    root = soup.find("main") or soup.find(id="content") or soup.body or soup
    paras: list[Para] = []
    path: dict[int, str] = {}
    anchor = None
    for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "tr"]):
        if el.name.startswith("h"):
            level = int(el.name[1])
            path = {k: v for k, v in path.items() if k < level}
            path[level] = el.get_text(" ", strip=True)
            anchor = el.get("id") or anchor
            continue
        if el.name == "li" and el.find(["p", "li"]):
            continue  # avoid double counting nested content
        text = el.get_text(" ", strip=True)
        if el.name == "tr":
            cells = [c.get_text(" ", strip=True) for c in el.find_all(["th", "td"])]
            text = " | ".join(c for c in cells if c)
        if len(text) < 3:
            continue
        heading = " > ".join(path[k] for k in sorted(path)) or None
        paras.append(Para(heading, text, anchor=anchor))
    return paras, []


# ---------------------------------------------------------------- chunking

def _split_long(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.;:])\s+(?=[A-Z0-9(])", text)
    out, cur = [], ""
    for s in sentences:
        if cur and estimate_tokens(cur + " " + s) > MAX_TOKENS:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return out


def chunk(paras: list[Para]) -> list[Chunk]:
    """Group consecutive paragraphs under the same heading into ~350-token chunks."""
    chunks: list[Chunk] = []
    buf: list[Para] = []

    def flush():
        if not buf:
            return
        text = "\n".join(p.text for p in buf)
        chunks.append(Chunk(
            ordinal=len(chunks),
            heading=buf[0].heading,
            content=text,
            page_label=buf[0].page_label,
            page_index=buf[0].page_index,
            page_end=buf[-1].page_index,
            html_anchor=buf[0].anchor,
            token_count=estimate_tokens(text),
        ))
        buf.clear()

    for p in paras:
        pieces = _split_long(p.text) if estimate_tokens(p.text) > MAX_TOKENS else [p.text]
        for piece in pieces:
            q = Para(p.heading, piece, p.page_label, p.page_index, p.anchor)
            current = sum(estimate_tokens(b.text) for b in buf)
            if buf and (q.heading != buf[-1].heading or current + estimate_tokens(piece) > TARGET_TOKENS):
                flush()
            buf.append(q)
    flush()
    return chunks
