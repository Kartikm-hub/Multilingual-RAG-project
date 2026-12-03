from fastapi import UploadFile, File, Form, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from backend.calculations import calculate_answer

from backend.document_manager import (
    upload_document,
    delete_document,
)

from pathlib import Path
from collections import Counter
from contextlib import asynccontextmanager

from backend.schemas import (
    QuestionResponse,
    SearchRequest,
    SearchResponse,
    SummarizeRequest,
    SummarizeResponse,
    SuggestedQuestionsRequest,
    SuggestedQuestionsResponse,
)
from backend.rag_service import RAGService, get_evidence_verifier, resolve_answer_page
from src.evidence_gate import PASSAGE_LIMIT
from src.local_mt5 import local_model_files_exist
from src.local_translation import answer_in_language
from src.utils.language import detect_language, split_answer_language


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
        "local_generation_configured": local_model_files_exist(),
    }


@app.post("/ask", response_model=QuestionResponse)
def ask_question(request: SearchRequest):
    if startup_error or rag_service.retriever is None:
        raise HTTPException(
            status_code=503,
            detail="RAG system is not available."
        )

    if not request.question.strip():
        raise HTTPException(status_code=422, detail="Question cannot be empty.")

    try:
        return rag_service.ask(
            question=request.question,
            top_k=request.top_k,
            evidence_language=request.evidence_language,
            document_filter=request.document_filter,
            answer_language=request.answer_language,
        )
    except (ImportError, MemoryError, OSError, ValueError, RuntimeError) as error:
        print(f"Local question processing error: {error}")
        raise HTTPException(
            status_code=503, detail="The local answer pipeline is unavailable. Check the mT5 files and embedding cache."
        ) from error


@app.post("/search", response_model=SearchResponse, response_model_exclude_unset=True)
def search_documents(request: SearchRequest):
    if rag_service.retriever is None:
        raise HTTPException(status_code=503, detail="Upload a text-based PDF to initialize search.")
    verify = request.evidence_language is not None or request.answer_language is not None
    question, requested_language = split_answer_language(request.question.strip()) if verify else (request.question.strip(), None)
    question_language = request.evidence_language or detect_language(question)
    preferred_language = (
        request.answer_language if request.answer_language in {"en", "hi"} else requested_language or question_language
    )
    try:
        sources = rag_service.search(
            question, max(PASSAGE_LIMIT, request.top_k) if verify else request.top_k, request.document_filter,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not verify:
        return {"sources": sources}
    if not sources:
        return {"sources": [], "evidence_supported": False, "answer_language": preferred_language}
    try:
        calculation = calculate_answer(question, sources, preferred_language)
        if calculation is not None:
            answer, references = calculation
            citations = [resolve_answer_page(source, quote) for source, quote in references]
            if answer and citations and all(citations):
                localized = answer_in_language(answer, preferred_language)
                return {
                    "answer": localized,
                    "answer_language": preferred_language,
                    "translation_unavailable": detect_language(localized) != preferred_language,
                    "sources": citations,
                    "evidence_supported": True,
                }
            return {"sources": sources[:request.top_k], "evidence_supported": False,
                    "answer_language": preferred_language}
        verifier = get_evidence_verifier()
        accepted = verifier.verify(question, sources, question_language)
        # The same fact may appear in a second PDF in the requested language.
        answer_pool = accepted if any(detect_language(source["text"]) == preferred_language for source in accepted) else sources
        selected = verifier.short_answer(
            question, answer_pool, question_language,
            require_support=answer_pool is sources, answer_language=preferred_language,
        )
        if selected:
            answer, source = selected
            citation = resolve_answer_page(source, answer)
            if citation:
                localized = answer_in_language(answer, preferred_language)
                return {
                    "answer": localized,
                    "answer_language": preferred_language,
                    "translation_unavailable": any(char.isalpha() for char in localized)
                    and detect_language(localized) != preferred_language,
                    "sources": [citation, *(other for other in accepted if other is not source)][:request.top_k],
                    "evidence_supported": True,
                }
    except (OSError, ValueError, RuntimeError) as error:
        raise HTTPException(status_code=503, detail="The local evidence verifier is unavailable. Check the model cache.") from error
    return {"sources": (accepted or sources)[:request.top_k], "evidence_supported": bool(accepted),
            "answer_language": preferred_language}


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
    language: str = Form("auto")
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
    """Extract passages for a summary of an indexed PDF."""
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


@app.post("/suggest-questions", response_model=SuggestedQuestionsResponse)
def suggest_doc_questions(request: SuggestedQuestionsRequest):
    """Suggest questions about pages in an indexed PDF."""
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
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except Exception as err:
        print(f"Question suggestion error: {err}")
        raise HTTPException(status_code=500, detail=f"Suggested questions generation failed: {err}")


if WEBSITE.is_dir():
    app.mount("/", StaticFiles(directory=WEBSITE, html=True), name="website")
