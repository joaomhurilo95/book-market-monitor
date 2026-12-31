"""Creates the fictional supplier invoices in input_data/samples/invoices: three suppliers, three layouts.

Two problems are planted on purpose: an invoice whose total does not match its items, and a scanned
invoice (an image, with no text to extract).

    python app/scripts/create_sample_invoices.py
"""
import random
import sys
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from book_monitor.settings import SAMPLES_FOLDER

INVOICE_FOLDER = SAMPLES_FOLDER / "invoices"
PAGE_WIDTH, PAGE_HEIGHT = A4
TITLES = [
    "The Quiet Harbour", "Maps of the Interior", "A Short History of Paper", "Salt and Cedar", "The Clockmaker's Garden",
    "Learning to See", "Rivers Without Names", "The Last Lighthouse", "Kitchen Chemistry", "Night Trains of Europe",
    "Small Economies", "The Glass Orchard", "Birds of the Coast", "Letters from the North", "The Patient Investor",
    "Winter Bread", "Signals in the Noise", "The Copper Road", "Understanding Clouds", "A Field Guide to Silence",
]


def money(amount: Decimal) -> str:
    return f"{amount:,.2f}"


def european_money(amount: Decimal) -> str:
    return money(amount).replace(",", "#").replace(".", ",").replace("#", ".")


def random_items(generator: random.Random, quantity: int) -> list[dict]:
    items = []
    for title in generator.sample(TITLES, quantity):
        units, unit_price = generator.randint(5, 120), Decimal(generator.randint(450, 3200)) / 100
        items.append({"title": title, "units": units, "unit_price": unit_price, "amount": units * unit_price})
    return items


def northfield_invoice(file: Path, number: str, issued: date, items: list[dict]) -> None:
    """Layout 1: table with all lines drawn, dates such as 12 Nov 2026."""
    page = canvas.Canvas(str(file), pagesize=A4, invariant=1)
    page.setFont("Helvetica-Bold", 18); page.drawString(50, 780, "Northfield Books Ltd")
    page.setFont("Helvetica", 10)
    page.drawString(50, 750, f"Invoice No: {number}"); page.drawString(50, 735, f"Date: {issued:%d %b %Y}")
    rows = [["Title", "Qty", "Unit price", "Amount"]]
    rows += [[item["title"], item["units"], f"£{money(item['unit_price'])}", f"£{money(item['amount'])}"] for item in items]
    table = Table(rows, colWidths=[250, 60, 90, 90])
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke)]))
    _, height = table.wrapOn(page, 500, 600); table.drawOn(page, 50, 700 - height)
    page.setFont("Helvetica-Bold", 11)
    page.drawRightString(540, 675 - height, f"Total due: £{money(sum(item['amount'] for item in items))}")
    page.save()


def atlantica_invoice(file: Path, number: str, issued: date, items: list[dict], total_error: Decimal = Decimal(0)) -> None:
    """Layout 2: in Portuguese, no lines, quantity first, numbers such as 1.234,56."""
    page = canvas.Canvas(str(file), pagesize=A4, invariant=1)
    page.setFont("Times-Bold", 20); page.drawCentredString(PAGE_WIDTH / 2, 785, "Livraria Atlântica")
    page.setFont("Times-Roman", 11)
    page.drawRightString(545, 755, f"Fatura {number}"); page.drawRightString(545, 740, f"Emissão: {issued:%d/%m/%Y}")
    vertical = 700
    for column, text in ((50, "Qtd"), (100, "Título")): page.drawString(column, vertical, text)
    page.drawRightString(440, vertical, "Preço"); page.drawRightString(545, vertical, "Valor")
    for item in items:
        vertical -= 20
        page.drawString(50, vertical, str(item["units"])); page.drawString(100, vertical, item["title"])
        page.drawRightString(440, vertical, european_money(item["unit_price"]))
        page.drawRightString(545, vertical, european_money(item["amount"]))
    total = sum(item["amount"] for item in items) + total_error
    page.setFont("Times-Bold", 12); page.drawRightString(545, vertical - 35, f"Total EUR {european_money(total)}")
    page.save()


def harbour_invoice(file: Path, number: str, issued: date, items: list[dict]) -> None:
    """Layout 3: items continue on the next page, one discount per item, ISO dates."""
    page = canvas.Canvas(str(file), pagesize=A4, invariant=1)
    total, items_per_page = Decimal(0), 8
    for page_number, first_item in enumerate(range(0, len(items), items_per_page), start=1):
        page.setFont("Courier-Bold", 14); page.drawString(50, 790, "HARBOUR WHOLESALE")
        page.setFont("Courier", 9)
        page.drawString(50, 770, f"INVOICE {number}   ISSUED {issued.isoformat()}   PAGE {page_number}")
        page.drawString(50, 740, "SKU      DESCRIPTION                  UNITS   PRICE USD  DISC   LINE TOTAL")
        page.line(50, 735, 545, 735)
        vertical = 720
        for item in items[first_item:first_item + items_per_page]:
            amount = (item["amount"] * (100 - item["discount"]) / 100).quantize(Decimal("0.01"))
            total += amount
            page.drawString(50, vertical, f"{item['sku']:<8} {item['title']:<28} {item['units']:>5} {money(item['unit_price']):>11} {item['discount']:>4}% {money(amount):>12}")
            vertical -= 18
        if first_item + items_per_page >= len(items):
            page.setFont("Courier-Bold", 11); page.drawString(50, vertical - 20, f"GRAND TOTAL USD {money(total)}")
        page.showPage()
    page.save()


def scanned_invoice(file: Path) -> None:
    """An invoice that is only a picture, as if it had been scanned."""
    picture = Image.new("L", (1240, 1754), 250)
    ImageDraw.Draw(picture).text((100, 120), "Northfield Books Ltd   Invoice No: NB-2099   Total due: 310.00", fill=60, font_size=32)
    content = BytesIO(); picture.save(content, "PNG"); content.seek(0)
    page = canvas.Canvas(str(file), pagesize=A4, invariant=1)
    page.drawImage(ImageReader(content), 0, 0, PAGE_WIDTH, PAGE_HEIGHT)
    page.save()


def main() -> None:
    generator = random.Random(2026)
    INVOICE_FOLDER.mkdir(parents=True, exist_ok=True)
    first_day = date(2026, 10, 5)
    for position in range(4):
        issued = first_day + timedelta(days=17 * position)
        northfield_invoice(INVOICE_FOLDER / f"northfield_{position + 1}.pdf", f"NB-20{position + 11}", issued, random_items(generator, 6))
        planted_error = Decimal("100.00") if position == 2 else Decimal(0)
        atlantica_invoice(INVOICE_FOLDER / f"atlantica_{position + 1}.pdf", f"LA/{position + 301}", issued + timedelta(days=3), random_items(generator, 5), planted_error)
        harbour_items = random_items(generator, 13)
        for item in harbour_items:
            item |= {"sku": f"HW{generator.randint(1000, 9999)}", "discount": generator.choice([0, 5, 10, 15])}
        harbour_invoice(INVOICE_FOLDER / f"harbour_{position + 1}.pdf", f"H-{position + 7701}", issued + timedelta(days=6), harbour_items)
    scanned_invoice(INVOICE_FOLDER / "northfield_scanned.pdf")
    print(f"{len(list(INVOICE_FOLDER.glob('*.pdf')))} invoices in {INVOICE_FOLDER}")


if __name__ == "__main__":
    main()
