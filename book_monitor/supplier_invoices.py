"""PDF source: supplier invoices in three layouts, turned into one table of items.

Every invoice is checked: each line must equal units x price (less the discount), and the lines
must add up to the printed total. An invoice that does not add up is kept and marked.
"""
import logging
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pdfplumber

from book_monitor.settings import SAMPLES_FOLDER
from book_monitor.storage import save_failures, save_table

logger = logging.getLogger(__name__)

INVOICE_COLUMNS = ("invoice_number", "supplier", "issue_date", "currency", "items", "calculated_total", "printed_total", "check_result", "file_name")
ITEM_COLUMNS = ("invoice_number", "supplier", "title", "units", "unit_price", "discount_percent", "amount", "currency")

# One entry per supplier: how to recognize the invoice and how its text is written.
# A new supplier is a new entry here, without changing the code below.
SUPPLIER_LAYOUTS = {
    "Northfield Books Ltd": {
        "currency": "GBP",
        "number": r"Invoice No: (\S+)",
        "date": (r"Date: (\d{2} \w{3} \d{4})", "%d %b %Y"),
        "item": r"^(?P<title>.+?) (?P<units>\d+) £(?P<unit_price>[\d,.]+) £(?P<amount>[\d,.]+)$",
        "total": r"Total due: £([\d,.]+)",
        "decimal_separator": ".",
    },
    "Livraria Atlântica": {
        "currency": "EUR",
        "number": r"Fatura (\S+)",
        "date": (r"Emissão: (\d{2}/\d{2}/\d{4})", "%d/%m/%Y"),
        "item": r"^(?P<units>\d+) (?P<title>.+?) (?P<unit_price>[\d.,]+) (?P<amount>[\d.,]+)$",
        "total": r"Total EUR ([\d.,]+)",
        "decimal_separator": ",",
    },
    "HARBOUR WHOLESALE": {
        "currency": "USD",
        "number": r"INVOICE (\S+)",
        "date": (r"ISSUED (\d{4}-\d{2}-\d{2})", "%Y-%m-%d"),
        "item": r"^HW\d+ (?P<title>.+?) (?P<units>\d+) (?P<unit_price>[\d,.]+) (?P<discount>\d+)% (?P<amount>[\d,.]+)$",
        "total": r"GRAND TOTAL USD ([\d,.]+)",
        "decimal_separator": ".",
    },
}


def parse_amount(text: str, decimal_separator: str) -> Decimal:
    """"1,234.56" and "1.234,56" -> Decimal("1234.56")."""
    thousands_separator = "," if decimal_separator == "." else "."
    return Decimal(text.replace(thousands_separator, "").replace(decimal_separator, "."))


def find_required(pattern: str, text: str, field_name: str) -> str:
    match = re.search(pattern, text)
    if match is None:
        raise ValueError(f"{field_name} not found")
    return match.group(1)


def read_invoice_text(text: str, file_name: str) -> tuple[dict, list[dict]]:
    """One invoice and its items, from the text of all its pages."""
    if not text.strip():
        raise ValueError("no text in the PDF: it is a scanned image and needs OCR")
    supplier = next((name for name in SUPPLIER_LAYOUTS if name in text), None)
    if supplier is None:
        raise ValueError("unknown supplier layout")
    layout = SUPPLIER_LAYOUTS[supplier]
    separator = layout["decimal_separator"]

    invoice_number = find_required(layout["number"], text, "invoice number")
    date_pattern, date_format = layout["date"]
    issue_date = datetime.strptime(find_required(date_pattern, text, "date"), date_format).date()
    printed_total = parse_amount(find_required(layout["total"], text, "total"), separator)

    items, wrong_lines = [], 0
    for match in re.finditer(layout["item"], text, flags=re.MULTILINE):
        fields = match.groupdict()
        units, discount = int(fields["units"]), int(fields.get("discount") or 0)
        unit_price, amount = parse_amount(fields["unit_price"], separator), parse_amount(fields["amount"], separator)
        expected_amount = (units * unit_price * (100 - discount) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        wrong_lines += abs(expected_amount - amount) > Decimal("0.01")
        items.append({
            "invoice_number": invoice_number, "supplier": supplier.title(), "title": fields["title"], "units": units,
            "unit_price": float(unit_price), "discount_percent": discount, "amount": float(amount), "currency": layout["currency"],
        })
    if not items:
        raise ValueError("no items found")

    calculated_total = sum(Decimal(str(item["amount"])) for item in items)
    if wrong_lines:
        check_result = f"{wrong_lines} line(s) do not match units x price"
    elif calculated_total != printed_total:
        check_result = f"total differs by {printed_total - calculated_total:.2f}"
    else:
        check_result = "ok"
    invoice = {
        "invoice_number": invoice_number, "supplier": supplier.title(), "issue_date": issue_date.isoformat(),
        "currency": layout["currency"], "items": len(items), "calculated_total": float(calculated_total),
        "printed_total": float(printed_total), "check_result": check_result, "file_name": file_name,
    }
    return invoice, items


def extract_pdf_text(pdf_file: Path) -> str:
    with pdfplumber.open(pdf_file) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def collect_supplier_invoices(invoice_folder: Path = SAMPLES_FOLDER / "invoices") -> int:
    invoices, all_items, failures = [], [], []
    for pdf_file in sorted(invoice_folder.glob("*.pdf")):
        try:
            invoice, items = read_invoice_text(extract_pdf_text(pdf_file), pdf_file.name)
        except Exception as error:  # a damaged PDF can fail in many ways and must not stop the others
            failures.append({"item": pdf_file.name, "reason": str(error) or type(error).__name__})
            continue
        invoices.append(invoice)
        all_items.extend(items)
    save_table("invoices", INVOICE_COLUMNS, invoices)
    save_table("invoice_items", ITEM_COLUMNS, all_items)
    save_failures("supplier invoices", failures)
    logger.info("invoices read: %s, items: %s, failures: %s", len(invoices), len(all_items), len(failures))
    return len(invoices)
