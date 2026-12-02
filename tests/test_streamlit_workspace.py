from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import numpy as np
import pytest
import requests
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from backend import document_manager, main, rag_service
from scripts.create_invoice_demo import DEMO_INVOICE, create_demo
from src import evidence_gate


APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"
FIRST_RECEIPT = "Demo Receipt GRN-201.pdf"
SECOND_RECEIPT = "Demo Receipt GRN-202.pdf"


class FixtureEmbeddingModel:
    def encode(self, texts, **kwargs):
        return np.ones((len(texts), 1), dtype=np.float32)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    demo = tmp_path / "demo"
    create_demo(demo)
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


def test_streamlit_upload_search_and_invoice_verification(workspace):
    client, demo = workspace
    app = AppTest.from_file(str(APP)).run(timeout=30)
    assert not app.exception
    assert client.get("/health").json()["status"] == "awaiting_documents"
    upload_in_ui(app, demo, [DEMO_INVOICE, FIRST_RECEIPT])
    assert client.get("/documents").json()["indexed_documents"] == 2

    app.sidebar.radio[0].set_value("Ask PDFs").run()
    app.multiselect[0].set_value([DEMO_INVOICE])
    app.chat_input[0].set_value("How many units were billed?").run()
    assert not app.exception
    assert len(app.chat_message) == 2
    assert any(expander.label == f"{DEMO_INVOICE} · page 1" for expander in app.expander)
    assert all(FIRST_RECEIPT not in expander.label for expander in app.expander)

    app.sidebar.radio[0].set_value("Invoice Verification").run()
    app.selectbox[0].set_value(DEMO_INVOICE)
    app.number_input[0].set_value(2)
    click(app, "Verify invoice")
    assert not app.exception
    assert any(metric.value == "90 pieces" for metric in app.metric)
    assert app.session_state.invoice_report["lines"][0]["exact_match"]["unverified_quantity"] == "10"

    app.sidebar.radio[0].set_value("Documents").run()
    upload_in_ui(app, demo, [SECOND_RECEIPT])
    app.sidebar.radio[0].set_value("Invoice Verification").run()
    app.selectbox[0].set_value(DEMO_INVOICE)
    click(app, "Verify invoice")
    assert not app.exception
    assert app.session_state.invoice_report["lines"][0]["exact_match"]["verified_quantity"] == "100"
    assert app.get("download_button")


def test_streamlit_analysis_and_answers_run_locally(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, DEMO_INVOICE).status_code == 200
    assert upload(client, demo, FIRST_RECEIPT).status_code == 200
    monkeypatch.setattr(main, "local_model_files_exist", lambda: False)
    monkeypatch.setattr(rag_service, "local_model_files_exist", lambda: False)

    app = AppTest.from_file(str(APP)).run(timeout=30)
    app.sidebar.radio[0].set_value("Document Analysis").run()
    click(app, "Summarize")
    assert not app.exception and not app.error
    assert any("Billed Quantity: 100" in entry.value for entry in app.text)

    next(radio for radio in app.radio if radio.label == "Analysis").set_value("Compare").run()
    app.multiselect[0].set_value([DEMO_INVOICE, FIRST_RECEIPT]).run()
    click(app, "Compare")
    assert not app.exception and not app.error
    assert any(DEMO_INVOICE in entry.value and FIRST_RECEIPT in entry.value for entry in app.text)
    assert len(app.expander) == 2

    next(radio for radio in app.radio if radio.label == "Analysis").set_value("Suggest questions").run()
    click(app, "Suggest questions")
    assert not app.exception and not app.error
    assert any(f"What is the main point on page 1 of {DEMO_INVOICE}?" in entry.value for entry in app.text)

    monkeypatch.setattr(main, "local_model_files_exist", lambda: True)
    monkeypatch.setattr(rag_service, "local_model_files_exist", lambda: True)
    monkeypatch.setattr(rag_service, "get_evidence_verifier",
                        lambda: SimpleNamespace(verify=lambda question, sources, language: sources))
    monkeypatch.setattr(rag_service, "get_local_answer_model",
                        lambda: SimpleNamespace(answer=lambda question, passage: "100"))

    app.sidebar.radio[0].set_value("Ask PDFs").run()
    next(radio for radio in app.radio if radio.label == "Mode").set_value("Local answer (mT5)").run()
    app.multiselect[0].set_value([DEMO_INVOICE])
    app.chat_input[0].set_value("How many units were billed?").run()
    assert not app.exception and not app.error
    assert app.session_state.chat_history[-1]["text"] == "100"
    assert app.session_state.chat_history[-1]["sources"][0]["source"] == DEMO_INVOICE


def test_upload_scope_and_last_document_removal(workspace):
    client, demo = workspace
    assert upload(client, demo, DEMO_INVOICE).status_code == 200
    assert upload(client, demo, DEMO_INVOICE, "hi").status_code == 409
    raw = client.get(f"/documents/{DEMO_INVOICE}/raw")
    assert raw.status_code == 200 and raw.content.startswith(b"%PDF")
    assert raw.headers["content-disposition"].startswith("inline")
    search = client.post("/search", json={"question": "Invoice", "document_filter": ["Missing.pdf"]})
    assert search.json() == {"sources": []}
    assert client.delete(f"/documents/{DEMO_INVOICE}").status_code == 200
    assert client.get("/documents").json()["total_chunks"] == 0
    assert client.get("/health").json()["status"] == "awaiting_documents"
    assert client.post("/search", json={"question": "Invoice"}).status_code == 503
    assert upload(client, demo, FIRST_RECEIPT).status_code == 200
    assert client.get("/health").json()["rag_initialized"]


def test_streamlit_verifies_and_abstains_with_local_classifier(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, DEMO_INVOICE).status_code == 200
    assert upload(client, demo, FIRST_RECEIPT).status_code == 200

    class ControlledEncoder:
        def encode(self, texts, **kwargs):
            question_direction = [-1, 0] if texts[0].startswith("Deadline") else [1, 0]
            passage_directions = [[1, 0] if "Invoice Number:" in text else [0, 1] for text in texts[1:]]
            return np.array([question_direction, *passage_directions])

    verifier = object.__new__(evidence_gate.LocalEvidenceVerifier)
    verifier.encoder = ControlledEncoder()
    verifier.weights = np.array([0, 0, 0, 0, 1])
    verifier.intercept = 0
    verifier.cutoffs = {"en": 0.5, "hi": 0.5}
    monkeypatch.setattr(evidence_gate, "LocalEvidenceVerifier", lambda: verifier)

    app = AppTest.from_file(str(APP)).run(timeout=30)
    app.sidebar.radio[0].set_value("Ask PDFs").run()
    next(radio for radio in app.radio if radio.label == "Mode").set_value("Verify evidence").run()
    app.chat_input[0].set_value("How many pieces were billed?").run()
    assert not app.exception and not app.error
    answer = app.session_state.chat_history[-1]
    assert "Billed Quantity: 100" in answer["excerpt"]
    assert [source["source"] for source in answer["sources"]] == [DEMO_INVOICE]

    app.chat_input[0].set_value("Deadline for submitting an exam form?").run()
    assert not app.exception and not app.error
    answer = app.session_state.chat_history[-1]
    assert answer["review_only"] is True
    assert "excerpt" not in answer
    assert len(answer["sources"]) == 2


def test_indexing_failure_restores_existing_index(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, DEMO_INVOICE).status_code == 200
    old_index = document_manager.INDEX_PATH.read_bytes()
    old_metadata = document_manager.METADATA_PATH.read_bytes()

    def fail_after_partial_write():
        document_manager.INDEX_PATH.write_bytes(b"broken")
        raise OSError("Synthetic index write failure")

    monkeypatch.setattr(document_manager, "rebuild_index", fail_after_partial_write)
    assert upload(client, demo, FIRST_RECEIPT).status_code == 400
    assert client.get("/documents").json()["indexed_documents"] == 1
    assert document_manager.INDEX_PATH.read_bytes() == old_index
    assert document_manager.METADATA_PATH.read_bytes() == old_metadata
    assert client.post("/search", json={"question": "Invoice"}).json()["sources"]


def test_website_search_verifies_locally_and_preserves_review_sources(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, DEMO_INVOICE).status_code == 200
    assert upload(client, demo, FIRST_RECEIPT).status_code == 200

    class WebsiteVerifier:
        def verify(self, question, sources, language):
            assert language == "hi"
            return [source for source in sources if source["source"] == DEMO_INVOICE] if question == "Invoice" else []

    monkeypatch.setattr(main, "get_evidence_verifier", WebsiteVerifier)
    result = client.post("/search", json={"question": "Invoice", "evidence_language": "hi"})
    assert result.status_code == 200
    assert result.json()["evidence_supported"] is True
    assert [source["source"] for source in result.json()["sources"]] == [DEMO_INVOICE]

    result = client.post("/search", json={"question": "Deadline", "evidence_language": "hi"})
    assert result.status_code == 200
    assert result.json()["evidence_supported"] is False
    assert len(result.json()["sources"]) == 2


def test_website_ask_uses_only_verified_text(workspace, monkeypatch):
    client, demo = workspace
    assert upload(client, demo, FIRST_RECEIPT).status_code == 200
    assert upload(client, demo, DEMO_INVOICE).status_code == 200
    monkeypatch.setattr(rag_service, "local_model_files_exist", lambda: False)
    assert client.post("/ask", json={"question": "What is the invoice number?"}).status_code == 503
    monkeypatch.setattr(main, "local_model_files_exist", lambda: True)
    monkeypatch.setattr(rag_service, "local_model_files_exist", lambda: True)

    class Verifier:
        def verify(self, question, sources, language):
            assert language == "en"
            if question == "What is the invoice number?":
                return [source for source in sources if source["source"] == DEMO_INVOICE]
            return []

    class AnswerModel:
        def answer(self, question, passage):
            assert question == "What is the invoice number?"
            assert "INV-104" in passage
            return "INV-104"

    monkeypatch.setattr(rag_service, "get_evidence_verifier", Verifier)
    monkeypatch.setattr(rag_service, "get_local_answer_model", AnswerModel)
    assert client.get("/health").json()["local_generation_configured"] is True
    result = client.post("/ask", json={
        "question": "What is the invoice number?",
    })
    assert result.status_code == 200
    data = result.json()
    assert data["answered"] is True
    assert data["answer"] == "INV-104"
    assert [(source["source"], source["page"]) for source in data["sources"]] == [(DEMO_INVOICE, 1)]

    result = client.post("/ask", json={
        "question": "What is the deadline?", "document_filter": [FIRST_RECEIPT],
    })
    assert result.status_code == 200
    assert result.json()["answered"] is False
    assert [source["source"] for source in result.json()["sources"]] == [FIRST_RECEIPT]


def test_local_answer_resolves_page_in_an_older_multi_page_chunk(monkeypatch):
    monkeypatch.setattr(document_manager, "read_indexed_pdf_pages", lambda _: {
        1: {"text": "Invoice overview"},
        2: {"text": "Invoice number INV-104"},
    })
    source = {"source": DEMO_INVOICE, "page": 1, "page_numbers": [1, 2], "score": 0.5}
    assert rag_service.resolve_answer_page(source, "INV-104")["page"] == 2
    assert rag_service.resolve_answer_page(source, "1044") is None
