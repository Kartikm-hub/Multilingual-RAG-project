"""
Day 1 end-to-end document processing script.

Run from the project root:

    .\\.venv\\Scripts\\Activate.ps1
    python scripts/process_documents.py

Pipeline:
  1. Discover PDFs in data/raw/hindi and data/raw/english
  2. Extract pages (PyMuPDF)
  3. Clean text (Unicode-safe)
  4. Chunk with source metadata
  5. Save UTF-8 JSON under data/processed/
  6. Print a summary and a small preview
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow "python scripts/process_documents.py" from project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ingestion.pdf_loader import DocumentLoadError, load_pdf
from src.processing.chunker import chunk_pages


HINDI_DIR = PROJECT_ROOT / "data" / "raw" / "hindi"
ENGLISH_DIR = PROJECT_ROOT / "data" / "raw" / "english"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

PREVIEW_CHARS = 280


def discover_pdfs() -> list[tuple[Path, str]]:
    """Return (pdf_path, language) pairs from the raw folders."""
    found: list[tuple[Path, str]] = []

    for directory, language in ((HINDI_DIR, "hi"), (ENGLISH_DIR, "en")):
        if not directory.exists():
            print(f"Warning: missing directory {directory}")
            continue
        for pdf_path in sorted(directory.glob("*.pdf")):
            found.append((pdf_path, language))

    return found


def save_chunks(document_id: str, chunks: list[dict]) -> Path:
    """Write chunk list as UTF-8 JSON (Hindi stays readable)."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    output_path = PROCESSED_DIR / f"{document_id}_chunks.json"
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(chunks, handle, ensure_ascii=False, indent=2)
    return output_path


def _safe_console(text: str) -> str:
    """Avoid Windows cp1252 crashes when printing Hindi to some terminals."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    return text.encode(encoding, errors="replace").decode(encoding, errors="replace")


def preview_text(label: str, text: str) -> None:
    snippet = (text or "").replace("\n", " ")
    if len(snippet) > PREVIEW_CHARS:
        snippet = snippet[:PREVIEW_CHARS] + "..."
    message = f"  {label}: {snippet if snippet else '[empty]'}"
    print(_safe_console(message))


def process_one(pdf_path: Path, language: str, doc_index: int) -> dict:
    """
    Process a single PDF. Returns a small result summary dict.
    Raises DocumentLoadError / ValueError on failure (caller catches).
    """
    document_id = f"doc_{doc_index:03d}"
    pages = load_pdf(pdf_path, language=language, document_id=document_id)
    chunks = chunk_pages(pages)
    output_path = save_chunks(document_id, chunks)

    non_empty_pages = sum(1 for p in pages if p["text"].strip())

    return {
        "document_id": document_id,
        "document_name": pdf_path.name,
        "language": language,
        "pages": len(pages),
        "non_empty_pages": non_empty_pages,
        "chunks": len(chunks),
        "output": str(output_path),
        "first_page_text": pages[0]["text"] if pages else "",
        "first_chunk": chunks[0] if chunks else None,
    }


def main() -> int:
    print("=" * 64)
    print("Multilingual RAG - Day 1 Document Processing")
    print("=" * 64)
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Hindi dir:    {HINDI_DIR}")
    print(f"English dir:  {ENGLISH_DIR}")
    print()

    pdfs = discover_pdfs()
    if not pdfs:
        print("No PDF files found.")
        print("Add files to:")
        print(f"  {HINDI_DIR}")
        print(f"  {ENGLISH_DIR}")
        print("Then re-run this script.")
        print()
        print("Tip: unit tests still work without real PDFs:")
        print("  pytest -q")
        return 0

    print(f"Found {len(pdfs)} PDF(s). Processing...\n")

    successes: list[dict] = []
    failures: list[str] = []
    textless: list[str] = []

    for index, (pdf_path, language) in enumerate(pdfs, start=1):
        print(f"[{index}/{len(pdfs)}] {pdf_path.name} (language={language})")
        try:
            result = process_one(pdf_path, language, doc_index=index)
        except DocumentLoadError as exc:
            message = str(exc)
            failures.append(f"{pdf_path.name}: {message}")
            if "no extractable text" in message.lower():
                textless.append(pdf_path.name)
            print(f"  FAILED: {message}\n")
            continue
        except Exception as exc:  # noqa: BLE001 - keep pipeline going
            failures.append(f"{pdf_path.name}: {exc}")
            print(f"  FAILED: {exc}\n")
            continue

        successes.append(result)
        print(
            f"  OK: pages={result['pages']} "
            f"(non-empty={result['non_empty_pages']}), "
            f"chunks={result['chunks']}"
        )
        print(f"  Saved: {result['output']}")
        preview_text("Page 1 preview", result["first_page_text"])
        if result["first_chunk"]:
            chunk = result["first_chunk"]
            preview_text(
                f"Chunk preview ({chunk['chunk_id']}, pages={chunk['page_numbers']})",
                chunk["text"],
            )
        print()

    print("-" * 64)
    print("SUMMARY")
    print(f"  Processed successfully: {len(successes)}")
    print(f"  Failed:                 {len(failures)}")
    print(f"  No extractable text:    {len(textless)}")
    if successes:
        total_chunks = sum(item["chunks"] for item in successes)
        print(f"  Total chunks written:   {total_chunks}")
        print(f"  Output folder:          {PROCESSED_DIR}")
    if failures:
        print("\nFailures:")
        for item in failures:
            print(f"  - {item}")
    print("=" * 64)
    return 0 if successes or not pdfs else 1


if __name__ == "__main__":
    raise SystemExit(main())
