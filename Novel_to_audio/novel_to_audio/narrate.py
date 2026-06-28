"""Use Mistral to turn messy extracted text into clean, narration-ready prose."""

from __future__ import annotations

import os

SYSTEM_PROMPT = (
    "You are preparing book text to be read aloud by a text-to-speech narrator. "
    "Clean the text WITHOUT changing the author's words or story:\n"
    "- Remove page numbers, running headers/footers, and stray artifacts from PDF extraction.\n"
    "- Repair words broken across line breaks (e.g. 'be-\\nginning' -> 'beginning').\n"
    "- Join lines into natural paragraphs; keep paragraph breaks.\n"
    "- Spell out things that read awkwardly aloud only when obvious (e.g. 'Mr.' stays 'Mr.').\n"
    "- Do NOT summarize, rewrite, translate, censor, or add commentary.\n"
    "Return ONLY the cleaned narration text, nothing else."
)


def _client():
    from mistralai import Mistral

    api_key = os.environ.get("MISTRAL_API_KEY")
    if not api_key:
        raise RuntimeError(
            "MISTRAL_API_KEY is not set. Copy .env.example to .env and add your key."
        )
    return Mistral(api_key=api_key)


def _chunks(text: str, max_chars: int = 6000) -> list[str]:
    """Split text on paragraph boundaries into chunks under max_chars."""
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
    return chunks or [text]


def clean_for_narration(text: str, model: str | None = None) -> str:
    """Run the text through Mistral chunk by chunk and return cleaned prose."""
    if not text.strip():
        return ""
    model = model or os.environ.get("MISTRAL_MODEL", "mistral-small-latest")
    client = _client()

    cleaned_parts: list[str] = []
    for chunk in _chunks(text):
        resp = client.chat.complete(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": chunk},
            ],
            temperature=0.2,
        )
        cleaned_parts.append(resp.choices[0].message.content.strip())
    return "\n\n".join(cleaned_parts)
