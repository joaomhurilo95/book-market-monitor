"""Command line of the project.

    python app/run.py all --limit 40      quick try: 40 books, sample invoices and sample comments
    python app/run.py prices              one source at a time: prices, catalog, invoices,
                                      comments (YouTube), forum (Hacker News)
    python app/run.py deliver             builds the Excel file and the CSV files again
"""
import argparse
import logging

from book_monitor.book_catalog import collect_book_catalog
from book_monitor.book_prices import collect_book_prices
from book_monitor.delivery import deliver_results
from book_monitor.forum_discussions import collect_forum_discussions
from book_monitor.supplier_invoices import collect_supplier_invoices
from book_monitor.video_comments import collect_video_comments


def main() -> None:
    parser = argparse.ArgumentParser(description="Book Market Monitor")
    parser.add_argument("step", choices=["all", "prices", "catalog", "invoices", "comments", "forum", "deliver"])
    parser.add_argument("--limit", type=int, help="maximum number of books to collect")
    parser.add_argument("--live-comments", action="store_true", help="use the YouTube API instead of the sample comments")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")

    if arguments.step in ("all", "prices"):
        collect_book_prices(arguments.limit)
    if arguments.step in ("all", "catalog"):
        collect_book_catalog(arguments.limit or 200)
    if arguments.step in ("all", "invoices"):
        collect_supplier_invoices()
    if arguments.step in ("all", "comments"):
        collect_video_comments(use_live_api=arguments.live_comments)
    if arguments.step in ("all", "forum"):
        collect_forum_discussions()
    deliver_results()


if __name__ == "__main__":
    main()
