"""
SQLite persistence layer.

Tables:
  posts_scanned      — every post evaluated
  comments_published — every comment we posted
  events             — safe mode, shadowban, errors, removals
"""

import sqlite3
import os
from datetime import datetime
from config import DB_PATH


def _connect() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    """Create tables if they don't exist."""
    conn = _connect()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS posts_scanned (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            post_url        TEXT UNIQUE,
            subreddit       TEXT,
            title           TEXT,
            created_at      TEXT,
            score_stage1    INTEGER DEFAULT 0,
            score_stage2    INTEGER DEFAULT 0,
            final_score     INTEGER DEFAULT 0,
            skip_reason     TEXT,
            scanned_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS comments_published (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            comment_id      TEXT,
            permalink       TEXT,
            post_url        TEXT,
            subreddit       TEXT,
            entry_point     TEXT,   -- 'top_level' or 'reply'
            published_text  TEXT,
            cta_type        TEXT DEFAULT 'none',  -- none / profile / link
            status          TEXT DEFAULT 'published',
            risk_level      TEXT DEFAULT 'low',
            fingerprint     TEXT,   -- hook_style|structure|key_terms|cta_style
            published_at    TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS events (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type      TEXT,   -- safe_mode_on/off, shadowban_suspected, error, removal
            details         TEXT,
            created_at      TEXT DEFAULT (datetime('now'))
        );
    """)
    conn.commit()
    conn.close()


# ── Posts ─────────────────────────────────────────────────────

def post_already_scanned(post_url: str) -> bool:
    conn = _connect()
    row = conn.execute(
        "SELECT 1 FROM posts_scanned WHERE post_url = ?", (post_url,)
    ).fetchone()
    conn.close()
    return row is not None


def save_scanned_post(post_url, subreddit, title, created_at,
                      score_stage1, score_stage2, final_score, skip_reason=None):
    conn = _connect()
    conn.execute("""
        INSERT OR IGNORE INTO posts_scanned
            (post_url, subreddit, title, created_at,
             score_stage1, score_stage2, final_score, skip_reason)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (post_url, subreddit, title, created_at,
          score_stage1, score_stage2, final_score, skip_reason))
    conn.commit()
    conn.close()


# ── Comments ──────────────────────────────────────────────────

def already_commented_on_post(post_url: str) -> bool:
    conn = _connect()
    row = conn.execute(
        "SELECT 1 FROM comments_published WHERE post_url = ?", (post_url,)
    ).fetchone()
    conn.close()
    return row is not None


def save_comment(comment_id, permalink, post_url, subreddit,
                 entry_point, published_text, cta_type="none",
                 risk_level="low", fingerprint=""):
    conn = _connect()
    conn.execute("""
        INSERT INTO comments_published
            (comment_id, permalink, post_url, subreddit,
             entry_point, published_text, cta_type, risk_level, fingerprint)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (comment_id, permalink, post_url, subreddit,
          entry_point, published_text, cta_type, risk_level, fingerprint))
    conn.commit()
    conn.close()


def get_recent_fingerprints(limit: int = 20) -> list[str]:
    conn = _connect()
    rows = conn.execute(
        "SELECT fingerprint FROM comments_published ORDER BY id DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [r["fingerprint"] for r in rows if r["fingerprint"]]


def get_comments_today() -> int:
    conn = _connect()
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM comments_published WHERE date(published_at) = date('now')"
    ).fetchone()
    conn.close()
    return row["cnt"]


def get_comments_last_hour() -> int:
    conn = _connect()
    row = conn.execute("""
        SELECT COUNT(*) as cnt FROM comments_published
        WHERE published_at >= datetime('now', '-1 hour')
    """).fetchone()
    conn.close()
    return row["cnt"]


def get_recent_subreddits(limit: int = 2) -> list[str]:
    """Return subreddits of the last `limit` comments (for burst check)."""
    conn = _connect()
    rows = conn.execute(
        "SELECT subreddit FROM comments_published ORDER BY id DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [r["subreddit"] for r in rows]


def get_unpublished_comments_for_export():
    """Fetch comments not yet exported."""
    conn = _connect()
    rows = conn.execute("""
        SELECT * FROM comments_published
        WHERE status = 'published'
        ORDER BY published_at
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_comments_exported(ids: list[int]):
    if not ids:
        return
    conn = _connect()
    placeholders = ",".join("?" for _ in ids)
    conn.execute(
        f"UPDATE comments_published SET status = 'exported' WHERE id IN ({placeholders})",
        ids
    )
    conn.commit()
    conn.close()


# ── Events ────────────────────────────────────────────────────

def log_event(event_type: str, details: str = ""):
    conn = _connect()
    conn.execute(
        "INSERT INTO events (event_type, details) VALUES (?, ?)",
        (event_type, details)
    )
    conn.commit()
    conn.close()


def get_recent_bad_signals(hours: int = 2) -> int:
    conn = _connect()
    row = conn.execute("""
        SELECT COUNT(*) as cnt FROM events
        WHERE event_type IN ('removal', 'shadowban_suspected', 'bot_accusation', 'negative_promo')
          AND created_at >= datetime('now', ? || ' hours')
    """, (f"-{hours}",)).fetchone()
    conn.close()
    return row["cnt"]


def is_safe_mode_active() -> bool:
    conn = _connect()
    row = conn.execute("""
        SELECT event_type, created_at FROM events
        WHERE event_type IN ('safe_mode_on', 'safe_mode_off')
        ORDER BY id DESC LIMIT 1
    """).fetchone()
    conn.close()
    if row is None:
        return False
    if row["event_type"] == "safe_mode_off":
        return False
    # safe_mode_on — check if cooldown expired
    activated = datetime.fromisoformat(row["created_at"])
    from config import SAFE_MODE_COOLDOWN_HOURS
    from datetime import timedelta
    return datetime.utcnow() - activated < timedelta(hours=SAFE_MODE_COOLDOWN_HOURS)
