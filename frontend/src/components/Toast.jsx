import { useEffect } from "react";
import { CheckCircleIcon, AlertCircleIcon, CloseIcon } from "./Icons";

export function Toast({ toast, onClose }) {
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => {
      onClose();
    }, toast.duration || 4000);

    return () => clearTimeout(timer);
  }, [toast, onClose]);

  if (!toast) return null;

  const isError = toast.type === "error";
  const isSuccess = toast.type === "success";

  return (
    <div className={`toast-notification ${toast.type || "info"}`} role="alert">
      <div className="toast-icon">
        {isSuccess && <CheckCircleIcon size={18} />}
        {isError && <AlertCircleIcon size={18} />}
        {!isSuccess && !isError && <span className="toast-dot" />}
      </div>
      <div className="toast-content">
        {toast.title && <strong className="toast-title">{toast.title}</strong>}
        <p className="toast-message">{toast.message}</p>
      </div>
      <button
        className="toast-close"
        onClick={onClose}
        aria-label="Close notification"
      >
        <CloseIcon size={14} />
      </button>
    </div>
  );
}
