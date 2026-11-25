import { useState } from "react";
import {
  DocumentIcon,
  CloseIcon,
  CopyIcon,
  CheckIcon,
  ExternalLinkIcon,
  BookOpenIcon,
} from "./Icons";
import { getRawPdfUrl } from "../services/api";

export function PassageModal({ source, isOpen, onClose, onToast }) {
  const [copied, setCopied] = useState(false);

  if (!isOpen || !source) return null;

  const handleCopy = () => {
    if (source.text) {
      navigator.clipboard.writeText(source.text);
      setCopied(true);
      if (onToast) {
        onToast({
          type: "success",
          title: "Passage Copied",
          message: "Retrieved text copied to clipboard.",
        });
      }
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const pdfUrl = getRawPdfUrl(source.source);
  const pageTarget = source.page ? `#page=${source.page}` : "";
  const scoreNum = parseFloat(source.score);
  const percent = !isNaN(scoreNum) ? Math.round(scoreNum * 100) : null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-container passage-modal-box"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="passage-modal-title"
      >
        <button
          className="modal-close-btn"
          onClick={onClose}
          aria-label="Close dialog"
        >
          <CloseIcon size={18} />
        </button>

        <div className="passage-modal-header">
          <div className="passage-header-icon">
            <BookOpenIcon size={22} />
          </div>
          <div>
            <span className="passage-eyebrow">VERIFIED SOURCE PASSAGE</span>
            <h3 id="passage-modal-title" className="passage-doc-title">
              {source.source}
            </h3>
            <div className="passage-meta-pills">
              <span className="meta-pill page">Page {source.page ?? "N/A"}</span>
              {percent !== null && (
                <span className="meta-pill score">{percent}% vector match</span>
              )}
            </div>
          </div>
        </div>

        <div className="passage-body-wrapper">
          <label className="passage-label">Retrieved Evidence Context:</label>
          <div className="passage-content-card">
            <p className="passage-text">
              {source.text || "Direct passage excerpt was matched in the vector index."}
            </p>
          </div>
        </div>

        <div className="passage-modal-footer">
          <a
            href={`${pdfUrl}${pageTarget}`}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-secondary btn-sm"
          >
            <DocumentIcon size={14} />
            <span>Open Original PDF</span>
            <ExternalLinkIcon size={13} />
          </a>

          <div className="passage-footer-right">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={handleCopy}
            >
              {copied ? (
                <>
                  <CheckIcon size={14} />
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <CopyIcon size={14} />
                  <span>Copy Passage</span>
                </>
              )}
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={onClose}
            >
              Done
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
