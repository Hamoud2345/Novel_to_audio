"""Offline TTS via the espeak-ng system binary.

Lower fidelity than Kokoro (it's a formant synthesizer, so it sounds robotic),
but it needs **no model download** and runs anywhere espeak-ng is installed —
which makes it a great way to *hear* multi-voice routing immediately. espeak-ng
ships male/female voice "variants" (``+m1``…``+m7``, ``+f1``…``+f5``) that we map
to the pipeline's internal voice ids.

Install the binary with e.g. ``apt install espeak-ng``.
"""

from __future__ import annotations

import io
import shutil
import subprocess
import wave

import numpy as np

from .base import TTSBackend

# internal id -> espeak-ng voice (base language + gender variant)
DEFAULT_ESPEAK_VOICES: dict[str, str] = {
    "narrator": "en-us",
    "m1": "en-us+m1",
    "m2": "en-us+m2",
    "m3": "en-us+m3",
    "m4": "en-us+m4",
    "f1": "en-us+f1",
    "f2": "en-us+f2",
    "f3": "en-us+f3",
    "f4": "en-us+f4",
    "n1": "en-us+m5",
    "n2": "en-us+f5",
}

# espeak-ng emits 22.05 kHz mono WAV on --stdout.
_ESPEAK_SAMPLE_RATE = 22_050


class EspeakBackend(TTSBackend):
    sample_rate = _ESPEAK_SAMPLE_RATE

    def __init__(self, config, words_per_minute: int = 155):
        self.config = config
        self.sample_rate = _ESPEAK_SAMPLE_RATE
        self.wpm = int(words_per_minute * getattr(config, "speed", 1.0))
        self._voice_map = dict(DEFAULT_ESPEAK_VOICES)

        self._bin = shutil.which("espeak-ng") or shutil.which("espeak")
        if not self._bin:
            raise ImportError(
                "espeak-ng is not installed. Install the system package, e.g.\n"
                "    apt install espeak-ng    (Debian/Ubuntu)\n"
                "    brew install espeak-ng   (macOS)"
            )

    def _resolve_voice(self, voice: str) -> str:
        return self._voice_map.get(voice, voice)

    def synth(self, text: str, voice: str) -> np.ndarray:
        if not text.strip():
            return np.zeros(0, dtype=np.float32)
        cmd = [self._bin, "-v", self._resolve_voice(voice), "-s", str(self.wpm), "--stdout"]
        proc = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True)
        if proc.returncode != 0 or not proc.stdout:
            return np.zeros(0, dtype=np.float32)

        with wave.open(io.BytesIO(proc.stdout), "rb") as w:
            self.sample_rate = w.getframerate()
            frames = w.readframes(w.getnframes())
        audio = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
        return audio
