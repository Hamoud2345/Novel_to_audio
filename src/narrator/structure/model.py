"""Core data model shared across the structure / voice / audio stages."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Segment:
    """A contiguous run of text to be spoken by a single voice.

    ``kind`` is either ``"narration"`` or ``"dialogue"``. For dialogue,
    ``speaker`` holds the attributed character name (or ``None`` when unknown).
    ``paragraph_end`` marks the last segment of a paragraph so the assembler can
    insert a longer pause.
    """

    text: str
    kind: str = "narration"
    speaker: str | None = None
    speaker_gender: str | None = None   # "male" | "female" | "unknown" (inferred)
    paragraph_end: bool = False

    @property
    def is_dialogue(self) -> bool:
        return self.kind == "dialogue"


@dataclass
class Chapter:
    """A chapter: a title plus its prose, later filled with voiced segments."""

    index: int
    title: str
    body: str
    segments: list[Segment] = field(default_factory=list)

    def slug(self) -> str:
        """A filesystem-friendly identifier, e.g. ``01_Chapter_One``."""
        import re

        base = re.sub(r"[^\w\s-]", "", self.title).strip()
        base = re.sub(r"\s+", "_", base) or "chapter"
        return f"{self.index:02d}_{base}"[:80]
