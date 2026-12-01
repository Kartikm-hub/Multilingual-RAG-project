"""Compare invoice verification methods on controlled synthetic PDF cases."""

import json
from argparse import ArgumentParser
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from backend.chunking import chunk_page_records
from backend.document_loader import load_pdf
from backend.invoice_verification import (
    MAX_PAGE_BUDGET,
    PAGE_BUDGET,
    indexed_pdf_pages,
    verify_invoice,
)
from scripts.create_invoice_demo import DEMO_INVOICE, create_demo, write_receipt
from src.retriever import MODEL_NAME, Retriever


METHODS = ("one_pass", "targeted", "exact_match")


def evaluate_pdfs(directory, page_budget):
    create_demo(directory)
    demo_files = {file.name for file in directory.glob("*.pdf")}
    second = "Demo Receipt GRN-202.pdf"
    duplicate = "Duplicate receipt.pdf"
    conflict = "Conflicting receipt.pdf"
    wrong_unit = "Receipt with different unit.pdf"
    write_receipt(directory / duplicate, "GRN-201", "PO-104", "1", 90, "Hex bolts")
    write_receipt(directory / conflict, "GRN-201", "PO-104", "1", 100, "Hex bolts")
    write_receipt(directory / wrong_unit, "GRN-209", "PO-104", "1", 10, "Hex bolts", unit="boxes")

    first_only = demo_files - {second}
    scenarios = [
        ("split_delivery", demo_files, "verified", "100", ["GRN-201", "GRN-202"]),
        ("missing_second_receipt", first_only, "pending_evidence", "90", ["GRN-201"]),
        ("duplicate_receipt", first_only | {duplicate}, "pending_evidence", "90", ["GRN-201"]),
        ("conflicting_receipt", demo_files | {conflict}, "review", "10", ["GRN-202"]),
        ("different_unit", first_only | {wrong_unit}, "pending_evidence", "90", ["GRN-201"]),
        ("wrong_order_or_line_only", first_only - {"Demo Receipt GRN-201.pdf"}, "pending_evidence", "0", []),
    ]

    pages_by_file = {}
    chunks = []
    for pdf in sorted(directory.glob("*.pdf")):
        pages = load_pdf(pdf, language="en")
        pages_by_file[pdf.name] = {page["page_number"]: page for page in pages}
        chunks.extend(chunk_page_records(pages))

    model = SentenceTransformer(MODEL_NAME)
    embeddings = model.encode(
        [chunk["text"] for chunk in chunks],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    cases = []
    for name, filenames, status, quantity, receipts in scenarios:
        rows = [index for index, chunk in enumerate(chunks) if chunk["document_name"] in filenames]
        retriever = Retriever.__new__(Retriever)
        retriever.model = model
        retriever.chunks = [chunks[index] for index in rows]
        retriever.index = faiss.IndexFlatIP(embeddings.shape[1])
        retriever.index.add(np.ascontiguousarray(embeddings[rows], dtype=np.float32))

        report = verify_invoice(
            DEMO_INVOICE, pages_by_file.__getitem__, retriever.search,
            indexed_pages=indexed_pdf_pages(retriever.chunks), page_budget=page_budget,
        )
        line = report["lines"][0]
        cases.append({
            "case": name,
            "pdfs": sorted(filenames),
            "expected": {"status": status, "verified_quantity": quantity, "receipt_numbers": receipts},
            "exact_scan": report["exact_scan"],
            "follow_up_query": line["follow_up_query"],
            "methods": {method: line[method] for method in METHODS},
        })
    return cases


def summarize(cases):
    summary = {}
    for method in METHODS:
        pairs = [(case["methods"][method], case["expected"]) for case in cases]
        summary[method] = {
            "correct_verdicts": sum(result["status"] == expected["status"] for result, expected in pairs),
            "correct_quantities": sum(
                result["verified_quantity"] == expected["verified_quantity"] for result, expected in pairs
            ),
            "correct_receipt_sets": sum(
                {receipt["number"] for receipt in result["receipts"]} == set(expected["receipt_numbers"])
                for result, expected in pairs
            ),
            "false_verifications": sum(
                result["status"] == "verified" and expected["status"] != "verified"
                for result, expected in pairs
            ),
            "mean_pages_reviewed": round(mean(result["pages_examined"] for result, _ in pairs), 2),
        }
    summary["exact_match"]["mean_indexed_pages_scanned"] = round(
        mean(case["exact_scan"]["pages_scanned"] for case in cases), 2
    )
    return summary


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New JSON report file")
    parser.add_argument("--page-budget", type=int, default=PAGE_BUDGET)
    args = parser.parse_args()
    if not 2 <= args.page_budget <= MAX_PAGE_BUDGET:
        parser.error(f"--page-budget must be between 2 and {MAX_PAGE_BUDGET}")
    if args.output and args.output.exists():
        parser.error(f"Report already exists: {args.output}")

    with TemporaryDirectory(prefix="invoice-benchmark-") as folder:
        cases = evaluate_pdfs(Path(folder) / "pdfs", args.page_budget)
    results = {
        "dataset": "Six synthetic cases derived from the same demo invoice",
        "embedding_model": MODEL_NAME,
        "page_budget": args.page_budget,
        "case_count": len(cases),
        "summary": summarize(cases),
        "cases": cases,
    }
    for method, metrics in results["summary"].items():
        print(f"{method}: {metrics['correct_verdicts']}/{len(cases)} correct verdicts, "
              f"{metrics['false_verifications']} false verifications")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as file:
            json.dump(results, file, indent=2, ensure_ascii=False)
            file.write("\n")
        print(f"Saved benchmark results to {args.output}")


if __name__ == "__main__":
    main()
