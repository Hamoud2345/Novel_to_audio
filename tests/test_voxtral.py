"""Voxtral backend: verify request construction + WAV decoding without a server."""
import io
import json
import wave
from contextlib import contextmanager

import numpy as np

from narrator.config import Config
from narrator.tts import get_backend
from narrator.tts import voxtral_backend


def _make_wav(samples: np.ndarray, sr: int = 24_000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((samples * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def test_voxtral_request_and_decode(monkeypatch):
    captured = {}
    tone = 0.2 * np.sin(np.linspace(0, 50, 6000)).astype(np.float32)

    @contextmanager
    def fake_urlopen(req, *a, **k):
        captured["url"] = req.full_url
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        captured["body"] = json.loads(req.data.decode())

        class _Resp:
            def read(self_inner):
                return _make_wav(tone, sr=24_000)

        yield _Resp()

    monkeypatch.setattr(voxtral_backend.urllib.request, "urlopen", fake_urlopen)

    config = Config(
        backend="voxtral",
        voxtral_base_url="http://localhost:8000/v1",
        voxtral_api_key="test-key",
        voxtral_voices={"m1": "alloy"},
    )
    backend = get_backend("voxtral", config)
    audio = backend.synth("Hello there.", "m1")

    # request shape
    assert captured["url"] == "http://localhost:8000/v1/audio/speech"
    assert captured["headers"]["authorization"] == "Bearer test-key"
    assert captured["body"]["model"] == "mistralai/Voxtral-4B-TTS-2603"
    assert captured["body"]["input"] == "Hello there."
    assert captured["body"]["voice"] == "alloy"           # internal id mapped
    assert captured["body"]["response_format"] == "wav"

    # decoded audio
    assert audio.dtype == np.float32 and audio.size == tone.size
    assert backend.sample_rate == 24_000
    assert np.max(np.abs(audio)) > 0.1


def test_voxtral_api_key_from_env(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "env-key")
    backend = get_backend("voxtral", Config(backend="voxtral"))
    assert backend.api_key == "env-key"


def test_voxtral_empty_text_skips_request(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("should not POST for empty text")

    monkeypatch.setattr(voxtral_backend.urllib.request, "urlopen", boom)
    backend = get_backend("voxtral", Config(backend="voxtral"))
    assert backend.synth("  ", "narrator").size == 0
