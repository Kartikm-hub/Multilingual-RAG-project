import { useState } from "react";
import { verifyInvoice } from "../services/api";
import { PassageModal } from "./PassageModal";
import "./InvoiceVerificationView.css";

const verdicts = {
  verified: "Billed quantity supported",
  pending_evidence: "Needs delivery evidence",
  review: "Conflicting receipt copies",
};

function SearchResult({ method, result, unit, onPassage, pageLabel = "Pages reviewed" }) {
  return (
    <div className="invoice-method">
      <h4>{method}</h4>
      <p className={`invoice-verdict ${result.status}`}>{verdicts[result.status]}</p>
      <dl className="invoice-metrics">
        <div><dt>Supported</dt><dd>{result.verified_quantity} {unit}</dd></div>
        <div><dt>Unverified</dt><dd>{result.unverified_quantity} {unit}</dd></div>
        <div><dt>{pageLabel}</dt><dd>{result.pages_examined}</dd></div>
      </dl>
      {result.receipts.length > 0 && (
        <ul className="invoice-evidence" aria-label="Accepted receipts">
          {result.receipts.map(({ number, quantity, source }) => (
            <li key={number}>
              <button type="button" className="invoice-link" onClick={() => onPassage(source)}>
                {number} · page {source.page}
              </button>
              <span>{quantity} {unit}</span>
            </li>
          ))}
        </ul>
      )}
      {result.excluded.length > 0 && (
        <details className="invoice-exclusions">
          <summary>Excluded receipts or pages ({result.excluded.length})</summary>
          <ul className="invoice-evidence">
            {result.excluded.map(({ reason, source }) => (
              <li key={`${source.source}-${source.page}-${reason}`}>
                <button type="button" className="invoice-link" onClick={() => onPassage(source)}>
                  {source.source} · page {source.page}
                </button>
                <span>{reason}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function downloadReport(report) {
  const file = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = `invoice-verification-${report.invoice_number.replaceAll(/[^a-z0-9_-]/gi, "-")}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function InvoiceVerificationView({ documents, loading, documentsError, onNavigate, onToast }) {
  const [filename, setFilename] = useState("");
  const [pageBudget, setPageBudget] = useState("6");
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [passage, setPassage] = useState(null);
  const selectedFilename = documents.some((doc) => doc.name === filename) ? filename : "";

  async function runVerification(event) {
    event.preventDefault();
    if (!selectedFilename || busy) return;
    setReport(null);
    setError("");
    setBusy(true);
    try {
      setReport(await verifyInvoice(selectedFilename, Number(pageBudget)));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="comparison-container invoice-verification">
      {passage && (
        <PassageModal source={passage} isOpen onClose={() => setPassage(null)} onToast={onToast} />
      )}
      <header>
        <h1 className="comparison-title">Invoice Verification</h1>
        <p className="comparison-subtitle">
          Compare one-pass search, targeted follow-up, and exact reference matching against indexed receipts.
        </p>
      </header>

      <form className="comparison-controls-card invoice-controls" onSubmit={runVerification}>
        <div className="invoice-form-row">
          <label className="invoice-file-field">
            Invoice PDF
            <select
              value={selectedFilename}
              onChange={(event) => {
                setFilename(event.target.value);
                setReport(null);
                setError("");
              }}
              disabled={busy || loading || !documents.length}
              required
            >
              <option value="" disabled>Select an indexed invoice</option>
              {documents.map((doc) => <option key={doc.name} value={doc.name}>{doc.name}</option>)}
            </select>
          </label>
          <label className="invoice-budget-field">
            RAG page budget per line
            <input
              type="number"
              min={2}
              max={30}
              step={1}
              required
              value={pageBudget}
              onChange={(event) => setPageBudget(event.target.value)}
              disabled={busy}
            />
          </label>
          <button className="btn btn-primary" disabled={!selectedFilename || busy || loading} type="submit">
            {busy ? "Checking receipts…" : "Verify invoice"}
          </button>
          <button className="btn btn-secondary" type="button" onClick={() => onNavigate("documents")}>
            Manage PDFs
          </button>
        </div>
        {!documents.length && !loading && !documentsError && (
          <p>Upload an invoice and any delivery receipts in My Documents.</p>
        )}
        {loading && <p role="status">Loading indexed PDFs…</p>}
        {busy && <p role="status">Retrieving and checking delivery evidence…</p>}
        {(error || documentsError) && <p className="invoice-error" role="alert">{error || documentsError}</p>}
        <details className="invoice-format">
          <summary>Required PDF fields</summary>
          <p>Use selectable-text PDFs with one line item per page. Put each field on its own line.</p>
          <div className="invoice-methods">
            <pre>{"Invoice Number: INV-104\nPurchase Order: PO-104\nLine Item: 1\nItem Description: Hex bolts\nBilled Quantity: 100\nUnit: pieces"}</pre>
            <pre>{"Receipt Number: GRN-201\nPurchase Order: PO-104\nLine Item: 1\nReceived Quantity: 90\nUnit: pieces"}</pre>
          </div>
        </details>
      </form>

      {report && (
        <section className="invoice-report" aria-labelledby="invoice-report-title">
          <div className="invoice-report-header">
            <div>
              <h2 id="invoice-report-title">Invoice {report.invoice_number}</h2>
              <p>
                The search methods each had a {report.page_budget}-page budget per line.
                {` Exact reference matching scanned ${report.exact_scan.pages_scanned} indexed pages outside the invoice.`}
              </p>
            </div>
            <button className="btn btn-secondary" type="button" onClick={() => downloadReport(report)}>
              Download JSON report
            </button>
          </div>
          {report.exact_scan.errors.length > 0 && (
            <details className="invoice-line invoice-exclusions">
              <summary>Pages that could not be checked ({report.exact_scan.errors.length})</summary>
              <ul className="invoice-evidence">
                {report.exact_scan.errors.map(({ source, page, reason }) => (
                  <li key={JSON.stringify([source, page])}>
                    <strong>{source} · page {page}</strong>
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
          {report.lines.map((line) => (
            <article className="invoice-line" key={JSON.stringify([line.purchase_order, line.line_item])}>
              <div className="invoice-line-heading">
                <div>
                  <h3>{line.description}</h3>
                  <p>{line.purchase_order} · Line {line.line_item} · Billed {line.billed_quantity} {line.unit}</p>
                </div>
                <button className="invoice-link" type="button" onClick={() => setPassage(line.invoice_source)}>
                  Invoice page {line.invoice_source.page}
                </button>
              </div>
              <div className="invoice-methods invoice-method-comparison">
                <SearchResult method="One-pass search" result={line.one_pass} unit={line.unit} onPassage={setPassage} />
                <SearchResult method="Targeted search" result={line.targeted} unit={line.unit} onPassage={setPassage} />
                <SearchResult
                  method="Exact reference matching"
                  result={line.exact_match}
                  unit={line.unit}
                  onPassage={setPassage}
                  pageLabel="Matching pages"
                />
              </div>
              {line.exact_match.status === "review" && (
                <p className="invoice-next-action">Check the conflicting receipt copies before relying on this result.</p>
              )}
              {line.exact_match.status === "pending_evidence" && (
                <p className="invoice-next-action">
                  Find delivery evidence for {line.exact_match.unverified_quantity} {line.unit} on {line.purchase_order}, line {line.line_item}.
                </p>
              )}
              {line.exact_match.status === "verified" && line.targeted.status === "pending_evidence" && (
                <p className="invoice-next-action">Exact matching found supporting receipts that targeted search missed.</p>
              )}
              {line.follow_up_query && (
                <details className="invoice-query">
                  <summary>View follow-up search</summary>
                  <p>First search supported {line.first_pass_verified} {line.unit}.</p>
                  <p>{line.follow_up_query}</p>
                </details>
              )}
            </article>
          ))}
        </section>
      )}
    </section>
  );
}
