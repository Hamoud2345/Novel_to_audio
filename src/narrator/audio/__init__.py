"""Audio assembly: stitch synthesized segments into chapter MP3s."""

from .assemble import render_chapter, encode_mp3

__all__ = ["render_chapter", "encode_mp3"]
