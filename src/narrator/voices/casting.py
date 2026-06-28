"""Assign a stable internal voice id to the narrator and each character.

The caster is deterministic: characters are assigned voices in order of first
appearance, drawing round-robin from gender-matched pools, so the same book
always produces the same cast. Concrete model voices are resolved later by the
TTS backend, which maps these internal ids (``"narrator"``, ``"m1"`` …) to its
own voice names.
"""

from __future__ import annotations

from itertools import cycle
from typing import Iterable

from .gender import guess_gender


class Casting:
    def __init__(self, config) -> None:
        self.config = config
        self._assigned: dict[str, str] = {}
        self._genders: dict[str, str] = {}   # inferred speaker genders
        self._pools = {
            "male": cycle(config.male_voice_pool or ["narrator"]),
            "female": cycle(config.female_voice_pool or ["narrator"]),
            "unknown": cycle(
                config.neutral_voice_pool
                or config.male_voice_pool
                or ["narrator"]
            ),
        }

    @property
    def narrator_voice(self) -> str:
        return self.config.narrator_voice

    def _assign(self, name: str) -> str:
        overrides = self.config.voice_overrides or {}
        if name in overrides:
            return overrides[name]
        # Prefer the gender inferred during attribution (e.g. "Captain Reynolds"
        # -> male), falling back to a name-based guess.
        gender = self._genders.get(name) or guess_gender(name)
        pool = self._pools.get(gender, self._pools["unknown"])
        return next(pool)

    def build(self, segments: Iterable) -> "Casting":
        """Pre-assign voices for every named speaker, in appearance order."""
        for seg in segments:
            if getattr(seg, "is_dialogue", False) and seg.speaker:
                inferred = getattr(seg, "speaker_gender", None)
                if inferred and inferred != "unknown":
                    self._genders.setdefault(seg.speaker, inferred)
                if seg.speaker not in self._assigned:
                    self._assigned[seg.speaker] = self._assign(seg.speaker)
        return self

    def voice_for(self, segment) -> str:
        """Resolve the internal voice id for a segment."""
        if not self.config.multi_voice or not segment.is_dialogue:
            return self.narrator_voice
        if not segment.speaker:
            # Unknown speaker: one stable "anonymous dialogue" voice.
            return self._assigned.setdefault("\x00unknown", self._assign("\x00unknown"))
        if segment.speaker not in self._assigned:
            self._assigned[segment.speaker] = self._assign(segment.speaker)
        return self._assigned[segment.speaker]

    def table(self) -> dict[str, str]:
        """Return a human-readable {speaker: voice} mapping for the manifest."""
        out = {"Narrator": self.narrator_voice}
        for name, voice in self._assigned.items():
            label = "Unknown speaker" if name == "\x00unknown" else name
            out[label] = voice
        return out
