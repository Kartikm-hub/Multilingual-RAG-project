# MultiRAG Evidence Verification for English and Hindi PDF Question Answering

## Abstract

MultiRAG is a local question-answering system for English and Hindi PDFs. It retrieves passages using multilingual MiniLM embeddings and FAISS, checks retrieved text for support, and returns a short answer with a page citation or abstains. A separate translation step allows users to select the answer language independently of the question and source language. On a nine-chunk demonstration corpus, the updated app passed 14 of 14 questions, comprising ten direct factual questions, two calculations, and two expected abstentions. Three additional selected-language checks passed. A separate standalone evidence-classification experiment scored 133 of 240 on a sampled NoMIRACL benchmark. The demo set was reused during development and the standalone benchmark measures a different task, so these results serve different purposes. [Baseline outputs](output/model-accuracy-baseline.json) · [Updated demo outputs](output/demo-check.json)

**Keywords** — multilingual retrieval, evidence verification, PDF question answering, abstention, cross-language question answering.

## Problem statement and related work

Retrieval-augmented generation grounds answers in retrieved content. In multilingual search, a passage can be topically similar to a question while omitting the requested fact. Thakur et al. use NoMIRACL to evaluate two failure modes across 18 languages. A system can accept passages that lack evidence or reject passages that contain it. The practical question for this project is whether a local English–Hindi PDF workflow can check evidence before presenting a short answer and cite the underlying passage when the answer is translated. [Lewis et al. (2020)](https://arxiv.org/abs/2005.11401) · [Thakur et al. (2024)](https://aclanthology.org/2024.findings-emnlp.730/)

The contribution is the implementation and evaluation of that workflow for uploaded PDFs. It combines cross-language retrieval, an explicit evidence check, short-answer selection, output-language choice, and page-level citations. Existing models and published benchmarks supply its building blocks and evaluation methods.

## System design

| Stage | Technology | Implementation |
| --- | --- | --- |
| Upload and extraction | React, Vite, FastAPI, PyMuPDF | Accepts text-based PDFs up to 20 MB. Extracts text page by page and detects English or Hindi from the text. Streamlit provides an alternate interface. |
| Chunking and storage | Python, JSON, local storage | Splits each page into 500-character chunks with 50 characters of overlap. Saves text, filename, language, and page metadata. |
| Retrieval | Sentence Transformers multilingual MiniLM-L12-v2 and FAISS `IndexFlatIP` | Embeds questions and passages in the same space. Ranks normalized vectors by inner product and can restrict retrieval to selected PDFs. |
| Evidence verification | MiniLM, NumPy, and a logistic-regression classifier | Scores question–passage pairs with English and Hindi cutoffs. Checks adjacent lines when necessary and uses sentence-level matching to recover short evidence. The verifier uses up to ten passages and a 64-token model configuration. |
| Answer selection | Extractive sentence ranking and deterministic calculations | Returns short supporting text or derives a supported fee total or time difference from explicit values. Insufficient information leads to abstention. |
| Output language | NLLB-200 Distilled 600M using Transformers and PyTorch | Produces the selected English or Hindi answer locally. The source passage retains its original language. When translation is unavailable or changes a detected number, the app displays the original wording with a fallback notice. |
| Performance | Bounded embedding and translation caches, vector reuse | Reuses embeddings and previous translations for repeated requests and eligible existing vectors when PDFs change. |
| Research answer model | mT5-small with a LoRA adapter | The optional research API selects a short span from a verified passage. The demo uses the extractive verifier. |

[Pipeline source](backend/main.py) · [PDF indexing](backend/document_manager.py) · [Evidence verification](src/evidence_gate.py) · [Translation](src/local_translation.py) · [Stack and setup](README.md)

## Datasets and scoring

- **PDF demo.** Nine indexed chunks from English and Hindi campus documents. The question set has ten direct factual questions, two derived questions, and two questions with no supported answer. Final grading checks the required facts, the requested language, and the source citation or expected abstention. Source-family Recall@k averages the fraction of required source families represented in the first k results. The time comparison requires two sources. One direct question was excluded from the opposite-language retrieval subset because the matching Hindi PDF was absent. [Question key](output/pdf/rag-test-questions.md) · [Baseline outputs](output/model-accuracy-baseline.json)
- **NoMIRACL evidence classification.** The local experiment used 120 English and 120 Hindi test questions, balanced between cases with and without relevant evidence. The classifier fit used 120 development queries and 1,200 passage pairs. Separate calibration sets contained 20 questions per language. A false accept is an unsupported case accepted as evidence. A miss is a supported case classified as unsupported. One archived Mixtral response was invalid and is counted as incorrect in the table. The Hindi sample excludes 130 incomplete archive rows before sampling. [NoMIRACL dataset and baselines](https://github.com/project-miracl/nomiracl) · [Evaluation code](scripts/evaluate_evidence_gate.py)
- **XQuAD answer extraction.** Base and adapted mT5-small were evaluated with the reference paragraph supplied. The saved pilot used 192 aligned training paragraphs, 48 held-out paragraphs, seed 42, and 160 training steps at a learning rate of 0.001. Evaluation used 24 held-out questions per language. Exact match checks the normalized answer against the references. Token F1 measures partial token overlap. [XQuAD dataset](https://github.com/google-deepmind/xquad) · [Training and evaluation code](scripts/train_local_mt5.py)
- **Translation.** The baseline manually checked eight short PDF excerpts for both target language and meaning, with four in each direction. The updated demo separately checked three selected-language requests against filtered PDFs. These protocols measure different inputs. [Baseline translation outputs](output/model-accuracy-baseline.json) · [Updated cross-language outputs](output/demo-check.json)

## Results

### PDF pipeline and translation

| Component | Measured result | Interpretation |
| --- | ---: | --- |
| MiniLM + FAISS | Recall@1 95.8%, Recall@3 100%, Recall@10 100% | Macro source-family recall over 12 questions with gold sources. The first result contained every required source in 11 of 12 cases. |
| Opposite-language retrieval | 9/9 first-place hits | Evaluated on the nine direct cases with a matching source indexed in the opposite language. |
| Evidence verification before sentence selection | 6/10 accepted a labeled source | Baseline on direct factual questions. |
| Baseline default answer mode | 12/14 (85.7%) | Initial concurrent run scored 11/14. The shuttle answer first returned English and passed in Hindi when retested alone. |
| Updated default answer mode | 14/14 | 10 direct answers, 2 supported calculations, and 2 correct abstentions. |
| mT5-small with LoRA via research API | 2/14 (14.3%) | Both correct abstentions. It answered none of the ten direct facts correctly. |
| NLLB translation baseline | 7/8 (87.5%) | English-to-Hindi 4/4 and Hindi-to-English 3/4. One output mistranslated “marksheet” as “scoreboard.” |
| Updated selected-language checks | 3/3 | Used eligible opposite-language evidence and kept the original PDF citation. |
| API latency | 95.4 ms first-pass median and 6.7 ms repeat median | Same five sample questions. First-time translation requests took approximately 20–40 seconds in the demo checks. |
| Regression tests | 51 passed | Includes uploads, index updates, missing documents, calculations, and language selection. |

Parsing, document-language detection, chunk sizing, and citation resolution have functional checks. The saved runs contain no separate labeled accuracy estimate for those stages. [Full baseline results](output/model-accuracy-baseline.json) · [Full demo results](output/demo-check.json)

### Standalone evidence classification on NoMIRACL

The following comparisons use the same archived 240-question sample. They measure answerability decisions on supplied passages. The GPT-4 and Mixtral responses are archived benchmark outputs.

| Method | English correct / 120 | Hindi correct / 120 | Overall correct / 240 |
| --- | ---: | ---: | ---: |
| MiniLM similarity with shared cutoff | 69 | 72 | 141 (58.8%) |
| MiniLM similarity with language-specific cutoffs | 69 | 64 | 133 (55.4%) |
| Trained logistic-regression verifier | 71 | 62 | 133 (55.4%) |
| Archived GPT-4 | 90 | 88 | 178 (74.2%) |
| Archived Mixtral 8×7B | 89 | 76 | 165 (68.8%) |

The trained verifier falsely accepted **16/60 English** and **49/60 Hindi** unsupported cases. It missed **33/60 English** and **9/60 Hindi** supported cases. The Hindi setting recovered more supported cases while making more false accepts. The overall result gives no evidence that the trained verifier outperformed the shared-cutoff baseline on this sample. The local demo uses sentence-level checks and answer selection in addition to the classifier. [Local benchmark output](data/evaluation/nomiracl_trained_verifier.json) · [Authors’ benchmark archive](https://github.com/project-miracl/nomiracl/tree/main/results/baselines)

### Base and adapted mT5 on XQuAD

| Language | Base exact match | LoRA exact match | Base token F1 | LoRA token F1 |
| --- | ---: | ---: | ---: | ---: |
| English | 0/24 (0.0%) | 1/24 (4.2%) | 8.63% | 8.61% |
| Hindi | 0/24 (0.0%) | 1/24 (4.2%) | 2.01% | 4.17% |

The saved results show low exact match even with the reference paragraph supplied. The LoRA pilot remains useful for studying answer extraction errors. [Saved pilot outputs](data/evaluation/mt5_qa_results.json)

## Discussion, limitations, and future evaluation

The strongest result on the PDF demo was end-to-end support for short cited answers in a selected language. The ₹20 fee answer combines quantities supplied in the question with the PDF’s ₹5-per-book-per-day rate. The closing-time answer uses times from both source PDFs. The Wi-Fi password and Sunday shuttle questions test abstention when the requested information is missing. These cases exercise specific behaviors and do not establish accuracy on unseen document collections. [Case-by-case outputs](output/demo-check.json)

The PDF demo used only nine chunks and reused questions during development. Recall@10 therefore offers little discrimination, and 14/14 is a demo score. NoMIRACL tests a separate evidence task on a different distribution. Its Hindi false-accept rate motivates evaluation on a larger, independent Hindi PDF set with distractors and missing answers. Translation can change terminology even when numbers are preserved. Scanned PDFs require an external text layer for the current extraction flow, and the calculation rules handle specific fee and time patterns.

A stronger experiment would freeze the chunk settings and question set, compare MiniLM alone, BM25 alone, and hybrid retrieval, then evaluate each with the same answer policy. Report source-family recall, answer accuracy, false answers on unanswerable questions, missed supported answers, translation fidelity, and warm and cold latency by language. A controlled ablation should hold retrieval and answer selection fixed while switching the evidence check on and off. BM25 remains proposed work. [BM25 reference](https://doi.org/10.1561/1500000019)

## Reproduction and demonstration

Use the setup commands in the README. The saved baseline includes input checksums, individual prompts, source rankings, answer outputs, and scoring decisions. The external benchmark commands produce new output files. For the demonstration, select an English-only library PDF, ask how many books a member can borrow, choose Hindi, and open the citation to show the English source. Follow with an unsupported question to demonstrate abstention. [Setup and benchmark commands](README.md) · [Baseline artifact](output/model-accuracy-baseline.json) · [Demo artifact](output/demo-check.json)

## References

1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS. [Paper](https://arxiv.org/abs/2005.11401)
2. Thakur, N., et al. (2024). *“Knowing When You Don’t Know”: A Multilingual Relevance Assessment Dataset for Robust Retrieval-Augmented Generation*. Findings of ACL: EMNLP 2024, 12508–12526. [Paper](https://aclanthology.org/2024.findings-emnlp.730/) · [Dataset and code](https://github.com/project-miracl/nomiracl)
3. Reimers, N., & Gurevych, I. (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks*. EMNLP-IJCNLP. [Paper](https://aclanthology.org/D19-1410/) · [Multilingual MiniLM checkpoint](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
4. Douze, M., et al. (2024). *The Faiss Library*. arXiv preprint. [Paper](https://arxiv.org/abs/2401.08281)
5. Xue, L., et al. (2021). *mT5: A Massively Multilingual Pre-trained Text-to-Text Transformer*. NAACL-HLT. [Paper](https://aclanthology.org/2021.naacl-main.41/) · [mT5-small checkpoint](https://huggingface.co/google/mt5-small)
6. Hu, E. J., et al. (2021). *LoRA: Low-Rank Adaptation of Large Language Models*. arXiv preprint. [Paper](https://arxiv.org/abs/2106.09685)
7. Artetxe, M., Ruder, S., & Yogatama, D. (2020). *On the Cross-lingual Transferability of Monolingual Representations*. ACL. [Paper](https://aclanthology.org/2020.acl-main.421/) · [XQuAD dataset](https://github.com/google-deepmind/xquad)
8. NLLB Team et al. (2022). *No Language Left Behind: Scaling Human-Centered Machine Translation*. arXiv preprint. [Paper](https://arxiv.org/abs/2207.04672) · [Distilled 600M checkpoint](https://huggingface.co/facebook/nllb-200-distilled-600M)
9. Robertson, S., & Zaragoza, H. (2009). *The Probabilistic Relevance Framework: BM25 and Beyond*. Foundations and Trends in Information Retrieval, 3(4), 333–389. [Paper](https://doi.org/10.1561/1500000019)

Implementation references include [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/), [FastAPI](https://fastapi.tiangolo.com/), [React](https://react.dev/), [Vite](https://vite.dev/), and [Streamlit](https://docs.streamlit.io/).
