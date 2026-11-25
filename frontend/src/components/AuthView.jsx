import { useState } from "react";
import {
  SparklesIcon,
  LockIcon,
  EyeIcon,
  EyeOffIcon,
  AlertCircleIcon,
  CheckCircleIcon,
  ArrowRightIcon,
  GlobeIcon,
  LayersIcon,
  BookOpenIcon,
  CpuIcon,
} from "./Icons";
import { useAuth } from "../context/AuthContext";

export function AuthView({ onComplete }) {
  const { login, register, bypassToDemo, isDemoMode } = useAuth();

  const [mode, setMode] = useState("login"); // "login" | "register"
  const [name, setName] = useState("");
  const [email, setEmail] = useState("asharma@multirag.ai");
  const [password, setPassword] = useState("multirag2026");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const handleFillDemo = () => {
    setEmail("asharma@multirag.ai");
    setPassword("research2026");
    if (mode === "register") {
      setName("Dr. Ananya Sharma");
      setConfirmPassword("research2026");
    }
    setErrorMsg("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setSuccessMsg("");
    setIsLoading(true);

    try {
      if (mode === "login") {
        await login({ email, password, rememberMe });
        setSuccessMsg("Authentication verified. Loading research workspace...");
        setTimeout(() => {
          if (onComplete) onComplete();
        }, 600);
      } else {
        await register({ name, email, password, confirmPassword, rememberMe });
        setSuccessMsg("Academic account profile created! Initializing session...");
        setTimeout(() => {
          if (onComplete) onComplete();
        }, 600);
      }
    } catch (err) {
      setErrorMsg(err.message || "Authentication failed. Please verify credentials.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleBypass = () => {
    bypassToDemo();
    if (onComplete) onComplete();
  };

  return (
    <div className="auth-split-layout">
      {/* LEFT SIDE: Brand Showcase & Architecture */}
      <div className="auth-brand-pane">
        <div className="brand-pane-inner">
          <div className="auth-brand-header">
            <div className="auth-brand-logo">
              <SparklesIcon size={26} />
            </div>
            <div>
              <span className="auth-brand-name">MultiRAG</span>
              <span className="auth-brand-tag">Cross-Language Intelligence</span>
            </div>
          </div>

          <div className="auth-hero-copy">
            <div className="academic-badge">
              <CpuIcon size={14} /> AI RESEARCH & KNOWLEDGE DISCOVERY
            </div>
            <h1 className="auth-hero-title">
              Knowledge has <br />
              <span className="text-highlight">no language barrier.</span>
            </h1>
            <p className="auth-hero-desc">
              MultiRAG bridges Hindi and English document collections using high-dimensional
              multilingual vector representations, neural ranking, and explainable
              citation-grounded generative synthesis.
            </p>
          </div>

          {/* Architecture Feature Cards */}
          <div className="auth-features-list">
            <div className="auth-feature-card">
              <div className="feature-icon emerald">
                <GlobeIcon size={18} />
              </div>
              <div className="feature-info">
                <strong>Cross-Lingual Vector Retrieval</strong>
                <p>Ask in Hindi to retrieve English evidence passages, or vice-versa.</p>
              </div>
            </div>

            <div className="auth-feature-card">
              <div className="feature-icon vermilion">
                <LayersIcon size={18} />
              </div>
              <div className="feature-info">
                <strong>FAISS Vector Indexing</strong>
                <p>Dense index representations for sub-second similarity matching.</p>
              </div>
            </div>

            <div className="auth-feature-card">
              <div className="feature-icon gold">
                <BookOpenIcon size={18} />
              </div>
              <div className="feature-info">
                <strong>Devanagari Unicode Integrity</strong>
                <p>Strict character normalization preventing script corruption.</p>
              </div>
            </div>
          </div>

          <div className="auth-pane-footer">
            <span>Center for Multilingual AI Systems</span>
            <span className="dot-sep">·</span>
            <span>Academic Edition v1.0</span>
          </div>
        </div>
      </div>

      {/* RIGHT SIDE: Authentication Form */}
      <div className="auth-form-pane">
        <div className="auth-form-card">
          {/* Demo Mode Notice Badge */}
          {isDemoMode && (
            <div className="demo-mode-notice">
              <div className="demo-notice-header">
                <span className="demo-notice-dot" />
                <strong>Interactive Demonstration Mode</strong>
              </div>
              <p>
                The FastAPI backend operates locally without a persistent authentication
                database. This UI demonstrates production authentication flow and connects
                to your local workspace session.
              </p>
            </div>
          )}

          {/* Form Tabs */}
          <div className="auth-tab-row">
            <button
              type="button"
              className={`auth-tab-btn ${mode === "login" ? "active" : ""}`}
              onClick={() => {
                setMode("login");
                setErrorMsg("");
                setSuccessMsg("");
              }}
            >
              Researcher Sign In
            </button>
            <button
              type="button"
              className={`auth-tab-btn ${mode === "register" ? "active" : ""}`}
              onClick={() => {
                setMode("register");
                setErrorMsg("");
                setSuccessMsg("");
              }}
            >
              Create Account
            </button>
          </div>

          <div className="auth-form-heading">
            <h2>{mode === "login" ? "Welcome back" : "Join the Research Lab"}</h2>
            <p>
              {mode === "login"
                ? "Enter your academic credentials to access your multilingual knowledge base."
                : "Register a new researcher account to curate and index your documents."}
            </p>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="auth-actual-form">
            {mode === "register" && (
              <div className="form-group">
                <label className="form-label" htmlFor="auth-name">
                  Full Name / Title
                </label>
                <input
                  id="auth-name"
                  type="text"
                  placeholder="e.g. Dr. Ananya Sharma"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="form-input"
                  required
                  disabled={isLoading}
                />
              </div>
            )}

            <div className="form-group">
              <label className="form-label" htmlFor="auth-email">
                Institutional Email
              </label>
              <input
                id="auth-email"
                type="email"
                placeholder="name@university.edu or researcher@multirag.ai"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="form-input"
                required
                disabled={isLoading}
              />
            </div>

            <div className="form-group">
              <div className="form-label-row">
                <label className="form-label" htmlFor="auth-password">
                  Password
                </label>
                {mode === "login" && (
                  <button
                    type="button"
                    className="btn-text-link"
                    onClick={handleFillDemo}
                  >
                    Use Demo Credentials
                  </button>
                )}
              </div>
              <div className="input-with-icon-wrap">
                <input
                  id="auth-password"
                  type={showPassword ? "text" : "password"}
                  placeholder={
                    mode === "login" ? "••••••••••••" : "At least 8 characters"
                  }
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="form-input has-action-icon"
                  required
                  disabled={isLoading}
                />
                <button
                  type="button"
                  className="input-eye-btn"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOffIcon size={16} /> : <EyeIcon size={16} />}
                </button>
              </div>
            </div>

            {mode === "register" && (
              <div className="form-group">
                <label className="form-label" htmlFor="auth-confirm-password">
                  Confirm Password
                </label>
                <div className="input-with-icon-wrap">
                  <input
                    id="auth-confirm-password"
                    type={showConfirmPassword ? "text" : "password"}
                    placeholder="Repeat password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="form-input has-action-icon"
                    required
                    disabled={isLoading}
                  />
                  <button
                    type="button"
                    className="input-eye-btn"
                    onClick={() =>
                      setShowConfirmPassword(!showConfirmPassword)
                    }
                    aria-label={
                      showConfirmPassword ? "Hide password" : "Show password"
                    }
                  >
                    {showConfirmPassword ? (
                      <EyeOffIcon size={16} />
                    ) : (
                      <EyeIcon size={16} />
                    )}
                  </button>
                </div>
              </div>
            )}

            <div className="form-options-row">
              <label className="remember-checkbox-label">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  disabled={isLoading}
                />
                <span>Remember this workstation</span>
              </label>
            </div>

            {/* Error or Success feedback */}
            {errorMsg && (
              <div className="auth-alert error">
                <AlertCircleIcon size={16} />
                <span>{errorMsg}</span>
              </div>
            )}

            {successMsg && (
              <div className="auth-alert success">
                <CheckCircleIcon size={16} />
                <span>{successMsg}</span>
              </div>
            )}

            <button
              type="submit"
              className="btn btn-primary btn-block"
              disabled={isLoading}
            >
              {isLoading ? (
                <span>Authenticating...</span>
              ) : (
                <>
                  <LockIcon size={16} />
                  <span>
                    {mode === "login"
                      ? "Sign In to Workspace"
                      : "Create Researcher Account"}
                  </span>
                  <ArrowRightIcon size={15} />
                </>
              )}
            </button>
          </form>

          {/* Instant Bypass to Demo */}
          <div className="auth-demo-direct-row">
            <span className="demo-or-divider">OR</span>
            <button
              type="button"
              className="btn btn-secondary btn-block"
              onClick={handleBypass}
              disabled={isLoading}
            >
              <SparklesIcon size={16} />
              <span>Enter Workspace as Guest Researcher</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
