"""A dependency-free backend that produces correctly-timed silence.

Invaluable for development and CI: it exercises the entire pipeline — chaptering,
attribution, casting, assembly, MP3 encoding, manifest — and yields audio whose
duration matches what real narration would take, without a model or a GPU.

Set ``tone=True`` to emit a faint per-voice sine tone instead of pure silence,
which lets you *hear* that multi-voice routing is working before installing a
real backend.
"""

from __future__ import annotations

import numpy as np

from .base import TTSBackend

# Estimated speaking rate (words per minute) for duration modelling.
_DEFAULT_WPM = 155


class SilentBackend(TTSBackend):
    def __init__(self, sample_rate: int = 24_000, wpm: int = _DEFAULT_WPM, tone: bool = False):
        self.sample_rate = sample_rate
        self.wpm = max(60, wpm)
        self.tone = tone
        self._voice_freqs: dict[str, float] = {}

    def _duration(self, text: str) -> float:
        words = max(1, len(text.split()))
        return max(0.25, words / (self.wpm / 60.0))

    def _freq_for(self, voice: str) -> float:
        # Deterministic, distinct-ish pitch per voice id.
        if voice not in self._voice_freqs:
            base = 110.0 + (abs(hash(voice)) % 24) * 12.0
            self._voice_freqs[voice] = base
        return self._voice_freqs[voice]

    def synth(self, text: str, voice: str) -> np.ndarray:
        n = int(round(self._duration(text) * self.sample_rate))
        if not self.tone:
            return np.zeros(n, dtype=np.float32)
        t = np.arange(n, dtype=np.float32) / self.sample_rate
        wave = 0.05 * np.sin(2 * np.pi * self._freq_for(voice) * t)
        return wave.astype(np.float32)
