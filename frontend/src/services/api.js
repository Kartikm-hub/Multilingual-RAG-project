/**
 * MultiRAG API Service
 * Communicates with the FastAPI backend at http://127.0.0.1:8000
 */

const API_BASE_URL = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://127.0.0.1:8000" : "");

/**
 * Health check endpoint
 */
export async function checkHealth() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: "GET",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data.detail || `Server returned ${response.status}`);
    }
    return await response.json();
  } catch (error) {
    return {
      status: "unreachable",
      rag_initialized: false,
      error: error.message,
    };
  }
}

/**
 * Retrieve all uploaded and indexed documents with stats
 */
export async function fetchDocuments() {
  const response = await fetch(`${API_BASE_URL}/documents`, {
    method: "GET",
    headers: { Accept: "application/json" },
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Unable to load documents from knowledge base.");
  }

  return data;
}

/**
 * Submit a question to the multilingual RAG pipeline
 * @param {Object} payload
 * @param {string} payload.question - The user query
 * @param {number} [payload.top_k=3] - Number of chunks to retrieve (1-15)
 * @param {string} [payload.question_language="auto"] - "auto" | "en" | "hi"
 * @param {string[]} [payload.document_filter=null] - Optional list of document filenames
 */
export async function askQuestion({
  question,
  top_k = 3,
  question_language = "auto",
  document_filter = null,
  mode = "generate-local",
}) {
  const body = {
    question: question.trim(),
    top_k,
  };

  if (Array.isArray(document_filter) && document_filter.length > 0) {
    body.document_filter = document_filter;
  }

  if (mode === "verify" || mode === "generate-local") {
    body.evidence_language = question_language === "auto"
      ? (/\p{Script=Devanagari}/u.test(question) ? "hi" : "en")
      : question_language;
  }

  const route = mode === "generate-local" ? "/ask" : "/search";
  const response = await fetch(`${API_BASE_URL}${route}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(body),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Unable to process your question at this time.");
  }

  if (mode === "verify") {
    return {
      ...data,
      answer: data.evidence_supported
        ? `Possible supporting evidence found.\n\n${data.sources[0]?.text || ""}`
        : "Insufficient supporting evidence in the retrieved passages.",
      sourceLabel: data.evidence_supported ? "Possible supporting passages" : "Retrieved passages for review",
    };
  }
  if (mode === "search") {
    return {...data, answer: data.sources.length ? "Open a source below to read the retrieved passage." : "No passages found."};
  }
  if (mode === "generate-local") {
    return { ...data, sourceLabel: data.answered ? "Cited passage" : "Retrieved passages for review" };
  }
  return data;
}

/**
 * Upload a PDF document and index it
 * @param {File} file - PDF file object
 * @param {string} language - "hi" | "en"
 */
export async function uploadDocument(file, language) {
  if (!file) throw new Error("Please select a file to upload.");
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    throw new Error("Only PDF files are supported.");
  }

  const formData = new FormData();
  formData.append("file", file);
  formData.append("language", language);

  const response = await fetch(`${API_BASE_URL}/upload`, {
    method: "POST",
    body: formData,
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "PDF upload failed. Ensure the document contains readable text.");
  }

  return data;
}

/**
 * Delete a document from raw storage and rebuild the FAISS vector index
 * @param {string} filename - Document filename
 */
export async function deleteDocument(filename) {
  if (!filename) throw new Error("Document filename is required.");

  const response = await fetch(
    `${API_BASE_URL}/documents/${encodeURIComponent(filename)}`,
    {
      method: "DELETE",
      headers: { Accept: "application/json" },
    }
  );

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Unable to delete document.");
  }

  return data;
}

/**
 * Generate a structured summary of an uploaded document
 * @param {Object} params
 * @param {string} params.filename - PDF filename
 * @param {string} [params.summary_type="detailed"] - "short" | "detailed" | "executive" | "key_findings" | "terminology" | "conclusion"
 * @param {string} [params.language="en"] - "en" | "hi" | "auto"
 */
export async function summarizeDocument({ filename, summary_type = "detailed", language = "en" }) {
  const response = await fetch(`${API_BASE_URL}/summarize`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({ filename, summary_type, language }),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Failed to generate document summary.");
  }

  return data;
}

/**
 * Compare two or more documents
 * @param {Object} params
 * @param {string[]} params.filenames - List of PDF filenames
 * @param {string} [params.aspect] - Specific research aspect
 * @param {string} [params.language="en"] - "en" | "hi"
 */
export async function compareDocuments({ filenames, aspect = null, language = "en" }) {
  const response = await fetch(`${API_BASE_URL}/compare`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({ filenames, aspect, language }),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Failed to generate document comparison.");
  }

  return data;
}

export async function verifyInvoice(filename, pageBudget = 6) {
  const response = await fetch(`${API_BASE_URL}/verify-invoice`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ filename, page_budget: pageBudget }),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Invoice verification failed.");
  }
  return data;
}

/**
 * Fetch AI-suggested research questions for a document
 * @param {Object} params
 * @param {string} params.filename - PDF filename
 * @param {string} [params.language="auto"] - "auto" | "en" | "hi"
 */
export async function fetchSuggestedQuestions({ filename, language = "auto" }) {
  const response = await fetch(`${API_BASE_URL}/suggest-questions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({ filename, language }),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Failed to generate suggested questions.");
  }

  return data;
}

/**
 * Get direct URL to view/download raw PDF file
 * @param {string} filename
 * @returns {string}
 */
export function getRawPdfUrl(filename) {
  return `${API_BASE_URL}/documents/${encodeURIComponent(filename)}/raw`;
}
