"""Extract raw text from a book file (.txt, .pdf, .epub) split into chapters."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Chapter:
    title: str
    text: str


# Matches lines like "Chapter 1", "CHAPTER XII", "Chapter One: The Beginning".
_CHAPTER_RE = re.compile(
    r"^\s*(chapter|prologue|epilogue|part)\b.{0,60}$",
    re.IGNORECASE | re.MULTILINE,
)


def extract(path: str | Path) -> list[Chapter]:
    """Return the book as a list of chapters based on its file extension."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return _split_plain_text(path.read_text(encoding="utf-8", errors="ignore"))
    if suffix == ".pdf":
        return _split_plain_text(_read_pdf(path))
    if suffix == ".epub":
        return _read_epub(path)
    raise ValueError(f"Unsupported file type: {suffix!r} (use .txt, .pdf or .epub)")


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages)


def _read_epub(path: Path) -> list[Chapter]:
    import ebooklib
    from bs4 import BeautifulSoup
    from ebooklib import epub

    book = epub.read_epub(str(path))
    chapters: list[Chapter] = []
    for i, item in enumerate(book.get_items_of_type(ebooklib.ITEM_DOCUMENT), start=1):
        soup = BeautifulSoup(item.get_content(), "html.parser")
        text = soup.get_text("\n").strip()
        if not text:
            continue
        # Prefer the first heading as the chapter title.
        heading = soup.find(["h1", "h2", "h3"])
        title = heading.get_text(" ").strip() if heading else f"Section {i}"
        chapters.append(Chapter(title=title or f"Section {i}", text=text))
    return chapters or [Chapter("Book", "")]


def _split_plain_text(text: str) -> list[Chapter]:
    """Split flat text into chapters on "Chapter N" style headings."""
    text = text.replace("\r\n", "\n").strip()
    if not text:
        return [Chapter("Book", "")]

    matches = list(_CHAPTER_RE.finditer(text))
    if not matches:
        return [Chapter("Book", text)]

    chapters: list[Chapter] = []
    # Anything before the first heading (front matter) becomes its own chapter.
    preamble = text[: matches[0].start()].strip()
    if preamble:
        chapters.append(Chapter("Front Matter", preamble))

    for idx, match in enumerate(matches):
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        block = text[start:end].strip()
        title = match.group(0).strip()
        chapters.append(Chapter(title=title, text=block))
    return chapters
