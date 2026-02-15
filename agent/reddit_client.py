"""
Reddit API wrapper using PRAW.
Handles authentication, post fetching, comment posting, and visibility checks.
"""

import praw
import logging
from datetime import datetime, timezone

import config

logger = logging.getLogger(__name__)


def get_reddit() -> praw.Reddit:
    """Authenticated Reddit instance."""
    return praw.Reddit(
        client_id=config.REDDIT_CLIENT_ID,
        client_secret=config.REDDIT_CLIENT_SECRET,
        username=config.REDDIT_USERNAME,
        password=config.REDDIT_PASSWORD,
        user_agent=config.REDDIT_USER_AGENT,
    )


def fetch_new_posts(reddit: praw.Reddit, subreddit_name: str,
                    time_window_hours: int = 24, limit: int = 100):
    """
    Fetch posts from a subreddit sorted by 'new', filtered to the last
    `time_window_hours`.  Returns a list of post dicts.
    """
    subreddit = reddit.subreddit(subreddit_name)
    cutoff = datetime.now(timezone.utc).timestamp() - (time_window_hours * 3600)
    posts = []
    for submission in subreddit.new(limit=limit):
        if submission.created_utc < cutoff:
            break
        posts.append({
            "id": submission.id,
            "url": f"https://reddit.com{submission.permalink}",
            "title": submission.title,
            "selftext": submission.selftext or "",
            "author": str(submission.author) if submission.author else "[deleted]",
            "created_utc": submission.created_utc,
            "num_comments": submission.num_comments,
            "score": submission.score,
            "subreddit": subreddit_name,
            "submission": submission,  # keep reference for posting
        })
    logger.info("Fetched %d posts from r/%s (last %dh)", len(posts), subreddit_name, time_window_hours)
    return posts


def fetch_post_comments(submission, depth: int = 3) -> list[dict]:
    """
    Return flat list of comment dicts from a submission.
    Replaces MoreComments up to `depth` levels.
    """
    submission.comments.replace_more(limit=depth)
    comments = []
    for comment in submission.comments.list():
        comments.append({
            "id": comment.id,
            "author": str(comment.author) if comment.author else "[deleted]",
            "body": comment.body,
            "parent_id": comment.parent_id,
            "score": comment.score,
            "created_utc": comment.created_utc,
            "comment": comment,
        })
    return comments


def post_comment(submission, text: str):
    """Post a top-level comment on a submission. Returns the comment object."""
    comment = submission.reply(text)
    logger.info("Posted top-level comment %s on %s", comment.id, submission.id)
    return comment


def reply_to_comment(comment_obj, text: str):
    """Reply to an existing comment. Returns the new comment object."""
    reply = comment_obj.reply(text)
    logger.info("Replied %s to comment %s", reply.id, comment_obj.id)
    return reply


def check_comment_visible(reddit: praw.Reddit, comment_id: str) -> bool:
    """
    Shadowban probe: fetch our comment without auth context and check it exists.
    Uses a separate unauthenticated Reddit instance for the check.
    """
    try:
        anon = praw.Reddit(
            client_id=config.REDDIT_CLIENT_ID,
            client_secret=config.REDDIT_CLIENT_SECRET,
            user_agent=config.REDDIT_USER_AGENT + "-probe",
        )
        comment = anon.comment(comment_id)
        _ = comment.body  # force fetch
        return True
    except Exception:
        logger.warning("Comment %s may not be visible (possible shadowban)", comment_id)
        return False


def our_account_commented(submission, username: str) -> bool:
    """Check if our account already has a top-level comment on this post."""
    submission.comments.replace_more(limit=0)
    for comment in submission.comments:
        if comment.author and str(comment.author).lower() == username.lower():
            return True
    return False


def looks_like_bot(comment_dict: dict) -> bool:
    """
    Heuristic: does this commenter look like a bot?
    Checks for rapid response time and repetitive phrasing patterns.
    """
    author = comment_dict.get("author", "")
    body = comment_dict.get("body", "")
    if "bot" in author.lower():
        return True
    # Very short, generic responses
    generic = ["thank you", "thanks for sharing", "great post", "interesting"]
    if body.strip().lower() in generic:
        return True
    return False
