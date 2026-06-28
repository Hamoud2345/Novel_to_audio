"""Split chapter prose into voiced segments (narration vs. dialogue).

A *segment* is the unit handed to the TTS engine. We:

1. Split the chapter into paragraphs (blank-line separated).
2. Within each paragraph, separate quoted dialogue from surrounding narration.
3. Sentence-split long runs so the model gets digestible chunks.

Speaker attribution happens in a later pass (:mod:`.attribution`); here every
dialogue segment starts with ``speaker=None``.
"""

from __future__ import annotations

import re

from .model import Segment

# Matches a curly-quoted span OR a straight-quoted span; the quote marks
# themselves are excluded from the captured dialogue text.
_QUOTE_RE = re.compile(r"“([^”]*)”|\"([^\"]*)\"")

# Sentence boundary: end punctuation followed by space and an opening of a new
# sentence (capital letter, digit, or an opening quote).
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+(?=[“\"A-Z0-9])")

_ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc",
    "inc", "ltd", "co", "no", "vol", "fig", "gen", "capt", "lt", "col",
    "sgt", "rev", "hon", "messrs", "mt",
}

# Roughly the longest chunk we want to feed the model at once (characters).
_MAX_CHUNK_CHARS = 320


def split_sentences(text: str) -> list[str]:
    """Split ``text`` into sentences, keeping common abbreviations intact."""
    text = text.strip()
    if not text:
        return []
    raw = _SENTENCE_SPLIT_RE.split(text)

    sentences: list[str] = []
    for piece in raw:
        if sentences:
            last_word = re.sub(r"[^\w.]", "", sentences[-1].split()[-1]).rstrip(".")
            if last_word.lower() in _ABBREVIATIONS:
                sentences[-1] = f"{sentences[-1]} {piece}"
                continue
        sentences.append(piece)
    return [s.strip() for s in sentences if s.strip()]


def _chunk_long(text: str) -> list[str]:
    """Break an over-long run into sentence-aligned chunks under the size cap."""
    sentences = split_sentences(text)
    chunks: list[str] = []
    current = ""
    for s in sentences:
        if current and len(current) + len(s) + 1 > _MAX_CHUNK_CHARS:
            chunks.append(current)
            current = s
        else:
            current = f"{current} {s}".strip()
    if current:
        chunks.append(current)
    return chunks or ([text] if text.strip() else [])


def _split_paragraphs(body: str) -> list[str]:
    paragraphs = re.split(r"\n\s*\n", body)
    out = []
    for p in paragraphs:
        # Collapse intra-paragraph line breaks into spaces.
        p = re.sub(r"\s*\n\s*", " ", p).strip()
        if p:
            out.append(p)
    return out


def _segment_paragraph(paragraph: str) -> list[Segment]:
    """Split one paragraph into alternating narration / dialogue segments."""
    segments: list[Segment] = []
    pos = 0
    for m in _QUOTE_RE.finditer(paragraph):
        narration = paragraph[pos : m.start()].strip()
        if narration:
            for chunk in _chunk_long(narration):
                segments.append(Segment(text=chunk, kind="narration"))
        dialogue = (m.group(1) or m.group(2) or "").strip()
        if dialogue:
            for chunk in _chunk_long(dialogue):
                segments.append(Segment(text=chunk, kind="dialogue"))
        pos = m.end()

    tail = paragraph[pos:].strip()
    if tail:
        for chunk in _chunk_long(tail):
            segments.append(Segment(text=chunk, kind="narration"))
    return segments


def segment_text(body: str) -> list[Segment]:
    """Convert a chapter body into a flat list of voiced segments."""
    segments: list[Segment] = []
    for paragraph in _split_paragraphs(body):
        para_segments = _segment_paragraph(paragraph)
        if para_segments:
            para_segments[-1].paragraph_end = True
            segments.extend(para_segments)
    return segments
