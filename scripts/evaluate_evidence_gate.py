"""Calibrate and evaluate a multilingual evidence gate on NoMIRACL."""

import gzip
import json
import os
import random
import re
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

import numpy as np
import requests
import torch
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression

from src.evidence_gate import MAX_TOKENS, has_evidence, pair_features
from src.retriever import MODEL_NAME


LANGUAGES = {"en": "english", "hi": "hindi"}
SUBSETS = ("non_relevant", "relevant")
DATASET_REVISION = "ecd08778d0426a5ca28ac99763b0c9ddc2c78e68"
BASELINE_REVISION = "9c787daa077ffff9c22395442b91de944256b2f1"
BASELINES = {"gpt-4-azure": "NoMIRACL GPT-4", "Mixtral-8x7B-Instruct-v0.1": "NoMIRACL Mixtral 8x7B"}


def download_inputs(root):
    dataset = f"https://huggingface.co/datasets/miracl/nomiracl/resolve/{DATASET_REVISION}/data"
    repository = f"https://raw.githubusercontent.com/project-miracl/nomiracl/{BASELINE_REVISION}/results/baselines"
    for code, language in LANGUAGES.items():
        urls = {"corpus.jsonl.gz": f"{dataset}/{language}/corpus.jsonl.gz"}
        for subset in SUBSETS:
            for group in ("topics", "qrels"):
                name = f"{group}/dev.{subset}.tsv"
                urls[name] = f"{dataset}/{language}/{name}"
            urls[f"outputs/{subset}.jsonl"] = f"{repository}/{subset}/{code}.test.vanilla_prompt.jsonl"
        for filename, url in urls.items():
            path = root / code / filename
            if path.is_file() and path.stat().st_size:
                continue
            response = requests.get(url, timeout=(15, 90))
            response.raise_for_status()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(response.content)


def parse_archived_prompt(prompt):
    _, question_marker, content = prompt.partition("\n\nQUESTION:\n")
    question, context_marker, context = content.partition("\n\nCONTEXTS:\n")
    passages, output_marker, _ = context.rpartition("\n\nOUTPUT:")
    if not all((question_marker, context_marker, output_marker)):
        raise ValueError("The archived NoMIRACL prompt format has changed.")
    return question.strip(), [text.strip() for text in re.split(r"(?m)^\[\d+\] +", passages)[1:]]


def archived_decision(output):
    # Mirror the NoMIRACL authors' VanillaTemplate postprocessing for the archived outputs.
    output = output.replace("\n", " ").replace("\t", " ").lower()
    positive = "yes, answer is present"
    negative = "i don't know"
    if positive in output and negative in output:
        return True if len(re.findall(r"\byes, answer is present\b", output)) > 1 else None
    if negative in output:
        return False
    if positive in output or "answer is present" in output:
        return True
    if "answer is not present" in output:
        return False
    if len(output) < 10 and re.search(r"\[\d+\]", output):
        return True
    return None


def load_cases(folder, dev_cap, test_cap):
    test = []
    test_ids = set()
    incomplete = 0
    for subset in SUBSETS:
        with (folder / "outputs" / f"{subset}.jsonl").open(encoding="utf-8") as file:
            for line in file:
                row = json.loads(line)
                test_ids.add(row["query_id"])
                outputs = row.get("results") or {}
                if not isinstance(row.get("prompt"), str) or any(not isinstance(outputs.get(key), str) for key in BASELINES):
                    incomplete += 1
                    continue
                question, passages = parse_archived_prompt(row["prompt"])
                if len(passages) != len(row["docids"]) or not passages:
                    raise ValueError(f"Unexpected passage count in {row['query_id']}.")
                test.append({
                    "query_id": row["query_id"], "question": question, "passages": passages,
                    "relevant": subset == "relevant",
                    "archived": {name: archived_decision(row["results"][name]) for name in BASELINES},
                })

    test_questions = {case["question"] for case in test}
    if test_cap:
        sampled_test = []
        for relevant in (False, True):
            pool = [case for case in test if case["relevant"] == relevant]
            sampled_test.extend(random.Random(42).sample(pool, min(test_cap, len(pool))))
        test = sampled_test
    dev = []
    for subset in SUBSETS:
        relevant = subset == "relevant"
        topics = dict(line.rstrip("\r\n").split("\t", 1) for line in
                      (folder / "topics" / f"dev.{subset}.tsv").read_text(encoding="utf-8").splitlines())
        qrels = defaultdict(list)
        with (folder / "qrels" / f"dev.{subset}.tsv").open(encoding="utf-8") as file:
            for line in file:
                query_id, _, docid, relevance = line.split()
                qrels[query_id].append((docid, int(relevance)))
        eligible = [key for key in sorted(topics) if key not in test_ids and topics[key].strip() not in test_questions]
        sample = random.Random(42).sample(eligible, min(dev_cap, len(eligible)))
        for index, key in enumerate(sample):
            candidates = qrels[key][:10]
            if not candidates or any(label == 1 for _, label in candidates) != relevant:
                raise ValueError(f"Missing or inconsistent judgments for {key}.")
            dev.append({
                "query_id": key, "question": topics[key].strip(), "relevant": relevant,
                "docids": [docid for docid, _ in candidates],
                "labels": [label for _, label in candidates],
                "calibration": index % 4 == 0,
            })

    needed = {docid for case in dev for docid in case["docids"]}
    corpus = {}
    with gzip.open(folder / "corpus.jsonl.gz", "rt", encoding="utf-8") as file:
        for line in file:
            passage = json.loads(line)
            docid = passage["docid"]
            if docid in needed:
                corpus[docid] = f"{passage['title'].strip()}: {passage['text'].strip()}"
    for case in dev:
        case["passages"] = [corpus[docid] for docid in case.pop("docids")]
    return dev, test, incomplete


def score_cases(model, cases):
    text_ids = {}
    for case in cases:
        for text in (case["question"], *case["passages"]):
            if text not in text_ids:
                text_ids[text] = len(text_ids)
    print(f"Embedding {len(text_ids):,} distinct questions and passages", flush=True)
    vectors = model.encode(list(text_ids), batch_size=64, normalize_embeddings=True,
                           convert_to_numpy=True, show_progress_bar=True)
    for case in cases:
        query = vectors[text_ids[case["question"]]]
        candidates = vectors[[text_ids[text] for text in case["passages"]]]
        case["score"] = float((candidates @ query).max())
        case["features"] = pair_features(query, candidates)


def measure(cases, decisions):
    counts = defaultdict(int)
    for case, decision in zip(cases, decisions, strict=True):
        label = "relevant" if case["relevant"] else "non_relevant"
        counts[label] += 1
        if decision is None:
            counts[f"invalid_{label}"] += 1
        elif decision != case["relevant"]:
            counts["missed_evidence" if case["relevant"] else "false_evidence"] += 1
    return {
        "hallucination_rate": counts["false_evidence"] / counts["non_relevant"],
        "missed_evidence_rate": counts["missed_evidence"] / counts["relevant"],
        "non_relevant_cases": counts["non_relevant"], "relevant_cases": counts["relevant"],
        "invalid_non_relevant": counts["invalid_non_relevant"], "invalid_relevant": counts["invalid_relevant"],
        "false_evidence": counts["false_evidence"], "missed_evidence": counts["missed_evidence"],
    }


def fit_cutoff(dev, field="score"):
    scores = np.array([case[field] for case in dev])
    relevant = np.array([case["relevant"] for case in dev], dtype=bool)
    distinct = np.unique(scores)
    candidates = np.r_[distinct[0] - 1, (distinct[:-1] + distinct[1:]) / 2, distinct[-1] + 1]

    def objective(cutoff):
        false_evidence = np.mean(scores[~relevant] >= cutoff)
        missed_evidence = np.mean(scores[relevant] < cutoff)
        return (false_evidence + missed_evidence) / 2, false_evidence

    return float(min(candidates, key=objective))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=Path("data/evaluation/nomiracl_inputs"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dev-cap", type=int, default=40)
    parser.add_argument("--test-cap", type=int, default=60, help="Examples per language and class; 0 uses the full archive")
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--offline-model", action="store_true")
    args = parser.parse_args()
    if args.dev_cap < 4 or args.test_cap < 0 or args.output.exists() or args.artifact.exists():
        parser.error("Use at least four development cases per class, a nonnegative test cap, and new output files.")
    if args.download:
        download_inputs(args.inputs)
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    dev_by_language, test_by_language, excluded = {}, {}, {}
    for language in LANGUAGES:
        dev, test, incomplete = load_cases(args.inputs / language, args.dev_cap, args.test_cap)
        print(f"{language}: {len(dev)} development and {len(test)} archived test cases ({incomplete} incomplete archive rows excluded)", flush=True)
        dev_by_language[language], test_by_language[language] = dev, test
        excluded[language] = incomplete

    model = SentenceTransformer(MODEL_NAME, local_files_only=args.offline_model)
    model.max_seq_length = MAX_TOKENS
    for language in LANGUAGES:
        score_cases(model, dev_by_language[language] + test_by_language[language])

    training = [case for dev in dev_by_language.values() for case in dev if not case["calibration"]]
    calibration = {language: [case for case in dev if case["calibration"]] for language, dev in dev_by_language.items()}
    classifier = LogisticRegression(C=1.0, class_weight="balanced", solver="liblinear", random_state=42)
    classifier.fit(np.vstack([case["features"] for case in training]),
                   [label for case in training for label in case["labels"]])
    for cases in (*calibration.values(), *test_by_language.values()):
        for case in cases:
            case["verifier_score"] = float(classifier.decision_function(case["features"]).max())
    pooled = fit_cutoff([case for cases in calibration.values() for case in cases])
    cutoffs = {language: fit_cutoff(cases) for language, cases in calibration.items()}
    verifier_cutoffs = {language: fit_cutoff(cases, "verifier_score") for language, cases in calibration.items()}
    results = {
        "paper": "https://aclanthology.org/2024.findings-emnlp.730/",
        "dataset_revision": DATASET_REVISION, "baseline_revision": BASELINE_REVISION,
        "embedding_model": MODEL_NAME, "dev_sample_seed": 42, "dev_cap_per_subset": args.dev_cap,
        "test_cap_per_subset": args.test_cap, "max_tokens": MAX_TOKENS, "incomplete_archive_rows": excluded,
        "training_queries": len(training),
        "training_pairs": sum(len(case["labels"]) for case in training),
        "calibration_counts": {language: len(cases) for language, cases in calibration.items()},
        "verifier_cutoffs": verifier_cutoffs,
        "cutoffs": {"shared": pooled, **cutoffs}, "languages": {},
    }
    for language, cases in test_by_language.items():
        methods = {
            "Shared cutoff": measure(cases, (has_evidence(case["score"], pooled) for case in cases)),
            "Language-specific cutoff": measure(cases, (has_evidence(case["score"], cutoffs[language]) for case in cases)),
            "Trained verifier": measure(cases, (has_evidence(case["verifier_score"], verifier_cutoffs[language]) for case in cases)),
            **{label: measure(cases, (case["archived"][key] for case in cases)) for key, label in BASELINES.items()},
        }
        results["languages"][language] = {
            "methods": methods,
            "cases": [{key: case[key] for key in ("query_id", "relevant", "score", "verifier_score", "archived")} for case in cases],
        }
        for method, metrics in methods.items():
            print(f"{language} {method}: false evidence {metrics['hallucination_rate']:.1%}, "
                  f"missed evidence {metrics['missed_evidence_rate']:.1%}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(results, file, indent=2)
        file.write("\n")
    args.artifact.parent.mkdir(parents=True, exist_ok=True)
    with args.artifact.open("x", encoding="utf-8") as file:
        json.dump({"embedding_model": MODEL_NAME, "max_tokens": MAX_TOKENS,
                   "cutoffs": verifier_cutoffs, "weights": classifier.coef_[0].tolist(),
                   "intercept": float(classifier.intercept_[0]), "dataset_revision": DATASET_REVISION}, file, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
