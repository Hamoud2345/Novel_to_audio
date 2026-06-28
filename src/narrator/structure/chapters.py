"""Split a cleaned document into chapters by detecting heading lines.

Recognises common heading shapes seen in novels::

    CHAPTER 1            Chapter One            CHAPTER XIV
    Chapter 3: A Title   PROLOGUE               PART TWO
    EPILOGUE             Chapter Twelve

A heading must sit on its own (short) line. If nothing matches, the whole
document is returned as a single chapter so the pipeline still works.
"""

from __future__ import annotations

import re

from .model import Chapter

# Spelled-out numbers up to a sensible novel length.
_NUMBER_WORDS = (
    r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"thirty|forty|fifty"
)

_HEADING_RE = re.compile(
    r"""^\s*
    (?:
        (?P<kw>chapter|part|book)\s+
        (?P<num>\d+|[ivxlcdm]+|(?:%s)(?:[-\s](?:%s))?)
        (?P<rest>[:.—-]\s*.+)?
      |
        (?P<special>prologue|epilogue|introduction|foreword|afterword|preface)
    )
    \s*$"""
    % (_NUMBER_WORDS, _NUMBER_WORDS),
    re.IGNORECASE | re.VERBOSE,
)

_MAX_HEADING_LEN = 70


def _match_heading(line: str) -> str | None:
    """Return a normalised heading title if ``line`` is a heading, else None."""
    if len(line.strip()) > _MAX_HEADING_LEN:
        return None
    m = _HEADING_RE.match(line)
    if not m:
        return None
    if m.group("special"):
        return m.group("special").strip().title()
    kw = m.group("kw").title()
    num = m.group("num").strip()
    title = f"{kw} {num.title() if not num.isdigit() else num}"
    rest = m.group("rest")
    if rest:
        title = f"{title}: {rest.lstrip(':.—- ').strip()}"
    return title


def split_chapters(text: str, min_chapter_chars: int = 200) -> list[Chapter]:
    """Split ``text`` into chapters.

    ``min_chapter_chars`` guards against spurious headings: a detected chapter
    whose body is shorter than this is folded into the previous chapter (its
    heading kept inline) unless it is the only chapter.
    """
    lines = text.splitlines()
    # Find (line_index, title) for every heading line.
    heads: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        title = _match_heading(line)
        if title is not None:
            heads.append((i, title))

    if not heads:
        return [Chapter(index=1, title="Full Text", body=text.strip())]

    # Front matter before the first heading becomes its own pseudo-chapter only
    # if substantial; otherwise it is discarded (usually a title page remnant).
    chapters: list[Chapter] = []
    front = "\n".join(lines[: heads[0][0]]).strip()
    if len(front) >= min_chapter_chars:
        chapters.append(Chapter(index=0, title="Front Matter", body=front))

    for h, (start, title) in enumerate(heads):
        end = heads[h + 1][0] if h + 1 < len(heads) else len(lines)
        body = "\n".join(lines[start + 1 : end]).strip()
        chapters.append(Chapter(index=0, title=title, body=body))

    # Fold spurious short chapters into the previous one.
    merged: list[Chapter] = []
    for ch in chapters:
        if (
            merged
            and len(ch.body) < min_chapter_chars
            and ch.title not in ("Front Matter",)
        ):
            prev = merged[-1]
            prev.body = f"{prev.body}\n\n{ch.title}\n\n{ch.body}".strip()
        else:
            merged.append(ch)

    for i, ch in enumerate(merged, start=1):
        ch.index = i
    return merged
