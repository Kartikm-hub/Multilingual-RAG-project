import { useState } from "react";
import {
  DocumentIcon,
  LayersIcon,
  GlobeIcon,
  ChatIcon,
  UploadCloudIcon,
  CheckCircleIcon,
  ArrowRightIcon,
  BookOpenIcon,
  RefreshIcon,
  SparklesIcon,
} from "./Icons";

export function DashboardView({
  documentStats,
  documents = [],
  loading,
  error,
  onRefresh,
  onNavigate,
  onOpenSummarizer,
}) {
  const totalDocs = documentStats?.total_documents || documents.length || 0;
  const indexedDocs =
    documentStats?.indexed_documents ??
    documents.filter((d) => d.indexed).length;
  const totalChunks = documentStats?.total_chunks || 0;

  const hindiDocs = documents.filter((d) => d.language_code === "hi").length;
  const englishDocs = documents.filter((d) => d.language_code === "en").length;

  const indexingRate =
    totalDocs > 0 ? Math.round((indexedDocs / totalDocs) * 100) : 0;

  // Chart hover state
  const [hoveredSlice, setHoveredSlice] = useState(null);

  function formatBytes(bytes) {
    if (!bytes) return "0 KB";
    if (bytes < 1024 * 1024) {
      return `${(bytes / 1024).toFixed(1)} KB`;
    }
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  // Calculate Language Distribution Donut
  const totalLangDocs = hindiDocs + englishDocs;
  const hindiPercent = totalLangDocs ? Math.round((hindiDocs / totalLangDocs) * 100) : 0;
  const englishPercent = totalLangDocs ? 100 - hindiPercent : 0;
  const circumference = 2 * Math.PI * 42; // r = 42 -> ~263.89
  const hindiDash = (hindiPercent / 100) * circumference;
  const englishDash = (englishPercent / 100) * circumference;

  return (
    <section className="dashboard-container">
      {/* Welcome Hero Banner */}
      <div className="dashboard-hero">
        <div className="dashboard-hero-content">
          <h1 className="dashboard-title">
            PDF library
          </h1>

          <div className="dashboard-hero-actions">
            <button
              className="btn btn-primary"
              onClick={() => onNavigate("assistant")}
            >
              <ChatIcon size={16} />
              <span>Ask AI Assistant</span>
              <ArrowRightIcon size={14} />
            </button>
            <button
              className="btn btn-secondary"
              onClick={() => onNavigate("summarizer")}
            >
              <SparklesIcon size={16} />
              <span>Summarize PDF</span>
            </button>
          </div>
        </div>

        <div className="dashboard-hero-badge">
          <div className="badge-ring">
            <span className="badge-percent">{indexingRate}%</span>
            <span className="badge-label">Indexed</span>
          </div>
          <p className="badge-caption">
            {indexedDocs} of {totalDocs} Documents Ready
          </p>
        </div>
      </div>

      {/* KPI Cards Grid with Animated Numerical Counters */}
      <div className="dashboard-kpi-grid">
        <div className="kpi-card">
          <div className="kpi-icon-box emerald">
            <DocumentIcon size={20} />
          </div>
          <div className="kpi-body">
            <span className="kpi-label">Total Documents</span>
            <strong className="kpi-value">{loading ? "..." : totalDocs}</strong>
            <span className="kpi-subtext">PDFs in raw storage</span>
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-icon-box vermilion">
            <CheckCircleIcon size={20} />
          </div>
          <div className="kpi-body">
            <span className="kpi-label">Indexed Documents</span>
            <strong className="kpi-value">{loading ? "..." : indexedDocs}</strong>
            <span className="kpi-subtext">Ready for vector search</span>
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-icon-box gold">
            <LayersIcon size={20} />
          </div>
          <div className="kpi-body">
            <span className="kpi-label">Knowledge Chunks</span>
            <strong className="kpi-value">{loading ? "..." : totalChunks}</strong>
            <span className="kpi-subtext">FAISS indexed passages</span>
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-icon-box blue">
            <GlobeIcon size={20} />
          </div>
          <div className="kpi-body">
            <span className="kpi-label">Supported Languages</span>
            <strong className="kpi-value">{hindiDocs} Hi · {englishDocs} En</strong>
            <span className="kpi-subtext">Devanagari Unicode & English</span>
          </div>
        </div>
      </div>

      {/* Interactive Charts Row */}
      <div className="dashboard-charts-grid">
        {/* Language Distribution Donut Chart */}
        <div className="dashboard-panel chart-panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Document Language Distribution</h2>
              <p className="panel-desc">Corpus balance between Hindi and English</p>
            </div>
            <span className="panel-sub-stat">{totalDocs} Total</span>
          </div>

          <div className="chart-donut-wrapper">
            <div className="donut-svg-container">
              <svg width="140" height="140" viewBox="0 0 100 100" className="donut-svg">
                {/* Background Ring */}
                <circle
                  cx="50"
                  cy="50"
                  r="42"
                  fill="transparent"
                  stroke="#E9E7DC"
                  strokeWidth="12"
                />
                {/* Hindi Segment */}
                <circle
                  cx="50"
                  cy="50"
                  r="42"
                  fill="transparent"
                  stroke="#E65336"
                  strokeWidth={hoveredSlice === "hi" ? "14" : "12"}
                  strokeDasharray={`${hindiDash} ${circumference}`}
                  strokeDashoffset="0"
                  transform="rotate(-90 50 50)"
                  className="donut-slice"
                  onMouseEnter={() => setHoveredSlice("hi")}
                  onMouseLeave={() => setHoveredSlice(null)}
                />
                {/* English Segment */}
                <circle
                  cx="50"
                  cy="50"
                  r="42"
                  fill="transparent"
                  stroke="#145A42"
                  strokeWidth={hoveredSlice === "en" ? "14" : "12"}
                  strokeDasharray={`${englishDash} ${circumference}`}
                  strokeDashoffset={`-${hindiDash}`}
                  transform="rotate(-90 50 50)"
                  className="donut-slice"
                  onMouseEnter={() => setHoveredSlice("en")}
                  onMouseLeave={() => setHoveredSlice(null)}
                />
              </svg>
              <div className="donut-center-label">
                <strong>{hoveredSlice === "hi" ? `${hindiPercent}%` : hoveredSlice === "en" ? `${englishPercent}%` : `${totalDocs}`}</strong>
                <span>{hoveredSlice === "hi" ? "Hindi" : hoveredSlice === "en" ? "English" : "Docs"}</span>
              </div>
            </div>

            <div className="donut-legend">
              <div
                className={`legend-item ${hoveredSlice === "hi" ? "highlight" : ""}`}
                onMouseEnter={() => setHoveredSlice("hi")}
                onMouseLeave={() => setHoveredSlice(null)}
              >
                <span className="legend-dot vermilion" />
                <div className="legend-text">
                  <strong>Hindi Documents</strong>
                  <span>{hindiDocs} files ({hindiPercent}%)</span>
                </div>
              </div>

              <div
                className={`legend-item ${hoveredSlice === "en" ? "highlight" : ""}`}
                onMouseEnter={() => setHoveredSlice("en")}
                onMouseLeave={() => setHoveredSlice(null)}
              >
                <span className="legend-dot emerald" />
                <div className="legend-text">
                  <strong>English Documents</strong>
                  <span>{englishDocs} files ({englishPercent}%)</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Chunk Density / Statistics Chart */}
        <div className="dashboard-panel chart-panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Chunk Density per Document</h2>
              <p className="panel-desc">Vector passage distribution in FAISS index</p>
            </div>
            <span className="panel-sub-stat">{totalChunks} Chunks</span>
          </div>

          <div className="bar-chart-container">
            {documents.length === 0 ? (
              <p className="text-muted">No documents available to graph.</p>
            ) : (
              documents.slice(0, 5).map((doc, idx) => {
                const maxChunk = Math.max(...documents.map((d) => d.chunks || 1), 10);
                const barPercent = Math.min(100, Math.round(((doc.chunks || 0) / maxChunk) * 100));

                return (
                  <div key={idx} className="bar-row">
                    <div className="bar-label-wrap">
                      <span className="bar-doc-name truncate" title={doc.name}>
                        {doc.name}
                      </span>
                      <span className="bar-chunk-count">{doc.chunks} chunks</span>
                    </div>
                    <div className="bar-track">
                      <div
                        className={`bar-fill ${doc.language_code === "hi" ? "hi" : "en"}`}
                        style={{ width: `${barPercent}%` }}
                      />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* Two Column Layout: Quick Actions & Pipeline Specs */}
      <div className="dashboard-panel-group">
        {/* Quick Actions Panel */}
        <div className="dashboard-panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Workspace Shortcuts</h2>
              <p className="panel-desc">Fast access to intelligence modules</p>
            </div>
          </div>
          <div className="quick-actions-list">
            <div
              className="quick-action-item"
              onClick={() => onNavigate("assistant")}
            >
              <div className="action-icon emerald">
                <ChatIcon size={18} />
              </div>
              <div className="action-info">
                <strong>Ask AI Assistant</strong>
                <p>Cross-language queries with verified evidence citations</p>
              </div>
              <ArrowRightIcon size={16} className="action-arrow" />
            </div>

            <div
              className="quick-action-item"
              onClick={() => onNavigate("summarizer")}
            >
              <div className="action-icon vermilion">
                <SparklesIcon size={18} />
              </div>
              <div className="action-info">
                <strong>Document Summarizer</strong>
                <p>Relevant excerpts with page references</p>
              </div>
              <ArrowRightIcon size={16} className="action-arrow" />
            </div>


            <div
              className="quick-action-item"
              onClick={() => onNavigate("documents")}
            >
              <div className="action-icon blue">
                <UploadCloudIcon size={18} />
              </div>
              <div className="action-info">
                <strong>Manage & Upload PDFs</strong>
                <p>Curate knowledge base with drag-and-drop indexing</p>
              </div>
              <ArrowRightIcon size={16} className="action-arrow" />
            </div>
          </div>
        </div>

      </div>

      {/* Recent Document Activity Table */}
      <div className="dashboard-panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Recent PDFs</h2>
          </div>
          <button
            className="btn btn-secondary btn-sm"
            onClick={onRefresh}
            disabled={loading}
          >
            <RefreshIcon size={14} className={loading ? "spin" : ""} />
            <span>Refresh</span>
          </button>
        </div>

        {error ? (
          <div className="panel-error-state">
            <p>Could not connect to backend: {error}</p>
            <button className="btn btn-secondary btn-sm" onClick={onRefresh}>
              Retry Connection
            </button>
          </div>
        ) : documents.length === 0 ? (
          <div className="panel-empty-state">
            <BookOpenIcon size={32} />
            <p>No documents uploaded yet.</p>
            <button
              className="btn btn-primary btn-sm"
              onClick={() => onNavigate("documents")}
            >
              Upload First PDF
            </button>
          </div>
        ) : (
          <div className="dashboard-table-wrapper">
            <table className="dashboard-table">
              <thead>
                <tr>
                  <th>Document Name</th>
                  <th>Language</th>
                  <th>File Size</th>
                  <th>Chunks</th>
                  <th>Status</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {documents.slice(0, 5).map((doc, idx) => (
                  <tr key={idx}>
                    <td className="doc-name-cell">
                      <DocumentIcon size={15} />
                      <span className="truncate" title={doc.name}>
                        {doc.name}
                      </span>
                    </td>
                    <td>
                      <span
                        className={`lang-pill ${
                          doc.language_code === "hi" ? "hi" : "en"
                        }`}
                      >
                        {doc.language_code === "hi" ? "🇮🇳 Hindi" : "🇬🇧 English"}
                      </span>
                    </td>
                    <td className="text-muted">{formatBytes(doc.size_bytes)}</td>
                    <td>{doc.chunks} chunks</td>
                    <td>
                      <span
                        className={`status-chip ${
                          doc.indexed ? "indexed" : "pending"
                        }`}
                      >
                        {doc.indexed ? "Indexed" : "Pending"}
                      </span>
                    </td>
                    <td className="text-right">
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => {
                          if (onOpenSummarizer) onOpenSummarizer(doc.name);
                          onNavigate("summarizer");
                        }}
                      >
                        <SparklesIcon size={13} />
                        <span>Summarize</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {documents.length > 5 && (
              <div className="table-footer-action">
                <button
                  className="btn btn-link"
                  onClick={() => onNavigate("documents")}
                >
                  View all {documents.length} documents in repository →
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
