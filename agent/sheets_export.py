"""
Google Sheets hourly export.

Exports comments_published rows + hourly aggregates.
Uses gspread with a service account.
"""

import logging
from datetime import datetime

import config
import db

logger = logging.getLogger(__name__)


def _get_gspread_client():
    """Authenticate with Google Sheets API using service account credentials."""
    import gspread
    from google.oauth2.service_account import Credentials

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(
        config.GSHEETS_CREDENTIALS_FILE, scopes=scopes
    )
    return gspread.authorize(creds)


def export_hourly_batch():
    """
    Export unpublished comments to Google Sheets and update hourly aggregates.
    """
    if not config.GSHEETS_SPREADSHEET_ID:
        logger.info("No GSHEETS_SPREADSHEET_ID configured — skipping export")
        return

    comments = db.get_unpublished_comments_for_export()
    if not comments:
        logger.info("No new comments to export")
        return

    try:
        gc = _get_gspread_client()
        spreadsheet = gc.open_by_key(config.GSHEETS_SPREADSHEET_ID)
    except Exception as e:
        logger.error("Failed to connect to Google Sheets: %s", e)
        db.log_event("error", f"sheets_connect_failed: {e}")
        return

    # ── Comments sheet ────────────────────────────────────────
    try:
        comments_ws = spreadsheet.worksheet("Comments")
    except Exception:
        comments_ws = spreadsheet.add_worksheet(title="Comments", rows=1000, cols=12)
        comments_ws.append_row([
            "ID", "Comment ID", "Permalink", "Post URL", "Subreddit",
            "Entry Point", "Text (truncated)", "CTA Type", "Status",
            "Risk Level", "Fingerprint", "Published At"
        ])

    rows = []
    ids_to_mark = []
    for c in comments:
        rows.append([
            c["id"],
            c.get("comment_id", ""),
            c.get("permalink", ""),
            c.get("post_url", ""),
            c.get("subreddit", ""),
            c.get("entry_point", ""),
            (c.get("published_text", "") or "")[:200],  # truncate for sheet
            c.get("cta_type", ""),
            c.get("status", ""),
            c.get("risk_level", ""),
            c.get("fingerprint", ""),
            c.get("published_at", ""),
        ])
        ids_to_mark.append(c["id"])

    if rows:
        comments_ws.append_rows(rows)
        db.mark_comments_exported(ids_to_mark)
        logger.info("Exported %d comments to Sheets", len(rows))

    # ── Hourly aggregates sheet ───────────────────────────────
    try:
        agg_ws = spreadsheet.worksheet("Hourly Aggregates")
    except Exception:
        agg_ws = spreadsheet.add_worksheet(title="Hourly Aggregates", rows=1000, cols=5)
        agg_ws.append_row([
            "Hour", "Published Count", "Avg Score", "Reply Rate Estimate", "Safe Mode"
        ])

    now = datetime.utcnow().strftime("%Y-%m-%d %H:00")
    published_count = len(comments)

    # Avg score from scanned posts this hour
    import sqlite3, os
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("""
        SELECT AVG(final_score) as avg_score FROM posts_scanned
        WHERE scanned_at >= datetime('now', '-1 hour')
    """).fetchone()
    avg_score = round(row["avg_score"], 1) if row and row["avg_score"] else 0
    conn.close()

    safe_mode = db.is_safe_mode_active()

    agg_ws.append_row([now, published_count, avg_score, "N/A", str(safe_mode)])
    logger.info("Exported hourly aggregate: %s, count=%d", now, published_count)
