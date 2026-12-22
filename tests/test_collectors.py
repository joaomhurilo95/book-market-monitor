"""Tests with small fixed inputs. None of them uses the internet."""
from decimal import Decimal
from types import SimpleNamespace

import pytest
import requests

from book_monitor.book_catalog import choose_best_match, simplify_title
from book_monitor.book_prices import read_book_page, read_listing_page, saved_file_name
from book_monitor.delivery import build_summary, safe_cell
from book_monitor.forum_discussions import flatten_replies
from book_monitor.settings import SAMPLES_FOLDER
from book_monitor.supplier_invoices import extract_pdf_text, parse_amount, read_invoice_text
from book_monitor.video_comments import keep_needed_fields, prepare_comments
from book_monitor.web_requests import CollectionError, fetch

BOOK_PAGE = """
<ul class="breadcrumb"><li>Home</li><li>Books</li><li><a>Poetry</a></li><li>Title</li></ul>
<div class="product_main"><h1>A Light in the Attic</h1><p class="price_color">£51.77</p>
<p class="instock availability">In stock (22 available)</p><p class="star-rating Three"></p></div>
<table class="table-striped"><tr><th>UPC</th><td>a897fe39b1053632</td></tr></table>"""


def answers(*steps):
    """Fake requests.get: returns (or raises) each step in order."""
    remaining = list(steps)
    def send(address, **options):
        step = remaining.pop(0)
        if isinstance(step, Exception):
            raise step
        return SimpleNamespace(status_code=step)
    return send


# web requests
def test_temporary_failures_are_retried():
    response = fetch("address", 0, send=answers(503, requests.Timeout(), 200), wait=lambda seconds: None)
    assert response.status_code == 200


def test_permanent_failure_is_not_retried():
    with pytest.raises(CollectionError, match="HTTP 404"):
        fetch("address", 0, send=answers(404), wait=lambda seconds: None)


def test_gives_up_after_the_last_attempt():
    with pytest.raises(CollectionError, match="after 4 attempts"):
        fetch("address", 0, send=answers(500, 500, 500, 500), wait=lambda seconds: None)


def test_api_key_never_appears_in_the_error():
    with pytest.raises(CollectionError) as error:
        fetch("address", 0, {"key": "secret-key"}, send=answers(403), wait=lambda seconds: None)
    assert "secret-key" not in str(error.value)


# HTML
def test_listing_page_gives_books_and_next_page():
    html = '<article class="product_pod"><h3><a href="book_1/index.html">B</a></h3></article><li class="next"><a href="page-2.html">next</a></li>'
    assert read_listing_page(html, "https://shop/catalogue/page-1.html") == (
        ["https://shop/catalogue/book_1/index.html"], "https://shop/catalogue/page-2.html")


def test_last_listing_page_has_no_next():
    assert read_listing_page("<html></html>", "https://shop/page-50.html") == ([], None)


def test_book_page_fields():
    book = read_book_page(BOOK_PAGE, "address")
    assert (book["title"], book["category"], book["price_gbp"], book["units_in_stock"], book["rating"]) == (
        "A Light in the Attic", "Poetry", 51.77, 22, 3)


def test_changed_page_reports_the_missing_field():
    with pytest.raises(ValueError, match="price not found"):
        read_book_page(BOOK_PAGE.replace("price_color", "new_class"), "address")


def test_long_titles_give_short_file_names():
    assert saved_file_name(f"https://shop/catalogue/{'long-title-' * 40}_459/index.html") == "book_459.html"


# title matching
@pytest.mark.parametrize("title, expected", [
    ("Sharp Objects (Camille Preaker #1): A Novel", "sharp objects"),
    ("Les Misérables", "les miserables"),
    ("Pride & Prejudice", "pride and prejudice"),
])
def test_simplify_title(title, expected):
    assert simplify_title(title) == expected


def test_same_title_prefers_the_work_with_more_editions():
    candidates = [{"title": "Emma", "edition_count": 2, "author_name": ["Other"]}, {"title": "Emma", "edition_count": 900, "author_name": ["Jane Austen", "Jane Austen"]}]
    assert choose_best_match({"book_code": "1", "title": "Emma"}, candidates)["authors"] == "Jane Austen"


def test_different_title_is_not_accepted():
    match = choose_best_match({"book_code": "1", "title": "Emma"}, [{"title": "Cooking for Beginners"}])
    assert (match["match_status"], match["authors"]) == ("not found", None)


# invoices
@pytest.mark.parametrize("text, separator, expected", [("1,234.56", ".", "1234.56"), ("1.234,56", ",", "1234.56"), ("89,90", ",", "89.90")])
def test_parse_amount(text, separator, expected):
    assert parse_amount(text, separator) == Decimal(expected)


@pytest.mark.parametrize("file_name, items, check_result", [
    ("northfield_1.pdf", 6, "ok"),
    ("atlantica_3.pdf", 5, "total differs by 100.00"),   # planted error
    ("harbour_1.pdf", 13, "ok"),                          # two pages
])
def test_each_invoice_layout(file_name, items, check_result):
    invoice, invoice_items = read_invoice_text(extract_pdf_text(SAMPLES_FOLDER / "invoices" / file_name), file_name)
    assert (len(invoice_items), invoice["check_result"]) == (items, check_result)


def test_scanned_invoice_explains_the_problem():
    with pytest.raises(ValueError, match="needs OCR"):
        read_invoice_text(extract_pdf_text(SAMPLES_FOLDER / "invoices" / "northfield_scanned.pdf"), "scan")


# comments
def api_comment(text, comment_id="1"):
    return {"snippet": {"videoId": "v", "totalReplyCount": 0, "topLevelComment": {"id": comment_id, "snippet": {
        "authorDisplayName": "Someone", "textDisplay": text, "likeCount": 1, "publishedAt": "2026-12-01T00:00:00Z"}}}}


def test_author_is_discarded():
    assert "Someone" not in str(keep_needed_fields(api_comment("Nice"), "Dune"))


def test_comments_are_cleaned_labelled_and_flagged():
    texts = ["I loved it &amp; cried<br>a lot", "I hated this awful book", "I loved it & cried a lot", "see https://example.com"]
    comments = prepare_comments([keep_needed_fields(api_comment(text), "Dune") for text in texts])
    assert comments[0]["text"] == "I loved it & cried a lot"
    assert comments[1]["sentiment"] == "negative"
    assert [comment["quality_flag"] for comment in comments] == ["ok", "ok", "repeated", "promotional"]


# forum
def forum_reply(comment_id, parent_id, text, children=()):
    return {"id": comment_id, "parent_id": parent_id, "text": text, "created_at": "2026-12-01", "author": "Someone", "children": list(children)}


def test_replies_keep_order_and_level_even_under_a_deleted_comment():
    discussion = {"id": 1, "title": "Books", "children": [
        forum_reply(2, 1, "Dune", [forum_reply(3, 2, None, [forum_reply(4, 3, "Agreed")])]), forum_reply(5, 1, "Emma")]}
    rows = flatten_replies(discussion)
    assert [(row["comment_id"], row["reply_level"]) for row in rows] == [(2, 1), (4, 3), (5, 1)]
    assert "Someone" not in str(rows)


def test_links_are_normal_in_forum_comments():
    comment = {"text": "see https://example.com"}
    assert prepare_comments([comment], links_are_promotional=False)[0]["quality_flag"] == "ok"


# delivery
def test_text_that_looks_like_a_formula_is_not_executed():
    assert safe_cell("=1+1") == "'=1+1"
    assert safe_cell(-5) == -5


def test_summary_works_before_any_collection():
    empty_tables = {name: [] for name in ("book_prices", "book_catalog", "invoices", "invoice_items", "video_comments", "forum_comments", "failures")}
    assert ("Prices", "Books monitored", 0) in build_summary(empty_tables)
