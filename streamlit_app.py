"""Streamlit workspace for the MultiRAG API."""

import json
import os
from urllib.parse import quote

import requests
import streamlit as st

from src.evidence_gate import PASSAGE_LIMIT, LocalEvidenceVerifier


API_URL = os.environ.get("RAG_API_URL", "http://127.0.0.1:8000").rstrip("/")
LANGUAGES = {"Auto": "auto", "English": "en", "Hindi": "hi"}
VERDICTS = {
    "verified": "Billed quantity supported",
    "pending_evidence": "Needs delivery evidence",
    "review": "Conflicting receipt copies",
}


class APIError(Exception):
    pass


@st.cache_resource
def get_evidence_verifier():
    return LocalEvidenceVerifier()


def request_api(method, path, *, timeout=(5, 240), **kwargs):
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=timeout, **kwargs)
    except requests.RequestException as error:
        raise APIError("The MultiRAG API is unavailable or the request timed out.") from error

    try:
        payload = response.json()
    except ValueError as error:
        raise APIError(f"The API returned an unexpected response (HTTP {response.status_code}).") from error

    if not response.ok:
        detail = payload.get("detail")
        if isinstance(detail, list):
            detail = " ".join(issue.get("msg", "") for issue in detail)
        raise APIError(detail or f"The API returned HTTP {response.status_code}.")
    return payload


def pdf_url(filename, page=None):
    link = f"{API_URL}/documents/{quote(filename, safe='')}/raw"
    return f"{link}#page={page}" if str(page).isascii() and str(page).isdigit() else link


def show_sources(sources):
    for source in sources:
        filename = source["source"]
        page = source["page"]
        with st.expander(f"{filename} · page {page}"):
            if source.get("text"):
                st.text(source["text"])
            st.markdown(f"[Open source PDF]({pdf_url(filename, page)})")


def clear_saved_reports():
    st.session_state.pop("analysis_result", None)
    st.session_state.pop("invoice_report", None)


def show_documents(documents):
    st.title("Documents")
    st.caption("Upload text-based PDFs for search and invoice verification.")
    for level, message in st.session_state.pop("document_notices", []):
        (st.success if level == "success" else st.error)(message)

    with st.form("upload_pdfs", clear_on_submit=True):
        files = st.file_uploader("PDF files", type=["pdf"], accept_multiple_files=True)
        language = st.selectbox("Document language", ["English", "Hindi"])
        upload = st.form_submit_button("Upload and index", type="primary")
    if upload and not files:
        st.warning("Choose at least one PDF.")
    elif upload:
        notices = []
        with st.spinner("Indexing PDFs…"):
            for file in files:
                try:
                    result = request_api(
                        "POST", "/upload", data={"language": LANGUAGES[language]},
                        files={"file": (file.name, file.getvalue(), "application/pdf")},
                    )
                    notices.append(("success", f"{result['filename']} added with {result['chunks']} indexed passages."))
                except APIError as error:
                    notices.append(("error", f"{file.name} · {error}"))
        st.session_state.document_notices = notices
        if any(level == "success" for level, _ in notices):
            clear_saved_reports()
        st.rerun()

    if not documents:
        st.info("Upload a PDF to start building your document index.")
        return
    st.subheader("Document library")
    st.dataframe(
        [{"PDF": doc["name"], "Language": doc["language"], "Passages": doc["chunks"],
          "Status": "Indexed" if doc["indexed"] else "Awaiting indexing"} for doc in documents],
        hide_index=True, width="stretch",
    )
    filename = st.selectbox("Manage PDF", [doc["name"] for doc in documents], index=None)
    if filename:
        st.link_button("Open PDF", pdf_url(filename))
        with st.expander("Remove this PDF"):
            confirmed = st.checkbox(f"Confirm removal of {filename}", key=f"confirm:{filename}")
            if st.button("Remove PDF", disabled=not confirmed):
                try:
                    request_api("DELETE", f"/documents/{quote(filename, safe='')}")
                except APIError as error:
                    st.error(str(error))
                else:
                    clear_saved_reports()
                    st.session_state.document_notices = [("success", f"Removed {filename}.")]
                    st.rerun()


def show_assistant(filenames, local_generation_configured):
    st.title("Ask PDFs")
    if not filenames:
        st.info("Index a PDF in Documents to start searching.")
        return

    modes = ["Find passages", "Verify evidence"]
    if local_generation_configured:
        modes.append("Local answer (mT5)")
    mode = st.radio("Mode", modes, horizontal=True)
    columns = st.columns([3, 1, 1])
    selected = columns[0].multiselect("Search only these PDFs", filenames, placeholder="All indexed PDFs")
    if mode == "Verify evidence":
        top_k = PASSAGE_LIMIT
        columns[1].caption(f"Up to {top_k} passages")
        language = columns[2].selectbox("Question language", ["English", "Hindi"])
        st.caption("Experimental local verifier. Check the quoted passage against your question.")
    else:
        top_k = columns[1].number_input("Passages", min_value=1, max_value=15, value=3)
        language = columns[2].selectbox("Question language", LANGUAGES, disabled=mode == "Find passages")
        if mode == "Local answer (mT5)":
            st.caption("Experimental mT5 selects a short answer in the source language. Check the cited page.")
    if st.button("Clear conversation"):
        st.session_state.pop("chat_history", None)
    history = st.session_state.setdefault("chat_history", [])
    question = st.chat_input("Ask a question about your PDFs", max_chars=2000)
    if question and question.strip():
        question = question.strip()
        history.append({"role": "user", "text": question})
        payload = {"question": question, "top_k": top_k, "document_filter": selected or None}
        path = "/search"
        if mode == "Local answer (mT5)":
            path = "/ask"
            if language != "Auto":
                payload["evidence_language"] = LANGUAGES[language]
        with st.spinner("Searching your PDFs…"):
            try:
                reply = request_api("POST", path, json=payload)
                sources = reply["sources"]
                message = {
                    "role": "assistant",
                    "text": reply.get("answer", f"Retrieved {len(sources)} passages." if sources else "No passages found in the selected PDFs."),
                    "sources": sources,
                }
                if mode == "Verify evidence":
                    accepted = get_evidence_verifier().verify(question, sources, LANGUAGES[language]) if sources else []
                    if accepted:
                        message.update(text="Possible supporting evidence found.", excerpt=accepted[0]["text"], sources=accepted)
                    else:
                        message.update(text="Insufficient supporting evidence in the retrieved passages.", review_only=True)
                if mode == "Local answer (mT5)" and not reply["answered"]:
                    message["review_only"] = True
                history.append(message)
            except APIError as error:
                history.append({"role": "assistant", "error": str(error)})
            except (OSError, ValueError, RuntimeError):
                history.append({"role": "assistant", "error": "The local verifier could not load or score the passages. Check the saved model and embedding cache."})
    for message in history:
        with st.chat_message(message["role"]):
            if message.get("error"):
                st.error(message["error"])
            else:
                st.markdown(message["text"])
                if message.get("excerpt"):
                    st.text(message["excerpt"])
                if message.get("review_only") and message["sources"]:
                    st.caption("Retrieved passages for manual review")
                show_sources(message.get("sources", []))


def show_analysis(filenames):
    st.title("Document Analysis")
    if not filenames:
        st.info("Index a PDF in Documents to start an analysis.")
        return
    action = st.radio("Analysis", ["Summarize", "Compare", "Suggest questions"], horizontal=True)
    if action != "Suggest questions":
        st.caption("The excerpts use the original PDF language.")
    label = "Question language" if action == "Suggest questions" else "Focus and page label language"
    language = LANGUAGES[st.selectbox(label, ["English", "Hindi"])]
    if action == "Compare":
        selected = st.multiselect("PDFs to compare", filenames, placeholder="Select at least two PDFs")
        aspect = st.text_input("Focus", placeholder="Optional, e.g. methods or findings").strip()
        payload = {"filenames": selected, "aspect": aspect or None, "language": language}
        ready = len(selected) >= 2
        path = "/compare"
    else:
        filename = st.selectbox("PDF", filenames)
        payload = {"filename": filename, "language": language}
        ready = bool(filename)
        path = "/suggest-questions"
        if action == "Summarize":
            path = "/summarize"
            summary = st.selectbox("Summary format", ["Detailed", "Short", "Executive", "Key findings", "Terminology", "Conclusion"])
            payload["summary_type"] = summary.lower().replace(" ", "_")
    signature = (path, payload)
    if st.button(action, type="primary", disabled=not ready):
        st.session_state.pop("analysis_result", None)
        with st.spinner("Analyzing the selected PDFs…"):
            try:
                st.session_state.analysis_result = (signature, request_api("POST", path, json=payload))
            except APIError as error:
                st.error(str(error))

    saved = st.session_state.get("analysis_result")
    if saved and saved[0] == signature:
        result = saved[1]
        output = result.get("summary") or result.get("comparison") or "\n".join(f"- {question}" for question in result.get("questions", []))
        st.text(output)
        show_sources(result.get("supporting_sources", []))
        st.download_button("Download analysis", output, file_name="document-analysis.md", mime="text/markdown")


def show_invoice_method(title, result, unit):
    st.subheader(title)
    st.write(VERDICTS[result["status"]])
    st.metric("Supported quantity", f"{result['verified_quantity']} {unit}")
    st.caption(f"{result['unverified_quantity']} {unit} unverified · {result['pages_examined']} pages reviewed")
    if result["receipts"]:
        show_sources([receipt["source"] for receipt in result["receipts"]])
    if result["excluded"]:
        with st.expander("Excluded evidence"):
            for item in result["excluded"]:
                source = item["source"]
                st.write(f"{source['source']} · page {source['page']} · {item['reason']}")


def show_invoices(filenames):
    st.title("Invoice Verification")
    st.caption("Compare a single search, a targeted follow-up, and exact matching for delivery evidence.")
    if not filenames:
        st.info("Upload an invoice and its delivery receipts in Documents.")
        return

    with st.expander("Required PDF fields"):
        st.write("Use one labeled line item per page and put each field on its own line.")
        st.code("Invoice Number: INV-104\nPurchase Order: PO-104\nLine Item: 1\nItem Description: Hex bolts\nBilled Quantity: 100\nUnit: pieces", language=None)
        st.code("Receipt Number: GRN-201\nPurchase Order: PO-104\nLine Item: 1\nReceived Quantity: 90\nUnit: pieces", language=None)
    with st.form("verify_invoice"):
        filename = st.selectbox("Invoice PDF", filenames)
        budget = st.number_input("RAG page budget per line", 2, 30, 6)
        verify = st.form_submit_button("Verify invoice", type="primary")
    if verify:
        st.session_state.pop("invoice_report", None)
        with st.spinner("Checking indexed receipts…"):
            try:
                st.session_state.invoice_report = request_api(
                    "POST", "/verify-invoice", json={"filename": filename, "page_budget": budget},
                )
            except APIError as error:
                st.error(str(error))

    report = st.session_state.get("invoice_report")
    if not report or report["filename"] != filename or report["page_budget"] != budget:
        return
    st.subheader(f"Invoice {report['invoice_number']}")
    st.caption(f"RAG budget: {report['page_budget']} pages per line · Exact scan: {report['exact_scan']['pages_scanned']} indexed pages")
    if report["exact_scan"]["errors"]:
        with st.expander("Pages that could not be checked"):
            for issue in report["exact_scan"]["errors"]:
                st.write(f"{issue['source']} · page {issue['page']} · {issue['reason']}")
    for line in report["lines"]:
        with st.container(border=True):
            st.markdown(f"**{line['description']}**")
            st.caption(f"{line['purchase_order']} · Line {line['line_item']} · Billed {line['billed_quantity']} {line['unit']}")
            show_sources([line["invoice_source"]])
            methods = [("One-pass search", "one_pass"), ("Targeted search", "targeted"), ("Exact matching", "exact_match")]
            for column, (title, key) in zip(st.columns(3), methods):
                with column:
                    show_invoice_method(title, line[key], line["unit"])
            exact = line["exact_match"]
            if exact["status"] == "review":
                st.warning("Review the conflicting receipt copies before relying on the result.")
            elif exact["status"] == "pending_evidence":
                st.info(f"Find delivery evidence for {exact['unverified_quantity']} {line['unit']}.")
            if line["follow_up_query"]:
                with st.expander("Follow-up query"):
                    st.text(line["follow_up_query"])
    st.download_button("Download verification report", json.dumps(report, indent=2, ensure_ascii=False),
                       file_name="invoice-verification.json", mime="application/json")


def main():
    st.set_page_config(page_title="MultiRAG", layout="wide")
    st.sidebar.title("MultiRAG")
    view = st.sidebar.radio("Workspace", ["Documents", "Ask PDFs", "Document Analysis", "Invoice Verification"])
    try:
        health = request_api("GET", "/health", timeout=(2, 5))
    except APIError as error:
        health = {}
        st.sidebar.warning(str(error))
    else:
        st.sidebar.caption("Index ready" if health["rag_initialized"] else "Awaiting first PDF")
    try:
        library = request_api("GET", "/documents", timeout=(2, 10))
    except APIError as error:
        st.error(str(error))
        st.stop()

    documents = library["documents"]
    filenames = [doc["name"] for doc in documents if doc["indexed"]]
    local_generation_configured = health.get("local_generation_configured", False)
    if view == "Documents":
        show_documents(documents)
    elif view == "Ask PDFs":
        show_assistant(filenames, local_generation_configured)
    elif view == "Document Analysis":
        show_analysis(filenames)
    else:
        show_invoices(filenames)


if __name__ == "__main__":
    main()
