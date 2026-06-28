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
        voxtral_model="mistralai/Voxtral-4B-TTS-2603",
        voxtral_voices={"m1": "alloy"},
    )
    backend = get_backend("voxtral", config)
    audio = backend.synth("Hello there.", "m1")

    # request shape
    assert captured["url"] == "http://localhost:8000/v1/audio/speech"
    assert captured["headers"]["authorization"] == "Bearer test-key"
    assert captured["body"]["model"] == "mistralai/Voxtral-4B-TTS-2603"
    assert captured["body"]["input"] == "Hello there."
    assert captured["body"]["voice"] == "alloy"           # override used directly
    assert captured["body"]["response_format"] == "wav"

    # decoded audio
    assert audio.dtype == np.float32 and audio.size == tone.size
    assert backend.sample_rate == 24_000
    assert np.max(np.abs(audio)) > 0.1


def test_voxtral_api_key_from_env(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "env-key")
    backend = get_backend("voxtral", Config(backend="voxtral"))
    assert backend.api_key == "env-key"


def test_voxtral_defaults_target_mistral_api():
    backend = get_backend("voxtral", Config(backend="voxtral"))
    assert backend.base_url == "https://api.mistral.ai/v1"
    assert backend.model == "voxtral-mini-tts-2603"


CATALOG = [
    {"name": "Paul - Neutral", "slug": "en_paul_neutral", "gender": "male", "id": "m-uuid-1"},
    {"name": "Oliver",         "slug": "gb_oliver_neutral", "gender": "male", "id": "m-uuid-2"},
    {"name": "Jane - Neutral", "slug": "gb_jane_neutral", "gender": "female", "id": "f-uuid-1"},
    {"name": "Eva",            "slug": "eu_eva_calm",     "gender": "female", "id": "f-uuid-2"},
]


def test_voxtral_auto_assigns_voices_by_gender():
    backend = get_backend("voxtral", Config(backend="voxtral", voxtral_api_key="k"))
    backend._catalog = CATALOG   # inject catalog, skip network discovery

    m1 = backend._resolve_voice("m1")
    m2 = backend._resolve_voice("m2")
    f1 = backend._resolve_voice("f1")
    assert m1["gender"] == "male" and f1["gender"] == "female"
    assert m1["id"] != m2["id"]                       # distinct characters
    # identifiers are tried id-first, then slug
    assert backend._identifiers(f1) == [f1["id"], f1["slug"], f1["name"]]


def test_voxtral_falls_back_from_id_to_slug(monkeypatch):
    backend = get_backend("voxtral", Config(backend="voxtral", voxtral_api_key="k"))
    backend._catalog = CATALOG
    tone = (0.2 * np.sin(np.linspace(0, 30, 4000))).astype(np.float32)
    calls = []

    @contextmanager
    def fake_urlopen(req, *a, **k):
        body = json.loads(req.data.decode())
        calls.append(body["voice"])
        if body["voice"].endswith("uuid-1"):         # reject the UUID id
            raise voxtral_backend.urllib.error.HTTPError(
                req.full_url, 404, "Not Found", {},
                io.BytesIO(b'{"message":"Voice not found","type":"invalid_voice"}'))

        class _Resp:
            def read(self_inner):
                return _make_wav(tone)

        yield _Resp()

    monkeypatch.setattr(voxtral_backend.urllib.request, "urlopen", fake_urlopen)
    audio = backend.synth("Hi", "m1")                # m1 -> Paul (id m-uuid-1)
    assert calls == ["m-uuid-1", "en_paul_neutral"]  # id failed, slug succeeded
    assert audio.size == tone.size


def test_voxtral_empty_text_skips_request(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("should not POST for empty text")

    monkeypatch.setattr(voxtral_backend.urllib.request, "urlopen", boom)
    backend = get_backend("voxtral", Config(backend="voxtral"))
    assert backend.synth("  ", "narrator").size == 0
