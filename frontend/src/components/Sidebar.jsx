import {
  SparklesIcon,
  DashboardIcon,
  ChatIcon,
  DocumentIcon,
  HistoryIcon,
  PlusIcon,
  LogOutIcon,
  CloseIcon,
  BookOpenIcon,
  CheckCircleIcon,
} from "./Icons";
import { useAuth } from "../context/AuthContext";

export function Sidebar({
  activeView,
  setActiveView,
  documentStats,
  historyCount = 0,
  onNewChat,
  mobileOpen,
  setMobileOpen,
}) {
  const { user, logout } = useAuth();

  const navItems = [
    {
      id: "dashboard",
      label: "Dashboard",
      icon: <DashboardIcon size={18} />,
      badge: null,
    },
    {
      id: "assistant",
      label: "AI Assistant",
      icon: <ChatIcon size={18} />,
      badge: null,
    },
    {
      id: "summarizer",
      label: "Document Summarizer",
      icon: <SparklesIcon size={18} />,
      badge: "New",
    },
    {
      id: "comparison",
      label: "Doc Comparison",
      icon: <BookOpenIcon size={18} />,
      badge: "Multi-PDF",
    },
    {
      id: "invoice-verification",
      label: "Invoice Verification",
      icon: <CheckCircleIcon size={18} />,
    },
    {
      id: "documents",
      label: "My Documents",
      icon: <DocumentIcon size={18} />,
      badge: documentStats ? `${documentStats.total_documents || 0}` : null,
    },
    {
      id: "history",
      label: "Search History",
      icon: <HistoryIcon size={18} />,
      badge: historyCount > 0 ? `${historyCount}` : null,
    },
  ];

  const handleSelect = (id) => {
    setActiveView(id);
    if (setMobileOpen) setMobileOpen(false);
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside className={`sidebar ${mobileOpen ? "open" : ""}`}>
        <div className="sidebar-header">
          <div className="brand" onClick={() => handleSelect("dashboard")}>
            <div className="brand-icon">
              <SparklesIcon size={22} />
            </div>
            <div>
              <h2>MultiRAG</h2>
              <p>Cross-Language AI</p>
            </div>
          </div>

          {setMobileOpen && (
            <button
              className="sidebar-mobile-close"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation"
            >
              <CloseIcon size={18} />
            </button>
          )}
        </div>

        <button
          className="new-chat-button"
          onClick={() => {
            onNewChat();
            if (setMobileOpen) setMobileOpen(false);
          }}
        >
          <PlusIcon size={18} />
          <span>New Conversation</span>
        </button>

        <nav className="sidebar-section" aria-label="Main Navigation">
          <p className="section-label">INTELLIGENCE SUITE</p>

          {navItems.map((item) => (
            <button
              key={item.id}
              className={`sidebar-item ${activeView === item.id ? "active" : ""}`}
              onClick={() => handleSelect(item.id)}
            >
              <span className="sidebar-item-icon">{item.icon}</span>
              <span className="sidebar-item-label">{item.label}</span>
              {item.badge && (
                <span
                  className={`sidebar-badge ${
                    item.id === "assistant" || item.id === "summarizer" ? "accent" : ""
                  }`}
                >
                  {item.badge}
                </span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="status-card">
            <span
              className={`status-dot ${
                documentStats?.total_documents ? "active" : "pending"
              }`}
            />
            <div className="status-info">
              <strong>Knowledge Base</strong>
              <p>
                {documentStats?.total_chunks
                  ? `${documentStats.total_chunks} indexed chunks`
                  : "Connecting..."}
              </p>
            </div>
          </div>

          <div className="profile">
            <div className="avatar" title={user?.name || "User"}>
              {user?.initials || "RA"}
            </div>
            <div className="profile-details">
              <strong>{user?.name || "Dr. A. Sharma"}</strong>
              <p>{user?.role || "Multilingual Analyst"}</p>
            </div>
            <button
              className="profile-logout-btn"
              onClick={logout}
              title="Sign Out / Switch Account"
              aria-label="Sign out"
            >
              <LogOutIcon size={15} />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
