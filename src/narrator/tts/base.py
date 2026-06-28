"""Abstract TTS backend interface.

A backend turns ``(text, internal_voice_id)`` into a mono float32 waveform in
[-1, 1] at ``self.sample_rate``. It owns the mapping from the pipeline's
internal voice ids ("narrator", "m1", "f2", …) to its own concrete voices.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class TTSBackend(ABC):
    sample_rate: int

    @abstractmethod
    def synth(self, text: str, voice: str) -> np.ndarray:
        """Synthesize ``text`` with ``voice`` -> float32 mono waveform."""

    def silence(self, seconds: float) -> np.ndarray:
        n = max(0, int(round(seconds * self.sample_rate)))
        return np.zeros(n, dtype=np.float32)
