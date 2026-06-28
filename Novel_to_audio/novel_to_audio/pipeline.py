"""Orchestrate book -> clean text -> narrated audio, and expose a CLI."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from dotenv import load_dotenv

from . import extract, narrate, tts


def _safe_name(name: str, index: int) -> str:
    slug = re.sub(r"[^\w\s-]", "", name).strip().replace(" ", "_")
    slug = slug[:50] or "chapter"
    return f"{index:02d}_{slug}"


def run(
    book_path: str,
    out_dir: str = "output",
    voice: str = tts.DEFAULT_VOICE,
    rate: str = "+0%",
    model: str | None = None,
    clean: bool = True,
    max_chapters: int | None = None,
) -> list[Path]:
    """Convert a book file into one MP3 per chapter. Returns the audio paths."""
    out_dir_path = Path(out_dir)
    out_dir_path.mkdir(parents=True, exist_ok=True)

    chapters = extract.extract(book_path)
    if max_chapters:
        chapters = chapters[:max_chapters]
    print(f"Found {len(chapters)} chapter(s) in {book_path}")

    produced: list[Path] = []
    for i, chapter in enumerate(chapters, start=1):
        if not chapter.text.strip():
            continue
        print(f"\n[{i}/{len(chapters)}] {chapter.title}")

        text = chapter.text
        if clean:
            print("  - cleaning text with Mistral...")
            text = narrate.clean_for_narration(text, model=model)
        if not text.strip():
            print("  - skipped (empty after cleaning)")
            continue

        out_file = out_dir_path / f"{_safe_name(chapter.title, i)}.mp3"
        print(f"  - narrating with edge-tts -> {out_file.name}")
        tts.synthesize(text, out_file, voice=voice, rate=rate)
        produced.append(out_file)

    print(f"\nDone. {len(produced)} audio file(s) in {out_dir_path}/")
    return produced


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Turn a novel/book (.txt/.pdf/.epub) into narrated audio."
    )
    parser.add_argument("book", nargs="?", help="Path to the book file.")
    parser.add_argument("-o", "--out", default="output", help="Output directory.")
    parser.add_argument("-v", "--voice", default=tts.DEFAULT_VOICE, help="TTS voice.")
    parser.add_argument("-r", "--rate", default="+0%", help="Speech rate, e.g. -10%% or +15%%.")
    parser.add_argument("-m", "--model", default=None, help="Mistral model id.")
    parser.add_argument(
        "--no-clean", action="store_true", help="Skip the Mistral cleaning step."
    )
    parser.add_argument(
        "--max-chapters", type=int, default=None, help="Limit chapters (for testing)."
    )
    parser.add_argument(
        "--list-voices", action="store_true", help="List English voices and exit."
    )
    args = parser.parse_args()

    if args.list_voices:
        tts.list_voices()
        return
    if not args.book:
        parser.error("the 'book' argument is required (unless using --list-voices)")

    run(
        book_path=args.book,
        out_dir=args.out,
        voice=args.voice,
        rate=args.rate,
        model=args.model,
        clean=not args.no_clean,
        max_chapters=args.max_chapters,
    )


if __name__ == "__main__":
    main()
