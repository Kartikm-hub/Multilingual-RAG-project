import { MenuIcon } from "./Icons";
import { useAuth } from "../context/AuthContext";

export function Topbar({
  activeView,
  backendStatus,
  setMobileOpen,
}) {
  const { user } = useAuth();

  const viewTitles = {
    dashboard: "Dashboard",
    assistant: "Ask PDFs",
    summarizer: "Summarize PDF",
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
          <strong className="breadcrumb-current">
            {viewTitles[activeView] || "Multilingual RAG"}
          </strong>
        </div>
      </div>

      <div className="topbar-right">
        {/* Backend health status pill */}
        <div
          className={`status-pill ${isOnline ? "online" : "checking"}`}
          title={
            isOnline ? "Connected" : "Connecting"
          }
        >
          <span className="status-indicator-dot" />
          <span className="status-pill-text">
            {isOnline ? "Connected" : "Connecting"}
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
