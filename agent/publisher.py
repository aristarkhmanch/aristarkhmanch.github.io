"""
Comment publisher with rate limiting, warm-up mode, and burst prevention.
"""

import logging
import random
import time
from datetime import datetime

import config
import db
from reddit_client import post_comment, reply_to_comment

logger = logging.getLogger(__name__)


def get_warmup_limit() -> int:
    """Daily comment limit respecting warm-up schedule."""
    import sqlite3
    import os
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    row = c.execute("SELECT MIN(published_at) as first_date FROM comments_published").fetchone()
    c.close()

    if row is None or row["first_date"] is None:
        return config.WARMUP_SCHEDULE.get(1, 7)

    first = datetime.fromisoformat(row["first_date"])
    days_active = (datetime.utcnow() - first).days
    week = (days_active // 7) + 1
    max_week = max(config.WARMUP_SCHEDULE.keys())
    effective_week = min(week, max_week)
    return config.WARMUP_SCHEDULE.get(effective_week, config.MAX_COMMENTS_PER_DAY)


def can_publish(subreddit: str) -> dict:
    """
    Check all rate-limit constraints.
    Returns {allowed: bool, reason: str}.
    """
    # Safe mode check
    if db.is_safe_mode_active():
        return {"allowed": False, "reason": "safe_mode_active"}

    # Daily limit (warm-up aware)
    daily_limit = get_warmup_limit()
    today_count = db.get_comments_today()
    if today_count >= daily_limit:
        return {"allowed": False, "reason": f"daily_limit_reached ({today_count}/{daily_limit})"}

    # Hourly limit
    hourly_count = db.get_comments_last_hour()
    if hourly_count >= config.MAX_COMMENTS_PER_HOUR:
        return {"allowed": False, "reason": f"hourly_limit_reached ({hourly_count}/{config.MAX_COMMENTS_PER_HOUR})"}

    # Burst prevention: no more than N consecutive in same subreddit
    recent_subs = db.get_recent_subreddits(config.MAX_CONSECUTIVE_SAME_SUB)
    if len(recent_subs) >= config.MAX_CONSECUTIVE_SAME_SUB and all(
        s.lower() == subreddit.lower() for s in recent_subs
    ):
        return {"allowed": False, "reason": f"burst_prevention: {config.MAX_CONSECUTIVE_SAME_SUB} consecutive in r/{subreddit}"}

    return {"allowed": True, "reason": "ok"}


def wait_random_delay():
    """Random delay between comments (60–240 sec)."""
    delay = random.randint(config.DELAY_MIN_SEC, config.DELAY_MAX_SEC)
    logger.info("Waiting %d seconds before posting…", delay)
    time.sleep(delay)


def publish_comment(submission, text: str, post_url: str,
                    subreddit: str, fingerprint: str,
                    cta_type: str = "none", risk_level: str = "low",
                    entry_point: str = "top_level"):
    """
    Publish a comment after all safety checks, with random delay.
    Returns the comment object or None if blocked.
    """
    check = can_publish(subreddit)
    if not check["allowed"]:
        logger.warning("Publishing blocked: %s", check["reason"])
        return None

    # Check if we already commented on this post
    if db.already_commented_on_post(post_url) and entry_point == "top_level":
        logger.info("Already commented on %s — skipping top-level", post_url)
        return None

    wait_random_delay()

    try:
        comment = post_comment(submission, text)
        db.save_comment(
            comment_id=comment.id,
            permalink=f"https://reddit.com{comment.permalink}",
            post_url=post_url,
            subreddit=subreddit,
            entry_point=entry_point,
            published_text=text,
            cta_type=cta_type,
            risk_level=risk_level,
            fingerprint=fingerprint,
        )
        logger.info("Published comment %s on r/%s", comment.id, subreddit)
        return comment
    except Exception as e:
        logger.error("Failed to publish comment: %s", e)
        db.log_event("error", f"publish_failed: {e}")
        return None


def publish_reply(comment_obj, text: str, post_url: str,
                  subreddit: str, fingerprint: str,
                  cta_type: str = "none", risk_level: str = "low"):
    """Publish a reply to an existing comment."""
    check = can_publish(subreddit)
    if not check["allowed"]:
        logger.warning("Reply blocked: %s", check["reason"])
        return None

    wait_random_delay()

    try:
        reply = reply_to_comment(comment_obj, text)
        db.save_comment(
            comment_id=reply.id,
            permalink=f"https://reddit.com{reply.permalink}",
            post_url=post_url,
            subreddit=subreddit,
            entry_point="reply",
            published_text=text,
            cta_type=cta_type,
            risk_level=risk_level,
            fingerprint=fingerprint,
        )
        logger.info("Published reply %s on r/%s", reply.id, subreddit)
        return reply
    except Exception as e:
        logger.error("Failed to publish reply: %s", e)
        db.log_event("error", f"reply_failed: {e}")
        return None
