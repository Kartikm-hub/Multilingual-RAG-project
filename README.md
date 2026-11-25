# Multilingual RAG System for Cross-Lingual Question Answering

A research-oriented college project that will eventually let users ask questions in **Hindi or English**, retrieve evidence from documents in either language, and return answers with **source citations**.

> **Day 1 status:** Document processing pipeline only (load → clean → chunk → save JSON).  
> Multilingual embeddings, vector search, LLM answers, and Streamlit UI are **planned**, not implemented yet.

---

## Problem statement

Useful knowledge is often split across Hindi and English PDFs. A student may ask in Hindi while the best evidence is in an English report (or the reverse). This project builds a multilingual RAG pipeline to bridge that gap with transparent, explainable components.

## Project objectives (full project)

1. Organize Hindi and English PDFs  
2. Extract text and preserve page metadata  
3. Clean text without damaging Devanagari  
4. Chunk text with source metadata  
5. Create multilingual embeddings  
6. Store and search vectors (FAISS)  
7. Retrieve cross-lingual evidence  
8. Generate answers with an LLM  
9. Show citations (document + pages)  
10. Provide a Streamlit interface  

## Day 1 scope (implemented now)

| Done today | Not today |
|------------|-----------|
| PDF page extraction (PyMuPDF) | Embeddings |
| Unicode-safe text cleaning | FAISS / retrieval |
| Character-based chunking + metadata | LLM answers |
| JSON export of chunks | Streamlit UI |
| pytest coverage | OCR for scanned PDFs |

## Technology stack (Day 1)

- Python 3.13+
- PyMuPDF (`pymupdf`) for PDF text extraction
- pytest for tests
- pathlib / json / unicodedata from the standard library

**Intentionally avoided for Day 1:** LangChain, LlamaIndex, embedding models, vector DBs, LLM APIs.

## Folder structure

```
multilingual RAG/
├── data/
│   ├── raw/
│   │   ├── hindi/          # Place Hindi PDFs here
│   │   └── english/        # Place English PDFs here
│   └── processed/          # Generated chunk JSON (gitignored)
├── src/
│   ├── ingestion/pdf_loader.py
│   ├── processing/chunker.py
│   └── utils/text_cleaner.py
├── scripts/
│   ├── process_documents.py
│   └── create_sample_pdfs.py   # optional synthetic demos
├── tests/
├── backend/                 # Legacy scaffold from earlier setup (not used by Day 1 script)
├── requirements.txt
├── README.md
├── .env.example
└── main.py
```

### Why keep `backend/`?

An earlier scaffold created `backend/`. Today's required layout uses `src/`. The Day 1 pipeline uses **`src/` only**. `backend/` is left in place so older files are not silently deleted; you can ignore it for now.

## Data flow (Day 1)

```
PDF (hi/en)
  -> pdf_loader.load_pdf()        # page records + metadata
  -> text_cleaner.clean_text()    # safe whitespace / NFC cleanup
  -> chunker.chunk_pages()        # overlapping chunks + page_numbers
  -> data/processed/*.json        # UTF-8, ensure_ascii=False
```

### How metadata supports citations later

Each chunk stores `document_id`, `document_name`, `language`, and `page_numbers`.  
When the future RAG system answers a question, it can cite evidence like:

> Source: `sample_renewable_energy_en.pdf`, pages `[1, 2]`

## Chunking note (token vs character)

Target size is ~**500 tokens** with ~**75 tokens** overlap.

Day 1 uses a **character approximation** (`4` characters ≈ `1` token):

- chunk size ≈ 2000 characters  
- overlap ≈ 300 characters  

This avoids downloading a tokenizer model. It is **not** identical to true token counts, especially for Hindi. Day 2+ should evaluate real token lengths.

## Windows setup

```powershell
cd "C:\multilingual RAG"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If script activation is blocked:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Add Hindi and English PDFs

1. Prefer selectable-text PDFs from government / university / research sites.  
2. Copy Hindi PDFs into `data/raw/hindi/`  
3. Copy English PDFs into `data/raw/english/`  
4. See `data/raw/README.md` for subject suggestions  

Optional practice files (synthetic, not real sources):

```powershell
python scripts/create_sample_pdfs.py
```

## Run the Day 1 pipeline

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/process_documents.py
```

Example summary:

```
Found 2 PDF(s). Processing...
[1/2] sample_jalvayu_hi.pdf (language=hi)
  OK: pages=2 ..., chunks=1
  Saved: data/processed/doc_001_chunks.json
...
SUMMARY
  Processed successfully: 2
```

Inspect JSON:

```powershell
Get-Content .\data\processed\doc_001_chunks.json -Encoding UTF8
```

## Run tests

```powershell
pytest -q
```

Tests create temporary PDFs and do not need the internet.

## Known limitations (Day 1)

- No embeddings / retrieval / answers yet  
- Character chunking ≠ token chunking  
- No OCR for scanned image PDFs  
- Language comes from folder / argument, not auto-detection  
- Real corpus PDFs must be collected manually for the final demo  

## Planned Day 2

1. Load a multilingual sentence-embedding model  
2. Embed all chunks (Hindi + English)  
3. Store vectors + metadata  
4. Run first cross-lingual similarity experiments  

## Git notes

Already initialized locally. Suggested first commit (when you ask for it):

```powershell
git status
git add src scripts tests requirements.txt README.md .gitignore .env.example main.py data/raw/README.md
git commit -m "Add Day 1 document processing pipeline"
```

Do **not** commit:

- `.venv/`
- `.env`
- `data/processed/*.json`
- large/private PDFs (ignored by `.gitignore`)

Do **not** push to GitHub unless you explicitly ask.

## Beginner explainers

| File | What to tell your mentor |
|------|---------------------------|
| `pdf_loader.py` | Reads each PDF page and keeps the file name + page number |
| `text_cleaner.py` | Tidies whitespace without damaging Hindi characters |
| `chunker.py` | Splits long text into overlapping pieces for later search |
| `process_documents.py` | Runs the full Day 1 pipeline and saves JSON |
