import { useState, useRef, useMemo } from "react";
import {
  DocumentIcon,
  UploadCloudIcon,
  TrashIcon,
  RefreshIcon,
  SearchIcon,
  CheckCircleIcon,
  AlertCircleIcon,
  CloseIcon,
  BookOpenIcon,
  LayersIcon,
  SparklesIcon,
  ExternalLinkIcon,
} from "./Icons";
import { ConfirmModal } from "./ConfirmModal";
import { SuggestedQuestionsModal } from "./SuggestedQuestionsModal";
import { getRawPdfUrl } from "../services/api";

export function DocumentsView({
  documents = [],
  documentStats,
  loading,
  error,
  onRefresh,
  onUpload,
  onDelete,
  uploading,
  deletingFilename,
  onToast,
  onNavigate,
  onOpenSummarizer,
  onSelectSuggestedQuestion,
}) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadLanguage, setUploadLanguage] = useState("hi");
  const [dragActive, setDragActive] = useState(false);
  const [searchFilter, setSearchFilter] = useState("");
  const [langFilter, setLangFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [docToDelete, setDocToDelete] = useState(null);
  const [uploadMessage, setUploadMessage] = useState(null);

  // Suggested questions state
  const [suggestDoc, setSuggestDoc] = useState(null);

  const fileInputRef = useRef(null);

  // Format file size
  const formatFileSize = (bytes) => {
    if (!bytes && bytes !== 0) return "0 KB";
    if (bytes < 1024 * 1024) {
      return `${(bytes / 1024).toFixed(1)} KB`;
    }
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  // Filter documents
  const filteredDocuments = useMemo(() => {
    return documents.filter((doc) => {
      // Language filter
      if (langFilter !== "all" && doc.language_code !== langFilter) {
        return false;
      }
      // Status filter
      if (statusFilter === "indexed" && !doc.indexed) return false;
      if (statusFilter === "not_indexed" && doc.indexed) return false;

      // Text search
      if (!searchFilter.trim()) return true;
      return doc.name.toLowerCase().includes(searchFilter.toLowerCase());
    });
  }, [documents, langFilter, statusFilter, searchFilter]);

  // Handle Drag & Drop
  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      if (file.name.toLowerCase().endsWith(".pdf")) {
        setSelectedFile(file);
        setUploadMessage(null);
      } else {
        setUploadMessage({
          type: "error",
          text: "Only PDF documents are supported for multilingual ingestion.",
        });
      }
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      if (file.name.toLowerCase().endsWith(".pdf")) {
        setSelectedFile(file);
        setUploadMessage(null);
      } else {
        setUploadMessage({
          type: "error",
          text: "Please select a valid PDF file.",
        });
      }
    }
  };

  const handleSubmitUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile || uploading) return;

    try {
      const result = await onUpload(selectedFile, uploadLanguage);
      setUploadMessage({
        type: "success",
        text: `Successfully uploaded ${result.filename || selectedFile.name}. ${
          result.chunks || 0
        } chunks indexed.`,
      });
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (err) {
      setUploadMessage({
        type: "error",
        text: err.message || "Upload and indexing failed.",
      });
    }
  };

  const handleDeleteConfirmed = async () => {
    if (!docToDelete) return;
    try {
      await onDelete(docToDelete.name);
      setDocToDelete(null);
    } catch (err) {
      if (onToast) {
        onToast({
          type: "error",
          title: "Delete Failed",
          message: err.message,
        });
      }
    }
  };

  return (
    <section className="documents-container">
      {/* Suggested Questions Modal */}
      <SuggestedQuestionsModal
        filename={suggestDoc}
        isOpen={Boolean(suggestDoc)}
        onClose={() => setSuggestDoc(null)}
        onSelectQuestion={(q) => {
          if (onSelectSuggestedQuestion) onSelectSuggestedQuestion(q);
          if (onNavigate) onNavigate("assistant");
        }}
        onToast={onToast}
      />

      {/* Header */}
      <div className="documents-header">
        <div>
          <div className="eyebrow-tag">
            <BookOpenIcon size={14} /> CORPUS REPOSITORY
          </div>
          <h1 className="documents-title">My Documents</h1>
          <p className="documents-subtitle">
            Manage your Hindi and English PDF collection, track chunk indexing status,
            and expand your multilingual knowledge base.
          </p>
        </div>

        <button
          className="btn btn-secondary"
          onClick={onRefresh}
          disabled={loading}
          title="Refresh document inventory from backend"
        >
          <RefreshIcon size={15} className={loading ? "spin" : ""} />
          <span>Refresh Knowledge Base</span>
        </button>
      </div>

      {/* KPI Stats Bar */}
      <div className="documents-kpi-bar">
        <div className="kpi-mini-card">
          <span className="kpi-mini-label">Total Collection</span>
          <strong className="kpi-mini-val">
            {documentStats?.total_documents ?? documents.length}
          </strong>
        </div>
        <div className="kpi-mini-card">
          <span className="kpi-mini-label">Indexed for Vector Search</span>
          <strong className="kpi-mini-val emerald">
            {documentStats?.indexed_documents ??
              documents.filter((d) => d.indexed).length}
          </strong>
        </div>
        <div className="kpi-mini-card">
          <span className="kpi-mini-label">Total FAISS Chunks</span>
          <strong className="kpi-mini-val gold">
            {documentStats?.total_chunks ?? 0}
          </strong>
        </div>
        <div className="kpi-mini-card">
          <span className="kpi-mini-label">Languages Represented</span>
          <strong className="kpi-mini-val">Hindi 🇮🇳 & English 🇬🇧</strong>
        </div>
      </div>

      {/* Drag & Drop Upload Panel */}
      <div className="upload-box-card">
        <div className="upload-card-header">
          <div className="upload-header-left">
            <div className="upload-icon-circle">
              <UploadCloudIcon size={20} />
            </div>
            <div>
              <h2 className="upload-title">Add New Document</h2>
              <p className="upload-desc">
                Upload a selectable-text PDF in Hindi or English. The backend extracts text,
                cleans Devanagari characters, chunks content, and rebuilds the vector index.
              </p>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmitUpload} className="upload-form-wrapper">
          {/* Dropzone */}
          <div
            className={`dropzone ${dragActive ? "drag-active" : ""} ${
              selectedFile ? "has-file" : ""
            }`}
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              onChange={handleFileChange}
              style={{ display: "none" }}
              disabled={uploading}
            />

            {selectedFile ? (
              <div className="selected-file-preview">
                <DocumentIcon size={32} className="selected-file-icon" />
                <div className="selected-file-info">
                  <strong className="selected-file-name">{selectedFile.name}</strong>
                  <span className="selected-file-size">
                    {formatFileSize(selectedFile.size)} · PDF Document
                  </span>
                </div>
                <button
                  type="button"
                  className="btn-remove-selected-file"
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedFile(null);
                    if (fileInputRef.current) fileInputRef.current.value = "";
                  }}
                  title="Remove selected file"
                  aria-label="Remove selected file"
                >
                  <CloseIcon size={16} />
                </button>
              </div>
            ) : (
              <div className="dropzone-content">
                <UploadCloudIcon size={36} className="dropzone-icon" />
                <p className="dropzone-prompt">
                  <strong>Click to browse</strong> or drag & drop a PDF document here
                </p>
                <span className="dropzone-specs">
                  PDF format only · Maximum 20 MB · Selectable text (not scanned images)
                </span>
              </div>
            )}
          </div>

          {/* Controls Bar */}
          <div className="upload-controls-bar">
            <div className="upload-lang-picker">
              <label htmlFor="upload-lang-select" className="upload-lang-label">
                Document Language:
              </label>
              <select
                id="upload-lang-select"
                value={uploadLanguage}
                onChange={(e) => setUploadLanguage(e.target.value)}
                disabled={uploading}
                className="select-dropdown"
              >
                <option value="hi">🇮🇳 Hindi (हिन्दी)</option>
                <option value="en">🇬🇧 English</option>
              </select>
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              disabled={!selectedFile || uploading}
            >
              {uploading ? (
                <>
                  <RefreshIcon size={15} className="spin" />
                  <span>Indexing Document...</span>
                </>
              ) : (
                <>
                  <UploadCloudIcon size={16} />
                  <span>Upload & Index PDF</span>
                </>
              )}
            </button>
          </div>

          {/* Upload Status / Feedback */}
          {uploadMessage && (
            <div
              className={`upload-feedback-banner ${
                uploadMessage.type === "success" ? "success" : "error"
              }`}
            >
              {uploadMessage.type === "success" ? (
                <CheckCircleIcon size={16} />
              ) : (
                <AlertCircleIcon size={16} />
              )}
              <span>{uploadMessage.text}</span>
              <button
                type="button"
                className="feedback-close"
                onClick={() => setUploadMessage(null)}
                aria-label="Dismiss feedback"
              >
                ×
              </button>
            </div>
          )}
        </form>
      </div>

      {/* Document Inventory Table */}
      <div className="documents-list-section">
        <div className="list-section-header">
          <div>
            <h2 className="list-title">Document Inventory</h2>
            <p className="list-desc">
              All indexed and raw documents available in the multilingual vector space
            </p>
          </div>

          {/* Filter Bar */}
          <div className="inventory-filters">
            <div className="inventory-search-wrap">
              <SearchIcon size={15} className="search-icon" />
              <input
                type="text"
                placeholder="Filter by document title..."
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
                className="inventory-search-input"
              />
              {searchFilter && (
                <button
                  className="clear-search-btn"
                  onClick={() => setSearchFilter("")}
                  aria-label="Clear document filter"
                >
                  ×
                </button>
              )}
            </div>

            <div className="inventory-selects">
              <select
                value={langFilter}
                onChange={(e) => setLangFilter(e.target.value)}
                className="inventory-filter-select"
                aria-label="Filter documents by language"
              >
                <option value="all">All Languages</option>
                <option value="hi">Hindi (हिन्दी)</option>
                <option value="en">English</option>
              </select>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="inventory-filter-select"
                aria-label="Filter documents by indexing status"
              >
                <option value="all">All Statuses</option>
                <option value="indexed">Indexed Only</option>
                <option value="not_indexed">Not Indexed</option>
              </select>
            </div>
          </div>
        </div>

        {/* Content Table or Empty State */}
        {loading ? (
          <div className="loading-state-box">
            <RefreshIcon size={24} className="spin" />
            <p>Loading document repository...</p>
          </div>
        ) : error ? (
          <div className="error-state-box">
            <AlertCircleIcon size={24} />
            <p>Error retrieving documents: {error}</p>
            <button className="btn btn-secondary btn-sm" onClick={onRefresh}>
              Retry Connection
            </button>
          </div>
        ) : documents.length === 0 ? (
          <div className="documents-empty-state">
            <BookOpenIcon size={40} />
            <h3>No Documents Found</h3>
            <p>Upload a Hindi or English PDF using the panel above to begin indexing.</p>
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="documents-empty-state">
            <SearchIcon size={32} />
            <h3>No matching documents</h3>
            <p>No documents match your filter criteria. Try adjusting your query.</p>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => {
                setSearchFilter("");
                setLangFilter("all");
                setStatusFilter("all");
              }}
            >
              Reset Filters
            </button>
          </div>
        ) : (
          <div className="documents-table-card">
            <table className="documents-table">
              <thead>
                <tr>
                  <th>Document Details</th>
                  <th>Language</th>
                  <th>File Size</th>
                  <th>Chunks</th>
                  <th>Status</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredDocuments.map((doc) => {
                  const isDeleting = deletingFilename === doc.name;
                  const rawPdfUrl = getRawPdfUrl(doc.name);

                  return (
                    <tr key={`${doc.language_code}-${doc.name}`}>
                      <td className="doc-main-cell">
                        <div className="doc-table-icon">
                          <DocumentIcon size={18} />
                        </div>
                        <div className="doc-title-stack">
                          <strong className="doc-table-name" title={doc.name}>
                            {doc.name}
                          </strong>
                          <div className="doc-quick-links">
                            <a
                              href={rawPdfUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="doc-raw-link"
                              title="Open original PDF in browser"
                            >
                              <span>View PDF</span>
                              <ExternalLinkIcon size={10} />
                            </a>
                          </div>
                        </div>
                      </td>

                      <td>
                        <span
                          className={`lang-pill ${
                            doc.language_code === "hi" ? "hi" : "en"
                          }`}
                        >
                          {doc.language_code === "hi"
                            ? "🇮🇳 Hindi (हिन्दी)"
                            : "🇬🇧 English"}
                        </span>
                      </td>

                      <td className="text-muted">
                        {formatFileSize(doc.size_bytes)}
                      </td>

                      <td>
                        <span className="chunks-badge">
                          <LayersIcon size={12} />
                          {doc.chunks} chunks
                        </span>
                      </td>

                      <td>
                        <span
                          className={`status-chip ${
                            doc.indexed ? "indexed" : "pending"
                          }`}
                        >
                          <span className="chip-dot" />
                          {doc.indexed ? "Indexed (FAISS)" : "Pending"}
                        </span>
                      </td>

                      <td className="text-right">
                        <div className="doc-actions-row">
                          {doc.indexed && (
                            <>
                              <button
                                className="btn btn-secondary btn-sm"
                                onClick={() => setSuggestDoc(doc.name)}
                                title="Generate suggested research questions for this document"
                              >
                                <SparklesIcon size={13} />
                                <span>Questions</span>
                              </button>

                              <button
                                className="btn btn-secondary btn-sm"
                                onClick={() => {
                                  if (onOpenSummarizer) onOpenSummarizer(doc.name);
                                  if (onNavigate) onNavigate("summarizer");
                                }}
                                title="Summarize this document"
                              >
                                <span>Summarize</span>
                              </button>
                            </>
                          )}

                          <button
                            className="btn btn-danger-outline btn-sm"
                            onClick={() => setDocToDelete(doc)}
                            disabled={isDeleting || !doc.indexed}
                            title={
                              !doc.indexed
                                ? "Cannot delete non-indexed file"
                                : `Delete ${doc.name}`
                            }
                            aria-label={`Delete ${doc.name}`}
                          >
                            <TrashIcon size={14} />
                            <span>{isDeleting ? "..." : "Delete"}</span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Delete Confirmation Modal */}
      <ConfirmModal
        isOpen={Boolean(docToDelete)}
        title="Delete Document from Knowledge Base?"
        message={`Are you sure you want to delete "${docToDelete?.name}"? This will remove the raw PDF, eliminate its chunk metadata, and rebuild the FAISS vector index automatically.`}
        confirmLabel="Permanently Delete"
        cancelLabel="Cancel"
        isDanger={true}
        isLoading={deletingFilename === docToDelete?.name}
        onConfirm={handleDeleteConfirmed}
        onCancel={() => setDocToDelete(null)}
      />
    </section>
  );
}
