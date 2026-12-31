"""API source: public comments on YouTube videos about books, with a sentiment label.

Uses the official YouTube Data API. Author names are discarded as soon as the answer arrives, and
collected comments are deleted after 30 days, as the API rules require. Without an API key, the
fictional comments in input_data/samples are used, so the project always runs.
"""
import html
import json
import logging
import re
import time

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from book_monitor.settings import (
    DAYS_TO_KEEP_COMMENTS, OUTPUT_FOLDER, RAW_FOLDER, SAMPLES_FOLDER, SECONDS_BETWEEN_REQUESTS,
    YOUTUBE_COMMENTS_ADDRESS, youtube_api_key,
)
from book_monitor.storage import save_failures, save_table
from book_monitor.web_requests import CollectionError, fetch

logger = logging.getLogger(__name__)

COMMENT_COLUMNS = ("comment_id", "video_id", "book", "published_at", "likes", "replies", "text", "sentiment", "sentiment_score", "quality_flag")
COMMENTS_FOLDER = RAW_FOLDER / "youtube"
VIDEOS_FILE = SAMPLES_FOLDER / "videos.json"
MAXIMUM_PAGES_PER_VIDEO = 5      # up to 100 comments per page, 1 quota unit each

sentiment_analyzer = SentimentIntensityAnalyzer()


def keep_needed_fields(api_item: dict, book_title: str) -> dict:
    """Only what the analysis needs. The author's name, picture and channel are left out."""
    comment = api_item["snippet"]["topLevelComment"]
    return {
        "comment_id": comment["id"],
        "video_id": api_item["snippet"]["videoId"],
        "book": book_title,
        "published_at": comment["snippet"]["publishedAt"],
        "likes": comment["snippet"]["likeCount"],
        "replies": api_item["snippet"]["totalReplyCount"],
        "text": comment["snippet"]["textDisplay"],
    }


def clean_comment_text(text: str) -> str:
    """Removes HTML tags and codes, and repeated spaces."""
    without_tags = re.sub(r"<[^>]+>", " ", text)
    return " ".join(html.unescape(without_tags).split())


def label_sentiment(text: str) -> tuple[str, float]:
    """VADER score from -1 to 1. It was made for short social media texts in English.

    It measures the tone of the words, not the opinion about the book: "a chilling story about
    murder" can be praise and still score as negative.
    """
    score = sentiment_analyzer.polarity_scores(text)["compound"]
    label = "positive" if score >= 0.05 else "negative" if score <= -0.05 else "neutral"
    return label, score


def prepare_comments(comments: list[dict], links_are_promotional: bool = True) -> list[dict]:
    """Cleans and labels the comments. Repeated and promotional ones are marked, not removed."""
    prepared_comments, texts_already_seen = [], set()
    for comment in comments:
        text = clean_comment_text(comment["text"])
        comparable_text = text.lower()
        if not text:
            quality_flag = "empty"
        elif comparable_text in texts_already_seen:
            quality_flag = "repeated"
        elif links_are_promotional and re.search(r"https?://|www\.|\bmy channel\b", comparable_text):
            quality_flag = "promotional"
        else:
            quality_flag = "ok"
        texts_already_seen.add(comparable_text)
        sentiment, score = label_sentiment(text)
        prepared_comments.append(comment | {
            "text": text, "sentiment": sentiment, "sentiment_score": score, "quality_flag": quality_flag,
        })
    return prepared_comments


def download_video_comments(video_id: str, book_title: str, api_key: str) -> list[dict]:
    comments, page_token = [], None
    for _ in range(MAXIMUM_PAGES_PER_VIDEO):
        parameters = {"part": "snippet", "videoId": video_id, "maxResults": 100, "order": "relevance", "key": api_key}
        if page_token:
            parameters["pageToken"] = page_token
        answer = fetch(YOUTUBE_COMMENTS_ADDRESS, SECONDS_BETWEEN_REQUESTS["youtube"], parameters).json()
        comments.extend(keep_needed_fields(item, book_title) for item in answer["items"])
        page_token = answer.get("nextPageToken")
        if page_token is None:
            break
    return comments


def delete_expired_comments() -> None:
    """Deletes collected comments, and the files delivered with them, when they pass the time limit."""
    oldest_allowed = time.time() - DAYS_TO_KEEP_COMMENTS * 24 * 60 * 60
    files_with_comments = [*COMMENTS_FOLDER.glob("*.json"), *OUTPUT_FOLDER.glob("video_comments.csv"), *OUTPUT_FOLDER.glob("*.xlsx")]
    for file in files_with_comments:
        if file.stat().st_mtime < oldest_allowed:
            file.unlink()
            logger.info("deleted after %s days: %s", DAYS_TO_KEEP_COMMENTS, file.name)


def collect_video_comments(use_live_api: bool) -> int:
    delete_expired_comments()
    failures = []
    if use_live_api:
        api_key = youtube_api_key()
        if not api_key:
            raise SystemExit("YOUTUBE_API_KEY is empty. Fill in the .env file or run without --live-comments.")
        comments = []
        COMMENTS_FOLDER.mkdir(parents=True, exist_ok=True)
        for video in json.loads(VIDEOS_FILE.read_text(encoding="utf-8")):
            try:
                video_comments = download_video_comments(video["video_id"], video["title"], api_key)
            except CollectionError as error:   # comments turned off, or video removed
                failures.append({"item": video["title"], "reason": str(error)})
                continue
            (COMMENTS_FOLDER / f"{video['video_id']}.json").write_text(json.dumps(video_comments, ensure_ascii=False), encoding="utf-8")
            comments.extend(video_comments)
    else:
        logger.info("using the fictional sample comments (add --live-comments for the YouTube API)")
        sample_answer = json.loads((SAMPLES_FOLDER / "comments.json").read_text(encoding="utf-8"))
        comments = [keep_needed_fields(item, "Fictional sample") for item in sample_answer["items"]]

    save_table("video_comments", COMMENT_COLUMNS, prepare_comments(comments))
    save_failures("video comments", failures)
    logger.info("comments collected: %s, failures: %s", len(comments), len(failures))
    return len(comments)
