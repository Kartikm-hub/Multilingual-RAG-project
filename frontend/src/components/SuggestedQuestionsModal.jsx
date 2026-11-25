import { useState, useEffect } from "react";
import {
  SparklesIcon,
  CloseIcon,
  RefreshIcon,
  ChatIcon,
  ArrowRightIcon,
  AlertCircleIcon,
  GlobeIcon,
} from "./Icons";
import { fetchSuggestedQuestions } from "../services/api";

export function SuggestedQuestionsModal({
  filename,
  isOpen,
  onClose,
  onSelectQuestion,
}) {
  const [questions, setQuestions] = useState([]);
  const [language, setLanguage] = useState("auto");
  const [loadedKey, setLoadedKey] = useState("");
  const [error, setError] = useState("");
  const [refreshTrigger, setRefreshTrigger] = useState(0);

  const currentKey = `${filename}_${language}_${refreshTrigger}`;
  const isLoading = isOpen && Boolean(filename) && loadedKey !== currentKey && !error;

  useEffect(() => {
    let isMounted = true;
    if (isOpen && filename) {
      fetchSuggestedQuestions({ filename, language })
        .then((data) => {
          if (isMounted) {
            setQuestions(data.questions || []);
            setLoadedKey(currentKey);
            setError("");
          }
        })
        .catch((err) => {
          if (isMounted) {
            setError(err.message || "Failed to load suggested questions.");
            setLoadedKey(currentKey);
          }
        });
    }
    return () => {
      isMounted = false;
    };
  }, [isOpen, filename, language, refreshTrigger, currentKey]);

  if (!isOpen || !filename) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-container questions-modal-box"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="suggested-q-title"
      >
        <button
          className="modal-close-btn"
          onClick={onClose}
          aria-label="Close dialog"
        >
          <CloseIcon size={18} />
        </button>

        <div className="questions-modal-header">
          <div className="questions-icon-badge">
            <SparklesIcon size={22} />
          </div>
          <div>
            <span className="questions-eyebrow">AI-GENERATED INQUIRIES</span>
            <h3 id="suggested-q-title" className="questions-modal-title">
              Suggested Questions
            </h3>
            <p className="questions-modal-sub truncate" title={filename}>
              Based on the content of <strong>{filename}</strong>
            </p>
          </div>
        </div>

        {/* Language Filter */}
        <div className="questions-filter-row">
          <label className="questions-lang-label">
            <GlobeIcon size={13} />
            <span>Target Language:</span>
          </label>
          <div className="lang-mini-toggles">
            <button
              type="button"
              className={`mini-toggle-btn ${language === "auto" ? "active" : ""}`}
              onClick={() => {
                setLanguage("auto");
                setError("");
              }}
              disabled={isLoading}
            >
              Bilingual
            </button>
            <button
              type="button"
              className={`mini-toggle-btn ${language === "en" ? "active" : ""}`}
              onClick={() => {
                setLanguage("en");
                setError("");
              }}
              disabled={isLoading}
            >
              English
            </button>
            <button
              type="button"
              className={`mini-toggle-btn ${language === "hi" ? "active" : ""}`}
              onClick={() => {
                setLanguage("hi");
                setError("");
              }}
              disabled={isLoading}
            >
              हिन्दी
            </button>
          </div>
        </div>

        {/* Content list */}
        <div className="questions-list-wrapper">
          {isLoading ? (
            <div className="questions-loading-state">
              <RefreshIcon size={24} className="spin" />
              <p>Analyzing document passages & generating inquiries...</p>
            </div>
          ) : error ? (
            <div className="questions-error-alert">
              <AlertCircleIcon size={16} />
              <span>{error}</span>
              <button
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setError("");
                  setRefreshTrigger((n) => n + 1);
                }}
              >
                Retry
              </button>
            </div>
          ) : (
            <div className="questions-list">
              {questions.map((q, idx) => (
                <div
                  key={idx}
                  className="question-tile-item"
                  onClick={() => {
                    onSelectQuestion(q);
                    onClose();
                  }}
                >
                  <div className="q-tile-icon">
                    <ChatIcon size={15} />
                  </div>
                  <span className="q-tile-text">{q}</span>
                  <div className="q-tile-action">
                    <span>Ask</span>
                    <ArrowRightIcon size={13} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="questions-modal-footer">
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => {
              setError("");
              setRefreshTrigger((n) => n + 1);
            }}
            disabled={isLoading}
          >
            <RefreshIcon size={14} className={isLoading ? "spin" : ""} />
            <span>Refresh Questions</span>
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onClose}
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
