"""Unit tests for character-based chunking."""

from backend.chunking import chunk_page_records, chunk_text


def test_chunk_text_splits_with_overlap():
    text = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"  # 26 characters
    chunks = chunk_text(text, chunk_size=10, chunk_overlap=2)

    assert len(chunks) >= 2
    assert chunks[0] == "ABCDEFGHIJ"
    # Next chunk starts 8 chars later (10 - 2 overlap)
    assert chunks[1].startswith("IJKLMNOPQR")


def test_chunk_text_short_text_returns_single_chunk():
    text = "Short text"
    chunks = chunk_text(text, chunk_size=100, chunk_overlap=10)
    assert chunks == ["Short text"]


def test_chunk_text_empty_and_whitespace():
    assert chunk_text("") == []
    assert chunk_text("   \n\t  ") == []


def test_chunk_page_records_preserve_metadata():
    pages = [
        {
            "document_name": "sample.pdf",
            "page_number": 2,
            "language": "hi",
            "text": "A" * 120,
        }
    ]
    chunks = chunk_page_records(pages, chunk_size=50, chunk_overlap=10)

    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk["document_name"] == "sample.pdf"
        assert chunk["page_number"] == 2
        assert chunk["language"] == "hi"
        assert "chunk_id" in chunk
        assert chunk["chunk_id"].startswith("sample.pdf_p2_c")
        assert len(chunk["text"]) <= 50


def test_chunk_page_records_skip_empty_pages():
    pages = [
        {
            "document_name": "empty.pdf",
            "page_number": 1,
            "language": "en",
            "text": "",
        },
        {
            "document_name": "empty.pdf",
            "page_number": 2,
            "language": "en",
            "text": "Hello world",
        },
    ]
    chunks = chunk_page_records(pages, chunk_size=50, chunk_overlap=5)
    assert len(chunks) == 1
    assert chunks[0]["page_number"] == 2
    assert chunks[0]["text"] == "Hello world"
