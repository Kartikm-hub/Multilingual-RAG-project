from fastapi import UploadFile, File, Form, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.document_manager import (
    upload_document,
    delete_document,
    read_indexed_pdf_pages,
)

from pathlib import Path
from collections import Counter
from contextlib import asynccontextmanager
from functools import cache

from backend.schemas import (
    QuestionRequest,
    QuestionResponse,
    SearchRequest,
    SearchResponse,
    SummarizeRequest,
    SummarizeResponse,
    CompareRequest,
    CompareResponse,
    SuggestedQuestionsRequest,
    SuggestedQuestionsResponse,
    InvoiceVerificationRequest,
)
from backend.invoice_verification import indexed_pdf_pages, verify_invoice
from backend.rag_service import RAGService
from src.evidence_gate import LocalEvidenceVerifier, PASSAGE_LIMIT
from src.generator import gemini_client, groq_client


PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEBSITE = PROJECT_ROOT / "frontend" / "dist"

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
    if (WEBSITE / "index.html").is_file():
        return FileResponse(WEBSITE / "index.html", headers={"Cache-Control": "no-cache"})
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
        "status": "healthy" if rag_service.retriever is not None else "awaiting_documents",
        "rag_initialized": rag_service.retriever is not None,
        "generation_configured": groq_client is not None or gemini_client is not None,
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


@cache
def get_evidence_verifier():
    return LocalEvidenceVerifier()


@app.post("/search", response_model=SearchResponse, response_model_exclude_unset=True)
def search_documents(request: SearchRequest):
    if rag_service.retriever is None:
        raise HTTPException(status_code=503, detail="Upload a text-based PDF to initialize search.")
    try:
        sources = rag_service.search(
            request.question, PASSAGE_LIMIT if request.evidence_language else request.top_k, request.document_filter,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if request.evidence_language is None:
        return {"sources": sources}
    try:
        accepted = get_evidence_verifier().verify(request.question, sources, request.evidence_language) if sources else []
    except (OSError, ValueError, RuntimeError) as error:
        raise HTTPException(status_code=503, detail="The local evidence verifier is unavailable. Check the model cache.") from error
    return {"sources": accepted or sources, "evidence_supported": bool(accepted)}


@app.get("/documents")
def get_documents():
    hindi_folder = PROJECT_ROOT / "data" / "raw" / "hindi"
    english_folder = PROJECT_ROOT / "data" / "raw" / "english"
    retriever = rag_service.retriever
    chunks = retriever.chunks if retriever is not None else []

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
        filename=clean_name,
        content_disposition_type="inline",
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


@app.post("/verify-invoice")
def check_invoice(request: InvoiceVerificationRequest):
    retriever = rag_service.retriever
    if retriever is None:
        raise HTTPException(status_code=503, detail="Upload an invoice PDF to initialize the index.")

    if not any(chunk.get("document_name") == request.filename for chunk in retriever.chunks):
        raise HTTPException(status_code=404, detail="Choose an indexed invoice PDF.")

    try:
        return verify_invoice(
            request.filename,
            cache(read_indexed_pdf_pages),
            retriever.search,
            indexed_pages=indexed_pdf_pages(retriever.chunks),
            page_budget=request.page_budget,
        )
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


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


if WEBSITE.is_dir():
    app.mount("/", StaticFiles(directory=WEBSITE, html=True), name="website")
