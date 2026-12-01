"""Generate synthetic PDFs for trying the invoice verification workspace."""

from argparse import ArgumentParser
from pathlib import Path

import pymupdf


DEMO_INVOICE = "Demo Invoice INV-104.pdf"


def write_pdf(path, title, fields):
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((54, 64), title, fontsize=19)
        page.insert_text((54, 88), "Synthetic research example", fontsize=10)
        page.insert_text((54, 125), "\n".join(fields), fontsize=12)
        document.save(path)


def write_receipt(path, number, order, line, quantity, item, unit="pieces"):
    write_pdf(path, "Delivery receipt", [
        f"Receipt Number: {number}", f"Purchase Order: {order}", f"Line Item: {line}",
        f"Item Description: {item}", f"Received Quantity: {quantity}", f"Unit: {unit}",
    ])


def create_demo(output):
    output.mkdir(parents=True)
    write_pdf(output / DEMO_INVOICE, "Supplier invoice", [
        "Invoice Number: INV-104", "Purchase Order: PO-104", "Line Item: 1",
        "Item Description: Hex bolts", "Billed Quantity: 100", "Unit: pieces",
    ])

    receipts = [
        ("GRN-201", "PO-104", "1", 90, "Hex bolts"),
        ("GRN-202", "PO-104", "1", 10, "Workshop fasteners"),
        ("GRN-203", "PO-109", "1", 10, "Hex bolts"),
        ("GRN-204", "PO-110", "1", 40, "Hex bolts"),
        ("GRN-205", "PO-111", "1", 80, "Hex bolt hardware"),
        ("GRN-206", "PO-112", "1", 35, "Hex bolts"),
        ("GRN-207", "PO-104", "2", 10, "Hex bolts"),
        ("GRN-208", "PO-113", "1", 50, "Hex bolts"),
    ]
    for receipt in receipts:
        write_receipt(output / f"Demo Receipt {receipt[0]}.pdf", *receipt)
    return len(receipts) + 1


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the sample PDFs")
    args = parser.parse_args()
    count = create_demo(args.output)
    print(f"Created {count} PDFs in {args.output}")


if __name__ == "__main__":
    main()
