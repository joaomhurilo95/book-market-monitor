"""HTML source: every book of the competitor's website, page by page.

books.toscrape.com is a website made for scraping practice; its prices and ratings are random.
"""
import logging
import re
from decimal import Decimal
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from book_monitor.settings import BOOKSTORE_ADDRESS, RAW_FOLDER, SECONDS_BETWEEN_REQUESTS
from book_monitor.storage import save_failures, save_table
from book_monitor.web_requests import CollectionError, fetch

logger = logging.getLogger(__name__)

BOOK_COLUMNS = ("book_code", "title", "category", "price_gbp", "units_in_stock", "rating", "page_address")
RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


def read_listing_page(html: str, listing_address: str) -> tuple[list[str], str | None]:
    """Addresses of the books on a listing page, and the address of the next page (None on the last)."""
    page = BeautifulSoup(html, "html.parser")
    book_addresses = [urljoin(listing_address, link["href"]) for link in page.select("article.product_pod h3 a")]
    next_link = page.select_one("li.next a")
    return book_addresses, urljoin(listing_address, next_link["href"]) if next_link else None


def read_book_page(html: str, page_address: str) -> dict:
    """Fields of one book. Raises ValueError naming the field when the page is not as expected."""
    page = BeautifulSoup(html, "html.parser")

    def required_text(field_name: str, selector: str) -> str:
        element = page.select_one(selector)
        if element is None or not element.get_text(strip=True):
            raise ValueError(f"{field_name} not found on the page")
        return element.get_text(" ", strip=True)

    price_match = re.search(r"\d+\.\d{2}", required_text("price", ".product_main .price_color"))
    if price_match is None:
        raise ValueError("price is not a number")
    stock_match = re.search(r"(\d+) available", required_text("stock", ".product_main .availability"))
    rating_element = page.select_one(".product_main .star-rating")
    rating_words = rating_element["class"] if rating_element else []

    return {
        "book_code": required_text("book code", "table.table-striped tr:first-child td"),
        "title": required_text("title", ".product_main h1"),
        "category": required_text("category", "ul.breadcrumb li:nth-child(3)"),
        "price_gbp": float(Decimal(price_match.group())),
        "units_in_stock": int(stock_match.group(1)) if stock_match else 0,
        "rating": next((RATING_WORDS[word] for word in rating_words if word in RATING_WORDS), None),
        "page_address": page_address,
    }


def saved_file_name(book_address: str) -> str:
    """".../a-long-title_1000/index.html" -> "book_1000.html".

    Only the number is used: full titles can pass the 260-character path limit on Windows.
    """
    return f"book_{book_address.split('/')[-2].rsplit('_', 1)[-1]}.html"


def download_page(address: str, saved_file: Path) -> str:
    """Reads the saved original when there is one, so a fix in the extraction needs no new request."""
    if saved_file.exists():
        return saved_file.read_text(encoding="utf-8")
    html = fetch(address, SECONDS_BETWEEN_REQUESTS["bookstore"]).content.decode("utf-8")
    saved_file.parent.mkdir(parents=True, exist_ok=True)
    saved_file.write_text(html, encoding="utf-8")
    return html


def collect_book_prices(maximum_books: int = None) -> int:
    listing_address = urljoin(BOOKSTORE_ADDRESS, "page-1.html")
    book_addresses = []
    while listing_address and (maximum_books is None or len(book_addresses) < maximum_books):
        listing_file = RAW_FOLDER / "bookstore" / "listing" / listing_address.rsplit("/", 1)[-1]
        found_addresses, next_address = read_listing_page(download_page(listing_address, listing_file), listing_address)
        book_addresses.extend(found_addresses)
        listing_address = next_address

    books, failures = [], []
    for position, book_address in enumerate(book_addresses[:maximum_books], start=1):
        try:
            html = download_page(book_address, RAW_FOLDER / "bookstore" / "books" / saved_file_name(book_address))
            books.append(read_book_page(html, book_address))
        except (CollectionError, ValueError) as error:
            failures.append({"item": book_address, "reason": str(error)})
        if position % 100 == 0:
            logger.info("books: %s of %s", position, len(book_addresses[:maximum_books]))

    save_table("book_prices", BOOK_COLUMNS, books)
    save_failures("book prices", failures)
    logger.info("books collected: %s, failures: %s", len(books), len(failures))
    return len(books)
