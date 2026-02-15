"""
Post scanner — orchestrates fetching and scoring across configured subreddits.
"""

import json
import logging
import os

import config
import db
from reddit_client import fetch_new_posts, fetch_post_comments
from classifier import score_post

logger = logging.getLogger(__name__)


def load_subreddits() -> list[dict]:
    """
    Load subreddits config from JSON file.
    Expected format:
    [
      {"name": "LangChain", "keywords": ["agent", "tool"], "rules_notes": "..."},
      ...
    ]
    """
    path = config.SUBREDDITS_FILE
    if not os.path.exists(path):
        logger.warning("Subreddits file not found at %s — using empty list", path)
        return []
    with open(path, "r") as f:
        return json.load(f)


def scan_and_score(reddit) -> list[dict]:
    """
    Scan all configured subreddits, score posts, persist to DB.
    Returns list of actionable posts (score >= threshold) sorted by score desc.
    """
    subreddits = load_subreddits()
    actionable = []

    for sub_config in subreddits:
        sub_name = sub_config["name"]
        logger.info("Scanning r/%s …", sub_name)

        posts = fetch_new_posts(reddit, sub_name)
        qualified = []

        for post in posts:
            if db.post_already_scanned(post["url"]):
                continue

            # Gather comment text for Stage 2
            comments = fetch_post_comments(post["submission"], depth=1)
            comments_text = " ".join(c["body"] for c in comments[:20])

            result = score_post(post["title"], post["selftext"], comments_text)

            db.save_scanned_post(
                post_url=post["url"],
                subreddit=sub_name,
                title=post["title"],
                created_at=post["created_utc"],
                score_stage1=result["score_stage1"],
                score_stage2=result["score_stage2"],
                final_score=result["final_score"],
                skip_reason=result["skip_reason"],
            )

            if result["final_score"] >= config.SCORE_THRESHOLD:
                post["score_result"] = result
                post["comments_raw"] = comments
                qualified.append(post)

        # Take top N per subreddit
        qualified.sort(key=lambda p: p["score_result"]["final_score"], reverse=True)
        actionable.extend(qualified[: config.MAX_POSTS_PER_SUBREDDIT])

    logger.info("Total actionable posts: %d", len(actionable))
    return actionable
