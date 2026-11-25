import json
import re
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from fastapi import UploadFile, HTTPException

from backend.document_loader import load_pdf
from backend.chunking import chunk_page_records
from src.retriever import MODEL_NAME


ROOT = Path(__file__).resolve().parent.parent

HINDI_DIR = ROOT / "data" / "raw" / "hindi"
ENGLISH_DIR = ROOT / "data" / "raw" / "english"
PROCESSED_DIR = ROOT / "data" / "processed"
INDEX_DIR = ROOT / "data" / "index"

INDEX_PATH = INDEX_DIR / "faiss.index"
METADATA_PATH = INDEX_DIR / "chunks.json"

MAX_FILE_SIZE = 20 * 1024 * 1024

_model = None


def get_model():
    global _model

    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)

    return _model


def rebuild_index():
    chunks = []

    for file in sorted(PROCESSED_DIR.glob("*.json")):
        with file.open("r", encoding="utf-8") as f:
            chunks.extend(json.load(f))

    chunks = [
        chunk for chunk in chunks
        if chunk.get("text", "").strip()
    ]

    if not chunks:
        raise ValueError(
            "Cannot build an empty index. At least one document is required."
        )

    model = get_model()

    embeddings = model.encode(
        [chunk["text"] for chunk in chunks],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    embeddings = np.asarray(embeddings, dtype=np.float32)

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    faiss.write_index(index, str(INDEX_PATH))

    with METADATA_PATH.open("w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)

    return chunks


def refresh_retriever():
    from backend.main import rag_service

    # Reuse the existing embedding model instead of loading it again.
    from src.retriever import Retriever

    retriever = Retriever.__new__(Retriever)
    retriever.index = faiss.read_index(str(INDEX_PATH))

    with METADATA_PATH.open("r", encoding="utf-8") as f:
        retriever.chunks = json.load(f)

    retriever.model = get_model()

    rag_service.retriever = retriever


async def upload_document(file: UploadFile, language: str):
    language = language.lower().strip()

    if language not in ("hi", "en"):
        raise HTTPException(
            status_code=400,
            detail="Select Hindi or English."
        )

    filename = Path(file.filename or "").name

    if not filename or not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    if not re.fullmatch(r"[\w .()-]+\.pdf", filename, re.IGNORECASE):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF filename."
        )

    content = await file.read()

    if not content or len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="PDF must be non-empty and smaller than 20 MB."
        )

    folder = HINDI_DIR if language == "hi" else ENGLISH_DIR
    folder.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    pdf_path = folder / filename
    processed_path = PROCESSED_DIR / f"{language}_{filename}.json"

    if pdf_path.exists():
        raise HTTPException(
            status_code=409,
            detail="A document with this filename already exists."
        )

    try:
        pdf_path.write_bytes(content)

        pages = load_pdf(pdf_path, language=language)
        chunks = chunk_page_records(pages)

        if not chunks:
            raise ValueError("No extractable text found in this PDF.")

        processed_path.write_text(
            json.dumps(chunks, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        rebuild_index()
        refresh_retriever()

        return {
            "success": True,
            "message": "PDF uploaded and indexed successfully.",
            "filename": filename,
            "chunks": len(chunks)
        }

    except Exception as error:
        pdf_path.unlink(missing_ok=True)
        processed_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


def delete_document(filename: str):
    filename = Path(filename).name

    matches = []

    for folder in (HINDI_DIR, ENGLISH_DIR):
        path = folder / filename

        if path.exists() and path.is_file():
            matches.append(path)

    if not matches:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    if len(matches) > 1:
        raise HTTPException(
            status_code=409,
            detail="Duplicate filenames exist."
        )

    pdf_path = matches[0]

    # Save backups in case rebuilding fails
    backup_pdf = pdf_path.read_bytes()

    processed_backups = {}
    updated_files = {}

    for file in PROCESSED_DIR.glob("*.json"):
        original = file.read_bytes()
        processed_backups[file] = original

        chunks = json.loads(original.decode("utf-8"))

        remaining = [
            chunk for chunk in chunks
            if chunk.get("document_name") != filename
        ]

        if len(remaining) != len(chunks):
            updated_files[file] = remaining

    if not updated_files:
        raise HTTPException(
            status_code=404,
            detail="No indexed chunks found for this document."
        )

    # Preserve existing index files
    index_backup = INDEX_PATH.read_bytes()
    metadata_backup = METADATA_PATH.read_bytes()

    try:
        # Remove the PDF
        pdf_path.unlink()

        # Update processed files
        for file, chunks in updated_files.items():
            file.write_text(
                json.dumps(chunks, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )

        # Rebuild FAISS index
        rebuild_index()

        # Refresh the running retriever
        refresh_retriever()

        return {
            "success": True,
            "message": "Document deleted successfully.",
            "filename": filename
        }

    except Exception as error:

        # Restore PDF
        pdf_path.write_bytes(backup_pdf)

        # Restore processed files
        for file, content in processed_backups.items():
            file.write_bytes(content)

        # Restore previous FAISS index and metadata
        INDEX_PATH.write_bytes(index_backup)
        METADATA_PATH.write_bytes(metadata_backup)

        refresh_retriever()

        raise HTTPException(
            status_code=500,
            detail=f"Deletion failed: {error}"
        )