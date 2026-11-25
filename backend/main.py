from fastapi import UploadFile, File, Form, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.document_manager import (
    upload_document,
    delete_document
)

import json
from pathlib import Path
from collections import Counter
from contextlib import asynccontextmanager

from backend.schemas import (
    QuestionRequest,
    QuestionResponse,
    SummarizeRequest,
    SummarizeResponse,
    CompareRequest,
    CompareResponse,
    SuggestedQuestionsRequest,
    SuggestedQuestionsResponse,
)
from backend.rag_service import RAGService


PROJECT_ROOT = Path(__file__).resolve().parent.parent

rag_service = RAGService()
startup_error = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global startup_error

    try:
        rag_service.initialize()
        startup_error = None
    except Exception as error:
        startup_error = str(error)
        print(f"RAG initialization failed: {error}")

    yield


app = FastAPI(
    title="Multilingual RAG API",
    description="Cross-Language Document Question Answering",
    version="1.1.0",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def home():
    return {
        "message": "Multilingual RAG API is running!"
    }


@app.get("/health")
def health_check():
    if startup_error:
        raise HTTPException(
            status_code=503,
            detail=f"RAG system initialization failed: {startup_error}"
        )

    return {
        "status": "healthy",
        "rag_initialized": rag_service.retriever is not None
    }


@app.post("/ask", response_model=QuestionResponse)
def ask_question(request: QuestionRequest):
    if startup_error or rag_service.retriever is None:
        raise HTTPException(
            status_code=503,
            detail="RAG system is not available."
        )

    try:
        result = rag_service.ask(
            question=request.question,
            top_k=request.top_k,
            response_language=request.response_language,
            document_filter=request.document_filter
        )

        return {
            "success": True,
            "answer": result["answer"],
            "sources": result["sources"]
        }

    except Exception as error:
        print(f"Question processing error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to process your question. Please try again."
        )


@app.get("/documents")
def get_documents():
    hindi_folder = PROJECT_ROOT / "data" / "raw" / "hindi"
    english_folder = PROJECT_ROOT / "data" / "raw" / "english"
    chunks_path = PROJECT_ROOT / "data" / "index" / "chunks.json"

    try:
        with chunks_path.open("r", encoding="utf-8") as file:
            chunks = json.load(file)

    except (FileNotFoundError, json.JSONDecodeError):
        chunks = []

    chunk_counts = Counter(
        chunk.get("document_name", "Unknown")
        for chunk in chunks
    )

    documents = []

    folders = [
        (hindi_folder, "Hindi", "hi"),
        (english_folder, "English", "en")
    ]

    for folder, language, language_code in folders:
        if not folder.exists():
            continue

        for file in folder.glob("*.pdf"):
            documents.append({
                "name": file.name,
                "language": language,
                "language_code": language_code,
                "size_bytes": file.stat().st_size,
                "indexed": file.name in chunk_counts,
                "chunks": chunk_counts.get(file.name, 0)
            })

    return {
        "total_documents": len(documents),
        "indexed_documents": sum(
            1 for doc in documents if doc["indexed"]
        ),
        "total_chunks": len(chunks),
        "documents": documents
    }


@app.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    language: str = Form(...)
):
    return await upload_document(file, language)


@app.delete("/documents/{filename}")
def remove_document(filename: str):
    return delete_document(filename)


@app.get("/documents/{filename}/raw")
def get_raw_pdf(filename: str):
    """Serve the raw PDF file for in-browser viewing and citation verification."""
    clean_name = Path(filename).name
    hindi_file = PROJECT_ROOT / "data" / "raw" / "hindi" / clean_name
    english_file = PROJECT_ROOT / "data" / "raw" / "english" / clean_name

    target_file = None
    if hindi_file.exists():
        target_file = hindi_file
    elif english_file.exists():
        target_file = english_file

    if not target_file or not target_file.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"PDF document '{clean_name}' was not found in storage."
        )

    return FileResponse(
        target_file,
        media_type="application/pdf",
        filename=clean_name
    )


@app.post("/summarize", response_model=SummarizeResponse)
def summarize_doc(request: SummarizeRequest):
    """Generate a structured summary for a specific uploaded document."""
    try:
        return rag_service.summarize_document(
            filename=request.filename,
            summary_type=request.summary_type,
            language=request.language
        )
    except ValueError as val_err:
        raise HTTPException(status_code=404, detail=str(val_err))
    except Exception as err:
        print(f"Summarization error: {err}")
        raise HTTPException(status_code=500, detail=f"Summarization failed: {err}")


@app.post("/compare", response_model=CompareResponse)
def compare_docs(request: CompareRequest):
    """Generate a cross-document comparative analysis across multiple PDFs."""
    try:
        return rag_service.compare_documents(
            filenames=request.filenames,
            aspect=request.aspect,
            language=request.language
        )
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
    except Exception as err:
        print(f"Comparison error: {err}")
        raise HTTPException(status_code=500, detail=f"Comparison failed: {err}")


@app.post("/suggest-questions", response_model=SuggestedQuestionsResponse)
def suggest_doc_questions(request: SuggestedQuestionsRequest):
    """Generate content-grounded research questions for a document."""
    try:
        questions = rag_service.suggest_questions(
            filename=request.filename,
            language=request.language
        )
        return {
            "success": True,
            "filename": request.filename,
            "language": request.language,
            "questions": questions
        }
    except Exception as err:
        print(f"Question suggestion error: {err}")
        raise HTTPException(status_code=500, detail=f"Suggested questions generation failed: {err}")
