import { useState } from "react";
import {
  SparklesIcon,
  DocumentIcon,
  CopyIcon,
  CheckIcon,
  RefreshIcon,
  AlertCircleIcon,
  BookOpenIcon,
  CheckCircleIcon,
} from "./Icons";
import { compareDocuments } from "../services/api";
import { exportAsPdf, exportAsMarkdown } from "../utils/exportReport";
import { PassageModal } from "./PassageModal";

export function ComparisonView({
  documents = [],
  onNavigate,
  onToast,
}) {
  const indexedDocs = documents.filter((d) => d.indexed);
  const [selectedDocs, setSelectedDocs] = useState(() => {
    return indexedDocs.slice(0, 2).map((d) => d.name);
  });
  const [aspect, setAspect] = useState("");
  const [language, setLanguage] = useState("en");

  const [isLoading, setIsLoading] = useState(false);
  const [comparisonResult, setComparisonResult] = useState(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [activePassage, setActivePassage] = useState(null);

  const toggleDocSelection = (name) => {
    setSelectedDocs((prev) => {
      if (prev.includes(name)) {
        if (prev.length <= 2) {
          if (onToast) {
            onToast({
              type: "info",
              title: "Minimum Required",
              message: "Select at least 2 documents for comparison.",
            });
          }
          return prev;
        }
        return prev.filter((d) => d !== name);
      } else {
        return [...prev, name];
      }
    });
  };

  const handleCompare = async () => {
    if (selectedDocs.length < 2 || isLoading) return;

    setIsLoading(true);
    setError("");

    try {
      const data = await compareDocuments({
        filenames: selectedDocs,
        aspect: aspect.trim() || null,
        language,
      });

      setComparisonResult(data);
      if (onToast) {
        onToast({
          type: "success",
          title: "Comparison Complete",
          message: `Comparative analysis completed across ${selectedDocs.length} documents.`,
        });
      }
    } catch (err) {
      setError(err.message || "Failed to generate document comparison.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = () => {
    if (!comparisonResult?.comparison) return;
    navigator.clipboard.writeText(comparisonResult.comparison);
    setCopied(true);
    if (onToast) {
      onToast({
        type: "success",
        title: "Copied",
        message: "Comparison copied to clipboard.",
      });
    }
    setTimeout(() => setCopied(false), 2000);
  };

  const handleExportPdf = () => {
    if (!comparisonResult) return;
    exportAsPdf({
      title: `Comparative Analysis: ${selectedDocs.join(" vs ")}`,
      subtitle: aspect ? `Focus Area: ${aspect}` : "Comprehensive Multi-Document Synthesis",
      type: "Document Comparison",
      language: language === "hi" ? "हिन्दी" : "English",
      content: comparisonResult.comparison,
      sources: comparisonResult.supporting_sources || [],
      author: "MultiRAG Academic Intelligence System",
    });
  };

  const handleExportMarkdown = () => {
    if (!comparisonResult) return;
    exportAsMarkdown({
      title: `Comparative Analysis: ${selectedDocs.join(" vs ")}`,
      filename: `document_comparison_${Date.now()}.md`,
      content: comparisonResult.comparison,
      sources: comparisonResult.supporting_sources || [],
      metadata: {
        "Compared Documents": selectedDocs.join(", "),
        "Focus Aspect": aspect || "General",
        Language: language,
      },
    });
  };

  return (
    <section className="comparison-container">
      {/* Passage Modal for Citation Clicks */}
      <PassageModal
        source={activePassage}
        isOpen={Boolean(activePassage)}
        onClose={() => setActivePassage(null)}
        onToast={onToast}
      />

      {/* Header */}
      <div className="comparison-header">
        <div>
          <div className="eyebrow-tag">
            <SparklesIcon size={14} /> CROSS-DOCUMENT INTELLIGENCE
          </div>
          <h1 className="comparison-title">Multi-Document Comparison</h1>
          <p className="comparison-subtitle">
            Perform side-by-side comparative research across multiple Hindi and English
            PDFs with structured synthesis, contrast matrices, and document attributions.
          </p>
        </div>
      </div>

      {indexedDocs.length < 2 ? (
        <div className="comparison-empty-box">
          <BookOpenIcon size={40} />
          <h3>At Least 2 Indexed Documents Required</h3>
          <p>
            You currently have {indexedDocs.length} indexed document(s). Upload more PDFs in
            My Documents to unlock cross-document comparison.
          </p>
          <button
            className="btn btn-primary btn-sm"
            onClick={() => onNavigate("documents")}
          >
            Go to My Documents
          </button>
        </div>
      ) : (
        <div className="comparison-grid">
          {/* Configuration Panel */}
          <div className="comparison-controls-card">
            <h2 className="controls-heading">Select Documents (Min. 2)</h2>
            <p className="controls-sub">Choose which PDFs to analyze together</p>

            <div className="docs-select-list">
              {indexedDocs.map((doc) => {
                const isSelected = selectedDocs.includes(doc.name);
                return (
                  <div
                    key={doc.name}
                    className={`doc-select-tile ${isSelected ? "selected" : ""}`}
                    onClick={() => !isLoading && toggleDocSelection(doc.name)}
                  >
                    <div className="doc-select-check">
                      {isSelected ? (
                        <CheckCircleIcon size={18} />
                      ) : (
                        <span className="checkbox-empty" />
                      )}
                    </div>
                    <div className="doc-select-details">
                      <strong className="doc-select-name truncate" title={doc.name}>
                        {doc.name}
                      </strong>
                      <span className="doc-select-meta">
                        {doc.language_code === "hi" ? "🇮🇳 Hindi" : "🇬🇧 English"} · {doc.chunks} chunks
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Optional Focus Aspect */}
            <div className="form-group">
              <label className="form-label" htmlFor="aspect-input">
                Optional Research Focus / Aspect:
              </label>
              <input
                id="aspect-input"
                type="text"
                placeholder="e.g. Environmental impact, Renewable strategies, Methodology..."
                value={aspect}
                onChange={(e) => setAspect(e.target.value)}
                className="form-input"
                disabled={isLoading}
              />
            </div>

            {/* Language Selection */}
            <div className="form-group">
              <label className="form-label">Analysis Output Language:</label>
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

            <button
              type="button"
              className="btn btn-primary btn-block"
              onClick={handleCompare}
              disabled={isLoading || selectedDocs.length < 2}
            >
              {isLoading ? (
                <>
                  <RefreshIcon size={16} className="spin" />
                  <span>Synthesizing Comparative Analysis...</span>
                </>
              ) : (
                <>
                  <SparklesIcon size={16} />
                  <span>Compare {selectedDocs.length} Documents</span>
                </>
              )}
            </button>
          </div>

          {/* Result Panel */}
          <div className="comparison-output-card">
            <div className="output-header">
              <div className="output-header-left">
                <span className="output-badge">
                  {selectedDocs.length} Documents Selected
                </span>
                {aspect && (
                  <span className="output-badge secondary">
                    Focus: {aspect}
                  </span>
                )}
              </div>

              {comparisonResult && (
                <div className="output-actions">
                  <button
                    className="btn btn-secondary btn-sm"
                    onClick={handleCopy}
                    title="Copy comparison"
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
                <p>Retrieving passages from {selectedDocs.length} documents & contrasting findings...</p>
                <span className="sub-hint">
                  Analyzing objectives, similarities, divergent data, and conclusions
                </span>
              </div>
            ) : comparisonResult ? (
              <div className="comparison-content-scroll">
                <div className="prose-text summary-body">
                  {comparisonResult.comparison}
                </div>

                {/* Supporting Source Passages */}
                {comparisonResult.supporting_sources && comparisonResult.supporting_sources.length > 0 && (
                  <div className="comparison-sources-box">
                    <h3 className="comp-sources-title">
                      <BookOpenIcon size={14} /> Supporting Grounded Passages
                    </h3>
                    <div className="comp-sources-grid">
                      {comparisonResult.supporting_sources.map((src, i) => (
                        <div
                          key={i}
                          className="source-chip clickable"
                          onClick={() => setActivePassage(src)}
                        >
                          <div className="source-chip-top">
                            <DocumentIcon size={13} />
                            <span className="truncate" title={src.source}>
                              {src.source}
                            </span>
                          </div>
                          <span className="source-page-badge">Page {src.page}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="summarizer-placeholder-state">
                <BookOpenIcon size={44} />
                <h3>Structured Cross-Document Synthesis</h3>
                <p>
                  Select 2 or more documents from your collection on the left, optionally
                  specify a research aspect, and click "Compare Documents" to generate an
                  in-depth comparative report.
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
