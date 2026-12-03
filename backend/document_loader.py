"""
PDF document loader using PyMuPDF (fitz).

Extracts text page by page and returns structured page records that keep
document name, page number, language, and text together for later chunking.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf  # PyMuPDF (preferred import; avoids deprecated `fitz` alias)

from backend.config import LANGUAGE_ENGLISH, LANGUAGE_HINDI
from src.utils.language import detect_language

# Allowed language codes for this project
SUPPORTED_LANGUAGES = {LANGUAGE_HINDI, LANGUAGE_ENGLISH}


class DocumentLoadError(Exception):
    """Raised when a PDF cannot be loaded or processed."""


def load_pdf(
    pdf_path: str | Path,
    language: str = "auto",
    *,
    content: bytes | None = None,
) -> list[dict[str, Any]]:
    """
    Open a PDF and extract text from each page.

    Args:
        pdf_path: Path to the PDF file.
        language: "auto" to detect from text, or an explicit "hi" or "en".
        content: PDF bytes for a file that has not been saved yet.

    Returns:
        A list of page records. Each record looks like:
        {
            "document_name": "example.pdf",
            "page_number": 1,
            "language": "en",
            "text": "Extracted text from this page..."
        }

    Raises:
        DocumentLoadError: If the file is missing, invalid, empty, or
                           cannot be read for any other filesystem reason.
        ValueError: If the language code is not supported.
    """
    path = Path(pdf_path)
    language = language.lower().strip()

    if language != "auto" and language not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported language '{language}'. "
            f"Use one of: {sorted(SUPPORTED_LANGUAGES | {'auto'})}"
        )

    if content is None and not path.exists():
        raise DocumentLoadError(f"PDF file not found: {path}")

    if content is None and not path.is_file():
        raise DocumentLoadError(f"Path is not a file: {path}")

    if path.suffix.lower() != ".pdf":
        raise DocumentLoadError(f"Expected a .pdf file, got: {path.name}")

    document_name = path.name
    page_records: list[dict[str, Any]] = []

    try:
        # open() may raise if the file is corrupted or not a real PDF
        doc = pymupdf.open(path) if content is None else pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - surface any PyMuPDF/OS error clearly
        raise DocumentLoadError(f"Could not open PDF '{path}': {exc}") from exc

    try:
        if doc.page_count == 0:
            raise DocumentLoadError(f"PDF has no pages: {path}")

        empty_pages = 0

        for page_index in range(doc.page_count):
            page = doc.load_page(page_index)
            # get_text() returns selectable text; scanned PDFs may return ""
            text = page.get_text("text") or ""
            text = text.strip()

            if not text:
                empty_pages += 1

            page_records.append(
                {
                    "document_name": document_name,
                    "page_number": page_index + 1,  # 1-based for humans
                    "language": language,
                    "text": text,
                }
            )

        # Warn the caller when no page had extractable text
        if empty_pages == doc.page_count:
            raise DocumentLoadError(
                f"PDF has no extractable text (all {doc.page_count} pages empty). "
                f"It may be a scanned image PDF. OCR is not implemented yet: {path}"
            )

    finally:
        doc.close()

    if language == "auto":
        detected_language = detect_language(" ".join(page["text"] for page in page_records))
        for page in page_records:
            page["language"] = detected_language

    return page_records


def load_pdfs_from_directory(
    directory: str | Path,
    language: str,
) -> list[dict[str, Any]]:
    """
    Load every PDF in a directory and return all page records combined.

    Args:
        directory: Folder containing PDF files.
        language: Language code applied to every PDF in this folder.

    Returns:
        Combined list of page records from all PDFs found.

    Raises:
        DocumentLoadError: If the directory does not exist.
    """
    dir_path = Path(directory)

    if not dir_path.exists():
        raise DocumentLoadError(f"Directory not found: {dir_path}")

    if not dir_path.is_dir():
        raise DocumentLoadError(f"Path is not a directory: {dir_path}")

    pdf_files = sorted(dir_path.glob("*.pdf"))
    all_pages: list[dict[str, Any]] = []
    errors: list[str] = []

    for pdf_file in pdf_files:
        try:
            pages = load_pdf(pdf_file, language=language)
            all_pages.extend(pages)
        except DocumentLoadError as exc:
            # Collect errors so one bad file does not hide others
            errors.append(str(exc))

    if errors:
        # Report problems clearly without silently discarding them
        joined = "\n  - ".join(errors)
        print(f"Warning: some PDFs could not be loaded:\n  - {joined}")

    return all_pages
