"""Unit tests for PDF document loading (no internet / no real corpus needed)."""

from pathlib import Path

import pymupdf
import pytest

from backend.document_loader import DocumentLoadError, load_pdf


def _make_text_pdf(path: Path, pages: list[str]) -> Path:
    """Create a small PDF with selectable text for testing."""
    doc = pymupdf.open()
    for page_text in pages:
        page = doc.new_page()
        if page_text:
            # Insert text so get_text() can extract it
            page.insert_text((72, 72), page_text)
    doc.save(path)
    doc.close()
    return path


def _make_blank_pdf(path: Path, page_count: int = 1) -> Path:
    """Create a PDF whose pages have no extractable text."""
    doc = pymupdf.open()
    for _ in range(page_count):
        doc.new_page()
    doc.save(path)
    doc.close()
    return path


def test_load_pdf_extracts_pages_and_metadata(tmp_path: Path):
    pdf_path = _make_text_pdf(
        tmp_path / "climate_en.pdf",
        pages=["Page one about solar energy.", "Page two about wind power."],
    )

    records = load_pdf(pdf_path, language="en")

    assert len(records) == 2
    assert records[0]["document_name"] == "climate_en.pdf"
    assert records[0]["page_number"] == 1
    assert records[0]["language"] == "en"
    assert "solar energy" in records[0]["text"]
    assert records[1]["page_number"] == 2
    assert "wind power" in records[1]["text"]


def test_load_pdf_hindi_language_flag(tmp_path: Path):
    pdf_path = _make_text_pdf(
        tmp_path / "jalvayu.pdf",
        pages=["जलवायु परिवर्तन"],
    )
    records = load_pdf(pdf_path, language="hi")
    assert records[0]["language"] == "hi"
    assert records[0]["document_name"] == "jalvayu.pdf"


def test_load_pdf_missing_file(tmp_path: Path):
    missing = tmp_path / "does_not_exist.pdf"
    with pytest.raises(DocumentLoadError, match="not found"):
        load_pdf(missing, language="en")


def test_load_pdf_no_extractable_text(tmp_path: Path):
    pdf_path = _make_blank_pdf(tmp_path / "blank.pdf", page_count=2)
    with pytest.raises(DocumentLoadError, match="no extractable text"):
        load_pdf(pdf_path, language="en")


def test_load_pdf_invalid_language(tmp_path: Path):
    pdf_path = _make_text_pdf(tmp_path / "ok.pdf", pages=["Hello"])
    with pytest.raises(ValueError, match="Unsupported language"):
        load_pdf(pdf_path, language="fr")


def test_load_pdf_rejects_non_pdf(tmp_path: Path):
    fake = tmp_path / "notes.txt"
    fake.write_text("not a pdf", encoding="utf-8")
    with pytest.raises(DocumentLoadError, match="Expected a .pdf"):
        load_pdf(fake, language="en")
