"""Check delivery evidence for labeled invoice lines over indexed PDF pages."""

import re
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from functools import cache


PAGE_BUDGET = 6
MAX_PAGE_BUDGET = 30
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,79}")
QUANTITY = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,6})?")


@dataclass(frozen=True)
class LineRecord:
    number: str
    order: str
    line: str
    description: str
    quantity: Decimal
    unit: str
    source: dict

    @property
    def reference(self):
        return self.order.casefold(), self.line.casefold()


def indexed_pdf_pages(chunks):
    """List distinct source pages represented in the current index snapshot."""
    references = set()
    for chunk in chunks:
        filename = chunk.get("document_name")
        if not isinstance(filename, str) or not filename.lower().endswith(".pdf"):
            continue
        for page in chunk.get("page_numbers") or [chunk.get("page_number")]:
            if isinstance(page, int) and page > 0:
                references.add((filename, page))
    return sorted(references)


def read_line(page, kind):
    """Read one explicitly labeled line record from an original PDF page."""
    number_label = f"{kind} number"
    quantity_label = "billed quantity" if kind == "invoice" else "received quantity"
    labels = [number_label, "purchase order", "line item", quantity_label, "unit"]
    if kind == "invoice":
        labels.append("item description")

    values = {label: [] for label in labels}
    evidence = []
    for text in page["text"].splitlines():
        key, separator, value = text.partition(":")
        key = key.strip().casefold()
        if separator and key in values:
            values[key].append(value.strip())
            evidence.append(text.strip())

    if not values[number_label] and not values[quantity_label]:
        return None

    for label, entries in values.items():
        if len(entries) != 1 or not entries[0]:
            raise ValueError(f"Expected one {label} on page {page['page_number']}.")

    fields = {label: entries[0] for label, entries in values.items()}
    for label in (number_label, "purchase order", "line item"):
        if not IDENTIFIER.fullmatch(fields[label]):
            raise ValueError(f"Invalid {label} on page {page['page_number']}.")

    value = fields[quantity_label]
    if not QUANTITY.fullmatch(value) or Decimal(value) <= 0:
        raise ValueError(f"Expected a positive {quantity_label} on page {page['page_number']}.")

    return LineRecord(
        number=fields[number_label],
        order=fields["purchase order"],
        line=fields["line item"],
        description=fields.get("item description", ""),
        quantity=Decimal(value),
        unit=fields["unit"],
        source={"source": page["document_name"], "page": page["page_number"], "text": "\n".join(evidence)},
    )


def quantity_text(value):
    return format(value.normalize(), "f")


def matches_receipt_reference(text, invoice):
    fields = {}
    for line in text.splitlines():
        label, separator, value = line.partition(":")
        if separator:
            fields[label.strip().casefold()] = value.strip().casefold()
    return (
        bool(fields.get("receipt number"))
        and fields.get("purchase order") == invoice.order.casefold()
        and fields.get("line item") == invoice.line.casefold()
    )


def assess_receipts(invoice, hits, receipt_at):
    receipt_groups = {}
    excluded = []
    for hit in hits:
        receipt, error = receipt_at(hit["source"], hit["page"])
        if error:
            excluded.append({"reason": error, "source": hit})
        if receipt is None:
            continue
        if receipt.reference != invoice.reference:
            excluded.append({"reason": "Different purchase order or line item", "source": receipt.source})
            continue
        receipt_groups.setdefault(receipt.number.casefold(), []).append(receipt)

    accepted = []
    verified = Decimal(0)
    conflict = False
    for copies in receipt_groups.values():
        receipt = copies[0]
        versions = {(copy.quantity, copy.unit.casefold()) for copy in copies}
        if len(versions) > 1:
            conflict = True
            excluded.extend({"reason": "Conflicting copies of the same receipt", "source": copy.source} for copy in copies)
            continue
        if receipt.unit.casefold() != invoice.unit.casefold():
            excluded.append({"reason": "Unit differs from the invoice", "source": receipt.source})
        else:
            verified += receipt.quantity
            accepted.append({"number": receipt.number, "quantity": quantity_text(receipt.quantity), "source": receipt.source})
        excluded.extend({"reason": "Duplicate receipt already considered", "source": copy.source} for copy in copies[1:])

    unverified = max(Decimal(0), invoice.quantity - verified)
    return {
        "status": "review" if conflict else "verified" if unverified == 0 else "pending_evidence",
        "verified_quantity": quantity_text(verified),
        "unverified_quantity": quantity_text(unverified),
        "pages_examined": len(hits),
        "receipts": accepted,
        "excluded": excluded,
    }


def verify_invoice(filename, load_pages, search, *, indexed_pages, page_budget=PAGE_BUDGET):
    if not isinstance(page_budget, int) or not 2 <= page_budget <= MAX_PAGE_BUDGET:
        raise ValueError(f"The RAG page budget must be between 2 and {MAX_PAGE_BUDGET}.")

    @cache
    def receipt_at(source, number):
        try:
            page = load_pages(source).get(number)
            if page is None:
                return None, "Original receipt page unavailable"
            return read_line(page, "receipt"), None
        except (FileNotFoundError, ValueError) as error:
            return None, str(error)

    records = [read_line(page, "invoice") for page in load_pages(filename).values()]
    lines = [record for record in records if record is not None]
    if not lines:
        raise ValueError("No labeled invoice lines found. Check the required PDF fields.")
    if len({line.number.casefold() for line in lines}) != 1:
        raise ValueError("Select a PDF containing a single invoice number.")
    if len({line.reference for line in lines}) != len(lines):
        raise ValueError("The invoice repeats a purchase order line. Review the PDF before verifying it.")

    # Parse each indexed page once, then look up references for all invoice lines.
    scan_pages = {(source, page) for source, page in indexed_pages if source != filename}
    exact_hits = defaultdict(list)
    scan_errors = []
    for source, page in sorted(scan_pages):
        receipt, error = receipt_at(source, page)
        if error:
            scan_errors.append({"source": source, "page": page, "reason": error})
        elif receipt is not None:
            exact_hits[receipt.reference].append(receipt.source)

    first_pass_limit = page_budget // 2
    results = []
    for line in lines:
        first_query = f"Delivery receipt for {line.description}"
        one_pass_hits = search(first_query, top_k=page_budget, distinct_pages=True, exclude_source=filename)
        first_hits = one_pass_hits[:first_pass_limit]
        first = assess_receipts(line, first_hits, receipt_at)
        one_pass = assess_receipts(line, one_pass_hits, receipt_at)
        follow_up_query = None
        targeted = first
        if first["status"] == "pending_evidence" and len(one_pass_hits) > len(first_hits):
            follow_up_query = (
                f"Delivery receipt for purchase order {line.order}, line item {line.line}, "
                f"{line.description}, received quantity in {line.unit}"
            )
            additional_hits = search(
                follow_up_query,
                top_k=page_budget - first_pass_limit,
                distinct_pages=True,
                exclude_source=filename,
                exclude_pages=[(hit["source"], hit["page"]) for hit in first_hits],
                prefer_chunk=lambda text: matches_receipt_reference(text, line),
            )
            targeted = assess_receipts(line, first_hits + additional_hits, receipt_at)

        results.append({
            "purchase_order": line.order,
            "line_item": line.line,
            "description": line.description,
            "unit": line.unit,
            "billed_quantity": quantity_text(line.quantity),
            "invoice_source": line.source,
            "first_pass_verified": first["verified_quantity"],
            "follow_up_query": follow_up_query,
            "one_pass": one_pass,
            "targeted": targeted,
            "exact_match": assess_receipts(line, exact_hits[line.reference], receipt_at),
        })

    return {
        "filename": filename,
        "invoice_number": lines[0].number,
        "page_budget": page_budget,
        "exact_scan": {"pages_scanned": len(scan_pages), "errors": scan_errors},
        "lines": results,
    }
