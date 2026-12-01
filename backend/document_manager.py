import json
import re
from pathlib import Path
from threading import Lock

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from fastapi import UploadFile, HTTPException
from starlette.concurrency import run_in_threadpool

from backend.document_loader import DocumentLoadError, load_pdf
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
_mutation_lock = Lock()


def get_model():
    global _model

    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)

    return _model


def read_indexed_pdf_pages(filename):
    if filename != Path(filename).name or Path(filename).suffix.lower() != ".pdf":
        raise ValueError("Invalid PDF filename.")

    matches = [
        (folder / filename, language)
        for folder, language in ((HINDI_DIR, "hi"), (ENGLISH_DIR, "en"))
        if (folder / filename).is_file()
    ]
    if not matches:
        raise FileNotFoundError(f"Original PDF unavailable for {filename}.")
    if len(matches) > 1:
        raise ValueError(f"Multiple PDFs are named {filename}. Use unique filenames for verification.")

    path, language = matches[0]
    try:
        return {page["page_number"]: page for page in load_pdf(path, language)}
    except DocumentLoadError as error:
        raise ValueError(f"Unable to read text from {filename}.") from error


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
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        INDEX_PATH.unlink(missing_ok=True)
        METADATA_PATH.write_text("[]\n", encoding="utf-8")
        return []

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
    from backend import main

    # Reuse the existing embedding model instead of loading it again.
    from src.retriever import Retriever

    if not INDEX_PATH.is_file():
        main.rag_service.retriever = None
        main.startup_error = None
        return

    retriever = Retriever.__new__(Retriever)
    retriever.index = faiss.read_index(str(INDEX_PATH))

    with METADATA_PATH.open("r", encoding="utf-8") as f:
        retriever.chunks = json.load(f)

    retriever.model = get_model()

    main.rag_service.retriever = retriever
    main.startup_error = None


def save_backups(paths):
    return {path: path.read_bytes() if path.is_file() else None for path in paths}


def restore_backups(backups):
    for path, contents in backups.items():
        if contents is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(contents)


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

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content or len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="PDF must be non-empty and up to 20 MB."
        )

    return await run_in_threadpool(save_document, filename, language, content)


def save_document(filename, language, content):
    with _mutation_lock:
        return _save_document(filename, language, content)


def _save_document(filename, language, content):
    folder = HINDI_DIR if language == "hi" else ENGLISH_DIR
    folder.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    pdf_path = folder / filename
    processed_path = PROCESSED_DIR / f"{language}_{filename}.json"

    if any((directory / filename).exists() for directory in (HINDI_DIR, ENGLISH_DIR)):
        raise HTTPException(
            status_code=409,
            detail="A document with this filename already exists."
        )

    backups = save_backups((pdf_path, processed_path, INDEX_PATH, METADATA_PATH))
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
        restore_backups(backups)

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


def delete_document(filename: str):
    with _mutation_lock:
        return _delete_document(filename)


def _delete_document(filename: str):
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

    updated_files = {}

    for file in PROCESSED_DIR.glob("*.json"):
        chunks = json.loads(file.read_text(encoding="utf-8"))

        remaining = [
            chunk for chunk in chunks
            if chunk.get("document_name") != filename
        ]

        if len(remaining) != len(chunks):
            updated_files[file] = remaining

    backups = save_backups((pdf_path, INDEX_PATH, METADATA_PATH, *updated_files))
    try:
        # Remove the PDF
        pdf_path.unlink()

        # Update processed files
        for file, chunks in updated_files.items():
            file.write_text(
                json.dumps(chunks, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )

        metadata = json.loads(backups[METADATA_PATH] or b"[]")
        if updated_files or any(chunk.get("document_name") == filename for chunk in metadata):
            rebuild_index()
            refresh_retriever()

        return {
            "success": True,
            "message": "Document deleted successfully.",
            "filename": filename
        }

    except Exception as error:

        restore_backups(backups)

        raise HTTPException(
            status_code=500,
            detail=f"Deletion failed: {error}"
        )
