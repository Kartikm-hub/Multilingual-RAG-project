"""
Character-based text chunking with light boundary awareness.

Defaults for this pipeline:
  - chunk size  ≈ 1000 characters
  - chunk overlap ≈ 150 characters

We prefer to end a chunk near a sentence or paragraph boundary when one
exists close to the target cut point. This is a simple heuristic, not a
full linguistic parser.
"""

from __future__ import annotations

from typing import Any

from src.utils.text_cleaner import clean_text

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 150

# Look back this many characters for a nicer cut (sentence/paragraph end)
_BOUNDARY_LOOKBACK = 120
_BOUNDARY_CHARS = set(".?!।\n")


def _find_soft_end(text: str, start: int, hard_end: int) -> int:
    """
    Prefer ending near punctuation or a newline instead of mid-word.

    Searches backward from hard_end within a small window. Falls back to
    hard_end when no good boundary is found.
    """
    if hard_end >= len(text):
        return len(text)

    window_start = max(start + 1, hard_end - _BOUNDARY_LOOKBACK)
    best = -1
    for index in range(hard_end - 1, window_start - 1, -1):
        if text[index] in _BOUNDARY_CHARS:
            best = index + 1
            break

    if best == -1:
        return hard_end

    # Avoid producing a tiny leftover piece on the next iteration
    if best - start < max(50, (hard_end - start) // 3):
        return hard_end

    return best


def _pages_for_span(
    start: int,
    end: int,
    page_spans: list[tuple[int, int, int]],
) -> list[int]:
    pages: list[int] = []
    for span_start, span_end, page_number in page_spans:
        if start < span_end and end > span_start:
            pages.append(page_number)
    return sorted(set(pages))


def _build_document_text(
    page_records: list[dict[str, Any]],
) -> tuple[str, list[tuple[int, int, int]], dict[str, Any]]:
    if not page_records:
        return "", [], {}

    first = page_records[0]
    shared = {
        "document_id": first.get("document_id", "doc_unknown"),
        "document_name": first.get("document_name", "unknown.pdf"),
        "language": first.get("language", "en"),
    }

    parts: list[str] = []
    page_spans: list[tuple[int, int, int]] = []
    cursor = 0

    for index, page in enumerate(page_records):
        cleaned = clean_text(page.get("text", ""))
        if not cleaned:
            continue

        if parts:
            separator = "\n\n"
            parts.append(separator)
            cursor += len(separator)

        start = cursor
        parts.append(cleaned)
        cursor += len(cleaned)
        page_spans.append((start, cursor, int(page.get("page_number", index + 1))))

    return "".join(parts), page_spans, shared


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[tuple[int, int, str]]:
    """
    Split text into overlapping character windows.

    Returns (start_index, end_index, chunk_text) tuples.
    Guarantees progress each loop so it cannot run forever.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer")
    if chunk_overlap < 0:
        raise ValueError("chunk_overlap cannot be negative")
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    cleaned = (text or "").strip()
    if not cleaned:
        return []

    if len(cleaned) <= chunk_size:
        return [(0, len(cleaned), cleaned)]

    results: list[tuple[int, int, str]] = []
    start = 0
    text_len = len(cleaned)
    min_step = max(1, chunk_size - chunk_overlap)

    while start < text_len:
        hard_end = min(start + chunk_size, text_len)
        end = _find_soft_end(cleaned, start, hard_end)
        piece = cleaned[start:end].strip()
        if piece:
            results.append((start, end, piece))

        if end >= text_len:
            break

        next_start = end - chunk_overlap
        # Always move forward by at least min_step from the previous start
        if next_start <= start:
            next_start = start + min_step
        start = next_start

    return results


def chunk_pages(
    page_records: list[dict[str, Any]],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict[str, Any]]:
    """
    Convert page records from ONE document into chunk records.

    Output fields (required by this pipeline):
      chunk_id, document_id, document_name, language,
      page_number, page_numbers, text

    page_numbers is a list of all source pages covered by the chunk.
    page_number is the first source page covered by the chunk.
    """
    if not page_records:
        return []

    document_ids = {p.get("document_id") for p in page_records}
    if len(document_ids) > 1:
        raise ValueError(
            "chunk_pages received pages from multiple documents. "
            "Process one PDF at a time."
        )

    full_text, page_spans, shared = _build_document_text(page_records)
    windows = chunk_text(full_text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    chunks: list[dict[str, Any]] = []

    for index, (start, end, piece) in enumerate(windows, start=1):
        pages = _pages_for_span(start, end, page_spans)
        if not pages and page_spans:
            pages = [page_spans[0][2]]
        page_number = pages[0] if pages else 1

        doc_id = shared["document_id"]
        chunk_id = f"{doc_id}_chunk_{index:03d}"
        chunks.append(
            {
                "chunk_id": chunk_id,
                "document_id": doc_id,
                "document_name": shared["document_name"],
                "language": shared["language"],
                "page_number": page_number,
                "page_numbers": pages if pages else [1],
                "text": piece,
            }
        )

    return chunks
