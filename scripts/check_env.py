"""
Quick environment sanity check for Day 1.

Usage (from project root, with .venv activated):
    python scripts/check_env.py
"""

from __future__ import annotations


def main() -> None:
    print("Checking Day 1 imports...")
    import pymupdf  # noqa: F401
    import faiss  # noqa: F401
    import pandas  # noqa: F401
    import streamlit  # noqa: F401
    from dotenv import load_dotenv  # noqa: F401

    print("  PyMuPDF, FAISS, pandas, streamlit, python-dotenv: OK")

    # sentence-transformers is heavy; only verify import availability
    import sentence_transformers  # noqa: F401

    print("  sentence-transformers: OK")
    print("Environment looks ready for Day 1.")


if __name__ == "__main__":
    main()
