"""
Shadowban detection, safe mode management, and platform health monitoring.
"""

import logging
import random

import config
import db
from reddit_client import check_comment_visible

logger = logging.getLogger(__name__)


def check_platform_health(reddit) -> dict:
    """
    Run periodic health checks:
    1. Spot-check visibility of a recent comment (not every one).
    2. Check for removal/warning events.
    3. Evaluate if safe mode should activate.

    Returns {healthy: bool, signals: list[str]}
    """
    signals = []

    # 1. Spot-check a random recent comment (30% chance per run)
    if random.random() < 0.30:
        import sqlite3
        import os
        os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
        conn = sqlite3.connect(config.DB_PATH)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT comment_id FROM comments_published ORDER BY id DESC LIMIT 1"
        ).fetchone()
        conn.close()

        if row and row["comment_id"]:
            visible = check_comment_visible(reddit, row["comment_id"])
            if not visible:
                signals.append("invisible_comment")
                db.log_event("shadowban_suspected",
                             f"comment {row['comment_id']} not visible")
                logger.warning("Shadowban signal: comment %s invisible", row["comment_id"])

    # 2. Check recent bad signal count
    bad_count = db.get_recent_bad_signals(config.SAFE_MODE_WINDOW_HOURS)
    if bad_count >= config.SAFE_MODE_BAD_SIGNAL_THRESHOLD:
        signals.append(f"bad_signals={bad_count}")

    healthy = len(signals) == 0
    return {"healthy": healthy, "signals": signals}


def evaluate_safe_mode(reddit) -> bool:
    """
    Check health and activate safe mode if needed.
    Returns True if safe mode is now active.
    """
    if db.is_safe_mode_active():
        logger.info("Safe mode already active — skipping health check")
        return True

    health = check_platform_health(reddit)

    if not health["healthy"]:
        logger.warning("Activating SAFE MODE — signals: %s", health["signals"])
        db.log_event("safe_mode_on", f"signals: {', '.join(health['signals'])}")
        return True

    return False


def deactivate_safe_mode_if_expired():
    """Check if safe mode cooldown has expired and log deactivation."""
    if not db.is_safe_mode_active():
        return
    # If we reach here and is_safe_mode_active returned False in next check,
    # the cooldown has expired.  Log it explicitly.
    # (The db.is_safe_mode_active() handles the time check internally.)


def handle_reply_signals(reply_body: str, reply_author: str) -> str | None:
    """
    Analyze an incoming reply for negative signals.
    Returns the signal type or None.
    """
    body_lower = reply_body.lower()

    # Negative promo signals
    for pattern in config.NEGATIVE_PROMO_SIGNALS:
        if pattern in body_lower:
            db.log_event("negative_promo", f"author={reply_author}, pattern={pattern}")
            logger.warning("Negative promo signal from u/%s: '%s'", reply_author, pattern)
            return "negative_promo"

    # Bot accusation
    for pattern in config.BOT_ACCUSATION_SIGNALS:
        if pattern in body_lower:
            db.log_event("bot_accusation", f"author={reply_author}, pattern={pattern}")
            logger.warning("Bot accusation from u/%s: '%s'", reply_author, pattern)
            return "bot_accusation"

    return None


def is_interest_trigger(reply_body: str) -> bool:
    """
    Detect if a reply is asking about us / our data / what we do.
    These are triggers for Stage 4 of the funnel ("details in profile").
    """
    triggers = [
        "what do you do",
        "what's your product",
        "what product",
        "where did you get",
        "what tool",
        "what are you using",
        "link",
        "source",
        "how do you know",
        "where are these numbers from",
        "what company",
        "what's your stack",
        "can you share",
        "more info",
        "tell me more",
        "interested",
        "how can i",
        "where can i find",
    ]
    body_lower = reply_body.lower()
    return any(t in body_lower for t in triggers)


def is_sleep_time(sleep_start_hour: int) -> bool:
    """
    Check if current UTC hour falls within the random 8-hour sleep window.
    sleep_start_hour is randomized daily (0–23).
    """
    from datetime import datetime
    now_hour = datetime.utcnow().hour
    sleep_end_hour = (sleep_start_hour + config.SLEEP_HOURS) % 24

    if sleep_start_hour < sleep_end_hour:
        return sleep_start_hour <= now_hour < sleep_end_hour
    else:
        # wraps around midnight
        return now_hour >= sleep_start_hour or now_hour < sleep_end_hour
