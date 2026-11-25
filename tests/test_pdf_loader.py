"""Tests for src.ingestion.pdf_loader."""

from pathlib import Path

import pytest

from src.ingestion.pdf_loader import DocumentLoadError, load_pdf
from tests.pdf_fixtures import make_blank_pdf, make_text_pdf


def test_valid_pdf_extraction_and_page_numbers(tmp_path: Path):
    pdf = make_text_pdf(
        tmp_path / "machine_learning.pdf",
        ["Machine learning is useful.", "Neural networks learn patterns."],
    )
    pages = load_pdf(pdf, language="en", document_id="doc_001")

    assert len(pages) == 2
    assert pages[0]["document_id"] == "doc_001"
    assert pages[0]["document_name"] == "machine_learning.pdf"
    assert pages[0]["page_number"] == 1
    assert pages[1]["page_number"] == 2
    assert pages[0]["language"] == "en"
    # PDFs may use non-breaking spaces; loader preserves raw extract
    normalized = pages[0]["text"].replace("\u00a0", " ")
    assert "Machine learning" in normalized


def test_hindi_unicode_preservation(tmp_path: Path):
    hindi = "कृत्रिम बुद्धिमत्ता एक महत्वपूर्ण क्षेत्र है।"
    pdf = make_text_pdf(tmp_path / "hindi_ai.pdf", [hindi])
    pages = load_pdf(pdf, language="hi", document_id="doc_hi_001")

    assert pages[0]["language"] == "hi"
    assert "कृत्रिम" in pages[0]["text"]
    assert "बुद्धिमत्ता" in pages[0]["text"]


def test_missing_file(tmp_path: Path):
    missing = tmp_path / "missing.pdf"
    with pytest.raises(DocumentLoadError, match="not found"):
        load_pdf(missing, language="en")


def test_invalid_pdf(tmp_path: Path):
    bad = tmp_path / "corrupt.pdf"
    bad.write_bytes(b"this is not a real pdf file")
    with pytest.raises(DocumentLoadError, match="Could not open"):
        load_pdf(bad, language="en")


def test_textless_pdf(tmp_path: Path):
    pdf = make_blank_pdf(tmp_path / "blank.pdf", page_count=2)
    with pytest.raises(DocumentLoadError, match="no extractable text"):
        load_pdf(pdf, language="en")


def test_rejects_unsupported_language(tmp_path: Path):
    pdf = make_text_pdf(tmp_path / "ok.pdf", ["Hello"])
    with pytest.raises(ValueError, match="Unsupported language"):
        load_pdf(pdf, language="fr")
