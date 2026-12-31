"""API source: author and first publication year of each book, from Open Library.

The two sources share no common code, so books are matched by title. Each match keeps a similarity
score, and doubtful ones are marked for review instead of being trusted silently.
"""
import json
import logging
import re
import unicodedata
from difflib import SequenceMatcher

from book_monitor.settings import OPEN_LIBRARY_SEARCH_ADDRESS, RAW_FOLDER, SECONDS_BETWEEN_REQUESTS
from book_monitor.storage import read_table, save_failures, save_table
from book_monitor.web_requests import CollectionError, fetch

logger = logging.getLogger(__name__)

CATALOG_COLUMNS = ("book_code", "title", "match_status", "similarity", "matched_title", "authors", "first_publish_year")
MATCHED_FROM = 0.90
REVIEW_FROM = 0.70


def simplify_title(title: str) -> str:
    """"Sharp Objects (Camille Preaker #1): A Novel" -> "sharp objects"."""
    without_series = re.sub(r"\([^)]*\)", " ", title)
    main_title = without_series.split(":")[0]
    without_accents = unicodedata.normalize("NFKD", main_title).encode("ascii", "ignore").decode()
    simplified = " ".join(re.sub(r"[^a-z0-9 ]", " ", without_accents.lower().replace("&", " and ")).split())
    return simplified or " ".join(title.lower().split())


def title_similarity(first_title: str, second_title: str) -> float:
    return SequenceMatcher(None, simplify_title(first_title), simplify_title(second_title)).ratio()


def choose_best_match(book: dict, candidates: list[dict]) -> dict:
    """Most similar title; between equal titles, the work with more editions."""
    catalog_row = {
        "book_code": book["book_code"], "title": book["title"], "match_status": "not found",
        "similarity": None, "matched_title": None, "authors": None, "first_publish_year": None,
    }
    scored_candidates = [
        (round(title_similarity(book["title"], candidate["title"]), 2), candidate.get("edition_count", 0), candidate)
        for candidate in candidates if candidate.get("title")
    ]
    if not scored_candidates:
        return catalog_row
    similarity, _, best_candidate = max(scored_candidates, key=lambda scored: scored[:2])
    if similarity < REVIEW_FROM:
        return catalog_row
    return catalog_row | {
        "match_status": "matched" if similarity >= MATCHED_FROM else "review",
        "similarity": similarity,
        "matched_title": best_candidate["title"],
        "authors": ", ".join(list(dict.fromkeys(best_candidate.get("author_name", [])))[:3]) or None,   # the source repeats names
        "first_publish_year": best_candidate.get("first_publish_year"),
    }


def search_open_library(book: dict) -> list[dict]:
    saved_file = RAW_FOLDER / "open_library" / f"{book['book_code']}.json"
    if saved_file.exists():
        return json.loads(saved_file.read_text(encoding="utf-8"))
    response = fetch(OPEN_LIBRARY_SEARCH_ADDRESS, SECONDS_BETWEEN_REQUESTS["open_library"], {
        "title": simplify_title(book["title"]),
        "fields": "title,author_name,first_publish_year,edition_count",
        "limit": 10,
    })
    candidates = response.json()["docs"]
    saved_file.parent.mkdir(parents=True, exist_ok=True)
    saved_file.write_text(json.dumps(candidates, ensure_ascii=False), encoding="utf-8")
    return candidates


def collect_book_catalog(maximum_books: int = 200) -> int:
    books = read_table("book_prices")[:maximum_books]
    if not books:
        raise SystemExit("Collect the book prices first: python app/run.py prices")
    catalog, failures = [], []
    for position, book in enumerate(books, start=1):
        try:
            catalog.append(choose_best_match(book, search_open_library(book)))
        except (CollectionError, ValueError, KeyError) as error:
            failures.append({"item": book["title"], "reason": str(error)})
        if position % 50 == 0:
            logger.info("catalog: %s of %s", position, len(books))
    save_table("book_catalog", CATALOG_COLUMNS, catalog)
    save_failures("book catalog", failures)
    logger.info("catalog rows: %s, failures: %s", len(catalog), len(failures))
    return len(catalog)
