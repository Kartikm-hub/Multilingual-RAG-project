/**
 * MultiRAG Export & Reporting Utility
 * Generates formatted printable PDF documents and markdown reports with academic citations.
 */

export function exportAsPdf({
  title = "Research Report",
  subtitle = "Multilingual RAG Document Intelligence Platform",
  type = "Question Answering",
  language = "English",
  content = "",
  sources = [],
  author = "MultiRAG Academic Intelligence Lab",
}) {
  const printWindow = window.open("", "_blank");
  if (!printWindow) {
    alert("Please allow popups to export the PDF report.");
    return;
  }

  const currentDate = new Date().toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  // Format sources table
  const sourcesHtml =
    sources && sources.length > 0
      ? `
    <div class="sources-section">
      <h3>Retrieved Evidence Citations (${sources.length})</h3>
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>Source Document</th>
            <th>Page</th>
            <th>Relevance</th>
            <th>Cited Passage Excerpt</th>
          </tr>
        </thead>
        <tbody>
          ${sources
            .map(
              (s, i) => `
            <tr>
              <td>${i + 1}</td>
              <td><strong>${escapeHtml(s.source || "Unknown")}</strong></td>
              <td>Page ${s.page ?? "N/A"}</td>
              <td>${s.score ? `${Math.round(s.score * 100)}%` : "N/A"}</td>
              <td class="passage-cell">${escapeHtml(s.text ? s.text.substring(0, 300) + "..." : "Reference match.")}</td>
            </tr>
          `
            )
            .join("")}
        </tbody>
      </table>
    </div>
  `
      : "";

  const html = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>${escapeHtml(title)} - MultiRAG Intelligence Report</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@600;700&family=Noto+Sans+Devanagari:wght@400;500;600&display=swap');
    
    @page {
      size: A4;
      margin: 20mm;
    }
    
    body {
      font-family: 'DM Sans', 'Noto Sans Devanagari', sans-serif;
      color: #1F241E;
      background: #FFFFFF;
      line-height: 1.6;
      font-size: 11pt;
      margin: 0;
      padding: 20px;
    }

    .report-header {
      border-bottom: 2px solid #145A42;
      padding-bottom: 16px;
      margin-bottom: 24px;
    }

    .brand-tag {
      font-size: 9pt;
      font-weight: 700;
      color: #145A42;
      text-transform: uppercase;
      letter-spacing: 1.5px;
      margin-bottom: 6px;
    }

    h1 {
      font-family: 'Playfair Display', serif;
      font-size: 22pt;
      color: #0D3225;
      margin: 0 0 6px;
      line-height: 1.2;
    }

    .subtitle {
      font-size: 11pt;
      color: #555A4F;
      margin: 0 0 14px;
    }

    .metadata-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      font-size: 9pt;
      color: #6C7265;
      padding: 8px 12px;
      background: #F7F5EE;
      border-radius: 4px;
    }

    .metadata-bar span strong {
      color: #1F241E;
    }

    .report-content {
      margin-top: 24px;
      font-size: 11pt;
      white-space: pre-wrap;
      word-break: break-word;
    }

    .sources-section {
      margin-top: 36px;
      padding-top: 18px;
      border-top: 1px solid #DDDCCF;
      page-break-inside: avoid;
    }

    .sources-section h3 {
      font-size: 12pt;
      color: #145A42;
      margin-bottom: 12px;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 9pt;
      margin-top: 8px;
    }

    th {
      text-align: left;
      background: #F7F5EE;
      color: #145A42;
      padding: 8px;
      border-bottom: 1px solid #DDDCCF;
      font-weight: 600;
    }

    td {
      padding: 8px;
      border-bottom: 1px solid #ECEAE0;
      vertical-align: top;
    }

    .passage-cell {
      font-size: 8.5pt;
      color: #42493E;
      font-style: italic;
    }

    .report-footer {
      margin-top: 40px;
      padding-top: 12px;
      border-top: 1px solid #ECEAE0;
      display: flex;
      justify-content: space-between;
      font-size: 8pt;
      color: #8A9082;
    }

    @media print {
      body { padding: 0; }
      .no-print { display: none; }
    }
  </style>
</head>
<body>
  <div class="report-header">
    <div class="brand-tag">MultiRAG Academic Intelligence Platform · ${escapeHtml(type)}</div>
    <h1>${escapeHtml(title)}</h1>
    <p class="subtitle">${escapeHtml(subtitle)}</p>
    <div class="metadata-bar">
      <span><strong>Date:</strong> ${escapeHtml(currentDate)}</span>
      <span><strong>Language:</strong> ${escapeHtml(language)}</span>
      <span><strong>Analyst:</strong> ${escapeHtml(author)}</span>
      <span><strong>Verification:</strong> FAISS Dense Vector Grounded</span>
    </div>
  </div>

  <div class="report-content">
${escapeHtml(content)}
  </div>

  ${sourcesHtml}

  <div class="report-footer">
    <span>MultiRAG System for Cross-Language Question Answering</span>
    <span>Grounded in Peer-Reviewed Corpus Evidence</span>
  </div>

  <script>
    window.onload = function() {
      setTimeout(function() {
        window.print();
      }, 400);
    };
  </script>
</body>
</html>
  `;

  printWindow.document.open();
  printWindow.document.write(html);
  printWindow.document.close();
}

/**
 * Download as markdown file
 */
export function exportAsMarkdown({
  title = "MultiRAG Report",
  filename = "multirag_report.md",
  content = "",
  sources = [],
  metadata = {},
}) {
  let md = `# ${title}\n\n`;
  md += `> Generated on ${new Date().toLocaleString()} by MultiRAG Document Intelligence Platform\n\n`;

  if (Object.keys(metadata).length > 0) {
    md += `### Metadata\n`;
    for (const [k, v] of Object.entries(metadata)) {
      md += `- **${k}**: ${v}\n`;
    }
    md += `\n---\n\n`;
  }

  md += `## Synthesis\n\n${content}\n\n`;

  if (sources && sources.length > 0) {
    md += `## Evidence Citations (${sources.length})\n\n`;
    sources.forEach((s, i) => {
      md += `### ${i + 1}. ${s.source} (Page ${s.page ?? "N/A"})\n`;
      if (s.score) {
        md += `- **Relevance Score**: ${(s.score * 100).toFixed(1)}%\n`;
      }
      if (s.text) {
        md += `\n> ${s.text.trim()}\n\n`;
      }
    });
  }

  const blob = new Blob([md], { type: "text/markdown;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.setAttribute("href", url);
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
