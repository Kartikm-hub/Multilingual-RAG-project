"""Tests for src.processing.chunker."""

import pytest

from src.processing.chunker import chunk_pages, chunk_text


def _page(
    text: str,
    page_number: int = 1,
    document_id: str = "doc_001",
    document_name: str = "sample.pdf",
    language: str = "en",
) -> dict:
    return {
        "document_id": document_id,
        "document_name": document_name,
        "page_number": page_number,
        "language": language,
        "text": text,
    }


def test_empty_input():
    assert chunk_text("") == []
    assert chunk_pages([]) == []
    assert chunk_pages([_page("")]) == []


def test_short_text_single_chunk():
    pages = [_page("Short document.")]
    chunks = chunk_pages(pages, chunk_size=100, chunk_overlap=20)
    assert len(chunks) == 1
    assert chunks[0]["text"] == "Short document."
    assert chunks[0]["chunk_id"] == "doc_001_chunk_001"
    assert chunks[0]["page_numbers"] == [1]


def test_long_text_overlapping_chunks():
    text = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"  # 26 chars
    windows = chunk_text(text, chunk_size=10, chunk_overlap=2)
    assert len(windows) >= 3
    # Second window should start 8 chars after the first (10 - 2)
    assert windows[0][2] == "ABCDEFGHIJ"
    assert windows[1][0] == 8


def test_unique_chunk_ids_and_metadata():
    pages = [_page("A" * 120, page_number=3, language="hi", document_name="jal.pdf")]
    chunks = chunk_pages(pages, chunk_size=50, chunk_overlap=10)

    ids = [c["chunk_id"] for c in chunks]
    assert len(ids) == len(set(ids))
    for chunk in chunks:
        assert chunk["document_id"] == "doc_001"
        assert chunk["document_name"] == "jal.pdf"
        assert chunk["language"] == "hi"
        assert 3 in chunk["page_numbers"]
        assert chunk["text"]


def test_hindi_text_chunking():
    hindi = "कृत्रिम बुद्धिमत्ता " * 40
    chunks = chunk_pages([_page(hindi, language="hi")], chunk_size=80, chunk_overlap=20)
    assert len(chunks) >= 2
    assert all("कृत्रिम" in c["text"] or "बुद्धिमत्ता" in c["text"] for c in chunks)


def test_final_chunk_preserved():
    # Length chosen so the last window is a short remainder
    text = "X" * 55
    windows = chunk_text(text, chunk_size=20, chunk_overlap=5)
    assert windows[-1][2]
    assert windows[-1][1] == 55


def test_no_infinite_loop_on_overlap_edge():
    text = "Y" * 100
    windows = chunk_text(text, chunk_size=30, chunk_overlap=29)
    assert len(windows) < 200  # generous upper bound
    assert windows[-1][1] == 100


def test_multi_page_metadata():
    pages = [
        _page("Alpha page one content here.", page_number=1),
        _page("Beta page two content here.", page_number=2),
    ]
    # Small chunks force possible page spanning around the join
    chunks = chunk_pages(pages, chunk_size=40, chunk_overlap=10)
    assert chunks
    all_pages = {p for c in chunks for p in c["page_numbers"]}
    assert 1 in all_pages
    assert 2 in all_pages


def test_rejects_mixed_documents():
    pages = [
        _page("One", document_id="doc_a"),
        _page("Two", document_id="doc_b"),
    ]
    with pytest.raises(ValueError, match="multiple documents"):
        chunk_pages(pages)
