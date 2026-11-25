import { useState } from "react";
import {
  SparklesIcon,
  DocumentIcon,
  CopyIcon,
  CheckIcon,
  RefreshIcon,
  AlertCircleIcon,
  BookOpenIcon,
  LayersIcon,
} from "./Icons";
import { summarizeDocument } from "../services/api";
import { exportAsPdf, exportAsMarkdown } from "../utils/exportReport";

export function SummarizerView({
  documents = [],
  onNavigate,
  onToast,
  initialDocument = null,
}) {
  const indexedDocs = documents.filter((d) => d.indexed);
  const [selectedDoc, setSelectedDoc] = useState(
    initialDocument || (indexedDocs.length > 0 ? indexedDocs[0].name : "")
  );
  const [summaryType, setSummaryType] = useState("detailed");
  const [language, setLanguage] = useState("en");

  const [isLoading, setIsLoading] = useState(false);
  const [summaryResult, setSummaryResult] = useState(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  const summaryTypes = [
    {
      id: "detailed",
      title: "Comprehensive Analysis",
      desc: "Full multi-section research summary covering context, methodology, and implications.",
      icon: "📑",
    },
    {
      id: "short",
      title: "Concise Overview",
      desc: "Brief 2-3 paragraph executive summary capturing core premises and conclusions.",
      icon: "⚡",
    },
    {
      id: "executive",
      title: "Executive Brief",
      desc: "High-level strategic briefing with key takeaways and actionable insights.",
      icon: "🎯",
    },
    {
      id: "key_findings",
      title: "Key Findings & Data",
      desc: "Numbered extraction of critical findings, data metrics, and discoveries.",
      icon: "🔍",
    },
    {
      id: "terminology",
      title: "Terminology & Concepts",
      desc: "Glossary of specialized technical terms and conceptual frameworks.",
      icon: "📚",
    },
    {
      id: "conclusion",
      title: "Conclusions & Deductions",
      desc: "Focused analysis of final deductions, stated limitations, and next steps.",
      icon: "🏁",
    },
  ];

  const handleGenerate = async (e) => {
    if (e) e.preventDefault();
    if (!selectedDoc || isLoading) return;

    setIsLoading(true);
    setError("");

    try {
      const data = await summarizeDocument({
        filename: selectedDoc,
        summary_type: summaryType,
        language,
      });

      setSummaryResult(data);
      if (onToast) {
        onToast({
          type: "success",
          title: "Summary Generated",
          message: `Generated ${summaryType} summary for ${selectedDoc}.`,
        });
      }
    } catch (err) {
      setError(err.message || "Failed to generate document summary.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = () => {
    if (!summaryResult?.summary) return;
    navigator.clipboard.writeText(summaryResult.summary);
    setCopied(true);
    if (onToast) {
      onToast({
        type: "success",
        title: "Copied",
        message: "Summary copied to clipboard.",
      });
    }
    setTimeout(() => setCopied(false), 2000);
  };

  const handleExportPdf = () => {
    if (!summaryResult) return;
    exportAsPdf({
      title: `${selectedDoc} - ${summaryType.toUpperCase()} SUMMARY`,
      subtitle: `AI Document Intelligence Summary`,
      type: "Document Summarization",
      language: language === "hi" ? "हिन्दी" : "English",
      content: summaryResult.summary,
      author: "MultiRAG Academic Intelligence System",
    });
  };

  const handleExportMarkdown = () => {
    if (!summaryResult) return;
    exportAsMarkdown({
      title: `${selectedDoc} - ${summaryType.toUpperCase()} SUMMARY`,
      filename: `${selectedDoc.replace(".pdf", "")}_summary.md`,
      content: summaryResult.summary,
      metadata: {
        Document: selectedDoc,
        "Summary Type": summaryType,
        Language: language,
        "Chunks Analyzed": summaryResult.chunks_used || "N/A",
      },
    });
  };

  return (
    <section className="summarizer-container">
      {/* Header */}
      <div className="summarizer-header">
        <div>
          <div className="eyebrow-tag">
            <SparklesIcon size={14} /> AI DOCUMENT SUMMARIZATION
          </div>
          <h1 className="summarizer-title">Document Summarization Studio</h1>
          <p className="summarizer-subtitle">
            Generate grounded, multi-level academic summaries across Hindi and English
            documents using neural synthesis over vector chunks.
          </p>
        </div>
      </div>

      {indexedDocs.length === 0 ? (
        <div className="summarizer-empty-box">
          <BookOpenIcon size={40} />
          <h3>No Indexed Documents Available</h3>
          <p>
            Please upload and index a PDF in My Documents before generating summaries.
          </p>
          <button
            className="btn btn-primary btn-sm"
            onClick={() => onNavigate("documents")}
          >
            Go to My Documents
          </button>
        </div>
      ) : (
        <div className="summarizer-grid">
          {/* Controls Form Column */}
          <div className="summarizer-controls-card">
            <h2 className="controls-heading">Configuration</h2>

            {/* Document Select */}
            <div className="form-group">
              <label className="form-label" htmlFor="doc-select">
                Target PDF Document:
              </label>
              <select
                id="doc-select"
                value={selectedDoc}
                onChange={(e) => setSelectedDoc(e.target.value)}
                className="select-dropdown full-width"
                disabled={isLoading}
              >
                {indexedDocs.map((doc) => (
                  <option key={doc.name} value={doc.name}>
                    {doc.name} ({doc.language_code === "hi" ? "🇮🇳 Hindi" : "🇬🇧 English"}) · {doc.chunks} chunks
                  </option>
                ))}
              </select>
            </div>

            {/* Language Select */}
            <div className="form-group">
              <label className="form-label">Summary Output Language:</label>
              <div className="lang-toggle-group">
                <button
                  type="button"
                  className={`lang-toggle-btn ${language === "en" ? "active" : ""}`}
                  onClick={() => setLanguage("en")}
                  disabled={isLoading}
                >
                  🇬🇧 English
                </button>
                <button
                  type="button"
                  className={`lang-toggle-btn ${language === "hi" ? "active" : ""}`}
                  onClick={() => setLanguage("hi")}
                  disabled={isLoading}
                >
                  🇮🇳 हिन्दी (Hindi)
                </button>
              </div>
            </div>

            {/* Summary Mode Selection */}
            <div className="form-group">
              <label className="form-label">Summary Depth & Style:</label>
              <div className="summary-types-list">
                {summaryTypes.map((item) => (
                  <div
                    key={item.id}
                    className={`summary-type-tile ${
                      summaryType === item.id ? "active" : ""
                    }`}
                    onClick={() => !isLoading && setSummaryType(item.id)}
                  >
                    <span className="summary-type-emoji">{item.icon}</span>
                    <div className="summary-type-info">
                      <strong className="summary-type-title">{item.title}</strong>
                      <p className="summary-type-desc">{item.desc}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <button
              type="button"
              className="btn btn-primary btn-block"
              onClick={handleGenerate}
              disabled={isLoading || !selectedDoc}
            >
              {isLoading ? (
                <>
                  <RefreshIcon size={16} className="spin" />
                  <span>Synthesizing Document Summary...</span>
                </>
              ) : (
                <>
                  <SparklesIcon size={16} />
                  <span>Generate Summary</span>
                </>
              )}
            </button>
          </div>

          {/* Output Display Column */}
          <div className="summarizer-output-card">
            <div className="output-header">
              <div className="output-header-left">
                <span className="output-badge">
                  <DocumentIcon size={14} />
                  <span className="truncate">{selectedDoc || "Select Document"}</span>
                </span>
                {summaryResult && (
                  <span className="output-badge secondary">
                    <LayersIcon size={12} />
                    {summaryResult.chunks_used} chunks analyzed
                  </span>
                )}
              </div>

              {summaryResult && (
                <div className="output-actions">
                  <button
                    className="btn btn-secondary btn-sm"
                    onClick={handleCopy}
                    title="Copy summary"
                  >
                    {copied ? <CheckIcon size={14} /> : <CopyIcon size={14} />}
                    <span>{copied ? "Copied" : "Copy"}</span>
                  </button>
                  <button
                    className="btn btn-secondary btn-sm"
                    onClick={handleExportPdf}
                    title="Print or export as PDF"
                  >
                    <span>Export PDF</span>
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={handleExportMarkdown}
                    title="Download Markdown"
                  >
                    <span>.MD</span>
                  </button>
                </div>
              )}
            </div>

            {error && (
              <div className="summarizer-error-alert">
                <AlertCircleIcon size={18} />
                <span>{error}</span>
              </div>
            )}

            {isLoading ? (
              <div className="summarizer-loading-state">
                <div className="typing-dots">
                  <span />
                  <span />
                  <span />
                </div>
                <p>Analyzing document passages and synthesizing {summaryType} summary...</p>
                <span className="sub-hint">
                  Respecting Devanagari Unicode and cross-lingual context
                </span>
              </div>
            ) : summaryResult ? (
              <div className="summarizer-content-scroll">
                <div className="prose-text summary-body">
                  {summaryResult.summary}
                </div>
              </div>
            ) : (
              <div className="summarizer-placeholder-state">
                <SparklesIcon size={44} />
                <h3>Ready to Summarize</h3>
                <p>
                  Choose a document and summary style on the left, then click
                  "Generate Summary" to produce a grounded scholarly synthesis.
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
