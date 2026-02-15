"""
Comment generator — uses Claude to draft comments that follow
brand voice, anti-AI rules, variability constraints, and the
soft-hook funnel from Spec v1.4.

Fingerprint format: hook_style|structure|key_terms|cta_style
"""

import hashlib
import logging
import os
import random

import anthropic

import config
import db

logger = logging.getLogger(__name__)

# ── Forbidden patterns (anti-buzzword policy) ─────────────────

BANNED_PHRASES = [
    "leverage", "cutting-edge", "revolutionary", "robust solution",
    "seamlessly", "game-changing", "as an ai language model",
    "hope this helps!", "in conclusion", "it's worth noting",
    "i'd be happy to", "great question",
]

# ── Structural variety templates ──────────────────────────────

HOOK_STYLES = [
    "anecdote",       # start with a short real-world story / observation
    "direct_answer",  # jump straight to the practical answer
    "question_back",  # open with a clarifying question, then advise
    "contrarian",     # push back on a common assumption, then explain
    "data_point",     # lead with a specific metric or data observation
]

STRUCTURE_TYPES = [
    "narrative",       # flowing paragraphs, no lists
    "mini_list",       # 1 paragraph + short 2-3 item list
    "qa_style",        # question → answer → follow-up question
    "two_paragraphs",  # two dense paragraphs
]

CTA_STYLES_NONE = ["none"]  # first touch: no CTA at all
CTA_STYLES_PROFILE = [
    "details_in_profile",
    "pinned_in_profile",
    "check_profile",
]


def _load_knowledge_base() -> str:
    path = config.KNOWLEDGE_BASE_FILE
    if os.path.exists(path):
        with open(path, "r") as f:
            return f.read()
    return ""


def _load_industry_context() -> str:
    path = config.INDUSTRY_CONTEXT_FILE
    if os.path.exists(path):
        with open(path, "r") as f:
            return f.read()
    return ""


def _pick_style(recent_fingerprints: list[str]) -> dict:
    """
    Choose hook_style, structure, cta_style that differ from recent fingerprints.
    High variability rule: no duplicate fingerprint in last 20 comments.
    """
    for _ in range(50):  # try up to 50 random combos
        hook = random.choice(HOOK_STYLES)
        struct = random.choice(STRUCTURE_TYPES)
        cta = "none"  # first touch always no CTA
        fp = f"{hook}|{struct}|{cta}"
        # Check prefix match (ignore key_terms which vary naturally)
        if not any(existing.startswith(fp) for existing in recent_fingerprints):
            return {"hook_style": hook, "structure": struct, "cta_style": cta, "fingerprint_prefix": fp}
    # Fallback: just pick random (edge case after many comments)
    hook = random.choice(HOOK_STYLES)
    struct = random.choice(STRUCTURE_TYPES)
    return {"hook_style": hook, "structure": struct, "cta_style": "none", "fingerprint_prefix": f"{hook}|{struct}|none"}


def _build_system_prompt(style: dict, knowledge: str, industry: str) -> str:
    return f"""You are a practitioner-engineer who comments on Reddit.
You give practical, experienced advice about AI agents in production,
observability, risk management, and operational safety.

VOICE RULES (mandatory):
- Sound like a real engineer: specific steps, examples, trade-offs, context questions.
- 80–180 words. 1–2 paragraphs max, at most 1 short list (2–3 items).
- NO selling tone. NO links. NO "details in profile". NO CTA of any kind.
- Use "Soft Hook": ground your advice in unique experience/data so the reader
  naturally wants to ask "where did you get that data?"
  Example: instead of "use SQLite" → "on our logs across 10k agent runs,
  SQLite only starts choking past X concurrent writes…"

ANTI-AI DETECTION (mandatory — violating these is a failure):
- NEVER use: {', '.join(BANNED_PHRASES)}
- NEVER use symmetric bullet lists with 5+ items.
- NEVER start with "Great question!" or "That's a really good point."
- Vary sentence length. Mix short and long sentences.
- Include exactly 2–3 of these human-like elements:
  1. A concrete trade-off ("this reduces risk but adds latency")
  2. A clarifying question tied to their context ("depends — are these tool calls or raw completions?")
  3. A small specific example (an incident class, error pattern, metric)
  4. Soft uncertainty: "usually", "in my experience", "depends on X"

STRUCTURAL DIRECTIVE for this comment:
- Hook style: {style['hook_style']}
- Structure: {style['structure']}
Follow these structural choices closely to ensure variety across comments.

CORPORATE KNOWLEDGE (use if relevant, never quote directly):
{knowledge[:2000] if knowledge else '(none provided)'}

INDUSTRY CONTEXT (use if relevant):
{industry[:2000] if industry else '(none provided)'}

COMPLIANCE GUARDRAILS:
- Never promise coverage, pricing, or conditions.
- Never give legal guarantees or say "this is legal advice".
- Allowed: general best practices, "usually helps", "depends on context".

OUTPUT: Just the comment text. No meta-commentary. No prefix like "Here's my comment:".
"""


def _build_user_prompt(post_title: str, post_body: str,
                       thread_context: str = "") -> str:
    parts = [f"Post title: {post_title}"]
    if post_body:
        parts.append(f"Post body (truncated):\n{post_body[:1500]}")
    if thread_context:
        parts.append(f"Relevant thread context:\n{thread_context[:1000]}")
    parts.append("\nWrite a helpful Reddit comment responding to this post.")
    return "\n\n".join(parts)


def _compute_fingerprint(style: dict, text: str) -> str:
    """
    Fingerprint = hook_style|structure|key_terms_hash|cta_style.
    key_terms_hash is a short hash of the 5 most distinctive words.
    """
    words = text.lower().split()
    # Pick 5 longest non-stopword words as "key terms"
    stopwords = {"the", "a", "an", "is", "are", "was", "were", "to", "of",
                 "in", "for", "on", "with", "at", "by", "and", "or", "but",
                 "not", "this", "that", "it", "you", "your", "if", "can",
                 "will", "just", "so", "be", "do", "have", "from", "i"}
    meaningful = [w for w in words if w not in stopwords and len(w) > 3]
    meaningful.sort(key=len, reverse=True)
    key_terms = "_".join(meaningful[:5])
    terms_hash = hashlib.md5(key_terms.encode()).hexdigest()[:6]
    return f"{style['hook_style']}|{style['structure']}|{terms_hash}|{style['cta_style']}"


def _validate_comment(text: str) -> list[str]:
    """Check generated comment against rules. Returns list of violations."""
    violations = []
    text_lower = text.lower()

    for phrase in BANNED_PHRASES:
        if phrase in text_lower:
            violations.append(f"banned_phrase: {phrase}")

    word_count = len(text.split())
    if word_count < 40:
        violations.append(f"too_short: {word_count} words")
    if word_count > 250:
        violations.append(f"too_long: {word_count} words")

    # Check for links
    if "http" in text_lower or "www." in text_lower:
        violations.append("contains_link")

    # Check for CTA in first touch
    cta_phrases = ["details in profile", "check my profile", "dm me",
                   "book a call", "we sell", "link in bio"]
    for cta in cta_phrases:
        if cta in text_lower:
            violations.append(f"cta_in_first_touch: {cta}")

    return violations


def generate_comment(post: dict, thread_context: str = "",
                     is_followup: bool = False) -> dict:
    """
    Generate a single comment for a post.

    Returns:
      {text, fingerprint, cta_type, violations, style}
    """
    recent_fps = db.get_recent_fingerprints(config.FINGERPRINT_LOOKBACK)
    style = _pick_style(recent_fps)

    knowledge = _load_knowledge_base()
    industry = _load_industry_context()

    system = _build_system_prompt(style, knowledge, industry)

    # For follow-ups (when someone asked "what do you do"), adjust system prompt
    if is_followup:
        system += """

FOLLOW-UP CONTEXT: The user has asked about your background, data source,
or what you do. You may now say: "details/link in my profile (pinned)".
Keep it brief and natural — one sentence max about the redirect.
Do NOT paste a URL. Just mention the profile.
"""
        style["cta_style"] = random.choice(CTA_STYLES_PROFILE)

    user_prompt = _build_user_prompt(
        post["title"], post.get("selftext", ""), thread_context
    )

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    # Generate with retry on validation failure (max 3 attempts)
    for attempt in range(3):
        response = client.messages.create(
            model=config.ANTHROPIC_MODEL,
            max_tokens=400,
            system=system,
            messages=[{"role": "user", "content": user_prompt}],
        )
        text = response.content[0].text.strip()
        violations = _validate_comment(text)

        if not violations:
            fingerprint = _compute_fingerprint(style, text)
            cta_type = "profile" if is_followup else "none"
            logger.info("Comment generated (attempt %d), fp=%s", attempt + 1, fingerprint)
            return {
                "text": text,
                "fingerprint": fingerprint,
                "cta_type": cta_type,
                "violations": [],
                "style": style,
            }
        else:
            logger.warning("Attempt %d violations: %s — retrying", attempt + 1, violations)

    # After 3 attempts, return last result with violations flagged
    fingerprint = _compute_fingerprint(style, text)
    logger.error("Comment still has violations after 3 attempts: %s", violations)
    return {
        "text": text,
        "fingerprint": fingerprint,
        "cta_type": "profile" if is_followup else "none",
        "violations": violations,
        "style": style,
    }


def generate_followup_reply(parent_body: str, post: dict) -> dict:
    """
    Generate a reply when someone asks "who are you / what's the link / source?"
    Applies Link Policy: "details in profile (pinned)".
    """
    return generate_comment(
        post,
        thread_context=f"User asked: {parent_body[:500]}",
        is_followup=True,
    )
