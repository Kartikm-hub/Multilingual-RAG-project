# MultiRAG

MultiRAG is a React website with a FastAPI backend. It searches Hindi and English documents, returns page-level evidence, and answers short factual questions locally with fine-tuned mT5.

## Start the website on Windows

Use Python 3.13 and Node.js from the project folder. If `.venv` already exists, start with the install command.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm --prefix frontend ci
.\.venv\Scripts\python.exe main.py
```

Open [MultiRAG](http://127.0.0.1:8000). The launcher builds the website, and FastAPI serves both the website and its local API on port 8000. Press Ctrl+C to stop the server. Use `--api-port` to select a different port.

Upload one or more text-based PDFs in **Documents**. The first upload builds the index and downloads the embedding model if it is absent from the local cache. The embedding model, source PDFs, and index run locally. Passage search and invoice verification work with the local index.

### Enable local mT5 answers

Download the public mT5-small base model once. The fine-tuned adapter is stored in `models/mt5-qa-adapter`. The base checkpoint takes about 1.2 GB on disk. [Official mT5-small model](https://huggingface.co/google/mt5-small)

```powershell
.\.venv\Scripts\hf.exe download google/mt5-small config.json generation_config.json pytorch_model.bin spiece.model special_tokens_map.json tokenizer_config.json --revision 73fb5dbe4756edadc8fbe8c769b0a109493acf7a --local-dir models/mt5-small
```

Open **AI Assistant** and select **Local answer (mT5)**. Ask a short factual question about an indexed PDF. FAISS retrieves candidate passages, the evidence verifier ranks passages that pass its cutoff, and mT5 selects a short phrase from the highest-ranked accepted passage. The website links to the cited PDF page. If the pipeline finds no usable answer, it shows the retrieved passages for review.

Inference runs on CPU without API keys. The output uses the source text's language. The local model is intended for short answers such as names, dates, and quantities.

### Frontend development

Run the API once:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Run React from `frontend` for hot reload:

```powershell
cd frontend
npm ci
npm run dev
```

For separate React development, set `VITE_API_URL` when the API is on another port. The previous Streamlit interface is available via `python main.py --streamlit` and shares the same PDF library and FAISS index.

## How the pipeline works

1. PyMuPDF extracts text and page numbers. The uploader stores overlapping chunks with filename, language, and page metadata.
2. Multilingual MiniLM creates embeddings. FAISS ranks passages by similarity to the question.
3. **AI Assistant** can show passages, verify evidence locally, or answer short questions with local mT5. Each source links to a page of the original PDF.
4. **Document Analysis** retrieves excerpts for summaries and comparisons and suggests questions about indexed pages. Excerpts stay in the PDF's original language. **Invoice Verification** compares the billed quantity with delivery evidence.

Use PDFs with selectable text. Files uploaded through the app are limited to 20 MB.

## Verify evidence locally

In **AI Assistant**, choose **Verify evidence**, select English or Hindi for the question, and ask about an indexed PDF. The app retrieves up to ten passages using the existing local search service. A logistic-regression classifier examines each question–passage pair using MiniLM embeddings. The website displays the strongest selected excerpt and its source page when a passage clears the cutoff. If all passages fall below the cutoff, the app withholds an excerpt and lists the retrieved passages for review.

This mode uses the bundled classifier weights and the locally cached MiniLM embedding model. It runs without a provider account or API key. It verifies the availability of supporting passages, with thresholds calibrated on NoMIRACL Wikipedia data. For uploaded PDFs, inspect the cited text to confirm the answer.

### Reproduce the NoMIRACL comparison

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_evidence_gate --download --output data/evaluation/nomiracl_run.json --artifact data/evaluation/nomiracl_run_model.json
```

The benchmark samples 40 questions per language and class from the development split. It uses disjoint questions to fit the classifier and calibrate per-language cutoffs. It then compares the trained verifier, similarity cutoff baselines, and the authors' archived GPT-4 and Mixtral outputs on the same 240 sampled test cases. Use `--test-cap 0` for all complete archived English and Hindi test cases. The benchmark reports false evidence, missed evidence, and invalid archived responses. It measures whether supporting evidence is present in supplied passages. [NoMIRACL paper](https://aclanthology.org/2024.findings-emnlp.730/) · [Authors' archived baselines](https://github.com/project-miracl/nomiracl/tree/main/results/baselines)

In the pilot, the verifier missed evidence in 55.0% of English cases with support and 15.0% of Hindi cases with support. It falsely accepted evidence in 26.7% of English cases without support and 81.7% of Hindi cases without support. These results illustrate the trade-off between finding more supporting passages and making more incorrect accept decisions, especially for Hindi. The full report is saved locally at `data/evaluation/nomiracl_trained_verifier.json`.

### Reproduce the local mT5 experiment

The script compares base mT5-small and its LoRA fine-tuned version using the same constrained decoding and held-out English and Hindi examples from XQuAD. The split keeps each paragraph and its translations together. Both models receive the reference passage, so the scores measure short-answer extraction separately from retrieval and evidence verification. [XQuAD dataset](https://github.com/google-deepmind/xquad)

```powershell
$datasetDir = 'data/evaluation/mt5_inputs'
$datasetRevision = '7d30520c717524000f0d9d2f9c10a069acd9d285'
New-Item -ItemType Directory -Force $datasetDir | Out-Null
foreach ($language in 'en','hi') {
    Invoke-WebRequest "https://raw.githubusercontent.com/google-deepmind/xquad/$datasetRevision/xquad.$language.json" -OutFile "$datasetDir/xquad.$language.json"
}
Set-Content "$datasetDir/revision.txt" $datasetRevision
.\.venv\Scripts\python.exe scripts/train_local_mt5.py --adapter models/mt5-qa-repro
```

The first CPU pilot used 160 training steps with one English and one Hindi example per step. The following results use 24 held-out questions per language.

| Language | Base exact match | Fine-tuned exact match | Base token F1 | Fine-tuned token F1 |
| --- | ---: | ---: | ---: | ---: |
| English | 0.0% | 4.2% | 8.63% | 8.61% |
| Hindi | 0.0% | 4.2% | 2.01% | 4.17% |

The pilot model often selects the wrong phrase even when the reference passage is supplied. The website keeps **Verify evidence** as the default and makes **Local answer (mT5)** available as an experimental mode. The script writes all predictions and metrics to `data/evaluation/mt5_qa_results.json`. Use `--results` to write to a different report file.

## Invoice verification demo

Generate nine sample PDFs in a new folder:

```powershell
.\.venv\Scripts\python.exe scripts/create_invoice_demo.py invoice-demo
```

Upload `Demo Invoice INV-104.pdf` and the sample receipts, leaving out `Demo Receipt GRN-202.pdf` for the first run. Select the invoice in **Invoice Verification**. The first delivery receipt supports 90 of the 100 units billed. Add the second receipt and run verification again to see which methods recover the missing evidence.

The workspace shows **one-pass search**, **targeted follow-up**, and **exact reference matching**. Both RAG methods share a configurable budget of 2 to 30 pages per line. The follow-up prioritizes the exact order and line reference when delivery evidence is incomplete. Exact matching checks all indexed pages. Download the comparison report as JSON.

The **Required PDF fields** panel shows the supported labels. Use one line item per page, positive quantities, and matching units.

## Run tests and the research benchmark

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests
.\.venv\Scripts\python.exe -m scripts.evaluate_invoice_verification --page-budget 6 --output data/evaluation/invoice_benchmark_run.json
```

The benchmark creates six variants of a synthetic invoice, builds temporary FAISS indexes, and records verdict accuracy, quantity accuracy, the matched receipts, and false verifications. Use a new output filename for each run. Other evaluation scripts in `scripts/` cover retrieval, reranking, and cross-language generation and use the datasets specified in those scripts.
