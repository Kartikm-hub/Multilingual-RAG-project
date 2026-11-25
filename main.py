"""
Project entry helper.

Day 1 processing lives in:
    python scripts/process_documents.py

This file remains a small status check for document folders.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
HINDI_DIR = PROJECT_ROOT / "data" / "raw" / "hindi"
ENGLISH_DIR = PROJECT_ROOT / "data" / "raw" / "english"


def count_pdfs(directory: Path) -> int:
    if not directory.exists():
        return 0
    return len(list(directory.glob("*.pdf")))


def main() -> None:
    print("=" * 64)
    print("Multilingual RAG System for Cross-Lingual Question Answering")
    print("Day 1 - Document folder status")
    print("=" * 64)
    print(f"Hindi PDFs:   {count_pdfs(HINDI_DIR)}  ({HINDI_DIR})")
    print(f"English PDFs: {count_pdfs(ENGLISH_DIR)}  ({ENGLISH_DIR})")
    print()
    print("Run the Day 1 pipeline:")
    print("  python scripts/process_documents.py")
    print()
    print("Optional synthetic samples (for practice only):")
    print("  python scripts/create_sample_pdfs.py")
    print()
    print("Run tests:")
    print("  pytest -q")
    print("=" * 64)


if __name__ == "__main__":
    main()
