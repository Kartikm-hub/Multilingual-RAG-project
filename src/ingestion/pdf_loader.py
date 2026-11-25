"""
PDF text extraction with PyMuPDF.

Extracts text page by page and keeps source filename + page number
so later RAG answers can show citations.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from src.utils.language import detect_language

SUPPORTED_LANGUAGES = {"hi", "en"}


class DocumentLoadError(Exception):
    """Raised when a PDF cannot be opened or has no usable text."""


def load_pdf(
    pdf_path: str | Path,
    language: str | None = None,
    document_id: str | None = None,
) -> list[dict[str, Any]]:
    """
    Extract text from a PDF, one record per page.

    Args:
        pdf_path: Path to the PDF file.
        language: Optional "hi" or "en". If omitted, inferred from the
                  filename and a simple text heuristic (not perfect).
        document_id: Optional stable ID. Defaults to doc_<filename_stem>.

    Returns:
        List of page dictionaries with:
        document_id, document_name, page_number, language, text
    """
    path = Path(pdf_path)

    if not path.exists():
        raise DocumentLoadError(f"PDF file not found: {path}")

    if not path.is_file():
        raise DocumentLoadError(f"Path is not a file: {path}")

    if path.suffix.lower() != ".pdf":
        raise DocumentLoadError(f"Expected a .pdf file, got: {path.name}")

    document_name = path.name
    if document_id is None:
        stem = path.stem.replace(" ", "_")
        document_id = f"doc_{stem}"

    try:
        doc = pymupdf.open(path)
    except Exception as exc:  # noqa: BLE001
        raise DocumentLoadError(f"Could not open PDF '{path}': {exc}") from exc

    page_records: list[dict[str, Any]] = []

    try:
        if doc.page_count == 0:
            raise DocumentLoadError(f"PDF has no pages: {path}")

        empty_pages = 0
        combined_preview_parts: list[str] = []

        for page_index in range(doc.page_count):
            page = doc.load_page(page_index)
            raw_text = page.get_text("text") or ""
            text = raw_text.strip()

            if not text:
                empty_pages += 1
            else:
                combined_preview_parts.append(text[:1000])

            page_records.append(
                {
                    "document_id": document_id,
                    "document_name": document_name,
                    "page_number": page_index + 1,
                    "language": "",  # filled after we know the language
                    "text": text,
                }
            )

        if empty_pages == doc.page_count:
            raise DocumentLoadError(
                f"PDF has no extractable text (all {doc.page_count} pages empty). "
                f"It may be a scanned image PDF. OCR may be needed later: {path}"
            )

        if language is None:
            preview = "\n".join(combined_preview_parts)
            resolved_language = detect_language(preview, document_name)
        else:
            resolved_language = language.lower().strip()
            if resolved_language not in SUPPORTED_LANGUAGES:
                raise ValueError(
                    f"Unsupported language '{language}'. Use 'hi' or 'en'."
                )

        for record in page_records:
            record["language"] = resolved_language

    finally:
        doc.close()

    return page_records


def find_pdfs(directory: str | Path) -> list[Path]:
    """Return sorted PDF paths inside a directory (non-recursive)."""
    dir_path = Path(directory)
    if not dir_path.exists():
        return []
    return sorted(dir_path.glob("*.pdf"))
