"""Render chapter segments to a single waveform and encode it as MP3.

Pauses are where prose becomes *narration*: a short beat between sentences, a
longer one between paragraphs, and lead-in/tail silence framing each chapter.
MP3 encoding uses ``lameenc`` so no ffmpeg system dependency is required.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from ..structure.model import Chapter
from ..voices.casting import Casting
from ..tts.base import TTSBackend

_HAS_SPEECH_RE = re.compile(r"[A-Za-z0-9]")


def _pause_after(segment, config) -> float:
    p = config.pauses
    if segment.paragraph_end:
        return p.paragraph
    if segment.is_dialogue:
        return p.dialogue
    return p.sentence


def render_chapter(
    chapter: Chapter,
    backend: TTSBackend,
    casting: Casting,
    config,
    speak_title: bool = True,
) -> np.ndarray:
    """Synthesize all segments of ``chapter`` into one float32 waveform."""
    sr = backend.sample_rate
    pieces: list[np.ndarray] = [backend.silence(config.pauses.chapter_lead_in)]

    if speak_title and chapter.title:
        pieces.append(backend.synth(chapter.title, casting.narrator_voice))
        pieces.append(backend.silence(config.pauses.paragraph))

    for seg in chapter.segments:
        if not _HAS_SPEECH_RE.search(seg.text):
            continue  # skip stray punctuation-only fragments
        voice = casting.voice_for(seg)
        audio = backend.synth(seg.text, voice)
        if audio.size:
            pieces.append(np.asarray(audio, dtype=np.float32).reshape(-1))
        pieces.append(backend.silence(_pause_after(seg, config)))

    pieces.append(backend.silence(config.pauses.chapter_tail))
    if not pieces:
        return np.zeros(0, dtype=np.float32)
    out = np.concatenate(pieces)
    # Guard against clipping from any backend.
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if peak > 1.0:
        out = out / peak
    return out.astype(np.float32)


def encode_mp3(
    path: str | Path,
    audio: np.ndarray,
    sample_rate: int,
    bitrate: int = 128,
) -> Path:
    """Encode a float32 mono waveform to an MP3 file using lameenc."""
    try:
        import lameenc
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise ImportError(
            "lameenc is required for MP3 output. Install with `pip install lameenc`."
        ) from exc

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    pcm16 = np.clip(audio, -1.0, 1.0)
    pcm16 = (pcm16 * 32767.0).astype("<i2")

    encoder = lameenc.Encoder()
    encoder.set_bit_rate(bitrate)
    encoder.set_in_sample_rate(sample_rate)
    encoder.set_channels(1)
    encoder.set_quality(2)  # 2 = high quality / reasonably fast
    data = encoder.encode(pcm16.tobytes())
    data += encoder.flush()
    path.write_bytes(data)
    return path
