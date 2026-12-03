"""Streamlit workspace for the MultiRAG API."""

import os
from urllib.parse import quote

import requests
import streamlit as st

API_URL = os.environ.get("RAG_API_URL", "http://127.0.0.1:8000").rstrip("/")
LANGUAGES = {"Auto": "auto", "English": "en", "Hindi": "hi"}


class APIError(Exception):
    pass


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


def show_documents(documents):
    st.title("Documents")
    st.caption("Upload text-based PDFs for search and document analysis. Document language is detected automatically.")
    for level, message in st.session_state.pop("document_notices", []):
        (st.success if level == "success" else st.error)(message)

    with st.form("upload_pdfs", clear_on_submit=True):
        files = st.file_uploader("PDF files", type=["pdf"], accept_multiple_files=True)
        upload = st.form_submit_button("Upload and index", type="primary")
    if upload and not files:
        st.warning("Choose at least one PDF.")
    elif upload:
        notices = []
        with st.spinner("Indexing PDFs…"):
            for file in files:
                try:
                    result = request_api(
                        "POST", "/upload",
                        files={"file": (file.name, file.getvalue(), "application/pdf")},
                    )
                    notices.append(("success", f"{result['filename']} added with {result['chunks']} indexed passages."))
                except APIError as error:
                    notices.append(("error", f"{file.name} · {error}"))
        st.session_state.document_notices = notices
        if any(level == "success" for level, _ in notices):
            st.session_state.pop("analysis_result", None)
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
                    st.session_state.pop("analysis_result", None)
                    st.session_state.document_notices = [("success", f"Removed {filename}.")]
                    st.rerun()


def show_assistant(filenames):
    st.title("Ask PDFs")
    if not filenames:
        st.info("Index a PDF in Documents to start searching.")
        return

    mode = st.radio("Mode", ["Verify evidence", "Find passages"], horizontal=True)
    columns = st.columns([3, 1])
    selected = columns[0].multiselect("Search only these PDFs", filenames, placeholder="All indexed PDFs")
    if mode == "Verify evidence":
        top_k = 3
        language = columns[1].selectbox("Answer language", LANGUAGES)
    else:
        top_k = columns[1].number_input("Passages", min_value=1, max_value=15, value=3)
    if st.button("Clear conversation"):
        st.session_state.pop("chat_history", None)
    history = st.session_state.setdefault("chat_history", [])
    question = st.chat_input("Ask a question about your PDFs", max_chars=2000)
    if question and question.strip():
        question = question.strip()
        history.append({"role": "user", "text": question})
        payload = {"question": question, "top_k": top_k, "document_filter": selected or None}
        if mode == "Verify evidence":
            payload["answer_language"] = LANGUAGES[language]
        with st.spinner("Searching your PDFs…"):
            try:
                reply = request_api("POST", "/search", json=payload)
                sources = reply["sources"]
                message = {
                    "role": "assistant",
                    "text": reply.get("answer", f"Retrieved {len(sources)} passages." if sources else "No passages found in the selected PDFs."),
                    "sources": sources,
                }
                if mode == "Verify evidence":
                    if not reply.get("answer"):
                        notice = "पर्याप्त प्रमाण नहीं मिला।" if reply["answer_language"] == "hi" else "Insufficient supporting evidence."
                        message.update(text=notice, review_only=True)
                    elif reply.get("translation_unavailable"):
                        message["translation_unavailable"] = True
                history.append(message)
            except APIError as error:
                history.append({"role": "assistant", "error": str(error)})
    for message in history:
        with st.chat_message(message["role"]):
            if message.get("error"):
                st.error(message["error"])
            else:
                st.markdown(message["text"])
                if message.get("translation_unavailable"):
                    st.caption("Translation unavailable. Showing the original wording.")
                if message.get("review_only") and message["sources"]:
                    st.caption("Retrieved passages for manual review")
                show_sources(message.get("sources", []))


def show_analysis(filenames):
    st.title("Document Analysis")
    if not filenames:
        st.info("Index a PDF in Documents to start an analysis.")
        return
    action = st.radio("Analysis", ["Summarize", "Suggest questions"], horizontal=True)
    if action != "Suggest questions":
        st.caption("The excerpts use the original PDF language.")
    label = "Question language" if action == "Suggest questions" else "Focus and page label language"
    language = LANGUAGES[st.selectbox(label, ["English", "Hindi"])]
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
        output = result.get("summary") or "\n".join(f"- {question}" for question in result.get("questions", []))
        st.text(output)
        show_sources(result.get("supporting_sources", []))
        st.download_button("Download analysis", output, file_name="document-analysis.md", mime="text/markdown")


def main():
    st.set_page_config(page_title="MultiRAG", layout="wide")
    st.sidebar.title("MultiRAG")
    view = st.sidebar.radio("Workspace", ["Documents", "Ask PDFs", "Document Analysis"])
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
    if view == "Documents":
        show_documents(documents)
    elif view == "Ask PDFs":
        show_assistant(filenames)
    else:
        show_analysis(filenames)


if __name__ == "__main__":
    main()
