"""Text-to-speech backends behind a single interface.

``silent`` has no heavy dependencies and lets the whole pipeline run anywhere
(CI, this machine) producing correctly-structured, correctly-timed audio.
``kokoro`` is the real local neural backend (optional extra).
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
    if name == "kokoro":
        from .kokoro_backend import KokoroBackend

        return KokoroBackend(config)
    if name == "voxtral":
        from .voxtral_backend import VoxtralBackend

        return VoxtralBackend(config)
    raise ValueError(
        f"Unknown TTS backend: {name!r} "
        "(choose 'silent', 'espeak', 'kokoro' or 'voxtral')"
    )


__all__ = ["TTSBackend", "get_backend"]
