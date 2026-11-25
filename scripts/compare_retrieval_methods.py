import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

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
    / "reranker_evaluation_results.csv"
)


def calculate_metrics(rows, method, answerable_only=True):
    selected = [
        row for row in rows
        if not answerable_only or row["answerable_from_documents"]
    ]

    if not selected:
        return {}

    hits = 0
    reciprocal_rank_sum = 0
    precision_sum = 0

    for row in selected:
        relevant = {
            source.lower()
            for source in row["relevant_sources"]
        }

        key = (
            "baseline_top3_sources"
            if method == "baseline"
            else "reranked_top3_sources"
        )

        retrieved = [
            source.strip().lower()
            for source in row[key].split("|")
            if source.strip()
        ]

        relevant_count = sum(
            source in relevant for source in retrieved
        )

        if relevant_count > 0:
            hits += 1

        precision_sum += relevant_count / 3

        for rank, source in enumerate(retrieved, start=1):
            if source in relevant:
                reciprocal_rank_sum += 1 / rank
                break

    total = len(selected)

    return {
        "questions": total,
        "top3_source_hit_rate": hits / total,
        "precision_at_3": precision_sum / total,
        "mrr": reciprocal_rank_sum / total,
    }


def main():
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    with RESULTS_PATH.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        result_rows = list(csv.DictReader(file))

    results_by_id = {
        row["id"]: row for row in result_rows
    }

    combined = []

    for item in dataset:
        result = results_by_id.get(item["id"])

        if result is None:
            print(f"Missing results for {item['id']}")
            continue

        combined.append({
            **item,
            **result,
        })

    for answerable_only in (True, False):
        label = (
            "ANSWERABLE QUESTIONS ONLY"
            if answerable_only
            else "ALL QUESTIONS"
        )

        print(f"\n{'=' * 60}")
        print(label)
        print("=" * 60)

        for method in ("baseline", "reranker"):
            metrics = calculate_metrics(
                combined,
                method,
                answerable_only=answerable_only,
            )

            print(f"\n{method.upper()}")
            print(f"Questions: {metrics['questions']}")
            print(
                "Top-3 source hit rate: "
                f"{metrics['top3_source_hit_rate']:.2%}"
            )
            print(
                "Precision@3: "
                f"{metrics['precision_at_3']:.4f}"
            )
            print(f"MRR: {metrics['mrr']:.4f}")


if __name__ == "__main__":
    main()