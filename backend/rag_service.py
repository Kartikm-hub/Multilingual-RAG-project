import re
from functools import cache
from threading import Lock

from backend import document_manager
from src.evidence_gate import LocalEvidenceVerifier, PASSAGE_LIMIT
from src.local_mt5 import load_local_answer_model, local_model_files_exist, passage_contains
from src.retriever import INDEX_PATH, Retriever


SUMMARY_FOCUS = {
    "short": (2, "main topic and purpose", "मुख्य विषय और उद्देश्य"),
    "detailed": (5, "main topic, purpose, key facts, and conclusions", "मुख्य विषय, उद्देश्य, प्रमुख तथ्य और निष्कर्ष"),
    "executive": (3, "decisions, recommendations, and next steps", "निर्णय, सुझाव और अगले कदम"),
    "key_findings": (3, "main findings, results, and key facts", "मुख्य निष्कर्ष, परिणाम और प्रमुख तथ्य"),
    "terminology": (3, "technical terms, definitions, and explanations", "तकनीकी शब्द, परिभाषाएँ और व्याख्याएँ"),
    "conclusion": (2, "conclusions and final recommendations", "निष्कर्ष और अंतिम सुझाव"),
}
DEVANAGARI = re.compile(r"[\u0900-\u097f]")
local_model_lock = Lock()


@cache
def get_evidence_verifier():
    return LocalEvidenceVerifier()


@cache
def get_local_answer_model():
    return load_local_answer_model()


def resolve_answer_page(source, answer):
    if not source.get("page_numbers"):
        return source
    # Older offline indexes can have chunks that span several PDF pages.
    try:
        pages = document_manager.read_indexed_pdf_pages(source["source"])
    except (FileNotFoundError, ValueError):
        return None
    for page_number in source["page_numbers"]:
        text = pages.get(page_number, {}).get("text", "")
        if passage_contains(text, answer):
            return {**source, "page": page_number, "text": text}
    return None


def format_passages(passages, language):
    label = "पृष्ठ" if language == "hi" else "Page"
    return "\n\n".join(f"{label} {source['page']}\n{source['text']}" for source in passages)


class RAGService:
    def __init__(self):
        self.retriever = None

    def initialize(self):
        self.retriever = None
        if not INDEX_PATH.is_file():
            return
        print("\nInitializing Multilingual RAG System...")
        self.retriever = Retriever(model=document_manager.get_model())
        print("Multilingual RAG System is ready!")

    def search(self, question, top_k=3, document_filter=None):
        retriever = self.retriever
        if retriever is None:
            raise RuntimeError("RAG system is not initialized.")
        sources = retriever.search(
            question, top_k=top_k,
            include_sources=set(document_filter) if document_filter else None,
        )
        return [{**source, "score": round(source["score"], 4)} for source in sources]

    def ask(self, question, top_k=3, evidence_language=None, document_filter=None):
        if not local_model_files_exist():
            raise RuntimeError("Install the local mT5 model files to use this mode.")
        language = evidence_language or ("hi" if DEVANAGARI.search(question) else "en")
        sources = self.search(question, PASSAGE_LIMIT, document_filter)
        accepted = get_evidence_verifier().verify(question, sources, language) if sources else []
        if accepted:
            source = accepted[0]
            with local_model_lock:
                answer = get_local_answer_model().answer(question, source["text"])
            if answer:
                cited_source = resolve_answer_page(source, answer)
                if cited_source:
                    return {"success": True, "answered": True, "answer": answer, "sources": [cited_source]}

        message = (
            "मिले हुए अंशों से भरोसेमंद उत्तर नहीं मिला।"
            if language == "hi" else "I couldn't find a supported short answer in the retrieved passages."
        )
        return {"success": True, "answered": False, "answer": message, "sources": (accepted or sources)[:top_k]}

    def analysis_passages(self, filename, focus, limit):
        retriever = self.retriever
        if retriever is None:
            raise ValueError("Index a PDF before running document analysis.")
        sources = retriever.search(focus, top_k=limit, distinct_pages=True, include_sources={filename})
        if not sources:
            raise ValueError(f"No indexed text found in '{filename}'.")
        if any(source.get("page_numbers") for source in sources):
            try:
                pages = document_manager.read_indexed_pdf_pages(filename)
            except FileNotFoundError as error:
                raise ValueError(str(error)) from error
            for source in sources:
                if source.get("page_numbers"):
                    source["text"] = pages.get(source["page"], {}).get("text", "")[:500]
            sources = [source for source in sources if source["text"].strip()]
            if not sources:
                raise ValueError(f"No readable pages found in '{filename}'.")
        return sources

    def summarize_document(self, filename, summary_type="detailed", language="en"):
        limit, focus_en, focus_hi = SUMMARY_FOCUS.get(summary_type, SUMMARY_FOCUS["detailed"])
        passages = self.analysis_passages(filename, focus_hi if language == "hi" else focus_en, limit)
        return {
            "success": True,
            "filename": filename,
            "summary_type": summary_type,
            "language": language,
            "summary": format_passages(passages, language),
            "chunks_used": len(passages),
        }

    def compare_documents(self, filenames, aspect=None, language="en"):
        filenames = list(dict.fromkeys(filenames))
        if len(filenames) < 2:
            raise ValueError("Choose at least two different PDFs.")
        _, focus_en, focus_hi = SUMMARY_FOCUS["detailed"]
        focus = (aspect or "").strip() or (focus_hi if language == "hi" else focus_en)
        sections = []
        supporting_sources = []
        for filename in filenames:
            passages = self.analysis_passages(filename, focus, limit=2)
            sections.append(f"{filename}\n\n{format_passages(passages, language)}")
            supporting_sources.extend(passages)
        return {
            "success": True,
            "filenames": filenames,
            "language": language,
            "comparison": "\n\n".join(sections),
            "supporting_sources": supporting_sources,
        }

    def suggest_questions(self, filename, language="auto"):
        _, focus, _ = SUMMARY_FOCUS["detailed"]
        passages = self.analysis_passages(filename, focus, limit=4)
        templates = (
            ["What is the main point on page {page} of {filename}?",
             "What facts or examples are given on page {page} of {filename}?"],
            ["{filename} के पृष्ठ {page} का मुख्य विषय क्या है?",
             "{filename} के पृष्ठ {page} पर कौन से तथ्य या उदाहरण दिए गए हैं?"],
        )
        questions = []
        for source in passages:
            hindi = language == "hi" or (language == "auto" and DEVANAGARI.search(source["text"]))
            prompt, follow_up = templates[1 if hindi else 0]
            questions.append(prompt.format(page=source["page"], filename=filename))
            if len(passages) == 1:
                questions.append(follow_up.format(page=source["page"], filename=filename))
        return questions
