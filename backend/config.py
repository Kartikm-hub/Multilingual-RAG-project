"""
Central configuration for the Multilingual RAG project.

All paths are built from PROJECT_ROOT so the project works on any machine
as long as you run commands from the project root (or import this module).
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Project paths (pathlib keeps Windows/Linux path handling consistent)
# ---------------------------------------------------------------------------

# backend/config.py -> parents[1] is the project root
PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]

# Raw PDF directories (place downloaded documents here)
HINDI_DOCS_DIR: Path = PROJECT_ROOT / "data" / "raw" / "hindi"
ENGLISH_DOCS_DIR: Path = PROJECT_ROOT / "data" / "raw" / "english"

# Intermediate / evaluation data
PROCESSED_DOCS_DIR: Path = PROJECT_ROOT / "data" / "processed"
EVALUATION_DATA_DIR: Path = PROJECT_ROOT / "data" / "evaluation"

# Optional local model cache directory (used in later days)
MODELS_DIR: Path = PROJECT_ROOT / "models"

# ---------------------------------------------------------------------------
# Embedding model (installed now; used from Day 2 onward)
# ---------------------------------------------------------------------------

# Multilingual Sentence Transformer that supports Hindi and English
EMBEDDING_MODEL_NAME: str = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

# ---------------------------------------------------------------------------
# Text chunking defaults (character-based for Day 1)
# ---------------------------------------------------------------------------

# Approximate number of characters per chunk
DEFAULT_CHUNK_SIZE: int = 500

# Number of overlapping characters between consecutive chunks
DEFAULT_CHUNK_OVERLAP: int = 50

# ---------------------------------------------------------------------------
# Language codes used throughout the project
# ---------------------------------------------------------------------------

LANGUAGE_HINDI: str = "hi"
LANGUAGE_ENGLISH: str = "en"
