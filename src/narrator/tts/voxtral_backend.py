"""Voxtral TTS (Mistral) over the OpenAI-compatible /audio/speech endpoint.

Works against either:

* the **Mistral hosted API** (default) — ``voxtral-mini-tts-2603`` at
  ``https://api.mistral.ai/v1`` with ``$MISTRAL_API_KEY``, or
* a **local server** — ``vllm serve mistralai/Voxtral-4B-TTS-2603 --omni``
  (or the CPU ``voxtral-server``); set ``voxtral_base_url`` accordingly.

Voices: rather than hardcode names (which vary per account), the backend can
**discover** them via ``GET /audio/voices`` and assign concrete voices to the
pipeline's internal ids by gender — ``m*`` → male, ``f*`` → female,
``narrator``/``n*`` → a neutral voice. Explicit ``config.voxtral_voices``
overrides always win. Each voice is tried by its UUID ``id`` first, then ``slug``.

Uses only the standard library (urllib), so it adds no dependencies.
"""

from __future__ import annotations

import io
import json
import os
import re
import urllib.error
import urllib.request
import wave

import numpy as np

from .base import TTSBackend

# Minimal confirmed-by-API fallback used only when discovery is unavailable
# (e.g. a local server without a /audio/voices endpoint). Real accounts expose
# ~30 voices; discovery is preferred.
_FALLBACK_VOICES = {
    "narrator": "en_paul_neutral",
    "m1": "en_paul_neutral",
    "m2": "gb_oliver_neutral",
    "m3": "en_paul_confident",
    "m4": "en_paul_cheerful",
    "f1": "gb_jane_sarcasm",
    "f2": "gb_jane_sarcasm",
    "f3": "gb_jane_sarcasm",
    "f4": "gb_jane_sarcasm",
    "n1": "en_paul_neutral",
    "n2": "gb_jane_sarcasm",
}


class VoxtralBackend(TTSBackend):
    def __init__(self, config):
        self.config = config
        self.base_url = config.voxtral_base_url.rstrip("/")
        self.model = config.voxtral_model
        self.api_key = config.voxtral_api_key or os.environ.get("MISTRAL_API_KEY")
        self.speed = getattr(config, "speed", 1.0)
        self.sample_rate = getattr(config, "sample_rate", 24_000)

        self._overrides = dict(config.voxtral_voices or {})
        self._catalog: list[dict] | None = None      # lazily fetched voice list
        self._resolved: dict[str, dict | str] = {}    # internal id -> voice spec

    # ------------------------------------------------------------------ #
    # Voice discovery + resolution
    # ------------------------------------------------------------------ #
    def _get_json(self, path: str) -> dict:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {},
        )
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode())

    def voices(self) -> list[dict]:
        """Fetch and cache the account's voice catalog (paginated)."""
        if self._catalog is not None:
            return self._catalog
        catalog: list[dict] = []
        try:
            first = self._get_json("/audio/voices")
            catalog.extend(first.get("items", []))
            for page in range(2, int(first.get("total_pages", 1)) + 1):
                catalog.extend(self._get_json(f"/audio/voices?page={page}").get("items", []))
        except (urllib.error.URLError, ValueError, KeyError):
            catalog = []   # discovery unavailable (e.g. local server) -> fall back
        self._catalog = catalog
        return catalog

    @staticmethod
    def _index_of(internal_id: str) -> int:
        m = re.search(r"(\d+)$", internal_id)
        return int(m.group(1)) - 1 if m else 0

    def _auto_pick(self, internal_id: str) -> dict | str:
        catalog = self.voices()
        if not catalog:
            return _FALLBACK_VOICES.get(internal_id, _FALLBACK_VOICES["narrator"])

        if internal_id.startswith("f"):
            want = "female"
        elif internal_id.startswith("m"):
            want = "male"
        else:                                  # narrator / n*  -> prefer neutral
            want = None

        pool = [v for v in catalog if want is None or v.get("gender") == want]
        if not pool:
            pool = catalog
        # Prefer "neutral"-tagged voices, then keep a stable order.
        pool = sorted(pool, key=lambda v: (0 if "neutral" in (v.get("slug", "").lower()) else 1,
                                           v.get("slug", "")))
        return pool[self._index_of(internal_id) % len(pool)]

    def _resolve_voice(self, internal_id: str) -> dict | str:
        if internal_id in self._overrides:
            return self._overrides[internal_id]
        if internal_id not in self._resolved:
            self._resolved[internal_id] = self._auto_pick(internal_id)
        return self._resolved[internal_id]

    @staticmethod
    def _identifiers(spec: dict | str) -> list[str]:
        """Ordered identifiers to try for a voice: UUID id, then slug/name."""
        if isinstance(spec, str):
            return [spec]
        ids = [spec.get("id"), spec.get("slug"), spec.get("name")]
        return [i for i in ids if i]

    # ------------------------------------------------------------------ #
    # Synthesis
    # ------------------------------------------------------------------ #
    def _request_body(self, text: str, ident: str) -> bytes:
        return json.dumps({
            "model": self.model,
            "input": text,
            "voice": ident,
            "response_format": "wav",   # WAV so we can decode with the stdlib
            "speed": self.speed,
        }).encode("utf-8")

    def _post(self, body: bytes) -> bytes:
        req = urllib.request.Request(
            f"{self.base_url}/audio/speech", data=body, method="POST",
            headers={
                "Content-Type": "application/json",
                **({"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}),
            },
        )
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.read()
        except urllib.error.URLError as exc:
            if isinstance(exc, urllib.error.HTTPError):
                raise   # handled by caller (may retry with a different identifier)
            raise RuntimeError(
                f"Could not reach Voxtral endpoint at {self.base_url}: {exc.reason}.\n"
                "Set voxtral_base_url to the Mistral API (and MISTRAL_API_KEY), or "
                "start a local server with `vllm serve mistralai/Voxtral-4B-TTS-2603 --omni`."
            ) from exc

    @staticmethod
    def _decode_audio(raw: bytes) -> tuple[np.ndarray, int]:
        # Response may be raw WAV bytes or JSON carrying base64 audio.
        if raw[:1] == b"{":
            payload = json.loads(raw.decode())
            b64 = payload.get("audio_data") or payload.get("audio")
            import base64
            raw = base64.b64decode(b64)
        with wave.open(io.BytesIO(raw), "rb") as w:
            sr, width = w.getframerate(), w.getsampwidth()
            frames = w.readframes(w.getnframes())
        if width != 2:
            raise RuntimeError(f"Unexpected WAV sample width: {width} bytes")
        return np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0, sr

    def synth(self, text: str, voice: str) -> np.ndarray:
        if not text.strip():
            return np.zeros(0, dtype=np.float32)

        spec = self._resolve_voice(voice)
        last_error: Exception | None = None
        for ident in self._identifiers(spec):
            try:
                raw = self._post(self._request_body(text, ident))
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")
                last_error = RuntimeError(f"HTTP {exc.code}: {detail[:300]}")
                if exc.code in (400, 404) and "voice" in detail.lower():
                    continue   # bad identifier — try the next (id -> slug)
                raise last_error from exc
            audio, sr = self._decode_audio(raw)
            self.sample_rate = sr
            return audio
        raise last_error or RuntimeError(f"No usable identifier for voice {voice!r}")
