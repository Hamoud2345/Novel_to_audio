"""Extract raw text from a PDF, one string per page.

Page granularity is kept deliberately: the cleaning stage uses per-page
structure to detect running headers/footers and page numbers.
"""

from __future__ import annotations

from pathlib import Path


def extract_pages(path: str | Path) -> list[str]:
    """Return the text of each page in ``path`` as a list of strings.

    Raises ``FileNotFoundError`` if the path does not exist and ``ImportError``
    with a helpful message if pypdf is unavailable.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise ImportError(
            "pypdf is required to read PDFs. Install it with `pip install pypdf`."
        ) from exc

    reader = PdfReader(str(path))
    pages: list[str] = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:  # noqa: BLE001 - a single bad page shouldn't abort the book
            pages.append("")
    return pages
