"""Top-level orchestration: PDF in, chapter MP3s + manifest out."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from .config import Config
from .extract import extract_pages, clean_pages
from .structure import (
    Chapter,
    split_chapters,
    segment_text,
    attribute_speakers,
)
from .voices import Casting
from .tts import get_backend
from .audio import render_chapter, encode_mp3

Progress = Callable[[str], None]


def build_chapters(config: Config) -> list[Chapter]:
    """Extract, clean, chapter, segment and attribute — no audio yet."""
    if config.input_pdf is None:
        raise ValueError("config.input_pdf is not set")
    pages = extract_pages(config.input_pdf)
    text = clean_pages(pages)
    chapters = split_chapters(text, min_chapter_chars=config.min_chapter_chars)
    for ch in chapters:
        ch.segments = attribute_speakers(segment_text(ch.body))
    return chapters


def build_casting(chapters: list[Chapter], config: Config) -> Casting:
    casting = Casting(config)
    for ch in chapters:
        casting.build(ch.segments)
    return casting


def _chapter_stats(ch: Chapter) -> dict:
    n_dialogue = sum(1 for s in ch.segments if s.is_dialogue)
    return {
        "index": ch.index,
        "title": ch.title,
        "segments": len(ch.segments),
        "dialogue_segments": n_dialogue,
    }


def narrate(config: Config, progress: Progress = print) -> dict:
    """Run the full pipeline and write MP3s + manifest. Returns the manifest."""
    out_dir = Path(config.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    progress(f"Reading {config.input_pdf} …")
    chapters = build_chapters(config)
    progress(f"Found {len(chapters)} chapter(s).")

    casting = build_casting(chapters, config)
    progress(f"Cast: {len(casting.table())} voice(s).")

    backend = get_backend(config.backend, config)
    progress(f"Synthesizing with the '{config.backend}' backend …")

    chapter_records = []
    for ch in chapters:
        audio = render_chapter(ch, backend, casting, config)
        mp3_path = out_dir / f"{ch.slug()}.mp3"
        encode_mp3(mp3_path, audio, backend.sample_rate)
        duration = round(len(audio) / backend.sample_rate, 2)
        rec = _chapter_stats(ch)
        rec["file"] = mp3_path.name
        rec["duration_sec"] = duration
        chapter_records.append(rec)
        progress(f"  [{ch.index:02d}] {ch.title} -> {mp3_path.name} ({duration}s)")

    manifest = {
        "source": str(config.input_pdf),
        "backend": config.backend,
        "sample_rate": backend.sample_rate,
        "multi_voice": config.multi_voice,
        "cast": casting.table(),
        "chapters": chapter_records,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    _write_cast_file(out_dir / "cast.txt", casting)
    progress(f"Done. Output in {out_dir}/")
    return manifest


def _write_cast_file(path: Path, casting: Casting) -> None:
    lines = ["# Cast (speaker -> internal voice id)\n"]
    for speaker, voice in casting.table().items():
        lines.append(f"{speaker:<24} {voice}")
    path.write_text("\n".join(lines) + "\n")


def cast_preview(config: Config, max_lines: int = 3) -> dict:
    """Inspect detected chapters and characters without synthesizing audio."""
    chapters = build_chapters(config)
    casting = build_casting(chapters, config)

    samples: dict[str, list[str]] = {}
    for ch in chapters:
        for seg in ch.segments:
            if seg.is_dialogue and seg.speaker:
                lines = samples.setdefault(seg.speaker, [])
                if len(lines) < max_lines:
                    lines.append(seg.text)
    return {
        "chapters": [_chapter_stats(ch) for ch in chapters],
        "cast": casting.table(),
        "samples": samples,
    }
