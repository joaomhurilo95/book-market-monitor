"""API source: whole discussions about books on Hacker News, with every level of replies.

Uses the public Hacker News search API, which needs no key. Author names are discarded.
Reddit is not used: it blocks automated reading and only opens its API to approved projects.
"""
import json
import logging

from book_monitor.settings import FORUM_DISCUSSION_ADDRESS, RAW_FOLDER, SAMPLES_FOLDER, SECONDS_BETWEEN_REQUESTS
from book_monitor.storage import save_failures, save_table
from book_monitor.video_comments import prepare_comments
from book_monitor.web_requests import CollectionError, fetch

logger = logging.getLogger(__name__)

FORUM_COLUMNS = ("comment_id", "discussion_id", "discussion", "answers_to", "reply_level", "published_at", "text", "sentiment", "sentiment_score", "quality_flag")
DISCUSSIONS_FILE = SAMPLES_FOLDER / "discussions.json"


def flatten_replies(discussion: dict) -> list[dict]:
    """Turns the tree of replies into rows. reply_level 1 answers the discussion itself."""
    rows = []
    waiting = [(comment, 1) for comment in reversed(discussion["children"])]
    while waiting:
        comment, reply_level = waiting.pop()
        if comment.get("text"):      # deleted comments have no text, but their replies are kept
            rows.append({
                "comment_id": comment["id"], "discussion_id": discussion["id"], "discussion": discussion["title"],
                "answers_to": comment["parent_id"], "reply_level": reply_level,
                "published_at": comment["created_at"], "text": comment["text"],
            })
        waiting.extend((reply, reply_level + 1) for reply in reversed(comment["children"]))
    return rows


def collect_forum_discussions() -> int:
    raw_folder = RAW_FOLDER / "forum"
    raw_folder.mkdir(parents=True, exist_ok=True)
    comments, failures = [], []
    for discussion_id in json.loads(DISCUSSIONS_FILE.read_text(encoding="utf-8")):
        try:
            address = f"{FORUM_DISCUSSION_ADDRESS}/{discussion_id}"
            discussion_comments = flatten_replies(fetch(address, SECONDS_BETWEEN_REQUESTS["forum"]).json())
        except CollectionError as error:
            failures.append({"item": f"discussion {discussion_id}", "reason": str(error)})
            continue
        (raw_folder / f"{discussion_id}.json").write_text(json.dumps(discussion_comments, ensure_ascii=False), encoding="utf-8")
        comments.extend(discussion_comments)
    save_table("forum_comments", FORUM_COLUMNS, prepare_comments(comments, links_are_promotional=False))
    save_failures("forum discussions", failures)
    logger.info("forum comments collected: %s, failures: %s", len(comments), len(failures))
    return len(comments)
