import csv
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sentence_transformers import CrossEncoder
from src.retriever import Retriever


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "multilingual_rag_evaluation_dataset.json"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "reranker_evaluation_results.csv"
)

RERANKER_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
RETRIEVAL_TOP_K = 7
FINAL_TOP_K = 3


def load_dataset():
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def get_relevant_sources(item):
    """Read relevant-source information when available."""
    value = item.get(
        "expected_sources",
        item.get("relevant_sources", item.get("expected_source", []))
    )

    if isinstance(value, str):
        return [value] if value else []

    if isinstance(value, list):
        return value

    return []


def main():
    print("Loading evaluation dataset...")
    dataset = load_dataset()

    print(f"Evaluation questions: {len(dataset)}")

    print("\nLoading baseline retriever...")
    retriever = Retriever()

    print("\nLoading multilingual reranker...")
    reranker = CrossEncoder(RERANKER_NAME)

    rows = []

    for number, item in enumerate(dataset, start=1):
        question = item["question"]

        print(f"\n[{number}/{len(dataset)}] {question}")

        start = time.perf_counter()
        baseline_results = retriever.search(
            question,
            top_k=RETRIEVAL_TOP_K
        )
        retrieval_seconds = time.perf_counter() - start

        pairs = [
            (question, result["text"])
            for result in baseline_results
        ]

        if pairs:
            start = time.perf_counter()
            scores = reranker.predict(pairs)
            reranking_seconds = time.perf_counter() - start

            reranked_results = [
                result
                for result, score in sorted(
                    zip(baseline_results, scores),
                    key=lambda pair: float(pair[1]),
                    reverse=True
                )
            ]
        else:
            reranked_results = []
            reranking_seconds = 0.0

        final_results = reranked_results[:FINAL_TOP_K]
        relevant_sources = get_relevant_sources(item)

        baseline_sources = [
            result["source"] for result in baseline_results[:FINAL_TOP_K]
        ]

        reranked_sources = [
            result["source"] for result in final_results
        ]

        expected_source_found = (
            any(
                expected.lower() in source.lower()
                or source.lower() in expected.lower()
                for expected in relevant_sources
                for source in reranked_sources
            )
            if relevant_sources
            else None
        )

        rows.append({
            "id": item.get("id", ""),
            "question": question,
            "category": item.get("category", ""),
            "baseline_top3_sources": " | ".join(baseline_sources),
            "reranked_top3_sources": " | ".join(reranked_sources),
            "expected_sources": " | ".join(relevant_sources),
            "expected_source_found_top3": expected_source_found,
            "retrieval_seconds": round(retrieval_seconds, 4),
            "reranking_seconds": round(reranking_seconds, 4),
        })

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_PATH.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=rows[0].keys()
        )
        writer.writeheader()
        writer.writerows(rows)

    print("\nEvaluation completed.")
    print(f"Results saved to: {OUTPUT_PATH}")
    print(f"Questions evaluated: {len(rows)}")

    measurable = [
        row for row in rows
        if row["expected_source_found_top3"] is not None
    ]

    if measurable:
        hits = sum(
            row["expected_source_found_top3"] is True
            for row in measurable
        )

        print(
            "Reranked top-3 source hit rate: "
            f"{hits}/{len(measurable)} "
            f"({hits / len(measurable):.1%})"
        )
    else:
        print(
            "Expected source fields were not recognized. "
            "Inspect the dataset schema before calculating metrics."
        )


if __name__ == "__main__":
    main()