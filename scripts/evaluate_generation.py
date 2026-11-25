import sys
import json
import csv
import time
import argparse
from pathlib import Path

# Set the project root

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.retriever import Retriever
from src.generator import generate_answer

# File paths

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
    / "generation_evaluation_results.csv"
)

FIELDNAMES = [
    "id",
    "question",
    "question_language",
    "answerable_from_documents",
    "expected_answer",
    "generated_answer",
    "retrieved_sources",
    "generation_time_seconds",
    "language_status",
    "manual_faithfulness_review",
    "manual_correctness_review",
    "manual_abstention_review",
]

QUOTA_ERROR_PREFIX = "GENERATION_FAILED_QUOTA:"
GENERIC_ERROR = (
    "The answer could not be generated due to repeated API errors."
)

def load_dataset():
    """Load evaluation questions from JSON."""
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)

def load_existing_results():
    """Load existing results so successful answers are preserved."""
    if not OUTPUT_PATH.exists():
        return {}

    existing = {}

    with open(
        OUTPUT_PATH,
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        for row in csv.DictReader(file):
            question_id = row.get("id", "").strip()

            if question_id:
                existing[question_id] = row

    return existing

def save_results(results):
    """Save all results after every question."""
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(
        OUTPUT_PATH,
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()

        for question_id in results:
            writer.writerow(results[question_id])

def get_language_status(answer, question_language):
    """Estimate the dominant writing system of an answer."""

    devanagari_count = sum(
        "\u0900" <= char <= "\u097F"
        for char in answer
    )

    latin_count = sum(
        char.isascii() and char.isalpha()
        for char in answer
    )

    total_letters = devanagari_count + latin_count

    if total_letters == 0:
        return "Check language"

    hindi_ratio = devanagari_count / total_letters
    language = str(question_language).strip().lower()

    if language in ("hi", "hindi"):
        return "Likely Hindi" if hindi_ratio >= 0.5 else "Check language"

    if language in ("en", "english"):
        return "Likely English" if hindi_ratio < 0.5 else "Check language"

    return "Review manually"


def is_successful(row):
    """Distinguish generated answers from known failure messages."""
    answer = (row.get("generated_answer") or "").strip()

    if not answer:
        return False

    failure_markers = (
        QUOTA_ERROR_PREFIX,
        "ERROR:",
        GENERIC_ERROR,
        "The answer could not be generated because both AI providers failed",
    )

    return not answer.startswith(failure_markers)

def main(limit=None, retry_failed=False):
    print("=" * 60)
    print("MULTILINGUAL RAG - GENERATION EVALUATION")
    print("=" * 60)

    dataset = load_dataset()

    if limit is not None:
        if limit < 1:
            raise ValueError("--limit must be at least 1.")

        dataset = dataset[:limit]

    results = load_existing_results()

    print(f"Questions selected: {len(dataset)}")
    print(f"Existing result rows: {len(results)}")

    # Preserve successful answers and skip previous failures by default.
    pending = []

    for item in dataset:
        question_id = str(item.get("id", ""))
        existing = results.get(question_id)

        if existing and is_successful(existing):
            print(
                f"Skipping {question_id}: "
                "successful answer already saved."
            )
            continue

        if existing and not retry_failed:
            print(
                f"Skipping {question_id}: "
                "previous failed attempt preserved."
            )
            continue

        pending.append(item)

    if not pending:
        print("\nNo questions need evaluation.")
        print(f"Results: {OUTPUT_PATH}")
        return

    print(f"\nQuestions requiring evaluation: {len(pending)}")
    print("Loading retriever...")

    retriever = Retriever()

    for number, item in enumerate(pending, start=1):
        question_id = str(item.get("id", ""))
        question = item["question"]
        question_language = item.get("question_language", "")
        answerable = item.get("answerable_from_documents", False)

        print("\n" + "-" * 60)
        print(f"Question {number}/{len(pending)}: {question_id}")
        print(f"Question: {question}")
        print(f"Answerable: {answerable}")

        try:
            retrieved_chunks = retriever.search(question, top_k=3)

            sources = "; ".join(
                dict.fromkeys(
                    chunk.get("source", "Unknown")
                    for chunk in retrieved_chunks
                )
            )

            start_time = time.perf_counter()

            answer = generate_answer(question, retrieved_chunks)

            generation_time = round(
                time.perf_counter() - start_time, 3
            )

            answer = str(answer).strip()

            # Record all answers, including failures, for review.
            language_status = get_language_status(
                answer, question_language
            )

            results[question_id] = {
                "id": question_id,
                "question": question,
                "question_language": question_language,
                "answerable_from_documents": answerable,
                "expected_answer": item.get("expected_answer", ""),
                "generated_answer": answer,
                "retrieved_sources": sources,
                "generation_time_seconds": generation_time,
                "language_status": language_status,
                "manual_faithfulness_review": "",
                "manual_correctness_review": "",
                "manual_abstention_review": "",
            }

            print(f"\nGenerated answer:\n{answer}")
            print(f"Generation time: {generation_time:.2f} seconds")
            print(f"Language check: {language_status}")

            save_results(results)
            print("Progress saved.")

            if answer.startswith(QUOTA_ERROR_PREFIX):
                print(
                    "\nGeneration quota failure detected. "
                    "Stopping evaluation to avoid repeated failures."
                )
                break

            if answer.startswith(
                "The answer could not be generated because both AI providers failed"
            ):
                print(
                    "\nBoth AI providers failed. "
                    "Stopping evaluation to avoid repeated failures."
                )
                break

        except Exception as error:
            print(f"Evaluation failed for {question_id}: {error}")

            # Preserve the failure in the CSV and continue.
            results[question_id] = {
                "id": question_id,
                "question": question,
                "question_language": question_language,
                "answerable_from_documents": answerable,
                "expected_answer": item.get("expected_answer", ""),
                "generated_answer": f"ERROR: {error}",
                "retrieved_sources": "",
                "generation_time_seconds": "",
                "language_status": "Not evaluated",
                "manual_faithfulness_review": "",
                "manual_correctness_review": "",
                "manual_abstention_review": "",
            }

            save_results(results)

    print("\n" + "=" * 60)
    print("GENERATION EVALUATION FINISHED")
    print("=" * 60)
    print(f"Results saved to: {OUTPUT_PATH}")
    print(f"Result rows currently saved: {len(results)}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Evaluate multilingual RAG answer generation."
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Evaluate only the first N questions.",
    )

    parser.add_argument(
        "--retry-failed",
        action="store_true",
        help="Retry questions with previously saved failed answers.",
    )

    args = parser.parse_args()

    main(
        limit=args.limit,
        retry_failed=args.retry_failed,
    )
