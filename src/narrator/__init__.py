"""narrator — turn a novel (PDF) into a multi-voice audiobook with local TTS.

The package is organised as a pipeline of small, independently testable stages:

    extract  -> clean -> structure (chapters/segments/attribution)
             -> voices (casting) -> tts -> audio (assemble) -> MP3s

See ``narrator.pipeline.narrate`` for the top-level entry point and
``narrator.cli`` for the command-line interface.
"""

from .config import Config

__all__ = ["Config", "__version__"]
__version__ = "0.1.0"
