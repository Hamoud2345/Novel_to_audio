"""Attribute each dialogue segment to a speaker.

This is the engine behind multi-voice narration. With no language model, it
leans on three robust signals, in order of confidence:

1. **Explicit tags** — a speech verb next to a name: ``"…," said Holmes`` or
   ``Watson asked, "…"``.
2. **Pronoun tags** — ``"…," he muttered`` resolves to the most recent male
   speaker (likewise she/they).
3. **Turn-taking** — in an untagged back-and-forth, speakers alternate between
   the two most recent distinct speakers.

Anything still unresolved is left as ``None`` and casting gives it a stable
fallback voice.
"""

from __future__ import annotations

import re

from .model import Segment
from ..voices.gender import guess_gender

NARRATOR = "Narrator"

_SPEECH_VERBS = (
    "said|asked|replied|shouted|whispered|cried|exclaimed|muttered|murmured|"
    "answered|continued|added|called|yelled|snapped|growled|sighed|began|"
    "demanded|observed|remarked|responded|stated|declared|retorted|breathed|"
    "gasped|laughed|hissed|insisted|repeated|wondered|admitted|agreed|noted|"
    "spoke|told|returned|ventured|protested|countered|mused"
)

_NAME = r"(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)"
_PRONOUN = r"(?:he|she|they)"

# Capitalized words that look like names at a sentence start but are not.
_STOPWORDS = {
    "he", "she", "they", "it", "we", "you", "i", "his", "her", "their", "him",
    "them", "this", "that", "there", "then", "here", "what", "who", "when",
    "which", "the", "and", "but", "now", "so", "no", "yes", "a", "an",
}

# Leading titles stripped to unify "Captain Reynolds" with "Reynolds".
_TITLES = {
    "mr", "mrs", "ms", "miss", "dr", "sir", "lord", "lady", "king", "queen",
    "prince", "princess", "captain", "colonel", "sergeant", "general", "major",
    "lieutenant", "father", "mother", "brother", "sister", "aunt", "uncle",
    "master", "mistress", "madam", "madame", "duke", "duchess", "professor",
}

# "said John" / "asked Mary Smith"  (verb then name)
_VERB_NAME = re.compile(rf"\b(?:{_SPEECH_VERBS})\s+(?P<name>{_NAME})", re.IGNORECASE)
# "John said" / "Mary Smith asked"  (name then verb)
_NAME_VERB = re.compile(rf"(?P<name>{_NAME})\s+(?:{_SPEECH_VERBS})\b")
# pronoun tags
_VERB_PRON = re.compile(rf"\b(?:{_SPEECH_VERBS})\s+(?P<pro>{_PRONOUN})\b", re.IGNORECASE)
_PRON_VERB = re.compile(rf"\b(?P<pro>{_PRONOUN})\s+(?:{_SPEECH_VERBS})\b", re.IGNORECASE)


def _canonical(name: str) -> str:
    """Strip a leading title so name variants map together.

    "Captain Reynolds" -> "Reynolds"; "Mr. Holmes" -> "Holmes"; "Mary" -> "Mary".
    """
    tokens = name.split()
    while len(tokens) > 1 and tokens[0].strip(".,").lower() in _TITLES:
        tokens = tokens[1:]
    return " ".join(tokens) if tokens else name


def _looks_like_name(name: str) -> bool:
    return name.strip(".,").lower() not in _STOPWORDS


def _find_name(text: str) -> str | None:
    """Look for an explicit "verb name" / "name verb" tag in ``text``.

    Rejects sentence-initial pronouns ("She laughed") so they fall through to
    pronoun resolution instead of being treated as a character named "She".
    """
    for pattern in (_VERB_NAME, _NAME_VERB):
        m = pattern.search(text)
        if m:
            name = m.group("name").strip()
            if _looks_like_name(name):
                return name
    return None


def _find_pronoun(text: str) -> str | None:
    m = _VERB_PRON.search(text) or _PRON_VERB.search(text)
    return m.group("pro").lower() if m else None


def _gendered_mentions(text: str) -> list[str]:
    """Capitalized names in ``text`` whose gender we can guess (drops 'The' etc.)."""
    names = []
    for m in re.finditer(_NAME, text):
        name = m.group(0)
        if guess_gender(name) != "unknown":
            names.append(name)
    return names


class _Tracker:
    """Tracks speakers *and* mentioned characters for resolution & turn-taking."""

    def __init__(self) -> None:
        self._recent_speakers: list[str] = []   # distinct, most-recent-last
        self._mentions: list[str] = []          # speakers + narration mentions
        self._gender: dict[str, str] = {}

    def _key(self, raw: str) -> str:
        """Canonicalize ``raw`` and remember the best gender guess for it."""
        canonical = _canonical(raw)
        gender = guess_gender(raw)  # guess from the raw form (keeps the title)
        if gender != "unknown" or canonical not in self._gender:
            self._gender[canonical] = gender if gender != "unknown" else self._gender.get(canonical, "unknown")
        return canonical

    @staticmethod
    def _touch(store: list[str], name: str) -> None:
        if name in store:
            store.remove(name)
        store.append(name)

    def mention(self, raw: str) -> str:
        """Record a character named in narration (a pronoun antecedent)."""
        canonical = self._key(raw)
        self._touch(self._mentions, canonical)
        return canonical

    def record_speaker(self, raw: str) -> str:
        canonical = self._key(raw)
        self._touch(self._recent_speakers, canonical)
        self._touch(self._mentions, canonical)
        return canonical

    def resolve_pronoun(self, pronoun: str) -> str | None:
        if pronoun in ("he", "she"):
            want = "male" if pronoun == "he" else "female"
            for name in reversed(self._mentions):
                if self._gender.get(name) == want:
                    return name
        # "they" or no gendered match -> most recent mention/speaker
        return self._mentions[-1] if self._mentions else None

    def alternate(self, last_speaker: str | None) -> str | None:
        """Pick the most recent speaker who isn't ``last_speaker``."""
        for name in reversed(self._recent_speakers):
            if name != last_speaker:
                return name
        return None

    def gender_of(self, name: str | None) -> str:
        return self._gender.get(name, "unknown") if name else "unknown"


def attribute_speakers(segments: list[Segment]) -> list[Segment]:
    """Fill ``speaker`` on every dialogue segment in place and return the list."""
    tracker = _Tracker()
    last_dialogue_speaker: str | None = None

    for i, seg in enumerate(segments):
        if not seg.is_dialogue:
            # Narration: harvest pronoun antecedents in reading order.
            for name in _gendered_mentions(seg.text):
                tracker.mention(name)
            continue

        # A leading tag must be narration in the SAME paragraph (the previous
        # segment didn't end a paragraph); a trailing tag must be narration in
        # the same paragraph (this dialogue isn't the paragraph's last segment).
        prev = segments[i - 1] if i > 0 else None
        leading = prev.text if prev and not prev.is_dialogue and not prev.paragraph_end else ""
        nxt = segments[i + 1] if i + 1 < len(segments) else None
        trailing = nxt.text if nxt and not nxt.is_dialogue and not seg.paragraph_end else ""

        # 1) explicit name in the trailing tag, then the leading tag
        raw = _find_name(trailing) or _find_name(leading)
        name = tracker.mention(raw) if raw else None  # canonicalize via tracker

        # 2) pronoun tag resolved against recent mentions/speakers
        if name is None:
            pron = _find_pronoun(trailing) or _find_pronoun(leading)
            if pron:
                name = tracker.resolve_pronoun(pron)

        # 3) turn-taking in an untagged exchange
        if name is None:
            name = tracker.alternate(last_dialogue_speaker)

        seg.speaker = name
        if name:
            tracker.record_speaker(name)
            seg.speaker_gender = tracker.gender_of(name)
            last_dialogue_speaker = name

    return segments
