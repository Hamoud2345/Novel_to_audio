"""Turn text into an MP3 file using Microsoft edge-tts (free, no API key)."""

from __future__ import annotations

import asyncio
from pathlib import Path

DEFAULT_VOICE = "en-US-AndrewMultilingualNeural"


def _chunks(text: str, max_chars: int = 4000) -> list[str]:
    """edge-tts handles long input, but chunking keeps requests reliable."""
    paragraphs = text.split("\n\n")
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 > max_chars and current:
            chunks.append(current.strip())
            current = ""
        current += para + "\n\n"
    if current.strip():
        chunks.append(current.strip())
    return [c for c in chunks if c.strip()] or [text]


async def _synth_async(text: str, out_path: Path, voice: str, rate: str) -> None:
    import edge_tts

    # Write each chunk's audio sequentially into one MP3 file.
    with out_path.open("wb") as f:
        for chunk in _chunks(text):
            communicate = edge_tts.Communicate(chunk, voice, rate=rate)
            async for piece in communicate.stream():
                if piece["type"] == "audio":
                    f.write(piece["data"])


def synthesize(
    text: str,
    out_path: str | Path,
    voice: str = DEFAULT_VOICE,
    rate: str = "+0%",
) -> Path:
    """Synthesize `text` to an MP3 at `out_path`. Returns the path."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if not text.strip():
        raise ValueError("Cannot synthesize empty text.")
    asyncio.run(_synth_async(text, out_path, voice, rate))
    return out_path


def list_voices() -> None:
    """Print available English voices (handy for picking a narrator)."""
    import edge_tts

    async def _run():
        voices = await edge_tts.list_voices()
        for v in sorted(voices, key=lambda x: x["ShortName"]):
            if v["ShortName"].startswith("en-"):
                print(f"{v['ShortName']:35} {v['Gender']:8} {v.get('FriendlyName', '')}")

    asyncio.run(_run())
