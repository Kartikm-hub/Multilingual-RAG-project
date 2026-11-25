"""Helpers to build tiny selectable-text PDFs for unit tests."""

from __future__ import annotations

from pathlib import Path

import pymupdf

# Windows Devanagari font (needed so Hindi survives PDF round-trip)
NIRMALA_FONT = Path(r"C:\Windows\Fonts\Nirmala.ttc")


def make_text_pdf(path: Path, pages: list[str]) -> Path:
    """
    Create a PDF with selectable text on each page.

    Uses Nirmala UI when available so Devanagari characters are embedded
    correctly. Falls back to insert_text for plain ASCII-only pages.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    use_nirmala = NIRMALA_FONT.exists()
    font = pymupdf.Font(fontfile=str(NIRMALA_FONT)) if use_nirmala else None

    for page_text in pages:
        page = doc.new_page()
        if not page_text:
            continue

        if font is not None:
            writer = pymupdf.TextWriter(page.rect)
            writer.append((50, 80), page_text, font=font, fontsize=14)
            writer.write_text(page)
        else:
            # ASCII fallback when the Devanagari font is unavailable
            page.insert_text((50, 80), page_text, fontsize=14)

    doc.save(path)
    doc.close()
    return path


def make_blank_pdf(path: Path, page_count: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for _ in range(page_count):
        doc.new_page()
    doc.save(path)
    doc.close()
    return path
