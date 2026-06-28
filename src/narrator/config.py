"""Configuration for the narration pipeline.

Everything tunable lives here so a single ``Config`` object can be threaded
through the pipeline and serialised to/from YAML.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

import yaml

# Kokoro (and the silent backend, to match) produce 24 kHz audio.
DEFAULT_SAMPLE_RATE = 24_000


@dataclass
class PauseConfig:
    """Silence inserted between units of text, in seconds.

    Natural-sounding narration relies as much on the gaps as on the speech.
    """

    sentence: float = 0.35
    paragraph: float = 0.8
    dialogue: float = 0.45      # around a turn of dialogue
    chapter_lead_in: float = 1.0
    chapter_tail: float = 1.5


@dataclass
class Config:
    # --- I/O ---
    input_pdf: Path | None = None
    out_dir: Path = Path("audiobook")

    # --- TTS ---
    backend: str = "silent"           # "silent" | "espeak" | "kokoro" | "voxtral"
    sample_rate: int = DEFAULT_SAMPLE_RATE
    speed: float = 1.0                # playback rate multiplier for the model

    # --- Voxtral (Mistral TTS) backend ---
    # Defaults target the Mistral hosted API. For a local server instead, set
    # voxtral_base_url="http://localhost:8000/v1" and
    # voxtral_model="mistralai/Voxtral-4B-TTS-2603" (vllm serve ... --omni).
    voxtral_base_url: str = "https://api.mistral.ai/v1"
    voxtral_api_key: str | None = None          # falls back to $MISTRAL_API_KEY
    voxtral_model: str = "voxtral-mini-tts-2603"
    # internal voice id -> a concrete voice id/slug the server exposes. Leave
    # empty to auto-assign by gender from the account's voice catalog.
    voxtral_voices: dict[str, str] = field(default_factory=dict)

    # --- Voices ---
    # Internal "role" voice ids; the chosen backend maps these to concrete voices.
    narrator_voice: str = "narrator"
    # Pool the caster draws from for characters, split by guessed gender.
    male_voice_pool: list[str] = field(default_factory=lambda: ["m1", "m2", "m3", "m4"])
    female_voice_pool: list[str] = field(default_factory=lambda: ["f1", "f2", "f3", "f4"])
    neutral_voice_pool: list[str] = field(default_factory=lambda: ["n1", "n2"])
    # Explicit speaker -> voice overrides, e.g. {"Sherlock": "m1"}.
    voice_overrides: dict[str, str] = field(default_factory=dict)

    # --- Structure ---
    multi_voice: bool = True          # if False, narrator reads everything
    min_chapter_chars: int = 200      # ignore spurious "chapter" splits shorter than this

    pauses: PauseConfig = field(default_factory=PauseConfig)

    # ------------------------------------------------------------------ #
    # Serialisation helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def from_yaml(cls, path: str | Path) -> "Config":
        data = yaml.safe_load(Path(path).read_text()) or {}
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Config":
        data = dict(data)
        if "pauses" in data and isinstance(data["pauses"], dict):
            data["pauses"] = PauseConfig(**data["pauses"])
        for key in ("input_pdf", "out_dir"):
            if data.get(key) is not None:
                data[key] = Path(data[key])
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for key in ("input_pdf", "out_dir"):
            if d.get(key) is not None:
                d[key] = str(d[key])
        return d

    def to_yaml(self, path: str | Path) -> None:
        Path(path).write_text(yaml.safe_dump(self.to_dict(), sort_keys=False))
