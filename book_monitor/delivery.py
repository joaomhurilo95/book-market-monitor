"""What the client receives: one Excel file with a summary, and one CSV file per table."""
import csv
import logging
from collections import Counter

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from book_monitor.settings import OUTPUT_FOLDER
from book_monitor.storage import read_table

logger = logging.getLogger(__name__)

EXCEL_FILE = OUTPUT_FOLDER / "book-market-report.xlsx"
SHEETS_BY_TABLE = {
    "book_prices": "Prices", "book_catalog": "Catalog", "invoices": "Invoices",
    "invoice_items": "Invoice items", "video_comments": "Video comments", "forum_comments": "Forum comments", "failures": "Not collected",
}
LOW_STOCK_UNITS = 3
HEADER_FONT, HEADER_FILL = Font(bold=True, color="FFFFFF"), PatternFill("solid", start_color="2E4A62")


def average(values: list) -> float:
    return round(sum(values) / len(values), 2) if values else 0


def build_summary(tables: dict[str, list[dict]]) -> list[tuple]:
    """Rows of the first sheet: (section, indicator, value)."""
    books, catalog, invoices = tables["book_prices"], tables["book_catalog"], tables["invoices"]
    useful_comments = [comment for comment in tables["video_comments"] if comment["quality_flag"] == "ok"]
    match_status = Counter(row["match_status"] for row in catalog)
    sentiment = Counter(comment["sentiment"] for comment in useful_comments)
    invoices_to_check = [invoice for invoice in invoices if invoice["check_result"] != "ok"]

    summary = [
        ("Prices", "Books monitored", len(books)),
        ("Prices", "Categories", len({book["category"] for book in books})),
        ("Prices", "Average price (GBP)", average([book["price_gbp"] for book in books])),
        ("Prices", f"Books with {LOW_STOCK_UNITS} units or fewer", sum(book["units_in_stock"] <= LOW_STOCK_UNITS for book in books)),
        ("Catalog", "Books searched", len(catalog)),
        ("Catalog", "Matched by title", match_status["matched"]),
        ("Catalog", "Doubtful, to review", match_status["review"]),
        ("Catalog", "Not found", match_status["not found"]),
        ("Invoices", "Invoices read", len(invoices)),
        ("Invoices", "Invoices that do not add up", len(invoices_to_check)),
    ]
    for currency in sorted({invoice["currency"] for invoice in invoices}):
        total = sum(invoice["calculated_total"] for invoice in invoices if invoice["currency"] == currency)
        summary.append(("Invoices", f"Total of the items ({currency})", round(total, 2)))
    summary += [
        ("Comments", "Comments analysed", len(useful_comments)),
        ("Comments", "Positive", sentiment["positive"]),
        ("Comments", "Neutral", sentiment["neutral"]),
        ("Comments", "Negative", sentiment["negative"]),
    ]
    for book_title in sorted({comment["book"] for comment in useful_comments}):
        labels = [comment["sentiment"] for comment in useful_comments if comment["book"] == book_title]
        summary.append(("Comments", f"Positive tone, % ({book_title})", round(100 * labels.count("positive") / len(labels))))
    forum_comments = tables["forum_comments"]
    forum_tone = Counter(comment["sentiment"] for comment in forum_comments)
    summary += [
        ("Forum", "Discussions read", len({comment["discussion_id"] for comment in forum_comments})),
        ("Forum", "Comments and replies", len(forum_comments)),
        ("Forum", "Deepest level of replies", max((comment["reply_level"] for comment in forum_comments), default=0)),
        ("Forum", "Positive / neutral / negative", f"{forum_tone['positive']} / {forum_tone['neutral']} / {forum_tone['negative']}"),
        ("Collection", "Items not collected (see last sheet)", len(tables["failures"])),
    ]
    return summary


def safe_cell(value):
    """Text from the web that starts like a formula is written as text, never executed by Excel."""
    return f"'{value}" if isinstance(value, str) and value.startswith(("=", "+", "-", "@")) else value


def write_sheet(workbook: Workbook, sheet_name: str, header: list[str], rows: list) -> None:
    sheet = workbook.create_sheet(sheet_name)
    sheet.append([name.replace("_", " ").capitalize() for name in header])
    for row in rows:
        sheet.append([safe_cell(value) for value in row])
    for cell in sheet[1]:
        cell.font, cell.fill = HEADER_FONT, HEADER_FILL
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for position, column in enumerate(sheet.iter_cols(max_row=200, values_only=True), start=1):
        longest_text = max(len(str(value)) for value in column if value is not None)
        sheet.column_dimensions[get_column_letter(position)].width = min(longest_text + 4, 60)
        if longest_text > 60:
            for (cell,) in sheet.iter_rows(min_row=2, min_col=position, max_col=position):
                cell.alignment = Alignment(wrap_text=True, vertical="top")


def deliver_results() -> None:
    tables = {table_name: read_table(table_name) for table_name in SHEETS_BY_TABLE}
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    workbook.remove(workbook.active)
    write_sheet(workbook, "Summary", ["section", "indicator", "value"], build_summary(tables))
    for table_name, rows in tables.items():
        if not rows:
            continue
        header = list(rows[0])
        write_sheet(workbook, SHEETS_BY_TABLE[table_name], header, [list(row.values()) for row in rows])
        with open(OUTPUT_FOLDER / f"{table_name}.csv", "w", newline="", encoding="utf-8-sig") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(header)
            writer.writerows([safe_cell(value) for value in row.values()] for row in rows)
    workbook.save(EXCEL_FILE)
    logger.info("report ready: %s", EXCEL_FILE)
