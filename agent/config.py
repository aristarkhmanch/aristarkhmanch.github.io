"""
Lead Generation Agent — Configuration.
All tunables from Spec v1.4.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── Reddit API ────────────────────────────────────────────────
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USERNAME = os.getenv("REDDIT_USERNAME", "")
REDDIT_PASSWORD = os.getenv("REDDIT_PASSWORD", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "lead-gen-agent/1.4")

# ── Anthropic (comment generation) ────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5-20250929")

# ── Google Sheets export ──────────────────────────────────────
GSHEETS_CREDENTIALS_FILE = os.getenv("GSHEETS_CREDENTIALS_FILE", "credentials.json")
GSHEETS_SPREADSHEET_ID = os.getenv("GSHEETS_SPREADSHEET_ID", "")

# ── SQLite ────────────────────────────────────────────────────
DB_PATH = os.getenv("DB_PATH", "agent/data/agent.db")

# ── Subreddits & Keywords ────────────────────────────────────
# Loaded from a local JSON file or env.  Override with SUBREDDITS_FILE.
SUBREDDITS_FILE = os.getenv("SUBREDDITS_FILE", "agent/data/subreddits.json")

# ── Scoring thresholds ────────────────────────────────────────
SCORE_THRESHOLD = 6          # minimum final score to engage
MAX_POSTS_PER_SUBREDDIT = 5  # top posts per sub per run

# ── Rate limits (Account Safety) ──────────────────────────────
MAX_COMMENTS_PER_DAY = 20
MAX_COMMENTS_PER_HOUR = 3
DELAY_MIN_SEC = 60
DELAY_MAX_SEC = 240
MAX_CONSECUTIVE_SAME_SUB = 2  # no burst in one subreddit

# ── Warm-up schedule (comments/day cap by week number) ────────
WARMUP_SCHEDULE = {
    1: 7,    # week 1: max 7/day
    2: 12,   # week 2: max 12/day
    3: 20,   # week 3+: full speed
}

# ── Sleep mode ────────────────────────────────────────────────
SLEEP_HOURS = 8  # random 8-hour window per day with no posting

# ── Safe mode ─────────────────────────────────────────────────
SAFE_MODE_BAD_SIGNAL_THRESHOLD = 2   # signals within window → safe mode
SAFE_MODE_WINDOW_HOURS = 2
SAFE_MODE_COOLDOWN_HOURS = 24

# ── Variability ───────────────────────────────────────────────
FINGERPRINT_LOOKBACK = 20  # last N comments to check fingerprint uniqueness

# ── Brand knowledge ───────────────────────────────────────────
KNOWLEDGE_BASE_FILE = os.getenv("KNOWLEDGE_BASE_FILE", "agent/data/knowledge_base.md")
INDUSTRY_CONTEXT_FILE = os.getenv("INDUSTRY_CONTEXT_FILE", "agent/data/industry_context.md")

# ── Builder signal keywords (Stage 2 filter) ─────────────────
BUILDER_SIGNALS = [
    "api", "sdk", "json", "latency", "deploy", "python", "js",
    "javascript", "typescript", "stack", "logs", "error rate",
    "production", "endpoint", "microservice", "docker", "k8s",
    "kubernetes", "ci/cd", "pipeline", "database", "query",
    "request", "response", "webhook", "cron", "monitoring",
]

# ── Stop words (skip post if present) ─────────────────────────
STOP_TOPICS = [
    "politics", "election", "democrat", "republican", "trump",
    "biden", "congress", "legislation", "regulation bill",
]

# ── Negative signal patterns ─────────────────────────────────
NEGATIVE_PROMO_SIGNALS = ["shill", "spam", "stop advertising", "nice ad", "self-promo"]
BOT_ACCUSATION_SIGNALS = ["bot", "ai-generated", "chatgpt", "automation", "ai bot"]
