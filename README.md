# MultiRAG

MultiRAG is a React website with a FastAPI backend. It searches Hindi and English PDFs and returns short answers with page citations.

## Research problem and contribution

Multilingual RAG can retrieve a passage on the right topic even when it does not contain the answer. NoMIRACL studies two resulting errors across 18 languages. A system can accept unsupported evidence or miss evidence that is present. MultiRAG applies this problem to local English–Hindi PDF question answering. It checks retrieved passages, selects a short supported answer or abstains, and can translate the answer while retaining the original PDF citation. [NoMIRACL paper](https://aclanthology.org/2024.findings-emnlp.730/)

The companion report contains an abstract, literature review, methodology, evaluation protocol, results, limitations, and material for the final demonstration. [Research report](RESEARCH_REPORT.md)

## Start the website on Windows

Use Python 3.13 and Node.js from the project folder. If `.venv` already exists, start with the install command.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm --prefix frontend ci
.\.venv\Scripts\python.exe main.py
```

Open [MultiRAG](http://127.0.0.1:8000). The launcher builds the website, and FastAPI serves both the website and its local API on port 8000. Press Ctrl+C to stop the server. Use `--api-port` to select a different port.

Upload one or more text-based PDFs in **Documents**. The first upload builds the index and downloads the embedding model if it is absent from the local cache. The embedding model, source PDFs, and index run locally.

### Optional mT5 research API

Download the public mT5-small base model once. The fine-tuned adapter is stored in `models/mt5-qa-adapter`. The base checkpoint takes about 1.2 GB on disk. [Official mT5-small model](https://huggingface.co/google/mt5-small)

```powershell
.\.venv\Scripts\hf.exe download google/mt5-small config.json generation_config.json pytorch_model.bin spiece.model special_tokens_map.json tokenizer_config.json --revision 73fb5dbe4756edadc8fbe8c769b0a109493acf7a --local-dir models/mt5-small
```

The `/ask` research endpoint uses mT5 to select a short phrase from a verified passage. Everyday PDF questions use **Verify evidence** in the app.

Inference runs on CPU without API keys. The local model is intended for short answers such as names, dates, and quantities.

### Choose the answer language

In **Ask PDFs**, choose **Same as question**, **English**, or **Hindi** under **Answer language**. The app can use evidence in either language and the citation shows the original PDF wording. With **Same as question**, a request such as “Answer in Hindi” sets the output language.

For this noncommercial project, download the [NLLB-200 research translation model](https://huggingface.co/facebook/nllb-200-distilled-600M) once from the project folder.

```powershell
.\.venv\Scripts\hf.exe download facebook/nllb-200-distilled-600M --revision f8d333a config.json generation_config.json pytorch_model.bin tokenizer.json tokenizer_config.json special_tokens_map.json sentencepiece.bpe.model --local-dir models/nllb-200-distilled-600M
```

When the model is unavailable or a translation changes a number, the app labels the fallback and shows the original wording.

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

1. **Extract and chunk.** PyMuPDF reads selectable text page by page. The uploader detects English or Hindi from the text and stores 500-character chunks with 50 characters of overlap, together with filename and page metadata. [PyMuPDF documentation](https://pymupdf.readthedocs.io/en/latest/)
2. **Index and retrieve.** Multilingual MiniLM embeds passages and questions. FAISS `IndexFlatIP` ranks normalized vectors. The app reuses eligible vectors during index updates and caches repeated embeddings. [MiniLM checkpoint](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) · [FAISS paper](https://arxiv.org/abs/2401.08281)
3. **Verify and answer.** A logistic-regression classifier with language-specific thresholds checks candidate passages. Sentence matching helps recover short facts. The app also calculates supported late fees and time differences from explicit cited values. [Verifier](src/evidence_gate.py) · [Calculations](backend/calculations.py)
4. **Translate and cite.** NLLB-200 Distilled 600M translates the selected answer locally when its language differs from the selected output language. The citation shows the original PDF passage and page. [NLLB checkpoint](https://huggingface.co/facebook/nllb-200-distilled-600M)
5. **Analyze documents.** The summary and suggested-question tools use retrieved excerpts. Summary excerpts use the PDF’s original language. [Document analysis service](backend/rag_service.py)

Use PDFs with selectable text. Files uploaded through the app are limited to 20 MB.

## Verify evidence locally

In **Ask PDFs**, choose **Verify evidence** and ask about an indexed PDF. The app retrieves up to ten passages by default. A logistic-regression classifier examines each question–passage pair using MiniLM embeddings. The app also checks individual sentences for strong matches when the passage classifier rejects the retrieved text. It displays a short answer with a link to the full passage, or shows the retrieved passages for review when it has insufficient evidence.

This mode uses the bundled classifier weights and the locally cached MiniLM embedding model. It runs without a provider account or API key. It verifies the availability of supporting passages, with thresholds calibrated on NoMIRACL Wikipedia data. For uploaded PDFs, inspect the cited text to confirm the answer.

## Evaluation results

| Component or check | Measurement | Result | Evaluation scope |
| --- | --- | ---: | --- |
| MiniLM + FAISS | Macro source-family Recall@1 and Recall@3 | 95.8% and 100% | 12 PDF questions with source labels |
| Opposite-language retrieval | Required source ranked first | 9/9 | Eligible direct PDF cases with the source indexed in the opposite language |
| Evidence verifier before sentence answer selection | Accepted a labeled source | 6/10 | Direct factual PDF questions in the baseline |
| Standalone logistic-regression classifier | Binary evidence accuracy | 133/240 (55.4%) | Saved NoMIRACL sample. English 71/120 (59.2%) and Hindi 62/120 (51.7%) |
| Verify evidence baseline | Correct answers and abstentions | 12/14 (85.7%) | Initial run was 11/14. One language fallback passed when tested alone |
| Verify evidence after updates | Correct answers and abstentions | 14/14 | 10 direct answers, two calculations, and two correct abstentions on the same PDF test set |
| mT5-small + LoRA research endpoint | Correct answers and abstentions | 2/14 (14.3%) | Both correct abstentions. Zero of ten direct factual answers |
| NLLB translation baseline | Preserved meaning in the requested language | 7/8 (87.5%) | 4/4 English-to-Hindi and 3/4 Hindi-to-English |
| Updated cross-language app checks | Correct answer and original-source citation | 3/3 | Selected-language cases with a source PDF filter |
| Repeated verified requests | Median API response time | 95.4 ms first pass and 6.7 ms on repeat | Five PDF questions on the same local setup. The first-pass and repeat medians exclude the dedicated translation cases |
| Automated regression tests | Passing tests | 51 | Includes upload, indexing, search, language selection, and calculation checks |

The PDF test used nine indexed chunks and was reused during development. Use these figures as demo results. The NoMIRACL classifier experiment and XQuAD answer-extraction pilot use separate protocols. No standalone accuracy scores were recorded for PDF parsing, language detection, or citation resolution. [PDF question key](output/pdf/rag-test-questions.md) · [Baseline outputs](output/model-accuracy-baseline.json) · [Updated demo outputs](output/demo-check.json) · [Research report](RESEARCH_REPORT.md)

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

The pilot model often selects the wrong phrase even when the reference passage is supplied. The script writes all predictions and metrics to `data/evaluation/mt5_qa_results.json`. Use `--results` to write to a different report file.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests
```

Evaluation scripts in `scripts/` cover retrieval, reranking, and cross-language generation and use the datasets specified in those scripts.

## References

| Reference | Relevance to MultiRAG |
| --- | --- |
| Lewis et al. (2020), *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. [Paper](https://arxiv.org/abs/2005.11401) | RAG background |
| Thakur et al. (2024), *Knowing When You Don’t Know*. [Paper](https://aclanthology.org/2024.findings-emnlp.730/) · [NoMIRACL dataset and code](https://github.com/project-miracl/nomiracl) | Evidence assessment and calibration |
| Reimers and Gurevych (2019), *Sentence-BERT*. [Paper](https://aclanthology.org/D19-1410/) · [Multilingual MiniLM checkpoint](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) | Sentence embedding method and exact checkpoint |
| Douze et al. (2024 preprint), *The Faiss Library*. [Paper](https://arxiv.org/abs/2401.08281) | Vector indexing and retrieval |
| Xue et al. (2021), *mT5*. [Paper](https://aclanthology.org/2021.naacl-main.41/) · [mT5-small checkpoint](https://huggingface.co/google/mt5-small) | Optional answer-extraction experiment |
| Hu et al. (2021 preprint), *LoRA*. [Paper](https://arxiv.org/abs/2106.09685) | Adapter fine-tuning |
| Artetxe, Ruder, and Yogatama (2020), *On the Cross-lingual Transferability of Monolingual Representations*. [Paper](https://aclanthology.org/2020.acl-main.421/) · [XQuAD data](https://github.com/google-deepmind/xquad) | Reference-passage extraction evaluation |
| NLLB Team et al. (2022), *No Language Left Behind*. [Paper](https://arxiv.org/abs/2207.04672) · [Distilled 600M checkpoint](https://huggingface.co/facebook/nllb-200-distilled-600M) | Local translation |
| Robertson and Zaragoza (2009), *The Probabilistic Relevance Framework: BM25 and Beyond*. [Paper](https://doi.org/10.1561/1500000019) | Proposed lexical retrieval baseline |

Implementation documentation is available for [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/), [FastAPI](https://fastapi.tiangolo.com/), [React](https://react.dev/), [Vite](https://vite.dev/), and [Streamlit](https://docs.streamlit.io/).
