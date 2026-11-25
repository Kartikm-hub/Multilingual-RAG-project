import sys
import json
import csv
import time
from pathlib import Path

# Add project root to Python path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.retriever import Retriever


# File paths
DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "multilingual_rag_evaluation_dataset.json"
)

RESULTS_PATH = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "retrieval_evaluation_results.csv"
)

TOP_K = 3


def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    print(f"Loaded {len(dataset)} evaluation questions.")
    return dataset


def evaluate_question(retriever, item):
    question = item["question"]
    relevant_sources = set(item.get("relevant_sources") or [])

    start = time.perf_counter()

    retrieved_results = retriever.search(
        question,
        top_k=TOP_K
    )

    latency = time.perf_counter() - start

    # Extract unique source filenames, preserving their rank order.
    retrieved_sources = []
    seen_sources = set()

    for result in retrieved_results:
        source = result.get("source")

        if source and source not in seen_sources:
            retrieved_sources.append(source)
            seen_sources.add(source)

    # Unanswerable questions have no expected relevant source.
    if not relevant_sources:
        return {
            "id": item["id"],
            "question": question,
            "category": item.get("category", ""),
            "answerable": item.get("answerable_from_documents", False),
            "retrieved_sources": "; ".join(retrieved_sources),
            "precision_at_3": "",
            "recall_at_3": "",
            "reciprocal_rank": "",
            "latency_seconds": round(latency, 4),
        }

    # Count relevant source documents in the top K results.
    relevant_found = [
        source
        for source in retrieved_sources[:TOP_K]
        if source in relevant_sources
    ]

    # Precision@3: fraction of retrieved unique sources that are relevant.
    denominator = min(TOP_K, len(retrieved_sources))

    precision = (
        len(set(relevant_found)) / denominator
        if denominator > 0
        else 0.0
    )

    # Recall@3: fraction of expected relevant sources retrieved.
    recall = len(set(relevant_found)) / len(relevant_sources)

    # Reciprocal rank of the first relevant source.
    reciprocal_rank = 0.0

    for rank, source in enumerate(retrieved_sources[:TOP_K], start=1):
        if source in relevant_sources:
            reciprocal_rank = 1 / rank
            break

    return {
        "id": item["id"],
        "question": question,
        "category": item.get("category", ""),
        "answerable": item.get("answerable_from_documents", False),
        "retrieved_sources": "; ".join(retrieved_sources),
        "precision_at_3": round(precision, 4),
        "recall_at_3": round(recall, 4),
        "reciprocal_rank": round(reciprocal_rank, 4),
        "latency_seconds": round(latency, 4),
    }


def main():
    print("=" * 60)
    print("MULTILINGUAL RAG - RETRIEVAL EVALUATION")
    print("=" * 60)

    if not DATASET_PATH.exists():
        print(f"Dataset not found: {DATASET_PATH}")
        return

    dataset = load_dataset()

    print("\nLoading retriever...")
    retriever = Retriever()

    results = []

    for number, item in enumerate(dataset, start=1):
        print(f"Evaluating question {number}/{len(dataset)}")

        try:
            results.append(evaluate_question(retriever, item))
        except Exception as error:
            print(f"Error evaluating question {item.get('id')}: {error}")

    if not results:
        print("No questions were evaluated successfully.")
        return

    # Save per-question results.
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(
        RESULTS_PATH,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    # Retrieval metrics apply only to answerable questions.
    answerable_results = [
        result for result in results
        if result["precision_at_3"] != ""
    ]

    unanswerable_count = sum(
        1 for item in dataset
        if not item.get("relevant_sources")
    )

    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Questions evaluated: {len(results)}")
    print(f"Answerable questions: {len(answerable_results)}")
    print(f"Unanswerable questions: {unanswerable_count}")

    if answerable_results:
        mean_precision = sum(
            result["precision_at_3"]
            for result in answerable_results
        ) / len(answerable_results)

        mean_recall = sum(
            result["recall_at_3"]
            for result in answerable_results
        ) / len(answerable_results)

        mrr = sum(
            result["reciprocal_rank"]
            for result in answerable_results
        ) / len(answerable_results)

        print(f"Mean Precision@3: {mean_precision:.4f}")
        print(f"Mean Recall@3:    {mean_recall:.4f}")
        print(f"MRR:              {mrr:.4f}")

    mean_latency = sum(
        result["latency_seconds"] for result in results
    ) / len(results)

    print(f"Mean retrieval latency: {mean_latency:.4f} seconds")
    print(f"\nDetailed results saved to:\n{RESULTS_PATH}")


if __name__ == "__main__":
    main()
