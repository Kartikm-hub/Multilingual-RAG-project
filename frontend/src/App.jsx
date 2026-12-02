import { useState, useEffect, useCallback } from "react";
import { Sidebar } from "./components/Sidebar";
import { Topbar } from "./components/Topbar";
import { DashboardView } from "./components/DashboardView";
import { ChatView } from "./components/ChatView";
import { SummarizerView } from "./components/SummarizerView";
import { ComparisonView } from "./components/ComparisonView";
import { InvoiceVerificationView } from "./components/InvoiceVerificationView";
import { DocumentsView } from "./components/DocumentsView";
import { HistoryView } from "./components/HistoryView";
import { AuthView } from "./components/AuthView";
import { Toast } from "./components/Toast";
import { useAuth } from "./context/AuthContext";
import {
  checkHealth,
  fetchDocuments,
  askQuestion,
  uploadDocument,
  deleteDocument,
} from "./services/api";
import {
  getSearchHistory,
  saveHistoryItem,
  deleteHistoryItem,
  clearAllHistory,
} from "./services/historyService";
import "./App.css";

function App() {
  const { isAuthenticated } = useAuth();

  const [activeView, setActiveView] = useState("dashboard");
  const [mobileOpen, setMobileOpen] = useState(false);

  // Pre-selected document for summarizer
  const [summarizerTargetDoc, setSummarizerTargetDoc] = useState(null);

  // Chat state
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [queryMode, setQueryMode] = useState("verify");
  const [localGenerationConfigured, setLocalGenerationConfigured] = useState(false);
  const [language, setLanguage] = useState("Auto-detect"); // "Auto-detect" | "English" | "हिन्दी"
  const [isLoading, setIsLoading] = useState(false);

  // Document state
  const [documents, setDocuments] = useState([]);
  const [documentStats, setDocumentStats] = useState(null);
  const [documentsLoading, setDocumentsLoading] = useState(false);
  const [documentsError, setDocumentsError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [deletingFilename, setDeletingFilename] = useState("");

  // History state
  const [history, setHistory] = useState(() => getSearchHistory());

  // System & Toast state
  const [backendStatus, setBackendStatus] = useState("checking");
  const [toast, setToast] = useState(null);

  const showToast = useCallback((toastData) => {
    setToast(toastData);
  }, []);

  // Map user-facing language choice to backend code
  const getLanguageCode = (langChoice) => {
    if (langChoice === "हिन्दी" || langChoice === "hi") return "hi";
    if (langChoice === "English" || langChoice === "en") return "en";
    return "auto";
  };

  // Load document collection from backend
  const loadDocuments = useCallback(async (quiet = false) => {
    if (!quiet) setDocumentsLoading(true);
    setDocumentsError("");

    try {
      const data = await fetchDocuments();
      setDocuments(data.documents || []);
      setDocumentStats(data);
      setBackendStatus("healthy");
      return data;
    } catch (err) {
      setDocumentsError(err.message || "Failed to load knowledge base");
      setBackendStatus("unreachable");
    } finally {
      if (!quiet) setDocumentsLoading(false);
    }
  }, []);

  // Initial load
  useEffect(() => {
    let isMounted = true;

    // 1. Check health
    checkHealth().then((health) => {
      if (isMounted) {
        setLocalGenerationConfigured(Boolean(health.local_generation_configured));
        if (["healthy", "awaiting_documents"].includes(health.status) || health.rag_initialized) {
          setBackendStatus("healthy");
        } else {
          setBackendStatus("unreachable");
        }
      }
    });

    // 2. Fetch documents
    fetchDocuments()
      .then((data) => {
        if (isMounted) {
          setDocuments(data.documents || []);
          setDocumentStats(data);
          setBackendStatus("healthy");
        }
      })
      .catch((err) => {
        if (isMounted) {
          setDocumentsError(err.message || "Failed to load knowledge base");
          setBackendStatus("unreachable");
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  // Handle Question Submission (with optional documentFilter)
  const handleQuestionSubmit = async (e, docFilter = null) => {
    if (e && e.preventDefault) e.preventDefault();
    const queryText = question.trim();
    if (!queryText || isLoading) return;

    const userMessage = {
      id: `usr_${Date.now()}`,
      role: "user",
      text: queryText,
      timestamp: new Date().toISOString(),
      docFilter,
      mode: queryMode,
      language,
    };

    setMessages((prev) => [...prev, userMessage]);
    setQuestion("");
    setIsLoading(true);

    const langCode = getLanguageCode(language);

    try {
      const result = await askQuestion({
        question: queryText,
        top_k: docFilter ? 4 : 3,
        question_language: langCode,
        document_filter: docFilter,
        mode: queryMode,
      });

      const assistantMessage = {
        id: `asst_${Date.now()}`,
        role: "assistant",
        text: result.answer,
        sources: result.sources || [],
        sourceLabel: result.sourceLabel,
        timestamp: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMessage]);

      // Save to Search History in localStorage
      const savedItem = saveHistoryItem({
        question: queryText,
        answer: result.answer,
        language,
        sources: result.sources || [],
        top_k: docFilter ? 4 : 3,
        mode: queryMode,
        sourceLabel: result.sourceLabel,
        documentFilter: docFilter,
      });

      if (savedItem) {
        setHistory(getSearchHistory());
      }
    } catch (error) {
      const errorMessage = {
        id: `err_${Date.now()}`,
        role: "assistant",
        text: `Error: ${error.message}`,
        sources: [],
        isError: true,
        timestamp: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, errorMessage]);

      showToast({
        type: "error",
        title: "Query Failed",
        message: error.message,
      });
    } finally {
      setIsLoading(false);
    }
  };

  // Regenerate Answer for last question
  const handleRegenerate = async () => {
    if (messages.length === 0 || isLoading) return;

    // Find last user question
    const lastTurn = messages.findLast((message) => message.role === "user");
    if (!lastTurn) return;
    const { text: lastUserQ, docFilter: lastDocFilter, mode = queryMode, language: lastLanguage = language } = lastTurn;

    setIsLoading(true);
    const langCode = getLanguageCode(lastLanguage);

    try {
      const result = await askQuestion({
        question: lastUserQ,
        top_k: lastDocFilter ? 4 : 3,
        question_language: langCode,
        document_filter: lastDocFilter,
        mode,
      });

      const updatedAsst = {
        id: `asst_regen_${Date.now()}`,
        role: "assistant",
        text: result.answer,
        sources: result.sources || [],
        sourceLabel: result.sourceLabel,
        timestamp: new Date().toISOString(),
      };

      // Replace last assistant message or append
      setMessages((prev) => {
        const last = prev[prev.length - 1];
        if (last && last.role === "assistant") {
          return [...prev.slice(0, -1), updatedAsst];
        }
        return [...prev, updatedAsst];
      });

      showToast({
        type: "success",
        title: "Result refreshed",
      });

      saveHistoryItem({
        question: lastUserQ,
        answer: result.answer,
        language: lastLanguage,
        sources: result.sources || [],
        top_k: lastDocFilter ? 4 : 3,
        mode,
        sourceLabel: result.sourceLabel,
        documentFilter: lastDocFilter,
      });
      setHistory(getSearchHistory());
    } catch (error) {
      showToast({
        type: "error",
        title: "Regeneration Failed",
        message: error.message,
      });
    } finally {
      setIsLoading(false);
    }
  };

  // Upload PDF handler
  const handleUploadDocument = async (file, uploadLang) => {
    setUploading(true);
    try {
      const result = await uploadDocument(file, uploadLang);
      await loadDocuments(true);
      showToast({
        type: "success",
        title: "Document Uploaded",
        message: `${result.filename} uploaded and indexed with ${result.chunks} chunks.`,
      });
      return result;
    } catch (err) {
      showToast({
        type: "error",
        title: "Upload Failed",
        message: err.message,
      });
      throw err;
    } finally {
      setUploading(false);
    }
  };

  // Delete Document handler
  const handleDeleteDocument = async (filename) => {
    setDeletingFilename(filename);
    try {
      await deleteDocument(filename);
      await loadDocuments(true);
      showToast({
        type: "info",
        title: "Document Removed",
        message: `"${filename}" deleted and FAISS index rebuilt.`,
      });
    } catch (err) {
      showToast({
        type: "error",
        title: "Delete Failed",
        message: err.message,
      });
      throw err;
    } finally {
      setDeletingFilename("");
    }
  };

  // Reopen History item in Assistant
  const handleSelectHistoryItem = (item) => {
    setMessages([
      {
        id: `reopened_u_${item.id}`,
        role: "user",
        text: item.question,
        timestamp: item.timestamp,
        mode: item.mode === "generate" ? "generate-local" : item.mode,
        language: item.language,
        docFilter: item.documentFilter,
      },
      {
        id: `reopened_a_${item.id}`,
        role: "assistant",
        text: item.answer,
        sources: item.sources || [],
        sourceLabel: item.sourceLabel,
        timestamp: item.timestamp,
      },
    ]);
    if (item.language) setLanguage(item.language);
    setActiveView("assistant");
    showToast({
      type: "info",
      title: "Conversation Restored",
      message: "Loaded previous question and citations into active session.",
    });
  };

  // Delete single history item
  const handleDeleteHistory = (id) => {
    const updated = deleteHistoryItem(id);
    setHistory(updated);
  };

  // Clear all history
  const handleClearHistory = () => {
    const empty = clearAllHistory();
    setHistory(empty);
  };

  // Start new chat
  const handleNewChat = () => {
    setMessages([]);
    setQuestion("");
    setActiveView("assistant");
  };

  // Prompt chip click from dashboard or welcome screen
  const handlePromptSelect = (promptText) => {
    setQuestion(promptText);
  };

  // Open summarizer for a specific document
  const handleOpenSummarizer = (filename) => {
    setSummarizerTargetDoc(filename);
    setActiveView("summarizer");
  };

  // If user is not authenticated, show premium split-screen AuthView
  if (!isAuthenticated) {
    return (
      <AuthView
        onComplete={() => {
          setActiveView("dashboard");
          showToast({
            type: "success",
            title: "Signed In",
            message: "Welcome to MultiRAG Knowledge Base Workspace.",
          });
        }}
      />
    );
  }

  const indexedDocs = documents.filter((d) => d.indexed);

  return (
    <div className="app-layout">
      {/* Toast Notification Container */}
      <Toast toast={toast} onClose={() => setToast(null)} />

      {/* Navigation Sidebar */}
      <Sidebar
        activeView={activeView}
        setActiveView={setActiveView}
        documentStats={documentStats}
        historyCount={history.length}
        onNewChat={handleNewChat}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
      />

      {/* Main Content Area */}
      <div className="main-panel">
        <Topbar
          activeView={activeView}
          backendStatus={backendStatus}
          language={language}
          setLanguage={setLanguage}
          setMobileOpen={setMobileOpen}
        />

        <main className="main-content-scroll">
          {activeView === "dashboard" && (
            <DashboardView
              documentStats={documentStats}
              documents={documents}
              loading={documentsLoading}
              error={documentsError}
              onRefresh={() => loadDocuments()}
              onNavigate={setActiveView}
              onAskQuestion={(query) => {
                setQuestion(query);
                setActiveView("assistant");
              }}
              onOpenSummarizer={handleOpenSummarizer}
            />
          )}

          {activeView === "assistant" && (
            <ChatView
              messages={messages}
              isLoading={isLoading}
              question={question}
              setQuestion={setQuestion}
              language={language}
              setLanguage={setLanguage}
              queryMode={queryMode}
              setQueryMode={setQueryMode}
              localGenerationConfigured={localGenerationConfigured}
              onSubmit={handleQuestionSubmit}
              onClearChat={() => setMessages([])}
              onCopyAnswer={() => {
                showToast({
                  type: "success",
                  title: "Copied to Clipboard",
                  message: "Response copied with source citation references.",
                });
              }}
              onRegenerate={handleRegenerate}
              onPromptSelect={handlePromptSelect}
              availableDocuments={indexedDocs}
              onToast={showToast}
            />
          )}

          {activeView === "summarizer" && (
            <SummarizerView
              documents={documents}
              onNavigate={setActiveView}
              onToast={showToast}
              initialDocument={summarizerTargetDoc}
            />
          )}

          {activeView === "comparison" && (
            <ComparisonView
              documents={documents}
              onNavigate={setActiveView}
              onToast={showToast}
            />
          )}

          {activeView === "invoice-verification" && (
            <InvoiceVerificationView
              documents={indexedDocs}
              loading={documentsLoading}
              documentsError={documentsError}
              onNavigate={setActiveView}
              onToast={showToast}
            />
          )}

          {activeView === "documents" && (
            <DocumentsView
              documents={documents}
              documentStats={documentStats}
              loading={documentsLoading}
              error={documentsError}
              onRefresh={() => loadDocuments()}
              onUpload={handleUploadDocument}
              onDelete={handleDeleteDocument}
              uploading={uploading}
              deletingFilename={deletingFilename}
              onToast={showToast}
              onNavigate={setActiveView}
              onOpenSummarizer={handleOpenSummarizer}
              onSelectSuggestedQuestion={(q) => {
                setQuestion(q);
                setActiveView("assistant");
              }}
            />
          )}

          {activeView === "history" && (
            <HistoryView
              history={history}
              onSelectHistoryItem={handleSelectHistoryItem}
              onDeleteHistoryItem={handleDeleteHistory}
              onClearAllHistory={handleClearHistory}
              onNavigate={setActiveView}
              onToast={showToast}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
