"""Text-to-speech backends behind a single interface.

``voxtral`` is the real TTS model (Mistral's Voxtral, via the hosted API or a
local server). ``silent`` (timed silence) and ``espeak`` (offline formant
synth) are dependency-light utilities for testing and offline previews.
"""

from __future__ import annotations

from .base import TTSBackend


def get_backend(name: str, config) -> TTSBackend:
    name = (name or "silent").lower()
    if name == "silent":
        from .silent import SilentBackend

        return SilentBackend(sample_rate=config.sample_rate)
    if name == "espeak":
        from .espeak_backend import EspeakBackend

        return EspeakBackend(config)
    if name == "voxtral":
        from .voxtral_backend import VoxtralBackend

        return VoxtralBackend(config)
    raise ValueError(
        f"Unknown TTS backend: {name!r} "
        "(choose 'silent', 'espeak' or 'voxtral')"
    )


__all__ = ["TTSBackend", "get_backend"]
