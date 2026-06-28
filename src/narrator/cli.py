"""Command-line interface for the narrator.

Examples
--------
Preview the detected chapters and cast (no audio, no model needed)::

    narrator cast book.pdf

Produce chapter MP3s with the real local model::

    narrator run book.pdf --backend kokoro --out audiobook/

Dry-run the whole pipeline with the dependency-free silent backend::

    narrator run book.pdf --backend silent --out /tmp/draft/
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import Config
from . import pipeline


def _base_config(args) -> Config:
    config = Config.from_yaml(args.config) if args.config else Config()
    config.input_pdf = Path(args.pdf)
    if getattr(args, "out", None):
        config.out_dir = Path(args.out)
    if getattr(args, "backend", None):
        config.backend = args.backend
    if getattr(args, "single_voice", False):
        config.multi_voice = False
    if getattr(args, "narrator_voice", None):
        config.narrator_voice = args.narrator_voice
    return config


def _cmd_run(args) -> int:
    config = _base_config(args)
    pipeline.narrate(config)
    return 0


def _cmd_cast(args) -> int:
    config = _base_config(args)
    info = pipeline.cast_preview(config)

    if args.json:
        print(json.dumps(info, indent=2))
        return 0

    print(f"\nChapters ({len(info['chapters'])}):")
    for ch in info["chapters"]:
        print(
            f"  [{ch['index']:02d}] {ch['title']}  "
            f"({ch['segments']} segments, {ch['dialogue_segments']} dialogue)"
        )

    print(f"\nCast ({len(info['cast'])}):")
    for speaker, voice in info["cast"].items():
        print(f"  {speaker:<24} -> {voice}")

    if info["samples"]:
        print("\nSample lines:")
        for speaker, lines in info["samples"].items():
            print(f"  {speaker}:")
            for ln in lines:
                snippet = ln if len(ln) <= 70 else ln[:67] + "…"
                print(f"    “{snippet}”")
    print()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="narrator",
        description="Turn a novel (PDF) into a multi-voice audiobook with local TTS.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p):
        p.add_argument("pdf", help="Path to the input PDF")
        p.add_argument("-c", "--config", help="Path to a YAML config file")
        p.add_argument("--backend", choices=["silent", "espeak", "kokoro", "voxtral"],
                       help="TTS backend")
        p.add_argument("--single-voice", action="store_true",
                       help="Read everything in the narrator voice")
        p.add_argument("--narrator-voice", help="Override the narrator voice id")

    p_run = sub.add_parser("run", help="Synthesize chapter MP3s")
    add_common(p_run)
    p_run.add_argument("-o", "--out", help="Output directory (default: audiobook/)")
    p_run.set_defaults(func=_cmd_run)

    p_cast = sub.add_parser("cast", help="Preview chapters and detected characters")
    add_common(p_cast)
    p_cast.add_argument("--json", action="store_true", help="Emit JSON")
    p_cast.set_defaults(func=_cmd_cast)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
