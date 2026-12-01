import { MenuIcon, GlobeIcon } from "./Icons";
import { useAuth } from "../context/AuthContext";

export function Topbar({
  activeView,
  backendStatus,
  language,
  setLanguage,
  setMobileOpen,
}) {
  const { user } = useAuth();

  const viewTitles = {
    dashboard: "Knowledge Base Dashboard",
    assistant: "AI Assistant",
    summarizer: "Document Summarization Studio",
    comparison: "Multi-Document Comparison",
    "invoice-verification": "Invoice Verification",
    documents: "My Documents",
    history: "Search History",
  };

  const isOnline = backendStatus === "healthy" || backendStatus === "ready";

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          className="mobile-menu-trigger"
          onClick={() => setMobileOpen(true)}
          aria-label="Open sidebar menu"
        >
          <MenuIcon size={20} />
        </button>

        <div className="breadcrumbs">
          <span className="breadcrumb-root">Workspace</span>
          <span className="breadcrumb-divider">/</span>
          <strong className="breadcrumb-current">
            {viewTitles[activeView] || "Multilingual RAG"}
          </strong>
        </div>
      </div>

      <div className="topbar-right">
        {/* Language Selection Pill in Topbar */}
        <div className="topbar-language-pill" title="Target response language">
          <GlobeIcon size={14} />
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            aria-label="Select default response language"
            className="topbar-language-select"
          >
            <option value="Auto-detect">Auto-detect (स्वचालित)</option>
            <option value="English">English</option>
            <option value="हिन्दी">हिन्दी (Hindi)</option>
          </select>
        </div>

        {/* Backend health status pill */}
        <div
          className={`status-pill ${isOnline ? "online" : "checking"}`}
          title={
            isOnline
              ? "FastAPI RAG Backend is connected"
              : "Connecting to FastAPI backend at :8000..."
          }
        >
          <span className="status-indicator-dot" />
          <span className="status-pill-text">
            {isOnline ? "Backend Live" : "FastAPI :8000"}
          </span>
        </div>

        {/* User preview badge */}
        <div className="user-badge" title={`${user?.name} · ${user?.role}`}>
          <div className="user-badge-avatar">{user?.initials || "RA"}</div>
          <span className="user-badge-name">{user?.name?.split(" ")[0]}</span>
        </div>
      </div>
    </header>
  );
}
