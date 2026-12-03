from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import numpy as np
import pytest
import requests
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from backend import document_manager, main, rag_service
from src.evidence_gate import LocalEvidenceVerifier
from tests.pdf_fixtures import make_text_pdf


APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"
LIBRARY_GUIDE = "Library Guide.pdf"
SHUTTLE_GUIDE = "Shuttle Guide.pdf"
BOOK_LIMIT = "Members may borrow up to 4 books."
LIBRARY_REFERENCE = "Library Reference: LIB-104"


class FixtureEmbeddingModel:
    def encode(self, texts, **kwargs):
        return np.ones((len(texts), 1), dtype=np.float32)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    demo = tmp_path / "demo"
    make_text_pdf(demo / LIBRARY_GUIDE, [f"{LIBRARY_REFERENCE}. {BOOK_LIMIT}"], font_path=None)
    make_text_pdf(demo / SHUTTLE_GUIDE, ["The campus shuttle leaves the main gate at 8:15 a.m."], font_path=None)
    index_dir = tmp_path / "data" / "index"
    index_path = index_dir / "faiss.index"
    for name, value in {
        "HINDI_DIR": tmp_path / "data" / "raw" / "hindi",
        "ENGLISH_DIR": tmp_path / "data" / "raw" / "english",
        "PROCESSED_DIR": tmp_path / "data" / "processed",
        "INDEX_DIR": index_dir,
        "INDEX_PATH": index_path,
        "METADATA_PATH": index_dir / "chunks.json",
        "get_model": FixtureEmbeddingModel,
    }.items():
        monkeypatch.setattr(document_manager, name, value)
    monkeypatch.setattr(rag_service, "INDEX_PATH", index_path)
    monkeypatch.setattr(main, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(main, "rag_service", rag_service.RAGService())

    with TestClient(main.app) as client:
        def in_process_request(method, url, *, timeout, **kwargs):
            response = client.request(method, urlsplit(url).path, **kwargs)
            return SimpleNamespace(ok=response.is_success, status_code=response.status_code, json=response.json)

        monkeypatch.setattr(requests, "request", in_process_request)
        yield client, demo


def upload(client, demo, name, language="en"):
    return client.post("/upload", files={"file": (name, (demo / name).read_bytes(), "application/pdf")},
                       data={"language": language})


def click(app, label):
    return next(button for button in app.button if button.label == label).click().run(timeout=30)


def upload_in_ui(app, demo, filenames):
    app.file_uploader[0].set_value([(name, (demo / name).read_bytes(), "application/pdf") for name in filenames])
    click(app, "Upload and index")
    assert not app.exception


def test_streamlit_upload_and_search(workspace):
    client, demo = workspace
    app = AppTest.from_file(str(APP)).run(timeout=30)
    assert not app.exception
    assert app.sidebar.radio[0].options == ["Documents", "Ask PDFs", "Document Analysis"]
    assert "/verify-invoice" not in client.get("/openapi.json").json()["paths"]
    assert "/compare" not in client.get("/openapi.json").json()["paths"]
    assert client.get("/health").json()["status"] == "awaiting_documents"
    upload_in_ui(app, demo, [LIBRARY_GUIDE, SHUTTLE_GUIDE])
    assert client.get("/documents").json()["indexed_documents"] == 2

    app.sidebar.radio[0].set_value("Ask PDFs").run()
    next(radio for radio in app.radio if radio.label == "Mode").set_value("Find passages").run()
    app.multiselect[0].set_value([LIBRARY_GUIDE])
    app.chat_input[0].set_value("How many books can members borrow?").run()
    assert not app.exception
    assert len(app.chat_message) == 2
    assert any(expander.label == f"{LIBRARY_GUIDE} · page 1" for expander in app.expander)
    assert all(SHUTTLE_GUIDE not in expander.label for expander in app.expander)


def test_streamlit_summarizes_and_suggests_questions(workspace):
    client, demo = workspace
    assert upload(client, demo, LIBRARY_GUIDE).status_code == 200
    assert upload(client, demo, SHUTTLE_GUIDE).status_code == 200
    app = AppTest.from_file(str(APP)).run(timeout=30)
    app.sidebar.radio[0].set_value("Document Analysis").run()
    click(app, "Summarize")
    assert not app.exception and not app.error
    assert any(BOOK_LIMIT in entry.value for entry in app.text)

    next(radio for radio in app.radio if radio.label == "Analysis").set_value("Suggest questions").run()
    click(app, "Suggest questions")
    assert not app.exception and not app.error
    assert any(f"What is the main point on page 1 of {LIBRARY_GUIDE}?" in entry.value for entry in app.text)

def test_upload_scope_and_last_document_removal(workspace):
    client, demo = workspace
    assert upload(client, demo, LIBRARY_GUIDE).status_code == 200
    assert upload(client, demo, LIBRARY_GUIDE, "hi").status_code == 409
    raw = client.get(f"/documents/{LIBRARY_GUIDE}/raw")
    assert raw.status_code == 200 and raw.content.startswith(b"%PDF")
    assert raw.headers["content-disposition"].startswith("inline")
    search = client.post("/search", json={"question": "Library", "document_filter": ["Missing.pdf"]})
    assert search.json() == {"sources": []}
    assert client.delete(f"/documents/{LIBRARY_GUIDE}").status_code == 200
    assert client.get("/documents").json()["total_chunks"] == 0
    assert client.get("/health").json()["status"] == "awaiting_documents"
    assert client.post("/search", json={"question": "Library"}).status_code == 503
    assert upload(client, demo, SHUTTLE_GUIDE).status_code == 200
    assert client.get("/health").json()["rag_initialized"]


def test_streamlit_verifies_and_abstains_with_local_classifier(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, LIBRARY_GUIDE).status_code == 200
    assert upload(client, demo, SHUTTLE_GUIDE).status_code == 200

    class ControlledEncoder:
        def encode(self, texts, **kwargs):
            return np.array([
                [-1, 0] if text.startswith("Deadline") else
                [1, 0] if BOOK_LIMIT in text or text.startswith("How many books") else [0, 1]
                for text in texts
            ])

    verifier = object.__new__(LocalEvidenceVerifier)
    verifier.encoder = ControlledEncoder()
    verifier.weights = np.array([0, 0, 0, 0, 1])
    verifier.intercept = 0
    verifier.cutoffs = {"en": 0.5, "hi": 0.5}
    monkeypatch.setattr(main, "get_evidence_verifier", lambda: verifier)

    app = AppTest.from_file(str(APP)).run(timeout=30)
    app.sidebar.radio[0].set_value("Ask PDFs").run()
    next(radio for radio in app.radio if radio.label == "Mode").set_value("Verify evidence").run()
    app.chat_input[0].set_value("How many books can members borrow?").run()
    assert not app.exception and not app.error
    answer = app.session_state.chat_history[-1]
    assert answer["text"] == BOOK_LIMIT
    assert [source["source"] for source in answer["sources"]] == [LIBRARY_GUIDE]
    assert "Library Reference:" in answer["sources"][0]["text"]

    app.chat_input[0].set_value("Deadline for submitting an exam form?").run()
    assert not app.exception and not app.error
    answer = app.session_state.chat_history[-1]
    assert answer["review_only"] is True
    assert answer["text"] == "Insufficient supporting evidence."
    assert len(answer["sources"]) == 2


def test_explicit_answer_language_preserves_the_question_and_pdf_language(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, LIBRARY_GUIDE).status_code == 200

    class Verifier:
        def verify(self, question, sources, language):
            assert question == "How many books can members borrow?"
            assert language == "en"
            return sources

        def short_answer(self, question, sources, language, **kwargs):
            assert kwargs["answer_language"] == "hi"
            return BOOK_LIMIT, sources[0]

    monkeypatch.setattr(main, "get_evidence_verifier", Verifier)
    payload = {
        "question": "How many books can members borrow? Answer in English.",
        "answer_language": "hi",
        "document_filter": [LIBRARY_GUIDE],
    }
    translation = "सदस्य अधिकतम 4 पुस्तकें उधार ले सकते हैं।"
    monkeypatch.setattr(main, "answer_in_language", lambda answer, language: translation)
    result = client.post("/search", json=payload).json()
    assert result["answer"] == translation and result["answer_language"] == "hi"
    assert not result["translation_unavailable"]
    assert BOOK_LIMIT in result["sources"][0]["text"]
    monkeypatch.setattr(main, "answer_in_language", lambda answer, language: answer)
    result = client.post("/search", json=payload).json()
    assert result["answer"] == BOOK_LIMIT and result["translation_unavailable"]


def test_upload_reuses_existing_vectors(workspace, monkeypatch):
    client, demo = workspace
    sizes = []

    class CountingModel(FixtureEmbeddingModel):
        def encode(self, texts, **kwargs):
            sizes.append(len(texts))
            return super().encode(texts, **kwargs)

    monkeypatch.setattr(document_manager, "get_model", CountingModel)
    assert upload(client, demo, LIBRARY_GUIDE).status_code == 200
    assert upload(client, demo, SHUTTLE_GUIDE).status_code == 200
    assert client.delete(f"/documents/{LIBRARY_GUIDE}").status_code == 200
    assert sizes == [1, 1]


def test_indexing_failure_restores_existing_index(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, LIBRARY_GUIDE).status_code == 200
    old_index = document_manager.INDEX_PATH.read_bytes()
    old_metadata = document_manager.METADATA_PATH.read_bytes()

    def fail_after_partial_write():
        document_manager.INDEX_PATH.write_bytes(b"broken")
        raise OSError("Synthetic index write failure")

    monkeypatch.setattr(document_manager, "rebuild_index", fail_after_partial_write)
    assert upload(client, demo, SHUTTLE_GUIDE).status_code == 400
    assert client.get("/documents").json()["indexed_documents"] == 1
    assert document_manager.INDEX_PATH.read_bytes() == old_index
    assert document_manager.METADATA_PATH.read_bytes() == old_metadata
    assert client.post("/search", json={"question": "Library"}).json()["sources"]


def test_website_search_verifies_locally_and_preserves_review_sources(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, LIBRARY_GUIDE).status_code == 200
    assert upload(client, demo, SHUTTLE_GUIDE).status_code == 200

    class WebsiteVerifier:
        def verify(self, question, sources, language):
            assert language == "hi"
            return [source for source in sources if source["source"] == LIBRARY_GUIDE] if question == "Library" else []

        def short_answer(self, question, sources, language, **kwargs):
            for source in sources:
                if question == "Library" and LIBRARY_REFERENCE in source["text"]:
                    return LIBRARY_REFERENCE, source
            return None

    monkeypatch.setattr(main, "get_evidence_verifier", WebsiteVerifier)
    monkeypatch.setattr(
        main, "answer_in_language",
        lambda answer, language: "पुस्तकालय संदर्भ: LIB-104" if language == "hi" else answer,
    )
    result = client.post("/search", json={"question": "Library", "evidence_language": "hi"})
    assert result.status_code == 200
    assert result.json()["evidence_supported"] is True
    assert result.json()["answer"] == "पुस्तकालय संदर्भ: LIB-104"
    assert [source["source"] for source in result.json()["sources"]] == [LIBRARY_GUIDE]
    assert LIBRARY_REFERENCE in result.json()["sources"][0]["text"]

    result = client.post("/search", json={"question": "Deadline", "evidence_language": "hi"})
    assert result.status_code == 200
    assert result.json()["evidence_supported"] is False
    assert "answer" not in result.json()
    assert len(result.json()["sources"]) == 2


def test_website_ask_uses_only_verified_text(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, SHUTTLE_GUIDE).status_code == 200
    assert upload(client, demo, LIBRARY_GUIDE).status_code == 200
    monkeypatch.setattr(rag_service, "local_model_files_exist", lambda: False)
    assert client.post("/ask", json={"question": "What is the library reference?"}).status_code == 503
    monkeypatch.setattr(main, "local_model_files_exist", lambda: True)
    monkeypatch.setattr(rag_service, "local_model_files_exist", lambda: True)

    class Verifier:
        def verify(self, question, sources, language):
            assert language == "en"
            if question == "What is the library reference?":
                return [source for source in sources if source["source"] == LIBRARY_GUIDE]
            return []

    class AnswerModel:
        def answer(self, question, passage):
            assert question == "What is the library reference?"
            assert "LIB-104" in passage
            return "LIB-104"

    monkeypatch.setattr(rag_service, "get_evidence_verifier", Verifier)
    monkeypatch.setattr(rag_service, "get_local_answer_model", AnswerModel)
    assert client.get("/health").json()["local_generation_configured"] is True
    result = client.post("/ask", json={
        "question": "What is the library reference?",
    })
    assert result.status_code == 200
    data = result.json()
    assert data["answered"] is True
    assert data["answer"] == "LIB-104"
    assert [(source["source"], source["page"]) for source in data["sources"]] == [(LIBRARY_GUIDE, 1)]

    result = client.post("/ask", json={
        "question": "What is the deadline?", "document_filter": [SHUTTLE_GUIDE],
    })
    assert result.status_code == 200
    assert result.json()["answered"] is False
    assert [source["source"] for source in result.json()["sources"]] == [SHUTTLE_GUIDE]


def test_local_answer_resolves_page_in_an_older_multi_page_chunk(monkeypatch):
    monkeypatch.setattr(document_manager, "read_indexed_pdf_pages", lambda _: {
        1: {"text": "Library overview"},
        2: {"text": "Library reference LIB-104"},
    })
    source = {"source": LIBRARY_GUIDE, "page": 1, "page_numbers": [1, 2], "score": 0.5}
    assert rag_service.resolve_answer_page(source, "LIB-104")["page"] == 2
    assert rag_service.resolve_answer_page(source, "1044") is None
