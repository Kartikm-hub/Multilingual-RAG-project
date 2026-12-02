import { useState, useRef, useEffect } from "react";
import {
  SparklesIcon,
  SendIcon,
  CopyIcon,
  CheckIcon,
  TrashIcon,
  DocumentIcon,
  GlobeIcon,
  AlertCircleIcon,
  BookOpenIcon,
  RefreshIcon,
  FilterIcon,
} from "./Icons";
import { PassageModal } from "./PassageModal";
import { exportAsPdf } from "../utils/exportReport";

export function ChatView({
  messages,
  isLoading,
  question,
  setQuestion,
  language,
  setLanguage,
  queryMode,
  setQueryMode,
  localGenerationConfigured,
  onSubmit,
  onClearChat,
  onCopyAnswer,
  onRegenerate,
  onPromptSelect,
  availableDocuments = [],
  onToast,
}) {
  const [copiedId, setCopiedId] = useState(null);
  const [activePassage, setActivePassage] = useState(null);
  const [selectedDocFilter, setSelectedDocFilter] = useState("all");
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);

  // Auto-scroll to bottom of conversation
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        160
      )}px`;
    }
  }, [question]);

  const handleCopy = (text, id) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    if (onCopyAnswer) onCopyAnswer(text);
    setTimeout(() => {
      setCopiedId(null);
    }, 2000);
  };

  const handleExportPdf = (msg) => {
    exportAsPdf({
      title: "AI Grounded Research Response",
      subtitle: "Multilingual Cross-Language RAG Synthesis",
      type: "Question Answering",
      language: language === "hi" ? "हिन्दी" : "English",
      content: msg.text,
      sources: msg.sources || [],
      author: "MultiRAG Academic Intelligence System",
    });
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      if (question.trim() && !isLoading) {
        onSubmit(e, selectedDocFilter !== "all" ? [selectedDocFilter] : null);
      }
    }
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    if (question.trim() && !isLoading) {
      onSubmit(e, selectedDocFilter !== "all" ? [selectedDocFilter] : null);
    }
  };

  const starterSuggestions = [
    {
      title: "Climate & Environment",
      prompt: "जलवायु परिवर्तन के प्रमुख प्रभाव और उपाय क्या हैं?",
      badge: "हिन्दी",
      icon: "🌱",
    },
    {
      title: "Renewable Energy",
      prompt: "What are the core technical advantages of renewable energy systems?",
      badge: "English",
      icon: "☀️",
    },
    {
      title: "Cross-Language Synthesis",
      prompt: "Summarize findings across both Hindi and English documents in this collection.",
      badge: "Bilingual",
      icon: "🔄",
    },
    {
      title: "Water Resource Policies",
      prompt: "दस्तावेजों में जल संरक्षण और प्रबंधन के कौन से तरीके दिए गए हैं?",
      badge: "हिन्दी",
      icon: "💧",
    },
  ];

  return (
    <section className="chat-container">
      {/* Passage Inspection Modal */}
      <PassageModal
        source={activePassage}
        isOpen={Boolean(activePassage)}
        onClose={() => setActivePassage(null)}
        onToast={onToast}
      />

      {/* Chat Sub-Header */}
      <div className="chat-header-bar">
        <div className="chat-header-info">
          <div className="chat-model-indicator">
            <span className="pulsing-green-dot" />
            <span className="model-name">Local PDF search and evidence verification</span>
          </div>
          <span className="chat-header-separator">·</span>
          <span className="chat-header-desc">
            Bilingual Document Grounding (English / हिन्दी)
          </span>
        </div>

        {/* Header Actions */}
        <div className="chat-header-actions">
          {availableDocuments.length > 0 && (
            <div className="doc-filter-pill">
              <FilterIcon size={12} />
              <select
                value={selectedDocFilter}
                onChange={(e) => setSelectedDocFilter(e.target.value)}
                className="doc-filter-select"
                title="Limit search to a specific document or search all"
              >
                <option value="all">Search All Documents ({availableDocuments.length})</option>
                {availableDocuments.map((d) => (
                  <option key={d.name} value={d.name}>
                    Only: {d.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          {messages.length > 0 && (
            <button
              className="btn btn-ghost btn-sm"
              onClick={onClearChat}
              disabled={isLoading}
              title="Clear current conversation"
            >
              <TrashIcon size={14} />
              <span>Clear</span>
            </button>
          )}
        </div>
      </div>

      {/* Messages Scroll Area */}
      <div className="chat-scroll-area">
        {messages.length === 0 ? (
          <div className="chat-welcome-state">
            <div className="welcome-badge">
              <SparklesIcon size={16} />
              <span>Cross-Lingual Retrieval-Augmented Generation</span>
            </div>

            <h1 className="welcome-headline">
              Ask anything across your{" "}
              <span className="headline-gradient">multilingual documents</span>
            </h1>

            <p className="welcome-subtext">
              Submit your inquiry in either Hindi or English. MultiRAG searches the
              underlying FAISS vector space, extracts relevant evidence passages, and
              synthesizes answers grounded directly in cited documents.
            </p>

            <div className="welcome-language-row">
              <span className="lang-tag">🇬🇧 English Sources</span>
              <span className="lang-tag">🇮🇳 हिन्दी Sources</span>
              <span className="lang-tag">⚡ Vector Similarity</span>
              <span className="lang-tag">📖 Page-level Citations</span>
            </div>

            <div className="welcome-suggestions-section">
              <p className="suggestions-title">
                <SparklesIcon size={14} /> RECOMMENDED QUERIES TO START
              </p>
              <div className="suggestions-grid">
                {starterSuggestions.map((item, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="suggestion-tile"
                    onClick={() => onPromptSelect(item.prompt)}
                  >
                    <div className="suggestion-tile-header">
                      <span className="suggestion-emoji">{item.icon}</span>
                      <span className="suggestion-badge">{item.badge}</span>
                    </div>
                    <strong className="suggestion-tile-title">{item.title}</strong>
                    <p className="suggestion-tile-query">"{item.prompt}"</p>
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="messages-flow">
            {messages.map((msg, index) => {
              const isUser = msg.role === "user";
              const isAssistant = msg.role === "assistant";
              const msgId = msg.id || `msg_${index}`;

              return (
                <div
                  key={msgId}
                  className={`message-bubble-wrapper ${isUser ? "user" : "assistant"}`}
                >
                  <div className="message-avatar-wrap">
                    {isUser ? (
                      <div className="avatar user-avatar">YOU</div>
                    ) : (
                      <div className="avatar assistant-avatar">
                        <SparklesIcon size={16} />
                      </div>
                    )}
                  </div>

                  <div className="message-content-wrap">
                    <div className="message-header-meta">
                      <span className="sender-name">
                        {isUser ? "You" : "MultiRAG Intelligence"}
                      </span>
                      {msg.timestamp && (
                        <span className="message-time">
                          {new Date(msg.timestamp).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      )}

                      {/* Assistant Actions */}
                      {isAssistant && !isUser && (
                        <div className="assistant-actions">
                          <button
                            className="msg-action-btn"
                            onClick={() => handleCopy(msg.text, msgId)}
                            title="Copy response to clipboard"
                          >
                            {copiedId === msgId ? (
                              <>
                                <CheckIcon size={13} />
                                <span>Copied</span>
                              </>
                            ) : (
                              <>
                                <CopyIcon size={13} />
                                <span>Copy</span>
                              </>
                            )}
                          </button>

                          <button
                            className="msg-action-btn"
                            onClick={() => handleExportPdf(msg)}
                            title="Export response as PDF"
                          >
                            <span>PDF</span>
                          </button>

                          {onRegenerate && index === messages.length - 1 && (
                            <button
                              className="msg-action-btn"
                              onClick={onRegenerate}
                              disabled={isLoading}
                              title="Regenerate response"
                            >
                              <RefreshIcon size={13} />
                              <span>Regenerate</span>
                            </button>
                          )}
                        </div>
                      )}
                    </div>

                    <div className="message-text-body">
                      {msg.isError ? (
                        <div className="error-body">
                          <AlertCircleIcon size={18} />
                          <span>{msg.text}</span>
                        </div>
                      ) : (
                        <div className="prose-text">{msg.text}</div>
                      )}
                    </div>

                    {/* Source Citations with Clickable Passages */}
                    {isAssistant && msg.sources && msg.sources.length > 0 && (
                      <div className="sources-card">
                        <div className="sources-header">
                          <BookOpenIcon size={15} />
                          <strong className="sources-title">
                            {msg.sourceLabel || "Retrieved passages"} ({msg.sources.length})
                          </strong>
                          <span className="sources-hint-click">
                            (Click any source to inspect retrieved passage)
                          </span>
                        </div>

                        <div className="sources-grid">
                          {msg.sources.map((src, sIdx) => {
                            const scoreNum = parseFloat(src.score);
                            const percent = !isNaN(scoreNum)
                              ? Math.round(scoreNum * 100)
                              : null;

                            return (
                              <button
                                type="button"
                                key={sIdx}
                                className="source-chip clickable"
                                onClick={() => setActivePassage(src)}
                                title="Click to view full passage and PDF"
                              >
                                <div className="source-chip-top">
                                  <DocumentIcon size={14} />
                                  <span
                                    className="source-name truncate"
                                    title={src.source}
                                  >
                                    {src.source}
                                  </span>
                                </div>
                                <div className="source-chip-meta">
                                  <span className="source-page-badge">
                                    Page {src.page ?? "N/A"}
                                  </span>
                                  {percent !== null && (
                                    <span
                                      className={`source-score-badge ${
                                        percent >= 75
                                          ? "high"
                                          : percent >= 50
                                          ? "medium"
                                          : "normal"
                                      }`}
                                    >
                                      {percent}% match
                                    </span>
                                  )}
                                </div>
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {/* Loading Indicator */}
            {isLoading && (
              <div className="message-bubble-wrapper assistant loading">
                <div className="message-avatar-wrap">
                  <div className="avatar assistant-avatar pulsing">
                    <SparklesIcon size={16} />
                  </div>
                </div>
                <div className="message-content-wrap">
                  <div className="message-header-meta">
                    <span className="sender-name">MultiRAG Intelligence</span>
                    <span className="message-status-pill">Thinking...</span>
                  </div>
                  <div className="loading-generating-box">
                    <div className="typing-dots">
                      <span />
                      <span />
                      <span />
                    </div>
                    <div className="loading-stage-stack">
                      <p className="loading-stage-text">
                        Searching the selected PDFs…
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input Composer Area */}
      <div className="chat-composer-section">
        <form className="composer-form" onSubmit={handleFormSubmit}>
          <div className="composer-input-row">
            <textarea
              ref={textareaRef}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask a question in English or Hindi (e.g. 'Compare the major findings of these documents')..."
              rows={1}
              maxLength={2000}
              disabled={isLoading}
              className="composer-textarea"
              aria-label="Ask your question"
            />

            <button
              type="submit"
              className="composer-send-btn"
              disabled={!question.trim() || isLoading}
              aria-label="Send inquiry"
              title="Send inquiry (Enter)"
            >
              <SendIcon size={16} />
            </button>
          </div>

          <div className="composer-toolbar-bottom">
            <div className="composer-controls-left">
              <label className="language-badge-selector">
                <span className="lang-label">Mode</span>
                <select value={queryMode} onChange={(event) => setQueryMode(event.target.value)}
                  disabled={isLoading} className="lang-select" aria-label="Question mode">
                  {localGenerationConfigured && <option value="generate-local">Local answer (mT5)</option>}
                  <option value="verify">Verify evidence</option>
                  <option value="search">Find passages</option>
                </select>
              </label>
              <label className="language-badge-selector">
                <GlobeIcon size={14} />
                <span className="lang-label">Question language</span>
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  disabled={isLoading || queryMode === "search"}
                  className="lang-select"
                >
                  <option value="Auto-detect">Auto-detect (Same as query)</option>
                  <option value="English">English</option>
                  <option value="हिन्दी">हिन्दी (Hindi)</option>
                </select>
              </label>

              {selectedDocFilter !== "all" && (
                <span className="filter-active-indicator">
                  Filter: {selectedDocFilter}
                  <button
                    type="button"
                    onClick={() => setSelectedDocFilter("all")}
                    className="clear-filter-mini"
                  >
                    ×
                  </button>
                </span>
              )}
            </div>

            <div className="composer-hint-right">
              <span className="hint-keys">
                Press <kbd>Enter</kbd> to send, <kbd>Shift + Enter</kbd> for newline
              </span>
            </div>
          </div>
        </form>

        {queryMode === "verify" && <p className="composer-disclaimer">Experimental verifier. Check the quoted passage against your question.</p>}
        {queryMode === "generate-local" && <p className="composer-disclaimer">Experimental mT5 selects a short answer in the source language. Check the cited page for accuracy.</p>}
      </div>
    </section>
  );
}
