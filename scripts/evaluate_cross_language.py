import sys
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.retriever import Retriever

DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "multilingual_rag_evaluation_dataset.json"
)

CROSS_LANGUAGE_CATEGORIES = {
    "Cross-language: Hindi question - English source",
    "Cross-language: English question - Hindi source",
}


def main():
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    questions = [
        item for item in dataset
        if item.get("category") in CROSS_LANGUAGE_CATEGORIES
    ]

    retriever = Retriever()

    top1_hits = 0
    top2_hits = 0
    reciprocal_ranks = []

    print("\nCROSS-LANGUAGE RETRIEVAL EVALUATION")
    print("=" * 60)

    for item in questions:
        expected_sources = set(item.get("relevant_sources") or [])

        results = retriever.search(item["question"], top_k=3)

        # Remove duplicate source names while preserving rank order.
        sources = []
        for result in results:
            source = result.get("source")
            if source and source not in sources:
                sources.append(source)

        first_relevant_rank = None

        for rank, source in enumerate(sources, start=1):
            if source in expected_sources:
                first_relevant_rank = rank
                break

        if first_relevant_rank == 1:
            top1_hits += 1

        if first_relevant_rank is not None and first_relevant_rank <= 2:
            top2_hits += 1

        reciprocal_ranks.append(
            1 / first_relevant_rank
            if first_relevant_rank is not None
            else 0.0
        )

        print(f"\nQuestion ID: {item['id']}")
        print(f"Question: {item['question']}")
        print(f"Expected source(s): {sorted(expected_sources)}")
        print(f"Retrieved sources: {sources}")
        print(f"First relevant rank: {first_relevant_rank}")

    total = len(questions)

    if total == 0:
        print("No cross-language questions were found.")
        return

    print("\n" + "=" * 60)
    print("CROSS-LANGUAGE SUMMARY")
    print("=" * 60)
    print(f"Total questions: {total}")
    print(f"Expected source at rank 1: {top1_hits}/{total} ({top1_hits / total:.1%})")
    print(f"Expected source in top 2: {top2_hits}/{total} ({top2_hits / total:.1%})")
    print(f"Cross-language MRR: {sum(reciprocal_ranks) / total:.4f}")


if __name__ == "__main__":
    main()