import unittest

from backend.invoice_verification import indexed_pdf_pages, verify_invoice


def page(filename, fields):
    return {1: {"document_name": filename, "page_number": 1, "text": "\n".join(fields)}}


def receipt(filename, number, quantity, order="PO-104", line="1", unit="pieces"):
    return page(filename, [
        f"Receipt Number: {number}", f"Purchase Order: {order}", f"Line Item: {line}",
        f"Received Quantity: {quantity}", f"Unit: {unit}",
    ])


class InvoiceVerificationTests(unittest.TestCase):
    def setUp(self):
        self.documents = {
            "invoice.pdf": page("invoice.pdf", [
                "Invoice Number: INV-104", "Purchase Order: PO-104", "Line Item: 1",
                "Item Description: Hex bolts", "Billed Quantity: 100", "Unit: pieces",
            ]),
            "first.pdf": receipt("first.pdf", "GRN-1", 90),
            "first-copy.pdf": receipt("first-copy.pdf", "GRN-1", 90),
            "second.pdf": receipt("second.pdf", "GRN-2", 10),
            "wrong-order.pdf": receipt("wrong-order.pdf", "GRN-3", 10, order="PO-105"),
            "wrong-unit.pdf": receipt("wrong-unit.pdf", "GRN-4", 10, unit="boxes"),
            "wrong-line.pdf": receipt("wrong-line.pdf", "GRN-5", 10, line="2"),
            "other.pdf": page("other.pdf", ["A page without receipt fields"]),
        }
        self.one_pass_order = [
            "first.pdf", "wrong-order.pdf", "first-copy.pdf", "wrong-unit.pdf",
            "wrong-line.pdf", "other.pdf", "second.pdf",
        ]
        self.search_calls = []

    def check_invoice(self, *, indexed_pages=None, page_budget=6):
        if indexed_pages is None:
            indexed_pages = [(filename, number) for filename, pages in self.documents.items() for number in pages]

        return verify_invoice(
            "invoice.pdf", self.documents.__getitem__, self.search,
            indexed_pages=indexed_pages, page_budget=page_budget,
        )

    def search(self, query, *, top_k, distinct_pages, exclude_source, exclude_pages=(), prefer_chunk=None):
        self.assertTrue(distinct_pages)
        self.assertEqual(exclude_source, "invoice.pdf")
        self.search_calls.append((query, top_k))
        ranking = [filename for filename in self.one_pass_order if filename in self.documents]
        if prefer_chunk is not None:
            self.assertIn("purchase order PO-104", query)
            ranking.sort(key=lambda filename: not prefer_chunk(self.documents[filename][1]["text"]))
        return [
            {"source": filename, "page": 1}
            for filename in ranking
            if (filename, 1) not in exclude_pages
        ][:top_k]

    def test_follow_up_recovers_missed_receipt_without_counting_lookalikes(self):
        line = self.check_invoice()["lines"][0]
        self.assertEqual(line["one_pass"]["unverified_quantity"], "10")
        self.assertEqual(line["targeted"]["verified_quantity"], "100")
        self.assertEqual(line["targeted"]["status"], "verified")
        self.assertEqual([row["number"] for row in line["targeted"]["receipts"]], ["GRN-1", "GRN-2"])
        self.assertEqual(
            {row["source"]["source"] for row in line["targeted"]["excluded"]},
            {"first-copy.pdf", "wrong-order.pdf", "wrong-unit.pdf", "wrong-line.pdf"},
        )
        self.assertEqual(line["targeted"]["pages_examined"], line["one_pass"]["pages_examined"])
        self.assertEqual(line["exact_match"]["verified_quantity"], "100")
        self.assertEqual([row["number"] for row in line["exact_match"]["receipts"]], ["GRN-1", "GRN-2"])
        self.assertEqual([budget for _, budget in self.search_calls], [6, 3])

    def test_missing_receipt_leaves_quantity_unverified(self):
        self.documents.pop("second.pdf")
        result = self.check_invoice()["lines"][0]["targeted"]
        self.assertEqual(result["status"], "pending_evidence")
        self.assertEqual(result["unverified_quantity"], "10")

    def test_conflicting_copies_require_review(self):
        self.documents["first-copy.pdf"] = receipt("first-copy.pdf", "GRN-1", 100)
        line = self.check_invoice()["lines"][0]
        self.assertEqual(line["targeted"]["status"], "review")
        self.assertEqual(line["targeted"]["receipts"], [])
        self.assertIsNone(line["follow_up_query"])

    def test_complete_first_pass_skips_follow_up(self):
        self.documents["first.pdf"] = receipt("first.pdf", "GRN-1", 100)
        self.documents.pop("first-copy.pdf")
        line = self.check_invoice()["lines"][0]
        self.assertEqual(line["targeted"]["status"], "verified")
        self.assertEqual(line["targeted"]["pages_examined"], 3)
        self.assertEqual(len(self.search_calls), 1)

    def test_exact_scan_finds_conflict_outside_search_budget(self):
        self.documents["first.pdf"] = receipt("first.pdf", "GRN-1", 100)
        report = self.check_invoice(page_budget=2)
        line = report["lines"][0]
        self.assertEqual(line["targeted"]["status"], "verified")
        self.assertEqual(line["one_pass"]["status"], "verified")
        self.assertEqual(line["exact_match"]["status"], "review")
        self.assertEqual(line["exact_match"]["verified_quantity"], "10")
        self.assertEqual(report["exact_scan"]["pages_scanned"], 7)

    def test_exact_scan_deduplicates_pages_and_reports_missing_original_page(self):
        references = indexed_pdf_pages([
            {"document_name": "first.pdf", "page_number": 1, "page_numbers": [1, 2]},
            {"document_name": "first.pdf", "page_number": 1},
            {"document_name": "invoice.pdf", "page_number": 1},
        ])
        report = self.check_invoice(indexed_pages=references)
        self.assertEqual(report["exact_scan"], {
            "pages_scanned": 2,
            "errors": [{"source": "first.pdf", "page": 2, "reason": "Original receipt page unavailable"}],
        })
        self.assertEqual(report["lines"][0]["exact_match"]["verified_quantity"], "90")

    def test_odd_page_budget_is_split_between_both_passes(self):
        report = self.check_invoice(page_budget=5)
        self.assertEqual(report["page_budget"], 5)
        self.assertEqual([budget for _, budget in self.search_calls], [5, 3])
        self.assertEqual(report["lines"][0]["targeted"]["pages_examined"], 5)

    def test_rejects_invalid_page_budgets(self):
        for budget in (1, 31, 4.5):
            with self.subTest(budget=budget), self.assertRaisesRegex(ValueError, "RAG page budget"):
                self.check_invoice(page_budget=budget)


if __name__ == "__main__":
    unittest.main()
