"""
Simple character-based text chunking.

Day 1 approach: split page text by character count with optional overlap.
This is easy to explain in a college presentation. Limitations are noted
in the README (e.g. may cut words/sentences mid-way).
"""

from __future__ import annotations

from typing import Any

from backend.config import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """
    Split a single string into overlapping character chunks.

    Args:
        text: Input text to split.
        chunk_size: Maximum characters per chunk.
        chunk_overlap: Characters shared between consecutive chunks.
                       Helps keep context across chunk boundaries.

    Returns:
        List of text chunks. Empty list if text is empty/whitespace.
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

    # Short text fits in one chunk — no splitting needed
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    step = chunk_size - chunk_overlap

    while start < len(cleaned):
        end = start + chunk_size
        chunk = cleaned[start:end]
        chunks.append(chunk)

        if end >= len(cleaned):
            break

        start += step

    return chunks


def chunk_page_records(
    page_records: list[dict[str, Any]],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict[str, Any]]:
    """
    Convert page records into chunk records with stable metadata.

    Each output chunk preserves:
      - document_name
      - page_number
      - language
      - chunk_id (unique within this run)
      - text

    Empty pages produce no chunks (but are not treated as fatal errors).
    """
    chunk_records: list[dict[str, Any]] = []
    chunk_counter = 0

    for page in page_records:
        document_name = page.get("document_name", "unknown")
        page_number = page.get("page_number", 0)
        language = page.get("language", "en")
        text = page.get("text", "")

        pieces = chunk_text(
            text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

        for piece in pieces:
            chunk_counter += 1
            # Example id: renewable_energy.pdf_p3_c001
            chunk_id = f"{document_name}_p{page_number}_c{chunk_counter:03d}"

            chunk_records.append(
                {
                    "chunk_id": chunk_id,
                    "document_name": document_name,
                    "page_number": page_number,
                    "language": language,
                    "text": piece,
                }
            )

    return chunk_records
