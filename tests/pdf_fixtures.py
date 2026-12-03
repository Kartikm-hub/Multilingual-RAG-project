"""Helpers to build tiny selectable-text PDFs for unit tests."""

from __future__ import annotations

from pathlib import Path

import pymupdf

# Windows Devanagari font (needed so Hindi survives PDF round-trip)
NIRMALA_FONT = Path(r"C:\Windows\Fonts\Nirmala.ttc")


def make_text_pdf(path: Path, pages: list[str], *, font_path: Path | None = NIRMALA_FONT) -> Path:
    """
    Create a PDF with selectable text on each page.

    Uses Nirmala UI by default to embed Devanagari characters. Use
    font_path=None for the built-in PDF font with ASCII text.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    font = pymupdf.Font(fontfile=str(font_path)) if font_path is not None and font_path.exists() else None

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
