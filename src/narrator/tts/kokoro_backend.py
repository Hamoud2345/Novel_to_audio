"""Local neural TTS via Kokoro (https://github.com/hexgrad/kokoro).

Kokoro is a small (~82M) Apache-2.0 model that runs on CPU and ships a range of
American/British male and female voices — a good fit for multi-voice narration.

Install with::

    pip install "narrator[kokoro]"
    # and, recommended, the espeak-ng system package for out-of-vocabulary words

This backend maps the pipeline's internal voice ids to concrete Kokoro voices
via :data:`DEFAULT_KOKORO_VOICES`. Override per-book through
``config.voice_overrides`` (which may reference Kokoro voice names directly).
"""

from __future__ import annotations

import numpy as np

from .base import TTSBackend

# internal id -> Kokoro voice name
DEFAULT_KOKORO_VOICES: dict[str, str] = {
    "narrator": "af_heart",
    "m1": "am_michael",
    "m2": "am_adam",
    "m3": "bm_george",
    "m4": "bm_lewis",
    "f1": "af_bella",
    "f2": "af_sarah",
    "f3": "bf_emma",
    "f4": "bf_isabella",
    "n1": "af_nicole",
    "n2": "am_fenrir",
}


class KokoroBackend(TTSBackend):
    sample_rate = 24_000

    def __init__(self, config, lang_code: str = "a"):
        self.config = config
        self.sample_rate = getattr(config, "sample_rate", 24_000)
        self.speed = getattr(config, "speed", 1.0)
        self._voice_map = dict(DEFAULT_KOKORO_VOICES)

        try:
            from kokoro import KPipeline
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise ImportError(
                "The kokoro backend requires the optional extra. Install with:\n"
                "    pip install 'narrator[kokoro]'\n"
                "and the espeak-ng system package for best results."
            ) from exc

        self._pipeline = KPipeline(lang_code=lang_code)

    def _resolve_voice(self, voice: str) -> str:
        # Already a Kokoro voice name (e.g. from a user override)? Use as-is.
        if voice in self._voice_map:
            return self._voice_map[voice]
        return voice

    def synth(self, text: str, voice: str) -> np.ndarray:
        if not text.strip():
            return np.zeros(0, dtype=np.float32)
        kokoro_voice = self._resolve_voice(voice)
        chunks: list[np.ndarray] = []
        for _, _, audio in self._pipeline(text, voice=kokoro_voice, speed=self.speed):
            arr = audio if isinstance(audio, np.ndarray) else audio.detach().cpu().numpy()
            chunks.append(arr.astype(np.float32).reshape(-1))
        if not chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(chunks)
