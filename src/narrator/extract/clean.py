"""Clean raw PDF text into readable prose.

PDF text extraction introduces three recurring problems that ruin TTS output:

1. Words split across line breaks with a hyphen ("informa-\ntion").
2. Running headers / footers repeated on most pages (book or chapter title).
3. Bare page numbers (arabic or roman) on their own line.

This module removes those without an external dependency, operating on the
per-page text produced by :func:`narrator.extract.pdf.extract_pages`.
"""

from __future__ import annotations

import re
from collections import Counter

_ROMAN_RE = re.compile(r"^[ivxlcdm]+$", re.IGNORECASE)
# A lowercase word, a hyphen, a line break, then a lowercase continuation.
_HYPHEN_BREAK_RE = re.compile(r"([A-Za-z]+)-\n([a-z]+)")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_TRAILING_SPACE_RE = re.compile(r"[ \t]+\n")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")


def dehyphenate(text: str) -> str:
    """Join words that were split across a line break with a hyphen.

    "informa-\\ninformation" handling: only merges when both sides look like
    word fragments, leaving genuine hyphenated line-end compounds mostly intact.
    """
    return _HYPHEN_BREAK_RE.sub(r"\1\2\n", text)


def _is_page_number(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if s.isdigit():
        return True
    # Things like "- 12 -" or "Page 12"
    core = re.sub(r"(?i)^page\s+", "", s).strip(" -—–")
    if core.isdigit():
        return True
    if _ROMAN_RE.match(s) and len(s) <= 6:
        return True
    return False


def _normalize_for_header_match(line: str) -> str:
    """Collapse digits so "Page 12"/"Page 13" count as the same recurring line."""
    return re.sub(r"\d+", "#", line.strip()).casefold()


def _find_running_lines(pages: list[str], threshold: float = 0.4) -> set[str]:
    """Identify header/footer lines that recur across many pages.

    Looks at the top two and bottom two non-empty lines of each page and
    returns the set of normalised lines that appear on at least ``threshold``
    of the pages (requiring at least 3 pages to avoid false positives on short
    documents).
    """
    if len(pages) < 3:
        return set()

    counts: Counter[str] = Counter()
    for page in pages:
        lines = [ln.strip() for ln in page.splitlines() if ln.strip()]
        if not lines:
            continue
        edges = lines[:2] + lines[-2:]
        for ln in set(edges):
            if _is_page_number(ln):
                continue
            # Running headers/footers are short and don't read like prose
            # (no terminal sentence punctuation) — this avoids mistaking a
            # recurring body line for a header.
            if len(ln) > 50 or ln[-1:] in ".!?,:;":
                continue
            counts[_normalize_for_header_match(ln)] += 1

    cutoff = max(3, int(len(pages) * threshold))
    return {ln for ln, c in counts.items() if c >= cutoff}


def _strip_lines(page: str, running: set[str]) -> str:
    kept = []
    for line in page.splitlines():
        if _is_page_number(line):
            continue
        if running and _normalize_for_header_match(line) in running:
            continue
        kept.append(line)
    return "\n".join(kept)


def normalize_whitespace(text: str) -> str:
    text = _TRAILING_SPACE_RE.sub("\n", text)
    text = _MULTI_SPACE_RE.sub(" ", text)
    text = _MULTI_NEWLINE_RE.sub("\n\n", text)
    return text.strip()


def clean_pages(pages: list[str], strip_headers: bool = True) -> str:
    """Turn a list of raw page strings into a single cleaned document.

    Order matters: de-hyphenate per page first (line breaks still present),
    then strip running headers/footers and page numbers, then join pages and
    normalise whitespace.
    """
    running = _find_running_lines(pages) if strip_headers else set()

    cleaned_pages = []
    for page in pages:
        page = dehyphenate(page)
        page = _strip_lines(page, running)
        cleaned_pages.append(page.strip())

    # A blank line between pages preserves paragraph boundaries for later stages.
    document = "\n\n".join(p for p in cleaned_pages if p)
    return normalize_whitespace(document)
