"""Folders, addresses and limits used by every collector."""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_FOLDER = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_FOLDER / ".env")

RAW_FOLDER = PROJECT_FOLDER / "input_data" / "raw"
OUTPUT_FOLDER = PROJECT_FOLDER / "output_data"
SAMPLES_FOLDER = PROJECT_FOLDER / "input_data" / "samples"
DATABASE_FILE = OUTPUT_FOLDER / "book_market.db"

BOOKSTORE_ADDRESS = "https://books.toscrape.com/catalogue/"
OPEN_LIBRARY_SEARCH_ADDRESS = "https://openlibrary.org/search.json"
YOUTUBE_COMMENTS_ADDRESS = "https://www.googleapis.com/youtube/v3/commentThreads"
FORUM_DISCUSSION_ADDRESS = "https://hn.algolia.com/api/v1/items"

USER_AGENT = "book-market-monitor/1.0 (portfolio project)"
SECONDS_BETWEEN_REQUESTS = {"bookstore": 0.2, "open_library": 1.1, "youtube": 0.2, "forum": 1.0}

# YouTube's API rules: stored comment text must be refreshed or deleted within 30 days.
DAYS_TO_KEEP_COMMENTS = 30


def youtube_api_key() -> str:
    return os.environ.get("YOUTUBE_API_KEY", "").strip()
