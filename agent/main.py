#!/usr/bin/env python3
"""
Lead Generation Agent — Main Orchestrator (Spec v1.4).

Daily run loop:
  1. Collect: scan subreddits, score posts
  2. Decide entry point per post
  3. Draft & post comments (with all safety/rate checks)
  4. Handle follow-ups (interest triggers → "details in profile")
  5. Log everything to SQLite, export batch to Google Sheets
"""

import logging
import random
import sys
import time
from datetime import datetime

import schedule

import config
import db
from reddit_client import (
    get_reddit,
    fetch_post_comments,
    our_account_commented,
    looks_like_bot,
)
from scanner import scan_and_score
from generator import generate_comment, generate_followup_reply
from publisher import publish_comment, publish_reply, can_publish
from safety import (
    evaluate_safe_mode,
    handle_reply_signals,
    is_interest_trigger,
    is_sleep_time,
)
from sheets_export import export_hourly_batch

# ── Logging setup ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("agent/data/agent.log"),
    ],
)
logger = logging.getLogger("main")


# ── Daily sleep window (randomized once per day) ──────────────

_daily_sleep_start = random.randint(0, 23)


def _is_sleeping() -> bool:
    return is_sleep_time(_daily_sleep_start)


# ── Core run cycle ────────────────────────────────────────────

def run_cycle():
    """Execute one full scan → score → draft → post cycle."""
    logger.info("=" * 60)
    logger.info("Starting run cycle at %s", datetime.utcnow().isoformat())

    # Sleep mode check
    if _is_sleeping():
        logger.info("Agent is sleeping (window starts at hour %d UTC). Skipping.", _daily_sleep_start)
        return

    reddit = get_reddit()

    # Safe mode check
    if evaluate_safe_mode(reddit):
        logger.info("SAFE MODE active — collecting drafts only, no publishing.")
        # Still scan for data collection
        posts = scan_and_score(reddit)
        logger.info("Scanned %d actionable posts (drafts only).", len(posts))
        return

    # ── 1. Collect & Score ────────────────────────────────────
    actionable_posts = scan_and_score(reddit)
    logger.info("Actionable posts to process: %d", len(actionable_posts))

    comments_posted = 0

    for post in actionable_posts:
        subreddit = post["subreddit"]
        submission = post["submission"]

        # Rate check before even generating
        check = can_publish(subreddit)
        if not check["allowed"]:
            logger.info("Rate limit hit (%s) — stopping for this cycle", check["reason"])
            break

        # ── 2. Decide entry point ─────────────────────────────
        already_commented = our_account_commented(submission, config.REDDIT_USERNAME)

        if already_commented:
            # Check for replies to our existing comments (follow-up handling)
            _handle_followups(reddit, submission, post)
            continue

        # Choose entry point: top-level or reply to a specific comment
        entry_point, target_comment = _choose_entry_point(post)

        # ── 3. Draft comment ──────────────────────────────────
        thread_context = ""
        if target_comment:
            thread_context = target_comment["body"]

        result = generate_comment(post, thread_context=thread_context)

        if result["violations"]:
            logger.warning(
                "Comment has violations %s — marking risk=high",
                result["violations"],
            )
            risk = "high"
        else:
            risk = "low"

        # ── 4. Post ───────────────────────────────────────────
        if entry_point == "reply" and target_comment:
            published = publish_reply(
                comment_obj=target_comment["comment"],
                text=result["text"],
                post_url=post["url"],
                subreddit=subreddit,
                fingerprint=result["fingerprint"],
                cta_type=result["cta_type"],
                risk_level=risk,
            )
        else:
            published = publish_comment(
                submission=submission,
                text=result["text"],
                post_url=post["url"],
                subreddit=subreddit,
                fingerprint=result["fingerprint"],
                cta_type=result["cta_type"],
                risk_level=risk,
            )

        if published:
            comments_posted += 1
            logger.info("✓ Comment %d posted on r/%s", comments_posted, subreddit)

    logger.info("Cycle complete: %d comments posted.", comments_posted)


def _choose_entry_point(post: dict) -> tuple[str, dict | None]:
    """
    Decide whether to post top-level or reply to the most relevant comment.
    Returns (entry_type, target_comment_dict_or_None).
    """
    comments = post.get("comments_raw", [])
    if not comments:
        return "top_level", None

    # Find comments that are asking for help and don't already have good answers
    # Prefer comments with questions, from OP, or with low score (unanswered)
    op_author = post.get("author", "")
    candidates = []

    for c in comments:
        if looks_like_bot(c):
            continue
        body_lower = c["body"].lower()
        # Prefer OP comments or comments with questions
        is_op = c["author"] == op_author
        has_question = "?" in c["body"]
        score = 0
        if is_op:
            score += 3
        if has_question:
            score += 2
        if c["score"] <= 1:  # unanswered / low engagement
            score += 1
        if score > 0:
            candidates.append((score, c))

    if candidates:
        candidates.sort(key=lambda x: x[0], reverse=True)
        best = candidates[0][1]
        return "reply", best

    return "top_level", None


def _handle_followups(reddit, submission, post: dict):
    """
    Check replies to our existing comments for interest triggers.
    If someone asks "who are you / link?", reply with "details in profile".
    If negative signal → stay silent.
    """
    submission.comments.replace_more(limit=1)
    our_username = config.REDDIT_USERNAME.lower()

    for comment in submission.comments.list():
        if not comment.author:
            continue
        if str(comment.author).lower() != our_username:
            continue

        # This is our comment — check its replies
        comment.replies.replace_more(limit=0)
        for reply in comment.replies:
            if not reply.author or str(reply.author).lower() == our_username:
                continue

            # Check for negative signals first
            signal = handle_reply_signals(reply.body, str(reply.author))
            if signal in ("negative_promo", "bot_accusation"):
                logger.info("Negative signal on %s — staying silent.", reply.id)
                continue

            # Check for interest trigger
            if is_interest_trigger(reply.body):
                # Check if we already replied to this
                already_replied = False
                reply.replies.replace_more(limit=0)
                for sub_reply in reply.replies:
                    if sub_reply.author and str(sub_reply.author).lower() == our_username:
                        already_replied = True
                        break

                if already_replied:
                    continue

                logger.info("Interest trigger from u/%s — generating follow-up", reply.author)
                result = generate_followup_reply(reply.body, post)
                publish_reply(
                    comment_obj=reply,
                    text=result["text"],
                    post_url=post["url"],
                    subreddit=post["subreddit"],
                    fingerprint=result["fingerprint"],
                    cta_type=result["cta_type"],
                    risk_level="low",
                )


# ── Scheduled jobs ────────────────────────────────────────────

def setup_schedule():
    """
    Schedule the agent's recurring tasks.
    - Main cycle: every 30 minutes (respects internal rate limits)
    - Sheets export: every hour
    """
    schedule.every(30).minutes.do(run_cycle)
    schedule.every(1).hours.do(export_hourly_batch)


def main():
    """Entry point."""
    import os
    os.makedirs("agent/data", exist_ok=True)

    logger.info("Initializing Lead Generation Agent v1.4")
    db.init_db()

    # Run once immediately, then schedule
    run_cycle()
    export_hourly_batch()

    setup_schedule()
    logger.info("Scheduler started. Running every 30 min. Press Ctrl+C to stop.")

    try:
        while True:
            schedule.run_pending()
            time.sleep(10)
    except KeyboardInterrupt:
        logger.info("Agent stopped by user.")


if __name__ == "__main__":
    main()
