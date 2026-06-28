#!/usr/bin/env python3
"""Hear Mistral's Voxtral TTS — discovers your account's real voices, then speaks.

Setup (on a machine with internet access to api.mistral.ai):
    pip install mistralai
    export MISTRAL_API_KEY=...        # get one at https://console.mistral.ai/
    python mistral_tts_demo.py

Lists all voices via GET /v1/audio/voices (paginated), picks distinct male/female
voices by gender, and writes voxtral_<speaker>.mp3 for a few lines from our sample
novel. For each voice it tries the UUID `id` first, then the `slug`.
"""
from __future__ import annotations

import base64
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

API_KEY = os.environ.get("MISTRAL_API_KEY")
if not API_KEY:
    sys.exit("Set MISTRAL_API_KEY first (get one at https://console.mistral.ai/).")

BASE_URL = os.environ.get("MISTRAL_BASE_URL", "https://api.mistral.ai/v1")
MODEL = "voxtral-mini-tts-2603"


def _get(path: str) -> dict:
    req = urllib.request.Request(
        f"{BASE_URL}{path}", headers={"Authorization": f"Bearer {API_KEY}"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())


def list_voices() -> list[dict]:
    """Return all voices as dicts with at least id/slug/gender/name."""
    voices: list[dict] = []
    try:
        first = _get("/audio/voices")
    except urllib.error.HTTPError as exc:
        print(f"  could not list voices: HTTP {exc.code} {exc.read().decode()[:200]}")
        return []
    voices.extend(first.get("items", []))
    for page in range(2, int(first.get("total_pages", 1)) + 1):
        try:
            voices.extend(_get(f"/audio/voices?page={page}").get("items", []))
        except urllib.error.HTTPError:
            break
    return voices


def choose(voices: list[dict]):
    """Pick narrator + two character voices (distinct, gender-matched where possible)."""
    males = [v for v in voices if v.get("gender") == "male"]
    females = [v for v in voices if v.get("gender") == "female"]

    def prefer_neutral(vs):
        return sorted(vs, key=lambda v: 0 if "neutral" in (v.get("slug", "")).lower() else 1)

    males, females = prefer_neutral(males), prefer_neutral(females)
    narrator = males[0] if males else (voices[0] if voices else None)
    reynolds = next((m for m in males if m is not narrator), narrator)
    mary = females[0] if females else reynolds
    return narrator, reynolds, mary


def synthesize(client, text: str, voice: dict) -> bytes:
    last = None
    for key in ("id", "slug"):                 # try canonical id, then slug
        ident = voice.get(key)
        if not ident:
            continue
        try:
            try:
                resp = client.audio.speech.complete(
                    model=MODEL, input=text, voice=ident, response_format="mp3")
            except TypeError:
                resp = client.audio.speech.complete(
                    model=MODEL, input=text, voice_id=ident, response_format="mp3")
        except Exception as exc:  # noqa: BLE001
            last = exc
            continue
        data = getattr(resp, "audio_data", None) or getattr(resp, "audio", None)
        if isinstance(data, str):
            return base64.b64decode(data)
        if isinstance(data, (bytes, bytearray)):
            return bytes(data)
        if hasattr(resp, "read"):
            return resp.read()
        raise RuntimeError(f"Unexpected response type: {type(resp)}")
    raise last or RuntimeError("no identifier worked")


def main() -> int:
    try:
        from mistralai import Mistral
    except ImportError:
        from mistralai.client import Mistral  # type: ignore
    client = Mistral(api_key=API_KEY)

    print("Discovering available voices …")
    voices = list_voices()
    print(f"  {len(voices)} voices found.")
    narrator, reynolds, mary = choose(voices)
    if not narrator:
        sys.exit("No voices available on this account.")
    label = lambda v: f"{v.get('name')} [{v.get('slug')}]"
    print(f"  narrator -> {label(narrator)}")
    print(f"  Reynolds -> {label(reynolds)}")
    print(f"  Mary     -> {label(mary)}\n")

    lines = [
        ("narrator", narrator, "The harbour was quiet that morning, grey and still."),
        ("Reynolds", reynolds, "We sail at noon. The storm will pass; it always does."),
        ("Mary",     mary,     "But are you not afraid of the sea?"),
    ]
    print(f"Synthesizing with {MODEL} …")
    ok = 0
    for speaker, voice, text in lines:
        path = f"voxtral_{speaker}.mp3"
        try:
            audio = synthesize(client, text, voice)
        except Exception as exc:  # noqa: BLE001
            print(f"  [{speaker}] FAILED: {exc}")
            continue
        pathlib.Path(path).write_bytes(audio)
        print(f"  [{speaker}] wrote {path}  ({len(audio):,} bytes, {voice.get('slug')})")
        ok += 1
    print(f"\nDone — {ok}/{len(lines)} files. Play voxtral_*.mp3")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
