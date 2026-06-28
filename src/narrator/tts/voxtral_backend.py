"""Voxtral TTS (Mistral) via an OpenAI-compatible /audio/speech endpoint.

Voxtral-4B-TTS is an open-weight (CC BY-NC 4.0) model that beats ElevenLabs
Flash v2.5 in human evals. It is served over an OpenAI-compatible speech API, so
the *same* client works against either:

* a local server  — `vllm serve mistralai/Voxtral-4B-TTS-2603 --omni`
  (needs vLLM >= 0.18 + vllm-omni and a GPU with >= 16GB VRAM), or
* the Mistral API — set ``voxtral_base_url`` to the Mistral endpoint and
  ``voxtral_api_key`` (or ``$MISTRAL_API_KEY``).

This backend uses only the standard library (urllib) so it adds no dependencies.
Voice names must match what the target server exposes; map the pipeline's
internal voice ids to them via ``config.voxtral_voices``.
"""

from __future__ import annotations

import io
import json
import os
import urllib.error
import urllib.request
import wave

import numpy as np

from .base import TTSBackend


class VoxtralBackend(TTSBackend):
    def __init__(self, config):
        self.config = config
        self.base_url = config.voxtral_base_url.rstrip("/")
        self.model = config.voxtral_model
        self.api_key = config.voxtral_api_key or os.environ.get("MISTRAL_API_KEY")
        self.speed = getattr(config, "speed", 1.0)
        self._voice_map = dict(config.voxtral_voices or {})
        # Until the first response tells us otherwise, assume 24 kHz (Voxtral's rate).
        self.sample_rate = getattr(config, "sample_rate", 24_000)

    def _resolve_voice(self, voice: str) -> str:
        return self._voice_map.get(voice, voice)

    def _request_body(self, text: str, voice: str) -> bytes:
        payload = {
            "model": self.model,
            "input": text,
            "voice": self._resolve_voice(voice),
            "response_format": "wav",   # request WAV so we can decode it with stdlib
            "speed": self.speed,
        }
        return json.dumps(payload).encode("utf-8")

    def _post(self, body: bytes) -> bytes:
        req = urllib.request.Request(
            f"{self.base_url}/audio/speech",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                **({"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}),
            },
        )
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:  # surface the server's message
            detail = exc.read().decode("utf-8", "replace")[:500]
            raise RuntimeError(
                f"Voxtral endpoint returned HTTP {exc.code}: {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(
                f"Could not reach Voxtral endpoint at {self.base_url}: {exc.reason}.\n"
                "Start a local server with `vllm serve mistralai/Voxtral-4B-TTS-2603 "
                "--omni`, or point voxtral_base_url at the Mistral API."
            ) from exc

    @staticmethod
    def _decode_wav(data: bytes) -> tuple[np.ndarray, int]:
        with wave.open(io.BytesIO(data), "rb") as w:
            sr = w.getframerate()
            width = w.getsampwidth()
            frames = w.readframes(w.getnframes())
        if width != 2:  # we requested 16-bit PCM WAV
            raise RuntimeError(f"Unexpected WAV sample width: {width} bytes")
        audio = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
        return audio, sr

    def synth(self, text: str, voice: str) -> np.ndarray:
        if not text.strip():
            return np.zeros(0, dtype=np.float32)
        raw = self._post(self._request_body(text, voice))
        audio, sr = self._decode_wav(raw)
        self.sample_rate = sr
        return audio
