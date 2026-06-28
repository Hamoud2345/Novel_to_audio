"""Turn cleaned prose into structured, voiced segments.

    text -> split_chapters -> segment_text -> attribute_speakers

The data model (``Chapter`` and ``Segment``) is shared by the casting, TTS and
assembly stages downstream.
"""

from .model import Chapter, Segment
from .chapters import split_chapters
from .segment import segment_text
from .attribution import attribute_speakers, NARRATOR

__all__ = [
    "Chapter",
    "Segment",
    "split_chapters",
    "segment_text",
    "attribute_speakers",
    "NARRATOR",
]
