import { useState, useMemo } from "react";
import {
  HistoryIcon,
  SearchIcon,
  TrashIcon,
  ChatIcon,
  CopyIcon,
  CheckIcon,
  GlobeIcon,
  BookOpenIcon,
  ArrowRightIcon,
  FilterIcon,
} from "./Icons";
import { ConfirmModal } from "./ConfirmModal";

export function HistoryView({
  history = [],
  onSelectHistoryItem,
  onDeleteHistoryItem,
  onClearAllHistory,
  onNavigate,
  onToast,
}) {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedLanguage, setSelectedLanguage] = useState("all");
  const [copiedId, setCopiedId] = useState(null);
  const [expandedId, setExpandedId] = useState(null);
  const [isClearModalOpen, setIsClearModalOpen] = useState(false);
  const [itemToDelete, setItemToDelete] = useState(null);

  // Filter history based on search query and language
  const filteredHistory = useMemo(() => {
    return history.filter((item) => {
      // Language match
      if (selectedLanguage !== "all") {
        const itemLang = (item.language || "").toLowerCase();
        if (selectedLanguage === "hi" && !itemLang.includes("hi") && !itemLang.includes("हिन्दी")) {
          return false;
        }
        if (selectedLanguage === "en" && !itemLang.includes("en") && !itemLang.includes("english")) {
          return false;
        }
      }

      // Query match
      if (!searchQuery.trim()) return true;
      const q = searchQuery.toLowerCase();
      const questionMatch = (item.question || "").toLowerCase().includes(q);
      const answerMatch = (item.answer || "").toLowerCase().includes(q);
      const sourceMatch =
        item.sources &&
        item.sources.some((s) => (s.source || "").toLowerCase().includes(q));

      return questionMatch || answerMatch || sourceMatch;
    });
  }, [history, searchQuery, selectedLanguage]);

  const handleCopy = (text, id, label = "Item") => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    if (onToast) {
      onToast({
        type: "success",
        title: "Copied",
        message: `${label} copied to clipboard`,
      });
    }
    setTimeout(() => setCopiedId(null), 2000);
  };

  const formatTimestamp = (isoString) => {
    if (!isoString) return "Recently";
    try {
      const date = new Date(isoString);
      const now = new Date();
      const diffMs = now - date;
      const diffMins = Math.floor(diffMs / 60000);
      const diffHours = Math.floor(diffMs / 3600000);
      const diffDays = Math.floor(diffMs / 86400000);

      if (diffMins < 1) return "Just now";
      if (diffMins < 60) return `${diffMins}m ago`;
      if (diffHours < 24) return `${diffHours}h ago`;
      if (diffDays < 7) return `${diffDays}d ago`;

      return date.toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
        year: date.getFullYear() !== now.getFullYear() ? "numeric" : undefined,
      });
    } catch {
      return "Recently";
    }
  };

  return (
    <section className="history-container">
      {/* Header Bar */}
      <div className="history-header">
        <div>
          <div className="eyebrow-tag">
            <HistoryIcon size={14} /> PERSISTENT QUERY LOGS
          </div>
          <h1 className="history-title">Search History</h1>
          <p className="history-subtitle">
            Review past multilingual questions, cited evidence passages, and synthesized
            AI responses.
          </p>
        </div>

        {history.length > 0 && (
          <button
            className="btn btn-danger-outline btn-sm"
            onClick={() => setIsClearModalOpen(true)}
          >
            <TrashIcon size={14} />
            <span>Clear All History</span>
          </button>
        )}
      </div>

      {/* Filter and Search Bar */}
      <div className="history-filter-bar">
        <div className="history-search-input-wrapper">
          <SearchIcon size={16} className="search-icon" />
          <input
            type="text"
            placeholder="Search through past questions, answers, or cited sources..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="history-search-input"
          />
          {searchQuery && (
            <button
              className="clear-search-btn"
              onClick={() => setSearchQuery("")}
              aria-label="Clear search input"
            >
              ×
            </button>
          )}
        </div>

        <div className="history-filter-controls">
          <FilterIcon size={15} />
          <select
            value={selectedLanguage}
            onChange={(e) => setSelectedLanguage(e.target.value)}
            className="history-language-select"
            aria-label="Filter by language"
          >
            <option value="all">All Languages</option>
            <option value="en">English Only</option>
            <option value="hi">हिन्दी (Hindi) Only</option>
          </select>

          <span className="history-count-badge">
            {filteredHistory.length} of {history.length}
          </span>
        </div>
      </div>

      {/* History List or Empty State */}
      {history.length === 0 ? (
        <div className="history-empty-state">
          <div className="empty-state-icon">
            <HistoryIcon size={36} />
          </div>
          <h3>No Search History Yet</h3>
          <p>
            When you submit questions in the AI Assistant, your questions, answers, and
            retrieved citations will automatically be saved here.
          </p>
          <button
            className="btn btn-primary"
            onClick={() => onNavigate("assistant")}
          >
            <ChatIcon size={16} />
            <span>Ask Your First Question</span>
          </button>
        </div>
      ) : filteredHistory.length === 0 ? (
        <div className="history-empty-state">
          <SearchIcon size={32} />
          <h3>No matching inquiries found</h3>
          <p>
            No history entries matched your search "{searchQuery}". Try refining your
            search terms or resetting filters.
          </p>
          <button
            className="btn btn-secondary btn-sm"
            onClick={() => {
              setSearchQuery("");
              setSelectedLanguage("all");
            }}
          >
            Reset Filters
          </button>
        </div>
      ) : (
        <div className="history-cards-list">
          {filteredHistory.map((item) => {
            const isExpanded = expandedId === item.id;
            const sourcesCount = item.sources?.length || 0;

            return (
              <div key={item.id} className="history-card">
                {/* Card Header */}
                <div className="history-card-header">
                  <div className="history-card-left">
                    <span className="history-time">
                      {formatTimestamp(item.timestamp)}
                    </span>
                    <span className="history-lang-badge">
                      <GlobeIcon size={12} />
                      {item.language || "Auto-detect"}
                    </span>
                    {sourcesCount > 0 && (
                      <span className="history-sources-badge">
                        <BookOpenIcon size={12} />
                        {sourcesCount} {sourcesCount === 1 ? "source" : "sources"}
                      </span>
                    )}
                  </div>

                  <div className="history-card-actions">
                    <button
                      className="btn-icon"
                      onClick={() => handleCopy(item.question, `q_${item.id}`, "Question")}
                      title="Copy question"
                      aria-label="Copy question"
                    >
                      {copiedId === `q_${item.id}` ? (
                        <CheckIcon size={14} />
                      ) : (
                        <CopyIcon size={14} />
                      )}
                    </button>
                    <button
                      className="btn-icon danger"
                      onClick={() => setItemToDelete(item)}
                      title="Delete this query from history"
                      aria-label="Delete query"
                    >
                      <TrashIcon size={14} />
                    </button>
                  </div>
                </div>

                {/* Question */}
                <div className="history-question-row">
                  <span className="q-label">Q:</span>
                  <h3 className="history-question-text">{item.question}</h3>
                </div>

                {/* Answer Preview / Body */}
                <div className="history-answer-body">
                  <span className="a-label">A:</span>
                  <div className="a-text">
                    <p className={!isExpanded ? "line-clamp-3" : ""}>{item.answer}</p>
                    {item.answer && item.answer.length > 200 && (
                      <button
                        className="btn-toggle-expand"
                        onClick={() =>
                          setExpandedId(isExpanded ? null : item.id)
                        }
                      >
                        {isExpanded ? "Show less" : "Show full answer"}
                      </button>
                    )}
                  </div>
                </div>

                {/* Sources preview if expanded */}
                {isExpanded && item.sources && item.sources.length > 0 && (
                  <div className="history-sources-drawer">
                    <strong className="sources-drawer-title">Cited Sources:</strong>
                    <div className="sources-drawer-list">
                      {item.sources.map((s, idx) => (
                        <div key={idx} className="sources-drawer-item">
                          <span>📄 {s.source}</span>
                          <span className="badge">Page {s.page ?? "N/A"}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Bottom Action Footer */}
                <div className="history-card-footer">
                  <button
                    className="btn btn-secondary btn-sm"
                    onClick={() => onSelectHistoryItem(item)}
                  >
                    <ChatIcon size={14} />
                    <span>Reopen in Assistant</span>
                    <ArrowRightIcon size={13} />
                  </button>

                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => handleCopy(item.answer, `a_${item.id}`, "Answer")}
                  >
                    {copiedId === `a_${item.id}` ? (
                      <>
                        <CheckIcon size={14} />
                        <span>Copied Answer</span>
                      </>
                    ) : (
                      <>
                        <CopyIcon size={14} />
                        <span>Copy Answer</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Confirmation Modal for Clearing All History */}
      <ConfirmModal
        isOpen={isClearModalOpen}
        title="Clear All Search History?"
        message="This will permanently delete all saved queries, answers, and sources from your browser storage. This action cannot be undone."
        confirmLabel="Clear All History"
        cancelLabel="Keep History"
        isDanger={true}
        onConfirm={() => {
          onClearAllHistory();
          setIsClearModalOpen(false);
          if (onToast) {
            onToast({
              type: "success",
              title: "History Cleared",
              message: "All search history records have been deleted.",
            });
          }
        }}
        onCancel={() => setIsClearModalOpen(false)}
      />

      {/* Confirmation Modal for Deleting Single Item */}
      <ConfirmModal
        isOpen={Boolean(itemToDelete)}
        title="Delete History Entry?"
        message={`Are you sure you want to delete "${itemToDelete?.question?.substring(
          0,
          60
        )}..." from your search history?`}
        confirmLabel="Delete"
        cancelLabel="Cancel"
        isDanger={true}
        onConfirm={() => {
          if (itemToDelete) {
            onDeleteHistoryItem(itemToDelete.id);
            setItemToDelete(null);
            if (onToast) {
              onToast({
                type: "info",
                title: "Deleted",
                message: "Entry removed from history.",
              });
            }
          }
        }}
        onCancel={() => setItemToDelete(null)}
      />
    </section>
  );
}
